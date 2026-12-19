import contextlib
import csv
import datetime
import io
import logging
import pathlib
import re
from typing import Annotated

import jinja2
import peewee
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from playhouse.shortcuts import model_to_dict
from pydantic import BaseModel

import api
from api.loans import ApiLoan
from api.pwmodels import EMail, Favorite, Item, Loan, User, db
from api.system import (
    AuthUser,
    auth_user,
    auth_user_required,
    log_event,
    send_email,
)
from api.tools import get_next_opening, is_holiday


class ApiUser(BaseModel):
    id: int
    name: str
    enabled: bool
    role: str
    favorites: list[int] | None = None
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
    history_nbloans: int | None = None
    loans: list[ApiLoan] = []


class ApiUserHistoryLoan(BaseModel):
    id: int
    item: int
    name: str
    start: datetime.date
    stop: datetime.date


class ApiUserPreferences(BaseModel):
    newsletter_optin: bool
    email_optin: bool


class ApiUserMailResult(BaseModel):
    title: str
    body: str
    to: list[str]
    sent: bool = False
    error: str | None = None


router = APIRouter()


@router.post("/users", tags=["users"])
async def create_user(
    request: Request, auth: Annotated[AuthUser, Depends(auth_user_required)]
):
    "Create a new user"
    auth.check_right("user_create")
    body = await request.json()

    # Lowercase emails
    emails = [i.lower() for i in body.get("emails", [])]

    # Keep only model properties (And remove some internals)
    params = {k: v for k, v in body.items() if k in User._meta.fields}
    params = {k: v for k, v in params.items() if k not in ("created_at", "id")}

    # Checks
    if not params:
        raise HTTPException(400, "Nothing to create")
    if not (0 <= (params.get("credit") or 0) <= 100):
        raise HTTPException(400, "Le credit doit être entre 0 et 100")

    with db:
        try:
            # For users, try to find the lowest unused value (Starting from 1)
            if not params.get("id"):
                used_ids = [*sorted(i.id for i in User.select(User.id)), None]
                next_id = next(idx for idx, val in enumerate(used_ids, 1) if idx != val)
                params["id"] = next_id

            # Create user
            user = User.create(**params)

            # Create emails
            for email in emails:
                EMail.create(email=email, user=user)

            log_event(auth, f"Adhérent '{user.name}' ({user.id}) créé")

        except peewee.IntegrityError as e:
            if e.args[0] == "UNIQUE constraint failed: email.email":
                raise HTTPException(
                    400,
                    "L'email est déjà utilisé dans un autre compte (Potentiellement désactivé)",
                ) from None
            logging.exception("Create user")
            raise HTTPException(500, str(e)) from None

    return model_to_dict(user)


def _re_acc(txt: str) -> str:
    txt = re.escape(txt or "")
    for r in ("[éèëe]", "[aà]", "[cç]", "[uù]", "[îiï]"):
        txt = re.sub(r, r, txt)
    return txt


def _uniquesplit(lst: str | None) -> list:
    if not lst:
        return []
    return list(set(lst.split(",")))


@router.get("/users", tags=["users"])
def get_users(
    auth: Annotated[AuthUser, Depends(auth_user_required)],
    nb: int = 0,
    sort: str | None = None,
    q: str | None = None,
):
    "Return a list of users"
    auth.check_right("user_list")
    logging.info("== Listing users with query '%s' and limit %s", q, nb)

    query = (
        User.select(
            User.id,
            User.name,
            User.enabled,
            User.subscription,
            User.credit,
            User.role,
            peewee.fn.Count(Loan.id).alias("loans"),
            peewee.fn.Min(Loan.stop).alias("oldest_loan"),
            peewee.fn.group_concat(EMail.email).alias("emails"),
        )
        .left_outer_join(EMail)
        .switch()
        .left_outer_join(Loan, on=((Loan.user == User.id) & (Loan.status == "out")))
        .group_by(User.id)
    )

    if nb:
        query = query.limit(nb)
    if q:
        query = query.where(User.name.regexp(_re_acc(q)) | (EMail.email ** f"%{q}%"))

    with db:
        # Combine fields. Note: We must divide the number of loans per the number of
        # emails because of grouping
        ret = []
        for user in query.order_by(User.name):
            elem = model_to_dict(user) | {
                "loans": user.loans / max(1, len(_uniquesplit(user.emails))),  # ty: ignore[missing-attribute]
                "oldest_loan": user.oldest_loan,  # ty: ignore[missing-attribute]
                "emails": _uniquesplit(user.emails),  # ty: ignore[missing-attribute]
            }
            if not auth.has_right("user_manage"):
                del elem["emails"]
            ret.append(elem)
        return ret


@router.get("/users/export", tags=["users"])
def export_users(auth: Annotated[AuthUser, Depends(auth_user_required)]):
    "Export CSV"

    auth.check_right("user_manage")

    logging.info("== Exporting users to CSV")
    f = io.StringIO()
    csvwriter = csv.DictWriter(
        f,
        ["id", "name", "enabled", "role", "subscription", "created_at"],
        extrasaction="ignore",
        delimiter=";",
    )
    csvwriter.writeheader()
    with db:
        for u in User.select().dicts().iterator():
            csvwriter.writerow(u)
        return Response(f.getvalue(), media_type="text/csv")


@router.get("/users/me", tags=["user"])
def get_myself(auth: Annotated[AuthUser | None, Depends(auth_user)]):
    if not auth:
        return {"id": 0, "role": "", "rights": []}
    return {"role": auth.role, "id": auth.id, "rights": auth.rights}


@router.get("/users/me/preferences", tags=["user"])
def get_preferences(
    auth: Annotated[AuthUser, Depends(auth_user_required)],
) -> ApiUserPreferences:
    with db:
        user = User.get_or_none(User.id == auth.id)
        if not user:
            raise HTTPException(404)
        return ApiUserPreferences(
            newsletter_optin=bool(user.newsletter_optin),
            email_optin=bool(user.email_optin),
        )


@router.patch("/users/me/preferences", tags=["user"])
async def patch_preferences(
    request: Request, auth: Annotated[AuthUser, Depends(auth_user_required)]
) -> ApiUserPreferences:
    body = await request.json()
    updates: dict = {}
    for key in ("newsletter_optin", "email_optin"):
        if key in body:
            val = body[key]
            if not isinstance(val, bool):
                raise HTTPException(400, f"Invalid {key}: must be boolean")
            updates[key] = val
    if not updates:
        raise HTTPException(400, "Nothing to update")
    with db:
        User.update(**updates).where(User.id == auth.id).execute()
        user = User.get_by_id(auth.id)
        return ApiUserPreferences(
            newsletter_optin=bool(user.newsletter_optin),
            email_optin=bool(user.email_optin),
        )


@router.get("/users/search", tags=["users"])
def search_user(
    auth: Annotated[AuthUser, Depends(auth_user_required)], q: str | None = None
):
    auth.check_right("user_list")
    if not q:
        return []

    logging.info("== Searching users with query '%s'", q)
    with db:
        return list(
            User.select(User.id, User.name, User.role)
            .where(User.name.regexp(_re_acc(q)) | (User.id ** f"%{q}%"))
            .where(User.enabled)
            .order_by(User.name)
            .limit(10)
            .dicts()
        )


@router.get("/users/{user_id}", tags=["user"], response_model_exclude_defaults=True)
def get_user(
    user_id: int, auth: Annotated[AuthUser, Depends(auth_user_required)]
) -> ApiUser:
    # Must be authenticated. If not checking self, check rights
    if user_id != auth.id:
        auth.check_right("user_list")

    logging.info("== Fetching user %s", user_id)
    with db:
        user = (
            User.select(User, EMail.email)
            .left_outer_join(EMail)
            .where(User.id == user_id)
            .group_by(User.id)
            .get()
        )
        if not user:
            raise HTTPException(404)
        ret = model_to_dict(user, recurse=False)
        ret["emails"] = [i.email for i in user.emails]  # ty: ignore[missing-attribute]

        # Favorites
        ret["favorites"] = [
            i.item_id  # ty: ignore[missing-attribute]
            for i in Favorite.select(Favorite.item).where(Favorite.user == user)
        ]

        # Total loans
        ret["history_nbloans"] = Loan.select().where(Loan.user == user).count()

        # Loans in progress
        ret["loans"] = list(
            Loan.select()
            .where(Loan.user == user, Loan.status == "out")
            .order_by(Loan.start)
            .dicts()
        )

    if not auth.has_right("user_manage"):
        del ret["notes"]
        del ret["last_warning"]
        if user_id != auth.id:
            del ret["informations"]
            del ret["emails"]
            del ret["phones"]

    if user_id != auth.id:
        del ret["apikey"]
        del ret["calendar_token"]

    return ret


@router.get(
    "/users/{user_id}/history", tags=["user"], response_model_exclude_defaults=True
)
def get_user_history(
    user_id: int, auth: Annotated[AuthUser, Depends(auth_user)]
) -> list[ApiUserHistoryLoan]:
    # Must be authenticated. If not checking self, must have the right
    if user_id != auth.id:
        auth.check_right("user_manage")

    logging.info("== Fetching history for user %s", user_id)
    query = (
        Loan.select(Loan, Item.name.alias("name"))
        .where(Loan.user == user_id, Loan.status == "in")
        .join(Item)
        .order_by(Loan.stop.desc())
        .objects()  # Needed to carry the alias
    )
    with db:
        return [i.to_model(ApiUserHistoryLoan) for i in query]


@router.post("/users/{user_id}", tags=["user"])
async def modify_user(
    user_id: int,
    request: Request,
    auth: Annotated[AuthUser, Depends(auth_user_required)],
):
    auth.check_right("user_manage")
    body = await request.json()

    # Lowercase emails
    emails = {i.lower().strip() for i in body.get("emails", [])}

    # Keep only model properties (And remove some internals)
    params = {k: v for k, v in body.items() if k in User._meta.fields}
    params = {k: v for k, v in params.items() if k not in ("id", "created_at")}

    # Checks
    if not params:
        raise HTTPException(400, "Nothing to update")
    if not (0 <= float(params.get("credit", 0)) <= 100):
        raise HTTPException(400, "Invalid credit")

    try:
        with db:
            User.update(**params).where(User.id == user_id).execute()

            previous_emails = {
                i.email for i in EMail.select(EMail.email).where(EMail.user == user_id)
            }

            # Update emails
            if emails_to_remove := previous_emails - emails:
                EMail.delete().where(
                    EMail.user == user_id, EMail.email.in_(emails_to_remove)
                ).execute()
            for email in emails - previous_emails:
                EMail.insert(email=email, user=user_id).execute()

            log_event(auth, f"Adhérent '{params['name']}' ({user_id}) modifié")
    except peewee.IntegrityError as e:
        if e.args[0] == "UNIQUE constraint failed: email.email":
            raise HTTPException(
                400,
                "L'email est déjà utilisé dans un autre compte (Potentiellement désactivé)",
            ) from None
        logging.exception("Modify user")
        raise HTTPException(500, str(e)) from None

    return {"id": user_id}


@router.delete("/users/{user_id}", tags=["user"])
async def delete_user(
    user_id: int, auth: Annotated[AuthUser, Depends(auth_user_required)]
) -> str:
    auth.check_right("user_delete")
    with db:
        user = User.get_or_none(User.id == user_id)
        if not user:
            raise HTTPException(404)
        user.delete_instance(recursive=True)
        log_event(auth, f"Adhérent '{user.name}' ({user.id}) supprimé")
        return "OK"


def _plural(lst, plural="s", singular="") -> str:
    return singular if len(lst) == 1 else plural


def _shortDate(d: datetime.date):
    fmt = "%d %B %Y" if d.year != datetime.date.today().year else "%d %B"
    return d.strftime(fmt).lstrip("0")


@router.post("/users/{user_id}/email", tags=["user"], response_model_exclude_none=True)
def send_late_email_manually(
    user_id: int,
    auth: Annotated[AuthUser, Depends(auth_user_required)],
    send: bool | None = False,
) -> ApiUserMailResult:
    auth.check_right("user_manage")
    with db:
        if send:
            log_event(auth, f"Demande d'envoi d'email à '{user_id}'")
        return send_late_email(user_id, send)


def send_late_email(user_id: int, send: bool | None = True) -> ApiUserMailResult:
    user = User.get_or_none(User.id == user_id)
    if not user:
        raise HTTPException(400, "No such user")
    if not user.email_optin:
        raise HTTPException(400, "Emails disabled by user preference")
    if user.last_warning and (datetime.date.today() - user.last_warning).days < (
        api.config.email_minperiod * 7
    ):
        raise HTTPException(400, "Too frequent emails")

    emails = [i.email for i in EMail.select().where(EMail.user == user_id)]
    if not emails:
        raise HTTPException(400, "No emails")

    loans = (
        Loan.select(Loan.stop, Item.name, Item.id)
        .join(Item)
        .where(
            Loan.status == "out",
            Loan.stop < datetime.date.today(),
            Loan.user == user_id,
        )
        .order_by(Loan.stop, Loan.user)
    )
    nb = len(loans)
    if not nb:
        raise HTTPException(400, "No late loan")

    # Render email
    env = jinja2.Environment(
        loader=jinja2.FileSystemLoader(pathlib.Path(__file__).parent / "templates"),
        autoescape=True,
    )
    env.filters.update({"plural": _plural, "shortdate": _shortDate})
    txt = env.get_template("email_retard.txt").render(
        loans=loans, next_opening=get_next_opening()
    )
    txt = txt.replace("\n", "<br/>")

    # Send email
    result = ApiUserMailResult(title="Jeux en retard", body=txt, to=emails)
    if send:
        res = send_email(result.to, result.title, result.body)
        result.sent = res["sent"]
        result.error = res.get("error")

    # Update last warning date
    if result.sent:
        user.last_warning = datetime.date.today()
        user.save()
        log_event(None, f"Email envoyé à '{user.name}' ({user.id})")

    return result


def _users_to_notify_lateloand() -> list[int]:
    "Get all users with late loans that haven't been notified in N days"

    last_warning_limit = datetime.date.today() - datetime.timedelta(
        api.config.email_minperiod * 7
    )
    loan_stop_mindate = datetime.date.today() - datetime.timedelta(
        api.config.email_minlate * 7
    )

    query = (
        User.select(User.id)
        .join(Loan, on=((Loan.user == User.id) & (Loan.status == "out")))
        .group_by(User.id)
        .where(
            User.enabled,
            User.email_optin,
            (User.last_warning == None) | (User.last_warning < last_warning_limit),  # noqa: E711
            Loan.stop < loan_stop_mindate,
        )
    )

    return [i.id for i in query]


def automatic_email_late():
    "Send an email when items are too late"

    # Do not run on holidays
    if is_holiday(datetime.date.today()):
        return

    log_event(None, "Automatic notification of late loans")
    with db:
        # Get list of users to notify
        users = _users_to_notify_lateloand()

        for i in users:
            log_event(None, f"Automatic email to {i}")
            with contextlib.suppress(Exception):
                send_late_email(i)
