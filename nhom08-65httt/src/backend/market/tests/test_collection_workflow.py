import json
import os
from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from alerts.models import AlertEvent
from alerts.test_pipeline import AT, price_config, rule_for, visible_market
from cafeflow.alert_records import AlertType
from market.frankfurter import FRANKFURTER_LOCK_KEY
from market.news_collection import NEWS_LOCK_KEY
from market.giacaphe_collection import GIACAPHE_LOCK_KEY
from market.giacaphe_news import FEED_URL
from market.models import CollectionRun, Source
from market.vcb_collection import DEFAULT_XML_URL, VCB_LOCK_KEY


class CollectionWorkflowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.price, cls.fx = visible_market()
        cls.ico_run = cls.price.run
        CollectionRun.objects.filter(pk=cls.ico_run.pk).update(finished_at=AT, http_status=200)
        cls.ico_run.refresh_from_db()
        cls.giacaphe = Source.objects.create(code="giacaphe", name="Giacaphe")
        cls.alert_rule = rule_for(AlertType.MARKET_PRICE_THRESHOLD, price_config(cls.price))

    def setUp(self):
        self.client = APIClient()
        self.token_patch = patch.dict(os.environ, {
            "N8N_INTERNAL_TOKEN": "fixture-scheduler-token",
            "N8N_ALERT_CONFIG": "",
            "VCB_XML_URL": "",
        })
        self.token_patch.start()
        self.addCleanup(self.token_patch.stop)

    def post(self, name, *, pk=None, payload=None, token="fixture-scheduler-token"):
        url = reverse(name, args=[pk] if pk is not None else [])
        return self.client.post(url, payload if payload is not None else {}, format="json",
                                HTTP_X_INTERNAL_TOKEN=token)

    def post_alerts(self, run):
        return self.post("internal-collection-alerts", pk=run.pk)

    def set_rules(self, stream="ico", rule_ids=None, priorities=None):
        os.environ["N8N_ALERT_CONFIG"] = json.dumps({
            "policy_version": "fixture-v1",
            "priority_by_type": priorities or {AlertType.MARKET_PRICE_THRESHOLD: "medium"},
            "rule_ids_by_stream": {stream: rule_ids if rule_ids is not None else [self.alert_rule.pk]},
        })

    def test_collectors_validate_token_payload_and_use_server_source(self):
        destinations = (
            ("internal-collect-vcb", "collect_vcb", (DEFAULT_XML_URL,)),
            ("internal-collect-frankfurter", "collect_frankfurter", ()),
            ("internal-collect-giacaphe", "collect_giacaphe", ()),
        )
        for endpoint, collector, args in destinations:
            with self.subTest(collector=collector), patch(f"market.internal_views.{collector}") as service:
                service.return_value = self.ico_run
                self.assertEqual(self.post(endpoint, token="bad").status_code, 403)
                invalid = self.post(endpoint, payload={"url": "https://example.test/"})
                self.assertEqual(invalid.status_code, 400)
                service.assert_not_called()
                response = self.post(endpoint)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.data["run_id"], self.ico_run.pk)
                self.assertEqual(response.data["http_status"], 200)
                self.assertNotIn("source_url", response.data)
                service.assert_called_once_with(*args)

    def test_lock_and_source_failure_are_reported_without_sensitive_detail(self):
        self.assertEqual(len({VCB_LOCK_KEY, GIACAPHE_LOCK_KEY, NEWS_LOCK_KEY, FRANKFURTER_LOCK_KEY}), 4)
        for error, code, reason in (
            (RuntimeError("A collection is already running"), 409, "collection_locked"),
            (ValueError("https://example.test/?credential=secret"), 502, "collection_failed"),
        ):
            with patch("market.internal_views.collect_vcb", side_effect=error):
                response = self.post("internal-collect-vcb")
                self.assertEqual((response.status_code, response.data["code"]), (code, reason))
                self.assertNotIn("secret", str(response.data))

    def test_price_runs_do_not_hide_news_freshness_failure(self):
        CollectionRun.objects.create(
            source=self.giacaphe, source_url=FEED_URL, status=CollectionRun.Status.FAILED,
        )
        CollectionRun.objects.create(
            source=self.giacaphe, source_url="https://giacaphe.com/gia-ca-phe-noi-dia/",
            collected_at=timezone.now(), status=CollectionRun.Status.SUCCEEDED,
        )
        response = self.client.get(reverse("internal-giacaphe-news-status"),
                                   HTTP_X_INTERNAL_TOKEN="fixture-scheduler-token")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["latest_run_status"], "failed")
        self.assertTrue(response.data["is_stale"])

    def test_alerts_require_token_and_a_successful_supported_run(self):
        bad = self.post("internal-collection-alerts", pk=self.ico_run.pk, token="")
        self.assertEqual((bad.status_code, bad.data["code"]), (403, "forbidden"))
        missing = self.post("internal-collection-alerts", pk=999999)
        self.assertEqual((missing.status_code, missing.data["code"]), (404, "run_not_found"))
        failed = CollectionRun.objects.create(source=self.ico_run.source, status=CollectionRun.Status.FAILED,
                                              finished_at=AT)
        invalid = self.post_alerts(failed)
        self.assertEqual((invalid.status_code, invalid.data["code"]), (409, "run_not_eligible"))
        skipped = self.post_alerts(self.ico_run)
        self.assertEqual((skipped.status_code, skipped.data["status"]), (200, "skipped"))
        self.assertFalse(AlertEvent.objects.exists())

    def test_configured_alert_creates_then_reuses_event_for_the_same_run(self):
        self.set_rules()
        first = self.post_alerts(self.ico_run)
        self.assertEqual(first.status_code, 200, first.data)
        second = self.post_alerts(self.ico_run)
        self.assertEqual(second.status_code, 200, second.data)
        self.assertEqual(first.data["results"][0]["status"], "created")
        self.assertEqual(second.data["results"][0]["status"], "existing")
        self.assertEqual(first.data["results"][0]["event_id"], second.data["results"][0]["event_id"])
        self.assertEqual(AlertEvent.objects.count(), 1)

    def test_alert_config_rejects_wrong_stream_and_invalid_policy(self):
        self.set_rules(stream="vcb")
        CollectionRun.objects.filter(pk=self.fx.run_id).update(finished_at=AT)
        response = self.post_alerts(self.fx.run)
        self.assertEqual((response.status_code, response.data["code"]), (503, "alert_config_invalid"))
        os.environ["N8N_ALERT_CONFIG"] = "['not an object']"
        response = self.post_alerts(self.ico_run)
        self.assertEqual((response.status_code, response.data["code"]), (503, "alert_config_invalid"))
        self.assertFalse(AlertEvent.objects.exists())

    def test_alert_evaluator_error_is_a_failed_workflow_step(self):
        broken = rule_for(AlertType.MARKET_PRICE_THRESHOLD, {"series_id": self.price.series_id},
                          code="broken-rule")
        self.set_rules(rule_ids=[broken.pk])
        result = self.post_alerts(self.ico_run)
        self.assertEqual((result.status_code, result.data["status"]), (502, "failed"))
        self.assertEqual(result.data["results"][0]["reason_code"], "invalid_rule_configuration")
        self.assertFalse(AlertEvent.objects.exists())
