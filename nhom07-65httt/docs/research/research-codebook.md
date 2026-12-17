# CODEBOOK – MÃ HÓA DỮ LIỆU KHẢO SÁT VÀ PHỎNG VẤN SMARTEDU

## 1. Mục đích

Codebook quy định cách mã hóa dữ liệu khảo sát sinh viên và phỏng vấn giảng viên để bảo đảm tính nhất quán khi nhập liệu, phân tích và báo cáo.

## 2. Mã hóa khảo sát sinh viên

| Biến | Nội dung | Kiểu dữ liệu | Giá trị |
|---|---|---|---|
| respondent_id | Mã người tham gia | String | SV-001... |
| study_year | Năm học | Category | 1, 2, 3, 4, OTHER |
| major_group | Nhóm ngành | Category | IT, DATA_AI, ENGINEERING, BUSINESS, OTHER |
| learning_method | Phương thức học | Multi-select | ONLINE, VIDEO, BOOK, CENTER, PROJECT, OTHER |
| selection_difficulty | Khó khăn chọn khóa học | Integer | 1–5 |
| selection_factors | Yếu tố lựa chọn | Multi-select | CONTENT, LEVEL, PRICE, DURATION, RATING, CERTIFICATE, PLATFORM, OTHER |
| unsuitable_course_experience | Trải nghiệm khóa học không phù hợp | Category | NO, TOO_EASY, TOO_HARD, WRONG_GOAL, UNSURE |
| skill_gap_difficulty | Khó xác định kỹ năng thiếu | Integer | 1–5 |
| career_goal_status | Mức xác định mục tiêu nghề nghiệp | Category | CLEAR, PARTIAL, EXPLORING, NONE |
| self_assessment_frequency | Tần suất tự đánh giá | Category | OFTEN, SOMETIMES, RARELY, NEVER |
| desired_support | Chức năng mong muốn | Multi-select | SKILL, LEVEL, ROADMAP, GAP, COURSE, PROGRESS |
| intake_test_need | Mức cần thiết bài test | Integer | 1–5 |
| recommendation_usefulness | Tính hữu ích của gợi ý | Integer/NA | 1–5 hoặc NA |
| level_fit | Phù hợp trình độ | Integer/NA | 1–5 hoặc NA |
| explanation_clarity | Độ rõ ràng explanation | Integer/NA | 1–5 hoặc NA |
| explanation_understanding | Hiểu lý do gợi ý | Integer/NA | 1–5 hoặc NA |
| usability | Dễ sử dụng | Integer/NA | 1–5 hoặc NA |
| continued_use | Ý định tiếp tục dùng | Category | YES, NO, UNSURE, NOT_TESTED |

## 3. Quy tắc mã hóa

- Không thay thế dữ liệu thiếu bằng giá trị trung bình.
- Dùng `NA` cho câu trả lời không áp dụng hoặc chưa trải nghiệm.
- Phân biệt `NA` với câu trả lời bị bỏ trống.
- Câu hỏi nhiều lựa chọn có thể lưu dạng nhiều giá trị.
- Không suy diễn câu trả lời mở.
- Lưu nguyên văn câu trả lời mở trước khi mã hóa.
- Mọi thay đổi codebook phải có phiên bản và ngày cập nhật.

## 4. Mã hóa phỏng vấn giảng viên

| Mã chủ đề | Chủ đề | Mô tả |
|---|---|---|
| COMPETENCY_ASSESSMENT | Đánh giá năng lực | Cách đánh giá trình độ kỹ năng |
| SKILL_GAP | Khoảng trống kỹ năng | Kỹ năng còn thiếu của sinh viên |
| PREREQUISITE | Tiên quyết | Quan hệ trước-sau giữa các kỹ năng |
| LEARNING_PATH | Lộ trình học | Cách xây dựng lộ trình học tập |
| COURSE_FIT | Độ phù hợp khóa học | Mức phù hợp với mục tiêu và trình độ |
| AI_EXPLAINABILITY | Khả năng giải thích AI | Mức minh bạch của đề xuất |
| DATA_QUALITY | Chất lượng dữ liệu | Độ đầy đủ và tin cậy của dữ liệu |
| TRUST_AND_RISK | Tin cậy và rủi ro | Rủi ro khi hệ thống đề xuất sai |
| UX_USABILITY | Trải nghiệm sử dụng | Tính dễ dùng của hệ thống |
| IMPROVEMENT | Đề xuất cải tiến | Ý kiến cải thiện SmartEdu |

## 5. Nguyên tắc báo cáo

1. Ghi rõ số lượng phản hồi thực tế.
2. Không khái quát hóa vượt quá phạm vi mẫu.
3. Không dùng tỷ lệ phần trăm khi không nêu mẫu số.
4. Không gộp người chưa trải nghiệm vào nhóm đánh giá hệ thống.
5. Trích dẫn phỏng vấn phải có mã người tham gia và sự đồng ý sử dụng.
6. Không công bố thông tin nhận diện cá nhân.

## 6. Trạng thái

READY FOR FIELDWORK – Codebook đã được thiết kế, chưa có dữ liệu nghiên cứu thực tế.