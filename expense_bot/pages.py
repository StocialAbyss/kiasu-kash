"""Public web pages: home, privacy policy and terms (also used for Google OAuth branding)."""

import html

from . import config

BOT_USERNAME = config.BOT_USERNAME
BOT_URL = f"https://t.me/{BOT_USERNAME}"
APP_NAME = "Kiasu Kash"
UPDATED = "1 December 2026"

FONTS = ("https://fonts.googleapis.com/css2?family=Archivo:wdth,wght@62..125,400..900"
         "&family=IBM+Plex+Mono:wght@400;600&display=swap")

CSS = """
:root{
  --green:#1b5e20; --green-2:#2e7d32; --kaya:#f2b705; --kopi:#3b2a20;
  --tile:#f3f7f2; --paper:#ffffff; --muted:#5f6b60; --line:#d6e2d5;
  --s-1:.875rem; --s0:1rem; --s1:1.125rem; --s2:1.375rem; --s3:1.75rem; --s4:2.25rem; --s5:3.5rem;
}
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--tile);color:var(--kopi);font:400 var(--s0)/1.6 "Archivo",system-ui,sans-serif}
a{color:var(--green)}
a:focus-visible,.btn:focus-visible{outline:3px solid var(--kaya);outline-offset:3px;border-radius:6px}
.wrap{max-width:1080px;margin:0 auto;padding:0 24px}
.skip{position:absolute;left:-9999px}.skip:focus{left:16px;top:12px;background:#fff;padding:8px 12px;z-index:9}

/* nav */
.nav{display:flex;align-items:center;justify-content:space-between;padding:18px 24px;gap:16px}
.brand{display:flex;align-items:center;gap:10px;color:inherit;text-decoration:none;
  font-weight:850;font-stretch:112%;font-size:var(--s1)}
.brand img{width:40px;height:40px}
.nav nav{display:flex;gap:22px;align-items:center}
.nav nav a{color:inherit;text-decoration:none;font-size:var(--s-1);font-weight:500}
.nav nav a:hover{text-decoration:underline}

/* hero */
.hero{background:var(--green);color:#fff;overflow:hidden}
.hero-grid{display:grid;grid-template-columns:1.1fr .9fr;gap:40px;align-items:end;padding-top:28px}
.hero h1{font-size:clamp(2.4rem,5.4vw,4rem);line-height:1.02;font-weight:900;font-stretch:118%;
  letter-spacing:-.01em;margin:0 0 20px;max-width:13ch}
.hero p{font-size:var(--s1);max-width:46ch;margin:0 0 28px;color:#e6f2e6}
.hero-copy{padding-bottom:72px}
.btn{display:inline-flex;align-items:center;gap:10px;background:var(--kaya);color:var(--kopi);
  font-weight:800;font-stretch:108%;text-decoration:none;padding:14px 22px;border-radius:12px;
  box-shadow:0 4px 0 #b88700;white-space:nowrap}
.btn:hover{transform:translateY(1px);box-shadow:0 3px 0 #b88700}
.btn:active{transform:translateY(4px);box-shadow:none}
.btn svg{width:20px;height:20px}
.hero small{display:block;margin-top:14px;color:#b9d8ba;font-size:var(--s-1)}

/* uncle + receipt */
.stage{position:relative;height:470px}
.uncle{position:absolute;left:-12px;bottom:-70px;width:410px;filter:drop-shadow(0 12px 0 rgba(0,0,0,.14))}
.receipt{position:absolute;right:0;top:24px;width:214px;background:var(--paper);color:#222;
  font:400 12.5px/1.55 "IBM Plex Mono",ui-monospace,monospace;padding:16px 16px 20px;
  transform:rotate(4deg);box-shadow:0 14px 28px rgba(0,0,0,.22);
  animation:print 1.6s cubic-bezier(.3,.7,.3,1) .3s both}
.receipt::after{content:"";position:absolute;left:0;right:0;bottom:-8px;height:8px;
  background:linear-gradient(-45deg,transparent 6px,var(--paper) 0) 0 0/12px 8px,
             linear-gradient(45deg,transparent 6px,var(--paper) 0) 0 0/12px 8px}
.receipt h2{font:600 13.5px/1.3 "IBM Plex Mono",monospace;text-align:center;margin:2px 0}
.hero .receipt p{font:inherit;color:#666;text-align:center;max-width:none;margin:0 0 10px}
.hero .receipt p.bye{margin:12px 0 0}
.receipt table{width:100%;border-collapse:collapse}
.receipt td{padding:1px 0}.receipt td:last-child{text-align:right}
.receipt .tot td{border-top:1px dashed #999;padding-top:8px;font-weight:600}
@keyframes print{from{clip-path:inset(0 0 100% 0)}to{clip-path:inset(0 0 0 0)}}
@media (prefers-reduced-motion:reduce){.receipt{animation:none}.btn:hover,.btn:active{transform:none}}

/* sections */
section.block{padding:72px 0 8px}
section.block h2{font-size:var(--s4);line-height:1.1;font-weight:850;font-stretch:112%;margin:0 0 12px}
.lede{font-size:var(--s1);color:var(--muted);max-width:58ch;margin:0 0 32px}

/* steps (a real sequence, so they're numbered) */
.steps{display:grid;grid-template-columns:repeat(3,1fr);gap:28px;list-style:none;padding:0;margin:0;counter-reset:s}
.steps li{counter-increment:s;padding-top:58px;position:relative}
.steps li::before{content:counter(s);position:absolute;top:0;left:0;width:44px;height:44px;border-radius:50%;
  background:var(--green);color:#fff;display:grid;place-items:center;font-weight:850;font-size:var(--s2)}
.steps h3{font-size:var(--s2);font-weight:800;margin:0 0 6px;line-height:1.25}
.steps p{margin:0 0 14px;color:var(--muted)}

/* chat mock */
.phone{background:#dfe9de;border-radius:16px;padding:14px;font-size:var(--s-1);line-height:1.45}
.bub{background:#fff;border-radius:12px;padding:9px 12px;margin:0 0 8px;max-width:92%;box-shadow:0 1px 0 rgba(0,0,0,.08)}
.bub:last-child{margin-bottom:0}
.bub.me{background:#d9f7c9;margin-left:auto;width:fit-content}
.kb{display:grid;grid-template-columns:1fr 1fr;gap:5px}
.kb span{background:rgba(255,255,255,.7);border-radius:8px;text-align:center;padding:6px 4px;font-weight:600;font-size:.8rem}

/* commands */
.cmds{width:100%;border-collapse:collapse;background:var(--paper);border-radius:14px;overflow:hidden;
  box-shadow:0 0 0 1px var(--line)}
.cmds th,.cmds td{text-align:left;padding:13px 18px;border-bottom:1px solid var(--line);vertical-align:top}
.cmds th{background:var(--green);color:#fff;font-weight:700}
.cmds tr:last-child td{border-bottom:0}
code,.inline{font:600 .92em "IBM Plex Mono",monospace;background:#e5efe4;padding:1px 6px;border-radius:5px;color:var(--green)}
.cmds td:first-child{white-space:nowrap;width:1%}

/* sheet mock */
.sheet{background:var(--paper);border-radius:14px;box-shadow:0 0 0 1px var(--line);overflow:auto}
.sheet table{border-collapse:collapse;width:100%;min-width:600px;font-size:var(--s-1)}
.sheet th{background:var(--green);color:#fff;text-align:left;padding:9px 12px;font-weight:700}
.sheet td{padding:8px 12px}
.sheet tbody tr:nth-child(even) td{background:#e8f5e9}
.sheet .num{text-align:right;font-variant-numeric:tabular-nums}
.sheet .id{color:#999;text-align:center;font-size:.8rem}
.sheet th.id{color:#fff}
.tabs{display:flex;gap:2px;background:#eef2ee;padding:6px 10px 0;font-size:.8rem}
.tabs span{padding:6px 14px;border-radius:6px 6px 0 0;color:var(--muted)}
.tabs span:first-child{background:#fff;color:var(--green);font-weight:700}
.sheet-note{display:grid;grid-template-columns:1fr 260px;gap:24px;align-items:start}
.panel{background:var(--paper);border-radius:14px;box-shadow:0 0 0 1px var(--line);font-size:var(--s-1);overflow:hidden}
.panel div{display:flex;justify-content:space-between;padding:9px 14px;border-bottom:1px solid var(--line)}
.panel div:first-child{background:var(--green);color:#fff;font-weight:700}
.panel div:last-child{border:0}
.panel b{font-variant-numeric:tabular-nums}

/* privacy strip */
.trust{display:grid;grid-template-columns:auto 1fr;gap:24px;align-items:center;background:var(--paper);
  border-radius:16px;padding:28px;box-shadow:0 0 0 1px var(--line)}
.trust svg{width:56px;height:56px}
.trust p{margin:0;max-width:70ch}

/* closing CTA */
.closing{margin:80px 0 0;background:var(--green);color:#fff;border-radius:24px;padding:36px 40px;
  display:grid;grid-template-columns:auto 1fr auto;gap:28px;align-items:center}
.closing img{width:96px;height:96px}
.closing h2{margin:0;font-size:var(--s3);font-weight:850;font-stretch:112%;line-height:1.15}
.closing p{margin:6px 0 0;color:#cfe5cf}

footer{color:var(--muted);font-size:var(--s-1);padding:40px 0 48px}
footer .wrap{display:flex;flex-wrap:wrap;gap:8px 22px;justify-content:space-between}
footer nav{display:flex;gap:18px;flex-wrap:wrap}
footer a{color:var(--muted)}

/* documents */
.doc-head{padding-bottom:44px}
.doc-head h1{font-size:clamp(2.2rem,4.5vw,var(--s5));font-weight:900;font-stretch:115%;margin:24px 0 4px;line-height:1.05}
.doc-head p{margin:0;color:#cfe5cf}
.doc{max-width:68ch;padding:40px 0 0}
.doc h2{font-size:var(--s2);font-weight:800;margin:36px 0 8px}
.doc li{margin:6px 0}
.doc .summary{background:var(--paper);border-left:6px solid var(--kaya);border-radius:10px;padding:16px 20px;
  box-shadow:0 0 0 1px var(--line);font-size:var(--s1)}

@media (max-width:860px){
  .hero-grid{grid-template-columns:1fr;gap:0}
  .hero-copy{padding-bottom:20px}
  .stage{height:330px;max-width:460px}
  .uncle{width:290px;bottom:-60px}
  .receipt{width:172px;font-size:11px;padding:12px 12px 16px;top:8px}
  .steps{grid-template-columns:1fr}
  .sheet-note{grid-template-columns:1fr}
  .closing{grid-template-columns:1fr;padding:28px}
  .nav nav a.hide-sm{display:none}
  section.block h2{font-size:var(--s3)}
}
"""

TELEGRAM_ICON = ('<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M21.9 4.3 18.7 19.4c-.2 1.1-.9 '
                 '1.3-1.8.8l-4.9-3.6-2.4 2.3c-.3.3-.5.5-1 .5l.3-5 9.1-8.2c.4-.4-.1-.6-.6-.2L6.2 13 1.4 11.5c-1-.3-1-1 '
                 '.2-1.5L20.5 2.9c.9-.3 1.6.2 1.4 1.4Z"/></svg>')


def _e(s) -> str:
    return html.escape(str(s))


def _head(title: str, description: str) -> str:
    verify = (f'<meta name="google-site-verification" content="{_e(config.GOOGLE_SITE_VERIFICATION)}">'
              if config.GOOGLE_SITE_VERIFICATION else "")
    return f"""<!doctype html><html lang="en-SG"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{_e(title)}</title>
<meta name="description" content="{_e(description)}">
<meta property="og:title" content="{_e(title)}"><meta property="og:description" content="{_e(description)}">
<meta name="theme-color" content="#1b5e20">
<link rel="icon" href="/logo.svg" type="image/svg+xml"><link rel="icon" href="/favicon.png" type="image/png">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="{FONTS}">
{verify}<style>{CSS}</style></head><body><a class="skip" href="#main">Skip to content</a>"""


def _nav() -> str:
    return f"""<div class="nav wrap"><a class="brand" href="/"><img src="/logo.svg" alt="">{APP_NAME}</a>
<nav aria-label="Main"><a class="hide-sm" href="/privacy">Privacy</a><a class="hide-sm" href="/terms">Terms</a>
<a href="{BOT_URL}">Open in Telegram</a></nav></div>"""


def _footer() -> str:
    contact = (f'<a href="mailto:{_e(config.CONTACT_EMAIL)}">{_e(config.CONTACT_EMAIL)}</a>'
               if config.CONTACT_EMAIL else f'<a href="{BOT_URL}">@{BOT_USERNAME}</a>')
    return f"""<footer><div class="wrap"><span>© 2026 {APP_NAME}. Questions? {contact}</span>
<nav aria-label="Footer"><a href="/privacy">Privacy policy</a><a href="/terms">Terms of service</a>
<a href="{BOT_URL}">Telegram bot</a></nav></div></footer></body></html>"""


def _contact_sentence() -> str:
    if config.CONTACT_EMAIL:
        e = _e(config.CONTACT_EMAIL)
        return f'Email <a href="mailto:{e}">{e}</a>, or message <a href="{BOT_URL}">@{BOT_USERNAME}</a>.'
    return f'Message <a href="{BOT_URL}">@{BOT_USERNAME}</a> on Telegram.'


# --------------------------------------------------------------------------- #
def home() -> str:
    c = _e(config.CURRENCY)
    receipt_rows = [("chicken rice", "4.50"), ("kopi-o kosong", "1.40"), ("grab to school", "12.80"),
                    ("laksa", "6.00"), ("shopee haul", "23.90")]
    rows = "".join(f"<tr><td>{_e(i)}</td><td>{a}</td></tr>" for i, a in receipt_rows)
    sheet_rows = [
        ("Sat, 28 Nov 2026  9:30 pm", "shopee haul", "shopping", "23.90", 11),
        ("Sun, 29 Nov 2026  8:03 am", "kopi-o kosong", "food", "1.40", 12),
        ("Sun, 29 Nov 2026  12:15 pm", "grab to school", "transport", "12.80", 13),
        ("Sun, 29 Nov 2026  6:42 pm", "laksa", "food", "6.00", 14),
    ]
    sheet = "".join(
        f'<tr><td>{d}</td><td>{_e(i)}</td><td>{k}</td><td class="num">{c} {a}</td><td class="id">{n}</td></tr>'
        for d, i, k, a, n in sheet_rows)

    return _head(f"{APP_NAME}: track your spending on Telegram",
                 "Text a Telegram bot what you spent. It writes every expense into a Google Sheet in your own Drive.") + f"""
<header class="hero">{_nav()}
<div class="wrap hero-grid">
  <div class="hero-copy">
    <h1>Text Uncle what you spent. He keeps the receipts.</h1>
    <p>{APP_NAME} is a Telegram bot for tracking your spending. Send it a message like
    “4.50 chicken rice” and it writes the expense into a Google Sheet in your own Drive, sorted by month.</p>
    <a class="btn" href="{BOT_URL}">{TELEGRAM_ICON}Open @{BOT_USERNAME}</a>
    <small>Free. Works with any Google account.</small>
  </div>
  <div class="stage" aria-hidden="true">
    <img class="uncle" src="/logo.svg" alt="">
    <div class="receipt">
      <h2>KIASU KASH</h2><p class="c">SUN 29 NOV 2026</p>
      <table>{rows}<tr class="tot"><td>TOTAL {c}</td><td>48.60</td></tr></table>
      <p class="bye">every cent counted</p>
    </div>
  </div>
</div></header>

<main id="main" class="wrap">
<section class="block" aria-labelledby="how">
  <h2 id="how">How it works</h2>
  <p class="lede">Set up once, then log an expense in about five seconds.</p>
  <ol class="steps">
    <li><h3>Connect your Google account</h3>
      <p>Send <span class="inline">/connect</span> and approve. Uncle creates a sheet called {APP_NAME} in your Drive.</p></li>
    <li><h3>Text what you spent</h3>
      <p>Amount and item, in any order. He guesses the category for you.</p>
      <div class="phone"><div class="bub me">4.50 chicken rice</div>
      <div class="bub">📝 <b>Confirm this expense?</b><br>Item: chicken rice<br>Amount: {c} 4.50<br>Category: food</div>
      <div class="kb"><span>✅ Save</span><span>❌ Cancel</span><span>🏷 Category</span><span>✏️ Edit</span></div></div></li>
    <li><h3>Check it, then save</h3>
      <p>Wrong category? Change it before saving. Tap Save and it's in your sheet.</p>
      <div class="phone"><div class="bub">✅ Saved <b>{c} 4.50</b> — chicken rice [food]<br><br><b>Today so far: {c} 48.60</b><br>• shopping: {c} 23.90<br>• transport: {c} 12.80<br>• food: {c} 11.90</div></div></li>
  </ol>
</section>

<section class="block" aria-labelledby="cmds">
  <h2 id="cmds">Things you can ask</h2>
  <p class="lede">Type these in the chat, or tap the menu button beside the message box.</p>
  <table class="cmds">
    <thead><tr><th scope="col">Send</th><th scope="col">What you get</th></tr></thead>
    <tbody>
      <tr><td><code>12.50 lunch</code></td><td>A new expense to check and save. Add a <code>#tag</code> to pick the category yourself, like <code>45 shopee #shopping</code>.</td></tr>
      <tr><td><code>/today</code> <code>/week</code> <code>/month</code></td><td>Your total, with a breakdown by category.</td></tr>
      <tr><td><code>/recent</code></td><td>Your last 10 expenses, each with an ID number.</td></tr>
      <tr><td><code>/undo</code></td><td>Removes the last expense you saved.</td></tr>
      <tr><td><code>/delete 12</code></td><td>Removes expense #12.</td></tr>
      <tr><td><code>/sheet</code></td><td>A link to open your Google Sheet.</td></tr>
      <tr><td><code>/export</code></td><td>Everything as a CSV file.</td></tr>
      <tr><td><code>/recurring</code></td><td>Your subscriptions and bills that repeat. Set one up with <code>/recurring 15.98 netflix monthly on 5th</code> and Uncle reminds you on each due date.</td></tr>
      <tr><td><code>/disconnect</code></td><td>Unlinks your Google account. Your sheet stays in your Drive.</td></tr>
    </tbody>
  </table>
</section>

<section class="block" aria-labelledby="sheet">
  <h2 id="sheet">Your sheet, in your Drive</h2>
  <p class="lede">Each month gets its own tab, with a summary beside it. Edit rows by hand if you like; the bot keeps up.</p>
  <div class="sheet-note">
    <div class="sheet" role="img" aria-label="Example of the Google Sheet the bot creates">
      <table><thead><tr><th>Date</th><th>Item</th><th>Category</th><th class="num">Amount</th><th class="id">#</th></tr></thead>
      <tbody>{sheet}</tbody></table>
      <div class="tabs"><span>Nov 2026</span><span>Oct 2026</span><span>Sep 2026</span></div>
    </div>
    <div class="panel" role="img" aria-label="Example monthly summary">
      <div><span>Nov 2026</span><span></span></div>
      <div><span>Total</span><b>{c} 412.30</b></div>
      <div><span>food</span><b>{c} 198.40</b></div>
      <div><span>transport</span><b>{c} 96.10</b></div>
      <div><span>shopping</span><b>{c} 74.80</b></div>
      <div><span>other</span><b>{c} 43.00</b></div>
    </div>
  </div>
</section>

<section class="block" aria-labelledby="privacy">
  <h2 id="privacy">What Uncle can see</h2>
  <div class="trust">
    <svg viewBox="0 0 24 24" aria-hidden="true"><path fill="#1b5e20" d="M12 2 4 5v6c0 5 3.4 9.5 8 11 4.6-1.5 8-6 8-11V5l-8-3Z"/><path fill="#f2b705" d="m10.6 15.6-3.2-3.2 1.4-1.4 1.8 1.8 4.6-4.6 1.4 1.4z"/></svg>
    <p>Only the one sheet he creates for you. The bot asks Google for the <span class="inline">drive.file</span>
    permission, which can't open any of your other files. Your expenses live in your own Drive, not on our servers.
    Send <span class="inline">/disconnect</span> any time to remove access.
    <a href="/privacy">Read the privacy policy</a>.</p>
  </div>
</section>

<section class="closing" aria-labelledby="start">
  <img src="/logo.svg" alt="">
  <div><h2 id="start">Ready to see where your money goes?</h2><p>It takes about a minute to set up.</p></div>
  <a class="btn" href="{BOT_URL}">{TELEGRAM_ICON}Open @{BOT_USERNAME}</a>
</section>
</main>
""" + _footer()


def _doc(title: str, intro: str, body: str) -> str:
    return _head(f"{title} | {APP_NAME}", f"{title} for {APP_NAME}, the Telegram expense tracker.") + f"""
<header class="hero doc-head">{_nav()}<div class="wrap"><h1>{_e(title)}</h1><p>Last updated {UPDATED}</p></div></header>
<main id="main" class="wrap"><article class="doc"><p class="summary">{intro}</p>{body}</article></main>
""" + _footer()


def privacy() -> str:
    intro = (f"The short version: your expenses are saved in a Google Sheet in your own Drive. {APP_NAME} can only "
             "open that one sheet, keeps no copy of your expenses (apart from recurring payments you set up), "
             "and never sells or shares your data.")
    body = f"""
<p>{APP_NAME} (“we”, “the app”) is a personal expense tracker that you use through the Telegram bot
<a href="{BOT_URL}">@{BOT_USERNAME}</a>. This policy explains what information the app handles and why.</p>

<h2>Information we handle</h2>
<ul>
<li><b>Telegram details.</b> Your Telegram user ID and chat ID, so the bot knows who sent a message and where to reply.
We don't store your name, phone number or message history.</li>
<li><b>Expense messages.</b> When you send something like “12.50 lunch”, the bot reads it to work out the amount, item and category.
It's held briefly (up to 24 hours) while you confirm it, then written to your Google Sheet or discarded.
We don't keep a copy of your expenses.</li>
<li><b>Google account access.</b> When you connect Google, we store an encrypted OAuth refresh token and the ID of the
spreadsheet we created for you, so the bot can keep adding to that sheet.</li>
<li><b>Recurring payments.</b> If you set one up with <span class="inline">/recurring</span>, we store its item name, amount,
category and schedule so the bot can remind you when it's due. You can remove it at any time.</li>
</ul>

<h2>Google user data</h2>
<p>{APP_NAME} requests only the <span class="inline">https://www.googleapis.com/auth/drive.file</span> scope. With it, the app can
create a spreadsheet in your Google Drive and read and write only that spreadsheet. It cannot access any other files in your Drive,
or your email, contacts or any other Google data.</p>
<p>We use this access only to provide the expense tracker: adding expenses, reading them back for summaries like
<span class="inline">/today</span> and <span class="inline">/month</span>, deleting entries when you ask, and exporting a CSV for you.</p>
<p>{APP_NAME}'s use and transfer to any other app of information received from Google APIs will adhere to the
<a href="https://developers.google.com/terms/api-services-user-data-policy">Google API Services User Data Policy</a>,
including the Limited Use requirements. We do not sell your data, use it for advertising, or use it to train AI models.
No person reads it unless you ask us for support or the law requires it.</p>

<h2>Where data is stored</h2>
<ul>
<li><b>Your expenses</b> are stored in your own Google Sheet, which you own and control.</li>
<li><b>Your encrypted Google token, spreadsheet ID, Telegram user ID and any recurring payments</b> are stored in a database run by Upstash.
The app itself runs on Vercel. Both are cloud providers that process data on our behalf.</li>
<li>Messages pass through Telegram, which is covered by <a href="https://telegram.org/privacy">Telegram's privacy policy</a>.</li>
</ul>

<h2>Security</h2>
<p>Google tokens are encrypted before they're stored, and all connections use HTTPS. Requests to the bot are checked
to confirm they genuinely come from Telegram.</p>

<h2>Your choices and deleting your data</h2>
<ul>
<li>Send <span class="inline">/disconnect</span> to revoke Google access and delete your stored token, spreadsheet ID and recurring payments.</li>
<li>You can also remove access from your <a href="https://myaccount.google.com/permissions">Google Account permissions</a>.</li>
<li>Your spreadsheet stays in your Google Drive after you disconnect. You can delete it whenever you like.</li>
</ul>

<h2>Children</h2>
<p>{APP_NAME} is not intended for children under 13.</p>

<h2>Changes</h2>
<p>If this policy changes, we'll update the date at the top of this page.</p>

<h2>Contact</h2>
<p>{_contact_sentence()}</p>
"""
    return _doc("Privacy policy", intro, body)


def terms() -> str:
    intro = (f"{APP_NAME} is a free hobby project, provided as is. Use it lawfully, check your own numbers, "
             "and you can stop any time.")
    body = f"""
<p>By using {APP_NAME} (the Telegram bot <a href="{BOT_URL}">@{BOT_USERNAME}</a> and this website), you agree to these terms.</p>
<h2>The service</h2>
<p>{APP_NAME} records expenses you send to the bot into a Google Sheet in your own Google Drive. It's provided “as is”,
without warranties of any kind, and may change or stop at any time.</p>
<h2>Your responsibilities</h2>
<ul>
<li>Use the bot only for lawful purposes, and don't try to disrupt or misuse it.</li>
<li>Check your own records. Amounts and categories are worked out automatically and can be wrong.
{APP_NAME} isn't financial, tax or accounting advice.</li>
<li>You own your spreadsheet and everything in it.</li>
</ul>
<h2>Liability</h2>
<p>To the extent the law allows, {APP_NAME} isn't liable for any loss from using the service, including lost or incorrect data.</p>
<h2>Stopping</h2>
<p>You can stop any time by sending <span class="inline">/disconnect</span>. We may block access that abuses the service.</p>
<h2>Privacy</h2>
<p>See the <a href="/privacy">privacy policy</a> for how data is handled.</p>
<h2>Contact</h2>
<p>{_contact_sentence()}</p>
"""
    return _doc("Terms of service", intro, body)
