import json, os, re, sys, time
from cryptography.fernet import Fernet
os.environ.update(TELEGRAM_BOT_TOKEN="T", TELEGRAM_WEBHOOK_SECRET="sec", GOOGLE_CLIENT_ID="cid",
  GOOGLE_CLIENT_SECRET="cs", ENCRYPTION_KEY=Fernet.generate_key().decode(),
  KV_REST_API_URL="https://redis.test", KV_REST_API_TOKEN="rt", BASE_URL="https://bot.test")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import httpx, respx
from fastapi.testclient import TestClient
import app as A
from expense_bot import store

# in-memory redis
R = {}
async def fake_cmd(*a):
    c = a[0]
    if c=="GET": return R.get(a[1])
    if c=="SET": R[a[1]]=a[2]; return "OK"
    if c=="DEL":
        for k in a[1:]: R.pop(k,None)
        return 1
    if c=="INCR": R[a[1]]=str(int(R.get(a[1],0))+1); return int(R[a[1]])
store.cmd = fake_cmd

sent = []
SHEET = {"values": []}  # data rows only

def setup_mocks(m):
    def tg(req):
        sent.append(json.loads(req.content) if req.headers.get("content-type","").startswith("application/json") else {"doc": True})
        return httpx.Response(200, json={"ok": True})
    m.post(url__regex=r"https://api\.telegram\.org/.*").mock(side_effect=tg)
    m.post("https://oauth2.googleapis.com/token").mock(side_effect=lambda req:
        httpx.Response(200, json={"access_token":"AT","expires_in":3600,"refresh_token":"RT",
                                  "scope":"https://www.googleapis.com/auth/drive.file"}))
    S = "https://sheets.googleapis.com/v4/spreadsheets"
    m.post(S).mock(return_value=httpx.Response(200, json={"spreadsheetId":"SID"}))
    m.put(url__regex=rf"{S}/SID/values/.*").mock(return_value=httpx.Response(200, json={}))
    def batch(req):
        body = json.loads(req.content)
        for r in body["requests"]:
            if "deleteDimension" in r:
                i = r["deleteDimension"]["range"]["startIndex"]; SHEET["values"].pop(i-1)
        return httpx.Response(200, json={})
    m.post(f"{S}/SID:batchUpdate").mock(side_effect=batch)
    def append(req):
        row = json.loads(req.content)["values"][0]
        eid, d, amt, cat, note = row
        SHEET["values"].append([eid, d[:16], amt, cat, note])  # sheet shows yyyy-mm-dd hh:mm
        return httpx.Response(200, json={})
    m.post(url__regex=rf"{S}/SID/values/.*:append.*").mock(side_effect=append)
    m.get(url__regex=rf"{S}/SID/values/.*").mock(side_effect=lambda req: httpx.Response(200, json={"values": SHEET["values"]}))
    m.get(url__regex=rf"{S}/SID\?.*").mock(return_value=httpx.Response(200, json={"spreadsheetId":"SID"}))
    m.post("https://oauth2.googleapis.com/revoke").mock(return_value=httpx.Response(200))

def msg(c, text, uid=42):
    return c.post("/api/telegram", headers={"X-Telegram-Bot-Api-Secret-Token":"sec"},
        json={"update_id":1,"message":{"message_id":1,"from":{"id":uid},"chat":{"id":uid},"text":text}})

def last(): return sent[-1].get("text","<doc>")

def test_flow():
    c = TestClient(A.app)
    with respx.mock(assert_all_called=False) as m:
        setup_mocks(m)
        assert c.post("/api/telegram", json={}).status_code == 403
        msg(c, "12 lunch"); assert "connect" in last().lower()
        url = sent[-1]["reply_markup"]["inline_keyboard"][0][0]["url"]
        state = re.search(r"state=([^&]+)", url).group(1)
        r = c.get(f"/oauth/start?state={state}", follow_redirects=False)
        assert r.status_code in (302,307) and "accounts.google.com" in r.headers["location"]
        assert "drive.file" in r.headers["location"]
        r = c.get(f"/oauth/callback?state={state}&code=XYZ"); assert "Connected" in r.text
        print("CALLBACK MSG:", last())
        # forged state rejected
        assert "expired" in c.get("/oauth/callback?state=42.42.%d.bad&code=x" % time.time()).text
        msg(c, "12.50 chicken rice"); print(last())
        msg(c, "grab 18.20"); print(last())
        msg(c, "45 shopee #shopping"); print(last())
        msg(c, "/today"); print(last())
        msg(c, "/month"); print(last())
        msg(c, "/recent"); print(last())
        msg(c, "/delete 2"); print(last())
        msg(c, "/undo"); print(last())
        msg(c, "/today"); print(last())
        msg(c, "/export"); print(last())
        msg(c, "/sheet"); print(sent[-1]["reply_markup"])
        msg(c, "hello"); print(last())
        msg(c, "/disconnect"); print(last())
        msg(c, "5 kopi"); assert "connect" in last().lower()
        # other user isolated
        msg(c, "/today", uid=99); assert "connect" in last().lower()
