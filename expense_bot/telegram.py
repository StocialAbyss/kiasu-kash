import httpx

from . import config

API = f"https://api.telegram.org/bot{config.BOT_TOKEN}"


async def call(method: str, **payload):
    async with httpx.AsyncClient(timeout=15) as c:
        r = await c.post(f"{API}/{method}", json=payload)
        return r.json()


def _markup(button=None, keyboard=None):
    """button=(label, url); keyboard=[[(label, callback_data), ...], ...]"""
    if button:
        label, url = button
        return {"inline_keyboard": [[{"text": label, "url": url}]]}
    if keyboard is not None:
        return {"inline_keyboard": [
            [{"text": t, "callback_data": d} for t, d in row] for row in keyboard]}
    return None


async def send(chat_id: int, text: str, button: tuple[str, str] | None = None,
               keyboard: list | None = None):
    payload = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    }
    markup = _markup(button, keyboard)
    if markup:
        payload["reply_markup"] = markup
    return await call("sendMessage", **payload)


async def edit(chat_id: int, message_id: int, text: str, keyboard: list | None = None):
    """Edit a message's text. Without a keyboard, any buttons are removed."""
    payload = {
        "chat_id": chat_id,
        "message_id": message_id,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    }
    if keyboard is not None:
        payload["reply_markup"] = _markup(keyboard=keyboard)
    return await call("editMessageText", **payload)


async def edit_keyboard(chat_id: int, message_id: int, keyboard: list):
    return await call("editMessageReplyMarkup", chat_id=chat_id, message_id=message_id,
                      reply_markup=_markup(keyboard=keyboard))


async def answer_callback(callback_id: str, text: str = ""):
    return await call("answerCallbackQuery", callback_query_id=callback_id, text=text)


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
        allowed_updates=["message", "callback_query"],
        drop_pending_updates=True,
    )
    await call(
        "setMyCommands",
        commands=[{"command": c, "description": d} for c, d in COMMANDS],
    )
    return res
