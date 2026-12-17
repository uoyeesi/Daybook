"""What counts as a valid event, user name and password.

There is no Flask and no database in this file, so the rules can be tested by
themselves. The calendar page checks the same things before it sends anything,
but only to be helpful: the check here is the one that counts.
"""
from __future__ import annotations

import re
from datetime import date

REPEATS = ("none", "weekly", "monthly", "yearly")
TITLE_MAX = 80
NOTES_MAX = 500
FIRST_YEAR, LAST_YEAR = 2021, 2100      # the years the holiday rules are right for
MAX_EVENTS = 2000                       # per account

# re.ASCII: a digit means 0 to 9 and nothing else. Without it, digits from
# other scripts would pass here and then not be understood by the page.
_ID = re.compile(r"[A-Za-z0-9_-]{1,40}")
_TIME = re.compile(r"([01]\d|2[0-3]):[0-5]\d", re.ASCII)
_DATE = re.compile(r"(\d{4})-(\d{2})-(\d{2})", re.ASCII)

USERNAME_MIN, USERNAME_MAX = 3, 30
PASSWORD_MIN, PASSWORD_MAX = 10, 200
_USERNAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")


def parse_date(text: object) -> date | None:
    """Reads "YYYY-MM-DD". Anything that is not a real date gives None."""
    match = _DATE.fullmatch(text) if isinstance(text, str) else None
    if not match:
        return None
    try:
        return date(int(match[1]), int(match[2]), int(match[3]))
    except ValueError:
        return None


def is_event_id(text: object) -> bool:
    return isinstance(text, str) and _ID.fullmatch(text) is not None


def check_event(raw: object) -> tuple[dict | None, dict[str, str]]:
    """Checks an event sent by a page or read from a backup file.

    Returns (event, {}) when it is fine, and (None, {field: message}) when it
    is not. Text is trimmed; nothing is silently cut short or guessed at.
    """
    if not isinstance(raw, dict):
        return None, {"event": "Send the event as a set of named fields."}

    problems: dict[str, str] = {}

    title = raw.get("title")
    title = title.strip() if isinstance(title, str) else ""
    if not title:
        problems["title"] = "Give the event a name."
    elif len(title) > TITLE_MAX:
        problems["title"] = f"Keep the name to {TITLE_MAX} characters or fewer."

    day = parse_date(raw.get("date"))
    if day is None:
        problems["date"] = "Choose a date."
    elif not FIRST_YEAR <= day.year <= LAST_YEAR:
        problems["date"] = f"Choose a date between {FIRST_YEAR} and {LAST_YEAR}."

    time = raw.get("time", "")
    time = "" if time is None else time
    if not isinstance(time, str) or (time and not _TIME.fullmatch(time)):
        problems["time"] = "Enter a time like 09:30, or leave it empty."

    repeat = raw.get("repeat", "none")
    if repeat not in REPEATS:
        problems["repeat"] = "Choose how often it repeats."

    notes = raw.get("notes", "")
    notes = "" if notes is None else notes
    if not isinstance(notes, str):
        problems["notes"] = "Write the notes as plain text."
    elif len(notes.strip()) > NOTES_MAX:
        problems["notes"] = f"Keep the notes to {NOTES_MAX} characters or fewer."

    if problems:
        return None, problems
    return {"title": title, "date": day.isoformat(), "time": time, "repeat": repeat, "notes": notes.strip()}, {}


def check_username(name: object) -> str | None:
    """Returns what is wrong with a user name, or None when it is fine."""
    if not isinstance(name, str) or not USERNAME_MIN <= len(name) <= USERNAME_MAX:
        return f"Choose a name of {USERNAME_MIN} to {USERNAME_MAX} characters."
    if not _USERNAME.fullmatch(name):
        return "Use only letters, numbers, dots, dashes and underscores, starting with a letter or number."
    return None


def check_password(password: object, username: str = "") -> str | None:
    """Returns what is wrong with a password, or None when it is fine.

    Length is the only rule. Rules about symbols and capitals make passwords
    harder to remember without making them harder to guess.
    """
    if not isinstance(password, str) or len(password) < PASSWORD_MIN:
        return f"Use at least {PASSWORD_MIN} characters."
    if len(password) > PASSWORD_MAX:
        return f"Keep the password to {PASSWORD_MAX} characters or fewer."
    if username and password.lower() == username.lower():
        return "Choose a password that is different from your name."
    return None
