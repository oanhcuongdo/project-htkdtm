"""Prepare and run one approved news analysis through a storage boundary."""

import hashlib
import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import StrEnum
from typing import Protocol

from .llm_service import InvalidJSONResponse, LLMConfig, LLMError, LLMService, LLMTransport
from .news_analysis_schema import NEWS_ANALYSIS_SCHEMA_VERSION
from .news_analysis_validator import validate_news_analysis
from .news_event_prompt import build_news_event_prompt


@dataclass(frozen=True)
class NewsAnalysisInput:
    """Snapshot of a saved article and the exact text approved for analysis."""

    article_id: str
    content_hash: str
    quality_status: str
    title: str = field(repr=False)
    excerpt: str = field(repr=False)


@dataclass(frozen=True)
class NewsAnalysisIdentity:
    article_id: str
    content_hash: str
    input_hash: str
    provider: str
    model: str
    schema_version: str
    prompt_version: str
    prompt_hash: str

    @property
    def dedup_key(self) -> str:
        key = [
            "cafeflow.news-analysis.v1", self.article_id, self.content_hash,
            self.input_hash, self.provider, self.model, self.schema_version,
            self.prompt_version, self.prompt_hash,
        ]
        return _sha256(json.dumps(key, ensure_ascii=False, separators=(",", ":")))


class NewsAnalysisStatus(StrEnum):
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    SKIPPED = "skipped"


@dataclass(frozen=True)
class NewsAnalysisOutcome:
    status: NewsAnalysisStatus
    identity: NewsAnalysisIdentity | None = None
    analyzed_at: datetime | None = None
    error_code: str | None = None
    error_path: str | None = None
    analysis: dict[str, object] | None = field(default=None, repr=False)
    semantic_review: tuple[str, ...] = ()


class NewsAnalysisStore(Protocol):
    """Persistence seam; no concrete adapter is registered in Django."""

    def reserve(self, identity: NewsAnalysisIdentity) -> str | None:
        """Atomically claim and commit the identity; return None if already claimed."""
        ...

    def finish(self, claim: str, outcome: NewsAnalysisOutcome) -> None:
        """Commit the terminal outcome for the active claim and its identity."""
        ...


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class NewsAnalysisPipeline:
    def __init__(self, config: LLMConfig, transport: LLMTransport, store: NewsAnalysisStore):
        self._service = LLMService(config, transport)
        self._config = config
        self._store = store

    def analyze(
        self,
        article: NewsAnalysisInput,
        *,
        approved_for_external_processing: bool = False,
    ) -> NewsAnalysisOutcome:
        if approved_for_external_processing is not True:
            return NewsAnalysisOutcome(
                NewsAnalysisStatus.SKIPPED, error_code="news_excerpt_not_approved"
            )
        if (
            article.quality_status not in ("valid", "partial")
            or not isinstance(article.content_hash, str)
            or not re.fullmatch(r"[0-9a-f]{64}", article.content_hash)
        ):
            return NewsAnalysisOutcome(NewsAnalysisStatus.SKIPPED, error_code="ineligible_article")

        try:
            prompt = build_news_event_prompt(
                article_id=article.article_id,
                title=article.title,
                excerpt=article.excerpt,
                approved_for_external_processing=True,
            )
            input_hash = _sha256(prompt.messages[1].content)
        except ValueError:
            return NewsAnalysisOutcome(NewsAnalysisStatus.SKIPPED, error_code="invalid_news_prompt_input")

        identity = NewsAnalysisIdentity(
            article_id=article.article_id,
            content_hash=article.content_hash,
            input_hash=input_hash,
            provider=self._config.provider,
            model=self._config.model,
            schema_version=NEWS_ANALYSIS_SCHEMA_VERSION,
            prompt_version=prompt.version,
            prompt_hash=prompt.prompt_hash,
        )
        claim = self._store.reserve(identity)
        if claim is None:
            return NewsAnalysisOutcome(
                NewsAnalysisStatus.SKIPPED, identity, error_code="already_reserved"
            )

        # reserve() must commit before returning; the adapter opens a new write in
        # finish(). No LLM call is made inside an adapter transaction.
        try:
            payload = self._service.complete_json(prompt.messages)
        except InvalidJSONResponse as exc:
            outcome = _failure(identity, exc.reason, "$")
        except LLMError as exc:
            outcome = _failure(identity, exc.code.value)
        else:
            validation = validate_news_analysis(
                payload, article_id=article.article_id, title=article.title, excerpt=article.excerpt
            )
            if validation.error is not None:
                outcome = _failure(identity, validation.error.code, validation.error.path)
            else:
                outcome = NewsAnalysisOutcome(
                    NewsAnalysisStatus.SUCCEEDED,
                    identity,
                    analyzed_at=datetime.now(timezone.utc),
                    analysis=payload,
                    semantic_review=validation.semantic_review,
                )

        self._store.finish(claim, outcome)
        return outcome


def _failure(identity: NewsAnalysisIdentity, code: str, path: str | None = None) -> NewsAnalysisOutcome:
    return NewsAnalysisOutcome(
        NewsAnalysisStatus.FAILED,
        identity,
        analyzed_at=datetime.now(timezone.utc),
        error_code=code,
        error_path=path,
    )
