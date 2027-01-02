from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from repositories.forms import RepositorySettingsForm
from repositories.models import Repository

User = get_user_model()


class RepositorySettingsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(username="alice")
        cls.other = User.objects.create_user(username="bob")
        cls.repository = Repository.objects.create(
            owner=cls.user, name="my-image", description="Original description."
        )

    def setUp(self):
        self.client.force_login(self.user)
        self.url = reverse("repositories:edit", args=[self.repository.pk])
        self.details_url = reverse("repositories:details", args=[self.repository.pk])
        self.data = {
            "description": "Updated description.",
            "visibility": Repository.Visibility.PUBLIC,
        }

    def test_owner_sees_current_settings_and_only_editable_fields(self):
        for visibility in Repository.Visibility.values:
            with self.subTest(visibility=visibility):
                Repository.objects.filter(pk=self.repository.pk).update(visibility=visibility)
                response = self.client.get(self.url)
                self.assertEqual(response.status_code, 200)
                self.assertTemplateUsed(response, "repositories/edit.html")
                self.assertContains(response, "/static/css/app.css")
                self.assertContains(response, "csrfmiddlewaretoken")
                self.assertContains(response, "alice/my-image")
                self.assertContains(response, "Original description.")
                self.assertContains(response, self.details_url)
                form = response.context["form"]
                self.assertIsInstance(form, RepositorySettingsForm)
                self.assertEqual(tuple(form.fields), ("description", "visibility"))
                self.assertEqual(form["visibility"].value(), visibility)

    def test_owner_can_update_description_and_visibility_in_both_directions(self):
        for visibility in Repository.Visibility.values:
            with self.subTest(visibility=visibility):
                response = self.client.post(
                    self.url, {**self.data, "visibility": visibility}, follow=True
                )
                self.assertRedirects(response, self.details_url)
                self.repository.refresh_from_db()
                self.assertEqual(self.repository.description, self.data["description"])
                self.assertEqual(self.repository.visibility, visibility)
                self.assertContains(response, 'Repository &quot;alice/my-image&quot; updated.')
                self.assertContains(response, 'class="success-message"')
                self.assertContains(response, self.data["description"])
                self.assertContains(response, f"<strong>Visibility:</strong> {visibility.title()}", html=True)

    def test_extra_post_fields_cannot_change_name_or_owner(self):
        response = self.client.post(
            self.url, {**self.data, "name": "renamed", "owner": self.other.pk}
        )
        self.assertRedirects(response, self.details_url)
        self.repository.refresh_from_db()
        self.assertEqual(self.repository.name, "my-image")
        self.assertEqual(self.repository.owner, self.user)

    def test_invalid_settings_do_not_save_any_changes(self):
        for invalid in (
            {"description": "a" * 256},
            {"visibility": "invalid"},
            {"visibility": ""},
        ):
            with self.subTest(invalid=invalid):
                response = self.client.post(self.url, {**self.data, **invalid})
                self.assertEqual(response.status_code, 200)
                self.assertFalse(response.context["form"].is_valid())
                self.repository.refresh_from_db()
                self.assertEqual(self.repository.description, "Original description.")
                self.assertEqual(self.repository.visibility, Repository.Visibility.PRIVATE)

    def test_owner_can_clear_description(self):
        response = self.client.post(self.url, {**self.data, "description": ""})
        self.assertRedirects(response, self.details_url)
        self.repository.refresh_from_db()
        self.assertEqual(self.repository.description, "")

    def test_other_users_cannot_open_or_submit_settings(self):
        self.client.force_login(self.other)
        for visibility in Repository.Visibility.values:
            with self.subTest(visibility=visibility):
                Repository.objects.filter(pk=self.repository.pk).update(visibility=visibility)
                self.assertEqual(self.client.get(self.url).status_code, 404)
                self.assertEqual(self.client.post(self.url, self.data).status_code, 404)
                self.repository.refresh_from_db()
                self.assertEqual(self.repository.description, "Original description.")
                self.assertEqual(self.repository.visibility, visibility)

    def test_anonymous_users_are_redirected_without_changing_repository(self):
        client = Client()
        for method in (client.get, client.post):
            response = method(self.url, self.data)
            self.assertEqual(response.status_code, 302)
            self.assertIn(reverse("accounts:login"), response["Location"])
        self.repository.refresh_from_db()
        self.assertEqual(self.repository.description, "Original description.")

    def test_administrators_cannot_edit_ordinary_repositories(self):
        for flags in (
            {"is_staff": True},
            {"is_staff": True, "is_superuser": True},
        ):
            with self.subTest(flags=flags):
                User.objects.filter(pk=self.user.pk).update(**flags)
                self.assertEqual(self.client.get(self.url).status_code, 403)
                self.assertEqual(self.client.post(self.url, self.data).status_code, 403)
        self.repository.refresh_from_db()
        self.assertEqual(self.repository.description, "Original description.")

    def test_nonexistent_repository_returns_404(self):
        url = reverse("repositories:edit", args=[self.repository.pk + 1])
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.post(url, self.data).status_code, 404)

    def test_required_password_change_still_blocks_editing(self):
        self.user.profile.must_change_password = True
        self.user.profile.save(update_fields=["must_change_password"])
        response = self.client.post(self.url, self.data)
        self.assertRedirects(response, reverse("accounts:password_change_required"))
        self.repository.refresh_from_db()
        self.assertEqual(self.repository.description, "Original description.")

    def test_post_requires_csrf_token(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.user)
        self.assertEqual(client.post(self.url, self.data).status_code, 403)
        self.repository.refresh_from_db()
        self.assertEqual(self.repository.description, "Original description.")

    def test_unsupported_methods_do_not_change_repository(self):
        self.assertEqual(self.client.put(self.url).status_code, 405)
        self.assertEqual(self.client.delete(self.url).status_code, 405)
        self.assertTrue(Repository.objects.filter(pk=self.repository.pk).exists())

    def test_details_link_to_edit_page(self):
        self.assertContains(self.client.get(self.details_url), f'href="{self.url}"')
