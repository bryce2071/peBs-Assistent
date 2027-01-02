"""Fremde Bilder für die gemeinsame Ansicht holen (ab 1.122.0), z. B. das Titelbild einer Meldung in peBs News: Der Browser
darf Bilder anderer Seiten zeigen, aber nicht zum Drucken lesen. Geholt werden nur Bilder über https von Adressen im
Internet – nie aus dem eigenen Netz –, gespeichert wird nichts."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any
from urllib.parse import urljoin, urlsplit

import aiohttp

MAX_BYTES = 20 * 1024 * 1024
MAX_WEITER = 4
TYPEN = {"image/jpeg", "image/jpg", "image/pjpeg", "image/png", "image/webp", "image/gif", "image/avif", "image/bmp",
         "image/svg+xml"}  # SVG (Vereinslogos) zeigt die Ansicht nur als <img> – darin läuft kein Programm und lädt nichts nach
KOPF = {"User-Agent": "Mozilla/5.0 (compatible; HomeAssistant-peBs-Assistent)", "Accept": "image/*"}


class BildFehler(Exception):
    """Das Bild lässt sich nicht holen – mit Text für die Karte."""


async def holen(sitzung: Any, url: str, oeffentlich: Callable[[str], Awaitable[bool]]) -> tuple[bytes, str]:
    """Bild und Typ. ``oeffentlich`` prüft den Namen jeder Station, auch nach einer Weiterleitung."""
    for _ in range(MAX_WEITER):
        try:
            teile = urlsplit(url)
            ok = (teile.scheme == "https" and teile.hostname and teile.port in (None, 443) and not teile.username)
        except ValueError:
            ok = False
        if not ok or not await oeffentlich(teile.hostname):
            raise BildFehler("Diese Adresse holt Home Assistant nicht.")
        try:
            async with sitzung.get(url, headers=KOPF, allow_redirects=False,
                                   timeout=aiohttp.ClientTimeout(total=25)) as r:
                if r.status in (301, 302, 303, 307, 308) and r.headers.get("Location"):
                    url = urljoin(url, r.headers["Location"])
                    continue
                if r.status != 200:
                    raise BildFehler(f"Die Seite mit dem Bild antwortet mit Fehler {r.status}.")
                typ = (r.headers.get("Content-Type") or "").split(";")[0].strip().lower()
                if typ not in TYPEN:
                    raise BildFehler("Unter dieser Adresse liegt kein Bild.")
                daten = bytearray()
                async for stueck in r.content.iter_chunked(65536):
                    daten += stueck
                    if len(daten) > MAX_BYTES:
                        raise BildFehler("Das Bild ist zu groß.")
                return bytes(daten), typ
        except (aiohttp.ClientError, TimeoutError) as err:
            raise BildFehler("Die Seite mit dem Bild ist nicht erreichbar.") from err
    raise BildFehler("Die Adresse leitet zu oft weiter.")
