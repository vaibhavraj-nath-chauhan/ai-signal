"""
Link extraction, cleaning, deduplication, and redirect resolution.
Extracted link lists are saved to data/links/{run_id}.json.
"""

from __future__ import annotations

import json
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from html import unescape
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlparse, urlunparse

import requests

from config.settings import LINKS_DIR, get_logger

log = get_logger("link_extractor")


# ── Filter rules ─────────────────────────────────────────────────────────────

_SKIP_PATTERNS: list[str] = [
    r"unsubscribe",
    r"manage.preferences",
    r"email-settings",
    r"twitter\.com",
    r"x\.com/(?!.*status)",
    r"facebook\.com",
    r"linkedin\.com/company",
    r"instagram\.com",
    r"youtube\.com/(?!watch)",
    r"mailto:",
    r"\.(png|jpg|jpeg|gif|svg|ico|webp)(\?|$)",
    r"list-manage\.com",
    r"mailchimp\.com",
    r"substack\.com/subscribe",
    r"beehiiv\.com/subscribe",
    r"google\.com/maps",
    r"apple\.com/maps",
    r"click\.[a-z]+\.",
    r"redirect\.",
    r"/r\.aspx",
    r"open\.aspx",
]

# Domains that use redirect URLs wrapping real article links — resolve these
_REDIRECT_DOMAINS: frozenset[str] = frozenset({
    "tracking.tldrnewsletter.com",
    "link.mail.beehiiv.com",
    "email.mg.substack.com",
    "click.convertkit-mail.com",
    "mailchi.mp",
    "links.tldrnewsletter.com",
})

_TRACKING_PARAMS: frozenset[str] = frozenset({
    "utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content",
    "utm_id", "utm_reader", "ref", "referer", "referrer",
    "mc_cid", "mc_eid", "fbclid", "gclid", "msclkid",
    "_hsenc", "_hsmi", "hsctaTracking", "ck_subscriber_id",
})

_ARTICLE_DOMAIN_PATTERNS: list[str] = [
    r"techcrunch|theverge|wired|arstechnica|reuters|bloomberg",
    r"openai\.com|anthropic\.com|google\.com/blog|deepmind",
    r"arxiv\.org|github\.com|huggingface\.co",
    r"blog\.|news\.|medium\.com|substack\.com/p/",
    r"nytimes|washingtonpost|bbc|cnbc|forbes",
    r"venturebeat|semafor|theinformation|404media",
    r"towardsdatascience|ycombinator\.com|news\.ycombinator",
    r"thenewstack|infoq\.com|devto|dev\.to",
]


# ── URL helpers ───────────────────────────────────────────────────────────────

def _strip_tracking_params(url: str) -> str:
    parsed = urlparse(url)
    if not parsed.query:
        return url
    clean = {
        k: v
        for k, v in parse_qs(parsed.query, keep_blank_values=True).items()
        if k.lower() not in _TRACKING_PARAMS
    }
    return urlunparse(parsed._replace(query=urlencode(clean, doseq=True)))


def _get_domain(url: str) -> str:
    try:
        return urlparse(url).netloc.removeprefix("www.")
    except Exception:
        return ""


def _normalize_url(url: str) -> str:
    """Canonical form used only for deduplication: lowercase scheme+host (no www), strip trailing slash and fragment."""
    try:
        p = urlparse(url)
        host = p.netloc.lower().removeprefix("www.")
        path = p.path.rstrip("/") or "/"
        return urlunparse((p.scheme.lower(), host, path, "", p.query, ""))
    except Exception:
        return url.lower()


def _should_skip(url: str) -> bool:
    return any(re.search(p, url, re.IGNORECASE) for p in _SKIP_PATTERNS)


def _is_redirect_domain(url: str) -> bool:
    return _get_domain(url) in _REDIRECT_DOMAINS


def _is_likely_article(url: str) -> bool:
    return any(re.search(p, url, re.IGNORECASE) for p in _ARTICLE_DOMAIN_PATTERNS)


# ── Redirect resolution ───────────────────────────────────────────────────────

def _resolve_redirect(link: dict, session: requests.Session) -> dict:
    """
    Follow a redirect URL and replace it with the final destination.
    Applies skip + tracking-param cleanup to the resolved URL.
    Returns the link dict unchanged on any failure.
    """
    original = link["url"]
    try:
        # HEAD first (faster), fall back to GET stream if HEAD fails
        try:
            resp = session.head(original, allow_redirects=True, timeout=6)
            final_url = resp.url
        except Exception:
            resp = session.get(original, allow_redirects=True, timeout=6, stream=True)
            final_url = resp.url
            resp.close()

        if final_url == original:
            return link

        final_url = _strip_tracking_params(final_url)

        # Drop if the resolved URL is something we'd skip
        if _should_skip(final_url):
            link["_drop"] = True
            return link

        log.debug("Resolved redirect: %s → %s", _get_domain(original), _get_domain(final_url))
        link["url"]              = final_url
        link["domain"]           = _get_domain(final_url)
        link["is_likely_article"] = _is_likely_article(final_url)
        return link

    except Exception as exc:
        log.debug("Could not resolve redirect for %s: %s", original, exc)
        return link


def _resolve_redirects_parallel(links: list[dict], workers: int = 10) -> list[dict]:
    """Resolve all redirect-domain links in parallel. Drops unresolvable ones."""
    to_resolve = [l for l in links if _is_redirect_domain(l["url"])]
    static     = [l for l in links if not _is_redirect_domain(l["url"])]

    if not to_resolve:
        return links

    log.info("Resolving %d redirect URLs (TLDR etc.)...", len(to_resolve))

    session = requests.Session()
    session.headers["User-Agent"] = (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
    )

    resolved: list[dict] = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(_resolve_redirect, link, session): link for link in to_resolve}
        for future in as_completed(futures):
            result = future.result()
            if not result.get("_drop"):
                resolved.append(result)

    session.close()

    # Deduplicate across static + resolved (resolved URL may already exist)
    seen: set[str] = {_normalize_url(l["url"]) for l in static}
    unique_resolved = []
    for link in resolved:
        if _normalize_url(link["url"]) not in seen:
            seen.add(_normalize_url(link["url"]))
            unique_resolved.append(link)

    log.info(
        "Redirect resolution: %d → %d usable links (%d dropped/dupes)",
        len(to_resolve),
        len(unique_resolved),
        len(to_resolve) - len(unique_resolved),
    )
    return static + unique_resolved


# ── Core extraction ───────────────────────────────────────────────────────────

_ANCHOR_RE = re.compile(
    r'<a\s[^>]*href=["\']([^"\']+)["\'][^>]*>(.*?)</a>',
    re.IGNORECASE | re.DOTALL,
)


def extract_links(html_body: str, source_email: str = "") -> list[dict]:
    """Extract all article-candidate links from one HTML email body."""
    seen: set[str] = set()
    links: list[dict] = []

    for match in _ANCHOR_RE.finditer(html_body):
        raw_url    = match.group(1).strip()
        anchor_html = match.group(2).strip()

        if not raw_url.startswith("http"):
            continue
        if len(raw_url) < 20 or len(raw_url) > 500:
            continue
        if _should_skip(raw_url) and not _is_redirect_domain(raw_url):
            continue

        url = _strip_tracking_params(raw_url).rstrip("> ")
        if _normalize_url(url) in seen:
            continue

        anchor_text = re.sub(r"<[^>]+>", "", anchor_html)
        anchor_text = re.sub(r"\s+", " ", unescape(anchor_text)).strip()

        pos      = match.start()
        ctx_html = html_body[max(0, pos - 200): match.end() + 200]
        context  = re.sub(r"<[^>]+>", " ", ctx_html)
        context  = re.sub(r"\s+", " ", context).strip()[:200]

        seen.add(_normalize_url(url))
        links.append({
            "url":              url,
            "anchor_text":      anchor_text[:150],
            "context":          context,
            "domain":           _get_domain(url),
            "is_likely_article": _is_likely_article(url),
            "source_email":     source_email,
        })

    return links


def extract_links_from_emails(emails: list[dict]) -> list[dict]:
    """
    Extract, clean, resolve redirects, and deduplicate links from all emails.
    Returns a flat list — no length cap.
    """
    seen: set[str] = set()
    all_links: list[dict] = []

    for email in emails:
        body    = email.get("body_html") or email.get("body_plain", "")
        sender  = email.get("sender", "")
        subject = email.get("subject", "")

        raw    = extract_links(body, source_email=sender)
        before = len(all_links)

        for link in raw:
            if _normalize_url(link["url"]) not in seen:
                seen.add(_normalize_url(link["url"]))
                link["source_subject"] = subject
                all_links.append(link)

        log.debug("  %s → %d links (%d new)", subject[:60], len(raw), len(all_links) - before)

    # Resolve redirect domains (TLDR etc.) — replaces tracker URLs with real article URLs
    all_links = _resolve_redirects_parallel(all_links)

    # Re-sort: likely articles first
    all_links.sort(key=lambda x: not x["is_likely_article"])

    log.info(
        "Extracted %d unique links from %d emails (%d likely articles)",
        len(all_links),
        len(emails),
        sum(1 for l in all_links if l["is_likely_article"]),
    )
    return all_links


# ── Persistence ───────────────────────────────────────────────────────────────

def save_links(links: list[dict], run_id: str) -> Path:
    out_file = LINKS_DIR / f"{run_id}.json"
    payload  = {
        "run_id":          run_id,
        "extracted_at":    datetime.now(timezone.utc).isoformat(),
        "total":           len(links),
        "likely_articles": sum(1 for l in links if l["is_likely_article"]),
        "links":           links,
    }
    out_file.write_text(json.dumps(payload, indent=2, ensure_ascii=False))
    log.info("Links saved → %s  (%d total)", out_file, len(links))
    return out_file


def load_links(run_id: str) -> list[dict]:
    path = LINKS_DIR / f"{run_id}.json"
    if not path.exists():
        raise FileNotFoundError(f"No links file for run_id '{run_id}' at {path}")
    return json.loads(path.read_text())["links"]
