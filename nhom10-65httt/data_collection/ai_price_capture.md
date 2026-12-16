# Thu thập giá phòng bằng AI từ ảnh chụp màn hình

Phần việc: **thu thập dữ liệu và tiền xử lý**, Trịnh Thị Vân.

## 1. Vấn đề

Giá phòng trong hệ thống hiện là **dữ liệu ước tính**. Thu thập giá thật gặp hai rào cản:

- Booking, Agoda, Traveloka **cấm thu thập tự động** (scraping) trong điều khoản sử dụng.
- Ghi tay từng giá vào Excel rất chậm và dễ sai (gõ nhầm số, quên thuế/phí, nhầm giá nhiều đêm).

## 2. Giải pháp

Người dùng vẫn **tự xem trang** như bình thường, nhưng thay vì gõ tay, họ **chụp màn hình** (hoặc sao chép văn bản) bảng giá. AI đa phương thức (Gemini) **đọc ảnh và trích ra dữ liệu có cấu trúc**. Mọi dòng sau đó đi qua bộ kiểm tra và làm sạch sẵn có trước khi được nạp.

```
Người dùng xem trang đặt phòng
        │  chụp màn hình / sao chép văn bản
        ▼
Web: Quản lý dữ liệu → Nhập & kiểm tra giá phòng → "Từ ảnh hoặc văn bản (AI)"
        │  ảnh (base64, tự nén ≤ 4 MB) + ngữ cảnh: khách sạn, kênh, ngày nhận phòng
        ▼
Backend /api/ai/extract  (src/backend/ai-server.js)
        │  xác thực phiên Supabase → chỉ quản trị viên → giới hạn 10 lượt/5 phút
        │  Gemini: nhiệt độ 0, đầu ra JSON theo schema (structured output)
        ▼
Đọc kết quả  (src/backend/modules/price-extraction.js)
        │  quy giá nhiều đêm về giá/đêm, gắn cảnh báo khi AI không chắc chắn
        ▼
Kiểm tra & làm sạch  (src/frontend/src/services/priceImport.js – đã có)
        │  chuẩn hóa giá/ngày, khớp tên khách sạn, bắt trùng, cảnh báo giá bất thường
        ▼
Người dùng đối chiếu với trang gốc → Nạp vào room_price_snapshots
```

## 3. Ba phương pháp được so sánh

| Phương pháp | Cách làm | Ưu điểm | Hạn chế |
| :--- | :--- | :--- | :--- |
| **AI – ảnh chụp màn hình** | Gemini nhìn ảnh, trả về JSON theo schema | Dùng được với mọi trang, kể cả trang không cho sao chép; hiểu bố cục (giá gạch ngang, thuế/phí ở dòng dưới) | Cần key, tốn thời gian gọi API; có thể đọc sai chữ mờ |
| **AI – văn bản** | Gemini đọc văn bản sao chép | Chữ chính xác tuyệt đối (không phải nhận dạng ảnh) | Mất bố cục: giá dễ bị gán nhầm phòng khi văn bản lộn xộn |
| **Quy tắc (không AI)** | Biểu thức chính quy + duyệt từng dòng | Nhanh, miễn phí, không gửi dữ liệu ra ngoài, kết quả ổn định | Phải viết quy tắc cho từng kiểu trang; gặp định dạng lạ là hỏng |

Phương pháp quy tắc là **mốc đối chứng (baseline)**: AI chỉ đáng dùng nếu tốt hơn rõ rệt.

## 4. Kỹ thuật đáng chú ý

- **Structured output**: gửi kèm JSON Schema (`EXTRACTION_SCHEMA`), buộc AI trả đúng các trường `roomType, price, taxFee, currency, nights, cancellation, breakfast, confidence`, nên không cần đoán cấu trúc câu trả lời.
- **Nhiệt độ 0**: cùng một ảnh cho kết quả ổn định, phù hợp bài toán trích xuất, không cần sáng tạo.
- **Chống "bịa"**: prompt yêu cầu chỉ lấy những gì nhìn thấy; mỗi dòng có `confidence`, dưới 0,6 thì gắn cảnh báo; người dùng phải xác nhận trước khi nạp.
- **Chuẩn hóa nghiệp vụ**: giá gạch ngang → lấy giá sau giảm; "2 đêm" → chia về giá/đêm; "+VND 300.000 thuế và phí" → `taxFee`.
- **Bảo mật**: key Gemini chỉ ở backend; chỉ quản trị viên được gọi; ảnh không lưu lại trên máy chủ.

## 5. Đánh giá

Xem `evaluation/README.md`. Chỉ số: Precision, Recall, F1 theo dòng; độ chính xác từng trường; tỉ lệ dòng dùng được ngay; thời gian trung bình.

Ngay trong lần chạy thử đầu tiên, bộ đánh giá đã phát hiện phương pháp quy tắc **không nhận ra "Biệt thự Hồ Bơi Riêng" là tên phòng**, vì `\b` của JavaScript không hiểu chữ có dấu, nên gán nhầm giá biệt thự cho phòng Deluxe. Lỗi đã được sửa và thêm ca kiểm thử.

## 6. Giới hạn

- AI có thể đọc sai, nên bước **đối chiếu trước khi nạp là bắt buộc**.
- Giá quan sát là giá hiển thị tại thời điểm xem, không phải giá giao dịch hay doanh thu (Đề cương mục 3.3).
- Chỉ thu thập quy mô nhỏ, do người dùng tự xem trang; không tự động truy cập nền tảng đặt phòng.
- Muốn dùng AI phải chạy backend (`npm run ai:server`) và có `GEMINI_API_KEY`. Phương pháp quy tắc thì chạy được không cần key.

## 7. Tệp mã nguồn

| Tệp | Vai trò |
| :--- | :--- |
| `src/backend/modules/price-extraction.js` | Prompt, JSON Schema, kiểm tra đầu vào, đọc kết quả |
| `src/backend/ai-server.js` | Thêm endpoint `/api/ai/extract` (dùng chung xác thực, giới hạn lượt) |
| `src/backend/tests/price-extraction.test.js` | 6 ca kiểm thử với Gemini giả lập |
| `src/frontend/src/components/AiPriceCapture.jsx` | Giao diện dán ảnh / văn bản, chọn ngữ cảnh |
| `src/frontend/src/services/aiPriceExtraction.js` | Nén ảnh, gọi backend |
| `src/frontend/src/services/priceTextExtraction.js` | Phương pháp quy tắc (baseline) |
| `src/frontend/tests/priceTextExtraction.test.js` | Kiểm thử phương pháp quy tắc |
| `data_collection/evaluation/` | Script đánh giá, so sánh 3 phương pháp |
