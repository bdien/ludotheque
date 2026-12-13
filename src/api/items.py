import collections
import contextlib
import csv
import datetime
import io
import itertools
from typing import Annotated, Any, Literal, cast

import peewee
from fastapi import APIRouter, Body, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, PlainTextResponse
from pydantic import BaseModel, ConfigDict, Field

from api.items_common import (
    find_next_itemid,
    generate_opengraph,
    pictures_modif,
)
from api.loans import ApiLoan
from api.pwmodels import (
    BigItem,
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
    extra: ApiItemLinkExtra | None = None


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
    name: str | None = Field(max_length=1024, default=None)
    description: str | None = Field(max_length=10000, default=None)
    gametime: int | None = None
    content: list[str] | None = None
    pictures: list[str] | None = None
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
    lastseen: datetime.date | None = None


class ApiItemNewResponse(BaseModel):
    id: int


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

    if not request.name:
        raise HTTPException(400, "Name is required")

    with db:
        try:
            # Assign an ID (bot taken by a bigitem)
            item = Item.create(
                id=find_next_itemid(),
                **request.model_dump(exclude_unset=True, exclude={"pictures"}),
            )

            # Add pictures
            if pictures := request.pictures:
                item.pictures = pictures_modif(
                    item.id, cast(list[str], item.pictures), pictures
                )  # ty: ignore[invalid-assignment]
                item.save()

            # Insert item links
            for i in request.links or []:
                ItemLink.insert(
                    item=item,
                    name=i.name,
                    ref=i.ref,
                    extra=i.extra.model_dump() if i.extra else {},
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
        bigitems = (
            BigItem.select(BigItem.id, BigItem.lastseen)
            .where(BigItem.lastseen < start, BigItem.enabled)
            .order_by(BigItem.lastseen.asc())
        )
        ret.append(
            ApiItemLastSeenGroup(
                name="big",
                length=len(list(bigitems)),
                items=[i.id for i in bigitems],
            )
        )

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
                item.loans = [i.to_model(ApiLoan) for i in loans]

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


@router.post("/items/{item_id}", tags=["item"])
async def modify_item(
    item_id: int,
    request: ApiItemNew,
    auth: Annotated[AuthUser, Depends(auth_user_required)],
) -> ApiItemNewResponse:
    auth.check_right("item_manage")

    # Modify main object
    with db:
        # Previous item
        item = Item.get(id=item_id)

        # Add/remove/update pictures
        if request.pictures is not None:
            request.pictures = pictures_modif(item_id, item.pictures, request.pictures)

        # Update main fields
        if towrite := request.model_dump(
            exclude_unset=True, exclude={"links", "categories", "bases"}
        ):
            Item.update(**towrite).where(Item.id == item_id).execute()

        # Modify item links
        if request.links is not None:
            names = [i.name for i in request.links]
            ItemLink.delete().where(
                ItemLink.item == item_id, ItemLink.name.not_in(names)
            ).execute()
            for i in request.links:
                ItemLink.insert(
                    item=item_id,
                    name=i.name,
                    ref=i.ref,
                    extra=i.extra.model_dump() if i.extra else {},
                ).on_conflict_replace().execute()

        # Modify item categories
        if request.categories is not None:
            ItemCategory.delete().where(
                ItemCategory.item == item_id,
                ItemCategory.category.not_in(request.categories),
            ).execute()
            for i in request.categories:
                ItemCategory.insert(
                    item=item_id, category=i
                ).on_conflict_ignore().execute()

        # Modify base game links (extensions)
        if request.bases is not None:
            _replace_bases(item_id, _parse_bases(request.bases))

    log_event(auth, f"Jeu '{item.name}' ({item.id}) modifié")

    return ApiItemNewResponse(id=item.id)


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
        pictures_modif(item.id, item.pictures, [])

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
