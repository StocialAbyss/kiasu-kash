"""
Telegram expense tracker -> Google Sheets, running on Vercel.

Routes
  POST /api/telegram      Telegram webhook (every message lands here)
  GET  /oauth/start       Redirects the user to Google's consent screen
  GET  /oauth/callback    Google redirects back here; we create the sheet
  GET  /setup?secret=...  One-time: registers the webhook with Telegram
"""

import csv
import hashlib
import hmac
import html
import io
import logging
import time
from datetime import datetime, timedelta

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from expense_bot import config, google, pages, store, telegram as tg
from expense_bot.parsing import parse_expense

log = logging.getLogger("expense-bot")
logging.basicConfig(level=logging.INFO)

app = FastAPI(title="Kiasu Kash")


# --------------------------------------------------------------------------- #
# Signed OAuth state, so nobody can link their Google account to someone
# else's Telegram ID (or vice versa).
# --------------------------------------------------------------------------- #
STATE_TTL = 15 * 60


def _sign(payload: str) -> str:
    key = (config.ENCRYPTION_KEY + config.WEBHOOK_SECRET).encode()
    return hmac.new(key, payload.encode(), hashlib.sha256).hexdigest()[:32]


def make_state(tg_id: int, chat_id: int) -> str:
    payload = f"{tg_id}.{chat_id}.{int(time.time())}"
    return f"{payload}.{_sign(payload)}"


def read_state(state: str) -> tuple[int, int] | None:
    try:
        tg_id, chat_id, ts, sig = state.split(".")
    except ValueError:
        return None
    payload = f"{tg_id}.{chat_id}.{ts}"
    if not hmac.compare_digest(sig, _sign(payload)):
        return None
    if time.time() - int(ts) > STATE_TTL:
        return None
    return int(tg_id), int(chat_id)


def connect_link(tg_id: int, chat_id: int) -> str:
    return f"{config.BASE_URL}/oauth/start?state={make_state(tg_id, chat_id)}"


# --------------------------------------------------------------------------- #
# Formatting helpers
# --------------------------------------------------------------------------- #
def fmt(amount: float) -> str:
    return f"{config.CURRENCY} {amount:,.2f}"


def esc(s) -> str:
    return html.escape(str(s))


def summary(rows: list[dict], title: str) -> str:
    if not rows:
        return f"<b>{esc(title)}</b>\nNo expenses yet."
    total = sum(r["amount"] for r in rows)
    by_cat: dict[str, float] = {}
    for r in rows:
        by_cat[r["category"]] = by_cat.get(r["category"], 0) + r["amount"]
    lines = [f"<b>{esc(title)}</b>", f"Total: <b>{fmt(total)}</b> ({len(rows)} item{'s' if len(rows) != 1 else ''})", ""]
    for cat, amt in sorted(by_cat.items(), key=lambda kv: -kv[1]):
        lines.append(f"• {esc(cat)}: {fmt(amt)} ({amt / total * 100:.0f}%)")
    return "\n".join(lines)


def start_of_day(dt: datetime) -> datetime:
    return dt.replace(hour=0, minute=0, second=0, microsecond=0)


HELP = (
    "💸 <b>Kiasu Kash</b>\n\n"
    "1. Tap /connect and approve Google access. I'll create a sheet in your Drive.\n"
    "2. Then just send expenses:\n"
    "<code>12.50 chicken rice</code>\n"
    "<code>grab 18.20</code>\n"
    "<code>45 shopee #shopping</code>  (#tag sets the category)\n\n"
    "<b>Commands</b>\n"
    "/today · /week · /month – totals by category\n"
    "/recent – last 10 entries\n"
    "/undo – remove your last entry\n"
    "/delete &lt;id&gt; – remove a specific entry\n"
    "/sheet – open your Google Sheet\n"
    "/export – download as CSV\n"
    "/disconnect – unlink Google"
)


# --------------------------------------------------------------------------- #
# Telegram webhook
# --------------------------------------------------------------------------- #
@app.post("/api/telegram")
async def telegram_webhook(request: Request):
    if not config.WEBHOOK_SECRET or not hmac.compare_digest(
        request.headers.get("X-Telegram-Bot-Api-Secret-Token", ""), config.WEBHOOK_SECRET
    ):
        raise HTTPException(status_code=403)

    update = await request.json()
    msg = update.get("message")
    if not msg or "text" not in msg or "from" not in msg:
        return {"ok": True}

    chat_id = msg["chat"]["id"]
    try:
        await handle(msg)
    except google.NeedsReconnect:
        user_id = msg["from"]["id"]
        await tg.send(
            chat_id,
            "⚠️ I can't reach your Google Sheet anymore (access expired, was "
            "revoked, or the sheet was deleted). Please reconnect.",
            button=("Reconnect Google Sheets", connect_link(user_id, chat_id)),
        )
    except Exception:
        log.exception("Error handling update")
        await tg.send(chat_id, "😵 Something went wrong. Please try again.")
    # Always 200 so Telegram doesn't keep retrying the same update.
    return {"ok": True}


async def handle(msg: dict):
    chat_id = msg["chat"]["id"]
    user_id = msg["from"]["id"]
    text = msg["text"].strip()

    if config.ALLOWED_USER_IDS and user_id not in config.ALLOWED_USER_IDS:
        await tg.send(chat_id, f"Sorry, this bot is private. (Your ID: {user_id})")
        return

    command, _, arg = text.partition(" ")
    command = command.split("@")[0].lower() if command.startswith("/") else None

    if command in ("/start", "/help"):
        await tg.send(chat_id, HELP)
        return
    if command == "/myid":
        await tg.send(chat_id, f"Your Telegram user ID: <code>{user_id}</code>")
        return
    if command == "/connect":
        await tg.send(
            chat_id,
            "Tap below to connect your Google account. I'll only be able to "
            "see the one spreadsheet I create for you, nothing else in your Drive.\n\n"
            "<i>Link expires in 15 minutes.</i>",
            button=("Connect Google Sheets", connect_link(user_id, chat_id)),
        )
        return

    user = await store.get_user(user_id)
    if not user:
        await tg.send(
            chat_id,
            "First, connect a Google Sheet to store your expenses 👇",
            button=("Connect Google Sheets", connect_link(user_id, chat_id)),
        )
        return
    sheet = google.UserSheet(user_id, user["refresh_token"], user["spreadsheet_id"])

    if command == "/disconnect":
        try:
            await google.revoke(user["refresh_token"])
        except Exception:
            pass
        await store.delete_user(user_id)
        await tg.send(
            chat_id,
            "Disconnected. Your sheet is still in your Google Drive. "
            "Use /connect to link again.",
        )
        return

    if command == "/sheet":
        await tg.send(chat_id, "Here's your sheet:", button=("Open Google Sheet", sheet.url))
        return

    now = datetime.now(config.TZ)
    this_month = [(now.year, now.month)]
    last_two = google.months_between(now.replace(day=1) - timedelta(days=1), now)

    # One-time upgrade for sheets made by the first version (single tab).
    moved = await sheet.migrate_legacy()
    if moved:
        await tg.send(chat_id, f"🗂 Upgraded your sheet: moved {moved} expenses into monthly tabs.")

    if command in ("/today", "/week", "/month"):
        if command == "/today":
            since, title = start_of_day(now), "Today"
        elif command == "/week":
            since, title = start_of_day(now - timedelta(days=6)), "Last 7 days"
        else:
            since, title = start_of_day(now.replace(day=1)), now.strftime("%B %Y")
        rows = await sheet.rows(google.months_between(since, now))
        rows = [r for r in rows if r["when"] >= since]
        await tg.send(chat_id, summary(rows, title))
        return

    if command == "/recent":
        rows = (await sheet.rows(last_two))[-10:]
        if not rows:
            await tg.send(chat_id, "No expenses yet.")
            return
        lines = ["<b>Recent expenses</b>"]
        for r in reversed(rows):
            rid = f"#{r['id']}" if r["id"] is not None else "–"
            lines.append(
                f"{rid}  {r['when']:%d %b %H:%M}  {fmt(r['amount'])}  "
                f"{esc(r['item'])} <code>[{esc(r['category'])}]</code>"
            )
        await tg.send(chat_id, "\n".join(lines))
        return

    if command == "/undo":
        rows = await sheet.rows(last_two)
        if not rows:
            await tg.send(chat_id, "Nothing to undo.")
            return
        # Most recently logged = highest id (falls back to latest date)
        last = max(rows, key=lambda r: (r["id"] or 0, r["when"]))
        await sheet.delete_row(last["sheet_id"], last["row"])
        await tg.send(chat_id, f"🗑 Removed {fmt(last['amount'])} {esc(last['item'])}")
        return

    if command == "/delete":
        target = arg.strip().lstrip("#")
        if not target.isdigit():
            await tg.send(chat_id, "Usage: /delete &lt;id&gt;  (see /recent for ids)")
            return
        match = next((r for r in await sheet.rows() if r["id"] == int(target)), None)
        if not match:
            await tg.send(chat_id, f"No entry #{target} found.")
            return
        await sheet.delete_row(match["sheet_id"], match["row"])
        await tg.send(chat_id, f"🗑 Deleted #{target}: {fmt(match['amount'])} {esc(match['item'])}")
        return

    if command == "/export":
        rows = await sheet.rows()
        if not rows:
            await tg.send(chat_id, "No expenses to export.")
            return
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(["Date", "Item", "Category", "Amount", "ID"])
        for r in rows:
            w.writerow([f"{r['when']:%Y-%m-%d %H:%M}", r["item"], r["category"], r["amount"], r["id"]])
        await tg.send_document(
            chat_id, f"kiasu_kash_{now:%Y%m%d}.csv", buf.getvalue().encode(), f"{len(rows)} expenses"
        )
        return

    if command:
        await tg.send(chat_id, "Unknown command. Send /help to see what I can do.")
        return

    # ---- Plain message: log an expense ----
    parsed = parse_expense(text)
    if not parsed:
        await tg.send(chat_id, "I couldn't find an amount. Try something like: <code>12.50 lunch</code>")
        return
    amount, category, item = parsed
    eid = await store.next_id(user_id)
    await sheet.append(eid, now, amount, category, item)

    today_total = sum(r["amount"] for r in await sheet.rows(this_month) if r["when"] >= start_of_day(now))
    await tg.send(
        chat_id,
        f"✅ Logged <b>{fmt(amount)}</b> — {esc(item)} <code>[{esc(category)}]</code>  (#{eid})\n"
        f"Today so far: {fmt(today_total)}",
    )


# --------------------------------------------------------------------------- #
# Google OAuth
# --------------------------------------------------------------------------- #
def page(title: str, body: str) -> HTMLResponse:
    return HTMLResponse(f"""<!doctype html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{esc(title)}</title>
<style>body{{font-family:system-ui,sans-serif;max-width:420px;margin:15vh auto;padding:0 20px;
text-align:center;color:#222}}h1{{font-size:1.4rem}}p{{color:#555;line-height:1.5}}</style>
</head><body><h1>{esc(title)}</h1><p>{body}</p></body></html>""")


@app.get("/oauth/start")
async def oauth_start(state: str = ""):
    if not read_state(state):
        return page("Link expired", "Go back to Telegram and send /connect again.")
    return RedirectResponse(google.auth_url(state))


@app.get("/oauth/callback")
async def oauth_callback(state: str = "", code: str = "", error: str = ""):
    ids = read_state(state)
    if not ids:
        return page("Link expired", "Go back to Telegram and send /connect again.")
    tg_id, chat_id = ids

    if error or not code:
        await tg.send(chat_id, "Google connection was cancelled. Send /connect to try again.")
        return page("Cancelled", "No access was granted. You can close this tab.")

    tokens = await google.exchange_code(code)
    refresh_token = tokens.get("refresh_token")
    if not refresh_token or google.SCOPE not in tokens.get("scope", ""):
        await tg.send(
            chat_id,
            "I didn't get permission to create your sheet. Please /connect again "
            "and leave the Google Drive checkbox ticked.",
        )
        return page("Permission missing", "Please try again from Telegram and allow access.")

    # Reuse the old sheet if this is a reconnect and it's still accessible.
    old = await store.get_user(tg_id)
    sheet = google.UserSheet(
        tg_id, refresh_token,
        spreadsheet_id=old["spreadsheet_id"] if old else None,
        access_token=tokens["access_token"],
    )
    await store.clear_access_token(tg_id)
    reused = await sheet.exists()
    if reused:
        await sheet.migrate_legacy()
    else:
        await sheet.create(datetime.now(config.TZ))
    await store.save_user(tg_id, refresh_token, sheet.spreadsheet_id)

    await tg.send(
        chat_id,
        ("🔄 Reconnected to your existing sheet." if reused else
         "🎉 Connected! I created <b>" + esc(config.SHEET_TITLE) + "</b> in your Google Drive.")
        + "\n\nNow just send me expenses, e.g. <code>12.50 chicken rice</code>",
        button=("Open Google Sheet", sheet.url),
    )
    return page("Connected ✅", "You can close this tab and go back to Telegram.")


# --------------------------------------------------------------------------- #
# One-time setup + health check
# --------------------------------------------------------------------------- #
@app.get("/setup")
async def setup(secret: str = ""):
    if not config.WEBHOOK_SECRET or not hmac.compare_digest(secret, config.WEBHOOK_SECRET):
        raise HTTPException(status_code=403)
    res = await tg.set_webhook(f"{config.BASE_URL}/api/telegram", config.WEBHOOK_SECRET)
    return {"webhook": f"{config.BASE_URL}/api/telegram", "telegram": res}


@app.get("/")
async def home():
    return HTMLResponse(pages.home())


@app.get("/privacy")
async def privacy():
    return HTMLResponse(pages.privacy())


@app.get("/terms")
async def terms():
    return HTMLResponse(pages.terms())
