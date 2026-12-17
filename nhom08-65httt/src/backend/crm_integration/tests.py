from unittest.mock import Mock, patch

from django.test import SimpleTestCase, override_settings

from .client import CiviCRMError, integration_enabled, search_organizations


class CiviCRMClientTests(SimpleTestCase):
    @override_settings(
        CAFEFLOW_CIVICRM_ENABLED=False,
        CIVICRM_API_BASE_URL="http://civicrm",
        CIVICRM_API_TOKEN="test-token",
    )
    @patch("crm_integration.client.requests.get")
    def test_disabled_integration_does_not_make_http_request(self, civicrm_request):
        self.assertFalse(integration_enabled())

        with self.assertRaises(CiviCRMError) as caught:
            search_organizations("supplier")

        self.assertEqual(caught.exception.code, "civicrm_disabled")
        civicrm_request.assert_not_called()

    @override_settings(
        CAFEFLOW_CIVICRM_ENABLED=True,
        CIVICRM_API_BASE_URL="http://civicrm",
        CIVICRM_API_TOKEN="test-token",
    )
    @patch("crm_integration.client.requests.get")
    def test_enabled_integration_reads_only_organization_fields(self, civicrm_request):
        response = Mock(status_code=200, content=b"{}")
        response.json.return_value = {
            "values": [{
                "id": 42,
                "display_name": "Test Supplier",
                "contact_type": "Organization",
                "is_deleted": False,
            }],
        }
        civicrm_request.return_value = response

        result = search_organizations("Supplier")

        self.assertEqual(result[0]["id"], 42)
        self.assertEqual(result[0]["display_name"], "Test Supplier")
        call = civicrm_request.call_args
        self.assertEqual(call.args[0], "http://civicrm/civicrm/ajax/api4/Contact/get")
        self.assertEqual(call.kwargs["headers"]["Authorization"], "Bearer test-token")
        self.assertEqual(call.kwargs["timeout"], (3, 8.0))
