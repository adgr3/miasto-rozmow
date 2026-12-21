"""Źródło: Meetup (meetup.com).

Meetup nie udostępnia publicznego API bez OAuth, a GraphQL zwraca 403.
Korzystamy z publicznych stron HTML:
  - /find/?keywords=...&location=pl--Warsaw&source=EVENTS  (wydarzenia),
  - /find/?source=GROUPS + strony /events/ warszawskich grup AI i startupów.

Dane siedzą w `__NEXT_DATA__` → `props.pageProps.__APOLLO_STATE__`.
Wydarzenie jest bezpłatne, gdy `feeSettings` jest puste (lub kwota wynosi 0).
"""

from __future__ import annotations

import json
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any

from ..dates import date_key, now_warsaw
from ..events import make_event
from ..http import get
from ..normalize import excluded_city, fold, normalize_city, strip_html
from .base import FetchResult

BASE = "https://www.meetup.com"
LOCATION = "pl--Warsaw"
EVENT_QUERIES = ["AI", "sztuczna inteligencja", "startup", "biznes", "wolontariat"]
GROUP_QUERIES = ["AI", "startup"]
MAX_GROUPS = 32


def _apollo(html: str) -> dict[str, Any]:
    match = re.search(r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', html, re.S)
    if not match:
        return {}
    try:
        data = json.loads(match.group(1))
    except ValueError:
        return {}
    apollo = ((data.get("props") or {}).get("pageProps") or {}).get("__APOLLO_STATE__")
    return apollo if isinstance(apollo, dict) else {}


def _get_apollo(session, url: str, params: dict[str, Any] | None = None) -> dict[str, Any] | None:
    try:
        response = get(session, url, params=params, timeout=30)
        if response.status_code != 200:
            return None
        return _apollo(response.text)
    except OSError:
        return None


def _event_objects(apollo: dict[str, Any]) -> dict[str, dict[str, Any]]:
    events: dict[str, dict[str, Any]] = {}
    for key, value in apollo.items():
        if not key.startswith("Event:") or not isinstance(value, dict):
            continue
        if value.get("title") and value.get("dateTime") and value.get("eventUrl"):
            events[str(value.get("id") or key.split(":", 1)[1])] = value
    return events


def _group_info(apollo: dict[str, Any], event: dict[str, Any], default: dict[str, Any] | None = None) -> dict[str, Any]:
    group: dict[str, Any] = dict(default or {})
    ref_obj = event.get("group") if isinstance(event.get("group"), dict) else {}
    ref = ref_obj.get("__ref") if isinstance(ref_obj, dict) else None
    if ref and isinstance(apollo.get(ref), dict):
        group.update(apollo[ref])
    if not group.get("name") and isinstance(ref_obj.get("name"), str):
        group["name"] = ref_obj.get("name")
    return group


BOILERPLATE_RE = re.compile(
    r"(?:There (?:are|is) many groups promoting this event\.?|"
    r"Our meetup group is participating by promoting this event\.?|"
    r"This event is being promoted by many groups\.?|"
    r"Our meetup group is collaborating by promoting this event\.?)",
    re.I,
)


def _markdown_to_text(value: Any) -> str:
    text = str(value or "")
    text = re.sub(r"\[([^\]]+)\]\((https?://[^)]+)\)", r"\1 (\2)", text)
    text = re.sub(r"[*_`#>]+", "", text)
    text = re.sub(r"^\s*[-–•]\s*", "", text, flags=re.M)
    text = strip_html(text)
    text = BOILERPLATE_RE.sub("", text)
    return re.sub(r"\s+", " ", text).strip(" .")


def _is_free(event: dict[str, Any]) -> bool:
    if "feeSettings" not in event:
        return False
    fee = event.get("feeSettings")
    if fee is None:
        return True
    if isinstance(fee, dict):
        amount = fee.get("amount")
        try:
            return amount is None or float(amount) == 0.0
        except (TypeError, ValueError):
            return False
    return False


def _fetch_group_events(session, group_link: str, group_name: str) -> tuple[str, dict[str, Any], dict[str, Any] | None]:
    url = group_link.rstrip("/") + "/events/"
    apollo = _get_apollo(session, url)
    if not apollo:
        return group_link, {"name": group_name}, None
    own_group: dict[str, Any] = {"name": group_name}
    for key, value in apollo.items():
        if key.startswith("Group:") and isinstance(value, dict) and value.get("name"):
            own_group.update(value)
            break
    return group_link, own_group, apollo


def fetch(session, previous_events: list[dict[str, Any]] | None = None) -> FetchResult:
    errors: list[str] = []
    raw: dict[str, tuple[dict[str, Any], dict[str, Any]]] = {}  # event_id -> (event, group)

    # 1. Wyszukiwarka wydarzeń.
    for query in EVENT_QUERIES:
        apollo = _get_apollo(
            session,
            f"{BASE}/find/",
            params={"keywords": query, "location": LOCATION, "source": "EVENTS"},
        )
        if not apollo:
            errors.append(f"find({query})")
            continue
        for event_id, event in _event_objects(apollo).items():
            if event_id not in raw:
                raw[event_id] = (event, _group_info(apollo, event))

    # 2. Grupy AI i startupowe w Warszawie.
    groups: dict[str, dict[str, Any]] = {}
    for query in GROUP_QUERIES:
        apollo = _get_apollo(
            session,
            f"{BASE}/find/",
            params={"keywords": query, "location": LOCATION, "source": "GROUPS"},
        )
        if not apollo:
            errors.append(f"groups({query})")
            continue
        for key, value in apollo.items():
            if not (key.startswith("Group:") and isinstance(value, dict) and value.get("name")):
                continue
            link = str(value.get("link") or "")
            city = fold(str(value.get("city") or ""))
            if not link.startswith("https://www.meetup.com/") or "?" in link:
                continue
            if city and city not in {"warsaw", "warszawa"}:
                continue
            groups.setdefault(link.rstrip("/"), {
                "name": str(value.get("name") or "").strip(),
                "link": link,
                "city": str(value.get("city") or ""),
            })

    group_errors = 0
    for link, group in list(groups.items())[:MAX_GROUPS]:
        _link, own_group, apollo = _fetch_group_events(session, link, group["name"])
        if not apollo:
            group_errors += 1
            continue
        for event_id, event in _event_objects(apollo).items():
            if event_id not in raw:
                raw[event_id] = (event, _group_info(apollo, event, own_group))

    if not raw:
        return FetchResult(events=[], ok=False, note="; ".join(errors[:3]) or "Brak danych z Meetup")

    today = date_key(now_warsaw())
    events: list[dict[str, Any]] = []

    for event_id, (event, group) in raw.items():
        if not _is_free(event):
            continue

        date_time = str(event.get("dateTime") or "")
        if len(date_time) >= 10 and date_time[:10] < today:
            continue

        venue_raw = event.get("venue")
        venue = venue_raw if isinstance(venue_raw, dict) else {}
        if not venue and isinstance(venue_raw, dict) and venue_raw.get("__ref"):
            # rzadki przypadek: venue jako referencja — brak dostępu do apollo w tym miejscu
            venue = {}

        event_type = str(event.get("eventType") or "PHYSICAL").upper()
        is_online = event_type == "ONLINE"
        venue_name = str(venue.get("name") or "").strip()
        address = str(venue.get("address") or "").strip()
        raw_city = str(venue.get("city") or "").strip()
        country = str(venue.get("country") or "").strip().upper()

        group_name = str(group.get("name") or "Meetup").strip()
        group_tz = str(group.get("timezone") or "").strip()
        group_city = fold(str(group.get("city") or group_name or ""))
        warsaw_group = group_tz == "Europe/Warsaw" or "warsaw" in group_city or "warszawa" in group_city

        if is_online or venue_name.lower() in {"online event", "online"}:
            if not warsaw_group:
                continue
            city_norm = "Warszawa"
            fmt = "online"
            venue_name = ""
            address = ""
        else:
            if country and country not in {"PL", "POLAND", "POLSKA"}:
                continue
            if excluded_city(raw_city, venue_name, address):
                continue
            city_norm = normalize_city(raw_city, venue_name, address)
            if city_norm is None:
                if warsaw_group:
                    city_norm = "Warszawa"
                else:
                    continue
            fmt = "stacjonarne"

        if venue_name and fold(venue_name) in {"warsaw", "warszawa", fold(city_norm)}:
            venue_name = ""

        description = _markdown_to_text(event.get("description"))
        if len(description) < 25:
            description = (
                f"Wydarzenie organizowane przez grupę {group_name} w Warszawie. "
                "Sprawdź szczegóły i zapisy na Meetup."
            )
        made = make_event(
            source="meetup",
            title=str(event.get("title") or ""),
            url=str(event.get("eventUrl") or ""),
            start=date_time,
            venue=venue_name,
            address=address,
            city=city_norm,
            fmt=fmt,
            description=description,
            organizer=group_name,
            price_note="Wstęp wolny",
            extra=group_tz,
            source_id=event_id,
            default_city="Warszawa",
        )
        if made:
            events.append(made)

    note_parts: list[str] = []
    if errors:
        note_parts.append("błędy wyszukiwania: " + ", ".join(errors[:3]))
    if group_errors:
        note_parts.append(f"nie udało się pobrać {group_errors} stron grup")
    return FetchResult(events=events, ok=True, note="; ".join(note_parts))
