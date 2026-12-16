# Kịch Bản Kiểm Thử Luồng Dữ Liệu End-To-End (QA Testing Checklist)

> **Học phần:** Hệ thống Kinh doanh Thông minh (HTKDTM)  
> **Đề tài:** Hệ thống Quản lý Tài chính Cá nhân Thông minh tích hợp thu thập dữ liệu tự động, AI phân loại và dự báo, trực quan hóa bằng Apache Superset  
> **Nhóm thực hiện:** `nhom13-65httt` — **GVHD:** ThS. Đỗ Oanh Cường  
> **Người biên soạn:** Nguyễn Thị Khanh (MSV: `2351160531`, Lớp: `65HTTT`)  
> **Phạm vi kiểm thử:** Docker Compose · PostgreSQL Star Schema ([seed_dimensions.sql](file:///d:/HTKDTM/project-htkdtm/nhom13-65httt/src/database/seed_dimensions.sql), [seed_facts_ai.sql](file:///d:/HTKDTM/project-htkdtm/nhom13-65httt/src/database/seed_facts_ai.sql)) · Semantic Layer & Virtual Datasets ([datasets.sql](file:///d:/HTKDTM/project-htkdtm/nhom13-65httt/src/superset/datasets.sql), [metrics_definition.yaml](file:///d:/HTKDTM/project-htkdtm/nhom13-65httt/src/superset/metrics_definition.yaml)) · Apache Superset 3 Dashboards & Alerts ([alerts_config.yaml](file:///d:/HTKDTM/project-htkdtm/nhom13-65httt/src/superset/alerts_config.yaml))

---

## 1. Kiến Trúc Luồng Kiểm Thử Toàn Trình (End-to-End QA Flow)

```mermaid
flowchart LR
    S1["1. Docker Compose<br/>postgres_db · redis · backend<br/>superset · portal"]
    S2["2. Seed PostgreSQL DW<br/>seed_dimensions.sql<br/>seed_facts_ai.sql"]
    S3["3. Kết nối & Semantic Layer<br/>init_connection.py<br/>datasets.sql · metrics.sql"]
    S4["4. 3 Dashboards & RLS<br/>Cashflow · Behavior<br/>AI Forecast & Anomalies"]
    S5["5. Nạp dữ liệu mới & Alerts<br/>Live Refresh · Anomaly<br/>Budget Overrun Alerts"]

    S1 --> S2 --> S3 --> S4 --> S5
```

---

## 2. Điều Kiện Tiên Quyết & Chuẩn Bị Dữ Liệu Kiểm Thử

Trước khi thực hiện các Test Case dưới đây, đảm bảo môi trường tại thư mục `nhom13-65httt/` đã hoàn tất các bước sau:

1. **Khởi động cụm dịch vụ Docker Compose** (tệp `.env` cục bộ đã điền đầy đủ biến từ `.env.example`, không commit `.env`):
   ```powershell
   cd nhom13-65httt
   docker compose up -d --build
   ```
2. **Nạp dữ liệu chiều & dữ liệu Fact/AI chuẩn hóa bằng UTF-8 nguyên bản** *(dùng `docker cp` + `PGCLIENTENCODING=UTF8` để tránh lỗi font tiếng Việt trên Windows PowerShell)*:
   ```powershell
   docker cp src/database/seed_dimensions.sql htkdtm_postgres:/tmp/seed_dimensions.sql
   docker cp src/database/seed_facts_ai.sql htkdtm_postgres:/tmp/seed_facts_ai.sql
   docker exec htkdtm_postgres sh -c 'PGCLIENTENCODING=UTF8 psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" -f /tmp/seed_dimensions.sql -f /tmp/seed_facts_ai.sql && rm -f /tmp/seed_dimensions.sql /tmp/seed_facts_ai.sql'
   ```
3. **Khởi tạo kết nối & đồng bộ Datasets / Dashboards trên Apache Superset:**
   ```powershell
   docker exec htkdtm_superset python /app/finance_bi/init_connection.py --apply-metrics-sql --sync-datasets
   docker exec htkdtm_superset python /app/finance_bi/dashboards/import_dashboards.py
   ```

> [!NOTE]
> Các giá trị kỳ vọng tuyệt đối trong Nhóm B được tính chính xác trên tập dữ liệu cô lập của [seed_facts_ai.sql](file:///d:/HTKDTM/project-htkdtm/nhom13-65httt/src/database/seed_facts_ai.sql) (lọc theo `reference_code LIKE 'SEED26-%'`). Nếu database đã có thêm giao dịch giả lập từ `init_database.sql`, cần lọc `WHERE reference_code LIKE 'SEED26-%'` khi đối chiếu số liệu mẫu chính xác từng đồng.

---

## 3. Bảng Test Case Kiểm Thử Toàn Trình (End-to-End QA Checklist)

### Nhóm A: Kiểm thử Hạ tầng Docker & Kết nối PostgreSQL ↔ Apache Superset

| Mã TC | Mục tiêu kiểm thử | Bước thực hiện | Dữ liệu đầu vào | Kết quả mong đợi | Trạng thái |
| :---: | :--- | :--- | :--- | :--- | :---: |
| **TC-CONN-01** | Kiểm tra cụm container Docker & healthcheck | 1. Chạy `docker compose ps`.<br>2. Truy cập `http://localhost:8088/health`, `http://localhost:8000/docs`, `http://localhost:3000`. | Tệp `docker-compose.yml` và `.env` hợp lệ | 5 container (`htkdtm_postgres`, `htkdtm_redis`, `htkdtm_backend`, `htkdtm_superset`, `htkdtm_portal`) ở trạng thái `Up`; `postgres_db` & `superset` báo `healthy`; cả 3 URL trả về HTTP `200 OK`. | ☐ |
| **TC-CONN-02** | Kiểm tra kết nối mạng nội bộ Docker & xác minh Star Schema | Chạy `docker exec htkdtm_superset python /app/finance_bi/init_connection.py --check-only`. | Biến môi trường `POSTGRES_HOST=postgres_db`, `POSTGRES_INTERNAL_PORT=5432`, `POSTGRES_*` | Kết nối PostgreSQL 16 thành công qua `postgres_db:5432`; log **che mật khẩu** (`***`); xác nhận đủ 5 bảng Star Schema (`dim_date` $\ge 26.280$, `dim_category` $\ge 20$, `dim_account` $\ge 8$, `dim_merchant` $\ge 20$, `fact_transactions` $\ge 156$) và 12/12 Semantic Views có cột `user_id` (`RLS OK`). | ☐ |
| **TC-CONN-03** | Kiểm tra đăng ký kết nối Database trên Superset UI & SQL Lab | 1. Chạy `init_connection.py --apply-metrics-sql --sync-datasets`.<br>2. Mở Superset UI → **Settings → Database Connections** → chọn `Personal Finance DW (PostgreSQL)` → nhấn **Test Connection**. | Database `Personal Finance DW (PostgreSQL)` | Script trả mã thoát `0`, kiểm thử `SELECT 1 = 1` thành công, đồng bộ đủ 12 Datasets; trên Superset UI hiển thị thông báo xanh **`Connection looks good!`**. | ☐ |
| **TC-CONN-04** | Kiểm tra tính idempotent khi nạp lặp dữ liệu seed | Chạy lại liên tiếp 2 lần `seed_dimensions.sql` và `seed_facts_ai.sql` trên `htkdtm_postgres`, đếm số dòng trước và sau lần chạy thứ 2. | `seed_dimensions.sql`, `seed_facts_ai.sql` | Lệnh chạy lại lần 2 kết thúc với mã thoát `0`, **không báo lỗi trùng khóa chính/khóa ngoại**; số bản ghi `SEED26-%` giữ nguyên đúng **156 dòng** và `ai_spending_forecast` giữ nguyên **45 dòng**. | ☐ |
| **TC-CONN-05** | Kiểm tra bảo mật Read-Only BI & vệ sinh tệp cấu hình | 1. Mở Superset **SQL Lab**, thử chạy lệnh `DELETE FROM fact_transactions WHERE 1=0;`.<br>2. Rà soát toàn bộ tệp trong `src/superset/`. | Câu lệnh DML trái phép; mã nguồn `src/superset/` | Superset từ chối thực thi DML (`allow_dml = False`); không có mật khẩu thật, API key hay tệp `.env` nằm trong mã nguồn/YAML/JSON. | ☐ |

---

### Nhóm B: Kiểm thử Virtual Datasets & Độ chính xác Công thức Metrics

| Mã TC | Mục tiêu kiểm thử | Bước thực hiện | Dữ liệu đầu vào | Kết quả mong đợi | Trạng thái |
| :---: | :--- | :--- | :--- | :--- | :---: |
| **TC-METRIC-01** | Xác minh loại trừ chuyển tiền nội bộ (`is_internal_transfer`) | Chạy câu SQL của `ds_transactions_enriched` (trong `datasets.sql`) hoặc truy vấn `vw_clean_transactions` lọc `reference_code LIKE 'SEED26-%'`. | 156 dòng `SEED26-*` (gồm 150 dòng thu/chi sạch + 6 dòng `SEED26-TRF-*` có `is_internal_transfer = TRUE`) | Kết quả trả về **đúng 150 dòng**; 0 dòng có `direction = 'TRANSFER'`; tổng chi không bị cộng nhầm 17.500.000 VND tiền nạp ví nội bộ. | ☐ |
| **TC-METRIC-02** | Đối chiếu 4 chỉ số cốt lõi: Tổng thu, Tổng chi, Dòng tiền ròng, Tỷ lệ tiết kiệm ròng (BQ1) | Chạy truy vấn kiểm chứng trên `ds_cashflow_monthly` / `vw_clean_transactions` cho toàn bộ 6 tháng (`06/2026` → `11/2026`) và riêng tháng `11/2026`. | 150 dòng sạch `SEED26-*` (18 INCOME, 132 EXPENSE) | **Toàn kỳ 6 tháng:**<br>- Tổng thu = `135,350,000 VND`<br>- Tổng chi = `112,042,000 VND`<br>- Dòng tiền ròng = `+23,308,000 VND`<br>- Tỷ lệ tiết kiệm ròng = **`17.22%`** *(tính theo Ratio of Sums, KHÔNG lấy `AVG` các tháng)*.<br>**Riêng tháng 11/2026:** Thu = `23,275,000`, Chi = `30,564,000`, Ròng = `-7,289,000 VND`, Tỷ lệ tiết kiệm = `-31.32%`. | ☐ |
| **TC-METRIC-03** | Đối chiếu Tỷ trọng chi tiêu theo danh mục & Giám sát vượt trần ngân sách (BQ2) | Chạy `ds_category_budget_share` / `vw_bi_category_spending` cho tháng `2026-11` (dữ liệu `SEED26-*`). | Chi tiêu T11/2026 & `monthly_budget` từ `dim_category` | - Tổng `spending_share_pct` toàn bộ danh mục trong tháng = **`100.00%`** ($\pm 0.02\%$ làm tròn).<br>- `Mua sắm & Đồ dùng` (hạn mức `1,500,000`): thực chi `11,055,000`, vượt `+637.00%`, `is_over_budget = TRUE`, `budget_status = 'Vượt ngân sách'`.<br>- `Gặp gỡ bạn bè & Tiệc tùng` (`1,200,000`): thực chi `4,500,000`, vượt `+275.00%`.<br>- `Dịch vụ số & Đăng ký định kỳ` (`400,000`): thực chi `2,110,000`, vượt `+427.50%`.<br>- `Ăn uống & Cà phê` (`4,000,000`): thực chi `3,104,000` (`77.60%`), `is_over_budget = FALSE`. | ☐ |
| **TC-METRIC-04** | Kiểm tra Virtual Dataset Heatmap hành vi chi tiêu (BQ3) & mã hóa tiếng Việt | Chạy `ds_spending_heatmap_behavior` / `vw_spending_heatmap` sắp theo `iso_day_of_week`, `hour`. | Dữ liệu chi tiêu đa khung giờ (`01h–23h`) và 7 ngày trong tuần | Đủ **7 ngày** xếp đúng thứ tự ISO: `1. Thứ Hai` → `2. Thứ Ba` → `3. Thứ Tư` → `4. Thứ Năm` → `5. Thứ Sáu` → `6. Thứ Bảy` → `7. Chủ Nhật`; hiển thị rõ tiếng Việt có dấu (không bị lỗi font `Thá»© Hai`); trục giờ chuẩn `00h` → `23h`. | ☐ |
| **TC-METRIC-05** | Đối chiếu Thực tế vs Dự báo AI & sai số MAPE (BQ4) | Chạy `ds_actual_vs_ai_forecast` trên kỳ `2026-11-16` → `2026-12-30`. | Chi thực tế `16/11–30/11` + 45 dòng `ai_spending_forecast` (`SARIMAX_Prophet_v1.0`) | - **15 ngày đối chiếu (`OVERLAP`):** `16/11` → `30/11` có đồng thời `actual_spending` và `predicted_spending`; trên 12 ngày chi bình thường (không có spike anomaly) đạt **MAPE = `6.70%`** ($\le 15\%$ KPI); tính gộp cả 3 ngày có spike bất thường (`19/11`, `24/11`, `29/11`) có MAPE = `22.78%`.<br>- **30 ngày tương lai (`FORECAST_ONLY`, `01/12–30/12`):** Tổng chi dự báo = **`17,185,000 VND`**; 100% dòng thỏa `lower_bound <= predicted_amount <= upper_bound`. | ☐ |
| **TC-METRIC-06** | Đối chiếu số lượng & Tỷ lệ giao dịch bất thường AI (BQ5) | Chạy `ds_anomaly_monitoring` / `vw_bi_anomaly_rate` trên tập `SEED26-*`. | 150 dòng sạch (gồm 10 dòng `SEED26-ANOM-*`) | - Tổng giao dịch bất thường = **`10`** (trong đó **7 giao dịch** mức `Cao >= 0.85`).<br>- Tỷ lệ giao dịch bất thường = **`6.67%`** (`10 / 150 * 100%`).<br>- Bản ghi điểm cao nhất là `SEED26-ANOM-007` (`5,800,000 VND`, `02h` sáng, `anomaly_score = 0.9740`). | ☐ |
| **TC-METRIC-07** | Kiểm tra an toàn chia cho 0 (`NULLIF`) trên tài khoản rỗng | Tạo 1 tài khoản mới trên React Portal (`0` giao dịch) hoặc chạy truy vấn metric với `WHERE user_id = 9999`. | Tập dữ liệu rỗng (`0` bản ghi) | Không phát sinh lỗi SQL `division by zero`; các metric phần trăm (`net_savings_rate_pct`, `over_budget_pct`, `anomaly_rate_pct`) trả về `NULL` (UI hiển thị trống/N/A sạch sẽ). | ☐ |

---

### Nhóm C: Kiểm thử Hiển thị 3 Dashboards, Nạp Dữ Liệu Mới & Cô Lập Đa Người Dùng (RLS)

| Mã TC | Mục tiêu kiểm thử | Bước thực hiện | Dữ liệu đầu vào | Kết quả mong đợi | Trạng thái |
| :---: | :--- | :--- | :--- | :--- | :---: |
| **TC-DASH-01** | Kiểm tra Dashboard 01 — Tổng quan Dòng tiền (`cashflow-overview`) | Mở Dashboard 01 trên Superset (`:8088`) và React Portal (`:3000`). Kiểm tra từng biểu đồ và thử lọc theo `Kỳ báo cáo (Tháng)`. | Dữ liệu từ `seed_dimensions.sql` + `seed_facts_ai.sql` | Hiển thị đầy đủ 4 thẻ KPI, Gauge tốc độ đốt ngân sách, biểu đồ cột Thu–Chi–Tiết kiệm ròng theo tháng, đường Dòng tiền ròng lũy kế ngày, sơ đồ Sankey và Bảng giám sát vượt trần ngân sách; không có chart báo lỗi đỏ/timeout. | ☐ |
| **TC-DASH-02** | Kiểm tra Dashboard 02 — Hành vi Chi tiêu (`spending-behavior`) | Mở Dashboard 02; kiểm tra thứ tự trục Y của Heatmap; click chọn 1 danh mục trên Donut Chart (ví dụ `Mua sắm & Đồ dùng`) để kiểm tra lọc chéo (Cross-filter). | Dữ liệu chi tiêu 6 tháng | Heatmap xếp đúng **`1. Thứ Hai` ở trên cùng → `7. Chủ Nhật` ở dưới cùng**, trục X `00h → 23h`; khi chọn lát cắt trên Donut, các biểu đồ Top Merchants và Bảng giao dịch sạch tự động lọc đồng bộ. | ☐ |
| **TC-DASH-03** | Kiểm tra Dashboard 03 — Dự báo & Cảnh báo AI (`ai-forecast-anomalies`) | Mở Dashboard 03; đối chiếu đường Thực tế (`actual_spending`), đường Dự báo AI (`predicted_spending`), dải cận trên/dưới 95% và Bảng Anomaly Feed. | 10 giao dịch bất thường + 45 ngày `ai_spending_forecast` | Chuỗi thời gian hiển thị liền mạch đường Thực tế cắt sang đường Dự báo 30 ngày kèm cận trên/dưới 95%; bảng Anomaly Feed liệt kê đúng 10 giao dịch bất thường sắp theo `anomaly_score` giảm dần (`0.9740` đứng đầu). | ☐ |
| **TC-DASH-04** | **Kiểm thử hiển thị dữ liệu mới nạp toàn trình (Live Refresh E2E)** | 1. Ghi nhận KPI Tổng chi & Số giao dịch bất thường hiện tại.<br>2. Nạp thêm 1 giao dịch chi tiêu mới bất thường (`-6,500,000 VND`, `is_anomaly = TRUE`, `anomaly_score = 0.9850`, `reference_code = 'QA-LIVE-001'`) qua API/Upload CSV hoặc `INSERT` vào `fact_transactions`.<br>3. Nhấn **Refresh Dashboard** trên Superset (Dashboard 01 & 03).<br>4. Xóa bản ghi test `QA-LIVE-001` sau khi xác nhận. | 1 giao dịch mới `QA-LIVE-001` (`-6,500,000 VND`, `category_id = 6`, `is_anomaly = TRUE`, `score = 0.9850`) | Sau khi nhấn Refresh:<br>- KPI **Tổng chi tháng** tăng đúng `+6,500,000 VND`.<br>- Bảng **Giám sát ngân sách** cập nhật ngay thực chi & `% vượt trần` của `Mua sắm & Đồ dùng`.<br>- KPI **Giao dịch bất thường** tăng `+1` và dòng `QA-LIVE-001` xuất hiện ngay đầu bảng **Anomaly Feed**. | ☐ |
| **TC-DASH-05** | Kiểm tra hiệu năng tải (`<= 2s`) & cô lập dữ liệu RLS đa người dùng | 1. Mở DevTools Network trên `http://localhost:3000/dashboard` với tài khoản `demo@finance.local` (`user_id = 1`), đo thời gian phản hồi `/api/v1/chart/.../data`.<br>2. Đăng xuất và đăng nhập bằng 1 tài khoản mới (`user_id != 1`, chưa nạp sao kê). | 2 tài khoản độc lập trên React Portal | - Tài khoản Demo tải thẳng 3 Dashboard **không hiện màn hình đăng nhập Superset**, thời gian phản hồi biểu đồ & lọc chéo đạt `<= 2 giây`.<br>- Tài khoản mới **tuyệt đối không nhìn thấy** dữ liệu giao dịch của tài khoản Demo (RLS `user_id` hoạt động 100%). | ☐ |

---

### Nhóm D: Kiểm thử Quy tắc Cảnh báo Vượt Ngân sách & Bất thường AI (`alerts_config.yaml`)

| Mã TC | Mục tiêu kiểm thử | Bước thực hiện | Dữ liệu đầu vào | Kết quả mong đợi | Trạng thái |
| :---: | :--- | :--- | :--- | :--- | :---: |
| **TC-ALERT-01** | Kích hoạt cảnh báo danh mục vượt trần ngân sách (`> 100%`) | Chạy câu SQL của `alert_category_over_budget` trong [alerts_config.yaml](file:///d:/HTKDTM/project-htkdtm/nhom13-65httt/src/superset/alerts_config.yaml) trên SQL Lab / `psql`. | Dữ liệu tháng `11/2026` trong `vw_category_budget_monitoring` | Truy vấn trả về `over_budget_categories >= 3` (thỏa điều kiện `> 0`) gồm `Mua sắm & Đồ dùng`, `Gặp gỡ bạn bè & Tiệc tùng`, `Dịch vụ số & Đăng ký định kỳ` → **Kích hoạt Alert mức `HIGH`**. | ☐ |
| **TC-ALERT-02** | Kích hoạt cảnh báo sớm (`80%–100%`) khi chạm ngưỡng ngân sách | Chạy câu SQL `alert_category_budget_warning_80pct`; thử thêm 1 khoản chi `Ăn uống` `+200,000 VND` trong T11 để nâng từ `77.60%` lên `82.60%` rồi chạy lại. | Danh mục `Ăn uống & Cà phê` (hạn mức `4,000,000 VND`) | Trước khi thêm: chưa kích hoạt với `Ăn uống` (`77.60% < 80%`). Sau khi thêm `+200,000 VND` (`3,304,000 = 82.60%`): trả về `near_limit_categories >= 1` (`> 0`) → **Kích hoạt Alert mức `MEDIUM`**. | ☐ |
| **TC-ALERT-03** | Kích hoạt cảnh báo Burn-rate nguy cấp (`>= 90%`) / âm số dư cuối tháng | Chạy câu SQL `alert_total_burn_rate_critical` trên `vw_burn_rate_gauge`. | Dữ liệu T11/2026 (`mtd_income = 23.275tr`, `mtd_expense = 30.564tr`, `projected_eom_balance < 0`) | Trả về `critical_users >= 1` (thỏa `> 0`) → **Kích hoạt Alert mức `CRITICAL`** đính kèm Dashboard 01 (`cashflow-overview`). | ☐ |
| **TC-ALERT-04** | Kích hoạt cảnh báo giao dịch bất thường AI mức Cao (`score >= 0.85`) & MAPE drift (`> 15%`) | 1. Chạy SQL của `alert_ai_high_severity_anomaly` (bỏ giới hạn `CURRENT_DATE` hoặc đặt mốc tham chiếu `2026-11-30` khi test dữ liệu lịch sử).<br>2. Chạy SQL của `alert_ai_forecast_mape_drift` cho kỳ `2026-11-16..2026-11-30`. | 7 bản ghi `SEED26-ANOM-*` có `score >= 0.85`; 15 ngày đối chiếu `16/11–30/11` | - Alert Anomaly trả về số giao dịch `>= 1` (`SEED26-ANOM-007`, `008`, `010` trong T11) → **Kích hoạt Alert `HIGH`**.<br>- Alert MAPE trên 15 ngày (có 3 ngày spike đột biến) trả về `22.78% > 15.0%` → **Kích hoạt Alert `MEDIUM`** nhắc rà soát mô hình. | ☐ |

---

## 4. Bộ Câu Lệnh SQL Đối Chiếu Nhanh (Quick Verification Pack)

Có thể dán trực tiếp các câu lệnh dưới đây vào **Apache Superset → SQL Lab** (`Personal Finance DW (PostgreSQL)`) để nghiệm thu nhanh toàn bộ Nhóm B & Nhóm D trong 1 phút:

```sql
-- 1. Đối chiếu nhanh Tổng thu, Tổng chi, Dòng tiền ròng, Tỷ lệ tiết kiệm & Tỷ lệ bất thường (SEED26-*)
SELECT
    COUNT(*) AS total_clean_rows,
    SUM(CASE WHEN direction = 'INCOME' THEN amount ELSE 0 END) AS total_income,
    SUM(CASE WHEN direction = 'EXPENSE' THEN abs_amount ELSE 0 END) AS total_expense,
    SUM(CASE WHEN direction = 'INCOME' THEN amount WHEN direction = 'EXPENSE' THEN -abs_amount ELSE 0 END) AS net_cashflow,
    ROUND(
        (SUM(CASE WHEN direction = 'INCOME' THEN amount ELSE 0 END)
         - SUM(CASE WHEN direction = 'EXPENSE' THEN abs_amount ELSE 0 END)) * 100.0
        / NULLIF(SUM(CASE WHEN direction = 'INCOME' THEN amount ELSE 0 END), 0),
        2
    ) AS net_savings_rate_pct,
    COUNT(*) FILTER (WHERE is_anomaly) AS anomaly_count,
    ROUND(COUNT(*) FILTER (WHERE is_anomaly) * 100.0 / NULLIF(COUNT(*), 0), 2) AS anomaly_rate_pct
FROM vw_clean_transactions
WHERE reference_code LIKE 'SEED26-%';

-- 2. Kiểm tra thứ tự chuẩn Thứ 2 -> Chủ Nhật & mã hóa UTF-8 trên Heatmap
SELECT DISTINCT iso_day_of_week, day_label
FROM vw_spending_heatmap
ORDER BY iso_day_of_week;

-- 3. Kiểm tra danh mục vượt trần ngân sách tháng 11/2026
SELECT
    category_name,
    monthly_budget,
    actual_spent,
    over_budget_amount,
    over_budget_pct,
    is_over_budget
FROM vw_category_budget_monitoring
WHERE report_month = '2026-11-01'
ORDER BY over_budget_pct DESC NULLS LAST;
```

---

## 5. Tiêu Chí Nghiệm Thu Tổng Thể (QA Sign-Off)

Hệ thống tầng BI & Apache Superset được xác nhận **ĐẠT (PASSED)** khi thỏa mãn đủ 5 điều kiện sau:
- [ ] **100%** Test Case Nhóm A (`TC-CONN-01` → `TC-CONN-05`) đạt — không lỗi kết nối, không lộ mật khẩu, chạy lặp seed idempotent.
- [ ] **100%** Test Case Nhóm B (`TC-METRIC-01` → `TC-METRIC-07`) khớp chính xác số liệu đối chiếu và không lỗi chia cho 0.
- [ ] **100%** Test Case Nhóm C (`TC-DASH-01` → `TC-DASH-05`) hiển thị đúng 3 Dashboard, Heatmap xếp đúng `1. Thứ Hai → 7. Chủ Nhật`, cập nhật dữ liệu mới nạp tức thì (`<= 2s`) và cô lập RLS theo `user_id`.
- [ ] **100%** Test Case Nhóm D (`TC-ALERT-01` → `TC-ALERT-04`) kích hoạt đúng điều kiện SQL với dữ liệu vượt ngân sách & giao dịch bất thường.
- [ ] Trả lời trọn vẹn **5/5 câu hỏi nghiệp vụ cốt lõi** trong Đề cương Project Cuối kỳ.
