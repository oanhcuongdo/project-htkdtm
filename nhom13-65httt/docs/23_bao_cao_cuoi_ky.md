# BÁO CÁO CUỐI KỲ

## Hệ thống Quản lý Tài chính Cá nhân Thông minh

**Học phần:** Hệ thống Kinh doanh Thông minh  
**Nhóm:** 13 - Lớp 65HTTT  
**Giảng viên hướng dẫn:** ThS. Đỗ Oanh Cường  
**Thời điểm tổng hợp:** 16/12/2026

> Bản báo cáo này tổng hợp thiết kế, mã nguồn, tài liệu và kết quả kiểm thử hiện có trong repository. Các benchmark AI hiện dùng dữ liệu giả lập; những chỉ tiêu chưa có bằng chứng đo thực tế được ghi rõ là mục tiêu hoặc việc cần nghiệm thu, không được xem là đã đạt.

## Tóm tắt

Đề tài xây dựng hệ thống hỗ trợ quản lý tài chính cá nhân, hướng tới giảm nhập liệu thủ công và giúp người dùng phân tích thu, chi trên nhiều nguồn dữ liệu. Hệ thống tổ chức dữ liệu theo luồng thu thập, kiểm tra và chuẩn hóa, khử trùng lặp, lưu vào PostgreSQL, phân tích bằng các module AI và cung cấp dữ liệu cho Apache Superset.

Repository hiện có các thành phần thu thập email và sao kê, Telegram Bot/OCR, pipeline ETL, lập lịch tác vụ, cơ sở dữ liệu dạng Star Schema, dịch vụ AI, API và ba tệp dashboard Superset. Bộ test tập trung cho ingestion, kiểm tra chất lượng dữ liệu, ETL và scheduler chạy đạt 72/72. Kết quả benchmark AI được trình bày riêng và đều cần hiểu trong phạm vi dữ liệu giả lập, chưa chứng minh hiệu năng trên dữ liệu tài chính thật.

## 1. Bối cảnh và mục tiêu

Giao dịch cá nhân có thể nằm rải rác trong thông báo ngân hàng, sao kê, ví điện tử và biên lai. Ghi chép thủ công dễ bỏ sót; các bảng tổng hợp đơn giản khó hỗ trợ phân tích theo thời gian, danh mục và dự báo.

Mục tiêu của đề tài là xây dựng một nguyên mẫu có khả năng:

1. Tiếp nhận dữ liệu qua email, tệp sao kê và ảnh biên lai.
2. Kiểm tra dữ liệu, chuẩn hóa mô tả, ngày giờ, số tiền và hướng giao dịch.
3. Hạn chế giao dịch trùng trước khi nạp vào kho dữ liệu.
4. Hỗ trợ phân loại danh mục, phát hiện giao dịch bất thường và dự báo dòng tiền.
5. Cung cấp các góc nhìn BI để phân tích tiết kiệm, ngân sách, thói quen chi tiêu và dự báo.

Các câu hỏi nghiệp vụ trọng tâm gồm tỷ lệ tiết kiệm ròng, danh mục vượt ngân sách, thời điểm chi tiêu tập trung, số dư dự kiến cuối kỳ và các giao dịch bất thường cần xem lại.

## 2. Kiến trúc và công nghệ

Hệ thống được chia thành các tầng:

1. **Thu thập:** email qua IMAP/Gmail API; sao kê CSV/PDF; ảnh biên lai qua Telegram Bot/OCR. Tài liệu dự án cũng mô tả tích hợp Open Banking SePay.
2. **Staging và ETL:** lưu dấu vết dữ liệu đầu vào, kiểm tra trường bắt buộc, chuẩn hóa, đánh giá chất lượng, khử trùng và nạp dữ liệu.
3. **Kho dữ liệu:** PostgreSQL với fact giao dịch, các dimension và các bảng staging; thiết kế hỗ trợ truy vấn phân tích theo thời gian, tài khoản và danh mục.
4. **Dịch vụ:** FastAPI cung cấp các chức năng nghiệp vụ; APScheduler lập lịch cho tác vụ định kỳ.
5. **AI và BI:** các module phân loại, phát hiện bất thường, dự báo/Burn-rate; các view phân tích và dashboard Superset.

Các công nghệ chính được sử dụng hoặc mô tả trong dự án gồm Python, FastAPI, SQLAlchemy, PostgreSQL, APScheduler, scikit-learn/statsmodels, Docker Compose và Apache Superset.

## 3. Các chức năng và kết quả triển khai

### 3.1. Thu thập dữ liệu và kiểm soát chất lượng

- Bộ thu thập email hỗ trợ đọc hộp thư và bóc tách thông báo từ các parser ngân hàng/ví được triển khai.
- Parser sao kê xử lý dữ liệu bảng CSV và PDF dạng văn bản. File thiếu cột bắt buộc, số tiền sai định dạng hoặc ngày không hợp lệ được xử lý như dữ liệu lỗi thay vì tự gán giá trị mặc định.
- Vòng đời email có trạng thái staging và cơ chế thử lại khi bóc tách hoặc ETL thất bại; email chỉ được đánh dấu hoàn tất sau khi xử lý thành công.
- Bộ kiểm tra dữ liệu đánh giá các trường nguồn, hướng giao dịch và mã tham chiếu trùng; mã tham chiếu được chuẩn hóa khoảng trắng khi so sánh.
- Scheduler điều phối các tác vụ định kỳ, gồm polling email và xử lý lại các batch chưa thành công.
- Repository có luồng Telegram Bot/OCR và client Open Banking SePay; cần cấu hình thông tin môi trường tương ứng trước khi vận hành.

### 3.2. ETL và kho dữ liệu

Luồng ETL được tổ chức theo hướng staging, kiểm tra/chuẩn hóa, khử trùng và nạp dữ liệu sạch. Mô hình dữ liệu dùng `fact_transactions` cùng các bảng chiều như ngày, danh mục, tài khoản và đơn vị giao dịch. Các bảng staging hỗ trợ lưu dữ liệu đầu vào để truy vết hoặc xử lý lại.

Thiết kế BI có các view cho giao dịch sạch, tỷ lệ tiết kiệm, theo dõi ngân sách, heatmap chi tiêu và những chỉ số phân tích khác. Cấu trúc và lệnh vận hành được mô tả trong tài liệu thiết kế database và hướng dẫn cài đặt.

### 3.3. AI và phân tích

Tài liệu bàn giao module AI ghi nhận các benchmark trên dữ liệu giả lập như sau:

| Module | Tập đánh giá được mô tả | Kết quả được báo cáo | Diễn giải |
|---|---:|---:|---|
| Phân loại giao dịch tiếng Việt | Holdout 58 mẫu | Weighted F1 89,80% | Vượt ngưỡng thiết kế 85% trên tập thử nghiệm này |
| Phân loại giao dịch tiếng Việt | Benchmark độc lập 75 mẫu | Weighted F1 97,31% | Kết quả trên benchmark giả lập, không đại diện dữ liệu người dùng thật |
| Phát hiện bất thường | 104 giao dịch giả lập | Ensemble F1 0,9474; precision 1,00; recall 0,90 | Có 1 trường hợp bất thường bị bỏ sót trong benchmark |
| Dự báo 30 ngày | 304 ngày giả lập, walk-forward | MAPE tổng 30 ngày 2,25% | Kết quả backtest theo thiết lập trong tài liệu bàn giao AI |
| Burn-rate | 6 kịch bản biên | 6/6 kịch bản đạt | Kiểm tra các trạng thái nghiệp vụ đã liệt kê |

Các chỉ số trên được lấy từ tài liệu bàn giao AI hiện có. Chúng không phải kết quả đo trên sao kê thật và không nên trình bày như cam kết hiệu năng production. Repository cũng có các bài test cho API, AI, bảo mật, cô lập người dùng và tích hợp PostgreSQL/BI.

### 3.4. Trực quan hóa

Repository có ba dashboard export: tổng quan dòng tiền, hành vi chi tiêu và dự báo/bất thường. Mục tiêu là hỗ trợ theo dõi KPI, phân tích chi tiêu theo thời gian/danh mục và rà soát cảnh báo. Việc các tệp export tồn tại không tự chứng minh dashboard đã được triển khai trên một môi trường chạy thật hoặc đáp ứng ngưỡng tốc độ phản hồi; cần demo và đo nghiệm thu riêng.

## 4. Kiểm thử và xác minh

- **Kiểm thử tập trung ingestion/ETL/scheduler:** chạy `pytest` cho 12 module kiểm thử liên quan; kết quả **72 passed**.
- **Kiểm thử toàn bộ backend trong môi trường hiện tại:** chưa thu thập được toàn bộ test. Quá trình collection dừng do môi trường Python thiếu `httpx2`, `bcrypt` và `python-telegram-bot`. Đây là giới hạn của môi trường kiểm thử tại thời điểm lập báo cáo; cần cài môi trường theo dependency manifest của backend rồi chạy lại.
- **Benchmark AI:** kết quả được tổng hợp từ tài liệu đánh giá/bàn giao đã có; dữ liệu benchmark là dữ liệu giả lập.
- **Kiểm thử vận hành end-to-end:** cần chạy trên Docker Compose với PostgreSQL, cấu hình môi trường hợp lệ và nguồn dữ liệu mẫu; báo cáo này không khẳng định đã đo độ trễ thực tế hoặc kiểm chứng toàn bộ KPI vận hành.

## 5. Phân công và đóng góp

Theo tài liệu phân công nhóm và các module hiện có trong repository:

| Thành viên | Phạm vi phụ trách được ghi nhận |
|---|---|
| Thiều Quang Gia Bảo | Điều phối; kiến trúc, cơ sở dữ liệu, Docker Compose và tích hợp hệ thống |
| Trần Minh Giang | Phân tích/kiểm tra dữ liệu đầu vào, scheduler; email collector và parser sao kê theo README/kế hoạch triển khai; tổng hợp báo cáo |
| Nguyễn Thu Giang | Telegram Bot, OCR, chuẩn hóa dữ liệu và khử trùng theo phân công |
| Trương Quốc Thái | Mô hình AI và API liên quan |
| Nguyễn Thị Khanh | Superset, chỉ số/semantic layer, dashboard và demo |

**Lưu ý:** `danhsachnhom.md`, README gốc và `docs/05_ke_hoach_trien_khai.md` mô tả nhiệm vụ của Trần Minh Giang không hoàn toàn giống nhau. Bảng trên tổng hợp các nội dung xuất hiện trong những tài liệu đó; nhóm nên thống nhất cách ghi đóng góp cuối cùng trước khi nộp.

## 6. Hạn chế và hướng phát triển

1. Mở rộng đánh giá bằng dữ liệu thật đã ẩn danh, có quy trình đồng ý và bảo vệ dữ liệu phù hợp; đo lại chất lượng parser, mô hình AI và tỷ lệ lỗi.
2. Chạy đầy đủ test backend trong môi trường được cài dependency theo manifest; bổ sung kết quả test tích hợp và demo end-to-end có thể tái lập.
3. Kiểm tra thực tế các dashboard, view, phân quyền và hiệu năng trên dữ liệu đại diện; ghi lại ảnh chụp hoặc log nghiệm thu.
4. PDF scan dạng ảnh cần OCR riêng; không nên nhầm với parser PDF văn bản.
5. Xác nhận rõ trạng thái vận hành của các tích hợp cần credential/dịch vụ ngoài như IMAP, Telegram và SePay.
6. Đối chiếu từng KPI của đề cương với bằng chứng đo cụ thể. Không tự suy diễn các ngưỡng KPI thiết kế thành kết quả đạt được.

## 7. Kết luận

Dự án đã hình thành một nguyên mẫu có cấu trúc đầu-cuối: nhận dữ liệu tài chính từ nhiều kênh, kiểm tra và xử lý qua ETL, lưu vào PostgreSQL, cung cấp các chức năng AI và xuất dashboard Superset. Phần ingestion, kiểm tra chất lượng, ETL và scheduler có bộ kiểm thử tập trung đạt 72/72 trong lần xác minh này. Tài liệu dự án cũng báo cáo các benchmark AI khả quan trên dữ liệu giả lập.

Để kết luận mức độ sẵn sàng sử dụng thực tế, nhóm vẫn cần cài đúng môi trường để chạy toàn bộ backend tests, thực hiện nghiệm thu end-to-end, đo các KPI vận hành và xác nhận các tích hợp ngoài. Các kết quả benchmark hiện có không thay thế cho đánh giá trên dữ liệu thật.

## Tài liệu tham khảo trong repository

- [README dự án](../README.md)
- [Danh sách nhóm và phân chia nhiệm vụ](../danhsachnhom.md)
- [Tổng quan và câu hỏi nghiệp vụ](01_tong_quan_du_an.md)
- [Kiến trúc hệ thống](02_kien_truc_he_thong.md)
- [Thiết kế cơ sở dữ liệu](04_thiet_ke_co_so_du_lieu.md)
- [Kế hoạch triển khai và RACI](05_ke_hoach_trien_khai.md)
- [Hướng dẫn cài đặt và kiểm thử](06_huong_dan_chuan_bi_va_van_hanh.md)
- [Đánh giá mô hình AI](07_bao_cao_danh_gia_mo_hinh_ai.md)
- [Tổng hợp đánh giá và bàn giao module AI](18_tong_hop_danh_gia_va_ban_giao_module_ai.md)
- [README backend](../src/backend/README.md)
