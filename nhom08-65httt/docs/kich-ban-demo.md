# Kịch bản demo và kiểm chứng CafeFlow Market BI

Cập nhật 13/12/2026 theo `ba6835a`. Kế thừa **400/400 test backend** tại `b729290` trên PostgreSQL cô lập. Các mục dưới đây tái hiện từng phần đã kiểm chứng. R17 còn cần ba luồng đầu cuối có biên bản trong môi trường nghiệm thu. [Tiến độ](tien-do-trien-khai.md) · [Bảng nghiệm thu](theo-doi-nghiem-thu.md)

## Chọn môi trường

| Môi trường | Minh chứng và giới hạn |
| --- | --- |
| Dữ liệu thị trường đã lưu | Đã đối chiếu chỉ đọc ICO 205/200 và FX 52. Môi trường này chưa có bảng snapshot, giữ nguyên dữ liệu. |
| PostgreSQL test riêng | Đã kiểm thử quyền, snapshot và audit cảnh báo, lưu phân tích AI, lưu/đọc bản tin và điều hướng BI. Dữ liệu fixture và mock transport thuộc môi trường test. Django tạo và dọn DB test. |
| Kiểm tra giao diện | CF-007D–H đã mở bảy trang Django render từ fixture trong Edge, 1440 và 390 px. Bao gồm danh sách, form, lịch sử, rỗng và lỗi. |
| Hồ sơ TH5 | Tin dùng 18 bài mẫu có banner và đã review desktop. n8n có hai execution CLI đã lưu với kết quả 200 và 409 khi khóa. Đây là bằng chứng lịch sử; lịch chạy vẫn chưa được nghiệm thu. |
| BI cô lập | Superset 4.1.2 tại `http://127.0.0.1:8088/`, có 105 quan sát ICO thật từ 21 ngày tháng 11, tám dataset và hai vai trò đã kiểm. DB này tách khỏi DB thị trường/fixture; view FX và Tin trả rỗng. Chưa có dashboard đã xuất bản. [Bàn giao Superset](ban-giao-superset.md) |

## Luồng 1 — Thị trường

1. Mở `/`, `/market/`, `/market/exchange-rates/` trên môi trường đang dùng. Tổng quan có bộ lọc 30 ngày, 90 ngày và toàn bộ. Hiển thị riêng ngày hiệu lực, lần thu thập và độ mới.
2. Đối chiếu `GET /api/v1/prices/?source=ico&series=robustas&price_type=indicator` và `GET /api/v1/exchange-rates/?currency=USD`. Trong dữ liệu đã kiểm chứng, ICO ID 205 là **140,2700 US cents/lb**, ID 200 là **136,2900 US cents/lb**; biến động **+2,9202%**. FX bán USD ID 52 là **26.030 VND/USD**.
3. Trên môi trường khác, lấy ID/ngày hiệu lực thực tế trước khi trình bày. Dùng [SQL ICO](../src/database/doi-chieu-kpi-ico.sql), [SQL FX](../src/database/doi-chieu-ty-gia-vcb.sql) và [hồ sơ nguồn](kiem-chung-ico.md).
4. Khi diễn tập lỗi FX trên DB test, mở API với observation thiếu raw hoặc thiếu hash. Kết quả sau `81b127d` là HTTP 200 với `content_hash: null`; giá trị hash đã có được giữ nguyên. [Kiểm chứng HTTP](kiem-chung-van-hanh.md)

## Luồng 2 — Kế hoạch và snapshot

Chạy luồng ghi bên dưới trên PostgreSQL thử nghiệm đã migrate, có tài khoản và giá/FX được cấp. `/procurement/` là trang tính nhanh. Điểm vào lưu kế hoạch là `/procurement/plans/`.

1. Đăng nhập tại `/procurement/login/` bằng Analyst hoặc Admin. Tạo kế hoạch, chọn mã hàng hóa tương ứng chuỗi Robustas, nhập khối lượng và ngân sách.
2. Mở **Lập kịch bản** từ kế hoạch. Chọn **Lập kế hoạch hiện tại**, chuỗi giá, loại FX bán và ID nếu cần. Dùng 1.000 kg và 85.000.000 VND giả định. Trên cặp ICO 205/FX 52 đã đối chiếu chỉ đọc, kết quả là **80.495.801 VND**, chênh **−4.504.199 VND (−5,30%)**. Chế độ lịch sử từ chối FX hiệu lực sau mốc giá.
3. Bấm **Tính và lưu kịch bản**, đọc bản ghi, quay về lịch sử rồi sửa kế hoạch. Mở lại snapshot cũ để xác nhận bản giá/FX, ngân sách và kết quả giữ nguyên. Gửi lại POST hợp lệ tạo revision mới, còn refresh trang chi tiết chỉ đọc. Flow lưu/đọc và ca sai quyền, stale version đã qua test PostgreSQL; chưa lưu snapshot trên CSDL thị trường hiện có. [Hợp đồng API](hop-dong-api-thu-mua.md)

## Luồng 3 — Cảnh báo và audit

1. Chạy ca `alerts.test_pipeline` để tái hiện sáu loại cảnh báo với rule/priority fixture. Ba loại giá đã đối chiếu thêm chỉ đọc trên cặp ICO 200/205, với ngưỡng minh họa 140 US cents/lb và 2%. Cảnh báo ngân sách đọc snapshot test; chất lượng dữ liệu PRICE/FX/NEWS dùng fixture.
2. Trong test, hai transaction cùng tới INSERT phải trả một `created`, một `existing` và cùng ID. Kiểm tra đọc event qua `GET /api/v1/alerts/{id}/` và lịch sử qua `/actions/`. Dùng Admin phân công, người được giao xử lý theo `expected_version` và `request_id`.
3. Sau khi resolve, chạy lại cùng khóa để kiểm tra evidence, trạng thái, người phụ trách và audit giữ nguyên. Cùng khóa không mở lại resolved/dismissed. Dùng giao diện Cảnh báo của CF-006 và thử vai trò ngoài phạm vi sau khi bỏ giao. CF-011B đã kiểm qua PostgreSQL cô lập; khi trình diễn, ghi rõ đang dùng fixture hay dữ liệu được phép. [Điểm gọi nội bộ](tich-hop-luu-canh-bao.md) · [Hợp đồng API](hop-dong-api-canh-bao.md)

## Tin, AI, n8n và Superset

- **Tin** — Đăng nhập với Admin/Analyst/superuser đang hoạt động để mở menu Tin, `/news/`, chi tiết hoặc `GET /api/v1/news/`. Web hiển thị metadata và liên kết nguồn, tìm theo tiêu đề; API trả excerpt rỗng. Bản fixture TH5 có banner và 18 bài mẫu. Chờ quyền trích đoạn và môi trường tin thật được phép. [Hợp đồng Tin](hop-dong-api-tin-thi-truong.md)
- **Assistant (CF-012)** — Đã tích hợp tại `6d338f9`. Chỉ khi được phép thử trên môi trường cô lập, đặt `CAFEFLOW_ASSISTANT_ENABLED=1`, đăng nhập rồi mở `/assistant/`. Kiểm tra câu trả lời, dẫn chứng, thời điểm dữ liệu và nhãn fixture Tin. Cờ mặc định tắt. Đã kiểm thử tự động UI/API với mock/fixture. Còn kiểm tra trực quan desktop/mobile và LLM thật. [Ma trận test Assistant](cf-012-assistant-test-matrix.md)
- **AI phân tích tin** — Trình bày model, migration `market.0004`, validator và kiểm thử hai kết nối PostgreSQL cùng tranh một khóa. Chỉ một lần xử lý giữ chỗ và gọi mock transport trong ca cạnh tranh. Dùng hồ sơ kỹ thuật để minh họa; chưa có lượt chạy model thật hoặc kết quả chấm holdout. [Đặc tả AI](dac-ta-ai-phan-tich-tin.md) · [Quy trình đánh giá](quy-trinh-danh-gia-ai.md)
- **Bản tin** — Trên PostgreSQL test với migration `market.0005`, dùng fixture CF-010D để minh họa `/briefs/` và `GET /api/v1/briefs/`. Mở bản nháp ngày/tuần, đối chiếu mốc dữ liệu, KPI, ID chứng cứ và trạng thái thiếu nguồn. Ca kiểm thử đã xác nhận bản nháp cũ giữ nguyên khi quan sát gốc đổi. Ma trận 22 tình huống dùng fixture/mock, còn chờ đánh giá độc lập. [Đặc tả bản tin](dac-ta-ban-tin-thi-truong.md)
- **n8n** — Dùng export và báo cáo để trình bày collector thành công → rule → event/dedup sau PR #38; PR #39 bổ sung Compose restart/healthcheck. Tách HTTP mock của Hiếu và lịch sử CLI ICO khỏi execution tự động thật. Khi thu minh chứng R14, chỉ dùng nguồn và policy đã duyệt, ghi liên tiếp ít nhất bảy ngày theo run ID và event ID. [Vận hành n8n](van-hanh-n8n-da-nguon.md) · [Policy dự thảo](chinh-sach-canh-bao-van-hanh.md)
- **Superset và nguồn** — Trên máy BI, đăng nhập tại `http://127.0.0.1:8088/` bằng tài khoản được cấp. Mở **Datasets → Explore**, đọc `v_ico_robustas_kpi` và so với [SQL kiểm chứng](../src/database/kiem-tra-reporting-views.sql). Kỳ vọng **145,35 và 144,61 US cents/lb**, tăng **0,74 (+0,5117%)**; Builder và Analyst đều đã đọc được tám dataset qua Chart Data. Trang tiếp tục dựng dashboard, native filters và export. `/bi/` chỉ liên kết khi đã cấu hình đích hợp lệ; Tailscale đang chờ bản vá và phê duyệt HTTPS/ACL. [Điều hướng BI](dieu-huong-bi.md) · [Bàn giao Superset](ban-giao-superset.md)
- **CiviCRM** — Có profile riêng, test mock tra cứu/gắn tổ chức và ca cấu hình tắt CRM. Chỉ mô tả phạm vi mock/config trong demo hiện tại. [Tích hợp CiviCRM](tich-hop-civicrm.md)

## 1. Chuẩn bị web/db bằng Compose nếu cần

Thực hiện khi được phép trên môi trường demo riêng với PostgreSQL. Dùng worktree hoặc bản xuất Git sạch tại SHA kiểm chứng để tránh đưa tệp cục bộ vào build context. Chuẩn bị `.env` riêng, chọn cổng trống và tên project khác với môi trường đang bảo toàn. Compose cho phép chạy riêng web/db khi chưa cấu hình CRM hoặc Superset. Xem checklist, ca lỗi và minh chứng vận hành trước khi diễn tập. [README nhóm](../README.md#chuẩn-bị-và-chạy-compose-trên-windows) · [Checklist vận hành](kiem-chung-van-hanh.md)

```powershell
Set-Location nhom08-65httt/src
docker compose -p cafeflow-demo config --quiet db web
docker compose -p cafeflow-demo up -d --build db web
docker compose -p cafeflow-demo exec -T web python manage.py migrate --check
docker compose -p cafeflow-demo exec -T web python manage.py check
docker compose -p cafeflow-demo exec -T web python manage.py init_groups
docker compose -p cafeflow-demo exec -T web python manage.py test --noinput
```

Lệnh khởi động web áp dụng migration vào DB của project đã chọn. Django suite tạo DB test riêng. Chỉ seed fixture có nhãn hoặc thu thập nguồn có quyền trên môi trường demo đã được phép. Mở cổng `DJANGO_PORT` (mặc định 8000), xác nhận SHA, vai trò, ngày dữ liệu và số quan sát trước buổi demo. Phiên tổng kết kế thừa suite tại `b729290`; không chạy lại khi chỉ đổi tài liệu.
