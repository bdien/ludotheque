import pytest
from conftest import AUTH_ADMIN, fake_auth_user
from fastapi.testclient import TestClient

import api
from api.main import app
from api.pwmodels import BigItem, BigLoan, BigLoanItem, Item, User, db
from api.system import auth_user

client = TestClient(app)
app.dependency_overrides[auth_user] = fake_auth_user


@pytest.fixture
def bigitems():
    "Create basic DB items"
    with db:
        user = User.create(id=66, name="User", email="user@email")
        big1 = BigItem.create(id=158, name="BigOne")
        big2 = BigItem.create(id=159, name="BigTwo")
        reg = Item.create(id=160, name="Reg")
    return {
        "user": user,
        "big1": big1,
        "big2": big2,
        "reg": reg,
    }


def loan_payload(user_id: int, items: list[int]):
    "Minimum valid payload"
    return {
        "user_id": user_id,
        "items": items,
        "start": "2044-06-01T10:00:00",
        "stop": "2044-06-10T10:00:00",
        "phone": "1234567890",
    }


def test_bigloan_create_member_simulation(bigitems):
    "Create a big loan for a registered member: name is taken from the user"

    response = client.post(
        "/bigloans",
        json={
            "user_id": bigitems["user"].id,
            "items": [bigitems["big1"].id],
            "simulation": True,
        },
        headers=AUTH_ADMIN,
    )
    print(response.json())
    assert response.status_code == 200
    result = response.json()
    assert result["name"] == "User"
    assert result["status"] == "request"
    assert result["user_id"] == bigitems["user"].id
    assert result["deposit"] == 80


def test_bigloan_create_member(bigitems):
    "Create a big loan for a registered member: name is taken from the user"

    response = client.post(
        "/bigloans",
        json=loan_payload(bigitems["user"].id, [bigitems["big1"].id]),
        headers=AUTH_ADMIN,
    )
    print(response.json())
    assert response.status_code == 200
    result = response.json()
    print(result)
    assert result["id"]
    assert result["name"] == "User"
    assert result["status"] == "request"
    assert result["user_id"] == bigitems["user"].id
    assert result["deposit"] == api.config.pricing_big.deposit_single
    assert result["cost"] == api.config.pricing_big.members

    # Check DB
    with db:
        entry = BigLoan.get(id=result["id"])
        assert BigLoanItem.select().where(BigLoanItem.loan == entry).exists()


def test_bigloan_create_missingfields(bigitems):
    "Create a big loan for a registered member: name is taken from the user"

    req = {
        "user_id": bigitems["user"].id,
        "items": [bigitems["big1"].id],
    }
    response = client.post("/bigloans", json=req, headers=AUTH_ADMIN)
    # Should fail (Missing start,stop dates and phone number)
    assert response.status_code >= 400


def test_bigloan_delete(bigitems):
    # Create bigloan
    response = client.post(
        "/bigloans",
        json=loan_payload(bigitems["user"].id, [bigitems["big1"].id]),
        headers=AUTH_ADMIN,
    )
    assert response.status_code == 200
    result = response.json()
    bigloan_id = result["id"]

    # Check DB
    with db:
        assert BigLoan.get_or_none(id=bigloan_id)
        assert BigLoanItem.select().where(BigLoanItem.loan == bigloan_id).exists()

    # Delete bigloan
    response = client.delete(f"/bigloans/{bigloan_id}", headers=AUTH_ADMIN)
    assert response.status_code == 200
    result = response.json()
    assert result == "OK"

    # Check DB
    with db:
        assert not BigLoan.get_or_none(id=bigloan_id)
        assert not BigLoanItem.select().where(BigLoanItem.loan == bigloan_id).exists()


def test_bigloan_start(bigitems):
    # Create bigloan
    response = client.post(
        "/bigloans",
        json=loan_payload(bigitems["user"].id, [bigitems["big1"].id]),
        headers=AUTH_ADMIN,
    )
    assert response.status_code == 200
    result = response.json()
    bigloan_id = result["id"]

    # Start bigloan
    response = client.post(f"/bigloans/{bigloan_id}/start", headers=AUTH_ADMIN)
    assert response.status_code == 200
    result = response.json()
    assert result["id"] == bigloan_id
    assert result["items"] == [bigitems["big1"].id]
    assert result["status"] == "out"
