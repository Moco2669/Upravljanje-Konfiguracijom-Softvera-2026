from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_http_methods

from .forms import RepositoryForm, RepositorySettingsForm
from .models import Repository


@login_required
@require_GET
def list_repositories(request):
    if request.user.is_staff or request.user.is_superuser:
        raise PermissionDenied

    repositories = (
        Repository.objects.filter(owner=request.user)
        .select_related("owner")
        .order_by("name")
    )
    return render(request, "repositories/list.html", {"repositories": repositories})


@login_required
@require_GET
def repository_details(request, pk):
    if request.user.is_staff or request.user.is_superuser:
        raise PermissionDenied

    repository = get_object_or_404(
        Repository.objects.select_related("owner"), pk=pk, owner=request.user
    )
    return render(request, "repositories/details.html", {"repository": repository})


@login_required
@require_http_methods(["GET", "POST"])
def edit_repository(request, pk):
    if request.user.is_staff or request.user.is_superuser:
        raise PermissionDenied

    repository = get_object_or_404(
        Repository.objects.select_related("owner"), pk=pk, owner=request.user
    )
    form = RepositorySettingsForm(
        data=request.POST if request.method == "POST" else None,
        instance=repository,
    )
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, f'Repository "{repository}" updated.')
        return redirect("repositories:details", pk=repository.pk)
    return render(
        request, "repositories/edit.html", {"form": form, "repository": repository}
    )


@login_required
@require_http_methods(["GET", "POST"])
def create_repository(request):
    if request.user.is_staff or request.user.is_superuser:
        raise PermissionDenied

    form = RepositoryForm(
        data=request.POST if request.method == "POST" else None,
        user=request.user,
    )
    if request.method == "POST" and form.is_valid():
        repository = form.save(commit=False)
        repository.owner = request.user
        repository.save()
        messages.success(request, f'Repository "{repository}" created.')
        return redirect("repositories:create")
    return render(request, "repositories/create.html", {"form": form})
