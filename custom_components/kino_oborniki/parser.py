"""Parser strony repertuaru bilety24 - czysty Python, bez zależności od Home Assistanta.

Seanse są rozpoznawane po linkach do zakupu biletów, np.:

    <a href=".../kup-bilety/?id=1025102"
       title="Kup bilet - Film: Hokus: Królestwo magii (Dubbing) - 2026-11-29 15:15 - 16:00 - Oborniki Śląskie">
       15:15 2D DUB</a>

Film (plakat, opis) jest na stronie wydarzenia ``/wydarzenie/?id=...``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timedelta
from urllib.parse import parse_qs, urljoin, urlparse

from bs4 import BeautifulSoup

TITLE_RE = re.compile(
    r"^\s*Kup bilet\s*-\s*"
    r"(?:(?P<kind>Film):\s*)?"
    r"(?P<title>.+?)\s*-\s*"
    r"(?P<date>\d{4}-\d{2}-\d{2})\s+(?P<start>\d{1,2}:\d{2})"
    r"(?:\s*-\s*(?P<end>\d{1,2}:\d{2}))?"
    r"(?:\s*-\s*(?P<place>.+?))?\s*$",
    re.S,
)
TIME_PREFIX_RE = re.compile(r"^\s*\d{1,2}:\d{2}\s*")

# linie z danymi technicznymi na początku bloku opisu
META_PREFIXES = {
    "reż.": "director",
    "czas:": "duration",
    "produkcja:": "production",
    "język:": "language",
    "gatunek:": "genre",
}
# inne takie linie - pomijamy w opisie
IGNORED_META = ("obsada:", "scenariusz:", "premiera:", "kraj:", "muzyka:", "zdjęcia:", "wiek:")

# akapity, które na pewno nie są opisem filmu
BOILERPLATE = ("cookie", "adres:", "tel.", "regulamin", "polityka prywatności")

WEEKDAYS_PL = [
    "Poniedziałek",
    "Wtorek",
    "Środa",
    "Czwartek",
    "Piątek",
    "Sobota",
    "Niedziela",
]


@dataclass(frozen=True)
class Screening:
    """Pojedynczy seans (czas lokalny, bez strefy)."""

    ticket_id: str
    title: str
    start: datetime
    end: datetime | None
    fmt: str
    place: str
    url: str
    event_id: str | None = None

    def as_dict(self) -> dict:
        """Postać do atrybutów encji."""
        return {
            "title": self.title,
            "event_id": self.event_id,
            "date": self.start.date().isoformat(),
            "start": self.start.strftime("%H:%M"),
            "end": self.end.strftime("%H:%M") if self.end else None,
            "format": self.fmt or None,
            "place": self.place or None,
            "url": self.url,
        }


@dataclass(frozen=True)
class FilmInfo:
    """Dane filmu ze strony wydarzenia."""

    title: str
    poster: str
    description: str
    url: str
    director: str = ""
    duration: str = ""
    production: str = ""
    language: str = ""
    genre: str = ""

    def as_dict(self) -> dict:
        return {
            "title": self.title,
            "poster": self.poster or None,
            "description": self.description or None,
            "url": self.url,
            "director": self.director or None,
            "duration": self.duration or None,
            "production": self.production or None,
            "language": self.language or None,
            "genre": self.genre or None,
        }


def _norm(text: str) -> str:
    return " ".join(text.split()).casefold()


def _parse_time(day: str, hhmm: str) -> datetime:
    return datetime.strptime(f"{day} {hhmm}", "%Y-%m-%d %H:%M")


def _event_id(href: str) -> str | None:
    if "/wydarzenie/" not in href:
        return None
    ids = parse_qs(urlparse(href).query).get("id")
    return ids[0] if ids else None


def _link_event_id(link) -> str | None:
    return _event_id(link.get("href") or "")


def _resolve_event_id(ticket, ticket_title: str, event_links, by_text) -> str | None:
    """Ustala, do którego filmu należy link do biletu."""
    wanted = _norm(ticket_title)

    # 1) poprzedni w dokumencie link do wydarzenia, jeśli jego tekst pasuje do tytułu
    prev = ticket.find_previous("a", href=lambda h: bool(h) and _event_id(h))
    prev_text = _norm(prev.get_text(" ", strip=True)) if prev else ""
    if prev and prev_text and wanted.startswith(prev_text):
        return _link_event_id(prev)

    # 2) najdłuższy tekst linku wydarzenia będący początkiem tytułu
    matches = [key for key in by_text if wanted.startswith(key)]
    if matches:
        return by_text[max(matches, key=len)]

    # 3) poprzedni link bez tekstu (np. sam obrazek) - wtedy nie ma z czym porównać
    if prev and not prev_text:
        return _link_event_id(prev)
    return None


def parse_repertoire(html: str, base_url: str) -> list[Screening]:
    """Zwraca posortowaną listę seansów znalezionych w HTML-u strony."""
    soup = BeautifulSoup(html, "html.parser")
    found: dict[str, Screening] = {}

    event_links = soup.select('a[href*="/wydarzenie/"]')
    by_text: dict[str, str] = {}
    for link in event_links:
        text = _norm(link.get_text(" ", strip=True))
        event_id = _link_event_id(link)
        if text and event_id:
            by_text.setdefault(text, event_id)

    for link in soup.select('a[href*="kup-bilety"]'):
        match = TITLE_RE.match(link.get("title") or "")
        if not match:
            continue

        url = urljoin(base_url, link["href"])
        query = parse_qs(urlparse(url).query)
        ticket_id = (query.get("id") or [url])[0]

        start = _parse_time(match["date"], match["start"])
        end = None
        if match["end"]:
            end = _parse_time(match["date"], match["end"])
            if end < start:  # seans kończy się po północy
                end += timedelta(days=1)

        text = link.get_text(" ", strip=True)
        fmt = TIME_PREFIX_RE.sub("", text).strip()
        title = match["title"].strip()

        found[ticket_id] = Screening(
            ticket_id=ticket_id,
            title=title,
            start=start,
            end=end,
            fmt=fmt,
            place=(match["place"] or "").strip(),
            url=url,
            event_id=_resolve_event_id(link, title, event_links, by_text),
        )

    return sorted(found.values(), key=lambda s: (s.start, s.title))


POSTER_HOST = "image.bilety24.pl"


def _find_poster(soup: BeautifulSoup, page_url: str) -> str:
    """Adres plakatu filmu. og:image bywa logo kina (svg), więc szukamy ostrożnie."""
    # 0) właściwe miejsce plakatu: <div class="title-image"><img src="..."></div>
    for img in soup.select("div.title-image img"):
        for attr in ("src", "data-src", "data-lazy-src"):
            url = urljoin(page_url, (img.get(attr) or "").strip())
            if url.startswith("https://") and not url.lower().split("?")[0].endswith(".svg"):
                return url

    candidates: list[str] = []

    # 1) zapas: obrazki na stronie z serwera plakatów bilety24
    for img in soup.find_all("img"):
        for attr in ("src", "data-src", "data-lazy-src"):
            if img.get(attr):
                candidates.append(img[attr])
    preferred = [c for c in candidates if POSTER_HOST in c]

    # 2) wszystkie og:image (jest ich kilka, część to logo)
    og = [
        tag.get("content", "")
        for tag in soup.find_all("meta", attrs={"property": "og:image"})
    ]
    og_preferred = [c for c in og if POSTER_HOST in c]

    for url in preferred + og_preferred + og:
        url = urljoin(page_url, url.strip())
        if url.startswith("https://") and not url.lower().split("?")[0].endswith(".svg"):
            return url
    return ""


def _description_block(soup: BeautifulSoup) -> tuple[dict[str, str], str] | None:
    """Dane techniczne i pełny opis z ``div.title-description-content``."""
    node = soup.select_one("div.title-description-content")
    if node is None:
        return None
    for br in node.find_all("br"):
        br.replace_with("\n")
    for read_more in node.select("p.read-more"):
        read_more.decompose()

    lines = [" ".join(line.split()) for line in node.get_text().split("\n")]
    meta: dict[str, str] = {}
    meta_idx: list[int] = []
    for i, line in enumerate(lines):
        low = line.casefold()
        for prefix, key in META_PREFIXES.items():
            if low.startswith(prefix):
                meta[key] = line[len(prefix):].strip()
                meta_idx.append(i)
                break
        else:
            if low.startswith(IGNORED_META):
                meta_idx.append(i)

    body = lines[max(meta_idx) + 1 :] if meta_idx else lines
    description = re.sub(r"\n{3,}", "\n\n", "\n".join(body)).strip()
    return meta, description


def parse_event_page(html: str, page_url: str) -> FilmInfo:
    """Plakat, dane i opis filmu ze strony wydarzenia."""
    soup = BeautifulSoup(html, "html.parser")

    def meta_tag(name: str) -> str:
        tag = soup.find("meta", attrs={"property": name}) or soup.find(
            "meta", attrs={"name": name}
        )
        return " ".join((tag.get("content") or "").split()) if tag else ""

    title = meta_tag("og:title")

    poster = _find_poster(soup, page_url)

    details: dict[str, str] = {}
    description = ""
    block = _description_block(soup)
    if block:
        details, description = block

    if not description:
        # awaryjnie: og:description (bywa ucięty) albo najdłuższy akapit w treści
        description = meta_tag("og:description")
        best = ""
        for paragraph in soup.find_all("p"):
            text = " ".join(paragraph.get_text(" ", strip=True).split())
            lowered = text.lower()
            if (
                80 <= len(text) <= 2000
                and not any(marker in lowered for marker in BOILERPLATE)
                and len(text) > len(best)
            ):
                best = text
        if len(best) > len(description):
            description = best

    return FilmInfo(
        title=title,
        poster=poster,
        description=description,
        url=page_url,
        **details,
    )


def render_markdown(screenings: list[Screening]) -> str:
    """Repertuar jednego dnia jako Markdown (do karty Markdown)."""
    if not screenings:
        return "Brak seansów."
    groups: dict[str, list[Screening]] = {}
    for item in sorted(screenings, key=lambda s: s.start):
        groups.setdefault(item.title, []).append(item)
    blocks = []
    for title, items in groups.items():
        times = " · ".join(
            f"[{s.start:%H:%M}{' ' + s.fmt if s.fmt else ''}]({s.url})" for s in items
        )
        blocks.append(f"**{title}**  \n{times}")
    return "\n\n".join(blocks)


def render_week_markdown(by_day: dict) -> str:
    """Repertuar kilku dni jako Markdown."""
    if not by_day:
        return "Brak seansów."
    parts = []
    for day in sorted(by_day):
        heading = f"{WEEKDAYS_PL[day.weekday()]} {day:%d.%m}"
        parts.append(f"### {heading}\n\n{render_markdown(by_day[day])}")
    return "\n\n".join(parts)
