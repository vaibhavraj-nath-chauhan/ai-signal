# ── Cleanup ────────────────────────────────────────────────────────────────────

.PHONY: clean
clean: ## Remove venv, caches, and build artefacts (does not touch data/)
	rm -rf $(VENV) __pycache__ .pytest_cache .mypy_cache .ruff_cache htmlcov
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -name "*.pyc" -delete

.PHONY: clean-data
clean-data: ## Delete all runtime data — logs, scraped articles, emails (keeps senders.json)
	rm -rf data/raw_emails data/links data/scraped data/logs data/latest_digest.html
	mkdir -p data/logs data/raw_emails data/links data/scraped
