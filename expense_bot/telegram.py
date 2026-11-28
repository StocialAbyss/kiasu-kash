import httpx

from . import config

API = f"https://api.telegram.org/bot{config.BOT_TOKEN}"


async def call(method: str, **payload):
    async with httpx.AsyncClient(timeout=15) as c:
        r = await c.post(f"{API}/{method}", json=payload)
        return r.json()


async def send(chat_id: int, text: str, button: tuple[str, str] | None = None):
    payload = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    }
    if button:
        label, url = button
        payload["reply_markup"] = {"inline_keyboard": [[{"text": label, "url": url}]]}
    return await call("sendMessage", **payload)


async def send_document(chat_id: int, filename: str, content: bytes, caption: str = ""):
    async with httpx.AsyncClient(timeout=30) as c:
        r = await c.post(
            f"{API}/sendDocument",
            data={"chat_id": str(chat_id), "caption": caption},
            files={"document": (filename, content, "text/csv")},
        )
        return r.json()


COMMANDS = [
    ("connect", "Connect your Google Sheet"),
    ("sheet", "Open your Google Sheet"),
    ("today", "Today's spending"),
    ("week", "Last 7 days"),
    ("month", "This month"),
    ("recent", "Last 10 entries"),
    ("undo", "Delete your last entry"),
    ("delete", "Delete an entry by id"),
    ("export", "Download as CSV"),
    ("disconnect", "Unlink your Google account"),
    ("help", "How to use the bot"),
]


async def set_webhook(url: str, secret: str):
    res = await call(
        "setWebhook",
        url=url,
        secret_token=secret,
        allowed_updates=["message"],
        drop_pending_updates=True,
    )
    await call(
        "setMyCommands",
        commands=[{"command": c, "description": d} for c, d in COMMANDS],
    )
    return res
