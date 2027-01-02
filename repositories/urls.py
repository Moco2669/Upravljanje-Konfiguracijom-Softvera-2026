from django.urls import path

from . import views

app_name = "repositories"

urlpatterns = [
    path("new/", views.create_repository, name="create"),
]
