from unittest.mock import MagicMock, patch

import requests
from django.test import TestCase, override_settings

from market.models import CollectionRun, NewsArticle, QualityIssue
from market.news_collection import collect_giacaphe_news


VALID_FEED = b"""<rss version="2.0"><channel><item>
  <title>Coffee market update</title>
  <link>https://giacaphe.com/market-update/</link>
  <pubDate>Fri, 04 Dec 2026 09:00:00 +0000</pubDate>
  <category>Market</category>
  <description>Publisher summary</description>
</item></channel></rss>"""


def mock_session(payload, *, status=200, error=None):
    response = MagicMock()
    response.status_code = status
    response.raise_for_status.side_effect = error
    response.iter_content.return_value = [payload]
    response.__enter__.return_value = response
    response.__exit__.return_value = False
    session = MagicMock()
    session.__enter__.return_value = session
    session.__exit__.return_value = False
    session.get.return_value = response
    return session


class GiacapheNewsCollectionTests(TestCase):
    def test_repeated_collection_creates_once_and_updates_unchanged_count(self):
        with patch("market.news_collection.requests.Session", return_value=mock_session(VALID_FEED)):
            first = collect_giacaphe_news()
        with patch("market.news_collection.requests.Session", return_value=mock_session(VALID_FEED)):
            second = collect_giacaphe_news()

        self.assertEqual(first.status, CollectionRun.Status.SUCCEEDED)
        self.assertEqual((first.rows_received, first.created_count, first.rejected_count), (1, 1, 0))
        self.assertEqual(second.created_count, 0)
        self.assertEqual(second.unchanged_count, 1)
        self.assertEqual(NewsArticle.objects.count(), 1)
        article = NewsArticle.objects.get()
        self.assertEqual(article.quality_status, "valid")
        self.assertEqual(article.content_excerpt, "")

    def test_refresh_clears_an_existing_excerpt_without_changing_schema(self):
        with patch("market.news_collection.requests.Session", return_value=mock_session(VALID_FEED)):
            collect_giacaphe_news()
        article = NewsArticle.objects.get()
        article.content_excerpt = "previously stored excerpt"
        article.save(update_fields=["content_excerpt"])

        with patch("market.news_collection.requests.Session", return_value=mock_session(VALID_FEED)):
            collect_giacaphe_news()

        article.refresh_from_db()
        self.assertEqual(article.content_excerpt, "")

    def test_rss_description_opt_in_sanitizes_updates_and_clears_on_disable(self):
        feed = VALID_FEED.replace(
            b"Publisher summary",
            b"<![CDATA[<p>Publisher summary</p><script>hidden</script> " + b"x" * 1400 + b"]]>",
        )
        with patch("market.news_collection.download_feed", return_value=feed):
            with override_settings(CAFEFLOW_GIACAPHE_RSS_DESCRIPTION_ENABLED=True):
                collect_giacaphe_news()
                article = NewsArticle.objects.get()
                self.assertTrue(article.rss_description.startswith("Publisher summary\n\n"))
                self.assertEqual(len(article.rss_description), 1200)
                self.assertNotIn("hidden", article.rss_description)
                self.assertEqual(article.content_excerpt, "")
                self.assertEqual(collect_giacaphe_news().unchanged_count, 1)
            with override_settings(CAFEFLOW_GIACAPHE_RSS_DESCRIPTION_ENABLED=False):
                self.assertEqual(collect_giacaphe_news().revised_count, 1)

        article.refresh_from_db()
        self.assertEqual(article.rss_description, "")

    def test_missing_publication_date_is_persisted_as_partial(self):
        partial_feed = b"""<rss><channel><item>
          <title>Undated coffee item</title>
          <link>https://giacaphe.com/undated/</link>
        </item></channel></rss>"""
        with patch("market.news_collection.requests.Session", return_value=mock_session(partial_feed)):
            run = collect_giacaphe_news()

        article = NewsArticle.objects.get()
        self.assertEqual(run.created_count, 1)
        self.assertIsNone(article.published_at)
        self.assertEqual(article.quality_status, "partial")

    def test_http_error_is_recorded_without_raw_exception_text(self):
        error = requests.HTTPError("private response detail")
        with patch(
            "market.news_collection.requests.Session",
            return_value=mock_session(b"", status=503, error=error),
        ), self.assertRaises(requests.HTTPError):
            collect_giacaphe_news()

        run = CollectionRun.objects.get()
        self.assertEqual(run.status, CollectionRun.Status.FAILED)
        self.assertEqual(run.http_status, 503)
        self.assertEqual(run.error, "HTTPError")
        self.assertNotIn("private response detail", run.error)

    def test_malformed_feed_is_failed_and_not_published(self):
        with patch(
            "market.news_collection.requests.Session",
            return_value=mock_session(b"<rss><channel>"),
        ), self.assertRaises(ValueError):
            collect_giacaphe_news()

        run = CollectionRun.objects.get()
        self.assertEqual(run.status, CollectionRun.Status.FAILED)
        self.assertEqual(run.error, "ValueError")
        self.assertEqual(NewsArticle.objects.count(), 0)

    def test_rejected_rows_are_recorded_and_never_published(self):
        unsafe_feed = b"""<rss><channel><item>
          <title>Foreign story</title><link>https://example.org/story/</link>
        </item></channel></rss>"""
        with patch(
            "market.news_collection.requests.Session",
            return_value=mock_session(unsafe_feed),
        ), self.assertRaises(ValueError):
            collect_giacaphe_news()

        run = CollectionRun.objects.get()
        self.assertEqual(run.status, CollectionRun.Status.FAILED)
        self.assertEqual(run.rejected_count, 1)
        self.assertEqual(NewsArticle.objects.count(), 0)
        self.assertEqual(QualityIssue.objects.filter(run=run).count(), 1)
