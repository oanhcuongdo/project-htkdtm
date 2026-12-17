# Từ điển dữ liệu CafeFlow

Phạm vi là các bảng miền nghiệp vụ do Django app `market` tạo trong schema PostgreSQL mặc định `public`. Bảng xác thực Django/Wagtail và bảng quản trị framework không nằm trong từ điển này. Tên bảng dưới đây lấy từ `db_table` trong model/migration.

## Quy ước chung

- ID và docker compose -p cafeflow-demo up -d --build web
docker compose -p cafeflow-demo exec -T web python manage.py migrate --checkkhóa ngoại dùng `BIGINT`; thời điểm của Django `DateTimeField` dùng `TIMESTAMPTZ`; ngày hiệu lực giá ICO dùng `DATE`.
- Các giá trị tiền/tỷ giá dùng `NUMERIC(14,4)`. Dữ liệu phải dương; không cộng hoặc so trực tiếp giữa các dòng khác đơn vị/loại giá.
- Thời điểm hiển thị nghiệp vụ dùng `Asia/Ho_Chi_Minh`. Trong SQL, `CURRENT_TIMESTAMP` là thời điểm có timezone của PostgreSQL session.
- `effective_date`/`effective_at` là lúc dữ liệu có hiệu lực tại nguồn; `collected_at` là lúc collector nhận dữ liệu. Hai mốc này không thay thế cho nhau.
- `is_current = TRUE` chọn revision hiện hành. Revision cũ vẫn được giữ để truy vết; unique partial index giới hạn một revision hiện hành cho một khóa nghiệp vụ.
- `content_hash` là SHA-256 dạng 64 ký tự hex. Với tin RSS, hash tính từ URL gốc, tiêu đề, ngày đăng, chủ đề và trích đoạn được lưu; payload RSS thô không được lưu.

## Bảng miền nghiệp vụ

### `market_source` — nguồn dữ liệu

| Cột | PostgreSQL | Null | Ý nghĩa |
| --- | --- | --- | --- |
| `id` | `BIGINT` | Không | Khóa chính. |
| `code` | `VARCHAR(50)` | Không | Mã nguồn duy nhất, ví dụ `ico`, `vietcombank`, `giacaphe`. |
| `name` | `VARCHAR(120)` | Không | Tên nguồn hiển thị. |

### `raw_document` — payload gốc được phép giữ

| Cột | PostgreSQL | Null | Ý nghĩa |
| --- | --- | --- | --- |
| `id` | `BIGINT` | Không | Khóa chính. |
| `source_id` | `BIGINT` | Không | FK tới `market_source`. |
| `source_url` | `VARCHAR(500)` | Không | URL đã tải. |
| `content_hash` | `VARCHAR(64)` | Không | SHA-256 của payload. |
| `payload` | `BYTEA` | Không | Nội dung gốc của tài liệu collector được phép lưu, hiện dùng cho PDF ICO/XML tỷ giá. |
| `first_collected_at` | `TIMESTAMPTZ` | Không | Lần đầu payload hash này được lưu. |

Khóa duy nhất: `(source_id, source_url, content_hash)`. Collector tin Giacaphe không ghi RSS vào bảng này; nó chỉ lưu metadata và RSS excerpt ngắn trong `news_article`.

### `raw_collection_run` — lịch sử chạy collector

| Cột | PostgreSQL | Null | Ý nghĩa |
| --- | --- | --- | --- |
| `id` | `BIGINT` | Không | Khóa chính; thứ tự ID được dùng để xác định lần chạy mới nhất của nguồn. |
| `source_id` | `BIGINT` | Không | FK tới nguồn. |
| `source_url` | `VARCHAR(500)` | Không | URL feed/tài liệu được yêu cầu. |
| `raw_document_id` | `BIGINT` | Có | FK tới payload đã giữ; nullable cho collector không lưu payload thô như RSS tin. |
| `started_at` | `TIMESTAMPTZ` | Không | Thời điểm bắt đầu run. |
| `collected_at` | `TIMESTAMPTZ` | Có | Thời điểm tải xong dữ liệu nguồn. |
| `finished_at` | `TIMESTAMPTZ` | Có | Thời điểm ETL kết thúc. |
| `status` | `VARCHAR(12)` | Không | `running`, `succeeded`, `failed`. |
| `http_status` | `SMALLINT` | Có | HTTP status từ nguồn, nếu có. |
| `rows_received` | `INTEGER` | Không | Số dòng nhận/parse theo quy ước từng collector. |
| `created_count` | `INTEGER` | Không | Số quan sát/tin mới. |
| `revised_count` | `INTEGER` | Không | Số bản ghi đã có được cập nhật. |
| `unchanged_count` | `INTEGER` | Không | Số bản ghi trùng nội dung hiện hành, không tạo bản sao. |
| `rejected_count` | `INTEGER` | Không | Số dòng bị loại do kiểm tra chất lượng. |
| `error` | `TEXT` | Không | Thông báo lỗi collector; không đưa trực tiếp vào dashboard công khai. |

Các counter dùng cùng tên nhưng đơn vị là dòng nghiệp vụ của từng collector: ngày/series ICO, quan sát giá, tỷ giá hoặc bài RSS.

### `raw_quality_issue` — dòng bị loại/ghi nhận lỗi chất lượng

| Cột | PostgreSQL | Null | Ý nghĩa |
| --- | --- | --- | --- |
| `id` | `BIGINT` | Không | Khóa chính. |
| `run_id` | `BIGINT` | Không | FK tới `raw_collection_run`. |
| `line` | `VARCHAR(500)` | Không | Dòng nguồn đã rút gọn để tra cứu. |
| `reason` | `VARCHAR(200)` | Không | Lý do bị loại hoặc thiếu/không hợp lệ. |

### `news_article` — metadata tin thị trường

| Cột | PostgreSQL | Null | Ý nghĩa |
| --- | --- | --- | --- |
| `id` | `BIGINT` | Không | Khóa chính. |
| `source_id` | `BIGINT` | Không | FK tới `market_source`. |
| `original_url` | `VARCHAR(500)` | Không | URL gốc từ RSS; duy nhất cùng `source_id`. |
| `title` | `VARCHAR(500)` | Không | Tiêu đề từ feed. |
| `published_at` | `TIMESTAMPTZ` | Có | Ngày/giờ đăng. Có thể rỗng nếu nguồn không công bố. |
| `collected_at` | `TIMESTAMPTZ` | Không | Lần gần nhất collector thu thập tin. |
| `content_hash` | `VARCHAR(64)` | Không | Hash metadata/excerpt để nhận biết bài đổi nội dung. |
| `quality_status` | `VARCHAR(12)` | Không | `valid` nếu đủ ngày đăng và excerpt; `partial` nếu thiếu metadata tùy chọn. |
| `topic` | `VARCHAR(100)` | Không | Category/chủ đề từ RSS; có thể rỗng. |
| `content_excerpt` | `TEXT` | Không | Excerpt do RSS cung cấp, giới hạn collector 220 ký tự; không phải toàn văn bài. |

Tin có metadata bắt buộc không hợp lệ được ghi trong `raw_quality_issue`/counter của run, không xuất hiện như bài hợp lệ trên trang `/news/`.

### `dw_price_series` — định nghĩa chuỗi giá

| Cột | PostgreSQL | Null | Ý nghĩa |
| --- | --- | --- | --- |
| `id` | `BIGINT` | Không | Khóa chính. |
| `source_id` | `BIGINT` | Không | FK nguồn. |
| `code` | `VARCHAR(60)` | Không | Mã chuỗi duy nhất trong một nguồn. |
| `name` | `VARCHAR(120)` | Không | Tên hiển thị. |
| `commodity` | `VARCHAR(40)` | Không | Hàng hóa, hiện chủ yếu `coffee`. |
| `price_type` | `VARCHAR(24)` | Không | `indicator`, `domestic`, `futures_republished`. |
| `market` | `VARCHAR(80)` | Không | Thị trường/khu vực như `global`, `ice_london`, `ice_new_york`, `lam-dong`. |
| `contract_code` | `VARCHAR(30)` | Không | Mã kỳ hạn như `01/27`; rỗng cho chuỗi không có hợp đồng. |
| `currency` | `VARCHAR(3)` | Không | Mã tiền tệ, ví dụ `USD`, `VND`. |
| `unit` | `VARCHAR(24)` | Không | Đơn vị nguyên bản, xem bảng quy ước giá bên dưới. |

Khóa duy nhất: `(source_id, code)`. Không gộp giá giữa `price_type`, `market`, `currency` hoặc `unit` khác nhau.

| `unit` | `price_type` | Cách hiểu |
| --- | --- | --- |
| `usd_cent_per_lb` | `indicator` | ICO, US cents trên pound. |
| `usd_per_tonne` | `futures_republished` | Giá Robusta London, USD/tấn. |
| `usd_cent_per_lb_futures` | `futures_republished` | Giá Arabica New York, US cents/pound. |
| `vnd_per_kg` | `domestic` | Giá nội địa, VND/kg. |

### `dw_price_observation` — quan sát và revision của giá

| Cột | PostgreSQL | Null | Ý nghĩa |
| --- | --- | --- | --- |
| `id` | `BIGINT` | Không | Khóa chính. |
| `series_id` | `BIGINT` | Không | FK tới `dw_price_series`. |
| `run_id` | `BIGINT` | Không | FK tới lần thu thập đã tạo/nhận ra dòng này. |
| `effective_date` | `DATE` | Không | Ngày giá có hiệu lực tại nguồn. |
| `value` | `NUMERIC(14,4)` | Không | Giá theo currency/unit của series. Phải > 0. |
| `revision` | `INTEGER` | Không | Revision bắt đầu từ 1; tăng khi nguồn sửa giá cùng ngày. |
| `is_current` | `BOOLEAN` | Không | `TRUE` cho revision hiện hành. |

Unique: `(series_id, effective_date, revision)`. Partial unique: tối đa một dòng `is_current=TRUE` cho `(series_id, effective_date)`.

### `dw_fx_observation` — quan sát tỷ giá và revision

| Cột | PostgreSQL | Null | Ý nghĩa |
| --- | --- | --- | --- |
| `id` | `BIGINT` | Không | Khóa chính. |
| `source_id` | `BIGINT` | Không | FK nguồn, hiện là Vietcombank. |
| `run_id` | `BIGINT` | Không | FK lần thu thập. |
| `currency_code` | `VARCHAR(3)` | Không | Tiền tệ được báo giá, ví dụ `USD`. |
| `currency_name` | `VARCHAR(100)` | Không | Tên tiền tệ từ nguồn. |
| `rate_type` | `VARCHAR(16)` | Không | `cash_buy`, `transfer_buy`, `sell`. |
| `effective_at` | `TIMESTAMPTZ` | Không | Thời điểm tỷ giá có hiệu lực. |
| `value` | `NUMERIC(14,4)` | Không | VND cho một đơn vị `currency_code`; phải > 0. |
| `revision` | `INTEGER` | Không | Revision cho cùng nguồn/cặp/loại/thời điểm. |
| `is_current` | `BOOLEAN` | Không | Revision hiện hành. |

Unique: `(source_id, currency_code, rate_type, effective_at, revision)`. Partial unique cho một revision hiện hành trên cùng khóa nghiệp vụ.

## 3. Mô tả reporting views PostgreSQL

Các view được thiết kế dưới schema `reporting`, đọc từ các bảng nghiệp vụ trong `public`; chúng không thay thế Django models/migrations. DDL nằm trong [reporting-views-bi.sql](../src/database/reporting-views-bi.sql).

| View | Mục đích và quy tắc |
| --- | --- |
| `reporting.v_current_prices` | Lấy các observation giá `is_current = TRUE`, kèm series, nguồn, run thu thập, URL và hash payload nếu có. |
| `reporting.v_latest_exchange_rates` | Lấy tỷ giá hiện hành mới nhất theo nguồn, ngoại tệ và loại giao dịch; xếp `effective_at DESC, id DESC`. Giá trị là VND trên một đơn vị ngoại tệ. |
| `reporting.v_latest_collection_runs` | Chọn run có `id` lớn nhất trên mỗi nguồn, kể cả khi run đó thất bại; không lấy lần thành công gần nhất. |
| `reporting.v_ico_robustas_kpi` | Lấy giá ICO Robustas mới nhất, giá có hiệu lực liền trước, mức/phần trăm biến động, tuổi dữ liệu theo ngày Việt Nam và thông tin run mới nhất của ICO. Không có giá phù hợp thì trả 0 dòng. |
| `reporting.v_current_price_summary` | Đếm, ngày mới nhất và min/max theo nguồn, loại giá, thị trường, hàng hóa, tiền tệ, đơn vị; không cộng giá khác đơn vị. |
| `reporting.v_news_quality_by_source` | Đếm tin `valid`/`partial`, bài thiếu ngày đăng/excerpt, thời điểm thu thập mới nhất và độ dài excerpt trung bình; không trả nội dung tin. |
| `reporting.v_news_topics` | Một dòng metadata không chứa nội dung cho mỗi bài, gồm nguồn, ngày đăng, chủ đề đã chuẩn hóa, trạng thái chất lượng và `article_count = 1`; dùng cho TT04. |
| `reporting.v_collection_history` | Một dòng cho mỗi lần chạy, gồm số dòng nhận/được chấp nhận/bị loại, trạng thái, thời gian và tỷ lệ hợp lệ; không trả cột `error`, dùng cho CL02/CL03. |

KPI Robustas dùng bộ lọc tương ứng Dashboard: `source.code = 'ico'`, `series.code = 'robustas'`, `price_type = 'indicator'`, `market = 'global'`, `currency = 'USD'`, `unit = 'usd_cent_per_lb'`, `contract_code` rỗng, `is_current = TRUE`, `0 < value < 10000000000`. Thứ tự giá mới/cũ: `effective_date DESC, id DESC`.

- Chênh lệch = giá mới trừ giá trước.
- Phần trăm = `ROUND((giá mới - giá trước) / giá trước * 100, 4)`; để `NULL` nếu không có giá trước hoặc giá trước không dương.
- Tuổi dữ liệu = ngày hiện tại tại `Asia/Ho_Chi_Minh` trừ `effective_date`.
- Run mới nhất = run ICO có ID lớn nhất.

Các cột KPI chính: `latest_value`, `latest_effective_date`, `previous_value`, `previous_effective_date`, `change_value`, `change_pct`, `change_direction`, `data_age_days`, `latest_run_id`, `latest_run_status`, `reference_date_vn`.

## 4. Mẫu đối chiếu KPI

Điền giá trị hiển thị trong Dashboard vào `app_input`. Ví dụ này cần view `reporting.v_ico_robustas_kpi` đã được tạo trong database. Nhập phần trăm dưới dạng số đã nhân 100 (không nhập `%`) và so sánh sau khi làm tròn 4 chữ số thập phân.

```sql
WITH app_input AS (
    SELECT
        NULL::numeric AS app_latest_value,
        NULL::date AS app_latest_date,
        NULL::numeric AS app_previous_value,
        NULL::date AS app_previous_date,
        NULL::numeric AS app_change_value,
        NULL::numeric AS app_change_pct,
        NULL::integer AS app_data_age_days
),
db AS (
    SELECT * FROM reporting.v_ico_robustas_kpi
)
SELECT
    db.latest_value AS db_latest_value,
    app_input.app_latest_value,
    CASE
        WHEN db.latest_value IS NULL THEN 'DB_CHUA_CO_KPI'
        WHEN app_input.app_latest_value IS NULL THEN 'NHAP_APP'
        WHEN db.latest_value IS NOT DISTINCT FROM app_input.app_latest_value THEN 'KHOP'
        ELSE 'LECH'
    END AS latest_value_check,
    db.latest_effective_date AS db_latest_date,
    app_input.app_latest_date,
    CASE
        WHEN db.latest_value IS NULL THEN 'DB_CHUA_CO_KPI'
        WHEN app_input.app_latest_date IS NULL THEN 'NHAP_APP'
        WHEN db.latest_effective_date IS NOT DISTINCT FROM app_input.app_latest_date THEN 'KHOP'
        ELSE 'LECH'
    END AS latest_date_check,
    db.previous_value AS db_previous_value,
    app_input.app_previous_value,
    CASE
        WHEN db.latest_value IS NULL THEN 'DB_CHUA_CO_KPI'
        WHEN db.previous_value IS NULL AND app_input.app_previous_value IS NULL THEN 'KHOP'
        WHEN app_input.app_previous_value IS NULL THEN 'NHAP_APP'
        WHEN db.previous_value IS NOT DISTINCT FROM app_input.app_previous_value THEN 'KHOP'
        ELSE 'LECH'
    END AS previous_value_check,
    db.previous_effective_date AS db_previous_date,
    app_input.app_previous_date,
    CASE
        WHEN db.latest_value IS NULL THEN 'DB_CHUA_CO_KPI'
        WHEN db.previous_effective_date IS NULL AND app_input.app_previous_date IS NULL THEN 'KHOP'
        WHEN app_input.app_previous_date IS NULL THEN 'NHAP_APP'
        WHEN db.previous_effective_date IS NOT DISTINCT FROM app_input.app_previous_date THEN 'KHOP'
        ELSE 'LECH'
    END AS previous_date_check,
    db.change_value AS db_change_value,
    app_input.app_change_value,
    CASE
        WHEN db.latest_value IS NULL THEN 'DB_CHUA_CO_KPI'
        WHEN db.change_value IS NULL AND app_input.app_change_value IS NULL THEN 'KHOP'
        WHEN app_input.app_change_value IS NULL THEN 'NHAP_APP'
        WHEN db.change_value IS NOT DISTINCT FROM app_input.app_change_value THEN 'KHOP'
        ELSE 'LECH'
    END AS change_value_check,
    db.change_pct AS db_change_pct_4dp,
    app_input.app_change_pct,
    CASE
        WHEN db.latest_value IS NULL THEN 'DB_CHUA_CO_KPI'
        WHEN db.change_pct IS NULL AND app_input.app_change_pct IS NULL THEN 'KHOP'
        WHEN app_input.app_change_pct IS NULL THEN 'NHAP_APP'
        WHEN db.change_pct IS NOT DISTINCT FROM app_input.app_change_pct THEN 'KHOP'
        ELSE 'LECH'
    END AS change_pct_check,
    db.data_age_days AS db_data_age_days,
    app_input.app_data_age_days,
    CASE
        WHEN db.latest_value IS NULL THEN 'DB_CHUA_CO_KPI'
        WHEN app_input.app_data_age_days IS NULL THEN 'NHAP_APP'
        WHEN db.data_age_days IS NOT DISTINCT FROM app_input.app_data_age_days THEN 'KHOP'
        ELSE 'LECH'
    END AS data_age_check,
    db.latest_run_id,
    db.latest_run_status,
    db.reference_date_vn
FROM app_input
LEFT JOIN db ON TRUE;
```

`KHOP` nghĩa là giá trị khớp; `LECH` cần kiểm tra series, ngày hiệu lực, giá trước hoặc làm tròn; `NHAP_APP` là chưa điền số trên giao diện; `DB_CHUA_CO_KPI` là database chưa có observation phù hợp. Nếu giao diện hiện dấu gạch ngang do thiếu mốc trước, nhập `NULL` cho các trường giá trước/chênh lệch tương ứng. Tỷ giá USD/VND phải so riêng theo `rate_type`; tuổi giờ dùng `effective_at`, không dùng `collected_at`.

