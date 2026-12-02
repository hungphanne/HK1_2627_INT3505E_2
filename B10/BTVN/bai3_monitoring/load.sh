#!/usr/bin/env bash
# Sinh traffic để dashboard có dữ liệu. Dùng: bash load.sh [số_giây] [fail_percent]
#   bash load.sh 300 0    -> traffic bình thường (~2% lỗi do app tự mô phỏng)
#   bash load.sh 420 20   -> thêm 20% request ?fail=1 -> alert FlaskApiHighErrorRate sẽ FIRING sau ~2-3 phút
DUR=${1:-300}; FAIL=${2:-0}; B=${BASE_URL:-http://localhost:5000}
end=$((SECONDS + DUR)); n=0
while [ $SECONDS -lt $end ]; do
  for _ in 1 2 3 4 5; do
    q=""; [ $((RANDOM % 100)) -lt "$FAIL" ] && q="?fail=1"
    curl -s -o /dev/null -X POST "$B/api/orders$q" -H 'Content-Type: application/json' -d '{"item":"book"}' &
    curl -s -o /dev/null "$B/api/orders/$((RANDOM % 20 + 1))" &
    n=$((n + 2))
  done
  wait; sleep 0.2
done
echo "sent $n requests"
