# Từ điển dữ liệu khóa học SmartEdu (schema v1.1)

CSV dùng UTF-8 BOM để mở thuận tiện bằng bảng tính. JSONL dùng UTF-8; giá trị chưa biết được lưu bằng JSON `null`. CSV nguồn cũ được giữ nguyên, còn bản ghi chuẩn hóa tuân theo schema dưới đây.

| Trường | Kiểu | Bắt buộc | Ý nghĩa và cách chuẩn hóa | Nguồn suy ra |
|---|---|---:|---|---|
| `course_id` | string | có | Khóa ổn định của dataset: `<source_name>:<source_course_id>` | ID xác định, không đổi |
| `source_name` | string | có | Nguồn dữ liệu: `udemy` (dòng Udemy) hoặc `smartedu_internal` (khóa tự biên soạn) | Suy ra từ URL nguồn hoặc bộ khóa nội bộ |
| `source_course_id` | string | có | ID hoặc slug của khóa học trên nguồn | Trường từ nguồn |
| `title` | string | có | Giải mã HTML, bỏ thẻ, chuẩn hóa Unicode NFC và khoảng trắng | Không sửa nghĩa |
| `canonical_url` | string/null | có với `EXTERNAL_REFERENCE` | URL HTTPS của khóa học, bỏ tham số theo dõi; `null` với khóa `INTERNAL` | Chỉ chuẩn hóa URL |
| `source_url` | string | có | URL gốc như được lưu trong CSV cũ | Không suy diễn |
| `description` | string/null | không | Mô tả khóa học công khai nếu được phép và có trong nguồn | Không tự tạo |
| `raw_description` | string/null | không | Mô tả nguyên bản trước khi làm sạch | Không tự tạo |
| `clean_description` | string/null | không | Mô tả đã bỏ HTML và chuẩn hóa | Chỉ tạo từ mô tả gốc |
| `provider` | string/null | không | Giảng viên hoặc đơn vị cung cấp | Chỉ lấy từ nguồn |
| `language` | string/null | không | Mã ISO 639-1 nếu được ánh xạ rõ ràng (`en-US` → `en`) | Không đoán |
| `level` | string/null | không | Beginner / Intermediate / Advanced / All Levels / Unknown | Không đoán; thiếu thì để null |
| `skills` | array/null | không | Danh sách kỹ năng ánh xạ theo taxonomy (`../taxonomy/skills.json`) | Dữ liệu dẫn xuất; giữ lại dữ liệu gốc |
| `skill_ids` | array/null | không | `skill_id` chuẩn của taxonomy, cùng thứ tự với `skills` khi mọi kỹ năng đều khớp | Tra theo name/aliases/synonyms |
| `direct_skills` | array/null | không | Kỹ năng được nguồn cung cấp trực tiếp | Không suy diễn |
| `inferred_skills` | array/null | không | Ứng viên kỹ năng suy từ tiêu đề/mô tả, **chỉ khi nguồn không nêu kỹ năng**; khớp nguyên từ, bỏ alias dưới 3 ký tự | Có `confidence`, `evidence`, `review_required` và cờ `inferred_skills_review` |
| `unmapped_skills` | array/null | không | Kỹ năng nguồn nêu nhưng không có trong taxonomy | Giữ nguyên, gắn cờ `unmapped_skills` |
| `prerequisites` | string/array/null | không | Điều kiện tiên quyết được nguồn nêu rõ | Không đoán |
| `duration_minutes` | integer/null | không | Thời lượng quy đổi sang phút khi đơn vị nguồn rõ ràng (`2h 15m` hoặc ISO-8601 `PT2H15M`) | Quy đổi xác định; không rõ đơn vị thì null |
| `price_amount` | number/null | không | Giá trị số theo tiền tệ gốc | Không quy đổi; thiếu thì null, không phải 0 |
| `price_currency` | string/null | không | Mã tiền tệ ISO nếu nguồn cung cấp | Không đoán |
| `image_url` | string/null | không | URL ảnh khóa học | Trường từ nguồn |
| `rating` | number/null | không | Điểm đánh giá từ nguồn | Chỉ phân tích kiểu số |
| `rating_count` | integer/null | không | Số lượt đánh giá | Chỉ phân tích kiểu số |
| `student_count` | integer/null | không | Số học viên đăng ký | Chỉ phân tích kiểu số |
| `category`, `subcategory` | string/null | không | Nhãn phân loại từ nguồn | Chỉ lấy từ nguồn |
| `lecture_count`, `section_count` | integer/null | không | Số bài giảng và chương | Chỉ phân tích kiểu số |
| `last_updated` | string/null | không | Ngày cập nhật do nguồn cung cấp | Không đoán |
| `lessons` | array/null | có với `INTERNAL` | Danh sách bài học `{title, objectives[], activities[]}` | Chỉ với khóa nội bộ |
| `quiz` | array/null | có với `INTERNAL` | 10 câu `{question, options[4], answer_index, explanation}` | Chỉ với khóa nội bộ |
| `offer_type` | enum | có | `EXTERNAL_REFERENCE` hoặc `INTERNAL` | Phân loại nguồn rõ ràng |
| `crawled_at` | ISO-8601 string/null | không | Thời điểm crawl gốc nếu có | Không tạo lại khi nhập dữ liệu |
| `quality_status` | enum | có | `approved_candidate`, `needs_review`, `rejected` | Quy tắc chất lượng |
| `quality_flags` | array | có | Các cờ thiếu, sai hoặc cần rà soát | Quy tắc chất lượng |
| `duplicate_status` | enum | có | `unique`, `exact_duplicate`, `near_duplicate` | Bước phát hiện trùng lặp |
| `dataset_version` | string/null | không | Phiên bản dataset phát hành | Quy trình release |
| `source_metadata` | object | có | Các cột nguồn khác, được giữ lại không mất dữ liệu | Giá trị nguyên bản |

## Ghi chú ánh xạ dữ liệu cũ

Trường `course_id` trong CSV cũ là slug URL và được ánh xạ sang `source_course_id`. `course_id` chuẩn mới có tiền tố `udemy:`. Các dòng cũ không có mô tả hoặc kỹ năng; những trường đó giữ giá trị null và tạo cờ cần rà soát. Giá trị CSV cũ là chuỗi; JSON chuẩn hóa dùng kiểu số khi có thể phân tích rõ ràng.

## Văn bản và giá trị thiếu

- Văn bản từ nguồn web (Udemy) được giải mã HTML entity, bỏ thẻ, chuẩn hóa Unicode NFC và khoảng trắng (`clean_text`).
- Văn bản do nhóm tự soạn (`INTERNAL`) chỉ chuẩn hóa NFC và khoảng trắng (`normalize_plain_text`), để không làm mất nội dung như đáp án `<main>` trong Quiz HTML.
- Giá, thời lượng, cấp độ hoặc ngôn ngữ bị thiếu giữ là `null`, không bao giờ điền `0`. Khóa `INTERNAL` chưa quyết định giá nên `price_amount = null`.

## Cờ chất lượng (`quality_flags`)

Mô tả đầy đủ của từng cờ nằm trong `pipeline/quality_check.py` (`FLAG_DESCRIPTIONS`) và được in ra mỗi báo cáo `datasets/reports/<batch>/dq.md`.

- Cờ loại bỏ (`quality_status = rejected`): `broken_url`, `missing_title`, `missing_source_identity`, `exact_duplicate`, `invalid_offer_type`.
- Mọi cờ khác chuyển bản ghi sang `needs_review`: `missing_description`, `missing_skills`, `missing_level`, `invalid_level`, `invalid_price`, `price_without_currency`, `invalid_rating`, `near_duplicate_review`, `inferred_skills_review`, `unmapped_skills`, `insufficient_lessons`, `incomplete_lesson`, `missing_quiz`, `invalid_quiz`.
- Chỉ bản ghi không còn cờ nào (`approved_candidate`) mới được đưa vào bản phát hành.

## Bản phát hành và cơ sở dữ liệu

- `datasets/releases/<dataset_version>/` gồm `courses.jsonl`, `courses.csv` (cột theo `COURSE_FIELDS`) và `metadata.json`. Metadata có thống kê, các lô nguồn, `taxonomy_version` và SHA-256 của từng tệp. `dataset_version` dạng `MAJOR.MINOR.PATCH` được gắn vào từng bản ghi.
- `db-load --write` nạp vào SQLite (`datasets/db/smartedu_dataset.sqlite`) gồm các bảng `dataset_versions`, `courses`, `course_skills`, `lessons`, `quiz_questions`. Toàn bộ chạy trong một transaction, upsert theo `course_id`, đối chiếu số dòng sau khi nạp và rollback nếu lệch. Checksum không khớp `metadata.json` thì từ chối nạp.
