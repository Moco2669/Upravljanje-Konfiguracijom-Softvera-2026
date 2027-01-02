from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods

from .forms import RepositoryForm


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
