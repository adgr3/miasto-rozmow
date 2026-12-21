"""Źródło: Luma (luma.com / lu.ma).

Korzystamy z publicznego, nieoficjalnego API odkrywania wydarzeń:
  https://api.lu.ma/discover/get-paginated-events
  https://api.lu.ma/event/get?event_api_id=...

Bez klucza API. Wydarzenie uznajemy za bezpłatne tylko wtedy, gdy
`ticket_info.is_free` jest równe True.
"""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any

from ..dates import date_key, now_warsaw
from ..events import make_event
from ..http import get
from ..normalize import excluded_city, fold, normalize_city, strip_html
from .base import FetchResult

DISCOVER_URL = "https://api.lu.ma/discover/get-paginated-events"
EVENT_URL = "https://api.lu.ma/event/get"
PLACE_API_ID = "discplace-PTcuEQVHuySJe8N"  # Warszawa (get-place?slug=warsaw)
QUERIES: list[str | None] = [None, "AI", "sztuczna inteligencja", "startup", "biznes"]
PAGE_LIMIT = 50
MAX_PAGES = 3


def _discover(session, query: str | None, errors: list[str]) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    cursor: str | None = None
    for _page in range(MAX_PAGES):
        params: dict[str, Any] = {
            "discover_place_api_id": PLACE_API_ID,
            "pagination_limit": PAGE_LIMIT,
            "period": "future",
        }
        if query:
            params["query"] = query
        if cursor:
            params["pagination_cursor"] = cursor
        try:
            response = get(
                session,
                DISCOVER_URL,
                params=params,
                headers={"Accept": "application/json", "Referer": "https://luma.com/", "Origin": "https://luma.com"},
                timeout=25,
            )
            if response.status_code != 200:
                errors.append(f"discover({query or 'miasto'}): HTTP {response.status_code}")
                break
            payload = response.json()
        except (ValueError, OSError) as exc:
            errors.append(f"discover({query or 'miasto'}): {type(exc).__name__}")
            break
        batch = payload.get("entries") or []
        entries.extend(entry for entry in batch if isinstance(entry, dict))
        if not payload.get("has_more") or not payload.get("next_cursor"):
            break
        cursor = payload["next_cursor"]
    return entries


def _doc_text(node: Any) -> str:
    """Wyciąga tekst z dokumentu rich-text (description_mirror) Lamy."""
    parts: list[str] = []

    def walk(value: Any) -> None:
        if isinstance(value, dict):
            node_type = value.get("type")
            if node_type == "text" and isinstance(value.get("text"), str):
                parts.append(value["text"])
            elif node_type == "hard_break":
                parts.append("\n")
            elif isinstance(value.get("content"), list):
                for child in value["content"]:
                    walk(child)
                if node_type in {"paragraph", "heading", "list_item"}:
                    parts.append("\n")
        elif isinstance(value, list):
            for child in value:
                walk(child)

    if isinstance(node, str):
        try:
            node = json.loads(node)
        except ValueError:
            return strip_html(node)
    walk(node)
    text = "".join(parts)
    text = "\n".join(line.strip() for line in text.splitlines() if line.strip())
    return strip_html(text)


def _fetch_detail(session, api_id: str) -> dict[str, Any] | None:
    try:
        response = get(
            session,
            EVENT_URL,
            params={"event_api_id": api_id},
            headers={"Accept": "application/json", "Referer": "https://luma.com/", "Origin": "https://luma.com"},
            timeout=20,
        )
        if response.status_code != 200:
            return None
        data = response.json()
        return data if isinstance(data, dict) else None
    except (ValueError, OSError):
        return None


def _localized_geo(geo: dict[str, Any] | None) -> dict[str, Any]:
    """Zwraca podstawowe pola adresu, preferując język polski."""
    if not isinstance(geo, dict):
        return {}
    localized = geo.get("localized")
    base = dict(geo)
    if isinstance(localized, dict):
        for lang in ("pl", "en"):
            layer = localized.get(lang)
            if isinstance(layer, dict):
                for key, value in layer.items():
                    if value and not base.get(key):
                        base[key] = value
    return base


def fetch(session, previous_events: list[dict[str, Any]] | None = None) -> FetchResult:
    raw_entries: dict[str, dict[str, Any]] = {}
    errors: list[str] = []

    for query in QUERIES:
        for entry in _discover(session, query, errors):
            api_id = entry.get("api_id") or (entry.get("event") or {}).get("api_id")
            if api_id:
                raw_entries.setdefault(api_id, entry)

    if not raw_entries:
        return FetchResult(events=[], ok=False, note="; ".join(errors[:3]) or "Brak danych z Lamy")

    today = date_key(now_warsaw())
    candidates: list[tuple[str, dict[str, Any], dict[str, Any]]] = []

    for api_id, entry in raw_entries.items():
        event = entry.get("event") if isinstance(entry.get("event"), dict) else {}
        ticket = entry.get("ticket_info") if isinstance(entry.get("ticket_info"), dict) else {}
        if ticket.get("is_free") is not True:
            continue

        start = entry.get("start_at") or event.get("start_at")
        if not start or str(start)[:10] < today:
            continue

        location_type = str(event.get("location_type") or "offline").lower()
        geo = _localized_geo(event.get("geo_address_info") if isinstance(event.get("geo_address_info"), dict) else {})
        city_raw = str(geo.get("city") or "")
        address_raw = " ".join(str(geo.get(k) or "") for k in ("address", "full_address", "city_state"))

        if location_type == "online":
            # Wydarzenia online z wyszukiwania warszawskiego zostawiamy tylko, gdy
            # mają warszawski ślad (miasto / organizator z Warszawy).
            pass
        else:
            if excluded_city(city_raw, address_raw):
                continue
            if normalize_city(city_raw, address_raw) is None:
                continue

        candidates.append((api_id, entry, event))

    # Szczegóły (opis, dokładny adres) pobieramy równolegle tylko dla kandydatów.
    details: dict[str, dict[str, Any]] = {}
    if candidates:
        with ThreadPoolExecutor(max_workers=6) as pool:
            futures = {pool.submit(_fetch_detail, session, api_id): api_id for api_id, _, _ in candidates}
            for future in as_completed(futures):
                api_id = futures[future]
                try:
                    detail = future.result()
                except Exception:  # noqa: BLE001 — szczegóły są opcjonalne
                    detail = None
                if detail:
                    details[api_id] = detail

    events: list[dict[str, Any]] = []
    for api_id, entry, event in candidates:
        detail = details.get(api_id) or {}
        calendar = entry.get("calendar") if isinstance(entry.get("calendar"), dict) else {}
        detail_calendar = detail.get("calendar") if isinstance(detail.get("calendar"), dict) else {}
        if not calendar and detail_calendar:
            calendar = detail_calendar

        event_name = str(event.get("name") or detail.get("name") or "").strip()
        slug = str(event.get("url") or "").strip()
        if not event_name or not slug:
            continue

        detail_event = detail.get("event") if isinstance(detail.get("event"), dict) else {}
        geo = _localized_geo(
            (detail_event.get("geo_address_info") if isinstance(detail_event.get("geo_address_info"), dict) else None)
            or (event.get("geo_address_info") if isinstance(event.get("geo_address_info"), dict) else {})
        )

        description = _doc_text(detail.get("description_mirror"))
        if not description:
            description = strip_html(str(calendar.get("description_short") or ""))

        host_names = [
            str(host.get("name")).strip()
            for host in (entry.get("hosts") or [])
            if isinstance(host, dict) and host.get("name")
        ]
        calendar_name = str(calendar.get("name") or "").strip()
        organizer = calendar_name
        if not organizer or organizer.lower() == "personal" or calendar.get("is_personal"):
            organizer = ", ".join(host_names[:2]) or organizer or "Organizator prywatny"

        if not description:
            description = (
                f"Wydarzenie z kalendarza „{calendar_name}” w Warszawie. "
                "Sprawdź szczegóły i zasady rejestracji u organizatora."
                if calendar_name and calendar_name.lower() != "personal"
                else "Wydarzenie w Warszawie. Sprawdź szczegóły i zasady rejestracji u organizatora."
            )

        location_type = str(event.get("location_type") or "offline").lower()
        if location_type == "online":
            fmt = "online"
        elif location_type in {"hybrid", "mixed"}:
            fmt = "hybrydowe"
        else:
            fmt = "stacjonarne"

        city_raw = str(geo.get("city") or "Warszawa")
        venue = str(geo.get("address") or "").strip()
        if fold(venue) in {"warsaw", "warszawa"}:
            venue = ""
        address = str(geo.get("full_address") or geo.get("address") or "").strip()

        categories = detail.get("categories") if isinstance(detail.get("categories"), list) else []
        topics: list[str] = []
        for category in categories:
            if isinstance(category, dict):
                label = category.get("name") or category.get("title") or category.get("slug")
                if label:
                    topics.append(str(label))

        requires_approval = bool((entry.get("ticket_info") or {}).get("require_approval"))
        price_note = "Wstęp wolny · rejestracja u organizatora" if requires_approval else "Wstęp wolny"

        made = make_event(
            source="luma",
            title=event_name,
            url=f"https://luma.com/{slug}",
            start=entry.get("start_at") or event.get("start_at"),
            end=event.get("end_at") or detail_event.get("end_at"),
            venue=venue,
            address=address,
            city=city_raw,
            fmt=fmt,
            description=description,
            organizer=organizer,
            price_note=price_note,
            topics=topics[:4],
            extra=f"{calendar_name} {calendar.get('description_short') or ''} {detail.get('locale') or ''}",
            source_id=api_id,
            language=detail.get("locale"),
            default_city="Warszawa",
        )
        if made:
            events.append(made)

    note = ""
    if errors:
        note = f"Częściowe pobieranie: {'; '.join(errors[:2])}"
    return FetchResult(events=events, ok=True, note=note)
