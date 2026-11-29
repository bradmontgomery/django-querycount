from django.urls import path

from . import views

urlpatterns = [
    path("empty/", views.empty, name="empty"),
    path("count/", views.count_migrations, name="count"),
    path("n-plus-one/", views.n_plus_one, name="n_plus_one"),
    path("two-databases/", views.two_databases, name="two_databases"),
]
