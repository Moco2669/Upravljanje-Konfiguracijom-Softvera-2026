from django.contrib.auth import logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods

from .forms import (
    AdministratorCreationForm,
    ProfileForm,
    RegistrationForm,
    RequiredPasswordChangeForm,
)


@login_required
def home(request):
    return render(request, "accounts/home.html")


@login_required
def profile(request):
    return render(request, "accounts/profile.html")


@login_required
@require_http_methods(["GET", "POST"])
def profile_edit(request):
    form = ProfileForm(data=request.POST or None, instance=request.user)
    if request.method == "POST" and form.is_valid():
        form.save()
        return redirect("accounts:profile")
    return render(request, "accounts/profile_edit.html", {"form": form})


@login_required
@require_http_methods(["GET", "POST"])
def password_change_required(request):
    if not request.user.profile.must_change_password:
        return redirect("accounts:home")

    form = RequiredPasswordChangeForm(user=request.user, data=request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        profile = request.user.profile
        profile.must_change_password = False
        profile.save(update_fields=["must_change_password"])
        update_session_auth_hash(request, request.user)
        return redirect("accounts:home")
    return render(request, "accounts/password_change_required.html", {"form": form})


@require_http_methods(["GET", "POST"])
def register(request):
    if request.user.is_authenticated:
        return redirect("accounts:home")

    form = RegistrationForm(data=request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        return redirect("accounts:login")
    return render(request, "accounts/register.html", {"form": form})


@login_required
@require_http_methods(["GET", "POST"])
def register_administrator(request):
    if not request.user.is_superuser:
        raise PermissionDenied

    form = AdministratorCreationForm(data=request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        return redirect("accounts:home")
    return render(request, "accounts/register_administrator.html", {"form": form})


@require_http_methods(["GET", "POST"])
def logout_view(request):
    logout(request)
    return redirect("accounts:login")
