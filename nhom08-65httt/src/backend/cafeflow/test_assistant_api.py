import json
from datetime import UTC, date, datetime
from unittest.mock import Mock, patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.middleware.csrf import get_token
from django.test import Client, RequestFactory, TestCase, override_settings
from django.urls import reverse

from accounts.roles import ADMIN_GROUP, ANALYST_GROUP
from .assistant_data_service import AssistantDataRecord, AssistantDataResult, AssistantDataServiceError
from .assistant_question_router import RoutingResult
from .assistant_response_service import AssistantResponseResult
from .llm_service import LLMConfig, LLMError, LLMErrorCode, LLMService


@override_settings(CSRF_COOKIE_SECURE=False, CAFEFLOW_ASSISTANT_ENABLED=True)
class AssistantQueryAPITests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(username="assistant-api-analyst", password="pw")
        group, _ = Group.objects.get_or_create(name=ANALYST_GROUP)
        self.user.groups.add(group)
        self.url = reverse("assistant-query-api")
        self.client = Client(enforce_csrf_checks=True)
        self.client.force_login(self.user)

    def post_json(self, payload, **kwargs):
        token = self.csrf_token_for(self.client)
        content_type = kwargs.pop("content_type", "application/json")
        return self.client.post(self.url, data=json.dumps(payload), content_type=content_type,
                                HTTP_X_CSRFTOKEN=token, **kwargs)

    def csrf_token_for(self, client):
        request = RequestFactory().get("/")
        token = get_token(request)
        client.cookies["csrftoken"] = request.META["CSRF_COOKIE"]
        return token

    def assert_error(self, response, status, code, detail, fields=None):
        self.assertEqual(response.status_code, status)
        body = json.loads(response.content)
        self.assertEqual(set(body), {"code", "detail", "fields"})
        self.assertEqual(body, {"code": code, "detail": detail, "fields": fields or {}})

    def test_valid_request_routes_fetches_and_returns_evidence(self):
        records = ()
        routing = RoutingResult("routed", "coffee_prices", "fixture")
        with patch("cafeflow.assistant_views.route_question", return_value=routing) as router, \
             patch("cafeflow.assistant_views.fetch_assistant_data", return_value=AssistantDataResult(
                 "coffee_prices", "available", records=records)) as data_service, \
             patch("cafeflow.assistant_views.orchestrate_assistant_response", return_value=
                   AssistantResponseResult("answered")) as response_service:
            response = self.post_json({"question": "coffee price"})
        self.assertEqual(response.status_code, 200)
        body = json.loads(response.content)
        self.assertEqual(set(body), {"status", "answer", "evidence", "data_status", "answer_mode", "reason_code", "warnings", "as_of"})
        self.assertEqual(body["status"], "answered")
        self.assertEqual(body["evidence"], [])
        router.assert_called_once_with("coffee price")
        data_service.assert_called_once()
        response_service.assert_called_once()

    def test_question_500_characters_is_accepted(self):
        with patch("cafeflow.assistant_views.route_question", return_value=RoutingResult(
            "unsupported", None, "unsupported",
        )) as router:
            response = self.post_json({"question": "x" * 500})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(set(json.loads(response.content)), {"status", "answer", "evidence", "data_status", "answer_mode", "reason_code", "warnings", "as_of"})
        router.assert_called_once_with("x" * 500)

    def test_invalid_question_values_and_unknown_fields_are_rejected(self):
        cases = (
            ({}, "Request fields are invalid.", {"question": "This field is required."}),
            ({"question": "x" * 501}, "Question is invalid.",
             {"question": "Must contain 1 to 500 characters."}),
            ({"question": ""}, "Question is invalid.",
             {"question": "Must contain 1 to 500 characters."}),
            ({"question": "   "}, "Question is invalid.",
             {"question": "Must contain 1 to 500 characters."}),
            ({"question": 42}, "Question is invalid.",
             {"question": "Must contain 1 to 500 characters."}),
            ({"question": "coffee price", "group_id": "coffee_prices"},
             "Request fields are invalid.", {"group_id": "Unknown field."}),
            ({"question": "coffee price", "api_version": "v1"},
             "Request fields are invalid.", {"api_version": "Unknown field."}),
            ({"question": "coffee price", "extra": True},
             "Request fields are invalid.", {"extra": "Unknown field."}),
        )
        for payload, detail, fields in cases:
            with self.subTest(payload=payload):
                self.assert_error(self.post_json(payload), 400, "invalid_request", detail, fields)

    def test_malformed_json_returns_invalid_request_envelope(self):
        token = self.csrf_token_for(self.client)
        response = self.client.post(
            self.url, data='{"question":', content_type="application/json", HTTP_X_CSRFTOKEN=token,
        )
        self.assert_error(response, 400, "invalid_request", "Request body must be valid JSON.")

    def test_duplicate_json_keys_are_rejected(self):
        token = self.csrf_token_for(self.client)
        response = self.client.post(
            self.url,
            data='{"question":"coffee price","question":"market news"}',
            content_type="application/json",
            HTTP_X_CSRFTOKEN=token,
        )
        self.assert_error(response, 400, "invalid_request", "Request contains a duplicate field.",
                          {"question": "Duplicate field."})

    def test_anonymous_and_unprivileged_are_denied_as_json(self):
        anonymous = Client(enforce_csrf_checks=True)
        response = anonymous.post(self.url, data='{"question":"coffee price"}',
                                  content_type="application/json")
        self.assert_error(response, 403, "csrf_failed", "CSRF verification failed.")

        token = self.csrf_token_for(anonymous)
        response = anonymous.post(self.url, data='{"question":"coffee price"}',
                                  content_type="application/json", HTTP_X_CSRFTOKEN=token)
        self.assert_error(response, 403, "not_authenticated", "Authentication is required.")

        self.client.get(reverse("assistant-page"))
        token = self.client.cookies["csrftoken"].value
        user = get_user_model().objects.create_user(username="no-role", password="pw")
        self.client.force_login(user)
        response = self.client.post(self.url, data='{"question":"coffee price"}',
                                    content_type="application/json", HTTP_X_CSRFTOKEN=token)
        self.assert_error(response, 403, "permission_denied",
                          "You do not have permission to use the Assistant.")

    def test_admin_analyst_and_active_superuser_can_use_endpoint(self):
        User = get_user_model()
        for username, role, superuser in (
            ("api-admin", ADMIN_GROUP, False),
            ("api-analyst-active", ANALYST_GROUP, False),
            ("api-superuser-active", None, True),
        ):
            with self.subTest(username=username):
                user = User.objects.create_user(
                    username=username, password="pw", is_superuser=superuser,
                    is_staff=superuser, is_active=True,
                )
                if role:
                    group, _ = Group.objects.get_or_create(name=role)
                    user.groups.add(group)
                client = Client(enforce_csrf_checks=True)
                client.force_login(user)
                token = self.csrf_token_for(client)
                with patch("cafeflow.assistant_views.route_question", return_value=RoutingResult(
                    "unsupported", None, "unsupported",
                )):
                    response = client.post(
                        self.url, data='{"question":"unsupported topic"}',
                        content_type="application/json", HTTP_X_CSRFTOKEN=token,
                    )
                self.assertEqual(response.status_code, 200)
                self.assertEqual(set(json.loads(response.content)), {"status", "answer", "evidence", "data_status", "answer_mode", "reason_code", "warnings", "as_of"})

    def test_inactive_superuser_is_denied_by_endpoint(self):
        user = get_user_model().objects.create_user(
            username="api-superuser-inactive", password="pw", is_superuser=True,
            is_staff=True, is_active=False,
        )
        client = Client(enforce_csrf_checks=True)
        client.force_login(user)
        token = self.csrf_token_for(client)
        response = client.post(
            self.url, data='{"question":"coffee price"}', content_type="application/json",
            HTTP_X_CSRFTOKEN=token,
        )
        self.assert_error(response, 403, "permission_denied",
                          "You do not have permission to use the Assistant.")

    def test_csrf_and_media_type_method_and_disabled_statuses(self):
        response = self.client.post(self.url, data='{"question":"x"}', content_type="application/json")
        self.assert_error(response, 403, "csrf_failed", "CSRF verification failed.")
        self.client.get(reverse("assistant-page"))
        response = self.client.post(
            self.url, data='{"question":"coffee price"}', content_type="application/json",
            HTTP_X_CSRFTOKEN="invalid-csrf-token",
        )
        self.assert_error(response, 403, "csrf_failed", "CSRF verification failed.")
        response = self.post_json({"question": "coffee price"}, content_type="text/plain")
        self.assert_error(response, 415, "unsupported_media_type",
                          "Content-Type must be application/json.")
        response = self.client.get(self.url)
        self.assert_error(response, 405, "method_not_allowed", "Only POST is supported.")
        with patch("cafeflow.assistant_views.route_question", return_value=RoutingResult(
            "unsupported", None, "unsupported",
        )):
            response = self.post_json({"question": "an unsupported question"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(json.loads(response.content)["status"], "unsupported")
        with override_settings(CAFEFLOW_ASSISTANT_ENABLED=False):
            response = self.post_json({"question": "coffee price"})
        self.assert_error(response, 404, "assistant_disabled", "Assistant is disabled.")

    def test_clarification_and_no_data_responses_use_success_envelope(self):
        with patch("cafeflow.assistant_views.route_question", return_value=RoutingResult(
            "ambiguous", None, "Please clarify.", ("coffee_prices", "market_news"),
        )):
            clarification = self.post_json({"question": "ambiguous topic"})
        self.assertEqual(clarification.status_code, 200)
        self.assertEqual(clarification.json()["status"], "needs_clarification")
        self.assertEqual(clarification.json()["reason_code"], "ambiguous_question")
        self.assertEqual(clarification.json()["answer"], "Please clarify.")
        self.assertEqual(clarification.json()["evidence"], [])

        with patch("cafeflow.assistant_views.route_question", return_value=RoutingResult(
            "routed", "coffee_prices", "route answer",
        )), patch("cafeflow.assistant_views.fetch_assistant_data", return_value=
                  AssistantDataResult("coffee_prices", "no_data")):
            no_data = self.post_json({"question": "coffee price"})
        self.assertEqual(no_data.status_code, 200)
        self.assertEqual(no_data.json()["status"], "unavailable")
        self.assertEqual(no_data.json()["data_status"], "no_data")
        self.assertEqual(no_data.json()["answer"], "No usable data is available for this question.")
        self.assertEqual(no_data.json()["evidence"], [])

    def test_retrieval_failure_returns_503_error_envelope(self):
        with patch("cafeflow.assistant_views.route_question", return_value=RoutingResult(
            "routed", "coffee_prices", "route answer",
        )), patch("cafeflow.assistant_views.fetch_assistant_data",
                  side_effect=AssistantDataServiceError("data_source_error")):
            response = self.post_json({"question": "coffee price"})
        self.assert_error(response, 503, "retrieval_unavailable",
                          "Requested data is temporarily unavailable.")

    def test_llm_fallback_returns_success_and_marks_stale_evidence(self):
        record = AssistantDataRecord(
            label="Robustas", value="152.5", unit="usd_cent_per_lb", source="ICO",
            source_url="https://ico.org/documents/report.pdf", observed_at=date(2026, 12, 12),
            retrieved_at=datetime(2026, 12, 13, 8, tzinfo=UTC), is_stale=True,
            freshness_status="stale", record_id=17,
            attributes=(("series", "robustas"), ("source_code", "ico")),
        )
        failing_transport = Mock(provider="mock")
        failing_transport.complete.side_effect = LLMError(LLMErrorCode.TIMEOUT)
        llm_service = LLMService(
            LLMConfig("mock", "test-model", "test-key", max_retries=0), failing_transport,
        )
        with patch("cafeflow.assistant_views.route_question", return_value=RoutingResult(
            "routed", "coffee_prices", "route answer",
        )), patch("cafeflow.assistant_views.fetch_assistant_data", return_value=
                  AssistantDataResult("coffee_prices", "available", records=(record,))), \
             patch("cafeflow.assistant_views.get_assistant_llm_service", return_value=llm_service), \
             patch("cafeflow.assistant_response_service.assert_assistant_data_access"):
            response = self.post_json({"question": "coffee price"})

        self.assertEqual(response.status_code, 200)
        body = json.loads(response.content)
        self.assertEqual(set(body), {"status", "answer", "evidence", "data_status", "answer_mode", "reason_code", "warnings", "as_of"})
        self.assertEqual(body["status"], "answered")
        self.assertIn("152.5 usd_cent_per_lb", body["answer"])
        self.assertIn("không đại diện cho dữ liệu hiện tại", body["answer"])
        self.assertEqual(body["evidence"], [{
            "label": "Robustas", "value": "152.5", "unit": "usd_cent_per_lb",
            "source": "ICO", "source_url": "https://ico.org/documents/report.pdf",
            "observed_at": "2026-12-12", "retrieved_at": "2026-12-13T08:00:00Z",
            "is_stale": True, "freshness_status": "stale",
            "record_id": 17, "attributes": {"series": "robustas", "source_code": "ico"},
        }])
        self.assertEqual(body["answer_mode"], "fallback")
        self.assertEqual(body["reason_code"], "fallback_llm_error")
        self.assertEqual(body["warnings"], ["stale"])
        failing_transport.complete.assert_called_once()
