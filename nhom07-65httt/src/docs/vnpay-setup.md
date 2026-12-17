# Cấu hình thanh toán VNPAY-QR

## Trạng thái hiện tại

Ứng dụng đã chuyển sang không dùng QR giả lập mặc định. Khi có thông tin merchant hợp lệ, hệ thống chuyển người mua tới cổng VNPAY với `vnp_BankCode=VNPAYQR`; QR được tạo bởi VNPAY cho đúng số tiền và đơn hàng. Chỉ callback có chữ ký hợp lệ mới xác nhận ghi danh.

Thanh toán tiền thật cần tài khoản merchant VNPAY production. Không dùng thông tin sandbox cho giao dịch thu tiền thật.

## Cấu hình local để thử trên sandbox

1. Đăng ký môi trường tích hợp tại [VNPAY Sandbox](https://sandbox.vnpayment.vn/devreg/) và nhận `TmnCode` cùng `Hash Secret` qua email.
2. Điền các biến sau vào `src/.env` (không commit hoặc gửi `VNPAY_HASH_SECRET`):

   ```dotenv
   ENABLE_MOCK_PAYMENT=false
   VNPAY_URL=https://sandbox.vnpayment.vn/paymentv2/vpcpay.html
   VNPAY_MERCHANT_ID=<TmnCode sandbox>
   VNPAY_HASH_SECRET=<Hash Secret sandbox>
   VNPAY_BANK_CODE=VNPAYQR
   VNPAY_RETURN_URL=http://localhost:3000/payment/return
   VNPAY_IPN_URL=https://<public-tunnel-host>/api/v1/webhooks/payment/vnpay/ipn
   ```

3. Nếu quét QR bằng điện thoại khi app chạy local, tạo tunnel HTTPS tới frontend và API (ví dụ Cloudflare Tunnel/ngrok). Dùng host công khai của tunnel cho cả `VNPAY_RETURN_URL=https://<public-tunnel-host>/payment/return` và `VNPAY_IPN_URL=https://<public-tunnel-host>/api/v1/webhooks/payment/vnpay/ipn`; trình duyệt trên điện thoại không truy cập được `localhost` của máy tính. VNPAY cũng không thể gọi vào `localhost` để gửi IPN.
4. Khai báo đúng IPN URL trong trang cấu hình merchant VNPAY. URL IPN của ứng dụng là `/api/v1/webhooks/payment/vnpay/ipn`.
5. Build/khởi động lại API sau khi sửa `.env`:

   ```powershell
   docker compose up -d --build api web
   ```

Sandbox không trừ tiền thật. Dùng thông tin thẻ thử nghiệm do tài liệu sandbox VNPAY cung cấp.

## Bật giao dịch production

1. Đăng ký merchant VNPAY, hoàn thành quy trình hợp đồng/tích hợp và nhận `TmnCode`, `Hash Secret`, cùng URL cổng production trực tiếp từ VNPAY.
2. Deploy app trên HTTPS với URL frontend và API công khai. Trên hạ tầng hiện tại, nếu API đi qua rewrite Next.js, IPN URL có thể dùng dạng `https://<domain>/api/v1/webhooks/payment/vnpay/ipn`.
3. Cấu hình `.env` production:

   ```dotenv
   DEBUG=false
   ENABLE_MOCK_PAYMENT=false
   VNPAY_URL=<URL production VNPAY cấp>
   VNPAY_MERCHANT_ID=<TmnCode production>
   VNPAY_HASH_SECRET=<Hash Secret production>
   VNPAY_BANK_CODE=VNPAYQR
   VNPAY_RETURN_URL=https://<domain>/payment/return
   VNPAY_IPN_URL=https://<domain>/api/v1/webhooks/payment/vnpay/ipn
   FRONTEND_URL=https://<domain>
   ```

4. Đăng ký `VNPAY_IPN_URL` với VNPAY và xác nhận họ đã bật giao dịch production cho đúng domain/merchant.
5. Restart/build API và web sau khi thay đổi biến môi trường. Thử một giao dịch giá trị nhỏ; kiểm tra trạng thái `completed` qua callback/IPN trước khi coi đơn hàng là đã thanh toán.

Không đưa `VNPAY_HASH_SECRET` vào biến `NEXT_PUBLIC_*`, mã nguồn frontend, ảnh chụp hay Git.
