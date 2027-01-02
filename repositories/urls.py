from django.urls import path

from . import views

app_name = "repositories"

urlpatterns = [
    path("explore/", views.explore, name="explore"),
    path("explore/<int:pk>/", views.public_repository_details, name="public_details"),
    path("official/", views.list_repositories, {"official": True}, name="official_list"),
    path("official/new/", views.create_repository, {"official": True}, name="official_create"),
    path("official/<int:pk>/", views.repository_details, {"official": True}, name="official_details"),
    path("official/<int:pk>/edit/", views.edit_repository, {"official": True}, name="official_edit"),
    path("official/<int:pk>/delete/", views.delete_official_repository, name="official_delete"),
    path("", views.list_repositories, name="list"),
    path("new/", views.create_repository, name="create"),
    path("<int:pk>/", views.repository_details, name="details"),
    path("<int:pk>/edit/", views.edit_repository, name="edit"),
]
