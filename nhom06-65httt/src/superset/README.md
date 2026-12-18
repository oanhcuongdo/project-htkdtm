# Hướng Dẫn Triển Khai Dashboard Trên Apache Superset — KilnScope

Thư mục `nhom06-65httt/src/superset/` chứa trọn bộ cấu hình **Apache Superset** kết nối trực tiếp tới CSDL PostgreSQL `ceramic_bi_db` (mô hình Star Schema `02_init_olap_star_schema.sql`).

## 1. Thành phần trong thư mục
- `03_superset_bi_views.sql`: Tạo 4 SQL Views chuẩn hóa cho 4 Dashboard (`vw_superset_d1_market_overview`, `vw_superset_d2_taste_analysis`, `vw_superset_d3_customer_sentiment`, `vw_superset_d4_supplier_recommendation`).
- `seed_ceramic_bi_db.py`: Script Python nạp dữ liệu thực tế (UN Comtrade 2019–2023, 1.693 SP Amazon/Etsy, 1.186 reviews / 1.818 aspects AI/NLP, Minh Long 1 / Thế Giới Gốm / Bát Tràng) vào `ceramic_bi_db`.
- `docker-compose.superset.yml`: File khởi chạy Apache Superset 4.0.2 qua Docker (cổng `8088`, tài khoản mặc định `admin` / `admin`).
- `build_superset_bundle.py`: Tạo tệp `kilnscope_superset_dashboards.zip` chứa sẵn cấu hình kết nối PostgreSQL, 4 Datasets, 8 Charts và 4 Dashboards để Import 1 lần vào Superset.

## 2. Các bước chạy nhanh

### Bước 1: Khởi tạo & nạp dữ liệu vào PostgreSQL (`ceramic_bi_db`)
```powershell
cd D:\BTL\project-htkdtm\nhom06-65httt\src\superset
$env:PGPASSWORD = "<mat_khau_postgres_cua_ban>"
python seed_ceramic_bi_db.py --init-schema --init-views
```

### Bước 2: Tạo gói Import Apache Superset
```powershell
python build_superset_bundle.py
```
Lệnh sẽ sinh ra tệp `kilnscope_superset_dashboards.zip`.

### Bước 3: Khởi chạy Apache Superset (qua Docker Desktop) & Import Dashboard
```powershell
docker compose -f docker-compose.superset.yml up -d
```
Sau khi Superset sẵn sàng tại `http://localhost:8088` (đăng nhập `admin` / `admin`):
1. Vào **Settings** (góc trên phải) $\rightarrow$ **Import Dashboards**.
2. Chọn tệp `kilnscope_superset_dashboards.zip` (nhập mật khẩu PostgreSQL nếu được hỏi).
3. Mở mục **Dashboards** để xem đầy đủ 4 Dashboard (`KilnScope D1` đến `KilnScope D4`).
