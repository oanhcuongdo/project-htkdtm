import json
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from threading import Barrier, Event
from unittest import skipUnless
from unittest.mock import Mock
from uuid import uuid4

from django.db import IntegrityError, connection, connections, transaction
from django.db.models.functions import Now
from django.test import TransactionTestCase
from django.utils import timezone
from requests import exceptions as http

from market.models import NewsAnalysis, NewsAnalysisAttempt, NewsArticle, Source

from .llm_service import LLMConfig
from .news_analysis_pipeline import NewsAnalysisInput, NewsAnalysisStatus
from .news_analysis_storage import (
    MAX_ATTEMPTS,
    RETRY_DELAY,
    NewsAnalysisClaimLost,
    PostgresNewsAnalysisStore,
    analyze_saved_news,
    expire_interrupted_news_attempts,
)

FIXTURE = Path(__file__).parent / "test_data" / "news_event_example.json"
APPROVED = {"approved_for_external_processing": True, "approved_for_evidence_storage": True}


@skipUnless(connection.vendor == "postgresql", "Requires PostgreSQL claim and row locking semantics.")
class NewsAnalysisStorageTests(TransactionTestCase):
    def setUp(self):
        fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
        self.article = NewsArticle.objects.create(
            source=Source.objects.create(code="test-news", name="Fixture only"),
            original_url="https://example.org/fixture",
            title=fixture["article"]["title"],
            content_excerpt=fixture["article"]["excerpt"],
            content_hash="a" * 64,
            quality_status=NewsArticle.QualityStatus.VALID,
            collected_at=timezone.now(),
        )
        self.payload = fixture["expected_output"] | {"article_id": str(self.article.pk)}
        self.config = LLMConfig("test", "pinned-test-model", "fixture-only", max_retries=0)
        self.transport = Mock(provider="test")
        self.transport.complete.return_value = json.dumps(self.payload)

    def analyze(self):
        return analyze_saved_news(self.article, self.config, self.transport, **APPROVED)

    def _store(self):
        snapshot = NewsAnalysisInput(
            str(self.article.pk), self.article.content_hash, self.article.quality_status,
            self.article.title, self.article.content_excerpt,
        )
        return PostgresNewsAnalysisStore(snapshot, approved_for_evidence_storage=True)

    def _expire(self):
        NewsAnalysisAttempt.objects.filter(status="processing").update(
            lease_expires_at=Now() - timedelta(seconds=1),
        )

    def test_permissions_gate_both_storage_and_transport(self):
        for permissions, expected in (
            ({}, "news_excerpt_not_approved"),
            ({"approved_for_evidence_storage": True}, "news_excerpt_not_approved"),
            ({"approved_for_external_processing": True}, "news_evidence_storage_not_approved"),
        ):
            with self.subTest(permissions=permissions), self.assertNumQueries(0):
                result = analyze_saved_news(self.article, self.config, self.transport, **permissions)
                self.assertEqual(result.error_code, expected)
        self.assertFalse(NewsAnalysis.objects.exists())
        self.transport.complete.assert_not_called()

    def test_committed_result_preserves_evidence_provenance_and_version_history(self):
        first = self.analyze()
        version = NewsAnalysis.objects.get()
        attempt = version.attempts.get()
        self.assertEqual(first.status, NewsAnalysisStatus.SUCCEEDED)
        self.assertEqual(attempt.result, self.payload)
        self.assertEqual(attempt.semantic_review, list(first.semantic_review))
        self.assertEqual(attempt.finished_at.utcoffset(), timedelta(0))
        self.assertEqual(version.article_id, self.article.pk)
        for field in ("dedup_key", "provider", "model", "content_hash", "input_hash", "schema_version",
                      "prompt_version", "prompt_hash"):
            self.assertEqual(getattr(version, field), getattr(first.identity, field))
        self.assertEqual(self.analyze().error_code, "already_reserved")
        self.transport.complete.assert_called_once()

        self.article.content_hash = "b" * 64
        self.article.save(update_fields=["content_hash"])
        revised = self.analyze()
        self.assertNotEqual(revised.identity.dedup_key, first.identity.dedup_key)
        next_model = replace(self.config, model="new-model")
        analyzed_again = analyze_saved_news(self.article, next_model, self.transport, **APPROVED)
        self.assertEqual(analyzed_again.status, NewsAnalysisStatus.SUCCEEDED)
        self.assertEqual(NewsAnalysis.objects.count(), 3)
        attempt.refresh_from_db()
        self.assertEqual(attempt.result, self.payload)

    def test_changed_article_is_not_sent_using_a_stale_snapshot(self):
        NewsArticle.objects.filter(pk=self.article.pk).update(content_excerpt="Updated fixture")
        self.assertEqual(self.analyze().error_code, "news_article_revision_changed")
        self.transport.complete.assert_not_called()
        self.assertFalse(NewsAnalysis.objects.exists())

    def test_validation_failure_persists_only_code_and_path_and_is_terminal(self):
        self.transport.complete.return_value = json.dumps(self.payload | {"article_id": "other"})
        self.assertEqual(self.analyze().error_code, "article_mismatch")
        attempt = NewsAnalysisAttempt.objects.get()
        self.assertEqual((attempt.status, attempt.error_code, attempt.error_path),
                         ("failed", "article_mismatch", "$.article_id"))
        self.assertIsNone(attempt.result)
        self.assertEqual(attempt.semantic_review, [])
        self.assertEqual(self.analyze().error_code, "already_reserved")
        self.transport.complete.assert_called_once()

    def test_retryable_failure_observes_cooldown_and_attempt_limit(self):
        self.transport.complete.side_effect = http.Timeout("fixture upstream message")
        for number in range(1, MAX_ATTEMPTS + 1):
            result = self.analyze()
            self.assertEqual(result.error_code, "timeout")
            self.assertEqual(self.analyze().error_code, "already_reserved")
            NewsAnalysisAttempt.objects.filter(number=number).update(
                finished_at=Now() - RETRY_DELAY - timedelta(seconds=1),
            )
        self.assertEqual(self.analyze().error_code, "already_reserved")
        self.assertEqual(self.transport.complete.call_count, MAX_ATTEMPTS)
        self.assertEqual(
            list(NewsAnalysisAttempt.objects.order_by("number").values_list("number", "error_code", "result")),
            [(number, "timeout", None) for number in range(1, MAX_ATTEMPTS + 1)],
        )
        self.assertEqual(NewsAnalysis.objects.count(), 1)

    def test_expired_worker_cannot_finalize_before_or_after_recovery(self):
        def interrupt(config, messages):
            self._expire()
            return json.dumps(self.payload)

        self.transport.complete.side_effect = interrupt
        with self.assertRaises(NewsAnalysisClaimLost):
            self.analyze()
        old = NewsAnalysisAttempt.objects.get()
        self.transport.complete.side_effect = None
        recovered = self.analyze()
        self.assertEqual(recovered.status, NewsAnalysisStatus.SUCCEEDED)
        old.refresh_from_db()
        self.assertEqual((old.status, old.error_code, old.result), ("failed", "claim_expired", None))
        new = old.analysis.attempts.get(number=2)
        self.assertNotEqual(new.claim_token, old.claim_token)
        with self.assertRaises(NewsAnalysisClaimLost):
            self._store().finish(str(old.claim_token), recovered)
        with self.assertRaises(NewsAnalysisClaimLost):
            self._store().finish(str(new.claim_token), recovered)
        new.refresh_from_db()
        self.assertEqual(new.result, self.payload)

    def test_interrupted_attempt_cleanup_is_idempotent_and_recovery_is_bounded(self):
        self.transport.complete.side_effect = RuntimeError("fixture worker interruption")
        for number in range(1, MAX_ATTEMPTS + 1):
            with self.assertRaisesRegex(RuntimeError, "fixture worker interruption"):
                self.analyze()
            self.assertEqual(expire_interrupted_news_attempts(), 0)
            self._expire()
            self.assertEqual(expire_interrupted_news_attempts(), 1)
            self.assertEqual(expire_interrupted_news_attempts(), 0)
            self.assertEqual(NewsAnalysisAttempt.objects.get(number=number).error_code, "claim_expired")
        self.assertEqual(self.analyze().error_code, "already_reserved")
        self.assertEqual(self.transport.complete.call_count, MAX_ATTEMPTS)

    def test_cleanup_can_close_attempt_for_an_article_that_has_since_changed(self):
        self.transport.complete.side_effect = RuntimeError("fixture worker interruption")
        with self.assertRaisesRegex(RuntimeError, "fixture worker interruption"):
            self.analyze()
        NewsArticle.objects.filter(pk=self.article.pk).update(content_hash="c" * 64)
        self._expire()
        self.assertEqual(expire_interrupted_news_attempts(), 1)
        self.assertEqual(self.analyze().error_code, "news_article_revision_changed")
        old = NewsAnalysisAttempt.objects.get()
        self.assertEqual((old.analysis.content_hash, old.error_code), ("a" * 64, "claim_expired"))
        self.transport.complete.assert_called_once()

    def test_nested_transaction_is_rejected_before_transport(self):
        with transaction.atomic(), self.assertRaisesRegex(RuntimeError, "autocommit"):
            self.analyze()
        self.transport.complete.assert_not_called()

    def test_database_rejects_duplicate_identity_and_second_live_or_success_attempt(self):
        self.analyze()
        version = NewsAnalysis.objects.get()
        attempt = version.attempts.get()
        version_id = version.pk
        version.pk = None
        with self.assertRaises(IntegrityError), transaction.atomic():
            version.save(force_insert=True)
        with self.assertRaises(IntegrityError), transaction.atomic():
            NewsAnalysisAttempt.objects.create(
                analysis_id=version_id, number=2, claim_token=uuid4(), status="processing",
                claimed_at=attempt.claimed_at, lease_expires_at=attempt.lease_expires_at,
            )

    def test_two_postgres_connections_share_one_claim_and_transport_call(self):
        start = Barrier(2, timeout=10)
        skipped = Event()

        def complete(config, messages):
            self.assertTrue(transaction.get_autocommit())
            self.assertTrue(skipped.wait(timeout=10))
            return json.dumps(self.payload)

        def worker():
            try:
                with connection.cursor() as cursor:
                    cursor.execute("SELECT pg_backend_pid()")
                    pid = cursor.fetchone()[0]
                start.wait()
                outcome = self.analyze()
                if outcome.status == NewsAnalysisStatus.SKIPPED:
                    skipped.set()
                return pid, outcome
            finally:
                connections.close_all()

        self.transport.complete.side_effect = complete
        with ThreadPoolExecutor(max_workers=2) as pool:
            jobs = [pool.submit(worker) for _ in range(2)]
            first, second = [job.result(timeout=25) for job in jobs]
        self.assertNotEqual(first[0], second[0])
        self.assertEqual({first[1].status, second[1].status}, {"succeeded", "skipped"})
        self.assertEqual(first[1].identity, second[1].identity)
        self.assertEqual(NewsAnalysis.objects.count(), 1)
        self.assertEqual(NewsAnalysisAttempt.objects.count(), 1)
        self.transport.complete.assert_called_once()
