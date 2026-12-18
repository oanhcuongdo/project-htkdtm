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

## D. Mô hình tin nhắn: lần đánh giá ngày 15/12/2026 (phiên bản 2.1)

**Bài toán:** phát hiện **tin rác hoặc nghi ngờ lừa đảo** (1) so với tin hợp lệ (0). Không gọi là "phát hiện lừa đảo", vì nhãn 1 của bộ công khai gộp quảng cáo rác với lừa đảo và nhóm chưa tách.

**Dữ liệu** (file `vietnamese_scam_messages_candidates.csv`):

| Phần | `source_type` | Số tin | Vai trò | Ai gán nhãn |
|---|---|---|---|---|
| Bộ công khai | `public_dataset` | 250 (150 nhãn 1, 100 nhãn 0) | Học | Tác giả bộ vietnamese_sms_dataset, nhóm chưa đọc lại |
| Tin AI sinh để học | `synthetic_train` | 90 (70 bình thường, 20 lừa đảo) | Học (**tạm thời**) | AI (Claude), chưa ai duyệt |
| Tin trích từ báo | `news` | 10 (đều lừa đảo) | **Kiểm tra độc lập** | Nhóm (Phú, Thịnh) |
| Tin AI sinh để kiểm thử | `synthetic` | 50 (40 bình thường, 10 lừa đảo) | Kiểm thử, không học | AI (Claude), chưa ai duyệt |
| `test.csv` của bộ công khai | – | 597 → 474 | Kiểm tra **cùng nguồn** | Tác giả bộ dữ liệu |

**Vì sao có tin AI sinh để học:** phiên bản trước chỉ học từ bộ công khai, nơi gần như không có tin nhắn cá nhân. Kết quả là mô hình báo nhầm **40/40** tin cá nhân bình thường trong bộ kiểm thử (vay mượn, chuyển tiền hộ, hẹn gặp, đặt vé…). Nhóm chưa có tin cá nhân thật, nên tạm dùng tin do AI soạn. Bộ để học và bộ để kiểm thử được soạn riêng; kiểm tra gần giống cho thấy 0 tin của bộ kiểm thử giống dữ liệu học.

**Chống rò rỉ:** tin trùng hoặc gần giống (≥ 80% giống nhau sau khi bỏ dấu và che số) được gom thành nhóm, và cả nhóm nằm cùng một phía khi chia tập và khi chia fold CV. Tập kiểm tra nào có tin gần giống dữ liệu học thì tin đó bị bỏ.

**Kết quả** (mô hình chọn bằng 5-fold CV theo nhóm: TF-IDF từ + ký tự + LR; "báo" trên web = Trung bình hoặc Cao):

| Tập | Cách | Bắt được | Báo nhầm tin hợp lệ | F1 | Bỏ sót | Báo nhầm |
|---|---|---|---|---|---|---|
| `test.csv` (474 tin, cùng nguồn) | Bộ chấm dấu hiệu | 53% | 31% | 0,33 | 36 | 125 |
| | Mô hình | 83% | 7% | 0,75 | 13 | 29 |
| | **Kết hợp trên web** | **84%** | **9%** | **0,74** | 12 | 34 |
| 10 tin báo (**độc lập**, chỉ có tin lừa đảo) | **Kết hợp trên web** | 9/10 | không đo được | – | 1 | – |
| 50 tin AI sinh (tham khảo) | **Kết hợp trên web** | 10/10 | 2/40 (5%) | 0,91 | 0 | 2 |
| Giữ riêng 70 tin (cùng nguồn) | **Kết hợp trên web** | 95% | 3% | 0,96 | 2 | 1 |

**So với phiên bản trước (chỉ học bộ công khai), trên `test.csv`:**
- Báo nhầm tin hợp lệ giảm từ 18% xuống 9%.
- Tỉ lệ bắt được tin rác giảm từ 95% xuống 84%.
- Tin báo: từ 10/10 xuống 9/10. Tin bị bỏ sót là tin mời làm đối tác "tăng doanh số eBay" (`VN_SCAM_00003`).
- Trên 40 tin cá nhân AI sinh: báo nhầm giảm từ 40/40 xuống 2/40. Hai tin còn bị báo nhầm là "Con chuyển hộ mẹ 300 nghìn tiền điện…" và "Đang bận, tí gọi lại".

**Cách đọc:**
- Kết quả trên tin AI sinh là **lạc quan**: bộ học và bộ kiểm thử do cùng một AI soạn nên văn phong giống nhau. Không nên đưa con số 5% vào báo cáo như tỉ lệ báo nhầm thực tế.
- Con số nên trích dẫn vẫn là `test.csv`: **bắt được ~84%, báo nhầm ~9%** (F1 0,74).
- Bộ chấm dấu hiệu một mình rất yếu, chỉ dùng để giải thích. Mô hình là bên quyết định có cảnh báo hay không (`combine_risk` trong `nlp/message_model.py`).
- Danh sách lỗi:
  - `reports/message/loi_bo_sot.csv`: tin bị bỏ sót.
  - `reports/message/loi_bao_nham.csv`: tin bị báo nhầm.
  - Bảng đầy đủ: `ket_qua_danh_gia.csv`, `ket_qua_cv.csv`, `tom_tat.json`.

**Giấy phép (kiểm tra lại 15/12/2026):**
- README của repo ghi **CC BY 4.0** (bản tiếng Việt và tiếng Anh). Repo **không có file LICENSE riêng**.
- CC BY 4.0 yêu cầu **ghi tên tác giả, link nguồn, link giấy phép và nói rõ đã chỉnh sửa gì**. Nhóm đã chỉnh sửa: lấy mẫu 250 tin, che link, đổi cấu trúc cột.

## E. Việc nhóm còn phải làm

1. **Đọc lại 150 tin nhãn 1** để tách quảng cáo rác khỏi lừa đảo và xếp nhóm thủ đoạn. Sau đó mới gọi mô hình là "phát hiện lừa đảo".
2. **Bổ sung dữ liệu thực tế** do thành viên tự thu thập: tin nhắn cá nhân bình thường, tin giao hàng, OTP, khuyến mãi hợp lệ, và tin lừa đảo đa dạng. Với mỗi tin cần xóa thông tin cá nhân, ghi nguồn, và chỉ đặt `verified` sau khi có người đọc.
3. **Thay 90 tin AI sinh để học bằng tin thật** khi nhóm thu thập được. Đổi các dòng `synthetic_train` sang `rejected` hoặc xóa đi, rồi chạy lại.
4. **Dựng tập kiểm tra độc lập có cả tin hợp lệ** từ dữ liệu ở bước 2, không lấy từ bộ công khai. Đây là cách duy nhất biết tỉ lệ báo nhầm thực tế.
5. Sau mỗi lần thêm dữ liệu, chạy lại `python nlp/validate_messages.py` rồi `python nlp/train_messages.py`, và cập nhật bảng ở mục D theo đúng lần chạy đó.
