"""Źródło: Crossweb (crossweb.pl).

Publiczna strona `/wydarzenia/warszawa/` zawiera wszystkie nadchodzące
(wydarzenia z Warszawy i okolic) oraz część minionych. Filtrujemy po kolumnie
„Koszt” = Bezpłatny, a dokładne dane (data ISO, opis, miejsce, format) bierzemy
ze strony wydarzenia (JSON-LD schema.org/Event).
"""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any

from bs4 import BeautifulSoup

from ..events import make_event
from ..http import get
from ..normalize import fold
from .base import FetchResult

LISTING_URL = "https://crossweb.pl/wydarzenia/warszawa/"
BASE = "https://crossweb.pl"


def _split_list(value: str) -> list[str]:
    return [part.strip() for part in value.split(",") if part.strip()]


def _parse_listing(html: str) -> list[dict[str, Any]]:
    soup = BeautifulSoup(html, "lxml")
    cards: list[dict[str, Any]] = []

    for row in soup.select(".tab-row"):
        link = row.find("a", href=True)
        if not link or not link["href"].startswith("/wydarzenia/"):
            continue

        cells = row.select(".colTab")
        if len(cells) < 4:
            continue

        title_cell = row.select_one(".colTab.title")
        if title_cell is None:
            continue
        topics_el = title_cell.select_one(".topics")
        categories: list[str] = []
        topics: list[str] = []
        if topics_el is not None:
            spans = [span.get_text(" ", strip=True) for span in topics_el.select("span.fl")]
            if spans:
                categories = _split_list(spans[0])
                for extra in spans[1:]:
                    topics.extend(_split_list(extra))
            topics_el.extract()
        name = title_cell.get_text(" ", strip=True)
        if not name:
            continue

        city = cells[-3].get_text(" ", strip=True) if len(cells) >= 3 else ""
        event_type = cells[-2].get_text(" ", strip=True) if len(cells) >= 2 else ""
        cost = cells[-1].get_text(" ", strip=True)

        cost_folded = fold(cost)
        is_free = any(token in cost_folded for token in ("bezplatn", "darmow", "free", "wolny wstep"))
        if not is_free:
            continue

        cards.append({
            "href": link["href"],
            "name": name,
            "categories": categories,
            "topics": topics,
            "city": city.removesuffix("Online").strip(),
            "listing_online": "online" in city.lower(),
            "event_type": event_type,
            "cost": cost,
        })
    return cards


def _find_ld_event(soup: BeautifulSoup) -> dict[str, Any] | None:
    for script in soup.find_all("script", type="application/ld+json"):
        raw = script.string or script.get_text() or ""
        if not raw.strip():
            continue
        try:
            data = json.loads(raw)
        except ValueError:
            continue
        candidates: list[Any] = []
        if isinstance(data, dict):
            if data.get("@type") == "Event":
                return data
            if isinstance(data.get("@graph"), list):
                candidates.extend(data["@graph"])
        elif isinstance(data, list):
            candidates.extend(data)
        for item in candidates:
            if isinstance(item, dict) and item.get("@type") == "Event":
                return item
    return None


def _fetch_detail(session, href: str) -> dict[str, Any] | None:
    url = BASE + href
    try:
        response = get(session, url, timeout=25)
        if response.status_code != 200:
            return None
        soup = BeautifulSoup(response.text, "lxml")
        ld = _find_ld_event(soup)
        if not ld or not ld.get("startDate"):
            return None
        return {"url": url, "ld": ld}
    except OSError:
        return None


def _location_fields(location: Any) -> tuple[str, str, str]:
    if isinstance(location, list):
        location = next((item for item in location if isinstance(item, dict)), {})
    if not isinstance(location, dict):
        return "", "", ""
    name = str(location.get("name") or "").strip()
    address = location.get("address")
    if isinstance(address, dict):
        street = str(address.get("streetAddress") or "").strip()
        locality = str(address.get("addressLocality") or "").strip()
        region = str(address.get("addressRegion") or "").strip()
        full = ", ".join(part for part in (street, locality, region) if part)
    else:
        full = str(address or "").strip()
        locality = ""
    if not locality and full:
        for part in reversed([p.strip() for p in full.split(",") if p.strip()]):
            if "warszaw" in fold(part):
                locality = part
                break
    return name, full, locality


def fetch(session, previous_events: list[dict[str, Any]] | None = None) -> FetchResult:
    try:
        response = get(session, LISTING_URL, timeout=30)
        if response.status_code != 200:
            return FetchResult(events=[], ok=False, note=f"Listing Crossweb zwrócił HTTP {response.status_code}")
        html = response.text
    except OSError as exc:
        return FetchResult(events=[], ok=False, note=f"Błąd sieci: {type(exc).__name__}")

    cards = _parse_listing(html)
    if not cards:
        return FetchResult(events=[], ok=False, note="Nie znaleziono kart wydarzeń w listingu Crossweb")

    details: dict[str, dict[str, Any] | None] = {}
    with ThreadPoolExecutor(max_workers=5) as pool:
        futures = {pool.submit(_fetch_detail, session, card["href"]): card["href"] for card in cards}
        for future in as_completed(futures):
            href = futures[future]
            try:
                details[href] = future.result()
            except Exception:  # noqa: BLE001
                details[href] = None

    events: list[dict[str, Any]] = []
    failed = 0
    for card in cards:
        detail = details.get(card["href"])
        if not detail:
            failed += 1
            continue
        ld = detail["ld"]
        start_date = str(ld.get("startDate") or "")
        attendance = str(ld.get("eventAttendanceMode") or "").lower()
        venue, full_address, locality = _location_fields(ld.get("location"))

        is_online = "onlineeventattendancemode" in attendance or (not venue and card.get("listing_online"))
        is_hybrid = "mixedeventattendancemode" in attendance or "hybrid" in attendance
        if is_online:
            fmt = "online"
        elif is_hybrid:
            fmt = "hybrydowe"
        else:
            fmt = "stacjonarne"

        city_raw = locality or card.get("city") or "Warszawa"
        if is_online and not city_raw:
            city_raw = "Warszawa"

        categories = card.get("categories") or []
        topics = card.get("topics") or []
        categories_folded = {fold(c) for c in categories}
        topics_folded = {fold(t) for t in topics}

        forced: list[str] = []
        if "ai/ml" in topics_folded or any("ai/ml" in t or "sztuczna inteligencja" in t for t in topics_folded):
            forced.append("ai")
        if categories_folded & {"startup", "emarketing", "e-marketing", "hr"}:
            forced.append("business")
        if topics_folded & {"e-commerce", "e-biznes", "ebiznes"}:
            forced.append("business")

        description = str(ld.get("description") or "")
        if not description:
            description = f"{card['name']} — {card.get('event_type') or 'wydarzenie'} w Warszawie. Szczegóły i zapisy na Crossweb."

        city_for_event = "Warszawa" if is_online else city_raw
        made = make_event(
            source="crossweb",
            title=str(ld.get("name") or card["name"]),
            url=str(ld.get("url") or detail["url"]),
            start=start_date,
            end=ld.get("endDate"),
            venue="" if is_online else venue,
            address=full_address,
            city=city_for_event,
            fmt=fmt,
            description=description,
            organizer="",
            price_note="Wydarzenie bezpłatne",
            topics=[*topics, *categories][:6],
            forced_audiences=forced,
            categories=" ".join(categories),
            extra=f"{card.get('event_type') or ''} {card.get('name') or ''} {detail['url']}",
            source_id=card["href"],
            default_city="Warszawa",
        )
        if made:
            events.append(made)

    note = f"Nie udało się pobrać szczegółów {failed} wydarzeń." if failed else ""
    return FetchResult(events=events, ok=True, note=note)
