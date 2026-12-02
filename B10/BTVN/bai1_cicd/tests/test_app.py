import pytest

import app as app_module


@pytest.fixture
def client():
    app_module.ORDERS.clear()
    app_module.app.config["TESTING"] = True
    return app_module.app.test_client()


def test_healthz_200(client):
    r = client.get("/healthz")
    assert r.status_code == 200
    assert r.get_json()["status"] == "ok"


def test_livez_and_readyz(client):
    assert client.get("/livez").status_code == 200
    assert client.get("/readyz").get_json() == {"status": "ready"}


def test_create_and_get_order(client):
    r = client.post("/api/orders", json={"item": "book", "qty": 2})
    assert r.status_code == 201
    oid = r.get_json()["id"]
    assert client.get(f"/api/orders/{oid}").get_json() == {"id": oid, "item": "book", "qty": 2}


@pytest.mark.parametrize("body", [{}, {"item": ""}, {"item": "x", "qty": 0},
                                  {"item": "x", "qty": "2"}, {"item": "x", "qty": True}])
def test_create_order_validation(client, body):
    assert client.post("/api/orders", json=body).status_code == 400


def test_get_missing_order_404(client):
    assert client.get("/api/orders/999").status_code == 404
