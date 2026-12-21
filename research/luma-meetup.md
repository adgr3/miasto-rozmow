# Źródła danych: lu.ma / luma.com oraz meetup.com (Warszawa)

Data testów: 2026-12-21. Środowisko: Windows, PowerShell, `curl.exe`, Python 3.12 (`urllib`).
Wszystkie endpointy poniżej zostały sprawdzone na żywo. Nic nie zostało wymyślone; przy każdym źródle podaję realny wynik.

Uwaga ogólna: `lu.ma` przekierowuje na `luma.com` (przekierowanie HTTP, finalnie 200), a API działa pod `api.lu.ma`. `luma.com` i `lu.ma` to ta sama usługa.

---

## 1. lu.ma / luma.com

### 1.1 Co działa

API to wewnętrzne JSON API aplikacji webowej (bez dokumentacji, bez klucza, bez logowania dla publicznych danych). Odpowiedzi mają `Content-Type: application/json`.

| Endpoint | Przykład działającego URL-a | Wynik |
|---|---|---|
| Strona miasta (HTML) | `https://luma.com/warsaw` | 200, w HTML `__NEXT_DATA__` z 7 wydarzeniami |
| Miasto → `api_id` | `https://api.lu.ma/discover/get-place?slug=warsaw` | 200, `place.api_id = discplace-PTcuEQVHuySJe8N` |
| Lista wydarzeń miasta | `https://api.lu.ma/discover/get-paginated-events?discover_place_api_id=discplace-PTcuEQVHuySJe8N&pagination_limit=25` | 200, `entries` + `has_more` + `next_cursor` |
| Szukanie w mieście | `...&query=AI` (ten sam endpoint) | 200, 19 wydarzeń (więcej niż na stronie miasta!) |
| Szukanie globalne | `https://api.lu.ma/discover/get-paginated-events?query=AI%20Warsaw&pagination_limit=5` | 200, wyniki z Warszawy |
| Kalendarze miasta | `https://api.lu.ma/discover/get-calendars?discover_place_api_id=discplace-PTcuEQVHuySJe8N` | 200, obecnie `{"calendars": []}` |
| Wydarzenia kalendarza | `https://api.lu.ma/calendar/get-items?calendar_api_id=cal-dMYUzzZClZBVxM9&period=future&pagination_limit=10` | 200, lista wydarzeń + `ticket_info` |
| Szczegóły wydarzenia | `https://api.lu.ma/event/get?event_api_id=evt-qkRrve6zV37kpaU` | 200, pełny opis, bilety, FAQ, kategorie |

Działające parametry `discover/get-paginated-events`:
- `discover_place_api_id` – ogranicza do miasta (Warszawa: `discplace-PTcuEQVHuySJe8N`),
- `query` – wyszukiwanie tekstowe (dopasowanie zgrubne: zapytanie `agent` zwraca wydarzenia, których nazwa nie zawiera tego słowa),
- `pagination_limit` – przetestowane do 100,
- `pagination_cursor` – wartość `next_cursor` z poprzedniej odpowiedzi (przetestowane: strona 2 działa).

Strona miasta pokazuje tylko 7 wydarzeń (tabela: Sylwestrowy kurs tańca, Warsaw Supper Club, Warsaw Creative Club, GTM Warsaw #1, Warsaw Singularity #1, Warsaw Creative Club x Mindspace, OMARCHY WARSAW #3), ale wyszukiwanie `query=AI` zwraca 19 wydarzeń z Warszawy – czyli strona miasta jest subiektywnym wyborem, a pełniejsza lista jest przez `query`.

Liczby z przetestowanych zapytań (`discover_place_api_id=discplace-PTcuEQVHuySJe8N`):

| `query` | Liczba wydarzeń |
|---|---|
| (brak) | 7 |
| `AI` | 19 |
| `machine learning` | 16 |
| `agent` | 6 |
| `sztuczna` | 4 |
| `LLM` | 1 |

### 1.2 Struktura odpowiedzi (skrócona, prawdziwa)

```json
{
  "entries": [
    {
      "api_id": "evt-qkRrve6zV37kpaU",
      "event": {
        "name": "Warsaw Singularity #1",
        "start_at": "2027-01-13T17:30:00.000Z",
        "end_at": "2027-01-13T20:30:00.000Z",
        "timezone": "Europe/Warsaw",
        "url": "2y4covr4",
        "location_type": "offline",
        "geo_address_info": {
          "city": "Warszawa",
          "country_code": "PL",
          "sublocality": "Śródmieście Północne",
          "full_address": "PKO Bank Polski, Marszałkowska 100/102, 00-026 Warszawa, Poland"
        },
        "coordinate": {"latitude": 52.2304239, "longitude": 21.0122346}
      },
      "calendar": {"api_id": "cal-dMYUzzZClZBVxM9", "name": "Warsaw Singularity", "slug": "warsawsingularity", "is_personal": false},
      "hosts": [{"name": "Piotr Zientara", "username": "sheriff"}],
      "guest_count": 44,
      "ticket_info": {"price": null, "is_free": true, "require_approval": true}
    }
  ],
  "has_more": false,
  "next_cursor": "..."
}
```

Kluczowe pola dla agregatora:
- `event.url` → link publiczny `https://luma.com/<url>` (np. `https://luma.com/2y4covr4`),
- `event.start_at` / `end_at` → UTC ISO 8601; strefa w `event.timezone`,
- `ticket_info.is_free` (bool) oraz `ticket_info.price = {cents, currency}`,
- `calendar.api_id` + `calendar.slug` → identyfikator społeczności,
- `hosts[].name`, `guest_count`, `geo_address_info.city`, `country_code`.

### 1.3 Przykłady prawdziwych wydarzeń AI w Warszawie (luma.com)

Czasy lokalne Europe/Warsaw (UTC+1 zimą).

| Wydarzenie | Data | Link | Organizator / kalendarz | Darmowe |
|---|---|---|---|---|
| Warsaw Singularity #1 | 2027-01-13 18:30 | https://luma.com/2y4covr4 | Warsaw Singularity (Piotr Zientara) | tak |
| AI Builders Warsaw - Jan 13 | 2027-01-13 18:00 | https://luma.com/waw-jan13 | AI Builders | tak |
| GTM Warsaw #1 | 2027-01-13 18:00 | https://luma.com/yhguhuxd | GTM Warsaw | tak |
| Projekt „Wieża Kontrolna”: agenci AI w zakupach i finansach | 2027-01-13 09:00 | https://luma.com/60hjxxjz | AICONIC | tak |
| AI Founders #4 | 2027-01-07 15:00 | https://luma.com/54xk5uhf | Michał Parkoła | tak |
| CreativeTech Poland Meetup_09 - How is AI used in film? | 2027-02-16 18:00 | https://luma.com/suvaot8j | CreativeTech Poland | tak |
| Warsaw Creative Club: Best Of Bon Iver Listening Session | 2027-01-07 19:00 | https://luma.com/ejit7b2y | Warsaw Creative Club | nie (60 PLN) |

Przykładowe kalendarze warszawskich społeczności (wyciągnięte z odpowiedzi API; używać przez `calendar/get-items`):

| Kalendarz | `slug` | `api_id` |
|---|---|---|
| Warsaw Singularity | `warsawsingularity` | `cal-dMYUzzZClZBVxM9` |
| AI Builders | `ai-builders` | `cal-cIL2FvDfGyDzLLI` |
| CreativeTech Poland | `creativetechpoland` | `cal-sqhi38PXn8DF9l9` |
| Kolektyw3 | `kolektyw3` | `cal-5AhMpeBeMjFbgz6` |
| INCEPTI | `incepti` | `cal-1dfptVKeF9Y1YWj` |
| AICONIC | (brak) | `cal-1JiY6olA4pWLbTP` |
| Chief of Staff Network Event Calendar | `chiefofstaffevents` | `cal-9Z75SHNwmRJPyWb` |

### 1.4 Ograniczenia lu.ma

- **Brak oficjalnej dokumentacji API** – to API wewnętrzne aplikacji; może się zmienić bez ostrzeżenia.
- **Cloudflare** przed API (`Server: cloudflare`), ale bez challenge przy normalnym ruchu.
- **Brak nagłówków CORS** (`Access-Control-Allow-Origin` nie występuje nawet z `Origin`) – nie da się wołać z przeglądarki; tylko backend/Worker.
- **Brak limitu, który udało się wywołać**: 10 szybkich zapytań z rzędu → 10×200. Mimo to zalecana kultura: 1 zapytanie/s, cache 15–30 min, backoff na 429/403.
- **Jeden słownik miasta**: `get-place?slug=warsaw` działa; `pruszkow`, `piaseczno`, `mazowieckie` → 404; `warszawa` → 400. Dla okolic trzeba filtrować po `geo_address_info` lub szukać globalnie.
- **Kalendarze nie są ograniczone do miasta**: np. `cal-cIL2FvDfGyDzLLI` (AI Builders) zawiera wydarzenia z Berlina, Londynu, Barcelony itd. – trzeba filtrować `geo_address_info.city` / `country_code`.
- **Wydarzenia online** mają `location_type: online` i mogą nie mieć miasta – decyzja polityki agregatora.
- **Brak RSS/iCal** na luma.com: `https://luma.com/warsawsingularity/rss` i `/ical` zwracają 200, ale to SPA HTML, nie feed.
- `https://luma.com/warsaw/ai` itp. nie są osobnymi kategoriami – SSR zwraca tę samą stronę miasta (weryfikowane: ten sam `__NEXT_DATA__`).

---

## 2. meetup.com

### 2.1 Co NIE działa (bez logowania / klucza)

| Próba | Wynik |
|---|---|
| `POST https://www.meetup.com/gql2` z zapytaniem GraphQL | **HTTP 403** (również z anonimowymi cookies `MEETUP_BROWSER_ID`, `SIFT_SESSION_ID` uzyskanymi z /find) |
| `https://api.meetup.com/warsaw-enterprise-ai/events` | 404 (wymaga OAuth/klucza API) |
| Paginacja przez URL: `/find/?...&page=2` lub `&cursor=MTI=` | Parametry ignorowane – SSR zwraca tę samą pierwszą stronę |
| GraphQL persisted queries | nie testowane dalej – endpoint odrzuca bez sesji |

### 2.2 Co działa (publiczny HTML)

| Źródło | URL | Uwagi |
|---|---|---|
| Wyszukiwarka wydarzeń | `https://www.meetup.com/find/?keywords=AI&location=pl--Warsaw&source=EVENTS` | 200, dane w `__NEXT_DATA__` → `props.pageProps.__APOLLO_STATE__` |
| Wyszukiwarka grup | `https://www.meetup.com/find/?keywords=AI&location=pl--Warsaw&source=GROUPS` | 200, 15 grup AI/tech w Warszawie |
| Strona grupy | `https://www.meetup.com/warsaw-enterprise-ai/events/` | 200, nadchodzące i przeszłe wydarzenia |
| Strona wydarzenia | `https://www.meetup.com/warsaw-enterprise-ai/events/317772545/` | 200, pełne dane + JSON-LD `schema.org/Event` |
| RSS grupy | `https://www.meetup.com/warsaw-enterprise-ai/events/rss/` | 200, `application/rss+xml`, tylko nadchodzące, max 10 |
| iCal grupy | `https://www.meetup.com/warsaw-enterprise-ai/events/ical/` | 200, `text/calendar`, nadchodzące wydarzenia |
| Tematy (topics) | `https://www.meetup.com/topics/artificial-intelligence/` | 200; wersja z `/pl/warsaw/` zwraca tylko szkielet bez danych |

Struktura HTML: standardowy Next.js. Parsowanie:

```python
import re, json
html = ...  # odpowiedź HTTP
m = re.search(r'__NEXT_DATA__" type="application/json">(.*?)</script>', html, re.S)
data = json.loads(m.group(1))
apollo = data['props']['pageProps'].get('__APOLLO_STATE__') or {}
```

W `__APOLLO_STATE__` dane są znormalizowane (Apollo cache). Wyszukiwarka wydarzeń siedzi pod kluczem `ROOT_QUERY["eventSearch:{...}"]`:

```json
{
  "totalCount": 15,
  "pageInfo": {"hasNextPage": true, "endCursor": "MTI="},
  "edges": [{"node": {"__ref": "Event:317712742"}}]
}
```

Następnie `apollo["Event:317712742"]` zawiera m.in.:

```json
{
  "title": "AI Anonymous",
  "dateTime": "2026-12-31T19:00:00+01:00",
  "eventUrl": "https://www.meetup.com/warsawinternational/events/317712742/",
  "group": {"__ref": "Group:36392455"},
  "feeSettings": null,
  "rsvpState": "JOIN_OPEN",
  "eventType": "PHYSICAL"
}
```

- `feeSettings == null` → wydarzenie darmowe (sprawdzone na darmowych i płatnych),
- `feeSettings` dla płatnego: `{"__typename": "EventFeeSettings", "accepts": "PAYPAL", "currency": "EUR", "amount": 99}`.

### 2.3 Przykłady prawdziwych wydarzeń AI w Warszawie (meetup.com)

| Wydarzenie | Data | Link | Grupa | Darmowe |
|---|---|---|---|---|
| AI Anonymous | 2026-12-31 19:00 | https://www.meetup.com/warsawinternational/events/317712742/ | Warsaw International | tak |
| From AI-Assisted Migration to Conversational Analytics with Snowflake | 2027-01-07 15:00 | https://www.meetup.com/warsaw-enterprise-ai/events/317772545/ | Warsaw Enterprise AI | tak (online) |
| AI Now Polska Webinar #9 | 2027-01-19 11:00 | https://www.meetup.com/ainow-polska/events/317832370/ | AI Now Polska | tak |
| Kong Konnect 2027: Platform Roadmap & Vision | 2027-01-07 17:00 | https://www.meetup.com/kong-warsaw/events/317749490/ | Kong Warsaw | tak |
| Warsaw Exclusive New Year's Eve Pub Crawl | 2026-12-31 20:30 | https://www.meetup.com/be-original-tours-exclusive-tours-across-europe/events/317282919/ | Be Original Tours | nie (99 EUR) |

### 2.4 Grupy AI/tech w Warszawie znalezione przez `source=GROUPS`

- Machine Learning Warsaw – https://www.meetup.com/Machine-Learning-Warsaw
- Generative AI universe – https://www.meetup.com/generative-ai-universe
- AI Now Polska – https://www.meetup.com/ainow-polska
- IBM Developer Poland – https://www.meetup.com/IBM-Developer-Warsaw
- AI builders Warsaw – https://www.meetup.com/ai-builders-warsaw
- Warsaw Enterprise AI – https://www.meetup.com/warsaw-enterprise-ai
- Warsaw AI Engineering – https://www.meetup.com/warsaw-ai-engineering
- Claude Community Warsaw – https://www.meetup.com/claude-community-warsaw
- Andersen IT Community | Warsaw – https://www.meetup.com/andersen-it-community-warsaw
- Warsaw AI – https://www.meetup.com/warsaw-ai-ml
- LFDT Poland – https://www.meetup.com/lfdt-poland
- Kong Warsaw – https://www.meetup.com/kong-warsaw
- Mindstone Warsaw AI Community – https://www.meetup.com/mindstone-warsaw-ai-community
- Warsaw Cyber Security for Control Systems – https://www.meetup.com/Warsaw-Cyber-Security-for-Control-Systems
- Platform Engineers Poland – https://www.meetup.com/platform-engineers-poland

### 2.5 Ograniczenia Meetup

- **`robots.txt` blokuje** m.in. `/gql*`, `/api`, `*/events/rss/*`, `*/calendar/*rss*`; strony `/find/`, grup i wydarzeń nie są blokowane. RSS mimo działania jest formalnie na liście Disallow – bezpieczniej używać HTML stron grup.
- **SSR daje tylko pierwszą stronę** wyników (ok. 12 pozycji); brak paginacji przez URL.
- **Wyszukiwarka jest fuzzy**: `keywords=AI` zwraca też planszówki, klub filozoficzny czy kurs angielskiego. Trzeba filtrować po tytule/opisie lub po liście grup.
- **Brak topiców na liście wyników** (są dopiero na stronie pojedynczego wydarzenia, np. `Artificial Intelligence`, `Machine Learning`).
- **Brak stabilnego API** – wszystko opiera się na wewnętrznym formacie Apollo cache w HTML, który może się zmienić.
- Rate limit nie został wywołany przy kilkunastu zapytaniach, ale nie ma oficjalnych gwarancji.

---

## 3. Rekomendowana integracja

### Python (worker lub skrypt)

```python
import json, re, time, urllib.request, urllib.parse

UA = {"User-Agent": "MiastoRozmowBot/0.1 (kontakt: twoj@email)"}

def get_json(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode())

def get_html(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode("utf-8", "replace")

# lu.ma: miasto + zapytania + kalendarze
PLACE = "discplace-PTcuEQVHuySJe8N"
seen = {}
for q in ["AI", "LLM", "agent", "machine learning", "sztuczna"]:
    url = ("https://api.lu.ma/discover/get-paginated-events"
           f"?discover_place_api_id={PLACE}&query={urllib.parse.quote(q)}&pagination_limit=100")
    for e in get_json(url).get("entries", []):
        if e.get("ticket_info", {}).get("is_free"):
            seen[e["event"]["api_id"]] = e
    time.sleep(1)

# meetup: HTML -> __NEXT_DATA__ -> Apollo
def meetup_events(find_url):
    html = get_html(find_url)
    m = re.search(r'__NEXT_DATA__" type="application/json">(.*?)</script>', html, re.S)
    apollo = json.loads(m.group(1))["props"]["pageProps"].get("__APOLLO_STATE__") or {}
    for key, val in apollo.get("ROOT_QUERY", {}).items():
        if key.startswith("eventSearch"):
            for edge in (val or {}).get("edges", []):
                ev = apollo.get(edge["node"]["__ref"], {})
                if ev.get("feeSettings") is None:
                    yield ev
```

### Cloudflare Worker

- Cron Trigger co 30–60 min; `fetch()` do `api.lu.ma` i `www.meetup.com` (server-side, więc brak problemu CORS).
- Deduplikacja po `evt-...` (luma) i `eventUrl`/`Event:id` (Meetup).
- Cache w KV/R2: surowe JSON-y + znormalizowana lista; TTL 15–30 min.
- Backoff przy 403/429; User-Agent z nazwą i kontaktem; max 1 żądanie/s.
- Normalizacja do wspólnego schematu: `id, source, title, start, end, url, city, venue, organizer, is_free, price, description`.
- Filtrowanie: data ≥ teraz, `country_code == PL` lub `city` w {Warszawa, Warsaw, okoliczne}, `is_free == true` (lub pokazywanie płatnych z ceną).

Kolejność źródeł:
1. `api.lu.ma/discover/get-paginated-events` (miasto + query) – najlepszy stosunek ilości danych do wysiłku.
2. `api.lu.ma/calendar/get-items` dla ręcznie utrzymywanej listy kalendarzy AI (uzupełnia luki, ale wymaga geo-filtra).
3. Meetup `/find/` HTML + strony grup AI (15 grup) – uzupełnienie; RSS/iCal tylko jako opcja po analizie robots.txt.
4. `api.lu.ma/event/get` – tylko dla wybranych wydarzeń (pełny opis).

---

## 4. Ocena przydatności źródeł

| Źródło | Dostęp bez klucza? | Stabilność | Przydatność |
|---|---|---|---|
| `api.lu.ma/discover/get-paginated-events` | tak | średnia (nieoficjalne API) | ★★★★★ |
| `api.lu.ma/calendar/get-items` | tak | średnia | ★★★★★ (znane kalendarze) |
| `api.lu.ma/event/get` | tak | średnia | ★★★★ |
| `luma.com/warsaw` HTML (`__NEXT_DATA__`) | tak | średnia | ★★★ (fallback) |
| Meetup `/find/` HTML | tak | średnia (Apollo cache) | ★★★★ |
| Meetup strony grup `/events/` | tak | średnia | ★★★★ |
| Meetup strona wydarzenia (JSON-LD) | tak | średnia | ★★★ |
| Meetup RSS/iCal grup | tak | dobra, ale RSS blokowany przez robots | ★★ |
| Meetup `gql2` | **nie** (403) | – | ✗ |
| `api.meetup.com` | **nie** (OAuth) | – | ✗ |
| luma.com RSS/iCal | **nie istnieje** | – | ✗ |

---

## 5. Podsumowanie

- **lu.ma/luma.com: najlepsze źródło.** `https://api.lu.ma/discover/get-paginated-events?discover_place_api_id=discplace-PTcuEQVHuySJe8N&query=AI&pagination_limit=100` zwraca 19 warszawskich wydarzeń AI z `ticket_info.is_free`, datami UTC, linkami `https://luma.com/<url>`, kalendarzem i hostami. Bez klucza, bez logowania, bez widocznego rate limitu (ale brak CORS – tylko backend).
- **meetup.com: działa tylko publiczny HTML.** GraphQL (`gql2`) zwraca 403, a `api.meetup.com` wymaga OAuth. Można parsować `__NEXT_DATA__` → `__APOLLO_STATE__` ze stron `/find/?keywords=...&location=pl--Warsaw&source=EVENTS|GROUPS`, stron grup i wydarzeń (JSON-LD). Tylko pierwsza strona wyników, fuzzy trafność, brak topiców na listach.
- Rekomendacja: agregować głównie z lu.ma (miasto + seria zapytań + lista kalendarzy), a Meetup traktować jako uzupełnienie przez listę 15 sprawdzonych grup AI i strony grup, z filtrem `feeSettings == null` i datą ≥ teraz.
