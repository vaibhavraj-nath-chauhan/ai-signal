# Adding Newsletter Sources

AI Signal works with any newsletter that lands in your Gmail inbox. You tell it which sender email addresses to watch, and it fetches everything from those senders.

---

## Built-in defaults

If you haven't configured any senders, these defaults are used automatically:

| Newsletter | Sender email | Focus |
|------------|-------------|-------|
| TLDR AI | `dan@tldrnewsletter.com` | Daily AI news, tools, research |
| The Rundown AI | `news@daily.therundown.ai` | GPT-style summaries of top AI stories |
| Ben's Bites | `bensbites@substack.com` | Curated AI tools and business news |
| Lazy AI | `lazyai@substack.com` | Weekly roundup, lighter tone |

These are good starting newsletters and cover the main AI space well. You can add more or replace them with your own subscriptions.

---

## How to find a newsletter's sender email

### Method 1 — Check an email in Gmail

1. Open Gmail → find a newsletter email
2. Click the sender name at the top of the email
3. In the popup, copy the email address shown (not just the display name)

### Method 2 — View the raw "From" header

1. Open the newsletter email
2. Click the three-dot menu (⋮) → **Show original**
3. Look for the `From:` header near the top — it shows the real sender address

### Method 3 — Click "Reply" and check the To field

1. Open the newsletter → click **Reply**
2. The To field will show the real sender email
3. Close without sending

---

## Adding a sender

### Via CLI (interactive)

```bash
python run.py --add-sender
# or
make add-sender
```

You'll be prompted:
```
Newsletter sender email: news@example-newsletter.com
Display name: Example AI Newsletter
```

### By editing the JSON directly

Edit `data/senders.json`:

```json
[
  {"email": "dan@tldrnewsletter.com", "name": "TLDR AI"},
  {"email": "news@your-newsletter.com", "name": "Your Newsletter"}
]
```

The file is created automatically on first run. You can also start from the example:
```bash
cp data/senders.example.json data/senders.json
```

---

## Listing and removing senders

```bash
python run.py --list-senders   # show all configured senders
python run.py --remove-sender  # interactive removal
```

---

## Recommended AI newsletters to add

These are worth subscribing to if you haven't already. All are free.

| Newsletter | Website | Sender address |
|------------|---------|---------------|
| TLDR AI | tldr.tech/ai | `dan@tldrnewsletter.com` |
| The Rundown AI | therundown.ai | `news@daily.therundown.ai` |
| Ben's Bites | bensbites.co | `bensbites@substack.com` |
| The Batch (DeepLearning.AI) | deeplearning.ai/the-batch | check your inbox |
| Superhuman AI | superhumanai.com | check your inbox |
| AI Breakfast | aibreakfast.com | check your inbox |
| Import AI (Jack Clark) | importai.substack.com | check your inbox |
| The Neuron | theneurondaily.com | check your inbox |
| Mindstream | mindstream.news | check your inbox |

For the newsletters that say "check your inbox": subscribe on their website, then forward yourself one email and check the raw From header (Method 2 above).

---

## How AI Signal decides what to scrape

Not every link in a newsletter gets scraped — AI Signal filters out:
- Unsubscribe links
- Social media profiles (Twitter, LinkedIn company pages, etc.)
- Image files
- Known tracking / redirect domains
- Duplicate links across newsletters

It keeps links that look like articles: tech publishers, blogs, research papers (arxiv), GitHub repos, etc.

You don't need to configure any of this — the filtering is automatic.

---

## Tips

- **More senders = richer digest.** 3–5 newsletters is a good starting point. Beyond 8–10 you may get more articles than your LLM can analyse in a reasonable time.
- **The pipeline deduplicates across newsletters.** If three newsletters link to the same article, it's only scraped and analysed once.
- **Tune `USER_INTERESTS` in `.env`** to boost articles that match your focus area. Example: `USER_INTERESTS=kubernetes,mlops,rag,fine-tuning` gives a +1 importance score to articles mentioning those keywords.
