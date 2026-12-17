# Lịch công bố, ngày nghỉ và trạng thái không có dữ liệu mới

**Đối chiếu:** 14/12/2026, UTC+07
**Mục tiêu:** căn cứ cho cuộc chốt policy với Hiếu và log n8n 7 ngày. Đây là policy đề xuất dựa trên trang nguồn; ngày đăng thực tế của từng bản phải lấy từ raw/timestamp.

## Lịch theo nguồn

| Nguồn | Điều đã xác nhận trên trang nguồn | Lịch đề xuất | Ngày nghỉ / không có bản mới |
| --- | --- | --- | --- |
| **ICO I-CIP** | Giá chỉ báo đăng hằng ngày; ICO ghi PDF được tải lên trước 10:00 GMT = 17:00 ICT. Trang tách PDF tháng hiện tại khỏi PDF các tháng trước. | **Lịch chạy workflow chính thức giữ `14:30 ICT` (`Asia/Ho_Chi_Minh`) theo PR #42.** Phương án `18:30 ICT` (sau cửa sổ công bố + 90 phút đệm) chỉ ghi nhận là **đề xuất tối ưu tương lai**, chưa áp dụng. | Tại mốc `14:30 ICT`, nếu dữ liệu ngày mới chưa được công bố, phân loại theo policy (`NO_NEW_EXPECTED` / `UNCHANGED`) và **không coi dữ liệu cũ là dữ liệu mới**. Không tạo dòng giá 0. Nếu qua 17:00 ICT mà ngày giao dịch trước vẫn thiếu, xếp `NO_NEW_DELAY`. |
| **Giacaphe giá** | Trang ghi giá nội địa cập nhật hằng ngày, nhưng không công bố giờ cố định hoặc lịch nghỉ. Giá theo ngày, vùng và đơn vị thu mua. | Workflow đặt 14:30 ICT, một lần/ngày. Đối chiếu với ngày nguồn và giữ nguyên timestamp trong dữ liệu. | Không tự suy ngày nghỉ của nguồn theo lịch ngân hàng. Nếu trang vẫn cùng ngày/hash, ghi `NO_NEW`/unchanged; nếu trang không đọc được hoặc cấu trúc đổi thì `SOURCE_ERROR`. |
| **Vietcombank FX** | Trang chính thức có timestamp cập nhật, Excel và liên kết XML; ghi tỷ giá chỉ mang tính tham khảo. Không thấy lịch giờ cố định. | Dùng `DateTime` của XML làm `effective_at`, không gán ngày chạy làm ngày hiệu lực. Workflow đặt 14:30 ICT, một lần/ngày. Đối chiếu thời điểm hiệu lực với bảng nguồn. | Cuối tuần/ngày nghỉ có thể giữ nguyên timestamp/tỷ giá. Cùng timestamp và cùng giá là `NO_NEW_EXPECTED` hoặc unchanged, không phải lỗi. Nếu ngày hiệu lực lùi sau ngày làm việc mà nguồn vẫn chưa cập nhật, bật cờ chậm nguồn. |
| **Giacaphe/VietnamBiz tin** | Không có lịch công bố cố định; RSS hoặc trang có thể có nhiều tin hoặc không có tin mới trong một lần poll. | Lịch thu tin riêng chỉ chạy sau khi quyền nguồn được chốt; polling một lần/ngày để chuẩn bị thử nghiệm. | Feed truy cập hợp lệ nhưng không có bài mới là `NO_NEW_ARTICLES`; lỗi tải/parse feed là `SOURCE_ERROR`. Hiện collector Giacaphe đang báo lỗi khi không có item hợp lệ, nên chưa được tự đổi lỗi này thành `NO_NEW_ARTICLES` cho tới khi code phân biệt feed rỗng hợp lệ với parse lỗi. |

## Trạng thái chuẩn để ghi log (quy ước policy — chưa triển khai đầy đủ trong collector/API)

> **Lưu ý hiện trạng:** Các mã trạng thái dưới đây là quy ước phân loại khi đối chiếu log và nâng cấp collector/API về sau; hiện collector/API chưa tự động trả đầy đủ các mã `NO_NEW_EXPECTED`, `NO_NEW_DELAY` hay `NO_NEW_ARTICLES`.

- `NEW_DATA`: nguồn hợp lệ và ngày hiệu lực mới nhất tiến lên so với lần trước.
- `REVISED_ONLY`: nguồn hợp lệ, sửa giá cũ nhưng ngày mới nhất không đổi.
- `UNCHANGED`: raw/giá đã kiểm tra, không có thay đổi so với lần trước.
- `NO_NEW_EXPECTED`: ngày nghỉ/cuối tuần hoặc chưa tới giờ công bố; dữ liệu cũ vẫn được giữ và hiển thị trạng thái ngày nguồn riêng.
- `NO_NEW_DELAY`: đã qua giờ công bố dự kiến nhưng dữ liệu vẫn chưa tới ngày giao dịch trước; tạo cảnh báo freshness theo số ngày giao dịch, không thay số cũ.
- `SOURCE_ERROR`: lỗi HTTP, XML/PDF không hợp lệ, schema đổi hoặc feed không parse được; ghi lỗi và giữ dữ liệu cũ.
- `LOCKED`: collector khác đang chạy (HTTP 409); không retry vòng lặp và không tính là lần nạp thành công.

API n8n hiện trả trạng thái `succeeded` cùng bộ đếm nhưng không trả `latest_effective_date`; vì vậy `succeeded` không đồng nghĩa với có giá mới. Khi nghiệm thu 7 ngày, đối chiếu từng `run_id`/`raw_document_id`/hash trong `raw_collection_run`, `raw_document` và ngày mới nhất trong `dw_price_observation`. Chỉ đánh dấu ngày có giá mới nếu ngày hiệu lực thực sự tiến lên. Không dùng `unchanged_count > 0` làm bằng chứng rằng nguồn đã công bố dữ liệu cho ngày hiện tại.

## Lịch nghỉ đã đối chiếu

- Trong cửa sổ log dự kiến **14–20/12/2026**, không có ngày nghỉ lễ toàn quốc đã công bố; **19/12 và 20/12 là thứ Bảy, Chủ nhật**. Đây là kỳ cuối tuần bình thường, không có căn cứ để kỳ vọng mọi nguồn có bản mới.
- Lịch Nhà nước năm 2027 công bố: Tết 04–10/02; nghỉ năm mới 01–03/01; Hùng Vương 16–18/04; 30/04–03/05; Quốc khánh 02–05/09; Ngày Văn hóa Việt Nam 24/11. Lịch doanh nghiệp có thể chọn phương án trong một số dịp; với VCB phải xác nhận thêm lịch hoạt động ngân hàng thực tế.
- Tại thời điểm kiểm tra 14/12/2026 14:37 ICT, PDF ICO tháng 12 có giá gần nhất đến **10/12**; dòng 11/12 và 14/12 còn trống. 14/12 là trước giờ công bố 17:00 ICT nên dòng ngày hiện tại chưa thể dùng để kết luận lỗi. Dòng 11/12 đã quá cửa sổ công bố của ngày giao dịch trước, nên nếu vẫn trống sau 18:30 ngày 14/12 thì xếp `NO_NEW_DELAY`, không xếp nghỉ cuối tuần.
- Trang Vietcombank tiếng Việt hiển thị bảng cập nhật lúc **13:42 ngày 14/12/2026** trong lần đối chiếu này; lấy timestamp trong XML làm nguồn sự thật cho lần collector, không cố định giờ 13:42.

## Bắt đầu log n8n 7 ngày

Workflow JSON giữ lịch chạy chính thức **`14:30 ICT` (`Asia/Ho_Chi_Minh`)** theo PR #42 (phương án `18:30 ICT` chỉ là đề xuất tối ưu tương lai, chưa áp dụng). Cấu hình n8n lưu execution thành công và lỗi 336 giờ (14 ngày), đủ giữ tối thiểu 7 ngày. Mỗi ngày trong đợt phải có execution record, kể cả khi chưa có dữ liệu mới; 7 ngày log là **7 ngày lịch có execution**, không phải 7 ngày có giá.

Trạng thái khởi động trên máy tại ngày đối chiếu: Docker engine chưa sẵn sàng, không thấy n8n/PostgreSQL đang chạy; biến `N8N_INTERNAL_TOKEN` chưa có trong `.env`. Vì vậy **chưa có log mới nào được ghi** và bộ đếm 7 ngày chưa bắt đầu. Sau khi engine hoạt động và credential n8n đã cấu hình, chạy một lần thủ công để xác nhận endpoint rồi bật workflow; lưu thời điểm `active=true` làm ngày 0 của đợt.

## Nguồn

- [ICO Public Market Information](https://ico.org/resources/public-market-information/) — công bố hằng ngày trước 10:00 GMT, PDF hiện tại và archive.
- [PDF ICO tháng 12/2026](https://ico.org/documents/I-CIP.pdf) — trạng thái dòng ngày quan sát tại thời điểm kiểm tra.
- [Trang giá nội địa Giacaphe](https://giacaphe.com/gia-ca-phe-noi-dia/).
- [Trang tỷ giá Vietcombank](https://www.vietcombank.com.vn/vi-VN/KHCN/Cong-cu-Tien-ich/Ty-gia) · [XML](https://portal.vietcombank.com.vn/Usercontrols/TVPortal.TyGia/pXML.aspx).
- [Lịch nghỉ 2026 của Chính phủ](https://en.baochinhphu.vn/ministry-of-home-affairs-announces-2026-holiday-schedule-111251017163421877.htm) · [lịch 2027 của Chính phủ](https://en.baochinhphu.vn/viet-nam-announces-2027-public-holiday-schedule-111261012155048477.htm).
