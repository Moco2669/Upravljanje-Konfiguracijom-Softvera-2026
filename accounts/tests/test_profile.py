from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import NoReverseMatch, reverse

User = get_user_model()

SHARED_STYLESHEET = "/static/css/app.css"
LAYOUT_MARKERS = ("site-header", 'data-ui="core"')


class UserProfileTests(TestCase):
    def _ordinary_user(self, username="alice", password="AlicePass123!", **kwargs):
        defaults = {
            "email": f"{username}@example.com",
            "first_name": username.capitalize(),
            "last_name": "Example",
        }
        defaults.update(kwargs)
        return User.objects.create_user(username=username, password=password, **defaults)

    def _logged_in_client(self, username, password):
        client = Client()
        self.assertTrue(client.login(username=username, password=password))
        return client

    def test_signed_in_user_can_view_own_profile(self):
        self._ordinary_user()
        client = self._logged_in_client("alice", "AlicePass123!")

        response = client.get(reverse("accounts:profile"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "alice")

    def test_signed_in_user_sees_profile_fields(self):
        self._ordinary_user(
            email="alice@example.com",
            first_name="Alice",
            last_name="Example",
        )
        client = self._logged_in_client("alice", "AlicePass123!")

        response = client.get(reverse("accounts:profile"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "alice")
        self.assertContains(response, "alice@example.com")
        self.assertContains(response, "Alice")
        self.assertContains(response, "Example")

    def test_administrator_can_view_own_profile(self):
        admin = self._ordinary_user(
            username="staffadmin",
            password="StaffPass123!",
            email="staffadmin@example.com",
            first_name="Staff",
            last_name="Admin",
        )
        admin.is_staff = True
        admin.is_superuser = False
        admin.save(update_fields=["is_staff", "is_superuser"])
        client = self._logged_in_client("staffadmin", "StaffPass123!")

        response = client.get(reverse("accounts:profile"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "staffadmin")
        self.assertContains(response, "staffadmin@example.com")
        self.assertContains(response, "Staff")
        self.assertContains(response, "Admin")

    def test_superadmin_can_view_own_profile_after_password_gate(self):
        superadmin = User.objects.create_superuser(
            username="superadmin",
            email="superadmin@localhost",
            password="ChangedPass123!",
            first_name="Super",
            last_name="Admin",
        )
        superadmin.profile.must_change_password = False
        superadmin.profile.save(update_fields=["must_change_password"])
        client = self._logged_in_client("superadmin", "ChangedPass123!")

        response = client.get(reverse("accounts:profile"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "superadmin")
        self.assertContains(response, "superadmin@localhost")
        self.assertContains(response, "Super")
        self.assertContains(response, "Admin")

    def test_anonymous_get_profile_redirects_to_login(self):
        response = Client().get(reverse("accounts:profile"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts:login"), response["Location"])

    def test_anonymous_get_profile_edit_redirects_to_login(self):
        response = Client().get(reverse("accounts:profile_edit"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts:login"), response["Location"])

    def test_profile_page_uses_shared_layout(self):
        self._ordinary_user()
        client = self._logged_in_client("alice", "AlicePass123!")

        response = client.get(reverse("accounts:profile"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, SHARED_STYLESHEET)
        self.assertContains(response, 'rel="stylesheet"')
        for marker in LAYOUT_MARKERS:
            self.assertContains(response, marker)

    def test_signed_in_header_links_to_profile(self):
        self._ordinary_user()
        client = self._logged_in_client("alice", "AlicePass123!")

        response = client.get(reverse("accounts:home"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, reverse("accounts:profile"))
        self.assertContains(response, "Profile")

    def test_signed_in_user_can_open_edit_form(self):
        self._ordinary_user()
        client = self._logged_in_client("alice", "AlicePass123!")

        response = client.get(reverse("accounts:profile_edit"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, SHARED_STYLESHEET)
        for marker in LAYOUT_MARKERS:
            self.assertContains(response, marker)
        self.assertContains(response, "alice")
        self.assertContains(response, 'name="email"')
        self.assertContains(response, 'name="first_name"')
        self.assertContains(response, 'name="last_name"')
        self.assertContains(response, "csrfmiddlewaretoken")
        self.assertNotContains(response, 'name="username"')
        self.assertNotContains(response, 'name="must_change_password"')
        self.assertNotContains(response, 'name="is_staff"')
        self.assertNotContains(response, 'name="is_superuser"')
        self.assertNotContains(response, 'name="password"')

    def test_signed_in_user_can_edit_profile_fields(self):
        user = self._ordinary_user()
        client = self._logged_in_client("alice", "AlicePass123!")

        response = client.post(
            reverse("accounts:profile_edit"),
            {
                "email": "alice.updated@example.com",
                "first_name": "Alicia",
                "last_name": "Updated",
            },
        )
        self.assertEqual(response.status_code, 302)

        user.refresh_from_db()
        self.assertEqual(user.email, "alice.updated@example.com")
        self.assertEqual(user.first_name, "Alicia")
        self.assertEqual(user.last_name, "Updated")
        self.assertEqual(user.username, "alice")

        profile = client.get(reverse("accounts:profile"))
        self.assertEqual(profile.status_code, 200)
        self.assertContains(profile, "alice")
        self.assertContains(profile, "alice.updated@example.com")
        self.assertContains(profile, "Alicia")
        self.assertContains(profile, "Updated")

    def test_username_stays_unchanged_when_post_includes_username(self):
        user = self._ordinary_user()
        client = self._logged_in_client("alice", "AlicePass123!")

        response = client.post(
            reverse("accounts:profile_edit"),
            {
                "username": "hijacked",
                "email": "alice@example.com",
                "first_name": "Alice",
                "last_name": "Example",
            },
        )
        self.assertEqual(response.status_code, 302)

        user.refresh_from_db()
        self.assertEqual(user.username, "alice")
        self.assertFalse(User.objects.filter(username="hijacked").exists())

    def test_extra_post_flags_do_not_change_privileged_fields(self):
        user = self._ordinary_user()
        client = self._logged_in_client("alice", "AlicePass123!")

        response = client.post(
            reverse("accounts:profile_edit"),
            {
                "email": "alice@example.com",
                "first_name": "Alice",
                "last_name": "Example",
                "is_staff": "on",
                "is_superuser": "on",
                "must_change_password": "on",
            },
        )
        self.assertEqual(response.status_code, 302)

        user.refresh_from_db()
        user.profile.refresh_from_db()
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)
        self.assertFalse(user.profile.must_change_password)

    def test_invalid_email_is_rejected_and_old_values_stay(self):
        user = self._ordinary_user(
            email="alice@example.com",
            first_name="Alice",
            last_name="Example",
        )
        client = self._logged_in_client("alice", "AlicePass123!")

        response = client.post(
            reverse("accounts:profile_edit"),
            {
                "email": "not-an-email",
                "first_name": "Changed",
                "last_name": "Name",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("form", response.context)
        self.assertFalse(response.context["form"].is_valid())

        user.refresh_from_db()
        self.assertEqual(user.email, "alice@example.com")
        self.assertEqual(user.first_name, "Alice")
        self.assertEqual(user.last_name, "Example")
        self.assertEqual(user.username, "alice")

    def test_profile_urls_do_not_target_another_user(self):
        self._ordinary_user()
        self._ordinary_user(username="bob", password="BobPass123!")
        client = self._logged_in_client("alice", "AlicePass123!")

        with self.assertRaises(NoReverseMatch):
            reverse("accounts:profile", args=["bob"])
        with self.assertRaises(NoReverseMatch):
            reverse("accounts:profile_edit", args=["bob"])

        missing_view = client.get("/profile/bob/")
        self.assertEqual(missing_view.status_code, 404)
        missing_edit = client.get("/profile/bob/edit/")
        self.assertEqual(missing_edit.status_code, 404)

        own = client.get(reverse("accounts:profile"))
        self.assertEqual(own.status_code, 200)
        self.assertContains(own, "alice")
        self.assertNotContains(own, "bob@example.com")

    def test_user_a_post_updates_only_user_a(self):
        user_a = self._ordinary_user(
            username="alice",
            password="AlicePass123!",
            email="alice@example.com",
            first_name="Alice",
            last_name="Example",
        )
        user_b = self._ordinary_user(
            username="bob",
            password="BobPass123!",
            email="bob@example.com",
            first_name="Bob",
            last_name="Builder",
        )
        client = self._logged_in_client("alice", "AlicePass123!")

        response = client.post(
            reverse("accounts:profile_edit"),
            {
                "email": "alice.changed@example.com",
                "first_name": "Alicia",
                "last_name": "Changed",
            },
        )
        self.assertEqual(response.status_code, 302)

        user_a.refresh_from_db()
        user_b.refresh_from_db()
        self.assertEqual(user_a.email, "alice.changed@example.com")
        self.assertEqual(user_a.first_name, "Alicia")
        self.assertEqual(user_a.last_name, "Changed")
        self.assertEqual(user_b.email, "bob@example.com")
        self.assertEqual(user_b.first_name, "Bob")
        self.assertEqual(user_b.last_name, "Builder")
        self.assertEqual(user_b.username, "bob")

    def test_must_change_password_user_cannot_open_profile(self):
        user = self._ordinary_user()
        user.profile.must_change_password = True
        user.profile.save(update_fields=["must_change_password"])
        client = self._logged_in_client("alice", "AlicePass123!")

        response = client.get(reverse("accounts:profile"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(
            reverse("accounts:password_change_required"),
            response["Location"],
        )

        edit = client.get(reverse("accounts:profile_edit"))
        self.assertEqual(edit.status_code, 302)
        self.assertIn(
            reverse("accounts:password_change_required"),
            edit["Location"],
        )
