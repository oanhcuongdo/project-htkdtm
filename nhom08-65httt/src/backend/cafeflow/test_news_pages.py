from datetime import UTC, datetime

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.db import DatabaseError, connection
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from accounts.roles import ADMIN_GROUP, ANALYST_GROUP
from market.models import NewsArticle, Source
from market.open_data_import import import_verified_news_corpus


class NewsPagesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.giacaphe = Source.objects.create(code="giacaphe", name="Giacaphe.com")
        cls.other_source = Source.objects.create(code="partner", name="Partner")
        group, _ = Group.objects.get_or_create(name=ANALYST_GROUP)
        cls.analyst = get_user_model().objects.create_user(username="news-analyst")
        cls.analyst.groups.add(group)

    def setUp(self):
        self.client.force_login(self.analyst)

    def article(self, url, **fields):
        defaults = {
            "source": self.giacaphe,
            "title": "Bản tin cà phê",
            "topic": "Thị trường",
            "content_excerpt": "Trích đoạn kiểm thử",
            "published_at": datetime(2026, 11, 26, 18, tzinfo=UTC),
            "collected_at": datetime(2026, 11, 27, 1, tzinfo=UTC),
            "content_hash": "a" * 64,
            "quality_status": NewsArticle.QualityStatus.VALID,
        }
        return NewsArticle.objects.create(original_url=url, **(defaults | fields))

    def detail(self, article):
        return self.client.get(reverse("news-detail", args=[article.pk]))

    def test_list_and_detail_show_metadata_and_separate_ai_status(self):
        article = self.article("https://giacaphe.com/fixture/")
        listing = self.client.get(reverse("news-list"))
        self.assertContains(listing, reverse("news-detail", args=[article.pk]))
        detail = self.detail(article)
        for response in (listing, detail):
            for value in ("Giacaphe.com", "Thị trường", "Đủ metadata", "Chưa phân tích AI"):
                self.assertContains(response, value)
            self.assertNotContains(response, article.content_excerpt)
        self.assertNotContains(detail, "Tóm tắt")
        self.assertContains(detail, "27/11/2026 01:00")
        self.assertContains(detail, "27/11/2026 08:00")

    def test_rss_description_appears_only_on_detail_when_enabled(self):
        article = self.article("https://giacaphe.com/summary/", rss_description="Publisher brief")
        other = self.article("https://partner.example/story/", source=self.other_source,
                             rss_description="Other provider description")
        with self.settings(CAFEFLOW_GIACAPHE_RSS_DESCRIPTION_ENABLED=False):
            self.assertNotContains(self.client.get(reverse("news-list")), "Publisher brief")
            self.assertNotContains(self.detail(article), "Publisher brief")

        with self.settings(CAFEFLOW_GIACAPHE_RSS_DESCRIPTION_ENABLED=True):
            listing = self.client.get(reverse("news-list"))
            self.assertNotContains(listing, "Publisher brief")
            self.assertNotContains(listing, "Other provider description")
            self.assertContains(self.detail(article), "Publisher brief")
            self.assertNotContains(self.detail(other), "Other provider description")

    @override_settings(
        CAFEFLOW_GIACAPHE_RSS_DESCRIPTION_ENABLED=True,
        CAFEFLOW_GIACAPHE_ARTICLE_HIGHLIGHTS_ENABLED=True,
    )
    def test_detail_prefers_reviewed_highlights_to_rss_description(self):
        article = self.article("https://giacaphe.com/highlights/",
                               rss_description="Publisher feed", article_highlights="Reviewed facts")
        self.assertContains(self.detail(article), "Reviewed facts")
        self.assertNotContains(self.detail(article), "Publisher feed")
        self.assertNotContains(self.client.get(reverse("news-list")), "Reviewed facts")

    def test_news_list_mobile_card_labels_keep_detail_link_and_long_title(self):
        title = "Giá cà phê và triển vọng thị trường " * 8
        article = self.article("https://giacaphe.com/mobile-layout/", title=title)

        response = self.client.get(reverse("news-list"))

        self.assertContains(response, reverse("news-detail", args=[article.pk]))
        self.assertContains(response, title)
        for label in (
            "Tiêu đề", "Nguồn", "Ngày đăng", "Chủ đề", "Chất lượng dữ liệu", "Phân tích AI",
        ):
            self.assertContains(response, f'data-label="{label}"')

    def test_safe_web_urls_render_with_protected_target(self):
        for url, source in (
            ("https://giacaphe.com/fixture/?a=1&b=2", self.giacaphe),
            ("https://www.giacaphe.com/fixture/", self.giacaphe),
        ):
            with self.subTest(url=url):
                response = self.detail(self.article(url, source=source))
                self.assertContains(response, f'href="{url.replace("&", "&amp;")}"')
                self.assertContains(response, 'target="_blank"')
                self.assertContains(response, 'rel="noopener noreferrer"')

    def test_unknown_sources_do_not_get_external_links(self):
        url = "https://example.org/fixture/"
        response = self.detail(self.article(url, source=self.other_source))
        self.assertContains(response, "Không có liên kết nguồn an toàn.")
        self.assertNotContains(response, "Đọc bài viết gốc")
        self.assertNotContains(response, f'href="{url}"')

    def test_unsafe_urls_have_no_source_link_on_either_page(self):
        for url in (
            "javascript:void(0)", "data:text/plain,example", "file:///tmp/example",
            "//giacaphe.com/fixture/", "/fixture/", "https:///fixture/",
            "https://bad_host.example/fixture/", "https://giacaphe.com:99999/fixture/",
            "https://user:password@giacaphe.com/fixture/", "https://@giacaphe.com/fixture/", "",
            "http://giacaphe.com/fixture/", "https://giacaphe.com.example.org/fixture/",
        ):
            with self.subTest(url=url):
                article = self.article(url)
                detail = self.detail(article)
                self.assertContains(detail, "Không có liên kết nguồn an toàn.")
                self.assertNotContains(detail, "Đọc bài viết gốc")
                self.assertNotContains(detail, f'href="{url}"')
                listing = self.client.get(reverse("news-list"))
                self.assertContains(listing, reverse("news-detail", args=[article.pk]))
                self.assertNotContains(listing, f'href="{url}"')

    def test_article_text_stays_autoescaped(self):
        markup = "<script>fixture</script>"
        article = self.article("https://giacaphe.com/escaped/", title=markup, content_excerpt=markup)
        for response in (self.client.get(reverse("news-list")), self.detail(article)):
            self.assertNotContains(response, markup)
            self.assertContains(response, "&lt;script&gt;fixture&lt;/script&gt;")

    def test_empty_list_and_missing_detail(self):
        response = self.client.get(reverse("news-list"))
        self.assertContains(response, "Chưa có tin thị trường")
        self.assertFalse(response.context["news_items"])
        self.assertEqual(self.client.get(reverse("news-detail", args=[999999])).status_code, 404)

    def test_test_source_articles_are_not_presented_as_market_news(self):
        test_source = Source.objects.create(code="TEST", name="Nguồn kiểm thử")
        article = self.article(
            "https://example.com/test-story/",
            source=test_source,
            title="Bài viết kiểm thử CafeFlow",
        )

        listing = self.client.get(reverse("news-list"))
        detail = self.client.get(reverse("news-detail", args=[article.pk]))
        api = self.client.get(reverse("news-api-list"))

        self.assertNotContains(listing, article.title)
        self.assertEqual(listing.context["news_items"], [])
        self.assertEqual(detail.status_code, 404)
        self.assertEqual(api.json()["count"], 0)

    def test_page_and_api_apply_the_same_role_policy(self):
        article = self.article("https://giacaphe.com/access/")
        pairs = (
            (reverse("news-list"), reverse("news-api-list")),
            (reverse("news-detail", args=[article.pk]), reverse("news-api-detail", args=[article.pk])),
        )
        visitor = Client()
        for page, api in pairs:
            self.assertRedirects(visitor.get(page), f"{reverse('news-login')}?next={page}")
            self.assertEqual(visitor.get(api).status_code, 403)
        for username, role, superuser, status in (
            ("regular", None, False, 403),
            ("admin", ADMIN_GROUP, False, 200),
            ("analyst", ANALYST_GROUP, False, 200),
            ("superuser", None, True, 200),
        ):
            user = get_user_model().objects.create_user(
                username=username, is_superuser=superuser,
            )
            if role:
                user.groups.add(Group.objects.get_or_create(name=role)[0])
            self.client.force_login(user)
            for page, api in pairs:
                with self.subTest(username=username, page=page):
                    response = self.client.get(page)
                    self.assertEqual(response.status_code, status)
                    self.assertIn("no-store", response.headers["Cache-Control"])
                    self.assertEqual(self.client.get(api).status_code, status)
        self.analyst.is_active = False
        self.analyst.save(update_fields=["is_active"])
        self.client.force_login(self.analyst)
        for page, api in pairs:
            self.assertEqual(self.client.get(page).status_code, 302)
            self.assertEqual(self.client.get(api).status_code, 403)

    def test_metadata_filters_search_title_only_and_use_vietnam_dates(self):
        article = self.article(
            "https://giacaphe.com/metadata/",
            title="Coffee outlook",
            topic="market",
            content_excerpt="excerpt-only-marker",
        )
        self.article("https://giacaphe.com/partial/", quality_status="partial", topic="", published_at=None)
        listing = reverse("news-list")
        matched = self.client.get(listing, {
            "q": "OUTLOOK", "source": "giacaphe", "topic": "market",
            "published_from": "2026-11-27", "published_to": "2026-11-27",
        })
        self.assertEqual([item.pk for item in matched.context["news_items"]], [article.pk])
        response = self.client.get(listing, {"q": "excerpt-only-marker"})
        self.assertEqual(list(response.context["news_items"]), [])
        self.assertNotContains(response, "excerpt-only-marker</td>")
        self.assertContains(self.client.get(listing), "Chưa xác định")
        for query in (
            {"published_from": "2026-11-28", "published_to": "2026-11-27"},
            {"published_to": "tomorrow"},
            {"q": "x" * 201},
        ):
            response = self.client.get(listing, query)
            self.assertContains(response, "Bộ lọc không hợp lệ", status_code=400)
            self.assertContains(response, "Kiểm tra từ khóa, nguồn, chủ đề và khoảng ngày đã chọn.", status_code=400)

    def test_pagination_keeps_filter_and_order(self):
        for index in range(16):
            self.article(f"https://giacaphe.com/pages/{index}/", title=f"Coffee {index:02}")
        first = self.client.get(reverse("news-list"), {"q": "Coffee"})
        self.assertEqual(len(first.context["news_items"]), 15)
        self.assertContains(first, 'href="?q=Coffee&amp;source=&amp;topic=&amp;published_from=&amp;published_to=&amp;page=2"')
        second = self.client.get(reverse("news-list"), {"q": "Coffee", "page": "2"})
        self.assertEqual([article.title for article in second.context["news_items"]], ["Coffee 00"])

    def test_storage_error_is_distinct_from_empty_and_is_redacted(self):
        def fail_news_query(execute, sql, params, many, context):
            if '"news_article"' in sql:
                raise DatabaseError("internal detail")
            return execute(sql, params, many, context)

        for url in (reverse("news-list"), reverse("news-detail", args=[1])):
            with connection.execute_wrapper(fail_news_query), self.assertLogs("cafeflow.views") as logs:
                response = self.client.get(url)
            self.assertContains(response, "Không thể tải tin tức", status_code=503)
            self.assertContains(response, "Chưa tải được dữ liệu tin thị trường. Vui lòng thử lại sau.", status_code=503)
            self.assertNotContains(response, "internal detail", status_code=503)
            self.assertNotIn("internal detail", "\n".join(logs.output))

    def test_open_source_excerpt_is_shown_and_escaped_while_giacaphe_remains_hidden(self):
        record = {
            "source_id": "world_bank_okr",
            "original_url": "https://openknowledge.worldbank.org/handle/10986/45735",
            "title": "Commodity Markets Outlook",
            "content_excerpt": "Coffee supply <script>alert('xss')</script> outlook.",
            "raw_sha256": "c" * 64,
            "permission_ref": "test-reviewed-document",
            **dict.fromkeys(("collect_right", "store_right", "display_right", "ai_right"), "ALLOWED"),
        }
        import_verified_news_corpus([record])
        wb_article = NewsArticle.objects.get(original_url=record["original_url"])
        restricted = record | {
            "source_id": "giacaphe",
            "original_url": "https://giacaphe.com/no-open-excerpt/",
            "content_excerpt": "Hidden restricted excerpt",
        }
        import_verified_news_corpus([restricted])
        g_article = NewsArticle.objects.get(original_url=restricted["original_url"])
        r_wb = self.detail(wb_article)
        self.assertContains(r_wb, "Trích đoạn nguồn đủ quyền")
        self.assertContains(r_wb, "&lt;script&gt;alert(&#x27;xss&#x27;)&lt;/script&gt;")
        self.assertNotContains(r_wb, "<script>alert('xss')</script>")
        r_g = self.detail(g_article)
        self.assertNotContains(r_g, "Trích đoạn nguồn đủ quyền")
        self.assertNotContains(r_g, "Hidden restricted excerpt")

    def test_legacy_open_source_article_requires_document_grant(self):
        source = Source.objects.create(code="world_bank_okr", name="World Bank OKR")
        article = self.article("https://openknowledge.worldbank.org/handle/10986/12345", source=source)
        self.assertNotContains(self.detail(article), article.content_excerpt)

    @override_settings(
        CAFEFLOW_GIACAPHE_RSS_DESCRIPTION_ENABLED=False,
        CAFEFLOW_GIACAPHE_ARTICLE_HIGHLIGHTS_ENABLED=False,
    )
    def test_disabled_giacaphe_flags_hide_previously_saved_text(self):
        article = self.article(
            "https://giacaphe.com/retained-fields/",
            rss_description="Retained RSS text", article_highlights="Retained highlights",
        )
        response = self.detail(article)
        self.assertNotContains(response, "Retained RSS text")
        self.assertNotContains(response, "Retained highlights")
