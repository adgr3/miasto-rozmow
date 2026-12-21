"""Rejestr źródeł agregatora.

Kolejność ma znaczenie: wcześniejsze źródła mają priorytet przy deduplikacji.
"""

from __future__ import annotations

SOURCE_DEFINITIONS: list[dict[str, str]] = [
    {
        "id": "luma",
        "name": "Luma",
        "homepage": "https://luma.com/warsaw",
        "description": "Odkrywanie wydarzeń i kalendarze społeczności AI, startupów oraz biznesu w Warszawie.",
    },
    {
        "id": "meetup",
        "name": "Meetup",
        "homepage": "https://www.meetup.com/find/?keywords=AI&location=pl--Warsaw&source=EVENTS",
        "description": "Grupy AI, startupowe i społecznościowe działające w Warszawie.",
    },
    {
        "id": "crossweb",
        "name": "Crossweb",
        "homepage": "https://crossweb.pl/wydarzenia/warszawa/",
        "description": "Kalendarz spotkań IT, startupów, marketingu i HR z filtrem Warszawy.",
    },
    {
        "id": "waw4free",
        "name": "Waw4free",
        "homepage": "https://waw4free.pl/",
        "description": "Darmowe spacery, wykłady, spotkania i imprezy w Warszawie.",
    },
    {
        "id": "ngo",
        "name": "NGO.pl",
        "homepage": "https://wydarzenia.ngo.pl/",
        "description": "Portal wydarzeń NGO.pl: szkolenia, webinary i spotkania dla organizacji społecznych — tylko bezpłatne.",
    },
    {
        "id": "smolna",
        "name": "Smolna",
        "homepage": "https://biznes.um.warszawa.pl/kalendarz",
        "description": "Bezpłatne szkolenia i konsultacje dla przedsiębiorców (Centrum Przedsiębiorczości Smolna).",
    },
    {
        "id": "kulturalnie",
        "name": "Kulturalnie Waw",
        "homepage": "https://kulturalnie.waw.pl/wydarzenia/bezplatne/",
        "description": "Bezpłatne wydarzenia kulturalne w Warszawie: wystawy, koncerty, spotkania.",
    },
]
