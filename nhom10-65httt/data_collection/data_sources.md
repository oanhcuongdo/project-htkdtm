# Khảo sát nguồn dữ liệu

Tiêu chí lựa chọn (Đề cương mục 4): truy cập hợp pháp, có điều khoản sử dụng rõ ràng, có nguồn gốc và thời điểm.

## Nguồn đang sử dụng trong hệ thống

| STT | Nguồn | Đường dẫn | Dữ liệu | Thời điểm | Giấy phép | Trạng thái |
| :-: | :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | Danh mục cơ sở lưu trú du lịch – Sở Du lịch TP.HCM (Cổng dữ liệu mở TP.HCM) | [opendata.hochiminhcity.gov.vn](https://opendata.hochiminhcity.gov.vn/dataset/d%E1%BB%AF-li%E1%BB%87u-c%C3%A1c-c%C6%A1-s%E1%BB%9F-l%C6%B0u-tr%C3%BA-du-l%E1%BB%8Bch/resource/af3bd2c3-819f-49f5-8f79-3e62a2a9ae13) | Tên cơ sở, đơn vị chủ quản, loại hình | Nguồn cập nhật 22/04/2025; snapshot 06/12/2026 | CC0 (theo OpenScience.vn) | Đã dùng: `src/backend/data/hcmc-lodging-register.json` |
| 2 | Dữ liệu ước tính của nhóm | `src/database/supabase/estimated_*.sql` | Khu vực, hạng sao, loại phòng, giá tham khảo, KPI vận hành | Tạo khi chạy script | Nội bộ | Đã dùng, có nhãn `estimated_fields` / `source_name` |

## Nguồn đã khảo sát cho giá phòng

| STT | Nguồn | Dữ liệu có thể lấy | Hạn chế | Kết luận |
| :-: | :--- | :--- | :--- | :--- |
| 3 | Booking.com | Giá theo ngày lưu trú, loại phòng, điều kiện hủy, điểm đánh giá | Điều khoản cấm thu thập tự động | Chỉ ghi nhận thủ công, quy mô nhỏ (`raw/price_collection.xlsx`) |
| 4 | Agoda / Traveloka | Tương tự Booking.com | Điều khoản cấm thu thập tự động | Như trên |
| 5 | Website chính thức của khách sạn | Loại phòng, tiện ích, giá niêm yết | Không đồng nhất định dạng | Dùng để đối chiếu |

## Giới hạn

- Nguồn 1 không có địa chỉ, hạng sao, loại phòng, giá, doanh thu, công suất. Không suy ra các trường này từ nguồn 1.
- Giá quan sát trên nền tảng đặt phòng không phải doanh thu hay giá giao dịch thực tế (Đề cương mục 3.3).
- Nhóm không có dữ liệu vận hành nội bộ; Occupancy, ADR thực tế, RevPAR trong hệ thống là ước tính.
