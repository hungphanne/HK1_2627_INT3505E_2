"""Logic bảo mật thuần (không phụ thuộc Talisman/Limiter) — dễ unit test.

- issue_token / decode_token: JWT HS256, BẮT BUỘC có sub + exp, chỉ chấp nhận HS256
- jwt_required: decorator trả 401 khi thiếu / sai / hết hạn token
- client_key: key cho rate-limit — user đã verify thì theo user, không thì theo IP
- validate_item: kiểm tra JSON body của item (type, range, field lạ)
"""
from datetime import datetime, timedelta, timezone
from functools import wraps

import jwt
from flask import current_app, g, jsonify, request

ALGORITHMS = ["HS256"]
ALLOWED_ITEM_FIELDS = {"name", "price"}


def _secret():
    return current_app.config["JWT_SECRET"]


def issue_token(user_id, ttl=timedelta(minutes=15)):
    now = datetime.now(timezone.utc)
    return jwt.encode({"sub": str(user_id), "iat": now, "exp": now + ttl}, _secret(), algorithm="HS256")


def decode_token(token):
    return jwt.decode(token, _secret(), algorithms=ALGORITHMS, options={"require": ["sub", "exp"]})


def _bearer():
    a = request.headers.get("Authorization", "")
    return a[7:] if a.startswith("Bearer ") else None


def client_key():
    tok = _bearer()
    if tok:
        try:
            return "u:" + decode_token(tok)["sub"]
        except (jwt.PyJWTError, KeyError):
            pass
    return "ip:" + (request.remote_addr or "unknown")


def jwt_required(f):
    @wraps(f)
    def w(*a, **k):
        tok = _bearer()
        if not tok:
            return jsonify(err="missing token"), 401
        try:
            g.user = decode_token(tok)
        except jwt.ExpiredSignatureError:
            return jsonify(err="token expired"), 401
        except jwt.PyJWTError:
            return jsonify(err="invalid token"), 401
        return f(*a, **k)
    return w


def validate_item(body, partial=False):
    """Trả (data, None) nếu hợp lệ, (None, errors) nếu sai."""
    if not isinstance(body, dict):
        return None, {"body": "must be a JSON object"}
    errors = {}
    unknown = set(body) - ALLOWED_ITEM_FIELDS
    if unknown:  # chặn mass-assignment (vd gửi kèm owner_id)
        errors["unknown_fields"] = sorted(unknown)
    data = {}
    if "name" in body or not partial:
        name = body.get("name")
        if not isinstance(name, str) or not 1 <= len(name.strip()) <= 64:
            errors["name"] = "string 1-64 chars"
        else:
            data["name"] = name.strip()
    if "price" in body:
        p = body["price"]
        if isinstance(p, bool) or not isinstance(p, (int, float)) or not 0 <= p <= 1_000_000_000:
            errors["price"] = "number 0..1e9"
        else:
            data["price"] = p
    if partial and not data and not errors:
        errors["body"] = "nothing to update"
    return (None, errors) if errors else (data, None)
