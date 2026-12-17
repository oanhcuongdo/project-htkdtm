# Báo cáo kiểm thử CF-006 – Tin thị trường cà phê

**Ngày kiểm thử:** 11/12/2026 (ICT)
**Branch:** `nhom08-65httt`
**HEAD:** `237a39a5af069c3fe53529fa3d26137192766942`

## A. Tổng quan

- Django Test Runner (chạy lại trong nhiệm vụ nghiệm thu): **446 PASS, 0 FAIL**. Bao gồm test Tin thị trường, API, collector, endpoint nội bộ và hồi quy CF-012/CF-006.
- Kịch bản tích hợp Collector trên PostgreSQL cô lập: **8 PASS, 0 FAIL**. RSS được mock; mỗi tình huống nằm trong transaction và rollback.
- Kiểm tra trực tiếp Django Client cho link xóa bộ lọc: **1 PASS**.
- Các số trên là số lần chạy theo từng nhóm; một số hành vi được kiểm chứng ở cả suite và kịch bản tích hợp nên không cộng thành số ca duy nhất.
- Test Runner dùng PostgreSQL 18.6 cô lập trên localhost. Django tạo và dọn database test riêng; migrations chỉ được áp dụng trên database test để thiết lập schema, không tác động production.
- Kiểm tra riêng `manage.py check`: **PASS**. `git diff --check`: **PASS**.
- Workflow JSON và cấu trúc node/route/lịch: **PASS** ở kiểm tra tĩnh.
- Bảng acceptance 47 mục: **43 PASS, 0 FAIL, 3 BLOCKED, 1 NOT TESTED**. Các nhóm blocker có thể giao nhau; tổng Test Runner được báo cáo riêng.
- **BLOCKED at the time of this acceptance snapshot:** chạy workflow thực trong n8n; token/backend credential chưa được cấu hình trong môi trường đang kiểm tra và n8n không lắng nghe trên cổng local.
- **BLOCKED:** kiểm thử responsive trực quan trên trình duyệt/mobile; phiên làm việc không có browser automation.
- **NOT TESTED:** gọi API production có xác thực để đối chiếu trực tiếp HTTP response với production DB. Production chỉ được đọc qua SQL/ORM; API đã được kiểm thử trong Django suite trên database cô lập.
- Tổng theo hạng mục nghiệm thu tại snapshot ban đầu: **0 FAIL**, **2 BLOCKED** (browser mobile thực tế; n8n runtime/credential), **1 NOT TESTED** (API production có xác thực). Các nhóm kiểm tra độc lập và số test case trong Django suite không cộng dồn với 8 collector scenario vì có nội dung giao nhau.
- Không phát hiện lỗi chức năng. Không sửa code trong lượt kiểm thử này; chỉ cập nhật báo cáo.

### Cập nhật trạng thái n8n sau snapshot nghiệm thu ban đầu

Theo `docs/CF006-HANDOVER.md`, cả ba workflow staging đã được chạy thủ công và PASS: Giacaphe Daily Collection, Giacaphe Freshness Monitor, và ICO Daily Collection. Cả ba vẫn Inactive; chưa chạy theo lịch tự động. Đây là bằng chứng handover cho các lượt chạy thành công thủ công, không phải bằng chứng cho nhánh lỗi, timeout, retry hoặc Schedule Trigger.

Các trạng thái BLOCKED bên dưới giữ lại kết quả của snapshot kiểm thử ban đầu. Phần kiểm thử manual workflow thành công được cập nhật riêng; không thay đổi kết quả lịch sử hay suy rộng PASS sang ca chưa chạy.

### Database và migration

Collector integration dùng PostgreSQL 18.6 cô lập trên localhost, dựng từ phần **schema-only** của backup production đã xác minh. Không chạy migration trong các kịch bản tích hợp; mọi fixture và session được rollback. Sau đó xác nhận database kiểm thử không còn bản ghi tin hay nguồn test.

Full Django Test Runner hoàn tất 446/446 trên PostgreSQL cô lập; database test tạm được dọn sau test. Không chạy migration trên production. Các collector integration cases dùng schema-only và rollback.

## B. Bảng kết quả

| STT | Nhóm kiểm thử | Trường hợp | Kết quả | Bằng chứng / ghi chú |
|---:|---|---|---|---|
| 1 | Giao diện | Mở danh sách, trạng thái không có dữ liệu | PASS | `test_empty_list_and_missing_detail`; Django Test Client |
| 2 | Giao diện | Hiển thị tiêu đề, nguồn, ngày đăng, chủ đề và chất lượng | PASS | `test_list_and_detail_show_metadata_and_separate_ai_status` |
| 3 | Giao diện | Mở chi tiết nội bộ từ tiêu đề | PASS | Test trang Tin thị trường |
| 4 | Giao diện | Mở URL bài gốc hợp lệ HTTPS | PASS | Test hostname cho phép, `target` và `rel=noopener noreferrer` |
| 5 | Giao diện | URL không an toàn/nguồn không cấu hình | PASS | Không tạo link; hiển thị thông báo URL không an toàn |
| 6 | Giao diện | Tìm kiếm tiêu đề có kết quả/không kết quả/chuỗi rỗng | PASS | Django Test Client; tìm excerpt không còn được hỗ trợ |
| 7 | Giao diện | Lọc nguồn, chủ đề, ngày đầu/cuối và kết hợp bộ lọc | PASS | Test trang/API theo ngày Việt Nam |
| 8 | Giao diện | Xóa điều kiện lọc | PASS | Django Client xác nhận link reset về `/news/` |
| 9 | Giao diện | Tiêu đề dài và nhãn bảng cho bố cục nhỏ | PASS | `test_news_list_mobile_card_labels_keep_detail_link_and_long_title`; kiểm tra HTML |
| 10 | Giao diện | Hiển thị TEST trên danh sách/chi tiết | PASS | TEST không xuất hiện; chi tiết trả 404 |
| 11 | Giao diện | Bản ghi trùng | PASS | Unique identity trong schema, kiểm tra DB không có nhóm URL trùng |
| 12 | Giao diện | Render thực tế ở viewport mobile | BLOCKED | Không có công cụ trình duyệt/viewport trong phiên; không suy ra PASS từ CSS |
| 13 | API | Danh sách và chi tiết tin | PASS | `cafeflow.test_news_api`; Django Test Client |
| 14 | API | `excerpt` còn trong response nhưng luôn là chuỗi rỗng | PASS | Kiểm tra cả bản ghi có excerpt fixture |
| 15 | API | Không trả toàn văn hay RSS description | PASS | Schema response không chứa trường content/description; `excerpt` rỗng |
| 16 | API | Tìm kiếm tiêu đề và lọc source/topic/date | PASS | Test API kết hợp bộ lọc |
| 17 | API | Bài TEST bị loại khỏi danh sách | PASS | Kiểm tra API list trả count 0 với nguồn TEST |
| 18 | API | ID không tồn tại và filter sai | PASS | 404/400 theo test API |
| 19 | API | Quyền anonymous, user thường, Analyst, Admin | PASS | Django Test Client kiểm tra status code theo role |
| 20 | Collector | RSS bình thường tạo bài metadata | PASS | 1 nhận, 1 tạo, 0 loại; ngày, nguồn, URL, chủ đề khớp fixture; excerpt rỗng |
| 21 | Collector | RSS không truy cập được | PASS | `CollectionRun=failed`, error lưu tên lớp `ConnectionError`, không có bài; exception được caller xử lý |
| 22 | Collector | RSS không có bài | PASS | Run failed với `ValueError`, không sinh bài giả |
| 23 | Collector | Thiếu title/URL hoặc URL ngoài hostname cho phép | PASS | 3 dòng lỗi bị loại, ghi QualityIssue; chỉ dòng hợp lệ được lưu |
| 24 | Collector | Ngày đăng sai định dạng | PASS | Bài được đánh dấu `partial`, `published_at` là NULL |
| 25 | Collector | URL lặp trong cùng RSS | PASS | 1 dòng được xử lý, 1 dòng bị loại, không tạo bản ghi trùng |
| 26 | Collector | Chạy hai lần cùng metadata | PASS | Lần hai tạo 0, unchanged 1; tổng bài vẫn 1 |
| 27 | Collector | Metadata đổi cùng URL | PASS | revised 1; title/date/topic cập nhật, tổng bài vẫn 1 |
| 28 | Collector | CollectionRun counts/status/error | PASS | Kiểm tra rows_received, created, revised, unchanged, rejected, status và error cho từng case |
| 29 | Collector | Không lưu description/excerpt/toàn văn | PASS | Parser bỏ description/summary/content; DB field excerpt rỗng trong mọi case |
| 30 | Database production | Số bài theo nguồn | PASS | Chỉ đọc: 20 Giacaphe, 1 TEST; không chạy Collector production trong lượt này |
| 31 | Database production | Title rỗng, URL trùng, ngày thiếu, excerpt | PASS | 0 title rỗng; 0 nhóm URL trùng. 20 Giacaphe đều có ngày/URL an toàn và excerpt rỗng |
| 32 | Database production | Bản ghi TEST hiện có | PASS | Giữ 1 bài TEST; URL không an toàn, thiếu ngày và excerpt thuộc bản ghi này; list/API loại TEST |
| 33 | Database/API | So khớp API production với dữ liệu production | NOT TESTED | Không gọi API production bằng tài khoản thật; cùng logic được kiểm tra trong test API cô lập |
| 34 | Bảo mật | Endpoint nội bộ thiếu token/sai token | PASS | Test nhận 503 khi cấu hình test trống, 403 với token sai; không gọi Collector |
| 35 | Bảo mật | Token đúng và gọi Collector | PASS | Django test dùng token test-only và mock Collector; không lộ token |
| 36 | Bảo mật | Exception upstream không lộ raw detail | PASS | Endpoint trả lỗi generic; CollectionRun chỉ lưu loại exception |
| 37 | Bảo mật | Analyst/Admin truy cập Tin thị trường | PASS | Test Client kiểm tra quyền trang và API |
| 38 | Bảo mật | Anonymous bị chặn | PASS | Trang chuyển login; API trả 403 |
| 39 | n8n | JSON, node, graph, lịch và endpoint | PASS (tĩnh) | Collector 08:45 ICT; monitor 09:15 ICT; route và credential reference đúng |
| 40 | n8n | Workflow không tự kích hoạt | PASS (cấu hình và handover) | Cả ba JSON có `active: false`; handover xác nhận cả ba vẫn Inactive sau khi chạy thủ công |
| 41 | n8n | Endpoint thiếu/sai/đúng token và không lộ raw error | PASS (Django tests) | Thiếu cấu hình trả 503; token sai trả 403; token test đúng gọi mock collector; endpoint không dùng HTTP 401 theo thiết kế hiện tại |
| 42 | n8n | HTTP timeout và execution history thực | NOT TESTED | Timeout/error execution chưa được chạy. Ba workflow có manual success PASS theo handover; việc này không kiểm tra timeout hay execution history của ca lỗi. Trạng thái BLOCKED ban đầu được ghi ở snapshot nghiệm thu phía trên. |
| 43 | n8n | Stale threshold 36 giờ | PASS (test/static) | Status endpoint test không có success, fresh và quá 36 giờ; monitor kiểm tra `is_stale` |
| 44 | n8n | Token production và credential n8n khớp | NOT TESTED | Không kiểm tra credential/token production. Manual workflow PASS theo handover không xác nhận cấu hình production. Trạng thái BLOCKED tại snapshot ban đầu được giữ làm kết quả lịch sử. |
| 45 | CF-012 | Assistant, role Analyst/Admin, route và hồi quy | PASS | Toàn bộ 446 Django tests pass, bao gồm Assistant test modules |
| 46 | Hệ thống | Django system check và workflow JSON | PASS (kiểm tra lịch sử) | `manage.py check`; các workflow JSON được parse/static-check trong lần rà soát đã ghi nhận |
| 47 | Git | Diff whitespace và bảo toàn worktree | PASS | `git diff --check`; không stage/commit/push |

## C. Lỗi phát hiện

### Lỗi chức năng

Không phát hiện lỗi trong các kịch bản đã chạy. Collector metadata-only xử lý lỗi có kiểm soát, không lưu excerpt và không tạo bản ghi trùng trong lần chạy lặp.

### Vấn đề production data

Có một bản ghi TEST đã tồn tại trước đó. Bản ghi này thiếu ngày, URL không an toàn và có excerpt cũ. Không sửa hoặc xóa bản ghi; test xác nhận nó không xuất hiện trên list/API.

### Cấu hình vận hành

Tại snapshot ban đầu, `N8N_INTERNAL_TOKEN` chưa được cấu hình trong môi trường local hiện hữu và n8n ở cổng local thông thường không phản hồi. Endpoint được kiểm thử bằng test-only token và collector mock. Sau đó, handover ghi nhận ba workflow đã chạy thủ công PASS trên staging; credential/token production và execution history chi tiết vẫn chưa được kiểm tra độc lập. Endpoint hiện trả 503 khi token chưa cấu hình và 403 khi token thiếu/sai sau khi có cấu hình; không dùng 401.

## D. Việc còn tồn đọng

- **Đã hoàn thành sau snapshot:** handover báo cáo manual PASS cho ba workflow staging; tất cả vẫn Inactive.
- **Chưa kiểm thử runtime:** Schedule Trigger/tự động theo lịch, HTTP error branch, timeout/no-response và retry. Không có bằng chứng thực thi cho các ca này.
- **Chưa xác minh độc lập:** cấu hình credential/token production và execution history chi tiết. Không ghi token vào workflow JSON.
- **Cần xác minh vận hành:** chưa có notification destination cho cảnh báo; monitor hiện đánh dấu execution lỗi/stale để lưu trong n8n history. Ngưỡng stale hiện là 36 giờ.
- **Chưa kiểm thử:** responsive trực quan trên trình duyệt/mobile vì không có browser automation.
- **Chưa gọi:** API production có xác thực; production chỉ được truy vấn SELECT.
- Không cần thay đổi schema, không có migration mới, không có lỗi cần sửa trong lượt này.

### Hướng dẫn kiểm tra mobile thủ công

1. Mở `/news/` trong Chrome hoặc Edge, bật Device Toolbar/Responsive Design Mode.
2. Kiểm tra lần lượt 320×640, 390×844, 768×1024 và 1440×900.
3. Ở từng kích thước, kiểm tra sidebar/menu, form filter và search, bảng/danh sách, title dài, không có scroll ngang ngoài ý muốn, mở detail, nút “Đọc bài viết gốc”, và cuộn tới cuối trang.
4. Lặp lại ở trang chi tiết tin. Chụp ảnh từng viewport nếu cần lưu minh chứng.

### Hướng dẫn cấu hình n8n thủ công

1. Tạo/chọn secret theo quy trình quản lý secret của nhóm; không gửi secret vào chat, source code, JSON workflow hoặc log.
2. Đặt cùng secret vào môi trường backend dưới tên `N8N_INTERNAL_TOKEN` và credential Header Auth trong n8n có header `X-Internal-Token`.
3. Khởi động lại backend/n8n theo quy trình vận hành; không thay đổi file `.env` bằng tác nhân kiểm thử.
4. Trên staging, xác nhận request thiếu/sai token bị từ chối và token đúng gọi endpoint; sau đó chạy thử Collector/monitor bằng workflow inactive và xem execution history.
5. Giữ production workflow inactive cho đến khi có xác nhận riêng để kích hoạt.

Không có ảnh minh chứng trình duyệt vì không có browser automation trong môi trường này.

## E. Kết luận

Collector, API và các luồng Tin thị trường đã có bằng chứng test tự động và tích hợp trên database cô lập. Handover ghi nhận ba workflow staging đã manual PASS và vẫn Inactive. Việc tự động chạy theo lịch, retry, timeout và nhánh lỗi chưa được kiểm thử runtime; giao diện mobile cũng cần xác minh bằng trình duyệt. Production không bị ghi trong lượt kiểm thử được báo cáo.

## F. Git

- Branch: `nhom08-65httt`
- HEAD: `237a39a5af069c3fe53529fa3d26137192766942`
- Tại thời điểm lập snapshot QA: không stage, commit hoặc push.
- Các thay đổi CF-006/CF-012 có sẵn được giữ nguyên. File mới do nhiệm vụ này tạo là báo cáo này.
