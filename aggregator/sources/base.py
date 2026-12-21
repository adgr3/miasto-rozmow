"""Wspólny typ wyniku źródła."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class FetchResult:
    """Wynik pobierania jednego źródła."""

    events: list[dict[str, Any]] = field(default_factory=list)
    ok: bool = True
    note: str = ""
