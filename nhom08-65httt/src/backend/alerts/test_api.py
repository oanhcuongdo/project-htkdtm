from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest.mock import patch
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.db import IntegrityError, connections, transaction
from django.http import HttpRequest
from django.middleware.csrf import get_token
from django.test import TestCase, TransactionTestCase
from django.urls import reverse
from rest_framework.test import APIClient

from accounts.roles import ADMIN_GROUP, ANALYST_GROUP
from cafeflow.alert_records import AlertType

from .models import AlertActionLog, AlertAssignment
from .test_ingestion import create_rule, make_alert, make_snapshot


def make_user(username, role=None):
    user = get_user_model().objects.create_user(username=username)
    if role:
        user.groups.add(Group.objects.get_or_create(name=role)[0])
    return user


def request_payload(version, **change):
    return {"expected_version": version, "request_id": str(uuid4()), **change}


class AlertAPITests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = make_user("admin", ADMIN_GROUP)
        cls.owner = make_user("owner", ANALYST_GROUP)
        cls.other = make_user("other", ANALYST_GROUP)
        cls.outsider = make_user("outsider")
        cls.event = make_alert()
        cls.budget = make_alert(
            create_rule(AlertType.PROCUREMENT_BUDGET_EXCEEDED), scenario=make_snapshot(cls.owner), key="b" * 64,
        )

    def setUp(self):
        self.client = APIClient()
        self.client.force_login(self.admin)
        self.list_url = reverse("alert-api-list")
        self.history_url = reverse("alert-api-history")
        self.detail_url = reverse("alert-api-detail", args=[self.event.pk])
        self.actions_url = reverse("alert-api-actions", args=[self.event.pk])
        self.assignment_url = reverse("alert-api-assignment", args=[self.event.pk])

    def post(self, url, values):
        return self.client.post(url, values, format="json")

    def make_history_log(self, alert, *, version=2, actor=None, from_assignee=None, to_assignee=None):
        kind = "assignment" if from_assignee or to_assignee else "transition"
        return AlertActionLog.objects.create(
            alert=alert,
            actor=actor or self.admin,
            kind=kind,
            request_id=uuid4(),
            from_status="open",
            to_status="open" if kind == "assignment" else "in_progress",
            from_assignee=from_assignee,
            to_assignee=to_assignee,
            note="history fixture",
            alert_version=version,
        )

    def test_history_admin_sees_logs_from_multiple_alerts(self):
        event_log = self.make_history_log(self.event)
        budget_log = self.make_history_log(self.budget)

        response = self.client.get(self.history_url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 2)
        self.assertEqual({row["id"] for row in response.data["results"]}, {event_log.pk, budget_log.pk})
        self.assertEqual(
            {row["alert_id"] for row in response.data["results"]},
            {self.event.pk, self.budget.pk},
        )

    def test_history_analyst_sees_only_logs_for_visible_alerts(self):
        public_log = self.make_history_log(self.event)
        budget_log = self.make_history_log(self.budget)

        self.client.force_login(self.owner)
        owner_response = self.client.get(self.history_url)
        self.assertEqual(owner_response.status_code, 200)
        self.assertEqual({row["id"] for row in owner_response.data["results"]}, {public_log.pk, budget_log.pk})

        self.client.force_login(self.other)
        other_response = self.client.get(self.history_url)
        self.assertEqual(other_response.status_code, 200)
        self.assertEqual({row["id"] for row in other_response.data["results"]}, {public_log.pk})
        self.assertNotIn(self.budget.pk, {row["alert_id"] for row in other_response.data["results"]})
        self.assertEqual(
            self.client.get(reverse("alert-api-actions", args=[self.budget.pk])).status_code,
            404,
        )

    def test_history_pagination_and_stable_newest_first_order(self):
        logs = [self.make_history_log(self.event, version=index + 2) for index in range(27)]
        expected_ids = list(
            AlertActionLog.objects.order_by("-created_at", "-pk").values_list("pk", flat=True)
        )

        first = self.client.get(self.history_url)
        second = self.client.get(self.history_url, {"page": 2})

        self.assertEqual(first.status_code, 200)
        self.assertEqual(first.data["count"], 27)
        self.assertEqual(len(first.data["results"]), 25)
        self.assertIsNotNone(first.data["next"])
        self.assertIsNone(first.data["previous"])
        self.assertEqual(len(second.data["results"]), 2)
        self.assertIsNone(second.data["next"])
        self.assertIsNotNone(second.data["previous"])
        result_ids = [row["id"] for row in first.data["results"] + second.data["results"]]
        self.assertEqual(result_ids, expected_ids)
        self.assertEqual(set(result_ids), {log.pk for log in logs})

    def test_per_alert_history_pagination_order_and_empty_page(self):
        logs = [self.make_history_log(self.event, version=index + 2) for index in range(27)]
        expected_ids = list(
            AlertActionLog.objects.filter(alert=self.event).order_by("-created_at", "-pk").values_list("pk", flat=True)
        )
        url = reverse("alert-api-actions", args=[self.event.pk])

        first = self.client.get(url)
        second = self.client.get(url, {"page": 2})
        empty = self.client.get(reverse("alert-api-actions", args=[self.budget.pk]))

        self.assertEqual(first.status_code, 200)
        self.assertEqual(first.data["count"], 27)
        self.assertEqual(len(first.data["results"]), 25)
        self.assertIsNotNone(first.data["next"])
        self.assertIsNone(first.data["previous"])
        self.assertEqual(len(second.data["results"]), 2)
        self.assertIsNone(second.data["next"])
        self.assertIsNotNone(second.data["previous"])
        self.assertEqual(
            [row["id"] for row in first.data["results"] + second.data["results"]], expected_ids,
        )
        self.assertEqual({row["id"] for row in first.data["results"] + second.data["results"]},
                         {log.pk for log in logs})
        self.assertEqual((empty.status_code, empty.data["count"], empty.data["results"]), (200, 0, []))
        self.assertEqual(self.client.get(url, {"page": 3}).status_code, 404)

    def test_alert_list_pagination_preserves_combined_filters_and_empty_results(self):
        rule = create_rule(version="list-pagination")
        for index in range(24):
            make_alert(rule=rule, key=f"{index + 10:064x}")
        low = make_alert(rule=rule, key=f"{50:064x}", priority="low")

        first = self.client.get(self.list_url, {"status": "open", "priority": "high"})
        second = self.client.get(self.list_url, {"status": "open", "priority": "high", "page": 2})
        empty = self.client.get(self.list_url, {"status": "resolved", "priority": "high"})

        self.assertEqual(first.status_code, 200)
        self.assertEqual(first.data["count"], 26)
        self.assertEqual(len(first.data["results"]), 25)
        self.assertIn("status=open", first.data["next"])
        self.assertIn("priority=high", first.data["next"])
        self.assertIn("page=2", first.data["next"])
        self.assertEqual(len(second.data["results"]), 1)
        self.assertIsNone(second.data["next"])
        self.assertIsNotNone(second.data["previous"])
        self.assertEqual((empty.status_code, empty.data["count"], empty.data["results"]), (200, 0, []))
        self.assertEqual(self.client.get(self.list_url, {"page": 3}).status_code, 404)

    def test_history_includes_usernames_and_preserves_null_assignees(self):
        assigned = self.make_history_log(self.event, version=2, to_assignee=self.owner)
        reassigned = self.make_history_log(
            self.event, version=3, from_assignee=self.owner, to_assignee=self.other,
        )
        unassigned = self.make_history_log(
            self.event, version=4, from_assignee=self.other,
        )

        response = self.client.get(self.history_url)
        results = {row["id"]: row for row in response.data["results"]}

        self.assertEqual(results[assigned.pk]["actor"], {"id": self.admin.pk, "username": "admin"})
        self.assertIsNone(results[assigned.pk]["from_assignee"])
        self.assertEqual(
            results[assigned.pk]["to_assignee"],
            {"id": self.owner.pk, "username": "owner"},
        )
        self.assertEqual(
            results[reassigned.pk]["from_assignee"],
            {"id": self.owner.pk, "username": "owner"},
        )
        self.assertEqual(
            results[reassigned.pk]["to_assignee"],
            {"id": self.other.pk, "username": "other"},
        )
        self.assertEqual(
            results[unassigned.pk]["from_assignee"],
            {"id": self.other.pk, "username": "other"},
        )
        self.assertIsNone(results[unassigned.pk]["to_assignee"])

    def test_history_requires_authentication_and_keeps_existing_alert_apis(self):
        self.make_history_log(self.event)
        self.client.logout()
        self.assertEqual(self.client.get(self.history_url).status_code, 403)

        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(self.list_url).status_code, 200)
        self.assertEqual(self.client.get(self.detail_url).status_code, 200)
        self.assertEqual(self.client.get(self.actions_url).status_code, 200)

    def test_assignee_options_match_assignment_policy(self):
        url = reverse("alert-api-assignees")
        self.admin.groups.add(Group.objects.get(name=ANALYST_GROUP))
        inactive = make_user("inactive-analyst", ANALYST_GROUP)
        inactive.is_active = False
        inactive.save(update_fields=["is_active"])
        superuser = make_user("root")
        superuser.is_superuser = True
        superuser.save(update_fields=["is_superuser"])
        for user in (self.admin, superuser):
            self.client.force_login(user)
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.data["count"], 4)
            self.assertEqual(response.data["results"], [
                {"id": item.pk, "username": item.username}
                for item in (self.admin, self.other, self.owner, superuser)
            ])

        response = self.client.get(url, {"q": " OwN "})
        self.assertEqual(response.data["results"], [{"id": self.owner.pk, "username": "owner"}])
        response = self.client.get(url, {"q": "x" * 151})
        self.assertEqual(response.status_code, 400)
        self.assertIn("q", response.data["fields"])

        for unavailable in (self.outsider, inactive):
            denied = self.post(self.assignment_url, request_payload(1, assignee_id=unavailable.pk))
            self.assertEqual((denied.status_code, denied.data["code"]), (400, "invalid_assignee"))
        selected = self.post(self.assignment_url, request_payload(1, assignee_id=superuser.pk))
        self.assertEqual(selected.status_code, 201, selected.data)
        self.assertEqual(selected.data["assignee_id"], superuser.pk)

    def test_assignee_options_require_admin(self):
        url = reverse("alert-api-assignees")
        for user in (self.owner, self.outsider):
            self.client.force_login(user)
            response = self.client.get(url)
            self.assertEqual((response.status_code, response.data["code"]), (403, "permission_denied"))
        self.client.logout()
        response = self.client.get(url)
        self.assertEqual((response.status_code, response.data["code"]), (403, "not_authenticated"))

    def test_assignee_options_are_paginated(self):
        url = reverse("alert-api-assignees")
        for index in range(24):
            make_user(f"member-{index:02d}", ANALYST_GROUP)
        first = self.client.get(url).json()
        second = self.client.get(url, {"page": 2}).json()
        self.assertEqual(first["count"], 27)
        self.assertEqual(len(first["results"]), 25)
        self.assertIsNotNone(first["next"])
        self.assertEqual(
            second["results"],
            [{"id": user.pk, "username": user.username} for user in (self.other, self.owner)],
        )

    def test_assignee_search_filter_is_preserved_across_pages(self):
        for index in range(26):
            make_user(f"pagination-assignee-{index:02d}", ANALYST_GROUP)
        url = reverse("alert-api-assignees")

        first = self.client.get(url, {"q": "pagination-assignee"})
        second = self.client.get(url, {"q": "pagination-assignee", "page": 2})

        self.assertEqual(first.data["count"], 26)
        self.assertEqual(len(first.data["results"]), 25)
        self.assertIn("q=pagination-assignee", first.data["next"])
        self.assertIn("page=2", first.data["next"])
        self.assertEqual(len(second.data["results"]), 1)
        self.assertIsNone(second.data["next"])
        self.assertEqual(self.client.get(url, {"q": "no-such-user"}).data["results"], [])
        self.assertEqual(self.client.get(url, {"q": "pagination-assignee", "page": 2}).status_code, 200)
        self.assertEqual(self.client.get(url, {"q": "pagination-assignee", "page": 3}).status_code, 404)

    def test_scope_list_detail_and_history(self):
        self.assertEqual(self.client.get(self.list_url).json()["count"], 2)
        self.client.force_login(self.owner)
        self.assertEqual(self.client.get(self.list_url).json()["count"], 2)
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(self.list_url).json()["count"], 1)
        for route in ("alert-api-detail", "alert-api-actions"):
            self.assertEqual(self.client.get(reverse(route, args=[self.budget.pk])).status_code, 404)
        detail = self.client.get(self.detail_url).json()
        self.assertEqual(detail["allowed_transitions"], [])
        self.assertIsNone(detail["plan_id"])
        self.assertIsNone(detail["assignee"])
        self.assertIsNone(detail["evidence"]["records"][0]["source_url"])
        self.client.force_login(self.outsider)
        self.assertEqual(self.client.get(self.list_url).status_code, 403)
        self.client.logout()
        self.assertEqual(self.client.get(self.actions_url).status_code, 403)

    def test_assignment_updates_scope_and_audit(self):
        assignment_url = reverse("alert-api-assignment", args=[self.budget.pk])
        detail_url = reverse("alert-api-detail", args=[self.budget.pk])
        response = self.post(assignment_url, request_payload(1, assignee_id=self.other.pk))
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["version"], 2)
        self.assertEqual(response.data["action"]["kind"], "assignment")
        self.assertEqual(response.data["action"]["actor_id"], self.admin.pk)
        self.assertEqual(response.data["action"]["to_assignee_id"], self.other.pk)
        self.assertEqual(response.data["action"]["actor"], {"id": self.admin.pk, "username": self.admin.username})
        self.assertIsNone(response.data["action"]["from_assignee"])
        self.assertEqual(
            response.data["action"]["to_assignee"],
            {"id": self.other.pk, "username": self.other.username},
        )
        assigned_detail = self.client.get(detail_url).json()
        self.assertEqual(assigned_detail["assignee"], {"id": self.other.pk, "username": self.other.username})
        history = self.client.get(reverse("alert-api-actions", args=[self.budget.pk])).json()["results"]
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]["kind"], "assignment")
        self.assertEqual(history[0]["actor"], {"id": self.admin.pk, "username": self.admin.username})
        self.assertIsNone(history[0]["from_assignee"])
        self.assertEqual(history[0]["to_assignee"], {"id": self.other.pk, "username": self.other.username})
        self.assertEqual(history[0]["actor_id"], self.admin.pk)
        self.assertEqual(history[0]["to_assignee_id"], self.other.pk)
        self.client.force_login(self.other)
        detail = self.client.get(detail_url).json()
        self.assertEqual(detail["allowed_transitions"], ["in_progress", "dismissed"])
        self.assertEqual(detail["snapshot_id"], self.budget.scenario_id)
        self.assertFalse(detail["can_assign"])
        self.assertEqual(self.post(assignment_url, request_payload(2, assignee_id=None)).status_code, 403)

        self.client.force_login(self.admin)
        response = self.post(assignment_url, request_payload(2, assignee_id=None))
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["action"]["from_assignee_id"], self.other.pk)
        self.assertFalse(AlertAssignment.objects.filter(alert=self.budget).exists())
        history = self.client.get(reverse("alert-api-actions", args=[self.budget.pk])).json()["results"]
        self.assertEqual(history[0]["from_assignee"], {"id": self.other.pk, "username": self.other.username})
        self.assertIsNone(history[0]["to_assignee"])
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(detail_url).status_code, 404)
        history = self.client.get(self.history_url)
        self.assertEqual(history.status_code, 200)
        self.assertNotIn(self.budget.pk, {row["alert_id"] for row in history.data["results"]})

    def test_analyst_cannot_assign_unassigned_alert(self):
        self.client.force_login(self.owner)

        detail = self.client.get(self.detail_url).json()
        response = self.post(self.assignment_url, request_payload(1, assignee_id=self.owner.pk))

        self.assertFalse(detail["can_assign"])
        self.assertEqual(detail["allowed_transitions"], [])
        self.assertEqual((response.status_code, response.data["code"]), (403, "permission_denied"))
        self.assertFalse(AlertAssignment.objects.filter(alert=self.event).exists())
        self.event.refresh_from_db()
        self.assertEqual(self.event.version, 1)
        self.assertFalse(self.event.action_logs.exists())

    def test_assignment_version_conflict_and_closed_alert_are_rejected(self):
        stale = self.post(self.assignment_url, request_payload(2, assignee_id=self.owner.pk))
        self.assertEqual((stale.status_code, stale.data["code"]), (409, "alert_version_conflict"))
        self.assertFalse(AlertAssignment.objects.filter(alert=self.event).exists())

        self.event.status = "resolved"
        self.event.save(update_fields=["status"])
        detail = self.client.get(self.detail_url).json()
        closed = self.post(self.assignment_url, request_payload(1, assignee_id=self.owner.pk))

        self.assertFalse(detail["can_assign"])
        self.assertEqual((closed.status_code, closed.data["code"]), (400, "assignment_closed"))
        self.assertFalse(AlertAssignment.objects.filter(alert=self.event).exists())

    def test_unassignment_version_conflict_and_lost_response_retry_are_safe(self):
        assigned = self.post(self.assignment_url, request_payload(1, assignee_id=self.owner.pk))
        self.assertEqual(assigned.status_code, 201, assigned.data)
        unassignment_url = self.assignment_url

        stale_payload = request_payload(1, assignee_id=None)
        stale = self.post(unassignment_url, stale_payload)
        self.assertEqual((stale.status_code, stale.data["code"]), (409, "alert_version_conflict"))
        self.assertTrue(AlertAssignment.objects.filter(alert=self.event, assignee=self.owner).exists())
        self.assertEqual(self.event.action_logs.count(), 1)

        payload = request_payload(2, assignee_id=None)
        first = self.post(unassignment_url, payload)
        self.assertEqual(first.status_code, 201, first.data)
        first_json = first.json()
        first = None  # Simulate losing the successful response after the server committed it.
        retry = self.post(unassignment_url, payload)

        self.assertEqual(retry.status_code, 200, retry.data)
        self.assertEqual(retry.json(), first_json)
        self.assertEqual(retry.data["action"]["request_id"], payload["request_id"])
        self.assertFalse(AlertAssignment.objects.filter(alert=self.event).exists())
        self.assertEqual(self.event.action_logs.count(), 2)
        self.assertEqual(self.event.action_logs.filter(request_id=payload["request_id"]).count(), 1)

    def test_versioned_transitions_idempotency_and_audit(self):
        self.client.force_login(self.owner)
        self.assertEqual(self.post(self.actions_url, request_payload(1, status="in_progress")).status_code, 403)
        self.client.force_login(self.admin)
        self.assertEqual(self.post(self.assignment_url, request_payload(1, assignee_id=self.owner.pk)).status_code, 201)
        self.client.force_login(self.owner)
        start = request_payload(2, status="in_progress")
        opened = self.post(self.actions_url, start)
        self.assertEqual(opened.status_code, 201, opened.data)
        self.assertEqual(opened.data["version"], 3)
        stale = self.post(self.actions_url, request_payload(2, status="resolved", note="reviewed"))
        self.assertEqual((stale.status_code, stale.data["code"]), (409, "alert_version_conflict"))
        missing_note = self.post(self.actions_url, request_payload(3, status="resolved", note=" "))
        self.assertEqual((missing_note.status_code, missing_note.data["code"]), (400, "note_required"))
        resolved = self.post(self.actions_url, request_payload(3, status="resolved", note="reviewed"))
        self.assertEqual(resolved.status_code, 201, resolved.data)
        replay = self.post(self.actions_url, start)
        self.assertEqual(replay.status_code, 200)
        self.assertEqual(replay.json(), opened.json())
        conflict = self.post(self.actions_url, start | {"note": "different"})
        self.assertEqual((conflict.status_code, conflict.data["code"]), (409, "request_id_conflict"))
        closed = self.post(self.actions_url, request_payload(4, status="in_progress"))
        self.assertEqual((closed.status_code, closed.data["code"]), (400, "invalid_transition"))
        rows = self.client.get(self.actions_url).json()["results"]
        self.assertEqual([row["alert_version"] for row in rows], [4, 3, 2])
        self.assertEqual(rows[0]["from_status"], "in_progress")
        self.assertEqual(rows[0]["actor_id"], self.owner.pk)
        self.assertEqual(rows[0]["note"], "reviewed")

    def test_request_id_is_bound_to_actor_and_action_kind(self):
        original = request_payload(1, status="in_progress")
        self.assertEqual(self.post(self.actions_url, original).status_code, 201)
        assignment = original.copy()
        assignment.pop("status")
        assignment["assignee_id"] = self.owner.pk
        self.assertEqual(self.post(self.assignment_url, assignment).data["code"], "request_id_conflict")
        self.client.force_login(self.owner)
        denied = self.post(self.assignment_url, assignment)
        self.assertEqual((denied.status_code, denied.data["code"]), (403, "permission_denied"))
        another_admin = make_user("second-admin", ADMIN_GROUP)
        self.client.force_login(another_admin)
        self.assertEqual(self.post(self.actions_url, original).data["code"], "request_id_conflict")

    def test_bad_fields_and_csrf_are_rejected(self):
        bad = self.post(self.actions_url, request_payload(1, status="in_progress", actor_id=self.owner.pk))
        self.assertEqual(bad.status_code, 400)
        self.assertIn("actor_id", bad.data["fields"])
        bad = self.post(self.assignment_url, request_payload(1, assignee_id=self.outsider.pk))
        self.assertEqual(bad.data["code"], "invalid_assignee")
        bad = self.client.get(self.list_url, {"priority": "urgent"})
        self.assertEqual(bad.status_code, 400)
        self.assertEqual(self.client.get(self.list_url, {"priority": "low"}).json()["count"], 0)

        client = APIClient(enforce_csrf_checks=True)
        client.force_login(self.admin)
        data = request_payload(1, status="dismissed", note="verified")
        self.assertEqual(client.post(self.actions_url, data, format="json").status_code, 403)
        request = HttpRequest()
        token = get_token(request)
        client.cookies["csrftoken"] = request.META["CSRF_COOKIE"]
        response = client.post(self.actions_url, data, format="json", HTTP_X_CSRFTOKEN=token)
        self.assertEqual(response.status_code, 201, response.data)

    def test_log_failure_rolls_back_assignment_and_version(self):
        with patch("alerts.workflow.AlertActionLog.objects.create", side_effect=IntegrityError("audit failed")):
            with self.assertRaises(IntegrityError):
                self.post(self.assignment_url, request_payload(1, assignee_id=self.owner.pk))
        self.event.refresh_from_db()
        self.assertEqual(self.event.version, 1)
        self.assertFalse(AlertAssignment.objects.filter(alert=self.event).exists())

    def test_audit_log_is_append_only(self):
        response = self.post(self.actions_url, request_payload(1, status="in_progress"))
        self.assertEqual(response.status_code, 201, response.data)
        rows = AlertActionLog.objects.filter(alert=self.event)
        with self.assertRaises(IntegrityError), transaction.atomic():
            rows.update(note="changed")
        with self.assertRaises(IntegrityError), transaction.atomic():
            rows.delete()
        self.assertEqual(rows.count(), 1)


class AlertConcurrencyTests(TransactionTestCase):
    def test_two_concurrent_updates_cannot_both_use_the_same_version(self):
        admin = make_user("admin", ADMIN_GROUP)
        event = make_alert()
        url = reverse("alert-api-actions", args=[event.pk])
        barrier = Barrier(2)

        def update():
            client = APIClient()
            try:
                client.force_login(admin)
                barrier.wait(timeout=10)
                data = request_payload(1, status="in_progress")
                return client.post(url, data, format="json").status_code
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = [executor.submit(update) for _ in range(2)]
            self.assertEqual(sorted(future.result(timeout=15) for future in futures), [201, 409])
        event.refresh_from_db()
        self.assertEqual(event.version, 2)
        self.assertEqual(event.action_logs.count(), 1)
