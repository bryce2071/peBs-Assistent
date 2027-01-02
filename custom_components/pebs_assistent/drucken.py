"""Drucken ohne Umweg über das Handy (ab 1.120.0): Die Karte zeichnet jede Seite als A4-Bild, Home Assistant schickt sie
über IPP (Internet Printing Protocol) an den Drucker, den die Home-Assistant-Integration „IPP“ schon kennt. Gespeichert
wird nichts. Jede Seite ist ein eigener Druckauftrag (JPEG nimmt jeder AirPrint-Drucker, PDF viele nicht)."""

from __future__ import annotations

import asyncio
import struct
from typing import Any
from urllib.parse import quote

import aiohttp

IPP = "ipp"
MAX_EXEMPLARE = 10
BEREIT_S = 180  # so lange auf einen beschäftigten Drucker warten
PAUSE_S = 4
DRUCKEN, FAEHIGKEITEN = 0x0002, 0x000B
BESCHAEFTIGT = (0x0506, 0x0507)  # not-accepting-jobs, busy
GRUENDE = {"media-empty": "kein Papier", "media-needed": "kein Papier", "media-jam": "Papierstau",
           "cover-open": "Abdeckung offen", "door-open": "Abdeckung offen", "marker-supply-empty": "Tinte leer",
           "input-tray-missing": "Papierfach fehlt"}


class DruckFehler(Exception):
    """Der Drucker ist nicht erreichbar oder lehnt ab – mit Text für die Karte."""


def drucker(hass: Any) -> list[dict[str, Any]]:
    """Alle Drucker aus der Integration „IPP“: Kennung, Name und Adresse."""
    aus = []
    for e in hass.config_entries.async_entries(IPP):
        d = e.data or {}
        if getattr(e, "disabled_by", None) or not d.get("host"):
            continue
        aus.append({"id": e.entry_id, "name": e.title or d.get("name") or "Drucker", "host": str(d["host"]),
                    "port": int(d.get("port") or 631), "pfad": "/" + str(d.get("base_path") or "/ipp/print").strip("/"),
                    "ssl": bool(d.get("ssl")), "pruefen": bool(d.get("verify_ssl"))})
    return aus


def _attribut(tag: int, name: str, wert: Any) -> bytes:
    roh = struct.pack(">i", wert) if tag in (0x21, 0x23) else str(wert).encode("utf-8")
    n = name.encode("ascii")
    return struct.pack(">BH", tag, len(n)) + n + struct.pack(">H", len(roh)) + roh


def anfrage(aktion: int, uri: str, *, titel: str = "", typ: str = "", exemplare: int = 1, farbe: bool = False,
            daten: bytes = b"") -> bytes:
    """IPP-Nachricht 1.1 bauen. Was der Drucker von den Auftragsangaben nicht kennt, lässt er weg."""
    aus = struct.pack(">BBHI", 1, 1, aktion, 1) + b"\x01"
    aus += _attribut(0x47, "attributes-charset", "utf-8") + _attribut(0x48, "attributes-natural-language", "de")
    aus += _attribut(0x45, "printer-uri", uri) + _attribut(0x42, "requesting-user-name", "Home Assistant")
    if aktion == DRUCKEN:
        name = (titel or "Dokument").encode("utf-8")[:200].decode("utf-8", "ignore")
        aus += _attribut(0x42, "job-name", name) + _attribut(0x49, "document-format", typ)
        aus += b"\x02" + _attribut(0x21, "copies", exemplare) + _attribut(0x44, "media", "iso_a4_210x297mm")
        aus += _attribut(0x44, "print-color-mode", "color" if farbe else "monochrome")
        aus += _attribut(0x44, "print-scaling", "fit")
    return aus + b"\x03" + daten


def antwort(roh: bytes) -> tuple[int, dict[str, list[Any]]]:
    """Status und Angaben einer IPP-Antwort."""
    if len(roh) < 8:
        raise DruckFehler("Der Drucker hat unverständlich geantwortet.")
    status = struct.unpack(">H", roh[2:4])[0]
    aus: dict[str, list[Any]] = {}
    i, name = 8, ""
    try:
        while i < len(roh) and roh[i] != 0x03:
            tag = roh[i]
            i += 1
            if tag < 0x10:  # neue Gruppe
                continue
            n = struct.unpack(">H", roh[i:i + 2])[0]
            if n:
                name = roh[i + 2:i + 2 + n].decode("utf-8", "replace")
            i += 2 + n
            w = struct.unpack(">H", roh[i:i + 2])[0]
            wert = roh[i + 2:i + 2 + w]
            i += 2 + w
            aus.setdefault(name, []).append(struct.unpack(">i", wert)[0] if tag in (0x21, 0x23) and w == 4
                                            else wert.decode("utf-8", "replace"))
    except (struct.error, IndexError) as err:
        raise DruckFehler("Der Drucker hat unverständlich geantwortet.") from err
    return status, aus


def stoerung(angaben: dict[str, list[Any]]) -> str:
    """Was gerade am Drucker fehlt (kein Papier, Papierstau …) – sonst „“."""
    return ", ".join(dict.fromkeys(t for g in angaben.get("printer-state-reasons") or [] for k, t in GRUENDE.items()
                                   if str(g).startswith(k) and not str(g).endswith("-report")))


async def _senden(sitzung: Any, d: dict[str, Any], nachricht: bytes) -> tuple[int, dict[str, list[Any]]]:
    url = f"{'https' if d['ssl'] else 'http'}://{d['host']}:{d['port']}{quote(d['pfad'])}"
    try:
        async with sitzung.post(url, data=nachricht, headers={"Content-Type": "application/ipp"},
                                timeout=aiohttp.ClientTimeout(total=120)) as r:
            roh = await r.read()
            if r.status != 200:
                raise DruckFehler(f"Der Drucker antwortet mit Fehler {r.status}.")
    except (aiohttp.ClientError, TimeoutError) as err:
        raise DruckFehler(f"„{d['name']}“ ist nicht erreichbar – eingeschaltet und im WLAN?") from err
    return antwort(roh)


async def seite_drucken(sitzung: Any, d: dict[str, Any], bild: bytes, *, titel: str, exemplare: int = 1,
                        farbe: bool = False) -> dict[str, Any]:
    """Eine Seite (JPEG) drucken; ist der Drucker noch mit der vorigen beschäftigt, warten."""
    if not bild.startswith(b"\xff\xd8\xff"):
        raise DruckFehler("Die Seite ist kein JPEG-Bild.")
    uri = f"ipp{'s' if d['ssl'] else ''}://{d['host']}:{d['port']}{d['pfad']}"
    _status, angaben = await _senden(sitzung, d, anfrage(FAEHIGKEITEN, uri))
    formate = [str(x).lower() for x in angaben.get("document-format-supported") or []]
    if formate and "image/jpeg" not in formate:
        raise DruckFehler(f"„{d['name']}“ nimmt keine JPEG-Bilder an, nur: {', '.join(formate)[:200]}.")
    if grund := stoerung(angaben):
        raise DruckFehler(f"„{d['name']}“ kann gerade nicht drucken: {grund}.")
    nachricht = anfrage(DRUCKEN, uri, titel=titel, typ="image/jpeg", farbe=farbe, daten=bild,
                        exemplare=max(1, min(MAX_EXEMPLARE, int(exemplare))))
    gewartet = 0
    while True:
        status, angaben = await _senden(sitzung, d, nachricht)
        if status not in BESCHAEFTIGT or gewartet >= BEREIT_S:
            break
        await asyncio.sleep(PAUSE_S)
        gewartet += PAUSE_S
    if status >= 0x0400:
        grund = " ".join(str(x) for x in angaben.get("status-message") or [])
        raise DruckFehler(f"„{d['name']}“ hat den Auftrag abgelehnt (0x{status:04x}{' – ' + grund if grund else ''}).")
    return {"ok": True, "auftrag": next(iter(angaben.get("job-id") or []), None)}
