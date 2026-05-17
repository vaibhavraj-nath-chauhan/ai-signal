#!/usr/bin/env python3
"""
AI Signal — Pipeline Runner

Flow:
  1. Clean previous run data
  2. Fetch newsletter emails from Gmail  →  data/raw_emails/{run_id}/
  3. Extract + clean all links           →  data/links/{run_id}.json
  4. Scrape every valid article          →  data/scraped/{run_id}/
  5. Analyse with local LLM (LM Studio)
  6. Send digest email

Usage:
  python run.py                   # Full pipeline (last 24h)
  python run.py --setup           # First-time Gmail auth
  python run.py --dry-run         # Fetch + extract only, no scraping
  python run.py --hours 48        # Look back further
  python run.py --resend          # Re-send the latest saved digest (no pipeline)
  python run.py --add-sender      # Add a newsletter source
  python run.py --remove-sender   # Remove a newsletter source
  python run.py --list-senders    # Show configured sources
"""

from __future__ import annotations

import argparse
import datetime
import shutil
import sys

from config.settings import (
    DATA_DIR,
    GMAIL_CREDENTIALS_FILE,
    GMAIL_TOKEN_FILE,
    LINKS_DIR,
    LLM_API_URL,
    LLM_MODEL,
    LOGS_DIR,
    RAW_EMAILS_DIR,
    RETENTION_RUNS,
    SCRAPED_DIR,
    get_logger,
)
from app.gmail_reader import (
    add_sender,
    fetch_newsletters,
    get_gmail_service,
    get_senders,
    remove_sender,
)
from app.link_extractor import extract_links_from_emails, save_links
from app.scraper import scrape_links
from app.llm_client import is_available as llm_available, analyze_articles, rerank_articles, generate_morning_brief
from app.digest import generate_html_email, send_digest_email

log = get_logger("run")


# ── Helpers ───────────────────────────────────────────────────────────────────

def _make_run_id() -> str:
    return datetime.datetime.now().strftime("%Y%m%d_%H%M%S")


def _banner(run_id: str) -> None:
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    print()
    print("═" * 58)
    print(f"  ⚡ AI Signal Pipeline  —  {now}")
    print(f"     Run ID : {run_id}")
    print("═" * 58)


def _section(title: str) -> None:
    print(f"\n{'─' * 58}")
    print(f"  {title}")
    print(f"{'─' * 58}")


def _summary(
    run_id: str,
    emails: int,
    total_links: int,
    likely_articles: int,
    scraped_count: int,
    failed_count: int,
    elapsed: float,
) -> None:
    print()
    print("═" * 58)
    print("  ✅  Pipeline complete")
    print("═" * 58)
    print(f"  Run ID         : {run_id}")
    print(f"  Emails fetched : {emails}")
    print(f"  Links found    : {total_links}")
    print(f"  Article links  : {likely_articles}")
    print(f"  Scraped        : {scraped_count}")
    print(f"  Failed         : {failed_count}")
    print(f"  Time           : {elapsed:.1f}s")
    print()
    print(f"  data/raw_emails/{run_id}/")
    print(f"  data/links/{run_id}.json")
    print(f"  data/scraped/{run_id}/")
    print("═" * 58)
    print()


# ── Data cleanup ──────────────────────────────────────────────────────────────

def _cleanup_previous_runs() -> None:
    """
    Trim previous run directories to the most recent RETENTION_RUNS.

      RETENTION_RUNS = 0  → delete every previous run (default, smallest disk usage)
      RETENTION_RUNS = N  → keep the N most recent previous runs (debugging)

    Run directories are named by ISO-ish run_id (YYYYMMDD_HHMMSS), so a plain
    string sort gives chronological order.

    Always preserved: gmail_token.json, senders.json, latest_digest.html, logs/.
    """
    keep = max(0, RETENTION_RUNS)
    deleted = 0

    for folder in (RAW_EMAILS_DIR, SCRAPED_DIR):
        runs = sorted(
            (item for item in folder.iterdir() if item.is_dir()),
            key=lambda p: p.name,
            reverse=True,  # newest first
        )
        for old in runs[keep:]:
            shutil.rmtree(old)
            deleted += 1

    link_files = sorted(LINKS_DIR.glob("*.json"), key=lambda p: p.name, reverse=True)
    for old in link_files[keep:]:
        old.unlink()
        deleted += 1

    if deleted:
        retention_msg = f"keeping last {keep}" if keep else "no retention"
        log.info("Cleaned up %d previous run artifact(s) [%s]", deleted, retention_msg)
        print(f"  Cleaned  : {deleted} old run(s) removed (retention: {keep})")
    else:
        print(f"  Cleaned  : nothing to remove (retention: {keep})")


# ── Sender management CLI ─────────────────────────────────────────────────────

def _cmd_add_sender() -> None:
    email_addr = input("Newsletter sender email: ").strip()
    name = input("Display name (e.g. 'TLDR AI'): ").strip()
    add_sender(email_addr, name)
    print(f"  ✓ Added {name} ({email_addr})")


def _cmd_remove_sender() -> None:
    senders = get_senders()
    for i, s in enumerate(senders):
        print(f"  {i + 1}. {s['name']} ({s['email']})")
    try:
        choice = int(input("Remove #: ")) - 1
        removed = remove_sender(choice)
        print(f"  ✓ Removed {removed['name']}")
    except (ValueError, IndexError):
        print("  Invalid selection.")


def _cmd_list_senders() -> None:
    for s in get_senders():
        print(f"  •  {s['name']} ({s['email']})")


# ── Resend latest digest ──────────────────────────────────────────────────────

def _cmd_resend() -> None:
    """Re-send the most recently generated digest HTML without re-running the pipeline."""
    preview_path = DATA_DIR / "latest_digest.html"
    if not preview_path.exists():
        print(f"  ✖  No saved digest found at {preview_path}")
        print("     Run the pipeline first: python run.py")
        sys.exit(1)

    html = preview_path.read_text(encoding="utf-8")
    run_id = _make_run_id()
    print(f"  Resending: {preview_path}")
    print(f"  Run ID   : {run_id}")

    gmail = get_gmail_service()
    send_digest_email(gmail, html, run_id)


# ── Pre-flight check ──────────────────────────────────────────────────────────

def _preflight_check(require_token: bool = True) -> None:
    """Exit early with a helpful message if critical prerequisites are missing."""
    errors: list[str] = []
    hints: list[str] = []

    if not GMAIL_CREDENTIALS_FILE.exists():
        errors.append(f"OAuth credentials not found at {GMAIL_CREDENTIALS_FILE}")
        hints.append(
            "  → Follow docs/google-credentials.md to create Google OAuth credentials.\n"
            "    Save the downloaded JSON as: credentials/credentials.json\n"
            "    Then run: python run.py --setup"
        )

    if require_token and not GMAIL_TOKEN_FILE.exists():
        errors.append("Gmail not authenticated (data/gmail_token.json missing)")
        hints.append("  → Run: python run.py --setup   (or: make gmail-auth)")

    if errors:
        print()
        print("  ✖  Cannot start — fix these issues first:")
        print()
        for err, hint in zip(errors, hints):
            print(f"  • {err}")
            print(hint)
            print()
        print("  Tip: run 'make doctor' for a full pre-flight check.")
        print()
        sys.exit(1)


# ── Main pipeline ─────────────────────────────────────────────────────────────

def run_pipeline(hours: int = 24, dry_run: bool = False) -> None:
    import time
    start = time.time()

    run_id = _make_run_id()
    _banner(run_id)

    # ── Step 1: Cleanup ───────────────────────────────────────────────────────
    _section("Step 1/5 — Cleaning previous run data")
    _cleanup_previous_runs()

    # ── Step 2: Gmail ─────────────────────────────────────────────────────────
    _section("Step 2/5 — Fetching newsletters from Gmail")

    senders = get_senders()
    print(f"  Sources  : {', '.join(s['name'] for s in senders)}")
    print(f"  Window   : last {hours}h")

    gmail = get_gmail_service()
    emails = fetch_newsletters(gmail, senders, run_id=run_id, hours=hours)

    if not emails:
        print("\n  No newsletters found. Nothing to do.")
        return

    print(f"\n  Fetched  : {len(emails)} email(s)")

    # ── Step 3: Link extraction ───────────────────────────────────────────────
    _section("Step 3/5 — Extracting, cleaning, and resolving links")

    all_links = extract_links_from_emails(emails)
    links_path = save_links(all_links, run_id)

    likely = [l for l in all_links if l["is_likely_article"]]
    other  = [l for l in all_links if not l["is_likely_article"]]

    print(f"\n  Total links    : {len(all_links)}")
    print(f"  Article links  : {len(likely)}")
    print(f"  Other links    : {len(other)}")
    print(f"  Saved to       : {links_path}")

    if dry_run:
        print("\n  [dry-run] Skipping scrape step.")
        elapsed = time.time() - start
        _summary(run_id, len(emails), len(all_links), len(likely), 0, 0, elapsed)
        return

    if not all_links:
        print("\n  No links to scrape.")
        return

    # ── Step 4: Scraping — ALL valid links, no cap ────────────────────────────
    _section(f"Step 4/5 — Scraping {len(all_links)} articles")

    result  = scrape_links(all_links, run_id=run_id)
    scraped = result["scraped"]
    failed  = result["failed"]
    stats   = result["stats"]

    print(f"\n  Scraped  : {stats['success']}")
    print(f"  Failed   : {stats['failed']}")

    if scraped:
        print("\n  Top articles by word count:")
        for art in sorted(scraped, key=lambda x: -x["word_count"])[:5]:
            print(f"    {art['word_count']:>5} words  {art['domain']:<30}  {art['title'][:45]}")

    # ── Step 5: LLM analysis + email ─────────────────────────────────────────
    if not scraped:
        elapsed = time.time() - start
        _summary(run_id, len(emails), len(all_links), len(likely), 0, stats["failed"], elapsed)
        return

    # Final URL dedup: same article can arrive via slightly different URL variants
    # (www vs no-www, trailing slash) that slip past link-extractor dedup
    seen_urls: set[str] = set()
    deduped: list[dict] = []
    for art in scraped:
        try:
            from urllib.parse import urlparse as _up, urlunparse as _uu
            p = _up(art["url"])
            norm = _uu((p.scheme.lower(), p.netloc.lower().removeprefix("www."),
                        p.path.rstrip("/") or "/", "", p.query, ""))
        except Exception:
            norm = art["url"].lower()
        if norm not in seen_urls:
            seen_urls.add(norm)
            deduped.append(art)
    if len(deduped) < len(scraped):
        log.info("Removed %d duplicate article(s) before digest", len(scraped) - len(deduped))
        print(f"  Deduped  : {len(scraped) - len(deduped)} duplicate article(s) removed")
    scraped = deduped

    _TOP_N = 20  # max articles in the final digest

    if llm_available():
        _section("Step 5/5 — Analysing + sending digest")
        print(f"  Model    : {LLM_MODEL}")
        analyze_articles(scraped)

        print(f"\n  Re-ranking {len(scraped)} articles against each other...")
        rerank_articles(scraped)

        # ── Split into three buckets for the 4-section digest ────────────────
        github_articles = [a for a in scraped if a.get("domain") == "github.com"]
        launch_articles = [
            a for a in scraped
            if a.get("is_launch") and a.get("domain") != "github.com"
        ]
        blog_articles = [
            a for a in scraped
            if not a.get("is_launch") and a.get("domain") != "github.com"
        ]

        # Apply _TOP_N cap within each bucket, highest importance first
        blog_articles   = sorted(blog_articles,   key=lambda x: -x.get("importance", 3))[:_TOP_N]
        launch_articles = sorted(launch_articles, key=lambda x: -x.get("importance", 3))[:_TOP_N]
        github_articles = sorted(github_articles, key=lambda x: -x.get("importance", 3))[:_TOP_N]

        all_digest = blog_articles + launch_articles + github_articles

        print(f"\n  Digest breakdown: {len(blog_articles)} blogs · {len(launch_articles)} launches · {len(github_articles)} github repos")
        for art in sorted(all_digest, key=lambda x: -x.get("importance", 3)):
            imp   = art.get("importance", 3)
            label = {5: "MUST READ", 4: "HIGH     ", 3: "NOTABLE  "}.get(imp, "NOTABLE  ")
            boost = "⚡" if art.get("interest_boosted") else "  "
            bucket = "GH" if art.get("domain") == "github.com" else ("🚀" if art.get("is_launch") else "📰")
            print(f"    [{label}] {boost} {bucket}  {art['domain']:<28}  {art['title'][:40]}")

        print("\n  Writing morning brief...")
        brief = generate_morning_brief(all_digest)

        run_stats = {
            "emails":      len(emails),
            "total_links": len(all_links),
            "scraped":     len(scraped),
        }
        html = generate_html_email(brief, blog_articles, launch_articles, github_articles, run_stats)

        print("  Sending via Gmail...")
        send_digest_email(gmail, html, run_id)
    else:
        log.warning("LM Studio not reachable — skipping analysis and digest email.")
        print("\n  LM Studio not detected — skipping analysis and email.")
        print("  Start LM Studio and load a model to enable this step.")

    elapsed = time.time() - start
    _summary(run_id, len(emails), len(all_links), len(likely), stats["success"], stats["failed"], elapsed)


# ── Entry point ───────────────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(
        description="AI Signal — Newsletter scraping pipeline",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--setup",         action="store_true", help="First-time Gmail OAuth setup")
    parser.add_argument("--dry-run",       action="store_true", help="Fetch + extract links only, skip scraping")
    parser.add_argument("--resend",        action="store_true", help="Re-send the latest saved digest without re-running the pipeline")
    parser.add_argument("--add-sender",    action="store_true", help="Add a newsletter sender")
    parser.add_argument("--remove-sender", action="store_true", help="Remove a newsletter sender")
    parser.add_argument("--list-senders",  action="store_true", help="List configured senders")
    parser.add_argument("--hours",         type=int, default=24, metavar="N", help="Look-back window in hours (default: 24)")
    args = parser.parse_args()

    if args.add_sender:    _cmd_add_sender();    return
    if args.remove_sender: _cmd_remove_sender(); return
    if args.list_senders:  _cmd_list_senders();  return

    if args.setup:
        _preflight_check(require_token=False)
        get_gmail_service()
        print("✓ Gmail authenticated successfully.")
        return

    if args.resend:
        _preflight_check(require_token=True)
        _cmd_resend()
        return

    _preflight_check(require_token=True)
    run_pipeline(hours=args.hours, dry_run=args.dry_run)


if __name__ == "__main__":
    main()
