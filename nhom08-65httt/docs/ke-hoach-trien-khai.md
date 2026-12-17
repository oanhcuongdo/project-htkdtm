# Kế hoạch triển khai CafeFlow Market BI

Đặc tả này là đề xuất để năm thành viên ghép phần việc trên nhánh tích hợp `nhom08-65httt`. Route và schema của luồng ICO ở mục “Đang triển khai” có mã đi kèm. Những hợp đồng nghiệp vụ bên dưới cần Hiếu, Huy và Hiệp chốt trước khi Minh và Trang tích hợp.

## Đề xuất mở rộng CiviCRM ngoài MVP

CafeFlow có thể liên kết kế hoạch thu mua với hồ sơ tổ chức/nhà cung cấp trong CiviCRM. Ở giai đoạn đầu, CiviCRM là nguồn chuẩn cho thông tin đối tác; CafeFlow chỉ tra cứu và lưu tham chiếu tối thiểu, không sao chép thông tin cá nhân, không đưa dữ liệu CRM vào BI và không tự tạo đơn hàng. Đặc tả phạm vi, quyền, API, bảo mật và tiêu chí chấp nhận nằm trong [đề xuất tích hợp CiviCRM](tich-hop-civicrm.md). Đây là thiết kế chưa triển khai, nằm ngoài MVP.

## Cấu trúc và hợp đồng bàn giao

- `src/backend/cafeflow/` giữ cấu hình một tiến trình Django, Wagtail và DRF. App `market` giữ giá, nguồn, collector và màn hình giá. Django template ở `templates/` của app sở hữu màn hình.
- Các app dự kiến là `procurement` cho kế hoạch, kịch bản và quy tắc cảnh báo, `news` cho tin, phân tích và bản tin. API và template gọi cùng dịch vụ nghiệp vụ. Dùng Django session và CSRF cho thao tác ghi từ giao diện.
- `src/database/` giữ SQL kiểm tra và tài liệu view. Migration Django là nguồn triển khai DDL. `src/compose.yaml` hiện có web và PostgreSQL. Superset dùng vai trò PostgreSQL chỉ đọc trên view BI. n8n điều phối tác vụ Python qua endpoint nội bộ đã xác thực, với lịch, khóa chạy chồng và số lần thử lại giới hạn.

## Mô hình dữ liệu

| Lớp | Grain và khóa dự kiến |
| --- | --- |
| Nguồn và raw | `market_source` theo mã. `raw_collection_run` theo một lần chạy, lưu nguồn, URL, mốc thu, HTTP, trạng thái và số đếm. `raw_document` duy nhất theo nguồn, URL và SHA-256. `raw_quality_issue` theo dòng bị loại trong một lần chạy. |
| Giá | `dw_price_series` theo nguồn và mã chuỗi, mang hàng hóa, loại giá, thị trường, hợp đồng, tiền tệ và đơn vị. `dw_price_observation` theo chuỗi, ngày hiệu lực và phiên bản. Tối đa một bản hiện hành cho mỗi ngày/chuỗi. Quan sát truy ngược run và raw. Giá công bố chính xác tới ngày dùng `effective_date`. Nguồn có giờ công bố cần trường thời điểm riêng và khóa theo độ phân giải gốc khi mở rộng. |
| FX | Nguồn, cặp tiền, loại tỷ giá, thời điểm hiệu lực và bản sửa. Lưu riêng mua tiền mặt, mua chuyển khoản, bán và tham chiếu raw. |
| Tin | Một URL chuẩn theo nguồn, một phiên bản theo hash nội dung; giữ ngày đăng có thể rỗng và trích đoạn được phép lưu. Phân tích duy nhất theo phiên bản nội dung, model và prompt. Nhóm các bài trùng sự kiện khi chia tập đánh giá. |
| Thu mua | Kế hoạch theo chủ sở hữu, hàng hóa, kỳ dự kiến, khối lượng kg, ngân sách VND. Kịch bản bất biến theo kế hoạch và phiên bản, lưu ID bản giá/FX đã chọn, snapshot đầu vào, chi phí, chênh lệch và quy tắc làm tròn. |
| Cảnh báo | Rule theo loại và phiên bản. Cảnh báo có khóa duy nhất theo rule, đối tượng và sự kiện kích hoạt. Hành động là bản ghi nối thêm, chứa trạng thái trước/sau, người thao tác, ghi chú và thời điểm; khóa duy nhất theo alert và mã yêu cầu ghi. |
| Bản tin | Kỳ quan sát, snapshot KPI do backend tính, phiên bản model/prompt, trạng thái duyệt; mỗi nhận định tham chiếu chứng cứ có URL và observation/article ID. |
| BI | Ngày, nguồn, thị trường, đơn vị, chủ đề và chuỗi dùng chung. Đề xuất view `bi_prices`, `bi_fx`, `bi_news_topics`, `bi_plan_scenarios`, `bi_alerts`, `bi_collection_runs`. Chọn bản hiện hành, ghép sau khi tổng hợp đúng grain. So giá gần nhất với mốc hợp lệ liền trước trong cùng chuỗi. Tuổi dữ liệu dùng ngày hoặc giờ theo độ phân giải nguồn. |

Nhánh hiện tại dùng tiền tố bảng `raw_` và `dw_` cho luồng ICO. Hiệp và Hiếu chốt thời điểm tách schema vật lý và quyền đọc cùng migration BI.

## API v1

**Đang triển khai.** `GET /api/v1/prices/` đọc bản giá hiện hành, lọc `source`, `series`, `price_type`, phân trang `page` với 25 dòng. Phản hồi DRF gồm `count`, `next`, `previous`, `results`. Mỗi dòng có `id`, `source`, `source_name`, `source_url`, `run_id`, `content_hash`, `series`, `series_name`, `commodity`, `price_type`, `market`, `contract_code`, `currency`, `unit`, `effective_date`, `collected_at`, `value`, `revision`. Ngày dùng ISO 8601, `value` là chuỗi thập phân. Hợp đồng rỗng biểu thị chuỗi không có kỳ hạn. Trang `/` và API giá chỉ đọc trên môi trường demo cục bộ.

| Đề xuất route dưới `/api/v1/` | Hợp đồng |
| --- | --- |
| `GET/POST plans/`, `GET/PATCH plans/{id}/` | Tên, hàng hóa, ngày kế hoạch, `quantity_kg`, `budget_vnd`. Backend lấy chủ sở hữu từ session. Analyst cập nhật kế hoạch theo quyền đối tượng. |
| `GET/POST plans/{id}/scenarios/` | POST `price_observation_id`, `fx_observation_id` khi cần; trả `id`, `revision`, snapshot và `reference_cost_vnd`, `budget_delta_vnd`, `budget_delta_pct`, `over_budget`. Chọn FX có hiệu lực tương ứng và lưu loại tỷ giá. |
| `GET news/`, `GET news/{id}/`, `GET briefs/`, `GET briefs/{id}/` | Lọc tin theo `q`, `source`, `topic`, `published_from`, `published_to`. Tin trả nguồn, ngày đăng, excerpt, chủ đề, trạng thái phân tích và chứng cứ được phép xem. Bản tin trả kỳ, KPI đầu vào, nhận định và `evidence_ids`, kèm tập bằng chứng. |
| `GET alerts/`, `GET alerts/{id}/`, `GET/POST alerts/{id}/actions/` | Chi tiết gồm `priority`, `reason`, `evidence`, `status`, `allowed_transitions`, `assignee`, `version`. POST gồm `status`, `note`, `expected_version`, `request_id`; cập nhật và ghi lịch sử trong một giao dịch. Đề xuất `open → in_progress → resolved`, ghi chú bắt buộc khi xử lý xong. |
| `GET collection-runs/`, `GET collection-runs/{id}/` | Run, HTTP, thời điểm và số đếm; raw và dòng lỗi giới hạn Admin. Endpoint điều phối riêng cho n8n dùng token từ biến môi trường; khóa URL nguồn theo cấu hình. |

API nghiệp vụ đề xuất dùng tiền/khối lượng dưới dạng chuỗi thập phân và thời điểm ISO 8601 có offset. Thành công đọc/sửa trả 200, tạo trả 201. Lỗi đề xuất gồm `code`, `detail`, `fields` khi có lỗi nhập (400), từ chối session/CSRF/quyền (403), đối tượng không thấy (404) và phiên bản đã đổi (409). Kiểm tra CSRF và quyền theo đối tượng ở backend. Mẫu hợp đồng JSON bằng schema và giá trị thật sẽ đi cùng API sau khi các trường được chốt.

## Hợp đồng service quy đổi giá CF-007A

Module `cafeflow.price_conversion` dùng Python chuẩn. App kế hoạch có thể gọi khi đã chọn quan sát.

| `currency` | `unit` | `price_type` | Giá tham chiếu VND/kg |
| --- | --- | --- | --- |
| `VND` | `vnd_per_kg` | `domestic` | Giá gốc |
| `USD` | `usd_per_tonne` | `futures_republished` | Giá × tỷ giá VND/USD ÷ 1.000 kg/tấn |
| `USD` | `usd_cent_per_lb` | `indicator` | Giá × 0,01 USD/cent × tỷ giá VND/USD ÷ 0,45359237 kg/lb |

`usd_cent_per_lb` là mã đang dùng trong collector ICO. `vnd_per_kg` và `usd_per_tonne` là mã đầu vào của service cho hai loại giá chưa có collector trên nhánh nhóm. Hiệp và Hiếu cần thống nhất mapping trước khi ghi dữ liệu mới. Kết quả từ giá chỉ báo ICO vẫn là giá tham chiếu từ chỉ báo ICO.

- `convert_price_to_vnd_per_kg(price, *, currency, unit, price_type, fx_vnd_per_usd=None)` trả `Decimal` VND/kg. Với USD, tham số FX là số VND cho 1 USD và bắt buộc có. Với giá nội địa, có thể bỏ FX. Nếu truyền FX, service vẫn kiểm tra tính hợp lệ và trả nguyên giá gốc.
- `ico_cents_per_lb_to_usd_per_kg(price)` trả `Decimal` USD/kg. Hai hàm nhận giá và FX dạng `Decimal` hữu hạn, lớn hơn 0. Lớp gọi chuyển chuỗi JSON thành Decimal đã kiểm tra trước khi gọi service.
- Phép tính dùng context riêng 34 chữ số có nghĩa, `ROUND_HALF_EVEN`. Tích trên dữ liệu theo độ chính xác schema hiện tại là chính xác. Giá ICO quy đổi sang VND/kg áp dụng FX trước phép chia cuối để tránh làm tròn trung gian. Service trả giá chưa lượng tử hóa theo số lẻ tiền tệ. Quy tắc làm tròn chi phí và ngân sách thuộc CF-007B.
- `PriceConversionError` kế thừa `ValueError` và có thuộc tính `code`. Mã lỗi gồm `invalid_price`, `invalid_exchange_rate`, `missing_exchange_rate`, `unsupported_currency`, `unsupported_unit`, `unsupported_price_type` và `conversion_out_of_range`. API của Hiếu sẽ ánh xạ mã vào lỗi trường nhập phù hợp.
- Lớp gọi truyền `PriceObservation.value`, `PriceSeries.currency/unit/price_type` và `ExchangeRateObservation.value` của cặp VND/USD đã chọn. Giữ ID quan sát, loại FX, thời điểm hiệu lực và phiên bản trong snapshot kịch bản. Việc chọn quan sát và kiểm tra độ mới thuộc CF-007C. Service chỉ tính giá tham chiếu theo đầu vào đã chọn.

## Hợp đồng tính chi phí và ngân sách CF-007B

Quy tắc làm tròn dưới đây là đề xuất cho phiên bản đầu của R08. Cần thống nhất với Hiếu trước khi tích hợp API và lưu snapshot. Module Python thuần `cafeflow.procurement_cost` có hai hàm:

- `calculate_procurement_cost(quantity_kg=…, budget_vnd=…, reference_price_vnd_per_kg=…)` nhận ba giá trị `Decimal` hữu hạn, lớn hơn 0. Có thể dùng khối lượng thập phân. Ngân sách phải biểu diễn số đồng nguyên, kể cả khi phần thập phân chỉ chứa số 0. Hàm trả ngân sách ở số đồng nguyên.
- `calculate_procurement_cost_from_price(quantity_kg=…, budget_vnd=…, price=…, currency=…, unit=…, price_type=…, fx_vnd_per_usd=…)` gọi CF-007A rồi tính chi phí. Lỗi `PriceConversionError` và mã lỗi CF-007A được giữ nguyên.

Hai hàm trả dataclass bất biến `ProcurementCost` gồm `quantity_kg`, `reference_price_vnd_per_kg`, `budget_vnd`, `reference_cost_vnd`, `budget_delta_vnd`, `budget_delta_pct` dạng Decimal và `over_budget` dạng bool. Context tiền riêng dùng 34 chữ số có nghĩa. Phép nhân dùng đủ precision để giữ tích trước khi làm tròn. Chi phí là khối lượng nhân giá tham chiếu, làm tròn tới 1 đồng bằng `ROUND_HALF_UP`. Chênh lệch là chi phí đã làm tròn trừ ngân sách, rồi chia ngân sách và nhân 100 để tính tỷ lệ. Tỷ lệ giữ chữ số đệm khi chia và làm tròn tới hai chữ số thập phân bằng `ROUND_HALF_UP`.

`budget_delta_vnd` dương, bằng 0 hoặc âm tương ứng với vượt, bằng hoặc dưới ngân sách. `over_budget` chỉ đúng khi chênh lệch tiền dương, kể cả khi tỷ lệ hiển thị là `0.00`%. Chênh lệch âm biểu thị chi phí tham chiếu thấp hơn ngân sách.

`ProcurementCostError` có `code` và `field` để API ánh xạ lỗi. Các mã gồm `invalid_quantity_kg`, `invalid_budget_vnd`, `invalid_reference_price`, `fractional_budget_vnd` và `calculation_out_of_range`. API kiểm tra kiểu nhập và serialize Decimal dưới dạng chuỗi, với chi phí và chênh lệch tiền tính theo đồng nguyên, tỷ lệ giữ hai số lẻ. Snapshot giữ giá quy đổi trước làm tròn, ID/phiên bản quan sát, FX và kết quả. Chọn quan sát thuộc CF-007C, lưu snapshot thuộc CF-007D và sử dụng cờ cho cảnh báo thuộc CF-008B.

## Hợp đồng chọn quan sát CF-007C

`cafeflow.procurement_inputs.prepare_procurement_inputs(...)` nhận `quantity_kg`, `budget_vnd` và `reference_at` có múi giờ. Truyền `price_observation_id` để chọn bản cụ thể, hoặc `price_series_id` để lấy giá hợp lệ gần nhất theo ngày hiệu lực Việt Nam. Có thể truyền cả hai để kiểm tra giá thuộc đúng chuỗi. Mọi lựa chọn cho kịch bản mới yêu cầu bản hiện hành, giá hữu hạn dương, run ghi nhận thành công và cùng nguồn. Schema chưa có `quality_status` trên observation. Dòng bị cách ly nằm ở bảng lỗi riêng. Snapshot đã lưu thuộc luồng đọc lịch sử CF-007D.

- Giá USD cần `fx_observation_id` chỉ định hoặc `fx_rate_type` để tự chọn. Phạm vi hiện tại là Vietcombank, VND cho 1 USD. Ba loại `cash_buy`, `transfer_buy`, `sell` được giữ riêng. Nếu truyền cả ID và loại thì phải khớp. Giá nội địa không nhận FX.
- Với giá cùng ngày Việt Nam, FX phải có hiệu lực không muộn hơn `reference_at`. Với giá lịch sử, FX phải có hiệu lực trước 00:00 Việt Nam của ngày kế tiếp ngày giá. Quy tắc dùng ngày hiệu lực và phiên bản hiện hành tại lúc truy vấn. Ngày giá không được gán giờ giao dịch. Mốc thu thập không dùng để thay thế ngày hiệu lực.
- Tuổi giá là số ngày lịch Việt Nam từ ngày giá tới ngày tham chiếu. `fx_freshness.age` là khoảng thời gian từ `fx.effective_at` tới `fx_reference_at`. Nếu cần hiển thị tuổi FX tại thời điểm lập kịch bản, bên gọi tính riêng `reference_at - fx.effective_at`. Với giá lịch sử, hai mốc này khác nhau. Bên gọi có thể cấu hình `max_price_age_days` và `max_fx_age` (timedelta) không âm. Service trả `threshold_unconfigured`, `within_threshold` hoặc `stale` theo các mốc lựa chọn. Dữ liệu cũ vẫn được trả kèm trạng thái để API áp dụng chính sách sau khi chốt.
- Kết quả bất biến có `price`, `fx`, mốc tham chiếu, trạng thái độ mới và `cost` từ CF-007A/B. Dữ liệu truy vết gồm ID quan sát, ID và metadata chuỗi, nguồn/URL, giờ bắt đầu của run tạo bản ghi, giờ thu thập, raw ID/hash và revision. Giờ bắt đầu ở đây là của run gắn với bản ghi. Một lần kiểm tra nguồn mới thất bại không làm mất hiệu lực của bản trước.
- `ProcurementInputError` có `code` và `field`. Mã `price_*` và `fx_*` phân biệt thiếu lựa chọn, không tìm thấy, bản đã thay thế, dữ liệu sai, sai chuỗi/cặp/loại và vượt mốc hiệu lực. Mã đầu vào gồm `invalid_observation_selector`, `invalid_reference_at`, `invalid_freshness_threshold` và `unsupported_fx_rate_type`. Lỗi CF-007A/B giữ nguyên. Hiếu chốt mã HTTP, quyền và định dạng ngày/Decimal/khoảng thời gian trước khi nối API. Hiệp bàn giao FX lịch sử và chốt ngưỡng độ mới với Huy.

Đối chiếu SQL/API ngày 29/11/2026 cho thấy bộ dữ liệu hiện có chưa đủ cặp ICO/FX thật để tính chi phí lịch sử. Giá ICO Robustas mới nhất có hiệu lực ngày 26/11, trong khi ba bản FX USD Vietcombank hiện có cùng hiệu lực lúc 13:18:45 ngày 29/11 (UTC+7). Trong chế độ lịch sử, service trả `fx_not_found` khi tự chọn và `fx_after_reference` khi chỉ định ID FX sau mốc.

### Chế độ lập kịch bản CF-007C.1

Tham số `selection_mode` nhận `historical_reference` (mặc định, giữ chính sách trên) hoặc `current_planning`. Chế độ không hỗ trợ trả mã `unsupported_selection_mode` tại trường `selection_mode`. Thiếu FX lịch sử vẫn trả lỗi theo CF-007C. Bên gọi phải chọn `current_planning` tường minh.

Trong `current_planning`, `reference_at` là thời điểm lập kịch bản có múi giờ. Ngày giá phải không sau ngày lập tại Việt Nam. `fx_reference_at` bằng `reference_at` và FX được phép có hiệu lực đúng mốc đó hoặc trước đó. FX có thể muộn hơn ngày giá gốc. Kết quả là chi phí tham chiếu để lập kế hoạch hiện tại. Quy tắc chọn theo ID, loại FX, bản hiện hành, run và nguồn giữ nguyên.

Ca kiểm chứng lúc 15:41:01 ngày 29/11/2026 (UTC+7) dùng giá ICO Robustas thật ID `205` (140,2700 US cents/lb ngày 26/11) và FX bán USD Vietcombank thật ID `52` (26.030 VND/USD lúc 13:18:45 ngày 29/11). Khối lượng 1.000 kg và ngân sách 85.000.000 VND là đầu vào giả định. Chi phí tham chiếu để lập kế hoạch là 80.495.801 VND, chênh lệch −4.504.199 VND (−5,30%), `over_budget=False`. Chế độ lịch sử vẫn từ chối FX này.

Giao diện CF-002C.1 và snapshot CF-007D cần dùng `selection_mode`, `reference_at`, `price.effective_date`, `fx.effective_at`, `fx_reference_at`, `price_freshness` và `fx_freshness` cùng giá, FX, kết quả và truy vết. Các trường mới là `fx_age_at_reference` (tuổi FX khi lập kịch bản), `fx_effective_date` (ngày FX tại Việt Nam) và `fx_price_date_delta_days` (ngày FX trừ ngày giá, có dấu). Trường lệch ngày cho biết hai nguồn cùng ngày, FX sớm hơn hay muộn hơn ngày giá. Các trường FX là `None` với giá nội địa. `fx_freshness` tiếp tục áp dụng ngưỡng vào tuổi tại mốc chọn FX. Trong chế độ hiện tại, tuổi đó bằng `fx_age_at_reference`. Khi thiếu ngưỡng, trạng thái vẫn là `threshold_unconfigured`.

### Hợp đồng đề xuất CF-008A — Đánh giá ngưỡng giá thị trường (R09)

- `cafeflow.price_alerts` nhận `PriceThresholdRule` gồm mã quy tắc, phiên bản tùy chọn, ID chuỗi, ngưỡng `Decimal`, toán tử, tiền tệ, đơn vị và loại giá. `evaluate_price_threshold()` dùng một quan sát đã chọn và `evaluated_at` có múi giờ. `evaluate_price_threshold_by_id()` đọc đúng ID quan sát được truyền vào và giữ ID đó khi không tìm thấy.
- Đề xuất bốn toán tử `gt`, `gte`, `lt`, `lte`. Giá và ngưỡng phải là `Decimal` hữu hạn, dương, cùng metadata chuẩn của chuỗi. ID chuỗi xác định hàng hóa, thị trường và hợp đồng. So sánh trực tiếp theo đơn vị gốc với toàn bộ độ chính xác của đầu vào. Giá chỉ báo ICO, nội địa và kỳ hạn công bố lại có loại giá riêng. Service không thực hiện quy đổi.
- Quan sát phải hiện hành, thuộc lần thu thành công của cùng nguồn. Ngày hiệu lực không sau ngày đánh giá tại Việt Nam. Nếu có `collected_at`, thời điểm thu không được sau thời điểm đánh giá. Bảng giá chưa có `quality_status`. Dòng bị loại thuộc nhật ký chất lượng và không tham gia đánh giá.
- Kết quả bất biến mang loại `market_price_threshold`, trạng thái `met`, `not_met` hoặc `unavailable`, mã lý do, quy tắc và mốc đánh giá. Hai trạng thái có kết luận kèm giá, ID/revision, metadata chuỗi, URL nguồn, ngày hiệu lực, thời điểm thu và run/raw/hash khi có. `delta` là giá trừ ngưỡng, có dấu, dùng context Decimal 34 chữ số có nghĩa với `ROUND_HALF_EVEN`. Nếu chênh lệch vượt miền số học thì bỏ trống `delta` và giữ kết quả so sánh.
- Mã lỗi phân biệt cấu hình quy tắc, toán tử, ngưỡng hoặc mốc thời gian không hợp lệ; metadata không được hỗ trợ; thiếu hoặc sai ID, bản đã thay thế, sai chuỗi/tiền tệ/đơn vị/loại giá, giá hoặc run không hợp lệ và quan sát tương lai. Khi thiếu hoặc sai dữ liệu, trả `unavailable` cùng mã lý do để bên gọi quyết định xử lý.
- `met` cho biết quan sát đang thỏa ngưỡng. Việc phát hiện vừa vượt ngưỡng cần đối chiếu thêm quan sát hợp lệ liền trước. Huy và Hiếu cần chốt ID/phiên bản quy tắc, toán tử, metadata mở rộng, ánh xạ trạng thái và mã lỗi API, cấu trúc bằng chứng, cửa sổ chọn dữ liệu và khóa chống lặp trước khi lưu sự kiện. Ưu tiên, vòng đời, hành động xử lý và quy tắc ngân sách/độ mới thuộc các mốc sau. R09 vẫn cần nghiệm thu toàn bộ.

### Hợp đồng đề xuất CF-008B — Đánh giá vượt ngân sách thu mua (R09)

- `cafeflow.budget_alerts.evaluate_budget_alert()` nhận `ProcurementInputs` từ CF-007C/C.1 hoặc `ProcurementCost` từ CF-007B do backend tạo, cùng mã và phiên bản quy tắc tùy chọn. Bên gọi có thể chuyển lỗi đã bắt từ CF-007A–C.1 vào hàm để trả `unavailable` với `code` và `field` gốc nếu có. Dùng `None` khi chưa có kết quả. Không truyền số liệu chi phí do client gửi.
- So sánh chi phí và ngân sách theo số đồng nguyên `Decimal` đã tính ở CF-007B. Kết quả là `met/budget_exceeded` nếu cao hơn, `not_met/budget_matched` nếu bằng và `not_met/under_budget` nếu thấp hơn. Mức vượt 1 VND vẫn là `met` khi tỷ lệ hiển thị bằng `0.00`%. Chênh lệch âm biểu thị chi phí tham chiếu dưới ngân sách. CF-008B giữ nguyên phép quy đổi, quy tắc làm tròn, hai chế độ, cách chọn FX và độ mới từ upstream.
- `BudgetAlertResult` bất biến có loại `procurement_budget_exceeded`, trạng thái dùng chung với CF-008A, mã lý do và trường lỗi tùy chọn. `cost` giữ khối lượng, giá quy đổi, ngân sách, chi phí, chênh lệch, tỷ lệ và `over_budget`. Với `ProcurementInputs`, `inputs` giữ chế độ, mốc tham chiếu, ID/revision giá và FX, nguồn, ngày hoặc giờ hiệu lực, run/raw và độ mới. Đầu vào chỉ có `ProcurementCost` kết luận được về ngân sách, với `inputs=None`.
- Mã bổ sung gồm `missing_procurement_cost`, `invalid_procurement_cost` và `inconsistent_procurement_cost`. Mã cuối áp dụng khi ngân sách cộng chênh lệch không khớp chi phí đến từng đồng hoặc cờ `over_budget` sai. Ngân sách sai giữ mã `invalid_budget_vnd` hoặc `fractional_budget_vnd`. Thiếu giá hoặc FX giữ mã gốc, chẳng hạn `price_required`, `missing_exchange_rate`, `fx_not_found` và `fx_after_reference`. Trường hợp thiếu FX lịch sử trả `unavailable`.
- Hiếu và Huy cần chốt mã/phiên bản quy tắc, định danh và phiên bản plan/scenario, yêu cầu bằng chứng của snapshot, ánh xạ lỗi API, quyền và khóa chống lặp trước khi tích hợp lưu sự kiện. Hiện kết quả là một lần đánh giá trong bộ nhớ. R08 và R09 vẫn cần nghiệm thu toàn bộ.

### Hợp đồng đề xuất CF-008C — Độ mới và dữ liệu thiếu (R09)

- `cafeflow.data_quality_alerts.evaluate_data_quality(rule, evaluated_at=…)` đánh giá một luồng ở mốc có múi giờ. `DataQualityRule` chọn `stale` hoặc `missing`, nguồn và loại dữ liệu. Giá cần mã chuỗi của ICO/Giacaphe, FX Vietcombank cần ngoại tệ và loại giao dịch, tin dùng nguồn RSS Giacaphe. Mã và phiên bản rule là tùy chọn do bên gọi cấp.
- Dùng phép tính tuổi chung với Tổng quan và thu mua. Giá theo ngày dùng chênh lệch ngày lịch tại Việt Nam, ngưỡng là số nguyên ngày không âm. FX theo `effective_at`, tin theo `published_at`, ngưỡng là `timedelta` không âm, so sánh chính xác theo UTC. Tách `collected_at` khỏi mốc hiệu lực. Giá/FX dùng bản hiện hành, hữu hạn, dương, run thành công cùng nguồn. Đánh giá lịch sử loại quan sát có hiệu lực trong tương lai, mốc thu sau thời điểm đánh giá, hoặc run bắt đầu hay kết thúc sau thời điểm đó. Tin `valid` hoặc `partial` cần có ngày giờ đăng. Schema chưa lưu lịch sử các bản tin hoặc liên kết trực tiếp tin với run/raw, nên không thể dựng lại toàn bộ trạng thái quá khứ.
- Đề xuất `met/stale` chỉ khi tuổi lớn hơn ngưỡng. Bằng ngưỡng trả `not_met/within_threshold`. Chưa đặt ngưỡng trả `unavailable/threshold_unconfigured`, kèm lý do nếu không có bản ghi hoặc không có bản hợp lệ. Trường hợp nguồn chưa sẵn sàng, lỗi truy vấn hoặc dữ liệu tương lai giữ mã riêng. Ngưỡng sai kiểu hoặc miền giá trị trả `invalid_threshold`. Ngưỡng dùng để đối chiếu chỉ là giả định, chưa thống nhất ngưỡng vận hành hoặc lịch ngày nghỉ mặc định cho nguồn nào.
- `missing` trả `not_met/observation_available` nếu vẫn có quan sát hợp lệ, dù dữ liệu cũ hoặc lần thu mới nhất thất bại. Chỉ trả `met/no_observation` hoặc `met/no_valid_observation` khi đã tới `expected_at` có múi giờ và truy vấn xác nhận thiếu bản dùng được. Đây là kỳ vọng luồng có ít nhất một bản hợp lệ. Kỳ vọng về một phiên/ngày công bố cụ thể cần hợp đồng riêng. Chưa cấu hình hoặc chưa tới mốc trả `expectation_unconfigured` hoặc `expectation_not_due` và giữ nguyên lý do về dữ liệu. Kỳ vọng không hợp lệ trả `invalid_expectation`.
- Nguồn chưa tích hợp, chưa có cấu hình, query lỗi hoặc chỉ thấy bản ở tương lai trả `unavailable` với `source_not_integrated`, `source_unconfigured`, `query_failed` hoặc `future_observation`. Lỗi quy tắc trả `unsupported_rule`, `invalid_target` hoặc `invalid_evaluation_time`.
- Kết quả bất biến giữ loại điều kiện, giá trị tuổi/ngưỡng và đơn vị, source/selector, ID/revision, hiệu lực, thời điểm thu, URL, run/raw/hash nếu có. Run mới nhất theo ID được ghi riêng đến mốc đánh giá và tách RSS với collector giá Giacaphe. Trong môi trường kiểm chứng này, giá Giacaphe và `NewsArticle` mới kiểm thử bằng fixture. Service chỉ đọc, chưa tạo hoặc lưu sự kiện cảnh báo, và không trả raw payload hoặc lỗi nội bộ. Hiệp cần chốt lịch công bố và thời gian kỳ vọng từng nguồn, Hiếu chốt cấu hình/ngưỡng và định danh rule, Trang đối chiếu tuổi dữ liệu và bộ lọc với BI. Chống lặp và nghiệm thu R09 thuộc các mốc sau.

## Giao diện kế hoạch và lịch sử CF-007D–H

- Mở **Kế hoạch thu mua** từ sidebar hoặc `/procurement/plans/`. Analyst thấy kế hoạch của mình, Admin có thể xem và chỉnh sửa các kế hoạch theo phạm vi API. Danh sách, chi tiết và lịch sử dùng quyền phía máy chủ. `/procurement/` vẫn là trang tính tham chiếu nhanh.
- Tạo hoặc sửa kế hoạch với mã hàng hóa của chuỗi giá. Khối lượng cho phép đến ba số lẻ, ngân sách là đồng nguyên. Khi sửa, nếu phiên bản đã thay đổi thì form trả 409 và giữ dữ liệu nhập; mở lại kế hoạch để đối chiếu phiên bản mới trước khi lưu.
- Chọn **Lập kịch bản**, chọn chế độ, chuỗi giá và tỷ giá nếu giá bằng USD. Nhập ID giá/FX khi cần chỉ định quan sát. Giá VND không dùng FX. Nút **Tính và lưu kịch bản** gọi `procurement.services.create_scenario()` với dữ liệu kế hoạch đã lưu. Ngày lịch sử nhập theo giờ Việt Nam. Khi lưu thành công, trang chuyển tới chi tiết bản ghi trong lịch sử.
- Trang lịch sử đọc nguyên snapshot, gồm phiên bản kế hoạch, ngày tham chiếu, ID/revision giá và FX, chi phí, ngân sách, chênh lệch và tỷ lệ. Sửa kế hoạch hoặc cập nhật quan sát không tính lại bản ghi cũ. Refresh trang chi tiết chỉ đọc; một lần gửi POST lưu mới tạo revision mới theo hợp đồng của Hiếu.
- Luồng kiểm thử dùng fixture trên PostgreSQL test riêng. Ca tham chiếu 1.000 kg và ngân sách 85.000.000 VND là giả định; số liệu giá/FX thực chỉ đối chiếu bằng đọc trên CSDL thị trường. Tích hợp lưu kịch bản không phát sinh giao dịch thu mua.

## Thứ tự chạy thử và tiêu chí nghiệm thu

| Bước | Chủ trì và mã R | Minh chứng cần có |
| --- | --- | --- |
| 1. Kiểm tra nguồn và luồng ICO | Hiệp R01–R05, Hiếu hỗ trợ R15 | Đối chiếu hồ sơ nguồn, PDF, đơn vị và ngày thật. Chạy collector, kiểm tra raw, log, giá hiện hành, nạp lặp, API và template. Chốt điều khoản và yêu cầu feed sàn với giảng viên. |
| 2. Mở rộng ETL và BI, song song thiết lập quyền | Hiệp R02–R06; Hiếu R07/R14–R16 | Giacaphe tách nội địa/kỳ hạn công bố lại, FX XML, tin có quyền lưu. Cách ly lỗi, 20 mẫu đối chiếu, truy vết, view và tài khoản chỉ đọc. Hai vai trò Admin/Analyst, ca sai quyền, n8n có ít nhất 7 ngày log, Compose đủ 4 dịch vụ và kiểm tra giữ volume. |
| 3. Kịch bản thu mua và cảnh báo | Huy R08–R09; Hiếu API; Minh chuẩn bị R13 | Đối chiếu Q × VND/kg, chi phí trừ ngân sách và snapshot. Chốt loại FX, độ mới, ngưỡng và cách làm tròn. Chạy các ca vượt/không vượt, cùng sự kiện chạy lại, lưu hành động và phát hiện cập nhật đồng thời. |
| 4. Web tin, AI và dashboard | Huy R10/R12; Trang R11; Minh R13 | Minh lọc tin, mở nguồn và lưu hành động qua API. Huy chốt LLM/model, quyền gửi dữ liệu, taxonomy và rubric; kiểm tra JSON, trích dẫn trong văn bản, nguồn, ngày có thể rỗng. Bản tin dùng KPI tính sẵn và evidence ID. Chia 20 tin phát triển và 40 tin kiểm thử, đo kết quả thật, kiểm tra 20 tình huống bản tin. Trang dựng 3 dashboard, tối thiểu 10 bảng/biểu đồ, đối chiếu 3 KPI và xuất cấu hình. |
| 5. Tích hợp | Huy R17; Hiếu R16; cả nhóm | Ba luồng đầu cuối, ít nhất một dùng giá thật. Chạy ca nguồn lỗi, sai quyền, nạp lặp, cảnh báo chống trùng, lưu kế hoạch/hành động và đọc lại. Lưu log, truy vấn, README, workflow/dashboard xuất và danh mục lỗi mở. |

Chatbot, dự báo, MCP và thông báo ra ngoài được xếp sau các mốc trên. Bảng này giữ các mã R ở trạng thái chưa nghiệm thu.
