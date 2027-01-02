from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Case, Q, Value, When
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_http_methods

from .forms import ExploreFilterForm, RepositoryForm, RepositorySettingsForm
from .models import Repository


def _manageable_repositories(user, official):
    administrator = user.is_staff or user.is_superuser
    if administrator != official:
        raise PermissionDenied
    repositories = Repository.objects.filter(is_official=official).select_related(
        "owner__profile"
    )
    return repositories if official else repositories.filter(owner=user)


def _repository_urls(official):
    prefix = "official_" if official else ""
    return {
        action: f"repositories:{prefix}{action}"
        for action in ("list", "create", "details", "edit")
    }


@require_GET
def explore(request):
    query = request.GET.get("q", "").strip()
    filter_form = ExploreFilterForm(data=request.GET)
    repositories = Repository.objects.filter(
        visibility=Repository.Visibility.PUBLIC
    ).select_related("owner__profile")
    if not filter_form.is_valid():
        repositories = repositories.none()
    else:
        badge = filter_form.cleaned_data["badge"]
        if badge == "official":
            repositories = repositories.filter(is_official=True)
        elif badge:
            repositories = repositories.filter(
                is_official=False, owner__profile__publisher_badge=badge
            )
    if query:
        repositories = (
            repositories.filter(Q(name__icontains=query) | Q(description__icontains=query))
            .annotate(
                relevance=Case(
                    When(name__iexact=query, then=Value(0)),
                    When(name__istartswith=query, then=Value(1)),
                    When(name__icontains=query, then=Value(2)),
                    default=Value(3),
                )
            )
            .order_by("relevance", "name", "owner__username", "pk")
        )
    else:
        repositories = repositories.order_by("name", "owner__username", "pk")
    return render(
        request,
        "repositories/explore.html",
        {"repositories": repositories, "query": query, "filter_form": filter_form},
    )


@require_GET
def public_repository_details(request, pk):
    repository = get_object_or_404(
        Repository.objects.select_related("owner__profile"),
        pk=pk,
        visibility=Repository.Visibility.PUBLIC,
    )
    return render(
        request, "repositories/public_details.html", {"repository": repository}
    )


@login_required
@require_GET
def list_repositories(request, official=False):
    repositories = _manageable_repositories(request.user, official).order_by("name")
    return render(
        request,
        "repositories/list.html",
        {"repositories": repositories, "official": official, "urls": _repository_urls(official)},
    )


@login_required
@require_GET
def repository_details(request, pk, official=False):
    repository = get_object_or_404(
        _manageable_repositories(request.user, official), pk=pk
    )
    return render(
        request,
        "repositories/details.html",
        {"repository": repository, "official": official, "urls": _repository_urls(official)},
    )


@login_required
@require_http_methods(["GET", "POST"])
def edit_repository(request, pk, official=False):
    repository = get_object_or_404(
        _manageable_repositories(request.user, official), pk=pk
    )
    urls = _repository_urls(official)
    form = RepositorySettingsForm(
        data=request.POST if request.method == "POST" else None,
        instance=repository,
    )
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, f'Repository "{repository}" updated.')
        return redirect(urls["details"], pk=repository.pk)
    return render(
        request,
        "repositories/edit.html",
        {"form": form, "repository": repository, "urls": urls},
    )


@login_required
@require_http_methods(["GET", "POST"])
def create_repository(request, official=False):
    _manageable_repositories(request.user, official)
    urls = _repository_urls(official)
    form = RepositoryForm(
        data=request.POST if request.method == "POST" else None,
        user=request.user,
        official=official,
    )
    if request.method == "POST" and form.is_valid():
        repository = form.save(commit=False)
        repository.owner = request.user
        repository.is_official = official
        repository.save()
        messages.success(request, f'Repository "{repository}" created.')
        if official:
            return redirect(urls["details"], pk=repository.pk)
        return redirect(urls["create"])
    return render(
        request,
        "repositories/create.html",
        {"form": form, "official": official, "urls": urls},
    )


@login_required
@require_http_methods(["GET", "POST"])
def delete_official_repository(request, pk):
    repository = get_object_or_404(
        _manageable_repositories(request.user, official=True), pk=pk
    )
    if request.method == "POST":
        name = str(repository)
        repository.delete()
        messages.success(request, f'Repository "{name}" deleted.')
        return redirect("repositories:official_list")
    return render(request, "repositories/delete_official.html", {"repository": repository})
