"""GiroCode (ab 1.98.0): IBAN im Text finden und prüfen, Text nach EPC069-12, QR-Code.

Alle IBANs, Namen und Beträge sind frei erfunden (Prüfziffern passend berechnet).
"""

import pytest

from custom_components.pebs_assistent import girocode as g

IBAN = "DE17123456780000000001"
IBAN2 = "DE45876543210000000042"
EIGENE = "DE29111111110000000003"
AT = "AT701234500000000001"
NL = "NL87MUST0123456789"
CH = "CH38001234567890123A0"


def test_iban_pruefen():
    for iban in (IBAN, IBAN2, EIGENE, AT, NL, CH):
        assert g.gueltig(iban), iban
    assert g.gueltig("de17 1234 5678 0000 0000 01")
    assert not g.gueltig("DE18123456780000000001")  # Prüfziffer falsch
    assert not g.gueltig("DE1712345678000000001")  # zu kurz
    assert not g.gueltig("US17123456780000000001")  # nicht im SEPA-Raum
    assert not g.gueltig("DE17 1234 5678 **** **** 01")  # verdeckt
    assert g.anzeige(IBAN) == "DE17 1234 5678 0000 0000 01"
    assert g.kompakt(" de17 1234\n5678 0000 0000 01 ") == IBAN


def test_kennung_wie_kontoauszuege():
    # muss genau finanzguru.kennung in peBs Kontoauszüge sein – sonst findet der Assistent dort keine Buchungen
    assert g.kennung(IBAN) == g.kennung("de17 1234 5678 0000 0000 01") == "d1970e4a1d02"
    assert g.kennung("keine IBAN") == ""


def test_iban_im_text():
    text = (
        "Stadtwerke Musterstadt GmbH · Rechnung 2026-0815\n"
        "Wir buchen Abschläge künftig von Ihrem Konto IBAN DE29 1111 1111 0000 0000 03 ab.\n"
        "Ihre Kartennummer: DE12 **** **** **** **34\n"
        "Bitte überweisen Sie 128,45 € bis zum 15.01.2027.\n"
        "Kontoinhaber: Stadtwerke Musterstadt GmbH\n"
        "Bankverbindung: Musterbank · IBAN: DE17 1234 5678 0000 0000 01 · BIC: MUSTDEFFXXX\n"
        "Zweitbank: IBAN DE45876543210000000042\n"
        "Nochmals: DE17123456780000000001\n"
    )
    funde = g.im_text(text)
    assert [f["iban"] for f in funde] == [EIGENE, IBAN, IBAN2]  # jede einmal, verdeckte fallen weg
    eigen, haupt, zweit = funde
    assert eigen["eigen"] and eigen["rang"] == 0 and eigen["name"] == ""
    assert not haupt["eigen"] and haupt["rang"] == 2 and haupt["name"] == "Stadtwerke Musterstadt GmbH"
    assert haupt["bic"] == ""  # im EWR braucht der GiroCode keine BIC
    assert not zweit["eigen"] and zweit["rang"] == 1


def test_iban_mit_lesefehlern_und_bic_ausserhalb_des_ewr():
    # Texterkennung liest 0 als O und 1 als l – nur bei DE/AT behoben, und nur, wenn die Prüfziffer dann stimmt
    funde = g.im_text("IBAN: DE17 l234 5678 OOOO 0000 0l")
    assert [f["iban"] for f in funde] == [IBAN]
    assert g.im_text("IBAN: DE18 l234 5678 OOOO 0000 0l") == []
    # Schweiz: nicht im EWR – die BIC steht dabei und kommt mit
    funde = g.im_text("Empfänger: Muster AG, IBAN CH38 0012 3456 7890 123A 0, BIC MUSTCHZZ")
    assert funde[0]["iban"] == CH and funde[0]["bic"] == "MUSTCHZZ"
    assert funde[0]["name"] == "Muster AG"


def test_epc_text():
    text = g.epc_text("Stadtwerke Musterstadt GmbH", g.anzeige(IBAN), 128.45, "Rechnungsnummer 2026-0815")
    assert text.split("\n") == ["BCD", "002", "1", "SCT", "", "Stadtwerke Musterstadt GmbH", IBAN, "EUR128.45", "",
                                "", "Rechnungsnummer 2026-0815"]
    # ohne Betrag und Verwendungszweck: leere Felder am Ende fallen weg
    assert g.epc_text("Muster", IBAN).split("\n") == ["BCD", "002", "1", "SCT", "", "Muster", IBAN]
    # Gläubigerreferenz nach ISO 11649 kommt in das Feld dafür
    assert g.rf_gueltig("RF18 5390 0754 7034") and not g.rf_gueltig("RF19 5390 0754 7034")
    rf = g.epc_text("Muster", IBAN, 5, "RF18 5390 0754 7034").split("\n")
    assert rf[7:] == ["EUR5.00", "", "RF18539007547034"]  # Feld 10, Feld 11 (Freitext) bleibt weg
    # außerhalb des EWR nur mit BIC
    with pytest.raises(ValueError, match="BIC"):
        g.epc_text("Muster AG", CH, 10)
    assert g.epc_text("Muster AG", CH, 10, bic="MUSTCHZZ").split("\n")[4] == "MUSTCHZZ"
    for falsch in ({"iban": "DE18123456780000000001"}, {"betrag": 0}, {"betrag": 1e10}, {"name": "  "}):
        werte = {"name": "Muster", "iban": IBAN, "betrag": 1.0, **falsch}
        with pytest.raises(ValueError):
            g.epc_text(werte["name"], werte["iban"], werte["betrag"])
    # Name höchstens 70, Verwendungszweck höchstens 140 Zeichen, alles höchstens 331 Byte
    lang = g.epc_text("N" * 90, IBAN, 1, "Z" * 200).split("\n")
    assert len(lang[5]) == 70 and len(lang[10]) == 140
    assert len(g.epc_text("Ä" * 70, IBAN, 1, "Ü" * 140).encode()) <= g.EPC_MAX_BYTES


def _lesen(zeilen):
    """QR-Code zurücklesen: Formatbits, Maske, Zickzack, Blöcke mit Reed-Solomon-Prüfung, Byte-Modus."""
    n = len(zeilen)
    v = (n - 17) // 4
    m = [[c == "1" for c in reihe] for reihe in zeilen]
    stellen = [(8, i) for i in range(6)] + [(8, 7), (8, 8), (7, 8)] + [(14 - i, 8) for i in range(9, 15)]
    bits = sum(int(m[y][x]) << i for i, (x, y) in enumerate(stellen))
    zweite = [(n - 1 - i, 8) for i in range(8)] + [(8, n - 15 + i) for i in range(8, 15)]
    assert bits == sum(int(m[y][x]) << i for i, (x, y) in enumerate(zweite))  # beide Kopien gleich
    maske = ((bits ^ 0x5412) >> 10) & 7
    assert (bits ^ 0x5412) >> 13 == 0 and g._format_bits(maske) == bits  # Fehlerkorrektur M
    fest = g._Bild(v).fest
    f = g._MASKEN[maske]
    folge = []
    rechts = n - 1
    while rechts >= 1:
        if rechts == 6:
            rechts = 5
        for senkrecht in range(n):
            for j in range(2):
                x = rechts - j
                y = n - 1 - senkrecht if (rechts + 1) & 2 == 0 else senkrecht
                if not fest[y][x]:
                    folge.append(m[y][x] ^ (f(x, y) == 0))
        rechts -= 2
    worte = [int("".join("1" if b else "0" for b in folge[i:i + 8]), 2) for i in range(0, len(folge) // 8 * 8, 8)]
    anzahl, ecc = g._BLOECKE[v], g._ECC_JE_BLOCK[v]
    gesamt = g._rohmodule(v) // 8
    kurze, kurz_laenge = anzahl - gesamt % anzahl, gesamt // anzahl
    bloecke: list[list[int]] = [[] for _ in range(anzahl)]
    k = 0
    for i in range(kurz_laenge + 1):
        for j in range(anzahl):
            if i != kurz_laenge - ecc or j >= kurze:
                bloecke[j].append(worte[k])
                k += 1
    daten = []
    for j, block in enumerate(bloecke):
        d = kurz_laenge - ecc + (0 if j < kurze else 1)
        assert g._rest(block[:d], g._teiler(ecc)) == block[d:]
        daten += block[:d]
    bitfolge = "".join(f"{b:08b}" for b in daten)
    assert bitfolge[:4] == "0100"
    lb = 8 if v <= 9 else 16
    laenge = int(bitfolge[4:4 + lb], 2)
    return bytes(int(bitfolge[4 + lb + 8 * i:12 + lb + 8 * i], 2) for i in range(laenge)).decode()


def test_qr_code():
    epc = g.epc_text("Stadtwerke Müsterstadt GmbH", IBAN, 128.45, "Rechnungsnummer 2026-0815")
    zeilen = g.qr(epc)
    assert 84 < len(epc.encode()) <= 106  # mehr als Version 5 fasst, passt in Version 6
    assert len(zeilen) == 41 and all(len(z) == 41 for z in zeilen)
    assert zeilen[0][:7] == zeilen[0][-7:] == zeilen[-1][:7] == "1111111"  # Suchmuster in drei Ecken
    assert zeilen[6][8:-8] == "10" * ((41 - 16) // 2) + "1"  # Taktmuster
    assert _lesen(zeilen) == epc
    for text in ("A", "x" * 14, "y" * 84, "ä" * 60, "z" * 287, "w" * 331):  # Grenzen der Versionen, bis 13
        z = g.qr(text)
        assert _lesen(z) == text
        assert len(z) <= 4 * g.QR_MAX_VERSION + 17
    with pytest.raises(ValueError):
        g.qr("w" * 332)


# ---------------------------------------------------------------- im Assistenten (Knopf „GiroCode“)

class KontoauszuegeMitKennung:
    """Wie peBs Kontoauszüge ab 1.49.0: Feld „kennung“ (nur die Prüfsumme) im Dienst buchungen – die Antwort zählt
    Buchungen mit genau dieser Gegen-IBAN, eigene Überweisungen an eine andere und sagt, ob es ein eigenes Konto ist.
    kennt_kennung=False: ältere Version, deren Schema das Feld ablehnt."""

    def __init__(self, hass, buchungen, kennt_kennung=True):
        from test_kern import FakeKontoauszuege

        self.ka = FakeKontoauszuege(hass, buchungen)
        self.kennt_kennung = kennt_kennung
        self.filter: list[dict] = []
        hass.services.async_register("pebs_kontoauszuege", "buchungen", self._buchungen)

    async def _buchungen(self, call):
        f = dict(call.data)
        self.filter.append(dict(f))
        k = f.pop("kennung", None)
        if k is not None and not self.kennt_kennung:
            raise ValueError("extra keys not allowed @ data['kennung']")
        woerter = str(f.pop("empfaenger", "") or "").split()
        erg = await self.ka._buchungen(type(call)(call.domain, call.service, f, call.context))
        if k:
            treffer = [b for b in self.ka.buchungen if (f.get("richtung") != "aus" or b["betrag"] < 0)
                       and all(w in b["gegenpartei"].lower() for w in woerter)]
            gleich = [b for b in treffer if b.get("gegen_kennung") == k]
            anders = [b for b in treffer if b.get("gegen_kennung") not in (None, "", k) and b["betrag"] < 0
                      and "berweisung" in b.get("umsatzart", "")]

            def neueste(liste):
                b = max(liste, key=lambda x: x["datum"], default=None)
                return {"datum": b["datum"], "betrag": b["betrag"], "umsatzart": b.get("umsatzart", "")} if b else None

            erg["kennung"] = {"gleich": len(gleich), "gleich_zuletzt": neueste(gleich),
                              "ueberwiesen_anders": len(anders), "anders_zuletzt": neueste(anders),
                              "eigenes_konto": any(b.get("konto_kennung") == k for b in self.ka.buchungen)}
        return erg


RECHNUNG = (
    "Stadtwerke Musterstadt GmbH · Musterweg 1 · 12345 Musterstadt\n"
    "Rechnung 4711 vom 01.12.2026 – bitte überweisen Sie 123,45 € bis zum 20.12.2026.\n"
    "Ihre Bankverbindung für Erstattungen: IBAN DE29 1111 1111 0000 0000 03\n"
    "Bankverbindungen: Musterbank IBAN DE17 1234 5678 0000 0000 01 · Beispielbank IBAN DE45 8765 4321 0000 0000 42\n"
)


@pytest.mark.asyncio
async def test_girocode_im_assistenten(hass, paperless, webdav):
    import json

    from conftest import dienst, einrichten
    from test_kern import NUR_ZAHLUNG, ausgewertet, buchung

    kern = await einrichten(hass, paperless, webdav)
    paperless.text = RECHNUNG
    frueher = buchung(1, "2026-11-04", -118.20, "Stadtwerke Musterstadt", "Rechnung 4600")
    frueher.update(gegen_kennung=g.kennung(IBAN2), umsatzart="Überweisung")
    gehalt = buchung(2, "2026-11-30", 2000.0, "Muster GmbH", "Gehalt")
    gehalt.update(konto_kennung=g.kennung(EIGENE), umsatzart="Gutschrift")
    ka = KontoauszuegeMitKennung(hass, [frueher, gehalt])
    d = await ausgewertet(hass, kern, auswertung=NUR_ZAHLUNG)
    await hass.spaeter_ausloesen()

    erg = await kern.girocode(d["id"])
    assert erg["ok"], erg
    # die eigene IBAN fällt weg; die schon bezahlte IBAN steht vorn und ist gewählt
    assert [k["iban"] for k in erg["kandidaten"]] == [IBAN2, IBAN]
    assert [k["art"] for k in erg["kandidaten"]] == ["bekannt", "anders"]
    assert erg["iban"] == IBAN2 and erg["iban_anzeige"] == "DE45 8765 4321 0000 0000 42" and erg["quelle"] == "text"
    assert erg["pruefung"]["text"] == ("Bekannt: Mit dieser IBAN gibt es eine Buchung in den Kontoauszügen – zuletzt am "
                                       "04.11.2026 (118,20 €).")
    assert (erg["name"], erg["betrag"], erg["zweck"]) == ("Stadtwerke Musterstadt", 123.45, "Rechnungsnummer 4711")
    assert _lesen(erg["qr"]) == g.epc_text("Stadtwerke Musterstadt", IBAN2, 123.45, "Rechnungsnummer 4711")

    # die andere IBAN der Rechnung: bisher ging das Geld an diesen Empfänger woandershin – Warnung
    erg = await kern.girocode(d["id"], iban=g.anzeige(IBAN))
    assert erg["iban"] == IBAN and erg["pruefung"]["art"] == "anders"
    assert "gingen bisher an eine andere IBAN – zuletzt am 04.11.2026" in erg["pruefung"]["text"]
    # eingetippt: falsch abgeschrieben bzw. eine, die nicht auf der Rechnung steht
    falsch = await kern.girocode(d["id"], iban="DE18 1234 5678 0000 0000 01")
    assert not falsch["ok"] and falsch["eingabe"] and "Prüfziffer" in falsch["fehler"]
    erg = await kern.girocode(d["id"], iban=AT)
    assert erg["ok"] and erg["quelle"] == "hand" and erg["iban"] == AT and erg["qr"]

    # an peBs Kontoauszüge geht nur die Kennung, nie die IBAN – und gespeichert wird keine
    alles = json.dumps(ka.filter) + json.dumps(kern.daten, default=str)
    for iban in (IBAN, IBAN2, EIGENE, AT):
        assert iban not in alles and g.anzeige(iban) not in alles
    assert any(f.get("kennung") == g.kennung(IBAN2) for f in ka.filter)

    # bezahlt: kein GiroCode mehr
    assert (await dienst(hass, "zahlung", aktion="bezahlt", id=d["id"]))["ok"]
    assert (await kern.girocode(d["id"]))["ok"] is False


@pytest.mark.asyncio
async def test_girocode_ohne_iban_und_mit_alten_kontoauszuegen(hass, paperless, webdav):
    from conftest import einrichten
    from test_kern import NUR_ZAHLUNG, ausgewertet

    kern = await einrichten(hass, paperless, webdav)
    paperless.text = "Rechnung 4711 – Betrag 123,45 €. IBAN: DE12 **** **** **** **34"
    KontoauszuegeMitKennung(hass, [], kennt_kennung=False)
    d = await ausgewertet(hass, kern, auswertung=NUR_ZAHLUNG)
    await hass.spaeter_ausloesen()
    erg = await kern.girocode(d["id"])
    assert erg["ok"] and erg["iban"] == "" and erg["qr"] == [] and erg["kandidaten"] == []
    assert "bitte von der Rechnung abschreiben" in erg["hinweis"]
    assert erg["name"] == "Stadtwerke Musterstadt" and erg["betrag"] == 123.45
    # eingetippt – peBs Kontoauszüge vor 1.49.0 kann die IBAN nicht prüfen, der GiroCode kommt trotzdem
    erg = await kern.girocode(d["id"], iban=IBAN)
    assert erg["ok"] and erg["qr"] and erg["pruefung"]["art"] == "ungeprueft"
    assert "ab Version 1.49.0" in erg["pruefung"]["text"]
