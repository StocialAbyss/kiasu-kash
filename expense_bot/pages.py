"""Public web pages: home, privacy policy, terms (needed for Google OAuth branding)."""

import html

from . import config

BOT_USERNAME = "kiasu_kash_bot"
APP_NAME = "Kiasu Kash"
UPDATED = "29 November 2026"

CSS = """
:root{--g:#1b5e20;--gl:#e8f5e9;--t:#1f2421;--m:#5b635e}
*{box-sizing:border-box}body{margin:0;font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;
color:var(--t);line-height:1.6;background:#fafcfa}
header{background:var(--g);color:#fff}
.wrap{max-width:760px;margin:0 auto;padding:0 22px}
nav{display:flex;justify-content:space-between;align-items:center;padding:16px 0}
nav a{color:#fff;text-decoration:none;margin-left:18px;font-size:.95rem;opacity:.9}
.brand{font-weight:700;font-size:1.15rem;margin:0}
.hero{padding:56px 0 64px}.hero h1{font-size:2.4rem;margin:0 0 10px;line-height:1.15}
.hero p{font-size:1.15rem;opacity:.92;max-width:560px;margin:0 0 26px}
.btn{display:inline-block;background:#fff;color:var(--g);padding:12px 22px;border-radius:10px;
font-weight:600;text-decoration:none}
main{padding:44px 0 30px}h2{margin-top:38px;font-size:1.35rem}
.chat{background:#fff;border:1px solid #dfe7e0;border-radius:14px;padding:18px 20px;max-width:440px}
.me,.bot{padding:9px 13px;border-radius:12px;margin:8px 0;width:fit-content;max-width:90%}
.me{background:#d9fdd3;margin-left:auto}.bot{background:var(--gl)}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:14px}
.card{background:#fff;border:1px solid #dfe7e0;border-radius:12px;padding:16px 18px}
.card h3{margin:0 0 6px;font-size:1.02rem}.card p{margin:0;color:var(--m);font-size:.95rem}
code{background:var(--gl);padding:1px 6px;border-radius:5px}
footer{border-top:1px solid #dfe7e0;color:var(--m);font-size:.9rem;padding:22px 0 40px}
footer a{color:var(--m);margin-right:16px}
.doc h1{font-size:1.9rem;margin-bottom:4px}.doc .upd{color:var(--m);margin-top:0}
li{margin:4px 0}
main a{color:var(--g)}
"""


def _layout(title: str, body: str, hero: str = "") -> str:
    verify = (f'<meta name="google-site-verification" content="{html.escape(config.GOOGLE_SITE_VERIFICATION)}">'
              if config.GOOGLE_SITE_VERIFICATION else "")
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)}</title>
<meta name="description" content="{APP_NAME}: log expenses by texting a Telegram bot. Every entry goes into a Google Sheet in your own Drive.">
{verify}<style>{CSS}</style></head><body>
<header><div class="wrap"><nav><p class="brand">💸 {APP_NAME}</p>
<div><a href="/">Home</a><a href="/privacy">Privacy</a><a href="/terms">Terms</a></div></nav>{hero}</div></header>
<main class="wrap">{body}</main>
<footer class="wrap"><a href="/privacy">Privacy Policy</a><a href="/terms">Terms of Service</a>
<a href="https://t.me/{BOT_USERNAME}">Telegram bot</a><br>© 2026 {APP_NAME}. Contact: {_contact()}</footer>
</body></html>"""


def _contact() -> str:
    e = html.escape(config.CONTACT_EMAIL)
    return f'<a href="mailto:{e}">{e}</a>' if config.CONTACT_EMAIL else "via the Telegram bot"


def home() -> str:
    hero = f"""<section class="hero"><h1>Track every cent.<br>Don't kena caught off guard.</h1>
<p>{APP_NAME} is a Telegram bot that logs your expenses. Text it what you spent, and it
writes the expense into a Google Sheet in <b>your own</b> Google Drive, sorted by month.</p>
<a class="btn" href="https://t.me/{BOT_USERNAME}">Open @{BOT_USERNAME} on Telegram</a></section>"""
    c = config.CURRENCY
    body = f"""
<h2>How it works</h2>
<div class="chat">
<div class="me">12.50 chicken rice</div>
<div class="bot">✅ Logged <b>{c} 12.50</b> — chicken rice [food]<br>Today so far: {c} 12.50</div>
<div class="me">/month</div>
<div class="bot"><b>November 2026</b><br>Total: {c} 412.30<br>• food: {c} 198.40 (48%)<br>• transport: {c} 96.10 (23%)</div>
</div>

<h2>Features</h2>
<div class="grid">
<div class="card"><h3>Log in seconds</h3><p>Send <code>12.50 lunch</code> or <code>grab 18.20</code>. Categories are guessed automatically, or add <code>#tag</code>.</p></div>
<div class="card"><h3>Your sheet, your data</h3><p>Expenses go into a spreadsheet in your Google Drive, with a new tab for each month.</p></div>
<div class="card"><h3>Instant summaries</h3><p><code>/today</code>, <code>/week</code> and <code>/month</code> show totals by category.</p></div>
<div class="card"><h3>Easy fixes</h3><p><code>/undo</code>, <code>/delete</code>, or edit the sheet directly. <code>/export</code> gives you a CSV.</p></div>
</div>

<h2>How we use your Google account</h2>
<p>When you send <code>/connect</code>, Google asks you to let {APP_NAME} create a spreadsheet in your Drive.
We request only the <code>drive.file</code> permission, which lets the app open the files it creates itself.
It cannot see, read or change any other files in your Google Drive. You can disconnect at any time with
<code>/disconnect</code> or from your <a href="https://myaccount.google.com/permissions">Google Account permissions</a>.
Read the full <a href="/privacy">Privacy Policy</a>.</p>
"""
    return _layout(f"{APP_NAME} – Expense tracker for Telegram", body, hero)


def privacy() -> str:
    body = f"""<div class="doc">
<h1>Privacy Policy</h1><p class="upd">Last updated: {UPDATED}</p>

<p>{APP_NAME} ("we", "the app") is a personal expense tracker that you use through the Telegram bot
<a href="https://t.me/{BOT_USERNAME}">@{BOT_USERNAME}</a>. This policy explains what information the app handles and why.</p>

<h2>Information we handle</h2>
<ul>
<li><b>Telegram details:</b> your Telegram user ID and chat ID, so the bot knows who sent a message and where to reply.
We don't store your name, phone number or message history.</li>
<li><b>Expense messages:</b> the text you send (for example "12.50 lunch") is read to work out the amount, item and category,
then written to your Google Sheet. We don't keep a copy of your expenses on our servers.</li>
<li><b>Google account access:</b> when you connect Google, we store an encrypted OAuth refresh token and the ID of the spreadsheet we created for you,
so the bot can keep adding to that sheet.</li>
</ul>

<h2>Google user data</h2>
<p>{APP_NAME} requests only the <code>https://www.googleapis.com/auth/drive.file</code> scope. With it, the app can create one spreadsheet in your Google Drive,
and read and write only that spreadsheet. It cannot access any other files in your Drive, your email, contacts or any other Google data.</p>
<p>We use this access only to provide the expense tracker's features: adding expenses, reading them back for summaries such as <code>/today</code> and <code>/month</code>,
deleting entries when you ask, and exporting a CSV for you.</p>
<p>{APP_NAME}'s use and transfer to any other app of information received from Google APIs will adhere to the
<a href="https://developers.google.com/terms/api-services-user-data-policy">Google API Services User Data Policy</a>, including the Limited Use requirements.
We do not sell your data, use it for advertising, or use it to train AI models, and no human reads it except where you ask us for support or where the law requires it.</p>

<h2>Where data is stored</h2>
<ul>
<li><b>Your expenses</b> are stored in your own Google Sheet, which you own and control.</li>
<li><b>Your encrypted Google token, spreadsheet ID and Telegram user ID</b> are stored in a database run by Upstash, and the app runs on Vercel.
Both are cloud providers that process data on our behalf.</li>
<li>Messages pass through Telegram's servers, which are covered by <a href="https://telegram.org/privacy">Telegram's Privacy Policy</a>.</li>
</ul>

<h2>Security</h2>
<p>Google tokens are encrypted before they are stored, and all connections use HTTPS. Requests to the bot are checked to confirm they genuinely come from Telegram.</p>

<h2>Your choices and deleting your data</h2>
<ul>
<li>Send <code>/disconnect</code> to revoke Google access and delete your stored token and spreadsheet ID from our database.</li>
<li>You can also remove access at any time from your <a href="https://myaccount.google.com/permissions">Google Account permissions</a>.</li>
<li>Your spreadsheet stays in your Google Drive after you disconnect. You can delete it yourself whenever you like.</li>
</ul>

<h2>Children</h2>
<p>{APP_NAME} is not intended for children under 13.</p>

<h2>Changes</h2>
<p>If this policy changes, we'll update the date above.</p>

<h2>Contact</h2>
<p>Questions? Contact us {('at ' + _contact()) if config.CONTACT_EMAIL else 'via the Telegram bot'}.</p>
</div>"""
    return _layout(f"Privacy Policy – {APP_NAME}", body)


def terms() -> str:
    body = f"""<div class="doc">
<h1>Terms of Service</h1><p class="upd">Last updated: {UPDATED}</p>
<p>By using {APP_NAME} (the Telegram bot <a href="https://t.me/{BOT_USERNAME}">@{BOT_USERNAME}</a> and this website), you agree to these terms.</p>
<h2>The service</h2>
<p>{APP_NAME} is a free personal expense tracker. It records expenses you send to the bot into a Google Sheet in your own Google Drive.
It is a hobby project provided "as is", without warranties of any kind, and may change or stop at any time.</p>
<h2>Your responsibilities</h2>
<ul>
<li>Use the bot only for lawful purposes and don't try to disrupt or misuse it.</li>
<li>Check your own records. Automatic amounts and categories can be wrong, and {APP_NAME} isn't financial, tax or accounting advice.</li>
<li>You own your spreadsheet and its contents.</li>
</ul>
<h2>Liability</h2>
<p>To the extent permitted by law, {APP_NAME} is not liable for any loss arising from using the service, including lost or incorrect data.</p>
<h2>Ending use</h2>
<p>You can stop at any time by sending <code>/disconnect</code>. We may suspend access that abuses the service.</p>
<h2>Privacy</h2>
<p>See our <a href="/privacy">Privacy Policy</a> for how data is handled.</p>
<h2>Contact</h2>
<p>Contact us {('at ' + _contact()) if config.CONTACT_EMAIL else 'via the Telegram bot'}.</p>
</div>"""
    return _layout(f"Terms of Service – {APP_NAME}", body)
