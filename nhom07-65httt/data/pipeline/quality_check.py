from decimal import Decimal, InvalidOperation
from urllib.parse import urlsplit


OFFER_TYPES = {"EXTERNAL_REFERENCE", "INTERNAL"}
LEVELS = {"Beginner", "Intermediate", "Advanced", "All Levels"}
MIN_LESSONS = 2
QUIZ_QUESTIONS = 10
QUIZ_OPTIONS = 4

# Flags that make a record unusable; everything else sends it to manual review.
REJECT_FLAGS = {"broken_url", "missing_title", "missing_source_identity", "exact_duplicate", "invalid_offer_type"}

# Human-readable meaning of every flag, reused by the DQ report.
FLAG_DESCRIPTIONS = {
    "missing_description": "Thiếu mô tả khóa học",
    "missing_skills": "Không có kỹ năng nào (trực tiếp hoặc suy luận)",
    "missing_level": "Thiếu cấp độ",
    "invalid_level": "Cấp độ ngoài Beginner/Intermediate/Advanced/All Levels",
    "invalid_price": "Giá âm hoặc không phải số hữu hạn",
    "price_without_currency": "Có giá nhưng không có mã tiền tệ",
    "invalid_rating": "Điểm đánh giá ngoài khoảng 0–5",
    "broken_url": "URL nguồn không hợp lệ (chỉ áp dụng EXTERNAL_REFERENCE)",
    "missing_title": "Thiếu tiêu đề",
    "missing_source_identity": "Thiếu source_name hoặc source_course_id",
    "invalid_offer_type": "offer_type không thuộc EXTERNAL_REFERENCE/INTERNAL",
    "exact_duplicate": "Trùng hoàn toàn (tầng 1) với bản ghi trước",
    "near_duplicate_review": "Gần trùng tiêu đề (tầng 2), cần người rà soát",
    "inferred_skills_review": "Kỹ năng được suy luận từ văn bản, cần xác nhận",
    "unmapped_skills": "Có kỹ năng nguồn không khớp taxonomy",
    "insufficient_lessons": f"Khóa INTERNAL có ít hơn {MIN_LESSONS} bài học",
    "incomplete_lesson": "Bài học thiếu tiêu đề, mục tiêu hoặc hoạt động",
    "missing_quiz": "Khóa INTERNAL chưa có Quiz",
    "invalid_quiz": f"Quiz không đủ {QUIZ_QUESTIONS} câu, mỗi câu {QUIZ_OPTIONS} lựa chọn khác nhau và đáp án hợp lệ",
}


def _valid_external_url(url):
    parts = urlsplit(url or "")
    return parts.scheme == "https" and parts.hostname == "www.udemy.com" and parts.path.startswith("/course/")


def _quiz_is_valid(quiz) -> bool:
    if not isinstance(quiz, list) or len(quiz) != QUIZ_QUESTIONS:
        return False
    for item in quiz:
        options = item.get("options") or []
        answer = item.get("answer_index")
        if not item.get("question") or not item.get("explanation"):
            return False
        if len(options) != QUIZ_OPTIONS or not all(options) or len(set(options)) != len(options):
            return False
        if not isinstance(answer, int) or isinstance(answer, bool) or not 0 <= answer < len(options):
            return False
    return True


def check_quality(record: dict) -> dict:
    flags = list(record.get("quality_flags") or [])
    offer_type = record.get("offer_type")
    if not record.get("description"):
        flags.append("missing_description")
    if not record.get("skills"):
        flags.append("missing_skills")
    if not record.get("level"):
        flags.append("missing_level")
    elif record["level"] not in LEVELS:
        flags.append("invalid_level")
    amount = record.get("price_amount")
    if amount is not None:
        try:
            if not Decimal(str(amount)).is_finite() or Decimal(str(amount)) < 0:
                flags.append("invalid_price")
        except InvalidOperation:
            flags.append("invalid_price")
        if not record.get("price_currency"):
            flags.append("price_without_currency")
    rating = record.get("rating")
    if rating is not None and not 0 <= rating <= 5:
        flags.append("invalid_rating")
    if offer_type not in OFFER_TYPES:
        flags.append("invalid_offer_type")
    if offer_type == "EXTERNAL_REFERENCE" and not _valid_external_url(record.get("canonical_url")):
        flags.append("broken_url")
    if not record.get("title"):
        flags.append("missing_title")
    if not record.get("source_course_id") or not record.get("source_name"):
        flags.append("missing_source_identity")
    if record.get("duplicate_status") == "exact_duplicate":
        flags.append("exact_duplicate")
    if record.get("inferred_skills"):
        flags.append("inferred_skills_review")
    if record.get("unmapped_skills"):
        flags.append("unmapped_skills")
    if offer_type == "INTERNAL":
        lessons = record.get("lessons") or []
        if len(lessons) < MIN_LESSONS:
            flags.append("insufficient_lessons")
        if any(not lesson.get("title") or not lesson.get("objectives") or not lesson.get("activities") for lesson in lessons):
            flags.append("incomplete_lesson")
        if not record.get("quiz"):
            flags.append("missing_quiz")
        elif not _quiz_is_valid(record["quiz"]):
            flags.append("invalid_quiz")
    flags = list(dict.fromkeys(flags))
    if REJECT_FLAGS.intersection(flags):
        status = "rejected"
    elif flags:
        status = "needs_review"
    else:
        status = "approved_candidate"
    record["quality_status"] = status
    record["quality_flags"] = flags
    return record
