# Thiết kế Star Schema cho vùng `analytics`

> **Trạng thái:** Repo hiện có PostgreSQL DDL, SQLAlchemy models, Alembic
> migrations, ETL engine và cấu hình Superset cho schema `analytics`. Việc có mã
> nguồn không xác nhận migration đã chạy hoặc quyền truy cập đã được kiểm tra
> trên database đích. Tài liệu này phân biệt bốn fact cốt lõi đã có trong schema
> với các nguồn sự kiện/đánh giá còn cần hoàn thiện.
>
> Hợp đồng payload M0/M1/M2, nullable fields và sơ đồ luồng OLTP/Crawl → AI/DW
> nằm ở [ai-recommendation-analytics-contract.md](./ai-recommendation-analytics-contract.md).
> Thiết kế cần Tài, Huy và nhóm xác nhận; repo không có biên bản xác nhận nên
> không ghi trạng thái “đã thống nhất”.

## 1. Nguồn và ranh giới dữ liệu đã kiểm tra

| Nguồn | Schema/thực thể đã có | Dữ liệu phù hợp | Giới hạn nguồn |
|---|---|---|---|
| OLTP PostgreSQL | `courses`, `categories`, `users`, `enrollments`, `payments`, `material_progress`, `lesson_progress`, `quiz_attempts`; `RecommendationRuns`/`RecommendationItems` có model, migration và endpoint lưu trace. | Catalog, danh mục, payment/enrollment, tiến độ, quiz và bằng chứng xếp hạng đã lưu. | Chưa có nguồn sự kiện hiển thị/click đáng tin cậy, refund ledger, provenance môi trường payment, `StudentProfiles`/taxonomy quan hệ đầy đủ hoặc ground truth đã duyệt. |
| Dataset pipeline | `data/releases/{version}/courses.jsonl`, `courses.csv`, `metadata.json`; schema normalized nằm trong `data/datasets/schema_dictionary.md`. | Metadata khóa Crawl, kỹ năng sau taxonomy, quality flags và version phát hành. | Release hiện là file local; `db-load` mô phỏng. Crawler không được gọi nếu chưa có quyền truy cập nguồn. |
| AI | Ranker M0/M1/M2, hard filter, API `/recommendations/rank`, explanation builder và evaluation runner trong `src/ai/src/recommendations/`. | API trả kết quả theo dataset/model version; Backend có endpoint lưu trace và bảng đánh giá. | Cần xác minh luồng production cấp dataset đã duyệt; kết quả rank không tự chứng minh item đã được render/click. |

`metadata.json` hiện có `dataset_version`, `created_at`, `total_records`,
`approved_records`, `source_statistics`, `quality_statistics`, `schema_version`,
`pipeline_version`, `reviewer`, `collection_limitations`, `release_status`.
Chưa có bảng OLTP `DatasetVersions`/`CourseSnapshots`, UUID registry,
`published_at` hoặc `manifest_sha256`; `dim_dataset_version` là dimension của DW,
không thay thế registry nguồn. `approved_records` phản ánh quality gate, không
phải bằng chứng duyệt nghiệp vụ.

## 2. Grain và ERD

Fact giữ grain riêng; mọi key học viên được giả danh hóa bằng HMAC tại ETL.
Không lưu PII trực tiếp trong `analytics`.

```mermaid
erDiagram
    DIM_DATE ||--o{ FACT_CASH_TRANSACTION : transaction_date
    DIM_DATE ||--o{ FACT_ENROLLMENT : enrollment_date
    DIM_DATE ||--o{ FACT_LEARNING_DAILY : activity_date
    DIM_DATE ||--o{ FACT_RECOMMENDATION_EVENT : recommendation_date

    DIM_STUDENT ||--o{ FACT_CASH_TRANSACTION : pseudonymous_student
    DIM_STUDENT ||--o{ FACT_ENROLLMENT : pseudonymous_student
    DIM_STUDENT ||--o{ FACT_LEARNING_DAILY : pseudonymous_student
    DIM_STUDENT ||--o{ FACT_RECOMMENDATION_EVENT : pseudonymous_student

    DIM_COURSE ||--o{ FACT_CASH_TRANSACTION : purchased_course
    DIM_COURSE ||--o{ FACT_ENROLLMENT : enrolled_course
    DIM_COURSE ||--o{ FACT_LEARNING_DAILY : studied_course
    DIM_COURSE ||--o{ FACT_RECOMMENDATION_EVENT : recommended_course

    DIM_CATEGORY ||--o{ BRIDGE_COURSE_CATEGORY : category_map
    DIM_COURSE ||--o{ BRIDGE_COURSE_CATEGORY : category_map
    DIM_SKILL ||--o{ BRIDGE_COURSE_SKILL : skill_map
    DIM_COURSE ||--o{ BRIDGE_COURSE_SKILL : skill_map

    DIM_MODEL ||--o{ FACT_RECOMMENDATION_EVENT : ranking_model
    DIM_DATASET_VERSION ||--o{ FACT_RECOMMENDATION_EVENT : input_version
```

`etl_batch_logs` là bảng kiểm soát tiến trình nạp, không phải Fact nghiệp vụ.
`BRIDGE_COURSE_CATEGORY` và `BRIDGE_COURSE_SKILL` là quan hệ nhiều-nhiều; khi
lọc hoặc tổng hợp Fact phải tránh nhân dòng.

## 3. Mapping Manifesto: Dimension và Bridge

| Target | Grain / trường chính | Source → transformation | Nullability / gap |
|---|---|---|---|
| `dim_date` | Một ngày lịch; `date_key=YYYYMMDD`, `calendar_date`, thuộc tính ngày/tuần/tháng. | Ngày nghiệp vụ từ `payments.paid_at`, `enrollments.enrolled_at/completed_at`, `quiz_attempts.completed_at`, thời điểm event và release; chuẩn hóa về UTC trước khi lấy ngày báo cáo. | Không nạp fact có timestamp không parse được; giữ batch lỗi để sửa, không tạo ngày mặc định. |
| `dim_student` | Một người học; surrogate key, `student_hash`, privacy cohort tùy chọn. | `users.id` → HMAC-SHA256 với secret quản lý ngoài DB; không dùng hash email hoặc xuất ID OLTP. | `privacy_cohort` có thể null; `student_hash` bắt buộc. Không nạp PII khác. |
| `dim_course` | Một phiên bản hiệu lực của khóa; `course_natural_key`, title, `offer_type`, `approval_status`, source, description flag, provider, level, language, price, duration, workload, effective dates. | Nội bộ: `courses.id/title/description/price_vnd/status/level/language/category_id`. Crawl: release `course_id/title/description/provider/language/level/price_amount/price_currency/duration_minutes/source_name/offer_type`. Chuẩn hóa ID ổn định, tiền theo amount + currency, dùng SCD2 khi thuộc tính thay đổi. | `title`, natural key, offer type và approval gate bắt buộc. Nhiều field metadata có thể null. `courses.status` chưa có crosswalk được duyệt sang `approval_status`; không mặc định `published=approved`. |
| `dim_category` | Một node taxonomy; natural key, name, slug, parent key. | Nội bộ: `categories.id/name/slug/parent_id`. Crawl `category/subcategory` chỉ map qua crosswalk taxonomy đã rà soát. | Crawl category có thể null/chưa map; không join theo tên gần giống. |
| `bridge_course_category` | Một cặp course-category; cờ `is_primary`. | `courses.category_id` hoặc CourseSnapshotCategories đã được chuẩn hóa → natural keys của hai dimension. | Chỉ tạo bridge cho mapping hợp lệ; không bung array vào Fact. Nguồn Crawl hiện chưa có bảng crosswalk curated. |
| `dim_skill` | Một skill trong một taxonomy version; natural key, tên hiển thị. | `skills`/`direct_skills`/`inferred_skills` từ release sau chuẩn hóa bằng taxonomy đã được nhóm duyệt. | Skill không map được giữ staging/quarantine; taxonomy version chưa có trong schema normalized hiện tại. |
| `bridge_course_skill` | Một course-skill-provenance; source kind, confidence, review status. | Join course snapshot với skill mappings; tách `DIRECT` khỏi `INFERRED`; chỉ đưa inferred vào báo cáo/AI theo chính sách review. | `confidence` null nếu không được tính; không chuyển null thành 0. Hiện `release.py` chỉ nhận record quality-pass, nhưng schema chưa lưu audit review cho từng skill. |
| `dim_model` | Một model version; name, version, score scale, artifact reference. | Nạp từ cấu hình/artifact phát hành của M0/M1/M2; không suy `model_version` chỉ từ tên model. | Bảng dimension đã có trong DDL/model; cần duy trì seed đồng bộ với phiên bản ranker thực tế. |
| `dim_dataset_version` | Một release; version, schema version, status, counts, timestamps, manifest digest. | `metadata.json.dataset_version`, `schema_version`, `created_at`, `approved_records`/`total_records`, `release_status`, reviewer. | `published_at`, actor approval chuẩn và hash manifest hiện không có; bổ sung metadata hoặc để null nếu nullable. Chỉ map release status sang published sau khi nhóm chốt semantics. |

## 4. Mapping Manifesto: Fact và batch log

| Target / grain | Source anchor và join path | Measures / kiểm soát | Gap cần xử lý |
|---|---|---|---|
| `fact_cash_transaction`: một dòng payment hoặc refund | Anchor `payments`; join `payments.enrollment_id` (khi có) tới `enrollments`, rồi `course_id`/`student_id`. | Unique source key từ payment transaction; `paid_at` → date; chỉ trạng thái thanh toán thành công; `amount_vnd` giữ `VND`; refund là dòng âm có key riêng. | `payments` hiện không có refund ledger, currency, environment hay order-item line. Không suy `REAL/SANDBOX/DEMO` từ `payment_method`; thiếu provenance thì chưa thể báo cáo môi trường hoặc net receipts đúng. |
| `fact_enrollment`: một enrollment | Anchor `enrollments.id`; join course và HMAC student. | `enrolled_at`, `completed_at`, `status`, `progress_percent`; count mỗi enrollment bằng 1. Không lưu/cộng tiền. | Chốt status domain và thời điểm hoàn thành; không lấy trạng thái payment làm revenue hoặc enrollment completion. |
| `fact_learning_daily`: một enrollment × một ngày hoạt động | `lesson_progress` theo `completed_at`, `material_progress` theo `completed_at`, `quiz_attempts` theo `completed_at`; join từng nguồn về enrollment trước khi tổng hợp ngày. | `lessons_completed`, `materials_completed`, quiz score numerator/denominator; `learning_minutes` chỉ từ heartbeat/session event hợp lệ. | Progress tables là trạng thái hiện tại, không phải event history đầy đủ. Không suy phút học từ `last_position`; score cần chuẩn hóa với `max_score` trước tổng hợp. |
| Mở rộng tùy chọn `fact_dataset_course`: một khóa snapshot trong một dataset version | Anchor `courses.jsonl` trong release; join `dataset_version` từ manifest, course identity và taxonomy mappings. | Có thể dùng cho D1 supply/quality theo version nếu cần snapshot lịch sử. | Không thuộc bốn fact cốt lõi hiện có trong DDL; hiện cần nạp release vào dimension/course pipeline. Không tính course supply bằng cách join bridge vào cash fact. |
| `fact_recommendation_event`: một item trong recommendation run | `RecommendationRuns`/`RecommendationItems` đã lưu request, model/data version và thứ hạng; ETL ánh xạ qua item source key. | Lưu rank, điểm/thành phần và cờ impression/click/enrollment theo grain item. | Bảng trace không chứng minh item đã thực sự hiển thị; cần nguồn exposure/click có timestamp và attribution đã chốt trước khi báo CTR/conversion. |
| Đánh giá mô hình (bảng `ModelEvaluations`, ngoài bốn fact nghiệp vụ cốt lõi) | Backend đã có model/migration/API lưu kết quả evaluation; artifact ghi dataset và evaluation-set version. | Lưu `ndcg_at_5`, profile count và metric có denominator; không lấy AVG của AVG. | Bảng lưu kết quả đã có; nguồn ground truth được duyệt và tính tái lập vẫn phải xác minh. Count bằng 0 thì metric null, không phải 0. |
| `etl_batch_logs`: một lần chạy batch | Bảng log và `analytics/etl_pipeline.py` đã có trong repo. | Batch ID, source, version, started/finished, status, số dòng và lỗi đã loại PII. | Cần chạy trên database đích để xác nhận transaction, rollback, UPSERT và reconciliation; batch fail không được đánh dấu success. |

Các dòng có nhãn “mở rộng tùy chọn” là logical target contract; bốn fact cốt lõi
và dimensions hiện có DDL/model/migration trong repo. Trước khi chạy migration
trên môi trường đích, cần xác nhận kiểu dữ liệu, unique source key, FK, check
constraints, index và retention. Nếu target bắt buộc `NOT NULL` nhưng source
chưa có giá trị, giữ record ở staging/quarantine thay vì tạo placeholder.

## 5. Grain, join và công thức BI

1. **Không join fact-to-fact ở detail grain.** Tính tiền, enrollment, activity,
   event và evaluation trong các aggregate độc lập theo conformed dimensions rồi
   mới ghép. Bridge category/skill không được làm nhân doanh thu hay số enrollment.
2. **D1 — Dataset & nguồn cung:** đếm khóa đã duyệt distinct và tính metadata/
   skill coverage từ catalog release và dimensions hiện có; `etl_batch_logs` cho
   số batch lỗi. Phân tích lịch sử theo từng release cần snapshot nguồn hoặc
   extension `fact_dataset_course`; nêu “chưa đủ dữ liệu” khi denominator bằng 0.
3. **D2 — Kinh doanh & vận hành:** payment hợp lệ và refund lấy từ cash fact;
   net receipts là tổng signed amount, phân nhóm theo currency và environment.
   7-day conversion cần view event + payment/enrollment attribution, mature cohort
   và identified learner; chưa thể tính từ `courses.view_count`.
4. **D3 — Đào tạo & AI:** enrollment cohort hoàn thành trong 30 ngày chỉ tính
   enrollment đủ 30 ngày quan sát; quiz average là `SUM(score_sum) /
   SUM(score_count)`; CTR là clicks/impressions; NDCG@5 profile-weighted từ
   offline evaluation. Mẫu số bằng 0 trả null + status “chưa đủ dữ liệu”.
5. Date, course, category, source, environment, model và dataset-version filters
   phải áp dụng ở dataset/view phù hợp. Filter multi-value bridge cần `EXISTS`,
   primary-category rule hoặc phân bổ trọng số; không join bridge trực tiếp vào
   tổng tiền.

## 6. Quyết định còn mở và nghiệm thu

| Chủ sở hữu | Cần chốt |
|---|---|
| Tài | Crosswalk trạng thái course/payment/enrollment, chính sách approval, nguồn lịch sử mua/hoàn tiền, environment provenance, quyền/ẩn danh dữ liệu người học. |
| Huy | Schema release manifest, taxonomy/course-skill crosswalk, quality flags, nguồn Crawl được phép và cách ký/hash bất biến release. |
| AI/DW và cả nhóm | Grain/keys của recommendation events, attribution conversion, định nghĩa ground truth/evaluation set, model versions, retention và dashboard semantics. |

**Acceptance trước khi nghiệm thu vận hành trên database đích:** mỗi mapping phải có anchor và
join key; nullable/gap đã được xác định; approval khác quality gate; test
uniqueness/FK/domain/idempotency; tổng tiền đối chiếu độc lập; NDCG/quiz có
denominator; view conversion có event timestamps/cohort; chạy lại batch không
nhân số liệu; PII không rời khỏi Backend ngoài HMAC.

Biên bản xác nhận phải ghi người, ngày, quyết định và version contract. Trạng
thái phê duyệt kiến trúc: **chờ Tài, Huy và nhóm review**; tài liệu chưa tuyên bố
đã có đồng thuận.

## 7. Kiểu dữ liệu và kiểm soát khi triển khai PostgreSQL

Đối chiếu các quy ước kiểu dữ liệu và khóa dưới đây với DDL/migration hiện có trước khi triển khai. Giữ mọi bảng dưới schema `analytics`; migration độc lập với
các bảng OLTP và Superset không có quyền ghi.

| Bảng | PK / unique key đề nghị | Kiểu dữ liệu và constraint chính |
|---|---|---|
| `dim_date` | `date_key integer` PK (`YYYYMMDD`) | `calendar_date date UNIQUE NOT NULL`; thuộc tính năm/quý/tháng/tuần/ngày integer. |
| `dim_student` | `student_key bigint` PK; `student_hash text UNIQUE NOT NULL` | HMAC pseudonym; không lưu `users.id`, email, tên. Thuộc tính cohort có thể null. |
| `dim_course` | `course_key bigint` PK; (`course_natural_key`, `effective_from`) UNIQUE | SCD2: `effective_to timestamptz NULL`, `is_current boolean`; offer type check; tiền `numeric(14,2)` + currency `char(3)` nullable theo cặp; khoảng hiệu lực không chồng lấn cùng natural key. |
| `dim_category`, `dim_skill` | surrogate bigint PK; natural key + taxonomy version UNIQUE | Taxonomy IDs canonical; không join theo tên tự do. |
| `dim_model` | bigint PK; (`model_name`, `model_version`) UNIQUE | Version và score scale bắt buộc; artifact digest/reference theo chính sách lưu artifact. |
| `dim_dataset_version` | bigint PK; `dataset_version text UNIQUE NOT NULL` | Schema/pipeline version, release status, counts, `created_at`; digest nullable đến khi pipeline phát hành hash. Không xem `reviewer` là actor approval nếu thiếu audit chuẩn. |
| `bridge_course_category` | (`course_key`, `category_key`, `effective_from`) PK | FK dimension; cờ primary; tối đa một primary category mỗi version hiệu lực. |
| `bridge_course_skill` | (`course_key`, `skill_key`, `provenance`, `effective_from`) PK | `provenance` check `DIRECT/INFERRED`; `confidence numeric(5,4)` nullable trong `[0,1]`; review status riêng. |
| Fact tables | `bigint` surrogate PK; unique source key/batch key | FK + date keys; amount `numeric(14,2)` signed kèm currency; measure nullable khi nguồn không xác nhận. |
| `etl_batch_logs` | `batch_id uuid` PK | Source/version/status/timestamps/counts; trạng thái check `RUNNING/SUCCEEDED/FAILED/PARTIAL`; lỗi đã loại PII. |

### 7.1. Khóa nguồn và grain bắt buộc

- Cash: unique (`source_system`, `source_payment_id`, `line_type`); refund chỉ
  thêm khi có refund ledger và source refund ID thực. Không tạo refund âm từ
  trạng thái payment hoặc suy từ chênh lệch.
- Enrollment: unique (`source_system`, `source_enrollment_id`), một dòng cho
  mỗi enrollment. Snapshot trạng thái theo thời gian cần fact riêng.
- Learning daily: unique theo learner/course/date/activity type hoặc enrollment/
  ngày đã chốt; aggregate progress sources trước insert để không nhân dòng.
- Dataset course: unique (`dataset_version_key`, `course_natural_key`), một
  dòng mỗi khóa trong release bất biến.
- View event: unique (`source_system`, `event_id`). Không dùng `view_count` làm
  event key hoặc timestamp.
- Recommendation event: unique (`source_system`, `run_id`, `item_id`); chỉ ghi
  impression khi UI xác nhận đã hiển thị. Click/conversion nối qua item ID và
  attribution window có version.
- Model evaluation: unique (`evaluation_run_id`, `model_key`,
  `dataset_version_key`, `evaluation_set_key`, `slice_key`); metric null nếu
  denominator bằng 0.

### 7.2. Index, partition và quyền

Giai đoạn demo dùng bảng thường và index trên date FK, course FK, dataset/model
version và source key; chỉ partition event fact theo tháng khi số liệu kích
thước chứng minh cần thiết. Unique constraint nguồn phải bảo toàn idempotency.
ETL role được ghi schema `analytics`; Superset role chỉ có `USAGE` và `SELECT`
trên view/bảng được phép, không có quyền OLTP. HMAC secret nằm ngoài DB và log.

### 7.3. Trình tự migration và đối chiếu

1. Tạo schema, role/grant, dimensions conformed; seed `dim_date` theo miền ngày.
2. Nạp registry dataset version cùng checksum; khóa release bất biến trước khi
   nạp bridge skill/category.
3. Nạp từng fact trong transaction theo batch; conflict chỉ update field được
   phép sửa. Validation/FK lỗi thì rollback fact của batch và ghi trạng thái
   `FAILED` riêng.
4. Đối chiếu counts và amount theo currency/source/environment với OLTP. Do
   OLTP hiện thiếu environment/refund ledger, net revenue chưa khả dụng cho đến
   khi provenance nguồn được bổ sung.
5. Cấp Superset read-only qua view KPI đã review; xác minh INSERT/UPDATE/DELETE
   bị từ chối bằng đúng tài khoản read-only.

Không tuyên bố Star Schema đã triển khai cho đến khi migration, ETL idempotent,
reconciliation và quyền read-only chạy thành công trên PostgreSQL đích. Thiết
kế cũng chưa “đã thống nhất” trước khi chủ sở hữu xác nhận.
