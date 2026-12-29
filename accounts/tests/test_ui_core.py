from pathlib import Path

from django.contrib.auth import get_user_model
from django.contrib.staticfiles import finders
from django.test import Client, TestCase
from django.urls import reverse

User = get_user_model()

SHARED_STYLESHEET = "/static/css/app.css"
LAYOUT_MARKERS = ("site-header", 'data-ui="core"', "UKS")


class UiCoreTests(TestCase):
    def _assert_shared_layout(self, response):
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, SHARED_STYLESHEET)
        for marker in LAYOUT_MARKERS:
            self.assertContains(response, marker)
        self.assertContains(response, 'rel="stylesheet"')

    def test_login_page_uses_shared_stylesheet(self):
        response = Client().get(reverse("accounts:login"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "/static/css/app.css")
        self.assertContains(response, "site-header")
        self.assertContains(response, 'data-ui="core"')

    def test_anonymous_login_and_register_use_shared_layout(self):
        client = Client()
        login = client.get(reverse("accounts:login"))
        register = client.get(reverse("accounts:register"))
        self._assert_shared_layout(login)
        self._assert_shared_layout(register)
        self.assertContains(login, 'name="username"')
        self.assertContains(login, 'name="password"')
        self.assertContains(login, "csrfmiddlewaretoken")
        self.assertContains(login, reverse("accounts:register"))
        self.assertContains(register, 'name="username"')
        self.assertContains(register, 'name="password1"')
        self.assertContains(register, 'name="password2"')
        self.assertContains(register, "csrfmiddlewaretoken")
        self.assertContains(register, reverse("accounts:login"))

    def test_signed_in_home_uses_shared_layout(self):
        User.objects.create_user(username="alice", password="AlicePass123!")
        client = Client()
        self.assertTrue(client.login(username="alice", password="AlicePass123!"))
        response = client.get(reverse("accounts:home"))
        self._assert_shared_layout(response)
        self.assertContains(response, "Signed in as alice.")
        self.assertContains(response, reverse("accounts:logout"))

    def test_required_password_change_uses_shared_layout(self):
        user = User.objects.create_user(username="bob", password="BobPass123!")
        user.profile.must_change_password = True
        user.profile.save(update_fields=["must_change_password"])
        client = Client()
        self.assertTrue(client.login(username="bob", password="BobPass123!"))
        response = client.get(reverse("accounts:password_change_required"))
        self._assert_shared_layout(response)
        self.assertContains(response, 'name="old_password"')
        self.assertContains(response, 'name="new_password1"')
        self.assertContains(response, 'name="new_password2"')
        self.assertContains(response, "csrfmiddlewaretoken")
        self.assertContains(
            response, "You must change the generated password before using the system."
        )

    def test_register_administrator_uses_shared_layout(self):
        admin = User.objects.create_superuser(
            username="superadmin",
            email="superadmin@localhost",
            password="ChangedPass123!",
        )
        admin.profile.must_change_password = False
        admin.profile.save(update_fields=["must_change_password"])
        client = Client()
        self.assertTrue(
            client.login(username="superadmin", password="ChangedPass123!")
        )
        response = client.get(reverse("accounts:register_administrator"))
        self._assert_shared_layout(response)
        self.assertContains(response, 'name="username"')
        self.assertContains(response, 'name="password1"')
        self.assertContains(response, 'name="password2"')
        self.assertContains(response, "csrfmiddlewaretoken")
        self.assertContains(response, reverse("accounts:home"))

    def test_shared_stylesheet_is_findable_and_defines_theme_tokens(self):
        found = finders.find("css/app.css")
        self.assertIsNotNone(found)
        css = Path(found).read_text(encoding="utf-8")
        self.assertIn("--color-navy-anchor: #000080", css)
        self.assertIn("--color-sunbeam-anchor: #ffef00", css)
        self.assertIn("--color-navy: #0b1658", css)
        self.assertIn("--color-accent: #ffef00", css)
        self.assertIn("--color-surface:", css)
        self.assertIn("--color-text:", css)
        self.assertIn("--color-text-muted:", css)
        self.assertIn("--color-border:", css)
        self.assertIn("--color-error:", css)
        self.assertIn(":root", css)

    def test_shared_stylesheet_uses_dark_mode_surfaces(self):
        found = finders.find("css/app.css")
        self.assertIsNotNone(found)
        css = Path(found).read_text(encoding="utf-8")
        self.assertIn("--color-surface: #0d1224", css)
        self.assertIn("--color-card: #161c34", css)
        self.assertIn("--color-text: #e8eaf4", css)
        self.assertNotIn("--color-surface: #eef0f6", css)
        self.assertNotIn("--color-card: #ffffff", css)
