# Setup Guide

This page walks you from a fresh clone to a working digest in the shortest possible path.

---

## Minimum setup (3 steps)

These are the only steps you **must** complete. Everything else has sensible defaults.

### Step 1 — Gmail credentials

You need a one-time OAuth client from Google so AI Signal can read newsletters and send the digest from your account. This takes about 5 minutes.

See [google-credentials.md](google-credentials.md) for the full walkthrough.

Once done, you'll have a file at `credentials/credentials.json`.

### Step 2 — Run Gmail OAuth

```bash
python run.py --setup
# or
make gmail-auth
```

A browser window opens. Log in with the Gmail account you want to use. Click **Allow**.

This creates `credentials/gmail_token.json` — you won't need to do this again unless the token expires.

### Step 3 — Start your LLM and run

Start LM Studio (or Ollama) with any model loaded, then:

```bash
python run.py
# or
make run
```

Check your inbox — the digest email arrives within a few minutes.

> **No LLM?** The pipeline still works without it. Articles are scraped and included in the digest without summaries or importance scores.

---

## Full installation walkthrough

### Clone and install

```bash
git clone https://github.com/yourusername/ai-signal.git
cd ai-signal
make setup          # creates .venv, installs deps, copies .env.example and senders.example.json
```

Or manually:
```bash
python3 -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
cp data/senders.example.json data/senders.json
```

### Install Python (if needed)

AI Signal requires **Python 3.11 or newer**.

```bash
python3 --version
```

If older, install via:
- **macOS**: `brew install python@3.11`
- **Ubuntu/Debian**: `sudo apt install python3.11 python3.11-venv`
- **Windows**: Download from [python.org](https://python.org)
- **Any OS**: Use [pyenv](https://github.com/pyenv/pyenv) — `pyenv install 3.11`

### Configure `.env`

The defaults in `.env.example` work for most setups. The only values you might want to change:

| Variable | When to change |
|----------|---------------|
| `LLM_MODEL` | If using a different model than `google/gemma-4-e4b` |
| `LLM_API_URL` | If LM Studio / Ollama runs on a different port |
| `USER_INTERESTS` | Add keywords matching your interests for a relevance boost |
| `SCRAPER_THREADS` | Lower to `2–3` if you have limited RAM / CPU |

### Check everything works

```bash
make doctor
```

This validates Python version, dependencies, credentials, LLM connectivity, and sender config — and tells you exactly how to fix anything that's missing.

---

## Docker setup

If you'd rather not install Python locally, use Docker.

### Option A — Docker + Ollama (fully containerised)

```bash
cp .env.example .env
# Edit .env: set LLM_API_URL=http://ollama:11434/v1

make docker-ollama-up                  # starts Ollama
make ollama-pull MODEL=gemma3:4b       # downloads the model (~2 GB)
docker compose run --rm app --setup    # Gmail OAuth
make ollama-run                        # run the pipeline
```

### Option B — Docker + LM Studio on host

```bash
cp .env.example .env
# Edit .env: set LLM_API_URL=http://host.docker.internal:1234/v1
# Start LM Studio on your machine

make docker-build
docker compose run --rm app --setup    # Gmail OAuth
make docker-run
```

---

## Scheduling (run every morning)

### macOS / Linux cron

```bash
crontab -e
```

Add this line (runs at 7:30 AM daily, replace the path):
```
30 7 * * * cd /Users/you/ai-signal && .venv/bin/python run.py >> data/logs/cron.log 2>&1
```

### macOS launchd (more reliable than cron on macOS)

Create `~/Library/LaunchAgents/com.ai-signal.plist`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>com.ai-signal</string>
    <key>ProgramArguments</key>
    <array>
        <string>/Users/YOU/ai-signal/.venv/bin/python</string>
        <string>/Users/YOU/ai-signal/run.py</string>
    </array>
    <key>StartCalendarInterval</key>
    <dict>
        <key>Hour</key>
        <integer>7</integer>
        <key>Minute</key>
        <integer>30</integer>
    </dict>
    <key>StandardOutPath</key>
    <string>/Users/YOU/ai-signal/data/logs/launchd.log</string>
    <key>StandardErrorPath</key>
    <string>/Users/YOU/ai-signal/data/logs/launchd.log</string>
</dict>
</plist>
```

Then:
```bash
launchctl load ~/Library/LaunchAgents/com.ai-signal.plist
```

### Docker + cron

Keep Ollama running, schedule the pipeline:
```
30 7 * * * docker compose -f /path/to/ai-signal/docker-compose.yml --profile ollama run --rm app >> /var/log/ai-signal.log 2>&1
```

---

## Next steps

- [Adding newsletter sources](adding-newsletters.md) — how to find sender emails
- [Models and hardware](models-and-hardware.md) — picking the right LLM for your machine
- [Troubleshooting](troubleshooting.md) — common issues and fixes
