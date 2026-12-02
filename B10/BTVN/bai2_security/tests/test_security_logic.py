"""Unit test lớp JWT + validate + SQL (không cần Talisman/Limiter)."""
from datetime import datetime, timedelta, timezone

import jwt
import pytest
from flask import Flask, g

from conftest import SECRET
from security import client_key, issue_token, jwt_required, validate_item
from store import Store


@pytest.fixture
def app():
    app = Flask(__name__)
    app.config["JWT_SECRET"] = SECRET

    @app.get("/me")
    @jwt_required
    def me():
        return {"sub": g.user["sub"]}

    @app.get("/key")
    def key():
        return {"key": client_key()}

    return app


@pytest.fixture
def client(app):
    return app.test_client()


def token(app, **kw):
    with app.app_context():
        return issue_token(kw.pop("uid", 1), **kw)


def auth(t):
    return {"Authorization": f"Bearer {t}"}


# ---- JWT ----
def test_valid_token_200(app, client):
    r = client.get("/me", headers=auth(token(app, uid=7)))
    assert r.status_code == 200 and r.get_json() == {"sub": "7"}


def test_missing_token_401(client):
    r = client.get("/me")
    assert r.status_code == 401 and r.get_json()["err"] == "missing token"


def test_non_bearer_scheme_401(client):
    assert client.get("/me", headers={"Authorization": "Basic YTpi"}).status_code == 401


def test_expired_token_401(app, client):
    r = client.get("/me", headers=auth(token(app, ttl=timedelta(seconds=-1))))
    assert r.status_code == 401 and r.get_json()["err"] == "token expired"


def test_wrong_signature_401(client):
    bad = jwt.encode({"sub": "1", "exp": datetime.now(timezone.utc) + timedelta(minutes=5)},
                     "another-secret-" + "y" * 40, algorithm="HS256")
    assert client.get("/me", headers=auth(bad)).get_json()["err"] == "invalid token"


def test_alg_none_rejected(client):
    none_tok = jwt.encode({"sub": "1", "exp": datetime.now(timezone.utc) + timedelta(minutes=5)},
                          None, algorithm="none")
    assert client.get("/me", headers=auth(none_tok)).status_code == 401


@pytest.mark.parametrize("claims", [{"sub": "1"}, {"exp": 9999999999}])
def test_missing_required_claim_401(client, claims):
    tok = jwt.encode(claims, SECRET, algorithm="HS256")
    assert client.get("/me", headers=auth(tok)).status_code == 401


def test_garbage_token_401(client):
    assert client.get("/me", headers=auth("abc.def.ghi")).status_code == 401


# ---- rate-limit key ----
def test_client_key_user_when_token_valid(app, client):
    assert client.get("/key", headers=auth(token(app, uid=5))).get_json()["key"] == "u:5"


def test_client_key_ip_when_token_invalid(client):
    assert client.get("/key", headers=auth("bad")).get_json()["key"].startswith("ip:")
    assert client.get("/key").get_json()["key"].startswith("ip:")


# ---- validate input ----
@pytest.mark.parametrize("body,field", [
    (None, "body"), ([], "body"), ({}, "name"), ({"name": ""}, "name"), ({"name": "   "}, "name"),
    ({"name": "x" * 65}, "name"), ({"name": 123}, "name"), ({"name": "a", "price": -1}, "price"),
    ({"name": "a", "price": "10"}, "price"), ({"name": "a", "price": True}, "price"),
    ({"name": "a", "owner_id": 2}, "unknown_fields"),
])
def test_validate_item_rejects(body, field):
    data, errors = validate_item(body)
    assert data is None and field in errors


def test_validate_item_accepts_and_strips():
    assert validate_item({"name": "  book  ", "price": 12.5}) == ({"name": "book", "price": 12.5}, None)
    assert validate_item({"name": "x" * 64})[1] is None


def test_validate_partial():
    assert validate_item({"price": 5}, partial=True) == ({"price": 5}, None)
    assert "body" in validate_item({}, partial=True)[1]


# ---- SQL parameterized ----
def test_sql_injection_is_inert():
    s = Store()
    s.add_user("alice", "pw")
    assert s.check_login("alice' OR '1'='1", "pw") is None
    assert s.check_login("alice", "' OR '1'='1") is None
    item = s.create_item(1, "x'); DROP TABLE items; --")
    assert s.get_item(item["id"])["name"] == "x'); DROP TABLE items; --"
    assert len(s.list_items(1)) == 1


def test_password_is_hashed():
    s = Store()
    s.add_user("bob", "secret-pw")
    stored = s.db.execute("SELECT pw_hash FROM users").fetchone()[0]
    assert "secret-pw" not in stored and s.check_login("bob", "secret-pw") is not None
