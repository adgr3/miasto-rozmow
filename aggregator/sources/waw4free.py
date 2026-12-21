"""Źródło: Waw4free (waw4free.pl) — darmowe wydarzenia w Warszawie.

Serwis publikuje wydarzenia bezpłatne i tanie. Bierzemy tylko kategorie
miejskie (spacery, wykłady, spotkania, imprezy) i pomijamy karty z oznaczeniem
płatności (poza dobrowolną zrzutką). Szczegóły (data ISO, opis, miejsce) są
na stronach wydarzeń w mikrodanych schema.org/Event.
"""

from __future__ import annotations

import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date
from typing import Any
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from ..dates import now_warsaw
from ..events import make_event
from ..http import get
from ..normalize import fold, normalize_city, strip_html
from .base import FetchResult

BASE = "https://waw4free.pl/"
CATEGORIES = [
    "warszawa-darmowe-spacery",
    "warszawa-darmowe-wyklady",
    "warszawa-darmowe-spotkania",
    "warszawa-darmowe-imprezy",
]
DATE_RE = re.compile(r"(\d{2})\.(\d{2})\.(\d{4})")

FREE_TEXT_MARKERS = ("wstęp wolny", "wstep wolny", "wstęp bezpłatny", "wstep bezplatny", "udział bezpłatny", "udzial bezplatny", "bezpłatne", "bezplatne", "za darmo", "darmowe")
PAID_TEXT_MARKERS = ("wstęp płatny", "wstep platny", "wydarzenie płatne", "wydarzenie platne", "bilet w cenie", "bilety w cenie", "płatne wejście", "platne wejscie")


def _listing_cards(html: str, category: str) -> list[dict[str, Any]]:
    soup = BeautifulSoup(html, "lxml")
    cards: list[dict[str, Any]] = []
    for box in soup.select("div.box"):
        anchor = box.select_one(".box-title a[href]")
        if not anchor:
            continue
        href = anchor["href"].strip()
        if not href.startswith("wydarzenie-"):
            continue  # reklamy i inne wpisy
        title = anchor.get_text(" ", strip=True)
        data_el = box.select_one(".box-data")
        data_text = data_el.get_text(" ", strip=True) if data_el else ""
        match = DATE_RE.search(data_text)
        if not match or not title:
            continue
        day, month, year = (int(part) for part in match.groups())
        try:
            listing_date = date(year, month, day)
        except ValueError:
            continue

        paid_el = box.select_one(".box-platne")
        paid_label = paid_el.get_text(" ", strip=True) if paid_el else ""
        paid_folded = fold(paid_label)
        if paid_label:
            donation = any(token in paid_folded for token in ("zrzutk", "datek", "dobrowoln", "co łaska", "co laska"))
            looks_paid = any(token in paid_folded for token in ("płatn", "platn", "bilet", "cena", "zł", "zl", "koszt"))
            if looks_paid or not donation:
                continue

        cats = [el.get_text(" ", strip=True) for el in box.select(".box-category a")]
        cards.append({
            "href": href,
            "url": urljoin(BASE, href),
            "title": title,
            "listing_date": listing_date,
            "categories": cats or [category],
            "paid_label": paid_label,
            "listing_text": box.get_text(" ", strip=True),
        })
    return cards


def _fetch_detail(session, card: dict[str, Any]) -> dict[str, Any] | None:
    try:
        response = get(session, card["url"], timeout=25)
        if response.status_code != 200:
            return None
        soup = BeautifulSoup(response.text, "lxml")
        art = soup.select_one('[itemtype*="schema.org/Event"]')
        if art is None:
            return None

        name_el = art.select_one('[itemprop="name"]')
        start_meta = art.select_one('meta[itemprop="startDate"]')
        start = start_meta.get("content") if start_meta else None
        if not start:
            return None

        desc_el = art.select_one('[itemprop="description"]')
        description = desc_el.get_text(" ", strip=True) if desc_el else ""
        if not description:
            meta = soup.find("meta", attrs={"name": "description"})
            description = str(meta.get("content") or "") if meta else ""

        mode_el = art.select_one('meta[itemprop="eventAttendanceMode"]')
        mode = str(mode_el.get("content") or "") if mode_el else ""

        loc_el = art.select_one('[itemprop="location"]')
        loc_text = loc_el.get_text(" ", strip=True) if loc_el else ""
        address_el = art.select_one('[itemprop="address"]')
        address_text = address_el.get_text(" ", strip=True) if address_el else ""
        venue_name_el = art.select_one('[itemprop="location"] [itemprop="name"]')

        return {
            "title": name_el.get_text(" ", strip=True) if name_el else card["title"],
            "start": str(start),
            "description": strip_html(description),
            "mode": mode,
            "location_text": loc_text,
            "address_text": address_text,
            "venue_name": venue_name_el.get_text(" ", strip=True) if venue_name_el else "",
        }
    except OSError:
        return None


def fetch(session, previous_events: list[dict[str, Any]] | None = None) -> FetchResult:
    today = now_warsaw().date()
    cards: dict[str, dict[str, Any]] = {}
    errors: list[str] = []

    for category in CATEGORIES:
        try:
            response = get(session, urljoin(BASE, category), timeout=30)
            if response.status_code != 200:
                errors.append(f"{category}: HTTP {response.status_code}")
                continue
            for card in _listing_cards(response.text, category):
                if card["listing_date"] < today:
                    continue
                existing = cards.get(card["url"])
                if existing:
                    existing["categories"] = list(dict.fromkeys([*existing["categories"], *card["categories"]]))
                else:
                    cards[card["url"]] = card
        except OSError:
            errors.append(f"{category}: błąd sieci")

    if not cards:
        return FetchResult(events=[], ok=False, note="; ".join(errors[:3]) or "Brak wydarzeń w kategoriach Waw4free")

    details: dict[str, dict[str, Any] | None] = {}
    with ThreadPoolExecutor(max_workers=5) as pool:
        futures = {pool.submit(_fetch_detail, session, card): card["url"] for card in cards.values()}
        for future in as_completed(futures):
            url = futures[future]
            try:
                details[url] = future.result()
            except Exception:  # noqa: BLE001
                details[url] = None

    events: list[dict[str, Any]] = []
    skipped = 0
    for url, card in cards.items():
        detail = details.get(url)
        if not detail:
            skipped += 1
            continue

        description = detail["description"]
        desc_folded = fold(description)
        if any(marker in desc_folded for marker in PAID_TEXT_MARKERS) and not any(
            marker in desc_folded for marker in ("wstęp wolny", "wstep wolny", "bezpłatn", "bezplatn")
        ):
            continue

        mode = detail["mode"].lower()
        loc_folded = fold(detail["location_text"] + " " + detail["address_text"])
        is_online = "onlineeventattendancemode" in mode or ("online" in loc_folded and not detail["venue_name"])
        is_hybrid = "mixedeventattendancemode" in mode
        fmt = "hybrydowe" if is_hybrid else "online" if is_online else "stacjonarne"

        location_text = detail["location_text"]
        venue = ""
        address = ""
        city_raw = "Warszawa"
        if not is_online:
            parts = [part.strip() for part in location_text.split(",") if part.strip()]
            if len(parts) >= 2:
                district = parts[0]
                place = ", ".join(parts[1:])
                venue = place
                address = f"{district}, {place}"
            elif parts:
                venue = parts[0]
                address = parts[0]
            city_raw = normalize_city(location_text) or normalize_city(detail["address_text"]) or "Warszawa"
            if not venue and detail["venue_name"]:
                venue = detail["venue_name"]

        if not description:
            description = (
                f"Darmowe wydarzenie w Warszawie z kategorii „{', '.join(card['categories'])}”. "
                "Szczegóły i ewentualne zapisy u organizatora."
            )

        price_note = "Wstęp wolny · dobrowolna zrzutka" if card.get("paid_label") else "Wstęp wolny"
        categories_text = " ".join(card["categories"])
        made = make_event(
            source="waw4free",
            title=detail["title"] or card["title"],
            url=url,
            start=detail["start"],
            venue=venue,
            address=address,
            city=city_raw,
            fmt=fmt,
            description=description,
            organizer="",
            price_note=price_note,
            topics=card["categories"][:4],
            categories=categories_text,
            extra=card["listing_text"],
            source_audience_hint="warsaw",
            source_id=url,
            default_city="Warszawa",
        )
        if made:
            events.append(made)

    note_parts: list[str] = []
    if errors:
        note_parts.append("; ".join(errors[:2]))
    if skipped:
        note_parts.append(f"pominięto {skipped} niepełnych kart")
    return FetchResult(events=events, ok=True, note="; ".join(note_parts))
