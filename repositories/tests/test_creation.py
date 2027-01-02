from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import Client, TestCase
from django.urls import reverse

from repositories.forms import RepositoryForm
from repositories.models import Repository

User = get_user_model()


class RepositoryCreationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(username="alice", password="AlicePass123!")
        cls.other = User.objects.create_user(username="bob", password="BobPass123!")

    def setUp(self):
        self.client.force_login(self.user)
        self.url = reverse("repositories:create")
        self.data = {
            "name": "my-image",
            "description": "A short description.",
            "visibility": Repository.Visibility.PRIVATE,
        }

    def test_ordinary_user_can_open_form_with_shared_layout(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "repositories/create.html")
        self.assertContains(response, "/static/css/app.css")
        self.assertContains(response, "csrfmiddlewaretoken")
        self.assertContains(response, "alice/my-image")
        self.assertIsInstance(response.context["form"], RepositoryForm)

    def test_ordinary_user_can_create_public_and_private_repositories(self):
        for visibility in Repository.Visibility.values:
            with self.subTest(visibility=visibility):
                data = {**self.data, "name": visibility, "visibility": visibility}
                response = self.client.post(self.url, data, follow=True)
                self.assertRedirects(response, self.url)
                repository = Repository.objects.get(owner=self.user, name=visibility)
                self.assertEqual(repository.description, self.data["description"])
                self.assertEqual(repository.visibility, visibility)
                self.assertEqual(str(repository), f"alice/{visibility}")
                self.assertContains(response, f'alice/{visibility}')

    def test_refresh_after_creation_does_not_create_another_repository(self):
        self.client.post(self.url, self.data)
        self.client.get(self.url)
        self.assertEqual(Repository.objects.count(), 1)

    def test_post_cannot_choose_another_owner(self):
        self.client.post(self.url, {**self.data, "owner": self.other.pk})
        self.assertEqual(Repository.objects.get().owner, self.user)

    def test_same_owner_cannot_reuse_a_name(self):
        Repository.objects.create(owner=self.user, name="my-image")
        response = self.client.post(self.url, self.data)
        self.assertEqual(response.status_code, 200)
        self.assertIn("name", response.context["form"].errors)
        self.assertEqual(Repository.objects.count(), 1)

    def test_different_owners_can_use_the_same_name(self):
        Repository.objects.create(owner=self.other, name="my-image")
        response = self.client.post(self.url, self.data)
        self.assertRedirects(response, self.url)
        self.assertEqual(Repository.objects.filter(name="my-image").count(), 2)

    def test_invalid_input_does_not_create_repository(self):
        cases = [
            {"name": ""},
            {"name": "alice/image"},
            {"name": "has spaces"},
            {"name": "Uppercase"},
            {"name": "a" * 101},
            {"description": "a" * 256},
            {"visibility": "invalid"},
            {"visibility": ""},
        ]
        for invalid in cases:
            with self.subTest(invalid=invalid):
                response = self.client.post(self.url, {**self.data, **invalid})
                self.assertEqual(response.status_code, 200)
                self.assertFalse(response.context["form"].is_valid())
                self.assertFalse(Repository.objects.exists())

    def test_description_is_optional(self):
        response = self.client.post(self.url, {**self.data, "description": ""})
        self.assertRedirects(response, self.url)
        self.assertEqual(Repository.objects.get().description, "")

    def test_anonymous_cannot_open_or_submit_form(self):
        client = Client()
        for method in (client.get, client.post):
            response = method(self.url, self.data)
            self.assertEqual(response.status_code, 302)
            self.assertIn(reverse("accounts:login"), response["Location"])
        self.assertFalse(Repository.objects.exists())

    def test_administrators_cannot_create_ordinary_repositories(self):
        for flags in (
            {"is_staff": True},
            {"is_staff": True, "is_superuser": True},
        ):
            with self.subTest(flags=flags):
                User.objects.filter(pk=self.user.pk).update(**flags)
                self.assertEqual(self.client.get(self.url).status_code, 403)
                self.assertEqual(self.client.post(self.url, self.data).status_code, 403)
                self.assertFalse(Repository.objects.exists())

    def test_required_password_change_still_blocks_creation(self):
        self.user.profile.must_change_password = True
        self.user.profile.save(update_fields=["must_change_password"])
        response = self.client.post(self.url, self.data)
        self.assertRedirects(response, reverse("accounts:password_change_required"))
        self.assertFalse(Repository.objects.exists())

    def test_only_get_and_post_are_allowed(self):
        self.assertEqual(self.client.put(self.url).status_code, 405)
        self.assertEqual(self.client.delete(self.url).status_code, 405)

    def test_post_requires_csrf_token(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.user)
        self.assertEqual(client.post(self.url, self.data).status_code, 403)
        self.assertFalse(Repository.objects.exists())

    def test_create_link_is_only_shown_to_ordinary_users(self):
        response = self.client.get(reverse("accounts:home"))
        self.assertContains(response, self.url)
        User.objects.filter(pk=self.user.pk).update(is_staff=True)
        response = self.client.get(reverse("accounts:home"))
        self.assertNotContains(response, self.url)
        response = Client().get(reverse("accounts:login"))
        self.assertNotContains(response, self.url)


class RepositoryFormTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(username="alice")

    def test_default_visibility_is_private(self):
        form = RepositoryForm(user=self.user)
        self.assertEqual(form["visibility"].value(), Repository.Visibility.PRIVATE)

    def test_owner_is_not_an_editable_field(self):
        form = RepositoryForm(user=self.user)
        self.assertEqual(tuple(form.fields), ("name", "description", "visibility"))

    def test_database_enforces_unique_owner_and_name(self):
        Repository.objects.create(owner=self.user, name="my-image")
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Repository.objects.create(owner=self.user, name="my-image")
