# Apache Superset BI assets

- `init_connection.py`: Script khởi tạo và kiểm tra kết nối PostgreSQL Data
  Warehouse (`postgres_db:5432`) cho Apache Superset, xác minh 5 bảng Star
  Schema và 12 Semantic Views (kèm kiểm tra cột `user_id` cho RLS). Hỗ trợ
  chạy trực tiếp trong container (`docker exec htkdtm_superset python /app/finance_bi/init_connection.py`),
  chế độ `--check-only`, `--apply-metrics-sql`, `--sync-datasets`, hoặc qua
  Superset REST API (`--via-api`).
- `datasets.sql`: 8 câu truy vấn SQL tạo Virtual Datasets chuẩn hóa trực tiếp
  từ Star Schema (`fact_transactions`, `dim_*`, `ai_spending_forecast`), giữ
  cột `user_id` phục vụ RLS và loại trừ chuyển tiền nội bộ.
- `metrics_definition.yaml`: Đặc tả tập trung 10 Calculated Columns và 16 Core
  Metrics (Tổng thu, Tổng chi, Dòng tiền ròng, Tỷ lệ tiết kiệm, Tỷ trọng danh
  mục, So sánh thực tế vs dự báo AI, Tỷ lệ bất thường...) kèm định dạng D3.
- `metrics.sql`: Tầng ngữ nghĩa bổ sung gồm 4 view `vw_bi_*` chạy sau
  `init_database.sql` và `04_semantic_views.sql`.
- `dashboards/`: Bản mô tả JSON của 3 dashboard được xuất từ quá trình
  provisioning của nhóm. Đây là bản mô tả dashboard của dự án, không phải gói
  ZIP native để nạp trực tiếp bằng nút Import Dashboard của Superset.

Khi Superset khởi chạy, `entrypoint.sh` lần lượt chạy `init_connection.py` và
`provision_superset.py` để khởi tạo/cập nhật kết nối PostgreSQL, áp dụng
`metrics.sql`, đồng bộ 12 semantic datasets, charts và 3 dashboards. Muốn chuyển
dashboard native giữa hai instance, dùng chức năng Export / Import của Superset
để tạo gói ZIP; không đổi phần mở rộng JSON thành ZIP.

Superset kết nối bằng host Docker service `postgres_db` trong Compose (cổng nội
bộ `5432`). Nếu chạy ngoài Docker, dùng `localhost` và cổng publish
`POSTGRES_PORT`. Xem hướng dẫn chi tiết tại `docs/superset_connection_guide.md`.
