"""Kiểm tra /metrics sinh đúng RED metrics (cần prometheus-flask-exporter)."""
import os

import pytest

pytest.importorskip("prometheus_flask_exporter")
os.environ["ERROR_RATE"] = "0"
os.environ["SLOW_RATE"] = "0"

from app import app  # noqa: E402


@pytest.fixture
def client():
    return app.test_client()


def test_metrics_endpoint_exposes_red(client):
    client.post("/api/orders", json={"item": "book"})
    client.get("/api/orders/1")
    client.get("/api/orders/1?fail=1")
    text = client.get("/metrics").get_data(as_text=True)
    assert "flask_http_request_total" in text
    assert "flask_http_request_duration_seconds_bucket" in text
    assert 'status="500"' in text
    assert '"/api/orders/<int:oid>"' in text   # group theo url_rule, không bùng label theo từng id
    assert '"/api/orders/1"' not in text


def test_healthz_not_tracked(client):
    client.get("/healthz")
    text = client.get("/metrics").get_data(as_text=True)
    assert '"/healthz"' not in text
