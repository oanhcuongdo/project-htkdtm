"""Manual verification of a reproducible 30-record sample.

``create_sample`` draws a stratified, seeded sample from staged records and
writes a worksheet (one row per record × field). A person opens each source
page in a normal browser, fills ``source_value`` and ``result``, then
``score_sheet`` computes field accuracy. Nothing here fetches source pages.
"""
import csv
import json
import math
import random
from collections import Counter, defaultdict
from pathlib import Path

from .storage import display_path, read_jsonl, utc_now, write_json_atomic


RESULTS = {"MATCH", "MISMATCH", "NOT_ON_SOURCE"}
FIELDS_BY_OFFER = {
    "EXTERNAL_REFERENCE": ("title", "rating", "rating_count", "duration_minutes", "lecture_count", "section_count"),
    "INTERNAL": ("title", "level", "skills", "lessons", "quiz_answer_key"),
}
SHEET_COLUMNS = (
    "sample_no", "course_id", "offer_type", "where_to_check", "field", "dataset_value",
    "source_value", "result", "reviewer", "checked_at", "note",
)
MIN_PER_GROUP = 10


def _display(record: dict, field: str) -> str:
    if field == "lessons":
        lessons = record.get("lessons") or []
        return f"{len(lessons)} bài: " + " | ".join(lesson.get("title") or "" for lesson in lessons)
    if field == "quiz_answer_key":
        quiz = record.get("quiz") or []
        return " || ".join(
            f"Q{index}: {item.get('question')} => {item['options'][item['answer_index']] if isinstance(item.get('answer_index'), int) and 0 <= item['answer_index'] < len(item.get('options') or []) else 'ĐÁP ÁN KHÔNG HỢP LỆ'}"
            for index, item in enumerate(quiz, 1)
        )
    value = record.get(field)
    if value is None:
        return "NULL"
    if isinstance(value, (list, dict)):
        return json.dumps(value, ensure_ascii=False)
    return str(value)


def _allocate(groups: dict[str, list], size: int) -> dict[str, int]:
    total = sum(len(items) for items in groups.values())
    if total <= size:
        return {key: len(items) for key, items in groups.items()}
    allocation = {key: min(len(items), MIN_PER_GROUP) for key, items in groups.items()}
    remaining = size - sum(allocation.values())
    while remaining > 0:
        # give the next slot to the group furthest below its proportional share
        candidates = [key for key, items in groups.items() if allocation[key] < len(items)]
        if not candidates:
            break
        key = max(candidates, key=lambda k: len(groups[k]) / total * size - allocation[k])
        allocation[key] += 1
        remaining -= 1
    return allocation


def create_sample(staging_files: list[Path], output_csv: Path, size: int = 30, seed: int = 20261217) -> dict:
    if output_csv.exists():
        raise FileExistsError(f"Phiếu kiểm chứng đã tồn tại, không ghi đè kết quả đã điền: {output_csv}")
    records = []
    for file in staging_files:
        records.extend(record for record in read_jsonl(file) if record.get("quality_status") != "rejected")
    groups = defaultdict(list)
    for record in sorted(records, key=lambda r: r.get("course_id") or ""):
        if record.get("offer_type") in FIELDS_BY_OFFER:
            groups[record["offer_type"]].append(record)
    allocation = _allocate(groups, size)
    rng = random.Random(seed)
    sample = []
    for offer_type in sorted(groups):
        sample.extend(rng.sample(groups[offer_type], allocation[offer_type]))
    output_csv.parent.mkdir(parents=True, exist_ok=True)
    rows = 0
    with output_csv.open("x", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=SHEET_COLUMNS)
        writer.writeheader()
        for number, record in enumerate(sample, 1):
            where = record.get("canonical_url") or "datasets/internal/courses.json (đối chiếu nội dung và tính đúng của đáp án)"
            for field in FIELDS_BY_OFFER[record["offer_type"]]:
                writer.writerow({
                    "sample_no": number, "course_id": record.get("course_id"), "offer_type": record["offer_type"],
                    "where_to_check": where, "field": field, "dataset_value": _display(record, field),
                    "source_value": "", "result": "", "reviewer": "", "checked_at": "", "note": "",
                })
                rows += 1
    summary = {
        "sheet": display_path(output_csv), "created_at": utc_now(), "seed": seed, "sample_size": len(sample),
        "allocation": dict(allocation), "rows": rows, "staging_files": [display_path(path) for path in staging_files],
        "course_ids": [record.get("course_id") for record in sample],
    }
    write_json_atomic(output_csv.with_name("sample.json"), summary)
    return summary


def score_sheet(sheet_csv: Path, report_md: Path, allow_incomplete: bool = False) -> dict:
    with sheet_csv.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    invalid = [row for row in rows if (row.get("result") or "").strip() and row["result"].strip().upper() not in RESULTS]
    if invalid:
        raise ValueError(f"Giá trị result không hợp lệ (chỉ dùng {', '.join(sorted(RESULTS))}): dòng của {invalid[0].get('course_id')}/{invalid[0].get('field')}")
    pending = [row for row in rows if not (row.get("result") or "").strip()]
    unsigned = [row for row in rows if (row.get("result") or "").strip() and not (row.get("reviewer") or "").strip()]
    if (pending or unsigned) and not allow_incomplete:
        raise ValueError(f"Phiếu chưa hoàn tất: {len(pending)} dòng chưa có result, {len(unsigned)} dòng thiếu reviewer.")
    by_field = defaultdict(Counter)
    by_offer = defaultdict(Counter)
    for row in rows:
        result = (row.get("result") or "PENDING").strip().upper() or "PENDING"
        by_field[(row["offer_type"], row["field"])][result] += 1
        by_offer[row["offer_type"]][result] += 1

    def accuracy(counter):
        checked = counter["MATCH"] + counter["MISMATCH"]
        return round(counter["MATCH"] / checked, 4) if checked else None

    samples = {row["sample_no"] for row in rows}
    overall = Counter()
    for counter in by_offer.values():
        overall.update(counter)
    summary = {
        "sheet": display_path(sheet_csv), "scored_at": utc_now(), "samples": len(samples), "rows": len(rows),
        "pending_rows": len(pending), "complete": not pending and not unsigned,
        "overall_accuracy": accuracy(overall),
        "accuracy_by_offer_type": {key: accuracy(counter) for key, counter in by_offer.items()},
        "reviewers": sorted({row["reviewer"].strip() for row in rows if (row.get("reviewer") or "").strip()}),
        "mismatches": [{"course_id": row["course_id"], "field": row["field"], "dataset_value": row["dataset_value"], "source_value": row["source_value"], "note": row.get("note")}
                       for row in rows if (row.get("result") or "").strip().upper() == "MISMATCH"],
    }
    lines = [
        "# Kết quả kiểm chứng thủ công", "", f"Phiếu: `{display_path(sheet_csv)}`", "",
        f"Thời điểm chấm: {summary['scored_at']}", "",
        f"- Số mẫu: {summary['samples']} ({summary['rows']} dòng trường dữ liệu)",
        f"- Người kiểm: {', '.join(summary['reviewers']) or 'chưa có'}",
        f"- Trạng thái phiếu: {'hoàn tất' if summary['complete'] else f'CHƯA HOÀN TẤT ({len(pending)} dòng chờ)'}",
        f"- Độ chính xác tổng (MATCH / (MATCH + MISMATCH)): {_percent(summary['overall_accuracy'])}", "",
        "## Theo trường", "", "| Loại | Trường | MATCH | MISMATCH | NOT_ON_SOURCE | Chờ | Độ chính xác |", "|---|---|---:|---:|---:|---:|---:|",
    ]
    for (offer_type, field), counter in sorted(by_field.items()):
        lines.append(f"| {offer_type} | {field} | {counter['MATCH']} | {counter['MISMATCH']} | {counter['NOT_ON_SOURCE']} | {counter['PENDING']} | {_percent(accuracy(counter))} |")
    if summary["mismatches"]:
        lines.extend(["", "## Sai lệch cần xử lý", "", "| course_id | Trường | Dataset | Nguồn | Ghi chú |", "|---|---|---|---|---|"])
        for item in summary["mismatches"]:
            lines.append(f"| {item['course_id']} | {item['field']} | {item['dataset_value'][:80]} | {item['source_value'][:80]} | {item['note'] or ''} |")
    lines.append("")
    report_md.parent.mkdir(parents=True, exist_ok=True)
    report_md.write_text("\n".join(lines), encoding="utf-8")
    return summary


def _percent(value):
    return "chưa đo" if value is None else f"{value * 100:.2f}%"
