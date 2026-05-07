# Credentials Directory

This folder holds OAuth credentials. **Nothing here is committed to git** except this README and `.gitkeep`.

## What lives here

| File | Created by | Purpose |
|------|-----------|---------|
| `credentials.json` | You (downloaded from Google Cloud Console) | OAuth client ID for the Gmail API |
| `gmail_token.json` | The pipeline (after `make gmail-auth`) | Cached access/refresh token; auto-refreshed on each run |

## Setup

1. Follow [`docs/google-credentials.md`](../docs/google-credentials.md) to create OAuth credentials in Google Cloud Console.
2. Save the downloaded JSON as `credentials/credentials.json` (rename if needed).
3. Run `make gmail-auth` (or `python run.py --setup`). A browser opens, you grant access, and `gmail_token.json` is created automatically.

## Security

- The folder is gitignored except `README.md` and `.gitkeep`.
- The pipeline only reads from this folder — never writes anywhere else for credentials.
- To revoke access: delete `gmail_token.json`, or revoke at [myaccount.google.com/permissions](https://myaccount.google.com/permissions).
- If you ever accidentally commit `credentials.json` or `gmail_token.json`: **rotate the OAuth client immediately** in Google Cloud Console — the file alone is enough to act as your app.

## Docker

When running in Docker, this folder is bind-mounted **read-only** at `/app/credentials/`. The Gmail token written by the OAuth flow goes to `/app/credentials/gmail_token.json` on the host (because the bind-mount is two-way for that container path).

If you prefer keeping the token outside this folder, set `GMAIL_TOKEN_FILE` in `.env` to a different path.

## Backwards compatibility

Old installs that have `credentials.json` at the project root (and `data/gmail_token.json`) will continue to work — the pipeline auto-detects and uses those if found, with no migration required.
