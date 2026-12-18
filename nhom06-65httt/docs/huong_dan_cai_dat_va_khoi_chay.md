# Hướng Dẫn Cài Đặt & Khởi Chạy Hệ Thống — KilnScope BI & DSS

Tài liệu này hướng dẫn chi tiết từng bước cài đặt môi trường, khởi tạo cơ sở dữ liệu PostgreSQL (`ceramic_bi_db`), chạy pipeline AI/NLP, triển khai Apache Superset (tùy chọn) và khởi chạy đầy đủ hệ thống **KilnScope BI & DSS** (Nhóm 06 – 65HTTT).

---

## 1. Yêu Cầu Môi Trường (Prerequisites)

Trước khi bắt đầu, hãy đảm bảo máy tính đã cài đặt:

| Phần mềm | Phiên bản tối thiểu | Ghi chú |
| :--- | :--- | :--- |
| **Hệ điều hành** | Windows 10/11 (64-bit), macOS hoặc Linux | Các lệnh bên dưới dùng **PowerShell** trên Windows |
| **Git** | Mới nhất | Kéo mã nguồn và dữ liệu sạch |
| **Python** | `>= 3.10` (kèm `pip`) | Kiểm tra bằng `py --version` |
| **Node.js & npm** | Node.js `>= 18.x` | Kiểm tra bằng `node -v` và `npm -v` |
| **PostgreSQL** | `>= 15` | Dịch vụ chạy tại cổng mặc định `5432` |
| **Docker Desktop** *(tùy chọn)* | Mới nhất | Chỉ cần nếu muốn chạy 4 Dashboard nhúng từ **Apache Superset** (cổng `8088`) |

---

## 2. Lấy Mã Nguồn Mới Nhất

Mở **PowerShell** tại thư mục dự án `project-htkdtm`:

```powershell
git checkout nhom06-65httt
git pull origin nhom06-65httt
```

---

## 3. Cài Đặt Thư Viện Phụ Thuộc

### 3.1. Thư viện Python (AI/NLP, ETL & FastAPI Backend)

```powershell
py -m pip install --upgrade pip
py -m pip install -r nhom06-65httt/src/ai_nlp/requirements.txt
py -m pip install -r nhom06-65httt/src/backend/requirements.txt
```

### 3.2. Thư viện Frontend (React + TypeScript + Vite)

```powershell
cd nhom06-65httt/src/frontend
npm install
cd ../../..
```

---

## 4. Cấu Hình Biến Môi Trường (`.env`)

Tạo (hoặc sao chép từ `.env.example`) 2 tệp cấu hình sau và **thay `MAT_KHAU_POSTGRES_CUA_BAN` bằng mật khẩu user `postgres` trên máy bạn**:

### 4.1. `nhom06-65httt/src/backend/.env`

```powershell
Copy-Item nhom06-65httt/src/backend/.env.example nhom06-65httt/src/backend/.env
```

Nội dung mẫu:

```env
DB_HOST=localhost
DB_PORT=5432
DB_NAME=ceramic_bi_db
DB_USER=postgres
DB_PASSWORD=MAT_KHAU_POSTGRES_CUA_BAN
DB_SCHEMA=public

API_HOST=0.0.0.0
API_PORT=8000
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
```

### 4.2. `nhom06-65httt/src/ai_nlp/.env`

```powershell
Copy-Item nhom06-65httt/src/ai_nlp/.env.example nhom06-65httt/src/ai_nlp/.env
```

Nội dung mẫu:

```env
DB_HOST=localhost
DB_PORT=5432
DB_NAME=ceramic_bi_db
DB_USER=postgres
DB_PASSWORD=MAT_KHAU_POSTGRES_CUA_BAN
DB_SCHEMA=public
```

---

## 5. Khởi Tạo Cơ Sở Dữ Liệu PostgreSQL (`ceramic_bi_db`)

Chạy lệnh sau tại thư mục `nhom06-65httt` để tự động tạo database `ceramic_bi_db`, khởi tạo **21 bảng** (13 bảng OLTP ERD + 8 bảng OLAP Star Schema) và nạp toàn bộ dữ liệu sạch từ `data/integrated/`:

```powershell
cd nhom06-65httt
py src/etl/db_loader.py --password "MAT_KHAU_POSTGRES_CUA_BAN"
```

> **Tùy chọn:** Nếu PostgreSQL của bạn dùng host/port/user khác mặc định, truyền thêm `--host localhost --port 5432 --user postgres --dbname ceramic_bi_db`.  
> Chi tiết cài đặt CSDL thủ công bằng pgAdmin 4 xem thêm tại [`docs/huong_dan_cai_dat_CSDL.md`](./huong_dan_cai_dat_CSDL.md).

> **Lưu ý về bảng `order_recommendations`:** Sau khi chạy `db_loader.py`, bảng `order_recommendations` có **0 dòng** là hoàn toàn bình thường. Đây là bảng nghiệp vụ DSS lưu các kế hoạch đặt hàng do người dùng phê duyệt khi nhấn **«Lưu Kế Hoạch»** trên giao diện web.

---

## 6. Chạy Pipeline AI/NLP & Đồng Bộ Kết Quả Vào CSDL

Tại thư mục `nhom06-65httt`, chạy lệnh sau để huấn luyện/đánh giá mô hình phân loại cảm xúc (`CalibratedLinearSVC`), trích xuất khía cạnh ABSA và đồng bộ kết quả xuống PostgreSQL:

```powershell
cd nhom06-65httt
py -m src.ai_nlp.run_pipeline --source db --save-db
```

---

## 7. Khởi Chạy Apache Superset Nhúng Dashboard *(Tùy Chọn)*

Bỏ qua bước này nếu bạn chỉ cần chạy Web App KilnScope (FastAPI + React). Nếu muốn bật chế độ xem/nhúng **4 Dashboard Apache Superset**, thực hiện theo thứ tự:

### Bước 7.1: Tạo 4 SQL Views cho Superset trong `ceramic_bi_db`

Mở **pgAdmin 4** (hoặc `psql`) kết nối tới `ceramic_bi_db` và thực thi tệp:
- `nhom06-65httt/src/superset/03_superset_bi_views.sql`

Hoặc chạy bằng `psql`:

```powershell
$env:PGPASSWORD = "MAT_KHAU_POSTGRES_CUA_BAN"
psql -h localhost -p 5432 -U postgres -d ceramic_bi_db -f nhom06-65httt/src/superset/03_superset_bi_views.sql
```

### Bước 7.2: Khởi động container Apache Superset (cổng `8088`)

Đảm bảo **Docker Desktop** đang chạy, sau đó mở PowerShell:

```powershell
cd nhom06-65httt/src/superset
docker compose -f docker-compose.superset.yml up -d
```

Chờ khoảng 30–60 giây cho đến khi truy cập được `http://localhost:8088` (tài khoản mặc định: `admin` / `admin`).

### Bước 7.3: Tự động khởi tạo Datasets, 32 Charts, 4 Dashboards & Embedded SDK

```powershell
cd nhom06-65httt/src/superset
py provision_superset.py
```

Script này sẽ tự động đọc thông số kết nối từ `src/backend/.env`, tạo đầy đủ 4 Dashboard (`KilnScope D1` – `D4`) và cập nhật tệp `superset_embedded_manifest.json` để Frontend nhúng trực tiếp.

---

## 8. Khởi Chạy Hệ Thống (Backend + Frontend)

Mở **2 cửa sổ Terminal / PowerShell riêng biệt**:

### Terminal 1 — Khởi chạy FastAPI Backend (`http://127.0.0.1:8000`)

```powershell
cd nhom06-65httt
$env:PYTHONPATH = "."
py -m src.backend --host 127.0.0.1 --port 8000 --reload
```

### Terminal 2 — Khởi chạy React Frontend (`http://127.0.0.1:5173`)

```powershell
cd nhom06-65httt/src/frontend
npm run dev -- --host 127.0.0.1 --port 5173
```

---

## 9. Kiểm Tra Truy Cập Sau Khi Khởi Chạy

| Dịch vụ | Đường dẫn | Mục đích |
| :--- | :--- | :--- |
| **Giao diện Web KilnScope BI & DSS** | http://127.0.0.1:5173 | 4 Dashboard BI, Module DSS, xem trực tiếp 21 bảng CSDL |
| **Kiểm tra trạng thái Backend & DB** | http://127.0.0.1:8000/api/health | Xác nhận kết nối PostgreSQL `ceramic_bi_db` thành công |
| **Tài liệu REST API (Swagger UI)** | http://127.0.0.1:8000/docs | Thử nghiệm trực tiếp 16 REST API endpoints |
| **Apache Superset** *(nếu đã bật)* | http://localhost:8088 | Đăng nhập `admin` / `admin` để xem 4 Dashboard Superset |

---

## 10. Chạy Kiểm Thử Tự Động & Đóng Gói Production

```powershell
# 1. Chạy toàn bộ bộ kiểm thử tự động (ETL, AI/NLP, Backend API)
cd nhom06-65httt
py -m pytest -q -p no:cacheprovider src

# 2. Kiểm tra kiểu TypeScript và build bản Production cho Frontend
cd nhom06-65httt/src/frontend
npm run build
```

---

## 11. Xử Lý Các Lỗi Thường Gặp (Troubleshooting)

1. **Lỗi không kết nối được PostgreSQL (`password authentication failed` hoặc `connection refused`):**
   - Kiểm tra dịch vụ PostgreSQL đang chạy trên cổng `5432`.
   - Đảm bảo `DB_PASSWORD` trong cả `src/backend/.env` và `src/ai_nlp/.env` khớp với mật khẩu PostgreSQL trên máy bạn.
2. **Lỗi `ModuleNotFoundError: No module named 'src'`:**
   - Phải đứng tại thư mục `nhom06-65httt` (không phải thư mục gốc `project-htkdtm`) và đặt `$env:PYTHONPATH = "."` trước khi chạy `py -m src.backend` hoặc `py -m src.ai_nlp.run_pipeline`.
3. **Bảng `order_recommendations` hiển thị `0 dòng`:**
   - Đây là hành vi đúng khi mới nạp CSDL vì dữ liệu bảng này sinh ra theo thao tác người dùng. Vào tab **Đề xuất Đặt hàng (DSS)** trên giao diện web và bấm **«Lưu Kế Hoạch»** để lưu dữ liệu vào bảng.
4. **Cổng `8000` hoặc `5173` đã được sử dụng:**
   - Đóng tiến trình cũ đang chiếm cổng, hoặc đổi cổng Backend (`--port 8001`, nhớ cập nhật `proxy` trong `src/frontend/vite.config.ts`).
5. **Apache Superset (Docker) không kết nối được PostgreSQL trên máy host:**
   - Kiểm tra tệp `postgresql.conf` có `listen_addresses = '*'` và `pg_hba.conf` cho phép kết nối từ subnet Docker, sau đó khởi động lại dịch vụ PostgreSQL.
