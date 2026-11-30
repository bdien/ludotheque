import pytest
from conftest import AUTH_ADMIN, AUTH_USER, fake_auth_user
from fastapi.testclient import TestClient

import api
import api.internalconfig
from api.main import app
from api.system import auth_user

client = TestClient(app)
app.dependency_overrides[auth_user] = fake_auth_user


@pytest.fixture(autouse=True)
def reset_config_cache():
    api.internalconfig.get_config.cache_clear()


# ---------------------------------------------------------------------------
# get_config / get_config_all - defaults
# ---------------------------------------------------------------------------


def test_get_config_returns_default():
    assert api.config.loan_weeks == 3
    assert api.config.loan_weeks_summer == 8
    assert api.config.loan_maxitems == 8
    assert api.config.apikey_prefix == "akld"
    assert api.config.summer_mode is False
    assert not api.config.planning_url


def test_get_config_pricing_default():
    assert api.config.pricing.regular == 0.5
    assert api.config.pricing.card == 12
    assert api.config.pricing_big.regular == 5


def test_get_config_unknown_key_returns_none():
    with pytest.raises(ValueError, match="validation error"):
        api.config.does_not_exist = 1


def test_get_config_override():
    api.config.loan_weeks = 99
    api.config.save()
    assert api.config.loan_weeks == 99

    # other defaults unaffected
    assert api.config.loan_weeks_summer == 8


# ---------------------------------------------------------------------------
# Router GET /config - auth
# ---------------------------------------------------------------------------


def test_router_get_config_unauthenticated():
    response = client.get("/config")
    assert response.status_code == 401


def test_router_get_config_forbidden_for_user():
    response = client.get("/config", headers=AUTH_USER)
    assert response.status_code == 403


def test_router_get_config_success_admin():
    response = client.get("/config", headers=AUTH_ADMIN)
    assert response.status_code == 200
    data = response.json()
    assert data["loan_weeks"] == 3
    assert data["pricing"]["regular"] == 0.5


def test_router_get_config_reflects_override():
    api.config.loan_weeks = 55
    api.config.save()

    response = client.get("/config", headers=AUTH_ADMIN)
    assert response.status_code == 200
    assert response.json()["loan_weeks"] == 55


# ---------------------------------------------------------------------------
# Router POST /config - auth + persistence
# ---------------------------------------------------------------------------


def test_router_set_config_unauthenticated():
    response = client.post("/config", json={"loan_weeks": 10})
    assert response.status_code == 401


def test_router_set_config_forbidden_for_user():
    response = client.post("/config", json={"loan_weeks": 10}, headers=AUTH_USER)
    assert response.status_code == 403


def test_router_set_config_update_existing():
    client.post("/config", json={"loan_weeks": 10}, headers=AUTH_ADMIN)
    client.post("/config", json={"loan_weeks": 20}, headers=AUTH_ADMIN)

    assert api.config.loan_weeks == 20


def test_router_set_config_multiple_keys():
    response = client.post(
        "/config",
        json={"loan_weeks": 11, "loan_maxitems": 20, "summer_mode": True},
        headers=AUTH_ADMIN,
    )
    assert response.status_code == 200
    assert api.config.loan_weeks == 11
    assert api.config.loan_maxitems == 20
    assert api.config.summer_mode is True


def test_router_set_config_pricing_merge_creates():
    # First pricing update: partial dict should merge with defaults
    response = client.post(
        "/config", json={"pricing": {"regular": 999}}, headers=AUTH_ADMIN
    )
    assert response.status_code == 200

    pricing = api.config.pricing.model_dump()
    assert pricing["regular"] == 999
    # other default keys preserved via merge
    assert pricing["regular_summer"] == 1
    assert pricing["card"] == 12
    assert pricing["yearly"] == 10


def test_router_set_config_pricing_merge_preserves_previous():
    # Two successive partial updates should accumulate
    client.post("/config", json={"pricing": {"regular": 999}}, headers=AUTH_ADMIN)
    client.post("/config", json={"pricing": {"regular_summer": 42}}, headers=AUTH_ADMIN)

    pricing: dict[str, int] = api.config.pricing.model_dump()  # ty:ignore[invalid-assignment]
    assert pricing["regular"] == 999
    assert pricing["regular_summer"] == 42
    # untouched default still there
    assert pricing["card"] == 12


def test_router_set_config_non_pricing_overwrites():
    client.post("/config", json={"loan_weeks": 5}, headers=AUTH_ADMIN)
    client.post("/config", json={"loan_weeks": 6}, headers=AUTH_ADMIN)
    assert api.config.loan_weeks == 6


def test_router_set_config_custom_key():
    # Keys not in defaults should be blocked
    response = client.post("/config", json={"my_custom": "hello"}, headers=AUTH_ADMIN)
    assert response.status_code == 400


def test_router_set_config_empty_body():
    response = client.post("/config", json={}, headers=AUTH_ADMIN)
    assert response.status_code == 200
    assert response.json() == {"success": True}
