# Vận hành các thay đổi Phase F3

## Trích đoạn đã được duyệt

Migration `market.0010_newsarticle_excerpt_permission` thêm tham chiếu quyền, dấu băm gắn trích đoạn với mã nguồn, URL và SHA-256 của tài liệu gốc, cùng cờ thu hồi. Hàng cũ giữ nội dung và provenance. Web yêu cầu nguồn nằm trong chính sách hiện hành và tài liệu có grant hợp lệ. API Tin tiếp tục trả trường `excerpt` rỗng.

Trước khi triển khai vào một DB đã sử dụng, sao lưu DB vào vị trí riêng và kiểm tra khả năng đọc bản sao lưu. Dùng launcher đúng môi trường để xác nhận tên DB, áp dụng migration, rồi mới khởi động mã mới. Backfill chỉ qua `import_open_news` với manifest và nội dung đã đối chiếu đúng tài liệu, đường dẫn và phiên bản. Rà lại quyền ở cấp tài liệu trước khi chạy, vì importer tin cậy hồ sơ mà người vận hành đã xác minh. File nhãn và holdout đang chấm phục vụ đánh giá riêng.

Khi quyền hiển thị bị thu hồi, đặt `excerpt_permission_revoked=True` trên đúng hàng đã đối chiếu. Lần nhập lại vẫn giữ cờ thu hồi. Giữ hai cờ Giacaphe tắt đến khi quyền RSS và highlights được xác nhận. Quyền hiển thị không cấp quyền gửi LLM hoặc lưu evidence. Luồng AI vẫn cần phê duyệt riêng cho từng mục đích.

## Hai phiên Django trước buổi thi

- Khởi động PostgreSQL bằng project/volume đã bàn giao. Dùng đúng cấu hình của từng launcher và xác nhận `current_database()` trước khi migrate hoặc khởi động. Cổng `18100` dùng `cafeflow_unified`, cổng `18101` dùng `cafeflow_procurement_demo`.
- Từng launcher lấy `DJANGO_SECRET_KEY` ổn định từ cấu hình cục bộ đã dùng của môi trường. Giữ riêng khóa giữa hai môi trường và giữ cùng giá trị khi khởi động lại một môi trường. Không sinh khóa theo mỗi lần chạy. Chỉ đưa tên biến và tên DB vào hồ sơ.
- Trong `src/backend`, dùng runtime Python của dự án và chạy `python manage.py check`. Từ hai terminal đã nạp riêng môi trường thật và DEMO, lần lượt chạy `python manage.py runserver 127.0.0.1:18100 --noreload` và `python manage.py runserver 127.0.0.1:18101 --noreload`. Kiểm tra `/login/` và một trang cần quyền sau khi khởi động.
- Django tự chọn `cafeflow_real_sessionid` / `cafeflow_real_csrftoken` hoặc `cafeflow_demo_sessionid` / `cafeflow_demo_csrftoken` từ tên DB. Sau lần đầu triển khai cấu hình cookie mới, đăng nhập lại để trình duyệt nhận tên mới. Khi QA, đăng nhập qua `/login/?next=/procurement/`, mở trang cần quyền, khởi động lại đúng tiến trình web rồi mở lại trong cùng trình duyệt. Thử logout từng môi trường và đối chiếu phiên còn lại.
- Nếu Huy xác nhận cần đặt lại mật khẩu, mở shell với biến môi trường của launcher 18100 và chạy câu lệnh đọc `SELECT current_database()`. Sau khi xác nhận `cafeflow_unified`, chạy `python manage.py changepassword review-analyst` hoặc thay username bằng `review-admin`. Django yêu cầu nhập tương tác.

## Điều kiện mở quyền Thu mua trên Superset

Giữ quyền Analyst chính thức tắt. Giữ hai dataset Thu mua trên kết nối DEMO và dataset thị trường/chất lượng trên kết nối unified. Builder được cấp để dựng dashboard DEMO. Rà soát quyền đọc/sửa, SQL Lab và database của Builder trước khi bàn giao lại. Bảo toàn dashboard và export.

Trước khi thay đổi sandbox, sao lưu metadata, cấu hình và bản export. Để cấu hình `ENABLE_TEMPLATE_PROCESSING` bền vững qua `recreate`, mount `superset_config.py` vào `/app/pythonpath/superset_config.py:ro` trong Compose override và chạy `src/superset/rls_procurement_setup.sql` (cấu hình 2 `Base` filter truy vấn `reporting.v_rls_identity` theo `{{ current_username() }}` và đặt `cache_timeout = -1` cho 2 dataset Thu mua). Chính sách duy trì từ chối mặc định cho tài khoản chưa ánh xạ, tài khoản bị khóa và Builder, không phụ thuộc vai trò phụ và không cho phép vượt RLS qua `extras.where` hoặc tạo dataset mới. Giữ giới hạn không cho phép ký tự nháy đơn `'` trong `superset_username`. Xem [RLS của Superset 6.1](https://superset.apache.org/admin-docs/6.1.0/security/) và [hồ sơ Thu mua DEMO](rls-va-du-lieu-demo-thu-mua.md).

## Nguồn và n8n chuẩn bị cho mốc sau

Trang thông tin công khai ICO liệt kê PDF archive ba tháng 9–11/2026. Hiệp đối chiếu 22 + 22 + 21 ngày, tổng 325 giá trong PDF. Giữ 105 dòng là mốc đã kiểm trong DB Huy trước Phase F3. Khi được duyệt backfill, dùng collector hiện có trên DB staging, xác thực tháng và hash PDF, lưu raw/run, đối chiếu cả năm chuỗi và chạy lại để xác nhận idempotence. S16–S17 đối chiếu riêng với PDF hiện hành tháng 12. S18–S20 còn thiếu XML gốc và hash. Giacaphe còn chờ quyền nguồn. [ICO](https://ico.org/resources/public-market-information/) · [Biên bản của Hiệp](kiem-chung-ico.md)

Hiếu báo các execution ngày 16/12 trên máy Hiếu đều hiển thị Success. ICO `97` lúc 14:30:03, Giacaphe Price `98` lúc 14:30:23, VCB FX `99` lúc 14:30:45, Giacaphe News `100` lúc 14:30:51 và Freshness Monitor `101` lúc 14:32:51. Cần đối chiếu execution mode, CollectionRun và phiên bản dữ liệu trước khi ghi nhận lịch chạy và phạm vi nguồn. Còn thiếu chuỗi bảy ngày và đối chiếu với DB của Huy.
