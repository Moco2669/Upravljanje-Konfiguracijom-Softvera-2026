from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Case, Q, Value, When
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_http_methods

from .forms import ExploreFilterForm, RepositoryForm, RepositorySettingsForm
from .models import Repository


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
