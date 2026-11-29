"""
Querycount settings.

``QC_SETTINGS`` holds the effective settings: the defaults below, overridden by
anything supplied in ``settings.QUERYCOUNT``. It is rebuilt whenever
``QUERYCOUNT`` changes (e.g. via ``override_settings`` in tests).
"""

from copy import deepcopy
from typing import Any, TypedDict, cast

from django.conf import settings
from django.test.signals import setting_changed


class Thresholds(TypedDict):
    MEDIUM: int
    HIGH: int
    MIN_TIME_TO_LOG: float
    MIN_QUERY_COUNT_TO_LOG: int


class QuerycountSettings(TypedDict):
    IGNORE_REQUEST_PATTERNS: list[str]
    IGNORE_SQL_PATTERNS: list[str]
    THRESHOLDS: Thresholds
    DISPLAY_DUPLICATES: int | None
    RESPONSE_HEADER: str | None


DEFAULTS: QuerycountSettings = {
    "IGNORE_REQUEST_PATTERNS": [],
    "IGNORE_SQL_PATTERNS": [],
    "THRESHOLDS": {
        "MEDIUM": 50,
        "HIGH": 200,
        "MIN_TIME_TO_LOG": 0,
        "MIN_QUERY_COUNT_TO_LOG": 0,
    },
    "DISPLAY_DUPLICATES": None,
    "RESPONSE_HEADER": "X-DjangoQueryCount-Count",
}

# Keys copied verbatim from settings.QUERYCOUNT.
_PLAIN_KEYS = ("IGNORE_REQUEST_PATTERNS", "IGNORE_SQL_PATTERNS", "RESPONSE_HEADER")

QC_SETTINGS: QuerycountSettings = deepcopy(DEFAULTS)


def build_settings(user: dict[str, Any]) -> QuerycountSettings:
    """Merge user-supplied ``QUERYCOUNT`` values over the defaults."""
    merged: dict[str, Any] = dict(deepcopy(DEFAULTS))
    merged.update({key: user[key] for key in _PLAIN_KEYS if key in user})

    # Partial THRESHOLDS are merged with the defaults rather than replacing them.
    merged["THRESHOLDS"] = {**merged["THRESHOLDS"], **user.get("THRESHOLDS", {})}

    if "DISPLAY_DUPLICATES" in user:
        duplicates = user["DISPLAY_DUPLICATES"]
        merged["DISPLAY_DUPLICATES"] = None if duplicates is None else int(duplicates)

    return cast(QuerycountSettings, merged)


def _process_settings(*, setting: str | None = None, **kwargs: Any) -> None:
    """(Re)load ``QC_SETTINGS`` from ``settings.QUERYCOUNT``.

    Connected to ``setting_changed``; ignores changes to other settings.
    """
    if setting is not None and setting != "QUERYCOUNT":
        return
    QC_SETTINGS.update(build_settings(getattr(settings, "QUERYCOUNT", None) or {}))


# Perform initial load of settings, then follow changes made via unit tests, etc.
_process_settings()
setting_changed.connect(_process_settings)
