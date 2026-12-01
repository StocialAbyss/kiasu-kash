"""Recurring payments: parse '15.98 netflix monthly on 5th' and work out due dates.

A rule is a dict:
    {"freq": "weekly" | "monthly" | "yearly",
     "wday": 0-6 (Mon=0), "mday": 1-31, "ymonth": 1-12, "yday": 1-31}
All four day fields are always present, so switching frequency keeps a sensible day.
"""

import calendar
import re
from datetime import date, timedelta

from .parsing import parse_expense

FREQS = ("weekly", "monthly", "yearly")
WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]

_FREQ_RE = re.compile(
    r"\b(?:(weekly|every\s+week)|(monthly|every\s+month)|(yearly|annually|annual|every\s+year))\b", re.I)
_WEEKDAY_RE = re.compile(
    r"\b(?:on\s+|every\s+)?(mon|tue|tues|wed|thu|thur|thurs|fri|sat|sun)(?:day|nesday|sday|urday)?s?\b", re.I)
_MONTH_NAMES = r"(jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*"
_YEAR_DATE_RE = re.compile(
    rf"\b(?:on\s+)?(?:the\s+)?(\d{{1,2}})(?:st|nd|rd|th)?\s+{_MONTH_NAMES}\b", re.I)
_ORDINAL_RE = re.compile(r"\b(?:on\s+)?(?:the\s+)?(\d{1,2})(?:st|nd|rd|th)\b", re.I)
_ON_DAY_RE = re.compile(r"\bon\s+(?:the\s+)?(\d{1,2})\b(?!\.)", re.I)


def default_rule(freq: str, today: date) -> dict:
    return {"freq": freq, "wday": today.weekday(), "mday": today.day,
            "ymonth": today.month, "yday": today.day}


def parse_recurring(text: str, today: date):
    """Return (amount, category, item, rule) or None if there's no amount."""
    rest = text
    freq = None
    m = _FREQ_RE.search(rest)
    if m:
        freq = FREQS[[i for i, g in enumerate(m.groups()) if g][0]]
        rest = rest[: m.start()] + " " + rest[m.end():]

    rule = default_rule(freq or "monthly", today)

    if m := _YEAR_DATE_RE.search(rest):
        day, mon = int(m.group(1)), MONTHS.index(m.group(2).lower()[:3]) + 1
        if 1 <= day <= 31:
            rule.update(ymonth=mon, yday=day, mday=day)
            freq = freq or "yearly"
            rest = rest[: m.start()] + " " + rest[m.end():]
    elif m := _WEEKDAY_RE.search(rest):
        rule["wday"] = [w[:3] for w in WEEKDAYS].index(m.group(1).lower()[:3])
        freq = freq or "weekly"
        rest = rest[: m.start()] + " " + rest[m.end():]
    elif m := (_ORDINAL_RE.search(rest) or _ON_DAY_RE.search(rest)):
        day = int(m.group(1))
        if 1 <= day <= 31:
            rule.update(mday=day, yday=day)
            rest = rest[: m.start()] + " " + rest[m.end():]

    rule["freq"] = freq or "monthly"
    parsed = parse_expense(" ".join(rest.split()))
    if not parsed:
        return None
    amount, category, item = parsed
    return amount, category, item, rule


def _clamp(year: int, month: int, day: int) -> date:
    return date(year, month, min(day, calendar.monthrange(year, month)[1]))


def next_due(rule: dict, on_or_after: date) -> date:
    """First date on or after `on_or_after` that matches the rule."""
    d = on_or_after
    if rule["freq"] == "weekly":
        return d + timedelta(days=(rule["wday"] - d.weekday()) % 7)
    if rule["freq"] == "monthly":
        cand = _clamp(d.year, d.month, rule["mday"])
        if cand >= d:
            return cand
        y, m = (d.year + 1, 1) if d.month == 12 else (d.year, d.month + 1)
        return _clamp(y, m, rule["mday"])
    cand = _clamp(d.year, rule["ymonth"], rule["yday"])
    return cand if cand >= d else _clamp(d.year + 1, rule["ymonth"], rule["yday"])


def after(rule: dict, due: date) -> date:
    """The occurrence after `due`."""
    return next_due(rule, due + timedelta(days=1))


def _ordinal(n: int) -> str:
    suffix = "th" if 11 <= n % 100 <= 13 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix}"


def describe(rule: dict) -> str:
    if rule["freq"] == "weekly":
        return f"every {WEEKDAYS[rule['wday']].capitalize()}"
    if rule["freq"] == "monthly":
        last = " (or the last day of shorter months)" if rule["mday"] > 28 else ""
        return f"every month on the {_ordinal(rule['mday'])}{last}"
    return f"every year on {rule['yday']} {calendar.month_abbr[rule['ymonth']]}"
