"""
Content sanitizer — cleans scraped text before it touches the LLM or email.

Handles:
  - Control characters (null bytes, ANSI escape codes)
  - Prompt injection patterns targeting the local LLM
  - Oversized strings that would blow out the context window
"""

from __future__ import annotations

import re

from config.settings import get_logger

log = get_logger("sanitizer")

# ── Limits ────────────────────────────────────────────────────────────────────

MAX_TITLE_CHARS   = 300
MAX_CONTENT_CHARS = 4000   # safe window for a 4B model
MAX_SUMMARY_CHARS = 600


# ── Control-character strip ───────────────────────────────────────────────────

# Null bytes, ANSI escape sequences, other non-printable control chars
# Keeps: printable ASCII, newlines, tabs, and all Unicode above U+009F
_CONTROL_CHARS_RE = re.compile(
    r"\x1b(?:\[[0-9;]*[a-zA-Z]|[@-_][0-?]*[ -/]*[@-~])"  # ANSI escape sequences (full)
    r"|[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]"                  # C0 controls (keep \t \n \r)
)


def _strip_control_chars(text: str) -> str:
    return _CONTROL_CHARS_RE.sub("", text)


# ── Prompt injection neutralizer ──────────────────────────────────────────────

# Patterns that commonly appear in prompt injection payloads.
# We don't delete them — we prefix with [CONTENT] to flag them as user data,
# not instructions. Deletion would silently alter article text.
_INJECTION_PATTERNS: list[re.Pattern] = [
    re.compile(r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions?", re.I),
    re.compile(r"disregard\s+(all\s+)?(previous|prior|above)\s+instructions?", re.I),
    re.compile(r"forget\s+(all\s+)?(previous|prior|above)\s+instructions?", re.I),
    re.compile(r"you\s+are\s+now\s+(?:a\s+)?(?:an?\s+)?(?:new\s+)?", re.I),
    re.compile(r"new\s+instructions?\s*:", re.I),
    re.compile(r"system\s*prompt\s*:", re.I),
    re.compile(r"<\s*/?system\s*>", re.I),          # <system> tags
    re.compile(r"<\s*/?instructions?\s*>", re.I),
    re.compile(r"\[INST\]|\[/INST\]", re.I),         # Llama instruction tokens
    re.compile(r"###\s*(?:instruction|system|human|assistant)", re.I),
    re.compile(r"return\s+only\s+(?:valid\s+)?json", re.I),
    re.compile(r"output\s+(?:only\s+)?(?:the\s+following|this)\s+json", re.I),
]


def _neutralize_injections(text: str) -> str:
    """
    Prefix detected injection patterns with a marker so the LLM treats
    them as quoted content rather than real instructions.
    """
    original = text
    for pattern in _INJECTION_PATTERNS:
        text = pattern.sub(lambda m: f"[CONTENT: {m.group(0)}]", text)
    if text != original:
        log.warning("Prompt injection pattern detected and neutralized in content")
    return text


# ── Public API ────────────────────────────────────────────────────────────────

def sanitize_title(title: str) -> str:
    title = _strip_control_chars(title)
    title = _neutralize_injections(title)
    return title[:MAX_TITLE_CHARS].strip()


def sanitize_content(content: str) -> str:
    content = _strip_control_chars(content)
    content = _neutralize_injections(content)
    return content[:MAX_CONTENT_CHARS].strip()


def sanitize_summary(summary: str) -> str:
    """For LLM-generated summaries — lighter pass, just control chars."""
    summary = _strip_control_chars(summary)
    return summary[:MAX_SUMMARY_CHARS].strip()


def sanitize_article(article: dict) -> dict:
    """
    Sanitize an article dict in-place before it's sent to the LLM.
    Modifies: title, content. Returns the same dict.
    """
    if "title" in article:
        article["title"] = sanitize_title(article["title"])
    if "content" in article:
        article["content"] = sanitize_content(article["content"])
    return article
