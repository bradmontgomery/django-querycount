from collections.abc import Callable

from django.db import connection
from django.http import HttpRequest, HttpResponse


class QueryBeforeMiddleware:
    """Runs one query before querycount sees the request (the REQUEST phase)."""

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        with connection.cursor() as cursor:
            cursor.execute("select count(*) from django_migrations")
        return self.get_response(request)
