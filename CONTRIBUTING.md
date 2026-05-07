# Contributing to AI Signal

Thanks for your interest in contributing. This project values clean, focused changes over sprawling PRs.

## Dev Setup

```bash
git clone https://github.com/yourusername/ai-signal.git
cd ai-signal
make install-dev
make setup          # copies .env.example → .env and senders.example.json → senders.json
```

Save your OAuth client JSON as `credentials/credentials.json` (see [docs/google-credentials.md](docs/google-credentials.md)), then:

```bash
make gmail-auth     # opens browser for OAuth
make dry-run        # verify the pipeline runs end-to-end
```

## Running Tests

```bash
make test           # all tests
make test-cov       # with coverage
```

Tests in `tests/` do not need Gmail credentials or LM Studio running — they target pure logic in `app/sanitizer.py`, `app/link_extractor.py`, and `config/settings.py`.

## Code Style

```bash
make format         # black auto-format
make lint           # ruff checks
make typecheck      # mypy
make check          # all three
```

All three checks must pass before a PR is merged.

## Module Conventions

- All config comes from `config/settings.py` — never hardcode paths or env reads in app modules.
- Every module creates its logger via `from config.settings import get_logger` at the top level.
- Graceful degradation is preferred over hard failures — if one article fails to scrape, the pipeline continues.
- Security matters: anything touching external HTTP requests must go through `scraper.py` with the SSRF guard in place.

## What Makes a Good PR

- One focused change per PR.
- Tests for any new logic in `app/`.
- Update `CHANGELOG.md` under an `[Unreleased]` section.
- Keep the LLM prompt contract stable — changes to `llm_client.py` output fields affect `digest.py`.

## Reporting Bugs

Open a GitHub issue with:
- Your OS and Python version
- The command you ran
- The log output (check `data/logs/`)
- Whether LM Studio / Ollama was running

For security issues, see [SECURITY.md](SECURITY.md).
