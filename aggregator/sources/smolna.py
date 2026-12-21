"""Źródło: kalendarz biznes.um.warszawa.pl (Centrum Przedsiębiorczości Smolna).

Miejski kalendarz bezpłatnych szkoleń i konsultacji dla przedsiębiorców.
Bierzemy tylko wpisy z oznaczeniem darmowego szkolenia.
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

LISTING_URL = "https://biznes.um.warszawa.pl/kalendarz"
DATE_RANGE_RE = re.compile(
    r"(\d{2}\.\d{2}\.\d{4})\s+(\d{2}:\d{2})\s*[-–]\s*(\d{2}\.\d{2}\.\d{4})\s+(\d{2}:\d{2})"
)


def _listing_links(html: str) -> list[dict[str, str]]:
    soup = BeautifulSoup(html, "lxml")
    links: dict[str, str] = {}
    for anchor in soup.find_all("a", href=True):
        href = anchor["href"].split("#", 1)[0]
        if not re.match(r"^https://biznes\.um\.warszawa\.pl/-/[^/]+$", href):
            continue
        if "smolna-4-twoja-przestrzen" in href or href.rstrip("/") == "https://biznes.um.warszawa.pl/-":
            continue
        title = anchor.get_text(" ", strip=True)
        if title and href not in links:
            links[href] = title
    return [{"url": url, "title": title} for url, title in links.items()]


def _fetch_detail(session, url: str, title_hint: str) -> dict[str, Any] | None:
    try:
        response = get(session, url, timeout=25)
        if response.status_code != 200:
            return None
        soup = BeautifulSoup(response.text, "lxml")
        page_text = soup.get_text("\n", strip=True)
        folded = fold(page_text)

        is_free = (
            "darmowe szkolenie" in folded
            or "bezplatne szkolenie" in folded
            or "bezpłatne szkolenie" in folded
            or ("szkolenie" in folded and "wstęp wolny" in folded)
        )
        if not is_free:
            return None

        match = DATE_RANGE_RE.search(page_text)
        if not match:
            return None
        start_text, start_time, end_text, end_time = match.groups()
        try:
            start = datetime.strptime(f"{start_text} {start_time}", "%d.%m.%Y %H:%M")
            end = datetime.strptime(f"{end_text} {end_time}", "%d.%m.%Y %H:%M")
        except ValueError:
            return None

        heading = soup.find("h1")
        title = heading.get_text(" ", strip=True) if heading else title_hint
        meta = soup.find("meta", attrs={"name": "description"}) or soup.find("meta", attrs={"property": "og:description"})
        description = strip_html(str(meta.get("content") or "")) if meta else ""
        if not description:
            article = soup.select_one("article") or soup.select_one("main")
            description = strip_html(article.get_text(" ", strip=True)) if article else ""

        where = ""
        where_match = re.search(r"Gdzie\?\s*\n+([^\n]+)(?:\n+([^\n]+))?", page_text)
        if where_match:
            where = " ".join(part.strip() for part in where_match.groups() if part and part.strip())
        elif "online" in fold(title).lower():
            where = "Online"

        return {
            "url": url,
            "title": title or title_hint,
            "start": start,
            "end": end,
            "description": description,
            "where": where,
        }
    except OSError:
        return None


def fetch(session, previous_events: list[dict[str, Any]] | None = None) -> FetchResult:
    try:
        listing = get(session, LISTING_URL, timeout=30)
        if listing.status_code != 200:
            return FetchResult(events=[], ok=False, note=f"Kalendarz Smolnej zwrócił HTTP {listing.status_code}")
    except OSError as exc:
        return FetchResult(events=[], ok=False, note=f"Błąd sieci: {type(exc).__name__}")

    links = _listing_links(listing.text)
    if not links:
        return FetchResult(events=[], ok=False, note="Nie znaleziono wydarzeń w kalendarzu Smolnej")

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
        title_folded = fold(detail["title"])
        desc_folded = fold(detail["description"])
        is_online = "online" in title_folded or "online" in desc_folded.split(".")[0] or fold(detail["where"]) == "online"
        fmt = "online" if is_online else "stacjonarne"

        description = detail["description"]
        if not description:
            description = f"Bezpłatne szkolenie dla przedsiębiorców prowadzone przez Centrum Przedsiębiorczości Smolna. Szczegóły i zapisy na stronie organizatora."

        made = make_event(
            source="smolna",
            title=detail["title"],
            url=detail["url"],
            start=detail["start"],
            end=detail["end"],
            venue="" if is_online else (detail["where"] or "Centrum Przedsiębiorczości Smolna"),
            address="",
            city="Warszawa",
            fmt=fmt,
            description=description,
            organizer="Centrum Przedsiębiorczości Smolna",
            price_note="Wstęp wolny · obowiązują zapisy",
            topics=["Biznes", "Szkolenia"],
            forced_audiences=["business"],
            extra=detail["where"],
            source_id=detail["url"],
            default_city="Warszawa",
        )
        if made:
            events.append(made)

    return FetchResult(events=events, ok=True, note="")
