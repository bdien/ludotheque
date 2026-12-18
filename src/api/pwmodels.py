# ty: ignore[incompatible-attribute-override]
import os
import re
import uuid
from datetime import date, datetime, timedelta
from typing import TypeVar

import peewee
import pydantic
from playhouse.shortcuts import model_to_dict
from playhouse.sqlite_ext import JSONField

db = peewee.DatabaseProxy()
dbpath = os.getenv("LUDO_STORAGE", "../../storage").removesuffix("/")
db.initialize(
    peewee.SqliteDatabase(
        f"{dbpath}/ludotheque.db",
        autoconnect=False,
        pragmas={
            "foreign_keys": 1,
            "journal_mode": "wal",
            "temp_store": "MEMORY",
            "synchronous": "NORMAL",
            "cache_size": -64000,
        },
    )
)


@db.func()
def regexp(expr, s):
    return re.search(expr, s, re.IGNORECASE) is not None


def create_all_tables(drop=False):
    tbls = [
        User,
        EMail,
        Item,
        ItemLink,
        Favorite,
        Category,
        ItemCategory,
        ItemExtension,
        BigItem,
        BigLoan,
        BigLoanItem,
        Loan,
        Ledger,
        Rating,
        System,
        Log,
    ]
    if drop:
        db.drop_tables(tbls)
    db.create_tables(tbls)


class BaseModel(peewee.Model):
    class Meta:
        database = db
        only_save_dirty = True

    def to_dict(self):
        return model_to_dict(self, recurse=False)

    TOMODEL_RETTYPE = TypeVar("TOMODEL_RETTYPE", bound=pydantic.BaseModel)

    def to_model(self, model: type[TOMODEL_RETTYPE]) -> TOMODEL_RETTYPE:
        # Dump initial model to dict
        d = model_to_dict(self, recurse=False)
        # Add any extra keys from instance attributes that are not private
        d.update({k: v for k, v in vars(self).items() if not k.startswith("_")})
        # Convert it to the specified Pydantic model
        return model(**d)


def today_plus_loantime():
    from api.internalconfig import get_config

    return date.today() + timedelta(days=get_config().loan_weeks * 7)


class User(BaseModel):
    id = peewee.AutoField()
    name = peewee.CharField()
    enabled = peewee.BooleanField(default=True)
    role = peewee.CharField(default="user")
    credit = peewee.FloatField(default=0)
    notes = peewee.TextField(null=True)
    phones = JSONField(default=list)
    informations = peewee.TextField(null=True)
    subscription = peewee.DateField(default=date.today)  # End of
    apikey = peewee.CharField(null=True)
    calendar_token = peewee.CharField(default=lambda: uuid.uuid4().hex, unique=True)
    created_at = peewee.DateField(default=date.today)
    last_warning = peewee.DateField(null=True)
    lastseen = peewee.DateField(default=date.today)
    newsletter_optin = peewee.BooleanField(default=True)
    email_optin = peewee.BooleanField(default=True)


class EMail(BaseModel):
    id = peewee.AutoField()
    email = peewee.CharField(unique=True)
    user = peewee.ForeignKeyField(model=User, backref="emails")


class Item(BaseModel):
    id = peewee.AutoField()
    name = peewee.CharField()
    enabled = peewee.BooleanField(default=True)
    description = peewee.TextField(null=True)
    players_min = peewee.IntegerField(null=True)
    players_max = peewee.IntegerField(null=True)
    gametime = peewee.IntegerField(null=True)
    age = peewee.IntegerField(default=8)
    outside = peewee.BooleanField(default=False)
    content = JSONField(null=True, default=list)
    free = peewee.BooleanField(default=False)
    pictures = JSONField(default=list)
    notes = peewee.TextField(null=True)
    lastseen = peewee.DateField(default=date.today)
    created_at = peewee.DateField(default=date.today)


class BigItem(BaseModel):
    id = peewee.AutoField()
    name = peewee.CharField()
    enabled = peewee.BooleanField(default=True)
    description = peewee.TextField(null=True)
    players_min = peewee.IntegerField(null=True)
    players_max = peewee.IntegerField(null=True)
    content = JSONField(null=True)
    pictures = JSONField(default=list)
    notes = peewee.TextField(null=True)
    lastseen = peewee.DateField(default=date.today)
    created_at = peewee.DateField(default=date.today)


class Favorite(BaseModel):
    user = peewee.ForeignKeyField(model=User, backref="favorites")
    item = peewee.ForeignKeyField(model=Item)

    class Meta:
        indexes = ((("user", "item"), True),)


class Category(BaseModel):
    id = peewee.AutoField()
    name = peewee.CharField(unique=True)


class ItemCategory(BaseModel):
    item = peewee.ForeignKeyField(model=Item, backref="categories")
    category = peewee.ForeignKeyField(model=Category, backref="items")

    class Meta:
        primary_key = peewee.CompositeKey("item", "category")


class ItemLink(BaseModel):
    item = peewee.ForeignKeyField(model=Item, backref="links")
    name = peewee.CharField()
    ref = peewee.CharField()
    extra = JSONField(default={})
    refreshed_at = peewee.DateField(default=date.today)

    class Meta:
        primary_key = peewee.CompositeKey("item", "name")


class ItemExtension(BaseModel):
    """Link from an extension game to one of its base games (DB only)."""

    extension = peewee.ForeignKeyField(model=Item, backref="bases")
    base = peewee.ForeignKeyField(model=Item, backref="extensions")

    class Meta:
        primary_key = peewee.CompositeKey("extension", "base")


class Loan(BaseModel):
    id = peewee.AutoField()
    user = peewee.ForeignKeyField(model=User, null=True)  # null = deleted user
    item = peewee.ForeignKeyField(model=Item, backref="loans")
    start = peewee.DateField(default=date.today)
    stop = peewee.DateField(default=today_plus_loantime, index=True)
    status = peewee.CharField(default="out", index=True)
    extended = peewee.IntegerField(default=0)


class BigLoan(BaseModel):
    id = peewee.AutoField()
    user = peewee.ForeignKeyField(model=User, null=True)  # null = anonymous borrower
    name = peewee.CharField(null=True)  # Borrower name (free text if not a member)
    phone = peewee.CharField(null=True)
    start = peewee.DateTimeField(default=datetime.now)  # Pickup date
    stop = peewee.DateTimeField(null=True)  # Planned return date
    start_admin = peewee.ForeignKeyField(model=User, null=True)
    stop_admin = peewee.ForeignKeyField(model=User, null=True)
    deposit = peewee.FloatField(default=0)
    cost = peewee.FloatField(null=True)
    comments = peewee.TextField(null=True)
    status = peewee.CharField(default="request", index=True)  # request, in, out


class BigLoanItem(BaseModel):
    loan = peewee.ForeignKeyField(model=BigLoan, backref="loans")
    item = peewee.ForeignKeyField(model=BigItem, backref="items")

    class Meta:
        primary_key = peewee.CompositeKey("loan", "item")


class Ledger(BaseModel):
    id = peewee.AutoField()
    operator_id = peewee.ForeignKeyField(model=User, null=True)
    user = peewee.ForeignKeyField(model=User, null=True)  # Source of the transfer
    loan_id = peewee.ForeignKeyField(model=Loan, null=True)
    item_id = peewee.IntegerField(null=True)
    cost = peewee.FloatField()  # Cost of transaction
    money = peewee.FloatField()  # Physical money recevied
    day = peewee.DateField(default=date.today, index=True)
    created_at = peewee.DateTimeField(default=datetime.now)


class Rating(BaseModel):
    id = peewee.AutoField()
    item = peewee.ForeignKeyField(model=Item, backref="ratings")
    user = peewee.ForeignKeyField(model=User, null=True)
    source = peewee.CharField(default="website")
    weight = peewee.IntegerField(default=1)
    rating = peewee.FloatField()

    class Meta:
        indexes = ((("item", "source", "user"), True),)


class System(BaseModel):
    id = peewee.AutoField()
    key = peewee.CharField(unique=True)
    value = JSONField()


class Log(BaseModel):
    id = peewee.AutoField()
    user = peewee.ForeignKeyField(model=User, null=True)
    text = peewee.CharField(null=True)
    created_at = peewee.DateTimeField(default=datetime.now)
