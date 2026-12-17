# Kịch bản demo và kiểm chứng CafeFlow Market BI

Cập nhật 04/12/2026 theo `620fefc`. Kế thừa **319/319 test backend** từ PostgreSQL test riêng trên Windows. Các bước dưới đây tái hiện từng chức năng. R17 còn cần ba luồng đầu cuối có biên bản. [Tiến độ](tien-do-trien-khai.md) · [Bảng nghiệm thu](theo-doi-nghiem-thu.md)

## Chọn môi trường

| Môi trường | Minh chứng và giới hạn |
| --- | --- |
| Dữ liệu thị trường đã lưu | Đã đối chiếu chỉ đọc ICO 205/200 và FX 52. Môi trường này chưa có bảng snapshot, giữ nguyên dữ liệu. |
| PostgreSQL test riêng | Đã kiểm thử quyền, snapshot và audit cảnh báo, lưu phân tích AI, lưu/đọc bản tin và điều hướng BI. Dữ liệu fixture và mock transport thuộc môi trường test. Django tạo và dọn DB test. |
| Kiểm tra giao diện | CF-007D–H đã mở bảy trang Django render từ fixture trong Edge, 1440 và 390 px. Bao gồm danh sách, form, lịch sử, rỗng và lỗi. |
| Hồ sơ TH5 | Tin dùng 18 bài mẫu có banner và đã review desktop. n8n có hai execution CLI đã lưu với kết quả 200 và 409 khi khóa. Đây là bằng chứng lịch sử; lịch chạy vẫn chưa được nghiệm thu. |

## Luồng 1 — Thị trường

1. Mở `/`, `/market/`, `/market/exchange-rates/` trên môi trường đang dùng. Tổng quan có bộ lọc 30 ngày, 90 ngày và toàn bộ. Hiển thị riêng ngày hiệu lực, lần thu thập và độ mới.
2. Đối chiếu `GET /api/v1/prices/?source=ico&series=robustas&price_type=indicator` và `GET /api/v1/exchange-rates/?currency=USD`. Trong dữ liệu đã kiểm chứng, ICO ID 205 là **140,2700 US cents/lb**, ID 200 là **136,2900 US cents/lb**; biến động **+2,9202%**. FX bán USD ID 52 là **26.030 VND/USD**.
3. Trên môi trường khác, lấy ID/ngày hiệu lực thực tế trước khi trình bày. Dùng [SQL ICO](../src/database/doi-chieu-kpi-ico.sql), [SQL FX](../src/database/doi-chieu-ty-gia-vcb.sql) và [hồ sơ nguồn](kiem-chung-ico.md).

## Luồng 2 — Kế hoạch và snapshot

Chạy luồng ghi bên dưới trên PostgreSQL thử nghiệm đã migrate, có tài khoản và giá/FX được cấp. `/procurement/` là trang tính nhanh. Điểm vào lưu kế hoạch là `/procurement/plans/`.

1. Đăng nhập tại `/procurement/login/` bằng Analyst hoặc Admin. Tạo kế hoạch, chọn mã hàng hóa tương ứng chuỗi Robustas, nhập khối lượng và ngân sách.
2. Mở **Lập kịch bản** từ kế hoạch. Chọn **Lập kế hoạch hiện tại**, chuỗi giá, loại FX bán và ID nếu cần. Dùng 1.000 kg và 85.000.000 VND giả định. Trên cặp ICO 205/FX 52 đã đối chiếu chỉ đọc, kết quả là **80.495.801 VND**, chênh **−4.504.199 VND (−5,30%)**. Chế độ lịch sử từ chối FX hiệu lực sau mốc giá.
3. Bấm **Tính và lưu kịch bản**, đọc bản ghi, quay về lịch sử rồi sửa kế hoạch. Mở lại snapshot cũ để xác nhận bản giá/FX, ngân sách và kết quả giữ nguyên. Gửi lại POST hợp lệ tạo revision mới, còn refresh trang chi tiết chỉ đọc. Flow lưu/đọc và ca sai quyền, stale version đã qua test PostgreSQL; chưa lưu snapshot trên CSDL thị trường hiện có. [Hợp đồng API](hop-dong-api-thu-mua.md)

## Luồng 3 — Cảnh báo và audit

1. Chạy ca `alerts.test_pipeline` để tái hiện sáu loại cảnh báo với rule/priority fixture. Ba loại giá đã đối chiếu thêm chỉ đọc trên cặp ICO 200/205, với ngưỡng minh họa 140 US cents/lb và 2%. Cảnh báo ngân sách đọc snapshot test; chất lượng dữ liệu PRICE/FX/NEWS dùng fixture.
2. Trong test, hai transaction cùng tới INSERT phải trả một `created`, một `existing` và cùng ID. Kiểm tra đọc event qua `GET /api/v1/alerts/{id}/` và lịch sử qua `/actions/`. Dùng Admin phân công, người được giao xử lý theo `expected_version` và `request_id`.
3. Sau khi resolve, chạy lại cùng khóa để kiểm tra evidence, trạng thái, người phụ trách và audit giữ nguyên. Cùng khóa không mở lại resolved/dismissed. Chưa bật n8n tích hợp cảnh báo hoặc mở giao diện xử lý. [Điểm gọi nội bộ](tich-hop-luu-canh-bao.md) · [Hợp đồng API](hop-dong-api-canh-bao.md)

## Tin, AI, n8n và Superset

- **Tin** — Đăng nhập với Admin/Analyst/superuser để mở `/news/`, chi tiết hoặc `GET /api/v1/news/`. Web hiện hiển thị metadata và liên kết nguồn, tìm theo tiêu đề. Bản fixture TH5 có banner và 18 bài mẫu là minh chứng của bản trước. Sidebar Tin, quyền trích đoạn và môi trường tin thật còn mở. [Hợp đồng Tin](hop-dong-api-tin-thi-truong.md)
- **AI phân tích tin** — Trình bày model, migration `market.0004`, validator và kiểm thử hai kết nối PostgreSQL cùng tranh một khóa. Chỉ một lần xử lý giữ chỗ và gọi mock transport trong ca cạnh tranh. Dùng hồ sơ kỹ thuật để minh họa; chưa có lượt chạy model thật hoặc kết quả chấm holdout. [Đặc tả AI](dac-ta-ai-phan-tich-tin.md) · [Quy trình đánh giá](quy-trinh-danh-gia-ai.md)
- **Bản tin** — Trên PostgreSQL test với migration `market.0005`, dùng fixture CF-010D để minh họa `/briefs/` và `GET /api/v1/briefs/`. Mở bản nháp ngày/tuần, đối chiếu mốc dữ liệu, KPI, ID chứng cứ và trạng thái thiếu nguồn. Ca kiểm thử đã xác nhận bản nháp cũ giữ nguyên khi quan sát gốc đổi. Ma trận 22 tình huống dùng fixture/mock, còn chờ đánh giá độc lập. [Đặc tả bản tin](dac-ta-ban-tin-thi-truong.md)
- **n8n** — Dùng lịch sử CLI ICO đã lưu nếu cần minh họa. Workflow có cấu hình 08:30 ICT nhưng không có bằng chứng chạy đa nguồn, bước cảnh báo hoặc đủ bảy ngày theo lịch. [Đặc tả n8n](dac-ta-tich-hop-n8n.md)
- **Superset và nguồn** — Menu **Nguồn dữ liệu** mở `/#source-status` trên Tổng quan. `/bi/` kiểm quyền CafeFlow và hiện liên kết khi môi trường có `CAFEFLOW_BI_DASHBOARD_URL` hợp lệ. Chưa xác minh URL dashboard, quyền Analyst và truy cập Superset thực tế. Sáu view đã thực thi trên DB test và hai view bổ sung cần kiểm lại. [Điều hướng BI](dieu-huong-bi.md) · [Hướng dẫn Superset](../README.md#khởi-tạo-và-bàn-giao-apache-superset-bi)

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

Lệnh khởi động web áp dụng migration vào DB của project đã chọn. Django suite tạo DB test riêng. Chỉ seed fixture có nhãn hoặc thu thập nguồn có quyền trên môi trường demo đã được phép. Mở cổng `DJANGO_PORT` (mặc định 8000), xác nhận SHA, vai trò, ngày dữ liệu và số quan sát trước buổi demo. Phiên tổng kết này kế thừa kết quả tại `620fefc`.
