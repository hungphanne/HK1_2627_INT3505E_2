#!/usr/bin/env bash
# Chứng minh 4 lớp bảo vệ bằng curl. Dùng: bash curl_demo.sh | tee curl_output.txt
# Yêu cầu: pip install -r requirements.txt
set -u
cd "$(dirname "$0")"
export JWT_SECRET=$(python3 -c 'import secrets;print(secrets.token_hex(32))')
export FORCE_HTTPS=0 DATABASE_PATH=:memory:
B=http://127.0.0.1:5055
python3 -c "from app_secure import create_app; create_app().run(port=5055)" >/tmp/b10_bai2.log 2>&1 &
PID=$!; trap 'kill $PID 2>/dev/null' EXIT
for _ in $(seq 50); do curl -s -o /dev/null $B/healthz && break; sleep 0.1; done
J='Content-Type: application/json'
hdr() { grep -iE "^(HTTP|$1)" ; }

echo "===== (1) SECRETS: thiếu JWT_SECRET -> app không khởi động ====="
env -u JWT_SECRET python3 -c "from app_secure import create_app; create_app()" 2>&1 | tail -1

echo; echo "===== (2) SECURITY HEADERS (Talisman) ====="
curl -si $B/healthz -H 'X-Forwarded-Proto: https' | hdr "Strict-Transport-Security|Content-Security-Policy|X-Content-Type-Options|X-Frame-Options|Referrer-Policy|Cache-Control"
echo "-- FORCE_HTTPS=1: http bị redirect sang https"
FORCE_HTTPS=1 python3 -c "
from app_secure import create_app
r = create_app().test_client().get('/healthz'); print(r.status_code, r.headers['Location'])"

echo; echo "===== (4a) JWT: không token / token rác -> 401 ====="
curl -si -X POST $B/items -H "$J" -d '{"name":"book"}' | grep -E '^HTTP|err'
curl -si -X POST $B/items -H "$J" -H 'Authorization: Bearer abc.def.ghi' -d '{"name":"book"}' | grep -E '^HTTP|err'

echo; echo "===== Login lấy token ====="
TOKEN=$(curl -s -X POST $B/auth/login -H "$J" -d '{"username":"alice","password":"alice-pass-123"}' | python3 -c 'import sys,json;print(json.load(sys.stdin)["access_token"])')
TOKEN_BOB=$(curl -s -X POST $B/auth/login -H "$J" -d '{"username":"bob","password":"bob-pass-123"}' | python3 -c 'import sys,json;print(json.load(sys.stdin)["access_token"])')
echo "token alice: ${TOKEN:0:25}..."
A="Authorization: Bearer $TOKEN"

echo; echo "===== (4b) Token hợp lệ + JSON hợp lệ -> 201 ====="
curl -si -X POST $B/items -H "$J" -H "$A" -d '{"name":"book","price":50000}' | grep -E '^HTTP|^\{|^Location'

echo; echo "===== (4c) Validate input -> 400 ====="
curl -si -X POST $B/items -H "$J" -H "$A" -d '{"name":""}' | grep -E '^HTTP|^\{'
curl -si -X POST $B/items -H "$J" -H "$A" -d '{"name":"x","owner_id":2}' | grep -E '^HTTP|^\{'

echo; echo "===== (4d) Object authz: bob đọc item của alice -> 404 ====="
curl -si $B/items/1 -H "Authorization: Bearer $TOKEN_BOB" | grep -E '^HTTP|^\{'

echo; echo "===== (3) RATE LIMIT: POST /items 10/phút theo user -> 429 ====="
echo "-- bob gửi 11 request liên tiếp (bob chưa POST lần nào):"
for i in $(seq 1 11); do
  printf "request %2d: " $i
  curl -s -o /dev/null -w '%{http_code}\n' -X POST $B/items -H "$J" -H "Authorization: Bearer $TOKEN_BOB" -d "{\"name\":\"item$i\"}"
done
echo "-- alice vẫn tạo được (limit tính riêng từng user, alice mới dùng 3/10):"
curl -s -o /dev/null -w '%{http_code}\n' -X POST $B/items -H "$J" -H "$A" -d '{"name":"alice item"}'

echo; echo "===== (3b) RATE LIMIT login 5/phút theo IP (đã login 2 lần ở trên -> lần sai thứ 4 bị 429) ====="
for i in $(seq 1 6); do
  printf "login sai %d: " $i
  curl -s -o /dev/null -w '%{http_code}\n' -X POST $B/auth/login -H "$J" -d '{"username":"alice","password":"wrong"}'
done
