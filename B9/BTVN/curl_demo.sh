#!/usr/bin/env bash
# Chạy server thật của từng practice rồi gọi curl. Dùng: bash curl_demo.sh
set -u
cd "$(dirname "$0")"
PY=${PY:-python3}

rm -f /tmp/b9_500*.log
declare -A PIDS
start() {  # start <dir> <port> [ENV=..]
  local dir=$1 port=$2; shift 2
  pushd "$dir" >/dev/null
  env "$@" $PY -m flask --app app run --port "$port" >>/tmp/b9_$port.log 2>&1 &
  PIDS[$port]=$!
  popd >/dev/null
  for _ in $(seq 50); do curl -s -o /dev/null "localhost:$port" && return; sleep 0.1; done
}
stop() { kill "${PIDS[$1]}" 2>/dev/null; wait "${PIDS[$1]}" 2>/dev/null; }
run() { echo; echo "\$ $*"; eval "$@"; echo; }

echo "################ P1 · URI Path Versioning ################"
start p1_uri_versioning 5001
run "curl -s localhost:5001/api/v1/users/1"
run "curl -s localhost:5001/api/v2/users/1"
run "curl -si localhost:5001/api/v1/users/1 | grep -iE '^(HTTP|Sunset|Deprecation|Link)'"
run "curl -s -X POST localhost:5001/api/v2/users -H 'Content-Type: application/json' -d '{\"first_name\":\"Hùng\",\"last_name\":\"Nguyễn\",\"email\":\"h@vnu.vn\"}'"
run "curl -s -X POST localhost:5001/api/v2/users -H 'Content-Type: application/json' -d '{\"first_name\":\"\"}'"
stop 5001

echo "################ P2 · Header Versioning ################"
start p2_header_versioning 5002
run "curl -si localhost:5002/users/1 | grep -iE '^(HTTP|X-API-Version-Served)|^\{'"
run "curl -si -H 'X-API-Version: 1' localhost:5002/users/1 | grep -iE '^(HTTP|X-API-Version-Served)|^\{'"
run "curl -si -H 'X-API-Version: 2024-06-20' localhost:5002/users/1 | grep -iE '^(HTTP|X-API-Version-Served)|^\{'"
run "curl -si -H 'X-API-Version: 99' localhost:5002/users/1 | grep -iE '^(HTTP|X-API-Version-Served)|^\{'"
stop 5002

echo "################ P3 · Sunset Middleware ################"
start p3_sunset_middleware 5003 V1_SUNSET=2026-12-31T23:59:59+00:00
echo "# Trước sunset (V1_SUNSET=2026-12-31):"
run "curl -si localhost:5003/api/v1/users/1 | grep -iE '^(HTTP|Sunset|Deprecation|Link)|^\{'"
stop 5003
start p3_sunset_middleware 5003 V1_SUNSET=2020-01-01T00:00:00+00:00
echo "# Sau sunset (V1_SUNSET=2020-01-01):"
run "curl -si localhost:5003/api/v1/users/1 | grep -iE '^(HTTP|Sunset|Link)|^\{'"
stop 5003
echo "# Server log:"; grep deprecated_call /tmp/b9_5003.log

echo "################ P4 · Blue-Green Routing ################"
start p4_blue_green_routing 5004 V2_PERCENT=5
H="-H 'Content-Type: application/json'"
echo "# 1) Cohort beta -> v2"
run "curl -si -X POST $H -H 'X-Cohort: beta' -d '{\"account_id\":\"any\"}' localhost:5004/orders | grep -iE '^(HTTP|X-Order-Handler)'"
echo "# 2) acct_42 trong allow-list -> v2"
run "curl -si -X POST $H -d '{\"account_id\":\"acct_42\"}' localhost:5004/orders | grep -iE '^(HTTP|X-Order-Handler)'"
echo "# 3) Bucket 5%: acct_72 (bucket 3) -> v2, acct_1 (bucket 53) -> v1"
run "curl -si -X POST $H -d '{\"account_id\":\"acct_72\"}' localhost:5004/orders | grep -iE '^(HTTP|X-Order-Handler)'"
run "curl -si -X POST $H -d '{\"account_id\":\"acct_1\"}' localhost:5004/orders | grep -iE '^(HTTP|X-Order-Handler)'"
stop 5004
start p4_blue_green_routing 5004 V2_PERCENT=100
echo "# 4) Flip V2_PERCENT=100 -> acct_1 cũng sang v2"
run "curl -si -X POST $H -d '{\"account_id\":\"acct_1\"}' localhost:5004/orders | grep -iE '^(HTTP|X-Order-Handler)'"
stop 5004
echo "# 5) Sau khi 100% ổn định: archive v1 sau 30 ngày (quy trình vận hành, không phải lệnh curl)"
echo "# Server log gateway:"; grep "route account" /tmp/b9_5004.log
