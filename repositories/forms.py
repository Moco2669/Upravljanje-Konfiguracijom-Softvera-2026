from django import forms

from accounts.models import UserProfile

from .models import Repository


class RepositoryForm(forms.ModelForm):
    class Meta:
        model = Repository
        fields = ("name", "description", "visibility")
        widgets = {
            "name": forms.TextInput(attrs={"placeholder": "my-image"}),
        }

    def __init__(self, *args, user, official=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        self.official = official

    def clean_name(self):
        name = self.cleaned_data["name"]
        repositories = Repository.objects.filter(name=name)
        if self.official:
            repositories = repositories.filter(is_official=True)
        else:
            repositories = repositories.filter(owner=self.user, is_official=False)
        if repositories.exists():
            raise forms.ValidationError("A repository with that name already exists.")
        return name


class RepositorySettingsForm(forms.ModelForm):
    class Meta:
        model = Repository
        fields = ("description", "visibility")


class ExploreFilterForm(forms.Form):
    badge = forms.ChoiceField(
        required=False,
        choices=[
            ("", "All badges"),
            ("official", "Docker Official Image"),
            *UserProfile.PublisherBadge.choices,
        ],
    )
