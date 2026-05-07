# ── Pipeline Execution ─────────────────────────────────────────────────────────

.PHONY: run
run: $(VENV)/bin/activate ## Run the full pipeline (fetch → scrape → analyse → send email)
	$(PY) run.py

.PHONY: dry-run
dry-run: $(VENV)/bin/activate ## Run pipeline without sending email (saves digest to data/latest_digest.html)
	$(PY) run.py --dry-run

.PHONY: run-hours
run-hours: $(VENV)/bin/activate ## Run pipeline over a custom window (usage: make run-hours HOURS=48)
	$(PY) run.py --hours $(HOURS)
