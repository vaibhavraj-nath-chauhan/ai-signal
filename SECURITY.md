# Security Policy

## Supported Versions

| Version | Supported |
|---------|-----------|
| 1.x     | ✅        |
| < 1.0   | ❌        |

## Reporting a Vulnerability

**Please do not open a public GitHub issue for security vulnerabilities.**

Two ways to report privately:

1. **Email**: `vaibhavrajnathchauhan24@gmail.com` (subject line: `[SECURITY] AI Signal: <short description>`)
2. **GitHub Security Advisory**: [Report a vulnerability](../../security/advisories/new)

Please include:
- A clear description of the vulnerability
- Steps to reproduce
- Potential impact
- A suggested fix, if you have one

You'll receive an acknowledgement within **48 hours** and a remediation timeline within **7 days**.

---

## Security Model

AI Signal runs entirely on your own machine and your own Google account. Nothing is uploaded to a third-party service.

| Concern | Mitigation |
|---------|-----------|
| **SSRF** (server-side request forgery) | Private IP ranges and cloud metadata endpoints blocked before any outbound HTTP request — see `app/scraper.py` |
| **Prompt injection** | Scraped content is sanitised in `app/sanitizer.py` before reaching the LLM; injection patterns are wrapped in `[CONTENT: …]` markers, not deleted |
| **Response size DoS** | Each scraped page is capped at 5 MB (streamed read with abort) |
| **Path traversal** | Article filenames slugified and sanitised before disk writes |
| **Credential leak via git** | All credential paths (`credentials/`, `.env`, legacy `credentials.json`, `data/gmail_token.json`) are gitignored by default |
| **LLM output trust** | LLM responses are validated and truncated before inclusion in the digest email |

---

## Credentials handling

Sensitive files live under `credentials/`:

```
credentials/
├── README.md            ← tracked (no secrets)
├── .gitkeep             ← tracked (empty)
├── credentials.json     ← GITIGNORED — your Google OAuth client
└── gmail_token.json     ← GITIGNORED — cached access token
```

The `.gitignore` rule `credentials/*` (with `!credentials/README.md` and `!credentials/.gitkeep`) ensures only tracked files can be committed. Even if you `git add credentials/credentials.json` explicitly, git will refuse — try it.

### If you accidentally commit a credential file

1. **Immediately revoke the OAuth client** in [Google Cloud Console](https://console.cloud.google.com/apis/credentials).
2. Create a new OAuth client and download the new JSON.
3. Save it as `credentials/credentials.json`.
4. Run `python run.py --setup` to re-authenticate.
5. Delete the old commit from git history (e.g., `git filter-repo` or `BFG Repo-Cleaner`) and force-push. Note: the credential is still leaked to anyone who saw the commit before you cleaned it — rotation in step 1 is what actually protects you.

### OAuth scopes requested

| Scope | Why |
|-------|-----|
| `gmail.readonly` | Read newsletter emails |
| `gmail.send` | Send the digest email |
| `gmail.labels` | Create the `AI-Signal` label |
| `gmail.modify` | Apply the label to processed emails (so they're not re-processed) |

The pipeline never reads emails outside the senders you configure in `data/senders.json`.

To revoke at any time: [myaccount.google.com/permissions](https://myaccount.google.com/permissions) → remove `AI Signal`.

---

## Docker security notes

- The container runs as a **non-root user** (UID 1001, name `aisignal`).
- `credentials/` is bind-mounted; nothing sensitive is baked into the image.
- `.dockerignore` excludes `.env`, `credentials/`, and all runtime data from the build context.
- The image is built from `python:3.11-slim` with no shell access surfaces beyond what `python` provides.

---

## Auditable scope

The full source is ~1,500 lines of Python across `app/`, `config/`, `scripts/`, and `run.py`. Anyone can audit the pipeline end-to-end in an afternoon:

```bash
git clone https://github.com/yourusername/ai-signal.git
cd ai-signal
wc -l app/*.py config/*.py scripts/*.py run.py
```

If you find anything that contradicts this security model, please follow the reporting process above.
