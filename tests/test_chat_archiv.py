"""Claude Chat-Archiv (ab 1.100.0): Wortlaut der Chats sichern, nichts doppelt, Markdown in Drive, Suche, Rechte.

Alle Chats hier sind erfunden (Musterstadt)."""

from datetime import datetime
import json

from conftest import dienst, einrichten, fertig
import ha_attrappe
import pytest

from custom_components.pebs_assistent import chat_logik as CL

JETZT = datetime(2026, 12, 28, 15, 50, tzinfo=ha_attrappe.ZEITZONE)


def _json(pfad):
    with open(pfad, encoding="utf-8") as f:
        return json.load(f)


def e(rolle, text, zeit=""):
    return {"rolle": rolle, "text": text, **({"zeit": zeit} if zeit else {})}


# ---------------------------------------------------------------- Regeln ohne Home Assistant


def test_kennung_titel_und_eintraege_pruefen():
    assert CL.kennung_sauber(" 2026-12-28 Tarif-Check & Größe ") == "2026-12-28-tarif-check-groesse"
    assert CL.kennung_sauber("///") == ""
    assert CL.titel_sauber("  Tarif-Check\n und  Archiv ") == "Tarif-Check und Archiv"
    roh = [{"role": "user", "content": "Hallo\r\n\r\nzweite Zeile   "}, {"rolle": "Assistant", "text": "Hi!"},
           {"rolle": "system", "text": "Anfang nur als Zusammenfassung"}, {"rolle": "katze", "text": "Miau"},
           {"rolle": "nutzer", "text": "   "}, "kaputt"]
    eintraege, hinweise = CL.eintraege_sauber(json.dumps(roh), JETZT)
    assert [(x["rolle"], x["text"]) for x in eintraege] == [
        ("nutzer", "Hallo\n\nzweite Zeile"), ("claude", "Hi!"), ("hinweis", "Anfang nur als Zusammenfassung")]
    assert eintraege[0]["zeit"] == "2026-12-28T15:50:00+01:00"
    assert len(hinweise) == 3
    nur, _ = CL.eintraege_sauber([e("nutzer", "x", "2026-12-28 13:22")], JETZT)
    assert nur[0]["zeit"] == "2026-12-28T13:22:00+01:00"  # ohne Zone: die von jetzt
    assert CL.eintraege_sauber("kein json", JETZT)[0] == []
    lang, _ = CL.eintraege_sauber([e("claude", "x" * (CL.MAX_TEXT + 5))], JETZT)
    assert lang[0]["text"].endswith(CL.GEKUERZT)


def test_zusammenfuehren_ohne_doppelte():
    alt = [e("nutzer", "Wie hoch ist mein Abschlag?"), e("claude", "Er liegt bei 85 € im Monat.")]
    # derselbe Aufruf noch einmal (Zeitüberschreitung) – nichts kommt dazu
    assert CL.zusammenfuehren(alt, list(alt)) == (alt, 0)
    # Überlappung: Antwort von eben noch einmal mitgeschickt, dazu die neue Nachricht
    neu = [e("claude", "Er liegt bei  85 € im Monat. "), e("nutzer", "Ja"), e("claude", "Gut.")]
    liste, n = CL.zusammenfuehren(alt, neu)
    assert n == 2 and [x["text"] for x in liste][-2:] == ["Ja", "Gut."]
    # kurze Wiederholung wie „Ja“ mit anderer Antwort ist kein Doppel
    liste2, n2 = CL.zusammenfuehren(liste, [e("nutzer", "Ja"), e("claude", "Dann erledige ich das.")])
    assert n2 == 2 and len(liste2) == 6
    # ein längerer Block, der weiter oben schon steht, kommt nicht noch einmal
    block = [e("nutzer", "Bitte erkläre den Rechenweg " * 10), e("claude", "Gern: " + "Schritt " * 30)]
    mit = [*block, e("nutzer", "Danke"), e("claude", "Bitte.")]
    assert CL.zusammenfuehren(mit, block) == (mit, 0)
    assert CL.zusammenfuehren([], block) == (block, 2)


def test_dateiname_pfad_markdown_und_anzeige():
    chat = {"kennung": "k", "titel": "Strom: Tarif/Check & „Archiv“?", "angelegt": "2026-12-28T13:22:05+01:00",
            "eintraege": [e("hinweis", "Anfang nur als Zusammenfassung", "2026-12-28T13:22:00+01:00"),
                          e("nutzer", "Was kostet **Strom**?", "2026-12-28T13:22:00+01:00"),
                          e("claude", "Etwa 30 ct.\n\n- Grundpreis\n- Arbeitspreis", "2026-12-28T13:25:00+01:00")]}
    assert CL.dateiname(chat) == "2026-12-28 13-22 Strom - Tarif-Check und Archiv.md"
    assert CL.drive_pfad("/Gemeinsame Dateien/98 Archiv/Claude Chat-Archiv/", chat) == \
        "/Gemeinsame Dateien/98 Archiv/Claude Chat-Archiv/2026/12 Dezember/2026-12-28 13-22 Strom - Tarif-Check und Archiv.md"
    md = CL.markdown(chat, JETZT)
    assert md.startswith("# Strom: Tarif/Check & „Archiv“?\n")
    assert "28.12.2026, 13:22 Uhr bis 28.12.2026, 13:25 Uhr · 3 Einträge" in md
    assert "**Du** · 28.12.2026, 13:22 Uhr\n\nWas kostet **Strom**?" in md
    assert "**Claude** · 28.12.2026, 13:25 Uhr\n\nEtwa 30 ct.\n\n- Grundpreis" in md
    assert "> **Hinweis:** Anfang nur als Zusammenfassung" in md
    u = CL.uebersicht(chat)
    assert (u["anzahl"], u["nutzer"], u["claude"], u["vorschau"]) == (3, 1, 1, "Was kostet **Strom**?")
    assert CL.ordner_sauber(" /Gemeinsame Dateien//98 Archiv/ ") == "/Gemeinsame Dateien/98 Archiv"
    assert CL.ordner_sauber("relativ/pfad") == "" and CL.ordner_sauber("/a/../b") == ""
    assert CL.ordner_anzeige("/home/Drive/Claude Chat-Archiv") == "Meine Dateien/Claude Chat-Archiv"
    assert CL.ordner_anzeige("/Gemeinsame Dateien/98 Archiv") == "Gemeinsame Dateien/98 Archiv"
    ohne = {"kennung": "x", "titel": "", "eintraege": []}
    assert CL.drive_pfad("/o", ohne) == "/o/ohne Datum/Chat.md"


def test_suche_alle_woerter_ohne_akzente():
    chats = {
        "a": {"titel": "Wärmepumpe", "eintraege": [e("nutzer", "Wie oft läuft der Heizstab in Musterstadt?"),
                                                    e("claude", "Der HEIZSTAB läuft nur bei Frost.")]},
        "b": {"titel": "Pool", "eintraege": [e("nutzer", "Poolpumpe im Sommer")]},
    }
    texte = {k: (c, CL.normen(c)) for k, c in chats.items()}
    t = CL.suchen(texte, "heizstab LAUFT")
    assert list(t) == ["a"] and t["a"]["anzahl"] == 4
    assert [s["nr"] for s in t["a"]["stellen"]] == [0, 1]
    assert "Heizstab" in t["a"]["stellen"][0]["ausschnitt"]
    assert CL.suchen(texte, "waermepumpe") == {}  # „ae“ ist kein „ä“
    assert list(CL.suchen(texte, "wärme")) == ["a"] and CL.suchen(texte, "wärme")["a"]["titel"]
    assert CL.suchen(texte, "   ") == {}
    assert len(CL.norm("Größe ÄÖÜ")) == len("Größe ÄÖÜ") and CL.norm("Größe") == "große"


# ---------------------------------------------------------------- Dienst, Drive, Karte


@pytest.mark.asyncio
async def test_chat_sichern_drive_titel_loeschen(hass, paperless, webdav):
    from custom_components import pebs_assistent as paket  # noqa: PLC0415

    kern = await einrichten(hass, paperless, webdav)
    erg = await dienst(hass, "chat_archiv", chat="2026-12-28 Tarif", titel="Tarif-Check",
                       eintraege=[e("nutzer", "Lohnt sich ein anderer Tarif?"), e("claude", "Ab November ja.")])
    assert erg["ok"] and erg["chat"] == "2026-12-28-tarif" and erg["neu"] == 2 and erg["gesamt"] == 2
    # Wiederholung nach einer Zeitüberschreitung: nichts doppelt
    erg = await dienst(hass, "chat_archiv", chat="2026-12-28-tarif",
                       eintraege=[e("nutzer", "Lohnt sich ein anderer Tarif?"), e("claude", "Ab November ja.")])
    assert erg["ok"] and erg["neu"] == 0 and "Nichts Neues" in erg["text"]
    erg = await dienst(hass, "chat_archiv", chat="2026-12-28-tarif",
                       eintraege=[e("claude", "Ab November ja."), e("nutzer", "Und dynamisch?"),
                                  e("claude", "Lohnt sich bei dir nicht.")])
    assert erg["neu"] == 2 and erg["schon_da"] == 1 and erg["gesamt"] == 4

    gespeichert = _json(hass.config.path("pebs_assistent", "chats", "2026-12-28-tarif.json"))
    assert [x["text"] for x in gespeichert["eintraege"]][-1] == "Lohnt sich bei dir nicht."

    # Drive: Standardordner unter der Ablage-Wurzel, Jahr und Monat
    await kern.chats.drive_schreiben()
    pfad = "/home/Drive/Claude Chat-Archiv/2026/12 Dezember/2026-12-07 12-00 Tarif-Check.md"
    assert pfad in webdav.dateien
    assert "Lohnt sich bei dir nicht." in webdav.dateien[pfad].decode("utf-8")
    eintrag = kern.chats.daten["chats"]["2026-12-28-tarif"]
    assert eintrag["drive"]["pfad"] == pfad and not eintrag["drive"]["fehler"]

    # Stand für Claude
    stand = await dienst(hass, "chat_archiv", aktion="stand", chat="2026-12-28-tarif")
    assert stand["gibt_es"] and stand["anzahl"] == 4 and stand["letzte"][-1]["rolle"] == "claude"
    assert (await dienst(hass, "chat_archiv", aktion="stand", chat="gibt-es-nicht"))["gibt_es"] is False

    # Titel ändern: neue Datei, alte weg
    assert (await dienst(hass, "chat_archiv", aktion="titel", chat="2026-12-28-tarif", titel="Stromtarif"))["ok"]
    await kern.chats.drive_schreiben()
    neu = "/home/Drive/Claude Chat-Archiv/2026/12 Dezember/2026-12-07 12-00 Stromtarif.md"
    assert neu in webdav.dateien and pfad not in webdav.dateien

    # Ordner einstellen (wie in Drive angezeigt oder als WebDAV-Pfad): Dateien ziehen um
    erg = await dienst(hass, "chat_archiv", aktion="ordner", ordner="/Gemeinsame Dateien/98 Archiv/Claude Chat-Archiv")
    assert erg["ok"] and erg["anzeige"] == "Gemeinsame Dateien/98 Archiv/Claude Chat-Archiv"
    await kern.chats.drive_schreiben()
    ziel = "/Gemeinsame Dateien/98 Archiv/Claude Chat-Archiv/2026/12 Dezember/2026-12-07 12-00 Stromtarif.md"
    assert ziel in webdav.dateien and neu not in webdav.dateien
    assert not (await dienst(hass, "chat_archiv", aktion="ordner", ordner="relativ"))["ok"]
    assert not (await dienst(hass, "chat_archiv", aktion="ordner", ordner="/home/Drive/HA Dokumentenimport/x"))["ok"]

    # Karte: Liste, Suche, ein Chat, Markdown – lesen dürfen ab 1.100.1 alle Benutzer, ändern nur Administratoren
    from test_kern import Verbindung  # noqa: PLC0415

    admin, kind = Verbindung("u-admin"), Verbindung("u-kind", admin=False)
    await paket.ws_chats(hass, admin, {"id": 1, "type": "pebs_assistent/chats", "suche": "dynamisch"})
    liste = admin.ergebnisse[-1]
    assert [c["titel"] for c in liste["chats"]] == ["Stromtarif"] and list(liste["treffer"]) == ["2026-12-28-tarif"]
    assert liste["ordner_anzeige"] == "Gemeinsame Dateien/98 Archiv/Claude Chat-Archiv" and not liste["standard"]
    await paket.ws_chat(hass, admin, {"id": 2, "type": "pebs_assistent/chat", "chat": "2026-12-28-tarif"})
    assert len(admin.ergebnisse[-1]["eintraege"]) == 4 and admin.ergebnisse[-1]["drive"]["pfad"] == ziel
    await paket.ws_chat(hass, admin, {"id": 3, "type": "pebs_assistent/chat", "chat": "2026-12-28-tarif",
                                      "markdown": True})
    assert admin.ergebnisse[-1]["markdown"].startswith("# Stromtarif")
    # Alle Benutzer lesen mit (Wunsch des Nutzers: im Home Assistant ist nur die Familie) – auch bei „Nur
    # Administratoren“, das für die Dokumente gilt
    assert kern.opt.get("nur_admins")
    await paket.ws_chats(hass, kind, {"id": 4, "type": "pebs_assistent/chats", "suche": "dynamisch"})
    assert not kind.fehler and list(kind.ergebnisse[-1]["treffer"]) == ["2026-12-28-tarif"]
    await paket.ws_chat(hass, kind, {"id": 5, "type": "pebs_assistent/chat", "chat": "2026-12-28-tarif"})
    assert not kind.fehler and len(kind.ergebnisse[-1]["eintraege"]) == 4
    kind.subscriptions, meldungen = {}, []
    kind.send_message = meldungen.append
    paket.ws_chats_abonnieren(hass, kind, {"id": 6, "type": "pebs_assistent/chats_abonnieren"})
    assert 6 in kind.subscriptions and not kind.fehler
    assert (await dienst(hass, "chat_archiv", chat="2026-12-28-tarif", eintraege=[e("nutzer", "Noch eine Frage")]))["ok"]
    assert {"id": 6, "event": {"chat": "2026-12-28-tarif"}} in meldungen
    # … aber ändern nur Administratoren
    for daten in ({"chat": "x", "eintraege": [e("nutzer", "Hallo")]}, {"aktion": "titel", "chat": "2026-12-28-tarif",
                  "titel": "Neu"}, {"aktion": "loeschen", "chat": "2026-12-28-tarif"}, {"aktion": "ordner", "ordner": "/x"},
                  {"aktion": "drive"}):
        with pytest.raises(ha_attrappe.Unauthorized):
            await dienst(hass, "chat_archiv", user_id="kind", **daten)
    assert kern.chats.daten["chats"]["2026-12-28-tarif"]["titel"] == "Stromtarif"

    # Löschen: Datei hier und in Drive weg
    erg = await dienst(hass, "chat_archiv", aktion="loeschen", chat="2026-12-28-tarif")
    assert erg["ok"] and "auch weg" in erg["text"]
    assert ziel not in webdav.dateien and "2026-12-28-tarif" not in kern.chats.daten["chats"]
    await paket.ws_chat(hass, admin, {"id": 5, "type": "pebs_assistent/chat", "chat": "2026-12-28-tarif"})
    assert admin.fehler
    await fertig(kern)


@pytest.mark.asyncio
async def test_drive_fehler_wird_nachgeholt_und_ordner_nie_ablage(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav, {"einsortieren": "automatisch"})
    webdav.kaputt = True
    assert (await dienst(hass, "chat_archiv", chat="pool", eintraege=[e("nutzer", "Pool befüllen?")]))["ok"]
    await kern.chats.drive_schreiben()
    d = kern.chats.daten["chats"]["pool"]["drive"]
    assert d["fehler"] and d["versuche"] == 1 and not d.get("pfad")
    webdav.kaputt = False
    await kern.chats._nachholen()  # noqa: SLF001 – alle 15 Minuten
    d = kern.chats.daten["chats"]["pool"]["drive"]
    assert not d["fehler"] and d["pfad"].startswith("/home/Drive/Claude Chat-Archiv/2026/12 Dezember/")
    # Der Ordner des Archivs steht nie in der Liste der Ablageorte für Dokumente
    ordner, _ = await kern._ordnerliste(webdav, "test", "/home/Drive")  # noqa: SLF001
    assert ordner and not any(o.startswith("Claude Chat-Archiv") for o in ordner)
    # gespeichert wird im eigenen Speicher (ohne Texte)
    await kern.chats.async_sichern()
    gespeichert = hass.speicher["pebs_assistent.chats"]
    assert "pool" in gespeichert["chats"] and "eintraege" not in gespeichert["chats"]["pool"]
    await fertig(kern)
