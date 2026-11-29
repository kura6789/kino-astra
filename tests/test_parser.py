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
  <a href="/kup-bilety/?id=1025200"
     title="Kup bilet - Film: Spider-Man - Daleko od domu - 2026-11-30 23:30 - 01:20 - Oborniki Śląskie">23:30 3D NAP</a>
  <a href="/kup-bilety/?id=1">Bez tytułu</a>
  <a href="/inne/">Inny link</a>
</div>
"""


class ParserTest(unittest.TestCase):
    def setUp(self):
        self.items = parser.parse_repertoire(HTML, BASE)

    def test_count_and_dedupe(self):
        self.assertEqual(len(self.items), 3)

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
        last = self.items[2]
        self.assertEqual(last.title, "Spider-Man - Daleko od domu")
        self.assertEqual(last.end, datetime(2026, 12, 1, 1, 20))
        self.assertEqual(last.fmt, "3D NAP")

    def test_markdown(self):
        md = parser.render_markdown(self.items[:2])
        self.assertIn("**Hokus: Królestwo magii (Dubbing)**", md)
        self.assertIn("[15:15 2D DUB](", md)
        self.assertEqual(parser.render_markdown([]), "Brak seansów.")


if __name__ == "__main__":
    unittest.main()
