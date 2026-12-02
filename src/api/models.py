import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from api.loans import ApiLoan


class APIUserHistoryItem(BaseModel):
    id: int
    item: int
    name: str
    start: datetime.date
    stop: datetime.date


class APIUser(BaseModel):
    id: int
    name: str
    enabled: bool
    role: str
    emails: list[str] = []
    phones: list[str] = []
    credit: float
    notes: str | None = ""
    informations: str | None = ""
    subscription: datetime.date | None = None
    apikey: str | None = None
    calendar_token: str | None = None
    created_at: datetime.date | None = None
    last_warning: datetime.date | None = None
    loans: list[ApiLoan] = []

    model_config = ConfigDict(from_attributes=True)


class APIItem(BaseModel):
    id: int
    name: str
    enabled: bool
    description: str | None = None
    players_min: int | None = None
    players_max: int | None = None
    gametime: int | None = None
    age: int | None = None
    big: bool = False
    outside: bool = False
    content: dict | None = None
    pictures: list[str] = []
    notes: str | None = None
    lastseen: datetime.date | None = None
    created_at: datetime.date | None = None

    model_config = ConfigDict(from_attributes=True)


class APICategory(BaseModel):
    id: Annotated[int, Field(description="ID de la catégorie", examples=[41, 655])]
    name: Annotated[
        str,
        Field(
            description="Nom de la catégorie",
            examples=["Jeu de Plateau", "Jeu de Rôle"],
        ),
    ]


class APISendMailResult(BaseModel):
    title: str
    body: str
    to: list[str]
    sent: bool = False
    error: str | None = None

    def update(self, data: dict) -> APISendMailResult:
        for k, v in data.items():
            setattr(self, k, v)
        return self
