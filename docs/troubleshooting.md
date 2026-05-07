# Troubleshooting

Start with the doctor script — it catches most problems automatically:

```bash
make doctor
# or
python scripts/doctor.py
```

---

## Gmail issues

### "No newsletters found"

The pipeline ran but fetched 0 emails.

**Check 1 — Verify your senders:**
```bash
python run.py --list-senders
```
Compare the listed email addresses against the actual "From" address in your inbox. Even one character off means no match.

**Check 2 — Check the time window:**
```bash
python run.py --hours 72   # look back 3 days
```
If newsletters appear, your newsletters arrive on a different schedule than the 24h default.

**Check 3 — Check the Gmail label:**
Emails already labelled `AI-Signal` are excluded from future runs. If you ran the pipeline before and emails got labelled, you need to extend `--hours` to look beyond when they were labelled, or remove the label manually in Gmail.

**Check 4 — Confirm newsletters are in your inbox:**
Open Gmail and search: `from:dan@tldrnewsletter.com` (replace with your sender). If nothing comes up, you may not be subscribed or newsletters are going to Spam.

---

### "Access blocked: this app has not completed Google verification"

You forgot to add yourself as a test user.

1. [console.cloud.google.com](https://console.cloud.google.com/) → select your project
2. **APIs & Services** → **OAuth consent screen** → **Audience**
3. **Test users** → **+ Add Users** → your Gmail address → Save
4. Delete the token and re-auth: `rm credentials/gmail_token.json && python run.py --setup`

---

### "Error 400: redirect_uri_mismatch"

You created a **Web application** credential instead of **Desktop app**.

1. Go to **APIs & Services** → **Credentials**
2. Delete the existing OAuth client
3. **+ Create Credentials** → **OAuth client ID** → **Desktop app**
4. Download new JSON → save it as `credentials/credentials.json`
5. Delete token: `rm credentials/gmail_token.json`
6. Re-auth: `python run.py --setup`

---

### "Token has been expired or revoked"

```bash
rm credentials/gmail_token.json
python run.py --setup
```

---

### Gmail token expired after months

Google OAuth tokens for apps in "Testing" mode expire after 7 days of inactivity.

Options:
1. Re-authenticate each week: `python run.py --setup`
2. Publish your OAuth app to production (removes the 7-day limit):
   - Google Cloud Console → OAuth consent screen → **Publish App**
   - You don't need Google's review for personal use — publishing just removes the expiry

---

## LLM issues

### "LLM not reachable — skipping analysis"

The LLM server is not running or is on the wrong port.

**LM Studio:** Open the app → **Local Server** tab → click **Start Server**. Verify it says `Running` and shows port `1234`.

**Ollama:** 
```bash
ollama serve       # start the server
ollama list        # confirm a model is downloaded
```

**Docker + Ollama:**
```bash
make docker-ollama-up
```

**Custom URL:** If your server runs on a different port, set `LLM_API_URL` in `.env`:
```
LLM_API_URL=http://localhost:11434/v1
```

---

### "Configured model not found in loaded models"

The model identifier in `LLM_MODEL` doesn't match what's loaded in your LLM server.

**LM Studio:** Look at the model name shown at the top of the Local Server tab. Copy it exactly.

**Ollama:**
```bash
ollama list   # shows model names like gemma3:4b, llama3.1:8b
```
Set `LLM_MODEL` to exactly what `ollama list` shows.

---

### LLM produces malformed JSON

The model occasionally fails to produce valid JSON for the analysis schema. AI Signal retries once with a simplified prompt, then falls back to safe defaults (importance=3, generic tags, no summary).

If this happens often:
- Try a larger or more instruction-tuned model (e.g., mistral-7b-instruct instead of base gemma)
- Reduce `SCRAPER_THREADS` so the model gets more time per article
- Check `data/logs/llm_client.log` for the raw LLM output

---

### Analysis is very slow

On CPU-only machines, each article takes 20–60 seconds for a 4B model.

**Options:**
1. Use a smaller model (3B or fewer parameters)
2. Enable GPU in LM Studio: Settings → GPU offload → drag slider to max
3. Reduce the number of articles: use fewer newsletter senders
4. Run overnight and use `--hours 24` the next morning

---

## Scraping issues

### Many articles fail to scrape

Some sites block automated requests. AI Signal uses a browser-like user-agent and retries with backoff, but aggressively anti-bot sites (Medium behind paywall, Bloomberg, FT) will return minimal content.

This is expected — the article still appears in the digest with whatever content was accessible (sometimes just the title and meta description).

---

### "Response too large — skipping"

AI Signal caps article responses at 5 MB to prevent memory issues. This is rare for normal articles. If it happens, the article is excluded from the digest.

---

### Links from newsletters aren't resolving

Some newsletters (TLDR, Beehiiv, Substack) wrap links in tracking URLs. AI Signal automatically resolves these for known redirect domains.

If a newsletter uses a new tracker pattern, add the redirect domain to `_REDIRECT_DOMAINS` in `app/link_extractor.py`:

```python
_REDIRECT_DOMAINS: frozenset[str] = frozenset({
    "tracking.tldrnewsletter.com",
    "link.mail.beehiiv.com",
    "your-new-redirect.example.com",   # ← add here
})
```

---

## Email sending issues

### Digest email not arriving

**Check spam:** Search Gmail for `from:me subject:"AI Signal"`.

**Check the label:** Open Gmail → look for an `AI-Signal` label in the left sidebar. Digest emails are labelled automatically.

**Run with `--dry-run`:** This skips sending and saves `data/latest_digest.html` locally. Open it in a browser to confirm the digest was generated:
```bash
python run.py --dry-run
open data/latest_digest.html    # macOS
```

**Check logs:**
```bash
cat data/logs/digest.log
```

---

### Digest arrives but is empty / has no articles

This usually means the scraper found no usable content. Check:
```bash
cat data/logs/scraper.log
cat data/logs/link_extractor.log
```

Look for lines mentioning the number of links extracted and successfully scraped.

---

## General debugging

### Enable verbose logging

In `.env`:
```
LOG_LEVEL=DEBUG
```

All modules write detailed logs to `data/logs/`:

```
data/logs/run.log             ← pipeline orchestration
data/logs/gmail_reader.log    ← email fetching
data/logs/link_extractor.log  ← URL extraction and redirect resolution
data/logs/scraper.log         ← per-article scraping results
data/logs/llm_client.log      ← LLM requests and responses
data/logs/digest.log          ← email building and sending
```

### Clean all runtime data and start fresh

```bash
make clean-data
python run.py --hours 48   # re-fetch last 2 days
```

---

## Still stuck?

1. Run `make doctor` and paste the output in your issue
2. Run with `LOG_LEVEL=DEBUG`, reproduce the issue, then attach the relevant log file from `data/logs/`
3. [Open a GitHub issue](https://github.com/yourusername/ai-signal/issues/new?template=bug_report.md)
