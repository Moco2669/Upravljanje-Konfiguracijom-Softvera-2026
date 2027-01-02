from django.conf import settings
from django.db import models


class UserProfile(models.Model):
    class PublisherBadge(models.TextChoices):
        VERIFIED = "verified", "Verified Publisher"
        SPONSORED_OSS = "sponsored_oss", "Sponsored OSS"

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="profile",
    )
    must_change_password = models.BooleanField(default=False)
    publisher_badge = models.CharField(
        max_length=13, choices=PublisherBadge.choices, blank=True, default=""
    )

    def __str__(self):
        return f"Profile({self.user.username})"
