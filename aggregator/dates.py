"""Operacje na datach i strefie czasowej Warszawy."""

from __future__ import annotations

import re
from datetime import date, datetime, time, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo

from dateutil import parser as date_parser

WARSAW_TZ = ZoneInfo("Europe/Warsaw")
WARSAW_OFFSET = timezone(timedelta(hours=1))  # tylko do awaryjnych dat bez strefy


def now_warsaw() -> datetime:
    return datetime.now(WARSAW_TZ)


def today_warsaw() -> date:
    return now_warsaw().date()


def parse_datetime(value: Any, *, default_tz: ZoneInfo = WARSAW_TZ) -> datetime | None:
    """Parsuje datęISO, timestamp (s/ms) lub tekst daty. Zwraca czas w Warszawie."""
    if value is None or value == "":
        return None
    try:
        if isinstance(value, datetime):
            dt = value
        elif isinstance(value, date):
            dt = datetime.combine(value, time(0, 0), tzinfo=default_tz)
        elif isinstance(value, (int, float)):
            number = float(value)
            if number > 10_000_000_000:  # milisekundy
                number /= 1000.0
            dt = datetime.fromtimestamp(number, tz=timezone.utc)
        else:
            text = str(value).strip()
            if not text:
                return None
            if re.fullmatch(r"\d{10,13}", text):
                number = float(text)
                if number > 10_000_000_000:
                    number /= 1000.0
                dt = datetime.fromtimestamp(number, tz=timezone.utc)
            else:
                dt = date_parser.parse(text)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=default_tz)
        return dt.astimezone(WARSAW_TZ)
    except (ValueError, TypeError, OverflowError, date_parser.ParserError):
        return None


def to_iso(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    return dt.astimezone(WARSAW_TZ).isoformat(timespec="seconds")


def date_key(dt: datetime | date) -> str:
    if isinstance(dt, datetime):
        return dt.astimezone(WARSAW_TZ).date().isoformat()
    return dt.isoformat()


def add_days_key(key: str, days: int) -> str:
    base = date.fromisoformat(key)
    return (base + timedelta(days=days)).isoformat()


def time_text(dt: datetime, all_day: bool = False) -> str:
    if all_day:
        return "cały dzień"
    local = dt.astimezone(WARSAW_TZ)
    return local.strftime("%H:%M")
