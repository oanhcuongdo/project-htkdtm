# Rubric kiểm định Explanation của hệ thống gợi ý SmartEdu (M0/M1/M2)

> **Phạm vi:** Task 4 – Phân tích lỗi AI & Kiểm định giải thích.
> **Nguồn kiểm tra:** trace do `src/ai/src/recommendations/explanation_builder.py` tạo và response của `src/ai/src/recommendations/api.py`.
> **Nguyên tắc:** chỉ kết luận từ snapshot đầu vào, snapshot khóa học và hồ sơ nguồn tại đúng `dataset_version_id`; không suy đoán dữ liệu bị thiếu.

## 1. Đơn vị đánh giá và cách lấy mẫu

- Một mẫu là **một explanation của một khóa học ở một vị trí Top-5**, không phải một request hoàn chỉnh.
- Mỗi mẫu phải giữ nguyên `request_id`, `model_name` (`M0`, `M1`, `M2`), `model_version`, `dataset_version_id`, `rank` (1–5), `course_id` và thời điểm thu thập.
- Khi so sánh ba mô hình, dùng cùng `comparison_group_id` cho cùng một hồ sơ/request và cùng phiên bản catalog. Không ghép kết quả khác dataset version.
- Mục tiêu tối thiểu: 30 explanation thực tế. Có thể phân bố giữa M0/M1/M2; báo cáo phải công khai số mẫu của từng mô hình và từng hạng Top-5. Không tạo mẫu giả để đạt số lượng.
- Ẩn danh người học: `learner_key` trong bộ kiểm định phải là mã giả danh, không ghi email, số điện thoại, họ tên hoặc dữ liệu định danh.

## 2. Bốn mức kết luận cho từng claim

| Verdict | Ý nghĩa | Quy tắc áp dụng |
|---|---|---|
| `CORRECT` | Đúng | Nội dung claim khớp hoàn toàn các trường nguồn được trỏ tới; phép so sánh/tính toán cũng đúng. |
| `PARTIALLY_CORRECT` | Đúng một phần | Có phần đúng nhưng thiếu ngữ cảnh, diễn đạt quá mức, hoặc một phần giá trị/quan hệ không chính xác. Ghi rõ phần đúng và phần sai/thiếu. |
| `INCORRECT` | Sai | Mâu thuẫn với snapshot nguồn, tính toán sai, gán nhầm hồ sơ/khóa học, hoặc khẳng định điều mà dữ liệu nguồn phủ định. |
| `INSUFFICIENT_EVIDENCE` | Không đủ bằng chứng | Trường nguồn null/thiếu, snapshot không đầy đủ hoặc không thể xác minh. Không tự chuyển thành `INCORRECT`. |

## 3. Kiểm tra theo loại claim

### 3.1. `skill_gap` – Kỹ năng mục tiêu còn thiếu

Đối chiếu đồng thời:
- `input_snapshot.target_skills`;
- `input_snapshot.current_skill_ids`;
- `course_snapshot.skill_ids`.

Claim chỉ đúng khi skill được nêu vừa thuộc tập kỹ năng mục tiêu, vừa chưa có trong kỹ năng hiện tại, vừa có trong `skill_ids` của khóa học. Kiểm tra `skill_id`, nhãn và trọng số; không coi `skills` dạng text là bằng chứng tương đương `skill_ids` chuẩn hóa. Nếu một trong các nguồn thiết yếu là `null`, dùng `INSUFFICIENT_EVIDENCE`.

### 3.2. `level_fit` – Mức độ phù hợp trình độ

Đối chiếu `input_snapshot.target_level`, `course_snapshot.level` và `explanation.level_fit`. Kiểm tra cả hai mức và giá trị `fit`; không chỉ dựa vào câu chữ. Quy tắc tính mức phù hợp nằm trong `_level_fit()` của `explanation_builder.py`. Nếu thiếu một trong hai mức, không chấm đúng/sai cho kết luận mức độ phù hợp.

### 3.3. `prerequisite` – Điều kiện tiên quyết

Đối chiếu `input_snapshot.course_prerequisites[course_id]` với `input_snapshot.filter_profile.completed_course_ids` và `explanation.prerequisites`.
- `verified=true` chỉ hợp lệ khi danh sách tiên quyết được biết đầy đủ và mọi khóa bắt buộc đã hoàn thành.
- Danh sách tiên quyết rỗng có thể được xác nhận là không có tiên quyết nếu snapshot có khóa tương ứng với mảng rỗng.
- `null`, thiếu khóa trong bản đồ tiên quyết hoặc thiếu lịch sử hoàn thành không phải bằng chứng rằng người học đã đáp ứng tiên quyết.
- Phân biệt tiên quyết khóa học (`course_prerequisites`) với tiên quyết kỹ năng (`skill_prerequisites`).

### 3.4. `price` – Giá và ngân sách

Đối chiếu `course_snapshot.price_amount`, `course_snapshot.price_currency`, `input_snapshot.filter_profile.max_budget_amount`, `budget_currency` và `explanation.price`.
- Không đổi tiền tệ hoặc tự quy đổi nếu không có tỷ giá/nguồn được ghi nhận.
- `within_budget` chỉ có thể kết luận khi giá, tiền tệ và ngân sách tương thích đều có dữ liệu.
- Giá `null` không có nghĩa là miễn phí hoặc bằng 0.

### 3.5. `time` – Thời lượng và tải học

Đối chiếu `course_snapshot.duration_minutes`, `required_hours_per_week`, `input_snapshot.filter_profile.available_hours_per_week` và `explanation.time`.
- Phân biệt tổng thời lượng khóa học (phút) với tải học mỗi tuần (giờ/tuần).
- Chỉ xác nhận `within_available_hours` khi cả tải học yêu cầu và thời gian khả dụng đều có dữ liệu.
- Không suy ra tải học hàng tuần từ tổng thời lượng nếu không có quy tắc phân bổ được khai báo.

## 4. Kết luận tổng thể cho một explanation

Ghi `explanation_verdict` theo quy tắc ưu tiên:
1. Có ít nhất một claim `INCORRECT` → `INCORRECT`.
2. Không có claim sai nhưng có claim `PARTIALLY_CORRECT`, hoặc trộn claim đúng với claim không đủ bằng chứng → `PARTIALLY_CORRECT`.
3. Tất cả claim được kiểm chứng đều `CORRECT` và có ít nhất một claim kiểm chứng được → `CORRECT`.
4. Không có claim kiểm chứng được (không có claim hoặc tất cả là `INSUFFICIENT_EVIDENCE`) → `INSUFFICIENT_EVIDENCE`.

Mỗi claim phải có `checked_source_values` và `reviewer_note`; lưu đúng các giá trị nguồn đã đối chiếu, không chỉ ghi “đã kiểm tra”.

## 5. Chỉ số Explanation–Data Match Rate

`match_rate = số claim CORRECT / (CORRECT + PARTIALLY_CORRECT + INCORRECT)`.

- `INSUFFICIENT_EVIDENCE` được báo cáo riêng và **không** đưa vào mẫu số vì không thể kết luận độ khớp.
- `PARTIALLY_CORRECT` không được tính là khớp hoàn toàn.
- Nếu không có claim đủ bằng chứng, match rate là `null`, không phải 0% hay 100%.
- Mục tiêu Task 4: match rate ≥ 90% trên các claim có thể xác minh; đồng thời công bố số claim không đủ bằng chứng để tránh che giấu thiếu hụt dữ liệu.

## 6. Phân loại lỗi gốc

Mỗi failure case dùng một nguyên nhân chính:

- `DATA`: dữ liệu catalog/hồ sơ thiếu, sai, cũ, sai chuẩn hoặc không đồng nhất.
- `LABELS`: nhãn, skill mapping, mức độ hoặc dữ liệu ground truth không phù hợp.
- `FILTERING`: candidate filter giữ khóa không hợp lệ hoặc loại nhầm khóa hợp lệ; sai ở điều kiện ngân sách, thời gian, trạng thái hay tiên quyết.
- `EMBEDDING`: biểu diễn ngữ nghĩa/embedding làm sai thứ tự hoặc không phản ánh nội dung liên quan.
- `WEIGHTS`: trọng số hoặc thành phần điểm M2 làm kết quả lệch kỳ vọng.

Chỉ ghi nhận lỗi khi có trace và bằng chứng nguồn đủ để tái hiện/đối chiếu. Nếu mới là giả thuyết, ghi rõ `root_cause_status = "HYPOTHESIS"`; không trình bày như nguyên nhân đã xác nhận.

## 7. Quy tắc báo cáo

Báo cáo phải nêu số lượng mẫu theo M0/M1/M2, rank 1–5, verdict, loại claim, tỷ lệ không đủ bằng chứng, match rate và số failure case theo nhóm nguyên nhân. Mỗi lỗi phải liên kết `sample_id` và dẫn chứng trace/catalog cụ thể. Không thay đổi thuật toán, trọng số hoặc dữ liệu nguồn chỉ để cải thiện chỉ số kiểm định.
