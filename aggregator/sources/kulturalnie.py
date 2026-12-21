"""Źródło: kulturalnie.waw.pl — bezpłatne wydarzenia kulturalne w Warszawie.

Listing `/wydarzenia/bezplatne/` zawiera JSON-LD ItemList z obiektami Event /
ExhibitionEvent. Sprawdzamy cenę (offers.price == 0) i datę rozpoczęcia.
"""

from __future__ import annotations

import json
from typing import Any

from bs4 import BeautifulSoup

from ..events import make_event
from ..http import get
from .base import FetchResult

LISTING_URL = "https://kulturalnie.waw.pl/wydarzenia/bezplatne/"


def _find_item_list(soup: BeautifulSoup) -> list[dict[str, Any]]:
    for script in soup.find_all("script", type="application/ld+json"):
        raw = script.string or script.get_text() or ""
        if not raw.strip():
            continue
        try:
            data = json.loads(raw)
        except ValueError:
            continue
        if isinstance(data, dict) and data.get("@type") == "ItemList":
            items = data.get("itemListElement")
            if isinstance(items, list):
                result = []
                for element in items:
                    item = element.get("item") if isinstance(element, dict) else None
                    if isinstance(item, dict):
                        result.append(item)
                return result
    return []


def _is_free(item: dict[str, Any]) -> bool:
    offers = item.get("offers")
    if isinstance(offers, list):
        offers = next((offer for offer in offers if isinstance(offer, dict)), None)
    if isinstance(offers, dict):
        price = offers.get("price")
        try:
            return price is not None and float(price) == 0.0
        except (TypeError, ValueError):
            return False
    return item.get("isAccessibleForFree") is True or offers is None


def _location_parts(location: Any) -> tuple[str, str, str]:
    if isinstance(location, list):
        location = next((item for item in location if isinstance(item, dict)), {})
    if not isinstance(location, dict):
        return "", "", ""
    name = str(location.get("name") or "").strip()
    address = location.get("address")
    street = locality = ""
    if isinstance(address, dict):
        street = str(address.get("streetAddress") or "").strip()
        locality = str(address.get("addressLocality") or "").strip()
    elif isinstance(address, str):
        street = address
    return name, street, locality


def fetch(session, previous_events: list[dict[str, Any]] | None = None) -> FetchResult:
    try:
        response = get(session, LISTING_URL, timeout=30)
        if response.status_code != 200:
            return FetchResult(events=[], ok=False, note=f"Kulturalnie zwróciło HTTP {response.status_code}")
    except OSError as exc:
        return FetchResult(events=[], ok=False, note=f"Błąd sieci: {type(exc).__name__}")

    items = _find_item_list(BeautifulSoup(response.text, "lxml"))
    if not items:
        return FetchResult(events=[], ok=False, note="Nie znaleziono JSON-LD ItemList na liście bezpłatnych wydarzeń")

    events: list[dict[str, Any]] = []
    for item in items:
        if item.get("@type") not in {"Event", "ExhibitionEvent"}:
            continue
        if not _is_free(item):
            continue
        name = str(item.get("name") or "").strip()
        url = str(item.get("url") or "").strip()
        start = item.get("startDate")
        if not name or not url or not start:
            continue

        venue, street, locality = _location_parts(item.get("location"))
        mode = str(item.get("eventAttendanceMode") or "").lower()
        is_online = "onlineeventattendancemode" in mode
        fmt = "online" if is_online else "stacjonarne"

        made = make_event(
            source="kulturalnie",
            title=name,
            url=url,
            start=start,
            end=item.get("endDate"),
            venue="" if is_online else venue,
            address="" if is_online else street,
            city="Warszawa" if is_online else (locality or "Warszawa"),
            fmt=fmt,
            description=str(item.get("description") or ""),
            organizer="",
            price_note="Wstęp wolny",
            topics=["Kultura", "Warszawa"],
            forced_audiences=["warsaw"],
            extra="kultura wydarzenie warszawa",
            source_id=url,
            default_city="Warszawa",
        )
        if made:
            events.append(made)

    return FetchResult(events=events, ok=True, note="")
