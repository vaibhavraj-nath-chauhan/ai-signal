"""
Article scraper — fetches URLs and extracts clean article text.

Strategy (in order):
  1. trafilatura  — best-in-class boilerplate remover
  2. BeautifulSoup — fallback: grab <article> or <main> or largest <p> block
  3. OG/meta tags — last resort for JS-rendered SPAs

Security hardening:
  - SSRF guard: blocks private IPs, localhost, link-local ranges
  - Response size cap: refuses bodies > 5 MB
  - Scheme whitelist: only http / https
  - Filename sanitisation: slugs can never escape SCRAPED_DIR

Parallel execution via ThreadPoolExecutor.
Each scraped article is saved as data/scraped/{run_id}/{domain}_{slug}.json.
"""

from __future__ import annotations

import ipaddress
import json
import re
import socket
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

import requests
import trafilatura
from bs4 import BeautifulSoup

from config.settings import (
    SCRAPED_DIR,
    SCRAPER_MAX_RETRIES,
    SCRAPER_THREADS,
    SCRAPER_TIMEOUT,
    SCRAPER_USER_AGENT,
    get_logger,
)

log = get_logger("scraper")

_MIN_WORDS        = 50
_MAX_RESPONSE_MB  = 5
_MAX_RESPONSE_BYTES = _MAX_RESPONSE_MB * 1024 * 1024

_SESSION_HEADERS = {
    "User-Agent": SCRAPER_USER_AGENT,
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.5",
    "Accept-Encoding": "gzip, deflate, br",
    "DNT": "1",
    "Connection": "keep-alive",
    "Upgrade-Insecure-Requests": "1",
}


# ── SSRF guard ────────────────────────────────────────────────────────────────

# RFC-1918 private ranges, loopback, link-local (AWS/GCP metadata at 169.254.169.254)
_BLOCKED_NETWORKS: list[ipaddress.IPv4Network | ipaddress.IPv6Network] = [
    ipaddress.ip_network("127.0.0.0/8"),    # loopback
    ipaddress.ip_network("10.0.0.0/8"),     # private class A
    ipaddress.ip_network("172.16.0.0/12"),  # private class B
    ipaddress.ip_network("192.168.0.0/16"), # private class C
    ipaddress.ip_network("169.254.0.0/16"), # link-local / cloud metadata
    ipaddress.ip_network("0.0.0.0/8"),      # unspecified
    ipaddress.ip_network("::1/128"),        # IPv6 loopback
    ipaddress.ip_network("fc00::/7"),       # IPv6 unique-local
]

_BLOCKED_HOSTS: frozenset[str] = frozenset({
    "localhost",
    "metadata.google.internal",
    "169.254.169.254",   # AWS / GCP / Azure instance metadata
})

_ALLOWED_SCHEMES: frozenset[str] = frozenset({"http", "https"})


def _is_safe_url(url: str) -> tuple[bool, str]:
    """
    Verify a URL is safe to fetch.
    Blocks private IPs, localhost, cloud-metadata endpoints, non-http(s) schemes.
    Returns (safe: bool, reason: str).
    """
    try:
        parsed   = urlparse(url)
        scheme   = parsed.scheme.lower()
        hostname = (parsed.hostname or "").lower()

        if scheme not in _ALLOWED_SCHEMES:
            return False, f"scheme not allowed: {scheme!r}"

        if not hostname:
            return False, "no hostname"

        if hostname in _BLOCKED_HOSTS:
            return False, f"blocked host: {hostname}"

        # Resolve to IP and check against blocked ranges
        try:
            ip_str = socket.gethostbyname(hostname)
            ip     = ipaddress.ip_address(ip_str)
            for net in _BLOCKED_NETWORKS:
                if ip in net:
                    return False, f"private/reserved IP: {ip_str} is in {net}"
        except socket.gaierror as exc:
            # DNS failure — block rather than proceed blindly
            return False, f"DNS failed: {exc}"

        return True, ""

    except Exception as exc:
        return False, f"URL check error: {exc}"


# ── HTTP fetch ────────────────────────────────────────────────────────────────

_TERMINAL_STATUSES = {403, 404, 410, 451}


def _fetch_html(url: str, session: requests.Session) -> str | None:
    """
    Fetch raw HTML with:
      - SSRF guard (checked before every request)
      - 5 MB response cap (streamed to avoid memory bombs)
      - retry back-off on transient failures
    Returns HTML string or None on any failure.
    """
    safe, reason = _is_safe_url(url)
    if not safe:
        log.warning("SSRF guard blocked %s — %s", url, reason)
        return None

    for attempt in range(1, SCRAPER_MAX_RETRIES + 2):
        try:
            resp = session.get(
                url,
                timeout=SCRAPER_TIMEOUT,
                allow_redirects=True,
                stream=True,          # stream so we can enforce size cap
            )

            # After redirects, re-check the final URL for SSRF
            if resp.url != url:
                safe, reason = _is_safe_url(resp.url)
                if not safe:
                    log.warning("SSRF guard blocked redirect target %s — %s", resp.url, reason)
                    resp.close()
                    return None

            if resp.status_code in _TERMINAL_STATUSES:
                log.debug("HTTP %d — skipping %s", resp.status_code, url)
                resp.close()
                return None

            resp.raise_for_status()

            content_type = resp.headers.get("Content-Type", "")
            if "text/html" not in content_type and "application/xhtml" not in content_type:
                log.debug("Non-HTML content-type at %s: %s", url, content_type)
                resp.close()
                return None

            # Enforce size cap — read in chunks
            content_length = int(resp.headers.get("Content-Length", 0))
            if content_length > _MAX_RESPONSE_BYTES:
                log.warning("Content-Length %dMB exceeds cap — skipping %s",
                            content_length // 1024 // 1024, url)
                resp.close()
                return None

            chunks: list[bytes] = []
            total = 0
            for chunk in resp.iter_content(chunk_size=32_768):
                total += len(chunk)
                if total > _MAX_RESPONSE_BYTES:
                    log.warning("Response body exceeded %dMB cap — aborting %s",
                                _MAX_RESPONSE_MB, url)
                    resp.close()
                    return None
                chunks.append(chunk)

            return b"".join(chunks).decode("utf-8", errors="replace")

        except requests.exceptions.Timeout:
            log.warning("Timeout (%ds) on attempt %d — %s", SCRAPER_TIMEOUT, attempt, url)
        except requests.exceptions.TooManyRedirects:
            log.warning("Too many redirects — %s", url)
            return None
        except requests.exceptions.HTTPError as exc:
            status = exc.response.status_code if exc.response is not None else "?"
            log.warning("HTTP %s on attempt %d — %s", status, attempt, url)
        except requests.exceptions.RequestException as exc:
            log.warning("Request error on attempt %d — %s: %s", attempt, url, exc)

        if attempt <= SCRAPER_MAX_RETRIES:
            time.sleep(1.5 * attempt)

    return None


# ── Content extraction ────────────────────────────────────────────────────────

def _extract_with_trafilatura(html: str, url: str) -> tuple[str, str]:
    """Returns (title, content) via trafilatura. Empty strings on failure."""
    try:
        result = trafilatura.extract(
            html,
            url=url,
            include_comments=False,
            include_tables=False,
            no_fallback=False,
            favor_precision=True,
        )
        if not result:
            return "", ""
        meta  = trafilatura.extract_metadata(html, default_url=url)
        title = (meta.title or "") if meta else ""
        return title.strip(), result.strip()
    except Exception as exc:
        log.debug("trafilatura error on %s: %s", url, exc)
        return "", ""


def _extract_with_bs4(html: str) -> tuple[str, str]:
    """Returns (title, content) via BeautifulSoup as a fallback."""
    try:
        soup = BeautifulSoup(html, "lxml")
        for tag in soup(["script", "style", "nav", "footer", "header",
                          "aside", "form", "noscript", "iframe"]):
            tag.decompose()

        title = soup.title.string.strip() if soup.title and soup.title.string else ""

        body_el = (
            soup.find("article")
            or soup.find("main")
            or soup.find(id=re.compile(r"content|article|post|story", re.I))
            or soup.find(class_=re.compile(r"content|article|post|story|body", re.I))
        )
        paragraphs = body_el.find_all("p") if body_el else soup.find_all("p")
        content    = " ".join(p.get_text(" ", strip=True) for p in paragraphs)
        content    = re.sub(r"\s+", " ", content).strip()
        return title, content
    except Exception as exc:
        log.debug("BS4 extraction error: %s", exc)
        return "", ""


def _extract_meta_fallback(html: str) -> tuple[str, str]:
    """OG/meta-tag extractor for JS-rendered pages."""
    try:
        soup = BeautifulSoup(html, "lxml")

        def _meta(attr: str, val: str) -> str:
            tag = soup.find("meta", attrs={attr: val})
            return (tag.get("content") or "").strip() if tag else ""

        title = (
            _meta("property", "og:title")
            or _meta("name", "twitter:title")
            or (soup.title.string.strip() if soup.title and soup.title.string else "")
        )
        description = (
            _meta("property", "og:description")
            or _meta("name", "twitter:description")
            or _meta("name", "description")
        )
        return title, description
    except Exception:
        return "", ""


# ── Filename safety ───────────────────────────────────────────────────────────

def _safe_slug(url: str) -> str:
    """
    Generate a filesystem-safe filename slug from a URL path.
    Strips everything except word chars and hyphens — no dots, slashes, or
    traversal sequences can survive this filter.
    """
    path = urlparse(url).path.strip("/")
    slug = re.sub(r"[^\w\-]", "_", path)
    # Take last 60 chars so very long paths don't hit filesystem limits
    return slug[-60:] or "index"


def _safe_domain(url: str) -> str:
    try:
        domain = urlparse(url).netloc.removeprefix("www.")
        return re.sub(r"[^\w\-]", "_", domain)[:30]
    except Exception:
        return "unknown"


# ── Single article scrape ─────────────────────────────────────────────────────

def scrape_article(link: dict, session: requests.Session) -> dict:
    """
    Scrape and extract one article.
    Returns a dict with url, domain, title, content, word_count,
    scraped_at, source_email, success, error, js_rendered.
    """
    url    = link["url"]
    domain = _safe_domain(url).replace("_", ".")

    base: dict = {
        "url":            url,
        "domain":         domain,
        "title":          link.get("anchor_text", ""),
        "content":        "",
        "word_count":     0,
        "scraped_at":     datetime.now(timezone.utc).isoformat(),
        "source_email":   link.get("source_email", ""),
        "source_subject": link.get("source_subject", ""),
        "success":        False,
        "error":          None,
        "js_rendered":    False,
    }

    html = _fetch_html(url, session)
    if html is None:
        base["error"] = "fetch_failed"
        return base

    title, content = _extract_with_trafilatura(html, url)

    if len(content.split()) < _MIN_WORDS:
        log.debug("trafilatura thin on %s — trying BS4", domain)
        bs_title, bs_content = _extract_with_bs4(html)
        if len(bs_content.split()) > len(content.split()):
            content = bs_content
            title   = title or bs_title

    js_rendered = False
    if len(content.split()) < _MIN_WORDS:
        log.debug("BS4 also thin on %s — trying OG/meta tags", domain)
        meta_title, meta_desc = _extract_meta_fallback(html)
        if meta_desc:
            content     = meta_desc
            title       = title or meta_title
            js_rendered = True

    if not title:
        title = link.get("anchor_text", "")

    word_count = len(content.split())
    if word_count < _MIN_WORDS:
        base.update({"error": f"thin_content ({word_count} words)",
                     "title": title, "content": content,
                     "word_count": word_count, "js_rendered": js_rendered})
        return base

    base.update({"title": title, "content": content,
                 "word_count": word_count, "js_rendered": js_rendered,
                 "success": True})
    return base


# ── Persistence ───────────────────────────────────────────────────────────────

def _save_article(article: dict, run_id: str) -> Path:
    """
    Save article JSON to data/scraped/{run_id}/{domain}__{slug}.json
    The filename is fully sanitised — no path traversal is possible.
    """
    run_dir = SCRAPED_DIR / run_id
    run_dir.mkdir(parents=True, exist_ok=True)

    domain_safe = _safe_domain(article["url"])
    slug        = _safe_slug(article["url"])
    filename    = run_dir / f"{domain_safe}__{slug}.json"

    counter = 1
    while filename.exists():
        filename = run_dir / f"{domain_safe}__{slug}_{counter}.json"
        counter += 1

    filename.write_text(json.dumps(article, indent=2, ensure_ascii=False))
    return filename


# ── Parallel runner ───────────────────────────────────────────────────────────

def scrape_links(links: list[dict], run_id: str, max_workers: int = SCRAPER_THREADS) -> dict:
    """
    Scrape a list of link dicts in parallel.
    Returns {scraped: [...], failed: [...], stats: {total, success, failed}}.
    """
    if not links:
        log.warning("No links to scrape")
        return {"scraped": [], "failed": [], "stats": {"total": 0, "success": 0, "failed": 0}}

    log.info("Scraping %d links | threads=%d timeout=%ds retries=%d",
             len(links), max_workers, SCRAPER_TIMEOUT, SCRAPER_MAX_RETRIES)

    session = requests.Session()
    session.headers.update(_SESSION_HEADERS)

    scraped: list[dict] = []
    failed:  list[dict] = []

    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        futures = {pool.submit(scrape_article, link, session): link for link in links}
        for future in as_completed(futures):
            link = futures[future]
            try:
                article = future.result()
            except Exception as exc:
                log.error("Unhandled error scraping %s: %s", link["url"], exc)
                failed.append({"url": link["url"], "error": str(exc)})
                continue

            if article["success"]:
                path = _save_article(article, run_id)
                log.info("  ✓ [%4d w]  %-35s  %s",
                         article["word_count"], article["domain"], path.name)
                scraped.append(article)
            else:
                log.warning("  ✗ %-35s  %s", article["domain"], article.get("error", ""))
                failed.append({"url": article["url"], "error": article.get("error")})

    session.close()
    stats = {"total": len(links), "success": len(scraped), "failed": len(failed)}
    log.info("Done — %d/%d ok, %d failed", stats["success"], stats["total"], stats["failed"])
    return {"scraped": scraped, "failed": failed, "stats": stats}


def load_scraped_articles(run_id: str) -> list[dict]:
    run_dir = SCRAPED_DIR / run_id
    if not run_dir.exists():
        raise FileNotFoundError(f"No scraped data for run_id '{run_id}' at {run_dir}")
    articles = []
    for f in sorted(run_dir.glob("*.json")):
        try:
            articles.append(json.loads(f.read_text()))
        except json.JSONDecodeError as exc:
            log.warning("Corrupt scraped file %s: %s", f.name, exc)
    log.info("Loaded %d articles from %s", len(articles), run_dir)
    return articles
