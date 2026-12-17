from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from accounts.roles import ADMIN_GROUP, ANALYST_GROUP

from .bi_navigation import bi_base_url, bi_dashboards, dashboard_destination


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

    def test_bi_base_url_builds_slug_dashboards_and_rejects_unsafe_urls(self):
        with override_settings(CAFEFLOW_BI_BASE_URL="https://bi.example.org/", CAFEFLOW_BI_DASHBOARD_URL=""):
            self.assertEqual(bi_base_url(), "https://bi.example.org")
            self.assertEqual(dashboard_destination(), "https://bi.example.org/superset/dashboard/cafeflow-thi-truong/")
            items = bi_dashboards()
            self.assertEqual(len(items), 3)
            self.assertEqual(items[0]["url"], "https://bi.example.org/superset/dashboard/cafeflow-thi-truong/")
            self.assertEqual(items[1]["url"], "https://bi.example.org/superset/dashboard/cafeflow-chat-luong-du-lieu/")
            self.assertTrue(items[2]["ready"])
            self.assertEqual(items[2]["url"], "https://bi.example.org/superset/dashboard/cafeflow-thu-mua-real/")
            self.assertEqual(items[2]["status_label"], "Sẵn sàng · RLS")

        for unsafe in ("http://bi.example.org", "https://user:pass@bi.example.org", "https://bi.example.org/?a=1"):
            with self.subTest(unsafe=unsafe), override_settings(CAFEFLOW_BI_BASE_URL=unsafe, CAFEFLOW_BI_DASHBOARD_URL=""):
                self.assertIsNone(bi_base_url())
                self.assertEqual(bi_dashboards(), [])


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

    @override_settings(CAFEFLOW_BI_BASE_URL="", CAFEFLOW_BI_DASHBOARD_URL="")
    def test_missing_destination_and_public_source_navigation(self):
        overview = reverse("overview")
        sources_url = reverse("sources-page")
        response = self.client.get(overview)
        self.assertContains(response, f'href="{sources_url}"')
        self.assertContains(response, 'id="source-status"')
        self.assertContains(response, "Chưa có dữ liệu hợp lệ")
        sources_response = self.client.get(sources_url)
        self.assertContains(sources_response, "Tình trạng nguồn dữ liệu")
        self.assertContains(sources_response, f'href="{sources_url}" aria-current="page"')
        self._login(ANALYST_GROUP)
        self.assertContains(self.client.get(reverse("bi-home")), "Chưa có liên kết dashboard")

    @override_settings(CAFEFLOW_BI_BASE_URL="https://bi.example.org", CAFEFLOW_BI_DASHBOARD_URL="")
    def test_bi_base_url_renders_ready_slugs_and_pending_procurement_for_admin_and_analyst(self):
        path = reverse("bi-home")
        self._login("regular")
        self.assertEqual(self.client.get(path).status_code, 403)
        for role in (ADMIN_GROUP, ANALYST_GROUP):
            self._login(role)
            response = self.client.get(path)
            self.assertContains(response, "https://bi.example.org/superset/dashboard/cafeflow-thi-truong/")
            self.assertContains(response, "https://bi.example.org/superset/dashboard/cafeflow-chat-luong-du-lieu/")
            self.assertContains(response, "https://bi.example.org/superset/dashboard/cafeflow-thu-mua-real/")
            self.assertContains(response, "Sẵn sàng · RLS")
