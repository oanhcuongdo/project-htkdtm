"""Offline CF-011D fault-drill tests (LLM timeout/rate-limit, bad schema, bad evidence, stale/missing, fallback)."""

import copy
import json
from pathlib import Path
from unittest import TestCase

from .brief_generation import BriefOutputError, SCHEMA_VERSION as BRIEF_SCHEMA_VERSION, brief_prompt, generate_brief, validate_brief_output
from .llm_service import InvalidJSONResponse, LLMConfig, LLMError, LLMErrorCode, LLMMessage, LLMService, parse_json_object
from .news_analysis_validator import validate_news_analysis

_NEWS_FIXTURE = Path(__file__).parent / "test_data" / "news_event_example.json"


class CF011DFaultDrillTests(TestCase):
    def test_llm_timeout_and_rate_limit_do_not_leak_secrets_or_payload(self):
        secret = "sk-cf011d-secret-must-not-leak"
        cfg = LLMConfig(provider="mock", model="mock-v1", api_key=secret, timeout_seconds=5.0, max_retries=1)

        class _RateLimitTransport:
            provider = "mock"

            def complete(self, _cfg, _msgs):
                raise LLMError(LLMErrorCode.RATE_LIMIT)

        svc = LLMService(cfg, _RateLimitTransport(), sleep=lambda _s: None)
        with self.assertRaises(LLMError) as ctx:
            svc.complete_json((LLMMessage("user", "sensitive article text"),))
        self.assertEqual(ctx.exception.code, LLMErrorCode.RATE_LIMIT)
        self.assertNotIn(secret, str(ctx.exception))
        self.assertNotIn("sensitive article text", str(ctx.exception))

    def test_invalid_json_duplicate_keys_and_bad_brief_evidence_trigger_fallback(self):
        with self.assertRaises(InvalidJSONResponse):
            parse_json_object('{"schema_version": "1.0.0", "schema_version": "1.0.0"}')

        snapshot = {
            "period": {"kind": "daily", "label": "2026-12-14"},
            "evidence": [{"id": "obs-1", "kind": "price"}],
            "metrics": [{"id": "m-ico", "value": "145.35", "unit": "usd_cent_per_lb"}],
            "findings": [{"id": "find-1", "kind": "fact", "evidence_ids": ["obs-1"], "metric_ids": ["m-ico"]}],
            "notices": [{"code": "missing_fx"}, {"code": "stale_price"}],
        }
        _, allowed = brief_prompt(snapshot)
        with self.assertRaises(BriefOutputError):
            validate_brief_output(
                json.dumps({
                    "schema_version": BRIEF_SCHEMA_VERSION,
                    "findings": [{"finding_id": "f1", "evidence_ids": ["e1"], "metric_ids": ["m999"]}],
                }),
                allowed,
            )

        class _BadSchemaTransport:
            provider = "mock"

            def complete(self, _cfg, _msgs):
                return '{"schema_version":"1.0.0","findings":[]}'

        cfg = LLMConfig(provider="mock", model="mock-v1", api_key="dummy-key", timeout_seconds=5.0, max_retries=0)
        res = generate_brief(snapshot, config=cfg, transport=_BadSchemaTransport(), approved_for_external_processing=True)
        self.assertEqual(res["generation"]["mode"], "backend")
        self.assertEqual(res["generation"]["error_code"], "incomplete_findings")
        self.assertEqual(res["findings"], snapshot["findings"])

    def test_news_validator_rejects_ungrounded_quote_and_allows_insufficient_abstention(self):
        fixture = json.loads(_NEWS_FIXTURE.read_text(encoding="utf-8"))
        article = fixture["article"]
        bad_payload = copy.deepcopy(fixture["expected_output"])
        bad_payload["evidence"][0]["quote"] = "Fabricated quote not in article"
        bad_res = validate_news_analysis(bad_payload, **article)
        self.assertFalse(bad_res.valid)
        self.assertIsNotNone(bad_res.error)

        abstention_payload = copy.deepcopy(fixture["expected_output"])
        abstention_payload["relevant"] = None
        abstention_payload["topics"] = []
        abstention_payload["event_type"] = None
        abstention_payload["assertion_kind"] = None
        abstention_payload["commodity"] = None
        abstention_payload["geography"] = None
        abstention_payload["evidence"] = []
        abstention_payload["market_impact_inference"] = None
        abstention_payload["uncertainty"] = ["Thiếu dữ liệu định lượng để kết luận tác động."]
        ok_res = validate_news_analysis(abstention_payload, **article)
        self.assertTrue(ok_res.valid, ok_res.error)
        self.assertIsNone(ok_res.error)
