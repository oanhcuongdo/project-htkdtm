# Thư Mục `evaluation/` — Rubric, Ground Truth & Hướng Dẫn Gán Nhãn

Thư mục này quản lý toàn bộ tài liệu quy chuẩn, cấu trúc tập đánh giá Ground Truth, nhật ký gán nhãn chéo và công cụ kiểm định cho bộ ba mô hình gợi ý AI (`M0`, `M1`, `M2`) của dự án SmartEdu (Nhóm 07 – 65HTTT).

## 1. Danh Sách Tệp

| Tệp | Vai trò |
|---|---|
| [`rubric.md`](rubric.md) | Quy định chi tiết 3 mức nhãn `0 / 1 / 2`, quy tắc `needs_review`, phân biệt tiên quyết, ví dụ minh họa và quy tắc phân xử bất đồng. |
| [`ground_truth.json`](ground_truth.json) | Template Ground Truth tuân theo schema `load_ground_truth()` trong [`run_model_evaluation.py`](../src/ai/src/recommendations/run_model_evaluation.py). Hiện là template rỗng (`profiles: []`), chưa có dữ liệu học viên, khóa học hay nhãn thật. |
| [`annotation_log.json`](annotation_log.json) | Nhật ký lưu vết từng lượt chấm nhãn (`pair_id`, `annotator_id`, `label`, `rationale`, `evidence`, `adjudication`, `final_label`) và tổng hợp độ đồng thuận. |
| [`validate_ground_truth.py`](validate_ground_truth.py) | Script kiểm định cấu trúc JSON, schema loader, taxonomy, catalog, tiên quyết, PII, gán nhãn chéo (≥ 20%) và ngưỡng sẵn sàng benchmark (≥ 300 cặp). |
| [`test_validate_ground_truth.py`](test_validate_ground_truth.py) | Bộ unit test cho `validate_ground_truth.py` (chạy bằng `python -m unittest`). |

---

## 2. Hướng Dẫn Thao Tác Gán Nhãn Cho Thành Viên Tham Gia Gán Chéo

Để đảm bảo hai người gán nhãn thực hiện nhất quán và không làm sai lệch đánh giá mô hình:

1. **Chuẩn bị trước khi gán:**
   - Đọc kỹ toàn bộ [`rubric.md`](rubric.md) và [`skill-taxonomy.md`](../docs/architecture/skill-taxonomy.md).
   - Xác nhận đúng phiên bản `dataset_version_id` của tập khóa học đã duyệt (`approval_status = "approved"`, `quality_status = "approved_candidate"`).
   - **Tuyệt đối không** chạy hoặc xem bảng xếp hạng/điểm số của `M0`, `M1`, `M2` trước khi hoàn thành phần nhãn được phân công.
2. **Cách gán một cặp `(learner_key, course_id)`:**
   - **Bước 1 — Kiểm tra đủ dữ liệu:** Kiểm tra khóa học có đầy đủ `title`, `description`, `skill_ids`, `level`, `prerequisite_course_ids`, `approval_status`. Nếu thiếu khiến không đủ căn cứ, ghi `annotation_status = "needs_review"` trong `annotation_log.json` và **không** đưa vào `relevance` của `ground_truth.json`.
   - **Bước 2 — Kiểm tra lọc cứng & tiên quyết:** Đối chiếu `constraints` của học viên (`budget`, `hours/week`, `offer_type`, `completed_course_ids`) và đồ thị [`prerequisites.json`](../taxonomy/prerequisites.json). Nếu vi phạm ràng buộc cứng hoặc tiên quyết bắt buộc -> chấm **`0`**.
   - **Bước 3 — Đối chiếu mục tiêu, kỹ năng thiếu & trình độ:** Tính phần kỹ năng mục tiêu còn thiếu (`target_skills \ current_skill_ids`), kiểm tra mức bao phủ và độ lệch `level` để phân định **`2`** (rất phù hợp), **`1`** (một phần) hay **`0`** (không liên quan / trùng lặp).
   - **Bước 4 — Ghi nhật ký độc lập:** Tạo bản ghi trong `annotation_log.json` với `annotator_id` riêng của bạn, `label`, `rationale` (lý do ngắn gọn) và `evidence` (tên trường đã đối chiếu). Không sửa bản ghi của người gán khác.
3. **Phân xử bất đồng:**
   - Nếu cặp được gán kép có `label_1 != label_2`, giữ nguyên cả 2 bản ghi gốc của hai người gán và điền đối tượng `adjudication` + `final_label` sau khi đối chiếu theo Mục 5 của [`rubric.md`](rubric.md).
   - Chỉ cập nhật `final_label` đã chốt vào `relevance` trong `ground_truth.json`.

---

## 3. Lệnh Chạy Kiểm Định Và Kiểm Thử

Chạy từ thư mục `nhom07-65httt/`:

```powershell
# Kiểm định bộ dữ liệu hiện tại (trả exit code != 0 nếu chưa đạt ngưỡng 300 cặp thật / catalog approved)
python evaluation/validate_ground_truth.py

# Chỉ kiểm tra hợp lệ cấu trúc schema (phục vụ kiểm thử bản template/DEMO_ONLY)
python evaluation/validate_ground_truth.py --schema-only

# Kiểm định kèm file catalog khóa học cụ thể
python evaluation/validate_ground_truth.py --courses path\to\approved-courses.json

# Chạy bộ unit test của validator
python -m unittest discover -s evaluation -p "test_*.py" -v
```
---

## 4. Explanation Verification & AI Error Analysis (Task 4)

Phần này quản lý rubric kiểm định lời giải thích của hệ thống gợi ý AI và ghi nhận các trường hợp gợi ý sai hoặc giải thích chưa chính xác của ba mô hình `M0`, `M1`, `M2`.

### 4.1. Danh sách tệp

| Tệp | Vai trò |
|---|---|
| [`explanation_rubric.md`](explanation_rubric.md) | Quy chuẩn đánh giá explanation với 4 mức: `CORRECT`, `PARTIALLY_CORRECT`, `INCORRECT`, `INSUFFICIENT_EVIDENCE`. |
| [`explanation_samples.json`](explanation_samples.json) | Lưu các mẫu explanation thực tế được lấy từ kết quả Top-5 của M0/M1/M2. |
| [`explanation_failure_cases.json`](explanation_failure_cases.json) | Ghi nhận, phân loại và phân tích các trường hợp gợi ý sai hoặc giải thích chưa tốt. |
| [`validate_explanations.py`](validate_explanations.py) | Kiểm tra schema, bằng chứng, claim, dữ liệu cá nhân và tính Explanation–Data Match Rate. |
| [`test_validate_explanations.py`](test_validate_explanations.py) | Unit test cho công cụ kiểm định explanation. |

### 4.2. Quy trình kiểm định

1. Thu thập ít nhất 30 explanation thực tế từ kết quả Top-5 của M0, M1 và M2 trên tập kiểm thử.
2. Đối chiếu từng claim về kỹ năng, trình độ, giá khóa học, thời lượng và tiên quyết với hồ sơ khóa học gốc.
3. Gán nhãn từng claim và toàn bộ explanation theo rubric.
4. Ghi nhận 10–15 trường hợp lỗi thực tế, phân loại nguyên nhân như dữ liệu, nhãn, lọc ứng viên, embedding hoặc trọng số.
5. Tính Explanation–Data Match Rate và đối chiếu với mục tiêu tối thiểu 90%.

**Nguyên tắc dữ liệu:** Không tạo explanation, bằng chứng, nhãn hoặc trường hợp lỗi giả. Mẫu chưa có bằng chứng xác thực phải được đánh dấu `INSUFFICIENT_EVIDENCE`.

### 4.3. Lệnh kiểm định và kiểm thử

Chạy từ thư mục `nhom07-65httt/`:

```powershell
# Kiểm tra cấu trúc và mức độ sẵn sàng của dữ liệu explanation
python evaluation/validate_explanations.py

# Chạy unit test riêng cho Task 4
python -m unittest discover -s evaluation -p "test_validate_explanations.py" -v

# Chạy toàn bộ unit test evaluation
python -m unittest discover -s evaluation -p "test_*.py" -v
```

### 4.4. Tiêu chí hoàn thành

| Chỉ tiêu | Mục tiêu |
|---|---:|
| Explanation thực tế được kiểm định | ≥ 30 |
| Explanation–Data Match Rate | ≥ 90% |
| Trường hợp lỗi được phân tích | 10–15 |

Các file dữ liệu ban đầu được để rỗng cho đến khi có kết quả mô hình và bằng chứng đối chiếu thực tế. Validator có thể báo cấu trúc hợp lệ nhưng `overall_ready = false` khi chưa đủ dữ liệu; điều này không đồng nghĩa Task 4 đã hoàn thành kiểm định thực nghiệm.