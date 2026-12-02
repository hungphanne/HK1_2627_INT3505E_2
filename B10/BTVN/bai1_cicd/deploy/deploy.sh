#!/usr/bin/env bash
# Đặt file này tại /opt/api/deploy.sh trên VM Ubuntu.
# Dùng: /opt/api/deploy.sh <IMAGE_REF>   (vd ghcr.io/user/repo/b10-api:<git-sha>)
# Blue/green đơn giản trên 1 VM: chạy container mới ở cổng phụ, kiểm tra /readyz,
# đạt thì đổi sang cổng chính; không đạt thì giữ bản cũ (rollback tự động).
set -euo pipefail
IMAGE="${1:?usage: deploy.sh <image-ref>}"
NAME=b10-api
PORT=8000          # cổng reverse proxy (nginx) trỏ vào
CANARY_PORT=8001

echo "[deploy] pull $IMAGE"
docker pull "$IMAGE"

docker rm -f "${NAME}-new" >/dev/null 2>&1 || true
docker run -d --name "${NAME}-new" -p "127.0.0.1:${CANARY_PORT}:8000" --restart unless-stopped "$IMAGE"

echo "[deploy] readiness check"
for i in $(seq 1 20); do
  if curl -fsS "http://127.0.0.1:${CANARY_PORT}/readyz" >/dev/null; then ok=1; break; fi
  sleep 2
done
if [[ "${ok:-0}" != 1 ]]; then
  echo "[deploy] new version NOT ready -> rollback (giữ bản đang chạy)"
  docker logs --tail 50 "${NAME}-new" || true
  docker rm -f "${NAME}-new"
  exit 1
fi

# lưu image hiện tại để rollback thủ công khi cần
docker inspect --format '{{.Config.Image}}' "$NAME" 2>/dev/null > /opt/api/previous_image || true

docker rm -f "$NAME" >/dev/null 2>&1 || true
docker run -d --name "$NAME" -p "127.0.0.1:${PORT}:8000" --restart unless-stopped "$IMAGE"
docker rm -f "${NAME}-new"

echo "[deploy] smoke test"
for i in $(seq 1 10); do curl -fsS "http://127.0.0.1:${PORT}/healthz" && exit 0; sleep 1; done
echo "[deploy] smoke test failed -> rollback về $(cat /opt/api/previous_image)"
docker rm -f "$NAME"
docker run -d --name "$NAME" -p "127.0.0.1:${PORT}:8000" --restart unless-stopped "$(cat /opt/api/previous_image)"
exit 1
