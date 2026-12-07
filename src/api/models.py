import datetime

from pydantic import BaseModel, ConfigDict

from api.loans import ApiLoan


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
