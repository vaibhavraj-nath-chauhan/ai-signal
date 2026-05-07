# ── Setup & Installation ───────────────────────────────────────────────────────

.PHONY: install
install: $(VENV)/bin/activate ## Install runtime dependencies into venv

$(VENV)/bin/activate: requirements.txt
	$(PYTHON) -m venv $(VENV)
	$(PIP) install --upgrade pip
	$(PIP) install -r requirements.txt
	@touch $(VENV)/bin/activate

.PHONY: install-dev
install-dev: $(VENV)/bin/activate ## Install runtime + dev dependencies (tests, lint, types)
	$(PIP) install -r requirements-dev.txt

.PHONY: setup
setup: install ## First-time setup: venv + .env + senders.json + folders
	@echo ""
	@echo "  ── Creating .env from template ────────────────────"
	@if [ ! -f .env ]; then \
		cp .env.example .env; \
		echo "  ✓ Created .env  (open it to customise settings)"; \
	else \
		echo "  · .env already exists, skipping"; \
	fi
	@echo ""
	@echo "  ── Creating data/senders.json from template ───────"
	@if [ ! -f data/senders.json ]; then \
		cp data/senders.example.json data/senders.json; \
		echo "  ✓ Created data/senders.json"; \
	else \
		echo "  · data/senders.json already exists, skipping"; \
	fi
	@echo ""
	@echo "  ── Creating runtime directories ───────────────────"
	@mkdir -p data/logs data/raw_emails data/links data/scraped credentials
	@echo "  ✓ data/{logs,raw_emails,links,scraped} ready"
	@echo "  ✓ credentials/ ready"
	@echo ""
	@echo "  ────────────────────────────────────────────────────"
	@echo "  Next steps:"
	@echo "    1. Save your OAuth client JSON as credentials/credentials.json"
	@echo "       (see docs/google-credentials.md for the 5-min walkthrough)"
	@echo "    2. Run: make gmail-auth"
	@echo "    3. Run: make doctor   ← validates everything is ready"
	@echo "  ────────────────────────────────────────────────────"

.PHONY: doctor
doctor: $(VENV)/bin/activate ## Validate all prerequisites — run this if something isn't working
	@$(PY) scripts/doctor.py
