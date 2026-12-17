import json
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from unittest.mock import Mock, patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.middleware.csrf import get_token
from django.test import Client, RequestFactory, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.roles import ADMIN_GROUP, ANALYST_GROUP, ensure_default_groups
from market.models import (
    CollectionRun,
    ExchangeRateObservation,
    PriceObservation,
    PriceSeries,
    RawDocument,
    Source,
)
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


@override_settings(CSRF_COOKIE_SECURE=False, CAFEFLOW_ASSISTANT_ENABLED=True)
class AssistantQueryEndToEndPermissionAndLanguageTests(TestCase):
    def setUp(self):
        ensure_default_groups()
        User = get_user_model()
        self.admin = User.objects.create_user(username="e2e-admin", password="pw")
        self.admin.groups.add(Group.objects.get(name=ADMIN_GROUP))
        self.analyst = User.objects.create_user(username="e2e-analyst", password="pw")
        self.analyst.groups.add(Group.objects.get(name=ANALYST_GROUP))
        self.outsider = User.objects.create_user(username="e2e-outsider", password="pw")
        self.url = reverse("assistant-query-api")

    def _client_for(self, user=None):
        client = Client(enforce_csrf_checks=True)
        if user is not None:
            client.force_login(user)
        request = RequestFactory().get("/")
        token = get_token(request)
        client.cookies["csrftoken"] = request.META["CSRF_COOKIE"]
        return client, token

    def _post(self, user, question):
        client, token = self._client_for(user)
        return client.post(
            self.url,
            data=json.dumps({"question": question}),
            content_type="application/json",
            HTTP_X_CSRFTOKEN=token,
        )

    def _seed_market(self, age_days=0):
        now = timezone.now() - timedelta(days=age_days)
        today = timezone.localdate(now)
        ico = Source.objects.create(code="ico", name="ICO")
        vcb = Source.objects.create(code="vietcombank", name="Vietcombank")
        ico_raw = RawDocument.objects.create(
            source=ico,
            source_url="https://ico.org/documents/prices/I-CIP_11.2026.pdf",
            content_hash="a" * 64,
            payload=b"pdf",
            first_collected_at=now,
        )
        vcb_raw = RawDocument.objects.create(
            source=vcb,
            source_url="https://www.vietcombank.com.vn/rates.xml",
            content_hash="b" * 64,
            payload=b"xml",
            first_collected_at=now,
        )
        ico_run = CollectionRun.objects.create(
            source=ico,
            source_url=ico_raw.source_url,
            raw_document=ico_raw,
            status=CollectionRun.Status.SUCCEEDED,
            collected_at=now,
            finished_at=now,
        )
        CollectionRun.objects.filter(pk=ico_run.pk).update(started_at=now - timedelta(minutes=5))
        vcb_run = CollectionRun.objects.create(
            source=vcb,
            source_url=vcb_raw.source_url,
            raw_document=vcb_raw,
            status=CollectionRun.Status.SUCCEEDED,
            collected_at=now,
            finished_at=now,
        )
        CollectionRun.objects.filter(pk=vcb_run.pk).update(started_at=now - timedelta(minutes=5))
        series = PriceSeries.objects.create(
            source=ico,
            code="robustas",
            name="Robustas",
            commodity="robusta",
            price_type=PriceSeries.PriceType.INDICATOR,
            market="global",
            currency="USD",
            unit="usd_cent_per_lb",
        )
        PriceObservation.objects.create(
            series=series,
            run=ico_run,
            effective_date=today - timedelta(days=1),
            value=Decimal("140.0000"),
            is_current=True,
        )
        PriceObservation.objects.create(
            series=series,
            run=ico_run,
            effective_date=today,
            value=Decimal("145.3500"),
            is_current=True,
        )
        ExchangeRateObservation.objects.create(
            source=vcb,
            run=vcb_run,
            currency_code="USD",
            currency_name="US Dollar",
            rate_type=ExchangeRateObservation.RateType.SELL,
            effective_at=now,
            value=Decimal("25450.0000"),
            is_current=True,
        )

    def test_standard_admin_and_analyst_access_all_groups_while_outsider_and_guest_denied(self):
        self._seed_market()
        questions = (
            ("Gia ca phe Robusta moi nhat la bao nhieu?", "answered"),
            ("Giá cà phê Robusta hiện nay là bao nhiêu?", "answered"),
            ("What is the latest ICO Robusta indicator price?", "answered"),
            ("Ty gia USD/VND ban ra cua Vietcombank la bao nhieu?", "answered"),
            ("Giá cà phê thay đổi so với lần ghi nhận trước như thế nào?", "answered"),
            ("Gia ca phe thay doi so voi lan ghi nhan truoc nhu the nao?", "answered"),
            ("Tin tuc thi truong ca phe hom nay co gi?", "answered"),
            ("Do moi du lieu gia ca phe hien tai nhu the nao?", "answered"),
        )
        for user in (self.admin, self.analyst):
            for question, expected_status in questions:
                with self.subTest(user=user.username, question=question):
                    response = self._post(user, question)
                    self.assertEqual(response.status_code, 200)
                    body = json.loads(response.content)
                    self.assertEqual(body["status"], expected_status)
                    self.assertTrue(body["evidence"])

        for denied_user in (self.outsider, None):
            with self.subTest(user=getattr(denied_user, "username", "guest")):
                response = self._post(denied_user, "Gia ca phe Robusta moi nhat la bao nhieu?")
                self.assertEqual(response.status_code, 403)

    def test_empty_stale_fixture_and_out_of_scope_handling(self):
        # Empty data returns unavailable / no_data without fabricating values.
        empty_resp = self._post(self.analyst, "Gia ca phe Robusta moi nhat la bao nhieu?")
        self.assertEqual(empty_resp.status_code, 200)
        empty_body = json.loads(empty_resp.content)
        self.assertEqual(empty_body["status"], "unavailable")
        self.assertEqual(empty_body["data_status"], "no_data")

        # Out-of-scope questions remain unsupported.
        for bad_q in ("SELECT * FROM auth_user", "Thoi tiet Ha Noi hom nay the nao?"):
            resp = self._post(self.analyst, bad_q)
            self.assertEqual(resp.status_code, 200)
            self.assertEqual(json.loads(resp.content)["status"], "unsupported")

        # Fixture news remains clearly labeled.
        news_resp = self._post(self.analyst, "Tin tuc thi truong ca phe hom nay co gi?")
        self.assertEqual(news_resp.status_code, 200)
        news_body = json.loads(news_resp.content)
        self.assertEqual(news_body["data_status"], "fixture")
        self.assertIn("fixture_only", news_body["warnings"])

        # Stale ICO data is flagged in warnings and evidence.
        self._seed_market(age_days=5)
        with override_settings(CAFEFLOW_ASSISTANT_ICO_MAX_AGE_DAYS="1"):
            stale_resp = self._post(self.analyst, "Gia ca phe Robusta moi nhat la bao nhieu?")
        self.assertEqual(stale_resp.status_code, 200)
        stale_body = json.loads(stale_resp.content)
        self.assertEqual(stale_body["status"], "answered")
        self.assertIn("stale", stale_body["warnings"])
        self.assertTrue(stale_body["evidence"][0]["is_stale"])
