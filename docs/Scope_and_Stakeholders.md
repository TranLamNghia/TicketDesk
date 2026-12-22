# Phạm vi & Các bên liên quan (Scope and Stakeholders) - Hệ thống IT Helpdesk Nội bộ

## 1. Ba câu hỏi về các bên liên quan

### 1.1. Ai dùng hệ thống?

| Vai trò | Gồm những ai | Việc làm trên hệ thống (trong MVP) |
|---|---|---|
| **Requester (Người yêu cầu nội bộ)** | Toàn thể Requester nội bộ các phòng ban công ty (AI, Dev, HR, Marketing, Kế toán...) cần hỗ trợ IT. | Đăng nhập tài khoản nội bộ, tạo ticket báo sự cố/yêu cầu cấp thiết bị, theo dõi tiến độ, bình luận trao đổi với IT. |
| **Kỹ thuật viên IT (IT Support)** | Requester phòng IT nội bộ phụ trách hỗ trợ kỹ thuật. | Xem toàn bộ ticket, nhận ticket (tối đa 1 ticket đang xử lý tại một thời điểm), thẩm định yêu cầu, cập nhật trạng thái, bình luận hỗ trợ, đóng hoặc từ chối ticket kèm lý do. |
| **Quản lý IT (IT Support Manager / Admin)** | Trưởng phòng IT phụ trách vận hành kỹ thuật. | Giám sát toàn bộ ticket, phân công/điều phối cho IT Support, theo dõi dashboard thống kê hiệu suất SLA, cấu hình danh mục. |

### 1.2. Ai đánh giá / nghiệm thu dự án?

- **Người nghiệm thu: Mentor / Người hướng dẫn thực tập** (đóng vai Trưởng phòng IT).
- Trách nhiệm của Mentor:
  - Thẩm định và chốt phạm vi tính năng MVP.
  - Hướng dẫn kỹ thuật và nghiệm thu từng mốc sprint hằng tuần.
  - Đánh giá chất lượng mã nguồn, tài liệu và buổi bảo vệ Capstone cuối kỳ.

### 1.3. Vận hành sau khi hoàn thành

| Hạng mục vận hành | Người phụ trách | Cách thực hiện trong MVP |
|---|---|---|
| Quản lý tài khoản Requester, danh mục, phân quyền | **Admin hệ thống / IT Manager** | Thao tác trực tiếp qua trang quản trị **Django Admin**. |
| Xử lý và điều phối sự cố IT hằng ngày | **IT Support & IT Manager** | Sử dụng trên giao diện Web nội bộ của TicketDesk. |
| Tác vụ nền (gửi email thông báo, quét ticket trễ hạn) | Chạy tự động (**Celery + Redis**) | Hệ thống tự động thực hiện ngầm định kỳ. |
| Triển khai & Bàn giao hệ thống | **Thực tập sinh (Tác giả)** | Đóng gói Docker, triển khai lên VPS Linux (Tuần 11) và bàn giao source code + tài liệu cho Mentor (Tuần 12). |

**Tài liệu bàn giao nghiệm thu:**
- Tài liệu hướng dẫn cài đặt & chạy dự án (README.md & setup guide).
- Tài liệu thiết kế kiến trúc hệ thống, ERD CSDL.
- Báo cáo tổng kết và Slide thuyết trình bảo vệ Capstone.

---

## 2. Trong phạm vi MVP (In-Scope)

Danh sách 6 nhóm chức năng cốt lõi bắt buộc hoàn thành trong kỳ thực tập:

1. **Xác thực & Phân quyền nội bộ**: Đăng nhập tài khoản nội bộ, phân quyền 3 vai trò (Requester, IT Support, IT Manager). Chặn truy cập trái phép từ bên ngoài khi chưa đăng nhập.
2. **Requester tạo và theo dõi ticket**:
   - Form tạo gồm: Tiêu đề (tối đa 150 ký tự), Danh mục sự cố (Phần cứng, Phần mềm, Mạng, Quyền truy cập/VPN), Mức độ ưu tiên đề xuất (Low / Medium / High / Urgent), Mô tả chi tiết. Hỗ trợ đính kèm ảnh minh chứng (.png/.jpg, tối đa 5MB / file).
   - **Tự động validate form**: Hệ thống kiểm tra dữ liệu đầu vào ngay khi submit; chặn spam cơ bản (5 ticket/giờ). Đạt chuẩn mới ghi nhận vào Hàng đợi chung (NEW).
   - Requester xem danh sách và chi tiết tiến độ các ticket do chính mình gửi.
   - Requester được sửa tiêu đề, mô tả, danh mục và mức độ ưu tiên của ticket khi ticket còn ở NEW (chưa có người nhận).
3. **Quy trình phân phối & xử lý sự cố**:
   - **Hàng đợi chung (Ticket Pool)**: Ticket mới (NEW) nằm trong hàng đợi chung chưa gán người xử lý.
   - **Phân phối linh hoạt**: Hỗ trợ cả 2 hình thức: IT Support tự chọn nhận ticket (Claim) hoặc IT Manager trực tiếp gán (Assign) cho IT Support. Ngay khi có người nhận, ticket chuyển sang PROCESSING.
   - **Giới hạn công việc**: Mỗi IT Support chỉ giữ tối đa 1 ticket PROCESSING tại một thời điểm; IT Manager chỉ gán hoặc chuyển ticket cho người không đang giữ ticket PROCESSING.
   - **Phạm vi xem**: IT Support và IT Manager xem được tất cả ticket; Requester chỉ xem ticket của mình.
   - **Thẩm định nghiệp vụ (Triage)**: IT Support kiểm tra tính hợp lệ trước khi làm. Nếu không hợp lệ, IT Support thực hiện **Từ chối ticket** (bắt buộc nhập lý do, chuyển sang REJECTED, gửi email cho Requester).
   - **Vòng đời trạng thái tinh gọn**: NEW (Mới, trong hàng đợi) → PROCESSING (Đang xử lý, khi có người nhận) → SOLVED (Đã khắc phục) → CLOSED (Đã đóng). Nhánh mở lại: SOLVED → REOPEN (giữ IT Support cũ) → PROCESSING. *(Hỗ trợ CANCELLED nếu người gửi tự hủy và REJECTED khi IT từ chối).*
   - **Phân quyền bình luận & Khóa bình luận**: Khi ticket NEW (chưa gán), mọi IT Support đều có thể bình luận yêu cầu bổ sung thông tin. Khi ticket chuyển sang PROCESSING hoặc REOPEN, chỉ duy nhất IT Support phụ trách và Requester mới được bình luận. Khi ticket chuyển sang CLOSED, REJECTED hoặc CANCELLED, hệ thống tự động khóa ô nhập bình luận, chỉ giữ lại lịch sử ở chế độ chỉ đọc (Read-only) để tra cứu. Bình luận chỉ đính kèm ảnh .png/.jpg, tối đa 5MB / file.
   - Requester có thể mở lại (Reopen) trong vòng 48h nếu sự cố chưa được khắc phục triệt để: ticket chuyển sang REOPEN, giữ IT Support cũ, và hệ thống tự chuyển lại PROCESSING khi IT Support đó rảnh. Quá 48h mà Requester không xác nhận, ticket SOLVED tự động chuyển sang CLOSED.
4. **Tìm kiếm & Bộ lọc**: Lọc danh sách ticket theo trạng thái, độ ưu tiên, danh mục sự cố.
5. **Thông báo qua Email nội bộ (Chạy nền Celery)**:
   - Gửi email tự động khi: Tạo ticket thành công, IT tiếp nhận xử lý, có bình luận mới, hoặc khi sự cố đã giải quyết.
   - Hiển thị thông báo Toast ngắn trên giao diện Web.
6. **Dashboard thống kê cho IT Manager**: Thống kê số lượng sự cố theo danh mục, tỷ lệ hoàn thành đúng hạn, cảnh báo ticket trễ hạn (Overdue).

**Quy tắc nghiệp vụ tinh gọn:**
- **Cam kết thời gian (SLA)**: Tính theo số giờ trôi qua kể từ khi tạo (Urgent: 8h, High: 24h, Medium/Low: 48h–72h).
- **Cảnh báo trễ hạn**: Cờ Overdue được tính khi đọc dữ liệu (thời điểm tạo + thời hạn SLA theo mức ưu tiên), ticket quá hạn được hiển thị cờ Overdue. Ticket REOPEN không tính SLA và không bị gắn cờ Overdue.
- **Tự động đóng ticket**: Celery Beat quét định kỳ, ticket ở SOLVED quá 48 giờ (tính từ lần SOLVED gần nhất) mà Requester không xác nhận hoặc mở lại thì tự động chuyển sang CLOSED.
- **Lưu trữ dữ liệu**: Dùng xóa mềm (soft delete) để phục vụ thống kê lịch sử hỏng hóc thiết bị.

---

## 3. Ngoài phạm vi MVP (Out-of-Scope)

Các tính năng sau đây **tuyệt đối không làm trong MVP** để tập trung vào chất lượng kỹ thuật nền tảng:

| Hạng mục | Giải pháp thay thế trong MVP |
|---|---|
| Chat trực tiếp (Live chat / WebSocket) | Dùng tính năng Bình luận (Comments) trên ticket. |
| Ứng dụng di động (Mobile App) | Chỉ phát triển giao diện Web responsive (dùng tốt trên trình duyệt điện thoại). |
| Đăng nhập mạng xã hội / SSO ngoài | Sử dụng tài khoản cấp phát nội bộ. |
| Tích hợp tổng đài điện thoại (VoIP) | Requester chỉ gửi sự cố qua giao diện Web. |
| Đánh giá sao độ hài lòng (CSAT rating) | Đưa vào backlog mở rộng sau khi hoàn thành Capstone. |
| Giao diện cấu hình SLA kéo-thả phức tạp | Cấu hình trực tiếp trong Django Admin. |

---

## 4. Quy tắc kiểm soát phạm vi (Scope Control)

1. Mọi tính năng phát triển trong 12 tuần chỉ lấy từ danh sách **In-Scope (Mục 2)**.
2. Các ý tưởng phát sinh trong quá trình code sẽ được ghi vào **Product Backlog** để phát triển ở phiên bản 2.0 sau khi bảo vệ Capstone.
3. Không tự ý thêm tính năng nếu chưa có sự thống nhất với Mentor.

---

## 5. Kế hoạch mốc thời gian (Timeline 12 tuần)

| Mốc | Mục tiêu kỹ thuật |
|---|---|
| **Tuần 2** | Chốt tài liệu yêu cầu (Scope, User Stories, Acceptance Criteria). |
| **Tuần 3–4** | Thiết kế CSDL (PostgreSQL), xây dựng Model, Admin, View, Form Django cơ bản. |
| **Tuần 5–6** | Tối ưu truy vấn ORM nâng cao, xây dựng REST API hoàn chỉnh với DRF. |
| **Tuần 7** | Viết Unit Test & Integration Test đạt độ bao phủ coverage >= 80%. |
| **Tuần 8** | Tích hợp Celery & Redis xử lý gửi email và lập lịch quét SLA nền. |
| **Tuần 9** | Hoàn thiện giao diện Web động với Django Template & HTMX. |
| **Tuần 10–11** | Đóng gói Docker Compose, thiết lập CI/CD GitHub Actions, Deploy lên VPS Linux. |
| **Tuần 12** | Hoàn thiện tài liệu, diễn tập demo và **Bảo vệ Capstone TicketDesk**. |