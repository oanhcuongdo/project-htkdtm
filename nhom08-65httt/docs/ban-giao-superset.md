# Bàn giao Superset cho Trang

Phạm vi gồm CF-002C.3, CF-011A và minh chứng R11. Môi trường dựng dashboard dùng dự án Compose riêng, DB nghiệp vụ riêng và metadata Superset riêng. Tái sử dụng image đúng phiên bản khi có. Các volume demo, n8n và ứng dụng khác không tham gia triển khai này.

## 1. Kiểm tra và khởi động cục bộ

1. Mở **Docker Desktop** từ Start Menu nếu Engine chưa sẵn sàng. Chờ Linux Engine hiện đang chạy rồi kiểm tra `docker version`, `docker compose version` và cổng 8088. Tag dự án là `apache/superset:4.1.2`; image CafeFlow bổ sung driver PostgreSQL và script khởi tạo. Kiểm kê cache bằng `docker image ls` và kiểm tra volume đích trước khi khởi động.
2. Từ `nhom08-65httt/src`, dùng tệp môi trường cục bộ ngoài Git dành riêng cho BI và truyền tường minh tên project mới. Kiểm tra `docker compose -p cafeflow-bi-review --env-file <env-local> config --quiet db superset-db-init superset`. Giữ `SUPERSET_BIND_HOST=127.0.0.1` và `SUPERSET_PORT=8088` nếu cổng trống. Dùng thông tin PostgreSQL, metadata, admin Superset và tài khoản BI riêng của môi trường đó. Chọn tên DB metadata khác DB nghiệp vụ. Lưu thông tin đăng nhập trong nơi quản lý mật khẩu nội bộ.
3. Chỉ khởi động `db` trước để chuẩn bị DB nghiệp vụ cô lập. Kiểm tra project/volume thật trước mọi lệnh DDL. Chuẩn bị schema và dữ liệu được phép bằng bản dữ liệu cô lập hoặc migration đã duyệt. DDL tám view cần bảng `news_article`; bảng có thể rỗng. Chạy script tạo view và quyền BI trên DB cô lập theo README. Với môi trường mới, rà lại các quyền kế thừa từ `PUBLIC`; dùng init metadata của Compose trên DB riêng vì init thay đổi quyền ở cấp database. [README nhóm](../README.md#khởi-tạo-và-bàn-giao-apache-superset-bi)
4. Khi có image đã kiểm tra, dùng đúng project và env ở trên với `up -d --no-build --pull never db superset-db-init superset`. Kiểm tra container healthy, `GET /health`, màn hình đăng nhập và dashboard sau đăng nhập ở `http://127.0.0.1:8088/`. Chỉ dùng datasource **CafeFlow PostgreSQL (BI Read-Only)** và schema `reporting`. Chạy truy vấn đối chiếu bằng **tài khoản BI đăng nhập trực tiếp**, đối chiếu đủ tám view và kiểm tra quyền từ chính datasource Superset. [SQL đối chiếu](../src/database/kiem-tra-reporting-views.sql)

## 2. Quyền và kiểm tra nghiệm thu

| Tài khoản | Quyền cần có | Điều kiện kiểm tra |
| --- | --- | --- |
| PostgreSQL BI | Login riêng, CONNECT DB nghiệp vụ, USAGE schema reporting và SELECT tám view. | Đọc được mọi view theo danh mục. Kiểm tra quyền hiệu lực đối với bảng gốc, `auth_user`, CREATE, TEMP, quyền ghi view/bảng và database khác. Nếu cần bỏ quyền TEMP kế thừa từ `PUBLIC`, thực hiện trên DB BI cô lập sau khi duyệt. |
| Trang | Tài khoản Superset riêng. Bootstrap hiện gán Alpha + `sql_lab`; kiểm tra và giới hạn quyền datasource vào kết nối BI. Chỉ giữ SQL Lab nếu Trang thực sự dùng để đối chiếu. | Đăng nhập, tạo/sửa dataset, chart và dashboard của mình, chạy SELECT nếu được cấp. Giữ admin và quyền quản lý kết nối/role cho Huy. |
| Analyst kiểm thử | Tài khoản Superset riêng, Gamma và role cấp từng dataset đã duyệt. Gamma có thể có quyền tạo chart; nếu cần tài khoản chỉ xem, dùng role tùy chỉnh và kiểm tra quyền hiệu lực. | Mở dashboard đã publish và dùng native filter. Kiểm tra quyền với dataset được duyệt, dataset ngoài phạm vi, sửa dashboard và SQL Lab. Phân quyền Django và Superset kiểm tra riêng. |

## 3. Truy cập riêng sau khi Huy duyệt

Môi trường 4.1.2 hiện chỉ dùng cục bộ. Trước khi mở cho nhiều người dùng từ xa, chốt bản vá với Hiếu và chạy lại kiểm tra quyền. Apache đã công bố các bản sửa sau 4.1.2 liên quan đến phân quyền và xử lý nội dung. [Danh mục bản vá của Apache Superset](https://superset.apache.org/admin-docs/security/cves/)

1. Huy và Trang [cài Tailscale trên Windows](https://tailscale.com/docs/install/windows) từ bộ cài chính thức, đăng nhập bằng tài khoản riêng. Huy [mời Trang vào tailnet](https://tailscale.com/docs/features/sharing/how-to/invite-any-user) qua lời mời một lần, dùng vai trò thành viên.
2. Dùng [Tailscale grants](https://tailscale.com/docs/features/access-control/grants) chỉ cho danh tính của Trang đến máy BI đích qua `tcp:443`. Rà cả grants và ACL có sẵn, vì quyền cộng dồn. Nếu có luật cho phép toàn tailnet đến máy đó, thu hẹp bằng thay đổi được duyệt hoặc dùng tailnet dành riêng. Giữ Superset lắng nghe loopback. PostgreSQL, Django nội bộ và n8n nằm ngoài phạm vi cấp quyền.
3. Sau khi kiểm tra cục bộ đạt và Huy duyệt HTTPS/MagicDNS, chạy `tailscale serve --https=443 http://127.0.0.1:8088` trong PowerShell Administrator. Bắt đầu bằng phiên foreground. Lấy URL `https://<máy>.<tailnet>.ts.net` do CLI trả về, đối chiếu `tailscale serve status`, không bật Funnel. Từ máy Trang xác nhận đăng nhập Superset, chuyển hướng HTTPS, CSRF và truy vấn dataset; từ một danh tính ngoài phạm vi xác nhận bị từ chối ở lớp mạng. Bản Compose hiện có `SESSION_COOKIE_SECURE=False` cho HTTP cục bộ; chốt cấu hình cookie Secure/nhận diện HTTPS phù hợp cho đích HTTPS trước khi bàn giao.
4. Chỉ cấu hình đích HTTPS của CafeFlow khi URL và quyền đã được kiểm chứng ở cả hai đầu. Nếu dừng chia sẻ, Ctrl+C khi chạy foreground hoặc dùng `tailscale serve --https=443 off` cho đúng cấu hình đã bật. [Lệnh Serve](https://tailscale.com/docs/reference/tailscale-cli/serve)

## 4. Phần việc của Trang

- **Thị trường:** tạo dataset từ reporting, đối chiếu giá và biến động ICO Robustas và tỷ giá USD/VND theo nguồn/loại. Với mỗi KPI lưu ngày, giá trị SQL/API và kết quả trên chart. Dùng ngày hiệu lực để lọc giá; kiểm tra thị trường, chuỗi, đơn vị và phạm vi ngày.
- **Chất lượng dữ liệu:** kiểm tra trạng thái lần thu gần nhất, lịch sử thu và độ mới. Thử bộ lọc nguồn và thời gian, kiểm tra dữ liệu rỗng của FX/tin và so sánh với CollectionRun. [Dataset, chart và bộ lọc](cau-hinh-superset-thi-truong-va-chat-luong.md)
- **Kế hoạch thu mua:** chốt view hoặc dataset đã lọc quyền với Hiếu/Huy trước khi dựng chart về snapshot, chi phí/ngân sách và trạng thái cảnh báo. Tám view hiện tại chưa cung cấp các dữ liệu nghiệp vụ đó. Giữ một phiên bản kịch bản đã chọn cho mỗi kế hoạch, tránh đếm lặp.
- Với cả ba dashboard, ghi môi trường và SHA, dataset, công thức, bộ lọc đã thử, vai trò đã đăng nhập và kết quả đối chiếu. Xuất dashboard từ Superset, soát cả tệp kết nối bên trong gói export trước khi chia sẻ, lưu ảnh không lộ credential. Mục tiêu đề cương là ba dashboard và tối thiểu mười biểu đồ/bảng. [Đặc tả dashboard](dac-ta-dashboard.md)

## 5. Minh chứng trước khi dựng môi trường

- Đã phục hồi Docker Engine 29.8.1 và kiểm tra cấu hình Compose. Cache chưa có tag 4.1.2 hoặc image CafeFlow Superset đã xác nhận. Hai container Superset cũ dùng tag khác; một container publish cổng trên mọi interface. Chưa khởi động các container này. Manifest linux/amd64 của 4.1.2 có 292,3 MiB layer nén trước khi tính khả năng dùng lại cache, giải nén và build driver.
- PostgreSQL cô lập đã kiểm tra bằng `SET LOCAL ROLE` trong transaction chỉ đọc. Tám số dòng theo thứ tự tập tin đối chiếu là **105, 0, 1, 1, 3, 0, 0, 2**. ICO khớp 145,35 ngày 30/11 và 144,61 ngày 27/11, tăng 0,74 US cents/lb (+0,5117%). Role không có SELECT/UPDATE trên bảng giá gốc, SELECT trên bảng tài khoản hoặc UPDATE trên view đã kiểm tra. Role vẫn có TEMP trên DB kiểm thử. Chưa kiểm tra login qua datasource Superset. [Minh chứng collector và BI trước đó](kiem-chung-tich-hop-collector-bi.md)
## 6. Kiểm chứng Superset cục bộ ngày 13/12/2026

- Tại nền `9c8281b`, đã build đúng Superset 4.1.2, dùng PostgreSQL và metadata riêng trong Compose. `GET /health` và `GET /login/` trả 200. Superset chỉ publish `http://127.0.0.1:8088/`. PostgreSQL chỉ có cổng nội bộ của dự án.
- Collector gọi PDF ICO tháng 11 và nạp **105 quan sát từ 21 ngày** vào DB cô lập. Datasource kết nối bằng role BI và truy vấn đủ tám view. Số dòng theo thứ tự tập tin đối chiếu là **105, 0, 1, 1, 3, 0, 0, 1**. KPI Robustas là **145,35** so với **144,61**, tăng **0,74 US cents/lb (+0,5117%)**. Hai view tin và view tỷ giá trả rỗng theo phạm vi dữ liệu nạp.
- Tài khoản riêng của Trang dùng role Builder giới hạn vào kết nối BI. Có quyền tạo dataset, chart và dashboard; không giữ quyền Admin, quản trị kết nối hoặc SQL Lab. Analyst có quyền đọc dashboard và tám dataset, không có quyền tạo/sửa các đối tượng này hay dùng SQL Lab. Đã đăng nhập cả hai tài khoản qua giao diện HTTP có session và CSRF; mỗi tài khoản truy vấn tám dataset qua API Chart Data và đối chiếu KPI. Role PostgreSQL không có TEMP, quyền ghi view/bảng giá, quyền đọc bảng giá gốc hay quyền kết nối DB metadata. Chưa có dashboard được publish để kiểm chứng bộ lọc và hiển thị trực quan với Analyst.
- Trang có thể bắt đầu từ **Datasets → Explore** trên một dataset `reporting`, rồi lưu chart và tạo dashboard theo đặc tả. Phần kế hoạch thu mua tiếp tục chờ dataset nghiệp vụ được duyệt. Quy trình từ xa vẫn chờ duyệt bản vá, HTTPS/session và kiểm tra quyền truy cập từ máy Trang.
