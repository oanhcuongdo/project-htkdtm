# Rà soát quyền dùng nguồn tin cho AI

**Ngày kiểm tra:** 05/12/2026  
**Phạm vi:** hai nguồn tin được nêu trong kế hoạch hiện tại: Giacaphe và VietnamBiz. Đây là rà soát thông tin công khai, không phải kết luận pháp lý hay giấy phép sử dụng.

## Kết luận nhanh

Chưa có nguồn nào trong danh sách được xác nhận công khai là cho phép đồng thời (1) thu thập định kỳ metadata, (2) lưu trích đoạn, và (3) gửi nội dung cho dịch vụ AI để phân tích. Vì vậy, hiện chưa nên đưa trích đoạn/bài viết từ hai nguồn vào bộ dữ liệu AI thật. Có thể tiếp tục chuẩn bị tích hợp metadata ở chế độ chờ quyền; việc RSS hoặc trang web đọc được không tự cấp quyền lưu trữ hay xử lý AI.

| Nguồn | Metadata | Lưu trích đoạn | Phân tích AI | Bằng chứng và cách xử lý |
| --- | --- | --- | --- | --- |
| **Giacaphe** (giacaphe.com, RSS FeedBurner) | **Chưa xác định** quyền thu thập tự động. Trang công khai và có liên kết RSS, nhưng chưa thấy giấy phép cho crawl/lưu metadata. | **Chưa xác định**. RSS có thể cung cấp mô tả ngắn; điều khoản trên site ghi “Nội dung đang được cập nhật…”, không nêu phạm vi cấp phép. | **Chưa xác định**; không thấy cho phép gửi trích đoạn/bài viết cho mô hình AI. | Chỉ giữ URL nguồn và thông tin cần để xin phép; không thu nội dung RSS vào corpus AI cho tới khi có xác nhận. Hỏi chủ nguồn qua info@giacaphe.com. |
| **VietnamBiz** (vietnambiz.vn) | **Chưa xác định** quyền thu thập tự động. Trang hiển thị tiêu đề, chuyên mục, thời gian và mô tả, nhưng thông báo bản quyền không cấp phép khai thác định kỳ. | **Chưa xác định**. Chân trang yêu cầu dẫn nguồn gốc chính xác và nói người dùng tự chịu trách nhiệm về bản quyền khi trích/dùng lại; đây không phải giấy phép lưu trữ. | **Chưa xác định**; chưa thấy điều khoản cho phép xử lý bằng AI. Nhiều bài tổng hợp nguyên văn từ cơ quan báo chí khác, nên cần làm rõ quyền với cả bên nắm quyền bài gốc. | Không crawl bài, không lưu excerpt, không gửi nội dung cho AI cho tới khi có thỏa thuận rõ. Liên hệ info@vietnambiz.vn và hỏi rõ cả quyền với nội dung bên thứ ba. |

## Phân biệt trong dự án

Collector Giacaphe hiện lấy RSS, lưu tiêu đề, URL, ngày đăng, chủ đề và trường description/summary tối đa 220 ký tự; không tải thân bài và không đọc content:encoded. Đây là giới hạn kỹ thuật trong [giacaphe_news.py](../src/backend/market/giacaphe_news.py), không phải sự cho phép từ chủ nguồn. Chưa tìm thấy collector VietnamBiz trong mã hiện tại.

## Điều kiện cần xác nhận trước khi dùng dữ liệu thật

Xin xác nhận bằng văn bản hoặc dùng feed/API có điều khoản cấp phép nêu rõ:

1. Trường metadata nào được thu thập, tần suất và thời hạn lưu.
2. Được lưu trích đoạn bao nhiêu ký tự và có yêu cầu ghi nguồn/liên kết hay xóa khi có yêu cầu không.
3. Được dùng trích đoạn cho suy luận/phân tích AI nội bộ hay không; dữ liệu có được gửi tới nhà cung cấp mô hình hoặc dùng để huấn luyện hay không.
4. Với nội dung tổng hợp/dẫn lại, ai có quyền cấp phép và thỏa thuận có bao gồm bài gốc không.

Khi chưa xác nhận, dùng dữ liệu giả lập hoặc nguồn có giấy phép phù hợp cho kiểm thử đầu-cuối. Có thể lưu URL nguồn cùng mã trạng thái “chưa xác định quyền” để theo dõi; không tải toàn văn. Khi có giấy phép, lưu kèm bản ghi nguồn, URL điều khoản/biên bản cấp quyền và giới hạn lưu trữ trong cấu hình nguồn.

## Nguồn công khai đã đối chiếu

- [RSS Giacaphe](https://feeds.feedburner.com/giacaphe) — liên kết RSS được đặt trên trang Giacaphe.
- [Điều khoản sử dụng Giacaphe](https://giacaphe.com/gioi-thieu/dieu-khoan-su-dung/) — tại ngày kiểm tra chỉ hiện “Nội dung đang được cập nhật…”.
- [Trang chủ VietnamBiz](https://vietnambiz.vn/) — thông báo “Trách nhiệm về thông tin” yêu cầu dẫn chính xác cơ quan báo chí phát hành khi trích dẫn và đặt trách nhiệm bản quyền cho người dùng.
- [README dự án](../README.md#nguồn-tin-ngành) — ghi Giacaphe và VietnamBiz là các nguồn tin dự kiến, với điều khoản/quyền lưu nội dung là điểm cần xác minh.
