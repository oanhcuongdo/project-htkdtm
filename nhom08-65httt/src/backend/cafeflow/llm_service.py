"""Provider-neutral boundary for LLM requests. Importing it does not enable any provider."""

import json
import math
import os
import re
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Literal, Protocol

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
