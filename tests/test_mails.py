"""E-Mail-Postfach: Mails lesen, vorsortieren, an peBs Dexcom geben, von Claude auswerten lassen, zuordnen, als Dokument
übernehmen, in Gmail ablegen. Das Postfach ist ein Nachbau (``FakePostfach``); alle Beispieldaten sind frei erfunden."""

from __future__ import annotations

import base64
from datetime import date, timedelta
import email
from email.message import EmailMessage
import io
import os
from typing import Any

import pytest

import ha_attrappe
from conftest import ROUTINE, TOKEN, dienst, einrichten, fertig

from custom_components.pebs_assistent import mail_logik as ML
from custom_components.pebs_assistent import mails as mails_modul
from custom_components.pebs_assistent import nas as nas_modul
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
    datum = postfach._datum(m.pop("datum_roh", ""), ha_attrappe.ZEITZONE)  # noqa: SLF001
    m.update(uid=uid, gm_msgid=msgid, gm_thrid=msgid, labels=labels or [], gelesen=False, gmail_wichtig=False,
             posteingang=True, groesse=len(roh), datum=datum or "2026-12-09T10:15+01:00", gmail_kategorie=kategorie)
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
        self.verschoben: list[tuple[str, str]] = []
        self.nachgelesen: list[str] = []
        self.papierkorb: set[str] = set()  # Nachrichtenkennungen im Papierkorb bzw. im Spam-Ordner
        self.spam_ordner: set[str] = set()
        self.genau: list[list[str]] = []  # je Abruf: bei welchen Mails genau nachgesehen wurde
        self.fehler: Exception | None = None

    def abrufen(self, zugang, *, seit, bekannte, max_neu, text_len, tz, pruefen=None, max_suchen=150):
        if self.fehler:
            raise self.fehler
        self.abrufe.append({"seit": seit, "bekannte": set(bekannte), "zugang": zugang})
        neu = [u for u in sorted(self.mails, reverse=True) if u not in bekannte]
        mails = [mail_aus(self.mails[u][0], u, msgid=self.mails[u][1], kategorie=self.mails[u][2])
                 for u in neu[:max_neu]]
        aus = {"gmail": True, "ordner": "[Gmail]/Alle Nachrichten", "uidvalidity": "7", "anzahl": len(self.mails),
               "neu": mails, "mehr": len(neu) > max_neu}
        if pruefen:
            self.genau.append([e["id"] for e in pruefen if e.get("details")])
            aus["stand"] = self._stand(pruefen)
        return aus

    def _stand(self, pruefen):
        """Wie postfach.vorhanden_pruefen: unter der UID noch da, unter neuer UID, Papierkorb, Spam, gelöscht."""
        aus = {}
        for e in pruefen:
            if e["uid"] in self.mails and self.mails[e["uid"]][1] == e["gm_msgid"]:
                aus[e["id"]] = {"status": "da"}
            elif not e.get("details"):
                aus[e["id"]] = {"status": e.get("bisher") or "da", "ungeprueft": True}
            elif neu := next((u for u, (_r, msgid, _k) in self.mails.items() if msgid == e["gm_msgid"]), None):
                aus[e["id"]] = {"status": "da", "uid": neu}
            elif e["gm_msgid"] in self.papierkorb:
                aus[e["id"]] = {"status": "papierkorb"}
            elif e["gm_msgid"] in self.spam_ordner:
                aus[e["id"]] = {"status": "spam"}
            else:
                aus[e["id"]] = {"status": "geloescht"}
        return aus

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

    def labels_setzen(self, zugang, *, eintraege, label, archivieren, anlegen):
        neu = label not in self.labels
        if neu:
            self.labels.append(label)
        aus = {}
        for e in eintraege:
            u = self._uid(e)
            if u is None:
                aus[e["id"]] = {"ok": False, "fehlt": True}
                continue
            self.gesetzt.append({"uid": u, "label": label, "archivieren": archivieren})
            aus[e["id"]] = {"ok": True}
        return {"ok": True, "neu": neu, "mails": aus}

    def aehnliche_suchen(self, zugang, *, von, muster, art, ausser, max_n, max_suche, tz):
        """Mails desselben Absenders in Gmail, die nicht in der Liste stehen (wie postfach.aehnliche_suchen)."""
        aus = []
        for u in sorted(self.mails, key=int, reverse=True):
            roh, msgid, _k = self.mails[u]
            msg = __import__("email").message_from_bytes(roh)
            name, adr = ML.adresse(msg.get("From"))
            betreff = ML.kopf(msg.get("Subject"))
            if msgid in ausser or adr != von or (art == "betreff" and ML.betreff_muster(betreff) != muster) or (
                    art == "muster" and not ML.betreff_passt(muster, betreff)):
                continue
            aus.append({"uid": u, "gm_msgid": msgid, "betreff": betreff, "von": adr, "von_name": name,
                        "datum": "2026-10-01T05:00+02:00"})
        return {"mails": aus[:max_n], "mehr": len(aus) > max_n}

    def gmail_suchen(self, zugang, *, woerter, ausser, max_n, max_suche, tz):
        """Mails mit allen Suchwörtern in Absender oder Betreff, die nicht in der Liste stehen (wie
        postfach.gmail_suchen – Gmail sucht dort auch im Text)."""
        self.gmail_suchen_woerter = list(woerter)
        aus = []
        for u in sorted(self.mails, key=int, reverse=True):
            roh, msgid, _k = self.mails[u]
            msg = __import__("email").message_from_bytes(roh)
            name, adr = ML.adresse(msg.get("From"))
            betreff = ML.kopf(msg.get("Subject"))
            heu = f"{name} {adr} {betreff}".lower()
            if msgid in ausser or not all(w.lower() in heu for w in woerter):
                continue
            aus.append({"uid": u, "gm_msgid": msgid, "betreff": betreff, "von": adr, "von_name": name,
                        "datum": "2026-10-01T05:00+02:00"})
        return {"mails": aus[:max_n], "mehr": len(aus) > max_n}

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

    def _uid(self, e: dict) -> str | None:
        return next((u for u, (_roh, msgid, _k) in self.mails.items() if msgid == e.get("gm_msgid")
                     or u == e.get("uid")), None)

    def verschieben(self, zugang, *, eintraege, ziel, uidvalidity=""):
        """In den Papierkorb bzw. den Spam-Ordner: aus „Alle Nachrichten“ heraus."""
        if self.fehler:
            raise self.fehler
        aus = {}
        for e in eintraege:
            u = self._uid(e)
            if u is None:
                aus[e["id"]] = {"ok": False, "fehlt": True}
                continue
            self.verschoben.append((u, ziel))
            (self.papierkorb if ziel == "papierkorb" else self.spam_ordner).add(self.mails.pop(u)[1])
            aus[e["id"]] = {"ok": True}
        return {"ordner": "[Gmail]/Papierkorb" if ziel == "papierkorb" else "[Gmail]/Spam", "gmail": True,
                "mails": aus}

    def nachlesen(self, zugang, *, eintraege, uidvalidity="", max_bytes=0):
        aus = {}
        for e in eintraege:
            self.nachgelesen.append(e["id"])
            u = self._uid(e)
            aus[e["id"]] = ML.kopf_angaben(__import__("email").message_from_bytes(self.mails[u][0])) if u else \
                {"fehlt": True}
        return {"mails": aus}


@pytest.fixture
def fach(monkeypatch) -> FakePostfach:
    f = FakePostfach()
    for name in ("abrufen", "roh_holen", "labels_lesen", "label_setzen", "suchen", "verschieben", "nachlesen",
                 "labels_setzen", "aehnliche_suchen", "gmail_suchen"):
        monkeypatch.setattr(postfach, name, getattr(f, name))
    return f


def dexcom_anmelden(hass, domain: str = "dexcom_bestand", dienst_name: str = "mails_uebernehmen") -> list[dict]:
    """Dexcom nimmt Mails an und erkennt die DHL-Mail – früher peBs Dexcom Sensorbestand (dexcom_bestand), ab peBs
    Medikamente 1.1.0 dessen Dexcom-Teil (pebs_medikamente.dexcom_mails_uebernehmen)."""
    erhalten: list[dict] = []

    async def mails_uebernehmen(call):
        erhalten.append(call.data)
        return {"ok": True, "mails": {m["uid"]: {"typ": "dhl", "text": "Lieferung kommt heute"}
                                      for m in call.data["mails"]}}

    hass.services.async_register(domain, dienst_name, mails_uebernehmen)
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
           "uebernehmen": ["rechnung_4711.pdf", "mail", "gibtsnicht.pdf"], "ziel": ["strom_wasser"], "wichtig": True,
           "zahlung": {"betrag": "123,45", "empfaenger": "Stadtwerke Musterstadt", "referenz": "4711",
                       "faellig": "20.12.2026"}}
    assert "zahlung (Felder wie bei Dokumenten) nur, wenn er noch etwas bezahlen muss" in ML.MAIL_ANLEITUNG
    aus, fehler, hinweise = ML.mail_auswertung_pruefen(
        roh, heute=__import__("datetime").date(2026, 12, 9), ziele_erlaubt=("strom_wasser", "dexcom"),
        labels=["Finanzen", "Finanzen/Strom"], anhaenge_namen=["Rechnung_4711.pdf"], betreff="Ihre Rechnung 4711")
    assert not fehler
    assert aus["titel"] == "Ihre Rechnung 4711" and aus["kategorie"] == "rechnung" and aus["wichtig"]
    assert aus["ablage"] == {"label": "Finanzen/Strom", "neu": False, "archivieren": True, "grund": "Stromrechnung"}
    assert aus["uebernehmen"] == ["Rechnung_4711.pdf", "mail"] and aus["ziel"] == ["strom_wasser"]
    assert any("gibtsnicht" in h for h in hinweise)
    # Zahlung aus der Mail (ab 1.42.0): für den Reiter Zahlungen und den Abgleich
    assert aus["zahlung"] == {"betrag": 123.45, "empfaenger": "Stadtwerke Musterstadt", "referenz": "4711",
                              "faellig": "2026-12-20", "art": "ueberweisung"}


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
async def test_dexcom_mails_an_pebs_medikamente(hass, paperless, webdav, fach):
    """Läuft der Dexcom-Teil von peBs Medikamente, bekommt er die Mails – auch wenn es dexcom_bestand noch gibt."""
    alt = dexcom_anmelden(hass)
    neu = dexcom_anmelden(hass, "pebs_medikamente", "dexcom_mails_uebernehmen")
    kern = await mit_postfach(hass, paperless, webdav)
    assert kern.mail.mail_dienst("dexcom") == ("pebs_medikamente", "dexcom_mails_uebernehmen")
    status = next(z for z in kern.mail.ziele_status() if z["ziel"] == "dexcom")
    assert status["da"] and status["domain"] == "pebs_medikamente" and status["name"] == "Dexcom (peBs Medikamente)"
    erg = await dienst(hass, "mails_abrufen")
    await fertig(kern)
    assert erg["weitergegeben"] == {"dexcom": 1}
    assert len(neu) == 1 and neu[0]["mails"][0]["uid"] == "102" and not alt
    # ohne beide: die Regel greift nicht, die Mail bleibt bei Claude
    hass.services.async_remove("pebs_medikamente", "dexcom_mails_uebernehmen")
    hass.services.async_remove("dexcom_bestand", "mails_uebernehmen")
    assert kern.mail.mail_dienst("dexcom") is None and not kern.mail.mail_ziel_da("dexcom")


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
    eingang_mail = m["aufgaben"][0]["erstellt"]
    assert eingang_mail == ha_attrappe.UHR.now().isoformat(timespec="seconds")
    ha_attrappe.UHR.vor(hours=3)

    antwort = await dienst(hass, "auswertung_speichern", id=dok_id, auswertung={
        "art": "Rechnung", "titel": "Stromrechnung Dezember 2026", "zusammenfassung": "Rechnung über 123,45 €.",
        "handlung": {"stufe": "muss", "text": "Überweisen."},
        "aufgaben": [{"text": "123,45 € an Stadtwerke Musterstadt überweisen (Rechnung 4711)", "bis": "2026-12-20",
                      "stufe": "muss"}]})
    assert antwort["ok"] and antwort["mail_aufgaben_uebergeben"] == 1
    # gleich lautende Aufgabe: behält den Eingang der Mail (war schon „neu“), steht also nicht noch einmal oben
    assert kern.daten["dokumente"][dok_id]["aufgaben"][0]["erstellt"] == eingang_mail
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
async def test_zahlung_aus_mail_abgleichen_und_archivieren(hass, paperless, webdav, fach):
    """Rechnung nur in der Mail (Anhang nicht übernommen): steht im Reiter Zahlungen, wird mit den Kontoauszügen
    abgeglichen; gefunden ist die Aufgabe abgehakt und die Mail erledigt – ab 1.90.0 mit Beleg an der Buchung. Spam zählt nie."""
    from test_kern import FakeKontoauszuege, buchung  # noqa: PLC0415

    kern = await mit_postfach(hass, paperless, webdav)
    ka = FakeKontoauszuege(hass, [])
    await dienst(hass, "mails_abrufen")
    await fertig(kern)
    m = next(x for x in kern.mail.daten["mails"].values() if x["uid"] == "101")
    w = next(x for x in kern.mail.daten["mails"].values() if x["uid"] == "103")
    assert (await dienst(hass, "auswertung_speichern", id=m["id"], auswertung={
        "art": "Rechnung", "titel": "Stromrechnung 4711", "absender": "Stadtwerke Musterstadt", "datum": "2026-12-09",
        "zusammenfassung": "Rechnung über 123,45 €.", "kategorie": "rechnung",
        "eckdaten": [{"name": "Betrag", "wert": "123,45 €"}, {"name": "Rechnungsnummer", "wert": "4711"}],
        "aufgaben": [{"text": "123,45 € an Stadtwerke Musterstadt überweisen (Rechnung 4711)", "bis": "2026-12-20",
                      "stufe": "muss"}]}))["ok"]
    assert (await dienst(hass, "auswertung_speichern", id=w["id"], auswertung={
        "titel": "Gewinn", "zusammenfassung": "Angeblicher Gewinn.", "kategorie": "werbung", "spam": True,
        "aufgaben": [{"text": "49,00 € Gebühr überweisen", "stufe": "muss"}]}))["ok"]
    karte = kern.mail.fuer_karte(m)
    assert karte["rechnung"]["stand"] == "offen" and karte["rechnung"]["betrag"] == 123.45
    assert karte["rechnung"]["zweck"] == "4711" and karte["zahlung"] is None
    assert kern.mail.fuer_karte(w)["rechnung"] is None  # Spam ist nie zu überweisen
    u = kern.zahlungen_uebersicht(liste=True)
    assert u["anzahl"] == 1 and u["liste"][0]["quelle"] == "mail" and u["liste"][0]["titel"] == "Stromrechnung 4711"

    ka.buchungen.append(buchung(5, "2026-12-11", -123.45, "Stadtwerke Musterstadt", "Rechnung 4711"))
    ha_attrappe.UHR.vor(days=5)
    hass.bus.async_fire("pebs_kontoauszuege_import", {"neu": 1})
    await hass.spaeter_ausloesen()
    assert m["zahlung"]["buchung"] == "fg:5" and m["aufgaben"][0]["erledigt"] and m["erledigt"]
    assert m["aufgaben"][0]["notiz"].startswith("Automatisch: bezahlt am 11.12.2026")
    assert m["zahlung_archiv"]["mail_erledigt"] 
    assert ka.belege[-1]["buchung"] == "fg:5" and ka.belege[-1]["id"] == m["id"] and m["zahlung"]["beleg"]
    assert ka.belege[-1]["art"] == "Rechnung (E-Mail)"
    # zählt die Mail nicht mehr (Dokument hat sie übernommen), geht der Beleg weg – und kommt danach wieder
    await kern._mail_belege_pruefen(set())
    assert ka.belege[-1] == {"quelle": "pebs_assistent", "id": m["id"], "entfernen": True} and not m["zahlung"]["beleg"]
    await dienst(hass, "zahlung", aktion="pruefen")
    assert m["zahlung"]["beleg"]
    ha_attrappe.UHR.vor(days=100)
    kern.mail.aufraeumen(ha_attrappe.UHR.now() if hasattr(ha_attrappe.UHR, "now") else dt_util.now())
    assert kern.mail.mail(m["id"]) is m  # der Link an der Buchung bleibt gültig
    assert kern.mail.fuer_karte(m)["rechnung"]["stand"] == "bezahlt" and kern.zahlungen_uebersicht()["anzahl"] == 0
    # Zuordnung lösen: Aufgabe und Mail wieder offen
    assert (await dienst(hass, "zahlung", aktion="loesen", id=m["id"]))["ok"]
    assert not m["erledigt"] and not m["aufgaben"][0]["erledigt"] and "zahlung" not in m and m["zahlung_abgelehnt"]
    # von Hand bezahlt: Mail erledigt; wieder offen holt beides zurück
    assert (await dienst(hass, "zahlung", aktion="bezahlt", id=m["id"]))["ok"]
    assert m["erledigt"] and m["aufgaben"][0]["erledigt"] and kern.mail.fuer_karte(m)["rechnung"]["stand"] == "markiert"
    assert (await dienst(hass, "zahlung", aktion="offen", id=m["id"]))["ok"]
    assert not m["erledigt"] and not m["aufgaben"][0]["erledigt"]


@pytest.mark.asyncio
async def test_websocket_befehle_ohne_feld_id(hass, paperless, webdav, fach):
    """„id“ ist in Home Assistant die Nummer jeder Websocket-Nachricht – ein eigenes Feld „id“ ließe jeden Aufruf
    scheitern („expected str at 'id'“)."""
    await mit_postfach(hass, paperless, webdav)
    assert hass.ws_befehle
    for befehl in hass.ws_befehle:
        felder = {str(k) for k in getattr(befehl, "ws_schema", {})}
        assert "id" not in felder, befehl.__name__



# ---------------------------------------------------------------- 1.24.0: Echtheit, Abmelden, Spam, erledigt, löschen

def newsletter_echt(betreff: str = "Neue Angebote", datum: str = "Wed, 09 Dec 2026 11:00:00 +0100", *,
                    one_click: bool = True) -> bytes:
    """Newsletter eines erfundenen Ladens: vom Mailserver geprüft (DKIM, SPF, DMARC), Abmelden per Ein-Klick und als
    Link im Text."""
    msg = EmailMessage()
    msg["Authentication-Results"] = ("mx.google.com; dkim=pass header.i=@news.musterladen.example header.s=s1; "
                                     "spf=pass smtp.mailfrom=bounce@mail.musterladen.example; "
                                     "dmarc=pass header.from=musterladen.example")
    msg["DKIM-Signature"] = ("v=1; a=rsa-sha256; d=musterladen.example; s=s1; "
                             "h=from:to:subject:list-unsubscribe:list-unsubscribe-post; bh=abc; b=def")
    msg["From"] = "Musterladen <news@musterladen.example>"
    msg["To"] = "Max Muster <max@example.org>"
    msg["Subject"] = betreff
    msg["Date"] = datum
    msg["Message-ID"] = f"<{abs(hash(betreff + datum))}@musterladen.example>"
    msg["List-Id"] = "Musterladen <123.news.musterladen.example>"
    msg["List-Unsubscribe"] = "<https://news.musterladen.example/abmelden?t=AB12>"
    if one_click:
        msg["List-Unsubscribe-Post"] = "List-Unsubscribe=One-Click"
    msg.set_content("Jetzt sparen!\nNewsletter abbestellen: https://news.musterladen.example/u/AB12")
    msg.add_alternative("<p>Jetzt sparen!</p><p><a href='https://news.musterladen.example/u/AB12'>Hier abmelden</a>"
                        "</p>", subtype="html")
    return msg.as_bytes()


def test_echtheit_und_abmelde_wege_lesen():
    msg = email.message_from_bytes(newsletter_echt())
    e = ML.echtheit_lesen(msg)
    assert e["dkim"] == e["spf"] == e["dmarc"] == "pass" and e["pruefer"] == "mx.google.com"
    assert e["dkim_d"] == ["news.musterladen.example"] and e["lu_signiert"] and e["lup_signiert"]
    w = ML.abmelden_lesen(msg)
    assert w["https"] == ["https://news.musterladen.example/abmelden?t=AB12"] and w["one_click"]
    assert w["text"][0] == {"url": "https://news.musterladen.example/u/AB12", "wort": "Hier abmelden"}
    assert ML.liste_kennung(msg) == "123.news.musterladen.example"
    assert ML.echtheit_lesen(email.message_from_bytes(RECHNUNG)) == {}  # ohne Prüfung durch den Server
    assert ML.abmelden_lesen(email.message_from_bytes(RECHNUNG)) == {}
    # eine nachträglich eingefügte, gefälschte Prüfung weiter unten zählt nicht – nur die oberste
    falsch = b"Authentication-Results: mx.google.com; dkim=fail; spf=softfail smtp.mailfrom=x@betrug.example\r\n" + \
        newsletter_echt()
    assert ML.echtheit_lesen(email.message_from_bytes(falsch))["dkim"] == "fail"
    claude = ML.abmelden_fuer_claude({"abmelde_wege": w})
    assert claude["domains"][0] == "news.musterladen.example" and claude["one_click"] and "AB12" not in str(claude)


def test_abmelden_bewerten():
    msg = email.message_from_bytes(newsletter_echt())
    e = ML.echtheit_lesen(msg)
    m = {"von": "news@musterladen.example", "echtheit": e, "abmelde_wege": ML.abmelden_lesen(msg), "auswertung": None}
    assert ML.abmelden_bewerten(m)["status"] == "pruefen"  # Claude hat noch nicht geprüft
    m["auswertung"] = {"spam_geprueft": True, "abmelden_ok": True}
    b = ML.abmelden_bewerten(m)
    assert b["status"] == "ok" and b["art"] == "one_click" and b["domain"] == "news.musterladen.example"
    assert b["geprueft"][0] == "Absender bestätigt (DMARC)" and "gehört zum Absender" in b["geprueft"][1]
    m["echtheit"] = {**e, "lup_signiert": False}  # ohne Signatur über List-Unsubscribe-Post: nur die Seite
    assert ML.abmelden_bewerten(m)["art"] == "link"
    m["echtheit"] = e
    m["abgemeldet"] = {"art": "one_click", "status": "fehler"}  # Ein-Klick ging nicht: Seite anbieten
    assert ML.abmelden_bewerten(m)["art"] == "link"
    m["abgemeldet"] = {"art": "one_click", "status": "ok", "zeit": "2026-12-09T12:00:00+01:00"}
    assert ML.abmelden_bewerten(m)["status"] == "abgemeldet"
    m.pop("abgemeldet")
    m["auswertung"] = {"spam_geprueft": True, "spam": True}
    assert ML.abmelden_bewerten(m)["status"] == "spam"  # bei Spam nie abmelden
    m["auswertung"] = {"spam_geprueft": True, "abmelden_ok": False, "abmelden_grund": "Domain unbekannt"}
    b = ML.abmelden_bewerten(m)
    assert b["status"] == "gesperrt" and "Domain unbekannt" in b["text"]
    m["auswertung"] = {"spam_geprueft": True, "abmelden_ok": True}
    m["echtheit"] = {"dkim": "fail", "spf": "softfail", "dmarc": "fail", "dkim_d": []}  # gefälschter Absender
    assert ML.abmelden_bewerten(m)["status"] == "gesperrt"
    m["echtheit"] = e
    m["auswertung"] = {"spam_geprueft": True}
    leer = {"https": [], "http": [], "mailto": [], "one_click": False}
    m["abmelde_wege"] = {**leer, "text": [{"url": "https://fremd.example/x", "wort": "Abmelden"}]}
    b = ML.abmelden_bewerten(m)
    assert b["status"] == "gesperrt" and "fremd.example" in b["text"]  # kein Bezug zum Absender
    m["abmelde_wege"] = {**leer, "text": [{"url": "https://musterladen.us1.list-manage.com/unsubscribe?u=1",
                                           "wort": "Abmelden"}]}
    b = ML.abmelden_bewerten(m)
    assert b["status"] == "ok" and b["art"] == "link" and "Mailchimp" in b["geprueft"][1]
    for url in ("http://news.musterladen.example/x", "https://192.0.2.7/x", "https://bit.ly/abc",
                "https://ich@news.musterladen.example/x", "https://news.musterladen.example:8443/x"):
        m["abmelde_wege"] = {**leer, "text": [{"url": url, "wort": "Abmelden"}]}
        assert ML.abmelden_bewerten({**m, "auswertung": {"spam_geprueft": True, "abmelden_ok": True}})["status"] == \
            "gesperrt", url
    m["abmelde_wege"] = {**leer, "mailto": ["mailto:abmelden@musterladen.example?subject=stop"], "text": []}
    b = ML.abmelden_bewerten(m)
    assert b["status"] == "ok" and b["art"] == "mail"
    assert ML.abmelden_bewerten({"von": "a@b.example"})["status"] == ""


def test_spam_in_der_auswertung():
    heute = date(2026, 12, 9)
    aus, fehler, _h = ML.mail_auswertung_pruefen(
        {"zusammenfassung": "Gewinnspiel.", "kategorie": "werbung", "spam": True, "spam_grund": "Fremdes Gewinnspiel",
         "abmelden_ok": "false"}, heute=heute, ziele_erlaubt=(), labels=[], anhaenge_namen=[],
        betreff="Sie haben gewonnen")
    assert not fehler and aus["spam"] and aus["spam_grund"] == "Fremdes Gewinnspiel" and aus["abmelden_ok"] is False
    assert aus["spam_geprueft"]
    aus, _f, _h = ML.mail_auswertung_pruefen({"zusammenfassung": "Rechnung.", "spam_grund": "?"}, heute=heute,
                                             ziele_erlaubt=(), labels=[], anhaenge_namen=[], betreff="Rechnung")
    assert aus["spam"] is False and aus["spam_grund"] == "" and aus["abmelden_ok"] is None and aus["spam_geprueft"]
    assert ML.pruefung_pruefen("kaputt")[1]


@pytest.mark.asyncio
async def test_erledigt_und_wieder_oeffnen(hass, paperless, webdav, fach):
    dexcom_anmelden(hass)
    kern = await mit_postfach(hass, paperless, webdav)
    await dienst(hass, "mails_abrufen")
    await fertig(kern)
    r = next(x for x in kern.mail.daten["mails"].values() if x["uid"] == "101")
    w = next(x for x in kern.mail.daten["mails"].values() if x["uid"] == "103")
    assert (await dienst(hass, "auswertung_speichern", id=r["id"], auswertung={
        "titel": "Stromrechnung 4711", "zusammenfassung": "Rechnung über 123,45 €.", "kategorie": "rechnung",
        "aufgaben": [{"text": "123,45 € überweisen (Rechnung 4711)", "bis": "2026-12-20", "stufe": "muss"}]}))["ok"]
    assert kern.zaehler()["muss"] == 1

    # eine neue Mail, die noch auf Claude wartet: als erledigt braucht sie keine Auswertung mehr
    assert kern.mail.wartet(w)
    assert (await dienst(hass, "mail", id=w["id"], aktion="erledigt"))["ok"]
    assert w["erledigt"] and w["gesehen"] and not kern.mail.wartet(w)
    assert (await dienst(hass, "offene_dokumente"))["mails_offen"] == 0

    # mit Aufgaben: abgehakt (Standard), aus „Alle“, unter „Erledigt“ und in der Suche
    erg = await dienst(hass, "mail", id=r["id"], aktion="erledigt")
    assert erg["aufgaben_erledigt"] == 1 and erg["aufgaben_offen"] == 0 and kern.zaehler()["muss"] == 0
    liste = kern.mail.liste("alle")
    assert {m["id"] for m in liste["mails"]}.isdisjoint({r["id"], w["id"]}) and liste["zahlen"]["erledigt"] == 2
    assert {m["id"] for m in kern.mail.liste("erledigt")["mails"]} == {r["id"], w["id"]}
    assert kern.mail.liste("alle", "stromrechnung")["gesamt"] == 1
    assert kern.mail.liste("werbung")["gesamt"] == 1  # Aufräum-Filter zeigen auch Erledigte
    assert kern.mail.fuer_karte(r)["erledigt"]

    # wieder öffnen: genau die mit abgehakten Aufgaben sind wieder offen
    assert (await dienst(hass, "mail", id=r["id"], aktion="wieder_oeffnen"))["ok"]
    assert not r["erledigt"] and kern.zaehler()["muss"] == 1 and "mit_mail" not in r["aufgaben"][0]
    # eine Aufgabe, die du danach von Hand abhakst, bleibt beim nächsten „Wieder öffnen“ abgehakt
    assert (await dienst(hass, "mail", id=r["id"], aktion="erledigt"))["aufgaben_erledigt"] == 1
    aufgabe = r["aufgaben"][0]["id"]
    assert (await dienst(hass, "aufgabe", id=r["id"], aufgabe=aufgabe, erledigt=False))["ok"]
    assert (await dienst(hass, "aufgabe", id=r["id"], aufgabe=aufgabe, erledigt=True))["ok"]
    assert (await dienst(hass, "mail", id=r["id"], aktion="wieder_oeffnen"))["ok"]
    assert r["aufgaben"][0]["erledigt"] and kern.zaehler()["muss"] == 0
    assert (await dienst(hass, "aufgabe", id=r["id"], aufgabe=aufgabe, erledigt=False))["ok"]
    erg = await dienst(hass, "mail", id=r["id"], aktion="erledigt", aufgaben_erledigen=False)
    assert erg["aufgaben_offen"] == 1 and kern.zaehler()["muss"] == 1
    # neu auswerten lassen holt die Mail zurück in die Liste
    assert (await dienst(hass, "mail", id=w["id"], aktion="neu_auswerten"))["ok"]
    assert not w["erledigt"] and kern.mail.wartet(w)


@pytest.mark.asyncio
async def test_im_postfach_loeschen_und_spam(hass, paperless, webdav, fach):
    kern = await mit_postfach(hass, paperless, webdav)
    await dienst(hass, "mails_abrufen")
    await fertig(kern)
    r = next(x for x in kern.mail.daten["mails"].values() if x["uid"] == "101")
    d = next(x for x in kern.mail.daten["mails"].values() if x["uid"] == "102")
    w = next(x for x in kern.mail.daten["mails"].values() if x["uid"] == "103")
    pfad = kern.mail._pfad(r["id"])  # noqa: SLF001
    assert os.path.exists(pfad)

    # Postfach nicht erreichbar: die Mail bleibt in der Liste
    fach.fehler = postfach.VerbindungFehler("weg")
    erg = await dienst(hass, "mail", id=r["id"], aktion="loeschen")
    assert not erg["ok"] and "nicht erreichbar" in erg["fehler"] and kern.mail.mail(r["id"]) is not None
    fach.fehler = None

    # in den Papierkorb – und sofort aus der Liste (samt Text); kommt nicht wieder
    erg = await dienst(hass, "mail", id=r["id"], aktion="loeschen")
    await fertig(kern)
    assert erg["ok"] and erg["anzahl"] == 1 and fach.verschoben == [("101", "papierkorb")]
    assert kern.mail.mail(r["id"]) is None and not os.path.exists(pfad)
    assert (await dienst(hass, "mails_abrufen"))["neu"] == 0

    # in den Spam-Ordner: sofort aus der Liste, der Absender wird gemerkt
    erg = await dienst(hass, "mail", ids=[w["id"]], aktion="spam")
    assert erg["ok"] and fach.verschoben[-1] == ("103", "spam") and kern.mail.mail(w["id"]) is None
    assert ML.abmeldung_schluessel(w) in kern.mail.daten["abmeldungen"]
    # kommt danach doch wieder etwas von diesem Absender: steht gleich an der Mail, und Claude sieht es
    fach.mails["105"] = (roh_mail("Musterladen <news@musterladen.example>", "Noch ein Angebot", "Jetzt kaufen!",
                                  liste=True), "1785000000000000105", "promotions")
    await dienst(hass, "mails_abrufen")
    await fertig(kern)
    wieder = kern.mail.mail(ML.mail_id("1785000000000000105"))
    assert wieder["nach_abmeldung"]["art"] == "spam"
    eintrag = next(x for x in (await dienst(hass, "offene_dokumente"))["mails"] if x["id"] == wieder["id"])
    assert eintrag["spam_verschoben_am"] and "abgemeldet_am" not in eintrag

    # im Postfach schon weg (z. B. in Gmail gelöscht): trotzdem aus der Liste
    fach.mails.pop("102")
    erg = await dienst(hass, "mail", id=d["id"], aktion="loeschen")
    assert erg["ok"] and erg["fehlte"] == 1 and erg["anzahl"] == 0 and kern.mail.mail(d["id"]) is None
    assert not (await dienst(hass, "mail", id="m0123456789abcdef", aktion="spam"))["ok"]


@pytest.mark.asyncio
async def test_abmelden_erst_nach_pruefung(hass, paperless, webdav, fach, monkeypatch):
    fach.mails = {"201": (newsletter_echt(), "1785000000000000201", "promotions")}
    gesendet: list[str] = []
    antworten = [200]

    async def senden(korb, url):
        gesendet.append(url)
        return antworten.pop(0)

    monkeypatch.setattr(mails_modul, "abmelden_senden", senden)
    monkeypatch.setattr(mails_modul, "oeffentliche_adresse", lambda host: host.endswith(".example"))
    kern = await mit_postfach(hass, paperless, webdav)
    await dienst(hass, "mails_abrufen")
    await fertig(kern)
    m = kern.mail.mail(ML.mail_id("1785000000000000201"))
    assert m["echtheit"]["dmarc"] == "pass" and m["abmelde_wege"]["one_click"] and m["kopf_v"] == 1
    karte = kern.mail.fuer_karte(m)
    assert karte["abmelden"]["status"] == "pruefen" and karte["echtheit"] == "Absender bestätigt (DMARC)"
    assert kern.mail.liste("abmelden")["gesamt"] == 1

    # vor der Prüfung durch Claude geht nichts raus
    erg = await dienst(hass, "mail", id=m["id"], aktion="abmelden")
    assert not erg["ok"] and not gesendet

    # Claude sieht Echtheit und die Domains der Abmeldung – nie den Link selbst
    offen = await dienst(hass, "offene_dokumente")
    eintrag = offen["mails"][0]
    assert eintrag["echtheit"]["dmarc"].startswith("pass") and eintrag["abmelden"]["one_click"]
    assert eintrag["abmelden"]["domains"][0] == "news.musterladen.example" and "AB12" not in str(eintrag)
    assert "abmelden_ok" in offen["mail_anleitung"] and "nur_pruefen" in offen["mail_anleitung"]
    assert (await dienst(hass, "auswertung_speichern", id=m["id"], auswertung={
        "zusammenfassung": "Werbung.", "kategorie": "newsletter", "spam": False, "abmelden_ok": True}))["ok"]
    assert kern.mail.fuer_karte(m)["abmelden"]["art"] == "one_click"

    # Ein-Klick: Home Assistant schickt die Abmeldung, es öffnet sich keine Seite
    erg = await dienst(hass, "mail", id=m["id"], aktion="abmelden")
    assert erg["ok"] and erg["art"] == "one_click" and gesendet == ["https://news.musterladen.example/abmelden?t=AB12"]
    assert m["abgemeldet"]["status"] == "ok" and kern.mail.fuer_karte(m)["abmelden"]["status"] == "abgemeldet"
    assert kern.mail.liste("abmelden")["gesamt"] == 0
    assert kern.mail.daten["abmeldungen"]["123.news.musterladen.example"]["art"] == "one_click"

    # kommt zehn Tage später doch wieder Post von der Liste: steht an der Mail, und Claude sieht es
    fach.mails["202"] = (newsletter_echt("Noch mehr Angebote", "Sat, 19 Dec 2026 11:00:00 +0100"),
                         "1785000000000000202", "promotions")
    await dienst(hass, "mails_abrufen")
    await fertig(kern)
    neu = kern.mail.mail(ML.mail_id("1785000000000000202"))
    assert neu["nach_abmeldung"]["art"] == "one_click" and kern.mail.fuer_karte(neu)["nach_abmeldung"]
    eintrag = next(x for x in (await dienst(hass, "offene_dokumente"))["mails"] if x["id"] == neu["id"])
    assert eintrag["abgemeldet_am"] == m["abgemeldet"]["zeit"][:10] and eintrag["abmeldung_art"] == "ein_klick"

    # lehnt der Absender ab: Fehler merken und die Abmeldeseite anbieten (dann ohne Ein-Klick)
    assert (await dienst(hass, "auswertung_speichern", id=neu["id"], auswertung={
        "zusammenfassung": "Werbung.", "kategorie": "newsletter", "abmelden_ok": True}))["ok"]
    antworten.append(400)
    erg = await dienst(hass, "mail", id=neu["id"], aktion="abmelden")
    assert not erg["ok"] and "HTTP 400" in erg["fehler"] and neu["abgemeldet"]["status"] == "fehler"
    b = kern.mail.fuer_karte(neu)["abmelden"]
    assert b["status"] == "ok" and b["art"] == "link" and b["url"].startswith("https://news.musterladen.example/")
    erg = await dienst(hass, "mail", id=neu["id"], aktion="abmelden")
    assert erg["ok"] and erg["art"] == "link" and len(gesendet) == 2 and neu["abgemeldet"]["status"] == "geoeffnet"

    # Adressen ins eigene Netz nimmt Home Assistant nicht
    monkeypatch.setattr(mails_modul, "oeffentliche_adresse", lambda host: False)
    neu["abgemeldet"] = None
    erg = await dienst(hass, "mail", id=neu["id"], aktion="abmelden")
    assert not erg["ok"] and "nicht ins Internet" in erg["fehler"] and len(gesendet) == 2


@pytest.mark.asyncio
async def test_claude_prueft_vorhandene_mails(hass, paperless, webdav, fach):
    dexcom_anmelden(hass)
    kern = await mit_postfach(hass, paperless, webdav)
    schluessel = await dienst(hass, "schluessel_vorbereiten")
    block = base64.b64decode(schluessel["schluessel"])
    wert = base64.b64encode(bytes(a ^ b for a, b in zip(TOKEN.encode(), block, strict=False))).decode()
    assert (await dienst(hass, "schluessel_setzen", id=schluessel["id"], wert=wert, adresse=ROUTINE))["ok"]
    await dienst(hass, "mails_abrufen")
    await fertig(kern)
    r = next(x for x in kern.mail.daten["mails"].values() if x["uid"] == "101")
    w = next(x for x in kern.mail.daten["mails"].values() if x["uid"] == "103")
    # r wurde vor 1.24.0 ausgewertet (ohne Spam-Prüfung), w noch gar nicht; die Dexcom-Mail braucht keine Prüfung
    assert (await dienst(hass, "auswertung_speichern", id=r["id"], auswertung={
        "titel": "Stromrechnung 4711", "zusammenfassung": "Rechnung über 123,45 €.", "kategorie": "rechnung",
        "aufgaben": [{"text": "123,45 € überweisen (Rechnung 4711)", "bis": "2026-12-20", "stufe": "muss"}]}))["ok"]
    for schluessel_alt in ("spam", "spam_grund", "abmelden_ok", "abmelden_grund", "spam_geprueft"):
        r["auswertung"].pop(schluessel_alt)
    assert {m["id"] for m in kern.mail.ungeprueft()} == {r["id"], w["id"]}
    assert kern.mail.status()["mails_ungeprueft"] == 2 and kern.mail.fuer_karte(r)["ungeprueft"]

    ha_attrappe.SITZUNG.aufrufe.clear()
    erg = await dienst(hass, "mail", aktion="pruefen_lassen", alle=True)
    await fertig(kern)
    assert erg["ok"] and erg["auswerten"] == 1 and erg["pruefen"] == 1 and erg["sofort"] == "geplant"
    assert kern.mail.status()["mails_ungeprueft"] == 0  # angefordert: der Knopf zählt sie nicht mehr
    assert await hass.spaeter_ausloesen() >= 1
    assert "assistent-mails anzahl=2" in ha_attrappe.SITZUNG.aufrufe[-1]["data"]

    offen = await dienst(hass, "offene_dokumente")
    e_r = next(x for x in offen["mails"] if x["id"] == r["id"])
    assert e_r["nur_pruefen"] and e_r["bisher"]["titel"] == "Stromrechnung 4711"
    assert "nur_pruefen" not in next(x for x in offen["mails"] if x["id"] == w["id"])
    antwort = await dienst(hass, "auswertung_speichern", auswertungen=[
        {"id": r["id"], "pruefung": {"spam": False, "phishing": False,
                                     "abstellen": {"art": "nicht_moeglich", "grund": "Rechnung zum Vertrag"}}},
        {"id": w["id"], "auswertung": {"zusammenfassung": "Gewinnspiel.", "kategorie": "werbung", "spam": True,
                                       "spam_grund": "Fremdes Gewinnspiel"}}])
    assert antwort["ok"], antwort
    assert r["auswertung"]["spam_geprueft"] and r["auswertung"]["titel"] == "Stromrechnung 4711"
    assert r["auswertung"]["abstellen"]["art"] == "nicht_moeglich" and r["auswertung"]["abstellen_geprueft"]
    assert r["aufgaben"] and not r["pruefen"]  # Aufgaben und Auswertung bleiben
    assert kern.mail.ungeprueft() == [] and (await dienst(hass, "offene_dokumente"))["mails_offen"] == 0
    assert [m["id"] for m in kern.mail.liste("spam")["mails"]] == [w["id"]] and kern.zaehler()["mails_spam"] == 1
    assert kern.mail.fuer_karte(w)["spam"] and kern.mail.fuer_karte(w)["spam_grund"] == "Fremdes Gewinnspiel"
    # eine Prüfung ohne Auswertung gibt es nicht
    w2 = next(x for x in kern.mail.daten["mails"].values() if x["uid"] == "102")
    assert not (await dienst(hass, "auswertung_speichern", id=w2["id"], pruefung={"spam": False}))["ok"]
    assert (await dienst(hass, "mail", aktion="pruefen_lassen", alle=True))["anzahl"] == 0


@pytest.mark.asyncio
async def test_viele_mails_kommen_nacheinander_dran(hass, paperless, webdav, fach, monkeypatch):
    kern = await mit_postfach(hass, paperless, webdav)
    await dienst(hass, "mails_abrufen")
    await fertig(kern)
    monkeypatch.setattr(mails_modul, "MAIL_JE_LAUF", 1)
    ids = [m["id"] for m in kern.mail.wartend()]
    assert len(ids) == 3
    kern.mail.gestartet(ids, ha_attrappe.UHR.now())
    assert [kern.mail.mail(i)["starts"] for i in ids] == [1, 0, 0]  # nur die, die der Lauf nimmt


@pytest.mark.asyncio
async def test_aeltere_mails_nachlesen(hass, paperless, webdav, fach):
    kern = await mit_postfach(hass, paperless, webdav)
    await dienst(hass, "mails_abrufen")
    await fertig(kern)
    for m in kern.mail.daten["mails"].values():  # so, wie vor 1.24.0 geholt
        for schluessel in ("echtheit", "abmelde_wege", "liste_id", "kopf_v"):
            m.pop(schluessel, None)
    n = next(x for x in kern.mail.daten["mails"].values() if x["uid"] == "103")
    assert kern.mail.fuer_karte(n)["abmelden"]["status"] == "" and kern.mail.fuer_karte(n)["echtheit"] == ""
    assert await kern.mail.nachlesen() == 3
    assert n["kopf_v"] == 1 and n["abmelde_wege"]["https"] == ["https://news.example.org/abmelden"]
    assert len(fach.nachgelesen) == 3 and await kern.mail.nachlesen() == 0
    # vor dem Abholen durch Claude werden fehlende Angaben nachgelesen
    n.pop("kopf_v")
    fach.nachgelesen.clear()
    await dienst(hass, "offene_dokumente")
    assert fach.nachgelesen == [n["id"]]
    # nicht mehr im Postfach: nicht immer wieder versuchen
    n.pop("kopf_v")
    fach.mails.pop("103")
    assert await kern.mail.nachlesen([n]) == 1 and n["kopf_v"] == 1 and ML.stand_im_postfach(n) == "weg"


class FakeImap:
    """Gmail über IMAP im Kleinen: MOVE und UIDPLUS erst nach der Anmeldung, Ordner mit Merkmalen (deutsch)."""

    faehig = b"IMAP4rev1 X-GM-EXT-1 UIDPLUS MOVE"
    letzte: FakeImap | None = None

    def __init__(self, server, port, ssl_context=None, timeout=None):
        self.capabilities = ("IMAP4REV1", "X-GM-EXT-1", "AUTH=PLAIN")
        self.befehle: list[tuple] = []
        FakeImap.letzte = self

    def login(self, benutzer, passwort):
        return "OK", [b"ok"]

    def capability(self):
        return "OK", [self.faehig]

    def list(self):
        return "OK", [b'(\\HasNoChildren \\All) "/" "[Gmail]/Alle Nachrichten"',
                      b'(\\HasNoChildren \\Trash) "/" "[Gmail]/Papierkorb"',
                      b'(\\HasNoChildren \\Junk) "/" "[Gmail]/Spam"', b'(\\HasNoChildren) "/" "INBOX"']

    def select(self, ordner, readonly=True):
        self.befehle.append(("SELECT", ordner, readonly))
        return "OK", [b"3"]

    def response(self, name):
        return name, [b"7"]

    def uid(self, befehl, *args):
        self.befehle.append((befehl, *args))
        if befehl == "SEARCH" and args[0] == "X-GM-MSGID":
            return "OK", [b"101" if args[1] == "17" else b""]
        return "OK", [None]

    def logout(self):
        return "BYE", []


def test_postfach_verschieben_imap(monkeypatch):
    monkeypatch.setattr(postfach.imaplib, "IMAP4_SSL", FakeImap)
    zugang = {"server": "imap.example.org", "port": 993, "benutzer": "max@example.org", "passwort": "x"}
    r = postfach.verschieben(zugang, eintraege=[{"id": "m1", "uid": "101", "gm_msgid": "17"},
                                                {"id": "m2", "uid": "102", "gm_msgid": "18"}], ziel="papierkorb")
    assert r["ordner"] == "[Gmail]/Papierkorb" and r["mails"] == {"m1": {"ok": True}, "m2": {"ok": False, "fehlt": True}}
    befehle = FakeImap.letzte.befehle
    assert ("SELECT", '"[Gmail]/Alle Nachrichten"', False) in befehle  # zum Ändern geöffnet
    assert ("MOVE", "101", '"[Gmail]/Papierkorb"') in befehle
    # ohne MOVE: kopieren, als gelöscht markieren, genau diese Mail entfernen
    monkeypatch.setattr(FakeImap, "faehig", b"IMAP4rev1 X-GM-EXT-1 UIDPLUS")
    r = postfach.verschieben(zugang, eintraege=[{"id": "m1", "uid": "101", "gm_msgid": "17"}], ziel="spam")
    assert r["ordner"] == "[Gmail]/Spam" and r["mails"]["m1"]["ok"]
    befehle = FakeImap.letzte.befehle
    assert ("COPY", "101", '"[Gmail]/Spam"') in befehle and ("STORE", "101", "+FLAGS.SILENT", "(\\Deleted)") in befehle
    assert ("EXPUNGE", "101") in befehle
    with pytest.raises(postfach.PostfachFehler):
        postfach.verschieben(zugang, eintraege=[], ziel="woanders")


# ---------------------------------------------------------------- 1.25.0: liegt die Mail noch in Gmail?

@pytest.mark.asyncio
async def test_nachsehen_ob_mails_noch_in_gmail_liegen(hass, paperless, webdav, fach):
    kern = await mit_postfach(hass, paperless, webdav)
    await dienst(hass, "mails_abrufen")
    await fertig(kern)
    r = next(x for x in kern.mail.daten["mails"].values() if x["uid"] == "101")
    d = next(x for x in kern.mail.daten["mails"].values() if x["uid"] == "102")
    w = next(x for x in kern.mail.daten["mails"].values() if x["uid"] == "103")
    k = kern.mail.fuer_karte(r)
    assert k["im_postfach"] and k["gmail_grund"] == "" and k["gmail_link"]

    # in Gmail: 101 in den Papierkorb, 103 in den Spam-Ordner, 102 endgültig gelöscht
    fach.papierkorb.add(fach.mails.pop("101")[1])
    fach.spam_ordner.add(fach.mails.pop("103")[1])
    fach.mails.pop("102")
    erg = await dienst(hass, "mails_abrufen")  # von Hand: genau nachsehen
    assert erg["ok"] and erg["nicht_in_gmail"] == 3
    k = kern.mail.fuer_karte(r)
    assert k["postfach_stand"] == "papierkorb" and k["gmail_grund"] == "sie im Papierkorb liegt"
    assert not k["im_postfach"] and "30 Tage" in k["postfach_satz"]
    assert k["gmail_ordner"] == "https://mail.google.com/mail/u/max@example.org/#trash"
    assert k["postfach_kurz"] == "im Gmail-Papierkorb" and k["postfach_geprueft"]
    k = kern.mail.fuer_karte(w)
    assert k["gmail_grund"] == "sie im Spam-Ordner liegt" and k["gmail_ordner"].endswith("#spam")
    k = kern.mail.fuer_karte(d)
    assert k["gmail_grund"] == "sie endgültig gelöscht ist" and not k["gmail_ordner"]

    # nicht mehr im Postfach: Claude muss sie nicht mehr auswerten oder prüfen
    assert not kern.mail.wartet(w) and (await dienst(hass, "offene_dokumente"))["mails_offen"] == 0
    assert kern.mail.ungeprueft() == []

    # alle 10 Minuten nur kurz nachsehen – genau erst wieder nach 6 Stunden
    fach.genau.clear()
    await kern.mail.abrufen(grund="zeitplan")
    assert fach.genau[-1] == [] and kern.mail.fuer_karte(r)["postfach_stand"] == "papierkorb"
    ha_attrappe.UHR.vor(hours=7)
    await kern.mail.abrufen(grund="zeitplan")
    assert set(fach.genau[-1]) == {r["id"], d["id"], w["id"]}

    # aus dem Papierkorb zurückgeholt (neue UID): wieder zu öffnen
    fach.papierkorb.discard(r["gm_msgid"])
    fach.mails["111"] = (RECHNUNG, r["gm_msgid"], "")
    await dienst(hass, "mails_abrufen")
    k = kern.mail.fuer_karte(r)
    assert k["im_postfach"] and k["gmail_grund"] == "" and r["uid"] == "111"
    assert r["id"] in fach.genau[-1] and d["id"] not in fach.genau[-1]  # gelöschte kommen nicht zurück

    # ohne Gmail-Kennung lässt sich kein Link bauen – auch das steht dabei
    r["gm_msgid"] = r["gm_thrid"] = ""
    assert kern.mail.fuer_karte(r)["gmail_grund"] == "ihr die Gmail-Kennung fehlt"


class FakeGmail(FakeImap):
    """Gmail mit Ordnern: welche UIDs mit welcher Nachrichtenkennung wo liegen."""

    inhalt = {"[Gmail]/Alle Nachrichten": {"101": "17", "120": "20"}, "[Gmail]/Papierkorb": {"5": "18"},
              "[Gmail]/Spam": {"9": "19"}}

    def select(self, ordner, readonly=True):
        self.ordner = ordner.strip('"')
        return super().select(ordner, readonly)

    def create(self, ordner):
        self.befehle.append(("CREATE", ordner))
        return "OK", [b"angelegt"]

    def uid(self, befehl, *args):
        self.befehle.append((befehl, *args))
        ordner = self.inhalt.get(self.ordner, {})
        if befehl == "FETCH" and args[1] == "(UID X-GM-MSGID)":
            return "OK", [f"{n} (UID {u} X-GM-MSGID {ordner[u]})".encode() for n, u in enumerate(args[0].split(","), 1)
                          if u in ordner]
        if befehl == "SEARCH" and args[0] == "X-GM-MSGID":
            return "OK", [" ".join(u for u, msgid in ordner.items() if msgid == args[1]).encode()]
        if befehl == "FETCH" and args[1] == "(BODY.PEEK[])" and args[0] in ordner:
            return "OK", [(f"1 (UID {args[0]} BODY[] {{9}}".encode(), f"Mail {ordner[args[0]]}".encode()), b")"]
        return "OK", [None]


def test_roh_auch_aus_papierkorb_und_spam(monkeypatch):
    monkeypatch.setattr(postfach.imaplib, "IMAP4_SSL", FakeGmail)
    zugang = {"server": "imap.example.org", "port": 993, "benutzer": "max@example.org", "passwort": "x"}
    assert postfach.roh_holen(zugang, uid="101", gm_msgid="17") == b"Mail 17"
    assert postfach.roh_holen(zugang, uid="103", gm_msgid="18") == b"Mail 18"  # aus dem Papierkorb
    assert ("SELECT", '"[Gmail]/Papierkorb"', True) in FakeGmail.letzte.befehle
    assert postfach.roh_holen(zugang, uid="104", gm_msgid="19") == b"Mail 19"  # aus dem Spam-Ordner
    with pytest.raises(postfach.PostfachFehler, match="endgültig gelöscht"):
        postfach.roh_holen(zugang, uid="105", gm_msgid="21")


def test_vorhanden_pruefen_imap(monkeypatch):
    monkeypatch.setattr(postfach.imaplib, "IMAP4_SSL", FakeGmail)
    zugang = {"server": "imap.example.org", "port": 993, "benutzer": "max@example.org", "passwort": "x"}
    with postfach.Sitzung(zugang) as s:
        aus = postfach.vorhanden_pruefen(s, [
            {"id": "a", "uid": "101", "gm_msgid": "17", "details": True},  # noch da
            {"id": "b", "uid": "102", "gm_msgid": "20", "details": True},  # unter neuer UID wieder da
            {"id": "c", "uid": "103", "gm_msgid": "18", "details": True},  # im Papierkorb
            {"id": "d", "uid": "104", "gm_msgid": "19", "details": True},  # im Spam-Ordner
            {"id": "e", "uid": "105", "gm_msgid": "21", "details": True},  # endgültig gelöscht
            {"id": "f", "uid": "106", "gm_msgid": "22", "details": False, "bisher": "papierkorb"},  # nur kurz
        ])
    assert aus == {"a": {"status": "da"}, "b": {"status": "da", "uid": "120"}, "c": {"status": "papierkorb"},
                   "d": {"status": "spam"}, "e": {"status": "geloescht"},
                   "f": {"status": "papierkorb", "ungeprueft": True}}
    befehle = FakeGmail.letzte.befehle
    assert ("FETCH", "101,102,103,104,105,106", "(UID X-GM-MSGID)") in befehle  # alle bekannten auf einmal
    assert ("SELECT", '"[Gmail]/Papierkorb"', True) in befehle  # nur lesend nachgesehen
    # höchstens so viele genau: die übrigen behalten ihren Stand
    with postfach.Sitzung(zugang) as s:
        aus = postfach.vorhanden_pruefen(s, [{"id": "c", "uid": "103", "gm_msgid": "18", "details": True}],
                                         max_suchen=0)
    assert aus == {"c": {"status": "da", "ungeprueft": True}}


class FakeGmailOhneAlle(FakeGmail):
    """„Alle Nachrichten“ ist in Gmail für IMAP ausgeblendet: gelesen wird dann nur INBOX."""

    def list(self):
        return "OK", [b'(\\HasNoChildren \\Trash) "/" "[Gmail]/Papierkorb"', b'(\\HasNoChildren) "/" "INBOX"']


def test_ohne_alle_nachrichten_wird_nicht_nachgesehen(monkeypatch):
    monkeypatch.setattr(postfach.imaplib, "IMAP4_SSL", FakeGmailOhneAlle)
    zugang = {"server": "imap.example.org", "port": 993, "benutzer": "max@example.org", "passwort": "x"}
    with postfach.Sitzung(zugang) as s, pytest.raises(postfach.PostfachFehler):
        postfach.vorhanden_pruefen(s, [{"id": "a", "uid": "101", "gm_msgid": "17", "details": True}])


# ---------------------------------------------------------------- 1.26.0: wie hört diese Post auf?

def test_abstellen_pruefen():
    ab, h = ML.abstellen_pruefen({"art": "Nicht nötig", "grund": "Persönliche Mail"})
    assert ab["art"] == "nicht_noetig" and ab["grund"] == "Persönliche Mail" and not h
    ab, h = ML.abstellen_pruefen({"art": "irgendwas"})
    assert ab == {} and "unbekannt" in h[0]
    assert ML.abstellen_pruefen(None) == ({}, [])
    ab, _h = ML.abstellen_pruefen({"art": "geraet", "geraet": "NAS", "app": "Speicher-Analysator",
                                   "name": "Laufwerksauslastung", "schritte": [f"Schritt {i}" for i in range(9)]})
    assert ab["geraet"] == "nas" and ab["app"] == "speicher_analysator" and len(ab["schritte"]) == 6
    ab, _h = ML.abstellen_pruefen({"art": "geraet", "geraet": "toaster", "app": "x"})
    assert ab["geraet"] == "" and ab["app"] == ""
    assert ML.abstellen_pruefen({"art": "geraet", "geraet": "nas", "app": "Fotos"})[0]["app"] == "sonstiges"
    von = "news@musterladen.example"
    ab, h = ML.abstellen_pruefen({"art": "einstellung", "link": "https://www.musterladen.example/konto/mails"},
                                 von=von)
    assert ab["link"] == "https://www.musterladen.example/konto/mails" and not h
    for link, grund in (("https://konto.fremd.example/x", "gehört nicht zum Absender"),
                        ("http://www.musterladen.example/x", "http statt https"),
                        ("https://bit.ly/abc", "Kurzlink"), ("https://192.0.2.7/x", "IP-Adresse")):
        ab, h = ML.abstellen_pruefen({"art": "einstellung", "link": link}, von=von)
        assert ab["link"] == "" and grund in h[0], (link, h)
    # die Domain der gültigen Signatur zählt wie der Absender
    ab, _h = ML.abstellen_pruefen({"art": "einstellung", "link": "https://mail.versand.example/einstellungen"},
                                  von=von, echtheit={"dkim_d": ["versand.example"]})
    assert ab["link"]
    # bei Spam braucht es keine Anleitung zum Abstellen
    assert ML.pruefung_pruefen({"spam": True})[0]["abstellen_geprueft"]
    assert not ML.pruefung_pruefen({"spam": False})[0]["abstellen_geprueft"]


NAS_BERICHT = roh_mail("Muster-NAS <nas@example.org>", "Bericht „Laufwerksauslastung“ des Speicher-Analysators",
                       "Der geplante Bericht „Laufwerksauslastung“ wurde erstellt.")


def nas_anmelden(hass) -> None:
    hass.config_entries.liste.append(ha_attrappe.ConfigEntry(
        hass, {}, domain="synology_dsm", entry_id="nas1", title="Muster-NAS",
        data={"host": "192.0.2.10", "port": 5001, "ssl": True, "verify_ssl": False, "username": "ha",
              "password": "geheim"}))


@pytest.mark.asyncio
async def test_abstellen_in_der_auswertung(hass, paperless, webdav, fach):
    nas_anmelden(hass)
    fach.mails["120"] = (NAS_BERICHT, "1785000000000000120", "")
    kern = await mit_postfach(hass, paperless, webdav)
    await dienst(hass, "mails_abrufen")
    await fertig(kern)
    offen = await dienst(hass, "offene_dokumente")
    assert offen["mail_geraete"] == {"nas": "Synology NAS", "home_assistant": "Home Assistant"}
    assert "abstellen" in offen["mail_anleitung"]
    n = next(x for x in kern.mail.daten["mails"].values() if x["uid"] == "120")
    r = next(x for x in kern.mail.daten["mails"].values() if x["uid"] == "101")
    antwort = await dienst(hass, "auswertung_speichern", auswertungen=[
        {"id": n["id"], "auswertung": {
            "zusammenfassung": "Bericht der NAS.", "kategorie": "benachrichtigung",
            "abstellen": {"art": "geraet", "quelle": "Synology NAS – Speicher-Analysator",
                          "grund": "Geplanter Bericht mit E-Mail-Versand",
                          "schritte": ["Speicher-Analysator öffnen",
                                       "Berichtsprofile › Laufwerksauslastung › Bearbeiten",
                                       "E-Mail-Adresse entfernen oder den Zeitplan ausschalten"],
                          "geraet": "nas", "app": "speicher_analysator", "name": "Laufwerksauslastung",
                          "link": "https://fremd.example/nas"}}},
        {"id": r["id"], "auswertung": {"zusammenfassung": "Rechnung.", "kategorie": "rechnung"}}])
    assert antwort["ok"], antwort
    assert any("abstellen.link" in x for x in antwort["ergebnisse"][0]["hinweise"])  # fremde Adresse fällt weg
    k = kern.mail.fuer_karte(n)["abstellen"]
    assert k["art"] == "geraet" and k["geraet_name"] == "Synology NAS"
    assert k["geraet_link"] == "https://192.0.2.10:5001/"
    assert k["app_name"] == "Speicher-Analysator" and k["name"] == "Laufwerksauslastung" and len(k["schritte"]) == 3
    assert k["link"] == "" and k["geprueft"]
    assert [m["id"] for m in kern.mail.liste("abstellbar")["mails"]] == [n["id"]]
    # ohne „abstellen“ (ausgewertet vor 1.26.0): „Von Claude prüfen lassen“ holt das nach
    assert kern.mail.fuer_karte(r)["abstellen"] == {"geprueft": False}
    ungeprueft = {m["id"] for m in kern.mail.ungeprueft()}
    assert r["id"] in ungeprueft and n["id"] not in ungeprueft


class FakeDsm:
    """DSM-Web-API im Kleinen: Anmeldung, Schnittstellen, Berichtsprofile, Abmeldung."""

    def __init__(self) -> None:
        self.admin = True
        self.aufrufe: list[dict] = []

    async def senden(self, params: dict) -> dict:
        self.aufrufe.append(dict(params))
        api, methode = params["api"], params["method"]
        if api == "SYNO.API.Auth" and methode == "login":
            if params["passwd"] != "geheim":
                return {"success": False, "error": {"code": 400}}
            return {"success": True, "data": {"sid": "sid-1"}}
        if api == "SYNO.API.Auth":
            return {"success": True}
        if api == "SYNO.API.Info":
            return {"success": True, "data": {"SYNO.Core.Report": {"path": "entry.cgi", "minVersion": 1,
                                                                   "maxVersion": 1}}}
        if api == "SYNO.Core.Report" and methode == "list":
            if not self.admin:
                return {"success": False, "error": {"code": 105}}
            return {"success": True, "data": {"reports": [{"id": 3, "name": "Laufwerksauslastung"}]}}
        return {"success": False, "error": {"code": 103}}


@pytest.mark.asyncio
async def test_nas_berichte(hass, paperless, webdav, monkeypatch):
    await einrichten(hass, paperless, webdav)
    erg = await dienst(hass, "nas_berichte")
    assert not erg["ok"] and "nicht eingerichtet" in erg["fehler"]
    nas_anmelden(hass)
    dsm = FakeDsm()
    monkeypatch.setattr(nas_modul.Nas, "_senden", lambda self, params: dsm.senden(params))
    erg = await dienst(hass, "nas_berichte")
    assert erg["ok"] and erg["adresse"] == "https://192.0.2.10:5001/"
    assert erg["berichte"] == {"reports": [{"id": 3, "name": "Laufwerksauslastung"}]}
    assert [a["method"] for a in dsm.aufrufe] == ["login", "query", "list", "logout"]
    assert dsm.aufrufe[2]["_sid"] == "sid-1" and dsm.aufrufe[2]["version"] == "1"
    dsm.admin = False
    erg = await dienst(hass, "nas_berichte")
    assert not erg["ok"] and "kein Administrator" in erg["fehler"] and dsm.aufrufe[-1]["method"] == "logout"


# ---------------------------------------------------------------- 1.27.0: ähnliche Mails, Berichte der NAS schalten

def nas_bericht_mail(tag: int) -> bytes:
    return roh_mail("Muster-NAS <nas@example.org>", f"Bericht vom {tag}.12.2026: Laufwerksauslastung",
                    "Der geplante Bericht wurde erstellt.")


def test_betreff_muster():
    a, b = "Bericht vom 11.12.2026 (3 neu)", "AW: Bericht vom 12.12.2026 (15 neu)"
    assert ML.betreff_muster(a) == ML.betreff_muster(b)
    assert ML.betreff_muster("Ihre Rechnung 4711") == "ihre rechnung #"
    assert ML.betreff_muster("Ihre Rechnung 4711") != ML.betreff_muster("Ihre Mahnung 4711")


@pytest.mark.asyncio
async def test_aehnliche_mails_ablegen_loeschen(hass, paperless, webdav, fach):
    for u, tag in (("110", 9), ("111", 10), ("112", 11)):
        fach.mails[u] = (nas_bericht_mail(tag), f"17850000000000{u}", "")
    kern = await mit_postfach(hass, paperless, webdav)
    await dienst(hass, "mails_abrufen")
    await fertig(kern)
    # ältere, die nur noch in Gmail stehen (nicht in der Liste)
    fach.mails["90"] = (nas_bericht_mail(1), "1785000000000000090", "")
    fach.mails["91"] = (nas_bericht_mail(2), "1785000000000000091", "")
    fach.mails["92"] = (roh_mail("Muster-NAS <nas@example.org>", "Speicherpool beschädigt", "Bitte prüfen."),
                        "1785000000000000092", "")
    m = next(x for x in kern.mail.daten["mails"].values() if x["uid"] == "112")
    erg = await kern.mail.aehnliche(m)
    assert erg["ok"] and erg["art"] == "betreff" and erg["muster"] == "bericht vom # # # laufwerksauslastung"
    assert [x["diese"] for x in erg["liste"]].count(True) == 1 and len(erg["liste"]) == 3
    assert {x["gm_msgid"] for x in erg["postfach"]} == {"1785000000000000090", "1785000000000000091"}
    alle = await kern.mail.aehnliche(m, art="absender")
    assert len(alle["postfach"]) == 3  # mit „Speicherpool beschädigt“
    assert (await kern.mail.aehnliche(m, postfach_auch=False))["postfach"] == []

    # alle ablegen: Liste und Gmail zusammen, ein Label
    ids = [x["id"] for x in erg["liste"]]
    r = await dienst(hass, "mail", aktion="ablegen", ids=ids, postfach=erg["postfach"],
                     label="NAS/Berichte", archivieren=True)
    assert r["ok"] and r["anzahl"] == 5 and r["nur_gmail"] == 2 and r["neu"], r
    assert {g["uid"] for g in fach.gesetzt} == {"110", "111", "112", "90", "91"}
    assert all(kern.mail.mail(i)["ablage"]["label"] == "NAS/Berichte" for i in ids)

    # alle löschen: aus Gmail in den Papierkorb, die aus der Liste sind gleich weg
    r = await dienst(hass, "mail", aktion="loeschen", ids=ids, postfach=erg["postfach"])
    assert r["ok"] and r["anzahl"] == 5 and r["nur_gmail"] == 2, r
    assert all(kern.mail.mail(i) is None for i in ids) and "92" in fach.mails
    # nur gültige Kennungen aus Gmail werden angenommen
    kaputt = [{"uid": "1", "gm_msgid": "abc"}, {"uid": "x", "gm_msgid": "5"}, "kaputt"]
    assert kern._nur_postfach(kaputt) == []  # noqa: SLF001


@pytest.mark.asyncio
async def test_aehnliche_mails_erledigen_und_uebernehmen(hass, paperless, webdav, fach):
    for u, tag in (("110", 9), ("111", 10)):
        fach.mails[u] = (nas_bericht_mail(tag), f"17850000000000{u}", "")
    kern = await mit_postfach(hass, paperless, webdav)
    await dienst(hass, "mails_abrufen")
    await fertig(kern)
    m = next(x for x in kern.mail.daten["mails"].values() if x["uid"] == "111")
    ids = [x["id"] for x in (await kern.mail.aehnliche(m, postfach_auch=False))["liste"]]
    r = await dienst(hass, "mail", aktion="erledigt", ids=ids)
    assert r["ok"] and r["anzahl"] == 2 and all(kern.mail.mail(i)["erledigt"] for i in ids)
    r = await dienst(hass, "mail", aktion="uebernehmen", ids=ids)
    await fertig(kern)
    assert r["ok"] and r["anzahl"] == 2, r
    assert all(kern.mail.mail(i)["dokumente"] for i in ids)  # je Mail der Mailtext als PDF


class FakeGmailSuche(FakeGmail):
    """Gmail mit Kopfzeilen: Suche nach dem Absender, Betreff und Datum je UID."""

    koepfe = {"201": ("Muster-NAS <nas@example.org>", "Bericht vom 1.12.2026: Laufwerksauslastung", "20"),
              "202": ("Muster-NAS <nas@example.org>", "Speicherpool beschädigt", "21"),
              "203": ("Muster-NAS <nas@example.org>", "Bericht vom 2.12.2026: Laufwerksauslastung", "22"),
              "204": ("Andere <andere@example.org>", "Bericht vom 3.12.2026: Laufwerksauslastung", "23")}

    def uid(self, befehl, *args):
        if befehl == "SEARCH" and args[0] == "X-GM-RAW":
            self.befehle.append((befehl, *args))
            return "OK", [b"201 202 203 204"]
        if befehl == "FETCH" and "HEADER.FIELDS" in args[1]:
            self.befehle.append((befehl, *args))
            aus = []
            for n, u in enumerate(args[0].split(","), 1):
                von, betreff, msgid = self.koepfe[u]
                kopf = f"From: {von}\r\nSubject: {betreff}\r\nDate: Mon, 01 Dec 2026 05:00:00 +0100\r\n\r\n".encode()
                aus += [(f"{n} (X-GM-MSGID {msgid} UID {u} BODY[HEADER.FIELDS (SUBJECT FROM DATE)] {{{len(kopf)}}}"
                         .encode(), kopf), b")"]
            return "OK", aus
        return super().uid(befehl, *args)


def test_aehnliche_suchen_imap(monkeypatch):
    monkeypatch.setattr(postfach.imaplib, "IMAP4_SSL", FakeGmailSuche)
    zugang = {"server": "imap.example.org", "port": 993, "benutzer": "max@example.org", "passwort": "x"}
    muster = ML.betreff_muster("Bericht vom 11.12.2026: Laufwerksauslastung")
    r = postfach.aehnliche_suchen(zugang, von="nas@example.org", muster=muster, art="betreff", ausser={"22"},
                                  max_n=50, max_suche=600, tz=ha_attrappe.ZEITZONE)
    assert [x["uid"] for x in r["mails"]] == ["201"] and not r["mehr"]  # 203 steht schon in der Liste, 204 fremd
    assert r["mails"][0]["betreff"].startswith("Bericht vom 1.12.") and r["mails"][0]["gm_msgid"] == "20"
    # Gmail sucht schon mit den Wörtern des Betreffs (ohne Zahlen) – genau prüft danach das Muster
    assert ("SEARCH", "X-GM-RAW", '"from:nas@example.org subject:(bericht vom laufwerksauslastung)"') in \
        FakeGmailSuche.letzte.befehle
    r = postfach.aehnliche_suchen(zugang, von="nas@example.org", muster="", art="absender", ausser=set(),
                                  max_n=2, max_suche=600, tz=ha_attrappe.ZEITZONE)
    assert [x["uid"] for x in r["mails"]] == ["203", "202"] and r["mehr"]  # neueste zuerst
    assert ("SEARCH", "X-GM-RAW", '"from:nas@example.org"') in FakeGmailSuche.letzte.befehle
    # ohne „Alle Nachrichten“ fände sich nur der Posteingang: dann lieber gar nicht
    monkeypatch.setattr(postfach.imaplib, "IMAP4_SSL", FakeGmailOhneAlle)
    with pytest.raises(postfach.PostfachFehler, match="ausgeblendet"):
        postfach.aehnliche_suchen(zugang, von="nas@example.org", muster="", art="absender", ausser=set(), max_n=5,
                                  max_suche=5, tz=ha_attrappe.ZEITZONE)
    # unsaubere Absender werden gar nicht erst gesucht
    assert postfach.aehnliche_suchen(zugang, von="x OR from:*", muster="", art="absender", ausser=set(), max_n=5,
                                     max_suche=5, tz=ha_attrappe.ZEITZONE) == {"mails": [], "mehr": False}


def test_labels_setzen_imap(monkeypatch):
    monkeypatch.setattr(postfach.imaplib, "IMAP4_SSL", FakeGmail)
    zugang = {"server": "imap.example.org", "port": 993, "benutzer": "max@example.org", "passwort": "x"}
    r = postfach.labels_setzen(zugang, eintraege=[{"id": "a", "uid": "101", "gm_msgid": "17"},
                                                  {"id": "b", "uid": "102", "gm_msgid": "20"},
                                                  {"id": "c", "uid": "103", "gm_msgid": "99"}],
                               label="NAS/Berichte", archivieren=True, anlegen=True)
    assert r["neu"] and r["mails"] == {"a": {"ok": True}, "b": {"ok": True}, "c": {"ok": False, "fehlt": True}}
    befehle = FakeGmail.letzte.befehle
    assert ("STORE", "101,120", "+X-GM-LABELS", '("NAS/Berichte")') in befehle  # beide auf einmal
    assert ("STORE", "101,120", "-X-GM-LABELS", "(\\Inbox)") in befehle


def test_nas_bericht_finden_und_kurz():
    berichte = [{"id": "Speicherbericht Musterhaus", "profile_name": "Speicherbericht Musterhaus",
                 "enable_schedule": True, "hour": "5", "minute": "0", "week_day": "1111111", "mail": ["a@example.org"]},
                {"id": "Doppelte Dateien", "profile_name": "Doppelte Dateien", "enable_schedule": False, "mail": []}]
    assert nas_modul.bericht_kurz(berichte[0]) == {"id": "Speicherbericht Musterhaus",
                                                   "name": "Speicherbericht Musterhaus", "an": True,
                                                   "zeitplan": "täglich um 05:00", "mail": ["a@example.org"]}
    assert nas_modul.bericht_kurz(berichte[1])["zeitplan"] == "ausgeschaltet"
    assert nas_modul.bericht_finden(berichte, "Speicherbericht Musterhaus") == berichte[0]["id"]
    assert nas_modul.bericht_finden(berichte, "Musterhaus Speicherbericht (Laufwerk)") == berichte[0]["id"]
    assert nas_modul.bericht_finden(berichte, "Fotos") == ""
    assert nas_modul.bericht_finden(berichte[:1], "Fotos") == berichte[0]["id"]  # der einzige


class FakeDsmSchalten(FakeDsm):
    """Speicher-Analysator zum Schalten: set ändert das Profil, delete löscht es (Kennung nur als Text)."""

    def __init__(self) -> None:
        super().__init__()
        self.profil = {"id": "Laufwerksauslastung", "profile_name": "Laufwerksauslastung", "enable_schedule": True,
                       "hour": "5", "minute": "0", "week_day": "1111111", "mail": ["max@example.org"],
                       "report_type": ["volume_usage"], "status": "success", "link": "/dar/x/report.html"}
        self.da = True
        self.schluckt = False  # meldet Erfolg, ändert aber nichts

    async def senden(self, params: dict) -> dict:
        import json as _json
        if params.get("api") == "SYNO.Core.Report" and params["method"] in ("list", "set", "delete"):
            self.aufrufe.append(dict(params))
            if params["method"] == "list":
                return {"success": True, "data": {"reports": [dict(self.profil)] if self.da else [], "total": 1}}
            werte = {k: _json.loads(v) for k, v in params.items() if k not in ("api", "version", "method", "_sid")}
            if params["method"] == "delete":
                if not isinstance(werte.get("id"), str):
                    return {"success": False, "error": {"code": 120}}
                self.da = False
                return {"success": True}
            assert "status" not in werte and "link" not in werte  # was die NAS selbst führt, geht nicht zurück
            if not self.schluckt:
                self.profil.update(werte)
            return {"success": True}
        return await super().senden(params)


@pytest.mark.asyncio
async def test_nas_bericht_schalten(hass, paperless, webdav, monkeypatch):
    await einrichten(hass, paperless, webdav)
    nas_anmelden(hass)
    dsm = FakeDsmSchalten()
    monkeypatch.setattr(nas_modul.Nas, "_senden", lambda self, params: dsm.senden(params))
    liste = await hass.services.async_call("pebs_assistent", "nas_berichte", {"name": "Laufwerksauslastung"},
                                           blocking=True, return_response=True)
    assert liste["ok"] and liste["liste"][0]["passt"] and liste["liste"][0]["zeitplan"] == "täglich um 05:00"
    r = await dienst(hass, "nas_bericht", id="Laufwerksauslastung", aktion="mail_aus")
    assert r["ok"] and "Keine Mails mehr" in r["text"] and dsm.profil["mail"] == [] and dsm.profil["enable_schedule"]
    assert dsm.profil["report_type"] == ["volume_usage"] and not r["auch_geaendert"]
    r = await dienst(hass, "nas_bericht", id="Laufwerksauslastung", aktion="aus")
    assert r["ok"] and not dsm.profil["enable_schedule"] and r["liste"][0]["zeitplan"] == "ausgeschaltet"
    dsm.schluckt = True  # die NAS meldet Erfolg, übernimmt es aber nicht: das fällt beim Nachlesen auf
    r = await dienst(hass, "nas_bericht", id="Laufwerksauslastung", aktion="an")
    assert not r["ok"] and "nicht übernommen" in r["fehler"]
    r = await dienst(hass, "nas_bericht", id="Laufwerksauslastung", aktion="loeschen")
    assert r["ok"] and "gelöscht" in r["text"] and not dsm.da and r["liste"] == []
    delete = [a for a in dsm.aufrufe if a.get("method") == "delete"]
    assert [a["id"] for a in delete] == ['["Laufwerksauslastung"]', '"Laufwerksauslastung"']  # erst als Liste
    r = await dienst(hass, "nas_bericht", id="Laufwerksauslastung", aktion="loeschen")
    assert not r["ok"] and "gibt es auf der NAS nicht" in r["fehler"]
    assert not (await dienst(hass, "nas_bericht", id="x", aktion="sprengen"))["ok"]


# ---------------------------------------------------------------- 1.28.0: eigener Betreff mit *

def test_betreff_mit_stern():
    muster = "Muster-NAS Container * in Container Manager wurde unerwartet beendet"
    assert ML.betreff_passt(muster, "Muster-NAS Container Datenbank in Container Manager wurde unerwartet beendet")
    assert ML.betreff_passt(muster, "MUSTER-NAS  container Webserver in Container Manager wurde unerwartet beendet")
    assert not ML.betreff_passt(muster, "Muster-NAS Bericht über die Laufwerke wurde erstellt")
    assert not ML.betreff_passt(muster, "WG: Muster-NAS Container X in Container Manager wurde unerwartet beendet")
    assert ML.betreff_passt("* NAS Container *", "WG: Muster-NAS Container X in Container Manager")
    assert ML.betreff_passt("Rechnung (*)", "Rechnung (4711)") and not ML.betreff_passt("Rechnung (*)", "Rechnung 4711")
    assert ML.betreff_passt("*", "irgendwas")
    # für Gmail nur ganze Wörter – nicht die direkt am * („Paperless*“ wäre nur ein Wortteil)
    assert ML.muster_woerter(muster) == ["muster", "nas", "container", "manager", "wurde", "unerwartet", "beendet"]
    assert ML.muster_woerter("Paperless* läuft") == ["läuft"]


@pytest.mark.asyncio
async def test_aehnliche_mit_eigenem_betreff(hass, paperless, webdav, fach):
    def meldung(container: str) -> bytes:
        return roh_mail("Muster-NAS <nas@example.org>", f"Container {container} wurde unerwartet beendet",
                        "Bitte prüfen.")
    fach.mails["110"] = (meldung("Datenbank"), "1785000000000000110", "")
    fach.mails["111"] = (meldung("Suche"), "1785000000000000111", "")
    fach.mails["112"] = (nas_bericht_mail(11), "1785000000000000112", "")
    kern = await mit_postfach(hass, paperless, webdav)
    await dienst(hass, "mails_abrufen")
    await fertig(kern)
    fach.mails["90"] = (meldung("Webserver"), "1785000000000000090", "")
    m = next(x for x in kern.mail.daten["mails"].values() if x["uid"] == "111")
    gleich = await kern.mail.aehnliche(m)
    assert len(gleich["liste"]) == 1 and gleich["postfach"] == []  # gleicher Betreff: nur dieser Container
    erg = await kern.mail.aehnliche(m, art="muster", muster="  Container *   wurde unerwartet beendet ")
    assert erg["ok"] and erg["art"] == "muster" and erg["muster"] == "Container * wurde unerwartet beendet"
    assert {x["betreff"] for x in erg["liste"]} == {"Container Datenbank wurde unerwartet beendet",
                                                    "Container Suche wurde unerwartet beendet"}
    assert [x["uid"] for x in erg["postfach"]] == ["90"]
    assert not (await kern.mail.aehnliche(m, art="muster", muster=" * "))["ok"]  # ohne Text keine Suche


def test_aehnliche_suchen_mit_stern_imap(monkeypatch):
    monkeypatch.setattr(postfach.imaplib, "IMAP4_SSL", FakeGmailSuche)
    zugang = {"server": "imap.example.org", "port": 993, "benutzer": "max@example.org", "passwort": "x"}
    r = postfach.aehnliche_suchen(zugang, von="nas@example.org", muster="Bericht vom * Laufwerksauslastung",
                                  art="muster", ausser=set(), max_n=50, max_suche=600, tz=ha_attrappe.ZEITZONE)
    assert [x["uid"] for x in r["mails"]] == ["203", "201"]
    assert ("SEARCH", "X-GM-RAW", '"from:nas@example.org subject:(bericht vom laufwerksauslastung)"') in \
        FakeGmailSuche.letzte.befehle


# ---------------------------------------------------------------- 1.75.0: Alle in dieser Auswahl bearbeiten

def test_gmail_woerter():
    assert ML.gmail_woerter('  Paket  "GLS" from:x OR \\ ') == ["Paket", "GLS", "from:x", "OR"]
    assert ML.gmail_woerter("paket Paket PAKET") == ["paket"]  # doppelt zählt einmal
    assert ML.gmail_woerter("") == [] and ML.gmail_woerter(None) == []
    assert len(ML.gmail_woerter(" ".join(f"w{i}" for i in range(20)))) == 8  # wie die Suche der Liste
    assert ML.gmail_woerter("x" * 100) == ["x" * 60]


@pytest.mark.asyncio
async def test_auswahl_der_suche_und_gmail(hass, paperless, webdav, fach):
    for u, tag in (("110", 9), ("111", 10), ("112", 11)):
        fach.mails[u] = (nas_bericht_mail(tag), f"17850000000000{u}", "")
    fach.mails["113"] = (roh_mail("Muster-NAS <nas@example.org>", "Speicherpool beschädigt", "Bitte prüfen."),
                         "1785000000000000113", "")
    kern = await mit_postfach(hass, paperless, webdav)
    await dienst(hass, "mails_abrufen")
    await fertig(kern)
    # Alle Treffer in Kurzform – auch die, die nicht auf der ersten Seite stehen
    erg = kern.mail.liste("alle", "laufwerksauslastung", anzahl=1, auswahl=True)
    assert len(erg["mails"]) == 1 and erg["gesamt"] == 3 and len(erg["auswahl"]) == 3 and erg["auswahl_max"] == 300
    assert {x["betreff"][:11] for x in erg["auswahl"]} == {"Bericht vom"} and "auswahl" not in kern.mail.liste("alle")
    eintrag = erg["auswahl"][0]
    assert set(eintrag) >= {"id", "betreff", "von", "datum", "erledigt", "gesehen", "label", "abgelegt"}
    assert eintrag["von"].endswith("<nas@example.org>")
    # Die Auswahl folgt dem Filter: ungesehen
    for x in erg["auswahl"]:
        kern.mail.mail(x["id"])["gesehen"] = None
    kern.mail.mail(eintrag["id"])["gesehen"] = "2026-12-20T10:00:00+01:00"
    assert len(kern.mail.liste("ungesehen", "laufwerksauslastung", auswahl=True)["auswahl"]) == 2

    # Im ganzen Gmail-Konto: nur, was nicht in der Liste steht
    fach.mails["90"] = (nas_bericht_mail(1), "1785000000000000090", "")
    fach.mails["91"] = (roh_mail("Muster-NAS <nas@example.org>", "Bericht vom 2.11.2026: Laufwerksauslastung", "x"),
                        "1785000000000000091", "")
    g = await kern.mail.gmail_suchen("  Laufwerksauslastung ")
    assert g["ok"] and {x["gm_msgid"] for x in g["postfach"]} == {"1785000000000000090", "1785000000000000091"}, g
    assert fach.gmail_suchen_woerter == ["Laufwerksauslastung"] and g["postfach"][0]["von"].endswith("<nas@example.org>")
    assert not (await kern.mail.gmail_suchen("   "))["ok"]  # ohne Suchwort keine Suche
    assert len((await kern.mail.gmail_suchen("Laufwerksauslastung", 1))["postfach"]) == 1

    # Ausführen wie bei „ähnliche Mails“: Liste und Gmail zusammen
    ids = [x["id"] for x in erg["auswahl"]]
    r = await dienst(hass, "mail", aktion="ablegen", ids=ids, postfach=g["postfach"], label="NAS/Berichte",
                     archivieren=False)
    assert r["ok"] and r["anzahl"] == 5 and r["nur_gmail"] == 2, r
    auswahl = kern.mail.liste("alle", "laufwerksauslastung", auswahl=True)["auswahl"]
    assert all(x["abgelegt"] == "NAS/Berichte" and not x["label"] for x in auswahl)
    r = await dienst(hass, "mail", aktion="erledigt", ids=ids, aufgaben_erledigen=True)
    assert r["ok"] and r["anzahl"] == 3 and all(x["erledigt"] for x in kern.mail.liste(
        "alle", "laufwerksauslastung", auswahl=True)["auswahl"])  # die Suche findet auch erledigte


@pytest.mark.asyncio
async def test_gmail_suche_ohne_gmail(hass, paperless, webdav, fach):
    kern = await mit_postfach(hass, paperless, webdav)
    kern.mail.daten["stand"]["gmail"] = False
    r = await kern.mail.gmail_suchen("Paket")
    assert not r["ok"] and "nur bei Gmail" in r["fehler"]


def test_gmail_suchen_imap(monkeypatch):
    monkeypatch.setattr(postfach.imaplib, "IMAP4_SSL", FakeGmailSuche)
    zugang = {"server": "imap.example.org", "port": 993, "benutzer": "max@example.org", "passwort": "x"}
    r = postfach.gmail_suchen(zugang, woerter=["Bericht", 'Lauf"werks"auslastung'], ausser={"22"}, max_n=50,
                              max_suche=600, tz=ha_attrappe.ZEITZONE)
    assert [x["uid"] for x in r["mails"]] == ["204", "202", "201"] and not r["mehr"]  # 203 steht in der Liste
    # jedes Wort in Anführungszeichen: Gmail nimmt es wörtlich
    assert ("SEARCH", "X-GM-RAW", '"\\"Bericht\\" \\"Laufwerksauslastung\\""') in FakeGmailSuche.letzte.befehle
    r = postfach.gmail_suchen(zugang, woerter=["Bericht"], ausser=set(), max_n=2, max_suche=600,
                              tz=ha_attrappe.ZEITZONE)
    assert [x["uid"] for x in r["mails"]] == ["204", "203"] and r["mehr"]  # neueste zuerst
    assert postfach.gmail_suchen(zugang, woerter=['"', "  "], ausser=set(), max_n=5, max_suche=5,
                                 tz=ha_attrappe.ZEITZONE) == {"mails": [], "mehr": False}
    monkeypatch.setattr(postfach.imaplib, "IMAP4_SSL", FakeGmailOhneAlle)
    with pytest.raises(postfach.PostfachFehler, match="ausgeblendet"):
        postfach.gmail_suchen(zugang, woerter=["Bericht"], ausser=set(), max_n=5, max_suche=5,
                              tz=ha_attrappe.ZEITZONE)
