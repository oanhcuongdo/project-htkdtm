# Phân Tích, Thiết Kế Cơ Sở Dữ Liệu Supabase Và Quản Lý Dữ Liệu Hệ Thống

- **Học phần:** Hệ thống kinh doanh thông minh (HTKDTM)
- **Đề tài:** Hệ thống kinh doanh thông minh phân tích giá phòng và hiệu quả kinh doanh khách sạn
- **Nhóm:** `nhom10-65httt` (Lớp 65HTTT)
- **Phụ trách CSDL & Quản lý dữ liệu:** Bùi Ngọc Tùng Sơn (`2351160546`)

---

## 1. Tổng Quan Kiến Trúc Lưu Trữ Trên Supabase (PostgreSQL)

Hệ thống sử dụng **PostgreSQL trên nền tảng Supabase** làm tầng lưu trữ tập trung, kết hợp **PostgREST** cung cấp REST API cho Frontend (`src/frontend`) và **Supabase Auth + Row Level Security (RLS)** để phân quyền truy cập trực tiếp tại tầng cơ sở dữ liệu.

Thiết kế vật lý tuân thủ chặt chẽ nguyên tắc cốt lõi tại **Mục 3.3 & Mục 5.2 của Đề cương đồ án**:
1. **Tách biệt hoàn toàn dữ liệu giá phòng quan sát và dữ liệu hiệu quả vận hành:**
   - Bảng `public.room_price_snapshots` chỉ lưu giá phòng ghi nhận theo từng thời điểm (`captured_at`, `stay_date`, `source_name`), tuyệt đối không suy diễn trực tiếp thành doanh thu thực tế.
   - Bảng `public.hotel_monthly_performance` lưu riêng chỉ số vận hành theo kỳ tháng (`report_month`, `rooms_available`, `rooms_sold`, `room_revenue`) để tính **Occupancy Rate**, **ADR** và **RevPAR**.
2. **Minh bạch hóa nguồn dữ liệu thực và dữ liệu ước tính:**
   - Ở cấp khách sạn (`public.hotels`), cột mảng `estimated_fields text[]` ghi rõ danh sách các trường được ước tính bổ sung (ví dụ `['area', 'stars', 'room_types']`).
   - Ở cấp bản ghi sự kiện (`room_price_snapshots`, `hotel_monthly_performance`), cột `source_name` bắt buộc ghi rõ nguồn thu thập thực tế (ví dụ `Klook (...)`) hoặc gắn tiền tố **`ƯỚC TÍNH - ...`** đối với chuỗi dữ liệu minh họa.

---

## 2. Ánh Xạ Từ Mô Hình Phân Tích BI (Đề Cương) Sang Lược Đồ Vật Lý Supabase

| Thành phần Đề cương (Mục 5.2) | Triển khai vật lý trên Supabase | Giải pháp thiết kế & tối ưu trên PostgreSQL |
| :--- | :--- | :--- |
| `Dim_Hotel` | `public.hotels` | Lưu danh mục cơ sở lưu trú (`id`, `name` duy nhất, `city`, `area`, `stars`, `rating`, `room_types text[]`, `estimated_fields text[]`). |
| `Dim_Room` | `hotels.room_types` & `room_price_snapshots.room_type` | Dùng mảng `text[]` của PostgreSQL trên `hotels` kết hợp chuẩn hóa chuỗi qua Trigger `tg_normalize_room_price_snapshots` để linh hoạt với tên hạng phòng đa dạng từ các nguồn OTA. |
| `Dim_Date` | `captured_at`, `stay_date`, `report_month` | Khai thác trực tiếp kiểu `date` / `timestamptz` và hàm thời gian gốc của PostgreSQL (`date_trunc`, `extract`), kèm ràng buộc `extract(day from report_month) = 1` cho kỳ tháng. |
| `Dim_Channel` | `source_name`, `source_url`, `rating_source_url` | Lưu trực tiếp tên kênh/nguồn và URL tham chiếu trên từng bản ghi để truy vết nguồn gốc từng snapshot và phân biệt dữ liệu thực / `ƯỚC TÍNH`. |
| `Fact_Price` | `public.room_price_snapshots` | Bảng sự kiện giá phòng theo thời điểm thu thập, khóa ngoại `hotel_id -> hotels(id) on delete cascade`. |
| `Fact_Performance` | `public.hotel_monthly_performance` | Bảng sự kiện vận hành theo tháng, khóa duy nhất `unique (hotel_id, report_month)`, đảm bảo mỗi khách sạn chỉ có tối đa 1 bản ghi tổng hợp/tháng. |
| Quản trị người dùng & ETL | `public.profiles`, `public.data_import_logs` | Quản lý phân quyền `user`/`admin` gắn với `auth.users` và ghi nhật ký kiểm định/nạp dữ liệu từ Backend CLI. |

---

## 3. Sơ Đồ Quan Hệ Thực Thể (ERD)

```mermaid
erDiagram
    auth_users ||--|| profiles : "user_id (ON DELETE CASCADE)"
    auth_users ||--o{ data_import_logs : "executed_by (ON DELETE SET NULL)"
    hotels ||--o{ room_price_snapshots : "hotel_id (ON DELETE CASCADE)"
    hotels ||--o{ hotel_monthly_performance : "hotel_id (ON DELETE CASCADE)"

    auth_users {
        uuid id PK
        text email
        timestamptz created_at
    }

    profiles {
        uuid user_id PK_FK
        text role "CHECK ('user', 'admin')"
        timestamptz created_at
    }

    hotels {
        bigint id PK
        text name UK "NOT NULL, btrim <> ''"
        text city "NOT NULL, btrim <> ''"
        text area
        smallint stars "CHECK (1..5)"
        numeric rating "CHECK (0..5)"
        text rating_source_url
        text image_url
        text_array room_types "DEFAULT '{}'"
        text_array estimated_fields "DEFAULT '{}'"
        timestamptz created_at
    }

    room_price_snapshots {
        bigint id PK
        bigint hotel_id FK
        text room_type "NOT NULL"
        numeric price "CHECK (0 < price <= 500000000)"
        text currency "DEFAULT 'VND', ISO 3 chars"
        date stay_date
        timestamptz captured_at
        text source_name "NOT NULL"
        text source_url
        timestamptz created_at
    }

    hotel_monthly_performance {
        bigint id PK
        bigint hotel_id FK
        date report_month "UK with hotel_id, day = 1"
        integer rooms_available "CHECK (> 0)"
        integer rooms_sold "CHECK (0..rooms_available)"
        numeric room_revenue "CHECK (>= 0)"
        text source_name "NOT NULL"
        timestamptz created_at
    }

    data_import_logs {
        bigint id PK
        text job_name
        text target_table
        text source_file
        integer total_rows
        integer inserted_rows
        integer duplicate_rows
        integer invalid_rows
        text status "succeeded | validated | partial | failed"
        jsonb details
        uuid executed_by FK
        timestamptz created_at
    }
```

---

## 4. Ràng Buộc Toàn Vẹn, Chỉ Mục Và Bảo Mật RLS

### 4.1. Ràng buộc miền giá trị & Trigger chuẩn hóa (`schema.sql` & `data_integrity.sql`)
- **Toàn vẹn tham chiếu:** Mọi bản ghi trong `room_price_snapshots` và `hotel_monthly_performance` đều tham chiếu khóa ngoại tới `hotels(id)` với `ON DELETE CASCADE`, triệt tiêu hoàn toàn nguy cơ sinh bản ghi mồ côi.
- **Ràng buộc nghiệp vụ (`CHECK` & `UNIQUE`):**
  - `hotels`: `name` duy nhất và không rỗng; `city` không rỗng; `stars BETWEEN 1 AND 5`; `rating BETWEEN 0 AND 5`.
  - `room_price_snapshots`: `price > 0` và `price <= 500000000` (chặn lỗi nhập thừa chữ số); `currency ~ '^[A-Z]{3}$'` (chuẩn ISO 4217); `room_type` và `source_name` không rỗng.
  - `hotel_monthly_performance`: `UNIQUE (hotel_id, report_month)`; `extract(day from report_month) = 1`; `rooms_available > 0`; `0 <= rooms_sold <= rooms_available`; `room_revenue >= 0`.
- **Trigger làm sạch tự động trước khi ghi (`BEFORE INSERT OR UPDATE`):**
  - `tg_normalize_hotels`: Tự động cắt khoảng trắng thừa hai đầu, gộp khoảng trắng kép trong `name`, `city`, `area` và chuyển `area` rỗng thành `NULL`.
  - `tg_normalize_room_price_snapshots`: Chuẩn hóa khoảng trắng `room_type`, `source_name` và ép `currency` về chữ in hoa (`VND`).

### 4.2. Chiến lược đánh chỉ mục (`INDEX`)
| Tên chỉ mục | Bảng & Biểu thức | Mục đích tối ưu |
| :--- | :--- | :--- |
| `hotels_city_stars_idx` | `hotels (city, stars)` | Tăng tốc bộ lọc Thành phố + Hạng sao trên Dashboard, `/prices` và `/hotels`. |
| `hotels_lower_name_idx` | `hotels (lower(btrim(name)))` | Đối chiếu tên khách sạn không phân biệt hoa/thường khi nạp JSON từ Backend. |
| `room_price_snapshots_hotel_captured_idx` | `room_price_snapshots (hotel_id, captured_at desc)` | Tải danh sách snapshot mới nhất (giới hạn 5000 dòng) trong `HotelDataProvider.jsx`. |
| `room_price_snapshots_room_price_idx` | `room_price_snapshots (room_type, price)` | Tăng tốc lọc theo loại phòng và khoảng giá tối thiểu/tối đa. |
| `room_price_snapshots_stay_date_idx` | `room_price_snapshots (stay_date) WHERE stay_date IS NOT NULL` | Partial index tiết kiệm dung lượng cho các truy vấn phân tích theo ngày lưu trú. |
| `hotel_monthly_performance_month_idx` | `hotel_monthly_performance (report_month desc)` | Tổng hợp doanh thu, Occupancy, ADR, RevPAR toàn chuỗi theo tháng. |
| `hotel_monthly_performance_hotel_month_idx` | `hotel_monthly_performance (hotel_id, report_month asc)` | Truy vấn chuỗi 12 tháng liên tục của từng khách sạn và kiểm tra đứt quãng kỳ. |

### 4.3. Phân quyền Row Level Security (RLS) & Hàm `SECURITY DEFINER`
| Đối tượng | Vai trò `anon` (khách chưa đăng nhập) | Vai trò `authenticated` (`role = 'user'`) | Vai trò `authenticated` (`role = 'admin'`) |
| :--- | :--- | :--- | :--- |
| `hotels` | `SELECT` | `SELECT` | `SELECT`, `INSERT`, `UPDATE`, `DELETE` |
| `room_price_snapshots` | `SELECT` | `SELECT` | `SELECT`, `INSERT`, `UPDATE`, `DELETE` |
| `hotel_monthly_performance` | `SELECT` | `SELECT` | `SELECT`, `INSERT`, `UPDATE`, `DELETE` |
| `profiles` | Bị chặn hoàn toàn (`401/42501`) | `SELECT` duy nhất hồ sơ cá nhân | `SELECT` toàn bộ; đổi quyền qua RPC `admin_set_user_role` |
| `data_import_logs` | Bị chặn hoàn toàn | Bị chặn hoàn toàn | `SELECT`, `INSERT` |

**Cơ chế an toàn đặc biệt trong `schema.sql`:**
- Trigger `on_auth_user_created` tự động khởi tạo `profiles` với `role = 'user'`; người dùng không thể tự `INSERT`/`UPDATE` bảng `profiles` để nâng quyền.
- Hàm RPC `public.admin_set_user_role(target_user_id, requested_role)` kiểm tra `current_user_is_admin()` và **từ chối hạ quyền nếu tài khoản mục tiêu là quản trị viên cuối cùng** (`errcode = '23514'`), ngăn rủi ro khóa trắng quyền quản trị hệ thống.

---

## 5. Tổ Chức Tệp Tin CSDL & Công Cụ Quản Lý Dữ Liệu

```text
nhom10-65httt/
├── docs/
│   └── thiet_ke_csdl_va_quan_ly_du_lieu.md      # Báo cáo phân tích thiết kế CSDL & kết quả kiểm định thực tế
└── src/
    ├── database/
    │   ├── README.md                            # Tài liệu kiến trúc CSDL & hướng dẫn vận hành (tệp này)
    │   └── supabase/
    │       ├── schema.sql                       # Lược đồ chính, RLS, Trigger Auth & RPC phân quyền
    │       ├── data_integrity.sql               # Bảng data_import_logs, ràng buộc CHECK, Index & Trigger chuẩn hóa
    │       ├── data_quality_checks.sql          # Các View chẩn đoán chất lượng dữ liệu (v_data_inventory_overview, v_data_quality_audit)
    │       ├── estimated_hotel_data.sql         # Bổ sung thuộc tính ước tính có gắn nhãn estimated_fields
    │       ├── estimated_price_history.sql      # Chuỗi snapshot ước tính 11 tháng phục vụ biểu đồ xu hướng
    │       └── estimated_performance_data.sql   # Dữ liệu vận hành ước tính 12 tháng (gắn nhãn ƯỚC TÍNH)
    └── backend/
        ├── db-tools.js                          # CLI quản lý dữ liệu: check, stats, backup, validate-file
        ├── import-hcmc-hotels.js                # Công cụ nạp danh mục cơ sở lưu trú mở TP.HCM
        ├── ingest-prices.js                     # Công cụ nạp snapshot giá JSON bằng service_role
        ├── modules/
        │   ├── data-quality.js                  # 27 quy tắc kiểm định chất lượng dữ liệu, profiling & pre-ingest check
        │   └── supabase-rest.js                 # Client PostgREST thuần fetch (tương thích Node.js 18/20/22+)
        ├── data/
        │   ├── hcmc-lodging-register.json       # Dữ liệu mở Sở Du lịch TP.HCM (308 dòng, 293 cơ sở duy nhất)
        │   └── sample-price-ingest.json         # Tệp mẫu minh họa kiểm tra lỗi trước khi nạp giá
        └── tests/
            └── data-quality.test.js             # Bộ unit test tự động cho 27 quy tắc chất lượng dữ liệu
```

---

## 6. Hướng Dẫn Sử Dụng Bộ Công Cụ Quản Lý Dữ Liệu (`db-tools.js`)

Công cụ tự động đọc thông tin kết nối từ `src/backend/.env` (hoặc dùng khóa đọc từ `src/frontend/.env.local` cho các tác vụ chỉ đọc). Mở Terminal tại `nhom10-65httt/src/backend`:

```powershell
# 1. Cài đặt phụ thuộc và chạy bộ kiểm thử đơn vị (8 unit tests)
npm install
npm test

# 2. Kiểm tra toàn diện 27 quy tắc chất lượng dữ liệu trên Supabase đang chạy
npm run db:check
# Xuất kèm báo cáo Markdown hoặc JSON:
npm run db:check -- --md reports/quality-report.md --json reports/quality-report.json

# 3. Xem hồ sơ thống kê dữ liệu (phân bố 21 thành phố, hạng sao, tỷ lệ thực/ước tính, KPI tổng)
npm run db:stats

# 4. Sao lưu toàn bộ 3 bảng nghiệp vụ ra JSON + CSV UTF-8 BOM kèm mã băm SHA-256 (manifest.json)
npm run db:backup

# 5. Kiểm tra trước (dry-run) tệp JSON giá phòng trước khi chạy npm run ingest
npm run db:validate-file -- data/sample-price-ingest.json
```

*(Khi đã cấu hình `SUPABASE_SERVICE_ROLE_KEY` trong `src/backend/.env` và chạy `data_integrity.sql`, có thể thêm cờ `--log` vào các lệnh trên để lưu nhật ký kiểm định vào bảng `public.data_import_logs`.)*

---

## 7. Kết Quả Kiểm Định Thực Tế Trên CSDL Supabase Của Nhóm

Kết quả chạy `npm run db:check` và `npm run db:stats` trực tiếp trên dự án Supabase của nhóm (`50` khách sạn tại `21` thành phố, `600` snapshot giá phòng, `600` bản ghi hiệu quả vận hành theo tháng từ `2026-01` đến `2026-12`):

- **0 lỗi toàn vẹn dữ liệu mức `error` (10/10 quy tắc lỗi nghiêm trọng đều đạt 100%):** Không có bản ghi mồ côi, không có tên khách sạn trùng/gần trùng, không có snapshot trùng lặp trong ngày, không có giá âm/vượt ngưỡng, không có tháng báo cáo sai ngày `01` hay `rooms_sold > rooms_available`.
- **Tỷ lệ dữ liệu thực và ước tính được phân tách minh bạch:**
  - `room_price_snapshots`: **15** bản ghi quan sát thực từ Klook (`2,5%`) và **585** bản ghi chuỗi tham chiếu gắn nhãn `ƯỚC TÍNH` (`97,5%`).
  - `hotel_monthly_performance`: **600** bản ghi (`100%`) gắn nhãn `ƯỚC TÍNH`, chuỗi 12 tháng liên tục không đứt quãng cho cả 50 khách sạn (Occupancy tổng hợp `65,49%`, ADR `4.947.002 đ`, RevPAR `3.239.906 đ`).
- **3 cảnh báo chất lượng dữ liệu (`warning`) được công cụ phát hiện để nhóm lưu ý khi phân tích:**
  1. `H05` (`18` khách sạn): Có điểm `rating` ước tính nhưng chưa điền `rating_source_url`.
  2. `P04` (`15` snapshot từ Klook): Ghi nhận ở mức `"Giá khởi điểm (loại phòng chưa rõ)"` và chưa có `stay_date` cụ thể (`P09`).
  3. `P05` (`1` snapshot ngoại lệ): `New World Phu Quoc Resort (#308)` có 1 bản ghi giá khởi điểm `18.098.155 đ` (gấp `3,51` lần trung vị `5.150.000 đ` của khách sạn đó — phù hợp thực tế do chênh lệch giữa hạng Villa thực tế trên OTA và hạng phòng cơ sở ước tính).
