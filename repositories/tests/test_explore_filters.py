from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from accounts.models import UserProfile
from repositories.models import Repository

User = get_user_model()


class ExploreFilterTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(username="alice")
        cls.verified = User.objects.create_user(username="verified")
        cls.sponsored = User.objects.create_user(username="sponsored")
        cls.admin = User.objects.create_user(username="admin", is_staff=True)
        cls.verified.profile.publisher_badge = UserProfile.PublisherBadge.VERIFIED
        cls.verified.profile.save(update_fields=["publisher_badge"])
        cls.sponsored.profile.publisher_badge = UserProfile.PublisherBadge.SPONSORED_OSS
        cls.sponsored.profile.save(update_fields=["publisher_badge"])
        cls.plain = Repository.objects.create(
            owner=cls.user, name="plain", visibility="public"
        )
        cls.publisher = Repository.objects.create(
            owner=cls.verified, name="redis", visibility="public"
        )
        cls.oss = Repository.objects.create(
            owner=cls.sponsored, name="redis-oss", visibility="public"
        )
        cls.official = Repository.objects.create(
            owner=cls.admin, name="redis-official", visibility="public", is_official=True
        )

    def setUp(self):
        self.url = reverse("repositories:explore")

    def test_each_badge_filters_results_count_and_selected_option(self):
        cases = [
            ("official", "Docker Official Image", self.official),
            ("verified", "Verified Publisher", self.publisher),
            ("sponsored_oss", "Sponsored OSS", self.oss),
        ]
        for value, label, repository in cases:
            with self.subTest(badge=value):
                response = self.client.get(self.url, {"badge": value})
                self.assertEqual(response.status_code, 200)
                self.assertEqual(list(response.context["repositories"]), [repository])
                self.assertContains(response, f'<option value="{value}" selected>{label}</option>', html=True)
                self.assertContains(response, f'<span class="repository-badge">{label}</span>', html=True)
                self.assertContains(response, "1 public repository.")
                self.assertContains(response, f'<a href="{self.url}">Clear</a>', html=True)

    def test_no_filter_shows_all_public_repositories(self):
        for params in ({}, {"badge": ""}):
            response = self.client.get(self.url, params)
            self.assertEqual(
                set(response.context["repositories"]),
                {self.plain, self.publisher, self.oss, self.official},
            )
            self.assertContains(response, "4 public repositories.")
            self.assertNotContains(response, ">Clear</a>")

    def test_search_and_badge_are_combined_without_changing_relevance(self):
        prefix = Repository.objects.create(
            owner=self.verified, name="redis-tools", visibility="public"
        )
        description = Repository.objects.create(
            owner=self.verified, name="aaa-cache", description="Redis image", visibility="public"
        )
        response = self.client.get(self.url, {"q": " REDIS ", "badge": "verified"})
        expected = [self.publisher, prefix, description]
        self.assertEqual(list(response.context["repositories"]), expected)
        self.assertContains(response, 'value="REDIS"')
        self.assertContains(response, "3 public repositories.")
        html = response.content.decode()
        positions = [html.index(f'>{repository}</a>') for repository in expected]
        self.assertEqual(positions, sorted(positions))
        self.assertNotContains(response, "sponsored/redis-oss")

    def test_private_repositories_are_excluded_from_every_filter(self):
        for repository, badge in (
            (self.publisher, "verified"),
            (self.oss, "sponsored_oss"),
            (self.official, "official"),
        ):
            with self.subTest(badge=badge):
                Repository.objects.filter(pk=repository.pk).update(visibility="private")
                self.client.force_login(repository.owner)
                response = self.client.get(self.url, {"badge": badge})
                self.assertEqual(list(response.context["repositories"]), [])
                self.assertContains(response, "0 public repositories.")
                self.assertNotContains(response, f'>{repository}</a>')

    def test_unknown_badge_shows_validation_error_and_no_results(self):
        response = self.client.get(self.url, {"badge": "unknown"})
        self.assertEqual(response.status_code, 200)
        self.assertIn("badge", response.context["filter_form"].errors)
        self.assertContains(response, "Select a valid choice.")
        self.assertEqual(list(response.context["repositories"]), [])
        self.assertContains(response, "0 public repositories.")

    def test_valid_filter_with_no_matching_query_has_empty_message(self):
        response = self.client.get(self.url, {"badge": "verified", "q": "missing"})
        self.assertContains(response, "No public repositories found.")
        self.assertContains(response, "0 public repositories.")
        self.assertContains(response, 'value="missing"')
        self.assertEqual(response.context["filter_form"]["badge"].value(), "verified")

    def test_publisher_badge_changes_apply_to_all_owners_repositories(self):
        another = Repository.objects.create(owner=self.user, name="another", visibility="public")
        self.user.profile.publisher_badge = UserProfile.PublisherBadge.VERIFIED
        self.user.profile.save(update_fields=["publisher_badge"])
        response = self.client.get(self.url, {"badge": "verified"})
        self.assertEqual(set(response.context["repositories"]), {self.plain, another, self.publisher})
        self.user.profile.publisher_badge = ""
        self.user.profile.save(update_fields=["publisher_badge"])
        response = self.client.get(self.url, {"badge": "verified"})
        self.assertEqual(list(response.context["repositories"]), [self.publisher])

    def test_official_badge_takes_precedence_over_owner_badge(self):
        self.admin.profile.publisher_badge = UserProfile.PublisherBadge.VERIFIED
        self.admin.profile.save(update_fields=["publisher_badge"])
        self.assertEqual(self.official.badge, "Docker Official Image")
        self.assertEqual(str(self.official), "redis-official")
        response = self.client.get(self.url, {"badge": "verified"})
        self.assertEqual(list(response.context["repositories"]), [self.publisher])

    def test_ordinary_create_and_edit_forms_cannot_assign_badges(self):
        self.client.force_login(self.user)
        response = self.client.post(reverse("repositories:create"), {
            "name": "new-image", "description": "", "visibility": "public",
            "is_official": "on", "publisher_badge": "verified",
        })
        self.assertEqual(response.status_code, 302)
        repository = Repository.objects.get(owner=self.user, name="new-image")
        self.assertFalse(repository.is_official)
        self.client.post(reverse("repositories:edit", args=[repository.pk]), {
            "description": "Changed", "visibility": "public",
            "is_official": "on", "publisher_badge": "verified",
        })
        repository.refresh_from_db()
        self.user.profile.refresh_from_db()
        self.assertFalse(repository.is_official)
        self.assertEqual(self.user.profile.publisher_badge, "")


class PublicRepositoryDetailsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(username="alice")
        cls.other = User.objects.create_user(username="bob")
        cls.repository = Repository.objects.create(
            owner=cls.user, name="my-image", description="Public description.", visibility="public"
        )

    def setUp(self):
        self.url = reverse("repositories:public_details", args=[self.repository.pk])

    def test_all_roles_and_anonymous_visitors_can_view_public_details(self):
        for role in ("anonymous", "owner", "other", "administrator", "superadmin"):
            with self.subTest(role=role):
                client = Client()
                if role != "anonymous":
                    user = self.user if role == "owner" else self.other
                    User.objects.filter(pk=user.pk).update(
                        is_staff=role in ("administrator", "superadmin"),
                        is_superuser=role == "superadmin",
                    )
                    user.refresh_from_db()
                    client.force_login(user)
                response = client.get(self.url)
                self.assertEqual(response.status_code, 200)
                self.assertTemplateUsed(response, "repositories/public_details.html")
                self.assertContains(response, "alice/my-image")
                self.assertContains(response, "Public description.")
                self.assertContains(response, "Public")
                self.assertContains(response, "/static/css/app.css")
                self.assertContains(response, reverse("repositories:explore"))
                self.assertNotContains(response, 'class="repository-badge"')
                self.assertNotContains(response, "Edit settings")

    def test_private_repository_returns_404_even_to_owner(self):
        Repository.objects.filter(pk=self.repository.pk).update(visibility="private")
        for user in (None, self.user, self.other):
            client = Client()
            if user:
                client.force_login(user)
            response = client.get(self.url)
            self.assertEqual(response.status_code, 404)
            self.assertNotContains(response, "Public description.", status_code=404)

    def test_missing_repository_returns_404(self):
        url = reverse("repositories:public_details", args=[self.repository.pk + 1])
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_publisher_badges_and_official_name_are_displayed(self):
        for badge, label in UserProfile.PublisherBadge.choices:
            self.user.profile.publisher_badge = badge
            self.user.profile.save(update_fields=["publisher_badge"])
            self.assertContains(self.client.get(self.url), label)
        Repository.objects.filter(pk=self.repository.pk).update(is_official=True)
        response = self.client.get(self.url)
        self.assertContains(response, "Docker Official Image")
        self.assertContains(response, "<h1>my-image</h1>", html=True)
        self.assertNotContains(response, "Sponsored OSS")

    def test_no_description_has_fallback_and_html_is_escaped(self):
        Repository.objects.filter(pk=self.repository.pk).update(description="")
        self.assertContains(self.client.get(self.url), "No description.")
        Repository.objects.filter(pk=self.repository.pk).update(description="<script>test</script>")
        response = self.client.get(self.url)
        self.assertContains(response, "&lt;script&gt;test&lt;/script&gt;")
        self.assertNotContains(response, "<script>")

    def test_explore_links_to_public_details_not_owner_page(self):
        response = self.client.get(reverse("repositories:explore"))
        self.assertContains(response, f'href="{self.url}"')
        owner_url = reverse("repositories:details", args=[self.repository.pk])
        self.assertNotContains(response, f'href="{owner_url}"')

    def test_write_methods_return_405_and_do_not_modify_data(self):
        for method in (self.client.post, self.client.put, self.client.delete, self.client.head):
            self.assertEqual(method(self.url).status_code, 405)
        self.repository.refresh_from_db()
        self.assertEqual(self.repository.description, "Public description.")
        self.assertEqual(self.repository.visibility, "public")

    def test_password_change_gate_still_applies(self):
        self.user.profile.must_change_password = True
        self.user.profile.save(update_fields=["must_change_password"])
        self.client.force_login(self.user)
        response = self.client.get(self.url)
        self.assertRedirects(response, reverse("accounts:password_change_required"))
