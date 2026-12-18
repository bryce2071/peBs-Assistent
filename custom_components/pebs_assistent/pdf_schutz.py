"""PDFs mit Passwort entsperren (ab 1.57.0) – ohne Home Assistant, blockierend (im Executor aufrufen).

Ein PDF mit Passwort (z. B. eine Gehaltsabrechnung) kann weder Paperless noch Claude lesen. Der Assistent probiert
beim Eingang die hinterlegten Passwörter der Reihe nach; passt eins, schreibt pypdf eine Fassung ohne Passwort. Sie
wird geprüft (ohne Verschlüsselung, gleiche Seitenzahl), bevor sie die Datei ersetzt.

Nur ein Rechte-Passwort (das PDF öffnet ohne Passwort, nur Drucken o. Ä. ist gesperrt) bleibt, wie es ist – solche
PDFs lassen sich lesen, und eine neue Fassung würde z. B. eine digitale Signatur ungültig machen.
"""

from __future__ import annotations

import io
from typing import Any

MAX_PASSWORT = 127  # Zeichen – mehr erlaubt die PDF-Norm nicht (AES-256: 127 Bytes)
MAX_NAME = 60


def ist_pdf(daten: bytes) -> bool:
    """Beginnt wie ein PDF (die Kennung darf laut Norm innerhalb der ersten 1024 Bytes stehen)?"""
    return b"%PDF-" in bytes(daten[:1024])


def passwort_sauber(wert: Any) -> str | None:
    """Passwort aus der Eingabe: 1–127 Zeichen, ohne Steuerzeichen; Leerzeichen am Rand gehören dazu."""
    text = wert if isinstance(wert, str) else ""
    if not text or len(text) > MAX_PASSWORT or any(ord(z) < 32 or ord(z) == 127 for z in text):
        return None
    return text


def name_sauber(wert: Any) -> str:
    return " ".join(str(wert or "").split())[:MAX_NAME]


def _leser(daten: bytes) -> Any:
    from pypdf import PdfReader  # noqa: PLC0415 – erst hier, damit die Logik ohne pypdf importierbar bleibt

    return PdfReader(io.BytesIO(daten))


def _oeffnen(leser: Any, passwort: str) -> bool:
    """Passwort probieren – Fehler beim Prüfen (kaputte Verschlüsselungsangaben) zählen wie „passt nicht“."""
    from pypdf.errors import DependencyError  # noqa: PLC0415

    try:
        return bool(leser.decrypt(passwort))
    except DependencyError:
        raise
    except Exception:  # noqa: BLE001 – pypdf wirft je nach Schaden verschiedene Fehler
        return False


def braucht_passwort(daten: bytes) -> bool:
    """Lässt sich das PDF nur mit Passwort öffnen? (Unlesbare Dateien und Rechte-Passwörter: nein.)"""
    if not daten or not ist_pdf(daten):
        return False
    try:
        leser = _leser(daten)
        return bool(leser.is_encrypted) and not _oeffnen(leser, "")
    except Exception:  # noqa: BLE001 – auch DependencyError: dann ist es eben nicht sicher
        return False


def oeffnen(leser: Any, passwoerter: list[tuple[str, str]]) -> bool:
    """Verschlüsselten PdfReader zum Lesen öffnen – ohne Passwort (nur Rechte-Passwort) oder mit einem der
    hinterlegten. Für das Zusammenfügen von Seiten; False, wenn keins passt oder eine Bibliothek fehlt."""
    for passwort in ["", *(p for _kennung, p in passwoerter if p)]:
        try:
            if _oeffnen(leser, passwort):
                return True
        except Exception:  # noqa: BLE001 – z. B. DependencyError: dann eben nicht
            return False
    return False


def _signiert(leser: Any) -> bool:
    """Trägt das PDF eine digitale Signatur? (Die gilt in einer neu geschriebenen Fassung nicht mehr.)"""
    try:
        form = leser.trailer["/Root"].get("/AcroForm")
        form = form.get_object() if form is not None else None
        return bool(form is not None and int(form.get("/SigFlags", 0)) & 1)
    except Exception:  # noqa: BLE001 – nur ein Hinweis
        return False


def entsperren(daten: bytes, passwoerter: list[tuple[str, str]]) -> dict[str, Any]:
    """PDF mit Passwort öffnen und ohne Passwort neu schreiben.

    ``passwoerter``: [(Kennung, Passwort)] in der Reihenfolge, in der sie probiert werden.
    Rückgabe ``status``:
    - ``offen``: kein PDF, keine Verschlüsselung oder nur ein Rechte-Passwort – nichts zu tun (``daten`` None),
    - ``unlesbar``: pypdf kann das PDF gar nicht lesen – ob es ein Passwort hat, ist unklar (``fehler`` = Grund);
      der Eingang lässt es durch wie bisher,
    - ``entsperrt``: ``daten`` = die Fassung ohne Passwort, ``passwort`` = Kennung des passenden Passworts,
    - ``falsch``: zum Öffnen ist ein Passwort nötig, keins der hinterlegten passt (``versucht`` = wie viele),
    - ``fehler``: hat ein Passwort, ließ sich aber nicht entsperren (``fehler`` = kurzer Grund für die Karte).
    Dazu ``seiten`` und ``signiert`` (nur bei ``entsperrt``).
    """
    aus: dict[str, Any] = {"status": "offen", "daten": None, "passwort": "", "fehler": "", "seiten": 0,
                           "signiert": False, "versucht": 0}
    if not daten or not ist_pdf(daten):
        return aus
    try:
        from pypdf import PdfWriter  # noqa: PLC0415
        from pypdf.errors import DependencyError  # noqa: PLC0415
    except ImportError:  # pragma: no cover – steht in den requirements
        return {**aus, "status": "fehler", "fehler": "pypdf fehlt"}
    try:
        leser = _leser(daten)
        if not leser.is_encrypted:
            return aus
        if _oeffnen(leser, ""):  # nur Rechte-Passwort: öffnet ohne Passwort, bleibt, wie es ist
            return aus
    except DependencyError:
        return {**aus, "status": "fehler", "fehler": "Für diese Verschlüsselung fehlt Home Assistant eine Bibliothek "
                                                     "(cryptography)."}
    except Exception as err:  # noqa: BLE001 – kaputte Dateien sind kein Fehler des Assistenten
        return {**aus, "status": "unlesbar", "fehler": f"Das PDF lässt sich nicht lesen ({type(err).__name__})."}
    passend = ""
    try:
        for kennung, passwort in passwoerter:
            if not passwort:
                continue
            aus["versucht"] += 1
            leser = _leser(daten)  # je Versuch frisch – ein fehlgeschlagener Versuch hinterlässt nichts
            if _oeffnen(leser, passwort):
                passend = kennung
                break
    except DependencyError:
        return {**aus, "status": "fehler", "fehler": "Für diese Verschlüsselung fehlt Home Assistant eine Bibliothek "
                                                     "(cryptography)."}
    except Exception as err:  # noqa: BLE001
        return {**aus, "status": "fehler", "fehler": f"Das PDF lässt sich nicht lesen ({type(err).__name__})."}
    if not passend:
        return {**aus, "status": "falsch"}
    try:
        seiten = len(leser.pages)
        signiert = _signiert(leser)
        try:  # ganzes Dokument samt Angaben (Titel, Autor), ohne Verschlüsselung
            schreiber = PdfWriter(clone_from=leser)
        except TypeError:  # pragma: no cover – sehr alte pypdf ohne clone_from
            schreiber = PdfWriter()
            schreiber.clone_document_from_reader(leser)
        puffer = io.BytesIO()
        schreiber.write(puffer)
        neu = puffer.getvalue()
        kontrolle = _leser(neu)
        if kontrolle.is_encrypted or len(kontrolle.pages) != seiten:
            return {**aus, "status": "fehler", "fehler": "Die Fassung ohne Passwort ist nicht vollständig – nichts "
                                                         "ersetzt."}
    except Exception as err:  # noqa: BLE001
        return {**aus, "status": "fehler", "fehler": f"Die Fassung ohne Passwort ließ sich nicht schreiben "
                                                     f"({type(err).__name__})."}
    return {**aus, "status": "entsperrt", "daten": neu, "passwort": passend, "seiten": seiten, "signiert": signiert}
