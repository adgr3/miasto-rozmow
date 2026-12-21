"""Źródło: wydarzenia.ngo.pl — portal wydarzeń dla organizacji społecznych.

Bierzemy wydarzenia z całego portalu (https://wydarzenia.ngo.pl/) oraz
dodatkowo z warszawskiego listingu (/warszawa). Portal miesza wydarzenia
bezpłatne i płatne — zostawiamy wyłącznie te z „Rodzaj wydarzenia: Bezpłatne”.

Wydarzenia online (webinary, szkolenia zdalne) włączamy z całego portalu.
Wydarzenia stacjonarne tylko wtedy, gdy miejsce wskazuje Warszawę/okolice
albo pochodzą z warszawskiego listingu.
"""

from __future__ import annotations

import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from typing import Any

from bs4 import BeautifulSoup

from ..events import make_event
from ..http import get
from ..normalize import excluded_city, fold, normalize_city, strip_html
from .base import FetchResult

LISTING_URLS = [
    ("https://wydarzenia.ngo.pl/", False),
    ("https://wydarzenia.ngo.pl/warszawa", True),
]
MONTHS = {
    "stycznia": 1, "lutego": 2, "marca": 3, "kwietnia": 4, "maja": 5, "czerwca": 6,
    "lipca": 7, "sierpnia": 8, "września": 9, "wrzesnia": 9, "października": 10,
    "pazdziernika": 10, "listopada": 11, "grudnia": 12,
}
DATE_RE = re.compile(r"(\d{1,2})\s+([a-ząćęłńóśźż]+)\s+(\d{4})(?:,\s*(\d{1,2}):(\d{2}))?", re.I)
ONLINE_TOKENS = ("online", "webinar", "zdaln", "on-line", "w internecie", "transmisj")


def _parse_pl_date(text: str) -> datetime | None:
    match = DATE_RE.search(text or "")
    if not match:
        return None
    day, month_name, year, hour, minute = match.groups()
    month = MONTHS.get(month_name.lower())
    if not month:
        return None
    try:
        return datetime(
            int(year), month, int(day), int(hour or 0), int(minute or 0), 0
        )
    except ValueError:
        return None


def _listing_links(html: str) -> list[dict[str, str]]:
    soup = BeautifulSoup(html, "lxml")
    links: dict[str, str] = {}
    for anchor in soup.find_all("a", href=True):
        href = anchor["href"].split("#", 1)[0]
        if re.search(r"^https://wydarzenia\.ngo\.pl/\d+-[^/]+\.html$", href):
            title = anchor.get_text(" ", strip=True)
            if title and href not in links:
                links[href] = title
    return [{"url": url, "title": title} for url, title in links.items()]


def _detail_fields(soup: BeautifulSoup) -> dict[str, str]:
    fields: dict[str, str] = {}
    for li in soup.find_all("li"):
        label_el = li.find(class_=re.compile(r"\bb\b"))
        if not label_el:
            continue
        label = label_el.get_text(" ", strip=True).rstrip(":").strip().lower()
        value = li.get_text(" ", strip=True)
        value = value.replace(label_el.get_text(" ", strip=True), "", 1).strip()
        if label and value:
            fields[label] = value
    return fields


def _fetch_detail(session, url: str, title_hint: str) -> dict[str, Any] | None:
    try:
        response = get(session, url, timeout=25)
        if response.status_code != 200:
            return None
        soup = BeautifulSoup(response.text, "lxml")
        fields = _detail_fields(soup)
        kind = fold(fields.get("rodzaj wydarzenia", ""))
        if "bezplatn" not in kind and "darmow" not in kind and "free" not in kind:
            return None

        title_el = soup.find("h2", class_=re.compile(r"f2-m|f1-l"))
        title = title_el.get_text(" ", strip=True) if title_el else title_hint
        start = _parse_pl_date(fields.get("początek wydarzenia", ""))
        end = _parse_pl_date(fields.get("zakończenie wydarzenia", ""))
        if start is None:
            return None

        meta = soup.find("meta", attrs={"name": "description"}) or soup.find("meta", attrs={"property": "og:description"})
        description = str(meta.get("content") or "") if meta else ""
        organizer = fields.get("organizator", "")
        location = fields.get("miejsce wydarzenia", "") or fields.get("lokalizacja", "")

        return {
            "url": url,
            "title": title or title_hint,
            "start": start,
            "end": end,
            "description": strip_html(description),
            "organizer": organizer,
            "location": location,
        }
    except OSError:
        return None


def _is_online_event(detail: dict[str, Any]) -> bool:
    text = fold(f"{detail['title']} {detail['description']} {detail['location']}")
    return any(token in text for token in ONLINE_TOKENS)


def fetch(session, previous_events: list[dict[str, Any]] | None = None) -> FetchResult:
    links: dict[str, dict[str, Any]] = {}
    errors: list[str] = []

    for listing_url, from_warsaw in LISTING_URLS:
        try:
            response = get(session, listing_url, timeout=30)
            if response.status_code != 200:
                errors.append(f"{listing_url}: HTTP {response.status_code}")
                continue
            for item in _listing_links(response.text):
                existing = links.get(item["url"])
                if existing:
                    existing["from_warsaw"] = existing["from_warsaw"] or from_warsaw
                else:
                    links[item["url"]] = {**item, "from_warsaw": from_warsaw}
        except OSError:
            errors.append(f"{listing_url}: błąd sieci")

    if not links:
        return FetchResult(events=[], ok=False, note="; ".join(errors[:2]) or "Nie znaleziono wydarzeń NGO.pl")

    details: dict[str, dict[str, Any] | None] = {}
    with ThreadPoolExecutor(max_workers=6) as pool:
        futures = {pool.submit(_fetch_detail, session, item["url"], item["title"]): item["url"] for item in links.values()}
        for future in as_completed(futures):
            url = futures[future]
            try:
                details[url] = future.result()
            except Exception:  # noqa: BLE001
                details[url] = None

    events: list[dict[str, Any]] = []
    for item in links.values():
        detail = details.get(item["url"])
        if not detail:
            continue

        location = detail["location"]
        is_online = _is_online_event(detail)
        if is_online:
            fmt = "online"
            city_norm = "Warszawa"
            venue = ""
            address = ""
        else:
            if excluded_city(location):
                continue
            city_norm = normalize_city(location)
            if city_norm is None:
                # Wydarzenie stacjonarne z głównego portalu bez znanej lokalizacji
                # pomijamy; wyjątek: listing warszawski.
                if not item["from_warsaw"]:
                    continue
                city_norm = "Warszawa"
            fmt = "stacjonarne"
            venue = location
            address = ""

        description = detail["description"] or (
            "Wydarzenie dla organizacji społecznych z portalu NGO.pl. "
            "Sprawdź szczegóły i zapisy na stronie organizatora."
        )
        made = make_event(
            source="ngo",
            title=detail["title"],
            url=detail["url"],
            start=detail["start"],
            end=detail["end"],
            venue=venue,
            address=address,
            city=city_norm,
            fmt=fmt,
            description=description,
            organizer=detail["organizer"],
            price_note="Wydarzenie bezpłatne",
            topics=["NGO", "Szkolenia"],
            forced_audiences=["ngo"],
            extra=location,
            source_id=detail["url"],
            default_city="Warszawa",
        )
        if made:
            events.append(made)

    note = "Częściowe pobieranie: " + "; ".join(errors[:2]) if errors else ""
    return FetchResult(events=events, ok=True, note=note)
