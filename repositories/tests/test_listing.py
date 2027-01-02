from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from repositories.models import Repository

User = get_user_model()


class RepositoryListTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(username="alice")
        cls.other = User.objects.create_user(username="bob")

    def setUp(self):
        self.client.force_login(self.user)
        self.url = reverse("repositories:list")

    def test_owner_sees_public_and_private_repositories_sorted_by_name(self):
        private = Repository.objects.create(
            owner=self.user,
            name="zebra",
            description="Private project.",
            visibility=Repository.Visibility.PRIVATE,
        )
        public = Repository.objects.create(
            owner=self.user,
            name="alpha",
            description="Public project.",
            visibility=Repository.Visibility.PUBLIC,
        )
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(response.context["repositories"]), [public, private])
        self.assertContains(response, "alice/alpha")
        self.assertContains(response, "alice/zebra")
        self.assertContains(response, "Public project.")
        self.assertContains(response, "Private project.")
        self.assertContains(response, "Public")
        self.assertContains(response, "Private")

    def test_other_users_repositories_are_not_listed_even_with_owner_parameter(self):
        for visibility in Repository.Visibility.values:
            Repository.objects.create(
                owner=self.other,
                name=visibility,
                description="Someone else's description.",
                visibility=visibility,
            )
        response = self.client.get(self.url, {"owner": self.other.pk})
        self.assertEqual(list(response.context["repositories"]), [])
        self.assertNotContains(response, "bob/")
        self.assertNotContains(response, "Someone else's description.")

    def test_empty_list_uses_shared_layout_and_links_to_creation(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "repositories/list.html")
        self.assertContains(response, "/static/css/app.css")
        self.assertContains(response, "You have no repositories yet.")
        self.assertContains(response, reverse("repositories:create"))

    def test_missing_description_has_a_fallback(self):
        Repository.objects.create(owner=self.user, name="my-image")
        response = self.client.get(self.url)
        self.assertContains(response, "No description.")

    def test_repository_description_is_escaped(self):
        Repository.objects.create(
            owner=self.user,
            name="my-image",
            description='<script>alert("test")</script>',
        )
        response = self.client.get(self.url)
        self.assertNotContains(response, "<script>")
        self.assertContains(response, "&lt;script&gt;")

    def test_anonymous_user_is_redirected_to_login(self):
        response = Client().get(self.url)
        self.assertRedirects(response, reverse("accounts:login") + "?next=" + self.url)

    def test_administrators_cannot_open_ordinary_repository_list(self):
        for flags in (
            {"is_staff": True},
            {"is_staff": True, "is_superuser": True},
        ):
            with self.subTest(flags=flags):
                User.objects.filter(pk=self.user.pk).update(**flags)
                self.assertEqual(self.client.get(self.url).status_code, 403)

    def test_required_password_change_still_blocks_list(self):
        self.user.profile.must_change_password = True
        self.user.profile.save(update_fields=["must_change_password"])
        response = self.client.get(self.url)
        self.assertRedirects(response, reverse("accounts:password_change_required"))

    def test_post_is_not_allowed_and_creates_nothing(self):
        response = self.client.post(self.url, {"name": "unexpected"})
        self.assertEqual(response.status_code, 405)
        self.assertFalse(Repository.objects.exists())

    def test_navigation_and_create_page_link_to_list(self):
        for url in (reverse("accounts:home"), reverse("repositories:create")):
            with self.subTest(url=url):
                self.assertContains(self.client.get(url), f'href="{self.url}"')
        self.assertNotContains(
            Client().get(reverse("accounts:login")), f'href="{self.url}"'
        )
