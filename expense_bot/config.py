import os
from zoneinfo import ZoneInfo


def _env(*names, default=""):
    for n in names:
        v = os.environ.get(n)
        if v:
            return v
    return default


BOT_TOKEN = _env("TELEGRAM_BOT_TOKEN")
# Random string you choose; Telegram sends it back in a header so we know
# webhook calls are genuine. Also guards the /setup endpoint.
WEBHOOK_SECRET = _env("TELEGRAM_WEBHOOK_SECRET")

GOOGLE_CLIENT_ID = _env("GOOGLE_CLIENT_ID")
GOOGLE_CLIENT_SECRET = _env("GOOGLE_CLIENT_SECRET")

# Fernet key used to encrypt Google tokens at rest.
ENCRYPTION_KEY = _env("ENCRYPTION_KEY")

# Upstash Redis (the Vercel Marketplace integration sets the KV_* names).
REDIS_URL = _env("UPSTASH_REDIS_REST_URL", "KV_REST_API_URL")
REDIS_TOKEN = _env("UPSTASH_REDIS_REST_TOKEN", "KV_REST_API_TOKEN")

_prod_host = _env("VERCEL_PROJECT_PRODUCTION_URL")
BASE_URL = _env("BASE_URL", default=f"https://{_prod_host}" if _prod_host else "").rstrip("/")
REDIRECT_URI = f"{BASE_URL}/oauth/callback"

CURRENCY = _env("CURRENCY", default="SGD")
TIMEZONE = _env("TIMEZONE", default="Asia/Singapore")
TZ = ZoneInfo(TIMEZONE)

# Optional: comma-separated Telegram user IDs allowed to use the bot.
ALLOWED_USER_IDS = {
    int(x) for x in _env("ALLOWED_USER_IDS").split(",") if x.strip().isdigit()
}

SHEET_TITLE = _env("SHEET_TITLE", default="Kiasu Kash")
TAB = "Expenses"

# Shown on the website's privacy policy / terms pages.
CONTACT_EMAIL = _env("CONTACT_EMAIL")
# Optional: Google Search Console HTML-tag verification code (for brand verification).
GOOGLE_SITE_VERIFICATION = _env("GOOGLE_SITE_VERIFICATION")
# Telegram username of the bot, without @ (used on the website).
BOT_USERNAME = _env("BOT_USERNAME", default="kiasu_kash_bot")

# Vercel sends "Authorization: Bearer <CRON_SECRET>" with each cron run.
CRON_SECRET = _env("CRON_SECRET")
