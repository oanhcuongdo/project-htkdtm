# Phân Hệ Backend API (FastAPI) — Kết Nối CSDL & React Frontend

Thư mục `src/backend/` cung cấp **REST API Server (FastAPI)** đóng vai trò cầu nối giữa:
1. **Cơ sở dữ liệu PostgreSQL (`ceramic_bi_db`)**: 13 bảng OLTP ERD chuẩn 3NF và 8 bảng OLAP Star Schema (`src/database/`), kèm cơ chế tự động đồng bộ với Kho dữ liệu tích hợp (`data/integrated/*.csv` – 37.216 bản ghi) và kết quả AI/NLP (`src/ai_nlp/outputs/`).
2. **Giao diện Web Dashboard BI & Hỗ trợ Quyết định (`src/frontend/`)**: 4 Dashboard BI và Module Đề xuất đặt hàng (DSS).

---

## 1. Cấu Trúc Thư Mục `src/backend/`

- `app.py`: Khởi tạo ứng dụng FastAPI, cấu hình CORS và định nghĩa toàn bộ REST API endpoints (`/api/*`).
- `database.py`: Quản lý kết nối PostgreSQL (`ceramic_bi_db`) và truy vấn đồng bộ 21 bảng OLTP/OLAP với kho dữ liệu tích hợp `data/integrated/`.
- `services.py`: Xử lý nghiệp vụ cho 4 Dashboard BI, suy luận AI/NLP thời gian thực (`CeramicSentimentModel` + ABSA) và CRUD sản phẩm nội địa / lưu kế hoạch đặt hàng (`order_recommendations`).
- `schemas.py`: Các mô hình dữ liệu Pydantic v2 đồng bộ kiểu dữ liệu với TypeScript ở Frontend.
- `config.py`: Đọc cấu hình kết nối từ biến môi trường hoặc file `.env`.
- `tests/test_backend_api.py`: Bộ kiểm thử tự động toàn bộ REST API endpoints bằng `pytest`.

---

## 2. Danh Mục REST API Endpoints Chính

| Phương thức | Endpoint | Mô tả chức năng |
| :---: | :--- | :--- |
| `GET` | `/api/health` | Kiểm tra trạng thái Backend và kết nối CSDL PostgreSQL / Kho dữ liệu tích hợp |
| `GET` | `/api/database/schema` | Lấy thông tin cấu trúc và số bản ghi thực tế của **21 bảng** (13 OLTP + 8 OLAP Star Schema) |
| `GET` | `/api/database/tables/{table_name}` | Truy vấn trực tiếp dữ liệu từ bảng CSDL (`countries`, `trade_statistics`, `supplier_products`,...) |
| `GET` | `/api/dashboard/bootstrap` | Nạp toàn bộ dữ liệu khởi tạo cho 4 Dashboard BI & DSS trong 1 lượt gọi |
| `GET` | `/api/market/overview` | Dữ liệu Dashboard 1: Tổng quan thị trường, 640 bản ghi Star Schema & thị phần đối thủ |
| `GET` | `/api/market/ranking` | Bảng xếp hạng tiềm năng 224 quốc gia/vùng lãnh thổ từ UN Comtrade & ITC Trade Map |
| `GET` | `/api/taste/overview` | Dữ liệu Dashboard 2: Hồ sơ thị hiếu 8 thị trường, tổ hợp thuộc tính & từ khóa bứt phá |
| `GET` | `/api/sentiment/overview` | Dữ liệu Dashboard 3: Phân bố cảm xúc, khía cạnh khen/chê ABSA & độ chính xác mô hình AI/NLP |
| `POST` | `/api/sentiment/analyze` | Phân tích trực tiếp nhận xét khách hàng mới bằng mô hình AI/NLP (`CalibratedLinearSVC` + ABSA) |
| `GET` | `/api/suppliers` | Dữ liệu Dashboard 4: Danh sách nhà cung cấp gốm sứ nội địa Việt Nam |
| `GET` | `/api/products` | Danh sách sản phẩm nội địa kèm giá nhập, MOQ, công suất và điểm khớp thị trường |
| `POST` | `/api/products` | Thêm mới sản phẩm gốm sứ nội địa và đồng bộ xuống CSDL |
| `PUT` | `/api/products/{product_id}` | Cập nhật thông số sản phẩm gốm sứ nội địa |
| `DELETE` | `/api/products/{product_id}` | Xóa sản phẩm khỏi danh mục quản lý |
| `GET` | `/api/recommendations` | Lấy lịch sử các kế hoạch đặt hàng xuất khẩu đã lưu trong bảng `order_recommendations` |
| `POST` | `/api/recommendations/save` | Lưu kế hoạch đặt hàng xuất khẩu mới từ màn hình DSS vào bảng `order_recommendations` |

---

## 3. Hướng Dẫn Chạy Backend Server

Mở Terminal / PowerShell tại thư mục `nhom06-65httt`:

```powershell
cd nhom06-65httt
$env:PYTHONPATH = "."
py -m src.backend --port 8000 --reload
```

- **Swagger UI (Tài liệu API tương tác):** `http://localhost:8000/docs`
- **Health Check:** `http://localhost:8000/api/health`
