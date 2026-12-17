"""Provider-neutral boundary for LLM requests. Importing it does not enable any provider."""

import json
import math
import os
import re
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any, Literal, Protocol
from urllib.parse import urlsplit

import requests
from requests import exceptions as http


class LLMErrorCode(StrEnum):
    CONFIGURATION = "configuration"
    AUTHENTICATION = "authentication"
    RATE_LIMIT = "rate_limit"
    TIMEOUT = "timeout"
    CONNECTION = "connection"
    PROVIDER_UNAVAILABLE = "provider_unavailable"
    REQUEST_REJECTED = "request_rejected"
    INVALID_RESPONSE = "invalid_response"


class LLMError(Exception):
    """Only expose a stable code, never upstream response, headers, or payload."""

    def __init__(self, code: LLMErrorCode):
        self.code = code
        super().__init__(code.value)


class InvalidJSONResponse(LLMError):
    def __init__(self, reason: str):
        self.reason = reason
        super().__init__(LLMErrorCode.INVALID_RESPONSE)


@dataclass(frozen=True)
class LLMConfig:
    provider: str
    model: str
    api_key: str = field(repr=False)
    timeout_seconds: float = 10.0
    max_retries: int = 1

    def __post_init__(self) -> None:
        if (
            not re.fullmatch(r"[a-z][a-z0-9_-]*", self.provider)
            or not self.model.strip()
            or not self.api_key.strip()
            or not math.isfinite(self.timeout_seconds)
            or not 0 < self.timeout_seconds <= 30
            or type(self.max_retries) is not int
            or not 0 <= self.max_retries <= 2
        ):
            raise LLMError(LLMErrorCode.CONFIGURATION)

    @classmethod
    def from_env(cls, environ: Mapping[str, str] | None = None) -> "LLMConfig":
        values = os.environ if environ is None else environ
        try:
            return cls(
                provider=values["CAFEFLOW_LLM_PROVIDER"].strip(),
                model=values["CAFEFLOW_LLM_MODEL"].strip(),
                api_key=values["CAFEFLOW_LLM_API_KEY"].strip(),
                timeout_seconds=float(values.get("CAFEFLOW_LLM_TIMEOUT_SECONDS", "10")),
                max_retries=int(values.get("CAFEFLOW_LLM_MAX_RETRIES", "1")),
            )
        except (KeyError, ValueError, OverflowError):
            raise LLMError(LLMErrorCode.CONFIGURATION) from None


@dataclass(frozen=True)
class LLMMessage:
    role: Literal["system", "user"]
    content: str = field(repr=False)


class LLMTransport(Protocol):
    provider: str

    def complete(self, config: LLMConfig, messages: tuple[LLMMessage, ...]) -> str:
        """Return model text for one attempt.

        Use config.timeout_seconds for connect/read, disable SDK retries, and raise
        requests exceptions for HTTP and connection failures. Do not log payloads.
        """
        ...


_RETRYABLE = {
    LLMErrorCode.RATE_LIMIT,
    LLMErrorCode.TIMEOUT,
    LLMErrorCode.CONNECTION,
    LLMErrorCode.PROVIDER_UNAVAILABLE,
}
MAX_JSON_RESPONSE_CHARS = 64_000


def _reject_constant(value: str) -> None:
    raise ValueError("Non-JSON constant")


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise InvalidJSONResponse("duplicate_json_key")
    return obj


def _parse_number(value: str) -> float:
    number = float(value)
    if not math.isfinite(number):
        raise ValueError("JSON number out of range")
    return number


def parse_json_object(raw: str) -> dict[str, object]:
    """Parse one bounded JSON object without repairing or coercing the payload."""
    if not isinstance(raw, str):
        raise InvalidJSONResponse("invalid_json")
    if len(raw) > MAX_JSON_RESPONSE_CHARS:
        raise InvalidJSONResponse("response_too_large")
    try:
        value = json.loads(
            raw,
            parse_constant=_reject_constant,
            parse_float=_parse_number,
            object_pairs_hook=_unique_object,
        )
    except (ValueError, RecursionError):
        raise InvalidJSONResponse("invalid_json") from None
    if not isinstance(value, dict):
        raise InvalidJSONResponse("expected_json_object")
    return value


def _http_error_code(exc: http.HTTPError) -> LLMErrorCode:
    status = exc.response.status_code if exc.response is not None else None
    if status in {401, 403}:
        return LLMErrorCode.AUTHENTICATION
    if status == 429:
        return LLMErrorCode.RATE_LIMIT
    if status == 408:
        return LLMErrorCode.TIMEOUT
    if status is not None and 500 <= status <= 599:
        return LLMErrorCode.PROVIDER_UNAVAILABLE
    return LLMErrorCode.REQUEST_REJECTED


class LLMService:
    def __init__(
        self,
        config: LLMConfig,
        transport: LLMTransport,
        *,
        sleep: Callable[[float], None] = time.sleep,
    ):
        if transport.provider != config.provider:
            raise LLMError(LLMErrorCode.CONFIGURATION)
        self._config = config
        self._transport = transport
        self._sleep = sleep

    def complete_json(self, messages: tuple[LLMMessage, ...]) -> dict[str, object]:
        for attempt in range(self._config.max_retries + 1):
            try:
                return parse_json_object(self._transport.complete(self._config, messages))
            except http.HTTPError as exc:
                code = _http_error_code(exc)
            except http.Timeout:
                code = LLMErrorCode.TIMEOUT
            except http.SSLError:
                code = LLMErrorCode.REQUEST_REJECTED
            except http.ConnectionError:
                code = LLMErrorCode.CONNECTION
            except http.RequestException:
                code = LLMErrorCode.REQUEST_REJECTED

            if code not in _RETRYABLE or attempt == self._config.max_retries:
                raise LLMError(code)
            self._sleep(0.5 * 2**attempt)

        raise AssertionError("Unreachable with a validated retry count")


_GEMINI_MODEL_RE = re.compile(r"[A-Za-z0-9._-]{1,100}")
_DEFAULT_GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta"


class GeminiTransport:
    """Gemini REST generateContent transport with optional per-request BudgetTracker."""

    provider = "gemini"

    def __init__(
        self,
        *,
        session: Any | None = None,
        base_url: str = _DEFAULT_GEMINI_BASE_URL,
        budget_tracker: Any | None = None,
    ) -> None:
        cleaned = (base_url or "").strip().rstrip("/")
        parsed = urlsplit(cleaned)
        if (
            parsed.scheme != "https"
            or not parsed.netloc
            or parsed.username is not None
            or parsed.query
            or parsed.fragment
        ):
            raise LLMError(LLMErrorCode.CONFIGURATION)
        self._base_url = cleaned
        self._session = session if session is not None else requests.Session()
        self._budget_tracker = budget_tracker

    def complete(self, config: LLMConfig, messages: tuple[LLMMessage, ...]) -> str:
        if config.provider != self.provider or not _GEMINI_MODEL_RE.fullmatch(config.model):
            raise LLMError(LLMErrorCode.CONFIGURATION)

        system_parts = [{"text": msg.content} for msg in messages if msg.role == "system"]
        user_contents = [
            {"role": "user", "parts": [{"text": msg.content}]}
            for msg in messages
            if msg.role != "system"
        ]
        if not user_contents:
            raise LLMError(LLMErrorCode.CONFIGURATION)

        payload: dict[str, Any] = {
            "contents": user_contents,
            "generationConfig": {"responseMimeType": "application/json"},
        }
        if system_parts:
            payload["systemInstruction"] = {"parts": system_parts}

        url = f"{self._base_url}/models/{config.model}:generateContent"
        headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": config.api_key,
        }

        if self._budget_tracker is not None:
            self._budget_tracker.before_request()

        dispatched = False
        try:
            dispatched = True
            resp = self._session.post(url, headers=headers, json=payload, timeout=config.timeout_seconds)
        finally:
            if dispatched and self._budget_tracker is not None:
                self._budget_tracker.after_request(None)

        resp.raise_for_status()
        try:
            body = resp.json()
            text = body["candidates"][0]["content"]["parts"][0]["text"]
        except (ValueError, KeyError, IndexError, TypeError):
            raise InvalidJSONResponse("invalid_gemini_response") from None
        if not isinstance(text, str) or not text.strip():
            raise InvalidJSONResponse("invalid_gemini_response")
        return text


def create_llm_transport(
    config: LLMConfig,
    *,
    session: Any | None = None,
    budget_tracker: Any | None = None,
) -> LLMTransport:
    """Build a configured transport for the requested provider without hardcoding a model."""
    if config.provider == GeminiTransport.provider:
        return GeminiTransport(session=session, budget_tracker=budget_tracker)
    raise LLMError(LLMErrorCode.CONFIGURATION)
