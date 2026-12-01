"""
Telegram expense tracker -> Google Sheets, running on Vercel.

Routes
  POST /api/telegram      Telegram webhook (every message lands here)
  GET  /oauth/start       Redirects the user to Google's consent screen
  GET  /oauth/callback    Google redirects back here; we create the sheet
  GET  /setup?secret=...  One-time: registers the webhook with Telegram
  GET  /api/cron          Daily (Vercel Cron): sends reminders for recurring payments
"""

import asyncio
import base64
import csv
import hashlib
import hmac
import html
import io
import logging
import secrets
import time
from datetime import date, datetime, timedelta

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response

from expense_bot import assets, config, google, pages, store
from expense_bot import recurring as rec
from expense_bot import telegram as tg
from expense_bot.parsing import TAG_RE, parse_expense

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


def category_lines(rows: list[dict], percent: bool = True) -> list[str]:
    """'• food: SGD 12.00 (40%)' lines, biggest category first."""
    total = sum(r["amount"] for r in rows)
    by_cat: dict[str, float] = {}
    for r in rows:
        by_cat[r["category"]] = by_cat.get(r["category"], 0) + r["amount"]
    lines = []
    for cat, amt in sorted(by_cat.items(), key=lambda kv: -kv[1]):
        pct = f" ({amt / total * 100:.0f}%)" if percent and total else ""
        lines.append(f"• {esc(cat)}: {fmt(amt)}{pct}")
    return lines


def summary(rows: list[dict], title: str) -> str:
    if not rows:
        return f"<b>{esc(title)}</b>\nNo expenses yet."
    total = sum(r["amount"] for r in rows)
    lines = [f"<b>{esc(title)}</b>", f"Total: <b>{fmt(total)}</b> ({len(rows)} item{'s' if len(rows) != 1 else ''})", ""]
    return "\n".join(lines + category_lines(rows))


def today_so_far(rows: list[dict]) -> str:
    total = sum(r["amount"] for r in rows)
    if not rows:
        return f"Today so far: {fmt(0)}"
    return "\n".join([f"<b>Today so far: {fmt(total)}</b>"] + category_lines(rows, percent=False))


def start_of_day(dt: datetime) -> datetime:
    return dt.replace(hour=0, minute=0, second=0, microsecond=0)


HELP = (
    "💸 <b>Kiasu Kash</b>\n\n"
    "1. Tap /connect and approve Google access. I'll create a sheet in your Drive.\n"
    "2. Send an expense, check it, then tap ✅ Save:\n"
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
    "/recurring – subscriptions and bills that repeat\n"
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
    if "callback_query" in update:
        cq = update["callback_query"]
        msg = cq.get("message") or {}
        if not msg:
            return {"ok": True}
        sender, handler = cq, handle_callback(cq)
    else:
        msg = update.get("message")
        if not msg or "text" not in msg or "from" not in msg:
            return {"ok": True}
        sender, handler = msg, handle(msg)

    chat_id = msg["chat"]["id"]
    try:
        await handler
    except google.NeedsReconnect:
        user_id = sender["from"]["id"]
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

    if command == "/recurring":
        await handle_recurring_command(chat_id, user_id, arg.strip())
        return

    now = datetime.now(config.TZ)
    last_two = google.months_between(now.replace(day=1) - timedelta(days=1), now)

    # One-time upgrade for sheets made by the first version (single tab).
    if command:
        moved = await upgrade_if_needed(user_id, user, sheet)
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

    # ---- Plain message: an expense to confirm ----
    parsed = parse_expense(text)
    awaiting = await store.pop_awaiting_edit(user_id)
    if not parsed:
        if awaiting:  # keep waiting for a valid correction
            await store.set_awaiting_edit(user_id, awaiting["pid"], awaiting["mid"])
        await tg.send(chat_id, "I couldn't find an amount. Try something like: <code>12.50 lunch</code>")
        return
    amount, category, item = parsed

    if awaiting and (old := await store.get_pending(user_id, awaiting["pid"])):
        # Correction for an expense that's still waiting to be saved
        pid = awaiting["pid"]
        if not TAG_RE.search(text):
            category = old["category"]  # keep the category they already picked
        pending = {**old, "amount": amount, "item": item, "category": category}
        await store.save_pending(user_id, pid, pending)
        await tg.edit(chat_id, awaiting["mid"], "✏️ <i>Edited, see below.</i>")
    else:
        pid = secrets.token_hex(4)
        pending = {"amount": amount, "category": category, "item": item, "when": now.isoformat()}
        await store.save_pending(user_id, pid, pending)

    await tg.send(chat_id, preview_text(pending), keyboard=preview_keyboard(pid))


async def upgrade_if_needed(user_id: int, user: dict, sheet: google.UserSheet) -> int:
    """Bring older sheets up to date, once per user: move v1 single-tab sheets to
    monthly tabs, and refresh category dropdowns. Skips Google entirely when current."""
    layout = user.get("layout") or 1
    if layout >= store.LAYOUT:
        return 0
    moved = await sheet.migrate_legacy() if layout < 2 else 0
    if layout < 3:
        await sheet.refresh_category_dropdowns()
    await store.save_user(user_id, user["refresh_token"], user["spreadsheet_id"])
    user["layout"] = store.LAYOUT
    return moved


# --------------------------------------------------------------------------- #
# Recurring payments
# --------------------------------------------------------------------------- #
RECURRING_HELP = (
    "To add one, send <code>/recurring</code> followed by the payment and how often, e.g.\n"
    "<code>/recurring 15.98 netflix monthly on 5th</code>\n"
    "<code>/recurring 40 gym every monday</code>\n"
    "<code>/recurring 120 insurance yearly on 15 mar</code>\n\n"
    "On each due date I'll send it to you to check and save, so you can fix the amount for bills that vary."
)
REMINDER_TTL = 7 * 24 * 3600  # how long a due-date reminder can wait to be saved


def recurring_text(p: dict, heading: str = "🔁 <b>Set up this recurring payment?</b>") -> str:
    today = datetime.now(config.TZ).date()
    return (
        f"{heading}\n\n"
        f"<b>Item:</b> {esc(p['item'])}\n"
        f"<b>Amount:</b> {fmt(p['amount'])}\n"
        f"<b>Category:</b> {esc(p['category'])}\n"
        f"<b>Repeats:</b> {rec.describe(p['rule'])}\n"
        f"<b>First reminder:</b> {rec.next_due(p['rule'], today):%a %d %b %Y}"
    )


def recurring_keyboard(pid: str) -> list:
    return [
        [("✅ Save", f"s:{pid}"), ("❌ Cancel", f"x:{pid}")],
        [("🏷 Category", f"c:{pid}"), ("🔁 How often", f"f:{pid}")],
    ]


def frequency_keyboard(pid: str, current: str) -> list:
    return [[(("• " if f == current else "") + f.capitalize(), f"g:{pid}:{f}") for f in rec.FREQS],
            [("« Back", f"b:{pid}")]]


async def recurring_list(user_id: int) -> tuple[str, list]:
    items = await store.get_recurring(user_id)
    if not items:
        return "🔁 <b>Recurring payments</b>\n\nYou don't have any yet.\n\n" + RECURRING_HELP, []
    lines = ["🔁 <b>Recurring payments</b>", ""]
    keyboard = []
    for it in items:
        nxt = date.fromisoformat(it["next"])
        lines.append(f"<b>{esc(it['item'])}</b>: {fmt(it['amount'])} <code>[{esc(it['category'])}]</code>\n"
                     f"{rec.describe(it['rule'])}, next on {nxt:%a %d %b}")
        keyboard.append([(f"🗑 Remove {it['item'][:24]}", f"rd:{it['id']}")])
    lines += ["", RECURRING_HELP]
    return "\n".join(lines), keyboard


async def handle_recurring_command(chat_id: int, user_id: int, arg: str):
    if not arg or arg.lower() in ("list", "show"):
        text, keyboard = await recurring_list(user_id)
        await tg.send(chat_id, text, keyboard=keyboard or None)
        return
    today = datetime.now(config.TZ).date()
    parsed = rec.parse_recurring(arg, today)
    if not parsed:
        await tg.send(chat_id, "I couldn't find an amount.\n\n" + RECURRING_HELP)
        return
    amount, category, item, rule = parsed
    pid = secrets.token_hex(4)
    draft = {"type": "recurring", "amount": amount, "category": category, "item": item, "rule": rule}
    await store.save_pending(user_id, pid, draft)
    await tg.send(chat_id, recurring_text(draft), keyboard=recurring_keyboard(pid))


async def send_reminder(user_id: int, chat_id: int, it: dict, due: date):
    """Send a due recurring payment as a normal expense preview to confirm."""
    now = datetime.now(config.TZ)
    when = now if due >= now.date() else datetime.combine(due, datetime.min.time(), config.TZ).replace(hour=9)
    pid = secrets.token_hex(4)
    pending = {"amount": it["amount"], "category": it["category"], "item": it["item"],
               "when": when.isoformat(), "recurring_id": it["id"]}
    await store.save_pending(user_id, pid, pending, ttl=REMINDER_TTL)
    heading = f"🔁 <b>{esc(it['item'])} is due {'today' if due == now.date() else f'on {due:%a %d %b}'}</b>"
    await tg.send(chat_id, preview_text(pending, heading + "\nCheck the amount, then save it:"),
                  keyboard=preview_keyboard(pid))


async def save_recurring(user_id: int, chat_id: int, draft: dict) -> dict:
    today = datetime.now(config.TZ).date()
    items = await store.get_recurring(user_id)
    it = {"id": await store.next_recurring_id(user_id), "amount": draft["amount"],
          "category": draft["category"], "item": draft["item"], "rule": draft["rule"],
          "chat_id": chat_id, "next": rec.next_due(draft["rule"], today).isoformat()}
    due = date.fromisoformat(it["next"])
    if due <= today:  # due today: remind straight away instead of waiting for tomorrow's run
        await send_reminder(user_id, chat_id, it, due)
        it["next"] = rec.after(it["rule"], due).isoformat()
    items.append(it)
    await store.save_recurring(user_id, items)
    return it


async def run_recurring(today: date) -> int:
    """Send reminders for everything due on or before `today`. Returns how many were sent."""
    sent = 0
    for user_id in await store.recurring_users():
        try:
            items = await store.get_recurring(user_id)
            changed = False
            for it in items:
                due = date.fromisoformat(it["next"])
                if due > today:
                    continue
                await send_reminder(user_id, it.get("chat_id", user_id), it, due)
                sent += 1
                # Skip ahead past any missed dates; one reminder is enough.
                nxt = rec.after(it["rule"], due)
                while nxt <= today:
                    nxt = rec.after(it["rule"], nxt)
                it["next"] = nxt.isoformat()
                changed = True
            if changed:
                await store.save_recurring(user_id, items)
        except Exception:
            log.exception("Recurring reminders failed for user %s", user_id)
    return sent


# --------------------------------------------------------------------------- #
# Confirm-before-save buttons
# --------------------------------------------------------------------------- #
def preview_text(p: dict, heading: str = "📝 <b>Confirm this expense?</b>") -> str:
    when = datetime.fromisoformat(p["when"])
    return (
        f"{heading}\n\n"
        f"<b>Item:</b> {esc(p['item'])}\n"
        f"<b>Amount:</b> {fmt(p['amount'])}\n"
        f"<b>Category:</b> {esc(p['category'])}\n"
        f"<b>When:</b> {when:%a %d %b, %I:%M %p}"
    )


def preview_keyboard(pid: str) -> list:
    return [
        [("✅ Save", f"s:{pid}"), ("❌ Cancel", f"x:{pid}")],
        [("🏷 Category", f"c:{pid}"), ("✏️ Edit item/amount", f"e:{pid}")],
    ]


def category_keyboard(pid: str, current: str) -> list:
    buttons = [(("• " if c == current else "") + c, f"k:{pid}:{c}") for c in google.CATEGORIES]
    rows = [buttons[i:i + 3] for i in range(0, len(buttons), 3)]
    return rows + [[("« Back", f"b:{pid}")]]


async def handle_callback(cq: dict):
    msg = cq["message"]
    chat_id, mid = msg["chat"]["id"], msg["message_id"]
    user_id = cq["from"]["id"]
    action, _, rest = (cq.get("data") or "").partition(":")
    pid, _, extra = rest.partition(":")

    if config.ALLOWED_USER_IDS and user_id not in config.ALLOWED_USER_IDS:
        await tg.answer_callback(cq["id"], "This bot is private.")
        return

    if action == "rd":  # remove a recurring payment (from the /recurring list)
        await tg.answer_callback(cq["id"], "Removed")
        items = [it for it in await store.get_recurring(user_id) if str(it["id"]) != pid]
        await store.save_recurring(user_id, items)
        text, keyboard = await recurring_list(user_id)
        await tg.edit(chat_id, mid, text, keyboard=keyboard or None)
        return

    # Stop the button's loading spinner straight away, while we look things up.
    # Save takes the pending expense atomically so a double tap can't save twice.
    lookup = store.pop_pending(user_id, pid) if action == "s" else store.get_pending(user_id, pid)
    _, pending = await asyncio.gather(tg.answer_callback(cq["id"]), lookup)

    if not pending:
        await tg.edit(chat_id, mid, "⌛ <i>Expired or already handled. Send it again if you still need it.</i>")
        return

    is_recurring = pending.get("type") == "recurring"
    keyboard = recurring_keyboard(pid) if is_recurring else preview_keyboard(pid)
    ttl = REMINDER_TTL if pending.get("recurring_id") else store.PENDING_TTL

    def render(p):
        if is_recurring:
            return recurring_text(p)
        if p.get("recurring_id"):
            return preview_text(p, f"🔁 <b>{esc(p['item'])} is due</b>\nCheck the amount, then save it:")
        return preview_text(p)

    if action == "c":  # show category picker
        await tg.edit_keyboard(chat_id, mid, category_keyboard(pid, pending["category"]))
        return

    if action == "b":  # back to the main buttons
        await tg.edit_keyboard(chat_id, mid, keyboard)
        return

    if action == "k":  # picked a category
        pending["category"] = extra or "other"
        await asyncio.gather(
            store.save_pending(user_id, pid, pending, ttl=ttl),
            tg.edit(chat_id, mid, render(pending), keyboard=keyboard),
        )
        return

    if action == "f" and is_recurring:  # show frequency picker
        await tg.edit_keyboard(chat_id, mid, frequency_keyboard(pid, pending["rule"]["freq"]))
        return

    if action == "g" and is_recurring and extra in rec.FREQS:  # picked a frequency
        pending["rule"]["freq"] = extra
        await asyncio.gather(
            store.save_pending(user_id, pid, pending),
            tg.edit(chat_id, mid, render(pending), keyboard=keyboard),
        )
        return

    if action == "e":  # wait for a corrected message
        await asyncio.gather(
            store.set_awaiting_edit(user_id, pid, mid),
            tg.send(chat_id, "✏️ Send the corrected expense, e.g. <code>13.50 chicken rice</code>\n"
                             "<i>Add a #tag to change the category too.</i>"),
        )
        return

    if action == "x":  # cancel
        await asyncio.gather(
            store.pop_pending(user_id, pid),
            tg.edit(chat_id, mid, f"❌ <s>{fmt(pending['amount'])} {esc(pending['item'])}</s>  <i>not saved</i>"),
        )
        return

    if action == "s" and is_recurring:  # save the recurring payment
        it = await save_recurring(user_id, chat_id, pending)
        await tg.edit(
            chat_id, mid,
            f"🔁 Saved: <b>{esc(it['item'])}</b>, {fmt(it['amount'])} {rec.describe(it['rule'])}.\n"
            f"Next reminder: {date.fromisoformat(it['next']):%a %d %b %Y}.\n\n"
            "See or remove them with /recurring.",
        )
        return

    if action == "s":  # save to the sheet
        # Show progress immediately while we talk to Google.
        _, user, eid = await asyncio.gather(
            tg.edit(chat_id, mid, preview_text(pending, "⏳ <b>Saving…</b>")),
            store.get_user(user_id),
            store.next_id(user_id),
        )
        if not user:
            await store.save_pending(user_id, pid, pending, ttl=ttl)
            await tg.edit(chat_id, mid, render(pending), keyboard=keyboard)
            await tg.send(chat_id, "Connect a Google Sheet first 👇",
                          button=("Connect Google Sheets", connect_link(user_id, chat_id)))
            return

        sheet = google.UserSheet(user_id, user["refresh_token"], user["spreadsheet_id"])
        when = datetime.fromisoformat(pending["when"])
        now = datetime.now(config.TZ)
        try:
            await upgrade_if_needed(user_id, user, sheet)
            await sheet.tabs()  # load once, shared by the two calls below
            # Write the row and read today's earlier spending at the same time.
            _, earlier = await asyncio.gather(
                sheet.append(eid, when, pending["amount"], pending["category"], pending["item"]),
                sheet.rows([(now.year, now.month)]),
            )
        except Exception:
            # Put it back so they can tap Save again.
            await store.save_pending(user_id, pid, pending, ttl=ttl)
            await tg.edit(chat_id, mid, preview_text(pending, "⚠️ <b>Couldn't save. Try again?</b>"),
                          keyboard=keyboard)
            raise
        today = [r for r in earlier if r["when"] >= start_of_day(now) and r["id"] != eid]
        if when >= start_of_day(now):
            today.append({"amount": pending["amount"], "category": pending["category"]})
        await tg.edit(
            chat_id, mid,
            f"✅ Saved <b>{fmt(pending['amount'])}</b> — {esc(pending['item'])} "
            f"<code>[{esc(pending['category'])}]</code>  (#{eid})\n\n"
            + today_so_far(today),
        )
        return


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
        await sheet.refresh_category_dropdowns()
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


@app.get("/api/cron")
async def cron(request: Request, secret: str = "", day: str = ""):
    """Run by Vercel Cron once a day. Can also be triggered by hand with ?secret=<webhook secret>
    (and ?day=YYYY-MM-DD to test a date)."""
    bearer = request.headers.get("authorization", "")
    from_vercel = bool(config.CRON_SECRET) and hmac.compare_digest(bearer, f"Bearer {config.CRON_SECRET}")
    by_hand = bool(config.WEBHOOK_SECRET) and bool(secret) and hmac.compare_digest(secret, config.WEBHOOK_SECRET)
    if not (from_vercel or by_hand):
        raise HTTPException(status_code=403)
    today = date.fromisoformat(day) if (day and by_hand) else datetime.now(config.TZ).date()
    return {"date": today.isoformat(), "reminders_sent": await run_recurring(today)}


@app.get("/")
async def home():
    return HTMLResponse(pages.home())


CACHE = {"Cache-Control": "public, max-age=86400"}


@app.get("/logo.svg")
async def logo():
    return Response(assets.LOGO_SVG, media_type="image/svg+xml", headers=CACHE)


@app.get("/favicon.png")
@app.get("/favicon.ico")
async def favicon():
    return Response(base64.b64decode(assets.FAVICON_PNG_B64), media_type="image/png", headers=CACHE)


@app.get("/apple-touch-icon.png")
async def apple_touch_icon():
    return Response(base64.b64decode(assets.APPLE_TOUCH_PNG_B64), media_type="image/png", headers=CACHE)


@app.get("/privacy")
async def privacy():
    return HTMLResponse(pages.privacy())


@app.get("/terms")
async def terms():
    return HTMLResponse(pages.terms())
