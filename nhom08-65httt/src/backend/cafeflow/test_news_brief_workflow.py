import json
from datetime import timedelta
from unittest.mock import Mock, patch

from django.test import TransactionTestCase
from django.urls import reverse
from rest_framework.test import APIClient

from accounts.roles import ADMIN_GROUP, ANALYST_GROUP
from alerts.test_api import make_user, request_payload
from alerts.test_ingestion import make_alert
from market.models import MarketBrief, NewsAnalysisAttempt, NewsArticle, Source

from .brief_service import create_market_brief
from .news_analysis_pipeline import NewsAnalysisStatus
from .news_analysis_storage import analyze_saved_news
from .test_market_briefs import ANCHOR, CONFIG, FIXTURE, REFERENCE


class NewsBriefWorkflowTests(TransactionTestCase):
    def setUp(self):
        fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
        self.article = NewsArticle.objects.create(
            source=Source.objects.create(code="giacaphe", name="Giacaphe"),
            original_url="https://giacaphe.com/fixture/", title=fixture["article"]["title"],
            content_excerpt=fixture["article"]["excerpt"], content_hash="a" * 64, quality_status="valid",
            published_at=REFERENCE - timedelta(hours=2), collected_at=REFERENCE - timedelta(hours=1),
        )
        self.payload = fixture["expected_output"] | {"article_id": str(self.article.pk)}
        self.transport = Mock(provider=CONFIG.provider, **{"complete.return_value": json.dumps(self.payload)})
        self.client = APIClient()

    def analyze(self):
        return analyze_saved_news(
            self.article, CONFIG, self.transport,
            approved_for_external_processing=True, approved_for_evidence_storage=True,
        )

    def create_alert(self):
        with patch("django.utils.timezone.now", return_value=REFERENCE - timedelta(minutes=30)):
            return make_alert()

    def create_brief(self, **options):
        return create_market_brief("daily", ANCHOR, as_of=REFERENCE, **options)

    def test_persisted_news_evidence_and_alert_link_survive_workflow_and_replay(self):
        result = self.analyze()
        self.assertEqual(result.status, NewsAnalysisStatus.SUCCEEDED)
        attempt = NewsAnalysisAttempt.objects.select_related("analysis").get()
        self.assertEqual(attempt.analysis.article_id, self.article.pk)
        self.assertEqual(attempt.result["evidence"], self.payload["evidence"])
        self.assertEqual(self.analyze().error_code, "already_reserved")
        self.transport.complete.assert_called_once()
        self.assertEqual(NewsAnalysisAttempt.objects.count(), 1)
        # The adapter timestamps completion with PostgreSQL time. Place the
        # persisted fixture within the brief's historical cutoff.
        NewsAnalysisAttempt.objects.filter(pk=attempt.pk).update(finished_at=REFERENCE - timedelta(minutes=15))
        alert = self.create_alert()
        brief, created = self.create_brief(approved_news_attempt_ids=[attempt.pk])
        self.assertTrue(created)

        url = reverse("brief-api-detail", args=[brief.pk])
        news_url = reverse("news-api-detail", args=[self.article.pk])
        for path in (url, news_url):
            self.assertEqual(self.client.get(path).status_code, 403)
        self.client.force_login(make_user("brief-outsider"))
        for path in (url, news_url):
            self.assertEqual(self.client.get(path).status_code, 403)

        analyst = make_user("workflow-analyst", ANALYST_GROUP)
        self.client.force_login(analyst)
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        snapshot = response.json()["snapshot"]
        self.assertEqual(snapshot, brief.snapshot)
        self.assertNotIn(self.article.content_excerpt, response.content.decode())
        evidence = {row["kind"]: row for row in snapshot["evidence"]}
        news = evidence["news"]
        self.assertEqual((news["record_id"], news["article_id"], news["content_hash"]),
                         (attempt.pk, self.article.pk, attempt.analysis.content_hash))
        self.assertEqual(news["url"], self.article.original_url)
        self.assertEqual(self.client.get(news_url).json()["id"], news["article_id"])
        self.assertIn(news["id"], [key for row in snapshot["findings"] for key in row["evidence_ids"]])

        alert_url = evidence["alert"]["url"]
        self.assertEqual(self.client.get(alert_url).json()["id"], alert.pk)
        assignment = reverse("alert-api-assignment", args=[alert.pk])
        actions = reverse("alert-api-actions", args=[alert.pk])
        self.assertEqual(self.client.post(actions, request_payload(1, status="in_progress"), format="json").status_code,
                         403)
        self.client.force_login(make_user("workflow-admin", ADMIN_GROUP))
        self.assertEqual(self.client.post(assignment, request_payload(1, assignee_id=analyst.pk), format="json").status_code,
                         201)
        self.client.force_login(analyst)
        self.assertEqual(self.client.post(actions, request_payload(2, status="in_progress"), format="json").status_code,
                         201)
        resolved = self.client.post(actions, request_payload(3, status="resolved", note="Fixture reviewed"), format="json")
        self.assertEqual(resolved.status_code, 201)
        history = self.client.get(actions).json()["results"]
        self.assertEqual([row["alert_version"] for row in history], [4, 3, 2])
        self.assertEqual((history[0]["actor_id"], history[0]["to_status"]), (analyst.pk, "resolved"))
        self.assertEqual(self.client.get(alert_url).json()["status"], "resolved")

        replay, created = self.create_brief(approved_news_attempt_ids=[attempt.pk])
        self.assertFalse(created)
        self.assertEqual(replay.pk, brief.pk)
        self.assertEqual(self.client.get(url).json()["snapshot"], snapshot)
        self.assertEqual(MarketBrief.objects.count(), 1)

    def test_unapproved_or_failed_analysis_cannot_enter_saved_fallback_brief(self):
        denied = analyze_saved_news(self.article, CONFIG, self.transport)
        self.assertEqual(denied.error_code, "news_excerpt_not_approved")
        self.transport.complete.assert_not_called()
        self.assertFalse(NewsAnalysisAttempt.objects.exists())

        self.transport.complete.return_value = json.dumps(self.payload | {"article_id": "different-fixture"})
        failed = self.analyze()
        self.assertEqual(failed.error_code, "article_mismatch")
        attempt = NewsAnalysisAttempt.objects.get()
        self.assertIsNone(attempt.result)
        alert = self.create_alert()
        self.transport.reset_mock()
        self.transport.complete.return_value = "{"
        brief, _ = self.create_brief(
            approved_news_attempt_ids=[attempt.pk], config=CONFIG, transport=self.transport,
            approved_for_external_processing=True,
        )
        self.transport.complete.assert_called_once()
        self.assertEqual(brief.snapshot["generation"]["mode"], "backend")
        self.assertEqual(brief.snapshot["generation"]["error_code"], "invalid_json")
        self.assertEqual(brief.snapshot["metrics"], [])
        self.assertTrue({"missing", "not_analyzed"}.issubset(row["code"] for row in brief.snapshot["notices"]))
        self.assertEqual([(row["kind"], row["record_id"]) for row in brief.snapshot["evidence"]],
                         [("alert", alert.pk)])
        self.assertNotIn(self.article.content_excerpt, repr(brief.snapshot))
