# ── AI Signal — Makefile ───────────────────────────────────────────────────────
#
# Targets are split into topic files under make/:
#
#   Makefile.d/setup.mk   — install, setup, doctor
#   Makefile.d/gmail.mk   — gmail-auth, add/list/remove-sender
#   Makefile.d/run.mk     — run, dry-run, run-hours
#   Makefile.d/dev.mk     — test, lint, format, typecheck, check
#   Makefile.d/docker.mk  — docker-build, docker-run, ollama-*
#   Makefile.d/clean.mk   — clean, clean-data
#
# Run 'make' or 'make help' to see all available targets.
# ──────────────────────────────────────────────────────────────────────────────

.DEFAULT_GOAL := help

PYTHON := python3
VENV   := .venv
PIP    := $(VENV)/bin/pip
PY     := $(VENV)/bin/python

include Makefile.d/setup.mk
include Makefile.d/gmail.mk
include Makefile.d/run.mk
include Makefile.d/dev.mk
include Makefile.d/docker.mk
include Makefile.d/clean.mk

# ── Help (auto-generated from ## comments in all included files) ───────────────
.PHONY: help
help:
	@echo ""
	@echo "  Usage: make <target>"
	@echo ""
	@echo "  Setup"
	@grep -hE '^(install|install-dev|setup|doctor):.*?## .*$$' $(MAKEFILE_LIST) \
		| awk 'BEGIN {FS = ":.*?## "}; {printf "    \033[36m%-22s\033[0m %s\n", $$1, $$2}'
	@echo ""
	@echo "  Gmail"
	@grep -hE '^(gmail-auth|add-sender|list-senders|remove-sender):.*?## .*$$' $(MAKEFILE_LIST) \
		| awk 'BEGIN {FS = ":.*?## "}; {printf "    \033[36m%-22s\033[0m %s\n", $$1, $$2}'
	@echo ""
	@echo "  Pipeline"
	@grep -hE '^(run|dry-run|run-hours):.*?## .*$$' $(MAKEFILE_LIST) \
		| awk 'BEGIN {FS = ":.*?## "}; {printf "    \033[36m%-22s\033[0m %s\n", $$1, $$2}'
	@echo ""
	@echo "  Development"
	@grep -hE '^(test|test-cov|lint|format|format-check|typecheck|check):.*?## .*$$' $(MAKEFILE_LIST) \
		| awk 'BEGIN {FS = ":.*?## "}; {printf "    \033[36m%-22s\033[0m %s\n", $$1, $$2}'
	@echo ""
	@echo "  Docker & Ollama"
	@grep -hE '^(docker-build|docker-run|docker-run-dry|docker-ollama-up|docker-ollama-down|ollama-pull|ollama-run):.*?## .*$$' $(MAKEFILE_LIST) \
		| awk 'BEGIN {FS = ":.*?## "}; {printf "    \033[36m%-22s\033[0m %s\n", $$1, $$2}'
	@echo ""
	@echo "  Cleanup"
	@grep -hE '^(clean|clean-data):.*?## .*$$' $(MAKEFILE_LIST) \
		| awk 'BEGIN {FS = ":.*?## "}; {printf "    \033[36m%-22s\033[0m %s\n", $$1, $$2}'
	@echo ""
