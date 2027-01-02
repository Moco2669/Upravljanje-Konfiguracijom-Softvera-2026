from django.urls import path

from . import views

app_name = "repositories"

urlpatterns = [
    path("explore/", views.explore, name="explore"),
    path("explore/<int:pk>/", views.public_repository_details, name="public_details"),
    path("", views.list_repositories, name="list"),
    path("new/", views.create_repository, name="create"),
    path("<int:pk>/", views.repository_details, name="details"),
    path("<int:pk>/edit/", views.edit_repository, name="edit"),
]
