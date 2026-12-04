from datetime import date, datetime, timezone as dt_timezone
from decimal import Decimal
from pathlib import Path
from unittest.mock import MagicMock, patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase, TestCase

from market import giacaphe
from market.giacaphe_collection import collect_giacaphe
from market.models import CollectionRun, PriceObservation, PriceSeries, RawDocument, Source


FIXTURES = Path(__file__).parent / "fixtures"
DAILY_HTML = (FIXTURES / "giacaphe_daily.html").read_text(encoding="utf-8")
REGION_HTML = (FIXTURES / "giacaphe_region.html").read_text(encoding="utf-8")


class GiacapheParserTests(SimpleTestCase):
    def test_daily_parser_separates_domestic_and_republished_futures(self):
        prices, issues = giacaphe.parse_daily_page(
            DAILY_HTML,
            expected_date=date(2026, 11, 28),
        )

        domestic = [price for price in prices if price.price_type == "domestic"]
        futures = [price for price in prices if price.price_type == "futures_republished"]
        london = next(price for price in futures if price.market == "ice_london")
        new_york = next(price for price in futures if price.market == "ice_new_york")

        self.assertEqual(len(domestic), 3)
        self.assertEqual(len(futures), 4)
        self.assertEqual(next(price for price in domestic if price.market == "vietnam_national_average").value,
                         Decimal("72800"))
        self.assertEqual(london.contract_code, "01/27")
        self.assertEqual(london.value, Decimal("2946"))
        self.assertEqual(london.unit, "usd_per_tonne")
        self.assertEqual(new_york.value, Decimal("275.55"))
        self.assertEqual(new_york.unit, "usd_cent_per_lb_futures")
        self.assertEqual(issues, [])

    def test_regional_parser_keeps_real_prices_and_rejects_blank_cells(self):
        prices, issues = giacaphe.parse_regional_page(REGION_HTML, "lam-dong")

        self.assertEqual(len(prices), 2)
        self.assertEqual(prices[0].effective_date, date(2026, 11, 28))
        self.assertEqual(prices[0].value, Decimal("72000"))
        self.assertEqual(prices[1].effective_date, date(2026, 11, 27))
        self.assertEqual(issues[0][1], "Missing domestic price for Lâm Đồng")

    def test_archive_date_must_match_page_date(self):
        with self.assertRaisesMessage(ValueError, "does not match requested date"):
            giacaphe.parse_daily_page(DAILY_HTML, expected_date=date(2026, 11, 27))


class GiacapheCollectionTests(TestCase):
    source_url = giacaphe.LATEST_URL

    def _mock_download(self, html):
        response = MagicMock()
        response.status_code = 200
        response.iter_content.return_value = [html.encode("utf-8")]
        response.__enter__.return_value = response
        response.__exit__.return_value = False

        session = MagicMock()
        session.__enter__.return_value = session
        session.__exit__.return_value = False
        session.get.return_value = response
        return patch("market.giacaphe_collection.requests.Session", return_value=session)

    def test_repeated_collection_does_not_create_duplicate_prices_or_raw_pages(self):
        with self._mock_download(DAILY_HTML):
            first = collect_giacaphe(self.source_url)
        with self._mock_download(DAILY_HTML):
            second = collect_giacaphe(self.source_url)

        self.assertEqual(first.status, CollectionRun.Status.SUCCEEDED)
        self.assertEqual(second.created_count, 0)
        self.assertEqual(second.revised_count, 0)
        self.assertEqual(second.unchanged_count, first.created_count)
        self.assertEqual(first.raw_document_id, second.raw_document_id)
        self.assertEqual(RawDocument.objects.count(), 1)
        self.assertEqual(PriceObservation.objects.filter(is_current=True).count(), first.created_count)
        self.assertEqual(
            PriceSeries.objects.filter(price_type=PriceSeries.PriceType.DOMESTIC).count(), 3
        )
        self.assertEqual(
            PriceSeries.objects.filter(price_type=PriceSeries.PriceType.FUTURES_REPUBLISHED).count(), 4
        )

    def test_changed_published_price_creates_revision_and_keeps_history(self):
        with self._mock_download(DAILY_HTML):
            collect_giacaphe(self.source_url)
        updated_html = DAILY_HTML.replace("2,946", "2,947")
        with self._mock_download(updated_html):
            revised_run = collect_giacaphe(self.source_url)

        series = PriceSeries.objects.get(source__code="giacaphe", code="ice-london-robusta-2027-01")
        observations = PriceObservation.objects.filter(series=series).order_by("revision")
        self.assertEqual(list(observations.values_list("revision", "value", "is_current")), [
            (1, Decimal("2946"), False),
            (2, Decimal("2947"), True),
        ])
        self.assertEqual(revised_run.revised_count, 1)

    def test_arbitrary_source_host_is_rejected(self):
        with self.assertRaisesMessage(ValueError, "only accepts HTTPS URLs on giacaphe.com"):
            collect_giacaphe("https://example.com/daily")


class CollectGiacapheCommandTests(SimpleTestCase):
    def test_future_date_is_rejected(self):
        with (
            patch("market.management.commands.collect_giacaphe.timezone.localdate",
                  return_value=date(2026, 11, 29)),
            self.assertRaisesMessage(CommandError, "--date cannot be in the future"),
        ):
            call_command("collect_giacaphe", "--date", "2026-11-30")
