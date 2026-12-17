from dataclasses import replace
from decimal import Decimal
from unittest import TestCase
from unittest.mock import Mock, call

from requests import Response, exceptions as http

from .ai_eval_runner import BudgetExceededError, BudgetTracker, EvalBudgetPolicy, run_evaluation_cases
from .ai_evaluation import PROTOCOL, score_evaluation
from .llm_service import (
    GeminiTransport,
    InvalidJSONResponse,
    LLMConfig,
    LLMError,
    LLMErrorCode,
    LLMMessage,
    LLMService,
    create_llm_transport,
)


def http_error(status: int) -> http.HTTPError:
    response = Response()
    response.status_code = status
    return http.HTTPError("fixture-sensitive-upstream-message", response=response)


class LLMServiceTests(TestCase):
    def setUp(self):
        self.config = LLMConfig("test", "example-model", "mock-key-for-tests")
        self.messages = (LLMMessage("user", "{}"),)
        self.transport = Mock(provider="test")
        self.sleep = Mock()

    def test_environment_is_explicit_and_key_is_not_in_repr(self):
        config = LLMConfig.from_env({
            "CAFEFLOW_LLM_PROVIDER": "test",
            "CAFEFLOW_LLM_MODEL": "example-model",
            "CAFEFLOW_LLM_API_KEY": "mock-key-for-tests",
        })
        self.assertEqual(config, self.config)
        self.assertNotIn(config.api_key, repr(config))

    def test_invalid_environment_and_retry_limits(self):
        for kwargs in (
            {"provider": ""}, {"model": " "}, {"api_key": ""},
            {"timeout_seconds": float("nan")}, {"timeout_seconds": 0},
            {"timeout_seconds": 31}, {"max_retries": -1}, {"max_retries": 3},
            {"max_retries": True},
        ):
            with self.subTest(kwargs=kwargs), self.assertRaises(LLMError) as raised:
                replace(self.config, **kwargs)
            self.assertEqual(raised.exception.code, LLMErrorCode.CONFIGURATION)
        with self.assertRaises(LLMError):
            LLMConfig.from_env({})

    def test_mismatched_adapter_cannot_receive_credentials(self):
        self.transport.provider = "other"
        with self.assertRaises(LLMError) as raised:
            LLMService(self.config, self.transport)
        self.assertEqual(raised.exception.code, LLMErrorCode.CONFIGURATION)
        self.transport.complete.assert_not_called()

    def test_transient_failures_retry_with_bounded_backoff(self):
        self.transport.complete.side_effect = [http_error(429), http.Timeout(), '{"ready": true}']
        config = replace(self.config, max_retries=2, timeout_seconds=3.0)
        result = LLMService(config, self.transport, sleep=self.sleep).complete_json(self.messages)
        self.assertEqual(result, {"ready": True})
        self.assertEqual(self.transport.complete.call_args_list, [call(config, self.messages)] * 3)
        self.assertEqual(self.sleep.call_args_list, [call(0.5), call(1.0)])

    def test_error_codes_retry_policy_and_safe_errors(self):
        cases = (
            (http_error(401), LLMErrorCode.AUTHENTICATION, 1),
            (http_error(403), LLMErrorCode.AUTHENTICATION, 1),
            (http_error(429), LLMErrorCode.RATE_LIMIT, 2),
            (http_error(408), LLMErrorCode.TIMEOUT, 2),
            (http_error(503), LLMErrorCode.PROVIDER_UNAVAILABLE, 2),
            (http_error(400), LLMErrorCode.REQUEST_REJECTED, 1),
            (http.SSLError("fixture TLS details"), LLMErrorCode.REQUEST_REJECTED, 1),
            (http.Timeout("fixture URL"), LLMErrorCode.TIMEOUT, 2),
            (http.ConnectionError("fixture credentials"), LLMErrorCode.CONNECTION, 2),
        )
        service = LLMService(self.config, self.transport, sleep=self.sleep)
        for failure, code, attempts in cases:
            with self.subTest(code=code, attempts=attempts):
                self.transport.reset_mock()
                self.transport.complete.side_effect = failure
                with self.assertRaises(LLMError) as raised:
                    service.complete_json(self.messages)
                self.assertEqual(raised.exception.code, code)
                self.assertEqual(str(raised.exception), code.value)
                self.assertIsNone(raised.exception.__context__)
                self.assertEqual(self.transport.complete.call_count, attempts)

    def test_invalid_json_does_not_retry_or_return_fallback(self):
        service = LLMService(self.config, self.transport, sleep=self.sleep)
        for raw in (
            "not JSON", "[]", '{"a": 1, "a": 2}', '{"a": NaN}',
            '{"a": 1e999}', " " * 64_001, "[" * 2_000,
        ):
            with self.subTest(case=raw[:10]):
                self.transport.reset_mock()
                self.transport.complete.return_value = raw
                with self.assertRaises(LLMError) as raised:
                    service.complete_json(self.messages)
                self.assertEqual(raised.exception.code, LLMErrorCode.INVALID_RESPONSE)
                self.transport.complete.assert_called_once()


class GeminiTransportTests(TestCase):
    def setUp(self):
        self.secret = "AIzaMockKeyForUnitTestsOnly"
        self.config = LLMConfig.from_env({
            "CAFEFLOW_LLM_PROVIDER": "gemini",
            "CAFEFLOW_LLM_MODEL": "gemini-model-under-test",
            "CAFEFLOW_LLM_API_KEY": self.secret,
            "CAFEFLOW_LLM_TIMEOUT_SECONDS": "7.5",
            "CAFEFLOW_LLM_MAX_RETRIES": "1",
        })
        self.messages = (LLMMessage("system", "policy"), LLMMessage("user", "payload"))

    def test_gemini_transport_uses_header_auth_and_records_budget(self):
        tracker = BudgetTracker(EvalBudgetPolicy(max_cases=1, max_requests=2))
        resp = Mock()
        resp.raise_for_status.return_value = None
        resp.json.return_value = {"candidates": [{"content": {"parts": [{"text": '{"ok":true}'}]}}]}
        session = Mock()
        session.post.return_value = resp

        transport = GeminiTransport(session=session, budget_tracker=tracker)
        result = LLMService(self.config, transport, sleep=lambda _s: None).complete_json(self.messages)

        self.assertEqual(result, {"ok": True})
        self.assertEqual(tracker.requests_used, 1)
        self.assertTrue(tracker.unknown_cost_seen)
        called_url = session.post.call_args.args[0]
        called_kwargs = session.post.call_args.kwargs
        self.assertEqual(called_url, "https://generativelanguage.googleapis.com/v1beta/models/gemini-model-under-test:generateContent")
        self.assertNotIn(self.secret, called_url)
        self.assertEqual(called_kwargs["headers"]["x-goog-api-key"], self.secret)
        self.assertEqual(called_kwargs["timeout"], 7.5)
        self.assertEqual(called_kwargs["json"]["systemInstruction"], {"parts": [{"text": "policy"}]})
        self.assertEqual(called_kwargs["json"]["generationConfig"], {"responseMimeType": "application/json"})

    def test_gemini_transport_budget_blocks_retry_and_unknown_cost(self):
        tracker = BudgetTracker(EvalBudgetPolicy(max_cases=1, max_requests=1))
        session = Mock()
        session.post.side_effect = http.Timeout("timed out")
        transport = GeminiTransport(session=session, budget_tracker=tracker)
        with self.assertRaises(BudgetExceededError) as exc:
            LLMService(self.config, transport, sleep=lambda _s: None).complete_json(self.messages)
        self.assertEqual(exc.exception.reason, "max_requests_exceeded")
        self.assertEqual(session.post.call_count, 1)

    def test_gemini_transport_error_mapping_and_validation(self):
        with self.assertRaises(LLMError) as bad_url:
            GeminiTransport(base_url="http://generativelanguage.googleapis.com/v1beta")
        self.assertEqual(bad_url.exception.code, LLMErrorCode.CONFIGURATION)

        bad_model_cfg = LLMConfig("gemini", "../evil", self.secret)
        with self.assertRaises(LLMError) as bad_model:
            GeminiTransport(session=Mock()).complete(bad_model_cfg, self.messages)
        self.assertEqual(bad_model.exception.code, LLMErrorCode.CONFIGURATION)

        for status_code, expected_code in ((401, LLMErrorCode.AUTHENTICATION), (429, LLMErrorCode.RATE_LIMIT)):
            response = Mock(status_code=status_code)
            err = http.HTTPError(f"upstream {self.secret}", response=response)
            resp_obj = Mock()
            resp_obj.raise_for_status.side_effect = err
            session = Mock()
            session.post.return_value = resp_obj
            cfg = LLMConfig("gemini", "gemini-model-under-test", self.secret, max_retries=0)
            with self.assertRaises(LLMError) as raised:
                LLMService(cfg, GeminiTransport(session=session), sleep=lambda _s: None).complete_json(self.messages)
            self.assertEqual(raised.exception.code, expected_code)
            self.assertNotIn(self.secret, str(raised.exception))

        bad_json_resp = Mock()
        bad_json_resp.raise_for_status.return_value = None
        bad_json_resp.json.return_value = {"candidates": []}
        session = Mock()
        session.post.return_value = bad_json_resp
        with self.assertRaises(InvalidJSONResponse):
            LLMService(self.config, GeminiTransport(session=session), sleep=lambda _s: None).complete_json(self.messages)

    def test_create_llm_transport_wires_into_eval_runner_and_blocks_unknown_cost(self):
        with self.assertRaises(LLMError) as bad_provider:
            create_llm_transport(LLMConfig("other", "m1", self.secret))
        self.assertEqual(bad_provider.exception.code, LLMErrorCode.CONFIGURATION)

        manifest = {
            "protocol": PROTOCOL,
            "suite": "news",
            "split": "development",
            "dataset_id": "synthetic-gemini-wiring",
            "cases": [
                {"id": "n1", "event_group": "g1", "relevant": True, "topics": ["exports"]},
                {"id": "n2", "event_group": "g2", "relevant": False, "topics": []},
            ],
        }
        resp = Mock()
        resp.raise_for_status.return_value = None
        resp.json.return_value = {"candidates": [{"content": {"parts": [{"text": '{"relevant":true,"topics":["exports"]}'}]}}]}
        session = Mock()
        session.post.return_value = resp

        def exec_case(_case, tracker):
            transport = create_llm_transport(self.config, session=session, budget_tracker=tracker)
            out = LLMService(self.config, transport, sleep=lambda _s: None).complete_json(self.messages)
            return {"status": "ok", "relevant": out["relevant"], "topics": out["topics"]}

        run = run_evaluation_cases(
            manifest,
            executor=exec_case,
            budget=EvalBudgetPolicy(max_cases=2, max_requests=5, max_cost_amount=Decimal("1.00"), allow_unknown_cost=False),
            mode="mock",
            run_id="gemini-wiring-1",
            git_sha="a" * 40,
            provider="gemini",
            model=self.config.model,
            prompt_version="news-event-v1",
            prompt_hash="b" * 64,
            schema_version="1.0.0",
            rubric_version="draft-v1",
        )
        self.assertEqual(session.post.call_count, 1)
        self.assertEqual([r["status"] for r in run["results"]], ["ok", "policy_blocked"])
        self.assertEqual(run["results"][1]["error_code"], "unknown_cost_blocked")
        report = score_evaluation(manifest, run)
        self.assertEqual(report["reported_cost"], {})
