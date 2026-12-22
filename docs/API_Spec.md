# Đặc tả API – TicketDesk

Tài liệu đặc tả REST API của TicketDesk. Mỗi endpoint ghi rõ user story mà nó phục vụ, đối chiếu với `docs/UserStory.docx` và `docs/Acceptance_Criteria.md`.

## 1. Quy ước chung

| Hạng mục | Quy ước |
|---|---|
| Base URL | `/api/v1/` (hoặc `/api/` cho schema/docs) |
| Định dạng | JSON (`application/json`). Riêng các request có file đính kèm dùng `multipart/form-data`. |
| Xác thực | JWT. Gửi header `Authorization: Bearer <access_token>`. Mọi endpoint đều cần đăng nhập, trừ nhóm đăng ký, đăng nhập và quên mật khẩu. |
| Đặt tên | Danh từ số nhiều cho resource; HTTP method thể hiện hành động. Hành động nghiệp vụ không khớp CRUD (nhận, gán, từ chối…) dùng endpoint riêng dạng `POST /api/v1/tickets/{id}/<hành-động>/`. |
| Định danh | Mọi `id` là **UUIDv4** (ADR-002), ví dụ `"b7e2c1a4-5d3f-4e8a-9c21-6f0d8e4a1b52"`. Trong các kịch bản nghiệm thu, nhãn `TD-xx` chỉ dùng để gọi tên ticket cho dễ đọc, không phải trường dữ liệu. |
| Xóa dữ liệu | Không có API xóa ticket, bình luận hay tài khoản (`DELETE` trả về 405). Hệ thống chỉ đổi trạng thái (hủy, từ chối, vô hiệu hóa). |

**Vai trò** dùng trong cột "Quyền":

| Ký hiệu | Vai trò |
|---|---|
| `REQ` | Requester |
| `SUP` | IT Support |
| `MGR` | IT Manager |
| `Public` | Không cần đăng nhập |

**Trạng thái ticket:** `NEW`, `PROCESSING`, `SOLVED`, `REOPEN`, `CLOSED`, `REJECTED`, `CANCELLED`.

| Trạng thái | Ý nghĩa | Chuyển tiếp hợp lệ |
|---|---|---|
| `NEW` | Trong hàng đợi, chưa có người nhận | → `PROCESSING` (nhận/gán), `REJECTED`, `CANCELLED` |
| `PROCESSING` | Đang được xử lý | → `SOLVED`, `REJECTED`, `CANCELLED` |
| `SOLVED` | Đã xử lý xong, chờ Requester xác nhận | → `CLOSED` (xác nhận hoặc tự động sau 48 giờ), `REOPEN` |
| `REOPEN` | Requester mở lại, vẫn giữ IT Support cũ, chờ IT Support đó tiếp tục xử lý | → `PROCESSING` (IT Support được gán gọi `resume`), `CANCELLED` |
| `CLOSED`, `REJECTED`, `CANCELLED` | Đã kết thúc | Không chuyển tiếp |

**Quy tắc giới hạn công việc:** mỗi IT Support chỉ giữ **tối đa 1 ticket `PROCESSING` tại một thời điểm**. IT Support có thể xử lý nhiều ticket lần lượt theo thời gian, nhưng phải đưa ticket hiện tại sang `SOLVED` (hoặc chuyển cho người khác) rồi mới nhận được ticket tiếp theo. IT Support đang giữ một ticket `PROCESSING` được gọi là **đang bận**. Ticket `REOPEN` không tính vào giới hạn này.

**Chuyển `REOPEN` → `PROCESSING`:** do IT Support được gán **tự chọn thời điểm**, bằng endpoint `resume` (23a). Hệ thống không tự chuyển. Ticket vẫn ở `REOPEN` cho tới khi IT Support gọi `resume`, kể cả khi họ đang rảnh hoặc vừa xử lý xong ticket khác. Khi gọi `resume`, luật giới hạn công việc vẫn áp dụng: IT Support đang bận thì không tiếp tục được. Danh sách ticket đang chờ một IT Support: `GET /api/v1/tickets/?assignee=<id>&status=REOPEN`.

**SLA và cờ trễ hạn:** không lưu trong CSDL mà tính khi đọc. `sla_due_at = created_at + thời hạn SLA theo priority` (Urgent 8 giờ, High 24 giờ, Medium 48 giờ, Low 72 giờ). `is_overdue = true` khi ticket đang `NEW` hoặc `PROCESSING` và đã quá `sla_due_at`. Ticket `REOPEN` không tính SLA nên `is_overdue` luôn là `false`.

**Mốc 48 giờ sau khi xử lý xong:** tính từ lần chuyển sang `SOLVED` **gần nhất**, tức dòng `ticket_history` có `status = SOLVED` và `update_status_at` lớn nhất. Mốc này dùng cho việc mở lại (endpoint 23) và tự động đóng (ADR-005).

**Độ ưu tiên:** `LOW`, `MEDIUM`, `HIGH`, `URGENT`.

### 1.1. Phân trang

Các API trả về danh sách đều phân trang. Mặc định 20 bản ghi mỗi trang, chọn trang bằng `?page=2`.

```json
{
  "count": 57,
  "next": "/api/v1/tickets/?page=3",
  "previous": "/api/v1/tickets/?page=1",
  "results": [ ... ]
}
```

### 1.2. Định dạng lỗi

Các lỗi trả về tuân theo chuẩn HTTP status codes kết hợp format của Django REST Framework:

- **Lỗi nghiệp vụ & quyền hạn** (400, 403, 409):
```json
{ "detail": "You are already handling a PROCESSING ticket. Please resolve it before claiming a new one." }
```
  Thông báo lỗi hiện viết bằng tiếng Anh. Không có trường `code` riêng; client phân biệt lỗi bằng mã HTTP.
- **Lỗi kiểm tra dữ liệu đầu vào** (400 Bad Request):
```json
{
  "title": ["Title must be at least 5 characters long."],
  "category": ["Trường này là bắt buộc."]
}
```

### 1.3. Mã trạng thái HTTP

| Mã | Ý nghĩa |
|---|---|
| 200 | Thành công |
| 201 | Tạo mới thành công |
| 204 | Thành công, không có nội dung trả về |
| 400 | Dữ liệu gửi lên không hợp lệ (kể cả file đính kèm sai định dạng hoặc quá 5MB), hoặc thao tác không hợp lệ với trạng thái hiện tại theo các luật cũ (xem từng endpoint) |
| 401 | Chưa đăng nhập hoặc token không hợp lệ |
| 403 | Đã đăng nhập nhưng không đủ quyền |
| 404 | Không tìm thấy resource, hoặc resource nằm ngoài phạm vi được xem |
| 409 | Thao tác xung đột với trạng thái hiện tại của ticket |
| 429 | Vượt giới hạn gửi ticket (5 ticket/giờ, 20 ticket/ngày) |

### 1.4. File đính kèm

- Áp dụng cho cả file đính kèm của ticket và của bình luận. Hai loại file được lưu ở hai bảng riêng.
- Mỗi ticket / bình luận gửi kèm **một file** qua trường `attachment`.
- Chỉ nhận ảnh `.png`, `.jpg` hoặc `.jpeg`, tối đa **5MB**.
- Sai định dạng hoặc quá dung lượng đều trả về `400`, lỗi gắn với trường `attachment`, ví dụ `{ "attachment": ["File size must not exceed 5MB."] }`.

---

## 2. Danh sách endpoint

| # | Method | Endpoint | Mô tả | Quyền | User story |
|---|---|---|---|---|---|
| 1 | POST | `/api/v1/auth/register/` | Đăng ký tài khoản Requester bằng email công ty | Public | US01 |
| 2 | POST | `/api/v1/auth/token/` | Đăng nhập, lấy JWT access & refresh tokens | Public | US02 |
| 3 | POST | `/api/v1/auth/token/refresh/` | Làm mới access token | Public | US02 |
| 4 | POST | `/api/v1/auth/logout/` | Đăng xuất, đưa refresh token vào blacklist | Public (gửi refresh token) | US03 |
| 5 | GET | `/api/v1/auth/me/` | Thông tin người dùng đang đăng nhập (chưa triển khai) | REQ, SUP, MGR | US02 |
| 6 | POST | `/api/v1/auth/password/forgot/` | Gửi email đặt lại mật khẩu | Public | US04 |
| 7 | POST | `/api/v1/auth/password/reset/` | Đặt mật khẩu mới qua liên kết | Public | US04 |
| 8 | POST | `/api/v1/auth/password/change/` | Đổi mật khẩu | REQ, SUP, MGR | US05 |
| 9 | GET, POST, PUT, PATCH, DELETE | `/api/v1/categories/`, `/api/v1/categories/{id}/` | Danh mục ticket (đọc: mọi role; ghi: IT Manager) | REQ, SUP, MGR | US06, US11 |
| 10 | POST | `/api/v1/tickets/` | Tạo ticket | REQ | US06 |
| 11 | GET | `/api/v1/tickets/` | Danh sách ticket theo phạm vi vai trò (kèm lọc, tìm kiếm, sắp xếp) | REQ, SUP, MGR | US07 |
| 12 | GET | `/api/v1/tickets/queue/` | Hàng đợi chung (ticket NEW chưa có người nhận) | SUP, MGR | US11 |
| 13 | GET | `/api/v1/tickets/handled/` | Lịch sử ticket đã xử lý | SUP, MGR | US20, US21 |
| 14 | GET | `/api/v1/tickets/{id}/` | Chi tiết ticket | REQ, SUP, MGR | US07, US13 |
| 15 | GET | `/api/v1/tickets/{id}/history/` | Lịch sử thay đổi của ticket (chưa triển khai; lịch sử trạng thái có sẵn trong chi tiết ticket) | REQ, SUP, MGR | US07, US09, US19 |
| 16 | POST | `/api/v1/tickets/{id}/claim/` | IT Support tự nhận ticket | SUP | US12, US13 |
| 17 | POST | `/api/v1/tickets/{id}/assign/` | IT Manager gán ticket | MGR | US16 |
| 18 | POST | `/api/v1/tickets/{id}/reassign/` | Chuyển người thực hiện | SUP, MGR | US19 |
| 19 | PATCH, PUT | `/api/v1/tickets/{id}/` | Cập nhật ticket (Requester sửa nội dung, đổi ưu tiên) | REQ, SUP, MGR | US17, US23 |
| 20 | POST | `/api/v1/tickets/{id}/solve/` | Đánh dấu đã xử lý xong | SUP | US15 |
| 21 | POST | `/api/v1/tickets/{id}/reject/` | Từ chối ticket | SUP, MGR | US13, US18 |
| 22 | POST | `/api/v1/tickets/{id}/close/` | Requester xác nhận đóng | REQ | US08 |
| 23 | POST | `/api/v1/tickets/{id}/reopen/` | Requester mở lại ticket | REQ | US09 |
| 23a | POST | `/api/v1/tickets/{id}/resume/` | IT Support tiếp tục xử lý ticket được mở lại | SUP | US15 |
| 24 | POST | `/api/v1/tickets/{id}/cancel/` | Requester hủy ticket | REQ | US10 |
| 25 | GET | `/api/v1/comments/?ticket={id}` | Danh sách bình luận theo ticket | REQ, SUP, MGR | US14 |
| 26 | POST | `/api/v1/comments/` | Gửi bình luận (kèm field `ticket`) | REQ, SUP | US13, US14 |
| 27 | GET | `/api/v1/it-supports/` | Danh sách IT Support (kèm trạng thái bận/rảnh) | SUP, MGR | US16, US19, US22 |
| 28 | POST | `/api/v1/it-supports/` | Cấp vai trò IT Support cho tài khoản Requester | MGR | US22 |
| 29 | PATCH | `/api/v1/it-supports/{id}/` | Cập nhật thông tin IT Support | MGR | US22 |
| 30 | POST | `/api/v1/it-supports/{id}/deactivate/` | Vô hiệu hóa IT Support | MGR | US22 |

---

## 3. Đối tượng dữ liệu

### 3.1. Ticket

Đối tượng Ticket trong API phản ánh dữ liệu từ model `Ticket`, quan hệ và selectors:

**Chi tiết Ticket (`GET /api/v1/tickets/{id}/`):**
```json
{
  "id": "b7e2c1a4-5d3f-4e8a-9c21-6f0d8e4a1b52",
  "title": "Máy tính không vào được mạng",
  "description": "Từ sáng nay máy không nhận mạng LAN. Phòng Dev, bàn số 12.",
  "category": { "id": "8a3d5e21-4c6b-4f19-a2d7-1e5b9c0f3a64", "name": "Phần cứng/Mạng" },
  "priority": "HIGH",
  "status": "PROCESSING",
  "created_by": { "id": "5f8e2a1c-9b4d-4c7e-a3f6-1d0b8e5c2a97", "username": "an.nguyen", "role": "REQUESTER" },
  "assignee": { "id": "c3a9e6f1-7d2b-4e58-9a1c-4f6d0b3e8a25", "username": "binh.tran", "role": "IT_SUPPORT" },
  "note": null,
  "is_overdue": false,
  "sla_due_at": "2026-10-27T09:00:00+07:00",
  "resolved_at": null,
  "is_resolved_late": false,
  "created_at": "2026-10-26T09:00:00+07:00",
  "has_attachment": true,
  "attachments": [
    { "id": "6b1e9d3a-8c4f-4a72-9e15-3d7b0a2c6f48", "url": "/media/tickets/b7e2c1a4-5d3f-4e8a-9c21-6f0d8e4a1b52/loi.png", "size": 1048576 }
  ],
  "comments": [ ... ],
  "status_history": [
    { "id": "...", "status": "NEW", "update_status_at": "2026-10-26T09:00:00+07:00" },
    { "id": "...", "status": "PROCESSING", "update_status_at": "2026-10-26T09:30:00+07:00" }
  ]
}
```

*Lưu ý:* Trong danh sách ticket (`GET /api/v1/tickets/`) và trong phản hồi của các hành động (mục 4.4), đối tượng Ticket không bao gồm `description`, `note`, `comments`, `status_history` và `attachments` để tối ưu tải mạng, nhưng có trường `has_attachment` (boolean) để hiển thị icon đính kèm trên giao diện danh sách.

| Trường | Nguồn | Ghi chú |
|---|---|---|
| `created_by`, `assignee` | `tickets` | Gồm `id`, `username`, `role`. `assignee` là `null` khi ticket còn ở `NEW` |
| `note` | `tickets.note` | Ghi chú của lần đổi trạng thái gần nhất: ghi chú khi giải quyết (`SOLVED`), lý do từ chối (`REJECTED`) hoặc lý do mở lại (`REOPEN`). Có thể `null`. |
| `status` | `ticket_history` | Trạng thái mới nhất lấy từ bảng `ticket_history` |
| `is_overdue`, `sla_due_at` | Tính khi đọc | Không lưu trong CSDL (xem mục 1) |
| `resolved_at` | `ticket_history` | Thời điểm chuyển sang `SOLVED` gần nhất; `null` nếu chưa từng được giải quyết |
| `is_resolved_late` | Tính khi đọc | `true` khi `resolved_at` sau `sla_due_at` (ticket được xử lý xong nhưng trễ hạn SLA – US21 KB3) |
| `has_attachment` | `attachment_ticket` | `true` nếu ticket có ít nhất một file đính kèm |
| `attachments` | `attachment_ticket` | Danh sách tệp đính kèm (có trong chi tiết) |

### 3.2. Comment

```json
{
  "id": "0a7c3e9f-1d5b-4f82-a6c4-8e2b9d1f5a73",
  "ticket": "b7e2c1a4-5d3f-4e8a-9c21-6f0d8e4a1b52",
  "author": { "id": "5f8e2a1c-9b4d-4c7e-a3f6-1d0b8e5c2a97", "username": "an.nguyen", "role": "REQUESTER" },
  "content": "Mình gửi thêm ảnh lỗi.",
  "attachments": [
    { "id": "2d8a5c1f-6e3b-4d97-a0c2-5f1e8b4d9a36", "url": "/media/comments/0a7c3e9f-1d5b-4f82-a6c4-8e2b9d1f5a73/loi2.jpg", "size": 524288 }
  ],
  "comment_at": "2026-10-26T10:05:00+07:00"
}
```

### 3.3. Bản ghi lịch sử ticket

> **Chưa triển khai** (endpoint 15). Hiện tại chi tiết ticket có sẵn `status_history` (các dòng `ticket_history`); lịch sử chuyển người (`assignment_history`) chưa có API đọc.

Lịch sử của một ticket gộp từ hai bảng và sắp xếp theo thời gian:

| `type` | Bảng nguồn | Ghi khi nào |
|---|---|---|
| `STATUS` | `ticket_history` (`status`, `update_status_at`) | Mỗi lần đổi trạng thái, kể cả lúc tạo (`NEW`) và tự động đóng |
| `ASSIGNMENT` | `assignment_history` (`sent_by`, `received_by`, `reason`, `assigned_at`) | Mỗi lần chuyển ticket từ IT Support này sang IT Support khác (endpoint 18) |

```json
[
  { "type": "STATUS", "status": "NEW", "at": "2026-10-26T09:00:00+07:00" },
  { "type": "STATUS", "status": "PROCESSING", "at": "2026-10-26T09:30:00+07:00" },
  {
    "type": "ASSIGNMENT",
    "sent_by": { "id": "c3a9e6f1-7d2b-4e58-9a1c-4f6d0b3e8a25", "username": "binh.tran" },
    "received_by": { "id": "e1d4b8a2-6c9f-4a37-b5e0-3a7c2d9f1b64", "username": "cuc.le" },
    "reason": "Lỗi mạng, cần người chuyên mạng",
    "at": "2026-10-26T10:00:00+07:00"
  },
  { "type": "STATUS", "status": "SOLVED", "at": "2026-10-26T15:00:00+07:00" }
]
```

Đổi độ ưu tiên và sửa nội dung ticket không được ghi lịch sử, vì ERD chưa có bảng cho việc này.

---

## 4. Chi tiết endpoint

### 4.1. Xác thực và tài khoản

#### 1. `POST /api/v1/auth/register/` – Đăng ký (US01)

Public, không cần token.

**Request body**

```json
{
  "username": "an.nguyen",
  "email": "an.nguyen@rainscales.com",
  "password": "Matkhau123",
  "password_confirm": "Matkhau123"
}
```

**201 Created**: trả về thông tin tài khoản. Tài khoản tự đăng ký luôn mang vai trò `REQUESTER` (trường `role` gửi lên bị bỏ qua). Email được lưu dạng chữ thường.

```json
{ "id": "5f8e2a1c-9b4d-4c7e-a3f6-1d0b8e5c2a97", "username": "an.nguyen", "email": "an.nguyen@rainscales.com", "role": "REQUESTER" }
```

**Quy tắc**
- Email phải thuộc tên miền công ty, cấu hình bằng `COMPANY_EMAIL_DOMAIN` (mặc định `rainscales.com`).
- Email và username không được trùng (không phân biệt hoa thường). Database có ràng buộc `user_email_unique_ci` để chặn cả trường hợp hai request đăng ký cùng lúc.
- Mật khẩu chạy qua các validator của Django: tối thiểu 8 ký tự, không quá giống username/email, không thuộc danh sách mật khẩu phổ biến, không toàn số, **phải có cả chữ và số** (`apps.users.validators.LetterAndDigitPasswordValidator`).

**Lỗi** (400, lỗi gắn với từng trường)

| Trường | Khi nào |
|---|---|
| `email` | Không thuộc tên miền công ty, hoặc đã được sử dụng |
| `username` | Đã được sử dụng, hoặc chứa ký tự không hợp lệ |
| `password` | Không đạt quy tắc mật khẩu |
| `password_confirm` | Không khớp với `password` |

Ví dụ: `{ "email": ["This email is already in use."] }`

#### 2. `POST /api/v1/auth/token/` – Đăng nhập (US02)

Dùng `TokenObtainPairView` của SimpleJWT.

**Request body**

```json
{ "username": "an.nguyen", "password": "Matkhau123" }
```

**200 OK**

```json
{
  "access": "<access_token>",
  "refresh": "<refresh_token>"
}
```

Phản hồi chưa kèm thông tin `user`/`role` (endpoint 5 `me` chưa triển khai). Access token sống 60 phút, refresh token 7 ngày. Mỗi lần làm mới (endpoint 3), refresh token cũ bị đưa vào blacklist (`BLACKLIST_AFTER_ROTATION`).

**Lỗi**

| Mã | Khi nào |
|---|---|
| 401 | Sai tên đăng nhập hoặc mật khẩu, **hoặc** tài khoản đã bị vô hiệu hóa. Cả hai trường hợp dùng chung thông báo của SimpleJWT: `"No active account found with the given credentials"`. |

#### 3. `POST /api/v1/auth/token/refresh/` – Làm mới access token (US02)

- **Request:** `{ "refresh": "<refresh_token>" }`
- **200 OK:** `{ "access": "<access_token>", "refresh": "<refresh_token mới>" }` (bật `ROTATE_REFRESH_TOKENS`).
- **Lỗi:** `401` khi refresh token hết hạn hoặc không hợp lệ.

#### 4. `POST /api/v1/auth/logout/` – Đăng xuất (US03)

Dùng `TokenBlacklistView` của SimpleJWT (app `rest_framework_simplejwt.token_blacklist`).

- **Request:** `{ "refresh": "<refresh_token>" }`
- **200 OK:** `{}`. Refresh token bị đưa vào blacklist ở phía máy chủ, không dùng để lấy access token mới được nữa.
- **Lỗi:** `401` khi refresh token không hợp lệ, đã hết hạn hoặc đã bị blacklist (đăng xuất lần hai).
- **Lưu ý:** JWT không lưu trạng thái, nên **access token đã cấp vẫn dùng được tới khi hết hạn** (60 phút). Giao diện phải xóa cả hai token khi đăng xuất. Nếu cần chặn nhanh hơn, giảm `ACCESS_TOKEN_LIFETIME`.
- **Dọn dữ liệu:** Celery Beat chạy `flush_expired_tokens_task` lúc 02:00 mỗi ngày (lệnh `flushexpiredtokens` của SimpleJWT), xóa các refresh token đã hết hạn cùng dòng blacklist của chúng. Token còn hạn, kể cả token đã bị blacklist, được giữ nguyên.

#### 5. `GET /api/v1/auth/me/` – Người dùng hiện tại (US02) – *chưa triển khai*

**200 OK**

```json
{ "id": "5f8e2a1c-9b4d-4c7e-a3f6-1d0b8e5c2a97", "username": "an.nguyen", "email": "an.nguyen@rainscales.com", "role": "REQUESTER" }
```

#### 6. `POST /api/v1/auth/password/forgot/` – Quên mật khẩu (US04)

Không cần đăng nhập.

- **Request:** `{ "email": "an.nguyen@rainscales.com" }`
- **200 OK:** luôn trả về cùng một thông báo, dù email có tồn tại hay không, để không lộ tài khoản nào có trong hệ thống.

```json
{ "detail": "If an account with that email exists, a password reset link has been sent." }
```

- Email chỉ được gửi khi email thuộc một tài khoản **đang hoạt động** (không phân biệt hoa thường). Email gửi nền qua Celery, trong `transaction.on_commit`.
- Mỗi địa chỉ email nhận **tối đa 3 email đặt lại mật khẩu mỗi giờ** (`PASSWORD_RESET_EMAIL_LIMIT_PER_HOUR`, đếm bằng cache). Vượt giới hạn vẫn trả 200 với cùng thông báo, chỉ là không gửi thêm.
- Liên kết trong email có dạng `{SITE_URL}/accounts/reset/<uid>/<token>/` và mở **trang web** đặt mật khẩu mới. Liên kết hết hạn sau **1 giờ** (`PASSWORD_RESET_TIMEOUT`) và chỉ dùng được một lần.
- **Lỗi:** `400` khi `email` sai định dạng: `{ "email": ["Enter a valid email address."] }`.

#### 7. `POST /api/v1/auth/password/reset/` – Đặt mật khẩu mới (US04)

Không cần đăng nhập. Dành cho client không dùng trang web; `uid` và `token` lấy từ liên kết trong email.

**Request body**

```json
{ "uid": "<uid>", "token": "<token>", "new_password": "Matkhaumoi456", "new_password_confirm": "Matkhaumoi456" }
```

**200 OK:** `{ "detail": "Password has been reset successfully." }`. Mọi refresh token đã cấp cho tài khoản bị đưa vào blacklist (giống endpoint 8).

**Lỗi** (400)

| Khi nào | Phản hồi |
|---|---|
| Liên kết sai, hết hạn hoặc đã dùng | `{ "detail": "This password reset link is invalid, expired or has already been used." }` |
| Mật khẩu mới không đạt quy tắc | `{ "new_password": ["..."] }` |
| Mật khẩu xác nhận không khớp | `{ "new_password_confirm": ["Passwords do not match."] }` |

**Token được kiểm tra thế nào:** token do `PasswordResetTokenGenerator` của Django tạo, là chữ ký HMAC-SHA256 bằng `SECRET_KEY` trên id, mật khẩu đã băm, lần đăng nhập cuối, email và thời điểm tạo. Máy chủ không lưu token. Sau khi đổi mật khẩu, chữ ký cũ không còn khớp nên liên kết tự mất hiệu lực. Việc đổi mật khẩu khóa dòng user (`select_for_update`), để hai request dùng cùng một liên kết không thể cùng thành công.

#### 8. `POST /api/v1/auth/password/change/` – Đổi mật khẩu (US05)

Cần đăng nhập.

**Request body**

```json
{ "current_password": "Matkhau123", "new_password": "Matkhaumoi456", "new_password_confirm": "Matkhaumoi456" }
```

**200 OK:** `{ "detail": "Password changed successfully." }`. Mọi refresh token đã cấp cho tài khoản bị đưa vào blacklist, nên các thiết bị khác phải đăng nhập lại.

**Lỗi** (400, lỗi gắn với từng trường)

| Trường | Khi nào |
|---|---|
| `current_password` | Sai mật khẩu hiện tại |
| `new_password_confirm` | Không khớp với `new_password` |
| `new_password` | Trùng mật khẩu hiện tại, hoặc không đạt quy tắc mật khẩu (như endpoint 1) |

`401` khi chưa đăng nhập.

### 4.2. Danh mục

#### 9. `GET /api/v1/categories/`, `POST /api/v1/categories/` – Danh mục (US06, US11)

- **GET:** Trả về danh sách danh mục (cho phép mọi người dùng đã đăng nhập xem).
- **POST / PUT / DELETE:** IT Manager có quyền thêm, cập nhật hoặc xóa danh mục qua API.

**200 OK (GET)**

```json
[
  { "id": "1c9f4e7a-2b8d-4a63-b5e1-7d0c3f9a2e18", "name": "Phần mềm/Hệ điều hành" },
  { "id": "8a3d5e21-4c6b-4f19-a2d7-1e5b9c0f3a64", "name": "Phần cứng/Mạng" },
  { "id": "4e6a2d9c-7f1b-4c85-8e3a-0b5d1f7c9a26", "name": "Tài khoản/VPN" },
  { "id": "9d2b7f4e-3a6c-4e1d-b8f5-2c7a0e9d4b31", "name": "Thiết bị ngoại vi" }
]
```

### 4.3. Ticket

#### 10. `POST /api/v1/tickets/` – Tạo ticket (US06)

**Request** (`multipart/form-data`)

| Trường | Kiểu | Bắt buộc | Ghi chú |
|---|---|---|---|
| `title` | string | Có | Độ dài từ 5 đến 200 ký tự |
| `category` | uuid | Có | ID của danh mục |
| `priority` | string | Có | `LOW`, `MEDIUM`, `HIGH`, `URGENT` (mức đề xuất) |
| `description` | string | Có | Mô tả sự cố |
| `attachment` | file | Không | Một ảnh `.png`, `.jpg` hoặc `.jpeg`, tối đa 5MB |

**201 Created**: ticket được tạo ở trạng thái `NEW`, chưa có người nhận; ghi dòng `ticket_history` đầu tiên (`NEW`). Phản hồi chỉ gồm các trường đã gửi:

```json
{
  "id": "b7e2c1a4-5d3f-4e8a-9c21-6f0d8e4a1b52",
  "title": "Máy tính không vào được mạng",
  "description": "Từ sáng nay máy không nhận mạng LAN.",
  "priority": "HIGH",
  "category": "8a3d5e21-4c6b-4f19-a2d7-1e5b9c0f3a64"
}
```

Email xác nhận tạo ticket cho Requester (US06 KB1) **chưa được triển khai**.

**Lỗi**

| Mã | Khi nào |
|---|---|
| 400 | Thiếu trường bắt buộc (`title`, `description`, `category`), tiêu đề dưới 5 hoặc trên 200 ký tự, file sai định dạng hoặc quá 5MB |
| 429 | Vượt 5 ticket/giờ hoặc 20 ticket/ngày. Ví dụ `{ "detail": "You have exceeded the limit of 5 tickets per hour." }`, kèm header `Retry-After` (giây). Chỉ áp dụng cho Requester. |

#### 11. `GET /api/v1/tickets/` – Danh sách ticket (US07)

Phạm vi trả về tùy theo vai trò:

| Vai trò | Thấy những ticket nào |
|---|---|
| Requester | Ticket do mình tạo |
| IT Support | Tất cả ticket |
| IT Manager | Tất cả ticket |

IT Support và IT Manager dùng thêm tham số `assignee` (UUID của IT Support) để lọc theo người xử lý.

**Query params**

| Tham số | Ví dụ | Ghi chú |
|---|---|---|
| `status` | `PROCESSING` | Lọc theo trạng thái **hiện tại** (dòng `ticket_history` mới nhất) |
| `priority` | `HIGH` | Lọc theo độ ưu tiên |
| `category` | `8a3d5e21-4c6b-4f19-a2d7-1e5b9c0f3a64` | Lọc theo danh mục (id) |
| `assignee` | `c3a9e6f1-7d2b-4e58-9a1c-4f6d0b3e8a25` | Lọc theo người xử lý (id) |
| `created_by` | `5f8e2a1c-9b4d-4c7e-a3f6-1d0b8e5c2a97` | Lọc theo người tạo (id) |
| `created_by_username` | `an.nguyen` | Lọc theo tên người tạo (không phân biệt hoa thường) |
| `created_at__gte`, `created_at__lte` | `2026-10-01T00:00:00` | Khoảng thời gian tạo |
| `search` | `mạng` | Tìm trong tiêu đề và mô tả |
| `ordering` | `-created_at` | Sắp xếp theo `created_at` hoặc `priority`. Mặc định `-created_at`. `priority` được sắp theo mức độ (`LOW` < `MEDIUM` < `HIGH` < `URGENT`); dùng `-priority` để `URGENT` lên đầu |
| `page` | `2` | Phân trang |

**200 OK**: danh sách Ticket có phân trang (mục 1.1).

#### 12. `GET /api/v1/tickets/queue/` – Hàng đợi chung (US11)

- Trả về các ticket đang ở trạng thái `NEW` và chưa có người nhận (ticket đã bị hủy/từ chối hoặc đã có người nhận không còn trong hàng đợi).
- Sắp xếp cố định theo độ ưu tiên (`URGENT` → `LOW`); cùng độ ưu tiên thì ticket tạo trước đứng trước (FIFO). Tham số `ordering` không áp dụng.
- Ticket trễ hạn có `is_overdue: true`.
- **Query params:** `priority`, `category`, `search`, `page`.
- **Lỗi:** `403` khi Requester truy cập.

#### 13. `GET /api/v1/tickets/handled/` – Lịch sử ticket đã xử lý (US20, US21)

- Trả về các ticket có trạng thái hiện tại là `SOLVED`, `CLOSED` hoặc `REJECTED`, mới tạo trước.
- IT Support chỉ thấy ticket do mình xử lý (`assignee` là mình). IT Manager thấy ticket của tất cả IT Support.
- Mỗi ticket có `assignee` (người xử lý), `resolved_at` (thời điểm giải quyết) và `is_resolved_late` (giải quyết trễ hạn SLA).
- **Query params:**
  - `assignee` (chỉ IT Manager dùng được; IT Support gửi tham số này sẽ bị bỏ qua)
  - `status`, `category`, `priority`
  - `created_at__gte`, `created_at__lte` (khoảng thời gian tạo)
  - `page`
- **Lỗi:** `403` khi Requester truy cập.

#### 14. `GET /api/v1/tickets/{id}/` – Chi tiết ticket (US07, US13)

**200 OK**: đối tượng Ticket.

Quyền xem:
- Requester chỉ xem được ticket của mình.
- IT Support và IT Manager xem được mọi ticket. Với ticket không được gán cho mình, IT Support chỉ xem, không thao tác hay bình luận được (biên bản mục 9: "các IT Support khác chỉ có quyền xem").
- Phạm vi của các API danh sách (11, 12, 13) vẫn giữ như mô tả ở từng endpoint.

**Lỗi:** `404 not_found` khi ticket không tồn tại, hoặc khi Requester mở ticket của người khác. Với Requester, hệ thống trả 404 thay cho 403 để không lộ việc ticket có tồn tại. IT Support và IT Manager luôn xem được mọi ticket nên không gặp trường hợp này.

#### 15. `GET /api/v1/tickets/{id}/history/` – Lịch sử thay đổi (US07, US09, US19) – *chưa triển khai*

**200 OK**: danh sách lịch sử gộp (mục 3.3), sắp xếp theo thời gian tăng dần, không phân trang. Quyền xem giống endpoint 14.

### 4.4. Hành động trên ticket

Mọi hành động đều trả về đối tượng Ticket dạng danh sách (mục 3.1) sau khi cập nhật (**200 OK**). Hành động nào đổi trạng thái thì ghi một dòng `ticket_history`, trong cùng một transaction.

**Email thông báo** (gửi nền qua Celery, gọi trong `transaction.on_commit`, retry tối đa 3 lần):

| Hành động | Người nhận | Nội dung |
|---|---|---|
| `claim`, `solve`, `reject`, `close`, `reopen`, `resume`, `cancel` | Requester tạo ticket | Trạng thái mới |
| `assign`, `reassign` | IT Support được gán | Ticket được gán (kèm lý do khi chuyển) |

Hạn chế hiện tại: khi `close`, `reopen`, `cancel`, tài liệu nghiệm thu yêu cầu báo cho IT Support đang xử lý, nhưng email đang gửi cho Requester; email `reject` chưa kèm lý do từ chối.

Mã lỗi: các luật được bổ sung trong Tuần 07 (IT Support đang bận, quá 48 giờ, khóa bình luận...) trả về **409**; các luật trạng thái có từ trước (ticket không ở đúng trạng thái, đã có người nhận...) vẫn trả về **400**. Bảng lỗi của từng endpoint ghi đúng mã hiện tại.

#### 16. `POST /api/v1/tickets/{id}/claim/` – Nhận ticket (US12, US13)

- **Request:** không có body.
- **Kết quả:** `assignee` là IT Support đang gọi API, `status` chuyển `NEW` → `PROCESSING`, ticket rời hàng đợi. Requester nhận email.
- **Xử lý tranh chấp:** khi nhiều người cùng nhận một ticket, hệ thống khóa bản ghi (`select_for_update`) nên chỉ request đến trước thành công.

| Mã | Khi nào |
|---|---|
| 400 | Ticket đã có người nhận (`"Ticket has been assigned."`) |
| 400 | Ticket không ở trạng thái `NEW` |
| 403 | Người gọi không phải IT Support |
| 409 | IT Support đang giữ một ticket `PROCESSING` khác; cần xử lý xong ticket đó trước |

#### 17. `POST /api/v1/tickets/{id}/assign/` – Gán ticket (US16)

- **Request:** `{ "support_id": "c3a9e6f1-7d2b-4e58-9a1c-4f6d0b3e8a25" }`.
- **Kết quả:** `status` chuyển `NEW` → `PROCESSING`; ghi một dòng `assignment_history` (`sent_by` là IT Manager, `reason` là `"Initial assignment by Manager."`).
  - Cũng gán được ticket `REOPEN` chưa có người nhận: nếu IT Support được chọn đang rảnh thì ticket sang `PROCESSING`, nếu đang bận thì ticket giữ `REOPEN` (họ gọi `resume` sau).
- Danh sách người để chọn lấy từ `GET /api/v1/it-supports/?is_active=true&available=true`, chỉ gồm IT Support không đang giữ ticket `PROCESSING`.

| Mã | Khi nào |
|---|---|
| 400 | Thiếu `support_id` |
| 400 | Ticket đã có người xử lý (dùng endpoint `reassign`), hoặc ticket không ở `NEW`/`REOPEN` |
| 403 | Người gọi không phải IT Manager |
| 404 | `support_id` không phải IT Support đang hoạt động (không tồn tại, sai định dạng, không phải IT Support hoặc đã bị vô hiệu hóa) |
| 409 | Ticket `NEW` mà người được chọn đang giữ một ticket `PROCESSING` khác |

#### 18. `POST /api/v1/tickets/{id}/reassign/` – Chuyển người thực hiện (US19)

- **Request:** `{ "received_by": "e1d4b8a2-6c9f-4a37-b5e0-3a7c2d9f1b64", "reason": "Lỗi mạng, cần người chuyên mạng" }` (chấp nhận cả `assignee_id`). `reason` **bắt buộc** đối với cả IT Support và IT Manager để đảm bảo tính minh bạch bàn giao.
- **Quyền:** IT Support chuyển được ticket đang được gán cho mình; IT Manager chuyển được mọi ticket `PROCESSING` hoặc `REOPEN`.
- **Kết quả:**
  - Đổi `assignee` và ghi một dòng `assignment_history`: `sent_by` là **người thực hiện chuyển** (IT Support đang giữ ticket, hoặc IT Manager nếu Manager chuyển), `received_by` là IT Support mới, `reason` là lý do chuyển, `assigned_at` là thời điểm chuyển.
  - Ticket `PROCESSING` giữ nguyên trạng thái.
  - Ticket `REOPEN` giữ nguyên trạng thái; người nhận gọi `resume` (23a) khi sẵn sàng.
  - IT Support mới nhận email.

| Mã | Khi nào |
|---|---|
| 400 | Thiếu `received_by`, bỏ trống lý do, người nhận trùng người đang xử lý, ticket chưa có người nhận, hoặc ticket đã `CLOSED`/`REJECTED`/`CANCELLED` |
| 403 | Người gọi là Requester, hoặc IT Support chuyển ticket không được gán cho mình |
| 404 | Người nhận không phải IT Support đang hoạt động |
| 409 | Ticket đang `PROCESSING` mà người nhận đang giữ một ticket `PROCESSING` khác |
| 409 | Ticket đã có người nhận nhưng không ở trạng thái `PROCESSING` hoặc `REOPEN` (ví dụ `SOLVED`) |

#### 19. `PATCH /api/v1/tickets/{id}/` – Cập nhật ticket (US17, US23)

- **Request:** chỉ gửi các trường cần sửa. Endpoint này không đổi được trạng thái (ADR-004). Quyền sửa tùy theo trạng thái ticket:

| Trạng thái ticket | Vai trò | Trường được sửa |
|---|---|---|
| `NEW` | Requester tạo ticket | `title`, `description`, `category`, `priority` |
| `NEW` | IT Manager | `priority` |
| `PROCESSING`, `SOLVED`, `REOPEN` | IT Support đang được gán | `priority` |
| `PROCESSING`, `SOLVED`, `REOPEN` | IT Manager | `priority` |
| `CLOSED`, `REJECTED`, `CANCELLED` | Không ai | |

Ví dụ Requester sửa ticket còn ở `NEW`:

```json
{
  "title": "Camera phòng họp tầng 3 mất tín hiệu sau khi cập nhật",
  "description": "Đã thử cắm lại nguồn nhưng đèn vẫn báo đỏ, cần IT kiểm tra lại cổng switch.",
  "category": "8a3d5e21-4c6b-4f19-a2d7-1e5b9c0f3a64",
  "priority": "HIGH"
}
```

Ví dụ IT Support hoặc IT Manager đổi độ ưu tiên:

```json
{ "priority": "URGENT" }
```

- **Kết quả:** **200 OK**, phản hồi gồm `id`, `title`, `description`, `priority`, `category` (giống endpoint 10). Đổi `priority` thì `sla_due_at` và `is_overdue` thay đổi theo, vì hai trường này được tính khi đọc (xem lại bằng endpoint 14).
- Danh sách trường gửi lên được kiểm tra **trước** khi validate dữ liệu, nên gửi trường không được phép sẽ nhận 403 ngay.

| Mã | `code` | Khi nào |
|---|---|---|
| 400 | `validation_error` | Tiêu đề dưới 5 hoặc trên 200 ký tự, mô tả trống, danh mục không tồn tại, hoặc giá trị `priority` không hợp lệ |
| 403 | `field_not_allowed` | Gửi trường không thuộc quyền (ví dụ IT Support gửi `title`, hoặc gửi `status`) |
| 403 | `not_assignee` | IT Support đổi ưu tiên của ticket không được gán cho mình |
| 404 | `not_found` | Requester sửa ticket không phải của mình |
| 409 | `ticket_not_editable` | Requester sửa ticket đã rời trạng thái `NEW` |
| 409 | `ticket_finished` | Ticket đã `CLOSED`, `REJECTED` hoặc `CANCELLED` |

#### 20. `POST /api/v1/tickets/{id}/solve/` – Đánh dấu đã xử lý xong (US15)

- **Request:** không có body (ghi chú giải pháp `note` chưa được hỗ trợ; nếu gửi sẽ bị bỏ qua).
- **Kết quả:** `status` chuyển `PROCESSING` → `SOLVED`. Requester có 48 giờ để xác nhận hoặc mở lại. Ticket `REOPEN` khác của IT Support này **không** tự chuyển sang `PROCESSING`.
- IT Support không có API nào để tự chuyển ticket sang `CLOSED` (endpoint 22 chỉ cho Requester).

| Mã | Khi nào |
|---|---|
| 400 | Ticket không ở trạng thái `PROCESSING`, hoặc người gọi không phải IT Support được gán |
| 403 | Người gọi không phải IT Support (Requester, IT Manager) |

#### 21. `POST /api/v1/tickets/{id}/reject/` – Từ chối ticket (US13, US18)

- **Request:** `{ "reason": "Thiết bị cá nhân không thuộc diện hỗ trợ" }`. Lý do là bắt buộc; ticket trùng lặp dùng lý do `"Duplicate"`.
- **Quyền:**
  - Ticket `NEW`: mọi IT Support và IT Manager.
  - Ticket `PROCESSING`: IT Support đang được gán, hoặc IT Manager.
- **Kết quả:** `status` chuyển sang `REJECTED`, lý do được lưu vào `tickets.note` dạng `"[REJECTED by <username>]: <lý do>"`.

| Mã | Khi nào |
|---|---|
| 400 | Bỏ trống lý do, hoặc ticket không ở trạng thái `NEW`/`PROCESSING` |
| 403 | Người gọi là Requester, hoặc IT Support từ chối ticket `PROCESSING` không được gán cho mình |

#### 22. `POST /api/v1/tickets/{id}/close/` – Xác nhận đóng (US08)

- **Request:** không có body.
- **Kết quả:** `status` chuyển `SOLVED` → `CLOSED`.

| Mã | Khi nào |
|---|---|
| 400 | Ticket không ở trạng thái `SOLVED` |
| 403 | Người gọi không phải Requester |
| 404 | Ticket không phải của Requester đang gọi API |

> **Tự động đóng:** không có endpoint cho việc này. Celery Beat chạy task `auto_close_solved_tickets_task` mỗi 15 phút; vẫn có thể chạy tay bằng `python manage.py auto_close_solved_tickets`. Tác vụ này chuyển các ticket `SOLVED` đã quá 48 giờ (tính từ lần `SOLVED` gần nhất) sang `CLOSED`. Xem ADR-005.

#### 23. `POST /api/v1/tickets/{id}/reopen/` – Mở lại ticket (US09)

- **Request:** `{ "reason": "Mạng vẫn chập chờn" }`. Trường `reason` là **bắt buộc** và được lưu vào `tickets.note` dạng `"[REOPENED by <username>]: <lý do>"`.
- **Kết quả:** `status` chuyển `SOLVED` → `REOPEN`, giữ nguyên `assignee` là IT Support đã xử lý trước đó.
  - Ticket ở lại `REOPEN` cho tới khi IT Support gọi `resume` (23a).
- Ticket `REOPEN` không tính SLA: `is_overdue` luôn là `false` và ticket không bị tự động đóng. Requester vẫn hủy được ticket `REOPEN` (endpoint 24).

| Mã | Khi nào |
|---|---|
| 400 | Bỏ trống lý do mở lại (`reason`), hoặc ticket không ở trạng thái `SOLVED` |
| 403 | Người gọi không phải Requester |
| 404 | Ticket không phải của Requester đang gọi API |
| 409 | Đã quá 48 giờ kể từ lần `SOLVED` gần nhất |

#### 23a. `POST /api/v1/tickets/{id}/resume/` – Tiếp tục xử lý ticket được mở lại (US15)

- **Request:** không có body.
- **Quyền:** chỉ IT Support đang được gán ticket.
- **Kết quả:** `status` chuyển `REOPEN` → `PROCESSING`, ghi `ticket_history`.

| Mã | Khi nào |
|---|---|
| 400 | Ticket chưa có người được gán (dùng `assign`) |
| 403 | Người gọi không phải IT Support (Requester, IT Manager), hoặc là IT Support nhưng không được gán ticket này |
| 409 | Ticket không ở trạng thái `REOPEN`, hoặc IT Support đang giữ một ticket `PROCESSING` khác |

#### 24. `POST /api/v1/tickets/{id}/cancel/` – Hủy ticket (US10)

- **Request:** không có body.
- **Kết quả:** `status` chuyển `NEW`, `PROCESSING` hoặc `REOPEN` → `CANCELLED`. Nếu ticket đang `PROCESSING` thì IT Support được gán trở nên rảnh và nhận được ticket khác.

| Mã | Khi nào |
|---|---|
| 400 | Ticket không ở trạng thái `NEW`, `PROCESSING` hoặc `REOPEN` (ví dụ `SOLVED`, `CLOSED`) |
| 403 | Người gọi không phải Requester |
| 404 | Ticket không phải của Requester đang gọi API |

### 4.5. Bình luận

#### 25. `GET /api/v1/comments/?ticket={id}` – Danh sách bình luận (US14)

**200 OK**: danh sách Comment (mục 3.2) có phân trang, sắp xếp theo thời gian tăng dần. Ticket đã kết thúc vẫn xem được ở chế độ chỉ đọc. Bình luận không sửa, không xóa được (`PUT`/`PATCH`/`DELETE` trả về 405).

Quyền xem giống endpoint 14: Requester chỉ thấy bình luận của ticket do mình tạo (bình luận của ticket khác không xuất hiện trong danh sách, xem từng bình luận trả 404); IT Support và IT Manager xem được bình luận của mọi ticket.

#### 26. `POST /api/v1/comments/` – Gửi bình luận (US13, US14)

**Request** (`multipart/form-data`)

| Trường | Kiểu | Bắt buộc | Ghi chú |
|---|---|---|---|
| `ticket` | uuid | Có | ID của ticket cần bình luận |
| `content` | string | Có | Không được để trống |
| `attachment` | file | Không | Một ảnh `.png`, `.jpg` hoặc `.jpeg`, tối đa 5MB |

Ai được bình luận:

| Trạng thái ticket | Ai được gửi bình luận |
|---|---|
| `NEW` | Mọi IT Support và Requester tạo ticket |
| `PROCESSING`, `REOPEN`, `SOLVED` (chưa quá 48 giờ) | Chỉ IT Support được gán và Requester tạo ticket |
| `CLOSED`, `REJECTED`, `CANCELLED` | Không ai (bình luận bị khóa) |

IT Manager chỉ xem bình luận, không gửi được.

**201 Created**: đối tượng Comment. Bên còn lại nhận email thông báo qua Celery: Requester bình luận thì IT Support đang xử lý nhận; người khác bình luận thì Requester nhận.

**Lỗi**

| Mã | Khi nào |
|---|---|
| 400 | Nội dung trống, file quá 5MB hoặc sai định dạng |
| 403 | Người gửi không có quyền bình luận ở trạng thái hiện tại |
| 409 | Bình luận bị khóa: ticket đã `CLOSED`, `REJECTED`, `CANCELLED`, hoặc `SOLVED` quá 48 giờ |

### 4.6. Quản lý IT Support

#### 27. `GET /api/v1/it-supports/` – Danh sách IT Support (US16, US19, US22)

- **Quyền:** `SUP`, `MGR` (IT Support cần danh sách để chuyển ticket - US19 KB1; IT Manager để phân công). Xem chi tiết một người: `GET /api/v1/it-supports/{id}/`.
- **Query params:** `is_active` (`true`/`false`), `available` (`true`: chỉ lấy người không đang giữ ticket `PROCESSING`), `search`, `page`.
- Màn hình gán ticket và chuyển người thực hiện gọi API này với `?is_active=true&available=true`.

**200 OK**

```json
{
  "count": 2,
  "next": null,
  "previous": null,
  "results": [
    { "id": "c3a9e6f1-7d2b-4e58-9a1c-4f6d0b3e8a25", "username": "binh.tran", "email": "binh.tran@rainscales.com", "is_active": true, "current_ticket": null },
    { "id": "e1d4b8a2-6c9f-4a37-b5e0-3a7c2d9f1b64", "username": "cuc.le", "email": "cuc.le@rainscales.com", "is_active": true, "current_ticket": { "id": "b7e2c1a4-5d3f-4e8a-9c21-6f0d8e4a1b52", "title": "Máy tính không vào được mạng" } }
  ]
}
```

`current_ticket` là ticket `PROCESSING` người đó đang giữ, hoặc `null` nếu đang rảnh.

**Lỗi:** `401` khi chưa đăng nhập, `403` khi Requester gọi.

#### 28. `POST /api/v1/it-supports/` – Cấp vai trò IT Support (US22)

- **Quyền:** IT Manager.
- **Request:** `{ "user_id": "7b3f1d9e-5a2c-4e86-b4d1-9c0e6a2f8b13" }`. Tài khoản đó đổi vai trò từ `REQUESTER` sang `IT_SUPPORT`; ngay sau đó xem được hàng đợi và nhận ticket.
- **201 Created**: thông tin IT Support (cùng dạng với endpoint 27).

| Mã | Khi nào |
|---|---|
| 400 | `user_id` sai định dạng; tài khoản đã là IT Support; hoặc không phải tài khoản Requester đang hoạt động (ví dụ IT Manager) |
| 403 | Người gọi không phải IT Manager |
| 404 | Không tìm thấy tài khoản |

#### 29. `PATCH /api/v1/it-supports/{id}/` – Cập nhật thông tin (US22)

- **Quyền:** IT Manager.
- **Request:** `{ "username": "binh.tran" }`
- **200 OK**: thông tin IT Support sau khi cập nhật.
- **Lỗi:** `400` khi username đã được dùng (không phân biệt hoa thường) hoặc chứa ký tự không hợp lệ; `403` khi người gọi không phải IT Manager; `404` khi `id` không phải IT Support.

#### 30. `POST /api/v1/it-supports/{id}/deactivate/` – Vô hiệu hóa (US22)

- **Quyền:** IT Manager.
- **Request:** không có body.
- **Kết quả:** **200 OK**, `is_active: false`. Tài khoản không đăng nhập được; access token đã cấp bị từ chối ngay (SimpleJWT kiểm tra `is_active` ở mỗi request) và mọi refresh token bị đưa vào blacklist. Tài khoản không còn trong danh sách để gán (`?is_active=true`). Ticket đã xử lý vẫn giữ `assignee` là người này, nên lịch sử (endpoint 13) không đổi.

| Mã | Khi nào |
|---|---|
| 403 | Người gọi không phải IT Manager |
| 404 | `id` không phải tài khoản IT Support |
| 409 | Người này còn giữ ticket `PROCESSING` hoặc `REOPEN`; `detail` liệt kê tiêu đề các ticket cần chuyển (endpoint 18) trước |

---

## 5. Ngoài phạm vi tài liệu này

- **Dashboard thống kê cho IT Manager:** sẽ được thiết kế sau khi hoàn thành các chức năng trọng tâm, tập trung vào biểu đồ thống kê. Khi đó mới xác định dashboard cần những API gì.
- **Quy tắc SLA:** số giờ SLA theo độ ưu tiên đang cố định trong code (`SLA_HOURS` ở `apps/tickets/selectors.py`), chưa có giao diện quản lý. Danh mục quản lý được qua API (endpoint 9) và Django Admin.
- **Giới hạn tạo ticket:** cấu hình bằng `TICKET_CREATE_LIMIT_PER_HOUR` và `TICKET_CREATE_LIMIT_PER_DAY` trong `config/settings/base.py`.
