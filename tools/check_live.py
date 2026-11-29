"""Sprawdza parser na prawdziwej stronie - uruchom na swoim komputerze.

    pip install beautifulsoup4
    python3 tools/check_live.py [adres_repertuaru]
"""

import importlib.util
import pathlib
import sys
import urllib.request
from datetime import date

URL = sys.argv[1] if len(sys.argv) > 1 else "https://kulturalne-oborniki.bilety24.pl/repertuar/"

spec = importlib.util.spec_from_file_location(
    "kino_parser",
    pathlib.Path(__file__).parent.parent / "custom_components" / "kino_oborniki" / "parser.py",
)
parser = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = parser
spec.loader.exec_module(parser)

full = f"{URL}?b24_day={date.today().isoformat()}"
req = urllib.request.Request(full, headers={"User-Agent": "Mozilla/5.0"})
html = urllib.request.urlopen(req, timeout=20).read().decode("utf-8", "replace")

pathlib.Path("repertuar_debug.html").write_text(html, encoding="utf-8")
items = parser.parse_repertoire(html, URL)

print(f"Pobrano {len(html)} znaków, linków 'kup-bilety': {html.count('kup-bilety')}")
print(f"Rozpoznano seansów: {len(items)}\n")
for s in items:
    print(f"{s.start:%Y-%m-%d %H:%M}  {s.title}  [{s.fmt}]  {s.url}")
ids = [s.event_id for s in items if s.event_id]
print(f"\nSeansów z rozpoznanym id filmu: {len(ids)}/{len(items)}")
if ids:
    from urllib.parse import urljoin
    page = urljoin(URL, f"/wydarzenie/?id={ids[0]}")
    req = urllib.request.Request(page, headers={"User-Agent": "Mozilla/5.0"})
    ehtml = urllib.request.urlopen(req, timeout=20).read().decode("utf-8", "replace")
    info = parser.parse_event_page(ehtml, page)
    print(f"Film: {info.title}\nPlakat: {info.poster or 'BRAK'}\nOpis: {info.description[:300] or 'BRAK'}")
if not items:
    print("Nic nie rozpoznano - wyślij mi plik repertuar_debug.html, dopasuję parser.")
