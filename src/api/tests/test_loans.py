import datetime

import freezegun
import pytest
from conftest import AUTH_ADMIN, AUTH_USER, AUTH_USER_ID, fake_auth_user
from fastapi.testclient import TestClient

import api
from api.main import app
from api.pwmodels import Item, ItemExtension, Ledger, Loan, User, db
from api.system import auth_user
from api.tools import get_next_saturday

client = TestClient(app)
app.dependency_overrides[auth_user] = fake_auth_user

LOAN_EXTEND_MAX = 1
LOAN_EXTEND_WEEKS = 3

USER_ID = 66
ITEM_ID = 158
TODAY = datetime.date.today()


@pytest.fixture
def dbitems():
    "Create basic DB items"
    with db:
        u = User.create(id=USER_ID, name="User", email="user@email", credit=1)
        i = Item.create(id=ITEM_ID, name="Item")
    return {"user": u, "items": [i]}


def test_create_loan(dbitems):
    response = client.post(
        "/loans",
        json={"user": USER_ID, "items": [ITEM_ID]},
        headers=AUTH_ADMIN,
    )
    assert response.status_code == 200

    # Check Item status
    response = client.get(f"/items/{ITEM_ID}")
    assert response.status_code == 200
    item = response.json()
    assert item["status"] == "out"

    # Check item in user loans
    response = client.get(f"/users/{USER_ID}", headers=AUTH_ADMIN)
    assert response.status_code == 200
    user = response.json()
    assert user["loans"][0]["item"] == ITEM_ID
    loan_id = user["loans"][0]["id"]

    # Check Loan status of loan
    response = client.get(f"/loans/{loan_id}", headers=AUTH_ADMIN)
    assert response.status_code == 200
    assert response.json()["status"] == "out"


@pytest.mark.parametrize(
    ("today", "expected"),
    [
        ("2025-11-08 11:59", "2025-11-29"),  # Samedi normal
        ("2025-11-08 12:01", "2025-11-29"),  # Samedi normal après 12:00
        ("2025-10-11", "2025-11-08"),  # Samedi 2025-11-01 férié
        ("2025-12-13", "2026-01-03"),  # Pile pour la réouverture le 3
        ("2025-12-06", "2026-01-03"),  # Une semaine avant la réouverture le 3
        ("2026-07-04", "2026-09-05"),  # Dernier samedi avant Vacances d'été
        ("2026-06-20", "2026-07-04"),  # Avant Vacances d'été -> Retour avant vacances
        ("2026-06-27", "2026-07-04"),  # Avant Vacances d'été -> Retour avant vacances
    ],
)
def test_create_loan_stopdate(dbitems, today, expected):
    "Check that stop date is set to the next saturday + LOAN_WEEKS"

    with freezegun.freeze_time(today):
        response = client.post(
            "/loans",
            json={"user": USER_ID, "items": [ITEM_ID]},
            headers=AUTH_ADMIN,
        )
        assert response.status_code == 200

        body = response.json()
        assert body["loans"][0]["stop"] == expected


def test_create_loan_twice(dbitems):
    "Try to loan the same object twice at the same time"

    response = client.post(
        "/loans",
        json={"user": USER_ID, "items": [ITEM_ID]},
        headers=AUTH_ADMIN,
    )
    assert response.status_code == 200
    loan_id = response.json()["loans"][0]["id"]

    response = client.post(
        "/loans",
        json={"user": USER_ID, "items": [ITEM_ID]},
        headers=AUTH_ADMIN,
    )
    assert response.status_code != 200

    # Return the object, should work now
    client.post(f"/loans/{loan_id}/close", headers=AUTH_ADMIN)
    response = client.post(
        "/loans",
        json={"user": USER_ID, "items": [ITEM_ID]},
        headers=AUTH_ADMIN,
    )
    assert response.status_code == 200


def test_create_loan_item_from_other_user(dbitems):
    "Try to loan the object already loaned to another user (should work)"

    response = client.post(
        "/loans",
        json={"user": USER_ID, "items": [ITEM_ID]},
        headers=AUTH_ADMIN,
    )
    assert response.status_code == 200

    with db:
        u = User.create(name="User2", email="user2@email", credit=1)
    response = client.post(
        "/loans",
        json={"user": u.id, "items": [ITEM_ID]},
        headers=AUTH_ADMIN,
    )
    assert response.status_code == 200

    # Check in DB
    with db:
        assert Loan.get(user=USER_ID, item=ITEM_ID).status == "in"
        assert Loan.get(user=u.id, item=ITEM_ID).status == "out"


def test_create_loan_not_authenticated(dbitems):
    response = client.post("/loans", json={"user": USER_ID})
    assert response.status_code >= 400

    response = client.post("/loans", json={"user": USER_ID}, headers=AUTH_USER)
    assert response.status_code >= 400


def test_close_loan(dbitems):
    # Create loan
    response = client.post(
        "/loans",
        json={"user": USER_ID, "items": [ITEM_ID]},
        headers=AUTH_ADMIN,
    )

    # Check item in user loans
    response = client.get(f"/users/{USER_ID}", headers=AUTH_ADMIN)
    user = response.json()
    loan_id = user["loans"][0]["id"]

    # Try to close it as user: Should fail
    response = client.post(f"/loans/{loan_id}/close", headers=AUTH_USER)
    assert response.status_code >= 400

    # Try to close it as admin: Should work
    response = client.post(f"/loans/{loan_id}/close", headers=AUTH_ADMIN)
    assert response.status_code == 200

    # Check status of loan
    response = client.get(f"/loans/{loan_id}", headers=AUTH_ADMIN)
    assert response.status_code == 200
    assert response.json()["status"] == "in"

    # Check item in user loans
    response = client.get(f"/users/{USER_ID}", headers=AUTH_ADMIN)
    user = response.json()
    assert not user.get("loans")


@pytest.mark.parametrize(
    "stopdate",
    (datetime.date.today(), datetime.date.today() - datetime.timedelta(days=1)),
)
def test_extend_loan_admin(dbitems, stopdate):
    # Create loan
    with db:
        loan = Loan.create(user=USER_ID, item=ITEM_ID, stop=stopdate)

    # Extend it
    for _ in range(LOAN_EXTEND_MAX):
        response = client.post(f"/loans/{loan.id}/extend", headers=AUTH_ADMIN)
        assert response.status_code == 200
        body = response.json()

        # In both case, it should be today + LOAN_EXTEND_WEEKS, aligned on the
        # next opening saturday
        expected = get_next_saturday(
            datetime.date.today() + datetime.timedelta(days=7 * LOAN_EXTEND_WEEKS)
        )
        assert body["stop"] == expected.isoformat()

    # Further extension should not work
    response = client.post(f"/loans/{loan.id}/extend", headers=AUTH_ADMIN)
    assert response.status_code == 400

    # Close loan
    response = client.post(f"/loans/{loan.id}/close", headers=AUTH_ADMIN)
    assert response.status_code == 200


@pytest.mark.parametrize(
    "stopdate",
    (datetime.date.today(), datetime.date.today() - datetime.timedelta(days=1)),
)
def test_extend_loan_user(dbitems, stopdate):
    # Create loan
    with db:
        loan = Loan.create(user=AUTH_USER_ID, item=ITEM_ID, stop=stopdate)

    # Extend it
    for _ in range(LOAN_EXTEND_MAX):
        response = client.post(f"/loans/{loan.id}/extend", headers=AUTH_USER)
        assert response.status_code == 200
        body = response.json()

        # In both case, it should be today + LOAN_EXTEND_WEEKS, aligned on the
        # next opening saturday
        expected = get_next_saturday(
            datetime.date.today() + datetime.timedelta(days=7 * LOAN_EXTEND_WEEKS)
        )
        assert body["stop"] == expected.isoformat()

    # Further extension should not work
    response = client.post(f"/loans/{loan.id}/extend", headers=AUTH_USER)
    assert response.status_code == 400

    # Close loan should not work (Admin feature)
    response = client.post(f"/loans/{loan.id}/close", headers=AUTH_USER)
    assert response.status_code != 200


@pytest.mark.parametrize(
    ("today", "expected"),
    [
        ("2025-11-10", "2025-12-06"),  # Lundi + 3 semaines -> samedi suivant
        ("2025-11-08", "2025-11-29"),  # Samedi + 3 semaines -> pile un samedi
        ("2025-10-11", "2025-11-08"),  # Samedi + 3 semaines férié -> reporté
    ],
)
def test_extend_loan_stopdate(dbitems, today, expected):
    "Check that an extension adds LOAN_EXTEND_WEEKS weeks, on the next opening saturday"

    with freezegun.freeze_time(today):
        with db:
            loan = Loan.create(user=USER_ID, item=ITEM_ID, stop=datetime.date.today())

        response = client.post(f"/loans/{loan.id}/extend", headers=AUTH_ADMIN)
        assert response.status_code == 200
        assert response.json()["stop"] == expected


def test_extend_loan_anotheruser(dbitems):
    # Create loan
    with db:
        loan = Loan.create(user=USER_ID, item=ITEM_ID, stop=datetime.date.today())

    # Extend it
    response = client.post(f"/loans/{loan.id}/extend", headers=AUTH_USER)
    assert response.status_code != 200


def test_delete_loan():
    "Create a user with loans, everything must be removed"
    response = client.post(
        "/users", json={"name": "bob", "email": "bob@nomail"}, headers=AUTH_ADMIN
    )
    user_id = response.json()["id"]
    response = client.post("/items", json={"name": "obj"}, headers=AUTH_ADMIN)
    item_id = response.json()["id"]
    response = client.post(
        "/loans",
        json={"user": user_id, "items": [item_id]},
        headers=AUTH_ADMIN,
    )
    loan_id = response.json()["loans"][0]["id"]

    # Delete via API
    response = client.delete(f"/loans/{loan_id}", headers=AUTH_ADMIN)
    assert response.status_code == 200

    # Check in DB
    with db:
        assert not Loan.get_or_none(Loan.id == loan_id)
        assert Item.get_or_none(Item.id == item_id)
        assert User.get_or_none(User.id == user_id)


def test_loan_cost():
    with db:
        user = User.create(name="Bob", email="bob", credit=10)
        item_outside = Item.create(name="outside")
        item_reg = Item.create(name="reg")

    response = client.post(
        "/loans",
        json={"user": user.id, "items": [item_outside.id, item_reg.id]},
        headers=AUTH_ADMIN,
    ).json()

    # Check costs

    assert response["cost"] == api.config.pricing.regular * 2

    # Check in DB
    with db:
        assert User.get(id=user).credit == 10 - api.config.pricing.regular * 2


def test_loan_subscription():
    with db:
        user = User.create(name="Bob", email="bob", credit=100)

    response = client.post(
        "/loans",
        json={"user": user.id, "items": [-1]},
        headers=AUTH_ADMIN,
    ).json()

    del response["stop_date"]
    assert response == {
        "cost": api.config.pricing.yearly,
        "items_cost": [api.config.pricing.yearly],
        "topay": {"credit": 0, "real": api.config.pricing.yearly},
        "new_credit": 100,
        "loans": [],
    }


def test_loan_subscription_will_reenable_user():
    with db:
        user = User.create(name="Bob", email="bob", credit=100, enabled=False)

    client.post(
        "/loans",
        json={"user": user.id, "items": [-1]},
        headers=AUTH_ADMIN,
    ).json()

    with db:
        user = User.get_by_id(user.id)
        assert user.enabled


@pytest.mark.parametrize(
    ("origdate", "finaldate"),
    [
        (TODAY - datetime.timedelta(days=60), TODAY + datetime.timedelta(days=366)),
        (TODAY, TODAY + datetime.timedelta(days=366)),
        (TODAY + datetime.timedelta(days=100), TODAY + datetime.timedelta(days=466)),
    ],
)
def test_loan_subscription_finaldate(origdate, finaldate):
    "Check with date in past, None and future"
    with db:
        user = User.create(name="Bob", email="bob", subscription=origdate)

    client.post("/loans", json={"user": user.id, "items": [-1]}, headers=AUTH_ADMIN)

    with db:
        user = User.get(id=user.id)
        assert user.subscription == finaldate


def test_loan_fillcard():
    with db:
        user = User.create(name="Bob", email="bob", credit=100)

    response = client.post(
        "/loans",
        json={"user": user.id, "items": [-2]},
        headers=AUTH_ADMIN,
    ).json()

    del response["stop_date"]
    assert response == {
        "cost": api.config.pricing.card,
        "items_cost": [api.config.pricing.card],
        "topay": {"credit": 0, "real": api.config.pricing.card},
        "new_credit": 100 + api.config.pricing.card_value,
        "loans": [],
    }

    with db:
        newuser = User.get(name="Bob")
        assert newuser.credit == 100 + api.config.pricing.card_value


def test_loan_fillcard_simulation():
    with db:
        user = User.create(name="Bob", email="bob", credit=100)

    response = client.post(
        "/loans",
        json={"user": user.id, "items": [-2], "simulation": True},
        headers=AUTH_ADMIN,
    ).json()

    del response["stop_date"]
    assert response == {
        "cost": api.config.pricing.card,
        "items_cost": [api.config.pricing.card],
        "topay": {"credit": 0, "real": api.config.pricing.card},
        "new_credit": 100 + api.config.pricing.card_value,
        "loans": [],
    }

    with db:
        newuser = User.get(name="Bob")
        assert newuser.credit == 100


def test_loan_fillcard_plus_subscription():
    with db:
        user = User.create(name="Bob", email="bob", credit=100)

    response = client.post(
        "/loans",
        json={"user": user.id, "items": [-1, -2]},
        headers=AUTH_ADMIN,
    ).json()

    del response["stop_date"]
    assert response == {
        "cost": api.config.pricing.yearly + api.config.pricing.card,
        "items_cost": [api.config.pricing.yearly, api.config.pricing.card],
        "topay": {
            "credit": 0,
            "real": api.config.pricing.yearly + api.config.pricing.card,
        },
        "new_credit": 100 + api.config.pricing.card_value,
        "loans": [],
    }


def test_loan_fillcard_plus_item():
    with db:
        user = User.create(name="Bob", email="bob", credit=0.5)
        item_r1 = Item.create(name="reg")
        item_r2 = Item.create(name="reg")

    response = client.post(
        "/loans",
        json={"user": user.id, "items": [item_r1.id, item_r2.id, -2]},  # + Subscription
        headers=AUTH_ADMIN,
    ).json()

    # Check there is a loan, and remove it for comparison
    assert response["loans"]
    response["loans"] = []

    del response["stop_date"]
    assert response == {
        "cost": api.config.pricing.regular * 2 + api.config.pricing.card,
        "items_cost": [
            api.config.pricing.regular,
            api.config.pricing.regular,
            api.config.pricing.card,
        ],
        "topay": {
            "credit": api.config.pricing.regular * 2,
            "real": api.config.pricing.card,
        },
        "new_credit": api.config.pricing.card_value - api.config.pricing.regular,
        "loans": [],
    }

    with db:
        newuser = User.get(name="Bob")
        assert (
            newuser.credit == api.config.pricing.card_value - api.config.pricing.regular
        )


def test_loan_fillcard_benevole():
    with db:
        user = User.create(name="Bob", email="bob", role="benevole", credit=1)
        item_big = Item.create(name="big", big=True)

    response = client.post(
        "/loans",
        json={"user": user.id, "items": [item_big.id, -2]},  # Item + Subscription
        headers=AUTH_ADMIN,
    ).json()

    # Check there is a loan, and remove it for comparison
    assert response["loans"]
    response["loans"] = []

    del response["stop_date"]
    assert response == {
        "cost": api.config.pricing.card,
        "items_cost": [0, api.config.pricing.card],
        "topay": {"credit": 0, "real": api.config.pricing.card},
        "new_credit": 1 + api.config.pricing.card_value,
        "loans": [],
    }

    with db:
        newuser = User.get(name="Bob")
        assert newuser.credit == 1 + api.config.pricing.card_value


def test_loan_fillcard_admin():
    with db:
        user = User.create(name="Bob", email="bob", role="admin", credit=1)
        item_big = Item.create(name="big", big=True)

    response = client.post(
        "/loans",
        json={"user": user.id, "items": [item_big.id, -2]},  # Item + Subscription
        headers=AUTH_ADMIN,
    ).json()

    # Check there is a loan, and remove it for comparison
    assert response["loans"]
    response["loans"] = []

    del response["stop_date"]
    assert response == {
        "cost": api.config.pricing.card,
        "items_cost": [0, api.config.pricing.card],
        "topay": {"credit": 0, "real": api.config.pricing.card},
        "new_credit": 1 + api.config.pricing.card_value,
        "loans": [],
    }

    with db:
        newuser = User.get(name="Bob")
        assert newuser.credit == 1 + api.config.pricing.card_value


def _make_base_and_ext(credit=0):
    "Create a user, a base game and its extension; return ids"
    with db:
        user = User.create(name="Bob", credit=credit)
        base = Item.create(name="base")
        ext = Item.create(name="ext")
        ItemExtension.create(extension=ext, base=base)
    return user.id, base.id, ext.id


def test_loan_extension_free_with_base():
    user_id, base_id, ext_id = _make_base_and_ext()

    # Simulation first: extension is free, no DB writes
    response = client.post(
        "/loans",
        json={"user": user_id, "items": [base_id, ext_id], "simulation": True},
        headers=AUTH_ADMIN,
    )
    assert response.status_code == 200
    body = response.json()
    assert body["items_cost"] == [api.config.pricing.regular, 0]
    assert body["cost"] == api.config.pricing.regular
    with db:
        assert Loan.select().count() == 0
        assert Ledger.select().count() == 0

    # Real loan
    response = client.post(
        "/loans",
        json={"user": user_id, "items": [base_id, ext_id]},
        headers=AUTH_ADMIN,
    )
    assert response.status_code == 200
    body = response.json()
    assert body["items_cost"] == [api.config.pricing.regular, 0]
    assert body["cost"] == api.config.pricing.regular
    assert body["topay"] == {"credit": 0, "real": api.config.pricing.regular}

    # Ledger: extension line at cost=0, money=0
    with db:
        loans = list(Loan.select().where(Loan.user == user_id, Loan.status == "out"))
        assert len(loans) == 2
        entries = {e.item_id: e for e in Ledger.select().where(Ledger.user == user_id)}
        assert entries[base_id].cost == api.config.pricing.regular
        assert entries[ext_id].cost == 0
        assert entries[ext_id].money == 0


def test_loan_extension_alone_pays():
    user_id, _base_id, ext_id = _make_base_and_ext()
    response = client.post(
        "/loans",
        json={"user": user_id, "items": [ext_id]},
        headers=AUTH_ADMIN,
    )
    assert response.status_code == 200
    body = response.json()
    assert body["items_cost"] == [api.config.pricing.regular]
    assert body["cost"] == api.config.pricing.regular


def test_loan_extension_wrong_base_pays():
    user_id, _base_id, ext_id = _make_base_and_ext()
    with db:
        other = Item.create(name="other")
    response = client.post(
        "/loans",
        json={"user": user_id, "items": [other.id, ext_id]},
        headers=AUTH_ADMIN,
    )
    assert response.status_code == 200
    body = response.json()
    assert body["items_cost"] == [
        api.config.pricing.regular,
        api.config.pricing.regular,
    ]
    assert body["cost"] == 2 * api.config.pricing.regular


def test_loan_extension_multi_free():
    user_id, base_id, ext_id = _make_base_and_ext()
    with db:
        ext2 = Item.create(name="ext2")
        ItemExtension.create(extension=ext2, base=base_id)
    response = client.post(
        "/loans",
        json={"user": user_id, "items": [base_id, ext_id, ext2.id]},
        headers=AUTH_ADMIN,
    )
    assert response.status_code == 200
    body = response.json()
    assert body["items_cost"] == [api.config.pricing.regular, 0, 0]
    assert body["cost"] == api.config.pricing.regular


def test_loan_extension_base_already_out_still_pays():
    "Base already borrowed by the user but absent from the cart -> extension pays"
    user_id, base_id, ext_id = _make_base_and_ext()
    response = client.post(
        "/loans", json={"user": user_id, "items": [base_id]}, headers=AUTH_ADMIN
    )
    assert response.status_code == 200

    response = client.post(
        "/loans", json={"user": user_id, "items": [ext_id]}, headers=AUTH_ADMIN
    )
    assert response.status_code == 200
    body = response.json()
    assert body["items_cost"] == [api.config.pricing.regular]


def test_loan_extension_benevole_stays_free():
    with db:
        user = User.create(name="Bob", role="benevole", credit=0)
        base = Item.create(name="base")
        ext = Item.create(name="ext")
        ItemExtension.create(extension=ext, base=base)
    response = client.post(
        "/loans",
        json={"user": user.id, "items": [base.id, ext.id]},
        headers=AUTH_ADMIN,
    )
    assert response.status_code == 200
    body = response.json()
    assert body["items_cost"] == [0, 0]
    assert body["cost"] == 0
