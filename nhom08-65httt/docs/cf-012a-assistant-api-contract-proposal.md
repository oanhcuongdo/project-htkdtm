# CF-012A — Hợp đồng Assistant v1

Bản dùng cho review tích hợp. Endpoint chỉ đọc dùng backend Django và dữ liệu đã cấp quyền. `CAFEFLOW_ASSISTANT_ENABLED` mặc định tắt. Chỉ đặt bằng `1` trong môi trường được duyệt; cờ tắt ẩn điều hướng và chặn cả API lẫn trang HTML.

## Request

`POST /api/v1/assistant/query/` với `Content-Type: application/json`, session Django và CSRF hợp lệ. Cơ chế truy cập dùng Admin, Analyst hoặc superuser đang hoạt động và kiểm thêm quyền đọc model theo nhóm dữ liệu.

```json
{"question": "Tỷ giá USD/VND bán của Vietcombank?"}
```

Chỉ nhận trường `question` kiểu chuỗi, tối đa 500 ký tự và phải có nội dung khác khoảng trắng. Request JSON tối đa 16 KiB. Từ chối trường lạ, trường trùng, dữ liệu JSON sai và giá trị sai kiểu. Phiên bản nằm trong URL; không gửi `api_version` hoặc `group_id`.

## HTTP và response

| HTTP | Khi nào |
| --- | --- |
| 200 | `answered`, `unsupported`, `needs_clarification` hoặc `unavailable`. Câu hỏi hợp lệ có thể thiếu dữ liệu. |
| 400 | `invalid_request` do JSON hoặc question không hợp lệ. |
| 403 | `csrf_failed`, `not_authenticated` hoặc `permission_denied`. |
| 404 | `assistant_disabled` với POST khi cờ tắt. Trang HTML cũng trả 404 khi cờ tắt. |
| 405 | `method_not_allowed`, kèm `Allow: POST`. |
| 415 | `unsupported_media_type`. |
| 503 | `retrieval_unavailable` khi truy xuất lỗi. |

Lỗi HTTP dùng `{"code":"...","detail":"...","fields":{}}`. API đặt `Cache-Control: private, no-store` cùng các chỉ thị chống cache của Django. Trang HTML cũng có chính sách chống cache.

Ví dụ minh họa dữ liệu, không phải tỷ giá vận hành:

```json
{
  "status": "answered",
  "data_status": "available",
  "answer_mode": "backend",
  "reason_code": null,
  "warnings": ["threshold_unconfigured"],
  "as_of": "2026-12-14T04:00:00Z",
  "answer": "US Dollar · Bán: 26000.0000 VND/USD",
  "evidence": [{
    "label": "US Dollar · Bán",
    "value": "26000.0000",
    "unit": "VND/USD",
    "source": "Vietcombank",
    "source_url": "https://portal.vietcombank.com.vn/rates",
    "observed_at": "2026-12-14T03:30:00Z",
    "retrieved_at": null,
    "is_stale": null,
    "freshness_status": "threshold_unconfigured",
    "record_id": 17,
    "attributes": {"source_code": "vietcombank", "currency_code": "USD", "rate_type": "sell", "revision": "1"}
  }]
}
```

- `data_status` phân biệt `available`, `fixture`, `no_data`, `policy_pending`, `unavailable` và `not_requested`. `answer_mode` là `backend`, `mock_ordered`, `fallback` hoặc `none`.
- `reason_code` là mã máy đọc được, ví dụ `ambiguous_coffee_series`, `unsupported_period`, `no_valid_observations` hoặc `fallback_llm_error`. `warnings` nêu tình trạng như `stale`, `threshold_unconfigured`, `previous_observation_missing` hoặc `fixture_only`.
- `as_of` dùng một mốc UTC cho truy xuất và đánh giá. `observed_at` là ngày hiệu lực giá hoặc timestamp hiệu lực FX; `retrieved_at` là timestamp thu. Dữ liệu thiếu dùng JSON `null`. Giá trị Decimal giữ dạng chuỗi. `record_id` tham chiếu observation hoặc CollectionRun tùy loại evidence; revision có trong thuộc tính quan sát. Liên kết evidence dùng HTTPS trên miền nguồn cho phép, bỏ query và fragment.

## Chọn dữ liệu và freshness

- **Giá cà phê:** mặc định ICO Robustas khi câu hỏi giá không chọn chuỗi. Arabica ICO cần nêu rõ Colombian Milds, Other Milds hoặc Brazilian Naturals. Giá nội địa cần bộ chọn bình quân Việt Nam của Giacaphe; hợp đồng kỳ hạn hoặc vùng ngoài phạm vi yêu cầu làm rõ.
- **Tỷ giá:** Vietcombank, ngoại tệ so với VND. Áp đúng loại bán, mua tiền mặt, mua chuyển khoản nếu được nêu. Nếu không chỉ định loại, giữ riêng từng loại; không đổi cặp tiền. Câu hỏi mua chưa xác định loại cần làm rõ.
- **Kỳ:** giá và FX hỗ trợ ngày ISO, hôm nay, hôm qua, tháng này và tháng trước bằng tiếng Việt/Anh. Chọn quan sát hợp lệ mới nhất trong kỳ được hỏi. Kỳ khác, nhiều kỳ hoặc yêu cầu kỳ lịch sử cho biến động/freshness cần làm rõ.
- **Biến động:** hai quan sát khác ngày cùng chuỗi, nguồn và đơn vị; giữ Decimal. Thiếu quan sát trước thì ghi cảnh báo và không suy ra phần trăm.
- **Độ mới:** lọc nguồn được hỏi, lấy lần thu mới nhất mỗi nguồn và quan sát đại diện mỗi chuỗi/loại. Evidence thị trường giới hạn tối đa 24 bản ghi trong phản hồi. Bản thu có ID riêng. Trình bày thời gian và nguồn của mỗi bản.
- **Policy:** chỉ dùng `CAFEFLOW_ASSISTANT_ICO_MAX_AGE_DAYS` và `CAFEFLOW_ASSISTANT_VCB_MAX_AGE_HOURS` khi người có thẩm quyền đã xác nhận cho môi trường tương ứng. Trống hoặc không hợp lệ trả `threshold_unconfigured`; bằng ngưỡng vẫn `within_threshold`. Thiết lập này của Assistant không tạo hoặc duyệt rule n8n.
- **Tin:** chỉ demo fixture có nhãn. Backend dựng câu trả lời từ dữ liệu có quyền; mock nội bộ chỉ sắp thứ tự evidence. Không gọi LLM thật hoặc gửi nội dung nguồn trong phạm vi này.
