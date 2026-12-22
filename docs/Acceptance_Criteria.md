# Tiêu chí nghiệm thu dạng Given / When / Then – TicketDesk

Tài liệu này viết tiêu chí nghiệm thu cho 23 user story trong `docs/UserStory.docx`. Mỗi story có 2–4 kịch bản, gồm cả trường hợp lỗi. Các kịch bản này sẽ được dùng để viết test ở tuần 7.

**Dữ liệu dùng trong các kịch bản** (chỉ để minh họa):

| Tài khoản | Vai trò |
|---|---|
| `requester01`, `requester02` | Requester |
| `itsupport01`, `itsupport02` | IT Support |
| `manager01` | IT Manager |

- Mã ticket có dạng `TD-xx`.
- Trạng thái ticket: `NEW`, `PROCESSING`, `SOLVED`, `REOPEN`, `CLOSED`, `REJECTED`, `CANCELLED`.
- Mỗi IT Support chỉ giữ tối đa 1 ticket `PROCESSING` tại một thời điểm.

---

## US01 – Đăng ký

**Story:** Là nhân viên công ty chưa có tài khoản TicketDesk, tôi muốn đăng ký tài khoản bằng email công ty và mật khẩu để có thể gửi yêu cầu hỗ trợ IT và theo dõi các ticket của mình.

```text
Kịch bản 1: Đăng ký thành công
  Given email công ty "an.nguyen@rainscales.com" chưa có trong hệ thống
  When người dùng đăng ký với tên người dùng, email đó, mật khẩu "Matkhau123" và xác nhận mật khẩu khớp
  Then hệ thống tạo tài khoản với vai trò "Requester"
  And chuyển sang màn hình đăng nhập

Kịch bản 2: Email đã được sử dụng
  Given email "an.nguyen@rainscales.com" đã có tài khoản
  When người dùng đăng ký lại với email đó
  Then hệ thống báo lỗi "Email đã được sử dụng"
  And không tạo tài khoản mới

Kịch bản 3: Email không thuộc công ty
  Given người dùng đang ở màn hình đăng ký
  When người dùng đăng ký với email "an.nguyen@gmail.com"
  Then hệ thống từ chối đăng ký vì email không thuộc tên miền công ty

Kịch bản 4: Mật khẩu không đạt yêu cầu
  Given người dùng đang ở màn hình đăng ký
  When người dùng nhập mật khẩu "abc123"
  Then hệ thống báo lỗi mật khẩu phải có tối thiểu 8 ký tự, gồm cả chữ và số
  And không tạo tài khoản
```

## US02 – Đăng nhập

**Story:** Là người dùng đã có tài khoản, tôi muốn đăng nhập bằng email và mật khẩu để sử dụng các chức năng đúng với vai trò của tôi trong hệ thống.

```text
Kịch bản 1: Requester đăng nhập thành công
  Given tài khoản "requester01" đang hoạt động
  When "requester01" đăng nhập với email và mật khẩu đúng
  Then hệ thống chuyển tới trang danh sách ticket của "requester01"

Kịch bản 2: IT Support đăng nhập thành công
  Given tài khoản "itsupport01" đang hoạt động
  When "itsupport01" đăng nhập với email và mật khẩu đúng
  Then hệ thống chuyển tới trang hàng đợi ticket

Kịch bản 3: Sai mật khẩu
  Given tài khoản "requester01" tồn tại
  When "requester01" đăng nhập với mật khẩu sai
  Then hệ thống báo lỗi "Email hoặc mật khẩu không đúng"
  And người dùng vẫn ở màn hình đăng nhập

Kịch bản 4: Tài khoản đã bị vô hiệu hóa
  Given tài khoản "itsupport02" đã bị vô hiệu hóa
  When "itsupport02" đăng nhập với email và mật khẩu đúng
  Then hệ thống không cho đăng nhập
```

## US03 – Đăng xuất

**Story:** Là người dùng đang đăng nhập, tôi muốn đăng xuất khỏi hệ thống để người khác dùng chung máy không truy cập được vào tài khoản của tôi.

```text
Kịch bản 1: Đăng xuất thành công
  Given "requester01" đang đăng nhập
  When "requester01" bấm "Đăng xuất"
  Then phiên làm việc bị hủy ở phía máy chủ
  And hệ thống chuyển về màn hình đăng nhập

Kịch bản 2: Truy cập lại sau khi đăng xuất
  Given "requester01" vừa đăng xuất
  When người dùng mở lại đường dẫn trang "Ticket của tôi"
  Then hệ thống chuyển về màn hình đăng nhập
```

## US04 – Quên mật khẩu

**Story:** Là người dùng đã có tài khoản nhưng quên mật khẩu, tôi muốn đặt lại mật khẩu qua email công ty để lấy lại quyền truy cập mà không phải nhờ IT tạo tài khoản mới.

```text
Kịch bản 1: Gửi liên kết đặt lại mật khẩu
  Given email "an.nguyen@rainscales.com" đã có tài khoản
  When người dùng yêu cầu đặt lại mật khẩu cho email đó
  Then hệ thống gửi liên kết đặt lại mật khẩu tới hộp thư "an.nguyen@rainscales.com"

Kịch bản 2: Email không có trong hệ thống
  Given email "khongtontai@rainscales.com" chưa có tài khoản
  When người dùng yêu cầu đặt lại mật khẩu cho email đó
  Then hệ thống hiển thị cùng thông báo như khi email có tồn tại
  And không gửi email nào

Kịch bản 3: Đặt mật khẩu mới thành công
  Given người dùng mở liên kết đặt lại mật khẩu còn hiệu lực
  When người dùng nhập mật khẩu mới hợp lệ "Matkhaumoi456"
  Then mật khẩu được cập nhật
  And hệ thống chuyển về màn hình đăng nhập

Kịch bản 4: Liên kết đã được dùng
  Given liên kết đặt lại mật khẩu đã được dùng một lần
  When người dùng mở lại liên kết đó
  Then hệ thống báo liên kết không còn hiệu lực
```

## US05 – Đổi mật khẩu

**Story:** Là người dùng đang đăng nhập, tôi muốn đổi mật khẩu hiện tại sang một mật khẩu mới để giữ an toàn cho tài khoản khi nghi ngờ mật khẩu đã bị lộ.

```text
Kịch bản 1: Đổi mật khẩu thành công
  Given "requester01" đang đăng nhập
  When "requester01" nhập đúng mật khẩu hiện tại và mật khẩu mới hợp lệ, xác nhận khớp
  Then hệ thống đổi mật khẩu
  And hiển thị thông báo đổi thành công

Kịch bản 2: Sai mật khẩu hiện tại
  Given "requester01" đang đăng nhập
  When "requester01" nhập sai mật khẩu hiện tại
  Then hệ thống từ chối đổi mật khẩu
  And mật khẩu cũ vẫn được giữ nguyên

Kịch bản 3: Xác nhận mật khẩu không khớp
  Given "requester01" đang đăng nhập
  When "requester01" nhập mật khẩu mới và ô xác nhận khác nhau
  Then hệ thống báo lỗi "Mật khẩu xác nhận không khớp"

Kịch bản 4: Mật khẩu mới trùng mật khẩu hiện tại
  Given "requester01" đang đăng nhập
  When "requester01" nhập mật khẩu mới giống mật khẩu hiện tại
  Then hệ thống từ chối và yêu cầu chọn mật khẩu khác
```

## US06 – Gửi ticket

**Story:** Là Requester gặp sự cố hoặc cần hỗ trợ IT, tôi muốn gửi một ticket mô tả vấn đề của mình để bộ phận IT tiếp nhận và xử lý.

```text
Kịch bản 1: Gửi ticket thành công
  Given "requester01" đang đăng nhập
  When "requester01" gửi ticket với tiêu đề "Máy tính không vào được mạng", danh mục "Phần cứng/Mạng", độ ưu tiên "High" và mô tả chi tiết
  Then hệ thống tạo ticket ở trạng thái "NEW" và đưa vào hàng đợi chung
  And ticket chưa được gán cho ai
  And "requester01" nhận được email xác nhận

Kịch bản 2: Thiếu trường bắt buộc
  Given "requester01" đang ở màn hình tạo ticket
  When "requester01" bỏ trống tiêu đề và bấm gửi
  Then hệ thống báo lỗi ngay trên giao diện
  And không tạo ticket

Kịch bản 3: File đính kèm sai định dạng hoặc quá dung lượng
  Given "requester01" đang ở màn hình tạo ticket
  When "requester01" đính kèm file "log.txt" hoặc ảnh "loi.png" dung lượng 6MB
  Then hệ thống báo file chỉ nhận ảnh .png hoặc .jpg, tối đa 5MB
  And không tạo ticket

Kịch bản 4: Vượt giới hạn gửi ticket
  Given "requester01" đã gửi 5 ticket trong 1 giờ qua
  When "requester01" gửi thêm một ticket
  Then hệ thống từ chối và thông báo đã vượt giới hạn 5 ticket/giờ
```

## US07 – Xem trạng thái ticket đã gửi

**Story:** Là Requester đã gửi ticket, tôi muốn xem danh sách ticket của mình và trạng thái hiện tại của từng ticket để biết yêu cầu đang được xử lý tới đâu mà không phải hỏi trực tiếp IT.

```text
Kịch bản 1: Xem danh sách ticket của mình
  Given "requester01" đã gửi ticket "TD-10" và "TD-11"
  When "requester01" mở trang "Ticket của tôi"
  Then danh sách hiển thị "TD-10" và "TD-11" kèm tiêu đề, danh mục, độ ưu tiên, trạng thái và thời điểm tạo

Kịch bản 2: Xem chi tiết ticket
  Given ticket "TD-10" của "requester01" đang "PROCESSING" và do "itsupport01" xử lý
  When "requester01" mở chi tiết "TD-10"
  Then màn hình hiển thị người xử lý "itsupport01", các bình luận và lịch sử thay đổi trạng thái

Kịch bản 3: Lọc theo trạng thái
  Given "requester01" có ticket ở các trạng thái "NEW", "PROCESSING" và "CLOSED"
  When "requester01" lọc theo trạng thái "PROCESSING"
  Then danh sách chỉ hiển thị các ticket đang "PROCESSING"

Kịch bản 4: Không xem được ticket của người khác
  Given ticket "TD-20" do "requester02" tạo
  When "requester01" truy cập trực tiếp chi tiết "TD-20"
  Then hệ thống từ chối truy cập
```

## US08 – Xác nhận đóng ticket

**Story:** Là Requester có ticket đã được IT xử lý xong, tôi muốn xác nhận sự cố đã được khắc phục để đóng ticket, để ticket được kết thúc và IT biết yêu cầu của tôi đã được giải quyết dứt điểm.

```text
Kịch bản 1: Xác nhận đóng thành công
  Given ticket "TD-12" của "requester01" đang ở trạng thái "SOLVED"
  When "requester01" bấm "Xác nhận đóng"
  Then trạng thái chuyển thành "CLOSED"
  And "itsupport01" nhận được email thông báo

Kịch bản 2: Tự động đóng sau 48 giờ
  Given ticket "TD-13" đã ở trạng thái "SOLVED" được hơn 48 giờ
  And "requester01" không xác nhận cũng không mở lại
  When tác vụ nền định kỳ chạy
  Then trạng thái của "TD-13" chuyển thành "CLOSED"

Kịch bản 3: Không xác nhận được ticket chưa xử lý xong
  Given ticket "TD-14" của "requester01" đang ở trạng thái "PROCESSING"
  When "requester01" mở chi tiết "TD-14"
  Then không có nút "Xác nhận đóng"
  And trạng thái vẫn là "PROCESSING"
```

## US09 – Mở lại ticket

**Story:** Là Requester có ticket đã được đánh dấu xử lý xong, tôi muốn mở lại ticket khi sự cố vẫn chưa được khắc phục để IT tiếp tục xử lý mà tôi không phải tạo ticket mới và mô tả lại từ đầu.

```text
Kịch bản 1: Mở lại trong vòng 48 giờ
  Given ticket "TD-12" của "requester01" chuyển sang "SOLVED" cách đây 10 giờ, do "itsupport01" xử lý
  And "itsupport01" đang giữ ticket "TD-73" ở trạng thái "PROCESSING"
  When "requester01" bấm "Mở lại" và ghi chú "Mạng vẫn chập chờn"
  Then trạng thái chuyển thành "REOPEN"
  And người xử lý vẫn là "itsupport01"
  And "itsupport01" nhận được email thông báo ticket được mở lại

Kịch bản 2: Quá 48 giờ
  Given ticket "TD-13" đã tự động chuyển sang "CLOSED" sau 48 giờ ở "SOLVED"
  When "requester01" mở chi tiết "TD-13"
  Then không có nút "Mở lại"
  And "requester01" phải tạo ticket mới nếu sự cố tái diễn

Kịch bản 3: Lịch sử ghi nhận việc mở lại
  Given ticket "TD-12" vừa được "requester01" mở lại
  When "itsupport01" xem lịch sử của "TD-12"
  Then lịch sử có dòng trạng thái "REOPEN" kèm thời điểm mở lại

Kịch bản 4: Ticket REOPEN không tính SLA
  Given ticket "TD-12" đã ở trạng thái "REOPEN" được 5 ngày
  When "itsupport01" xem danh sách ticket và tác vụ nền tự động đóng ticket chạy
  Then "TD-12" không bị gắn cờ "Overdue"
  And trạng thái vẫn là "REOPEN"
```

## US10 – Hủy ticket

**Story:** Là Requester đã gửi ticket, tôi muốn hủy ticket khi sự cố đã tự hết hoặc tôi gửi nhầm để IT không mất thời gian xử lý một yêu cầu không còn cần thiết.

```text
Kịch bản 1: Hủy ticket đang trong hàng đợi
  Given ticket "TD-15" của "requester01" đang ở trạng thái "NEW"
  When "requester01" bấm "Hủy ticket" và xác nhận
  Then trạng thái chuyển thành "CANCELLED"
  And "TD-15" không còn trong hàng đợi chung

Kịch bản 2: Hủy ticket đã có người xử lý
  Given ticket "TD-16" của "requester01" đang "PROCESSING" do "itsupport01" xử lý
  When "requester01" hủy ticket
  Then trạng thái chuyển thành "CANCELLED"
  And "itsupport01" nhận được email thông báo ticket đã bị hủy

Kịch bản 3: Không hủy được ticket đã xử lý xong
  Given ticket "TD-12" của "requester01" đang ở trạng thái "SOLVED"
  When "requester01" mở chi tiết "TD-12"
  Then không có nút "Hủy ticket"
  And trạng thái không thay đổi
```

## US11 – Xem danh sách ticket trong hàng đợi

**Story:** Là IT Support hoặc IT Manager, tôi muốn xem danh sách các ticket đang chờ trong hàng đợi chung để biết có những yêu cầu nào cần được tiếp nhận.

```text
Kịch bản 1: Sắp xếp theo độ ưu tiên rồi thời gian
  Given hàng đợi có "TD-30" (Medium, tạo lúc 8:00), "TD-31" (Urgent, tạo lúc 9:00) và "TD-32" (Medium, tạo lúc 7:00)
  When "itsupport01" mở trang "Hàng đợi"
  Then thứ tự hiển thị là "TD-31", "TD-32", "TD-30"

Kịch bản 2: Lọc theo danh mục
  Given hàng đợi có ticket thuộc nhiều danh mục
  When "itsupport01" lọc theo danh mục "Phần cứng/Mạng"
  Then danh sách chỉ hiển thị ticket thuộc danh mục "Phần cứng/Mạng"

Kịch bản 3: Ticket trễ hạn được gắn cờ
  Given ticket "TD-33" mức "High" đã nằm trong hàng đợi hơn 24 giờ
  When "manager01" mở trang "Hàng đợi"
  Then "TD-33" được gắn cờ "Overdue"

Kịch bản 4: Requester không vào được hàng đợi
  Given "requester01" đang đăng nhập
  When "requester01" truy cập trang "Hàng đợi"
  Then hệ thống từ chối truy cập
```

## US12 – Nhận ticket từ hàng đợi

**Story:** Là IT Support, tôi muốn tự nhận một ticket từ hàng đợi chung để chủ động xử lý các yêu cầu phù hợp với chuyên môn của mình.

```text
Kịch bản 1: Nhận ticket thành công
  Given ticket "TD-40" đang ở trạng thái "NEW" trong hàng đợi
  When "itsupport01" bấm "Nhận xử lý" trên "TD-40"
  Then người xử lý của "TD-40" là "itsupport01"
  And trạng thái chuyển thành "PROCESSING"
  And "TD-40" rời khỏi hàng đợi chung
  And Requester của "TD-40" nhận được email thông báo

Kịch bản 2: Hai người cùng nhận một ticket
  Given ticket "TD-41" đang ở trạng thái "NEW"
  When "itsupport01" và "itsupport02" cùng bấm "Nhận xử lý", "itsupport01" bấm trước
  Then người xử lý của "TD-41" là "itsupport01"
  And "itsupport02" nhận thông báo "Ticket đã có người nhận"

Kịch bản 3: Ticket đã có người xử lý
  Given ticket "TD-42" đang "PROCESSING" do "itsupport02" xử lý
  When "itsupport01" cố nhận "TD-42"
  Then hệ thống báo lỗi "Ticket đã có người nhận"
  And ticket không thay đổi

Kịch bản 4: IT Support đang giữ một ticket khác
  Given "itsupport01" đang giữ ticket "TD-40" ở trạng thái "PROCESSING"
  And ticket "TD-45" đang ở trạng thái "NEW"
  When "itsupport01" bấm "Nhận xử lý" trên "TD-45"
  Then hệ thống báo cần xử lý xong ticket đang giữ trước khi nhận ticket mới
  And "TD-45" vẫn ở trạng thái "NEW" trong hàng đợi
```

## US13 – Kiểm tra tính hợp lệ của ticket

**Story:** Là IT Support, tôi muốn thẩm định nội dung ticket trước khi bắt tay vào xử lý để không mất thời gian vào các yêu cầu thiếu thông tin hoặc không thuộc phạm vi hỗ trợ của IT.

```text
Kịch bản 1: Ticket hợp lệ
  Given ticket "TD-50" ở trạng thái "NEW" có mô tả rõ ràng, đúng phạm vi hỗ trợ
  When "itsupport01" xem xét và bấm "Nhận xử lý"
  Then trạng thái chuyển thành "PROCESSING"
  And người xử lý là "itsupport01"

Kịch bản 2: Ticket thiếu thông tin khi còn trong hàng đợi
  Given ticket "TD-51" ở trạng thái "NEW" có ảnh chụp lỗi bị mờ
  When "itsupport02" bình luận "Bạn gửi lại ảnh chụp rõ hơn giúp mình"
  Then bình luận hiển thị trên "TD-51"
  And Requester nhận được email thông báo
  And trạng thái vẫn là "NEW"

Kịch bản 3: Ticket không hợp lệ
  Given ticket "TD-52" đang "PROCESSING" do "itsupport01" xử lý, yêu cầu sửa laptop cá nhân
  When "itsupport01" từ chối với lý do "Thiết bị cá nhân không thuộc diện hỗ trợ"
  Then trạng thái chuyển thành "REJECTED"

Kịch bản 4: IT Support khác không thẩm định ticket đang được xử lý
  Given ticket "TD-53" đang "PROCESSING" do "itsupport01" xử lý
  When "itsupport02" mở "TD-53"
  Then "itsupport02" chỉ xem được, không bình luận hay từ chối được
```

## US14 – Bình luận trao đổi trên ticket

**Story:** Là Requester hoặc IT Support, tôi muốn trao đổi qua chuỗi bình luận ngay bên dưới nội dung ticket để bổ sung thông tin còn thiếu trên chính ticket đó mà không phải tạo lại ticket mới.

```text
Kịch bản 1: Trao đổi khi ticket đang xử lý
  Given ticket "TD-60" của "requester01" đang "PROCESSING" do "itsupport01" xử lý
  When "requester01" bình luận "Mình gửi thêm ảnh lỗi" kèm ảnh "loi.png" 1MB
  Then bình luận hiển thị trên "TD-60" kèm tên "requester01" và ảnh đính kèm
  And "itsupport01" nhận được email thông báo có bình luận mới

Kịch bản 2: IT Support không được gán chỉ được xem
  Given ticket "TD-60" đang "PROCESSING" do "itsupport01" xử lý
  When "itsupport02" mở "TD-60"
  Then "itsupport02" xem được các bình luận
  And khung nhập bình luận không hiển thị với "itsupport02"

Kịch bản 3: Khóa bình luận khi ticket đã kết thúc
  Given ticket "TD-61" ở trạng thái "CLOSED"
  When "requester01" mở "TD-61"
  Then khung nhập bình luận bị khóa
  And lịch sử bình luận vẫn hiển thị ở chế độ chỉ đọc

Kịch bản 4: Ảnh đính kèm sai định dạng
  Given ticket "TD-60" đang "PROCESSING"
  When "itsupport01" bình luận kèm file "huongdan.pdf"
  Then hệ thống báo bình luận chỉ nhận ảnh .png hoặc .jpg, tối đa 5MB
  And bình luận không được gửi
```

## US15 – Thay đổi trạng thái ticket đã nhận

**Story:** Là IT Support đang xử lý ticket, tôi muốn cập nhật trạng thái ticket theo tiến độ công việc để Requester và IT Manager nắm được tình hình xử lý.

```text
Kịch bản 1: Đánh dấu đã xử lý xong
  Given ticket "TD-70" đang "PROCESSING" do "itsupport01" xử lý
  When "itsupport01" chuyển trạng thái sang "SOLVED"
  Then trạng thái chuyển thành "SOLVED"
  And lịch sử ghi nhận thay đổi
  And Requester nhận được email thông báo, có 48 giờ để mở lại

Kịch bản 2: IT Support không tự đóng ticket
  Given ticket "TD-71" đang "SOLVED" do "itsupport01" xử lý
  When "itsupport01" cố chuyển sang "CLOSED"
  Then hệ thống từ chối bước chuyển này
  And trạng thái vẫn là "SOLVED"

Kịch bản 3: Không đổi được trạng thái ticket của người khác
  Given ticket "TD-72" đang "PROCESSING" do "itsupport02" xử lý
  When "itsupport01" cố chuyển "TD-72" sang "SOLVED"
  Then hệ thống từ chối
  And trạng thái không thay đổi

Kịch bản 4: IT Support chủ động tiếp tục xử lý ticket được mở lại
  Given ticket "TD-12" đang "REOPEN" và được gán cho "itsupport01"
  And "itsupport01" đang giữ ticket "TD-73" ở trạng thái "PROCESSING"
  When "itsupport01" bấm "Tiếp tục xử lý" trên "TD-12"
  Then hệ thống báo cần xử lý xong ticket đang giữ trước
  And "TD-12" vẫn ở trạng thái "REOPEN"
  When "itsupport01" chuyển "TD-73" sang "SOLVED"
  Then "TD-12" vẫn ở trạng thái "REOPEN"
  When "itsupport01" bấm "Tiếp tục xử lý" trên "TD-12"
  Then trạng thái của "TD-12" chuyển thành "PROCESSING"
  And "requester01" nhận được email thông báo ticket đang được xử lý lại
```

## US16 – Chỉ định IT Support nhận ticket

**Story:** Là IT Manager, tôi muốn gán một ticket trong hàng đợi cho một IT Support cụ thể để các ticket khẩn cấp hoặc quan trọng được xử lý kịp thời.

```text
Kịch bản 1: Gán thành công
  Given ticket "TD-42" đang ở trạng thái "NEW"
  When "manager01" gán "TD-42" cho "itsupport01"
  Then người xử lý của "TD-42" là "itsupport01"
  And trạng thái chuyển thành "PROCESSING"
  And "itsupport01" nhận được email thông báo

Kịch bản 2: Không gán được ticket đã có người xử lý
  Given ticket "TD-43" đang "PROCESSING" do "itsupport02" xử lý
  When "manager01" gán "TD-43" cho "itsupport01"
  Then hệ thống báo ticket đã có người xử lý, cần dùng chức năng chuyển người thực hiện
  And ticket không thay đổi

Kịch bản 3: Không gán cho tài khoản đã vô hiệu hóa
  Given tài khoản "itsupport02" đã bị vô hiệu hóa
  When "manager01" mở danh sách IT Support để gán "TD-44"
  Then "itsupport02" không có trong danh sách

Kịch bản 4: Chỉ hiển thị IT Support đang rảnh
  Given "itsupport01" đang giữ ticket "TD-40" ở trạng thái "PROCESSING"
  And "itsupport02" không giữ ticket "PROCESSING" nào
  When "manager01" mở danh sách IT Support để gán "TD-46"
  Then danh sách chỉ có "itsupport02"
```

## US17 – Thay đổi mức độ ưu tiên của ticket

**Story:** Là IT Support hoặc IT Manager, tôi muốn điều chỉnh mức độ ưu tiên mà Requester đã đề xuất để thứ tự xử lý phản ánh đúng mức độ nghiêm trọng thực tế của sự cố.

```text
Kịch bản 1: IT Manager nâng độ ưu tiên
  Given ticket "TD-80" đang "PROCESSING", mức "Low"
  When "manager01" đổi mức ưu tiên thành "Urgent"
  Then mức ưu tiên của "TD-80" là "Urgent"
  And thời hạn SLA được tính lại theo mức "Urgent"

Kịch bản 2: IT Support đổi ưu tiên ticket mình đang xử lý
  Given ticket "TD-81" đang "PROCESSING" do "itsupport01" xử lý, mức "High"
  When "itsupport01" đổi mức ưu tiên thành "Medium"
  Then mức ưu tiên của "TD-81" là "Medium"

Kịch bản 3: IT Support không đổi được ticket của người khác
  Given ticket "TD-82" đang "PROCESSING" do "itsupport02" xử lý
  When "itsupport01" cố đổi mức ưu tiên của "TD-82"
  Then hệ thống từ chối
  And mức ưu tiên không thay đổi
```

## US18 – Từ chối ticket

**Story:** Là IT Support hoặc IT Manager, tôi muốn từ chối một ticket không hợp lệ kèm lý do để Requester hiểu vì sao yêu cầu không được xử lý.

```text
Kịch bản 1: Từ chối thành công
  Given ticket "TD-52" đang "PROCESSING" do "itsupport01" xử lý
  When "itsupport01" từ chối với lý do "Chưa có chữ ký duyệt của Trưởng phòng"
  Then trạng thái chuyển thành "REJECTED"
  And Requester nhận được email kèm lý do từ chối
  And lý do từ chối được lưu trên ticket
  And lịch sử có dòng trạng thái "REJECTED" kèm thời điểm

Kịch bản 2: Bỏ trống lý do
  Given ticket "TD-54" đang "PROCESSING" do "itsupport01" xử lý
  When "itsupport01" bấm từ chối mà không nhập lý do
  Then hệ thống báo lỗi lý do từ chối là bắt buộc
  And trạng thái không thay đổi

Kịch bản 3: Từ chối ticket trùng lặp
  Given ticket "TD-55" mô tả cùng sự cố với ticket "TD-50" đã có
  When "manager01" từ chối "TD-55" với lý do "Duplicate"
  Then trạng thái của "TD-55" chuyển thành "REJECTED"
```

## US19 – Chuyển người thực hiện ticket

**Story:** Là IT Support hoặc IT Manager, tôi muốn chuyển ticket sang một IT Support khác để ticket được xử lý bởi người có chuyên môn phù hợp hơn.

```text
Kịch bản 1: IT Support chuyển ticket cho đồng nghiệp
  Given ticket "TD-90" đang "PROCESSING" do "itsupport01" xử lý
  When "itsupport01" chuyển "TD-90" cho "itsupport02" với ghi chú "Lỗi mạng, cần người chuyên mạng"
  Then người xử lý của "TD-90" là "itsupport02"
  And "itsupport02" nhận được email thông báo
  And lịch sử ghi lại người chuyển, người nhận và thời điểm chuyển

Kịch bản 2: IT Manager điều chuyển ticket
  Given ticket "TD-91" đang "PROCESSING" do "itsupport02" xử lý
  When "manager01" chuyển "TD-91" cho "itsupport01"
  Then người xử lý của "TD-91" là "itsupport01"

Kịch bản 3: IT Support không chuyển được ticket của người khác
  Given ticket "TD-92" đang "PROCESSING" do "itsupport02" xử lý
  When "itsupport01" cố chuyển "TD-92"
  Then hệ thống từ chối
  And người xử lý không thay đổi

Kịch bản 4: IT Support bỏ trống lý do chuyển
  Given ticket "TD-93" đang "PROCESSING" do "itsupport01" xử lý
  When "itsupport01" chuyển "TD-93" cho "itsupport02" mà không nhập lý do
  Then hệ thống báo "Vui lòng nhập lý do chuyển ticket"
  And người xử lý vẫn là "itsupport01"
```

## US20 – Xem lịch sử ticket đã xử lý

**Story:** Là IT Support, tôi muốn xem lại các ticket tôi đã xử lý để tra cứu cách đã giải quyết các sự cố tương tự trước đây.

```text
Kịch bản 1: Xem lịch sử của mình
  Given "itsupport01" đã xử lý "TD-70" (SOLVED), "TD-61" (CLOSED) và "TD-52" (REJECTED)
  When "itsupport01" mở trang "Lịch sử xử lý"
  Then danh sách hiển thị đủ ba ticket trên

Kịch bản 2: Xem chi tiết ticket đã xử lý
  Given "TD-61" nằm trong lịch sử của "itsupport01"
  When "itsupport01" mở "TD-61"
  Then màn hình hiển thị toàn bộ bình luận và lịch sử thay đổi ở chế độ chỉ đọc

Kịch bản 3: Không thấy ticket của người khác
  Given "itsupport02" đã xử lý ticket "TD-91"
  When "itsupport01" mở trang "Lịch sử xử lý"
  Then "TD-91" không có trong danh sách
```

## US21 – Xem lịch sử ticket đã xử lý bởi các IT Support

**Story:** Là IT Manager, tôi muốn xem lịch sử ticket đã xử lý của từng IT Support để đánh giá khối lượng công việc và mức độ đáp ứng SLA của đội IT.

```text
Kịch bản 1: Xem toàn bộ lịch sử
  Given "itsupport01" và "itsupport02" đều đã xử lý ticket
  When "manager01" mở trang lịch sử xử lý
  Then danh sách hiển thị ticket của cả hai, kèm người xử lý và thời gian xử lý

Kịch bản 2: Lọc theo một IT Support
  Given lịch sử có ticket của "itsupport01" và "itsupport02"
  When "manager01" lọc theo "itsupport02"
  Then danh sách chỉ hiển thị ticket do "itsupport02" xử lý

Kịch bản 3: Đánh dấu ticket trễ hạn
  Given ticket "TD-33" được xử lý xong sau thời hạn SLA
  When "manager01" xem lịch sử
  Then "TD-33" được đánh dấu "Overdue"

Kịch bản 4: IT Support không xem được lịch sử của cả đội
  Given "itsupport01" đang đăng nhập
  When "itsupport01" truy cập trang lịch sử của toàn đội
  Then hệ thống từ chối truy cập
```

## US22 – Quản lý IT Support

**Story:** Là IT Manager, tôi muốn thêm, cập nhật và vô hiệu hóa tài khoản IT Support để đội IT trên hệ thống luôn khớp với nhân sự thực tế.

```text
Kịch bản 1: Cấp vai trò IT Support
  Given tài khoản "requester02" là nhân viên mới của phòng IT
  When "manager01" cấp vai trò "IT Support" cho "requester02"
  Then "requester02" truy cập được trang "Hàng đợi" và nhận được ticket

Kịch bản 2: Vô hiệu hóa tài khoản IT Support
  Given "itsupport02" không còn làm việc ở phòng IT và không có ticket đang xử lý
  When "manager01" vô hiệu hóa tài khoản "itsupport02"
  Then "itsupport02" không đăng nhập được
  And "itsupport02" không còn trong danh sách để gán ticket
  And lịch sử ticket "itsupport02" đã xử lý vẫn được giữ nguyên

Kịch bản 3: Vô hiệu hóa khi còn ticket đang xử lý
  Given "itsupport02" đang xử lý ticket "TD-91" ở trạng thái "PROCESSING"
  When "manager01" vô hiệu hóa tài khoản "itsupport02"
  Then hệ thống yêu cầu chuyển "TD-91" cho IT Support khác trước
```

## US23 – Chỉnh sửa ticket

**Story:** Là Requester, tôi muốn chỉnh sửa tiêu đề, mô tả, danh mục và mức độ ưu tiên của ticket mình đã gửi khi ticket chưa có người nhận để IT Support nhận được thông tin chính xác ngay từ đầu.

```text
Kịch bản 1: Sửa ticket còn trong hàng đợi
  Given "requester01" đã gửi ticket "TD-95" đang ở trạng thái "NEW"
  When "requester01" sửa mô tả thành "Đã thử cắm lại nguồn nhưng đèn vẫn báo đỏ" và lưu
  Then ticket "TD-95" hiển thị mô tả mới

Kịch bản 2: Không sửa được khi ticket đã có người nhận
  Given ticket "TD-96" của "requester01" đang "PROCESSING" do "itsupport01" xử lý
  When "requester01" cố sửa tiêu đề của "TD-96"
  Then hệ thống từ chối với thông báo "Ticket đã có người nhận, không thể chỉnh sửa"
  And nội dung ticket không thay đổi

Kịch bản 3: Đổi mức độ ưu tiên khi ticket còn NEW
  Given "requester01" đã gửi ticket "TD-97" đang ở trạng thái "NEW", mức "Low"
  When "requester01" đổi mức ưu tiên của "TD-97" thành "High" và lưu
  Then mức ưu tiên của "TD-97" là "High"
  And thời hạn SLA được tính lại theo mức "High"
  And "TD-97" được xếp lại vị trí trong hàng đợi

Kịch bản 4: Không sửa được ticket của người khác
  Given ticket "TD-98" do "requester02" gửi đang ở trạng thái "NEW"
  When "requester01" cố mở trang chỉnh sửa "TD-98"
  Then hệ thống báo không tìm thấy ticket
```
