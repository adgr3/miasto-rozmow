"""Źródło: wydarzenia.ngo.pl (warszawski listing portalu NGO.pl).

Portal miesza wydarzenia bezpłatne i płatne. Bierzemy wyłącznie te, które
w szczegółach mają „Rodzaj wydarzenia: Bezpłatne”. Strona nie ma RSS/JSON-LD,
więc parsujemy HTML.
"""

from __future__ import annotations

import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from typing import Any

from bs4 import BeautifulSoup

from ..events import make_event
from ..http import get
from ..normalize import fold, strip_html
from .base import FetchResult

LISTING_URL = "https://wydarzenia.ngo.pl/warszawa"
MONTHS = {
    "stycznia": 1, "lutego": 2, "marca": 3, "kwietnia": 4, "maja": 5, "czerwca": 6,
    "lipca": 7, "sierpnia": 8, "września": 9, "wrzesnia": 9, "października": 10,
    "pazdziernika": 10, "listopada": 11, "grudnia": 12,
}
DATE_RE = re.compile(r"(\d{1,2})\s+([a-ząćęłńóśźż]+)\s+(\d{4})(?:,\s*(\d{1,2}):(\d{2}))?", re.I)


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
        page_text = soup.get_text(" ", strip=True)

        return {
            "url": url,
            "title": title or title_hint,
            "start": start,
            "end": end,
            "description": strip_html(description),
            "organizer": organizer,
            "location": location,
            "page_text": page_text[:3000],
        }
    except OSError:
        return None


def fetch(session, previous_events: list[dict[str, Any]] | None = None) -> FetchResult:
    try:
        listing = get(session, LISTING_URL, timeout=30)
        if listing.status_code != 200:
            return FetchResult(events=[], ok=False, note=f"Listing NGO.pl zwrócił HTTP {listing.status_code}")
    except OSError as exc:
        return FetchResult(events=[], ok=False, note=f"Błąd sieci: {type(exc).__name__}")

    links = _listing_links(listing.text)
    if not links:
        return FetchResult(events=[], ok=False, note="Nie znaleziono linków do wydarzeń NGO.pl")

    details: dict[str, dict[str, Any] | None] = {}
    with ThreadPoolExecutor(max_workers=5) as pool:
        futures = {pool.submit(_fetch_detail, session, item["url"], item["title"]): item["url"] for item in links}
        for future in as_completed(futures):
            url = futures[future]
            try:
                details[url] = future.result()
            except Exception:  # noqa: BLE001
                details[url] = None

    events: list[dict[str, Any]] = []
    for item in links:
        detail = details.get(item["url"])
        if not detail:
            continue
        text_for_format = fold(f"{detail['title']} {detail['description']} {detail['page_text']}")
        is_online = any(token in text_for_format for token in ("online", "webinar", "zdaln", "on-line", "w internecie"))
        fmt = "online" if is_online else "stacjonarne"

        description = detail["description"] or (
            f"Wydarzenie dla organizacji społecznych z Warszawy i całej Polski. "
            "Sprawdź szczegóły i zapisy na stronie NGO.pl."
        )
        made = make_event(
            source="ngo",
            title=detail["title"],
            url=detail["url"],
            start=detail["start"],
            end=detail["end"],
            venue="",
            address=detail["location"] if not is_online else "",
            city="Warszawa",
            fmt=fmt,
            description=description,
            organizer=detail["organizer"],
            price_note="Wydarzenie bezpłatne",
            topics=["NGO", "Szkolenia"],
            forced_audiences=["ngo"],
            extra=detail["location"],
            source_id=detail["url"],
            default_city="Warszawa",
        )
        if made:
            events.append(made)

    return FetchResult(events=events, ok=True, note="")
