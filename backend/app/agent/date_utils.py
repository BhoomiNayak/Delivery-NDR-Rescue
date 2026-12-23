"""
Date resolution against Asia/Kolkata clock.
Allowed: today to today+3, excluding Sundays.
"""
from __future__ import annotations
from datetime import datetime, date, timedelta

import pytz

IST = pytz.timezone("Asia/Kolkata")
SUNDAY = 6


def now_ist() -> datetime:
    return datetime.now(IST)


def today_ist() -> date:
    return now_ist().date()


def resolve_offset(day_offset: int, reference: datetime | None = None) -> date | None:
    """
    Resolve a day_offset (0–3) to a calendar date in IST.
    Returns None if the result is a Sunday.
    """
    base = (reference or now_ist()).date()
    target = base + timedelta(days=day_offset)
    if target.weekday() == SUNDAY:
        return None
    return target


def is_valid_date(d: date) -> bool:
    base = today_ist()
    return base <= d <= base + timedelta(days=3) and d.weekday() != SUNDAY


def valid_dates() -> list[date]:
    base = today_ist()
    return [
        base + timedelta(days=i)
        for i in range(4)
        if (base + timedelta(days=i)).weekday() != SUNDAY
    ]


def format_date(d: date) -> str:
    return d.strftime("%d %b %Y")


def weekday_name(d: date) -> str:
    return d.strftime("%A")
