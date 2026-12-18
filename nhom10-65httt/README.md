# NHÓM 10 - LỚP 65HTTT

## 1. Tên đề tài

Hệ thống kinh doanh thông minh phân tích giá phòng và hiệu quả kinh doanh khách sạn.

## 2. Thông tin nhóm

- Nhóm: 10
- Lớp: 65HTTT
- Nhóm trưởng: Phan Văn Tâm
- Số lượng thành viên: 5

## 3. Mục tiêu dự án

Xây dựng hệ thống kinh doanh thông minh phục vụ phân tích giá phòng và hiệu quả kinh doanh khách sạn.

## 4. Cấu trúc dự án

- docs/: Tài liệu và báo cáo đồ án.
- src/: Mã nguồn hệ thống.
- danhsachnhom.md: Thông tin thành viên và phân công.

## 5. Công nghệ sử dụng

- React 18, JavaScript và Vite.
- Recharts cho biểu đồ tương tác; Lucide React cho biểu tượng.
- React Router cho điều hướng.
- CSS responsive; dữ liệu khách sạn và snapshot giá được đọc từ Supabase.

## 6. Hướng dẫn cài đặt và chạy

Yêu cầu Node.js 18 trở lên và npm. Mở Terminal tại thư mục `src/frontend`, sau đó chạy:

```bash
npm install
npm run dev
```

Truy cập URL Vite hiển thị trong Terminal (thông thường là `http://localhost:5173`). Tạo bản build triển khai bằng `npm run build`; xem thử bản build với `npm run preview`.

## 7. Chức năng hiện có

- Dashboard KPI và biểu đồ giá phòng, doanh thu, phân khúc và công suất.
- Dashboard có ma trận công suất–RevPAR theo trung vị danh mục và biểu đồ radar chuẩn hóa để so sánh khách sạn dẫn đầu.
- Phân tích giá phòng với bộ lọc thành phố, hạng sao, loại phòng, tìm kiếm và phân trang.
- Phân tích doanh thu, ADR, Occupancy Rate, RevPAR và xếp hạng khách sạn.
- Danh mục/chi tiết khách sạn và so sánh tối đa 5 khách sạn.
- Tạo báo cáo, tải CSV tương thích Excel và in/lưu báo cáo thành PDF từ trình duyệt.
- Đăng ký/đăng nhập email-mật khẩu qua Supabase Auth; dashboard và danh mục vẫn cho phép khách chưa đăng nhập xem dữ liệu.
- Phân quyền `user` (chỉ xem) và `admin` (CRUD khách sạn, snapshot giá và quản lý role).
- Quản lý dữ liệu giá phòng: tìm kiếm, phân trang, thống kê bản ghi thiếu/trùng lặp và export CSV.
- Phát hiện giá snapshot bất thường bằng cách đối chiếu với trung vị của tối thiểu 3 khách sạn cùng khu vực, hạng sao, loại phòng và ngày lưu trú; kết quả có thể lọc và xuất CSV để kiểm tra.
- Bản đồ vị thế giá–công suất dạng bubble chart giúp nhận diện nhanh nhóm giá cao/thấp, công suất tốt và quy mô doanh thu tương đối.
- AI phân tích dữ liệu theo role qua backend proxy; Gemini key không được đưa vào mã nguồn frontend và chỉ người dùng đã đăng nhập mới gọi được.

## 8. Lưu ý về dữ liệu

Ứng dụng không tạo dữ liệu khách sạn, giá phòng hay KPI giả. Khi chưa cấu hình Supabase, các danh sách và biểu đồ giá hiển thị trạng thái trống. Doanh thu, ADR, công suất phòng và RevPAR cũng để trống cho đến khi có dữ liệu vận hành tương ứng; không suy ra các chỉ số này từ giá snapshot.

## 9. Kết nối Supabase

1. Tạo project PostgreSQL trên Supabase.
2. Mở SQL Editor và chạy `src/database/supabase/schema.sql`.
3. Thêm các khách sạn được phép phân tích vào bảng `hotels`. Tên khách sạn trong dữ liệu nhập cần khớp với tên trong bảng.
4. Sao chép `src/frontend/.env.example` thành `src/frontend/.env.local`, rồi điền Project URL và publishable/anon key từ Supabase.
5. Chạy `src/database/supabase/schema.sql` trong SQL Editor sau khi cập nhật ứng dụng. Script tạo role mặc định `user`, trigger đăng ký, RPC quản lý role và RLS: khách/`user` chỉ đọc; admin được CRUD.
6. Đăng ký tài khoản đầu tiên trong web và xác nhận email nếu Supabase Auth yêu cầu. Sau đó, trong SQL Editor, thay email mẫu dưới đây bằng email đã đăng ký để cấp quyền admin ban đầu:

   ```sql
   update public.profiles
   set role = 'admin'
   where user_id = (
     select id
     from auth.users
     where lower(email) = lower('admin@example.com')
   );
   ```

   Đăng xuất rồi đăng nhập lại để tải role mới. Admin có thể cấp/hạ role tài khoản khác tại mục **Quản lý người dùng**; hệ thống không cho phép tự đăng ký thành admin hoặc hạ quyền admin cuối cùng.
7. Khởi động lại Vite sau khi cấu hình biến môi trường:

   ```powershell
   cd .\nhom10-65httt\src\frontend
   npm install
   npm run dev
   ```

### Dữ liệu ước tính

`src/database/supabase/estimated_hotel_data.sql` bổ sung khu vực, hạng sao, loại phòng và các đánh giá còn thiếu dưới dạng ước tính; các trường được ghi trong `estimated_fields`. Script cũng thêm giá tham khảo cho khách sạn chưa có snapshot, gắn nhãn trong `source_name` và đặt ngày lưu trú 30 ngày sau ngày chạy. `src/database/supabase/estimated_price_history.sql` thêm 11 snapshot ước tính mỗi khách sạn cho các tháng trước tháng hiện tại, giúp biểu đồ có chuỗi 12 tháng. `src/database/supabase/estimated_performance_data.sql` tạo 12 tháng dữ liệu vận hành ước tính cho biểu đồ doanh thu, ADR, công suất và RevPAR; đây không phải dữ liệu đặt phòng hay doanh thu thực. Trong chế độ phát triển cục bộ, nhãn ước tính được ẩn khỏi giao diện xem; bản production tiếp tục hiển thị nhãn, còn dữ liệu nguồn và CSV vẫn giữ thông tin ước tính.

Khi có các biến môi trường hợp lệ, trang đọc dữ liệu khách sạn và snapshot giá từ Supabase; nếu chưa cấu hình, ứng dụng hiển thị trạng thái chưa có nguồn dữ liệu. Nếu truy vấn lỗi, ứng dụng hiển thị lỗi thay vì chuyển sang dữ liệu mẫu. Frontend chỉ dùng publishable/anon key; RLS kiểm tra role trong database trước mọi thao tác ghi. Không đặt `service_role` trong frontend.

### Danh mục cơ sở lưu trú mở tại TP. Hồ Chí Minh

Đã bổ sung snapshot `src/backend/data/hcmc-lodging-register.json` từ danh mục cơ sở lưu trú của Sở Du lịch TP. Hồ Chí Minh. Nguồn gốc: [Cổng dữ liệu mở TP.HCM](https://opendata.hochiminhcity.gov.vn/dataset/d%E1%BB%AF-li%E1%BB%87u-c%C3%A1c-c%C6%A1-s%E1%BB%9F-l%C6%B0u-tr%C3%BA-du-l%E1%BB%8Bch/resource/af3bd2c3-819f-49f5-8f79-3e62a2a9ae13), file cập nhật ngày 22/04/2025. Mục dữ liệu được OpenScience.vn ghi nhận theo giấy phép CC0.

Snapshot có 308 dòng, 293 tên cơ sở duy nhất. Nó chỉ có tên cơ sở, đơn vị quản lý, mô tả và thông tin cung cấp dữ liệu; không có địa chỉ, hạng sao, loại phòng, giá phòng hay số liệu vận hành. Không dùng snapshot này để suy ra giá, doanh thu, ADR, công suất hoặc RevPAR.

Để nạp tên cơ sở vào Supabase, trước tiên cấu hình `src/backend/.env` như phần bảo mật bên dưới, rồi chạy dry-run và lệnh import:

```powershell
cd .\nhom10-65httt\src\backend
npm run import:hcmc-hotels
npm run import:hcmc-hotels:apply
```

Lệnh import chỉ thêm tên cơ sở thuộc TP. Hồ Chí Minh và bỏ qua tên trùng đã có trong database; không nhập giá hoặc xếp hạng.

### Nạp snapshot giá từ backend

`src/backend/ingest-prices.js` là công cụ nhập JSON phía server. Trước tiên, thêm khách sạn vào bảng `hotels`. Sau đó tạo `src/backend/.env` từ `.env.example` và đặt `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`. Chạy script từ thư mục backend:

```powershell
cd .\nhom10-65httt\src\backend
npm install
npm run ingest -- .\prices.json
```

Tệp JSON cần là mảng object với `hotel_name`, `room_type`, `price`, `source_name`; có thể thêm `currency`, `stay_date`, `captured_at`, `source_url`. Tên khách sạn phải khớp chính xác với bảng `hotels`. Dùng công cụ này để nạp đầu ra từ nguồn/API mà nhóm được phép sử dụng; website nguồn và bộ thu thập tự động cần được xác định riêng.

**Bảo mật:** `service_role` chỉ được dùng phía server và không được đặt trong `src/frontend`, commit hoặc chia sẻ. Frontend chỉ dùng publishable/anon key; bảng `hotels` và `room_price_snapshots` bật RLS để công khai đọc và chỉ admin mới ghi. Bảng `profiles` không cho client tự sửa role; việc đổi role qua RPC chỉ dành cho admin.

### Cấu hình AI Gemini an toàn

AI proxy dùng phiên Supabase để xác thực người gọi và đọc role từ `profiles`; mỗi tài khoản được giới hạn 10 yêu cầu trong 5 phút. Không đặt Gemini key trong biến `VITE_*`, frontend hoặc chat.

1. Tạo `src/backend/.env` từ `src/backend/.env.example`. Điền `GEMINI_API_KEY` bằng key Gemini của bạn, `SUPABASE_URL` bằng Project URL, và `SUPABASE_ANON_KEY` bằng publishable/anon key đang dùng ở frontend. Không dùng `service_role` cho proxy AI.
2. Mở Terminal thứ nhất tại `src/backend`, cài dependencies nếu chưa có và chạy proxy:

   ```powershell
   cd .\nhom10-65httt\src\backend
   npm install
   npm run ai:server
   ```

3. Mở Terminal thứ hai tại `src/frontend` và chạy Vite:

   ```powershell
   cd .\nhom10-65httt\src\frontend
   npm run dev
   ```

Vite chuyển tiếp `/api` đến proxy cục bộ cổng 3001. Đăng nhập vào web để sử dụng AI. Khi triển khai production, cấu hình reverse proxy cùng origin chuyển tiếp `/api` tới backend; không mở endpoint AI công khai nếu chưa đặt sau cơ chế xác thực và giới hạn truy cập phù hợp.
