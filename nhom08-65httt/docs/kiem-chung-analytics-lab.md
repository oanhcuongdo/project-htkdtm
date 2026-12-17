# Kiểm chứng Analytics Lab (`CF-013G–H`) trên dữ liệu PostgreSQL thật

## 1. Phân công và phạm vi

- **Dương Quỳnh Trang:** Triển khai các module tính toán `src/analytics/descriptive_stats.py` (`CF-013A–C`) và `src/analytics/trend_analysis.py` (`CF-013D–F`), kèm bộ 9 unit test trên fixture.
- **Bùi Đăng Huy:** Tích hợp kết nối chỉ đọc từ `reporting.v_current_prices` trong PostgreSQL thống nhất (`cafeflow_unified`, role `cafeflow_bi_ro`) và đối chiếu độc lập kết quả bằng SQL và `statistics` (`CF-013G–H`).

> [!NOTE]
> Đây là phân tích thống kê mô tả và chỉ báo xu hướng lịch sử (`mean`, `median`, `min`, `max`, `stddev`, `MA7`, `MA14`, biến động có dấu), **không phải mô hình dự báo Machine Learning**.

## 2. Giới hạn quyền công bố dữ liệu

Theo hồ sơ quyền sử dụng nguồn [ra-soat-quyen-nguon-tin-ai.md](ra-soat-quyen-nguon-tin-ai.md), tệp PDF ICO gốc và toàn bộ bảng giá thô không được đưa lên GitHub công khai. Tài liệu này chỉ ghi lại phương pháp tái lập và kết quả kiểm chứng cấu trúc; báo cáo số liệu chi tiết của 5 chuỗi được lưu nội bộ ngoài repository.

## 3. Hướng dẫn tái lập

1. Chạy unit test ngoại tuyến của Analytics Lab:
   ```powershell
   Set-Location nhom08-65httt\src
   py -m unittest discover -s analytics -v
   ```
2. Chạy phân tích chỉ đọc trên PostgreSQL (`reporting.v_current_prices`) bằng role `cafeflow_bi_ro` (không ghi dữ liệu, không hardcode mật khẩu):
   ```powershell
   $env:CAFEFLOW_ANALYTICS_DATABASE_URL = "postgresql://cafeflow_bi_ro:<password>@127.0.0.1:55432/cafeflow_unified"
   py -m analytics.run_from_postgres
   ```
   Hoặc xuất CSV chỉ đọc từ `reporting.v_current_prices` và truyền `--csv <path>`.

## 4. Kết quả kiểm chứng

- **Unit test:** `9/9 PASS` (`0.072s`).
- **Tích hợp PostgreSQL thật (`cafeflow_unified`, `105` quan sát thuộc `5` chuỗi `i-cip`, `colombian-milds`, `other-milds`, `brazilian-naturals`, `robustas`, mỗi chuỗi `21` ngày từ `02/11/2026` đến `30/11/2026`):**
  - Mọi chuỗi đều vượt qua kiểm tra `validate_series_dataframe()` (không trộn chuỗi, không trộn đơn vị, không trùng ngày).
  - `count`, `mean`, `median`, `min_value`, `max_value` và `std_dev (ddof=1)` khớp **100%** với truy vấn SQL (`AVG`, `PERCENTILE_CONT(0.5)`, `MIN`, `MAX`, `STDDEV_SAMP`) và thư viện chuẩn Python `statistics`.
