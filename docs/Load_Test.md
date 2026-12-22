# Kiểm thử tải và phương án khi dữ liệu tăng 100 lần

Ngày đo: 2026-12-22. Mục tiêu: trả lời "nếu số ticket tăng 100 lần, phần nào chậm đầu tiên?" bằng số liệu đo, không đoán.

## Cách đo

- Database riêng `ticketdesk_load` trên Postgres 16 (Docker local), settings `config.settings.prod`.
- Dữ liệu sinh bằng SQL: 2.000 requester, 20 IT Support, 1 IT Manager, 5 danh mục; ngày tạo rải trong 2 năm;
  mỗi ticket có chuỗi lịch sử như thật (NEW → PROCESSING → SOLVED → CLOSED...), trung bình 3,6 dòng; 50% ticket có bình luận.
- Hai mức: **10.000 ticket** (bằng production) và **1.000.000 ticket** (×100, 3,6 triệu dòng lịch sử, DB 908 MB).
- Mỗi trang gọi 1 lần để làm nóng, sau đó lấy trung vị của 3–5 lần (một người dùng, Django test client).

## Kết quả

| Trang / API | 10 nghìn | 1 triệu |
|---|---|---|
| Trang thống kê `/tickets/stats/` | 97 ms | **11.000 ms** |
| Danh sách web lọc `?status=NEW` | 105 ms | **7.850 ms** |
| API `/api/v1/tickets/handled/` (manager) | 44 ms | **2.560 ms** |
| Danh sách web tìm `?q=printer` | 56 ms | 1.700 ms |
| Danh sách web mặc định (IT Support) | 29 ms | 1.280 ms |
| API `/api/v1/tickets/queue/` | 24 ms | 1.010 ms |
| Danh sách của requester, chi tiết ticket, API danh sách | 6–19 ms | 10–43 ms |

**Ở quy mô hiện tại (10 nghìn ticket) mọi trang đều dưới 110 ms.**

## Phần chậm đầu tiên

Mọi chỗ **lọc hoặc đếm theo trạng thái hiện tại**. Trạng thái không lưu trên bảng `tickets` mà được tính bằng
subquery "dòng `ticket_history` mới nhất" cho từng ticket, nên thống kê hay lọc NEW phải chạy subquery đó cho cả
1 triệu ticket, kể cả khi chỉ hiển thị 20 dòng. Trang đã thu hẹp theo người tạo hoặc theo ID không bị ảnh hưởng.

Thêm hai điểm nhỏ thấy khi đo:
- Trang thống kê chỉ cache phần KPI; hai bảng "đếm theo trạng thái" và "số ticket đã xử lý theo IT Support" chưa cache.
- API danh sách chạy 1 query `attachments.exists()` cho mỗi ticket (25 query/trang thay vì khoảng 5).

## Phương án khi dữ liệu tăng (theo thứ tự làm)

Đã thử trên database đo bằng SQL (chưa đưa vào code):

| Query (1 triệu ticket) | Hiện tại | + index `ticket_history (ticket_id, update_status_at DESC) INCLUDE (status)` | + cột `tickets.current_status` có index |
|---|---|---|---|
| Đếm theo trạng thái | 3.130 ms | 1.474 ms | **69 ms** |
| Số ticket đã xử lý theo IT Support | 5.578 ms | 2.419 ms | **190 ms** |
| Đếm ticket NEW (phân trang) | 2.488 ms | 1.300 ms | **45 ms** |

1. **Rẻ, làm trước**: index ghép cho `ticket_history` (nhanh gấp khoảng 2), cache 2 bảng thống kê như KPI,
   prefetch `attachments` trong API danh sách.
2. **Sửa tận gốc**: lưu `current_status` trên `tickets` (index `(current_status, created_at)`), cập nhật cùng lúc
   với việc ghi `ticket_history` trong `_set_status()`; nhanh hơn 10–50 lần. Đánh đổi: phải giữ cột đồng bộ với lịch sử.
3. **Khi vẫn chưa đủ**: tìm kiếm dùng index trigram (`pg_trgm`) thay cho quét `ILIKE`; tách replica chỉ đọc cho
   thống kê và xuất Excel; tăng worker Gunicorn/VM.

Nguyên tắc: chỉ làm khi số liệu production cho thấy cần (theo dõi thời gian phản hồi qua log Nginx/Sentry).
