"""GiroCode (EPC-QR-Code) für Überweisungen – reine Logik ohne Home Assistant (ab 1.98.0).

- IBAN im Text einer Rechnung finden und prüfen: Länge je Land, Prüfziffer nach ISO 7064 (Mod 97-10). Bei DE und AT
  (nach der Prüfziffer nur Ziffern) werden Lesefehler der Texterkennung (O → 0, I/l → 1) nur übernommen, wenn die
  Prüfziffer danach stimmt. Eine IBAN direkt nach „Ihre IBAN“, „Ihr Konto“, „Zahlungspflichtiger“ u. Ä. ist die eigene
  und kommt nicht in den GiroCode (``eigen``).
- Kennung einer IBAN wie in peBs Kontoauszüge (finanzguru.kennung): Damit fragt der Assistent dort, ob es schon
  Buchungen mit dieser IBAN gibt – ohne die IBAN weiterzugeben. Ändert sich finanzguru.kennung, hier mitziehen.
- Text des GiroCodes nach EPC069-12 (Version 002, UTF-8; die BIC nur außerhalb des EWR) und der QR-Code dazu
  (Fehlerkorrektur M, Byte-Modus, höchstens Version 13 = 331 Byte wie im Standard).

Gespeichert wird keine IBAN – der Assistent liest sie bei jedem Abruf neu aus dem Text (kern.girocode).
"""

from __future__ import annotations

import hashlib
import re
import string
from collections import deque
from typing import Any

# Länge der IBAN je Land im SEPA-Raum
LAENGE: dict[str, int] = {
    "AD": 24, "AT": 20, "BE": 16, "BG": 22, "CH": 21, "CY": 28, "CZ": 24, "DE": 22, "DK": 18, "EE": 20, "ES": 24,
    "FI": 18, "FR": 27, "GB": 22, "GI": 23, "GR": 27, "HR": 21, "HU": 28, "IE": 22, "IS": 26, "IT": 27, "LI": 21,
    "LT": 20, "LU": 20, "LV": 21, "MC": 27, "MT": 31, "NL": 18, "NO": 15, "PL": 28, "PT": 25, "RO": 24, "SE": 24,
    "SI": 19, "SK": 24, "SM": 27, "VA": 22,
}
# Europäischer Wirtschaftsraum: dort braucht der GiroCode (Version 002) keine BIC
EWR = frozenset({"AT", "BE", "BG", "CY", "CZ", "DE", "DK", "EE", "ES", "FI", "FR", "GR", "HR", "HU", "IE", "IS",
                 "IT", "LI", "LT", "LU", "LV", "MT", "NL", "NO", "PL", "PT", "RO", "SE", "SI", "SK"})
_NUR_ZIFFERN = frozenset({"DE", "AT"})  # nach der Prüfziffer nur Ziffern – Lesefehler lassen sich beheben
_LESEFEHLER = str.maketrans({"O": "0", "I": "1", "L": "1"})  # l wird beim Suchen zu L
_ZEICHEN = frozenset(string.ascii_uppercase + string.digits)
_GROSS = str.maketrans(string.ascii_lowercase, string.ascii_uppercase)  # anders als upper(): „ß“ bleibt ein Zeichen
_START = re.compile(r"(?<![A-Z0-9])([A-Z]{2}) ?([0-9OIL]{2})")
_BIC = re.compile(r"\b(?:BIC|SWIFT)(?:[- ]?(?:CODE|NR\.?))?\s*[:\-]?\s*([A-Z]{6}[A-Z0-9]{2}(?:[A-Z0-9]{3})?)\b")

# Vor der IBAN (bis VOR_ZEICHEN Zeichen): die eigene Bankverbindung des Kunden …
_EIGEN = re.compile(r"\b(?:ihre?[mnrs]?|deine?[mnrs]?)\b\W+(?:[\w.-]+\W+){0,2}?"
                    r"(?:iban|konto|kontonummer|bankverbindung|bank)\b|"
                    r"\b(?:zahlungspflichtige[rn]?|kontoinhaber(?:in)?\s*\(zahler\)|von\s+ihrem|von\s+deinem)\b",
                    re.IGNORECASE)
# … bzw. die des Empfängers
_EMPFAENGER = re.compile(r"\b(?:unser(?:e[mnrs]?)?\s+(?:konto|bankverbindung)|bankverbindung|zahlbar|"
                         r"(?:ü|ue)berweis\w*|zahlungsempf(?:ä|ae)nger\w*|empf(?:ä|ae)nger\w*|beg(?:ü|ue)nstigte\w*)",
                         re.IGNORECASE)
_IBAN_WORT = re.compile(r"\biban\b", re.IGNORECASE)
VOR_ZEICHEN = 70
KANDIDATEN_MAX = 3  # so viele IBANs einer Rechnung prüft der Assistent und bietet sie zur Wahl an
# Name des Kontoinhabers in der Nähe der IBAN – nur mit Doppelpunkt oder Strich danach (sonst ist es ein Satz)
_INHABER = re.compile(r"\b(?:konto)?inhaber(?:in)?|\bzahlungsempf(?:ä|ae)nger(?:in)?|\bempf(?:ä|ae)nger(?:in)?|"
                      r"\bbeg(?:ü|ue)nstigte[rn]?", re.IGNORECASE)
_NAME_ENDE = re.compile(r"\s{2,}|\b(?:IBAN|BIC|SWIFT|Bank|Kto|Konto|BLZ)\b|[|;\n\r]", re.IGNORECASE)

EPC_MAX_BYTES = 331  # mehr nimmt der Standard nicht (Version 13, Fehlerkorrektur M)


# ---------------------------------------------------------------- IBAN


def kompakt(iban: Any) -> str:
    """Ohne Leerzeichen, in Großbuchstaben."""
    return re.sub(r"\s+", "", str(iban or "")).upper()


def gueltig(iban: Any) -> bool:
    """IBAN aus dem SEPA-Raum mit passender Länge und Prüfziffer (ISO 7064, Mod 97-10)."""
    s = kompakt(iban)
    if len(s) < 5 or LAENGE.get(s[:2]) != len(s) or not s.isascii() or not s.isalnum() or not s[2:4].isdigit():
        return False
    if s[:2] in _NUR_ZIFFERN and not s[4:].isdigit():
        return False
    return int("".join(str(int(c, 36)) for c in s[4:] + s[:4])) % 97 == 1


def anzeige(iban: Any) -> str:
    """In Vierergruppen, wie sie auf Rechnungen steht."""
    s = kompakt(iban)
    return " ".join(s[i:i + 4] for i in range(0, len(s), 4))


def kennung(iban: Any) -> str:
    """Prüfsumme statt IBAN – genau wie finanzguru.kennung in peBs Kontoauszüge (sonst findet sie dort nichts)."""
    s = re.sub(r"\s+", "", str(iban or "")).upper()
    if not re.fullmatch(r"[A-Z]{2}\d{2}[A-Z0-9]{8,30}", s):
        return ""
    return hashlib.sha256(f"pebs:{s}".encode()).hexdigest()[:12]


def _berichtigt(roh: str) -> str:
    """Die IBAN, wenn sie stimmt – bei DE und AT auch mit behobenen Lesefehlern; sonst ""."""
    if gueltig(roh):
        return roh
    if roh[:2] in _NUR_ZIFFERN:
        neu = roh[:2] + roh[2:].translate(_LESEFEHLER)
        if neu != roh and gueltig(neu):
            return neu
    return ""


def _name_bei(text: str, von: int, bis: int) -> str:
    """„Kontoinhaber: …“, „Empfänger: …“ bis zu 200 Zeichen vor oder nach der IBAN."""
    fenster_von = max(0, von - 200)
    stueck = text[fenster_von:bis + 200]
    beste = ""
    abstand = 10 ** 9
    for m in _INHABER.finditer(stueck):
        rest = stueck[m.end():]
        trenner = re.match(r"\s*[:\-–]\s*", rest)
        if not trenner:
            continue
        name = _NAME_ENDE.split(rest[trenner.end():], maxsplit=1)[0]
        name = re.sub(r"\s+", " ", name).strip(" ,.:-–")
        if len(name) < 3 or not re.search(r"[A-Za-zÄÖÜäöüß]", name) or _IBAN_WORT.search(name):
            continue
        a = abs(fenster_von + m.start() - von)
        if a < abstand:
            beste, abstand = name[:70].strip(), a
    return beste


def im_text(text: Any, anzahl: int = 5) -> list[dict[str, Any]]:
    """Gültige IBANs im Text, in der Reihenfolge des Textes (jede einmal): iban, stelle, eigen (steht nach „Ihre IBAN“
    o. Ä. – die eigene Bankverbindung), rang (2 = als Bankverbindung des Empfängers angekündigt, 1 = nach „IBAN“,
    0 = ohne Hinweis), name (Kontoinhaber, wenn er dabei steht) und bic (nur, wenn sie dabei steht)."""
    t = str(text or "")
    gross = t.translate(_GROSS)
    aus: dict[str, dict[str, Any]] = {}
    weiter = 0
    for m in _START.finditer(gross):
        if m.start() < weiter or len(aus) >= anzahl:
            continue
        land = m.group(1)
        laenge = LAENGE.get(land)
        if not laenge:
            continue
        zeichen = [land, m.group(2)]
        n, i = 4, m.end()
        while i < len(gross) and n < laenge:  # einzelne Leerzeichen dazwischen erlaubt, sonst endet die IBAN
            c = gross[i]
            if c in _ZEICHEN:
                zeichen.append(c)
                n += 1
                i += 1
            elif c == " " and i + 1 < len(gross) and gross[i + 1] in _ZEICHEN:
                i += 1
            else:
                break
        if n < laenge:
            continue
        iban = _berichtigt("".join(zeichen))
        if not iban:
            continue
        weiter = i
        if iban in aus:
            continue
        vor = t[max(0, m.start() - VOR_ZEICHEN):m.start()]
        # nur der Satz direkt davor zählt – ein Punkt mit Leerzeichen, ein Absatz beendet ihn
        vor = re.split(r"(?:\.\s|\n\s*\n)", vor)[-1]
        eigen = bool(_EIGEN.search(vor))
        rang = 2 if _EMPFAENGER.search(vor) else 1 if _IBAN_WORT.search(vor[-25:]) else 0
        bic = ""
        if land not in EWR:
            for b in _BIC.finditer(gross[max(0, m.start() - 150):i + 150]):
                if b.group(1)[4:6] == land:
                    bic = b.group(1)
                    break
        aus[iban] = {"iban": iban, "stelle": m.start(), "eigen": eigen, "rang": 0 if eigen else rang,
                     "name": "" if eigen else _name_bei(t, m.start(), i), "bic": bic}
    return list(aus.values())


def rf_gueltig(referenz: Any) -> bool:
    """Strukturierte Gläubigerreferenz nach ISO 11649 („RF18 5390 0754 7034“)."""
    s = kompakt(referenz)
    if not re.fullmatch(r"RF\d{2}[A-Z0-9]{1,21}", s):
        return False
    return int("".join(str(int(c, 36)) for c in s[4:] + s[:4])) % 97 == 1


# ---------------------------------------------------------------- Text des GiroCodes (EPC069-12)


def zeile(text: Any, laenge: int) -> str:
    """Eine Zeile ohne Umbrüche und doppelte Leerzeichen, höchstens laenge Zeichen."""
    return re.sub(r"\s+", " ", str(text or "")).strip()[:laenge].rstrip()


def epc_text(name: Any, iban: Any, betrag: float | None = None, zweck: Any = "", bic: Any = "") -> str:
    """Inhalt des GiroCodes: BCD, Version 002, UTF-8, SCT, BIC (nur außerhalb des EWR), Empfänger (70 Zeichen), IBAN,
    Betrag („EUR12.30“, darf fehlen), Zweck-Code (leer), Gläubigerreferenz (RF…) oder Verwendungszweck (140 Zeichen).
    ValueError mit einem Satz für die Karte, wenn etwas nicht passt."""
    iban = kompakt(iban)
    if not gueltig(iban):
        raise ValueError("Die IBAN stimmt nicht – Länge oder Prüfziffer passen nicht.")
    land = iban[:2]
    bic = kompakt(bic)
    if land in EWR:
        bic = ""
    elif not re.fullmatch(r"[A-Z]{6}[A-Z0-9]{2}(?:[A-Z0-9]{3})?", bic):
        raise ValueError(f"Für eine IBAN aus {land} braucht der GiroCode die BIC – sie steht nicht bei der IBAN.")
    name = zeile(name, 70)
    if not name:
        raise ValueError("Der Name des Empfängers fehlt.")
    summe = ""
    if betrag is not None:
        b = round(float(betrag), 2)
        if not 0.01 <= b <= 999999999.99:
            raise ValueError("Der Betrag passt nicht in einen GiroCode (0,01 bis 999.999.999,99 €).")
        summe = f"EUR{b:.2f}"
    rf = kompakt(zweck) if rf_gueltig(zweck) else ""
    frei = "" if rf else zeile(zweck, 140)
    zeilen = ["BCD", "002", "1", "SCT", bic, name, iban, summe, "", rf, frei]
    while len("\n".join(zeilen).encode()) > EPC_MAX_BYTES and zeilen[10]:  # Umlaute zählen doppelt
        zeilen[10] = zeilen[10][:-1].rstrip()
    while zeilen[-1] == "":  # leere Felder am Ende fallen weg
        zeilen.pop()
    text = "\n".join(zeilen)
    if len(text.encode()) > EPC_MAX_BYTES:
        raise ValueError("Zu viel Text für einen GiroCode.")
    return text


# ---------------------------------------------------------------- QR-Code (Fehlerkorrektur M, Byte-Modus)
# Aufbau wie in ISO/IEC 18004; die Tabellen gelten für Stufe M bis Version 13 – mehr braucht ein GiroCode nicht.

QR_MAX_VERSION = 13
_ECC_JE_BLOCK = (0, 10, 16, 26, 18, 24, 16, 18, 22, 22, 26, 30, 22, 22)
_BLOECKE = (0, 1, 1, 1, 2, 2, 4, 4, 4, 5, 5, 5, 8, 9)
_MASKEN = (
    lambda x, y: (x + y) % 2,
    lambda x, y: y % 2,
    lambda x, y: x % 3,
    lambda x, y: (x + y) % 3,
    lambda x, y: (x // 3 + y // 2) % 2,
    lambda x, y: x * y % 2 + x * y % 3,
    lambda x, y: (x * y % 2 + x * y % 3) % 2,
    lambda x, y: ((x + y) % 2 + x * y % 3) % 2,
)


def _rohmodule(v: int) -> int:
    """Module für Daten und Fehlerkorrektur (ohne Such-, Takt-, Ausrichtungs-, Format- und Versionsmuster)."""
    n = (16 * v + 128) * v + 64
    if v >= 2:
        a = v // 7 + 2
        n -= (25 * a - 10) * a - 55
        if v >= 7:
            n -= 36
    return n


def _datenbytes(v: int) -> int:
    return _rohmodule(v) // 8 - _ECC_JE_BLOCK[v] * _BLOECKE[v]


def _mal(x: int, y: int) -> int:
    """Multiplikation im Galoiskörper GF(256) mit dem Polynom 0x11D."""
    z = 0
    for i in reversed(range(8)):
        z = (z << 1) ^ ((z >> 7) * 0x11D)
        z ^= ((y >> i) & 1) * x
    return z


def _teiler(grad: int) -> list[int]:
    """Erzeugerpolynom der Reed-Solomon-Fehlerkorrektur (ohne den führenden Koeffizienten)."""
    erg = [0] * (grad - 1) + [1]
    wurzel = 1
    for _ in range(grad):
        for j in range(grad):
            erg[j] = _mal(erg[j], wurzel)
            if j + 1 < grad:
                erg[j] ^= erg[j + 1]
        wurzel = _mal(wurzel, 0x02)
    return erg


def _rest(daten: list[int], teiler: list[int]) -> list[int]:
    erg = [0] * len(teiler)
    for b in daten:
        faktor = b ^ erg.pop(0)
        erg.append(0)
        for i, koeff in enumerate(teiler):
            erg[i] ^= _mal(koeff, faktor)
    return erg


def _codewoerter(daten: bytes) -> tuple[int, list[int]]:
    """Kleinste Version, in die die Daten passen, und ihre Datenbytes (Modus, Länge, Daten, Ende, Füllbytes)."""
    for v in range(1, QR_MAX_VERSION + 1):
        laenge_bits = 8 if v <= 9 else 16
        if 4 + laenge_bits + 8 * len(daten) <= _datenbytes(v) * 8:
            break
    else:
        raise ValueError("Zu viel Text für einen GiroCode.")
    bits: list[int] = []

    def dazu(wert: int, n: int) -> None:
        bits.extend((wert >> i) & 1 for i in reversed(range(n)))

    dazu(0b0100, 4)
    dazu(len(daten), laenge_bits)
    for b in daten:
        dazu(b, 8)
    platz = _datenbytes(v) * 8
    dazu(0, min(4, platz - len(bits)))
    dazu(0, -len(bits) % 8)
    fuell = 0xEC
    while len(bits) < platz:
        dazu(fuell, 8)
        fuell ^= 0xEC ^ 0x11
    return v, [int("".join(map(str, bits[i:i + 8])), 2) for i in range(0, len(bits), 8)]


def _mit_korrektur(v: int, daten: list[int]) -> list[int]:
    """Datenbytes in Blöcke teilen, je Block die Fehlerkorrektur anhängen und alles verschränken."""
    anzahl, ecc = _BLOECKE[v], _ECC_JE_BLOCK[v]
    roh = _rohmodule(v) // 8
    kurze = anzahl - roh % anzahl
    kurz_laenge = roh // anzahl
    teiler = _teiler(ecc)
    bloecke: list[list[int]] = []
    k = 0
    for i in range(anzahl):
        n = kurz_laenge - ecc + (0 if i < kurze else 1)
        block = daten[k:k + n]
        k += n
        korrektur = _rest(block, teiler)
        if i < kurze:
            block = block + [0]  # Platzhalter, damit alle Blöcke gleich lang sind
        bloecke.append(block + korrektur)
    aus: list[int] = []
    for i in range(len(bloecke[0])):
        for j, block in enumerate(bloecke):
            if i != kurz_laenge - ecc or j >= kurze:
                aus.append(block[i])
    return aus


def _ausrichtung(v: int) -> list[int]:
    if v == 1:
        return []
    a = v // 7 + 2
    schritt = (v * 8 + a * 3 + 5) // (a * 4 - 4) * 2
    return [6] + [v * 4 + 17 - 7 - i * schritt for i in range(a - 1)][::-1]


def _format_bits(maske: int) -> int:
    daten = (0 << 3) | maske  # Fehlerkorrektur M hat die Formatbits 00
    rest = daten
    for _ in range(10):
        rest = (rest << 1) ^ ((rest >> 9) * 0x537)
    return ((daten << 10) | rest) ^ 0x5412


def _versions_bits(v: int) -> int:
    rest = v
    for _ in range(12):
        rest = (rest << 1) ^ ((rest >> 11) * 0x1F25)
    return v << 12 | rest


class _Bild:
    """Module des QR-Codes: dunkel und fest (Such-, Takt-, Ausrichtungs-, Format- und Versionsmuster)."""

    def __init__(self, v: int) -> None:
        self.v = v
        self.n = v * 4 + 17
        self.dunkel = [[False] * self.n for _ in range(self.n)]
        self.fest = [[False] * self.n for _ in range(self.n)]
        n = self.n
        for i in range(n):  # Taktmuster
            self.setzen(6, i, i % 2 == 0)
            self.setzen(i, 6, i % 2 == 0)
        for cx, cy in ((3, 3), (n - 4, 3), (3, n - 4)):  # Suchmuster samt hellem Rand
            for dy in range(-4, 5):
                for dx in range(-4, 5):
                    if 0 <= cx + dx < n and 0 <= cy + dy < n:
                        self.setzen(cx + dx, cy + dy, max(abs(dx), abs(dy)) not in (2, 4))
        pos = _ausrichtung(v)
        for i, px in enumerate(pos):  # Ausrichtungsmuster (nicht dort, wo die Suchmuster sitzen)
            for j, py in enumerate(pos):
                if (i, j) in ((0, 0), (0, len(pos) - 1), (len(pos) - 1, 0)):
                    continue
                for dy in range(-2, 3):
                    for dx in range(-2, 3):
                        self.setzen(px + dx, py + dy, max(abs(dx), abs(dy)) != 1)
        self.format(0)  # Platz reservieren – die richtige Maske kommt zum Schluss
        if v >= 7:
            bits = _versions_bits(v)
            for i in range(18):
                a, b = n - 11 + i % 3, i // 3
                self.setzen(a, b, (bits >> i) & 1 == 1)
                self.setzen(b, a, (bits >> i) & 1 == 1)

    def setzen(self, x: int, y: int, dunkel: bool) -> None:
        self.dunkel[y][x] = dunkel
        self.fest[y][x] = True

    def format(self, maske: int) -> None:
        bits = _format_bits(maske)
        n = self.n

        def bit(i: int) -> bool:
            return (bits >> i) & 1 == 1

        for i in range(6):
            self.setzen(8, i, bit(i))
        self.setzen(8, 7, bit(6))
        self.setzen(8, 8, bit(7))
        self.setzen(7, 8, bit(8))
        for i in range(9, 15):
            self.setzen(14 - i, 8, bit(i))
        for i in range(8):
            self.setzen(n - 1 - i, 8, bit(i))
        for i in range(8, 15):
            self.setzen(8, n - 15 + i, bit(i))
        self.setzen(8, n - 8, True)  # immer dunkel

    def daten(self, worte: list[int]) -> None:
        """Bytes im Zickzack von unten rechts in die freien Module."""
        i = 0
        n = self.n
        rechts = n - 1
        while rechts >= 1:
            if rechts == 6:
                rechts = 5
            for senkrecht in range(n):
                for j in range(2):
                    x = rechts - j
                    y = n - 1 - senkrecht if (rechts + 1) & 2 == 0 else senkrecht
                    if not self.fest[y][x] and i < len(worte) * 8:
                        self.dunkel[y][x] = (worte[i >> 3] >> (7 - (i & 7))) & 1 == 1
                        i += 1
            rechts -= 2

    def maskieren(self, maske: int) -> None:
        f = _MASKEN[maske]
        for y in range(self.n):
            for x in range(self.n):
                if not self.fest[y][x] and f(x, y) == 0:
                    self.dunkel[y][x] = not self.dunkel[y][x]

    def strafpunkte(self) -> int:
        """Bewertung nach ISO/IEC 18004 – die Maske mit den wenigsten Punkten liest sich am besten."""
        n = self.n
        m = self.dunkel
        punkte = 0

        def muster(verlauf: deque[int]) -> int:
            k = verlauf[1]
            kern = k > 0 and verlauf[2] == verlauf[4] == verlauf[5] == k and verlauf[3] == k * 3
            return int(kern and verlauf[0] >= k * 4 and verlauf[6] >= k) + int(kern and verlauf[6] >= k * 4
                                                                                 and verlauf[0] >= k)

        def merken(laenge: int, verlauf: deque[int]) -> None:
            if verlauf[0] == 0:
                laenge += n  # heller Rand vor dem ersten Lauf
            verlauf.appendleft(laenge)

        for zeilen in (m, [list(s) for s in zip(*m)]):
            for reihe in zeilen:
                farbe, lauf = False, 0
                verlauf: deque[int] = deque([0] * 7, 7)
                for zelle in reihe:
                    if zelle == farbe:
                        lauf += 1
                        if lauf == 5:
                            punkte += 3
                        elif lauf > 5:
                            punkte += 1
                    else:
                        merken(lauf, verlauf)
                        if not farbe:
                            punkte += muster(verlauf) * 40
                        farbe, lauf = zelle, 1
                if farbe:
                    merken(lauf, verlauf)
                    lauf = 0
                merken(lauf + n, verlauf)  # heller Rand nach dem letzten Lauf
                punkte += muster(verlauf) * 40
        for y in range(n - 1):
            for x in range(n - 1):
                if m[y][x] == m[y][x + 1] == m[y + 1][x] == m[y + 1][x + 1]:
                    punkte += 3
        dunkel = sum(sum(reihe) for reihe in m)
        gesamt = n * n
        punkte += ((abs(dunkel * 20 - gesamt * 10) + gesamt - 1) // gesamt - 1) * 10
        return punkte


def qr(text: str) -> list[str]:
    """QR-Code (Fehlerkorrektur M) als Zeilen aus „1“ (dunkel) und „0“ (hell) – ohne den hellen Rand, den der
    Leser braucht (vier Module rundum, zeichnet die Karte)."""
    v, worte = _codewoerter(str(text).encode("utf-8"))
    bild = _Bild(v)
    bild.daten(_mit_korrektur(v, worte))
    beste, punkte_beste = 0, None
    for maske in range(8):
        bild.maskieren(maske)
        bild.format(maske)
        punkte = bild.strafpunkte()
        if punkte_beste is None or punkte < punkte_beste:
            beste, punkte_beste = maske, punkte
        bild.maskieren(maske)  # zurück (XOR)
    bild.maskieren(beste)
    bild.format(beste)
    return ["".join("1" if d else "0" for d in reihe) for reihe in bild.dunkel]
