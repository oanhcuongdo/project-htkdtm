# CafeFlow Market BI — Nhóm 8

Học phần: Hệ thống Kinh doanh thông minh  
Giảng viên hướng dẫn: TS. Đỗ Oanh Cường  
Nhóm: `nhom08-65httt`

## 1. Trạng thái dự án

Mốc chốt ngày 04/12/2026 là `620fefc`, **319/319 test backend** trên PostgreSQL test riêng. Roadmap cá nhân Huy có **32/42 mốc hoàn thành, 4 triển khai một phần và 6 chưa triển khai**.

- **Thu mua** — `/procurement/plans/` có danh sách, tạo/sửa kế hoạch và lịch sử snapshot bất biến theo quyền. `/procurement/` giữ phép tính nhanh. [Hợp đồng API](docs/hop-dong-api-thu-mua.md)
- **CiviCRM (giai đoạn 1)** — Compose có máy chủ CiviCRM Standalone và MariaDB riêng, giao diện chỉ mở ở `127.0.0.1:8760`. Tích hợp CafeFlow đọc APIv4 để tìm/gắn tổ chức; cần cài lần đầu và cấu hình AuthX/API key theo [hướng dẫn](docs/tich-hop-civicrm.md). Chưa xác nhận kết nối end-to-end.
- **Cảnh báo** — CF-008E–F tích hợp sáu loại, evidence và dedup PostgreSQL. API hỗ trợ giao việc, xử lý và audit. Chưa mở UI xử lý, bật n8n tích hợp hoặc tự tái kích hoạt cùng khóa. [Điểm tích hợp](docs/tich-hop-luu-canh-bao.md)
- **Tin và AI** — `/news/` và API Tin dùng quyền Admin/Analyst/superuser. Web Tin chỉ hiển thị metadata và liên kết nguồn an toàn. Pipeline AI đã lưu kết quả và kiểm tra chống trùng trên PostgreSQL test. Còn quyền nội dung, model vận hành và đánh giá độc lập. [Hợp đồng Tin](docs/hop-dong-api-tin-thi-truong.md) · [Đặc tả AI](docs/dac-ta-ai-phan-tich-tin.md)
- **Bản tin và BI** — `/briefs/` và `/api/v1/briefs/` đọc bản nháp ngày/tuần đã lưu trên môi trường có migration tương ứng. `/bi/` dùng URL dashboard do môi trường cấu hình. Khi chưa bàn giao URL, trang báo chưa có liên kết. [Đặc tả bản tin](docs/dac-ta-ban-tin-thi-truong.md) · [Điều hướng BI](docs/dieu-huong-bi.md)
- **Nghiệm thu** — **17 ĐL, 0 CXN, 0 CKT, 0 ĐNT**. R10 và R12 còn chờ đánh giá thật. R17 còn chờ các luồng đầu cuối có biên bản. [Tiến độ và thống kê](docs/tien-do-trien-khai.md) · [Bảng R01–R17](docs/theo-doi-nghiem-thu.md) · [Demo](docs/kich-ban-demo.md)

Ngày 29/11, CSDL Compose cục bộ được bổ sung ICO tháng 9–11/2026: 63 ngày có giá, 315 quan sát qua 5 chuỗi, không có dòng bị loại. Lệnh `collect_ico --months 3` lấy hai PDF lưu trữ và PDF hiện hành, đồng thời báo số ngày hợp lệ từng tháng. Chi tiết nằm trong [biên bản kiểm chứng ICO](docs/kiem-chung-ico.md).

## Chuẩn bị và chạy Compose trên Windows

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
4. Bấm **Test workflow** để kiểm thử chạy thủ công (gọi `POST http://web:8000/api/v1/internal/collectors/ico/`), sau đó bật **Active** để tự động thu thập hằng ngày lúc `08:30` (`Asia/Ho_Chi_Minh`).
5. Theo dõi nhật ký thành công/lỗi tại mục **Executions** của n8n và đối chiếu lại trong PostgreSQL bằng `src/database/kiem-tra-ico.sql`. Nếu có phiên collector khác đang giữ khóa advisory lock `813001`, backend trả `409` (`collection_locked`) và n8n dừng với trạng thái lỗi rõ ràng mà không chạy chồng.

### n8n đa nguồn và cảnh báo sau thu thập (CF-003K)

Sau khi lấy code mới, chạy từ `nhom08-65httt/src` với `.env` đã chuẩn bị ở trên. Nếu đang dùng project Compose riêng, giữ tên đó trong lệnh.

```sh
docker compose up -d --build db web n8n
```

Nếu máy đã có `.env`, dùng lại `N8N_INTERNAL_TOKEN` hiện tại. Có thể để `N8N_ALERT_CONFIG` trống khi thử kết nối và thu thập, bước cảnh báo sẽ trả `skipped`.

1. Mở [n8n](http://localhost:5678/). Vào **Credentials → Add Credential → Header Auth**. Đặt tên credential `CafeFlow Internal Token`, tên header `X-Internal-Token` và giá trị từ `N8N_INTERNAL_TOKEN` trên máy bạn. Nếu vừa bổ sung token vào `.env`, chạy lại `docker compose up -d web` để Django nhận cấu hình.
2. Từ [thư mục workflow](src/n8n/workflows), nhập năm file JSON hoặc cập nhật workflow tương ứng đã có. Gắn credential cho tất cả node HTTP, gồm collector, `Evaluate Collection Alerts` và `Check Collector Freshness`. Giữ URL `http://web:8000` trong node. Đây là địa chỉ của Django trong mạng Compose và dùng được khi bạn đổi cổng web trên máy.
3. Với bản CF-003K, giữ workflow **inactive** trong lúc kiểm thử cục bộ. Để kiểm tra kết nối và credential mà không gọi nguồn bên ngoài, chạy thủ công **Giacaphe Freshness Monitor**, rồi xem HTTP response của node `Check Collector Freshness` trong **Executions**. HTTP 200 xác nhận API nhận token. Trên máy mới, workflow có thể báo stale vì chưa có lượt lưu RSS thành công.
4. Chạy các test CF-003K trong container web bằng `docker compose exec -T web python manage.py test market.tests.test_collection_workflow --noinput`. Chốt lịch, quyền nguồn và policy trước khi bật lịch thật. [Hướng dẫn staging, cấu hình rule và nghiệm thu R14](docs/van-hanh-n8n-da-nguon.md).

### Khởi tạo và bàn giao Apache Superset (BI)

Xem [quy trình bàn giao Superset cho Trang](docs/ban-giao-superset.md) để chuẩn bị môi trường BI cô lập, kiểm tra quyền, cấu hình truy cập riêng sau khi được duyệt và thu minh chứng dashboard.

CF-SYNC-004 kiểm tra cấu hình Compose và thực thi sáu view cùng quyền BI trên PostgreSQL test riêng. DDL hiện bổ sung thêm hai view cho TT04/CL02/CL03; cần chạy lại `reporting-views-bi.sql` và `setup-bi-readonly.sql` bên dưới để áp dụng chúng trên DB. Superset 4.1.2 hoạt động theo báo cáo của Hiếu. Chưa xác minh độc lập môi trường đó hoặc quyền truy cập của Trang. Khi chỉ chọn `db web`, không cần cấu hình biến Superset; nếu bật Superset mà thiếu `SUPERSET_SECRET_KEY` hoặc `SUPERSET_META_PASSWORD`, bước khởi tạo sẽ báo rõ biến còn thiếu.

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
