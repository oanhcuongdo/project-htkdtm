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
- CSS responsive; dữ liệu demo được tổ chức tách biệt trong `src/frontend/src/data.js`.

## 6. Hướng dẫn cài đặt và chạy

Yêu cầu Node.js 18 trở lên và npm. Mở Terminal tại thư mục `src/frontend`, sau đó chạy:

```bash
npm install
npm run dev
```

Truy cập URL Vite hiển thị trong Terminal (thông thường là `http://localhost:5173`). Tạo bản build triển khai bằng `npm run build`; xem thử bản build với `npm run preview`.

## 7. Chức năng hiện có

- Dashboard KPI và biểu đồ giá phòng, doanh thu, phân khúc và công suất.
- Phân tích giá phòng với bộ lọc thành phố, hạng sao, loại phòng, tìm kiếm và phân trang.
- Phân tích doanh thu, ADR, Occupancy Rate, RevPAR và xếp hạng khách sạn.
- Danh mục/chi tiết khách sạn và so sánh tối đa 5 khách sạn.
- Tạo báo cáo, tải CSV tương thích Excel và in/lưu báo cáo thành PDF từ trình duyệt.
- Quản lý dữ liệu giá phòng: tìm kiếm, phân trang, thêm, sửa, xóa, import CSV/XLSX và export CSV.

## 8. Lưu ý về dữ liệu

Toàn bộ số liệu được tạo tự động để minh họa giao diện và chức năng học tập; không phải dữ liệu kinh doanh hoặc giá phòng hiện hành. Doanh thu, ADR, công suất và RevPAR là các chỉ số mô phỏng, không được xem là số liệu thực tế. Dữ liệu chỉnh sửa/import hiện được lưu trong bộ nhớ trình duyệt và sẽ trở về dữ liệu mẫu ban đầu khi tải lại trang. Tích hợp cơ sở dữ liệu/API chưa được cấu hình. Tệp nhập cần có các cột `hotel`, `roomType`, `price` (có thể dùng tên cột tiếng Việt tương đương); `date` là tùy chọn. Tên khách sạn phải khớp với danh mục demo.
