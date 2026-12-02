"""Practice 3 — Sunset middleware.

Đặt V1_SUNSET qua biến môi trường để demo cả 2 trạng thái:
    V1_SUNSET=2026-12-31T23:59:59+00:00 python app.py   # trước sunset -> 200
    V1_SUNSET=2020-01-01T00:00:00+00:00 python app.py   # sau sunset  -> 410
"""
import logging
import os
from datetime import datetime

from flask import Flask

from sunset import deprecate_at

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")

V1_SUNSET = datetime.fromisoformat(os.environ.get("V1_SUNSET", "2026-12-31T23:59:59+00:00"))


def create_app(sunset_date=V1_SUNSET):
    app = Flask(__name__)
    app.json.ensure_ascii = False

    @app.route("/api/v1/users/<int:uid>")
    @deprecate_at(sunset_date, replacement="/api/v2/users")
    def get_v1(uid):
        return {"id": uid, "full_name": "Nguyễn Văn A"}

    @app.route("/api/v2/users/<int:uid>")
    def get_v2(uid):
        return {"id": uid, "first_name": "Văn A", "last_name": "Nguyễn"}

    return app


app = create_app()

if __name__ == "__main__":
    app.run(port=5000)
