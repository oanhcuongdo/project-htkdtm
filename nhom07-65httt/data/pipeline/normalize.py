import json
import re
from decimal import Decimal, InvalidOperation
from urllib.parse import urlsplit, urlunsplit

from .cleaner import clean_text, normalize_plain_text


INTERNAL_SOURCE = "smartedu_internal"
INTERNAL_PROVIDER = "SmartEdu"

LEVELS = {
    "beginner": "Beginner",
    "beginner level": "Beginner",
    "intermediate": "Intermediate",
    "intermediate level": "Intermediate",
    "advanced": "Advanced",
    "advanced level": "Advanced",
    "expert": "Advanced",
    "all levels": "All Levels",
    "all-levels": "All Levels",
}
LANGUAGES = {
    "arabic": "ar", "chinese": "zh", "dutch": "nl", "english": "en",
    "french": "fr", "german": "de", "hindi": "hi", "indonesian": "id",
    "italian": "it", "japanese": "ja", "korean": "ko", "portuguese": "pt",
    "russian": "ru", "spanish": "es", "thai": "th", "turkish": "tr",
    "vietnamese": "vi", "tiếng việt": "vi", "tiếng anh": "en",
}
COURSE_FIELDS = (
    "course_id", "source_name", "source_course_id", "title", "canonical_url", "source_url",
    "description", "raw_description", "clean_description", "provider", "language", "level",
    "skills", "skill_ids", "direct_skills", "inferred_skills", "unmapped_skills", "prerequisites",
    "duration_minutes", "price_amount", "price_currency", "image_url", "rating", "rating_count",
    "student_count", "category", "subcategory", "lecture_count", "section_count", "last_updated",
    "subtitle", "captions", "original_price", "discount", "learning_objectives", "target_audience",
    "certificate", "lessons", "quiz", "offer_type", "crawled_at", "quality_status", "quality_flags",
    "duplicate_status", "dataset_version", "source_metadata",
)


def _number(value, integer=False):
    text = clean_text(value)
    if text is None:
        return None
    text = text.replace(",", "").replace("%", "")
    try:
        number = Decimal(text)
    except InvalidOperation:
        return None
    if not number.is_finite():
        return None
    if integer:
        return int(number) if number == number.to_integral_value() else None
    return float(number)


def duration_to_minutes(value):
    """Convert '2h 15m', '45m' or ISO-8601 'PT2H15M' to minutes; anything else -> None."""
    text = clean_text(value)
    if not text:
        return None
    iso = re.fullmatch(r"P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:\d+(?:\.\d+)?S)?)?", text, re.I)
    if iso and any(iso.groups()):
        days, hours, minutes = (int(group or 0) for group in iso.groups())
        return days * 24 * 60 + hours * 60 + minutes
    match = re.fullmatch(r"\s*(?:(\d+)\s*h)?\s*(?:(\d+)\s*m)?\s*", text, re.I)
    if not match or not any(match.groups()):
        return None
    return int(match.group(1) or 0) * 60 + int(match.group(2) or 0)


def normalize_language(value):
    text = clean_text(value)
    if not text:
        return None
    key = text.casefold()
    if key in LANGUAGES:
        return LANGUAGES[key]
    match = re.fullmatch(r"([a-z]{2})(?:[-_][a-z0-9]{2,8})*", key)
    return match.group(1) if match else None


def normalize_level(value):
    text = clean_text(value)
    if not text:
        return None
    return LEVELS.get(text.casefold(), text)


def canonical_course_url(value):
    text = clean_text(value)
    if not text:
        return None
    try:
        parts = urlsplit(text)
    except ValueError:
        return None
    host = (parts.hostname or "").casefold()
    if parts.scheme.casefold() not in {"http", "https"}:
        return None
    if host != "udemy.com" and not host.endswith(".udemy.com"):
        return None
    match = re.fullmatch(r"/course/([^/]+)/?", parts.path, re.I)
    if not match:
        return None
    slug = match.group(1)
    return urlunsplit(("https", "www.udemy.com", f"/course/{slug}/", "", ""))


def _as_list(value):
    if isinstance(value, list):
        return [item for item in (clean_text(x) for x in value) if item] or None
    value = clean_text(value)
    if value is None:
        return None
    try:
        decoded = json.loads(value)
        if isinstance(decoded, list):
            return [item for item in (clean_text(x) for x in decoded) if item] or None
    except (TypeError, ValueError):
        pass
    return [item.strip() for item in re.split(r"[,;|\n]", value) if item.strip()] or None


def _text_or_list(value):
    """Keep JSON-array strings from crawler v2 as lists; plain text stays text."""
    if isinstance(value, list):
        return _as_list(value)
    text = clean_text(value)
    if text and text.startswith("["):
        return _as_list(text)
    return text


def _empty_record():
    return {field: None for field in COURSE_FIELDS}


def normalize_course(raw_record: dict) -> dict:
    if raw_record.get("ingestion_kind") == "internal_seed":
        return normalize_internal_course(raw_record)
    return normalize_external_course(raw_record)


def normalize_external_course(raw_record: dict) -> dict:
    source = raw_record.get("raw_payload") or {}
    source_url = source.get("url") or raw_record.get("source_url")
    canonical = canonical_course_url(source_url)
    source_id = clean_text(source.get("course_id"))
    if not source_id and canonical:
        source_id = urlsplit(canonical).path.strip("/").rsplit("/", 1)[-1]
    raw_description = source.get("raw_description") or source.get("description")
    raw_description = str(raw_description) if raw_description not in (None, "") else None
    description = clean_text(source.get("description") or raw_description)
    record = _empty_record()
    record.update({
        "course_id": f"udemy:{source_id}" if source_id else None,
        "source_name": "udemy" if canonical else None,
        "source_course_id": source_id,
        "title": clean_text(source.get("title")),
        "canonical_url": canonical,
        "source_url": source_url,
        "description": description,
        "raw_description": raw_description,
        "clean_description": clean_text(description),
        "provider": clean_text(source.get("instructors")) or clean_text(source.get("provider")),
        "language": normalize_language(source.get("language")),
        "level": normalize_level(source.get("level")),
        "direct_skills": _as_list(source.get("direct_skills") or source.get("skills")),
        "prerequisites": _text_or_list(source.get("requirements")),
        "duration_minutes": duration_to_minutes(source.get("duration")),
        "price_amount": _number(source.get("price")),
        "price_currency": clean_text(source.get("currency")) or None,
        "image_url": clean_text(source.get("image_url")),
        "rating": _number(source.get("rating")),
        "rating_count": _number(source.get("rating_count"), integer=True),
        "student_count": _number(source.get("student_count"), integer=True),
        "category": clean_text(source.get("category")),
        "subcategory": clean_text(source.get("subcategory")),
        "lecture_count": _number(source.get("lecture_count"), integer=True),
        "section_count": _number(source.get("section_count"), integer=True),
        "last_updated": clean_text(source.get("last_updated")),
        "subtitle": clean_text(source.get("subtitle")),
        "captions": clean_text(source.get("captions")),
        "original_price": _number(source.get("original_price")),
        "discount": clean_text(source.get("discount")),
        "learning_objectives": _text_or_list(source.get("learning_objectives")),
        "target_audience": _text_or_list(source.get("target_audience")),
        "certificate": clean_text(source.get("certificate")),
        "offer_type": "EXTERNAL_REFERENCE",
        "crawled_at": clean_text(source.get("scraped_at") or raw_record.get("crawled_at")),
        "quality_flags": [],
        "duplicate_status": "unique",
        "source_metadata": dict(source),
    })
    return record


def _plain_list(value):
    if isinstance(value, str):
        value = [value]
    if not isinstance(value, list):
        return None
    return [item for item in (normalize_plain_text(x) for x in value) if item] or None


def _clean_lessons(lessons):
    if not isinstance(lessons, list):
        return None
    cleaned = []
    for lesson in lessons:
        if not isinstance(lesson, dict):
            continue
        cleaned.append({
            "title": normalize_plain_text(lesson.get("title")),
            "objectives": _plain_list(lesson.get("objectives")) or [],
            "activities": _plain_list(lesson.get("activities")) or [],
        })
    return cleaned or None


def _clean_quiz(quiz):
    if not isinstance(quiz, list):
        return None
    cleaned = []
    for item in quiz:
        if not isinstance(item, dict):
            continue
        options = item.get("options") if isinstance(item.get("options"), list) else []
        cleaned.append({
            "question": normalize_plain_text(item.get("question")),
            "options": [normalize_plain_text(option) for option in options],
            "answer_index": item.get("answer_index"),
            "explanation": normalize_plain_text(item.get("explanation")),
        })
    return cleaned or None


def normalize_internal_course(raw_record: dict) -> dict:
    """Normalize a SmartEdu-authored course. It has no external URL by design."""
    source = raw_record.get("raw_payload") or {}
    source_id = normalize_plain_text(source.get("source_course_id"))
    if not source_id:
        identifier = normalize_plain_text(source.get("course_id")) or ""
        source_id = identifier.split(":", 1)[1] if identifier.startswith("internal:") else identifier or None
    raw_description = source.get("description")
    raw_description = str(raw_description) if raw_description not in (None, "") else None
    description = normalize_plain_text(raw_description)
    lessons = _clean_lessons(source.get("lessons"))
    record = _empty_record()
    record.update({
        "course_id": f"internal:{source_id}" if source_id else None,
        "source_name": normalize_plain_text(source.get("source_name")) or INTERNAL_SOURCE,
        "source_course_id": source_id,
        "title": normalize_plain_text(source.get("title")),
        "description": description,
        "raw_description": raw_description,
        "clean_description": description,
        "provider": INTERNAL_PROVIDER,
        "language": normalize_language(source.get("language")),
        "level": normalize_level(source.get("level")),
        "direct_skills": _plain_list(source.get("skills")),
        "prerequisites": _plain_list(source.get("prerequisites")),
        "duration_minutes": source.get("duration_minutes") if isinstance(source.get("duration_minutes"), int) else None,
        "price_amount": _number(source.get("price_amount")),
        "price_currency": normalize_plain_text(source.get("price_currency")),
        "category": normalize_plain_text(source.get("category")),
        "lecture_count": len(lessons) if lessons else None,
        "section_count": 1 if lessons else None,
        "lessons": lessons,
        "quiz": _clean_quiz(source.get("quiz")),
        "offer_type": "INTERNAL",
        "crawled_at": None,
        "quality_flags": [],
        "duplicate_status": "unique",
        "source_metadata": {key: value for key, value in source.items() if key not in {"lessons", "quiz"}},
    })
    return record
