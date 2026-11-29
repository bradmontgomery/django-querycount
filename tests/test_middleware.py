import io
from copy import deepcopy
from typing import Any
from unittest import mock

from django.core.exceptions import MiddlewareNotUsed
from django.http import HttpResponse
from django.test import RequestFactory, SimpleTestCase, TestCase, modify_settings, override_settings

from querycount import middleware as qc
from querycount.middleware import QueryCountMiddleware, RequestStats

DEFAULT_QC_SETTINGS: dict[str, Any] = {
    "THRESHOLDS": {
        "MEDIUM": 50,
        "HIGH": 200,
        "MIN_TIME_TO_LOG": 0,
        "MIN_QUERY_COUNT_TO_LOG": 0,
    },
    "IGNORE_REQUEST_PATTERNS": [],
    "IGNORE_SQL_PATTERNS": [],
    "DISPLAY_DUPLICATES": None,
    "RESPONSE_HEADER": "X-DjangoQueryCount-Count",
}
HEADER = "X-DjangoQueryCount-Count"
QC_MIDDLEWARE = {"append": "querycount.middleware.QueryCountMiddleware"}


def qc_settings(**overrides: Any) -> dict[str, Any]:
    """A fresh copy of the default QUERYCOUNT settings with overrides applied."""
    result = deepcopy(DEFAULT_QC_SETTINGS)
    result.update(overrides)
    return result


def ok(request: Any) -> HttpResponse:
    return HttpResponse()


# -- Integration: through the Django test client --------------------------------


@modify_settings(MIDDLEWARE=QC_MIDDLEWARE)
@override_settings(QUERYCOUNT=DEFAULT_QC_SETTINGS, DEBUG=True)
class QueryCountClientTests(TestCase):
    databases = {"default", "other"}

    def get(self, path: str, **extra: Any) -> tuple[HttpResponse, str]:
        """GET a path, returning the response and anything written to stderr."""
        with mock.patch("sys.stderr", new_callable=io.StringIO) as stderr:
            resp = self.client.get(path, **extra)
        self.assertEqual(resp.status_code, 200)
        return resp, stderr.getvalue()

    def test_empty(self):
        resp, output = self.get("/empty/")
        self.assertEqual(resp[HEADER], "0")
        self.assertIn("Total queries: 0", output)

    def test_count(self):
        resp, output = self.get("/count/")
        self.assertEqual(int(resp[HEADER]), 1)
        self.assertIn("RESP", output)
        self.assertNotIn("REQU", output)

    def test_url_with_host_and_query_string(self):
        _, output = self.get("/count/?a=1", HTTP_HOST="example.com")
        self.assertIn("http://example.com/count/?a=1", output)

    def test_header_disabled(self):
        with self.settings(QUERYCOUNT=qc_settings(RESPONSE_HEADER=None)):
            resp, _ = self.get("/count/")
        self.assertNotIn(HEADER, resp)

    def test_custom_header(self):
        with self.settings(QUERYCOUNT=qc_settings(RESPONSE_HEADER="X-Queries")):
            resp, _ = self.get("/count/")
        self.assertEqual(resp["X-Queries"], "1")

    def test_ignore_request_patterns(self):
        with self.settings(QUERYCOUNT=qc_settings(IGNORE_REQUEST_PATTERNS=[r"^/count/"])):
            resp, output = self.get("/count/")
        self.assertNotIn(HEADER, resp)
        self.assertEqual(output, "")

    def test_ignore_sql_patterns(self):
        with self.settings(QUERYCOUNT=qc_settings(IGNORE_SQL_PATTERNS=["django_migrations"])):
            resp, _ = self.get("/count/")
        self.assertEqual(resp[HEADER], "0")

    def test_min_query_count_to_log(self):
        thresholds = {**DEFAULT_QC_SETTINGS["THRESHOLDS"], "MIN_QUERY_COUNT_TO_LOG": 5}
        with self.settings(QUERYCOUNT=qc_settings(THRESHOLDS=thresholds)):
            resp, output = self.get("/count/")
        self.assertEqual(resp[HEADER], "1")  # header is still set
        self.assertEqual(output, "")

    def test_n_plus_one_duplicates_displayed(self):
        with self.settings(QUERYCOUNT=qc_settings(DISPLAY_DUPLICATES=1)):
            resp, output = self.get("/n-plus-one/")
        self.assertEqual(resp[HEADER], "3")
        self.assertIn("Executed 3 time(s).", output)
        self.assertIn("#number#", output)

    def test_duplicates_not_displayed_by_default(self):
        _, output = self.get("/n-plus-one/")
        self.assertNotIn("Executed", output)

    def test_duplicates_are_counted_per_database(self):
        resp, output = self.get("/two-databases/")
        self.assertEqual(resp[HEADER], "2")
        rows = [line for line in output.splitlines() if "RESP" in line]
        self.assertEqual(len(rows), 2)
        for row in rows:
            # reads=1, writes=0, total=1, duplicates=0 for each alias
            self.assertEqual([c.strip() for c in row.split("|")[3:7]], ["1", "0", "1", "0"])

    @modify_settings(MIDDLEWARE={"prepend": "tests.middleware.QueryBeforeMiddleware"})
    def test_request_phase_queries_not_double_counted(self):
        resp, output = self.get("/count/")
        self.assertEqual(resp[HEADER], "2")
        self.assertIn("REQU", output)
        self.assertIn("RESP", output)


# -- Unit: middleware object -----------------------------------------------------


@override_settings(QUERYCOUNT=DEFAULT_QC_SETTINGS, DEBUG=True)
class MiddlewareUnitTests(SimpleTestCase):
    def test_not_used_without_debug(self):
        with self.settings(DEBUG=False), self.assertRaises(MiddlewareNotUsed):
            QueryCountMiddleware(ok)

    def test_response_without_stats_is_passed_through(self):
        mw = QueryCountMiddleware(ok)
        request = RequestFactory().get("/")
        response = HttpResponse()
        self.assertIs(mw.process_response(request, response), response)
        self.assertNotIn(HEADER, response)

    def test_concurrent_requests_have_independent_state(self):
        mw = QueryCountMiddleware(ok)
        factory = RequestFactory()
        first = factory.get("/first/", HTTP_HOST="testserver")
        second = factory.get("/second/", {"q": "1"}, HTTP_HOST="testserver")
        mw.process_request(first)
        mw.process_request(second)

        first_stats = getattr(first, qc.REQUEST_ATTR)
        second_stats = getattr(second, qc.REQUEST_ATTR)
        self.assertIsNot(first_stats, second_stats)
        self.assertEqual(first_stats.url, "http://testserver/first/")
        self.assertEqual(second_stats.url, "http://testserver/second/?q=1")
        # No per-request state on the shared middleware instance.
        self.assertFalse(any(isinstance(v, RequestStats) for v in vars(mw).values()))

        with mock.patch("sys.stderr", new_callable=io.StringIO) as stderr:
            mw.process_response(second, HttpResponse())
            mw.process_response(first, HttpResponse())
        output = stderr.getvalue()
        self.assertLess(output.index("/second/?q=1"), output.index("/first/"))


# -- Unit: SQL analysis and formatting --------------------------------------------


@override_settings(QUERYCOUNT=DEFAULT_QC_SETTINGS)
class SqlAnalysisTests(SimpleTestCase):
    def test_is_read(self):
        self.assertTrue(qc.is_read('SELECT "a" FROM "t"'))
        self.assertTrue(qc.is_read("  select count(*) from t"))
        self.assertFalse(qc.is_read('UPDATE "t" SET "a" = 1'))
        self.assertFalse(qc.is_read('UPDATE "t" SET "a" = 1 WHERE "id" IN (SELECT 1)'))

    def test_normalize_replaces_ids_in_where_clause(self):
        sql = 'SELECT * FROM "t" WHERE "t"."author_id" = 5 AND "t"."id" = 7'
        self.assertEqual(
            qc.normalize_sql(sql),
            'SELECT * FROM "t" WHERE "t"."author_id" = #number# AND "t"."id" = #number#',
        )

    def test_normalize_preserves_trailing_clauses(self):
        # Regression: the old replacement string injected "r", \x01 and \x03.
        sql = 'SELECT * FROM "t" WHERE "t"."author_id" = 5 ORDER BY "t"."id" = 3 LIMIT 21'
        self.assertEqual(
            qc.normalize_sql(sql),
            'SELECT * FROM "t" WHERE "t"."author_id" = #number# ORDER BY "t"."id" = 3 LIMIT 21',
        )

    def test_normalize_preserves_backslashes(self):
        sql = 'SELECT * FROM "t" WHERE "t"."id" = 5 AND "t"."name" = \'a\\1b\''
        self.assertEqual(
            qc.normalize_sql(sql),
            'SELECT * FROM "t" WHERE "t"."id" = #number# AND "t"."name" = \'a\\1b\'',
        )

    def test_normalize_without_where(self):
        self.assertEqual(qc.normalize_sql('SELECT * FROM "t"'), 'SELECT * FROM "t"')

    def test_count_queries(self):
        stats, counter = qc.count_queries(
            [
                'SELECT * FROM "t" WHERE "t"."id" = 1',
                'SELECT * FROM "t" WHERE "t"."id" = 2',
                'INSERT INTO "t" VALUES (1)',
                None,  # treated as a write
            ]
        )
        self.assertEqual((stats.reads, stats.writes, stats.total), (2, 2, 4))
        self.assertEqual(stats.duplicates, 2)
        self.assertEqual(counter['SELECT * FROM "t" WHERE "t"."id" = #number#'], 2)

    def test_count_queries_ignores_patterns(self):
        with self.settings(QUERYCOUNT=qc_settings(IGNORE_SQL_PATTERNS=["silk_"])):
            stats, _ = qc.count_queries(['SELECT * FROM "silk_request"', 'SELECT * FROM "t"'])
        self.assertEqual(stats.total, 1)

    def test_colorize_thresholds(self):
        thresholds = {"MEDIUM": 1, "HIGH": 2, "MIN_TIME_TO_LOG": 0, "MIN_QUERY_COUNT_TO_LOG": 0}
        with self.settings(QUERYCOUNT=qc_settings(THRESHOLDS=thresholds)):
            self.assertEqual(qc.colorize("x", 1), qc.green("x"))
            self.assertEqual(qc.colorize("x", 2), qc.yellow("x"))
            self.assertEqual(qc.colorize("x", 3), qc.red("x"))

    def test_request_stats_defaults(self):
        stats = RequestStats(path="/p/")
        self.assertEqual(stats.url, "/p/")
        self.assertEqual(stats.elapsed, 0.0)
        self.assertEqual(stats.total, 0)

    def test_should_log_respects_min_time(self):
        stats = RequestStats(path="/", start_time=0.0, end_time=0.5)
        thresholds = {**DEFAULT_QC_SETTINGS["THRESHOLDS"], "MIN_TIME_TO_LOG": 1}
        with self.settings(QUERYCOUNT=qc_settings(THRESHOLDS=thresholds)):
            self.assertFalse(qc.should_log(stats))
        self.assertTrue(qc.should_log(stats))

    def test_format_report_without_queries(self):
        report = qc.format_report(RequestStats(path="/p/"))
        self.assertIn("/p/", report)
        self.assertIn("Total queries: 0 in 0.0000s", report)
