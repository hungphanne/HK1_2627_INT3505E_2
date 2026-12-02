import logging
from datetime import datetime, timedelta, timezone

from app import create_app

FUTURE = datetime(2099, 1, 1, tzinfo=timezone.utc)
PAST = datetime(2020, 1, 1, tzinfo=timezone.utc)


def test_before_sunset_200_with_headers():
    r = create_app(FUTURE).test_client().get("/api/v1/users/1")
    assert r.status_code == 200
    assert r.get_json()["full_name"] == "Nguyễn Văn A"
    assert r.headers["Sunset"] == "Thu, 01 Jan 2099 00:00:00 GMT"
    assert r.headers["Deprecation"] == "true"
    assert r.headers["Link"] == '</api/v2/users>; rel="successor-version"'


def test_after_sunset_410_gone():
    r = create_app(PAST).test_client().get("/api/v1/users/1")
    assert r.status_code == 410
    body = r.get_json()
    assert body["error"] == "gone"
    assert body["use_instead"] == "/api/v2/users"
    assert body["sunset"] == "Wed, 01 Jan 2020 00:00:00 GMT"


def test_exact_boundary_is_gone():
    from flask import Flask
    from sunset import deprecate_at
    t = datetime(2026, 12, 31, 23, 59, 59, tzinfo=timezone.utc)
    app = Flask(__name__)

    @app.route("/x")
    @deprecate_at(t, now=lambda: t)
    def x():
        return {"ok": True}

    assert app.test_client().get("/x").status_code == 410

    app2 = Flask(__name__)

    @app2.route("/x")
    @deprecate_at(t, now=lambda: t - timedelta(seconds=1))
    def y():
        return {"ok": True}

    assert app2.test_client().get("/x").status_code == 200


def test_every_call_logs_warning(caplog):
    client = create_app(FUTURE).test_client()
    with caplog.at_level(logging.WARNING, logger="sunset"):
        client.get("/api/v1/users/1")
        client.get("/api/v1/users/2")
    calls = [r for r in caplog.records if "deprecated_call" in r.getMessage()]
    assert len(calls) == 2
    assert "/api/v1/users/2" in calls[1].getMessage()


def test_v2_not_deprecated():
    r = create_app(PAST).test_client().get("/api/v2/users/1")
    assert r.status_code == 200
    assert "Sunset" not in r.headers
