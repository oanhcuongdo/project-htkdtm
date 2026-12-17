from datetime import UTC, datetime
import uuid

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.roles import ANALYST_GROUP
from market.models import NewsAnalysis, NewsAnalysisAttempt, NewsArticle, Source
from market.news_permissions import excerpt_permission_digest


class NewsAnalysisIntegrationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        group, _ = Group.objects.get_or_create(name=ANALYST_GROUP)
        cls.analyst = get_user_model().objects.create_user(username="ai-news-analyst")
        cls.analyst.groups.add(group)
        cls.open_source = Source.objects.create(code="world_bank_okr", name="World Bank OKR")
        cls.restricted_source = Source.objects.create(code="giacaphe", name="Giacaphe.com")

    def setUp(self):
        self.client = APIClient()
        self.client.force_login(self.analyst)

    def _make_article(self, source, slug, content_hash="a" * 64, grant_excerpt=True):
        url = f"https://{'openknowledge.worldbank.org' if source.code == 'world_bank_okr' else 'giacaphe.com'}/{slug}"
        excerpt = f"Open excerpt for {slug}"
        digest = ""
        ref = ""
        if grant_excerpt:
            ref = f"ref-{slug}"
            digest = excerpt_permission_digest(source.code, url, content_hash, excerpt)
        return NewsArticle.objects.create(
            source=source,
            original_url=url,
            title=f"Title {slug}",
            topic="supply",
            content_excerpt=excerpt,
            excerpt_permission_ref=ref,
            excerpt_permission_digest=digest,
            published_at=datetime(2026, 12, 1, 12, tzinfo=UTC),
            collected_at=datetime(2026, 12, 1, 13, tzinfo=UTC),
            content_hash=content_hash,
            quality_status=NewsArticle.QualityStatus.VALID,
        )

    def _make_analysis(self, article, status, result=None, content_hash=None, number=1, error_code=""):
        na = NewsAnalysis.objects.create(
            article=article,
            dedup_key=f"dedup-{article.pk}-{number}-{(content_hash or article.content_hash)[:8]}",
            content_hash=content_hash or article.content_hash,
            provider="gemini",
            model="gemini-3.5-flash-lite",
            schema_version="1.0.0",
            prompt_version="v1",
            prompt_hash="b" * 64,
        )
        return NewsAnalysisAttempt.objects.create(
            analysis=na,
            number=number,
            claim_token=uuid.uuid4(),
            claimed_at=timezone.now(),
            lease_expires_at=timezone.now(),
            status=status,
            finished_at=timezone.now() if status != NewsAnalysisAttempt.Status.PROCESSING else None,
            result=result,
            error_code=error_code,
        )

    def test_succeeded_with_permitted_excerpt_shows_in_api_and_ui(self):
        article = self._make_article(self.open_source, "open-1", grant_excerpt=True)
        self._make_analysis(
            article,
            NewsAnalysisAttempt.Status.SUCCEEDED,
            result={
                "relevant": True,
                "topics": ["supply", "credit"],
                "event_type": "sector report publication",
                "commodity": "coffee",
                "geography": "Global",
                "event_date": None,
                "reported_value": "12%",
                "evidence": [{"quote": "Smallholder farmers face credit gaps."}],
                "uncertainty": ["No specific event date"],
            },
        )
        api_data = self.client.get(reverse("news-api-detail", args=[article.pk])).json()
        self.assertEqual(api_data["analysis_status"], "succeeded")
        self.assertTrue(api_data["analysis"]["evidence_allowed"])
        self.assertFalse(api_data["analysis"]["evidence_restricted"])
        self.assertEqual(api_data["analysis"]["evidence"], ["Smallholder farmers face credit gaps."])

        detail = self.client.get(reverse("news-detail", args=[article.pk]))
        self.assertContains(detail, "Đã phân tích AI")
        self.assertContains(detail, "sector report publication")
        self.assertContains(detail, "Smallholder farmers face credit gaps.")

        listing = self.client.get(reverse("news-list"))
        self.assertContains(listing, "Đã phân tích AI")

    def test_restricted_source_hides_evidence_quotes(self):
        article = self._make_article(self.restricted_source, "restricted-1", grant_excerpt=True)
        self._make_analysis(
            article,
            NewsAnalysisAttempt.Status.SUCCEEDED,
            result={
                "relevant": True,
                "topics": ["price"],
                "event_type": "price_move",
                "evidence": [{"quote": "Secret restricted quote"}],
                "uncertainty": [],
            },
        )
        api_data = self.client.get(reverse("news-api-detail", args=[article.pk])).json()
        self.assertEqual(api_data["analysis_status"], "succeeded")
        self.assertFalse(api_data["analysis"]["evidence_allowed"])
        self.assertTrue(api_data["analysis"]["evidence_restricted"])
        self.assertEqual(api_data["analysis"]["evidence"], [])

        detail = self.client.get(reverse("news-detail", args=[article.pk]))
        self.assertNotContains(detail, "Secret restricted quote")
        self.assertContains(detail, "Bằng chứng trích đoạn bị hạn chế theo quyền nguồn.")

    def test_failed_not_relevant_uncertain_and_hash_mismatch_states(self):
        failed_art = self._make_article(self.open_source, "failed-1", content_hash="c" * 64)
        self._make_analysis(failed_art, NewsAnalysisAttempt.Status.FAILED, result=None, error_code="provider_error")
        self.assertEqual(
            self.client.get(reverse("news-api-detail", args=[failed_art.pk])).json()["analysis_status"],
            "failed",
        )
        self.assertIsNone(self.client.get(reverse("news-api-detail", args=[failed_art.pk])).json()["analysis"])
        self.assertContains(self.client.get(reverse("news-detail", args=[failed_art.pk])), "Phân tích AI thất bại")

        nr_art = self._make_article(self.open_source, "nr-1", content_hash="d" * 64)
        self._make_analysis(nr_art, NewsAnalysisAttempt.Status.SUCCEEDED, result={"relevant": False, "evidence": []})
        self.assertEqual(
            self.client.get(reverse("news-api-detail", args=[nr_art.pk])).json()["analysis_status"],
            "not_relevant",
        )
        self.assertContains(self.client.get(reverse("news-detail", args=[nr_art.pk])), "Không liên quan (AI)")

        unc_art = self._make_article(self.open_source, "unc-1", content_hash="e" * 64)
        self._make_analysis(unc_art, NewsAnalysisAttempt.Status.SUCCEEDED, result={"relevant": None, "evidence": []})
        self.assertEqual(
            self.client.get(reverse("news-api-detail", args=[unc_art.pk])).json()["analysis_status"],
            "uncertain",
        )
        self.assertContains(self.client.get(reverse("news-detail", args=[unc_art.pk])), "Chưa chắc chắn (AI)")

        stale_art = self._make_article(self.open_source, "stale-1", content_hash="f" * 64)
        self._make_analysis(
            stale_art,
            NewsAnalysisAttempt.Status.SUCCEEDED,
            result={"relevant": True},
            content_hash="0" * 64,
        )
        self.assertEqual(
            self.client.get(reverse("news-api-detail", args=[stale_art.pk])).json()["analysis_status"],
            "not_analyzed",
        )
        self.assertContains(self.client.get(reverse("news-detail", args=[stale_art.pk])), "Chưa phân tích AI")

    def test_html_entity_unescaped_and_world_bank_okr_url_allowed(self):
        noaa = Source.objects.create(code="noaa_climate_gov", name="NOAA")
        art_noaa = self._make_article(noaa, "enso-guide", grant_excerpt=False)
        art_noaa.title = "A &#039;Hitchhiker&#039;s Guide&#039; to ENSO"
        art_noaa.original_url = "https://www.climate.gov/news-features/blogs/enso/guide"
        art_noaa.save(update_fields=["title", "original_url"])
        listing = self.client.get(reverse("news-list"))
        self.assertContains(listing, "A &#x27;Hitchhiker&#x27;s Guide&#x27; to ENSO")
        self.assertNotContains(listing, "&amp;#039;")

        wb = self._make_article(self.open_source, "10986/45735", grant_excerpt=False)
        wb.original_url = "https://openknowledge.worldbank.org/handle/10986/45735"
        wb.save(update_fields=["original_url"])
        detail = self.client.get(reverse("news-detail", args=[wb.pk]))
        self.assertContains(detail, 'href="https://openknowledge.worldbank.org/handle/10986/45735"')
