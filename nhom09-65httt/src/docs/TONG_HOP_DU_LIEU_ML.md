# Tổng hợp dữ liệu cho học máy (cập nhật 14/12/2026)

Dự án có **3 bộ dữ liệu có nhãn** cho 3 bài toán khác nhau. Không nên gộp chúng làm một: mỗi bộ có loại văn bản khác nhau và dùng để huấn luyện một mô hình khác nhau.

| # | Bộ dữ liệu | File | Số mẫu | Bài toán | Sẵn sàng huấn luyện? |
|---|---|---|---|---|---|
| 1 | Bài báo về lừa đảo | `data/nlp/articles_labeled.csv` | 247 | Phân loại nhóm thủ đoạn (10 lớp) | ⚠️ Đã huấn luyện được, nhưng các lớp nhỏ quá ít mẫu |
| 2 | Tin nhắn SMS/OTT | `data/message/vietnamese_scam_messages_candidates.csv` | 10 | Lừa đảo / bình thường | ❌ Chưa đủ |
| 3 | URL phishing | `data/ml_url/url_labeled.csv` (+ `url_vn_benign_eval.csv`) | 13.715 (+799) | Phishing / lành tính | ✅ Đủ số lượng, nhưng có lối tắt trong dữ liệu |

---

## 1. Bài báo (247 bài, mô hình NLP hiện tại)

- **Nguồn:** VietnamNet 200 bài, Dân Trí 29, VnExpress 18. Đăng từ 04/09 đến 26/11/2026.
- **Nhãn:** một thành viên gán tay (`nlp/manual_labels.py`), theo hướng dẫn `nlp/ANNOTATION_GUIDELINE.md`.
- **Nội dung đầu vào:** chỉ gồm tiêu đề và đoạn mở đầu, trung bình khoảng 56 từ mỗi bài.
- **Chống rò rỉ:** gom bài cùng sự kiện thành 239 nhóm (xếp chung một phía khi chia tập), chia 5 phần.

| Nhóm | Số bài | Đánh giá |
|---|---|---|
| KHONG_PHAI_LUA_DAO | 79 | Đủ |
| DAU_TU_HUY_DONG_VON | 46 | Đủ |
| LUA_DAO_KHAC | 34 | Đủ, nhưng nhóm này chứa lẫn nhiều kiểu |
| BAT_DONG_SAN_NHA_O | 18 | Ít |
| VAY_TIEN_NGAN_HANG_HUI | 17 | Ít |
| LUA_DAO_QUA_MANG_XA_HOI | 15 | Ít |
| TAI_KHOAN_DU_LIEU_MA_DOC | 13 | Ít |
| GIA_DANH_CO_QUAN | 10 | Rất ít |
| GIA_BAC_SI_Y_TE | 8 | Rất ít |
| NHAN_CHAY_VIEC_CHAY_AN | 7 | Rất ít |

**Kết quả hiện tại (chạy lại 15/12/2026):** TF-IDF + từ khóa + Logistic Regression đạt Macro-F1 = 0,73 (±0,10 giữa các phần), so với 0,64 của TF-IDF + LR. PhoBERT (15 epoch) đạt 0,70 trên cùng cách chia. Chi tiết: `nlp/README.md`.

**Lưu ý:** file `data/nlp/news_articles_predicted.csv` (250 bài) là kết quả mô hình dự đoán **trên chính 247 bài nó đã học**. Kết quả cao vì mô hình đã thấy các bài này, nên **không được dùng làm bằng chứng độ chính xác**. Số liệu đúng để báo cáo là kết quả chia 5 phần ở trên.

**Cần làm:** mỗi nhóm cần ít nhất khoảng 30 bài, hoặc gộp các nhóm nhỏ lại. Thêm một người gán nhãn thứ hai để đo mức đồng thuận giữa hai người.

---

## 2. Tin nhắn (10 tin)

- Tất cả 10 tin đã có trạng thái `verified`, người gán nhãn là Phú, người duyệt là Thịnh. Phần đối chiếu với bài gốc do AI thực hiện, xem `data/message/REVIEW_2026-12-14.md`.
- Nhãn dùng chung tên 10 nhóm với bộ bài báo.

| | Hiện có | Tối thiểu |
|---|---|---|
| Tổng số tin | 10 | 300 |
| Tin lừa đảo | 10 | 200 |
| Tin bình thường | **0** | 100 |
| Số tin mỗi nhóm | 1–3 | 20 (hoặc chỉ phân loại 2 lớp) |

**Vì sao không dùng 247 bài báo để huấn luyện thay cho tin nhắn:** bài báo là văn kể chuyện ở ngôi thứ ba ("kẻ gian giả danh công an…"). Tin nhắn là lời trực tiếp, ngắn, hay viết không dấu và có kèm link. Mô hình học từ bài báo sẽ dự đoán kém trên tin nhắn thật. Có thể dùng bài báo làm dữ liệu bổ trợ, nhưng **đánh giá chỉ được làm trên tin nhắn thật**.

**Cần làm:** thu thập tin nhắn bình thường từ điện thoại của các thành viên, và ảnh chụp tin nhắn lừa đảo mà người quen nhận được. Kiểm tra bằng `python nlp/validate_messages.py`.

---

## 3. URL (13.715 URL + 799 URL .vn)

- **Phishing:** 6.000 URL từ PhishTank.
- **Lành tính:** 5.715 URL từ bộ dữ liệu Hannousse 2021, cộng 2.000 trang chủ lấy từ danh sách Tranco.
- **Tập riêng:** 799 trang chủ tên miền .vn, dùng để đo tỷ lệ báo nhầm.
- **Kết quả:** LightGBM đạt PR-AUC 0,979 khi chia theo tên miền.

**Lưu ý:** URL lành tính lấy từ Tranco và toàn bộ tập .vn đều là trang chủ dạng `https://domain/`, trong khi phishing hầu như luôn có đường dẫn phía sau. Hai loại cũng đến từ nguồn khác nhau theo nhãn (PhishTank 2026 so với bộ dữ liệu 2021). Mô hình có thể học các lối tắt này, nên con số 0,98 có thể cao hơn thực tế.

**Cần làm:** bổ sung URL Việt Nam hợp lệ có đường dẫn thật (ngân hàng, dịch vụ công, sàn thương mại điện tử). Chạy lại thử nghiệm bỏ các đặc trưng về độ dài và đường dẫn để kiểm tra lối tắt.

---

## Ưu tiên tiếp theo

1. Thu thập tin nhắn bình thường (≥100) và tin nhắn lừa đảo (≥200). Đây là chỗ thiếu lớn nhất.
2. Bổ sung URL .vn có đường dẫn, rồi đo lại tỷ lệ báo nhầm.
3. Gán nhãn thêm bài báo cho các nhóm dưới 20 bài, hoặc gộp các nhóm đó lại.
