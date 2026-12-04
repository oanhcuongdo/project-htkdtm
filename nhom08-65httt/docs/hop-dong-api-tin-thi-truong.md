# Hợp đồng API đọc tin thị trường (CF-003G)

## Endpoint và quyền

- `GET /api/v1/news/` trả danh sách phân trang theo dạng `{count, next, previous, results}`, tối đa 25 tin mỗi trang. Thứ tự là ngày đăng mới nhất trước, tin chưa có ngày đăng ở cuối, sau đó theo thời điểm thu thập và ID giảm dần.
- `GET /api/v1/news/{id}/` trả một tin, cùng cấu trúc với mỗi phần tử trong `results`.
- Dùng Django session trên cùng địa chỉ web. Tài khoản thuộc nhóm `Admin`, `Analyst` hoặc superuser được đọc tin có trạng thái dữ liệu `valid` và `partial`. API chỉ đọc, các phương thức ghi trả HTTP 405 cho tài khoản có quyền. Đăng nhập qua `/procurement/login/` hoặc phiên Django đã có, rồi gửi cookie session.
- Minh có thể dùng các route này để nối giao diện tin. Quyền của các trang Django hiện có và điều hướng sidebar giữ theo luồng giao diện hiện tại.

## Bộ lọc danh sách

| Tham số | Cách dùng |
| --- | --- |
| `q` | Tối đa 200 ký tự, tìm chuỗi trong tiêu đề hoặc trích đoạn, không phân biệt hoa thường. |
| `source` | Mã nguồn chính xác, ví dụ `giacaphe`, tối đa 50 ký tự dạng slug. |
| `topic` | Chủ đề lưu trong dữ liệu, khớp chính xác, tối đa 100 ký tự. |
| `published_from`, `published_to` | Ngày dạng `YYYY-MM-DD`. Hai đầu mút đều được tính theo giờ Việt Nam. Áp dụng riêng từng đầu mút nếu chỉ truyền một ngày. Khi lọc theo ngày, bỏ qua tin chưa có `published_at`. |
| `page` | Trang bắt đầu từ 1. Khi đổi bộ lọc, quay về trang 1 hoặc bỏ tham số này. |

Các điều kiện được kết hợp đồng thời. Ví dụ `/api/v1/news/?q=robusta&source=giacaphe&published_from=2026-12-01&published_to=2026-12-02`.

## Phản hồi

Ví dụ một bản ghi minh họa:

```json
{
  "id": 42,
  "title": "Giá Robusta trong ngày",
  "source": "giacaphe",
  "source_name": "Giacaphe.com",
  "source_url": "https://giacaphe.com/tin-minh-hoa/",
  "published_at": "2026-12-02T08:30:00+07:00",
  "collected_at": "2026-12-02T09:00:00+07:00",
  "excerpt": "Trích đoạn minh họa.",
  "topics": ["price"],
  "quality_status": "valid",
  "analysis_status": "not_analyzed",
  "analysis": null
}
```

- `published_at` là `null` nếu thiếu ngày đăng. Dùng `collected_at` riêng để hiển thị thời điểm thu thập.
- `source_url` là `null` khi URL thiếu hoặc không đạt cùng kiểm tra an toàn với trang tin. Với Giacaphe, URL cần HTTPS và đúng miền `giacaphe.com` hoặc miền con. UI chỉ hiện nút mở nguồn khi có URL và render tiêu đề, trích đoạn dưới dạng văn bản.
- `excerpt` là trích đoạn đã có trong bản ghi, trả chuỗi rỗng khi thiếu. `topics` là mảng rỗng hoặc chứa một chủ đề từ dữ liệu thu thập. `quality_status` mô tả chất lượng metadata nguồn.
- CF-003G trả `analysis_status: "not_analyzed"` và `analysis: null`. Báo “Chưa phân tích AI” trên UI. Bản tin AI và `/api/v1/briefs/` phụ thuộc mốc R12.

Không có kết quả lọc trả HTTP 200 với `{"count":0,"next":null,"previous":null,"results":[]}`.

| HTTP | Mã và ý nghĩa |
| --- | --- |
| `400` | `validation_error` nếu bộ lọc sai, kèm lỗi theo tên trường. |
| `403` | `not_authenticated` khi thiếu session, `permission_denied` khi thiếu quyền. |
| `404` | `not_found` khi tin không có, không hiển thị hoặc trang vượt phạm vi. |

Ví dụ lỗi khoảng ngày:

```json
{
  "code": "validation_error",
  "detail": "Check the query filters.",
  "fields": {"published_to": ["End date must be on or after the start date."]}
}
```

## Kiểm tra sau khi lấy code mới

Làm theo [README nhóm](../README.md#cập-nhật-api-tin-thị-trường-cf-003g) để build lại backend. Mốc này dùng bảng tin và migration `market.0003_news_article` đã có.

```powershell
docker compose exec -T web python manage.py test cafeflow.test_news_api cafeflow.test_news_pages --noinput
```

Đăng nhập bằng tài khoản có quyền và mở `/api/v1/news/` trên cổng web cục bộ. Nếu DB đã có tin, mở thử `/api/v1/news/{id}/` với ID từ danh sách. Với DB chưa nạp tin, dùng kết quả test để kiểm tra lọc, chi tiết và phân trang. Khi cần dữ liệu thật đã thống nhất quyền sử dụng, nạp bằng `docker compose exec -T web python manage.py collect_giacaphe_news`.
