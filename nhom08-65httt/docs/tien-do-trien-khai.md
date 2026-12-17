# Tiến độ triển khai CafeFlow Market BI

- **Dự án** CafeFlow Market BI, Nhóm 8, lớp 65HTTT, học phần Hệ thống Kinh doanh thông minh.
- **Nhóm trưởng** Bùi Đăng Huy.
- **Cập nhật** 04/12/2026, giờ Việt Nam. Tổng kết cuối ngày.
- **SHA chốt kỹ thuật và thống kê** Nhánh `nhom08-65httt` tại `620fefc4fda7ebfce5a0c3b0cbd407decb0675d4`, local khớp origin trước khi cập nhật tài liệu. Kế thừa **319/319 test backend** trên PostgreSQL test riêng tại SHA này. Roadmap cá nhân Huy **32/42**.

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

## Roadmap cá nhân tại ngày chốt

| Trạng thái | Số mốc | Phạm vi |
| --- | ---: | --- |
| Hoàn thành | 32 | CF-002B.2–B.6, CF-002C.1, CF-007A–H, CF-008A–F, CF-009A–F, CF-010A–D, CF-DOC-002 và CF-DOC-003. |
| Triển khai một phần | 4 | CF-002C.2, CF-002C.3, CF-009G và CF-010E. |
| Chưa triển khai | 6 | CF-011A–E và CF-DOC-004. |

Roadmap dùng để theo dõi triển khai kỹ thuật. [Roadmap 42 mốc][roadmap] và [bảng nghiệm thu](theo-doi-nghiem-thu.md) có phạm vi khác nhau.

## Kết quả kiểm chứng và giới hạn

- ICO thật ID 205/200 là 140,2700/136,2900 US cents/lb, biến động +2,9202%. Cặp ICO 205 và FX bán USD 52 cho chi phí tham chiếu 80.495.801 VND với 1.000 kg/ngân sách 85 triệu giả định; chênh −4.504.199 VND (−5,30%). Đối chiếu chỉ đọc. CSDL thị trường dùng để đối chiếu chưa có bảng snapshot; cuộc thử lưu và cảnh báo ngân sách dùng DB test riêng.
- Bảy trang thu mua render từ fixture đã mở trong Edge desktop/mobile. 18 bài Tin mẫu TH5 đã review desktop, không tính vào 60 tin sạch. Test backend, đối chiếu SQL và ảnh giao diện là các loại minh chứng riêng. Chưa có ba luồng nghiệm thu R17 đầy đủ.
- CF-SYNC-004 đã kiểm Compose và sáu view/quyền BI trên DB test. Superset 4.1.2 hoạt động theo báo cáo của Hiếu; chưa xác minh quyền của Trang hay đủ tám view. Hồ sơ n8n có hai execution CLI ICO; chưa bật tích hợp cảnh báo, chưa chứng minh lịch đa nguồn hay đủ bảy ngày.
- Bộ 319 test của ngày 04/12 dùng PostgreSQL test riêng. AI và bản tin dùng fixture/mock, chưa có lượt đánh giá vận hành. Kết quả test từ các SHA khác là lịch sử, mỗi tổng số áp dụng cho một phiên bản.

## Thống kê Git tại SHA chốt

Chỉ tính `nhom08-65httt/` trên lịch sử nhánh nhóm đến `620fefc`. Mỗi commit tính một lần. Merge có thay đổi trong thư mục nhóm so với parent thứ nhất được đếm riêng. Lượt thêm/xóa theo `git --numstat --no-renames` của commit trực tiếp để giữ cách đếm kỳ trước. Thao tác đổi tên có thể hiện thành lượt thêm và xóa. Phân loại theo tiền tố thông điệp; phạm vi `src/` gồm cả test, migration và cấu hình.

| Toàn lịch sử / Tác giả | Tổng commit | Trực tiếp | Merge | feat | fix | docs | test | chore | Khác | Thêm | Xóa | Net |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Bùi Đăng Huy | 61 | 59 | 2 | 35 | 3 | 20 | 1 | 0 | 0 | 15.716 | 1.094 | 14.622 |
| Bùi Gia Hiếu | 36 | 17 | 19 | 12 | 0 | 4 | 0 | 0 | 1 | 4.010 | 108 | 3.902 |
| Vũ Tuấn Hiệp | 22 | 14 | 8 | 5 | 3 | 5 | 0 | 0 | 1 | 4.290 | 348 | 3.942 |
| Dương Quỳnh Trang | 13 | 13 | 0 | 8 | 0 | 5 | 0 | 0 | 0 | 1.332 | 2 | 1.330 |
| Lưu Tuấn Minh | 3 | 3 | 0 | 2 | 0 | 1 | 0 | 0 | 0 | 714 | 26 | 688 |
| **Toàn nhóm** | **135** | **106** | **29** | **62** | **6** | **35** | **1** | **0** | **2** | **26.062** | **1.578** | **24.484** |

Có **68 commit feat/fix** và **73 commit trực tiếp chạm `src/`**. Đối chiếu tên tác giả với danh sách nhóm. Huy còn dùng `DangHuy1302` và `Đăng Huy`, Hiếu dùng `Lovefjve` và `Gia Hiếu`, Hiệp dùng `VŨ TUẤN HIỆP`, Trang dùng `Duong Quynh Trang`. Thống kê mô tả lịch sử Git, không dùng để chấm đóng góp.

### So với lần tổng kết trước

Mốc hồ sơ trước đã push tại `0d18cdd`. Bảng dưới tính sau mốc đó đến `620fefc`. Ngày trong Git được quy đổi sang UTC+7. Hai commit của Hiếu được tích hợp từ PR #31, có ngày commit 03/12. Bảy commit trong ngày 04/12 đều của Huy.

| Phạm vi / Tác giả | Tổng commit | Trực tiếp | Merge | Thêm | Xóa | Net |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Bùi Đăng Huy | 7 | 7 | 0 | 2.474 | 213 | 2.261 |
| Bùi Gia Hiếu | 2 | 1 | 1 | 104 | 14 | 90 |
| Vũ Tuấn Hiệp | 0 | 0 | 0 | 0 | 0 | 0 |
| Dương Quỳnh Trang | 0 | 0 | 0 | 0 | 0 | 0 |
| Lưu Tuấn Minh | 0 | 0 | 0 | 0 | 0 | 0 |
| **Toàn nhóm sau mốc tài liệu trước** | **9** | **8** | **1** | **2.578** | **227** | **2.351** |
| Trong ngày 04/12, giờ Việt Nam | 7 | 7 | 0 | 2.474 | 213 | 2.261 |

## Tệp và dòng vật lý tại SHA chốt

Đếm blob văn bản tại `620fefc`, gồm dòng trống và comment. Mỗi tệp thuộc đúng một nhóm theo thứ tự fixture, migration, test rồi loại tệp/phân hệ. Có 203 tệp Git theo dõi, trong đó 199 tệp văn bản được tính. Bốn tệp loại trừ gồm đề cương Word và ba `.gitkeep` rỗng. Workflow n8n thuộc cấu hình. Không có export dashboard Superset đã theo dõi. Tăng 22 tệp văn bản và 2.344 dòng vật lý so với mốc thống kê `7db505f`.

| Phạm vi | Tệp | Dòng vật lý |
| --- | ---: | ---: |
| Backend Python | 73 | 9.115 |
| Frontend HTML/CSS/JS | 27 | 1.874 |
| SQL và Data Engineering | 9 | 843 |
| Analytics Python/Pandas | 3 | 187 |
| Test | 38 | 7.834 |
| Migration | 12 | 560 |
| Cấu hình và vận hành | 12 | 633 |
| Tài liệu Markdown | 21 | 2.044 |
| Fixture | 4 | 100 |
| **Tổng văn bản** | **199** | **23.190** |

### Dòng vật lý theo tác giả tại SHA chốt

`git blame` quy dòng cho tác giả commit gần nhất tác động tới dòng đó. Cột **Tệp có dòng** đếm tệp có ít nhất một dòng được quy cho người đó. Một tệp có thể xuất hiện ở nhiều người. Chín tệp văn bản rỗng chỉ được tính ở bảng loại tệp. Mã nguồn trong bảng này gồm backend, frontend, SQL và analytics.

| Tác giả | Tệp có dòng | Mã nguồn | Test | Migration | Cấu hình | Tài liệu | Fixture | Tổng dòng |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Bùi Đăng Huy | 113 | 7.662 | 6.043 | 233 | 109 | 660 | 34 | 14.741 |
| Bùi Gia Hiếu | 46 | 1.286 | 1.233 | 252 | 516 | 578 | 0 | 3.865 |
| Vũ Tuấn Hiệp | 46 | 1.785 | 373 | 75 | 8 | 377 | 50 | 2.668 |
| Dương Quỳnh Trang | 15 | 859 | 185 | 0 | 0 | 259 | 16 | 1.319 |
| Lưu Tuấn Minh | 6 | 427 | 0 | 0 | 0 | 170 | 0 | 597 |
| **Toàn nhóm** | **190** | **12.019** | **7.834** | **560** | **633** | **2.044** | **100** | **23.190** |

## Đóng góp và việc tiếp theo

| Thành viên | Phần đã đối chiếu trong Git và hồ sơ kiểm chứng | Phần còn mở |
| --- | --- | --- |
| Bùi Đăng Huy | Nền ICO, Tổng quan, giao diện thu mua CF-007D–H và pipeline CF-008E–F. Bảy commit mới bổ sung quyền trang Tin, lưu AI, bản tin ngày/tuần, điều hướng BI và chấm ngoại tuyến. | Chốt quyền nội dung, transport/model, thực hiện đánh giá CF-009G và CF-010E khi đủ điều kiện. Còn policy vận hành cảnh báo và kiểm thử đầu cuối. |
| Bùi Gia Hiếu | Endpoint/lịch ICO, Superset, API/model từ PR #28–30. PR #31 thêm API người có thể nhận cảnh báo tại `b74ccf8`, đã merge `5aee1d7`. | Phối hợp Minh tích hợp giao diện giao việc, xác minh quyền Superset/URL dashboard với Trang và hoàn thiện bằng chứng n8n chạy theo lịch. |
| Vũ Tuấn Hiệp | Collector ICO/VCB/Giacaphe, từ điển và hồ sơ raw. `5b21bbc` cùng merge `bd7fba6` bổ sung `v_news_topics`, `v_collection_history` và GRANT. | Xác minh đủ tám view bằng role BI. Chốt quyền từng nguồn, lịch nguồn, tin thật được phép và 20 mẫu đối chiếu. |
| Dương Quỳnh Trang | Sáu DDL view ban đầu, SQL KPI và đặc tả Superset. `0918f1d`/`2408a36` có thống kê mô tả, xu hướng, biến động Pandas và fixture nằm ngoài suite backend. | Bàn giao URL, đối chiếu KPI trên Superset, xác minh ba dashboard và export cấu hình. |
| Lưu Tuấn Minh | `7ea566c` và `38181c4` nối danh sách/chi tiết Tin, lọc và phân trang. Bản fixture TH5 có minh chứng desktop. | Nối giao diện xử lý cảnh báo với API, phối hợp xác minh quyền nguồn và hỗ trợ chấm độc lập theo rubric. |

Sau `0d18cdd`, nhánh tích hợp chưa nhận thêm commit trong thư mục nhóm từ Hiệp, Trang và Minh. Bảng trên giữ các đóng góp đã đối chiếu trước đó.

## Phụ thuộc còn mở

- **Nguồn và quyền** — Hiệp/Huy cần chốt quyền lưu, hiển thị và gửi từng nguồn. Cần môi trường có tin thật được phép, kiểm tra giao diện và điều hướng Tin/Cảnh báo trước khi đóng CF-002C.2.
- **AI và bản tin** — Huy/Minh cần khóa model vận hành, rubric, tập phát triển và 40 tin holdout. Đánh giá bản tin cần ít nhất 20 ca độc lập và báo lỗi thực đo. [Quy trình đánh giá](quy-trinh-danh-gia-ai.md)
- **BI** — Trang/Hiếu bàn giao URL dashboard, quyền Superset Analyst và xác minh trên trình duyệt. Chưa có đủ minh chứng R11. [Điều hướng BI](dieu-huong-bi.md)
- **Tích hợp thực tế** — CF-011A–E và CF-DOC-004 chưa triển khai. Còn biên bản R17, bằng chứng lịch n8n đa nguồn và kiểm tra các môi trường demo. [Kịch bản demo](kich-ban-demo.md) · [README giảng viên](../../README.md)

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
