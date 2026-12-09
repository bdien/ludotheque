import base64
import collections
import contextlib
import csv
import datetime
import hashlib
import io
import itertools
import os
from typing import Annotated, Any, Literal, cast

import peewee
from fastapi import APIRouter, Body, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, PlainTextResponse
from PIL import Image, UnidentifiedImageError
from pydantic import BaseModel, ConfigDict, Field

from api.loans import ApiLoan
from api.tools import find_next_itemid, generate_opengraph

# Pillow safety limits
# Cap decoded pixel count to mitigate decompression bombs (default Pillow warns at
# ~89 Mpx; we set a hard error well above legitimate input but far below DoS sizes).
Image.MAX_IMAGE_PIXELS = 40_000_000
# Allowed input formats for uploaded pictures.
_ALLOWED_IMAGE_FORMATS = {"PNG", "JPEG", "WEBP", "AVIF", "GIF"}
# Maximum size of a single base64-encoded picture payload (~12 MB of decoded bytes).
_MAX_PICTURE_B64_LEN = 16 * 1024 * 1024
from playhouse.shortcuts import model_to_dict

import api
from api.pwmodels import (
    Category,
    Favorite,
    Item,
    ItemCategory,
    ItemExtension,
    ItemLink,
    Loan,
    Rating,
    db,
)
from api.system import AuthUser, auth_user, auth_user_required, log_event

LUDO_STORAGE = os.getenv("LUDO_STORAGE", "../../storage").removesuffix("/")


class ApiItemLastSeenGroup(BaseModel):
    name: str
    length: int
    items: list[int]


class ApiItemLinkExtra(BaseModel):
    complexity: float | None = None
    rating: float | None = None


class ApiItemLink(BaseModel):
    model_config = ConfigDict(coerce_numbers_to_str=True)
    name: str
    ref: str
    extra: ApiItemLinkExtra


class ApiItemRating(BaseModel):
    source: str
    sum: float = 0
    total: int = 0


class ApiItemIDName(BaseModel):
    id: int
    name: str


class ApiItemShort(ApiItemIDName):
    enabled: bool = True
    players_min: int | None = None
    players_max: int | None = None
    age: int = 8
    status: Literal["in", "out"] = "in"
    bases: list[int] | None = None
    created_at: datetime.date
    outside: bool = False
    lastseen: datetime.date | None = None
    loanstop: datetime.date | None = None


class ApiItem(ApiItemShort):
    description: str | None = None
    gametime: int | None = None
    content: list[str] | None = None
    pictures: list[str] | None = None
    notes: str | None = None
    return_date: datetime.date | None = None
    categories: list[int] | None = None
    links: list[ApiItemLink] | None = None
    extensions: list[int] | None = None
    ratings: dict[str, float] | None = None
    loans: list[ApiLoan] | None = None
    free: bool | None = None


class ApiItemNew(BaseModel):
    "Model for creating/modifying an item"

    model_config = ConfigDict(str_strip_whitespace=True)
    name: str = Field(max_length=1024)
    description: str | None = Field(max_length=10000, default=None)
    gametime: int | None = None
    content: list[str] | None = None
    pictures: list[str] | None = []
    notes: str | None = Field(max_length=10000, default=None)
    categories: list[int] | None = None
    links: list[ApiItemLink] | None = None
    bases: list[int] | None = None
    free: bool | None = False
    enabled: bool = True
    players_min: int | None = None
    players_max: int | None = None
    age: int | None = 8
    outside: bool | None = False


class ApiItemCategory(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    id: Annotated[int, Field(description="ID de la catégorie", examples=[41, 655])]
    name: Annotated[
        str,
        Field(
            description="Nom de la catégorie",
            examples=["Jeu de Plateau", "Jeu de Rôle"],
        ),
    ]


router = APIRouter()


def _add_bases(items: list[dict]) -> list[dict]:
    "Add the base attributes"

    # Build a mapping of extensions to their base items
    extensions_base = collections.defaultdict(list)
    for ext, base in (
        ItemExtension.select()
        .join(Item, on=(Item.id == ItemExtension.base))
        .where(Item.enabled == True)  # noqa: E712
        .tuples()
        .iterator()
    ):
        extensions_base[ext].append(base)

    # Add base items to each item entry if it has extensions
    for entry in items:
        if entry["id"] in extensions_base:
            entry["bases"] = extensions_base[entry["id"]]

    return items


@router.post("/items", tags=["items"])
async def create_item(
    request: ApiItemNew, auth: Annotated[AuthUser, Depends(auth_user_required)]
) -> ApiItem:
    auth.check_right("item_create")

    with db:
        try:
            # Assign an ID (bot taken by a bigitem)
            item = Item.create(id=find_next_itemid(), **request.model_dump())

            # Add pictures
            if pictures := request.pictures:
                item.pictures = _modif_pictures(
                    item.id, cast(list[str], item.pictures), pictures
                )  # ty: ignore[invalid-assignment]
                item.save()

            # Insert item links
            for i in request.links or []:
                ItemLink.insert(
                    item=item, name=i.name, ref=i.ref, extra=i.extra.model_dump() or {}
                ).on_conflict_replace().execute()

            # Insert item category
            for i in request.categories or []:
                ItemCategory.insert(
                    item=item, category=i
                ).on_conflict_ignore().execute()

            # Insert base game links (extensions)
            if request.bases is not None:
                _replace_bases(item.id, _parse_bases(request.bases))

            log_event(auth, f"Jeu '{item.name}' ({item.id}) créé")

            return item.to_model(ApiItem)
        except peewee.IntegrityError as e:
            raise HTTPException(500, str(e)) from e


@router.get("/items", tags=["items"], response_model_exclude_none=True)
def get_items(
    auth: Annotated[AuthUser | None, Depends(auth_user)],
    nb: int = 0,
    sort: str | None = None,
    q: str | None = None,
    category: int | None = None,
) -> list[ApiItemShort]:
    # Subquery (to add the last loan and extract status)
    subquery = Loan.select(
        Loan.item, peewee.fn.MAX(Loan.stop).alias("loanstop"), Loan.status
    ).group_by(Loan.item)

    columns = (
        Item.id,
        Item.name,
        Item.enabled,
        Item.players_min,
        Item.players_max,
        Item.age,
        Item.outside,
        Item.created_at,
        peewee.fn.COALESCE(subquery.c.status, "in").alias("status"),
    )
    if auth and auth.has_right("item_manage"):
        columns += (Item.lastseen, subquery.c.loanstop)

    query = Item.select(*columns)
    if nb:
        query = query.limit(nb)
    if q:
        query = query.where((Item.name ** f"%{q}%") | (Item.id ** f"%{q}%"))
    if category:
        query = query.join(ItemCategory).where(ItemCategory.category == category)

    if sort == "created_at":
        query = query.order_by(Item.created_at.desc(), Item.id.desc())
    else:
        query = query.order_by(Item.id.asc())

    # Left join with the subquery
    query = query.join(
        subquery, peewee.JOIN.LEFT_OUTER, on=subquery.c.item_id == Item.id
    )

    with db:
        # List all items
        items = list(query.dicts().iterator())

        # Return (and add bases if needed)
        return cast(list[Any], _add_bases(items))


@router.get("/items/export", tags=["items"], response_class=PlainTextResponse)
def export_items(auth: Annotated[AuthUser, Depends(auth_user_required)]):
    "Export CSV"

    auth.check_right("item_manage")
    f = io.StringIO()
    csvwriter = csv.DictWriter(
        f,
        ["id", "name", "enabled", "outside", "created_at", "status"],
        extrasaction="ignore",
        delimiter=";",
    )
    csvwriter.writeheader()

    # Subquery, all item loaned
    subquery = Loan.select(Loan.item, Loan.status).where(Loan.status == "out")
    # Left join with the subquery
    query = Item.select(Item, subquery.c.status).join(
        subquery, peewee.JOIN.LEFT_OUTER, on=subquery.c.item == Item.id
    )

    with db:
        for u in query.dicts().iterator():
            csvwriter.writerow(u)
        return f.getvalue()


@router.get("/items/lastseen", tags=["items"])
def get_items_lastseen(
    auth: Annotated[AuthUser, Depends(auth_user_required)], days: int = 365
) -> list[ApiItemLastSeenGroup]:
    "Return a list of group of items (with lastseen time)"

    auth.check_right("item_manage")
    with db:
        start = datetime.date.today() - datetime.timedelta(days=days)

        # Regular items
        ret = []
        for age, items_it in itertools.groupby(
            Item.select(Item.id, Item.age)
            .where(Item.lastseen < start, Item.enabled)
            .order_by(Item.age),
            key=lambda x: x.age,
        ):
            items = list(items_it)
            ret.append(
                ApiItemLastSeenGroup(
                    name=str(age),
                    length=len(list(items)),
                    items=[i.id for i in items],
                )
            )

        # Big items
        # bigitems = (
        #     BigItem.select(BigItem.id, BigItem.lastseen)
        #     .where(BigItem.lastseen < start, BigItem.enabled)
        #     .order_by(BigItem.lastseen.asc())
        # )
        # ret.append(
        #     ApiItemLastSeenGroup(
        #         name="big",
        #         length=len(list(bigitems)),
        #         items=[i.id for i in bigitems],
        #     )
        # )

        return ret


@router.get("/items/search", tags=["items"])
def search_item(q: str | None = None, include_loaned: bool = False):
    "Return a list of max 10 items matching filter (excluding loaned ones by default)"

    with db:
        query = (
            Item.select(Item.id, Item.age, Item.name)
            .where((Item.name ** f"%{q}%") | (Item.id ** f"%{q}%"))
            .where(Item.enabled)
            .order_by(Item.id)
            .limit(10)
        )
        if not include_loaned:
            loaned_items = Loan.select(Loan.item).where(Loan.status == "out")
            query = query.where(Item.id.not_in(loaned_items))
        items = list(query.dicts().iterator())
        return _add_bases(items)


@router.get("/items/{item_id}", tags=["item"], response_model_exclude_none=True)
def get_item(
    item_id: int,
    auth: Annotated[AuthUser | None, Depends(auth_user)],
) -> ApiItem:
    # Special case: id = 0 -> new user
    if item_id == 0:
        return ApiItem(
            id=0, name="", age=8, status="in", created_at=datetime.date.today()
        )

    # Retrieve item + pictures + status (Limit to the last 10 loans)
    with db:
        items = (
            Item.select(Item, Loan)
            .left_outer_join(Loan)
            .limit(10)
            .where(Item.id == item_id)
            .order_by(-Loan.stop)
        )

        if not items:
            raise HTTPException(404)

        # First item is the latest loan
        item: ApiItem = items[0].to_model(ApiItem)
        loans = [i.loan for i in items] if hasattr(items[0], "loan") else []  # ty: ignore[missing-attribute]
        item.status = "in"
        item.categories = [
            i.category_id  # ty: ignore[missing-attribute]
            for i in ItemCategory.select().where(ItemCategory.item == item_id)
        ]

        item.links = [
            ApiItemLink(name=i.name, ref=i.ref, extra=cast(dict, i.extra))
            for i in ItemLink.select().where(ItemLink.item == item_id)
        ]

        # Base games (this item extends them) and extensions
        item.bases = [
            i.base_id  # ty: ignore[missing-attribute]
            for i in ItemExtension.select(ItemExtension.base)
            .join(Item, on=(Item.id == ItemExtension.base))
            .where(ItemExtension.extension == item_id, Item.enabled == True)  # noqa: E712
        ] or None
        item.extensions = [
            i.extension_id  # ty: ignore[missing-attribute]
            for i in ItemExtension.select(ItemExtension.extension)
            .join(Item, on=(Item.id == ItemExtension.extension))
            .where(ItemExtension.base == item_id, Item.enabled == True)  # noqa: E712
        ]

        # Remove fields if needed
        if not auth or not auth.has_right("item_manage"):
            del item.notes
            del item.lastseen
            del item.created_at
        if not getattr(item, "free", None):
            del item.free

        # Ratings
        if ratings := [
            i.to_model(ApiItemRating)
            for i in Rating.select(
                Rating.source,
                peewee.fn.sum(Rating.weight * Rating.rating).alias("sum"),
                peewee.fn.sum(Rating.weight).alias("total"),
            )
            .where(Rating.item == item_id)
            .group_by(Rating.source)
        ]:
            item.ratings = {
                i.source: round(i.sum / i.total, 1) for i in ratings if i.total
            }

        if loans and loans[0]:
            item.status = loans[0].status
            if auth:
                item.return_date = loans[0].stop
                # Filter own loans
                if not auth.has_right("item_manage"):
                    loans = [i for i in loans if i.user_id == auth.id]
                item.loans = [model_to_dict(i, recurse=False) for i in loans]

        return item


@router.get("/items/{item_id}/opengraph", tags=["item"], response_class=HTMLResponse)
def get_item_opengraph(item_id: int) -> str:
    "Render a public opengraph preview for bots"
    with db:
        item = Item.get_or_none(Item.id == item_id)
        if not item:
            raise HTTPException(404)
        return generate_opengraph(item)


def _parse_bases(raw: object) -> list[int]:
    "Normalize a bases payload (ids or {id, ...} objects) to a list of ids"
    if not isinstance(raw, list):
        raise HTTPException(400, "Invalid bases")
    ids: list[int] = []
    for entry in raw:
        raw_id: Any
        if isinstance(entry, dict):
            raw_id = cast(Any, entry).get("id")
        else:
            raw_id = cast(Any, entry)
        try:
            ids.append(int(raw_id))
        except TypeError, ValueError:
            raise HTTPException(400, "Invalid bases") from None
    return ids


def _check_bases(item_id: int, bases: list[int]) -> None:
    "Validate base game links (existence, no self-link)"
    if item_id in bases:
        raise HTTPException(400, "A game cannot extend itself")
    for base_id in bases:
        if not Item.get_or_none(Item.id == base_id):
            raise HTTPException(400, f"No such base game '{base_id}'")


def _replace_bases(item_id: int, bases: list[int]) -> None:
    "Replace all base game links of an item"
    _check_bases(item_id, bases)
    ItemExtension.delete().where(ItemExtension.extension == item_id).execute()
    for base_id in bases:
        ItemExtension.create(extension=item_id, base=base_id)


def _modif_pictures(
    item_id: int, oldpictures: list[str], pictures: list[str]
) -> list[str]:
    """Receive pictures (might be data), create and remove files"""

    # Build all movements
    newpictures = []
    for p in pictures:
        # Already existing pictures
        if not p.startswith("data:"):
            if p in oldpictures:
                newpictures.append(p)
                oldpictures.remove(p)
            continue

        # New pictures (base64-encoded bytes). Cap input size to prevent
        # memory/CPU exhaustion via huge payloads.
        if len(p) > _MAX_PICTURE_B64_LEN:
            raise HTTPException(413, "Picture too large")
        try:
            raw = base64.b64decode(p.split(",", 1)[1], validate=False)
        except (ValueError, IndexError) as e:
            raise HTTPException(400, "Invalid picture encoding") from e
        imgdata = io.BytesIO(raw)

        # Open and validate format/decompression-bomb safety.
        try:
            img = Image.open(imgdata)
            if img.format not in _ALLOWED_IMAGE_FORMATS:
                raise HTTPException(400, f"Unsupported image format: {img.format}")
            # Force decoding now so MAX_IMAGE_PIXELS / format errors raise here
            # rather than later in save().
            img.load()
        except (UnidentifiedImageError, Image.DecompressionBombError) as e:
            raise HTTPException(400, "Invalid or oversized image") from e
        image_max_dim = api.config.image_max_dim
        if (img.width > image_max_dim) or (img.height > image_max_dim):
            img.thumbnail((image_max_dim, image_max_dim))

        # Filename based on hash
        hash = hashlib.md5(img.tobytes()).hexdigest()  # noqa: S324
        filename = f"jeu_{item_id:05d}_{hash}.webp"
        if filename not in newpictures:
            img.save(f"{LUDO_STORAGE}/img/{filename}")
            img.thumbnail((api.config.thumb_dim, api.config.thumb_dim))
            img.save(f"{LUDO_STORAGE}/thumb/{filename}")
            newpictures.append(filename)

    # Remove all non-referenced pictures
    for p in oldpictures:
        print(f"Removing {p}")
        with contextlib.suppress(Exception):
            os.unlink(f"{LUDO_STORAGE}/img/{p}")
        with contextlib.suppress(Exception):
            os.unlink(f"{LUDO_STORAGE}/thumb/{p}")

    # Final structure for DB
    return newpictures


@router.post("/items/{item_id}", tags=["item"])
async def modify_item(
    item_id: int,
    request: Request,
    auth: Annotated[AuthUser, Depends(auth_user_required)],
):
    auth.check_right("item_manage")
    body = await request.json()

    # Avoid some properties
    params = {k: v for k, v in body.items() if k in Item._meta.fields}
    params = {k: v for k, v in params.items() if k not in ("id", "created_at")}

    # Checks
    if not (0 <= int(params.get("gametime") or 1) <= 360):
        raise HTTPException(400, "Invalid gametime")

    # Modify main object
    with db:
        # Previous item
        item = Item.get(id=item_id)

        # Add/remove/update pictures
        if "pictures" in params and (item.pictures != params["pictures"]):
            params["pictures"] = _modif_pictures(
                item_id, cast(list[str], item.pictures), params["pictures"]
            )

        # Date format
        if "lastseen" in params:
            params["lastseen"] = datetime.date.fromisoformat(params["lastseen"])

        if params:
            Item.update(**params).where(Item.id == item_id).execute()

        # Modify item links
        for i in body.get("links", []):
            names = [i["name"] for i in body["links"]]
            ItemLink.delete().where(
                ItemLink.item == item_id, ItemLink.name.not_in(names)
            ).execute()
            ItemLink.insert(
                item=item_id, name=i["name"], ref=i["ref"], extra=i.get("extra", {})
            ).on_conflict_replace().execute()

        # Modify item categories
        for i in body.get("categories", []):
            ItemCategory.delete().where(
                ItemCategory.item == item_id,
                ItemCategory.category.not_in(body["categories"]),
            ).execute()
            ItemCategory.insert(item=item_id, category=i).on_conflict_ignore().execute()

        # Modify base game links (extensions)
        if body.get("bases") is not None:
            _replace_bases(item_id, _parse_bases(body["bases"]))

            # Replace with expected format (ID + Name)
            all_ids = body["bases"]
            body["bases"] = [
                ApiItemIDName(id=b.id, name=b.name)
                for b in Item.select().where(Item.id.in_(all_ids))
            ]

    log_event(auth, f"Jeu '{item.name}' ({item.id}) modifié")

    return {"id": item.id}


@router.post("/items/{item_id}/rating", tags=["item"])
async def create_item_rating(
    item_id: int,
    request: Request,
    auth: Annotated[AuthUser, Depends(auth_user_required)],
):
    "Add rating"

    body = await request.json()
    source = body.get("source", "website")
    weight = body.get("weight", 1)

    if (source != "website" or weight != 1) and not auth.has_right("item_manage"):
        raise HTTPException(403)

    with db:
        if source in ("myludo", "bgg"):
            Rating.delete().where(
                Rating.item == item_id, Rating.source == source
            ).execute()
            for rating, nb in body.get("ratings").items():
                Rating.insert(
                    item=item_id, source=source, weight=nb, rating=rating
                ).execute()
        else:
            rating = body["rating"]
            Rating.replace(
                item=item_id, user=auth.id, weight=weight, rating=rating
            ).execute()


@router.post("/items/{item_id}/favorites", tags=["items"])
async def set_item_favorites(
    item_id: int,
    auth: Annotated[AuthUser, Depends(auth_user_required)],
):
    with db, contextlib.suppress(Exception):
        Favorite.create(user=auth.id, item=item_id)


@router.delete("/items/{item_id}/favorites", tags=["items"])
async def remove_item_favorites(
    item_id: int,
    auth: Annotated[AuthUser, Depends(auth_user_required)],
):
    with db, contextlib.suppress(Exception):
        Favorite.delete().where(
            Favorite.user == auth.id, Favorite.item == item_id
        ).execute()


@router.delete("/items/{item_id}", tags=["item"])
async def delete_item(
    item_id: int, auth: Annotated[AuthUser, Depends(auth_user_required)]
) -> Literal["OK"]:
    "Delete an item"
    auth.check_right("item_delete")
    with db:
        item = Item.get_or_none(Item.id == item_id)
        if not item:
            raise HTTPException(404)
        ItemExtension.delete().where(
            (ItemExtension.extension == item_id) | (ItemExtension.base == item_id)
        ).execute()
        item.delete_instance(recursive=True)

        # Now remove every picture
        for p in item.pictures:
            with contextlib.suppress(Exception):
                os.unlink(f"{LUDO_STORAGE}/img/{p}")
            with contextlib.suppress(Exception):
                os.unlink(f"{LUDO_STORAGE}/thumb/{p}")

        log_event(auth, f"Jeu '{item.name}' ({item.id}) supprimé")

        return "OK"


@router.get("/categories", tags=["categories"])
def get_categories() -> list[ApiItemCategory]:
    "Return all categories"
    with db:
        query = Category.select().order_by(Category.name)
        return [i.to_model(ApiItemCategory) for i in query]


@router.post("/categories", tags=["categories"])
async def create_category(
    name: Annotated[str, Body(embed=True)],
    auth: Annotated[AuthUser, Depends(auth_user_required)],
) -> ApiItemCategory:
    auth.check_right("item_manage")
    with db:
        return Category.create(name=name).to_model(ApiItemCategory)


@router.post("/categories/{cat_id}", tags=["categories"])
async def update_category(
    cat_id: int,
    name: Annotated[str, Body(embed=True)],
    auth: Annotated[AuthUser, Depends(auth_user_required)],
) -> ApiItemCategory:
    auth.check_right("item_manage")
    with db:
        cats = (
            Category.update(name=name)
            .where(Category.id == cat_id)
            .returning(Category)
            .execute()
        )
        return cats[0].to_model(ApiItemCategory)
