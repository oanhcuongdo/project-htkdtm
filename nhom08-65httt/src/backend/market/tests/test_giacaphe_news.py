from datetime import datetime, timezone
from django.test import SimpleTestCase

from market.giacaphe_news import parse_feed


class GiacapheNewsParserTests(SimpleTestCase):
    def test_extracts_metadata_and_ignores_description_and_article_body(self):
        feed = b"""<?xml version="1.0"?>
        <rss version="2.0" xmlns:content="http://purl.org/rss/1.0/modules/content/">
          <channel><item>
            <title>Coffee market update</title>
            <link>https://giacaphe.com/market-update/</link>
            <pubDate>Fri, 04 Dec 2026 09:00:00 +0000</pubDate>
            <category>Market</category>
            <description><![CDATA[Publisher-provided short summary.]]></description>
            <content:encoded><![CDATA[Full article body must not be imported.]]></content:encoded>
          </item></channel>
        </rss>"""

        items, issues = parse_feed(feed)

        self.assertEqual(issues, [])
        self.assertEqual(len(items), 1)
        item = items[0]
        self.assertEqual(item.title, "Coffee market update")
        self.assertEqual(item.original_url, "https://giacaphe.com/market-update/")
        self.assertEqual(item.published_at, datetime(2026, 12, 4, 9, tzinfo=timezone.utc))
        self.assertEqual(item.topic, "Market")
        self.assertEqual(item.content_excerpt, "")
        self.assertEqual(item.quality_status, "valid")
        self.assertNotIn("Publisher-provided short summary", repr(item))
        self.assertNotIn("Full article body", repr(item))
        self.assertEqual(len(item.content_hash), 64)

    def test_summary_keeps_facts_and_excludes_repeated_title_and_footer(self):
        feed = """<rss><channel><item>
          <title>Market update</title><link>https://giacaphe.com/market-update/</link>
          <description><![CDATA[
            <p>Market update</p>
            <p>Shipments rose 15% in November.</p>
            <p>Supply is expected to tighten in January.</p>
            <p>The post <a href="#">Market update</a> appeared first on Giacaphe.</p>
          ]]></description>
        </item></channel></rss>"""
        items, issues = parse_feed(feed.encode(), include_description=True)
        self.assertFalse(issues)
        self.assertEqual(
            items[0].content_excerpt,
            "Shipments rose 15% in November.\n\nSupply is expected to tighten in January.",
        )

    def test_missing_publication_date_is_partial_not_valid(self):
        feed = b"""<rss><channel><item>
          <title>Coffee update</title>
          <link>https://giacaphe.com/update/</link>
          <category>Market</category>
        </item></channel></rss>"""

        items, issues = parse_feed(feed)

        self.assertEqual(issues, [])
        self.assertEqual(len(items), 1)
        self.assertIsNone(items[0].published_at)
        self.assertEqual(items[0].content_excerpt, "")
        self.assertEqual(items[0].quality_status, "partial")

    def test_rejects_missing_metadata_unsafe_url_and_duplicate_urls(self):
        feed = b"""<rss><channel>
          <item><link>https://giacaphe.com/no-title/</link></item>
          <item><title>Foreign article</title><link>https://example.org/story/</link></item>
          <item><title>Valid article</title><link>https://giacaphe.com/same/</link></item>
          <item><title>Duplicate article</title><link>https://giacaphe.com/same/</link></item>
        </channel></rss>"""

        items, issues = parse_feed(feed)

        self.assertEqual(len(items), 1)
        self.assertEqual(len(issues), 3)
        self.assertEqual(
            {reason for _, reason in issues},
            {
                "RSS item has no title",
                "RSS item has a missing or non-Giacaphe article URL",
                "Duplicate article URL in the RSS feed",
            },
        )

    def test_rejects_malformed_xml_and_document_type(self):
        with self.assertRaisesMessage(ValueError, "not valid XML"):
            parse_feed(b"<rss><channel><item></channel></rss>")
        with self.assertRaisesMessage(ValueError, "prohibited document type"):
            parse_feed(b"<!DOCTYPE rss [<!ENTITY x SYSTEM 'file:///etc/passwd'>]><rss/>")
