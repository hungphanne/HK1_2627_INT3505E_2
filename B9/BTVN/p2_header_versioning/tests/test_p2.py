import pytest

from app import app


@pytest.fixture
def client():
    app.config["TESTING"] = True
    return app.test_client()


def test_default_is_latest_v2(client):
    r = client.get("/users/1")
    assert r.status_code == 200
    assert r.headers["X-API-Version-Served"] == "2"
    assert "first_name" in r.get_json()


def test_explicit_v1(client):
    r = client.get("/users/1", headers={"X-API-Version": "1"})
    assert r.headers["X-API-Version-Served"] == "1"
    assert r.get_json() == {"id": 1, "full_name": "Văn Nguyễn"}


def test_dated_version(client):
    r = client.get("/users/1", headers={"X-API-Version": "2024-06-20"})
    assert r.status_code == 200
    assert r.headers["X-API-Version-Served"] == "2024-06-20"
    assert r.get_json()["display_name"] == "Nguyễn Văn"


def test_unsupported_version_400_no_fallback(client):
    r = client.get("/users/1", headers={"X-API-Version": "99"})
    assert r.status_code == 400
    assert r.get_json()["error"] == "unsupported version"
    assert "X-API-Version-Served" not in r.headers


def test_not_found_keeps_version_header(client):
    r = client.get("/users/42", headers={"X-API-Version": "1"})
    assert r.status_code == 404
    assert r.headers["X-API-Version-Served"] == "1"


def test_vary_header_for_caches(client):
    assert client.get("/users/1").headers["Vary"] == "X-API-Version"
