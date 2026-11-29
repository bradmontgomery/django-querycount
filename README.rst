Django Querycount
=================

|version| |license| |ci|

A middleware that prints DB query counts in Django's runserver console output.
Originally inspired by a blog post by David Szotten.

|screenshot|


Requirements
------------

- Python 3.12+
- Django 5.2+ (tested on Django 5.2, 6.0, and 6.1)


Installation
------------

::

    pip install django-querycount

Add ``querycount.middleware.QueryCountMiddleware`` to your ``MIDDLEWARE``.

django-querycount only runs when ``DEBUG = True``. When ``DEBUG`` is off, the
middleware raises Django's ``MiddlewareNotUsed`` and is removed from the
middleware chain.


Output
------

For each request, the console shows a table with one row per database alias
and phase:

``REQU`` (request)
    Queries that ran *before* the request reached this middleware (e.g. in
    middleware listed earlier in ``MIDDLEWARE``).
``RESP`` (response)
    Queries that ran after that point: views, templates, and later middleware.

Each row shows reads, writes, totals, and *duplicates*: queries that ran more
than once. Integer ids in ``WHERE`` clauses are normalized, so N+1 query
patterns show up as duplicates.


Settings
--------

All settings live in a single ``QUERYCOUNT`` dict. Any key you leave out keeps
its default. The defaults are::

    QUERYCOUNT = {
        'THRESHOLDS': {
            'MEDIUM': 50,
            'HIGH': 200,
            'MIN_TIME_TO_LOG': 0,
            'MIN_QUERY_COUNT_TO_LOG': 0
        },
        'IGNORE_REQUEST_PATTERNS': [],
        'IGNORE_SQL_PATTERNS': [],
        'DISPLAY_DUPLICATES': None,
        'RESPONSE_HEADER': 'X-DjangoQueryCount-Count'
    }

``THRESHOLDS``
    ``MEDIUM`` and ``HIGH`` set how many queries count as medium or high,
    which controls the color-coded output. Output is only printed when the
    request took at least ``MIN_TIME_TO_LOG`` seconds *and* ran at least
    ``MIN_QUERY_COUNT_TO_LOG`` queries. You can supply only the keys you want
    to change; the rest keep their defaults.

``IGNORE_REQUEST_PATTERNS``
    A list of regex patterns matched against each request's path. Matching
    requests are skipped. For example, to bypass the middleware for the admin::

        QUERYCOUNT = {
            'IGNORE_REQUEST_PATTERNS': [r'^/admin/']
        }

``IGNORE_SQL_PATTERNS``
    A list of regex patterns. SQL queries that match are left out of the
    counts. For example, to ignore django-silk's own queries::

        QUERYCOUNT = {
            'IGNORE_SQL_PATTERNS': [r'silk_']
        }

``DISPLAY_DUPLICATES``
    Controls how many of the most common duplicate queries are printed. When
    ``None`` (the default), duplicate queries are not printed. Otherwise this
    should be an integer. For example, to always print the 5 most duplicated
    queries::

        QUERYCOUNT = {
            'DISPLAY_DUPLICATES': 5,
        }

``RESPONSE_HEADER``
    The name of a response header that holds the total number of queries
    executed. Set it to ``None`` to disable the header::

        QUERYCOUNT = {
            'RESPONSE_HEADER': None
        }

Removed in 1.0.0
~~~~~~~~~~~~~~~~

These settings are no longer read:

- ``QUERYCOUNT_THRESHOLDS``: use ``QUERYCOUNT['THRESHOLDS']``.
- ``QUERYCOUNT['IGNORE_PATTERNS']``: use ``QUERYCOUNT['IGNORE_REQUEST_PATTERNS']``.


Development
-----------

This project uses `uv <https://docs.astral.sh/uv/>`_ and a ``Makefile``::

    make install    # create the dev virtualenv from uv.lock
    make check      # lint (ruff) + type-check (ty) + tests with coverage
    make test       # pytest (fails below 90% coverage)
    make matrix     # run the tests against Django 5.2, 6.0, and 6.1
    make format     # auto-format and auto-fix with ruff
    make build      # build sdist + wheel and run twine check

The tests live in ``tests/`` and use ``tests/settings.py``, so you don't need a
Django project to run them. GitHub Actions runs the full Python × Django matrix
on every push and pull request.


Contributing
------------

Bug fixes and new features are welcome! Fork this project and send a Pull
Request to have your work included. Please run ``make check`` first, and add
yourself to ``AUTHORS.rst``.


License
-------

This code is distributed under the terms of the MIT license. See
``LICENSE.txt``.


.. |version| image:: https://img.shields.io/pypi/v/django-querycount.svg?style=flat-square
    :alt: Current Release
    :target: https://pypi.org/project/django-querycount/

.. |license| image:: https://img.shields.io/pypi/l/django-querycount.svg?style=flat-square
    :alt: License
    :target: https://pypi.org/project/django-querycount/

.. |ci| image:: https://github.com/bradmontgomery/django-querycount/actions/workflows/ci.yml/badge.svg
    :alt: CI
    :target: https://github.com/bradmontgomery/django-querycount/actions/workflows/ci.yml

.. |screenshot| image:: https://raw.githubusercontent.com/bradmontgomery/django-querycount/main/screenshot.png
    :alt: django-querycount in action
