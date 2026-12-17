"""Unit tests for ai_eval_runner, CF-009G split/budget guard, and CF-010E 20-scenario fixture evaluation."""

from decimal import Decimal
import json
from unittest import TestCase

from .ai_eval_runner import BudgetTracker, EvalBudgetPolicy, compute_settings_hash, run_evaluation_cases
from .ai_evaluation import CHECKS, PROTOCOL, manifest_hash, score_evaluation, summary_table, verify_news_splits
from .brief_generation import BriefOutputError, SCHEMA_VERSION as BRIEF_SCHEMA_VERSION, brief_prompt, generate_brief, validate_brief_output
from .llm_service import LLMConfig, LLMError, LLMErrorCode


def _review(suite: str, reviewer: str = "r1", checks: dict[str, str] | None = None, verdict: str = "supported") -> dict:
    base_checks = dict.fromkeys(CHECKS[suite], "pass")
    if checks:
        base_checks.update(checks)
    return {
        "reviewer": reviewer,
        "checks": base_checks,
        "claims": {"c1": {"verdict": verdict, "evidence_ids": ["ev-1"]}},
    }


class EvalRunnerTests(TestCase):
    def test_settings_hash_strips_secrets_and_is_deterministic(self):
        h1 = compute_settings_hash({
            "provider": "openai",
            "model": "gpt-4.1-mini",
            "api_key": "sk-secret-1",
            "CAFEFLOW_LLM_TOKEN": "tok-1",
            "timeout_seconds": 10,
            "nested": {"password": "p1", "api_secret": "s1"},
        })
        h2 = compute_settings_hash({
            "timeout_seconds": 10,
            "model": "gpt-4.1-mini",
            "provider": "openai",
            "api_key": "sk-different-2",
            "nested": {"password": "pw", "api_secret": "sec"},
        })
        self.assertEqual(h1, h2)
        self.assertEqual(len(h1), 64)

    def test_budget_guard_blocks_remaining_cases_without_calling_executor(self):
        manifest = {
            "protocol": PROTOCOL,
            "suite": "news",
            "split": "development",
            "dataset_id": "synthetic-dev-budget",
            "cases": [
                {"id": f"n{i}", "event_group": f"g{i}", "relevant": True, "topics": ["exports"]}
                for i in range(1, 5)
            ],
        }
        called = []

        def fake_exec(case):
            called.append(case["id"])
            return {
                "status": "ok",
                "relevant": True,
                "topics": ["exports"],
                "requests": 1,
                "cost": {"amount": "0.06", "currency": "USD"},
                "evidence_ids": ["ev-1"],
                "reviews": [_review("news")],
            }

        run = run_evaluation_cases(
            manifest,
            executor=fake_exec,
            budget=EvalBudgetPolicy(max_cases=4, max_requests=4, max_cost_amount=Decimal("0.10"), cost_currency="USD"),
            mode="mock",
            run_id="budget-run-1",
            git_sha="a" * 40,
            provider="mock",
            model="mock-v1",
            prompt_version="news-event-v1",
            prompt_hash="b" * 64,
            schema_version="1.0.0",
            rubric_version="draft-v1",
        )
        # 2 calls spend 0.12 >= 0.10, so cases 3 and 4 must be blocked before calling executor
        self.assertEqual(called, ["n1", "n2"])
        self.assertEqual([r["status"] for r in run["results"]], ["ok", "ok", "policy_blocked", "policy_blocked"])
        report = score_evaluation(manifest, run)
        self.assertEqual(report["statuses"]["policy_blocked"], 2)
        self.assertEqual(report["reported_cost"]["USD"], {"amount": "0.12", "samples": 2})

    def test_cf009g_20_dev_and_40_holdout_split_validation_and_mock_scoring(self):
        dev = {
            "protocol": PROTOCOL,
            "suite": "news",
            "split": "development",
            "dataset_id": "synthetic-r10-dev-20",
            "cases": [
                {"id": f"dev-{i:02d}", "event_group": f"g-dev-{i:02d}", "relevant": i % 2 == 1, "topics": ["exports"] if i % 2 == 1 else []}
                for i in range(1, 21)
            ],
        }
        holdout = {
            "protocol": PROTOCOL,
            "suite": "news",
            "split": "holdout",
            "dataset_id": "synthetic-r10-holdout-40",
            "cases": [
                {"id": f"hold-{i:02d}", "event_group": f"g-hold-{i:02d}", "relevant": True, "topics": ["policy"]}
                for i in range(1, 41)
            ],
        }
        hashes = verify_news_splits(dev, holdout)
        self.assertIn("development", hashes)
        self.assertIn("holdout", hashes)

        def dev_exec(case):
            return {
                "status": "ok",
                "relevant": case["relevant"],
                "topics": case["topics"],
                "requests": 1,
                "evidence_ids": ["ev-1"],
                "reviews": [_review("news")],
            }

        run = run_evaluation_cases(
            dev,
            executor=dev_exec,
            budget=EvalBudgetPolicy(max_cases=20, max_requests=20),
            mode="mock",
            run_id="dev-20-mock",
            git_sha="c" * 40,
            provider="mock",
            model="mock-v1",
            prompt_version="news-event-v1",
            prompt_hash="d" * 64,
            schema_version="1.0.0",
            rubric_version="draft-v1",
        )
        report = score_evaluation(dev, run)
        self.assertEqual(report["cases"], 20)
        self.assertEqual(report["topic_scores"]["exact_match"], 1.0)
        self.assertEqual(report["grounded_claim_rate"], 1.0)

        with self.assertRaisesRegex(ValueError, "holdout and independent splits require mode='real'"):
            run_evaluation_cases(
                holdout,
                executor=dev_exec,
                budget=EvalBudgetPolicy(max_cases=40, max_requests=40),
                mode="mock",
                run_id="holdout-mock-blocked",
                git_sha="c" * 40,
                provider="mock",
                model="mock-v1",
                prompt_version="news-event-v1",
                prompt_hash="d" * 64,
                schema_version="1.0.0",
                rubric_version="draft-v1",
            )

    def test_cf010e_20_scenario_brief_fixture_matrix_and_fallback_separation(self):
        scenarios = [
            "price_up",
            "price_down",
            "price_flat",
            "missing_price",
            "stale_price",
            "stale_news",
            "collector_failure",
            "missing_fx",
            "stale_fx",
            "duplicate_news_event",
            "conflicting_news_impacts",
            "market_alerts_with_plan",
            "scoped_budget_alert_excluded",
            "invalid_evidence_id",
            "invalid_evidence_number",
            "llm_timeout",
            "llm_rate_limit",
            "llm_invalid_schema",
            "backend_fallback_after_error",
            "insufficient_evidence_abstention",
        ]
        manifest = {
            "protocol": PROTOCOL,
            "suite": "brief",
            "split": "fixture",
            "dataset_id": "synthetic-cf010e-20-scenarios",
            "cases": [{"id": f"b-{i:02d}", "scenario": name} for i, name in enumerate(scenarios, start=1)],
        }

        def brief_exec(case):
            sc = case["scenario"]
            if sc == "llm_timeout":
                raise LLMError(LLMErrorCode.TIMEOUT)
            if sc == "llm_rate_limit":
                raise LLMError(LLMErrorCode.RATE_LIMIT)
            if sc == "llm_invalid_schema":
                raise LLMError(LLMErrorCode.INVALID_RESPONSE)
            if sc == "invalid_evidence_id":
                return {"status": "invalid_output", "error_code": "invalid_evidence_id", "requests": 1}
            if sc == "invalid_evidence_number":
                return {"status": "invalid_output", "error_code": "number_mismatch", "requests": 1}
            if sc == "backend_fallback_after_error":
                return {
                    "status": "ok",
                    "generation_mode": "fallback",
                    "requests": 1,
                    "evidence_ids": ["ev-1"],
                    "reviews": [_review("brief")],
                }
            if sc == "insufficient_evidence_abstention":
                return {
                    "status": "ok",
                    "generation_mode": "fallback",
                    "requests": 0,
                    "evidence_ids": ["ev-1"],
                    "reviews": [_review("brief", verdict="insufficient")],
                }
            return {
                "status": "ok",
                "generation_mode": "ai",
                "requests": 1,
                "cost": {"amount": "0.005", "currency": "USD"},
                "evidence_ids": ["ev-1"],
                "reviews": [_review("brief")],
            }

        run = run_evaluation_cases(
            manifest,
            executor=brief_exec,
            budget=EvalBudgetPolicy(max_cases=20, max_requests=25, max_cost_amount=Decimal("1.00")),
            mode="fixture",
            run_id="cf010e-fixture-20",
            git_sha="e" * 40,
            provider="fixture",
            model="fixture-model",
            prompt_version="brief-v1",
            prompt_hash="f" * 64,
            schema_version="1.0.0",
            rubric_version="draft-v1",
        )
        report = score_evaluation(manifest, run)
        self.assertEqual(report["cases"], 20)
        self.assertEqual(report["statuses"], {
            "invalid_output": 3,
            "ok": 15,
            "rate_limit": 1,
            "timeout": 1,
        })
        self.assertEqual(report["brief_generation_modes"], {"ai": 13, "fallback": 2})
        self.assertIn("Chế độ sinh bản tin (ai / fallback) | 13 / 2", summary_table(report))

    def test_per_request_budget_tracker_blocks_mid_case_retry_and_rejects_bad_cost(self):
        manifest = {
            "protocol": PROTOCOL,
            "suite": "news",
            "split": "development",
            "dataset_id": "synthetic-retry-budget",
            "cases": [{"id": "n1", "event_group": "g1", "relevant": True, "topics": ["exports"]}],
        }
        attempts = []

        def retrying_exec(_case, tracker: BudgetTracker):
            for _ in range(3):
                tracker.before_request()
                attempts.append("call")
                tracker.after_request({"amount": "0.05", "currency": "USD"})
            return {"status": "ok", "relevant": True, "topics": []}

        run = run_evaluation_cases(
            manifest,
            executor=retrying_exec,
            budget=EvalBudgetPolicy(max_cases=1, max_requests=2, max_cost_amount=Decimal("0.20")),
            mode="mock",
            run_id="retry-cap",
            git_sha="a" * 40,
            provider="mock",
            model="mock-v1",
            prompt_version="news-event-v1",
            prompt_hash="b" * 64,
            schema_version="1.0.0",
            rubric_version="draft-v1",
        )
        self.assertEqual(len(attempts), 2)
        self.assertEqual(run["results"][0]["status"], "policy_blocked")
        self.assertEqual(run["results"][0]["error_code"], "max_requests_exceeded")

        with self.assertRaisesRegex(ValueError, "outcome.cost.amount"):
            run_evaluation_cases(
                manifest,
                executor=lambda _c: {"status": "ok", "relevant": True, "topics": [], "cost": {"amount": "-1.00", "currency": "USD"}},
                budget=EvalBudgetPolicy(max_cases=1, max_requests=1),
                mode="mock",
                run_id="bad-cost",
                git_sha="a" * 40,
                provider="mock",
                model="mock-v1",
                prompt_version="news-event-v1",
                prompt_hash="b" * 64,
                schema_version="1.0.0",
                rubric_version="draft-v1",
            )

    def test_brief_validator_and_fallback_behavior_with_real_brief_generation(self):
        snapshot = {
            "period": {"kind": "daily", "label": "2026-12-14"},
            "evidence": [{"id": "obs-1", "kind": "price"}],
            "metrics": [{"id": "m-ico", "value": "145.35", "unit": "usd_cent_per_lb"}],
            "findings": [{"id": "find-1", "kind": "fact", "evidence_ids": ["obs-1"], "metric_ids": ["m-ico"]}],
            "notices": [{"code": "stale_fx"}],
        }
        _, allowed = brief_prompt(snapshot)
        with self.assertRaises(BriefOutputError):
            validate_brief_output(
                {"schema_version": BRIEF_SCHEMA_VERSION, "findings": [{"finding_id": "f1", "evidence_ids": ["e999"], "metric_ids": ["m1"]}]},
                allowed,
            )

        class _TimeoutTransport:
            provider = "mock"

            def complete(self, _cfg, _msgs):
                raise LLMError(LLMErrorCode.TIMEOUT)

        cfg = LLMConfig(provider="mock", model="mock-v1", api_key="not-a-real-key", timeout_seconds=5.0, max_retries=0)
        res = generate_brief(snapshot, config=cfg, transport=_TimeoutTransport(), approved_for_external_processing=True)
        self.assertEqual(res["generation"]["mode"], "backend")
        self.assertEqual(res["generation"]["error_code"], "timeout")
        self.assertEqual(len(res["findings"]), 1)
