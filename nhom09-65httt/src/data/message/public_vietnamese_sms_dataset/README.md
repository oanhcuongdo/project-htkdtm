# vietnamese_sms_dataset (bản sao để huấn luyện mô hình tin nhắn)

- Nguồn: https://github.com/HaiNam25023332/vietnamese_sms_dataset (tải ngày 14/12/2026)
- Tác giả: Trần Nguyễn Thái Tuấn, Lê Hoàng Khang, Nguyễn Minh Tài, Nguyễn Văn Thắng
- Giấy phép: **Creative Commons Attribution 4.0 (CC BY 4.0)**. Khi dùng trong báo cáo, slide hoặc web app phải ghi nguồn tác giả và link như trên.
- Nhãn: `0` = hợp lệ, `1` = rác **hoặc** lừa đảo (quảng cáo rác và lừa đảo bị gộp chung).
- Thông tin cá nhân đã được tác giả thay bằng `[PHONE]`, `[BANK_ACC]`, `[MONEY]`, `[NUMBER]`, `[TIME]`, `[DATE]`…

| File | Số tin | Ghi chú |
|---|---|---|
| `full_dataset.csv` | 2.991 | `message_id, date, message, label` |
| `train.csv` | 2.394 | Có 303 tin lặp lại và 27 tin trùng với test. `nlp/train_messages.py` tự loại các tin này |
| `test.csv` | 597 | Chỉ dùng để đánh giá cuối |

Các file được giữ nguyên như bản tải về, không chỉnh sửa.
