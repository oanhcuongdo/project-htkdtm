from dataclasses import FrozenInstanceError, replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from unittest.mock import patch

from django.db import DatabaseError
from django.test import TestCase

from cafeflow.data_quality_alerts import DataCondition, DataKind, DataQualityRule, evaluate_data_quality
from cafeflow.price_alerts import ThresholdStatus
from market.giacaphe_news import FEED_URL
from market.models import CollectionRun, ExchangeRateObservation, NewsArticle, PriceObservation, PriceSeries, RawDocument, Source


REFERENCE = datetime(2026, 11, 29, 17, tzinfo=UTC)  # Midnight on November 30 in Vietnam.
DAY = date(2026, 11, 26)
PRICE = DataQualityRule(DataCondition.STALE, DataKind.PRICE, "ico", series_code="robustas")
FX = DataQualityRule(DataCondition.STALE, DataKind.FX, "vietcombank", currency_code="USD", rate_type="sell")
NEWS = DataQualityRule(DataCondition.STALE, DataKind.NEWS, "giacaphe")


class DataQualityTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.ico = Source.objects.create(code="ico", name="ICO")
        cls.vcb = Source.objects.create(code="vietcombank", name="Vietcombank")
        cls.giacaphe = Source.objects.create(code="giacaphe", name="Giacaphe")
        cls.series = PriceSeries.objects.create(
            source=cls.ico, code="robustas", currency="USD", unit="usd_cent_per_lb", price_type="indicator",
        )

    def run_for(self, source, *, status="succeeded", url="https://example.org/data", raw=False, collected_at=None):
        document = RawDocument.objects.create(
            source=source, source_url=url, content_hash="a" * 64, payload=b"fixture", first_collected_at=REFERENCE,
        ) if raw else None
        run = CollectionRun.objects.create(
            source=source, status=status, source_url=url, raw_document=document, collected_at=collected_at,
        )
        CollectionRun.objects.filter(pk=run.pk).update(started_at=REFERENCE - timedelta(hours=1))
        return run

    def price(self, *, run=None, series=None, **fields):
        return PriceObservation.objects.create(
            run=run or self.run_for(self.ico), series=series or self.series,
            **({"effective_date": DAY, "value": Decimal("140.27")} | fields),
        )

    def fx(self, *, rate_type="sell", effective_at=None):
        return ExchangeRateObservation.objects.create(
            source=self.vcb, run=self.run_for(self.vcb), rate_type=rate_type, currency_code="USD", currency_name="USD",
            effective_at=effective_at or REFERENCE - timedelta(hours=9, microseconds=1), value=Decimal("26030"),
        )

    def evaluate(self, rule=PRICE, **overrides):
        return evaluate_data_quality(replace(rule, **overrides), evaluated_at=REFERENCE)

    def test_price_boundary_in_days_and_unconfigured_threshold(self):
        price = self.price()
        for threshold, status, reason in (
            (None, ThresholdStatus.UNAVAILABLE, "threshold_unconfigured"),
            (3, ThresholdStatus.MET, "stale"),
            (4, ThresholdStatus.NOT_MET, "within_threshold"),
            (5, ThresholdStatus.NOT_MET, "within_threshold"),
        ):
            with self.subTest(threshold=threshold):
                result = self.evaluate(threshold=threshold)
                self.assertEqual((result.status, result.reason_code), (status, reason))
                self.assertEqual((result.age, result.age_unit), (4, "calendar_days"))
                self.assertEqual(result.evidence.observation_id, price.pk)

    def test_vietnam_calendar_day_changes_at_local_midnight(self):
        self.price()
        rule = replace(PRICE, threshold=3)
        before = evaluate_data_quality(rule, evaluated_at=REFERENCE - timedelta(microseconds=1))
        midnight = evaluate_data_quality(rule, evaluated_at=REFERENCE)
        self.assertEqual((before.age, before.status), (3, ThresholdStatus.NOT_MET))
        self.assertEqual((midnight.age, midnight.status), (4, ThresholdStatus.MET))

    def test_fx_uses_exact_elapsed_time_for_the_selected_rate_type(self):
        fx = self.fx()
        self.fx(rate_type="transfer_buy", effective_at=REFERENCE)
        age = timedelta(hours=9, microseconds=1)
        for threshold, status in (
            (timedelta(hours=9), ThresholdStatus.MET),
            (age, ThresholdStatus.NOT_MET),
            (age + timedelta(microseconds=1), ThresholdStatus.NOT_MET),
        ):
            with self.subTest(threshold=threshold):
                result = self.evaluate(FX, threshold=threshold)
                self.assertEqual((result.status, result.age, result.age_unit), (status, age, "elapsed_duration"))
                self.assertEqual(result.evidence.observation_id, fx.pk)

    def test_threshold_type_and_reference_are_validated(self):
        for rule, invalid_values in (
            (PRICE, (-1, True, 1.5, Decimal("Infinity"), Decimal("NaN"), timedelta(days=1))),
            (FX, (-1, 1, timedelta(seconds=-1), Decimal("Infinity"))),
        ):
            for value in invalid_values:
                with self.subTest(value=value):
                    self.assertEqual(self.evaluate(rule, threshold=value).reason_code, "invalid_threshold")
        naive = evaluate_data_quality(PRICE, evaluated_at=REFERENCE.replace(tzinfo=None))
        self.assertEqual(naive.reason_code, "invalid_evaluation_time")

    def test_missing_data_needs_explicit_due_expectation(self):
        missing = replace(PRICE, condition=DataCondition.MISSING)
        for expected_at, status, reason in (
            (None, ThresholdStatus.UNAVAILABLE, "expectation_unconfigured"),
            (REFERENCE + timedelta(seconds=1), ThresholdStatus.UNAVAILABLE, "expectation_not_due"),
            (REFERENCE, ThresholdStatus.MET, "no_observation"),
        ):
            with self.subTest(expected_at=expected_at):
                result = self.evaluate(missing, expected_at=expected_at)
                self.assertEqual((result.status, result.reason_code), (status, reason))
                self.assertEqual(result.availability_reason, "no_observation")
        self.assertEqual(self.evaluate(threshold=3).reason_code, "no_observation")
        stale = self.evaluate()
        self.assertEqual((stale.status, stale.reason_code, stale.availability_reason),
                         (ThresholdStatus.UNAVAILABLE, "threshold_unconfigured", "no_observation"))

    def test_invalid_or_superseded_rows_do_not_establish_availability(self):
        self.price(is_current=False)
        self.price(run=self.run_for(self.ico, status="failed"), revision=2)
        self.price(run=self.run_for(self.vcb), effective_date=DAY - timedelta(days=1))
        result = self.evaluate(threshold=4)
        self.assertEqual((result.status, result.reason_code), (ThresholdStatus.UNAVAILABLE, "no_valid_observation"))
        result = self.evaluate(condition=DataCondition.MISSING, expected_at=REFERENCE)
        self.assertEqual((result.status, result.reason_code), (ThresholdStatus.MET, "no_valid_observation"))

    def test_future_effective_or_collected_data_are_unavailable(self):
        self.price(effective_date=date(2026, 12, 1))
        self.price(run=self.run_for(self.ico, collected_at=REFERENCE + timedelta(seconds=1)))
        self.fx(effective_at=REFERENCE + timedelta(seconds=1))
        for rule, threshold in ((PRICE, 4), (FX, timedelta(days=1))):
            with self.subTest(kind=rule.kind):
                result = self.evaluate(rule, threshold=threshold)
                self.assertEqual((result.status, result.reason_code), (ThresholdStatus.UNAVAILABLE, "future_observation"))
        result = self.evaluate(condition=DataCondition.MISSING, expected_at=REFERENCE)
        self.assertEqual((result.status, result.reason_code), (ThresholdStatus.UNAVAILABLE, "future_observation"))
        self.assertIsNone(result.latest_run.collected_at)
        self.assertEqual(result.latest_run.status, CollectionRun.Status.RUNNING)

    def test_as_of_reference_excludes_runs_started_or_finished_later(self):
        after = REFERENCE + timedelta(seconds=1)
        started_later = self.run_for(self.ico)
        CollectionRun.objects.filter(pk=started_later.pk).update(started_at=after)
        self.price(run=started_later)
        result = self.evaluate(threshold=4)
        self.assertEqual(result.reason_code, "future_observation")
        self.assertIsNone(result.latest_run)

        finished_later = self.run_for(self.ico, collected_at=REFERENCE)
        CollectionRun.objects.filter(pk=finished_later.pk).update(finished_at=after)
        self.price(run=finished_later, effective_date=DAY - timedelta(days=1))
        result = self.evaluate(threshold=4)
        self.assertEqual(result.reason_code, "future_observation")
        self.assertEqual((result.latest_run.run_id, result.latest_run.status, result.latest_run.collected_at),
                         (finished_later.pk, CollectionRun.Status.RUNNING, REFERENCE))

        previous = self.price(effective_date=DAY - timedelta(days=2))
        result = self.evaluate(threshold=4)
        self.assertEqual(result.status, ThresholdStatus.MET)
        self.assertEqual(result.evidence.observation_id, previous.pk)

    def test_latest_failed_run_preserves_old_valid_observation_and_trace(self):
        row_run = self.run_for(self.ico, raw=True, collected_at=REFERENCE - timedelta(minutes=5))
        price = self.price(run=row_run, revision=2)
        failed = self.run_for(self.ico, status="failed")
        result = self.evaluate(threshold=3, rule_id="test-rule", rule_version="v2")
        self.assertEqual((result.status, result.age), (ThresholdStatus.MET, 4))
        self.assertEqual((result.latest_run.run_id, result.latest_run.status), (failed.pk, "failed"))
        self.assertEqual((result.rule.rule_id, result.rule.rule_version), ("test-rule", "v2"))
        evidence = result.evidence
        self.assertEqual((evidence.observation_id, evidence.revision, evidence.effective_at), (price.pk, 2, DAY))
        self.assertEqual((evidence.run_id, evidence.raw_document_id), (row_run.pk, row_run.raw_document_id))
        self.assertEqual((evidence.collected_at, evidence.content_hash, evidence.source_url),
                         (row_run.collected_at, "a" * 64, row_run.source_url))
        with self.assertRaises(FrozenInstanceError):
            evidence.revision = 9
        self.assertEqual(self.evaluate(condition=DataCondition.MISSING, expected_at=REFERENCE).status, ThresholdStatus.NOT_MET)
        price.refresh_from_db()
        self.assertTrue(price.is_current)
        self.assertEqual(price.revision, 2)

    def test_unknown_unconfigured_and_query_errors_differ_from_missing(self):
        with self.assertNumQueries(0):
            self.assertEqual(self.evaluate(source_code="not-integrated").reason_code, "source_not_integrated")
        self.giacaphe.delete()
        self.assertEqual(self.evaluate(NEWS, threshold=timedelta()).reason_code, "source_unconfigured")
        with patch("cafeflow.data_quality_alerts.PriceObservation.objects.filter", side_effect=DatabaseError("internal-only")):
            result = self.evaluate(threshold=4)
        self.assertEqual((result.status, result.reason_code), (ThresholdStatus.UNAVAILABLE, "query_failed"))
        self.assertNotIn("internal-only", repr(result))
        self.assertTrue(Source.objects.filter(pk=self.ico.pk).exists())

    def test_giacaphe_daily_price_and_news_use_separate_runs_and_clocks(self):
        html_run = self.run_for(self.giacaphe)
        rss_run = self.run_for(self.giacaphe, status="failed", url=FEED_URL)
        series = PriceSeries.objects.create(
            source=self.giacaphe, code="local", currency="VND", unit="vnd_per_kg", price_type="domestic",
        )
        price = self.price(run=html_run, series=series)
        article = NewsArticle.objects.create(
            source=self.giacaphe, original_url="https://giacaphe.com/test", title="Fixture",
            published_at=REFERENCE - timedelta(days=1), collected_at=REFERENCE, quality_status="partial",
            content_hash="b" * 64,
        )
        price_result = self.evaluate(source_code="giacaphe", series_code="local", threshold=4)
        news_result = self.evaluate(NEWS, threshold=timedelta(days=1))
        self.assertEqual((price_result.age, price_result.evidence.observation_id, price_result.latest_run.run_id),
                         (4, price.pk, html_run.pk))
        self.assertEqual((news_result.age, news_result.evidence.observation_id, news_result.latest_run.run_id),
                         (timedelta(days=1), article.pk, rss_run.pk))
        self.assertEqual((news_result.evidence.revision, news_result.evidence.run_id), (None, None))
        self.assertEqual(news_result.evidence.source_url, article.original_url)

    def test_news_without_publication_timestamp_does_not_use_collected_at(self):
        NewsArticle.objects.create(
            source=self.giacaphe, original_url="https://giacaphe.com/test", title="Fixture",
            collected_at=REFERENCE, quality_status="partial", content_hash="b" * 64,
        )
        result = self.evaluate(NEWS, threshold=timedelta())
        self.assertEqual((result.status, result.reason_code), (ThresholdStatus.UNAVAILABLE, "no_valid_observation"))
        self.assertIsNone(result.age)

    def test_malformed_rule_does_not_query_other_streams(self):
        self.price()
        result = self.evaluate(series_code="another-series", condition=DataCondition.MISSING, expected_at=REFERENCE)
        self.assertEqual((result.status, result.reason_code), (ThresholdStatus.MET, "no_observation"))
        with self.assertNumQueries(0):
            self.assertEqual(self.evaluate(FX, rate_type=None).reason_code, "invalid_target")
            self.assertEqual(self.evaluate(condition="unknown").reason_code, "unsupported_rule")
            self.assertEqual(self.evaluate(condition="missing", expected_at=REFERENCE.replace(tzinfo=None)).reason_code,
                             "invalid_expectation")
