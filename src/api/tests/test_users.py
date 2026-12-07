import csv
import datetime
import io

import pytest
from conftest import AUTH_ADMIN, AUTH_USER, fake_auth_user
from fastapi.testclient import TestClient

from api.main import app
from api.pwmodels import EMail, Item, Loan, User, db
from api.system import auth_user
from api.users import _users_to_notify_lateloand

client = TestClient(app)
app.dependency_overrides[auth_user] = fake_auth_user


def test_get_preferences():
    response = client.get("/users/me/preferences", headers=AUTH_USER)
    assert response.status_code == 200
    assert response.json() == {"newsletter_optin": True, "email_optin": True}


@pytest.mark.parametrize("key", ("newsletter_optin", "email_optin"))
def test_patch_preferences(key):
    expected = {"newsletter_optin": True, "email_optin": True, key: False}
    response = client.patch(
        "/users/me/preferences", json={key: False}, headers=AUTH_USER
    )
    assert response.status_code == 200
    assert response.json() == expected
    assert client.get("/users/me/preferences", headers=AUTH_USER).json() == expected

    with db:
        user = User.get_by_id(8)
        assert not getattr(user, key)


def test_patch_both_preferences():
    preferences = {"newsletter_optin": False, "email_optin": False}
    response = client.patch(
        "/users/me/preferences", json=preferences, headers=AUTH_USER
    )
    assert response.status_code == 200
    assert response.json() == preferences


@pytest.mark.parametrize("key", ("newsletter_optin", "email_optin"))
@pytest.mark.parametrize("value", (0, 1, "false", None))
def test_patch_preferences_requires_boolean(key, value):
    response = client.patch(
        "/users/me/preferences", json={key: value}, headers=AUTH_USER
    )
    assert response.status_code == 400
    assert client.get("/users/me/preferences", headers=AUTH_USER).json() == {
        "newsletter_optin": True,
        "email_optin": True,
    }


@pytest.mark.parametrize("body", ({}, {"unknown": False}))
def test_patch_preferences_requires_update(body):
    response = client.patch("/users/me/preferences", json=body, headers=AUTH_USER)
    assert response.status_code == 400
    assert response.json() == {"detail": "Nothing to update"}


@pytest.mark.parametrize("method", ("GET", "PATCH"))
def test_preferences_requires_authentication(method):
    response = client.request(method, "/users/me/preferences")
    assert response.status_code == 401


def test_create_user():
    response = client.post(
        "/users",
        json={"name": "bob", "emails": ["bob@nomail", "bab@nomail"]},
        headers=AUTH_ADMIN,
    )
    assert response.status_code == 200
    newuser = response.json()
    assert "id" in newuser

    # Check in DB
    with db:
        user_db = User.get_by_id(newuser["id"])
        assert user_db.name == "bob"
        email_db = EMail.get(email="bob@nomail")
        assert email_db.user == user_db

    # Check in API
    response = client.get(f"/users/{newuser['id']}", headers=AUTH_ADMIN)
    assert response.status_code == 200
    user = response.json()
    assert user["name"] == "bob"
    assert user["emails"] == ["bob@nomail", "bab@nomail"]


def test_create_user_attributes():
    newjson = {"name": "bob", "emails": ["bob@nomail"], "credit": 3, "role": "admin"}
    response = client.post("/users", json=newjson, headers=AUTH_ADMIN)
    newUser = response.json()

    # Check in API
    response = client.get(f"/users/{newUser['id']}", headers=AUTH_ADMIN)
    User = response.json()
    assert newjson.items() <= User.items()


@pytest.mark.parametrize("credit", (0, "", 100))
def test_create_user_valid_credit(credit):
    newjson = {"name": "bob", "credit": credit, "role": "admin"}
    response = client.post("/users", json=newjson, headers=AUTH_ADMIN)
    assert response.status_code == 200


@pytest.mark.parametrize("credit", (-33, 500))
def test_create_user_invalid_credit(credit):
    newjson = {"name": "bob", "credit": credit, "role": "admin"}
    response = client.post("/users", json=newjson, headers=AUTH_ADMIN)
    assert response.status_code == 400


def test_delete_user():
    "Create a user with loans, everything must be replaced by NULL (except item)"
    response = client.post(
        "/users", json={"name": "bob", "email": "bob@nomail"}, headers=AUTH_ADMIN
    )
    user_id = response.json()["id"]
    response = client.post("/items", json={"name": "obj"}, headers=AUTH_ADMIN)
    print(response.json())
    item_id = response.json()["id"]
    response = client.post(
        "/loans",
        json={"user": user_id, "items": [item_id], "cost": 0},
        headers=AUTH_ADMIN,
    )
    loan_id = response.json()["loans"][0]["id"]

    # Delete via API
    response = client.delete(f"/users/{user_id}", headers=AUTH_ADMIN)
    assert response.status_code == 200

    # Check in DB
    with db:
        assert not User.get_or_none(User.id == user_id)

        # Loan should stay
        loan = Loan.get_or_none(Loan.id == loan_id)
        assert loan.user_id is None
        assert not EMail.get_or_none(EMail.email == "bob@nomail")
        assert Item.get_or_none(Item.id == item_id)


def test_delete_unknown_user():
    # Delete via API
    response = client.delete("/users/7", headers=AUTH_ADMIN)
    assert response.status_code == 404


def test_delete_not_authenticated():
    response = client.delete("/users/7")
    assert response.status_code >= 400

    response = client.delete("/users/7", headers=AUTH_USER)
    assert response.status_code >= 400


@pytest.mark.parametrize(
    ("toedit"),
    [{"name": "newname"}, {"emails": ["alice@nomail"]}, {"role": "operator"}],
)
def test_edit_user_attributes(toedit: dict):
    # Create User
    newjson = {"name": "bob", "emails": ["bob@nomail"], "credit": 3, "role": "admin"}
    response = client.post("/users", json=newjson, headers=AUTH_ADMIN)
    newUser = response.json()

    # Edit with APi
    newjson |= toedit
    response = client.post(f"/users/{newUser['id']}", json=newjson, headers=AUTH_ADMIN)
    assert response.status_code == 200

    # Check in API
    response = client.get(f"/users/{newUser['id']}", headers=AUTH_ADMIN)
    User = response.json()
    assert newjson.items() <= User.items()


def test_get_users():
    # Create Users
    User1 = {"name": "alice", "emails": ["2@nomail", "alice@nomail"]}
    User2 = {"name": "bob", "emails": ["bob@nomail"], "credit": 3, "role": "admin"}
    response = client.post("/users", json=User1, headers=AUTH_ADMIN)
    response = client.post("/users", json=User2, headers=AUTH_ADMIN)

    # Check in API
    response = client.get("/users", headers=AUTH_ADMIN)
    users = response.json()
    import json

    # Email order causing issues
    del User1["emails"]

    print(json.dumps(users, indent=2))
    assert len(users) == 4  # 2 already created in conftest
    assert set(users[1]["emails"]) == {"2@nomail", "alice@nomail"}
    assert User1.items() <= users[1].items()
    assert User2.items() <= users[2].items()

    # Limit get Users to 1 User
    response = client.get("/users?nb=1", headers=AUTH_ADMIN)
    users = response.json()
    assert len(users) == 1


def test_export_users():
    "Export users as CSV"

    # Create exported data
    with db:
        member = User.create(
            name="Alice; Bob",
            enabled=False,
            role="user",
            subscription=datetime.date(2026, 12, 31),
            created_at=datetime.date(2026, 1, 1),
        )
        EMail.create(user=member, email="alice@nomail")

    response = client.get("/users/export", headers=AUTH_ADMIN)
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")

    # Check CSV
    csv_rows = csv.DictReader(io.StringIO(response.text), delimiter=";")
    assert csv_rows.fieldnames == [
        "id",
        "name",
        "enabled",
        "role",
        "subscription",
        "created_at",
    ]
    rows_by_id = {row["id"]: row for row in csv_rows}
    assert set(rows_by_id) == {"1", "8", str(member.id)}
    assert rows_by_id[str(member.id)] == {
        "id": str(member.id),
        "name": "Alice; Bob",
        "enabled": "False",
        "role": "user",
        "subscription": "2026-12-31",
        "created_at": "2026-01-01",
    }


def test_export_users_requires_user_manage():
    response = client.get("/users/export", headers=AUTH_USER)
    assert response.status_code == 403


@pytest.mark.parametrize("pattern", ["Hélène", "helen", "len"])
def test_search_users(pattern):
    User1 = {"name": "Hélène", "email": "alice@nomail"}
    User2 = {"name": "bob", "email": "bob@nomail", "credit": 3, "role": "admin"}
    response = client.post("/users", json=User1, headers=AUTH_ADMIN)
    response = client.post("/users", json=User2, headers=AUTH_ADMIN)

    # Check in API
    response = client.get(f"/users?q={pattern}", headers=AUTH_ADMIN)
    users = response.json()
    assert len(users) == 1
    assert users[0]["name"] == "Hélène"

    # Check in API, QuickSearch
    response = client.get(f"/users/search?q={pattern}", headers=AUTH_ADMIN)
    users = response.json()
    assert len(users) == 1
    assert users[0]["name"] == "Hélène"


def test_get_users_loancount():
    # Create a user without loan
    response = client.post(
        "/users", json={"name": "bob", "email": "bob@nomail"}, headers=AUTH_ADMIN
    )
    user_id = response.json()["id"]

    # Check API
    response = client.get(f"/users/{user_id}", headers=AUTH_ADMIN)
    user = response.json()
    assert len(user.get("loans", [])) == 0

    # Create a loan
    response = client.post("/items", json={"name": "obj"}, headers=AUTH_ADMIN)
    item_id = response.json()["id"]
    response = client.post(
        "/loans",
        json={"user": user_id, "items": [item_id], "cost": 0},
        headers=AUTH_ADMIN,
    )
    response.json()["loans"][0]["id"]

    # Check API
    response = client.get(f"/users/{user_id}", headers=AUTH_ADMIN)
    user = response.json()
    assert len(user["loans"]) == 1


def test_user_use_lowest_id():
    "Check if lowest possible ID is used"

    # 1 is already created

    newjson = {"name": "A", "email": "A"}
    response = client.post("/users", json=newjson, headers=AUTH_ADMIN)
    newUser = response.json()
    assert newUser["id"] == 2

    newjson = {"name": "B", "email": "B"}
    response = client.post("/users", json=newjson, headers=AUTH_ADMIN)
    newUser = response.json()
    assert newUser["id"] == 3

    newjson = {"name": "D", "email": "D"}
    response = client.post("/users", json=newjson, headers=AUTH_ADMIN)
    newUser = response.json()
    assert newUser["id"] == 4

    with db:
        User.delete().where(User.id == 2).execute()

    newjson = {"name": "E", "email": "E"}
    response = client.post("/users", json=newjson, headers=AUTH_ADMIN)
    newUser = response.json()
    assert newUser["id"] == 2


def test_users_to_notify_lateloand():
    # Create two users
    with db:
        User.create(name="User1")
        user2 = User.create(name="User2")
        item1 = Item.create(name="Jeu1")
        loan1 = Loan.create(user=user2, item=item1)

        # Should not return anything
        assert not _users_to_notify_lateloand()

        # Update the loan to be nearly late -> Nobody
        loan1.stop = datetime.date.today() - datetime.timedelta(days=14 - 1)
        loan1.save()
        assert not _users_to_notify_lateloand()

        # Update the loan to be late -> User2
        loan1.stop = datetime.date.today() - datetime.timedelta(days=14 + 1)
        loan1.save()
        assert _users_to_notify_lateloand() == [user2.id]

        # Disable user2
        user2.enabled = False
        user2.save()
        assert not _users_to_notify_lateloand()
        user2.enabled = True

        # User2 was notified not too long ago
        user2.last_warning = datetime.date.today() - datetime.timedelta(days=21 - 1)
        user2.save()
        assert not _users_to_notify_lateloand()

        # User2 was notified a while ago
        user2.last_warning = datetime.date.today() - datetime.timedelta(days=21 + 1)
        user2.save()
        assert _users_to_notify_lateloand() == [user2.id]

        # Loan has been returned
        loan1.status = "in"
        loan1.save()
        assert not _users_to_notify_lateloand()
