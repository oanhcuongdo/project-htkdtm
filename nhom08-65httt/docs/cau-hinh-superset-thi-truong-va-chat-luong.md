# Cấu hình chi tiết Superset — Dashboard Thị trường & Chất lượng nguồn (CF-005)

Tài liệu này chuẩn bị sẵn danh sách **dataset**, **metric**, **chart**, **bộ lọc (Native Filters)** và **bố cục (Layout)** cho hai dashboard ưu tiên trên Apache Superset, sử dụng đúng tên view và cột trong [reporting-views-bi.sql](../src/database/reporting-views-bi.sql) và [postgresql-view-tu-dien-kpi.md](postgresql-view-tu-dien-kpi.md).

---

## 1. Danh sách Dataset cần tạo trên Superset

| Tên Dataset | Nguồn (Schema.View / Bảng) | Loại | Ghi chú |
| --- | --- | --- | --- |
| `ds_ico_robustas_kpi` | `reporting.v_ico_robustas_kpi` | Physical View | Phục vụ KPI giá ICO Robustas mới nhất, biến động và tuổi dữ liệu |
| `ds_current_prices` | `reporting.v_current_prices` | Physical View | Giá hiện hành (`is_current = TRUE`) tách theo nguồn, chuỗi, đơn vị |
| `ds_latest_fx` | `reporting.v_latest_exchange_rates` | Physical View | Tỷ giá Vietcombank mới nhất tách theo `rate_type` |
| `ds_news_topics` | `reporting.v_news_topics` | Physical View | Metadata từng bài để phân bố chủ đề tin (`TT04`), lọc `quality_status = 'valid'` |
| `ds_latest_runs` | `reporting.v_latest_collection_runs` | Physical View | Lần chạy collector mới nhất (ID lớn nhất) theo từng nguồn |
| `ds_price_summary` | `reporting.v_current_price_summary` | Physical View | Tổng hợp số lượng, ngày mới nhất, min/max theo chuỗi/đơn vị |
| `ds_news_quality` | `reporting.v_news_quality_by_source` | Physical View | Thống kê chất lượng tin (`valid`, `partial`, thiếu ngày/excerpt) |
| `ds_collection_history` | `reporting.v_collection_history` | Physical View | Lịch sử chạy collector và tỷ lệ hợp lệ theo run (`CL02`, `CL03`); không có thông báo lỗi thô |

---

## 2. Dashboard 1 — Thị trường (Market Overview)

### 2.1. Danh sách Chart & Metric

| Mã | Tên Chart | Loại Chart Superset | Dataset | Metric / Cột sử dụng | Bộ lọc mặc định trên Chart |
| --- | --- | --- | --- | --- | --- |
| `TT01` | Giá ICO Robustas mới nhất | Big Number with Trendline / Big Number | `ds_ico_robustas_kpi` | `MAX(latest_value)` (đơn vị `usd_cent_per_lb`), phụ đề hiển thị `latest_effective_date` | Không trộn chuỗi khác |
| `TT02` | Biến động giá Robustas (%) | Big Number | `ds_ico_robustas_kpi` | `MAX(change_pct)` (%), phụ đề hiển thị `previous_value` & `previous_effective_date` | Nếu `change_pct IS NULL` hiển thị `Chưa có dữ liệu` |
| `TT01b` | Chi tiết nguồn & bản sửa giá hiện hành | Table | `ds_current_prices` | `source_code`, `series_code`, `price_type`, `market`, `contract_code`, `currency`, `unit`, `effective_date`, `value`, `revision` | `effective_date DESC` |
| `TT03` | Diễn biến giá ICO Robustas theo ngày | Line Chart (Time-series) | `ds_current_prices` | Trục X: `effective_date` (Day); Trục Y: `AVG(value)` (chỉ 1 giá/ngày vì `is_current=TRUE`); Group by: `series_code` | `source_code = 'ico'`, `series_code = 'robustas'`, `unit = 'usd_cent_per_lb'` |
| `TT03b` | Giá nội địa / kỳ hạn Giacaphe (khi có dữ liệu) | Line Chart | `ds_current_prices` | Trục X: `effective_date`; Trục Y: `MAX(value)`; Group by: `series_name` | Tách riêng theo `unit` (`vnd_per_kg` riêng, `usd_per_tonne` riêng) |
| `TT04` | Phân bố chủ đề tin thị trường | Bar Chart | `ds_news_topics` | Trục X: `topic_label`; Trục Y: `SUM(article_count)`; Group by: `source_code` | `quality_status = 'valid'` |

### 2.2. Bộ lọc (Native Filters) của Dashboard 1
- **Khoảng ngày hiệu lực (`effective_date`):** áp dụng cho `TT01b`, `TT03`, `TT03b` (**không** áp dụng cho `TT04` để tránh mất biểu đồ tin).
- **Nguồn giá (`source_code`):** áp dụng cho `TT01b`, `TT03`, `TT03b`.
- **Chuỗi giá (`series_code`) & Đơn vị (`unit`):** bắt buộc chọn cùng lúc khi xem `TT03`/`TT03b` để tránh cộng gộp khác đơn vị.
- **Khoảng ngày đăng tin (`published_at`) & Chủ đề (`topic_label`):** chỉ áp dụng cho `TT04`.

### 2.3. Bố cục đề xuất (Layout 12 cột)
- **Hàng 1 (KPI tổng quan):** `TT01` (4 cột) | `TT02` (4 cột) | Tuổi dữ liệu ICO `data_age_days` từ `ds_ico_robustas_kpi` (4 cột).
- **Hàng 2 (Biểu đồ chính):** `TT03` Đường giá ICO Robustas (8 cột) | `TT04` Phân bố chủ đề tin (4 cột).
- **Hàng 3 (Chi tiết đối chiếu):** `TT01b` Bảng giá hiện hành kèm nguồn & đơn vị (12 cột).

---

## 3. Dashboard 3 — Chất lượng dữ liệu (Data Quality)

### 3.1. Danh sách Chart & Metric

| Mã | Tên Chart | Loại Chart Superset | Dataset | Metric / Cột sử dụng | Ghi chú hiển thị |
| --- | --- | --- | --- | --- | --- |
| `CL01` | Trạng thái lần chạy mới nhất theo nguồn | Table | `ds_latest_runs` | `source_code`, `run_id`, `status`, `http_status`, `collected_at`, `rows_received`, `rejected_count`, `valid_rate_pct` | Tô màu `status`: `succeeded` (xanh), `failed` (đỏ) |
| `CL01b` | Độ mới & tóm tắt chuỗi giá hiện hành | Table | `ds_price_summary` | `source_code`, `price_type`, `market`, `unit`, `observation_count`, `latest_effective_date`, `min_value`, `max_value` | Tách biệt `latest_effective_date` với `collected_at` |
| `CL02` | Số bản hợp lệ / bị loại theo lần chạy | Bar Chart (Stacked) | `ds_collection_history` | Trục X: `run_id` / `started_at`; Y: `SUM(accepted_count)` và `SUM(rejected_count)` | Không trộn số bản ghi với số lần chạy |
| `CL03` | Lịch sử chạy collector & chi tiết lỗi | Table | `ds_collection_history` | `run_id`, `source_code`, `status`, `http_status`, `started_at`, `finished_at`, `created_count`, `revised_count`, `unchanged_count`, `rejected_count`, `valid_rate_pct` | Không đưa trường `error` thô ra bảng công khai |
| `CL04` | Chất lượng metadata tin theo nguồn | Table | `ds_news_quality` | `source_code`, `valid_count`, `partial_count`, `missing_published_at_count`, `missing_excerpt_count`, `latest_collected_at` | Chỉ thống kê metadata, không hiển thị nội dung tin |

### 3.2. Bộ lọc (Native Filters) của Dashboard 3
- **Nguồn dữ liệu (`source_code`):** áp dụng cho toàn bộ `CL01`–`CL04`.
- **Trạng thái chạy (`status`):** `succeeded`, `failed`, `running` — áp dụng cho `CL01`, `CL02`, `CL03`.
- **Khoảng thời gian chạy (`started_at`):** áp dụng cho `CL02`, `CL03`.

### 3.3. Bố cục đề xuất (Layout 12 cột)
- **Hàng 1:** `CL01` Bảng lần chạy mới nhất (6 cột) | `CL01b` Tóm tắt chuỗi giá & ngày hiệu lực mới nhất (6 cột).
- **Hàng 2:** `CL02` Cột chồng hợp lệ/loại theo run (7 cột) | `CL04` Chất lượng tin theo nguồn (5 cột).
- **Hàng 3:** `CL03` Lịch sử chạy collector chi tiết (12 cột).

---

## 4. Checklist thực thi ngay khi có Superset
1. Kết nối PostgreSQL (`cafeflow`) bằng tài khoản chỉ đọc do Hiếu/Hiệp cung cấp.
2. Chạy [reporting-views-bi.sql](../src/database/reporting-views-bi.sql) nếu schema `reporting` chưa tồn tại.
3. Chạy lại [setup-bi-readonly.sql](../src/database/setup-bi-readonly.sql) để cấp `SELECT` trên hai view mới cho tài khoản BI.
4. Tạo các dataset theo bảng Mục 1 và dựng lần lượt `TT01`–`TT04`, `CL01`–`CL04`.
5. Đối chiếu số liệu `TT01`, `TT02` và tuổi dữ liệu trên Superset với [doi-chieu-kpi-ico.sql](../src/database/doi-chieu-kpi-ico.sql).
6. Export cấu hình dashboard (không kèm mật khẩu DB) và lưu ảnh chụp minh chứng vào repo.
