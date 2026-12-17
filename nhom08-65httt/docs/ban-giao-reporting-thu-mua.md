# Bàn giao reporting view Thu mua cho Hiệp và Trang

## Phạm vi bàn giao

| Mã | View | Mỗi dòng đại diện cho |
| --- | --- | --- |
| KH01–KH02 | `reporting.v_procurement_plan_summary` | Một kế hoạch thu mua. |
| KH03 | `reporting.v_procurement_alerts` | Một sự kiện cảnh báo vượt ngân sách thu mua. |

SQL nằm trong [migration Thu mua](../src/backend/procurement/migrations/0004_procurement_reporting.sql). Hai view phục vụ dashboard **Kế hoạch thu mua – KH01–KH03**. Đặc tả cũ gọi Thu mua là Dashboard 2, còn đây là dashboard thứ ba được bàn giao sau Thị trường và Chất lượng dữ liệu. [Đặc tả KH01–KH03](dac-ta-dashboard.md#4-dashboard-2--kế-hoạch-thu-mua)

### Quy tắc dữ liệu đã dùng

- Chọn snapshot có `revision` lớn nhất **trong phiên bản hiện tại của kế hoạch**. Kế hoạch mới hoặc vừa sửa và chưa lưu snapshot có trạng thái `no_current_snapshot`. Vẫn giữ dòng kế hoạch, giữ ngân sách/khối lượng hiện hành ở các cột `planned_*`, và trả `NULL` cho toàn bộ số liệu từ snapshot. Nếu snapshot dùng schema ngoài v1.0, ghi `unsupported_snapshot_schema` và để trống phần số liệu. Chart so sánh chi phí lọc `snapshot_status = 'ready'`.
- Chi phí, ngân sách so sánh, khối lượng, quan sát giá và FX lấy từ cùng một snapshot v1.0. SQL chuyển kiểu cho Superset và giữ số đã tính, phiên bản quan sát, ngày hiệu lực và trạng thái độ mới đã lưu. Dấu của `budget_delta_vnd` là **chi phí trừ ngân sách**. Số dương là vượt ngân sách. Giá VND/kg có cột FX rỗng.
- Dùng nguồn và đơn vị có trong snapshot. ICO Robustas là giá chỉ báo USD cent/lb khi chuỗi mang đơn vị `usd_cent_per_lb`. Giá nội địa VND/kg giữ nguyên. FX USD của VCB tính theo VND cho 1 USD và ghi đúng loại `cash_buy`, `transfer_buy` hoặc `sell`. Ngày giá là `DATE`, giờ hiệu lực FX là `timestamptz`. Khi hiển thị hoặc lọc theo ngày, dùng `Asia/Ho_Chi_Minh`. Nếu ngày giá và FX lệch, hiển thị lệch theo snapshot, giữ nguyên quy tắc chọn dữ liệu của backend.
- KH03 giữ cảnh báo thuộc các snapshot lịch sử, kể cả khi kế hoạch đã thay đổi. Lấy trạng thái thật của event và assignee hiện tại. Biểu đồ dùng `COUNT(alert_id)` theo trạng thái. Nếu cần theo dõi riêng phiên bản đang xem, lọc theo `snapshot_id`. Tránh nối dữ liệu event thô vào KH01–KH02 trước khi tổng hợp theo kế hoạch.

## Danh sách cột

### KH01–KH02 · v_procurement_plan_summary

| Nhóm | Cột và kiểu PostgreSQL | Ý nghĩa / giá trị trống |
| --- | --- | --- |
| Kế hoạch | `plan_id`, `plan_owner_id`, `plan_version` (`bigint`); `plan_name`, `commodity` (`varchar`); `planned_for` (`date`); `plan_created_at` (`timestamptz`) | Mã, tên, chủ sở hữu nội bộ, phiên bản hiện tại, ngày dự kiến mua và giờ tạo. |
| Giá trị hiện hành | `planned_quantity_kg`, `planned_budget_vnd` (`numeric`) | Khối lượng kg và ngân sách VND của kế hoạch, có cả khi chưa có snapshot. |
| Kịch bản | `snapshot_id`, `snapshot_revision` (`bigint`); `snapshot_created_at`, `reference_at` (`timestamptz`); `snapshot_schema_version`, `snapshot_status`, `selection_mode` (`text`) | Định danh, phiên bản, mốc tham chiếu. `snapshot_status` luôn có giá trị. `reference_at` và `selection_mode` chỉ đọc từ snapshot được hỗ trợ. |
| KH01, KH02 | `quantity_kg`, `budget_vnd`, `reference_price_vnd_per_kg`, `reference_cost_vnd`, `budget_delta_vnd`, `budget_delta_pct` (`numeric`); `over_budget` (`boolean`) | Khối lượng kg, giá VND/kg, số tiền VND và tỷ lệ theo điểm phần trăm. Ví dụ `5.30` là `5,30%`. Rỗng khi chưa có snapshot sử dụng được. |
| Truy vết giá | `price_observation_id` (`bigint`); `price_revision` (`integer`); `price_series_code`, `price_type`, `price_source_code`, `price_currency`, `price_unit`, `price_freshness_status` (`text`); `price_value` (`numeric`); `price_effective_date` (`date`) | Quan sát giá gốc, đơn vị gốc, ngày hiệu lực và trạng thái độ mới tại lúc lưu snapshot. |
| Truy vết FX | `fx_observation_id` (`bigint`); `fx_revision`, `fx_price_date_delta_days` (`integer`); `fx_source_code`, `fx_currency_code`, `fx_rate_type`, `fx_freshness_status` (`text`); `fx_vnd_per_currency_unit` (`numeric`); `fx_effective_at` (`timestamptz`); `fx_effective_date_ict` (`date`) | Quan sát FX gốc, tỷ giá VND cho 1 đơn vị ngoại tệ, thời điểm và ngày hiệu lực ICT. Độ lệch là ngày FX trừ ngày giá. Rỗng khi giá gốc là VND. |

### KH03 · v_procurement_alerts

| Cột | Kiểu PostgreSQL | Ý nghĩa |
| --- | --- | --- |
| `alert_id`, `plan_id`, `snapshot_id`, `snapshot_revision`, `snapshot_plan_version` | `bigint` | Truy sự kiện về đúng kế hoạch và snapshot đã kích hoạt cảnh báo. |
| `rule_version`, `alert_type`, `priority`, `status` | `varchar` | Phiên bản rule, loại cảnh báo, priority và trạng thái hiện tại. |
| `alert_created_at`, `alert_updated_at` | `timestamptz` | Thời điểm tạo và cập nhật event. |
| `assignee_id` | `bigint`, nullable | Người phụ trách hiện tại. Rỗng khi chưa giao hoặc đã bỏ giao. |

## Triển khai và cấp quyền Superset

1. Từ `nhom08-65httt/src`, dùng cùng Compose project và `.env` đang triển khai:

   ```sh
   docker compose up -d --build db web
   docker compose exec -T web python manage.py migrate --check
   docker compose exec -T web python manage.py test procurement.test_reporting --noinput
   ```

   Web áp dụng migration khi khởi động. Có thể xem hai view bằng `\dv reporting.v_procurement*` trong `psql`. SQL được đóng gói cùng backend, vì vậy chạy migration là đủ.

2. Hai view mới chỉ dành cho vai trò BI Thu mua riêng. Cấu hình datasource dùng chung vẫn chỉ cấp tám view thị trường/chất lượng đã duyệt. Dùng tài khoản kết nối PostgreSQL mới, chỉ đọc, riêng với tài khoản BI chung. Sau khi nhóm xác nhận ai được xem **toàn bộ** kế hoạch và cảnh báo Thu mua, DBA có thể tạo một nhóm quyền riêng rồi gán cho login đó:

   ```sql
   CREATE ROLE cafeflow_procurement_reader NOLOGIN;
   GRANT USAGE ON SCHEMA reporting TO cafeflow_procurement_reader;
   GRANT SELECT ON reporting.v_procurement_plan_summary, reporting.v_procurement_alerts
       TO cafeflow_procurement_reader;
   ```

   Nếu nhóm quyền đã có, chạy lại hai lệnh `GRANT`. Login phải nhận quyền từ nhóm này và dùng kết nối PostgreSQL chỉ đọc trong Superset. Kiểm tra login mới đọc được hai view và bị từ chối khi đọc bảng gốc. Giới hạn quyền datasource, dataset và dashboard vào người được duyệt. Cột ID chỉ hỗ trợ bộ lọc. Superset dùng một login chung mỗi kết nối, nên các view này không triển khai quyền theo chủ sở hữu của Django. Nếu cần mở cho Analyst theo từng người, phải bổ sung và kiểm thử cơ chế lọc quyền theo dòng trước khi cấp.

3. Hiệp tạo hai dataset từ schema `reporting` và gửi Trang tên dataset. KH01 nhóm theo `plan_id`, hiển thị `plan_name`, dùng `reference_cost_vnd` và `budget_vnd`. KH02 lọc `over_budget = true`, hiện `budget_delta_vnd` và mã quan sát. KH03 dùng `COUNT(alert_id)` theo `status` và lọc theo ngày tạo, mức ưu tiên hoặc assignee nếu người xem được phép. Dùng dữ liệu mẫu ở môi trường riêng khi chưa duyệt truy cập dữ liệu thật.

## Phần Hiệp xác nhận tiếp

- Dùng [SQL đối chiếu giá/FX](../src/database/doi-chieu-20-mau-gia-fx.sql) và [hồ sơ VCB](provenance-vcb-mau-cu.md) để chọn một snapshot giá USD kèm VCB và một snapshot giá VND nếu nguồn đã duyệt. Đối chiếu observation ID, revision, mã nguồn, ngày/giờ hiệu lực và đơn vị với nguồn lưu. Ghi rõ trường hợp mẫu VCB cũ chỉ có biên bản và thiếu raw gốc. Không dùng giá minh họa làm minh chứng nguồn.
- Khi nghiệm thu, so sánh `reference_cost_vnd`, `budget_vnd`, `budget_delta_vnd` và `over_budget` ở API snapshot với hai dataset. Chụp KH01–KH03 và xác nhận cùng Trang phạm vi quyền được cấp. Gửi lại tên datasource/dataset và danh sách mẫu đã đối chiếu.

## Kiểm thử kỹ thuật

Bộ kiểm thử [reporting Thu mua](../src/backend/procurement/test_reporting.py) dùng dữ liệu mẫu, kiểm tra chọn đúng snapshot, giữ số liệu đã lưu khi giá thị trường thay đổi, trạng thái thiếu snapshot, FX rỗng khi giá VND, đếm cảnh báo theo event và quyền mặc định. Kết quả trên PostgreSQL 17 cô lập: **506/506 test backend đạt**, gồm **5/5 ca reporting Thu mua**. Migration `0004` đã được áp dụng, rollback và áp dụng lại. `makemigrations --check --dry-run` không phát hiện thay đổi. Vai trò BI chung thử nghiệm bị từ chối đọc hai view. Sau khi cấp quyền riêng, vai trò Thu mua đọc được cả hai view và không có quyền cập nhật view hay đọc trực tiếp bảng kế hoạch và tài khoản. Các ca dùng dữ liệu mẫu, chờ Hiệp đối chiếu giá/FX thật trước khi đưa vào báo cáo nghiệm thu.

Kiểm tra cục bộ ngày 14/12/2026: migration đã tạo đủ hai view trên stack CafeFlow. Luồng thử dùng quan sát ICO Robustas ID 135 (10/12, 135,76 US cents/lb) và VCB USD bán ID 52 (14/12 lúc 16:22:03 ICT, 26.180 VND/USD). Kế hoạch thử 1.000 kg có chi phí tham chiếu 78.356.627 VND trên cả snapshot và KH01–KH02. Với ngân sách thử đặt thấp để kích hoạt rule, KH03 trả đúng một cảnh báo `open`. Kế hoạch, snapshot, rule và cảnh báo thử đã rollback. Lượt này kiểm chứng tích hợp bằng dữ liệu đã lưu trên máy, phần đối chiếu raw và cấu hình Superset vẫn do Hiệp thực hiện.
