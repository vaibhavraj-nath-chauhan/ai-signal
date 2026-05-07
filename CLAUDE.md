# CLAUDE.md — AI Signal Project Guide

## What This Project Does

AI Signal is a local Python pipeline that reads AI newsletter emails, scrapes article content, analyses it with a local LLM (LM Studio), and sends a curated digest email.

```
Gmail API → scrape articles → LM Studio (Gemma) → HTML email → Gmail send
```

Entry point: `run.py`

---

## Project Structure

```
run.py                    ← pipeline entry point (5 steps)

app/
  gmail_reader.py         ← Gmail OAuth, fetch newsletters, save raw emails
  link_extractor.py       ← extract + clean + deduplicate links from HTML
  scraper.py              ← parallel article scraping (trafilatura + BS4)
  llm_client.py           ← LM Studio API client (analysis + morning brief)
  digest.py               ← HTML email builder + Gmail send

config/
  settings.py             ← all config loaded from .env, typed constants

data/
  raw_emails/{run_id}/    ← email payloads saved as JSON
  links/{run_id}.json     ← extracted link lists
  scraped/{run_id}/       ← one JSON file per scraped article
  latest_digest.html      ← HTML preview of latest digest
  logs/                   ← per-module rotating log files
```

---

## Pipeline Steps (run.py)

| Step | Module | Output |
|------|--------|--------|
| 1. Fetch emails | `gmail_reader` | `data/raw_emails/{run_id}/` |
| 2. Extract links | `link_extractor` | `data/links/{run_id}.json` |
| 3. Scrape articles | `scraper` | `data/scraped/{run_id}/` |
| 4. LLM analysis | `llm_client` | adds fields to article dicts |
| 5. Send digest | `digest` | HTML email + `data/latest_digest.html` |

---

## LLM Output Format

`llm_client.analyze_article()` returns JSON with these fields:

```json
{
  "summary": "2-3 sentences: what happened and why it matters",
  "category": "tools | usecases | research | business | engineering",
  "importance": 4,
  "key_insight": "one concrete actionable takeaway",
  "tags": ["tag1", "tag2"]
}
```

Rules:
- `importance`: 5 = MUST READ, 4 = HIGH, 3 = NOTABLE (never below 3)
- `category` must be exactly one of the five values above
- `tags`: 2–4 short lowercase keywords
- View Article links shown for all articles (if a URL is present)

---

## Content Priority

When analysing or scoring articles:

1. AI tools the reader can USE today (apps, APIs, open-source releases)
2. Real-world AI use cases and implementations
3. Research breakthroughs with practical implications
4. Business / funding / policy news in AI
5. Engineering tutorials and deep dives

---

## Key Conventions

- All paths resolved from `config/settings.py` — never hardcode paths
- Every module gets its logger via `from config.settings import get_logger`
- Run ID format: `YYYYMMDD_HHMMSS` — used as folder/file name for all outputs
- Gmail query always excludes `AI-Signal` label and `from:me` to avoid re-processing digests
- All blog links shown in email regardless of importance score
- LM Studio model: `google/gemma-4-e4b` (default, override via `LM_STUDIO_MODEL` in `.env`)
