# Dàn Ý Slide Thuyết Trình & Kịch Bản Demo Trực Tiếp (Phân Hệ BI & Apache Superset)

> **Học phần:** Hệ thống Kinh doanh Thông minh (HTKDTM)  
> **Đề tài:** Hệ thống Quản lý Tài chính Cá nhân Thông minh tích hợp thu thập dữ liệu tự động, AI phân loại và dự báo, trực quan hóa bằng Apache Superset  
> **Nhóm thực hiện:** `nhom13-65httt` — **GVHD:** ThS. Đỗ Oanh Cường  
> **Người trình bày (Phần BI & Trực quan hóa):** Nguyễn Thị Khanh (MSV: `2351160531`, Lớp: `65HTTT`)  
> **Thời lượng dự kiến:** **10–12 phút** *(5–6 phút trình bày Slide + 5–6 phút Demo trực tiếp trên Apache Superset & React Portal)*  
> **Tài liệu nguồn tổng hợp:** [superset_connection_guide.md](file:///d:/HTKDTM/project-htkdtm/nhom13-65httt/docs/superset_connection_guide.md) · [bi_metrics_specification.md](file:///d:/HTKDTM/project-htkdtm/nhom13-65httt/docs/bi_metrics_specification.md) · [business_questions_analysis.md](file:///d:/HTKDTM/project-htkdtm/nhom13-65httt/docs/business_questions_analysis.md) · [qa_testing_checklist.md](file:///d:/HTKDTM/project-htkdtm/nhom13-65httt/docs/qa_testing_checklist.md) · [alerts_config.yaml](file:///d:/HTKDTM/project-htkdtm/nhom13-65httt/src/superset/alerts_config.yaml)

---

# PHẦN 1: CẤU TRÚC SLIDE THUYẾT TRÌNH (PHẦN BI & TRỰC QUAN HÓA)

### Bảng phân bổ thời lượng 10 Slides

| Slide | Chủ đề chính | Thời lượng |
| :---: | :--- | :---: |
| **01** | Mở đầu phân hệ BI & Vai trò Apache Superset trong kiến trúc 5 tầng | 0:30 |
| **02** | Kết nối PostgreSQL Star Schema ↔ Apache Superset & Bảo mật Multi-Tenant RLS | 0:40 |
| **03** | Thiết kế Tầng Ngữ nghĩa: 8 Virtual Datasets, 10 Calculated Columns & 16 Metrics | 0:45 |
| **04** | Tổng thể 3 Dashboard BI ánh xạ 5 Câu hỏi Nghiệp vụ | 0:30 |
| **05** | Dashboard 01 — Tình hình Dòng tiền & Tỷ lệ Tiết kiệm ròng (Câu hỏi 1) | 0:45 |
| **06** | Dashboard 01 & 02 — Cơ cấu Chi tiêu, Sankey & Vượt trần Ngân sách (Câu hỏi 2) | 0:45 |
| **07** | Dashboard 02 — Hành vi Chi tiêu theo Heatmap & Kênh tài khoản (Câu hỏi 3) | 0:45 |
| **08** | Dashboard 03 — Phát hiện Giao dịch Bất thường AI & Quy tắc Cảnh báo (Câu hỏi 4) | 0:45 |
| **09** | Dashboard 03 — Dự báo Chi tiêu 30 Ngày (CI 95%) & Dự phóng Số dư (Câu hỏi 5) | 0:45 |
| **10** | Kết quả Kiểm thử End-to-End (QA) & Chuyển tiếp sang Demo trực tiếp | 0:30 |

---

### Slide 01 — Mở Đầu Phân Hệ BI & Trực Quan Hóa Dữ Liệu
- **Tiêu đề slide:** *Phân Hệ Business Intelligence: Trực Quan Hóa Tài Chính Cá Nhân Với Apache Superset*
- **Ý chính trình bày:**
  - Vai trò của tầng BI trong kiến trúc 5 tầng: chuyển hóa dữ liệu Star Schema & kết quả AI thành **3 Dashboard tương tác** trả lời trực tiếp **5 câu hỏi nghiệp vụ cốt lõi**.
  - Lý do chọn **Apache Superset**: mã nguồn mở chuẩn doanh nghiệp, hỗ trợ trực tiếp PostgreSQL, biểu đồ chuyên sâu (Sankey, Heatmap, Gauge, Time-Series CI 95%), lọc chéo mượt mà (`<= 2 giây`) và hỗ trợ nhúng **Embedded SDK + Row-Level Security (RLS)**.
  - Phạm vi phụ trách: Kết nối DW $\rightarrow$ Tầng ngữ nghĩa (Datasets/Metrics) $\rightarrow$ 3 Dashboards & Alerts $\rightarrow$ Kiểm thử E2E & Demo.
- **Hình ảnh / Biểu đồ minh họa cần chụp:**
  - Sơ đồ kiến trúc luồng dữ liệu 5 tầng (làm nổi bật khối **Tầng 5: Apache Superset & React Portal**).

---

### Slide 02 — Kết Nối PostgreSQL Star Schema ↔ Apache Superset
- **Tiêu đề slide:** *Kiến Trúc Kết Nối Nội Bộ Docker & Bảo Mật Dữ Liệu Tầng BI*
- **Ý chính trình bày:**
  - Kết nối qua mạng nội bộ Docker (`htkdtm_network`) sử dụng DNS service `postgres_db:5432` và SQLAlchemy driver `postgresql+psycopg2` (cài sẵn `psycopg2-binary` trong `Dockerfile`).
  - **Không hardcode mật khẩu:** Toàn bộ thông số nạp từ biến môi trường (`.env` tạo từ `.env.example`), tự động hóa khởi tạo & kiểm thử bằng script `src/superset/init_connection.py`.
  - **Bảo mật 2 lớp:** Quyền chỉ đọc ở tầng BI (`allow_dml = False`, bật `expose_in_sqllab = True`) kết hợp **Guest Token + RLS (`WHERE user_id = <uid>`)** giúp người dùng đăng nhập 1 lần trên React Portal mà vẫn cô lập dữ liệu tuyệt đối.
- **Hình ảnh / Biểu đồ minh họa cần chụp:**
  - Ảnh chụp màn hình **Superset → Settings → Database Connections** hiển thị `Personal Finance DW (PostgreSQL)` kèm thông báo xanh `Connection looks good!`.
  - Ảnh chụp log terminal chạy `init_connection.py --check-only` xác nhận 5 bảng Star Schema & 12 Semantic Views (`RLS OK`, mật khẩu được che `***`).

---

### Slide 03 — Tầng Ngữ Nghĩa: Virtual Datasets & Core Metrics
- **Tiêu đề slide:** *Chuẩn Hóa Tầng Ngữ Nghĩa (Semantic Layer): 8 Virtual Datasets & 16 Core Metrics*
- **Ý chính trình bày:**
  - Xây dựng **12 Semantic Views** (`04_semantic_views.sql` + `metrics.sql`) và **8 Virtual Datasets SQL** (`datasets.sql`) truy vấn trực tiếp từ Star Schema (`fact_transactions`, `dim_date`, `dim_category`, `dim_account`, `dim_merchant`, `ai_spending_forecast`).
  - Chuẩn hóa **10 Calculated Columns** & **16 Core Metrics** trong `metrics_definition.yaml` và Từ điển dữ liệu `bi_metrics_specification.md`.
  - **3 quy tắc toàn vẹn tính toán BI:**
    1. Loại trừ chuyển khoản nội bộ (`is_internal_transfer = FALSE`).
    2. Bọc mẫu số bằng `NULLIF(..., 0)` chống lỗi chia cho 0 trên tài khoản mới.
    3. Áp dụng **Ratio of Sums** (không `SUM`/`AVG` phần trăm qua nhiều tháng).
- **Hình ảnh / Biểu đồ minh họa cần chụp:**
  - Sơ đồ luồng `Star Schema → Semantic Layer (user_id) → 3 Dashboards` (từ `bi_metrics_specification.md`).
  - Bảng tóm tắt 7 công thức chỉ số cốt lõi (Tổng thu, Tổng chi, Dòng tiền ròng, Tỷ lệ tiết kiệm, Tỷ trọng danh mục, MAPE/Chênh lệch dự báo, Tỷ lệ bất thường).

---

### Slide 04 — Bản Đồ 3 Dashboard Đáp Ứng 5 Câu Hỏi Nghiệp Vụ
- **Tiêu đề slide:** *Thiết Kế 3 Dashboard Chuyên Sâu Đáp Ứng Trọn Vẹn 5 Câu Hỏi Nghiệp Vụ*
- **Ý chính trình bày:**
  - **Dashboard 01 — Tổng quan Dòng tiền (9 Charts, 2 Native Filters):** Trả lời Câu 1 (Thu–Chi–Tiết kiệm ròng) & Câu 2 (Ngân sách vượt trần).
  - **Dashboard 02 — Phân tích Hành vi Chi tiêu (5 Charts, 3 Native Filters):** Trả lời Câu 2 (Cơ cấu danh mục) & Câu 3 (Khung giờ, ngày trong tuần, kênh tài khoản).
  - **Dashboard 03 — Dự báo & Cảnh báo AI (6 Charts, 3 Native Filters):** Trả lời Câu 4 (Phát hiện bất thường AI) & Câu 5 (Dự báo chi tiêu 30 ngày & dự phóng số dư).
  - Toàn bộ cấu hình xuất sạch dạng Portable YAML (`src/superset/dashboards/*.yaml`) + script `import_dashboards.py` giúp thành viên khác import chỉ bằng 1 lệnh.
- **Hình ảnh / Biểu đồ minh họa cần chụp:**
  - Khung ghép 3 ảnh thu nhỏ (thumbnails) của 3 Dashboard nối mũi tên tới 5 câu hỏi nghiệp vụ.

---

### Slide 05 — Dashboard 01: Tình Hình Dòng Tiền & Tỷ Lệ Tiết Kiệm (Câu Hỏi 1)
- **Tiêu đề slide:** *Câu Hỏi 1: Biến Động Dòng Tiền & Mức Độ An Toàn Tỷ Lệ Tiết Kiệm*
- **Ý chính trình bày:**
  - Bộ 4 thẻ KPI tổng quan kết hợp biểu đồ cột **Thu nhập thực – Chi tiêu thực – Tiết kiệm ròng theo tháng** và đường **Dòng tiền ròng lũy kế theo ngày**.
  - **Phát hiện từ dữ liệu kiểm thử 6 tháng (`06–11/2026`):** Tổng thu `135,35tr`, Tổng chi `112,04tr`, Dòng tiền ròng `+23,31tr`, Tỷ lệ tiết kiệm ròng **`17,22%`**.
  - Cảnh báo trực quan: T6–T9 giữ vững chuẩn an toàn `27%–38% (> 20%)`, nhưng T10 tụt còn `8,08%` và T11 thâm hụt `-7,29tr` (`-31,32%`) do mua sắm tăng đột biến.
- **Hình ảnh / Biểu đồ minh họa cần chụp:**
  - Ảnh chụp nửa trên **Dashboard 01 (`cashflow-overview`)**: hàng 4 thẻ KPI + Gauge Burn-rate + biểu đồ cột Thu–Chi–Tiết kiệm theo tháng.

---

### Slide 06 — Cơ Cấu Chi Tiêu, Sankey & Giám Sát Ngân Sách (Câu Hỏi 2)
- **Tiêu đề slide:** *Câu Hỏi 2: Cơ Cấu Chi Tiêu & Điểm Nóng Vượt Trần Ngân Sách*
- **Ý chính trình bày:**
  - **Sankey Diagram** minh họa trực tiếp đường đi dòng tiền từ `Tổng Thu Nhập` $\rightarrow$ 3 quỹ (`Thiết yếu`, `Linh hoạt`, `Tiết kiệm/Đầu tư`) $\rightarrow$ từng danh mục con.
  - **Donut tỷ trọng & Bảng giám sát vượt trần:** `Mua sắm & Đồ dùng` chiếm tỷ trọng cao nhất (`23,12%`, vượt cả `Tiền thuê nhà` `18,74%`); riêng T11 vượt hạn mức `+637%`, `Dịch vụ số` vượt `+427,5%`, `Tiệc tùng` vượt `+275%`.
  - **Hành động hỗ trợ ra quyết định:** Khoanh vùng ngay nhóm *Linh hoạt (Wants)* để cắt giảm `3–5 triệu/tháng` mà không ảnh hưởng sinh hoạt thiết yếu.
- **Hình ảnh / Biểu đồ minh họa cần chụp:**
  - Ảnh chụp **Sankey Diagram** + **Bảng Giám sát Ngân sách Vượt trần** trên Dashboard 01 (khoanh đỏ các dòng `is_over_budget = true`).
  - Ảnh chụp **Donut Tỷ trọng Chi tiêu theo Danh mục** trên Dashboard 02.

---

### Slide 07 — Dashboard 02: Thói Quen & Hành Vi Chi Tiêu (Câu Hỏi 3)
- **Tiêu đề slide:** *Câu Hỏi 3: Nhận Diện "Giờ Vàng Chi Tiêu" Qua Heatmap & Kênh Tài Khoản*
- **Ý chính trình bày:**
  - **Heatmap Khung giờ (`00h–23h`) × Thứ trong tuần (`1. Thứ Hai → 7. Chủ Nhật`):** Chuẩn hóa thứ tự ISO bằng cột `day_label`, dễ dàng phát hiện mật độ giao dịch dày đặc nhất vào **buổi tối `18h–23h`** (`48,5%` số lượt chi) và giá trị đột biến vào **đêm khuya `00h–05h`** (chỉ 6 GD nhưng chiếm `20,17%` tổng chi).
  - **Phân bổ kênh tài khoản:** `Vietcombank` (`37,24%`), **`Thẻ tín dụng VIB` (`27,56%`)**, nhóm Ví điện tử `MoMo/ShopeePay/ZaloPay` (`16,02%`), Tiền mặt chỉ còn `0,97%`.
  - **Top Merchants & Drill-down:** Lọc chéo trực tiếp để truy vết từng giao dịch theo đối tác (Shopee, Highlands, WinMart...).
- **Hình ảnh / Biểu đồ minh họa cần chụp:**
  - Ảnh chụp toàn cảnh **Heatmap** (`1. Thứ Hai → 7. Chủ Nhật` rõ nét tiếng Việt) + **Donut Nguồn tiền/Ví** + **Bảng Top Merchants** trên Dashboard 02.

---

### Slide 08 — Dashboard 03: Phát Hiện Bất Thường AI & Hệ Thống Cảnh Báo (Câu Hỏi 4)
- **Tiêu đề slide:** *Câu Hỏi 4: Cảnh Báo Giao Dịch Bất Thường (AI Anomaly) & Alerts Vượt Ngân Sách*
- **Ý chính trình bày:**
  - Tích hợp kết quả `Isolation Forest + Z-Score (> 2.5σ)` lên Dashboard 03: **KPI tổng số bất thường** (`10/150` GD = **`6,67%`**), biểu đồ **Tỷ lệ bất thường ngày** và **Bảng Anomaly Feed** sắp giảm dần theo `anomaly_score`.
  - Phát hiện nổi bật các khoản bất thường mức Cao (`score >= 0.85`): đơn Shopee `5,8tr` lúc `02h` sáng (`0.9740`), nghi vấn trừ trùng cloud `1,85tr` lúc `01h40` (`0.9280`).
  - **Cấu hình 5 Alerts + 1 Weekly Report (`alerts_config.yaml`):** Tự động cảnh báo vượt trần `> 100%`, cảnh báo sớm `80%`, burn-rate `>= 90%`, bất thường AI mức Cao và MAPE drift `> 15%`.
- **Hình ảnh / Biểu đồ minh họa cần chụp:**
  - Ảnh chụp **Bảng Danh sách Giao dịch Bất thường AI** (có thanh `anomaly_score`) + sơ đồ tóm tắt 5 quy tắc cảnh báo từ `alerts_config.yaml`.

---

### Slide 09 — Dashboard 03: Dự Báo Chi Tiêu 30 Ngày & Dự Phóng Số Dư (Câu Hỏi 5)
- **Tiêu đề slide:** *Câu Hỏi 5: Dự Báo Chuỗi Thời Gian 30 Ngày (CI 95%) & Dự Phóng Số Dư*
- **Ý chính trình bày:**
  - Biểu đồ 4 đường kết hợp **Chi tiêu thực tế** vs **Dự báo AI (`SARIMAX_Prophet_v1.0`)** kèm dải tin cậy 95% (`lower_bound`, `upper_bound`).
  - **Độ chính xác mô hình:** Trên 12 ngày đối chiếu bình thường (`16/11–30/11`), sai số **MAPE = `6,70%`** (đạt tốt KPI đề cương $\le 15\%$).
  - **Dự phóng tháng 12/2026:** Tổng chi dự báo 30 ngày **`17,185,000 VND`**, định vị trước các đỉnh chi (`01/12` tiền nhà, `10/12` hóa đơn, `12/12` sale đôi, `24–25/12` Giáng Sinh); nếu kiểm soát không mua sắm đột biến, số dư ròng cuối T12 phục hồi về **`+5,8 – +6,3 triệu VND`**.
- **Hình ảnh / Biểu đồ minh họa cần chụp:**
  - Ảnh chụp biểu đồ **Dự Báo Chi Tiêu 30 Ngày Tới Kèm Khoảng Tin Cậy 95%** + 3 thẻ KPI đầu Dashboard 03.

---

### Slide 10 — Kiểm Thử Toàn Trình (QA) & Sẵn Sàng Live Demo
- **Tiêu đề slide:** *Kết Quả Kiểm Thử End-To-End (21 Test Cases) & Kịch Bản Demo Trực Tiếp*
- **Ý chính trình bày:**
  - Hoàn tất kiểm thử toàn trình theo [qa_testing_checklist.md](file:///d:/HTKDTM/project-htkdtm/nhom13-65httt/docs/qa_testing_checklist.md):
    - **Kết nối & Bảo mật (5 TC):** 100% kết nối mạng nội bộ Docker, không lộ mật khẩu, khóa DML.
    - **Metrics & Datasets (7 TC):** Khớp tuyệt đối số liệu `seed_facts_ai.sql`, loại trừ chuyển nội bộ, an toàn `NULLIF`.
    - **Dashboards, Live Refresh & RLS (5 TC):** Phản hồi `<= 2 giây`, cô lập `user_id` đa người dùng, cập nhật ngay khi có giao dịch mới.
    - **Alerts (4 TC):** Kích hoạt chính xác các điều kiện vượt trần & bất thường.
  - Chuyển sang phần **Demo trực tiếp** trên hệ thống đang chạy (Apache Superset & React Portal).
- **Hình ảnh / Biểu đồ minh họa cần chụp:**
  - Bảng tóm tắt trạng thái 4 nhóm kiểm thử (`21/21 Test Cases`) + hình minh họa giao diện React Portal nhúng trực tiếp Dashboard Superset không cần đăng nhập lại.

---

# PHẦN 2: KỊCH BẢN LỜI DẪN & THAO TÁC DEMO TRỰC TIẾP (LIVE DEMO SCRIPT)

## 1. Checklist Chuẩn Bị 5 Phút Trước Khi Bảo Vệ

1. Đảm bảo Docker Desktop đang chạy và cả 5 container đang `Up`/`healthy` (`docker compose ps`).
2. Chạy kiểm tra nhanh kết nối & dữ liệu trong terminal:
   ```powershell
   docker exec htkdtm_superset python /app/finance_bi/init_connection.py --check-only
   ```
3. Mở sẵn **3 tab trình duyệt** (đã phóng to chữ rõ `100%–110%`, tắt thông báo máy tính):
   - **Tab 1:** Apache Superset (`http://localhost:8088`) — đã đăng nhập sẵn bằng tài khoản admin.
   - **Tab 2:** Superset **SQL Lab** (`http://localhost:8088/sqllab`) — dán sẵn 1 câu truy vấn kiểm chứng ngắn.
   - **Tab 3:** React Web Portal (`http://localhost:3000`) — mở sẵn trang đăng nhập (tài khoản demo `demo@finance.local` / `Demo@123`).

---

## 2. Kịch Bản Từng Bước Thao Tác Chuột & Lời Thuyết Trình

### Cảnh 1 (0:00 – 0:45): Chứng Minh Kết Nối PostgreSQL DW ↔ Apache Superset
- **Thao tác chuột trên màn hình:**
  1. Chuyển sang **Tab 1 (`http://localhost:8088`)**.
  2. Bấm biểu tượng **Settings** (góc trên bên phải) $\rightarrow$ chọn **Database Connections**.
  3. Chỉ chuột vào dòng **`Personal Finance DW (PostgreSQL)`** $\rightarrow$ bấm biểu tượng **Edit (bút chì)** $\rightarrow$ nhấn nút **Test Connection** để hiện thông báo xanh **`Connection looks good!`**, sau đó đóng cửa sổ.
  4. Chuyển nhanh sang **Settings / Datasets** để lướt qua danh sách **12 Semantic Datasets** (`vw_clean_transactions`, `vw_monthly_savings_rate`, ..., `vw_bi_anomaly_rate`).
- **Lời dẫn thuyết trình:**
  > *"Thưa thầy và hội đồng, sau đây em xin demo trực tiếp phân hệ BI trên Apache Superset. Trước tiên tại mục Database Connections, hệ thống kết nối tới PostgreSQL Data Warehouse thông qua mạng nội bộ Docker tại host `postgres_db:5432` bằng biến môi trường, không lưu cứng mật khẩu và khóa quyền DML chỉ cho phép đọc dữ liệu. Khi nhấn Test Connection, kết nối trả về thành công ngay lập tức. Dựa trên kho Star Schema, em đã đồng bộ 12 Semantic Datasets có sẵn cột `user_id` phục vụ cô lập đa người dùng và loại trừ toàn bộ giao dịch chuyển tiền nội bộ."*

---

### Cảnh 2 (0:45 – 2:00): Demo Dashboard 01 — Tổng Quan Dòng Tiền (Câu 1 & Câu 2)
- **Thao tác chuột trên màn hình:**
  1. Trên thanh menu chính, bấm **Dashboards** $\rightarrow$ mở **`01. Tổng quan Dòng tiền (Cashflow Overview)`**.
  2. Di chuột lần lượt qua **4 thẻ KPI trên cùng** (Tổng thu, Tổng chi, Tỷ lệ tiết kiệm ròng, Dự kiến cuối tháng) và **đồng hồ Gauge Tốc độ đốt ngân sách**.
  3. Di chuột vào các cột tháng trên biểu đồ **`Thu Nhập vs Chi Tiêu & Tiết Kiệm Ròng Theo Tháng`** để hiện tooltip so sánh giữa các tháng ổn định (T6–T9) và tháng biến động mạnh (T11).
  4. Cuộn chuột xuống **Sankey Diagram**, di chuột vào nhánh `Tổng Thu Nhập` $\rightarrow$ `Linh hoạt` $\rightarrow$ `Mua sắm & Đồ dùng` để làm nổi bật đường đi dòng tiền.
  5. Cuộn xuống **Bảng Giám sát Ngân sách Vượt trần**, chỉ vào cột `over_budget_pct` và thanh màu đỏ báo vượt hạn mức.
- **Lời dẫn thuyết trình:**
  > *"Bước vào Dashboard 01 – Tổng quan Dòng tiền, ngay hàng đầu tiên người dùng nắm ngay 4 chỉ số sống còn: Tổng thu thực, Tổng chi thực, Tỷ lệ tiết kiệm ròng trả lời Câu hỏi 1 và Dự phóng số dư cuối tháng. Bên trái là đồng hồ Burn-rate cảnh báo tốc độ tiêu thụ ngân sách theo 3 vùng xanh–vàng–đỏ. Nhìn sang biểu đồ cột theo tháng, có thể thấy rất rõ giai đoạn đầu tỷ lệ tiết kiệm duy trì tốt trên ngưỡng an toàn 20%, nhưng tới tháng gần nhất chi tiêu tăng vọt khiến dòng tiền ròng bị kéo xuống. Để biết tiền đang chảy đi đâu, ta nhìn xuống sơ đồ Sankey: dòng tiền phân nhánh trực quan từ Thu nhập sang Thiết yếu, Linh hoạt và Tiết kiệm. Cuối cùng, bảng Giám sát Ngân sách lập tức chỉ mặt đặt tên các danh mục đang vượt trần ngân sách kèm phần trăm vượt để trả lời Câu hỏi 2 và làm đầu vào cho quy tắc cảnh báo tự động."*

---

### Cảnh 3 (2:00 – 3:15): Demo Dashboard 02 — Hành Vi Chi Tiêu & Lọc Chéo (Câu 2 & Câu 3)
- **Thao tác chuột trên màn hình:**
  1. Mở **`02. Phân tích Hành vi Chi tiêu (Spending Behavior)`**.
  2. Dừng ở biểu đồ đầu tiên **`Heatmap: Mật Độ Chi Tiêu Theo Khung Giờ × Thứ Trong Tuần`**:
     - Chỉ chuột dọc trục Y cho thấy thứ tự chuẩn **`1. Thứ Hai` $\rightarrow$ `7. Chủ Nhật`** và trục X **`00h` $\rightarrow$ `23h`**.
     - Rê chuột vào các ô màu đậm ở khung **`18h–23h`** (buổi tối cuối tuần) và ô **`01h–03h`** (đêm khuya).
  3. Cuộn xuống 2 biểu đồ **Donut** (`Tỷ trọng danh mục` & `Nguồn tiền/Ví`):
     - **Click chuột trực tiếp** vào 1 lát cắt trên Donut (ví dụ `Mua sắm & Đồ dùng` hoặc `Ăn uống & Cà phê`) để kích hoạt **Cross-filter (Lọc chéo)** — chờ 1 giây để biểu đồ **Top Merchants** và **Bảng Giao dịch sạch** bên dưới tự động lọc lại theo đúng danh mục vừa chọn.
     - Gõ từ khóa (ví dụ `Shopee` hoặc `Highlands`) vào ô **Search** trên **Bảng Chi Tiết Giao Dịch Sạch** để minh họa khả năng truy vết drill-down tới tận từng giao dịch gốc.
     - Bấm bỏ chọn lát cắt trên Donut để reset bộ lọc.
- **Lời dẫn thuyết trình:**
  > *"Chuyển sang Dashboard 02 – Phân tích Hành vi Chi tiêu để trả lời Câu hỏi 3. Biểu đồ Heatmap thể hiện mật độ chi tiêu theo từng khung giờ từ 00h đến 23h và đủ 7 ngày từ Thứ Hai đến Chủ Nhật. Qua các ô đậm màu, người dùng dễ dàng nhận ra 'giờ vàng tiêu tiền theo cảm xúc' tập trung mạnh vào buổi tối 18h–23h cuối tuần và một số khoản chi bất thường lúc rạng sáng. Nhìn xuống 2 biểu đồ Donut bên dưới, ngoài cơ cấu danh mục, người dùng còn thấy rõ tỷ trọng sử dụng từng ngân hàng, thẻ tín dụng và ví điện tử. Em xin thao tác lọc chéo trực tiếp: khi click vào một danh mục trên Donut, toàn bộ bảng Top đơn vị thụ hưởng và bảng giao dịch chi tiết bên dưới lập tức đồng bộ trong chưa đầy 2 giây, cho phép tìm kiếm và truy nguyên từng hóa đơn cụ thể."*

---

### Cảnh 4 (3:15 – 4:30): Demo Dashboard 03 — Dự Báo AI 30 Ngày & Cảnh Báo Bất Thường (Câu 4 & Câu 5)
- **Thao tác chuột trên màn hình:**
  1. Mở **`03. Dự báo & Cảnh báo AI (AI Forecast & Anomalies)`**.
  2. Chỉ chuột vào **3 thẻ KPI trên cùng**: `Tổng chi dự báo 30 ngày`, `Số giao dịch bất thường cần rà soát`, `Dự phóng số dư cuối tháng`.
  3. Di chuột dọc biểu đồ đường **`Dự Báo Chi Tiêu 30 Ngày Tới Kèm Khoảng Tin Cậy 95%`**:
     - Chỉ điểm chuyển tiếp giữa đường `Chi tiêu thực tế` và đường `Dự báo AI`.
     - Rê chuột vào vùng `Cận trên 95%` và `Cận dưới 95%` trên các ngày đỉnh chi tiêu (đầu tháng, cuối tuần).
  4. Cuộn xuống **Bảng `Danh Sách Giao Dịch Bất Thường AI Cảnh Báo`**:
     - Chỉ vào 2–3 dòng đầu bảng có thanh `anomaly_score` cao nhất (`>= 0.85`), đọc rõ ngày, giờ khuya, số tiền lớn và mô tả giao dịch.
- **Lời dẫn thuyết trình:**
  > *"Cuối cùng là Dashboard 03 – nơi hội tụ trực quan hóa với trí tuệ nhân tạo để trả lời Câu hỏi 4 và Câu hỏi 5. Biểu đồ chuỗi thời gian đặt đường chi tiêu thực tế cạnh đường dự báo 30 ngày của mô hình SARIMAX/Prophet cùng dải tin cậy 95%. Nhờ đó người dùng thấy trước các đỉnh chi tiêu vào đầu tháng, cuối tuần hay dịp lễ để chủ động giữ thanh khoản, đồng thời đối chiếu sai số dự báo MAPE đạt dưới ngưỡng 15%. Ở nửa dưới là bảng Giao dịch Bất thường do Isolation Forest và Z-Score đánh dấu, tự động sắp xếp theo điểm bất thường giảm dần. Những giao dịch điểm cao từ 0.85 trở lên — chẳng hạn đơn mua sắm giá trị lớn lúc 2 giờ sáng hay khoản nghi vấn trừ trùng phí dịch vụ — được đưa lên đầu bảng và gắn với cấu hình 5 quy tắc cảnh báo tự động trong `alerts_config.yaml` để người dùng kịp thời kiểm tra sao kê ngân hàng."*

---

### Cảnh 5 (4:30 – 5:15): Demo Trải Nghiệm Embedded BI + RLS Trên React Portal
- **Thao tác chuột trên màn hình:**
  1. Chuyển sang **Tab 3 (`http://localhost:3000`)**.
  2. Đăng nhập bằng tài khoản `demo@finance.local` / `Demo@123` $\rightarrow$ bấm vào mục **Dashboard BI**.
  3. Chuyển nhanh qua 3 tab Dashboard ngay trên Web Portal để chứng minh **không hề xuất hiện màn hình đăng nhập Superset** (nhờ Embedded SDK + Guest Token có gắn cứng điều kiện RLS `user_id`).
- **Lời dẫn thuyết trình:**
  > *"Điểm nâng cấp thực tiễn của nhóm là tích hợp trực tiếp 3 Dashboard Superset vào React Portal thông qua Embedded SDK và Guest Token. Như thầy thấy, người dùng chỉ cần đăng nhập một lần trên Web Portal là xem được ngay toàn bộ 3 Dashboard mà không phải đăng nhập lại Superset, đồng thời Backend tự động ép điều kiện Row-Level Security theo đúng `user_id` của phiên JWT nên dữ liệu giữa các tài khoản hoàn toàn tách biệt."*

---

### Cảnh 6 (5:15 – 5:45): Kết Luận & Chuyển Sang Phần Hỏi Đáp (Q&A)
- **Lời dẫn thuyết trình:**
  > *"Tóm lại, phân hệ BI với Apache Superset đã khép kín trọn vẹn luồng dữ liệu từ kho PostgreSQL Star Schema đến 3 Dashboard trực quan, giải đáp đầy đủ 5 câu hỏi nghiệp vụ tài chính cá nhân từ theo dõi dòng tiền, phát hiện hành vi chi tiêu, cảnh báo bất thường cho tới dự báo 30 ngày tới. Phần trình bày và demo của em xin kết thúc tại đây; em rất mong nhận được nhận xét và câu hỏi từ thầy và hội đồng ạ!"*

---

## 3. Phương Án Dự Phòng Sự Cố Khi Demo & Bộ Câu Hỏi Phản Biện (Q&A)

### 3.1. Phương án dự phòng (Contingency Plan)
| Tình huống bất ngờ | Cách xử lý nhanh trong 15 giây |
| :--- | :--- |
| Biểu đồ Superset đang cache dữ liệu cũ sau khi nạp giao dịch mới | Bấm nút **`⋮` (góc trên phải Dashboard) $\rightarrow$ Force refresh dashboard** hoặc nhấn `Ctrl + F5`. |
| Đường dự báo AI trên Dashboard 03 trống (chưa có dữ liệu `ai_spending_forecast`) | Chạy sẵn trước giờ bảo vệ tệp [seed_facts_ai.sql](file:///d:/HTKDTM/project-htkdtm/nhom13-65httt/src/database/seed_facts_ai.sql) hoặc gọi endpoint dự báo trên Swagger `:8000/docs`. |
| Container Superset khởi động chậm / máy chiếu mất mạng | Chuẩn bị sẵn bộ ảnh chụp màn hình độ phân giải cao của cả 3 Dashboard trong Slide 05–09 để thuyết trình liền mạch không bị gián đoạn. |

### 3.2. Các câu hỏi phản biện thường gặp & gợi ý trả lời nhanh
1. **Hỏi:** *Tại sao nhóm phải tạo tầng Semantic Views / Virtual Datasets thay vì kéo thẳng bảng `fact_transactions` lên Superset?*  
   **Đáp:** Tạo tầng ngữ nghĩa đảm bảo **Single Source of Truth**: mọi công thức lọc chuyển tiền nội bộ (`is_internal_transfer = FALSE`), quy đổi dấu chi tiêu (`ABS(amount)`), cột `user_id` phục vụ RLS và ghép dự báo AI chỉ định nghĩa một lần duy nhất ở SQL, tránh sai lệch số liệu giữa các biểu đồ và tối ưu tốc độ truy vấn dưới 2 giây.
2. **Hỏi:** *Khi lọc nhiều tháng cùng lúc, Tỷ lệ tiết kiệm ròng được tính như thế nào để không bị sai?*  
   **Đáp:** Hệ thống áp dụng quy tắc **Ratio of Sums** — lấy `(Tổng thu tất cả các tháng - Tổng chi tất cả các tháng) / NULLIF(Tổng thu, 0) × 100%`, tuyệt đối không lấy trung bình cộng (`AVG`) hay cộng dồn (`SUM`) các tỷ lệ phần trăm của từng tháng riêng lẻ.
3. **Hỏi:** *Nếu có 2 người dùng khác nhau cùng xem Dashboard, làm sao đảm bảo họ không thấy giao dịch của nhau?*  
   **Đáp:** 100% 12 Semantic Views đều mang cột `user_id`. Khi người dùng mở Dashboard trên React Portal, FastAPI Backend xác thực JWT, trích xuất `user_id` phía server và xin **Guest Token** từ Superset gắn cứng mệnh đề `rls: [{"clause": "user_id = <uid>"}]` cùng Role chỉ đọc `EmbeddedViewer`; client không thể sửa hay giả mạo `user_id`.
4. **Hỏi:** *Làm sao nhóm xử lý thứ tự các ngày trong tuần trên Heatmap Superset để hiển thị đúng Thứ Hai đến Chủ Nhật?*  
   **Đáp:** Vì `heatmap_v2` của Superset sắp trục Y theo thứ tự chữ cái (`alpha_asc`/`alpha_desc`) nên chuỗi tiếng Việt thuần sẽ bị xếp sai (`Chủ Nhật` đứng trước `Thứ Ba`, `Thứ Hai`). Nhóm đã bổ sung cột `day_label` có tiền tố số chuẩn ISO (`1. Thứ Hai` → `7. Chủ Nhật`) trong `vw_spending_heatmap` kết hợp `sort_y_axis = "alpha_desc"` để trục Y hiển thị chuẩn từ trên xuống dưới.
5. **Hỏi:** *Số dư cuối tháng dự kiến trên Dashboard có phải số dư tài khoản ngân hàng thực tế không?*  
   **Đáp:** Không ạ. Vì mô hình thu thập không xâm phạm không đọc trực tiếp số dư sổ phụ ngân hàng theo thời gian thực, chỉ số `projected_eom_balance` thể hiện **dòng tiền ròng dự phóng cuối tháng** (`Thu nhập thực lũy kế - Chi tiêu thực lũy kế - Dự báo AI các ngày còn lại`), giúp cảnh báo sớm nguy cơ chi vượt thu trong tháng.
