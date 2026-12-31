from django.db import connection
from django.test import Client, TestCase


class SmokeTests(TestCase):
    def test_admin_login_is_reachable_on_sqlite(self):
        self.assertEqual(connection.settings_dict["ENGINE"], "django.db.backends.sqlite3")
        response = Client().get("/admin/login/")
        self.assertEqual(response.status_code, 200)
