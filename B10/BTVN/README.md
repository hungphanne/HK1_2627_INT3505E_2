# Buổi 10 — Service Operation · Bài tập về nhà + Thực hành

**Sinh viên:** Nguyễn Phan Hùng — 21021503 · Môn INT3505E (Kiến trúc hướng dịch vụ)

Ba bài về nhà trong slide B10 trùng nội dung với ba phần thực hành, nên mỗi thư mục làm gộp cả hai:

| Thư mục | Bài về nhà | Thực hành | Nội dung |
|---|---|---|---|
| `bai1_cicd/` + `/.github/workflows/b10-bai1-ci-cd.yml` | Bài 1 | TH 4.1 | Dockerfile multi-stage chạy non-root, GitHub Actions chạy test, build và push GHCR (**tag = git SHA**), smoke test, deploy qua SSH |
| `bai2_security/` | Bài 2 | TH 5.4 | API có auth và CRUD với **4 lớp bảo vệ**: secrets lấy từ env, Talisman, Flask-Limiter, JWT kèm kiểm tra dữ liệu đầu vào |
| `bai3_monitoring/` | Bài 3 | TH 6.2 | prometheus_flask_exporter, Prometheus, Grafana (4 panel RED) và 1 alert rule, có script xuất PNG |

> Theo yêu cầu đề bài ("nộp `.github/workflows/*.yml` chạy được trong repo GitHub cá nhân"), file workflow nằm ở **gốc repo**: `.github/workflows/b10-bai1-ci-cd.yml`. Workflow chỉ chạy khi có thay đổi trong `B10/BTVN/bai1_cicd/`, hoặc khi bấm *Run workflow*. Kết quả xem ở tab **Actions** của repo.

---

## Bài 1 · Dockerfile + GitHub Actions (TH 4.1)

**Các file:** `bai1_cicd/{app.py, Dockerfile, .dockerignore, requirements*.txt, tests/, deploy/deploy.sh}` và `/.github/workflows/b10-bai1-ci-cd.yml` (ở gốc repo)

- **App:** `GET /healthz` trả 200 kèm version (là git SHA). Ngoài ra có `/livez`, `/readyz` và `POST/GET /api/orders`.
- **Dockerfile:** stage 1 cài dependencies vào venv, stage 2 là `python:3.12-slim` chạy bằng user `65532` (non-root) với Gunicorn. Có `HEALTHCHECK` gọi `/readyz`.
- **Workflow:** gồm 3 job.
  1. `test`: chạy pytest.
  2. `publish`: build và push `ghcr.io/<owner>/<repo>/b10-api:<git-sha>`. Tên repo được tự chuyển sang chữ thường vì GHCR không nhận chữ hoa, mà repo `HK1_2627_INT3505E_2` có chữ hoa. Sau đó chạy **smoke test** ngay trên runner: gọi `/readyz`, kiểm tra `/healthz` trả đúng SHA, kiểm tra container chạy uid 65532.
  3. `deploy`: SSH vào VM chạy `deploy/deploy.sh`. Job này **chỉ chạy khi đã đặt** repo variable `DEPLOY_ENABLED=true` và các secrets `PROD_HOST`, `PROD_USER`, `SSH_KEY`. Chưa có VM thì workflow vẫn xanh nhờ 2 job đầu.
- **`deploy.sh`:** chạy bản mới ở cổng phụ, kiểm tra `/readyz`, đạt thì chuyển sang cổng chính rồi smoke test; nếu lỗi thì **tự rollback** về image trước đó.

## Bài 2 · 4 lớp bảo vệ (TH 5.4)

**Các file:** `bai2_security/{app_secure.py, security.py, store.py, tests/, curl_demo.sh, .env.example, .gitignore}`

> Không có sẵn code buổi 6 nên bài này tự dựng một API có auth và CRUD đầy đủ (`/auth/login` và `/items`) theo đúng mẫu TH 5.4. Nếu dùng code buổi 6 của mình, chỉ cần ghép `security.py` và phần cấu hình Talisman/Limiter trong `create_app()` vào.

| Lớp | Cách làm | Kết quả mong đợi |
|---|---|---|
| (1) Secrets | `JWT_SECRET` bắt buộc lấy từ env (thiếu thì `KeyError`, ngắn hơn 32 ký tự thì báo lỗi). `.env` nằm trong `.gitignore` | App không khởi động khi thiếu secret |
| (2) HTTPS/headers | Flask-Talisman: force HTTPS, HSTS 1 năm, `CSP default-src 'none'`, nosniff, `Referrer-Policy`. Thêm `Cache-Control: no-store` | Có header; HTTP bị redirect sang HTTPS |
| (3) Rate-limit | Flask-Limiter: `POST /items` giới hạn **10/phút theo user** (key `u:<sub>`, không có token hợp lệ thì theo IP); `/auth/login` giới hạn **5/phút theo IP** | **429** |
| (4) JWT + validate | Chỉ nhận HS256, bắt buộc có `sub` và `exp`. Body: `name` dài 1–64 ký tự, `price` từ 0 đến 1e9, field lạ bị chặn (chống mass-assignment), body tối đa 16KB. Phân quyền theo đối tượng: item của người khác trả 404. SQL dùng placeholder | **401** / **400** / **413** / **404** |

Thứ tự decorator đúng như slide: `@limiter.limit` → `@jwt_required` → handler.

## Bài 3 · Prometheus + Grafana (TH 6.2)

**Các file:** `bai3_monitoring/{app.py, Dockerfile, docker-compose.yml, prometheus/, grafana/, load.sh, export_png.sh, tests/}`

```bash
cd bai3_monitoring
docker compose up -d --build
bash load.sh 300 0      # traffic bình thường 5 phút
bash load.sh 420 20     # thêm 20% lỗi -> alert chuyển sang FIRING
bash export_png.sh      # -> dashboard_red.png (file cần nộp)
```
- Prometheus: http://localhost:9090 (xem *Status → Targets* và *Alerts*). Grafana: http://localhost:3000 (admin/admin), dashboard **SOA B10 → Flask API · RED** được nạp sẵn.
- **4 panel:** ① Rate (req/s) · ② Errors (% 5xx, có đường ngưỡng 5%) · ③ Duration p50/p95/p99 · ④ Requests theo status code.
- **1 alert rule** `FlaskApiHighErrorRate`: tỉ lệ 5xx trong 5 phút > 5% **và** có ít nhất 50 request trong 5 phút (đủ mẫu, đúng ý slide), kéo dài 2 phút.
- Metrics gom nhóm theo `url_rule` (`/api/orders/<int:oid>`) thay vì từng id, để số lượng label không phình ra.
- Gunicorn chạy 1 worker, 8 thread, nên không cần bật chế độ multiprocess của prometheus_client.

---

## Kết quả test

Toàn bộ log ở `test_output.txt`. Môi trường chạy: Python 3.13, Flask 3.1.3, PyJWT 2.15, pytest 9.1.1.

| Bài | Test | Kết quả | Nội dung kiểm tra |
|---|---|---|---|
| Bài 1 | `tests/test_app.py` | ✅ **9 passed** | `/healthz`, `/livez`, `/readyz`, tạo và đọc order, 5 trường hợp body sai trả 400, 404 |
| Bài 1 | workflow YAML | ✅ đọc được | 3 job `test → publish → deploy`; đã kiểm tra lệnh chuyển tên repo sang chữ thường: `HK1_2627_INT3505E_2` → `hk1_2627_int3505e_2` |
| Bài 2 | `tests/test_security_logic.py` | ✅ **26 passed** | JWT: hợp lệ, thiếu, sai scheme, **hết hạn**, **sai chữ ký**, **alg=none**, thiếu `sub`/`exp`, token rác. Key rate-limit theo user hoặc IP. 11 trường hợp body sai. **SQL injection không có tác dụng**. Mật khẩu được hash |
| Bài 2 | `tests/test_app_secure.py` (13 test) | ⏭️ **skip** khi chưa cài `flask-talisman`/`flask-limiter` | Chạy được sau khi `pip install -r requirements.txt`: header, redirect HTTPS, **10×201 rồi 429**, limit tính riêng từng user, login lần thứ 6 trả 429, 401, CRUD, 400, 413, phân quyền theo đối tượng |
| Bài 3 | `tests/test_config.py` | ✅ **5 passed** | Cấu hình scrape, **đúng 1 alert rule** có điều kiện đủ mẫu, **dashboard có 4 panel RED**, provisioning Grafana, docker-compose |
| Bài 3 | `tests/test_metrics.py` | ⏭️ **skip** khi chưa cài `prometheus-flask-exporter` | `/metrics` có `flask_http_request_total`, histogram, `status="500"`, gom nhóm theo url_rule |

**Tổng cộng: 40 passed, 2 file skip.**

Máy dùng để làm bài không cài được `flask-talisman`, `flask-limiter`, `prometheus-flask-exporter` và không có Docker. Vì vậy các phần sau **chưa được chạy thật**:
- `test_app_secure.py` và `test_metrics.py` (đang bị skip)
- `bai2_security/curl_demo.sh`
- docker build của bài 1
- Prometheus và Grafana của bài 3

Để chạy các phần này trên máy có đủ thư viện và Docker:

```bash
pip install -r bai2_security/requirements.txt -r bai3_monitoring/requirements.txt
bash run_tests.sh > test_output.txt                        # 2 file đang skip sẽ chạy thật
bash bai2_security/curl_demo.sh > bai2_security/curl_output.txt
cd bai3_monitoring && docker compose up -d --build && bash load.sh 420 20 && bash export_png.sh
```

### Kết quả mong đợi của `bai2_security/curl_demo.sh`

| Bước | Request | Mong đợi |
|---|---|---|
| (1) | khởi động không có `JWT_SECRET` | `KeyError: 'JWT_SECRET'` |
| (2) | `GET /healthz` + `X-Forwarded-Proto: https` | có `Strict-Transport-Security`, `Content-Security-Policy: default-src 'none'...`, `X-Content-Type-Options: nosniff` |
| (2) | `FORCE_HTTPS=1`, gọi qua http | `302 https://...` |
| (4) | `POST /items` không token / token rác | `401 missing token` / `401 invalid token` |
| (4) | token hợp lệ + `{"name":"book"}` | `201` + `Location: /items/1` |
| (4) | `{"name":""}` / có `owner_id` | `400` |
| (4) | bob `GET /items/1` (item của alice) | `404` |
| (3) | bob gửi 11 `POST /items` liên tiếp | request 1–10: `201`, request 11: **`429`** |
| (3) | sau đó alice `POST /items` | `201` (limit tính riêng từng user) |
| (3) | 6 lần login sai (trước đó đã login 2 lần) | lần 1–3: `401`, lần 4–6: **`429`** |

> Luồng của script đã được chạy thử với bản giả lập tối thiểu của Talisman/Limiter và ra đúng các mã trạng thái ở bảng trên. Chưa chạy với thư viện thật.
