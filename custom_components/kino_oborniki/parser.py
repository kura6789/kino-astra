"""Parser strony repertuaru bilety24 - czysty Python, bez zależności od Home Assistanta.

Seanse są rozpoznawane po linkach do zakupu biletów, np.:

    <a href=".../kup-bilety/?id=1025102"
       title="Kup bilet - Film: Hokus: Królestwo magii (Dubbing) - 2026-11-29 15:15 - 16:00 - Oborniki Śląskie">
       15:15 2D DUB</a>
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

    def as_dict(self) -> dict:
        """Postać do atrybutów encji."""
        return {
            "title": self.title,
            "date": self.start.date().isoformat(),
            "start": self.start.strftime("%H:%M"),
            "end": self.end.strftime("%H:%M") if self.end else None,
            "format": self.fmt or None,
            "place": self.place or None,
            "url": self.url,
        }


def _parse_time(day: str, hhmm: str) -> datetime:
    return datetime.strptime(f"{day} {hhmm}", "%Y-%m-%d %H:%M")


def parse_repertoire(html: str, base_url: str) -> list[Screening]:
    """Zwraca posortowaną listę seansów znalezionych w HTML-u strony."""
    soup = BeautifulSoup(html, "html.parser")
    found: dict[str, Screening] = {}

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

        found[ticket_id] = Screening(
            ticket_id=ticket_id,
            title=match["title"].strip(),
            start=start,
            end=end,
            fmt=fmt,
            place=(match["place"] or "").strip(),
            url=url,
        )

    return sorted(found.values(), key=lambda s: (s.start, s.title))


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
