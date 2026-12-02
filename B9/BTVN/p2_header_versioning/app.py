"""Practice 2 — Header versioning với decorator @api_version.

Cùng URL GET /users/<id>; client chọn version qua header X-API-Version.
"""
from functools import wraps

from flask import Flask, jsonify, request

LATEST = "2"
SUPPORTED = {"1", "2", "2024-06-20"}
USERS = {1: {"f": "Văn", "l": "Nguyễn", "e": "a@vnu.vn"}}

app = Flask(__name__)
app.json.ensure_ascii = False


def api_version(supported=SUPPORTED, default=LATEST):
    def decorate(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            # ① parse header, thiếu thì dùng default (newest stable)
            v = request.headers.get("X-API-Version", default).strip()
            # ④ version lạ -> 400, KHÔNG fallback
            if v not in supported:
                resp = jsonify(error="unsupported version", requested=v,
                               supported=sorted(supported))
                resp.status_code = 400
                return resp
            result = fn(v, *args, **kwargs)
            body, status = result if isinstance(result, tuple) else (result, 200)
            response = jsonify(body)
            response.status_code = status
            # ② trả version thực sự được phục vụ để debug
            response.headers["X-API-Version-Served"] = v
            response.headers["Vary"] = "X-API-Version"
            return response
        return wrapper
    return decorate


@app.route("/users/<int:uid>")
@api_version()
def get_user(version, uid):
    u = USERS.get(uid)
    if not u:
        return {"error": "not found"}, 404
    if version == "1":
        return {"id": uid, "full_name": u["f"] + " " + u["l"]}
    if version == "2024-06-20":
        # dated version: như v2 nhưng thêm display_name
        return {"id": uid, "first_name": u["f"], "last_name": u["l"],
                "email": u["e"], "display_name": f"{u['l']} {u['f']}"}
    return {"id": uid, "first_name": u["f"], "last_name": u["l"], "email": u["e"]}


if __name__ == "__main__":
    app.run(port=5000)
