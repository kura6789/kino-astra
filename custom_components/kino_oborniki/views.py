"""Widok HTTP serwujący plakaty z pamięci integracji (omija hotlinking/CSP)."""

from __future__ import annotations

import re

from aiohttp import web

from homeassistant.components.http import HomeAssistantView

from .const import DOMAIN

POSTER_PATH = f"/api/{DOMAIN}/poster"


class KinoPosterView(HomeAssistantView):
    """Plakat filmu o danym id wydarzenia."""

    url = POSTER_PATH + "/{event_id}"
    name = f"api:{DOMAIN}:poster"
    # <img> nie wyśle tokenu; udostępniamy wyłącznie publiczne plakaty z kina
    requires_auth = False

    def __init__(self, posters: dict[str, tuple[bytes, str]]) -> None:
        self._posters = posters

    async def get(self, request: web.Request, event_id: str) -> web.Response:
        if not re.fullmatch(r"\d{1,12}", event_id) or event_id not in self._posters:
            return web.Response(status=404)
        data, content_type = self._posters[event_id]
        return web.Response(
            body=data,
            content_type=content_type.split(";")[0],
            headers={"Cache-Control": "public, max-age=86400"},
        )
