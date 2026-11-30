# Thư mục lưu trữ mã nguồn Backend, ETL Pipeline và Dịch vụ AI

## Phân công phụ trách
- **Thu thập Email & Sao kê:** Trần Minh Giang
- **Telegram Bot OCR & Khử trùng lặp:** Nguyễn Thu Giang
- **Mô hình AI (NLP, Anomaly, Prophet) & API:** Trương Quốc Thái

## Cấu trúc thư mục:
- `ingestion/`: Các module thu thập dữ liệu (Email, CSV/PDF, Telegram Bot)
- `etl_pipeline/`: Làm sạch, chuẩn hóa, khử trùng lặp và nạp kho dữ liệu
- `ai_service/`: Mô hình phân loại tiếng Việt, phát hiện bất thường, dự báo chuỗi thời gian
- `api/`: RESTful API phát triển bằng FastAPI
- `scheduler/`: Kịch bản lập lịch chạy batch tự động
- `notification/`: Gửi cảnh báo Telegram và báo cáo định kỳ

## Thu thập email và sao kê

- **Email:** cấu hình `IMAP_SERVER`, `IMAP_EMAIL` và `IMAP_APP_PASSWORD` trong `.env`. Với Gmail, dùng App Password. Bộ thu thập chỉ mở `INBOX` ở chế độ chỉ đọc, quét tối đa 50 email chưa đọc mỗi 15 phút và chỉ đưa email mới (theo `Message-ID`) vào ETL.
- **Tải sao kê:** gửi file `.csv`, `.xlsx`, `.xls` hoặc `.pdf` tới `POST /api/v1/ingestion/upload-statement`. Parser bảng nhận CSV UTF-8/Windows-1258 với dấu phẩy, chấm phẩy, tab hoặc `|`; ngày sai định dạng bị bỏ qua thay vì gán ngày hiện tại.
- **PDF:** parser trích xuất bảng văn bản bằng `pdfplumber`; PDF scan dạng ảnh cần OCR riêng và hiện không được hỗ trợ bởi endpoint sao kê.
- **Thư mục theo dõi:** đặt file vào thư mục `csv/` ở thư mục gốc dự án để backend tự quét định kỳ. Docker Compose mount thư mục này thành `/app/watch_statements`.
