# MA TRẬN ƯU TIÊN CẢI TIẾN SMARTEDU (PRIORITY MATRIX)

## 1. Mục đích

Ma trận ưu tiên được sử dụng để xác định thứ tự xử lý các vấn đề và yêu cầu cải tiến của SmartEdu dựa trên tác động đối với người dùng, tần suất xuất hiện, mức độ nghiêm trọng và khả năng triển khai.

Ma trận phải được cập nhật bằng dữ liệu khảo sát, phỏng vấn, kiểm thử hoặc lỗi được xác nhận. Khi chưa có dữ liệu, điểm số chỉ là giá trị chưa đánh giá.

## 2. Tiêu chí đánh giá

Mỗi vấn đề được chấm theo thang điểm 1–5.

| Tiêu chí | Trọng số | Ý nghĩa |
|---|---:|---|
| Impact (I) | 30% | Mức độ ảnh hưởng đến người dùng và mục tiêu hệ thống |
| Frequency (F) | 20% | Tần suất vấn đề xuất hiện |
| Severity (S) | 25% | Mức độ nghiêm trọng nếu vấn đề xảy ra |
| Feasibility (E) | 15% | Khả năng triển khai giải pháp |
| Cost efficiency (C) | 10% | Hiệu quả so với chi phí triển khai |

## 3. Công thức tính điểm

Các tiêu chí đều được chuẩn hóa theo thang 1–5, trong đó điểm cao hơn là tốt hơn về mức độ ưu tiên.

Riêng Cost efficiency và Feasibility: điểm cao biểu thị giải pháp dễ thực hiện và có hiệu quả chi phí tốt.

Công thức:

Priority Score = 0.30I + 0.20F + 0.25S + 0.15E + 0.10C

Điểm cuối cùng nằm trong khoảng 1–5.

## 4. Phân loại ưu tiên

| Điểm | Mức ưu tiên | Hướng xử lý |
|---:|---|---|
| 4.00–5.00 | P1 – Critical | Ưu tiên xử lý ngay |
| 3.00–3.99 | P2 – High | Đưa vào giai đoạn gần nhất |
| 2.00–2.99 | P3 – Medium | Lên kế hoạch cải tiến |
| 1.00–1.99 | P4 – Low | Theo dõi và cân nhắc |

## 5. Danh sách vấn đề cần đánh giá

| ID | Vấn đề | Nguồn bằng chứng | I | F | S | E | C | Tổng điểm | Ưu tiên |
|---|---|---|---:|---:|---:|---:|---:|---:|---|
| PM-01 | Gợi ý khóa học chưa phù hợp trình độ | Chờ khảo sát/test | - | - | - | - | - | - | Chưa đánh giá |
| PM-02 | Thiếu thông tin kỹ năng đầu vào | Chờ khảo sát | - | - | - | - | - | - | Chưa đánh giá |
| PM-03 | Explanation chưa đủ bằng chứng | Chờ Explanation Verification | - | - | - | - | - | - | Chưa đánh giá |
| PM-04 | Khó xây dựng lộ trình học | Chờ khảo sát/phỏng vấn | - | - | - | - | - | - | Chưa đánh giá |
| PM-05 | Giao diện khó sử dụng | Chờ UX Testing | - | - | - | - | - | - | Chưa đánh giá |
| PM-06 | Dữ liệu khóa học thiếu metadata | Chờ Data Quality Audit | - | - | - | - | - | - | Chưa đánh giá |
| PM-07 | Kiểm soát quyền truy cập chưa phù hợp | Chờ QA/RBAC Test | - | - | - | - | - | - | Chưa đánh giá |

**Lưu ý:** Danh sách trên là các chủ đề cần kiểm tra, không phải những lỗi đã được xác nhận. Không gán điểm khi chưa có bằng chứng.

## 6. Quy trình cập nhật

1. Thu thập vấn đề từ khảo sát, phỏng vấn, kiểm thử và log hệ thống.
2. Mỗi vấn đề phải có mã định danh và mô tả.
3. Ghi nguồn bằng chứng cụ thể.
4. Các thành viên đánh giá độc lập theo tiêu chí.
5. Tổng hợp điểm và kiểm tra sự khác biệt.
6. Xác định mức ưu tiên.
7. Đề xuất người phụ trách và thời hạn.
8. Cập nhật trạng thái sau khi xử lý.

## 7. Trạng thái

READY FOR FIELDWORK – Khung ma trận đã được chuẩn bị, chưa có điểm ưu tiên thực nghiệm.