# Phân Tích Chuyên Sâu 5 Câu Hỏi Nghiệp Vụ Trên Apache Superset Dashboard

> **Học phần:** Hệ thống Kinh doanh Thông minh (HTKDTM)  
> **Đề tài:** Hệ thống Quản lý Tài chính Cá nhân Thông minh tích hợp thu thập dữ liệu tự động, AI phân loại và dự báo, trực quan hóa bằng Apache Superset  
> **Nhóm thực hiện:** `nhom13-65httt` — **GVHD:** ThS. Đỗ Oanh Cường  
> **Người biên soạn:** Nguyễn Thị Khanh (MSV: `2351160531`, Lớp: `65HTTT`)  
> **Tài liệu liên kết:** [bi_metrics_specification.md](file:///d:/HTKDTM/project-htkdtm/nhom13-65httt/docs/bi_metrics_specification.md) · [metrics_definition.yaml](file:///d:/HTKDTM/project-htkdtm/nhom13-65httt/src/superset/metrics_definition.yaml) · [alerts_config.yaml](file:///d:/HTKDTM/project-htkdtm/nhom13-65httt/src/superset/alerts_config.yaml) · [seed_facts_ai.sql](file:///d:/HTKDTM/project-htkdtm/nhom13-65httt/src/database/seed_facts_ai.sql)

---

## 1. Ma Trận Ánh Xạ 5 Câu Hỏi Nghiệp Vụ ↔ Dashboards & Chỉ Số BI

Toàn bộ 3 Dashboard trên Apache Superset được thiết kế bám sát quy trình ra quyết định tài chính cá nhân từ **Mô tả (Descriptive)** $\rightarrow$ **Chẩn đoán (Diagnostic)** $\rightarrow$ **Cảnh báo (Alerting)** $\rightarrow$ **Dự báo (Predictive)**:

```mermaid
flowchart LR
    Q1["Câu 1: Tình hình dòng tiền<br/>& Tỷ lệ tiết kiệm"] --> D1["Dashboard 01:<br/>Tổng quan Dòng tiền"]
    Q2["Câu 2: Cơ cấu chi tiêu<br/>& Vượt ngân sách"] --> D1
    Q2 --> D2["Dashboard 02:<br/>Hành vi Chi tiêu"]
    Q3["Câu 3: Thói quen khung giờ,<br/>ngày & kênh tài khoản"] --> D2
    Q4["Câu 4: Phát hiện giao dịch<br/>bất thường (AI Anomaly)"] --> D3["Dashboard 03:<br/>Dự báo & Cảnh báo AI"]
    Q5["Câu 5: Dự báo dòng tiền<br/>& Số dư tháng tới (AI Forecast)"] --> D3
    Q5 --> D1
```

| Câu hỏi nghiệp vụ | Dashboard chính | Biểu đồ (Charts) trả lời trực tiếp | Virtual Dataset / View nguồn | Chỉ số (Metrics) cốt lõi |
| :--- | :--- | :--- | :--- | :--- |
| **Câu 1: Tình hình dòng tiền** | `01. Tổng quan Dòng tiền` | 3 thẻ KPI (Thu, Chi, Tỷ lệ tiết kiệm), Biểu đồ cột Thu–Chi–Tiết kiệm tháng, Biểu đồ đường Dòng tiền ròng lũy kế ngày | `ds_cashflow_monthly` (`vw_monthly_savings_rate`), `ds_cashflow_daily` (`vw_bi_cashflow_daily`), `vw_burn_rate_gauge` | `total_income`, `total_expense`, `net_cashflow`, `net_savings_rate_pct` |
| **Câu 2: Cơ cấu chi tiêu** | `01. Tổng quan Dòng tiền` & `02. Hành vi Chi tiêu` | Donut Tỷ trọng danh mục, Sankey Luồng tiền, Gauge Tốc độ đốt ngân sách, Bảng Giám sát vượt trần ngân sách | `ds_category_budget_share` (`vw_category_budget_monitoring`, `vw_bi_category_spending`), `vw_cashflow_sankey` | `category_spending_share_pct`, `budget_utilization_pct`, `over_budget_amount`, `over_budget_pct` |
| **Câu 3: Thói quen & Hành vi** | `02. Hành vi Chi tiêu` | Heatmap Khung giờ × Thứ trong tuần, Donut Nguồn tiền/Ví, Bảng Top Merchants, Bảng Giao dịch sạch Drill-down | `ds_spending_heatmap_behavior` (`vw_spending_heatmap`), `ds_transactions_enriched` (`vw_clean_transactions`) | `SUM(total_spending)`, `COUNT(transaction_id)`, `AVG(abs_amount)` theo `day_label`, `hour_label`, `account_name`, `merchant_name` |
| **Câu 4: Phát hiện bất thường** | `03. Dự báo & Cảnh báo AI` | KPI Số giao dịch bất thường, Biểu đồ xu hướng Tỷ lệ bất thường theo ngày, Bảng Danh sách giao dịch bất thường | `ds_anomaly_monitoring` (`vw_anomaly_feed`, `vw_bi_anomaly_rate`) | `anomaly_transaction_count`, `anomaly_rate_pct`, `anomaly_score`, `anomaly_severity` |
| **Câu 5: Dự báo tương lai** | `03. Dự báo & Cảnh báo AI` & `01. Tổng quan Dòng tiền` | Biểu đồ đường Thực tế vs Dự báo AI 30 ngày (+ CI 95%), KPI Dự báo 30 ngày, KPI Số dư cuối tháng dự kiến, Gauge Burn-rate | `ds_actual_vs_ai_forecast` (`vw_ai_forecast_combined`, `vw_bi_forecast_variance`), `ds_burn_rate_eom_projection` (`vw_burn_rate_gauge`) | `total_30d_forecast`, `projected_eom_balance`, `daily_burn_rate`, `forecast_error_pct`, `forecast_mape_pct` |

---

## 2. Phân Tích Chi Tiết 5 Câu Hỏi Nghiệp Vụ

---

### Câu 1 (Tình hình dòng tiền): Thu nhập, chi tiêu và dòng tiền ròng biến động như thế nào qua các kỳ? Tỷ lệ tiết kiệm có đạt mục tiêu an toàn không?

#### 1.1. Biểu đồ & Chỉ số trả lời
- **Dashboard:** `01. Tổng quan Dòng tiền (cashflow-overview)` — [01_cashflow_overview.yaml](file:///d:/HTKDTM/project-htkdtm/nhom13-65httt/src/superset/dashboards/01_cashflow_overview.yaml).
- **Biểu đồ sử dụng:**
  1. `KPI: Tổng Thu Nhập Tháng Hiện Tại (VND)`, `KPI: Tổng Chi Tiêu Tháng Hiện Tại (VND)`, `KPI: Tỷ Lệ Tiết Kiệm Ròng Tháng (%)`.
  2. `Thu Nhập vs Chi Tiêu & Tiết Kiệm Ròng Theo Tháng` (`echarts_timeseries_bar` trên `vw_monthly_savings_rate`).
  3. `Biến Động Dòng Tiền Ròng & Tích Lũy Theo Ngày` (`echarts_timeseries_line` trên `vw_bi_cashflow_daily`).
- **Chỉ số cốt lõi:** `total_income`, `total_expense`, `net_cashflow`, `net_savings_rate_pct` (đã loại trừ 100% giao dịch chuyển tiền nội bộ `is_internal_transfer = FALSE` và áp dụng quy tắc Ratio of Sums).

#### 1.2. Cách đọc biểu đồ
- Quan sát **3 cột song song mỗi tháng** trên biểu đồ Bar (Thu nhập thực – Chi tiêu thực – Tiết kiệm ròng): nếu cột `Chi tiêu thực` cao hơn `Thu nhập thực`, cột `Tiết kiệm ròng` tụt xuống dưới trục `0` (thâm hụt dòng tiền).
- Đối chiếu thẻ KPI `Tỷ lệ tiết kiệm ròng (%)` với **ngưỡng an toàn $\ge 20\%$** theo quy tắc tài chính cá nhân `50/30/20` (50% Thiết yếu – 30% Linh hoạt – 20% Tiết kiệm/Đầu tư).
- Theo dõi đường `cumulative_net_cashflow` trên biểu đồ ngày để biết xu hướng tích lũy tài sản đang đi lên đều hay bị gãy khúc vào giữa/cuối tháng.

#### 1.3. Minh họa phân tích từ bộ dữ liệu kiểm thử (`06/2026` → `11/2026`)
| Kỳ báo cáo | Tổng thu (VND) | Tổng chi (VND) | Dòng tiền ròng (VND) | Tỷ lệ tiết kiệm (%) | Đánh giá so với mục tiêu $\ge 20\%$ |
| :---: | ---: | ---: | ---: | ---: | :--- |
| `2026-06` | `21,885,000` | `15,880,000` | `+6,005,000` | `27.44%` | Đạt chuẩn an toàn |
| `2026-07` | `21,540,000` | `13,279,000` | `+8,261,000` | `38.35%` | Tốt (thặng dư cao) |
| `2026-08` | `23,310,000` | `15,090,000` | `+8,220,000` | `35.26%` | Tốt (thặng dư cao) |
| `2026-09` | `21,750,000` | `15,545,000` | `+6,205,000` | `28.53%` | Đạt chuẩn an toàn |
| `2026-10` | `23,590,000` | `21,684,000` | `+1,906,000` | `8.08%` | Cảnh báo (dưới ngưỡng 20%) |
| `2026-11` | `23,275,000` | `30,564,000` | `-7,289,000` | `-31.32%` | Báo động (thâm hụt dòng tiền) |
| **Tổng 6 tháng** | **`135,350,000`** | **`112,042,000`** | **`+23,308,000`** | **`17.22%`** | **Chưa đạt chuẩn 20% do T10–T11** |

#### 1.4. Giá trị hỗ trợ ra quyết định
- Nhận diện ngay thời điểm dòng tiền chuyển trạng thái từ **thặng dư bền vững** (T6–T9) sang **xói mòn tiết kiệm** (T10) và **thâm hụt thực sự** (T11) dù thu nhập hàng tháng vẫn tăng nhẹ (`18,5tr` → `19,5tr`).
- Giúp người dùng chốt hành động tức thời: giữ nguyên trích tự động quỹ tiết kiệm vào ngày mùng 6 ngay sau khi nhận lương (trả cho bản thân trước) và khóa hạn mức chi tiêu không thiết yếu để kéo tỷ lệ tiết kiệm lũy kế trở lại trên `20%`.

---

### Câu 2 (Cơ cấu chi tiêu): Danh mục nào đang chiếm tỷ trọng chi tiêu lớn nhất và đâu là các khoản chi có thể cắt giảm?

#### 2.1. Biểu đồ & Chỉ số trả lời
- **Dashboard:** `01. Tổng quan Dòng tiền` và `02. Phân tích Hành vi Chi tiêu` — [01_cashflow_overview.yaml](file:///d:/HTKDTM/project-htkdtm/nhom13-65httt/src/superset/dashboards/01_cashflow_overview.yaml), [02_spending_behavior.yaml](file:///d:/HTKDTM/project-htkdtm/nhom13-65httt/src/superset/dashboards/02_spending_behavior.yaml).
- **Biểu đồ sử dụng:**
  1. `Tỷ Trọng Chi Tiêu Theo Danh Mục (Donut Chart)` (`pie` trên `vw_clean_transactions`).
  2. `Sankey: Luồng Di Chuyển Dòng Tiền (Thu Nhập → Quỹ Chi → Danh Mục)` (`sankey_v2` trên `vw_cashflow_sankey`).
  3. `Tốc Độ Đốt Ngân Sách Tháng Hiện Tại (%)` (`gauge_chart` với dải màu `0–80–100–150%`).
  4. `Giám Sát Ngân Sách Vượt Trần Theo Danh Mục` (`table` trên `vw_category_budget_monitoring` sắp giảm dần theo `over_budget_pct`).
- **Chỉ số cốt lõi:** `category_spending_share_pct`, `budget_utilization_pct`, `over_budget_amount`, `over_budget_pct`, `budget_status`.

#### 2.2. Cách đọc biểu đồ
- Nhìn **Sankey Diagram** từ trái sang phải để thấy luồng tiền phân nhánh từ `Tổng Thu Nhập` $\rightarrow$ 3 nhóm cha (`Thiết yếu`, `Linh hoạt`, `Tiết kiệm / Đầu tư`) $\rightarrow$ từng danh mục con; độ dày của dải băng tỷ lệ thuận với số tiền chi.
- Nhìn **Donut Chart** để xác định Top 3 danh mục chiếm tỷ trọng lớn nhất; tách biệt đâu là chi **cố định bắt buộc** (tiền nhà, điện nước) và đâu là chi **linh hoạt có thể cắt giảm** (mua sắm, tiệc tùng, du lịch, dịch vụ số).
- Nhìn **Bảng Giám Sát Ngân Sách**: lọc các dòng có `is_over_budget = TRUE` hoặc thanh màu đỏ ở cột `over_budget_pct` để biết chính xác danh mục nào đang "đốt" ngân sách vượt trần.

#### 2.3. Minh họa phân tích từ bộ dữ liệu kiểm thử
- **Cơ cấu toàn kỳ 6 tháng (`112,042,000 VND`):**
  1. `Mua sắm & Đồ dùng` (nhóm *Linh hoạt*): **`25,905,000 VND` (`23.12%`)** — chiếm tỷ trọng **lớn nhất**, thậm chí vượt cả tiền thuê nhà!
  2. `Tiền thuê nhà & Phòng trọ` (*Thiết yếu*): **`21,000,000 VND` (`18.74%`)**.
  3. `Quỹ tiết kiệm dự phòng` + `Chứng khoán & Tích lũy` (*Tiết kiệm/Đầu tư*): **`21,000,000 VND` (`18.74%`)**.
  4. `Gặp gỡ bạn bè & Tiệc tùng` (*Linh hoạt*): **`10,400,000 VND` (`9.28%`)**.
  5. `Ăn uống & Cà phê` (*Thiết yếu*): **`7,247,000 VND` (`6.47%`)**.
- **Điểm nóng vượt trần tháng 11/2026:** `Mua sắm & Đồ dùng` chi `11,055,000 VND` so với hạn mức `1,500,000 VND` (**vượt `+637.00%`**); `Dịch vụ số` chi `2,110,000 VND` / `400,000 VND` (**vượt `+427.50%`**); `Gặp gỡ bạn bè` chi `4,500,000 VND` / `1,200,000 VND` (**vượt `+275.00%`**) — kích hoạt trực tiếp `alert_category_over_budget`.

#### 2.4. Giá trị hỗ trợ ra quyết định
- Chỉ rõ ngay **3 nhóm cắt giảm hiệu quả nhất** không ảnh hưởng đến nhu cầu sống cơ bản:
  - Siết hạn mức săn sale ngày đôi & mua sắm bốc đồng (`Mua sắm & Đồ dùng` — tiềm năng tiết kiệm `3–5 triệu VND/tháng`).
  - Rà soát hủy các gói đăng ký định kỳ không dùng đến / tránh gia hạn tự động (`Dịch vụ số`).
  - Thiết lập cảnh báo sớm ở mốc `80%` ngân sách (`alert_category_budget_warning_80pct`) cho nhóm `Linh hoạt` thay vì chờ đến cuối tháng mới phát hiện vượt trần.

---

### Câu 3 (Thói quen & Hành vi): Người dùng thường phát sinh giao dịch nhiều nhất vào khung giờ nào, ngày nào trong tuần và qua kênh/tài khoản nào?

#### 3.1. Biểu đồ & Chỉ số trả lời
- **Dashboard:** `02. Phân tích Hành vi Chi tiêu (spending-behavior)` — [02_spending_behavior.yaml](file:///d:/HTKDTM/project-htkdtm/nhom13-65httt/src/superset/dashboards/02_spending_behavior.yaml).
- **Biểu đồ sử dụng:**
  1. `Heatmap: Mật Độ Chi Tiêu Theo Khung Giờ × Thứ Trong Tuần` (`heatmap_v2` trên `vw_spending_heatmap`, trục Y sắp chuẩn ISO `1. Thứ Hai` → `7. Chủ Nhật`, trục X `00h` → `23h`).
  2. `Phân Bổ Chi Tiêu Theo Nguồn Tiền / Ví Điện Tử` (`pie` Donut theo `account_name`).
  3. `Top Đơn Vị Thụ Hưởng (Merchants) Chi Tiêu Nhiều Nhất` (`table` tổng hợp Số giao dịch, Tổng chi, Trung bình/GD).
  4. `Bảng Chi Tiết Giao Dịch Sạch (Drill-down & Tìm Kiếm)` (`table` raw có tìm kiếm và lọc chéo).
- **Chỉ số cốt lõi:** `SUM(total_spending)`, `COUNT(transaction_id)`, `AVG(abs_amount)` phân lát theo `day_label`, `hour_label`, `time_slot`, `account_name`, `merchant_name`, `source_type`.

#### 3.2. Cách đọc biểu đồ
- Trên **Heatmap**: các ô đậm màu nhất biểu thị "giờ vàng chi tiêu". Đọc đồng thời theo chiều ngang (khung giờ nào đậm nhất) và chiều dọc (ngày trong tuần nào tập trung nhiều ô đậm — ngày thường hay Thứ 6/Thứ 7/Chủ Nhật).
- Trên **Donut Tài khoản/Ví**: quan sát tỷ trọng chi từ **Thẻ tín dụng** và **Ví điện tử** so với tài khoản thanh toán chính để phát hiện rủi ro "chi tiêu không cảm giác đau" (frictionless spending).
- Click trực tiếp vào 1 lát cắt trên Donut hoặc lọc qua **Native Filters** (`Danh mục`, `Tài khoản`) để **drill-down** xuống bảng Top Merchants và từng giao dịch gốc.

#### 3.3. Minh họa phân tích từ bộ dữ liệu kiểm thử
- **Theo khung giờ (`time_slot`):**
  - **Khung giờ `18h–23h (Buổi tối)`** có mật độ giao dịch dày đặc nhất: **`64/132` lượt chi (`48.5%` tần suất)**, tổng chi **`32,201,000 VND` (`28.74%`)** — tập trung vào ăn uống bạn bè, xem phim CGV và săn sale Shopee/Lazada/TikTok Shop lúc `20h–23h`.
  - **Khung giờ `00h–05h (Đêm muộn)`** dù chỉ có **`6` giao dịch** nhưng ngốn tới **`22,600,000 VND` (`20.17%` tổng chi)** — bình quân `~3.77 triệu/GD` do các đơn hàng khuya bất thường.
  - **Khung giờ `06h–11h (Buổi sáng)`** chiếm `40.91%` giá trị (`45,834,000 VND`, `38` lượt) chủ yếu là các khoản chi cố định định kỳ đầu tháng (tiền nhà, tiết kiệm, đầu tư) và cà phê sáng/đổ xăng.
- **Theo ngày trong tuần:** Thứ 7 có số lượt giao dịch cao nhất (**`23` lượt**), Chủ Nhật (`17.37%` tổng chi) và Thứ Năm (`17.88%` tổng chi — trùng các đợt sale ngày đôi & thanh toán hóa đơn).
- **Theo kênh/tài khoản:** `Vietcombank Digibank` đứng đầu (`37.24%` — tiền nhà, đầu tư, chuyển khoản), **`Thẻ Tín Dụng VIB`** đứng thứ 2 (**`27.56%`**, `30,875,000 VND`), nhóm **Ví điện tử** (`MoMo` `7.45%` + `ShopeePay` `6.95%` + `ZaloPay` `1.62%` = `16.02%`) chiếm đa số giao dịch vi mô hằng ngày, còn `Tiền mặt` chỉ chiếm `0.97%`.

#### 3.4. Giá trị hỗ trợ ra quyết định
- **Chặn "giờ vàng tiêu tiền theo cảm xúc":** Nhận diện rõ khung `20h–03h` là thời điểm dễ phát sinh mua sắm bốc đồng nhất $\rightarrow$ người dùng có thể áp dụng quy tắc "trì hoãn 24 giờ" (cho vào giỏ hàng, sáng hôm sau mới quyết định) và tắt thông báo flash sale ban đêm.
- **Kiểm soát thẻ tín dụng & ví điện tử:** Khi thấy thẻ tín dụng VIB chiếm gần `28%` tổng chi tiêu, người dùng đặt hạn mức giao dịch trực tuyến hàng ngày trên app ngân hàng và chỉ nạp ngân sách cố định vào ví MoMo/ShopeePay mỗi tuần.

---

### Câu 4 (Phát hiện bất thường): Có những giao dịch nào vượt ngưỡng chi tiêu thông thường hoặc có dấu hiệu bất thường cần lưu ý?

#### 4.1. Biểu đồ & Chỉ số trả lời
- **Dashboard:** `03. Dự báo & Cảnh báo AI (ai-forecast-anomalies)` — [03_ai_forecast_anomalies.yaml](file:///d:/HTKDTM/project-htkdtm/nhom13-65httt/src/superset/dashboards/03_ai_forecast_anomalies.yaml).
- **Biểu đồ sử dụng:**
  1. `KPI: Giao Dịch Bất Thường Cần Rà Soát` (`big_number_total` hiển thị `total_anomalies`).
  2. `Xu Hướng Tỷ Lệ Giao Dịch Bất Thường Theo Ngày (%)` (`echarts_timeseries_bar` trên `vw_bi_anomaly_rate`).
  3. `Danh Sách Giao Dịch Bất Thường AI Cảnh Báo` (`table` trên `vw_anomaly_feed` sắp giảm dần theo `anomaly_score`).
- **Chỉ số cốt lõi:** `anomaly_transaction_count`, `anomaly_rate_pct`, `anomaly_score` (`0.0 → 1.0`), phân mức `anomaly_severity` (`Cao >= 0.85`, `Trung bình 0.65–0.84`, `Thấp < 0.65`) và cảnh báo tự động `alert_ai_high_severity_anomaly`.

#### 4.2. Cách đọc biểu đồ
- Quan sát **KPI tổng số bất thường** và biểu đồ **Tỷ lệ bất thường theo ngày**: nếu tỷ lệ bất thường tuần vượt ngưỡng `5%`, cần rà soát ngay biến động bất thường trên các tài khoản.
- Trên **Bảng Anomaly Feed**: ưu tiên kiểm tra từ trên xuống dưới các dòng có `anomaly_score >= 0.85` (thanh cell bar dài nhất), đối chiếu đồng thời 4 trường: `hour` (giờ khuya bất thường?), `account_name` (thẻ tín dụng?), `amount` (vượt xa trung bình danh mục?) và `clean_description` (có bị trừ trùng / dịch vụ lạ?).

#### 4.3. Minh họa phân tích từ bộ dữ liệu kiểm thử
- Mô hình AI (`Isolation Forest + Z-Score > 2.5σ`) gắn cờ **`10/150` giao dịch sạch** (**tỷ lệ bất thường `6.67%`**), trong đó có **7 giao dịch mức độ Cao (`score >= 0.85`)**. Tiêu biểu:
  - `SEED26-ANOM-007` (`12/11/2026`, `02h`, Thẻ VIB): **Shopee `5,800,000 VND`** (`score = 0.9740`) — chi tiêu giá trị rất lớn lúc 2 giờ sáng.
  - `SEED26-ANOM-005` (`12/10/2026`, `03h`, Thẻ VIB): **Lazada `5,200,000 VND`** (`score = 0.9610`).
  - `SEED26-ANOM-010` (`29/11/2026`, `02h`, VCB): **Chuyển khoản đêm khuya `2,950,000 VND`** (`score = 0.9510`).
  - `SEED26-ANOM-008` (`19/11/2026`, `01h`, Thẻ VIB): **Nghi vấn trừ trùng phí cloud `1,850,000 VND`** (`score = 0.9280`).

#### 4.4. Giá trị hỗ trợ ra quyết định
- **Phát hiện sớm rò rỉ tài chính & gian lận thẻ:** Kịp thời phát hiện các giao dịch trừ trùng (`double billing`), phí gia hạn ngầm lúc nửa đêm hoặc giao dịch thẻ tín dụng không nhận diện được để yêu cầu tra soát/khóa thẻ ngay trong thời hạn khiếu nại của ngân hàng.
- **Lưu ý diễn giải BI:** Cờ `is_anomaly = TRUE` là **tín hiệu ưu tiên rà soát** dựa trên độ lệch thống kê, không phải kết luận gian lận tuyệt đối (ví dụ khoản viện phí khẩn cấp `3,450,000 VND` cũng là bất thường hợp lệ về mặt thống kê).

---

### Câu 5 (Dự báo tương lai): Xu hướng dòng tiền và số dư dự kiến trong tháng tới ra sao dựa trên mô hình dự báo AI?

#### 5.1. Biểu đồ & Chỉ số trả lời
- **Dashboard:** `03. Dự báo & Cảnh báo AI (ai-forecast-anomalies)` và `01. Tổng quan Dòng tiền (cashflow-overview)`.
- **Biểu đồ sử dụng:**
  1. `Dự Báo Chi Tiêu 30 Ngày Tới Kèm Khoảng Tin Cậy 95% (SARIMAX/ARIMA)` (`echarts_timeseries_line` trên `vw_ai_forecast_combined` / `ds_actual_vs_ai_forecast`).
  2. `KPI: Tổng Chi Tiêu Dự Báo 30 Ngày Tới (VND)` & `KPI: Dự Phóng Số Dư Cuối Tháng (VND)` (`vw_burn_rate_gauge`).
  3. `Tốc Độ Đốt Ngân Sách Tháng Hiện Tại (%)` (`gauge_chart`).
- **Chỉ số cốt lõi:** `total_30d_forecast`, `daily_burn_rate`, `projected_eom_balance`, `actual_vs_forecast_variance`, `forecast_error_pct`, `forecast_mape_pct` (KPI đề cương $\le 15\%$), `forecast_ci_coverage_pct` và cảnh báo `alert_total_burn_rate_critical`, `alert_ai_forecast_mape_drift`.

#### 5.2. Cách đọc biểu đồ
- Trên biểu đồ **Time-Series 4 đường**:
  - Giai đoạn quá khứ & đối chiếu: so sánh đường `Chi tiêu thực tế` với đường `Dự báo AI` để đánh giá độ bám sát của mô hình. Nếu chi thực tế liên tục vượt lên trên `Cận trên 95%` (`upper_bound`), nghĩa là người dùng đang chi tiêu lệch khỏi quy luật bình thường.
  - Giai đoạn 30 ngày tương lai: quan sát các **đỉnh dự báo** (ngày trả tiền nhà đầu tháng, cuối tuần, ngày sale đôi/lễ Tết) và bề rộng của dải tin cậy 95% (`upper_bound - lower_bound`).
- Trên **KPI Dự phóng số dư cuối tháng** & **Gauge Burn-rate**: nếu số dư dự phóng âm (`< 0 VND`) hoặc kim đồng hồ vượt vùng đỏ (`>= 90%–100%`), hệ thống phát tín hiệu cần thắt chặt chi tiêu ngay trước khi hết tháng.

#### 5.3. Minh họa phân tích từ bộ dữ liệu kiểm thử (`16/11/2026` → `30/12/2026`)
- **Đánh giá độ tin cậy mô hình (15 ngày đối chiếu `16/11–30/11`):** Trên 12 ngày chi tiêu bình thường (không có giao dịch đột biến), mô hình `SARIMAX_Prophet_v1.0` đạt sai số **MAPE = `6.70%`** (vượt xa yêu cầu KPI $\le 15\%$). Khi có 3 ngày phát sinh spike bất thường (`19/11`, `24/11`, `29/11`), MAPE tăng lên `22.78%` — minh họa trực quan cách cảnh báo `alert_ai_forecast_mape_drift` phát hiện độ lệch bất thường.
- **Dự báo 30 ngày tháng `12/2026` (`01/12` → `30/12`):**
  - Tổng chi tiêu dự báo 30 ngày tới: **`17,185,000 VND`** (khoảng tin cậy 95%: `13.97 – 20.40 triệu VND`).
  - Các đỉnh chi tiêu dự báo rõ rệt: `01/12` (`3.85tr` — tiền thuê nhà), `10/12` (`820k` — hóa đơn điện nước), `12/12` (`950k` — sale 12/12), và `24–25/12` (`680k–720k` — dịp Giáng Sinh).
  - **Dự phóng dòng tiền tháng 12/2026:** Với thu nhập kỳ vọng ổn định khoảng `23.0 – 23.5 triệu VND`, nếu kiểm soát tốt không lặp lại các khoản mua sắm đột biến như tháng 11, dòng tiền ròng cuối tháng 12 dự kiến phục hồi về mức dương **`+5.8 – +6.3 triệu VND`** (tỷ lệ tiết kiệm trở lại vùng an toàn `~25%`).

#### 5.4. Giá trị hỗ trợ ra quyết định
- Chuyển từ quản lý tài chính **bị động (nhìn lại quá khứ)** sang **chủ động phòng ngừa (nhìn trước 30 ngày)**: người dùng biết trước chính xác những ngày sắp tới có áp lực chi cao (`01/12`, `10/12`, `12/12`, `24–25/12`) để giữ sẵn thanh khoản trên tài khoản chính và đặt trần chi tiêu mua sắm từ đầu tháng.
- *(Lưu ý phạm vi dữ liệu)*: Chỉ số `projected_eom_balance` phản ánh **dòng tiền ròng dự phóng cuối tháng** từ dữ liệu thu–chi đã thu thập kết hợp dự báo AI, không thay thế số dư sổ phụ tài khoản ngân hàng thực tế.

---

## 3. Tóm Tắt Chuỗi Giá Trị Ra Quyết Định Cho Người Dùng Cá Nhân

| Tầng BI | Câu hỏi giải quyết | Hành động cụ thể người dùng thực hiện được ngay |
| :--- | :--- | :--- |
| **Theo dõi sức khỏe dòng tiền** | Câu 1 & Câu 2 | Giữ tỷ lệ tiết kiệm $\ge 20\%$; cắt giảm ngay các danh mục nhóm *Linh hoạt* đang vượt hạn mức (`Mua sắm`, `Tiệc tùng`, `Dịch vụ số`). |
| **Điều chỉnh hành vi chi tiêu** | Câu 3 | Chặn mua sắm cảm tính khung giờ `20h–03h`; kiểm soát tỷ trọng chi qua Thẻ tín dụng và giới hạn nạp ví điện tử theo tuần. |
| **Phòng ngừa rủi ro & Kế hoạch** | Câu 4 & Câu 5 | Rà soát tức thì các giao dịch bất thường mức Cao (`score >= 0.85`) để chống trừ trùng/gian lận; chủ động phân bổ dòng tiền trước 30 ngày theo các đỉnh dự báo AI. |
