"""Practice 4 — Blue-Green routing: 1 URL, chọn v1 hoặc v2 theo cohort."""
import logging

from flask import Flask, jsonify, request

from gateway import dispatch

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")
app = Flask(__name__)


@app.route("/orders", methods=["POST"])
def create_order():
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return {"error": "body must be a JSON object"}, 400
    which, result = dispatch(body)
    resp = jsonify(result)
    resp.headers["X-Order-Handler"] = which
    return resp, (201 if which == "v2" else 200)


if __name__ == "__main__":
    app.run(port=5000)
