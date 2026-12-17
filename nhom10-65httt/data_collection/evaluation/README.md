# Đánh giá phương pháp trích xuất giá phòng

So sánh 3 phương pháp thu thập giá phòng từ trang đặt phòng, đo bằng Precision, Recall, F1 và độ chính xác từng trường.

| Mã | Phương pháp | Đầu vào |
| :--- | :--- | :--- |
| `ai_image` | Gemini đọc ảnh chụp màn hình (AI đa phương thức) | `samples/<id>.png` (hoặc `.jpg`, `.webp`) |
| `ai_text` | Gemini đọc văn bản sao chép từ trang | `samples/<id>.txt` |
| `rule_text` | Quy tắc / biểu thức chính quy, không dùng AI | `samples/<id>.txt` |

## 1. Chuẩn bị mẫu (khoảng 20 trang)

Với mỗi trang khách sạn trên Booking / Agoda / Traveloka (chọn ngày nhận phòng, 2 người lớn, 1 phòng):

1. **Ảnh**: chụp riêng bảng "Phòng trống" (Windows + Shift + S), lưu `samples/mau_01.png`.
2. **Văn bản**: bôi đen cùng bảng đó, Ctrl + C, dán vào `samples/mau_01.txt` (UTF-8).
3. **Đáp án**: tự đọc trang và ghi vào `samples/ground_truth.csv`, mỗi lựa chọn giá một dòng:

```csv
sample_id,roomType,price,taxFee,cancellation
mau_01,Phòng Deluxe Giường Đôi,2500000,300000,Miễn phí hủy trước 18/12
mau_01,Phòng Deluxe Giường Đôi,2300000,276000,Không hoàn tiền
```

- `price`: giá **1 đêm**, chỉ ghi số, **chưa cộng** thuế/phí nếu trang tách riêng. Trang hiện giá nhiều đêm thì chia cho số đêm.
- `taxFee`: thuế/phí cộng thêm cho 1 đêm, `0` nếu đã gồm.
- Nên chọn mẫu đa dạng: nhiều kênh, tiếng Việt và tiếng Anh, có giá gạch ngang, nhiều lựa chọn giá cho cùng loại phòng, trang dài bị cắt.

Ảnh chụp chỉ dùng nội bộ cho việc đánh giá; không đưa thông tin cá nhân (tên tài khoản, email) vào ảnh.

## 2. Chạy đánh giá

```bash
cd nhom10-65httt/data_collection/evaluation
node check_samples.mjs                      # kiểm tra bộ mẫu trước, không cần key
node evaluate_extraction.mjs                # cần GEMINI_API_KEY trong src/backend/.env
node evaluate_extraction.mjs --rules-only   # chỉ chạy phương pháp quy tắc, không cần key
node --test evaluate_extraction.test.mjs    # kiểm thử phần chấm điểm
```

`check_samples.mjs` báo mẫu thiếu ảnh/văn bản, ô đáp án trống hoặc sai định dạng, và giá đáp án không tìm thấy trong văn bản (thường do gõ nhầm số). Công cụ này không thay cho việc đối chiếu đáp án bằng mắt.

Khi bị giới hạn lượt, lỗi máy chủ hoặc lỗi mạng, script tự thử lại tối đa 3 lần. Nếu vẫn lỗi, lần chạy đó không được chấm và báo cáo sẽ ghi chú để chạy lại; kết quả AI trả về nhưng sai hoặc không đọc được thì vẫn bị tính lỗi.

Script nghỉ 2,5 giây giữa các lần gọi AI (`--delay` để đổi) để tránh bị giới hạn lượt. Không cần cài thêm thư viện.

## 3. Kết quả

- `results/evaluation_report.md`: bảng so sánh các phương pháp và lỗi theo từng mẫu.
- `results/rows.csv`: chi tiết từng dòng (khớp / bỏ sót / trích thừa).

### Cách chấm

1. Ghép dòng trích được với dòng đáp án: một cặp khớp khi **giá đúng** (lệch ≤ 1%) hoặc **tên phòng giống** (Jaccard theo từ, bỏ dấu ≥ 0,5).
2. **Precision** = dòng khớp / dòng trích được → đo mức trích thừa, "bịa".
   **Recall** = dòng khớp / dòng đáp án → đo mức bỏ sót.
   **F1** = 2·P·R / (P + R).
3. Trên các cặp đã khớp, tính tỉ lệ đúng của từng trường: tên phòng (giống ≥ 0,8), giá, thuế/phí, điều kiện hủy (quy về: miễn phí hủy / không hoàn tiền / khác).
4. **Dòng dùng được ngay** = % dòng đáp án lấy đúng cả giá và thuế/phí, tức nạp được mà không phải sửa tay.
