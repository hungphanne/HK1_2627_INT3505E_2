#!/usr/bin/env bash
# Xuất dashboard RED ra PNG qua grafana-image-renderer (service "renderer" trong compose).
set -e
curl -fsS -u admin:admin -o dashboard_red.png \
  "http://localhost:3000/render/d/flask-red/flask-api-red?orgId=1&from=now-15m&to=now&width=1600&height=1000&tz=Asia%2FHo_Chi_Minh"
echo "saved dashboard_red.png"
