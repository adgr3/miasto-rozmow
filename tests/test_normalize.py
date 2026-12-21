"""Testy jednostkowe normalizacji i deduplikacji (bez zależności zewnętrznych)."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from aggregator.events import dedupe_events, make_event  # noqa: E402
from aggregator.normalize import (  # noqa: E402
    classify_audiences,
    clean_title,
    detect_free,
    excluded_city,
    fold,
    normalize_city,
    resolve_format,
    strip_html,
)


class ClassifyTests(unittest.TestCase):
    def test_ai_polish_and_english(self) -> None:
        self.assertIn("ai", classify_audiences(title="Warsztaty z generatywnej sztucznej inteligencji"))
        self.assertIn("ai", classify_audiences(title="LLM Night: RAG w praktyce"))
        self.assertIn("ai", classify_audiences(title="Warsaw AI Meetup #12"))
        self.assertIn("ai", classify_audiences(title="Spotkanie o ChatGPT dla początkujących"))

    def test_ai_does_not_match_substrings(self) -> None:
        self.assertNotIn("ai", classify_audiences(title="Warsztaty ceramiki w Warszawie"))
        self.assertNotIn("ai", classify_audiences(title="Mail merge i Excel"))
        self.assertNotIn("ai", classify_audiences(title="Spacer po Warszawie — historia miasta"))

    def test_business(self) -> None:
        self.assertIn("business", classify_audiences(title="Śniadanie biznesowe dla przedsiębiorców"))
        self.assertIn("business", classify_audiences(title="Networking dla founderów startupów"))
        self.assertIn("business", classify_audiences(title="AI w sprzedaży B2B"))

    def test_business_false_positives(self) -> None:
        # Same słowo „networking” w opisie spotkania towarzyskiego nie czyni go biznesowym.
        self.assertNotIn("business", classify_audiences(title="Networking and Drinks: English Social Club"))
        self.assertNotIn("business", classify_audiences(title="Christmas Chronicles", description="A winter adventure for the whole city."))
        self.assertIn("business", classify_audiences(title="Networking dla przedsiębiorców i founderów"))

    def test_ngo(self) -> None:
        self.assertIn("ngo", classify_audiences(title="Warsztaty dla organizacji pozarządowych"))
        self.assertIn("ngo", classify_audiences(title="Wolontariat w Warszawie: jak zacząć?"))
        self.assertIn("ngo", classify_audiences(title="Granty dla NGO — spotkanie informacyjne"))
        # Wzmianka o wolontariacie w opisie wystąpienia publicznego to za mało.
        self.assertNotIn(
            "ngo",
            classify_audiences(
                title="Power Speech: jak mówić o osiągnięciach",
                description="Działałeś w wolontariacie albo pomagałeś drużynie? Opowiedz o tym.",
            ),
        )

    def test_warsaw_lovers_not_every_warsaw_event(self) -> None:
        self.assertNotIn(
            "warsaw",
            classify_audiences(
                title="Warsaw AI Meetup",
                description="Spotkanie odbędzie się w Warszawie, ul. Prosta 51.",
            ),
        )
        self.assertIn("warsaw", classify_audiences(title="Spacer po Muranowie z przewodnikiem"))
        self.assertIn("warsaw", classify_audiences(title="Historia Warszawy w pigułce"))
        self.assertIn("warsaw", classify_audiences(title="Tajemnice Pragi Północ"))

    def test_forced_and_hint(self) -> None:
        result = classify_audiences(title="Spotkanie społeczności", forced=["ai"])
        self.assertEqual(result, ["ai"])
        result = classify_audiences(title="Zwiedzanie z przewodnikiem", source_audience_hint="warsaw")
        self.assertIn("warsaw", result)

    def test_order(self) -> None:
        result = classify_audiences(title="AI dla przedsiębiorców i NGO — spacer po Warszawie", description="historia Warszawy")
        self.assertEqual(result, ["ai", "business", "ngo", "warsaw"])


class TextTests(unittest.TestCase):
    def test_strip_html(self) -> None:
        self.assertEqual(strip_html("<p>Hello&nbsp;<b>world</b> &amp; more</p>"), "Hello world & more")

    def test_fold_polish(self) -> None:
        self.assertEqual(fold("Żółć i Gęślą jaźń"), "zolc i gesla jazn")

    def test_clean_title(self) -> None:
        self.assertEqual(clean_title("  • AI Meetup |  "), "AI Meetup")

    def test_detect_free(self) -> None:
        self.assertTrue(detect_free("Wstęp wolny, obowiązuje rejestracja"))
        self.assertTrue(detect_free("Free entry, register now"))
        self.assertTrue(detect_free("Udział bezpłatny"))
        self.assertFalse(detect_free("Bilety w cenie 50 zł"))

    def test_city(self) -> None:
        self.assertEqual(normalize_city("Warszawa"), "Warszawa")
        self.assertEqual(normalize_city("Piaseczno"), "Piaseczno")
        self.assertEqual(normalize_city("Pruszków, ul. Kolejowa 1"), "Pruszków")
        self.assertIsNone(normalize_city("Kraków"))
        self.assertTrue(excluded_city("Kraków"))
        self.assertFalse(excluded_city("Warszawa, Krakowskie Przedmieście 1"))

    def test_format(self) -> None:
        self.assertEqual(resolve_format("online", "Webinar o AI"), "online")
        self.assertEqual(resolve_format("stacjonarne", "Spotkanie hybrydowe w Warszawie"), "hybrydowe")
        self.assertEqual(resolve_format(None, "Warsztaty w Warszawie"), "stacjonarne")


class EventTests(unittest.TestCase):
    def test_make_event(self) -> None:
        event = make_event(
            source="crossweb",
            title="AI w praktyce",
            url="https://example.org/event/1",
            start="2026-12-22T18:00:00+01:00",
            end="2026-12-22T20:00:00+01:00",
            venue="Centrum Nauki Kopernik",
            city="Warszawa",
            description="Warsztaty z LLM. Wstęp wolny.",
            organizer="Example",
        )
        self.assertIsNotNone(event)
        assert event is not None
        self.assertEqual(event["date"], "2026-12-22")
        self.assertEqual(event["time_text"], "18:00")
        self.assertEqual(event["audiences"], ["ai"])
        self.assertEqual(event["format"], "stacjonarne")
        self.assertTrue(event["is_free"])
        self.assertTrue(event["id"].startswith("crossweb-"))

    def test_make_event_drops_outside_city(self) -> None:
        event = make_event(
            source="crossweb",
            title="AI we Wrocławiu",
            url="https://example.org/event/2",
            start="2026-12-22T18:00:00+01:00",
            venue="Wrocław",
            allow_default_city=False,
        )
        self.assertIsNone(event)

    def test_make_event_requires_audience(self) -> None:
        event = make_event(
            source="crossweb",
            title="Konferencja programistów C++",
            url="https://example.org/event/3",
            start="2026-12-22T18:00:00+01:00",
        )
        self.assertIsNone(event)

    def test_dedupe_merges_audiences_and_links(self) -> None:
        first = make_event(
            source="meetup",
            title="Warsaw AI Meetup: LLM w praktyce",
            url="https://meetup.com/events/1",
            start="2026-12-22T18:00:00+01:00",
            forced_audiences=["ai"],
        )
        second = make_event(
            source="crossweb",
            title="Warsaw AI Meetup – LLM w praktyce",
            url="https://crossweb.pl/event/1",
            start="2026-12-22T18:00:00+01:00",
            forced_audiences=["ai", "business"],
        )
        self.assertIsNotNone(first)
        self.assertIsNotNone(second)
        merged = dedupe_events([second, first])
        self.assertEqual(len(merged), 1)
        self.assertEqual(merged[0]["source"], "meetup")
        self.assertEqual(merged[0]["audiences"], ["ai", "business"])
        self.assertEqual(len(merged[0]["also_at"]), 1)
        self.assertEqual(merged[0]["also_at"][0]["source"], "crossweb")


if __name__ == "__main__":
    unittest.main()
