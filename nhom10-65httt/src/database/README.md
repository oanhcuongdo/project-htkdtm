# Phân Tích, Thiết Kế Cơ Sở Dữ Liệu Và Quản Lý Dữ Liệu Hệ Thống

- **Học phần:** Hệ thống kinh doanh thông minh (HTKDTM)
- **Đề tài:** Hệ thống kinh doanh thông minh phân tích giá phòng và hiệu quả kinh doanh khách sạn
- **Nhóm:** `nhom10-65httt` (Lớp 65HTTT)
- **Phụ trách phần CSDL & Quản lý dữ liệu:** Bùi Ngọc Tùng Sơn (MSV: `2351160546`)

---

## 1. Mục Tiêu Và Phạm Vi Thiết Kế

Cơ sở dữ liệu được thiết kế theo **mô hình kho dữ liệu dạng sao (Star Schema)** bám sát Mục 5.2 của Đề cương đồ án và đồng bộ hoàn toàn với danh mục dữ liệu trên giao diện Dashboard (`src/frontend/src/data.js`), nhằm:

1. Lưu trữ tách bạch **dữ liệu giá phòng quan sát (`fact_price`)** và **dữ liệu hiệu quả kinh doanh (`fact_performance`)** theo đúng nguyên tắc minh bạch tại Mục 3.3 của Đề cương (không đánh đồng giá quan sát với doanh thu thực tế).
2. Hỗ trợ truy vấn đa chiều (OLAP) theo **Thời gian (`dim_date`)**, **Khách sạn & Khu vực (`dim_hotel`)**, **Loại phòng (`dim_room`)** và **Kênh/Nguồn dữ liệu (`dim_channel`)**.
3. Ghi nhận lịch sử nạp dữ liệu, kiểm soát chất lượng (thiếu dữ liệu, trùng lặp, giá trị bất thường) qua bảng **`etl_import_log`** và công cụ **`manage_database.py`**.

---

## 2. Kiến Trúc Mô Hình Dữ Liệu (Star Schema)

```mermaid
erDiagram
    dim_hotel ||--o{ fact_price : "hotel_id"
    dim_room ||--o{ fact_price : "room_type_id"
    dim_date ||--o{ fact_price : "observed_date_id / stay_date_id"
    dim_channel ||--o{ fact_price : "channel_id"

    dim_hotel ||--o{ fact_performance : "hotel_id"
    dim_date ||--o{ fact_performance : "period_date_id"

    dim_channel ||--o{ etl_import_log : "channel_id"

    dim_hotel {
        int hotel_id PK
        varchar hotel_code UK
        varchar hotel_name
        varchar city
        varchar area
        smallint star_rating
        numeric guest_rating
        int total_rooms
        numeric base_price_vnd
    }

    dim_room {
        int room_type_id PK
        varchar room_type_name UK
        smallint max_guests
        numeric price_multiplier
        text amenities
    }

    dim_date {
        int date_id PK
        date full_date UK
        smallint day_of_month
        smallint month_num
        varchar month_label
        smallint quarter_num
        smallint year_num
        smallint day_of_week
        boolean is_weekend
        varchar season_name
        numeric seasonality_index
    }

    dim_channel {
        int channel_id PK
        varchar channel_name UK
        varchar channel_type
        text description
    }

    fact_price {
        bigint price_id PK
        int hotel_id FK
        int room_type_id FK
        int observed_date_id FK
        int stay_date_id FK
        int channel_id FK
        smallint guest_count
        numeric observed_price_vnd
        numeric tax_fee_vnd
        varchar cancellation_policy
        boolean is_simulated
    }

    fact_performance {
        bigint performance_id PK
        int hotel_id FK
        int period_date_id FK
        int available_rooms
        int sold_rooms
        numeric room_revenue_vnd
        numeric operating_cost_vnd
        numeric occupancy_rate_pct
        numeric adr_vnd
        numeric revpar_vnd
        boolean is_simulated
    }

    etl_import_log {
        bigint log_id PK
        int channel_id FK
        varchar file_name
        timestamp imported_at
        int total_rows
        int valid_rows
        int duplicate_rows
        int invalid_rows
        varchar status
        text notes
    }
```

---

## 3. Từ Điển Dữ Liệu (Data Dictionary)

### 3.1. Bảng chiều `dim_hotel` (Thông tin khách sạn)
| Cột | Kiểu dữ liệu | Ràng buộc | Mô tả / Đơn vị đo |
| :--- | :--- | :--- | :--- |
| `hotel_id` | `INTEGER` | `PRIMARY KEY` | Khóa chính định danh khách sạn (1–20, khớp Frontend) |
| `hotel_code` | `VARCHAR(20)` | `UNIQUE NOT NULL` | Mã chuẩn hóa (`HTL-001` ... `HTL-020`) |
| `hotel_name` | `VARCHAR(150)` | `NOT NULL` | Tên khách sạn |
| `city` | `VARCHAR(80)` | `NOT NULL` | Thành phố (Hà Nội, Đà Nẵng, TP. Hồ Chí Minh, Nha Trang, Hạ Long, Phú Quốc) |
| `area` | `VARCHAR(100)` | `NOT NULL` | Quận / khu vực cụ thể |
| `star_rating` | `SMALLINT` | `CHECK (1..5)` | Phân khúc hạng sao (2–5 sao) |
| `guest_rating` | `NUMERIC(3,1)` | `CHECK (0..5)` | Điểm đánh giá khách hàng (thang 5.0) |
| `total_rooms` | `INTEGER` | `CHECK (> 0)` | Tổng số phòng kinh doanh sẵn có mỗi đêm |
| `base_price_vnd` | `NUMERIC(14,2)` | `CHECK (> 0)` | Giá cơ sở tham chiếu (VNĐ / đêm) |

### 3.2. Bảng chiều `dim_room` (Loại phòng)
| Cột | Kiểu dữ liệu | Ràng buộc | Mô tả / Đơn vị đo |
| :--- | :--- | :--- | :--- |
| `room_type_id` | `INTEGER` | `PRIMARY KEY` | Khóa chính loại phòng (1–5) |
| `room_type_name` | `VARCHAR(60)` | `UNIQUE NOT NULL` | `Superior`, `Deluxe`, `Ocean View`, `Executive`, `Suite` |
| `max_guests` | `SMALLINT` | `CHECK (> 0)` | Sức chứa tối đa (người/phòng) |
| `price_multiplier` | `NUMERIC(5,2)` | `CHECK (> 0)` | Hệ số giá so với phòng chuẩn Deluxe (`0.72` – `1.82`) |
| `amenities` | `TEXT` | | Mô tả đặc điểm & tiện ích tiêu biểu |

### 3.3. Bảng chiều `dim_date` (Chiều thời gian)
| Cột | Kiểu dữ liệu | Ràng buộc | Mô tả / Đơn vị đo |
| :--- | :--- | :--- | :--- |
| `date_id` | `INTEGER` | `PRIMARY KEY` | Khóa ngày dạng `YYYYMMDD` (ví dụ `20250115`) |
| `full_date` | `DATE` | `UNIQUE NOT NULL` | Ngày dương lịch chuẩn ISO (`YYYY-MM-DD`) |
| `month_num` | `SMALLINT` | `CHECK (1..12)` | Tháng (1–12) |
| `month_label` | `VARCHAR(10)` | `NOT NULL` | Nhãn tháng hiển thị trên BI (`T.01` – `T.12`) |
| `quarter_num` | `SMALLINT` | `CHECK (1..4)` | Quý trong năm (1–4) |
| `year_num` | `SMALLINT` | `NOT NULL` | Năm (`2025`) |
| `season_name` | `VARCHAR(30)` | `NOT NULL` | Mùa du lịch (`Thấp điểm`, `Trung bình`, `Cao điểm`) |
| `seasonality_index` | `NUMERIC(4,2)` | `CHECK (> 0)` | Chỉ số mùa vụ (`0.92` – `1.18`) |

### 3.4. Bảng chiều `dim_channel` (Kênh / Nguồn dữ liệu)
| Cột | Kiểu dữ liệu | Ràng buộc | Mô tả |
| :--- | :--- | :--- | :--- |
| `channel_id` | `INTEGER` | `PRIMARY KEY` | Khóa chính kênh/nguồn |
| `channel_name` | `VARCHAR(80)` | `UNIQUE NOT NULL` | `Demo OTA`, `Dữ liệu mô phỏng`, `Demo khảo sát`, `Dữ liệu nhập mẫu` |
| `channel_type` | `VARCHAR(40)` | `NOT NULL` | Phân loại nguồn (`OTA`, `Simulation`, `Survey`, `Manual Import`) |

### 3.5. Bảng sự kiện `fact_price` (Giá phòng quan sát)
| Cột | Kiểu dữ liệu | Ràng buộc | Mô tả / Đơn vị đo |
| :--- | :--- | :--- | :--- |
| `price_id` | `BIGINT` | `PRIMARY KEY` | Khóa bản ghi giá phòng |
| `hotel_id` | `INTEGER` | `FK -> dim_hotel` | Khách sạn |
| `room_type_id` | `INTEGER` | `FK -> dim_room` | Loại phòng |
| `observed_date_id` | `INTEGER` | `FK -> dim_date` | Ngày thu thập/ghi nhận giá |
| `stay_date_id` | `INTEGER` | `FK -> dim_date` | Ngày lưu trú áp dụng |
| `channel_id` | `INTEGER` | `FK -> dim_channel` | Nguồn/kênh ghi nhận giá |
| `guest_count` | `SMALLINT` | `CHECK (> 0)` | Số khách tiêu chuẩn (mặc định 2) |
| `observed_price_vnd` | `NUMERIC(14,2)` | `CHECK (> 0)` | Giá phòng quan sát (VNĐ / đêm) |
| `tax_fee_vnd` | `NUMERIC(14,2)` | `CHECK (>= 0)` | Thuế & phí ước tính kèm theo (VNĐ) |
| `cancellation_policy` | `VARCHAR(80)` | `NOT NULL` | Điều kiện hủy (`Miễn phí hủy trước 24h`, `Không hoàn hủy`...) |
| `is_simulated` | `BOOLEAN` | `NOT NULL` | Cờ minh bạch nguồn dữ liệu mô phỏng (`TRUE` / `1`) |

### 3.6. Bảng sự kiện `fact_performance` (Hiệu quả kinh doanh theo tháng)
| Cột | Kiểu dữ liệu | Ràng buộc | Mô tả / Công thức |
| :--- | :--- | :--- | :--- |
| `performance_id` | `BIGINT` | `PRIMARY KEY` | Khóa bản ghi hiệu quả kinh doanh |
| `hotel_id` | `INTEGER` | `FK -> dim_hotel` | Khách sạn |
| `period_date_id` | `INTEGER` | `FK -> dim_date` | Kỳ báo cáo theo tháng |
| `available_rooms` | `INTEGER` | `CHECK (> 0)` | Tổng số đêm phòng sẵn có trong kỳ (`total_rooms × 30`) |
| `sold_rooms` | `INTEGER` | `CHECK (0..available_rooms)` | Số đêm phòng đã bán trong kỳ |
| `room_revenue_vnd` | `NUMERIC(16,2)` | `CHECK (>= 0)` | Doanh thu phòng trong kỳ (VNĐ) |
| `operating_cost_vnd` | `NUMERIC(16,2)` | `CHECK (>= 0)` | Chi phí vận hành ước tính (VNĐ) |
| `occupancy_rate_pct` | `NUMERIC(5,2)` | `CHECK (0..100)` | Công suất phòng = `sold_rooms / available_rooms × 100` (%) |
| `adr_vnd` | `NUMERIC(14,2)` | `CHECK (>= 0)` | Giá bình quân thực tế = `room_revenue_vnd / sold_rooms` (VNĐ) |
| `revpar_vnd` | `NUMERIC(14,2)` | `CHECK (>= 0)` | Doanh thu / phòng sẵn có = `room_revenue_vnd / available_rooms` (VNĐ) |
| `is_simulated` | `BOOLEAN` | `NOT NULL` | Cờ minh bạch dữ liệu mô phỏng học tập |

---

## 4. Cấu Trúc Thư Mục `src/database/`

```text
nhom10-65httt/src/database/
├── README.md                    # Tài liệu phân tích, thiết kế CSDL & từ điển dữ liệu
├── 01_schema_postgresql.sql     # Kịch bản tạo lược đồ chuẩn PostgreSQL
├── 02_schema_sqlite.sql         # Kịch bản tạo lược đồ tương thích SQLite (demo/test cục bộ)
├── 03_seed_data.sql             # Dữ liệu khởi tạo đồng bộ 100% với Frontend (20 KS, 240 giá, 240 hiệu quả)
├── 04_kpi_views_and_queries.sql # Hệ thống Views và truy vấn tổng hợp KPI phục vụ BI
├── manage_database.py           # Công cụ Python xây dựng, kiểm tra chất lượng, import CSV & báo cáo KPI
└── sample_import_prices.csv     # Tệp CSV mẫu chuẩn hóa cho chức năng Import dữ liệu
```

---

## 5. Hướng Dẫn Khởi Tạo Và Vận Hành

### Cách 1: Chạy trên PostgreSQL (môi trường chính theo Đề cương)
```bash
createdb hotel_bi
psql -d hotel_bi -f 01_schema_postgresql.sql
psql -d hotel_bi -f 03_seed_data.sql
psql -d hotel_bi -f 04_kpi_views_and_queries.sql
```

### Cách 2: Chạy nhanh bằng Python + SQLite (không cần cài thêm thư viện ngoài)
Yêu cầu Python 3.10 trở lên. Mở Terminal tại `nhom10-65httt/src/database/`:
```bash
# 1. Khởi tạo CSDL, nạp dữ liệu mẫu và tạo các KPI Views
python manage_database.py init

# 2. Kiểm tra chất lượng dữ liệu (thiếu, trùng lặp, ngoại lệ, tính nhất quán KPI)
python manage_database.py validate

# 3. Nhập bổ sung dữ liệu từ tệp CSV (tự động chuẩn hóa & ghi log vào etl_import_log)
python manage_database.py import sample_import_prices.csv

# 4. Chạy truy vấn tổng hợp KPI (Tổng quan, Theo khu vực, Biến động MoM, Top RevPAR)
python manage_database.py report
```

---

## 6. Ghi Chú Chất Lượng Và Giới Hạn Dữ Liệu

- Toàn bộ dữ liệu trong `03_seed_data.sql` và `sample_import_prices.csv` là **dữ liệu mô phỏng phục vụ học tập**, đồng bộ với `src/frontend/src/data.js` và đều được đánh dấu rõ `is_simulated = TRUE` (`1`).
- Giá phòng quan sát (`fact_price.observed_price_vnd`) và ADR hiệu quả kinh doanh (`fact_performance.adr_vnd`) được lưu tách biệt ở 2 bảng sự kiện khác nhau theo đúng yêu cầu Mục 3.3 và Mục 6 của Đề cương.
