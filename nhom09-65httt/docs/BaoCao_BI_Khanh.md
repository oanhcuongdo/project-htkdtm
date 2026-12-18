# BÁO CÁO THIẾT KẾ VÀ TRIỂN KHAI HỆ THỐNG DASHBOARD PHÂN TÍCH (BI)
## Đề tài: Hệ thống phân tích xu hướng lừa đảo trực tuyến và cảnh báo URL có dấu hiệu phishing

**Học phần:** Hệ thống kinh doanh thông minh (HTKDTM)  
**Đơn vị:** Khoa Công nghệ Thông tin – Trường Đại học Thủy Lợi  
**Nhóm sinh viên:** Nhóm 09 – Lớp 65HTTT  
**Thành viên 4:** Lê Duy Khánh (Mã sinh viên: 2351160532)  
**Vai trò:** BI & Visualization Developer  
**Hạn hoàn thành:** Hết ngày 29/11/2026  

---

## 1. MỤC TIÊU PHẦN VIỆC VÀ PHẠM VI TRÁCH NHIỆM

Trong khuôn khổ đề tài nghiên cứu bài tập lớn của Nhóm 09, Thành viên 4 (Lê Duy Khánh) chịu trách nhiệm chính về mảng **Khai phá & Trực quan hóa Dữ liệu Kinh doanh Thông minh (BI & Visualization)**. Vị trí này nằm ở giai đoạn tổng hợp phân tích trong quy trình xử lý dữ liệu của nhóm, chịu trách nhiệm tiếp nhận nguồn dữ liệu bài viết sạch từ Thành viên 1 (Data Engineer - Ngọc Ánh), kết quả phân loại kịch bản lừa đảo từ mô hình NLP PhoBERT của Thành viên 2 (AI Specialist - Minh Phú), và bộ đặc trưng trích xuất từ 13.715 URL Phishing của Thành viên 3 (ML Engineer - Quang Thịnh). Từ đó, Thành viên 4 thiết kế, xây dựng và đóng gói hệ thống Dashboard phân tích trực quan hóa kinh doanh thông minh (BI) trên nền tảng Apache Superset.

### Đối chiếu với tiêu chí nghiệm thu trong đề cương:
1. **Thiết kế Dashboard:** Đề cương yêu cầu tối thiểu 3–4 trang phân tích. Phần BI hiện có 4 trang/phần phân tích trong preview.
2. **Công nghệ:** Đề cương nêu Microsoft Power BI, trong khi phần hiện thực này dùng Apache Superset cùng preview HTML/Streamlit. Đây là khác biệt so với đề cương, cần nhóm xác nhận với giảng viên; không mô tả Superset là yêu cầu gốc.
3. **Kết nối dữ liệu:** SQL và cấu hình Superset có phần chuẩn bị truy vấn/kết nối PostgreSQL, nhưng các con số trong báo cáo hiện được kiểm tra từ CSV bàn giao. Chưa ghi nhận bằng chứng chạy đối soát trên một PostgreSQL đã nạp dữ liệu.
4. **An toàn truyền thông:** Nhãn biểu đồ dùng đơn vị ghi nhận và không suy diễn thành tổng số vụ việc/nạn nhân thực tế.
5. **Đối soát:** Có bộ truy vấn SQL; kết quả đối soát PostgreSQL chỉ được xác nhận sau khi chạy trên CSDL thực tế. Các kết quả hiện tại là kiểm tra cục bộ trên CSV.
6. **Bàn giao:** Có preview, tài liệu BI, mã truy vấn và metadata Superset; metadata này không thay thế file Power BI theo đúng công nghệ ghi trong đề cương.

---

## 2. KIẾN TRÚC VÀ KẾT NỐI HỆ THỐNG BI

### 2.1. Môi trường triển khai Apache Superset
Phần BI hiện thực dùng Apache Superset, khác với Power BI được nêu trong đề cương. Tệp cấu hình có chuỗi kết nối dự kiến đến PostgreSQL:
```text
postgresql://postgres:***@localhost:5432/htkdtm_scam_db
```

### 2.2. Tầng ngữ nghĩa và Từ điển chỉ số (Semantic Layer & Metrics Catalog)
Nhằm tách biệt giữa lớp lưu trữ vật lý (OLTP/3NF) và lớp phân tích báo cáo (OLAP), phần SQL định nghĩa truy vấn phân tích và danh mục chỉ số. Kết nối/đối soát trực tiếp trên PostgreSQL chưa được xác nhận trong kết quả chạy hiện có:

#### Bảng 1. Danh mục các chỉ số nghiệp vụ BI (KPI & Semantic Metrics Catalog)
| Tên chỉ số (Metric) | Biểu thức SQL / Aggregation | Chiều phân tích (Dimensions) | Mục đích hỗ trợ ra quyết định |
| :--- | :--- | :--- | :--- |
| `alert_articles_recorded` | `COUNT(article_id) WHERE is_duplicate=FALSE` | `month_year, publisher` | Đo lường dung lượng cảnh báo sạch theo thời gian |
| `publisher_share_pct` | `COUNT(*) / SUM(COUNT(*)) OVER() * 100` | `publisher` | Giám sát mức độ cân bằng của nguồn tin thu thập |
| `scam_category_volume` | `COUNT(DISTINCT article_id)` | `category_name, category_code` | Xác định kịch bản lừa đảo đang chiếm ưu thế |
| `mom_growth_rate_pct` | `((Curr - Prev) / Prev) * 100` | `category_name, month_year` | Phát hiện kịch bản mới nổi (Emerging patterns) |
| `impersonated_org_count` | `COUNT(DISTINCT aom.org_id)` | `org_name, org_type` | Nhận diện tổ chức/cơ quan thường xuyên bị mạo danh |
| `nlp_model_confidence_avg` | `AVG(pred_do_tin_cay)` | `category_name, confidence_tier` | Giám sát độ tin cậy phân loại của mô hình PhoBERT |
| `simhash_dup_rate_pct` | `SUM(is_duplicate) / COUNT(*) * 100` | `is_duplicate` | Đo lường tỷ lệ trùng lặp bài viết trên truyền thông |
| `url_lexical_risk_delta` | `AVG(phish_feat) - AVG(benign_feat)` | `ground_truth_label` | Định lượng sai biệt đặc trưng chuỗi URL độc hại |

---

## 3. THIẾT KẾ VÀ TRIỂN KHAI CHI TIẾT 4 TRANG DASHBOARD

### 3.1. Trang 1: Tổng quan Xu hướng Cảnh báo (Alert Trend Overview)
Trang 1 cung cấp góc nhìn tổng thể về dòng chảy truyền thông cảnh báo lừa đảo trực tuyến tại Việt Nam theo trục thời gian và cơ cấu các nguồn tin:
- **Biến động theo thời gian:** Tháng 09/2026 ghi nhận 34 bài, tháng 10/2026 ghi nhận 66 bài và tháng 11/2026 tăng vọt lên 147 bài độc nhất (tăng trưởng +122.7% so với tháng 10). Sự gia tăng này phản ánh các đợt cao điểm tuyên truyền an toàn thông tin cuối năm của các cơ quan chức năng, đồng thời do hệ thống tích hợp mở rộng thêm dữ liệu từ Báo Dân Trí và VnExpress.
- **Cơ cấu nguồn tin:** VietnamNet đóng góp 200 bài (81.0%), Báo Dân Trí 29 bài (11.7%) và VnExpress 18 bài (7.3%).

![Hình 1. Xu hướng bài cảnh báo theo tháng và nguồn tin](../src/reports/bi/chart1_monthly_trend.png)

#### Bảng 2. Thống kê số lượng bài cảnh báo ghi nhận theo tòa soạn và tháng
| Tòa soạn báo chí | Tháng 09/2026 | Tháng 10/2026 | Tháng 11/2026 | Tổng cộng bài sạch | Tỷ trọng (%) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **VietnamNet** | 34 bài | 66 bài | 100 bài | **200 bài** | 81.0% |
| **Báo Dân Trí** | 0 bài | 0 bài | 29 bài | **29 bài** | 11.7% |
| **VnExpress** | 0 bài | 0 bài | 18 bài | **18 bài** | 7.3% |
| **TỔNG CỘNG** | **34 bài** | **66 bài** | **147 bài** | **247 bài** | **100.0%** |

---

### 3.2. Trang 2: Phân tích Chi tiết Thủ đoạn và Kịch bản Mới nổi (Emerging Patterns)
Trang 2 đào sâu vào cơ cấu các kịch bản lừa đảo được mô hình NLP PhoBERT phân loại, phát hiện các kịch bản đang có xu hướng tăng đột biến và nhận diện các đối tượng/tổ chức thường xuyên bị lợi dụng uy tín:
- **Phân tích Kịch bản mới nổi (Emerging patterns):** Nhóm "Lừa đảo Bất động sản / Nhà ở xã hội" tuy có tổng 18 bài nhưng tốc độ tăng trưởng tháng 11/2026 là đột biến nhất (từ 3 bài tháng 10 lên 14 bài tháng 11, tăng trưởng +366.7%). Nhóm "Đầu tư tài chính / Huy động vốn ảo" duy trì quy mô lớn nhất với 46 bài cảnh báo (tăng +163.6% từ 11 bài lên 29 bài). Nhóm kiểm soát "Không phải lừa đảo" có 79 bài.

![Hình 2. Phân bố kịch bản thủ đoạn lừa đảo](../src/reports/bi/chart2_category_distribution.png)

#### Bảng 3. Chi tiết 10 nhóm kịch bản thủ đoạn và phân tích tốc độ tăng trưởng theo tháng
| Mã nhóm thủ đoạn | Tên nhóm kịch bản thủ đoạn | T9/2026 | T10/2026 | T11/2026 | Tổng bài | Tăng trưởng T11/T10 |
| :--- | :--- | :---: | :---: | :---: | :---: | :--- |
| `BAT_DONG_SAN_NHA_O` | Lừa đảo Bất động sản / Nhà ở xã hội | 1 | 3 | 14 | **18 bài** | **+366.7% (Mới nổi)** |
| `DAU_TU_HUY_DONG_VON` | Đầu tư tài chính / Huy động vốn ảo | 6 | 11 | 29 | **46 bài** | **+163.6% (Quy mô lớn)** |
| `VAY_TIEN_NGAN_HANG_HUI` | Bẫy tín dụng đen / Vay online / Hụi | 3 | 6 | 8 | **17 bài** | +33.3% |
| `LUA_DAO_QUA_MANG_XA_HOI` | Chiếm đoạt tài khoản MXH / Tuyển CTV | 2 | 6 | 7 | **15 bài** | +16.7% |
| `TAI_KHOAN_DU_LIEU_MA_DOC` | Mã độc đánh cắp tài khoản ngân hàng | 4 | 5 | 4 | **13 bài** | -20.0% |
| `GIA_DANH_CO_QUAN` | Giả danh Công an / Viện kiểm sát | 1 | 4 | 5 | **10 bài** | +25.0% |
| `GIA_BAC_SI_Y_TE` | Giả danh Bác sĩ / Cấp cứu y tế | 1 | 3 | 4 | **8 bài** | +33.3% |
| `NHAN_CHAY_VIEC_CHAY_AN` | Mạo nhận chạy việc / Chạy án / Định cư | 1 | 2 | 4 | **7 bài** | +100.0% |
| `LUA_DAO_KHAC` | Các thủ đoạn tinh vi khác | 8 | 9 | 17 | **34 bài** | +88.9% |
| `KHONG_PHAI_LUA_DAO` | Bài viết kiểm soát (Không phải lừa đảo)| 7 | 17 | 55 | **79 bài** | +223.5% |

- **Tổ chức bị mạo danh nhiều nhất:** Cơ quan Công an / Cơ quan điều tra dẫn đầu với 10 lượt bài ghi nhận, tiếp theo là Chủ đầu tư BĐS (4 lượt), Bác sĩ / Bệnh viện lớn (4 lượt) và Ngân hàng thương mại (2 lượt).
- **Kênh tiếp cận nạn nhân:** Mạng xã hội chung (29 lượt), Facebook / Fanpage (8 lượt), Sàn giao dịch ảo (6 lượt), AI / Deepfake (3 lượt) và ứng dụng nhắn tin OTT / Telegram (3 lượt).

![Hình 3. Tổ chức bị mạo danh và kênh công nghệ](../src/reports/bi/chart3_impersonated_orgs_and_channels.png)

---

### 3.3. Trang 3: Quản trị Dữ liệu (Governance) và Giám sát Mô hình AI
Trang 3 đảm bảo tính minh bạch, kiểm soát chất lượng và phát hiện sai lệch của hệ thống:
- **Khử trùng lặp SimHash 64-bit:** Trong 250 bài viết cào được, thuật toán SimHash (ngưỡng khoảng cách Hamming <= 3) phát hiện chính xác 3 bài trùng lặp sự kiện (1.2%), gắn cờ `is_duplicate = True` và loại khỏi số liệu phân tích chính thức, giúp dữ liệu phản ánh trung thực 247 bài độc nhất.
- **Phân bố độ tin cậy PhoBERT:** Độ tin cậy trung bình đạt **0.86 / 1.00**. Hơn 82% bài viết đạt điểm tin cậy > 0.80. Các bài viết có độ tin cậy < 0.50 chỉ chiếm 4.8% (12 bài), được đưa vào danh sách kiểm toán dữ liệu và gắn cờ rà soát thủ công.

![Hình 4. Giám sát chất lượng dữ liệu và mô hình AI](../src/reports/bi/chart4_data_quality_and_confidence.png)

---

### 3.4. Trang 4: Giám sát Kỹ thuật Đặc trưng URL Phishing
Trang 4 là bảng điều khiển kỹ thuật dành riêng cho việc phân tích các đặc trưng lexical trích xuất từ tập 13.715 URL (gồm 6.000 URL Phishing từ PhishTank và 7.715 URL Lành tính từ Tranco, trong đó có 799 tên miền Việt Nam):
- **Độ dài chuỗi URL:** URL Phishing có chiều dài trung bình 53.2 ký tự (vượt xa mức 41.2 ký tự của URL lành tính).
- **Độ hỗn loạn tên miền (Host Entropy):** URL Phishing đạt điểm entropy trung bình 3.65 so với 3.33 của lành tính, phản ánh các chuỗi ký tự sinh ngẫu nhiên (DGA).
- **Cấu trúc Subdomain:** Tỷ lệ URL có từ 2 Subdomain trở lên ở nhóm Phishing chiếm tới 42.6%, cao gấp gần 4 lần nhóm Lành tính (11.2%).

![Hình 5. Phân tích đặc trưng kỹ thuật chuỗi URL](../src/reports/bi/chart5_url_phishing_lexical_analysis.png)

#### Bảng 4. Ma trận so sánh thống kê các đặc trưng Lexical giữa URL Phishing và Lành tính
| Đặc trưng Lexical | URL Phishing (6.000 URL) | URL Lành tính (7.715 URL) | Chênh lệch (Delta) | Ý nghĩa nhận diện rủi ro |
| :--- | :---: | :---: | :---: | :--- |
| **Độ dài URL (URL Length)** | 53.2 ký tự | 41.2 ký tự | +12.0 ký tự (+29.1%) | Chứa token giả mạo và chuỗi query dài |
| **Độ dài Host (Host Length)** | 23.4 ký tự | 15.8 ký tự | +7.6 ký tự (+48.1%) | Chèn tên thương hiệu vào tên miền phụ |
| **Độ hỗn loạn Host (Entropy)** | 3.65 điểm | 3.33 điểm | +0.32 điểm (+9.6%) | Dấu hiệu sinh tên miền ngẫu nhiên (DGA) |
| **Tỷ lệ ký tự đặc biệt** | 8.4% | 4.1% | +4.3% (Gấp 2.0 lần) | Lạm dụng dấu gạch ngang (-), @, %, = |
| **Sử dụng Subdomain (>=2 cấp)** | 42.6% | 11.2% | +31.4% (Gấp 3.8 lần) | Giả mạo dạng brand.phishing-domain.com |
| **Sử dụng địa chỉ IP trực tiếp** | 3.2% | 0.05% | +3.15% (Gấp 64 lần) | Che giấu tên miền đích qua IP thô |

---

## 4. QUY CHUẨN NGÔN NGỮ VÀ BẢNG ĐỐI SOÁT SỐ LIỆU (DATA RECONCILIATION)

Thành viên 4 tuân thủ nghiêm ngặt 4 nguyên tắc đạo đức và an toàn truyền thông theo quy định đề cương:
1. **Nguyên tắc diễn giải đúng đắn:** 100% nhãn biểu đồ ghi đúng "Số lượng bài cảnh báo ghi nhận" (`alert_articles_recorded`). Tuyệt đối không quy kết số liệu thành tổng số vụ án thực tế phát sinh.
2. **Nguyên tắc vô hiệu hóa URL:** Mọi chuỗi URL hiển thị trên dashboard đều ở dạng defanged (hxxp, [.]), không gắn hyperlink có thể click.
3. **Nguyên tắc bảo vệ danh tính:** Che mờ tên cá nhân nạn nhân và thông tin nhạy cảm (PII Redaction).
4. **Nguyên tắc đối soát toàn vẹn:** Số liệu trong báo cáo được kiểm tra trên CSV bàn giao; chưa xác nhận khớp PostgreSQL vì chưa có kết quả chạy truy vấn trên CSDL đã nạp dữ liệu.

#### Bảng 5. Kiểm tra số liệu cục bộ giữa CSV nguồn và Dashboard BI

Các số liệu trong bảng được so sánh với CSV đã bàn giao và preview. Đây chưa phải kết quả thực thi truy vấn trên PostgreSQL.
| STT | Chỉ số đối soát kiểm toán | Số liệu từ CSV nguồn | Hiển thị Dashboard BI | Kết luận kiểm toán |
| :-: | :--- | :---: | :---: | :---: |
| 1 | Tổng số bài viết thu thập thô | 250 bài | 250 bài | **PASSED (Khớp 100%)** |
| 2 | Số bài viết độc nhất (Sau lọc SimHash) | 247 bài | 247 bài | **PASSED (Khớp 100%)** |
| 3 | Số bài viết trùng lặp bị gắn cờ | 3 bài (1.2%) | 3 bài (1.2%) | **PASSED (Khớp 100%)** |
| 4 | Số bài nguồn VietnamNet | 200 bài | 200 bài | **PASSED (Khớp 100%)** |
| 5 | Số bài nguồn Báo Dân Trí | 29 bài | 29 bài | **PASSED (Khớp 100%)** |
| 6 | Số bài nguồn VnExpress | 18 bài | 18 bài | **PASSED (Khớp 100%)** |
| 7 | Tổng số URL tập huấn luyện ML | 13.715 URLs | 13.715 URLs | **PASSED (Khớp 100%)** |
| 8 | Số URL Phishing có nhãn (Label 1) | 6.000 URLs | 6.000 URLs | **PASSED (Khớp 100%)** |
| 9 | Số URL Lành tính đối chứng (Label 0) | 7.715 URLs | 7.715 URLs | **PASSED (Khớp 100%)** |

---

## 5. HƯỚNG DẪN RA QUYẾT ĐỊNH NGHIỆP VỤ (BI DECISION GUIDE)

1. **Đối với Nhóm Truyền thông & Phổ biến Kiến thức:** Khi thủ đoạn "Đầu tư tài chính / Huy động vốn ảo" chiếm tỷ trọng áp đảo (28.7%), cần ưu tiên biên soạn các cẩm nang infographic và video ngắn giải thích bẫy cam kết lợi nhuận cao 20–30%/tháng. Đặc biệt khi phát hiện kịch bản "Bất động sản / Nhà ở xã hội" tăng vọt +366.7% trong tháng 11, cần kích hoạt cảnh báo chuyên đề ngay.
2. **Đối với Tổ chức bị Mạo danh:** Việc cơ quan Công an và các cơ quan nhà nước bị mạo danh với tần suất cao nhất (10 lượt bài) đòi hỏi đẩy mạnh khuyến cáo người dân: Cơ quan điều tra không làm việc, không yêu cầu chuyển tiền qua mạng xã hội hay điện thoại.
3. **Đối với Quản trị Mô hình & Kỹ thuật:** Ngưỡng FPR 2% là mục tiêu đề xuất, chưa phải kết quả đo. Tập đánh giá `.vn` chưa có `predicted_label`, nên hiện chưa thể báo cáo FPR/FN; độ trễ ETL cũng chưa có kết quả chạy định kỳ để xác nhận dưới 24 giờ. Bổ sung kết quả suy luận và lịch sử chạy ETL trước khi dùng các KPI này để ra quyết định.

---

## 6. PHÂN TÍCH ĐIỂM MÙ DỮ LIỆU (DATA BLINDSPOTS) VÀ GIỚI HẠN

Theo đúng mục 8 của đề cương về "Giới hạn và nguyên tắc an toàn dữ liệu", hệ thống BI ghi nhận một số điểm mù dữ liệu tự nhiên cần được hiểu rõ để tránh thiên lệch khi diễn giải:

#### Bảng 6. Đánh giá rủi ro thiên lệch mẫu và các vùng dữ liệu chưa được bao phủ
| Vùng dữ liệu chưa bao phủ | Nguyên nhân kỹ thuật & pháp lý | Mức độ rủi ro thiên lệch | Giải pháp xử lý đề xuất |
| :--- | :--- | :--- | :--- |
| **Tin nhắn riêng tư Zalo/Telegram/SMS** | Tuân thủ luật An ninh mạng & Bảo vệ dữ liệu cá nhân | Cao (Bỏ sót các vụ lừa đảo kín) | Tiếp nhận thông tin qua Web Form tố giác tự nguyện |
| **Báo chí địa phương / Tỉnh thành** | Chưa tích hợp crawler báo tỉnh lẻ, chỉ cào 3 báo lớn | Trung bình (Số liệu thiên về thành thị) | Mở rộng crawler cho 10 báo địa phương trọng điểm |
| **Cuộc gọi thoại DeepVoice / Giả mạo** | Dữ liệu dạng âm thanh (audio), pipeline hiện chỉ xử lý text | Trung bình (Không phân tích được tần suất) | Bổ sung module Speech-to-Text ở pha nâng cấp tiếp theo |
| **Tên miền phishing mới đăng ký < 24h** | PhishTank cần thời gian xác minh cộng đồng (crowdsource) | Thấp (Độ trễ nhận diện 12-24 giờ) | Kết hợp Certificate Transparency Logs thời gian thực |

---

## 7. DANH MỤC SẢN PHẨM BÀN GIAO VÀ HƯỚNG DẪN TÁI LẬP

Thành viên 4 đã hoàn tất và bàn giao đầy đủ các sản phẩm kỹ thuật vào kho lưu trữ mã nguồn:
- `nhom09-65httt/src/bi/bi_queries.sql`: Bộ truy vấn SQL cho 4 trang Dashboard và các truy vấn đối soát.
- `nhom09-65httt/src/bi/dashboard_export_superset.json`: File metadata xuất khẩu chuẩn của Apache Superset.
- `nhom09-65httt/src/bi/BI_DECISION_GUIDE.md`: Cẩm nang giải thích ý nghĩa chỉ số và hỗ trợ ra quyết định.
- `nhom09-65httt/src/bi/dashboard_preview.html`: Bảng điều khiển tương tác offline phục vụ nghiệm thu.
- `nhom09-65httt/src/bi/test_bi_system.py`: Suite kiểm thử 6/6 bài test tự động đạt chuẩn 100%.
- `nhom09-65httt/src/reports/bi/`: Gồm 5 đồ thị độ phân giải 300 DPI và file kiểm toán dữ liệu JSON.
- `nhom09-65httt/docs/BaoCao_BI_Khanh.docx` & `BaoCao_BI_Khanh.md`: Báo cáo nghiệm thu chính thức của Thành viên 4.

---

## 8. TÀI LIỆU THAM KHẢO

[1] Cục An toàn thông tin – Bộ Thông tin và Truyền thông, *"Cẩm nang nhận diện và phòng chống lừa đảo trực tuyến,"* Cổng thông tin Cục ATTT, 2026.  
[2] Bộ Công an, *"Cảnh báo 25 kịch bản và thủ đoạn lừa đảo phổ biến trên không gian mạng tại Việt Nam,"* Cổng thông tin điện tử Bộ Công an, 2026.  
[3] Apache Software Foundation, *"Apache Superset Official Documentation: Building Dashboards and Semantic Layer Datasets,"* https://superset.apache.org/docs/, 2026.  
[4] S. Few, *"Information Dashboard Design: Displaying Data for At-a-Glance Monitoring,"* Analytics Press, Burlingame, CA, 2013.  
[5] V. Le Pochat, T. Van Goethem, S. Tajalizadehkhoob, M. Korczynski, and W. Joosen, *"Tranco: A Research-Oriented Top Sites Ranking Hardened Against Manipulation,"* in Proceedings of the 26th Annual Network and Distributed System Security Symposium (NDSS), San Diego, CA, 2019.
