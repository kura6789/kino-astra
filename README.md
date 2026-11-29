# Kino – repertuar (bilety24) dla Home Assistanta

Integracja pobiera repertuar kina ze strony
<https://kulturalne-oborniki.bilety24.pl/repertuar/> i udostępnia go jako sensory.

## Instalacja przez HACS
1. HACS → menu (trzy kropki) → **Własne repozytoria**.
2. Adres: `https://github.com/kura6789/kino-astra`, kategoria **Integracja**.
3. Pobierz „Kino – repertuar (bilety24)" i zrestartuj Home Assistanta.
4. Ustawienia → Urządzenia i usługi → Dodaj integrację → **Kino**.

## Gdzie zobaczyć repertuar (bez żadnej konfiguracji)
- **Panel „Kino" w pasku bocznym** – lista seansów pogrupowana po dniach i filmach,
  godziny są linkami do zakupu biletów.
- **Kalendarz** (panel „Kalendarz") – encja `calendar.kino_repertuar`, seanse jako wydarzenia.
- Opcjonalnie: karta na własnym dashboardzie (patrz niżej).

## Encje
| Encja | Opis |
|---|---|
| `sensor.kino_dzis` | liczba seansów dziś; atrybuty `screenings`, `markdown` |
| `sensor.kino_jutro` | j.w. na jutro |
| `sensor.kino_tydzien` | repertuar na wszystkie pobrane dni |
| `sensor.kino_najblizszy_seans` | czas najbliższego seansu, tytuł, link |
| `calendar.kino_repertuar` | seanse jako wydarzenia kalendarza |

## Karta na dashboard (opcjonalnie)
```yaml
type: markdown
title: Kino dziś
content: "{{ state_attr('sensor.kino_dzis', 'markdown') }}"
```

## Uwagi
Strona nie ma oficjalnego API – dane są odczytywane z HTML, więc zmiana układu
strony może wymagać poprawki parsera. Sprawdzenie na żywej stronie:
`pip install beautifulsoup4 && python3 tools/check_live.py`.
Testy: `python3 -m unittest discover -s tests`.
