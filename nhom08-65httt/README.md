# CafeFlow Market BI — Nhóm 8

Học phần: Hệ thống Kinh doanh thông minh  
Giảng viên hướng dẫn: TS. Đỗ Oanh Cường  
Nhóm: `nhom08-65httt`

## 1. Trạng thái dự án (17/12/2026)

Full suite F8.11 đạt **582/582 test backend** trên PostgreSQL cô lập. Analytics Lab có minh chứng **9/9**. Rà soát giữ **36/42 hoàn thành**, **5/42 đạt có điều kiện** (`CF-009G`, `CF-010E`, `CF-011A`, `CF-011C`, `CF-011E`) và **1/42 còn mở** (`CF-DOC-004` chờ báo cáo, slide và hồ sơ cuối kỳ). Bảng nhóm giữ **17 ĐL, 0 ĐNT**.

- **Môi trường REAL & DEMO:** Preview host chạy qua launcher `manage_previews.ps1` (cấu hình sẵn ngưỡng freshness `ICO 7 ngày`, `VCB 24 giờ`): **REAL** (`127.0.0.1:18100` → `cafeflow_unified`: `380` quan sát ICO thật, **`108` quan sát tỷ giá tham chiếu USD/VND Frankfurter** `01/09–17/12/2026` [`26065.0000`, chuẩn hóa `00:00 UTC`], **`166` benchmark tháng World Bank Pink Sheet CC BY 4.0** `01/2020–11/2026`, `60` tin mở thật, `2` `NewsAnalysis` thật, `12` `MarketBrief` trong đó `#12` ngày `17/12/2026` có cả ICO `131.4100` và Frankfurter `26065.0000`, `0` FX Vietcombank, cùng `3` kế hoạch `[MO PHONG]`/`4` snapshot/`2` cảnh báo/`2` audit log) và **DEMO** (`127.0.0.1:18101` → `cafeflow_procurement_demo`: `4` kế hoạch, `3` cảnh báo, `3` ánh xạ RLS).
- **Thị trường, Thu mua & Tỷ giá (`F8.9–F8.10`):** `/market/` và `/market/exchange-rates/` đồng nhất dùng `26065.0000` (`17/12/2026`); `/procurement/` cho phép chọn `fx_rate_type="reference"` (`Tham chiếu tổng hợp (Frankfurter)`) hoặc `simulated_fx_vnd` (`[MO PHONG]`), tách biệt với Vietcombank (`BLOCKED`); `/sources/` hiển thị thêm `collect_frankfurter` và `import_worldbank_pink_sheet`.
- **Thu mua & Cảnh báo (`18100` & `DEMO`):** `/procurement/` và `/procurement/plans/` hỗ trợ tạo/sửa kế hoạch, nhập **tỷ giá giả định `[MO PHONG]` (`simulated_fx_vnd`) trực tiếp từ giao diện** khi thiếu VCB, `Snapshot` bất biến (`Decimal`) và trang chi tiết kịch bản không lỗi; `/alerts/` có 6 loại cảnh báo, khóa chống trùng SHA-256, `PriorityPolicy`, phân công và lịch sử audit. [Hợp đồng Thu mua](docs/hop-dong-api-thu-mua.md) · [Chính sách cảnh báo](docs/chinh-sach-canh-bao-van-hanh.md)
- **CiviCRM (giai đoạn 1):** Compose dùng profile `civicrm` riêng. CafeFlow hỗ trợ tìm/gắn tổ chức khi `CAFEFLOW_CIVICRM_ENABLED=1` (đã cập nhật `docker_desktop_gateway` `host.docker.internal:8760` tại `5158c4e`) và trả `503 civicrm_unavailable` an toàn khi tắt/không kết nối. [Hướng dẫn](docs/tich-hop-civicrm.md)
- **Tin & AI (`CF-009G`):** `/news/` và `/api/v1/news/` áp dụng RBAC và `permitted_excerpt`; `/news/31/` và `/news/35/` hiển thị kết quả `NewsAnalysis` + `Evidence` từ `gemini-3.5-flash-lite` (thực chi chưa được xác minh). Đã chạy đánh giá thật `20 dev` + `39/40 holdout` (`HO-017` `BLOCKED_RIGHTS`); Huy đã duyệt 16 ca bất đồng với Minh (`12 FALSE`, `4 UNCERTAIN`). `live_gemini_eval.py` bắt buộc `BudgetTracker` tại CLI `main()`. [Kết quả F6.3](docs/ket-qua-danh-gia-gemini-f6.3.md) · [Nghiệm thu F7](docs/nghiem-thu-phase-f7.md)
- **Bản tin & BI (`CF-010E`, `CF-011A`, `Superset 6.1.0`):** `/briefs/` có `MarketBrief #10` (`17/12/2026`, chế độ `backend`, `0` tin, `ICO within_threshold 2 ngày`, `VCB missing`); luồng `AI → MarketBrief` cùng kỳ được chứng minh qua `test_news_brief_workflow`. Superset `6.1.0` (`18088` & Tailscale HTTPS) có **3 dashboard chính trên `cafeflow_unified` (`cafeflow-thi-truong` 8 chart, `cafeflow-chat-luong-du-lieu` 9 chart, `cafeflow-thu-mua-real` 7 chart tái triển khai từ [setup_procurement_real_dashboard.py](src/superset/setup_procurement_real_dashboard.py), `24/24` chart `HTTP 200`)** cùng bản DEMO dự phòng (`cafeflow-thu-mua`); RLS Jinja (`replace("'", "''")`) đã kiểm chứng trên `cafeflow_unified` (`cafeflow_bi_admin` `3/2`, `cafeflow_analyst` `1/1`, `trang_bi`/unmapped/SQLi/disabled `0/0`).
- **Assistant (`CF-012`) & Analytics Lab (`CF-013`):** Assistant (`/assistant/`) trả lời giá ICO thật theo RBAC, mục `market_news` giữ nhãn fixture có chủ đích; Analytics Lab (`src/analytics/run_from_postgres.py`) đạt **9/9 PASS** trên `380` ICO thật. [Báo cáo Assistant](docs/cf-012-implementation-report.md) · [Analytics Lab](docs/kiem-chung-analytics-lab.md)
- **n8n `1.123.110` (`15680`):** Đủ 5 workflow; `ICO Daily Collection` **Active** (lịch `14:30 ICT`), đã ghi nhận execution tự động `#4` (`mode=trigger`) lúc `14:30:24 ICT` ngày `17/12/2026` → Collector run `#21` (`HTTP 200`, `55` quan sát không đổi, không lỗi); 4 workflow VCB/Giacaphe giữ **Inactive** (chưa đủ 7 ngày log `mode=trigger`). [Nâng cấp n8n](docs/n8n-nang-cap-1-123-110.md)
- **Nghiệm thu:** **17 ĐL, 0 ĐNT**. [Tiến độ và thống kê](docs/tien-do-trien-khai.md) · [Bảng R01–R17](docs/theo-doi-nghiem-thu.md) · [Demo](docs/kich-ban-demo.md)

### Cập nhật bàn giao F8.14–F8.16 (17/12/2026)

- **Báo cáo & Slide cuối kỳ:** Đã hoàn thiện và nộp [Bao_cao_BTL_CafeFlow_Market_BI_Nhom8.docx](docs/Bao_cao_BTL_CafeFlow_Market_BI_Nhom8.docx) và [Slide_Bao_ve_CafeFlow_Market_BI_Nhom8.pptx](docs/Slide_Bao_ve_CafeFlow_Market_BI_Nhom8.pptx) trong `docs/` (R16 do Huy chủ trì, các thành viên phối hợp).
- **Kiểm thử & Cảnh báo vượt ngân sách:** Kế thừa **582/582 PASS** (F8.11) và **50/50 PASS** kiểm thử tập trung tại F8.14 (`cafeflow.test_procurement_saved_plans`, `alerts.test_procurement_workflow`, `cafeflow.test_procurement_page`, `alerts.test_api`). Cảnh báo vượt ngân sách tự động sinh khi lưu kịch bản từ giao diện `/procurement/` và có `AlertRule` tương ứng đang bật (`enabled=True`).
- **n8n & Phân biệt số liệu:** n8n hiện chỉ bật lịch `ICO Daily Collection` (`active=1`); các workflow VCB và Giacaphe đã kiểm chứng chạy `manual` nhưng đã tắt lịch tự động (`active=0`) do chưa đủ quyền tái phân phối dài hạn. Phân biệt rõ **717 quan sát** trên máy nhóm trưởng (`380` ICO + `166` WB Pink Sheet + `108` Frankfurter + `52` VCB manual + `11` Giacaphe manual) với **654 quan sát** (`546` giá + `108` FX) trong gói dữ liệu demo chia sẻ cho thành viên.
- **Dữ liệu demo thành viên (F8.15):** Đã cung cấp [import_demo_nhom8.py](scripts/import_demo_nhom8.py) và [HUONG_DAN_IMPORT_DEMO_NHOM8.md](docs/HUONG_DAN_IMPORT_DEMO_NHOM8.md), kiểm chứng import **hai lần liên tiếp** trên database PostgreSQL cô lập (`cafeflow_f815_verify`) thành công (không đưa file JSON dữ liệu, ZIP, dump DB hay thông tin nhạy cảm lên GitHub).
- **CiviCRM:** Có minh chứng giao diện chạy độc lập trên máy thành viên (Hiệp); chưa khẳng định tích hợp API live trên môi trường bảo vệ khi `CAFEFLOW_CIVICRM_ENABLED=0` và chưa có container CiviCRM chạy kèm.

### Kiểm chứng phát hành F8.8

- ICO Robustas REAL là **131,4100 US cents/lb ngày 15/12/2026**, tăng **0,0304%** so với **131,3700 ngày 14/12**. Mức **+0,5117%** thuộc cặp **145,35 ngày 30/11** và **144,61 ngày 27/11** trong lần kiểm chứng tháng 11.
- MarketBrief **#11** còn trong PostgreSQL. Bản backend theo kỳ **01/02/2015** có **0 evidence**, vì bài 31 được nhập và phân tích vào tháng 12/2026. Bản **#9** và **#10** cũng có 0 mục tin AI. Trình bày NewsAnalysis và các bản tin backend thành hai phần.
- Ba dashboard chính **8/9/7 chart** trả payload thành công trong phiên kiểm thử Superset nội bộ. Scope Thu mua mô phỏng vẫn là **3/2** cho Admin, **1/1** cho Analyst và **0/0** cho Builder chưa có mapping. CSV của Analyst bị từ chối, CSV của Builder chỉ có tiêu đề. Script tái triển khai kiểm Base RLS trước khi cấp quyền dataset.
- CF-012 giữ Market News ở chế độ fixture theo hợp đồng hiện tại. Chưa xác nhận vận hành CiviCRM thật. FX và Giacaphe còn thiếu căn cứ quyền nguồn phù hợp. Không suy ra chi phí thực chi Gemini từ số liệu đánh giá đã lưu.

Ngày 29/11, CSDL Compose cục bộ được bổ sung ICO tháng 9–11/2026: 63 ngày có giá, 315 quan sát qua 5 chuỗi, không có dòng bị loại. Lệnh `collect_ico --months 3` lấy hai PDF lưu trữ và PDF hiện hành, đồng thời báo số ngày hợp lệ từng tháng. Chi tiết nằm trong [biên bản kiểm chứng ICO](docs/kiem-chung-ico.md).

## Chuẩn bị và chạy Compose trên Windows

### Static cho preview Django ngoài Compose

Với preview chạy `DJANGO_DEBUG=0`, cài dependencies từ `src/backend/requirements.txt` vào đúng Python của launcher. Từ `src/backend`, dùng cấu hình môi trường preview hiện có và chạy `python manage.py collectstatic --noinput` trước khi khởi động Django. WhiteNoise phục vụ CSS, JS và font đã gom tại `src/backend/staticfiles/`. Chạy lại `collectstatic` và khởi động lại tiến trình Django khi thay đổi asset. Thư mục kết quả được loại khỏi Git và Docker build context.

### Cấu hình Compose

Mở Docker Desktop ở chế độ Linux containers nếu dựng Compose. Từ thư mục gốc repository, dùng PowerShell để chuẩn bị `.env` cục bộ. Giữ thông tin đăng nhập đã dùng khi tiếp tục với volume hiện có.

```powershell
Set-Location .\nhom08-65httt\src
if (-not (Test-Path -LiteralPath .env)) {
    $cafeSecret = [Guid]::NewGuid().ToString('N') + [Guid]::NewGuid().ToString('N')
    $cafeDbPassword = [Guid]::NewGuid().ToString('N')
    $cafeN8nToken = [Guid]::NewGuid().ToString('N') + [Guid]::NewGuid().ToString('N')
    $supersetSecret = [Guid]::NewGuid().ToString('N') + [Guid]::NewGuid().ToString('N')
    $supersetMetaPass = [Guid]::NewGuid().ToString('N')
    $supersetBiPass = [Guid]::NewGuid().ToString('N')
    $civicrmDbRootPass = [Guid]::NewGuid().ToString('N')
    $civicrmDbPass = [Guid]::NewGuid().ToString('N')
    (Get-Content -LiteralPath .env.example) |
        ForEach-Object {
            $_ -replace '^DJANGO_SECRET_KEY=$', "DJANGO_SECRET_KEY=$cafeSecret" `
               -replace '^POSTGRES_PASSWORD=$', "POSTGRES_PASSWORD=$cafeDbPassword" `
               -replace '^N8N_INTERNAL_TOKEN=$', "N8N_INTERNAL_TOKEN=$cafeN8nToken" `
               -replace '^SUPERSET_SECRET_KEY=$', "SUPERSET_SECRET_KEY=$supersetSecret" `
               -replace '^SUPERSET_META_PASSWORD=$', "SUPERSET_META_PASSWORD=$supersetMetaPass" `
               -replace '^SUPERSET_BI_DB_PASSWORD=$', "SUPERSET_BI_DB_PASSWORD=$supersetBiPass" `
               -replace '^CIVICRM_DB_ROOT_PASSWORD=$', "CIVICRM_DB_ROOT_PASSWORD=$civicrmDbRootPass" `
               -replace '^CIVICRM_DB_PASSWORD=$', "CIVICRM_DB_PASSWORD=$civicrmDbPass"
        } |
        Set-Content -LiteralPath .env -Encoding Ascii
}
```

*(Nếu đã có `.env` từ các mốc trước, giữ nguyên các mật khẩu hiện có. Khi chỉ khởi động Django/PostgreSQL, bạn không cần mật khẩu CiviCRM hay Superset. Bổ sung `CIVICRM_DB_ROOT_PASSWORD` và `CIVICRM_DB_PASSWORD` trước khi bật profile CiviCRM; Superset tự kiểm tra `SUPERSET_SECRET_KEY` và `SUPERSET_META_PASSWORD` khi dịch vụ Superset được khởi động.)*

### Dựng máy chủ và bật liên kết CiviCRM (giai đoạn 1)

Trong `nhom08-65httt/src`, điền hai mật khẩu riêng `CIVICRM_DB_ROOT_PASSWORD` và `CIVICRM_DB_PASSWORD` vào `.env`, rồi làm theo [hướng dẫn dựng CiviCRM và cấp khóa API](docs/tich-hop-civicrm.md#7-dựng-và-cấu-hình-máy-chủ-cục-bộ). Các lệnh Compose dưới đây giả sử project tên `cafeflow-demo`; nếu stack của bạn dùng tên khác, giữ nguyên tên đó. Không commit `.env` hoặc gửi API key vào chat.

Mặc định CafeFlow gọi CiviCRM bằng `http://civicrm` trên mạng riêng Docker; trang đăng nhập CiviCRM Standalone ở `http://localhost:8760/civicrm/login`. Sau lần cài đầu, bật `authx` và `standaloneusers` theo tài liệu tích hợp. Sau khi cấu hình API key, đặt `CAFEFLOW_CIVICRM_ENABLED=1` trong `.env`, rồi chạy lại web:

```powershell
docker compose -p cafeflow-demo up -d --build web
```

Khi đăng nhập Admin/Analyst, form tạo/sửa kế hoạch có ô tìm tổ chức. API là `GET /api/v1/crm/organizations/?q=<ten-to-chuc>` và `GET/POST /api/v1/plans/{id}/organization/`. Tắt liên kết bằng `CAFEFLOW_CIVICRM_ENABLED=0`. Giai đoạn này chỉ đọc tổ chức và lưu ID/tên đã chọn; không ghi hoạt động vào CiviCRM.

Quay lại thư mục gốc repository và làm theo [kịch bản dựng web/db](docs/kich-ban-demo.md#1-chuẩn-bị-webdb-bằng-compose-nếu-cần). Quy trình dùng Git snapshot sạch và truyền `.env` ngoài build context; tệp `src/.dockerignore` đã được đặt ở build context `src/`.

Nếu đã dựng web/db theo kịch bản với project `cafeflow-demo`, chạy các lệnh quyền từ thư mục `nhom08-65httt/src`.

```powershell
docker compose -p cafeflow-demo exec -T web python manage.py init_groups
docker compose -p cafeflow-demo exec -T web python manage.py test accounts --noinput
```

- Mở Tổng quan tại `/`, bảng giá tại `/market/`, tỷ giá tại `/market/exchange-rates/`, tính nhanh tại `/procurement/`, kế hoạch đã lưu tại `/procurement/plans/` và quản trị tại `/cms/`. API đọc dữ liệu là `GET /api/v1/prices/` và `GET /api/v1/exchange-rates/`.
- Thu thập một tháng bằng `collect_ico --month YYYY-MM`; nạp ba tháng liền kề bằng `collect_ico --months 3`. Tháng hiện tại dùng PDF `I-CIP.pdf`, tháng trước dùng URL archive; tháng tương lai bị từ chối. URL archive tháng 11/2026 trả HTTP 404, trong khi PDF hiện hành trả 200. Dùng thêm `collect_vcb` để nạp tỷ giá.
- VCB XML lưu bản gốc và từng loại tỷ giá trong `dw_fx_observation`. API hỗ trợ lọc `currency`, `rate_type`. Kiểm tra `unchanged_rates` khi nạp lặp cùng mẫu. Tệp SQL chống trùng nằm trong [kiem-tra-vcb.sql](src/database/kiem-tra-vcb.sql).
- Compose mặc định chạy `db`, `web`, `n8n` và Superset. CiviCRM và MariaDB của nó ở profile riêng, chỉ khởi động bằng `--profile civicrm`; các dịch vụ CiviCRM và Superset không phải dependency của Django.

### Cập nhật backend thu mua sau khi lấy code mới (CF-003E–F)

Sau khi chuẩn bị `.env` như trên, chạy trong `nhom08-65httt/src`. Nếu trước đây bạn dùng `-p <tên-project>`, giữ đúng tên project đó trong mọi lệnh để Compose dùng lại volume hiện có. Giữ thông tin đăng nhập PostgreSQL đã dùng với volume.

```powershell
docker compose config --quiet
docker compose up -d --build db web
docker compose ps
docker compose logs --tail 80 web
```

`--build` cập nhật image web theo mã mới. Khi log báo Django đã khởi động, kiểm tra migration và chạy test. Nếu web thoát khi startup, xem lỗi trong log trước khi tiếp tục.

```powershell
docker compose exec -T web python manage.py check
docker compose exec -T web python manage.py migrate --check
docker compose exec -T web python manage.py showmigrations procurement
docker compose exec -T web python manage.py init_groups
docker compose exec -T web python manage.py test accounts procurement cafeflow.test_procurement_saved_plans --noinput
```

Cả `0001_initial` và `0002_snapshot_immutable` cần hiện `[X]`. Django chạy test trên cơ sở dữ liệu kiểm thử riêng. Nếu máy mới chưa có tài khoản, tạo một tài khoản thử bằng `docker compose exec web python manage.py createsuperuser`. Đăng nhập tại `/procurement/login/` rồi mở `/procurement/plans/` hoặc gọi `/api/v1/plans/` trên cổng `DJANGO_PORT` (mặc định `8000`). API trả HTTP 200, với danh sách rỗng khi tài khoản chưa có kế hoạch. Nếu cần thử lưu snapshot với dữ liệu thật, nạp ICO/VCB như hướng dẫn trên và dùng ID quan sát trong chính môi trường đó theo [mẫu request thu mua](docs/hop-dong-api-thu-mua.md#lưu-kịch-bản).

Sau khi cập nhật backend, xem [bàn giao reporting view Thu mua KH01–KH03](docs/ban-giao-reporting-thu-mua.md) để áp dụng migration và cấu hình dataset Superset với quyền đọc riêng. Trên môi trường mới/preview, cần chạy `python manage.py init_groups` sau `migrate` để nhóm `Admin`/`Analyst` có đủ quyền `market.view_*` cho Assistant CF-012. Trạng thái bàn giao 3 dashboard Superset (`63cd621`) xem tại [bàn giao Superset](docs/ban-giao-superset.md).

### Cập nhật API tin thị trường (CF-003G)

Từ `nhom08-65httt/src`, dùng cùng Compose project và `.env` đang chạy trên máy. Nếu vừa build lại web ở bước trên với cùng mã nguồn, có thể chạy thẳng các lệnh kiểm tra.

```powershell
docker compose up -d --build db web
# Chạy các lệnh sau khi web khởi động xong.
docker compose exec -T web python manage.py migrate --check
docker compose exec -T web python manage.py test cafeflow.test_news_api cafeflow.test_news_pages --noinput
```

Đăng nhập bằng Admin/Analyst hoặc superuser rồi mở `/api/v1/news/` trên cổng web. DB chưa có tin trả danh sách rỗng. Nếu đã có tin, dùng ID trả về để thử `/api/v1/news/{id}/`. CF-003G dùng migration tin hiện có và không tạo migration mới. Xem [quyền, bộ lọc và JSON mẫu](docs/hop-dong-api-tin-thi-truong.md).

### Cập nhật API cảnh báo (CF-003H–I)

Chạy trong `nhom08-65httt/src`, giữ nguyên Compose project và `.env` đang dùng để nối đúng volume PostgreSQL.

```powershell
docker compose up -d --build db web
# Chạy các lệnh sau khi web khởi động xong.
docker compose exec -T web python manage.py migrate --check
docker compose exec -T web python manage.py showmigrations alerts
docker compose exec -T web python manage.py test alerts --noinput
```

Cả `0001_initial` và `0002_preserve_alert_audit` cần hiện `[X]`. Đăng nhập bằng Admin/Analyst hoặc superuser rồi mở `/api/v1/alerts/`. Admin/superuser có thể kiểm tra danh sách người nhận việc tại `/api/v1/alerts/assignees/`. Danh sách rỗng là hợp lệ khi chưa có sự kiện từ CF-008E. Xem [hợp đồng lưu sự kiện cho Huy](docs/tich-hop-luu-canh-bao.md) và [hợp đồng API cho Minh](docs/hop-dong-api-canh-bao.md).

### Cập nhật API lịch sử thu thập (CF-003J)

Từ `nhom08-65httt/src`, build lại web với cùng Compose project và `.env` đang dùng. CF-003J dùng model hiện có và không tạo migration mới.

```powershell
docker compose up -d --build db web
docker compose exec -T web python manage.py test market.tests.test_collection_run_api --noinput
```

Sau khi web khởi động, đăng nhập bằng Admin/Analyst hoặc superuser rồi mở `/api/v1/collection-runs/`. Lấy một ID từ danh sách để thử `/api/v1/collection-runs/{id}/`. Chỉ phần chi tiết dành cho Admin/superuser có dữ liệu chẩn đoán. Xem [hợp đồng API và bộ lọc](docs/hop-dong-api-lich-su-thu-thap.md).

### Điều phối thu thập ICO bằng n8n

Workflow ICO, endpoint nội bộ và retry đã vào nhánh nhóm. Hồ sơ TH5 có hai execution CLI đã kiểm tra, một thành công và một lỗi khóa. Chưa bật n8n gọi pipeline cảnh báo, chưa có minh chứng đa nguồn hoặc đủ bảy ngày chạy theo lịch.

1. Mở [n8n](http://localhost:5678/) và hoàn tất tạo tài khoản quản trị cục bộ ở lần chạy đầu tiên.
2. Vào **Credentials → Add Credential → Header Auth**, đặt tên `CafeFlow Internal Token` với `Name` là `X-Internal-Token` và `Value` là giá trị `N8N_INTERNAL_TOKEN` trong tệp `.env` cục bộ.
3. Mở **Workflows → Import from File**, chọn [ico-daily-collection.json](src/n8n/workflows/ico-daily-collection.json), kiểm tra node `Trigger ICO Collector` đã chọn đúng credential `CafeFlow Internal Token`.
4. Bấm **Test workflow** để kiểm thử chạy thủ công (gọi `POST http://web:8000/api/v1/internal/collectors/ico/`), sau khi nguồn đủ điều kiện vận hành, bật **Active** theo lịch chính thức **`14:30` (`Asia/Ho_Chi_Minh`)** theo PR #42 (phương án `18:30` ICT sau cửa sổ công bố ICO trước 10:00 GMT trong [policy-lich-cong-bo-va-no-data.md](docs/policy-lich-cong-bo-va-no-data.md) được ghi nhận là đề xuất tối ưu tương lai, chưa áp dụng). Nếu tại `14:30` dữ liệu ICO trong ngày chưa công bố, phải phân loại theo policy và không coi dữ liệu cũ là dữ liệu mới.
5. Theo dõi nhật ký thành công/lỗi tại mục **Executions** của n8n và đối chiếu lại trong PostgreSQL bằng `src/database/kiem-tra-ico.sql`. Nếu có phiên collector khác đang giữ khóa advisory lock `813001`, backend trả `409` (`collection_locked`) và n8n dừng với trạng thái lỗi rõ ràng mà không chạy chồng.

### n8n đa nguồn và cảnh báo sau thu thập (CF-003K)

Sau khi lấy code mới, chạy từ `nhom08-65httt/src` với `.env` đã chuẩn bị ở trên. Nếu đang dùng project Compose riêng, giữ tên đó trong lệnh.

```sh
docker compose up -d --build db web n8n
```

Nếu máy đã có `.env`, dùng lại `N8N_INTERNAL_TOKEN` hiện tại. Có thể để `N8N_ALERT_CONFIG` trống khi thử kết nối và thu thập, bước cảnh báo sẽ trả `skipped`.

1. Mở [n8n](http://localhost:5678/). Vào **Credentials → Add Credential → Header Auth**. Đặt tên credential `CafeFlow Internal Token`, tên header `X-Internal-Token` và giá trị từ `N8N_INTERNAL_TOKEN` trên máy bạn. Nếu vừa bổ sung token vào `.env`, chạy lại `docker compose up -d web` để Django nhận cấu hình.
2. Từ [thư mục workflow](src/n8n/workflows), nhập các file JSON cần dùng hoặc [cập nhật workflow tương ứng đã có](docs/van-hanh-n8n-da-nguon.md#ap-dung-lich-1430-sau-khi-lay-code-moi). Gắn credential cho tất cả node HTTP, gồm collector, `Build Article Highlights`, `Evaluate Collection Alerts` và `Check Collector Freshness`. Giữ URL `http://web:8000` trong node. Đây là địa chỉ của Django trong mạng Compose và dùng được khi bạn đổi cổng web trên máy.

   Để bật trích ý chính ở chi tiết tin Giacaphe, xem [cách bật cấu hình và cập nhật workflow](docs/van-hanh-n8n-da-nguon.md#ý-chính-từ-bài-gốc).
3. Với bản CF-003K, giữ workflow **inactive** trong lúc kiểm thử cục bộ. Để kiểm tra kết nối và credential mà không gọi nguồn bên ngoài, chạy thủ công **Giacaphe Freshness Monitor**, rồi xem HTTP response của node `Check Collector Freshness` trong **Executions**. HTTP 200 xác nhận API nhận token. Trên máy mới, workflow có thể báo stale vì chưa có lượt lưu RSS thành công.
4. Chạy các test CF-003K trong container web bằng `docker compose exec -T web python manage.py test market.tests.test_collection_workflow --noinput`. Lịch 14:30 ICT mỗi ngày đã có cho ICO, Vietcombank FX, giá Giacaphe, RSS Giacaphe và monitor RSS. Bản export để inactive. Bật workflow trong n8n sau khi nhập hoặc cập nhật đúng bản. Chỉ bật nguồn đã xác nhận quyền, lịch công bố và policy. [Hướng dẫn staging, cấu hình rule và nghiệm thu R14](docs/van-hanh-n8n-da-nguon.md).

Để tự động cập nhật tỷ giá tham chiếu USD/VND, nhập riêng workflow Frankfurter và chạy thử theo [hướng dẫn vận hành](docs/van-hanh-n8n-da-nguon.md#tự-động-thu-tỷ-giá-tham-chiếu-frankfurter).

### Khởi tạo và bàn giao Apache Superset (BI)

Xem [quy trình bàn giao Superset cho Trang](docs/ban-giao-superset.md) để chuẩn bị môi trường BI cô lập, kiểm tra quyền, cấu hình truy cập riêng sau khi được duyệt và thu minh chứng dashboard.

Môi trường BI cô lập đã kiểm chứng độc lập Superset 4.1.2, tám view và hai tài khoản. Khi tạo môi trường BI khác, chạy `reporting-views-bi.sql` và `setup-bi-readonly.sql` trên DB được phép để áp dụng đủ tám view và quyền. Khi chỉ chọn `db web`, không cần cấu hình biến Superset; bước khởi tạo Superset yêu cầu `SUPERSET_SECRET_KEY` và `SUPERSET_META_PASSWORD`.

- **Yêu cầu môi trường:** Docker Desktop (Linux containers), cổng `8088` còn trống (hoặc đổi `SUPERSET_PORT` trong `.env`), đã khai báo đủ `SUPERSET_SECRET_KEY`, `SUPERSET_META_PASSWORD`, `SUPERSET_ADMIN_USERNAME`, `SUPERSET_ADMIN_PASSWORD`, `SUPERSET_BI_DB_PASSWORD` và tài khoản dựng dashboard `SUPERSET_ANALYST_*` trong `.env` cục bộ (không commit `.env`).
- **Khởi động & khởi tạo metadata/tài khoản:**
  ```powershell
  Set-Location .\nhom08-65httt\src
  docker compose up -d --build
  docker compose ps
  ```
  `superset-db-init` tạo role/DB metadata riêng `superset_meta` (không có quyền `CONNECT` vào DB nghiệp vụ `cafeflow`). Container `superset` (`apache/superset:4.1.2` + `psycopg2-binary`) tự chạy `superset db upgrade`, `superset init`, tạo admin nếu chưa có và đăng ký kết nối + tài khoản BI qua `bootstrap_bi.py`. Chờ cột `STATUS` của `superset` báo `(healthy)`.
- **Áp dụng reporting views & tạo tài khoản PostgreSQL chỉ đọc (trên DB kiểm thử/đã sao lưu):**
  ```powershell
  docker compose exec -T web python manage.py migrate --noinput
  Get-Content -LiteralPath .\database\reporting-views-bi.sql |
      docker compose exec -T db sh -c 'psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
  Get-Content -LiteralPath .\database\kiem-tra-reporting-views.sql |
      docker compose exec -T db sh -c 'psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
  $biUser = ((Get-Content -LiteralPath .env | Where-Object { $_ -match '^SUPERSET_BI_DB_USER=' }) | Select-Object -First 1).Substring('SUPERSET_BI_DB_USER='.Length)
  $biPass = ((Get-Content -LiteralPath .env | Where-Object { $_ -match '^SUPERSET_BI_DB_PASSWORD=' }) | Select-Object -First 1).Substring('SUPERSET_BI_DB_PASSWORD='.Length)
  $pgDb = ((Get-Content -LiteralPath .env | Where-Object { $_ -match '^POSTGRES_DB=' }) | Select-Object -First 1).Substring('POSTGRES_DB='.Length)
  Get-Content -LiteralPath .\database\setup-bi-readonly.sql |
      docker compose exec -T -e BI_USER="$biUser" -e BI_PASS="$biPass" -e APP_DB="$pgDb" db sh -c 'psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" -v bi_user="$BI_USER" -v bi_pass="$BI_PASS" -v app_db="$APP_DB"'
  ```
  Role `cafeflow_bi_ro` không phải superuser; chỉ có `CONNECT` trên `cafeflow`, `USAGE` trên `reporting` và `SELECT` trên 8 reporting views, không có quyền ghi/DDL hay đọc `auth_user`. Nếu trước đó `superset` khởi động trước khi chạy script, chỉ cần chạy lại `docker compose restart superset` (hoặc giữ nguyên vì `bootstrap_bi.py` đã cấu hình sẵn `CafeFlow PostgreSQL (BI Read-Only)` với `allow_dml=False`).
- **Tài khoản người dựng dashboard (Trang) & URL truy cập nội bộ:**
  - Tài khoản tạo qua `SUPERSET_ANALYST_USERNAME` / `SUPERSET_ANALYST_PASSWORD` được gán role `Alpha` + `sql_lab` (tạo dataset, chart, dashboard và truy vấn `SELECT`, không giữ quyền `Admin` hệ thống). Mật khẩu gửi qua kênh riêng, tuyệt đối không đưa lên GitHub.
  - Trên máy chạy Compose: mở `http://127.0.0.1:8088/` (`SUPERSET_BIND_HOST=127.0.0.1`).
  - Cho Trang truy cập từ máy khác (chưa có Docker): ưu tiên kết nối qua mạng riêng/tunnel an toàn (SSH port-forward `8088` hoặc Tailscale/ZeroTier tới cổng `8088`), hoặc trong mạng LAN tin cậy đặt tạm `SUPERSET_BIND_HOST=<IP-LAN>` trong `.env` cục bộ và mở cổng `8088` nội bộ; **không mở cổng PostgreSQL `5432` ra ngoài**.
- **Export/Import & khởi động lại không mất metadata:**
  - Xuất/nhập cấu hình dashboard trên giao diện Superset (**Dashboards → Export / Settings → Import Dashboards**), kiểm tra không kèm thông tin đăng nhập DB trước khi lưu vào repo.
  - Dừng/chạy lại bằng `docker compose stop` / `docker compose start` hoặc `docker compose restart superset` (metadata nằm trong volume `postgres-data` và `superset-home`; **không** chạy `docker compose down -v`).
- **Lỗi thường gặp & giới hạn hiện tại:**
  - Cổng `8088` bị chiếm → dừng dịch vụ cũ hoặc đổi `SUPERSET_PORT` trong `.env`.
  - Lỗi thiếu bảng `news_article` khi chạy `reporting-views-bi.sql` → chạy `manage.py migrate` trước.
  - Các view `v_latest_exchange_rates`, `v_news_quality_by_source` có `0` dòng nếu chưa chạy `collect_vcb` / `collect_giacaphe_news` (chỉ dùng dữ liệu thật). Các dashboard chính thức (`R11`) vẫn do Trang phụ trách dựng trên môi trường này.

## 2. Giới thiệu

CafeFlow Market BI là hệ thống thu thập và phân tích thị trường cà phê đa nguồn, hỗ trợ người phụ trách thu mua của một cơ sở rang xay theo dõi giá, tỷ giá, tin ngành, lập kịch bản chi phí và xử lý cảnh báo.

Bối cảnh cơ sở rang xay được dùng để thiết kế bài tập; nhóm chưa xác nhận có dữ liệu giao dịch nội bộ hoặc đã khảo sát doanh nghiệp. Hệ thống hỗ trợ người dùng rà soát thông tin, không tự quyết định mua hay đặt lệnh giao dịch.

## 3. Luồng nghiệp vụ dự kiến

1. Thu thập giá, tỷ giá và tin ngành theo nguồn đã xác minh.
2. Lưu dữ liệu gốc, thời điểm hiệu lực, thời điểm thu thập và thông tin nguồn.
3. Chuẩn hóa, chống trùng, kiểm tra chất lượng và cách ly bản ghi nghi lỗi.
4. Nạp dữ liệu hợp lệ vào kho chung và cung cấp view phục vụ BI.
5. Theo dõi thị trường, kế hoạch thu mua và chất lượng dữ liệu trên dashboard.
6. Nhập khối lượng, ngân sách, chọn quan sát giá/tỷ giá để tính chi phí tham chiếu.
7. Tạo cảnh báo theo quy tắc; người dùng xác nhận, cập nhật trạng thái và ghi hành động.
8. AI hỗ trợ phân tích tin và diễn giải bản tin có dẫn nguồn; số liệu và điều kiện cảnh báo do mã xác định tính toán.

## 4. Phạm vi dự kiến

| Hạng mục | Nội dung |
| --- | --- |
| Thu thập và ETL | Collector Python cho nguồn PDF, HTML, XML và RSS/chuyên mục tin; raw, chuẩn hóa, chống trùng, kiểm tra lỗi và truy vết |
| Kho dữ liệu | PostgreSQL, fact/dimension và view KPI thống nhất |
| BI | Ba dashboard: thị trường, kế hoạch thu mua, chất lượng dữ liệu; tối thiểu 10 biểu đồ/bảng tổng cộng theo đề cương |
| Nghiệp vụ | Kế hoạch, kịch bản chi phí, cảnh báo, trạng thái và lịch sử xử lý |
| Giao diện | Trang tin, chi tiết tin, kế hoạch và xử lý cảnh báo bằng Django template |
| AI | Trích sự kiện/chủ đề và tạo bản tin có bằng chứng, có kiểm tra đầu ra |
| Môi trường | Django/Wagtail, Superset, n8n, PostgreSQL và Docker Compose |

Không thuộc MVP: POS, giỏ hàng, luật gợi ý combo, tự động đặt lệnh mua hoặc hệ thống ERP/CRM đầy đủ. CiviCRM có dịch vụ thử nghiệm và giai đoạn 1 để liên kết hồ sơ nhà cung cấp; kết nối đầu cuối và giai đoạn 2 vẫn chờ triển khai theo [đặc tả tích hợp](docs/tich-hop-civicrm.md). Dự báo, chatbot và MCP là mở rộng có điều kiện.

## 5. Nguồn dữ liệu dự kiến và giới hạn

| Nguồn | Dữ liệu dự kiến | Điểm cần xác minh |
| --- | --- | --- |
| ICO | Báo cáo PDF giá chỉ báo cà phê | Quyền sử dụng, parser nhiều tháng; giá chỉ báo không phải giá kỳ hạn |
| Giacaphe | Bảng giá và giá kỳ hạn theo từng hợp đồng | Đơn vị, thời điểm, tính đầy đủ; ghi rõ nguồn công bố lại |
| Vietcombank | XML tỷ giá USD/VND | Tách loại mua/bán và thời điểm hiệu lực; lịch sử có thể chưa đủ |
| Nguồn tin ngành | Giacaphe, VietnamBiz và nguồn bổ sung phù hợp | Điều khoản, quyền lưu nội dung, độ liên quan, trùng tin và tần suất |

Khảo sát tải mẫu trong đề cương không đồng nghĩa collector đã vận hành ổn định. Nguồn, quyền và khả năng truy cập phải được xác minh khi triển khai. Nếu nguồn lỗi, chỉ dùng dữ liệu gần nhất với nhãn thời điểm rõ ràng, không giả dữ liệu mới.

## 6. Công nghệ dự kiến

| Thành phần | Công nghệ | Vai trò |
| --- | --- | --- |
| Backend và quản trị | Python, Django, Wagtail | API, nghiệp vụ, tài khoản/quyền và quản trị |
| Giao diện ứng dụng | Django template, HTML/CSS/JavaScript khi cần | Trang tin, kế hoạch và xử lý cảnh báo |
| Dữ liệu | PostgreSQL, SQL | Raw, kho dữ liệu, bảng nghiệp vụ và view BI |
| Dashboard | Apache Superset | Phân tích, bộ lọc và trực quan hóa |
| Điều phối | n8n | Gọi collector, ETL và tác vụ theo lịch |
| AI | LLM qua API, nhà cung cấp/model chờ chốt | Trích sự kiện và bản tin có căn cứ |
| Đóng gói | Docker Compose | Môi trường các dịch vụ |
| Cộng tác | Git/GitHub | Phiên bản, phân công và kiểm tra thay đổi |

## 7. Tổ chức thư mục

Các đường dẫn dưới đây đều tính từ thư mục nhóm `nhom08-65httt/`.

| Đường dẫn | Mục đích |
| --- | --- |
| `danhsachnhom.md` | Thông tin thành viên, nhiệm vụ và đóng góp |
| `README.md` | Giới thiệu, trạng thái và hướng dẫn chạy |
| `docs/` | Đề cương, đặc tả, tài liệu kiểm thử và báo cáo |
| `src/backend/` | Django/Wagtail, API, migration, collector và template trong từng app |
| `src/frontend/` | Thư mục giữ cấu trúc học phần |
| `src/database/` | SQL đối chiếu, tạo reporting views và phân quyền chỉ đọc BI |
| `src/n8n/` | Workflow xuất của n8n (`ico-daily-collection.json`) |
| `src/superset/` | Dockerfile, cấu hình và script khởi tạo kết nối Superset |

## 8. Tài liệu liên quan

- [Danh sách và phân công nhóm](danhsachnhom.md)
- [Đề cương CafeFlow Market BI](docs/De_cuong_CafeFlow_Market_BI_Nhom8.docx)
- [Kế hoạch triển khai, schema và hợp đồng API](docs/ke-hoach-trien-khai.md)
- [Tích hợp CiviCRM](docs/tich-hop-civicrm.md)
- [Hợp đồng API kế hoạch thu mua và snapshot](docs/hop-dong-api-thu-mua.md)
- [Hợp đồng API đọc tin thị trường](docs/hop-dong-api-tin-thi-truong.md)
- [Tích hợp lưu sự kiện cảnh báo](docs/tich-hop-luu-canh-bao.md)
- [Hợp đồng API xử lý cảnh báo](docs/hop-dong-api-canh-bao.md)
- [Hợp đồng API nguồn và lịch sử thu thập](docs/hop-dong-api-lich-su-thu-thap.md)
- [Đặc tả bản tin ngày/tuần](docs/dac-ta-ban-tin-thi-truong.md)
- [Điều hướng BI và nguồn dữ liệu](docs/dieu-huong-bi.md)
- [Quy trình đánh giá AI và bản tin](docs/quy-trinh-danh-gia-ai.md)
- [Nhật ký tiến độ triển khai](docs/tien-do-trien-khai.md)
- [Theo dõi nghiệm thu R01–R17](docs/theo-doi-nghiem-thu.md)
- [Kịch bản demo CafeFlow](docs/kich-ban-demo.md)
- [Kết quả kiểm tra luồng ICO](docs/kiem-chung-ico.md)
- [Đặc tả dashboard dự kiến](docs/dac-ta-dashboard.md)
- [Đặc tả giao diện tin và cảnh báo dự kiến](docs/dac-ta-tin-va-canh-bao.md)
- [Đặc tả tích hợp n8n cho collector ICO](docs/dac-ta-tich-hop-n8n.md)

## 9. Quy tắc làm việc

- Làm việc trên nhánh `nhom08-65httt` và chỉ thêm/sửa tệp bên trong thư mục `nhom08-65httt/`.
- Giữ nguyên `README.md`, `.gitignore` và `_template_nhom/` ở gốc kho theo hướng dẫn học phần.
- Pull bản mới trước khi sửa; chỉ stage đúng tệp phụ trách và kiểm tra trước khi commit.
- Mỗi thành viên tự kiểm tra nội dung và commit bằng danh tính của mình. Không dùng số commit thay cho đánh giá chất lượng công việc.
- Không đưa `.env`, mật khẩu, API key, thư viện cài sẵn hoặc tệp nén lớn vào kho.
- Khi bàn giao, ghi rõ phần đã làm, chưa làm, phụ thuộc và đường dẫn minh chứng.

## 10. Công việc tiếp theo

1. Chốt quyền trích đoạn và môi trường tin thật. Xác minh điều hướng Tin và tích hợp giao diện xử lý cảnh báo với API đã bàn giao.
2. Chốt quyền dữ liệu, transport, model vận hành và rubric trước khi chấm 40 tin holdout và ít nhất 20 ca bản tin độc lập.
3. Hoàn thiện bằng chứng Superset, nguồn, n8n và ba luồng R17 theo [các phụ thuộc còn mở](docs/tien-do-trien-khai.md#phụ-thuộc-còn-mở).
