# Tích hợp và dựng máy chủ CiviCRM

## 1. Trạng thái và mục tiêu

Giai đoạn 1 đã có mã trong repository: tra cứu tổ chức qua APIv4, gắn/bỏ liên kết nhà cung cấp trên kế hoạch và hiển thị liên kết trong giao diện. Docker Compose hiện khai báo máy chủ CiviCRM Standalone, MariaDB riêng và volume dữ liệu riêng. Đây là môi trường cục bộ để học/thử nghiệm; CiviCRM vẫn cần cài lần đầu và chưa được xác nhận kết nối end-to-end với CafeFlow. Ghi hoạt động vào CiviCRM (giai đoạn 2) chưa được triển khai.

CafeFlow giữ dữ liệu thị trường, kế hoạch và snapshot chi phí. CiviCRM là nguồn chuẩn cho hồ sơ tổ chức/nhà cung cấp, người liên hệ, quan hệ giữa các tổ chức và lịch sử tương tác. Giai đoạn đầu chỉ liên kết nhà cung cấp dạng `Organization` với kế hoạch thu mua; chưa đồng bộ cá nhân, email, điện thoại, địa chỉ, khoản đóng góp hoặc giao dịch mua hàng.

## 2. Phạm vi đề xuất

### Giai đoạn 1 — Tra cứu CiviCRM và liên kết CafeFlow

- Người có quyền tạo/sửa kế hoạch tìm một tổ chức chưa bị xóa trong CiviCRM và gắn tổ chức đó vào kế hoạch.
- CafeFlow lưu ID liên hệ CiviCRM cùng tên hiển thị cần cho trang kế hoạch và thời điểm làm mới. ID là khóa liên kết; CiviCRM giữ quyền sửa hồ sơ.
- Một bản ghi liên kết tổ chức được dùng lại ở nhiều kế hoạch. ID CiviCRM duy nhất trong bảng liên kết để tránh tạo hai bản sao cùng đối tác.
- Trang kế hoạch mở hồ sơ tổ chức trong CiviCRM bằng URL cơ sở do quản trị viên cấu hình; không tự tạo URL từ dữ liệu không tin cậy.
- Nếu CiviCRM tạm thời không truy cập được, trang vẫn đọc được kế hoạch và snapshot đã lưu. Người dùng cần kết nối lại để tìm hoặc xác minh một tổ chức mới.

### Giai đoạn 2 — Ghi hoạt động có chủ đích

Sau khi giai đoạn 1 được xác nhận, có thể cho phép người dùng ghi một hoạt động như cuộc gọi hoặc cuộc họp vào timeline của tổ chức trong CiviCRM. Người dùng xem nội dung và xác nhận trước khi gửi. Mỗi thao tác ghi cần mã idempotency/định danh nguồn để không tạo hoạt động lặp khi mạng trả lỗi sau khi CiviCRM đã nhận request.

Không tự tạo hoặc gửi email, không tự đồng bộ toàn bộ danh bạ và không tự chuyển kế hoạch thành đơn mua hàng.

## 3. Luồng và trách nhiệm dữ liệu

1. Người dùng tìm tổ chức từ biểu mẫu kế hoạch trong CafeFlow.
2. Backend CafeFlow gọi API CiviCRM qua HTTPS bằng tài khoản dịch vụ giới hạn quyền. Với dịch vụ local trong cùng mạng Compose, backend dùng `http://civicrm` trên mạng nội bộ Docker; cổng máy chủ CiviCRM trên máy host chỉ bind vào loopback. Trình duyệt không nhận API key.
3. Backend kiểm tra `contact_type=Organization`, trạng thái chưa xóa và các trường được phép hiển thị. API Explorer của chính môi trường CiviCRM là nguồn xác nhận trường và quyền thực tế.
4. Khi người dùng chọn tổ chức, CafeFlow lưu ID ngoài và metadata hiển thị tối thiểu. Các thay đổi sau này của hồ sơ được làm mới từ CiviCRM; không sửa ngược từ CafeFlow.
5. Nếu sau này bật giai đoạn 2, backend tạo Activity sau thao tác xác nhận và ghi audit gồm người thao tác, tổ chức, loại hoạt động, thời điểm, request ID và kết quả. Không ghi token hoặc payload nhạy cảm vào log.

| Dữ liệu | Hệ thống chuẩn | Dữ liệu CafeFlow được phép giữ |
| --- | --- | --- |
| Tên và trạng thái tổ chức | CiviCRM | ID, tên hiển thị tối thiểu, trạng thái liên kết, mốc đồng bộ |
| Người liên hệ và thông tin riêng | CiviCRM | Không sao chép trong giai đoạn 1 |
| Giá thị trường và tỷ giá | CafeFlow | Dữ liệu hiện có |
| Kế hoạch và snapshot chi phí | CafeFlow | Dữ liệu hiện có; thêm tham chiếu ID tổ chức nếu được duyệt |
| Lịch sử tương tác | CiviCRM | Chỉ lưu mã kết quả/ID hoạt động khi giai đoạn 2 được bật |

## 4. Kiến trúc kỹ thuật dự kiến

- App Django `crm_integration` cô lập client HTTP, cấu hình, quyền và tham chiếu tổ chức khỏi app `procurement`.
- Backend gọi CiviCRM APIv4 REST. APIv4 là phiên bản được tài liệu CiviCRM khuyến nghị cho tích hợp mới; dùng API Explorer trên đúng bản cài đặt để xác nhận entity, trường và quyền trước khi bật kết nối. Xem [CiviCRM API](https://docs.civicrm.org/dev/en/latest/api/) và [APIv4 REST](https://docs.civicrm.org/dev/en/latest/api/v4/rest/).
- Dùng AuthX với credential của tài khoản dịch vụ riêng, quyền tối thiểu chỉ đọc Contact trong giai đoạn 1. Chỉ cấp quyền ghi Activity khi triển khai giai đoạn 2. Gửi credential qua header; không đặt token trong URL, source control, frontend hoặc workflow đã export. Xem [CiviCRM AuthX](https://docs.civicrm.org/dev/en/latest/framework/authx/) và [hướng dẫn API keys](https://docs.civicrm.org/sysadmin/en/latest/setup/api-keys/).
- Cấu hình server gồm `CIVICRM_API_BASE_URL`, `CIVICRM_PUBLIC_BASE_URL`, `CIVICRM_API_TOKEN`, `CIVICRM_TIMEOUT_SECONDS` và `CAFEFLOW_CIVICRM_ENABLED`. Giá trị bí mật chỉ đặt trong `.env` cục bộ, không đặt trong tệp mẫu hoặc Git.
- Backend giới hạn thời gian chờ, phân trang, số lần thử lại cho request đọc. Request ghi không tự gửi lại nếu kết quả chưa rõ; trước khi thử lại phải đối soát bằng ID/idempotency key.
- Không kết nối thẳng vào database của CiviCRM, không đưa dữ liệu liên hệ vào Superset và không dùng n8n làm nơi lưu token/payload. Nếu cần làm mới danh sách theo lịch, n8n chỉ gọi endpoint nội bộ đã xác thực của CafeFlow.

## 5. Mô hình và giao diện CafeFlow cần bổ sung

Model `CivicrmOrganization` hiện lưu các trường tối thiểu:

- `civicrm_contact_id`: số nguyên dương, duy nhất, lấy từ CiviCRM.
- `display_name`: tên tổ chức tối thiểu để trang kế hoạch vẫn đọc được khi CiviCRM tạm gián đoạn.
- `is_active`: trạng thái liên kết ở CafeFlow; không xóa hồ sơ khỏi CiviCRM.
- `last_synced_at` và `updated_at`: thời điểm CafeFlow xác minh/lưu metadata tổ chức.
- Tham chiếu tùy chọn từ kế hoạch thu mua tới bản ghi liên kết; lịch sử snapshot cũ không bị sửa khi tên/liên kết thay đổi.

API CafeFlow hiện có:

- `GET /api/v1/crm/organizations/?q=...`: tìm tổ chức qua backend, trả danh sách rút gọn có phân trang.
- `POST /api/v1/plans/{id}/organization/`: gắn hoặc bỏ liên kết theo quyền sở hữu kế hoạch và phiên bản hiện tại.
- `GET /api/v1/plans/{id}/organization/`: đọc ID, tên hiển thị và trạng thái đồng bộ.

API tìm kiếm và đọc liên kết có sẵn. POST nhận `expected_plan_version` và `civicrm_contact_id` (dùng `null` để bỏ liên kết). Không trả credential, trường cá nhân không cần thiết hay raw response của CiviCRM.

## 6. Quyền, lỗi và xử lý dữ liệu

- Chỉ Admin/Analyst có quyền sửa kế hoạch mới được tìm và gắn tổ chức; API vẫn kiểm tra quyền ở backend.
- Cấm dùng tìm kiếm để liệt kê toàn bộ danh bạ. Yêu cầu tối thiểu độ dài truy vấn, phân trang và giới hạn số kết quả.
- Mặc định chỉ trả `contact_id`, `display_name`, `contact_type`, trạng thái cần thiết; không lấy email, số điện thoại, địa chỉ, ngày sinh hoặc ghi chú.
- Dữ liệu CiviCRM không được đưa vào prompt AI, log chung hoặc view BI.
- Lỗi xác thực/quyền trả trạng thái tích hợp riêng và không làm lộ chi tiết nội bộ. Lỗi mạng/5xx không xóa liên kết đã lưu. Đối tác bị xóa trong CiviCRM vẫn giữ tham chiếu lịch sử nhưng không thể chọn lại.
- Xác định thời hạn lưu và quy trình xóa/ẩn dữ liệu cache trước khi chạy với dữ liệu thật. Chỉ lưu trường đã được chủ sở hữu dữ liệu cho phép.

## 7. Dựng và cấu hình máy chủ cục bộ

### Chạy Django/PostgreSQL khi CiviCRM tắt hoặc chưa cài

Đặt `CAFEFLOW_CIVICRM_ENABLED=0` trong `.env`, rồi chạy từ `nhom08-65httt/src`:

```powershell
docker compose -p cafeflow-demo up -d db web
```

`web` chỉ phụ thuộc PostgreSQL (`db`); nó không cần CiviCRM, MariaDB của CiviCRM, hoặc mật khẩu Superset. Migration liên kết CiviCRM chỉ tạo bảng/tham chiếu nullable trong PostgreSQL của CafeFlow, không kết nối tới CiviCRM. Khi CRM tắt, ô tìm nhà cung cấp ẩn đi; dữ liệu liên kết đã lưu ở CafeFlow vẫn đọc được.

### 7.1. Chuẩn bị biến môi trường

Mở PowerShell tại `nhom08-65httt/src`. Giữ nguyên `.env` hiện có; không thay file bằng `.env.example` nếu bạn đang dùng các volume cũ. Thêm hoặc kiểm tra các biến sau:

```dotenv
CIVICRM_PORT=8760
CIVICRM_DB_NAME=civicrm
CIVICRM_DB_USER=civicrm
CIVICRM_DB_ROOT_PASSWORD=<mat-khau-root-mariadb-rieng>
CIVICRM_DB_PASSWORD=<mat-khau-user-civicrm-rieng>
CAFEFLOW_CIVICRM_ENABLED=0
CIVICRM_API_BASE_URL=http://civicrm
CIVICRM_PUBLIC_BASE_URL=http://localhost:8760
CIVICRM_API_TOKEN=
```

Thay hai giá trị mật khẩu bằng chuỗi riêng, không dùng chung với PostgreSQL/Superset. Chúng chỉ cần thiết khi bật profile `civicrm`; để trống hoặc chưa khai báo không cản trở Django/PostgreSQL khởi động. `SUPERSET_META_PASSWORD` và `SUPERSET_SECRET_KEY` cũng được kiểm tra khi khởi động dịch vụ Superset, không còn chặn lệnh chạy riêng `db web`. Nếu đổi `CIVICRM_PORT`, cập nhật cùng cổng trong `CIVICRM_PUBLIC_BASE_URL`.

Nếu cần tạo mật khẩu mới trong PowerShell, chạy `[Guid]::NewGuid().ToString('N')` hai lần và chép mỗi kết quả vào một dòng mật khẩu tương ứng trong `.env`. Không đăng giá trị đó lên Git hoặc gửi qua chat.

### 7.2. Khởi động và cài CiviCRM lần đầu

Các lệnh dùng project `cafeflow-demo`, đúng với ví dụ chạy trong README. Nếu database/volume cũ đã thuộc project khác, dùng đúng tên project đó cho cả lệnh CiviCRM lẫn CafeFlow để hai dịch vụ ở cùng mạng Docker.

```powershell
docker compose -p cafeflow-demo --profile civicrm up -d civicrm-db civicrm
docker compose -p cafeflow-demo ps civicrm-db civicrm
```

Đợi `civicrm-db` báo `healthy`. Chạy lệnh cài đặt một lần; thay placeholder bằng mật khẩu quản trị local mà bạn tự chọn. Không dùng lại mật khẩu database:

```powershell
docker compose -p cafeflow-demo exec -u www-data `
  -e CIVICRM_ADMIN_USER=admin `
  -e CIVICRM_ADMIN_PASS=THAY_BANG_MAT_KHAU_RIENG `
  civicrm civicrm-docker-install
```

Sau khi cài lần đầu, bật hệ thống đăng nhập của CiviCRM Standalone bằng các lệnh sau:

```powershell
docker compose -p cafeflow-demo --profile civicrm exec -u www-data civicrm cv en authx standaloneusers
docker compose -p cafeflow-demo --profile civicrm exec -u www-data civicrm cv vset +l authx_login_cred+=pass
```

Mở [http://localhost:8760/civicrm/login](http://localhost:8760/civicrm/login) và đăng nhập bằng username/password đã tạo ở bước cài đặt. CiviCRM Standalone không cần cài WordPress/Drupal riêng. Dịch vụ chỉ được mở trên máy local. Tệp chính thức của CiviCRM mô tả Compose quick start là môi trường thử nghiệm tối thiểu; không dùng cấu hình này làm máy chủ production nếu chưa bổ sung HTTPS, sao lưu, cập nhật và vận hành phù hợp.

Để dừng tạm mà giữ dữ liệu, dùng `docker compose -p cafeflow-demo --profile civicrm stop civicrm civicrm-db`. Dữ liệu CiviCRM ở các volume `civicrm-db-data`, `civicrm-private`, `civicrm-public`, `civicrm-ext`; không xóa volume nếu muốn giữ dữ liệu.

### 7.3. Bật API để CafeFlow đọc tổ chức

Trong giao diện CiviCRM:

1. AuthX đã được bật ở bước chuẩn bị đăng nhập phía trên.
2. Tạo user/contact dịch vụ riêng cho CafeFlow, bật quyền đọc Contact và quyền **authenticate with api key**. Không dùng tài khoản quản trị chính để tích hợp.
3. Trong cấu hình AuthX, cho phép API key qua header `Authorization` và dùng permission guard để không cần gửi site key. Có thể đặt qua CLI trong container:

   ```powershell
   docker compose -p cafeflow-demo --profile civicrm exec -u www-data civicrm cv ev "Civi::settings()->set('authx_guards', ['perm']);"
   docker compose -p cafeflow-demo --profile civicrm exec -u www-data civicrm cv ev "Civi::settings()->set('authx_header_cred', ['api_key']);"
   ```

   Cấp quyền đọc Contact cho user dịch vụ, cài extension quản lý **API Key** nếu chưa có, rồi tạo key trên contact tương ứng. CiviCRM kiểm tra cả credential lẫn quyền APIv4.
4. Chép API key vào `CIVICRM_API_TOKEN` trong `.env`. Không đưa key vào mã nguồn, tài liệu, URL hay tin nhắn.

Sau đó trong `.env` đặt:

```dotenv
CAFEFLOW_CIVICRM_ENABLED=1
CIVICRM_API_BASE_URL=http://civicrm
CIVICRM_PUBLIC_BASE_URL=http://localhost:8760
CIVICRM_API_TOKEN=<api-key-cua-user-dich-vu>
CIVICRM_TIMEOUT_SECONDS=8
```

Khởi động lại web để nạp biến môi trường; nếu đang dùng project `cafeflow-demo`:

```powershell
docker compose -p cafeflow-demo --profile civicrm up -d --build web
```

Đăng nhập CafeFlow bằng Admin/Analyst rồi mở form kế hoạch thu mua để tìm tổ chức. `CIVICRM_API_BASE_URL` là hostname nội bộ Docker để backend gọi API; `CIVICRM_PUBLIC_BASE_URL` là địa chỉ trình duyệt dùng khi bấm mở hồ sơ. Nếu CiviCRM ở máy chủ khác, dùng URL HTTPS của máy đó cho cả hai giá trị. Trên Docker Desktop, nếu CafeFlow và CiviCRM chạy ở hai Compose project riêng nhưng CiviCRM publish tại cổng `8760`, có thể đặt `CIVICRM_API_BASE_URL=http://host.docker.internal:8760` và `CIVICRM_PUBLIC_BASE_URL=http://localhost:8760`. Không dùng `localhost:8760` làm API base bên trong container web vì `localhost` khi đó là chính container web.

## 8. Kế hoạch kiểm tra và tiêu chí chấp nhận

1. Dựng CiviCRM thử nghiệm riêng và xác nhận phiên bản, URL, AuthX, tài khoản dịch vụ, entity/field, quyền, dữ liệu mẫu và chính sách dữ liệu.
2. Điền cấu hình cục bộ, chạy migration và kiểm tra kết nối, quyền bị từ chối, timeout, phân trang, tổ chức ngừng hoạt động và phản hồi thiếu trường.
3. Kiểm tra phân quyền Admin/Analyst, kế hoạch thuộc người khác, liên kết trùng, CiviCRM gián đoạn và giữ nguyên snapshot lịch sử.
4. Chỉ sau khi có duyệt nghiệp vụ mới triển khai Activity ghi từ CafeFlow, với xác nhận người dùng, chống trùng, audit và đối soát khi kết quả request không rõ.
5. Chạy thử trên dữ liệu giả lập; lưu minh chứng chạy và danh sách lỗi đã biết. Compose và tích hợp đã được cấu hình trong mã, nhưng server chưa được khởi tạo trong môi trường làm việc này.

## 9. Quyết định còn cần nhóm chốt

- CiviCRM sẽ quản lý nhà cung cấp, hợp tác xã hay cả người liên hệ cá nhân?
- Tên tổ chức có được phép cache ở CafeFlow không, và ai chịu trách nhiệm cập nhật/xóa liên kết?
- Giai đoạn đầu có cần ghi Activity hay chỉ tra cứu và gắn ID?
- Môi trường thử nghiệm, người quản trị CiviCRM, quyền API và thời hạn lưu dữ liệu là gì?

Trước khi dùng dữ liệu thật, nhóm cần chốt các câu hỏi trên và hoàn tất cấu hình bảo mật/vận hành cho máy chủ.
