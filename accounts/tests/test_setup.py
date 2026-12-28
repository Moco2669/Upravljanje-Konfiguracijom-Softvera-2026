from pathlib import Path
from tempfile import TemporaryDirectory

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from accounts.forms import AdministratorCreationForm
from accounts.models import UserProfile

User = get_user_model()


class SystemSetupTests(TestCase):
    def setUp(self):
        self._tmpdir = TemporaryDirectory()
        self.addCleanup(self._tmpdir.cleanup)
        self.password_file = str(Path(self._tmpdir.name) / "superadmin_password.txt")
        self._settings_ctx = override_settings(SUPERADMIN_PASSWORD_FILE=self.password_file)
        self._settings_ctx.enable()
        self.addCleanup(self._settings_ctx.disable)

    def test_ensure_superadmin_writes_password_file(self):
        call_command("ensure_superadmin")

        path = Path(self.password_file)
        self.assertTrue(path.is_file())
        password = path.read_text(encoding="utf-8").strip()
        self.assertGreaterEqual(len(password), 12)

        user = User.objects.get(username="superadmin")
        self.assertTrue(user.is_superuser)
        self.assertTrue(user.is_staff)
        self.assertTrue(user.check_password(password))
        self.assertTrue(user.profile.must_change_password)

    def test_compose_persists_superadmin_password_file(self):
        root = Path(__file__).resolve().parents[2]
        compose = (root / "compose.yaml").read_text(encoding="utf-8")
        web = compose.split("\n  web:\n", 1)[1].split("\n  db:\n", 1)[0]
        self.assertIn("- ./secrets:/app/secrets", web)

        dockerignore = (root / ".dockerignore").read_text(encoding="utf-8").splitlines()
        self.assertIn("secrets", dockerignore)

    def test_superadmin_must_change_password_before_using_the_app(self):
        call_command("ensure_superadmin")
        password = Path(self.password_file).read_text(encoding="utf-8").strip()
        client = Client()
        self.assertTrue(client.login(username="superadmin", password=password))

        blocked = client.get(reverse("accounts:home"))
        self.assertEqual(blocked.status_code, 302)
        self.assertIn(reverse("accounts:password_change_required"), blocked["Location"])

        change = client.post(
            reverse("accounts:password_change_required"),
            {
                "old_password": password,
                "new_password1": "ChangedPass123!",
                "new_password2": "ChangedPass123!",
            },
        )
        self.assertEqual(change.status_code, 302)

        user = User.objects.get(username="superadmin")
        self.assertFalse(user.profile.must_change_password)

        allowed = client.get(reverse("accounts:home"))
        self.assertEqual(allowed.status_code, 200)

    def test_only_superadmin_can_register_administrators(self):
        call_command("ensure_superadmin")
        password = Path(self.password_file).read_text(encoding="utf-8").strip()
        client = Client()
        client.login(username="superadmin", password=password)
        client.post(
            reverse("accounts:password_change_required"),
            {
                "old_password": password,
                "new_password1": "ChangedPass123!",
                "new_password2": "ChangedPass123!",
            },
        )

        response = client.post(
            reverse("accounts:register_administrator"),
            {
                "username": "admin1",
                "password1": "AdminPass123!",
                "password2": "AdminPass123!",
            },
        )
        self.assertEqual(response.status_code, 302)
        admin = User.objects.get(username="admin1")
        self.assertTrue(admin.is_staff)
        self.assertFalse(admin.is_superuser)
        self.assertFalse(admin.profile.must_change_password)

        User.objects.create_user(username="alice", password="AlicePass123!")
        other = Client()
        other.login(username="alice", password="AlicePass123!")
        denied = other.post(
            reverse("accounts:register_administrator"),
            {
                "username": "admin2",
                "password1": "AdminPass123!",
                "password2": "AdminPass123!",
            },
        )
        self.assertEqual(denied.status_code, 403)
        self.assertFalse(User.objects.filter(username="admin2").exists())

    def test_administrator_cannot_register_administrators(self):
        admin = User.objects.create_user(username="staffadmin", password="StaffPass123!")
        admin.is_staff = True
        admin.is_superuser = False
        admin.save(update_fields=["is_staff", "is_superuser"])

        client = Client()
        self.assertTrue(client.login(username="staffadmin", password="StaffPass123!"))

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

    def _generated_superadmin_password(self):
        call_command("ensure_superadmin")
        return Path(self.password_file).read_text(encoding="utf-8").strip()

    def _login_via_post(self, client, username, password):
        return client.post(
            reverse("accounts:login"),
            {"username": username, "password": password},
        )

    def _complete_required_password_change(
        self, client, old_password, new_password="ChangedPass123!"
    ):
        return client.post(
            reverse("accounts:password_change_required"),
            {
                "old_password": old_password,
                "new_password1": new_password,
                "new_password2": new_password,
            },
        )

    def _client_as_unlocked_superadmin(self, new_password="ChangedPass123!"):
        generated = self._generated_superadmin_password()
        client = Client()
        self._login_via_post(client, "superadmin", generated)
        self._complete_required_password_change(client, generated, new_password)
        return client

    def test_ensure_superadmin_is_noop_on_second_run(self):
        call_command("ensure_superadmin")
        path = Path(self.password_file)
        first_contents = path.read_text(encoding="utf-8")
        user = User.objects.get(username="superadmin")
        first_pk = user.pk
        first_hash = user.password

        call_command("ensure_superadmin")

        self.assertEqual(User.objects.filter(username="superadmin").count(), 1)
        user.refresh_from_db()
        self.assertEqual(user.pk, first_pk)
        self.assertEqual(user.password, first_hash)
        self.assertEqual(path.read_text(encoding="utf-8"), first_contents)

    def test_create_user_creates_user_profile(self):
        user = User.objects.create_user(username="alice", password="AlicePass123!")
        self.assertTrue(UserProfile.objects.filter(user=user).exists())
        self.assertEqual(user.profile.user, user)

    def test_anonymous_get_home_redirects_to_login(self):
        response = Client().get(reverse("accounts:home"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts:login"), response["Location"])

    def test_anonymous_get_register_administrator_redirects_to_login(self):
        response = Client().get(reverse("accounts:register_administrator"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts:login"), response["Location"])

    def test_anonymous_post_register_administrator_does_not_create_user(self):
        before = User.objects.count()
        response = Client().post(
            reverse("accounts:register_administrator"),
            {
                "username": "sneaky",
                "password1": "AdminPass123!",
                "password2": "AdminPass123!",
            },
        )
        self.assertIn(response.status_code, (302, 403))
        if response.status_code == 302:
            self.assertIn(reverse("accounts:login"), response["Location"])
        self.assertFalse(User.objects.filter(username="sneaky").exists())
        self.assertEqual(User.objects.count(), before)

    def test_superadmin_get_register_administrator_returns_form(self):
        client = self._client_as_unlocked_superadmin()
        response = client.get(reverse("accounts:register_administrator"))
        self.assertEqual(response.status_code, 200)
        self.assertIn("form", response.context)
        self.assertIsInstance(response.context["form"], AdministratorCreationForm)
        self.assertContains(response, 'name="username"')
        self.assertContains(response, 'name="password1"')
        self.assertContains(response, 'name="password2"')

    def test_login_post_password_change_gate_blocks_home(self):
        password = self._generated_superadmin_password()
        client = Client()
        login_response = self._login_via_post(client, "superadmin", password)
        self.assertEqual(login_response.status_code, 302)
        self.assertIn("_auth_user_id", client.session)

        blocked = client.get(reverse("accounts:home"))
        self.assertEqual(blocked.status_code, 302)
        self.assertIn(reverse("accounts:password_change_required"), blocked["Location"])

        user = User.objects.get(username="superadmin")
        self.assertTrue(user.profile.must_change_password)

    def test_wrong_password_on_login_does_not_authenticate(self):
        self._generated_superadmin_password()
        client = Client()
        response = self._login_via_post(client, "superadmin", "WrongPass123!")
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("_auth_user_id", client.session)

    def test_logout_allowed_while_must_change_password(self):
        password = self._generated_superadmin_password()
        client = Client()
        self._login_via_post(client, "superadmin", password)
        self.assertIn("_auth_user_id", client.session)

        logged_out = client.get(reverse("accounts:logout"))
        self.assertEqual(logged_out.status_code, 302)
        self.assertIn(reverse("accounts:login"), logged_out["Location"])
        self.assertNotIn("_auth_user_id", client.session)

        home = client.get(reverse("accounts:home"))
        self.assertEqual(home.status_code, 302)
        self.assertIn(reverse("accounts:login"), home["Location"])

        self._login_via_post(client, "superadmin", password)
        self.assertIn("_auth_user_id", client.session)
        posted_logout = client.post(reverse("accounts:logout"))
        self.assertEqual(posted_logout.status_code, 302)
        self.assertIn(reverse("accounts:login"), posted_logout["Location"])
        self.assertNotIn("_auth_user_id", client.session)

        home_again = client.get(reverse("accounts:home"))
        self.assertEqual(home_again.status_code, 302)
        self.assertIn(reverse("accounts:login"), home_again["Location"])

    def test_password_change_keeps_session_logged_in(self):
        password = self._generated_superadmin_password()
        client = Client()
        self._login_via_post(client, "superadmin", password)
        change = self._complete_required_password_change(client, password)
        self.assertEqual(change.status_code, 302)
        self.assertIn("_auth_user_id", client.session)

        allowed = client.get(reverse("accounts:home"))
        self.assertEqual(allowed.status_code, 200)

    def test_wrong_old_password_does_not_clear_must_change_password(self):
        password = self._generated_superadmin_password()
        client = Client()
        self._login_via_post(client, "superadmin", password)
        response = client.post(
            reverse("accounts:password_change_required"),
            {
                "old_password": "NotTheOldPass123!",
                "new_password1": "ChangedPass123!",
                "new_password2": "ChangedPass123!",
            },
        )
        self.assertEqual(response.status_code, 200)
        user = User.objects.get(username="superadmin")
        user.profile.refresh_from_db()
        self.assertTrue(user.profile.must_change_password)

        blocked = client.get(reverse("accounts:home"))
        self.assertEqual(blocked.status_code, 302)
        self.assertIn(reverse("accounts:password_change_required"), blocked["Location"])

    def test_mismatched_new_passwords_does_not_clear_must_change_password(self):
        password = self._generated_superadmin_password()
        client = Client()
        self._login_via_post(client, "superadmin", password)
        response = client.post(
            reverse("accounts:password_change_required"),
            {
                "old_password": password,
                "new_password1": "ChangedPass123!",
                "new_password2": "DifferentPass123!",
            },
        )
        self.assertEqual(response.status_code, 200)
        user = User.objects.get(username="superadmin")
        user.profile.refresh_from_db()
        self.assertTrue(user.profile.must_change_password)

        blocked = client.get(reverse("accounts:home"))
        self.assertEqual(blocked.status_code, 302)
        self.assertIn(reverse("accounts:password_change_required"), blocked["Location"])

    def test_password_change_required_redirects_when_flag_false(self):
        client = self._client_as_unlocked_superadmin()
        response = client.get(reverse("accounts:password_change_required"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts:home"), response["Location"])


class AdministratorCreationFormTests(TestCase):
    def test_mismatched_passwords_is_invalid(self):
        form = AdministratorCreationForm(
            data={
                "username": "admin1",
                "password1": "AdminPass123!",
                "password2": "DifferentPass123!",
            }
        )
        self.assertFalse(form.is_valid())

    def test_duplicate_username_is_invalid(self):
        User.objects.create_user(username="admin1", password="AdminPass123!")
        form = AdministratorCreationForm(
            data={
                "username": "admin1",
                "password1": "AdminPass123!",
                "password2": "AdminPass123!",
            }
        )
        self.assertFalse(form.is_valid())

    def test_successful_save_sets_administrator_flags(self):
        form = AdministratorCreationForm(
            data={
                "username": "admin1",
                "password1": "AdminPass123!",
                "password2": "AdminPass123!",
            }
        )
        self.assertTrue(form.is_valid())
        user = form.save()
        self.assertTrue(user.is_staff)
        self.assertFalse(user.is_superuser)
        self.assertFalse(user.profile.must_change_password)
        self.assertTrue(user.check_password("AdminPass123!"))
