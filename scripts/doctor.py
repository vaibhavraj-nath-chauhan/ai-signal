#!/usr/bin/env python3
"""
AI Signal — Pre-flight Doctor
Checks every prerequisite and tells you exactly what to fix.

Usage:
    python scripts/doctor.py
    make doctor
"""

from __future__ import annotations

import http.client
import json
import platform
import sys
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).parent.parent
PASS  = "\033[32m✔\033[0m"
FAIL  = "\033[31m✖\033[0m"
WARN  = "\033[33m⚠\033[0m"
INFO  = "\033[36mℹ\033[0m"

issues: list[str] = []


def ok(msg: str) -> None:
    print(f"  {PASS}  {msg}")


def fail(msg: str, fix: str) -> None:
    print(f"  {FAIL}  {msg}")
    print(f"       {fix}")
    issues.append(msg)


def warn(msg: str, hint: str = "") -> None:
    print(f"  {WARN}  {msg}")
    if hint:
        print(f"       {hint}")


def info(msg: str) -> None:
    print(f"  {INFO}  {msg}")


# ── 1. Python version ─────────────────────────────────────────────────────────

def check_python() -> None:
    print("\n── Python ───────────────────────────────────────────────")
    v = sys.version_info
    ver = f"{v.major}.{v.minor}.{v.micro}"
    if v >= (3, 11):
        ok(f"Python {ver}")
    else:
        fail(
            f"Python {ver} is too old (need 3.11+)",
            "Download from https://python.org or use pyenv: pyenv install 3.11"
        )


# ── 2. Dependencies ───────────────────────────────────────────────────────────

def check_dependencies() -> None:
    print("\n── Dependencies ─────────────────────────────────────────")
    missing = []
    for pkg in ("google.oauth2", "googleapiclient", "requests",
                "trafilatura", "bs4", "dotenv"):
        try:
            __import__(pkg.split(".")[0])
        except ImportError:
            missing.append(pkg)

    if missing:
        fail(
            f"Missing packages: {', '.join(missing)}",
            "Run: pip install -r requirements.txt  (or: make install)"
        )
    else:
        ok("All runtime packages installed")


# ── 3. Gmail credentials ──────────────────────────────────────────────────────
# Look in primary location (credentials/) first, then legacy (project root).

_CREDS_CANDIDATES = (
    ROOT / "credentials" / "credentials.json",
    ROOT / "credentials.json",            # legacy
)
_TOKEN_CANDIDATES = (
    ROOT / "credentials" / "gmail_token.json",
    ROOT / "data" / "gmail_token.json",   # legacy
)


def _first_existing(paths) -> Path | None:
    for p in paths:
        if p.exists():
            return p
    return None


def check_credentials() -> None:
    print("\n── Gmail Credentials ────────────────────────────────────")
    creds_path = _first_existing(_CREDS_CANDIDATES)
    if not creds_path:
        fail(
            "credentials.json not found in credentials/",
            "Follow docs/google-credentials.md to create it.\n"
            "       Save the downloaded JSON as: credentials/credentials.json"
        )
        return

    try:
        data = json.loads(creds_path.read_text())
        key = "installed" if "installed" in data else "web"
        if key in data and "client_id" in data[key]:
            rel = creds_path.relative_to(ROOT)
            cid = data[key]['client_id'][:20]
            ok(f"{rel} found  (client_id: {cid}…)")
            if creds_path.name == "credentials.json" and creds_path.parent == ROOT:
                info("Using legacy location — consider moving to credentials/credentials.json")
        else:
            fail(
                f"{creds_path.relative_to(ROOT)} exists but looks malformed",
                "Re-download the OAuth JSON from Google Cloud Console."
            )
    except json.JSONDecodeError:
        fail(
            f"{creds_path.relative_to(ROOT)} is not valid JSON",
            "Re-download the file from Google Cloud Console."
        )


# ── 4. Gmail token ────────────────────────────────────────────────────────────

def check_gmail_token() -> None:
    print("\n── Gmail Auth Token ─────────────────────────────────────")
    token_path = _first_existing(_TOKEN_CANDIDATES)
    if not token_path:
        warn(
            "Gmail token not found — you haven't authenticated yet",
            "Run: python run.py --setup   (or: make gmail-auth)\n"
            "       The token will be saved to credentials/gmail_token.json"
        )
        return

    try:
        data = json.loads(token_path.read_text())
        rel = token_path.relative_to(ROOT)
        if "token" in data or "access_token" in data:
            ok(f"{rel} exists (auto-refreshes on each run)")
        else:
            warn(
                f"{rel} exists but may be incomplete",
                f"If auth fails, delete it and re-run: rm {rel} && python run.py --setup"
            )
    except json.JSONDecodeError:
        rel = token_path.relative_to(ROOT)
        fail(
            f"{rel} is corrupt",
            f"Delete and re-authenticate: rm {rel} && python run.py --setup"
        )


# ── 5. Senders ────────────────────────────────────────────────────────────────

def check_senders() -> None:
    print("\n── Newsletter Senders ───────────────────────────────────")
    senders_path = ROOT / "data" / "senders.json"
    if not senders_path.exists():
        info("data/senders.json not found — built-in defaults will be used")
        info("Default senders: TLDR AI, The Rundown AI, Ben's Bites, Lazy AI")
        info("To customise: cp data/senders.example.json data/senders.json")
        return

    try:
        senders = json.loads(senders_path.read_text())
        if not isinstance(senders, list) or len(senders) == 0:
            warn(
                "senders.json is empty",
                "Run: python run.py --add-sender  to add a newsletter source"
            )
        else:
            ok(f"{len(senders)} sender(s) configured:")
            for s in senders:
                name  = s.get("name", "?")
                email = s.get("email", "?")
                print(f"       • {name} <{email}>")
    except json.JSONDecodeError:
        fail(
            "data/senders.json is corrupt",
            "Fix the JSON or delete it to use built-in defaults."
        )


# ── 6. LLM endpoint ───────────────────────────────────────────────────────────

def check_llm() -> None:
    print("\n── LLM Endpoint ─────────────────────────────────────────")

    # Load .env if present (minimal — don't import the full settings module)
    # New names take precedence; old LM_STUDIO_* still honoured.
    env_file = ROOT / ".env"
    llm_url   = "http://localhost:1234/v1"
    llm_model = "google/gemma-4-e4b"
    if env_file.exists():
        env_vars: dict[str, str] = {}
        for line in env_file.read_text().splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, _, v = line.partition("=")
                env_vars[k.strip()] = v.strip().strip('"').strip("'")
        llm_url   = env_vars.get("LLM_API_URL") or env_vars.get("LM_STUDIO_URL")   or llm_url
        llm_model = env_vars.get("LLM_MODEL")   or env_vars.get("LM_STUDIO_MODEL") or llm_model

    parsed = urlparse(llm_url)
    host = parsed.hostname or "localhost"
    port = parsed.port or 1234
    path = "/v1/models"

    info(f"Checking {llm_url}  (model: {llm_model})")
    try:
        conn = http.client.HTTPConnection(host, port, timeout=5)
        conn.request("GET", path)
        resp = conn.getresponse()
        body = resp.read().decode(errors="replace")

        if resp.status == 200:
            try:
                models = json.loads(body).get("data", [])
                model_ids = [m.get("id", "?") for m in models]
                ok(f"LLM server reachable — {len(model_ids)} model(s) loaded")
                for mid in model_ids:
                    print(f"       • {mid}")
                if not any(llm_model.lower() in mid.lower() for mid in model_ids):
                    warn(
                        f"Configured model '{llm_model}' not found in loaded models",
                        "Load the model in LM Studio / Ollama, or set LLM_MODEL in .env"
                    )
            except json.JSONDecodeError:
                ok("LLM server reachable (could not parse model list)")
        else:
            warn(f"LLM server replied with HTTP {resp.status}", "Check your LM Studio / Ollama logs")
    except OSError:
        warn(
            f"LLM server not reachable at {llm_url}",
            "The pipeline will run without analysis — start LM Studio or Ollama first.\n"
            "       See docs/models-and-hardware.md for options."
        )
    finally:
        try:
            conn.close()
        except Exception:
            pass


# ── 7. .env file ──────────────────────────────────────────────────────────────

def check_env() -> None:
    print("\n── Configuration (.env) ─────────────────────────────────")
    env_path = ROOT / ".env"
    if not env_path.exists():
        info(".env not found — built-in defaults are active")
        info("Copy .env.example to .env to customise settings.")
    else:
        ok(".env found")


# ── 8. Disk usage ─────────────────────────────────────────────────────────────

def check_disk_usage() -> None:
    print("\n── Disk Usage ───────────────────────────────────────────")

    data_dir = ROOT / "data"
    if not data_dir.exists():
        info("data/ not yet created")
        return

    def _du(path: Path) -> int:
        if not path.exists():
            return 0
        return sum(p.stat().st_size for p in path.rglob("*") if p.is_file())

    raw_size     = _du(data_dir / "raw_emails")
    scraped_size = _du(data_dir / "scraped")
    links_size   = _du(data_dir / "links")
    logs_size    = _du(data_dir / "logs")
    total        = raw_size + scraped_size + links_size + logs_size

    def _fmt(n: int) -> str:
        for unit in ("B", "KB", "MB", "GB"):
            if n < 1024:
                return f"{n:.1f} {unit}"
            n /= 1024
        return f"{n:.1f} TB"

    raw_runs     = sum(1 for p in (data_dir / "raw_emails").iterdir() if p.is_dir()) if (data_dir / "raw_emails").exists() else 0
    scraped_runs = sum(1 for p in (data_dir / "scraped").iterdir()    if p.is_dir()) if (data_dir / "scraped").exists()    else 0

    info(f"Total runtime data: {_fmt(total)}")
    info(f"  raw_emails: {_fmt(raw_size)}  ({raw_runs} run(s))")
    info(f"  scraped:    {_fmt(scraped_size)}  ({scraped_runs} run(s))")
    info(f"  links:      {_fmt(links_size)}")
    info(f"  logs:       {_fmt(logs_size)}")

    # Read RETENTION_RUNS from .env
    retention = "0"
    env_file = ROOT / ".env"
    if env_file.exists():
        for line in env_file.read_text().splitlines():
            if line.strip().startswith("RETENTION_RUNS="):
                retention = line.split("=", 1)[1].strip().strip('"')
                break
    info(f"Retention policy: keep last {retention} runs (RETENTION_RUNS={retention})")

    if total > 500 * 1024 * 1024:
        warn(
            f"Runtime data exceeds 500 MB",
            "Run 'make clean-data' to reclaim disk, or lower RETENTION_RUNS in .env"
        )


# ── 9. System info ────────────────────────────────────────────────────────────

def show_system_info() -> None:
    print("\n── System ───────────────────────────────────────────────")
    info(f"OS: {platform.system()} {platform.release()} ({platform.machine()})")

    try:
        import psutil  # type: ignore
        ram_gb = psutil.virtual_memory().total / 1_073_741_824
        ok(f"RAM: {ram_gb:.1f} GB")
        if ram_gb < 6:
            warn(
                "Less than 6 GB RAM detected",
                "A 4B model needs ~6 GB RAM (CPU mode). Consider a smaller model or enable GPU offloading."
            )
        elif ram_gb < 8:
            info("8–16 GB RAM: use a 4B model (gemma3:4b / gemma-4-e4b)")
        elif ram_gb < 16:
            info("16 GB RAM: comfortable with 7–8B models")
        else:
            info("16 GB+ RAM: you can run 12B models comfortably")
    except ImportError:
        info("Install psutil to see RAM info: pip install psutil")


# ── Main ──────────────────────────────────────────────────────────────────────

def main() -> None:
    print()
    print("╔══════════════════════════════════════════════════════╗")
    print("║           ⚡ AI Signal — Pre-flight Doctor           ║")
    print("╚══════════════════════════════════════════════════════╝")

    check_python()
    check_dependencies()
    check_env()
    check_credentials()
    check_gmail_token()
    check_senders()
    check_llm()
    check_disk_usage()
    show_system_info()

    print()
    print("─" * 56)
    if issues:
        print(f"  {FAIL}  {len(issues)} issue(s) need attention:")
        for issue in issues:
            print(f"       • {issue}")
        print()
        print("  Fix the issues above, then re-run: make doctor")
        sys.exit(1)
    else:
        print(f"  {PASS}  All checks passed — you're good to run: make run")
    print()


if __name__ == "__main__":
    main()
