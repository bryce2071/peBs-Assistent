"""Dateien im Konfigurationsordner (blockierend – im Executor aufrufen).

- ``<config>/pebs_assistent/eingang/<id>/`` – hochgeladene Datei, bis Drive und Paperless sie haben.
- ``<config>/pebs_assistent/eingang/stapel-<kennung>/`` – Seiten, die zu einem Dokument zusammengefügt werden.
- ``<config>/pebs_assistent/sofort.json`` – Token und Adresse der geplanten Aufgabe (Rechte 600).
- ``<config>/pebs_assistent/pdf_passwoerter.json`` – Passwörter für PDFs mit Passwort (ab 1.57.0, Rechte 600).
- ``<config>/pebs_assistent/mails/<id>.txt`` – Text einer Mail aus dem Postfach (fällt mit der Mail aus der Liste).
- ``anweisung/`` im Paket – kurzer Text für die Claude-Aufgaben und Arbeitsanweisung (Dienst ``anweisung``).
"""

from __future__ import annotations

import contextlib
import json
import os
import shutil
import stat
from typing import Any


def schreiben(pfad: str, daten: bytes) -> None:
    os.makedirs(os.path.dirname(pfad), exist_ok=True)
    tmp = pfad + ".tmp"
    with open(tmp, "wb") as datei:
        datei.write(daten)
    os.replace(tmp, pfad)


def lesen(pfad: str) -> bytes:
    with open(pfad, "rb") as datei:
        return datei.read()


def vorhanden(pfad: str) -> bool:
    return bool(pfad) and os.path.isfile(pfad)


def ordner_loeschen(pfad: str) -> None:
    if pfad and os.path.isdir(pfad):
        shutil.rmtree(pfad, ignore_errors=True)


def teile_liste(ordner: str) -> list[str]:
    """Dateien eines Stapels in der Reihenfolge der Nummern (Dateinamen beginnen mit 001-, 002- …)."""
    if not os.path.isdir(ordner):
        return []
    return sorted(os.path.join(ordner, n) for n in os.listdir(ordner) if not n.endswith(".tmp"))


def unterordner(ordner: str) -> list[str]:
    if not os.path.isdir(ordner):
        return []
    return [n for n in os.listdir(ordner) if os.path.isdir(os.path.join(ordner, n))]


def sofort_lesen(pfad: str) -> dict[str, Any]:
    """Token und Adresse der geplanten Aufgabe; fehlt die Datei oder ist sie unlesbar: {}.
    Lockerere Rechte als 600 werden dabei verschärft."""
    if not os.path.exists(pfad):
        return {}
    with contextlib.suppress(OSError):
        if stat.S_IMODE(os.stat(pfad).st_mode) != 0o600:
            os.chmod(pfad, 0o600)
    try:
        with open(pfad, encoding="utf-8") as datei:
            daten = json.load(datei)
    except (OSError, ValueError):
        return {}
    return daten if isinstance(daten, dict) else {}


def sofort_schreiben(pfad: str, daten: dict[str, Any] | None) -> None:
    """Token/Adresse atomar mit Rechten 600 schreiben; ``None`` löscht die Datei."""
    if daten is None:
        if os.path.exists(pfad):
            os.remove(pfad)
        return
    os.makedirs(os.path.dirname(pfad), exist_ok=True)
    tmp = pfad + ".tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as datei:
        json.dump(daten, datei)
        datei.flush()
        os.fsync(datei.fileno())
    with contextlib.suppress(OSError):
        os.chmod(tmp, 0o600)
    os.replace(tmp, pfad)


# Geheime JSON-Dateien (Rechte 600) – genauso wie sofort.json, z. B. die Passwörter für PDFs (ab 1.57.0)
geheim_lesen = sofort_lesen
geheim_schreiben = sofort_schreiben


def text_schreiben(pfad: str, text: str) -> None:
    schreiben(pfad, str(text or "").encode("utf-8"))


def text_lesen(pfad: str) -> str:
    """Text einer Datei – "" wenn es sie nicht gibt."""
    try:
        with open(pfad, encoding="utf-8", errors="replace") as datei:
            return datei.read()
    except OSError:
        return ""


def loeschen(pfad: str) -> None:
    with contextlib.suppress(OSError):
        os.remove(pfad)


def dateien_in(ordner: str) -> list[str]:
    if not os.path.isdir(ordner):
        return []
    return [n for n in os.listdir(ordner) if os.path.isfile(os.path.join(ordner, n))]


ANWEISUNG_ORDNER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "anweisung")


def anweisung_lesen() -> dict[str, str]:
    """Kurzer Text für die Claude-Aufgaben (aufgabe.md) und Arbeitsanweisung (arbeitsanweisung.md) aus dem Paket."""
    aus = {}
    for name in ("aufgabe", "arbeitsanweisung"):
        with open(os.path.join(ANWEISUNG_ORDNER, f"{name}.md"), encoding="utf-8") as datei:
            aus[name] = datei.read().strip()
    return aus
