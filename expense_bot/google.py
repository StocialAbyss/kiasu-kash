"""Google OAuth + Sheets API, using plain HTTP calls.

Scope is `drive.file`: the bot can only see the spreadsheet it creates for
the user, nothing else in their Drive. Google treats it as non-sensitive.
"""

import time
from datetime import datetime, timedelta
from urllib.parse import urlencode

import httpx

from . import config, store

SCOPE = "https://www.googleapis.com/auth/drive.file"
TOKEN_URL = "https://oauth2.googleapis.com/token"
SHEETS = "https://sheets.googleapis.com/v4/spreadsheets"
HEADER = ["ID", "Date", "Amount", "Category", "Note"]


class NeedsReconnect(Exception):
    """Refresh token revoked/expired, or the sheet is gone/inaccessible."""


# ---- OAuth ---------------------------------------------------------------- #
def auth_url(state: str) -> str:
    params = {
        "client_id": config.GOOGLE_CLIENT_ID,
        "redirect_uri": config.REDIRECT_URI,
        "response_type": "code",
        "scope": SCOPE,
        "access_type": "offline",
        "prompt": "consent",  # always return a refresh token
        "include_granted_scopes": "true",
        "state": state,
    }
    return "https://accounts.google.com/o/oauth2/v2/auth?" + urlencode(params)


async def exchange_code(code: str) -> dict:
    async with httpx.AsyncClient(timeout=15) as c:
        r = await c.post(
            TOKEN_URL,
            data={
                "code": code,
                "client_id": config.GOOGLE_CLIENT_ID,
                "client_secret": config.GOOGLE_CLIENT_SECRET,
                "redirect_uri": config.REDIRECT_URI,
                "grant_type": "authorization_code",
            },
        )
    r.raise_for_status()
    return r.json()


async def _refresh(refresh_token: str) -> dict:
    async with httpx.AsyncClient(timeout=15) as c:
        r = await c.post(
            TOKEN_URL,
            data={
                "refresh_token": refresh_token,
                "client_id": config.GOOGLE_CLIENT_ID,
                "client_secret": config.GOOGLE_CLIENT_SECRET,
                "grant_type": "refresh_token",
            },
        )
    if r.status_code in (400, 401):
        raise NeedsReconnect("Google access expired or was revoked")
    r.raise_for_status()
    return r.json()


async def revoke(refresh_token: str):
    async with httpx.AsyncClient(timeout=10) as c:
        await c.post("https://oauth2.googleapis.com/revoke", data={"token": refresh_token})


# ---- Per-user sheet client ------------------------------------------------- #
class UserSheet:
    def __init__(self, tg_id: int, refresh_token: str, spreadsheet_id: str | None = None,
                 access_token: str | None = None):
        self.tg_id = tg_id
        self.refresh_token = refresh_token
        self.spreadsheet_id = spreadsheet_id
        self._access_token = access_token

    @property
    def url(self) -> str:
        return f"https://docs.google.com/spreadsheets/d/{self.spreadsheet_id}"

    async def _token(self, force: bool = False) -> str:
        if self._access_token and not force:
            return self._access_token
        if not force:
            cached = await store.get_cached_access_token(self.tg_id)
            if cached:
                self._access_token = cached
                return cached
        tok = await _refresh(self.refresh_token)
        self._access_token = tok["access_token"]
        await store.cache_access_token(
            self.tg_id, self._access_token, int(tok.get("expires_in", 3600)) - 300
        )
        return self._access_token

    async def _api(self, method: str, url: str, **kw):
        for attempt in (0, 1):
            token = await self._token(force=attempt == 1)
            async with httpx.AsyncClient(timeout=20) as c:
                r = await c.request(
                    method, url, headers={"Authorization": f"Bearer {token}"}, **kw
                )
            if r.status_code == 401 and attempt == 0:
                await store.clear_access_token(self.tg_id)
                continue
            if r.status_code in (401, 403, 404):
                raise NeedsReconnect(f"Sheets API {r.status_code}")
            r.raise_for_status()
            return r.json() if r.content else {}

    # -- setup -- #
    async def create(self) -> str:
        body = {
            "properties": {
                "title": config.SHEET_TITLE,
                "locale": "en_GB",
                "timeZone": config.TIMEZONE,
            },
            "sheets": [{
                "properties": {
                    "sheetId": 0,
                    "title": config.TAB,
                    "gridProperties": {"frozenRowCount": 1},
                }
            }],
        }
        res = await self._api("POST", SHEETS, json=body)
        self.spreadsheet_id = res["spreadsheetId"]

        await self._api(
            "PUT",
            f"{SHEETS}/{self.spreadsheet_id}/values/{config.TAB}!A1:E1",
            params={"valueInputOption": "RAW"},
            json={"values": [HEADER]},
        )
        col = lambda i: {"sheetId": 0, "startColumnIndex": i, "endColumnIndex": i + 1, "startRowIndex": 1}
        await self._api("POST", f"{SHEETS}/{self.spreadsheet_id}:batchUpdate", json={"requests": [
            {"repeatCell": {
                "range": {"sheetId": 0, "startRowIndex": 0, "endRowIndex": 1},
                "cell": {"userEnteredFormat": {"textFormat": {"bold": True}}},
                "fields": "userEnteredFormat.textFormat.bold",
            }},
            {"repeatCell": {
                "range": col(1),
                "cell": {"userEnteredFormat": {"numberFormat": {"type": "DATE_TIME", "pattern": "yyyy-mm-dd hh:mm"}}},
                "fields": "userEnteredFormat.numberFormat",
            }},
            {"repeatCell": {
                "range": col(2),
                "cell": {"userEnteredFormat": {"numberFormat": {"type": "NUMBER", "pattern": "#,##0.00"}}},
                "fields": "userEnteredFormat.numberFormat",
            }},
            {"updateDimensionProperties": {
                "range": {"sheetId": 0, "dimension": "COLUMNS", "startIndex": 4, "endIndex": 5},
                "properties": {"pixelSize": 260},
                "fields": "pixelSize",
            }},
        ]})
        return self.spreadsheet_id

    async def exists(self) -> bool:
        if not self.spreadsheet_id:
            return False
        try:
            await self._api("GET", f"{SHEETS}/{self.spreadsheet_id}", params={"fields": "spreadsheetId"})
            return True
        except NeedsReconnect:
            return False

    # -- data -- #
    async def append(self, eid: int, when: datetime, amount: float, category: str, note: str):
        await self._api(
            "POST",
            f"{SHEETS}/{self.spreadsheet_id}/values/{config.TAB}!A:E:append",
            params={"valueInputOption": "USER_ENTERED", "insertDataOption": "INSERT_ROWS"},
            json={"values": [[eid, when.strftime("%Y-%m-%d %H:%M:%S"), amount, category, note]]},
        )

    async def rows(self) -> list[dict]:
        res = await self._api(
            "GET",
            f"{SHEETS}/{self.spreadsheet_id}/values/{config.TAB}!A2:E",
            params={"valueRenderOption": "UNFORMATTED_VALUE", "dateTimeRenderOption": "FORMATTED_STRING"},
        )
        out = []
        for i, r in enumerate(res.get("values", [])):
            r = list(r) + [""] * (5 - len(r))
            when, amount = _parse_date(r[1]), _parse_amount(r[2])
            if when is None or amount is None:
                continue
            out.append({
                "row": i + 1,  # 0-based sheet row index (header is 0)
                "id": _parse_id(r[0]),
                "when": when,
                "amount": amount,
                "category": str(r[3] or "other"),
                "note": str(r[4] or "-"),
            })
        return out

    async def delete_row(self, row_index: int):
        await self._api("POST", f"{SHEETS}/{self.spreadsheet_id}:batchUpdate", json={"requests": [
            {"deleteDimension": {"range": {
                "sheetId": 0, "dimension": "ROWS",
                "startIndex": row_index, "endIndex": row_index + 1,
            }}}
        ]})


# ---- helpers for reading rows people may have edited by hand ---------------- #
_DATE_FORMATS = ["%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d",
                 "%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M", "%d/%m/%Y"]


def _parse_date(v):
    if isinstance(v, (int, float)) and v > 0:  # Sheets serial date
        return (datetime(1899, 12, 30) + timedelta(days=float(v))).replace(tzinfo=config.TZ)
    s = str(v).strip()
    for f in _DATE_FORMATS:
        try:
            return datetime.strptime(s, f).replace(tzinfo=config.TZ)
        except ValueError:
            pass
    return None


def _parse_amount(v):
    try:
        return float(str(v).replace(",", "").replace("$", "").strip())
    except ValueError:
        return None


def _parse_id(v):
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return None
