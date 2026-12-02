"""v2: BREAKING — tách full_name thành first_name + last_name."""
import re

from flask import Blueprint, request

from .users_data import create_user, get_user

bp = Blueprint("v2", __name__, url_prefix="/users")

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _to_v2(uid, u):
    return {
        "id": uid,
        "first_name": u["first_name"],
        "last_name": u["last_name"],
        "email": u["email"],
    }


@bp.route("/<int:uid>")
def get(uid):
    u = get_user(uid)
    if not u:
        return {"error": "nf"}, 404
    return _to_v2(uid, u)


# Mở rộng 1: POST /users cho v2
@bp.route("", methods=["POST"])
def create():
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return {"error": "body must be a JSON object"}, 400
    errors = {}
    for field in ("first_name", "last_name"):
        v = body.get(field)
        if not isinstance(v, str) or not 1 <= len(v.strip()) <= 50:
            errors[field] = "required string, 1-50 chars"
    email = body.get("email")
    if not isinstance(email, str) or not EMAIL_RE.match(email):
        errors["email"] = "invalid email"
    if errors:
        return {"error": "validation failed", "fields": errors}, 400
    uid = create_user(body["first_name"].strip(), body["last_name"].strip(), email)
    return _to_v2(uid, get_user(uid)), 201, {"Location": f"/api/v2/users/{uid}"}
