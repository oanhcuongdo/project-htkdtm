# CHƯƠNG 6. ỨNG DỤNG WEB TRA CỨU AN TOÀN VÀ KIỂM THỬ HỆ THỐNG

**Người thực hiện:** Đặng Thị Thu Hương – MSV: 2351160527  
**Vai trò:** Web App Developer & System Integrator (Thành viên 5)

---

## 6.1. Kiến trúc ứng dụng Web FastAPI

Ứng dụng Web của hệ thống được xây dựng theo kiến trúc **Client–Server tách lớp (SPA + REST API)** nhằm vừa bảo đảm giao diện trực quan, phản hồi nhanh, vừa tuân thủ tuyệt đối nguyên tắc **xử lý hoàn toàn offline trên chuỗi ký tự** (không gửi HTTP request, không phân giải DNS, không mở socket tới URL đích).

Hệ thống gồm 3 thành phần chính trong thư mục `src/web_app/`:

1. **Backend REST API (`src/web_app/server.py` – FastAPI v3.0.0):**
   - Khởi chạy qua máy chủ `uvicorn` trên cổng `8501`, phục vụ giao diện SPA tại `GET /` và gắn thư mục biểu đồ BI tĩnh tại `/bi-charts`.
   - Cung cấp 7 API chuyên biệt:
     - `POST /api/analyze-url`: Phân tích URL offline 2 lớp (Rule-based + ML) và trả về kết quả đã che (defang).
     - `GET /api/url-test-suite`: Chạy bộ 6 URL kiểm thử nghiệm thu (3 lành tính, 3 nghi vấn).
     - `GET /api/message-samples`: Nạp danh sách mẫu tin nhắn thử nghiệm nhanh và mẫu thu thập.
     - `POST /api/analyze-message`: Phân tích nội dung tin nhắn/bài viết theo quy trình 3 bước (NLP + quét link ẩn).
     - `GET /api/articles` & `GET /api/articles/export`: Tra cứu, lọc đa tiêu chí kho bản tin cảnh báo và xuất CSV.
     - `GET /api/bi-summary`: Cung cấp chỉ số KPI, liên kết Apache Superset, 5 biểu đồ tổng hợp và bảng đối soát CSDL.
   - Tích hợp trực tiếp các module chuyên môn từ Thành viên 2 và Thành viên 3: `ml_url.link_an` (`check_url_day_du`), `ml_url.mo_xe` (`mo_xe_url`), `nlp.predict` (`classify_article`), `nlp.explain` (`explain_article`), `nlp.message_model` (`predict_message`, `combine_risk`), `nlp.message_signals` (`score_message`).

2. **Lõi phân tích offline (`src/web_app/core.py`):**
   - Đóng vai trò lớp xử lý nghiệp vụ dùng chung, hoàn toàn không import thư viện mạng (`requests`, `socket`, `http.client`, `urllib.request`).
   - Chuẩn hóa và che URL (`normalize_text_url`, `defang_text_url`, `defang_display_text`), tách URL trong văn bản (`extract_urls_from_text`).
   - Nạp tập **Whitelist** từ dữ liệu tên miền lành tính của Thành viên 3 (`data/ml_url/url_vn_benign_eval.csv`) kết hợp danh sách cơ quan/ngân hàng chính thống (`OFFICIAL_DOMAINS` – 804 tên miền) và **Blacklist** từ dữ liệu PhishTank của Thành viên 1 (`data/processed/url_dataset.csv` – 2.683 tên miền).
   - Tổng hợp bằng chứng lexical (`build_lexical_evidence`), đối chiếu độ quan trọng đặc trưng từ Thành viên 3 (`build_feature_importance_rows`) và tính tỷ trọng đóng góp Explainable AI (`build_xai_contributions`).

3. **Giao diện Single-Page Application (`src/web_app/static/index.html`):**
   - Xây dựng bằng HTML5, Tailwind CSS và Vanilla JavaScript, bố cục gồm thanh điều hướng bên trái (Sidebar) và 4 phân hệ chức năng chính.
   - Toàn bộ URL hiển thị trên giao diện được render dưới dạng văn bản thuần đã che (`hxxp`/`hxxps`, `.` thành `[.]`), tuyệt đối không tạo thẻ `<a href="...">` bấm được.

```mermaid
flowchart LR
    U["Người dùng (Trình duyệt)"] -->|"HTTP localhost:8501"| FE["Frontend SPA\n(static/index.html)"]
    FE -->|"REST API (JSON)"| API["Backend FastAPI\n(server.py)"]
    API --> CORE["Lõi xử lý offline\n(core.py)"]
    CORE -->|"Lớp 1: Whitelist / Blacklist"| DATA["Dữ liệu CSV TV1 & TV3"]
    API -->|"Lớp 2: ML 33 đặc trưng"| ML["ml_url (TV3)"]
    API -->|"Quy trình 3 bước"| NLP["nlp (TV2)"]
    API -->|"5 biểu đồ & Superset"| BI["bi / Superset (TV4)"]
```

*Hình 6.1: Sơ đồ kiến trúc tổng thể ứng dụng Web FastAPI – `core.py` – `index.html`*

---

## 6.2. Các phân hệ chức năng chính

### 6.2.1. Phân hệ Tra cứu URL offline
Phân hệ cho phép người dùng nhập URL thuần hoặc URL đã làm mờ (`hxxps://...[.]...`) và bấm **Phân tích offline** để nhận kết quả theo luồng 2 lớp:

- **Lớp 1 – Rule-based (Whitelist / Blacklist):** Đối chiếu tên miền gốc với tập Whitelist chính thống (giảm báo động nhầm *False Positive*) và tập Blacklist PhishTank từ CSDL Thành viên 1; đồng thời cảnh báo các đuôi tên miền rủi ro cao (`.top`, `.xyz`, `.cfd`, `.tk`, `.work`, ...).
- **Lớp 2 – Mô hình Học máy (ML Inference):** Trích xuất 33 đặc trưng lexical và nạp mô hình `models/url_phishing_model.pkl` của Thành viên 3 để tính xác suất nghi ngờ.
- **Mổ xẻ cấu trúc link & Phát hiện link ẩn:** Hiển thị chi tiết từng thành phần của URL (giao thức, subdomain, tên miền chính, TLD, đường dẫn, tham số) thông qua `mo_xe_url` và phát hiện các dấu hiệu che giấu địa chỉ trong chuỗi.
- **Giải thích trực quan kết quả AI (Explainable AI):** Hiển thị biểu đồ thanh ngang tỷ trọng đóng góp (%) của từng đặc trưng kích hoạt (ví dụ: *Độ hỗn loạn tên miền*, *Tỷ lệ ký tự đặc biệt cao*, *Từ khóa nhạy cảm*, *TLD rủi ro cao*, *Giả mạo thương hiệu ngoài domain*) cùng bảng đối chiếu 33 đặc trưng với độ quan trọng của mô hình Thành viên 3.
- **Khung kết quả 3 nhóm & Nhật ký phiên (Session Audit Log):** Trả về (1) Mức độ nghi ngờ kèm nhãn cảnh báo *"Nghi ngờ / Cần kiểm tra thêm"* (không khẳng định 100%), (2) Bằng chứng kỹ thuật, (3) Khuyến cáo đối chiếu kênh chính thức (`canhbao[.]khonggianmang[.]vn`, `congan[.]gov[.]vn`). Các lượt tra cứu được lưu vào nhật ký phiên (`sessionStorage`) và hỗ trợ tải xuống định dạng **CSV** (UTF-8 BOM) hoặc **JSON** phục vụ báo cáo/kiểm thử.

*(Chèn Hình 6.2: Giao diện Tra cứu URL offline, biểu đồ Explainable AI và Nhật ký phiên)*

### 6.2.2. Phân hệ Phân tích tin nhắn / bài viết (NLP)
Phân hệ hỗ trợ người dùng dán nội dung SMS, Zalo, Email hoặc chọn mẫu thử nhanh, xử lý theo **quy trình 3 bước**:

1. **Bước 1 – Chấm dấu hiệu & mô hình tin nhắn:** Phân tích các tín hiệu lừa đảo trong câu chữ (`score_message`), chạy mô hình phân loại tin nhắn (`predict_message`) và kết hợp rủi ro tổng hợp (`combine_risk`).
2. **Bước 2 – Quét link trong nội dung:** Tự động trích xuất các URL (kể cả dạng đã defang) xuất hiện trong tin nhắn và đưa qua luồng kiểm tra ML offline 2 lớp để cảnh báo mức độ nghi ngờ của từng liên kết.
3. **Bước 3 – Gợi ý nhóm thủ đoạn, NER & giải thích từ ngữ:** Khi nội dung có dấu hiệu rủi ro, gọi `classify_article` và `explain_article` để gợi ý nhóm thủ đoạn (kèm Top 3 xác suất và mã kịch bản Bộ Công an), trích xuất thực thể tự động (tổ chức bị giả mạo, tổ chức được nhắc đến, kênh liên lạc) và làm nổi bật các từ khóa đóng góp vào quyết định phân loại.

*(Chèn Hình 6.3: Giao diện Phân tích tin nhắn / bài viết theo quy trình 3 bước)*

### 6.2.3. Phân hệ Kho bản tin cảnh báo
Phân hệ kết nối trực tiếp dữ liệu bản tin đã gắn nhãn từ Thành viên 2 (`src/data/nlp/news_articles_predicted.csv`):

- **Bộ lọc đa tiêu chí:** Cho phép lọc đồng thời theo từ khóa (tiêu đề/nội dung), tháng ghi nhận, nguồn tin (VietnamNet, Dân Trí, VnExpress), nhóm thủ đoạn NLP, tổ chức bị giả mạo, ngưỡng độ tin cậy tối thiểu và tùy chọn ẩn/hiện bài trùng lặp đã gắn cờ **SimHash 64-bit** hoặc loại bỏ nhóm `KHONG_PHAI_LUA_DAO`.
- **Xem chi tiết & Xuất dữ liệu:** Hiển thị bảng tổng hợp kèm 4 chỉ số thống kê (lưu ý rõ đơn vị là *"Số lượng bài cảnh báo ghi nhận"*), cho phép bấm xem toàn văn từng bản tin và xuất tập kết quả đang lọc ra file **CSV** (`GET /api/articles/export`).

*(Chèn Hình 6.4: Giao diện Kho bản tin cảnh báo với bộ lọc đa tiêu chí)*

### 6.2.4. Phân hệ Dashboard BI tích hợp
Phân hệ tích hợp thành quả của Thành viên 4 ngay trong cùng ứng dụng Web:

- **Kết nối Apache Superset:** Cho phép cấu hình địa chỉ Superset (mặc định `http://localhost:8088`), mở trực tiếp sang tab mới hoặc **nhúng trực tiếp giao diện Superset bằng `<iframe>`**.
- **4 trang biểu đồ & Bảng đối soát:** Hiển thị các thẻ KPI tổng quan, 5 biểu đồ độ nét cao (`chart1_monthly_trend.png` đến `chart5_url_phishing_lexical_analysis.png`) chia theo 4 trang phân tích (Xu hướng theo tháng, Kịch bản & Mạo danh, Quản trị dữ liệu & AI Quality, Kỹ thuật URL Phishing) và **Bảng Đối soát Tính Toàn vẹn Dữ liệu** đối chiếu giữa CSDL PostgreSQL và Dashboard BI.

*(Chèn Hình 6.5: Giao diện Dashboard BI tích hợp Apache Superset và 4 trang biểu đồ)*

---

## 6.3. Kiểm thử an toàn mạng và nghiệm thu toàn hệ thống

### 6.3.1. Kết quả kiểm thử an toàn mạng (`test_network_safety.py`)
Để chứng minh luồng phân tích URL hoàn toàn không phát sinh kết nối mạng ra ngoài, hệ thống được kiểm chứng bằng bộ unittest tự động `src/web_app/test_network_safety.py`:

- **Cơ chế kiểm thử:**
  1. **Chặn kết nối mức hệ thống:** Ghi đè (monkey-patch) `socket.socket`, `socket.create_connection` và `socket.getaddrinfo` bằng hàm ném ngoại lệ `AssertionError` trong suốt quá trình chạy `check_url()`.
  2. **Quét mã nguồn tĩnh (AST):** Phân tích cây cú pháp trừu tượng (AST) của các tệp nguồn trong luồng tra cứu URL (`app.py`, `ml_url/predict.py`, `ml_url/url_features.py`) để bảo đảm không import các gói `requests`, `socket`, `http.client`, `urllib.request`.
  3. **Kiểm thử suy luận thực tế & Sinh nhật ký:** Chạy kiểm tra trên 3 URL lành tính (`gov.vn`, `vietcombank.com.vn`, `github.com`) và 3 URL nghi vấn (`vietcombank-xacminh[.]top`, `xacnhan-taikhoan[.]xyz`, `192.168.1.100`), đồng thời xuất tệp `src/web_app/NETWORK_AUDIT_LOG.json`.

- **Kết quả thực nghiệm (`python -m unittest web_app/test_network_safety.py`):**
  - Tổng số ca kiểm thử: **5/5 test đạt (`OK`)**.
  - Số HTTP request ra ngoài (`target_requests`): **0**.
  - Số lần phân giải DNS / mở socket (`dns_resolution_attempts`, `socket_attempts`): **0**.
  - Số thư viện mạng bị phát hiện qua quét AST (`source_network_imports`): **0**.

### 6.3.2. Bảng đối chiếu kết quả đạt được so với KPIs mục 9 của Đề cương

| STT | Hạng mục KPI (Mục 9 Đề cương) | Yêu cầu / Chỉ tiêu đề ra | Kết quả hệ thống đạt được | Trạng thái |
|---|---|---|---|---|
| 1 | Kiến trúc & Giao diện Web App | Xây dựng Web App tích hợp tra cứu URL và Dashboard BI | Hoàn thiện kiến trúc FastAPI (`server.py`, `core.py`) + SPA (`static/index.html`) gồm 4 phân hệ thống nhất | **Đạt (Vượt mức)** |
| 2 | Cơ chế phân tích URL 2 lớp offline | Kết hợp Rule-based (Whitelist/Blacklist) và mô hình ML | Tích hợp Whitelist TV3 (804 miền), Blacklist PhishTank TV1 (2.683 miền) và mô hình ML 33 đặc trưng lexical | **Đạt** |
| 3 | An toàn mạng & Defang URL | 0 outbound request; URL hiển thị bị che, không bấm được | `5/5` test `test_network_safety.py` đạt; 0 request/DNS/socket; URL luôn hiển thị dạng `hxxp(s)://...[.]...` | **Đạt** |
| 4 | Giải thích kết quả & Khuyến cáo | Hiển thị mức nghi ngờ, bằng chứng kỹ thuật, không khẳng định 100% | Có thanh điểm nghi ngờ, biểu đồ XAI đóng góp đặc trưng, bảng Feature Importance và khuyến cáo kênh chính thức | **Đạt (Vượt mức)** |
| 5 | Tích hợp NLP & Kho bản tin | Phân loại thủ đoạn, trích xuất thực thể, tra cứu bản tin | Tích hợp quy trình NLP 3 bước + quét link ẩn; Kho bản tin lọc đa tiêu chí (SimHash, nguồn, nhóm, tổ chức) + xuất CSV | **Đạt (Vượt mức)** |
| 6 | Tích hợp Dashboard BI (Superset) | Kết nối/nhúng Dashboard BI của Thành viên 4 và đối soát số liệu | Nhúng trực tiếp Apache Superset (`http://localhost:8088`), hiển thị 4 trang biểu đồ và bảng đối soát khớp 100% CSDL | **Đạt** |
| 7 | Xuất báo cáo kiểm thử / Audit Log | Lưu lại bằng chứng phục vụ kiểm thử và báo cáo | Hỗ trợ tải Session Audit Log (CSV/JSON đã defang) trên UI và sinh `NETWORK_AUDIT_LOG.json` tự động | **Đạt** |
