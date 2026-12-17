# TEST PLAN – KIỂM THỬ HỆ THỐNG SMARTEDU

## 1. Mục tiêu

Tài liệu xác định chiến lược, phạm vi và tiêu chí kiểm thử SmartEdu, tập trung vào tính đúng đắn nghiệp vụ, bảo mật, quyền truy cập, tính toàn vẹn dữ liệu và sự phối hợp giữa các thành phần.

## 2. Phạm vi kiểm thử

### 2.1. Thành phần

- Frontend.
- Backend API.
- AI Service.
- Worker và các tác vụ nền.
- Cơ sở dữ liệu.
- Cơ chế xác thực và phân quyền.
- Hệ thống gợi ý khóa học M0/M1/M2.
- Skill Taxonomy, Intake Test và Explanation Verification.

### 2.2. Ngoài phạm vi

- Kiểm thử tải quy mô lớn nếu chưa có môi trường triển khai phù hợp.
- Kiểm thử xâm nhập chuyên sâu khi chưa được cấp phép.
- Đánh giá hiệu quả mô hình trên dữ liệu chưa được gán nhãn thật.
- Kiểm thử các dịch vụ bên thứ ba khi không có tài khoản hoặc sandbox.

## 3. Chiến lược kiểm thử

| Loại kiểm thử | Mục tiêu | Phương pháp |
|---|---|---|
| Unit Testing | Kiểm tra từng hàm/module | pytest hoặc unittest |
| Integration Testing | Kiểm tra giao tiếp service | API test |
| API Testing | Kiểm tra request/response | HTTP client hoặc pytest |
| RBAC Testing | Kiểm tra quyền truy cập | Tài khoản theo role |
| Data Validation | Kiểm tra dữ liệu đầu vào | JSON/schema/DB tests |
| Regression Testing | Phát hiện lỗi phát sinh | Chạy lại test cũ |
| UX Testing | Đánh giá trải nghiệm | Quan sát người dùng |

## 4. Môi trường kiểm thử

| Thành phần | Giá trị |
|---|---|
| Hệ điều hành | Windows hoặc môi trường CI tương ứng |
| Backend | Theo cấu hình dự án |
| AI Service | Theo cấu hình dự án |
| Worker | Theo cấu hình dự án |
| Database | Database test riêng |
| Công cụ | pytest, unittest, HTTP client |
| Dữ liệu | Fixture hoặc dữ liệu test đã được phê duyệt |

Không sử dụng dữ liệu production hoặc thông tin cá nhân thật trong test nếu chưa được cho phép.

## 5. Invariants cần bảo đảm

Các invariant dưới đây là yêu cầu kiểm tra ở mức thiết kế; phải đối chiếu với implementation thực tế trước khi kết luận.

| ID | Invariant | Điều kiện |
|---|---|---|
| INV-01 | ID kỹ năng duy nhất | Không có skill_id trùng |
| INV-02 | DAG không có chu trình | Prerequisite graph là DAG |
| INV-03 | Tham chiếu kỹ năng hợp lệ | Mọi skill_id được tham chiếu tồn tại |
| INV-04 | Nhãn Ground Truth hợp lệ | Chỉ nhận nhãn theo rubric và schema hiện hành |
| INV-05 | Không đưa dữ liệu thiếu căn cứ vào benchmark | Pair thiếu evidence phải được review |
| INV-06 | Explanation có căn cứ | Claim phải có source_fields và được đối chiếu |
| INV-07 | RBAC được áp dụng | User không có quyền không được truy cập chức năng |
| INV-08 | Dữ liệu cá nhân được bảo vệ | Không để lộ thông tin nhạy cảm qua log/response |
| INV-09 | Worker xử lý lỗi an toàn | Lỗi task không làm hỏng trạng thái dữ liệu |
| INV-10 | Retry không gây tác dụng phụ lặp | Chỉ áp dụng với task được thiết kế idempotent |

## 6. RBAC Test Cases

Các role phải lấy từ cấu hình và mã nguồn thực tế của dự án. Không giả định tên role nếu repository chưa xác nhận.

| ID | Kiểm thử | Kết quả mong đợi |
|---|---|---|
| RBAC-01 | Request không có token truy cập endpoint yêu cầu đăng nhập | Bị từ chối |
| RBAC-02 | Token không hợp lệ | Bị từ chối |
| RBAC-03 | Token hết hạn | Bị từ chối hoặc yêu cầu xác thực lại |
| RBAC-04 | Student truy cập chức năng chỉ dành cho Admin | Bị từ chối |
| RBAC-05 | Lecturer truy cập dữ liệu ngoài phạm vi được phép | Bị từ chối |
| RBAC-06 | Admin thực hiện chức năng được cấp quyền | Thành công |
| RBAC-07 | User sửa ID tài nguyên sang tài nguyên người khác | Không được truy cập |
| RBAC-08 | User gửi role giả trong request body | Server không tin role do client tự khai báo |
| RBAC-09 | User truy cập tài nguyên đã bị vô hiệu hóa | Bị từ chối theo chính sách |
| RBAC-10 | User không có quyền gọi API quản trị | Bị từ chối |

## 7. Test Cases dữ liệu và nghiệp vụ

| ID | Kiểm thử | Kết quả mong đợi |
|---|---|---|
| DATA-01 | Request thiếu trường bắt buộc | Validation error |
| DATA-02 | Request chứa kiểu dữ liệu sai | Validation error |
| DATA-03 | JSON sai định dạng | Request bị từ chối an toàn |
| DATA-04 | Skill ID không tồn tại | Không được chấp nhận |
| DATA-05 | Prerequisite có chu trình | Validator phát hiện |
| DATA-06 | Ground Truth có label ngoài rubric | Validator báo lỗi |
| DATA-07 | Explanation claim thiếu bằng chứng | Không được đánh giá là CORRECT |
| DATA-08 | Dữ liệu rỗng | Xử lý theo chính sách null/empty |
| DATA-09 | Dữ liệu trùng | Không tạo bản ghi sai hoặc đếm trùng |
| DATA-10 | Trường tùy chọn không có | Xử lý theo schema, không crash |

## 8. AI Service Test Cases

| ID | Kiểm thử | Kết quả mong đợi |
|---|---|---|
| AI-01 | M0 nhận hồ sơ hợp lệ | Trả kết quả đúng contract |
| AI-02 | M1 nhận hồ sơ hợp lệ | Trả kết quả đúng contract |
| AI-03 | M2 nhận hồ sơ hợp lệ | Trả kết quả đúng contract |
| AI-04 | Hồ sơ không có kỹ năng hiện tại | Xử lý theo chính sách null |
| AI-05 | Skill ID không tồn tại | Báo lỗi hoặc xử lý theo contract |
| AI-06 | Không có candidate phù hợp | Trả danh sách rỗng hoặc trạng thái được quy định |
| AI-07 | Candidate vi phạm hard constraint | Không được đề xuất |
| AI-08 | Explanation thiếu claim | Validator phát hiện |
| AI-09 | Explanation claim không khớp dữ liệu nguồn | Ghi nhận lỗi |
| AI-10 | Mô hình không khả dụng | Xử lý lỗi an toàn, không giả kết quả |

## 9. Worker Test Cases

| ID | Kiểm thử | Kết quả mong đợi |
|---|---|---|
| WRK-01 | Task nhận đầu vào hợp lệ | Xử lý thành công |
| WRK-02 | Task nhận đầu vào rỗng | Xử lý theo chính sách |
| WRK-03 | Task nhận file không hỗ trợ | Báo lỗi rõ ràng |
| WRK-04 | Task gặp lỗi khi đọc file | Không làm hỏng trạng thái |
| WRK-05 | Task được retry | Không tạo tác dụng phụ ngoài ý muốn |
| WRK-06 | Văn bản có nhiều trang | Không mất nội dung |
| WRK-07 | Văn bản có đoạn trùng lặp | Không tự ý loại nội dung hợp lệ |
| WRK-08 | Task xử lý nhiều chunk | Giữ đúng thứ tự và metadata |
| WRK-09 | Dữ liệu embedding không hợp lệ | Không lưu vector sai |
| WRK-10 | Worker không kết nối được dependency | Ghi lỗi và phục hồi theo chính sách |

## 10. Bug Report Template

| Trường | Nội dung |
|---|---|
| Bug ID | BUG-XXX |
| Tiêu đề | Mô tả ngắn |
| Môi trường | OS, version, service |
| Tiền điều kiện | Trạng thái trước test |
| Các bước tái hiện | Step-by-step |
| Kết quả thực tế | Actual result |
| Kết quả mong đợi | Expected result |
| Mức độ | Critical / High / Medium / Low |
| Bằng chứng | Log, screenshot, request |
| Trạng thái | Open / In Progress / Fixed / Retest / Closed |

## 11. Entry Criteria

- Mã nguồn được checkout đúng phiên bản.
- Môi trường test đã cấu hình.
- Dependencies cần thiết đã cài đặt.
- Có database hoặc fixture test.
- Các biến môi trường cần thiết đã được thiết lập.
- Không sử dụng nhầm dữ liệu production.

## 12. Exit Criteria

- Tất cả test bắt buộc đã được thực hiện hoặc có lý do Blocked.
- Không còn lỗi Critical chưa xử lý.
- Lỗi High phải có quyết định chấp nhận rủi ro hoặc kế hoạch sửa.
- Regression tests được chạy lại.
- Test report ghi rõ Passed, Failed, Skipped và Blocked.
- Không tuyên bố đạt nếu chưa có bằng chứng.

## 13. Báo cáo kiểm thử

| Chỉ tiêu | Kết quả |
|---|---|
| Tổng test cases | Chưa thực hiện |
| Passed | Chưa thực hiện |
| Failed | Chưa thực hiện |
| Blocked | Chưa thực hiện |
| Skipped | Chưa thực hiện |
| Critical bugs | Chưa xác định |
| High bugs | Chưa xác định |
| Trạng thái | READY FOR TEST EXECUTION |
