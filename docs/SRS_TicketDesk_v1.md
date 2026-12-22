# TÀI LIỆU ĐẶC TẢ YÊU CẦU PHẦN MỀM (SRS v1.0)
## DỰ ÁN CAPSTONE: TICKETDESK – HỆ THỐNG IT HELPDESK NỘI BỘ

- **Tổ chức phát triển**: Rainscales Tech
- **Tác giả (Thực tập sinh)**: Trần Lâm Nghĩa
- **Người thẩm định & nghiệm thu**: Mentor / Tech Lead
- **Phiên bản**: v1.0 (Hoàn thiện tại Tuần 02)
- **Thời gian phê duyệt**: 26/10/2026

---

## 1. TỔNG QUAN HỆ THỐNG (SYSTEM OVERVIEW)

### 1.1. Bối cảnh & Mục tiêu
TicketDesk là hệ thống Service Desk nội bộ phục vụ tiếp nhận, phân phối và xử lý các sự cố kỹ thuật (phần mềm, phần cứng, mạng, cấp quyền tài khoản/VPN) cho toàn thể 150 nhân viên nội bộ của công ty công nghệ Rainscales Tech.

### 1.2. Các bên liên quan (Stakeholders)
- **Requester (Người yêu cầu)**: Cán bộ nhân viên thuộc các phòng ban tạo ticket báo sự cố.
- **IT Support (Kỹ thuật viên)**: Đội ngũ kỹ thuật trực tiếp thẩm định, tiếp nhận, trao đổi và giải quyết sự cố.
- **IT Manager (Trưởng phòng IT)**: Giám sát toàn bộ tiến độ, điều phối gán việc, theo dõi báo cáo SLA.
- **Mentor / Người hướng dẫn**: Đóng vai Stakeholder nghiệm thu các mốc chuyển giao kỹ thuật.

*(Chi tiết xem tại tài liệu: [docs/Scope_and_Stakeholders.md](Scope_and_Stakeholders.md))*

---

## 2. PHẠM VI HỆ THỐNG (SCOPE DEFINITION)

### 2.1. Trong phạm vi MVP (In-Scope - Bắt buộc thực hiện)
1. **Xác thực & Phân quyền**: Đăng nhập nội bộ, phân quyền 3 roles (Requester, IT Support, IT Manager).
2. **Quản lý Ticket cho Requester**: Tạo ticket (validate form tự động, đính kèm ảnh < 5MB, rate limit 5 ticket/h), theo dõi danh sách ticket cá nhân, xác nhận đóng ticket, mở lại (reopen trong 48h).
3. **Quy trình xử lý của IT**: Hàng đợi chung (Shared Ticket Pool), nhận xử lý (Claim) hoặc chỉ định (Assign), thẩm định nghiệp vụ (Triage), từ chối ticket kèm lý do (REJECTED).
4. **Chuỗi bình luận hai chiều (Comment Thread)**: Bình luận trực tiếp trên ticket, phân quyền động (mọi Agent comment khi NEW, chỉ Agent phụ trách & Requester comment khi PROCESSING), tự động khóa khi CLOSED/REJECTED.
5. **Vòng đời trạng thái**: NEW → PROCESSING → SOLVED → CLOSED. Nhánh mở lại: SOLVED → REOPEN → PROCESSING. *(Hỗ trợ CANCELLED nếu người gửi tự hủy và REJECTED khi IT từ chối).*
   - **Giới hạn tải công việc**: Mỗi IT Support chỉ giữ **tối đa 1 ticket PROCESSING tại một thời điểm** (trạng thái bận). Ticket REOPEN không tính vào giới hạn này và không tính SLA.
6. **Bộ lọc & Tìm kiếm**: Lọc theo trạng thái, độ ưu tiên (Low, Medium, High, Urgent), danh mục.
7. **Thông báo qua Email (Tác vụ nền Celery)**: Gửi email tự động khi có biến động trạng thái hoặc bình luận mới.
8. **Dashboard giám sát cho IT Manager**: Thống kê số lượng theo danh mục, tỷ lệ hoàn thành, cảnh báo trễ hạn (Overdue).
9. **Tác vụ tự động quét (Celery Beat)**: Quét cảnh báo trễ hạn SLA, tự động đóng ticket ở SOLVED sau 48h.

### 2.2. Ngoài phạm vi MVP (Out-of-Scope - Dời phiên bản sau)
- Live chat thời gian thực qua WebSocket (dùng Comment Thread thay thế).
- Ứng dụng di động (dùng Web responsive).
- Đăng nhập SSO (Google, Azure AD).
- Tích hợp tổng đài VoIP.
- Đánh giá sao CSAT.

---

## 3. DANH SÁCH 22 USER STORIES (THEO CHUẨN INVEST)

Toàn bộ 22 User Stories đã được đặc tả chi tiết kèm ràng buộc dữ liệu tại [docs/UserStory.docx](UserStory.docx):

- **Nhóm 1: Xác thực & Tài khoản (US01 – US05)**: Đăng ký, Đăng nhập, Đăng xuất, Quên mật khẩu qua email, Đổi mật khẩu.
- **Nhóm 2: Nghiệp vụ Requester (US06 – US10)**: Gửi ticket, Xem trạng thái cá nhân, Xác nhận đóng, Mở lại (Reopen), Hủy ticket.
- **Nhóm 3: Nghiệp vụ IT Support (US11 – US15, US18, US20)**: Xem hàng đợi chung, Nhận ticket, Thẩm định tính hợp lệ, Bình luận trao đổi, Đổi trạng thái, Từ chối kèm lý do, Xem lịch sử cá nhân.
- **Nhóm 4: Điều phối & Quản trị IT Manager (US16 – US17, US19, US21 – US22)**: Chỉ định người xử lý, Đổi độ ưu tiên, Chuyển giao ticket (Reassign), Xem lịch sử toàn bộ, Quản lý nhân sự IT.

---

## 4. TIÊU CHÍ NGHIỆM THU (GIVEN / WHEN / THEN)

100% User Stories đã được phủ kín bằng các kịch bản kiểm thử hành vi (Gherkin format), bao gồm:
- **Kịch bản luồng chuẩn (Happy Path)**.
- **Kịch bản kiểm tra lỗi biên (Edge cases & Data Validation)**: Chặn file sai định dạng, file > 5MB, vượt tần suất 5 ticket/giờ, sai mật khẩu, email ngoài domain...
- **Kịch bản kiểm tra phân quyền bảo mật (Security Scenarios)**: Chặn IT Support sửa ticket của nhau, khóa bình luận khi ticket đã đóng, chặn khách vãng lai...

*(Chi tiết 22 bộ kịch bản xem tại: [docs/Acceptance_Criteria.md](Acceptance_Criteria.md))*

---

## 5. YÊU CẦU PHI CHỨC NĂNG (NFR) & MA TRẬN MoSCoW

### 5.1. Chỉ số NFR đo lường được
- **Hiệu năng**: Đọc dữ liệu < 300ms, ghi dữ liệu < 800ms, gửi email Celery < 15s.
- **Bảo mật**: Mật khẩu băm an toàn (PBKDF2/Argon2), khóa 15 phút sau 5 lần sai, bảo vệ 100% form với CSRF token, chống XSS và SQL Injection qua ORM.
- **Tính sẵn sàng**: Uptime >= 99.0% trong giờ hành chính.
- **Chịu tải**: Đáp ứng tối thiểu 50 người dùng đồng thời trên VPS 1 CPU / 2GB RAM.

### 5.2. Ma trận ưu tiên MoSCoW
- **MUST HAVE (13 US)**: US01, US02, US03, US06, US07, US08, US09, US11, US12, US13, US14, US15, US18.
- **SHOULD HAVE (5 US)**: US04, US10, US16, US17, US19.
- **COULD HAVE (4 US)**: US05, US20, US21, US22.
- **WON'T HAVE**: Live chat, Mobile App, SSO ngoài, Tổng đài VoIP.

*(Chi tiết xem tại tài liệu: [docs/NonFunctional_and_MoSCoW.md](NonFunctional_and_MoSCoW.md))*

---

## 6. HỒ SƠ TÀI LIỆU LIÊN KẾT (TRACEABILITY MATRIX)

| STT | Tài liệu thành phần | File đính kèm | Trạng thái |
|:---:|:---|:---|:---:|
| 1 | Biên bản phỏng vấn Stakeholder | [QuestionAnalyst.md](QuestionAnalyst.md) | ✅ Đã duyệt |
| 2 | Phạm vi In-Scope / Out-of-Scope | [Scope_and_Stakeholders.md](Scope_and_Stakeholders.md) | ✅ Đã duyệt |
| 3 | Đặc tả 22 User Stories (INVEST) | [UserStory.docx](UserStory.docx) | ✅ Đã duyệt |
| 4 | Tiêu chí nghiệm thu (Given/When/Then) | [Acceptance_Criteria.md](Acceptance_Criteria.md) | ✅ Đã duyệt |
| 5 | Yêu cầu phi chức năng & MoSCoW | [NonFunctional_and_MoSCoW.md](NonFunctional_and_MoSCoW.md) | ✅ Đã duyệt |
| 6 | Bản tổng hợp đặc tả hoàn chỉnh | [SRS_TicketDesk_v1.md](SRS_TicketDesk_v1.md) | ✅ **Phiên bản v1.0 Chính thức** |