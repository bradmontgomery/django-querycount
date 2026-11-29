History
-------

1.0.0
+++++

**Breaking changes**

- Requires Python 3.12+ and Django 5.2+ (tested on Django 5.2, 6.0, and 6.1).
- Removed the legacy ``QUERYCOUNT_THRESHOLDS`` setting. Use ``QUERYCOUNT['THRESHOLDS']``.
- Removed the legacy ``QUERYCOUNT['IGNORE_PATTERNS']`` setting. It was already
  silently ignored; use ``QUERYCOUNT['IGNORE_REQUEST_PATTERNS']``.
- The middleware raises ``MiddlewareNotUsed`` when ``DEBUG`` is off, instead
  of staying in the chain and doing nothing.
- Internal helpers changed. ``print_num_queries()`` and the ``_stats_table``-style
  methods are replaced by module-level functions in ``querycount.middleware``.

**Fixed**

- Thread safety: per-request state is stored on the request, not on the
  shared middleware instance, so concurrent requests no longer corrupt each
  other's counts.
- N+1 normalization of ``WHERE`` clauses with a trailing ``ORDER BY`` /
  ``GROUP BY`` / ``HAVING`` / ``LIMIT``. The replacement string was broken
  and the regex was too greedy.
- Queries that ran before the middleware (the REQUEST phase) were counted
  twice and reported as duplicates.
- Duplicate counts no longer leak across database aliases.
- Read/write detection is case-insensitive, and a write containing a
  sub-``SELECT`` is no longer counted as a read.
- Settings reset to their defaults when ``QUERYCOUNT`` changes (e.g. after
  ``override_settings``), and a partial ``THRESHOLDS`` dict merges with the
  defaults.

**Changed**

- Packaging moved from ``setup.py`` to ``pyproject.toml`` (hatchling), and
  ``Django>=5.2`` is declared as a dependency.
- Type hints throughout, and ships ``py.typed``.
- Tests moved out of the installed package into ``tests/``, run with pytest
  (100% coverage). Added a ``Makefile`` and GitHub Actions CI.

0.8.3
+++++

- Include querystring in host output (`PR #17 <https://github.com/bradmontgomery/django-querycount/pull/17>`_)

0.8.2
+++++

- Fixed statistics duplicate count.
- Fixed version (again).
- Fixed project url.

0.8.1
+++++

- Fixed internal version

0.8.0
+++++

- Improved duplicate detection caused by N+1 conditions.

0.7.0
+++++

- Introduced the ``RESPONSE_HEADER`` setting in `PR #15 <https://github.com/bradmontgomery/django-querycount/pull/15>`_. Thanks @LifeCoder45!

0.6.0
+++++

- Fixed Issue #14 so that running tests doesn't result in ``AttributeError: 'QueryCountMiddleware' object has no attribute 'get_response'``.
- Removed the `test_app` and replaced existing tests with very simple smoke tests.

0.5.0
+++++

- Added support for Django 1.10 Middleware.

0.4.2
+++++

- Fixed an issue that may cause an exception if we got a `None` value for the sql query.

0.4.1
+++++

- Fixed an issue where previous request's queries didn't get reset.
- Minor output formatting

0.4.0
+++++

- Included a count for duplicate sql queries. (`issue #7 <https://github.com/bradmontgomery/django-querycount/issues/7>`_)
- Included a new setting option, ``DISPLAY_DUPLICATES`` to control how many
  duplicate queries are printed in the shell.


0.3.0
+++++

- Added `IGNORE_SQL_PATTERNS`. `PR #6 <https://github.com/bradmontgomery/django-querycount/pull/6>`_. Thanks @GitFree
- Changed `IGNORE_PATTERNS` setting to `IGNORE_REQUEST_PATTERNS` (but still
  support the old setting)

0.2.0
+++++

- Added an `IGNORE_PATTERNS` setting and ability to ignore certain http requests.
- Slight project reorganization.

0.1.1
+++++

- Minor update to dynamically put version number in setup.py

0.1.0
+++++

- Added "elapsed" and "query count" log thresholds. `PR #4 <https://github.com/bradmontgomery/django-querycount/pull/4>`_. Thanks @alonisser

0.0.0
+++++

- Initial version. Huge thanks to @mrrrgn for making this look like a real project.
