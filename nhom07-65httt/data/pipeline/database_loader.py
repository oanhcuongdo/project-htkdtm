"""Load a validated dataset release into a database.

The ``sqlite`` adapter needs no credentials and is idempotent: loading the same
release twice leaves identical row counts. All writes for one release run in a
single transaction; post-load reconciliation failures roll everything back.
"""
import json
import sqlite3
from pathlib import Path

from .release import REQUIRED, validate_approved
from .storage import display_path, read_jsonl, sha256_file, utc_now


SQLITE_SCHEMA = """
CREATE TABLE IF NOT EXISTS dataset_versions (
    version_tag      TEXT PRIMARY KEY,
    schema_version   TEXT,
    taxonomy_version TEXT,
    record_count     INTEGER NOT NULL,
    courses_sha256   TEXT NOT NULL,
    metadata_json    TEXT NOT NULL,
    is_active        INTEGER NOT NULL DEFAULT 0,
    loaded_at        TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS courses (
    course_id        TEXT PRIMARY KEY,
    dataset_version  TEXT NOT NULL REFERENCES dataset_versions(version_tag),
    source_name      TEXT NOT NULL,
    source_course_id TEXT NOT NULL,
    offer_type       TEXT NOT NULL CHECK (offer_type IN ('INTERNAL', 'EXTERNAL_REFERENCE')),
    title            TEXT NOT NULL,
    description      TEXT,
    provider         TEXT,
    language         TEXT,
    level            TEXT,
    category         TEXT,
    duration_minutes INTEGER,
    price_amount     REAL,
    price_currency   TEXT,
    canonical_url    TEXT,
    image_url        TEXT,
    rating           REAL,
    rating_count     INTEGER,
    quality_status   TEXT NOT NULL,
    record_json      TEXT NOT NULL,
    UNIQUE (source_name, source_course_id)
);
CREATE TABLE IF NOT EXISTS course_skills (
    course_id   TEXT NOT NULL REFERENCES courses(course_id) ON DELETE CASCADE,
    skill_name  TEXT NOT NULL,
    skill_id    TEXT,
    is_inferred INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (course_id, skill_name)
);
CREATE TABLE IF NOT EXISTS lessons (
    course_id       TEXT NOT NULL REFERENCES courses(course_id) ON DELETE CASCADE,
    position        INTEGER NOT NULL,
    title           TEXT NOT NULL,
    objectives_json TEXT NOT NULL,
    activities_json TEXT NOT NULL,
    PRIMARY KEY (course_id, position)
);
CREATE TABLE IF NOT EXISTS quiz_questions (
    course_id    TEXT NOT NULL REFERENCES courses(course_id) ON DELETE CASCADE,
    position     INTEGER NOT NULL,
    question     TEXT NOT NULL,
    options_json TEXT NOT NULL,
    answer_index INTEGER NOT NULL,
    explanation  TEXT,
    PRIMARY KEY (course_id, position)
);
"""


class ReconciliationError(RuntimeError):
    pass


def validate_release(release_dir: Path) -> tuple[list[dict], dict]:
    source = release_dir / "courses.jsonl"
    if not source.exists():
        raise FileNotFoundError(f"Không tìm thấy dữ liệu bản phát hành: {source}")
    metadata_path = release_dir / "metadata.json"
    metadata = json.loads(metadata_path.read_text(encoding="utf-8")) if metadata_path.exists() else {}
    expected_hash = (metadata.get("files") or {}).get("courses.jsonl")
    if expected_hash and expected_hash != sha256_file(source):
        raise ValueError("Checksum courses.jsonl không khớp metadata.json; bản phát hành đã bị sửa sau khi đóng gói.")
    records = list(read_jsonl(source))
    invalid = []
    identities = set()
    for index, record in enumerate(records, 1):
        valid, reason = validate_approved(record)
        if not valid:
            invalid.append({"row": index, "course_id": record.get("course_id"), "reason": reason})
        if any(field not in record for field in REQUIRED):
            invalid.append({"row": index, "course_id": record.get("course_id"), "reason": "schema field missing"})
        identity = record.get("course_id")
        if identity in identities:
            invalid.append({"row": index, "course_id": identity, "reason": "duplicate course_id"})
        identities.add(identity)
    if invalid:
        raise ValueError(f"Bản phát hành không đạt kiểm tra schema: {invalid[:5]}")
    return records, metadata


def load_release(release_dir: Path, database_config: dict, dry_run: bool = True, project_root: Path | None = None) -> dict:
    records, metadata = validate_release(release_dir)
    adapter = database_config.get("adapter")
    version = metadata.get("dataset_version") or release_dir.name
    if dry_run:
        return {"status": "DRY_RUN", "dataset_version": version, "records_validated": len(records), "records_written": 0, "adapter": adapter, "configured": bool(adapter)}
    if not adapter:
        raise ValueError("Chưa cấu hình adapter cơ sở dữ liệu; không tự giả định endpoint hoặc schema.")
    if adapter != "sqlite":
        raise NotImplementedError(f"Adapter cơ sở dữ liệu '{adapter}' chưa được hỗ trợ; dùng 'sqlite'.")
    path = Path(database_config.get("path") or "datasets/db/smartedu_dataset.sqlite")
    if not path.is_absolute() and project_root is not None:
        path = project_root / path
    return load_into_sqlite(records, metadata, version, path, activate=database_config.get("activate", True))


def _skill_rows(record):
    skills = record.get("skills") or []
    skill_ids = record.get("skill_ids") or []
    inferred = {item["skill"] for item in (record.get("inferred_skills") or [])}
    # skill_ids follows the order of skills when every skill is in the taxonomy;
    # approved records never carry unmapped skills, so the lists align 1:1.
    ids = skill_ids if len(skill_ids) == len(skills) else [None] * len(skills)
    return [(record["course_id"], name, skill_id, int(name in inferred)) for name, skill_id in zip(skills, ids)]


def load_into_sqlite(records: list[dict], metadata: dict, version: str, path: Path, activate: bool = True) -> dict:
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path)
    connection.execute("PRAGMA foreign_keys = ON")
    try:
        connection.executescript(SQLITE_SCHEMA)
        before = connection.execute("SELECT COUNT(*) FROM courses WHERE dataset_version = ?", (version,)).fetchone()[0]
        with connection:  # one transaction: commit on success, rollback on any exception
            connection.execute(
                """INSERT INTO dataset_versions (version_tag, schema_version, taxonomy_version, record_count, courses_sha256, metadata_json, is_active, loaded_at)
                   VALUES (?, ?, ?, ?, ?, ?, 0, ?)
                   ON CONFLICT(version_tag) DO UPDATE SET schema_version = excluded.schema_version, taxonomy_version = excluded.taxonomy_version,
                       record_count = excluded.record_count, courses_sha256 = excluded.courses_sha256, metadata_json = excluded.metadata_json, loaded_at = excluded.loaded_at""",
                (version, metadata.get("schema_version"), metadata.get("taxonomy_version"), len(records), (metadata.get("files") or {}).get("courses.jsonl") or "", json.dumps(metadata, ensure_ascii=False), utc_now()),
            )
            for record in records:
                connection.execute(
                    """INSERT INTO courses (course_id, dataset_version, source_name, source_course_id, offer_type, title, description, provider, language, level, category,
                           duration_minutes, price_amount, price_currency, canonical_url, image_url, rating, rating_count, quality_status, record_json)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                       ON CONFLICT(course_id) DO UPDATE SET dataset_version = excluded.dataset_version, source_name = excluded.source_name, source_course_id = excluded.source_course_id,
                           offer_type = excluded.offer_type, title = excluded.title, description = excluded.description, provider = excluded.provider, language = excluded.language,
                           level = excluded.level, category = excluded.category, duration_minutes = excluded.duration_minutes, price_amount = excluded.price_amount,
                           price_currency = excluded.price_currency, canonical_url = excluded.canonical_url, image_url = excluded.image_url, rating = excluded.rating,
                           rating_count = excluded.rating_count, quality_status = excluded.quality_status, record_json = excluded.record_json""",
                    (record["course_id"], version, record["source_name"], record["source_course_id"], record["offer_type"], record["title"], record.get("description"),
                     record.get("provider"), record.get("language"), record.get("level"), record.get("category"), record.get("duration_minutes"), record.get("price_amount"),
                     record.get("price_currency"), record.get("canonical_url"), record.get("image_url"), record.get("rating"), record.get("rating_count"),
                     record["quality_status"], json.dumps(record, ensure_ascii=False)),
                )
                for table in ("course_skills", "lessons", "quiz_questions"):
                    connection.execute(f"DELETE FROM {table} WHERE course_id = ?", (record["course_id"],))
                connection.executemany("INSERT INTO course_skills (course_id, skill_name, skill_id, is_inferred) VALUES (?, ?, ?, ?)", _skill_rows(record))
                connection.executemany(
                    "INSERT INTO lessons (course_id, position, title, objectives_json, activities_json) VALUES (?, ?, ?, ?, ?)",
                    [(record["course_id"], index, lesson["title"], json.dumps(lesson.get("objectives") or [], ensure_ascii=False), json.dumps(lesson.get("activities") or [], ensure_ascii=False))
                     for index, lesson in enumerate(record.get("lessons") or [], 1)],
                )
                connection.executemany(
                    "INSERT INTO quiz_questions (course_id, position, question, options_json, answer_index, explanation) VALUES (?, ?, ?, ?, ?, ?)",
                    [(record["course_id"], index, item["question"], json.dumps(item["options"], ensure_ascii=False), item["answer_index"], item.get("explanation"))
                     for index, item in enumerate(record.get("quiz") or [], 1)],
                )
            counts = _counts(connection, version)
            expected = {
                "courses": len(records),
                "lessons": sum(len(record.get("lessons") or []) for record in records),
                "quiz_questions": sum(len(record.get("quiz") or []) for record in records),
                "course_skills": sum(len(record.get("skills") or []) for record in records),
            }
            if counts != expected:
                raise ReconciliationError(f"Số dòng sau khi nạp không khớp bản phát hành: db={counts}, release={expected}")
            if activate:
                connection.execute("UPDATE dataset_versions SET is_active = (version_tag = ?)", (version,))
        return {
            "status": "LOADED",
            "adapter": "sqlite",
            "database": display_path(path),
            "dataset_version": version,
            "records_validated": len(records),
            "records_written": len(records),
            "rows_inserted": max(len(records) - before, 0),
            "rows_updated": min(before, len(records)),
            "row_counts": counts,
            "reconciled": True,
            "active_version": version if activate else None,
        }
    finally:
        connection.close()


def _counts(connection, version) -> dict:
    query = "SELECT COUNT(*) FROM {table} t JOIN courses c ON c.course_id = t.course_id WHERE c.dataset_version = ?"
    return {
        "courses": connection.execute("SELECT COUNT(*) FROM courses WHERE dataset_version = ?", (version,)).fetchone()[0],
        "lessons": connection.execute(query.format(table="lessons"), (version,)).fetchone()[0],
        "quiz_questions": connection.execute(query.format(table="quiz_questions"), (version,)).fetchone()[0],
        "course_skills": connection.execute(query.format(table="course_skills"), (version,)).fetchone()[0],
    }
