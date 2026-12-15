
# Chức năng báo cáo tin đăng vi phạm

## 1. Mục tiêu

Cho phép người thuê báo cáo các tin đăng có dấu hiệu
sai sự thật, lừa đảo hoặc không còn chính xác.

Báo cáo được chuyển đến quản trị viên để xem xét,
góp phần nâng cao chất lượng dữ liệu của hệ thống.

## 2. Đối tượng sử dụng

- Người dùng chưa đăng nhập.
- Người dùng đã đăng nhập.
- Quản trị viên tiếp nhận và xử lý báo cáo.

## 3. Luồng nghiệp vụ

1. Người dùng mở trang chi tiết phòng trọ.
2. Nhấn nút báo cáo tin đăng.
3. Chọn lý do báo cáo.
4. Nhập mô tả bổ sung nếu cần.
5. Hệ thống kiểm tra dữ liệu.
6. Hệ thống kiểm tra lịch sử báo cáo trên trình duyệt.
7. Frontend gửi yêu cầu đến API.
8. Backend xác nhận phòng tồn tại và lưu báo cáo.
9. Báo cáo được tạo với trạng thái pending.
10. Quản trị viên xem xét và xử lý.

## 4. API gửi báo cáo

- Method: POST
- Endpoint: /api/reports
- Success status: 201 Created

Request:

- fact_id: UUID của phòng trọ.
- reporter_session_id: ID phiên người dùng.
- reason: Lý do, từ 3 đến 100 ký tự.
- description: Mô tả bổ sung, tối đa 1000 ký tự.

Response:

- report_id: Mã báo cáo.
- fact_id: Mã phòng trọ.
- reporter_session_id: Mã phiên.
- reason: Lý do báo cáo.
- description: Nội dung bổ sung.
- status: Trạng thái xử lý.
- created_at: Thời gian tạo báo cáo.

## 5. Trạng thái báo cáo

- pending: Đang chờ xử lý.
- reviewed: Đã được xem xét.
- resolved: Đã xử lý.
- dismissed: Báo cáo bị bác bỏ.

## 6. Quy tắc validation

- Mã phòng phải đúng định dạng UUID.
- Lý do phải thuộc danh sách được hỗ trợ.
- Lý do phải có từ 3 đến 100 ký tự.
- Mô tả không vượt quá 1000 ký tự.
- Nếu chọn lý do khác thì bắt buộc nhập mô tả.
- Phiên người dùng phải hợp lệ trước khi gửi.
- Không gửi đồng thời nhiều yêu cầu từ cùng biểu mẫu.

## 7. Hạn chế báo cáo trùng

Frontend lưu dấu báo cáo thành công theo mã phòng
và mã phiên người dùng trong Local Storage.

Đây là cơ chế hạn chế báo cáo lặp trên trình duyệt,
không phải ràng buộc chống trùng tại Backend.

## 8. Phạm vi triển khai

- Tái sử dụng API và database hiện có.
- Không yêu cầu đăng nhập bắt buộc.
- Không tự động ẩn tin đăng sau khi gửi báo cáo.
- Quyết định xử lý thuộc quyền quản trị viên.
- Kiểm thử tích hợp thực hiện ở giai đoạn cuối.
