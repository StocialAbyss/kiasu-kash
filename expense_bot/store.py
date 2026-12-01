"""Tiny Upstash Redis (REST) wrapper. Stores each user's encrypted Google
refresh token and spreadsheet ID. Expenses themselves live in Google Sheets."""

import json

from cryptography.fernet import Fernet, InvalidToken

from . import config, http

_fernet = Fernet(config.ENCRYPTION_KEY.encode()) if config.ENCRYPTION_KEY else None


def encrypt(s: str) -> str:
    return _fernet.encrypt(s.encode()).decode()


def decrypt(s: str) -> str | None:
    try:
        return _fernet.decrypt(s.encode()).decode()
    except (InvalidToken, AttributeError):
        return None


async def cmd(*args):
    c = http.client()
    r = await c.post(
        config.REDIS_URL,
        headers={"Authorization": f"Bearer {config.REDIS_TOKEN}"},
        json=[str(a) for a in args],
    )
    r.raise_for_status()
    return r.json().get("result")


# ---- user records --------------------------------------------------------- #
async def get_user(tg_id: int) -> dict | None:
    raw = await cmd("GET", f"user:{tg_id}")
    if not raw:
        return None
    data = json.loads(raw)
    data["refresh_token"] = decrypt(data.get("refresh_token", ""))
    return data if data["refresh_token"] else None


LAYOUT = 3  # 2 = monthly tabs, 3 = + beauty in the category dropdown


async def save_user(tg_id: int, refresh_token: str, spreadsheet_id: str, layout: int = LAYOUT):
    data = {"refresh_token": encrypt(refresh_token), "spreadsheet_id": spreadsheet_id,
            "layout": layout}
    await cmd("SET", f"user:{tg_id}", json.dumps(data))


async def delete_user(tg_id: int):
    await cmd("DEL", f"user:{tg_id}", f"at:{tg_id}", f"recurring:{tg_id}")
    await cmd("SREM", "recurring:users", tg_id)


async def get_cached_access_token(tg_id: int) -> str | None:
    raw = await cmd("GET", f"at:{tg_id}")
    return decrypt(raw) if raw else None


async def cache_access_token(tg_id: int, token: str, ttl: int):
    await cmd("SET", f"at:{tg_id}", encrypt(token), "EX", max(ttl, 60))


async def clear_access_token(tg_id: int):
    await cmd("DEL", f"at:{tg_id}")


async def next_id(tg_id: int) -> int:
    return int(await cmd("INCR", f"seq:{tg_id}"))


# ---- expenses waiting for the user to confirm ------------------------------ #
PENDING_TTL = 24 * 3600


async def save_pending(tg_id: int, pid: str, data: dict, ttl: int = PENDING_TTL):
    await cmd("SET", f"pending:{tg_id}:{pid}", json.dumps(data), "EX", ttl)


async def get_pending(tg_id: int, pid: str) -> dict | None:
    raw = await cmd("GET", f"pending:{tg_id}:{pid}")
    return json.loads(raw) if raw else None


async def pop_pending(tg_id: int, pid: str) -> dict | None:
    """Fetch and delete atomically, so a double-tap on Save can't save twice."""
    raw = await cmd("GETDEL", f"pending:{tg_id}:{pid}")
    return json.loads(raw) if raw else None


async def set_awaiting_edit(tg_id: int, pid: str, message_id: int):
    await cmd("SET", f"awaiting:{tg_id}", json.dumps({"pid": pid, "mid": message_id}), "EX", 900)


async def pop_awaiting_edit(tg_id: int) -> dict | None:
    raw = await cmd("GETDEL", f"awaiting:{tg_id}")
    return json.loads(raw) if raw else None


# ---- recurring payments ---------------------------------------------------- #
async def get_recurring(tg_id: int) -> list[dict]:
    raw = await cmd("GET", f"recurring:{tg_id}")
    return json.loads(raw) if raw else []


async def save_recurring(tg_id: int, items: list[dict]):
    if items:
        await cmd("SET", f"recurring:{tg_id}", json.dumps(items))
        await cmd("SADD", "recurring:users", tg_id)
    else:
        await cmd("DEL", f"recurring:{tg_id}")
        await cmd("SREM", "recurring:users", tg_id)


async def recurring_users() -> list[int]:
    return [int(x) for x in (await cmd("SMEMBERS", "recurring:users") or [])]


async def next_recurring_id(tg_id: int) -> int:
    return int(await cmd("INCR", f"rseq:{tg_id}"))
