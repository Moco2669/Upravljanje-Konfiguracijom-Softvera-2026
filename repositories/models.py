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
    visibility = models.CharField(
        max_length=7,
        choices=Visibility.choices,
        default=Visibility.PRIVATE,
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["owner", "name"],
                name="unique_repository_name_per_owner",
            )
        ]

    def __str__(self):
        return f"{self.owner.username}/{self.name}"
