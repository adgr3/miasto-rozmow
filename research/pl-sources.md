# Źródła wydarzeń w Warszawie – research praktyczny

**Data weryfikacji:** 2026-12-21
**Zakres:** publiczne, bezpłatne źródła danych (bez klucza API, bez logowania) dla agregatora darmowych wydarzeń AI oraz wydarzeń dla przedsiębiorców, NGO i miłośników Warszawy.
**Metoda:** każde źródło sprawdzone na żywo (`curl.exe`, Python `urllib`, webfetch). Nie logowałem się do żadnego serwisu i nie instalowałem płatnych usług.

## Podsumowanie

| Źródło | Co daje | Format | Ocena dla agregatora |
|---|---|---|---|
| **crossweb.pl** | wydarzenia IT/AI/startup/warszawa | RSS + HTML + JSON-LD | ⭐⭐⭐⭐⭐ (AI, ale filtr „bezpłatne” wymaga wejścia w szczegóły) |
| **waw4free.pl** | darmowe wydarzenia w Warszawie (kultura, spacery, wykłady, spotkania) | tylko HTML | ⭐⭐⭐⭐⭐ (najlepsze dla miłośników Warszawy; brak RSS) |
| kultura.um.warszawa.pl | oficjalny kalendarz kultury miasta | CSV export + HTML | ⭐⭐⭐⭐ (dużo danych, brak ceny) |
| kulturalnie.waw.pl | kultura warszawska, filtr „bezpłatne” | HTML + JSON-LD | ⭐⭐⭐⭐ |
| wydarzenia.ngo.pl/warszawa | szkolenia i wydarzenia dla NGO | HTML | ⭐⭐⭐ (mieszane płatne/bezpłatne) |
| biznes.um.warszawa.pl/kalendarz | bezpłatne szkolenia Centrum Przedsiębiorczości Smolna | HTML | ⭐⭐⭐⭐ (przedsiębiorcy) |
| Eventbrite (Warszawa, free) | wydarzenia bezpłatne, w tym AI/biznes | HTML + JSON-LD | ⭐⭐⭐ (API wymaga tokenu) |
| Luma (lu.ma/warsaw) | wydarzenia AI/tech/biznes | HTML + `__NEXT_DATA__` | ⭐⭐⭐ (mała objętość) |

**Rekomendacja:** rdzeń agregatora oprzeć na **crossweb.pl (AI)** + **waw4free.pl (Warszawa/kultura)**. Dla pozostałych grup dodać sześć źródeł: **kultura.um.warszawa.pl**, **kulturalnie.waw.pl**, **wydarzenia.ngo.pl/warszawa**, **biznes.um.warszawa.pl/kalendarz**, **Eventbrite free-events** i **Luma Warsaw**.

---

## 1. crossweb.pl

### Działające URL-e

| Przeznaczenie | URL |
|---|---|
| Strona główna | `https://crossweb.pl/` |
| Wydarzenia Warszawa | `https://crossweb.pl/wydarzenia/warszawa/` |
| Wydarzenia AI/ML | `https://crossweb.pl/wydarzenia/aiml/` |
| **RSS Warszawa** | `https://crossweb.pl/rss/wydarzenia/warszawa/` |
| **RSS AI/ML** | `https://crossweb.pl/rss/wydarzenia/aiml/` |
| **RSS Warszawa + AI/ML** | `https://crossweb.pl/rss/wydarzenia/warszawa/aiml/` |
| RSS wszystkie wydarzenia | `https://crossweb.pl/rss/wydarzenia/` |
| Sitemap | `https://crossweb.pl/sitemaps/sitemap.xml` |

Kombinacja miasta i tematu w RSS działa – to najwygodniejszy endpoint dla tego projektu.

### Przykładowa odpowiedź (RSS)

```xml
<rss version="2.0"><channel>
  <title>Crossweb - Warszawa/AI/ML</title>
  <item>
    <title>AI Anonymous</title>
    <link>https://crossweb.pl/wydarzenia/ai-anonymous-28-styczen-2027/?utm_source=rss&amp;utm_medium=rss</link>
    <pubDate>Thu, 28 Jan 2027 19:00:00 +0100</pubDate>
  </item>
  ...
</channel></rss>
```

### Prawdziwe przykłady wydarzeń

- **AI Anonymous** – 28.01.2027, 19:00, Kolektyw3 by ETHWarsaw, ul. Koszykowa 54, Warszawa. Na stronie wydarzenia widnieje „Wydarzenie bezpłatne”. URL: `https://crossweb.pl/wydarzenia/ai-anonymous-28-styczen-2027/`
- **Data & AI Warsaw Tech Summit 2027** – 21.04.2027 (RSS AI/ML). To konferencja, więc trzeba sprawdzić cenę w szczegółach.
- **AI Testing Conference 2027** – 28.01.2027 (RSS AI/ML).
- **AI Salon Gdańsk #3** – 12.01.2027, Trójmiasto, „Bezpłatne” (przykład, że RSS obejmuje też wydarzenia bezpłatne poza Warszawą, jeśli nie użyjemy filtra miasta).

### Ograniczenia

- **Brak ICAL/ICS**: `https://crossweb.pl/ical/wydarzenia/warszawa/` zwraca `302` na `/404`, a na stronie wydarzenia jest tylko link do Google Calendar.
- RSS zawiera tylko `title`, `link`, `description`, `pubDate` – **bez lokalizacji i ceny**. Cenę i miejsce trzeba dobrać ze strony szczegółów (JSON-LD `Event` ma `location`, ale nie ma `offers`; informacja „Wydarzenie bezpłatne” jest w treści HTML).
- RSS miesza wydarzenia bezpłatne i płatne (np. „HR Full Stack” jest oznaczone jako „Płatne”).
- **Cloudflare**: `curl.exe` z minimalnym UA `Mozilla/5.0` dostał challenge „Just a moment…”, natomiast Python `urllib` z pełnym UA przeglądarki i nagłówkiem `Accept: application/rss+xml` dostał `200 application/rss+xml`. Zalecane pełne nagłówki przeglądarki i retry.
- Opisy w RSS mają podwójnie zakodowany HTML (`&amp;lt;p&amp;gt;`), trzeba je czyścić.
- `robots.txt` zezwala na `/`, ale dla GPTBot/ClaudeBot ustawia `Crawl-delay: 30` – należy odpytywać rzadko (raz dziennie wystarczy).

### Integracja z Pythonem

```python
import requests, feedparser, json, re
from bs4 import BeautifulSoup

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/131.0 Safari/537.36",
    "Accept": "application/rss+xml,application/xml;q=0.9,text/html;q=0.8",
    "Accept-Language": "pl-PL,pl;q=0.9",
}
r = requests.get("https://crossweb.pl/rss/wydarzenia/warszawa/aiml/", headers=HEADERS, timeout=30)
feed = feedparser.parse(r.content)

def event_details(url):
    soup = BeautifulSoup(requests.get(url, headers=HEADERS, timeout=30).text, "lxml")
    is_free = "Wydarzenie bezpłatne" in soup.get_text(" ", strip=True)
    for s in soup.select('script[type="application/ld+json"]'):
        try:
            d = json.loads(s.string)
        except (TypeError, json.JSONDecodeError):
            continue
        if isinstance(d, dict) and d.get("@type") == "Event":
            return {"free": is_free, "start": d.get("startDate"), "place": d.get("location")}
    return {"free": is_free}

for item in feed.entries:
    details = event_details(item.link)  # tylko dla nowych URL-i, z cache
```

Praktycznie: pobierać RSS, a szczegóły tylko dla nowych URL-i (cache), żeby nie nadwyrężać limitów.

---

## 2. waw4free.pl

### Działające URL-e

| Przeznaczenie | URL |
|---|---|
| Strona główna | `https://waw4free.pl/` |
| Spacery / rower | `https://waw4free.pl/warszawa-darmowe-spacery` |
| Spotkania | `https://waw4free.pl/warszawa-darmowe-spotkania` |
| Warsztaty / szkolenia | `https://waw4free.pl/warszawa-darmowe-warsztaty` |
| Wykłady / prelekcje | `https://waw4free.pl/warszawa-darmowe-wyklady` |
| Wystawy | `https://waw4free.pl/warszawa-darmowe-wystawy` |
| Inne kategorie | `warszawa-darmowe-imprezy`, `-koncerty`, `-filmy`, `-teatr`, `-sport`, `-targi`, `-slajdowiska`, `-standup`, `-inne`, `warszawa-za-darmo-online`, `warszawa-darmowe-angielskie`, `warszawa-darmowe-ukrainskie` |
| Archiwum dnia | `https://waw4free.pl/warszawa-wydarzenia-2026-12-26` |
| Dzielnice | np. `https://waw4free.pl/warszawa-za-darmo-mokotow`, `-srodmiescie`, `-wola`, `-okolice` |
| Wyszukiwarka | `https://waw4free.pl/?wyszukaj=AI` (parametr `wyszukaj`) |
| Sitemap | `https://waw4free.pl/sitemapindex.xml` |
| RSS | `https://waw4free.pl/rss` – **strona mówi: „Aktualnie kanały RSS waw4free są niedostępne.”** |

### Prawdziwe przykłady (zweryfikowane na listingach)

Dla miłośników Warszawy (kategoria spacery, 22–27.12.2026):
- **Bezpłatny spacer dla samotnych / samodzielnych mam z Mokotowa – Królikarnia** – 22.12.2026, 12:00, Mokotów.
- **Skarby Muzeum Narodowego w Warszawie cz. 2** – 22.12.2026, 16:15, Śródmieście.
- **Śladami niesamowitych wydarzeń. Spacer po Krakowskim Przedmieściu** – 26.12.2026, 12:00, Śródmieście.
- **Legendy Warszawskie. Spacer rodzinny z prezentami dla dzieci** – 27.12.2026, 12:00, Śródmieście.
- **Bagatelle. Ogrody królewskiego malarza. Spacer z przewodnikiem** – 27.12.2026, 12:00, Śródmieście.

Dla NGO / społeczności (kategoria spotkania i wykłady):
- **Muranowski Krąg Kobiet** – 21.12.2026, 17:30, Śródmieście.
- **Zrób z nami wegańskie kanapki dla Fundacji Daj Herbatę!** – 21.12.2026, 17:30, Śródmieście.
- **KARPIE I HARPIE PRZY RODZINNYM STOLE - czyli o świętach, które nie zawsze są takie jak w reklamach** – 21.12.2026, 19:00, online.

### Struktura HTML

```html
<div class="box">
  <div class="box-title">
    <a href="wydarzenie-163214-skarby-muzeum-narodowego-w-warszawie-cz-2">Skarby Muzeum Narodowego w Warszawie cz. 2</a>
  </div>
  <div class="box-data">
    <a href="warszawa-wydarzenia-2026-12-22">22.12.2026</a> (wtorek), 16:15,
    <a href="warszawa-za-darmo-mokotow">Mokotów</a>
  </div>
</div>
```

### Ograniczenia

- **Brak RSS i ICAL** – pozostaje scraping HTML.
- Strona jest stara technologicznie (nawet komunikat o IE8), ale stabilna i bez Cloudflare.
- W listingach wśród `div.box` zdarzają się **reklamy** (np. link do Facebook Marketplace „Krzesełko do karmienia… 50 zł”). Trzeba filtrować wyłącznie linki zaczynające się od `wydarzenie-`.
- Wyszukiwarka działa po podciągach (`AI` łapie „aikido”), więc do tematyki AI się nie nadaje; lepiej używać kategorii i filtrów daty/dzielnicy.
- Wszystkie wydarzenia są z założenia bezpłatne (to sens serwisu), co upraszcza filtrowanie.
- Daty w listingu są w formacie `dd.mm.rrrr` + nazwa dnia, godzina i dzielnica.

### Integracja z Pythonem

```python
from bs4 import BeautifulSoup
soup = BeautifulSoup(html, "lxml")
for box in soup.select("div.box"):
    a = box.select_one(".box-title a")
    if not a or not a["href"].startswith("wydarzenie-"):
        continue  # pomija reklamy
    title = a.get_text(strip=True)
    data = box.select_one(".box-data").get_text(" ", strip=True)
    url = "https://waw4free.pl/" + a["href"]
```

Kodowanie strony to **UTF-8** (mimo polskich znaków wyświetlanych czasem jako `�` w konsoli Windows – w pliku dane są poprawne).

---

## 3. Inne działające źródła

### 3.1. kultura.um.warszawa.pl (oficjalny kalendarz miasta)

- Kalendarz: `https://kultura.um.warszawa.pl/kalendarz`
- Paginacja: `?start=1&delta=50`
- **Eksport CSV** (zweryfikowany, 200, 34 wiersze łącznie z nagłówkiem = 33 wydarzenia):

```
https://kultura.um.warszawa.pl:443/kalendarz?p_p_id=SEARCH_EXPORT_RESULTS_PORTLET_INSTANCE_x0eg3AOUbuy4&p_p_lifecycle=2&p_p_state=normal&p_p_mode=view&p_p_resource_id=export&p_p_cacheability=cacheLevelPage&null
```

Przykładowe wiersze (nagłówek `Tytuł;Lokalizacja;Data;Url`):

```
Nie jesteśmy tu dla przyjemności – premiera w Teatrze Komedia;Teatr Komedia;09.01.2027 19:00;https://kultura.um.warszawa.pl/-/komedia-nie-dla-przyjemnosci-premiera
Oskarżony – premiera w Och-Teatrze;OCH-Teatr;28.01.2027 19:00;https://kultura.um.warszawa.pl/-/och-teatr-oskarzony-premiera
```

**Ograniczenia:** CSV nie zawiera ceny ani informacji „bezpłatne”; eksport zwraca bieżący listing (dodanie `start`/`delta` nie zmieniło liczby wierszy – nadal 34); część pozycji to wystawy „w trakcie”. Brak RSS. `robots.txt` blokuje tylko `/szukaj`.

**Integracja:** `csv.reader(..., delimiter=";")` z `encoding="utf-8-sig"`, data `dd.mm.rrrr HH:MM`, URL prowadzi do szczegółów (tam można doszukać się ceny).

### 3.2. kulturalnie.waw.pl

- Kalendarz: `https://kulturalnie.waw.pl/kalendarz`
- **Tylko bezpłatne:** `https://kulturalnie.waw.pl/wydarzenia/bezplatne/`
- Dane: JSON-LD `ItemList` → `Event`/`ExhibitionEvent` z `offers.price` (`0` = bezpłatne).

Przykłady bezpłatnych (przyszłych) wydarzeń:
- **Rzeźnickie Karaoke** – 23.12.2026, 21:00, `https://kulturalnie.waw.pl/wydarzenia/rzeznickie-karaoke-1/`
- **SYLWESTROWA NOC | INICJATYWA MUZYCZNA MARYNARZA** – 31.12.2026, 19:00.
- **Sylwester w Piwnej Beczce: Winylowa Prywatka** – 31.12.2026, 20:30.

**Ograniczenia:** listing „bezpłatne” zawiera też wydarzenia archiwalne (trzeba filtrować `startDate >= dziś`); brak RSS. `robots.txt`: `Disallow: /bilet/`, reszta dozwolona.

### 3.3. wydarzenia.ngo.pl/warszawa

- Listing warszawski: `https://wydarzenia.ngo.pl/warszawa` (25 linków do wydarzeń)
- Cały portal: `https://wydarzenia.ngo.pl/`
- Portal regionalny: `https://warszawa.ngo.pl`

Przykładowe wydarzenia:
- **Bezpłatne konsultacje dot. Google Ad Grants (45 000 PLN na reklamę dla NGO)**.
- **Ogarnij promocję w organizacji społecznej. 12 godzin praktycznej wiedzy o komunikacji od edu.ngo.pl**.
- **VI edycja praktycznego kursu fundraisingu online – Szkoła & Akademia Hojności** – 16.01–31.03.2027, online, **Płatne** (przykład, że portal miesza bezpłatne i płatne).

Linki wydarzeń mają wzorzec `https://wydarzenia.ngo.pl/<id>-<slug>.html`; strona szczegółów zawiera oznaczenie „Płatne”/„Bezpłatne” oraz daty i miejsce.

**Ograniczenia:** brak RSS; brak widocznej paginacji; mieszane płatne/bezpłatne. `robots.txt` pozwala na wszystko.

### 3.4. biznes.um.warszawa.pl/kalendarz (Centrum Przedsiębiorczości Smolna)

- **Kalendarz szkoleń:** `https://biznes.um.warszawa.pl/kalendarz`
- Opis oferty: `https://biznes.um.warszawa.pl/edukacja-i-szkolenia`
- Profil organizatora na Evenei: `https://app.evenea.pl/organizator/smolna-4-centrum-przedsiebiorczosci-24261`

Na żywo w kalendarzu (5 najbliższych szkoleń, 11.01–26.01.2027, plus link do coworkingu):
- **KSeF – ostatni etap wdrożenia** – 11.01.2027, 11:00.
- **Jak założyć firmę w CEIDG – konsultacje online** – 14.01.2027, 16:00.
- **Sztuka rozmowy z klientem – jak budować relacje, które procentują** – 19.01.2027, 17:00.
- **Chcę i wiem, ale nie robię. Najczęstsze powody odkładania na później** – 20.01.2027, 11:00.
- **Twój biznes ma swoje mocne strony** – 26.01.2027, 10:00.

To szkolenia i wydarzenia prowadzone bezpłatnie przez miejski inkubator (oferta Smolnej jest bezpłatna); obowiązują zapisy.

**Ograniczenia:** HTML Liferay, brak RSS/JSON, `robots.txt` blokuje tylko `/szukaj`. Trzeba parsować linki `https://biznes.um.warszawa.pl/-/...` i daty `dd.mm.rrrr`.

### 3.5. Eventbrite – Warszawa, wydarzenia bezpłatne

- URL: `https://www.eventbrite.com/d/poland--warsaw/free-events/`
- Dane: JSON-LD `ItemList` z obiektami `Event` (nazwa, `startDate`, `url`, `location`).

Przykłady:
- **AI Builders Warsaw – Jan 13** – 13.01.2027, 18:00–21:00. Na stronie wydarzenia potwierdzone `"isFree": true`. To wydarzenie AI.
- **What Is It Really Like Inside Founder Institute? An Open Q&A in Warsaw** – 18.02.2027.
- **Analogue Photography Workshops in Warsaw** – 06.02.2027.
- Oraz wydarzenia mniej tematyczne (tango, pub crawl).

**Ograniczenia:** publiczne API Eventbrite wymaga tokenu (rejestracja aplikacji); JSON-LD nie ma pola `isAccessibleForFree`; linki wydarzeń bywają na domenach regionalnych (`eventbrite.nl`, `.ca`, `.com.ar`) – należy normalizować; robots.txt jest rozbudowany. Dla agregatora wystarczy publiczny HTML listingu.

### 3.6. Luma – lu.ma/warsaw

- URL: `https://lu.ma/warsaw` (przekierowuje na `luma.com/warsaw`)
- Dane: JSON w `<script id="__NEXT_DATA__">` → `props.pageProps.initialData.data.events[].event`, pola: `name`, `start_at`, `url` (slug), `geo_address_info.city`. Pełny URL wydarzenia to `https://lu.ma/<slug>`.

Przykłady (7 wydarzeń w chwili sprawdzania):
- **Warsaw Singularity #1** – 13.01.2027, PKO Rotunda, Marszałkowska 100/102. To spotkanie o JavaScript/AI agentach (dawne WarsawJS); rejestracja wymaga akceptacji organizatora, na stronie nie ma ceny.
- **GTM Warsaw #1** – 13.01.2027.
- **OMARCHY WARSAW #3** – 20.01.2027.
- **Warsaw Creative Club: Best Of Bon Iver Listening Session** – 07.01.2027.

**Ograniczenia:** mało wydarzeń (7), brak RSS i publicznego API w HTML; cena nie jest widoczna w listingu (trzeba sprawdzać stronę wydarzenia). `robots.txt` jest częściowo restrykcyjny (m.in. `/session-*`).

---

## 4. Sprawdzone, ale nieprzydatne lub niedostępne

| Źródło | Wynik weryfikacji | Powód |
|---|---|---|
| **Evenea** – `https://evenea.pl/wydarzenia/warszawa` | 200, 35 kart na stronie, łącznie 4 strony | Na 1. stronie **wszystkie 35 kart płatne** (np. „Od 2 300,00 zł”); brak bezpłatnych. Strony wydarzeń mają JSON-LD `Event` z `offers`. Przydatne tylko gdyby filtrować rzadkie bezpłatne. |
| **Meetup** | 200 na stronach wydarzeń i grup | Strony wydarzeń mają JSON-LD `Event`, ale wyszukiwarka `/find/` jest JS-owa, a strona grupy nie zawiera linków do wydarzeń. API Meetup wymaga klucza/płatnego planu. Przykład (archiwalny): Data AI Conf 2026, 16.06.2026, BEC, Emilii Plater 53 (bezpłatne bilety). |
| **SGH** – `https://www.sgh.waw.pl/wydarzenia` | 200 | Akademicki kalendarz; przydatne dla przedsiębiorców/AI, ale szeroki i niskosygnałowy. |
| **Politechnika Warszawska** – `https://www.pw.edu.pl/wydarzenia` | 200 | Jak wyżej; wydarzenia techniczne i targi pracy. |
| **Uniwersytet Warszawski** – `https://www.uw.edu.pl/events/` + RSS `https://www.uw.edu.pl/feed/` | 200 | Duży kalendarz akademicki; RSS dotyczy wpisów, nie tylko wydarzeń. |
| **naszemiasto.pl** – `https://warszawa.naszemiasto.pl/wydarzenia/` | **403** | Cloudflare „Just a moment…”. |
| **cojestgrane24.pl** | **000** | Połączenie nieudane (DNS/timeout). |
| **kultura.warszawa.pl** | 200, ale… | Domena **parkowana** (Aftermarket.pl) – to nie jest kalendarz. Prawidłowy adres to `kultura.um.warszawa.pl`. |
| **Facebook Events** – `https://www.facebook.com/events/warsaw` | **„Not Found”** (9 bajtów) | Anonimowy dostęp nie działa; wymaga logowania. |
| **waw4free RSS** | 200, ale HTML | Strona informuje, że kanały RSS są niedostępne. |

---

## 5. Rekomendowana integracja w Pythonie

**Biblioteki:** `requests`, `feedparser`, `beautifulsoup4`, `lxml` (opcjonalnie `pandas` do CSV).

**Wspólne zasady:**

1. **Pełny UA przeglądarki + Accept-Language** – to warunek działania Crossweb (minimalny UA dostaje Cloudflare challenge).
2. **Cache i throttling** – 1 request/s, odświeżanie raz dziennie; Crossweb prosi o crawl-delay 30 dla botów.
3. **Priorytet formatów:** RSS → JSON-LD / `__NEXT_DATA__` → CSV export → HTML scraping.
4. **Normalizacja:**
   - usuwać `utm_*` z URL-i,
   - daty do `Europe/Warsaw` (`zoneinfo`), `pubDate`/`startDate` traktować jako początek wydarzenia,
   - odfiltrować wydarzenia z datą < dziś (kulturalnie, Meetup pokazują archiwalne),
   - deduplikować po `(tytuł_znormalizowany, data)` lub canonical URL.
5. **Filtr „bezpłatne”:** waw4free jest z definicji darmowe; kultura.um wymaga sprawdzenia ceny na stronie szczegółów (CSV jej nie ma); Crossweb – tekst „Wydarzenie bezpłatne” na stronie szczegółów; NGO/Evenea/Eventbrite – oznaczenie lub `offers.price == 0`; kulturalnie – `offers.price == 0`.
6. **Reklamy w listingach waw4free** – filtrować `href.startswith("wydarzenie-")`.

**Szkielet pipeline'u:**

```python
import requests, feedparser, json
from bs4 import BeautifulSoup

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/131.0 Safari/537.36",
    "Accept-Language": "pl-PL,pl;q=0.9,en;q=0.8",
}

def get(url, **kw):
    r = requests.get(url, headers=HEADERS, timeout=30, **kw)
    r.raise_for_status()
    return r

# 1) Crossweb RSS
feed = feedparser.parse(get("https://crossweb.pl/rss/wydarzenia/warszawa/aiml/").content)

# 2) waw4free HTML
soup = BeautifulSoup(get("https://waw4free.pl/warszawa-darmowe-spacery").text, "lxml")
events = []
for box in soup.select("div.box"):
    a = box.select_one(".box-title a")
    if a and a["href"].startswith("wydarzenie-"):
        events.append({"title": a.get_text(strip=True), "url": "https://waw4free.pl/" + a["href"],
                       "when": box.select_one(".box-data").get_text(" ", strip=True)})

# 3) kultura.um CSV
import csv, io
rows = list(csv.reader(io.StringIO(get(CSV_EXPORT_URL).content.decode("utf-8-sig")), delimiter=";"))

# 4) kulturalnie / Eventbrite: JSON-LD
for s in soup.select('script[type="application/ld+json"]'):
    data = json.loads(s.string)

# 5) Luma: __NEXT_DATA__
data = json.loads(soup.select_one("script#__NEXT_DATA__").string)
events = data["props"]["pageProps"]["initialData"]["data"]["events"]
```

**URL-e do zapisania w konfiguracji:** wymienione wyżej endpointy RSS, listingi kategorii waw4free, eksport CSV miasta oraz strony `bezpłatne`/`free-events`.
