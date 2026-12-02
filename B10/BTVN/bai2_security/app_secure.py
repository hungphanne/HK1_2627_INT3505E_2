"""B10 · Bài 2 — API auth + CRUD với 4 lớp bảo vệ.

  (1) Secrets từ environment       JWT_SECRET bắt buộc, thiếu là không khởi động
  (2) HTTPS / security headers      Flask-Talisman: force HTTPS, HSTS, CSP, nosniff...
  (3) Rate-limit                    Flask-Limiter: login 5/phút theo IP, POST /items 10/phút theo user
  (4) JWT + validate input          401 khi token sai, 400 khi body sai, 404 khi không phải chủ item

Chạy:  JWT_SECRET=$(python -c 'import secrets;print(secrets.token_hex(32))') FORCE_HTTPS=0 python app_secure.py
"""
import os

from flask import Flask, g, jsonify, request
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_talisman import Talisman

from security import client_key, issue_token, jwt_required, validate_item
from store import Store


def create_app(config=None):
    app = Flask(__name__)
    app.json.ensure_ascii = False

    # ---------- (1) Secrets từ environment ----------
    app.config.update(
        JWT_SECRET=os.environ["JWT_SECRET"],                    # KeyError nếu thiếu -> fail fast
        DATABASE_PATH=os.environ.get("DATABASE_PATH", ":memory:"),
        RATELIMIT_STORAGE_URI=os.environ.get("RATELIMIT_STORAGE_URI", "memory://"),
        FORCE_HTTPS=os.environ.get("FORCE_HTTPS", "1") == "1",
        MAX_CONTENT_LENGTH=16 * 1024,                           # body > 16KB -> 413
        DEBUG=False,
    )
    app.config.update(config or {})
    if len(app.config["JWT_SECRET"]) < 32:
        raise RuntimeError("JWT_SECRET must be at least 32 characters")

    store = Store(app.config["DATABASE_PATH"])
    store.add_user("alice", os.environ.get("DEMO_ALICE_PASSWORD", "alice-pass-123"))
    store.add_user("bob", os.environ.get("DEMO_BOB_PASSWORD", "bob-pass-123"))
    app.store = store

    # ---------- (2) HTTPS / security headers ----------
    Talisman(
        app,
        force_https=app.config["FORCE_HTTPS"],
        strict_transport_security=True,
        strict_transport_security_max_age=31536000,
        content_security_policy={"default-src": "'none'", "frame-ancestors": "'none'"},
        referrer_policy="no-referrer",
        session_cookie_secure=True,
    )

    # ---------- (3) Rate-limit ----------
    limiter = Limiter(client_key, app=app, storage_uri=app.config["RATELIMIT_STORAGE_URI"],
                      default_limits=["200/minute"], headers_enabled=True)
    app.limiter = limiter

    @app.errorhandler(429)
    def too_many(e):
        return jsonify(err="rate limit exceeded", detail=str(e.description)), 429

    @app.errorhandler(413)
    def too_large(e):
        return jsonify(err="payload too large"), 413

    @app.after_request
    def no_store(resp):
        resp.headers.setdefault("Cache-Control", "no-store")  # không cache dữ liệu cá nhân
        return resp

    # ---------- Routes ----------
    @app.get("/healthz")
    @limiter.exempt
    def healthz():
        return {"status": "ok"}

    @app.post("/auth/login")
    @limiter.limit("5/minute", key_func=get_remote_address)   # chống brute-force theo IP
    def login():
        body = request.get_json(silent=True) or {}
        u, p = body.get("username"), body.get("password")
        if not isinstance(u, str) or not isinstance(p, str):
            return {"err": "username and password required"}, 400
        uid = store.check_login(u, p)
        if uid is None:
            return {"err": "invalid credentials"}, 401
        return {"access_token": issue_token(uid), "token_type": "Bearer", "expires_in": 900}

    def _own_item(item_id):
        """Object-level authorization: item của người khác -> 404 (không lộ là có tồn tại)."""
        item = store.get_item(item_id)
        if not item or str(item["owner_id"]) != g.user["sub"]:
            return None
        return item

    @app.get("/items")
    @jwt_required
    def list_items():
        return {"items": store.list_items(int(g.user["sub"]))}

    @app.post("/items")
    @limiter.limit("10/minute")          # thứ tự: @limiter.limit -> @jwt_required -> handler
    @jwt_required
    def create_item():
        data, errors = validate_item(request.get_json(silent=True))
        if errors:
            return {"err": "invalid input", "fields": errors}, 400
        item = store.create_item(int(g.user["sub"]), data["name"], data.get("price"))
        return item, 201, {"Location": f"/items/{item['id']}"}

    @app.get("/items/<int:item_id>")
    @jwt_required
    def get_item(item_id):
        item = _own_item(item_id)
        return (item, 200) if item else ({"err": "not found"}, 404)

    @app.patch("/items/<int:item_id>")
    @jwt_required
    def update_item(item_id):
        if not _own_item(item_id):
            return {"err": "not found"}, 404
        data, errors = validate_item(request.get_json(silent=True), partial=True)
        if errors:
            return {"err": "invalid input", "fields": errors}, 400
        return store.update_item(item_id, data)

    @app.delete("/items/<int:item_id>")
    @jwt_required
    def delete_item(item_id):
        if not _own_item(item_id):
            return {"err": "not found"}, 404
        store.delete_item(item_id)
        return "", 204

    return app


if __name__ == "__main__":
    create_app().run(host="127.0.0.1", port=5000)
