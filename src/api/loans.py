import datetime as dt
import logging
from typing import Annotated, Literal, cast

import peewee
from fastapi import APIRouter, Depends, HTTPException, Request
from playhouse.shortcuts import model_to_dict
from pydantic import BaseModel, Field

import api
from api.pwmodels import Item, ItemExtension, Ledger, Loan, User, db
from api.system import AuthUser, auth_user_required
from api.tools import get_next_saturday, is_holiday

router = APIRouter()


class ApiLoan(BaseModel):
    "Full representation of a loan"

    id: int
    user: Annotated[
        int | None,
        Field(
            description="Emprunteur (Vide si supprimé)",
            examples=[3, 66, None],
        ),
    ]
    item: int
    start: dt.date
    stop: dt.date
    status: str
    extended: int


@router.get("/loans", tags=["loans"])
def get_loans(auth: Annotated[AuthUser, Depends(auth_user_required)]) -> list[ApiLoan]:
    "Retourne tous les prêts depuis 1 an"
    auth.check_right("loan_manage")

    twoyears = dt.date.today() - dt.timedelta(days=365)
    loans = Loan.select().where(Loan.stop > twoyears).order_by(Loan.stop, Loan.user)
    with db:
        return [i.to_model(ApiLoan) for i in loans]


@router.get("/loans/late", tags=["loans"])
def get_loans_late(
    auth: Annotated[AuthUser, Depends(auth_user_required)], mindays: int = 0
) -> list[ApiLoan]:
    "Retourne tous les prêts en retard"
    auth.check_right("loan_manage")
    stop_date = dt.date.today() - dt.timedelta(days=mindays)

    loans = Loan.select().order_by(Loan.stop, Loan.user)
    loans = loans.where(Loan.status == "out", Loan.stop < stop_date)

    with db:
        return [i.to_model(ApiLoan) for i in loans]


def __calculate_loan_stop_date(summer_mode: bool = False) -> dt.date:
    "Calculate the stop date for a new loan, based on the next opening saturday + LOAN_WEEKS"

    today = dt.date.today()
    loan_duration_weeks = (
        api.config.loan_weeks_summer if summer_mode else api.config.loan_weeks
    )
    theorical_date = today + dt.timedelta(days=7 * loan_duration_weeks)

    # Adjusted for public holidays
    adjusted = get_next_saturday(theorical_date)

    # If the jump is huge, check for the opening before the theorical date
    if not summer_mode and (adjusted - theorical_date).days > 30:
        while theorical_date > today:
            if not is_holiday(theorical_date):
                return theorical_date
            theorical_date -= dt.timedelta(days=7)

    return adjusted


def __get_item_price(item: Item) -> float:
    "Calculate the price for a given item"
    # Free items have no cost
    if item.free:
        return 0
    # Summer mode: Slightly more expensive but for longer
    if api.config.summer_mode:
        return api.config.pricing.regular_summer
    # Regular pricing
    return api.config.pricing.regular


@router.post("/loans", tags=["loans"])
async def create_loan(
    request: Request, auth: Annotated[AuthUser, Depends(auth_user_required)]
):
    auth.check_right("loan_create")
    body = await request.json()
    for i in "user", "items":
        if i not in body:
            logging.error("Missing parameter '%s'", i)
            raise HTTPException(400, f"Missing parameter '{i}'")

    with db:
        user = User.get_or_none(User.id == body["user"])
        if not user:
            logging.error("User '%s' not matching", body["user"])
            raise HTTPException(400, "No such user")

        # List of items already borrowed by the user
        user_items_borrowed = (
            loan.item_id  # ty: ignore[missing-attribute]
            for loan in Loan.select(Loan.item).where(
                Loan.user == user, Loan.status == "out"
            )
        )

        # Final stop date
        summer_mode: bool = api.config.summer_mode
        loan_stop_date = __calculate_loan_stop_date(summer_mode)

        # Will contains the final prices for all items + subscription + card
        final_prices = body["items"].copy()

        # Special cases (Yearly subscription (-1) / Fill loan card (-2))
        if subscription := -1 in body["items"]:
            final_prices[final_prices.index(-1)] = (
                api.config.pricing.yearly if (user.role != "admin") else 0
            )
            body["items"].remove(-1)
        if fillcard := -2 in body["items"]:
            final_prices[final_prices.index(-2)] = api.config.pricing.card
            body["items"].remove(-2)
        simulation = body.get("simulation", False)

        # Regular items
        try:
            items: list[Item] = [Item.get(Item.id == i) for i in body["items"]]
        except peewee.DoesNotExist as e:
            logging.error("Cannot find some items")
            raise HTTPException(400, "Cannot find some items") from e

        # Check if any item was already borrowed by the same user
        if any(item.id in user_items_borrowed for item in items):
            logging.error("items are already borrowed by the user")
            raise HTTPException(400, "Some items are already borrowed by the same user")

        # Money to pay from "real" money in any case (Subscription and card)
        subscription_realmoney = (
            api.config.pricing.yearly if (subscription and user.role != "admin") else 0
        )
        topay_realmoney = subscription_realmoney
        if fillcard:
            topay_realmoney += api.config.pricing.card

            # Simulate new user card
            user.credit += api.config.pricing.card_value

        # Now calculate how much is taken from the card and how much is remaining
        cost_items = [__get_item_price(i) for i in items]
        # Extensions borrowed together with one of their base games are free
        # (direct link only, same cart only)
        if items:
            cart_ids = {i.id for i in items}

            # Find all base items linked to the extensions in the cart and build
            # a dictionary mapping extension IDs to their base item IDs
            ext_base = cast(
                list[tuple[int, int]],
                list(
                    ItemExtension.select(ItemExtension.extension, ItemExtension.base)
                    .where(ItemExtension.extension.in_(items))
                    .tuples()
                ),
            )

            # Now, modify cost_items
            free_ids = {ext for ext, base in ext_base if base in cart_ids}
            if free_ids:
                cost_items = [
                    0 if i.id in free_ids else c
                    for i, c in zip(items, cost_items, strict=True)
                ]
        # Benevole/Admin: nullify item prices
        if user.role in ("admin", "benevole"):
            cost_items = [0] * len(cost_items)
        total_costitems = sum(cost_items)
        cost = topay_realmoney + total_costitems
        topay_fromcredit = min(total_costitems, user.credit)
        topay_realmoney += total_costitems - topay_fromcredit

        # Update user credit and lastseen
        user.credit -= topay_fromcredit
        user.lastseen = dt.date.today()

        # Write in DB
        loans = []
        if not simulation:
            today = dt.date.today()
            remaining_topay_fromcredit = topay_fromcredit

            # For each item, forget any other loan and create a new one
            for i, c in zip(items, cost_items, strict=True):
                Loan.update({"status": "in", "stop": today}).where(
                    Loan.item == i, Loan.status == "out"
                ).execute()

                # Loan start/status are set as default in pwmodels
                loan = Loan.create(user=user, item=i, stop=loan_stop_date)
                loans.append(model_to_dict(loan))

                # Real Money (If paid from credit, it is not real money)
                cost_real_money = max(0, c - remaining_topay_fromcredit)
                remaining_topay_fromcredit = max(0, remaining_topay_fromcredit - c)

                # Create DB entry
                Ledger.create(
                    operator_id=auth.id,
                    user_id=user.id,
                    loan_id=loan.id,
                    item_id=i.id,
                    cost=c,
                    money=cost_real_money,
                )

                # Update item lastseen column
                i.lastseen = dt.date.today()
                i.save()

            # Update user credit and subscription (And reenable if needed)
            if subscription:
                Ledger.create(
                    operator_id=auth.id,
                    user_id=user.id,
                    item_id=-1,
                    cost=api.config.pricing.yearly,
                    money=subscription_realmoney,
                )
                user.subscription = max(
                    dt.date.today(), user.subscription
                ) + dt.timedelta(days=366)
                user.enabled = True
            if fillcard:
                Ledger.create(
                    operator_id=auth.id,
                    user_id=user.id,
                    item_id=-2,
                    cost=api.config.pricing.card,
                    money=api.config.pricing.card,
                )

            user.save()

        # Update final prices to be sent back to the API caller
        for i, c in zip(items, cost_items, strict=True):
            final_prices[final_prices.index(i.id)] = c

        return {
            "cost": cost,
            "stop_date": loan_stop_date,
            "items_cost": final_prices,
            "topay": {"credit": topay_fromcredit, "real": topay_realmoney},
            "new_credit": user.credit,
            "loans": loans,
        }


@router.get("/loans/{loan_id}", tags=["loan"])
def get_loan(
    loan_id: int, auth: Annotated[AuthUser, Depends(auth_user_required)]
) -> ApiLoan:
    auth.check_right("loan_manage")
    with db:
        if loan := Loan.get_or_none(loan_id):
            return loan.to_model(ApiLoan)
    raise HTTPException(404)


@router.post("/loans/{loan_id}/close", tags=["loan"])
def close_loan(
    loan_id: int, auth: Annotated[AuthUser, Depends(auth_user_required)]
) -> ApiLoan:
    auth.check_right("loan_manage")
    with db:
        loan = Loan.get_or_none(Loan.id == loan_id)
        if not loan:
            raise HTTPException(400, "No such loan")
        if loan.status != "out":
            raise HTTPException(400, "Already closed")

        loan.stop = dt.date.today()
        loan.status = "in"
        loan.save()

        # Update user lastseen column
        User.update(lastseen=dt.date.today()).where(User.id == loan.user).execute()

        # Update item lastseen column
        Item.update(lastseen=dt.date.today()).where(Item.id == loan.item).execute()

        return loan.to_model(ApiLoan)


@router.post("/loans/{loan_id}/extend", tags=["loan"])
def extend_loan(
    loan_id: int, auth: Annotated[AuthUser, Depends(auth_user_required)]
) -> ApiLoan:
    with db:
        loan = Loan.get_or_none(Loan.id == loan_id)
        if not loan:
            raise HTTPException(404, "Loan not found")
        if loan.status != "out":
            raise HTTPException(400, "Already closed")
        if loan.extended >= api.config.loan_extend_max:
            raise HTTPException(400, "Maximum number of extensions reached")
        # Regular user can only handle his loans
        if not auth.has_right("loan_manage") and loan.user_id != auth.id:  # ty: ignore[missing-attribute]
            raise HTTPException(404, "Loan not found")

        # Take the most recent date (today or current stop), add the extension
        # duration (in weeks) and adjust it to the next opening saturday
        theorical_date = max(dt.date.today(), loan.stop) + dt.timedelta(
            days=7 * api.config.loan_extend_weeks
        )
        loan.stop = get_next_saturday(theorical_date)
        loan.extended += 1
        loan.save()

        return loan.to_model(ApiLoan)


@router.delete("/loans/{loan_id}", tags=["loan"])
async def delete_loan(
    loan_id: int, auth: Annotated[AuthUser, Depends(auth_user_required)]
) -> Literal["OK"]:
    auth.check_right("loan_delete")
    with db:
        loan = Loan.get_or_none(Loan.id == loan_id)
        if not loan:
            raise HTTPException(404)
        loan.delete_instance(recursive=True)
        return "OK"
