# Rubric Chấm Nhãn Ground Truth — SmartEdu Recommender (`M0` / `M1` / `M2`)

> **Phạm vi:** Nhiệm vụ 3 — Nhóm 07 (`nhom07-65httt`), lớp 65HTTT.
> **Mục đích:** Quy định bộ tiêu chí chấm nhãn thủ công cho các cặp `(learner_key, course_id)` phục vụ đánh giá công bằng, độc lập và tái lập ba mô hình `M0` (TF-IDF), `M1` (Semantic Embedding) và `M2` (Hybrid + Roadmap) qua [`src/ai/src/recommendations/run_model_evaluation.py`](../src/ai/src/recommendations/run_model_evaluation.py).

---

## 1. Nguyên Tắc Bắt Buộc Khi Gán Nhãn

1. **Nguyên tắc gán nhãn mù (Blind Annotation):** Người gán nhãn **tuyệt đối không được xem** thứ hạng, điểm số (`S`, `G`, `L`, `total_score`) hoặc lời giải thích do `M0`, `M1`, `M2` sinh ra trước và trong khi chấm nhãn.
2. **Độc lập và trung thực dữ liệu:** Mọi nhãn phải dựa trên bằng chứng đối chiếu giữa hồ sơ học viên (`goals`, `current_skill_ids`, `target_skills`, `target_level`, `constraints`) và metadata đã chuẩn hóa của khóa học (`title`, `description`, `skill_ids`, `level`, `prerequisite_course_ids`, `price_amount`, `required_hours_per_week`, `approval_status`).
3. **Không suy diễn khi thiếu dữ liệu:** Tuân thủ quy ước `null` của dự án ([`ai-recommendation-analytics-contract.md`](../docs/architecture/ai-recommendation-analytics-contract.md)) — không tự gán nhãn `0` khi nguyên nhân chỉ là thiếu thông tin để kết luận; chuyển sang trạng thái `needs_review`.
4. **Dùng chuẩn từ điển kỹ năng:** Mọi `skill_id` tham chiếu phải tồn tại trong [`taxonomy/skills.json`](../taxonomy/skills.json) và quan hệ tiên quyết kỹ năng đối chiếu theo [`taxonomy/prerequisites.json`](../taxonomy/prerequisites.json).

---

## 2. Thang Điểm Ba Mức Độ Phù Hợp (`0` / `1` / `2`)

Trong `ground_truth.json`, mỗi cặp `(learner_key, course_id)` thuộc tập `relevance` nhận đúng một giá trị số nguyên `0`, `1` hoặc `2`:

### 2.1. Nhãn `2` — Rất phù hợp (`Highly Relevant`)

Một khóa học được chấm nhãn **`2`** khi thỏa mãn **đồng thời** tất cả các điều kiện sau:

- **Khớp mục tiêu học tập:** Nội dung khóa học gắn trực tiếp với `goals` hoặc lộ trình nghề nghiệp mục tiêu của học viên.
- **Bao phủ đáng kể kỹ năng mục tiêu còn thiếu:** Khóa học dạy trực tiếp ít nhất một kỹ năng cốt lõi (hoặc ≥ 50% tổng trọng số) trong tập **kỹ năng mục tiêu còn thiếu** của học viên.
- **Phù hợp trình độ:** `course.level` khớp với `profile.target_level` (hoặc `course.level == "ALL_LEVELS"`).
- **Không vi phạm tiên quyết:** Thỏa mãn mọi `prerequisite_course_ids` (đã nằm trong `completed_course_ids`) và mọi cạnh `relation_type = "required"` trong `taxonomy/prerequisites.json` cho kỹ năng khóa học giảng dạy.
- **Không vi phạm ràng buộc cứng:** `approval_status == "approved"` (và `quality_status == "approved_candidate"` nếu có), đúng `allowed_offer_types`, không nằm trong `purchased/enrolled/completed/exclude_course_ids`, giá nằm trong `max_budget_amount` (cùng `currency`) và tải học nằm trong `available_hours_per_week`.

### 2.2. Nhãn `1` — Phù hợp một phần (`Partially Relevant`)

Một khóa học được chấm nhãn **`1`** khi **không vi phạm tiên quyết hay ràng buộc cứng**, đồng thời rơi vào một hoặc các tình huống sau:

- Liên quan đến hướng `goals` của học viên nhưng chỉ đáp ứng một phần phụ hoặc bổ sung được tỷ lệ nhỏ kỹ năng mục tiêu còn thiếu (ví dụ chỉ phủ 1 kỹ năng bổ trợ thay vì kỹ năng trọng tâm).
- Chênh lệch đúng **1 bậc trình độ** nhưng vẫn học được hợp lý theo hướng tiếp nối (ví dụ học viên ở mức `BEGINNER` và khóa ở `INTERMEDIATE` sau khi đã có nền tảng tiên quyết tối thiểu; hoặc học viên ở `INTERMEDIATE` học khóa `BEGINNER` để lấp lỗ hổng một kỹ năng mới chưa biết).
- Bao phủ kỹ năng mục tiêu còn thiếu nhưng có kèm khoảng 30%–60% nội dung trùng với kỹ năng học viên đã thành thạo (`current_skill_ids`).

### 2.3. Nhãn `0` — Không phù hợp / Không hợp lệ (`Not Relevant / Invalid`)

Một khóa học được chấm nhãn **`0`** khi rơi vào bất kỳ trường hợp nào sau đây:

- **Không liên quan mục tiêu:** Chủ đề và `skill_ids` của khóa học không phục vụ `goals` hoặc `target_skills` của học viên.
- **Trùng lặp kỹ năng đã thành thạo:** Khóa học chỉ dạy các kỹ năng đã có trong `current_skill_ids` của học viên (không tạo ra giá trị bổ sung kỹ năng mới).
- **Chênh lệch trình độ quá lớn:** Lệch **2 bậc** (học viên `BEGINNER` với khóa `ADVANCED`, hoặc học viên đã `ADVANCED` ở chính nhóm kỹ năng đó với khóa nhập môn `BEGINNER`).
- **Vi phạm điều kiện tiên quyết bắt buộc:**
  - Khóa học có `prerequisite_course_ids` mà học viên chưa hoàn thành (`completed_course_ids`), hoặc
  - Khóa học dạy kỹ năng đích đòi hỏi `prerequisite_skill_id` có `relation_type = "required"` trong `taxonomy/prerequisites.json` mà học viên chưa có trong `current_skill_ids` (và bản thân khóa học không dạy bổ sung phần nền tảng đó).
- **Vi phạm ràng buộc cứng đã xác định:** Vượt `max_budget_amount` (cùng `currency`), vượt `available_hours_per_week`, sai `allowed_offer_types`, hoặc khóa học đã bị người học mua/ghi danh/hoàn thành trước đó.

---

## 3. Quy Tắc Xử Lý Các Tình Huống Đặc Biệt & Thiếu Dữ Liệu

### 3.1. Trường hợp thiếu dữ liệu (`needs_review`)
- **Tuyệt đối không tự động gán nhãn `0`** khi hồ sơ học viên hoặc bản ghi khóa học thiếu thông tin cốt lõi cần để phán đoán (ví dụ khóa học có `level: null`, `skill_ids: null`, `description: null`, hoặc `prerequisite_course_ids: null`).
- Những cặp này phải được ghi trong `annotation_log.json` với trạng thái `annotation_status: "needs_review"` kèm lý do thiếu trường nào (`missing_fields`), **không đưa vào tập `relevance` chính thức của `ground_truth.json`** cho đến khi dữ liệu nguồn được bổ sung và xác minh.

### 3.2. Phân biệt `skill_prerequisites` và `prerequisite_course_ids`

| Khía cạnh | Tiên quyết kỹ năng (`skill_prerequisites` / `prerequisites.json`) | Tiên quyết khóa học (`prerequisite_course_ids`) |
|---|---|---|
| **Mức độ biểu diễn** | Quan hệ giữa các `skill_id` trong đồ thị DAG (ví dụ `html` -> `javascript` -> `react`). | Quan hệ giữa các `course_id` (học khóa A trước khi đăng ký khóa B). |
| **Cách dùng trong AI Service** | Dùng cho `M2` (`build_skill_roadmap()`) để sắp xếp lộ trình học trước–sau. | Dùng trong `candidate_filter.py` (lọc cứng trước khi xếp hạng cho cả `M0/M1/M2`). |
| **Cách xử lý khi chấm Rubric** | Nếu học viên thiếu cạnh `relation_type = "required"` và khóa học không dạy lại nền tảng đó -> chấm **`0`**. Cạnh `relation_type = "recommended"` không bắt buộc chấm `0`, có thể hạ từ `2` xuống `1` nếu người học thiếu nền tảng bổ trợ. | Nếu `prerequisite_course_ids` chưa nằm trong `completed_course_ids` (hoặc `prerequisite_course_ids` bị `null` ở catalog chưa kiểm định) -> chấm **`0`** (hoặc `needs_review` nếu catalog chưa hoàn chỉnh). |

### 3.3. Cách xác định kỹ năng mục tiêu còn thiếu
Gọi $T$ là tập `skill_id` trong `target_skills` của hồ sơ học viên và $C$ là tập `current_skill_ids` (chỉ gồm các kỹ năng đã nắm vững theo quy chuẩn Intake Test: làm ≥ 2 câu và `proficiency >= 0.8`, hoặc đã xác minh).

$$\text{MissingTargetSkills} = T \setminus C$$

- Một khóa học chỉ được tính giá trị lấp lỗ hổng (tương ứng thành phần `G` trong `M2`) trên tập $\text{CourseSkills} \cap (T \setminus C)$.
- Nếu $\text{CourseSkills} \subseteq C$ (toàn bộ kỹ năng khóa dạy đều đã thành thạo), giá trị lấp lỗ hổng bằng `0` -> chấm nhãn **`0`**.

### 3.4. Khóa học bao phủ nhiều kỹ năng (`Multi-skill Courses`)
- Xét tổng trọng số kỹ năng mục tiêu còn thiếu mà khóa bao phủ: $\sum_{s \in \text{CourseSkills} \cap (T \setminus C)} w_s / \sum_{s \in T \setminus C} w_s$.
- Chỉ tính các kỹ năng đã được xác minh (`direct_skills` hoặc `skill_ids` đã rà soát). Không cộng điểm dựa trên `inferred_skills` chưa được duyệt.
- Nếu khóa học vừa dạy 1 kỹ năng tiên quyết và 1 kỹ năng đích nối tiếp nhau trong cùng giáo trình (ví dụ dạy cả `html` và `css` cho người mới bắt đầu chưa biết `html`), không coi là vi phạm tiên quyết giữa hai kỹ năng đó.

### 3.5. Khóa học thiếu `level` hoặc thiếu thời lượng (`duration_minutes` / `required_hours_per_week`)
- **Thiếu `level` (`null`):** Gắn `needs_review`; không suy đoán từ tiêu đề để tự chấm nhãn chính thức.
- **Thiếu `required_hours_per_week` (`null`):** Nếu hồ sơ học viên **không đặt giới hạn** `available_hours_per_week` (`null`), vẫn đánh giá bình thường theo mục tiêu, kỹ năng, cấp độ và tiên quyết. Nếu hồ sơ học viên **có đặt giới hạn** `available_hours_per_week`, theo quy tắc fail-closed của `candidate_filter.py`, ứng viên thiếu tải học/tuần sẽ bị loại -> ghi chú cảnh báo và không chọn làm cặp nhãn dương (`1` hoặc `2`). Không suy ra `required_hours_per_week` từ tổng `duration_minutes`.

### 3.6. Khóa học trùng lặp (`Duplicate` / `Near-Duplicate`)
- Chỉ gán nhãn các khóa học có `duplicate_status = "unique"` (hoặc bản ghi đại diện duy nhất đã được chọn trong `dataset_version_id`).
- Nếu phát hiện 2 khóa học trong catalog trùng hoặc gần trùng nội dung cho cùng 1 hồ sơ, gắn cờ báo cho phụ trách dữ liệu (`data/`) và **không đưa đồng thời cả hai bản trùng** vào `relevance` của cùng một `learner_key` để tránh bóp méo `NDCG@5` và `Precision@5`.

### 3.7. Dữ liệu không rõ nguồn gốc hoặc chưa duyệt
- Khóa học có `quality_status != "approved_candidate"`, `approval_status != "approved"`, thiếu `source_name`/`canonical_url`, hoặc xuất phát từ nguồn chưa được cấp phép **tuyệt đối không được chấm nhãn dương hay đưa vào benchmark chính thức**.
- Mọi bản ghi thử nghiệm chỉ dùng dữ liệu demo/mẫu phải gắn nhãn trạng thái `DEMO_ONLY` rõ ràng.

---

## 4. Ví Dụ Minh Họa Cho Từng Nhãn (`0`, `1`, `2`)

Giả sử hồ sơ mẫu `learner_demo` có mục tiêu `frontend-developer`, `target_level = "INTERMEDIATE"`, `current_skill_ids = ["problem-solving", "programming-fundamentals", "html", "css", "javascript"]`, `target_skills = [{"skill_id": "react", "weight": 0.5}, {"skill_id": "typescript", "weight": 0.3}, {"skill_id": "frontend-testing", "weight": 0.2}]`.

| Khóa học ứng viên (giả định đã `approved`) | Phân tích đối chiếu | Nhãn | Lý do |
|---|---|---:|---|
| *React & TypeScript Thực Chiến (Intermediate)* (`skill_ids: ["react", "typescript"]`, `level: "INTERMEDIATE"`, `prerequisite_course_ids: []`) | Phủ 80% trọng số kỹ năng thiếu (`react`, `typescript`); đúng `INTERMEDIATE`; đã đủ tiên quyết `javascript`. | **`2`** | Đáp ứng trực tiếp mục tiêu, bao phủ trọng tâm kỹ năng thiếu, khớp trình độ và không vi phạm tiên quyết. |
| *Kiểm Thử Giao Diện Với Vitest & Testing Library* (`skill_ids: ["frontend-testing"]`, `level: "BEGINNER"`, `prerequisite_course_ids: []`) | Chỉ phủ 20% trọng số kỹ năng thiếu (`frontend-testing`), lệch 1 bậc (`BEGINNER` vs `INTERMEDIATE`), nhưng vẫn bổ ích và không vi phạm tiên quyết. | **`1`** | Phù hợp một phần do độ phủ kỹ năng mục tiêu hẹp và lệch 1 bậc trình độ. |
| *HTML & CSS Nhập Môn Cho Người Mới* (`skill_ids: ["html", "css"]`, `level: "BEGINNER"`) | Toàn bộ `html`, `css` đều đã nằm trong `current_skill_ids`, không bổ sung kỹ năng mới nào trong `target_skills`. | **`0`** | Trùng lặp hoàn toàn kỹ năng người học đã thành thạo. |
| *Next.js Fullstack Nâng Cao* (`skill_ids: ["nextjs"]`, `level: "ADVANCED"`, trong khi học viên chưa có `react`) | Theo `prerequisites.json`, `nextjs` yêu cầu (`required`) kỹ năng `react`; học viên chưa có `react` và lệch 1–2 cấp độ với phần nâng cao. | **`0`** | Vi phạm điều kiện tiên quyết kỹ năng bắt buộc (`react -> nextjs`). |

---

## 5. Quy Trình Gán Nhãn Chéo & Phân Xử Bất Đồng

1. **Tỷ lệ gán nhãn kép bắt buộc:** Tối thiểu **20%** tổng số cặp trong Ground Truth (tức ≥ 60 cặp khi tổng ≥ 300 cặp), phân bổ đều trên cả tập `dev` và `test` và cả 5 lộ trình (`tracks`).
2. **Độc lập hai vòng:**
   - Annotator 1 và Annotator 2 chấm **độc lập hoàn toàn** trên cùng tập cặp được phân công, lưu thành các bản ghi riêng trong `annotation_log.json` (không ghi đè nhãn của nhau).
   - Cả hai phải ghi rõ `rationale` và `evidence` (các trường đã kiểm tra).
3. **Đo độ đồng thuận:** Sau khi đủ dữ liệu gán nhãn thật, tính **Raw Agreement** (tỷ lệ khớp nhãn hoàn toàn) và **Cohen's Kappa ($\kappa$)** bằng `validate_ground_truth.py`.
   - Mục tiêu khuyến nghị: $\kappa \ge 0.70$ (đồng thuận khá–tốt). Nếu $\kappa < 0.60$, hai người gán cần rà soát lại cách hiểu rubric và hiệu chỉnh hướng dẫn trước khi chấm tiếp.
4. **Quy tắc phân xử (Adjudication) khi `label_1 != label_2`:**
   - **Bước 1 (Kiểm tra điều kiện loại trừ cứng):** Nếu một bên phát hiện vi phạm `required` prerequisite, trùng lặp 100% kỹ năng đã có, hoặc vi phạm hard filter (`budget`, `hours`, `prerequisite_course_ids`) có bằng chứng rõ trong metadata -> nhãn cuối bắt buộc là **`0`** theo nguyên tắc an toàn.
   - **Bước 2 (Kiểm tra thiếu dữ liệu):** Nếu bất đồng phát sinh do bản ghi khóa học thiếu thông tin mô tả/kỹ năng/cấp độ -> chuyển sang `needs_review` và tạm loại khỏi tập nhãn chính thức.
   - **Bước 3 (Phân xử chuyên môn):** Với bất đồng giữa `1` và `2` (hoặc `0` và `1` do mức độ liên quan), người phân xử (nhóm trưởng hoặc thành viên thứ 3 không tham gia chấm cặp đó, hoặc hai bên họp đối chiếu mục 2 & 3 của Rubric) quyết định `final_label`, điền đầy đủ đối tượng `adjudication` (`adjudicator_id`, `status: "resolved"`, `reason`, `adjudicated_at`) trong `annotation_log.json`.
