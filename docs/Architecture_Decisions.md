# Architecture Decision Records (ADR) - TicketDesk

- **Dự án:** TicketDesk - Hệ thống hỗ trợ IT nội bộ (Rainscales Tech)
- **Tác giả:** Trần Lâm Nghĩa
- **Trạng thái chung:** Đề xuất (Proposed), chờ Mentor duyệt
- **Ngày lập:** 26/10/2026

Tài liệu này lưu trữ các quyết định kiến trúc công nghệ quan trọng (Architecture Decision Records) của dự án TicketDesk. Mỗi quyết định phản ánh bối cảnh thực tế, giải pháp lựa chọn và các đánh đổi kỹ thuật đi kèm. Sau khi Mentor duyệt, trạng thái từng ADR chuyển sang **Đã chấp thuận (Accepted)**.

---

## Mục lục ADR

1. [ADR-001: Sử dụng PostgreSQL 16 chạy Docker thay vì SQLite / MySQL](#adr-001-sử-dụng-postgresql-16-chạy-docker-thay-vì-sqlite--mysql)
2. [ADR-002: Sử dụng UUIDv4 làm Khóa chính (Primary Key) cho toàn bộ CSDL](#adr-002-sử-dụng-uuidv4-làm-khóa-chính-primary-key-cho-toàn-bộ-csdl)
3. [ADR-003: Áp dụng kiến trúc Service-Selector Layer (HackSoft Django Styleguide)](#adr-003-áp-dụng-kiến-trúc-service-selector-layer-hacksoft-django-styleguide)
4. [ADR-004: Thiết kế API theo Action-based State Machine thay vì Generic CRUD Status](#adr-004-thiết-kế-api-theo-action-based-state-machine-thay-vì-generic-crud-status)
5. [ADR-005: Xử lý tác vụ nền và lịch tự động đóng ticket 48h bằng Celery + Redis](#adr-005-xử-lý-tác-vụ-nền-và-lịch-tự-động-đóng-ticket-48h-bằng-celery--redis)
6. [ADR-006: Trao đổi trong Ticket bằng Comment Thread (HTTP/REST) thay vì WebSocket](#adr-006-trao-đổi-trong-ticket-bằng-comment-thread-httprest-thay-vì-websocket)
7. [ADR-007: Không xóa cứng dữ liệu (Soft delete bằng trạng thái)](#adr-007-không-xóa-cứng-dữ-liệu-soft-delete-bằng-trạng-thái)

---

### ADR-001: Sử dụng PostgreSQL 16 chạy Docker thay vì SQLite / MySQL

- **Ngày quyết định:** 26/10/2026
- **Trạng thái:** Đề xuất (Proposed)

#### 1. Bối cảnh (Context)
- Môi trường phát triển mặc định của Django dùng SQLite. SQLite vẫn có khóa ngoại và transaction ACID, nhưng có hai hạn chế quan trọng với TicketDesk:
  - Chỉ cho **một tiến trình ghi tại một thời điểm** (khóa cả file CSDL). Web server, Celery worker và Celery Beat cùng ghi vào CSDL sẽ dễ gặp lỗi `database is locked`.
  - **Không hỗ trợ khóa dòng `SELECT ... FOR UPDATE`** (`select_for_update()` bị bỏ qua). Nghiệp vụ của TicketDesk lại cần khóa dòng:
    - Hai IT Support cùng bấm "Nhận xử lý" một ticket: chỉ người đến trước được nhận.
    - Quy tắc mỗi IT Support chỉ giữ **tối đa 1 ticket PROCESSING**: phải kiểm tra và gán trong cùng một transaction có khóa.
    - Tác vụ tự động đóng ticket chạy song song với thao tác "Mở lại" của Requester.
- Hệ thống cần tìm kiếm ticket theo tiêu đề và mô tả tiếng Việt, có dấu và không dấu.
- Cần môi trường phát triển (Development) giống môi trường máy chủ thực tế (Production).
- Trên máy host Windows đã có sẵn dịch vụ PostgreSQL chiếm cổng mặc định 5432.

#### 2. Quyết định (Decision)
- Sử dụng **PostgreSQL 16** chính thức chạy bên trong container Docker, được cấu hình qua `docker-compose.yml`.
- Ánh xạ cổng (port-mapping) từ container ra máy host qua cổng **5433:5432** để tránh xung đột với cổng 5432 của máy Windows.
- Bật extension `unaccent` để tìm kiếm không dấu; dùng `icontains` kết hợp `unaccent` cho tham số `search` (đủ cho quy mô MVP, chưa cần full-text search).

#### 3. Hệ quả (Consequences)
- **Ưu điểm (+):**
  - Dùng được `select_for_update()` để bảo đảm các quy tắc tranh chấp nêu trên ngay ở tầng CSDL.
  - Ghi đồng thời từ nhiều tiến trình (web, Celery worker, Celery Beat) mà không bị khóa cả CSDL.
  - Khai thác được các tính năng của PostgreSQL trong Django ORM (`django.contrib.postgres`, `unaccent`, `JSONField`).
  - Dev và production dùng cùng một hệ quản trị CSDL, tránh lỗi "chạy được ở máy tôi nhưng lỗi trên server".
  - Dữ liệu nằm trong Docker volume, dễ backup và restore.
- **Đánh đổi / Hạn chế (-):**
  - Máy lập trình viên phải luôn khởi chạy Docker engine trước khi phát triển.
  - Chuỗi kết nối CSDL trong Django phải chỉ định rõ cổng `5433` thay vì cổng mặc định `5432`.
  - Test cũng phải chạy trên PostgreSQL (không dùng SQLite cho test) để các test về tranh chấp có ý nghĩa.

---

### ADR-002: Sử dụng UUIDv4 làm Khóa chính (Primary Key) cho toàn bộ CSDL

- **Ngày quyết định:** 26/10/2026
- **Trạng thái:** Đề xuất (Proposed)

#### 1. Bối cảnh (Context)
- Mặc định, Django sử dụng số nguyên tự tăng (Auto-increment BigInteger: 1, 2, 3...) làm khóa chính (`id`).
- Khi xây dựng hệ thống Helpdesk nội bộ với REST API:
  - Khóa số tự tăng dễ bị dò quét (ID Enumeration). Người dùng có thể thử lần lượt `/api/tickets/1/`, `/api/tickets/2/`… và suy ra tổng số ticket của công ty.
  - Cần đảm bảo tính độc lập và bảo mật định danh tài nguyên trên URL API.

#### 2. Quyết định (Decision)
- Toàn bộ các bảng trong ERD (`users`, `categories`, `tickets`, `ticket_history`, `assignment_history`, `comments`, `attachment_ticket`, `attachment_comment`) đều sử dụng **UUIDv4** làm khóa chính:
  ```python
  id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
  ```
- API trả và nhận `id` dưới dạng chuỗi UUID.

#### 3. Hệ quả (Consequences)
- **Ưu điểm (+):**
  - **Bảo mật nhiều lớp (defense in depth):** Lớp chính vẫn là phân quyền: Requester mở ticket ngoài phạm vi sẽ nhận `404`. UUID là lớp bổ sung, khiến việc đoán ID trên URL gần như không thể và không lộ tổng số bản ghi.
  - **Phân tán & Di động:** Cho phép sinh ID ngay tại tầng ứng dụng (application-level) trước khi ghi vào database, thuận tiện cho việc đồng bộ và di chuyển dữ liệu.
- **Đánh đổi / Hạn chế (-):**
  - UUID tốn dung lượng lưu trữ hơn khóa số nguyên (16 bytes so với 4 hoặc 8 bytes).
  - Chỉ mục (Index) B-Tree trên UUIDv4 phân mảnh nhiều hơn so với số nguyên tuần tự; với quy mô Helpdesk nội bộ 150–1.000 người, tác động này không đáng kể.
  - UUID khó đọc và khó nhắc tới khi trao đổi bằng lời ("ticket số mấy?"). MVP chưa có mã ticket thân thiện; nếu cần, có thể bổ sung cột mã riêng (ví dụ `TD-42`) sinh từ sequence ở phiên bản sau.

---

### ADR-003: Áp dụng kiến trúc Service-Selector Layer

- **Ngày quyết định:** 26/10/2026
- **Trạng thái:** Đề xuất (Proposed)

#### 1. Bối cảnh (Context)
- Dự án Django thông thường hay gặp hai vấn đề kinh điển:
  - **Fat Models:** Dồn quá nhiều business logic vào Model, khiến Model phình to hàng nghìn dòng, phụ thuộc chéo và khó viết unit test.
  - **Fat Views:** Viết toàn bộ logic truy vấn, validate và lưu trữ vào View/ViewSet, khiến logic bị trói chặt vào HTTP Request/Response, không thể tái sử dụng cho Celery worker, cron job hay CLI commands.
- TicketDesk có nhiều nghiệp vụ được gọi từ nhiều nơi. Ví dụ luật "mỗi IT Support chỉ giữ tối đa 1 ticket `PROCESSING`" được kiểm tra ở API claim, assign, reassign và resume.
- Cần một kiến trúc tách biệt rõ ràng trách nhiệm (Separation of Concerns) và tuân thủ nguyên lý Đơn trách nhiệm (Single Responsibility Principle).

#### 2. Quyết định (Decision)
- Áp dụng chuẩn **HackSoft Django Styleguide** (tách đọc và ghi theo tinh thần CQRS-lite):
  - **`services.py` (Command/Write):** Chỉ chứa logic nghiệp vụ ghi dữ liệu (tạo/sửa, chuyển trạng thái, ghi `ticket_history`/`assignment_history`, đưa email vào hàng đợi), bọc `@transaction.atomic`.
  - **`selectors.py` (Query/Read):** Chỉ chứa logic đọc/lọc dữ liệu (hàng đợi, danh sách theo vai trò, lịch sử gộp, tính `sla_due_at` và `is_overdue`), không gây tác dụng phụ.
  - **`models.py`:** Chỉ chứa schema cấu trúc bảng và ràng buộc dữ liệu toàn vẹn.
  - **`api/views.py` & `api/serializers.py`:** Chỉ làm nhiệm vụ điều phối HTTP (validate kiểu dữ liệu JSON, phân quyền, gọi service/selector và trả status code).

#### 3. Hệ quả (Consequences)
- **Ưu điểm (+):**
  - Mã nguồn trong sáng, module hóa cao, dễ đọc hiểu và dễ bảo trì.
  - Tái sử dụng nghiệp vụ: REST API, Celery Task và CLI script đều gọi chung một hàm trong `services.py` mà không phải lặp lại logic.
  - Unit test dễ viết và chạy nhanh vì chỉ cần test trực tiếp các hàm trong `services.py` / `selectors.py` mà không cần giả lập HTTP Request.
- **Đánh đổi / Hạn chế (-):**
  - Cần tạo nhiều file hơn so với dự án Django sơ cấp.
  - Đòi hỏi lập trình viên phải có kỷ luật kiến trúc: không được tiện tay gọi trực tiếp `Model.objects.create()` hay filter phức tạp ngay trong View.

---

### ADR-004: Thiết kế API theo Action-based State Machine thay vì Generic CRUD Status

- **Ngày quyết định:** 26/10/2026
- **Trạng thái:** Đề xuất (Proposed)

#### 1. Bối cảnh (Context)
- Vòng đời Ticket là một cỗ máy trạng thái (State Machine) gồm 7 trạng thái:

| Trạng thái | Ý nghĩa | Chuyển tiếp hợp lệ |
|---|---|---|
| `NEW` | Mới tạo, nằm trong hàng đợi chung, chưa có người nhận | → `PROCESSING` (nhận/gán), `REJECTED`, `CANCELLED` |
| `PROCESSING` | IT Support đang xử lý; mỗi IT Support giữ tối đa 1 ticket ở trạng thái này | → `SOLVED`, `REJECTED`, `CANCELLED` |
| `SOLVED` | Đã xử lý xong, chờ Requester xác nhận trong 48 giờ | → `CLOSED` (xác nhận hoặc tự động sau 48 giờ), `REOPEN` |
| `REOPEN` | Requester mở lại; giữ IT Support cũ, chờ người đó tiếp tục xử lý; không tính SLA | → `PROCESSING` (IT Support gọi `resume`), `CANCELLED` |
| `CLOSED` | Đã đóng, sự cố được xác nhận đã khắc phục | Kết thúc |
| `REJECTED` | IT từ chối, kèm lý do | Kết thúc |
| `CANCELLED` | Requester tự hủy | Kết thúc |

- Mỗi bước chuyển trạng thái đi kèm **điều kiện tiên quyết (pre-conditions)** và **tác dụng phụ (side-effects)** khác nhau:
  - Nhận xử lý (`claim`): kiểm tra IT Support chưa giữ ticket PROCESSING nào, khóa dòng chống nhận trùng, gán `assignee`.
  - Giải quyết (`solve`): IT Support trở nên rảnh; ghi chú giải pháp chưa được hỗ trợ; gửi email cho Requester (ADR-005).
  - Tiếp tục (`resume`): chỉ IT Support được gán; chỉ khi ticket đang `REOPEN` và IT Support không giữ ticket `PROCESSING` nào khác.
  - Mở lại (`reopen`): chỉ Requester, chỉ trong 48 giờ kể từ lần `SOLVED` gần nhất; giữ nguyên IT Support cũ; không tính SLA.
  - Từ chối (`reject`): bắt buộc nhập lý do; ticket `NEW` thì mọi IT Support/IT Manager từ chối được, ticket `PROCESSING` thì chỉ IT Support được gán hoặc IT Manager.
- Mọi lần đổi trạng thái đều ghi một dòng `ticket_history` trong cùng một transaction (trạng thái hiện tại là dòng `ticket_history` mới nhất).
- Nếu chỉ dùng một endpoint chung `PATCH /api/tickets/{id}/` với body `{"status": "..."}`, tầng View sẽ biến thành một khối `if-else` khổng lồ và rất dễ bị lọt lỗ hổng nghiệp vụ.

#### 2. Quyết định (Decision)
- Thiết kế các **Action-based Endpoints** tường minh, mỗi endpoint gọi một service riêng:
  - `POST /api/v1/tickets/{id}/claim/`: IT Support nhận ticket (`NEW` → `PROCESSING`).
  - `POST /api/v1/tickets/{id}/assign/`: IT Manager gán ticket (`NEW` → `PROCESSING`; ticket `REOPEN` chưa có người nhận cũng gán được).
  - `POST /api/v1/tickets/{id}/reassign/`: chuyển người thực hiện, ghi `assignment_history`.
  - `POST /api/v1/tickets/{id}/solve/`: `PROCESSING` → `SOLVED`.
  - `POST /api/v1/tickets/{id}/reject/`: `NEW`/`PROCESSING` → `REJECTED`.
  - `POST /api/v1/tickets/{id}/close/`: `SOLVED` → `CLOSED`.
  - `POST /api/v1/tickets/{id}/reopen/`: `SOLVED` → `REOPEN`.
  - `POST /api/v1/tickets/{id}/resume/`: `REOPEN` → `PROCESSING` (IT Support được gán tự chọn thời điểm).
  - `POST /api/v1/tickets/{id}/cancel/`: `NEW`/`PROCESSING`/`REOPEN` → `CANCELLED`.
- Một bước chuyển **không có endpoint**, do hệ thống tự thực hiện:
  - `SOLVED` → `CLOSED` sau 48 giờ: Celery Beat chạy task `auto_close_solved_tickets_task` mỗi 15 phút; vẫn chạy tay được bằng management command `auto_close_solved_tickets` (ADR-005).
- Endpoint `PATCH /api/tickets/{id}/` chỉ dùng để sửa nội dung ticket, không đổi được trạng thái:
  - Ticket `NEW`: Requester sửa `title`, `description`, `category_id`, `priority`; IT Manager sửa `priority`.
  - Ticket `PROCESSING`, `SOLVED`, `REOPEN`: IT Support được gán và IT Manager sửa `priority`.
  - Ticket đã kết thúc: không ai được sửa.

#### 3. Hệ quả (Consequences)
- **Ưu điểm (+):**
  - Bảo vệ tính toàn vẹn của State Machine: Mỗi endpoint có Serializer kiểm tra dữ liệu đầu vào riêng và Service riêng.
  - Quyền hạn (Permissions) được cấu hình độc lập và chặt chẽ cho từng hành động.
  - API mang tính tự mô tả nghiệp vụ (Self-descriptive / Domain-driven API).
- **Đánh đổi / Hạn chế (-):**
  - Số lượng endpoint trong tài liệu API Spec nhiều hơn (31 endpoints).
  - Phía Frontend cần gọi đúng URL action thay vì chỉ gửi trường `status`.
  - Ticket `REOPEN` không tính SLA và chỉ chuyển sang `PROCESSING` khi IT Support bấm "Tiếp tục xử lý", nên giao diện cần hiển thị rõ cho IT Support biết ticket nào đang chờ họ (tránh bị bỏ quên).

---

### ADR-005: Xử lý tác vụ nền và lịch tự động đóng ticket 48h bằng Celery + Redis

- **Ngày quyết định:** 26/10/2026
- **Trạng thái:** Đề xuất (Proposed)

#### 1. Bối cảnh (Context)
- Hệ thống có hai yêu cầu cần chạy ngoài luồng HTTP:
  1. **Gửi email thông báo** khi: tạo ticket, ticket được nhận/gán/chuyển người, có bình luận mới, ticket được giải quyết, bị từ chối, được mở lại, bị hủy, hoặc được đóng. Kết nối máy chủ SMTP thường mất 1–3 giây; gửi đồng bộ sẽ làm người dùng phải chờ, và nếu SMTP lỗi thì cả request bị lỗi theo.
  2. **Tự động đóng ticket:** ticket `SOLVED` quá 48 giờ (tính từ lần `SOLVED` gần nhất trong `ticket_history`) mà Requester không xác nhận hay mở lại thì chuyển sang `CLOSED`.
- Django chạy theo mô hình Request-Response đồng bộ, không tự chạy được tác vụ nền định kỳ.
- Cờ trễ hạn SLA (`is_overdue`) **không cần tác vụ nền**: giá trị này được tính khi đọc từ `created_at` và `priority` (ERD không lưu cột này), nên luôn chính xác tại thời điểm xem.

#### 2. Quyết định (Decision)
- Sử dụng **Celery** làm hàng đợi tác vụ (Distributed Task Queue) và **Redis 7** làm Message Broker và Result Backend.
- Danh sách tác vụ:

| Tác vụ | Loại | Mô tả |
|---|---|---|
| `send_ticket_created_email` | Celery Worker | Xác nhận với Requester ticket đã vào hàng đợi IT (US06). |
| `send_ticket_status_changed_email` | Celery Worker | Báo **bên còn lại** khi ticket đổi trạng thái: IT nhận / giải quyết / từ chối (kèm lý do) / tiếp tục thì báo Requester; Requester đóng / mở lại (kèm lý do) / hủy thì báo IT Support đang xử lý (US08, US09, US10, US18). |
| `send_ticket_assigned_email` | Celery Worker | Báo IT Support được gán / được chuyển ticket, kèm lý do khi chuyển. |
| `send_comment_notification_email` | Celery Worker | Báo bên còn lại khi có bình luận mới. |
| `send_password_reset_email` | Celery Worker | Gửi liên kết đặt lại mật khẩu (US04). |
| `export_tickets_excel_task` | Celery Worker | Xuất danh sách ticket ra file Excel (theo bộ lọc của trang danh sách khi gọi từ web). Request chờ tối đa 30 giây rồi trả file và xóa file; API còn báo qua `send_ticket_notification_email`. |
| `auto_close_solved_tickets_task` | Celery Beat (**15 phút/lần**) | Đóng các ticket `SOLVED` đã quá 48 giờ. |
| `flush_expired_tokens_task` | Celery Beat (**02:00 mỗi ngày**) | Xóa refresh token đã hết hạn và dòng blacklist của chúng (`flushexpiredtokens` của SimpleJWT). |

- Quy tắc cho các task gửi email:
  - Service chỉ đưa email vào hàng đợi **sau khi transaction commit thành công** (`transaction.on_commit`), tránh gửi email cho một thao tác đã bị rollback.
  - Task chỉ nhận id (`ticket_id`, `comment_id`, `user_id`), tự đọc dữ liệu mới nhất từ CSDL khi chạy.
  - Tự thử lại tối đa 3 lần khi gửi lỗi, mỗi lần cách nhau 60 giây (`default_retry_delay`).
- Quy tắc cho `auto_close_solved_tickets_task`:
  1. Lấy các ticket có trạng thái hiện tại là `SOLVED` và dòng `ticket_history` mới nhất có `update_status_at <= now() - 48 giờ`.
  2. Với từng ticket, mở transaction, khóa dòng bằng `select_for_update()` và **kiểm tra lại** `status` vẫn là `SOLVED`. Bước này tránh việc đóng nhầm ticket mà Requester vừa mở lại đúng lúc task đang chạy.
  3. Chuyển sang `CLOSED` bằng cách ghi một dòng `ticket_history`. Hiện chưa gửi email khi ticket được tự động đóng.
  4. Task **idempotent**: chạy lại nhiều lần hoặc chạy trùng cũng không đóng một ticket hai lần.
- Celery Beat dùng múi giờ `Asia/Ho_Chi_Minh`; Django bật `USE_TZ = True`, mọi thời điểm lưu trong CSDL theo UTC.

#### 3. Hệ quả (Consequences)
- **Ưu điểm (+):**
  - API phản hồi nhanh vì không phải chờ SMTP; lỗi gửi email không làm hỏng thao tác chính của người dùng.
  - Tự động hóa hoàn toàn quy tắc đóng ticket sau 48 giờ mà không cần can thiệp thủ công.
  - Dễ dàng mở rộng (scale) số lượng worker khi lượng người dùng tăng cao.
- **Đánh đổi / Hạn chế (-):**
  - Ticket có thể được đóng trễ tối đa khoảng 15 phút so với mốc 48 giờ. Vì vậy endpoint mở lại phải **tự kiểm tra mốc thời gian** (trả `409` khi đã quá 48 giờ), không dựa vào việc task đã chạy hay chưa.
  - Hạ tầng phức tạp hơn: Cần chạy thêm container Redis và 2 tiến trình chạy ngầm (`celery worker`, `celery beat`). Chỉ được chạy **một** tiến trình Beat để không sinh lịch trùng.
  - Cần cơ chế giám sát lỗi tác vụ nền (dự kiến tích hợp Sentry ở Tuần 11).

---

### ADR-006: Trao đổi trong Ticket bằng Comment Thread (HTTP/REST) thay vì WebSocket

- **Ngày quyết định:** 26/10/2026
- **Trạng thái:** Đề xuất (Proposed)

#### 1. Bối cảnh (Context)
- Người dùng (Requester) và kỹ thuật viên (IT Support) cần kênh trao đổi thông tin để làm rõ nội dung sự cố, gửi ảnh lỗi hoặc cập nhật tiến độ xử lý.
- Có hai giải pháp kỹ thuật:
  - Giải pháp 1: Xây dựng Live Chat thời gian thực (Real-time WebSocket qua Django Channels).
  - Giải pháp 2: Xây dựng luồng bình luận 2 chiều (Comment Thread) qua REST API thông thường.
- Đặc thù của nghiệp vụ Helpdesk nội bộ: Trao đổi trong ticket mang tính **bất đồng bộ** (Requester mô tả lỗi, IT Support đi kiểm tra phần cứng rồi 30 phút sau mới phản hồi), không cần độ trễ tức thời như ứng dụng chat trực tiếp (Slack, Messenger).

#### 2. Quyết định (Decision)
- Lựa chọn giải pháp **Comment Thread hai chiều qua HTTP REST API**:
  - `GET /api/tickets/{id}/comments/`: Lấy danh sách bình luận kèm tệp đính kèm.
  - `POST /api/tickets/{id}/comments/`: Đăng bình luận mới (kèm ảnh `.png`/`.jpg`, tối đa 5MB mỗi file).
- Ở phía Frontend, làm mới danh sách khi người dùng thao tác hoặc polling định kỳ (mỗi 30–60 giây) khi đang mở màn hình chi tiết ticket.

#### 3. Hệ quả (Consequences)
- **Ưu điểm (+):**
  - Kiến trúc hệ thống tinh gọn, ổn định: Không cần cài đặt Django Channels, ASGI server hay Redis Channel Layer ở giai đoạn MVP.
  - Tiết kiệm tài nguyên máy chủ. Phân quyền bình luận được kiểm tra trong từng request như các API khác: IT Support và IT Manager **xem** được mọi bình luận, còn quyền **gửi** bình luận chỉ dành cho người liên quan theo trạng thái ticket (mọi IT Support khi `NEW`; IT Support được gán và Requester khi đang xử lý; khóa khi ticket kết thúc).
  - Phù hợp với bản chất của hệ thống IT Ticketing.
- **Đánh đổi / Hạn chế (-):**
  - Không có thông báo tức thời khi đối phương đang gõ phím (typing indicator).
  - Có độ trễ hiển thị bình luận mới nếu không tải lại trang hoặc chưa tới chu kỳ polling (chấp nhận được đối với bài toán IT Helpdesk).

---

### ADR-007: Không xóa cứng dữ liệu (Soft delete bằng trạng thái)

- **Ngày quyết định:** 26/10/2026
- **Trạng thái:** Đề xuất (Proposed)

#### 1. Bối cảnh (Context)
- TicketDesk cần giữ lại toàn bộ lịch sử sự cố để thống kê hỏng hóc thiết bị, đánh giá hiệu suất IT Support và tra cứu lại cách xử lý.
- Xóa cứng (hard delete) một ticket, bình luận hay tài khoản sẽ làm mất dữ liệu thống kê, hoặc kéo theo xóa dây chuyền (`CASCADE`) các bảng liên quan như `ticket_history`, `assignment_history`, `comments`.
- Có hai cách làm soft delete phổ biến:
  - Thêm cột `is_deleted` / `deleted_at` vào mọi bảng và lọc ở mọi truy vấn.
  - Dùng chính trạng thái nghiệp vụ sẵn có để "kết thúc" bản ghi.

#### 2. Quyết định (Decision)
- **Không có API xóa** ticket, bình luận hay tài khoản. Bản ghi được "kết thúc" bằng trạng thái nghiệp vụ có sẵn trong ERD, không thêm cột `is_deleted`:

| Bảng | Cách "xóa mềm" |
|---|---|
| `tickets` | Chuyển sang trạng thái kết thúc: `CANCELLED` (Requester hủy), `REJECTED`, `CLOSED` |
| `users` | Vô hiệu hóa bằng `is_active = false`: không đăng nhập được, không còn trong danh sách gán ticket |
| `comments`, `attachment_ticket`, `attachment_comment` | Không xóa, không sửa; bị khóa ở chế độ chỉ đọc khi ticket kết thúc |
| `ticket_history`, `assignment_history` | Chỉ thêm mới (append-only), không sửa hay xóa |
| `categories` | Không xóa; đổi tên trong Django Admin nếu cần |

- Mọi khóa ngoại dùng `on_delete=models.PROTECT` để CSDL chặn mọi thao tác xóa vô tình.
- Trong Django Admin, tắt quyền xóa (`has_delete_permission` trả về `False`) cho các model trên.

#### 3. Hệ quả (Consequences)
- **Ưu điểm (+):**
  - Giữ trọn dữ liệu lịch sử cho thống kê và dashboard sau này.
  - Không cần thêm cột hay bộ lọc `is_deleted` ở mọi truy vấn, nên ERD và code đơn giản hơn, tránh lỗi quên lọc bản ghi đã xóa.
  - `PROTECT` giúp CSDL tự bảo vệ, kể cả khi thao tác ngoài API (Django shell, Admin).
- **Đánh đổi / Hạn chế (-):**
  - Dữ liệu chỉ tăng, không giảm; với quy mô nội bộ, dung lượng này không đáng kể trong vài năm đầu.
  - Danh mục không còn dùng sẽ vẫn hiện trong form tạo ticket. Nếu cần ẩn, phải bổ sung cột `is_active` cho `categories` ở phiên bản sau.
  - Không hỗ trợ yêu cầu "xóa vĩnh viễn dữ liệu cá nhân"; với hệ thống nội bộ, điều này chấp nhận được trong MVP.

---
*Tài liệu Architecture Decision Records (ADR) của dự án TicketDesk – thực tập kỹ thuật Rainscales Tech.*
