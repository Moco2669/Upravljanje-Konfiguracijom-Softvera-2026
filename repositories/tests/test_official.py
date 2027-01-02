from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import Client, TestCase
from django.urls import reverse

from repositories.models import Repository

User = get_user_model()


class OfficialRepositoryTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_user(username="admin", is_staff=True)
        cls.other_admin = User.objects.create_user(username="other-admin", is_staff=True)
        cls.superadmin = User.objects.create_superuser(username="superadmin")
        cls.user = User.objects.create_user(username="alice")
        cls.repository = Repository.objects.create(
            owner=cls.admin, name="official-image", description="Original description.",
            is_official=True, visibility="public",
        )
        cls.ordinary = Repository.objects.create(
            owner=cls.user, name="ordinary-image", visibility="public"
        )

    def setUp(self):
        self.client.force_login(self.other_admin)
        self.list_url = reverse("repositories:official_list")
        self.create_url = reverse("repositories:official_create")
        self.details_url = reverse("repositories:official_details", args=[self.repository.pk])
        self.edit_url = reverse("repositories:official_edit", args=[self.repository.pk])
        self.delete_url = reverse("repositories:official_delete", args=[self.repository.pk])

    def test_any_admin_can_list_and_view_all_official_repositories(self):
        private = Repository.objects.create(
            owner=self.superadmin, name="private-official", is_official=True
        )
        for admin in (self.admin, self.other_admin, self.superadmin):
            with self.subTest(admin=admin.username):
                self.client.force_login(admin)
                response = self.client.get(self.list_url)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(list(response.context["repositories"]), [self.repository, private])
                self.assertContains(response, f'href="{self.details_url}"')
                self.assertContains(response, self.create_url)
                self.assertNotContains(response, "ordinary-image")
                for repository in (self.repository, private):
                    url = reverse("repositories:official_details", args=[repository.pk])
                    details = self.client.get(url)
                    self.assertContains(details, f"<h1>{repository.name}</h1>", html=True)
                    self.assertContains(details, "Docker Official Image")
                    self.assertContains(details, repository.get_visibility_display())
                    self.assertContains(details, "/static/css/app.css")

    def test_staff_and_superadmin_can_create_public_and_private_official_repositories(self):
        for admin in (self.other_admin, self.superadmin):
            self.client.force_login(admin)
            for visibility in Repository.Visibility.values:
                with self.subTest(admin=admin.username, visibility=visibility):
                    name = f"{admin.username}-{visibility}"
                    response = self.client.post(self.create_url, {
                        "name": name, "description": "New official image.",
                        "visibility": visibility, "owner": self.user.pk, "is_official": "",
                    }, follow=True)
                    repository = Repository.objects.get(name=name, is_official=True)
                    url = reverse("repositories:official_details", args=[repository.pk])
                    self.assertRedirects(response, url)
                    self.assertEqual(repository.owner, admin)
                    self.assertEqual(str(repository), name)
                    self.assertEqual(repository.visibility, visibility)
                    self.assertContains(response, f"<h1>{name}</h1>", html=True)
                    self.assertContains(response, "New official image.")
                    self.assertContains(response, "Docker Official Image")
                    self.assertContains(response, "created.")

    def test_official_names_are_unique_across_administrators(self):
        response = self.client.post(self.create_url, {
            "name": self.repository.name, "description": "Duplicate", "visibility": "public",
        })
        self.assertEqual(response.status_code, 200)
        self.assertIn("name", response.context["form"].errors)
        self.assertEqual(Repository.objects.filter(is_official=True).count(), 1)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Repository.objects.create(
                    owner=self.other_admin, name=self.repository.name, is_official=True
                )

    def test_official_and_prefixed_names_have_separate_namespaces(self):
        self.client.force_login(self.admin)
        Repository.objects.create(owner=self.admin, name="shared")
        response = self.client.post(self.create_url, {
            "name": "shared", "description": "", "visibility": "public",
        })
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Repository.objects.filter(owner=self.admin, name="shared").count(), 2)
        self.client.force_login(self.user)
        response = self.client.post(reverse("repositories:create"), {
            "name": self.repository.name, "description": "", "visibility": "public",
            "is_official": "on",
        })
        self.assertEqual(response.status_code, 302)
        repository = Repository.objects.get(owner=self.user, name=self.repository.name)
        self.assertFalse(repository.is_official)
        self.assertEqual(str(repository), "alice/official-image")

    def test_invalid_creation_keeps_form_values_and_saves_nothing(self):
        before = Repository.objects.count()
        for invalid in ({"name": "bad/name"}, {"visibility": "invalid"}, {"description": "x" * 256}):
            response = self.client.post(self.create_url, {
                "name": "new-image", "description": "Keep this text", "visibility": "private", **invalid,
            })
            self.assertEqual(response.status_code, 200)
            self.assertFalse(response.context["form"].is_valid())
            self.assertEqual(Repository.objects.count(), before)

    def test_edit_form_loads_public_and_private_settings(self):
        for visibility in Repository.Visibility.values:
            Repository.objects.filter(pk=self.repository.pk).update(visibility=visibility)
            response = self.client.get(self.edit_url)
            self.assertEqual(response.status_code, 200)
            form = response.context["form"]
            self.assertEqual(tuple(form.fields), ("description", "visibility"))
            self.assertEqual(form["visibility"].value(), visibility)
            self.assertEqual(form["description"].value(), "Original description.")
            self.assertContains(response, f'<option value="{visibility}" selected>{visibility.title()}</option>', html=True)
            self.assertContains(response, self.details_url)

    def test_another_admin_can_edit_and_details_show_saved_values(self):
        for visibility in Repository.Visibility.values:
            response = self.client.post(self.edit_url, {
                "description": f"Updated {visibility}.", "visibility": visibility,
                "name": "renamed", "owner": self.user.pk, "is_official": "",
            }, follow=True)
            self.assertRedirects(response, self.details_url)
            self.repository.refresh_from_db()
            self.assertEqual(self.repository.name, "official-image")
            self.assertEqual(self.repository.owner, self.admin)
            self.assertTrue(self.repository.is_official)
            self.assertEqual(self.repository.visibility, visibility)
            self.assertEqual(self.repository.description, f"Updated {visibility}.")
            self.assertContains(response, f"Updated {visibility}.")
            self.assertContains(response, f"<strong>Visibility:</strong> {visibility.title()}", html=True)
            self.assertContains(response, "updated.")
            self.assertContains(response, self.edit_url)
            self.assertContains(response, self.delete_url)

    def test_invalid_edit_does_not_save_partial_changes(self):
        response = self.client.post(self.edit_url, {"description": "Changed", "visibility": "invalid"})
        self.assertEqual(response.status_code, 200)
        self.repository.refresh_from_db()
        self.assertEqual(self.repository.description, "Original description.")
        self.assertEqual(self.repository.visibility, "public")

    def test_superadmin_can_edit_and_delete_another_admins_official_repository(self):
        self.client.force_login(self.superadmin)
        response = self.client.post(self.edit_url, {
            "description": "Superadmin update.", "visibility": "private",
        }, follow=True)
        self.assertContains(response, "Superadmin update.")
        self.assertContains(response, "<strong>Visibility:</strong> Private", html=True)
        response = self.client.post(self.delete_url)
        self.assertRedirects(response, self.list_url)
        self.assertFalse(Repository.objects.filter(pk=self.repository.pk).exists())

    def test_delete_get_only_confirms_and_post_deletes(self):
        response = self.client.get(self.delete_url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "csrfmiddlewaretoken")
        self.assertContains(response, self.details_url)
        self.assertContains(response, "cannot be undone")
        self.assertTrue(Repository.objects.filter(pk=self.repository.pk).exists())
        response = self.client.post(self.delete_url, follow=True)
        self.assertRedirects(response, self.list_url)
        self.assertContains(response, 'Repository &quot;official-image&quot; deleted.')
        self.assertContains(response, "There are no official repositories yet.")
        self.assertFalse(Repository.objects.filter(pk=self.repository.pk).exists())
        self.assertTrue(Repository.objects.filter(pk=self.ordinary.pk).exists())
        self.assertEqual(self.client.get(self.details_url).status_code, 404)
        self.assertEqual(self.client.post(self.delete_url).status_code, 404)

    def test_anonymous_and_ordinary_users_cannot_access_management(self):
        urls = (self.list_url, self.create_url, self.details_url, self.edit_url, self.delete_url)
        for user in (None, self.user):
            client = Client()
            if user:
                client.force_login(user)
            for url in urls:
                methods = (client.get,) if url in (self.list_url, self.details_url) else (client.get, client.post)
                for method in methods:
                    response = method(url)
                    self.assertEqual(response.status_code, 403 if user else 302)
                    if not user:
                        self.assertIn(reverse("accounts:login"), response["Location"])
        self.assertTrue(Repository.objects.filter(pk=self.repository.pk).exists())

    def test_official_management_rejects_ordinary_and_missing_ids(self):
        for pk in (self.ordinary.pk, self.ordinary.pk + 100):
            for name in ("official_details", "official_edit", "official_delete"):
                url = reverse(f"repositories:{name}", args=[pk])
                self.assertEqual(self.client.get(url).status_code, 404)
                if name != "official_details":
                    self.assertEqual(self.client.post(url).status_code, 404)
        self.assertTrue(Repository.objects.filter(pk=self.ordinary.pk).exists())

    def test_ordinary_owner_cannot_manage_official_via_owner_routes(self):
        Repository.objects.filter(pk=self.repository.pk).update(owner=self.user)
        self.client.force_login(self.user)
        for name in ("details", "edit"):
            url = reverse(f"repositories:{name}", args=[self.repository.pk])
            self.assertEqual(self.client.get(url).status_code, 404)
        self.assertNotContains(self.client.get(reverse("repositories:list")), self.repository.name)

    def test_management_methods_are_restricted(self):
        for url in (self.list_url, self.details_url):
            self.assertEqual(self.client.post(url).status_code, 405)
        for url in (self.create_url, self.edit_url, self.delete_url):
            self.assertEqual(self.client.put(url).status_code, 405)
            self.assertEqual(self.client.delete(url).status_code, 405)
        self.assertTrue(Repository.objects.filter(pk=self.repository.pk).exists())

    def test_mutating_posts_require_csrf_token(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.admin)
        for url in (self.create_url, self.edit_url, self.delete_url):
            self.assertEqual(client.post(url).status_code, 403)
        self.assertTrue(Repository.objects.filter(pk=self.repository.pk).exists())

    def test_password_change_gate_still_blocks_administrators(self):
        self.other_admin.profile.must_change_password = True
        self.other_admin.profile.save(update_fields=["must_change_password"])
        response = self.client.post(self.delete_url)
        self.assertRedirects(response, reverse("accounts:password_change_required"))
        self.assertTrue(Repository.objects.filter(pk=self.repository.pk).exists())

    def test_public_official_repository_is_discoverable_and_private_one_is_not(self):
        response = Client().get(reverse("repositories:explore"), {"badge": "official"})
        self.assertContains(response, ">official-image</a>")
        self.assertNotContains(response, "admin/official-image")
        public_url = reverse("repositories:public_details", args=[self.repository.pk])
        self.assertContains(Client().get(public_url), "Docker Official Image")
        Repository.objects.filter(pk=self.repository.pk).update(visibility="private")
        response = Client().get(reverse("repositories:explore"), {"badge": "official"})
        self.assertContains(response, "0 public repositories.")
        self.assertEqual(Client().get(public_url).status_code, 404)

    def test_navigation_only_shows_management_to_administrators(self):
        self.assertContains(self.client.get(reverse("accounts:home")), self.list_url)
        self.client.force_login(self.user)
        self.assertNotContains(self.client.get(reverse("accounts:home")), self.list_url)
        self.assertNotContains(Client().get(reverse("accounts:login")), self.list_url)
