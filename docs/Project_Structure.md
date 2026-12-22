# Thiết Kế Cấu Trúc Thư Mục Dự Án TicketDesk

- **Dự án:** TicketDesk - Hệ thống hỗ trợ IT nội bộ (Rainscales Tech)
- **Kiến trúc áp dụng:** Modular Monolith + Feature Folders (Vertical Slice) + Service-Selector Pattern
- **Tác giả:** Trần Lâm Nghĩa
- **Cập nhật lần cuối:** 16:21 - 26/10/2026

---

## 1. Triết lý kiến trúc & Nguyên lý thiết kế

1. **Modular Monolith kết hợp Feature Folders:**
   - Dự án được phân chia thành 3 Django app chính trong thư mục `apps/`:
     - `apps/users/`: Quản lý danh tính, phân quyền, người dùng (Requester, IT Support, IT Manager).
     - `apps/tickets/`: Nghiệp vụ lõi Helpdesk (Ticket, Category, Comment, Attachment, Ticket History, Assignment History).
     - `apps/notifications/`: Xử lý thông báo bất đồng bộ qua Email.
   - Bên trong `apps/tickets/`, các thực thể con được tổ chức theo mô hình **Feature Folders (Vertical Slice)**: Mỗi thực thể (`categories`, `attachment_ticket`, `ticket_history`, `assignment_history`, `comments`) có file `models.py`, `services.py`, `selectors.py` riêng biệt, giúp code đóng gói theo tính năng cực kỳ mạch lạc và dễ bảo trì.

2. **Quy tắc Migrations & Model Discovery của Django:**
   - **Migrations:** Duy nhất một thư mục `apps/tickets/migrations/` quản lý toàn bộ vòng đời schema CSDL của ticket và các thực thể con. Không tạo migrations riêng lẻ trong các feature folder con.
   - **Model Discovery:** File `apps/tickets/models.py` đóng vai trò là Hub trung tâm, import và export toàn bộ các models con (`Category`, `Comment`, `AttachmentTicket`, `AttachmentComment`, `TicketHistory`, `AssignmentHistory`) để Django ORM nhận diện tự động.

3. **Tách biệt Đọc - Ghi (CQRS-lite: Services & Selectors):**
   - **`services.py` (Write):** Chứa business logic thay đổi dữ liệu (tạo ticket, đổi trạng thái, phân công, bọc `@transaction.atomic`).
   - **`selectors.py` (Read):** Chứa logic truy vấn (lọc ticket queue, thống kê SLA), thuần đọc (read-only), không có side-effects.
   - **`api/` (Views & Serializers):** Tiếp nhận HTTP, validate input, gọi services/selectors, trả HTTP status code.

---

## 2. Sơ đồ cây thư mục thực tế

```text
ticketdesk/
├── manage.py                                # CLI quản lý dự án Django
├── pyproject.toml                           # Định nghĩa dependencies (uv) & cấu hình Ruff linter
├── README.md                                # Hướng dẫn cài đặt & vận hành dự án
│
├── docker/                                  # Cấu hình container hóa môi trường
│   ├── Dockerfile                           # Multi-stage Dockerfile cho Django
│   └── docker-compose.yml                   # PostgreSQL 16 (port 5433), Redis 7 (port 6379)
│
├── config/                                  # Cấu hình trung tâm hệ thống
│   ├── __init__.py
│   ├── settings/
│   │   ├── __init__.py
│   │   ├── base.py                          # Cấu hình dùng chung (Installed apps, DRF, JWT, Celery)
│   │   ├── dev.py                           # Cấu hình dev (Postgres Docker 5433, DEBUG=True)
│   │   ├── prod.py                          # Cấu hình production
│   │   └── test.py                          # Cấu hình pytest (MD5 hasher, email locmem, Celery eager)
│   ├── urls.py                              # Master URL routing (/api/auth/, /api/tickets/, ...)
│   ├── celery.py                            # Khởi tạo Celery app & Redis broker
│   ├── wsgi.py                              # Entrypoint WSGI (Gunicorn)
│   └── asgi.py                              # Entrypoint ASGI
│
├── apps/                                    # Thư mục gốc chứa các Django app
│   ├── __init__.py
│   │
│   ├── users/                               # Quản lý định danh & người dùng (US01–US05, US22)
│   │   ├── __init__.py
│   │   ├── apps.py                          # UsersConfig
│   │   ├── models.py                        # CustomUser (UUID PK, role: REQUESTER, IT_SUPPORT, IT_MANAGER)
│   │   ├── services.py                      # create_user, update_profile, change_password
│   │   ├── selectors.py                     # get_user_by_id, list_available_supports
│   │   ├── tasks.py                         # Celery: flush_expired_tokens_task (Beat), send_password_reset_email
│   │   ├── views.py                         # Trang web quên / đặt lại mật khẩu (US04)
│   │   ├── urls.py                          # /accounts/password_reset/, /accounts/reset/<uid>/<token>/
│   │   ├── api/
│   │   │   ├── __init__.py
│   │   │   ├── views.py                     # LoginView, RefreshTokenView, ProfileView
│   │   │   ├── serializers.py               # LoginSerializer, UserProfileSerializer
│   │   │   └── permissions.py               # IsRequester, IsITSupport, IsITManager
│   │   ├── migrations/                      # Lịch sử migrations bảng users
│   │   └── tests/
│   │
│   ├── tickets/                             # Nghiệp vụ lõi Helpdesk (US06–US21, US23)
│   │   ├── __init__.py
│   │   ├── apps.py                          # TicketsConfig
│   │   ├── models.py                        # Hub export models từ các feature folder con
│   │   ├── services.py                      # Master services (ticket_create, ticket_claim, ticket_resolve, ticket_reopen)
│   │   ├── selectors.py                     # Master selectors (ticket_list_queue, ticket_get_detail, ticket_sla_metrics)
│   │   ├── tasks.py                         # Celery: auto_close_solved_tickets_task (Beat), export_tickets_excel_task (Overdue tính khi đọc, xem ADR-005)
│   │   ├── migrations/                      # Duy nhất 1 thư mục migration cho toàn bộ app tickets
│   │   ├── tests/                           # Unit/Integration tests cho Ticket
│   │   │
│   │   ├── categories/                      # Feature: Danh mục lỗi / sự cố
│   │   │   ├── __init__.py
│   │   │   ├── models.py                    # Model Category (UUID PK, name)
│   │   │   ├── services.py
│   │   │   ├── selectors.py
│   │   │   ├── tasks.py
│   │   │   └── tests/
│   │   │
│   │   ├── attachment_ticket/               # Feature: Tệp đính kèm theo Ticket
│   │   │   ├── __init__.py
│   │   │   ├── models.py                    # Model AttachmentTicket (ticket_id, url, size)
│   │   │   ├── services.py
│   │   │   ├── selectors.py
│   │   │   ├── tasks.py
│   │   │   └── tests/
│   │   │
│   │   ├── ticket_history/                  # Feature: Lịch sử đổi trạng thái ticket
│   │   │   ├── __init__.py
│   │   │   ├── models.py                    # Model TicketHistory (ticket_id, status, update_status_at)
│   │   │   ├── services.py
│   │   │   ├── selectors.py
│   │   │   ├── tasks.py
│   │   │   └── tests/
│   │   │
│   │   ├── assignment_history/              # Feature: Lịch sử phân công / điều phối IT Support
│   │   │   ├── __init__.py
│   │   │   ├── models.py                    # Model AssignmentHistory (ticket_id, sent_by, received_by, reason)
│   │   │   ├── services.py
│   │   │   ├── selectors.py
│   │   │   ├── tasks.py
│   │   │   ├── api/                         # Endpoint xem lịch sử phân công
│   │   │   └── tests/
│   │   │
│   │   └── comments/                        # Feature: Luồng bình luận 2 chiều dưới Ticket
│   │       ├── __init__.py
│   │       ├── models.py                    # Model Comment (ticket_id, author, content)
│   │       ├── services.py                  # create_comment (kiểm tra trạng thái ticket)
│   │       ├── selectors.py                 # list_comments_by_ticket
│   │       ├── tasks.py
│   │       ├── tests/
│   │       └── attachment_comment/          # Feature con: Tệp đính kèm theo Comment
│   │           ├── __init__.py
│   │           ├── models.py                # Model AttachmentComment (comment_id, url, size)
│   │           ├── services.py
│   │           ├── selectors.py
│   │           ├── tasks.py
│   │           └── tests/
│   │
│   └── notifications/                       # Xử lý thông báo qua Email
│       ├── __init__.py
│       ├── apps.py                          # NotificationsConfig
│       ├── services.py                      # send_ticket_created_notification, send_ticket_assigned_email, send_solved_email
│       ├── tasks.py                         # Celery async tasks gửi mail qua SMTP
│       ├── templates/                       # HTML email templates
│       └── tests/
│
└── tests/                                   # General test suite
```

**Phần tồn đọng cần dọn** (có trong thư mục thực tế nhưng không thuộc cấu trúc trên):

| Đường dẫn | Ghi chú |
|---|---|
| `sales.py`, `assets/data/sample_sales.csv`, `tests/test_sales.py`, `tests/test_csv_reading.py` | Code bài tập cũ (nhánh `feature/sales`) |
| `src/ticketdesk/` | Khung package cũ, không dùng với cấu trúc `apps/` |

Đã dọn: `config/config/` (khung `startproject` thừa, xóa ở nhánh `chore/maintenance`), `config/manage.py`, `config/settings.py`, `db.sqlite3`.

---

## 3. Quy chuẩn luồng dữ liệu (Data Flow)

### Luồng Ghi (Write Flow):
```text
HTTP Request (POST/PATCH)
       │
       ▼
[api/views.py] ──(Validate / Authentication / Permissions)──> [api/serializers.py]
       │
       ▼ (Truyền validated_data)
[services.py]  <── Business Logic (Kiểm tra quota 1 ticket, State Machine, ghi log)
       │
       ├────> [models.py] (Thực hiện save database trong @transaction.atomic)
       │
       └────> [tasks.py] (Bắn async Celery task gửi email qua notifications)
       │
       ▼
HTTP Response (200 OK / 201 Created / 409 Conflict)
```

### Luồng Đọc (Read Flow):
```text
HTTP Request (GET)
       │
       ▼
[api/views.py] ──(Lấy user.role & query params)──> [selectors.py]
                                                          │
                                                          ▼
                                                  [models.py] (QuerySet: filter, select_related, annotate)
                                                          │
                                                          ▼
[api/views.py] <── Trả về QuerySet ───────────────────────┘
       │
       ▼
[api/serializers.py] (Chuyển đổi Model sang JSON DTO)
       │
       ▼
HTTP Response (200 OK)
```

---

## 4. Bảng phân định trách nhiệm kỹ thuật

| Tiêu chí | `services.py` | `selectors.py` | `models.py` | `api/views.py` |
| :--- | :--- | :--- | :--- | :--- |
| **Bản chất** | Nghiệp vụ ghi (Commands) | Nghiệp vụ đọc (Queries) | Định nghĩa dữ liệu (Schema) | Điều phối HTTP (Controller) |
| **Side-effects** | Có (tạo bản ghi, gửi mail) | Tuyệt đối không | Không | Không |
| **Database Transaction** | `@transaction.atomic` | Không cần | Không | Không |
| **Output** | Model instance / Dataclass | QuerySet / Dict / Dataclass | Self instance | `Response(data, status)` |
| **Khả năng tái sử dụng** | Dùng chung cho API, Celery, CLI | Dùng chung cho API, Dashboard | Toàn hệ thống | Chỉ phục vụ client HTTP |

---
*Cây thư mục ở mục 2 là cấu trúc mục tiêu, đã đối chiếu với thư mục thực tế lúc 16:21 - 26/10/2026. Các mục ghi "chưa tạo" sẽ được bổ sung theo lộ trình.*