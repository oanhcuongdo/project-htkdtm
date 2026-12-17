# Đặc Tả API SmartEdu Core (Hồ Sơ, Gợi Ý, Thương Mại An Toàn, Kiểm Toán & Dataset)

Tài liệu này mô tả đầy đủ hợp đồng API REST cho các phân hệ cốt lõi SmartEdu (tất cả có tiền tố `/api/v1` và yêu cầu JWT Bearer trừ khi ghi chú khác).

---

## 1. Phân Quyền RBAC (3 Vai Trò Chuẩn)

| Vai trò | Mô tả | Mã lỗi khi vi phạm |
| :--- | :--- | :--- |
| `student` | Học viên: khai báo hồ sơ, làm intake test, xem gợi ý/lộ trình, mua khóa `INTERNAL` đã duyệt, học bài & làm quiz. | Chưa đăng nhập / JWT cũ sau khi đổi quyền (`token_version`) → `401 Unauthorized` |
| `lecturer` *(alias `instructor`)* | Giảng viên: tạo/sửa khóa học nội bộ của mình, gửi duyệt mở bán, theo dõi tiến độ học viên khóa mình dạy. | Sai vai trò hoặc sửa/xem tài nguyên không thuộc sở hữu → `403 Forbidden` |
| `admin` | Quản trị viên: quản lý tài khoản & vai trò, duyệt/từ chối khóa học, rà soát/nạp/phát hành `DatasetVersions`, xem `AuditLogs`, xử lý hoàn tiền. | `403 Forbidden` nếu không phải `admin` |

---

## 2. Hồ Sơ Học Tập & Đánh Giá Đầu Vào (Intake Test)

| Method | Endpoint | Quyền | Mô tả |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/student/profile` | Đã đăng nhập | Trả về hồ sơ học tập. Giữ nguyên `null` cho trường chưa khai báo (`level`, `max_budget`, `hours_per_week`, `career_goal`); tách rõ `self_declared_skills` và `intake_skills`, kèm `confirmed_at`. |
| `PUT` | `/api/v1/student/profile` | Đã đăng nhập | Lưu/cập nhật hồ sơ và ghi nhận `confirmed_at` khi `confirm=true`. |
| `GET` | `/api/v1/intake/questions` | Đã đăng nhập | Lấy bộ câu hỏi trắc nghiệm đầu vào từ `taxonomy/intake_questions.json`. |
| `POST` | `/api/v1/intake/submit` | Đã đăng nhập | Chấm điểm theo `level_conversion_rules.json`, cập nhật `intake_skills_json` (tách biệt với kỹ năng tự khai báo) và `level`. |

---

## 3. Gợi Ý AI & Lộ Trình Kỹ Năng (DAG Roadmap)

| Method | Endpoint | Quyền | Mô tả |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/recommendations?model_version=M2&top_k=6` | Đã đăng nhập | Gợi ý Top-K khóa học (`M0`/`M1`/`M2`), trả điểm thành phần `S/G/L`, `offer_type`, `external_url`, `dataset_version`, `missing_fields` và lý do bám sát dữ liệu. |
| `GET` | `/api/v1/roadmap` | Đã đăng nhập | Trả về lộ trình kỹ năng tuân thủ thứ tự tiên quyết từ `taxonomy/prerequisites.json` kèm danh sách khóa học tương ứng. |
| `POST` | `/api/v1/recommendations/runs` | `X-Internal-API-Key` | Lưu vết bất biến `RecommendationRuns` & `RecommendationItems` từ AI Service. |
| `POST` | `/api/v1/recommendations/evaluations` | `X-Internal-API-Key` | Lưu kết quả đánh giá định lượng `ModelEvaluations` (`NDCG@5`, `Precision@5`, `P95`). |

---

## 4. Tách Loại Khóa, Giỏ Hàng, Đơn Chốt Giá, Sandbox Idempotency & Hoàn Tiền

### Bất biến bắt buộc
1. **Tách loại khóa (`offer_type`):** Khóa `EXTERNAL_REFERENCE` chỉ trả `allowed_action = "external_redirect"` + `source_url`; gọi thêm giỏ hàng hoặc tạo đơn nội bộ trả ngay `400 Bad Request`.
2. **Duyệt mở bán:** Khóa `INTERNAL` chưa được duyệt (`approval_status != "approved"` và `status != "published"`) bị chặn mua (`400 Bad Request`).
3. **Khóa giá đơn hàng:** Khi tạo đơn, `unit_price_vnd` và `course_title_snapshot` được sao chép vào `order_items` trong 1 transaction; đổi giá khóa sau này không làm đổi đơn cũ.
4. **Idempotency & Khóa dòng:** `POST /api/v1/orders/checkout` hỗ trợ header `Idempotency-Key` (hoặc trường `idempotency_key`), dùng `SELECT ... FOR UPDATE` chống tạo trùng giao dịch/ghi danh. Ràng buộc DB `uq_enrollments_student_course` đảm bảo mỗi học viên chỉ có tối đa 1 ghi danh hiệu lực cho 1 khóa.

| Method | Endpoint | Quyền | Mô tả |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/cart` | Đã đăng nhập | Xem giỏ hàng hiện tại của học viên. |
| `POST` | `/api/v1/cart/items` | Đã đăng nhập | Thêm khóa `INTERNAL` đã duyệt vào giỏ (`400` nếu là khóa `EXTERNAL_REFERENCE` hoặc chưa duyệt). |
| `DELETE` | `/api/v1/cart/items/{course_id}` | Đã đăng nhập | Xóa khóa khỏi giỏ hàng. |
| `POST` | `/api/v1/orders/checkout` | Đã đăng nhập | Tạo đơn hàng chốt giá (`orders` + `order_items`), thanh toán sandbox (hỗ trợ `Idempotency-Key`, coupon `SMARTEDU10`/`SV2026`), tự động cấp `enrollments` và ghi `audit_logs`. |
| `GET` | `/api/v1/orders` | Đã đăng nhập | Xem danh sách đơn hàng (học viên chỉ xem đơn của mình; `admin` xem tất cả). |
| `GET` | `/api/v1/orders/{order_id}` | Chủ đơn / `admin` | Xem chi tiết đơn hàng kèm snapshot giá/tiêu đề (`403` nếu không phải chủ đơn). |
| `POST` | `/api/v1/orders/{order_id}/refund` | Chủ đơn / `admin` | Tạo bản ghi hoàn tiền (`refunds`) gắn `payment_id`/`order_item_id` và ghi `audit_logs`. |
| `GET` | `/api/v1/payments/verify?txn_ref=...` | Đã đăng nhập | Xác minh trạng thái thanh toán từ Backend (Frontend không tự xác nhận). |
| `POST` | `/api/v1/events/track` | Đã đăng nhập | Ghi nhận sự kiện hành vi (`course_view`, `recommendation_click`, heartbeat học tập) vào `learning_events` phục vụ BI ETL. |

---

## 5. Quy Tắc Hoàn Thành Khóa Học (`>= 70/100`)

- Trong `ProgressService.is_enrollment_complete`: một khóa học chỉ đạt trạng thái `completed` khi:
  1. Hoàn tất **100%** tài liệu và bài học bắt buộc, **VÀ**
  2. Đạt điểm quiz cuối khóa **`>= 70/100`** (nếu khóa có bài quiz).

---

## 6. Quản Trị Duyệt Khóa, Dataset Versions & Audit Logs (`admin`)

| Method | Endpoint | Quyền | Mô tả |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/courses/{course_id}/submit-review` | Chủ khóa (`lecturer`) / `admin` | Gửi khóa học chờ duyệt (`pending_review`) + ghi `audit_logs`. |
| `GET` | `/api/v1/admin/courses/approvals` | `admin` | Danh sách khóa học kiểm duyệt. |
| `POST` | `/api/v1/admin/courses/{course_id}/approve` | `admin` | Duyệt mở bán (`published` / `approved`) + ghi `audit_logs`. |
| `POST` | `/api/v1/admin/courses/{course_id}/reject` | `admin` | Từ chối kèm lý do bắt buộc + ghi `audit_logs`. |
| `GET` | `/api/v1/admin/crawl-batches` | `admin` | Danh sách batch crawl tầng staging/reviewed/published. |
| `POST` | `/api/v1/admin/crawl-batches/ingest` | `admin` | Nạp batch staging JSON mới kèm thống kê `clean_records` / `flagged_records`. |
| `GET` | `/api/v1/admin/crawl-batches/{batch_code}/records?quality_status=` | `admin` | Lọc bản ghi trong batch theo `quality_status` (`approved_candidate`, `needs_review`, `rejected`). |
| `POST` | `/api/v1/admin/crawl-batches/{batch_code}/review` | `admin` | Đánh dấu đã rà soát batch + ghi `audit_logs`. |
| `POST` | `/api/v1/admin/crawl-batches/{batch_code}/publish` | `admin` | Phát hành `DatasetVersion` mới (`is_active=true`, hủy active bản cũ) + ghi `audit_logs`. |
| `GET` | `/api/v1/admin/dataset-versions` | `admin` | Lịch sử các phiên bản `DatasetVersions` đã phát hành. |
| `GET` | `/api/v1/admin/audit-logs?action=&target_type=&actor_id=` | `admin` | Tra cứu nhật ký nghiệp vụ (đã lọc sạch `password`/`token`/`secret`). |
