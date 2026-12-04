# Điểm vào Dashboard BI và Nguồn dữ liệu

- **Nguồn dữ liệu** trên menu mở mục tình trạng nguồn của Tổng quan. Dùng cùng truy vấn và giao diện cho thời điểm hiệu lực, tuổi dữ liệu và kết quả lượt thu ICO/Vietcombank. Màn hình ghi rõ các nguồn chưa có trạng thái tại đây. Không hiển thị log thô, dữ liệu thô hoặc quyền vận hành collector.
- **Dashboard BI** mở trang /bi/. Phiên Django phải thuộc Admin, Analyst hoặc superuser đang hoạt động. Superset xác thực và áp quyền riêng.
- Cấu hình CAFEFLOW_BI_DASHBOARD_URL trong môi trường Django hoặc tệp .env cục bộ của Compose sau khi có URL do Trang và Hiếu bàn giao. Dùng URL mà trình duyệt người dùng truy cập được. Chấp nhận HTTPS hoặc HTTP loopback cho mô hình cục bộ. Không đặt credential, query hoặc fragment trong URL. Khi chưa có đích hợp lệ, trang chỉ thông báo chưa có liên kết.

Trước khi chốt CF-002C.3, kiểm tra URL đã bàn giao bằng tài khoản Analyst bên Superset, xác nhận dashboard mở được và phạm vi dữ liệu phù hợp. Kiểm tra lại menu và liên kết nguồn trên trình duyệt của môi trường tích hợp. Việc này không thay thế nghiệm thu R11 hoặc R17. Danh sách dashboard và dataset xem [đặc tả dashboard](dac-ta-dashboard.md).
