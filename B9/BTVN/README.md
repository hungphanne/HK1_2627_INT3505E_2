# Buổi 9 — API Versioning · Bài tập thực hành

**Sinh viên:** Nguyễn Phan Hùng — 21021503 · Môn INT3505E (Kiến trúc hướng dịch vụ)

Bốn bài thực hành Flask trong slide B9, mỗi bài nằm trong một thư mục riêng và có bộ test pytest đi kèm.

| Thư mục | Practice | Nội dung |
|---|---|---|
| `p1_uri_versioning/` | 1 · URI Path Versioning | 2 Blueprint `/api/v1` và `/api/v2` cho `GET /users/{id}`. v1 trả `full_name`, v2 tách thành `first_name` và `last_name` |
| `p2_header_versioning/` | 2 · Header Versioning | Decorator `@api_version` đọc header `X-API-Version`, response gắn `X-API-Version-Served` |
| `p3_sunset_middleware/` | 3 · Sunset Middleware | Decorator `@deprecate_at(date)` theo RFC 8594. Trước ngày sunset trả header Sunset, Deprecation và Link; sau ngày sunset trả **410 Gone** |
| `p4_blue_green_routing/` | 4 · Blue-Green Routing | `POST /orders` chọn v1 hay v2 theo thứ tự: cohort header, allow-list account, hash bucket theo % |

> Slide ghi "Thực hành Flask 5 bài" nhưng file chỉ có 4 bài (Practice 1/5 → 4/5), nên ở đây làm 4 bài đó.

## Cách chạy

```bash
pip install -r requirements.txt
bash run_tests.sh     # chạy pytest cho cả 4 bài
bash curl_demo.sh     # bật server thật từng bài rồi gọi curl (cần cổng 5001-5004 trống)

# hoặc chạy riêng từng bài
cd p1_uri_versioning && python app.py     # http://localhost:5000
```

## Chi tiết từng bài

### Practice 1 — URI Path Versioning
- `blueprints/users_data.py` là nguồn dữ liệu duy nhất; v1 và v2 chỉ khác nhau ở cách trình bày response.
- **Phần mở rộng** (đủ 3 mục trong slide):
  1. `POST /api/v2/users` có kiểm tra dữ liệu: tên dài 1–50 ký tự, email đúng định dạng. Thành công trả `201` kèm `Location`.
  2. `openapi.yaml` mô tả cả v1 (đánh dấu `deprecated: true`) và v2.
  3. Mọi response của v1 đều gắn `Deprecation: true`, `Sunset` và `Link: rel="successor-version"`. Ngày sunset đặt qua biến môi trường `V1_SUNSET`.

### Practice 2 — Header Versioning
- Hỗ trợ 3 version `1`, `2` và `2024-06-20` (dated version, thêm trường `display_name`). Không gửi header thì dùng `2`.
- Đủ 4 điểm cần nhớ trong slide: ① thiếu header thì dùng default · ② trả `X-API-Version-Served` · ③ mỗi version một kiểu response · ④ version lạ trả **400**, không tự chuyển sang version khác.
- Thêm `Vary: X-API-Version` để cache/CDN không trả nhầm version.

### Practice 3 — Sunset Middleware
- Có tham số `now` để test được đúng thời điểm biên (`now == sunset` thì trả 410).
- Mỗi lần gọi endpoint cũ đều ghi log `WARNING deprecated_call <path> <ip>`, dùng để đo xem còn client nào dùng v1.

### Practice 4 — Blue-Green Routing
- `bucket(account_id) = md5(account_id) % 100`. Cùng một account luôn rơi vào cùng bucket, nên khách không bị nhảy qua lại giữa v1 và v2.
- `V2_PERCENT` đặt qua biến môi trường. Lộ trình rollout: 0 → 5 → 25 → 100. Muốn rollback thì đặt lại về 0.
- v1 trả `200` với `total` là số nguyên; v2 trả `201` với `total` dạng `{amount, currency}` và có thêm `status`.

## Kết quả test

### pytest — 31/31 passed

| Bài | Số test | Kết quả | Nội dung kiểm tra |
|---|---|---|---|
| P1 | 10 | ✅ 10 passed | Schema v1 và v2, 404, header Sunset chỉ có ở v1, POST v2 (201 + Location), validate 400, v1 không có POST, file OpenAPI đọc được |
| P2 | 6 | ✅ 6 passed | Mặc định là v2, v1 tường minh, dated version, `99` trả 400 và không có header Served, 404 vẫn giữ header version, có `Vary` |
| P3 | 5 | ✅ 5 passed | Trước sunset 200 + 3 header, sau sunset 410, đúng thời điểm biên, mỗi lần gọi đều log, v2 không bị ảnh hưởng |
| P4 | 10 | ✅ 10 passed | 5 case trong slide, cohort không phân biệt hoa thường, bucket ổn định (sticky), tỉ lệ 25% lệch không quá ±3%, rollback về 0%, đúng shape response, body sai trả 400 |

Log đầy đủ ở `test_output.txt`.

### curl với server thật

Output đầy đủ ở `curl_output.txt`, sinh ra bằng `curl_demo.sh`. Tóm tắt:

| Bài | Request | Kết quả |
|---|---|---|
| P1 | `GET /api/v1/users/1` | `200` · `{"full_name":"Văn Nguyễn", ...}` + `Deprecation: true`, `Sunset: Wed, 30 Jun 2027 23:59:59 GMT`, `Link` |
| P1 | `GET /api/v2/users/1` | `200` · `{"first_name":"Văn","last_name":"Nguyễn", ...}` |
| P1 | `POST /api/v2/users` (hợp lệ) | `{"id":3,"first_name":"Hùng", ...}` |
| P1 | `POST /api/v2/users` (`first_name` rỗng) | `{"error":"validation failed","fields":{...3 lỗi}}` |
| P2 | không gửi header | `200` · `X-API-Version-Served: 2` |
| P2 | `X-API-Version: 1` | `200` · `X-API-Version-Served: 1` · `{"full_name":"Văn Nguyễn","id":1}` |
| P2 | `X-API-Version: 2024-06-20` | `200` · có thêm `display_name` |
| P2 | `X-API-Version: 99` | `400 BAD REQUEST` · `unsupported version` |
| P3 | `V1_SUNSET=2026-12-31` | `200` · `Sunset: Thu, 31 Dec 2026 23:59:59 GMT`, `Deprecation: true`, `Link` |
| P3 | `V1_SUNSET=2020-01-01` | `410 GONE` · `{"error":"gone","use_instead":"/api/v2/users", ...}` |
| P3 | log server | `WARNING sunset deprecated_call /api/v1/users/1 127.0.0.1` |
| P4 | `X-Cohort: beta` | `201` · `X-Order-Handler: v2` |
| P4 | `account_id=acct_42` (allow-list) | `201` · `v2` |
| P4 | `acct_72` (bucket 3, dưới 5%) | `201` · `v2` |
| P4 | `acct_1` (bucket 53) | `200` · `v1` |
| P4 | `acct_1` sau khi đặt `V2_PERCENT=100` | `201` · `v2` |

Môi trường test: Python 3.13, Flask 3.1.3, pytest 9.1.1.
