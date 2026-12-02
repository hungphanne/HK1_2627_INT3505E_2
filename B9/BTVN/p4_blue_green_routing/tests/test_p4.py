import pytest

import gateway
from app import app


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(gateway, "V2_PERCENT", 5)
    app.config["TESTING"] = True
    return app.test_client()


def _acct(pred):
    """Tìm account_id có bucket thỏa điều kiện (để test deterministic)."""
    return next(f"acct_{i}" for i in range(10_000)
                if f"acct_{i}" not in gateway.V2_FORCE_ACCOUNTS and pred(gateway.bucket(f"acct_{i}")))


def test_case1_cohort_beta_goes_v2(client):
    r = client.post("/orders", json={"account_id": "any"}, headers={"X-Cohort": "beta"})
    assert r.status_code == 201
    assert r.headers["X-Order-Handler"] == "v2"


def test_case1b_cohort_case_insensitive(client):
    r = client.post("/orders", json={"account_id": "any"}, headers={"X-Cohort": "INTERNAL"})
    assert r.headers["X-Order-Handler"] == "v2"


def test_case2_allow_listed_account_goes_v2(client):
    r = client.post("/orders", json={"account_id": "acct_42"})
    assert r.headers["X-Order-Handler"] == "v2"


def test_case3_bucket_decides(client):
    low, high = _acct(lambda b: b < 5), _acct(lambda b: b >= 5)
    assert client.post("/orders", json={"account_id": low}).headers["X-Order-Handler"] == "v2"
    r = client.post("/orders", json={"account_id": high})
    assert r.headers["X-Order-Handler"] == "v1"
    assert r.status_code == 200


def test_case3_bucket_is_sticky(client):
    acct = _acct(lambda b: b < 5)
    handlers = {client.post("/orders", json={"account_id": acct}).headers["X-Order-Handler"]
                for _ in range(20)}
    assert handlers == {"v2"}


def test_case4_flip_100_percent_all_v2(client, monkeypatch):
    monkeypatch.setattr(gateway, "V2_PERCENT", 100)
    for i in range(200):
        assert client.post("/orders", json={"account_id": f"u{i}"}).headers["X-Order-Handler"] == "v2"


def test_case5_percent_zero_all_v1_except_cohort(client, monkeypatch):
    """Rollback: đặt về 0% -> mọi người về v1, chỉ cohort/allow-list còn ở v2."""
    monkeypatch.setattr(gateway, "V2_PERCENT", 0)
    for i in range(200):
        assert client.post("/orders", json={"account_id": f"u{i}"}).headers["X-Order-Handler"] == "v1"
    assert client.post("/orders", json={"account_id": "acct_99"}).headers["X-Order-Handler"] == "v2"


def test_rollout_ratio_close_to_percent(client, monkeypatch):
    monkeypatch.setattr(gateway, "V2_PERCENT", 25)
    n = 4000
    v2 = sum(gateway.bucket(f"user_{i}") < 25 for i in range(n))
    assert 0.22 < v2 / n < 0.28


def test_response_shapes(client):
    items = [{"price": 50000, "qty": 2}]
    v1 = client.post("/orders", json={"account_id": _acct(lambda b: b >= 5), "items": items}).get_json()
    v2 = client.post("/orders", json={"account_id": "acct_42", "items": items}).get_json()
    assert v1["total"] == 100000
    assert v2["total"] == {"amount": 100000, "currency": "VND"} and v2["status"] == "pending"


def test_invalid_body_400(client):
    assert client.post("/orders", data="x", content_type="application/json").status_code == 400
