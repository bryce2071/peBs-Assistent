"""Konstanten von peBs Assistent."""

from __future__ import annotations

from typing import Any

DOMAIN = "pebs_assistent"
NAME = "peBs Assistent"
VERSION = "1.126.0"
REPO = "https://github.com/bryce2071/peBs-ha-assistent"

# Karte (wird von der Integration ausgeliefert und auf allen Dashboards geladen)
STATIC_URL = "/pebs_assistent_dateien"
KARTE_DATEI = "pebs-assistent-karte.js"
KARTE_URL = f"{STATIC_URL}/{KARTE_DATEI}?v={VERSION}"
ORDNUNG_KARTE_URL = f"{STATIC_URL}/pebs-paperless-ordnung-karte.js?v={VERSION}"  # ab 1.105.0
HOCHLADEN_URL = "/api/pebs_assistent/hochladen"
DRUCKEN_URL = "/api/pebs_assistent/drucken"
BILD_URL = "/api/pebs_assistent/bild"  # fremdes Bild für die gemeinsame Ansicht (ab 1.122.0)
DATEI_URL = "/api/pebs_assistent/datei"
VORSCHAU_URL = "/api/pebs_assistent/vorschau"
# ab 1.46.0: Dokument aus Paperless über seine Kennung (Einträge anderer Integrationen unter „Zu entscheiden“)
PAPERLESS_DATEI_URL = "/api/pebs_assistent/paperless"
BON_DATEI_S = 120  # so lange bleibt die Datei eines Bons für seine Zeilen im Speicher
BONZEILEN_MAX = 200
BONZEILE_URL = "/api/pebs_assistent/bonzeile"  # ab 1.101.0: eine Zeile eines Kassenzettels als Bild
WS_DATEN = f"{DOMAIN}/daten"
WS_ABO = f"{DOMAIN}/abonnieren"
WS_ORT = f"{DOMAIN}/ort"  # wo steht die Karte des Assistenten? (Sprung aus anderen peBs-Karten)
WS_FRAGEN = f"{DOMAIN}/fragen"  # andere peBs-Karten: ihre Fragen an Claude mit den Antworten
WS_MAILS = f"{DOMAIN}/mails"  # Reiter E-Mails: Liste mit Filter, Suche und Seiten
WS_MAIL_TEXT = f"{DOMAIN}/mail_text"  # ganzer Text einer Mail
WS_AEHNLICHE = f"{DOMAIN}/aehnliche"  # ähnliche Mails (gleicher Absender, gleicher Betreff) – Liste vor der Aktion
WS_MAILS_GMAIL = f"{DOMAIN}/mails_gmail"  # ab 1.75.0: Suchwörter im ganzen Gmail-Konto (Sammelaktionen der Suche)
WS_ANWEISUNG = f"{DOMAIN}/anweisung"  # Einstellungen: kurzer Text für die Claude-Aufgaben, Arbeitsanweisung
WS_ANZEIGE = f"{DOMAIN}/anzeige"  # je Benutzer: Standardansicht von „Zu tun“, bis wann die Liste angesehen ist
WS_GIROCODE = f"{DOMAIN}/girocode"  # ab 1.98.0: GiroCode für eine offene Überweisung (nur Antwort, speichert nichts)
WS_CHATS = f"{DOMAIN}/chats"  # ab 1.100.0: Claude Chat-Archiv – Liste der Chats, Volltextsuche (nur Administratoren)
WS_CHAT = f"{DOMAIN}/chat"  # ab 1.100.0: ein Chat im Wortlaut, auf Wunsch als Markdown
WS_CHATS_ABO = f"{DOMAIN}/chats_abonnieren"  # ab 1.100.0: Meldung nach jeder Änderung im Chat-Archiv
ZU_TUN_ANSICHTEN = ("frist", "eingang")  # „Zu tun“: nach Frist (Standard) oder neueste zuerst
KARTE_TYP = "custom:pebs-assistent-karte"
ORT_ASSISTENT = "assistent"  # Schlüssel der eigenen Karte unter den gefundenen Orten
SIGNAL_NEU = f"{DOMAIN}_neu"
SIGNAL_CHATS = f"{DOMAIN}_chats"  # ab 1.100.0: Chat-Archiv geändert (Kennung des Chats)

# Speicher
SPEICHER_VERSION = 1
SPEICHER_SCHLUESSEL = f"{DOMAIN}.daten"
ORDNER = "pebs_assistent"  # im Konfigurationsordner: Eingang (bis Drive und Paperless sie haben), sofort.json
SOFORT_DATEI = "sofort.json"  # API-Token und Adresse der geplanten Aufgabe, Rechte 600
PASSWORT_DATEI = "pdf_passwoerter.json"  # ab 1.57.0: Passwörter für PDFs mit Passwort, Rechte 600
MAX_PASSWOERTER = 20  # so viele Passwörter lassen sich hinterlegen
ENTSPERREN_VERSUCHE = 3  # so oft wird versucht, die alte Fassung mit Passwort wegzuräumen
MAX_DATEI_BYTES = 15 * 1024 * 1024  # Home Assistant nimmt höchstens 16 MB je Anfrage an
MAX_STAPEL_TEILE = 40  # Seiten, die zu einem Dokument zusammengefügt werden
STAPEL_WARTEN_S = 30 * 60  # unvollständige Stapel nach 30 Minuten verwerfen
AUFBEWAHREN_TAGE = 400  # erledigte Dokumente danach aus der Liste nehmen (bleiben in Paperless und Drive)

# Einstellungen (Optionen des Eintrags)
CONF_PAPERLESS = "paperless_eintrag"
CONF_WEBDAV = "webdav_eintrag"
CONF_IMPORT_ORDNER = "import_ordner"
CONF_ABLAGE_WURZEL = "ablage_wurzel"
CONF_EINSORTIEREN = "einsortieren"
CONF_UMBENENNEN = "umbenennen"
CONF_IMPORT_TAG = "import_tag"
CONF_ERLEDIGEN_TAG = "erledigen_tag"
CONF_BEZAHLT_TAG = "bezahlt_tag"  # Tag in Paperless an Rechnungen, deren Zahlung gefunden wurde
CONF_NUR_ADMINS = "nur_admins"
CONF_PLAN = "plan"
CONF_BEOBACHTEN = "ordner_beobachten"  # Dateien, die direkt in den Import-Ordner gelegt werden, importieren
CONF_POSTFACH = "postfach"  # E-Mail-Postfach: "imap:<entry_id>" (Zugang einer IMAP-Integration) oder "" (aus)
CONF_MAIL_CLAUDE = "mail_claude"  # neue Mails auswerten: sofort | 1 | 3 (höchstens alle n Stunden) | lauf
CONF_MAIL_UEBERNEHMEN = "mail_uebernehmen"  # Anhänge, die Claude vorschlägt: vorschlag (per Knopf) | automatisch
CONF_MAIL_AUFBEWAHREN = "mail_aufbewahren"  # Tage, die Mails in der Liste bleiben (ohne offene Aufgaben)
# Dokumente übernehmen, die ohne den Assistenten in Paperless ankommen (Scan-App, Mail-Regel von Paperless …)
CONF_PAPERLESS_EINGANG = "paperless_eingang"
# E-Rezepte, die in der Home-Assistant-App über „Teilen“ an Home Assistant gehen, in die Rezeptliste übernehmen
CONF_REZEPTE_TEILEN = "rezepte_teilen"
# ab 1.49.0: PDF ohne Textebene (Scan ohne Texterkennung) – die Datei in Drive durch die Fassung aus Paperless ersetzen
CONF_ALTE_ABSCHLIESSEN = "alte_abschliessen"  # ab 1.94.0: alte Dokumente ohne Aufgabe selbst abschließen
CONF_TEXTEBENE = "textebene"
# ab 1.60.0: Termine im Kalender – Claude darf bei Rückfragen in die Google-Kalender sehen und Termine auf Wunsch
# verschieben (an/aus); Kalender, die Claude nicht sehen soll (Liste von Entitäten)
CONF_TERMINE = "termine"
CONF_TERMINE_AUS = "termine_aus"

EINSORTIEREN_AUS = "aus"
EINSORTIEREN_VORSCHLAG = "vorschlag"
EINSORTIEREN_AUTO = "automatisch"
EINSORTIEREN_ARTEN = (EINSORTIEREN_AUS, EINSORTIEREN_VORSCHLAG, EINSORTIEREN_AUTO)

KEIN = "keiner"
STANDARD = {
    CONF_PAPERLESS: "",
    CONF_WEBDAV: "",
    CONF_IMPORT_ORDNER: "/home/Drive/HA Dokumentenimport",
    CONF_ABLAGE_WURZEL: "/home/Drive",
    # Bis die neue Ordnerstruktur steht, bleibt alles im Import-Ordner (kein Blick in die übrigen Ordner).
    CONF_EINSORTIEREN: EINSORTIEREN_AUS,
    CONF_UMBENENNEN: True,
    CONF_IMPORT_TAG: "HA-Import",
    CONF_ERLEDIGEN_TAG: "Zu erledigen",
    CONF_BEZAHLT_TAG: "Bezahlt",
    CONF_NUR_ADMINS: True,
    CONF_PLAN: "06:33, 19:33",
    CONF_BEOBACHTEN: True,
    CONF_POSTFACH: "",
    CONF_MAIL_CLAUDE: "3",
    CONF_MAIL_UEBERNEHMEN: "vorschlag",
    CONF_MAIL_AUFBEWAHREN: 45,
    CONF_PAPERLESS_EINGANG: True,
    CONF_REZEPTE_TEILEN: True,
    CONF_ALTE_ABSCHLIESSEN: True,
    CONF_TEXTEBENE: True,
    CONF_TERMINE: True,
    CONF_TERMINE_AUS: [],
}
MAIL_CLAUDE_ARTEN = ("sofort", "1", "3", "lauf")
MAIL_UEBERNEHMEN_ARTEN = ("vorschlag", "automatisch")
MAIL_AUFBEWAHREN_TAGE = (14, 30, 45, 90, 180)

# Import-Ordner in Synology Drive beobachten (Dateien, die direkt dort hineingelegt werden)
BEOBACHTEN_S = 60  # so oft wird der Import-Ordner angesehen
RUHE_S = 5 * 60  # importiert wird erst, wenn sich im Ordner so lange nichts geändert hat (Zeit zum Nachlegen)
LEER_WARTEN_S = 3600  # leere Dateien (noch nicht fertig übertragen) so lange abwarten, dann überspringen
EIGENE_HALTEN_S = 15 * 60  # eigene Kopien gelten so lange als bekannt, auch wenn sie noch nicht zu sehen sind
MAX_DRIVE_BYTES = 50 * 1024 * 1024  # größere Dateien im Import-Ordner werden übersprungen
MAX_DRIVE_VERSUCHE_IMPORT = 3  # so oft wird eine Datei aus dem Ordner versucht, dann übersprungen
ORIGINALE = "_Originale"  # Unterordner im Import-Ordner für die Fotos eines zusammengefügten Unterordners
VERKLEINERN_VERSUCHE = 2  # Datei, die Paperless als Bild zu groß ist: so oft kleiner machen und neu senden
OFFICE_VERSUCHE = 2  # Office-Datei, die Paperless nicht in ein PDF umwandeln konnte: so oft noch einmal senden
OFFICE_PAUSE_S = 60  # davor so lange warten (LibreOffice in Gotenberg startet oft erst beim zweiten Mal)
DUPLIKATE = "_Duplikate"  # Unterordner im Import-Ordner für Dateien, deren Inhalt schon importiert ist (ab 1.83.0)
DUPLIKATE_V = 1  # Durchsicht des Import-Ordners nach schon importierten Dateien: höhere Zahl = einmal neu
MAX_UMZUG = 500  # Wechsel des Import-Ordners: höchstens so viele Einträge ziehen mit um, sonst bleibt alles liegen
MAX_UMZUG_VERSUCHE = 30  # so oft (jede Minute) wird der Umzug versucht, wenn Synology Drive nicht erreichbar ist
MAX_UMZUG_WEGE = 500  # so viele verschobene Einträge (alt → neu) bleiben zum Nachsehen gespeichert
DRIVE_VON = "Synology Drive"  # „hochgeladen von …“ bei Dateien aus dem Import-Ordner

# Paperless-Eingang: Dokumente, die ohne den Assistenten in Paperless ankommen (ohne den Import-Tag)
PAPERLESS_EINGANG_S = 120  # so oft wird Paperless nach neuen Dokumenten gefragt
PAPERLESS_EINGANG_ERSTE_TAGE = 3  # beim allerersten Start: Dokumente der letzten Tage übernehmen
PAPERLESS_EINGANG_FENSTER_TAGE = 7  # so weit zurück wird bei jedem Blick gesucht (Gesehenes wird übersprungen)
PAPERLESS_EINGANG_MAX_TAG = 20  # mehr übernimmt der Assistent nicht von selbst an einem Tag (z. B. Archiv-Import)
PAPERLESS_EINGANG_JE_BLICK = 5  # Dokumente je Blick (der Rest beim nächsten)
PAPERLESS_EINGANG_VERSUCHE = 3  # so oft wird ein Dokument versucht (Laden fehlgeschlagen), dann übersprungen
PAPERLESS_VON = "Paperless"  # „hochgeladen von …“ bei Dokumenten, die direkt in Paperless ankamen
# Altbestand (ab 1.56.0): einmal alles durchsehen, was schon vor dem Assistenten in Paperless lag – in Schüben
ALTBESTAND_VON = "Paperless (Altbestand)"  # „hochgeladen von …“
ALTBESTAND_SCHUB = 15  # so viele Dokumente je Schub (so viele schafft ein Claude-Lauf, Arbeitsanweisung)
ALTBESTAND_ABSTAND_S = 3.5 * 3600  # frühestens so lange nach dem letzten Schub der nächste (~100 am Tag)
ALTBESTAND_VERSUCHE = 3  # so oft wird ein Dokument versucht (Laden fehlgeschlagen), dann übersprungen
QUELLE_PAPERLESS = "paperless"

# Textebene nachholen (ab 1.49.0): Scan ohne Text in Drive durch die archivierte Fassung aus Paperless ersetzen
TEXTEBENE_VERSUCHE = 3  # so oft wird es nach einem Fehler (Paperless oder Drive nicht erreichbar) versucht
TEXTEBENE_WIEDERHOLEN_S = 15 * 60  # Abstand der Versuche (wächst mit jedem Versuch)

# E-Rezepte: Rezeptliste aus der Auswertung (Screenshot, Rezeptausdruck), aus dem Teilen-Menü der Home-Assistant-App
# und von Hand (Regeln und Ablaufdatum in rezept_logik.py)
TEILEN_EREIGNIS = "mobile_app.share"  # Home-Assistant-App: „Teilen“ → Home Assistant (Text bzw. Link, keine Dateien)
REZEPT_AUFBEWAHREN_TAGE = 120  # eingelöste und abgelaufene Rezepte bleiben so lange in der Liste
REZEPT_MAX = 300  # höchstens so viele Rezepte in der Liste
REZEPT_GETEILT_MAX = 10  # so viele zuletzt geteilte Inhalte bleiben zum Nachsehen (ohne Zugangscode)
# peBs Medikamente: eingelöste Rezepte in den Bestand buchen (Dienst pebs_medikamente.rezept, ab 1.40.0)
MEDIKAMENTE_DOMAIN = "pebs_medikamente"
MEDIKAMENTE_REZEPT = "rezept"
MEDIKAMENTE_PACKUNG = "packung"  # ab 1.76.0: Packungsfoto → Vorschlag unter „Zu entscheiden“
MEDIKAMENTE_LISTE = "liste"
PACKUNG_VERSUCHE = 5  # so oft versucht der Takt es, wenn peBs Medikamente gerade nicht erreichbar ist
# peBs Kostenaufstellung (ab 1.45.0): Gruppen für das Feld „kosten“ der Auswertung, Zuordnung je Dokument für die Karte
KOSTEN_DOMAIN = "pebs_kostenaufstellung"
KOSTEN_GRUPPEN = "gruppen"
# peBs Einkäufe (ab 1.51.0): Kategorien für das Feld „einkauf“ eines Kassenbons (Positionen für den Preisvergleich)
EINKAUF_DOMAIN = "pebs_einkaeufe"
# ab 1.105.0: in diesen Dokumenttypen sucht einkauf_nachholen nach älteren Belegen
EINKAUF_DOKUMENTTYPEN = ("Kassenzettel", "Kassenbon", "Quittung", "Beleg", "Tankquittung", "Tankbeleg")
EINKAUF_KATEGORIEN = "kategorien"
# peBs Laborwerte (ab 1.74.0): bekannte Werte für das Feld „labor“ eines Laborbefunds (Claude schreibt sie gleich)
LABOR_DOMAIN = "pebs_laborwerte"
LABOR_NAMEN = "namen"

# Weitergabe an andere peBs-Integrationen (Schlüssel → Integration, Dienst und Karte zum Finden im Dashboard)
WEITERGABE_PAUSE_S = 30  # kurz sammeln, damit mehrere Dokumente eine Integration nur einmal anstoßen
WEITERGABE_WIEDERHOLEN_S = 5 * 60  # nach einem Fehler (z. B. Integration startet noch) erneut versuchen
MAX_WEITERGABE_VERSUCHE = 3
ORTE_S = 10 * 60  # so lange gilt die gefundene Stelle der Karten in den Dashboards
ZIEL_KONTOAUSZUEGE = "kontoauszuege"
ZIEL_FAHRTENBUCH = "fahrtenbuch"
ZIEL_KRANKENKASSE = "krankenkasse"
ZIEL_VERSICHERUNGEN = "versicherungen"
ZIEL_STROM_WASSER = "strom_wasser"
STROM_WASSER_DOMAIN = "pebs_strom_wasser"
STROM_WASSER_ZAEHLER = "zaehlerstand_eintragen"  # Zählerstand vom Foto (ab 1.103.0)
ZIELE: dict[str, dict[str, str]] = {
    ZIEL_KONTOAUSZUEGE: {
        "name": "peBs Kontoauszüge", "kurz": "Kontoauszüge", "domain": "pebs_kontoauszuege",
        "dienst": "importieren", "karte": "custom:pebs-kontoauszuege-karte",
        "was": "Finanzguru-Export (Buchungen aller Konten, Excel-Datei)",
    },
    ZIEL_FAHRTENBUCH: {
        "name": "Fahrtenbuch", "kurz": "Fahrtenbuch", "domain": "fahrtenbuch", "dienst": "tankbelege_suchen",
        "karte": "custom:fahrtenbuch-karte",
        "was": "Tankbeleg bzw. Tankquittung (Benzin oder Diesel) – das Fahrtenbuch schlägt daraus eine Tankung vor",
    },
    ZIEL_KRANKENKASSE: {
        "name": "peBs Krankenkassenleistungen", "kurz": "Krankenkasse", "domain": "pebs_kk_leistungen",
        "dienst": "aktualisieren", "karte": "custom:pebs-kk-leistungen-karte",
        "was": "Leistungsauskunft oder Patientenquittung der Krankenkasse, Medikationsliste der ePA, Krankmeldung "
               "(AU), Schreiben der Krankenkasse zu Leistungen",
    },
    ZIEL_VERSICHERUNGEN: {
        "name": "peBs Versicherungen & Verträge", "kurz": "Versicherungen", "domain": "pebs_versicherungen",
        "dienst": "aktualisieren", "karte": "custom:pebs-versicherungen-karte",
        "was": "Versicherungsschein, Nachtrag, Beitragsrechnung oder Beitragsanpassung einer Versicherung, Spar-, "
               "Bauspar- oder Fondsvertrag, Depot- oder Jahresauszug, Freistellungsauftrag, Jahressteuerbescheinigung",
    },
    ZIEL_STROM_WASSER: {
        "name": "peBs Strom & Wasser", "kurz": "Strom & Wasser", "domain": "pebs_strom_wasser",
        "dienst": "aktualisieren", "karte": "custom:pebs-strom-wasser-karte",
        "was": "Strom-, Gas- oder Wasserrechnung, Abschlagsplan, Preisanpassung oder Lieferantenwechsel bei Strom, Gas "
               "oder Wasser, Ablesebeleg, Grundsteuerbescheid, Abfall- oder Rundfunkbeitrag, Testament, "
               "Vorsorgevollmacht, Patientenverfügung",
    },
}
ZIELE_AUSWERTUNG = (ZIEL_FAHRTENBUCH, ZIEL_KRANKENKASSE, ZIEL_VERSICHERUNGEN, ZIEL_STROM_WASSER)  # wählt Claude
# Kommt ein Upload aus einer dieser Karten (Feld „ziel“), bekommt die Integration das Dokument schon nach der
# Texterkennung – nicht erst nach der Auswertung (das Fahrtenbuch bekommt ohnehin jedes Dokument gleich angeboten).
ZIELE_SOFORT = (ZIEL_KRANKENKASSE, ZIEL_VERSICHERUNGEN, ZIEL_STROM_WASSER)

# Felder nur im Dialog – Adresse und Token landen in sofort.json, nie in den Optionen des Eintrags
FELD_ROUTINE = "routine"
FELD_TOKEN = "token"
FELD_TOKEN_ENTFERNEN = "token_entfernen"

# Routine-Schnittstelle von Claude (geplante Aufgabe sofort starten)
ROUTINE_BETA = "experimental-cc-routine-2026-04-01"
ANTHROPIC_VERSION = "2023-06-01"
ROUTINEN_SEITE = "https://claude.ai/code/routines"
SOFORT_PAUSE_S = 45  # sammeln, damit mehrere Dokumente kurz hintereinander nur einen Lauf starten
SOFORT_MAX_STUNDE = 8  # eigene Bremse (die Schnittstelle erlaubt mehr)
SOFORT_LAEUFT_S = 20 * 60  # so lange gilt ein gestarteter Lauf als „läuft noch“, wenn er sich nicht meldet
SCHLUESSEL_S = 300  # Einmalschlüssel für die Token-Eingabe in der Karte
SCHLUESSEL_BYTES = 512

# E-Mail-Postfach (IMAP, nur lesend – außer „In Gmail ablegen“, „Im Postfach löschen“ und „In den Spam-Ordner“, alles
# nur auf Knopfdruck in der Karte)
MAIL_SPEICHER = f"{DOMAIN}.mails"
MAIL_ORDNER = "mails"  # Texte der Mails: <config>/pebs_assistent/mails/<id>.txt

# Claude Chat-Archiv (ab 1.100.0): Wortlaut der Chats mit Claude, je Chat eine Datei, Kopie als Markdown in Drive
DIENST_CHAT_ARCHIV = "chat_archiv"  # Claude schreibt nach jeder Antwort Nachricht und Antwort hierher
CHAT_SPEICHER = f"{DOMAIN}.chats"  # Liste der Chats (ohne Texte) und der Ordner in Drive
CHAT_ORDNER = "chats"  # Wortlaut je Chat: <config>/pebs_assistent/chats/<kennung>.json
CHAT_DRIVE_NAME = "Claude Chat-Archiv"  # Ordner in Drive ohne Einstellung: <Ablage-Wurzel>/Claude Chat-Archiv
CHAT_DRIVE_PAUSE_S = 5  # nach einer Änderung kurz sammeln, dann die Datei in Drive schreiben
CHAT_NACHHOLEN_S = 15 * 60  # so oft wird nachgeholt, was in Drive fehlt oder veraltet ist
CHAT_DRIVE_VERSUCHE = 40  # danach nur noch auf Knopfdruck (etwa 10 Stunden lang alle 15 Minuten)
MAIL_ABRUF_S = 10 * 60  # so oft wird das Postfach angesehen (dazu bei jeder neuen Mail laut IMAP-Integration)
MAIL_ERSTER_ABRUF_TAGE = 3  # beim Einschalten: Mails der letzten Tage
MAIL_UEBERLAPPUNG_S = 2 * 86400  # gesucht wird ab dem letzten Abruf minus zwei Tage (verspätet zugestellte Mails)
MAIL_MAX_JE_ABRUF = 40  # neue Mails je Abruf (danach geht es gleich weiter)
MAIL_TEXT_MAX = 20000  # Zeichen je Mailtext
MAIL_JE_CLAUDE_ABRUF = 8  # Mails je Abruf der Claude-Aufgabe (offene_dokumente)
MAIL_JE_LAUF = 40  # so viele Mails nimmt ein Lauf höchstens (Arbeitsanweisung, Schritt 3a) – nur sie zählen als gestartet
MAIL_KOPF_V = 1  # Stand der Angaben aus dem Kopf (Echtheit, Abmelde-Wege); ältere Mails werden einmal nachgelesen
MAIL_NACHLESEN_JE_ABRUF = 25  # so viele ältere Mails werden je Abruf (alle 10 Minuten) nachgelesen
MAIL_ABMELDUNGEN_MAX = 500  # gemerkte Abmeldungen (Liste bzw. Absender), die ältesten fallen weg
MAIL_NACH_ABMELDUNG_TAGE = 7  # kommt danach noch Post von einer abgemeldeten Liste, steht das an der Mail
# Liegt jede Mail noch in Gmail (zu öffnen)? Geprüft bei jedem Abruf; wo eine fehlende ist (Papierkorb, Spam, gelöscht),
# sieht der Abruf alle 6 Stunden und bei jedem Abruf von Hand genauer nach – höchstens so oft je Abruf
MAIL_AEHNLICHE_MAX = 300  # „ähnliche Mails“: so viele je Aktion (Liste und nur in Gmail zusammen)
MAIL_AEHNLICHE_SUCHE = 600  # so viele Mails des Absenders sieht die Suche in Gmail höchstens an (neueste zuerst)
MAIL_GMAIL_NACHSEHEN_S = 6 * 3600
MAIL_GMAIL_MAX_SUCHEN = 150
MAIL_RUHE = ("22:00", "06:30")  # nachts keine Sofort-Starts für Mails (der Lauf um 06:33 übernimmt)
MAIL_SOFORT_PAUSE_S = 10 * 60  # „sofort“: so lange sammeln
MAIL_VOR_PLAN_S = 45 * 60  # so kurz vor einem geplanten Lauf startet kein eigener Lauf für Mails
MAX_SOFORT_JE_MAIL = 2  # Sofort-Starts je Mail, danach wartet sie auf den geplanten Lauf
MAIL_WERBUNG_TAGE = 14  # Werbung und Newsletter ohne Aufgaben fallen danach aus der Liste
MAIL_MAX = 3000  # höchstens so viele Mails in der Liste
MAIL_LABELS_S = 6 * 3600  # Gmail-Labels so lange zwischenspeichern
# Integrationen, die Mails direkt bekommen (statt eines Dokuments): Dienst bekommt {"mails": [{uid, datum, von,
# betreff, text}]} und antwortet {"ok", "mails": {uid: {"typ", "text"}}}. „frueher“: Dienste, die genommen werden,
# solange es den eigentlichen nicht gibt (in dieser Reihenfolge).
ZIEL_DEXCOM = "dexcom"
MAIL_ZIELE: dict[str, dict[str, Any]] = {
    ZIEL_DEXCOM: {
        # ab peBs Medikamente 1.1.0 dort (Dienst nur, solange der Dexcom-Teil läuft); vorher die eigene Integration
        # peBs Dexcom Sensorbestand
        "name": "Dexcom (peBs Medikamente)", "kurz": "Dexcom", "domain": "pebs_medikamente",
        "dienst": "dexcom_mails_uebernehmen", "frueher": (("dexcom_bestand", "mails_uebernehmen"),),
        "karte": "custom:dexcom-karte",
        "was": "Mails von Dexcom, dem Dexcom-Support und DHL-Mails zu Dexcom-Sendungen (Ankündigung, Versand, "
               "Lieferung, Reklamation, Folgerezept) – die Integration wertet sie selbst aus",
        # Text so, wie Dexcom ihn selbst gelesen hat (seine Erkennung ist darauf abgestimmt): mail_logik.text_einfach
        "textart": "einfach",
    },
}
ZIEL_DOKUMENT = "dokument"  # nur als Dokument ablegen (Paperless, Drive) – ohne bestimmte Integration

# Auswertung durch die geplante Claude-Aufgabe
TEXT_KOPF = 20000  # Zeichen vom Anfang des Dokuments
TEXT_ENDE = 3000  # und vom Ende, wenn es länger ist
MAX_JE_ABRUF = 3  # Dokumente je Abruf (die Antwort darf nicht zu groß werden)
ORDNERSTRUKTUR = "pebs_ordnerstruktur"  # peBs Ordnerstruktur: Dienst „ablageorte“ (weitere Bereiche, z. B. gemeinsam)
ABLAGEORTE_S = 300  # so lange gelten die Bereiche, die peBs Ordnerstruktur nennt
MAX_ORDNER = 600  # Ordner, die die Auswertung für die Ablage sieht
ORDNER_TIEFE = 4
CACHE_S = 600

# Paperless, WebDAV
PAPERLESS_DOMAIN = "paperless_ngx"
WEBDAV_DOMAIN = "webdav"
ZEITLIMIT_S = 90
# Paperless arbeitet die Dateien nacheinander ab – eine Datei in der Warteschlange ist kein Fehler.
PAPERLESS_WARTEN_S = 45 * 60  # so lange darf Paperless gar nichts zu einer Datei melden (nicht erreichbar, unbekannt)
PAPERLESS_LESEN_S = 2 * 3600  # so lange darf die Texterkennung einer Datei laufen (Paperless bricht meist selbst ab)
PAPERLESS_SCHLANGE_S = 12 * 3600  # so lange darf eine Datei in der Warteschlange von Paperless stehen
PAPERLESS_NACHFRAGEN_S = 15 * 60  # danach bei abgelaufenen Dateien noch einmal nachfragen (höchstens 2 Tage lang)
TAKT_S = 300  # alle 5 Minuten liegengebliebene Schritte fortsetzen

# Dienste (pebs_assistent.<name>)
DIENST_OFFENE = "offene_dokumente"
DIENST_AUSWERTUNG = "auswertung_speichern"
DIENST_LAUF = "lauf"
DIENST_AUFGABE = "aufgabe"
DIENST_NEU_AUSWERTEN = "neu_auswerten"
DIENST_ABLEGEN = "ablegen"
DIENST_ABSCHLIESSEN = "abschliessen"  # Karte: Dokument aus der Liste nehmen (bleibt unter „Abgeschlossen“) – oder zurück
DIENST_ORDNER = "ordner"  # Karte: vorhandene Ordner unter der Ablage (nur, wenn Einsortieren an ist)
DIENST_WIEDERHOLEN = "wiederholen"
DIENST_ENTFERNEN = "entfernen"
DIENST_ORDNER_IMPORTIEREN = "ordner_importieren"  # liegengebliebene Datei im Import-Ordner doch importieren
DIENST_EINSTELLUNGEN = "einstellungen"
DIENST_PRUEFEN = "verbindung_pruefen"
DIENST_SCHLUESSEL_VORBEREITEN = "schluessel_vorbereiten"
DIENST_SCHLUESSEL_SETZEN = "schluessel_setzen"
DIENST_SOFORT_TEST = "sofort_test"
DIENST_IMPORTIEREN = "datei_importieren"
DIENST_AUFTRAG = "auftrag"  # Karte: Rückfrage an Claude anlegen, abbrechen, Vorschlag übernehmen …
DIENST_OFFENE_AUFTRAEGE = "offene_auftraege"  # Claude-Aufgabe: fällige Rückfragen mit Dokument
DIENST_AUFTRAG_SPEICHERN = "auftrag_speichern"  # Claude-Aufgabe: Antwort speichern
DIENST_PAPERLESS_SUCHEN = "paperless_suchen"  # Claude-Aufgabe: in Paperless suchen (nur lesen)
DIENST_PAPERLESS_LISTE = "paperless_liste"  # Aufräumen: Dokumente ohne Korrespondent, Typ oder Tags (lesen)
DIENST_PAPERLESS_AENDERN = "paperless_aendern"  # Aufräumen: Korrespondent/Dokumenttyp setzen oder entfernen
DIENST_PAPERLESS_TITEL = "paperless_titel"  # Aufräumen: je Dokument einen eigenen (sprechenden) Titel setzen
DIENST_KONTOAUSZUG_SUCHEN = "kontoauszug_suchen"  # Claude-Aufgabe: Buchungen in peBs Kontoauszüge suchen
DIENST_ZAHLUNGEN_ABGLEICHEN = "zahlungen_abgleichen"  # alle Rechnungen mit peBs Kontoauszüge abgleichen
DIENST_ZAHLUNG = "zahlung"  # Karte: Zahlung bestätigen (zuordnen), Vorschlag ablehnen, Zuordnung lösen
DIENST_CLAUDE_STARTEN = "claude_starten"  # andere peBs-Integrationen: Aufgabe für ihre Rückfragen sofort starten
DIENST_CLAUDE_STATUS = "claude_status"  # andere peBs-Integrationen: Sofort-Start möglich, Plan, Lauf unterwegs
# peBs-Verbund (ab 1.69.0): Zentrale für Meldungen, Aufgaben und Fragen aller peBs-Integrationen (verbund.py,
# docs/verbund.md) – verbund_status von den Integrationen, zusammenhang für den Baustein „Verbund“ in allen Karten
DIENST_VERBUND_STATUS = "verbund_status"
DIENST_ZUSAMMENHANG = "zusammenhang"
DIENST_WEITERLEITEN = "weiterleiten"  # ab 1.85.0: Dokument von Hand an eine Integration geben
DIENST_VERTEILUNG = "verteilung"  # ab 1.85.0: wohin ein Dokument verarbeitet und weitergeleitet wurde (nur Antwort)
VERBUND_EREIGNIS = "pebs_verbund_geaendert"  # Integrationen nach jeder Änderung ihrer Einträge (herkunft)
VERBUND_HOLEN_S = 15 * 60  # Einträge aller Integrationen spätestens so oft neu holen
VERBUND_ORTE_S = 15 * 60  # Orte der Karten in den Dashboards (für Links) so lange merken
VERBUND_SUCHEN_S = 90  # Treffer einer Integration zu denselben Bezügen so lange merken
VERBUND_ZEITLIMIT_S = 20  # höchstens so lange auf eine Integration warten
VERBUND_LOG_MAX = 300  # gemerkte Stand-Wechsel (Karte, Einstellungen)
FAMILIENAUFGABEN_DOMAIN = "familienaufgaben"
DIENST_FRAGE = "frage"  # andere peBs-Karten: Frage an Claude zu einem ihrer Einträge (Buchung, Hinweis …)
DIENST_VERGLEICH = "vergleich"  # Vergleich vorher → nachher eines Dokuments von Hand setzen oder entfernen
DIENST_ANWEISUNG = "anweisung"  # Claude-Aufgabe (kurzer Text): Arbeitsanweisung dieser Version holen
DIENST_MAILS_ABRUFEN = "mails_abrufen"  # Postfach jetzt ansehen (Karte, peBs Dexcom „Mails holen“)
DIENST_MAIL = "mail"  # Karte: Mail zuordnen, als Dokument übernehmen, in Gmail ablegen, gesehen, ausblenden …
DIENST_POSTFACH_LESEN = "postfach_lesen"  # andere peBs-Integrationen: bestimmte Mails lesen (z. B. Dexcom neu)
DIENST_NAS_BERICHTE = "nas_berichte"  # Berichtsprofile des Speicher-Analysators der NAS lesen (Synology-Integration)
DIENST_PFADE = "pfade_umziehen"  # peBs Ordnerstruktur hat Dateien verschoben: gemerkte Pfade nachziehen
DIENST_NAS_BERICHT = "nas_bericht"  # Karte: Bericht der NAS schalten (Mail aus, aus, an, löschen)
DIENST_PAPERLESS_UEBERNEHMEN = "paperless_uebernehmen"  # Karte: übersprungenes Paperless-Dokument doch übernehmen
DIENST_REZEPT = "rezept"  # Karte: Rezept eintragen, ändern, als eingelöst markieren, wieder öffnen, entfernen
DIENST_KOSTEN_BELEGE = "kosten_belege"  # peBs Kostenaufstellung: Belege mit Betrag bzw. Zuordnung (ab 1.45.0)
DIENST_ABLESEN = "ablesen"  # Karte: was auf einem nicht lesbaren Dokument steht, von Hand (ab 1.103.0)
DIENST_PERSON = "person"  # Karte: für wen ein Dokument ist – von Hand wählen oder zurück auf automatisch (ab 1.47.0)
# ab 1.116.0: eigene Einträge unter „Zu entscheiden“ – „Für wen ist das Dokument?“ bei Gesundheits-Dokumenten ohne Person
DIENST_ASSISTENT_OFFEN = "assistent_offen"
DIENST_FRAGEN_PRUEFEN = "fragen_pruefen"  # ab 1.119.0: welche Fragen haben keine Belege?
DIENST_ASSISTENT_ENTSCHEIDEN = "assistent_entscheiden"
# ab 1.66.0: Steuerliste – Karte: Eintrag eines Dokuments bzw. einer Mail von Hand setzen, zurück auf automatisch oder
# die Liste lesen; Nachtragen: für viele Dokumente auf einmal (Claude im Chat, nie für die Claude-Aufgabe)
DIENST_STEUER = "steuer"
DIENST_STEUER_NACHTRAGEN = "steuer_nachtragen"
STEUER_TAG = "Steuer"  # Tag in Paperless für steuerrelevante Dokumente
STEUER_FELD = "Steuerjahr"  # benutzerdefiniertes Feld in Paperless (Ganzzahl) mit dem Steuerjahr
STEUER_JE_TAKT = 25  # so viele Dokumente gleicht der Takt höchstens mit Paperless ab (Tag und Feld)
STEUER_NACHTRAGEN_MAX = 300  # Einträge je Aufruf von steuer_nachtragen
DIENST_EINKAUF_BELEGE = "einkauf_belege"  # peBs Einkäufe: Kassenzettel mit Positionen (Feld „einkauf“, ab 1.51.0)
DIENST_BELEG_STAND = "beleg_stand"  # ab 1.106.0: peBs Einkäufe meldet je Beleg offen/abgeschlossen und die Tags dazu
BELEG_DOMAIN = "pebs_einkaeufe"
BELEG_DIENST = "beleg"  # das Belegformular gibt es dort ab 1.14.0 – erst damit warten Belege im Posteingang
BELEG_TAG_VERSUCHE = 5
BELEG_WARTEN_MIN = 45  # so lange gilt ein eben ausgewerteter Beleg ohne Meldung von peBs Einkäufe als offen
DIENST_EINKAUF_NACHHOLEN = "einkauf_nachholen"  # peBs Einkäufe: ältere Kassenzettel aus Paperless lesen lassen
DIENST_LABOR_BELEGE = "labor_belege"  # peBs Laborwerte: Laborbefunde mit Werten (Feld „labor“, ab 1.74.0)
DIENST_LABOR_NACHHOLEN = "labor_nachholen"  # peBs Laborwerte: Laborbefunde, die schon da sind, lesen lassen
DIENST_DOKUMENT_STAND = "dokument_stand"  # ab 1.101.0: Stand je Paperless-Kennung (Paperless-Ordnung), nur lesen
DIENST_BONZEILE = "bonzeile"  # ab 1.101.0: findet sich die Zeile auf dem Kassenzettel? (zum Nachsehen, ohne Bild)
DIENST_BELEG_SUCHEN = "beleg_suchen"  # ab 1.53.0: Beleg zu einer Zahlung in Paperless suchen (Karte, nur lesen)
# ab 1.54.0: ein Dokument überall löschen – Paperless (Papierkorb), Einträge im Assistenten samt der hier abgelegten
# Datei in Synology Drive, offene Aufträge „Werte lesen“; für Knöpfe anderer peBs-Karten, nie für die Claude-Aufgabe
DIENST_UEBERALL_LOESCHEN = "ueberall_loeschen"
DIENST_DUBLETTE = "dublette"  # ab 1.87.0: Karte – Dublette: Meldung gesehen, zurückholen, Frage mit ja/nein beantworten
DIENST_ALTBESTAND = "altbestand"  # ab 1.56.0: Altbestand in Paperless einmal durchsehen (Karte, Einstellungen)
# ab 1.57.0: PDFs mit Passwort – Passwort hinterlegen/entfernen (Karte, mit dem Einmalschlüssel wie der Token) und
# ein bestehendes Dokument entsperren und neu einlesen (Knopf an der Vorschau); beide nie für die Claude-Aufgabe
DIENST_PDF_PASSWORT = "pdf_passwort"
DIENST_ENTSPERREN = "entsperren"
# Paperless aufräumen lassen (ab 1.39.0): Knopf in peBs Paperless-Ordnung → Auftrag an Claude, die Integration trägt ein
DIENST_PAPERLESS_AUFTRAG = "paperless_auftrag"
DIENST_ORDNUNG_DATEN = "ordnung_daten"  # ab 1.105.0: Paperless-Ordnung (vorher in peBs Strom & Wasser)
DIENST_ORDNUNG_BEANTWORTEN = "ordnung_beantworten"
DIENST_PAPERLESS_PRUEFEN = "paperless_pruefen"
DIENST_PAPERLESS_AUFRAEUMEN = "paperless_aufraeumen"
DIENST_PAPERLESS_ZUSAMMENFUEHREN = "paperless_zusammenfuehren"
EREIGNIS_PAPERLESS = "pebs_assistent_paperless_geaendert"  # nach jeder Änderung in Paperless durch einen Auftrag
# (ab 1.54.0 auch nach „überall löschen“: was „loeschen“, paperless_id)
# Werte lesen lassen (ab 1.48.0): andere peBs-Integrationen geben Dokumente, deren Werte die Texterkennung nicht lesen
# konnte; Claude sieht die Seiten als Bilder (image.pebs_assistent_seite_N) und liest sie
DIENST_WERTE_LESEN = "werte_lesen"
EREIGNIS_WERTE = "pebs_assistent_werte_gelesen"  # nach jeder Antwort (herkunft, schluessel, auftrag, anzahl – ohne Werte)
LESEN_PLAETZE = 6  # Bild-Entitäten für Seiten (3 Seiten je Dokument, je zwei Hälften)
LESEN_TEXT_MAX = 6000  # Zeichen Texterkennung, die Claude zu den Bildern bekommt
LESEN_PLATZ_S = 75 * 60  # so lange bleibt ein Seitenbild höchstens liegen (Rückfragen gelten eine Stunde als in Arbeit)
DIENST_KORRIGIEREN = "korrigieren"  # ab 1.88.0: Verarbeitetes zurücknehmen, ändern oder an eine Integration geben
VERBUND_KORREKTUR = "verbund_korrektur"  # Dienst der Integrationen dafür (docs/verbund.md)
KORRIGIEREN_S = 90  # manche rechnen danach neu oder laden das Dokument aus Paperless
GERAETE_DOMAIN = "pebs_geraeteverwaltung"
GERAETE_ERKANNT = "geraete_erkannt"  # ab 1.88.0: Geräte aus Dokumenten (anlegen, verknüpfen oder fragen)
GERAETE_VERSUCHE = 20
NUR_ADMIN = (DIENST_IMPORTIEREN, DIENST_POSTFACH_LESEN, DIENST_NAS_BERICHTE, DIENST_NAS_BERICHT,
             DIENST_PAPERLESS_LISTE, DIENST_PAPERLESS_AENDERN, DIENST_PAPERLESS_TITEL,
             DIENST_PAPERLESS_AUFRAEUMEN, DIENST_PAPERLESS_ZUSAMMENFUEHREN,
             DIENST_PAPERLESS_AUFTRAG, DIENST_WERTE_LESEN, DIENST_EINKAUF_NACHHOLEN, DIENST_LABOR_NACHHOLEN,
             DIENST_BELEG_SUCHEN,
             DIENST_UEBERALL_LOESCHEN, DIENST_DUBLETTE, DIENST_ALTBESTAND, DIENST_PDF_PASSWORT, DIENST_ENTSPERREN,
             DIENST_KORRIGIEREN, DIENST_CHAT_ARCHIV,
             DIENST_STEUER_NACHTRAGEN)  # nur Administratoren
NUR_ANTWORT = (DIENST_OFFENE, DIENST_SCHLUESSEL_VORBEREITEN, DIENST_PRUEFEN, DIENST_OFFENE_AUFTRAEGE,
               DIENST_PAPERLESS_SUCHEN, DIENST_KONTOAUSZUG_SUCHEN, DIENST_CLAUDE_STATUS, DIENST_ORDNER,
               DIENST_POSTFACH_LESEN, DIENST_ANWEISUNG, DIENST_NAS_BERICHTE, DIENST_PAPERLESS_LISTE,
               DIENST_KOSTEN_BELEGE, DIENST_EINKAUF_BELEGE, DIENST_LABOR_BELEGE, DIENST_BELEG_SUCHEN,
               DIENST_ZUSAMMENHANG, DIENST_VERTEILUNG, DIENST_DOKUMENT_STAND, DIENST_BONZEILE,
               DIENST_ORDNUNG_DATEN, DIENST_ASSISTENT_OFFEN, DIENST_FRAGEN_PRUEFEN)
ALT_TAGE = 0  # so alt (Datum) muss es sein, um sich ohne Aufgabe selbst abzuschließen; 0 = jedes (bis 1.104: 90 Tage)
ALT_WARTEN_S = 30 * 60  # so lange nach der Auswertung: Zahlungsabgleich und Weitergabe sind dann durch
MAX_SAMMEL = 200  # Dokumente je „Alle einsortieren“
MAX_ABSCHLUSS = 5000  # Dokumente je „abschliessen“ – nur ein Zeitpunkt je Dokument (ab 1.65.0, vorher MAX_SAMMEL)

# peBs Kontoauszüge (eigene Integration): Buchungen suchen, Rechnung an eine Buchung hängen (Dienst belege, ab 1.11.0;
# vorher Notiz über den Dienst buchung), Meldung nach jedem Import
KONTOAUSZUEGE_DOMAIN = "pebs_kontoauszuege"
KONTOAUSZUEGE_EREIGNIS = "pebs_kontoauszuege_import"
ABGLEICH_PAUSE_S = 15  # nach einem Import oder einer Auswertung kurz sammeln, dann abgleichen
ABGLEICH_ALLE_S = 6 * 3600  # spätestens so oft abgleichen
ABGLEICH_START_S = 120  # nach dem Start (z. B. nach einem Update) einmal abgleichen
ABGLEICH_TEXTE = 60  # ab 1.79.0: so viele Rechnungstexte je Abgleich auf eine Zahlungsreferenz durchsehen
ABGLEICH_VORLAUF_TAGE = 120  # Buchungen so weit vor der ältesten Rechnung mitlesen (wiederkehrende Nummern erkennen)
# höchstens so weit zurück (bis 1.62: 3 Jahre). Ab 1.64.0 bestimmt die erste Buchung in peBs Kontoauszüge, ab wann
# gesucht wird; Rechnungen davor ohne gefundene Zahlung gelten als vermutlich erledigt (logik.vor_kontoauszuegen).
ABGLEICH_MAX_TAGE = 10 * 365
MAX_ABGELEHNT = 30  # verworfene Buchungen je Dokument

# Rückfragen an Claude (Aufträge je Dokument)
AUFTRAG_UHRZEITEN = {"mittag": "12:00", "abend": "18:00", "morgen": "07:00"}  # heute Mittag, heute Abend, morgen früh
AUFTRAG_STUNDEN = (1, 2, 3, 6, 12)  # Auswahl „in … Stunden“ in der Karte (der Dienst nimmt 1–48)
AUFTRAG_LAEUFT_S = 60 * 60  # so lange gilt eine abgeholte Rückfrage als in Arbeit; danach ist sie wieder fällig
MAX_AUFTRAG_VERSUCHE = 3  # so oft wird eine Rückfrage abgeholt, danach gilt sie als gescheitert
MAX_SOFORT_JE_AUFTRAG = 2  # Sofort-Starts je Rückfrage, danach wartet sie auf den nächsten geplanten Lauf
MAX_AUFTRAEGE_JE_DOKUMENT = 20
# Fragen an Claude aus anderen peBs-Karten (Knopf „Claude fragen“): je Eintrag eine Frage mit ihren Rückfragen
MAX_FRAGEN = 300  # gespeicherte Einträge; die ältesten ohne offene Rückfrage fallen zuerst weg
MAX_KONTEXT = 4000  # Zeichen vom Text des Eintrags, den Claude dazu bekommt
# Ab 1.68.0: Sagt der Nutzer in einer Rückfrage, dass die Sache für ihn erledigt ist, hakt Claude den Eintrag ab (Feld
# „erledigt“ in auftrag_speichern). Die Karte schickt dafür mit der Frage „erledigen“ (domain, ziel, was); der
# Assistent ruft dann nur diesen festen Dienst <domain>.eintrag_erledigt auf, nur in Domains mit „pebs_“ vorne.
ANTWORT_DIENST = "claude_antwort"  # ab 1.76.0: Antwort gleich an die fragende Integration (frage mit antwort_an)
ERLEDIGEN_DIENST = "eintrag_erledigt"
ERLEDIGEN_TIMEOUT_S = 90  # so lange darf die Integration dafür brauchen (die Antwort wartet darauf)
# Rückfragen anderer peBs-Integrationen (z. B. peBs Versicherungen & Verträge): dieselbe Claude-Aufgabe beantwortet sie
FREMD_HALTEN_S = 2 * 3600  # so lange wartet eine Start-Bitte höchstens (danach übernimmt der geplante Lauf)
PAPERLESS_SUCHE_MAX = 10  # Treffer je Suche
# „Beleg suchen“ (ab 1.53.0): Dokumente von so vielen Tagen vor bis nach der Zahlung (Bescheide kommen lange vorher)
BELEG_SUCHE_TAGE_VOR = 400
BELEG_SUCHE_TAGE_NACH = 60
BELEG_SUCHE_MAX = 4  # Treffer, die die Karte zeigt
BELEG_SUCHE_AB_EURO = 5.0  # kleinere Beträge stehen auf zu vielen Belegen – dann nur nach Nummern suchen
PAPERLESS_LISTE_MAX = 100  # Dokumente je Seite beim Aufräumen (paperless_liste)
PAPERLESS_TEXT_MAX = 2000  # Zeichen vom Textanfang je Dokument in paperless_liste
PAPERLESS_AENDERN_MAX = 100  # Dokumente je Aufruf von paperless_aendern
PAPERLESS_OHNE = ("korrespondent", "dokumenttyp", "tags")  # Filter „ohne …“ in paperless_liste

# Stand der Zahlungen merken und in Stücken vorrechnen (ab 1.103.1, kern.zahlung_status)
ZAHLUNG_MERK_MAX = 20000
VORRECHNEN_S = 0.02  # so lange höchstens am Stück
VORRECHNEN_AB = 100  # Einträge
