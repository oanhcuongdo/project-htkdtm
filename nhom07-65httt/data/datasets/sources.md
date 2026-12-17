# Danh mục nguồn dữ liệu

## Udemy

- Trang chính: <https://www.udemy.com/>
- Quy tắc robots: <https://www.udemy.com/robots.txt>
- Điều khoản sử dụng: <https://www.udemy.com/terms/terms-of-use/>
- Sitemap được khai báo trong robots: <https://www.udemy.com/sitemap.xml>
- Bản chụp robots.txt: `datasets/sources/udemy/robots_2026-12-17.txt` (tải ngày 17/12/2026, SHA-256 trong tệp `.meta.json` cùng tên). Kết quả kiểm toán: `datasets/reports/robots.md`.
- Dữ liệu hiện có: `datasets/udemy_courses.csv`, gồm 3.001 bản ghi được thu thập ngày 18/11/2026.
- Các trường có trong CSV: tiêu đề, URL/slug khóa học, điểm đánh giá, số lượt đánh giá, thời lượng, số bài giảng/chương, URL ảnh và thời điểm thu thập.
- Trạng thái: **tạm dừng thu thập tự động cho đến khi có văn bản cho phép**. Nội dung Điều khoản sử dụng Udemy được lập chỉ mục hiện nêu rằng không cho phép scraping hoặc truy cập tự động. Robots có khai báo sitemap và cho phép một số mẫu URL, nhưng điều đó không thay thế sự cho phép trong điều khoản. Chưa có thông tin API hoặc văn bản chấp thuận.
- Cách nhập CSV hiện có: nhập dữ liệu cũ ngoại tuyến; pipeline này không tải trang Udemy.
- Hạn chế: không lưu HTML/JSON gốc; giá, giảng viên, danh mục, ngôn ngữ, cấp độ, mô tả và kỹ năng thiếu ở toàn bộ hoặc gần như toàn bộ bản ghi.

## khoahocre.com

- Trang chính: <https://khoahocre.com/>
- Trạng thái: **chưa đánh giá, không sử dụng**. Chưa xác minh được robots hiện tại và chưa có điều khoản hoặc văn bản cho phép; nguồn này không được crawl hay đưa vào dataset.

## SmartEdu nội bộ

- Tệp: `datasets/internal/courses.json`, gồm 24 khóa do nhóm tự biên soạn (5 khóa tiếng Anh, 19 khóa tiếng Việt). Mỗi khóa có 3 bài học và Quiz 10 câu.
- Trạng thái: **được phép sử dụng**. Đây là nội dung gốc của dự án, không sao chép từ Udemy hay nền tảng khác.
- `offer_type = INTERNAL`, không có URL ngoài. Giá chưa quyết định nên giữ `null`.

## Nguồn bổ sung

Chưa thêm nguồn nào khác. Trước khi tích hợp, cần rà soát robots, điều khoản và phương thức lấy metadata được cho phép.

## Tài liệu tham khảo vận hành

- Robots của Udemy (bản chụp 17/12/2026) khai báo sitemap, chặn mọi URL có query bằng `Disallow: /*?` (trừ phân trang `Allow: /*?p=`), chặn `/lecture/`, `/course/reviews-popup/`, `/api/` và một số đường dẫn khác. Trang `/course/<slug>/` không bị chặn. Đây chỉ là hướng dẫn URL, không phải giấy phép crawl.
- `scraper/robots.py` tự cài đặt so khớp ký tự đại diện `*`/`$` theo RFC 9309, vì `urllib.robotparser` coi `*` là ký tự thường và sẽ bỏ sót quy tắc `/*?`. Không đọc được robots.txt thì crawler mặc định chặn (fail closed).
- Nội dung Điều khoản Udemy được lập chỉ mục nêu hạn chế scraping/spidering tự động. Cần kiểm tra lại điều khoản chính thức và có văn bản cho phép hoặc API được phê duyệt trước khi bật thu thập.
- Thời điểm kiểm tra và trạng thái nguồn được ghi trong manifest/báo cáo của mỗi lần chạy pipeline.
