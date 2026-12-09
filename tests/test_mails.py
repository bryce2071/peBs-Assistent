"""E-Mail-Postfach: Mails lesen, vorsortieren, an peBs Dexcom geben, von Claude auswerten lassen, zuordnen, als Dokument
übernehmen, in Gmail ablegen. Das Postfach ist ein Nachbau (``FakePostfach``); alle Beispieldaten sind frei erfunden."""

from __future__ import annotations

import base64
from datetime import timedelta
from email.message import EmailMessage
import io
from typing import Any

import pytest

import ha_attrappe
from conftest import ROUTINE, TOKEN, dienst, einrichten, fertig

from custom_components.pebs_assistent import mail_logik as ML
from custom_components.pebs_assistent import postfach
from custom_components.pebs_assistent.pdf_bauen import text_zu_pdf

PDF = b"%PDF-1.4\n% Rechnung 4711\n"


def roh_mail(von: str, betreff: str, text: str, *, html: str = "", anhaenge: list[tuple[str, str, bytes]] | None = None,
             liste: bool = False, logo: bool = False) -> bytes:
    msg = EmailMessage()
    msg["From"] = von
    msg["To"] = "Max Muster <max@example.org>"
    msg["Subject"] = betreff
    msg["Date"] = "Wed, 09 Dec 2026 10:15:00 +0100"
    msg["Message-ID"] = f"<{abs(hash(betreff))}@example.org>"
    if liste:
        msg["List-Unsubscribe"] = "<https://news.example.org/abmelden>"
    msg.set_content(text)
    if html:
        msg.add_alternative(html, subtype="html")
    if logo:
        msg.add_attachment(b"\x89PNG" + b"0" * 500, maintype="image", subtype="png", filename="logo.png",
                           disposition="inline")
    for name, typ, inhalt in anhaenge or []:
        haupt, _, unter = typ.partition("/")
        msg.add_attachment(inhalt, maintype=haupt, subtype=unter, filename=name)
    return msg.as_bytes()


RECHNUNG = roh_mail("Stadtwerke Musterstadt <rechnung@stadtwerke-musterstadt.de>", "Ihre Rechnung 4711",
                    "Guten Tag,\nanbei Ihre Rechnung über 123,45 €, zahlbar bis 20.12.2026.\nIBAN DE02120300000000202051",
                    html="<p>Guten Tag,</p><p>anbei Ihre <b>Rechnung</b> über 123,45 €, zahlbar bis 20.12.2026.</p>"
                         "<p>IBAN DE02120300000000202051</p>"
                         "<p><a href='https://portal.stadtwerke-musterstadt.de/login?x=1'>Zum Kundenportal</a></p>",
                    anhaenge=[("Rechnung_4711.pdf", "application/pdf", PDF)], logo=True)
DEXCOM = roh_mail("DHL Paket <noreply@dhl.de>", "Ihre Sendung von Dexcom kommt heute",
                  "Ihr Paket von Dexcom wird heute zwischen 10 und 14 Uhr zugestellt.")
NEWSLETTER = roh_mail("Musterladen <news@musterladen.example>", "Nur heute: 20 % auf alles",
                      "Jetzt sparen! https://musterladen.example/angebot?utm=1", liste=True)


def mail_aus(roh: bytes, uid: str, *, msgid: str, kategorie: str = "", labels: list[str] | None = None) -> dict:
    m = ML.mail_lesen(roh)
    m.pop("datum_roh", None)
    m.update(uid=uid, gm_msgid=msgid, gm_thrid=msgid, labels=labels or [], gelesen=False, gmail_wichtig=False,
             posteingang=True, groesse=len(roh), datum="2026-12-09T10:15+01:00", gmail_kategorie=kategorie)
    return m


class FakePostfach:
    """Gmail im Speicher: Mails je UID, Labels, gesetzte Labels."""

    def __init__(self) -> None:
        self.mails = {"101": (RECHNUNG, "1785000000000000101", ""),
                      "102": (DEXCOM, "1785000000000000102", "updates"),
                      "103": (NEWSLETTER, "1785000000000000103", "promotions")}
        self.labels = ["Finanzen", "Finanzen/Strom", "Verträge"]
        self.gesetzt: list[dict[str, Any]] = []
        self.abrufe: list[dict[str, Any]] = []
        self.textarten: list[str] = []
        self.fehler: Exception | None = None

    def abrufen(self, zugang, *, seit, bekannte, max_neu, text_len, tz):
        if self.fehler:
            raise self.fehler
        self.abrufe.append({"seit": seit, "bekannte": set(bekannte), "zugang": zugang})
        neu = [u for u in sorted(self.mails, reverse=True) if u not in bekannte]
        mails = [mail_aus(self.mails[u][0], u, msgid=self.mails[u][1], kategorie=self.mails[u][2])
                 for u in neu[:max_neu]]
        return {"gmail": True, "ordner": "[Gmail]/Alle Nachrichten", "uidvalidity": "7", "anzahl": len(self.mails),
                "neu": mails, "mehr": len(neu) > max_neu}

    def roh_holen(self, zugang, *, uid, gm_msgid="", uidvalidity=""):
        for u, (roh, msgid, _k) in self.mails.items():
            if msgid == gm_msgid or u == uid:
                return roh
        raise postfach.PostfachFehler("nicht gefunden")

    def labels_lesen(self, zugang):
        return list(self.labels)

    def label_setzen(self, zugang, *, uid, gm_msgid, label, archivieren, anlegen):
        self.gesetzt.append({"uid": uid, "label": label, "archivieren": archivieren})
        neu = label not in self.labels
        if neu:
            self.labels.append(label)
        return {"ok": True, "neu": neu}

    def suchen(self, zugang, *, gmail_abfrage, absender, ab, bekannte, max_n, text_len, tz, nur_uids=None,
               textart=""):
        self.textarten.append(textart)
        if nur_uids:  # bestimmte Mails noch einmal lesen (z. B. vor der Übergabe an Dexcom)
            mails = []
            for u in nur_uids:
                msg = __import__("email").message_from_bytes(self.mails[u][0])
                text = ML.text_einfach(msg, text_len) if textart == "einfach" else ML.text_aus(msg, text_len)
                mails.append({"uid": u, "datum": "2026-12-09T10:15+01:00", "von": ML.kopf(msg.get("From")),
                              "betreff": ML.kopf(msg.get("Subject")), "text": text})
            return {"uids": list(nur_uids), "mails": mails, "ordner": "[Gmail]/Alle Nachrichten", "gmail": True}
        return {"uids": ["102"], "mails": [{"uid": "102", "datum": "2026-12-09T10:15+01:00", "von": "noreply@dhl.de",
                                            "betreff": "Ihre Sendung von Dexcom kommt heute", "text": "…"}],
                "ordner": "[Gmail]/Alle Nachrichten", "gmail": True, "abfrage": gmail_abfrage}


@pytest.fixture
def fach(monkeypatch) -> FakePostfach:
    f = FakePostfach()
    for name in ("abrufen", "roh_holen", "labels_lesen", "label_setzen", "suchen"):
        monkeypatch.setattr(postfach, name, getattr(f, name))
    return f


def dexcom_anmelden(hass) -> list[dict]:
    """peBs Dexcom Sensorbestand: nimmt Mails an und erkennt die DHL-Mail."""
    erhalten: list[dict] = []

    async def mails_uebernehmen(call):
        erhalten.append(call.data)
        return {"ok": True, "mails": {m["uid"]: {"typ": "dhl", "text": "Lieferung kommt heute"}
                                      for m in call.data["mails"]}}

    hass.services.async_register("dexcom_bestand", "mails_uebernehmen", mails_uebernehmen)
    return erhalten


async def mit_postfach(hass, paperless, webdav, **optionen):
    imap = ha_attrappe.ConfigEntry(hass, {}, domain="imap", entry_id="imap1", title="max@example.org",
                                   data={"server": "imap.gmail.com", "port": 993, "username": "max@example.org",
                                         "password": "geheim"})
    hass.config_entries.liste.append(imap)
    return await einrichten(hass, paperless, webdav, {"postfach": "imap:imap1", **optionen})


# ---------------------------------------------------------------- Reine Logik

def test_mail_lesen_text_links_anhaenge():
    m = ML.mail_lesen(RECHNUNG)
    assert m["von"] == "rechnung@stadtwerke-musterstadt.de" and m["von_name"] == "Stadtwerke Musterstadt"
    assert "123,45 €" in m["text"] and "[Link: portal.stadtwerke-musterstadt.de]" in m["text"]
    assert "login?x=1" not in m["text"]  # Links nur als Domain
    assert [a["name"] for a in m["anhaenge"]] == ["Rechnung_4711.pdf"]  # Logo fällt weg
    assert m["anhaenge"][0]["dokument"] and not m["liste"]
    assert ML.mail_lesen(NEWSLETTER)["liste"]
    name, typ, inhalt = ML.anhang(__import__("email").message_from_bytes(RECHNUNG), 1)
    assert name == "Rechnung_4711.pdf" and typ == "application/pdf" and inhalt == PDF


def test_text_einfach_wie_dexcom():
    msg = __import__("email").message_from_bytes(RECHNUNG)
    t = ML.text_einfach(msg)
    assert "123,45 €" in t and "Zum Kundenportal" in t
    assert "[Link:" not in t and "http" not in t  # Links fallen ganz weg
    assert ML.text_einfach(msg, 10) == t[:10]


def test_vorsortieren_und_dexcom_regel():
    assert ML.vorsortieren("noreply@dhl.de", "Ihre Sendung von Dexcom kommt heute") == {"kategorie": "versand",
                                                                                     "ziel": "dexcom"}
    assert ML.vorsortieren("noreply@dhl.de", "Ihr Paket kommt heute")["ziel"] == ""
    assert ML.vorsortieren("info@dexcom.com", "Ihre Bestellung")["ziel"] == "dexcom"
    assert ML.vorsortieren("news@x.example", "Angebote", liste=True)["kategorie"] == "newsletter"
    assert ML.vorsortieren("news@x.example", "Angebote", gmail_kategorie="promotions")["kategorie"] == "werbung"
    assert ML.vorsortieren("konto@bank.example", "Sicherheitswarnung: neue Anmeldung")["kategorie"] == "sicherheit"


def test_utf7_labels_link():
    for name in ("Verträge", "Finanzen/Kündigung & Co", "Ärzte/Zähne 2026", "plain"):
        assert ML.utf7_dekodieren(ML.utf7_kodieren(name)) == name
    assert ML.utf7_kodieren("Verträge") == "Vertr&AOQ-ge"
    assert ML.utf7_kodieren("A&B") == "A&-B"
    assert ML.label_sauber(" Finanzen / Strom ") == "Finanzen/Strom"
    assert ML.label_sauber("INBOX") is None and ML.label_sauber("[Gmail]/Gesendet") is None
    assert ML.gmail_link("max@example.org", "1785000000000000101") == \
        "https://mail.google.com/mail/u/max@example.org/#all/" + format(1785000000000000101, "x")
    assert ML.mail_id("1785000000000000101") == "m" + format(1785000000000000101, "x")
    assert ML.ist_mail_id(ML.mail_id(message_id="<a@b>")) and not ML.ist_mail_id("d1234567890")


def test_postfach_antworten_lesen():
    meta = postfach._meta_lesen('5 (UID 101 RFC822.SIZE 2048 FLAGS (\\Seen) X-GM-MSGID 17 X-GM-THRID 16 '  # noqa: SLF001
                                'X-GM-LABELS ("\\\\Inbox" "\\\\Important" Finanzen "Vertr&AOQ-ge/Strom"))')
    assert meta["uid"] == "101" and meta["groesse"] == 2048 and meta["gm_msgid"] == "17"
    assert meta["labels"] == ["\\Inbox", "\\Important", "Finanzen", "Verträge/Strom"]
    assert ML.labels_filtern(meta["labels"]) == ["Finanzen", "Verträge/Strom"]


def test_auswertung_pruefen_mail():
    roh = {"zusammenfassung": "Rechnung über 123,45 €.", "kategorie": "Rechnung",
           "handlung": {"stufe": "muss", "text": "Überweisen."},
           "aufgaben": [{"text": "123,45 € überweisen (Rechnung 4711)", "bis": "2026-12-20", "stufe": "muss"}],
           "ablage": {"label": "finanzen/strom", "archivieren": True, "grund": "Stromrechnung"},
           "uebernehmen": ["rechnung_4711.pdf", "mail", "gibtsnicht.pdf"], "ziel": ["strom_wasser"], "wichtig": True}
    aus, fehler, hinweise = ML.mail_auswertung_pruefen(
        roh, heute=__import__("datetime").date(2026, 12, 9), ziele_erlaubt=("strom_wasser", "dexcom"),
        labels=["Finanzen", "Finanzen/Strom"], anhaenge_namen=["Rechnung_4711.pdf"], betreff="Ihre Rechnung 4711")
    assert not fehler
    assert aus["titel"] == "Ihre Rechnung 4711" and aus["kategorie"] == "rechnung" and aus["wichtig"]
    assert aus["ablage"] == {"label": "Finanzen/Strom", "neu": False, "archivieren": True, "grund": "Stromrechnung"}
    assert aus["uebernehmen"] == ["Rechnung_4711.pdf", "mail"] and aus["ziel"] == ["strom_wasser"]
    assert any("gibtsnicht" in h for h in hinweise)


def test_text_zu_pdf_lesbar():
    from pypdf import PdfReader

    pdf = text_zu_pdf("Ihre Rechnung 4711", [("Von", "Stadtwerke Musterstadt"), ("Datum", "09.12.2026")],
                      "Betrag 123,45 € – zahlbar bis 20.12.2026.\n" + "Zeile\n" * 120)
    leser = PdfReader(io.BytesIO(pdf))
    assert len(leser.pages) >= 2
    text = leser.pages[0].extract_text()
    assert "Ihre Rechnung 4711" in text and "123,45 €" in text and "Stadtwerke Musterstadt" in text


# ---------------------------------------------------------------- Ablauf mit Home Assistant

@pytest.mark.asyncio
async def test_abruf_vorsortieren_dexcom_und_claude(hass, paperless, webdav, fach):
    erhalten = dexcom_anmelden(hass)
    hass.services.async_register("pebs_strom_wasser", "aktualisieren", lambda call: None)
    kern = await mit_postfach(hass, paperless, webdav)
    assert kern.mail.an and "imap_content" in hass.bus.hoerer

    erg = await dienst(hass, "mails_abrufen")
    await fertig(kern)
    assert erg["ok"] and erg["neu"] == 3 and erg["weitergegeben"] == {"dexcom": 1}
    assert fach.abrufe[0]["zugang"]["benutzer"] == "max@example.org"
    mails = {m["uid"]: m for m in kern.mail.daten["mails"].values()}
    assert mails["102"]["status"] == "zugeordnet" and mails["102"]["zuordnungen"][0]["status"] == "ok"
    assert erhalten[0]["mails"][0]["uid"] == "102" and "zwischen 10 und 14 Uhr" in erhalten[0]["mails"][0]["text"]
    assert fach.textarten == ["einfach"]  # Dexcom bekommt den Text so, wie es ihn selbst liest
    assert mails["101"]["status"] == "wartet" and mails["103"]["kategorie"] == "werbung"
    assert mails["101"]["gesehen"]  # beim ersten Abruf gilt alles als gesehen

    # zweiter Abruf: nichts Neues, nichts doppelt
    assert (await dienst(hass, "mails_abrufen"))["neu"] == 0
    assert len(kern.mail.daten["mails"]) == 3

    offen = await dienst(hass, "offene_dokumente")
    assert offen["anzahl_offen"] == 0 and offen["mails_offen"] == 2
    assert {m["betreff"] for m in offen["mails"]} == {"Ihre Rechnung 4711", "Nur heute: 20 % auf alles"}
    rechnung = next(m for m in offen["mails"] if m["betreff"] == "Ihre Rechnung 4711")
    assert "[IBAN]" in rechnung["text"] and "DE02" not in rechnung["text"]
    assert rechnung["anhaenge"][0]["name"] == "Rechnung_4711.pdf"
    assert "dexcom" in offen["mail_ziele"] and "Verträge" in offen["mail_labels"]
    assert "rechnung" in offen["mail_kategorien"]

    m101 = mails["101"]["id"]
    m103 = mails["103"]["id"]
    antwort = await dienst(hass, "auswertung_speichern", auswertungen=[
        {"id": m101, "auswertung": {
            "titel": "Stromrechnung 4711", "absender": "Stadtwerke Musterstadt", "kategorie": "rechnung",
            "zusammenfassung": "Rechnung über 123,45 €, zahlbar bis 20.12.2026.",
            "handlung": {"stufe": "muss", "text": "Bis 20.12. überweisen."},
            "aufgaben": [{"text": "123,45 € an Stadtwerke Musterstadt überweisen (Rechnung 4711)", "bis": "2026-12-20",
                          "stufe": "muss"}],
            "zahlung": {"betrag": 123.45, "referenz": "4711", "faellig": "2026-12-20", "art": "ueberweisung"},
            "ablage": {"label": "Finanzen/Strom", "grund": "Stromrechnung"},
            "uebernehmen": ["Rechnung_4711.pdf"], "ziel": ["strom_wasser"], "wichtig": True}},
        {"id": m103, "auswertung": {"zusammenfassung": "Werbung.", "kategorie": "werbung",
                                    "handlung": {"stufe": "nein", "text": "Nichts zu tun."}}},
    ])
    assert antwort["ok"], antwort
    r = kern.mail.mail(m101)
    assert r["status"] == "ausgewertet" and r["ablage"]["label"] == "Finanzen/Strom" and not r["ablage"]["neu"]
    assert r["ziel_vorschlag"] == ["strom_wasser"] and r["auswertung"]["uebernehmen"] == ["Rechnung_4711.pdf"]
    assert (await dienst(hass, "offene_dokumente"))["mails_offen"] == 0

    # Aufgaben aus Mails stehen in Zu tun, in der To-do-Liste und im Zähler
    z = kern.zaehler()
    assert z["muss"] == 1 and z["naechste_frist"] == "2026-12-20" and z["mails_zu_tun"] == 1
    liste = kern.aufgaben_liste()
    assert liste[0]["dok"] == m101 and liste[0]["dok_titel"] == "✉ Stromrechnung 4711"
    karte = kern.ergebnis()
    assert [m["id"] for m in karte["mails"]] == [m101] and karte["postfach"]["konto"] == "max@example.org"
    aufgabe = r["aufgaben"][0]["id"]
    assert (await dienst(hass, "aufgabe", id=m101, aufgabe=aufgabe, erledigt=True))["ok"]
    assert kern.zaehler()["muss"] == 0

    # Filter und Suche im Reiter E-Mails
    assert [m["id"] for m in kern.mail.liste("werbung")["mails"]] == [m103]
    assert kern.mail.liste("alle", "stromrechnung")["gesamt"] == 1
    assert kern.mail.liste("zugeordnet")["gesamt"] == 1  # die Dexcom-Mail


@pytest.mark.asyncio
async def test_zuordnen_uebernehmen_ablegen(hass, paperless, webdav, fach):
    dexcom_anmelden(hass)
    kern = await mit_postfach(hass, paperless, webdav)
    await dienst(hass, "mails_abrufen")
    await fertig(kern)
    hass.services.async_register("pebs_strom_wasser", "aktualisieren", lambda call: None)
    m = next(x for x in kern.mail.daten["mails"].values() if x["uid"] == "101")

    # Anhang als Dokument für peBs Strom & Wasser
    erg = await dienst(hass, "mail", id=m["id"], aktion="zuordnen", ziel="strom_wasser", anhaenge=[1])
    await fertig(kern)
    assert erg["ok"], erg
    assert erg["uebernommen"] == ["Rechnung_4711.pdf"]
    dok_id = m["dokumente"][0]["id"]
    dok = kern.daten["dokumente"][dok_id]
    assert dok["aus_mail"]["id"] == m["id"] and dok["ziel_hinweis"] == "strom_wasser" and dok["quelle"] == "mail"
    assert paperless.gesendet[-1]["datei"] == "Rechnung_4711.pdf"
    z = kern.mail.zuordnung(m, "strom_wasser")
    assert z["status"] == "ok" and "geht an peBs Strom & Wasser" in z["text"]

    # Mailtext als PDF, ohne Ziel
    erg = await dienst(hass, "mail", id=m["id"], aktion="uebernehmen", mail_pdf=True)
    await fertig(kern)
    assert erg["ok"] and erg["uebernommen"] == ["Mailtext als PDF"]
    gesendet = paperless.gesendet[-1]
    assert gesendet["datei"].endswith(".pdf") and gesendet["daten"].startswith(b"%PDF")

    # In Gmail ablegen (Label setzen, aus dem Posteingang nehmen)
    erg = await dienst(hass, "mail", id=m["id"], aktion="ablegen", label="Finanzen/Strom", archivieren=True)
    assert erg["ok"] and fach.gesetzt == [{"uid": "101", "label": "Finanzen/Strom", "archivieren": True}]
    assert m["ablage"]["erledigt"] and not m["posteingang"] and "Finanzen/Strom" in m["labels"]
    assert (await dienst(hass, "mail", id=m["id"], aktion="ablegen", label="INBOX"))["ok"] is False

    # Dexcom von Hand
    erg = await dienst(hass, "mail", id=m["id"], aktion="zuordnen", ziel="dexcom")
    assert erg["ok"] and kern.mail.zuordnung(m, "dexcom")["status"] == "ok"

    # gesehen, ausblenden, entfernen
    assert (await dienst(hass, "mail", aktion="gesehen", alle=True))["ok"]
    assert (await dienst(hass, "mail", id=m["id"], aktion="ausblenden"))["ok"]
    assert kern.mail.liste("ausgeblendet")["gesamt"] == 1 and kern.mail.liste("alle")["gesamt"] == 2
    assert (await dienst(hass, "entfernen", id=m["id"]))["ok"]
    await fertig(kern)
    assert kern.mail.mail(m["id"]) is None
    assert (await dienst(hass, "mails_abrufen"))["neu"] == 0  # bleibt weg (UID bekannt)


@pytest.mark.asyncio
async def test_rueckfrage_zu_mail_und_postfach_lesen(hass, paperless, webdav, fach):
    kern = await mit_postfach(hass, paperless, webdav)
    await dienst(hass, "mails_abrufen")
    await fertig(kern)
    m = next(x for x in kern.mail.daten["mails"].values() if x["uid"] == "101")
    antwort = await dienst(hass, "auftrag", id=m["id"], text="Ist das schon bezahlt?", wann="lauf")
    assert antwort["ok"]
    offen = await dienst(hass, "offene_auftraege")
    assert offen["anzahl_offen"] == 1
    kontext = offen["auftraege"][0]["dokument"]
    assert kontext["art"].startswith("E-Mail") and "123,45" in kontext["text"] and "[IBAN]" in kontext["text"]
    assert kontext["anhaenge"] == ["Rechnung_4711.pdf"]
    gespeichert = await dienst(hass, "auftrag_speichern", auftrag=antwort["auftrag"], antwort="Noch nicht abgebucht.")
    assert gespeichert["ok"] and m["auftraege"][0]["status"] == "beantwortet"
    assert kern.zaehler()["antworten_neu"] == 1

    gelesen = await dienst(hass, "postfach_lesen", suche="from:dhl.de dexcom", ab="2026-01-01", textart="einfach")
    assert gelesen["ok"] and gelesen["mails"][0]["uid"] == "102" and gelesen["abfrage"] == "from:dhl.de dexcom"
    assert fach.textarten[-1] == "einfach"


@pytest.mark.asyncio
async def test_sofort_start_fuer_mails(hass, paperless, webdav, fach):
    kern = await mit_postfach(hass, paperless, webdav, mail_claude="1")
    schluessel = await dienst(hass, "schluessel_vorbereiten")
    block = base64.b64decode(schluessel["schluessel"])
    wert = base64.b64encode(bytes(a ^ b for a, b in zip(TOKEN.encode(), block, strict=False))).decode()
    assert (await dienst(hass, "schluessel_setzen", id=schluessel["id"], wert=wert, adresse=ROUTINE))["ok"]
    ha_attrappe.SITZUNG.aufrufe.clear()
    await dienst(hass, "mails_abrufen")
    await fertig(kern)
    assert await hass.spaeter_ausloesen() >= 1
    assert "assistent-mails anzahl=3" in ha_attrappe.SITZUNG.aufrufe[-1]["data"]
    assert kern.mail.daten["stand"]["sofort_start"]
    # innerhalb der Stunde kein zweiter Start nur für Mails
    await dienst(hass, "lauf", text="fertig")
    ha_attrappe.SITZUNG.aufrufe.clear()
    await kern._takt()  # noqa: SLF001
    await hass.spaeter_ausloesen()
    assert ha_attrappe.SITZUNG.aufrufe == []
    # nachts nicht
    ha_attrappe.UHR.stellen(ha_attrappe.UHR.jetzt.replace(hour=23, minute=0) + timedelta(days=1))
    assert kern.mail.sofort_ids() == []
    # kurz vor einem geplanten Lauf (19:33) nimmt der die Mails mit – sonst ein eigener Lauf
    ha_attrappe.UHR.stellen(ha_attrappe.UHR.jetzt.replace(hour=19, minute=0) + timedelta(days=1))
    assert kern.mail.sofort_ids() == []
    ha_attrappe.UHR.stellen(ha_attrappe.UHR.jetzt.replace(hour=17, minute=0))
    assert kern.mail.sofort_ids()


@pytest.mark.asyncio
async def test_aufraeumen_und_fehler(hass, paperless, webdav, fach):
    kern = await mit_postfach(hass, paperless, webdav)
    await dienst(hass, "mails_abrufen")
    await fertig(kern)
    werbung = next(x for x in kern.mail.daten["mails"].values() if x["uid"] == "103")
    werbung["datum"] = (ha_attrappe.UHR.now() - timedelta(days=20)).isoformat()
    assert kern.mail.aufraeumen(ha_attrappe.UHR.now()) == 1
    await fertig(kern)
    assert kern.mail.mail(werbung["id"]) is None and len(kern.mail.daten["mails"]) == 2

    fach.fehler = postfach.AnmeldungFehler("falsch")
    erg = await dienst(hass, "mails_abrufen")
    assert not erg["ok"] and "App-Passwort" in erg["fehler"]
    assert kern.mail.status()["fehler"]


@pytest.mark.asyncio
async def test_aufgaben_gehen_mit_dem_dokument(hass, paperless, webdav, fach):
    kern = await mit_postfach(hass, paperless, webdav)
    await dienst(hass, "mails_abrufen")
    await fertig(kern)
    m = next(x for x in kern.mail.daten["mails"].values() if x["uid"] == "101")
    offen = await dienst(hass, "offene_dokumente")
    assert "uebernehmen" in offen["mail_anleitung"] and "mail_labels" in offen["mail_anleitung"]
    assert (await dienst(hass, "auswertung_speichern", id=m["id"], auswertung={
        "titel": "Stromrechnung 4711", "zusammenfassung": "Rechnung über 123,45 €.", "kategorie": "rechnung",
        "aufgaben": [{"text": "123,45 € an Stadtwerke Musterstadt überweisen (Rechnung 4711)", "bis": "2026-12-20",
                      "stufe": "muss"}], "uebernehmen": ["Rechnung_4711.pdf"]}))["ok"]
    assert kern.zaehler()["muss"] == 1

    # Anhang als Dokument: die Auswertung des Dokuments sieht die offenen Aufgaben der Mail
    assert (await dienst(hass, "mail", id=m["id"], aktion="uebernehmen"))["ok"]
    await fertig(kern)
    dok_id = m["dokumente"][0]["id"]
    offen = await dienst(hass, "offene_dokumente")
    eintrag = next(d for d in offen["dokumente"] if d["id"] == dok_id)
    assert eintrag["aus_mail"]["betreff"] == "Ihre Rechnung 4711"
    assert eintrag["aus_mail"]["aufgaben"][0]["text"].startswith("123,45 €")
    assert kern.zaehler()["muss"] == 1  # vor der Auswertung des Dokuments steht die Aufgabe noch an der Mail

    antwort = await dienst(hass, "auswertung_speichern", id=dok_id, auswertung={
        "art": "Rechnung", "titel": "Stromrechnung Dezember 2026", "zusammenfassung": "Rechnung über 123,45 €.",
        "handlung": {"stufe": "muss", "text": "Überweisen."},
        "aufgaben": [{"text": "123,45 € an Stadtwerke Musterstadt überweisen (Rechnung 4711)", "bis": "2026-12-20",
                      "stufe": "muss"}]})
    assert antwort["ok"] and antwort["mail_aufgaben_uebergeben"] == 1
    assert m["uebergeben"]["dok"] == dok_id and m["uebergeben"]["titel"] == "Stromrechnung Dezember 2026"
    assert all(a["geloescht"] for a in m["aufgaben"])
    z = kern.zaehler()
    assert z["muss"] == 1 and z["mails_zu_tun"] == 0  # nur noch einmal – beim Dokument
    assert [a["dok"] for a in kern.aufgaben_liste()] == [dok_id]
    assert kern.mail.fuer_karte(m)["uebergeben"]["dok"] == dok_id

    # wird die Mail neu ausgewertet, sieht Claude das schon übernommene Dokument mit seinen Aufgaben
    assert (await dienst(hass, "mail", id=m["id"], aktion="neu_auswerten"))["ok"]
    mail = next(x for x in (await dienst(hass, "offene_dokumente"))["mails"] if x["id"] == m["id"])
    assert mail["als_dokument"][0]["titel"] == "Stromrechnung Dezember 2026"
    assert mail["als_dokument"][0]["aufgaben"][0].startswith("123,45 €")


@pytest.mark.asyncio
async def test_websocket_befehle_ohne_feld_id(hass, paperless, webdav, fach):
    """„id“ ist in Home Assistant die Nummer jeder Websocket-Nachricht – ein eigenes Feld „id“ ließe jeden Aufruf
    scheitern („expected str at 'id'“)."""
    await mit_postfach(hass, paperless, webdav)
    assert hass.ws_befehle
    for befehl in hass.ws_befehle:
        felder = {str(k) for k in getattr(befehl, "ws_schema", {})}
        assert "id" not in felder, befehl.__name__

