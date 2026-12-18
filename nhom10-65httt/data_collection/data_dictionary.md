# Từ điển dữ liệu

Theo `src/database/supabase/schema.sql` của nhóm và các tệp trong `processed/`.

## Bảng `hotels` (Supabase)

| Cột | Kiểu | Bắt buộc | Ý nghĩa | Nguồn |
| :--- | :--- | :-: | :--- | :--- |
| id | bigint | Có | Khóa chính tự tăng | Hệ thống |
| name | text, duy nhất | Có | Tên cơ sở lưu trú | Nguồn 1 hoặc nhập tay |
| city | text | Có | Thành phố | Nguồn 1 gán "TP. Hồ Chí Minh" |
| area | text | Không | Quận/khu vực | Ước tính nếu có trong `estimated_fields` |
| stars | smallint 1–5 | Không | Hạng sao | Ước tính nếu có trong `estimated_fields` |
| rating | numeric 0–5 | Không | Điểm đánh giá | Ước tính / `rating_source_url` |
| rating_source_url | text | Không | Đường dẫn nguồn điểm đánh giá | |
| image_url | text | Không | Ảnh minh họa | |
| room_types | text[] | Có (mặc định rỗng) | Danh sách loại phòng | Ước tính |
| estimated_fields | text[] | Có (mặc định rỗng) | Tên các cột là giá trị ước tính | Hệ thống |
| created_at | timestamptz | Có | Thời điểm tạo | Hệ thống |

## Bảng `room_price_snapshots` (Supabase)

| Cột | Kiểu | Bắt buộc | Ý nghĩa | Đơn vị |
| :--- | :--- | :-: | :--- | :--- |
| id | bigint | Có | Khóa chính | |
| hotel_id | bigint → hotels.id | Có | Khách sạn | |
| room_type | text | Có | Loại phòng | |
| price | numeric(12,2) > 0 | Có | Giá quan sát 1 đêm | VND |
| currency | text | Có | Đơn vị tiền tệ | Mặc định VND |
| stay_date | date | Không | Ngày lưu trú | YYYY-MM-DD |
| captured_at | timestamptz | Có | Thời điểm ghi nhận giá | |
| source_name | text | Có | Nguồn / nhãn ước tính | |
| source_url | text | Không | Đường dẫn trang đã xem | |
| created_at | timestamptz | Có | Thời điểm nạp | |

## Bảng `hotel_monthly_performance` (Supabase, dữ liệu ước tính)

| Cột | Kiểu | Bắt buộc | Ý nghĩa |
| :--- | :--- | :-: | :--- |
| hotel_id | bigint → hotels.id | Có | Khách sạn |
| report_month | date (ngày 01) | Có | Tháng báo cáo |
| rooms_available | integer > 0 | Có | Số phòng sẵn có trong tháng |
| rooms_sold | integer, ≤ rooms_available | Có | Số phòng đã bán |
| room_revenue | numeric(14,2) | Có | Doanh thu phòng (VND) |
| source_name | text | Có | Nguồn / nhãn ước tính |

KPI suy ra: Occupancy = rooms_sold / rooms_available; ADR = room_revenue / rooms_sold; RevPAR = room_revenue / rooms_available.

## Tệp `processed/hcmc_hotels_clean.csv`

| Cột | Ý nghĩa |
| :--- | :--- |
| name | Tên sau chuẩn hóa khoảng trắng, Unicode NFC (khớp `hotels.name`) |
| display_name | Tên viết hoa chữ cái đầu, để hiển thị |
| city | TP. Hồ Chí Minh |
| parent_company | Đơn vị chủ quản (`trucThuoc`) |
| type | Loại hình (`moTa`) |
| source_row | Số thứ tự dòng trong tệp nguồn |
| duplicate_count | Số dòng trùng đã gộp vào dòng này |
| source_name, source_updated_at | Nguồn và ngày cập nhật nguồn |
| near_duplicate_flag | 1 = có tên gần trùng cần kiểm tra thủ công |

## Tệp `raw/price_collection.xlsx` (thu thập thủ công)

| Cột | Ánh xạ `room_price_snapshots` |
| :--- | :--- |
| hotel | hotel_id (qua hotels.name) |
| roomType | room_type |
| price + taxFee | price |
| stayDate | stay_date |
| observedDate | captured_at |
| channel | source_name |
| url | source_url |
| city, area, stars, rating, guests, cancellation, note | Lưu tham khảo, không nạp |
