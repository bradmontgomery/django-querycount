from django.urls import path

from . import views

urlpatterns = [
    path("empty/", views.empty, name="empty"),
    path("count/", views.count_migrations, name="count"),
]
