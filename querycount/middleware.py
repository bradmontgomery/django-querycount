"""
Middleware that prints the number of database queries for each request to the
runserver console (stderr). Originally inspired by a blog post by David
Szotten.

Queries are reported in two phases per database alias:

- **REQUEST**: queries that ran before this middleware saw the request
  (e.g. in earlier middleware).
- **RESPONSE**: queries that ran after that point (views, templates, later
  middleware) up to when the response passed back through this middleware.

All per-request state lives on a ``RequestStats`` object attached to the
request, so concurrent requests (threaded runserver, ASGI) don't interfere.
"""

import re
import sys
import timeit
from collections import Counter
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from textwrap import wrap

from django.conf import settings
from django.core.exceptions import MiddlewareNotUsed
from django.db import connections
from django.http import HttpRequest
from django.http.response import HttpResponseBase
from django.utils import termcolors
from django.utils.deprecation import MiddlewareMixin

from .qc_settings import QC_SETTINGS

# A read is a statement that *starts* with SELECT (so ``UPDATE ... (SELECT ...)``
# is still a write); case-insensitive so raw lowercase SQL is classified too.
READ_QUERY_REGEX = re.compile(r"^\s*SELECT\b", re.IGNORECASE)
# Group 1 is the body of the WHERE clause, up to any trailing clause keyword.
WHERE_CLAUSE_REGEX = re.compile(
    r"\s+WHERE\s+(.*?)(?=\s+(?:GROUP\s+BY|ORDER\s+BY|HAVING|LIMIT|OFFSET)\b|$)",
    re.DOTALL,
)
ID_REGEX = re.compile(r'(\s*[a-zA-Z_."]+?(?:_id|\."id)"\s*=\s*)\d+(\s*)')

PHASES = ("request", "response")
TABLE_RULE = "|------|-----------|----------|----------|----------|------------|\n"
TABLE_HEADER = "| Type | Database  |   Reads  |  Writes  |  Totals  | Duplicates |\n"
REQUEST_ATTR = "_querycount_stats"

white = termcolors.make_style(opts=("bold",), fg="white")
red = termcolors.make_style(opts=("bold",), fg="red")
yellow = termcolors.make_style(opts=("bold",), fg="yellow")
green = termcolors.make_style(fg="green")


@dataclass
class DBStats:
    """Query counts for one database alias in one phase."""

    reads: int = 0
    writes: int = 0
    duplicates: int = 0

    @property
    def total(self) -> int:
        return self.reads + self.writes


@dataclass
class RequestStats:
    """Everything querycount tracks for a single request."""

    path: str
    host: str | None = None
    query_string: str = ""
    start_time: float = field(default_factory=timeit.default_timer)
    end_time: float | None = None
    # Number of queries already logged per alias when the request phase ran.
    offsets: dict[str, int] = field(default_factory=dict)
    phases: dict[str, dict[str, DBStats]] = field(
        default_factory=lambda: {phase: {} for phase in PHASES}
    )
    queries: Counter[str] = field(default_factory=Counter)

    @property
    def elapsed(self) -> float:
        return 0.0 if self.end_time is None else self.end_time - self.start_time

    @property
    def total(self) -> int:
        return sum(s.total for phase in self.phases.values() for s in phase.values())

    @property
    def url(self) -> str:
        url = f"http://{self.host}{self.path}" if self.host else self.path
        return f"{url}?{self.query_string}" if self.query_string else url


# -- SQL analysis --------------------------------------------------------------


def is_read(sql: str) -> bool:
    return READ_QUERY_REGEX.search(sql) is not None


def normalize_sql(sql: str) -> str:
    """Replace ``<something>_id = <number>`` in the WHERE clause with ``#number#``.

    Queries that differ only by such ids then compare equal, which exposes
    N+1 query patterns as duplicates.
    """
    match = WHERE_CLAUSE_REGEX.search(sql)
    if match is None:
        return sql
    start, end = match.span(1)
    return sql[:start] + ID_REGEX.sub(r"\1#number#\2", sql[start:end]) + sql[end:]


def ignore_sql(sql: str) -> bool:
    return any(re.search(pattern, sql) for pattern in QC_SETTINGS["IGNORE_SQL_PATTERNS"])


def ignore_request(path: str) -> bool:
    return any(re.match(pattern, path) for pattern in QC_SETTINGS["IGNORE_REQUEST_PATTERNS"])


def count_queries(sqls: Iterable[str | None]) -> tuple[DBStats, Counter[str]]:
    """Classify and de-duplicate a sequence of SQL strings."""
    stats = DBStats()
    counter: Counter[str] = Counter()
    for sql in sqls:
        sql = sql or ""
        if ignore_sql(sql):
            continue
        if is_read(sql):
            stats.reads += 1
        else:
            stats.writes += 1
        counter[normalize_sql(sql)] += 1
    stats.duplicates = sum(count for count in counter.values() if count > 1)
    return stats, counter


def record_phase(stats: RequestStats, phase: str) -> None:
    """Count queries logged on each connection since the previous phase."""
    for conn in connections.all(initialized_only=True):
        logged = [q.get("sql") for q in conn.queries]
        if phase == "request":
            start = 0
            stats.offsets[conn.alias] = len(logged)
        else:
            start = stats.offsets.get(conn.alias, 0)
        db_stats, counter = count_queries(logged[start:])
        stats.phases[phase][conn.alias] = db_stats
        stats.queries.update(counter)


# -- Output --------------------------------------------------------------------


def colorize(text: str, metric: int) -> str:
    thresholds = QC_SETTINGS["THRESHOLDS"]
    if metric > thresholds["HIGH"]:
        return red(text)
    if metric > thresholds["MEDIUM"]:
        return yellow(text)
    return green(text)


def format_table(stats: RequestStats) -> str:
    output = white(f"\n{stats.url}\n") + TABLE_RULE + TABLE_HEADER + TABLE_RULE
    for phase in PHASES:
        for db, s in stats.phases[phase].items():
            if s.total == 0:
                continue
            line = (
                f"|{phase.upper()[:4]:^6}|{db:^11}|{s.reads:^10}|{s.writes:^10}"
                f"|{s.total:^10}|{s.duplicates:^12}|\n"
            )
            output += colorize(line, s.total) + TABLE_RULE
    return output


def format_duplicates(stats: RequestStats) -> str:
    """List the most common queries, if ``DISPLAY_DUPLICATES`` is set."""
    limit = QC_SETTINGS["DISPLAY_DUPLICATES"]
    if not limit:
        return ""
    output = ""
    for query, count in stats.queries.most_common(limit):
        lines = [f"\nExecuted {count} time(s).", *wrap(query)]
        output += colorize("\n".join(lines) + "\n", count)
    return output


def format_report(stats: RequestStats) -> str:
    summary = colorize(f"Total queries: {stats.total} in {stats.elapsed:.4f}s \n\n", stats.total)
    return format_table(stats) + summary + format_duplicates(stats)


def should_log(stats: RequestStats) -> bool:
    thresholds = QC_SETTINGS["THRESHOLDS"]
    return (
        stats.elapsed >= thresholds["MIN_TIME_TO_LOG"]
        and stats.total >= thresholds["MIN_QUERY_COUNT_TO_LOG"]
    )


# -- Middleware ----------------------------------------------------------------


class QueryCountMiddleware(MiddlewareMixin):
    """Print DB query counts for each request to stderr (DEBUG only).

    Raises ``MiddlewareNotUsed`` when ``DEBUG`` is off, so Django removes it
    from the middleware chain entirely.
    """

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponseBase]) -> None:
        if not settings.DEBUG:
            raise MiddlewareNotUsed("querycount only runs when DEBUG is True")
        super().__init__(get_response)

    def process_request(self, request: HttpRequest) -> None:
        if ignore_request(request.path):
            return
        stats = RequestStats(
            path=request.path,
            host=request.META.get("HTTP_HOST"),
            query_string=request.META.get("QUERY_STRING", ""),
        )
        record_phase(stats, "request")
        setattr(request, REQUEST_ATTR, stats)

    def process_response(
        self, request: HttpRequest, response: HttpResponseBase
    ) -> HttpResponseBase:
        stats: RequestStats | None = getattr(request, REQUEST_ATTR, None)
        if stats is None:
            return response

        stats.end_time = timeit.default_timer()
        record_phase(stats, "response")

        header = QC_SETTINGS["RESPONSE_HEADER"]
        if header is not None:
            response[header] = str(stats.total)

        # runserver prints its output to stderr, so we do too.
        if should_log(stats):
            sys.stderr.write(format_report(stats))
        return response
