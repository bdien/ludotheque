# ty: ignore[unresolved-attribute]

import datetime
import json
import os
from collections import defaultdict

import gspread
import peewee

from api.pwmodels import EMail, Item, Loan, User, db

SHEET_ID = "1G8smBWLbcLIQwFoR6EiAawQDAAPJjQQIdLczJ1gcPN8"


def fmt_date(value) -> str:
    "Format a date for display. Values from raw SQL aggregates can be string"

    if not value:
        return " "
    if isinstance(value, str):
        # SQLite returns dates as "YYYY-MM-DD"
        value = datetime.date.fromisoformat(value[:10])
    return value.strftime("%d/%m/%Y")


def publish_gsheets():
    # Read credentials from envvar
    account_txt = os.getenv("GOOGLESERVICEACCOUNT")
    if not account_txt:
        print("No GoogleServiceAccount, stopping there")
        return
    account = json.loads(account_txt)

    gc = gspread.service_account_from_dict(account)
    sht = gc.open_by_key(SHEET_ID)
    one_year_ago = datetime.date.today() - datetime.timedelta(days=365)

    wks = sht.worksheet("Adhérents")
    with db:
        users = (
            User.select(
                User,
                peewee.fn.Count(Loan.id).alias("loans"),
                peewee.fn.Min(Loan.stop).alias("oldest_loan"),
            )
            .left_outer_join(EMail)
            .switch()
            .left_outer_join(
                Loan,
                on=((Loan.user == User.id) & (Loan.status == "out")),
            )
            .group_by(User.id)
        )

        # Total number of loans + mean time
        totalloans_per_userid = defaultdict(
            lambda: (0, 0),
            {
                i.user_id: (i.nb, i.time / i.nb)
                for i in Loan.select(
                    Loan.user,
                    peewee.fn.Count(1).alias("nb"),
                    peewee.fn.Sum(
                        peewee.fn.julianday(Loan.stop) - peewee.fn.julianday(Loan.start)
                    ).alias("time"),
                )
                .where(Loan.start > one_year_ago)
                .group_by(Loan.user)
            },
        )

        user_data = [
            [
                user.id,
                user.name,
                (user.email_set and user.email_set[0] and user.email_set[0].email)
                or "",
                (user.enabled and " ") or "Désactivé",
                totalloans_per_userid[user.id][0],
                totalloans_per_userid[user.id][1],
                user.loans,
                (user.oldest_loan and user.oldest_loan.strftime("%d/%m/%Y")) or "",
                user.credit,
                user.subscription.strftime("%d/%m/%Y"),
                user.lastseen.strftime("%d/%m/%Y"),
                user.created_at.strftime("%d/%m/%Y"),
            ]
            for user in users
        ]
    range = f"A2:{chr(65 + len(user_data[0]))}{len(user_data) + 1}"
    wks.update(range_name=range, values=user_data)

    # Build user mapping
    user_mapping = {i[0]: i[1] for i in user_data}

    wks = sht.worksheet("Jeux")
    with db:
        # Subquery, all item loaned
        LoanAlias = Loan.alias()
        subquery = LoanAlias.select(
            LoanAlias.item_id, LoanAlias.user_id, LoanAlias.status
        ).where(LoanAlias.status == "out")

        # Join with items + number of loans
        query = (
            Item.select(
                Item,
                subquery.c.status.alias("status"),
                subquery.c.user_id.alias("user_id"),
                peewee.fn.Count(Loan.id).alias("nbloans"),
                # Last loan whatever its age
                Loan.select(peewee.fn.Max(Loan.stop))
                .where(Loan.item == Item.id)
                .alias("lastloan_ever"),
            )
            .order_by(Item.id)
            .left_outer_join(
                Loan, on=((Loan.item == Item.id) & (Loan.start > one_year_ago))
            )
            .group_by(Item.id)
        )

        query = query.join(
            subquery, peewee.JOIN.LEFT_OUTER, on=subquery.c.item_id == Item.id
        )

        data = [
            [
                i.id,
                i.name,
                i.nbloans,
                f"{i.players_min}-{i.players_max}",
                i.age,
                (i.big and "Surdimensionné") or (i.outside and "Extérieur") or " ",
                ((i.status == "out") and "Emprunté")
                or ((not i.enabled) and "Désactivé")
                or " ",
                ((i.status == "out") and user_mapping[i.user_id]) or " ",
                i.notes or " ",
                fmt_date(i.lastloan_ever),
                i.lastseen.strftime("%d/%m/%Y"),
                i.created_at.strftime("%d/%m/%Y"),
            ]
            for i in query.objects()
        ]

    range = f"A2:{chr(65 + len(data[0]))}{len(data) + 1}"
    wks.update(range_name=range, values=data)
