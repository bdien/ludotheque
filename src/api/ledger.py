import datetime as dt
from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from api.pwmodels import Ledger, db
from api.system import auth_user_required

router = APIRouter()


class ApiLedgerEntry(BaseModel):
    "Entrée dans la Feuille de Caisse (Emprunts, Abonnements, etc...)"

    id: Annotated[
        int,
        Field(description="ID de l'entrée de la Feuille de Caisse", examples=[41, 655]),
    ]
    operator_id: Annotated[
        int | None,
        Field(description="Utilisateur ayant effectué l'action", examples=[1, 8]),
    ]
    user: Annotated[
        int | None,
        Field(
            description="Utilisateur concernée (Vide si supprimé)",
            examples=[3, 66, None],
        ),
    ]
    loan_id: Annotated[
        int | None,
        Field(
            description="Emprunt lié (Vide pour les cartes et abonnement)",
            examples=[348, 166, None],
        ),
    ]
    item_id: Annotated[
        int | None,
        Field(
            description="Numéro du jeu (Ou -1 pour abonnement, -2 pour carte, Vide si le jeu a été supprimé)",
            examples=[-1, -2, 1015, 666, None],
        ),
    ]
    cost: Annotated[float, Field(description="Coût de l'action", examples=[0.5, 12])]
    money: Annotated[
        float, Field(description="Argent réellement échangé", examples=[0, 0.5, 12])
    ]
    day: Annotated[
        dt.date, Field(description="Date de l'action", examples=["2026-12-03T11:30:05"])
    ]


@router.get("/ledger", tags=["ledger"])
async def get_ledger(auth=Depends(auth_user_required)) -> list[ApiLedgerEntry]:
    auth.check_right("system")
    with db:
        last_year = dt.datetime.now() - dt.timedelta(days=365)
        query = Ledger.select().where(Ledger.day > last_year).order_by(Ledger.day)
        return [i.to_model(ApiLedgerEntry) for i in query]
