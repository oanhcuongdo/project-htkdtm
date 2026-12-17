import json
from collections import Counter
from pathlib import Path

from .deduplicate import deduplicate
from .normalize import normalize_course
from .quality_check import FLAG_DESCRIPTIONS, check_quality
from .skill_mapping import load_taxonomy, map_skills, taxonomy_version
from .storage import display_path, read_jsonl, utc_now, write_json_atomic, write_jsonl_new


COVERAGE_FIELDS = ("title", "description", "skills", "level", "language", "price_amount", "duration_minutes", "rating", "lecture_count", "lessons", "quiz")


def transform_batch(batch_dir: Path, staging_root: Path, approved_root: Path, reports_root: Path, taxonomy_path: Path | None = None):
    batch_id = batch_dir.name
    raw_file = batch_dir / "records.jsonl"
    staging_dir = staging_root / batch_id
    approved_dir = approved_root / batch_id
    if staging_dir.exists() or approved_dir.exists():
        raise FileExistsError(f"Lô staging/approved đã tồn tại: {batch_id}")
    taxonomy = load_taxonomy(taxonomy_path)
    records = []
    for raw in read_jsonl(raw_file):
        record = normalize_course(raw)
        record = map_skills(record, taxonomy)
        records.append(record)
    records, near_pairs = deduplicate(records)
    records = [check_quality(record) for record in records]
    approved = [record for record in records if record["quality_status"] == "approved_candidate"]
    staging_dir.mkdir(parents=True)
    approved_dir.mkdir(parents=True)
    write_jsonl_new(staging_dir / "courses.jsonl", records)
    write_jsonl_new(approved_dir / "courses.jsonl", approved)
    statuses = Counter(record["quality_status"] for record in records)
    duplicates = Counter(record["duplicate_status"] for record in records)
    offer_types = Counter(record.get("offer_type") or "unknown" for record in records)
    flag_counts = Counter(flag for record in records for flag in record["quality_flags"])
    coverage = Counter()
    for record in records:
        for key in COVERAGE_FIELDS:
            coverage[key] += record.get(key) not in (None, [], "")
    summary = {
        "batch_id": batch_id,
        "generated_at": utc_now(),
        "records_in": len(records),
        "records_staged": len(records),
        "approved_candidates": len(approved),
        "offer_type_counts": dict(offer_types),
        "quality_status_counts": dict(statuses),
        "duplicate_status_counts": dict(duplicates),
        "quality_flag_counts": dict(flag_counts),
        "near_duplicate_pair_count": len(near_pairs),
        "field_non_null_counts": {key: coverage[key] for key in COVERAGE_FIELDS},
        "taxonomy_loaded": taxonomy is not None,
        "taxonomy_path": display_path(taxonomy_path) if taxonomy_path else None,
        "taxonomy_version": taxonomy_version(taxonomy_path),
        "records_with_skill_ids": sum(bool(record.get("skill_ids")) for record in records),
        "external_source_accuracy": None,
        "note": "Độ chính xác so với nguồn được đo bằng kiểm chứng thủ công 30 mẫu (pipeline_cli.py verify-sample / verify-score).",
    }
    write_json_atomic(staging_dir / "manifest.json", summary)
    write_json_atomic(approved_dir / "manifest.json", {**summary, "approved_candidates": len(approved)})
    batch_reports = reports_root / batch_id
    batch_reports.mkdir(parents=True, exist_ok=True)
    report_path = batch_reports / "dq.md"
    total = len(records)
    lines = [
        f"# Báo cáo chất lượng dữ liệu: {batch_id}",
        "",
        f"Thời điểm tạo: {summary['generated_at']}",
        "",
        f"- Bản ghi đưa vào bước rà soát: {total}",
        f"- Theo loại cung cấp: {', '.join(f'{key} = {value}' for key, value in sorted(offer_types.items()))}",
        f"- Ứng viên được duyệt: {len(approved)}",
        f"- Khử trùng tầng 1 (trùng hoàn toàn theo nguồn + mã/URL): {duplicates.get('exact_duplicate', 0)} bản ghi",
        f"- Khử trùng tầng 2 (gần trùng tiêu đề ≥ 0,9): {duplicates.get('near_duplicate', 0)} bản ghi, {len(near_pairs)} cặp",
        f"- Taxonomy: {'đã nạp' if taxonomy else 'chưa cấu hình'}"
        + (f" (`{Path(taxonomy_path).name}`, phiên bản {summary['taxonomy_version'] or 'không rõ'})" if taxonomy else ""),
        f"- Bản ghi có `skill_ids` chuẩn: {summary['records_with_skill_ids']}",
        "",
        "## Trạng thái chất lượng",
        "",
        "| Trạng thái | Số bản ghi |",
        "|---|---:|",
    ]
    lines.extend(f"| {status} | {count} |" for status, count in sorted(statuses.items()))
    lines.extend(["", "## Cờ chất lượng", "", "| Cờ | Ý nghĩa | Số bản ghi |", "|---|---|---:|"])
    lines.extend(f"| `{flag}` | {FLAG_DESCRIPTIONS.get(flag, '')} | {count} |" for flag, count in sorted(flag_counts.items()))
    lines.extend(["", "## Mức độ đầy đủ của trường", "", "| Trường | Có dữ liệu | Tổng số | Tỷ lệ đầy đủ |", "|---|---:|---:|---:|"])
    for field in COVERAGE_FIELDS:
        percentage = coverage[field] / total * 100 if total else 0
        lines.append(f"| {field} | {coverage[field]} | {total} | {percentage:.2f}% |")
    lines.extend(["", "Giá trị thiếu vẫn là null; không tự tạo giá, cấp độ, thời lượng hay mô tả. Kỹ năng suy luận luôn mang cờ rà soát.", ""])
    report_path.write_text("\n".join(lines), encoding="utf-8")
    (batch_reports / "near_duplicates.json").write_text(json.dumps(near_pairs, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return summary
