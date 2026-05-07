# ── Gmail OAuth & Sender Management ───────────────────────────────────────────

.PHONY: gmail-auth
gmail-auth: $(VENV)/bin/activate ## Authenticate with Gmail (opens browser, one-time setup)
	$(PY) run.py --setup

.PHONY: add-sender
add-sender: $(VENV)/bin/activate ## Add a newsletter sender interactively
	$(PY) run.py --add-sender

.PHONY: list-senders
list-senders: $(VENV)/bin/activate ## List all configured newsletter senders
	$(PY) run.py --list-senders

.PHONY: remove-sender
remove-sender: $(VENV)/bin/activate ## Remove a newsletter sender interactively
	$(PY) run.py --remove-sender
