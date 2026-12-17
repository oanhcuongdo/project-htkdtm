from datetime import UTC, datetime, timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.roles import ADMIN_GROUP, ANALYST_GROUP
from market.models import CollectionRun, QualityIssue, RawDocument, Source


RUNS = "/api/v1/collection-runs/"
BOUNDARY = datetime(2026, 12, 4, 17, tzinfo=UTC)
PRIVATE_URL = "https://collector.example/path?token=private-query"
PRIVATE_ROW = "private row from partner feed"


class CollectionRunAPITests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = cls.user("admin", ADMIN_GROUP)
        cls.analyst = cls.user("analyst", ANALYST_GROUP)
        cls.outsider = cls.user("outsider")
        cls.root = get_user_model().objects.create_user(username="root", is_superuser=True)
        cls.ico = Source.objects.create(code="ico", name="ICO")
        cls.vcb = Source.objects.create(code="vietcombank", name="Vietcombank")
        cls.raw = RawDocument.objects.create(
            source=cls.ico, source_url=PRIVATE_URL, content_hash="a" * 64, payload=b"private payload",
            first_collected_at=BOUNDARY,
        )
        cls.failed = cls.run_at(
            cls.ico, BOUNDARY, status=CollectionRun.Status.FAILED, http_status=502, raw_document=cls.raw,
            error=f"HTTPError: request failed for {PRIVATE_URL}", rows_received=3, rejected_count=2,
        )
        cls.success = cls.run_at(
            cls.ico, BOUNDARY - timedelta(seconds=1), status=CollectionRun.Status.SUCCEEDED, http_status=200,
            collected_at=BOUNDARY, finished_at=BOUNDARY, rows_received=6, created_count=2,
            revised_count=1, unchanged_count=3,
        )
        cls.running = cls.run_at(cls.vcb, BOUNDARY + timedelta(seconds=1))
        cls.issue = QualityIssue.objects.create(run=cls.failed, reason="Price must be positive", line=PRIVATE_ROW)
        QualityIssue.objects.create(run=cls.failed, reason=f"Unexpected source text: {PRIVATE_URL}", line=PRIVATE_ROW)

    @classmethod
    def user(cls, name, role=None):
        user = get_user_model().objects.create_user(username=name)
        if role:
            user.groups.add(Group.objects.get_or_create(name=role)[0])
        return user

    @classmethod
    def run_at(cls, source, started_at, **values):
        run = CollectionRun.objects.create(source=source, source_url=PRIVATE_URL, **values)
        CollectionRun.objects.filter(pk=run.pk).update(started_at=started_at)
        return run

    def setUp(self):
        self.client = APIClient()
        self.client.force_login(self.analyst)

    def detail(self, run):
        return f"{RUNS}{run.pk}/"

    def test_list_and_detail_require_an_active_role(self):
        for user in (None, self.outsider):
            self.client.logout()
            if user is not None:
                self.client.force_login(user)
            for path in (RUNS, self.detail(self.failed)):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 403)
                self.assertEqual(response.data["code"], "not_authenticated" if user is None else "permission_denied")
                self.assertEqual(set(response.data), {"code", "detail", "fields"})

        self.client.force_login(self.analyst)
        self.assertEqual(self.client.get(RUNS).status_code, 200)
        self.assertEqual(self.client.get(self.detail(self.failed)).status_code, 200)

    def test_summary_contains_no_diagnostics_or_raw_fields(self):
        paths = (RUNS, self.detail(self.failed))
        for path in paths:
            response = self.client.get(path)
            self.assertEqual(response.status_code, 200)
            self.assertNotIn("diagnostics", response.content.decode())
            self.assertNotIn("raw_document", response.content.decode())
            self.assertNotIn("private", response.content.decode())
        failed = self.client.get(self.detail(self.failed)).data
        self.assertEqual(failed["source"], "ico")
        self.assertEqual(failed["source_name"], "ICO")
        self.assertEqual(failed["http_status"], 502)
        self.assertEqual(failed["rows_received"], 3)
        self.assertEqual(failed["rejected_count"], 2)
        self.assertIsNone(failed["collected_at"])
        self.assertIsNone(failed["finished_at"])

    def test_admin_and_superuser_see_only_safe_diagnostics_on_detail(self):
        for user in (self.admin, self.root):
            self.client.force_login(user)
            response = self.client.get(self.detail(self.failed))
            self.assertEqual(response.status_code, 200)
            diagnostics = response.data["diagnostics"]
            self.assertEqual(diagnostics["error_type"], "HTTPError")
            self.assertEqual(diagnostics["raw_document"]["id"], self.raw.pk)
            self.assertEqual(diagnostics["raw_document"]["content_hash"], "a" * 64)
            self.assertEqual(diagnostics["quality_issues"]["count"], 2)
            self.assertEqual(diagnostics["quality_issues"]["results"][0], {
                "id": self.issue.pk, "reason": "Price must be positive",
            })
            self.assertEqual(
                diagnostics["quality_issues"]["results"][1]["reason"], "See collector logs for details.",
            )
            self.assertNotIn("private", response.content.decode())
            self.assertNotIn("diagnostics", self.client.get(RUNS).content.decode())

        current = self.client.get(self.detail(self.running)).data["diagnostics"]
        self.assertIsNone(current["error_type"])
        self.assertIsNone(current["raw_document"])
        self.assertEqual(current["quality_issues"]["results"], [])

    def test_filters_combine_and_dates_are_vietnam_local(self):
        with timezone.override("UTC"):
            response = self.client.get(RUNS, {
                "source": "ico", "status": "failed", "started_from": "2026-12-05", "started_to": "2026-12-05",
            })
        self.assertEqual(response.status_code, 200)
        self.assertEqual([run["id"] for run in response.data["results"]], [self.failed.pk])
        response = self.client.get(RUNS, {"started_to": "2026-12-04"})
        self.assertEqual([run["id"] for run in response.data["results"]], [self.success.pk])
        self.assertEqual(self.client.get(RUNS, {"source": "missing"}).data["count"], 0)

    def test_invalid_filters_missing_run_and_write(self):
        for filters, field in (
            ({"status": "done"}, "status"), ({"source": "invalid slug!"}, "source"),
            ({"started_from": "2026-02-30"}, "started_from"),
            ({"started_from": "2026-12-06", "started_to": "2026-12-05"}, "started_to"),
        ):
            response = self.client.get(RUNS, filters)
            self.assertEqual(response.status_code, 400)
            self.assertIn(field, response.data["fields"])
        for pk in (9999999, 2**63):
            response = self.client.get(f"{RUNS}{pk}/")
            self.assertEqual((response.status_code, response.data["code"]), (404, "not_found"))
        self.assertEqual(self.client.post(RUNS, {}, format="json").status_code, 405)

    def test_run_and_diagnostic_issue_pagination(self):
        for _ in range(24):
            self.run_at(self.ico, BOUNDARY)
            QualityIssue.objects.create(run=self.failed, reason="Price must be positive", line=PRIVATE_ROW)
        first = self.client.get(RUNS).data
        second = self.client.get(RUNS, {"page": 2}).data
        self.assertEqual(first["count"], 27)
        self.assertEqual(len(first["results"]), 25)
        self.assertTrue(first["next"].endswith("?page=2"))
        self.assertEqual([run["id"] for run in second["results"]], [self.failed.pk, self.success.pk])
        self.assertEqual(self.client.get(RUNS, {"page": 3}).status_code, 404)

        self.client.force_login(self.admin)
        first = self.client.get(self.detail(self.failed)).data["diagnostics"]["quality_issues"]
        second = self.client.get(self.detail(self.failed), {"issues_page": 2}).data["diagnostics"]["quality_issues"]
        self.assertEqual(first["count"], 26)
        self.assertEqual(len(first["results"]), 25)
        self.assertTrue(first["next"].endswith("?issues_page=2"))
        self.assertEqual(len(second["results"]), 1)
