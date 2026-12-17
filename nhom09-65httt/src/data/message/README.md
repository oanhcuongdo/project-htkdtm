# Bộ dữ liệu tin nhắn (SMS / Zalo / Messenger / Email)

File chính: `vietnamese_scam_messages_candidates.csv` (UTF-8 có BOM, mỗi dòng một tin nhắn).
Bản gốc trước khi chuẩn hóa: `vietnamese_scam_messages_candidates.v0.bak.csv`.
Kiểm tra file trước khi commit: `python nlp/validate_messages.py` (chạy khi đứng ở thư mục `src/`).

## Các cột

| Cột | Giá trị hợp lệ | Ý nghĩa |
|---|---|---|
| `message_id` | `VN_SCAM_00001`, `VN_HAM_00001`… | Mã duy nhất, không dùng lại khi xóa dòng. `SCAM` cho tin lừa đảo, `HAM` cho tin bình thường |
| `text` | chuỗi | Nội dung tin nhắn. Giữ nguyên chính tả, không dấu, viết tắt như bản gốc. Không thêm `...` |
| `is_scam` | `1` / `0` | 1 = tin rác hoặc nghi ngờ lừa đảo (nguồn công khai gộp hai loại), 0 = tin bình thường |
| `scam_group` | tên nhóm trong `nlp/manual_labels.py` | Cùng 10 nhóm với mô hình NLP bài báo. Tin bình thường ghi `KHONG_PHAI_LUA_DAO` |
| `channel` | `sms`, `zalo`, `messenger`, `instagram`, `telegram`, `email`, `cuoc_goi`, `khong_ro` | Kênh gửi |
| `is_full_text` | `1` / `0` | 1 = nguyên văn đầy đủ, 0 = chỉ là trích đoạn |
| `has_diacritics` | `1` / `0` | Tin có dấu tiếng Việt hay không (SMS lừa đảo hay viết không dấu) |
| `source_type` | `news`, `official_warning`, `user_report`, `self_collected`, `public_dataset`, `synthetic`, `synthetic_train` | Nguồn; hai loại synthetic là tin AI soạn, không phải tin thực tế |
| `source_url` | URL | Bắt buộc với `news` và `official_warning` |
| `source_date` | `YYYY-MM-DD` hoặc để trống | Ngày đăng của nguồn |
| `verification_status` | `pending_review`, `verified`, `rejected`, `source_labeled` | `verified`: thành viên nhóm đã gán và duyệt. `source_labeled`: nhãn do tác giả bộ dữ liệu công khai gán, nhóm chưa đọc lại (annotator = `tac_gia_vietnamese_sms_dataset`, reviewer để trống). Huấn luyện dùng cả hai, báo cáo phải nói rõ |
| `annotator`, `reviewer` | tên viết tắt | Người gán nhãn và người duyệt phải khác nhau khi đặt `verified` |
| `note` | chuỗi | Ghi chú tự do |

## Quy tắc

1. **Đối chiếu nguyên văn** với bài gốc trước khi đặt `verified`. Nếu bài chỉ thuật lại ý ("kẻ gian nhắn rằng…") thì không phải tin nhắn, đặt `rejected`.
2. **Dữ liệu cá nhân:** thay số điện thoại, số tài khoản, họ tên người thật bằng `<SDT>`, `<STK>`, `<TEN>`. Đường link giữ dạng đã che (`hxxps://abc[.]xyz`) để tránh bấm nhầm.
3. **Tin bình thường (`is_scam = 0`) là bắt buộc,** vì không có chúng thì không huấn luyện được. Ưu tiên những tin *trông giống* lừa đảo nhưng hợp lệ: OTP thật của ngân hàng, thông báo giao hàng, nhắc cước nhà mạng, tin khuyến mãi. Ghi `source_type = self_collected` và ẩn thông tin cá nhân.
4. `synthetic_train` hiện được dùng để huấn luyện thử nghiệm; `synthetic` dùng kiểm thử tình huống riêng. Cả hai đang chờ duyệt, không phải dữ liệu thực tế và không chứng minh chất lượng ngoài thực tế. Không dùng tin tự sinh làm tập kiểm thử thực tế độc lập.
5. **Không trùng lặp:** cùng một mẫu tin đăng ở nhiều báo chỉ giữ một dòng, ghi các URL khác vào `note`.

## Mục tiêu tối thiểu trước khi huấn luyện

- ≥ 300 dòng `verified`, trong đó ≥ 100 tin bình thường.
- Mỗi nhóm `scam_group` dùng để phân loại có ≥ 20 tin. Nhóm ít hơn thì gộp vào `LUA_DAO_KHAC`, hoặc chỉ làm bài toán 2 lớp (lừa đảo / không).
- Đánh giá chỉ trên tin thật (`news`, `official_warning`, `user_report`, `self_collected`).

Tập kiểm thử cùng nguồn công khai chỉ phản ánh dữ liệu cùng nguồn. Các mẫu báo từng được dùng phát triển luật không phải tập kiểm thử cuối độc lập. Mô hình bàn giao được huấn luyện lại trên toàn bộ tập học, nên các chỉ số của mô hình huấn luyện trên phần train không phải đánh giá trực tiếp trọng số bàn giao. Sau khi đổi luật hoặc quy trình phải chạy lại đánh giá; lưu kết quả cũ trước khi chạy vì script ghi đè báo cáo và mô hình.
