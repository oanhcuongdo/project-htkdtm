import csv
import json
import re
from pathlib import Path

from .normalize import COURSE_FIELDS
from .storage import read_jsonl, sha256_file, utc_now, write_json_atomic, write_jsonl_new


SCHEMA_VERSION = "1.1"
PIPELINE_VERSION = "0.2.0"
REQUIRED = ("course_id", "source_name", "source_course_id", "title", "offer_type", "quality_status")
VERSION_PATTERN = re.compile(r"^\d+\.\d+\.\d+$")


def validate_approved(record: dict):
    missing = [field for field in REQUIRED if not record.get(field)]
    if record.get("offer_type") == "EXTERNAL_REFERENCE" and not record.get("canonical_url"):
        missing.append("canonical_url")
    if missing:
        return False, f"Thiếu các trường bắt buộc: {', '.join(missing)}"
    if record["quality_status"] != "approved_candidate":
        return False, "Bản ghi chưa phải là ứng viên được duyệt"
    if not record.get("description") or not record.get("skills") or not record.get("level"):
        return False, "Thiếu description, skills hoặc level bắt buộc"
    if record.get("quality_flags"):
        return False, "Vẫn còn cờ chất lượng chưa được xử lý"
    if record.get("duplicate_status") != "unique":
        return False, "Trạng thái trùng lặp không phải unique"
    if record["offer_type"] not in {"EXTERNAL_REFERENCE", "INTERNAL"}:
        return False, "offer_type không hợp lệ"
    if record["offer_type"] == "INTERNAL" and (not record.get("lessons") or not record.get("quiz")):
        return False, "Khóa INTERNAL phải có bài học và Quiz"
    return True, ""


def _batch_dirs(approved_root: Path, batch_ids) -> list[Path]:
    if isinstance(batch_ids, str):
        batch_ids = [batch_ids]
    if batch_ids:
        dirs = [approved_root / batch_id for batch_id in batch_ids]
        missing = [str(path) for path in dirs if not path.is_dir()]
        if missing:
            raise FileNotFoundError(f"Không tìm thấy lô approved: {', '.join(missing)}")
        return dirs
    return sorted(path for path in approved_root.iterdir() if path.is_dir()) if approved_root.exists() else []


def create_release(approved_root: Path, releases_root: Path, version: str, batch_id=None, reviewer: str | None = None, taxonomy_version: str | None = None):
    if not VERSION_PATTERN.match(version or ""):
        raise ValueError(f"dataset_version phải theo dạng MAJOR.MINOR.PATCH: {version!r}")
    destination = releases_root / version
    if destination.exists():
        raise FileExistsError(f"Bản phát hành dataset đã tồn tại: {destination}")
    batches = _batch_dirs(approved_root, batch_id)
    records = []
    sources = []
    for batch in batches:
        file = batch / "courses.jsonl"
        if not file.exists():
            continue
        batch_records = list(read_jsonl(file))
        records.extend(batch_records)
        sources.append({"batch_id": batch.name, "records": len(batch_records), "courses_sha256": sha256_file(file)})
    seen_keys, seen_ids = set(), set()
    for record in records:
        valid, reason = validate_approved(record)
        if not valid:
            raise ValueError(f"Từ chối bản ghi chưa được duyệt {record.get('course_id')}: {reason}")
        key = (record["source_name"], record["source_course_id"])
        if key in seen_keys or record["course_id"] in seen_ids:
            raise ValueError(f"Mã định danh bị trùng trong bản phát hành: {key}")
        seen_keys.add(key)
        seen_ids.add(record["course_id"])
        record["dataset_version"] = version

    destination.mkdir(parents=True)
    jsonl_path = destination / "courses.jsonl"
    csv_path = destination / "courses.csv"
    write_jsonl_new(jsonl_path, records)
    with csv_path.open("x", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(COURSE_FIELDS), extrasaction="ignore")
        writer.writeheader()
        for record in records:
            writer.writerow({key: _csv_value(record.get(key)) for key in COURSE_FIELDS})
    metadata = {
        "dataset_version": version,
        "created_at": utc_now(),
        "total_records": len(records),
        "approved_records": len(records),
        "offer_type_statistics": _counts(records, "offer_type"),
        "source_statistics": _counts(records, "source_name"),
        "quality_statistics": _counts(records, "quality_status"),
        "content_statistics": {
            "lessons": sum(len(record.get("lessons") or []) for record in records),
            "quiz_questions": sum(len(record.get("quiz") or []) for record in records),
            "distinct_skill_ids": len({skill for record in records for skill in (record.get("skill_ids") or [])}),
        },
        "source_batches": sources,
        "schema_version": SCHEMA_VERSION,
        "pipeline_version": PIPELINE_VERSION,
        "taxonomy_version": taxonomy_version,
        "reviewer": reviewer,
        "files": {
            "courses.jsonl": sha256_file(jsonl_path),
            "courses.csv": sha256_file(csv_path),
        },
        "collection_limitations": [
            "Chỉ đưa các bản ghi ứng viên đã được duyệt (không còn cờ chất lượng) vào bản phát hành.",
            "Không crawl thêm Udemy khi chưa có văn bản cho phép; bản ghi Udemy cũ thiếu mô tả/cấp độ nên còn ở trạng thái needs_review.",
            "Khóa INTERNAL là nội dung SmartEdu tự biên soạn; giá chưa quyết định nên giữ null.",
        ],
        "release_status": "EMPTY" if not records else "RELEASED",
    }
    write_json_atomic(destination / "metadata.json", metadata)
    return metadata


def _csv_value(value):
    if value is None:
        return ""
    if isinstance(value, (list, dict)):
        return json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    return value


def _counts(records, key):
    counts = {}
    for record in records:
        value = record.get(key) or "unknown"
        counts[value] = counts.get(value, 0) + 1
    return counts
