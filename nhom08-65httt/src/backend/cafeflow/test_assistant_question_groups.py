from unittest import TestCase

from .assistant_question_groups import QUESTION_GROUPS, get_question_group


class AssistantQuestionGroupTests(TestCase):
    def test_exactly_five_groups_with_stable_unique_ids(self):
        expected_ids = (
            "coffee_prices",
            "exchange_rates",
            "market_movements",
            "market_news",
            "data_freshness",
        )
        group_ids = tuple(group.id for group in QUESTION_GROUPS)

        self.assertEqual(len(QUESTION_GROUPS), 5)
        self.assertEqual(group_ids, expected_ids)
        self.assertEqual(len(set(group_ids)), len(group_ids))

    def test_every_group_has_display_content_and_examples(self):
        for group in QUESTION_GROUPS:
            with self.subTest(group_id=group.id):
                self.assertTrue(group.display_name.strip())
                self.assertTrue(group.description.strip())
                self.assertTrue(group.example_questions)
                self.assertTrue(all(
                    isinstance(question, str) and question.strip()
                    for question in group.example_questions
                ))
                self.assertTrue(group.routing_metadata)

    def test_lookup_returns_group_or_safely_returns_none(self):
        self.assertEqual(get_question_group("coffee_prices"), QUESTION_GROUPS[0])
        for invalid_id in ("unknown", "Coffee Prices", "", None, 12, [], {}):
            with self.subTest(group_id=invalid_id):
                self.assertIsNone(get_question_group(invalid_id))
