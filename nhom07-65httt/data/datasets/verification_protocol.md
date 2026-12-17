# Quy trình kiểm chứng thủ công 30 mẫu

Mục tiêu: đo độ chính xác của dataset so với nguồn trên một mẫu tái lập được. Phiếu do `pipeline_cli.py verify-sample` sinh ra; **người kiểm điền tay**, không dùng script để tải trang nguồn.

## 1. Mẫu

- Phiếu: `datasets/reports/verification/sheet.csv`. Danh sách mẫu, seed và các lô staging được ghi trong `sample.json` cùng thư mục.
- Lấy mẫu phân tầng theo `offer_type`, seed `20261217`: 20 bản ghi `EXTERNAL_REFERENCE` (Udemy) và 10 bản ghi `INTERNAL`. Bản ghi `rejected` không được lấy vào mẫu.
- Mỗi dòng của phiếu là một cặp (bản ghi, trường cần kiểm):

| Loại | Trường kiểm | Cách đối chiếu |
|---|---|---|
| EXTERNAL_REFERENCE | `title`, `rating`, `rating_count`, `duration_minutes`, `lecture_count`, `section_count` | Mở `where_to_check` bằng trình duyệt thông thường, so với nội dung hiển thị công khai. `duration_minutes` quy đổi từ “Xh Ym”. |
| INTERNAL | `title`, `level`, `skills`, `lessons`, `quiz_answer_key` | So với `datasets/internal/courses.json`. Với `quiz_answer_key`, đọc từng câu và xác nhận đáp án được đánh dấu là đúng về chuyên môn. Với `skills`, xác nhận kỹ năng phù hợp nội dung khóa. |

## 2. Cách điền

| Cột | Điền gì |
|---|---|
| `source_value` | Giá trị thấy trên nguồn (để trống nếu khớp hoàn toàn với `dataset_value`) |
| `result` | `MATCH`, `MISMATCH`, hoặc `NOT_ON_SOURCE` (nguồn không hiển thị trường này) |
| `reviewer` | Họ tên người kiểm |
| `checked_at` | Ngày kiểm, dạng `YYYY-MM-DD` |
| `note` | Giải thích khi `MISMATCH`, ví dụ “nguồn đã cập nhật lên 4.7” |

Quy ước:
- `dataset_value = NULL` mà nguồn có giá trị thì ghi `MISMATCH` (dataset bị thiếu dữ liệu).
- Rating lệch ±0,1 do nguồn cập nhật sau ngày crawl (18/11/2026) vẫn ghi `MISMATCH`, kèm ghi chú.
- Khóa học không còn tồn tại trên nguồn: mọi trường ghi `NOT_ON_SOURCE`, ghi chú “404”.

## 3. Chấm điểm

```powershell
python pipeline_cli.py verify-score
```

Lệnh sẽ từ chối chấm nếu còn dòng chưa có `result` hoặc thiếu `reviewer`. Dùng `--allow-incomplete` để xem kết quả tạm. Kết quả được ghi vào `datasets/reports/verification/result.md`:
- Độ chính xác = MATCH / (MATCH + MISMATCH), tính theo trường và theo loại.
- Có danh sách các sai lệch cần xử lý.

## 4. Lưu ý pháp lý

Kiểm chứng là thao tác của con người: mở từng trang công khai bằng trình duyệt, 20 trang, không tự động hóa. Việc này không vi phạm trạng thái `source_authorized: false` của crawler.
