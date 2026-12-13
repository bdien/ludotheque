import contextlib
import csv
import datetime as dt
import io
import os
from typing import Annotated, Literal

import peewee
import pydantic
from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.responses import HTMLResponse
from playhouse.shortcuts import model_to_dict

from api.items_common import find_next_itemid, generate_opengraph, pictures_modif
from api.pwmodels import (
    BigItem,
    BigLoan,
    BigLoanItem,
    db,
)
from api.system import AuthUser, auth_user, auth_user_required, log_event

LUDO_STORAGE = os.getenv("LUDO_STORAGE", "../../storage").removesuffix("/")

router = APIRouter()


class ApiBigItem(pydantic.BaseModel):
    id: int
    name: str
    description: str | None = None
    enabled: bool = True
    players_min: int | None
    players_max: int | None
    created_at: dt.date
    lastseen: dt.date | None = None
    loanstop: str | None = None
    content: list[str] | None = None
    pictures: list[str] | None = None
    status: Literal["out", "in"]
    return_date: dt.datetime | None = None
    notes: str | None = None


class ApiBigItemNew(pydantic.BaseModel):
    name: str | None = None
    description: str | None = None
    enabled: bool | None = True
    players_min: int | None = None
    players_max: int | None = None
    lastseen: dt.date | None = None
    content: list[str] | None = None
    pictures: list[str] | None = None
    notes: str | None = None


class ApiBigItemNewResponse(pydantic.BaseModel):
    id: int


class ApiBigItemResponse(ApiBigItem):
    pass


@router.get("/bigitems/export", tags=["bigitems"])
def export_items(auth: Annotated[AuthUser, Depends(auth_user_required)]):
    "Export all big items as a CSV"

    auth.check_right("item_manage")

    f = io.StringIO()
    csvwriter = csv.DictWriter(
        f,
        ["id", "name", "enabled", "created_at", "status"],
        extrasaction="ignore",
        delimiter=";",
    )
    csvwriter.writeheader()

    # Subquery, all item loaned
    loan = BigLoan.alias()
    last_loan_id = (
        BigLoanItem.select(BigLoanItem.loan)
        .join(loan, on=(BigLoanItem.loan == loan.id))
        .where(BigLoanItem.item == BigItem.id, loan.status.in_(["out", "in"]))
        .order_by(loan.start.desc(), loan.id.desc())
        .limit(1)
    )

    # Left join with the subquery
    query = BigItem.select(
        BigItem,
        peewee.fn.COALESCE(BigLoan.status, "in").alias("status"),
    ).join(BigLoan, peewee.JOIN.LEFT_OUTER, on=(BigLoan.id == last_loan_id))

    with db:
        for u in query.dicts().iterator():
            csvwriter.writerow(u)
        return Response(f.getvalue(), media_type="text/csv")


@router.post("/bigitems", tags=["bigitems"])
async def create_item(
    request: ApiBigItemNew,
    auth: Annotated[AuthUser, Depends(auth_user_required)],
) -> ApiBigItemNewResponse:
    "Create a big item"

    auth.check_right("item_create")

    if not request.name:
        raise HTTPException(400, "Name is required")

    with db:
        try:
            # Assign an ID (not taken by an item or another big item)
            item = BigItem.create(
                id=find_next_itemid(),
                **request.model_dump(exclude_unset=True, exclude={"pictures"}),
            )

            # Add pictures
            if pictures := request.pictures:
                item.pictures = pictures_modif(  # ty: ignore[invalid-assignment]
                    item.id, [], pictures
                )
                item.save()

            log_event(auth, f"Grand jeu '{item.name}' ({item.id}) créé")

            return ApiBigItemNewResponse(id=item.id)
        except peewee.IntegrityError as e:
            raise HTTPException(500, str(e)) from e


@router.get("/bigitems/{item_id}", tags=["bigitems"], response_model_exclude_none=True)
def get_item(
    item_id: int,
    auth: Annotated[AuthUser | None, Depends(auth_user)],
) -> ApiBigItem:
    "Get the details about a specific big item"

    with db:
        item = (
            BigItem.select(
                BigItem.id,
                BigItem.name,
                BigItem.enabled,
                BigItem.players_min,
                BigItem.players_max,
                BigItem.created_at,
                BigItem.content,
                BigItem.pictures,
                BigItem.description,
                BigItem.lastseen,
                BigItem.notes,
            )
            .where(BigItem.id == item_id)
            .get_or_none()
        )
        if not item:
            raise HTTPException(404)

        last_loan = (
            BigLoan.select()
            .join(BigLoanItem)
            .where(BigLoanItem.item == item_id, BigLoan.status.in_(["out", "in"]))
            .order_by(BigLoan.start.desc())
            .first()
        )

        ret = ApiBigItemResponse(
            status=(last_loan and last_loan.status) or "in",
            **model_to_dict(item, recurse=False),
        )
        if auth and auth.has_right("item_manage"):
            ret.return_date = (
                last_loan.stop if last_loan and last_loan.status == "out" else None
            )
        else:
            ret.notes = None

        return ret


@router.get("/bigitems", tags=["bigitems"], response_model_exclude_none=True)
def get_items(
    auth: Annotated[AuthUser | None, Depends(auth_user)],
    nb: int = 0,
    q: str | None = None,
) -> list[ApiBigItem]:
    "Retrieve all the big items"

    loan = BigLoan.alias()
    last_loan_id = (
        BigLoanItem.select(BigLoanItem.loan)
        .join(loan, on=(BigLoanItem.loan == loan.id))
        .where(BigLoanItem.item == BigItem.id, loan.status.in_(["out", "in"]))
        .order_by(loan.start.desc(), loan.id.desc())
        .limit(1)
    )
    can_manage = auth is not None and auth.has_right("item_manage")

    columns = (
        BigItem.id,
        BigItem.name,
        BigItem.enabled,
        BigItem.players_min,
        BigItem.players_max,
        BigItem.created_at,
        peewee.fn.COALESCE(BigLoan.status, "in").alias("status"),
    )
    if can_manage:
        columns += (
            BigItem.lastseen,
            peewee.Case(None, ((BigLoan.status == "out", BigLoan.stop),)).alias(
                "return_date"
            ),
        )
    query = BigItem.select(*columns).join(
        BigLoan, peewee.JOIN.LEFT_OUTER, on=(BigLoan.id == last_loan_id)
    )
    if nb:
        query = query.limit(nb)
    if q:
        query = query.where((BigItem.name ** f"%{q}%") | (BigItem.id ** f"%{q}%"))

    with db:
        return [ApiBigItem(**item) for item in query.dicts().iterator()]


@router.get(
    "/bigitems/{item_id}/opengraph", tags=["bigitems"], response_class=HTMLResponse
)
def get_item_opengraph(item_id: int):
    "Render a public opengraph preview for bots"

    with db:
        item = BigItem.get_or_none(BigItem.id == item_id)
        if not item:
            raise HTTPException(404)
        return generate_opengraph(item)


@router.delete("/bigitems/{item_id}", tags=["bigitems"])
async def delete_item(
    item_id: int, auth: Annotated[AuthUser, Depends(auth_user_required)]
) -> str:
    "Delete a big item"

    auth.check_right("item_delete")
    with db:
        item = BigItem.get_or_none(BigItem.id == item_id)
        if not item:
            raise HTTPException(404)
        item.delete_instance(recursive=True)

        # Now remove every picture
        for p in item.pictures:
            with contextlib.suppress(Exception):
                os.unlink(f"{LUDO_STORAGE}/img/{p}")
            with contextlib.suppress(Exception):
                os.unlink(f"{LUDO_STORAGE}/thumb/{p}")

        log_event(auth, f"Grand Jeu '{item.name}' ({item.id}) supprimé")

        return "OK"


@router.post("/bigitems/{item_id}", tags=["item"])
async def modify_item(
    item_id: int,
    request: ApiBigItemNew,
    auth: Annotated[AuthUser, Depends(auth_user_required)],
) -> ApiBigItemNewResponse:
    auth.check_right("item_manage")

    # Modify main object
    with db:
        # Previous item
        item = BigItem.get(id=item_id)

        # Add/remove/update pictures
        if request.pictures is not None:
            request.pictures = pictures_modif(item_id, item.pictures, request.pictures)

        if towrite := request.model_dump(exclude_unset=True):
            BigItem.update(**towrite).where(BigItem.id == item_id).execute()

    log_event(auth, f"Grand jeu '{item.name}' ({item.id}) modifié")

    return ApiBigItemNewResponse(id=item.id)
