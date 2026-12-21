"""Orkiestracja pobierania źródeł, scalania i zapisu danych."""

from __future__ import annotations

import importlib
import sys
import traceback
from collections import Counter, defaultdict
from datetime import datetime
from typing import Any

from .dates import now_warsaw, to_iso, today_warsaw
from .events import dedupe_events, drop_past_events
from .http import make_session
from .normalize import AUDIENCE_ORDER
from .sources import SOURCE_DEFINITIONS


def _log(message: str, *, verbose: bool = True) -> None:
    if verbose:
        print(message, file=sys.stderr, flush=True)


def run_source(source_id: str, session, previous_events: list[dict[str, Any]] | None = None) -> Any:
    module = importlib.import_module(f"aggregator.sources.{source_id}")
    return module.fetch(session, previous_events or [])


def build_payload(
    previous: dict[str, Any] | None = None,
    *,
    only_sources: list[str] | None = None,
    verbose: bool = True,
) -> dict[str, Any]:
    """Pobiera wszystkie źródła i zwraca gotowy payload JSON.

    Jeśli źródło zawiedzie, a w poprzedniej migawce miało wydarzenia, zachowujemy
    je (oznaczając źródło jako chwilowo niedostępne).
    """
    previous = previous or {}
    previous_events = previous.get("events") if isinstance(previous.get("events"), list) else []
    by_source: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for event in previous_events:
        if isinstance(event, dict) and event.get("source"):
            by_source[event["source"]].append(event)

    session = make_session()
    today = today_warsaw()
    now_iso = to_iso(now_warsaw())

    all_events: list[dict[str, Any]] = []
    sources_out: list[dict[str, Any]] = []

    for definition in SOURCE_DEFINITIONS:
        source_id = definition["id"]
        if only_sources and source_id not in only_sources:
            # Zachowaj poprzednie wydarzenia pominiętego źródła.
            kept = [e for e in drop_past_events(by_source.get(source_id, []), today)]
            all_events.extend(kept)
            old_meta = next((s for s in previous.get("sources", []) if s.get("id") == source_id), {})
            sources_out.append({
                **definition,
                "count": len(kept),
                "ok": old_meta.get("ok", True),
                "fetched_at": old_meta.get("fetched_at", now_iso),
                "note": old_meta.get("note", "Źródło pominięte w tym przebiegu."),
            })
            continue

        old_events = drop_past_events(by_source.get(source_id, []), today)
        ok = True
        note = ""
        events: list[dict[str, Any]] = []
        try:
            result = run_source(source_id, session, old_events)
            events = list(result.events)
            ok = bool(result.ok)
            note = result.note or ""
        except Exception as exc:  # noqa: BLE001 — jedno źródło nie może wywalić całego przebiegu
            ok = False
            note = f"Błąd pobierania: {type(exc).__name__}: {exc}"
            _log(f"[{source_id}] BŁĄD: {exc}", verbose=verbose)
            if verbose:
                traceback.print_exc(file=sys.stderr)

        events = drop_past_events(events, today)
        if not ok:
            if not events and old_events:
                events = old_events
                note = f"{note} — pokazujemy ostatnie znane wydarzenia." if note else "Pokazujemy ostatnie znane wydarzenia."
            elif events:
                note = f"{note} — pokazujemy częściowe wyniki." if note else "Częściowe wyniki."

        _log(
            f"[{source_id}] {'OK' if ok else 'AWARIA'}: {len(events)} wydarzeń"
            + (f" ({note})" if note else ""),
            verbose=verbose,
        )
        all_events.extend(events)
        sources_out.append({
            **definition,
            "count": 0,  # uzupełnione po deduplikacji
            "ok": ok,
            "fetched_at": now_iso,
            "note": note,
        })

    all_events = drop_past_events(all_events, today)
    deduped = dedupe_events(all_events)

    contributed: Counter[str] = Counter()
    for event in deduped:
        contributed[event["source"]] += 1
        for other in event.get("also_at", []):
            if other.get("source"):
                contributed[other["source"]] += 1

    for meta in sources_out:
        meta["count"] = int(contributed.get(meta["id"], 0))

    by_audience = {
        audience: sum(1 for event in deduped if audience in event.get("audiences", []))
        for audience in AUDIENCE_ORDER
    }
    by_source = {meta["id"]: meta["count"] for meta in sources_out}

    payload: dict[str, Any] = {
        "generated_at": now_iso,
        "city": "Warszawa",
        "timezone": "Europe/Warsaw",
        "event_count": len(deduped),
        "events": deduped,
        "sources": sources_out,
        "stats": {
            "total": len(deduped),
            "by_audience": by_audience,
            "by_source": by_source,
        },
    }
    _log(
        f"Razem: {len(deduped)} unikalnych wydarzeń; źródła: {by_source}; odbiorcy: {by_audience}",
        verbose=verbose,
    )
    return payload


def previous_events_for_source(previous: dict[str, Any] | None, source_id: str) -> list[dict[str, Any]]:
    if not previous:
        return []
    return [e for e in previous.get("events", []) if e.get("source") == source_id]
