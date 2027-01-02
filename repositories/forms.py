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

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user

    def clean_name(self):
        name = self.cleaned_data["name"]
        if Repository.objects.filter(owner=self.user, name=name).exists():
            raise forms.ValidationError("You already have a repository with that name.")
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
