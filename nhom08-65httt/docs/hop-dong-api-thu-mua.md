# Hợp đồng API kế hoạch thu mua và snapshot (CF-003E–F)

## Endpoint và quyền

Các route dùng Django session, JSON và CSRF trên thao tác ghi. Analyst chỉ thấy và thao tác trên kế hoạch của mình. Admin và superuser thấy và thao tác trên mọi kế hoạch. Khi tạo kế hoạch, backend lấy chủ sở hữu từ session. Một Analyst truy cập ID của người khác nhận HTTP 404. Tài khoản thiếu vai trò hoặc request thiếu CSRF nhận HTTP 403.

| Method và route | Request và kết quả |
| --- | --- |
| `GET /api/v1/plans/` | Danh sách kế hoạch mới nhất trước, phân trang 25 mục qua `page`, trả `count`, `next`, `previous`, `results`. |
| `POST /api/v1/plans/` | Gửi `name`, `commodity` (mã theo chuỗi giá, ví dụ `robusta`, `arabica` hoặc `coffee`), `planned_for` (ngày ISO), `quantity_kg`, `budget_vnd`. Trả HTTP 201 với các trường trên và `id`, `owner_id`, `plan_version`, `created_at`, `updated_at`. |
| `GET /api/v1/plans/{id}/` | Đọc kế hoạch. |
| `PATCH /api/v1/plans/{id}/` | Gửi ít nhất một trường sửa cùng `expected_plan_version`. Trả kế hoạch với phiên bản tăng thêm 1. |
| `DELETE /api/v1/plans/{id}/?expected_plan_version=1` | Chỉ xóa được kế hoạch chưa có snapshot, trả HTTP 204. |
| `GET /api/v1/plans/{id}/scenarios/` | Danh sách snapshot, revision mới nhất trước, cùng phân trang. |
| `POST /api/v1/plans/{id}/scenarios/` | Tính và lưu một snapshot mới từ phiên bản kế hoạch đã chỉ định, trả HTTP 201. |
| `GET /api/v1/plans/{id}/scenarios/{snapshot_id}/` | Đọc lại snapshot và kết quả đã lưu. |

`quantity_kg` có tối đa 15 chữ số phần nguyên và 3 số lẻ, lớn hơn 0. `budget_vnd` là số đồng nguyên dương, tối đa 18 chữ số. Gửi và đọc giá trị Decimal dưới dạng chuỗi JSON. `plan_version` bắt đầu từ 1 và thay đổi khi PATCH. Lưu một snapshot chỉ tăng revision của snapshot.

## Lưu kịch bản

Ví dụ tạo kế hoạch:

```json
{
  "name": "Mua Robusta tháng 12",
  "commodity": "robusta",
  "planned_for": "2026-12-15",
  "quantity_kg": "1000.000",
  "budget_vnd": "85000000"
}
```

Ví dụ tạo snapshot có FX. Thay ID bằng quan sát hợp lệ trong DB đích.

```json
{
  "expected_plan_version": 1,
  "selection_mode": "current_planning",
  "reference_at": "2026-11-29T15:41:01+07:00",
  "price_observation_id": 205,
  "fx_observation_id": 52
}
```

- `reference_at` cần offset hoặc `Z`. Mặc định `selection_mode` là `historical_reference`; chọn `current_planning` tường minh khi muốn dùng mốc FX hiện tại của kịch bản.
- Có thể gửi `price_series_id` để service chọn quan sát phù hợp hoặc gửi `price_observation_id` để chọn đích danh. Nếu gửi cả hai thì chúng phải khớp. Giá phải cùng mã hàng hóa với kế hoạch.
- Có thể gửi `fx_rate_type` (`cash_buy`, `transfer_buy`, `sell`) để chọn FX hoặc gửi `fx_observation_id`. Bỏ các trường FX khi giá là VND. Có thể gửi ngưỡng độ mới `max_price_age_days` và `max_fx_age` (ISO 8601 duration, ví dụ `P1D`).
- Một POST thành công là một lần lưu, tạo revision mới. Sau khi mất phản hồi mạng, đọc danh sách và đối chiếu với thao tác vừa thực hiện trước khi gửi lại. API này chưa có khóa idempotency.

Phản hồi mẫu rút gọn, dùng ID kế hoạch/snapshot minh họa:

```json
{
  "snapshot_id": 19,
  "plan_id": 8,
  "revision": 1,
  "plan_version": 1,
  "created_by_id": 4,
  "created_at": "2026-11-29T15:41:02+07:00",
  "reference_cost_vnd": "80495801",
  "budget_delta_vnd": "-4504199",
  "budget_delta_pct": "-5.30",
  "over_budget": false,
  "snapshot": {
    "schema_version": "1.0",
    "plan": {
      "name": "Mua Robusta tháng 12",
      "commodity": "robusta",
      "planned_for": "2026-12-15"
    },
    "selection_mode": "current_planning",
    "reference_at": "2026-11-29T08:41:01+00:00",
    "reference_date": "2026-11-29",
    "fx_reference_at": "2026-11-29T08:41:01+00:00",
    "price": {"price_observation_id": 205, "revision": 1},
    "fx": {"fx_observation_id": 52, "rate_type": "sell", "revision": 1}
  }
}
```

JSON đầy đủ có `snapshot.cost` gồm khối lượng/ngân sách đã lưu, giá VND/kg trước làm tròn, chi phí, chênh lệch và cờ vượt ngân sách. `snapshot.price` và `snapshot.fx` giữ metadata quan sát, giá trị, ngày/giờ hiệu lực và `trace` gồm mã/tên nguồn, ID/thời điểm run, ID raw và hash nếu có. URL gốc của collector bị loại vì có thể chứa thông tin xác thực. Snapshot còn giữ độ mới, độ tuổi FX tại mốc tham chiếu, ngày FX tại Việt Nam và lệch ngày FX so với giá. Các trường không áp dụng cho FX trả `null`.

## Lỗi và tích hợp

- HTTP 400 trả lỗi validation hoặc lỗi nghiệp vụ, ví dụ `fx_after_reference`. HTTP 404 trả `not_found` cho đối tượng không thấy hoặc mã nghĩa cụ thể `price_not_found`/`fx_not_found` khi thiếu quan sát.
- HTTP 409 với `plan_version_conflict` yêu cầu lấy lại kế hoạch và phiên bản hiện hành. HTTP 409 với `plan_has_scenarios` giữ kế hoạch cùng lịch sử.
- Lỗi theo mẫu `{"code":"plan_version_conflict","detail":"…","fields":{"expected_plan_version":["…"]}}`. `fields` rỗng khi lỗi không gắn trường. Client xử lý theo `code`, vì nội dung mô tả có thể thay đổi theo locale.
- **Huy (CF-007D / CF-008D.3):** dùng response của API hoặc `procurement.services.create_scenario` trong backend với queryset kế hoạch đã giới hạn theo quyền người dùng. Service dùng lại `prepare_procurement_inputs`. Cảnh báo ngân sách dùng cặp `plan_id` + `snapshot_id` làm định danh kịch bản. `plan_version` và `revision` phục vụ truy vết. Snapshot không thay đổi khi sửa kế hoạch hoặc thay revision của giá/FX. Các request thay đổi cùng kế hoạch được tuần tự hóa bằng khóa dòng PostgreSQL. Trigger chặn sửa/xóa snapshot.
- **Hiệp và Trang:** grain của view kế hoạch tương lai là một dòng cho mỗi `procurement_scenariosnapshot.id`. Giá trị lịch sử đọc từ JSON snapshot; dùng `plan_id` để nối metadata nếu cần. CF-003E–F chưa cấp quyền BI trên bảng nghiệp vụ.
- **Minh:** endpoint trong tài liệu này phục vụ kế hoạch thu mua. Hợp đồng và triển khai API xử lý cảnh báo thuộc mốc CF-003H–I.

## Kiểm chứng trên môi trường nhóm

Từ `nhom08-65httt/src`, khi stack PostgreSQL của nhóm đã sẵn sàng:

```powershell
docker compose up -d --build web
docker compose exec -T web python manage.py showmigrations procurement
docker compose exec -T web python manage.py test procurement
```

Dịch vụ `web` tự chạy migration khi khởi động. Hai migration tạo bảng và trigger bất biến trên PostgreSQL. Khi thử API có xác thực, dùng tài khoản thuộc nhóm Admin/Analyst hoặc superuser rồi gửi cookie session và header `X-CSRFToken` ở request ghi từ trình duyệt.
