"""Google OAuth + Sheets API, using plain HTTP calls.

Scope is `drive.file`: the bot can only see the spreadsheet it creates for
the user, nothing else in their Drive. Google treats it as non-sensitive.

Sheet layout: one tab per month ("Nov 2026"), newest first.
    A Date | B Item | C Category | D Amount | E #  ...  G:H summary panel
"""

from datetime import datetime, timedelta
from urllib.parse import quote, urlencode

from . import config, http, store
from .parsing import CATEGORY_KEYWORDS

SCOPE = "https://www.googleapis.com/auth/drive.file"
TOKEN_URL = "https://oauth2.googleapis.com/token"
SHEETS = "https://sheets.googleapis.com/v4/spreadsheets"

HEADER = ["Date", "Item", "Category", "Amount", "#"]
TAB_FORMAT = "%b %Y"          # "Nov 2026"
LEGACY_TAB = "Expenses"       # layout used by the first version
ROWS = 1000                   # pre-formatted rows per month tab
CATEGORIES = list(CATEGORY_KEYWORDS) + ["other"]

# Colours (0-1 RGB)
GREEN_DARK = {"red": 0.106, "green": 0.369, "blue": 0.125}
GREEN_LIGHT = {"red": 0.910, "green": 0.961, "blue": 0.914}
WHITE = {"red": 1, "green": 1, "blue": 1}
GREY = {"red": 0.6, "green": 0.6, "blue": 0.6}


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
    c = http.client()
    r = await c.post(TOKEN_URL, data={
        "code": code,
        "client_id": config.GOOGLE_CLIENT_ID,
        "client_secret": config.GOOGLE_CLIENT_SECRET,
        "redirect_uri": config.REDIRECT_URI,
        "grant_type": "authorization_code",
    })
    r.raise_for_status()
    return r.json()


async def _refresh(refresh_token: str) -> dict:
    c = http.client()
    r = await c.post(TOKEN_URL, data={
        "refresh_token": refresh_token,
        "client_id": config.GOOGLE_CLIENT_ID,
        "client_secret": config.GOOGLE_CLIENT_SECRET,
        "grant_type": "refresh_token",
    })
    if r.status_code in (400, 401):
        raise NeedsReconnect("Google access expired or was revoked")
    r.raise_for_status()
    return r.json()


async def revoke(refresh_token: str):
    c = http.client()
    await c.post("https://oauth2.googleapis.com/revoke", data={"token": refresh_token})


# ---- Tab helpers ----------------------------------------------------------- #
def tab_title(dt: datetime) -> str:
    return dt.strftime(TAB_FORMAT)


def tab_month(title: str):
    """'Nov 2026' -> (2026, 11), or None if it's not a month tab."""
    try:
        d = datetime.strptime(title.strip(), TAB_FORMAT)
        return d.year, d.month
    except ValueError:
        return None


def a1(title: str, cells: str) -> str:
    return "'" + title.replace("'", "''") + "'!" + cells


def _rng(sid, r0=None, r1=None, c0=None, c1=None):
    out = {"sheetId": sid}
    for k, v in (("startRowIndex", r0), ("endRowIndex", r1),
                 ("startColumnIndex", c0), ("endColumnIndex", c1)):
        if v is not None:
            out[k] = v
    return out


def _fmt(rng, fmt: dict, fields: str):
    return {"repeatCell": {"range": rng, "cell": {"userEnteredFormat": fmt}, "fields": fields}}


def _width(sid, col, px):
    return {"updateDimensionProperties": {
        "range": {"sheetId": sid, "dimension": "COLUMNS", "startIndex": col, "endIndex": col + 1},
        "properties": {"pixelSize": px}, "fields": "pixelSize"}}


def money_pattern() -> str:
    return f'"{config.CURRENCY} "#,##0.00'


def category_dropdown(sid: int) -> dict:
    """Category dropdown (not strict, so new #tags still work)."""
    return {"setDataValidation": {"range": _rng(sid, 1, ROWS, 2, 3), "rule": {
        "condition": {"type": "ONE_OF_LIST",
                      "values": [{"userEnteredValue": c} for c in CATEGORIES]},
        "strict": False, "showCustomUi": True}}}


def month_tab_requests(sid: int) -> list[dict]:
    """Formatting for a freshly created month tab."""
    money = {"numberFormat": {"type": "CURRENCY", "pattern": money_pattern()}}
    return [
        # Header row
        _fmt(_rng(sid, 0, 1, 0, 5),
             {"backgroundColor": GREEN_DARK, "verticalAlignment": "MIDDLE",
              "textFormat": {"bold": True, "foregroundColor": WHITE, "fontSize": 11}},
             "userEnteredFormat(backgroundColor,textFormat,verticalAlignment)"),
        {"updateDimensionProperties": {
            "range": {"sheetId": sid, "dimension": "ROWS", "startIndex": 0, "endIndex": 1},
            "properties": {"pixelSize": 32}, "fields": "pixelSize"}},
        # Striped rows
        {"addBanding": {"bandedRange": {
            "range": _rng(sid, 1, ROWS, 0, 5),
            "rowProperties": {"firstBandColor": WHITE, "secondBandColor": GREEN_LIGHT}}}},
        # Column formats
        _fmt(_rng(sid, 1, ROWS, 0, 1),
             {"numberFormat": {"type": "DATE_TIME", "pattern": "ddd, d mmm yyyy  h:mm am/pm"},
              "horizontalAlignment": "LEFT"},
             "userEnteredFormat(numberFormat,horizontalAlignment)"),
        _fmt(_rng(sid, 1, ROWS, 3, 4), money, "userEnteredFormat.numberFormat"),
        _fmt(_rng(sid, 0, ROWS, 4, 5),
             {"horizontalAlignment": "CENTER", "textFormat": {"foregroundColor": GREY, "fontSize": 9}},
             "userEnteredFormat(horizontalAlignment,textFormat)"),
        _fmt(_rng(sid, 0, 1, 4, 5),
             {"textFormat": {"foregroundColor": WHITE, "bold": True, "fontSize": 9}},
             "userEnteredFormat.textFormat"),
        category_dropdown(sid),
        # Column widths: Date, Item, Category, Amount, #, gap, label, value
        _width(sid, 0, 210), _width(sid, 1, 260), _width(sid, 2, 130),
        _width(sid, 3, 120), _width(sid, 4, 45), _width(sid, 5, 30),
        _width(sid, 6, 130), _width(sid, 7, 120),
        # Summary panel (G1:H...)
        _fmt(_rng(sid, 0, 1, 6, 8),
             {"backgroundColor": GREEN_DARK,
              "textFormat": {"bold": True, "foregroundColor": WHITE, "fontSize": 11}},
             "userEnteredFormat(backgroundColor,textFormat)"),
        _fmt(_rng(sid, 1, 3, 6, 7), {"textFormat": {"bold": True}}, "userEnteredFormat.textFormat"),
        _fmt(_rng(sid, 1, 2, 7, 8), {**money, "textFormat": {"bold": True, "fontSize": 12}},
             "userEnteredFormat(numberFormat,textFormat)"),
        _fmt(_rng(sid, 4, 5, 6, 8),
             {"backgroundColor": GREEN_LIGHT, "textFormat": {"bold": True}},
             "userEnteredFormat(backgroundColor,textFormat)"),
        _fmt(_rng(sid, 5, 40, 7, 8), money, "userEnteredFormat.numberFormat"),
    ]


def month_tab_values(title: str) -> list[dict]:
    query = ('=IFERROR(QUERY(C2:D, "select C, sum(D) where C is not null '
             "group by C order by sum(D) desc label sum(D) ''\", 0), \"\")")
    return [
        {"range": a1(title, "A1:E1"), "values": [HEADER]},
        {"range": a1(title, "G1:H6"), "values": [
            [title, ""],
            ["Total", "=SUM(D2:D)"],
            ["Entries", "=COUNT(D2:D)"],
            ["", ""],
            ["Category", "Spent"],
            [query, ""],
        ]},
    ]


# ---- Per-user sheet client ------------------------------------------------- #
class UserSheet:
    def __init__(self, tg_id: int, refresh_token: str, spreadsheet_id: str | None = None,
                 access_token: str | None = None):
        self.tg_id = tg_id
        self.refresh_token = refresh_token
        self.spreadsheet_id = spreadsheet_id
        self._access_token = access_token
        self._tabs: dict[str, int] | None = None  # title -> sheetId

    @property
    def url(self) -> str:
        return f"https://docs.google.com/spreadsheets/d/{self.spreadsheet_id}"

    # -- auth / http -- #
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
            c = http.client()
            r = await c.request(method, url, headers={"Authorization": f"Bearer {token}"}, **kw)
            if r.status_code == 401 and attempt == 0:
                await store.clear_access_token(self.tg_id)
                continue
            if r.status_code in (401, 403, 404):
                raise NeedsReconnect(f"Sheets API {r.status_code}")
            r.raise_for_status()
            return r.json() if r.content else {}

    def _u(self, suffix: str = "") -> str:
        return f"{SHEETS}/{self.spreadsheet_id}{suffix}"

    async def _batch(self, requests: list[dict]):
        if requests:
            await self._api("POST", self._u(":batchUpdate"), json={"requests": requests})

    async def _write(self, data: list[dict]):
        await self._api("POST", self._u("/values:batchUpdate"),
                        json={"valueInputOption": "USER_ENTERED", "data": data})

    # -- tabs -- #
    async def tabs(self, refresh: bool = False) -> dict[str, int]:
        if self._tabs is None or refresh:
            res = await self._api("GET", self._u(), params={"fields": "sheets.properties(sheetId,title)"})
            self._tabs = {s["properties"]["title"]: s["properties"]["sheetId"]
                          for s in res.get("sheets", [])}
        return self._tabs

    async def ensure_month_tab(self, dt: datetime) -> str:
        title = tab_title(dt)
        tabs = await self.tabs()
        if title in tabs:
            return title
        sid = dt.year * 100 + dt.month
        if sid in tabs.values():
            sid = max(tabs.values()) + 1
        # Newest month goes first (left-most)
        await self._batch([{"addSheet": {"properties": {
            "sheetId": sid, "title": title, "index": 0,
            "gridProperties": {"rowCount": ROWS, "columnCount": 8,
                               "frozenRowCount": 1, "hideGridlines": True},
        }}}] + month_tab_requests(sid))
        await self._write(month_tab_values(title))
        tabs[title] = sid
        return title

    # -- setup -- #
    async def create(self, now: datetime) -> str:
        res = await self._api("POST", SHEETS, json={
            "properties": {"title": config.SHEET_TITLE, "locale": "en_GB",
                           "timeZone": config.TIMEZONE},
            "sheets": [{"properties": {"sheetId": 1, "title": "_setup"}}],
        })
        self.spreadsheet_id = res["spreadsheetId"]
        self._tabs = {"_setup": 1}
        await self.ensure_month_tab(now)
        await self._batch([{"deleteSheet": {"sheetId": 1}}])
        self._tabs.pop("_setup", None)
        return self.spreadsheet_id

    async def exists(self) -> bool:
        if not self.spreadsheet_id:
            return False
        try:
            await self.tabs(refresh=True)
            return True
        except NeedsReconnect:
            return False

    async def refresh_category_dropdowns(self):
        """Update every month tab's dropdown to the current category list."""
        tabs = await self.tabs()
        await self._batch([category_dropdown(sid) for t, sid in tabs.items() if tab_month(t)])

    async def migrate_legacy(self) -> int:
        """Move rows from the old single 'Expenses' tab into month tabs."""
        tabs = await self.tabs()
        if LEGACY_TAB not in tabs:
            return 0
        res = await self._api("GET", self._u("/values/" + quote(a1(LEGACY_TAB, "A1:Z"), safe="")),
                              params={"valueRenderOption": "UNFORMATTED_VALUE",
                                      "dateTimeRenderOption": "SERIAL_NUMBER"})
        values = res.get("values", [])
        header = [str(h).strip().lower() for h in (values[0] if values else [])]
        col = lambda *names: next((header.index(n) for n in names if n in header), None)
        ci = {"id": col("id", "#"), "date": col("date"), "item": col("item", "note"),
              "cat": col("category"), "amt": col("amount")}

        by_month: dict[str, list] = {}
        for r in values[1:]:
            get = lambda k: r[ci[k]] if ci[k] is not None and ci[k] < len(r) else ""
            when = _parse_date(get("date"))
            amount = _parse_amount(get("amt"))
            if when is None or amount is None:
                continue
            title = await self.ensure_month_tab(when)
            by_month.setdefault(title, []).append(
                [_serial(when), get("item") or "-", get("cat") or "other", amount, get("id")])

        for title, rows in by_month.items():
            rows.sort(key=lambda x: x[0])
            await self._api(
                "POST", self._u("/values/" + quote(a1(title, "A:E"), safe="") + ":append"),
                params={"valueInputOption": "USER_ENTERED", "insertDataOption": "OVERWRITE"},
                json={"values": rows},
            )
        await self.ensure_month_tab(datetime.now(config.TZ))  # never leave zero tabs
        moved = sum(len(v) for v in by_month.values())
        non_empty = sum(1 for r in values[1:] if any(str(x).strip() for x in r))
        if moved == non_empty:
            await self._batch([{"deleteSheet": {"sheetId": tabs[LEGACY_TAB]}}])
        else:
            # Some rows couldn't be read: keep them, just rename so we don't re-migrate.
            await self._batch([{"updateSheetProperties": {
                "properties": {"sheetId": tabs[LEGACY_TAB], "title": "Old expenses (check)"},
                "fields": "title"}}])
        tabs.pop(LEGACY_TAB, None)
        return moved

    # -- data -- #
    async def append(self, eid: int, when: datetime, amount: float, category: str, item: str):
        title = await self.ensure_month_tab(when)
        await self._api(
            "POST", self._u("/values/" + quote(a1(title, "A:E"), safe="") + ":append"),
            # OVERWRITE writes into the pre-formatted rows instead of inserting
            # new (unformatted) ones.
            params={"valueInputOption": "USER_ENTERED", "insertDataOption": "OVERWRITE"},
            json={"values": [[when.strftime("%Y-%m-%d %H:%M:%S"), item, category, amount, eid]]},
        )

    async def rows(self, months: list[tuple[int, int]] | None = None) -> list[dict]:
        """Rows from the given (year, month) tabs, or every month tab if None."""
        tabs = await self.tabs()
        wanted = [(t, sid) for t, sid in tabs.items()
                  if tab_month(t) and (months is None or tab_month(t) in months)]
        if not wanted:
            return []
        params = [("ranges", a1(t, "A2:E")) for t, _ in wanted]
        params += [("valueRenderOption", "UNFORMATTED_VALUE"),
                   ("dateTimeRenderOption", "SERIAL_NUMBER")]
        res = await self._api("GET", self._u("/values:batchGet"), params=params)

        out = []
        for (title, sid), vr in zip(wanted, res.get("valueRanges", [])):
            for i, r in enumerate(vr.get("values", [])):
                r = list(r) + [""] * (5 - len(r))
                when, amount = _parse_date(r[0]), _parse_amount(r[3])
                if when is None or amount is None:
                    continue
                out.append({
                    "sheet_id": sid,
                    "row": i + 1,  # 0-based grid row (header is 0)
                    "when": when,
                    "item": str(r[1] or "-"),
                    "category": str(r[2] or "other"),
                    "amount": amount,
                    "id": _parse_id(r[4]),
                })
        out.sort(key=lambda x: x["when"])
        return out

    async def delete_row(self, sheet_id: int, row_index: int):
        await self._batch([{"deleteDimension": {"range": {
            "sheetId": sheet_id, "dimension": "ROWS",
            "startIndex": row_index, "endIndex": row_index + 1}}}])


def months_between(start: datetime, end: datetime) -> list[tuple[int, int]]:
    out, y, m = [], start.year, start.month
    while (y, m) <= (end.year, end.month):
        out.append((y, m))
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


# ---- value parsing (people may edit the sheet by hand) ---------------------- #
_EPOCH = datetime(1899, 12, 30)
_DATE_FORMATS = ["%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d",
                 "%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M", "%d/%m/%Y"]


def _serial(dt: datetime) -> float:
    return (dt.replace(tzinfo=None) - _EPOCH).total_seconds() / 86400


def _parse_date(v):
    if isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0:
        return (_EPOCH + timedelta(days=float(v))).replace(tzinfo=config.TZ)
    s = str(v).strip()
    for f in _DATE_FORMATS:
        try:
            return datetime.strptime(s, f).replace(tzinfo=config.TZ)
        except ValueError:
            pass
    return None


def _parse_amount(v):
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return float(v)
    try:
        return float(str(v).replace(",", "").replace("$", "").replace(config.CURRENCY, "").strip())
    except ValueError:
        return None


def _parse_id(v):
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return None
