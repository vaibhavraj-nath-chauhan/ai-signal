# ── Testing, Linting & Type-checking ──────────────────────────────────────────

.PHONY: test
test: install-dev ## Run the test suite
	$(VENV)/bin/pytest

.PHONY: test-cov
test-cov: install-dev ## Run tests with line-level coverage report
	$(VENV)/bin/pytest --cov=app --cov=config --cov-report=term-missing

.PHONY: lint
lint: install-dev ## Lint with ruff
	$(VENV)/bin/ruff check app/ config/ run.py tests/

.PHONY: format
format: install-dev ## Auto-format all code with black
	$(VENV)/bin/black app/ config/ run.py tests/

.PHONY: format-check
format-check: install-dev ## Check formatting without modifying files
	$(VENV)/bin/black --check app/ config/ run.py tests/

.PHONY: typecheck
typecheck: install-dev ## Run mypy static type checker
	$(VENV)/bin/mypy app/ config/ run.py

.PHONY: check
check: lint format-check typecheck ## Run all quality checks (lint + format + types)
