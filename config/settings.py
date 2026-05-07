"""
Centralised configuration for AI Signal.

Reads `.env` if present; falls back to sane defaults. All paths resolve
relative to the project root (the parent of this file's directory).

Backwards compatibility:
  - Old `LM_STUDIO_*` env vars are still honoured (mapped to `LLM_*`).
  - Legacy credential locations (`credentials.json`, `data/gmail_token.json`)
    are auto-detected if found, so existing installs keep working.
"""

from __future__ import annotations

import logging
import os
from pathlib import Path

from dotenv import load_dotenv

# Project root = parent of config/
ROOT = Path(__file__).parent.parent

load_dotenv(ROOT / ".env")


# ── Path helpers ──────────────────────────────────────────────────────────────

def _resolve_path(env_var: str, primary: str, *legacy: str) -> Path:
    """
    Resolve a path that has a primary location plus legacy fallbacks.

    Order of precedence:
      1. Explicit env var value (relative to project root)
      2. Primary path (if it exists)
      3. Any legacy path that exists
      4. Primary path (even if missing — caller decides what to do)
    """
    env_value = os.getenv(env_var)
    if env_value:
        return ROOT / env_value

    primary_path = ROOT / primary
    if primary_path.exists():
        return primary_path

    for fallback in legacy:
        fb = ROOT / fallback
        if fb.exists():
            return fb

    return primary_path


# ── Directory layout ──────────────────────────────────────────────────────────

DATA_DIR        = ROOT / "data"
RAW_EMAILS_DIR  = DATA_DIR / "raw_emails"
LINKS_DIR       = DATA_DIR / "links"
SCRAPED_DIR     = DATA_DIR / "scraped"
LOGS_DIR        = DATA_DIR / "logs"
CREDENTIALS_DIR = ROOT / "credentials"

for _d in (RAW_EMAILS_DIR, LINKS_DIR, SCRAPED_DIR, LOGS_DIR, CREDENTIALS_DIR):
    _d.mkdir(parents=True, exist_ok=True)


# ── Gmail OAuth ───────────────────────────────────────────────────────────────
# New layout: everything sensitive lives under credentials/
# Legacy: credentials.json at project root, gmail_token.json under data/

GMAIL_CREDENTIALS_FILE = _resolve_path(
    "GMAIL_CREDENTIALS_FILE",
    "credentials/credentials.json",
    "credentials.json",                # legacy fallback
)
GMAIL_TOKEN_FILE = _resolve_path(
    "GMAIL_TOKEN_FILE",
    "credentials/gmail_token.json",
    "data/gmail_token.json",           # legacy fallback
)
GMAIL_SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/gmail.send",
    "https://www.googleapis.com/auth/gmail.labels",
    "https://www.googleapis.com/auth/gmail.modify",
]


# ── Newsletter senders ────────────────────────────────────────────────────────

SENDERS_FILE = ROOT / os.getenv("SENDERS_FILE", "data/senders.json")
DEFAULT_SENDERS = [
    {"email": "dan@tldrnewsletter.com",     "name": "TLDR AI"},
    {"email": "news@daily.therundown.ai",   "name": "The Rundown AI"},
    {"email": "bensbites@substack.com",     "name": "Ben's Bites"},
    {"email": "lazyai@substack.com",        "name": "Lazy AI"},
]


# ── Scraper ───────────────────────────────────────────────────────────────────

SCRAPER_THREADS:     int = int(os.getenv("SCRAPER_THREADS",     "5"))
SCRAPER_TIMEOUT:     int = int(os.getenv("SCRAPER_TIMEOUT",     "15"))
SCRAPER_MAX_RETRIES: int = int(os.getenv("SCRAPER_MAX_RETRIES", "2"))
SCRAPER_USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/120.0.0.0 Safari/537.36"
)


# ── LLM (any OpenAI-compatible backend) ───────────────────────────────────────
# Works with: LM Studio, Ollama, llama.cpp server, vLLM, Jan, etc.
# New env var names take precedence; old LM_STUDIO_* are honoured for compat.

LLM_API_URL: str = os.getenv("LLM_API_URL",
                             os.getenv("LM_STUDIO_URL", "http://localhost:1234/v1"))
LLM_MODEL:   str = os.getenv("LLM_MODEL",
                             os.getenv("LM_STUDIO_MODEL", "google/gemma-4-e4b"))
LLM_TIMEOUT: int = int(os.getenv("LLM_TIMEOUT",
                                 os.getenv("LM_STUDIO_TIMEOUT", "60")))

# Backwards-compatibility aliases — keep existing imports working.
LM_STUDIO_URL     = LLM_API_URL
LM_STUDIO_MODEL   = LLM_MODEL
LM_STUDIO_TIMEOUT = LLM_TIMEOUT


# ── Disk retention ────────────────────────────────────────────────────────────
# How many previous run directories to keep on disk.
#   0  → delete every previous run on each new run (default, smallest disk usage)
#   N  → keep the N most recent previous runs (useful for debugging)

RETENTION_RUNS: int = int(os.getenv("RETENTION_RUNS", "0"))


# ── Logging ───────────────────────────────────────────────────────────────────

LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO").upper()


# ── User interests (relevance boost) ──────────────────────────────────────────

USER_INTERESTS: list[str] = [
    i.strip().lower()
    for i in os.getenv("USER_INTERESTS", "").split(",")
    if i.strip()
]


# ── Logger factory ────────────────────────────────────────────────────────────

def get_logger(name: str) -> logging.Logger:
    """Return a logger that writes to console AND data/logs/<name>.log."""
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger  # already configured in this process

    logger.setLevel(getattr(logging, LOG_LEVEL, logging.INFO))

    fmt = logging.Formatter(
        "%(asctime)s  %(levelname)-8s  %(name)s — %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    ch = logging.StreamHandler()
    ch.setFormatter(fmt)
    logger.addHandler(ch)

    fh = logging.FileHandler(LOGS_DIR / f"{name}.log", encoding="utf-8")
    fh.setFormatter(fmt)
    logger.addHandler(fh)

    return logger
