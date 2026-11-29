"""One shared HTTP client, so connections (and TLS handshakes) to Telegram,
Google and Upstash are reused across calls instead of opened every time."""

import asyncio

import httpx

_client: httpx.AsyncClient | None = None
_loop_id: int | None = None


def client() -> httpx.AsyncClient:
    global _client, _loop_id
    loop_id = id(asyncio.get_running_loop())
    # A client is tied to the event loop it was created on.
    if _client is None or _client.is_closed or _loop_id != loop_id:
        _client = httpx.AsyncClient(
            timeout=20,
            limits=httpx.Limits(max_connections=20, max_keepalive_connections=10),
        )
        _loop_id = loop_id
    return _client
