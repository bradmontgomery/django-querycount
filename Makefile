DJANGO_VERSIONS ?= 5.2 6.0 6.1

.PHONY: help install test lint format typecheck matrix build check clean

help:  ## Show available targets
	@grep -E '^[a-z-]+:.*##' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*## "}; {printf "  %-10s %s\n", $$1, $$2}'

install:  ## Create the dev virtualenv from uv.lock
	uv sync --locked

test:  ## Run the test suite with coverage (fails under 90%)
	uv run pytest

lint:  ## Lint and check formatting with ruff
	uv run ruff check .
	uv run ruff format --check .

format:  ## Auto-format and auto-fix with ruff
	uv run ruff format .
	uv run ruff check --fix .

typecheck:  ## Type-check the package with ty
	uv run ty check querycount

matrix:  ## Run tests against each supported Django version
	@set -e; for v in $(DJANGO_VERSIONS); do \
		echo "=== Django $$v ==="; \
		uv sync --locked --quiet; \
		uv pip install --quiet "django~=$$v.0"; \
		uv run --no-sync python -c "import django; print('django', django.get_version())"; \
		uv run --no-sync pytest -q; \
	done; \
	uv sync --locked --quiet

build:  ## Build sdist + wheel and validate metadata
	rm -rf dist
	uv build
	uv run --with twine twine check dist/*

check: lint typecheck test  ## Lint, type-check, and test

clean:  ## Remove build and test artifacts
	rm -rf dist build .pytest_cache .ruff_cache .coverage htmlcov
