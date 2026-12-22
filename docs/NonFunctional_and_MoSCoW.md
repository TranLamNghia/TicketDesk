# Yêu cầu phi chức năng & Xếp ưu tiên MoSCoW – TicketDesk

Tài liệu này xác định các tiêu chuẩn chất lượng kỹ thuật có thể đo lường (Non-Functional Requirements - NFR) và phân bổ mức độ ưu tiên cho 22 User Stories của hệ thống TicketDesk theo phương pháp MoSCoW.

---

## PHẦN 1: YÊU CẦU PHI CHỨC NĂNG (NFR) ĐO LƯỜNG ĐƯỢC

### 1. Hiệu năng & Tốc độ phản hồi (Performance)
- **Thời gian phản hồi API/Trang web**:
  - Các thao tác đọc dữ liệu (Xem danh sách ticket, xem chi tiết ticket): Thời gian phản hồi **< 300ms** (ở mức 95th percentile).
  - Các thao tác ghi dữ liệu (Tạo ticket, gửi comment, đổi trạng thái): Thời gian phản hồi **< 800ms**.
- **Tác vụ nền bất đồng bộ (Celery Background Tasks)**:
  - Email thông báo phải được đẩy vào hàng đợi Redis và gửi đi trong vòng **< 15 giây** kể từ khi sự kiện phát sinh.
  - Quét tự động (quá hạn SLA, tự động đóng sau 48h) chạy định kỳ mỗi **30 phút** với thời gian thực thi tác vụ **< 60 giây**.

### 2. Bảo mật & Toàn vẹn dữ liệu (Security)
- **Xác thực & Mật khẩu**:
  - Mật khẩu lưu trữ bắt buộc băm bằng thuật toán an toàn một chiều có muối (PBKDF2 mặc định của Django hoặc Argon2). Tuyệt đối không lưu bản rõ (plain text).
  - Độ dài mật khẩu tối thiểu 8 ký tự, gồm cả chữ và số.
  - Chống Brute-force: Khóa tạm thời 15 phút nếu đăng nhập sai liên tiếp **5 lần**.
- **Bảo vệ ứng dụng web**:
  - 100% form nhập liệu có bảo vệ chống giả mạo request (CSRF Token).
  - Hệ thống tự động escape dữ liệu đầu ra trên Django Template để ngăn chặn tấn công XSS.
  - Toàn bộ truy vấn cơ sở dữ liệu thực hiện qua Django ORM có tham số hóa (Parameterized queries) để chống SQL Injection.
- **Phân quyền truy cập (Access Control)**:
  - Chặn 100% các request chưa đăng nhập truy cập vào tài nguyên nội bộ.
  - Phân quyền cấp độ đối tượng (Object-level permission): Requester chỉ xem/sửa được ticket của chính mình; IT Support chỉ thao tác trên ticket mình phụ trách.

### 3. Độ tin cậy & Tính sẵn sàng (Reliability & Availability)
- **Thời gian hoạt động (Uptime)**: Đảm bảo độ sẵn sàng đạt tối thiểu **99.0%** trong giờ hành chính (8h00 – 17h30, Thứ 2 đến Thứ 6).
- **Xử lý lỗi hệ thống**: Mọi lỗi máy chủ (HTTP 500) phải được ghi log có cấu trúc (structured logging) kèm stack trace và thời gian để hỗ trợ debug.

### 4. Khả năng mở rộng & Giới hạn tải (Scalability & Rate Limit)
- **Tải đồng thời**: Hệ thống đáp ứng mượt mà tối thiểu **50 người dùng đồng thời (concurrent users)** trên cấu hình máy chủ VPS cơ bản (1–2 CPU, 2GB RAM).
- **Giới hạn lưu trữ & Tần suất (Throttling)**:
  - File đính kèm giới hạn tối đa **5MB / file**, chỉ chấp nhận định dạng .png hoặc .jpg.
  - Rate limit tạo ticket: Tối đa **5 ticket/giờ** và **20 ticket/ngày** trên mỗi tài khoản Requester để ngăn chặn spam vô ý.

---

## PHẦN 2: MA TRẬN PHÂN LOẠI ƯU TIÊN THEO MoSCoW

Phương pháp MoSCoW chia 22 User Stories vào 4 nhóm để định hướng phát triển trong 12 tuần:

### 1. MUST HAVE (Bắt buộc phải có trong MVP)
*Nếu thiếu bất kỳ chức năng nào trong nhóm này, hệ thống không thể bàn giao và vận hành được.*

| Mã US | Tên User Story | Vai trò | Mục đích cốt lõi |
|---|---|---|---|
| **US01** | Đăng ký tài khoản nội bộ | Requester | Khởi tạo tài khoản nhân viên mới |
| **US02** | Đăng nhập hệ thống | Mọi vai trò | Xác thực danh tính và phân quyền truy cập |
| **US03** | Đăng xuất | Mọi vai trò | Hủy phiên làm việc an toàn |
| **US06** | Gửi ticket mới | Requester | Tiếp nhận yêu cầu sự cố kỹ thuật |
| **US07** | Xem danh sách ticket cá nhân | Requester | Theo dõi tiến độ sự cố của chính mình |
| **US08** | Xác nhận đóng ticket | Requester | Kết thúc vòng đời ticket khi đã xong |
| **US09** | Mở lại ticket (Reopen trong 48h) | Requester | Xử lý tiếp khi sự cố chưa dứt điểm |
| **US11** | Xem hàng đợi ticket chung | IT Support, Manager | Nơi tập trung toàn bộ ticket mới |
| **US12** | Nhận ticket từ hàng đợi (Claim) | IT Support | Chủ động phân công công việc kỹ thuật |
| **US13** | Thẩm định & Validate ticket | IT Support | Đảm bảo ticket đủ điều kiện xử lý |
| **US14** | Chuỗi bình luận trao đổi | Requester, IT Support | Bổ sung thông tin hai chiều trực tiếp |
| **US15** | Thay đổi trạng thái ticket | IT Support | Cập nhật tiến độ PROCESSING -> SOLVED |
| **US18** | Từ chối ticket kèm lý do | IT Support, Manager | Loại bỏ yêu cầu sai phạm vi/chính sách |

### 2. SHOULD HAVE (Nên có để hệ thống hoàn thiện trải nghiệm)
*Các chức năng quan trọng nhưng nếu gặp rủi ro thời gian có thể bổ sung vào cuối sprint.*

| Mã US | Tên User Story | Vai trò | Mục đích cốt lõi |
|---|---|---|---|
| **US04** | Quên mật khẩu qua email | Mọi vai trò | Tự phục hồi tài khoản qua email token |
| **US10** | Hủy ticket | Requester | Hủy yêu cầu khi tự khắc phục được lỗi |
| **US16** | Chỉ định IT Support nhận ticket | IT Manager | Điều phối công việc khi có sự cố khẩn cấp |
| **US17** | Thay đổi mức độ ưu tiên | IT Support, Manager | Đánh giá lại độ khẩn cấp theo thực tế |
| **US19** | Chuyển người thực hiện (Reassign) | IT Support, Manager | Bàn giao khi vượt quá chuyên môn |

### 3. COULD HAVE (Có thì tốt, làm khi còn thời gian)
*Các chức năng phụ trợ, tiện ích nâng cao.*

| Mã US | Tên User Story | Vai trò | Mục đích cốt lõi |
|---|---|---|---|
| **US05** | Đổi mật khẩu trong cài đặt cá nhân | Mọi vai trò | Chủ động tăng cường an toàn tài khoản |
| **US20** | Xem lịch sử xử lý cá nhân | IT Support | Xem lại các ticket mình đã giải quyết |
| **US21** | Xem lịch sử toàn bộ ticket | IT Manager | Theo dõi vết kiểm toán (Audit Trail) |
| **US22** | Quản lý nhân sự IT Support | IT Manager | Kích hoạt/Vô hiệu hóa quyền Agent |

### 4. WON'T HAVE (Chắc chắn KHÔNG làm trong 12 tuần kỳ thực tập này)
*Các tính năng nằm ngoài phạm vi (Out-of-Scope) đã chốt, ghi nhận cho phiên bản 2.0.*

- **Live chat / Chat thời gian thực qua WebSocket** (đã thay bằng Comment Thread).
- **Ứng dụng di động (Mobile App iOS / Android)** (đã thay bằng Web responsive).
- **Đăng nhập một chạm SSO (Google / Microsoft Azure AD)**.
- **Tích hợp tổng đài ảo VoIP tiếp nhận qua điện thoại**.
- **Đánh giá sao mức độ hài lòng (CSAT Rating)**.