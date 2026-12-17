# Kiểm toán robots.txt nguồn Udemy

Thời điểm tạo: 2026-12-17T12:41:05+00:00

- Bản chụp: `robots_2026-12-17.txt` (tải lúc 2026-12-17T12:12:56+00:00)
- SHA-256: `7234d638dc4cb3eb45acf51344e6403a591fbd6455c7ef8fae04fadb39cac803`
- User-agent kiểm tra: `PublicCourseResearch/1.0` (áp dụng nhóm `User-agent: *`)
- Sitemap khai báo: https://www.udemy.com/sitemap.xml
- Crawl-delay cho nhóm này: không khai báo (crawler dùng tối thiểu `request_delay` trong cấu hình)

## Kết quả theo loại URL crawler có thể gọi

| Loại URL | URL ví dụ | Kết quả | Quy tắc khớp |
|---|---|---|---|
| Sitemap gốc (chế độ sitemap) | `https://www.udemy.com/sitemap.xml` | Cho phép | Không có quy tắc khớp (mặc định cho phép) |
| Trang khóa học đã chuẩn hóa (không query) | `https://www.udemy.com/course/python-basics/` | Cho phép | Không có quy tắc khớp (mặc định cho phép) |
| Trang khóa học có tham số theo dõi | `https://www.udemy.com/course/python-basics/?ref=campaign` | **Chặn** | `Disallow: /*?` |
| Trang danh sách có phân trang (chế độ listing) | `https://www.udemy.com/courses/?p=2` | Cho phép | `Allow: /*?p=` |
| Trang danh sách có bộ lọc/sắp xếp | `https://www.udemy.com/courses/development/?sort=popularity` | **Chặn** | `Disallow: /*?` |
| API khóa học | `https://www.udemy.com/api-2.0/courses/` | Cho phép | `Allow: /api-2.0/courses/` |
| Popup đánh giá khóa học | `https://www.udemy.com/course/reviews-popup/` | **Chặn** | `Disallow: /course/reviews-popup/` |
| Bài giảng bên trong khóa học | `https://www.udemy.com/lecture/123/` | **Chặn** | `Disallow: /lecture/` |

## Kết luận

- Crawler chỉ gửi URL khóa học đã bỏ query (`/course/<slug>/`) và sitemap; cả hai đều được robots cho phép.
- URL có query bị chặn bởi `Disallow: /*?`, trừ phân trang `?p=` được mở bằng `Allow: /*?p=`. Bộ so khớp tự viết hỗ trợ ký tự đại diện theo RFC 9309; `urllib.robotparser` của Python không hỗ trợ nên không được dùng.
- **Robots.txt chỉ là hướng dẫn kỹ thuật, không phải giấy phép.** Điều khoản sử dụng Udemy hạn chế truy cập tự động, nên crawler vẫn bị khóa (`source_authorized: false`) cho đến khi có văn bản cho phép hoặc API được phê duyệt. Xem `datasets/sources.md`.
