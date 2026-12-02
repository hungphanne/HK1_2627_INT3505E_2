"""v1: giữ nguyên schema cũ (full_name). Đã deprecated -> gắn Sunset header."""
import os
from datetime import datetime, timezone
from email.utils import format_datetime

from flask import Blueprint

from .users_data import get_user

bp = Blueprint("v1", __name__, url_prefix="/users")

# Mở rộng 3: ngày tắt v1, đọc từ env để dễ đổi khi demo
V1_SUNSET = datetime.fromisoformat(
    os.environ.get("V1_SUNSET", "2027-06-30T23:59:59+00:00")
).astimezone(timezone.utc)


@bp.route("/<int:uid>")
def get(uid):
    u = get_user(uid)
    if not u:
        return {"error": "nf"}, 404
    return {
        "id": uid,
        "full_name": f"{u['first_name']} {u['last_name']}",
        "email": u["email"],
    }


@bp.after_request
def add_sunset_headers(resp):
    resp.headers["Deprecation"] = "true"
    resp.headers["Sunset"] = format_datetime(V1_SUNSET, usegmt=True)
    resp.headers["Link"] = '</api/v2/users>; rel="successor-version"'
    return resp
