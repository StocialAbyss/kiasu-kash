# Running your own Kiasu Kash

This guide is for developers who want to deploy their own copy of the bot. If you just want to use it, open [@kiasu_kash_bot](https://t.me/kiasu_kash_bot); see the [README](../README.md).

Setup takes about 20 minutes and runs on free tiers.

## How it works

```
Telegram ──webhook──▶ Vercel (FastAPI, app.py) ──▶ Google Sheets API ──▶ each user's own sheet
                              │
                              └──▶ Upstash Redis: encrypted Google token, sheet ID, unsaved previews
```

- **Google permission.** The bot asks for the `drive.file` scope only, so it can open just the spreadsheet it creates for each user.
- **Token storage.** Google refresh tokens are encrypted with Fernet before they're saved to Redis.
- **Webhook security.** Telegram calls are checked with the secret-token header. The OAuth `state` is HMAC-signed and expires after 15 minutes.
- **Confirm before save.** Each expense is held in Redis (24 hours max) until the user taps Save.
- **Recurring payments.** Stored per user in Redis. A daily Vercel Cron job (`vercel.json`, 01:00 UTC = 9am Singapore) calls `/api/cron`, which sends each due payment as an expense preview to confirm.

## 1. Create the Telegram bot

1. Message [@BotFather](https://t.me/BotFather), send `/newbot`, and copy the **bot token**.
2. Make up a long random **webhook secret** (letters, numbers, `_` and `-` only), for example:
   ```bash
   python -c "import secrets; print(secrets.token_urlsafe(32))"
   ```

## 2. Deploy to Vercel

1. Fork or clone this repo, then import it at [vercel.com/new](https://vercel.com/new). Vercel detects FastAPI automatically.
2. Under **Settings → Functions**, set the region close to your users and your Redis database (e.g. Singapore, `sin1`).
3. Note your production domain, e.g. `https://your-bot.vercel.app`.

## 3. Add Upstash Redis

In the Vercel project, open **Storage**, choose **Upstash for Redis**, create a free database in the same region, and connect it. This adds `KV_REST_API_URL` and `KV_REST_API_TOKEN`.

## 4. Set up Google OAuth

1. In [Google Cloud Console](https://console.cloud.google.com), create a project and enable the **Google Sheets API**.
2. Under **Google Auth Platform**:
   - **Branding:** app name, support email, home page `https://<domain>/`, privacy policy `https://<domain>/privacy`, terms `https://<domain>/terms`.
   - **Audience:** External. Add test users, or **Publish app** so anyone can connect.
   - **Data access:** add the scope `https://www.googleapis.com/auth/drive.file`.
   - **Clients:** create a **Web application** client with redirect URI `https://<domain>/oauth/callback`.
3. Copy the client ID and secret.

While the app is in Testing mode, Google expires users' access after 7 days. Publishing the app avoids this.

## 5. Environment variables

Add these in **Vercel → Settings → Environment Variables**, then redeploy.

| Name | Value |
|---|---|
| `TELEGRAM_BOT_TOKEN` | From BotFather |
| `TELEGRAM_WEBHOOK_SECRET` | Your random string |
| `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` | From step 4 |
| `ENCRYPTION_KEY` | `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"` |
| `BASE_URL` | `https://<domain>` (no trailing slash) |
| `BOT_USERNAME` | Your bot's username without `@` (shown on the website) |
| `CONTACT_EMAIL` | *(optional)* shown on the privacy and terms pages |
| `CURRENCY` / `TIMEZONE` | *(optional)* default `SGD` / `Asia/Singapore` |
| `SHEET_TITLE` | *(optional)* name of the sheet created for users, default `Kiasu Kash` |
| `CRON_SECRET` | Random string. Vercel sends it to `/api/cron` so only Vercel can trigger reminders |
| `ALLOWED_USER_IDS` | *(optional)* comma-separated Telegram IDs to make the bot private |
| `GOOGLE_SITE_VERIFICATION` | *(optional)* Search Console HTML-tag code, for Google brand verification |

Keep `ENCRYPTION_KEY` safe and don't change it. If it changes, every user has to reconnect.

## 6. Register the webhook

Open this once, and again whenever you change the bot's commands or update types:

```
https://<domain>/setup?secret=<TELEGRAM_WEBHOOK_SECRET>
```

You should see `"ok": true`. Then message your bot `/start`.

## Recurring reminders

`vercel.json` schedules `/api/cron` once a day. On the Hobby plan, Vercel runs it at some point within the scheduled hour. To test it by hand:

```
https://<domain>/api/cron?secret=<TELEGRAM_WEBHOOK_SECRET>&day=2026-12-05
```

`day` is optional and pretends today is that date.

## Project layout

```
app.py                  FastAPI app: webhook, confirm buttons, recurring, cron, OAuth, web pages
vercel.json             daily cron schedule for recurring reminders
expense_bot/
  config.py             environment variables
  parsing.py            "12.50 lunch" → amount, item, category
  google.py             OAuth + Sheets API: monthly tabs, formatting, read/write
  store.py              Upstash Redis + token encryption
  telegram.py           Telegram Bot API calls
  http.py               shared HTTP client (keeps connections alive)
  recurring.py          recurring payments: parsing "monthly on 5th", due dates
  pages.py              home, privacy and terms pages
  assets.py             embedded logo and icons (generated from assets/)
assets/                 logo source files
tests/                  end-to-end tests with fake Telegram, Google and Redis
```

## Running the tests

```bash
pip install -r requirements.txt -r requirements-dev.txt
pytest -q
```

## Troubleshooting

- **Bot doesn't reply.** Open `https://api.telegram.org/bot<TOKEN>/getWebhookInfo` and check `url` and `last_error_message`. Then check **Vercel → Logs**.
- **Buttons keep spinning.** Re-run the `/setup` link so Telegram sends button taps (`callback_query`) to the bot.
- **`redirect_uri_mismatch`.** The redirect URI in Google Cloud must exactly match `https://<domain>/oauth/callback`, and `BASE_URL` must use the same domain.
- **"Access blocked" from Google.** Add the account as a test user, or publish the app.
