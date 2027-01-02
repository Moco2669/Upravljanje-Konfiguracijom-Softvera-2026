from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from repositories.models import Repository

User = get_user_model()


class RepositoryDetailsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(username="alice")
        cls.other = User.objects.create_user(username="bob")
        cls.repository = Repository.objects.create(
            owner=cls.user,
            name="my-image",
            description="My repository description.",
        )

    def setUp(self):
        self.client.force_login(self.user)
        self.url = reverse("repositories:details", args=[self.repository.pk])

    def test_owner_sees_details_of_public_and_private_repository(self):
        for visibility in Repository.Visibility.values:
            with self.subTest(visibility=visibility):
                Repository.objects.filter(pk=self.repository.pk).update(
                    visibility=visibility
                )
                response = self.client.get(self.url)
                self.assertEqual(response.status_code, 200)
                self.assertTemplateUsed(response, "repositories/details.html")
                self.assertEqual(response.context["repository"], self.repository)
                self.assertContains(response, "alice/my-image")
                self.assertContains(response, "My repository description.")
                self.assertContains(response, visibility.title())
                self.assertContains(response, "/static/css/app.css")
                self.assertContains(response, reverse("repositories:list"))

    def test_other_user_cannot_open_public_or_private_owner_details(self):
        self.client.force_login(self.other)
        for visibility in Repository.Visibility.values:
            with self.subTest(visibility=visibility):
                Repository.objects.filter(pk=self.repository.pk).update(
                    visibility=visibility
                )
                response = self.client.get(self.url, {"owner": self.user.pk})
                self.assertEqual(response.status_code, 404)
                self.assertNotContains(response, "My repository description.", status_code=404)

    def test_nonexistent_repository_returns_404(self):
        url = reverse("repositories:details", args=[self.repository.pk + 1])
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_anonymous_user_is_redirected_to_login(self):
        response = Client().get(self.url)
        self.assertRedirects(response, reverse("accounts:login") + "?next=" + self.url)

    def test_administrators_cannot_open_ordinary_owner_details(self):
        for flags in (
            {"is_staff": True},
            {"is_staff": True, "is_superuser": True},
        ):
            with self.subTest(flags=flags):
                User.objects.filter(pk=self.user.pk).update(**flags)
                self.assertEqual(self.client.get(self.url).status_code, 403)

    def test_required_password_change_still_blocks_details(self):
        self.user.profile.must_change_password = True
        self.user.profile.save(update_fields=["must_change_password"])
        response = self.client.get(self.url)
        self.assertRedirects(response, reverse("accounts:password_change_required"))

    def test_write_methods_do_not_change_or_delete_repository(self):
        for method in (self.client.post, self.client.put, self.client.delete):
            with self.subTest(method=method.__name__):
                response = method(self.url, {"description": "Changed"})
                self.assertEqual(response.status_code, 405)
                self.repository.refresh_from_db()
                self.assertEqual(self.repository.description, "My repository description.")

    def test_missing_description_has_a_fallback(self):
        Repository.objects.filter(pk=self.repository.pk).update(description="")
        self.assertContains(self.client.get(self.url), "No description.")

    def test_description_is_escaped(self):
        Repository.objects.filter(pk=self.repository.pk).update(
            description='<script>alert("test")</script>'
        )
        response = self.client.get(self.url)
        self.assertNotContains(response, "<script>")
        self.assertContains(response, "&lt;script&gt;")

    def test_list_links_to_repository_details(self):
        response = self.client.get(reverse("repositories:list"))
        self.assertContains(response, f'href="{self.url}"')
