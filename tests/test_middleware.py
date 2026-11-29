from copy import deepcopy

from django.http import HttpResponse
from django.test import TestCase, modify_settings, override_settings

from querycount.middleware import QueryCountMiddleware

DEFAULT_QC_SETTINGS = {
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

QC_MIDDLEWARE = {"append": "querycount.middleware.QueryCountMiddleware"}


@modify_settings(MIDDLEWARE=QC_MIDDLEWARE)
@override_settings(QUERYCOUNT=DEFAULT_QC_SETTINGS, DEBUG=True)
class QueryCountSmokeTestCase(TestCase):
    def test_construct(self):
        mw = QueryCountMiddleware(lambda request: HttpResponse())
        self.assertIsNotNone(mw)

    def test_empty(self):
        resp = self.client.get("/empty/")
        self.assertEqual(resp.status_code, 200)

    def test_count(self):
        resp = self.client.get("/count/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(int(resp["X-DjangoQueryCount-Count"]), 1)

    def test_header_disabled(self):
        disabled_settings = deepcopy(DEFAULT_QC_SETTINGS)
        disabled_settings["RESPONSE_HEADER"] = None
        with self.settings(QUERYCOUNT=disabled_settings):
            resp = self.client.get("/count/")
        self.assertEqual(resp.status_code, 200)
        self.assertNotIn("X-DjangoQueryCount-Count", resp)
