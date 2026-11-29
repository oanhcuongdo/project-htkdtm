
# Dataset BI cho ba dashboard Superset

Migration `g1a2b3c4d5e6` tạo ba dataset view để Superset dùng trực tiếp. Mỗi view
giữ grain độc lập, vì vậy không nối Fact tiền với Fact học tập ở mức dòng.
Trong D3, dữ liệu học/enrollment và impression/model nằm ở hai view khác nhau;
không cộng enrollment/quiz sau khi join với nhiều model vì sẽ nhân đôi.

| Dashboard | Dataset view | KPI có nguồn hiện tại | KPI chưa có nguồn |
|---|---|---|---|
| D1 — Dataset & Nguồn cung | `analytics.v_bi_d1_dataset_supply` | Khóa hiện hành/đã duyệt distinct theo course key, source, offer, category; batch lỗi. | Skill coverage và missing-field rate trả `NULL` cùng trạng thái “chưa đủ dữ liệu” vì schema hiện chưa lưu course-skill bridge hay snapshot metadata completeness. |
| D2 — Kinh doanh & Vận hành | `analytics.v_bi_d2_business_operations` | Dòng thanh toán hợp lệ; tiền ròng theo currency/environment (payment dương + refund âm). | Conversion view→purchase cohort 7 ngày trả `NULL`/“chưa đủ dữ liệu”: chưa có view event và OLTP chưa có refund ledger/environment provenance đầy đủ. |
| D3 — Đào tạo & AI | `analytics.v_bi_d3_learning_ai` | Enrollment, completion cohort 30 ngày chỉ trên cohort đã đủ 30 ngày, quiz trung bình có trọng số, recommendation CTR theo model. | `NDCG@5` trả `NULL`/“chưa đủ dữ liệu” vì chưa có ground-truth evaluation registry/FactModelEvaluation. |

## Bộ lọc chung

Tạo native filters trên các cột cùng tên trong từng dataset: `calendar_date`,
`course_key`, `category_key`, `source_name`, và `model_key`/`model_name`.
Dataset D1 lấy ngày snapshot từ `dim_course.effective_from`; D2 và D3 dùng ngày
Fact. Filter model chỉ có ý nghĩa ở D3. Category được lấy từ category primary
để một khóa không nhân đôi KPI. D2 bắt buộc lọc `environment='SANDBOX'` cho
KPI thu ròng demo; không cộng chéo currency.

## Đối chiếu và Superset MCP

Chạy `analytics/reconciliation_queries.sql` sau migration. Query trả 11 dòng
KPI, gồm đối chiếu nguồn và dataset view, chênh lệch, và trạng thái
`MATCHED`/`MISMATCH`/`UNAVAILABLE_AS_EXPECTED`. Các KPI thiếu nguồn được kiểm
tra cả hai phía cùng null thay vì quy thành 0.

Biên bản Superset MCP nằm tại `analytics/dashboards/mcp-experiment.md`. Nếu
Superset/MCP chưa kết nối, dùng biên bản để ghi rõ lần thử không thực hiện
được; không coi dashboard spec là chart đã tạo trong Superset.

## Hiển thị số liệu thiếu

Chart tỷ lệ dùng `CASE`/`NULLIF` và cột status tương ứng. Superset nên cấu hình
NULL thành nhãn “chưa đủ dữ liệu”; không thay NULL bằng 0 cho coverage,
conversion, CTR hoặc NDCG vì mẫu số/nguồn có thể chưa tồn tại. Count bằng 0 có
thể hiển thị 0 khi metric là số dòng thực.

Các view cung cấp dataset/query layer, không tự tạo dashboard object trong
Superset metadata database. Sau khi migration chạy, đăng ký từng view thành
dataset read-only rồi tạo chart/dashboard theo mapping trên. Đánh dấu mục KPI
thiếu nguồn là unavailable, không nhập số minh họa thành kết quả thật.
=======
# Apache Superset và ba dashboard BI SmartEdu

## Triển khai

1. Tạo `src/.env` từ `.env.example`, thay tất cả `CHANGE_ME_*` bằng giá trị riêng.
   Không commit `.env`, mật khẩu PostgreSQL, Superset secret key, hoặc dữ liệu trong
   volume `superset_home`.
2. Từ `nhom07-65httt/src/`, khởi động PostgreSQL và các service cần thiết, sau đó chạy:

   ```powershell
   docker compose --profile tools run --rm migrate
   docker compose --profile bi up -d --build superset
   ```

3. Mở `http://localhost:8088`, đăng nhập bằng `SUPERSET_ADMIN_USER` và
   `SUPERSET_ADMIN_PASSWORD`. Bootstrap tự tạo database `Analytics`, các dataset,
   charts và dashboards. Khi container khởi động lại, import dùng UUID ổn định để
   cập nhật thay vì tạo dashboard trùng.

`analytics-grants` chỉ có thông tin đăng nhập quản trị PostgreSQL để tạo/cấp quyền
cho `analytics_ro`; container Superset không nhận `DB_PASSWORD`. `analytics_ro` là
role `NOSUPERUSER`, `NOCREATEDB`, `NOCREATEROLE`, `NOBYPASSRLS`, bật
`default_transaction_read_only`, và chỉ được `CONNECT`, `USAGE` schema `analytics`,
`SELECT` các bảng/view trong schema đó. Các thao tác ghi, CTAS, CVAS và tải CSV bị
tắt trong cấu hình database Superset.

Compose bind cổng giao diện vào `127.0.0.1`; đặt `SUPERSET_HOST_PORT` để đổi cổng
máy host. Volume `superset_home` chỉ lưu metadata Superset và không được đưa vào Git.

## D1 — Dataset & Nguồn cung

- **Khóa đã duyệt:** đếm khóa hiện hành distinct theo `course_natural_key`.
- **Độ phủ kỹ năng:** tỷ lệ khóa đã duyệt có ít nhất một kỹ năng được xác minh trong
  `bridge_course_skill`. Chỉ mapping `is_verified = TRUE` được tính.
- **Trường thiếu:** trung bình tỷ lệ thiếu trong năm trường description, provider,
  level, language và skill mapping của khóa đã duyệt.
- **Batch lỗi:** batch có trạng thái `failed` hoặc có dòng bị từ chối.

## D2 — Kinh doanh & Vận hành

- **Giao dịch thanh toán:** đếm các dòng `PAYMENT` trong `fact_cash_transaction`.
  Star Schema hiện không có `order_id` hay trạng thái settlement riêng, vì vậy số
  này được ghi nhãn là giao dịch thanh toán, không giả định là số đơn unique.
- **Thu ròng:** tổng `signed_amount_minor`; dòng hoàn tiền đã có số âm. Chọn
  `SANDBOX` trong bộ lọc Môi trường để xem thu ròng sandbox (đây là giá trị mặc định).
- **Chuyển đổi xem → mua 7 ngày:** mẫu số chỉ gồm lượt xem đã định danh bằng
  `student_key` ẩn danh và đã đủ 7 ngày quan sát. Tử số là lượt xem có giao dịch
  `PAYMENT` cùng học viên, khóa và môi trường trong 7 ngày tiếp theo. Lượt xem ẩn danh
  không được tính vì không thể liên kết an toàn với giao dịch.

## D3 — Đào tạo & AI

- **Ghi danh:** đếm lượt ghi danh ở grain một enrollment.
- **Hoàn thành cohort 30 ngày:** mẫu số chỉ gồm ghi danh đã qua đủ 30 ngày; tử số
  yêu cầu ngày hoàn thành không muộn hơn ngày ghi danh + 30 ngày.
- **Điểm quiz:** tổng `quiz_score_sum` chia tổng `quiz_score_count`, không lấy trung
  bình không trọng số giữa các ngày.
- **CTR gợi ý:** tổng click chia tổng impression; khi impression bằng 0, tỷ lệ là
  `NULL` và trạng thái hiển thị `Chưa đủ dữ liệu`.
- **NDCG@5:** chỉ đọc kết quả đánh giá ngoại tuyến từ `fact_model_evaluation`, tổng
  hợp có trọng số theo `evaluated_profile_count`. Không suy diễn NDCG từ CTR hay click.

## Bộ lọc, nhãn nguồn và refresh

Cả ba dashboard có bộ lọc thời gian, khóa học, danh mục, nguồn, môi trường
(`REAL` / `SANDBOX` / `DEMO`) và mô hình. Bộ lọc chỉ tác động tới chart có chiều dữ
liệu tương ứng. Mỗi chart hiển thị nhãn môi trường, trạng thái mẫu số và
`refreshed_at`; thời điểm refresh ưu tiên batch thành công gần nhất cùng môi trường,
sau đó mới fallback về thời điểm ghi nhận dữ liệu nguồn. Bộ lọc Mô hình có cùng
vị trí trên cả ba dashboard và chỉ lọc các biểu đồ AI D3 có chiều `model_name`;
D1/D2 không gắn mô hình vào số liệu nguồn cung hoặc doanh thu để tránh nhân đôi
hoặc gán sai số liệu.

Các phép chia dùng `NULLIF`/`CASE`; cohort chưa trưởng thành, không có mẫu số, hoặc
chưa có lượt đánh giá được đánh dấu `Chưa đủ dữ liệu`, không thay bằng 0 hoặc điểm tự
đặt.

## Hợp đồng nạp dữ liệu bổ sung

Migration tạo các nguồn để đo chính xác KPI mà Star Schema ban đầu chưa lưu:

- `bridge_course_skill`: ETL cần upsert khóa và kỹ năng theo khóa tự nhiên; không
  đưa kỹ năng suy luận vào coverage nếu chưa được xác minh.
- `fact_course_view_event`: cần khóa sự kiện nguồn duy nhất, ngày, khóa học, môi
  trường và `student_key` đã ẩn danh nếu người xem đã đăng nhập. Không lưu user ID,
  email hoặc thông tin cá nhân trực tiếp.
- `fact_model_evaluation`: cần khóa run nguồn duy nhất, model, ngày, phiên bản dữ
  liệu, `NDCG@5` trong [0, 1] và số hồ sơ đánh giá. Run không có hồ sơ phải lưu
  `evaluated_profile_count = 0`, `ndcg_at_5 = NULL`.

Các fact/bridge này bắt đầu rỗng nếu chưa có nguồn ETL ghi dữ liệu. Dashboard sẽ
không tự tạo dữ liệu mẫu; các KPI cần nguồn đó chỉ có giá trị sau khi feed tương ứng
được triển khai và nạp.