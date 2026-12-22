# Nhóm chung:
1. Công ty đang hoạt động với quy mô như thế nào? Nhắm đến loại sản phẩm nào? (Ở đây hỏi công ty đang là 1 công ty về mảng nào? giải định là 1 công ty lập trình và phát triển phần mềm & Computer Vision)

# Nhóm 1: Người dùng
1. Ai là người dùng của hệ thống? Requester hay vừa Requester vừa quản lý.Người gửi ticket có cần phân loại như tikcet từ Requester kỹ thuật, Requester marketting, Requester văn phòng không? Hay quy hết về 1 vai trò Requester? Tương tự với người xử lý ticket thì sao?
2. Người quản lý ticket đó sẽ là người quản lý phòng ban hay bộ phận xử lý ticket? Ai là người đứng ra phân quyền cũng như giám sát ticket?

# Nhóm 2: Vòng đời ticket
1. Ticket có quy định sống tối đa bao nhiêu giờ hay bao nhiêu ngày không?
2. Ticket sẽ được xử lý theo dạng ai đến trước xử lý trước hay gắn độ ưu tiên cho ticket? Nếu có độ ưu tiên thì ai là người phân loại độ ưu tiên đó?
3. Nguồi dùng cần nhập/chọn những thông tin gì để có thể submit 1 ticket?
4. 1 người có thể gửi tối đa bao nhiêu ticket trong 1 giờ/1 ngày? 1 người đại diện cho 1 nhóm gửi ticket có được không hay mỗi người phải là mỗi ticket dù vấn đề giống nhau?
5. Trạng thái của ticket sẽ đi từ lúc gửi ticket đến lúc kết thúc như thế nào? (NEW -> PENDING -> PROCESSING -> COMPLETED / CANCELLED). Nếu 1 ticket đã đóng thì có cần lưu trữ lại không và lưu trữ trong thời gian bao lâu? Nếu 1 ticket bị cancel bởi 1 lý do gì đó thì cho phép người dùng mở lại ticket đó không hay phải tạo mới?
6. Người xử lý ticket có được phép "chuyển ticket" sang người xử lý khác không?
7. Các ticket có cần validate lại trước khi qua trạng thái PROCESSING không? Nếu có thì dựa vào những thông tin gì để xác nhận ticket đó hoàn toàn hợp lệ (hình ảnh? video? độ tin cậy của user? ip gửi? ...)? Ai là người kiểm tra tính hợp lệ của ticket đó hay mặc định 100% hợp lệ và chờ xử lý. Nếu 1 ticket không hợp lệ thì cần thực hiện những việc gì hay chỉ công thông báo cho người gửi rằng ticket đã bị từ chối?
8. Ticket được gửi tới đâu? (Người quản lý nhận toàn bộ ticket rồi họ chỉ định tới IT Support hay Requester chỉ định IT Support, hay các ticket được lưu trong 1 box để các IT Support lần lượt pick các tiket để thực hiện). Nếu gửi tới người quản lý rồi mới chia cho IT Support thì có được phép chia thành nhiều quản lý để nhận theo phòng ban hay theo khu vực không? Hay chỉ có duy nhất 1 quản lý IT nhận toàn bộ và phân chia cho IT Support?
9. Với 1 ticket nếu bị thiếu thông tin thì có bị yêu cầu tại lại ticket mới không? Nếu có cổng trao đổi thông tin về ticket giữa Requester và IT Support thì nó sẽ có hình thức như thế nào? (nhắn tin hay ghi bình luận trên ticket). Vòng đời của tin nhắn này cần lưu trong bao lâu? Có được phép gửi các file đính kèm không? Nếu có thì giới hạn kích thước là bao nhiêu?

# Nhóm 3: Quy tắc & thông báo
1. Hệ thống sẽ gửi notification bằng kênh nào? Email, Zalo, Teams hay qua websocket?
2. Trong quá trình xử dụng, nếu có phát sinh thêm các quy tắc như ticket phải được xử lý trong vòng 24h thì ai sẽ là người thêm quy tắc này vào hệ thống?
3. Gửi và xử lý ticket luôn ở trạng thái 24/24 hay chỉ áp dụng trong thời gian Requester làm việc? Nếu chỉ trong thời gian làm việc thì Requester OT xử lý như thế nào khi họ không gửi được ticket? Nếu 24/24 thì có yêu cầu cứng gì không hay bất kì địa chỉ ip nào vào hệ thống cũng đều được gửi ticket?
4. Nếu ticket gần quá hạn mà chưa được xử lý thì có nâng độ ưu tiên hay có bất kì hành vi nào giúp tăng khả năng được xử lý hơn không?
5. Thông báo bao gồm những thông tin gì và trạng thái gì của ticket? Được trình bày như một email hành chính hay một vài dòng mô tả ngắn gọn

# Nhóm 4: Phạm vi MVP
1. Chức năng bắt buộc nào phải có ở phiên bản đầu tiên? Chức năng nào có trước, chức năng nào có thể làm sau?
2. Thời hạn để thấy phiên bản đầu tiên là bao nhiêu tháng? (Deadline cho first MVP) Giữa các phiên bản cách nhau bao lâu? Trong quá trình phát triển nếu có phát sinh chức năng ngoài thì xử lý như thế nào?
3. Khi bàn giao hạ tầng (cloud, server, database, vps, ...) thì ai sẽ là người đứng ra quản lý, chịu trách nhiệm?


# ANSWER HERE (BIÊN BẢN PHỎNG VẤN TỪ STAKEHOLDER)

## Nhóm chung:
**1. Quy mô & Loại sản phẩm:**
Công ty chúng tôi (Rainscales Tech) là công ty công nghệ cung cấp giải pháp phần mềm B2B & nền tảng AI/Computer Vision. Quy mô khoảng 150 nhân sự nội bộ. Hệ thống **TicketDesk** được xây dựng nhằm mục đích **nội bộ (Internal IT Helpdesk)**, phục vụ tiếp nhận và giải quyết các sự cố kỹ thuật, cấp quyền tài khoản, hạ tầng thiết bị cho toàn thể cán bộ Requester công ty.

---

## Nhóm 1: Người dùng (Users & Roles)
**1. Người dùng hệ thống & phân loại:**
Hệ thống là công cụ nội bộ nên phân chia thành 3 vai trò rõ rệt:
- **Requester (Requester)**: Toàn bộ cán bộ Requester thuộc các phòng ban trong công ty (AI/Data, Dev, Marketing, HR, Kế toán...). Khi gặp sự cố kỹ thuật, họ sẽ tạo ticket yêu cầu IT hỗ trợ.
- **Kỹ thuật viên hỗ trợ (IT Support)**: Nhân sự thuộc phòng IT nội bộ, trực tiếp tiếp nhận, phân loại, phản hồi và xử lý sự cố.
- **Quản lý IT (IT Support Manager / Admin)**: Trưởng bộ phận IT, có quyền giám sát toàn bộ ticket, điều phối phân công cho IT Support, xem dashboard thống kê hiệu suất SLA và cấu hình hệ thống.

**2. Người quản lý ticket & phân quyền:**
Người quản lý là **Trưởng phòng IT (IT Support Manager)**. Người này giám sát SLA, duyệt/đóng ticket, phân công công việc cho IT Support và xem dashboard thống kê. Tài khoản Requester trong hệ thống do Admin nội bộ khởi tạo hoặc cấp quyền bằng email công ty.

---

## Nhóm 2: Vòng đời ticket (Ticket Lifecycle)
**1. Thời hạn xử lý ticket (SLA):**
Cam kết thời gian xử lý sự cố nội bộ theo mức độ ưu tiên:
- **Khẩn cấp (Urgent)**: Xử lý dứt điểm trong 8 giờ (ví dụ: sập mạng văn phòng, hỏng server AI chính).
- **Cao (High)**: Xử lý trong 24 giờ (ví dụ: máy tính Requester lỗi không làm việc được).
- **Trung bình / Thấp (Medium / Low)**: Xử lý trong 48 - 72 giờ (ví dụ: yêu cầu cài đặt phần mềm mới, mượn thiết bị).
Quá thời hạn này được gắn cờ "Trễ hạn" (Overdue).

**2. Thứ tự xử lý & Phân loại độ ưu tiên:**
Ưu tiên xử lý theo **Độ ưu tiên (Priority)** trước, cùng độ ưu tiên thì **đến trước làm trước (FIFO)**. Khi tạo ticket, Requester tự đề xuất mức độ: Low, Medium, High, Urgent. IT Support và IT Manager có quyền điều chỉnh lại nếu Requester đánh giá chưa đúng thực tế.

**3. Thông tin bắt buộc khi submit ticket:**
Form tạo ticket nội bộ gồm:
- **Tiêu đề (Title)**: Tóm tắt sự cố/yêu cầu (tối đa 150 ký tự).
- **Danh mục (Category)**: Loại yêu cầu (vd: Lỗi Phần mềm/Hệ điều hành, Sự cố Phần cứng/Mạng, Cấp quyền Tài khoản/VPN, Thiết bị ngoại vi).
- **Mức độ ưu tiên đề xuất (Priority)**: Low / Medium / High / Urgent.
- **Mô tả chi tiết (Description)**: Mô tả lỗi, phòng ban, vị trí ngồi.
- *(Tùy chọn)*: Đính kèm ảnh minh chứng sự cố (chỉ nhận ảnh .png hoặc .jpg, tối đa 5MB / file).

**4. Giới hạn số lượng ticket & Đại diện gửi:**
- Giới hạn cơ bản chống gửi nhầm/spam: tối đa **5 ticket/giờ** và **20 ticket/ngày** cho mỗi Requester.
- Khuyến khích 1 Requester đại diện gửi nếu sự cố chung cả phòng. Nếu gửi trùng lặp, IT Support có thể đóng ticket với lý do Duplicate.

**5. Vòng đời trạng thái, lưu trữ & mở lại ticket:**
- **Các trạng thái**: NEW, PROCESSING, SOLVED, REOPEN, CLOSED, REJECTED, CANCELLED.
  - **NEW**: Mới tạo, nằm trong hàng đợi chung, chưa có người nhận.
  - **PROCESSING**: Đang xử lý, ngay khi IT Support nhận hoặc IT Manager gán.
  - **SOLVED**: Đã xử lý xong, chờ Requester xác nhận.
  - **REOPEN**: Requester mở lại ticket đã SOLVED; ticket vẫn giữ IT Support đã xử lý trước đó.
  - **CLOSED**: Đã đóng.
  - **REJECTED**: IT từ chối ticket.
  - **CANCELLED**: Requester tự hủy.
- **Luồng chính**: NEW -> PROCESSING -> SOLVED -> CLOSED. Nhánh mở lại: SOLVED -> REOPEN -> PROCESSING -> SOLVED.
- **Không tồn tại ticket NEW đã có người nhận**: Ngay khi ticket có IT Support phụ trách, trạng thái bắt buộc chuyển sang PROCESSING.
- **Đóng ticket**: Ticket SOLVED chuyển sang CLOSED khi Requester bấm xác nhận, hoặc **tự động chuyển sang CLOSED sau 48 giờ** nếu Requester không phản hồi (tác vụ nền Celery; chỉ áp dụng cho ticket đang ở SOLVED).
- **Lưu trữ**: Lưu trữ vĩnh viễn (soft delete) trong database để thống kê lịch sử lỗi thiết bị, không xóa cứng.
- **Mở lại ticket (Reopen)**:
  - Trong vòng 48 giờ sau khi SOLVED, nếu sự cố chưa dứt điểm, Requester có thể mở lại. Ticket chuyển sang **REOPEN** và giữ nguyên IT Support đã xử lý trước đó.
  - Ticket REOPEN không tính là PROCESSING. Khi IT Support được gán rảnh (không giữ ticket PROCESSING nào), hệ thống **tự động** chuyển ticket sang PROCESSING: ngay lúc mở lại nếu họ đang rảnh, hoặc ngay khi họ xử lý xong ticket hiện tại. Nếu họ có nhiều ticket REOPEN, ticket có độ ưu tiên cao hơn được chuyển trước; cùng độ ưu tiên thì ticket mở lại sớm hơn được chuyển trước.
  - Trong lúc REOPEN, IT Support được gán hoặc IT Manager có thể chuyển ticket cho IT Support khác (vẫn giữ trạng thái REOPEN). Requester vẫn có thể hủy ticket.
  - Ticket REOPEN **không tính SLA**, không bị gắn cờ Overdue và không tự động đóng. Ticket nằm đó cho tới khi IT Support được gán rảnh (hệ thống tự chuyển về PROCESSING) hoặc Requester hủy.
  - Quá 48h ticket đã tự động CLOSED, Requester phải tạo ticket mới.

**6. Chuyển quyền xử lý (Reassign):**
Được phép! IT Support có thể chuyển giao ticket cho đồng nghiệp khác có chuyên môn phù hợp hơn, hoặc IT Manager chủ động điều chuyển lại. Khi IT Support chuyển ticket, bắt buộc nhập lý do chuyển để người nhận biết vì sao mình nhận ticket (IT Manager chuyển thì không bắt buộc). Người nhận không có bước chấp nhận/từ chối; nếu không phù hợp, họ chuyển tiếp ticket kèm lý do. Thao tác có lưu log lịch sử.

**7. Kiểm tra tính hợp lệ & Quy trình từ chối (Hai giai đoạn xác thực rõ rệt):**
Quy trình kiểm tra tính hợp lệ được phân tách rành mạch thành 2 tầng:
- **Tầng 1 - Hệ thống tự động kiểm tra (Form Validation khi Submit)**:
  - Diễn ra ngay tại thời điểm Requester bấm gửi form tạo ticket.
  - Hệ thống kiểm tra kỹ thuật: Tiêu đề không để trống (tối đa 150 ký tự), bắt buộc chọn Danh mục, mô tả chi tiết, file đính kèm đúng định dạng ảnh .png/.jpg và dung lượng tối đa 5MB / file.
  - Nếu không đạt: Báo lỗi ngay trên giao diện, chặn không cho tạo ticket.
  - Nếu đạt: Ticket chính thức được tạo và đưa vào Hàng đợi chung (NEW).
- **Tầng 2 - IT Support thẩm định nghiệp vụ (Ticket Triage khi tiếp nhận)**:
  - Diễn ra khi IT Support mở ticket ra xem xét: có thể xem trước khi ticket còn trong hàng đợi (NEW) hoặc sau khi đã nhận (PROCESSING).
  - **Trường hợp hợp lệ**: Thông tin sự cố rõ ràng, đúng thẩm quyền hỗ trợ của IT -> IT Support bấm "Nhận xử lý" (nếu chưa nhận), ticket chuyển sang PROCESSING và IT Support bắt tay vào xử lý.
  - **Trường hợp thiếu thông tin**: IT Support viết bình luận yêu cầu Requester cung cấp thêm ảnh/log chi tiết.
  - **Trường hợp không hợp lệ / sai chính sách**: IT Support thực hiện thao tác **Từ chối ticket (Reject)**. Hệ thống **bắt buộc IT Support phải nhập "Lý do từ chối"** (vd: Thiết bị cá nhân không thuộc diện hỗ trợ, chưa có chữ ký duyệt của Trưởng phòng...). Sau đó hệ thống tự động đổi trạng thái sang REJECTED, gửi email giải thích lý do cho Requester và lưu Audit Log.

**8. Cơ chế tiếp nhận và phân phối ticket (Ticket Dispatching & Routing):**
- **Nơi lưu trữ ticket mới**: Khi Requester tạo ticket, ticket KHÔNG gửi đích danh cho bất kỳ ai mà rơi vào **Hàng đợi chung (Shared Ticket Pool / Unassigned Queue)** ở trạng thái NEW.
- **Cơ chế phân phối (Hybrid Dispatching)**:
  1. **IT Support tự nhận (Self-assignment / Pull model)**: Các IT Support vào hàng đợi chung, lọc theo chuyên môn (mạng, phần mềm, phần cứng) và chủ động bấm "Nhận xử lý" (Claim ticket).
  2. **IT Manager điều phối (Manual assignment / Push model)**: IT Manager theo dõi hàng đợi chung, nếu thấy ticket quan trọng/khẩn cấp hoặc IT Support nào đang rảnh, Manager sẽ chủ động gán (Assign) ticket đó cho một IT Support cụ thể.
  - Ở cả hai cách, ngay khi ticket có IT Support phụ trách, ticket rời hàng đợi chung và chuyển sang **PROCESSING**.
- **Giới hạn công việc của IT Support**: Mỗi IT Support có thể xử lý nhiều ticket lần lượt theo thời gian, nhưng chỉ giữ **tối đa 1 ticket PROCESSING tại một thời điểm**. IT Support đang giữ 1 ticket PROCESSING thì không tự nhận, không được gán và không được chuyển thêm ticket. Khi gán hoặc chuyển ticket, IT Manager chỉ chọn trong những IT Support không đang giữ ticket PROCESSING. Ticket REOPEN không tính vào giới hạn này.
- **Phạm vi xem ticket**: IT Support và IT Manager xem được **tất cả ticket** vì đây là nghiệp vụ của họ; với ticket không được gán cho mình, IT Support chỉ xem, không thao tác. Requester chỉ xem được ticket do mình tạo.
- **Cơ cấu quản lý trong MVP**: Trong phạm vi MVP 150 nhân sự, chỉ có **duy nhất 1 IT Manager** phụ trách toàn bộ hệ thống (không chia nhỏ nhiều quản lý theo khu vực/chi nhánh để tránh phức tạp hóa mô hình phân quyền).

**9. Xử lý ticket thiếu thông tin & Kênh trao đổi (Ticket Comments / Activity Thread):**
- **Không yêu cầu tạo lại ticket mới**: Nếu ticket chỉ bị thiếu thông tin nhẹ (ảnh chụp mờ, thiếu mã lỗi, thiếu log), tuyệt đối không Reject bắt người dùng làm lại từ đầu. Thay vào đó, hai bên sẽ trao đổi trực tiếp trên chính ticket đó.
- **Requester tự chỉnh sửa ticket khi còn NEW**: Khi ticket chưa có người nhận, Requester được sửa **tiêu đề, mô tả, danh mục và mức độ ưu tiên** để bổ sung hoặc đính chính thông tin (vẫn áp dụng kiểm tra của Tầng 1). Ở trạng thái NEW, IT Manager cũng được đổi mức độ ưu tiên; từ PROCESSING trở đi (khi ticket chưa kết thúc), chỉ IT Support được gán và IT Manager được đổi mức độ ưu tiên. Khi ticket đã sang PROCESSING trở đi, Requester chỉ bổ sung thông tin qua bình luận.
- **Hình thức trao đổi**: Sử dụng **Chuỗi bình luận hai chiều (Comment Thread)** nằm ngay dưới nội dung ticket (tương tự comment trên GitHub Issue hay Jira), KHÔNG PHẢI cửa sổ chat thời gian thực (không dùng websocket).
- **Quy tắc phân quyền & Khóa bình luận (Comment Permissions & Locking)**:
  - **Khi ticket ở trạng thái Mới (NEW - Chưa có người nhận)**: Mọi IT Support đều có quyền viết bình luận (ví dụ: thẩm định trước, yêu cầu Requester bổ sung ảnh/log mà chưa cần nhận xử lý chính thức). Requester cũng được bình luận phản hồi.
  - **Khi ticket đang xử lý (PROCESSING), được mở lại (REOPEN) & trong 48h sau khi SOLVED**: Để đảm bảo tính tập trung và trách nhiệm, **chỉ duy nhất IT Support đã nhận ticket (Assigned IT Support)** và **Requester tạo ticket** mới có quyền gửi bình luận mới. Các IT Support khác chỉ có quyền xem, không được bình luận xen vào.
  - **Khi ticket đã kết thúc (CLOSED, REJECTED hoặc CANCELLED)**: Hệ thống **tự động khóa hoàn toàn quyền gửi bình luận mới** (ẩn/vô hiệu hóa khung nhập comment).
  - **Lưu trữ & Tra cứu (Read-only)**: Toàn bộ lịch sử trao đổi được lưu trữ vĩnh viễn trong CSDL; Requester, IT Support và Manager vẫn được **xem lại ở chế độ chỉ đọc (Read-only)** để tra cứu lại giải pháp kỹ thuật khi cần.
- **File đính kèm trong bình luận**:
  - Chỉ nhận **ảnh .png hoặc .jpg**.
  - Giới hạn kích thước: Tối đa **5MB / file** để bảo vệ dung lượng server.
- **Hai loại file đính kèm tách biệt**: File đính kèm của ticket (ảnh minh chứng sự cố khi tạo ticket) và file đính kèm của bình luận (ảnh trao đổi trong quá trình xử lý) được lưu ở hai bảng riêng, cùng quy tắc định dạng .png/.jpg và tối đa 5MB / file.

---

## Nhóm 3: Quy tắc & Thông báo
**1. Kênh thông báo:**
- **Trong MVP**: Gửi thông báo qua **Email nội bộ** (khi tạo ticket, khi IT nhận xử lý, khi có bình luận mới, khi trạng thái thay đổi).
- **Giao diện Web**: Hiển thị thông báo Toast ngắn khi thao tác.

**2. Thêm quy tắc xử lý vào hệ thống:**
Cấu hình trực tiếp trong trang quản trị **Django Admin** (do Admin / IT Manager điều chỉnh).

**3. Khung giờ gửi & xử lý ticket:**
- Requester có thể gửi ticket **24/7** từ mạng nội bộ hoặc qua VPN.
- Tính SLA theo số giờ trôi qua liên tục (Elapsed hours).
- Chỉ cho phép Requester có tài khoản nội bộ đăng nhập và gửi ticket, không mở cho bên ngoài.

**4. Hành vi khi ticket gần quá hạn (Escalation):**
Cờ Overdue **được tính tại thời điểm đọc dữ liệu** (thời điểm tạo ticket + thời hạn SLA theo mức độ ưu tiên), không lưu trong CSDL và không cần tác vụ nền quét. Ticket NEW hoặc PROCESSING đã quá hạn được hiển thị cờ Overdue để IT Manager theo dõi; ticket REOPEN không tính SLA. Tác vụ nền Celery Beat chỉ dùng để tự động đóng ticket SOLVED quá 48 giờ (tính từ lần SOLVED gần nhất).

**5. Định dạng thông báo:**
Email nội bộ ngắn gọn, tiêu đề [TicketDesk] [#Mã_Ticket] - [Tiêu đề], tóm tắt nội dung thay đổi và có link truy cập thẳng vào ticket.

---

## Nhóm 4: Phạm vi MVP & Kế hoạch
**1. Phạm vi tính năng MVP (In-Scope):**
1. Xác thực tài khoản nội bộ & phân quyền 3 vai trò (Requester, IT Support, IT Manager).
2. Requester tạo, quản lý và theo dõi danh sách ticket cá nhân.
3. IT Support tiếp nhận, cập nhật trạng thái, bình luận trao đổi và xử lý ticket.
4. Tìm kiếm, lọc ticket theo trạng thái, độ ưu tiên, danh mục.
5. Gửi email thông báo tự động chạy nền qua Celery.
6. Dashboard thống kê cơ bản cho IT Manager (tổng ticket, tỷ lệ xử lý, ticket trễ hạn).

**2. Ngoài phạm vi MVP (Out-of-Scope):**
Chat trực tiếp, App di động, Đăng nhập SSO Google/Microsoft, Tích hợp tổng đài, Đánh giá sao CSAT.

**3. Bàn giao & Nghiệm thu:**
Thực tập sinh triển khai hệ thống lên môi trường chạy thực tế (Docker, VPS) và nghiệm thu bảo vệ đồ án Capstone trước Mentor/Hội đồng.