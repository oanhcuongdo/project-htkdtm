from datetime import UTC, date, datetime
from dataclasses import replace
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import ANY, Mock, patch

from django.contrib.auth.models import AnonymousUser
from django.test import RequestFactory, override_settings
from django.urls import resolve

from .assistant_data_service import AssistantDataRecord, AssistantDataResult, AssistantDataServiceError
from .assistant_question_router import RoutingResult
from .assistant_views import assistant_page, compose_data_answer
from .news_read import can_read_news


def unwrapped_view():
    view = assistant_page
    while hasattr(view, "__wrapped__"):
        view = view.__wrapped__
    return view


class FakeGroups:
    def __init__(self, names=()):
        self.names = set(names)

    def filter(self, *, name__in):
        matched = self.names.intersection(name__in)
        return SimpleNamespace(
            exists=lambda: bool(matched),
            values_list=lambda _field, *, flat: list(matched),
        )


class AssistantDataViewTests(TestCase):
    def setUp(self):
        self.enterContext(override_settings(CAFEFLOW_ASSISTANT_ENABLED=True))
        self.factory = RequestFactory()
        self.view = unwrapped_view()

    def request(self, method="get", question=None, user=None):
        request = getattr(self.factory, method)(
            "/assistant/", {"question": question} if question is not None else {},
        )
        request.resolver_match = resolve("/assistant/")
        request.user = user or SimpleNamespace(
            is_authenticated=True,
            is_active=True,
            is_superuser=False,
            groups=FakeGroups(("Analyst",)),
            has_perm=lambda _permission: True,
        )
        return request

    def test_shared_news_permission_accepts_active_admin_analyst_and_superuser(self):
        for user in (
            SimpleNamespace(is_authenticated=True, is_active=True, is_superuser=False,
                            groups=FakeGroups(("Admin",))),
            SimpleNamespace(is_authenticated=True, is_active=True, is_superuser=False,
                            groups=FakeGroups(("Analyst",))),
            SimpleNamespace(is_authenticated=True, is_active=True, is_superuser=True,
                            groups=FakeGroups()),
        ):
            with self.subTest(user=user):
                self.assertTrue(can_read_news(user))

    def test_shared_news_permission_rejects_anonymous_inactive_and_unroled_users(self):
        users = (
            AnonymousUser(),
            SimpleNamespace(is_authenticated=True, is_active=False, is_superuser=True,
                            groups=FakeGroups(("Admin",))),
            SimpleNamespace(is_authenticated=True, is_active=True, is_superuser=False,
                            groups=FakeGroups(("Viewer",))),
        )
        for user in users:
            with self.subTest(user=user):
                self.assertFalse(can_read_news(user))

    def test_anonymous_page_request_redirects_to_login_before_service(self):
        request = self.request(user=AnonymousUser())
        with patch("cafeflow.assistant_views.route_question") as router, \
             patch("cafeflow.assistant_views.fetch_assistant_data") as data_service:
            response = assistant_page(request)

        self.assertEqual(response.status_code, 302)
        self.assertIn("news/login", response["Location"])
        router.assert_not_called()
        data_service.assert_not_called()

    def test_role_denial_blocks_get_and_post_before_router_or_service(self):
        for request in (self.request(), self.request("post", "coffee price")):
            with self.subTest(method=request.method), \
                 patch("cafeflow.assistant_views.can_read_news", return_value=False), \
                 patch("cafeflow.assistant_views.route_question") as router, \
                 patch("cafeflow.assistant_views.fetch_assistant_data") as data_service, \
                 patch("cafeflow.assistant_views.orchestrate_assistant_response") as orchestrator:
                response = self.view(request)
            self.assertEqual(response.status_code, 403)
            router.assert_not_called()
            data_service.assert_not_called()
            orchestrator.assert_not_called()

    def test_demo_lists_all_five_groups_as_connected(self):
        response = self.view(self.request())
        content = response.content.decode("utf-8")

        self.assertIn("5 nhóm đã kết nối", content)
        self.assertNotIn('id="assistant-unavailable-heading"', content)
        self.assertEqual(content.count("Đã kết nối"), 5)
        self.assertEqual(content.count("Chưa khả dụng"), 0)
        self.assertNotIn("Development fixture", content)

    @patch("cafeflow.assistant_views.can_read_news", return_value=True)
    def test_permitted_page_reads_records_after_router(self, _permission):
        request = self.request("post", "What is the latest ICO Robusta price?")
        record = AssistantDataRecord(
            label="Robustas", value="152.5", unit="usd_cent_per_lb", source="ICO",
            source_url="https://ico.org/documents/I-CIP.pdf", observed_at=date(2026, 12, 8),
            retrieved_at=datetime(2026, 12, 8, 9, tzinfo=UTC),
            is_stale=None, freshness_status="threshold_unconfigured",
            attributes=(("series", "robustas"), ("series_id", "7"),
                        ("commodity", "coffee"), ("price_type", "indicator"),
                        ("currency", "USD"), ("source_code", "ico"), ("revision", "1")),
            record_id=7,
        )
        with patch("cafeflow.assistant_views.route_question", return_value=RoutingResult(
            "routed", "coffee_prices", "fixture response", ("coffee_prices",),
        )) as router, patch("cafeflow.assistant_views.fetch_assistant_data", return_value=AssistantDataResult(
            "coffee_prices", "available", (record,),
        )) as data_service:
            response = self.view(request)

        self.assertEqual(response.status_code, 200)
        self.assertIn("Đã truy xuất dữ liệu", response.content.decode("utf-8"))
        self.assertIn(b"152.5", response.content)
        self.assertIn(b"ICO", response.content)
        self.assertIn(b"robustas", response.content)
        self.assertIn(b"2026-12-08", response.content)
        self.assertIn(b"Evidence", response.content)
        self.assertIn(b"I-CIP.pdf", response.content)
        self.assertIn("Mock provider chạy nội bộ".encode(), response.content)
        router.assert_called_once()
        data_service.assert_called_once()

    @patch("cafeflow.assistant_views.can_read_news", return_value=True)
    def test_stale_movement_results_are_explicitly_warned_and_never_called_current(self, _permission):
        question = "How has the coffee price changed from the previous observation?"
        current = AssistantDataRecord(
            label="Robustas", value="145.35", unit="usd_cent_per_lb", source="ICO",
            source_url=None, observed_at=date(2026, 12, 6),
            retrieved_at=datetime(2026, 12, 8, 9, tzinfo=UTC), is_stale=True,
            freshness_status="stale",
            attributes=(
                ("series", "robustas"), ("source_code", "ico"),
                ("movement_status", "increase"), ("previous_record_id", "20"),
                ("change_value", "0.74"), ("change_percent", "0.5121"),
            ),
            record_id=21,
        )
        previous = AssistantDataRecord(
            label="Robustas (previous observation)", value="144.61", unit="usd_cent_per_lb",
            source="ICO", source_url=None, observed_at=date(2026, 12, 5),
            retrieved_at=datetime(2026, 12, 8, 9, tzinfo=UTC), is_stale=True,
            freshness_status="stale",
            attributes=(
                ("series", "robustas"), ("source_code", "ico"),
                ("movement_status", "previous_observation"),
            ),
            record_id=20,
        )
        request = self.request("post", question)
        with patch("cafeflow.assistant_views.fetch_assistant_data", return_value=AssistantDataResult(
            "market_movements", "available", (current, previous),
        )) as data_service:
            response = self.view(request)

        content = response.content.decode("utf-8")
        self.assertEqual(response.status_code, 200)
        self.assertIn('<p class="assistant-group-name">Biến động thị trường</p>', content)
        self.assertIn("Cảnh báo: dữ liệu đã cũ", content)
        self.assertIn("không đại diện cho dữ liệu hiện tại", content)
        self.assertIn("145.35", content)
        self.assertIn("144.61", content)
        data_service.assert_called_once_with(request.user, "market_movements", question, as_of=ANY)

    @patch("cafeflow.assistant_views.can_read_news", return_value=True)
    def test_three_live_data_groups_are_fetched_after_routing(self, _permission):
        cases = (
            ("What is the latest ICO Robusta price?", "coffee_prices", "Robustas", "ICO", "usd_cent_per_lb",
             date(2026, 12, 8), (("series", "robustas"), ("commodity", "coffee"),
                                 ("price_type", "indicator"), ("currency", "USD"),
                                 ("source_code", "ico"))),
            ("What is the Vietcombank USD/VND exchange rate?", "exchange_rates", "US Dollar · Bán", "Vietcombank",
             "VND/USD", datetime(2026, 12, 8, 9, tzinfo=UTC),
             (("currency_code", "USD"), ("currency_name", "US Dollar"), ("rate_type", "sell"),
              ("source_code", "vietcombank"))),
            ("When was data collected?", "data_freshness", "Lần thu thập gần nhất", "ICO", None, None,
             (("source_code", "ico"), ("started_at", "2026-12-08T08:00:00+07:00"),
              ("finished_at", "2026-12-08T08:01:00+07:00"))),
        )
        for question, group_id, label, source, unit, observed_at, attributes in cases:
            with self.subTest(group=group_id):
                request = self.request("post", question)
                record = AssistantDataRecord(
                    label=label, value="152.5" if group_id != "data_freshness" else "succeeded",
                    unit=unit, source=source,
                    source_url=None, observed_at=observed_at,
                    retrieved_at=datetime(2026, 12, 8, 9, 1, tzinfo=UTC),
                    is_stale=None, freshness_status="threshold_unconfigured",
                    attributes=attributes,
                    record_id=101 if group_id == "coffee_prices" else 102 if group_id == "exchange_rates" else None,
                )
                with patch("cafeflow.assistant_views.route_question", return_value=RoutingResult(
                    "routed", group_id, "fixture", (group_id,),
                )), patch("cafeflow.assistant_views.fetch_assistant_data", return_value=AssistantDataResult(
                    group_id, "available", (record,),
                )) as data_service:
                    response = self.view(request)

                self.assertEqual(response.status_code, 200)
                self.assertIn(label.encode(), response.content)
                self.assertIn(b"Evidence", response.content)
                self.assertIn(source.encode(), response.content)
                self.assertIn(b"threshold_unconfigured", response.content)
                self.assertIn(b"Ch\xc6\xb0a x\xc3\xa1c \xc4\x91\xe1\xbb\x8bnh", response.content)
                self.assertIn(b"Th\xe1\xbb\x9di \xc4\x91i\xe1\xbb\x83m hi\xe1\xbb\x87u l\xe1\xbb\xb1c", response.content)
                self.assertIn(b"Thu th\xe1\xba\xadp l\xc3\xbac", response.content)
                data_service.assert_called_once_with(request.user, group_id, question, as_of=ANY)

    @patch("cafeflow.assistant_views.can_read_news", return_value=True)
    def test_vietnamese_market_questions_render_each_series_unit_currency_and_rate_type(self, _permission):
        price_question = "Giá cà phê Robusta hiện nay là bao nhiêu?"
        prices = (
            AssistantDataRecord(
                "Robustas", "152.5", "usd_cent_per_lb", "ICO", None,
                date(2026, 12, 8), datetime(2026, 12, 8, 9, tzinfo=UTC), None,
                "threshold_unconfigured", (("series", "robustas"), ("source_code", "ico")),
                record_id=103,
            ),
            AssistantDataRecord(
                "Arabica", "310.2", "vnd_per_kg", "Giacaphe", None,
                date(2026, 12, 8), datetime(2026, 12, 8, 9, tzinfo=UTC), None,
                "threshold_unconfigured", (("series", "arabica"), ("source_code", "giacaphe")),
                record_id=104,
            ),
        )
        fx_question = "Tỷ giá USD và EUR hiện nay?"
        rates = (
            AssistantDataRecord(
                "US Dollar · Mua tiền mặt", "25700", "VND/USD", "Vietcombank", None,
                datetime(2026, 12, 8, 9, tzinfo=UTC), datetime(2026, 12, 8, 9, 1, tzinfo=UTC),
                None, "threshold_unconfigured",
                (("currency_code", "USD"), ("rate_type", "cash_buy"), ("source_code", "vietcombank")),
                record_id=105,
            ),
            AssistantDataRecord(
                "US Dollar · Bán", "25800", "VND/USD", "Vietcombank", None,
                datetime(2026, 12, 8, 9, tzinfo=UTC), datetime(2026, 12, 8, 9, 1, tzinfo=UTC),
                None, "threshold_unconfigured",
                (("currency_code", "USD"), ("rate_type", "sell"), ("source_code", "vietcombank")),
                record_id=106,
            ),
            AssistantDataRecord(
                "Euro · Mua chuyển khoản", "28100", "VND/EUR", "Vietcombank", None,
                datetime(2026, 12, 8, 9, tzinfo=UTC), datetime(2026, 12, 8, 9, 1, tzinfo=UTC),
                None, "threshold_unconfigured",
                (("currency_code", "EUR"), ("rate_type", "transfer_buy"), ("source_code", "vietcombank")),
                record_id=107,
            ),
        )

        for question, group_id, records, expected in (
            (price_question, "coffee_prices", prices, ("152.5 usd_cent_per_lb", "310.2 vnd_per_kg", "ICO", "Giacaphe")),
            (fx_question, "exchange_rates", rates, ("USD · cash_buy", "USD · sell", "EUR · transfer_buy")),
        ):
            with self.subTest(group=group_id):
                request = self.request("post", question)
                with patch("cafeflow.assistant_views.fetch_assistant_data", return_value=AssistantDataResult(
                    group_id, "available", records,
                )) as data_service:
                    response = self.view(request)
                self.assertEqual(response.status_code, 200)
                for fact in expected:
                    self.assertIn(fact.encode(), response.content)
                data_service.assert_called_once_with(request.user, group_id, question, as_of=ANY)

    @patch("cafeflow.assistant_views.can_read_news", return_value=True)
    def test_missing_record_value_is_reported_as_missing_without_inference(self, _permission):
        request = self.request("post", "What is the latest ICO Robusta price?")
        record = AssistantDataRecord(
            label="Robustas", value=None, unit=None, source="ICO", source_url=None,
            observed_at=None, retrieved_at=None, is_stale=None,
            freshness_status="threshold_unconfigured", attributes=(),
        )
        with patch("cafeflow.assistant_views.route_question", return_value=RoutingResult(
            "routed", "coffee_prices", "fixture", ("coffee_prices",),
        )), patch("cafeflow.assistant_views.fetch_assistant_data", return_value=AssistantDataResult(
            "coffee_prices", "available", (record,),
        )):
            response = self.view(request)

        content = response.content.decode("utf-8")
        self.assertIn("Tạm thời không khả dụng", content)
        self.assertNotIn("chưa có giá trị", content)
        self.assertNotIn("152.5", content)

    def test_answer_composer_keeps_price_series_and_exchange_rate_types_separate(self):
        observed_date = date(2026, 12, 8)
        time = datetime(2026, 12, 8, 9, tzinfo=UTC)
        prices = (
            AssistantDataRecord(
                "Robustas", "152.5", "usd_cent_per_lb", "ICO", None, observed_date, time,
                None, "threshold_unconfigured", (("series", "robustas"),),
            ),
            AssistantDataRecord(
                "Arabica", "310.2", "vnd_per_kg", "Giacaphe", None, observed_date, time,
                None, "threshold_unconfigured", (("series", "arabica"),),
            ),
        )
        price_summary, price_lines = compose_data_answer("coffee_prices", prices)
        self.assertIn("2 quan sát", price_summary)
        self.assertEqual(len(price_lines), 2)
        self.assertIn("robustas: 152.5 usd_cent_per_lb; nguồn ICO", price_lines[0])
        self.assertIn("arabica: 310.2 vnd_per_kg; nguồn Giacaphe", price_lines[1])
        self.assertIn("vnd_per_kg", price_lines[1])

        rates = (
            AssistantDataRecord(
                "US Dollar · Mua tiền mặt", "25700", "VND/USD", "Vietcombank", None,
                time, time, None, "threshold_unconfigured",
                (("currency_code", "USD"), ("rate_type", "cash_buy")),
            ),
            AssistantDataRecord(
                "US Dollar · Bán", "25800", "VND/USD", "Vietcombank", None,
                time, time, None, "threshold_unconfigured",
                (("currency_code", "USD"), ("rate_type", "sell")),
            ),
            AssistantDataRecord(
                "Euro · Mua chuyển khoản", "28100", "VND/EUR", "Vietcombank", None,
                time, time, None, "threshold_unconfigured",
                (("currency_code", "EUR"), ("rate_type", "transfer_buy")),
            ),
        )
        _, rate_lines = compose_data_answer("exchange_rates", rates)
        self.assertIn("USD · cash_buy: 25700 VND/USD", rate_lines[0])
        self.assertIn("USD · sell: 25800 VND/USD", rate_lines[1])
        self.assertIn("EUR · transfer_buy: 28100 VND/EUR", rate_lines[2])

    def test_freshness_answer_keeps_unconfigured_threshold_and_unknown_stale(self):
        run = AssistantDataRecord(
            "Lần thu thập gần nhất", "succeeded", None, "ICO", None, None, None, None,
            "threshold_unconfigured",
            (("source_code", "ico"), ("started_at", "2026-12-08T08:00:00+07:00"),
             ("finished_at", "2026-12-08T08:01:00+07:00")),
        )
        observation = AssistantDataRecord(
            "Robustas", "152.5", "usd_cent_per_lb", "ICO", None,
            date(2026, 12, 8), None, None, "threshold_unconfigured",
            (("source_code", "ico"),),
        )

        summary, lines = compose_data_answer("data_freshness", (run, observation))

        self.assertIn("Threshold chưa cấu hình", summary)
        self.assertIn("thu thập lúc chưa ghi nhận", lines[0])
        self.assertIn("freshness threshold_unconfigured; is_stale chưa xác định", lines[1])

        configured_summary, _ = compose_data_answer(
            "data_freshness", (run, replace(observation, is_stale=True, freshness_status="stale")),
        )
        self.assertIn("Trạng thái freshness được hiển thị riêng", configured_summary)
        self.assertNotIn("Threshold chưa cấu hình", configured_summary)

    @patch("cafeflow.assistant_views.can_read_news", return_value=True)
    @patch("cafeflow.assistant_views.fetch_assistant_data")
    def test_non_routed_question_never_reads_data(self, data_service, _permission):
        request = self.request("post", "Recommend a movie")
        with patch("cafeflow.assistant_views.route_question", return_value=RoutingResult(
            "unsupported", None, "Only market questions are supported.", (),
        )):
            response = self.view(request)

        self.assertEqual(response.status_code, 200)
        self.assertIn("Ngoài phạm vi hỗ trợ", response.content.decode("utf-8"))
        data_service.assert_not_called()

    @patch("cafeflow.assistant_views.can_read_news", return_value=True)
    def test_ambiguous_question_never_reads_data_or_invokes_orchestrator(self, _permission):
        request = self.request("post", "coffee prices and exchange rates")
        with patch("cafeflow.assistant_views.route_question", return_value=RoutingResult(
            "ambiguous", None, "Please ask about one topic.", ("coffee_prices", "exchange_rates"),
        )), patch("cafeflow.assistant_views.fetch_assistant_data") as data_service, \
             patch("cafeflow.assistant_views.orchestrate_assistant_response") as orchestrator:
            response = self.view(request)

        self.assertEqual(response.status_code, 200)
        self.assertIn("Cần làm rõ câu hỏi", response.content.decode("utf-8"))
        data_service.assert_not_called()
        orchestrator.assert_not_called()

    @patch("cafeflow.assistant_views.can_read_news", return_value=True)
    def test_no_data_and_policy_pending_map_to_unavailable(self, _permission):
        for group_id, availability, reason in (
            ("coffee_prices", "no_data", "no_valid_observations"),
            ("market_movements", "policy_pending", "movement_comparison_policy_unconfirmed"),
            ("market_news", "policy_pending", "news_source_rights_unconfirmed"),
        ):
            with self.subTest(group=group_id):
                request = self.request("post", "question")
                with patch("cafeflow.assistant_views.route_question", return_value=RoutingResult(
                    "routed", group_id, "internal", (group_id,),
                )), patch("cafeflow.assistant_views.fetch_assistant_data", return_value=AssistantDataResult(
                    group_id, availability, (), reason,
                )):
                    response = self.view(request)
                self.assertEqual(response.status_code, 200)
                self.assertIn("Tạm thời không khả dụng", response.content.decode("utf-8"))
                self.assertNotIn(b"Evidence", response.content)
                self.assertNotIn(b"152.5", response.content)

    @patch("cafeflow.assistant_views.can_read_news", return_value=True)
    def test_data_service_error_uses_safe_fallback_without_invoking_response_service(self, _permission):
        request = self.request("post", "What is the latest ICO Robusta price?")
        with patch("cafeflow.assistant_views.route_question", return_value=RoutingResult(
            "routed", "coffee_prices", "fixture", ("coffee_prices",),
        )), patch("cafeflow.assistant_views.fetch_assistant_data", side_effect=AssistantDataServiceError(
            "provider secret raw database traceback",
        )), patch("cafeflow.assistant_views.orchestrate_assistant_response") as orchestrator:
            response = self.view(request)

        content = response.content.decode("utf-8")
        self.assertIn("Tạm thời không khả dụng", content)
        self.assertIn("temporarily unavailable", content)
        self.assertNotIn("provider secret", content)
        self.assertNotIn("database traceback", content)
        orchestrator.assert_not_called()

    def test_router_and_data_service_share_permission_check(self):
        request = self.request("post", "coffee price")
        denied = SimpleNamespace(
            is_authenticated=True, is_active=True, is_superuser=False, groups=FakeGroups(("Viewer",)),
        )
        request.user = denied
        with patch("cafeflow.assistant_views.route_question") as router, \
             patch("cafeflow.assistant_views.fetch_assistant_data") as data_service:
            response = self.view(request)
        self.assertEqual(response.status_code, 403)
        router.assert_not_called()
        data_service.assert_not_called()
