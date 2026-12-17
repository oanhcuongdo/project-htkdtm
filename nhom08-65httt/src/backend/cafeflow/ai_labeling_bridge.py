"""Convert approved AI-assisted reference Excel into evaluation JSON and compute agreement."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any

import openpyxl

from .ai_evaluation import PROTOCOL
from .news_analysis_schema import NEWS_TOPIC_LABELS

ALLOWED_TOPICS = {code for code, _ in NEWS_TOPIC_LABELS}
ALLOWED_SPLITS = {"DEVELOPMENT": "development", "HOLDOUT": "holdout"}
ALLOWED_STATUSES = {"ACCEPTED_BY_HUY_AI_ASSISTED", "BLOCKED_RIGHTS"}
ALLOWED_RELEVANT = {"TRUE": True, "FALSE": False, "UNCERTAIN": None}


def _clean_text(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text if text else None


def _parse_topics(raw_topics: Any) -> list[str]:
    text = _clean_text(raw_topics)
    if not text:
        return []
    parts = [part.strip() for part in text.replace(";", ",").split(",") if part.strip()]
    deduped = list(dict.fromkeys(parts))
    unknown = [topic for topic in deduped if topic not in ALLOWED_TOPICS]
    if unknown:
        raise ValueError(f"Unsupported topic code(s): {unknown}")
    return deduped


def load_approved_reference_excel(excel_path: str | Path, manifest_path: str | Path) -> dict[str, Any]:
    """Load REFERENCE_APPROVED sheet, verify against corpus_60_v2 manifest, and normalize records."""
    manifest_records = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
    if isinstance(manifest_records, dict):
        manifest_records = manifest_records.get("records", [])
    by_case_id = {rec["case_id"]: rec for rec in manifest_records}

    wb = openpyxl.load_workbook(excel_path, data_only=True, read_only=True)
    try:
        if "REFERENCE_APPROVED" not in wb.sheetnames:
            raise ValueError("Missing REFERENCE_APPROVED sheet")
        ws = wb["REFERENCE_APPROVED"]
        rows = list(ws.iter_rows(values_only=True))
    finally:
        wb.close()

    if not rows:
        raise ValueError("REFERENCE_APPROVED sheet is empty")
    headers = [str(col).strip() if col is not None else "" for col in rows[0]]
    cases: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    for raw_row in rows[1:]:
        if not any(raw_row):
            continue
        row = dict(zip(headers, raw_row))
        case_id = _clean_text(row.get("Sample ID"))
        if not case_id or case_id in seen_ids:
            raise ValueError(f"Invalid or duplicate Sample ID: {case_id!r}")
        seen_ids.add(case_id)

        manifest_rec = by_case_id.get(case_id)
        if manifest_rec is None:
            raise ValueError(f"Sample ID missing from v2 manifest: {case_id}")

        split_raw = (_clean_text(row.get("Split")) or "").upper()
        if split_raw not in ALLOWED_SPLITS:
            raise ValueError(f"Invalid split for {case_id}: {split_raw!r}")
        split = ALLOWED_SPLITS[split_raw]
        manifest_split = ALLOWED_SPLITS.get(str(manifest_rec.get("split", "")).upper())
        if split != manifest_split:
            raise ValueError(f"Split mismatch for {case_id}: {split} != {manifest_split}")

        url = _clean_text(row.get("URL"))
        sha256 = (_clean_text(row.get("SHA-256")) or "").lower()
        if url != manifest_rec.get("original_url"):
            raise ValueError(f"URL mismatch for {case_id}")
        if sha256 != str(manifest_rec.get("raw_sha256", "")).lower():
            raise ValueError(f"SHA-256 mismatch for {case_id}")

        status = _clean_text(row.get("Status"))
        if status not in ALLOWED_STATUSES:
            raise ValueError(f"Invalid status for {case_id}: {status!r}")

        if status == "BLOCKED_RIGHTS":
            relevant_label = "BLOCKED"
            relevant_value = None
            topics: list[str] = []
            eligible_for_gemini = False
        else:
            rel_raw = (_clean_text(row.get("Relevant")) or "").upper()
            if rel_raw not in ALLOWED_RELEVANT:
                raise ValueError(f"Invalid Relevant value for {case_id}: {rel_raw!r}")
            relevant_label = rel_raw
            relevant_value = ALLOWED_RELEVANT[rel_raw]
            topics = _parse_topics(row.get("Topics")) if relevant_value is True else []
            eligible_for_gemini = manifest_rec.get("ai_right") == "ALLOWED"

        cases.append(
            {
                "id": case_id,
                "split": split,
                "event_group": manifest_rec["event_group_id"],
                "source_id": manifest_rec["source_id"],
                "title": manifest_rec["title"],
                "content_excerpt": manifest_rec["content_excerpt"],
                "url": url,
                "raw_sha256": sha256,
                "status": status,
                "eligible_for_gemini": eligible_for_gemini,
                "relevant": relevant_value,
                "reference_relevant": relevant_label,
                "topics": topics,
                "event_type": _clean_text(row.get("Event type")) if relevant_value is True else None,
                "commodity": _clean_text(row.get("Commodity")) if relevant_value is True else None,
                "geography": _clean_text(row.get("Geography")) if relevant_value is True else None,
                "event_date": _clean_text(row.get("Event date")) if relevant_value is True else None,
                "evidence": _clean_text(row.get("Evidence")),
                "uncertainty": _clean_text(row.get("Uncertainty")),
                "provenance": _clean_text(row.get("Provenance")),
            }
        )

    dev_cases = [c for c in cases if c["split"] == "development"]
    holdout_cases = [c for c in cases if c["split"] == "holdout"]
    dev_groups = {c["event_group"] for c in dev_cases}
    holdout_groups = {c["event_group"] for c in holdout_cases}
    if dev_groups & holdout_groups:
        raise ValueError(f"Overlapping event_group between splits: {sorted(dev_groups & holdout_groups)}")

    return {
        "protocol": PROTOCOL,
        "label_provenance": "AI_ASSISTED_PROVISIONAL",
        "is_independent_human_gold": False,
        "minh_independent_submitted": False,
        "manifest_sha256": hashlib.sha256(Path(manifest_path).read_bytes()).hexdigest(),
        "counts": {
            "total": len(cases),
            "development": len(dev_cases),
            "holdout": len(holdout_cases),
            "relevant_distribution": dict(Counter(c["reference_relevant"] for c in cases)),
            "eligible_for_gemini": sum(1 for c in cases if c["eligible_for_gemini"]),
            "blocked_from_gemini": sum(1 for c in cases if not c["eligible_for_gemini"]),
        },
        "development": {
            "protocol": PROTOCOL,
            "suite": "news",
            "split": "development",
            "dataset_id": "cafeflow-news-v2-dev-ai-provisional",
            "label_provenance": "AI_ASSISTED_PROVISIONAL",
            "cases": dev_cases,
        },
        "holdout": {
            "protocol": PROTOCOL,
            "suite": "news",
            "split": "holdout",
            "dataset_id": "cafeflow-news-v2-holdout-ai-provisional",
            "label_provenance": "AI_ASSISTED_PROVISIONAL",
            "cases": holdout_cases,
        },
    }


def compute_inter_annotator_agreement(
    reference_cases: list[dict[str, Any]],
    independent_cases: list[dict[str, Any]],
) -> dict[str, Any]:
    """Compute exact agreement and Cohen's kappa on `reference_relevant` across overlapping IDs."""
    ref_map = {c["id"]: c for c in reference_cases}
    ind_map = {c["id"]: c for c in independent_cases}
    shared_ids = sorted(ref_map.keys() & ind_map.keys())
    if not shared_ids:
        return {"paired_count": 0, "relevant_exact_rate": None, "cohen_kappa_relevant": None}

    pairs = []
    topic_matches = 0
    for cid in shared_ids:
        a = ref_map[cid].get("reference_relevant")
        b = ind_map[cid].get("reference_relevant")
        if a is None or b is None or a == "BLOCKED" or b == "BLOCKED":
            continue
        pairs.append((a, b))
        if sorted(ref_map[cid].get("topics") or []) == sorted(ind_map[cid].get("topics") or []):
            topic_matches += 1

    if not pairs:
        return {"paired_count": 0, "relevant_exact_rate": None, "cohen_kappa_relevant": None}

    n = len(pairs)
    po = sum(1 for a, b in pairs if a == b) / n
    labels = sorted({a for a, _ in pairs} | {b for _, b in pairs})
    pe = sum(
        (sum(1 for a, _ in pairs if a == lbl) / n) * (sum(1 for _, b in pairs if b == lbl) / n)
        for lbl in labels
    )
    kappa = 1.0 if pe == 1.0 else round((po - pe) / (1.0 - pe), 6)
    return {
        "paired_count": n,
        "relevant_exact_rate": round(po, 6),
        "topics_exact_rate": round(topic_matches / n, 6),
        "cohen_kappa_relevant": kappa,
    }


def export_provisional_bundle(excel_path: str | Path, manifest_path: str | Path, out_dir: str | Path) -> dict[str, Any]:
    bundle = load_approved_reference_excel(excel_path, manifest_path)
    target = Path(out_dir)
    target.mkdir(parents=True, exist_ok=True)
    for name in ("development", "holdout"):
        (target / f"{name}_ai_provisional.json").write_text(
            json.dumps(bundle[name], ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    summary = {k: bundle[k] for k in ("protocol", "label_provenance", "is_independent_human_gold", "minh_independent_submitted", "manifest_sha256", "counts")}
    (target / "provisional_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Export approved AI-assisted Excel labels to evaluation JSON.")
    parser.add_argument("--excel", required=True)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--out-dir", required=True)
    args = parser.parse_args(argv)
    summary = export_provisional_bundle(args.excel, args.manifest, args.out_dir)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
