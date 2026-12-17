# Intake Test & Level Conversion — Đặc tả bài kiểm tra đầu vào và quy đổi trình độ

> **Phạm vi:** Tài liệu đặc tả Task 2 (Intake Test + Level Conversion) thuộc Nhóm 07 – 65HTTT, dự án SmartEdu.  
> **Trạng thái cấu hình:** `proposed_mvp_pending_team_approval` — Các ngưỡng điểm, trọng số độ khó và tham số `confidence` trong `taxonomy/level_conversion_rules.json` là **đề xuất MVP chờ nhóm xác nhận** (chưa coi là chuẩn cố định cho đến khi nhóm review và hiệu chỉnh thực nghiệm).  
> **Nguồn sự thật dữ liệu:**
> - Ngân hàng câu hỏi: [`taxonomy/intake_questions.json`](../../taxonomy/intake_questions.json)
> - Quy tắc quy đổi cấp độ: [`taxonomy/level_conversion_rules.json`](../../taxonomy/level_conversion_rules.json)
> - Từ điển kỹ năng chuẩn: [`taxonomy/skills.json`](../../taxonomy/skills.json) (xem [Tài liệu Skill Taxonomy](skill-taxonomy.md))
> - Script kiểm định tự động: [`taxonomy/validate_intake.py`](../../taxonomy/validate_intake.py)

---

## 1. Mục tiêu và phạm vi

Bài kiểm tra đầu vào (**Intake Test**) cung cấp đánh giá nhanh (~5 phút, 20 câu trắc nghiệm một lựa chọn) nhằm:

1. Đo lường năng lực nền tảng ban đầu của học viên trên tập **10 kỹ năng cốt lõi** chuẩn hóa theo `skills.json` (thay thế bộ 5 câu hỏi tĩnh cục bộ hiện tại trong `IntakeTest.tsx`).
2. Quy đổi điểm từng kỹ năng sang `proficiency` chuẩn hóa trong `[0, 1]`, phân mức `BEGINNER` / `INTERMEDIATE` / `ADVANCED`, tính `confidence`, và xác định `current_skill_ids` cho mô hình gợi ý `M2` (`POST /recommendations/rank`).
3. Phân biệt rạch ròi giữa kỹ năng đã kiểm tra và **40 kỹ năng chưa kiểm tra** (bắt buộc giữ `null`, không suy đoán `0` hay `BEGINNER`), đồng thời phân biệt `assessed_level` (kết quả đo) với `target_level` (mục tiêu người học).

---

## 2. Cấu trúc ngân hàng câu hỏi (`taxonomy/intake_questions.json`)

### 2.1. Metadata cấp tệp

| Trường | Giá trị hiện tại | Ý nghĩa |
|---|---|---|
| `schema_version` | `"1.0"` | Phiên bản schema ngân hàng câu hỏi |
| `intake_version` | `"2026.11.1"` | Phiên bản nội dung bộ câu hỏi |
| `taxonomy_version` | `"2026.11.1"` | Tham chiếu đồng bộ với `taxonomy/skills.json` |
| `estimated_duration_minutes` | `5` | Thời gian làm bài ước tính (20 câu × 15 giây/câu) |
| `question_type` | `"single_choice"` | Trắc nghiệm 1 đáp án đúng (4 lựa chọn) |
| `assessed_skill_ids` | Mảng 10 `skill_id` | Danh sách 10 kỹ năng được bao phủ trong lượt thi |

### 2.2. Lược đồ mỗi phần tử trong `questions[]`

| Trường | Kiểu | Ràng buộc kiểm định | Mô tả |
|---|---|---|---|
| `question_id` | `string` | Duy nhất, không rỗng | Mã định danh ổn định (ví dụ `iq-ps-001`, `iq-sql-002`) |
| `skill_id` | `string` | Tồn tại trong `taxonomy/skills.json` | Kỹ năng duy nhất mà câu hỏi đánh giá |
| `tracks` | `string[]` | Không rỗng; thuộc 5 `track_id` chuẩn | Các lộ trình liên quan (`frontend-developer`, `backend-developer`, `data-analyst`, `ai-ml-engineer`, `devops-basics`) |
| `difficulty` | `enum` | `BEGINNER` \| `INTERMEDIATE` \| `ADVANCED` | Mức độ khó dùng làm trọng số khi tính `proficiency` |
| `prompt` | `string` | Không rỗng | Nội dung câu hỏi bằng tiếng Việt |
| `options` | `string[4]` | Đúng 4 phần tử | Danh sách 4 phương án trả lời |
| `correct_index` | `int` | `0`, `1`, `2`, hoặc `3` | Chỉ số đáp án đúng (0-based) |
| `explanation` | `string` | Không rỗng | Giải thích ngắn vì sao đáp án đúng |
| `estimated_seconds` | `number` | `> 0` | Thời gian dự kiến cho câu hỏi (hiện 15 giây) |
| `is_active` | `boolean` | Boolean | Cờ kích hoạt câu hỏi trong ngân hàng |

---

## 3. Độ phủ kỹ năng và phân bố độ khó

### 3.1. Danh sách 10 kỹ năng được đánh giá (20 câu hỏi, mỗi kỹ năng 2 câu)

| STT | `skill_id` | Lộ trình (`tracks`) | Độ khó câu 1 | Độ khó câu 2 | Tổng trọng số |
|---:|---|---|---|---|---:|
| 1 | `problem-solving` | Tất cả 5 track | `BEGINNER` (1.0) | `INTERMEDIATE` (2.0) | 3.0 |
| 2 | `programming-fundamentals` | Tất cả 5 track | `BEGINNER` (1.0) | `INTERMEDIATE` (2.0) | 3.0 |
| 3 | `relational-databases` | `backend-developer`, `data-analyst`, `ai-ml-engineer` | `BEGINNER` (1.0) | `INTERMEDIATE` (2.0) | 3.0 |
| 4 | `sql-fundamentals` | `backend-developer`, `data-analyst`, `ai-ml-engineer` | `BEGINNER` (1.0) | `ADVANCED` (3.0) | 4.0 |
| 5 | `http-fundamentals` | `frontend-developer`, `backend-developer`, `devops-basics` | `BEGINNER` (1.0) | `INTERMEDIATE` (2.0) | 3.0 |
| 6 | `javascript` | `frontend-developer`, `backend-developer` | `BEGINNER` (1.0) | `ADVANCED` (3.0) | 4.0 |
| 7 | `python-programming` | `backend-developer`, `data-analyst`, `ai-ml-engineer`, `devops-basics` | `BEGINNER` (1.0) | `ADVANCED` (3.0) | 4.0 |
| 8 | `git-version-control` | Tất cả 5 track | `BEGINNER` (1.0) | `INTERMEDIATE` (2.0) | 3.0 |
| 9 | `data-analysis` | `data-analyst`, `ai-ml-engineer` | `INTERMEDIATE` (2.0) | `ADVANCED` (3.0) | 5.0 |
| 10 | `machine-learning-fundamentals` | `ai-ml-engineer` | `INTERMEDIATE` (2.0) | `ADVANCED` (3.0) | 5.0 |

### 3.2. Phân bố độ khó toàn bài

- `BEGINNER`: **8 câu** (40%)
- `INTERMEDIATE`: **7 câu** (35%)
- `ADVANCED`: **5 câu** (25%)
- Tổng cộng: **20 câu** (nằm trong khung `[15, 25]` câu theo quy chuẩn).

### 3.3. Chính sách đối với 40 kỹ năng chưa được kiểm tra (`untested_skill_policy`)

Tổng bộ từ điển `taxonomy/skills.json` có **50 kỹ năng**. Vì bài kiểm tra đầu vào giới hạn trong ~5 phút, **40 kỹ năng còn lại** chưa có câu hỏi trong Intake Test:

> `data-structures-algorithms`, `linux-command-line`, `computer-networking-basics`, `software-testing`, `html`, `css`, `responsive-web-design`, `web-accessibility`, `typescript`, `react`, `frontend-state-management`, `nextjs`, `frontend-testing`, `object-oriented-programming`, `rest-api-design`, `fastapi-backend`, `database-orm-migrations`, `authentication-rbac`, `redis-caching-queues`, `api-security-testing`, `spreadsheet-analysis`, `descriptive-statistics`, `sql-analytics`, `python-data-analysis`, `data-validation`, `data-quality`, `etl-data-pipelines`, `star-schema-warehousing`, `bi-data-visualization`, `linear-algebra-probability`, `model-evaluation-metrics`, `deep-learning-fundamentals`, `nlp-text-processing`, `embeddings-vector-search`, `rag-llm-applications`, `docker-containers`, `docker-compose`, `ci-cd-github-actions`, `cloud-deployment-basics`, `monitoring-logging`.

Theo [Hợp đồng dữ liệu AI gợi ý & Analytics](ai-recommendation-analytics-contract.md) và `untested_skill_policy` trong `level_conversion_rules.json`:
- Kỹ năng không có câu hỏi nào trong lượt thi **bắt buộc giữ `null`** cho `proficiency`, `confidence`, `source` và `assessed_level`.
- **Không gán `proficiency = 0`**, không gán mặc định `BEGINNER`, và **không đưa vào `current_skill_ids`**.

---

## 4. Công thức tính điểm và quy tắc quy đổi (`taxonomy/level_conversion_rules.json`)

### 4.1. Trọng số độ khó (`difficulty_weights`)

| Độ khó (`difficulty`) | Trọng số $w_i$ |
|---|---:|
| `BEGINNER` | `1.0` |
| `INTERMEDIATE` | `2.0` |
| `ADVANCED` | `3.0` |

### 4.2. Tính điểm năng lực từng kỹ năng $\text{proficiency}(s)$

Với tập câu hỏi $Q_s$ mà học viên đã làm thuộc kỹ năng $s$ (và $y_i \in \{0, 1\}$ là kết quả đúng/sai của câu $i$):

$$\text{proficiency}(s) = \text{round}\!\left(\frac{\sum_{i \in Q_s} w_i \cdot y_i}{\sum_{i \in Q_s} w_i},\; 4\right)$$

- Kết quả nằm trong đoạn `[0.0, 1.0]`, làm tròn 4 chữ số thập phân (`proficiency_rounding_decimals: 4`).
- Nếu $Q_s = \emptyset$ (kỹ năng chưa được hỏi trong bài thi), $\text{proficiency}(s) = \text{null}$.

### 4.3. Tính điểm tổng toàn bài (`overall_score`)

Với toàn bộ tập câu hỏi $Q$ đã trả lời trong bài thi:

$$\text{overall\_score} = \text{round}\!\left(\frac{\sum_{i \in Q} w_i \cdot y_i}{\sum_{i \in Q} w_i},\; 4\right)$$

### 4.4. Ngưỡng ánh xạ cấp độ (`proficiency_thresholds` và `overall_level_thresholds`)

Cả điểm từng kỹ năng và điểm tổng toàn bài dùng cùng thang ngưỡng không giao nhau, phủ kín `[0.0, 1.0]`:

| Khoảng điểm | Level chuẩn | Nhãn tiếng Việt (`label_vi`) |
|---|---|---|
| `[0.0, 0.5)` (`0.0 <= score < 0.5`) | `BEGINNER` | Cơ bản |
| `[0.5, 0.8)` (`0.5 <= score < 0.8`) | `INTERMEDIATE` | Trung cấp |
| `[0.8, 1.0]` (`0.8 <= score <= 1.0`) | `ADVANCED` | Nâng cao |

### 4.5. Độ tin cậy phép đo (`confidence_rules`)

Công thức đề xuất (`method: "weighted_question_and_difficulty_coverage"`):

$$\text{confidence}(s) = \min\!\left(1.0,\; 0.7 \cdot \min\!\left(1.0,\; \frac{|Q_s|}{3}\right) + 0.3 \cdot \frac{|D_s|}{3}\right)$$

Trong đó:
- $|Q_s|$: số câu hỏi đánh giá kỹ năng $s$ (`reference_questions_per_skill = 3`, `question_count_weight = 0.7`).
- $|D_s|$: số mức độ khó khác nhau của $s$ xuất hiện trong $Q_s$ (`total_difficulty_levels = 3`, `difficulty_coverage_weight = 0.3`).
- Làm tròn 4 chữ số thập phân (`rounding_decimals = 4`).
- Với 2 câu hỏi ở 2 mức độ khó khác nhau (cấu hình hiện tại của 10 kỹ năng): $\text{confidence}(s) = 0.7 \times \frac{2}{3} + 0.3 \times \frac{2}{3} \approx 0.6667$.

> [!WARNING]
> **`is_calibrated_probability: false`:** Giá trị `confidence` chỉ phản ánh **độ đầy đủ của phép đo** theo số câu hỏi và độ phủ độ khó; đây **không phải** xác suất dự đoán hiệu suất đã được hiệu chuẩn thực nghiệm trên dữ liệu học viên.

### 4.6. Quy tắc xác định `current_skill_ids` cho AI Ranker (`current_skill_ids_rule`)

Một kỹ năng $s$ chỉ được đưa vào mảng `profile.current_skill_ids` (coi là kỹ năng đã nắm vững để tính skill gap và lộ trình) khi thỏa mãn **đồng thời**:
1. Số câu hỏi được đánh giá $|Q_s| \ge 2$ (`min_questions_assessed: 2`).
2. Điểm năng lực $\text{proficiency}(s) \ge 0.8$ (`min_proficiency: 0.8`).
3. Kỹ năng chưa được đánh giá (`exclude_unassessed: true`) tuyệt đối không đưa vào.

### 4.7. Phân biệt `assessed_level` và `target_level` (`target_level_policy`)

| Khái niệm | Ý nghĩa | `level_source` khi gửi AI | Quy tắc |
|---|---|---|---|
| `assessed_level` | Trình độ đo được khách quan từ `overall_score` của bài Intake Test | `intake_test` | Luôn lưu kết quả quy đổi từ bài kiểm tra; không bị ghi đè khi người học đổi nguyện vọng |
| `target_level` | Cấp độ mục tiêu dùng làm đầu vào cho gợi ý khóa học (`RecommendationProfile.target_level`) | `intake_test` (mặc định) hoặc `self_report` (nếu chỉnh sửa) | Mặc định khởi tạo bằng `assessed_level` với `level_source = "intake_test"`. Cho phép người học tự điều chỉnh (`allow_learner_override: true`); khi chỉnh sửa phải đổi `level_source = "self_report"` |

---

## 5. Ví dụ payload mẫu gửi sang AI Service (`POST /recommendations/rank`)

Theo schema `RecommendationProfile` và `SkillInput` trong [`src/ai/src/recommendations/api.py`](../../src/ai/src/recommendations/api.py#L67-L93):

- Giả sử học viên làm đủ 20 câu: đúng cả 2 câu `sql-fundamentals` (`proficiency = 1.0`, `confidence = 0.6667`), đúng 1 câu `BEGINNER` của `javascript` (`proficiency = 1/(1+3) = 0.25`, `confidence = 0.6667`), và chưa kiểm tra `react` (không truyền hoặc giữ `null` trong DB, không gán `0`).
- Chỉ `sql-fundamentals` thỏa mãn điều kiện `>= 2` câu và `proficiency >= 0.8` nên `current_skill_ids` chỉ chứa `["sql-fundamentals"]`.

```json
{
  "request_id": "550e8400-e29b-41d4-a716-446655440000",
  "student_id": "11111111-2222-3333-4444-555555555555",
  "dataset_version_id": "2026.11.1",
  "model": "M2",
  "top_k": 5,
  "profile": {
    "goals": [
      {
        "goal_id": "backend-developer",
        "label": "Backend Developer"
      }
    ],
    "current_skills": [
      {
        "skill_id": "sql-fundamentals",
        "label": "Truy vấn SQL cơ bản",
        "proficiency": 1.0,
        "source": "intake_test",
        "confidence": 0.6667
      },
      {
        "skill_id": "javascript",
        "label": "JavaScript",
        "proficiency": 0.25,
        "source": "intake_test",
        "confidence": 0.6667
      }
    ],
    "current_skill_ids": [
      "sql-fundamentals"
    ],
    "target_level": "INTERMEDIATE",
    "level_source": "intake_test"
  }
}
```

---

## 6. Hướng dẫn tích hợp cho các thành viên

### 6.1. Hướng dẫn Backend — Tài (`src/backend/`)

1. **Bổ sung router/endpoint mới** (hiện [`src/backend/app/api/v1/__init__.py`](../../src/backend/app/api/v1/__init__.py) chưa có route cho intake test hay student profile):
   - `GET /api/v1/intake-test/questions` — đọc từ `taxonomy/intake_questions.json` (lọc `is_active = true`, **loại bỏ `correct_index` và `explanation`** trước khi trả về client).
   - `POST /api/v1/intake-test/submit` — nhận danh sách `{question_id, selected_index}`, chấm điểm phía server theo `taxonomy/level_conversion_rules.json`, tính `proficiency`, `confidence`, `assessed_level`, `current_skill_ids`, lưu vào DB (`StudentProfiles` / `StudentSkills` / lịch sử làm bài) với `source = "intake_test"`.
   - `PATCH /api/v1/student-profile/target-level` (nếu cho phép override) — cập nhật `target_level` và chuyển `level_source = "self_report"` trong khi vẫn giữ nguyên `assessed_level`.
2. **Bắt buộc truyền tường minh `profile.current_skill_ids` khi gọi AI Service:**
   - Trong [`src/ai/src/recommendations/api.py`](../../src/ai/src/recommendations/api.py#L605-L617), hàm `_normalize_profile()` có nhánh fallback: nếu `profile.current_skill_ids` là `None` (`null`/không gửi) nhưng `profile.current_skills` có dữ liệu, AI Service sẽ **tự động gom toàn bộ `skill_id` trong `current_skills`** (kể cả kỹ năng mới đạt `0.25`) vào `current_skill_ids`.
   - Do đó Backend **bắt buộc luôn truyền tường minh `profile.current_skill_ids`** đã lọc theo `current_skill_ids_rule` (kể cả khi mảng rỗng `[]`).
3. **Đóng gói `taxonomy/` vào Docker image `api`:**
   - Trong [`src/python.Dockerfile`](../../src/python.Dockerfile#L11-L19), stage `api` hiện mới `COPY` `src/backend/app`, `src/backend/alembic`, `src/backend/alembic.ini` — chưa có `COPY taxonomy ./taxonomy`. Cần bổ sung `COPY --chown=appuser:appuser taxonomy ./taxonomy` (hoặc cấu hình đường dẫn tương ứng) để container API đọc được bộ câu hỏi và quy tắc quy đổi.

### 6.2. Hướng dẫn Frontend — Hoàng (`src/frontend/`)

1. **Thay thế bộ 5 câu hỏi tĩnh trong [`IntakeTest.tsx`](../../src/frontend/src/features/student/IntakeTest.tsx):**
   - Gọi API backend lấy danh sách 20 câu hỏi theo `taxonomy/intake_questions.json` (không lưu `correct_index` ở client).
   - Gửi bài làm lên backend qua `POST` và nhận kết quả quy đổi gồm `skill_id`, `proficiency`, `assessed_level`, `current_skill_ids`.
2. **Hiển thị nhãn tiếng Việt theo taxonomy:**
   - Ánh xạ `skill_id` sang `name_vi` từ `skills.json` (hoặc từ API response) thay vì tên chủ đề tự đặt.
   - Hiển thị rõ tách biệt `assessed_level` (kết quả đo) và `target_level` (mục tiêu người học chọn, nếu có chỉnh sửa).
3. **Khắc phục lệch key `localStorage` giữa các màn hình:**
   - Hiện tại [`IntakeTest.tsx`](../../src/frontend/src/features/student/IntakeTest.tsx#L83-L91) ghi kết quả vào `smartedu_intake_result_<email|id>`, [`StudentProfile.tsx`](../../src/frontend/src/features/student/StudentProfile.tsx#L72-L73) đọc `smartedu_learning_profile_<...>` và `smartedu_intake_result_<...>`, còn [`AiRecommendations.tsx`](../../src/frontend/src/features/student/AiRecommendations.tsx#L66-L73) lại tìm `smartedu_student_profile_<userId>` và `smartedu_intake_test_<userId>`.
   - Khi chuyển sang đọc/ghi qua Backend API, cần chuẩn hóa nguồn dữ liệu hồ sơ thống nhất (và dọn/đồng bộ key fallback `localStorage` nếu vẫn giữ cache tạm phía client) để `AiRecommendations.tsx` gửi đúng `skill_id`, `target_level` và `level_source`.

---

## 7. Hướng dẫn chạy kiểm định dữ liệu

Chạy từ thư mục `nhom07-65httt/`:

```bash
python taxonomy/validate_intake.py
```

Script chỉ sử dụng thư viện chuẩn Python (`json`, `sys`, `pathlib`) và kiểm tra tự động:
- Cú pháp JSON hợp lệ của `skills.json`, `intake_questions.json`, `level_conversion_rules.json`.
- Số lượng câu hỏi nằm trong `[15, 25]`, `question_id` duy nhất.
- Mọi `skill_id` tồn tại trong `skills.json`; mọi `tracks` hợp lệ trong 5 lộ trình chuẩn.
- Đúng 4 `options`, `correct_index` thuộc `{0, 1, 2, 3}`, `difficulty` hợp lệ, `prompt`/`explanation` không rỗng, `estimated_seconds > 0`.
- Ngưỡng điểm `proficiency_thresholds` và `overall_level_thresholds` liên tục, không chồng lặp, bao phủ `[0, 1]`, khớp tại các điểm biên `0.0`, `0.49`, `0.5`, `0.79`, `0.8`, `1.0`.
- `current_skill_ids_rule` và `untested_skill_policy.proficiency == null`.

---

## 8. Danh sách tham số đề xuất cần nhóm xác nhận

| Nhóm tham số | Giá trị MVP đề xuất hiện tại | Cần nhóm thống nhất |
|---|---|---|
| `difficulty_weights` | `BEGINNER: 1.0`, `INTERMEDIATE: 2.0`, `ADVANCED: 3.0` | Xác nhận tỷ lệ trọng số 1 : 2 : 3 giữa 3 độ khó |
| `proficiency_thresholds` & `overall_level_thresholds` | `[0.0, 0.5)` / `[0.5, 0.8)` / `[0.8, 1.0]` | Xác nhận ranh giới 0.5 và 0.8 sau thử nghiệm nội bộ |
| `current_skill_ids_rule` | `min_questions_assessed: 2`, `min_proficiency: 0.8` | Xác nhận ngưỡng đưa kỹ năng vào tập đã đạt cho M2 |
| `confidence_rules` | `0.7 * min(1, n/3) + 0.3 * (d/3)` (`is_calibrated_probability: false`) | Xác nhận công thức heuristic MVP hoặc hiệu chỉnh khi có dữ liệu thật |
| Số câu hỏi mỗi kỹ năng | 2 câu/kỹ năng cho 10 kỹ năng (tổng 20 câu) | Quyết định có tách chế độ chọn track để hỏi sâu hơn từng lộ trình ở phiên bản sau hay không |
