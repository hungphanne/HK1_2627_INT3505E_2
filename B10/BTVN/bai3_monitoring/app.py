"""B10 · Bài 3 — Lộ RED metrics từ Flask bằng prometheus_flask_exporter.

Metrics tự sinh tại /metrics:
  flask_http_request_total{method,status}                     -> Rate, Errors
  flask_http_request_duration_seconds_bucket{method,status,url_rule,le} -> Duration
group_by="url_rule" để label là /api/orders/<int:oid> thay vì từng id (tránh bùng cardinality).
"""
import os
import random
import time

from flask import Flask, abort, request
from prometheus_flask_exporter import PrometheusMetrics

app = Flask(__name__)
metrics = PrometheusMetrics(app, group_by="url_rule")
metrics.info("app_info", "Flask API info", version=os.environ.get("APP_VERSION", "dev"))

ORDERS = {}
# Tham số mô phỏng sự cố để alert có cái mà bắn
ERROR_RATE = float(os.environ.get("ERROR_RATE", "0.02"))   # 2% request lỗi 5xx
SLOW_RATE = float(os.environ.get("SLOW_RATE", "0.05"))     # 5% request chậm


def _simulate():
    if random.random() < SLOW_RATE:
        time.sleep(random.uniform(0.3, 1.2))
    else:
        time.sleep(random.uniform(0.005, 0.05))
    if request.args.get("fail") == "1" or random.random() < ERROR_RATE:
        abort(500)


@app.post("/api/orders")
def create_order():
    _simulate()
    body = request.get_json(silent=True) or {}
    if not isinstance(body.get("item"), str):
        return {"error": "item required"}, 400
    oid = len(ORDERS) + 1
    ORDERS[oid] = {"id": oid, "item": body["item"]}
    return ORDERS[oid], 201


@app.get("/api/orders/<int:oid>")
def get_order(oid):
    _simulate()
    return (ORDERS[oid], 200) if oid in ORDERS else ({"error": "not found"}, 404)


@app.get("/healthz")
@metrics.do_not_track()
def healthz():
    return {"status": "ok"}


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
