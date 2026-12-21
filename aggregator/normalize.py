"""Normalizacja tekstu, kwalifikacja odbiorców i pomocnicze funkcje wspólne."""

from __future__ import annotations

import html
import re
import unicodedata
from typing import Iterable, Sequence

AUDIENCE_ORDER = ("ai", "business", "ngo", "warsaw")

AUDIENCE_LABELS = {
    "ai": "AI",
    "business": "Dla przedsiębiorców",
    "ngo": "Dla NGO",
    "warsaw": "Miłośnicy Warszawy",
}

# --- Klasyfikacja: AI -------------------------------------------------------

_AI_BRAND = r"(?:openai|chatgpt|claude|gemini|copilot|cursor|midjourney|perplexity|deepseek|llama|mistral|hugging\s?face)"

AI_PATTERNS = [
    r"(?<![a-z0-9])ai(?![a-z0-9])",
    r"(?<![a-z0-9])a\.i\.(?![a-z0-9])",
    r"sztuczn[aey]?\s+inteligencj",
    r"artificial\s+intelligence",
    r"machine\s+learning",
    r"uczenie\s+maszynowe",
    r"deep\s+learning",
    r"uczenie\s+glebokie",
    r"sieci?\s+neuronow",
    r"neural\s+network",
    r"(?<![a-z0-9])llms?(?![a-z0-9])",
    r"(?<![a-z0-9])gpt(?:[-\s]?[0-9a-z]+)?(?![a-z0-9])",
    r"gen[-\s]?ai",
    r"generatywn[a-z]*",
    r"(?<![a-z0-9])rag(?![a-z0-9])",
    r"prompt\s+engineering",
    r"inżynieria\s+prompt",
    r"midjourney",
    r"stable\s+diffusion",
    r"computer\s+vision",
    r"widzenie\s+komputerowe",
    r"(?<![a-z0-9])nlp(?![a-z0-9])",
    r"przetwarzanie\s+jezyka\s+naturalnego",
    r"large\s+language\s+model",
    r"modele?\s+jezykow",
    r"(?<![a-z0-9])mcp(?![a-z0-9])",
    r"agent(?:ic|owy|owe|owa|ow)?\s+ai",
    r"ai[-\s]?agent",
    r"vibe\s+coding",
    _AI_BRAND,
    r"chatbot",
    r"voice[-\s]?ai",
]

# --- Klasyfikacja: biznes / przedsiębiorcy ---------------------------------

BUSINESS_PATTERNS = [
    r"przedsiebiorc",
    r"przedsiebiorstw",
    r"biznes",
    r"go[-\s]?to[-\s]?market",
    r"(?<![a-z0-9])gtm(?![a-z0-9])",
    r"start[-\s]?up",
    r"founder",
    r"wspolzalozyciel",
    r"zaloz[yćc]iel",
    r"inwestor",
    r"networking\s+(?:dla|biznesow|przedsiebiorc|inwestor|startup|founder)",
    r"biznesow[a-z]*\s+networking",
    r"networking\s+(?:event|session|mixer)\s+(?:for|dla)",
    r"venture\s+capital",
    r"fundusz[a-z]*\s+venture",
    r"sprzedaz",
    r"marketing",
    r"e[-\s]?commerce",
    r"(?<![a-z0-9])b2b(?![a-z0-9])",
    r"(?<![a-z0-9])saas(?![a-z0-9])",
    r"inwestycj",
    r"investor",
    r"fundraising",
    r"finansowanie",
    r"pozyskiwanie\s+kapitalu",
    r"(?<![a-z0-9])vc(?![a-z0-9])",
    r"private\s+equity",
    r"aniol\w*\s+biznesu",
    r"business\s+angel",
    r"akcelerator",
    r"inkubator",
    r"scale[-\s]?up",
    r"dotacj[a-z]*\s+(?:na|dla)\s+(?:firm|biznes|przedsiebior)",
    r"dofinansowanie\s+(?:dla\s+)?(?:firm|biznes|przedsiebior)",
    r"podatk",
    r"ksiegow",
    r"prawo\s+(?:dla\s+)?firm",
    r"prawa\s+pracy",
    r"rekrutacj",
    r"employer\s+branding",
    r"zarzadzanie\s+(?:zespolem|firma|biznesem|projektem)",
    r"lider\w*\s+(?:biznesu|zespolu|organizacji)",
    r"przywodztwo",
    r"leadership",
    r"strategi[a-z]*\s+(?:biznes|firmy|sprzedazy|marketing)",
    r"wlasna\s+firma",
    r"dzialalnosc\s+gospodarcza",
    r"jednoosobow",
    r"freelanc",
    r"family\s+business",
    r"sukcesj[a-z]*\s+(?:firmy|biznesu|przedsiebiorstwa)",
    r"kobiety\s+w\s+biznesie",
    r"biznes\s+(?:bez\s+)?(?:filtrow|presji|na\s+powie)",
    r"spotkanie\s+biznesowe",
    r"śniadanie\s+biznesowe",
    r"sniadanie\s+biznesowe",
    r"after\s+business",
    r"mixer\s+biznesowy",
    r"demo\s+day",
    r"pitch",
    r"monetyzacj",
    r"produkt\s+cyfrowy",
    r"rozw[oó]j\s+(?:firmy|biznesu|produktu)",
]

# --- Klasyfikacja: NGO / organizacje społeczne ------------------------------

# Sygnały mocne — wystarczą w opisie. Sygnały słabe (np. „wolontariat”,
# „fundacja”) liczymy tylko z tytułu, kategorii i tematów, żeby nie łapać
# przypadkowych wzmianek w długich opisach.
NGO_STRONG_PATTERNS = [
    r"(?<![a-z0-9])ngo(?![a-z0-9])",
    r"(?<![a-z0-9])n\.g\.o\.(?![a-z0-9])",
    r"organizacj[a-z]*\s+(?:pozarzadow|obywatelsk)",
    r"pozarzadow",
    r"trzeci(?:ego)?\s+sektor",
    r"trzeciego\s+sektora",
    r"sektor\s+(?:obywatelski|spoleczny)",
    r"spolecznik",
    r"lider\w*\s+(?:ngo|spoleczn|zmian)",
    r"fundraising\s+(?:dla\s+)?(?:ngo|organizacji)",
    r"granty?\s+(?:dla\s+)?(?:ngo|organizacji|spoleczn)",
    r"dla\s+organizacji\s+(?:spolecznych|pozarzadowych|obywatelskich)",
    r"rzecznictwo",
    r"pro\s+bono",
    r"ekonomia\s+spoleczna",
    r"przedsiebiorstwo\s+spoleczne",
    r"spoldzielni[a-z]*\s+social",
    r"zmiana\s+spoleczna",
    r"partycypacj[a-z]*\s+(?:spoleczna|obywatelska)",
    r"budzet\s+obywatelski",
    r"inicjatyw[a-z]*\s+lokaln",
    r"centrum\s+spoleczne",
    r"swietlica\s+srodowiskowa",
    r"klub\s+seniora",
    r"unia\s+europejska.*(?:ngo|organizacj)",
]

NGO_WEAK_PATTERNS = [
    r"wolontari",
    r"fundacj[a-z]*",
    r"stowarzyszeni[a-z]*",
    r"aktywizm",
    r"zmiana\s+spoleczna",
    r"darczync",
    r"filantrop",
    r"organizacj[a-z]*\s+charytatywn",
    r"zbiork[a-z]*\s+(?:pieniedzy|funduszy|charytatywn)",
    r"pomoc\s+spoleczna",
]

NGO_PATTERNS = NGO_STRONG_PATTERNS + NGO_WEAK_PATTERNS

# --- Klasyfikacja: miłośnicy Warszawy --------------------------------------

WARSAW_PATTERNS = [
    r"varsavian",
    r"muranow",
    r"zoliborz",
    r"mokotow",
    r"srodmiescie",
    r"stare\s+miasto",
    r"nowe\s+miasto",
    r"praga[-\s]?polnoc",
    r"praga[-\s]?poludnie",
    r"pragi[-\s]?polnoc",
    r"pragi[-\s]?poludnie",
    r"na\s+pradze",
    r"zielona\s+praga",
    r"bielany",
    r"wilanow",
    r"ursynow",
    r"ursus",
    r"wlochy",
    r"ochota",
    r"wola",
    r"rembertow",
    r"wawer",
    r"wesola",
    r"targowek",
    r"bemowo",
    r"bialoleka",
    r"spacer\w*\s+(?:po|szlakiem|z\s+przewodnikiem|varsavian|miejsc|warszaw)",
    r"spacer\w*\s+(?:miejsk|historyczn|architektoniczn|przyrodnicz|dzielnicow)",
    r"zwiedzanie\s+(?:warszawy|pragi|muranowa|starego\s+miasta|palacu|dzielnicy|z\s+przewodnikiem)",
    r"wycieczk[a-z]*\s+(?:po|szlakiem|piesza|rowerowa)",
    r"gra\s+miejska",
    r"rajd\s+(?:pieszy|rowerowy|warszawsk)",
    r"histori[a-z]*\s+warszawy",
    r"architektura\s+(?:warszawy|xx|prl|modernistyczn)",
    r"dziedzictwo\s+warszawy",
    r"warszawsk[a-z]*\s+(?:historia|architektura|dzielnica|kultura|tradycja|spacer|wycieczka|trasa|przyroda|opowiesc|kuchnia|sztuka)",
    r"przewodnik\s+(?:warszawski|miejski|varsavian)",
    r"wisla|wisle|wisly",
    r"bulwar\w*\s+(?:wislanych|warszawskich)",
    r"powstanie\s+warszawskie",
    r"getto\s+warszawskie",
    r"palac\s+kultury",
    r"lazienki\s+krolewskie",
    r"zamek\s+krolewski",
    r"warszawska\s+(?:galeria|scena|filharmonia|opera)",
    r"miasto\s+(?:stoleczne|w\s+ruchu|od\s+nowa|dla\s+ludzi)",
    r"miejsk[a-z]*\s+(?:aktywn|przestrzen|dzialani|histori|spacer|wycieczk)",
    r"lokaln[a-z]*\s+histori",
    r"sasiedzka",
    r"dzielnic[a-z]*\s+(?:warszawy|spacer|wycieczk|histori|opowiesc)",
    r"opowiesc\w*\s+o\s+warszawie",
    r"tajemnic[a-z]*\s+warszawy",
    r"warszawa\s+(?:nieznana|inna|od\s+podszewki|z\s+lotu\s+ptaka|dla\s+poczatkujacych)",
]

# --- Pomocnicze ------------------------------------------------------------

FREE_PATTERNS = [
    r"wstęp\s+wolny",
    r"wstep\s+wolny",
    r"wstęp\s+bezpłatn",
    r"wstep\s+bezplatn",
    r"bezpłatn[a-z]*\s+(?:wstęp|wejsci|wejści|udział|uczestnictwo|rejestracj|bilet)",
    r"bezplatn[a-z]*\s+(?:wstep|wejsci|wejści|udzial|uczestnictwo|rejestracj|bilet)",
    r"darmow[a-z]*\s+(?:wstęp|wejsci|wejści|udział|uczestnictwo|rejestracj|bilet|wydarzenie|warsztat|spotkanie|webinar)",
    r"darmowe",
    r"(?:wstep|wejscie|udzial|uczestnictwo|rejestracja|bilet[a-z]*)\s+(?:jest\s+|sa\s+)?(?:bezplatn|darmow)[a-z]*",
    r"(?:wstep|wejscie|udzial|uczestnictwo|rejestracja|bilet[a-z]*)\s+wolny",
    r"free\s+(?:entry|admission|event|ticket|registration|workshop|meetup|webinar)",
    r"(?<![a-z0-9])free(?![a-z0-9])",
    r"za\s+darmo",
    r"(?<![a-z0-9])0\s*(?:zl|pln|eur|usd)(?![a-z0-9])",
    r"cena[:\s]+0",
    r"ticket[s]?\s+(?:are\s+)?free",
]

PAID_PATTERNS = [
    r"bilet[a-z]*\s+(?:w\s+cenie|po\s+cenie|od\s+[0-9]|[0-9]+\s*(?:zl|pln|eur))",
    r"cena[:\s]+[1-9][0-9]*\s*(?:zl|pln|eur|usd)",
    r"(?<![a-z0-9])(?:[1-9][0-9]*)\s*(?:zl|pln|eur|usd)(?![a-z0-9])",
    r"płatn[a-z]*\s+(?:wstęp|wejści|udział|rejestracj|bilet|warsztat)",
    r"platn[a-z]*\s+(?:wstep|wejsci|udzial|rejestracj|bilet|warsztat)",
    r"paid\s+(?:entry|admission|event|ticket|registration|workshop)",
    r"ticket[s]?\s+(?:from|at)\s+[0-9]",
]

ONLINE_PATTERNS = [
    r"(?<![a-z0-9])online(?![a-z0-9])",
    r"(?<![a-z0-9])on-line(?![a-z0-9])",
    r"webinar",
    r"zdaln[a-z]*",
    r"transmisj[a-z]*\s+(?:online|na\s+zywo|w\s+internecie)",
    r"(?<![a-z0-9])zoom(?![a-z0-9])",
    r"microsoft\s+teams",
    r"google\s+meet",
    r"stream(?:ing)?\s+online",
    r"wirtualn[a-z]*\s+(?:spotkanie|wydarzenie|warsztat|konferencj)",
]

HYBRID_PATTERNS = [
    r"hybryd",
    r"hybrid",
    r"stacjonarnie\s+i\s+online",
    r"online\s+i\s+stacjonarnie",
    r"na\s+miejscu\s+i\s+online",
]

WARSAW_NEARBY_CITIES = {
    "warszawa": "Warszawa",
    "warsaw": "Warszawa",
    "pruszkow": "Pruszków",
    "piaseczno": "Piaseczno",
    "legionowo": "Legionowo",
    "marki": "Marki",
    "zabki": "Ząbki",
    "zielonka": "Zielonka",
    "otwock": "Otwock",
    "kobylka": "Kobyłka",
    "wolomin": "Wołomin",
    "nowy dwor mazowiecki": "Nowy Dwór Mazowiecki",
    "jablonna": "Jabłonna",
    "lomianki": "Łomianki",
    "izabelin": "Izabelin",
    "konstancin-jeziorna": "Konstancin-Jeziorna",
    "konstancin": "Konstancin-Jeziorna",
    "gora kalwaria": "Góra Kalwaria",
    "nadarzyn": "Nadarzyn",
    "raszyn": "Raszyn",
    "michalowice": "Michałowice",
    "brwinow": "Brwinów",
    "grodzisk mazowiecki": "Grodzisk Mazowiecki",
    "milanowek": "Milanówek",
    "podkowa lesna": "Podkowa Leśna",
    "jozefow": "Józefów",
    "sulejowek": "Sulejówek",
    "halinow": "Halinów",
    "radzymin": "Radzymin",
    "serock": "Serock",
    "wieliszew": "Wieliszew",
    "nieporet": "Nieporęt",
    "karczew": "Karczew",
    "blonie": "Błonie",
    "ozarow mazowiecki": "Ożarów Mazowiecki",
    "piastow": "Piastów",
    "tarczyn": "Tarczyn",
    "jaktorow": "Jaktorów",
    "wiazowna": "Wiązowna",
}

# Miasta, które jednoznacznie wykluczają wydarzenie z obszaru Warszawy.
EXCLUDED_CITIES = {
    "krakow", "wroclaw", "poznan", "gdansk", "gdynia", "sopot", "lodz",
    "szczecin", "lublin", "katowice", "bydgoszcz", "torun", "rzeszow",
    "bialystok", "kielce", "olsztyn", "czestochowa", "radom", "sosnowiec",
    "gliwice", "zabrze", "opole", "zielona gora", "slupsk", "tychy",
    "berlin", "london", "londyn", "paris", "paryz", "new york", "san francisco",
    "tel aviv", "amsterdam", "prague", "praga czeska", "vienna", "wieden",
    "budapest", "bruksela", "brussels", " Munich", "monachium", "dublin",
}


def strip_html(value: str | None) -> str:
    """Usuwa tagi HTML i encje, zwraca czysty tekst."""
    if not value:
        return ""
    text = str(value)
    text = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", text)
    text = re.sub(r"(?s)<[^>]+>", " ", text)
    text = html.unescape(text)
    text = text.replace("\xa0", " ").replace("\u202f", " ")
    return re.sub(r"\s+", " ", text).strip()


def fold(value: str | None) -> str:
    """Małe litery bez polskich znaków — do dopasowań słów kluczowych."""
    text = strip_html(value).lower()
    text = text.replace("ł", "l")
    text = unicodedata.normalize("NFD", text)
    text = "".join(ch for ch in text if unicodedata.category(ch) != "Mn")
    return re.sub(r"\s+", " ", text).strip()


def _matches_any(text: str, patterns: Sequence[str]) -> bool:
    return any(re.search(pattern, text) for pattern in patterns)


def matches_any(value: str | None, patterns: Iterable[str], *, already_folded: bool = False) -> bool:
    text = value or "" if already_folded else fold(value)
    return _matches_any(text, list(patterns))


def _dedupe_keep_order(values: Iterable[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for value in values:
        if value and value not in seen:
            seen.add(value)
            result.append(value)
    return result


def classify_audiences(
    *,
    title: str,
    description: str = "",
    topics: str = "",
    extra: str = "",
    source: str = "",
    categories: str = "",
    forced: Iterable[str] = (),
    source_audience_hint: str | None = None,
) -> list[str]:
    """Zwraca uporządkowaną listę odbiorców: ai, business, ngo, warsaw.

    `forced` służy do oznaczenia wydarzeń z kalendarzy tematycznych (np. kalendarza
    AI), gdzie tematyka jest znana niezależnie od słów w tytule.
    """
    text = fold(" ".join([title or "", description or "", topics or "", categories or "", extra or ""]))
    headline = fold(" ".join([title or "", topics or "", categories or "", source or ""]))
    found: set[str] = set(forced)

    if _matches_any(text, AI_PATTERNS):
        found.add("ai")
    if _matches_any(text, BUSINESS_PATTERNS):
        found.add("business")
    if _matches_any(text, NGO_STRONG_PATTERNS) or _matches_any(headline, NGO_WEAK_PATTERNS):
        found.add("ngo")
    if _matches_any(text, WARSAW_PATTERNS):
        found.add("warsaw")

    # Waw4free to serwis stricte warszawski — wydarzenia kulturalne/społeczne
    # z tego źródła traktujemy jako propozycje dla miłośników miasta.
    if source == "waw4free" and source_audience_hint == "warsaw":
        found.add("warsaw")

    if source_audience_hint in AUDIENCE_ORDER:
        found.add(source_audience_hint)

    return [audience for audience in AUDIENCE_ORDER if audience in found]


def detect_free(*texts: str | None) -> bool:
    """True, gdy teksty wprost potwierdzają bezpłatny udział."""
    text = fold(" ".join(strip_html(t) for t in texts if t))
    if not text:
        return False
    return _matches_any(text, FREE_PATTERNS)


def explicitly_paid(*texts: str | None) -> bool:
    text = fold(" ".join(strip_html(t) for t in texts if t))
    if not text:
        return False
    return _matches_any(text, PAID_PATTERNS)


def detect_format(*texts: str | None, default: str = "stacjonarne") -> str:
    text = fold(" ".join(strip_html(t) for t in texts if t))
    if not text:
        return default
    hybrid = _matches_any(text, HYBRID_PATTERNS)
    online = _matches_any(text, ONLINE_PATTERNS)
    if hybrid:
        return "hybrydowe"
    if online and default == "online":
        return "online"
    if online:
        # Sama wzmianka o transmisji online przy wydarzeniu stacjonarnym
        # nie czyni go w pełni online — o formacie decydują dane źródła.
        return default
    return default


def resolve_format(source_format: str | None, *texts: str | None) -> str:
    """Ustala format łącząc podpowiedź źródła z tekstem."""
    text = fold(" ".join(strip_html(t) for t in texts if t))
    base = source_format if source_format in {"stacjonarne", "online", "hybrydowe"} else "stacjonarne"
    if base == "hybrydowe":
        return "hybrydowe"
    if text and _matches_any(text, HYBRID_PATTERNS):
        return "hybrydowe"
    if base == "online":
        return "online"
    if text and re.search(r"(?<![a-z0-9])(?:online|on-line|webinar)(?![a-z0-9])", text) and re.search(
        r"(?:wydarzenie|spotkanie|warsztat|konferencja|szkolenie|meetup|webinar)[a-z]*\s+(?:online|on-line|w\s+internecie|wirtualn)",
        text,
    ):
        return "online"
    return "stacjonarne"


def normalize_city(raw_city: str | None, *extra: str | None) -> str | None:
    """Zwraca kanoniczną nazwę miasta z okolic Warszawy albo None."""
    city = fold(raw_city or "")
    if city:
        if city in WARSAW_NEARBY_CITIES:
            return WARSAW_NEARBY_CITIES[city]
        if "warszaw" in city:
            return "Warszawa"
        for key, label in WARSAW_NEARBY_CITIES.items():
            if len(key) > 4 and key in city:
                return label

    haystack = fold(" ".join([raw_city or "", *(x or "" for x in extra)]))
    if not haystack:
        return None
    for key, label in WARSAW_NEARBY_CITIES.items():
        if re.search(rf"(?<![a-z0-9]){re.escape(key)}(?![a-z0-9])", haystack):
            return label
    return None


def excluded_city(raw_city: str | None, *extra: str | None) -> bool:
    """True, gdy w danych wprost widać miasto spoza obszaru Warszawy."""
    haystack = fold(" ".join([raw_city or "", *(x or "" for x in extra)]))
    if not haystack:
        return False
    # Najpierw sprawdź miasta z okolic Warszawy — mają pierwszeństwo.
    if normalize_city(raw_city, *extra):
        return False
    return any(re.search(rf"(?<![a-z0-9]){re.escape(city)}(?![a-z0-9])", haystack) for city in EXCLUDED_CITIES)


def limit_text(value: str | None, limit: int = 420) -> str:
    """Przycina tekst do limitu na granicy słowa."""
    text = strip_html(value)
    if len(text) <= limit:
        return text
    cut = text[: limit - 1].rstrip()
    if " " in cut:
        cut = cut.rsplit(" ", 1)[0]
    return cut.rstrip(" ,.;:-–—") + "…"


def clean_title(value: str | None) -> str:
    """Porządkuje tytuł: usuwa nadmiarowe białe znaki i ozdobniki brzegowe."""
    text = strip_html(value)
    text = re.sub(r"^[\s•·|–—-]+|[\s•·|–—-]+$", "", text)
    return re.sub(r"\s+", " ", text).strip()
