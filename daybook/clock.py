"""The time, in one place, so tests can set it."""
from __future__ import annotations

from datetime import datetime, timezone


def now() -> datetime:
    return datetime.now(timezone.utc)


def stamp() -> str:
    """The moment as text, for the database: 2026-12-16T02:30:00+00:00."""
    return now().isoformat(timespec="seconds")


def seconds() -> int:
    return int(now().timestamp())
