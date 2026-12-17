# Báo Cáo Tổng Kết – Thành viên 5

## 1. Thông tin

- Họ tên: Đặng Thị Thu Hương
- Mã sinh viên: 2351160527
- Vai trò: Web App Developer & System Integrator
- Thời hạn: 8h00 ngày 30/11/2026

## 2. Mục tiêu

Xây dựng MVP tra cứu URL an toàn, kết hợp mô hình ML của Thành viên 3 và Dashboard BI của Thành viên 4, đồng thời bảo đảm luồng phân tích không truy cập URL đích.

## 3. Công việc đã triển khai

### 3.1 Web Application

- Xây dựng giao diện Streamlit cho phép người dùng nhập chuỗi URL.
- Hiển thị điểm nghi ngờ, mức độ nghi ngờ, rule-based và bằng chứng lexical.
- Hiển thị URL đã che để tránh tạo liên kết có thể bấm.
- Tích hợp tab Dashboard BI trong ứng dụng.

### 3.2 Rule-based

- Kết hợp danh sách đen và danh sách trắng.
- Cảnh báo URL sử dụng TLD nghi ngờ.
- Không sử dụng kết quả rule-based để khẳng định URL là lừa đảo tuyệt đối.

### 3.3 Tích hợp mô hình ML

- Gọi `check_url()` trong `src/ml_url/predict.py`.
- Trích xuất đặc trưng lexical offline.
- Dùng mô hình `src/models/url_phishing_model.pkl`.
- Hiển thị xác suất, mức độ và khuyến cáo kiểm tra thêm.

### 3.4 Kiểm thử an toàn

- Chặn socket, DNS và tạo kết nối trong unittest.
- Quét AST phát hiện thư viện truy cập mạng.
- Bảo đảm 0 outbound request trong luồng phân tích.
- Ghi nhật ký tại `src/web_app/NETWORK_SAFETY_AUDIT.md`.

## 4. Hướng dẫn chạy

```powershell
cd src
python -m pip install -r web_app/requirements.txt
python -m pip install -r ml_url/requirements.txt
streamlit run web_app/app.py
```

## 5. Hình thức bàn giao

- Mã nguồn ứng dụng: `src/web_app/`
- Hướng dẫn sử dụng: `src/web_app/README.md`
- Kiểm thử an toàn: `src/web_app/test_network_safety.py`
- Nhật ký an toàn: `src/web_app/NETWORK_SAFETY_AUDIT.md`
- Báo cáo tổng kết: tệp hiện tại

## 6. Trạng thái nghiệm thu

- Mã nguồn ứng dụng: **Hoàn thành**.
- Tích hợp mô hình ML: **Hoàn thành và đã kiểm thử load mô hình**.
- Rule-based danh sách đen/trắng: **Hoàn thành**.
- Giao diện hiển thị điểm nghi ngờ, bằng chứng và khuyến cáo: **Hoàn thành**.
- Tích hợp Dashboard BI: **Hoàn thành**.
- Kiểm thử an toàn mạng: **2/2 test đạt**.
- `0` exception socket/DNS phát sinh trong luồng kiểm thử.
- `0` import HTTP/network trong các file tra cứu URL được quét.

Do tính chất mô hình xác suất, ứng dụng không đưa ra kết luận an toàn/lừa đảo tuyệt đối. Điều này tuân thủ mục tiêu của bài toán.

## 7. Khuyến nghị vận hành

- Mục đích của mô hình là hỗ trợ cảnh giác, không thay thế kiểm chứng của tổ chức/cơ quan chính thức.
- Cần duy trì danh sách đen/trắng theo cơ chế rà soát định kỳ.
- Khi kết quả nghi ngờ cao, khuyến cáo người dùng tự gõ địa chỉ chính thức thay vì truy cập link được cung cấp.
