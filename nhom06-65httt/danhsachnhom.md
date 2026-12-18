# Danh Sách Nhóm Và Phân Công Nhiệm Vụ

## 1. Thông Tin Chung

- **Tên nhóm:** nhom06-65httt
- **Tên lớp học phần:** Hệ thống kinh doanh thông minh
- **Tên đề tài:** Xây dựng hệ thống BI phân tích thị hiếu tiêu dùng quốc tế và hỗ trợ ra quyết định đặt hàng xuất khẩu gốm sứ Việt Nam
- **Giảng viên hướng dẫn:** ThS. Đỗ Oanh Cường

---

## 2. Danh Sách Thành Viên

| STT | Họ và Tên             | Mã Sinh Viên | Lớp Sinh Hoạt | Vai Trò       | Nhiệm Vụ Phân Công                                                        | Tỷ Lệ Đóng Góp (%) | Email                            |
| :-: | :----------------------- | :------------: | :-------------: | :------------- | :---------------------------------------------------------------------------- | :---------------------: | :------------------------------- |
|  1  | Trần Mai Ngọc Anh      |   2351160504   |     65HTTT     | Nhóm trưởng | **Phân tích hệ thống – Cơ sở dữ liệu –Backend - Tích hợp** |           25%           | Tranmaingocanh1999.btf@gmail.com |
|  2  | Trần Thị Thùy Dương |   2351160513   |     65HTTT     | Thành viên   | **Thu thập và xử lý dữ liệu**                                     |           25%           | tranduong9125@gmail.com          |
|  3  | Nguyễn Thế Nguyên     |   2351160539   |     65HTTT     | Thành viên   | **Phân tích thị hiếu và thị trường bằng AI**                   |           25%           | nguyenthenguyen01222@gmail.com   |
|  4  | Hồ Sỹ Trung            |   2351160560   |     65HTTT     | Thành viên   | **Frontend – Dashboard BI – Hỗ trợ quyết định**                  |           25%           | trunghosy152@gmail.com           |

---

## 3. Cấu Trúc Mã Nguồn Trong Thư Mục Nhóm

```text
nhom06-65httt/
├── danhsachnhom.md        # Thông tin nhóm, phân công và hướng dẫn chạy hệ thống
├── data/                  # Kho dữ liệu: raw/, processed/, quarantine/, integrated/ (37.216 bản ghi)
├── docs/                  # Tài liệu phân tích nghiệp vụ, ERD, Star Schema, báo cáo đồ án
└── src/                   # Toàn bộ mã nguồn dự án
    ├── database/          # Script SQL khởi tạo 13 bảng OLTP ERD & 8 bảng OLAP Star Schema
    ├── etl/               # Pipeline thu thập, chuẩn hóa dữ liệu & db_loader.py nạp PostgreSQL
    ├── ai_nlp/            # Mô hình AI/NLP phân loại cảm xúc (CalibratedLinearSVC) & trích xuất khía cạnh ABSA
    ├── backend/           # FastAPI Backend REST API kết nối CSDL PostgreSQL / AI-NLP với Frontend
    └── frontend/          # Website React + TypeScript + Vite (4 Dashboard BI & Module DSS Đề xuất đặt hàng)
```

---

## 4. Hướng Dẫn Cài Đặt Và Thực Thi Mã Nguồn

### 4.1. Môi trường yêu cầu

- **Hệ điều hành:** Windows 10/11, macOS hoặc Ubuntu 22.04+
- **Nền tảng thực thi:** Python >= 3.10, Node.js >= 18.x
- **Cơ sở dữ liệu:** PostgreSQL >= 15 (`ceramic_bi_db`)

### 4.2. Các bước cài đặt và khởi chạy

1. **Bước 1: Khởi tạo CSDL PostgreSQL và nạp dữ liệu sạch (`37.216` bản ghi vào 21 bảng OLTP & Star Schema)**
   ```powershell
   py nhom06-65httt\src\etl\db_loader.py --password "MAT_KHAU_POSTGRES_CUA_BAN"
   ```
2. **Bước 2: Khởi chạy FastAPI Backend Server (Cổng `8000`)**
   ```powershell
   cd nhom06-65httt
   $env:PYTHONPATH = "."
   py -m src.backend --port 8000 --reload
   ```
   *(Tài liệu Swagger API tương tác: `http://localhost:8000/docs`)*
3. **Bước 3: Khởi chạy Giao diện React Frontend (Cổng `5173`)**
   ```powershell
   cd nhom06-65httt\src\frontend
   npm install
   npm run dev
   ```
   *(Truy cập giao diện hệ thống BI & DSS tại: `http://localhost:5173`)*
