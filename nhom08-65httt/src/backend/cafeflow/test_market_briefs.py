import json
from copy import deepcopy
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from unittest.mock import Mock, patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.db import IntegrityError, transaction
from django.test import SimpleTestCase, TransactionTestCase
from django.urls import reverse

from accounts.roles import ANALYST_GROUP
from alerts.models import AlertEvent, AlertRule
from market.models import CollectionRun, ExchangeRateObservation, NewsAnalysisAttempt, NewsArticle
from market.models import MarketBrief, PriceObservation, PriceSeries, Source
from procurement.models import PurchasePlan, ScenarioSnapshot

from .brief_generation import BriefOutputError, brief_prompt, generate_brief, validate_brief_output
from .brief_inputs import collect_brief_inputs
from .brief_service import create_market_brief
from .llm_service import LLMConfig
from .news_analysis_storage import analyze_saved_news


ANCHOR = date(2026, 11, 27)
REFERENCE = datetime(2026, 11, 27, 8, tzinfo=UTC)
FIXTURE = Path(__file__).parent / "test_data" / "news_event_example.json"
CONFIG = LLMConfig("test", "fixture-model", "fixture-only", max_retries=0)


def _mock_transport(payload):
    return Mock(provider="test", **{"complete.return_value": json.dumps(payload)})


class BriefOutputTests(SimpleTestCase):
    def setUp(self):
        self.snapshot = {
            "period": "daily",
            "evidence": [{"id": "price-19", "url": "https://example.org/private-url"}],
            "metrics": [{"id": "ico", "value": "140.2700"}],
            "findings": [
                {"id": "first", "kind": "fact", "label": "Fixture", "evidence_ids": ["price-19"], "metric_ids": ["ico"]},
                {"id": "second", "kind": "review", "label": "Review", "evidence_ids": ["price-19"], "metric_ids": []},
            ],
            "notices": [],
        }
        self.messages, self.allowed = brief_prompt(self.snapshot)
        self.response = {"schema_version": "1.0.0", "findings": [deepcopy(spec) for spec, _ in self.allowed.values()]}

    def test_valid_reordering_keeps_numbers_and_rehydrates_local_evidence(self):
        response = {**self.response, "findings": self.response["findings"][::-1]}
        transport = _mock_transport(response)
        result = generate_brief(self.snapshot, config=CONFIG, transport=transport, approved_for_external_processing=True)
        self.assertEqual([row["id"] for row in result["findings"]], ["second", "first"])
        self.assertEqual(result["metrics"], self.snapshot["metrics"])
        self.assertEqual(result["generation"]["mode"], "ai_assisted")
        self.assertNotIn("private-url", self.messages[1].content)
        self.assertNotIn("price-19", self.messages[1].content)
        self.assertNotIn("140.2700", self.messages[1].content)

    def test_malformed_or_ungrounded_output_cases(self):
        first, second = self.response["findings"]
        for label, value, expected in [
            ("not-json", "{", "invalid_json"),
            ("duplicate-json-key", '{"findings":[],"findings":[]}', "duplicate_json_key"),
            ("response-limit", " " * 64001, "response_too_large"),
            ("missing-field", {"findings": []}, "invalid_schema"),
            ("unknown-schema", self.response | {"schema_version": "2.0"}, "schema_version"),
            ("missing-finding", self.response | {"findings": [first]}, "incomplete_findings"),
            ("duplicate-finding", self.response | {"findings": [first, first]}, "invalid_finding_id"),
            ("invented-finding", self.response | {"findings": [first | {"finding_id": "f99"}, second]}, "invalid_finding_id"),
            ("invented-evidence", self.response | {"findings": [first | {"evidence_ids": ["e9"]}, second]}, "invalid_evidence"),
            ("missing-evidence", self.response | {"findings": [first | {"evidence_ids": []}, second]}, "invalid_evidence"),
            ("wrong-metric", self.response | {"findings": [first | {"metric_ids": ["m9"]}, second]}, "invalid_metric"),
            ("numeric-value", self.response | {"findings": [first | {"value": 150}, second]}, "invalid_finding"),
            ("free-claim", self.response | {"findings": [first | {"text": "synthetic"}, second]}, "invalid_finding"),
        ]:
            with self.subTest(case=label), self.assertRaises(BriefOutputError) as failure:
                validate_brief_output(value, self.allowed)
            self.assertEqual(failure.exception.code, expected)

    def test_no_permission_never_calls_transport_and_bad_output_falls_back(self):
        transport = _mock_transport(self.response | {"value": 150})
        backend = generate_brief(self.snapshot, config=CONFIG, transport=transport)
        transport.complete.assert_not_called()
        fallback = generate_brief(self.snapshot, config=CONFIG, transport=transport, approved_for_external_processing=True)
        self.assertEqual(fallback["generation"]["error_code"], "invalid_schema")
        self.assertEqual(backend["findings"], fallback["findings"])


class BriefIntegrationTests(TransactionTestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username="brief-analyst")
        self.user.groups.add(Group.objects.get_or_create(name=ANALYST_GROUP)[0])
        self.ico = Source.objects.create(code="ico", name="ICO")
        self.vcb = Source.objects.create(code="vietcombank", name="Vietcombank")
        self.news = Source.objects.create(code="giacaphe", name="Giacaphe")
        self.series = PriceSeries.objects.create(
            source=self.ico, code="robustas", name="Robustas", commodity="robusta", market="global",
            price_type="indicator", currency="USD", unit="usd_cent_per_lb",
        )

    def run_at(self, source, *, status="succeeded", collected_at=REFERENCE - timedelta(hours=1), url=None):
        run = CollectionRun.objects.create(
            source=source, source_url=url or "https://ico.org/documents/demo.pdf",
            status=status, collected_at=collected_at, finished_at=collected_at, error="private-error-detail",
        )
        CollectionRun.objects.filter(pk=run.pk).update(started_at=collected_at - timedelta(seconds=1))
        return run

    def add_price(self, value, *, day=ANCHOR, run=None, **options):
        return PriceObservation.objects.create(
            series=options.pop("series", self.series), run=run or self.run_at(self.ico),
            effective_date=day, value=value, **options,
        )

    def add_fx(self, currency, kind, value):
        return ExchangeRateObservation.objects.create(
            source=self.vcb, run=self.run_at(self.vcb, url="https://portal.vietcombank.com.vn/rates"),
            currency_code=currency, rate_type=kind, effective_at=REFERENCE - timedelta(hours=1), value=value,
        )

    def inputs(self, period="daily", **kwargs):
        return collect_brief_inputs(period, ANCHOR, as_of=REFERENCE, **kwargs)

    def test_kpis_as_of_skip_revisions_other_series_and_fx_types(self):
        self.add_price("80", revision=1, is_current=False)
        current = self.add_price("110", revision=2)
        self.add_price("100", day=ANCHOR - timedelta(days=2))
        self.add_price("200", day=ANCHOR + timedelta(days=1))
        self.add_price("150", day=ANCHOR - timedelta(days=1), run=self.run_at(self.ico, status="failed"))
        self.add_price("600", day=ANCHOR - timedelta(days=3),
                       run=self.run_at(self.ico, collected_at=REFERENCE + timedelta(hours=1)))
        other_series = PriceSeries.objects.create(
            source=self.news, code="robustas", name="Other price", commodity="robusta", market="local",
            price_type="domestic", currency="VND", unit="vnd_per_kg",
        )
        self.add_price("90000", series=other_series, run=self.run_at(self.news))
        self.add_fx("USD", "cash_buy", "26000")
        self.add_fx("EUR", "sell", "30000")
        fx = self.add_fx("USD", "sell", "27000")
        snapshot = self.inputs()
        self.assertEqual({row["id"]: row["value"] for row in snapshot["metrics"]}, {
            "ico": "110.0000", "ico_change": "10.0000", "usd_sell": "27000.0000",
        })
        self.assertEqual(snapshot["evidence"][0]["revision"], 2)
        self.assertEqual(snapshot["evidence"][0]["record_id"], current.pk)
        self.assertEqual(snapshot["evidence"][1]["value"], "100.0000")
        self.assertIn(f"fx-{fx.pk}", {row["id"] for row in snapshot["evidence"]})

    def test_calendar_week_and_previous_period_with_collector_failure(self):
        self.add_price("110", day=ANCHOR - timedelta(days=8))
        self.run_at(self.ico, status="failed")
        snapshot = self.inputs("weekly", price_max_age_days=7)
        self.assertEqual((snapshot["period_start"], snapshot["period_end"]), ("2026-11-23", "2026-11-29"))
        codes = {notice["code"] for notice in snapshot["notices"]}
        self.assertTrue({"stale", "previous_period", "missing_comparison"}.issubset(codes))
        self.assertIn("run", {item["kind"] for item in snapshot["evidence"]})
        self.assertNotIn("private-error-detail", repr(snapshot))

    def test_empty_period_and_no_market_alerts(self):
        snapshot = self.inputs()
        self.assertEqual(snapshot["findings"], [])
        self.assertEqual(snapshot["metrics"], [])
        self.assertTrue({"missing", "no_news", "no_alerts"}.issubset(item["code"] for item in snapshot["notices"]))

    def test_only_approved_current_news_attempt_included_without_excerpt(self):
        fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
        article = NewsArticle.objects.create(
            source=self.news, original_url="https://giacaphe.com/fixture/", title=fixture["article"]["title"],
            content_excerpt=fixture["article"]["excerpt"], content_hash="a" * 64, quality_status="valid",
            collected_at=REFERENCE - timedelta(hours=1), published_at=REFERENCE - timedelta(hours=2),
        )
        self.assertIn("not_analyzed", {item["code"] for item in self.inputs()["notices"]})
        payload = fixture["expected_output"] | {"article_id": str(article.pk)}
        analyze_saved_news(article, CONFIG, _mock_transport(payload), approved_for_external_processing=True,
                           approved_for_evidence_storage=True)
        attempt = NewsAnalysisAttempt.objects.get()
        NewsAnalysisAttempt.objects.filter(pk=attempt.pk).update(finished_at=REFERENCE)
        self.assertIn("no_approved_analysis", {item["code"] for item in self.inputs()["notices"]})
        snapshot = self.inputs(approved_news_attempt_ids=[attempt.pk])
        self.assertEqual(snapshot["findings"][0]["kind"], "reported_event")
        self.assertEqual(snapshot["evidence"][0]["article_id"], article.pk)
        self.assertNotIn(article.content_excerpt, repr(snapshot))
        NewsArticle.objects.filter(pk=article.pk).update(content_hash="b" * 64)
        self.assertEqual(self.inputs(approved_news_attempt_ids=[attempt.pk])["findings"], [])

    def test_scoped_budget_alert_and_private_evidence_stay_out(self):
        plan = PurchasePlan.objects.create(owner=self.user, name="Private plan", commodity="robusta",
                                           planned_for=ANCHOR, quantity_kg=1, budget_vnd=1)
        scenario = ScenarioSnapshot.objects.create(plan=plan, created_by=self.user, revision=1, plan_version=1,
                                                   snapshot={})
        for key, alert_type, related in (
            ("a", "market_price_change", None), ("b", "procurement_budget_exceeded", scenario),
        ):
            rule = AlertRule.objects.create(code=key, rule_version="v1", name="Rule", alert_type=alert_type)
            with patch("django.utils.timezone.now", return_value=REFERENCE - timedelta(hours=1)):
                AlertEvent.objects.create(
                    rule=rule, rule_version="v1", alert_type=alert_type, scenario=related, dedup_key=key * 64,
                    priority="high", reason="private-reason", evidence={"private": "fixture"},
                )
        snapshot = self.inputs()
        self.assertEqual(len(snapshot["evidence"]), 1)
        self.assertEqual(snapshot["evidence"][0]["kind"], "alert")
        self.assertNotIn("private", repr(snapshot))

    def test_snapshot_is_append_only_and_web_api_read_the_saved_version(self):
        source = self.add_price("110")
        daily, created = create_market_brief("daily", ANCHOR, as_of=REFERENCE)
        same, replay_created = create_market_brief("daily", ANCHOR, as_of=REFERENCE)
        weekly, _ = create_market_brief("weekly", ANCHOR, as_of=REFERENCE)
        self.assertTrue(created)
        self.assertFalse(replay_created)
        self.assertEqual(same.pk, daily.pk)
        PriceObservation.objects.filter(pk=source.pk).update(value=120)
        newer, _ = create_market_brief("daily", ANCHOR, as_of=REFERENCE)
        self.assertNotEqual(newer.pk, daily.pk)
        with self.assertRaises(IntegrityError), transaction.atomic():
            MarketBrief.objects.filter(pk=daily.pk).update(approval_status="approved")
        with self.assertRaises(IntegrityError), transaction.atomic():
            daily.delete()
        details = reverse("brief-detail", args=[daily.pk])
        api = reverse("brief-api-detail", args=[daily.pk])
        self.assertEqual(self.client.get(details).status_code, 302)
        self.assertEqual(self.client.get(api).status_code, 403)
        regular = get_user_model().objects.create_user(username="brief-no-role")
        self.client.force_login(regular)
        self.assertEqual(self.client.get(details).status_code, 403)
        self.client.force_login(self.user)
        self.assertContains(self.client.get(details), "110.0000")
        self.assertNotContains(self.client.get(details), "120.0000")
        self.assertEqual(self.client.get(api).json()["snapshot"]["metrics"][0]["value"], "110.0000")
        weekly_url = reverse("brief-detail", args=[weekly.pk])
        self.assertContains(self.client.get(reverse("brief-list"), {"period": "weekly"}), weekly_url)
        self.assertEqual(self.client.get(reverse("brief-api-list"), {"period": "weekly"}).json()["count"], 1)
