from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from accounts.roles import ADMIN_GROUP, ANALYST_GROUP

from .bi_navigation import dashboard_destination


class BIDestinationTests(SimpleTestCase):
    def test_only_safe_explicit_destinations(self):
        for value, expected in [
            ("", None),
            ("https://bi.example.org/superset/dashboard/coffee/", "https://bi.example.org/superset/dashboard/coffee/"),
            ("http://127.0.0.1:8088/dashboard/", "http://127.0.0.1:8088/dashboard/"),
            ("http://[::1]:8088/dashboard/", "http://[::1]:8088/dashboard/"),
            ("http://bi.example.org/dashboard/", None),
            ("https://user:pass@bi.example.org/dashboard/", None),
            ("https://bi.example.org/dashboard/?config=value", None),
            ("https://bi.example.org/dashboard/#fragment", None),
            ("https://bi.example.org:99999/dashboard/", None),
            ("https://bi.example.org:0/dashboard/", None),
            ("https://bi.example.org/path\\redirect", None),
            ("//bi.example.org/dashboard/", None),
            ("javascript:void(0)", None),
        ]:
            with self.subTest(value=value), override_settings(CAFEFLOW_BI_DASHBOARD_URL=value):
                self.assertEqual(dashboard_destination(), expected)


class BINavigationTests(TestCase):
    def _login(self, role):
        user = get_user_model().objects.create_user(username=role)
        if role in (ADMIN_GROUP, ANALYST_GROUP):
            user.groups.add(Group.objects.get_or_create(name=role)[0])
        self.client.force_login(user)

    @override_settings(CAFEFLOW_BI_DASHBOARD_URL="https://bi.example.org/superset/dashboard/coffee/")
    def test_only_active_roles_receive_the_superset_destination(self):
        path = reverse("bi-home")
        self.assertRedirects(self.client.get(path), f'{reverse("bi-login")}?next={path}')
        self._login("regular")
        denied = self.client.get(path)
        self.assertNotContains(denied, "bi.example.org", status_code=403)
        for role in (ADMIN_GROUP, ANALYST_GROUP):
            self._login(role)
            response = self.client.get(path, {"url": "https://untrusted.example.org"})
            self.assertContains(response, "https://bi.example.org/superset/dashboard/coffee/")
            self.assertNotContains(response, "untrusted.example.org")
            self.assertContains(response, f'href="{path}" aria-current="page"')
            self.assertIn("no-store", response.headers["Cache-Control"])
        self.assertEqual(self.client.post(path).status_code, 405)

    @override_settings(CAFEFLOW_BI_DASHBOARD_URL="")
    def test_missing_destination_and_public_source_navigation(self):
        overview = reverse("overview")
        response = self.client.get(overview)
        self.assertContains(response, f'href="{overview}#source-status"')
        self.assertContains(response, 'id="source-status"')
        self.assertContains(response, "Chưa có dữ liệu hợp lệ")
        self._login(ANALYST_GROUP)
        self.assertContains(self.client.get(reverse("bi-home")), "Chưa có liên kết dashboard")
