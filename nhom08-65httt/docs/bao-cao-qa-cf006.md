# Báo cáo QA và nghiệm thu CF-006

**Ngày đối chiếu:** 07/12/2026
**Phạm vi:** phần Tin và giao diện xử lý cảnh báo hiện có trong workspace, tập trung vào danh sách/chi tiết Tin và các luồng cảnh báo CF-006C/D.
**Cách lập:** đối chiếu code và ghi nhận các lượt kiểm thử đã thực hiện. Kết quả desktop/mobile và thao tác Admin/Analyst dưới đây là kiểm thử thủ công; các giới hạn chưa kiểm tra được được nêu riêng.

## 1. Phạm vi chức năng và trạng thái triển khai

| Chức năng | Bằng chứng trong code hiện tại | Đánh giá |
| --- | --- | --- |
| Danh sách tin | Trang `/news/`, template `templates/cafeflow/news_list.html`, API danh sách Tin và test trang/API | Đã có triển khai. Có lọc/tìm kiếm và điều hướng tới chi tiết theo code/test hiện có. |
| Chi tiết tin | Route `/news/<id>/`, view và API chi tiết; test tại `cafeflow/test_news_pages.py` và `test_news_api.py` | Đã có triển khai. |
| Lọc tin | Điều khiển lọc/tìm kiếm tại trang Tin và kiểm thử trang/API | Đã có triển khai ở mức code. Chưa tìm thấy biên bản kiểm thử tay trên dữ liệu thật trong tài liệu được rà soát. |
| Danh sách cảnh báo | `templates/cafeflow/alerts.html`, `static/cafeflow/alerts.js`, API `GET /api/v1/alerts/` | Đã có UI và tích hợp API theo hợp đồng; có trạng thái tải, rỗng, lỗi, thử lại và phân trang trong giao diện. |
| Lọc cảnh báo | UI gửi các tham số `status`, `priority`, `alert_type`, `assignee` theo hợp đồng API | Đã có triển khai theo code/hợp đồng. |
| Chi tiết cảnh báo | `templates/cafeflow/alert_detail.html`, `static/cafeflow/alert_detail.js`, API chi tiết | Đã có UI hiển thị thông tin, bằng chứng và lịch sử theo code. |
| Giao việc | Form phân công trong chi tiết, API danh sách assignee và POST assignment | Đã có triển khai cho Admin/superuser theo hợp đồng. Code có xử lý CSRF, timeout và lưu payload chờ retry trong session storage. |
| Chuyển trạng thái | Form xử lý trong chi tiết, API POST actions | Đã có triển khai theo `allowed_transitions`, `expected_version`, `request_id` và ghi chú. |
| Lịch sử xử lý | Lịch sử trong chi tiết và trang lịch sử tổng hợp; API actions/history | Đã có triển khai giao diện và phân trang theo code/hợp đồng. |

Các endpoint và quy tắc quyền được mô tả trong [hợp đồng API cảnh báo](hop-dong-api-canh-bao.md). Tình trạng “đã có triển khai” ở bảng này xác nhận sự hiện diện trong code, không thay thế nghiệm thu đầu cuối trên môi trường triển khai.

## 2. Kiểm thử tự động và kiểm tra kỹ thuật

| Hạng mục | Kết quả kiểm tra lần này | Ghi chú |
| --- | --- | --- |
| Kiểm thử tự động lượt trước | **39 tests đạt.** | Kết quả của lượt kiểm thử trước; không đồng nhất với mốc 344 tests. |
| Django test suite | **344 tests đạt.** | Chạy `docker compose exec web python manage.py test`: Found 344 test(s), Ran 344 tests in 4.440s, OK; không ghi nhận test thất bại. |
| Kiểm thử bổ sung giao diện Alerts và API | **34 tests đạt.** | Chạy `cafeflow.test_alert_assignment_ui` và `alerts.test_api` ngày 07/12/2026 trên Compose QA cô lập; bao gồm quyền truy cập ba trang Alerts và kiểm tra API assignment/unassignment. |
| `manage.py check` | **Đạt.** | Chạy `docker compose exec web python manage.py check`: System check identified no issues (0 silenced). |
| Market migrations | **Đã áp dụng.** | `0001_initial`, `0002_exchange_rate_observation`, `0003_news_article`, `0004_news_analysis` và `0005_market_brief` đều applied. |
| Docker Compose | **DB healthy; Web Up tại `127.0.0.1:8000`.** | DB và Web khởi động thành công. Chưa xác nhận toàn bộ dịch vụ; riêng Superset chưa được kiểm tra/nghiệm thu. |
| `git diff --check` | **Đạt.** | Lệnh trả mã thoát 0, không báo lỗi whitespace. |
| `git diff --cached --check` | **Đạt.** | Kiểm tra phần staged cũng trả mã thoát 0. |

> **Phân biệt kết quả:** 39 tests đạt ở lượt kiểm thử trước là kết quả lịch sử. Lượt mới nhất đã chạy toàn bộ Django test suite với 344 tests; cả 344 đạt, không có thất bại.

Ngày 07/12/2026, bộ kiểm thử tập trung cho giao diện Alerts và API liên quan chạy thêm 34/34 tests đạt; Django system check trên môi trường QA cũng không có lỗi. Đây là lượt kiểm thử bổ sung, không thay thế kết quả toàn bộ 344 tests nêu trên.

Các test code liên quan bao gồm `alerts/test_api.py`, `cafeflow/test_alert_assignment_ui.py`, `cafeflow/test_news_pages.py` và `cafeflow/test_news_api.py`. Chúng bao gồm kiểm tra hành vi API/UI, CSRF, retry, payload idempotency, các trạng thái lỗi HTTP, markup quyền Admin/Analyst và các chi tiết hiển thị responsive. Đây là kiểm thử tự động; không chứng minh thao tác thực tế trên trình duyệt.

## 3. Kiểm thử thủ công desktop và mobile

Đã kiểm thử thủ công các luồng sau:

- **Desktop:** danh sách cảnh báo, bộ lọc, chi tiết cảnh báo **#6** gồm phần bằng chứng, lịch sử xử lý và trang lịch sử tổng hợp.
- **Mobile, viewport 390 × 844:** danh sách và bộ lọc, chi tiết cảnh báo **#6** gồm phần bằng chứng, lịch sử xử lý và trang `/alerts/history/`. Trang lịch sử tổng hợp hiển thị 12 thao tác; bảng có thể cuộn ngang để xem các cột.
- **Môi trường QA cô lập, cổng 8001:** Admin mở chi tiết event QA **#1**, phân công cho `cf006_qa_analyst` rồi bỏ giao thành công. Giao diện cập nhật đúng người phụ trách và trạng thái/nút **Bỏ giao** sau các thao tác. QA sử dụng database riêng; không thay đổi dữ liệu CafeFlow chính trên cổng 8000.

Không có thông tin cụ thể về hệ điều hành hoặc trình duyệt; chưa suy rộng kết quả sang trình duyệt/thiết bị khác hoặc mọi breakpoint. Các trạng thái lỗi 403/404/409, timeout và phân trang nhiều trang chưa được xác nhận thủ công chỉ vì đã kiểm tra các màn hình trên.

## 4. Tài khoản và phân quyền

Đã kiểm thử thủ công bằng hai role **Admin** và **Analyst**. Anonymous truy cập `/news/` được chuyển đến trang đăng nhập; Admin và Analyst truy cập được trang Tin. Với ba trang Alerts (`/alerts/`, `/alerts/<alert_id>/`, `/alerts/history/`), kiểm thử tự động bổ sung xác nhận anonymous được chuyển đến `news-login`; Admin, Analyst và superuser đang hoạt động truy cập được; user không thuộc nhóm được phép nhận HTTP 403; tài khoản inactive không truy cập được. Tên tài khoản cụ thể trong các lượt kiểm thử cũ không có trong ghi nhận nên không liệt kê username:

| Role | Kết quả kiểm thử thủ công |
| --- | --- |
| Admin | Giao việc cảnh báo; kiểm tra quyền phân công và xác nhận Analyst không có quyền phân công. |
| Analyst | Xử lý cảnh báo **#5** và **#6** đến trạng thái `resolved`; kiểm tra ghi chú và lịch sử xử lý được ghi nhận. |

Ngoài ra đã thử tình huống mất kết nối và gửi lại cùng `request_id`; retry được xác nhận dùng lại cùng mã yêu cầu. Đây là kết quả của kịch bản retry đã thực hiện, không khẳng định các dạng lỗi mạng hoặc retry khác đều đã được kiểm thử.

Các test fixture tự động cũng có tên `assignment-preview-admin`, `assignment-transport-admin`, `assignment-preview-analyst` và `assignment-transport-analyst`; đây là username giả lập trong test, không phải tài khoản dùng ở lượt kiểm thử thủ công.

Phân quyền được kiểm tra thủ công trong phạm vi các thao tác trên: Admin giao việc; Analyst không được phân công nhưng có thể xử lý #5 và #6 được giao/cho phép đến `resolved`. Kiểm tra tự động bổ sung bao phủ quyền truy cập ba trang giao diện Alerts cho các nhóm/tình trạng tài khoản nêu trên; API có test riêng cho quyền assignment/unassignment. Chưa có bằng chứng kiểm tra toàn bộ ma trận quyền với mọi loại cảnh báo, cảnh báo ngoài phạm vi hoặc mọi endpoint trực tiếp.

## 5. Giới hạn và nội dung chưa được kiểm thử

### Giới hạn đã xác nhận

- Django test suite mới nhất: 344/344 tests đạt; `manage.py check` không phát hiện vấn đề.
- DB và Web đã khởi động, nhưng chưa xác nhận toàn bộ stack; Superset còn chưa được kiểm tra/nghiệm thu.
- Kiểm thử desktop/mobile đã bao phủ các màn hình liệt kê ở mục 3, gồm lịch sử tổng hợp trên mobile; chưa có bằng chứng kiểm tra mọi breakpoint, trình duyệt hoặc thiết bị.
- Thay đổi chưa commit/push. `git diff --check` và `git diff --cached --check` không có lỗi; `git diff --name-only --diff-filter=U` không có kết quả (không còn conflict chưa giải quyết).

### Ca cần bổ sung/xác nhận

- Hoàn tất ma trận quyền Admin/Analyst trên các endpoint và loại cảnh báo chưa bao phủ, gồm cảnh báo ngân sách thuộc người khác và các endpoint trực tiếp; quyền truy cập ba trang Alerts và trường hợp inactive đã được kiểm thử tự động.
- Kiểm thử các trạng thái giao diện loading/empty/error và lỗi 403/404/409; mở rộng thử nghiệm timeout, mất kết nối và xung đột phiên bản ngoài kịch bản retry cùng `request_id` đã kiểm tra.
- Tính đúng của lọc kết hợp, phân trang và liên kết giữa danh sách, chi tiết, lịch sử tổng hợp trên dữ liệu có nhiều trang.
- Kiểm tra thêm responsive ở viewport/breakpoint khác và thao tác bàn phím/đọc nhãn; xác nhận không mất trường lịch sử trên các thiết bị mục tiêu.
- Bổ sung kiểm tra end-to-end các biến thể giao việc/chuyển trạng thái và xác nhận actor, người phụ trách, version cùng lịch sử trên các trường hợp chưa bao phủ.
- Lọc Tin và tải chi tiết với dữ liệu của môi trường bàn giao, bao gồm trạng thái không có kết quả và nguồn/link không an toàn nếu phù hợp bộ dữ liệu.

## 6. Đánh giá hoàn thành và việc trước bàn giao

**Mức độ hoàn thành code:** cao đối với các luồng UI và tích hợp được nêu trong phạm vi. Code hiện có danh sách/chi tiết/lọc Tin, danh sách/lọc/chi tiết cảnh báo, giao việc, chuyển trạng thái và lịch sử xử lý; các giao diện thể hiện những trạng thái cơ bản và có test tự động chuyên biệt.

**Mức độ nghiệm thu QA:** các kiểm tra tự động mới nhất đã đạt (344 tests và Django system check); các luồng thủ công desktop/mobile và Admin/Analyst đã đạt trong phạm vi mô tả. Vẫn cần review/bổ sung các ca chưa bao phủ trước khi nghiệm thu chính thức, gồm ma trận quyền mở rộng, lỗi/thiết bị chưa kiểm tra và dịch vụ Superset.

Trước khi bàn giao nên:

1. Đối chiếu lần cuối kết quả kiểm thử tự động, báo cáo QA và trạng thái code trước khi bàn giao.
2. Xác nhận các dịch vụ còn lại trong Compose, đặc biệt Superset.
3. Bổ sung metadata cho lượt kiểm thử thủ công (ngày, trình duyệt/kích thước viewport) và hoàn thành các breakpoint/ca chưa bao phủ; kiểm tra Tin riêng nếu CF-006 bàn giao cả phân hệ Tin.
4. Chạy ma trận phân quyền Admin/Analyst và các ca lỗi 403/404/409 trên môi trường tích hợp; xác nhận các thao tác đều xuất hiện đúng trong lịch sử.
5. Ghi nhận lỗi còn mở, người phụ trách và quyết định nghiệm thu sau khi các bằng chứng trên được review.

**Kết luận:** CF-006 đã đạt các kiểm tra tự động (344 Django tests và system check) cùng các luồng kiểm thử thủ công trong phạm vi đã thực hiện. Vẫn cần review các ca chưa bao phủ trước khi nghiệm thu chính thức; riêng Superset chưa được kiểm tra/nghiệm thu.
