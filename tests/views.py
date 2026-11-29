from django.db import connection, connections
from django.http import HttpRequest, HttpResponse

N_PLUS_ONE_SQL = 'SELECT "django_content_type"."id" FROM "django_content_type" WHERE "django_content_type"."id" = %s'  # noqa: E501


def empty(request: HttpRequest) -> HttpResponse:
    # A view with no DB queries.
    return HttpResponse("", content_type="text/plain")


def count_migrations(request: HttpRequest) -> HttpResponse:
    # A view that runs a single query.
    with connection.cursor() as cursor:
        cursor.execute("select count(*) from django_migrations")
        results = cursor.fetchone()[0]
    return HttpResponse(str(results), content_type="text/plain")


def n_plus_one(request: HttpRequest) -> HttpResponse:
    # Three queries that differ only by id: an N+1 pattern.
    with connection.cursor() as cursor:
        for pk in (1, 2, 3):
            cursor.execute(N_PLUS_ONE_SQL, [pk])
    return HttpResponse("", content_type="text/plain")


def two_databases(request: HttpRequest) -> HttpResponse:
    # The same query, once on each database alias.
    for alias in ("default", "other"):
        with connections[alias].cursor() as cursor:
            cursor.execute("select count(*) from django_migrations")
    return HttpResponse("", content_type="text/plain")
