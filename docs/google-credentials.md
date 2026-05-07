# Creating Google OAuth Credentials

This is a one-time setup. It takes about 5 minutes and gives AI Signal permission to read newsletters and send your digest from your Gmail account.

> You do not need to pay for anything. This uses a free Google Cloud project with the free tier of the Gmail API.

---

## Step 1 — Create a Google Cloud project

1. Open [console.cloud.google.com](https://console.cloud.google.com/)
2. Click the project dropdown at the top → **New Project**
3. Name it `AI Signal` (or anything you like) → **Create**
4. Make sure the new project is selected in the dropdown

---

## Step 2 — Enable the Gmail API

1. In the left sidebar: **APIs & Services** → **Library**
2. Search for `Gmail API`
3. Click **Gmail API** → **Enable**

---

## Step 3 — Configure the OAuth consent screen

1. **APIs & Services** → **OAuth consent screen**
2. Choose **External** → **Create**
3. Fill in the required fields:
   - **App name**: `AI Signal`
   - **User support email**: your email
   - **Developer contact information**: your email
4. Click **Save and Continue** through the remaining screens (Scopes and Test Users can be skipped for now)
5. Click **Back to Dashboard**

---

## Step 4 — Add yourself as a test user

> This step is required. Without it you'll get "Access blocked: app has not completed Google verification".

1. **APIs & Services** → **OAuth consent screen** → **Audience** tab
2. Under **Test users** → **+ Add Users**
3. Enter your Gmail address → **Save**

---

## Step 5 — Create OAuth credentials

1. **APIs & Services** → **Credentials**
2. **+ Create Credentials** → **OAuth client ID**
3. **Application type**: choose **Desktop app**
4. **Name**: `AI Signal Desktop`
5. Click **Create**
6. A dialog shows your client ID and secret — click **Download JSON**
7. The downloaded file has a name like `client_secret_123...apps.googleusercontent.com.json`
8. **Rename it to `credentials.json`** and place it inside the `credentials/` folder of your `ai-signal/` project

Your project should now contain:
```
ai-signal/
├── credentials/
│   ├── README.md
│   └── credentials.json    ← the file you just downloaded and renamed
├── run.py
└── ...
```

> **Already on an older install?** If you have `credentials.json` at the project root (legacy location), it still works — the pipeline auto-detects it. No migration required, but moving it into `credentials/` is recommended for clarity.

---

## Step 6 — Authenticate

Run:
```bash
python run.py --setup
# or
make gmail-auth
```

A browser window opens. Select your Gmail account → click **Allow** (you may need to click "Continue" past a warning since the app hasn't been verified by Google — this is expected for personal apps).

On success you'll see: `Gmail authentication successful` and a file `credentials/gmail_token.json` is created.

---

## Token refresh

The token is valid indefinitely as long as you don't revoke it. If it expires (rare), delete it and re-run setup:

```bash
rm credentials/gmail_token.json
python run.py --setup
```

---

## Security notes

- The whole `credentials/` folder is gitignored — only `credentials/README.md` and `.gitkeep` are tracked. Even an explicit `git add credentials/credentials.json` will be refused.
- The OAuth scopes requested are minimal: read newsletters, send digest, create the `AI-Signal` label. The pipeline only reads from senders you configure in `data/senders.json`.
- To revoke access at any time: [Google Account → Security → Third-party apps](https://myaccount.google.com/permissions) → remove `AI Signal`.
- If a credential file ever leaks to git history: **rotate the OAuth client immediately** in Google Cloud Console. See [SECURITY.md](../SECURITY.md) for the full incident-response checklist.

---

## Troubleshooting

**"Error 400: redirect_uri_mismatch"**
→ You created a **Web application** credential instead of **Desktop app**. Delete it and create a new one with type "Desktop app".

**"Access blocked: app has not completed Google verification"**
→ You forgot Step 4 (add yourself as a test user). Go back and add your Gmail address.

**"This app is blocked" warning**
→ Click "Continue" or "Advanced → Go to AI Signal (unsafe)". This warning appears for unverified personal apps — it's safe to continue with your own project.

**Browser doesn't open**
→ The CLI prints a URL. Copy it manually and paste it into your browser.
