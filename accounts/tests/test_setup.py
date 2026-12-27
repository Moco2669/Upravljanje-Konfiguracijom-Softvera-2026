from pathlib import Path
from tempfile import TemporaryDirectory

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import Client, TestCase, override_settings
from django.urls import reverse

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
