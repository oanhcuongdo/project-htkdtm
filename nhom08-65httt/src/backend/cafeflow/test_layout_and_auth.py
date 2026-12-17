from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from accounts.roles import ADMIN_GROUP, ANALYST_GROUP, ensure_default_groups


@override_settings(CSRF_COOKIE_SECURE=False, CAFEFLOW_ASSISTANT_ENABLED=True)
class SharedLayoutAndCentralizedAuthTests(TestCase):
    def setUp(self):
        ensure_default_groups()
        User = get_user_model()
        self.admin = User.objects.create_user(username="ui-admin", password="secret-password-123")
        self.admin.groups.add(Group.objects.get(name=ADMIN_GROUP))

        self.analyst = User.objects.create_user(username="ui-analyst", password="secret-password-123")
        self.analyst.groups.add(Group.objects.get(name=ANALYST_GROUP))

        # Deliberately name an unprivileged user "admin-fake" to verify roles are never inferred from username.
        self.outsider = User.objects.create_user(username="admin-fake", password="secret-password-123")

    def test_centralized_login_and_legacy_login_urls_render_and_enforce_csrf(self):
        client = Client(enforce_csrf_checks=True)
        for name in ("login", "news-login", "bi-login", "procurement-login", "brief-login"):
            with self.subTest(url_name=name):
                resp = client.get(reverse(name))
                self.assertEqual(resp.status_code, 200)
                self.assertContains(resp, "Đăng nhập CafeFlow Market BI")

        no_csrf = client.post(reverse("login"), {"username": "ui-admin", "password": "secret-password-123"})
        self.assertEqual(no_csrf.status_code, 403)

    def test_open_redirect_is_blocked_on_centralized_login(self):
        client = Client()
        for bad_next in ("https://evil.example/phish", "//evil.example/phish"):
            with self.subTest(bad_next=bad_next):
                resp = client.post(
                    f"{reverse('login')}?next={bad_next}",
                    {"username": "ui-admin", "password": "secret-password-123"},
                )
                self.assertEqual(resp.status_code, 302)
                self.assertEqual(resp["Location"], reverse("overview"))

    def test_single_session_across_modules_and_role_badges(self):
        client = Client()
        login_resp = client.post(
            f"{reverse('login')}?next=/procurement/",
            {"username": "ui-admin", "password": "secret-password-123"},
        )
        self.assertRedirects(login_resp, "/procurement/")

        for path in ("/", "/market/", "/news/", "/briefs/", "/procurement/", "/alerts/", "/assistant/", "/bi/"):
            page = client.get(path)
            self.assertEqual(page.status_code, 200, path)
            self.assertContains(page, "ui-admin")
            self.assertContains(page, "role-badge--admin")
            self.assertContains(page, "/cms/users/")
        self.assertEqual(client.get("/cms/users/").status_code, 200)

        # Logout via POST clears session and returns to overview.
        logout_resp = client.post(reverse("logout"))
        self.assertRedirects(logout_resp, reverse("overview"))
        guest_home = client.get(reverse("overview"))
        self.assertContains(guest_home, 'href="/login/?next=/"')

    def test_analyst_and_fake_admin_username_cannot_see_or_access_admin(self):
        analyst_client = Client()
        analyst_client.force_login(self.analyst)
        home = analyst_client.get(reverse("overview"))
        self.assertEqual(home.status_code, 200)
        self.assertContains(home, "ui-analyst")
        self.assertContains(home, "role-badge--analyst")
        self.assertNotContains(home, "/cms/users/")
        self.assertEqual(analyst_client.get("/cms/").status_code, 302)
        for path in ("/news/", "/briefs/", "/procurement/", "/alerts/", "/assistant/", "/bi/"):
            self.assertEqual(analyst_client.get(path).status_code, 200, path)

        fake_client = Client()
        fake_client.force_login(self.outsider)
        fake_home = fake_client.get(reverse("overview"))
        self.assertContains(fake_home, "admin-fake")
        self.assertContains(fake_home, "Chưa phân quyền")
        self.assertNotContains(fake_home, "role-badge--admin")
        self.assertEqual(fake_client.get("/news/").status_code, 403)

    def test_authenticated_users_redirect_from_login_without_loop(self):
        guest = self.client.get(reverse("login"))
        self.assertEqual(guest.status_code, 200)

        for user in (self.admin, self.analyst, self.outsider):
            client = self.client_class()
            client.force_login(user)
            res = client.get(reverse("login"))
            self.assertRedirects(res, reverse("overview"), fetch_redirect_response=False)
            res_next = client.get(f'{reverse("login")}?next=/sources/')
            self.assertRedirects(res_next, "/sources/", fetch_redirect_response=False)

        outsider_client = self.client_class()
        outsider_client.force_login(self.outsider)
        bi_login_res = outsider_client.get(reverse("bi-login"), follow=True)
        self.assertEqual(bi_login_res.status_code, 403)
