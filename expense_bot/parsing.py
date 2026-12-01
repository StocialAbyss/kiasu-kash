"""Turn a message like '12.50 chicken rice' into (amount, category, item)."""

import re

CATEGORY_KEYWORDS = {
    "food": [
        "lunch", "dinner", "breakfast", "brunch", "supper", "food", "rice",
        "noodle", "mala", "hawker", "kopi", "coffee", "tea", "bubble", "boba",
        "mcd", "kfc", "grabfood", "foodpanda", "deliveroo", "snack", "drink",
        "restaurant", "cafe", "bbq", "groceries", "grocery", "ntuc", "fairprice",
        "sheng siong", "cold storage", "giant", "laksa", "prata", "nasi",
        "lemak", "chicken", "duck", "pork", "fish", "soup", "ramen", "sushi",
        "pizza", "burger", "bread", "cake", "dessert", "fruit", "milo", "teh",
        "zi char", "zichar", "economic rice", "cai png", "yong tau foo", "dim sum",
        "hotpot", "steamboat", "kaya", "toast", "bubble tea", "starbucks",
    ],
    "transport": [
        "grab", "gojek", "taxi", "cab", "tada", "mrt", "bus", "ezlink",
        "ez-link", "simplygo", "transport", "petrol", "parking", "train",
    ],
    "shopping": [
        "shopee", "lazada", "amazon", "taobao", "uniqlo", "clothes", "shoes",
        "shopping", "ikea", "daiso",
    ],
    "entertainment": [
        "movie", "cinema", "netflix", "spotify", "game", "steam", "concert",
        "karaoke", "ktv", "bar", "drinks",
    ],
    "bills": [
        "phone", "mobile", "singtel", "starhub", "m1", "circles", "internet",
        "wifi", "electricity", "rent", "bill", "subscription", "insurance",
        "utilities", "water", "aircon", "conservancy",
    ],
    "beauty": [
        "haircut", "hair", "salon", "barber", "nails", "nail", "manicure",
        "pedicure", "facial", "skincare", "makeup", "cosmetics", "sephora",
        "sasa", "lipstick", "perfume", "spa", "massage", "lash", "lashes",
        "brows", "waxing", "beauty",
    ],
    "health": [
        "gym", "clinic", "doctor", "pharmacy", "guardian", "watsons",
        "medicine", "dental", "physio",
    ],
    "education": ["book", "books", "course", "textbook", "printing", "stationery"],
}

AMOUNT_RE = re.compile(r"(?<![\w.])\$?(\d+(?:\.\d{1,2})?)(?![\w.])")
TAG_RE = re.compile(r"#(\w+)")


def guess_category(item: str) -> str:
    lower = item.lower()
    words = set(re.findall(r"[a-z0-9\-]+", lower))
    for cat, keywords in CATEGORY_KEYWORDS.items():
        for kw in keywords:
            if (" " in kw and kw in lower) or kw in words:
                return cat
    return "other"


def parse_expense(text: str):
    """Return (amount, category, item) or None if no amount is found."""
    text = text.strip()
    matches = list(AMOUNT_RE.finditer(text))
    if not matches:
        return None
    # Prefer an amount at the start or end ("12.50 lunch", "iphone 15 case 25")
    first, last = matches[0], matches[-1]
    if last.end() == len(text):
        m = last
    elif first.start() == 0:
        m = first
    else:
        m = last
    amount = float(m.group(1))
    if amount <= 0:
        return None

    rest = (text[: m.start()] + " " + text[m.end():]).strip()
    tag = TAG_RE.search(rest)
    if tag:
        category = tag.group(1).lower()
        rest = TAG_RE.sub("", rest)
    else:
        category = guess_category(rest)

    item = " ".join(rest.split()) or "-"
    return amount, category, item
