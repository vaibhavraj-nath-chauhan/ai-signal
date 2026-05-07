# Changelog

All notable changes to AI Signal are documented here.
Format follows [Keep a Changelog](https://keepachangelog.com/en/1.0.0/) and [SemVer](https://semver.org/).

## [1.0.0] — 2025-05-07

The first open-source release. Production-grade scaffolding, security hardening, full documentation set, and Docker support.

### Added
- **Pipeline** — Gmail OAuth, parallel article scraping, local-LLM analysis, HTML digest email, morning brief generation
- **LLM-agnostic** — works with any OpenAI-compatible backend (LM Studio, Ollama, llama.cpp, vLLM, Jan)
- **Docker support** — multi-stage Dockerfile with non-root user, `docker-compose.yml` with optional Ollama profile
- **Pre-flight doctor** — `scripts/doctor.py` validates Python, deps, credentials, LLM connectivity, disk usage, and RAM
- **Disk retention** — `RETENTION_RUNS` env var to keep N most recent runs for debugging (default 0 = no retention)
- **Sectioned Makefile** — topic-grouped targets under `Makefile.d/`: setup, gmail, run, dev, docker, clean
- **Test suite** — 57 unit tests covering sanitiser and link extractor (no credentials or LLM required)
- **Security hardening** — SSRF guard, prompt-injection neutraliser, 5 MB response cap, path-traversal protection
- **Documentation set** — `docs/{index,setup,google-credentials,adding-newsletters,models-and-hardware,troubleshooting}.md`
- **Community files** — `LICENSE` (MIT), `SECURITY.md`, `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, GitHub issue and PR templates

### Changed
- **Credentials moved to `credentials/` folder.** Old locations (`credentials.json` at project root, `data/gmail_token.json`) are still auto-detected — no migration required.
- **LLM env vars renamed** to backend-agnostic names: `LLM_API_URL`, `LLM_MODEL`, `LLM_TIMEOUT`. Old `LM_STUDIO_*` names are honoured as aliases — existing `.env` files continue to work.
- **Docker container runs as non-root user** (`aisignal`, UID 1001).
- **`USER_INTERESTS` default is now empty** (was `"devops"`); set your own keywords in `.env` for relevance boosting.

### Security
- All credentials gitignored under `credentials/*` with explicit allowlist for tracked files (`README.md`, `.gitkeep`).
- Build context excludes secrets and runtime data via tightened `.dockerignore`.
- Documented vulnerability reporting process and OAuth scope rationale in `SECURITY.md`.
