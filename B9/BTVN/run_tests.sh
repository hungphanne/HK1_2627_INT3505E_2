#!/usr/bin/env bash
# Chạy pytest cho từng practice (mỗi practice có app.py riêng nên chạy tách thư mục).
cd "$(dirname "$0")"
rc=0
for d in p1_uri_versioning p2_header_versioning p3_sunset_middleware p4_blue_green_routing; do
  echo "=== $d"
  (cd "$d" && python3 -m pytest -v -p no:cacheprovider) || rc=1
done
exit $rc
