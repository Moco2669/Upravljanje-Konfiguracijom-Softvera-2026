import secrets
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

User = get_user_model()


class Command(BaseCommand):
    help = "Create the bootstrap superadmin once and write its password to a file."

    def handle(self, *args, **options):
        username = settings.SUPERADMIN_USERNAME
        if User.objects.filter(username=username).exists():
            self.stdout.write(f"Superadmin {username!r} already exists.")
            return

        password = secrets.token_urlsafe(16)
        user = User.objects.create_superuser(
            username=username,
            email=settings.SUPERADMIN_EMAIL,
            password=password,
        )
        profile = user.profile
        profile.must_change_password = True
        profile.save(update_fields=["must_change_password"])

        password_file = Path(settings.SUPERADMIN_PASSWORD_FILE)
        password_file.parent.mkdir(parents=True, exist_ok=True)
        password_file.write_text(password + "\n", encoding="utf-8")

        self.stdout.write(
            self.style.SUCCESS(
                f"Created superadmin {username!r}. Password written to {password_file}."
            )
        )
