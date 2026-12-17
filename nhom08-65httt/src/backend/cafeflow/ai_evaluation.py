"""Offline scoring and reproducibility checks for R10 and R12."""

import argparse
import hashlib
import json
import re
from collections import Counter
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from .news_analysis_schema import NEWS_TOPIC_LABELS


PROTOCOL = "cafeflow-eval-v1"
TOPICS = {code for code, _ in NEWS_TOPIC_LABELS}
CHECKS = {
    "news": {"event_fields", "missing_values", "assertion_type"},
    "brief": {"numbers", "source_links", "period", "missing_data", "claim_type", "coverage"},
}
IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:\/-]{0,119}")
HASH = re.compile(r"[a-f0-9]{64}")
COST = re.compile(r"[0-9]{1,16}(?:\.[0-9]{1,9})?")
STATUS = {"ok", "invalid_output", "timeout", "rate_limit", "provider_error", "policy_blocked"}


def _require(condition, field):
    if not condition:
        raise ValueError(f"Invalid or incomplete evaluation field: {field}")


def _ids(values, field):
    _require(isinstance(values, list), field)
    _require(all(isinstance(value, str) and IDENTIFIER.fullmatch(value) for value in values), field)
    _require(len(set(values)) == len(values), field)
    return set(values)


def manifest_hash(manifest):
    canonical = json.dumps(manifest, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _manifest(manifest):
    _require(isinstance(manifest, dict) and manifest.get("protocol") == PROTOCOL, "manifest.protocol")
    suite = manifest.get("suite")
    split = manifest.get("split")
    _require(isinstance(suite, str) and suite in CHECKS, "manifest.suite")
    _require(split in (("development", "holdout") if suite == "news" else ("fixture", "independent")), "manifest.split")
    _ids([manifest.get("dataset_id")], "manifest.dataset_id")
    cases = manifest.get("cases")
    _require(isinstance(cases, list) and cases and all(isinstance(case, dict) for case in cases), "manifest.cases")
    _ids([case.get("id") for case in cases], "manifest.cases.id")
    for case in cases:
        if suite == "news":
            _ids([case.get("event_group")], "manifest.cases.event_group")
            gold = _ids(case.get("topics"), "manifest.cases.topics")
            _require(type(case.get("relevant")) is bool and gold <= TOPICS, "manifest.cases.labels")
            _require(case["relevant"] or not gold, "manifest.cases.labels")
        else:
            _ids([case.get("scenario")], "manifest.cases.scenario")
    return suite, split, {case["id"]: case for case in cases}


def verify_news_splits(development, holdout):
    dev_suite, dev_split, dev = _manifest(development)
    test_suite, test_split, test = _manifest(holdout)
    _require((dev_suite, dev_split, test_suite, test_split) == ("news", "development", "news", "holdout"), "news.splits")
    _require(len(dev) == 20 and len(test) == 40, "news.split_sizes")
    _require(not (dev.keys() & test.keys()), "news.overlapping_case_ids")
    dev_groups = {case["event_group"] for case in dev.values()}
    test_groups = {case["event_group"] for case in test.values()}
    _require(not (dev_groups & test_groups), "news.overlapping_event_groups")
    return {"development": manifest_hash(development), "holdout": manifest_hash(holdout)}


def _ratio(numerator, denominator):
    return round(numerator / denominator, 6) if denominator else None


def _review(review, allowed_evidence, suite):
    _require(isinstance(review, dict), "review")
    _ids([review.get("reviewer")], "review.reviewer")
    checks = review.get("checks")
    _require(isinstance(checks, dict) and checks.keys() == CHECKS[suite], "review.checks")
    _require(all(value in ("pass", "fail", "uncertain") for value in checks.values()), "review.checks.verdict")
    claims = review.get("claims")
    _require(isinstance(claims, dict), "review.claims")
    _ids(list(claims), "review.claims.id")
    normalized = {}
    for claim_id, claim in claims.items():
        _require(isinstance(claim, dict), "review.claim")
        verdict = claim.get("verdict")
        _require(verdict in ("supported", "unsupported", "insufficient"), "review.claim.verdict")
        citations = _ids(claim.get("evidence_ids"), "review.claim.evidence_ids")
        _require(verdict != "supported" or (citations and citations <= allowed_evidence), "review.claim.citation")
        normalized[claim_id] = {"verdict": verdict, "evidence_ids": sorted(citations)}
    return review["reviewer"], checks, normalized


def _review_summary(row, suite):
    reviews = row.get("reviews", [])
    _require(isinstance(reviews, list) and len(reviews) <= 2, "results.reviews")
    _require(bool(reviews) or "adjudication" not in row, "results.adjudication")
    evidence = _ids(row.get("evidence_ids", []), "results.evidence_ids")
    checked = [_review(review, evidence, suite) for review in reviews]
    if len(checked) < 2:
        _require("adjudication" not in row, "results.adjudication")
        return checked[0][1:] if checked else None, False
    first, second = checked
    _require(first[0] != second[0] and first[2].keys() == second[2].keys(), "results.independent_reviewers_or_claim_ids")
    if first[1:] == second[1:]:
        _require("adjudication" not in row, "results.adjudication")
        return first[1:], False
    if "adjudication" not in row:
        return None, True
    final = _review(row["adjudication"], evidence, suite)
    _require(final[0] not in (first[0], second[0]) and final[2].keys() == first[2].keys(), "results.adjudicator_or_claim_ids")
    return final[1:], True


def score_evaluation(manifest, run, *, development=None):
    suite, split, cases = _manifest(manifest)
    _require(isinstance(run, dict) and run.get("protocol") == PROTOCOL, "run.protocol")
    digest = manifest_hash(manifest)
    _require(run.get("manifest_hash") == digest, "run.manifest_hash")
    mode = run.get("mode")
    _require(mode in ("fixture", "mock", "real"), "run.mode")
    _require((split not in ("holdout", "independent")) or mode == "real", "run.mode_for_locked_split")
    _require(split != "fixture" or mode != "real", "run.fixture_mode")
    if split == "holdout":
        _require(development is not None, "run.development_manifest")
        locked = verify_news_splits(development, manifest)
        _require(run.get("development_manifest_hash") == locked["development"], "run.development_manifest_hash")
    if split == "independent":
        _require(len(cases) >= 20, "manifest.independent_brief_size")
    if mode == "real":
        _ids([run.get("permissions_ref"), run.get("transport_version")], "run.operational_provenance")
        _require(isinstance(run.get("settings_hash"), str) and HASH.fullmatch(run["settings_hash"]),
                 "run.settings_hash")
    for field in ("run_id", "provider", "model", "prompt_version", "schema_version", "rubric_version"):
        _ids([run.get(field)], f"run.{field}")
    _require(isinstance(run.get("prompt_hash"), str) and HASH.fullmatch(run["prompt_hash"]), "run.prompt_hash")
    _require(isinstance(run.get("git_sha"), str) and re.fullmatch(r"[a-f0-9]{40}", run["git_sha"]), "run.git_sha")
    try:
        measured_at = datetime.fromisoformat(run.get("started_at", ""))
        _require(measured_at.utcoffset() is not None, "run.started_at")
    except (TypeError, ValueError):
        raise ValueError("Invalid or incomplete evaluation field: run.started_at") from None

    rows = run.get("results")
    _require(isinstance(rows, list) and all(isinstance(row, dict) for row in rows), "run.results")
    _require(_ids([row.get("id") for row in rows], "run.results.id") <= cases.keys(), "run.results.unknown_case")
    rows_by_id = {row["id"]: row for row in rows}
    statuses, claims, errors, cases_with_errors = Counter(), Counter(), Counter(), {}
    generation_modes = Counter()
    labels = {topic: Counter() for topic in sorted(TOPICS)}
    check_counts = {check: Counter() for check in sorted(CHECKS[suite])}
    costs, latencies = {}, []
    exact = relevance = relevance_abstentions = reviewed = dual = disagreements = 0

    for case_id, case in cases.items():
        row = rows_by_id.get(case_id)
        issue = set()
        status = "missing_result" if row is None else row.get("status")
        _require(row is None or (isinstance(status, str) and status in STATUS), "results.status")
        statuses[status] += 1
        if row is not None:
            if row.get("error_code") is not None:
                _ids([row["error_code"]], "results.error_code")
                issue.add(row["error_code"])
            latency = row.get("latency_ms")
            if latency is not None:
                _require(type(latency) is int and 0 <= latency < 2**63, "results.latency_ms")
                latencies.append(latency)
            if row.get("cost") is not None:
                cost = row["cost"]
                _require(isinstance(cost, dict) and isinstance(cost.get("amount"), str)
                         and COST.fullmatch(cost["amount"]) and isinstance(cost.get("currency"), str)
                         and re.fullmatch(r"[A-Z]{3}", cost["currency"]), "results.cost")
                amount, count = costs.get(cost["currency"], (Decimal(0), 0))
                costs[cost["currency"]] = (amount + Decimal(cost["amount"]), count + 1)
        if status != "ok":
            issue.add(status)
            _require(row is None or not row.get("reviews") and "adjudication" not in row, "results.review_of_failed_output")
        if suite == "news":
            expected = set(case["topics"])
            predicted = _ids(row.get("topics"), "results.topics") if status == "ok" else set()
            _require(predicted <= TOPICS, "results.topic_taxonomy")
            if status == "ok":
                actual_relevance = row.get("relevant")
                _require("relevant" in row and (actual_relevance is None or type(actual_relevance) is bool)
                         and (actual_relevance is True or not predicted), "results.relevant")
                if actual_relevance is None:
                    relevance_abstentions += 1
                    issue.add("relevance_abstained")
                else:
                    relevance += actual_relevance == case["relevant"]
                    if actual_relevance != case["relevant"]:
                        issue.add("relevance_mismatch")
                    if predicted == expected:
                        exact += 1
                    else:
                        issue.add("topic_mismatch")
            for topic in TOPICS:
                if topic in expected or topic in predicted:
                    labels[topic]["tp" if topic in expected & predicted else ("fp" if topic in predicted else "fn")] += 1
        if status == "ok":
            if suite == "brief" and row.get("generation_mode") is not None:
                gmode = row["generation_mode"]
                _require(gmode in ("ai", "fallback"), "results.generation_mode")
                generation_modes[gmode] += 1
            review, disagrees = _review_summary(row, suite)
            dual += len(row.get("reviews", [])) == 2
            disagreements += disagrees
            if review is None:
                issue.add("review_pending")
            else:
                reviewed += 1
                checks, judgments = review
                for check, verdict in checks.items():
                    check_counts[check][verdict] += 1
                    if verdict != "pass":
                        issue.add(f"{check}_{verdict}")
                for claim in judgments.values():
                    verdict = claim["verdict"]
                    claims[verdict] += 1
                    if verdict != "supported":
                        issue.add(f"claim_{verdict}")
        if issue:
            errors.update(issue)
            cases_with_errors[case_id] = sorted(issue)

    count = len(cases)
    tp, fp, fn = (sum(topic[key] for topic in labels.values()) for key in ("tp", "fp", "fn"))
    return {
        "run": {key: value for key, value in run.items() if key in {
            "run_id", "mode", "provider", "model", "prompt_version", "prompt_hash", "schema_version",
            "rubric_version", "git_sha", "started_at", "permissions_ref", "transport_version", "settings_hash",
        }},
        "suite": suite, "split": split, "dataset_id": manifest["dataset_id"], "manifest_hash": digest,
        "cases": count, "statuses": dict(sorted(statuses.items())), "reviewed": reviewed, "unscored": count - reviewed,
        "dual_reviews": dual, "disagreements": disagreements,
        "brief_generation_modes": dict(sorted(generation_modes.items())) if suite == "brief" else None,
        "topic_scores": {
            "per_topic": {topic: dict(counts) for topic, counts in labels.items()},
            "exact_match": _ratio(exact, count), "relevance_accuracy": _ratio(relevance, count),
            "relevance_abstentions": relevance_abstentions,
            "precision_micro": _ratio(tp, tp + fp), "recall_micro": _ratio(tp, tp + fn),
            "f1_micro": _ratio(2 * tp, 2 * tp + fp + fn),
        } if suite == "news" else None,
        "claim_verdicts": dict(sorted(claims.items())),
        "grounded_claim_rate": _ratio(claims["supported"], sum(claims.values())),
        "unsubstantiated_claim_rate": _ratio(claims["unsupported"] + claims["insufficient"], sum(claims.values())),
        "checks": {
            check: {**verdicts, "reviewed": sum(verdicts.values()), "pass_rate_all_cases": _ratio(verdicts["pass"], count)}
            for check, verdicts in check_counts.items()
        },
        "latency_ms": {"samples": len(latencies), "mean": _ratio(sum(latencies), len(latencies)),
                       "max": max(latencies, default=None)},
        "reported_cost": {currency: {"amount": str(amount), "samples": samples}
                          for currency, (amount, samples) in sorted(costs.items())},
        "error_breakdown": dict(sorted(errors.items())), "cases_with_errors": cases_with_errors,
    }


def _read_json(path):
    def unique(pairs):
        obj = dict(pairs)
        _require(len(obj) == len(pairs), "json.duplicate_key")
        return obj

    return json.loads(Path(path).read_text(encoding="utf-8"), object_pairs_hook=unique)


def summary_table(report):
    rows = [
        ("Chế độ / tập", f'{report["run"]["mode"]} / {report["split"]}'),
        ("Số ca đã có chấm / theo kế hoạch", f'{report["reviewed"]} / {report["cases"]}'),
        ("Đầu ra hợp lệ đã ghi nhận", report["statuses"].get("ok", 0)),
        ("Số ca chấm đôi / bất đồng", f'{report["dual_reviews"]} / {report["disagreements"]}'),
        ("Mệnh đề có căn cứ", report["grounded_claim_rate"]),
        ("Mệnh đề sai hoặc thiếu căn cứ", report["unsubstantiated_claim_rate"]),
    ]
    if report.get("brief_generation_modes"):
        rows.append(("Chế độ sinh bản tin (ai / fallback)",
                     f'{report["brief_generation_modes"].get("ai", 0)} / {report["brief_generation_modes"].get("fallback", 0)}'))
    if report["topic_scores"]:
        rows.extend((key, value) for key, value in report["topic_scores"].items() if key != "per_topic")
    rows.extend((key, item["pass_rate_all_cases"]) for key, item in report["checks"].items())
    lines = ["| Chỉ số | Kết quả |", "| --- | --- |"]
    lines.extend(f"| {label} | {'Chưa đo được' if value is None else value} |" for label, value in rows)
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest")
    parser.add_argument("run")
    parser.add_argument("--development-manifest")
    parser.add_argument("--format", choices=("json", "markdown"), default="json")
    args = parser.parse_args()
    try:
        development = _read_json(args.development_manifest) if args.development_manifest else None
        report = score_evaluation(_read_json(args.manifest), _read_json(args.run), development=development)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(summary_table(report) if args.format == "markdown" else json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
