# Danh sách nhóm và phân chia nhiệm vụ
**Tên nhóm:** nhom13-65httt
**Tên lớp học phần:** Hệ thống kinh doanh thông minh
**Tên đề tài:** Hệ thống Quản lý Tài chính Cá nhân Thông minh tích hợp thu thập dữ liệu tự động, AI phân loại và dự báo, trực quan hóa bằng Apache Superset.
**Giảng viên hướng dẫn:** Đỗ Oanh Cường

## Thành viên và nhiệm vụ

| STT | Họ và Tên | Mã Sinh Viên | Lớp Sinh Hoạt | Vai Trò |  | Tỷ Lệ Đóng Góp (%) | Email |
| :-: | :--- | :-: | :-: | :--- | :--- | :-: | :--- |
| 1 | [Thiều Quang Gia Bảo] | [2351160507] | [65HTTT] | Nhóm trưởng | Điều phối công việc và quản lý nhánh GitHub của nhóm; thiết kế kiến trúc tổng thể, mô hình dữ liệu Star Schema trên PostgreSQL và môi trường Docker Compose; tích hợp các thành phần,Xây dựng luồng thu thập giao dịch từ email thông báo biến động số dư và tệp sao kê CSV/PDF. | 100% | giabao2005.vn@gmail.com |
| 2 | [Nguyễn Thị Khanh] | [2351160531] | [65HTTT] | Thành viên | Kết nối PostgreSQL với Apache Superset; định nghĩa các chỉ số và bộ dữ liệu phân tích; xây dựng dashboard tổng quan dòng tiền, hành vi chi tiêu, dự báo và cảnh báo; chuẩn bị nội dung trình bày và demo. | 100% | ntkhanh.201105@gmail.com |
| 3 | [Nguyễn Thu Giang] | [2351160514] | [65HTTT] | Thành viên | Xây dựng luồng nhận ảnh biên lai qua Telegram Bot và OCR; chuẩn hóa ngày giờ, số tiền, nội dung giao dịch; xử lý giao dịch trùng lặp trước khi nạp vào PostgreSQL. | 100% | 2351160514@e.tlu.edu.vn |
| 4 | [Trần Minh Giang] | [2351160515] | [65HTTT] | Thành viên |  tổng hợp báo cáo cuối kỳ; viết bộ phân tích dữ liệu đầu vào và thiết lập lịch chạy pipeline. | 100% | pes2002giangkoii@gmail.com |
| 5 | [Trương Quốc Thái] | [2151163723] | [63HTTT2] | Thành viên | Xây dựng các chức năng AI: phân loại danh mục giao dịch từ mô tả tiếng Việt, phát hiện giao dịch bất thường và dự báo dòng tiền; cung cấp kết quả qua API để tích hợp. | 100% | truongquocthai.tlu@gmail.com |

## Phối hợp và nghiệm thu

- Các thành viên thống nhất định dạng giao dịch và các trường dữ liệu trước khi ghép module thu thập, xử lý, AI và Superset. Mỗi người cập nhật mã nguồn, tài liệu và kết quả kiểm thử thuộc phần mình phụ trách lên nhánh làm việc của nhóm.
- Cả nhóm kiểm thử luồng từ giao dịch giả lập đến dashboard, đối chiếu kết quả với năm câu hỏi nghiệp vụ trong đề cương và sửa lỗi tích hợp. Nhóm trưởng tổng hợp kết quả, lịch sử đóng góp trên GitHub và báo cáo cuối kỳ.

---

## Hướng dẫn thiết lập môi trường và khởi chạy phân hệ Apache Superset / Dashboard (BI)

> **Phụ trách phân hệ BI & Trực quan hóa:** Nguyễn Thị Khanh (`2351160531` - Lớp `65HTTT`)

### 1. Yêu cầu môi trường & cấu hình biến môi trường
- Cài đặt **Docker Desktop** (khuyến nghị Docker Compose v2+) và đảm bảo Docker Engine đang chạy.
- Tạo tệp `.env` cục bộ từ tệp mẫu `.env.example` bên trong thư mục `nhom13-65httt/` *(tuyệt đối không commit tệp `.env` lên Git)*:
  ```bash
  cd nhom13-65httt
  cp .env.example .env
  ```
  *(Trên Windows PowerShell: `Copy-Item .env.example .env`)*. Sau đó điền đầy đủ các biến bắt buộc `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `SUPERSET_SECRET_KEY`, `SUPERSET_GUEST_TOKEN_SECRET`, `SUPERSET_ADMIN_USERNAME`, `SUPERSET_ADMIN_PASSWORD` và `SECRET_KEY`.

### 2. Khởi chạy cụm dịch vụ Docker Compose
```bash
cd nhom13-65httt
docker compose up -d --build
```
Kiểm tra các container (`htkdtm_postgres`, `htkdtm_redis`, `htkdtm_backend`, `htkdtm_superset`, `htkdtm_portal`) đạt trạng thái `Up` / `healthy`:
```bash
docker compose ps
```

### 3. Nạp dữ liệu mẫu Star Schema & kết quả AI giả lập (tùy chọn bổ sung kiểm thử)
Dùng `docker cp` + `PGCLIENTENCODING=UTF8` để bảo toàn tuyệt đối tiếng Việt UTF-8 trên cả Windows và Linux/macOS (an toàn chạy lại nhiều lần, không trùng khóa):
```bash
docker cp src/database/seed_dimensions.sql htkdtm_postgres:/tmp/seed_dimensions.sql
docker cp src/database/seed_facts_ai.sql htkdtm_postgres:/tmp/seed_facts_ai.sql
docker exec htkdtm_postgres sh -c 'PGCLIENTENCODING=UTF8 psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" -f /tmp/seed_dimensions.sql -f /tmp/seed_facts_ai.sql && rm -f /tmp/seed_dimensions.sql /tmp/seed_facts_ai.sql'
```

### 4. Khởi tạo kết nối PostgreSQL ↔ Superset và nạp 3 Dashboards
1. Kiểm tra kết nối mạng nội bộ `postgres_db:5432`, áp dụng `metrics.sql` và đồng bộ 12 Semantic Datasets (kèm kiểm tra cột `user_id` phục vụ RLS):
   ```bash
   docker exec htkdtm_superset python /app/finance_bi/init_connection.py --apply-metrics-sql --sync-datasets
   ```
2. Khởi tạo/đồng bộ 3 Dashboards (kèm Native Filters tương tác, biểu đồ cảnh báo vượt ngưỡng ngân sách và Embedded RLS):
   ```bash
   docker exec htkdtm_superset python /app/superset_assets/provision_superset.py
   ```
   *(Hoặc import trực tiếp từ bộ cấu hình Portable YAML tại `src/superset/dashboards/`)*:
   ```bash
   docker exec htkdtm_superset python /app/finance_bi/dashboards/import_dashboards.py
   ```

### 5. Truy cập và kiểm thử kết quả trực quan hóa
- **Apache Superset (BI, SQL Lab & 3 Dashboards):** `http://localhost:8088` *(đăng nhập bằng `SUPERSET_ADMIN_USERNAME` / `SUPERSET_ADMIN_PASSWORD` trong `.env`)*
  - `01. Tổng quan Dòng tiền (Cashflow Overview)`
  - `02. Phân tích Hành vi Chi tiêu (Spending Behavior)`
  - `03. Dự báo & Cảnh báo AI (AI Forecast & Anomalies)`
- **React Web Portal (xem 3 Dashboard nhúng + Multi-Tenant RLS):** `http://localhost:3000`
- **FastAPI Swagger Docs:** `http://localhost:8000/docs`

### 6. Dừng hệ thống
```bash
docker compose down
```

### 7. Tài liệu kỹ thuật phân hệ BI tham khảo
- Hướng dẫn kết nối PostgreSQL ↔ Superset: `docs/superset_connection_guide.md`
- Đặc tả Datasets, Calculated Columns & Metrics: `docs/bi_metrics_specification.md`
- Phân tích 5 câu hỏi nghiệp vụ trên Dashboard: `docs/business_questions_analysis.md`
- Kịch bản kiểm thử toàn trình (QA End-to-End): `docs/qa_testing_checklist.md`
- Dàn ý Slide & Kịch bản Demo bảo vệ: `docs/presentation_and_demo_script.md`
