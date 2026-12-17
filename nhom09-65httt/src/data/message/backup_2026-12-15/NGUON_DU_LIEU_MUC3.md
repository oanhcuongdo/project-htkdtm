# Nguồn dữ liệu cho mức 3 (mô hình tin nhắn) – tìm ngày 14/12/2026

## A. Bộ dữ liệu công khai

| # | Bộ dữ liệu | Số mẫu | Nhãn | Giấy phép | Đánh giá |
|---|---|---|---|---|---|
| 1 | **vietnamese_sms_dataset** (Trần Nguyễn Thái Tuấn và cộng sự) – https://github.com/HaiNam25023332/vietnamese_sms_dataset | 2.991 (train 2.394 / test 597) | `0` = hợp lệ, `1` = rác **hoặc** lừa đảo | **CC BY 4.0** ✅ (đã kiểm tra README) | **Phù hợp nhất.** Tin thật, không do AI sinh hay dịch máy. Thông tin cá nhân đã được thay bằng `[PHONE]`, `[BANK_ACC]`… Có tin hợp lệ (nhãn 0), giải quyết được việc đang thiếu tin bình thường |
| 2 | Bản mẫu 300 tin của cùng nhóm trên Hugging Face | 300 | Có thể không có cột nhãn | CC BY 4.0 | Là tập con của #1, không cần dùng |
| 3 | Vietnamese SMS Spam Detection (Kaggle, trnminhmn) | ~5.800 | ham / spam | Không rõ | Spam chủ yếu là quảng cáo, có thể là bản dịch máy. Không khuyên dùng |
| 4 | pth1993/vie-spam-sms-filtering (2017) | ? | ham / spam | Không rõ | Không thấy file dữ liệu trong repo |

Ghi chú: thông tin của #2–#4 do agent tìm kiếm báo lại, mình chưa tự mở kiểm tra. Riêng #1 mình đã đọc README.

**Lưu ý khi dùng #1:**
- Nhãn `1` gộp chung **quảng cáo rác** và **lừa đảo**. Nếu bài toán là "lừa đảo / bình thường" thì cần lọc riêng tin lừa đảo, có thể dùng `nlp/message_signals.py` để lọc sơ bộ rồi người duyệt lại.
- Giấy phép CC BY 4.0 bắt buộc **ghi nguồn** (tên tác giả và link) trong báo cáo và README.
- Khi nhập vào CSV của nhóm: `source_type = public_dataset`. Giá trị này chưa có trong `validate_messages.py`, cần thêm khi nhập.
- Đánh giá vẫn nên dùng `test.csv` của họ, vì tập này đã được tách sẵn để tránh rò rỉ.

## B. Tin lừa đảo nguyên văn trên báo (agent tìm được, CHƯA đối chiếu lại)

Các tin này chưa được đưa vào CSV. Cần người đối chiếu với bài gốc trước khi nhập.

| Nội dung (rút gọn) | Nguồn | Nhóm gợi ý | Ghi chú |
|---|---|---|---|
| Vietcombank: 18.237 điểm thưởng đổi iPhone 15 + link 18375[.]vip | VnExpress 13/11/2025 (bài 4963647) | TAI_KHOAN_DU_LIEU_MA_DOC | Đầy đủ |
| Mở dịch vụ tài chính toàn cầu, phí 2 triệu/tháng | Tuổi Trẻ 02/06/2021 | TAI_KHOAN_DU_LIEU_MA_DOC | Trích đoạn, gần giống VN_SCAM_00006 |
| Tài khoản bị khóa, đăng nhập link để xác thực hôm nay | Tuổi Trẻ 02/06/2021 | TAI_KHOAN_DU_LIEU_MA_DOC | Trích đoạn |
| Đăng nhập khác vùng bất thường, đổi mật khẩu | Tuổi Trẻ 02/06/2021 | TAI_KHOAN_DU_LIEU_MA_DOC | Trích đoạn |
| Hoàn thành thông tin được tặng thẻ 50 triệu | Tuổi Trẻ 02/06/2021 | LUA_DAO_KHAC (trúng thưởng) | Trích đoạn |
| Phương tiện vi phạm đèn tín hiệu… 48 giờ, phạt tăng 50% | Dân Trí 17/08/2026 | GIA_DANH_CO_QUAN | Có thể trùng VN_SCAM_00001 |
| Tài khoản bị tạm ngưng ngày 1/11, đăng nhập ***bank[.]top | NLĐ 13/12/2019 | TAI_KHOAN_DU_LIEU_MA_DOC | Đầy đủ, tên ngân hàng bị báo che |
| Điểm tài khoản đổi quà, đăng nhập ***bank[.]vip | NLĐ 13/12/2019 | TAI_KHOAN_DU_LIEU_MA_DOC | Đầy đủ |
| Vietcombank tran trong thong bao tai khoan… da bi khoa | Dân Trí 24/05/2021 | TAI_KHOAN_DU_LIEU_MA_DOC | Không dấu, trích đoạn |
| Giao dịch nạp tiền điện tử, mã OTP để hoàn tất | Thanh Niên 22/02/2022 | LUA_DAO_QUA_MANG_XA_HOI | Lừa người bán hàng online |

Link đầy đủ có trong báo cáo của agent. Nếu cần, mình có thể đối chiếu và nhập giúp như đợt trước.

## C. Kết luận

- Tin từ báo chí: mỗi bài chỉ lấy được 1–3 tin, và nhiều nhóm (VNeID, giao hàng, việc nhẹ lương cao, vay, người thân giả) gần như không có nguyên văn.
- **Cách nhanh nhất để đủ dữ liệu là dùng bộ #1:** khoảng 3.000 tin thật, có cả tin hợp lệ. Sau đó bổ sung tin của nhóm theo các nhóm thủ đoạn.

## D. Huấn luyện mô hình tin nhắn (14/12/2026)

- Theo quyết định của nhóm, mô hình **chỉ học từ 260 tin trong file của nhóm** (`vietnamese_scam_messages_candidates.csv`), gồm 10 tin trích từ báo và 250 tin lấy từ bộ #1.
- Bộ #1 đầy đủ vẫn để ở `data/message/public_vietnamese_sms_dataset/`, nhưng chỉ dùng phần `test.csv` để **kiểm tra ngoài** (533 tin, đã bỏ tin trùng với file nhóm). Phần này không dùng để học.
- Script: `nlp/train_messages.py`. Mô hình: `models/message_scam_clf.pkl` (TF-IDF từ + ký tự + Logistic Regression, chọn bằng 5-fold CV).

| Mô hình | F1 (20% giữ riêng, 52 tin) | F1 kiểm tra ngoài (533 tin) | Báo nhầm tin hợp lệ (ngoài) |
|---|---|---|---|
| Bộ chấm dấu hiệu (mức 1) | 0,58 | 0,40 | 30% |
| TF-IDF từ + LR | 0,91 | 0,71 | 20% |
| **TF-IDF từ + ký tự + LR (chọn)** | **0,93** | **0,69** | **21%** |

- Kết quả trên 52 tin giữ riêng dao động nhiều vì tập quá nhỏ. Con số đáng tin hơn là **kiểm tra ngoài: F1 0,69**.
- So với khi học trên toàn bộ ~2.000 tin (F1 0,81, báo nhầm 11%), dùng ít dữ liệu hơn thì mô hình yếu hơn, chủ yếu là báo nhầm tin hợp lệ nhiều gấp khoảng đôi.
- Hạn chế: tin nhắn cá nhân dễ bị chấm cao nhầm. Web app chỉ báo **Cao** khi cả mô hình và bộ chấm dấu hiệu cùng báo.
- Chi tiết: `reports/message/` (ket_qua_test.csv, ket_qua_kiem_tra_ngoai.csv, ket_qua_cv.csv, loi_du_doan_test.csv, tom_tat.json).
