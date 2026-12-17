# Checklist vận hành và diễn tập CafeFlow

## Minh chứng ngày 10/12/2026

Mã backend đã chạy là `dc5abf3`. PostgreSQL demo dùng container và volume hiện có. Django của bản hiện tại chạy qua HTTP loopback với một CSDL PostgreSQL cô lập. Dữ liệu nghiệp vụ và tài khoản của ca HTTP là fixture.

| Loại minh chứng | Kết quả |
| --- | --- |
| PostgreSQL demo thật, chỉ đọc | Container báo healthy. Kiểm đếm 205 quan sát giá và 52 quan sát tỷ giá. DB mới có hai migration market; chưa có các bảng Tin, bản tin và snapshot thu mua. Không chạy migrate trên demo. |
| Django và PostgreSQL cô lập | Áp dụng đủ migration, `migrate --check` và `manage.py check` đạt. Tổng quan, thị trường, tỷ giá và CSS trả HTTP 200. |
| Thiếu dữ liệu và quyền qua HTTP | Giá và FX trả tập rỗng trước khi nạp fixture. Khách bị chặn ở API riêng; Tin chuyển sang trang đăng nhập. Analyst đăng nhập thật qua HTTP, đọc danh sách Tin rỗng và nhận 404 cho bài không tồn tại. Tài khoản ngoài nhóm nhận 403. POST tạo kế hoạch thiếu CSRF nhận 403. |
| Thu mua, xử lý và lịch sử qua HTTP | Kịch bản mẫu tính **80.495.801 VND**, cao hơn ngân sách **495.801 VND**. Snapshot đọc lại nguyên vẹn. Chạy rule nội bộ hai lần dùng cùng cảnh báo. Admin phân công, Analyst chuyển trạng thái, phiên bản cũ nhận 409. Bỏ giao thu hồi quyền đọc cả chi tiết lẫn lịch sử tổng hợp. Admin xử lý và gửi lại cùng yêu cầu mà không tăng số mục lịch sử. |
| Fallback và tích hợp chưa cấu hình | CRM tắt trả 503 cho tìm tổ chức. Endpoint ICO thiếu token trả 503 và không gọi nguồn. Transport AI mock trả JSON lỗi; bản tin lưu bản do backend sinh, đọc qua HTTP và loại cảnh báo ngân sách riêng. |
| Phục hồi cô lập | Khởi động lại PostgreSQL cô lập. Sau khi `pg_isready` báo sẵn sàng, API giá trở lại HTTP 200 mà không khởi động lại Django. Chưa ghi nhận mã HTTP trong khoảng PostgreSQL dừng. PostgreSQL demo vẫn healthy. |
| Kiểm thử tự động kế thừa | **367/367 backend** tại cùng SHA kỹ thuật, chạy ở phiên hồi quy trước. Không cộng số liệu này vào ca HTTP. |

### Lỗi phát hiện trong CF-011D

- **FX thiếu raw.** Lượt diễn tập tại `15316ee` tái hiện HTTP 500 khi một quan sát FX có giá và kỳ hợp lệ nhưng `run.raw_document = NULL`. Serializer đọc trực tiếp `run.raw_document.content_hash`, trong khi quan hệ raw cho phép rỗng. Bản sửa giữ nguyên hash có sẵn và trả JSON `null` khi thiếu raw hoặc hash rỗng. Schema và collector giữ nguyên.

### Hồi quy API FX sau bản sửa

Dùng cùng ba quan sát fixture trên một PostgreSQL cô lập để gọi HTTP vào Django trước và sau bản sửa. Trước sửa chạy mã tại `cb8de35`. Giữ nguyên nguồn, kỳ, loại tỷ giá và giá trị, rồi so sánh từng kết quả và danh sách chung.

| Fixture tại `GET /api/v1/exchange-rates/?rate_type=sell` | Trước sửa | Sau sửa |
| --- | --- | --- |
| USD có raw và hash | `200`, hash đã lưu | `200`, cùng hash |
| EUR thiếu tài liệu raw | `500` | `200`, `content_hash: null` |
| JPY có raw nhưng hash rỗng | `200`, `content_hash: ""` | `200`, `content_hash: null` |
| Danh sách chứa cả ba quan sát | `500` | `200`, trả đủ ba dòng |

Bản sửa `81b127d` đạt **8/8 test FX** và **369/369 test backend** trên PostgreSQL cô lập. So với 367/367 tại `dc5abf3`, bộ test tăng một ca scorer AI và một ca hồi quy FX. Django system check, `makemigrations --check --dry-run` và `migrate --check` đạt. PostgreSQL demo và volume giữ nguyên.

## Checklist trước buổi diễn tập

- [ ] Ghi SHA backend, cổng loopback, tên DB, trạng thái container, health check và các migration đã áp dụng. Kiểm tra mount và dung lượng đĩa. Dùng `pg_isready` cùng một truy vấn chỉ đọc để xác nhận DB đích.
- [ ] Với môi trường diễn tập được duyệt, kiểm tra `docker compose config --quiet db web`, `python manage.py check` và `python manage.py migrate --check`. Lệnh start web mặc định có migrate; chỉ dùng trên DB được phép cập nhật schema.
- [ ] Hồi quy FX trên DB riêng với đủ ba tình huống raw/hash. Đọc cả kết quả đã lọc và danh sách trộn, kiểm tra `null` chỗ thiếu, nguyên vẹn hash đã lưu và không mất quan sát.
- [ ] Chuẩn bị tài khoản Admin, Analyst, Analyst được giao và tài khoản ngoài nhóm. Tách tài khoản, DB và dữ liệu diễn tập khỏi demo được bảo toàn; ghi nhãn fixture trên minh chứng.
- [ ] Chốt nguồn Tin và quyền hiển thị/xử lý, transport và model AI, dashboard Superset và quyền Analyst. Thiếu điều kiện nào thì đánh dấu luồng đó còn mở.

## Kịch bản và minh chứng cần giữ

| Mốc | Thao tác diễn tập và bằng chứng cần giữ |
| --- | --- |
| CF-011A / CF-011D | Mở giá thật, đối chiếu ngày/đơn vị và nguồn, kiểm tra lịch sử thu và KPI SQL. Trên DB riêng, lặp một đầu vào và kiểm tra raw, số đếm, trạng thái cùng dashboard. Cần dashboard Superset và quyền thực tế trước khi chốt. |
| CF-011B / CF-011D | Khi là Analyst, tạo kế hoạch và snapshot; Admin phân công; Analyst xử lý; Admin thử bỏ giao và kiểm tra quyền. Ghi mã HTTP, ID snapshot/cảnh báo và số dòng lịch sử đã được phép xem. |
| CF-011C / CF-011D | Dùng tin có quyền sử dụng hoặc fixture có nhãn. Kiểm chứng dẫn chứng qua Tin, bản tin và thao tác thủ công. Với fixture, mô phỏng lỗi AI, giữ đầu ra fallback và đánh dấu rõ transport mock. |
| CF-011E | Lỗi FX thiếu raw đã được tái hiện và bản sửa đã qua kiểm chứng HTTP cô lập. Đính kèm kết quả hồi quy và đối chiếu lại trên môi trường nghiệm thu. Diễn tập phục hồi DB, ghi trạng thái trước và sau. |
| CF-DOC-004 | Gom biên bản của ba luồng, checksum hoặc SHA, ngày giờ, ảnh/log đã lọc, dữ liệu và vai trò, cùng các lỗi còn mở. Chỉ cập nhật trạng thái nghiệm thu sau khi đủ minh chứng và được xác nhận. |

Không dùng demo đang bảo toàn để tạo dữ liệu, gây lỗi hoặc thử phục hồi. Khi buổi diễn tập cần LLM thật, dữ liệu tin mới hoặc holdout, áp dụng điều kiện quyền nguồn và quy trình đánh giá riêng.
