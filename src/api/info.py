import datetime

from fastapi import APIRouter
from pydantic import BaseModel
from vacances_scolaires_france import SchoolHolidayDates

import api
from api.pwmodels import Item, db
from api.tools import get_next_opening

router = APIRouter()
__shd = SchoolHolidayDates()


class ApiInfoLoan(BaseModel):
    maxitems: int
    weeks: int
    weeks_summer: int
    extend_max: int


class ApiPricing(BaseModel):
    regular: float
    regular_summer: float
    card: int
    card_value: float
    yearly: int


class ApiPricingBig(BaseModel):
    members: int
    non_members: int
    deposit_single: int
    deposit_base: int
    deposit_per_game: int


class ApiInfo(BaseModel):
    nbitems: int
    auth_domain: str = "dev-th8igg4x0hj35r1b.eu.auth0.com"
    pricing: ApiPricing
    pricing_big: ApiPricingBig
    next_opening: datetime.date
    summer_mode: bool
    loan: ApiInfoLoan
    image_max_dim: int
    email_minperiod: int
    email_minlate: int
    item_new: int
    planning_url: str | None
    version: str


@router.get("/info")
def info() -> ApiInfo:
    "Return global information about the system"

    with db:
        return ApiInfo(
            nbitems=Item.select().where(Item.enabled).count(),
            auth_domain=api.config.auth_domain,
            pricing=api.config.pricing.model_dump(),
            pricing_big=api.config.pricing_big.model_dump(),
            next_opening=get_next_opening().isoformat(),
            summer_mode=api.config.summer_mode,
            loan=ApiInfoLoan(
                maxitems=api.config.loan_maxitems,
                weeks=api.config.loan_weeks,
                weeks_summer=api.config.loan_weeks_summer,
                extend_max=api.config.loan_extend_max,
            ),
            image_max_dim=api.config.image_max_dim,
            email_minperiod=api.config.email_minperiod,
            email_minlate=api.config.email_minlate,
            item_new=api.config.item_new,
            planning_url=api.config.planning_url,
            version="DEVDEV",
        )
