"""Controlled live Gemini evaluation runner for CafeFlow Phase F6.3 (Dev & Holdout)."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import time
from collections import Counter
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

import requests

from .ai_eval_runner import BudgetExceededError, BudgetTracker, EvalBudgetPolicy, compute_settings_hash
from .llm_service import LLMConfig, parse_json_object
from .news_analysis_schema import NEWS_ANALYSIS_SCHEMA_VERSION
from .news_analysis_validator import validate_news_analysis
from .news_event_prompt import build_news_event_prompt


def _call_gemini_case(
    case: dict[str, Any],
    *,
    model: str,
    api_key: str,
    temperature: float = 0.0,
    timeout_seconds: float = 25.0,
    max_retries: int = 2,
    budget_tracker: BudgetTracker | None = None,
) -> dict[str, Any]:
    if not case.get("eligible_for_gemini"):
        return {
            "id": case["id"],
            "status": "blocked_rights",
            "http_status": None,
            "latency_ms": 0,
            "usage_metadata": None,
            "parsed": None,
            "validation_ok": False,
            "error_code": "blocked_rights",
            "error_path": None,
            "semantic_review": [],
        }

    prompt = build_news_event_prompt(
        article_id=case["id"],
        title=case["title"],
        excerpt=case["content_excerpt"],
        approved_for_external_processing=True,
    )
    msgs = prompt.messages
    cfg = LLMConfig(
        provider="gemini",
        model=model,
        api_key=api_key,
        timeout_seconds=timeout_seconds,
        max_retries=max_retries,
    )
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{cfg.model}:generateContent"
    payload = {
        "contents": [{"role": "user", "parts": [{"text": m.content}]} for m in msgs if m.role != "system"],
        "systemInstruction": {"parts": [{"text": m.content} for m in msgs if m.role == "system"]},
        "generationConfig": {"responseMimeType": "application/json", "temperature": temperature},
    }
    headers = {"Content-Type": "application/json", "x-goog-api-key": cfg.api_key}

    last_err = None
    last_status = None
    t0 = time.monotonic()
    for attempt in range(max_retries + 1):
        try:
            if budget_tracker is not None:
                budget_tracker.before_request()
            try:
                resp = requests.post(url, headers=headers, json=payload, timeout=timeout_seconds)
            finally:
                if budget_tracker is not None:
                    budget_tracker.after_request(None)
            last_status = resp.status_code
            if resp.status_code in (429, 500, 502, 503, 504) and attempt < max_retries:
                time.sleep(5.0 * (2**attempt))
                continue
            resp.raise_for_status()
            body = resp.json()
            raw_text = body["candidates"][0]["content"]["parts"][0]["text"]
            parsed = parse_json_object(raw_text)
            val = validate_news_analysis(
                parsed,
                article_id=case["id"],
                title=case["title"],
                excerpt=case["content_excerpt"],
            )
            return {
                "id": case["id"],
                "prompt_version": prompt.version,
                "prompt_hash": prompt.prompt_hash,
                "status": "ok" if val.error is None else "invalid_output",
                "http_status": resp.status_code,
                "latency_ms": int((time.monotonic() - t0) * 1000),
                "usage_metadata": body.get("usageMetadata"),
                "parsed": parsed,
                "validation_ok": val.error is None,
                "error_code": val.error.code if val.error else None,
                "error_path": val.error.path if val.error else None,
                "semantic_review": list(val.semantic_review),
            }
        except BudgetExceededError:
            raise
        except Exception as exc:
            last_err = f"{type(exc).__name__}"
            if attempt < max_retries:
                time.sleep(3.0 * (2**attempt))
                continue
    return {
        "id": case["id"],
        "prompt_version": prompt.version,
        "prompt_hash": prompt.prompt_hash,
        "status": "provider_error",
        "http_status": last_status,
        "latency_ms": int((time.monotonic() - t0) * 1000),
        "usage_metadata": None,
        "parsed": None,
        "validation_ok": False,
        "error_code": last_err or "provider_error",
        "error_path": None,
        "semantic_review": [],
    }


def compute_split_metrics(cases: list[dict[str, Any]], results_by_id: dict[str, dict[str, Any]]) -> dict[str, Any]:
    total = len(cases)
    blocked = sum(1 for c in cases if not c.get("eligible_for_gemini"))
    eligible = total - blocked
    ok_results = [results_by_id[c["id"]] for c in cases if c.get("eligible_for_gemini") and results_by_id.get(c["id"], {}).get("http_status") == 200]
    schema_valid = sum(1 for r in ok_results if r.get("validation_ok"))
    errors = sum(1 for c in cases if c.get("eligible_for_gemini") and results_by_id.get(c["id"], {}).get("status") not in ("ok",))

    # Binary metrics ONLY on resolved reference labels (TRUE / FALSE); UNCERTAIN never coerced or dropped
    tp = fp = tn = fn = 0
    uncertain_preds: Counter[str] = Counter()
    topic_exact = 0
    topic_eligible = 0
    latencies = []
    prompt_tokens = 0
    output_tokens = 0
    total_tokens = 0

    for c in cases:
        r = results_by_id.get(c["id"])
        if not r or not c.get("eligible_for_gemini"):
            continue
        if r.get("latency_ms"):
            latencies.append(r["latency_ms"])
        u = r.get("usage_metadata") or {}
        prompt_tokens += int(u.get("promptTokenCount") or 0)
        output_tokens += int(u.get("candidatesTokenCount") or 0)
        total_tokens += int(u.get("totalTokenCount") or 0)

        parsed = r.get("parsed") or {}
        pred_rel = parsed.get("relevant")
        ref_rel = c.get("reference_relevant")

        if ref_rel in ("TRUE", "FALSE"):
            gold_bool = ref_rel == "TRUE"
            if pred_rel is True and gold_bool:
                tp += 1
            elif pred_rel is True and not gold_bool:
                fp += 1
            elif pred_rel is False and not gold_bool:
                tn += 1
            else:
                fn += 1
            if gold_bool:
                topic_eligible += 1
                if set(parsed.get("topics") or []) == set(c.get("topics") or []):
                    topic_exact += 1
        elif ref_rel == "UNCERTAIN":
            uncertain_preds[str(pred_rel)] += 1

    resolved_n = tp + fp + tn + fn
    accuracy = round((tp + tn) / resolved_n, 4) if resolved_n else None
    precision = round(tp / (tp + fp), 4) if (tp + fp) else None
    recall = round(tp / (tp + fn), 4) if (tp + fn) else None
    f1 = round(2 * precision * recall / (precision + recall), 4) if (precision and recall) else None

    return {
        "split_total": total,
        "eligible_count": eligible,
        "blocked_count": blocked,
        "api_succeeded_count": len(ok_results),
        "schema_valid_count": schema_valid,
        "error_count": errors,
        "resolved_binary_denominator": resolved_n,
        "confusion_matrix": {"tp": tp, "fp": fp, "tn": tn, "fn": fn},
        "accuracy_on_resolved": accuracy,
        "precision_on_resolved": precision,
        "recall_on_resolved": recall,
        "f1_on_resolved": f1,
        "true_topics_exact_match": {"matched": topic_exact, "denominator": topic_eligible},
        "uncertain_reference_count": sum(uncertain_preds.values()),
        "uncertain_model_predictions": dict(uncertain_preds),
        "tokens": {"prompt": prompt_tokens, "output": output_tokens, "total": total_tokens},
        "latency_ms": {
            "avg": round(sum(latencies) / len(latencies), 1) if latencies else None,
            "min": min(latencies) if latencies else None,
            "max": max(latencies) if latencies else None,
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--model", default="gemini-3.5-flash-lite")
    parser.add_argument("--temperature", type=float, default=0.0)
    parser.add_argument("--sleep-seconds", type=float, default=2.0)
    parser.add_argument("--reuse", action="append", default=[])
    parser.add_argument("--max-cases", type=int, required=True)
    parser.add_argument("--max-requests", type=int, required=True)
    parser.add_argument("--max-cost-usd", default=None)
    parser.add_argument("--allow-unknown-cost", action="store_true", default=False)
    args = parser.parse_args(argv)

    max_cost_amount: Decimal | None = None
    if args.max_cost_usd is not None:
        try:
            max_cost_amount = Decimal(str(args.max_cost_usd))
        except InvalidOperation as exc:
            raise SystemExit(f"Invalid --max-cost-usd: {args.max_cost_usd}") from exc

    policy = EvalBudgetPolicy(
        max_cases=args.max_cases,
        max_requests=args.max_requests,
        max_cost_amount=max_cost_amount,
        cost_currency="USD",
        allow_unknown_cost=args.allow_unknown_cost,
    )
    tracker = BudgetTracker(policy)

    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise SystemExit("GEMINI_API_KEY is required")
    manifest_bytes = Path(args.manifest).read_bytes()
    manifest = json.loads(manifest_bytes.decode("utf-8"))
    cases = manifest["cases"]

    results_by_id: dict[str, dict[str, Any]] = {}
    for reuse_path in args.reuse:
        p = Path(reuse_path)
        if p.exists():
            obj = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(obj, dict) and "id" in obj:
                results_by_id[obj["id"]] = obj
            elif isinstance(obj, dict) and "results" in obj:
                for item in obj["results"]:
                    results_by_id[item["id"]] = item

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    ordered_results: list[dict[str, Any]] = []
    api_calls = 0

    for idx, case in enumerate(cases):
        cid = case["id"]
        if cid in results_by_id and results_by_id[cid].get("status") == "ok":
            ordered_results.append(results_by_id[cid])
            continue
        if case.get("eligible_for_gemini"):
            reason = tracker.check_before_case()
            if reason is not None:
                res = {
                    "id": cid,
                    "status": "budget_blocked",
                    "http_status": None,
                    "latency_ms": 0,
                    "usage_metadata": None,
                    "parsed": None,
                    "validation_ok": False,
                    "error_code": reason,
                    "error_path": None,
                    "semantic_review": [],
                }
                results_by_id[cid] = res
                ordered_results.append(res)
                continue
            tracker.cases_used += 1
        try:
            res = _call_gemini_case(
                case,
                model=args.model,
                api_key=api_key,
                temperature=args.temperature,
                budget_tracker=tracker,
            )
        except BudgetExceededError as exc:
            res = {
                "id": cid,
                "status": "budget_blocked",
                "http_status": None,
                "latency_ms": 0,
                "usage_metadata": None,
                "parsed": None,
                "validation_ok": False,
                "error_code": str(exc),
                "error_path": None,
                "semantic_review": [],
            }
        if case.get("eligible_for_gemini") and res.get("status") != "budget_blocked":
            api_calls += 1
        results_by_id[cid] = res
        ordered_results.append(res)
        if case.get("eligible_for_gemini") and res.get("status") != "budget_blocked" and idx < len(cases) - 1:
            time.sleep(args.sleep_seconds)

    sample_prompt = build_news_event_prompt(article_id="SAMPLE", title="Title", excerpt="Excerpt", approved_for_external_processing=True)
    settings_obj = {
        "provider": "gemini",
        "model": args.model,
        "temperature": args.temperature,
        "schema_version": NEWS_ANALYSIS_SCHEMA_VERSION,
        "prompt_version": sample_prompt.version,
        "prompt_hash": sample_prompt.prompt_hash,
        "manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest(),
        "split": manifest["split"],
    }
    metrics = compute_split_metrics(cases, results_by_id)
    report = {
        "split": manifest["split"],
        "label_provenance": manifest.get("label_provenance"),
        "settings": settings_obj,
        "settings_hash": compute_settings_hash(settings_obj),
        "api_calls_dispatched": api_calls,
        "metrics": metrics,
        "results": ordered_results,
    }
    out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"split": manifest["split"], "settings_hash": report["settings_hash"], "api_calls_dispatched": api_calls, "metrics": metrics}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
