"""Kiểm tra cấu hình Prometheus / Grafana (không cần Docker)."""
import json
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent


def test_prometheus_scrapes_flask_api():
    cfg = yaml.safe_load((ROOT / "prometheus/prometheus.yml").read_text())
    job = next(j for j in cfg["scrape_configs"] if j["job_name"] == "flask-api")
    assert job["metrics_path"] == "/metrics"
    assert job["static_configs"][0]["targets"] == ["api:5000"]
    assert cfg["global"]["scrape_interval"] == "10s"
    assert "/etc/prometheus/alert_rules.yml" in cfg["rule_files"]


def test_exactly_one_alert_rule_with_min_samples():
    rules = yaml.safe_load((ROOT / "prometheus/alert_rules.yml").read_text())
    alerts = [r for g in rules["groups"] for r in g["rules"] if "alert" in r]
    assert len(alerts) == 1
    a = alerts[0]
    assert a["alert"] == "FlaskApiHighErrorRate"
    assert 'status=~"5.."' in a["expr"] and "> 0.05" in a["expr"]
    assert "increase(" in a["expr"] and ">= 50" in a["expr"]  # đủ mẫu trong 5 phút
    assert a["for"] == "2m" and a["labels"]["severity"]


def test_dashboard_has_4_red_panels():
    d = json.loads((ROOT / "grafana/dashboards/flask-red.json").read_text())
    assert d["uid"] == "flask-red"
    panels = d["panels"]
    assert len(panels) == 4
    exprs = " ".join(t["expr"] for p in panels for t in p["targets"])
    assert "rate(flask_http_request_total" in exprs                     # Rate
    assert 'status=~"5.."' in exprs                                     # Errors
    assert "histogram_quantile(0.95" in exprs                           # Duration p95
    assert all(p["datasource"]["uid"] == "prometheus" for p in panels)


def test_grafana_provisioning_matches():
    ds = yaml.safe_load((ROOT / "grafana/provisioning/datasources/prometheus.yml").read_text())
    assert ds["datasources"][0]["uid"] == "prometheus"
    assert ds["datasources"][0]["url"] == "http://prometheus:9090"
    prov = yaml.safe_load((ROOT / "grafana/provisioning/dashboards/provider.yml").read_text())
    assert prov["providers"][0]["options"]["path"] == "/var/lib/grafana/dashboards"


def test_compose_wires_services():
    c = yaml.safe_load((ROOT / "docker-compose.yml").read_text())
    assert {"api", "prometheus", "grafana", "renderer"} <= set(c["services"])
    assert "./prometheus:/etc/prometheus:ro" in c["services"]["prometheus"]["volumes"]
