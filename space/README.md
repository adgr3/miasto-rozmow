---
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

- Panel produkcyjny (Cloudflare Pages): [https://miasto-rozmow.pages.dev](https://miasto-rozmow.pages.dev)
- API (Cloudflare Workers + KV): [https://miasto-rozmow-api.autodrogeria.workers.dev/api/events](https://miasto-rozmow-api.autodrogeria.workers.dev/api/events)
- Kod źródłowy: [github.com/adgr3/miasto-rozmow](https://github.com/adgr3/miasto-rozmow)

## Jak to działa na Hugging Face?

Przeglądarka pobiera dane na żywo z pliku `data/events.json` w repozytorium GitHub. Jeśli GitHub raw jest chwilowo niedostępny, panel korzysta z migawki `data/events.json` dołączonej do tego Space'a.

Filtrowanie, sortowanie i generowanie plików `.ics` odbywa się w całości w przeglądarce. Brak backendu, brak logowania, brak płatnych usług.

## Aktualizacja

Kopia w tym katalogu jest generowana skryptem `python scripts/build_site.py` w repozytorium źródłowym.
