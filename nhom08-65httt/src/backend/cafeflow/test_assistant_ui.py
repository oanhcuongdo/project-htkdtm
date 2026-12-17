from unittest.mock import patch

from django.test import Client, SimpleTestCase, override_settings
from django.urls import reverse


@override_settings(CAFEFLOW_ASSISTANT_ENABLED=True)
class AssistantPageAuthenticationTests(SimpleTestCase):
    def test_anonymous_get_redirects_to_login_without_reading_data(self):
        with patch("cafeflow.assistant_views.fetch_assistant_data") as data_service:
            response = self.client.get(reverse("assistant-page"))

        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("news-login"), response["Location"])
        data_service.assert_not_called()

    def test_anonymous_post_redirects_to_login_without_routing_or_reading_data(self):
        with patch("cafeflow.assistant_views.route_question") as router, \
             patch("cafeflow.assistant_views.fetch_assistant_data") as data_service:
            response = Client().post(reverse("assistant-page"), {"question": "coffee price"})

        self.assertEqual(response.status_code, 302)
        router.assert_not_called()
        data_service.assert_not_called()
