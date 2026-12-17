# Ground Truth & Quy Trình Đánh Giá Hệ Thống Gợi Ý AI (`M0` / `M1` / `M2`)

> **Phụ trách:** Triệu Thị Tuyết Mai (Nhóm 07 – 65HTTT)
> **Các tệp liên quan:**
> - Rubric đánh giá: [`evaluation/rubric.md`](../../evaluation/rubric.md)
> - Dữ liệu Ground Truth: [`evaluation/ground_truth.json`](../../evaluation/ground_truth.json) *(hiện là mẫu `DEMO_ONLY` chờ dữ liệu thật & catalog đạt chuẩn)*
> - Nhật ký gán nhãn chéo: [`evaluation/annotation_log.json`](../../evaluation/annotation_log.json)
> - Script kiểm định: [`evaluation/validate_ground_truth.py`](../../evaluation/validate_ground_truth.py)
> - Bộ runner đánh giá AI: [`src/ai/src/recommendations/run_model_evaluation.py`](../../src/ai/src/recommendations/run_model_evaluation.py)

---

## 1. Mục Tiêu Ground Truth

Bộ dữ liệu Ground Truth được thiết kế để đánh giá **độc lập, công bằng và có thể tái lập** ba phiên bản mô hình gợi ý của SmartEdu:

- **`M0` (TF-IDF Baseline):** đối chiếu từ khóa và văn bản cơ bản.
- **`M1` (Sentence Transformers):** xếp hạng theo độ tương đồng ngữ nghĩa đa ngữ (`paraphrase-multilingual-MiniLM-L12-v2`).
- **`M2` (Hybrid Recommendation + Roadmap):** kết hợp $100 \times (0.50\,S + 0.35\,G + 0.15\,L)$ cùng lộ trình kỹ năng dựa trên đồ thị tiên quyết.

Toàn bộ dữ liệu nhãn phục vụ đo các chỉ số định lượng `NDCG@5`, `Precision@5`, số ca vi phạm tiên quyết, độ phủ đánh giá và benchmark độ trễ `P50`/`P95` mà không phụ thuộc vào điểm số dự đoán của bất kỳ mô hình nào.

---

## 2. Cấu Trúc Dữ Liệu (`evaluation/ground_truth.json`)

Schema của `ground_truth.json` tuân thủ nguyên bản parser `load_ground_truth()` trong [`run_model_evaluation.py`](../../src/ai/src/recommendations/run_model_evaluation.py#L203-L281):

### 2.1. Trường cấp gốc

| Trường | Kiểu | Quy định |
|---|---|---|
| `schema_version` | `int` | Bắt buộc bằng `1` (số nguyên). |
| `split_strategy` | `string` | Bắt buộc bằng `"group_by_learner"`. |
| `dataset_version_id` | `string` | Định danh phiên bản bất biến của catalog khóa học đi kèm. |
| `profiles` | `array` | Danh sách hồ sơ học viên và các cặp đã chấm nhãn. |

### 2.2. Trường của mỗi hồ sơ trong `profiles[]`

- `learner_key`: Mã định danh ẩn danh duy nhất cho học viên (không chứa email, SĐT, CCCD hay họ tên thật).
- `split`: `"dev"` hoặc `"test"`.
- `profile`: Gồm `goals`, `current_skills` (dùng `skill_id` chuẩn trong `taxonomy/skills.json`), `target_level` (`BEGINNER` | `INTERMEDIATE` | `ADVANCED`), `level_source` (`intake_test` | `self_report`).
- `constraints`: Ràng buộc lọc cứng dùng chung cho M0/M1/M2 (`allowed_offer_types`, `purchased_course_ids`, `enrolled_course_ids`, `completed_course_ids`, `exclude_course_ids`, `max_budget_amount`, `currency`, `available_hours_per_week`).
- `target_skills`: Mảng `[{skill_id, label, weight}]` với `weight > 0` hữu hạn.
- `current_skill_ids`: Mảng các `skill_id` đã nắm vững (không được `null` khi có `target_skills`).
- `skill_prerequisites`: Ánh xạ `{skill_id: [prereq_skill_id, ...]}` trích từ `taxonomy/prerequisites.json` (không được `null` khi còn kỹ năng mục tiêu chưa đạt).
- `relevance`: Object `{course_id: 0 | 1 | 2}` chứa các cặp đã chấm nhãn và đã qua phân xử cuối cùng.

---

## 3. Rubric Ba Mức Nhãn (`0` / `1` / `2`)

Chi tiết quy tắc và ví dụ minh họa được quy định tại [`evaluation/rubric.md`](../../evaluation/rubric.md):

- **`2` — Highly Relevant:** Đúng `goals`/lộ trình, bao phủ đáng kể kỹ năng mục tiêu còn thiếu, đúng `target_level` (hoặc `ALL_LEVELS`), **0 vi phạm tiên quyết** và thỏa mãn mọi ràng buộc cứng.
- **`1` — Partially Relevant:** Liên quan đến `goals` nhưng chỉ lấp được một phần nhỏ kỹ năng thiếu hoặc lệch 1 bậc trình độ vẫn học được, không vi phạm tiên quyết hay ràng buộc cứng.
- **`0` — Not Relevant / Invalid:** Không liên quan mục tiêu, trùng lặp hoàn toàn kỹ năng đã đạt, lệch ≥ 2 bậc, vi phạm điều kiện tiên quyết bắt buộc hoặc vi phạm ngân sách/thời lượng/trạng thái duyệt.
- **`needs_review`:** Khi khóa học hoặc hồ sơ thiếu thông tin cốt lõi để đánh giá -> **không** tự gán `0` và **không** đưa vào `relevance` chính thức của `ground_truth.json`.

---

## 4. Quy Trình Gán Nhãn Độc Lập

1. Cố định một `dataset_version_id` đã duyệt (`approval_status = "approved"`, `quality_status = "approved_candidate"`).
2. Xây dựng 30–50 hồ sơ đa dạng theo 5 lộ trình (`tracks`) và 3 cấp độ (`BEGINNER`, `INTERMEDIATE`, `ADVANCED`).
3. Chọn các khóa ứng viên cho mỗi hồ sơ (bao gồm ca phù hợp, ca cận phù hợp và ca bẫy tiên quyết/trùng kỹ năng) để đạt tối thiểu **300 cặp** hợp lệ.
4. Người gán **không xem** điểm số hay thứ hạng từ `M0/M1/M2` khi chấm và ghi nhận đầy đủ `rationale` + `evidence` trong [`annotation_log.json`](../../evaluation/annotation_log.json).

---

## 5. Quy Trình Gán Nhãn Chéo (`>= 20%`)

- Tối thiểu **20%** số cặp (≥ 60/300 cặp) được gán bởi **hai người gán độc lập** (`annotator_id` khác nhau trên cùng `pair_id`).
- Hai người không xem nhãn của nhau trước khi hoàn thành vòng chấm cá nhân.
- Các ca bất đồng (`label_1 != label_2`) được lưu nguyên cả hai bản ghi gốc và giải quyết qua đối tượng `adjudication` (`status = "resolved"`, ghi rõ `reason` và `final_label`) theo thứ tự ưu tiên ở [`rubric.md`](../../evaluation/rubric.md#L105-L120).
- Độ đồng thuận (`raw_agreement` và `cohens_kappa`) chỉ được tính trên **các cặp thật đã gán chéo**, tuyệt đối không tạo số liệu giả khi chưa có dữ liệu thật.

---

## 6. Cách Chia `dev` / `test` Theo Học Viên (`group_by_learner`)

- Chia tách tập `dev` và `test` theo từng `learner_key` hoàn chỉnh (tỷ lệ đề xuất khoảng 40% `dev` / 60% `test`), **không** chia ngẫu nhiên theo cặp `(learner, course)`.
- Một `learner_key` chỉ được xuất hiện trong duy nhất một split để tránh rò rỉ hồ sơ giữa hai tập.
- Chỉ tập `dev` được phép dùng để tinh chỉnh trọng số `M2` (`--tune-m2-on-dev`); tập `test` chỉ dùng đúng một lần để báo cáo kết quả cuối cùng.

---

## 7. Cách Chạy Validator & Unit Test

Từ thư mục `nhom07-65httt/`:

```powershell
# Kiểm định đầy đủ (chỉ exit 0 khi đạt cả schema và ngưỡng >= 300 cặp thật, >= 20% gán chéo, >= 250 khóa duyệt)
python evaluation/validate_ground_truth.py

# Kiểm tra hợp lệ cấu trúc JSON/schema (bỏ qua fail exit code cho các ngưỡng thiếu dữ liệu thật)
python evaluation/validate_ground_truth.py --schema-only

# Chạy với catalog khóa học chính thức sau khi phát hành
python evaluation/validate_ground_truth.py --courses data/releases/<version>/courses.json

# Chạy unit test cho validator
python -m unittest discover -s evaluation -p "test_*.py" -v
```

---

## 8. Cách Sử Dụng Ground Truth Với `run_model_evaluation.py`

Sau khi validator trả trạng thái `BENCHMARK_READY_PASSED`, tiến hành đánh giá từ thư mục `nhom07-65httt/src/ai/`:

```powershell
python -m src.recommendations.run_model_evaluation `
  --courses ..\..\data\releases\<dataset_version_id>\courses.json `
  --ground-truth ..\..\evaluation\ground_truth.json `
  --dataset-version <dataset_version_id> `
  --output-dir reports\recommendations `
  --tune-m2-on-dev
```

---

## 9. Quy Trình Tạo Phiên Bản Dữ Liệu Mới

1. Cập nhật/phát hành catalog khóa học mới với `dataset_version_id` bất biến mới (không sửa ngầm dữ liệu của phiên bản cũ đã phát hành).
2. Đồng bộ `dataset_version_id` tương ứng trong `ground_truth.json` và `annotation_log.json`, rà soát lại mọi cặp bị thay đổi metadata khóa học.
3. Chạy lại `python evaluation/validate_ground_truth.py` và lưu kèm kết quả kiểm định vào PR trước khi chạy lại `run_model_evaluation.py`.

---

## 10. Giới Hạn Hiện Tại Và Dữ Liệu Còn Thiếu

| Hạng mục | Tình trạng thực tế hiện tại | Tác động |
|---|---|---|
| **Catalog khóa học đã duyệt** | `udemy_courses.csv` (3.001 dòng) thiếu `description`, `skills`, `level`, `price` (0 `approved_candidate`); `courses.json` mới có 5 khóa demo `needs_review`. | Chưa đạt ngưỡng mặc định `min_course_count = 250` của `run_model_evaluation.py`. |
| **Hồ sơ học viên thật (30–50 hồ sơ)** | Chưa có hồ sơ thực tế trong repo (chỉ có 2 mẫu `DEMO_ONLY`). | Chưa thể phân tích lỗi thật trên người dùng thực tế. |
| **Cặp nhãn thật (≥ 300 cặp)** | 0 cặp nhãn thật (chỉ có 5 cặp minh họa `DEMO_ONLY`). | Chưa đủ điều kiện chạy benchmark chính thức `M0/M1/M2`. |
| **Gán nhãn chéo (≥ 20%)** | 0 cặp gán nhãn chéo thật (`raw_agreement = null`, `cohens_kappa = null`). | Cần phối hợp thành viên khác gán độc lập ≥ 60 cặp khi bắt đầu đợt chấm thật. |
