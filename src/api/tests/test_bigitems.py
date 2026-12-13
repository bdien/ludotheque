import csv
import io
import logging

import pytest
from conftest import AUTH_ADMIN, AUTH_USER, fake_auth_user
from fastapi.testclient import TestClient

from api.main import app
from api.pwmodels import BigItem, BigLoan, BigLoanItem, User, db
from api.system import auth_user

client = TestClient(app)
app.dependency_overrides[auth_user] = fake_auth_user


@pytest.fixture
def bigitems():
    "Create basic DB items"
    with db:
        logging.getLogger("peewee").setLevel(logging.WARNING)
        user = User.create(id=66, name="User", email="user@email")
        big1 = BigItem.create(id=158, name="BigOne", big=True)
        big2 = BigItem.create(id=159, name="BigTwo", big=True)
        logging.getLogger("peewee").setLevel(logging.DEBUG)
    return {
        "user": user,
        "big1": big1,
        "big2": big2,
    }


def test_get(bigitems):
    response = client.get(f"/bigitems/{bigitems['big1'].id}")
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == bigitems["big1"].id
    assert data["name"] == bigitems["big1"].name
    assert data["status"] == "in"
    assert "return_date" not in data


@pytest.mark.parametrize("auth", [None, AUTH_ADMIN])
def test_get_loaned(bigitems, auth):

    # Create 3 loans, one done, one in progress, one requested
    with db:
        b = BigLoan.create(
            user=bigitems["user"].id,
            name="Bob",
            start="2023-06-01",
            stop="2023-06-10",
            status="in",
        )
        BigLoanItem.create(loan=b, item=bigitems["big1"].id)
        b = BigLoan.create(
            user=bigitems["user"].id,
            name="Bob",
            start="2024-06-01",
            stop="2024-06-10T18:45:00",
            status="out",
        )
        BigLoanItem.create(loan=b, item=bigitems["big1"].id)
        b = BigLoan.create(
            user=bigitems["user"].id,
            name="Bob",
            start="2024-06-02",
            stop="2024-06-11",
            status="request",
        )
        BigLoanItem.create(loan=b, item=bigitems["big1"].id)

    response = client.get(f"/bigitems/{bigitems['big1'].id}", headers=auth)
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == bigitems["big1"].id
    assert data["name"] == bigitems["big1"].name
    assert data["status"] == "out"
    if auth == AUTH_ADMIN:
        assert data["return_date"] == "2024-06-10T18:45:00"
    else:
        assert "return_date" not in data


def test_getall(bigitems):
    response = client.get("/bigitems")
    assert response.status_code == 200
    data = response.json()

    assert isinstance(data, list)
    assert [item["id"] for item in data] == [bigitems["big1"].id, bigitems["big2"].id]
    assert all(item["status"] == "in" and "return_date" not in item for item in data)


def test_getall_params(bigitems):

    response = client.get("/bigitems?nb=1")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1

    response = client.get("/bigitems?q=BigTwo")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["id"] == bigitems["big2"].id


@pytest.mark.parametrize("auth", [None, AUTH_ADMIN])
def test_getall_loaned(bigitems, auth):

    # Create multiple loans
    with db:
        # Big1 is OUT
        b = BigLoan.create(
            user=bigitems["user"].id,
            name="Bob",
            start="2023-06-01",
            stop="2023-06-10",
            status="in",
        )
        BigLoanItem.create(loan=b, item=bigitems["big1"].id)
        b = BigLoan.create(
            user=bigitems["user"].id,
            name="Bob",
            start="2024-06-01",
            stop="2024-06-10T18:45:00",
            status="out",
        )
        BigLoanItem.create(loan=b, item=bigitems["big1"].id)

        # Big2 is IN
        BigLoanItem.create(loan=b, item=bigitems["big2"].id)
        b = BigLoan.create(
            user=bigitems["user"].id,
            name="Bob",
            start="2024-06-02",
            stop="2024-06-11",
            status="in",
        )
        BigLoanItem.create(loan=b, item=bigitems["big2"].id)
        b = BigLoan.create(
            user=bigitems["user"].id,
            name="Bob",
            start="2024-06-03",
            status="request",
        )
        BigLoanItem.create(loan=b, item=bigitems["big1"].id)

    response = client.get("/bigitems", headers=auth)
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 2

    big1 = next(item for item in data if item["id"] == bigitems["big1"].id)
    big2 = next(item for item in data if item["id"] == bigitems["big2"].id)

    assert big1["status"] == "out"
    if auth == AUTH_ADMIN:
        assert big1["return_date"] == "2024-06-10T18:45:00"
    else:
        assert "return_date" not in big1

    assert big2["status"] == "in"
    assert "return_date" not in big2


def test_bigitems_export(bigitems):
    "Export big item as CSV"

    # Create a loan in progress for Big1
    with db:
        bl = BigLoan.create(
            user=bigitems["user"].id,
            name="Bob",
            start="2023-01-01",
            stop="2023-01-10",
            status="out",
        )
        BigLoanItem.create(loan=bl, item=bigitems["big1"].id)

    response = client.get("/bigitems/export", headers=AUTH_ADMIN)
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")

    # Check CSV
    print(response.text)
    csv_rows = csv.DictReader(io.StringIO(response.text), delimiter=";")
    assert csv_rows.fieldnames == ["id", "name", "enabled", "created_at", "status"]
    rows_by_id = {row["id"]: row for row in csv_rows}
    assert set(rows_by_id) == {str(bigitems["big1"].id), str(bigitems["big2"].id)}
    assert rows_by_id[str(bigitems["big1"].id)] == {
        "id": str(bigitems["big1"].id),
        "name": "BigOne",
        "enabled": "True",
        "created_at": str(bigitems["big1"].created_at),
        "status": "out",
    }
    assert rows_by_id[str(bigitems["big2"].id)] == {
        "id": str(bigitems["big2"].id),
        "name": "BigTwo",
        "enabled": "True",
        "created_at": str(bigitems["big2"].created_at),
        "status": "in",
    }


def test_create():
    response = client.post(
        "/bigitems",
        json={"name": "NewBig", "players_min": 2, "players_max": 6},
        headers=AUTH_ADMIN,
    )
    assert response.status_code == 200
    data = response.json()

    with db:
        item = BigItem.get(id=data["id"])
        assert item.name == "NewBig"
        assert item.players_min == 2
        assert item.players_max == 6
        assert item.enabled is True
        assert item.pictures == []


def test_create_requires_name():
    response = client.post("/bigitems", json={}, headers=AUTH_ADMIN)
    assert response.status_code == 400


def test_create_forbidden():
    response = client.post("/bigitems", json={"name": "NewBig"}, headers=AUTH_USER)
    assert response.status_code == 403


def test_delete(bigitems):

    # Create a past loan on the big item to ensure it is not deleted
    with db:
        bl = BigLoan.create(
            user=bigitems["user"].id,
            name="Bob",
            start="2023-01-01",
            stop="2023-01-10",
            status="in",
        )
        BigLoanItem.create(loan=bl, item=bigitems["big1"].id)

    response = client.delete(f"/bigitems/{bigitems['big1'].id}", headers=AUTH_ADMIN)
    assert response.status_code == 200

    # Check DB
    with db:
        assert not BigItem.get_or_none(id=bigitems["big1"].id)
        assert not BigLoanItem.get_or_none(item=bigitems["big1"].id, loan=bl.id)
        assert BigLoan.get_or_none(id=bl.id)
