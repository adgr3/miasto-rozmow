"""Buduje kopię panelu dla Hugging Face Static Space.

Użycie: python scripts/build_site.py

Skrypt:
  1. kopiuje aktualną migawkę data/events.json do site/data/events.json,
  2. kopiuje frontend z site/ do space/ (bez plików specyficznych dla Cloudflare Pages),
  3. nadpisuje space/config.js (dane na żywo z GitHub raw + migawka awaryjna),
  4. generuje space/README.md z wymaganym frontmatterem Hugging Face.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
SPACE = ROOT / "space"
DATA = ROOT / "data" / "events.json"

GITHUB_REPO = "adgr3/miasto-rozmow"
RAW_DATA_URL = f"https://raw.githubusercontent.com/{GITHUB_REPO}/main/data/events.json"
PAGES_URL = "https://miasto-rozmow.pages.dev"
API_URL = "https://miasto-rozmow-api.autodrogeria.workers.dev"

SPACE_README = f"""---
title: Miasto Rozmów
emoji: ✨
colorFrom: yellow
colorTo: red
sdk: static
pinned: false
license: mit
short_description: "Darmowe spotkania w Warszawie: AI, biznes, NGO i miasto"
tags:
  - warszawa
  - events
  - open-data
  - business
  - ngo
  - poland
---

# Miasto Rozmów

Statyczna kopia panelu **Miasto Rozmów** — agregatora bezpłatnych wydarzeń w Warszawie i okolicach: o AI, dla przedsiębiorców, dla NGO i dla miłośników miasta.

- Panel produkcyjny (Cloudflare Pages): [{PAGES_URL}]({PAGES_URL})
- API (Cloudflare Workers + KV): [{API_URL}/api/events]({API_URL}/api/events)
- Kod źródłowy: [github.com/{GITHUB_REPO}](https://github.com/{GITHUB_REPO})

## Jak to działa na Hugging Face?

Przeglądarka pobiera dane na żywo z pliku `data/events.json` w repozytorium GitHub. Jeśli GitHub raw jest chwilowo niedostępny, panel korzysta z migawki `data/events.json` dołączonej do tego Space'a.

Filtrowanie, sortowanie i generowanie plików `.ics` odbywa się w całości w przeglądarce. Brak backendu, brak logowania, brak płatnych usług.

## Aktualizacja

Kopia w tym katalogu jest generowana skryptem `python scripts/build_site.py` w repozytorium źródłowym.
"""

SPACE_CONFIG = f"""/*
 * Konfiguracja kopii panelu na Hugging Face Static Space.
 * Dane pobierane są na żywo z GitHub raw, z migawką awaryjną w ./data/events.json.
 */
window.MIASTO_ROZMOW_CONFIG = {{
  apiBase: "",
  dataUrl: "{RAW_DATA_URL}",
  dataLabel: "GitHub · dane na żywo"
}};
"""


def main() -> int:
    if not DATA.exists():
        raise SystemExit("Brak data/events.json — najpierw uruchom: python -m aggregator.build")
    with DATA.open("r", encoding="utf-8") as handle:
        payload = json.load(handle)
    if not isinstance(payload.get("events"), list):
        raise SystemExit("data/events.json nie zawiera listy wydarzeń")

    # 1. Migawka w site/data/ dla Cloudflare Pages/Workers.
    site_data = SITE / "data"
    site_data.mkdir(parents=True, exist_ok=True)
    shutil.copy2(DATA, site_data / "events.json")

    # 2. Kopia frontendu do space/.
    SPACE.mkdir(parents=True, exist_ok=True)
    shutil.copytree(
        SITE,
        SPACE,
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns("data", "_headers"),
    )
    (SPACE / "data").mkdir(parents=True, exist_ok=True)
    shutil.copy2(DATA, SPACE / "data" / "events.json")

    # 3. Konfiguracja i README Space'a.
    (SPACE / "config.js").write_text(SPACE_CONFIG, encoding="utf-8", newline="\n")
    (SPACE / "README.md").write_text(SPACE_README, encoding="utf-8", newline="\n")

    print(f"Zbudowano space/: {len(payload['events'])} wydarzeń, migawka z {payload.get('generated_at', '?')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
