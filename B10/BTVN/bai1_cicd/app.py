"""Flask API tối giản cho bài CI/CD (B10 · Bài 1 / Thực hành 4.1)."""
import os

from flask import Flask, jsonify, request

app = Flask(__name__)
app.json.ensure_ascii = False

ORDERS = {}
VERSION = os.environ.get("APP_VERSION", "dev")  # CI truyền git SHA vào lúc build


@app.get("/healthz")
def healthz():
    return {"status": "ok", "version": VERSION}


@app.get("/livez")
def livez():
    # Liveness: chỉ kiểm tra process còn sống, KHÔNG kiểm tra DB
    return {"status": "alive"}


@app.get("/readyz")
def readyz():
    # Readiness: kiểm tra phụ thuộc thiết yếu (ở đây chỉ có storage in-memory)
    ready = isinstance(ORDERS, dict)
    return ({"status": "ready"}, 200) if ready else ({"status": "not ready"}, 503)


@app.post("/api/orders")
def create_order():
    body = request.get_json(silent=True)
    if not isinstance(body, dict) or not isinstance(body.get("item"), str) or not body["item"].strip():
        return {"error": "item is required"}, 400
    qty = body.get("qty", 1)
    if not isinstance(qty, int) or isinstance(qty, bool) or not 1 <= qty <= 100:
        return {"error": "qty must be an integer 1-100"}, 400
    oid = len(ORDERS) + 1
    ORDERS[oid] = {"id": oid, "item": body["item"].strip(), "qty": qty}
    return ORDERS[oid], 201


@app.get("/api/orders/<int:oid>")
def get_order(oid):
    o = ORDERS.get(oid)
    return (o, 200) if o else ({"error": "not found"}, 404)


if __name__ == "__main__":
    app.run(port=8000)
