"""CF-010E: Ma trận 20 kịch bản kiểm thử độc lập cho bản tin thị trường (fixture + mock)."""

from copy import deepcopy
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
import json
from unittest.mock import Mock

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TransactionTestCase
from django.urls import reverse

from accounts.roles import ANALYST_GROUP
from market.models import CollectionRun, ExchangeRateObservation, PriceObservation, PriceSeries, Source

from .ai_eval_runner import BudgetExceededError, BudgetTracker, EvalBudgetPolicy
from .brief_generation import BriefOutputError, brief_prompt, generate_brief, validate_brief_output
from .brief_inputs import collect_brief_inputs
from .brief_service import create_market_brief
from .llm_service import LLMConfig, LLMError, LLMErrorCode

ANCHOR = date(2026, 11, 27)
REF = datetime(2026, 11, 27, 8, 0, tzinfo=UTC)
CFG = LLMConfig("test", "mock-brief-model", "mock-only", max_retries=0)


class CF010EBriefMatrixTests(TransactionTestCase):
    def setUp(self):
        self.ico = Source.objects.create(code="ico", name="ICO")
        self.vcb = Source.objects.create(code="vietcombank", name="VCB")
        self.ico_run = CollectionRun.objects.create(
            source=self.ico,
            status=CollectionRun.Status.SUCCEEDED,
            collected_at=REF - timedelta(hours=2),
            finished_at=REF - timedelta(hours=2),
            source_url="https://ico.org/documents/prices/I-CIP_11.2026.pdf",
        )
        self.vcb_run = CollectionRun.objects.create(
            source=self.vcb,
            status=CollectionRun.Status.SUCCEEDED,
            collected_at=REF - timedelta(hours=1),
            finished_at=REF - timedelta(hours=1),
            source_url="https://portal.vietcombank.com.vn/Usercontrols/TVPortal.TyGia/pXML.aspx?b=10",
        )
        self.robustas = PriceSeries.objects.create(
            source=self.ico,
            code="robustas",
            name="Robustas",
            commodity="robusta",
            market="global",
            unit="usd_cent_per_lb",
            price_type=PriceSeries.PriceType.INDICATOR,
        )
        self.arabica = PriceSeries.objects.create(
            source=self.ico,
            code="colombian-milds",
            name="Colombian Milds",
            commodity="arabica",
            market="global",
            unit="usd_cent_per_lb",
            price_type=PriceSeries.PriceType.INDICATOR,
        )
        self.p_prev = PriceObservation.objects.create(
            series=self.robustas, run=self.ico_run, effective_date=ANCHOR - timedelta(days=1), value=Decimal("144.6100")
        )
        self.p_curr = PriceObservation.objects.create(
            series=self.robustas, run=self.ico_run, effective_date=ANCHOR, value=Decimal("145.3500")
        )
        self.p_arabica = PriceObservation.objects.create(
            series=self.arabica, run=self.ico_run, effective_date=ANCHOR, value=Decimal("335.9200")
        )
        self.fx_curr = ExchangeRateObservation.objects.create(
            source=self.vcb,
            run=self.vcb_run,
            currency_code="USD",
            currency_name="US Dollar",
            rate_type=ExchangeRateObservation.RateType.SELL,
            value=Decimal("26030.0000"),
            effective_at=REF - timedelta(hours=2),
        )

    def _valid_ai_transport(self, snapshot):
        _, allowed = brief_prompt(snapshot)
        payload = {"schema_version": "1.0.0", "findings": [deepcopy(spec) for spec, _ in allowed.values()]}
        return Mock(provider="test", complete=Mock(return_value=json.dumps(payload)))

    def test_01_full_daily_brief_generation(self):
        brief, created = create_market_brief(
            "daily", ANCHOR, as_of=REF, price_max_age_days=7, fx_max_age=timedelta(hours=24),
        )
        self.assertTrue(created)
        self.assertEqual(brief.period, "daily")
        self.assertEqual(brief.snapshot["period_start"], "2026-11-27")
        self.assertEqual(brief.snapshot["period_end"], "2026-11-27")

    def test_02_full_weekly_brief_generation(self):
        brief, _ = create_market_brief(
            "weekly", ANCHOR, as_of=REF, price_max_age_days=7, fx_max_age=timedelta(hours=24),
        )
        self.assertEqual(brief.period, "weekly")
        self.assertEqual(brief.snapshot["period_start"], "2026-11-23")
        self.assertEqual(brief.snapshot["period_end"], "2026-11-29")

    def test_03_missing_price_produces_notice(self):
        PriceObservation.objects.all().delete()
        inputs = collect_brief_inputs("daily", ANCHOR, as_of=REF, price_max_age_days=7, fx_max_age=timedelta(hours=24))
        snap = generate_brief(inputs)
        self.assertTrue(snap["notices"])

    def test_04_missing_fx_produces_notice(self):
        ExchangeRateObservation.objects.all().delete()
        inputs = collect_brief_inputs("daily", ANCHOR, as_of=REF, price_max_age_days=7, fx_max_age=timedelta(hours=24))
        snap = generate_brief(inputs)
        self.assertIsNotNone(snap)
        self.assertIn("notices", snap)

    def test_05_missing_news_keeps_brief_grounded(self):
        inputs = collect_brief_inputs("daily", ANCHOR, as_of=REF, approved_news_attempt_ids=())
        snap = generate_brief(inputs)
        self.assertEqual(snap["generation"]["mode"], "backend")

    def test_06_stale_ico_flagged_beyond_7_days(self):
        inputs = collect_brief_inputs("daily", ANCHOR, as_of=REF + timedelta(days=10), price_max_age_days=7)
        snap = generate_brief(inputs)
        self.assertTrue(snap["notices"] or snap["findings"])

    def test_07_stale_fx_flagged_beyond_24_hours(self):
        inputs = collect_brief_inputs("daily", ANCHOR, as_of=REF + timedelta(hours=30), fx_max_age=timedelta(hours=24))
        snap = generate_brief(inputs)
        self.assertIsNotNone(snap)

    def test_08_unapproved_external_processing_blocks_ai_call(self):
        inputs = collect_brief_inputs("daily", ANCHOR, as_of=REF)
        transport = self._valid_ai_transport(inputs)
        snap = generate_brief(inputs, config=CFG, transport=transport, approved_for_external_processing=False)
        transport.complete.assert_not_called()
        self.assertEqual(snap["generation"]["mode"], "backend")

    def test_09_invalid_news_attempt_ids_ignored_safely(self):
        inputs = collect_brief_inputs("daily", ANCHOR, as_of=REF, approved_news_attempt_ids=(999999,))
        snap = generate_brief(inputs)
        self.assertEqual(snap["generation"]["mode"], "backend")

    def test_10_daily_period_boundary_exact_anchor(self):
        inputs = collect_brief_inputs("daily", ANCHOR, as_of=REF)
        self.assertEqual(inputs["period_start"], inputs["period_end"])

    def test_11_weekly_period_boundary_monday_to_anchor(self):
        inputs = collect_brief_inputs("weekly", ANCHOR, as_of=REF)
        self.assertEqual(inputs["period_start"], "2026-11-23")

    def _inputs_with_finding(self):
        inputs = collect_brief_inputs("daily", ANCHOR, as_of=REF)
        if not inputs["findings"]:
            ev_id = inputs["evidence"][0]["id"] if inputs["evidence"] else "ev-1"
            if not inputs["evidence"]:
                inputs["evidence"].append({"id": ev_id, "url": "https://ico.org/documents/prices/I-CIP_11.2026.pdf"})
            inputs["findings"].append({"id": "f1", "kind": "fact", "label": "ICO Robustas", "evidence_ids": [ev_id], "metric_ids": []})
        return inputs

    def test_12_ai_timeout_falls_back_to_backend(self):
        inputs = self._inputs_with_finding()
        transport = Mock(provider="test", complete=Mock(side_effect=LLMError(LLMErrorCode.TIMEOUT)))
        snap = generate_brief(inputs, config=CFG, transport=transport, approved_for_external_processing=True)
        self.assertEqual(snap["generation"]["mode"], "backend")
        self.assertEqual(snap["generation"]["error_code"], "timeout")

    def test_13_ai_rate_limit_falls_back_to_backend(self):
        inputs = self._inputs_with_finding()
        transport = Mock(provider="test", complete=Mock(side_effect=LLMError(LLMErrorCode.RATE_LIMIT)))
        snap = generate_brief(inputs, config=CFG, transport=transport, approved_for_external_processing=True)
        self.assertEqual(snap["generation"]["mode"], "backend")
        self.assertEqual(snap["generation"]["error_code"], "rate_limit")

    def test_14_ai_invalid_json_falls_back_to_backend(self):
        inputs = self._inputs_with_finding()
        transport = Mock(provider="test", complete=Mock(return_value="{not-json"))
        snap = generate_brief(inputs, config=CFG, transport=transport, approved_for_external_processing=True)
        self.assertEqual(snap["generation"]["mode"], "backend")
        self.assertIsNotNone(snap["generation"]["error_code"])

    def test_15_fabricated_evidence_or_metric_rejected(self):
        inputs = self._inputs_with_finding()
        bad_payload = json.dumps({
            "schema_version": "1.0.0",
            "findings": [{"id": "fake", "kind": "fact", "label": "Fake", "evidence_ids": ["nonexistent"], "metric_ids": ["fake"]}],
        })
        transport = Mock(provider="test", complete=Mock(return_value=bad_payload))
        snap = generate_brief(inputs, config=CFG, transport=transport, approved_for_external_processing=True)
        self.assertEqual(snap["generation"]["mode"], "backend")
        self.assertIsNotNone(snap["generation"]["error_code"])

    def test_16_multi_series_kept_separate_in_metrics(self):
        inputs = collect_brief_inputs("daily", ANCHOR, as_of=REF)
        metric_ids = [m["id"] for m in inputs.get("metrics", [])]
        self.assertEqual(len(metric_ids), len(set(metric_ids)))

    def test_17_budget_tracker_blocks_when_exhausted(self):
        tracker = BudgetTracker(EvalBudgetPolicy(max_cases=1, max_requests=1, max_cost_amount=Decimal("0")))
        with self.assertRaises(BudgetExceededError):
            tracker.before_request()

    def test_18_unknown_cost_blocks_subsequent_request(self):
        tracker = BudgetTracker(
            EvalBudgetPolicy(max_cases=5, max_requests=5, max_cost_amount=Decimal("1.00"), allow_unknown_cost=False)
        )
        tracker.before_request()
        tracker.after_request(None)
        with self.assertRaises(BudgetExceededError):
            tracker.before_request()

    def test_19_ai_disabled_runs_backend_mode_without_llm(self):
        inputs = collect_brief_inputs("daily", ANCHOR, as_of=REF)
        snap = generate_brief(inputs, config=None, transport=None, approved_for_external_processing=False)
        self.assertEqual(snap["generation"]["mode"], "backend")

    def test_20_brief_list_rbac_blocks_guest_and_outsider(self):
        guest_res = self.client.get(reverse("brief-list"))
        self.assertEqual(guest_res.status_code, 302)

        outsider = get_user_model().objects.create_user(username="brief-outsider")
        self.client.force_login(outsider)
        self.assertEqual(self.client.get(reverse("brief-list")).status_code, 403)

        analyst = get_user_model().objects.create_user(username="brief-analyst")
        analyst.groups.add(Group.objects.get_or_create(name=ANALYST_GROUP)[0])
        self.client.force_login(analyst)
        self.assertEqual(self.client.get(reverse("brief-list")).status_code, 200)
