from pathlib import Path
import re
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.http import HttpRequest
from django.middleware.csrf import get_token
from django.test import Client, TestCase, override_settings
from django.urls import include, path, reverse
from rest_framework.test import APIClient

from accounts.roles import ADMIN_GROUP, ANALYST_GROUP
from alerts.models import AlertActionLog, AlertAssignment
from alerts.test_ingestion import make_alert


urlpatterns = [
    path("", include("cafeflow.urls")),
    path("__preview/", include("cafeflow.preview_urls")),
]


@override_settings(DEBUG=True, ROOT_URLCONF="cafeflow.test_alert_assignment_ui")
class AlertAssignmentPreviewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.admin = User.objects.create_user(username="assignment-preview-admin")
        cls.admin.groups.add(Group.objects.get_or_create(name=ADMIN_GROUP)[0])
        cls.analyst = User.objects.create_user(username="assignment-preview-analyst")
        cls.analyst.groups.add(Group.objects.get_or_create(name=ANALYST_GROUP)[0])

    def test_alert_pages_require_an_active_allowed_role(self):
        User = get_user_model()
        admin = User.objects.create_user(username="alerts-page-admin")
        admin.groups.add(Group.objects.get_or_create(name=ADMIN_GROUP)[0])
        analyst = User.objects.create_user(username="alerts-page-analyst")
        analyst.groups.add(Group.objects.get_or_create(name=ANALYST_GROUP)[0])
        outsider = User.objects.create_user(username="alerts-page-outsider")
        inactive = User.objects.create_user(username="alerts-page-inactive", is_active=False)
        inactive.groups.add(Group.objects.get_or_create(name=ANALYST_GROUP)[0])
        superuser = User.objects.create_user(username="alerts-page-superuser", is_superuser=True)
        pages = (
            reverse("alerts-page"),
            reverse("alert-detail-page", args=[6]),
            reverse("alert-history-page"),
        )

        anonymous_client = Client()
        for page in pages:
            with self.subTest(user="anonymous", page=page):
                response = anonymous_client.get(page)
                self.assertRedirects(response, f"{reverse('news-login')}?next={page}")

        for username, user in (
            ("admin", admin), ("analyst", analyst), ("superuser", superuser),
        ):
            client = Client()
            client.force_login(user)
            for page in pages:
                with self.subTest(user=username, page=page):
                    self.assertEqual(client.get(page).status_code, 200)

        outsider_client = Client()
        outsider_client.force_login(outsider)
        for page in pages:
            with self.subTest(user="outsider", page=page):
                self.assertEqual(outsider_client.get(page).status_code, 403)

        inactive_client = Client()
        inactive_client.force_login(inactive)
        for page in pages:
            with self.subTest(user="inactive", page=page):
                self.assertIn(inactive_client.get(page).status_code, (302, 403))

    def test_assignment_controls_remain_admin_only_on_production_detail(self):
        pages = (
            (self.admin, True),
            (self.analyst, False),
        )
        for user, can_manage in pages:
            client = Client()
            client.force_login(user)
            response = client.get(reverse("alert-detail-page", args=[6]))
            self.assertEqual(response.status_code, 200)
            if can_manage:
                self.assertContains(response, "Phân công cảnh báo")
                self.assertContains(response, 'data-assignment-unassign hidden>Bỏ giao</button>')
            else:
                self.assertNotContains(response, "Phân công cảnh báo")
                self.assertNotContains(response, "data-assignment-panel")

    def test_debug_preview_pages_remain_available_without_login(self):
        for route, args in (
            ("preview-alerts", ()),
            ("preview-alert-detail", (6,)),
            ("preview-alert-history", ()),
        ):
            with self.subTest(route=route):
                self.assertEqual(Client().get(reverse(route, args=args)).status_code, 200)

    def test_admin_sees_assignment_card_and_api_endpoints(self):
        client = Client()
        client.force_login(self.admin)

        response = client.get(reverse("preview-alert-detail", args=[2]))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Phân công cảnh báo")
        self.assertContains(response, 'data-assignment-unassign hidden>Bỏ giao</button>')
        self.assertContains(response, 'data-assignees-endpoint="/api/v1/alerts/assignees/"')
        self.assertContains(response, 'data-assignment-endpoint="/api/v1/alerts/2/assignment/"')

    def test_analyst_does_not_receive_assignment_card_markup(self):
        client = Client()
        client.force_login(self.analyst)

        response = client.get(reverse("preview-alert-detail", args=[2]))

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "Phân công cảnh báo")
        self.assertNotContains(response, "data-assignment-panel")

    def test_detail_frontend_uses_assignment_and_transition_api_contract(self):
        backend = Path(__file__).resolve().parents[1]
        script = (backend / "static" / "cafeflow" / "alert_detail.js").read_text(encoding="utf-8")
        template = (backend / "templates" / "cafeflow" / "alert_detail.html").read_text(encoding="utf-8")

        self.assertIn('data-assignees-endpoint="{% url \'alert-api-assignees\' %}"', template)
        self.assertIn('data-assignment-endpoint="{% url \'alert-api-assignment\' alert_id %}"', template)
        self.assertIn('credentials: "same-origin"', script)
        self.assertIn('"X-CSRFToken": csrfInput.value', script)
        for key in ("assignee_id", "status", "expected_version", "request_id", "note"):
            self.assertIn(f"{key}:", script)
        self.assertIn("payload.next ? sameOriginAssigneesUrl(payload.next) : null", script)
        self.assertIn("body: JSON.stringify(transitionPendingPayload)", script)
        self.assertIn("body: JSON.stringify(assignmentPendingPayload)", script)
        for status in ("400", "403", "404", "409"):
            self.assertIn(f"response.status === {status}", script)
        self.assertIn("Hãy thử gửi lại cùng yêu cầu.", script)
        self.assertIn("Nút gửi lại sẽ dùng cùng request ID.", script)
        self.assertIn("transitionConflictDraft = { status: nextStatus, note }", script)

    def test_action_fetch_timeout_and_retries_keep_the_original_request(self):
        backend = Path(__file__).resolve().parents[1]
        script = (backend / "static" / "cafeflow" / "alert_detail.js").read_text(encoding="utf-8")

        self.assertIn("const actionTimeoutMs = 15000;", script)
        self.assertIn("const controller = new AbortController();", script)
        self.assertIn("controller.abort();", script)
        self.assertIn("fetchActionWithTimeout(assignmentEndpoint", script)
        self.assertIn("fetchActionWithTimeout(actionsEndpoint", script)
        self.assertIn("body: JSON.stringify(assignmentPendingPayload)", script)
        self.assertIn("body: JSON.stringify(transitionPendingPayload)", script)

        for function_name, pending_name, failure_text in (
            (
                "submitAssignment", "assignmentPendingPayload",
                'Mất kết nối khi ${wasUnassignment ? "bỏ giao" : "phân công"}',
            ),
            ("submitTransition", "transitionPendingPayload", "Mất kết nối khi chuyển trạng thái"),
        ):
            with self.subTest(action=function_name):
                match = re.search(
                    rf"async function {function_name}\([\s\S]*?\n    }} catch \(_error\) {{([\s\S]*?)\n    }} finally",
                    script,
                )
                self.assertIsNotNone(match)
                failure_handler = match.group(1)
                self.assertNotIn(f"{pending_name} = null", failure_handler)
                self.assertIn("TimeoutError", failure_handler)
                self.assertIn(failure_text, failure_handler)

    def test_assignment_retry_payload_survives_detail_reload_in_same_tab(self):
        backend = Path(__file__).resolve().parents[1]
        script = (backend / "static" / "cafeflow" / "alert_detail.js").read_text(encoding="utf-8")

        self.assertIn(
            "const assignmentPendingStorageKey = `cafeflow:alert:${root.dataset.alertId}:assignment-pending`;",
            script,
        )
        self.assertIn("let assignmentPendingPayload = restoreAssignmentPayload();", script)
        self.assertIn("window.sessionStorage.getItem(assignmentPendingStorageKey)", script)
        self.assertIn("window.sessionStorage.setItem(assignmentPendingStorageKey, JSON.stringify(assignmentPendingPayload))", script)
        self.assertIn("window.sessionStorage.removeItem(assignmentPendingStorageKey)", script)
        self.assertIn("const hasPendingAssignment = Boolean(assignmentPendingPayload);", script)
        self.assertIn("assignmentAssignee.value = String(assignmentPendingPayload.assignee_id);", script)

        create_payload = script.index("assignmentPendingPayload = {", script.index("async function submitAssignment"))
        persist_payload = script.index("if (!persistAssignmentPayload())", create_payload)
        send_request = script.index("fetchActionWithTimeout(assignmentEndpoint", persist_payload)
        self.assertLess(create_payload, persist_payload)
        self.assertLess(persist_payload, send_request)
        self.assertIn("body: JSON.stringify(assignmentPendingPayload)", script)

    def test_assignment_gate_allows_pending_retry_but_blocks_new_request_without_permission(self):
        script = (Path(__file__).resolve().parents[1] / "static" / "cafeflow" / "alert_detail.js").read_text(
            encoding="utf-8",
        )
        submit = re.search(r"async function submitAssignment\(event\) \{([\s\S]*?)\n  \}", script)

        self.assertIsNotNone(submit)
        self.assertIn(
            "if (assignmentSubmitting || !currentAlert || !currentAlert.can_assign) return;",
            submit.group(1),
        )
        send = re.search(r"async function sendPendingAssignment\(\) \{([\s\S]*?)\n  \}", script)
        self.assertIsNotNone(send)
        self.assertIn("body: JSON.stringify(assignmentPendingPayload)", send.group(1))

    def test_assignment_version_conflict_preserves_choice_and_waits_for_admin_confirmation(self):
        script = (Path(__file__).resolve().parents[1] / "static" / "cafeflow" / "alert_detail.js").read_text(
            encoding="utf-8",
        )
        conflict = re.search(
            r'if \(response\.status === 409 && responsePayload\?\.code === "alert_version_conflict"([\s\S]*?)\n        }',
            script,
        )
        self.assertIsNotNone(conflict)
        handler = conflict.group(1)
        self.assertIn("assignmentConflictDraft = {", handler)
        self.assertIn("assignee_id: assignmentPendingPayload.assignee_id", handler)
        self.assertIn("clearAssignmentPendingPayload();", handler)
        self.assertIn("await Promise.all([loadDetail(), loadActionsPage(actionsEndpoint, 1)]);", handler)
        self.assertIn("assignmentAssignee.value = String(assignmentConflictDraft.assignee_id);", script)
        self.assertIn("assignmentConflictNeedsFreshDetail = false;", script)

        submit = re.search(r"async function submitAssignment\(event\) \{([\s\S]*?)\n  }", script)
        self.assertIsNotNone(submit)
        body = submit.group(1)
        confirm_position = body.index("window.confirm(`Dữ liệu cảnh báo đã thay đổi.")
        create_position = body.index("request_id: newRequestId()", confirm_position)
        send_position = body.index("await sendPendingAssignment();", create_position)
        self.assertLess(confirm_position, create_position)
        self.assertLess(create_position, send_position)
        self.assertIn("expected_version: currentAlert.version", body)
        self.assertIn("if (assignmentConflictNeedsFreshDetail) await loadDetail();", body)
        self.assertNotIn("sendPendingAssignment();", handler)

    def test_assignment_gate_blocks_analyst_even_if_old_retry_payload_exists(self):
        script = (Path(__file__).resolve().parents[1] / "static" / "cafeflow" / "alert_detail.js").read_text(
            encoding="utf-8",
        )
        submit = re.search(r"async function submitAssignment\(event\) \{([\s\S]*?)\n  }", script)
        panel = re.search(r"function renderAssignmentPanel\(alert\) \{([\s\S]*?)\n  }", script)
        self.assertIsNotNone(submit)
        self.assertIsNotNone(panel)
        self.assertIn("!currentAlert.can_assign) return;", submit.group(1))
        self.assertIn("setVisible(assignmentForm, alert.can_assign);", panel.group(1))
        self.assertIn("setVisible(assignmentUnavailable, !alert.can_assign);", panel.group(1))

    def test_unassign_control_is_confirmed_admin_only_and_sends_null_assignee(self):
        backend = Path(__file__).resolve().parents[1]
        script = (backend / "static" / "cafeflow" / "alert_detail.js").read_text(encoding="utf-8")
        template = (backend / "templates" / "cafeflow" / "alert_detail.html").read_text(encoding="utf-8")

        self.assertIn("{% if can_manage_alerts %}", template)
        self.assertIn('data-assignment-unassign hidden>Bỏ giao</button>', template)
        self.assertIn("(alert.can_assign && alert.assignee !== null)", script)
        self.assertIn("if (!window.confirm(`Bỏ giao cảnh báo #${currentAlert.id} cho ${username}?`)) return;", script)
        self.assertIn("assignee_id: null,", script)
        self.assertIn("expected_version: currentAlert.version,", script)
        self.assertIn("request_id: newRequestId(),", script)

    def test_unassign_pending_payload_accepts_null_and_retries_same_saved_request(self):
        script = (Path(__file__).resolve().parents[1] / "static" / "cafeflow" / "alert_detail.js").read_text(
            encoding="utf-8",
        )
        self.assertIn("payload.assignee_id === null", script)
        self.assertIn("assignmentPendingPayload.assignee_id === null", script)
        self.assertIn("body: JSON.stringify(assignmentPendingPayload)", script)
        self.assertIn("window.sessionStorage.setItem(assignmentPendingStorageKey, JSON.stringify(assignmentPendingPayload))", script)
        self.assertIn("window.sessionStorage.removeItem(assignmentPendingStorageKey)", script)
        self.assertIn('"X-CSRFToken": csrfInput.value', script)
        self.assertIn('credentials: "same-origin"', script)
        self.assertIn("assignmentErrorMessage(response, responsePayload, wasUnassignment)", script)
        self.assertIn("Cảnh báo hiện không có người phụ trách để bỏ giao.", script)
        self.assertIn('wasUnassignment\n        ? "Đã bỏ giao cảnh báo thành công."', script)
        self.assertIn("await Promise.all([loadDetail(), loadActionsPage(actionsEndpoint, 1)]);", script)

    def test_unassignment_retry_keeps_payload_on_ambiguous_network_failure(self):
        script = (Path(__file__).resolve().parents[1] / "static" / "cafeflow" / "alert_detail.js").read_text(
            encoding="utf-8",
        )
        unassign = re.search(r"async function submitUnassignment\(\) \{([\s\S]*?)\n  }", script)
        sender = re.search(r"async function sendPendingAssignment\(\) \{([\s\S]*?)\n  }", script)
        self.assertIsNotNone(unassign)
        self.assertIsNotNone(sender)
        self.assertIn("else if (assignmentPendingPayload.assignee_id !== null)", unassign.group(1))
        self.assertIn("await sendPendingAssignment();", unassign.group(1))
        self.assertIn("body: JSON.stringify(assignmentPendingPayload)", sender.group(1))
        self.assertIn("if ([400, 403, 404, 409].includes(response.status)) clearAssignmentPendingPayload();", sender.group(1))
        catch = sender.group(1).split("} catch (_error) {")[1]
        self.assertNotIn("assignmentPendingPayload = null", catch)
        self.assertIn("await Promise.all([loadDetail(), loadActionsPage(actionsEndpoint, 1)]);", sender.group(1))
        self.assertIn('wasUnassignment\n        ? "Đã bỏ giao cảnh báo thành công."', sender.group(1))

    def test_detail_history_renderer_uses_username_fields(self):
        script = Path(__file__).resolve().parents[1] / "static" / "cafeflow" / "alert_detail.js"
        source = script.read_text(encoding="utf-8")

        self.assertIn('historyCell("Người thực hiện", action.actor.username);', source)
        self.assertIn("action.from_assignee.username : \"Chưa giao\"", source)
        self.assertIn("action.to_assignee.username : \"Chưa giao\"", source)
        self.assertNotIn("`#${action.actor_id}`", source)

    def test_detail_history_mobile_cards_retain_every_history_field(self):
        backend = Path(__file__).resolve().parents[1]
        script = (backend / "static" / "cafeflow" / "alert_detail.js").read_text(encoding="utf-8")
        styles = (backend / "static" / "cafeflow" / "alerts.css").read_text(encoding="utf-8")

        self.assertIn("@media (max-width: 767px)", styles)
        self.assertIn("content: attr(data-label)", styles)
        self.assertIn('historyCell("Thao tác"', script)
        for label in (
            "Trạng thái trước", "Trạng thái sau", "Người thực hiện", "Người phụ trách trước",
            "Người phụ trách sau", "Ghi chú", "Thời điểm",
        ):
            self.assertIn(label, script)


class AlertAssignmentTransportTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.admin = User.objects.create_user(username="assignment-transport-admin")
        cls.admin.groups.add(Group.objects.get_or_create(name=ADMIN_GROUP)[0])
        cls.analyst = User.objects.create_user(username="assignment-transport-analyst")
        cls.analyst.groups.add(Group.objects.get_or_create(name=ANALYST_GROUP)[0])
        cls.alert = make_alert(key="c" * 64)

    def assignment_request(self, *, request_id=None, version=1):
        return {
            "assignee_id": self.analyst.pk,
            "expected_version": version,
            "request_id": request_id or str(uuid4()),
            "note": "",
        }

    def test_expired_session_is_rejected_as_unauthenticated(self):
        client = APIClient()
        client.force_login(self.admin)
        client.logout()  # A browser session expiry presents to the API as an anonymous session.

        response = client.get(reverse("alert-api-detail", args=[self.alert.pk]))

        self.assertEqual((response.status_code, response.data["code"]), (403, "not_authenticated"))

    def test_assignment_csrf_rejects_missing_token_and_accepts_valid_token(self):
        client = APIClient(enforce_csrf_checks=True)
        client.force_login(self.admin)
        url = reverse("alert-api-assignment", args=[self.alert.pk])
        payload = self.assignment_request()

        rejected = client.post(url, payload, format="json")
        self.assertEqual(rejected.status_code, 403)
        self.assertFalse(AlertActionLog.objects.filter(alert=self.alert).exists())

        request = HttpRequest()
        token = get_token(request)
        client.cookies["csrftoken"] = request.META["CSRF_COOKIE"]
        accepted = client.post(url, payload, format="json", HTTP_X_CSRFTOKEN=token)

        self.assertEqual(accepted.status_code, 201, accepted.data)
        self.assertEqual(AlertActionLog.objects.filter(alert=self.alert).count(), 1)
        self.assertEqual(AlertAssignment.objects.get(alert=self.alert).assignee, self.analyst)

    def test_retry_after_lost_assignment_response_replays_original_request_without_duplicate(self):
        client = APIClient()
        client.force_login(self.admin)
        url = reverse("alert-api-assignment", args=[self.alert.pk])
        payload = self.assignment_request(request_id=str(uuid4()))

        first = client.post(url, payload, format="json")
        self.assertEqual(first.status_code, 201, first.data)
        first = None  # Simulate losing the successful response before the client can clear its pending payload.
        retry = client.post(url, payload, format="json")

        self.assertEqual(retry.status_code, 200, retry.data)
        self.assertEqual(retry.data["action"]["request_id"], payload["request_id"])
        self.assertEqual(retry.data["version"], 2)
        self.assertEqual(AlertActionLog.objects.filter(alert=self.alert).count(), 1)
        self.assertEqual(AlertAssignment.objects.filter(alert=self.alert).count(), 1)
