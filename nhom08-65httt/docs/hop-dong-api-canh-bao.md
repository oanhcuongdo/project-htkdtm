# Hợp đồng API xử lý cảnh báo (CF-003I)

## Endpoint và quyền

API dùng JSON và Django session. Với POST, gửi cookie session và header `X-CSRFToken`. Có thể đăng nhập qua `/procurement/login/`; khi nối giao diện, đưa CSRF token từ template Django vào request ghi.

| Method và route | Kết quả |
| --- | --- |
| `GET /api/v1/alerts/` | Danh sách mới nhất trước, phân trang 25 mục qua `page`. Lọc kết hợp theo `status`, `priority`, `alert_type`, `assignee` (ID người dùng). |
| `GET /api/v1/alerts/history/` | Lịch sử tổng hợp của các cảnh báo người dùng được quyền xem, phân trang 25 log/trang, mới nhất trước theo `created_at`, sau đó `id` giảm dần. |
| `GET /api/v1/alerts/{id}/` | Chi tiết, gồm `evidence` chuẩn hóa. Đọc lịch sử qua `actions_url`. |
| `GET /api/v1/alerts/{id}/actions/` | Lịch sử chuyển trạng thái và giao việc, mới nhất trước, phân trang 25 mục. |
| `POST /api/v1/alerts/{id}/actions/` | Chuyển trạng thái. |
| `GET /api/v1/alerts/assignees/` | Danh sách tài khoản có thể được giao việc. Chỉ Admin/superuser được xem. |
| `POST /api/v1/alerts/{id}/assignment/` | Giao hoặc bỏ người phụ trách. Admin/superuser thực hiện khi cảnh báo còn mở. |

- Admin và superuser xem tất cả, giao việc và chuyển các trạng thái hợp lệ. Analyst xem cảnh báo thị trường/chất lượng dữ liệu; với cảnh báo ngân sách, Analyst xem khi là chủ kế hoạch hoặc người phụ trách hiện tại. Analyst chỉ chuyển trạng thái cho cảnh báo được giao cho mình, kể cả khi sở hữu kế hoạch.
- Chỉ tài khoản Admin/Analyst đang hoạt động hoặc superuser đang hoạt động được giao việc. Admin giao cảnh báo ngân sách cho Analyst đồng nghĩa cấp quyền xem cảnh báo và lịch sử của cảnh báo đó trong thời gian được giao. Bỏ giao sẽ thu quyền nếu Analyst không phải chủ kế hoạch.
- Minh dùng `allowed_transitions` và `can_assign` để dựng nút thao tác. `assignee` trả `null` hoặc `{id, username}`. Khi `can_assign` là `true`, dùng `GET /api/v1/alerts/assignees/` cho dropdown. API trả `{count, next, previous, results}` với 25 mục mỗi trang, sắp xếp theo username. Mỗi mục chỉ có `{id, username}`. Tham số `q` tìm theo username, không phân biệt hoa thường, tối đa 150 ký tự. Gửi `results[].id` làm `assignee_id` trong request giao việc.
- Danh sách và lịch sử cùng dùng dạng `{count, next, previous, results}`. Bản ghi danh sách có các trường của chi tiết trừ `evidence`.
- Lịch sử tổng hợp trả `{id, alert_id, actor, kind, from_status, to_status, from_assignee, to_assignee, note, alert_version, created_at}`. `actor` luôn có dạng `{id, username}`; `from_assignee` và `to_assignee` có cùng dạng hoặc là `null`. Thông tin người phụ trách lịch sử lấy từ chính log thao tác.

Ví dụ chi tiết rút gọn với dữ liệu minh họa:

```json
{
  "id": 17,
  "rule_id": "robusta-threshold",
  "rule_version": "1",
  "alert_type": "market_price_threshold",
  "priority": "high",
  "reason": "threshold_met",
  "status": "open",
  "version": 1,
  "plan_id": null,
  "snapshot_id": null,
  "assignee": null,
  "allowed_transitions": ["in_progress", "dismissed"],
  "can_assign": true,
  "actions_url": "http://localhost:8000/api/v1/alerts/17/actions/"
}
```

Chi tiết còn có `created_at`, `updated_at` dạng ISO 8601 có offset và `evidence` theo [hợp đồng lưu sự kiện](tich-hop-luu-canh-bao.md). Với cảnh báo ngân sách, `plan_id` và `snapshot_id` tương ứng API thu mua.

## Gửi thao tác và xử lý xung đột

```json
{
  "status": "in_progress",
  "note": "",
  "expected_version": 1,
  "request_id": "fd1b250c-8ed3-45c2-b4af-0796bcbb5af5"
}
```

- Chuyển `open → in_progress | dismissed`, `in_progress → resolved | dismissed`. Hai trạng thái `resolved` và `dismissed` kết thúc xử lý. Cần ghi chú khi hoàn thành hoặc bỏ qua. Ghi chú tối đa 1000 ký tự, được trim khoảng trắng.
- Với giao việc, gửi `assignee_id` thay `status`, dùng `null` để bỏ giao. Vẫn gửi `expected_version` và `request_id`; `note` tùy chọn. Trạng thái giữ nguyên khi giao việc.
- Mỗi thao tác mới tăng `version` đúng một lần và nối thêm một log trong cùng giao dịch. Server lấy người thao tác từ session. Mỗi thao tác mới dùng UUID mới. Khi thử gửi lại do mất phản hồi, giữ nguyên UUID và payload để nhận lại kết quả của lần ghi ban đầu nếu vẫn còn quyền xem.
- Phản hồi mới là HTTP 201. Lần gửi lại trùng khớp là HTTP 200 với cùng dữ liệu. Sau lần gửi lại nên tải lại chi tiết để lấy phiên bản hiện hành vì có thể đã phát sinh thao tác khác.

```json
{
  "alert_id": 17,
  "status": "in_progress",
  "version": 2,
  "assignee_id": null,
  "action": {
    "id": 51,
    "kind": "transition",
    "request_id": "fd1b250c-8ed3-45c2-b4af-0796bcbb5af5",
    "actor_id": 3,
    "from_status": "open",
    "to_status": "in_progress",
    "from_assignee_id": null,
    "to_assignee_id": null,
    "note": "",
    "alert_version": 2,
    "created_at": "2026-12-02T17:00:00+07:00"
  }
}
```

| HTTP | Mã API |
| --- | --- |
| 400 | `validation_error`, `invalid_transition`, `note_required`, `invalid_assignee`, `assignment_closed` hoặc `assignment_unchanged`. |
| 403 | `not_authenticated` khi chưa đăng nhập; `permission_denied` khi thiếu quyền thao tác hoặc CSRF. |
| 404 | `not_found` cho đối tượng ngoài phạm vi, ID không có hoặc trang vượt phạm vi. |
| 409 | `alert_version_conflict` khi lệch phiên bản; `request_id_conflict` khi UUID đã dùng với nội dung, thao tác hoặc tài khoản khác. |

Lỗi trả `{code, detail, fields}`. Với 409 phiên bản, giữ bản nháp, tải lại chi tiết và hỏi người dùng xác nhận thao tác trên phiên bản mới. UI hiển thị ghi chú như văn bản.

## Kiểm tra sau khi lấy code mới

Theo [README nhóm](../README.md#cập-nhật-api-cảnh-báo-cf-003hi) để dựng backend và áp dụng migration. Danh sách có thể rỗng khi CF-008E chưa tạo sự kiện thật. Dùng `docker compose exec -T web python manage.py test alerts --noinput` để chạy fixture kiểm thử. Minh có thể dựng form và lịch sử theo JSON mẫu. Các trạng thái và chính sách phân quyền trên là quyết định triển khai của CF-003I để Huy và Minh review khi tích hợp.
