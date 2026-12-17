"""Offline/controlled evaluation runner, budget guard, and run.json exporter for R10 (CF-009G) and R12 (CF-010E)."""

from __future__ import annotations

import hashlib
import inspect
import json
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Any

from .ai_evaluation import COST, IDENTIFIER, PROTOCOL, manifest_hash
from .llm_service import LLMError, LLMErrorCode

_SECRET_KEY_PARTS = ("secret", "api_key", "apikey", "token", "password", "credential", "authorization")


class BudgetExceededError(Exception):
    """Raised when an evaluation run would exceed its configured budget cap."""

    def __init__(self, reason: str):
        self.reason = reason
        super().__init__(reason)


def _strip_secrets(value: Any) -> Any:
    if isinstance(value, Mapping):
        cleaned = {}
        for key, item in sorted(value.items(), key=lambda pair: str(pair[0])):
            key_str = str(key)
            lowered = key_str.lower()
            if any(part in lowered for part in _SECRET_KEY_PARTS):
                continue
            cleaned[key_str] = _strip_secrets(item)
        return cleaned
    if isinstance(value, (list, tuple)):
        return [_strip_secrets(item) for item in value]
    if isinstance(value, Decimal):
        return str(value)
    return value


def compute_settings_hash(settings: Mapping[str, Any]) -> str:
    """Return deterministic SHA-256 hex digest after stripping secret fields."""
    sanitized = _strip_secrets(settings)
    canonical = json.dumps(sanitized, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class EvalBudgetPolicy:
    """Hard caps enforced before every evaluation call."""

    max_cases: int
    max_requests: int
    max_cost_amount: Decimal | None = None
    cost_currency: str = "USD"
    allow_unknown_cost: bool = True

    def __post_init__(self) -> None:
        if type(self.max_cases) is not int or self.max_cases < 1:
            raise ValueError("max_cases must be a positive integer")
        if type(self.max_requests) is not int or self.max_requests < 1:
            raise ValueError("max_requests must be a positive integer")
        if self.max_cost_amount is not None:
            if not isinstance(self.max_cost_amount, Decimal) or not self.max_cost_amount.is_finite() or self.max_cost_amount < 0:
                raise ValueError("max_cost_amount must be a finite non-negative Decimal")
        if not isinstance(self.cost_currency, str) or len(self.cost_currency) != 3 or not self.cost_currency.isupper():
            raise ValueError("cost_currency must be a 3-letter uppercase ISO code")


def _map_llm_error_to_status(code: LLMErrorCode) -> tuple[str, str]:
    if code == LLMErrorCode.TIMEOUT:
        return "timeout", code.value
    if code == LLMErrorCode.RATE_LIMIT:
        return "rate_limit", code.value
    if code == LLMErrorCode.INVALID_RESPONSE:
        return "invalid_output", code.value
    if code == LLMErrorCode.CONFIGURATION:
        return "policy_blocked", code.value
    return "provider_error", code.value


def _validate_cost(cost: Mapping[str, Any], expected_currency: str) -> Decimal:
    if not isinstance(cost, Mapping):
        raise ValueError("outcome.cost must be a mapping")
    amount_raw = str(cost.get("amount", ""))
    currency = cost.get("currency")
    if not COST.fullmatch(amount_raw):
        raise ValueError("outcome.cost.amount must be a finite non-negative decimal string")
    if not isinstance(currency, str) or len(currency) != 3 or not currency.isupper():
        raise ValueError("outcome.cost.currency must be a 3-letter uppercase ISO code")
    try:
        amount = Decimal(amount_raw)
    except InvalidOperation:
        raise ValueError("outcome.cost.amount is invalid") from None
    return amount if currency == expected_currency else Decimal("0")


class BudgetTracker:
    """Per-request budget guard passed to multi-request or retrying executors."""

    def __init__(self, policy: EvalBudgetPolicy) -> None:
        self.policy = policy
        self.cases_used = 0
        self.requests_used = 0
        self.cost_spent = Decimal("0")
        self.unknown_cost_seen = False

    def check_before_case(self) -> str | None:
        return _check_budget(
            self.policy,
            cases_used=self.cases_used,
            requests_used=self.requests_used,
            cost_spent=self.cost_spent,
            unknown_cost_seen=self.unknown_cost_seen,
        )

    def before_request(self) -> None:
        if self.requests_used >= self.policy.max_requests:
            raise BudgetExceededError("max_requests_exceeded")
        if self.policy.max_cost_amount is not None:
            if self.cost_spent >= self.policy.max_cost_amount:
                raise BudgetExceededError("max_cost_exceeded")
            if not self.policy.allow_unknown_cost and self.unknown_cost_seen:
                raise BudgetExceededError("unknown_cost_blocked")

    def after_request(self, cost: Mapping[str, Any] | None = None) -> None:
        self.requests_used += 1
        if cost is not None:
            self.cost_spent += _validate_cost(cost, self.policy.cost_currency)
        else:
            self.unknown_cost_seen = True


def _check_budget(
    policy: EvalBudgetPolicy,
    *,
    cases_used: int,
    requests_used: int,
    cost_spent: Decimal,
    unknown_cost_seen: bool,
) -> str | None:
    if cases_used >= policy.max_cases:
        return "max_cases_exceeded"
    if requests_used >= policy.max_requests:
        return "max_requests_exceeded"
    if policy.max_cost_amount is not None:
        if cost_spent >= policy.max_cost_amount:
            return "max_cost_exceeded"
        if not policy.allow_unknown_cost and unknown_cost_seen:
            return "unknown_cost_blocked"
    return None


def run_evaluation_cases(
    manifest: Mapping[str, Any],
    *,
    executor: Callable[[Mapping[str, Any]], Mapping[str, Any]],
    budget: EvalBudgetPolicy,
    mode: str,
    run_id: str,
    git_sha: str,
    provider: str,
    model: str,
    prompt_version: str,
    prompt_hash: str,
    schema_version: str,
    rubric_version: str,
    permissions_ref: str | None = None,
    transport_version: str | None = None,
    settings: Mapping[str, Any] | None = None,
    development_manifest_hash: str | None = None,
    started_at: datetime | None = None,
) -> dict[str, Any]:
    """Execute evaluation cases under strict budget caps and export a cafeflow-eval-v1 run payload."""
    suite = manifest.get("suite")
    split = manifest.get("split")
    if suite not in ("news", "brief"):
        raise ValueError("manifest.suite must be 'news' or 'brief'")
    if mode not in ("fixture", "mock", "real"):
        raise ValueError("mode must be 'fixture', 'mock', or 'real'")
    if split in ("holdout", "independent") and mode != "real":
        raise ValueError("holdout and independent splits require mode='real'")
    if split == "fixture" and mode == "real":
        raise ValueError("fixture split cannot use mode='real'")

    cases: Sequence[Mapping[str, Any]] = manifest.get("cases", ())
    if not cases:
        raise ValueError("manifest.cases must not be empty")

    tracker = BudgetTracker(budget)
    accepts_tracker = len(inspect.signature(executor).parameters) >= 2
    results: list[dict[str, Any]] = []

    for case in cases:
        case_id = case["id"]
        block_reason = tracker.check_before_case()
        if block_reason is not None:
            results.append(
                {
                    "id": case_id,
                    "status": "policy_blocked",
                    "error_code": block_reason,
                }
            )
            continue

        tracker.cases_used += 1
        req_before = tracker.requests_used
        t0 = time.monotonic()
        try:
            outcome = executor(case, tracker) if accepts_tracker else executor(case)
        except BudgetExceededError as exc:
            elapsed_ms = int((time.monotonic() - t0) * 1000)
            results.append(
                {
                    "id": case_id,
                    "status": "policy_blocked",
                    "error_code": exc.reason,
                    "latency_ms": elapsed_ms,
                }
            )
            continue
        except LLMError as exc:
            elapsed_ms = int((time.monotonic() - t0) * 1000)
            if tracker.requests_used == req_before:
                tracker.requests_used += 1
                tracker.unknown_cost_seen = True
            status, error_code = _map_llm_error_to_status(exc.code)
            results.append(
                {
                    "id": case_id,
                    "status": status,
                    "error_code": error_code,
                    "latency_ms": elapsed_ms,
                }
            )
            continue
        except TimeoutError:
            elapsed_ms = int((time.monotonic() - t0) * 1000)
            if tracker.requests_used == req_before:
                tracker.requests_used += 1
                tracker.unknown_cost_seen = True
            results.append(
                {
                    "id": case_id,
                    "status": "timeout",
                    "error_code": "timeout",
                    "latency_ms": elapsed_ms,
                }
            )
            continue

        elapsed_ms = int((time.monotonic() - t0) * 1000)
        if tracker.requests_used == req_before:
            req_count = outcome.get("requests", 1)
            if type(req_count) is not int or req_count < 0:
                raise ValueError("outcome.requests must be a non-negative int")
            tracker.requests_used += req_count
            cost = outcome.get("cost")
            if cost is not None:
                tracker.cost_spent += _validate_cost(cost, budget.cost_currency)
            elif req_count > 0:
                tracker.unknown_cost_seen = True
        else:
            cost = outcome.get("cost")
            if cost is not None:
                _validate_cost(cost, budget.cost_currency)

        error_code_out = outcome.get("error_code")
        if error_code_out is not None:
            if not isinstance(error_code_out, str) or not IDENTIFIER.fullmatch(error_code_out):
                raise ValueError("outcome.error_code must be a safe identifier")

        row: dict[str, Any] = {
            "id": case_id,
            "status": outcome.get("status", "ok"),
            "latency_ms": outcome.get("latency_ms", elapsed_ms),
        }
        if error_code_out is not None:
            row["error_code"] = error_code_out
        if cost is not None:
            row["cost"] = {"amount": str(cost["amount"]), "currency": cost["currency"]}
        if outcome.get("evidence_ids") is not None:
            row["evidence_ids"] = list(outcome["evidence_ids"])
        if suite == "news" and row["status"] == "ok":
            row["relevant"] = outcome.get("relevant")
            row["topics"] = list(outcome.get("topics", ()))
        if suite == "brief" and row["status"] == "ok" and outcome.get("generation_mode") is not None:
            row["generation_mode"] = outcome["generation_mode"]
        if outcome.get("reviews") is not None:
            row["reviews"] = list(outcome["reviews"])
        results.append(row)

    ts = (started_at or datetime.now(timezone.utc)).isoformat()
    payload: dict[str, Any] = {
        "protocol": PROTOCOL,
        "manifest_hash": manifest_hash(manifest),
        "mode": mode,
        "run_id": run_id,
        "git_sha": git_sha,
        "provider": provider,
        "model": model,
        "prompt_version": prompt_version,
        "prompt_hash": prompt_hash,
        "schema_version": schema_version,
        "rubric_version": rubric_version,
        "started_at": ts,
        "results": results,
    }
    if development_manifest_hash is not None:
        payload["development_manifest_hash"] = development_manifest_hash
    if mode == "real":
        if not permissions_ref or not transport_version or settings is None:
            raise ValueError("mode='real' requires permissions_ref, transport_version, and settings")
        payload["permissions_ref"] = permissions_ref
        payload["transport_version"] = transport_version
        payload["settings_hash"] = compute_settings_hash(settings)
    elif settings is not None:
        payload["settings_hash"] = compute_settings_hash(settings)
    return payload
