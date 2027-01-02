from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from repositories.models import Repository

User = get_user_model()


class ExploreSearchTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(username="alice")
        cls.other = User.objects.create_user(username="bob")

    def setUp(self):
        self.url = reverse("repositories:explore")

    def test_anonymous_page_uses_shared_layout_and_search_form(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "repositories/explore.html")
        self.assertContains(response, "/static/css/app.css")
        self.assertContains(response, 'method="get"')
        self.assertContains(response, 'name="q"')
        self.assertContains(response, f'href="{self.url}"')
        self.assertContains(response, "0 public repositories.")
        self.assertNotContains(response, ">Clear</a>")

    def test_public_results_are_available_to_every_role_and_anonymous_visitors(self):
        repository = Repository.objects.create(
            owner=self.other,
            name="redis",
            description="Public cache image.",
            visibility=Repository.Visibility.PUBLIC,
        )
        for role in ("anonymous", "ordinary", "administrator", "superadmin"):
            with self.subTest(role=role):
                client = Client()
                if role != "anonymous":
                    User.objects.filter(pk=self.user.pk).update(
                        is_staff=role in ("administrator", "superadmin"),
                        is_superuser=role == "superadmin",
                    )
                    self.user.refresh_from_db()
                    client.force_login(self.user)
                response = client.get(self.url, {"q": "redis"})
                self.assertEqual(response.status_code, 200)
                self.assertEqual(list(response.context["repositories"]), [repository])
                self.assertContains(response, "bob/redis")
                self.assertContains(response, "Public cache image.")
                self.assertContains(response, "1 public repository.")

    def test_private_matches_are_hidden_even_from_their_owner_and_admins(self):
        for owner in (self.user, self.other):
            Repository.objects.create(
                owner=owner,
                name="private-redis",
                description="Private redis description.",
            )
        for role in ("anonymous", "owner", "superadmin"):
            with self.subTest(role=role):
                client = Client()
                if role != "anonymous":
                    User.objects.filter(pk=self.user.pk).update(
                        is_staff=role == "superadmin", is_superuser=role == "superadmin"
                    )
                    self.user.refresh_from_db()
                    client.force_login(self.user)
                for query in ("", "redis"):
                    response = client.get(
                        self.url,
                        {"q": query, "visibility": "private", "owner": self.user.pk},
                    )
                    self.assertEqual(list(response.context["repositories"]), [])
                    self.assertNotContains(response, "private-redis")
                    self.assertNotContains(response, "Private redis description.")
                    self.assertContains(response, "No public repositories found.")
                    self.assertContains(response, "0 public repositories.")

    def test_results_follow_all_four_relevance_levels_in_html_and_context(self):
        description = Repository.objects.create(
            owner=self.user, name="aaa-cache", description="A redis image.",
            visibility=Repository.Visibility.PUBLIC,
        )
        substring = Repository.objects.create(
            owner=self.user, name="my-redis", description="A redis image.",
            visibility=Repository.Visibility.PUBLIC,
        )
        prefix = Repository.objects.create(
            owner=self.user, name="redis-tools", description="A redis image.",
            visibility=Repository.Visibility.PUBLIC,
        )
        exact = Repository.objects.create(
            owner=self.user, name="redis", visibility=Repository.Visibility.PUBLIC,
        )
        Repository.objects.create(
            owner=self.user, name="unrelated", visibility=Repository.Visibility.PUBLIC,
        )
        response = self.client.get(self.url, {"q": "redis"})
        expected = [exact, prefix, substring, description]
        self.assertEqual(list(response.context["repositories"]), expected)
        html = response.content.decode()
        positions = [
            html.index(
                f'href="{reverse("repositories:public_details", args=[repository.pk])}">{repository}</a>'
            )
            for repository in expected
        ]
        self.assertEqual(positions, sorted(positions))
        self.assertNotContains(response, "alice/unrelated")
        self.assertContains(response, 'value="redis"')
        self.assertContains(response, "sorted by relevance")
        self.assertContains(response, "4 public repositories.")
        self.assertContains(
            response, f'<a href="{self.url}">Clear</a>', html=True
        )

    def test_equal_relevance_uses_name_then_owner_for_stable_order(self):
        zulu = Repository.objects.create(
            owner=self.user, name="redis-zulu", visibility=Repository.Visibility.PUBLIC,
        )
        bob = Repository.objects.create(
            owner=self.other, name="redis-alpha", visibility=Repository.Visibility.PUBLIC,
        )
        alice = Repository.objects.create(
            owner=self.user, name="redis-alpha", visibility=Repository.Visibility.PUBLIC,
        )
        response = self.client.get(self.url, {"q": "redis"})
        self.assertEqual(list(response.context["repositories"]), [alice, bob, zulu])

    def test_query_is_trimmed_case_insensitive_and_preserved_in_form(self):
        repository = Repository.objects.create(
            owner=self.user, name="redis", visibility=Repository.Visibility.PUBLIC,
        )
        response = self.client.get(self.url, {"q": "  REDIS  "})
        self.assertEqual(list(response.context["repositories"]), [repository])
        self.assertEqual(response.context["query"], "REDIS")
        self.assertContains(response, 'value="REDIS"')
        self.assertContains(response, "alice/redis")

    def test_description_search_ignores_case(self):
        repository = Repository.objects.create(
            owner=self.user, name="cache", description="Redis server.",
            visibility=Repository.Visibility.PUBLIC,
        )
        response = self.client.get(self.url, {"q": "REDIS"})
        self.assertEqual(list(response.context["repositories"]), [repository])
        self.assertContains(response, "alice/cache")
        self.assertContains(response, "Redis server.")

    def test_empty_and_whitespace_queries_show_all_public_results_alphabetically(self):
        zebra = Repository.objects.create(
            owner=self.user, name="zebra", visibility=Repository.Visibility.PUBLIC,
        )
        alpha = Repository.objects.create(
            owner=self.user, name="alpha", visibility=Repository.Visibility.PUBLIC,
        )
        Repository.objects.create(owner=self.user, name="hidden")
        for params in ({}, {"q": ""}, {"q": "   "}):
            with self.subTest(params=params):
                response = self.client.get(self.url, params)
                self.assertEqual(list(response.context["repositories"]), [alpha, zebra])
                self.assertEqual(response.context["query"], "")
                self.assertContains(response, "alice/alpha")
                self.assertContains(response, "alice/zebra")
                self.assertNotContains(response, "alice/hidden")
                self.assertContains(response, "2 public repositories.")
                self.assertNotContains(response, ">Clear</a>")

    def test_multiple_words_are_matched_as_one_substring(self):
        repository = Repository.objects.create(
            owner=self.user, name="cache", description="Redis cache server.",
            visibility=Repository.Visibility.PUBLIC,
        )
        response = self.client.get(self.url, {"q": "redis server"})
        self.assertEqual(list(response.context["repositories"]), [])
        self.assertContains(response, "No public repositories found.")
        response = self.client.get(self.url, {"q": "cache server"})
        self.assertEqual(list(response.context["repositories"]), [repository])
        self.assertContains(response, "alice/cache")

    def test_no_match_displays_empty_message_and_preserves_query(self):
        Repository.objects.create(
            owner=self.user, name="redis", visibility=Repository.Visibility.PUBLIC,
        )
        response = self.client.get(self.url, {"q": "missing"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(response.context["repositories"]), [])
        self.assertContains(response, "No public repositories found.")
        self.assertContains(response, 'value="missing"')
        self.assertContains(response, "0 public repositories.")

    def test_empty_description_has_a_fallback(self):
        Repository.objects.create(
            owner=self.user, name="redis", visibility=Repository.Visibility.PUBLIC,
        )
        self.assertContains(self.client.get(self.url), "No description.")

    def test_description_and_search_input_are_escaped(self):
        text = '<script>alert("test")</script>'
        Repository.objects.create(
            owner=self.user, name="example", description=text,
            visibility=Repository.Visibility.PUBLIC,
        )
        response = self.client.get(self.url, {"q": text})
        self.assertContains(response, "alice/example")
        self.assertContains(response, "&lt;script&gt;")
        self.assertNotContains(response, "<script>")

    def test_visibility_changes_are_reflected_in_search(self):
        repository = Repository.objects.create(
            owner=self.user, name="redis", visibility=Repository.Visibility.PUBLIC,
        )
        self.assertContains(self.client.get(self.url, {"q": "redis"}), "alice/redis")
        repository.visibility = Repository.Visibility.PRIVATE
        repository.save(update_fields=["visibility"])
        self.assertNotContains(self.client.get(self.url, {"q": "redis"}), "alice/redis")
        repository.visibility = Repository.Visibility.PUBLIC
        repository.save(update_fields=["visibility"])
        self.assertContains(self.client.get(self.url, {"q": "redis"}), "alice/redis")

    def test_unsupported_methods_return_405_without_changing_data(self):
        repository = Repository.objects.create(owner=self.user, name="private-image")
        for method in (self.client.post, self.client.put, self.client.delete, self.client.head):
            with self.subTest(method=method.__name__):
                self.assertEqual(method(self.url).status_code, 405)
        repository.refresh_from_db()
        self.assertEqual(Repository.objects.count(), 1)
        self.assertEqual(repository.visibility, Repository.Visibility.PRIVATE)

    def test_required_password_change_gate_still_applies(self):
        self.user.profile.must_change_password = True
        self.user.profile.save(update_fields=["must_change_password"])
        self.client.force_login(self.user)
        response = self.client.get(self.url)
        self.assertRedirects(response, reverse("accounts:password_change_required"))

    def test_explore_link_is_visible_to_anonymous_and_signed_in_users(self):
        self.assertContains(self.client.get(reverse("accounts:login")), f'href="{self.url}"')
        self.client.force_login(self.user)
        self.assertContains(self.client.get(reverse("accounts:home")), f'href="{self.url}"')
