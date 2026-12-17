"""Textebene von PDFs prüfen (ab 1.49.0) – ohne Home Assistant, blockierend (im Executor aufrufen).

Ein Scan ohne Texterkennung – etwa aus einer Scan-App, die exportiert hat, bevor ihre Texterkennung fertig war, oder
aus Fotos zusammengefügt – hat Seiten ohne Text: In Drive lässt sich darin weder suchen noch etwas markieren.
Paperless-ngx erkennt den Text beim Import selbst und legt eine archivierte Fassung mit Textebene an. Der Kern
(``_schritt_text``) ersetzt die Datei in Drive durch diese Fassung – aber nur, wenn ``lohnt`` nichts einzuwenden hat.
Das Original bleibt in Paperless.
"""

from __future__ import annotations

import io
from typing import Any

MIN_ZEICHEN = 10  # so viele Zeichen (ohne Leerraum) braucht eine Seite, damit sie als „mit Text“ gilt
MAX_SEITEN = 200  # längere PDFs werden nicht geprüft


def ist_pdf(daten: bytes) -> bool:
    """Beginnt wie ein PDF (die Kennung darf laut Norm innerhalb der ersten 1024 Bytes stehen)?"""
    return b"%PDF-" in bytes(daten[:1024])


def pruefen(daten: bytes, max_seiten: int = MAX_SEITEN) -> dict[str, Any]:
    """Seiten ohne Text zählen.

    Rückgabe: ``pdf`` (lesbares PDF), ``seiten`` (Anzahl), ``ohne_text`` (Seitennummern ab 1) und ``fehler`` (leer
    oder kurzer Grund, warum nicht geprüft wurde – dann ist ``ohne_text`` leer und nichts wird ersetzt).
    """
    aus: dict[str, Any] = {"pdf": False, "seiten": 0, "ohne_text": [], "fehler": ""}
    if not ist_pdf(daten):
        aus["fehler"] = "kein PDF"
        return aus
    try:
        from pypdf import PdfReader  # noqa: PLC0415 – erst hier, damit die Logik ohne pypdf importierbar bleibt

        leser = PdfReader(io.BytesIO(daten))
        if leser.is_encrypted:
            try:
                offen = leser.decrypt("")
            except Exception:  # noqa: BLE001 – z. B. fehlende Bibliothek für AES
                offen = 0
            if not offen:
                aus["fehler"] = "verschlüsselt"
                return aus
        seiten = leser.pages
        anzahl = len(seiten)
    except Exception as err:  # noqa: BLE001 – kaputte Dateien sind kein Fehler des Assistenten
        aus["fehler"] = f"nicht lesbar ({type(err).__name__})"
        return aus
    aus.update(pdf=True, seiten=anzahl)
    if anzahl > max_seiten:
        aus["fehler"] = f"mehr als {max_seiten} Seiten"
        return aus
    for nr in range(anzahl):
        try:
            text = seiten[nr].extract_text() or ""
        except Exception:  # noqa: BLE001 – Text nicht auslesbar: Die Seite hat aber Schriften, zählt also als „mit Text“
            continue
        if sum(1 for zeichen in text if not zeichen.isspace()) < MIN_ZEICHEN:
            aus["ohne_text"].append(nr + 1)
    return aus


def lohnt(vorher: dict[str, Any], nachher: dict[str, Any]) -> str:
    """Datei durch die Fassung aus Paperless ersetzen? Leer = ja, sonst der Grund (Text für die Karte).

    Nur bei gleicher Seitenzahl, wenn keine Seite Text verliert und mindestens eine Seite welchen bekommt.
    """
    if not nachher.get("pdf") or nachher.get("fehler"):
        return "Die Fassung aus Paperless ist kein lesbares PDF – nichts ersetzt."
    if int(nachher.get("seiten") or 0) != int(vorher.get("seiten") or 0):
        return (f"Die Fassung aus Paperless hat {int(nachher.get('seiten') or 0)} statt "
                f"{int(vorher.get('seiten') or 0)} Seiten – nichts ersetzt.")
    alt, neu = set(vorher.get("ohne_text") or []), set(nachher.get("ohne_text") or [])
    if neu - alt:
        return "In der Fassung aus Paperless fehlt Text, den die Datei hat – nichts ersetzt."
    if len(neu) >= len(alt):
        return "Paperless hat auf den Seiten ohne Text auch nichts erkannt (leer oder unleserlich?)."
    return ""
