# Nhật ký tiền xử lý: danh mục cơ sở lưu trú TP.HCM

- Nguồn: Department of Tourism, Ho Chi Minh City
- Đường dẫn: https://opendata.hochiminhcity.gov.vn/dataset/d%E1%BB%AF-li%E1%BB%87u-c%C3%A1c-c%C6%A1-s%E1%BB%9F-l%C6%B0u-tr%C3%BA-du-l%E1%BB%8Bch/resource/af3bd2c3-819f-49f5-8f79-3e62a2a9ae13
- Ngày cập nhật nguồn: 2025-04-22
- Ngày lấy snapshot: 2026-12-06T23:37:31+07:00
- Giấy phép: CC0: Public Domain (as listed in the OpenScience.vn catalog)

## Kết quả

| Chỉ số | Giá trị |
| :--- | :-: |
| Số dòng nguồn | 308 |
| Số cơ sở sau loại trùng | 293 |
| Số dòng trùng đã gộp | 15 |
| Nhóm tên gần trùng (gắn cờ, chưa gộp) | 6 |

## Vấn đề chất lượng phát hiện

| Vấn đề | Số dòng |
| :--- | :-: |
| Tên có khoảng trắng thừa | 12 |
| Thiếu đơn vị chủ quản (trucThuoc) | 1 |

## Phân loại cơ sở

| Loại (moTa) | Số cơ sở |
| :--- | :-: |
| Khách sạn | 293 |

## Tên gần trùng cần kiểm tra thủ công

- KHÁCH SẠN HOÀNG OANH / Hoàng Oanh
- KHÁCH SẠN NGỌC ANH / Ngọc Anh
- Hoàng Anh Anh / KHÁCH SẠN HOÀNG ANH ANH
- KHÁCH SẠN HOA ĐỆ NHẤT / Hoa Đệ Nhất
- KHÁCH SẠN BÔNG SEN / Bông sen
- Khách sạn Đồng Khánh / Đồng Khánh

## Quy tắc xử lý

1. Chuẩn hóa Unicode NFC, bỏ khoảng trắng đầu/cuối và khoảng trắng kép trong tên.
2. Loại trùng theo tên không phân biệt hoa thường, giữ dòng xuất hiện đầu tiên (cùng quy tắc với `src/backend/import-hcmc-hotels.js`).
3. Tên chỉ khác tiền tố "Khách sạn"/"Hotel" hoặc dấu câu được gắn cờ `near_duplicate_flag`, không tự gộp vì có thể là hai cơ sở khác nhau.
4. Không suy ra địa chỉ, hạng sao, giá phòng, doanh thu hay công suất: nguồn không có các trường này.
