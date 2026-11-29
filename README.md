# Kiasu Kash 💸

*Track every cent. Don't kena caught off guard.*

A personal expense tracker. Text a Telegram bot what you spent, and it logs the expense into a Google Sheet in your own Drive. Runs free on Vercel.

```
You:  12.50 chicken rice
Bot:  ✅ Logged SGD 12.50 — chicken rice [food] (#1)
      Today so far: SGD 12.50
```

## How it works

```
Telegram ──webhook──▶ Vercel (FastAPI, app.py) ──▶ Google Sheets API ──▶ user's sheet
                              │
                              └──▶ Upstash Redis: per-user encrypted Google token + sheet ID
```

- **Google permission:** the bot uses the `drive.file` scope, so it can only open the one spreadsheet it creates for that user. It cannot see anything else in their Drive.
- **Token storage:** Google tokens are encrypted (Fernet) before they're saved to Redis.
- **Webhook security:** webhook calls are checked with Telegram's secret-token header, and the OAuth `state` is signed and expires after 15 minutes.

## Setup (about 20 minutes)

### 1. Telegram bot
1. Message [@BotFather](https://t.me/BotFather), send `/newbot`, and copy the **bot token**.
2. Make up a long random string to use as your **webhook secret** (letters, numbers, `_` and `-` only).

### 2. Push to GitHub and import into Vercel
1. Push this folder to your GitHub repo.
2. Go to [vercel.com/new](https://vercel.com/new), import the repo, and deploy. Vercel detects FastAPI automatically.
3. Note your production URL, e.g. `https://telegram-expense-tracker.vercel.app`.

### 3. Upstash Redis (free)
In your Vercel project, go to **Storage** (or the Marketplace), choose **Upstash Redis**, create it, and connect it to the project. This sets `KV_REST_API_URL` and `KV_REST_API_TOKEN` for you.

### 4. Google Cloud OAuth
1. In [console.cloud.google.com](https://console.cloud.google.com), create a project.
2. Go to **APIs & Services → Library** and enable the **Google Sheets API**.
3. Go to **Google Auth Platform → Branding / Audience** (the OAuth consent screen):
   - Set User type to **External**, then fill in the app name and your email.
   - Under **Data access**, add the scope `https://www.googleapis.com/auth/drive.file`.
   - Under **Audience**, add yourself (and any friends) as **test users**.
4. Go to **Clients → Create client → Web application**:
   - Set the authorized redirect URI to `https://<your-vercel-url>/oauth/callback`.
   - Copy the **Client ID** and **Client secret**.

> ⚠️ **The 7-day catch:** while the Google app is in *Testing*, Google expires each user's access after 7 days. The bot will then ask them to tap Reconnect, and their existing sheet is kept. To avoid this, click **Publish app** under Audience. Because `drive.file` is a non-sensitive scope, you shouldn't need Google's lengthy scope review, but users may see an "unverified app" notice until you complete brand verification.

### 5. Environment variables (Vercel → Settings → Environment Variables)

| Name | Value |
|---|---|
| `TELEGRAM_BOT_TOKEN` | from BotFather |
| `TELEGRAM_WEBHOOK_SECRET` | your random string |
| `GOOGLE_CLIENT_ID` | from step 4 |
| `GOOGLE_CLIENT_SECRET` | from step 4 |
| `ENCRYPTION_KEY` | run `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"` |
| `BASE_URL` | *(optional)* `https://<your-vercel-url>`, which defaults to the production domain |
| `ALLOWED_USER_IDS` | *(optional)* lock the bot to specific Telegram IDs; send `/myid` to get yours |
| `CURRENCY` / `TIMEZONE` | *(optional)* default `SGD` / `Asia/Singapore` |

After adding them, **redeploy** (Deployments → ⋯ → Redeploy).

### 6. Register the webhook (once)
Open this in your browser:
```
https://<your-vercel-url>/setup?secret=<TELEGRAM_WEBHOOK_SECRET>
```
You should see `"ok": true`. Then open your bot in Telegram, send `/start`, and then `/connect`.

### 7. Publishing the Google app (branding)
The bot serves the pages Google asks for:
- Home page: `https://<your-vercel-url>/`
- Privacy policy: `https://<your-vercel-url>/privacy`
- Terms of service: `https://<your-vercel-url>/terms`

Set `CONTACT_EMAIL` in Vercel so the pages show a contact address. For Google brand verification
(to show the app name/logo on the consent screen), verify the domain in Google Search Console and put the
HTML-tag code in `GOOGLE_SITE_VERIFICATION`.

## Using the bot

| Send | What happens |
|---|---|
| `12.50 chicken rice` | Logs SGD 12.50, category guessed as **food** |
| `grab 18.20` | **transport** |
| `45 shopee #shopping` | `#tag` sets the category yourself |
| `/today` `/week` `/month` | Totals + breakdown by category |
| `/recent` | Last 10 entries with their IDs |
| `/undo` · `/delete 12` | Remove the last entry / a specific one |
| `/sheet` | Opens your Google Sheet |
| `/export` | CSV download |
| `/connect` · `/disconnect` | Link / unlink Google |

**The sheet:** one tab per month (e.g. `Nov 2026`, newest first) with columns Date · Item · Category · Amount · #, a category dropdown, and a summary panel (month total + spend per category). You can also edit the sheet by hand. Summaries read whatever is in it, as long as the Date and Amount columns stay valid. To tune auto-categorisation, edit `CATEGORY_KEYWORDS` in `expense_bot/parsing.py`.

## Project layout

```
app.py                  FastAPI app: webhook, OAuth routes, command handlers
expense_bot/
  config.py             environment variables
  parsing.py            "12.50 lunch" → amount, category, note
  google.py             OAuth + Sheets API (create / append / read / delete)
  store.py              Upstash Redis + token encryption
  telegram.py           Telegram Bot API calls
requirements.txt
```

## Troubleshooting

- **Bot doesn't reply:** open `https://api.telegram.org/bot<TOKEN>/getWebhookInfo` and check `last_error_message`. Also check Vercel → Logs.
- **`redirect_uri_mismatch` from Google:** the redirect URI in Google Cloud must exactly match `https://<your-vercel-url>/oauth/callback`.
- **"Access blocked" from Google:** add that Google account as a test user, or publish the app.
