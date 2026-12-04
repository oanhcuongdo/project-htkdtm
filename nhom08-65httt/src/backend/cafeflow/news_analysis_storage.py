"""PostgreSQL storage for the existing one-article AI analysis pipeline."""

from datetime import timedelta
from uuid import uuid4

from django.db import connection, transaction
from django.db.models.functions import Now

from market.models import NewsAnalysis, NewsAnalysisAttempt, NewsArticle

from .llm_service import LLMConfig, LLMError, LLMErrorCode, LLMTransport
from .news_analysis_pipeline import (
    NewsAnalysisIdentity,
    NewsAnalysisInput,
    NewsAnalysisOutcome,
    NewsAnalysisPipeline,
    NewsAnalysisStatus,
)

LEASE_DURATION = timedelta(minutes=3)
RETRY_DELAY = timedelta(minutes=1)
MAX_ATTEMPTS = 3
CLAIM_EXPIRED = "claim_expired"
RETRYABLE_FAILURES = {
    LLMErrorCode.TIMEOUT,
    LLMErrorCode.CONNECTION,
    LLMErrorCode.RATE_LIMIT,
    LLMErrorCode.PROVIDER_UNAVAILABLE,
}

AttemptStatus = NewsAnalysisAttempt.Status


class NewsAnalysisClaimLost(RuntimeError):
    """The result could not be committed under the original claim."""


class NewsArticleRevisionChanged(RuntimeError):
    """The requested snapshot is no longer the stored article revision."""


def _require_autocommit():
    if not transaction.get_autocommit():
        raise RuntimeError("News analysis needs an autocommit connection before claiming work")


def _database_now():
    # Read the database clock after taking row locks, including time spent waiting.
    with connection.cursor() as cursor:
        cursor.execute("SELECT statement_timestamp()")
        return cursor.fetchone()[0]


def expire_interrupted_news_attempts() -> int:
    """Close expired attempts, including attempts for superseded article revisions."""
    _require_autocommit()
    return NewsAnalysisAttempt.objects.filter(
        status=AttemptStatus.PROCESSING, lease_expires_at__lte=Now(),
    ).update(
        status=AttemptStatus.FAILED, error_code=CLAIM_EXPIRED, finished_at=Now(),
    )


class PostgresNewsAnalysisStore:
    def __init__(self, article: NewsAnalysisInput, *, approved_for_evidence_storage: bool = False):
        self._article = article
        self._storage_approved = approved_for_evidence_storage is True

    def reserve(self, identity: NewsAnalysisIdentity) -> str | None:
        if not self._storage_approved:
            raise PermissionError("News evidence storage has not been approved")
        _require_autocommit()
        with transaction.atomic():
            self._check_article_revision(identity)
            version, _ = NewsAnalysis.objects.get_or_create(
                dedup_key=identity.dedup_key,
                defaults={
                    "article_id": identity.article_id,
                    "content_hash": identity.content_hash,
                    "input_hash": identity.input_hash,
                    "provider": identity.provider,
                    "model": identity.model,
                    "schema_version": identity.schema_version,
                    "prompt_version": identity.prompt_version,
                    "prompt_hash": identity.prompt_hash,
                },
            )
            latest = version.attempts.select_for_update().order_by("-number").first()
            now = _database_now()
            if latest is not None:
                if latest.status == AttemptStatus.PROCESSING:
                    if latest.lease_expires_at > now:
                        return None
                    latest.status = AttemptStatus.FAILED
                    latest.error_code = CLAIM_EXPIRED
                    latest.finished_at = now
                    latest.save(update_fields=["status", "error_code", "finished_at"])
                if not self._can_retry(latest, now):
                    return None

            claim = uuid4()
            version.attempts.create(
                number=1 if latest is None else latest.number + 1,
                status=AttemptStatus.PROCESSING, claim_token=claim,
                claimed_at=now, lease_expires_at=now + LEASE_DURATION,
            )
        return str(claim)

    def _check_article_revision(self, identity):
        if (identity.article_id, identity.content_hash) != (self._article.article_id, self._article.content_hash):
            raise NewsArticleRevisionChanged("News article revision changed")
        current = NewsArticle.objects.select_for_update().filter(pk=identity.article_id).only(
            "content_hash", "quality_status", "title", "content_excerpt",
        ).first()
        if current is None or (
            current.content_hash, current.quality_status, current.title, current.content_excerpt,
        ) != (
            self._article.content_hash, self._article.quality_status, self._article.title, self._article.excerpt,
        ):
            raise NewsArticleRevisionChanged("News article revision changed")

    @staticmethod
    def _can_retry(latest, now):
        if latest.status != AttemptStatus.FAILED or latest.number >= MAX_ATTEMPTS:
            return False
        return latest.error_code == CLAIM_EXPIRED or (
            latest.error_code in RETRYABLE_FAILURES and latest.finished_at + RETRY_DELAY <= now
        )

    def finish(self, claim: str, outcome: NewsAnalysisOutcome) -> None:
        if not self._storage_approved:
            raise PermissionError("News evidence storage has not been approved")
        if outcome.identity is None or outcome.status not in (NewsAnalysisStatus.SUCCEEDED, NewsAnalysisStatus.FAILED):
            raise ValueError("News result needs a terminal outcome and identity")
        _require_autocommit()
        with transaction.atomic():
            attempt_id = NewsAnalysisAttempt.objects.select_for_update(of=("self",)).filter(
                claim_token=claim, analysis__dedup_key=outcome.identity.dedup_key, status=AttemptStatus.PROCESSING,
            ).values_list("pk", flat=True).first()
            if attempt_id is None:
                raise NewsAnalysisClaimLost("News analysis claim is no longer active")
            updated = NewsAnalysisAttempt.objects.filter(pk=attempt_id, lease_expires_at__gt=Now()).update(
                status=outcome.status, finished_at=Now(), result=outcome.analysis,
                semantic_review=list(outcome.semantic_review), error_code=outcome.error_code or "",
                error_path=outcome.error_path or "",
            )
            if not updated:
                raise NewsAnalysisClaimLost("News analysis claim is no longer active")


def analyze_saved_news(
    article: NewsArticle,
    config: LLMConfig,
    transport: LLMTransport,
    *,
    approved_for_external_processing: bool = False,
    approved_for_evidence_storage: bool = False,
) -> NewsAnalysisOutcome:
    """Caller must approve both uses for the exact saved article snapshot."""
    if approved_for_external_processing is not True:
        return NewsAnalysisOutcome(NewsAnalysisStatus.SKIPPED, error_code="news_excerpt_not_approved")
    if approved_for_evidence_storage is not True:
        return NewsAnalysisOutcome(NewsAnalysisStatus.SKIPPED, error_code="news_evidence_storage_not_approved")
    if article.pk is None or article._state.adding:
        return NewsAnalysisOutcome(NewsAnalysisStatus.SKIPPED, error_code="ineligible_article")
    if len(config.provider) > 64 or len(config.model) > 255:
        raise LLMError(LLMErrorCode.CONFIGURATION)

    snapshot = NewsAnalysisInput(
        str(article.pk), article.content_hash, article.quality_status, article.title, article.content_excerpt,
    )
    store = PostgresNewsAnalysisStore(snapshot, approved_for_evidence_storage=True)
    try:
        return NewsAnalysisPipeline(config, transport, store).analyze(
            snapshot, approved_for_external_processing=True,
        )
    except NewsArticleRevisionChanged:
        return NewsAnalysisOutcome(NewsAnalysisStatus.SKIPPED, error_code="news_article_revision_changed")
