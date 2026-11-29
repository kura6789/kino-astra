"""Stałe integracji Kino (bilety24)."""

from datetime import timedelta

DOMAIN = "kino_oborniki"

CONF_URL = "url"
CONF_DAYS = "days"

DEFAULT_NAME = "Kino"
DEFAULT_URL = "https://kulturalne-oborniki.bilety24.pl/repertuar/"
DEFAULT_DAYS = 7

UPDATE_INTERVAL = timedelta(hours=2)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; HomeAssistant-kino_oborniki/0.1)",
    "Accept-Language": "pl",
}
