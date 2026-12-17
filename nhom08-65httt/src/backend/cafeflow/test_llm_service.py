from dataclasses import replace
from unittest import TestCase
from unittest.mock import Mock, call

from requests import Response, exceptions as http

from .llm_service import LLMConfig, LLMError, LLMErrorCode, LLMMessage, LLMService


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
