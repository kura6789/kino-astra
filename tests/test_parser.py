"""Testy parsera: python3 -m unittest discover -s tests"""

import importlib.util
import pathlib
import sys
import unittest
from datetime import datetime

PARSER = (
    pathlib.Path(__file__).parent.parent
    / "custom_components"
    / "kino_oborniki"
    / "parser.py"
)
spec = importlib.util.spec_from_file_location("kino_parser", PARSER)
parser = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = parser
spec.loader.exec_module(parser)

BASE = "https://kulturalne-oborniki.bilety24.pl/repertuar/"

HTML = """
<h2>Niedziela 29/11/2026</h2>
<div>
  <a href="/wydarzenie/?id=171089">Hokus: Królestwo magii</a> 109 min
  <a href="https://kulturalne-oborniki.bilety24.pl/kup-bilety/?id=1025102"
     title="Kup bilet - Film: Hokus: Królestwo magii (Dubbing) - 2026-11-29 15:15 - 16:00 - Oborniki Śląskie"><span>15:15</span><span>2D DUB</span></a>
  <a href="/kup-bilety/?id=1025103"
     title="Kup bilet - Film: Hokus: Królestwo magii (Dubbing) - 2026-11-29 17:30 - 19:20 - Oborniki Śląskie">17:30 2D</a>
  <a href="/kup-bilety/?id=1025103"
     title="Kup bilet - Film: Hokus: Królestwo magii (Dubbing) - 2026-11-29 17:30 - 19:20 - Oborniki Śląskie">17:30 2D</a>
  <a href="/wydarzenie/?id=171200"><img src="x.jpg"></a>
  <a href="/wydarzenie/?id=171200">Spider-Man - Daleko od domu</a>
  <a href="/kup-bilety/?id=1025200"
     title="Kup bilet - Film: Spider-Man - Daleko od domu - 2026-11-30 23:30 - 01:20 - Oborniki Śląskie">23:30 3D NAP</a>
  <a href="/kup-bilety/?id=1025300"
     title="Kup bilet - Film: Film bez strony - 2026-11-30 20:00 - 21:30 - Oborniki Śląskie">20:00 2D</a>
  <a href="/kup-bilety/?id=1">Bez tytułu</a>
  <a href="/inne/">Inny link</a>
</div>
"""

EVENT_HTML = """
<html><head>
<meta property="og:title" content="Hokus: Królestwo magii (Dubbing)">
<meta property="og:image" content="https://image.bilety24.pl/sf_api_thumb_400/dealer-default/1479/hokus.jpg">
<meta property="og:description" content="Hokus: Królestwo Magii Hexed reż. Fawn czas: 109’ produkcja: USA 2026…">
</head><body>
<p>Obornicki Ośrodek Kultury Adres: ul. Dworcowa 26, Oborniki Śląskie tel. 71 310 12 51 zapraszamy codziennie</p>
<p>Krótki.</p>
<p>Pełny opis filmu: młoda czarodziejka odkrywa, że magia ma swoją cenę, a pewien dziwny ulubieniec jej rodziny wie o tym więcej, niż mówi.</p>
</body></html>
"""


REAL_EVENT_HTML = """
<html><head>
<meta property="og:title" content="Jestem Rocky">
<meta property="og:image" content="https://image.bilety24.pl/sf_api_thumb_400/dealer-default/1/rocky.jpg">
<meta property="og:description" content="Jestem Rocky I Play Rocky reż. Peter Farrelly czas: 128’…">
</head><body>
<div class="title-description-content-parent cut-short-description">
  <div class="title-description-content description-content" style="max-height: none; height: 440px; overflow: inherit;">
    Jestem Rocky<br>I Play Rocky<br>reż. Peter Farrelly<br>czas: 128’<br>produkcja: USA 2026<br>język: angielski<br>gatunek: biograficzny, dramat<br>Lewy, prawy, unik i cios. Pierwszy akapit opisu.<br><br>Nowy Jork, połowa lat 70. Drugi akapit opisu.
    <p class="read-more" style="display: none;"></p>
  </div>
  <a href="" class="b24-link b24-link--more button-read-more show-all-description" title="czytaj więcej"><strong>czytaj więcej</strong></a>
</div>
</body></html>
"""


class ParserTest(unittest.TestCase):
    def setUp(self):
        self.items = parser.parse_repertoire(HTML, BASE)

    def test_count_and_dedupe(self):
        self.assertEqual(len(self.items), 4)

    def test_fields(self):
        first = self.items[0]
        self.assertEqual(first.title, "Hokus: Królestwo magii (Dubbing)")
        self.assertEqual(first.start, datetime(2026, 11, 29, 15, 15))
        self.assertEqual(first.end, datetime(2026, 11, 29, 16, 0))
        self.assertEqual(first.fmt, "2D DUB")
        self.assertEqual(first.place, "Oborniki Śląskie")
        self.assertEqual(first.ticket_id, "1025102")

    def test_relative_url(self):
        self.assertEqual(
            self.items[1].url,
            "https://kulturalne-oborniki.bilety24.pl/kup-bilety/?id=1025103",
        )

    def test_dash_in_title_and_midnight(self):
        spider = [s for s in self.items if s.title.startswith("Spider")][0]
        self.assertEqual(spider.title, "Spider-Man - Daleko od domu")
        self.assertEqual(spider.end, datetime(2026, 12, 1, 1, 20))
        self.assertEqual(spider.fmt, "3D NAP")

    def test_event_ids(self):
        by_title = {s.title: s.event_id for s in self.items}
        self.assertEqual(by_title["Hokus: Królestwo magii (Dubbing)"], "171089")
        self.assertEqual(by_title["Spider-Man - Daleko od domu"], "171200")
        # film bez własnego linku nie dostaje cudzego id
        self.assertIsNone(by_title["Film bez strony"])

    def test_event_page(self):
        info = parser.parse_event_page(EVENT_HTML, "https://x.pl/wydarzenie/?id=1")
        self.assertEqual(info.title, "Hokus: Królestwo magii (Dubbing)")
        self.assertTrue(info.poster.startswith("https://image.bilety24.pl/"))
        # dłuższy akapit wygrywa z ucięty og:description, kontakt jest pomijany
        self.assertTrue(info.description.startswith("Pełny opis filmu"))

    def test_event_page_real_structure(self):
        info = parser.parse_event_page(REAL_EVENT_HTML, "https://x.pl/wydarzenie/?id=171091")
        self.assertEqual(info.director, "Peter Farrelly")
        self.assertEqual(info.duration, "128’")
        self.assertEqual(info.production, "USA 2026")
        self.assertEqual(info.language, "angielski")
        self.assertEqual(info.genre, "biograficzny, dramat")
        # dane techniczne nie trafiają do opisu, akapity są zachowane
        self.assertEqual(
            info.description,
            "Lewy, prawy, unik i cios. Pierwszy akapit opisu.\n\n"
            "Nowy Jork, połowa lat 70. Drugi akapit opisu.",
        )
        self.assertNotIn("czytaj więcej", info.description)

    def test_event_page_without_poster(self):
        info = parser.parse_event_page("<html></html>", "https://x.pl/w/?id=1")
        self.assertEqual(info.poster, "")
        self.assertEqual(info.description, "")

    def test_markdown(self):
        md = parser.render_markdown(self.items[:2])
        self.assertIn("**Hokus: Królestwo magii (Dubbing)**", md)
        self.assertIn("[15:15 2D DUB](", md)
        self.assertEqual(parser.render_markdown([]), "Brak seansów.")


if __name__ == "__main__":
    unittest.main()
