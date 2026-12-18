# Tích Hợp Apache Superset BI Cho Hệ Thống Hotel BI (Nhóm 10 - 65HTTT)

Thư mục này chứa toàn bộ cấu hình triển khai **Apache Superset** bằng Docker, dữ liệu phân tích đồng bộ từ Supabase (`50` khách sạn, `600` snapshot giá, `600` kỳ hiệu quả vận hành) và kịch bản tự động tạo **2 Dashboard BI (8 biểu đồ)** để nhúng trực tiếp vào Web React tại đường dẫn `/superset`.

## 1. Cách khởi chạy (2 lệnh)

Yêu cầu **Docker Desktop** đang chạy. Mở Terminal tại `nhom10-65httt/src/superset`:

```powershell
# Bước 1: Khởi chạy PostgreSQL (tự nạp init_analytics_db.sql) và Apache Superset tại cổng 8088
docker compose up -d

# Bước 2: Chờ Superset khởi động xong (~30-60s), chạy script tự động tạo Datasets, 8 Charts & 2 Dashboards
docker exec hotel_bi_superset python /app/bootstrap_dashboards.py
```

- **Truy cập Superset trực tiếp:** `http://localhost:8088` (tài khoản `admin` / `admin`)
- **Dashboard 1 (Nhúng):** `http://localhost:8088/superset/dashboard/hotel-market-overview/?standalone=2`
- **Dashboard 2 (Nhúng):** `http://localhost:8088/superset/dashboard/hotel-performance-kpi/?standalone=2`

## 2. Kết nối vào Web Frontend (`src/frontend`)

Frontend tự đọc `VITE_SUPERSET_URL` (mặc định `http://localhost:8088`) trong `.env.local` và hiển thị 2 Dashboard Superset trực tiếp tại trang **Superset BI (`/superset`)**.
