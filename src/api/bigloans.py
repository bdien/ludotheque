import datetime
import logging
from typing import Annotated, Literal, Self

import pydantic
from fastapi import APIRouter, Depends, HTTPException, Request
from playhouse.shortcuts import model_to_dict

import api
from api.pwmodels import BigLoan, Item, Loan, User, db
from api.system import AuthUser, auth_user_required

router = APIRouter()


class BigloanCreation(pydantic.BaseModel):
    simulation: bool = False
    user_id: int | None = None
    user_name: str | None = None
    user_phone: str | None = None
    is_association: bool | None = None
    items: list[int]
    start: datetime.datetime | None = None
    stop: datetime.datetime | None = None
    start_admin: int | None = None
    stop_admin: int | None = None
    comments: str | None = None

    @pydantic.model_validator(mode="after")
    def check_coherence(self) -> Self:
        # Required when not in simulation
        if not self.simulation and (
            not (self.start and self.stop and self.user_phone)
            or not (self.user_id or self.user_name)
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


class BigloanAnswer(pydantic.BaseModel):
    id: int
    user_id: int | None = None
    name: str
    phone: str | None = None
    items: list[int]
    start: datetime.datetime
    stop: datetime.datetime | None = None
    start_admin: int | None = None
    stop_admin: int | None = None
    deposit: int
    cost: int
    subscription_cost: int = 0
    comments: str | None = None
    status: Literal["request", "out", "in"]


def _calculate_deposit(items_count: int) -> int:
    if items_count == 1:
        return api.config.pricing_big.deposit_single
    return (
        api.config.pricing_big.deposit_base
        + api.config.pricing_big.deposit_per_game * items_count
    )


def _calculate_cost(is_association: bool, items_count: int) -> float:
    if is_association:
        return api.config.pricing_big.associations * items_count
    return api.config.pricing_big.regular * items_count


def __parse_date(value) -> datetime.date:
    try:
        return datetime.date.fromisoformat(value)
    except (TypeError, ValueError) as e:
        logging.warning("Invalid date '%s'", value)
        raise HTTPException(400, "Invalid date") from e


def __parse_hour(value) -> datetime.time | None:
    "Parse an hour 'HH:MM'. None or empty string means no hour"
    if value in (None, ""):
        return None
    try:
        return datetime.time.fromisoformat(value)
    except (TypeError, ValueError) as e:
        logging.warning("Invalid hour '%s'", value)
        raise HTTPException(400, "Invalid hour") from e


def __validate_body_user(body: dict) -> User | None:
    "Check the borrower user (registered member) and default the name from it"

    user = None
    if body.get("user"):
        user = User.get_or_none(User.id == body["user"])
        if not user:
            logging.error("Borrower user '%s' not matching", body["user"])
            raise HTTPException(400, "No such user")

    # Anonymous borrower: name is mandatory. Registered: name comes from the user.
    if not body.get("name") and user:
        body["name"] = user.name
    if not body.get("name"):
        logging.error("Missing borrower name")
        raise HTTPException(400, "Missing parameter 'name'")

    return user


def __resolve_items(item_ids: list[int]) -> list[Item]:
    "Search items in database"
    items = list(Item.select().where(Item.id.in_(item_ids) & Item.big & Item.enabled))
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
            f"gros emprunt (du {fmt(other_start)} au {fmt(other_stop)})"
        )
    return warnings


def __item_ids_of(bigloan_id: int) -> list[int]:
    "Ids of the games attached to a big loan"
    rows = db.execute_sql(
        "SELECT item_id FROM bigloanitem WHERE bigloan_id = ?", (bigloan_id,)
    )
    return [row[0] for row in rows.fetchall()]


def __items_of(bigloan_id: int) -> list[dict]:
    "Games attached to a big loan: [{item id, name}]"
    rows = db.execute_sql(
        """
        SELECT item.id, item.name
        FROM bigloanitem
        JOIN item ON bigloanitem.item_id = item.id
        WHERE bigloanitem.bigloan_id = ?
        ORDER BY item.id
        """,
        (bigloan_id,),
    )
    return [
        {"id": item_id, "name": item_name} for (item_id, item_name) in rows.fetchall()
    ]


@router.get("/bigloans", tags=["bigloans"])
def get_bigloans(
    auth: Annotated[AuthUser, Depends(auth_user_required)], status: str | None = None
):
    "List big loans (newest first, optional status filter)"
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
):
    "Detail of one big loan with its games"
    auth.check_right("loan_manage")
    with db:
        bigloan = BigLoan.get_or_none(BigLoan.id == bigloan_id)
        if not bigloan:
            raise HTTPException(404)
        return {
            **model_to_dict(bigloan, recurse=False),
            "user_name": bigloan.user.name if bigloan.user else None,
            "items": __items_of(bigloan_id),
        }


FIELDS_FULL = (
    "name",
    "phone",
    "user",
    "date_start",
    "hour_start",
    "date_stop",
    "hour_stop",
    "admin_start",
    "admin_return",
    "deposit",
    "cost",
    "comment_start",
    "items",
)
# While "En cours", only the return moment and the return comment are editable
FIELDS_OUT = ("date_stop", "hour_stop", "comment_return")


def __common_updates(body: dict) -> dict:
    "Fields that can be edited in every (non closed) status"
    updates: dict = {}
    if "phone" in body:
        updates["phone"] = body["phone"]
    if "comment_return" in body:
        updates["comment_return"] = body["comment_return"] or None
    if "date_stop" in body:
        updates["date_stop"] = (
            __parse_date(body["date_stop"]) if body["date_stop"] else None
        )
    if "hour_stop" in body:
        updates["hour_stop"] = __parse_hour(body["hour_stop"])
    if "deposit" in body:
        updates["deposit"] = body["deposit"]
    if "cost" in body:
        updates["cost"] = body["cost"]
    if "comment_start" in body:
        updates["comment_start"] = body["comment_start"] or None
    return updates


def __full_updates(body: dict) -> tuple[dict, list[Item] | None]:
    """Fields only editable while « Demande ».

    Returns the field updates and the new items (None when the body has no "items").
    """
    updates: dict = {}
    if body.get("date_start"):
        updates["date_start"] = __parse_date(body["date_start"])
    if "hour_start" in body:
        updates["hour_start"] = __parse_hour(body["hour_start"])
    if "name" in body:
        updates["name"] = body["name"]

    if "user" in body:
        user = None
        if body["user"]:
            user = User.get_or_none(User.id == body["user"])
            if not user:
                raise HTTPException(400, "No such user")
            if not body.get("name"):
                updates["name"] = user.name
        updates["user"] = user

    for field in ("admin_start", "admin_return"):
        if field in body:
            updates[field] = body.get(field) or None

    items = None
    if "items" in body:
        items = __resolve_items(body["items"] or [])
        if not items:
            raise HTTPException(400, "At least one game is required")
    return updates, items


@router.patch("/bigloans/{bigloan_id}", tags=["bigloans"])
async def update_bigloan(
    bigloan_id: int,
    request: Request,
    auth: Annotated[AuthUser, Depends(auth_user_required)],
):
    """Update a big loan (or simulate the update, without writing in the DB).

    While "Demande": all fields. While "En cours": only the return moment
    and the return comment. Once "Clôturée": nothing.
    """
    auth.check_right("loan_manage")
    body = await request.json()
    simulation = body.get("simulation", False)

    with db:
        bigloan = BigLoan.get_or_none(BigLoan.id == bigloan_id)
        if not bigloan:
            raise HTTPException(404)
        if bigloan.status == "in":
            raise HTTPException(400, "Loan already closed")

        allowed = FIELDS_FULL if bigloan.status == "request" else FIELDS_OUT
        illegal = [k for k in body if k not in allowed and k not in ("simulation",)]
        if illegal:
            logging.error(
                "Fields not modifiable while '%s': %s", bigloan.status, illegal
            )
            raise HTTPException(400, f"Fields not modifiable: {', '.join(illegal)}")

        updates = __common_updates(body)
        items = None
        if bigloan.status == "request":
            full_updates, items = __full_updates(body)
            updates |= full_updates

        if (
            updates.get("date_start")
            and updates.get("date_stop")
            and (updates["date_stop"] < updates["date_start"])
        ):
            raise HTTPException(400, "Return date before pickup date")

        if not simulation:
            if updates:
                BigLoan.update(updates).where(BigLoan.id == bigloan_id).execute()
            if items is not None:
                # __replace_items(bigloan_id, items)
                pass

            # Sync the regular loan rows with a modified return date
            # new_stop = updates.get("date_stop")
            # if bigloan.status == "out" and new_stop:
            #     Loan.update(stop=new_stop).where(
            #         Loan.bigloan == bigloan_id, Loan.status == "out"
            #     ).execute()

        fresh = BigLoan.get_by_id(bigloan_id)
        result = {
            **model_to_dict(fresh, recurse=False),
            "items": __items_of(bigloan_id),
        }
        logging.warning(result)
        if simulation and items is not None:
            # Simulation with new games: suggest the recalculated deposit
            result["deposit"] = _calculate_deposit(len(items))
        result["warnings"] = overlap_warnings(
            [i["id"] for i in result["items"]],
            fresh.start,
            fresh.stop,
            exclude_id=bigloan_id,
        )
    return result


@router.post("/bigloans/{bigloan_id}/start", tags=["bigloans"])
def start_bigloan(
    bigloan_id: int, auth: Annotated[AuthUser, Depends(auth_user_required)]
):
    """Start a big loan: create regular Loan rows so the games are marked loaned.

    The regular loans stop on the planned big loan return date. No Ledger entry.
    """
    auth.check_right("loan_manage")
    with db:
        bigloan = BigLoan.get_or_none(BigLoan.id == bigloan_id)
        if not bigloan:
            raise HTTPException(404)
        if bigloan.status != "request":
            raise HTTPException(400, "Big loan already started")

        now = datetime.datetime.now()
        if not bigloan.stop:
            raise HTTPException(400, "Return date is required to start the loan")
        for item_id in __item_ids_of(bigloan_id):
            # Forget any regular loan on that same item
            Loan.update({"status": "in", "stop": now}).where(
                Loan.item == item_id, Loan.status == "out"
            ).execute()
            Loan.create(
                user=bigloan.user,
                bigloan=bigloan,
                item=item_id,
                stop=bigloan.stop,
                status="out",
            )

        bigloan.status = "out"
        bigloan.save()
        return {
            **model_to_dict(bigloan, recurse=False),
            "items": __items_of(bigloan_id),
        }


@router.post("/bigloans/{bigloan_id}/close", tags=["bigloans"])
async def close_bigloan(
    bigloan_id: int,
    request: Request,
    auth: Annotated[AuthUser, Depends(auth_user_required)],
):
    """Close a big loan: its regular loans are returned, status becomes Clôturée."""
    auth.check_right("loan_manage")
    body = await request.json() if (await request.body()) else {}

    with db:
        bigloan = BigLoan.get_or_none(BigLoan.id == bigloan_id)
        if not bigloan:
            raise HTTPException(404)
        if bigloan.status != "out":
            raise HTTPException(400, "Big loan not started")

        today = datetime.date.today()

        # Return the regular loans created by the start
        # Loan.update({"status": "in", "stop": today}).where(
        #     Loan.bigloan == bigloan_id, Loan.status == "out"
        # ).execute()

        # Items are back at the ludotheque
        for item_id in __item_ids_of(bigloan_id):
            Item.update(lastseen=today).where(Item.id == item_id).execute()

        bigloan.status = "in"
        if body.get("comments"):
            bigloan.comments = body["comments"]
        bigloan.save()
        return {
            **model_to_dict(bigloan, recurse=False),
            "items": __items_of(bigloan_id),
        }


@router.delete("/bigloans/{bigloan_id}", tags=["bigloans"])
def delete_bigloan(
    bigloan_id: int, auth: Annotated[AuthUser, Depends(auth_user_required)]
):
    "Delete a big loan (only while Demande)"
    auth.check_right("loan_delete")
    with db:
        bigloan = BigLoan.get_or_none(BigLoan.id == bigloan_id)
        if not bigloan:
            raise HTTPException(404)
        if bigloan.status != "request":
            raise HTTPException(400, "Cannot delete a started big loan")
        bigloan.delete_instance(recursive=True)
        return {"status": "OK"}


@router.post("/bigloans", tags=["bigloans"])
async def create_bigloan(
    auth: Annotated[AuthUser, Depends(auth_user_required)], request: BigloanCreation
):
    "Create a big loan (or simulate it, without writing in the DB)"
    auth.check_right("loan_manage")

    user: User | None = None
    with db:
        # Resolve user
        if request.user_id:
            user = User.get_or_none(User.id == request.user_id)
            if not user:
                raise HTTPException(400, "Cannot find user")
            request.user_name = user.name

        # Does the user needs to get a subscription
        need_subscription = not user or user.subscription <= datetime.date.today()

        # Resolve items
        items = __resolve_items(request.items)

        # Calculate deposit and cost
        deposit = _calculate_deposit(len(items))
        cost: float = 0
        if user and user.role != "admin":
            is_asso = (user.role == "association") or bool(request.is_association)
            cost = _calculate_cost(is_asso, len(items))

        obj = BigloanAnswer(
            id=0,
            user_id=user.id if user else None,
            name=request.user_name or "Inconnu",
            phone=request.user_phone,
            start=request.start or datetime.datetime.now(),
            stop=request.stop,
            start_admin=request.start_admin,
            stop_admin=request.stop_admin,
            deposit=deposit,
            cost=cost,
            subscription_cost=api.config.pricing.yearly if need_subscription else 0,
            comments=request.comments,
            items=[i.id for i in items],
            status="request",
        )

        # Create DB entries
        if not request.simulation:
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
                subscription_cost=obj.subscription_cost,
                comment_start=obj.comments,
                items=obj.items,
            )
            obj.id = bigloan.id
        return obj

    # with db:
    #     warnings = overlap_warnings(
    #         [i.id for i in items], request.start, request.stop, exclude_id=bigloan.id if not request.simulation else None
    #     )
    # ret_values["warnings"] = warnings
    # return ret_values
