# Cấu Hình Đăng Nhập Google và Facebook

Ứng dụng không chứa OAuth credential mặc định. Khi thiếu credential hoặc ID frontend không khớp ID backend, trang đăng nhập sẽ tắt nút OAuth và vẫn cho đăng nhập bằng email/mật khẩu. Endpoint `GET /api/v1/auth/providers` cho frontend biết cấu hình backend đã sẵn sàng chưa.

## Biến môi trường

| Biến | Frontend | Backend | Yêu cầu |
|---|---:|---:|---|
| `GOOGLE_CLIENT_ID` | Được Compose chuyển tự động | Có | Cùng một Web Client ID ở cả hai phía |
| `FACEBOOK_APP_ID` | Được Compose chuyển tự động | Có | Cùng một App ID ở cả hai phía |
| `FACEBOOK_APP_SECRET` | Không | Có | Secret của Meta App; không đưa vào `NEXT_PUBLIC_*` |
| `FACEBOOK_GRAPH_API_VERSION` | Được Compose chuyển tự động | Có | Mặc định `v27.0` |

Với frontend và API deploy riêng, cấu hình:

- API: `GOOGLE_CLIENT_ID`, `FACEBOOK_APP_ID`, `FACEBOOK_APP_SECRET`, `FACEBOOK_GRAPH_API_VERSION`.
- Frontend build: `NEXT_PUBLIC_GOOGLE_CLIENT_ID` bằng chính xác `GOOGLE_CLIENT_ID`; `NEXT_PUBLIC_FACEBOOK_APP_ID` bằng chính xác `FACEBOOK_APP_ID`; `NEXT_PUBLIC_FACEBOOK_GRAPH_API_VERSION` bằng `FACEBOOK_GRAPH_API_VERSION`.
- Frontend cũng cần `NEXT_PUBLIC_API_URL` trỏ tới API; thêm frontend origin vào `CORS_ORIGINS` của backend nếu API nhận request trực tiếp từ trình duyệt.

Khi chạy local trực tiếp, API đọc `src/.env` và Next.js tải cùng tệp này khi chạy từ `src/frontend`; Next.js tự lấy ID từ `GOOGLE_CLIENT_ID`/`FACEBOOK_APP_ID`, nên chỉ cần điền mỗi ID một lần. Nếu chạy Compose, Compose chuyển ID sang build frontend và giữ Facebook App Secret ở API. Khi dùng cổng hoặc hostname local khác, hãy đăng ký đúng origin/callback đang mở trong trình duyệt.

`GOOGLE_CLIENT_SECRET` không được dùng trong luồng đăng nhập hiện tại. Google Client ID và Facebook App ID là public identifiers; Facebook App Secret chỉ thuộc backend. Không commit credential thật vào Git.

## Google Cloud Console

Tạo hoặc chọn một OAuth Client có loại **Web application**. Thêm các JavaScript origins mà ứng dụng thật sự dùng:

```text
http://localhost
http://localhost:3000
https://learninghubs.tech
https://www.learninghubs.tech
```

Google yêu cầu origin khớp scheme, hostname và port; local development được phép dùng `http://localhost`. Luồng hiện tại nhận phản hồi qua JavaScript callback nên không cần thêm Authorized redirect URI riêng. Điền app name, support email, homepage và privacy policy trên màn hình consent; với chế độ kiểm thử, thêm email người thử nghiệm vào Test users. [Hướng dẫn Google Identity Services](https://developers.google.com/identity/gsi/web/guides/get-google-api-clientid)

Sao chép Web Client ID vào `GOOGLE_CLIENT_ID` trong `src/.env`. Với Docker Compose, frontend tự nhận cùng ID lúc build. Khi frontend/API deploy tách biệt, đặt thêm `NEXT_PUBLIC_GOOGLE_CLIENT_ID` bằng chính xác giá trị đó ở môi trường build của frontend.

## Meta for Developers

Đây là đăng nhập tài khoản Facebook cá nhân. Tạo/cấu hình Meta App với use case **Authenticate and request data from users with Facebook Login**. Không chọn **Facebook Login for Business**: luồng đó dành cho kết nối tài sản doanh nghiệp và không thay thế đăng nhập người dùng thông thường. Meta mô tả Facebook Login thông thường là luồng để tạo tài khoản và đăng nhập vào ứng dụng. [Facebook Login Overview](https://developers.facebook.com/docs/facebook-login/overview/)

Trong use case, thêm quyền `email` nếu muốn nhận email Facebook thật. Frontend hiện chỉ yêu cầu `public_profile`, nên backend vẫn có thể tạo tài khoản theo Facebook ID nếu người dùng không chia sẻ email. `email` là quyền chuẩn của Facebook Login; nếu thêm lại scope này trong code thì phải bật quyền `email` trong use case trước. [Danh sách quyền Facebook Login](https://developers.facebook.com/docs/facebook-login/permissions/)

Cấu hình website:

- App Domains: `localhost`, `learninghubs.tech`.
- Bật Client OAuth Login, Web OAuth Login và Login with the JavaScript SDK.
- Allowed Domains for the JavaScript SDK: `localhost`, `learninghubs.tech`.
- Valid OAuth Redirect URIs:

```text
http://localhost:3000/login
https://learninghubs.tech/login
https://www.learninghubs.tech/login
```

Trong **Development mode**, chỉ người được gán vai trò trên app mới đăng nhập được. Muốn tài khoản Facebook bất kỳ đăng nhập, hoàn thiện yêu cầu xuất bản của Meta rồi chuyển app sang **Live**; quyền và tính năng chưa được duyệt có thể vẫn bị giới hạn với người dùng công khai. [Quản lý chế độ phát triển ứng dụng](https://developers.facebook.com/docs/apps/managing-development-cycle/)

Lưu App ID vào `FACEBOOK_APP_ID` và App Secret vào `FACEBOOK_APP_SECRET` trong `.env`. Compose chuyển App ID sang frontend và giữ secret ở API. Với frontend/API deploy riêng, đặt `NEXT_PUBLIC_FACEBOOK_APP_ID` ở frontend build; chỉ lưu `FACEBOOK_APP_SECRET` ở backend secret settings.

## Chạy local và deploy

Chỉnh các giá trị OAuth trong `src/.env`, sau đó chạy từ thư mục `nhom07-65httt/src`:

```powershell
docker compose up -d --build api web
```

Frontend dùng `NEXT_PUBLIC_*` tại thời điểm build. Sau khi đổi biến môi trường trên Vercel hoặc nền tảng deploy khác, build/deploy lại frontend và cập nhật các biến server ở API. Kiểm tra `GET https://<api-host>/api/v1/auth/providers`: `google_client_id` và `facebook_app_id` phải phản ánh các ID đã bật ở frontend.

Google yêu cầu khai báo JavaScript origin, còn Facebook cần App Domains và callback URI cho từng hostname. Không có một client ID chung nào tự động được phép trên mọi domain; thêm đúng localhost và domain deploy vào từng Console là bắt buộc. [Google origins và localhost](https://developers.google.com/identity/gsi/web/guides/get-google-api-clientid), [Meta Graph API version lifecycle](https://developers.facebook.com/docs/graph-api/changelog/versions).
