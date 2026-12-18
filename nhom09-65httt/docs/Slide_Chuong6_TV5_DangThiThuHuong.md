# SLIDE CHƯƠNG 6 (BẢN RÚT GỌN CHO CANVA)

> Mẹo dán vào Canva: Chỉ copy phần **Nội dung trên Slide** (tối đa 4–5 gạch đầu dòng ngắn để chừa chỗ cho ảnh chụp màn hình). Phần **Gợi ý nói** dùng để đọc khi thuyết trình.

---

## Slide 1: Kiến trúc ứng dụng Web FastAPI

**Nội dung trên Slide:**
- Giao diện SPA (HTML5 / Tailwind CSS) – không tạo link bấm được
- Backend REST API (FastAPI – 7 endpoints)
- Lõi xử lý offline trên chuỗi ký tự (core.py)
- Kết nối trực tiếp ML (TV3), NLP (TV2), BI (TV4)

*(Chèn Hình 6.1: Sơ đồ kiến trúc hệ thống)*

**Gợi ý nói:** Web App được thiết kế tách lớp SPA và FastAPI, toàn bộ luồng phân tích chạy offline trên chuỗi ký tự và tích hợp kết quả từ TV2, TV3, TV4.

---

## Slide 2: Phân hệ Tra cứu URL offline & XAI

**Nội dung trên Slide:**
- Lớp 1 (Rule-based): Whitelist TV3 (804 miền) & Blacklist PhishTank TV1 (2.683 miền)
- Lớp 2 (ML): Trích xuất 33 đặc trưng lexical
- Giải thích AI (XAI): Biểu đồ % đóng góp từng đặc trưng
- 3 nhóm kết quả: Mức nghi ngờ – Bằng chứng – Khuyến cáo
- Xuất Nhật ký phiên (CSV / JSON đã defang)

*(Chèn ảnh chụp màn hình Tab Tra cứu URL)*

**Gợi ý nói:** Khi nhập URL, hệ thống kiểm tra 2 lớp offline, hiển thị biểu đồ XAI giải thích lý do cảnh báo và cho phép tải nhật ký phiên làm bằng chứng.

---

## Slide 3: Phân tích tin nhắn / bài viết (NLP)

**Nội dung trên Slide:**
- Hỗ trợ dán nội dung SMS, Zalo, Email hoặc chọn mẫu thử
- Quy trình xử lý 3 bước:
  1. Chấm điểm dấu hiệu lừa đảo & rủi ro tổng hợp
  2. Tự động tách và quét link ẩn bằng mô hình URL
  3. Gợi ý nhóm thủ đoạn (Top 3 + mã BCA) & trích xuất thực thể (NER)
- Làm nổi bật từ khóa giải thích quyết định phân loại

*(Chèn ảnh chụp Tab Phân tích tin nhắn)*

**Gợi ý nói:** Người dùng có thể dán nguyên đoạn tin nhắn nghi ngờ để hệ thống chấm rủi ro, tự động quét link ẩn bên trong và gợi ý nhóm thủ đoạn kèm tổ chức bị giả mạo.

---

## Slide 4: Kho bản tin cảnh báo có bộ lọc

**Nội dung trên Slide:**
- Nguồn dữ liệu: 247 bài báo chí chính thống (đã khử trùng lặp SimHash 64-bit)
- Bộ lọc đa tiêu chí: Từ khóa, tháng, nguồn tin, nhóm thủ đoạn, tổ chức giả mạo, độ tin cậy
- Tùy chọn lọc trùng lặp SimHash & loại bài không phải lừa đảo
- Xem chi tiết toàn văn và xuất kết quả lọc ra CSV

*(Chèn ảnh chụp Tab Kho bản tin cảnh báo)*

**Gợi ý nói:** Phân hệ Kho bản tin giúp tra cứu nhanh các bài cảnh báo chính thống theo nhiều tiêu chí lọc và xuất trực tiếp ra file CSV.

---

## Slide 5: Tích hợp Dashboard BI & Apache Superset

**Nội dung trên Slide:**
- Nhúng trực tiếp Apache Superset (cổng 8088)
- Kết nối PostgreSQL (9 bảng, 4 view BI)
- 4 trang biểu đồ: Xu hướng – Kịch bản – AI Quality – URL Lexical
- Bảng đối soát dữ liệu: Khớp 100% CSDL

*(Chèn ảnh chụp Tab Dashboard BI / Superset)*

**Gợi ý nói:** Phân hệ Dashboard BI nhúng trực tiếp Apache Superset và hiển thị 4 trang biểu đồ cùng bảng đối soát số liệu giữa CSDL và báo cáo.

---

## Slide 6: Kiểm thử an toàn mạng & Kết quả KPIs

**Nội dung trên Slide:**
- Kiểm thử tự động (test_network_safety.py):
  - 5/5 test đạt (OK)
  - 0 HTTP request ra ngoài
  - 0 DNS / socket call • 0 import thư viện mạng
- Đối chiếu KPIs Mục 9 Đề cương:
  - Hoàn thành 100% hạng mục Web App, ML/NLP, BI & Audit Log
  - Đảm bảo an toàn truyền thông (không khẳng định 100%)

**Gợi ý nói:** Kết quả unittest chứng minh hệ thống đạt 5/5 ca kiểm thử với 0 kết nối mạng ra ngoài và đáp ứng đầy đủ các KPIs đề ra trong Đề cương.
