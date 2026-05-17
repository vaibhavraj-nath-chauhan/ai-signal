"""
Digest builder and Gmail sender.

Generates a dark-themed HTML email split into four sections:
  1. Morning Brief   — LLM-written overall summary
  2. Interesting Blogs — ranked articles (interest-boosted)
  3. New Launches    — is_launch=True articles
  4. GitHub Repos    — github.com links

All blog, launch, and GitHub cards show a link if a URL is present.
"""

from __future__ import annotations

import base64
import datetime
import email.mime.multipart
import email.mime.text
import socket
import time
from http.client import RemoteDisconnected

import httplib2
from googleapiclient.errors import HttpError

from html import escape

from config.settings import DATA_DIR, get_logger

log = get_logger("digest")

# ── Category display config ───────────────────────────────────────────────────

_CAT_CFG = {
    "tools":       ("🛠️",  "Tools & Products", "#6366f1"),
    "usecases":    ("💡",  "Use Cases",         "#f59e0b"),
    "research":    ("🔬",  "Research",           "#10b981"),
    "business":    ("📊",  "Business",           "#ef4444"),
    "engineering": ("⚙️",  "Engineering",        "#8b5cf6"),
}

_IMP_CFG = {
    5: ("#dc2626", "MUST READ"),
    4: ("#f59e0b", "HIGH"),
    3: ("#6366f1", "NOTABLE"),
}


# ── Card builders ─────────────────────────────────────────────────────────────

def _article_card(item: dict) -> str:
    cat     = _CAT_CFG.get(item.get("category", "tools"), ("📌", "Other", "#6366f1"))
    imp     = _IMP_CFG.get(item.get("importance", 3), ("#6366f1", "NOTABLE"))
    title   = escape(item.get("title", "Untitled"))
    summary = escape(item.get("summary", ""))
    insight = escape(item.get("key_insight", ""))
    url     = escape(item.get("url", ""))
    domain  = escape(item.get("domain", item.get("source_name", "")))
    tags    = [escape(t) for t in item.get("tags", [])]
    importance  = item.get("importance", 3)
    boosted     = item.get("interest_boosted", False)

    tags_html = "".join(
        f'<span style="display:inline-block;padding:2px 8px;border-radius:3px;'
        f'font-size:11px;border:1px solid #333;color:#888;'
        f'font-family:\'Courier New\',monospace;margin-right:4px;margin-top:4px;">{t}</span>'
        for t in tags[:4]
    )
    if boosted:
        tags_html += (
            '<span style="display:inline-block;padding:2px 8px;border-radius:3px;'
            'font-size:11px;border:1px solid #0ea5e920;color:#0ea5e9;'
            'font-family:\'Courier New\',monospace;margin-right:4px;margin-top:4px;">⚡ your interest</span>'
        )

    insight_html = (
        f'<div style="margin-top:10px;padding:8px 12px;border-left:3px solid {cat[2]};'
        f'background:#111113;border-radius:0 6px 6px 0;">'
        f'<span style="font-size:11px;color:#888;">💡 Key Insight</span><br/>'
        f'<span style="font-size:13px;color:#d4d4d8;line-height:1.5;">{insight}</span></div>'
    ) if insight else ""

    source_html = (
        f'<span style="font-size:11px;color:#52525b;">via {domain}</span>'
    ) if domain else ""

    view_link_html = ""
    if url:
        view_link_html = (
            f'<a href="{url}" target="_blank" style="display:inline-block;padding:7px 18px;'
            f'border-radius:6px;background:linear-gradient(135deg,{cat[2]}20,{cat[2]}10);'
            f'border:1px solid {cat[2]}35;color:{cat[2]};text-decoration:none;'
            f'font-size:12px;font-weight:600;margin-top:8px;margin-right:8px;">'
            f'View Article →</a>'
        )

    return f"""
    <div style="background:#0d0d0f;border:1px solid #1e1e22;border-radius:10px;
                padding:18px;margin-bottom:14px;">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;">
            <span style="font-size:12px;color:{cat[2]};font-weight:600;">
                {cat[0]} {cat[1].upper()}
            </span>
            <span style="font-size:10px;font-weight:700;color:{imp[0]};
                   padding:2px 8px;border:1px solid {imp[0]}40;border-radius:4px;
                   background:{imp[0]}15;letter-spacing:0.5px;">
                {imp[1]}
            </span>
        </div>
        <h3 style="margin:0 0 8px;font-size:16px;font-weight:700;color:#fafafa;
                    line-height:1.4;">{title}</h3>
        <p style="margin:0 0 6px;font-size:13px;color:#a1a1aa;line-height:1.6;">{summary}</p>
        {insight_html}
        <div style="margin-top:10px;">{tags_html}</div>
        <div style="margin-top:12px;display:flex;align-items:center;flex-wrap:wrap;gap:8px;">
            {source_html}
            {view_link_html}
        </div>
    </div>"""


def _launch_card(item: dict) -> str:
    imp    = _IMP_CFG.get(item.get("importance", 3), ("#6366f1", "NOTABLE"))
    title  = escape(item.get("title", "Untitled"))
    summary = escape(item.get("summary", ""))
    insight = escape(item.get("key_insight", ""))
    url    = escape(item.get("url", ""))
    domain = escape(item.get("domain", ""))
    tags   = [escape(t) for t in item.get("tags", [])]
    boosted = item.get("interest_boosted", False)

    tags_html = "".join(
        f'<span style="display:inline-block;padding:2px 8px;border-radius:3px;'
        f'font-size:11px;border:1px solid #333;color:#888;'
        f'font-family:\'Courier New\',monospace;margin-right:4px;margin-top:4px;">{t}</span>'
        for t in tags[:4]
    )
    if boosted:
        tags_html += (
            '<span style="display:inline-block;padding:2px 8px;border-radius:3px;'
            'font-size:11px;border:1px solid #0ea5e920;color:#0ea5e9;'
            'font-family:\'Courier New\',monospace;margin-right:4px;margin-top:4px;">⚡ your interest</span>'
        )

    insight_html = (
        f'<div style="margin-top:10px;padding:8px 12px;border-left:3px solid #f97316;'
        f'background:#111113;border-radius:0 6px 6px 0;">'
        f'<span style="font-size:11px;color:#888;">💡 Key Insight</span><br/>'
        f'<span style="font-size:13px;color:#d4d4d8;line-height:1.5;">{insight}</span></div>'
    ) if insight else ""

    view_link_html = ""
    if url:
        view_link_html = (
            f'<a href="{url}" target="_blank" style="display:inline-block;padding:7px 18px;'
            f'border-radius:6px;background:linear-gradient(135deg,#f9731620,#f9731610);'
            f'border:1px solid #f9731635;color:#f97316;text-decoration:none;'
            f'font-size:12px;font-weight:600;margin-top:8px;">'
            f'View Launch →</a>'
        )

    source_html = f'<span style="font-size:11px;color:#52525b;">via {domain}</span>' if domain else ""

    return f"""
    <div style="background:#0d0d0f;border:1px solid #f9731625;border-radius:10px;
                padding:18px;margin-bottom:14px;">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;">
            <span style="font-size:12px;color:#f97316;font-weight:600;">🚀 NEW LAUNCH</span>
            <span style="font-size:10px;font-weight:700;color:{imp[0]};
                   padding:2px 8px;border:1px solid {imp[0]}40;border-radius:4px;
                   background:{imp[0]}15;letter-spacing:0.5px;">
                {imp[1]}
            </span>
        </div>
        <h3 style="margin:0 0 8px;font-size:16px;font-weight:700;color:#fafafa;
                    line-height:1.4;">{title}</h3>
        <p style="margin:0 0 6px;font-size:13px;color:#a1a1aa;line-height:1.6;">{summary}</p>
        {insight_html}
        <div style="margin-top:10px;">{tags_html}</div>
        <div style="margin-top:12px;display:flex;align-items:center;flex-wrap:wrap;gap:8px;">
            {source_html}
            {view_link_html}
        </div>
    </div>"""


def _github_card(item: dict) -> str:
    title   = escape(item.get("title", "Untitled"))
    summary = escape(item.get("summary", ""))
    url     = escape(item.get("url", ""))
    tags    = [escape(t) for t in item.get("tags", [])]
    boosted = item.get("interest_boosted", False)

    tags_html = "".join(
        f'<span style="display:inline-block;padding:2px 8px;border-radius:3px;'
        f'font-size:11px;border:1px solid #333;color:#888;'
        f'font-family:\'Courier New\',monospace;margin-right:4px;margin-top:4px;">{t}</span>'
        for t in tags[:4]
    )
    if boosted:
        tags_html += (
            '<span style="display:inline-block;padding:2px 8px;border-radius:3px;'
            'font-size:11px;border:1px solid #0ea5e920;color:#0ea5e9;'
            'font-family:\'Courier New\',monospace;margin-right:4px;margin-top:4px;">⚡ your interest</span>'
        )

    view_link_html = ""
    if url:
        view_link_html = (
            f'<a href="{url}" target="_blank" style="display:inline-block;padding:7px 18px;'
            f'border-radius:6px;background:linear-gradient(135deg,#22c55e20,#22c55e10);'
            f'border:1px solid #22c55e35;color:#22c55e;text-decoration:none;'
            f'font-size:12px;font-weight:600;margin-top:8px;">'
            f'View on GitHub →</a>'
        )

    return f"""
    <div style="background:#0d0d0f;border:1px solid #22c55e25;border-radius:10px;
                padding:18px;margin-bottom:14px;">
        <div style="margin-bottom:10px;">
            <span style="font-size:12px;color:#22c55e;font-weight:600;">🐙 GITHUB REPO</span>
        </div>
        <h3 style="margin:0 0 8px;font-size:16px;font-weight:700;color:#fafafa;
                    line-height:1.4;">{title}</h3>
        <p style="margin:0 0 6px;font-size:13px;color:#a1a1aa;line-height:1.6;">{summary}</p>
        <div style="margin-top:10px;">{tags_html}</div>
        <div style="margin-top:12px;">{view_link_html}</div>
    </div>"""


def _section_header(icon: str, title: str, count: int, accent: str) -> str:
    return f"""
    <div style="margin:28px 0 14px;padding:12px 16px;
                background:linear-gradient(135deg,{accent}10,{accent}05);
                border:1px solid {accent}25;border-radius:8px;">
        <h2 style="margin:0;font-size:15px;font-weight:700;color:{accent};letter-spacing:0.3px;">
            {icon} {title}
            <span style="font-size:12px;font-weight:400;color:#52525b;margin-left:8px;">
                {count} item{"s" if count != 1 else ""}
            </span>
        </h2>
    </div>"""


# ── Email builder ─────────────────────────────────────────────────────────────

def generate_html_email(
    brief: str,
    blog_articles: list[dict],
    launch_articles: list[dict],
    github_articles: list[dict],
    stats: dict,
) -> str:
    now      = datetime.datetime.now()
    date_str = now.strftime("%A, %B %d, %Y")

    blogs   = sorted(blog_articles,   key=lambda x: -x.get("importance", 3))
    launches = sorted(launch_articles, key=lambda x: -x.get("importance", 3))
    repos   = sorted(github_articles,  key=lambda x: -x.get("importance", 3))

    must_reads = sum(1 for a in blogs + launches if a.get("importance", 3) >= 4)

    html = _build_html(brief, blogs, launches, repos, stats, now, date_str, must_reads)

    preview_path = DATA_DIR / "latest_digest.html"
    preview_path.write_text(html, encoding="utf-8")
    log.info("Preview saved → %s", preview_path)

    return html


def _build_html(
    brief: str,
    blogs: list[dict],
    launches: list[dict],
    repos: list[dict],
    stats: dict,
    now: datetime.datetime,
    date_str: str,
    must_reads: int,
) -> str:
    total_stories = len(blogs) + len(launches) + len(repos)

    # ── Section 2: blogs ──────────────────────────────────────────────────────
    blog_section = ""
    if blogs:
        blog_section = _section_header("📰", "Interesting Reads", len(blogs), "#818cf8")
        blog_section += "\n".join(_article_card(a) for a in blogs)

    # ── Section 3: launches ───────────────────────────────────────────────────
    launch_section = ""
    if launches:
        launch_section = _section_header("🚀", "New AI &amp; Tool Launches", len(launches), "#f97316")
        launch_section += "\n".join(_launch_card(a) for a in launches)

    # ── Section 4: github repos ───────────────────────────────────────────────
    github_section = ""
    if repos:
        github_section = _section_header("🐙", "GitHub Repos", len(repos), "#22c55e")
        github_section += "\n".join(_github_card(a) for a in repos)

    return f"""<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
</head>
<body style="margin:0;padding:0;background:#09090b;
             font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;">
<div style="max-width:640px;margin:0 auto;padding:24px 16px;">

  <!-- Header -->
  <div style="text-align:center;margin-bottom:24px;">
    <h1 style="margin:0;font-size:28px;font-weight:800;color:#fafafa;letter-spacing:-0.5px;">
      ⚡ AI Signal
    </h1>
    <p style="margin:4px 0 0;font-size:13px;color:#52525b;">{date_str}</p>
  </div>

  <!-- Stats bar -->
  <div style="display:flex;justify-content:center;gap:20px;margin-bottom:20px;
              padding:10px;background:#0d0d0f;border-radius:8px;border:1px solid #1e1e22;">
    <span style="font-size:11px;color:#71717a;">📬 {stats.get('emails', 0)} emails</span>
    <span style="font-size:11px;color:#71717a;">🔗 {stats.get('total_links', 0)} links</span>
    <span style="font-size:11px;color:#71717a;">🎯 {stats.get('scraped', 0)} scraped</span>
    <span style="font-size:11px;color:#71717a;">📰 {total_stories} stories</span>
    <span style="font-size:11px;color:#71717a;">🔥 {must_reads} must-reads</span>
  </div>

  <!-- Section 1: Morning Brief -->
  <div style="background:linear-gradient(135deg,#6366f108,#a855f708);
              border:1px solid #6366f120;border-radius:10px;
              padding:18px;margin-bottom:20px;">
    <h2 style="margin:0 0 10px;font-size:14px;font-weight:700;color:#818cf8;
                letter-spacing:0.5px;">☀️ MORNING BRIEF</h2>
    <p style="margin:0;font-size:14px;color:#d4d4d8;line-height:1.8;white-space:pre-line;">{escape(brief)}</p>
  </div>

  <!-- Section 2: Interesting Reads -->
  {blog_section}

  <!-- Section 3: New Launches -->
  {launch_section}

  <!-- Section 4: GitHub Repos -->
  {github_section}

  <!-- Footer -->
  <div style="text-align:center;padding:20px 0;border-top:1px solid #1e1e22;margin-top:20px;">
    <p style="font-size:11px;color:#3f3f46;margin:0;">
      Generated by AI Signal · {now.strftime('%I:%M %p')}
    </p>
  </div>

</div>
</body>
</html>"""


# ── Gmail label helper ────────────────────────────────────────────────────────

def _get_or_create_label(service) -> str:
    """Return the Gmail label ID for 'AI-Signal', creating it if needed."""
    try:
        labels = service.users().labels().list(userId="me").execute().get("labels", [])
        for label in labels:
            if label["name"] == "AI-Signal":
                return label["id"]
        created = service.users().labels().create(
            userId="me",
            body={
                "name": "AI-Signal",
                "labelListVisibility": "labelShow",
                "messageListVisibility": "show",
            },
        ).execute()
        return created["id"]
    except HttpError as exc:
        log.warning("Could not create AI-Signal label: %s", exc)
        return ""


# ── Send ──────────────────────────────────────────────────────────────────────

_TRANSIENT_NET_ERRORS = (
    socket.gaierror,
    RemoteDisconnected,
    ConnectionError,
    TimeoutError,
    httplib2.ServerNotFoundError,
)


def _execute_with_retry(request, *, what: str, attempts: int = 3, backoff: float = 2.0):
    """Execute a googleapiclient request, retrying transient network errors."""
    for attempt in range(1, attempts + 1):
        try:
            return request.execute()
        except _TRANSIENT_NET_ERRORS as exc:
            if attempt == attempts:
                raise
            delay = backoff * attempt
            log.warning(
                "Gmail %s failed (%s: %s) — retrying in %.1fs (attempt %d/%d)",
                what, type(exc).__name__, exc, delay, attempt, attempts,
            )
            time.sleep(delay)


def send_digest_email(service, html_content: str, run_id: str) -> str:
    profile  = _execute_with_retry(
        service.users().getProfile(userId="me"), what="getProfile"
    )
    my_email = profile["emailAddress"]

    now = datetime.datetime.now()
    subject = f"⚡ AI Signal — {now.strftime('%b %d')} Morning Brief"

    msg = email.mime.multipart.MIMEMultipart("alternative")
    msg["To"]      = my_email
    msg["From"]    = my_email
    msg["Subject"] = subject

    msg.attach(email.mime.text.MIMEText(
        "Open this email in an HTML-capable client to see your AI Signal digest.",
        "plain",
    ))
    msg.attach(email.mime.text.MIMEText(html_content, "html"))

    raw    = base64.urlsafe_b64encode(msg.as_bytes()).decode()
    sent   = _execute_with_retry(
        service.users().messages().send(userId="me", body={"raw": raw}),
        what="send",
    )
    msg_id = sent["id"]

    label_id = _get_or_create_label(service)
    if label_id:
        _execute_with_retry(
            service.users().messages().modify(
                userId="me",
                id=msg_id,
                body={"addLabelIds": [label_id]},
            ),
            what="addLabel",
        )

    log.info("Digest sent to %s (message ID: %s)", my_email, msg_id)
    print(f"  Sent to  : {my_email}")
    print(f"  Subject  : {subject}")
    print(f"  Label    : AI-Signal")
    return msg_id
