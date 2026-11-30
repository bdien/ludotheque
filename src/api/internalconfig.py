import functools
import json
from typing import Annotated, Any

from fastapi import APIRouter, Body, Depends, HTTPException
from pydantic import ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict

from api.pwmodels import System, db
from api.system import auth_user_required


def _db_settings_source() -> dict[str, Any]:
    with db:
        fullconfig = System.get_or_none(key="config")
    if not fullconfig:
        return {}
    return json.loads(fullconfig.value)


class Pricing(BaseSettings):
    regular: float = 0.5
    regular_summer: float = 1
    card: int = 12
    card_value: float = 14
    yearly: int = 10


class PricingBig(BaseSettings):
    regular: int = 5
    associations: int = 7
    deposit_single: int = 80
    deposit_base: int = 50
    deposit_per_game: int = 50


class Config(BaseSettings):
    model_config = SettingsConfigDict(extra="ignore", validate_assignment=True)

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls,
        init_settings,
        env_settings,
        dotenv_settings,
        file_secret_settings,
    ):
        return (init_settings, env_settings, _db_settings_source)

    auth_domain: str = "dev-th8igg4x0hj35r1b.eu.auth0.com"
    pricing: Pricing = Pricing()
    pricing_big: PricingBig = PricingBig()
    loan_weeks: int = 3
    loan_weeks_summer: int = 8
    loan_maxitems: int = 8
    loan_extend_max: int = 1
    loan_extend_weeks: int = 3
    apikey_prefix: str = "akld"
    image_max_dim: int = 800
    thumb_dim: int = 200
    email_sender: str = "laludodupoissonlune@gmail.com"
    email_cc: str | None = None
    email_minperiod: int = 3
    email_minlate: int = 2
    item_new: int = 8
    summer_mode: bool = False
    planning_url: str | None = None

    def save(self) -> None:
        with db:
            System.replace(key="config", value=self.model_dump_json()).execute()


@functools.cache
def get_config() -> Config:
    try:
        return Config()
    except ValidationError:
        # Reset configuration
        with db:
            System.delete().where(System.key == "config").execute()
        return Config()


router = APIRouter()


@router.get("/config", tags=["config"])
async def router_get_config(auth=Depends(auth_user_required)):
    auth.check_right("system")
    return get_config().model_dump()


def __set_config_values(baseobj: BaseSettings, values: dict[str, Any]) -> None:
    "Recursive setter for nested BaseSettings objects"
    for key, value in values.items():
        if key in ("pricing", "pricing_big"):
            __set_config_values(getattr(baseobj, key), value)
        else:
            setattr(baseobj, key, value)


@router.post("/config", tags=["config"])
async def router_set_config(
    body: Annotated[dict[str, Any], Body()], auth=Depends(auth_user_required)
):
    auth.check_right("system")
    with db:
        try:
            __set_config_values(get_config(), body)
            get_config().save()
            return {"success": True}
        except Exception as e:
            raise HTTPException(status_code=400, detail=str(e)) from e
