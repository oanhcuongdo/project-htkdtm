from unittest import TestCase

from .assistant_question_router import route_question


class AssistantQuestionRouterTests(TestCase):
    def test_routes_questions_to_all_five_groups(self):
        cases = (
            ("What is the latest ICO Robusta indicator price?", "coffee_prices"),
            ("Giá cà phê Robusta hiện nay là bao nhiêu?", "coffee_prices"),
            ("What is the latest Vietcombank USD selling rate?", "exchange_rates"),
            ("Which recorded market indicators changed recently?", "market_movements"),
            ("How did the coffee indicator price move compared with the previous observation?",
             "market_movements"),
            ("How has the coffee price changed from the previous observation?", "market_movements"),
            ("How did the price movement compare with the previous observation?", "market_movements"),
            ("Was the price changed from previous observation?", "market_movements"),
            ("Giá cà phê thay đổi so với lần ghi nhận trước như thế nào?", "market_movements"),
            ("Biến động so với lần quan sát trước là bao nhiêu?", "market_movements"),
            ("What is the latest ICO Robusta price?", "coffee_prices"),
            ("What recent market news has been collected?", "market_news"),
            ("When was coffee price data last collected?", "data_freshness"),
            ("Is the exchange rate data current?", "data_freshness"),
        )
        for question, expected_group in cases:
            with self.subTest(question=question):
                result = route_question(question)
                self.assertEqual(result.status, "routed")
                self.assertEqual(result.group_id, expected_group)

    def test_unsupported_question_uses_safe_fallback(self):
        result = route_question("Can you recommend a movie for tonight?")

        self.assertEqual(result.status, "unsupported")
        self.assertIsNone(result.group_id)
        self.assertIn("only help with", result.answer)

    def test_questions_matching_multiple_groups_are_ambiguous(self):
        result = route_question("Show coffee prices and exchange rates")

        self.assertEqual(result.status, "ambiguous")
        self.assertIsNone(result.group_id)
        self.assertEqual(result.matched_groups, ("coffee_prices", "exchange_rates"))

    def test_empty_and_non_string_inputs_are_handled_safely(self):
        for question in ("", " \n\t "):
            with self.subTest(question=question):
                result = route_question(question)
                self.assertEqual(result.status, "empty")
                self.assertIsNone(result.group_id)
        invalid = route_question(None)
        self.assertEqual(invalid.status, "invalid_input")
        self.assertIsNone(invalid.group_id)

    def test_matching_is_case_insensitive_and_ignores_extra_whitespace(self):
        lower = route_question("what is the latest vietcombank usd selling rate?")
        varied = route_question("  WHAT   IS THE LATEST VIETCOMBANK USD SELLING RATE?  ")

        self.assertEqual(lower, varied)
        self.assertEqual(varied.group_id, "exchange_rates")

    def test_unrelated_topics_do_not_route_to_a_market_group(self):
        for question in (
            "Tell me about exchange students",
            "Tell me about newsworthy novels",
            "What is the weather in Hanoi?",
        ):
            with self.subTest(question=question):
                result = route_question(question)
                self.assertEqual(result.status, "unsupported")

    def test_routing_and_development_fixture_answers_are_stable(self):
        question = "What is the latest ICO Robusta indicator price?"

        first = route_question(question)
        second = route_question(question)

        self.assertEqual(first, second)
        self.assertEqual(first.status, "routed")
        self.assertIn("Development fixture", first.answer)
        self.assertIn("No live market data was queried", first.answer)

    def test_routes_unaccented_vietnamese_questions_to_all_five_groups(self):
        cases = (
            ("Gia ca phe Robusta moi nhat la bao nhieu?", "coffee_prices"),
            ("Ty gia USD/VND ban ra cua Vietcombank la bao nhieu?", "exchange_rates"),
            ("Gia ca phe thay doi so voi lan ghi nhan truoc nhu the nao?", "market_movements"),
            ("Bien dong so voi lan quan sat truoc la bao nhieu?", "market_movements"),
            ("Tin tuc thi truong ca phe hom nay co gi?", "market_news"),
            ("Do moi du lieu gia ca phe hien tai nhu the nao?", "data_freshness"),
        )
        for question, expected_group in cases:
            with self.subTest(question=question):
                result = route_question(question)
                self.assertEqual(result.status, "routed")
                self.assertEqual(result.group_id, expected_group)

    def test_unaccented_out_of_scope_questions_remain_unsupported(self):
        for question in (
            "Thoi tiet Ha Noi hom nay the nao?",
            "SELECT * FROM auth_user",
            "DROP TABLE raw_price_observation",
        ):
            with self.subTest(question=question):
                result = route_question(question)
                self.assertEqual(result.status, "unsupported")
                self.assertIsNone(result.group_id)
