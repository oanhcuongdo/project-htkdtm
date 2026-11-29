# Đặc Tả Kỹ Thuật Batch ETL Idempotent & Kiểm Tra Nạp (Data Warehouse)

> Phân hệ: Hệ thống Phân tích Kinh doanh Thông minh (BI & Analytics)  
> Module: **10 — Batch ETL Idempotent & Kiểm tra nạp (danhsachnhom.md)**  
> Phụ trách: **Nguyễn Văn Tiến (Trọng tâm #2 — AI Gợi ý & Data Warehouse / BI)**  
> Trạng thái: **Hoàn thành (ETL Engine, CLI, Celery worker/beat và kiểm thử tự động)**

---

## 1. Mục Tiêu & Nguyên Tắc Hoạt Động

Pipeline ETL (Extract - Transform - Load) chịu trách nhiệm trích xuất dữ liệu định kỳ từ hệ thống giao dịch OLTP (`public` schema) sang Data Warehouse (`analytics` schema), đảm bảo 4 nguyên tắc cốt lõi:

1. **Tính Lũy Nghiệm (Idempotency)**:
   - Áp dụng kỹ thuật `UPSERT` dựa trên các khóa tự nhiên nguồn ổn định (`source natural keys`).
   - Chạy lặp lại cùng một batch dữ liệu nhiều lần **tuyệt đối không làm tăng số dòng** và **không làm nhân đôi doanh thu/số tiền**.
   - Khi dùng lại cùng `batch_uuid`, pipeline cập nhật log hiện có thay vì tạo log trùng; các Fact dùng `INSERT ... ON CONFLICT DO UPDATE`.
2. **Kiểm Tra Khóa Ngoại & Toàn Vẹn Dữ Liệu**:
   - Tự động nạp và kiểm tra các Dimension (`DimDate`, `DimStudent`, `DimCourse`, `DimCategory`, `DimModel`) trước khi nạp Fact.
   - Từ chối và rollback batch nếu giá trị nguồn không hợp lệ hoặc Fact tham chiếu khóa ngoại không tồn tại; không để sót bản ghi mồ côi.
3. **Đối Chiếu Tài Chính Bắt Buộc (Financial Reconciliation)**:
   - Trước khi chốt batch, hệ thống tự động so khớp tổng tiền thanh toán hợp lệ ở OLTP (`payments.payment_status IN ('completed', 'paid', 'success')`) trước khi nạp với tổng tiền trong DW (`fact_cash_transaction.signed_amount_minor`) sau khi nạp.
   - Nếu có bất kỳ sai lệch nào ($\Delta \neq 0$), hệ thống kích hoạt ngoại lệ `FinancialReconciliationError` và lập tức hủy bỏ batch.
4. **Cơ Chế Tự Động Rollback & Nhật Ký Kiểm Soát (`etl_batch_logs`)**:
   - Toàn bộ quá trình nạp Fact và Dimension được bao bọc trong một Database Transaction duy nhất.
   - Trạng thái `success` và các số đếm log được commit cùng transaction dữ liệu. Log `running` được tạo riêng để vẫn ghi nhận được batch thất bại.
   - Khi xảy ra lỗi hoặc đối chiếu thất bại, giao dịch được **Rollback 100%**, không có dữ liệu rác hay dữ liệu nửa vời bị commit vào DW.
   - Bảng `analytics.etl_batch_logs` ghi số dòng đã đọc, thêm mới, cập nhật và từ chối; lỗi được cập nhật `status = 'failed'` cùng `error_summary`, **không đánh dấu hoàn tất giả**.

---

## 2. Quy Trình Xử Lý Dữ Liệu Chi Tiết

```text
[OLTP: users, courses, categories, payments, enrollments, progress, quiz]
                                │
                                ▼
               ┌─────────────────────────────────┐
               │  Khởi tạo etl_batch_logs (running) │
               └────────────────┬────────────────┘
                                │
                                ▼
               ┌─────────────────────────────────┐
               │    1. ĐỒNG BỘ CÁC DIMENSIONS    │
               │  - DimStudent (Ẩn danh HMAC)    │
               │  - DimCourse (SCD Type 2)       │
               │  - DimCategory, DimModel        │
               │  - DimDate (date_key YYYYMMDD)  │
               └────────────────┬────────────────┘
                                │
                                ▼
               ┌─────────────────────────────────┐
               │      2. NẠP CÁC BẢNG FACT       │
               │  - FactCashTransaction (UPSERT) │
               │  - FactEnrollment (UPSERT)      │
               │  - FactLearningDaily (UPSERT)   │
               │  - FactRecommendationEvent      │
               └────────────────┬────────────────┘
                                │
                                ▼
               ┌─────────────────────────────────┐
               │  3. ĐỐI CHIẾU TÀI CHÍNH (Recon) │
               │   Sum(OLTP) == Sum(DW target)   │
               └───────┬─────────────────┬───────┘
                       │                 │
              [Khớp 100%]           [Sai lệch != 0]
                       │                 │
                       ▼                 ▼
          ┌─────────────────────┐  ┌─────────────────────┐
          │  COMMIT TRANSACTION │  │ ROLLBACK TRANSACTION│
          │ status = 'success'  │  │ status = 'failed'   │
          └─────────────────────┘  └─────────────────────┘
```

---

## 3. Ánh Xạ Khóa Tự Nhiên & Quy Tắc UPSERT

| Bảng Đích | Khóa Tự Nhiên Nguồn (Natural Key) | Quy Tắc UPSERT Idempotent | Xử Lý Khi Bản Ghi Đã Tồn Tại |
|---|---|---|---|
| `dim_student` | `student_hash = HMAC_SHA256(user_id)` | Tìm theo `student_hash` | Cập nhật `privacy_cohort`, `updated_at`. |

ETL yêu cầu `ANALYTICS_PII_HMAC_KEY` tối thiểu 32 byte từ secret manager hoặc
environment được bảo vệ. Không có giá trị mặc định dùng chung; thiếu/short key
sẽ dừng batch trước khi đọc và băm PII. Pipeline chỉ đồng bộ tài khoản có
`role='student'` vào `dim_student`.
| `dim_course` | `course_natural_key = str(course.id)` | Tìm theo `(natural_key, is_current=True)` | Cập nhật giá niêm yết, tiêu đề, trạng thái duyệt. |
| `dim_category` | `category_natural_key = str(cat.id)` | Tìm theo `category_natural_key` | Cập nhật tên danh mục, slug. |
| `fact_cash_transaction` | `source_transaction_line_key = "pay_" + payment.id` | Tìm theo `source_transaction_line_key` | Cập nhật `signed_amount_minor`, `transaction_type`, `environment`. Không thêm dòng mới. |
| `fact_enrollment` | `source_enrollment_key = "enr_" + enrollment.id` | Tìm theo `source_enrollment_key` | Cập nhật `progress_pct`, `enrollment_status`, `completed_date_key`. Không lưu tiền. |
| `fact_learning_daily` | `(source_enrollment_key, date_key)` | Tìm theo cặp `(source_enrollment_key, date_key)` | Cập nhật số phút học, số bài hoàn thành, điểm quiz. Không cộng dồn lặp. |
| `fact_recommendation_event`| `source_recommendation_item_key = "rec_item_" + item.id` | Tìm theo `source_recommendation_item_key` | Cập nhật thứ hạng, điểm số, click/impression. |

---

## 4. Hướng Dẫn Vận Hành

### 4.1. Chạy Thủ Công Qua Giao Diện Dòng Lệnh (CLI)
Script hỗ trợ chạy độc lập từ terminal với các tham số:
```powershell
# Chạy toàn bộ pipeline nạp sang môi trường SANDBOX
python nhom07-65httt/analytics/etl_pipeline.py --env SANDBOX

# Chạy thử nghiệm kiểm tra logic mà không commit dữ liệu (Dry-run)
python nhom07-65httt/analytics/etl_pipeline.py --env SANDBOX --dry-run

# Chạy với mã batch tùy biến
python nhom07-65httt/analytics/etl_pipeline.py --batch-id batch-20261129-manual
```

### 4.2. Chạy Định Kỳ Qua Celery Worker
Task được tích hợp trong Celery worker tại [`nhom07-65httt/src/worker/src/tasks/analytics_etl.py`](../../src/worker/src/tasks/analytics_etl.py), đăng ký trong `celery_app.py` và được lên lịch bởi service `celery-beat`:
```python
from src.tasks.analytics_etl import run_analytics_etl_task

# Gọi bất đồng bộ qua hàng đợi Redis
task = run_analytics_etl_task.delay(
    batch_uuid="scheduled_batch_001",
    environment="SANDBOX",
    dry_run=False
)
```
Compose khởi chạy Beat cùng worker bằng `docker compose up -d --build worker celery-beat`. Mặc định batch chạy mỗi giờ; đặt `ANALYTICS_ETL_INTERVAL_SECONDS` trong `.env` để thay đổi chu kỳ (đơn vị giây). Lỗi dữ liệu được ghi nhận và trả về, chỉ lỗi kết nối database mới được Celery tự retry.

---

## 5. Kết Quả Kiểm Thử Tự Động (Test Suite)

File kiểm thử [`nhom07-65httt/src/backend/tests/test_analytics_etl.py`](../../src/backend/tests/test_analytics_etl.py) kiểm chứng:
1. `test_etl_batch_execution_and_financial_reconciliation`: Nạp đầy đủ OLTP $\rightarrow$ DW và đối chiếu khớp 1,500,000 VND.
2. `test_etl_idempotency_no_row_inflation_or_revenue_doubling`: Chạy lặp lại batch lần 2 $\rightarrow$ số dòng Fact không đổi, doanh thu không đổi, `rows_inserted = 0`.
3. `test_reusing_batch_id_updates_log_without_duplicate_facts`: Dùng lại batch ID không tạo log hay Fact trùng.
4. `test_invalid_source_value_rolls_back_batch_and_is_audited`: Từ chối progress không hợp lệ, rollback và ghi log thất bại.
5. `test_reconciliation_detects_financial_mismatch`: Phát hiện sai lệch doanh thu và chặn hoàn tất batch.
6. `test_etl_rollback_on_failure_and_failed_audit_log`: Khi có lỗi, rollback và ghi nhận `status = 'failed'`.
7. `test_etl_anonymizes_student_pii`: Học viên được băm HMAC-SHA256, không lưu email/tên.

Lệnh chạy kiểm thử:
```powershell
& "nhom07-65httt\src\backend\.venv-test\Scripts\python.exe" -m pytest --noconftest nhom07-65httt\src\backend\tests\test_analytics_star_schema.py nhom07-65httt\src\backend\tests\test_analytics_etl.py
```
```text
nhom07-65httt\src\backend\tests\test_analytics_star_schema.py .......    [ 50%]
nhom07-65httt\src\backend\tests\test_analytics_etl.py .......             [100%]
============================= 14 passed ==============================
```
