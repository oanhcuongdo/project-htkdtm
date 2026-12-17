# Tiến độ triển khai CafeFlow Market BI

- **Dự án** CafeFlow Market BI, Nhóm 8, lớp 65HTTT, học phần Hệ thống Kinh doanh thông minh.
- **Nhóm trưởng** Bùi Đăng Huy.
- **Cập nhật** 14/12/2026 (cuối ngày), giờ Việt Nam.
- **SHA chốt thống kê kỹ thuật** Nhánh `nhom08-65httt` tại `63cd62122c77b3b9b4a7aba02978c7f91609733e` (trước các commit cập nhật tài liệu cuối ngày). Kế thừa **485/485 test backend** tại `6d338f9` (`88682d0`), và đạt **102/102 test tích hợp Assistant + Procurement** (`89` Assistant + `13` Procurement) trên PostgreSQL cô lập tại `03bc018`. Roadmap Huy **33/42**, nghiệm thu nhóm **17 ĐL, 0 ĐNT**.

## Nhiệm vụ và minh chứng

Mã R là phạm vi mà nhiệm vụ CF đóng góp. Trạng thái nghiệm thu đầy đủ nằm trong [bảng R01–R17](theo-doi-nghiem-thu.md).

| Mốc | Phụ trách | Mã R | Nội dung và kết quả | SHA hoặc PR |
| --- | --- | --- | --- | --- |
| Nền tảng ICO | Huy khởi tạo, Hiệp và Hiếu tiếp nhận | R01–R07, R15–R17 | PDF → raw/ETL → PostgreSQL → API và trang giá. Hồ sơ ngày 28/11 ghi 205 giá từ hai PDF, nạp lặp, lỗi kết nối, khóa chạy chồng và đối chiếu SQL/API/trang. Compose web/db đã thử giữ dữ liệu qua stop/start. [Hồ sơ ICO](kiem-chung-ico.md) | [f63ee2e][ico], [c33dae6][handoff] |
| CF-001 | Huy | R01–R17 | Rà soát Git, phạm vi và hiện trạng. Nhánh khớp remote, cú pháp 14 tệp Python qua. Dùng hồ sơ runtime có sẵn. | Căn cứ [7b62b50][audit]. Không tạo commit riêng. |
| CF-002A | Huy | R16–R17 | Layout Django và menu dùng chung. System check, static, trang giá, API và CMS tới màn đăng nhập đã kiểm tra. Chrome đã thử 1440/390/320 px ở mốc này. | [d6d4601][layout] |
| CF-002B.1 | Huy | R16–R17 | Tổng quan ở `/`, bảng giá ở `/market/`, điều hướng bằng named URL. HTTP, CSS, menu và Chrome 1440/390/320 px đã thử. Bốn phản hồi API trước/sau khớp từng byte. | [19c7b39][home] |
| CF-DOC-001 | Huy | R16–R17 | Đã push nhật ký, bảng nghiệm thu và kịch bản demo sau khi đối chiếu đề cương, Git và mã. | [23c6274][doc1], [9115e49][doc2], [181db94][doc3] |
| CF-SYNC-001 | Huy kiểm tra tích hợp. Hiệp, Hiếu, Trang thực hiện phần chuyên môn | R02–R07, R11, R15–R17 | Đồng bộ từ `181db94` đến `366d3dc`. Đã tích hợp collector XML VCB, model/migration FX, trang/API tỷ giá, nhóm Admin/Analyst và SQL đối chiếu ICO/FX. Kiểm thử tích hợp 17/17 đạt ở mốc này. | [366d3dc][sync], [PR #12][pr12], [PR #13][pr13], [PR #14][pr14] |
| CF-003, mốc C | Hiếu | R14–R16 | Đặc tả n8n, Compose và hướng dẫn đã tích hợp. Compose đã qua `config --quiet` trong lần thử CF-002B.3. Lần kéo image n8n thất bại. Nhánh cá nhân có endpoint, test và cấu hình host nội bộ. | [584a427][n8nspec], [891a224][n8nrev], [ba46d28][n8n], [0f2386c][n8nreadme], [PR #15][pr15], [PR #16][pr16], [PR #17][pr17]. [91fe455][n8nendpoint] được tích hợp ở CF-SYNC-002. |
| CF-002B.2 | Huy | R06, R16–R17 | KPI giá ICO Robustas hiện hành theo ngày hiệu lực. Giá, đơn vị và ngày khớp SQL KPI-01. | [936b21e][b2] |
| CF-002B.3 | Huy | R06, R16–R17 | So hai quan sát hợp lệ liền nhau. SQL/API/giao diện khớp. 27/27 test sau rebase. | [7a90970][b3] |
| CF-002B.4 | Huy | R04, R06, R16–R17 | Tình trạng nguồn, độ mới ICO và ba loại USD/VND. SQL/API khớp với cùng thời điểm tham chiếu. Ca ICO HTTP 404 vẫn hiển thị bản hợp lệ trước và ẩn lỗi nội bộ. 33/33 test. | [5e69436][b4] |
| CF-002B.5 | Huy | R06, R16–R17 | SVG lịch sử, bảng chi tiết và lọc 30/90 ngày/toàn bộ. Dữ liệu thật khớp SQL/API. 41/41 test. | [99a9e9e][b5] |
| CF-002B.6 | Huy | R04, R06, R16–R17 | Hoàn thiện nội dung và hiển thị nguồn khi thu gọn, thêm hai test tích hợp. 43/43 test, system check và kiểm tra migration đạt. HTTP trang, API, static và luồng tới đăng nhập CMS đạt. | [b464524][b6ui], [1c45f85][b6test] |
| CF-DOC-002 | Huy | R16–R17 | Tổng kết buổi 28–29/11 và hồ sơ Tổng quan tại mốc 43/43 test. | `ead09bc` |
| CF-SYNC-002 | Huy tích hợp phần Hiếu | R14–R17 | Nhận endpoint nội bộ ICO, workflow n8n 08:30 ICT và sửa cấu hình. 51/51 test. | `9bb9745`, PR #18–19 |
| CF-007A | Huy | R08 | Quy đổi VND/kg, USD/tấn và US cents/lb bằng Decimal. 62/62 test. | `9190c24` |
| CF-007B | Huy | R08 | Chi phí, chênh lệch VND và tỷ lệ, làm tròn ROUND_HALF_UP. 74/74 test. | `ebadc97` |
| CF-007C | Huy | R08 | Chọn giá/FX hợp lệ, hiện hành, có truy vết và kiểm tra mốc hiệu lực. 86/86 test. | `5a907e3` |
| CF-007C.1 | Huy | R08 | `historical_reference` mặc định, `current_planning` chọn tường minh. 94/94 test; ca lịch sử từ chối FX sai mốc. | `db76bdf` |
| CF-SYNC-003 | Huy tích hợp phần Hiệp, Minh | R02–R06, R13, R17 | Nhận lịch sử ICO, collector giá/tin Giacaphe, từ điển và trang tin. 118/118 test với CF-002C.1. Tái hiện `/news/` trả 500 khi có bài vì thiếu route `news-detail`. | `8a02233`, PR #20–23/#25 |
| CF-002C.1 | Huy | R07–R08, R17 | Trang thu mua có Admin/Analyst, CSRF và truy vết. Tính rồi hiển thị, chưa lưu kế hoạch/snapshot. | `cb63158` |
| CF-002C.1a | Huy | R08, R17 | Hướng dẫn theo chế độ, ngày giờ lịch sử UTC+7 và tùy chọn ID nâng cao. Huy review desktop và mobile 390 × 616 px. 122/122 test. | `fee12ef` |
| CF-008A | Huy | R09 | Ngưỡng giá tuyệt đối, đối chiếu bốn ca ICO thật. Điều kiện thỏa ngưỡng chưa xác định lần vừa vượt ngưỡng. 134/134 test. | `eb8773a` |
| CF-008B | Huy | R09 | Đánh giá ngân sách theo số đồng đã tính, giữ mã lỗi upstream. Vượt 1 VND vẫn `met` dù tỷ lệ hiển thị 0,00%. 145/145 test. | `16f1353` |
| CF-SYNC-004 | Huy tích hợp phần Hiếu, dùng SQL của Trang | R06, R11, R14–R17 | Compose đạt, sáu view và quyền BI kiểm tra trên DB test riêng. 145/145 test. | `794b1d7`, PR #26 |
| CF-AUDIT-001 | Huy | R01–R17 | Audit chỉ đọc tại `794b1d7`. Đề xuất 15 ĐL, 2 CXN, 0 ĐNT. | Không có commit riêng |
| CF-008C | Huy | R09 | Giá tính theo ngày lịch Việt Nam; FX/tin tính theo thời lượng thực. Phân biệt thiếu, lỗi, tương lai và chưa đặt ngưỡng; test tránh dùng dữ liệu thu sau mốc lịch sử. Đối chiếu ICO/VCB thật; giá Giacaphe/tin dùng fixture. 158/158 test. | `2927217` |
| CF-006B và CF-SYNC-005 | Minh triển khai, Huy kiểm tra tích hợp | R13, R17 | Đồng bộ danh sách và chi tiết theo `NewsArticle`, khắc phục lỗi `news-detail`. 158 test repository và 8 ca bổ sung chạy trên PostgreSQL test. Một ca tái hiện giới hạn kiểm tra URL trước bản sửa. | `38181c4` |
| CF-006B.1 | Huy | R13 | Backend loại URL nguồn không an toàn; nhãn Chưa phân tích AI tách khỏi chất lượng metadata. Bổ sung 5 test repository. Tổng 163/163 đạt. | `92f9674` |
| CF-002C.2a | Huy | R13, R17 | Preview Tin dùng SQLite riêng và 18 bài mẫu có banner. Huy review desktop danh sách, chi tiết, phân trang và ca thiếu metadata. Sidebar giữ Chưa mở. | Preview trên `92f9674` |
| CF-008A.1 và CF-008D | Huy | R09 | Crossing, biến động as-of, evidence, priority và khóa theo định danh có version. Fixture và đối chiếu giá ICO chỉ đọc. Cuối CF-008D có 208/208 test backend. | `1b22e0a`, `df75c9a`, `51144aa`, `e50635b`, `569692c`, `d7ca47e` |
| CF-009A–D | Huy | R10 | Lớp LLM độc lập provider, taxonomy, schema, prompt version/hash, validator JSON và đối chiếu quote nhất quán. 232/232 backend tại CF-009D. Dùng mock/fixture, chưa đo bộ 40 tin. | `8383b27`, `87a2f55`, `44388c9`, `6a91c88` |
| CF-SYNC backend | Hiếu triển khai, Huy tích hợp | R05, R07–R09, R13 | PR #28 thêm plan/snapshot bất biến, #29 API đọc tin, #30 lưu cảnh báo và API giao việc/xử lý/audit. Migration graph và 269/269 backend đạt trên PostgreSQL test, gồm bản nháp AI. | `543bfc3`, `36c75c1`, `5cd81cd`, merge `d88c555` |
| CF-007D–H | Huy, dùng backend Hiếu | R08, R17 | Danh sách, tạo/sửa kế hoạch, phân quyền, lưu và đọc snapshot bất biến qua hai chế độ. 276/276 backend. Kiểm tra Edge 1440/390 px trên trang render từ fixture, gồm dữ liệu rỗng và lỗi. Đối chiếu giá/FX thật chỉ đọc. | `e0fc80d` |
| CF-008E–F | Huy, dùng ingestion và API Hiếu | R09, R13, R17 | 5 tệp +535/−7; sáu loại, hai transaction PostgreSQL cùng đến INSERT chỉ giữ một event, chạy lại sau xử lý giữ evidence/trạng thái/phân công/lịch sử. 283/283; chưa bật n8n hoặc tái kích hoạt cùng khóa. | `7db505f` |
| API người phụ trách cảnh báo | Hiếu | R07, R09, R13 | API tra người nhận việc đang hoạt động dành cho Admin/superuser. Có tìm kiếm, phân trang, kiểm thử quyền và dùng cùng điều kiện với API phân công. | `b74ccf8`, merge `5aee1d7`, [PR #31][pr31] |
| CF-002C.2 | Huy, dùng API Hiếu và giao diện Minh | R07, R13 | Trang Tin dùng cùng quyền đọc với API, lọc theo tiêu đề và hiển thị metadata, link nguồn an toàn. 290/290 backend. Mốc còn mở vì quyền trích đoạn, tin thật, kiểm tra trực quan và điều hướng Tin/Cảnh báo. | [059b36a][news-ui] |
| CF-009E | Huy | R05, R10 | Thêm model, migration và lịch sử từng lần xử lý, liên kết với `NewsArticle`. | [c62324b][ai-schema] |
| CF-009F | Huy | R10 | Nối adapter PostgreSQL vào pipeline `9272b10`. Hai kết nối test chỉ giữ một quyền xử lý, phục hồi có giới hạn và chặn ghi muộn. 301/301 backend cho CF-009E–F. | [551c100][ai-store] |
| CF-010A–C | Huy | R06, R12 | Tổng hợp KPI và chứng cứ đầu vào. Prompt chỉ sắp xếp nhận định có căn cứ. Validator kiểm ID, backend chèn số liệu. | [f3b586b][brief-evidence] |
| CF-010D và phần kiểm thử CF-010E | Huy, Minh hỗ trợ QA theo phân công | R12, R17 | Snapshot bất biến, web/API đọc bản nháp ngày/tuần. 310/310 backend, 22 tình huống fixture/mock. CF-010E còn thiếu đánh giá độc lập và phân tích lỗi model vận hành. | [c93eea5][brief-storage] |
| CF-002C.3 | Huy, chờ Trang/Hiếu bàn giao | R04, R11 | Menu Nguồn dữ liệu nối trạng thái trên Tổng quan. `/bi/` kiểm quyền và chỉ hiện liên kết Superset đã cấu hình hợp lệ. Còn URL, quyền Analyst và kiểm tra thực tế. | [cd04cef][bi-nav] |
| Chuẩn bị CF-009G và CF-010E | Huy | R10, R12 | Công cụ chấm ngoại tuyến, rubric, kiểm tra tách tập theo nhóm sự kiện và ghi nhận lỗi. 6/6 unit scorer, 15/15 tập trung và 319/319 backend trên PostgreSQL test riêng. Chưa chấm dữ liệu thật hoặc holdout. | [620fefc][ai-eval] |

## Bổ sung từ sau tổng kết 04/12

| Mốc | Thực hiện | Minh chứng và phần còn thiếu |
| --- | --- | --- |
| CF-011B | Huy, dùng API Hiếu | `84b1163`, 327/327 trên PostgreSQL cô lập. Luồng giá/FX → kế hoạch/snapshot bất biến → cảnh báo dedup → phân công, xử lý và audit đã kiểm thử tích hợp. Mốc kỹ thuật hoàn thành, R17 còn mở. |
| CF-011A và CF-011D | Huy, Hiệp và Hiếu phối hợp | `f0d3cd9`, 329/329. ICO tháng 11 tải PDF thật, 105 quan sát từ 21 ngày; lần chạy thứ hai giữ raw và số observation. Đối chiếu CollectionRun/QualityIssue, API nguồn của PR #32, tám view và quyền BI. Ca mock kiểm tra nguồn lỗi, revision, rỗng và quá hạn. `15316ee` bổ sung diễn tập HTTP về quyền, CSRF, lỗi và phục hồi trên DB riêng. CF-011A/D còn cần dashboard hoặc diễn tập theo điều kiện nghiệm thu. [Collector và BI](kiem-chung-tich-hop-collector-bi.md) · [Checklist vận hành](kiem-chung-van-hanh.md) |
| CF-006 | Minh, Hiếu cấp API | `655d9b7`, `98bbc87`, `99d9447`, `c5b97a2`, `9e50a7b`. UI cảnh báo, giao việc, tình trạng và lịch sử tổng hợp theo quyền. Analyst bị bỏ phân công mất quyền với event ngoài phạm vi. Fixture giữ trigger bất biến. Tin đã có sidebar theo quyền, lọc tiêu đề, loại nguồn TEST; API giữ khóa excerpt và trả chuỗi rỗng. Báo cáo 344/344 là QA riêng; báo cáo 446 test có nêu hồi quy CF-012 tại `237a39a`; cả hai ghi theo báo cáo Minh, không cộng vào suite nhóm. [QA CF-006](bao-cao-qa-cf006.md) · [Báo cáo thử nghiệm bổ sung](testing/CF006-TEST-REPORT.md) |
| CiviCRM giai đoạn 1 | Hiệp | `bf37ada`/ `73719e1`, `0cd57f5`/ `51adc10`, `ed35325`/ `4d7aa2a`. Profile riêng, tra cứu tổ chức và lưu liên kết tối thiểu cho kế hoạch. Compose db/web chạy ở mức cấu hình khi CRM tắt, profile bật kiểm bằng cấu hình mẫu; 3/3 mock. Chưa thử CRM thật đầu cuối, không đưa CRM thành điều kiện nghiệm thu MVP. [CiviCRM](tich-hop-civicrm.md) |
| CF-011C | Huy | `dc5abf3`, 44/44 tập trung và 367/367 backend. Fixture tin và mock AI đi qua validator, ghi kết quả có evidence, snapshot bản tin và liên kết tới hành động do người dùng thực hiện, có audit, quyền và fallback. Còn dữ liệu tin được phép, LLM thật và diễn tập thực tế. |
| CF-009G/CF-010E, API FX | Huy | `cb8de35` bổ sung chấm ca AI chưa đủ căn cứ, 42/42 ngoại tuyến. `81b127d`/ `27f771e` xử lý raw/hash thiếu: fixture API 500 → 200, `content_hash` null khi thiếu; bản có hash giữ nguyên. Hồi quy FX 8/8 và backend 369/369 tại `27f771e`. [Hồ sơ vận hành](kiem-chung-van-hanh.md) |
| CF-003K và vận hành R14 | Hiếu, Minh và Huy phối hợp | PR #38 `0dcbe23`, `b340f0e`, `b729290`: collector thành công → rule → event / dùng lại event. 7/7 tập trung, **400/400 backend** PostgreSQL cô lập, Django và migration check đạt. 36 nhánh phản hồi giả lập trên 5 workflow export; Hiếu có lượt n8n với HTTP mock riêng. PR #39 `dec5dd0`, `9c8281b`: override Compose có restart policy, healthcheck web/n8n và n8n đợi web healthy. Config và tài liệu đã có; chưa chứng minh bảy ngày chạy lịch nguồn thật. `8871e6e` ghi policy dự thảo, chờ chốt lịch, quyền, ngưỡng và rule thật. [n8n](van-hanh-n8n-da-nguon.md) · [Policy](chinh-sach-canh-bao-van-hanh.md) |
| Superset, CF-002C.3/CF-011A | Huy dựng môi trường; Hiếu phụ trách hạ tầng; Hiệp/Trang cung cấp view và KPI | `b6c9c80` và `ba6835a`. Superset 4.1.2 healthy ở loopback, DB và metadata cô lập. Tám view và tám dataset; Builder và Analyst mỗi vai trò đăng nhập HTTP và chạy 8 truy vấn Chart Data. ICO thật 105 quan sát, Robustas 145,35 so với 144,61 US cents/lb, +0,74 (+0,5117%). Còn dashboard đã publish, bộ lọc, export, QA Analyst trên dashboard thật, bản vá và duyệt Tailscale. [Bàn giao Superset](ban-giao-superset.md) |

Các kết quả 319/319, 327/327, 329/329, 367/367, 369/369 và 400/400 thuộc các SHA kiểm chứng khác nhau. Kết quả dùng cho tổng kết là **400/400 tại `b729290`**; phần sau SHA này chỉ đổi Compose/tài liệu, không có diff backend. Báo cáo này không chạy lại suite.

## Roadmap cá nhân tại ngày chốt

| Trạng thái | Số mốc | Phạm vi |
| --- | ---: | --- |
| Hoàn thành | 33 | CF-002B.2–B.6, CF-002C.1, CF-007A–H, CF-008A–F, CF-009A–F, CF-010A–D, CF-DOC-002, CF-DOC-003 và CF-011B. |
| Triển khai một phần | 7 | CF-002C.2, CF-002C.3, CF-009G, CF-010E, CF-011A, CF-011C và CF-011D. |
| Chưa triển khai trọn mốc | 2 | CF-011E và CF-DOC-004 đã chuẩn bị checklist/hồ sơ, còn chờ diễn tập và bàn giao nghiệm thu. |

Roadmap nhóm gồm 65 mốc theo phân công, trong đó 42 mốc của Huy và 23 mốc của bốn thành viên. Hồ sơ này xác nhận số mốc cá nhân Huy và các minh chứng mới theo từng thành viên. Chưa chốt số mốc hoàn thành tổng hợp của bốn thành viên trên cùng rubric. [Roadmap cá nhân][roadmap] · [Nghiệm thu R01–R17](theo-doi-nghiem-thu.md)

## Thống kê Git tại SHA chốt

Phạm vi là lịch sử nhánh tích hợp đến `ba6835a` trong `nhom08-65httt/`, trước các commit tổng kết. Mỗi SHA đủ điều kiện được tính một lần. So với parent thứ nhất, merge có diff trong thư mục nhóm được đếm riêng; merge đồng bộ không đổi thư mục nhóm bị loại. Lượt thêm/xóa dùng `git diff-tree --numstat --no-renames` trên commit trực tiếp, không cộng diff merge. Đổi tên có thể hiện thành thêm/xóa. Loại commit lấy từ tiền tố Conventional Commit của commit trực tiếp. Cột ngày dùng ngày commit Git quy đổi sang UTC+7.

Đã chuẩn hóa theo danh sách nhóm. Huy gồm `DangHuy1302` và `Đăng Huy`; Hiếu gồm `Lovefjve` và `Gia Hiếu`; Hiệp có bí danh `VŨ TUẤN HIỆP`; Trang có `Duong Quynh Trang`. Số liệu mô tả lịch sử thay đổi.

| Tác giả | Tổng commit | Trực tiếp | Merge | feat | fix | docs | test | refactor | chore | Khác | Thêm | Xóa | Net |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Bùi Đăng Huy | 73 | 71 | 2 | 35 | 5 | 26 | 5 | 0 | 0 | 0 | 16.568 | 1.172 | 15.396 |
| Bùi Gia Hiếu | 43 | 21 | 22 | 15 | 1 | 4 | 0 | 0 | 0 | 1 | 5.827 | 176 | 5.651 |
| Vũ Tuấn Hiệp | 32 | 19 | 13 | 6 | 5 | 7 | 0 | 0 | 0 | 1 | 5.429 | 432 | 4.997 |
| Dương Quỳnh Trang | 13 | 13 | 0 | 8 | 0 | 5 | 0 | 0 | 0 | 0 | 1.332 | 2 | 1.330 |
| Lưu Tuấn Minh | 12 | 9 | 3 | 5 | 2 | 2 | 0 | 0 | 0 | 0 | 5.347 | 111 | 5.236 |
| **Toàn nhóm** | 173 | 133 | 40 | 69 | 13 | 44 | 5 | 0 | 0 | 2 | 34.503 | 1.893 | 32.610 |

### Từ lần tổng kết 04/12 đến SHA chốt

Khoảng sau commit hồ sơ `22195c7` đến `ba6835a`. Có 7 feat, 7 fix, 8 docs và 4 test trong 26 commit trực tiếp.

| Tác giả | Tổng commit | Trực tiếp | Merge | Thêm | Xóa | Net |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Bùi Đăng Huy | 11 | 11 | 0 | 733 | 18 | 715 |
| Bùi Gia Hiếu | 7 | 4 | 3 | 1.817 | 68 | 1.749 |
| Vũ Tuấn Hiệp | 10 | 5 | 5 | 1.139 | 84 | 1.055 |
| Dương Quỳnh Trang | 0 | 0 | 0 | 0 | 0 | 0 |
| Lưu Tuấn Minh | 9 | 6 | 3 | 4.633 | 85 | 4.548 |
| **Toàn nhóm** | 37 | 26 | 11 | 8.322 | 255 | 8.067 |

### Ngày 13/12/2026 theo UTC+7

Có 2 feat, 1 fix và 3 docs trong 6 commit trực tiếp. Hai merge là PR #38 và #39.

| Tác giả | Tổng commit | Trực tiếp | Merge | Thêm | Xóa | Net |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Bùi Đăng Huy | 3 | 3 | 0 | 83 | 2 | 81 |
| Bùi Gia Hiếu | 5 | 3 | 2 | 1.403 | 68 | 1.335 |
| Vũ Tuấn Hiệp | 0 | 0 | 0 | 0 | 0 | 0 |
| Dương Quỳnh Trang | 0 | 0 | 0 | 0 | 0 | 0 |
| Lưu Tuấn Minh | 0 | 0 | 0 | 0 | 0 | 0 |
| **Toàn nhóm** | 8 | 6 | 2 | 1.486 | 70 | 1.416 |

### So với các SHA đã đo

| SHA trước | Commit tổng/trực tiếp/merge tại mốc | Tệp văn bản | Dòng vật lý | Tăng commit tổng/trực tiếp/merge | Tăng tệp văn bản / dòng | Lượt thêm/xóa phát sinh |
| --- | --- | ---: | ---: | --- | --- | --- |
| `7db505f` | 123/95/28 | 177 | 20.846 | +50/+38/+12 | +72 / +10.470 | +11.143 / −673 |
| `620fefc` | 135/106/29 | 199 | 23.190 | +38/+27/+11 | +50 / +8.126 | +8.441 / −315 |
| `22195c7` | 136/107/29 | 199 | 23.249 | +37/+26/+11 | +50 / +8.067 | +8.322 / −255 |
| `6cbecf8` | 150/116/34 | 228 | 28.223 | +23/+17/+6 | +21 / +3.093 | +3.261 / −168 |

## Tệp và dòng vật lý tại SHA chốt

Trong 253 tệp được Git theo dõi, 249 tệp văn bản được tính. Loại đề cương Word và ba `.gitkeep` rỗng; cache, raw tải về, `debug.log`, dữ liệu runtime và tệp cục bộ không được tính. Đếm dòng vật lý trong blob, gồm comment và dòng trống; dòng cuối thiếu newline vẫn tính. Mỗi tệp thuộc một nhóm. Ưu tiên fixture, migration và test trước nhóm theo định dạng/phân hệ. Giữ cách đếm của ngày 04/12 và tách workflow n8n khỏi cấu hình để tiện theo dõi. Nếu gộp lại, cấu hình và workflow có 19 tệp, 1.888 dòng. Chưa có export dashboard Superset được theo dõi tại SHA chốt.

| Phân hệ hoặc loại tệp | Tệp | Dòng vật lý |
| --- | ---: | ---: |
| Backend Python | 83 | 10.194 |
| Frontend HTML/CSS/JS | 35 | 4.418 |
| SQL và Data Engineering | 9 | 843 |
| Analytics Python/Pandas | 3 | 187 |
| Test | 48 | 9.835 |
| Migration | 15 | 610 |
| Cấu hình và vận hành | 14 | 603 |
| Workflow n8n | 5 | 1.285 |
| Tài liệu Markdown | 33 | 3.241 |
| Fixture | 4 | 100 |
| **Tổng văn bản** | **249** | **31.316** |

Mốc 04/12 đã quy 23.190 dòng vật lý cho tác giả bằng `git blame`, với 190 tệp có dòng và chín tệp văn bản rỗng. Bảng đóng góp lần này dùng lượt thêm/xóa trực tiếp. Xem bảng quy dòng và minh chứng đã ghi tại [hồ sơ 04/12](https://github.com/DangHuy1302/project-htkdtm/blob/22195c7/nhom08-65httt/docs/tien-do-trien-khai.md#dòng-vật-lý-theo-tác-giả-tại-sha-chốt).

## Minh chứng lịch sử cần giữ khi diễn tập

- Ca đối chiếu thật ICO 205/200 là 140,2700/136,2900 US cents/lb và biến động +2,9202%. Cặp ICO 205 và FX bán USD 52 cho giá trị tham chiếu 80.495.801 VND, chênh −4.504.199 VND (−5,30%) với 1.000 kg và ngân sách giả định 85 triệu. CSDL thị trường ở lần đối chiếu chưa có bảng snapshot; phần lưu snapshot và cảnh báo ngân sách được kiểm trong DB test riêng.
- Bảy trang thu mua render từ fixture đã mở trên Edge ở 1440 và 390 px. 18 bài Tin mẫu TH5 đã review desktop, không tính vào 60 tin sạch. Hồ sơ n8n TH5 ghi hai CLI execution ICO. Đây là minh chứng lịch sử riêng với các lần chạy n8n HTTP mock và Superset của ngày 13/12.

## Đóng góp và việc tiếp theo

| Thành viên | Đóng góp đối chiếu trong kỳ | Việc tiếp theo |
| --- | --- | --- |
| Bùi Đăng Huy | CF-011B, kiểm chứng từng phần CF-011A/C/D, sửa FX và chạy hồi quy, rubric AI, policy cảnh báo, Superset cô lập và review/sửa sáu phát hiện CF-012. | Duyệt policy cùng Hiếu/Hiệp; chốt quyền nguồn, model và điều kiện đánh giá; phối hợp kiểm chứng ba luồng R17 với vai trò thật. |
| Bùi Gia Hiếu | PR #32, #38 và #39 nối API kiểm tra lần thu, workflow đa nguồn, cảnh báo và Compose R14. | Phối hợp kiểm bản vá/HTTPS Superset, chốt role staging, diễn tập n8n và giữ execution theo lịch bảy ngày sau duyệt. |
| Vũ Tuấn Hiệp | CiviCRM giai đoạn 1, Compose profile và rà soát quyền nguồn. Tám view dùng lại DDL Hiệp/Trang đã bàn giao. | Xác nhận quyền và lịch từng nguồn, thêm minh chứng ETL đa nguồn và mẫu chất lượng; xác minh CRM thật nếu giữ trong demo mở rộng. |
| Dương Quỳnh Trang | Không có commit mới qua `22195c7..ba6835a`; DDL, Pandas, SQL đối chiếu và đặc tả BI trước đó được dùng để kiểm tám dataset. | Dựng dashboard Thị trường/Chất lượng, đối chiếu KPI và bộ lọc; chốt dataset Thu mua và xuất ba dashboard. |
| Lưu Tuấn Minh | CF-006 cảnh báo, giao việc, lịch sử, Tin và workflow RSS. Triển khai chính CF-012, đã tích hợp qua PR #40 ngày 14/12. | Kiểm tra trực quan Assistant trên môi trường cô lập, phối hợp QA Tin và rubric AI. |

### CF-012 Assistant đã tích hợp — 14/12/2026

- [PR #40](https://github.com/DangHuy1302/project-htkdtm/pull/40) đã merge tại `6d338f9`. Lưu Tuấn Minh triển khai chính CF-006 và CF-012 (`ffa3988`, `95e4f70`). Bùi Đăng Huy review, sửa sáu phát hiện (`232242a`), merge PR #40 (`6d338f9`) và bổ sung hỗ trợ tiếng Việt không dấu cùng kiểm thử phân quyền (`03bc018`).
- **85/85 Assistant/API và 485/485 backend tích hợp** tại `6d338f9` trên PostgreSQL cô lập; sau `03bc018` đạt **102/102** (`89` Assistant + `13` Procurement). Không tuyên bố full backend suite đã chạy lại ở `63cd621` vì phần sau chỉ cập nhật tài liệu/export BI.
- Assistant chỉ đọc, cờ `CAFEFLOW_ASSISTANT_ENABLED` mặc định tắt; tin dùng fixture có nhãn, chưa chạy LLM thật. Roadmap cá nhân Huy **33/42**, nghiệm thu nhóm **17 ĐL, 0 ĐNT**. [Báo cáo kỹ thuật](cf-012-implementation-report.md)

### Tổng kết cuối ngày 14/12/2026 tại SHA chốt kỹ thuật `63cd621`

- **Phạm vi & phương pháp đếm:** Thống kê theo `git log 63cd621 -- nhom08-65httt/` (chỉ cộng `--numstat` của commit trực tiếp, không cộng diff của merge commit). Toàn bộ có **178 commit** (`156` trực tiếp, `22` merge: `76` `feat`, `20` `fix`, `53` `docs`, `6` `test`, `1` khác), **`+45.989 / -3.155`** dòng. Riêng ngày **14/12/2026 (ICT)** có **25 commit** (`19` trực tiếp, `6` merge), **`+8.693 / -1.427`** dòng.
- **Giải thích đối chiếu `8a33d4b..63cd621`:** Trong khoảng này có 7 SHA xuất hiện trên nhánh (`8b6721e`, `ed53ff2`, `7f74ecb`, `7e79d1d`, `03bc018`, `fb8fb3e`, `63cd621`), nhưng `git log 63cd621 -- nhom08-65httt/` tăng **+6 commit** (`172 -> 178`) vì merge commit `7e79d1d` (Merge PR #44) có cây trùng parent 2 (`7f74ecb`) nên bị Git history simplification lược bỏ khi lọc pathspec `nhom08-65httt/`.
- **Quy mô `HEAD` (`63cd621`):** **331** tệp tracked (**328** tệp văn bản, **3** tệp nhị phân `.docx`/`.xlsx`), **42.189** dòng vật lý (`+2.391` dòng so với `39.798` tại `8a33d4b`): Backend `114` (`12.963`), Kiểm thử `59` (`12.626`), Superset `44` (`4.836`), Template/Static `39` (`4.730`), Tài liệu `47/44` (`4.007`), SQL `12` (`1.131`), n8n `6` (`1.306`), Cấu hình `10` (`590`).

| Thành viên | Trực tiếp | Merge | Tổng dòng (+ / -) | Ngày 14/12 (trực tiếp / merge / + / -) | Phân công & trạng thái cuối 14/12 |
| --- | ---: | ---: | --- | --- | --- |
| **Bùi Đăng Huy** | 83 | 5 | +18.666 / -1.470 | 8 / 4 / +1.979 / -208 | Tiếp nhận chuyển DB nghiệp vụ thật, RLS Thu mua, QA, AI thật, E2E và nghiệm thu. |
| **Bùi Gia Hiếu** | 23 | 12 | +6.198 / -210 | 2 / 1 / +371 / -34 | Hoàn thành reporting view Thu mua (`7f74ecb`, PR #44 `7e79d1d`); còn vận hành n8n và log thật (`R14`). |
| **Vũ Tuấn Hiệp** | 20 | 2 | +4.874 / -210 | 2 / 1 / +347 / -33 | Bổ sung `CF-005B`, provenance VCB, khung 60 tin (`8b6721e`); còn quyền nguồn, corpus 60 tin thật, đối chiếu giá/FX và chuẩn hóa đơn vị SQL. |
| **Dương Quỳnh Trang** | 19 | 0 | +7.144 / -1.146 | 6 / 0 / +5.812 / -1.144 | Sửa 2 lỗi KPI (`fb8fb3e`) và hoàn thành 3 dashboard / 24 chart (`63cd621`, `TRANG DASHBOARD IMPLEMENTATION HANDOVER READY`); `CF-013G–H` Analytics Lab đánh giá riêng. |
| **Lưu Tuấn Minh** | 11 | 3 | +9.107 / -119 | 1 / 0 / +184 / -8 | Hoàn thành triển khai chính `CF-006` và `CF-012` (`ffa3988`, `95e4f70`); không giao thêm nhiệm vụ mặc định. |
| **Toàn nhóm** | **156** | **22** | **+45.989 / -3.155** | **19 / 6 / +8.693 / -1.427** | Giữ nguyên **33/42** mốc Huy và **17 ĐL, 0 ĐNT**. |

## Cập nhật ngày 15–16/12/2026 (tới SHA kỹ thuật `b8c51b1`)

- **UI Freeze (`0baa9e6`):** Hoàn thiện Shared Layout, `/login/` tập trung, `/bi/` 3 card, `/sources/`, Việt hóa Cảnh báo & Assistant (`88/88` test PASS).
- **Database thống nhất (`cafeflow_unified`) & `105` ICO thật:** Replay idempotent `105` quan sát ICO tháng 11/2026, đồng bộ ngưỡng độ mới `7` ngày ICO / `24` giờ VCB (`127/127` test PASS), kết nối Superset Thị trường & Chất lượng dữ liệu (`17/17` chart `HTTP 200`).
- **Analytics Lab (`CF-013G–H`, `c5e5b3c`) & RLS Thu mua (`06c2635`):** `9/9` test Analytics Lab + đối chiếu SQL 5 chuỗi ICO; migration `0005_procurement_alerts_rls_owner`, `86/86` test backend, `3` E2E Thu mua DEMO (`E2E-01`..`E2E-03`) và `16/16` ca kiểm thử Superset RLS sandbox (chưa bật RLS lên role `CafeFlow BI Analyst` chính thức).
- **Thu thập dữ liệu mở (`03201eb`, `b8c51b1`):**
  - `60/60` tài liệu tin mở đủ quyền (`30` NOAA Climate.gov `17 U.S.C. § 105` + `30` World Bank OKR `CC BY 3.0 IGO`, `20 dev / 40 holdout`, `0` trùng `event_group_id`) đã nạp idempotent vào `cafeflow_unified` (không trộn fixture; `gold_label` chờ chấm đôi).
  - **World Bank Pink Sheet (`PR-WB-PINK-01`, `CC BY 4.0 IGO`):** Đã tải & trích xuất `1.606` quan sát bình quân tháng `$/kg` (`803` Arabica, `803` Robusta) qua `parse_worldbank_pink_sheet()`; giữ tách khỏi chuỗi ngày `dw_price_observation`.
  - **Ma trận `CF-010E`:** `20/20` kịch bản ngoại tuyến (`34/34` test kết hợp PASS); chưa đánh giá model AI thật.
  - **Thống kê Git tại `b8c51b1` (`nhom08-65httt/`):** **192** commit (`170` trực tiếp, `22` merge), `+49.383 / -4.108` dòng, **348** tệp tracked (`345` văn bản, `44.630` dòng vật lý). Riêng `15/12`: `4` trực tiếp (`+52/-24`); `16/12 00:00–01:45 ICT`: `10` trực tiếp (`+2.721/-308`).
  - **Blocker còn mở:** FX bán VCB ngày thật (`0` quan sát do thiếu quyền nguồn), chạy Gemini thật + chấm đôi (`CF-009G`/`CF-010E`/`CF-011C`), áp dụng RLS `CafeFlow BI Analyst` chính thức (`CF-002C.3`/`CF-011A`), log 7 ngày n8n (`R14`, Hiếu) và biên bản `R17`. Giữ **33/42** (đề xuất đóng `CF-002C.2` lên `34/42` sau khi Huy kiểm tra trực quan `/news/` + `/alerts/`) và **17 ĐL, 0 ĐNT**.

## Phụ thuộc còn mở

- **AI và tin** — Hiệp/Huy xác nhận quyền lưu, hiển thị, gửi nội dung; Huy chốt provider/model/transport, chi phí và mốc khóa rubric, rồi thử tập phát triển trước khi mở 40 tin holdout. Bản tin cần tối thiểu 20 tình huống độc lập, evidence và phân tích lỗi thực đo. CF-002C.2 còn cần tin thật được phép và kiểm tra UI. [Quy trình đánh giá](quy-trinh-danh-gia-ai.md)
- **BI và tự động hóa** — Bản 4.1.2 hiện phục vụ loopback. Chờ bản vá, HTTPS/ACL được duyệt, Trang dựng dashboard và Analyst kiểm chứng. R14 chờ policy, quyền nguồn, lịch và chuỗi execution. Rule thiếu ở CF-003K dùng mốc cố định; đánh giá sau run thành công chưa bao phủ kỳ mất dữ liệu do collector lỗi.
- **Hồ sơ nghiệm thu** — 17 ĐL, 0 CXN, 0 CKT, 0 ĐNT. CF-011E/CF-DOC-004 cần biên bản chung. Giữ minh chứng lịch sử ICO 205/200, FX 52 và đối chiếu chi phí 80.495.801 VND ở môi trường trước; tách dữ liệu thị trường thật khỏi 18 bài mẫu TH5 và fixture/mock. [Lịch sử hồ sơ tại 04/12](https://github.com/DangHuy1302/project-htkdtm/blob/22195c7/nhom08-65httt/docs/tien-do-trien-khai.md) · [Kịch bản demo](kich-ban-demo.md)

[roadmap]: https://docs.google.com/document/d/1NBf_YAsHBcezYAvn864-obsw613Y6-VEuVQbOdRrg_A/edit
[pr31]: https://github.com/DangHuy1302/project-htkdtm/pull/31
[news-ui]: https://github.com/DangHuy1302/project-htkdtm/commit/059b36a
[ai-schema]: https://github.com/DangHuy1302/project-htkdtm/commit/c62324b
[ai-store]: https://github.com/DangHuy1302/project-htkdtm/commit/551c100
[brief-evidence]: https://github.com/DangHuy1302/project-htkdtm/commit/f3b586b
[brief-storage]: https://github.com/DangHuy1302/project-htkdtm/commit/c93eea5
[bi-nav]: https://github.com/DangHuy1302/project-htkdtm/commit/cd04cef
[ai-eval]: https://github.com/DangHuy1302/project-htkdtm/commit/620fefc

[ico]: https://github.com/DangHuy1302/project-htkdtm/commit/f63ee2e
[handoff]: https://github.com/DangHuy1302/project-htkdtm/commit/c33dae6
[audit]: https://github.com/DangHuy1302/project-htkdtm/commit/7b62b50
[layout]: https://github.com/DangHuy1302/project-htkdtm/commit/d6d4601
[home]: https://github.com/DangHuy1302/project-htkdtm/commit/19c7b39
[doc1]: https://github.com/DangHuy1302/project-htkdtm/commit/23c6274
[doc2]: https://github.com/DangHuy1302/project-htkdtm/commit/9115e49
[doc3]: https://github.com/DangHuy1302/project-htkdtm/commit/181db94
[sync]: https://github.com/DangHuy1302/project-htkdtm/commit/366d3dc
[pr12]: https://github.com/DangHuy1302/project-htkdtm/pull/12
[pr13]: https://github.com/DangHuy1302/project-htkdtm/pull/13
[pr14]: https://github.com/DangHuy1302/project-htkdtm/pull/14
[pr15]: https://github.com/DangHuy1302/project-htkdtm/pull/15
[pr16]: https://github.com/DangHuy1302/project-htkdtm/pull/16
[pr17]: https://github.com/DangHuy1302/project-htkdtm/pull/17
[n8nspec]: https://github.com/DangHuy1302/project-htkdtm/commit/584a427
[n8nrev]: https://github.com/DangHuy1302/project-htkdtm/commit/891a224
[n8n]: https://github.com/DangHuy1302/project-htkdtm/commit/ba46d28
[n8nreadme]: https://github.com/DangHuy1302/project-htkdtm/commit/0f2386c
[n8nendpoint]: https://github.com/DangHuy1302/project-htkdtm/commit/91fe455
[b2]: https://github.com/DangHuy1302/project-htkdtm/commit/936b21e
[b3]: https://github.com/DangHuy1302/project-htkdtm/commit/7a90970
[b4]: https://github.com/DangHuy1302/project-htkdtm/commit/5e69436
[b5]: https://github.com/DangHuy1302/project-htkdtm/commit/99a9e9e
[b6ui]: https://github.com/DangHuy1302/project-htkdtm/commit/b464524
[b6test]: https://github.com/DangHuy1302/project-htkdtm/commit/1c45f85
