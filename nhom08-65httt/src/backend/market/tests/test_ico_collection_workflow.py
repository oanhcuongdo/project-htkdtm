from collections import Counter
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase
from django.urls import reverse
from django.utils.dateparse import parse_datetime
from requests import HTTPError

from accounts.roles import ADMIN_GROUP, ANALYST_GROUP
from cafeflow.data_quality_alerts import DataCondition, DataKind, DataQualityRule, evaluate_data_quality
from cafeflow.price_alerts import ThresholdStatus
from market.collection import collect_ico
from market.ico import ARCHIVE_URL
from market.models import CollectionRun, PriceObservation, RawDocument


MONTH = (2026, 10)
URL = ARCHIVE_URL.format(year=MONTH[0], month=MONTH[1])
HEADER = """ICO Indicator Prices - October 2026 (I-CIP)
In US cents/lb
Colombian Brazilian
I-CIP Other Milds Robustas
Milds Naturals"""
FIRST = "1-Oct 200.00 280.00 260.00 220.00 140.00"
SECOND = "2-Oct 210.00 290.00 270.00 230.00 150.00"
PRIVATE_ERROR = "fixture upstream response body"


class IcoCollectionWorkflowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = get_user_model().objects.create_user(username="collection-admin")
        cls.admin.groups.add(Group.objects.get_or_create(name=ADMIN_GROUP)[0])
        cls.analyst = get_user_model().objects.create_user(username="collection-analyst")
        cls.analyst.groups.add(Group.objects.get_or_create(name=ANALYST_GROUP)[0])

    def collect(self, *lines, status=200):
        # Substitute HTTP and PDF text extraction, leaving the collector and parser active.
        document = "\n".join((HEADER, *lines))
        with (
            patch("market.collection.requests.Session") as session,
            patch("market.ico.pdfplumber.open") as open_pdf,
        ):
            response = session.return_value.__enter__.return_value.get.return_value.__enter__.return_value
            response.status_code = status
            response.iter_content.return_value = iter([b"%PDF-fixture\n", document.encode("ascii")])
            if status != 200:
                response.raise_for_status.side_effect = HTTPError(PRIVATE_ERROR)
            open_pdf.return_value.__enter__.return_value.pages = [
                SimpleNamespace(extract_text=lambda: document),
            ]
            return collect_ico(URL, MONTH)

    def run_detail(self, run, user):
        self.client.force_login(user)
        response = self.client.get(reverse("collection-run-detail", args=[run.pk]))
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(
            (data["id"], data["status"], data["http_status"], data["rows_received"], data["rejected_count"]),
            (run.pk, run.status, run.http_status, run.rows_received, run.rejected_count),
        )
        for field in ("started_at", "collected_at", "finished_at"):
            value = data[field]
            self.assertEqual(parse_datetime(value) if value else None, getattr(run, field))
        return data

    def test_replay_and_revision_expose_same_counts_prices_and_quality_across_layers(self):
        first = self.collect(FIRST, SECOND)
        replay = self.collect(FIRST, SECOND)
        changed = self.collect(
            FIRST, SECOND.replace("150.00", "154.00"),
            "5-Oct 201.00 280.00 260.00 220.00 141.00",
            "5-Oct 202.00 281.00 261.00 221.00 142.00",
            "6-Oct 200.00 280.00 260.00 220.00 0.00",
            "7-Oct",  # An unpublished day is absent, not an invalid value.
        )
        self.assertIsNotNone(first.raw_document_id)
        self.assertEqual(replay.raw_document_id, first.raw_document_id)
        self.assertEqual(RawDocument.objects.count(), 2)
        self.assertEqual(PriceObservation.objects.count(), 11)
        self.assertEqual(PriceObservation.objects.filter(is_current=True).count(), 10)
        for run, counts in ((first, (10, 0, 0)), (replay, (0, 0, 10)), (changed, (0, 1, 9))):
            summary = self.run_detail(run, self.analyst)
            self.assertNotIn("diagnostics", summary)
            self.assertEqual(tuple(summary[key] for key in ("created_count", "revised_count", "unchanged_count")), counts)
            self.assertEqual(PriceObservation.objects.filter(run=run).count(), sum(counts[:2]))

        reasons = Counter({"Duplicate date in the ICO PDF": 2, "Price must be positive": 1})
        self.assertEqual((changed.rows_received, changed.rejected_count), (5, 3))
        issues = changed.issues.all()
        self.assertEqual(Counter(issues.values_list("reason", flat=True)), reasons)
        diagnostics = self.run_detail(changed, self.admin)["diagnostics"]
        api_issues = diagnostics["quality_issues"]
        self.assertEqual(api_issues["count"], changed.rejected_count)
        self.assertEqual(Counter(row["reason"] for row in api_issues["results"]), reasons)
        self.assertEqual(diagnostics["raw_document"]["id"], changed.raw_document_id)
        self.assertTrue(all(set(row) == {"id", "reason"} for row in api_issues["results"]))

        prices = self.client.get(reverse("price-list"), {"source": "ico", "series": "robustas"}).json()
        self.assertEqual(
            [(row["effective_date"], Decimal(row["value"]), row["revision"], row["run_id"]) for row in prices["results"]],
            [("2026-10-02", Decimal("154"), 2, changed.pk), ("2026-10-01", Decimal("140"), 1, first.pk)],
        )
        old_price = PriceObservation.objects.get(series__code="robustas", run=first, effective_date=date(2026, 10, 2))
        self.assertFalse(old_price.is_current)
        self.assertEqual(old_price.value, Decimal("150"))

    @patch("market.collection.timezone.now", return_value=datetime(2026, 10, 3, 12, tzinfo=UTC))
    def test_failed_and_empty_collections_do_not_replace_last_valid_observation(self, clock):
        expected_at = clock.return_value
        missing_rule = DataQualityRule(
            DataCondition.MISSING, DataKind.PRICE, "ico", series_code="robustas", expected_at=expected_at,
        )
        with self.assertRaises(HTTPError):
            self.collect(status=503)
        failed = CollectionRun.objects.get()
        failed_api = self.run_detail(failed, self.admin)
        self.assertEqual((failed_api["status"], failed_api["http_status"]), ("failed", 503))
        self.assertEqual(failed_api["diagnostics"]["error_type"], "HTTPError")
        self.assertNotIn(PRIVATE_ERROR, str(failed_api))
        self.assertIsNone(failed_api["collected_at"])
        self.assertIsNone(self.client.get(reverse("overview")).context["ico_price"])
        missing = evaluate_data_quality(missing_rule, evaluated_at=expected_at)
        self.assertEqual((missing.status, missing.reason_code), (ThresholdStatus.MET, "no_observation"))
        self.assertIsNone(missing.evidence)
        self.assertEqual(missing.latest_run.run_id, failed.pk)

        clock.return_value += timedelta(minutes=1)
        valid = self.collect(FIRST, SECOND)
        clock.return_value = datetime(2026, 11, 2, 11, tzinfo=UTC)
        with self.assertRaisesMessage(ValueError, "no valid daily prices"):
            self.collect("5-Oct", "6-Oct 200.00 280.00 260.00 220.00 0.00")
        empty = CollectionRun.objects.latest("pk")
        detail = self.run_detail(empty, self.admin)
        self.assertEqual((detail["status"], detail["http_status"]), ("failed", 200))
        self.assertEqual((detail["rows_received"], detail["rejected_count"], detail["created_count"]), (1, 1, 0))
        self.assertEqual(detail["diagnostics"]["quality_issues"]["count"], empty.issues.count())
        self.assertTrue(detail["collected_at"])
        self.assertFalse(PriceObservation.objects.filter(run=empty).exists())

        reference = datetime(2026, 11, 2, 12, tzinfo=UTC)
        with patch("cafeflow.views.timezone.now", return_value=reference):
            overview = self.client.get(reverse("overview"))
        card = overview.context["source_statuses"][0]
        self.assertEqual((card["result_style"], card["has_data"]), ("failure", True))
        observation = card["observations"][0]
        self.assertEqual((observation["effective"], observation["age"]), (date(2026, 10, 2), 31))
        self.assertEqual(observation["collected_at"], valid.collected_at)
        self.assertEqual(card["run"]["started_at"], empty.started_at)
        self.assertEqual(overview.context["ico_price"]["value"], Decimal("150"))
        stale = evaluate_data_quality(
            DataQualityRule(DataCondition.STALE, DataKind.PRICE, "ico", series_code="robustas", threshold=30),
            evaluated_at=reference,
        )
        self.assertEqual((stale.status, stale.reason_code, stale.age), (ThresholdStatus.MET, "stale", observation["age"]))
        self.assertEqual((stale.evidence.run_id, stale.latest_run.run_id), (valid.pk, empty.pk))
        available = evaluate_data_quality(missing_rule, evaluated_at=reference)
        self.assertEqual((available.status, available.reason_code), (ThresholdStatus.NOT_MET, "observation_available"))
        self.assertEqual(available.evidence.observation_id, stale.evidence.observation_id)
