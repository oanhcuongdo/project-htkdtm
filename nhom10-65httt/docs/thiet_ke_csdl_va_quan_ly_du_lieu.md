# Báo Cáo Chuyên Đề: Phân Tích, Thiết Kế Cơ Sở Dữ Liệu Và Quản Lý Dữ Liệu Hệ Thống

- **Đề tài:** Hệ thống kinh doanh thông minh phân tích giá phòng và hiệu quả kinh doanh khách sạn
- **Nhóm thực hiện:** Nhóm 10 – Lớp 65HTTT (`nhom10-65httt`)
- **Sinh viên phụ trách:** Bùi Ngọc Tùng Sơn – MSV: `2351160546`
- **Vai trò phân công:** Phân tích và thiết kế cơ sở dữ liệu, xây dựng và quản lý dữ liệu hệ thống

---

## 1. Phân Tích Yêu Cầu Lưu Trữ Và Quản Trị Dữ Liệu

Xuất phát từ bài toán phân tích BI trong Đề cương đồ án (Mục 1.3, 3.3, 5.2 và 6), cơ sở dữ liệu của hệ thống phải giải quyết đồng thời bốn yêu cầu kỹ thuật và nghiệp vụ:

1. **Tách biệt dữ liệu giá quan sát thị trường và dữ liệu vận hành nội bộ:** Giá niêm yết/giá khởi điểm thu thập trên nền tảng trực tuyến không đồng nhất với doanh thu thực tế hay ADR vận hành của khách sạn. Do đó, CSDL không được phép gộp chung hoặc tự suy diễn doanh thu từ giá quan sát.
2. **Truy vết nguồn gốc và minh bạch hóa dữ liệu ước tính:** Mỗi dòng dữ liệu giá hoặc vận hành đều phải lưu rõ nguồn (`source_name`, `source_url`), thời điểm thu thập (`captured_at`) và đánh dấu rõ các trường ước tính (`estimated_fields` hoặc nhãn `ƯỚC TÍNH`).
3. **Hỗ trợ truy vấn phân tích đa chiều tốc độ cao cho Dashboard Web:** Đáp ứng các bộ lọc kết hợp theo thành phố, khu vực, hạng sao, loại phòng, khoảng giá và chuỗi thời gian 12 tháng qua giao diện React + PostgREST.
4. **Kiểm soát phân quyền và bảo vệ tính toàn vẹn từ tầng CSDL:** Cho phép người dùng công khai xem Dashboard phân tích nhưng chỉ tài khoản `admin` (qua Row Level Security) hoặc tiến trình nạp dữ liệu phía máy chủ (`service_role`) mới được thêm, sửa, xóa dữ liệu.

---

## 2. Thiết Kế Lược Đồ Cơ Sở Dữ Liệu Vật Lý (PostgreSQL / Supabase)

Hệ thống triển khai 5 bảng vật lý trong lược đồ `public` (kết nối với bảng xác thực `auth.users` của Supabase):

### 2.1. Danh sách các bảng trong hệ thống
1. **`public.hotels`** *(Bảng chiều khách sạn)*: Quản lý thông tin định danh, vị trí địa lý (`city`, `area`), phân khúc (`stars`, `rating`, `rating_source_url`), danh mục hạng phòng (`room_types text[]`) và danh sách các thuộc tính ước tính (`estimated_fields text[]`).
2. **`public.room_price_snapshots`** *(Bảng sự kiện giá phòng quan sát)*: Lưu từng điểm ghi nhận giá (`hotel_id`, `room_type`, `price`, `currency`, `stay_date`, `captured_at`, `source_name`, `source_url`).
3. **`public.hotel_monthly_performance`** *(Bảng sự kiện hiệu quả kinh doanh theo tháng)*: Lưu số đêm phòng khả dụng (`rooms_available`), số đêm phòng đã bán (`rooms_sold`), doanh thu phòng (`room_revenue`) theo từng `report_month` (chuẩn hóa về ngày `01` đầu tháng). Từ 3 đại lượng gốc này, hệ thống tính nhất quán các chỉ số BI:
   - **Occupancy Rate (%)** = `(rooms_sold / rooms_available) × 100`
   - **ADR (VNĐ)** = `room_revenue / rooms_sold`
   - **RevPAR (VNĐ)** = `room_revenue / rooms_available`
4. **`public.profiles`** *(Bảng phân quyền người dùng)*: Liên kết `1-1` với `auth.users(id)`, lưu vai trò `user` hoặc `admin`.
5. **`public.data_import_logs`** *(Bảng nhật ký quản lý & kiểm định dữ liệu – bổ sung trong `data_integrity.sql`)*: Ghi lại thời điểm, tên tác vụ (`db:check`, `db:backup`, `db:validate-file`, `ingest`), số dòng hợp lệ/trùng/lỗi và chi tiết JSONB phục vụ kiểm toán quy trình ETL.

### 2.2. Thiết kế ràng buộc toàn vẹn & làm sạch tự động
Bên cạnh các ràng buộc gốc trong `schema.sql`, tệp `src/database/supabase/data_integrity.sql` bổ sung lớp bảo vệ dữ liệu tự động:
- **Ràng buộc miền giá trị:** Chặn chuỗi rỗng/chỉ chứa khoảng trắng trên `name`, `city`, `room_type`, `source_name`; ép mã tiền tệ `currency` tuân thủ chuẩn ISO 4217 (`^[A-Z]{3}$`); giới hạn cận trên `price <= 500.000.000 VNĐ` để ngăn lỗi nhập thừa chữ số.
- **Trigger chuẩn hóa (`BEFORE INSERT OR UPDATE`):** Tự động `btrim` và rút gọn khoảng trắng thừa trong tên khách sạn, thành phố, khu vực, loại phòng, nguồn dữ liệu và chuyển mã tiền tệ về chữ in hoa trước khi lưu xuống đĩa.
- **Tối ưu chỉ mục (`INDEX`):** Kết hợp 7 chỉ mục chuyên biệt (gồm composite index `(city, stars)`, `(hotel_id, captured_at desc)`, `(room_type, price)`, `(hotel_id, report_month asc)`, expression index `lower(btrim(name))` và partial index trên `stay_date IS NOT NULL`).

---

## 3. Xây Dựng Quy Trình Quản Lý Và Kiểm Định Chất Lượng Dữ Liệu

Để đảm bảo dữ liệu nạp vào Supabase luôn sạch và nhất quán, hệ thống quản lý dữ liệu được xây dựng đồng bộ ở cả hai tầng:
1. **Tầng SQL trực tiếp trên Supabase (`src/database/supabase/data_quality_checks.sql`):**
   - View `public.v_data_inventory_overview`: Thống kê tức thời quy mô từng bảng và tỷ lệ phần trăm giữa dữ liệu quan sát thực tế với dữ liệu gắn nhãn `ƯỚC TÍNH`.
   - View `public.v_data_quality_audit`: Chấm điểm các quy tắc chất lượng dữ liệu ngay trong SQL Editor (bao gồm phát hiện giá ngoại lệ bằng phân vị trung vị `percentile_cont(0.5)`).
2. **Tầng CLI Backend (`src/backend/db-tools.js` & `src/backend/modules/data-quality.js`):**
   - Thiết kế **27 quy tắc kiểm định tự động** chia làm 3 mức độ (`error`, `warning`, `info`) trên cả 3 bảng:
     - Nhóm khách sạn (`H01`–`H09`): Kiểm tra thiếu tên/thành phố, phát hiện trùng tên gần đúng sau khi bỏ dấu tiếng Việt (`foldDiacritics`), kiểm tra đồng nhất chính tả tên thành phố (`TP. Hồ Chí Minh` vs `Hồ Chí Minh`), thiếu thuộc tính phân tích, thiếu URL nguồn đánh giá, khách sạn chưa có giá/vận hành.
     - Nhóm giá phòng (`P01`–`P10`): Kiểm tra khóa ngoại mồ côi, miền giá hợp lệ, trùng snapshot cùng ngày/nguồn, loại phòng chưa rõ, giá ngoại lệ lệch > 3 lần trung vị của chính khách sạn, ngày ghi nhận ở tương lai, `stay_date < captured_at`, sai mã tiền tệ.
     - Nhóm hiệu quả vận hành (`K01`–`K08`): Kiểm tra `rooms_sold <= rooms_available`, ngày đầu tháng `-01`, trùng kỳ tháng, **phát hiện đứt quãng chuỗi tháng** (`K05`), công suất bất thường ngoài khoảng `20%–98%` (`K06`) và độ lệch giữa `ADR` vận hành với giá snapshot trung bình (`K07`).
   - Hỗ trợ **kiểm tra trước tệp nạp giá (`db:validate-file`)** kèm gợi ý tên khách sạn gần giống nếu gõ sai dấu, và **sao lưu định kỳ (`db:backup`)** xuất toàn bộ dữ liệu ra JSON + CSV (UTF-8 BOM mở chuẩn tiếng Việt trên Excel) kèm tệp `manifest.json` chứa mã băm toàn vẹn `SHA-256`.
   - Đi kèm bộ **8 kiểm thử đơn vị tự động (`npm test`)** xác minh chính xác toàn bộ hàm chuẩn hóa tiếng Việt, thuật toán phát hiện lỗi và công thức tính KPI.

---

## 4. Báo Cáo Kết Quả Kiểm Định Thực Tế Trên CSDL Hiện Hành Của Nhóm

Thực hiện chạy công cụ kiểm định trực tiếp trên CSDL Supabase của nhóm (`slavmweyqlmvkoxrpelh.supabase.co`):

### 4.1. Thống kê quy mô và cấu trúc nguồn dữ liệu
| Bảng dữ liệu | Tổng số bản ghi | Dữ liệu quan sát thực | Dữ liệu gắn nhãn ước tính | Phạm vi bao phủ |
| :--- | :---: | :---: | :---: | :--- |
| `public.hotels` | **50** | 0 *(danh mục gốc kết hợp thuộc tính bổ sung)* | 50 (`100%` có `estimated_fields`) | 21 tỉnh/thành phố (44 KS 5 sao, 6 KS 4 sao) |
| `public.room_price_snapshots` | **600** | **15** (`2,5%` – thu thập từ Klook) | **585** (`97,5%` – tham chiếu & chuỗi 11 tháng) | 20 phân loại phòng (`2026-01-07` → `2026-12-07`), trung vị `4.800.000 đ` |
| `public.hotel_monthly_performance` | **600** | 0 | **600** (`100%` – minh họa vận hành) | Đủ 12 tháng (`2026-01` → `2026-12`) × 50 khách sạn |

### 4.2. Đánh giá chất lượng dữ liệu (27 quy tắc kiểm định)
- **Mức Lỗi nghiêm trọng (`error`): `0` vi phạm** (đạt tuyệt đối 10/10 quy tắc toàn vẹn cấu trúc, khóa ngoại, chống trùng lặp và miền giá trị).
- **Mức Cảnh báo nghiệp vụ (`warning`): `3` phát hiện cần ghi nhận trong báo cáo phân tích BI:**
  1. **Thiếu liên kết nguồn điểm đánh giá (`H05` – 18 khách sạn):** Có điểm `rating` nhưng `rating_source_url` đang để trống (do điểm đánh giá thuộc nhóm trường ước tính ban đầu).
  2. **Snapshot giá khởi điểm chưa tách hạng phòng cụ thể (`P04` – 15 bản ghi):** 15 bản ghi thu thập từ trang danh sách Klook có `room_type = "Giá khởi điểm (loại phòng chưa rõ)"` và `stay_date = NULL` (`P09`); khi phân tích so sánh theo từng hạng phòng cụ thể cần lọc tách nhóm này để tránh sai lệch.
  3. **Điểm giá ngoại lệ theo khách sạn (`P05` – 1 bản ghi):** Tại `New World Phu Quoc Resort (#308)`, bản ghi giá khởi điểm thực tế trên Klook (`18.098.155 đ` – dòng Villa nghỉ dưỡng) cao gấp `3,51` lần mức trung vị chuỗi giá ước tính (`5.150.000 đ`). Việc phát hiện điểm này giúp nhóm giải thích rõ sự khác biệt giữa phân khúc Villa thực tế và mức giá ước tính theo hạng sao trung bình.
