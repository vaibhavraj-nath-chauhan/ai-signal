<div align="center">

# ⚡ AI Signal

**Turn your AI newsletter subscriptions into a single curated digest — fully local, no Paid AI required.**

[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)](https://python.org)
[![Docker Ready](https://img.shields.io/badge/docker-ready-2496ED.svg?logo=docker)](docker-compose.yml)
[![Local LLM](https://img.shields.io/badge/LLM-local%20only-orange.svg)](docs/models-and-hardware.md)
[![Code of Conduct](https://img.shields.io/badge/code%20of%20conduct-Contributor%20Covenant-purple.svg)](CODE_OF_CONDUCT.md)

</div>

---

AI Signal reads AI newsletters from your Gmail inbox, extracts every article link, scrapes the content, analyses it with a **local LLM** of your choice (LM Studio, Ollama, llama.cpp, vLLM — anything OpenAI-compatible), and sends you a ranked HTML digest. Every step runs on your own machine.

```
Gmail API ─▶ extract links ─▶ scrape articles ─▶ local LLM ─▶ HTML email ─▶ Gmail
```

> **Why?** AI newsletters are noisy. Reading 5 of them every morning is 30 minutes you don't have. AI Signal collapses them into one prioritised digest in your inbox by 7 AM.

---

## Table of Contents

- [Features](#features)
- [Quick Start (3 steps)](#quick-start-3-steps)
- [Run modes](#run-modes)
  - [Native Python](#native-python)
  - [Docker + LM Studio](#docker--lm-studio-on-host)
  - [Docker + Ollama (fully containerised)](#docker--ollama-fully-containerised)
- [Configuration](#configuration)
- [Documentation](#documentation)
- [Project structure](#project-structure)
- [CLI reference](#cli-reference)
- [Scheduling](#scheduling)
- [Security](#security)
- [Contributing](#contributing)
- [License](#license)

---

## Features

- 🔒 **Privacy-first** — emails, articles, and analysis all stay on your machine
- 🧠 **Bring your own LLM** — works with LM Studio, Ollama, llama.cpp, vLLM, or any OpenAI-compatible API
- 📊 **Smart ranking** — articles scored 3–5 by importance; your interests give matching articles a boost
- 📁 **Three content sections** — blog articles, product launches, and GitHub repositories
- 🛡️ **Hardened scraper** — SSRF protection, 5 MB response cap, prompt-injection neutralisation
- ⚡ **Parallel scraping** — configurable thread pool with retry/backoff
- 📮 **Resilient Gmail send** — transient DNS / connection drops are retried with backoff so a brief WiFi blip doesn't waste a full pipeline run
- 🐳 **Docker ready** — one-command setup with Ollama, no Python on your host
- 🩺 **Self-diagnosing** — `make doctor` validates every prerequisite and tells you what to fix
- 💾 **Disk-aware** — configurable run retention (default keeps zero, set higher for debugging)

---

## Quick Start (3 steps)

```bash
# 1. Clone and install
git clone https://github.com/yourusername/ai-signal.git && cd ai-signal
make setup

# 2. Add Gmail credentials and authenticate
#    → Follow docs/google-credentials.md (5 min, one-time)
#    → Save the downloaded JSON as credentials/credentials.json
make gmail-auth     # opens browser, click "Allow"

# 3. Start your LLM (LM Studio or Ollama) and run
make run            # digest lands in your inbox
```

If anything breaks, `make doctor` checks every prerequisite and tells you exactly what's wrong.

---

## Run modes

### Native Python

```bash
make setup          # creates .venv, installs deps, copies .env and senders
make gmail-auth     # one-time Gmail OAuth
make run            # full pipeline
```

### Docker + LM Studio on host

Best when you already have LM Studio running with a model loaded.

```bash
cp .env.example .env
# In .env, set:  LLM_API_URL=http://host.docker.internal:1234/v1

make docker-build
docker compose run --rm app --setup    # one-time Gmail OAuth
make docker-run
```

### Docker + Ollama (fully containerised)

No Python or LLM software on your host machine — everything in containers.

```bash
cp .env.example .env
# In .env, set:  LLM_API_URL=http://ollama:11434/v1

make docker-ollama-up                     # starts Ollama
make ollama-pull MODEL=gemma3:4b          # ~2 GB download
docker compose run --rm app --setup       # Gmail OAuth (browser opens on host)
make ollama-run
```

---

## Configuration

The only required file is `credentials/credentials.json` (your Google OAuth client). Everything else has working defaults.

| Variable | Default | Purpose |
|----------|---------|---------|
| `GMAIL_CREDENTIALS_FILE` | `credentials/credentials.json` | Path to Google OAuth client JSON |
| `GMAIL_TOKEN_FILE` | `credentials/gmail_token.json` | Cached OAuth token (auto-created) |
| `SENDERS_FILE` | `data/senders.json` | Newsletter senders to watch (built-in defaults if absent) |
| `LLM_API_URL` | `http://localhost:1234/v1` | OpenAI-compatible LLM endpoint |
| `LLM_MODEL` | `google/gemma-4-e4b` | Model identifier loaded in your LLM server |
| `LLM_TIMEOUT` | `60` | Per-request LLM timeout (seconds) |
| `SCRAPER_THREADS` | `5` | Parallel scraping threads |
| `SCRAPER_TIMEOUT` | `15` | Per-request scrape timeout (seconds) |
| `SCRAPER_MAX_RETRIES` | `2` | Retry attempts per URL |
| `RETENTION_RUNS` | `0` | Keep N most recent previous runs on disk (0 = delete all) |
| `LOG_LEVEL` | `INFO` | `DEBUG` / `INFO` / `WARNING` / `ERROR` |
| `USER_INTERESTS` | _(empty)_ | Comma-separated keywords; matches get +1 importance |

> **Backwards compatibility:** Old `LM_STUDIO_URL` / `LM_STUDIO_MODEL` / `LM_STUDIO_TIMEOUT` env vars still work — they're aliased to the new `LLM_*` names automatically.

### Supported LLM backends

Any server with an OpenAI-compatible `/v1/chat/completions` endpoint works. Set `LLM_API_URL` to:

| Backend | URL | Notes |
|---------|-----|-------|
| **LM Studio** (native) | `http://localhost:1234/v1` | Easiest GUI; load a model in the Local Server tab |
| **Ollama** (native) | `http://localhost:11434/v1` | `ollama serve && ollama pull gemma3:4b` |
| **Ollama** (Docker) | `http://ollama:11434/v1` | Use the bundled compose service |
| **llama.cpp server** | `http://localhost:8080/v1` | `./server -m model.gguf --port 8080` |
| **vLLM** | `http://localhost:8000/v1` | GPU server for high throughput |
| **Jan** | `http://localhost:1337/v1` | LM Studio alternative |

See [docs/models-and-hardware.md](docs/models-and-hardware.md) for model recommendations and hardware requirements.

---

## Documentation

Full guides in [`docs/`](docs/):

| Doc | What's inside |
|-----|--------------|
| [`docs/index.md`](docs/index.md) | Documentation home page with quick links |
| [`docs/setup.md`](docs/setup.md) | Full installation walkthrough, Docker, scheduling |
| [`docs/google-credentials.md`](docs/google-credentials.md) | Step-by-step Google Cloud Console guide |
| [`docs/adding-newsletters.md`](docs/adding-newsletters.md) | Finding sender emails, recommended newsletters |
| [`docs/models-and-hardware.md`](docs/models-and-hardware.md) | Model comparison, RAM requirements, performance benchmarks |
| [`docs/troubleshooting.md`](docs/troubleshooting.md) | Common issues and exact fix commands |

---

## Project structure

```
ai-signal/
├── run.py                       ← pipeline entry point (5 steps)
├── app/
│   ├── gmail_reader.py          ← Gmail OAuth, fetch newsletters
│   ├── link_extractor.py        ← extract, clean, deduplicate, resolve redirects
│   ├── scraper.py               ← parallel scraping with SSRF guard
│   ├── llm_client.py            ← OpenAI-compatible LLM client
│   ├── digest.py                ← HTML email builder + Gmail sender
│   └── sanitizer.py             ← prompt-injection + control-char neutraliser
├── config/
│   └── settings.py              ← all env config + path resolution
├── scripts/
│   └── doctor.py                ← pre-flight prerequisite checker
├── tests/                       ← pytest suite (no creds / no LLM needed)
├── docs/                        ← full documentation set
├── credentials/                 ← OAuth files (gitignored except README)
│   ├── README.md
│   ├── credentials.json         ← (gitignored) Google OAuth client
│   └── gmail_token.json         ← (gitignored) cached access token
├── data/                        ← runtime artefacts (gitignored)
│   ├── raw_emails/{run_id}/
│   ├── links/{run_id}.json
│   ├── scraped/{run_id}/
│   ├── logs/
│   ├── senders.json             ← (gitignored) your newsletter list
│   └── senders.example.json     ← tracked example
├── Makefile                     ← entry point for all dev commands
├── Makefile.d/                  ← topic-grouped make targets
├── Dockerfile
├── docker-compose.yml
└── pyproject.toml
```

---

## CLI reference

| Make target | Equivalent | What it does |
|-------------|------------|-------------|
| `make setup` | — | Create venv, copy .env and senders config from examples |
| `make doctor` | `python scripts/doctor.py` | Validate all prerequisites |
| `make gmail-auth` | `python run.py --setup` | Run Gmail OAuth flow |
| `make run` | `python run.py` | Full pipeline (last 24 h) |
| `make dry-run` | `python run.py --dry-run` | Run without sending email |
| `make run-hours HOURS=48` | `python run.py --hours 48` | Custom look-back window |
| `make resend` | `python run.py --resend` | Re-send the latest saved digest (skips the pipeline) |
| `make add-sender` | `python run.py --add-sender` | Add a newsletter sender |
| `make list-senders` | `python run.py --list-senders` | List configured senders |
| `make remove-sender` | `python run.py --remove-sender` | Remove a sender |
| `make test` | `pytest` | Run the test suite |
| `make check` | — | Lint + format check + type check |
| `make docker-build` | — | Build Docker image |
| `make docker-run` | — | Run pipeline in Docker (LM Studio on host) |
| `make ollama-run` | — | Run pipeline with Ollama backend |
| `make clean` | — | Remove venv, caches |
| `make clean-data` | — | Remove all runtime data (keeps senders.json) |

Run `make help` for the full list grouped by topic.

---

## Scheduling

Run AI Signal automatically every morning. See [docs/setup.md#scheduling](docs/setup.md#scheduling) for full details.

**macOS / Linux cron** — `crontab -e`:
```
30 7 * * * cd /path/to/ai-signal && .venv/bin/python run.py >> data/logs/cron.log 2>&1
```

**Docker** — keep Ollama up, schedule the pipeline:
```
30 7 * * * docker compose -f /path/to/ai-signal/docker-compose.yml \
    --profile ollama run --rm app >> /var/log/ai-signal.log 2>&1
```

### Network resilience

The Gmail send step (in [`app/digest.py`](app/digest.py)) wraps `getProfile`, `send`, and `addLabel` in `_execute_with_retry` — up to 3 attempts with 2s / 4s backoff on these transient errors:

- `socket.gaierror` (DNS lookup failure)
- `http.client.RemoteDisconnected`
- `ConnectionError`, `TimeoutError`
- `httplib2.ServerNotFoundError`

This matters most for scheduled runs: the LLM analysis step can take minutes, during which WiFi may flap or your laptop may sleep-wake. Without retries, the entire pipeline would discard its work at the very last step.

If all 3 attempts fail, the digest HTML preview is still saved to `data/latest_digest.html`. To send it once connectivity is back without re-running the whole pipeline:

```bash
make resend           # or: python run.py --resend
```

This reads `data/latest_digest.html` and emails it directly via Gmail (same retry logic applied).

---

## Security

- **No data leaves your machine** except via your own Gmail account.
- **All credentials are gitignored** under `credentials/` (only README and `.gitkeep` are tracked).
- **SSRF guard** blocks scraping of private IPs and cloud metadata endpoints (RFC-1918, link-local, AWS/GCP metadata).
- **Prompt-injection neutraliser** marks suspicious patterns in scraped content before they reach the LLM.
- **Response size cap** of 5 MB per scraped page prevents memory blow-ups.
- **Read-only OAuth scopes** for fetching; `gmail.send` only used for the digest itself.

See [SECURITY.md](SECURITY.md) for vulnerability reporting and the full security model.

---

## Contributing

Contributions welcome — see [CONTRIBUTING.md](CONTRIBUTING.md) for the dev setup and PR conventions, and [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) for community expectations.

```bash
make install-dev    # runtime + dev dependencies
make test           # run tests
make check          # lint + format + types
```

---

## License

[MIT](LICENSE) — fork it, ship it, sell it. Just keep the copyright notice.

Copyright © 2025 Vaibhavraj Nath Chauhan and AI Signal contributors.
