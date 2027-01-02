from django.conf import settings
from django.core.validators import RegexValidator
from django.db import models


class Repository(models.Model):
    class Visibility(models.TextChoices):
        PUBLIC = "public", "Public"
        PRIVATE = "private", "Private"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="repositories",
    )
    name = models.CharField(
        max_length=100,
        validators=[
            RegexValidator(
                regex=r"^[a-z0-9]+(?:[._-][a-z0-9]+)*$",
                message="Use lowercase letters or digits, separated by a dot, underscore or hyphen.",
            )
        ],
    )
    description = models.CharField(max_length=255, blank=True)
    is_official = models.BooleanField(default=False)
    visibility = models.CharField(
        max_length=7,
        choices=Visibility.choices,
        default=Visibility.PRIVATE,
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["owner", "name"],
                condition=models.Q(is_official=False),
                name="unique_repository_name_per_owner",
            ),
            models.UniqueConstraint(
                fields=["name"],
                condition=models.Q(is_official=True),
                name="unique_official_repository_name",
            ),
        ]

    def __str__(self):
        if self.is_official:
            return self.name
        return f"{self.owner.username}/{self.name}"

    @property
    def badge(self):
        if self.is_official:
            return "Docker Official Image"
        profile = getattr(self.owner, "profile", None)
        return profile.get_publisher_badge_display() if profile else ""
