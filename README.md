<p align="center">
  <img src="assets/logo.png" alt="Kiasu Kash uncle mascot" width="160">
</p>

<h1 align="center">Kiasu Kash</h1>

<p align="center">
  <b>Text Uncle what you spent. He keeps the receipts.</b><br>
  A Telegram bot that writes your expenses into a Google Sheet in your own Drive.
</p>

<p align="center">
  <a href="https://t.me/kiasu_kash_bot"><b>Open @kiasu_kash_bot on Telegram</b></a> ·
  <a href="https://kiasukash.vercel.app">Website</a> ·
  <a href="https://kiasukash.vercel.app/privacy">Privacy</a>
</p>

---

## Get started

1. **Open the bot.** Go to [t.me/kiasu_kash_bot](https://t.me/kiasu_kash_bot) and tap **Start**.
2. **Connect Google.** Send `/connect`, tap **Connect Google Sheets** and approve. Uncle creates a sheet called *Kiasu Kash* in your Google Drive.
3. **Send an expense.** Type the amount and what it was for, in any order:
   ```
   4.50 chicken rice
   grab 12.80
   45 shopee #shopping
   ```
4. **Check it, then tap ✅ Save.** Nothing goes into your sheet until you save.

```
You:    4.50 chicken rice

Uncle:  📝 Confirm this expense?
        Item: chicken rice
        Amount: SGD 4.50
        Category: food
        [✅ Save] [❌ Cancel]
        [🏷 Category] [✏️ Edit item/amount]

        (tap Save)

Uncle:  ✅ Saved SGD 4.50 — chicken rice [food] (#14)

        Today so far: SGD 48.60
        • shopping: SGD 23.90
        • transport: SGD 12.80
        • food: SGD 11.90
```

## Fixing an expense before you save

| Button | What it does |
|---|---|
| **🏷 Category** | Shows a list of categories. Tap one to switch. |
| **✏️ Edit item/amount** | Send a corrected message, e.g. `5.00 chicken rice set`. The category you picked is kept, unless you add a new `#tag`. |
| **❌ Cancel** | Throws the expense away. |

Unsaved expenses expire after 24 hours.

## Commands

| Send | What you get |
|---|---|
| `12.50 lunch` | A new expense to check and save |
| `12.50 lunch #food` | Same, with the category set by you |
| `/today` `/week` `/month` | Your total, broken down by category |
| `/recent` | Your last 10 expenses, with ID numbers |
| `/undo` | Removes the last expense you saved |
| `/delete 12` | Removes expense #12 |
| `/sheet` | Opens your Google Sheet |
| `/export` | Everything as a CSV file |
| `/recurring` | Your subscriptions and bills that repeat, with buttons to remove them |
| `/recurring 15.98 netflix monthly on 5th` | Sets up a new recurring payment |
| `/connect` | Links your Google account (or reconnects it) |
| `/disconnect` | Unlinks Google. Your sheet stays in your Drive. |
| `/help` | Shows the list of commands |

## Recurring payments

For subscriptions and bills, tell Uncle once and he'll remind you each time it's due.

```
/recurring 15.98 netflix monthly on 5th
/recurring 40 gym every monday
/recurring 120 insurance yearly on 15 mar
/recurring 1500 rent monthly on 1st
```

- **How often:** `weekly`, `monthly` or `yearly`. You can also change it with the **🔁 How often** button before saving. If you don't say, it's monthly.
- **Which day:** `on 5th`, `every monday`, `on 15 mar`. If you don't say, it's today's date. Days after the 28th fall on the last day of shorter months.
- **On the due date** (around 9am), Uncle sends the payment as a normal expense to check. Tap **✅ Save** to log it, or **✏️ Edit** first if the bill amount changed. Reminders wait up to 7 days for you to save them.
- If it's due today when you set it up, you get the first reminder straight away.
- Send `/recurring` to see them all and remove any you no longer pay for.

## Categories

Uncle guesses the category from what you type. To choose it yourself, add a `#tag`.

| Category | Words he recognises (examples) |
|---|---|
| food | lunch, dinner, kopi, teh, laksa, prata, chicken rice, cai png, bubble tea, fairprice |
| transport | grab, gojek, taxi, mrt, bus, ez-link, parking |
| shopping | shopee, lazada, uniqlo, ikea, daiso |
| entertainment | movie, netflix, spotify, concert, ktv |
| bills | phone, singtel, wifi, rent, insurance, utilities |
| beauty | haircut, salon, barber, nails, facial, skincare, makeup, sephora, spa, massage |
| health | gym, clinic, doctor, pharmacy, dental |
| education | book, course, textbook, printing |
| other | anything else |

Any `#tag` works, even one that isn't on this list, like `#gifts`.

## Your sheet

- **One tab per month**, newest first (e.g. *Nov 2026*).
- **Columns:** Date, Item, Category, Amount, and a small ID number (#).
- **A summary panel** beside each month shows the total and how much went on each category.
- **You can edit the sheet directly.** Change a category with the dropdown, fix an amount, or delete a row. `/today`, `/week` and `/month` read whatever is in the sheet.

## Privacy

- Uncle can only open **the one sheet he creates for you**. The bot uses Google's `drive.file` permission, which can't see any of your other files.
- Your expenses live **in your own Google Drive**. The bot doesn't keep a copy. The only spending details it stores are the recurring payments you set up, so it knows when to remind you.
- Send `/disconnect` at any time to remove access. Your sheet stays yours.

Read the full [privacy policy](https://kiasukash.vercel.app/privacy).

## FAQ

**Google says "Google hasn't verified this app."**
That's expected for a small hobby app. Tap **Advanced** or **Continue** to carry on. The bot only asks for access to the sheet it creates.

**The bot asks me to reconnect.**
Your Google access expired or was removed, or the sheet was deleted. Send `/connect`. If your sheet still exists, Uncle picks it up again.

**Can I use a different currency?**
Amounts are shown in SGD on the shared bot. If you run your own copy, you can change it.

**The first reply is a bit slow.**
The bot sleeps when no one's using it, so the first message after a quiet spell can take a few seconds.

---

<sub>Want to run your own copy? See [docs/SELF_HOSTING.md](docs/SELF_HOSTING.md).</sub>
