#!/usr/bin/env bash
# Chạy pytest cho cả 3 bài. Test nào cần thư viện chưa cài sẽ được SKIP (pytest.importorskip).
cd "$(dirname "$0")"
rc=0
for d in bai1_cicd bai2_security bai3_monitoring; do
  echo "=== $d"
  (cd "$d" && python3 -m pytest -v -rs -p no:cacheprovider) || rc=1
done
exit $rc
