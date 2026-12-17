from datetime import UTC, date, datetime, timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.middleware.csrf import get_token
from django.test import Client, RequestFactory, TestCase, override_settings
from django.urls import reverse

from market.models import CollectionRun, ExchangeRateObservation, PriceObservation, PriceSeries, Source


REFERENCE = datetime(2026, 12, 14, 4, tzinfo=UTC)


@override_settings(CAFEFLOW_ASSISTANT_ENABLED=True,
                   CAFEFLOW_ASSISTANT_ICO_MAX_AGE_DAYS=None, CAFEFLOW_ASSISTANT_VCB_MAX_AGE_HOURS=None)
class AssistantIntegrationReviewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_superuser(username="assistant-review-fixture", email="fixture@example.test")
        cls.ico = Source.objects.create(code="ico", name="ICO")
        cls.vcb = Source.objects.create(code="vietcombank", name="Vietcombank")
        cls.giacaphe = Source.objects.create(code="giacaphe", name="Giacaphe")
        cls.ico_run = cls.make_run(cls.ico, "https://ico.org/documents/ico.pdf?local_metadata=fixture#page=1")
        cls.fx_run = cls.make_run(cls.vcb, "https://portal.vietcombank.com.vn/rates")
        domestic_run = cls.make_run(cls.giacaphe, "https://giacaphe.com/prices")
        robusta = cls.series("robustas", "robusta")
        arabica = cls.series("colombian-milds", "arabica")
        PriceObservation.objects.create(series=robusta, run=cls.ico_run, effective_date=date(2026, 11, 30), value=130)
        cls.latest = PriceObservation.objects.create(
            series=robusta, run=cls.ico_run, effective_date=date(2026, 12, 11), value=145,
        )
        PriceObservation.objects.create(series=arabica, run=cls.ico_run, effective_date=date(2026, 12, 11), value=230)
        domestic = PriceSeries.objects.create(
            source=cls.giacaphe, code="vietnam-national-average", name="National average", commodity="coffee",
            market="vietnam_national_average", price_type="domestic", currency="VND", unit="vnd_per_kg",
        )
        PriceObservation.objects.create(series=domestic, run=domestic_run, effective_date=date(2026, 12, 11), value=91000)
        for currency, kind, value in (
            ("USD", "sell", 26000), ("USD", "cash_buy", 25100), ("USD", "transfer_buy", 25300),
            ("EUR", "sell", 31000),
        ):
            ExchangeRateObservation.objects.create(
                source=cls.vcb, run=cls.fx_run, currency_code=currency, currency_name=currency,
                rate_type=kind, value=value, effective_at=REFERENCE - timedelta(hours=24),
            )

    @classmethod
    def make_run(cls, source, url):
        collected = REFERENCE - timedelta(minutes=15)
        run = CollectionRun.objects.create(
            source=source, source_url=url, status="succeeded", collected_at=collected, finished_at=collected,
        )
        CollectionRun.objects.filter(pk=run.pk).update(started_at=collected - timedelta(minutes=1))
        return run

    @classmethod
    def series(cls, code, commodity):
        return PriceSeries.objects.create(
            source=cls.ico, code=code, name=code, commodity=commodity, market="global", price_type="indicator",
            currency="USD", unit="usd_cent_per_lb",
        )

    def setUp(self):
        self.client = Client(enforce_csrf_checks=True)
        self.client.force_login(self.user)
        request = RequestFactory().get("/")
        self.token = get_token(request)
        self.client.cookies["csrftoken"] = request.META["CSRF_COOKIE"]

    def ask(self, question):
        with patch("cafeflow.assistant_views.timezone.now", return_value=REFERENCE):
            response = self.client.post(
                reverse("assistant-query-api"), {"question": question},
                content_type="application/json", HTTP_X_CSRFTOKEN=self.token,
            )
        self.assertEqual(response.status_code, 200)
        self.assertIn("private", response["Cache-Control"])
        self.assertIn("no-store", response["Cache-Control"])
        return response.json()

    def test_ambiguous_arabica_cannot_silently_return_robusta(self):
        result = self.ask("Arabica coffee price")
        self.assertEqual(result["reason_code"], "ambiguous_coffee_series")
        self.assertEqual(result["status"], "needs_clarification")
        self.assertEqual(result["evidence"], [])
        self.assertEqual(self.ask("ICO Colombian Milds Arabica coffee price")["evidence"][0]["value"], "230.0000")
        with patch("cafeflow.assistant_views.timezone.now", return_value=REFERENCE):
            page = self.client.post(
                reverse("assistant-page"), {"question": "Giá cà phê Robusta ICO mới nhất"},
                HTTP_X_CSRFTOKEN=self.token,
            )
        self.assertContains(page, "145.0000")
        self.assertContains(page, "https://ico.org/documents/ico.pdf")
        self.assertNotContains(page, "local_metadata")
        self.assertIn("no-store", page["Cache-Control"])

    def test_price_periods_do_not_fall_back_to_latest(self):
        for question, expected in (
            ("Giá cà phê Robustas mới nhất", "2026-12-11"),
            ("ICO coffee price last month", "2026-11-30"),
            ("Giá cà phê ICO tháng trước", "2026-11-30"),
            ("ICO coffee price on 2026-11-30", "2026-11-30"),
        ):
            with self.subTest(question=question):
                self.assertEqual(self.ask(question)["evidence"][0]["observed_at"], expected)
        self.assertEqual(self.ask("ICO coffee price yesterday")["data_status"], "no_data")
        self.assertEqual(self.ask("ICO coffee price last week")["reason_code"], "unsupported_period")
        self.assertEqual(self.ask("ICO coffee price on 10 May")["reason_code"], "unsupported_period")

    def test_specific_fx_rate_type_and_currency(self):
        for question, kind, value in (
            ("Vietcombank USD/VND sell exchange rate", "sell", "26000.0000"),
            ("Tỷ giá USD/VND mua tiền mặt Vietcombank", "cash_buy", "25100.0000"),
            ("Tỷ giá USD mua chuyển khoản", "transfer_buy", "25300.0000"),
            ("Tỷ giá đô la Mỹ bán", "sell", "26000.0000"),
        ):
            with self.subTest(question=question):
                result = self.ask(question)
                self.assertEqual(len(result["evidence"]), 1)
                self.assertEqual(result["evidence"][0]["attributes"]["rate_type"], kind)
                self.assertEqual(result["evidence"][0]["value"], value)
        self.assertEqual(self.ask("EUR/USD exchange rate")["reason_code"], "unsupported_currency_pair")
        self.assertEqual(self.ask("BIDV USD exchange rate")["reason_code"], "unsupported_source")

    def test_domestic_requires_an_exact_supported_benchmark(self):
        z = self.ask("Giá cà phê nội địa bình quân Việt Nam Giacaphe")
        self.assertEqual(z["evidence"][0]["unit"], "vnd_per_kg")
        self.assertEqual(z["evidence"][0]["source"], "Giacaphe")
        self.assertEqual(self.ask("Giá cà phê nội địa Đắk Lắk")["reason_code"], "ambiguous_coffee_series")
        self.assertEqual(self.ask("Robusta London coffee price")["reason_code"], "ambiguous_coffee_series")

    def test_evidence_is_scoped_representative_and_traces_run_and_reference(self):
        data = self.ask("How recent is ICO data freshness?")
        self.assertEqual(data["as_of"], "2026-12-14T04:00:00Z")
        self.assertTrue(all(row["source"] == "ICO" for row in data["evidence"]))
        run = next(row for row in data["evidence"] if row["unit"] is None)
        self.assertEqual(run["record_id"], self.ico_run.pk)
        self.assertIsNone(run["observed_at"])
        self.assertIsNone(run["source_url"])
        prices = [row for row in data["evidence"] if row["unit"]]
        self.assertEqual(len(prices), 2)
        self.assertEqual({r["observed_at"] for r in prices}, {"2026-12-11"})
        self.assertEqual({r["source_url"] for r in prices}, {"https://ico.org/documents/ico.pdf"})
        self.assertIn("threshold_unconfigured", data["warnings"])

    def test_explicit_freshness_threshold_at_and_beyond_boundary(self):
        prompt = "ICO coffee price"
        self.assertEqual(self.ask(prompt)["evidence"][0]["freshness_status"], "threshold_unconfigured")
        with override_settings(CAFEFLOW_ASSISTANT_ICO_MAX_AGE_DAYS="3"):
            self.assertEqual(self.ask(prompt)["evidence"][0]["freshness_status"], "within_threshold")
        with override_settings(CAFEFLOW_ASSISTANT_ICO_MAX_AGE_DAYS="2"):
            self.assertEqual(self.ask(prompt)["evidence"][0]["freshness_status"], "stale")
        with override_settings(CAFEFLOW_ASSISTANT_VCB_MAX_AGE_HOURS="24"):
            self.assertEqual(self.ask("USD sell exchange rate")["evidence"][0]["freshness_status"], "within_threshold")
        with override_settings(CAFEFLOW_ASSISTANT_VCB_MAX_AGE_HOURS="23"):
            self.assertEqual(self.ask("USD sell exchange rate")["evidence"][0]["freshness_status"], "stale")

    @override_settings(CAFEFLOW_ASSISTANT_ENABLED=False)
    def test_disabled_flag_covers_api_html_and_navigation(self):
        page = reverse("assistant-page")
        with patch("cafeflow.assistant_views.fetch_assistant_data") as retrieve, patch(
            "cafeflow.assistant_views.get_assistant_llm_service",
        ) as model:
            self.assertEqual(self.client.get(page).status_code, 404)
            self.assertEqual(self.client.post(page, {"question": "ICO price"}, HTTP_X_CSRFTOKEN=self.token).status_code, 404)
            result = self.client.post(reverse("assistant-query-api"),
                                      {"question": "ICO price"}, content_type="application/json")
            self.assertEqual(result.status_code, 404)
            self.assertEqual(result.json()["code"], "assistant_disabled")
            self.assertIn("no-store", result["Cache-Control"])
            self.assertNotContains(self.client.get("/"), f'href="{page}"')
            retrieve.assert_not_called()
            model.assert_not_called()

    def test_news_is_labeled_fixture_and_read_only(self):
        from alerts.models import AlertEvent
        from market.models import MarketBrief
        from procurement.models import PurchasePlan

        models = (CollectionRun, PriceObservation, ExchangeRateObservation, AlertEvent, MarketBrief, PurchasePlan)
        before = [model.objects.count() for model in models]
        result = self.ask("Market news")
        self.assertEqual(result["data_status"], "fixture")
        self.assertIn("fixture_only", result["warnings"])
        self.assertIsNone(result["evidence"][0]["observed_at"])
        self.ask("ICO coffee price")
        self.assertEqual([model.objects.count() for model in models], before)
