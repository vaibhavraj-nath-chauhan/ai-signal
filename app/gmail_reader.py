"""
Gmail authentication and newsletter fetching.
Raw email payloads are saved to data/raw_emails/{run_id}/ as JSON files.
"""

from __future__ import annotations

import base64
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from config.settings import (
    DEFAULT_SENDERS,
    GMAIL_CREDENTIALS_FILE,
    GMAIL_SCOPES,
    GMAIL_TOKEN_FILE,
    RAW_EMAILS_DIR,
    SENDERS_FILE,
    get_logger,
)

log = get_logger("gmail_reader")


# ── Auth ─────────────────────────────────────────────────────────────────────

def get_gmail_service():
    """Authenticate via OAuth and return an authorised Gmail API service object."""
    creds: Credentials | None = None

    if GMAIL_TOKEN_FILE.exists():
        creds = Credentials.from_authorized_user_file(str(GMAIL_TOKEN_FILE), GMAIL_SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            log.debug("Refreshing expired Gmail token")
            creds.refresh(Request())
        else:
            if not GMAIL_CREDENTIALS_FILE.exists():
                log.error(
                    "OAuth client JSON not found at %s — "
                    "download it from Google Cloud Console (OAuth 2.0 Client IDs) "
                    "and save as credentials/credentials.json. "
                    "See docs/google-credentials.md for the full walkthrough.",
                    GMAIL_CREDENTIALS_FILE,
                )
                sys.exit(1)
            flow = InstalledAppFlow.from_client_secrets_file(
                str(GMAIL_CREDENTIALS_FILE), GMAIL_SCOPES
            )
            creds = flow.run_local_server(port=0)

        GMAIL_TOKEN_FILE.write_text(creds.to_json())
        log.debug("Token saved → %s", GMAIL_TOKEN_FILE)

    return build("gmail", "v1", credentials=creds)


# ── Sender management ────────────────────────────────────────────────────────

def get_senders() -> list[dict[str, str]]:
    """Load senders from JSON file; seeds the file with defaults if absent."""
    if SENDERS_FILE.exists():
        return json.loads(SENDERS_FILE.read_text())
    SENDERS_FILE.write_text(json.dumps(DEFAULT_SENDERS, indent=2))
    return list(DEFAULT_SENDERS)


def add_sender(email_addr: str, name: str) -> None:
    senders = get_senders()
    if any(s["email"] == email_addr for s in senders):
        log.warning("Already tracking %s", email_addr)
        return
    senders.append({"email": email_addr, "name": name})
    SENDERS_FILE.write_text(json.dumps(senders, indent=2))
    log.info("Added sender: %s (%s)", name, email_addr)


def remove_sender(index: int) -> dict[str, str]:
    senders = get_senders()
    removed = senders.pop(index)
    SENDERS_FILE.write_text(json.dumps(senders, indent=2))
    log.info("Removed sender: %s", removed["name"])
    return removed


# ── Body extraction ──────────────────────────────────────────────────────────

def _decode_b64(data: str) -> str:
    return base64.urlsafe_b64decode(data).decode("utf-8", errors="replace")


def _extract_body(payload: dict) -> tuple[str, str]:
    """
    Recursively walk a Gmail message payload.
    Returns (html_body, plain_body) — prefers HTML when both exist.
    """
    html_body = ""
    plain_body = ""

    parts = payload.get("parts", [])
    if not parts:
        data = payload.get("body", {}).get("data", "")
        if data:
            decoded = _decode_b64(data)
            if "html" in payload.get("mimeType", ""):
                html_body = decoded
            else:
                plain_body = decoded
        return html_body, plain_body

    for part in parts:
        mime = part.get("mimeType", "")
        data = part.get("body", {}).get("data", "")

        if not data:
            # Recurse into nested multipart containers
            nested_html, nested_plain = _extract_body(part)
            html_body = html_body or nested_html
            plain_body = plain_body or nested_plain
            continue

        decoded = _decode_b64(data)
        if mime == "text/html":
            html_body = decoded
        elif mime == "text/plain":
            plain_body = plain_body or decoded

    return html_body, plain_body


# ── Raw email persistence ────────────────────────────────────────────────────

def _save_raw_email(email_data: dict, run_id: str) -> Path:
    """
    Persist a single email's data as JSON.
    Path: data/raw_emails/{run_id}/{subject_slug}.json
    """
    run_dir = RAW_EMAILS_DIR / run_id
    run_dir.mkdir(parents=True, exist_ok=True)

    subject_slug = re.sub(r"[^\w\-]", "_", email_data["subject"])[:60]
    out_path = run_dir / f"{subject_slug}.json"

    # Avoid overwriting if two emails share the same subject slug
    counter = 1
    while out_path.exists():
        out_path = run_dir / f"{subject_slug}_{counter}.json"
        counter += 1

    out_path.write_text(json.dumps(email_data, indent=2, ensure_ascii=False))
    return out_path


# ── Main fetch function ──────────────────────────────────────────────────────

def fetch_newsletters(
    service,
    senders: list[dict[str, str]],
    run_id: str,
    hours: int = 24,
) -> list[dict[str, Any]]:
    """
    Fetch newsletter emails from Gmail for the given senders.

    Args:
        service:  Authorised Gmail API service (from get_gmail_service).
        senders:  List of {email, name} dicts.
        run_id:   Unique run identifier used for the output folder name.
        hours:    How far back to search (default 24h).

    Returns:
        List of email dicts — each has: message_id, subject, sender, date,
        body_html, body_plain, fetched_at.
        Raw payloads are also saved to data/raw_emails/{run_id}/.
    """
    query = "({}) newer_than:{}h -label:AI-Signal -from:me".format(
        " OR ".join(f"from:{s['email']}" for s in senders), hours
    )
    log.info("Fetching newsletters | query: %s", query)

    try:
        result = (
            service.users()
            .messages()
            .list(userId="me", q=query, maxResults=30)
            .execute()
        )
    except HttpError as exc:
        log.error("Gmail API list error: %s", exc)
        return []

    messages = result.get("messages", [])
    if not messages:
        log.info("No newsletters found in the last %dh", hours)
        return []

    log.info("Found %d messages — fetching full content...", len(messages))
    emails: list[dict[str, Any]] = []

    for meta in messages:
        try:
            msg = (
                service.users()
                .messages()
                .get(userId="me", id=meta["id"], format="full")
                .execute()
            )
        except HttpError as exc:
            log.warning("Skipping message %s: %s", meta["id"], exc)
            continue

        headers = {
            h["name"].lower(): h["value"]
            for h in msg["payload"].get("headers", [])
        }
        subject = headers.get("subject", "(no subject)")
        sender = headers.get("from", "")
        date = headers.get("date", "")

        html_body, plain_body = _extract_body(msg["payload"])

        if not html_body and not plain_body:
            log.debug("No body in message: %s — skipping", subject)
            continue

        email_data: dict[str, Any] = {
            "message_id": meta["id"],
            "subject": subject,
            "sender": sender,
            "date": date,
            "body_html": html_body,
            "body_plain": plain_body,
            "fetched_at": datetime.now(timezone.utc).isoformat(),
        }

        saved_path = _save_raw_email(email_data, run_id)
        log.info("  ✓ %-70s → %s", subject[:70], saved_path.name)
        emails.append(email_data)

    log.info("Fetched %d/%d emails successfully", len(emails), len(messages))
    return emails
