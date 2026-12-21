"""Model wydarzenia, walidacja i deduplikacja."""

from __future__ import annotations

import hashlib
import re
from datetime import date, datetime
from typing import Any, Iterable

from .dates import WARSAW_TZ, date_key, parse_datetime, time_text, to_iso
from .normalize import (
    AUDIENCE_ORDER,
    classify_audiences,
    clean_title,
    excluded_city,
    fold,
    limit_text,
    normalize_city,
    resolve_format,
)

SOURCE_LABELS = {
    "luma": "Luma",
    "meetup": "Meetup",
    "crossweb": "Crossweb",
    "waw4free": "Waw4free",
    "ngo": "NGO.pl",
    "smolna": "Smolna",
    "kulturalnie": "Kulturalnie Waw",
    "evenea": "Evenea",
    "eventbrite": "Eventbrite",
    "other": "Inne",
}

# Kolejność źródeł przy deduplikacji (im wcześniej, tym ważniejsze).
SOURCE_PRIORITY = [
    "luma", "meetup", "crossweb", "waw4free", "ngo", "smolna", "kulturalnie",
    "evenea", "eventbrite", "other",
]


def _stable_id(source: str, key: str) -> str:
    digest = hashlib.sha1(f"{source}:{key}".encode("utf-8")).hexdigest()[:10]
    return f"{source}-{digest}"


def make_event(
    *,
    source: str,
    title: str,
    url: str,
    start: Any,
    end: Any = None,
    all_day: bool = False,
    venue: str = "",
    address: str = "",
    city: str = "",
    fmt: str | None = None,
    description: str = "",
    organizer: str = "",
    price_note: str = "Wstęp wolny",
    topics: Iterable[str] = (),
    forced_audiences: Iterable[str] = (),
    source_audience_hint: str | None = None,
    categories: str = "",
    extra: str = "",
    default_city: str = "Warszawa",
    allow_default_city: bool = True,
    source_id: str | None = None,
    language: str | None = None,
) -> dict[str, Any] | None:
    """Buduje znormalizowane wydarzenie lub zwraca None, jeśli nie spełnia reguł.

    Funkcja nie sprawdza bezpłatności — robi to źródło (każde według własnych zasad).
    """
    clean = clean_title(title)
    link = (url or "").strip()
    if not clean or not link.startswith(("http://", "https://")):
        return None

    start_dt = parse_datetime(start)
    if start_dt is None:
        return None

    if all_day:
        start_dt = start_dt.replace(hour=0, minute=0, second=0, microsecond=0)
        end_dt = None
    else:
        end_dt = parse_datetime(end) if end else None
        if end_dt is not None and end_dt <= start_dt:
            end_dt = None

    raw_city = (city or "").strip()
    raw_venue = (venue or "").strip()
    raw_address = (address or "").strip()

    if excluded_city(raw_city, raw_venue, raw_address):
        return None

    city_norm = normalize_city(raw_city, raw_venue, raw_address)
    if city_norm is None:
        if allow_default_city and default_city:
            city_norm = default_city
        else:
            return None

    clean_description = limit_text(description, 420)
    clean_venue = limit_text(raw_venue, 140)
    clean_address = limit_text(raw_address, 180)
    clean_organizer = limit_text(organizer, 100)

    clean_format = resolve_format(fmt, clean, clean_description, categories, extra)
    if clean_format == "online" and not clean_venue:
        clean_venue = ""

    topic_list: list[str] = []
    for topic in topics:
        topic_clean = str(topic).strip()
        if topic_clean and topic_clean not in topic_list:
            topic_list.append(topic_clean)

    audiences = classify_audiences(
        title=clean,
        description=clean_description,
        topics=" ".join(topic_list),
        extra=" ".join([categories or "", extra or "", clean_venue, clean_address]),
        source=source,
        forced=forced_audiences,
        source_audience_hint=source_audience_hint,
    )
    if not audiences:
        return None

    key = source_id or link
    event_date = date_key(start_dt)

    return {
        "id": _stable_id(source, key),
        "title": clean,
        "url": link,
        "source": source,
        "source_label": SOURCE_LABELS.get(source, source.title()),
        "start": to_iso(start_dt),
        "end": to_iso(end_dt) if end_dt else None,
        "date": event_date,
        "all_day": bool(all_day),
        "time_text": time_text(start_dt, all_day),
        "venue": clean_venue,
        "address": clean_address,
        "city": city_norm,
        "format": clean_format,
        "is_free": True,
        "price_note": limit_text(price_note, 80) or "Wstęp wolny",
        "description": clean_description,
        "organizer": clean_organizer,
        "audiences": audiences,
        "topics": topic_list,
        "language": language,
    }


def _dedupe_title(title: str) -> str:
    text = fold(title)
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def dedupe_events(events: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """Łączy duplikaty tego samego wydarzenia z różnych źródeł.

    Klucz: znormalizowany tytuł + data. Zostaje wydarzenie z ważniejszego źródła,
    a odbiorcy i informacje uzupełniające są scalane.
    """
    priority = {name: index for index, name in enumerate(SOURCE_PRIORITY)}
    ordered = sorted(
        events,
        key=lambda e: (
            priority.get(e.get("source", "other"), 99),
            e.get("start", ""),
            e.get("title", ""),
        ),
    )

    merged: dict[tuple[str, str], dict[str, Any]] = {}
    for event in ordered:
        key = (_dedupe_title(event["title"]), event["date"])
        if not key[0]:
            key = (event["id"], event["date"])
        existing = merged.get(key)
        if existing is None:
            copy = dict(event)
            copy["audiences"] = [a for a in AUDIENCE_ORDER if a in copy.get("audiences", [])]
            copy["also_at"] = []
            merged[key] = copy
            continue

        audiences = set(existing.get("audiences", [])) | set(event.get("audiences", []))
        existing["audiences"] = [a for a in AUDIENCE_ORDER if a in audiences]

        if event.get("url") and event["url"] != existing.get("url"):
            also = existing.setdefault("also_at", [])
            entry = {
                "source": event.get("source"),
                "source_label": event.get("source_label"),
                "url": event["url"],
            }
            if all(item.get("url") != entry["url"] for item in also):
                also.append(entry)

        # Uzupełnij brakujące informacje, nie nadpisując danych z ważniejszego źródła.
        for field in ("description", "organizer", "venue", "address", "end"):
            if not existing.get(field) and event.get(field):
                existing[field] = event[field]
        if existing.get("format") == "stacjonarne" and event.get("format") in {"online", "hybrydowe"}:
            existing["format"] = event["format"]
        if existing.get("time_text") in {"", "cały dzień"} and event.get("time_text") and not event.get("all_day"):
            existing["time_text"] = event["time_text"]
            existing["all_day"] = False
            existing["start"] = event["start"]
            existing["end"] = event.get("end")

    result = list(merged.values())
    result.sort(key=lambda e: (e["date"], e["start"], e["title"]))
    return result


def sort_events(events: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    return sorted(events, key=lambda e: (e.get("date", ""), e.get("start", ""), e.get("title", "")))


def drop_past_events(events: Iterable[dict[str, Any]], today: date | None = None) -> list[dict[str, Any]]:
    today_key = (today or date.today()).isoformat()
    return [event for event in events if event.get("date", "") >= today_key]
