#!/usr/bin/env python3
"""Validate real explanation-review samples and AI recommendation failure cases."""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

EVALUATION_DIR = Path(__file__).resolve().parent
DEFAULT_SAMPLES = EVALUATION_DIR / "explanation_samples.json"
DEFAULT_FAILURES = EVALUATION_DIR / "explanation_failure_cases.json"
MODELS = {"M0", "M1", "M2"}
CLAIM_TYPES = {"skill_gap", "level_fit", "prerequisite", "price", "time"}
VERDICTS = {
    "CORRECT",
    "PARTIALLY_CORRECT",
    "INCORRECT",
    "INSUFFICIENT_EVIDENCE",
}
FAILURE_CATEGORIES = {"DATA", "LABELS", "FILTERING", "EMBEDDING", "WEIGHTS"}
SEVERITIES = {"LOW", "MEDIUM", "HIGH"}
ROOT_CAUSE_STATUSES = {"CONFIRMED", "HYPOTHESIS"}
EMAIL_RE = re.compile(r"[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}", re.IGNORECASE)
VN_PHONE_RE = re.compile(r"(?<!\d)(?:\+84|0)(?:3|5|7|8|9)\d{8}(?!\d)")
SENSITIVE_KEYS = {
    "email", "phone", "phone_number", "mobile", "full_name", "password",
    "national_id", "cccd", "cmnd", "passport", "address",
}


def _read_json(path: Path, errors: list[str], label: str) -> Any:
    if not path.is_file():
        errors.append(f"Missing {label}: {path}")
        return None
    try:
        with path.open(encoding="utf-8-sig") as handle:
            return json.load(handle)
    except (OSError, json.JSONDecodeError) as exc:
        errors.append(f"Cannot read {label}: {exc}")
        return None


def _non_empty_text(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _string_list(value: Any) -> bool:
    return isinstance(value, list) and all(_non_empty_text(item) for item in value)


def _scan_pii(value: Any, path: str, errors: list[str]) -> None:
    if isinstance(value, dict):
        for key, child in value.items():
            child_path = f"{path}.{key}"
            if str(key).strip().lower() in SENSITIVE_KEYS and child not in (None, "", [], {}):
                errors.append(f"Possible PII field at {child_path}")
            _scan_pii(child, child_path, errors)
    elif isinstance(value, list):
        for index, child in enumerate(value):
            _scan_pii(child, f"{path}[{index}]", errors)
    elif isinstance(value, str):
        if EMAIL_RE.search(value):
            errors.append(f"Possible email address at {path}")
        elif VN_PHONE_RE.search(value):
            errors.append(f"Possible Vietnamese phone number at {path}")


def _expected_overall_verdict(verdicts: list[str]) -> str:
    if "INCORRECT" in verdicts:
        return "INCORRECT"
    if "PARTIALLY_CORRECT" in verdicts:
        return "PARTIALLY_CORRECT"
    if "CORRECT" in verdicts and "INSUFFICIENT_EVIDENCE" in verdicts:
        return "PARTIALLY_CORRECT"
    if "CORRECT" in verdicts:
        return "CORRECT"
    return "INSUFFICIENT_EVIDENCE"


def _validate_sample(sample: Any, index: int, errors: list[str]) -> None:
    prefix = f"samples[{index}]"
    if not isinstance(sample, dict):
        errors.append(f"{prefix} must be an object")
        return

    required_text = (
        "sample_id", "comparison_group_id", "request_id", "captured_at",
        "model_version", "dataset_version_id", "learner_key", "course_id",
        "trace_ref", "catalog_ref",
    )
    for field in required_text:
        if not _non_empty_text(sample.get(field)):
            errors.append(f"{prefix}.{field} must be a non-empty string")

    if sample.get("model_name") not in MODELS:
        errors.append(f"{prefix}.model_name must be one of M0/M1/M2")
    rank = sample.get("rank")
    if isinstance(rank, bool) or not isinstance(rank, int) or not 1 <= rank <= 5:
        errors.append(f"{prefix}.rank must be an integer from 1 to 5")
    top_k = sample.get("top_k")
    if isinstance(top_k, bool) or not isinstance(top_k, int) or top_k != 5:
        errors.append(f"{prefix}.top_k must equal 5")

    captured_at = sample.get("captured_at")
    if _non_empty_text(captured_at):
        try:
            parsed = datetime.fromisoformat(captured_at.replace("Z", "+00:00"))
            if parsed.tzinfo is None or parsed.utcoffset() is None:
                errors.append(f"{prefix}.captured_at must include a timezone")
        except ValueError:
            errors.append(f"{prefix}.captured_at must be ISO-8601")

    source = sample.get("source_snapshot")
    if not isinstance(source, dict):
        errors.append(f"{prefix}.source_snapshot must be an object")
    else:
        for field in ("learner_profile", "filter_profile", "course"):
            if not isinstance(source.get(field), dict):
                errors.append(f"{prefix}.source_snapshot.{field} must be an object")
        course_snapshot = source.get("course")
        if isinstance(course_snapshot, dict):
            for field in (
                "course_id", "title", "description", "skills", "direct_skills",
                "inferred_skills", "skill_ids", "prerequisite_skill_ids", "level",
                "approval_status", "offer_type", "price_amount", "price_currency",
                "duration_minutes", "required_hours_per_week", "popularity_score",
            ):
                if field not in course_snapshot:
                    errors.append(f"{prefix}.source_snapshot.course.{field} is required (null is allowed)")
            if course_snapshot.get("course_id") != sample.get("course_id"):
                errors.append(f"{prefix}.source_snapshot.course.course_id must match sample.course_id")
        for field in (
            "target_skills", "current_skill_ids", "target_level",
            "course_prerequisites", "skill_prerequisites",
        ):
            if field not in source:
                errors.append(f"{prefix}.source_snapshot.{field} is required (null is allowed)")

    explanation = sample.get("explanation")
    if not isinstance(explanation, dict):
        errors.append(f"{prefix}.explanation must be an object")
        explanation = {}
    for field in (
        "claims", "skill_gaps", "level_fit", "prerequisites", "price",
        "time", "missing_fields_to_confirm",
    ):
        if field not in explanation:
            errors.append(f"{prefix}.explanation.{field} is required")
    for field in ("skill_gaps", "level_fit", "prerequisites", "price", "time"):
        if field in explanation and not isinstance(explanation[field], dict):
            errors.append(f"{prefix}.explanation.{field} must be an object")
    if "missing_fields_to_confirm" in explanation and not _string_list(explanation["missing_fields_to_confirm"]):
        errors.append(f"{prefix}.explanation.missing_fields_to_confirm must be a string array")
    claims = explanation.get("claims")
    if not isinstance(claims, list):
        errors.append(f"{prefix}.explanation.claims must be an array")
        claims = []
    claim_types: list[str] = []
    for claim_index, claim in enumerate(claims):
        claim_prefix = f"{prefix}.explanation.claims[{claim_index}]"
        if not isinstance(claim, dict):
            errors.append(f"{claim_prefix} must be an object")
            continue
        claim_type = claim.get("type")
        if claim_type not in CLAIM_TYPES:
            errors.append(f"{claim_prefix}.type is unsupported")
        else:
            claim_types.append(claim_type)
        if not _non_empty_text(claim.get("text")):
            errors.append(f"{claim_prefix}.text must be a non-empty string")
        if not _string_list(claim.get("source_fields")) or not claim.get("source_fields"):
            errors.append(f"{claim_prefix}.source_fields must be a non-empty string array")

    reviews = sample.get("claim_reviews")
    if not isinstance(reviews, list):
        errors.append(f"{prefix}.claim_reviews must be an array")
        reviews = []
    review_types: list[str] = []
    review_verdicts: list[str] = []
    for review_index, review in enumerate(reviews):
        review_prefix = f"{prefix}.claim_reviews[{review_index}]"
        if not isinstance(review, dict):
            errors.append(f"{review_prefix} must be an object")
            continue
        claim_type = review.get("claim_type")
        if claim_type not in CLAIM_TYPES:
            errors.append(f"{review_prefix}.claim_type is unsupported")
        else:
            review_types.append(claim_type)
        verdict = review.get("verdict")
        if verdict not in VERDICTS:
            errors.append(f"{review_prefix}.verdict is unsupported")
        else:
            review_verdicts.append(verdict)
        checked_values = review.get("checked_source_values")
        if not isinstance(checked_values, dict) or not checked_values:
            errors.append(f"{review_prefix}.checked_source_values must be a non-empty object")
        if not _non_empty_text(review.get("reviewer_note")):
            errors.append(f"{review_prefix}.reviewer_note must explain the judgment")

    if len(claim_types) != len(set(claim_types)):
        errors.append(f"{prefix} contains duplicate explanation claim types")
    if len(review_types) != len(set(review_types)):
        errors.append(f"{prefix} contains duplicate claim_reviews")
    if set(claim_types) != set(review_types):
        errors.append(f"{prefix} claim_reviews must review every emitted claim exactly once")

    overall = sample.get("explanation_verdict")
    if overall not in VERDICTS:
        errors.append(f"{prefix}.explanation_verdict is unsupported")
    elif overall != _expected_overall_verdict(review_verdicts):
        errors.append(f"{prefix}.explanation_verdict does not match its claim_reviews")


def _validate_failure_case(
    case: Any,
    index: int,
    sample_ids: set[str],
    errors: list[str],
) -> None:
    prefix = f"failure_cases[{index}]"
    if not isinstance(case, dict):
        errors.append(f"{prefix} must be an object")
        return
    for field in (
        "case_id", "summary", "observed_behavior", "expected_behavior",
        "root_cause", "recommended_action",
    ):
        if not _non_empty_text(case.get(field)):
            errors.append(f"{prefix}.{field} must be a non-empty string")
    if case.get("model_name") not in MODELS:
        errors.append(f"{prefix}.model_name must be one of M0/M1/M2")
    if case.get("category") not in FAILURE_CATEGORIES:
        errors.append(f"{prefix}.category must be one of {sorted(FAILURE_CATEGORIES)}")
    if case.get("severity") not in SEVERITIES:
        errors.append(f"{prefix}.severity must be LOW/MEDIUM/HIGH")
    if case.get("root_cause_status") not in ROOT_CAUSE_STATUSES:
        errors.append(f"{prefix}.root_cause_status must be CONFIRMED or HYPOTHESIS")
    if case.get("status") not in {"OPEN", "IN_PROGRESS", "RESOLVED"}:
        errors.append(f"{prefix}.status is invalid")
    related = case.get("sample_ids")
    if not _string_list(related) or not related:
        errors.append(f"{prefix}.sample_ids must be a non-empty string array")
    else:
        for sample_id in related:
            if sample_id not in sample_ids:
                errors.append(f"{prefix} references unknown sample_id {sample_id}")
    if not _string_list(case.get("evidence_refs")) or not case.get("evidence_refs"):
        errors.append(f"{prefix}.evidence_refs must be a non-empty string array")


def validate_explanations(
    *, samples_path: Path = DEFAULT_SAMPLES,
    failure_cases_path: Path = DEFAULT_FAILURES,
) -> dict[str, Any]:
    errors: list[str] = []
    samples_doc = _read_json(samples_path, errors, "explanation_samples.json")
    failures_doc = _read_json(failure_cases_path, errors, "explanation_failure_cases.json")

    samples: list[Any] = []
    failures: list[Any] = []
    target_sample_count = 30
    target_match_rate = 0.90
    target_min_failures = 10
    target_max_failures = 15

    if isinstance(samples_doc, dict):
        if samples_doc.get("schema_version") != 1:
            errors.append("explanation_samples.schema_version must equal 1")
        samples = samples_doc.get("samples")
        if not isinstance(samples, list):
            errors.append("explanation_samples.samples must be an array")
            samples = []
        target_sample_count = samples_doc.get("target_sample_count", 30)
        target_match_rate = samples_doc.get("target_match_rate", 0.90)
        if isinstance(target_sample_count, bool) or not isinstance(target_sample_count, int) or target_sample_count < 1:
            errors.append("target_sample_count must be a positive integer")
            target_sample_count = 30
        if isinstance(target_match_rate, bool) or not isinstance(target_match_rate, (int, float)) or not 0 < target_match_rate <= 1:
            errors.append("target_match_rate must be in (0, 1]")
            target_match_rate = 0.90
        if samples_doc.get("status") not in {"EMPTY_TEMPLATE", "IN_PROGRESS", "READY"}:
            errors.append("explanation_samples.status is invalid")
    else:
        errors.append("explanation_samples must be a JSON object")

    if isinstance(failures_doc, dict):
        if failures_doc.get("schema_version") != 1:
            errors.append("explanation_failure_cases.schema_version must equal 1")
        failures = failures_doc.get("failure_cases")
        if not isinstance(failures, list):
            errors.append("explanation_failure_cases.failure_cases must be an array")
            failures = []
        target_min_failures = failures_doc.get("target_min_cases", 10)
        target_max_failures = failures_doc.get("target_max_cases", 15)
        if (
            isinstance(target_min_failures, bool)
            or not isinstance(target_min_failures, int)
            or isinstance(target_max_failures, bool)
            or not isinstance(target_max_failures, int)
            or target_min_failures < 0
            or target_max_failures < target_min_failures
        ):
            errors.append("failure-case target range is invalid")
            target_min_failures, target_max_failures = 10, 15
        if failures_doc.get("status") not in {"EMPTY_TEMPLATE", "IN_PROGRESS", "READY"}:
            errors.append("explanation_failure_cases.status is invalid")
    else:
        errors.append("explanation_failure_cases must be a JSON object")

    sample_ids: set[str] = set()
    for index, sample in enumerate(samples):
        _validate_sample(sample, index, errors)
        if isinstance(sample, dict) and _non_empty_text(sample.get("sample_id")):
            sample_id = sample["sample_id"]
            if sample_id in sample_ids:
                errors.append(f"Duplicate sample_id: {sample_id}")
            sample_ids.add(sample_id)
        _scan_pii(sample, f"samples[{index}]", errors)

    failure_ids: set[str] = set()
    for index, case in enumerate(failures):
        _validate_failure_case(case, index, sample_ids, errors)
        if isinstance(case, dict) and _non_empty_text(case.get("case_id")):
            case_id = case["case_id"]
            if case_id in failure_ids:
                errors.append(f"Duplicate failure case_id: {case_id}")
            failure_ids.add(case_id)
        _scan_pii(case, f"failure_cases[{index}]", errors)

    verdict_counts = {verdict: 0 for verdict in sorted(VERDICTS)}
    claim_counts = {verdict: 0 for verdict in sorted(VERDICTS)}
    for sample in samples:
        if not isinstance(sample, dict):
            continue
        verdict = sample.get("explanation_verdict")
        if verdict in verdict_counts:
            verdict_counts[verdict] += 1
        for review in sample.get("claim_reviews", []) if isinstance(sample.get("claim_reviews"), list) else []:
            if isinstance(review, dict) and review.get("verdict") in claim_counts:
                claim_counts[review["verdict"]] += 1

    verifiable_claims = (
        claim_counts["CORRECT"]
        + claim_counts["PARTIALLY_CORRECT"]
        + claim_counts["INCORRECT"]
    )
    match_rate = (
        claim_counts["CORRECT"] / verifiable_claims
        if verifiable_claims
        else None
    )
    samples_ready = len(samples) >= target_sample_count
    match_rate_ready = match_rate is not None and match_rate >= target_match_rate
    failures_ready = target_min_failures <= len(failures) <= target_max_failures

    return {
        "valid": not errors,
        "errors": errors,
        "metrics": {
            "sample_count": len(samples),
            "target_sample_count": target_sample_count,
            "sample_count_ready": samples_ready,
            "explanation_verdict_counts": verdict_counts,
            "claim_verdict_counts": claim_counts,
            "verifiable_claim_count": verifiable_claims,
            "insufficient_evidence_claim_count": claim_counts["INSUFFICIENT_EVIDENCE"],
            "explanation_data_match_rate": round(match_rate, 4) if match_rate is not None else None,
            "target_match_rate": target_match_rate,
            "match_rate_ready": match_rate_ready,
            "failure_case_count": len(failures),
            "target_failure_case_range": [target_min_failures, target_max_failures],
            "failure_cases_ready": failures_ready,
            "overall_ready": not errors and samples_ready and match_rate_ready and failures_ready,
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--samples", type=Path, default=DEFAULT_SAMPLES)
    parser.add_argument("--failure-cases", type=Path, default=DEFAULT_FAILURES)
    parser.add_argument(
        "--require-ready",
        action="store_true",
        help="return exit code 1 unless sample, match-rate and failure-case targets are met",
    )
    args = parser.parse_args()
    report = validate_explanations(
        samples_path=args.samples,
        failure_cases_path=args.failure_cases,
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if not report["valid"]:
        return 1
    if args.require_ready and not report["metrics"]["overall_ready"]:
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
