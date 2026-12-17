from datetime import datetime, timedelta, timezone as dt_timezone
from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from market.models import CollectionRun, Source


TEST_INTERNAL_TOKEN = "test-only-internal-token-value"


class InternalGiacapheNewsCollectViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.source = Source.objects.create(code="giacaphe", name="Giacaphe.com")
        cls.url = reverse("internal-collect-giacaphe-news")

    def setUp(self):
        self.client = APIClient()

    def _headers(self, token=TEST_INTERNAL_TOKEN):
        return {"HTTP_X_INTERNAL_TOKEN": token}

    def test_get_is_not_allowed(self):
        self.assertEqual(self.client.get(self.url).status_code, 405)

    def test_missing_configuration_returns_503_without_collection(self):
        with (
            patch.dict("os.environ", {"N8N_INTERNAL_TOKEN": ""}, clear=False),
            patch("market.internal_views.collect_giacaphe_news") as collect,
        ):
            response = self.client.post(self.url, {}, format="json", **self._headers())
        self.assertEqual(response.status_code, 503)
        collect.assert_not_called()

    def test_invalid_token_returns_403_without_collection(self):
        with (
            patch.dict("os.environ", {"N8N_INTERNAL_TOKEN": TEST_INTERNAL_TOKEN}, clear=False),
            patch("market.internal_views.collect_giacaphe_news") as collect,
        ):
            response = self.client.post(self.url, {}, format="json", **self._headers("wrong"))
        self.assertEqual(response.status_code, 403)
        collect.assert_not_called()

    def test_nonempty_body_is_rejected(self):
        with (
            patch.dict("os.environ", {"N8N_INTERNAL_TOKEN": TEST_INTERNAL_TOKEN}, clear=False),
            patch("market.internal_views.collect_giacaphe_news") as collect,
        ):
            response = self.client.post(self.url, {"url": "https://example.test"}, format="json",
                                        **self._headers())
        self.assertEqual(response.status_code, 400)
        collect.assert_not_called()

    def test_returns_run_summary(self):
        now = datetime(2026, 12, 10, 1, 0, tzinfo=dt_timezone.utc)
        run = CollectionRun.objects.create(
            source=self.source,
            source_url="https://feeds.feedburner.com/giacaphe",
            started_at=now,
            collected_at=now,
            finished_at=now,
            status=CollectionRun.Status.SUCCEEDED,
            http_status=200,
            rows_received=20,
            created_count=2,
            revised_count=1,
            unchanged_count=17,
            rejected_count=0,
        )
        with (
            patch.dict("os.environ", {"N8N_INTERNAL_TOKEN": TEST_INTERNAL_TOKEN}, clear=False),
            patch("market.internal_views.collect_giacaphe_news", return_value=run) as collect,
        ):
            response = self.client.post(self.url, {}, format="json", **self._headers())
        self.assertEqual(response.status_code, 200)
        collect.assert_called_once_with()
        data = response.json()
        self.assertEqual(data["source"], "giacaphe")
        self.assertEqual(data["status"], "succeeded")
        self.assertEqual(data["rows_received"], 20)
        self.assertEqual(data["created_count"], 2)
        self.assertEqual(data["revised_count"], 1)
        self.assertEqual(data["unchanged_count"], 17)
        self.assertTrue(data["collected_at"].endswith("+07:00"))
        self.assertNotIn("error", data)

    def test_lock_returns_409(self):
        with (
            patch.dict("os.environ", {"N8N_INTERNAL_TOKEN": TEST_INTERNAL_TOKEN}, clear=False),
            patch("market.internal_views.collect_giacaphe_news",
                  side_effect=RuntimeError("A Giacaphe news collection is already running")),
        ):
            response = self.client.post(self.url, {}, format="json", **self._headers())
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["code"], "collection_locked")

    def test_failure_does_not_expose_exception(self):
        with (
            patch.dict("os.environ", {"N8N_INTERNAL_TOKEN": TEST_INTERNAL_TOKEN}, clear=False),
            patch("market.internal_views.collect_giacaphe_news",
                  side_effect=ValueError("sensitive upstream response")),
        ):
            response = self.client.post(self.url, {}, format="json", **self._headers())
        self.assertEqual(response.status_code, 502)
        self.assertEqual(response.json()["code"], "collection_failed")
        self.assertNotIn("sensitive", response.json()["detail"])


class InternalGiacapheNewsStatusViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.source = Source.objects.create(code="giacaphe", name="Giacaphe.com")
        cls.url = reverse("internal-giacaphe-news-status")

    def setUp(self):
        self.client = APIClient()

    def test_status_endpoint_requires_configured_internal_token(self):
        with (
            patch.dict("os.environ", {"N8N_INTERNAL_TOKEN": ""}, clear=False),
        ):
            response = self.client.get(self.url)
        self.assertEqual(response.status_code, 503)

        with patch.dict("os.environ", {"N8N_INTERNAL_TOKEN": TEST_INTERNAL_TOKEN}, clear=False):
            response = self.client.get(self.url, **{"HTTP_X_INTERNAL_TOKEN": "wrong"})
        self.assertEqual(response.status_code, 403)

    def test_status_reports_stale_when_no_successful_collection_exists(self):
        with patch.dict("os.environ", {"N8N_INTERNAL_TOKEN": TEST_INTERNAL_TOKEN}, clear=False):
            response = self.client.get(self.url, **{"HTTP_X_INTERNAL_TOKEN": TEST_INTERNAL_TOKEN})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["is_stale"])
        self.assertIsNone(response.json()["last_successful_collection"])

    def test_status_reports_freshness_from_latest_successful_collection(self):
        now = datetime.now(dt_timezone.utc)
        CollectionRun.objects.create(
            source=self.source,
            source_url="https://feeds.feedburner.com/giacaphe",
            collected_at=now - timedelta(hours=2),
            status=CollectionRun.Status.SUCCEEDED,
        )
        with (
            patch("market.internal_views.timezone.now", return_value=now),
            patch.dict("os.environ", {"N8N_INTERNAL_TOKEN": TEST_INTERNAL_TOKEN}, clear=False),
        ):
            response = self.client.get(self.url, **{"HTTP_X_INTERNAL_TOKEN": TEST_INTERNAL_TOKEN})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json()["is_stale"])
        self.assertEqual(response.json()["stale_after_hours"], 36)

    def test_status_exposes_latest_failed_run_even_when_last_success_is_fresh(self):
        now = datetime.now(dt_timezone.utc)
        failed_run = CollectionRun.objects.create(
            source=self.source,
            source_url="https://feeds.feedburner.com/giacaphe",
            status=CollectionRun.Status.FAILED,
        )
        CollectionRun.objects.filter(pk=failed_run.pk).update(started_at=now - timedelta(hours=1))
        successful_run = CollectionRun.objects.create(
            source=self.source,
            source_url="https://feeds.feedburner.com/giacaphe",
            collected_at=now - timedelta(hours=2),
            status=CollectionRun.Status.SUCCEEDED,
        )
        CollectionRun.objects.filter(pk=successful_run.pk).update(started_at=now - timedelta(hours=2))
        with (
            patch("market.internal_views.timezone.now", return_value=now),
            patch.dict("os.environ", {"N8N_INTERNAL_TOKEN": TEST_INTERNAL_TOKEN}, clear=False),
        ):
            response = self.client.get(self.url, **{"HTTP_X_INTERNAL_TOKEN": TEST_INTERNAL_TOKEN})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json()["is_stale"])
        self.assertEqual(response.json()["latest_run_status"], CollectionRun.Status.FAILED)

    def test_status_reports_stale_after_threshold_even_if_latest_run_succeeded(self):
        now = datetime.now(dt_timezone.utc)
        CollectionRun.objects.create(
            source=self.source,
            source_url="https://feeds.feedburner.com/giacaphe",
            collected_at=now - timedelta(hours=37),
            status=CollectionRun.Status.SUCCEEDED,
        )
        with (
            patch("market.internal_views.timezone.now", return_value=now),
            patch.dict("os.environ", {"N8N_INTERNAL_TOKEN": TEST_INTERNAL_TOKEN}, clear=False),
        ):
            response = self.client.get(self.url, **{"HTTP_X_INTERNAL_TOKEN": TEST_INTERNAL_TOKEN})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["is_stale"])
