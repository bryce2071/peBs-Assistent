"""Eine Zeile eines Kassenzettels als Bild (ab 1.101.0) – blockierend, im Executor aufrufen.

Für Zeilen, deren Text sich nicht lesen ließ: Der Preis steht meist trotzdem im erkannten Text der archivierten PDF, und
damit auch seine Stelle auf der Seite. Gesucht werden die Preise aller Zeilen des Bons der Reihe nach (von oben); so ist
auch bei gleichen Preisen klar, welche Zeile gemeint ist. Findet sich der Preis selbst nicht, zeigt der Ausschnitt den
Bereich zwischen den gefundenen Nachbarzeilen (``genau`` False). Ohne Text oder ohne Scan: ``None``.
"""

from __future__ import annotations

import io
import re
from statistics import median
from typing import Any

from .seiten import MAX_SEITEN, SeitenFehler, _scan_der_seite, ist_pdf

BREITE = 1100  # Pixel des Ausschnitts
ZEILE = 0.02  # Zeilenhöhe als Anteil der Seite, wenn sie sich nicht messen lässt
ZEILE_GRENZEN = (0.006, 0.05)
UMFELD = 1.6  # so viele Zeilen darüber und darunter mit ins Bild
MARKIERUNG = (255, 236, 170)
_PREIS = re.compile(r"(?<![\d.,])(\d{1,5})\s?[.,]\s?(\d{2})(?![\d.,]*\d)")

Stelle = tuple[int, float, int]  # Seite, Höhe von oben (0–1), Betrag in Cent


def preise_lesen(text: str) -> list[int]:
    """Beträge eines Textstücks in Cent, ohne Vorzeichen."""
    return [int(m.group(1)) * 100 + int(m.group(2)) for m in _PREIS.finditer(text or "")]


def _von_oben(seite: Any, x: float, y: float) -> float:
    """Punkt der PDF-Seite → Höhe von oben (0–1), so wie die Seite angezeigt wird (/Rotate)."""
    kasten = seite.mediabox
    b, h = float(kasten.width) or 1.0, float(kasten.height) or 1.0
    u, v = (x - float(kasten.left)) / b, (y - float(kasten.bottom)) / h
    return {0: 1 - v, 90: 1 - u, 180: v, 270: u}[int(seite.get("/Rotate") or 0) % 360 // 90 * 90]


def stellen(leser: Any, max_seiten: int = MAX_SEITEN) -> list[Stelle]:
    """Alle Beträge im erkannten Text mit ihrer Stelle, von oben nach unten."""
    aus: list[Stelle] = []
    for nr, seite in enumerate(list(leser.pages)[:max_seiten], start=1):
        stuecke: list[tuple[float, float, str]] = []

        def merken(text: str, cm: Any, tm: Any, _schrift: Any, _groesse: Any, ziel: Any = stuecke, s: Any = seite) -> None:
            if not (text or "").strip():
                return
            x = float(tm[4]) * float(cm[0]) + float(tm[5]) * float(cm[2]) + float(cm[4])
            y = float(tm[4]) * float(cm[1]) + float(tm[5]) * float(cm[3]) + float(cm[5])
            ziel.append((_von_oben(s, x, y), x, text))

        try:
            seite.extract_text(visitor_text=merken)
        except Exception:  # noqa: BLE001 – eine Seite ohne brauchbaren Text soll die anderen nicht verhindern
            continue
        # Texterkennung liefert oft einzelne Wörter: gleiche Höhe gehört zusammen („4 ,00“ in zwei Stücken)
        zeilen: list[list[tuple[float, float, str]]] = []
        for st in sorted(stuecke):
            if zeilen and abs(zeilen[-1][-1][0] - st[0]) < 0.004:
                zeilen[-1].append(st)
            else:
                zeilen.append([st])
        for z in zeilen:
            text = " ".join(t.strip() for _y, _x, t in sorted(z, key=lambda t: t[1]))
            hoehe = median(y for y, _x, _t in z)
            if 0 <= hoehe <= 1:
                aus += [(nr, hoehe, c) for c in preise_lesen(text)]
    return aus


def zuordnen(preise: list[int], gefunden: list[Stelle]) -> list[int | None]:
    """Je Bonzeile die Stelle ihres Preises (Index) – die längste gemeinsame Folge, bei gleich guten die oberste."""
    n, m = len(preise), len(gefunden)
    laenge = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(n - 1, -1, -1):
        for j in range(m - 1, -1, -1):
            laenge[i][j] = max(laenge[i + 1][j], laenge[i][j + 1],
                               laenge[i + 1][j + 1] + 1 if preise[i] == gefunden[j][2] else 0)
    aus: list[int | None] = [None] * n
    i = j = 0
    while i < n and j < m:
        if preise[i] == gefunden[j][2] and laenge[i][j] == laenge[i + 1][j + 1] + 1:
            aus[i] = j
            i, j = i + 1, j + 1
        elif laenge[i][j] == laenge[i][j + 1]:
            j += 1
        else:
            i += 1
    return aus


def lage(leser: Any, preise: list[float], nr: int) -> dict[str, Any] | None:
    """Wo steht Zeile nr (ab 1)? {seite, oben, unten, zeile, genau} – Höhen als Anteil der Seite – oder None."""
    if not 1 <= nr <= len(preise):
        return None
    gefunden = stellen(leser)
    treffer = zuordnen([round(abs(p) * 100) for p in preise], gefunden)
    orte = {i: gefunden[j] for i, j in enumerate(treffer) if j is not None}
    if not orte:
        return None
    abstaende = [orte[i + 1][1] - orte[i][1] for i in orte if i + 1 in orte and orte[i][0] == orte[i + 1][0]]
    zeile = min(max(median(abstaende) if abstaende else ZEILE, ZEILE_GRENZEN[0]), ZEILE_GRENZEN[1])
    if ort := orte.get(nr - 1):
        seite, hoehe, _ = ort
        # die Stelle ist die Grundlinie der Schrift: die Zeile steht darüber
        return {"seite": seite, "oben": hoehe - 0.85 * zeile, "unten": hoehe + 0.25 * zeile, "zeile": zeile, "genau": True}
    davor = max((i for i in orte if i < nr - 1), default=None)
    danach = min((i for i in orte if i > nr - 1), default=None)
    if davor is not None and danach is not None and orte[davor][0] == orte[danach][0]:
        return {"seite": orte[davor][0], "oben": orte[davor][1] + 0.25 * zeile,
                "unten": max(orte[danach][1] - 0.85 * zeile, orte[davor][1] + zeile), "zeile": zeile, "genau": False}
    i = davor if davor is not None else danach
    seite, hoehe, _ = orte[i]
    mitte = hoehe + (nr - 1 - i) * zeile
    if not 0 < mitte < 1:
        return None
    return {"seite": seite, "oben": mitte - 1.5 * zeile, "unten": mitte + zeile, "zeile": zeile, "genau": False}


def ausschnitt(daten: bytes, preise: list[float], nr: int) -> tuple[bytes, dict[str, Any]] | None:
    """Bild der Zeile (JPEG, die Zeile hell unterlegt, etwas Umfeld) und ihre Lage – None, wenn sie sich nicht findet."""
    from PIL import Image, ImageChops, ImageOps  # noqa: PLC0415
    from pypdf import PdfReader  # noqa: PLC0415

    if not daten or not ist_pdf(daten):
        return None
    try:
        leser = PdfReader(io.BytesIO(daten))
        if leser.is_encrypted:
            leser.decrypt("")
        ort = lage(leser, preise, nr)
        bild = _scan_der_seite(leser.pages[ort["seite"] - 1]) if ort else None
    except Exception as err:  # noqa: BLE001 – pypdf wirft je nach Schaden verschiedene Fehler
        raise SeitenFehler("Das PDF lässt sich nicht lesen.") from err
    if ort is None or bild is None:
        return None
    b, h = bild.size
    rand = UMFELD * ort["zeile"]
    y0, y1 = max(0, int((ort["oben"] - rand) * h)), min(h, int((ort["unten"] + rand) * h))
    if y1 - y0 < 8:
        return None
    stueck = ImageOps.autocontrast(bild.crop((0, y0, b, y1)).convert("L"), cutoff=1).convert("RGB")
    z0, z1 = max(0, int(ort["oben"] * h) - y0), min(y1 - y0, int(ort["unten"] * h) - y0)
    if z1 > z0:
        band = stueck.crop((0, z0, b, z1))
        stueck.paste(ImageChops.multiply(band, Image.new("RGB", band.size, MARKIERUNG)), (0, z0))
    if b > BREITE:
        stueck = stueck.resize((BREITE, max(1, round(stueck.height * BREITE / b))), Image.Resampling.LANCZOS)
    puffer = io.BytesIO()
    stueck.save(puffer, "JPEG", quality=85)
    return puffer.getvalue(), ort


def diagnose(daten: bytes, preise: list[float]) -> dict[str, Any]:
    """Warum findet sich eine Zeile (nicht)? Nur Zahlen, kein Text – für den Dienst ``bonzeile`` (ab 1.101.1)."""
    from pypdf import PdfReader  # noqa: PLC0415

    if not daten or not ist_pdf(daten):
        return {"pdf": False, "bytes": len(daten or b"")}
    aus: dict[str, Any] = {"pdf": True, "seiten": []}
    try:
        leser = PdfReader(io.BytesIO(daten))
        if leser.is_encrypted:
            leser.decrypt("")
        for seite in list(leser.pages)[:MAX_SEITEN]:
            text = seite.extract_text() or ""
            bilder = []
            res = seite.get("/Resources")
            xo = res.get_object().get("/XObject") if res is not None else None
            for ref in (xo.get_object().values() if xo is not None else []):
                o = ref.get_object()
                bilder.append([str(o.get("/Subtype")), o.get("/Width"), o.get("/Height"), str(o.get("/Filter"))])
            aus["seiten"].append({"breite": float(seite.mediabox.width), "hoehe": float(seite.mediabox.height),
                                  "drehung": seite.get("/Rotate"), "zeichen": len(text),
                                  "betraege_im_text": preise_lesen(text)[:20], "bilder": bilder[:10],
                                  "scan": _scan_der_seite(seite) is not None})
        gefunden = stellen(leser)
        aus["stellen"] = [[n, round(h, 4), c] for n, h, c in gefunden[:30]]
        aus["zuordnung"] = zuordnen([round(abs(p) * 100) for p in preise], gefunden)
    except Exception as err:  # noqa: BLE001 – reine Diagnose
        aus["fehler"] = f"{type(err).__name__}: {err}"[:200]
    return aus
