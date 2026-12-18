import datetime
from typing import Annotated, Literal, Self

from fastapi import APIRouter, Depends, HTTPException
from playhouse.shortcuts import model_to_dict
from pydantic import BaseModel, model_validator

import api
from api.pwmodels import BigItem, BigLoan, BigLoanItem, User, db
from api.system import AuthUser, auth_user_required

router = APIRouter()


class ApiBigLoan(BaseModel):
    id: int
    user_id: int | None = None
    name: str
    phone: str | None = None
    items: list[int] = []
    start: datetime.datetime
    stop: datetime.datetime | None = None
    start_admin: int | None = None
    stop_admin: int | None = None
    deposit: int
    cost: int
    comments: str | None = None
    status: Literal["request", "out", "in"]


class ApiBigLoanNew(BaseModel):
    "Incoming request to create/update a big loan"

    simulation: bool = False
    user_id: int | None = None
    name: str | None = None
    phone: str | None = None
    items: list[int] | None = None
    start: datetime.datetime | None = None
    stop: datetime.datetime | None = None
    start_admin: int | None = None
    stop_admin: int | None = None
    comments: str | None = None

    @model_validator(mode="after")
    def check_coherence(self) -> Self:
        # Required when not in simulation
        if not self.simulation and (
            not (self.start and self.stop and self.phone)
            or not (self.user_id or self.name)
        ):
            raise ValueError("Missing parameters")

        # Validate start/stop
        if self.start and self.start < datetime.datetime.now():
            raise ValueError("Start date in the past")
        if self.stop:
            if self.stop < datetime.datetime.now():
                raise ValueError("Stop date in the past")
            if self.start and self.stop < self.start:
                raise ValueError("Stop < Start")
        return self


class ApiBigLoanStartClose(BaseModel):
    comments: str | None = None


def _calculate_deposit(items_count: int) -> int:
    if items_count == 1:
        return api.config.pricing_big.deposit_single
    return (
        api.config.pricing_big.deposit_base
        + api.config.pricing_big.deposit_per_game * items_count
    )


def __resolve_items(item_ids: list[int]) -> list[BigItem]:
    "Search items in database"
    items = list(BigItem.select().where(BigItem.id.in_(item_ids) & BigItem.enabled))
    if len(items) != len(item_ids):
        raise HTTPException(400, "Cannot find all items")
    return items


def overlap_warnings(
    item_ids: list[int],
    date_start: datetime.date,
    date_stop: datetime.date | None,
    exclude_id: int | None = None,
) -> list[str]:
    "Warnings for items reserved by another big loan (status request or out) in the period"
    warnings = []
    if (not item_ids) or (not date_stop):
        return warnings

    placeholders = ",".join(["?"] * len(item_ids))
    # Item_ids are validated ints and placeholders are parametrized
    rows = db.execute_sql(
        "SELECT item.id, item.name, bigloan.id, bigloan.date_start, bigloan.date_stop "  # noqa: S608 - parametrized placeholders, validated int ids
        "FROM bigloanitem "
        "JOIN bigloan ON bigloanitem.bigloan_id = bigloan.id "
        "JOIN item ON bigloanitem.item_id = item.id "
        "WHERE bigloan.status != 'in' "
        f"AND bigloanitem.item_id IN ({placeholders})",
        item_ids,
    )
    start_txt = date_start.isoformat()
    stop_txt = date_stop.isoformat()
    for item_id, item_name, other_id, other_start, other_stop in rows.fetchall():
        if exclude_id and other_id == exclude_id:
            continue
        other_stop = other_stop or other_start
        # ISO dates compare fine as strings
        if (other_stop < start_txt) or (other_start > stop_txt):
            continue
        fmt = lambda d: datetime.date.fromisoformat(d).strftime("%d/%m/%Y")  # noqa: E731
        warnings.append(
            f"{item_name} (n°{item_id}) est déjà réservé sur un autre "
            f"emprunt (du {fmt(other_start)} au {fmt(other_stop)})"
        )
    return warnings


def __item_ids_of(bigloan_id: int) -> list[int]:
    "Ids of the games attached to a big loan"
    rows = db.execute_sql(
        "SELECT item_id FROM bigloanitem WHERE bigloan_id = ?", (bigloan_id,)
    )
    return [row[0] for row in rows.fetchall()]


def __items_of(bigloan_id: int) -> list[int]:
    return [
        i.item.id
        for i in BigLoanItem.select(BigLoanItem.item).where(
            BigLoanItem.loan == bigloan_id
        )
    ]


@router.get("/bigloans", tags=["bigloans"])
def get_bigloans(
    auth: Annotated[AuthUser, Depends(auth_user_required)], status: str | None = None
):
    "List big loans (newest first)"
    auth.check_right("loan_manage")
    with db:
        query = BigLoan.select().order_by(BigLoan.start.desc())
        if status:
            query = query.where(BigLoan.status == status)
        return [
            {
                **model_to_dict(bigloan, recurse=False),
                "user_name": bigloan.user.name if bigloan.user else None,
                "items": __items_of(bigloan.id),
            }
            for bigloan in query
        ]


@router.get("/bigloans/{bigloan_id}", tags=["bigloans"])
def get_bigloan(
    bigloan_id: int, auth: Annotated[AuthUser, Depends(auth_user_required)]
) -> ApiBigLoan:
    "Detail of one big loan with its games"
    auth.check_right("loan_manage")
    with db:
        bigloan = BigLoan.get_or_none(BigLoan.id == bigloan_id)
        if not bigloan:
            raise HTTPException(404)
        return bigloan.to_model(ApiBigLoan)


@router.patch("/bigloans/{bigloan_id}", tags=["bigloans"])
async def update_bigloan(
    bigloan_id: int,
    body: ApiBigLoanNew,
    auth: Annotated[AuthUser, Depends(auth_user_required)],
):
    auth.check_right("loan_manage")

    with db:
        loan = BigLoan.get_or_none(BigLoan.id == bigloan_id)
        if not loan:
            raise HTTPException(404)
        if loan.status == "in":
            raise HTTPException(400, "Loan already closed")
        if body.simulation:
            raise HTTPException(400, "Simulation not allowed in update")

        # If loan already started, prevent changing some fields
        if loan.status == "out":
            for i in ("user_id", "user_name", "items", "start", "start_admin"):
                if getattr(body, i) is not None:
                    raise HTTPException(
                        400, f"Not allowed to change '{i}' when loan is started"
                    )

        # Check if user exists
        user: User | None = None
        if body.user_id:
            user = User.get(User.id == body.user_id)
        active_subscription = user and user.subscription <= datetime.date.today()

        # Recalculate cost and deposit
        if body.items or body.user_id:
            items = __resolve_items(body.items or __items_of(loan.id))
            loan.deposit = _calculate_deposit(len(items))
            item_price = (
                api.config.pricing_big.members
                if active_subscription
                else api.config.pricing_big.non_members
            )
            loan.cost = item_price * len(items)

            # Free for admin
            if user and user.role == "admin":
                loan.deposit = loan.cost = 0

            # Update DB
            items_id = [i.id for i in items]
            BigLoanItem.delete().where(
                BigLoanItem.loan == loan.id, ~BigLoanItem.item._in(items_id)
            ).execute()
            for item in items:
                BigLoanItem.insert(loan=loan, item=item).on_conflict_ignore().execute()

        # Update DB
        loan.save()
        loan.update(**body.model_dump())

    return loan.to_model(ApiBigLoan)


@router.post("/bigloans/{bigloan_id}/start", tags=["bigloans"])
async def start_bigloan(
    auth: Annotated[AuthUser, Depends(auth_user_required)],
    bigloan_id: int,
    body: ApiBigLoanStartClose | None = None,
) -> ApiBigLoan:
    auth.check_right("loan_manage")

    with db:
        bigloan = BigLoan.get_or_none(BigLoan.id == bigloan_id)
        if not bigloan:
            raise HTTPException(404)
        if bigloan.status != "request":
            raise HTTPException(400, "Big loan already started")
        if not bigloan.stop:
            raise HTTPException(400, "Return date is required to start the loan")

        # Update lastseen on items
        items = __items_of(bigloan_id)
        today = datetime.date.today()
        BigItem.update(lastseen=today).where(BigItem.id.in_(items)).execute()

        # Update bigloan status
        bigloan.start = datetime.datetime.now()
        bigloan.status = "out"
        if body and body.comments:
            bigloan.comments = body.comments
        bigloan.save()

        loan = bigloan.to_model(ApiBigLoan)
        loan.items = items
        return loan


@router.post("/bigloans/{bigloan_id}/close", tags=["bigloans"])
async def close_bigloan(
    auth: Annotated[AuthUser, Depends(auth_user_required)],
    bigloan_id: int,
    body: ApiBigLoanStartClose | None = None,
) -> ApiBigLoan:
    auth.check_right("loan_manage")

    with db:
        bigloan = BigLoan.get_or_none(BigLoan.id == bigloan_id)
        if not bigloan:
            raise HTTPException(404)
        if bigloan.status != "out":
            raise HTTPException(400, "Big loan not started")

        # Update lastseen on items
        items = __items_of(bigloan_id)
        today = datetime.date.today()
        BigItem.update(lastseen=today).where(BigItem.id.in_(items)).execute()

        # Update bigloan status
        bigloan.status = "in"
        bigloan.stop = datetime.datetime.now()
        if body and body.comments:
            bigloan.comments = body.comments
        bigloan.save()

        loan = bigloan.to_model(ApiBigLoan)
        loan.items = items
        return loan


@router.delete("/bigloans/{bigloan_id}", tags=["bigloans"])
def delete_bigloan(
    bigloan_id: int, auth: Annotated[AuthUser, Depends(auth_user_required)]
) -> Literal["OK"]:
    "Delete a big loan (only while Demande)"
    auth.check_right("loan_delete")
    with db:
        bigloan = BigLoan.get_or_none(BigLoan.id == bigloan_id)
        if not bigloan:
            raise HTTPException(404)
        if bigloan.status != "request":
            raise HTTPException(400, "Cannot delete a started big loan")
        bigloan.delete_instance(recursive=True)
        return "OK"


@router.post("/bigloans", tags=["bigloans"])
async def create_bigloan(
    body: ApiBigLoanNew, auth: Annotated[AuthUser, Depends(auth_user_required)]
) -> ApiBigLoan:
    "Create a big loan (or simulate it, without writing in the DB)"
    auth.check_right("loan_manage")

    user: User | None = None
    with db:
        # Resolve user
        if body.user_id:
            user = User.get_or_none(User.id == body.user_id)
            if not user:
                raise HTTPException(400, "Cannot find user")

        active_subscription = user and user.subscription <= datetime.date.today()

        # Resolve items (May raise HTTP 400)
        items = __resolve_items(body.items or [])

        # Calculate deposit and cost
        deposit = _calculate_deposit(len(items))
        item_price = (
            api.config.pricing_big.members
            if active_subscription
            else api.config.pricing_big.non_members
        )
        cost: float = item_price * len(items)

        # Free for admin
        if user and user.role == "admin":
            deposit = cost = 0

        obj = ApiBigLoan(
            id=0,
            user_id=user.id if user else None,
            name=body.name or (user.name if user and user.name else "Inconnu"),
            phone=body.phone,
            start=body.start or datetime.datetime.now(),
            stop=body.stop,
            start_admin=body.start_admin,
            stop_admin=body.stop_admin,
            deposit=deposit,
            cost=cost,
            comments=body.comments,
            items=[i.id for i in items],
            status="request",
        )

        # Create DB entries
        if not body.simulation:
            bigloan = BigLoan.create(
                user=user,
                name=obj.name,
                phone=obj.phone,
                start=obj.start,
                stop=obj.stop,
                start_admin=obj.start_admin,
                stop_admin=obj.stop_admin,
                deposit=obj.deposit,
                cost=obj.cost,
                comment_start=obj.comments,
                items=obj.items,
            )
            for item in obj.items:
                BigLoanItem.create(loan=bigloan, item=item)

            obj.id = bigloan.id
        return obj

    # with db:
    #     warnings = overlap_warnings(
    #         [i.id for i in items], request.start, request.stop, exclude_id=bigloan.id if not request.simulation else None
    #     )
    # ret_values["warnings"] = warnings
    # return ret_values
