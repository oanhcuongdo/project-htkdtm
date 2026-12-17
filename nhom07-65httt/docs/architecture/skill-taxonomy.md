# Từ Điển Kỹ Năng Chuẩn (Skill Taxonomy) & Đồ Thị Tiên Quyết — SmartEdu

> **Phụ trách:** Triệu Thị Tuyết Mai (Nhóm 07 - 65HTTT) · **Phiên bản taxonomy:** `2026.11.1` · **Schema:** `1.0`  
> **Tệp nguồn dữ liệu:** [skills.json](../../taxonomy/skills.json) · [prerequisites.json](../../taxonomy/prerequisites.json) · [validate_taxonomy.py](../../taxonomy/validate_taxonomy.py)

Tài liệu này mô tả cấu trúc bộ từ điển kỹ năng chuẩn và đồ thị điều kiện tiên quyết dùng chung cho toàn bộ hệ thống SmartEdu: pipeline thu thập/chuẩn hóa dữ liệu (`data/`), Backend OLTP (`src/backend/`), mô hình gợi ý AI `M0/M1/M2` (`src/ai/`), Data Warehouse (`analytics/`), giao diện người học (`src/frontend/`) và bộ nhãn Ground Truth đánh giá mô hình.

---

## 1. Cấu Trúc Thư Mục `taxonomy/`

```text
nhom07-65httt/taxonomy/
├── skills.json            # Danh mục 5 lộ trình và 50 kỹ năng chuẩn hóa
├── prerequisites.json     # Đồ thị tiên quyết dạng edges + adjacency_list (DAG)
└── validate_taxonomy.py   # Script kiểm định JSON, ID, tham chiếu, chu trình và độ phủ
```

---

## 2. Quy Ước Đặt `skill_id` Và Chống Trùng Lặp

1. **Định dạng bắt buộc (`kebab-case` ASCII):**
   - Chỉ sử dụng chữ thường `a-z`, chữ số `0-9` và dấu gạch ngang `-` (`^[a-z0-9]+(?:-[a-z0-9]+)*$`).
   - Độ dài tối đa `64` ký tự (tương thích hoàn toàn với `DimSkill.skill_natural_key` 128 ký tự ở DW và `TargetSkillInput.skill_id` ở AI API).
   - Không dùng dấu tiếng Việt, không dùng khoảng trắng, không dùng dấu gạch dưới `_`.
2. **Tính ổn định và duy nhất (No Duplication):**
   - Mỗi kỹ năng chỉ được khai báo **1 bản ghi duy nhất** trong `skills.json`.
   - Kỹ năng dùng chung cho nhiều nghề nghiệp (ví dụ: `python-programming`, `sql-fundamentals`, `git-version-control`, `docker-containers`) dùng mảng `tracks` để gắn với nhiều lộ trình thay vì nhân bản `skill_id`.
   - Không đổi `skill_id` khi cập nhật `name_vi` hoặc bổ sung `synonyms` để tránh gãy dữ liệu lịch sử trong `RecommendationRuns`, `ModelEvaluations` hoặc `DimSkill`.

---

## 3. Cấu Trúc `taxonomy/skills.json`

### 3.1. Nhóm thông tin chung & 5 lộ trình (`tracks`)
- `schema_version`: phiên bản cấu trúc tệp (`"1.0"`).
- `taxonomy_version`: phiên bản nội dung từ điển (`"2026.11.1"`).
- `tracks`: gồm đúng 5 lộ trình chuẩn theo phân công:
  1. `frontend-developer` — Lập trình viên Frontend
  2. `backend-developer` — Lập trình viên Backend
  3. `data-analyst` — Chuyên viên Phân tích Dữ liệu
  4. `ai-ml-engineer` — Kỹ sư AI & Học máy
  5. `devops-basics` — DevOps cơ bản

### 3.2. Các trường của mỗi kỹ năng trong `skills[]`

| Trường | Kiểu | Vai trò & Quy ước |
|---|---|---|
| `skill_id` | `string` | Mã định danh duy nhất, bất biến (`kebab-case`). |
| `name` | `string` | Tên chuẩn giữ tương thích trực tiếp với `data/pipeline/skill_mapping.py`. |
| `canonical_name` | `string` | Tên kỹ năng chuẩn theo cấu trúc chuẩn của taxonomy (đồng bộ với `name`). |
| `name_vi` | `string` | Tên tiếng Việt đầy đủ để hiển thị trên giao diện và tài liệu. |
| `name_en` | `string` | Tên tiếng Anh chuẩn để đối chiếu nguồn quốc tế / mô hình embedding. |
| `aliases` | `string[]` | Danh sách bí danh không trùng chéo giữa các kỹ năng, dùng cho `skill_mapping.py`. |
| `synonyms` | `string[]` | Danh sách từ đồng nghĩa song ngữ (VN/EN, viết tắt phổ biến). |
| `tracks` | `string[]` | Danh sách `track_id` liên quan trong 5 lộ trình. |
| `level_hint` | `enum` | Gợi ý cấp độ phổ biến: `BEGINNER`, `INTERMEDIATE`, hoặc `ADVANCED`. |
| `description` | `string` | Mô tả ngắn phạm vi năng lực của kỹ năng. |

> **Lưu ý tương thích song song:** `name` và `aliases` được giữ cùng với `canonical_name` và `synonyms` để [skill_mapping.py](../../data/pipeline/skill_mapping.py) đọc được ngay bằng `load_taxonomy()` mà không phải sửa code pipeline đang có, đồng thời vẫn tuân thủ cấu trúc chuẩn hóa cho Backend, AI và Frontend.

---

## 4. Cấu Trúc `taxonomy/prerequisites.json`

Đồ thị tiên quyết được biểu diễn dưới dạng **Đồ thị có hướng không chu trình (DAG)** với hai cấu trúc đồng bộ hoàn toàn:

1. **`edges[]`** (dùng cho giải trình, kiểm duyệt, nạp bảng `SkillPrerequisites`):
   - `prerequisite_skill_id`: kỹ năng cần có trước.
   - `target_skill_id`: kỹ năng đích cần học tiếp theo.
   - `relation_type`: `"required"` (bắt buộc học trước) hoặc `"recommended"` (nên có nền tảng trước).
   - `rationale`: căn cứ chuyên môn giải thích vì sao cần học trước.
2. **`adjacency_list`** (dùng trực tiếp cho AI roadmap `M2` và kiểm tra tô-pô):
   - Là đối tượng JSON ánh xạ **mọi** `skill_id` trong `skills.json` tới mảng các `prerequisite_skill_id` trực tiếp.
   - Kỹ năng nền tảng gốc có giá trị là mảng rỗng `[]` (đã xác minh không có tiên quyết — tuân thủ nguyên tắc phân biệt `[]` và `null` trong [Hợp đồng dữ liệu AI & Analytics](./ai-recommendation-analytics-contract.md)).
   - Thống nhất chỉ dùng khóa `adjacency_list`, không dùng tên khác như `adjacency_map`.

---

## 5. Ánh Xạ Với 16 Kỹ Năng Hiện Có Trong `courses.json`

Toàn bộ 16 chuỗi kỹ năng trong 5 khóa học mẫu nội bộ ([courses.json](../../data/datasets/internal/courses.json)) đều ánh xạ 1–1 vào taxonomy:

| Kỹ năng trong `courses.json` | `skill_id` chuẩn | `canonical_name` |
|---|---|---|
| `Problem solving` | `problem-solving` | `Problem solving` |
| `Programming fundamentals` | `programming-fundamentals` | `Programming fundamentals` |
| `Python` | `python-programming` | `Python` |
| `Relational databases` | `relational-databases` | `Relational databases` |
| `SQL` | `sql-fundamentals` | `SQL` |
| `Data analysis` | `data-analysis` | `Data analysis` |
| `HTML` | `html` | `HTML` |
| `CSS` | `css` | `CSS` |
| `JavaScript` | `javascript` | `JavaScript` |
| `Web accessibility` | `web-accessibility` | `Web accessibility` |
| `HTTP` | `http-fundamentals` | `HTTP` |
| `REST API design` | `rest-api-design` | `REST API design` |
| `Testing` | `software-testing` | `Testing` |
| `Data validation` | `data-validation` | `Data validation` |
| `Data quality` | `data-quality` | `Data quality` |
| `ETL` | `etl-data-pipelines` | `ETL` |

---

## 6. Hướng Dẫn Sử Dụng Theo Vai Trò Thành Viên

### 6.1. Phạm Quang Huy — Pipeline Dữ Liệu (`data/`)
- **Tương thích ngay với `load_taxonomy()`:** Trong [skill_mapping.py](../../data/pipeline/skill_mapping.py), `yaml.safe_load()` đọc được trực tiếp JSON và trích xuất `name` + `aliases`. Do đó cấu hình `paths.taxonomy` có thể trỏ tới `../taxonomy/skills.json` khi nhóm thống nhất kích hoạt.
- **Đề xuất tích hợp thêm (cần nhóm duyệt nếu sửa code):**
  1. `skill_mapping.py` hiện đọc `entry.get("keywords", [])` để sinh `inferred_skills` và trả về tên hiển thị `item["name"]`. Nếu muốn gắn thêm `skill_id` vào bản ghi khóa học chuẩn hóa và dùng luôn `synonyms` làm từ khóa suy luận, Huy có thể mở rộng `load_taxonomy()` đọc `skill_id` và rơi về `synonyms`/`aliases` khi không có `keywords`.
  2. Khóa mẫu trong [courses.json](../../data/datasets/internal/courses.json) đã khớp 100% trường `name` của `skills.json`.

### 6.2. Trần Văn Tài — Backend & Database (`src/backend/`)
- Khi triển khai các bảng kế hoạch `Skills` và `SkillPrerequisites`:
  - Dùng `skill_id` làm khóa định danh nghiệp vụ (hoặc cột `slug`/`code` unique) để khớp đồng bộ với AI service và DW (`DimSkill.skill_natural_key`).
  - Seed dữ liệu từ `taxonomy/skills.json` (`canonical_name`, `name_vi`, `name_en`, `description`) và `taxonomy/prerequisites.json` (`edges[]`).
  - Khi trả dữ liệu khóa học hoặc hồ sơ sang `POST /recommendations/rank`, gửi đủ `skill_id` và `label` (ví dụ `name_vi` hoặc `canonical_name`).

### 6.3. Nguyễn Văn Tiến — AI Recommender & BI/DW (`src/ai/`, `analytics/`)
- **Cho mô hình `M2` & Roadmap (`m2_hybrid.py`):**
  - Trường `skill_prerequisites` trong request `POST /recommendations/rank` nhận **trực tiếp** đối tượng `adjacency_list` từ `taxonomy/prerequisites.json` (với mọi `skill_id` cần dựng lộ trình).
  - Hàm `build_skill_roadmap(target_skill_ids, completed_skill_ids, prerequisites)` trong [m2_hybrid.py](../../src/ai/src/recommendations/m2_hybrid.py) yêu cầu đồ thị không chu trình và mọi nút tham chiếu đều phải có key trong `prerequisites` — yêu cầu này đã được `validate_taxonomy.py` kiểm chứng đạt 100%.
  - Thành phần `G` (skill gap coverage) dùng đúng `skill_id` chuẩn hóa giữa `profile.current_skill_ids`, `target_skills` và `course.skill_ids`.
- **Cho Data Warehouse (`analytics/`):**
  - `DimSkill.skill_natural_key` ánh xạ trực tiếp với `skill_id`, còn `DimSkill.skill_name` dùng `canonical_name` (hoặc `name_vi` tùy quy ước hiển thị dashboard).

### 6.4. Nguyễn Việt Hoàng — Frontend & UI (`src/frontend/`)
- Sử dụng danh sách trong `skills.json` để hiển thị multi-select kỹ năng ở màn hình Hồ sơ học tập (`StudentProfile.tsx`), lọc danh mục theo kỹ năng và gắn nhãn lộ trình (`tracks`).
- Khi hiển thị cho sinh viên Việt Nam, ưu tiên `name_vi` kèm phụ đề `name_en` (hoặc `canonical_name`), nhưng **khi gửi API luôn gửi `skill_id`**.
- Màn hình `SkillRoadmap.tsx` có thể sử dụng thứ tự bước trả về từ AI (`RoadmapStep`) kết hợp `name_vi` và `description` từ `skills.json` để diễn giải trực quan từng nút.

### 6.5. Triệu Thị Tuyết Mai — Ground Truth, Intake Test & QA
- Bộ câu hỏi Intake Test và bộ nhãn Ground Truth (≥300 cặp hồ sơ–khóa) sử dụng thống nhất `skill_id` từ `skills.json` và đối chiếu điều kiện tiên quyết theo `prerequisites.json` (`relation_type = "required"` là ràng buộc cứng khi chấm nhãn `0` cho ca vi phạm tiên quyết).

---

## 7. Kiểm Định Tự Động

Chạy lệnh sau tại thư mục gốc `nhom07-65httt/`:

```powershell
python taxonomy/validate_taxonomy.py
```

Script kiểm tra tự động 6 nhóm điều kiện:
1. Cú pháp JSON hợp lệ cho `skills.json` và `prerequisites.json`.
2. Đủ 10 trường bắt buộc trên từng kỹ năng, `skill_id` đúng chuẩn `kebab-case` và không trùng lặp, không trùng chéo `name`/`aliases` chuẩn hóa giữa hai kỹ năng khác nhau.
3. Toàn bộ 5 lộ trình đều được bao phủ và không có `track_id` lạ.
4. `prerequisites.json` dùng đúng `adjacency_list` (cấm lẫn `adjacency_map`), không có self-loop, không có cạnh trùng, mọi `skill_id` tham chiếu đều tồn tại và `edges` khớp 100% với `adjacency_list`.
5. Đồ thị là DAG thực sự (0 chu trình) thông qua thuật toán sắp xếp tô-pô Kahn.
6. Bao phủ 100% các kỹ năng đang xuất hiện trong `data/datasets/internal/courses.json`.
