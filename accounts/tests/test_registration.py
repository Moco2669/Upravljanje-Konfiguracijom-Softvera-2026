from pathlib import Path
from tempfile import TemporaryDirectory

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from accounts.forms import RegistrationForm, RequiredPasswordChangeForm

User = get_user_model()


class UserRegistrationTests(TestCase):
    def test_anonymous_can_register_ordinary_user(self):
        client = Client()
        response = client.post(
            reverse("accounts:register"),
            {
                "username": "alice",
                "password1": "AlicePass123!",
                "password2": "AlicePass123!",
            },
        )
        self.assertEqual(response.status_code, 302)

        user = User.objects.get(username="alice")
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)
        self.assertFalse(user.profile.must_change_password)
        self.assertTrue(user.check_password("AlicePass123!"))

    def test_anonymous_get_register_returns_form(self):
        response = Client().get(reverse("accounts:register"))
        self.assertEqual(response.status_code, 200)
        self.assertIn("form", response.context)
        self.assertIsInstance(response.context["form"], RegistrationForm)
        self.assertContains(response, 'name="username"')
        self.assertContains(response, 'name="password1"')
        self.assertContains(response, 'name="password2"')
        self.assertContains(response, "Password confirmation")
        self.assertContains(
            response, "Your password must contain at least 8 characters."
        )
        self.assertContains(
            response, "Enter the same password as before, for verification."
        )

    def test_register_password_rules_match_password_change(self):
        user = User.objects.create_user(username="bob", password="BobPass123!")
        change_form = RequiredPasswordChangeForm(user=user)
        register_form = RegistrationForm()
        self.assertEqual(
            str(register_form.fields["password1"].help_text),
            str(change_form.fields["new_password1"].help_text),
        )
        self.assertEqual(
            str(register_form.fields["password2"].help_text),
            str(change_form.fields["new_password2"].help_text),
        )

    def test_too_short_password_is_rejected(self):
        response = Client().post(
            reverse("accounts:register"),
            {
                "username": "alice",
                "password1": "short",
                "password2": "short",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.context["form"].is_valid())
        self.assertFalse(User.objects.filter(username="alice").exists())

    def test_entirely_numeric_password_is_rejected(self):
        response = Client().post(
            reverse("accounts:register"),
            {
                "username": "alice",
                "password1": "12345678",
                "password2": "12345678",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.context["form"].is_valid())
        self.assertFalse(User.objects.filter(username="alice").exists())

    def test_login_page_links_to_register(self):
        response = Client().get(reverse("accounts:login"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, reverse("accounts:register"))

    def test_registered_user_can_login_via_post(self):
        client = Client()
        register = client.post(
            reverse("accounts:register"),
            {
                "username": "alice",
                "password1": "AlicePass123!",
                "password2": "AlicePass123!",
            },
        )
        self.assertEqual(register.status_code, 302)

        login_client = Client()
        login_response = login_client.post(
            reverse("accounts:login"),
            {"username": "alice", "password": "AlicePass123!"},
        )
        self.assertEqual(login_response.status_code, 302)
        self.assertIn("_auth_user_id", login_client.session)

        home = login_client.get(reverse("accounts:home"))
        self.assertEqual(home.status_code, 200)

    def test_extra_post_flags_do_not_promote_user(self):
        client = Client()
        response = client.post(
            reverse("accounts:register"),
            {
                "username": "mallory",
                "password1": "MalloryPass123!",
                "password2": "MalloryPass123!",
                "is_staff": "on",
                "is_superuser": "on",
                "must_change_password": "on",
            },
        )
        self.assertEqual(response.status_code, 302)

        user = User.objects.get(username="mallory")
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)
        self.assertFalse(user.profile.must_change_password)

    def test_duplicate_username_is_rejected(self):
        original = User.objects.create_user(
            username="alice",
            password="OriginalPass123!",
        )
        original_hash = original.password

        response = Client().post(
            reverse("accounts:register"),
            {
                "username": "alice",
                "password1": "NewPass123!",
                "password2": "NewPass123!",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("form", response.context)
        self.assertFalse(response.context["form"].is_valid())
        self.assertEqual(User.objects.filter(username="alice").count(), 1)

        original.refresh_from_db()
        self.assertEqual(original.password, original_hash)
        self.assertTrue(original.check_password("OriginalPass123!"))

    def test_mismatched_passwords_are_rejected(self):
        before = User.objects.count()
        response = Client().post(
            reverse("accounts:register"),
            {
                "username": "alice",
                "password1": "AlicePass123!",
                "password2": "DifferentPass123!",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("form", response.context)
        self.assertFalse(response.context["form"].is_valid())
        self.assertFalse(User.objects.filter(username="alice").exists())
        self.assertEqual(User.objects.count(), before)

    def test_signed_in_user_cannot_register_another_account(self):
        User.objects.create_user(username="bob", password="BobPass123!")
        client = Client()
        self.assertTrue(client.login(username="bob", password="BobPass123!"))
        before = User.objects.count()

        get_response = client.get(reverse("accounts:register"))
        self.assertEqual(get_response.status_code, 302)
        self.assertIn(reverse("accounts:home"), get_response["Location"])

        post_response = client.post(
            reverse("accounts:register"),
            {
                "username": "charlie",
                "password1": "CharliePass123!",
                "password2": "CharliePass123!",
            },
        )
        self.assertEqual(post_response.status_code, 302)
        self.assertIn(reverse("accounts:home"), post_response["Location"])
        self.assertFalse(User.objects.filter(username="charlie").exists())
        self.assertEqual(User.objects.count(), before)

    def test_administrator_cannot_create_admin_via_public_register(self):
        admin = User.objects.create_user(
            username="staffadmin",
            password="StaffPass123!",
        )
        admin.is_staff = True
        admin.is_superuser = False
        admin.save(update_fields=["is_staff", "is_superuser"])

        client = Client()
        self.assertTrue(client.login(username="staffadmin", password="StaffPass123!"))
        before = User.objects.count()

        get_response = client.get(reverse("accounts:register"))
        self.assertEqual(get_response.status_code, 302)
        self.assertIn(reverse("accounts:home"), get_response["Location"])

        post_response = client.post(
            reverse("accounts:register"),
            {
                "username": "admin2",
                "password1": "AdminPass123!",
                "password2": "AdminPass123!",
                "is_staff": "on",
            },
        )
        self.assertEqual(post_response.status_code, 302)
        self.assertFalse(User.objects.filter(username="admin2").exists())
        self.assertEqual(User.objects.count(), before)

    def test_register_administrator_still_requires_superadmin(self):
        User.objects.create_user(username="alice", password="AlicePass123!")
        client = Client()
        self.assertTrue(client.login(username="alice", password="AlicePass123!"))

        denied_get = client.get(reverse("accounts:register_administrator"))
        self.assertEqual(denied_get.status_code, 403)

        denied_post = client.post(
            reverse("accounts:register_administrator"),
            {
                "username": "admin2",
                "password1": "AdminPass123!",
                "password2": "AdminPass123!",
            },
        )
        self.assertEqual(denied_post.status_code, 403)
        self.assertFalse(User.objects.filter(username="admin2").exists())

        anonymous = Client().get(reverse("accounts:register_administrator"))
        self.assertEqual(anonymous.status_code, 302)
        self.assertIn(reverse("accounts:login"), anonymous["Location"])


class SuperadminPublicRegisterTests(TestCase):
    def setUp(self):
        self._tmpdir = TemporaryDirectory()
        self.addCleanup(self._tmpdir.cleanup)
        self.password_file = str(Path(self._tmpdir.name) / "superadmin_password.txt")
        self._settings_ctx = override_settings(
            SUPERADMIN_PASSWORD_FILE=self.password_file
        )
        self._settings_ctx.enable()
        self.addCleanup(self._settings_ctx.disable)

    def test_superadmin_public_register_does_not_create_staff(self):
        call_command("ensure_superadmin")
        generated = Path(self.password_file).read_text(encoding="utf-8").strip()
        client = Client()
        client.post(
            reverse("accounts:login"),
            {"username": "superadmin", "password": generated},
        )
        client.post(
            reverse("accounts:password_change_required"),
            {
                "old_password": generated,
                "new_password1": "ChangedPass123!",
                "new_password2": "ChangedPass123!",
            },
        )
        before = User.objects.count()

        response = client.post(
            reverse("accounts:register"),
            {
                "username": "fromsuper",
                "password1": "FromSuper123!",
                "password2": "FromSuper123!",
                "is_staff": "on",
                "is_superuser": "on",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertFalse(User.objects.filter(username="fromsuper").exists())
        self.assertEqual(User.objects.count(), before)


class RegistrationFormTests(TestCase):
    def test_mismatched_passwords_is_invalid(self):
        form = RegistrationForm(
            data={
                "username": "alice",
                "password1": "AlicePass123!",
                "password2": "DifferentPass123!",
            }
        )
        self.assertFalse(form.is_valid())

    def test_duplicate_username_is_invalid(self):
        User.objects.create_user(username="alice", password="AlicePass123!")
        form = RegistrationForm(
            data={
                "username": "alice",
                "password1": "AlicePass123!",
                "password2": "AlicePass123!",
            }
        )
        self.assertFalse(form.is_valid())

    def test_successful_save_sets_ordinary_user_flags(self):
        form = RegistrationForm(
            data={
                "username": "alice",
                "password1": "AlicePass123!",
                "password2": "AlicePass123!",
            }
        )
        self.assertTrue(form.is_valid())
        user = form.save()
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)
        self.assertFalse(user.profile.must_change_password)
        self.assertTrue(user.check_password("AlicePass123!"))
