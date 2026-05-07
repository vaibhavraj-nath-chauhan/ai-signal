# AI Signal — Documentation

> Turn your AI newsletter subscriptions into a curated morning digest, powered by a local LLM.

---

## Quick links

| | |
|--|--|
| [Setup guide](setup.md) | Full installation walkthrough, Docker, scheduling |
| [Google credentials](google-credentials.md) | Step-by-step guide to creating Gmail OAuth credentials |
| [Adding newsletters](adding-newsletters.md) | How to find sender emails and configure sources |
| [Models and hardware](models-and-hardware.md) | Which LLM to use, RAM requirements, LM Studio vs Ollama |
| [Troubleshooting](troubleshooting.md) | Common issues and how to fix them |

---

## 3-step quick start

```bash
# 1. Clone and install
git clone https://github.com/yourusername/ai-signal.git && cd ai-signal
make setup

# 2. Add Google OAuth credentials
#    See docs/google-credentials.md (5 min, one-time)
#    Save the downloaded JSON as credentials/credentials.json
make gmail-auth        # opens browser → click Allow

# 3. Start your LLM and run
make run               # digest lands in your inbox
```

If anything fails, run `make doctor` — it checks every prerequisite and tells you what's wrong.

---

## How the pipeline works

```
┌─────────────┐    ┌───────────────┐    ┌──────────────┐
│  Gmail API  │───▶│ Extract links │───▶│ Scrape pages │
│ (newsletters│    │ + resolve     │    │ (trafilatura │
│  inbox)     │    │   redirects   │    │  + BS4)      │
└─────────────┘    └───────────────┘    └──────┬───────┘
                                               │
                                               ▼
┌─────────────┐    ┌───────────────┐    ┌──────────────┐
│ Gmail send  │◀───│  Build HTML   │◀───│  Local LLM   │
│ (digest     │    │  email digest │    │  (LM Studio  │
│  email)     │    │               │    │  or Ollama)  │
└─────────────┘    └───────────────┘    └──────────────┘
```

Each article is scored 3–5 (NOTABLE → HIGH → MUST READ) by the LLM. Articles matching your `USER_INTERESTS` keywords get a +1 boost.

---

## Configuration at a glance

The only required file is `credentials/credentials.json` (the OAuth client you download from Google). Everything else has defaults.

| File | Required | Purpose |
|------|----------|---------|
| `credentials/credentials.json` | **Yes** | Google OAuth client (downloaded from Cloud Console) |
| `credentials/gmail_token.json` | Auto | Cached OAuth token, created by `make gmail-auth` |
| `.env` | No | Override any default setting |
| `data/senders.json` | No | Custom newsletter list (built-in defaults used if absent) |

---

## Getting help

- Run `make doctor` — checks all prerequisites and explains what's wrong
- Check `data/logs/` — each pipeline module writes a rotating log
- [Open an issue](https://github.com/yourusername/ai-signal/issues)
