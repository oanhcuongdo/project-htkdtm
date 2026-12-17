# Kiến trúc kiểm định Explanation và phân tích lỗi AI

## 1. Phạm vi

Tài liệu mô tả quy trình kiểm định độc lập cho lời giải thích Top-5 do M0 (TF-IDF), M1 (Semantic) và M2 (Hybrid) tạo ra. Phần này bổ sung công cụ đánh giá ngoại tuyến; không thay đổi ranker, bộ lọc ứng viên, công thức điểm hoặc API đang chạy.

## 2. Luồng tạo explanation hiện có

1. `src/ai/src/recommendations/api.py::rank_recommendations()` nhận `RecommendationRequest`, chuẩn hóa catalog/hồ sơ và gọi `filter_candidates()`.
2. API chọn M0/M1/M2. Các adapter `ranked_items_from_m0()`, `ranked_items_from_m1()` và `ranked_items_from_m2()` trong `explanation_builder.py` chuyển kết quả rank sang `RankedItemEvidence`.
3. `build_recommendation_trace()` tạo trace có `request_id`, model/data version, input snapshot, filter snapshot và danh sách `items`.
4. Mỗi item có `course_snapshot` và `explanation` gồm `claims`, `skill_gaps`, `level_fit`, `prerequisites`, `price`, `time`, `missing_fields_to_confirm`.
5. API chuyển trace item thành `RecommendationItem` (`reasons`, `warnings`, `explanation`) và giữ `_audit_trace` trên response để tầng tích hợp có thể lưu vết.

Các claim hiện được sinh theo các loại `skill_gap`, `level_fit`, `prerequisite`, `price`, `time`. Claim có `source_fields` để chỉ ra trường đầu vào cần đối chiếu. Trường thiếu/null được đưa vào `missing_fields_to_confirm`; không được tự diễn giải null thành giá 0, không có tiên quyết hoặc đã đáp ứng tiên quyết.

## 3. Giới hạn quan sát được trong mã nguồn

- `run_model_evaluation.py` là runner đánh giá thứ hạng: các `ModelSpec.rank` trả về danh sách course ID; báo cáo hiện tập trung NDCG@5, Precision@5 và độ trễ P95. Runner này chưa xuất 30 explanation trace để kiểm định claim.
- `rank_recommendations()` có tạo trace trong luồng API, nhưng trace được giữ dưới thuộc tính riêng `_audit_trace`; việc lưu bền vững phụ thuộc tầng tích hợp/backend cấu hình. Không thể coi một kết quả ranking offline là một explanation đã được thu thập.
- Catalog nội bộ đi kèm repository có 24 khóa học; các bản ghi hiện có `quality_status = needs_review` và không có `approval_status = approved`. Vì vậy catalog này chưa đủ điều kiện làm bằng chứng cho benchmark chính thức hoặc để tuyên bố đã xác minh explanation thực tế trên catalog approved.
- `ground_truth.json` của Task 3 hiện là template rỗng, nên chưa có hồ sơ/nhãn learner-course thật để so sánh chất lượng xếp hạng.

## 4. Tệp dữ liệu Task 4

| Tệp | Mục đích |
|---|---|
| `evaluation/explanation_rubric.md` | Quy tắc đánh giá từng claim và kết luận tổng thể. |
| `evaluation/explanation_samples.json` | Tập 30+ explanation thực tế được lấy từ trace Top-5; hiện để rỗng, không tạo dữ liệu mẫu giả. |
| `evaluation/explanation_failure_cases.json` | Ghi nhận 10–15 trường hợp lỗi có bằng chứng; hiện để rỗng. |
| `evaluation/validate_explanations.py` | Kiểm tra schema, nguồn, rank Top-5, claim review, liên kết lỗi và PII; tính match rate. |
| `evaluation/test_validate_explanations.py` | Unit tests cho template rỗng, match rate, rank sai, review thiếu, PII và liên kết failure case. |

Mỗi sample giữ `request_id`, `comparison_group_id`, model/version, dataset version, learner pseudonym, rank, course ID, tham chiếu trace/catalog, snapshot nguồn, explanation gốc và đánh giá từng claim. `comparison_group_id` giúp so sánh các mô hình trên cùng hồ sơ/request mà không trộn các phiên bản catalog.

## 5. Công thức và tiêu chí hoàn thành

`Explanation–Data Match Rate = CORRECT / (CORRECT + PARTIALLY_CORRECT + INCORRECT)`.

`INSUFFICIENT_EVIDENCE` được báo cáo riêng và loại khỏi mẫu số. Mục tiêu là tối thiểu 30 explanation thực tế, match rate ≥ 90%, và 10–15 failure case có bằng chứng. Validator có hai chế độ:

```powershell
# Kiểm tra cấu trúc; template rỗng vẫn hợp lệ
python evaluation/validate_explanations.py

# Kiểm tra cổng hoàn thành; trả mã khác 0 nếu chưa đạt số lượng/chỉ số mục tiêu
python evaluation/validate_explanations.py --require-ready

# Chạy unit tests
python -m unittest discover -s evaluation -p "test_validate_explanations.py" -v
```

Lệnh kiểm tra cấu trúc không báo thành công rằng Task 4 đã hoàn thành; `overall_ready` chỉ true khi đạt cả số lượng mẫu, match rate và số failure case. Không được bổ sung mẫu/lỗi giả để vượt cổng.

## 6. Công việc còn phụ thuộc dữ liệu và tích hợp

Để hoàn thành kiểm định thực nghiệm, nhóm cần cung cấp:
1. Một catalog được duyệt, có `approval_status = approved` và trạng thái chất lượng hợp lệ, kèm snapshot gốc có thể truy xuất.
2. Các recommendation trace thực tế cho cùng các learner/request với M0, M1, M2, mỗi kết quả có Top-5, `request_id`, `model_version`, `dataset_version_id`, `input_snapshot`, `course_snapshot` và `explanation`.
3. Người kiểm định đối chiếu độc lập các claim với snapshot nguồn và ghi nhận verdict/rationale.
4. Các trường hợp ranking/explanation sai được xác nhận, kèm trace và dữ liệu nguồn để phân loại DATA/LABELS/FILTERING/EMBEDDING/WEIGHTS.

Hiện repository chưa chứa đủ dữ liệu này. Vì vậy các file mẫu được để rỗng có chủ đích; không công bố match rate hoặc số lỗi thực nghiệm khi chưa có dữ liệu xác minh.
