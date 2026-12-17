from datetime import date, datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import Mock, patch

from django.db import DatabaseError
from django.test import TestCase, override_settings
from django.db.models import Q
from django.utils import timezone

from market.models import CollectionRun, PriceObservation, PriceSeries, Source

from .data_freshness import valid_market_observations, vietnam_date
from .assistant_data_service import (
    AssistantAccessDenied,
    AssistantDataServiceError,
    AssistantInputError,
    _fx_record,
    _fx_observations,
    _price_record,
    _price_observations,
    fetch_assistant_data,
)


def allowed_user():
    user = Mock(is_authenticated=True, is_active=True, is_superuser=False)
    user.has_perm.return_value = True
    return user


def price_row(*, series_code="robustas", value=Decimal("152.5000"), age_days=1, source_code="ico", now=None):
    now = now or timezone.now()
    collected = now - timedelta(hours=1)
    source = SimpleNamespace(code=source_code, name=source_code.upper())
    series = SimpleNamespace(
        pk=7 if series_code == "robustas" else 8,
        name=f"{series_code} price",
        code=series_code,
        commodity=("robusta" if source_code == "ico" and series_code == "robustas" else "coffee"),
        price_type="indicator",
        currency="USD",
        unit="usd_cent_per_lb",
        source=source,
        source_id=7 if source_code == "ico" else 8,
    )
    run = SimpleNamespace(
        source_url="https://ico.org/documents/I-CIP.pdf" if source_code == "ico" else "https://invalid.test/data",
        collected_at=collected,
    )
    return SimpleNamespace(
        pk=7 if series_code == "robustas" else 8,
        series_id=7 if series_code == "robustas" else 8,
        value=value,
        series=series,
        run=run,
        effective_date=(vietnam_date(now) - timedelta(days=age_days)),
        revision=2,
    )


class AssistantDataServiceTests(TestCase):
    @patch("cafeflow.assistant_data_service.valid_market_observations", side_effect=lambda query, _path: query)
    @patch("cafeflow.assistant_data_service.current_prices")
    def test_price_selector_applies_as_of_and_valid_observation_rules(self, prices, _valid):
        query = prices.return_value
        query.select_related.return_value = query
        query.defer.return_value = query
        query.filter.return_value = query
        query.order_by.return_value = []
        reference = timezone.now()

        result = _price_observations(reference)

        self.assertEqual(result, [])
        self.assertEqual(query.select_related.call_args_list[0].args, (None,))
        self.assertEqual(query.select_related.call_args_list[1].args, ("series__source", "run"))
        query.defer.assert_called_once_with("run__error")
        commodity_args, commodity_kwargs = query.filter.call_args_list[0]
        self.assertEqual(
            commodity_args[0],
            Q(series__commodity__iexact="coffee")
            | Q(
                series__source__code="ico",
                series__commodity__in=("robusta", "arabica"),
            ),
        )
        self.assertEqual(commodity_kwargs["effective_date__lte"], vietnam_date(reference))
        _valid.assert_called_once_with(query, "series__source_id")

    @patch("cafeflow.assistant_data_service.can_read_news", return_value=True)
    def test_ico_robustas_robusta_commodity_is_included_without_admitting_other_robusta_series(self, _permission):
        ico = Source.objects.create(code="ico", name="ICO")
        other = Source.objects.create(code="giacaphe", name="Giacaphe")
        runs = {}
        for source in (ico, other):
            run = CollectionRun.objects.create(
                source=source, source_url=f"https://{source.code}.org/data",
                status=CollectionRun.Status.SUCCEEDED,
            )
            run.finished_at = timezone.now()
            run.collected_at = run.finished_at
            run.save(update_fields=("finished_at", "collected_at"))
            runs[source.code] = run

        robustas, _ = PriceSeries.objects.get_or_create(
            source=ico, code="robustas",
            defaults={
                "name": "Robustas", "commodity": "robusta", "price_type": "indicator",
                "market": "global", "currency": "USD", "unit": "usd_cent_per_lb",
            },
        )
        broad_coffee, _ = PriceSeries.objects.get_or_create(
            source=ico, code="i-cip",
            defaults={
                "name": "ICO Composite", "commodity": "coffee", "price_type": "indicator",
                "market": "global", "currency": "USD", "unit": "usd_cent_per_lb",
            },
        )
        unrelated_robusta, _ = PriceSeries.objects.get_or_create(
            source=other, code="robustas",
            defaults={
                "name": "Other Robustas", "commodity": "robusta", "price_type": "indicator",
                "market": "global", "currency": "USD", "unit": "usd_cent_per_lb",
            },
        )
        reference = timezone.now() + timedelta(seconds=1)
        effective_date = vietnam_date(reference) - timedelta(days=1)
        target = PriceObservation.objects.create(
            series=robustas, run=runs["ico"], effective_date=effective_date, value=Decimal("145.3500"),
        )
        broad = PriceObservation.objects.create(
            series=broad_coffee, run=runs["ico"], effective_date=effective_date, value=Decimal("300.0000"),
        )
        unrelated = PriceObservation.objects.create(
            series=unrelated_robusta, run=runs["giacaphe"], effective_date=effective_date,
            value=Decimal("150.0000"),
        )

        selected_rows = list(_price_observations(reference))
        self.assertEqual({row.pk for row in selected_rows}, {target.pk, broad.pk})
        result = fetch_assistant_data(
            allowed_user(), "coffee_prices", "What is the latest ICO Robusta price?", as_of=reference,
        )
        self.assertEqual(result.availability, "available")
        self.assertEqual(len(result.records), 1)
        self.assertEqual(result.records[0].record_id, target.pk)
        self.assertEqual(result.records[0].value, "145.3500")
        self.assertNotIn(unrelated.pk, {row.pk for row in selected_rows})

    @patch("cafeflow.assistant_data_service.valid_market_observations", side_effect=lambda query, _path: query)
    @patch("cafeflow.assistant_data_service.ExchangeRateObservation.objects")
    def test_fx_selector_scopes_source_and_reference_before_latest_per_rate(self, manager, _valid):
        query = manager.filter.return_value
        query.filter.return_value = query
        query.annotate.return_value = query
        query.select_related.return_value = query
        query.defer.return_value = query
        query.order_by.return_value = []
        reference = timezone.now()

        result = _fx_observations(reference)

        self.assertEqual(result, [])
        self.assertEqual(manager.filter.call_args.kwargs["source__code"], "vietcombank")
        self.assertEqual(manager.filter.call_args.kwargs["effective_at__lte"], reference)
        _valid.assert_called_once_with(query, "source_id")
        self.assertEqual(query.filter.call_args.kwargs["assistant_latest_rank"], 1)
        known_at = query.filter.call_args_list[0].args[0]
        self.assertIn("run__started_at", repr(known_at))
        self.assertIn("run__finished_at", repr(known_at))
        self.assertIn("run__collected_at", repr(known_at))

    def test_valid_market_filter_excludes_failed_runs_and_invalid_numeric_rows(self):
        query = Mock()

        valid_market_observations(query, "source_id")

        filters = query.filter.call_args.kwargs
        self.assertTrue(filters["is_current"])
        self.assertEqual(filters["run__status"], CollectionRun.Status.SUCCEEDED)
        self.assertEqual(filters["run__source_id"].name, "source_id")
        self.assertEqual(filters["value__gt"], Decimal("0"))
        self.assertEqual(filters["value__lt"], Decimal("10000000000"))

    @patch("cafeflow.assistant_data_service.can_read_news", return_value=True)
    @patch("cafeflow.assistant_data_service._price_observations")
    def test_default_price_uses_ico_robustas_without_substituting_another_series(self, observations, _permission):
        observations.return_value = [price_row(), price_row(series_code="arabica", source_code="giacaphe")]

        result = fetch_assistant_data(allowed_user(), "coffee_prices", "Show coffee prices")

        self.assertEqual(result.availability, "available")
        self.assertEqual(len(result.records), 1)
        self.assertEqual([record.value for record in result.records], ["152.5000"])
        self.assertEqual([dict(record.attributes)["series"] for record in result.records], ["robustas"])
        self.assertEqual([record.unit for record in result.records], ["usd_cent_per_lb"])
        self.assertEqual(result.records[0].source_url, "https://ico.org/documents/I-CIP.pdf")
        self.assertEqual(result.records[0].record_id, 7)

    @patch("cafeflow.assistant_data_service.can_read_news", return_value=True)
    @patch("cafeflow.assistant_data_service._price_observations")
    def test_missing_ico_robustas_does_not_fall_back_to_another_price_series(self, observations, _permission):
        observations.return_value = [price_row(series_code="arabica", source_code="giacaphe")]
        result = fetch_assistant_data(allowed_user(), "coffee_prices", "Show coffee prices")
        self.assertEqual(result.availability, "no_data")
        self.assertEqual(result.records, ())

    @patch("cafeflow.assistant_data_service.can_read_news", return_value=True)
    @patch("cafeflow.assistant_data_service._price_observations", return_value=[])
    def test_empty_price_query_reports_no_data_without_inventing_zero(self, _observations, _permission):
        result = fetch_assistant_data(allowed_user(), "coffee_prices", "Show coffee prices")

        self.assertEqual(result.availability, "no_data")
        self.assertEqual(result.reason_code, "no_valid_observations")
        self.assertEqual(result.records, ())

    @patch("cafeflow.assistant_data_service.can_read_news", return_value=True)
    @patch("cafeflow.assistant_data_service._price_observations")
    @override_settings(CAFEFLOW_ASSISTANT_ICO_MAX_AGE_DAYS=3)
    def test_ico_robustas_freshness_uses_three_calendar_day_boundary(self, observations, _permission):
        reference = timezone.now()
        observations.return_value = [price_row(age_days=3, now=reference)]
        at_boundary = fetch_assistant_data(allowed_user(), "coffee_prices", "Show coffee prices", as_of=reference)
        self.assertFalse(at_boundary.records[0].is_stale)
        self.assertEqual(at_boundary.records[0].freshness_status, "within_threshold")

        observations.return_value = [price_row(age_days=4, now=reference)]
        beyond_boundary = fetch_assistant_data(allowed_user(), "coffee_prices", "Show coffee prices", as_of=reference)
        self.assertEqual(beyond_boundary.availability, "available")
        self.assertEqual(len(beyond_boundary.records), 1)
        record = beyond_boundary.records[0]
        self.assertTrue(record.is_stale)
        self.assertEqual(record.freshness_status, "stale")
        self.assertIsNotNone(record.retrieved_at)

    @patch("cafeflow.assistant_data_service.can_read_news", return_value=True)
    @patch("cafeflow.assistant_data_service._fx_observations")
    @override_settings(CAFEFLOW_ASSISTANT_VCB_MAX_AGE_HOURS=24)
    def test_vietcombank_freshness_uses_24_hour_boundary(self, observations, _permission):
        now = timezone.now()
        source = SimpleNamespace(code="vietcombank", name="Vietcombank")

        def fx_row(age):
            return SimpleNamespace(
                pk=202, value=Decimal("25800"), source=source,
                run=SimpleNamespace(source_url=None, collected_at=now),
                currency_code="USD", currency_name="US Dollar", rate_type="sell", revision=1,
                effective_at=now - age, get_rate_type_display=lambda: "Bán",
            )

        observations.return_value = [fx_row(timedelta(hours=24))]
        boundary = fetch_assistant_data(allowed_user(), "exchange_rates", "Show rates", as_of=now)
        self.assertFalse(boundary.records[0].is_stale)
        self.assertEqual(boundary.records[0].freshness_status, "within_threshold")

        observations.return_value = [fx_row(timedelta(hours=24, seconds=1))]
        stale = fetch_assistant_data(allowed_user(), "exchange_rates", "Show rates", as_of=now)
        self.assertTrue(stale.records[0].is_stale)
        self.assertEqual(stale.records[0].freshness_status, "stale")

    @patch("cafeflow.assistant_data_service.can_read_news", return_value=True)
    @patch("cafeflow.assistant_data_service._price_observations")
    def test_unknown_price_series_threshold_remains_unconfigured(self, observations, _permission):
        observations.return_value = [price_row(series_code="arabica", source_code="giacaphe")]
        record = _price_record(observations.return_value[0], timezone.now())
        self.assertIsNone(record.is_stale)
        self.assertEqual(record.freshness_status, "threshold_unconfigured")

    @patch("cafeflow.assistant_data_service.can_read_news", return_value=True)
    def test_invalid_decimal_and_unknown_source_url_are_not_projected(self, _permission):
        bad = price_row(value=Decimal("NaN"))
        self.assertIsNone(_price_record(bad, timezone.now()))
        unknown = price_row(source_code="unrecognized")
        self.assertIsNone(_price_record(unknown, timezone.now()).source_url)
        unknown.series.source = None
        self.assertIsNone(_price_record(unknown, timezone.now()))
        malformed_date = price_row()
        malformed_date.effective_date = "yesterday"
        self.assertIsNone(_price_record(malformed_date, timezone.now()))
        missing_id = price_row()
        missing_id.pk = None
        self.assertIsNone(_price_record(missing_id, timezone.now()))

    @patch("cafeflow.assistant_data_service.can_read_news", return_value=True)
    @patch("cafeflow.assistant_data_service._fx_observations")
    def test_fx_keeps_currency_and_rate_type_separate(self, observations, _permission):
        now = timezone.now()
        source = SimpleNamespace(code="vietcombank", name="Vietcombank")
        run = SimpleNamespace(source_url="https://portal.vietcombank.com.vn/rates", collected_at=now)
        observations.return_value = [SimpleNamespace(
            pk=201,
            value=Decimal("25800.0000"), source=source, run=run,
            currency_code="USD", currency_name="US Dollar", rate_type="sell", revision=3,
            effective_at=now - timedelta(minutes=10), get_rate_type_display=lambda: "Bán",
        )]

        result = fetch_assistant_data(allowed_user(), "exchange_rates", "Show exchange rates")

        record = result.records[0]
        self.assertEqual(record.value, "25800.0000")
        self.assertEqual(record.unit, "VND/USD")
        self.assertEqual(dict(record.attributes)["rate_type"], "sell")
        self.assertEqual(record.observed_at, now - timedelta(minutes=10))
        self.assertIsNone(record.is_stale)
        self.assertEqual(record.freshness_status, "threshold_unconfigured")
        self.assertEqual(record.record_id, 201)

    @patch("cafeflow.assistant_data_service.can_read_news", return_value=False)
    @patch("cafeflow.assistant_data_service.current_prices")
    def test_permission_is_checked_before_any_market_query(self, prices, _permission):
        with self.assertRaises(AssistantAccessDenied):
            fetch_assistant_data(allowed_user(), "coffee_prices", "Show coffee prices")
        prices.assert_not_called()

    @patch("cafeflow.assistant_data_service.can_read_news", return_value=True)
    @patch("cafeflow.assistant_data_service.current_prices")
    def test_model_permission_is_checked_before_any_market_query(self, prices, _permission):
        user = allowed_user()
        user.has_perm.return_value = False
        with self.assertRaises(AssistantAccessDenied):
            fetch_assistant_data(user, "coffee_prices", "Show coffee prices")
        prices.assert_not_called()

    @patch("cafeflow.assistant_data_service.can_read_news", return_value=True)
    @patch("cafeflow.assistant_data_service._price_observations", side_effect=DatabaseError("private DB detail"))
    def test_database_errors_become_safe_service_errors(self, _observations, _permission):
        with self.assertRaises(AssistantDataServiceError) as raised:
            fetch_assistant_data(allowed_user(), "coffee_prices", "Show coffee prices")
        self.assertEqual(str(raised.exception), "data_source_error")
        self.assertNotIn("private DB detail", str(raised.exception))

    @patch("cafeflow.assistant_data_service.can_read_news", return_value=True)
    @patch("cafeflow.assistant_data_service.CollectionRun.objects")
    def test_freshness_returns_unconfigured_threshold_without_guessing_stale(self, runs, _permission):
        now = timezone.now()
        run = SimpleNamespace(
            source=SimpleNamespace(code="ico", name="ICO"),
            pk=12, status="failed", source_url="https://ico.org/documents/I-CIP.pdf",
            started_at=now - timedelta(days=3), collected_at=None, finished_at=now,
        )
        runs.filter.return_value.select_related.return_value.defer.return_value.order_by.return_value.distinct.return_value = [run]

        with (
            patch("cafeflow.assistant_data_service._price_observations", return_value=[]),
            patch("cafeflow.assistant_data_service._fx_observations", return_value=[]),
        ):
            result = fetch_assistant_data(allowed_user(), "data_freshness", "When was data collected?")

        self.assertEqual(result.availability, "available")
        self.assertEqual(result.records[0].value, "failed")
        self.assertIsNone(result.records[0].retrieved_at)
        self.assertEqual(result.records[0].freshness_status, "threshold_unconfigured")

    @patch("cafeflow.assistant_data_service.can_read_news", return_value=True)
    @patch("cafeflow.assistant_data_service.CollectionRun.objects")
    def test_freshness_with_no_runs_or_observations_reports_no_data(self, runs, _permission):
        runs.filter.return_value.select_related.return_value.defer.return_value.order_by.return_value.distinct.return_value = []
        with (
            patch("cafeflow.assistant_data_service._price_observations", return_value=[]),
            patch("cafeflow.assistant_data_service._fx_observations", return_value=[]),
        ):
            result = fetch_assistant_data(allowed_user(), "data_freshness", "When was data collected?")
        self.assertEqual(result.availability, "no_data")
        self.assertEqual(result.reason_code, "no_valid_observations")

    @patch("cafeflow.assistant_data_service.can_read_news", return_value=True)
    @patch("market.models.NewsArticle.objects")
    def test_news_uses_only_synthetic_fixture_without_reading_news_models(self, news_query, _permission):
        news = fetch_assistant_data(allowed_user(), "market_news", "Show market news")
        self.assertEqual(news.availability, "available")
        self.assertEqual(dict(news.records[0].attributes)["fixture_only"], "true")
        self.assertEqual(dict(news.records[0].attributes)["fixture_id"], "assistant-news-demo-1")
        self.assertIn("not real news", news.records[0].value)
        self.assertIsNone(news.records[0].source_url)
        news_query.assert_not_called()

    @patch("cafeflow.assistant_data_service.can_read_news", return_value=True)
    @patch("cafeflow.assistant_data_service._price_observations")
    @patch("cafeflow.assistant_data_service.price_pair_as_of")
    def test_market_movement_uses_two_same_series_observations_and_backend_change(self, pair, observations, _permission):
        current = price_row(value=Decimal("110"), age_days=1)
        current.pk = 10
        previous = price_row(value=Decimal("100"), age_days=2)
        previous.pk = 9
        observations.return_value = [current]
        pair.return_value = (current, previous)

        result = fetch_assistant_data(allowed_user(), "market_movements", "Show market movements")

        self.assertEqual(result.availability, "available")
        self.assertEqual(len(result.records), 2)
        attributes = dict(result.records[0].attributes)
        self.assertEqual(attributes["change_value"], "10")
        self.assertEqual(attributes["change_percent"], "10.0000")
        self.assertEqual(result.records[0].record_id, 10)
        self.assertEqual(result.records[1].record_id, 9)

    @patch("cafeflow.assistant_data_service.can_read_news", return_value=True)
    @patch("cafeflow.assistant_data_service._price_observations")
    @patch("cafeflow.assistant_data_service.price_pair_as_of")
    def test_missing_previous_movement_has_no_percentage(self, pair, observations, _permission):
        current = price_row(value=Decimal("110"), age_days=1)
        current.pk = 10
        observations.return_value = [current]
        pair.return_value = (current, None)

        result = fetch_assistant_data(allowed_user(), "market_movements", "Show market movements")

        self.assertEqual(dict(result.records[0].attributes)["movement_status"], "previous_observation_missing")
        self.assertNotIn("change_percent", dict(result.records[0].attributes))

    @patch("cafeflow.assistant_data_service.can_read_news", return_value=True)
    @patch("cafeflow.assistant_data_service._price_observations")
    @patch("cafeflow.assistant_data_service.price_pair_as_of")
    @override_settings(CAFEFLOW_ASSISTANT_ICO_MAX_AGE_DAYS=3)
    def test_stale_ico_observations_remain_eligible_for_comparison_and_are_marked(self, pair, observations, _permission):
        now = timezone.now()
        current = price_row(value=Decimal("145.35"), age_days=8)
        current.pk = 21
        current.effective_date = (now - timedelta(days=8)).date()
        previous = price_row(value=Decimal("144.61"), age_days=9)
        previous.pk = 20
        previous.effective_date = (now - timedelta(days=9)).date()
        observations.return_value = [current]
        pair.return_value = (current, previous)

        result = fetch_assistant_data(
            allowed_user(), "market_movements", "Compare recent observations", as_of=now,
        )

        self.assertEqual(result.availability, "available")
        self.assertEqual(len(result.records), 2)
        self.assertTrue(all(record.is_stale for record in result.records))
        self.assertTrue(all(record.freshness_status == "stale" for record in result.records))
        self.assertEqual(dict(result.records[0].attributes)["previous_record_id"], "20")
        self.assertEqual(dict(result.records[1].attributes)["movement_status"], "previous_observation")

    @patch("cafeflow.assistant_data_service.can_read_news", return_value=True)
    @patch("cafeflow.assistant_data_service.current_prices")
    def test_unapproved_filters_and_invalid_group_are_rejected(self, prices, _permission):
        with self.assertRaises(AssistantInputError):
            fetch_assistant_data(allowed_user(), "coffee_prices", "Show coffee prices", filters={"source": "ico"})
        with self.assertRaises(AssistantInputError):
            fetch_assistant_data(allowed_user(), "unknown", "Show coffee prices")
        prices.assert_not_called()

    @patch("cafeflow.assistant_data_service.can_read_news", return_value=True)
    @patch("cafeflow.assistant_data_service._price_observations")
    def test_real_data_read_does_not_call_fixture_provider_or_collector(self, observations, _permission):
        from market import collection, news_collection, vcb_collection

        observations.return_value = [price_row()]
        with (
            patch.object(collection, "collect_ico") as ico_collector,
            patch.object(vcb_collection, "collect_vcb") as fx_collector,
            patch.object(news_collection, "collect_giacaphe_news") as news_collector,
            patch("cafeflow.llm_service.LLMService") as llm_service,
        ):
            result = fetch_assistant_data(allowed_user(), "coffee_prices", "Show coffee prices")

        self.assertEqual(result.records[0].value, "152.5000")
        self.assertNotIn("Development fixture", repr(result))
        ico_collector.assert_not_called()
        fx_collector.assert_not_called()
        news_collector.assert_not_called()
        llm_service.assert_not_called()
