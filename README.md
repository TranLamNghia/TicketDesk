# TicketDesk – Hệ thống quản lý ticket hỗ trợ IT nội bộ

Nhân viên (Requester) gửi yêu cầu hỗ trợ kỹ thuật; IT Support nhận và xử lý; IT Manager phân công, theo dõi
thống kê và xuất báo cáo. Ứng dụng có cả giao diện web (Django template) và REST API (JWT).

- **Production:** https://ticketdesk-tlnghia.duckdns.org
- **Tài liệu API:** [Swagger UI](https://ticketdesk-tlnghia.duckdns.org/api/docs/swagger/) ·
  [ReDoc](https://ticketdesk-tlnghia.duckdns.org/api/docs/redoc/) ·
  [OpenAPI schema](https://ticketdesk-tlnghia.duckdns.org/api/schema/)
- **Health check:** https://ticketdesk-tlnghia.duckdns.org/healthz/
- **Vận hành (deploy, rollback, backup/khôi phục, sự cố):** [docs/Runbook.md](docs/Runbook.md)

| | |
|---|---|
| Học viên | Trần Lâm Nghĩa (RS183132) |
| Chương trình | Rainscales Internship Program 2026 – Fullstack Django |
| Capstone | TicketDesk |

---

## Tính năng chính

| Vai trò | Có thể làm |
|---|---|
| **Requester** | Đăng ký, đăng nhập, quên/đổi mật khẩu; tạo ticket kèm ảnh; theo dõi ticket của mình; bình luận; xác nhận đóng, mở lại (trong 48 giờ, kèm lý do) hoặc hủy ticket |
| **IT Support** | Xem hàng đợi theo độ ưu tiên; nhận ticket (tối đa 1 ticket đang xử lý); giải quyết, từ chối (kèm lý do), chuyển giao cho người khác; đổi độ ưu tiên; xuất Excel theo bộ lọc |
| **IT Manager** | Phân công ticket cho IT Support; chuyển giao, đổi độ ưu tiên; quản lý tài khoản IT Support; xem thống kê; xuất Excel |

Chạy nền bằng Celery: email theo từng sự kiện của ticket (gửi cho đúng bên còn lại), tự đóng ticket SOLVED sau
48 giờ, dọn refresh token hết hạn, xuất Excel.

---

## Công nghệ

| Thành phần | Công nghệ |
|---|---|
| Backend | Python 3.12, Django 6.1, Django REST Framework, Simple JWT, drf-spectacular |
| Dữ liệu | PostgreSQL 16, Redis 7 (cache + hàng đợi Celery) |
| Chạy nền | Celery worker + Celery Beat |
| Production | Docker Compose trên Google Cloud VM, Gunicorn, Nginx + HTTPS (Let's Encrypt), WhiteNoise khi không có Nginx |
| CI/CD | GitHub Actions: lint → test → build image lên GHCR → tự deploy khi merge `main` |
| Giám sát | Sentry (lỗi), UptimeRobot (`/healthz/` kiểm tra PostgreSQL và Redis) |
| Chất lượng mã | uv, Ruff, Ruff format, mypy (django-stubs), pytest + pytest-django, pre-commit |

Sơ đồ kiến trúc production và luồng request: [docs/Runbook.md](docs/Runbook.md) mục 1.

---

## Cấu trúc thư mục

```
config/            settings theo môi trường (base, dev, test, prod), urls, celery
apps/users/        User tùy biến (UUID, vai trò), đăng ký/đăng nhập, mật khẩu, quản lý IT Support
apps/tickets/      Ticket, Category, lịch sử trạng thái, bình luận, đính kèm, phân công;
                   services.py (nghiệp vụ), selectors.py (truy vấn), api/ (REST), tests/
apps/notifications/ Task Celery gửi email
apps/core/         /healthz/
templates/, static/ Giao diện web
docker/            Dockerfile, compose cho local và production
scripts/           deploy.sh, backup.sh, restore.sh (chạy trên VM)
docs/              Tài liệu yêu cầu, thiết kế, API, Runbook
```

---

## Chạy ở máy local

Yêu cầu: [uv](https://docs.astral.sh/uv/), Docker (Docker Desktop hoặc Docker Engine), Git.

```bash
git clone https://github.com/TranLamNghia/TicketDesk.git
cd TicketDesk
uv sync
cp .env.example .env
```

Mở `.env` và điền `DJANGO_SECRET_KEY` (các giá trị còn lại đã dùng được cho local). Tạo key bằng:

```bash
uv run python -c "from django.core.management.utils import get_random_secret_key as k; print(k())"
```

### Cách 1: `runserver` (khi đang code)

```bash
docker compose -f docker/docker-compose.yml up -d db redis mailpit
uv run python manage.py migrate
uv run python manage.py seed_tickets --count 50      # dữ liệu mẫu
uv run python manage.py createsuperuser              # tài khoản IT Manager/admin

uv run python manage.py runserver                    # terminal 1: http://localhost:8000
uv run celery -A config worker -l info               # terminal 2: email, xuất Excel
uv run celery -A config beat -l info                 # terminal 3 (tùy chọn): tác vụ định kỳ
```

- Email gửi ra được bắt ở **Mailpit**: http://localhost:8025
- Tài khoản mẫu do `seed_tickets` tạo: `requester_1` … `requester_3`, `agent_john`, `agent_sarah`, mật khẩu
  `Password123!` (chỉ dùng ở local).

### Cách 2: cả hệ thống trong Docker (gần giống production)

```bash
docker compose -f docker/docker-compose.yml up -d --build
docker compose -f docker/docker-compose.yml exec web python manage.py migrate
```

Mở http://localhost:8000. Stack này chạy cùng image và settings production (Gunicorn, `DEBUG=False`), chỉ tắt
HTTPS redirect/cookie secure và cho Django phục vụ `/media/attachments/` vì local không có Nginx.

- Sửa code xong phải chạy lại `up -d --build`, nếu không container vẫn chạy code cũ.
- Không chạy đồng thời Cách 1 và Cách 2: hai worker sẽ giành task của nhau trên cùng Redis.

---

## Kiểm thử và chất lượng mã

```bash
uv run pytest --cov=apps          # cần PostgreSQL (db của Cách 1) đang chạy
uv run ruff check . && uv run ruff format --check .
uv run mypy
uv run pre-commit install         # chạy ruff, ruff-format, mypy trước mỗi commit
```

Hiện có 306 test, coverage 96%. CI chạy lại toàn bộ các bước trên (thêm `makemigrations --check`) cho mỗi PR
và mỗi lần push lên `develop`/`main`.

---

## Quy trình làm việc và Definition of Done

- Nhánh: `feature/…`, `fix/…`, `chore/…` → PR vào `develop` → PR `develop` → `main` (tự deploy production).
- Mỗi PR dùng mẫu [.github/pull_request_template.md](.github/pull_request_template.md). Một thay đổi chỉ được
  coi là xong khi đạt đủ 8 điều:
  1. Đạt đủ tiêu chí nghiệm thu của story
  2. Có test cho phần mới, CI chạy xanh
  3. Đã qua review, không còn comment mở
  4. Migration chạy được trên dữ liệu thật
  5. Không lộ secret, không sót print/debug
  6. Đã kiểm tra quyền truy cập dữ liệu
  7. Cập nhật README / tài liệu API nếu có thay đổi
  8. Đã chạy trên staging và tự kiểm tra lại

---

## Tài liệu dự án

| Tài liệu | Nội dung |
|---|---|
| [SRS](docs/SRS_TicketDesk_v1.md) | Đặc tả yêu cầu, tổng hợp các tài liệu bên dưới |
| [Phạm vi và các bên liên quan](docs/Scope_and_Stakeholders.md) | Phạm vi, vai trò người dùng |
| [User stories](docs/UserStory.docx) · [Acceptance Criteria](docs/Acceptance_Criteria.md) | Yêu cầu chức năng và tiêu chí nghiệm thu |
| [Phi chức năng và MoSCoW](docs/NonFunctional_and_MoSCoW.md) | Yêu cầu phi chức năng, mức ưu tiên |
| [Câu hỏi phân tích](docs/QuestionAnalyst.md) | Các câu hỏi làm rõ nghiệp vụ |
| [ERD](docs/ERD.dbml) | Thiết kế cơ sở dữ liệu (DBML, mở bằng dbdiagram.io) |
| [Đặc tả API](docs/API_Spec.md) | Endpoint, request/response, mã lỗi |
| [Cấu trúc dự án](docs/Project_Structure.md) | Vai trò từng module |
| [Quyết định kiến trúc (ADR)](docs/Architecture_Decisions.md) | Các lựa chọn thiết kế và lý do |
| [Runbook](docs/Runbook.md) | Deploy, rollback, backup/khôi phục, xử lý sự cố |
| [Kiểm thử tải](docs/Load_Test.md) | Đo ở 10 nghìn và 1 triệu ticket, phương án khi dữ liệu tăng 100 lần |
