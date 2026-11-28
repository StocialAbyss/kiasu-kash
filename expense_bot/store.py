"""Tiny Upstash Redis (REST) wrapper. Stores each user's encrypted Google
refresh token and spreadsheet ID. Expenses themselves live in Google Sheets."""

import json

import httpx
from cryptography.fernet import Fernet, InvalidToken

from . import config

_fernet = Fernet(config.ENCRYPTION_KEY.encode()) if config.ENCRYPTION_KEY else None


def encrypt(s: str) -> str:
    return _fernet.encrypt(s.encode()).decode()


def decrypt(s: str) -> str | None:
    try:
        return _fernet.decrypt(s.encode()).decode()
    except (InvalidToken, AttributeError):
        return None


async def cmd(*args):
    async with httpx.AsyncClient(timeout=10) as c:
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


async def save_user(tg_id: int, refresh_token: str, spreadsheet_id: str):
    data = {"refresh_token": encrypt(refresh_token), "spreadsheet_id": spreadsheet_id}
    await cmd("SET", f"user:{tg_id}", json.dumps(data))


async def delete_user(tg_id: int):
    await cmd("DEL", f"user:{tg_id}", f"at:{tg_id}")


async def get_cached_access_token(tg_id: int) -> str | None:
    raw = await cmd("GET", f"at:{tg_id}")
    return decrypt(raw) if raw else None


async def cache_access_token(tg_id: int, token: str, ttl: int):
    await cmd("SET", f"at:{tg_id}", encrypt(token), "EX", max(ttl, 60))


async def clear_access_token(tg_id: int):
    await cmd("DEL", f"at:{tg_id}")


async def next_id(tg_id: int) -> int:
    return int(await cmd("INCR", f"seq:{tg_id}"))
