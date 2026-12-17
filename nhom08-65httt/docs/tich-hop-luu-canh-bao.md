# Tích hợp lưu sự kiện cảnh báo (CF-003H)

Tài liệu dành cho Huy khi nối service đánh giá (CF-008D.3 / CF-008E), và cho Hiệp/Trang khi đọc dữ liệu BI.

## Điểm tích hợp backend

```python
from alerts.ingestion import record_alert_event

event, created = record_alert_event(
    rule=stored_rule,
    evidence=normalized_evidence,
    priority=priority_result.priority,
    dedup_key=dedup_key,
    scenario=saved_snapshot,  # None cho cảnh báo ngoài thu mua
)
```

- `AlertRule` lưu mỗi phiên bản tại một dòng riêng, duy nhất theo `(code, rule_version)`. Dùng mã quy tắc `code` cho `AlertContext.rule_id`. `AlertContext.rule_version` phải khớp chuỗi `rule_version` của dòng quy tắc. Khi thay ngưỡng, cấu hình hoặc ý nghĩa của quy tắc, tạo phiên bản mới. `configuration` là JSON do service của Huy diễn giải; pipeline dùng `enabled` để chọn quy tắc trước khi đánh giá.
- Truyền đối tượng `NormalizedAlertEvidence` do `normalize_alert_evidence()` trả về. Service lưu yêu cầu schema `1.0`, kết quả `met`, `is_actionable=true`, reason code và mức ưu tiên tường minh `low`, `medium` hoặc `high`. Nếu kết quả là `met` mà priority bị thiếu, service báo `AlertIngestionError`; pipeline cần ghi nhận lỗi để xử lý.
- `dedup_key` là khóa SHA-256 dạng 64 ký tự hex thường do service CF-008D.3 của Huy cung cấp. DB đặt unique toàn bảng. Lần chạy lặp trả `(event, False)`, giữ nguyên evidence, priority, trạng thái, người phụ trách và lịch sử đã có. Nếu cùng khóa đến từ rule/version hoặc snapshot khác, service báo lỗi. Hợp đồng khóa của Huy cần chứa `rule_id` và `rule_version`; thời điểm đánh giá không tham gia khóa.
- Với cảnh báo ngân sách, truyền đúng bản ghi `ScenarioSnapshot`. Gán `AlertContext.plan_id = snapshot.plan_id`, `AlertContext.scenario_id = snapshot.pk` và `AlertContext.scenario_revision = snapshot.revision`. `scenario_id` trong evidence là cùng định danh bất biến mà API thu mua gọi là `snapshot_id`. Khóa chống trùng dùng cặp `plan_id` và `snapshot_id`.
- Trace giữ mã nguồn, ID quan sát/run/raw, hash và revision khi có. Giá trị `source_url` trong evidence lưu là `null` để tránh lưu URL collector chứa thông tin xác thực. Các số Decimal tiếp tục ở dạng chuỗi theo schema của Huy.

## Dữ liệu lưu

- `alerts_alertrule` là danh mục phiên bản quy tắc.
- `alerts_alertevent` có một dòng cho mỗi `dedup_key`. Sự kiện bắt đầu với `status=open`, `version=1`. PostgreSQL chặn sửa bằng chứng, khóa, rule, priority, snapshot và chặn xóa sự kiện.
- `alerts_alertassignment` lưu tối đa một người phụ trách hiện tại cho mỗi sự kiện. `alerts_alertactionlog` lưu các thao tác giao việc và đổi trạng thái từ CF-003I. PostgreSQL chặn sửa/xóa từng bản ghi lịch sử.
- Đối với view BI tương lai, grain là một dòng trên `alerts_alertevent.id`. Lấy trạng thái hiện hành từ event và tổng hợp log trước khi nối nếu cần số lần xử lý. Quyền đọc BI cho view tương lai vẫn cần phối hợp Hiệp/Trang.

## Điều phối đánh giá CF-008E

Điểm gọi nội bộ là `alerts.pipeline.run_alert_rule(rule_id, evaluated_at=…, priority_policy=…, snapshot_id=…)`. `rule_id` ở đây là PK nguyên của dòng `AlertRule`. Bằng chứng và khóa dùng `rule.code` cùng `rule.rule_version`. Thời điểm đánh giá bắt buộc có múi giờ. Caller vận hành tự cung cấp `PriorityPolicy` đã chốt, không có ngưỡng hoặc priority mặc định. Quy tắc tắt được bỏ qua. Khi đổi cấu hình, tạo version mới theo hợp đồng CF-003H.

| Loại | Các khóa bắt buộc trong `AlertRule.configuration` |
| --- | --- |
| `market_price_threshold`, `market_price_threshold_crossing` | `series_id` nguyên dương, `threshold` chuỗi Decimal, `operator`, `currency`, `unit`, `price_type` |
| `market_price_change` | Các khóa giá trên và `metric` là `absolute` hoặc `percentage` |
| `procurement_budget_exceeded` | `{}`; caller truyền `snapshot_id` thực đã được xác định theo phạm vi nghiệp vụ |
| `data_quality_stale` | `kind`, `source_code`, bộ định danh dòng dữ liệu, `threshold_days` (price) hoặc `threshold_seconds` (FX/news), số nguyên không âm |
| `data_quality_missing` | `kind`, `source_code`, bộ định danh dòng dữ liệu, `expected_at` ISO 8601 có offset |

Bộ định danh dòng dữ liệu là `series_code` với `price`, `currency_code` và `rate_type` với `fx`, và không bổ sung trường với `news`. Dùng mã nguồn đã tích hợp. Không chuyển giá qua float. Giá ngưỡng chọn quan sát hiện hành đã được biết tại mốc đánh giá. Crossing/biến động dùng hai quan sát hợp lệ liền kề. Chưa phục dựng revision đã bị thay thế cho truy vấn lịch sử. Cảnh báo thiếu chỉ xét theo ngữ nghĩa evaluator hiện hữu. Một quan sát trong tương lai không chứng minh dữ liệu đã thiếu.

Ngân sách đọc snapshot schema `1.0` đã tồn tại tại mốc chạy và khôi phục kiểu Decimal, giá/FX, thông tin truy vết. Evidence giữ thời điểm tham chiếu đã lưu, cùng `plan_id`, `snapshot_id` và `revision`. Không tính lại theo plan hoặc thị trường hiện tại.

Kết quả có `status`, `reason_code`, `evaluation_status`, `event_id` và `created`. `created` hoặc `existing` chỉ trả sau khi nhận sự kiện từ CF-003H. `not_met`/`unavailable` không ghi event. Kết quả `met` thiếu priority hoặc khóa hợp lệ trả `error` với mã nguyên nhân. Lỗi DB nằm ngoài hợp đồng nghiệp vụ tiếp tục được báo cho caller, không được coi là đã lưu.

Pipeline sinh khóa từ evidence; caller không truyền khóa. Unique constraint và `record_alert_event()` giữ đúng một event khi hai worker cùng ghi khóa. Chạy lại giữ evidence, trạng thái, phân công, phiên bản và lịch sử. `resolved`/`dismissed` là trạng thái xử lý của event, khác với điều kiện đã phục hồi. Cùng khóa không tự mở lại hoặc tạo đợt mới. Chưa bật lịch n8n. Hiếu có thể gọi service qua lớp nội bộ đã kiểm tra quyền ở mốc tương lai; không có endpoint mới.

Minh tiếp tục dùng API CF-003I. List/detail đọc sự kiện, `/actions/` đọc audit và gửi chuyển trạng thái với `request_id` và `expected_version`. Dữ liệu quyền và trạng thái lấy từ `allowed_transitions`/`can_assign`; backend vẫn là nơi kiểm quyền. Chạy `python manage.py test alerts.test_pipeline alerts.test_ingestion alerts.test_api` trên PostgreSQL để kiểm tra dịch vụ và API cùng nhau.
