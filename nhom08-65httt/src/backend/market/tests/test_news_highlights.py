from unittest.mock import patch

from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from market.giacaphe_news import FEED_URL, SOURCE_CODE
from market.models import CollectionRun, NewsArticle, Source
from market.news_highlights import build_run_highlights, fetch_highlights, select_highlights


class HighlightExtractionTests(SimpleTestCase):
    def test_keeps_full_paragraphs_without_headline_or_sidebar(self):
        html = """
        <p>The sidebar numbers 9000 are outside the primary story text.</p>
        <div class="entry-content">
            <p>Coffee output forecast rises for the new season.</p>
            <div><p>Exporters shipped 120000 bags to regional warehouses last month. Several new facilities handled the additional storage during the rainy season.</p></div>
            <p>Independent mills received 150 orders from buyers during the quarter.</p>
        </div>
        <p>Footer promotion outside the main story text.</p>
        """
        result = select_highlights(html, "Coffee output forecast rises for the new season")
        self.assertEqual(result.split("\n\n"), [
            "Exporters shipped 120000 bags to regional warehouses last month. "
            "Several new facilities handled the additional storage during the rainy season.",
            "Independent mills received 150 orders from buyers during the quarter.",
        ])
        self.assertNotIn("Coffee output", result)
        self.assertNotIn("9000", result)
        self.assertNotIn("Footer", result)

    @patch("market.news_highlights.requests.get")
    def test_refuses_unexpected_hosts_and_redirects(self, get):
        self.assertEqual(fetch_highlights("https://evil.giacaphe.com/1/news/", "title"), "")
        self.assertEqual(fetch_highlights("https://giacaphe.com:443/1/news/", "title"), "")
        get.assert_not_called()
        get.return_value.__enter__.return_value.status_code = 302
        self.assertIsNone(fetch_highlights("https://giacaphe.com/1/news/", "title"))
        self.assertFalse(get.call_args.kwargs["allow_redirects"])


class RunHighlightsTests(TestCase):
    def setUp(self):
        source = Source.objects.create(code=SOURCE_CODE, name="Giacaphe")
        now = timezone.now()
        self.run = CollectionRun.objects.create(
            source=source, source_url=FEED_URL, status=CollectionRun.Status.SUCCEEDED,
            collected_at=now, finished_at=now,
        )

    def article(self, number, **overrides):
        return NewsArticle.objects.create(**{
            "source": self.run.source,
            "original_url": f"https://giacaphe.com/{number}/news/",
            "title": "Coffee news",
            "collected_at": self.run.collected_at,
            "published_at": self.run.collected_at,
            "content_hash": str(number) * 64,
            "quality_status": NewsArticle.QualityStatus.VALID,
            **overrides,
        })

    @patch("market.news_highlights.fetch_highlights", side_effect=["Extracted facts", "", None, "Retried facts"])
    def test_remembers_completed_articles_and_retries_failed_fetch(self, fetch):
        saved, empty, failed = (self.article(number) for number in range(1, 4))
        curated = self.article(4, article_highlights="Reviewed notes")
        self.article(5, collected_at=self.run.started_at)
        self.assertEqual(build_run_highlights(self.run), {"checked": 3, "saved": 1, "fetch_failed": 1})
        self.assertEqual(build_run_highlights(self.run), {"checked": 1, "saved": 1, "fetch_failed": 0})
        for article in (saved, empty, failed, curated):
            article.refresh_from_db()
        self.assertEqual(saved.article_highlights, "Extracted facts")
        self.assertTrue(empty.highlights_checked_hash)
        self.assertEqual(failed.article_highlights, "Retried facts")
        self.assertEqual(curated.article_highlights, "Reviewed notes")
        self.assertEqual(fetch.call_count, 4)

    @patch("market.news_highlights.fetch_highlights", return_value="Complete paragraph with its last sentence.")
    def test_replaces_legacy_automatic_excerpt_once_and_preserves_reviewed_notes(self, fetch):
        legacy = self.article(1, article_highlights="Truncated...", highlights_checked_hash="1" * 64)
        self.article(2, article_highlights="Reviewed notes")
        self.assertEqual(build_run_highlights(self.run), {"checked": 1, "saved": 1, "fetch_failed": 0})
        legacy.refresh_from_db()
        self.assertEqual(legacy.article_highlights, "Complete paragraph with its last sentence.")
        self.assertNotEqual(legacy.highlights_checked_hash, legacy.content_hash)
        self.assertEqual(build_run_highlights(self.run), {"checked": 0, "saved": 0, "fetch_failed": 0})
        fetch.assert_called_once()

    @patch.dict("os.environ", {"N8N_INTERNAL_TOKEN": "test-token"})
    @override_settings(CAFEFLOW_GIACAPHE_ARTICLE_HIGHLIGHTS_ENABLED=False)
    @patch("market.internal_views.build_run_highlights")
    def test_endpoint_requires_token_and_respects_feature_flag(self, build):
        url = reverse("internal-giacaphe-news-highlights", args=[self.run.pk])
        self.assertEqual(self.client.post(url, {}, content_type="application/json").status_code, 403)
        headers = {"HTTP_X_INTERNAL_TOKEN": "test-token"}
        response = self.client.post(url, {}, content_type="application/json", **headers)
        self.assertEqual(response.json(), {"run_id": self.run.pk, "status": "disabled"})
        self.run.source_url = "https://example.com/feed"
        self.run.save(update_fields=["source_url"])
        self.assertEqual(self.client.post(url, {}, content_type="application/json", **headers).status_code, 409)
        build.assert_not_called()
