"""Integration test cả 4 lớp bảo vệ (cần flask-talisman + flask-limiter)."""
import pytest

pytest.importorskip("flask_talisman")
pytest.importorskip("flask_limiter")

from conftest import SECRET  # noqa: E402


@pytest.fixture
def app(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", SECRET)
    monkeypatch.setenv("FORCE_HTTPS", "0")
    from app_secure import create_app
    return create_app({"TESTING": True})


@pytest.fixture
def client(app):
    return app.test_client()


def login(client, user="alice", pw="alice-pass-123"):
    r = client.post("/auth/login", json={"username": user, "password": pw})
    assert r.status_code == 200, r.get_json()
    return {"Authorization": "Bearer " + r.get_json()["access_token"]}


# (1) secrets
def test_missing_jwt_secret_fails_fast(monkeypatch):
    monkeypatch.delenv("JWT_SECRET", raising=False)
    from app_secure import create_app
    with pytest.raises(KeyError):
        create_app()


def test_short_jwt_secret_rejected(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "short")
    from app_secure import create_app
    with pytest.raises(RuntimeError):
        create_app()


# (2) headers / HTTPS
def test_security_headers(client):
    r = client.get("/healthz", base_url="https://localhost")
    assert "max-age=31536000" in r.headers["Strict-Transport-Security"]
    assert "default-src 'none'" in r.headers["Content-Security-Policy"]
    assert r.headers["X-Content-Type-Options"] == "nosniff"
    assert r.headers["X-Frame-Options"] == "SAMEORIGIN"
    assert r.headers["Cache-Control"] == "no-store"


def test_force_https_redirects(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", SECRET)
    monkeypatch.setenv("FORCE_HTTPS", "1")
    from app_secure import create_app
    r = create_app().test_client().get("/healthz")
    assert r.status_code in (301, 302) and r.headers["Location"].startswith("https://")


# (3) rate limit
def test_post_items_429_after_10_per_minute(client):
    h = login(client)
    codes = [client.post("/items", json={"name": f"i{i}"}, headers=h).status_code for i in range(11)]
    assert codes[:10] == [201] * 10 and codes[10] == 429


def test_rate_limit_is_per_user(client):
    ha, hb = login(client), login(client, "bob", "bob-pass-123")
    for i in range(10):
        client.post("/items", json={"name": f"a{i}"}, headers=ha)
    assert client.post("/items", json={"name": "a"}, headers=ha).status_code == 429
    assert client.post("/items", json={"name": "b"}, headers=hb).status_code == 201


def test_login_limited_by_ip(client):
    codes = [client.post("/auth/login", json={"username": "alice", "password": "wrong"}).status_code
             for _ in range(6)]
    assert codes[:5] == [401] * 5 and codes[5] == 429


# (4) JWT + validation + object authz
def test_items_require_token(client):
    assert client.post("/items", json={"name": "book"}).status_code == 401
    assert client.get("/items").status_code == 401
    assert client.post("/items", json={"name": "book"},
                       headers={"Authorization": "Bearer nope"}).status_code == 401


def test_crud_happy_path(client):
    h = login(client)
    r = client.post("/items", json={"name": "book", "price": 50000}, headers=h)
    assert r.status_code == 201
    iid = r.get_json()["id"]
    assert client.get(f"/items/{iid}", headers=h).get_json()["name"] == "book"
    assert client.patch(f"/items/{iid}", json={"price": 60000}, headers=h).get_json()["price"] == 60000
    assert len(client.get("/items", headers=h).get_json()["items"]) == 1
    assert client.delete(f"/items/{iid}", headers=h).status_code == 204
    assert client.get(f"/items/{iid}", headers=h).status_code == 404


def test_invalid_body_400(client):
    h = login(client)
    r = client.post("/items", json={"name": ""}, headers=h)
    assert r.status_code == 400 and "name" in r.get_json()["fields"]
    assert client.post("/items", json={"name": "x", "owner_id": 2}, headers=h).status_code == 400


def test_payload_too_large_413(client):
    h = login(client)
    r = client.post("/items", data="{" + " " * 20000 + "}", content_type="application/json", headers=h)
    assert r.status_code == 413


def test_other_users_item_is_404(client):
    ha, hb = login(client), login(client, "bob", "bob-pass-123")
    iid = client.post("/items", json={"name": "alice-only"}, headers=ha).get_json()["id"]
    assert client.get(f"/items/{iid}", headers=hb).status_code == 404
    assert client.patch(f"/items/{iid}", json={"name": "hacked"}, headers=hb).status_code == 404
    assert client.delete(f"/items/{iid}", headers=hb).status_code == 404
    assert client.get(f"/items/{iid}", headers=ha).get_json()["name"] == "alice-only"


def test_wrong_password_401(client):
    assert client.post("/auth/login", json={"username": "alice", "password": "x"}).status_code == 401
