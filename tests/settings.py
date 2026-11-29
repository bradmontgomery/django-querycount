"""Minimal Django settings used to run the querycount test suite."""

SECRET_KEY = "querycount-tests-not-secret"
DEBUG = True
USE_TZ = True

DATABASES = {
    "default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"},
    "other": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"},
}

INSTALLED_APPS = ["django.contrib.contenttypes"]
MIDDLEWARE: list[str] = []
ROOT_URLCONF = "tests.urls"
