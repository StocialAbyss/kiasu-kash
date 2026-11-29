"""End-to-end test with fake Telegram, Google and Redis.

Run: pip install -r requirements.txt -r requirements-dev.txt && pytest -q
"""
import json
import os
import re
import sys
import time
from datetime import datetime, timedelta
from urllib.parse import parse_qs, unquote, urlparse

from cryptography.fernet import Fernet

os.environ.update(
    TELEGRAM_BOT_TOKEN="T", TELEGRAM_WEBHOOK_SECRET="sec", GOOGLE_CLIENT_ID="cid",
    GOOGLE_CLIENT_SECRET="cs", ENCRYPTION_KEY=Fernet.generate_key().decode(),
    KV_REST_API_URL="https://redis.test", KV_REST_API_TOKEN="rt", BASE_URL="https://bot.test",
)
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import httpx  # noqa: E402
import respx  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import app as A  # noqa: E402
from expense_bot import config, google, store  # noqa: E402

# ---- fake Redis ---------------------------------------------------------- #
R = {}


async def fake_cmd(*a):
    c = a[0]
    if c == "GET":
        return R.get(a[1])
    if c == "SET":
        R[a[1]] = a[2]
        return "OK"
    if c == "DEL":
        for k in a[1:]:
            R.pop(k, None)
        return 1
    if c == "GETDEL":
        return R.pop(a[1], None)
    if c == "INCR":
        R[a[1]] = str(int(R.get(a[1], 0)) + 1)
        return int(R[a[1]])


store.cmd = fake_cmd

# ---- fake Google Sheets ------------------------------------------------- #
# tabs: title -> {"id": sheetId, "rows": [[...], ...]}  (row 0 = header)
SHEET = {"tabs": {}}
sent = []
S = "https://sheets.googleapis.com/v4/spreadsheets"


def to_serial(v):
    if isinstance(v, str) and re.match(r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d$", v):
        return google._serial(datetime.strptime(v, "%Y-%m-%d %H:%M:%S"))
    return v


def split_range(r):
    title, cells = r.rsplit("!", 1)
    return title.strip("'").replace("''", "'"), cells


def handle_sheets(req):
    url = urlparse(str(req.url))
    path = unquote(url.path)
    q = parse_qs(url.query)
    body = json.loads(req.content) if req.content else {}
    tabs = SHEET["tabs"]

    if req.method == "POST" and path.endswith("/spreadsheets"):
        for s in body["sheets"]:
            p = s["properties"]
            tabs[p["title"]] = {"id": p["sheetId"], "rows": []}
        return httpx.Response(200, json={"spreadsheetId": "SID"})
    if req.method == "GET" and path.endswith("/SID"):
        return httpx.Response(200, json={"sheets": [
            {"properties": {"title": t, "sheetId": v["id"]}} for t, v in tabs.items()]})
    if path.endswith("/SID:batchUpdate"):
        for r in body["requests"]:
            if "addSheet" in r:
                p = r["addSheet"]["properties"]
                assert p["title"] not in tabs
                tabs[p["title"]] = {"id": p["sheetId"], "rows": []}
            if "deleteSheet" in r:
                sid = r["deleteSheet"]["sheetId"]
                [t] = [t for t, v in tabs.items() if v["id"] == sid]
                del tabs[t]
                assert tabs, "deleted last sheet"
            if "deleteDimension" in r:
                rg = r["deleteDimension"]["range"]
                [t] = [t for t, v in tabs.items() if v["id"] == rg["sheetId"]]
                tabs[t]["rows"].pop(rg["startIndex"])
        return httpx.Response(200, json={})
    if path.endswith("/SID/values:batchUpdate"):
        for d in body["data"]:
            t, cells = split_range(d["range"])
            if cells.startswith("A1"):
                rows = tabs[t]["rows"]
                if rows:
                    rows[0] = d["values"][0]
                else:
                    rows.append(d["values"][0])
        return httpx.Response(200, json={})
    if path.endswith(":append"):
        t, _ = split_range(path.split("/values/")[1][: -len(":append")])
        assert q["insertDataOption"] == ["OVERWRITE"]
        for v in body["values"]:
            tabs[t]["rows"].append([to_serial(x) for x in v])
        return httpx.Response(200, json={})
    if path.endswith("/values:batchGet"):
        out = []
        for r in q["ranges"]:
            t, _ = split_range(r)
            out.append({"range": r, "values": tabs[t]["rows"][1:]})
        return httpx.Response(200, json={"valueRanges": out})
    if "/values/" in path and req.method == "GET":
        t, _ = split_range(path.split("/values/")[1])
        return httpx.Response(200, json={"values": tabs[t]["rows"]})
    raise AssertionError(f"unhandled {req.method} {path}")


def setup_mocks(m):
    def tg(req):
        ct = req.headers.get("content-type", "")
        body = json.loads(req.content) if ct.startswith("application/json") else {"doc": True}
        body["_method"] = str(req.url).rsplit("/", 1)[1]
        sent.append(body)
        return httpx.Response(200, json={"ok": True})

    m.post(url__regex=r"https://api\.telegram\.org/.*").mock(side_effect=tg)
    m.post("https://oauth2.googleapis.com/token").mock(return_value=httpx.Response(200, json={
        "access_token": "AT", "expires_in": 3600, "refresh_token": "RT",
        "scope": "https://www.googleapis.com/auth/drive.file"}))
    m.post("https://oauth2.googleapis.com/revoke").mock(return_value=httpx.Response(200))
    m.route(url__startswith=S).mock(side_effect=handle_sheets)


def msg(c, text, uid=42):
    return c.post("/api/telegram", headers={"X-Telegram-Bot-Api-Secret-Token": "sec"}, json={
        "update_id": 1,
        "message": {"message_id": 1, "from": {"id": uid}, "chat": {"id": uid}, "text": text}})


def tap(c, data, uid=42, mid=500):
    return c.post("/api/telegram", headers={"X-Telegram-Bot-Api-Secret-Token": "sec"}, json={
        "update_id": 2, "callback_query": {
            "id": "cb", "from": {"id": uid}, "data": data,
            "message": {"message_id": mid, "chat": {"id": uid}}}})


def buttons():
    """Callback data of the latest message that has an inline keyboard."""
    for m in reversed(sent):
        kb = (m.get("reply_markup") or {}).get("inline_keyboard")
        if kb and "callback_data" in kb[0][0]:
            return [b["callback_data"] for row in kb for b in row]
    raise AssertionError("no keyboard")


def texts(method):
    return [m.get("text", "") for m in sent if m["_method"] == method]


def log_expense(c, text, uid=42):
    """Send an expense and tap Save."""
    msg(c, text, uid)
    assert "Confirm this expense" in last()
    save = next(b for b in buttons() if b.startswith("s:"))
    tap(c, save, uid)
    return texts("editMessageText")[-1]


def last():
    return sent[-1].get("text", "<doc>")


def connect(c, uid=42):
    msg(c, "/connect", uid)
    url = sent[-1]["reply_markup"]["inline_keyboard"][0][0]["url"]
    state = re.search(r"state=([^&]+)", url).group(1)
    r = c.get(f"/oauth/start?state={state}", follow_redirects=False)
    assert "drive.file" in r.headers["location"]
    return c.get(f"/oauth/callback?state={state}&code=XYZ")


def test_full_flow():
    R.clear(); SHEET["tabs"].clear(); sent.clear()
    c = TestClient(A.app)
    now = datetime.now(config.TZ)
    month = now.strftime("%b %Y")
    with respx.mock(assert_all_called=False) as m:
        setup_mocks(m)
        assert c.post("/api/telegram", json={}).status_code == 403
        msg(c, "12 lunch")
        assert "connect" in last().lower()

        assert "Connected" in connect(c).text
        assert list(SHEET["tabs"]) == [month]  # temp tab removed
        assert SHEET["tabs"][month]["rows"][0] == google.HEADER

        assert "expired" in c.get("/oauth/callback?state=42.42.%d.bad&code=x" % time.time()).text

        # Preview first: nothing is written until Save
        msg(c, "12.50 chicken rice")
        assert "Confirm this expense" in last() and "food" in last()
        assert len(SHEET["tabs"][month]["rows"]) == 1
        pid = buttons()[0].split(":")[1]

        # Change category via buttons
        tap(c, f"c:{pid}"); assert "editMessageReplyMarkup" == sent[-1]["_method"]
        assert f"k:{pid}:transport" in buttons()
        tap(c, f"k:{pid}:other"); assert "<b>Category:</b> other" in texts("editMessageText")[-1]

        # Edit item/amount: category picked above is kept
        tap(c, f"e:{pid}"); assert "Send the corrected expense" in last()
        msg(c, "hello"); assert "couldn't find" in last()          # still waiting
        msg(c, "13.40 chicken rice set")
        assert "Edited" in texts("editMessageText")[-1]
        assert "13.40" in last() and "chicken rice set" in last() and "other" in last()
        tap(c, f"s:{pid}")
        assert "Saving…" in texts("editMessageText")[-2]
        assert "Saved <b>SGD 13.40</b>" in texts("editMessageText")[-1] and "#1" in texts("editMessageText")[-1]
        tap(c, f"s:{pid}"); assert "already handled" in texts("editMessageText")[-1]  # no double save
        assert len(SHEET["tabs"][month]["rows"]) == 2

        # Cancel
        msg(c, "99 something"); pid2 = buttons()[0].split(":")[1]
        tap(c, f"x:{pid2}"); assert "not saved" in texts("editMessageText")[-1]
        assert len(SHEET["tabs"][month]["rows"]) == 2

        # Edit with a #tag changes the category
        msg(c, "7 bus"); pid3 = buttons()[0].split(":")[1]
        tap(c, f"e:{pid3}"); msg(c, "7 bus to school #education")
        assert "education" in last()
        tap(c, f"x:{pid3}")

        assert "transport" in log_expense(c, "grab 18.20")
        assert "Today so far: SGD 76.60" in log_expense(c, "45 shopee #shopping")
        row = SHEET["tabs"][month]["rows"][1]
        assert isinstance(row[0], float) and row[1] == "chicken rice set" and row[3] == 13.4 and row[4] == 1

        msg(c, "/month"); assert "SGD 76.60" in last() and "3 items" in last()
        msg(c, "/recent"); assert last().index("#3") < last().index("#1")
        msg(c, "/delete 2"); assert "Deleted #2" in last()
        msg(c, "/undo"); assert "shopee" in last()
        msg(c, "/today"); assert "SGD 13.40" in last() and "1 item)" in last()
        msg(c, "/export"); assert last() == "<doc>"
        msg(c, "/disconnect"); assert "Disconnected" in last()
        msg(c, "5 kopi"); assert "connect" in last().lower()
        msg(c, "/today", uid=99); assert "connect" in last().lower()


def test_legacy_sheet_is_migrated():
    """Sheets made by v1 had one 'Expenses' tab: ID | Date | Amount | Category | Note."""
    R.clear(); SHEET["tabs"].clear(); sent.clear()
    now = datetime.now(config.TZ).replace(tzinfo=None)
    prev = now.replace(day=1) - timedelta(days=3)
    SHEET["tabs"]["Expenses"] = {"id": 0, "rows": [
        ["ID", "Date", "Amount", "Category", "Note"],
        [1, google._serial(prev), 100, "other", "claude credit"],
        [2, google._serial(now - timedelta(minutes=5)), 5, "other", "laksa"],
        [3, google._serial(now - timedelta(minutes=1)), 20, "food", "lunch"],
    ]}
    R["user:42"] = json.dumps({"refresh_token": store.encrypt("RT"), "spreadsheet_id": "SID"})
    c = TestClient(A.app)
    with respx.mock(assert_all_called=False) as m:
        setup_mocks(m)
        msg(c, "/today")
        assert "moved 3 expenses" in sent[-2]["text"]
        assert "SGD 25.00" in last()
        tabs = SHEET["tabs"]
        assert "Expenses" not in tabs
        assert now.strftime("%b %Y") in tabs and prev.strftime("%b %Y") in tabs
        assert tabs[now.strftime("%b %Y")]["rows"][1][1] == "laksa"
        assert json.loads(R["user:42"])["layout"] == store.LAYOUT
        msg(c, "/recent"); assert "claude credit" in last()
        msg(c, "/delete 1"); assert "Deleted #1" in last()
        assert len(tabs[prev.strftime("%b %Y")]["rows"]) == 1  # header only


def test_public_pages():
    c = TestClient(A.app)
    home = c.get("/").text
    assert 'href="/privacy"' in home and "drive.file" in home and "t.me/kiasu_kash_bot" in home
    p = c.get("/privacy")
    assert p.status_code == 200 and "Limited Use" in p.text and "/disconnect" in p.text
    assert c.get("/terms").status_code == 200
