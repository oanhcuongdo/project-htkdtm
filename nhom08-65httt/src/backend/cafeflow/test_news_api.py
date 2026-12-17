from datetime import UTC, datetime, timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.roles import ADMIN_GROUP, ANALYST_GROUP
from market.models import NewsArticle, Source


class NewsAPITests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.analyst = cls.make_user("analyst", ANALYST_GROUP)
        cls.admin = cls.make_user("admin", ADMIN_GROUP)
        cls.visitor = cls.make_user("visitor")
        cls.giacaphe = Source.objects.create(code="giacaphe", name="Giacaphe")
        cls.other = Source.objects.create(code="other-source", name="Other Source")
        cls.sample_time = datetime(2026, 12, 1, 17, tzinfo=UTC)
        cls.latest = cls.make_article(
            cls.giacaphe, "robusta", title="Robusta prices",
            published_at=cls.sample_time, content_excerpt="Market update", topic="price",
        )
        cls.older = cls.make_article(
            cls.giacaphe, "older", title="Coffee supply",
            published_at=cls.sample_time - timedelta(seconds=1), content_excerpt="Robusta stocks", topic="supply",
        )
        cls.extra_source = cls.make_article(
            cls.other, "other", title="Robusta daily", published_at=cls.sample_time, topic="price",
        )
        cls.partial = cls.make_article(
            cls.giacaphe, "partial", quality_status=NewsArticle.QualityStatus.PARTIAL,
        )
        cls.hidden = cls.make_article(cls.giacaphe, "hidden", quality_status="review")

    @classmethod
    def make_user(cls, username, role=None):
        user = get_user_model().objects.create_user(username=username)
        if role:
            user.groups.add(Group.objects.get_or_create(name=role)[0])
        return user

    @classmethod
    def make_article(cls, source, slug, **changes):
        hostname = "giacaphe.com" if source.code == "giacaphe" else "example.test"
        defaults = {
            "original_url": f"https://{hostname}/{slug}",
            "title": "Coffee news",
            "published_at": None,
            "collected_at": cls.sample_time + timedelta(hours=5),
            "content_hash": "a" * 64,
            "quality_status": NewsArticle.QualityStatus.VALID,
        }
        return NewsArticle.objects.create(source=source, **(defaults | changes))

    def setUp(self):
        self.client = APIClient()
        self.client.force_login(self.analyst)
        self.list_url = reverse("news-api-list")

    def detail_url(self, article_id):
        return reverse("news-api-detail", args=[article_id])

    def test_role_required_on_both_routes(self):
        urls = (self.list_url, self.detail_url(self.latest.pk))
        for user in (None, self.visitor):
            self.client.logout()
            if user:
                self.client.force_login(user)
            for url in urls:
                with self.subTest(user=user, url=url):
                    response = self.client.get(url)
                    self.assertEqual(response.status_code, 403)
                    self.assertEqual(response.json()["fields"], {})
                    self.assertNotIn("title", response.json())
        for user in (self.analyst, self.admin):
            self.client.force_login(user)
            for url in urls:
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_article_projection_and_missing_metadata(self):
        article = self.client.get(self.detail_url(self.latest.pk)).json()
        self.assertEqual(article["source"], "giacaphe")
        self.assertEqual(article["source_name"], "Giacaphe")
        self.assertEqual(article["source_url"], self.latest.original_url)
        self.assertEqual(article["excerpt"], "")
        self.assertEqual(article["topics"], ["price"])
        self.assertEqual(article["published_at"], "2026-12-02T00:00:00+07:00")
        self.assertNotIn("content_hash", article)
        self.assertNotIn("original_url", article)

        article = self.client.get(self.detail_url(self.partial.pk)).json()
        self.assertIsNone(article["published_at"])
        self.assertIsNotNone(article["collected_at"])
        self.assertEqual(article["analysis_status"], "not_analyzed")
        self.assertIsNone(article["analysis"])
        self.assertEqual(article["topics"], [])
        self.assertEqual(article["excerpt"], "")
        self.assertEqual(article["quality_status"], "partial")

    def test_url_validation_is_shared_with_news_pages(self):
        for slug, url in (
            ("script", "javascript:alert(1)"),
            ("credentials", "https://user:password@giacaphe.com/news"),
            ("host-spoof", "https://giacaphe.com.example.test/news"),
            ("empty", ""),
        ):
            article = self.make_article(self.giacaphe, slug, original_url=url)
            with self.subTest(slug=slug):
                response = self.client.get(self.detail_url(article.pk))
                self.assertEqual(response.status_code, 200)
                self.assertIsNone(response.json()["source_url"])

    def test_filters_combine_and_search_uses_title_only(self):
        results = self.client.get(
            self.list_url, {"q": " SUPPLY ", "source": "giacaphe", "topic": "supply"},
        ).json()["results"]
        self.assertEqual([item["id"] for item in results], [self.older.pk])
        self.assertEqual(self.client.get(self.list_url, {"q": "Robusta stocks"}).json()["count"], 0)
        results = self.client.get(self.list_url, {"source": "unknown"}).json()
        self.assertEqual(results, {"count": 0, "next": None, "previous": None, "results": []})

    def test_date_filters_use_vietnam_days_and_exclude_undated_articles(self):
        with timezone.override("UTC"):
            response = self.client.get(self.list_url, {"published_from": "2026-12-02", "published_to": "2026-12-02"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            [item["id"] for item in response.json()["results"]], [self.extra_source.pk, self.latest.pk],
        )
        older = self.client.get(self.list_url, {"published_to": "2026-12-01"}).json()["results"]
        self.assertEqual([item["id"] for item in older], [self.older.pk])

    def test_invalid_filters_return_field_errors(self):
        for data, field in (
            ({"published_from": "2026-02-30"}, "published_from"),
            ({"published_from": "2026-12-03", "published_to": "2026-12-02"}, "published_to"),
            ({"q": "x" * 201}, "q"),
            ({"source": "invalid source!"}, "source"),
        ):
            with self.subTest(field=field, data=data):
                response = self.client.get(self.list_url, data)
                self.assertEqual(response.status_code, 400)
                self.assertEqual(response.json()["code"], "validation_error")
                self.assertIn(field, response.json()["fields"])

    def test_unavailable_details_and_write_methods(self):
        for article_id in (self.hidden.pk, 999999, 2**63):
            response = self.client.get(self.detail_url(article_id))
            self.assertEqual(response.status_code, 404)
            self.assertEqual(response.json()["code"], "not_found")
        self.assertEqual(self.client.post(self.list_url, {}, format="json").status_code, 405)
        self.assertEqual(self.client.patch(self.detail_url(self.latest.pk), {}, format="json").status_code, 405)

    def test_pagination_and_stable_order(self):
        for index in range(23):
            self.make_article(self.giacaphe, f"page-{index}", published_at=self.sample_time)

        page_one = self.client.get(self.list_url).json()
        page_two = self.client.get(self.list_url, {"page": 2}).json()
        self.assertEqual(page_one["count"], 27)
        self.assertEqual(len(page_one["results"]), 25)
        self.assertTrue(page_one["next"].endswith("?page=2"))
        self.assertIsNone(page_one["previous"])
        self.assertEqual([item["id"] for item in page_two["results"]], [self.older.pk, self.partial.pk])
        self.assertEqual(self.client.get(self.list_url, {"page": 3}).status_code, 404)
