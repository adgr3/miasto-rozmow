"""CLI agregatora: python -m aggregator.build [--output data/events.json]."""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path
from typing import Any

from .pipeline import build_payload


def load_previous(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    try:
        with path.open("r", encoding="utf-8") as handle:
            data = json.load(handle)
        return data if isinstance(data, dict) else None
    except (OSError, json.JSONDecodeError) as exc:
        print(f"Nie udało się odczytać poprzedniej migawki {path}: {exc}", file=sys.stderr)
        return None


def write_json_atomic(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    serialized = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    with tempfile.NamedTemporaryFile(
        "w", encoding="utf-8", newline="\n", dir=path.parent, delete=False, suffix=".tmp"
    ) as handle:
        handle.write(serialized)
        temp_path = Path(handle.name)
    temp_path.replace(path)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Zbuduj migawkę wydarzeń Miasta Rozmów.")
    parser.add_argument("--output", default="data/events.json", help="ścieżka pliku JSON (domyślnie data/events.json)")
    parser.add_argument("--only", default="", help="lista źródeł po przecinku (tylko do debugowania)")
    parser.add_argument("--allow-empty", action="store_true", help="pozwól zapisać pustą migawkę")
    parser.add_argument("--quiet", action="store_true", help="bez logów postępu")
    args = parser.parse_args(argv)

    output = Path(args.output)
    previous = load_previous(output)
    only = [part.strip() for part in args.only.split(",") if part.strip()] or None

    payload = build_payload(previous, only_sources=only, verbose=not args.quiet)

    if not payload["events"] and not args.allow_empty:
        print(
            "Nie znaleziono żadnych wydarzeń — nie nadpisuję poprzedniej migawki. "
            "Użyj --allow-empty, jeśli chcesz zapisać pusty plik.",
            file=sys.stderr,
        )
        return 2

    write_json_atomic(output, payload)
    print(
        f"Zapisano {payload['event_count']} wydarzeń do {output} "
        f"(źródła: {payload['stats']['by_source']}, odbiorcy: {payload['stats']['by_audience']})."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
