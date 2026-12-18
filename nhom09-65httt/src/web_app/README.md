# Thành viên 5 – Web App tra cứu URL an toàn

Người thực hiện: Đặng Thị Thu Hương – 2351160527  
Vai trò: Web App Developer & System Integrator  
Thời hạn: 8h ngày 30/11/2026

## Chức năng

- Giao diện web hiện đại bằng FastAPI + HTML/Tailwind CSS ([server.py](server.py) & [static/index.html](static/index.html)).
- Kết hợp rule-based danh sách đen/trắng với mô hình ML của Thành viên 3, phân tích cấu trúc URL (`mo_xe`) và phát hiện link ẩn (`link_an`).
- Phân tích tin nhắn / nội dung nghi ngờ (chấm dấu hiệu + mô hình tin nhắn + NLP phân loại nhóm thủ đoạn + giải thích từ ngữ + quét link trong tin nhắn).
- Kho bản tin cảnh báo có bộ lọc đa tiêu chí, thống kê KPI và xuất CSV.
- Hiển thị điểm nghi ngờ, mức độ, bằng chứng lexical và khuyến cáo kiểm tra bổ sung.
- Hiển thị URL đã che (`hxxp`/`hxxps`, dấu `.` thành `[.]`) để không thể bấm trực tiếp.
- Tích hợp Dashboard BI của Thành viên 4 (các biểu đồ tổng hợp, bảng đối soát và Apache Superset) trong cùng ứng dụng.
- Cấm truy cập HTTP, DNS, socket hoặc URL đích trong toàn bộ luồng tra cứu.

## Cài đặt

Chạy từ thư mục `src/`:

```powershell
python -m pip install -r web_app/requirements.txt
python -m uvicorn web_app.server:app --host 127.0.0.1 --port 8000
```

Danh sách phụ thuộc trên bao gồm PyVi và scikit-learn 1.7.2. Mô hình NLP
phải được huấn luyện với phiên bản scikit-learn tương thích. Nếu xuất hiện cảnh báo
khác phiên bản hoặc lỗi `LogisticRegression` thiếu `multi_class`, sao lưu mô hình
và các dữ liệu/báo cáo NLP cần giữ, sau đó chạy `python nlp/train_baseline.py`
để tạo lại mô hình. Lệnh này ghi đè mô hình và một số tệp trong `data/nlp/`,
`reports/nlp/`; kết quả có thể khác mô hình trước đó.

Mô hình NLP huấn luyện trên bài báo và chỉ trả về một nhóm chính. Điểm dự đoán
không phải xác suất đã được kiểm chứng cho tin nhắn thực tế. Danh sách tên miền
là danh sách tham khảo tĩnh, không đảm bảo một đường dẫn an toàn.

Ứng dụng chạy tại địa chỉ do Uvicorn cung cấp, mặc định là `http://127.0.0.1:8000`.
Địa chỉ này là địa chỉ máy chủ ứng dụng; dữ liệu URL người dùng không được gửi ra ngoài.

## Cách sử dụng

1. Chọn **Tra cứu URL**.
2. Nhập URL đã che hoặc URL thuần, ví dụ:
   `hxxps://vietcombank-xacminh[.]top/login`
3. Chọn **Phân tích offline**.
4. Xem luật danh sách, mức nghi ngờ ML và bằng chứng kỹ thuật.
5. Chọn **Dashboard BI** để xem các trang phân tích của Thành viên 4.

## Tích hợp mô hình

Ứng dụng import hàm `check_url()` từ `ml_url/predict.py`. Hàm này:

- đọc mô hình `models/url_phishing_model.pkl`;
- trích xuất 33 đặc trưng lexical;
- không gửi HTTP request hoặc phân giải DNS;
- trả kết quả không khẳng định 100% URL là an toàn hay lừa đảo.

## Kiểm thử an toàn

Chạy:

```powershell
cd src
python web_app/test_network_safety.py
```

Bài kiểm thử chặn `socket.socket`, `socket.create_connection`, `socket.getaddrinfo`
và quét AST để phát hiện import mạng trong ba file tra cứu URL.

## Cấu trúc bàn giao

```text
src/web_app/
├── core.py
├── server.py
├── static/
│   └── index.html
├── message_samples.py
├── requirements.txt
├── README.md
├── test_network_safety.py
└── NETWORK_SAFETY_AUDIT.md
```

Xem nhật ký kiểm thử chi tiết tại `NETWORK_SAFETY_AUDIT.md`.
