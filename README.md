# Miasto Rozmów

**Darmowe spotkania w Warszawie i okolicach: AI, biznes, NGO i miasto.**  
Otwarty agregator bezpłatnych wydarzeń z publicznych źródeł — z panelem na Cloudflare, kodem na GitHubie i kopią na Hugging Face.

[![CI](https://github.com/adgr3/miasto-rozmow/actions/workflows/ci.yml/badge.svg)](https://github.com/adgr3/miasto-rozmow/actions/workflows/ci.yml)
[![Odświeżanie danych](https://github.com/adgr3/miasto-rozmow/actions/workflows/refresh.yml/badge.svg)](https://github.com/adgr3/miasto-rozmow/actions/workflows/refresh.yml)
[![Licencja: MIT](https://img.shields.io/badge/licencja-MIT-15130f.svg)](LICENSE)
[![Cloudflare Pages](https://img.shields.io/badge/panel-Cloudflare%20Pages-f2b632.svg)](https://miasto-rozmow.pages.dev)
[![Hugging Face Space](https://img.shields.io/badge/kopia-Hugging%20Face-ffb632.svg)](https://huggingface.co/spaces/adegier/miasto-rozmow)

## Linki

| Co | Gdzie |
|---|---|
| **Panel (produkcja)** | https://miasto-rozmow.pages.dev |
| **API (JSON)** | https://miasto-rozmow-api.autodrogeria.workers.dev/api/events |
| **Health check** | https://miasto-rozmow-api.autodrogeria.workers.dev/api/health |
| **Kod źródłowy** | https://github.com/adgr3/miasto-rozmow |
| **Kopia na Hugging Face** | https://huggingface.co/spaces/adegier/miasto-rozmow |
| **Bezpośredni adres Space'a** | https://adegier-miasto-rozmow.static.hf.space |

![Miasto Rozmów — zrzut ekranu panelu](docs/screenshot.jpg)

## Co to jest

Miasto Rozmów zbiera w jednym panelu **tylko bezpłatne wydarzenia** odbywające się w Warszawie i bliskich okolicach (lub online, jeśli organizuje je warszawska społeczność). Nazwa jest neutralna, bo pomysł jest szerszy niż jedno środowisko: to jedno miejsce na rozmowy o technologii, biznesie, sprawach społecznych i o samym mieście.

Cztery filtry odbiorców (zakładki w panelu):

- **AI** — meetupy, warsztaty, hackathony, webinary i wykłady o sztucznej inteligencji,
- **Dla przedsiębiorców** — networking, startupy, sprzedaż, fundraising, szkolenia dla firm,
- **Dla NGO** — szkolenia i spotkania dla organizacji społecznych, wolontariatu, fundraisingu, spółdzielni socjalnych,
- **Miłośnicy Warszawy** — spacery, wykłady, spotkania, kultura i życie miasta.

Dodatkowo:

- **Filtr ogólny „Spotkania: Wszystkie / Na żywo / Online / Hybrydowe”** — działa niezależnie od kategorii (np. AI + online albo NGO + na żywo) i pokazuje liczniki dla każdej formy,
- **wyraźne oznaczenia na kartach** — każda karta ma badge `Na żywo`, `Online` lub `Hybrydowe` (online dodatkowo z ikoną ekranu i delikatnym podbarwieniem karty), więc forma spotkania jest widoczna od razu,
- **kalendarz dat z wyborem dnia lub zakresu** — kliknięcie dnia filtruje wydarzenia na ten dzień, kliknięcie drugiego dnia tworzy zakres; są też szybkie presety (dzisiaj, jutro, weekend, 7/30 dni), nawigacja miesiącami, obsługa klawiatury (strzałki, Escape) i parametry URL `?od=RRRR-MM-DD&do=RRRR-MM-DD`,
- wyszukiwarka, filtr źródła, sortowanie oraz przycisk **„Do kalendarza”** generujący plik `.ics` w przeglądarce.

W chwili publikacji migawki: **183 wydarzenia** z **7 źródeł** (32 AI, 62 dla przedsiębiorców, 7 dla NGO, 101 dla miłośników Warszawy; 158 na żywo, 25 online — wydarzenia mogą należeć do kilku kategorii jednocześnie).

## Jak to działa

```text
┌──────────────────────────────┐
│ GitHub Actions               │
│  codziennie 17:00 (Warszawa) │
│  Python: 7 źródeł → filtry   │
│  → deduplikacja → klasyfikacja│
└──────────────┬───────────────┘
               ▼
      data/events.json  (commit do repo)
               │
       ┌───────┴─────────────────────────────┐
       ▼                                     ▼
┌──────────────────────────────┐   ┌──────────────────────────────┐
│ Cloudflare Worker            │   │ Hugging Face Static Space    │
│  /api/events: KV, a po       │   │  pobiera data/events.json    │
│  45 min świeży JSON z GitHuba│   │  z GitHuba na żywo, a gdy    │
│  (bez cronu — limit planu)   │   │  nie może — migawkę z repo   │
└──────────────┬───────────────┘   └──────────────────────────────┘
               ▼
┌──────────────────────────────┐
│ Cloudflare Pages — panel     │
│  filtrowanie, URL params,    │
│  .ics — wszystko w przeglądarce│
└──────────────────────────────┘
```

- **Agregator (Python 3.12)** pobiera dane z publicznych stron i endpointów, normalizuje daty do strefy `Europe/Warsaw`, filtruje wydarzenia płatne i spoza obszaru Warszawy, a następnie zapisuje `data/events.json`.
- **Cloudflare Worker** (`miasto-rozmow-api`) pełni rolę API. Endpoint `/api/events` serwuje dane z Workers KV; gdy KV jest puste albo ostatnie sprawdzenie było dawniej niż 45 minut (`REVALIDATE_SECONDS`), Worker dociąga świeży `data/events.json` z GitHuba i zapisuje go do KV. Jeśli GitHub jest niedostępny, zostaje dotychczasowe KV, a w ostateczności migawka z bundla.
  - **Dlaczego bez cronu?** Darmowy plan Cloudflare ma limit 5 triggerów cron na konto, a konto wykorzystuje go w całości na inne projekty. Worker nie dodaje więc własnego triggera — odświeżanie działa „leniwie” przy pierwszym żądaniu po 45 minutach. Handler `scheduled` zostaje w kodzie na wypadek wolnego slotu (wystarczy dopisać `triggers.crons` w `wrangler.jsonc`).
- **Cloudflare Pages** hostuje statyczny panel (`site/`), który filtruje dane w przeglądarce. Panel nie wymaga logowania, nie ustawia ciasteczek reklamowych i nie korzysta z zewnętrznych analityków.
- **Hugging Face Static Space** to kopia tego samego frontendu. Czyta dane na żywo z GitHub raw, z migawką awaryjną w `space/data/events.json`.

## Źródła danych

| Źródło | Co bierzemy | Jak filtrujemy bezpłatność | Uwagi |
|---|---|---|---|
| **Luma** (`luma.com` / `api.lu.ma`) | publiczne API odkrywania: miasto Warszawa + zapytania `AI`, `sztuczna inteligencja`, `startup`, `biznes`; opisy z `event/get` | `ticket_info.is_free == true` | nieoficjalne API bez klucza; brak CORS (tylko backend) |
| **Meetup** (`meetup.com`) | HTML wyszukiwarki `/find/?source=EVENTS` oraz strony `/events/` warszawskich grup AI i startupowych (`__NEXT_DATA__` → Apollo) | `feeSettings` puste lub kwota 0 | GraphQL/API wymaga logowania — nie używamy; online tylko dla grup z `Europe/Warsaw` |
| **Crossweb** (`crossweb.pl`) | listing `/wydarzenia/warszawa/`, szczegóły z JSON-LD `schema.org/Event` | kolumna „Koszt” = `Bezpłatny` + opis „Wydarzenie bezpłatne” | pełny UA przeglądarki wymagany przez Cloudflare |
| **Waw4free** (`waw4free.pl`) | kategorie: spacery, wykłady, spotkania, imprezy; szczegóły z mikrodanych `schema.org/Event` | pomijamy karty z oznaczeniem płatności (poza dobrowolną zrzutką) | brak RSS; pomijamy reklamy w listingach |
| **NGO.pl** ([wydarzenia.ngo.pl](https://wydarzenia.ngo.pl/)) | cały portal wydarzeń NGO + listing warszawski | „Rodzaj wydarzenia: Bezpłatne” | online z całej Polski; stacjonarne tylko Warszawa/okolice; mieszanka płatnych i bezpłatnych |
| **Smolna** (`biznes.um.warszawa.pl/kalendarz`) | kalendarz Centrum Przedsiębiorczości Smolna | oznaczenie „darmowe szkolenie” | miejskie szkolenia i konsultacje dla przedsiębiorców |
| **Kulturalnie Waw** (`kulturalnie.waw.pl`) | listing `/wydarzenia/bezplatne/` (JSON-LD `ItemList`) | `offers.price == 0` | wydarzenia kulturalne; wystawy rozpoczęte w przeszłości są odfiltrowywane |

Szczegółowe notatki z live-researchu (21.12.2026) znajdują się w [`research/`](research/).

### Zasady

- **Tylko bezpłatne.** Wydarzenie trafia do panelu, gdy źródło potwierdza wstęp wolny lub darmową rejestrację. Płatne pomijamy.
- **Link do oryginału.** Każdy wpis prowadzi do strony organizatora; nie kopiujemy całych opisów (opisy są skracane do ok. 420 znaków).
- **Obszar:** Warszawa i bliskie okolice (lista miast w [`aggregator/normalize.py`](aggregator/normalize.py)); wydarzenia online tylko dla społeczności warszawskich.
- **Deduplikacja:** ten sam tytuł i data z różnych źródeł łączą się w jeden wpis (priorytet: Luma → Meetup → Crossweb → Waw4free → …), a kategorie są scalane.
- **Brak halucynacji:** agregator nie wymyśla wydarzeń. Jeśli źródło nie odpowiada, zostają ostatnie znane wydarzenia z poprzedniej migawki, a źródło jest oznaczone jako chwilowo niedostępne.

## Szybki start

Wymagania: Python 3.12+, Node.js 20+ (tylko do sprawdzenia składni JS), opcjonalnie Wrangler do Cloudflare.

```bash
git clone https://github.com/adgr3/miasto-rozmow.git
cd miasto-rozmow

python -m venv .venv
# Windows: .venv\Scripts\activate
source .venv/bin/activate

pip install -r requirements.txt

# 1. Testy jednostkowe
python -m unittest discover -s tests -v

# 2. Świeża migawka wydarzeń (sieć, ok. 1 minuta)
python -m aggregator.build --output data/events.json

# 3. Kopia panelu dla Cloudflare i Hugging Face
python scripts/build_site.py

# 4. Lokalny podgląd statyczny
python -m http.server 8788 --directory site
# http://localhost:8788
```

Przydatne komendy:

```bash
# tylko wybrane źródła (do debugowania)
python -m aggregator.build --only luma,meetup --output data/events.json

# ponowne wygenerowanie obrazka Open Graph (wymaga Pillow i fontów Windows)
python scripts/make_og.py

# sprawdzenie składni JS
node --check site/app.js
node --check worker/src/index.js
```

## Deployment na Cloudflare

Projekt używa dwóch usług Cloudflare w darmowym planie:

1. **Cloudflare Pages** — panel (projekt `miasto-rozmow`, adres `https://miasto-rozmow.pages.dev`).
2. **Cloudflare Workers + KV** — API (Worker `miasto-rozmow-api`, adres `https://miasto-rozmow-api.autodrogeria.workers.dev`).

Konfiguracja Workera znajduje się w [`wrangler.jsonc`](wrangler.jsonc). Worker nie używa cronu (limit 5 triggerów na darmowym koncie jest zajęty przez inne projekty): `/api/events` odświeża KV z pliku `DATA_SOURCE_URL` (GitHub raw), gdy dane w KV są starsze niż `REVALIDATE_SECONDS` (domyślnie 2700 s = 45 min).

```bash
# 1. Instalacja Wranglera (globalnie lub przez npx)
npm install -g wrangler
wrangler login

# 2. (Jednorazowo) utwórz namespace KV i wklej jego id do wrangler.jsonc
wrangler kv namespace create EVENTS_KV

# 3. Sekret do ręcznego wywołania /api/refresh
#    (bez niego endpoint refresh jest wyłączony; /api/events i automatyczne odświeżanie działają dalej)
wrangler secret put ADMIN_TOKEN

# 4. Deploy Workera (panel z katalogu site/ jest też serwowany przez Workera)
wrangler deploy

# 5. Ręczne odświeżenie KV po stronie Workera
curl -X POST https://miasto-rozmow-api.autodrogeria.workers.dev/api/refresh \
  -H "Authorization: Bearer TWOJ_ADMIN_TOKEN"

# 6. Deploy panelu na Cloudflare Pages
wrangler pages deploy site --project-name miasto-rozmow --branch main
```

Uwaga: przeglądarkowy panel na Pages woła API pod adresem z `site/config.js` (`apiBase`). Jeśli zmienisz nazwę Workera lub domenę, zaktualizuj `site/config.js`, `site/_headers`, CSP w `worker/src/index.js` oraz stałe w `scripts/build_site.py`, a potem uruchom `python scripts/build_site.py`.

### Zmienne i sekrety

| Nazwa | Gdzie | Opis |
|---|---|---|
| `EVENTS_KV` | binding KV w `wrangler.jsonc` | najświeższa migawka wydarzeń |
| `DATA_SOURCE_URL` | `vars` w `wrangler.jsonc` | adres `data/events.json` na GitHub raw |
| `REVALIDATE_SECONDS` | `vars` w `wrangler.jsonc` | po ilu sekundach `/api/events` ma sprawdzić świeży JSON w GitHubie (min. 300, domyślnie 2700) |
| `ADMIN_TOKEN` | sekret Workera | Bearer token do `POST /api/refresh` |

Opcjonalnie, jeśli konto Cloudflare ma wolny trigger cron, można w `wrangler.jsonc` dodać:

```jsonc
"triggers": { "crons": ["41 * * * *"] }
```

Wtedy Worker będzie dodatkowo odświeżał KV co godzinę przez handler `scheduled`.

## API

| Metoda | Ścieżka | Opis |
|---|---|---|
| `GET` | `/api/events` | pełna migawka JSON (wydarzenia, źródła, statystyki); źródło: KV → GitHub → snapshot; nagłówki `X-Data-Origin`, `X-Data-Generated-At`, cache 5 min, CORS `*` |
| `GET` | `/api/health` | status usługi, liczba wydarzeń w KV, data generowania, `kv_stored_at` |
| `POST` | `/api/refresh` | ręczne pobranie danych z GitHuba do KV; wymaga `Authorization: Bearer <ADMIN_TOKEN>` |

Przykład rekordu wydarzenia:

```json
{
  "id": "luma-8f3c2a1b9d",
  "title": "Warsaw Singularity #1",
  "url": "https://luma.com/2y4covr4",
  "source": "luma",
  "source_label": "Luma",
  "start": "2027-01-13T18:30:00+01:00",
  "end": "2027-01-13T21:30:00+01:00",
  "date": "2027-01-13",
  "all_day": false,
  "time_text": "18:30",
  "venue": "Oddział PKO Banku Polskiego",
  "address": "Oddział PKO Banku Polskiego, Marszałkowska 100/102, 00-026 Warszawa, Polska",
  "city": "Warszawa",
  "format": "stacjonarne",
  "is_free": true,
  "price_note": "Wstęp wolny · rejestracja u organizatora",
  "description": "…",
  "organizer": "Warsaw Singularity",
  "audiences": ["ai"],
  "topics": ["AI"],
  "language": "en"
}
```

## Automatyzacja

- [`.github/workflows/refresh.yml`](.github/workflows/refresh.yml) — **raz na dobę o 17:00 czasu warszawskiego** + ręczne uruchomienie: testy, budowa migawki, `scripts/build_site.py`, commit zmian do `data/events.json`, `site/data/events.json` i `space/`. Ponieważ cron GitHuba działa w UTC, workflow ma dwa wpisy (15:00 UTC latem, 16:00 UTC zimą), a job `gate` przepuszcza tylko ten właściwy dla aktualnego przesunięcia strefy `Europe/Warsaw`. Jeśli w repozytorium ustawisz sekret `HF_TOKEN`, workflow dodatkowo wgra kopię na Hugging Face.
- [`.github/workflows/ci.yml`](.github/workflows/ci.yml) — testy jednostkowe, składnia JS oraz sprawdzenie, czy kopia w `space/` jest zsynchronizowana.
- **Cloudflare Worker** — odświeżanie „leniwie” (`REVALIDATE_SECONDS` = 45 min): pierwsze `/api/events` po tym czasie pobiera świeży JSON z GitHuba do KV, bez potrzeby cronu i ponownego deployu Pages.

### Aktualizacja Space'a na Hugging Face

```bash
python scripts/build_site.py
hf upload adegier/miasto-rozmow space --repo-type space \
  --commit-message "chore(data): aktualizacja panelu"
```

## Struktura repozytorium

```text
.
├── aggregator/                 # Python: pobieranie, normalizacja, klasyfikacja
│   ├── build.py                # CLI: python -m aggregator.build
│   ├── pipeline.py             # orkiestracja źródeł, fallback, statystyki
│   ├── events.py               # model wydarzenia, deduplikacja
│   ├── normalize.py            # słowniki i klasyfikacja odbiorców
│   ├── dates.py / http.py
│   └── sources/                # luma, meetup, crossweb, waw4free, ngo, smolna, kulturalnie
├── data/events.json            # kanoniczna migawka danych (commitowana)
├── site/                       # panel: HTML/CSS/JS + config.js + migawka
├── worker/src/index.js         # Cloudflare Worker: API, odświeżanie KV, nagłówki, fallback
├── wrangler.jsonc              # konfiguracja Workera, KV i assets (bez cronu)
├── space/                      # wygenerowana kopia Static Space dla Hugging Face
├── scripts/
│   ├── build_site.py           # buduje site/data i space/
│   └── make_og.py              # generuje site/og-image.png
├── tests/                      # testy unittest
├── research/                   # raporty z live-researchu źródeł
├── docs/                       # zrzuty ekranu do README
└── .github/                    # workflow, szablony zgłoszeń
```

## Ograniczenia i dobre praktyki

- Źródła są **publiczne, ale nieoficjalne** (Luma, Meetup, HTML Crossweb/Waw4free/NGO.pl). Ich struktura może się zmienić; wtedy źródło zostaje oznaczone jako chwilowo niedostępne, a panel korzysta z ostatniej migawki.
- **Zawsze sprawdzaj szczegóły u organizatora** — godziny, miejsce i zasady rejestracji mogą się zmienić po publikacji migawki.
- Wydarzenia wielodniowe, których data rozpoczęcia już minęła (np. trwające wystawy czy kursy), są pomijane — panel pokazuje wydarzenia z datą rozpoczęcia od dziś.
- Serwisy takie jak Waw4free publikują też wydarzenia „tanie”; do panelu trafiają wyłącznie te oznaczone jako bezpłatne (lub z dobrowolną zrzutką, co jest oznaczone w opisie ceny).
- Jeśli jesteś organizatorem i nie chcesz, aby Twoje wydarzenie było agregowane, napisz zgłoszenie w Issues — usuniemy wpis i dodamy wyjątek w źródle.

## Współpraca

Najłatwiej pomóc, zgłaszając wydarzenie lub błąd przez [Issues](https://github.com/adgr3/miasto-rozmow/issues/new/choose). Kod: fork → branch → `python -m unittest discover -s tests` → Pull Request.

Nowe źródło dodajesz w trzech krokach:

1. utwórz `aggregator/sources/<id>.py` z funkcją `fetch(session, previous_events) -> FetchResult`,
2. dopisz metadane w `aggregator/sources/__init__.py` oraz (jeśli trzeba) etykietę i priorytet w `aggregator/events.py`,
3. dodaj test lub uruchom `python -m aggregator.build --only <id> --output data/events.json`.

## Licencja

Kod na licencji [MIT](LICENSE). Dane pochodzą z publicznie dostępnych stron ich właścicieli — przed użyciem komercyjnym lub masowym sprawdź regulaminy i robots.txt poszczególnych serwisów.
