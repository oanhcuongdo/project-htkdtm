# Hợp đồng API nguồn và lịch sử thu thập (CF-003J)

## Endpoint và quyền

| Method và route | Kết quả |
| --- | --- |
| `GET /api/v1/collection-runs/` | Danh sách lần thu thập từ mọi nguồn, phân trang 25 mục. |
| `GET /api/v1/collection-runs/{id}/` | Chi tiết một lần thu thập. Admin/superuser nhận thêm `diagnostics`. |

API dùng Django session, chỉ đọc và dành cho Admin, Analyst hoặc superuser đang hoạt động. `source` là mã nguồn trong bảng `Source`; `source_name` là tên hiển thị. Danh sách dùng `{count, next, previous, results}`, sắp theo `started_at` giảm dần rồi `id` giảm dần.

## Bộ lọc danh sách

| Tham số | Quy tắc |
| --- | --- |
| `source` | Mã nguồn chính xác, ví dụ `ico`, `vietcombank` hoặc `giacaphe`. |
| `status` | `running`, `succeeded` hoặc `failed`. |
| `started_from`, `started_to` | Ngày ISO `YYYY-MM-DD`, tính theo ngày bắt đầu ở múi giờ Việt Nam. Tính cả hai đầu mút, có thể truyền riêng từng đầu. |
| `page` | Trang bắt đầu từ 1. |

Ví dụ `GET /api/v1/collection-runs/?source=ico&status=failed&started_from=2026-12-01`.

## JSON trả về

Mỗi mục danh sách và phần chung của chi tiết có cùng cấu trúc. Ví dụ minh họa:

```json
{
  "id": 42,
  "source": "ico",
  "source_name": "ICO",
  "status": "failed",
  "http_status": 502,
  "started_at": "2026-12-05T08:30:00+07:00",
  "collected_at": null,
  "finished_at": "2026-12-05T08:30:10+07:00",
  "rows_received": 3,
  "created_count": 0,
  "revised_count": 0,
  "unchanged_count": 0,
  "rejected_count": 2
}
```

`http_status` là mã HTTP quan sát được từ nguồn, có thể là `null`. Các thời điểm dùng ISO 8601 có offset. Thời điểm thu thập hoặc kết thúc có thể thiếu. Số đếm lấy từ run đã lưu. API trả kết quả rỗng bằng HTTP 200 và `results: []`.

### Chẩn đoán cho Admin/superuser

Ở API chi tiết, `diagnostics` gồm:

- `error_type`: nhóm lỗi đã nhận diện, chẳng hạn `HTTPError` hoặc `ValueError`. Trả `null` khi không có lỗi đã lưu, hoặc `unclassified` khi nội dung không có loại lỗi được nhận diện.
- `raw_document`: `{id, content_hash, first_collected_at}` hoặc `null`.
- `quality_issues`: `{count, next, previous, results}`, phân trang 25 dòng qua `issues_page`. Mỗi mục có `id` và `reason` an toàn. URL `next` trỏ tới API chi tiết run với trang issue kế tiếp, nên đọc tiếp từ `diagnostics.quality_issues`.

Để tránh đưa bí mật hoặc dữ liệu thô ra HTTP, API chỉ trả các lý do chất lượng đã nhận diện; lý do khác trả `See collector logs for details.`. URL thu thập, nội dung raw, dòng lỗi gốc và thông báo exception gốc được giữ cho kênh vận hành. Analyst chỉ nhận phần chung. Danh sách dùng phần chung cho cả hai vai trò.

| HTTP | Mã API |
| --- | --- |
| 400 | `validation_error` khi bộ lọc sai, kèm chi tiết theo tên trường. |
| 403 | `not_authenticated` khi chưa đăng nhập hoặc `permission_denied` khi thiếu quyền. |
| 404 | `not_found` khi run hoặc trang không tồn tại. |

Lỗi trả `{code, detail, fields}`.

## Bàn giao và kiểm thử

- **Hiệp:** API dùng nguyên trạng thái và số đếm từ collector hiện có. Khi bổ sung mã lỗi công khai hoặc thay đổi quy ước chất lượng, cập nhật hợp đồng và ca kiểm thử cùng nhau.
- **Minh:** Dùng phần chung cho trang theo dõi nguồn. Chỉ hiển thị khối chẩn đoán khi response có `diagnostics`. Giữ `http_status` của nguồn riêng với mã HTTP của API.
- **Hiếu:** Mốc này dùng các bảng hiện có. Sau khi build lại web theo [README nhóm](../README.md#cập-nhật-api-lịch-sử-thu-thập-cf-003j), chạy `docker compose exec -T web python manage.py test market.tests.test_collection_run_api --noinput`.
