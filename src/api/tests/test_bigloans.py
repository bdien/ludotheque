import pytest
from conftest import AUTH_ADMIN, fake_auth_user
from fastapi.testclient import TestClient

import api
from api.main import app
from api.pwmodels import BigLoan, Item, User, db
from api.system import auth_user

client = TestClient(app)
app.dependency_overrides[auth_user] = fake_auth_user


@pytest.fixture
def bigitems():
    "Create basic DB items"
    with db:
        user = User.create(id=66, name="User", email="user@email")
        big1 = Item.create(id=158, name="BigOne", big=True)
        big2 = Item.create(id=159, name="BigTwo", big=True)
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
        "user_phone": "1234567890",
    }


def test_bigloan_create_member_simulation(bigitems):
    "Create a big loan for a registered member: name is taken from the user"

    response = client.post(
        "/api/bigloans",
        json={
            "user_id": bigitems["user"].id,
            "items": [bigitems["big1"].id],
            "simulation": True,
        },
        headers=AUTH_ADMIN,
    )
    assert response.status_code == 200
    result = response.json()
    print(result)
    assert result["name"] == "User"
    assert result["status"] == "request"
    assert result["user_id"] == bigitems["user"].id
    assert result["deposit"] == 80


def test_bigloan_create_member(bigitems):
    "Create a big loan for a registered member: name is taken from the user"

    response = client.post(
        "/api/bigloans",
        json=loan_payload(bigitems["user"].id, [bigitems["big1"].id]),
        headers=AUTH_ADMIN,
    )
    assert response.status_code == 200

    result = response.json()
    print(result)
    assert result["id"]
    assert result["name"] == "User"
    assert result["status"] == "request"
    assert result["user_id"] == bigitems["user"].id
    assert result["deposit"] == api.config.pricing_big.deposit_single
    assert result["cost"] == api.config.pricing_big.regular

    # Check DB
    with db:
        entry = BigLoan.get(id=result["id"])
        assert entry.items == [bigitems["big1"].id]


def test_bigloan_create_missingfields(bigitems):
    "Create a big loan for a registered member: name is taken from the user"

    req = {
        "user_id": bigitems["user"].id,
        "items": [bigitems["big1"].id],
    }
    response = client.post("/api/bigloans", json=req, headers=AUTH_ADMIN)
    # Should fail (Missing start,stop dates and phone number)
    assert response.status_code >= 400


def test_bigloan_delete(bigitems):
    # Create bigloan
    response = client.post(
        "/api/bigloans",
        json=loan_payload(bigitems["user"].id, [bigitems["big1"].id]),
        headers=AUTH_ADMIN,
    )
    assert response.status_code == 200
    result = response.json()
    bigloan_id = result["id"]

    # Delete bigloan
    response = client.delete(f"/api/bigloans/{bigloan_id}", headers=AUTH_ADMIN)
    assert response.status_code == 200
    result = response.json()
    assert result["status"] == "OK"


# def test_bigloan_start(bigitems):
#     # Create bigloan
#     response = client.post("/api/bigloans", json=loan_payload(bigitems["user"].id, [bigitems["big1"].id]), headers=AUTH_ADMIN)
#     assert response.status_code == 200
#     result = response.json()
#     bigloan_id = result["id"]

#     # Start bigloan
#     response = client.post(f"/api/bigloans/{bigloan_id}/start", headers=AUTH_ADMIN)
#     assert response.status_code == 200
#     result = response.json()

#     assert result["status"] == "OK"
