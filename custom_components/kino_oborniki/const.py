"""Stałe integracji Kino (bilety24)."""

from datetime import timedelta

DOMAIN = "kino_oborniki"

CONF_URL = "url"
CONF_DAYS = "days"
CONF_CALENDAR = "calendar"

DEFAULT_NAME = "Kino"
DEFAULT_URL = "https://kulturalne-oborniki.bilety24.pl/repertuar/"
DEFAULT_DAYS = 7
DEFAULT_CALENDAR = False

# Odświeżanie raz dziennie o 00:05 (czas lokalny HA); przy błędzie ponawiamy co 30 min
REFRESH_HOUR = 0
REFRESH_MINUTE = 5
RETRY_DELAY = timedelta(minutes=30)
MAX_RETRIES = 4

HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; HomeAssistant-kino_oborniki/0.1)",
    "Accept-Language": "pl",
}
