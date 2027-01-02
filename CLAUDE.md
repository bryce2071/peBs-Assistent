# Hinweise für Claude

**Erster Schritt bei jeder Änderung** (Regel des Nutzers vom 2.1.2027): die Prüfliste durchgehen – `docs/pruefliste.md` im Repo
peBs-ha-assistent. Sind alle festen Regeln in dieser Karte enthalten und richtig umgesetzt, und stimmen die Hilfetexte hinter dem
Fragezeichen noch? Was fehlt oder falsch ist, gleich mit ändern und ihm danach sagen. Schnellprüfung (zeigt nur Abweichungen):
`python werkzeuge/karten_pruefen.py <Repo-Ordner>` im Repo peBs-ha-assistent.

## Inhaltsverzeichnis: Thema → Datei

Zuerst hier nachsehen, dann unten im Abschnitt „Aufbau“ nach dem Suchwort suchen (`grep -n "<Suchwort>" CLAUDE.md`) und nur
die genannten Dateien öffnen. Pfade unter `custom_components/pebs_assistent/`; „Karte“ =
`frontend/pebs-assistent-karte.js`. Kommt ein neues Thema dazu, hier eine Zeile ergänzen.

| Thema | Suchwort | Dateien |
| --- | --- | --- |
| Import-Ordner beobachten (5 Minuten Ruhezeit, Unterordner = ein Dokument, eigene Kopien) | `Posteingang ab 1.3.0` | `posteingang.py`, `logik.py`, `quellen.py` |
| Import-Ordner (Umzug beim Wechsel, Ordner mit „_“), doppelte Dateien | `Import-Ordner:`, `Doppelte im Import-Ordner` | `posteingang.py`, `logik.py` |
| Dubletten (automatisch löschen, melden, fragen) | `Dubletten ab` | `dubletten_logik.py`, `dubletten.py`, `kern.py`, Karte |
| Doppel nebeneinander, Finger-Zoom, Drucken über IPP | `Nebeneinander ab 1.120.0` | `aufraeumen.py`, `drucken.py`, beide Karten, `tests/browser_doppel.py` |
| Dokument-Vorschau: laden, Zeitgrenze, „Neu laden“ (Baustein `PebsLaden`) | `ohne hängen zu bleiben` | Karte, `tests/browser_laden.py` |
| Prüfliste vor jeder Änderung (alle festen Regeln), Werkzeug dazu | `Erster Schritt bei jeder` | `docs/pruefliste.md`, `werkzeuge/karten_pruefen.py` |
| Gemeinsame Ansicht für alle peBs-Karten (ansehen, zoomen, drucken; `data-pebs-ansehen`) | `Gemeinsame Ansicht ab 1.122.0` | `frontend/pebs-ansehen.js`, `bild.py`, Karte (`window.pebsAssistent.ansehen`), `tests/browser_ansehen.py` |
| Word, Excel, Textdateien und Listen als Seiten; jedes Bild mit zwei Fingern öffnen | `Blätter und Bilder ab 1.124.0` | `frontend/pebs-blaetter.js`, `frontend/pebs-ansehen.js`, Karte (`__pebsAnsehen`, `liste`), `tests/browser_ansehen.py` |
| Dokumente direkt aus Paperless | `Paperless-Eingang ab` | `paperless_eingang.py`, `kern.py` |
| Altbestand aus Paperless | `Altbestand ab` | `altbestand.py` |
| Datei zu groß für Paperless, Office-Umwandlung | `Zu groß für Paperless ab` | `zu_gross.py`, `kern.py` |
| Texterkennung bei Scans | `Textebene ab` | `textebene.py`, `kern.py` |
| PDFs mit Passwort | `PDFs mit Passwort` | `pdf_schutz.py`, `entsperren.py` |
| Weitergabe an andere Integrationen (Finanzguru-Export, Feld `ziel`), Tankbelege | `Weitergabe:`, `Weitergabe ab 1.3.0`, `Fahrtenbuch nachsehen`, `Bestätigte Tankbelege` | `const.py`, `posteingang.py`, `logik.py` (`fahrtenbuch_aktion`, `ziele_pruefen`, `finanzguru_erkennen`) |
| Ablage in Drive (Ordnerauswahl, Dateiname, Rückgängig, Alle einsortieren), Abschließen, „nichts zu tun“ | `Zwei Ablagen`, `Pfade nachziehen`, `Ablage & Abschluss`, `Ab 1.18.0` | `kern.py`, `logik.py`, Karte |
| Alte Dokumente automatisch abschließen | `Alte selbst abschließen` | `kern.py`, `logik.py`, Karte |
| Überall löschen | `Überall löschen` | `kern.py` |
| „Zu tun“, Aufgaben, „Später“ | `Reiter „Zu tun“`, `Aufgaben-Zustände`, `„Später“ ab`, `„Zu tun“ ab` | `logik.py`, `kern.py`, `todo.py`, Karte |
| „Zu entscheiden“ | `„Zu entscheiden“ ab`, ``Feld `tabelle` ``, `Datei überall` | Karte |
| Fragen an Claude, Antworten, Abhaken | `Fragen aus anderen`, `Antworten und Abhaken` | `kern.py`, `logik.py`, Karte |
| Ungelesene Antworten von Claude (grüner Marker, Kopfzeile, Filter „Neue Antworten“) | `Neue Antworten ab 1.5.0` | Karte |
| Fragen an Claude als orange Zahl (Menü, Tab, Reiter, Eintrag; Baustein „Weitergeben“) | `Claude-Fragen zählen ab`, `Ab 1.97.0 (dieselbe Regel` | `logik.py`, `kern.py`, `sensor.py`, Karte |
| Anweisung für die Claude-Aufgabe | `Anweisung für die Claude-Aufgabe`, `Start-Bitten` | `anweisung/`, `kern.py` |
| Geburtsdaten, Altersgrenzen | `Haushalt und Ausnahmen` | `kern.py`, `logik.py`, Karte |
| Person eines Dokuments („Für“) | `Person eines Dokuments` | `logik.py`, `kern.py`, Karte |
| „Was steht drauf?“ (nicht lesbares Dokument selbst ablesen, Zählerstand) | `Ablesen ab` | `logik.py`, `kern.py`, Karte |
| Bereiche im Reiter Zahlungen einzeln mitzählen (Menü-Zahlen) | `Ab 1.99.0 (Menü-Zahlen` | `kern.py`, `sensor.py`, Karte, `www/peBs-menue-zahlen` |
| Zahlungen und Abgleich | `Zahlungsabgleich`, `Zahlungsreferenz ab`, `Nochmals suchen`, `Ohne Buchung ab`, `Bar bezahlt`, `Reiter Zahlungen` | `logik.py`, `kern.py`, Karte |
| Rechnungen älter als die Kontoauszüge („vermutlich erledigt“, Zahlungsaufgaben selbst abschließen) | `älter als die Kontoauszüge`, `_vermutlich_abhaken` | `logik.py`, `kern.py`, Karte |
| Knöpfe „Als bezahlt markieren“ (Beschriftung, Wunsch des Nutzers) | `Beschriftung „Als bezahlt markieren“` | Karte, `kern.py` |
| GiroCode (QR-Code zum Überweisen), IBAN lesen und prüfen | `GiroCode ab` | `girocode.py`, `kern.py`, `__init__.py`, Karte |
| Doppelte Rechnungen | `Doppelte Rechnungen` | `logik.py`, `kern.py`, Karte |
| Beleg suchen | ``Dienst `beleg_suchen` `` | `kern.py`, `logik.py`, Karte |
| Beträge vorher → nachher | `Vorher → nachher` | `logik.py` |
| E-Mails: Abruf, Spam, Abmelden, Gmail, wann Claude für Mails startet | `E-Mail-Postfach`, `Sofort-Start für Mails`, `Mails ab`, `Gmail-Stand` | `mails.py`, `mail_logik.py`, `postfach.py` |
| E-Mails: Abstellen, NAS-Berichte | `Abstellen ab` | `mail_logik.py`, `nas.py` |
| E-Mails: ähnliche, Auswahl, mehrere markieren | `Ähnliche Mails`, `Alle in dieser Auswahl`, `Mehrere Mails` | `mails.py`, `postfach.py`, Karte |
| E-Mails für Dexcom | `Integrationen mit eigener Mail-Auswertung` | `const.py`, `mails.py`, `mail_logik.py` |
| Mehrere Dokumente markieren | `Mehrere Dokumente` | `kern.py`, Karte |
| Paperless-Ordnung (Übersicht, von selbst aufräumen, Fragen, Karte) | `Paperless-Ordnung ab` | `ordnung_kern.py`, `ordnung_ablauf.py`, `ordnung.py`, `zusammenfuehren.py`, `hinweise.py`, `frontend/pebs-paperless-ordnung-karte.js` |
| Paperless aufräumen, von Hand zuordnen | `Paperless aufräumen`, `Von Hand zuordnen` | `aufraeumen.py`, `paperless_regeln.py`, `kern.py` |
| Kalender, Termine verschieben | `Termine im Kalender` | `termine.py`, `termin_logik.py` |
| Steuer | `Steuer ab` | `steuer_logik.py`, `kern.py`, Karte |
| E-Rezepte, Medikamente, Packungsfotos | `E-Rezepte ab`, `peBs Medikamente ab`, `Packungsfotos` | `rezept_logik.py`, `logik.py`, `kern.py` |
| Werte aus Bildern lesen | `Werte lesen ab` | `werte_lesen.py`, `seiten.py`, `image.py` |
| Kosten, Einkäufe, Laborwerte | `peBs Kostenaufstellung ab`, `peBs Einkäufe ab`, `peBs Laborwerte ab` | `logik.py`, `kern.py`, `werte_lesen.py`, Karte |
| Als Gerät übernehmen | `Als Gerät übernehmen` | Karte |
| Verbund aller peBs-Integrationen | `peBs-Verbund` | `verbund.py`, `verbund_logik.py`, `docs/verbund.md` im Hauptordner |
| Verarbeitetes korrigieren, Geräte aus Dokumenten | `Korrigieren ab`, `Geräte ab` | `verbund.py`, `verbund_logik.py`, `kern.py`, `logik.py`, Karte |
| „Verarbeitet und weitergeleitet an“ | `Verteilung ab` | `verbund.py`, `verbund_logik.py`, Karte |
| Sprung aus anderen Karten | `Zentrale Stelle` | Karte, `posteingang.py` |
| Sprung genau zum Eintrag und genau dorthin zurück | `Sprung direkt zum Eintrag` | `frontend/pebs-rueckweg.js`, Karte (`_sprungZeigen`, `_kontextEintragText`, `_verworfenHtml`) |
| Aussehen und Bedienung der Karte | `Überschriften ab`, `Position halten`, `Suchfelder behalten`, `Kein Knopf im Knopf` | Karte |
| Start, Sensoren | `nach_start.py`, `werte.py` | `nach_start.py`, `werte.py`, `sensor.py` |
| ✕ zum Leeren in Eingabe- und Suchfeldern (gemeinsamer Baustein) | `✕ zum Leeren` | Karte (`PebsLeeren`) |
| Claude Chat-Archiv (Wortlaut der Chats, Markdown in Drive, Karte im Dashboard „Sonstiges“), Chat nachträglich übernehmen | `Chat-Archiv ab`, `Chat nachträglich` | `chat_logik.py`, `chat_archiv.py`, `__init__.py`, Karte (`PebsChatArchivKarte`) |
| Belegformular für Kassenbelege (Formular in „Zu entscheiden“ und im Dokument, Tags in Paperless erst nach dem Abschließen) | `Belegformular ab 1.106.0` | Karte (`_belegHtml`, `_belegDokHtml`), `kern.py` (`_beleg_stand_dienst`, `_beleg_tags`, `_beleg_wartet`), `logik.py` (`beleg_stand_sauber`, `EINKAUF_ANLEITUNG`), `ordnung_ablauf.py` (`ohne_belege`), `tests/browser_beleg.py` |
| Volle Breite der Karte (Umschalter je Gerät), Teiler zwischen Beleg und Formular | `Volle Breite und Teiler ab 1.108.0` | Karte (`BREITE_SPEICHER`, `_belegGriffVerdrahten`, `_pdfsNeuZeichnen`), `tests/browser_beleg.py` |
| Nicht lesbare Zeile eines Kassenzettels als Bild, Stand je Paperless-Dokument für andere Karten | `Bonzeile ab 1.101.0` | `bonzeile.py`, `logik.py` (`dokument_stand`), `__init__.py` (`BonzeileAnsicht`), Karte (`_entZeileHtml`) |

## Versionsnummern und Releases

- Umbenannt am 28.12.2026: Das Repo hieß bis dahin `peBs-Assistent`. GitHub leitet alte Adressen weiter; der Marketplace
  behält in Home Assistant Ordner, Domain und Karten-Adresse unverändert – dort heißt also nichts neu.
- Jede Änderung an `custom_components/` bekommt eine neue Versionsnummer `x.y.z`: Fehlerbehebung → z, neue Funktion → y, große Umstellung → x.
- Die Nummer steht an diesen Stellen und muss überall gleich sein (der Test `tests/test_paket.py` prüft das):
  - `custom_components/pebs_assistent/manifest.json` („version“)
  - `custom_components/pebs_assistent/const.py` (`VERSION`)
  - `custom_components/pebs_assistent/frontend/pebs-assistent-karte.js` (`VERSION`)
  - `custom_components/pebs_assistent/frontend/pebs-paperless-ordnung-karte.js` (`VERSION`)
- Nach dem Push auf `main` legt die Action „Release“ (`.github/workflows/release.yml`) Tag und GitHub-Release mit dieser Nummer an (ohne „v“, z. B. `1.0.0`). Die Commit-Texte seit dem letzten Release werden zu den Release-Notes, die Home Assistant im Update-Dialog zeigt – deshalb als Betreff „x.y.z: Was ist neu“ und darunter kurz auf Deutsch, was sich ändert.
- Ohne neue Nummer gibt es kein Release, und der Marketplace in Home Assistant bietet kein Update an; die Action schlägt dann fehl. Tags und Releases nicht von Hand anlegen oder verschieben.
- In Home Assistant installieren: warten, bis GitHub das Release in der Liste zeigt (`gh api repos/bryce2071/peBs-ha-assistent/releases --jq '.[0].tag_name'`), dann im Marketplace `update_information` und `download` für dieses Repo, danach Home Assistant neu starten. Arbeiten gleichzeitig andere Sitzungen über dieselbe MCP-Verbindung mit Home Assistant, starten sie nach ihren Updates ebenfalls neu – vor Prüfungen im Supervisor-Log nachsehen („Restarting homeassistant“; im Log des ha_mcp-Add-ons zeigt `check_config` kurz davor, über welche Verbindung der Neustart kam). Den Neustart selbst nicht auslösen, sondern in die Neustart-Zentrale eintragen (`pebs_logs_auswertung.neustart`, Regeln in der CLAUDE.md von peBs-ha-logs-auswertung).
- Pushen andere Sitzungen gleichzeitig (am 09.12.2026 dreimal hintereinander): vor dem Push `git fetch`, auf `origin/main` neu aufsetzen und die eigene Nummer über das neueste Release hinaus erhöhen – eine Nummer, die nicht höher als das letzte Release ist, lehnt die Action ab. Antwortet die MCP-Verbindung zu Home Assistant mit „Bad Gateway“, startet Home Assistant meist gerade neu: ein bis zwei Minuten warten, mit `ha_get_hacs_info` nachsehen, was schon installiert ist, erst dann wiederholen.
- Startet die Action „Release“ nach dem Push nicht (am 07.12.2026 bei 1.5.0: Push angekommen, nach 7 Minuten noch kein
  Lauf), über ihren Auslöser `workflow_dispatch` starten: `gh workflow run release.yml -R bryce2071/peBs-ha-assistent --ref
  main` (die Prüfung ebenso mit `validate.yml`). Die Action legt Tag und Release dann wie sonst an – nichts von Hand taggen.
- Die Action „Prüfen“ läuft auch hassfest: In `translations/*.json` keine spitzen Klammern (z. B. `<Eintrag>`) – Platzhalter in Großbuchstaben schreiben (`EINTRAGS-ID`), sonst schlägt die Prüfung fehl (so in 1.22.1 behoben).

## Erklärungen in der Karte

- Jede neue oder geänderte Funktion auch in den zugeklappten Erklärungen der Karte beschreiben – „Wichtig zu wissen“ (`_hilfeAllgemein`), „So funktioniert's“ des betroffenen Reiters (`_hilfeTab`) und, wo eine Funktion einen eigenen Kasten hat, hinter dessen kleinem Fragezeichen (`_hilfeK(…)`, ab 1.113.0 – siehe „Fragezeichen und Zahnrad“) –, damit man sie später nachlesen kann.
- Seit 1.112.0 stehen „Wichtig zu wissen“ und „So funktioniert's“ nur noch hinter dem Fragezeichen über der Karte, die Einstellungen hinter dem Zahnrad (siehe „Fragezeichen und Zahnrad“ am Ende) – nicht wieder in einen Reiter bauen.
- Auf jeder beteiligten Seite: Nutzt eine Funktion eine andere peBs-Integration oder springt sie hierher (Hochladen, „Zu entscheiden“, Weitergeben), auch dort in deren Karte erklären.
- Baustein `_hilfe(key, titel, punkte, nachsatz)`: `<details class="pebs-hilfe" data-hilfe="…">`, leere Punkte fallen weg; Aufgeklapptes bleibt beim Neuzeichnen offen (`_hilfeOffen`). Eingebaut am 7.12.2026 (1.6.0).

## Datenschutz

- Das Repo ist öffentlich: keine echten Namen, Adressen, Beträge, Nummern oder Dokumenttexte in Code, Tests, Kommentaren oder Commits. Beispiele in den Tests sind frei erfunden („Stadtwerke Musterstadt“).
- Echte Dokumente nur in Home Assistant ansehen; Inhalte nicht in den Chat übernehmen.
- Claude Chat-Archiv (ab 1.100.0): Wortlaut nur in Home Assistant und im eingestellten Drive-Ordner – nie ins Repo,
  in Tests nur erfundene Chats. Der Ordner des Nutzers steht in Home Assistant (Dienst `chat_archiv` mit aktion ordner),
  nicht im Code.
- Wer was sieht beim Nutzer (seit 28.12.2026, in Home Assistant eingestellt, nicht im Code): Im Home Assistant sind nur er
  und seine Familie, und alle dürfen alles sehen – Option „Nur Administratoren“ (`nur_admins`) ist aus, das Dashboard
  „Persönlicher Assistent“ (mit den Tabs FRITZ!Box und Paperless-Ordnung) ist nicht mehr nur für Administratoren. Damit
  können alle die Karte nutzen und dort auch ändern (abhaken, einsortieren, Mails, Einstellungen – vom Nutzer auf Nachfrage
  ausdrücklich so bestätigt); Administratoren bleiben die Dienste in `NUR_ADMIN` (u. a. Überall löschen, PDF-Passwörter,
  Paperless ändern, Korrigieren, Chat-Archiv ändern – Chats löschen sollen Frau und Kinder ausdrücklich nicht) und die
  Paperless-Vorschau für Dokumente, die nicht im Assistenten liegen (`PaperlessAnsicht`, Karte `_entDokPfad`).
- Ordner in Synology Drive nur ansehen, wenn „Einsortieren“ eingeschaltet ist (sonst wartet der Nutzer auf seine neue Ordnerstruktur) – ausgenommen der Import-Ordner selbst mit seinen direkten Unterordnern, den der Posteingang jede Minute ansieht, und der Ordner von peBs Kontoauszüge, in den ein Finanzguru-Export gelegt wird. `verbindung_pruefen` listet keine Ordner auf.

## Aufbau

- Reine Logik ohne Home Assistant (testbar mit `python -m pytest tests`): `logik.py` (Auswertung prüfen, Namen und Pfade, Aufgaben, Notiz, Duplikate, Sofort-Start-Hilfen), `rezept_logik.py` (E-Rezepte: prüfen, Ablauf, zusammenführen, Teilen lesen, Zugangscode entfernen, `REZEPT_ANLEITUNG`), `pdf_bauen.py` (Fotos/PDFs zu einem PDF, Mailtext als PDF), `mail_logik.py` (Mails lesen, vorsortieren, Kennungen, Gmail-Labels, Auswertung einer Mail prüfen, `MAIL_ANLEITUNG`, Echtheit des Absenders und Abmelde-Wege lesen und bewerten), `postfach.py` (IMAP, blockierend – nur lesen außer `label_setzen` und `verschieben`, beides nur auf Knopfdruck in der Karte).
- Home-Assistant-Teil: `kern.py` (Ablauf je Dokument, Dienste, Sofort-Start, Anzeige), `posteingang.py` (Import-Ordner beobachten und nach einem Wechsel umziehen, Weitergabe an peBs Kontoauszüge, Fahrtenbuch, Krankenkasse, Versicherungen, Strom & Wasser), `quellen.py` (Paperless-ngx und WebDAV), `dateien.py` (Eingang, sofort.json), `__init__.py` (Dienste, Websocket, Hochladen, Ansehen, Vorschau), `config_flow.py`, `sensor.py`, `todo.py`, Karte in `frontend/`.
- Import-Ordner: Ordner mit „_“ vorne bleiben liegen (`logik.ignorieren(name, ordner=True)`) – peBs Ordnerstruktur legt Unsortierbares nach `00 Eingang/_Unsortiert/<Ordner>`, weil „00 Eingang“ der Import-Ordner ist; ändert sich eins davon, im anderen Repo mitziehen. Wechselt der Import-Ordner, zieht `posteingang._umzug_pruefen` den Inhalt um (Stand in `daten["import"]`: `bisher`, `umzug` mit allen Wegen alt → neu; ab 1.22.0, so am 10.12.2026 „HA Dokumentenimport“ → „00 Eingang“). peBs Kontoauszüge liest `import_ordner` und `ordner_beobachten` aus den Optionen dieses Eintrags und zeigt den Ordner als Ablage für neue Finanzguru-Exporte (ab Kontoauszüge 1.12.0, `hilfen.assistent_eingang`) – die beiden Optionen nicht umbenennen, sonst dort mitziehen.
- Posteingang ab 1.3.0 (Import-Ordner beobachten; Klasse `Posteingang` am Kern als `post`; Wunsch des Nutzers vom
  07.12.2026: Dateien auch direkt in den Import-Ordner in Drive legen, Import 5 Minuten nach der letzten Änderung, damit er
  nachlegen kann – die Wartezeit nur für so abgelegte Dateien, Uploads in der Karte gehen sofort; ein Unterordner = ein
  Dokument). `pruefen` läuft alle `BEOBACHTEN_S` (PROPFIND Tiefe 1, `quellen.WebDav.eintraege` mit Größe, Änderung und
  ETag). Je Kandidat eine `marke` (Datei: Größe:Änderung:ETag; Unterordner: seine Dateien zusammen); importiert wird erst,
  wenn sie sich `RUHE_S` lang nicht geändert hat. Erstes Ansehen, anderer Ordner oder Wiedereinschalten (Option
  `ordner_beobachten`, Dienst `einstellungen` Feld `beobachten`): Grundstand – was schon da ist, kommt nach
  `daten["beobachten"]["bekannt"]` und bleibt liegen (ein 24-Stunden-Fenster war verworfen: aus der Liste Entferntes wäre
  neu importiert worden). `logik.ignorieren` überspringt Verstecktes, Halbfertiges („.part“, „.crdownload“ …) und Ordner
  mit „_“. Unterordner (`_unterordner`): alles zuerst laden, Fotos und PDFs nach Namen (`logik.natuerlich`) mit
  `pdf_bauen.zusammenfuegen` zu einem PDF, andere Dateien als eigene Dokumente; die Teile wandern nach
  `_Originale/<Unterordner>` (`ORIGINALE`). Grenzen: `MAX_DRIVE_BYTES`, leere Dateien bis `LEER_WARTEN_S` abwarten,
  `MAX_DRIVE_VERSUCHE_IMPORT`; gleicher Inhalt (SHA-256, `_schon_da`) wird nicht noch einmal angelegt. Legt der Assistent
  selbst eine Datei in den Ordner (eigene Kopie, neue Fassung, Ablage zurück), ruft er vorher `post.eigene_datei(name)`:
  sie gilt `EIGENE_HALTEN_S` als bekannt. Karte: wartende Dateien `_wartendHtml`, Schalter `_beobachtenHtml`.
  Stolperstein (1.4.1): `time.monotonic()` zählt ab dem Hochfahren des Rechners und ist kurz nach einem Neustart klein –
  nie gegen einen Vorgabewert 0.0 vergleichen. `self._eigene.get(name, 0.0) >= frist` hielt in den ersten 15 Minuten nach
  einem Neustart jede neue Datei für eine eigene und überging sie (aufgefallen, weil die Tests in CI fehlschlugen).
  Richtig ist `_eigen_frisch` (nur Namen mit Zeitstempel); die Fixture `_frisch_gestartet` in
  `tests/test_posteingang.py` setzt `monotonic` auf 60 s und hält das fest.
- Zu groß für Paperless ab 1.93.0 (`zu_gross.py` – ohne HA, blockierend; Kern: `_anders_senden`, `_verkleinert_ersetzen`): Paperless
  rechnet Seiten mit 400 dpi in Bilder um, Pillow bricht bei mehr als 178.956.970 Pixeln ab („DecompressionBombError“).
  Anlass: Scan-PDF mit 3264 × 2448 Punkt (1 Pixel = 1 Punkt) → 246,6 Mio. Pixel bei nur 8 Megapixeln im Foto. Reagiert
  wird auf die Meldung (`meldung`): Seitenmaß per `scale_by` verkleinern (verlustfrei), übergroße Bilder herunterrechnen,
  neu senden (`VERKLEINERN_VERSUCHE`), danach die Datei in Drive ersetzen (SHA-256-Vergleich wie bei der Textebene).
  Stand `dok["verkleinert"]` (status offen|ersetzt|geaendert|fehler, art seite|bild, pixel, erlaubt, sha256…).
- Office-Dateien ab 1.93.0: „Error while converting document to PDF“ → bis `OFFICE_VERSUCHE` Mal nach `OFFICE_PAUSE_S` neu.
  Ursache war Gotenberg: „LibreOffice socket not available: context deadline exceeded“ (Startzeit-Grenze 20 s, NAS zu
  langsam); steht nur im Log des Containers, nicht in der Meldung von Paperless.
  Seit 27.12.2026 im Portainer-Stack „paperlessngx“ beim Dienst `gotenberg`: `--libreoffice-start-timeout=120s` und
  `--api-timeout=180s` (zurück: beide Zeilen unter `command` löschen, Stack aktualisieren).
- `_lokale_datei` ab 1.93.0: fehlt die Zwischenkopie, kommt die Datei aus Drive (vorher „bitte neu hochladen“).
- Doch importieren ab 1.93.0: Dienst `ordner_importieren` (`posteingang.doch_importieren`) nimmt Namen aus `bekannt` –
  die Datei gilt wieder als neu und kommt nach der Ruhezeit dran.
- Doppelte im Import-Ordner ab 1.83.0 (`posteingang._duplikat_weg`, `_duplikate_durchsehen`): gleicher Inhalt wie ein
  Dokument → `_Duplikate` (ab 1.87.0 bei neuen Dateien gelöscht, siehe „Dubletten ab“), nie die Datei, auf die ein `drive_pfad` zeigt, und nur, wenn das Dokument in
  Paperless oder Drive liegt. Einmalige Durchsicht je `DUPLIKATE_V`, Stand in `daten["beobachten"]["duplikate"]`
  (stand, zeit, verschoben, rest, rest_anzahl). Diagnose ohne Dateinamen.
- Dubletten ab 1.87.0 (Anlass: derselbe Scan kam noch einmal, der Text war gleich, und Claude legte trotzdem eine Aufgabe
  „Nur falls noch nicht geschehen“ an; Wunsch des Nutzers: sicher Doppeltes selbst löschen und nur melden, eine Aufgabe
  nur bei Unsicherheit). Regeln ohne HA in `dubletten_logik.py` (`vergleichen` → sicher | unsicher | "", `suchstellen`),
  Ablauf in `dubletten.py` (Klasse `Dubletten` am Kern als `dubletten`): `pruefen` am Anfang von `_paperless_fertig` (vor
  Status „wartet“ und jeder Weitergabe), Kandidaten über `Paperless.liste` mit `content__icontains`. Behalten wird immer
  die kleinere Paperless-Kennung, und nur nach `gibt_es`. Gleiche Datei (`duplikat`) nur, wenn sie vor dem Hochladen
  schon da war (`added`) oder an einem anderen Eintrag hängt – sonst ist es der eigene Upload nach einer
  Zeitüberschreitung. Nie: Altbestand, schon Ausgewertetes, `keine_dublette`, neue Fassung eines PDFs mit Passwort,
  Uploads mit `ziel_hinweis`, deren Original nicht in der Liste steht. `_weg` löscht (Paperless-Papierkorb, Drive, Eintrag),
  gibt Ziel und Mail-Aufgaben an das Original weiter und meldet in `daten["dubletten"]["liste"]`. Unsicher:
  `dok["dublette_frage"]` und eine Aufgabe mit `system: dublette` (`aufgabe_dazu`, auch nach `aufgaben_zusammenfuehren`).
  Claude: Feld `dublette_von` der Auswertung (Regel in `AUFGABEN_ANLEITUNG`) – gelöscht wird nur, was `vergleichen`
  bestätigt, sonst Frage. Dienst `dublette` (gesehen, zurueck, ja, nein; NUR_ADMIN, nicht in `aufgabe.md`). Import-Ordner
  (`_datei`) und Paperless-Eingang löschen gleiche Dateien ebenso. Karte: `_dublettenHtml` (Zu tun, Dokumente; zählt nie
  mit), `_dubletteFrageHtml`, `_dublettenEinstellungHtml`, Aktionen `dub-ok|zurueck|ja|nein|auf`. Ab 1.89.0 zeigt die Frage
  beide Dokumente (`.dub-paar`, Schlüssel `dubn:`/`duba:`, Wahl in `_dubAnsicht`), auch direkt unter der Zeile in „Zu tun“
  (`_dubletteInZeile`; Wunsch des Nutzers: entscheiden, ohne hin und her zu springen). Tests:
  `tests/test_dubletten.py`.
  Seit 27.12.2026 Regel für ALLE peBs-Integrationen (Wunsch des Nutzers): sicher doppelt → selbst löschen und nur melden,
  unsicher → fragen, beides direkt darunter zeigen. Steht im Abschnitt „Dubletten“ in der CLAUDE.md der übrigen
  Integrationen; dieser Teil hier ist das Vorbild.
  Ab 1.91.0 zeigt die Karte das für alle Integrationen (`docs/verbund.md`, Abschnitt „Dubletten“): Feld `meldungen` von
  `assistent_offen` (`_entMeldungenHtml`, `_entMeldungTun`, Aktion `ent-meldung`, Gruppe „meldung“; oben in „Zu tun“,
  zählt nicht) und Feld `paar` eines Eintrags (`_entPaarHtml`: beide direkt unter der Frage, der oberste offen, Wahl in
  `_dubAnsicht` mit Schlüssel `ent:…`).
  Ab 1.107.0 (Wunsch des Nutzers vom 29.12.2026: er muss JEDE Dublette selbst sehen, bevor er „OK“ sagt – nie von den
  ersten auf die übrigen schließen; nicht zurückdrehen): Die Meldungen zeigen die ersten `DUB_ZEIGEN`, „Alle N anzeigen“
  (`_dubMehrHtml`, Zustand `_dubAlle` mit „dub“ = eigene, „ent“ = andere Integrationen; Aktionen `dub-alle`,
  `entmeld-alle`) blendet den Rest darunter ein. Der Sammelknopf bestätigt nur Sichtbares: „Diese 5 OK“ (Kennungen mit
  Komma in `data-wert` bzw. Schlüssel mit Zeilenumbruch in `data-key`), „Alle N OK“ erst, wenn alle eingeblendet sind.
  Kein Verweis mehr auf „Einstellungen › Dubletten“. Erklärt in „Dubletten – so geht's“ und „Wichtig zu wissen“.
  Test: `test_dubletten_alle_einblendbar` (`tests/test_paket.py`).
- Paperless-Eingang ab 1.35.0 (`paperless_eingang.py`, Klasse `PaperlessEingang` am Kern als `pl_eingang`): alle
  `PAPERLESS_EINGANG_S` fragt er Paperless nach Dokumenten ohne den Import-Tag (`Paperless.neue_dokumente`, Filter
  `added__gt` und `tags__id__none`, Rückfall auf `added__date__gte`), seit `beginn` (erster Start: minus
  `PAPERLESS_EINGANG_ERSTE_TAGE`; Wiedereinschalten: jetzt) im Fenster der letzten `PAPERLESS_EINGANG_FENSTER_TAGE`.
  Übernehmen = Original laden und `kern._anlegen` mit `quelle` „paperless“, `paperless_id` und `aus_paperless`;
  `_schritt_paperless` lädt nichts hoch (kein Duplikat), die Auswertung trägt ab 1.36.0 wie bei eigenen Uploads in
  Paperless ein (`_paperless_eintragen`, `_tags_abgleichen`). Unter 1.35.0 als Duplikat geführte stellt
  `_direkte_umstellen` beim Laden um; schon ausgewertete trägt `_paperless_nachtragen` im Takt nach
  (`dok["paperless_nachtragen"]` = Versuche, höchstens 5). Stand
  in `daten["paperless_eingang"]` (`beginn`, `gesehen` Kennung → added, `versuche`, `uebernommen`, `uebersprungen`
  mit `art` tageslimit|doppelt|fehler). Mehr als `PAPERLESS_EINGANG_MAX_TAG` je 24 Stunden nicht von selbst; die Karte
  holt sie mit `paperless_uebernehmen`. Option `paperless_eingang` (Karte, Dienst `einstellungen`).
- Weitergabe: Die Ziele (Integration, Dienst, Kartentyp) stehen in `const.ZIELE`. Ändert eine dieser Integrationen ihren Dienst oder ihre Antwort (z. B. `fahrtenbuch.tankbelege_suchen` → `ergebnis[].aktion`, `pebs_kontoauszuege.importieren` → `importe`, `neu`), hier mitziehen.
- Weitergabe ab 1.3.0 (Grundlage; Wunsch des Nutzers vom 07.12.2026: alle Dateiimporte nur noch über den Assistenten,
  er erkennt selbst, worum es geht und wohin es gehört). Finanzguru-Export: `logik.finanzguru_erkennen` am Namen oder an
  den Spalten der xlsx-Datei (`_FINANZGURU_SPALTEN`); `post.kontoauszuege` legt ihn ohne Claude in den Ordner von peBs
  Kontoauszüge (Pfad aus deren Daten; Datei aus Drive verschieben, sonst hochladen) und ruft `importieren` mit
  `neu_lesen: False` – Text „Danke! Finanzguru-Export erkannt – …“, Status `weitergegeben`, nach Fehlern neu im Takt.
  Fahrtenbuch, Krankenkasse, Versicherungen, Strom & Wasser (`ZIELE_AUSWERTUNG`): Claude entscheidet mit dem Feld `ziel`
  der Auswertung (höchstens zwei, `logik.ziele_pruefen` mit Kurzformen; fehlt das Feld, rät `logik.ziele_raten` aus Art
  und Titel; Regel in `anweisung/arbeitsanweisung.md`, Punkt m). `nach_auswertung` stößt dann `aktualisieren` an – die
  Integrationen lesen das Dokument selbst aus Paperless –, gebündelt über `WEITERGABE_PAUSE_S`, nach Fehlern alle
  `WEITERGABE_WIEDERHOLEN_S` bis `MAX_WEITERGABE_VERSUCHE`. Tankbelege: nach der Paperless-Ablage `fahrtenbuch_anbieten`
  → `tankbelege_suchen` mit `tage: 3`; Paperless-Titel „Tankbeleg …“ heißen „Tankquittung …“ (`logik.paperless_titel`).
  Die Karte zeigt je Ziel einen Chip und „<Dashboard › Ansicht> öffnen“ (`orte_laden`, gilt `ORTE_S`). Seitdem dazu:
  unsichere Ziele erst fragen (`Verteilung ab`), `Fahrtenbuch nachsehen` (ab 1.57.1).
- Fahrtenbuch nachsehen ab 1.57.1 (`posteingang._fahrtenbuch_nachsehen`, `_fahrtenbuch_einzeln`,
  `fahrtenbuch_abgleichen`): Ein „ok“ des Fahrtenbuchs, das weder Auswertung (`ziele`) noch Upload (`ziel_hinweis`)
  bestätigen, wird nach der Auswertung neu erfragt (`nach_auswertung` plant das Fahrtenbuch); antwortet es „nein“
  (`kein Tankbeleg`, `schon geprüft`), fällt das „ok“ weg (Hinweise bleiben). Was nicht in den letzten 3 Tagen liegt,
  fragt `_fahrtenbuch_einzeln` mit `paperless_id` und `probelauf` ab (legt nichts an; unklare Antwort → nichts tun,
  kein neuer Versuch). `fahrtenbuch_abgleichen` (150 s nach dem Start) macht das einmal für alle solchen Dokumente,
  Stand `daten["weitergabe"]["fahrtenbuch_abgleich"]` (`FAHRTENBUCH_ABGLEICH_V`). Anlass: Fahrtenbuch bis 1.13.0 hielt
  Lohnabrechnungen (Faktor 1,000) und Kassenbons mit „kg x €/kg“ für Tankbelege.
- Bestätigte Tankbelege außerhalb der letzten 3 Tage ab 1.57.2: Liegt ein laut Auswertung/Upload bestätigter Tankbeleg
  nicht im Ergebnis von `{"tage": 3}` (Altbestand, spät ausgewertet), fragt `_fahrtenbuch_einzeln(…, probelauf=False)`
  genau ihn ab (`paperless_id`, ohne `probelauf`) – danach wie bisher (`schon geprüft`/`kein Tankbeleg` → erzwingen).
  Verlässt sich darauf, dass das Fahrtenbuch ab 1.13.2 Belege älter als 60 Tage nur anhängt und nicht vorschlägt
  (Antwort „älter als N Tage (TT.MM.JJJJ) – nicht als Tankung vorgeschlagen“ → `logik.fahrtenbuch_aktion` „hinweis“).
  `FAHRTENBUCH_ABGLEICH_V` 2: `fahrtenbuch_abgleichen` bietet zusätzlich bestätigte Tankbelege mit offener Aufgabe
  „Tankung im Fahrtenbuch eintragen“ (`_fahrtenbuch_offen`) einmal neu an.
- Start-Bitten anderer peBs-Integrationen: `claude_starten` und `claude_status` (in `kern.py`). „peBs Versicherungen &
  Verträge“ und „peBs Hausanalyse Live“ starten so die Aufgabe für ihre Rückfragen; vor dem Start fragt der Assistent
  dort `offene_auftraege` mit `nur_anzahl` ab. Ändern sich diese Dienste, ihre Felder oder ihre Antwort, in deren
  `auftraege.py` mitziehen. Die Schritte für deren Rückfragen (5 und 6) stehen in `anweisung/arbeitsanweisung.md`; die
  Teile pflegen die Integrationen in ihrer `docs/rueckfragen-vorlage.md`.
- Zentrale Stelle für andere peBs-Karten: `window.pebsAssistent.oeffnen` (in der Karte) springt mit `?pebs=…` zur
  Karte des Assistenten (Websocket `pebs_assistent/ort`, `posteingang.ort_assistent`); Upload-Felder `ziel`,
  `herkunft`, `herkunft_text`. „Zu entscheiden“ zeigt jede Integration mit `assistent_offen`/`assistent_entscheiden`
  (Fahrtenbuch: `assistent.py`); Aufbau der Antworten siehe README. Nutzer sind das Fahrtenbuch („+ Tanken“, Hinweise
  im Tab Tanken, „Beleg hochladen“), Krankenkassenleistungen („Hochladen“) und ab Versicherungen 1.24.0 dessen
  Befund „Bezahlt, aber kein Vertrag“ („Dokument hochladen“, Ziel `versicherungen`) sowie peBs FRITZ!Box-Infos ab
  1.1.0 (Knopf „… Rückrufe offen“: `oeffnen` mit `ansicht: "entscheiden"`, `ziel: "pebs_fritzbox"`, `gruppe:
  "rueckrufe"`; Knopf „Rückrufe im peBs Assistent eintragen“ liest `pebs_assistent/ort` und baut daraus den Link
  `<pfad>?pebs=entscheiden&pebs_ziel=pebs_fritzbox&pebs_gruppe=rueckrufe` für ihre Handy-Meldungen) – ändern sich
  `oeffnen`, `ort` oder diese Parameter, dort mitziehen.
  Gebaut ab 1.7.0 (7.12.2026; Wunsch des Nutzers: alle Hochladen-Möglichkeiten der anderen Karten springen hierher,
  Aufgaben danach hier, immer mit Link zurück; Entscheidungen zentral hier, in der Integration nur ein Hinweis mit
  gefiltertem Sprung). Mit `ziel` krankenkasse, versicherungen oder strom_wasser (`ZIELE_SOFORT`, am Dokument
  `ziel_hinweis`) gibt `posteingang.sofort_weitergeben` das Dokument nach Paperless gleich dorthin, ohne auf die
  Auswertung zu warten; `herkunft` prüft `logik.herkunft_pruefen` (nur Pfade dieser Home-Assistant-Seite, für
  „Zurück zu …“ auch im Dokument). Ab 1.8.0 zeigt „Zu entscheiden“ Einträge mit `art` „vorschlag“ bzw. „regel“
  (README). Bewusst ohne Sprung blieb das Foto vom Typenschild in peBs Hausanalyse (Gerätedaten, kein Dokument).
- Fragen aus anderen peBs-Karten (Knopf „Claude fragen“ im Baustein „Weitergeben“, der in allen peBs-Karten gleich
  ist): Dienst `frage` (herkunft, schluessel, titel, kontext, text, wann, stunden, pfad) legt je Eintrag eine Frage in
  `daten["fragen"]` an (weitere Fragen zum selben Eintrag kommen dazu). `offene_auftraege` gibt sie wie ein Dokument aus
  (`dokument.art` = „Frage aus …“, `dokument.text` = der Eintrag, keine Aufgaben) – die Anweisung der Claude-Aufgabe
  braucht dafür nichts Eigenes. Abbrechen, Entfernen, gelesen über `auftrag`. Der Websocket `pebs_assistent/fragen`
  (herkunft) liefert sie der Karte, aus der gefragt wurde. Ändern sich Dienst, Felder oder Antwort: den Baustein
  „Weitergeben“ in allen peBs-Karten mitziehen.
- „Als Aufgabe angelegt“ auf jedem Gerät (Baustein „Weitergeben“, seit 8.12.2026, hier ab 1.13.0): Beim Anlegen gibt
  der Baustein `verweis` (= `PebsWeitergeben.schluessel`) und Frist bzw. Termin (`frist`, `geplant`) an peBs
  Familienaufgaben (ab 1.13.0); `verweiseLaden` holt `familienaufgaben.verweise` für alle Karten der Seite (höchstens
  einmal je Minute, sofort nach dem Anlegen) und ersetzt nur den Hinweis unter den Knöpfen (`angelegtSpan` – ein offenes
  Frage-Feld bleibt); erledigt → „· erledigt“, gelöscht → kein Hinweis. Gleich in allen peBs-Karten mit dem Baustein –
  beim Übernehmen in neue Karten mitnehmen. Beschreibung samt Abgleich für ältere Karten: CLAUDE.md in peBs-ha-familienaufgaben.
- Neue Antworten ab 1.5.0 (Karte; Wunsch des Nutzers vom 07.12.2026: an jedem Eintrag mit ungelesener Antwort von Claude
  ein Marker): `_neueAntworten(d, mitOffen)` = beantwortete Rückfragen ohne `gelesen`; mit `mitOffen` auch die, die beim
  Aufklappen neu waren – `_neuGezeigt` (Map Rückfrage → Dokument) hält sie, bis ihr Dokument wieder zu ist
  (`_gezeigteAufraeumen` nach jedem Auf- und Zuklappen); als gelesen meldet sie `_antwortenGelesen` (Dienst `auftrag`,
  aktion `gelesen`). Grüner Marker „neue Antwort von Claude“ an jeder Aufgabe in „Zu tun“ (Aktion `antwort` →
  `_antwortZeigen` klappt das Dokument unter der Aufgabe auf) und am Dokument; aufgeklappt stehen neue Antworten ganz oben
  (`.neue-antworten`; `_rueckfrageHtml(d, oben)` lässt sie unten weg). „N neue Antworten von Claude“ in der Kopfzeile
  (Aktion `antworten`) zeigt den Reiter Dokumente mit Filter „Neue Antworten“, bei genau einem Dokument gleich
  aufgeklappt. Der Hinweis in „Zu tun“ für Antworten zu Dokumenten ohne offene Aufgabe ging in 1.23.0 im Bereich
  „Rückfragen an Claude“ auf; seitdem dazu: Sprung an den oberen Rand (1.58.1), Marker auch an Mails.
- Antworten und Abhaken ab 1.68.0: `frage` nimmt `antwort_auf` (Kennung einer Rückfrage derselben Frage →
  `a["antwort_auf"]`; `offene_auftraege` gibt dann `antwort_auf` {frage, antwort, beantwortet} mit) und `erledigen`
  (`logik.erledigen_sauber`: domain mit „pebs_“ vorne, ziel, was; `frage_holen` setzt es bei jeder Frage neu – fehlt
  es, darf Claude nicht abhaken). Mit `erledigen` liefert `_frage_kontext` `dokument.erledigen` (nur `was`) und
  `offene_auftraege` `erledigt_anleitung` (`logik.ERLEDIGT_ANLEITUNG` – die Regeln stehen nur dort; in der
  Arbeitsanweisung steht nur die Ausnahme in „Für alle Rückfragen“, sie ist bei 19.997 von 20.000 Zeichen).
  `auftrag_speichern` mit `erledigt: true` (`_auftrag_speichern_pruefen`): erst die Antwort prüfen, dann
  `_eintrag_erledigen` (nur der feste Dienst `ERLEDIGEN_DIENST` = `<domain>.eintrag_erledigt`, höchstens
  `ERLEDIGEN_TIMEOUT_S`; Daten ziel, auftrag, grund = die Frage, antwort; Antwort ok, text, ziele), dann speichern:
  `a["erledigt"]` (ok, text, ziele, zeit, von) und bei ok `gelesen` – unter „Zu tun“ bleibt nichts. Ohne `erledigen`
  → Hinweis „nicht übernommen“. `auftrag` mit `aktion: erledigt_zurueck` (`_erledigt_zurueck`) ruft den Dienst mit
  `rueckgaengig` und `ziele` und setzt `erledigt.zurueck`/`zurueck_text`. Karte: `_erledigtHtml` (Stil `.termin`),
  Aktion `erledigt-zurueck`, Hilfe unter „So funktioniert's“. Nutzer: peBs Kontoauszüge ab 1.33.0 (offene Hinweise), peBs Krankenkassenleistungen ab 1.14.0 (offene
  Hinweise), seit 27.12.2026 auch peBs Strom & Wasser 1.27.0 und Google Play 1.7.0 (Hinweise), FRITZ!Box-Infos
  1.7.0 (Rückrufe) und Garantieablaufliste 2.2.0 („Garantie läuft bald ab“) – Liste in `docs/verbund.md`; ändern sich Dienst, Felder oder Antwort, dort (`koordinator.async_eintrag_erledigt`) mitziehen. Der Baustein
  „Weitergeben“ (Knopf „Antworten“ unter der letzten Antwort, `erledigen`, `erledigtHtml`, `erledigtZurueck`) ist seit
  20.12.2026 in allen peBs-Karten mit diesem Baustein gleich; `erledigen` geben peBs Kontoauszüge und ab 1.14.0 peBs
  Krankenkassenleistungen mit (ohne ändert sich nichts). Versicherungen (ab 1.26.0) und Hausanalyse (ab 1.18.0) haben eigene Rückfragen – dort steht
  „Antworten“ in deren Karte, die Antwort geht als neue Rückfrage zum selben Bezug (Claude bekommt `frueher`). Test: `test_frage_claude_hakt_eintrag_ab`.
- Haushalt und Ausnahmen ab 1.70.0 (Anlass: eine Aufgabe für ein Kind, obwohl das Schreiben selbst eine Ausnahme für
  Minderjährige nennt – Claude kannte aus `haushalt` nur Namen): Geburtsdaten in
  `daten["haushalt"]["geburtsdaten"]` (Name → JJJJ-MM-TT; bewusst nicht in den Optionen – Diagnose zeigt nur die
  Anzahl, kein Neuladen), gesetzt über `einstellungen` mit `geburtsdaten` (`kern._geburtsdaten_setzen`: nur Namen aus
  `_haushalt()`, `logik.geburtsdatum_sauber`, "" entfernt; Antwort `geaendert`). `kern._personen()` =
  `logik.personen_fuer_claude` (name, geboren, alter – `alter_in_jahren`, täglich neu) geht als `personen` mit
  `offene_dokumente` (auch für Mails) und `offene_auftraege`, dazu `aufgaben_anleitung` (`logik.AUFGABEN_ANLEITUNG`:
  keine Aufgabe, wenn eine genannte Ausnahme für die Person gilt → handlung „nein“ mit Grund; unklar → „Nur falls …“,
  höchstens „sollte“; Rückfrage „nicht nötig“ → Vorschlag `hat_sich_erledigt`, nach „Übernehmen“ ist
  `handlung_gesamt` „nein“). In der Arbeitsanweisung nur Verweise (2e, Rahmendaten, vorschlaege in Schritt 4) –
  dafür die Beispiele in Schritt 0, 2e und 7 gekürzt; sie steht jetzt bei 19.967 von 20.000 Zeichen.
  `mail_logik.MAIL_ANLEITUNG` verweist ebenfalls darauf. Karte: `_haushaltHtml` (Einstellungen, vor „Auswertung durch
  Claude“; ein Datumsfeld je Person, speichert beim Ändern, Erklärung zugeklappt über `_hilfe("haushalt", …)`),
  Hilfe in „So funktioniert's“ (Einstellungen, Dokumente). Tests: `test_geburtsdaten_und_alter`,
  `test_claude_darf_hat_sich_erledigt_vorschlagen` (logik), `test_geburtsdaten_alter_fuer_claude_und_hat_sich_erledigt`
  (kern), `test_arbeitsanweisung_verweist_auf_aufgaben_anleitung` (paket).
- Karte, Reiter „Zu tun“ (die zentrale Liste): Aufgaben (Zeile je Aufgabe, `_aufAufgabe` = `<Eintrag>:<Aufgabe>`) und
  „Rückfragen an Claude“ (`_rueckfragen()`, Zeile je Dokument, Mail oder Frage mit Rückfragen, `<Eintrag>:rueckfrage`).
  Aufgeklappt zeigen beide denselben Eintrag wie „Dokumente“ bzw. „E-Mails“ (`_dokHtml`/`_mailHtml` mit einbettung) –
  keine Kopie. Eine Rückfrage ist erledigt, sobald ihre Antwort (oder „nicht beantwortet“) gelesen ist (`auftrag` mit
  `gelesen`); dann steht sie zugeklappt unter „Beantwortete Rückfragen“ (30 Tage).
- Aufgaben-Zustände ab 1.59.0 (`logik.AUFGABE_STATUS`, Texte `AUFGABE_STATUS_TEXT`): offen, zu_pruefen, zu_klaeren,
  wartet – abgeschlossen (`AUFGABE_ABSCHLUSS`): erledigt und ohne Tun (`AUFGABE_NICHT_GEMACHT`) hat_sich_erledigt,
  abgelehnt („nein – mache ich nicht“), ignoriert. Abgeschlossen ist eine Aufgabe weiter allein am Zeitpunkt in
  `a["erledigt"]` – alle Stellen, die „offen“ prüfen, bleiben so richtig. Wo es darauf ankommt, ob etwas getan wurde,
  `logik.aufgabe_gemacht`: Zahlungen (`markierung` → art „keine“ mit `wie`, `rechnung_status` „keine“, im Kern
  `_keine_zahlung` – keine unsicheren Vorschläge; nach „Als bezahlt markieren“ umentschieden: `zahlung_hand.art`
  „keine“), Rezepte (`_rezepte_nach_aufgabe` löst nicht ein; `rezepte_anzeige` `aufgabe_zu` → nicht unter „Zu tun“),
  `kosten_beleg`, `handlung_gesamt` („nein“, wenn nichts getan). `aufgabe_aendern`: Wechsel zwischen Abschlüssen behält
  den Zeitpunkt, „erledigt“ nach einem Abschluss ohne Tun bekommt jetzt; `erledigt=True` (To-do-Liste beim Umbenennen)
  lässt einen Abschluss ohne Tun stehen. Claude darf nur `AUFGABE_STATUS_CLAUDE` vorschlagen – ab 1.70.0 mit
  „hat_sich_erledigt“ (siehe „Haushalt und Ausnahmen“), abgelehnt/ignoriert weiter nicht. Ab 1.72.1 heißt
  `hat_sich_erledigt` in der Anzeige „nichts zu tun“ (Wunsch des Nutzers – wie das Dokument danach heißt):
  `AUFGABE_STATUS_TEXT`, `AUFGABE_STATUS` in der Karte, Übersetzungen, Hilfetexte; Schlüssel unverändert, Alias
  `nichts_zu_tun` in `_STATUS_ALIAS`. Karte: `statusWahl` (Gruppen „noch zu tun“/„abschließen“), `STATUS_OHNE_TUN`
  (Symbol), Meldung mit „Rückgängig“ (`status-zurueck`, `_statusZurueck`); Meldungen nach einem Tipp
  (`.meldung.fluechtig`) bleiben beim Rollen unter der Kopfleiste stehen. Neue Zustände: hier, in `services.yaml` und
  beiden Übersetzungen ergänzen.
- „Später“ ab 1.61.0: Feld `spaeter` (JJJJ-MM-TT) an der Aufgabe – `logik.aufgabe_spaeter(a, heute)` (offen und Tag nach
  heute) blendet sie aus „Zu tun“, Zählern (`zaehler`: `spaeter` zählt sie), Sensor und To-do-Liste aus; sonst bleibt sie
  offen (Tags, Zahlungen, Archivieren unverändert). `aufgabe_aendern` mit `spaeter` (`logik.spaeter_sauber`: ab morgen,
  höchstens `SPAETER_MAX_TAGE`) öffnet eine abgeschlossene wieder und setzt über `_spaeter_setzen` `erstellt` auf den
  Beginn des Tages (alter Eingang in `erstellt_vorher`) – so ist sie beim Wiederkommen „neu“, ohne eigene Logik in der
  Karte. Leer, ein anderer `status` oder `erledigt` → `_spaeter_weg` (vor dem Tag: `erstellt` zurück). `_spaeter_wieder`
  im Takt meldet SIGNAL_NEU, wenn ein Tag gekommen ist. `aufgaben_zusammenfuehren` behält `spaeter`/`erstellt_vorher`.
  Karte: `spaeterAktiv`, `_spaeterAufgaben` (Bereich „Zurückgestellt“, oben und unten zuklappbar), Option „spaeter“ in
  `statusWahl` öffnet `_spaeterFormHtml` (`SPAETER_WAHL`, eigener Tag; Aktionen `spaeter-setzen|datum|abbrechen|weg|auf`),
  „Rückgängig“ über `_statusZurueck` = {daten, text}.
- „Zu tun“ ab 1.43.0 – Eingang und „neu“: Jede Aufgabe trägt `erstellt` (seit wann sie unter „Zu tun“ steht).
  `logik.aufgaben_zusammenfuehren(…, jetzt=, frueher=)` lässt ihn gleichen Aufgaben, gibt neuen jetzt und gleich
  lautenden aus `logik.aufgaben_eingang` den früheren (Dokument aus einer Mail: `_auswertung_speichern` nimmt die
  Aufgaben von `aus_mail`); die Fahrtenbuch-Aufgabe (`posteingang._aufgabe_dazu`) bekommt jetzt. Ältere ergänzt
  `logik.erstellt_nachtragen` beim Laden (Dokumente in `kern.async_laden`, Mails in `Mailkorb.async_laden`: Zeit der
  Auswertung, sonst Hochladen bzw. Abruf). Neue Stellen, die Aufgaben anlegen, müssen `erstellt` setzen. Je
  Home-Assistant-Benutzer in `daten["anzeige"][user_id]`: `zu_tun` (`const.ZU_TUN_ANSICHTEN` frist | eingang) und
  `gesehen` (bis zu welchem Eingang die Liste angesehen ist; rückt nur vor, nie über jetzt) – `kern.anzeige_fuer`/
  `anzeige_setzen`, Websocket `pebs_assistent/anzeige` (zu_tun, gesehen; ohne Signal an die Karten, nur gespeichert),
  `pebs_assistent/daten` liefert `anzeige` für den Benutzer der Verbindung. Karte: `_ansicht`/`_standardAnsicht`,
  `_sortierungHtml` (Umschalter, „N neu“, „Als Standard“ mit `_sp`), `_nachEingangHtml` (`EINGANG_GRUPPEN`),
  `_aufgabeHtml(…, {eingang})`; „neu“ = `erstellt` > `_neuGrenze()`. Ein Blick auf die Liste (`_besuchBeginnen` in
  `_zuTunHtml`, nur wenn die Seite zu sehen ist) hält die Grenze fest und meldet nach `NEU_GESEHEN_S` Sekunden den
  neuesten Eingang (`_gesehenMerken`); er endet mit anderem Reiter (`_render`), `disconnectedCallback` und
  `visibilitychange` (hidden) – zurück beginnt `_zuTunWieder` einen neuen (Daten älter als `NEU_LADEN_S`: neu laden).
  Noch nie angesehen: neu ist, was in den letzten `NEU_ERSTMALS_H` Stunden kam. Kopfzeile „(N neu)“ → `neu-zeigen`.
- Zwei Ablagen ab 1.29.0: `ablage_bereiche()` holt die weiteren Drive-Bereiche aus `pebs_ordnerstruktur.ablageorte`
  (gemerkt `ABLAGEORTE_S`; ohne die eigene Ablage und ohne Überschneidungen). Zielordner dort stehen als vollständiger
  Pfad mit „/“ vorne (`logik.ablage_ordner_sauber`, nie die Wurzel selbst), sonst relativ zur Ablage-Wurzel wie bisher
  (`_ablage_abs`/`_ablage_rel`; `ablage.angelegt`/`neue_ordner` gemischt). Claude bekommt im Rahmen `weitere` und die
  Regeln in `ablage.anleitung` (`logik.ABLAGE_ANLEITUNG` – Änderungen dort brauchen kein neues Einfügen); Ordner mit
  „_“ vorne fehlen in den Listen (`_ordnerliste`). Ändert peBs Ordnerstruktur Dienst oder Antwort, hier mitziehen.
  Ab 1.32.0 schickt `ABLAGE_ANLEITUNG` alles in den gemeinsamen Bereich (`gemeinsam: true`), die eigene Ablage nur, wenn
  nur sie einen passenden Ordner hat; der Import-Ordner darf außerhalb der Ablage-Wurzel liegen (`import_rel` leer).
- Pfade nachziehen ab 1.31.0: Dienst `pfade_umziehen` (`wege` [{von, nach}], vollständige Pfade, Datei oder Ordner;
  `logik.wege_sauber`/`pfad_umziehen`, genauester Weg zuerst) ändert nur `drive_pfad`, `ablage.ziel`/`ordner`/`von`.
  peBs Ordnerstruktur ruft ihn nach jedem Lauf auf – ändern sich Dienst oder Felder, dort (`koordinator`,
  `_assistent_melden`) mitziehen.
- Ablage & Abschluss: `dok["abgeschlossen"]` (Zeitpunkt oder leer) nimmt ein Dokument nur aus der Liste – Auswertung,
  Aufgaben und Antworten bleiben (Filter „Abgeschlossen“ in der Karte).
  Ab 1.18.0 (Grundlage; Wunsch des Nutzers am 9.12.2026: „Einsortieren und entfernen“ und weitere Schritte – „was noch
  Sinn macht“): Bereich „Ablage & Abschluss“ unten in jedem Dokument (`_ablageHtml`, Anker `ablage:<id>`, ersetzt den
  früheren Abschnitt „Synology Drive“) mit Ablauf-Leiste `_ablaufHtml` (hochgeladen → Paperless → ausgewertet → Aufgaben →
  einsortiert → abgeschlossen; Finanzguru-Exporte: Kontoauszüge; der nächste offene Schritt blau, offene Aufgaben rot bzw.
  orange), Feldern `_ablageFelder` (Ordner `data-ordner-feld`: beim Tippen passende vorhandene Ordner zum Antippen
  `_ordnerTreffer`, darunter „Ordner ist vorhanden“ oder „Neuer Ordner – wird beim Einsortieren angelegt“ `_ordnerInfo`;
  die Liste kommt vom Dienst `ordner`, 10 Minuten gemerkt in `_ordnerLaden`; Name: `_nameStart`, „Vorschlag übernehmen“
  `_nameVorschlag` – Claudes `ablage.dateiname`, sonst „JJJJ-MM-TT Absender – Titel“ aus der Auswertung; `dateiname` geht
  nur mit, wenn das Feld geändert wurde; Beschriftung „Nach:“/„Name:“ ab 1.53.0) und den Knöpfen „Einsortieren &
  abschließen“, „Nur einsortieren“, „Nur abschließen“ (Aktionen `einsortieren-abschliessen`, `ablegen`, `abschliessen`).
  Sind Aufgaben offen, kommt erst die Rückfrage `_abschlussFrageHtml` (Häkchen → `aufgaben_erledigen`, sonst bleiben sie
  unter „Zu tun“). Schon einsortiert: „Anderer Ordner / Name“ (`ander-ordner`, dann `verschieben`) und „Zurück in den
  Import-Ordner“ (`zurueck-import`); abgeschlossen: „Wieder in die Liste“ (`wieder-oeffnen`). `_meldung(text, fehler,
  aktion)` zeigt dazu einen Knopf „Rückgängig“ (steht dann 15 statt 7 Sekunden). Eben Abgeschlossenes bleibt sichtbar, bis
  das Dokument zugeklappt oder Filter bzw. Reiter gewechselt wird (`_ebenZu`); sonst zeigen Abgeschlossene nur der Filter
  „Abgeschlossen (n)“, die Suche (Filter alle) und eine neue Antwort von Claude; die Zahl am Reiter Dokumente zählt sie
  nicht. Oben in der Liste (Filter alle/import, ohne Suche) „Alle einsortieren …“ (`_sammelHtml`, `_sammelKandidaten`,
  Aktionen `sammel-auf|zu|los`: Liste zum Abwählen, „danach abschließen, wenn nichts mehr zu tun ist“) und „Vorschläge
  holen“ (`sammel-vorschlag` → `neu_auswerten` mit `alle_im_import` und `nur_ohne_vorschlag`). Dienste: `ablegen` –
  `dateiname` gilt auch bei „Umbenennen“ aus (leer = Namen behalten, weggelassen = Einstellung), `abschliessen` mit
  `aufgaben_erledigen`, schon einsortiert mit `ordner` = weiter verschieben, nur `dateiname` = am Ort umbenennen,
  `zurueck` = zurück in den Import-Ordner (alter Name aus `ablage.von`; `post.eigene_datei`, damit der Posteingang die
  Datei nicht neu einliest), `ids` = jedes in seinen Vorschlag (`_ablegen_alle`; mit `abschliessen` nur die ohne offene
  Aufgaben, hakt nie etwas ab); `abschliessen` (`id`/`ids`, `aufgaben_erledigen`, `wieder_oeffnen`); `ordner` (nur
  Antwort). `neu_auswerten` für ein einzelnes Dokument holt ein abgeschlossenes zurück in die Liste, `alle_im_import`
  lässt Abgeschlossene aus. `zaehler()["abgeschlossen"]`; `WebDav.loeschen(…, ordner=True)` löscht samt Inhalt – nur nach
  der Leer-Prüfung aufrufen. `ablage.von` ist der Pfad im Import-Ordner vor dem Einsortieren (für `ablegen` mit `zurueck`),
  `ablage.angelegt` sammelt die dafür angelegten Ordner; leer gewordene löscht `_leere_ordner_weg` – nur diese, nur ganz
  leere. `ordner` listet Ordner nur, wenn Einsortieren an ist. Tests: `tests/test_ablage.py`. Erklärt wird das zugeklappt
  im Dokument („Ablage & Abschluss – so geht's“) und im Reiter Dokumente unter „So funktioniert's“ – bei Änderungen beide
  Texte mitziehen.
  Ab 1.65.0 „Alle mit „nichts zu tun“ abschließen“: Regel ohne HA
  in `logik.nichts_zu_tun_grund(dok, zahlung_stand, einsortieren)` – None (trägt nicht „nichts zu tun“ oder schon
  abgeschlossen), "" (kommt mit) oder ein Grund aus `NICHTS_ZU_TUN_GRUENDE` (arbeit, problem, rueckfrage, zahlung –
  Stand in `ZAHLUNG_NOCH_OFFEN`, abgeschlossen hieße die Rechnung sonst „erledigt“ –, einsortieren – nur wenn Einsortieren
  an ist und die Datei noch im Import-Ordner liegt). `kern._nichts_grund` setzt Zahlungsstand und Import-Ordner ein,
  `ergebnis()` liefert je Dokument `nichts_grund`; Dienst `abschliessen` mit `nichts_zu_tun` (`_nichts_abschliessen`:
  `ids` oder ohne alle, prüft jedes neu, hakt nie etwas ab; Antwort `ids` für Rückgängig, `uebersprungen`, `gruende` mit
  „anders“ für Genanntes, das nicht mehr passt). `abschliessen` nimmt bis zu `MAX_ABSCHLUSS` Kennungen (nicht mehr
  `MAX_SAMMEL`). Karte: `_nichtsTeilen` (dazu „entscheiden“ – offene Einträge unter „Zu entscheiden“ kennt nur die Karte),
  `_nichtsHtml` (Kasten `.sammel.nichts` nur in den Filtern alle/import, gilt für die Auswahl samt Suche), Texte der
  Gründe `NICHTS_GRUND`, Aktionen `nichts-auf|zu|los|zurueck` (Rückgängig über `_nichtsZurueck`); Abwählen zeichnet nicht
  neu (nur der Knopf). Listen mit eigenem Rollbalken tragen `data-rollen` – `_render` behält ihren Rollstand. Neue
  Gründe: hier, in `NICHTS_GRUND` und in „So funktioniert's“ (Dokumente) ergänzen.
- Zahlungsabgleich (jede Rechnung): Erkennen und Zuordnen in `logik.py` (`rechnung_aus_dokument`, `zahlung_finden`,
  `rechnung_status` – Reihenfolge: Rechnungsnummer, dann Betrag mit Empfänger, dann schwache Merkmale als Vorschlag),
  Ablauf in `kern.py` (`_abgleichen`, Dienst `zahlung`: zuordnen, ablehnen, loesen, pruefen). Die Rechnung hängt
  über `pebs_kontoauszuege.belege` (ab Kontoauszüge 1.11.0, sonst wie bis 1.14 eine Notiz über `buchung`) an der
  Buchung; deren Karte zeigt sie mit Link (`window.pebsAssistent.oeffnen` mit `ansicht: "dokument"`) und ruft für
  „Zuordnung lösen“ `pebs_assistent.zahlung` (`loesen`) auf. „In den Kontoauszügen ansehen“ springt mit
  `?pebs_suche=` in die Karte von peBs Kontoauszüge. Ändern sich diese Dienste, Felder oder Parameter, in peBs
  Kontoauszüge mitziehen. Echte Kontoauszüge und Rechnungen nie als Testfälle ins Repo – nur erfundene.
  Grundlage ab 1.19.0 (Wunsch des Nutzers vom 09.12.2026: jede Rechnung ohne seine Rückfrage prüfen, als bezahlt
  markieren und in peBs Kontoauszüge der Buchung zuordnen; bis 1.18 nur offene Zahlungsaufgaben mit Betrag auf den Cent):
  Abgleich nach jedem Import in peBs Kontoauszüge (`KONTOAUSZUEGE_EREIGNIS`), nach jeder Auswertung und `ABGLEICH_START_S`
  nach dem Start – für jede Rechnung, auch Lastschrift, Beitragsrechnung oder schon abgehakte Zahlungsaufgabe. Mit der
  eigenen Rechnungsnummer im Verwendungszweck zählt auch ein anderer Betrag (Mahngebühr, Skonto, Teilzahlungen;
  `TOLERANZ_SKONTO`, `TOLERANZ_MEHR_EURO`/`_ANTEIL`, Text `differenz_text`); Unsicheres wird Vorschlag
  (`zahlung_vorschlaege`, höchstens `MAX_VORSCHLAEGE`). Karte: Filter „Rechnungen“ (`RECHNUNG_STAND`, `RECHNUNG_GRUPPEN`),
  Tag „Bezahlt“ in Paperless (Option `bezahlt_tag`, leer = aus).
  Ab 1.19.1: `_tags_abgleichen` läuft unter `_tag_sperre` nacheinander – zwei gleichzeitig bezahlte Rechnungen legten
  sonst beide den Tag „Bezahlt“ an, Paperless lehnte den zweiten mit Fehler 500 ab, und eine Rechnung blieb ohne Tag;
  `_name_id` nimmt nach einem abgelehnten Anlegen den inzwischen vorhandenen Namen. Gesetzt steht in `tag` am Stand aus
  `_bezahlt_stand`; `_abgleich_nach_start` plant Tags für Bezahlte ohne passendes `tag` nach. Test:
  `test_tag_bezahlt_trotz_fehler_und_nach_dem_start`.
  Ab 1.62.1: Datum (auch mit Uhrzeit) und Geldbetrag sind nie eine Nummer (`_keine_nummer` für Werte, `_REFERENZ_NICHT_NAME`
  für Namen wie „Rechnungsdatum“/„Rechnungsbetrag“) – in `rechnung_aus_dokument` (Eckdaten, Aufgaben, `zahlung.referenz`)
  und `verwendungszweck`. Anlass: Kartenzahlungen tragen das Datum im Buchungstext.
  Ab 1.64.0 – älter als die Kontoauszüge: `_abgleichen` fragt zuerst die erste Buchung ab (`_erste_buchung`: Dienst
  `buchungen` mit `pro_seite: 1`, `sortierung: datum_auf`, ohne Filter – peBs Kontoauszüge liefert in `von` den
  frühesten Tag aller Treffer) und merkt `abgleich.ab` = max(erste Buchung, heute − `ABGLEICH_MAX_TAGE`); ohne Antwort
  bzw. ohne Buchungen bleibt der alte Tag. `logik.vor_kontoauszuegen(r, ab)` (Rechnungsdatum, sonst Fälligkeit, sonst
  `hochgeladen` – bei Mails der Tag der Mail – vor `ab`) → `rechnung_status(…, ab=)` nach Gefunden/Vorschlag/„keine“:
  `_vor_kontoauszug_status` – markiert/abgehakt/bestätigt bzw. abgeschlossen → `erledigt`, Beleg → `beleg`, sonst Stand
  `vermutlich` (Text mit `VOR_KONTOAUSZUG_TEXT` „Zahlungsdatensätze erst nach dem Rechnungsdatum vorhanden“, Feld
  `ab`); kein `fehlt`, kein `erwartet`. Unsichere Vorschläge für solche Rechnungen setzt `_abgleichen` nicht (und
  nimmt alte weg); sichere Zahlungen zählen. `kern._kontoauszuege_ab()` gibt `ab` an alle Aufrufe von
  `rechnung_status` (`zahlung_status`, Filter „Rechnungen“, Dokument für Claude). `ABGLEICH_MAX_TAGE` 10 Jahre (bis
  1.62: 3) – gesucht wird ab der ersten Buchung. Übersicht/Sensor: `vermutlich`, `ab` (`kontoauszuege_ab`,
  `vermutlich_erledigt`), `abgleich.vermutlich`. Karte: Stand `vermutlich` (`RECHNUNG_STAND`, Gruppe „Bezahlt“ im Filter),
  Gruppe `vermutlich` ganz unten im Reiter Zahlungen (zugeklappt, grau über `Z_GRAU`, Knöpfe „Als bezahlt markieren“
  (bis 1.96.0 „Ist bezahlt“)/„Keine Zahlung nötig“), `_kontoauszugZeitraum` („Kontoauszüge vom … bis …“). `_bezahlt_markieren`/`_markierung_loesen`
  sagen bei solchen Rechnungen nicht, dass die Buchung gesucht wird. peBs Kostenaufstellung zeigt den Stand roh
  („Zahlung: vermutlich“). Von selbst abgeschlossen (`auto_zu`, ab 1.94.0) zählt in `_vor_kontoauszug_status` nicht
  als „von dir abgeschlossen“ – die Rechnung bleibt „vermutlich“ (ab 1.96.0).
  Ab 1.96.0 (Wunsch des Nutzers: „Ja“ auf die Frage, solche Zahlungsaufgaben selbst abzuhaken): `_abgleichen` ruft vor
  dem Text `kern._vermutlich_abhaken(heute, bis, ab)` – für jedes Dokument und jede Mail mit Stand „vermutlich“
  (`zahlung_status(…, ab)` mit dem neuen `ab`) werden die offenen Zahlungsaufgaben (`logik.zahlungsaufgaben`, ohne
  `vermutlich_nein`) „hat_sich_erledigt“ mit Marke `mit_vermutung` und Notiz `logik.vermutung_notiz(ab)` („Automatisch:
  vermutlich erledigt – …“, Anfang `VERMUTUNG_NOTIZ_ANFANG`); gemerkt in `zahlung_vermutlich` (zeit, ab, aufgaben,
  notizen = alte Notizen), `spaeter` über `_spaeter_weg` weg, Tags neu. `logik.markierung` zählt Aufgaben mit
  `mit_vermutung` nicht – sonst wäre der Stand „keine“; `_vor_kontoauszug_status` hängt „· Zahlungsaufgabe von selbst
  abgeschlossen“ an (Feld `abgehakt`). Text des Abgleichs „N Zahlungsaufgaben vermutlich erledigter Rechnungen als „hat
  sich erledigt“ abgeschlossen“, `abgleich.vermutlich_abgehakt`. Danach greift „Alte selbst abschließen“ (1.94.0), wenn
  das Dokument alt ist. `aufgabe_aendern`: Ändert sich Zustand oder Haken einer Aufgabe mit `mit_vermutung` wirklich
  (Umbenennen über die To-do-Liste mit Haken lässt sie, wie sie ist), ruft es `_vermutung_loesen` – Marke weg,
  `vermutlich_nein` (nie wieder von selbst), alte Notiz statt der automatischen, aus `zahlung_vermutlich` austragen
  (leer → weg); eine neue Notiz im selben Aufruf gilt danach. Test: `test_vermutlich_erledigte_zahlungsaufgaben_*`.
  Ab 1.64.0 schneller: `zahlung_finden` rechnet die Merkmale einer Buchung (`_Merkmale`, dict mit `__missing__`) erst,
  wenn sie gebraucht werden, und prüft fremde Rechnungsnummern (`nicht_fremd`) erst bei Buchungen mit passendem Betrag –
  bei alten Rechnungen kommen alle Buchungen in Frage, und `_empfaenger_passt` (SequenceMatcher) brauchte für 120 alte
  Rechnungen gegen 7.800 Buchungen rund 27 s im Event-Loop (jetzt gut 1 s). Bedingungen in den Listen deshalb billige
  zuerst; `test_zahlung_finden_prueft_nur_was_noetig_ist` zählt die Namensvergleiche.
- Zahlungsreferenz ab 1.79.0 (Anlass: zwei Rechnungen einer Bestellung, zusammen abgebucht; die Referenz stand auf beiden
  und in der Buchung, der Abgleich schlug trotzdem drei Buchungen zur Auswahl vor): `logik.zahlungsreferenzen(text)`
  liest sie ohne Claude aus dem Paperless-Text – `dok["zahlungsreferenzen"]` (Liste, leer = durchgesehen) setzt
  `_paperless_fertig`, für ältere offene `_zahlungsreferenzen_nachholen` am Anfang von `_abgleichen` (`ABGLEICH_TEXTE`).
  In `rechnung_aus_dokument` feste Nummer mit Marke `zahlung` – nicht für `doppelt_merkmale` und nicht als Bezug
  `rechnungsnr` im Verbund (mehrere Rechnungen teilen sie). `logik.gemeinsame_zahlungen` läuft in `_abgleichen` vor
  `zahlung_finden`: nur bei Summe auf den Cent, setzt auch schon einzeln Zugeordnete neu; `zahlung.gemeinsam` =
  Kennungen der anderen, `differenz` 0, Text `gemeinsam_text` (Status, Notiz, Beleg an der Buchung), Karte
  `_gemeinsamHtml`. peBs Kostenaufstellung zählt je Dokument dessen eigenen Betrag und die Buchung nur einmal. In
  `zahlung_finden` entfällt mit Referenz Schritt 4 (Empfänger mit anderem Betrag). Tests: `test_zahlungsreferenz*`,
  `test_gemeinsame_zahlung*`.
  Ab 1.79.1: `_EMPFAENGER_ORTE` (Länder, große Städte) fallen in `_namen_woerter` weg, solange ein anderes besonderes
  Wort bleibt. Anlass: ein Bankschreiben mit Bundesland im Namen bekam Kartenzahlungen aus einem Ort mit demselben
  Wort als Vorschlag. Test: `test_orte_zeigen_keinen_empfaenger`.
- Nochmals suchen ab 1.67.0 (Anlass: eine Zuzahlungsrechnung, deren Zahlung der Abgleich nie fand, und der Wunsch,
  so etwas beenden zu können): `logik.haeufige_nummern` zählt ein Bündel um eine Rechnung (höchstens
  `HAEUFIG_BUENDEL_MAX` Buchungen innerhalb von `HAEUFIG_BUENDEL_TAGE` – Zahlung nach Mahnung, doppelt bezahlt,
  Rückzahlung) nicht mehr als häufig; sonst galt die Rechnungsnummer als Kundennummer, und bei wiederkehrend gleichem
  Betrag an denselben Empfänger zählte nur eine Zahlung nahe der Fälligkeit. In `zahlung_finden` Schritt 1: kam genau
  der Betrag der genauen Zahlung mit der Nummer zurück (`zurueckgezahlt`), zählt die andere Zahlung mit der Nummer in
  der Toleranz; `doppelt()` nennt alle weiteren Buchungen mit der eigenen Nummer (jeder Betrag, `mit_eigener` – erst
  gerechnet, wenn gebraucht) und Rückzahlungen. Dienst `zahlung`: `suchen` (`kern._zahlung_suchen` – nimmt
  `_abgleich_sperre` selbst, deshalb vor dem `async with` im Dienst; `_abgleichen(suche=…)` ruft am Ende
  `_gruendlich_suchen` mit denselben Buchungen, `haeufig`, `nummern_mails`, `vergeben`) – weiter gefasst in
  `logik.zahlung_suchen` (eigene Nummer mit jedem Betrag, genauer Betrag mit Empfänger/Nummer ohne Zeitgrenze und ohne
  Regel für wiederkehrende – je Vertrag nur die Buchung nächst der Fälligkeit –, bis `SUCHE_MEHR_EURO`/`_ANTEIL` mehr
  mit Empfänger und nicht aus einem Vertrag, ähnlicher Name, krummer Betrag; ohne fremde Nummern und `_andere_nummer` –
  gleicher Aufbau, anderes Ende, nie bei Nummern mit Jahr vorne; höchstens `SUCHE_MAX_TREFFER`). An echten Daten
  geprüft: ohne die Vertragsregel und mit der weiten Toleranz kamen bei alten Lastschriften fünf Monatsbeiträge.
  Treffer kommen mit Marke `suche` zu `zahlung_vorschlaege`; `_suche_behalten` lässt sie im Abgleich stehen (frei,
  nicht verworfen). Stand in `zahlung_suche` (zeit, bis, treffer, neu; Mails über `Mailkorb` in der Anzeige).
  `erledigt` (`_trotzdem_erledigt`): wie `bezahlt` und gleich bestätigt – `zahlung_hand.bestaetigt` und `grund`
  „nicht_gefunden“ (Text in `logik._markiert_status`, Feld `grund` aus `logik.markierung`). `_ohne_vorschlaege` (statt
  `_keine_zahlung` im Abgleich): auch nach „Als bezahlt markieren“ bei „fehlt“ (`bestaetigen`)/„trotzdem erledigt“ keine
  unsicheren Vorschläge mehr. Karte:
  `SUCHE_STAENDE`, in `_zahlungKnoepfe` „Nochmals suchen“ (`z-suchen`, nur mit Kontoauszügen und Betrag), nach einer
  Suche ohne Treffer die Zeile `.z-gesucht` und „Keine Zahlung gefunden – trotzdem erledigt“ (`z-erledigt`, nicht bei
  „fehlt“ – dort „Als bezahlt markieren“ mit `z-bestaetigen`; sonst ist „Als bezahlt markieren“ (`z-bezahlt`) dann flach); bei Treffern aus der Suche „Keine davon – trotzdem
  erledigt“ in `_zahlungHtml` (Vorschlagskasten) und `_zVorschlaegeHtml`. Der Knopf zu den Kontoauszügen bei „fehlt“
  heißt „Kontoauszüge“ (bis 1.66 „Suchen“). Hilfe: „So funktioniert's“ (Zahlungen) und „Wichtig zu wissen“. Tests:
  `test_haeufige_nummern_buendel`, `test_zahlung_finden_mahnung_doppelt_und_rueckzahlung`, `test_zahlung_suchen`,
  `test_rechnung_status_trotzdem_erledigt` (logik), `test_nochmals_suchen_*` (kern).
- Alte selbst abschließen ab 1.94.0 (Wunsch des Nutzers): `kern._alte_abschliessen` im Takt – `logik.alt_ohne_aufgabe`
  (Datum der Auswertung älter als `ALT_TAGE`) und `_nichts_grund` = "", frühestens `ALT_WARTEN_S` nach der Auswertung.
  `dok["auto_zu"]` = Zeitpunkt (gleich `abgeschlossen`), nur einmal je Dokument; `auto_zu_nein` setzen Zurückholen
  (`wieder_oeffnen`), „Zurück in den Import-Ordner“ und „Neu auswerten“ – dann nie von selbst. Option
  `alte_abschliessen`. Karte: `_autoZuHtml` (Meldung 7 Tage, zählt nicht mit), `auto-zu-zurueck|weg`. Test:
  `test_alte_ohne_aufgabe_schliessen_sich_ab`.
- Ohne Buchung ab 1.90.0 (Wunsch des Nutzers: möglichst jede Rechnung hat ihre Buchung, auch abgeschlossene fallen auf):
  `logik.rechnung_status` setzt `ohne_buchung: True` zusätzlich zum Stand (`_ohne_buchung`; der Stand selbst bleibt, weil
  andere ihn lesen; ab 1.94.0 sagt der Text bei „erwartet“ dann „nicht in den Kontoauszügen gefunden“). Zählt in `zahlungen_uebersicht`, Sensor (`ohne_buchung`), Reiterzahl und „peBs Menü-Zahlen“. Karte:
  Gruppe „ohne“ über `zGruppe(r)` (nie direkt über den Stand), orange Gruppen `Z_ZAEHLT`. `kern.zahlung_offen` hält
  solche Dokumente und Mails über die Aufbewahrung hinaus. Mails hängen ab 1.90.0 auch als Beleg an der Buchung (id „m…“,
  Art mit „(E-Mail)“); löst ein Dokument die Mail ab, nimmt `_mail_belege_pruefen` ihn weg. Sprung `ansicht: "dokument"`
  mit „m…“ öffnet den Reiter E-Mails. Tests: `test_ohne_buchung*`, `test_zahlung_aus_mail_*`.
- Bar bezahlt ab 1.71.0 (Anlass: eine bar bezahlte Restaurantrechnung, Dokumenttyp „Kassenzettel“, ohne Feld
  `zahlung`, mit „Zahlart: bar“ in den Eckdaten – der Abgleich führte sie als offene Rechnung, nach „Als bezahlt
  markieren“ suchte er die Buchung, bald wäre „Buchung fehlt“ gekommen): `logik.bar_bezahlt(aus)` (`zahlung.art` „bar“,
  Eckdaten `_BAR_NAME` mit `_BAR_WERT` und ohne `_BAR_ANDERE` – eine andere Zahlart in den Eckdaten schließt aus, auch
  den Satz –, sonst `_BAR_TEXT` in Zusammenfassung/Handlung, verneint über `_bar_verneint`). `rechnung_aus_dokument`
  setzt `art` „bar“ vor allen anderen (auch vor `zahlung.art` „ueberweisung“ – die Prüfung macht daraus den Standard),
  aber nur bei Richtung „aus“, ohne offene Zahlungsaufgabe, ohne Fälligkeit nach dem Rechnungsdatum, nicht bei
  Lastschrift/Gutschrift und nicht mit `dok["bar_nein"]` („Doch nicht bar bezahlt“); `rechnung_oder_aufgabe` ebenso.
  `rechnung_status`: Stand `bar` (Feld `bar` „beleg“ bzw. „hand“, `_bar_status`) nach gefunden/doppelt/„keine“, vor
  Vorschlägen (überholt), „älter als die Kontoauszüge“ und Markierungen; Teilzahlung + bar → „… überwiesen, den Rest …
  laut Beleg bar bezahlt“. `HAND_ARTEN` mit „bar“ (`_bezahlt_markieren` mit `art: bar`: Notiz „Bar bezahlt – von dir am …
  markiert“, schon abgehakte Aufgaben bekommen sie auch, die alte Markierung samt Notizen in `zahlung_hand.vorher` für
  `bar_zurueck`; archiviert mit grund „bar“; kein Abgleich geplant), `ZAHLUNG_FERTIG`, `_DOPPELT_MARKIERT`. Kern:
  `_bar` (von Hand oder laut Auswertung) in `_ohne_vorschlaege` – sicher Gefundenes zählt weiter (an echten Daten: eine
  Rechnung mit „bar bezahlt“ hatte eine sicher gefundene Buchung), `_bezahlt_stand`/`_steuer_zahltag` nehmen „bar“ wie
  „ueberwiesen“ (Tag „Bezahlt“), `_zahlung_suchen` lehnt ab, `_markierung_loesen` sagt, wenn es laut Beleg bar bleibt;
  Dienst `zahlung`: `nicht_bar` (`zurueck`) und `bar_zurueck`. `_BELEG_ART` kennt ab 1.71.0 „kassenzettel“. An den
  echten Daten geprüft (Stand alt gegen neu je Eintrag): nur diese eine Rechnung wechselte. Die Arbeitsanweisung (2l)
  nennt „bar“ nicht (sie ist nah an der Grenze, und nötig ist es nicht); die Prüfung lässt es stehen, wenn Claude es schickt
  („Barzahlung“ → „bar“), und erkannt wird ohnehin an Eckdaten und Text. Karte: `RECHNUNG_STAND.bar`, Gruppen „Bezahlt“ und
  „Bezahlt & archiviert“, `BAR_KNOPF` in `_zahlungKnoepfe` (offen/überfällig/teilweise, markiert, fehlt), bei `bar`
  „Wieder offen“ (hand) bzw. „Doch nicht bar bezahlt“ (beleg); Aktionen `z-bar` (Rückgängig `z-bar-zurueck`),
  `z-nicht-bar` (Rückgängig `z-nicht-bar-zurueck`); Hilfe „So funktioniert's“ (Zahlungen) und „Wichtig zu wissen“.
  peBs Kostenaufstellung zeigt den Stand roh („Zahlung: bar“, `zahlart` „bar“). Tests: `test_bar_bezahlt_*`,
  `test_auswertung_zahlung_bar` (logik), `test_bar_*` (kern).
- Reiter Zahlungen ab 1.42.0: `logik.rechnung_status` kennt zusätzlich `markiert` (von Hand bezahlt bzw. alle
  Zahlungsaufgaben abgehakt – `logik.markierung`), `fehlt` (Kontoauszüge reichen `HAND_NACHFRIST_TAGE` weiter, keine
  Buchung; nur bis `HAND_WARNEN_TAGE`), `keine` (ab 1.42.1 auch: selbst abgeschlossen ohne offene Zahlungsaufgabe →
  `erledigt`, nicht mehr zu überweisen) und liefert `empfaenger`, `zweck`/`zweck_name`
  (`logik.verwendungszweck`), `markiert`, `von_hand`, bei teilweise `rest`. Angezeigt wird über
  `logik.rechnung_oder_aufgabe` (auch Zahlungsaufgaben ohne erkannten Betrag – die werden nicht abgeglichen); Stand je
  Eintrag über `kern.zahlung_status`, Übersicht `kern.zahlungen_uebersicht` (`ergebnis()["zahlungen"]`, Sensor
  `sensor.pebs_assistent_zu_ueberweisen`; dessen `liste` – titel, empfaenger, betrag, rest, faellig, stand – liest
  peBs Krankenkassenleistungen ab 1.14.0 für offene Rechnungen unter Hinweisen zu Zuzahlungen, `_hZahlungen` – ändern
  sich die Felder, dort mitziehen). Dienst `zahlung`: `bezahlt` (`_bezahlt_markieren`: offene Zahlungsaufgaben
  abhaken mit Marke `mit_zahlung`, alte Notiz in `zahlung_hand.notizen`, `zahlung_hand` = zeit, datum, art
  ueberwiesen|keine, aufgaben, bestaetigt), `offen` (`_markierung_loesen`), `bestaetigen`; zuordnen/ablehnen/loesen
  jetzt auch für Mails. Jede Zahlung (gefunden, bestätigt, von Hand) läuft durch `_zahlung_archivieren`: ohne weitere
  offene Aufgaben Dokument abschließen bzw. Mail erledigt (auch die Mail aus `aus_mail`), gemerkt in `zahlung_archiv`
  (abgeschlossen, mail_erledigt, mail, offen) – nur einmal je Zahlung; `_archiv_loesen` nimmt genau das zurück
  (`offen`, `loesen` ohne `zahlung_hand`, eine von „Als bezahlt markieren“ abgehakte Aufgabe wieder geöffnet). Tag „Bezahlt“ hängt
  an `_bezahlt_stand` (gefunden oder von Hand überwiesen). `_zahlungen_nachziehen` archiviert beim ersten Start mit
  1.42.0 einmal schon Bezahltes (`daten["zahlungen"]["archiv_v"]`). Bei „keine“ keine unsicheren Vorschläge
  (`_keine_zahlung`).
- Mails im Zahlungsabgleich ab 1.42.0: `_rechnungen_mails` – Mails mit Zahlungsaufgabe (`_mail_zahlbar`: ausgewertet,
  kein Spam/Phishing, nicht im Spam-Ordner), nach den Dokumenten (was ein Dokument hat, bekommt keine Mail; eigene
  Nummern zählen für die anderen Mails als fremd). Gefunden: Aufgaben abgehakt, Mail erledigt, keine Tags; der
  Beleg hängt ab 1.90.0 auch an der Buchung (siehe „Ohne Buchung ab“). Übernimmt ein Dokument die Aufgaben (`uebergeben`), fällt die Mail heraus. `zahlung` darf
  Claude ab 1.42.0 auch bei Mails liefern (`mail_logik.MAIL_ANLEITUNG`), nur wenn noch etwas zu zahlen ist.
- Doppelte Rechnungen ab 1.63.0 (Regeln ohne HA in `logik.py`: `doppelt_merkmale`, `gleiche_rechnung`,
  `doppelte_rechnungen`, `doppelt_text`, `DOPPELT_AUSSORTIERBAR`; Ablauf in `kern.py`: `_doppelte_pruefen`,
  `_doppelt_markieren`, `_doppelt_aufheben`, `_doppelt_dienst`, `_nicht_doppelt`): dieselbe Rechnung zweimal (Anlass:
  Scan direkt in Paperless und über den Assistenten, der Altbestand übernahm das Paperless-Exemplar ein zweites Mal).
  Sicher dieselbe = gleiche Richtung, Betrag auf den Cent, gemeinsame feste Nummer (`referenzen` mit `fest`), Datum
  höchstens `DOPPELT_TAGE` auseinander (sonst Fälligkeit; ohne beides nie von selbst), gemeinsames Empfängerwort;
  verschiedene „Rechnungsnummer“-Eckdaten = zwei Rechnungen. Behalten (`_doppelt_vorrang`): bezahlt/teilweise,
  markiert/fehlt/erledigt/beleg, offen – dann Dokument vor Mail, nicht `altbestand`, früher `hochgeladen`; „keine“
  und „doppelt“ nie. Aussortiert wird nur `DOPPELT_AUSSORTIERBAR` (auch markiert/fehlt – sonst „Buchung fehlt“, weil
  die Buchung der behaltenen gehört). Am Doppel: `zahlung_doppelt` (von, zeit, hand, grund, titel, empfaenger, betrag,
  datum, aufgaben, notizen) – offene Zahlungsaufgaben und gleich lautende Aufgaben, die die behaltene auch hat
  (`logik.aufgaben_texte`), „hat_sich_erledigt“ mit Marke `mit_doppelt`, archiviert mit grund „doppelt“. Stand
  „doppelt“ in `rechnung_status` (nach einer gefundenen Zahlung, vor Vorschlägen und Markierungen; Felder
  `doppelt_von`, `doppelt_hand`, `doppelt_grund`, `doppelt_zeit`, in `zahlung_status` dazu `doppelt_zu` mit Stand der
  behaltenen). `_doppelte_pruefen` läuft am Anfang jedes `_abgleichen` (ohne Kontoauszüge aus `_abgleich_planen`),
  holt Doppel zurück, deren behaltene fehlt (oder im Kreis), und zeigt Ketten auf die, die bleibt. Der Abgleich nimmt
  Doppel nicht in `pruefen` und ihre Nummern nicht in `nummern`; `zahlungen_uebersicht` zählt sie in `doppelt`,
  `_kosten_belege` gibt sie nicht an peBs Kostenaufstellung (sonst zählten sie dort zweimal). Dienst `zahlung`:
  `doppelt` (id, von – folgt einer Kette, nie zu sich selbst, nicht für Einträge mit `zahlung`), `nicht_doppelt`
  (merkt `doppelt_nein`, höchstens `DOPPELT_NEIN_MAX`); „offen“ heißt bei einem Doppel `nicht_doppelt`, „bezahlt“ geht
  nicht. Wieder geöffnete Aufgabe mit `mit_doppelt` (`aufgabe_aendern`) hebt das Doppel ebenso auf. Karte: Gruppe
  „doppelt“ in `ZAHLUNGS_GRUPPEN` (zugeklappt, grau, 90 Tage), `DOPPELT_KNOPF`, `_doppeltWahlHtml`/`_doppeltKandidaten`
  (Zustand `_zDoppeltWahl`), `_doppelVon`, `_zGruppeVon`, `_doppeltInfoHtml`, Aktionen `z-doppelt-wahl|nein`,
  `z-doppelt`, `z-nicht-doppelt`, `z-doppelt-zeigen`. Testdaten mit mehreren Rechnungen brauchen eigene Nummern (sonst
  sind sie Doppel). Tests: `test_doppelte_rechnungen*`, `test_doppelt_im_stand` (logik), `test_doppel*` (kern).
- GiroCode ab 1.98.0 (Wunsch des Nutzers vom 27.12.2026: „Ja“ auf die Frage, die IBAN zu erfassen, damit jede Zahlung
  einen GiroCode zum Scannen in der Banking-App bekommt): `girocode.py` (ohne HA) – `im_text` (IBAN im Text: Länge je
  Land `LAENGE` (SEPA), Prüfziffer Mod 97; einzelne Leerzeichen erlaubt; bei DE/AT Lesefehler O→0, I/l→1 nur, wenn die
  Prüfziffer dann stimmt; `eigen` nach „Ihre IBAN“, „Ihr Konto“, „Zahlungspflichtiger“ u. Ä. im Satz davor
  (`_EIGEN`, `VOR_ZEICHEN`); `rang` 2 = „Bankverbindung“, „zahlbar“, „überweisen“, „Empfänger“ davor, 1 = „IBAN“;
  `name` aus „Kontoinhaber:“/„Empfänger:“ in der Nähe; `bic` nur außerhalb des EWR), `kennung` (= `finanzguru.kennung`
  in peBs Kontoauszüge, Test pinnt den Wert – ändert es sich dort, hier mitziehen), `epc_text` (EPC069-12: BCD, 002,
  UTF-8, SCT, BIC nur außerhalb `EWR`, Name ≤ 70, IBAN, „EUR12.30“ oder leer, Zweck-Code leer, RF-Referenz
  (`rf_gueltig`) oder Freitext ≤ 140, leere Felder am Ende weg, ≤ 331 Byte; ValueError mit Satz für die Karte) und
  `qr` (eigener Encoder: Fehlerkorrektur M, Byte-Modus, Version 1–13, Maske nach Strafpunkten; Zeilen aus „0“/„1“ ohne
  Rand). An 525 Texten (1–331 Byte, mit Umlauten) mit OpenCV (`QRCodeDetectorAruco`) gegengelesen; der einfache
  `QRCodeDetector` scheitert an einzelnen gültigen Masken. `tests/test_girocode.py` liest den Code selbst zurück
  (Formatbits, Zickzack, Reed-Solomon, Byte-Modus). Kern: `girocode(eid, iban)` (nur für `logik.zu_ueberweisen`; Text
  über `_giro_text` – Mail-Text bzw. `content` aus Paperless –, höchstens `KANDIDATEN_MAX` IBANs, je `_giro_pruefen`,
  eigene Konten fallen weg, bekannte zuerst; `iban` = gewählte oder eingetippte, falsch → `ok: false, eingabe: true`;
  Name: Kontoinhaber › erster Empfänger der Rechnung › Absender; Betrag `logik.offener_betrag`; Zweck „<zweck_name>
  <zweck>“ außer „Verwendungszweck“ und RF; QR im Executor). `_giro_pruefen` fragt `pebs_kontoauszuege.buchungen` mit
  `kennung` (ab Kontoauszüge 1.49.0 – nie die IBAN), dann mit `empfaenger` (`logik.empfaenger_suchwoerter`: die ersten
  zwei besonderen Wörter des Namens) und `richtung: aus` → art eigen | bekannt | anders (eigene Überweisungen an diesen
  Empfänger gingen an eine andere IBAN – Warnung) | neu | ungeprueft (älteres Kontoauszüge lehnt das Feld ab). Gespeichert
  wird keine IBAN, auch nicht eine eingetippte (Test prüft `kern.daten` und die Aufrufe). Websocket
  `pebs_assistent/girocode` (`eintrag`, `iban`; `_darf` wie die anderen). Karte: Knopf „GiroCode“ in `_zahlungKnoepfe`
  (offen/überfällig/teilweise, nicht bei Gutschriften), Kasten `_giroHtml` direkt darunter (Zustand `_giro` je Eintrag,
  `_giroHolen`, Aktionen `z-giro` – mit `data-wert` eine andere IBAN bzw. „neu“ = erneut –, `z-giro-eintippen`,
  `z-giro-hand`, `z-giro-bild`; Kopieren über `z-kopieren`; Eingabe in `_form["giro:<id>"]`), `giroSvg` (immer schwarz
  auf Weiß, 4 Module Rand), `giroPng` (Download wie die CSV der Steuer – in der App von Home Assistant kommt er nicht
  immer an), `GIRO_PRUEFUNG` (Kasten gut/–/muss/sollte), `zuUeberweisen`. Hilfe zugeklappt im Kasten („GiroCode – so
  geht's“: Scannen am PC/Tablet, Woher die IBAN kommt, Prüfung, Empfängerüberprüfung der Bank seit 9.10.2025) und unter
  „So funktioniert's“ im Reiter Zahlungen.
- Karte: Reiter `zahlungen` (`_zahlungenHtml`, Gruppen `ZAHLUNGS_GRUPPEN`, aufgeklappte Zeile `<Eintrag>:zahlung`
  mit `_dokHtml`/`_mailHtml` als Einbettung, Knöpfe `_zahlungKnoepfe` auch in der Zahlungsbox von Dokument und Mail).
  Kartentyp `custom:pebs-zahlungen-karte` (Klasse `PebsZahlungenKarte`, Option `nur_tab`): nur dieser Reiter, z. B.
  Ansicht „Zu überweisen“ im Dashboard Finanzen; ein eigener Typ, damit `posteingang.orte_laden` weiter die volle Karte
  des Assistenten als `ORT_ASSISTENT` findet – Links, die einen anderen Reiter bräuchten, öffnen den Assistenten
  (`_imAssistenten`).
- E-Mail-Postfach (`mails.py`, Klasse `Mailkorb` am Kern): eigene Liste in `.storage/pebs_assistent.mails`, Text je
  Mail in `<config>/pebs_assistent/mails/<id>.txt`; Kennungen `m…` (`mail_logik.ist_mail_id`), Dokumente `d…`.
  Zugang aus einer IMAP-Integration (Option `postfach` = `imap:<entry_id>`). `_dok` findet nur Dokumente, `_eintrag`
  auch Mails – nur für Aufgaben, Rückfragen und Vergleich; Ablage, Abschluss, Paperless und Zahlungsabgleich gelten
  nur für Dokumente; der Zahlungsabgleich ab 1.42.0 auch für Mails mit Zahlungsaufgabe (siehe oben). Wird ein Anhang als Dokument übernommen
  (`dok["aus_mail"]`), sieht dessen Auswertung die offenen Aufgaben der Mail (`aus_mail.aufgaben`), und nach dem
  Speichern blendet `aufgaben_uebergeben` sie an der Mail aus (`m["uebergeben"]`). Die Regeln für Claude stehen in
  `mail_logik.MAIL_ANLEITUNG` und kommen mit `offene_dokumente` (Feld `mail_anleitung`) – Änderungen dort brauchen
  kein neues Einfügen der Anweisung (die Arbeitsanweisung ist fast an der 20.000-Zeichen-Grenze: Mail-Regeln deshalb
  immer in `MAIL_ANLEITUNG`). Gebaut ab 1.20.0 (9.12.2026) auf Wunsch des Nutzers: alle eingehenden Mails auflisten,
  von Claude auswerten und beurteilen lassen, Ablage (Gmail-Label) vorschlagen, einer peBs-Integration zuordnen.
- Sofort-Start für Mails (`Mailkorb.sofort_ids`, Option `mail_claude`: sofort | 1 | 3 (Standard) | lauf): nachts
  (`MAIL_RUHE`, 22:00–06:30) kein eigener Lauf, und ab 1.21.2 auch nicht, wenn der nächste geplante Lauf
  (`kern._naechster_lauf`) innerhalb `MAIL_VOR_PLAN_S` (45 Minuten) kommt – der nimmt die Mails mit (Anlass: Sofort-Start
  um 06:30 und geplanter Lauf um 06:33 hätten dieselben Mails doppelt geholt). „Neu auswerten“ (`m["wunsch"]`) startet
  immer gleich. Test: `test_sofort_start_fuer_mails` in `tests/test_mails.py`.
- Websocket-Befehle ab 1.21.1: Kein Feld darf `id` heißen – das ist in Home Assistant die Nummer jeder
  Websocket-Nachricht; mit einem eigenen `id` scheiterte jeder Aufruf („expected str at 'id'“, die Mail-Liste der Karte
  blieb leer). Kennungen heißen deshalb `mail` (`pebs_assistent/mails`, `mail_text`, `aehnliche`), `eintrag` usw.
  `test_websocket_befehle_ohne_feld_id` (`tests/test_mails.py`) prüft die Felder aller Befehle (`tests/ha_attrappe.py`
  merkt sie sich in `ws_schema`). Neue Websocket-Befehle ebenso.
- Mails ab 1.24.0: `m["erledigt"]` (Zeitpunkt) nimmt eine Mail aus „Alle“ und aus der Warteschlange für Claude
  (`Mailkorb.wartet`; nur `wunsch` holt sie zurück); mit erledigt abgehakte Aufgaben tragen `mit_mail`, damit
  `wieder_oeffnen` genau sie zurückholt (von Hand geänderte verlieren die Marke). `loeschen`/`spam` verschieben über
  `postfach.verschieben` (Sonderordner `\Trash`/`\Junk`, `MOVE`, sonst COPY + `\Deleted` + UID EXPUNGE; bei Gmail über
  X-GM-MSGID aus „Alle Nachrichten“) und nehmen die Mail sofort aus der Liste (`_weg`). Spam-Prüfung: Felder `spam`,
  `spam_grund`, `abmelden_ok`, `abmelden_grund`, `spam_geprueft` in jeder Auswertung (`mail_logik.pruefung_pruefen`);
  ältere Auswertungen ohne `spam_geprueft` prüft „Claude prüfen lassen“ nach (`m["pruefen"]`, in `offene_dokumente`
  `nur_pruefen`, Antwort `pruefung` statt `auswertung`). Je Lauf nimmt Claude höchstens `MAIL_JE_LAUF` Mails – nur sie
  zählen in `gestartet` als gestartet (sonst blieben viele wartende nach zwei Starts liegen). Kopfangaben
  (`m["echtheit"]`, `m["abmelde_wege"]`, `m["liste_id"]`, Stand `kopf_v`) liest der Abruf mit; ältere Mails liest
  `Mailkorb.nachlesen` nach (je Abruf 25, vor dem Abholen durch Claude die fehlenden). Abmelden: Was anklickbar ist,
  entscheidet allein `mail_logik.abmelden_bewerten` (Absender bestätigt, Claude geprüft, saubere https-Adresse mit
  Bezug zum Absender); Ein-Klick nach RFC 8058 schickt `mails.abmelden_senden` (eigene Sitzung ohne Cookies, keine
  Weiterleitungen, vorher `oeffentliche_adresse`). Claude bekommt von Abmelde-Links nur die Domains, nie den Link.
  Abmeldungen und „Spam“ merkt `daten["abmeldungen"]` je Liste/Absender – spätere Post davon trägt `nach_abmeldung`.
- Gmail-Stand ab 1.25.0: Jeder Abruf (`postfach.abrufen` mit `pruefen`) sieht in derselben Sitzung nach, ob die Mails
  der Liste noch in „Alle Nachrichten“ liegen (`postfach.vorhanden_pruefen`: UID FETCH X-GM-MSGID je 200, fehlende
  über X-GM-MSGID unter neuer UID, im Papierkorb, im Spam – sonst `geloescht`; nur, wenn der gelesene Ordner `\All`
  ist). Ergebnis in `m["postfach_stand"]` (`status`, `geprueft`, `seit`; lesen mit `mail_logik.stand_im_postfach`,
  alte `im_postfach: False` gelten als `weg`). Genau nachgesehen wird bei neu fehlenden, von Hand (`grund` ≠
  „zeitplan“, außer bei endgültig gelöschten) und sonst alle `MAIL_GMAIL_NACHSEHEN_S`, höchstens
  `MAIL_GMAIL_MAX_SUCHEN` je Abruf. Fehlende Mails nehmen `wartet`/`ungeprueft` aus der Warteschlange für Claude (nur
  `wunsch` holt sie zurück); die Karte zeigt „In Gmail nicht zu öffnen, da …“ (`gmail_grund` aus
  `mail_logik.POSTFACH_GRUND`). `roh_holen` liest Anhänge auch aus Papierkorb und Spam.
- Abstellen ab 1.26.0: Jede Auswertung bzw. Prüfung hat `abstellen` (art, quelle, grund, schritte, geraet, app, name,
  link – geprüft in `mail_logik.abstellen_pruefen`: Link nur https zur Domain des Absenders oder seiner gültigen
  DKIM-Signatur) und `abstellen_geprueft` (bei Spam/Phishing immer); ohne sie zählt eine Mail als ungeprüft. Eigene
  Geräte: `mail_logik.GERAETE` (NAS über `synology_dsm`, FRITZ!Box über `fritz`, Home Assistant), an Claude als
  `mail_geraete` in `offene_dokumente`, in der Karte mit Link (`Mailkorb.geraete`, `_abstellen_karte`). `nas.py`:
  DSM-Web-API mit dem Konto der Synology-Integration (POST an `webapi/entry.cgi`, Fehlercodes in `nas.FEHLER`);
  Dienst `nas_berichte` liest die Berichtsprofile des Speicher-Analysators (`SYNO.Core.Report` list; an der echten
  NAS geprüft: `reports[]` mit `id` = Name, `profile_name`, `mail` (Liste), `enable_schedule`, `hour`, `minute`,
  `week_day`), `nas_bericht` schaltet (ab 1.27.0): `set` mit dem ganzen Profil außer `nas.NUR_LESEN` und genau einer
  Änderung, `delete` mit `id` (erst als Liste, bei Parameterfehler als Text), danach `list` zum Nachlesen.
- Ähnliche Mails ab 1.27.0: Websocket `pebs_assistent/aehnliche` (mail, art betreff|muster|absender, postfach,
  muster) → `Mailkorb.aehnliche` (Liste: gleicher Absender, `mail_logik.betreff_muster` bzw. ab 1.28.0 eigener
  Betreff mit „*“: `betreff_passt`, Gmail-Suchwörter aus `muster_woerter`; Gmail: `postfach.aehnliche_suchen`, nur
  lesend, mit subject:-Wörtern, ohne Mails der Liste). Ausführen über den Dienst `mail` mit `ids` und `postfach` ([{uid, gm_msgid}],
  Schlüssel `p<msgid>`, `kern._nur_postfach`): `ablegen` (`postfach.labels_setzen`, je 100 auf einmal), `loeschen`/
  `spam` (`postfach.verschieben`, jetzt mit `_echte_uids` und je 100), `erledigt`, `uebernehmen` (`_zuordnen_viele`).
- Alle in dieser Auswahl bearbeiten ab 1.75.0 (Anlass: der Nutzer suchte „Paket“ unter „Ungesehen“ und wollte mit
  den Treffern dasselbe tun wie bei „Ähnliche Mails“): Websocket `pebs_assistent/mails` mit `auswahl` liefert dazu
  `auswahl` (alle Treffer von Filter und Suche in Kurzform über `Mailkorb._auswahl_eintrag` – id, betreff, von, datum,
  erledigt, gesehen, nicht_in_gmail, `label` = Claudes Vorschlag solange nicht abgelegt, `abgelegt`; höchstens
  `MAIL_AEHNLICHE_MAX`) und `auswahl_max`. `pebs_assistent/mails_gmail` (suche, max) → `Mailkorb.gmail_suchen` →
  `postfach.gmail_suchen` (nur lesend, „Alle Nachrichten“ nötig wie bei `aehnliche_suchen`; Wörter aus
  `mail_logik.gmail_woerter`, je Wort in Anführungszeichen – Gmail nimmt sie wörtlich, ganze Wörter auch im Text; ohne
  Mails der Liste). Ausgeführt wird wie bei „Ähnliche Mails“ über den Dienst `mail` mit `ids`/`postfach` – kein neuer
  Dienst. Karte: `_mSammel` (aus = abgewählt, frage, gmail …), `_mSammelHtml` (Kasten `.sammel.m-sammel`, nur mit
  Suche oder Filter ≠ „Alle“ – `_mSammelMoeglich`; Gmail nur mit Suchwort und „Alle“ – `_mSammelGmailMoeglich`),
  Label/Archivieren/Ziel in `_mailWahl["*auswahl"]` (dieselben Felder `m-label`, `m-archiv`, `m-ziel` wie in der Mail),
  `_mSammelKnoepfeNeu` (Abwählen und Label-Tippen ohne Neuzeichnen), `_mSammelNeu` (Suche/Filter geändert: alles
  wieder angehakt), Aktionen `msammel-auf|zu|alle|frage|nein|ja`, Hilfe zugeklappt im Kasten und in „So
  funktioniert's“. Tests: `test_auswahl_der_suche_und_gmail`, `test_gmail_suchen_imap`, `test_gmail_woerter`.
- Mehrere Mails markieren ab 1.80.0 (nur Karte; Dienst `mail` mit `ids`, je Aktion höchstens `MARK_MAX` = 300):
  Kästchen `data-mmark` neben (nicht in) `button.d-kopf`, Zustand `_mMark` (ids, auf ablegen|mehr, frage, abhaken,
  erledigt), Leiste `_mMarkHtml` (`.mm-leiste`, sticky unten **nach** der Liste – so verrutscht beim Ankreuzen nichts;
  die Aktionen `mmark-…` löschen `_klick`, weil die Leiste ihre Höhe ändert). `_mMarkPruefen` nach jedem Laden: Kreuze
  gelten nur für Mails, die in der Liste zu sehen sind. „Wie Claude vorschlägt“ ruft `ablegen` je Label einmal auf.
  Label/Archivieren/Ziel in `_mailWahl["*mark"]`. Solange `_mSammel` offen ist, keine Kästchen.
- Mehrere Dokumente markieren ab 1.82.0 – wie bei den Mails: Kästchen `data-dmark`, Zustand `_dMark` (ids, auf
  ablegen|mehr, frage, abhaken, abschliessen), Leiste `_dMarkHtml` (`.mm-leiste`), Aktionen `dmark-…`, Ausführen in
  `_dMarkAusfuehren`, Ordner in `_form["ablage:*dmark"]` (dasselbe Ordnerfeld wie im Dokument, Kennung `*dmark`).
  `_dMarkPruefen` bei jedem Zeichnen: Kreuze gelten nur für sichtbare Dokumente (`_gefiltertSicht`, `DOK_MARK_MAX`).
  Solange „Alle einsortieren“ oder „nichts zu tun“ oben aufgeklappt ist (`_dMarkAus`), keine Kästchen. Kern:
  `ablegen` mit `ids` und `ordner` (alle in diesen Ordner, auch einsortierte) bzw. `zurueck`; `person`, `wiederholen`,
  `entfernen` mit `ids` über `_viele` (Antwort ok, anzahl, ids, fehler [{id, titel, fehler}]), höchstens `MAX_SAMMEL`;
  `neu_auswerten` nimmt jetzt ebenso viele (bis 1.81: 20). Neue Aktionen am Dokument auch in die Leiste aufnehmen
  (Wunsch des Nutzers: dieselben Möglichkeiten für mehrere). Test: `test_mehrere_dokumente_auf_einmal`.
- Suchfelder behalten den Fokus ab 1.75.0 (Anlass: auf dem Tablet des Nutzers verschwand nach jedem Buchstaben die
  Schreibmarke – `_render` ersetzte mit innerHTML auch das Feld, das neue bekam den Fokus nur per `focus()`, und die
  Tastatur ging zu): `_render` setzt über `_einsetzen` ein – ist ein Feld mit `data-feld-bleibt` ausgewählt, bleiben es
  und seine Vorfahren stehen, nur alles daneben wird ersetzt (Merkmale übernommen, nie `value`; bei eigenen Elementen
  wie `ha-card` nichts entfernt); passt der Aufbau nicht, wie bisher. Solche Felder (`mail-suche`, `suche`) verdrahtet
  `_verdrahten` nur einmal (`__pebsSuche`, auch der allgemeine blur-Hörer `__pebsBlur`), das ✕ steht immer da und wird
  beim Tippen nur ein- und ausgeblendet. `_renderSchonend` zeichnet bei solchen Feldern neu (bei anderen weiter erst
  nach dem Verlassen), `_sucheZeichnen` wählt das Feld nur neu aus, wenn es doch ersetzt wurde. Neue Suchfelder
  ebenso bauen. Prüfen lässt sich das nur im Browser: dasselbe Element nach der Suche (nicht nur `activeElement`).
- Integrationen mit eigener Mail-Auswertung: `const.MAIL_ZIELE` (derzeit Dexcom: ab 1.41.0
  `pebs_medikamente.dexcom_mails_uebernehmen` – den Dienst gibt es nur, solange der Dexcom-Teil von peBs Medikamente
  läuft –, sonst `frueher` `dexcom_bestand.mails_uebernehmen` der früheren Integration peBs Dexcom Sensorbestand;
  `Mailkorb.mail_dienst` wählt; Aufruf mit `{"mails": [{uid, datum, von, betreff, text, id}]}` → `{"mails": {uid: {typ,
  text}}}`), Regel in `mail_logik.MAIL_REGELN`. Dexcom ruft `pebs_assistent.mails_abrufen` (Knopf „Mails holen“) und
  `pebs_assistent.postfach_lesen` (alles neu lesen nach geänderter Erkennung) auf – ändern sich Dienste, Felder oder
  Antworten, in peBs Medikamente (Repo peBs-ha-medikamenten-verwaltung-einnahmeplan, `dexcom/kern.py`, Quelle
  „assistent“) mitziehen. Dexcom bekommt den Text in der Textart
  „einfach“ (`MAIL_ZIELE[…]["textart"]`, `postfach_lesen` mit `textart`): `mail_logik.text_einfach` ist eine Kopie von
  Dexcoms `mail._text_aus` (in peBs Medikamente `dexcom/mail.py`) und muss gleich bleiben, sonst erkennt Dexcom Mails anders als beim eigenen Abruf.
- Paperless aufräumen ab 1.33.0: `paperless_liste` (`ohne` korrespondent|dokumenttyp|tags oder `ids`, Seiten nach
  Kennung über `Paperless.liste`, Textanfang `logik.textanfang` + `maskieren`, `namen` über `Paperless.uebersicht`)
  und `paperless_aendern` (Namen über `_name_id`, neu nur mit `anlegen` und „Automatisch“; ohne `ueberschreiben`
  bleibt anders Eingetragenes; Antwort mit `vorher`/`nachher`; `entfernen` leert). Beide in `NUR_ADMIN`, für
  Claude im Chat (z. B. ein an Claude geteilter Befund aus peBs Paperless-Ordnung von peBs Strom & Wasser) –
  bewusst nicht in `aufgabe.md` und nicht in der Arbeitsanweisung der geplanten Aufgabe.
  Ab 1.34.0 dazu `paperless_titel` (`kern._paperless_titel`, Eingabe über `logik.titel_paare`: Objekt Kennung →
  Titel, Liste mit dokument/paperless_id und titel oder JSON-Text; Titel über `logik.paperless_titel`) – ebenfalls in
  `NUR_ADMIN` und nicht in `aufgabe.md`. Für „Titel sieht aus wie ein Dateiname“: Kennungen aus
  `pebs_strom_wasser.daten` mit `bereich: ordnung` (je Befund `dokumente`, ab Strom & Wasser 1.12.0).
- Paperless aufräumen lassen ab 1.39.0: Regeln ohne HA in `paperless_regeln.py` (Texte für Claude `anleitung`,
  Teilaufträge, `plan_pruefen`, `aenderung_berechnen`, `rueckgaengig_berechnen`, `doppel_werte`), Ablauf in
  `aufraeumen.py` (Klasse `Aufraeumen` am Kern als `aufraeumen`): Dienst `paperless_auftrag` (neu, rueckgaengig,
  uebernehmen, verwerfen; `NUR_ADMIN`) legt den Auftrag als Frage an (`frage_werte`, `frage_holen`, `auftrag_neu` –
  dieselben Wege wie `frage`), je Teil eine Rückfrage mit `paperless` (was, dokumente, gruppen, teil, teile).
  `_offene_auftraege` hängt `paperless_auftrag` an (`Aufraeumen.kontext`; nichts mehr offen → ohne Claude „Schon
  erledigt“), `_auftrag_speichern_pruefen` prüft das Feld `paperless` (Fehler zurück an Claude, beim zweiten Versuch
  wird übernommen, was passt) und trägt im Hintergrund ein (`ausfuehren`; Ergebnis in `paperless_ergebnis` mit
  `merken` je Dokument für Rückgängig). Claude braucht dafür keinen neuen Dienst – nur `offene_auftraege` und
  `auftrag_speichern`; die Regeln kommen mit den Daten (`anleitung`), in der Arbeitsanweisung steht nur ein Satz in
  Schritt 4. Ereignis `pebs_assistent_paperless_geaendert` nach jeder Änderung (`ordnung_kern` prüft dann neu);
  die Karte in Strom & Wasser liest Aufträge und Ergebnisse über `pebs_assistent/fragen` (Schlüssel `pl-<Befund>`).
  Ändern sich Dienst, Felder oder Ergebnis, im Repo peBs-ha-strom-wasser-analysen (Karte Paperless-Ordnung,
  `koordinator.py`) mitziehen.
  Doppel löschen ab 1.100.2 (Anlass: „Übernehmen“ zeigte ✓, gelöscht wurde nichts – `_doppel_loeschen` ließ alles aus,
  was der Assistent führt, und seit dem Altbestand führt er fast alles): Führt er auch das behaltene Dokument, geht die
  Kopie in den Papierkorb und ihr Eintrag über `_aus_liste` weg (`_eintraege_weg`; Abschrift ohne `zahlung` in
  `daten["doppel_entfernt"]`, höchstens `DOPPEL_MERKEN`, `_eintraege_zurueck` bei Rückgängig); die Drive-Datei bleibt.
  `_haelt_fest` nennt, was dagegen spricht. Ein Fehlschlag setzt `v["fehler"]` und lässt den Vorschlag offen, die Antwort
  ist `ok: false` mit `fehler`, wenn gar nichts ging. `fehlgeschlagene_oeffnen` öffnet beim Laden die früher
  fälschlich abgehakten. Tests: `test_doppel_die_der_assistent_fuehrt`, `test_doppel_bleibt_offen`.
- Nebeneinander ab 1.120.0 (Wünsche des Nutzers vom 2.1.2027; nicht zurückdrehen):
  - Mögliche Doppel: Doppelpfeil rechts, beide Dokumente, Tipp auf „Dieses behalten“ entscheidet ohne Rückfrage, dafür
    „Rückgängig“ in der Meldung. Karte Paperless-Ordnung: `_plPaarHtml`, `_plPaareOhne` (Gruppen ohne Vorschlag),
    `_plBehalten`, `_plPaarZurueck`. Die Vorschau gehört der Karte des Assistenten: `_ploEinsetzen` gibt `vorschau`
    (stil, pfad, einsetzen) mit, `_entDoksEinsetzen` füllt auch die Plätze in `_plo.shadowRoot`.
  - Dienst `paperless_auftrag`: `uebernehmen` mit `behalten` (die andere Seite; Claudes Wahl steht in `urspruenglich`),
    `doppel` (Gruppe ohne Vorschlag), `rueckgaengig` mit `vorschlag` (nur dieses, danach wieder offen).
  - Führt der Assistent nur die Kopie, zieht ihr Eintrag auf das behaltene Dokument um (`_umziehen`, `umgezogen`); vorher
    brach „Übernehmen“ mit „führt der peBs Assistent, … nicht“ ab. Offene Aufgaben halten dann nicht mehr auf.
  - Zoom: `_fingerZoom` (touchstart/-move, Strg + Mausrad), `_zoomUm` hält den Punkt unter den Fingern, `_pdfSchaerfen`
    tauscht die Seiten an Ort und Stelle; höchstens `DOK_PIXEL_MAX` Pixel je Seite. `c.rollt` merkt die Stelle.
  - Drucken: Karte zeichnet A4 mit 300 dpi (`_druckSeite`), `POST /api/pebs_assistent/drucken` je Seite, `drucken.py`
    spricht IPP selbst (Print-Job mit image/jpeg). Der Drucker kommt aus den Einträgen der Integration `ipp`.
    Schwarzweiß ist Voreinstellung. Ohne Drucker in Home Assistant steht der Grund am Knopf.
  - Tests: `test_doppel_eintrag_zieht_um_und_wahl`, `test_doppel_ohne_vorschlag`, `tests/test_drucken.py`,
    `tests/browser_doppel.py`.
- Neue Tags von selbst ab 1.104.0 (Wunsch des Nutzers vom 29.12.2026, Anlass: Bon mit Bier und Lotto, Claude schrieb nur
  „Einen Tag für Lotto gibt es nicht“): `paperless_regeln.tag_selbst` (nichts Ähnliches vorhanden) → `Aufraeumen._tags_selbst`
  legt an und setzt; Vorschlag dann `erledigt`, `von_selbst`. Bei Ähnlichem bleibt es beim „Übernehmen“. Dokumenttypen
  weiter nur als Vorschlag. Regeln für Claude: `_NEUE_TAGS`. Die geplante Aufgabe
  „Paperless – Tags vergeben“ darf seit 29.12.2026 ebenfalls Themen-Tags anlegen, ohne Obergrenze (Freigabe des Nutzers).
- Paperless-Ordnung ab 1.105.0 (vorher in peBs Strom & Wasser bis 1.34; Wunsch des Nutzers vom 29.12.2026). Seine Regeln,
  nicht zurückdrehen: In der Paperless-Ansicht gibt es NICHTS zu entscheiden – keine Knöpfe, nur Zahlen, „Gerade in Arbeit“
  (blinkt) und die Liste der Importe. Claude räumt von selbst auf. Solange an einem Dokument gearbeitet wird, ist es keine
  Frage. Nur was Claude nicht klären konnte, kommt als Frage unter „Zu tun“ › „Paperless aufräumen“; alles andere gleich unter
  „Erledigt“. Ein Dokument im Posteingang steht nur dort, mit allem, was fehlt, auch dem Titel (`ordnung.analysieren`: `rest`).
  Beides gehört in EINE Integration, weil das eine ohne das andere keinen Sinn hat.
  - `ordnung.py`/`zusammenfuehren.py` (früher `aufraeumen.py` dort) = Befunde bzw. Schreiben in Paperless, unverändert
    übernommen; `hinweise.py` gleich wie in den anderen peBs-Integrationen. `ordnung_ablauf.py` (ohne HA): `faellig` (was
    Claude jetzt bekommt, je Dokument und Befund einmal, höchstens `AUTO_JE_TAG`), `teilen` (Fragen | in Arbeit), `fertig`.
  - `ordnung_kern.py` (`kern.ordnung`, Store `pebs_assistent.ordnung`): `pruefen` → `_abschliessen` („So lassen“ gilt sofort,
    außer im Posteingang; Fertiges gilt als gelesen) → `_rechnen` → `_selbst` (Aufträge mit `auto: True`, zählen nicht als
    Frage an Claude). Anstoß: Ereignis, Zähler des Posteingangs, `_takt` alle 5 Minuten, solange etwas läuft, sonst 6 Stunden.
    `_umziehen` holt einmal die Angaben aus dem Speicher von peBs Strom & Wasser.
  - Karte `pebs-paperless-ordnung-karte.js`: eigener Tab = nur ansehen; mit `teil: "aufgaben"` baut die Karte des Assistenten
    sie in „Zu tun“ ein (`_ploHtml`, `_ploEinsetzen` – ein Element, das das Neuzeichnen übersteht). Sprung `?pebs=paperless`.
    Zahl: `zaehler().paperless_offen`, Sensor-Attribut `paperless_offen` (peBs Menü-Zahlen zählt es unter „Zu tun“).
  - Tests: `test_ordnung_ablauf.py`, `test_ordnung*.py`, `test_unbenutzt.py`, `test_zusammenfuehren.py`.
- Fertiges schließt sich selbst ab, ab 1.105.0 egal wie alt (`ALT_TAGE` 0; vorher 90 Tage) – derselbe Wunsch.
- Von Hand zuordnen ab 1.44.0: `paperless_auftrag` mit aktion `zuordnen` (`Aufraeumen._zuordnen`; was korrespondent|
  dokumenttyp, `dokumente`, Feld `korrespondent` bzw. `dokumenttyp` = „#Kennung“ aus der Liste oder Name – gefunden
  über `logik.name_finden`, neu nur mit `anlegen` und „Automatisch“ –, dazu herkunft/schluessel wie bei `neu`). Kein
  Claude: `_eintragen` wie bei Aufträgen (nichts überschreiben, `merken` für Rückgängig), dann ein eigener Auftrag mit
  `hand: true`, status beantwortet und schon gelesen (Text `paperless_regeln.hand_text`, Meldung `hand_meldung`) –
  nur wenn etwas geändert, angelegt oder fehlgeschlagen ist; nur Übersprungenes gibt `ok: false` ohne Eintrag.
  Antwort: ok, anzahl, name, text, angelegt, geaendert (Kennungen), uebersprungen, auftrag, frage, bei ok false
  `fehler`. Ereignis wie oben. Die Karte des Assistenten blendet `hand`-Einträge in „Zu tun“ aus (`_rfEintraege`).
  Die Namen für die Auswahl holt die Karte Paperless-Ordnung über `paperless_liste` mit `namen: true`. Ändern sich
  Felder oder Antwort, in peBs Strom & Wasser (Karte, „Von Hand zuordnen“) mitziehen.
- Termine im Kalender ab 1.60.0 (`termin_logik.py` als `TL` – ohne HA: `wunsch_erkannt`, `suche_pruefen`,
  `aenderungen_pruefen`, `aus_google`, `aendern_grund`, `neue_zeiten`, `zeiten_text`/`zeiten_iso`, `ergebnisse_merken`,
  `TERMINE_ANLEITUNG`; `termine.py` – Klasse `Termine` am Kern als `termine`, `GoogleKalender` für die Google Calendar
  API): Kalender = Entitäten der Plattform `google` (über die Einträge der Google-Integration, `calendar_id` vom
  Entitätsobjekt aus `hass.data["calendar"]`), Anfragen mit einer eigenen `OAuth2Session` auf deren Eintrag (Home
  Assistant kann Google-Termine nur anlegen und löschen – supported_features 3 –, nicht verschieben). Freigaben
  (accessRole) aus `users/me/calendarList`, höchstens stündlich (`status()` liest sie im Hintergrund nach, ein Versuch je
  Stunde). Claude bekommt keinen neuen Dienst: Suche über `offene_auftraege` mit `termine` (holt keine Rückfragen ab),
  Änderungen im Feld `termine` von `auftrag_speichern` (`_auftrag_speichern_pruefen`: erst Antwort prüfen, dann
  `termine.aendern`, Fehler einmal an Claude zurück – schon Verschobenes bleibt in `a["termine"]` –, nach dem Speichern
  `termine.nach_antwort`: Ergebnisse merken, Aufgabe abhaken mit Marke `mit_termin`). Regeln kommen als
  `termine_anleitung` (+ `termine_kalender`) mit `offene_auftraege`; in der Arbeitsanweisung steht nur die Ausnahme in
  „Für alle Rückfragen“ (sie ist an der 20.000-Zeichen-Grenze). Verschoben wird nur, wenn die Frage es verlangt
  (`wunsch_erkannt`), nur einzelne eigene Termine ohne Gäste in Kalendern mit owner/writer (`aendern_grund`), mit
  `sendUpdates=none`; gleiche Zeiten = „schon_so“ (nichts geändert). Rückgängig: `auftrag` mit `aktion: termin_zurueck`
  und `nr` (nur, wenn der Termin noch auf `nachher` steht; öffnet eine mit `mit_termin` abgehakte Aufgabe wieder).
  Optionen `termine` (an/aus) und `termine_aus` (abgewählte Kalender), Karte: `_termineHtml` unter der Antwort,
  `_termineEinstellungHtml`. Tests: `tests/test_termine.py` mit `kalender_quelle`/`api_quelle` statt Google.
- Steuer ab 1.66.0 (`steuer_logik.py` als `SL` – ohne HA: `steuer_pruefen`, `bereich_sauber` (Synonyme), `wirksam`
  (Quelle: `steuer_hand` › `auswertung.steuer` mit `steuer_von` auswertung|rueckfrage|nachtrag › Notlösung `aus_aufgabe`
  aus einer Aufgabe „… für die Steuererklärung vormerken“), `nur_vormerken`, `steuerjahr` (hand › Bescheinigung/Bescheid
  nach Claude › Zahltag, bei Vorsorge in den 10 Tagen um den Jahreswechsel Claudes Jahr › Claude › Fälligkeit/Datum;
  von Hand ohne Jahr nimmt `jahr_auto`), `eintrag_bauen`, `jahre` (Bereiche mit Summen, `fehlend` = Bescheinigungen des
  Vorjahres, die fehlen), `uebersicht` (für Claude), `behalten`, `STEUER_ANLEITUNG`). Kern: `_steuer_eintrag`,
  `steuer_liste` (ohne Doppel, ohne Mails mit übernommenem Dokument, ohne Spam), `steuer_anzeige` (`ergebnis()["steuer"]`
  und je Dokument `steuer`), `_steuer_aufgaben_schliessen` (nur-Vormerken-Aufgaben → „hat_sich_erledigt“, Marke
  `mit_steuer`), `_steuer_umstellen` (einmal beim Laden, `daten["steuer"]["umstellung"]`), Dienste `steuer` (Karte)
  und `steuer_nachtragen` (NUR_ADMIN, nicht in `aufgabe.md`). Claude bekommt keinen neuen Dienst: Feld `steuer` in
  `auswertung_speichern` (fehlt es, Hinweis und ein früherer Eintrag bleibt; Mails nur, wenn die Mail selbst der Beleg
  ist – `mail_logik.MAIL_ANLEITUNG`) und in `auftrag_speichern`; Regeln als `steuer_anleitung` (Schritt 2r und die Zeile
  unter „Speichern“ in Schritt 4 verweisen nur darauf – die Arbeitsanweisung steht bei 19.989 von 20.000 Zeichen).
  Paperless: Tag `STEUER_TAG` und Feld `STEUER_FELD` (`Paperless.felder`/`feld_anlegen`/`steuer_setzen` – PATCH mit der
  ganzen Feldliste, Paperless ersetzt sie) über `_steuer_planen` (nach Auswertung, Dienst, Rückfrage, Nachtrag; im Takt
  höchstens `STEUER_JE_TAKT`) → `_steuer_abgleichen` unter `_tag_sperre`; Stand in `dok["steuer_paperless"]` (tag,
  tag_vorher, jahr, feld, fehler, versuche – nach 5 Fehlern erst nach einer Änderung wieder; ab 1.66.1 setzt nur
  `_steuer_planen(ids)` nach einer Änderung `versuche` zurück, der Takt nicht). Zurückgenommen wird nur,
  was der Assistent gesetzt hat. Aufbewahren: `SL.behalten` hält Dokumente (Takt) und Mails (`Mailkorb.behalten`) bis Ende
  des übernächsten Jahres nach dem Steuerjahr. Karte: Reiter `steuer` (`_steuerHtml`, `_steuerZeileHtml` mit Schlüssel
  `<Eintrag>:steuer:<Posten>` und `_dokHtml`-Einbettung, `_steuerBoxHtml` unter „Für“, Formular `_steuerFormHtml` an genau
  einem Ort `_steuerForm.ort`, gelesen mit `_steuerFormLesen` im Formular des Knopfs; `_steuerText`, `_steuerCsv`), Hilfe
  „So funktioniert's“ im Reiter und „Steuer – so geht's“ im Kasten. Tests: `tests/test_steuer.py`.
- peBs-Verbund ab 1.69.0 (Beschreibung für alle Repos: `docs/verbund.md`): Der Assistent ist die Zentrale für
  Meldungen, Aufgaben und Fragen aller peBs-Integrationen. `verbund_logik.py` (ohne HA: `bezuege_sauber`, `stark`,
  `gleiche_sache` – nie in derselben Integration; gleiches `thema` + gemeinsamer starker Bezug, „eintrag:<Schlüssel>“
  oder bestätigtes Paar in `daten["verbund"]["links"]` –, `verwandt`, `status_text`, `kurz`, `zusammenlegen`),
  `verbund.py` (Klasse `Verbund` am Kern als `verbund`: holt `<domain>.verbund_eintraege` nach dem Ereignis
  `pebs_verbund_geaendert`, 75 s nach dem Start und alle `VERBUND_HOLEN_S`; Dienst `verbund_status` → gleiche Sache in
  anderen Integrationen über deren `verbund_status`, `fragen_schliessen` (offene Rückfragen abbrechen, beantwortete
  gelesen – ohne `_ausser`), `familienaufgaben.verbund_status` mit `verweis`; Verlauf `daten["verbund"]["log"]`;
  Dienst `zusammenhang` (NUR_ANTWORT, für den Baustein `PebsVerbund` in allen Karten) → je `ref` anzahl, kurz,
  erledigt, mit `voll` gruppen: verwandte Einträge, `verbund_suchen` aller Integrationen (ein Aufruf je Domain,
  `VERBUND_SUCHEN_S` gemerkt), eigene Dokumente/Mails (`_intern_suchen`: paperless, buchung über `_zahlung_ids`,
  Nummern in Titel/Eckdaten/Zusammenfassung), Claude-Fragen, Aufgaben (`familienaufgaben.verweise`). Links:
  `link.karte` + `parameter` → `_pfad` mit dem ersten Dashboard, das den Kartentyp zeigt (`_orte_laden`,
  `VERBUND_ORTE_S`). Abhaken durch Claude läuft über `erledigen`/`eintrag_erledigt` (ab 1.68.0, siehe dort) – die
  Integration meldet es wie eine eigene Antwort an `verbund_status`. Karte: Baustein `PebsVerbund`
  nach „Weitergeben“ (gleich in allen peBs-Karten), `_verbundHtml` in den Einstellungen, Hilfe „Wichtig zu wissen“.
  Tests: `tests/test_verbund.py` (erfundene Integrationen). Neue Integrationen im Verbund: in `docs/verbund.md` unter
  „Stand der Integrationen“ nachtragen.
  Ab 1.72.0: `zusammenhang` folgt `eintrag:<Schlüssel>` zum Ursprung (`_urspruenge`, `_such_bezuege` – gesucht wird mit
  dessen Bezügen, Claude-Fragen des Ursprungs dazu), findet Einträge auch nur über `schluessel` und setzt für eigene
  Dokumente/Mails die Bezüge selbst ein (`_eigene_bezuege`: dokument/mail, paperless, buchung aus `_zahlung_ids`,
  rechnungsnr/vertragsnr aus `logik.rechnung_oder_aufgabe`); `verbund_status` schließt auch Fragen und Aufgaben der
  Einträge, an die es weitergeht. Karte: `_verbundZeile(art, e)` unter `_auswertungWg`/`_mailWg` (Schlüssel wie in
  „Weitergeben“: `dok:<id>` bzw. `mail:<id>`). Tests: `test_weitergegeben_schliesst_auch_deren_fragen_und_aufgaben`,
  `test_zusammenhang_folgt_dem_ursprung_und_eigenen_dokumenten`.
  Ab 1.72.2 findet `_urspruenge` hinter `eintrag:<Schlüssel>` auch Dokumente/Mails des Assistenten
  (`_eigene_schluessel`: `verbund_logik.wg_schluessel(NAME, "dok:<id>"/"mail:<id>")` = PebsWeitergeben.schluessel) –
  eine Aufgabe aus „Als Aufgabe“ an einem Dokument zeigt das Dokument und dessen Buchung. Test:
  `test_aufgabe_aus_einem_dokument_zeigt_das_dokument`.
  Ab 1.72.3 zählt die Regel „gleiches Thema + starker Bezug“ nur, wenn beide Daten (`datum`) höchstens
  `verbund_logik.GLEICH_TAGE` auseinander liegen (fehlt eins, wie bisher) – zwei Beitragserhöhungen desselben Vertrags in
  verschiedenen Jahren sind zwei Sachen. Test: `test_gleiche_sache_nur_zur_selben_zeit`.
  Ab 1.73.0 (Karte): `_entVerbundHtml(a, e)` unter jedem nicht verworfenen Eintrag in „Zu entscheiden“ (nach
  `_entDetailsHtml`) – `PebsVerbund.html` mit herkunft = Domain der Integration, id = Kennung des Eintrags, Bezüge aus
  `e.bezuege` (neues, freiwilliges Feld in `assistent_offen`, README) und `paperless_id`/`dokument`. Nutzer von
  `bezuege`: Fahrtenbuch ab 1.15.0 (`buchung:`, `paperless:`), Kostenaufstellung ab 1.11.0. Hilfe „Wichtig zu wissen“
  und „So funktioniert's“ (Zu tun).
  Ab 1.73.1: `zusammenhang` nimmt je Eintrag und Integration einen Treffer (gleiche `art` + `id`) nur einmal – sonst
  stand z. B. „Kosten: …“ dreimal unter einem Dokument (über `dokument:`, `paperless:` und `buchung:`). Test:
  `test_derselbe_treffer_ueber_mehrere_bezuege_nur_einmal`.
  Ab 1.73.3: `_entVerbundHtml` gibt `e.schluessel` (freiwillig, Schlüssel aus „Weitergeben“ der Integration) an
  `PebsVerbund` weiter und zeigt die Zeile auch ohne Bezüge – Nutzer: peBs FRITZ!Box-Infos ab 1.5.0.
  Ab 1.73.2: `VL.buendeln` – ab `BUENDELN_AB` Treffern einer Integration mit gleichem Titel eine Zeile (Anzahl, Zeitraum,
  Summe, Link des neuesten; `anzahl` zählt in `kurz`/`anzahl` mit). Anlass: unter einem Hinweis zur Beitragserhöhung
  stand jede Zahlung des Vertrags einzeln aus der Kostenaufstellung. Test: `test_gleiche_treffer_als_eine_zeile`.
- Verteilung ab 1.85.0 („Verarbeitet und weitergeleitet an“; Wunsch des Nutzers: beim Kontrollieren der Importe sehen,
  wohin ein Dokument überall ging – der Assistent als zentrale Anlaufstelle): Dienst `verteilung` (`Verbund.verteilung`,
  nur Antwort, `id`) → `ziele` (je Integration name, status ok|hinweis|fehler|laeuft, text, orte [{titel, text, pfad}];
  Regeln `verbund_logik.verteilung`), `eigen` (Reiter Zahlungen/Steuer/Rezepte), `paperless`, `drive`, `stumm`
  (Integrationen ohne Antwort). Zählt nur Treffer an genau diesem Dokument (`dokument:`/`paperless:`; bei peBs
  Kontoauszüge auch die zugeordnete `buchung:`), nie Verwandtes. Gefragt wird `<domain>.verbund_dokumente` (nur Bereich,
  für Integrationen mit Gehalts- oder Gesundheitsdaten; Aufbau in `docs/verbund.md`), sonst `verbund_suchen`. Eine
  Weitergabe „ok“ ohne Treffer wird `hinweis` (`NICHT_GEFUNDEN`). Karte: `_verteilungHtml`/`_verteilungHolen` (vor „Für“;
  ersetzt `_weiterHtml`). „Weiterleiten an …?“ (Wunsch des Nutzers: sicher = automatisch, unsicher = fragen):
  `logik.ziele_aufteilen` – `ziel_unsicher` der Auswertung (Regel am Ende von `AUFGABEN_ANLEITUNG`) und bei `sicherheit`
  „niedrig“ alle Ziele, außer Fahrtenbuch (schlägt nur vor) und `ziel_hinweis`. Je Frage eine Aufgabe mit `system`
  „weiterleiten“ und `ziel` (zählt damit unter „Zu tun“); erledigt = ja, ohne Tun = nein, Stand in `dok["ziele_antwort"]`
  (gilt auch nach „Neu auswerten“). Dienst `weiterleiten` (id, ziel) gibt von Hand weiter. Nimmt eine neue Integration Dokumente an, dort `verbund_suchen` oder `verbund_dokumente`
  anbieten – dann erscheint sie von selbst. Tests: `test_verteilung_*`.
- Korrigieren ab 1.88.0 (Wunsch des Nutzers: alles automatisch Verarbeitete im Dokument ansehen und dort mit einem Knopf
  zurücknehmen, ändern oder einer anderen Integration geben – mit ALLEN peBs-Integrationen als Ziel): Vertrag
  `<domain>.verbund_korrektur` in `docs/verbund.md`, Punkt 9. `Verbund._korrekturen` fragt je Integration `stand`, setzt
  die Posten über `verbund_logik.posten_einsetzen` als `korrektur` an die Orte und liefert `moeglich` (für „Gehört auch
  zu“). Dienst `korrigieren` (NUR_ADMIN; id, domain, aktion weg|zurueck|aendern|annehmen, eintrag, wert). Bei den Zielen
  aus `ZIELE_AUSWERTUNG` merkt `post.nicht_weiterleiten` das „nein“ in `ziele_antwort`. `annehmen` mit „lesen“ setzt
  `dok["ziel_wunsch"]` und wertet neu aus; Claude bekommt ihn als `wunsch` (Regel am Ende von `AUFGABEN_ANLEITUNG`).
  Ohne eigenen Dienst: Kontoauszüge („Falsche Zahlung“ → `zahlung` loesen) und Steuer (`domain` = Assistent, `eintrag`
  „steuer“). Karte: `_korrekturHtml`, `_korrekturWahl`, `_korrigieren`. Tests: `tests/test_korrigieren.py`.
- Geräte ab 1.88.0: Feld `geraete` der Auswertung (`logik.geraete_pruefen`, Regeln `logik.GERAETE_ANLEITUNG`, kommen mit
  `offene_dokumente` als `geraete_anleitung` – nur, wenn es `pebs_geraeteverwaltung.geraete_erkannt` gibt; Schritt 2u
  verweist nur darauf). `kern._geraete_melden` gibt sie nach der Auswertung dorthin (Stand `dok["geraete_stand"]`, der
  Takt wiederholt bis `GERAETE_VERSUCHE`); ob es das Gerät schon gibt, entscheidet allein die Geräteverwaltung
  (`erkannt.py`): anlegen, verknüpfen oder über „Zu entscheiden“ fragen. Ältere Dokumente werden nicht nachgemeldet.
- Chat-Archiv ab 1.100.0 (Wunsch des Nutzers, 28.12.2026: er schließt Chatfenster gleich, arbeitet nur am Tablet – dort
  lässt sich in der Claude-App nicht archivieren – und will trotzdem alles nachlesen können, vollständig, automatisch nach
  jeder Nachricht): Regeln ohne HA in `chat_logik.py` (`kennung_sauber`, `eintraege_sauber` – rolle nutzer|claude|hinweis,
  auch role/content und JSON-Text –, `zusammenfuehren` – Überlappung am Ende und lange Blöcke weiter oben kommen nicht
  doppelt, kurze wie „Ja“ dürfen sich wiederholen –, `uebersicht`, `markdown`, `dateiname`, `drive_pfad`
  = `<Ordner>/<Jahr>/<MM Monat>/<JJJJ-MM-TT HH-MM Titel>.md` nach dem Beginn des Chats, `ordner_sauber`,
  `ordner_anzeige` – „/home/Drive/…“ heißt „Meine Dateien/…“ –, `suchen`/`normen`/`norm` – Zeichen für Zeichen,
  damit die Stellen gleich bleiben). Ablauf in `chat_archiv.py` (Klasse `ChatArchiv` am Kern als `chats`): Dienst
  `chat_archiv` (NUR_ADMIN; aktion speichern|stand|titel|loeschen|ordner|drive), je Chat
  `<config>/pebs_assistent/chats/<kennung>.json`, Liste ohne Texte im Store `pebs_assistent.chats` (dazu `ordner`,
  leer = `<Ablage-Wurzel>/Claude Chat-Archiv`), `_cache` mit normierten Texten für die Suche. Nach jeder Änderung
  `_drive_planen` (CHAT_DRIVE_PAUSE_S) → `drive_schreiben`: Ordner anlegen, PUT, alte Datei bei neuem Titel/Ordner
  löschen; Stand je Chat in `drive` (pfad, zeit, stand = geaendert, fehler, versuche); `_nachholen` alle
  CHAT_NACHHOLEN_S. `kern._ordnerliste` nimmt den Ordner aus (nie Ablageort für Dokumente). Websocket `chats` (suche),
  `chat` (chat, markdown), `chats_abonnieren` (Signal SIGNAL_CHATS mit der Kennung) – lesen dürfen ab 1.100.1 alle
  angemeldeten Benutzer (`_chat_kern`; Wunsch des Nutzers am 28.12.2026: in seinem Home Assistant ist nur die Familie,
  alle dürfen alles sehen; unabhängig von „Nur Administratoren“, das für die Dokumente gilt), ändern nur über den Dienst
  (NUR_ADMIN) – die Karte blendet „Chat löschen“, „Erneut versuchen“ und die Ordner-Einstellung für andere aus
  (`_caAdmin`). Karte: eigene Klasse `PebsChatArchivKarte` (`custom:pebs-chat-archiv-karte`, Methoden mit `_ca`,
  baut das Gerüst einmal und zeichnet nur `#ca-inhalt` neu – so behält das Suchfeld beim Tippen den Fokus), Mini-Markdown
  `caMd`, Markierung der Treffer im DOM (`_caTrefferMarkieren`, `caNorm` wie `chat_logik.norm`), Einstellungen „Ordner in
  Synology Drive“, Hilfe „So funktioniert's“; Hinweis auch in „Wichtig zu wissen“ der Karte des Assistenten. Wo die Karte
  liegt: Dashboard „Sonstiges“, Tab „Claude Chat-Archiv“ (`dashboard-sonstiges/chat-archiv`, seit 28.12.2026 ohne
  `visible`, also für alle Benutzer). Ordner beim Nutzer (in HA
  eingestellt): „Gemeinsame Dateien/98 Archiv/…“ (sein Wunsch am 28.12.2026, statt „Meine Dateien“). Claude archiviert
  nach jeder Antwort (Regel im Gedächtnis des Nutzers, nicht in diesem Repo): Nachricht und Antwort im Wortlaut als
  letzter Aufruf vor der Antwort, dieselbe Antwort danach ausgeben. Tests: `tests/test_chat_archiv.py`.
- Chat nachträglich übernehmen (Vorgehen, am 28.12.2026 an einem Chat über mehrere Wochen erprobt): Den Verlauf liefert
  `read_conversation(conversation_id="current", page_token="tN", max_turns=1)` Runde für Runde (N = 0 … total_turns − 1).
  Große Runden legt das Werkzeug als Datei ab; daraus per Skript nur das Sichtbare nehmen: Text vor dem ersten und nach
  dem letzten Werkzeugaufruf und jede `SendUserMessage`-Nachricht, Auswahlkarten (`AskUserQuestion`) als Eintrag
  „Rückfrage (Auswahlkarte)“ mit Fragen und Optionen; Zwischentexte zwischen den Werkzeugen weglassen, leere Runden
  (unterbrochen durch eine neue Nachricht) überspringen. Die Wahl auf einer Karte steht nicht im Verlauf – nur aus dem
  Gedächtnis als „(Auswahl) …“, sonst weglassen. Speichern: erster Aufruf mit `ersetzen: true`, danach anhängen (höchstens
  `MAX_JE_AUFRUF` Einträge je Aufruf; der erste Eintrag eines Aufrufs darf nicht gleich dem letzten davor sein, sonst gilt
  er als Überlappung). Uhrzeiten hat der Verlauf nicht: aus GitHub ableiten (Repo angelegt, Releases, Commits), sonst
  schätzen und das im ersten Eintrag (rolle hinweis) sagen – die früheste Zeit bestimmt den Dateinamen in Drive. Danach
  mit `ha_call_service(ws_command="pebs_assistent/chat", data={"chat": …})` (Ergebnis als Datei) gegen die Abschriften
  prüfen. Vor dem Löschen eines Chats: geplante Aufgaben, die in die Sitzung des Chats melden (`persistent_session_id`),
  hängen an ihm; solche mit `persist_session: false` laufen unabhängig.
- `tests/ha_attrappe.py` bildet die genutzten Home-Assistant-Schnittstellen nach; `tests/conftest.py` enthält Nachbauten von Paperless und WebDAV.
- Anweisung für die Claude-Aufgabe (ab 1.21.0): In den Aufgaben steht nur der kurze Text
  `custom_components/pebs_assistent/anweisung/aufgabe.md` (feste Regeln mit der Liste der erlaubten Dienste, „hol die
  Arbeitsanweisung“); er steht wörtlich auch in `docs/auswertung-vorlage.md`. Die Arbeitsanweisung
  `anweisung/arbeitsanweisung.md` liefert der Dienst `anweisung` (mit Name und Bundesland eingesetzt) – sie kommt mit
  jedem Update. Ändern sich Dienste, Felder oder der Ablauf (auch die Schritte 5 und 6 für Versicherungen und
  Hausanalyse, die deren `docs/rueckfragen-vorlage.md` beschreibt): nur `arbeitsanweisung.md` anpassen, kein
  Einfügen nötig. Braucht Claude einen **neuen Dienst**, muss er zusätzlich in die Liste der festen Regeln in
  `aufgabe.md` (und in die Liste am Anfang der Arbeitsanweisung) – dann muss der Nutzer den kurzen Text in beide
  Aufgaben neu einfügen (`tests/test_paket.py` prüft, dass jeder genutzte Dienst erlaubt ist). Die Arbeitsanweisung
  bleibt unter 20.000 Zeichen (auch mit doppelt gezählten Zeilenumbrüchen, Test), damit man sie auch selbst einfügen
  kann; Absätze in einer Zeile. Die planmäßige Aufgabe lässt sich per `update_trigger` ändern (mit ausdrücklicher
  Zustimmung des Nutzers), die Sofort-Aufgabe (im Web angelegt) nur vom Nutzer im Editor. Ob der letzte Lauf die
  Arbeitsanweisung geholt hat, zeigt die Karte (Einstellungen; `lauf.anweisung`).
  Ab 1.104.2 endet ein Lauf ohne Offenes mit „Erledigt – nichts offen (0 Dokumente, 0 Mails, 0 Rückfragen).“ statt nur
  mit „–“ (Wunsch des Nutzers vom 29.12.2026: am Ende jeder Claude-Aufgabe sehen, dass sie fertig ist und was sie
  gefunden hat – gilt für alle seine Aufgaben). Die Arbeitsanweisung steht damit bei 19.995 von 20.000 Zeichen
  (Zählung des Tests mit „Mustermann“ und „Baden-Württemberg“) – für Neues dort erst kürzen.
- Vorher → nachher: Die Regeln für Claude (auch das Suchen des alten Betrags in früheren Paperless-Schreiben zum
  selben Vertrag, dann in den Kontoauszügen) stehen ab 1.37.0 in `logik.VERGLEICH_ANLEITUNG` und kommen als
  `vergleich_anleitung` mit `offene_dokumente` und (bei fälligen Rückfragen) `offene_auftraege` – Änderungen dort
  brauchen kein neues Einfügen und kosten keinen Platz in der Arbeitsanweisung (Schritt 2n verweist nur darauf).
  `auswertung.vergleich` (Liste mit name, alt, neu, einheit, ab, quelle, hinweis, einnahme) und
  `auswertung.vergleich_von` (auswertung | rueckfrage | hand). Prüfen und Anzeigetexte in `logik.vergleich_pruefen`
  und `logik.vergleich_anzeige` (Karte, Notiz in Paperless, To-do-Liste, Weitergeben nehmen die fertigen Texte); setzen
  über `auswertung_speichern`, `auftrag_speichern` (Feld `vergleich`) und den Dienst `vergleich`.
- E-Rezepte ab 1.38.0 (`rezept_logik.py` als `RL`, Kern: `_rezepte_aus_auswertung`, `_rezept_aufgaben_abgleichen`,
  `_rezepte_nach_aufgabe`, `_rezept_dienst`, `_geteilt`, `rezepte_anzeige`): Liste in `daten["rezepte"]` (Kennung r…,
  Felder `RL.FELDER` plus status offen|eingeloest, eingeloest, quelle auswertung|geteilt|hand, dokument, hand,
  bis_berechnet), zuletzt Geteiltes in `daten["rezepte_stand"]["geteilt"]`. Quellen: Feld `rezepte` der Auswertung
  (Regeln in `RL.REZEPT_ANLEITUNG`, kommen als `rezept_anleitung` mit `offene_dokumente` – Schritt 2o verweist nur
  darauf, Änderungen brauchen kein neues Einfügen; Claude bekommt dafür keinen neuen Dienst), das Ereignis
  `mobile_app.share` der Home-Assistant-App (nur, wenn `rezepte_teilen` an ist; `RL.teilen_lesen` gibt für Fremdes
  None zurück und entfernt Zugangscodes vor allem anderen – nie einen speichern) und der Dienst `rezept` der Karte.
  Gleiches Rezept über `RL.rezept_gleich` (Rezept-ID, sonst Medikament und Ausstellung). Ablauf: aus dem Dokument
  oder `RL.ablauf_berechnen` (Kasse 28 Tage, privat 3 Monate). Aufgaben „Rezept einlösen“ (`RL.rezept_aufgabe`) und
  die Rezepte ihres Dokuments haken sich gegenseitig ab (Marken `mit_rezept` an der Aufgabe, `mit_aufgabe` am
  Rezept; `_rezept_sync` verhindert die Schleife); ohne Frist bekommt die Aufgabe das früheste „einlösbar bis“.
  Sensor `sensor.pebs_assistent_rezepte` (Liste unrecorded), Reiter „Rezepte“ in der Karte.
- peBs Medikamente ab 1.40.0 (Repo peBs-ha-medikamenten-verwaltung-einnahmeplan): `_speichern` ruft `_rezepte_melden`
  auf – jeder echte Wechsel von `status` (Marke `med_status`, beim Laden und für neue Rezepte = aktueller Status, also
  nichts rückwirkend) geht im Hintergrund an `pebs_medikamente.rezept` (id, status, medikament, menge, fuer, art,
  dosierung); die Antwort (`text`, `gebucht`, Fehler) steht in `rezept["bestand"]` und in der Karte am Rezept
  (`_rezeptBestandHtml`, Link `/pebs-medikamente?pebs_med=…`). Ändern sich Dienst, Felder oder Antwort, dort
  (`kern._dienst_rezept`) mitziehen.
- Packungsfotos ab 1.76.0: Feld `packung` der Auswertung (`logik.packung_pruefen`, Regeln `logik.PACKUNG_ANLEITUNG`,
  kommen mit `offene_dokumente` als `packung_anleitung` samt `packung_artikel` – nur, wenn es `pebs_medikamente.packung`
  gibt; Schritt 2t verweist nur darauf). `kern._packung_melden` ruft nach der Auswertung diesen Dienst auf (Stand in
  `dok["packung_stand"]`, der Takt wiederholt bis `PACKUNG_VERSUCHE`); entschieden wird über „Zu entscheiden“ von peBs
  Medikamente. Karte: Feld `dokumente` eines Eintrags (`entPaperless`) hängt ihn an mehrere Dokumente. `frage` mit
  `antwort_an` (`logik.antwort_an_sauber`, `kern._antwort_geben`, fester Dienst `ANTWORT_DIENST`): Nutzer ist peBs
  Medikamente (Artikel nur mit PZN oder EAN). Ab 1.77.0 auch Nahrungsergänzung; `gtin` nimmt die EAN (nur Ziffern,
  „X00…“ von Amazon fällt weg). Ob es eine Packung ist, entscheidet das Produkt auf dem Bild, nie die Nummer. Ändern sich Felder oder Dienste, dort mitziehen. Tests: `tests/test_packung.py`.
  Ab 1.102.0 dazu `code` und `hergestellt` für Dexcom-Etiketten: peBs Medikamente (ab 1.16.0) trägt sie selbst beim
  gesetzten Sensor ein (dort „Dexcom-Etiketten ab 1.16.0“), kein Artikel und kein Zugang.
- „Zu entscheiden“ ab 1.46.0 (Karte): Bereiche ab `ENT_ZU_AB` Einträgen zugeklappt, Wahl je Bereich im Browser
  (`ENT_ANSICHT_SPEICHER`, `_entGruppeOffen`), Feld `details` je Eintrag (`_entDetailsHtml`, Zeilen-Knöpfe `ent-teil` →
  `_entTun` mit `id` der Zeile, `ent-link`), Dokument im Eintrag (`_entDokPfad`: Dokument des Assistenten, sonst
  `PaperlessAnsicht` `/api/pebs_assistent/paperless/<Kennung>` nur für Administratoren, sonst `datei`; `_entDoks` hält das
  gezeichnete Element über das Neuzeichnen, `_entDoksEinsetzen` in `_verdrahten`). pdf.js liegt unverändert in
  `frontend/pdfjs` (Version `PDFJS_VERSION`, README dort) und wird erst beim ersten Dokument geladen. peBs
  Krankenkassenleistungen (ab 1.14.0, Dokumente unter Hinweisen) lädt es von hier (`/pebs_assistent_dateien/pdfjs/`,
  dort `PDFJS_STAND` = `PDFJS_VERSION`) – ändern sich Pfad, Dateinamen oder Version, dort mitziehen.
- Ganz oben ab 1.111.0 (Karte; Wunsch des Nutzers vom 30.12.2026: Nachrichten auf dem Anrufbeantworter sollen im
  Persönlichen Assistenten „immer ganz oben als Erstes“ stehen – Text zum Lesen, daneben Anhören und Löschen): Eine Gruppe
  aus `assistent_offen` mit `oben: true` zeichnet `_entsHtml(null, "oben")` am Anfang von `_zuTunHtml` (vor Dubletten,
  Meldungen, „Hier:“), die übrigen `_entsHtml(null, "rest")` unter „Zu entscheiden“ (dessen Zahl nennt nur sie; „N zu
  entscheiden“ in „Hier:“ und am Reiter zählt alle). Sprung aus einer anderen Karte (`k`) unverändert. Nutzer: peBs
  FRITZ!Box-Infos ab 1.11.0, Gruppe `ab` – ändert sich das Feld, dort (`kern._assistent_offen`, `logik.ab_gruppe`)
  mitziehen. README „Für andere peBs-Karten“. Test: `test_gruppe_oben_steht_zuerst` (`tests/test_paket.py`).
- Ab 1.55.0 (Karte): Feld `tabelle` eines Eintrags in „Zu entscheiden“ (`_entTabelleHtml`, Zeilen name, wert, einheit,
  hinweis, blass, unsicher; `tabelle_titel`) – immer offen unter dem Hinweis, nicht bei Verworfenem; Raster mit drei
  Spalten, unter 520 px der Hinweis in eigener Zeile. Mit offenem Formular (`auf`) fällt ein Hauptknopf ohne Formular
  (`haupt` && !`formular`) weg. Nutzer: peBs Gehaltsabrechnungen („Von Claude gelesen“: „Übernehmen“ ohne Formular,
  „Ändern“ mit) – ändern sich Feld oder Regel, dort (`logik._vorschlag_tabelle`, `_vorschlag_eintrag`) mitziehen.
- Ab 1.53.1 (Karte): `hinweis` eines Eintrags in „Zu entscheiden“ zeigt Zeilenumbrüche (`.ent-hinweis` pre-line), der
  Gruppentext `text` je Zeile einen eigenen Punkt der Hilfe „Woher kommen die Einträge?“ (`absaetze`). Integrationen
  dürfen dort also „\n“ nutzen (peBs Einkäufe ab 1.4.0 erklärt so jeden Knopf). `EINKAUF_ANLEITUNG`: Mengenzeilen
  („0,99 x 3“) sind eine Position mit der Zeilensumme; keine Position erfinden, damit die Summe stimmt – dann die
  Differenz stehen lassen (peBs Einkäufe bietet „neu lesen“ mit Bildern an).
- Datei überall ab 1.52.0 (Karte): `_entDokPfad` – `dokument` › gleiche `paperless_id` › `datei` › Paperless (Admin);
  `_entDokKnopf` (Beschriftung aus `datei_text`, Symbol aus `datei_icon` – beides seit 1.30.0, wenn die Datei von der Integration kommt; Nutzer: peBs FRITZ!Box-Infos „Nachricht anhören“); Zeilen der Details mit
  eigener Datei (`_entDetailsHtml`, Schlüssel `<Eintrag>§<Zeile>` in `_entDokAuf`, Anker `entd:`/`entdok:`); `_entDoks`
  ist je Platz geschlüsselt (`data-ent-dok-key`), nicht je Adresse – dieselbe Datei darf zweimal offen sein; Audio
  (`c.ton`, `<audio>`); „Ansehen“ im Dokument = `ent-dok` mit Schlüssel `dok:<id>` (`_detailHtml`, Platz unter den
  Knöpfen). Mögliche Zahlungen: `logik.zahlung_angaben` (statt der kurzen Felder) und `_zVorschlagHtml` an beiden
  Stellen (Dokument, Zeile in Zu tun/Zahlungen); `rechnung_status` liefert `datum` (Rechnungsdatum). Ändern
  peBs Kontoauszüge `empfaenger`/`paypal_fuer`/`paar`, hier mitziehen.
- Dokument an der Zahlung ab 1.62.0 (Karte): `_zQuelleTeile(e, key, {name})` – mit `name` der Chip „woher“ in der Zeile
  des Reiters Zahlungen (`_zahlungZeileHtml`, Schlüssel `z:<Eintrag>`), ohne den Knopf „Dokument hier anzeigen“ im Kasten
  „Mögliche Zahlung gefunden“ (`_zahlungHtml`, Schlüssel `zb:<Eintrag>`). Dokumente über dieselbe Vorschau wie „Ansehen“
  (`ent-dok`, `_entDokAuf`, Platz `data-ent-dok-key` = Schlüssel – eigene Schlüssel je Platz, damit „Ansehen“ mit
  `dok:<id>` unabhängig bleibt), Mails mit ihrem Text (Aktion `z-mail`, Websocket `mail_text`, Zwischenspeicher
  `_zMailText`, nicht `_mailText` – sonst ginge der Text auch in der Mail auf). Finanzguru-Exporte haben keinen Knopf.
- Kein Knopf im Knopf ab 1.62.2 (Karte): In keinem `<button>` ein weiterer `<button>` – der Browser beendet den äußeren
  schon vor dem inneren. Im Kopf eines Eintrags (`button.d-kopf` in `_dokHtml`/`_mailHtml`) rutschten so der Rest der
  Kopfzeile, der Pfeil und das Aufgeklappte aus dem Rahmen, und die folgenden Einträge fielen aus `.liste` (Anlass: Chip
  der Kostenaufstellung „Gruppe · Kategorie“; der Nutzer sah „Rahmen geht nicht ganz herum“). Chips, die auch woanders
  Knöpfe sind (`_kostenChip`, `_einkaufChip`), haben den Parameter `imKopf` und nehmen die Tags aus `kopfKnopf`
  (`<span role="button">`); in einem Knopf immer mit `true` aufrufen. `_verdrahten` lässt nur das innerste Element mit
  `data-aktion` handeln – ein Tipp auf den Chip springt, ohne den Kopf auf- oder zuzuklappen. `test_kein_knopf_im_knopf`
  (`tests/test_paket.py`) prüft jeden Knopf samt der Methoden, die er aufruft. Neue Chips im Kopf ebenso bauen.
- Überall löschen ab 1.54.0: Dienst `ueberall_loeschen` (`kern._ueberall_loeschen`, NUR_ADMIN, nicht in `aufgabe.md` –
  die Claude-Aufgabe darf nie löschen): `paperless_id` und/oder `id` → erst Paperless `loeschen` (Papierkorb; Fehler →
  nichts geändert), dann je Eintrag mit dieser Kennung die Drive-Datei (nur `_drive_eigen`; Fehler → Pfad in der
  Antwort, der Eintrag geht trotzdem) und `_aus_liste` (dasselbe wie `entfernen`), `lesen.abbrechen_fuer`, Ereignis
  `EREIGNIS_PAPERLESS` mit `was: loeschen`. Nutzer: peBs Gehaltsabrechnungen (Knopf „Dokument überall löschen“ bei
  „Beträge nicht lesbar“, Aufruf mit dem Kontext des Benutzers) – ändern sich Dienst, Felder oder Antwort (`text`,
  `paperless`, `assistent`, `drive`, `hinweise`), dort (`kern._loeschen`) mitziehen.
  Karte: Ein PDF mit Passwort (pdf.js `PasswordException`, „No password given“) erklärt `_entDokLaden` verständlich.
- Altbestand ab 1.56.0 (`altbestand.py`, Klasse `Altbestand` am Kern als `altbestand`, Dienst `altbestand`, NUR_ADMIN,
  nicht in `aufgabe.md`): `start` merkt sich über `Paperless.neue_dokumente` (seit 1970, ohne Import-Tag) alle
  Dokumente, die nicht in der Liste stehen (`daten["altbestand"]["liste"]`, zuletzt hinzugefügte zuerst); `takt`
  (im Kern-Takt) übernimmt je Schub `ALTBESTAND_SCHUB` über `PaperlessEingang.uebernehmen(…, altbestand=True)` –
  erst wenn `_unerledigt()` 0 ist (keine Altbestands-Dokumente in Arbeit oder wartend mit Sofort-Starts übrig; höchstens
  zwei Schübe Stau) und `ALTBESTAND_ABSTAND_S` vorbei sind (`jetzt` ohne Abstand). Dokumente mit `altbestand`: Drive
  `aus` (`_anlegen`, `_schritt_drive`), keine Textebene, kein Ablagevorschlag (`_auswertung_speichern`), in
  `offene_dokumente` nach den neuen; `von` = `ALTBESTAND_VON`; zählen nicht für das Tageslimit und nicht im Stand des
  Paperless-Eingangs (`merken`). Vorher-Angaben je Paperless-Kennung im Store `pebs_assistent.altbestand_vorher`
  (`zuruecksetzen`). Ein Schub = höchstens so viele wie ein Lauf schafft (Arbeitsanweisung: 15) – ändert sich das
  dort, `ALTBESTAND_SCHUB` mitziehen. Karte: `_altbestandHtml` (Einstellungen), Knöpfe `ab-start|jetzt|pause|weiter|
  abbrechen`.
- PDFs mit Passwort ab 1.57.0 (`pdf_schutz.py` – ohne HA, blockierend, pypdf: `entsperren` mit Status offen |
  unlesbar | entsperrt | falsch | fehler, `oeffnen` für das Zusammenfügen; `entsperren.py` – Klasse `Entsperren` am Kern
  als `schutz`): Passwörter in `<config>/pebs_assistent/pdf_passwoerter.json` (Rechte 600, `dateien.geheim_*`), nie in
  Optionen, Karte, Diagnose, Log oder für Claude; Stand je Passwort (anzahl, zuletzt) in `daten["pdf_schutz"]["stand"]`.
  Dienst `pdf_passwort` (aktion neu mit `id`/`wert` aus `schluessel_vorbereiten` – UTF-8, `logik.entschluesseln(…,
  "utf-8")` –, `bezeichnung`; entfernen mit `kennung`), danach `gesperrte_wiederholen`. `schutz.schritt` ist der erste
  Schritt in `_verarbeiten` (False = wartet: status „fehler“, `dok["pdf_schutz"]["status"]` „gesperrt“); er fasst nur
  Dokumente an, die weder in Paperless (ok/kennung) noch selbst nach Drive hochgeladen sind. Quelle „drive“: Datei im
  Import-Ordner ersetzen (`_drive_ersetzen`, SHA-256 wie bei der Textebene, `post.eigene_datei`); Quelle „paperless“:
  `paperless_id` → `pdf_schutz.ersetzt`, normal hochladen, danach `schutz.ersetzen` (nach `_schritt_paperless`, im
  Takt `nachholen`, höchstens `ENTSPERREN_VERSUCHE`) mit `_ueberall_loeschen`. Dienst `entsperren` (id/paperless_id,
  NUR_ADMIN, nicht in `aufgabe.md`): neues Dokument (Quelle „entsperrt“, `ersetzt` mit `angaben` →
  `angaben_uebernehmen`), die alte Fassung kommt nach Paperless weg. `wiederholen` mit `ohne_entsperren` → Status „ohne“.
  `pdf_schutz.sha256_vorher` zählt in Posteingang und Paperless-Eingang als schon importiert. Stapel und Unterordner:
  `zusammenfuegen(teile, schutz.paare())`. Karte: `_pdfPasswortHtml` (Einstellungen), `_pdfSchutzHtml` (Dokument),
  `_entDokPasswortZeigen`/`_entDokEntsperren` (Vorschau mit `PasswordException`, Ziel aus dem Pfad: `_entDokZiel`).
  Altbestand (`dok["altbestand"]`) fasst `schritt` nicht an – er markiert nur `pdf_schutz.status` „altbestand“
  (Hinweis am Dokument); neu einlesen nur per Knopf, die neue Fassung bleibt dann Altbestand (nur Paperless).
  „Alle entsperren und neu einlesen“ in den Einstellungen nimmt Dokumente mit Status „altbestand“ oder „ohne“.
  Nutzer der Vorschau-Knöpfe: „Zu entscheiden“ von peBs Gehaltsabrechnungen („Beträge nicht lesbar“) – deren Hilfetext
  nennt den Weg; ändert sich etwas daran, dort mitziehen.
- Ab 1.53.0: Dienst `beleg_suchen` (`kern._beleg_suchen`, NUR_ADMIN, nur Antwort; Begriffe `logik.beleg_betraege`/
  `beleg_nummern`, Fenster `BELEG_SUCHE_TAGE_VOR`/`_NACH`, Paperless `suchen` mit `content__icontains`) und in der Karte
  „Beleg suchen“ (`_belegSucheMoeglich`, `_belegSucheTeile`, Zustand `_belegSuche` je Eintrag/Zeile, Treffer mit
  eigener Anzeige `<Schlüssel>¶<Paperless-Kennung>`). Kopfzeile nur noch Dringendes (Frist, neue Antworten, fehlende
  Buchungen, Rezepte, Verarbeitung, nächster Lauf) – Zahlen an den Reitern (Titel mit Aufteilung), oben im Reiter
  „Zu tun“ `_zuTunUebersicht`/`_zuTunTeile`. Ablage: `.ab-zeile` mit „Von:“ (jetziger Ort), „Nach:“ (Ordner), „Name:“.
- Werte lesen ab 1.48.0 (`werte_lesen.py` als `kern.lesen`, Bilder `seiten.py` – blockierend, Executor –, Regeln
  `logik.WERTE_ANLEITUNG`/`werte_felder_sauber`/`werte_pruefen`, Bild-Entitäten `image.py`): Dienst `werte_lesen`
  (neu, stand, abbrechen; `NUR_ADMIN`) legt je herkunft+schluessel eine Frage mit Auftrag `lesen` (paperless_id,
  felder, hinweis) an. `_offene_auftraege` gibt `werte_lesen` (Teile der Seiten auf freien Plätzen
  `image.pebs_assistent_seite_N`, `LESEN_PLAETZE`; reichen sie nicht, wartet der Auftrag – `hinweis` an Claude),
  `_werte_speichern` prüft `werte` (Fehler einmal zurück), setzt `gelesen`, gibt die Plätze frei und meldet
  `EREIGNIS_WERTE` (ohne Werte). Die Karte blendet `lesen`-Aufträge aus (`_rfEintraege`), `_frage_anzeige` gibt
  keine Werte heraus, `zaehler` zählt sie getrennt (`werte_lesen`). Claude braucht dafür keinen neuen Dienst – nur
  `ha_get_camera_image` (Werkzeug der ha-mcp-Verbindung, im Satz in Schritt 4 genannt). Nutzer: peBs
  Gehaltsabrechnungen (Repo peBs-ha-gehaltsabrechnungen, `kern.py`/`logik.py` „Claude liest“) – ändern sich Dienst,
  Felder oder Antwort, dort mitziehen. Ab 1.48.1: Seitenbilder liegen nur im Speicher – `async_laden` macht
  `lesen`-Aufträge mit status laeuft wieder fällig; der Platzhalter („Platz N ist frei – nichts zu lesen“) und
  `WERTE_ANLEITUNG` sagen Claude, dann offene_auftraege neu zu holen.
- Textebene ab 1.49.0 (`textebene.py` – ohne HA, blockierend, pypdf: `pruefen` zählt Seiten ohne Text, `lohnt`
  entscheidet; Kern: `_text_faellig`, `_schritt_text`, `_text_nachholen`): PDFs bekommen beim Anlegen
  `dok["textebene"] = {"status": "offen"}` (nur bei Option `textebene`); nach Paperless ersetzt `_schritt_text` die
  Datei in Drive durch die archivierte Fassung aus Paperless (`Paperless.metadaten`: `original_checksum` muss die MD5
  der Datei sein, `has_archive_version`; `laden` ohne original). Vor dem Hochladen unter `_sem` die Datei in Drive neu
  laden und per SHA-256 vergleichen – geändert: nichts ersetzen. Endstände `vorhanden` | `ersetzt` | `unveraendert`
  (`hinweis`); Fehler zählen `versuche` (Takt, `TEXTEBENE_VERSUCHE`, `wiederholbar` für „Erneut versuchen“). Ältere
  Dokumente ohne den Stand werden nie angefasst. `textebene.sha256` (die neue Fassung) zählt in Posteingang und
  Paperless-Eingang als schon importiert.
- peBs Kostenaufstellung ab 1.45.0 (Repo peBs-ha-kostenaufstellung): Feld `kosten` der Auswertung (`logik.kosten_pruefen`,
  Regeln `logik.KOSTEN_ANLEITUNG`, kommt mit `offene_dokumente` als `kosten_anleitung` zusammen mit `kosten_gruppen` aus
  `pebs_kostenaufstellung.gruppen` – nur, wenn es den Dienst gibt; Schritt 2p der Arbeitsanweisung verweist nur darauf,
  kein neuer Dienst für Claude). Dienst `kosten_belege` (`logik.kosten_beleg`) liefert der Kostenaufstellung die
  Dokumente; die Karte holt je Dokument die Zuordnung über `pebs_kostenaufstellung.zuordnungen` (Chip `_kostenChip`, Sprung
  `window.pebsKosten.oeffnen`). „Zu entscheiden“ kennt dafür das Feld `typ: "auswahl"` (`optionen` [{wert, name}]).
  Ändern sich Felder, Dienste oder Antworten, in der Kostenaufstellung (`quellen.py`, `logik.posten_bauen`) mitziehen.
- Person eines Dokuments ab 1.47.0: `logik.person_von(dok)` – `dok["fuer_hand"]` (Text, „“ = niemand Bestimmtes; von
  Hand über den Dienst `person` mit `id` und `person` bzw. `automatisch`, `kern._person_setzen`) vor `auswertung.fuer`.
  `ergebnis()` liefert je Dokument `person` ({name, von}), `kosten_beleg` die Felder `person`/`person_von` für peBs
  Kostenaufstellung (ab 1.3.0: Gruppen der Art Person; Regeln für Claude in `KOSTEN_ANLEITUNG`). Karte: Box „Für“
  (`_personHtml`, `_personVon`, Aktionen `person`/`person-auto`) unter den Eckdaten, mit `_kostenChip`; der Chip wird
  50 und 80 Sekunden nach einer Änderung neu geholt (die Kostenaufstellung sammelt Signale 45 Sekunden). Ändert sich
  `person`/`person_von`, in der Kostenaufstellung (`logik.posten_bauen`, `_person_zuordnen`) mitziehen.
- Ablesen ab 1.103.0 (Wunsch des Nutzers vom 28.12.2026: das Bild ansehen und direkt darunter eintragen, was draufsteht –
  etwa einen Zählerstand –, statt das To-do nur abhaken zu können): Kasten „Was steht drauf?“ (`_ablesenHtml`, vor „Du
  solltest etwas tun“) bei `sicherheit` „niedrig“ oder offener Aufgabe „Text nicht erkannt“, mit Vorschau (`ent-dok`,
  Schlüssel `ablesen:<id>`). Dienst `ablesen` (id, text, sparte, stand, datum | zurueck; `logik.ablesen_pruefen`,
  `kern._ablesen`) merkt `dok["abgelesen"]` (text, zaehler {sparte, stand, datum, status laeuft|ok|fehler, fehler}, zeit,
  aufgaben), hakt `logik.ansehen_aufgaben` ab und wertet neu aus; Claude bekommt die Angaben oben in `text` und als
  `hinweis` (`logik.abgelesen_text`) – kein neuer Dienst, keine neue Anweisung. Zählerstand: im Hintergrund an
  `pebs_strom_wasser.zaehlerstand_eintragen` mit fester Kennung `assistent_<id>` (Ändern überschreibt, Rückgängig
  löscht); dort rechnet das 1–2 Minuten. Ändern sich dessen Felder, hier mitziehen. Tests: `tests/test_ablesen.py`.
- Position halten ab 1.50.0: Die Karte hält ihre Ansicht weiter mit dem eigenen „Ruhig bleiben beim Neuzeichnen“
  (`_ruhigVorher`/`_ruhigNachher`, Elemente mit `data-anker`) – `PebsPosition.anbinden` ist hier deshalb nicht
  eingebunden. Der gemeinsame Baustein `PebsPosition` (gleich in allen peBs-Karten, vor den übrigen Bausteinen) steht
  trotzdem in der Karte: `_hinGleiten` rollt mit `PebsPosition.zeigen` nur so weit, dass der Anfang zu sehen ist;
  `_zielSetzen(sel, "oben")` (an den oberen Rand) nur für Sprünge aus einer anderen Karte (`_kontext`, Hochladen aus einer
  anderen Karte) und ab 1.58.1 für die Sprung-Links der Karte selbst (`ents-zeigen`, `rueckfragen-zeigen`,
  `rezepte-zeigen`, `aufgaben-zeigen`, `neu-zeigen`, `antworten` – `_antwortZeigen(…, "oben")`): Mit „anfang“ stand das
  Ziel ganz unten am Bildrand, und man sah nur den Bereich davor. Auf- und Zuklappen bleibt bei „anfang“. Der Kommentar
  im gemeinsamen Baustein `PebsPosition` bleibt wie in den anderen Karten. Kein `scrollIntoView` mit `block:
  "start"`/`"center"` – nie von selbst ganz nach oben.
- peBs Einkäufe ab 1.51.0 (Repo peBs-ha-einkaeufe): Feld `einkauf` der Auswertung eines Kassenbons
  (`logik.einkauf_pruefen` – Zahlen mit Vorzeichen, Nummern maskiert, Summenprüfung; Regeln `logik.EINKAUF_ANLEITUNG`,
  kommen mit `offene_dokumente` als `einkauf_anleitung` zusammen mit `einkauf_kategorien`/`einkauf_konto` aus
  `pebs_einkaeufe.kategorien` – nur, wenn es den Dienst gibt; Schritt 2q der Arbeitsanweisung verweist nur darauf, kein
  neuer Dienst für Claude). Stimmt die Summe nicht, gibt `_auswertung_speichern` einmal `ok: false` zurück
  (`dok["einkauf_versuche"]`), beim zweiten Mal wird übernommen. Dienst `einkauf_belege` (`logik.einkauf_beleg`) liefert
  peBs Einkäufe alle Kassenzettel; die Karte bekommt in `ergebnis()` nur eine Kurzform (haendler, summe, anzahl) und
  zeigt den Chip „N Artikel“ (`_einkaufChip`, Sprung `window.pebsEinkaeufe.oeffnen` mit `bon`). Werte lesen kennt
  `art: einkauf` (ohne `felder`; `kontext` gibt `EINKAUF_LESEN_ANLEITUNG`, `einkauf_anleitung`, Kategorien und
  `haushalt`; `_einkauf_lesen_speichern` prüft `einkauf` – auch unter `werte` –, `stand` liefert `einkauf` und
  `einkauf_pruefung`, ab 1.51.1 `dok` = Dokument im Assistenten mit derselben Paperless-Kennung). `einkauf_nachholen` (NUR_ADMIN) legt für Kassenzettel in Paperless (Dokumenttyp, Standard
  „Kassenzettel“) solche Aufträge an – ohne `bekannte` und schon beauftragte. Kassenbons bleiben im Zahlungsabgleich
  ein „beleg“ wie bisher. Ändern sich Felder, Dienste oder Antworten, in peBs Einkäufe (`quellen.py`,
  `kern._belege_uebernehmen`, `kern._lesen_uebernehmen`, `logik.bon_sauber`) mitziehen.
- peBs Laborwerte ab 1.74.0 (Repo peBs-ha-laborwerte): Feld `labor` der Auswertung eines Laborbefunds (auch Arzt-
  oder Entlassbrief mit Laborwerten) – `logik.labor_pruefen` (Werte bleiben Text wie gedruckt, name/wert Pflicht,
  einheit, referenz, markierung nur hoch|niedrig, datum je Wert, `fuer` aus „Werte lesen“; Namen und Labor maskiert;
  ohne gültige Werte fällt das Feld weg, die Auswertung geht trotzdem), Regeln `logik.LABOR_ANLEITUNG`, kommen mit
  `offene_dokumente` als `labor_anleitung` zusammen mit `labor_namen` aus `pebs_laborwerte.namen` – nur, wenn es den
  Dienst gibt (`kern._labor_namen`, `_labor_kontext`); Schritt 2s der Arbeitsanweisung verweist nur darauf (sie steht
  jetzt bei 19.995 von 20.000 Zeichen), kein neuer Dienst für Claude. Dienst `labor_belege` (`logik.labor_beleg`,
  nur Antwort) liefert peBs Laborwerte alle Befunde (id, paperless_id, titel, datum = Abnahme › Dokument › Hochladen,
  person = `person_von`, stand, labor, abgeschlossen) – anders als `einkauf_beleg` auch während `warte_auf_neu` (die
  Werte gelten bis zur neuen Auswertung). Werte lesen kennt `art: labor` (ohne `felder`; `kontext` gibt
  `LABOR_LESEN_ANLEITUNG`, `labor_anleitung`, `haushalt`, `labor_namen`; `_labor_lesen_speichern` prüft `labor` –
  auch unter `werte` –, ohne `labor` zählt nur die Antwort; `stand` liefert `labor`, `dok` und `person` des Dokuments
  mit derselben Paperless-Kennung; Ereignis mit `anzahl` = Zahl der Werte). `labor_nachholen` (NUR_ADMIN): zuerst
  Dokumente hier ohne Feld `labor`, die laut `logik.labor_kandidat` (Art, Titel, Dokumenttyp, Zusammenfassung)
  nach Laborbefund aussehen (Schlüssel = Kennung des Dokuments), dann Paperless-Dokumente mit Dokumenttyp „…labor…“
  oder „…befund…“, die nicht hier liegen (Schlüssel `p<Kennung>`); ohne `bekannte`, `bekannte_dokumente` und schon
  Beauftragte; Antwort mit `neu_auftraege`. Karte: Kurzform in `ergebnis()` (labor, datum, anzahl), Chip
  „N Laborwerte“ (`_laborChip`, Sprung `window.pebsLaborwerte.oeffnen` mit `dokument`), Punkt in „Wichtig zu wissen“.
  Altbestand zählt Laborbefunde in der Übersicht mit. Ab 1.74.1 schreibt `_labor_lesen_speichern` die gelesenen
  Werte auch in die Auswertung des Dokuments, wenn der Auftrag zu einem Dokument hier gehört (Schlüssel = seine
  Kennung, dasselbe Paperless-Dokument, schon ausgewertet): Chip am Dokument, `labor_belege` liefert es, kein
  Kandidat fürs Nachholen mehr, und mit dem Dokument verschwinden die Werte in peBs Laborwerte. `labor.fuer` bleibt im
  Feld – die Person des Dokuments (`auswertung.fuer`) wird nicht angefasst (zählt in peBs Kostenaufstellung). Ab
  1.74.2 holt `logik.labor_nachtragen` das beim Laden für Werte nach, die unter 1.74.0 gelesen wurden (nur ohne Werte
  am Dokument und ohne neuere Auswertung). Ändern
  sich Felder, Dienste oder Antworten, in peBs Laborwerte (`quellen.py`, `kern._belege_uebernehmen`,
  `kern._lesen_uebernehmen`, `logik.befund_sauber`) mitziehen.
- Überschriften ab 1.58.0 (Karte): Jede Überschrift ist ein Balken. `h3` = die Bereiche in „Zu tun“ (Zu entscheiden,
  Rückfragen an Claude, Rezepte einlösen, Aufgaben – kräftig, Streifen links), `h4` = Gruppen und Abschnitte (hell;
  `h4.ueberfaellig`, `h4.z-gruppe.fehlt` rot, `.neue-antworten h4` grün). Zugeklappte Bereiche baut `_bereichKnopf`
  (Klasse `aufklapp bereich`, `grau` für Erledigtes/Archiviertes, Pfeil rechts). Farben nur über `--balken*` in `_css()`
  (hell/dunkel). Neue Überschriften so bauen – keine eigenen Hintergründe; „Aufgaben“ (`data-anker="aufgaben"`) ist
  das Sprungziel von `aufgaben-zeigen` und `neu-zeigen`.
- Ab 1.58.1 (Karte, „Zu tun“): `_zuTunHtml` setzt Übersicht „Hier:“ und die Hinweise ohne Bereich (wartend, Zahlung
  bestätigen, Buchung fehlt) vor `_entsHtml` – nicht zwischen zwei Bereiche. Die h3-Balken tragen ihre Zahl (`.zahl`;
  Zu entscheiden = alle offenen Einträge). Bereiche in „Zu entscheiden“: `h4.ent-kopf` (der ganze Balken ist der Knopf,
  `data-aktion="ent-bereich"`) mit `.ek-text` (Titel, Zahl, Integration) und rechts `.ek-schalter` („zuklappen“/
  „aufklappen“ mit Pfeil); zugeklappt nur dieser Balken, kein „N Einträge anzeigen“.
  Keine Knöpfe in den Balken schachteln (kein `<button>` im `<button>`, siehe „Kein Knopf im Knopf“ ab 1.62.2); bei
  verschachtelten Elementen mit `data-aktion` handelt seit 1.62.2 nur das innerste (`_verdrahten`).
- Ab 1.58.2 (Karte): Jeder offene, zuklappbare Bereich hat „… zuklappen“ auch am Ende – `_fussKnopf({aktion, text, key,
  wert, grau})`, rechtsbündiger heller Balken (`.aufklapp.fuss-knopf`), gleiche Aktion wie oben: „Zu entscheiden“ (nach
  „Verworfen“, also wirklich am Ende), `erledigt-auf`, `rueckfragen-auf`, `z-gruppe` (nur Gruppen mit `zu`),
  `rezepte-fertig-auf`. Die Handler setzen ihr Ziel (`_zielSetzen` auf den Balken oben) auch beim Zuklappen, damit der
  zugeklappte Balken ins Bild gleitet. Erste Klasse `fuss-knopf` und kein `data-anker`, damit `_merkmal` ihn nicht mit
  dem Balken oben verwechselt. Neue zuklappbare Bereiche ebenso mit beiden Knöpfen bauen (Wunsch des Nutzers).
- Als Gerät übernehmen ab 1.81.0 (Karte): Knopf unter jedem ausgewerteten Dokument, nur wenn es den Dienst
  `pebs_geraeteverwaltung.aus_dokument` gibt (Repo peBs-ha-geraeteverwaltung). `_geraetUebernehmen` schickt dokument,
  paperless_id, titel, absender, art, datum, zusammenfassung und eckdaten; Antwort ok, id, neu, text, pfad, parameter –
  danach Sprung zu `<pfad>?<parameter>=<id>&<parameter>_form=1`. Ändern sich Felder oder Antwort, dort
  (`logik.dokument_uebernehmen`) mitziehen.

## Paperless-Posteingang: Regel und Tag-Vergabe in Home Assistant (seit 14.12.2026, nicht in diesem Repo)

- Wunsch des Nutzers (14.12.2026): Paperless soll Dokumente selbst ablegen und aus dem Posteingang nehmen; im
  Posteingang bleibt nur, was sich nicht automatisch zuordnen lässt. Umgesetzt außerhalb dieser Integration – beim
  Arbeiten an der Paperless-Ordnung nichts davon doppelt bauen:
  - Automation „Paperless: zugeordnete Dokumente aus dem Posteingang nehmen“ (bei jeder Änderung des Sensors
    „Dokumente im Posteingang“ der Paperless-ngx-Integration und alle 30 Minuten, nicht in den ersten 3 Minuten nach
    einem Neustart) löst seit 26.12.2026 das Ereignis `pebs_paperless_posteingang` aus; darauf hört
    `pyscript/paperless_ordnung.py` (Dienst `pyscript.paperless_ordnung_posteingang`). Regel: Der Posteingangs-Tag
    fällt weg, sobald Korrespondent, Dokumenttyp und mindestens ein inhaltlicher Tag gesetzt sind (`_ToDo`,
    `HA-Import` und `Bezahlt` zählen nicht). Betrachtet werden nur Dokumente, die seit dem Start dazukamen oder damals
    im Posteingang lagen; legt der Nutzer ein Dokument selbst zurück, bleibt es dort. Entfernt nur den
    Posteingangs-Tag (`bulk_edit` mit `modify_tags`), überschreibt keine Tags. Zustand:
    `pyscript/paperless_posteingang.json`; zurücklegen: `pyscript.paperless_ordnung_posteingang_zurueck`.
  - Ein Paperless-Workflow ging dafür nicht: Workflow-Filter prüfen nur bestimmte Korrespondenten bzw. Typen, nicht
    „irgendeiner gesetzt“.
  - Geplante Claude-Aufgabe „Paperless – Tags vergeben“ (täglich 07:13 und 20:13): gibt Posteingangs-Dokumenten ohne
    inhaltlichen Tag 1–3 Tags (`pyscript.paperless_ordnung_tags_setzen`), legt fehlende Themen-Tags
    an (seit 29.12.2026, ohne Obergrenze), entfernt nichts.
  - In Paperless stehen Korrespondenten und Dokumenttypen seit 14.12.2026 auf Zuweisung „Automatisch“, Tags bewusst
    nicht (sonst hängt Paperless an Importe des peBs Assistenten eigene Tags). Neue Korrespondenten und Typen deshalb
    mit „Automatisch“ anlegen (wie „… neu anlegen“ ab 1.16.0).
- Dokumente bleiben immer in Paperless; es fällt nur der Posteingangs-Tag weg. Nur bestätigte Doppel → Papierkorb.
- Weitere Hilfsdienste für Claude im Chat in derselben Datei (Präfix `pyscript.paperless_ordnung_`): `liste`, `text`,
  `lesen` (nur lesen), `tags_setzen`, `tags_entfernen`, `tag_anlegen`, `papierkorb`, `zuordnung_automatisch`,
  `rueckgaengig`, `pruefen`; Protokoll `pyscript/paperless_ordnung_protokoll.json`. Den Paperless-Schlüssel nehmen sie
  aus der Paperless-ngx-Integration von Home Assistant.

## Zeitgeber erst nach dem Start (ab 1.78.0, gemeinsamer Baustein)

- `nach_start.py` ist in allen Integrationen mit diesem Baustein gleich (Änderungen überall mitziehen): `async_call_later`
  und `async_track_time_interval` von dort statt aus `homeassistant.helpers.event` nehmen – `tests/test_nach_start.py`
  prüft das. Die Zeit läuft erst ab dem fertigen Start. Grund: Home Assistant wartet am Ende des Starts auf alle
  angemeldeten Aufgaben, höchstens 5 Minuten; das Einlesen hielt den Start so lange auf. Auch der erste Lauf beim Start
  gehört dahin – kein `hass.async_create_task` in `async_start`.
  Eingebaut in (Stand 27.12.2026): Assistent, Kostenaufstellung, Versicherungen, Strom & Wasser, Gehaltsabrechnungen,
  Kontoauszüge, Krankenkassenleistungen, Diabetes-Live, Hausanalyse, Garantieablaufliste, Google Play, Laborwerte,
  Einkäufe, Update-Überwachung, Grundlast, YouTube-Serien, FRITZ!Box-Infos, BVB-Infos, Geräteverwaltung. Bewusst nicht:
  YourLoops und Medikamente (Alarme und Erinnerungen sollen nach einem Neustart nicht später kommen), Warmwasser und
  Aquarium (Steuerung), Logs-Auswertung (misst den Start selbst); Fahrtenbuch und Dawarich warten schon selbst mit
  `async_at_started`; die übrigen haben beim Start keine solche Aufgabe.

## Werte der Entitäten (`werte.py`, ab 1.78.0)

- Sensoren und To-do-Liste nehmen Zähler, Zahlungen und Aufgaben aus `kern.werte` (je Änderung einmal gerechnet,
  höchstens alle `PAUSE_S` Sekunden geschrieben) und melden sich mit `werte.anmelden` statt am Signal an. Neue
  Entitäten ebenso – nie `kern.zaehler()` o. Ä. direkt aus einer Eigenschaft. Karte und Dienste rechnen frisch. In den
  Tests ist die Pause aus (`tests/conftest.py`). Zurückgegebene Listen und Dicts nicht ändern.
- **Ab 1.103.1 (Hänger beseitigt, Wunsch des Nutzers vom 29.12.2026):** `kern.zahlung_status` rechnet nur neu, was sich
  geändert hat. Verglichen wird ein Fingerabdruck des ganzen Eintrags samt Tag, `bis` und `ab` – deshalb muss niemand
  das Gemerkte (`_zahlung_merk`) von Hand leeren. Vorher kostete jede Änderung alle Dokumente und Mails, auf dem Gerät
  des Nutzers rund eine halbe Sekunde Stillstand („Updating state … took 0.5 seconds“). Wovon der Stand sonst noch
  abhängt, gehört in den Fingerabdruck; „doppelt“ hängt an einer zweiten Rechnung und wird nie gemerkt.
- **Ab 1.109.1 (die eigentliche Ursache der 4–9 Sekunden):** Der Fingerabdruck war `hashlib.blake2b`. hashlib gibt ab 2 KB
  Daten den Hauptablauf frei (GIL); rechnet im Hintergrund gerade eine andere Integration, dauert das Zurückholen je
  Eintrag bis zu 5 ms – bei rund 840 Dokumenten und Mails 4–9 s, auch wenn sich nichts geändert hat (nachgestellt: 0,02 s
  allein, 3 s mit Hintergrundrechnung). Jetzt werden die Bytes aus `marshal` direkt verglichen (rund 4 MB). Merksatz: In
  Schleifen über viele Einträge im Hauptablauf nie hashlib, zlib o. Ä. auf Daten ab 2 KB. Außerdem merkt sich `_abgleichen`
  den neuen Zeitraum (`bis`, `ab`) schon vor dem Vorrechnen. Test: `test_zahlung_stand_ohne_pruefsumme`.
- Beim Start, an jedem neuen Tag und nach neuen Kontoauszügen ist alles neu: dann rechnet `zahlungen_vorrechnen` in
  Stücken von `VORRECHNEN_S` und die Entitäten schreiben danach (ab `VORRECHNEN_AB` Einträgen).
- **Ab 1.104.1 (Anzeige geteilt):** Die Messung zeigte zwischen 19:15 und 19:18 Uhr vierzehn Stillstände von 3–8 Sekunden in
  `zahlung_status`: Einmal die Karte laden (`ergebnis`) kostet auf dem Gerät rund 1,5 Sekunden, auch wenn nichts neu zu rechnen ist,
  und nach jeder Änderung laden alle offenen Karten zugleich. Seitdem `ergebnis_geteilt` (Websocket `daten`): in Stücken
  (`_dok_anzeige` je Dokument, `_anzeige_teile` je Übersicht) und nur einmal für alle, die gleichzeitig fragen; nach
  `SIGNAL_NEU` rechnet der Nächste neu. Neues, das über alle Dokumente rechnet, in `_anzeige_teile` aufnehmen. `ergebnis()`
  bleibt für Tests. Test: `test_anzeige_wird_in_stuecken_und_nur_einmal_gerechnet`.
- **Ab 1.110.1 (Abgleich im Hintergrund):** Nach 1.103.2 blieben am 30.12.2026 nach jedem Start 10–15 Stillstände von 1–2 s: Schon
  eine Rechnung gegen alle Buchungen dauert so lange, dazwischen gibt es keine Pause. Jetzt läuft `logik.zahlung_finden` je Eintrag
  im Hintergrund (`_zahlung_im_hintergrund`; prüft danach, ob der Eintrag noch derselbe ist, sonst None = nichts tun). `_aehnlich`
  ist gemerkt (`lru_cache`) und sortiert über Länge und gemeinsame Buchstaben vor. Nachgemessen mit erfundenen Daten (800 Rechnungen,
  10.000 Buchungen): gleiches Ergebnis, 32 → 16 s insgesamt, typische längste Pausen 0,2 → 0,05 s. Tests:
  `test_abgleich_rechnet_im_hintergrund`, `test_aehnlich_vorpruefung_aendert_nichts`.
- **Ab 1.103.2 (Zahlungsabgleich in Stücken):** Die Messung in peBs Logs-Auswertung (`stillstand.py`) zeigte am 29.12.2026,
  gut zwei Minuten nach dem Start, 29 Sekunden Stillstand am Stück im Abgleich (die App zeigte „Verbindung getrennt“, es sah
  aus wie ein Neustart) und 10 Sekunden bei `kosten_belege`. Ursache: `zahlung_finden` für jede Rechnung gegen alle
  Buchungen ohne Pause. Seitdem `_Luft.holen()` in allen langen Schleifen (`_abgleichen`, `_kosten_belege`,
  `zahlungen_vorrechnen`), `haeufige_nummern` im Hintergrund-Thread, und `ws_daten` rechnet vor. Neue Schleifen über alle
  Dokumente, Mails oder Buchungen ebenso. Nach jedem `holen()` kann ein Eintrag entfernt oder geändert sein – vor dem
  Ändern neu prüfen (wie in `_abgleichen`). Test: `test_abgleich_laesst_home_assistant_arbeiten`.

## Zahlen vom Menü bis zum Eintrag (ab 1.84.0, Regel für alle peBs-Karten)

- Wunsch des Nutzers: Jede Zahl im Menü führt über Tab → Reiter der Karte → Bereich bis zum einzelnen Eintrag; auf jeder
  Ebene ergibt die Summe die Zahl darüber. Keine Zahl neben der Kartenüberschrift. Orange (`.g-zahl`) zählt im Menü mit,
  `.g-zahl.grau` ist nur eine Anzahl. Die Zahl links, am Tab und die Farben setzt „peBs Menü-Zahlen“
  (`www/peBs-menue-zahlen/peBs-menue-zahlen.js` in Home Assistant, Liste KARTEN) – ändert sich hier, was zählt, dort mitziehen.
- Ab 1.86.0 (Menü-Zahlen 2.0.0): Jeder Reiter ist ein eigener Unterpunkt mit Schalter „zählt mit“ (Liste KARTEN statt
  PUNKTE; Balken `pebs-zahlen-schalter` über jeder Karte und gesammelt in `custom:pebs-menue-zahlen`; gespeichert je
  Benutzer in `frontend/set_user_data`, Schlüssel `pebs_menue_zahlen`). Hier zählen Zu tun, Zahlungen, E-Mails, Dokumente
  und Rezepte. Quellen: `sensor.pebs_assistent_in_arbeit` mit `dokumente_offen` und `mails_neu` (müssen den Zahlen an den
  Reitern gleichen), `…_zu_ueberweisen`, `…_rezepte`. Die Reiter findet das Skript über `.tab[data-wert="…"]` mit `.zahl`
  und `.an` – ändert sich das, dort mitziehen. Die Datei hat kein Repo.
- Ab 1.99.0 (Menü-Zahlen 2.6.0; Wunsch des Nutzers vom 28.12.2026): Die Bereiche im Reiter Zahlungen zählen einzeln –
  Unterpunkte `ueberweisen`, `ohne`, `lastschriften` (anfangs aus), `bestaetigen`, `fehlt` mit gleicher `gruppe`
  „zahlungen“ in KARTEN. Quelle: `sensor.pebs_assistent_zu_ueberweisen`, Attribut `lastschriften` = Stand „erwartet“ ohne
  `ohne_buchung` (nicht `erwartet`, das zählt die unter „Ohne Buchung“ mit). Menü-Zahlen findet die Bereiche über
  `[data-anker="zg:<Schlüssel>"] .g-zahl` und färbt sie; die Zahl am Reiter überdeckt es mit der Summe der eingeschalteten.
  Ohne Menü-Zahlen gilt `Z_ZAEHLT`. Ändern sich Anker, `ZAHLUNGS_GRUPPEN` oder `.g-zahl`, dort mitziehen.
- Hier: `_zuTunTeile`/`_zuTunUebersicht` (Aufteilung der Zahl an „Zu tun“), `_rfNeu`/`_rfTitel`, Zahl an jedem h3/h4
  darunter. In `pebs-zahlungen-karte` ist nur „Zu überweisen“ orange.
- Claude-Fragen zählen ab 1.95.0 (Wunsch des Nutzers, 27.12.2026: alles, was er in Home Assistant in ein Claude-Feld
  eingibt, bekommt eine orange Zahl und zählt in jedem Bereich mit, wo das geht): `logik.rueckfrage_zaehlt(a, grenze,
  fehler)` – vom Absenden, bis die Antwort gesehen ist (RUECKFRAGE_OFFEN, ungelesen beantwortet, mit `fehler` auch
  ungelesen „nicht beantwortet“ der letzten 30 Tage wie `_rfAktuell`; nie `lesen`/`hand`). `kern._claude_zaehler` →
  `zaehler()` `claude_offen` (alle Rückfragen und Fragen), `claude_orte` (Fragen aus anderen Karten je
  `logik.ort_schluessel(pfad)` = „Dashboard/Tab“) und `claude_schluessel` (je Schlüssel des Eintrags aus „Weitergeben“)
  – diese beiden ohne „nicht beantwortet“, weil der Baustein „Weitergeben“ in den anderen Karten nur Antworten als gelesen
  meldet. Sensor `sensor.pebs_assistent_in_arbeit` (Attribute, die beiden Dicts nicht im Verlauf). Karte: „Rückfragen an
  Claude“ mit einer orangen Zahl für alle (`rf.oben`, Titel aus `_rfTitel`), „Zu tun“ = … + `rf.oben.length`, in
  `_zuTunTeile` „Fragen an Claude“ statt „Antworten von Claude“ und ohne den grauen Teil „in Arbeit“. „peBs Menü-Zahlen“
  (ab 2.3.0) zählt `claude_offen` unter „Zu tun“ (statt `antworten_neu`), je Karte außerhalb dieses Dashboards den
  Unterpunkt „Fragen an Claude“ aus `claude_orte` (Orte ohne Karte in KARTEN eigens) und setzt orange Zahlen an den Knopf
  „Claude fragen“ der Einträge aus `claude_schluessel` – ändern sich Attribute oder Regel, dort mitziehen. Tests:
  `test_rueckfrage_zaehlt_und_ort` (logik), `test_frage_aus_anderer_karte` (kern).
  Ab 1.97.0 (dieselbe Regel innen in jeder peBs-Karte): `frage` nimmt `reiter` (`logik.reiter_sauber`, gemerkt als
  `f["reiter"]`, ein leerer Wert ändert ihn nicht), `zaehler()` liefert dazu `claude_reiter` = Integration (herkunft) →
  Reiter → Anzahl ("" = ohne Reiter oder vor 1.97.0 gefragt), Sensor-Attribut ohne Verlauf. Der Baustein „Weitergeben“
  (gleich in allen peBs-Karten) schickt den Reiter mit (`reiterVon` = `pebsReiter()` der Karte) und hat die Helfer
  `claudeOffen` (je Eintrag über `claude_schluessel`), `claudeReiter`, `claudeZahl` (`.pebs-claude-zahl`, orange mit
  Sprechblase; Stil im Baustein) und `claudeNeu` (für `set hass`: neu zeichnen, wenn sich die Zahlen ändern). Jede Karte
  zeigt damit die Zahl am Eintrag, am Bereich und am Reiter; peBs Menü-Zahlen färbt `.pebs-claude-zahl` grau, wenn
  „Fragen an Claude“ der Karte nicht mitzählt. Tests: `test_reiter_sauber` (logik), `test_frage_aus_anderer_karte`.

## Weitere zeigen: Ansicht bleibt stehen (ab 1.84.1)

- Knöpfe, die Zeilen nachladen, halten das Letzte über dem Knopf fest, nicht den Knopf: vor `_render` `this._klick` darauf
  setzen (siehe `mail-mehr`). `_pdfZeichnen` hält die Höhe, bis die Seiten wieder da sind. In den anderen peBs-Karten
  macht das `PebsPosition` mit dem Attribut `data-pebs-weiter`.

## ✕ zum Leeren (ab 1.14.0, gemeinsamer Baustein)

- Wunsch des Nutzers (8.12.2026): in jedem Eingabe- und Suchfeld ein ✕ zum Löschen des Eingetippten. `PebsLeeren` in
  `custom_components/pebs_assistent/frontend/pebs-assistent-karte.js` steht vor „Markieren und kopieren“ und ist in allen peBs-Karten mit Eingabefeldern gleich (am 8.12.2026 in
  14 Repos eingebaut) – Änderungen in allen Karten mitziehen; für neue Karten unverändert aus einer bestehenden nehmen.
  Eingebunden mit `PebsLeeren.anbinden(this.shadowRoot)` direkt nach `new PebsMarkieren(…)`. Neue Felder brauchen nichts: Der Baustein kennzeichnet sie selbst (MutationObserver, Attribut `data-pebs-x`).
- Verhalten: Steht etwas im Feld, zeigt es rechts ein ✕ – in Suchfeldern immer (`type="search"` oder „such“, „search“,
  „filter“ in Name, Klasse, Platzhalter bzw. `data-*` → `data-pebs-x="suche"`), in anderen Feldern nur mit Fokus, am
  Rechner auch beim Darüberfahren. Schmale Felder (unter 110 px, `data-pebs-x-eng`) bekommen ein kleineres ✕,
  mehrzeilige eins oben rechts (links vom Rollbalken). Tipp aufs ✕: Feld leer, `input` sofort, `change` beim Verlassen
  des Felds wie beim Tippen – oder sofort, wenn es nicht ausgewählt war; ein nicht ausgewähltes Suchfeld bekommt dabei
  keinen Fokus (am Handy geht keine Tastatur auf). Strg+Z gleich danach holt den Text zurück.
- Technik: Das ✕ ist ein Hintergrundbild im Feld (kein zusätzliches Element, das Layout bleibt); der Tipp in seinen
  Bereich wird in der Capture-Phase der Wurzel abgefangen (`pointerdown`, `mousedown`, `click`). Felder ohne Platzhalter
  bekommen `placeholder=" "`, damit `:placeholder-shown` „leer“ erkennt.
- Seit 28.12.2026 (Version 1.98.2): Kommt kein `pointerdown` an, prüft `mousedown` den Tipp – am Handy schluckt der
  Griff zum Vergrößern niedriger Textfelder (unten rechts, für Finger rund 30 px groß) sonst die Berührung, nur
  `mousedown` und `click` kommen an. Das betraf vor allem niedrige Textfelder (etwa 2 Zeilen ohne `min-height`).
- Ohne ✕ bleiben Datum und Uhrzeit, Haken, Schieber und Dateiauswahl, schreibgeschützte Felder und Felder mit
  `data-pebs-x="aus"` – für Felder mit eigenem Knopf zum Leeren: die Suchfelder bei Dokumenten (`name="suche"`, Knopf `suche-leer`) und E-Mails (`name="mail-suche"`, Knopf `mail-suche-leer`).
- Erklärt zugeklappt unter „Wichtig zu wissen“ (Punkt „✕ zum Leeren“).

## Aktualisieren-Knopf und „Zuletzt aktualisiert“ (feste Regel für alle peBs-Karten, 27.12.2026)

- Jeder Knopf, der Daten neu holt, nutzt den gemeinsamen Baustein `PebsAktualisieren` (Attribut `data-pebs-ak`, unverändert
  aus den anderen Karten): Solange es läuft, dreht sich das ⟳; danach kurz ✓ (grün) oder rot mit dem Grund. Holt die
  Integration von selbst Daten, setzt die Karte `data-pebs-ak="laeuft"`.
- Beim Knopf steht immer `pebsStand(zeit)`: „Zuletzt aktualisiert: TT.MM.JJJJ, HH:MM Uhr“ – mit Datum, nicht „Stand“,
  „heute“ oder „vor 5 Min.“. `zeit` ist der letzte gelungene Abruf der Integration; lädt der Knopf nur die Ansicht neu,
  der Zeitpunkt dieses Ladens. Nach dem Aktualisieren muss dort die neue Zeit stehen.
- `pebsStand` steht direkt hinter `PebsAktualisieren` und ist in allen peBs-Karten gleich.

## Beschriftung „Als bezahlt markieren“ (Wunsch des Nutzers, ab 1.51.2 und 1.96.1)

- Jeder Knopf, der eine Zahlung als bezahlt markiert, heißt überall „Als bezahlt markieren“ – im Reiter Zahlungen, in
  `pebs-zahlungen-karte` (Finanzen › Zu überweisen) und in der Zahlungsbox von Dokument und Mail (alle über
  `_zahlungKnoepfe`): offen/überfällig/teilweise (`z-bezahlt`, ab 1.51.2, vorher „Bezahlt“), „Vermutlich erledigt“
  (`z-bezahlt`, ab 1.96.1, vorher „Ist bezahlt“) und „Buchung fehlt“ (`z-bestaetigen`, ab 1.96.1, vorher „Ist bezahlt“).
  Rückmeldung am Knopf „✓ Als bezahlt markiert“ (beide Aktionen), Meldung nach `bestaetigen` „Als bezahlt markiert – der
  Hinweis „Buchung fehlt“ ist weg.“ (`kern._markierung_bestaetigen`). Neue Knöpfe dieser Art genauso nennen und die
  Hilfetexte („Wichtig zu wissen“, „So funktioniert's“) und README mitziehen.
- Bleiben, weil sie etwas anderes sagen: „Bar bezahlt“, „Trotzdem erledigt“ bzw. „Keine Zahlung gefunden – trotzdem
  erledigt“, „Keine Zahlung nötig“, „Wieder offen“; der Tag „Bezahlt“ in Paperless, der Filter „Bezahlt“ und die Gruppen
  „Bezahlt – Buchung wird gesucht“ und „Bezahlt & archiviert“. Die anderen peBs-Integrationen haben (Stand 27.12.2026)
  keinen solchen Knopf – „Bezahlt“ steht dort nur als Spalte, Überschrift oder Summe.
- Seit 27.12.2026 Grundregel für alle peBs-Integrationen, da wo es Sinn macht (Wunsch des Nutzers): Bekommt eine andere
  Integration einen Knopf, der etwas als bezahlt markiert, heißt er ebenso „Als bezahlt markieren“ – dieser Abschnitt ist
  das Vorbild.

## Veröffentlichung: Lizenz, Haftungsausschluss, keine echten Daten

Das Repo ist öffentlich. Seit 6.12.2026 gilt (so für alle peBs-Repos festgelegt):

- Lizenz MIT (Datei `LICENSE`). Die README endet mit dem Abschnitt „Haftungsausschluss“ (privates Hobbyprojekt,
  kostenlos und ohne Gewähr, Nutzung auf eigene Gefahr, darunter eine englische Zeile) – beim Überarbeiten der
  README stehen lassen.
- Tests, Beispiele und Kommentare nur mit erfundenen Namen und Orten (z. B. „Musterstadt“): keine echten Namen,
  Adressen, Koordinaten, Kennzeichen, Vertrags- oder Versichertennummern, Zugangsdaten oder Messwerte.
- Beispiele für Geburtsdaten und PDF-Passwörter nur erfunden (z. B. „01.01.1980“), nie aus echten Dokumenten.

## Nicht lesbare Zeilen von Kassenzetteln (Bonzeile ab 1.101.0)

- Wunsch des Nutzers (28.12.2026): Bei einer nicht lesbaren Zeile will er wissen, welche es ist, den Bereich als Bild daneben
  sehen und Formularfelder (Bezeichnung, Stückzahl, Einzelpreis, Kategorie). Eintrag und Felder liefert peBs Einkäufe ab
  1.11.0 (`logik.unlesbar_eintrag`, Feld `ausschnitt`: `paperless_id`, `nr`, `preise` aller Zeilen), das Bild kommt von hier.
- `bonzeile.py`: sucht die Preise aller Zeilen der Reihe nach im Textteil der archivierten PDF (längste gemeinsame Folge, so
  ist auch bei gleichen Preisen klar, welche gemeint ist), schneidet die Zeile aus dem Scan und unterlegt sie hell. Preis
  nicht gefunden: Bereich zwischen den Nachbarn (`genau` False). Kein Text oder kein Scan: 404, die Karte zeigt kein Bild.
- Ansicht `/api/pebs_assistent/bonzeile/{pid}/{nr}/{preise}` (nur Dokumente aus der Liste), Dienst `bonzeile` nur zum Prüfen.
- `seiten.py` ab 1.101.2: lange, schmale Seiten (Kassenzettel, in A4-Breite abgelegt) gelten ab 400 Pixel Breite als Scan,
  auch unter 90 dpi – vorher bekam Claude von solchen Bons nie ein Bild. Grund für „nicht gefunden“: Dienst `bonzeile`, `diagnose`.
- Dienst `dokument_stand` (`paperless_ids`) für die Paperless-Ordnung in peBs Strom & Wasser ab 1.33.0: Eintrag, Ort in
  Synology Drive, offene Aufgaben, abgeschlossen. Felder nicht umbenennen, ohne dort mitzuziehen.

## Gemeinsame Bausteine (Stand 28.12.2026)

- `PebsPosition` ab 1.99.1 (28.12.2026) wieder gleich wie in allen peBs-Karten (aus peBs Einkäufe): fängt `wurzel.innerHTML = …` ab und hält die Höhe der Karte, bis die neue `ha-card` ihren Inhalt zeigt; beim Tippen gelten zuerst Elemente mit `data-…`/`id`, dann erst Klassen; kennt „Weitere zeigen“-Knöpfe: Mit dem Attribut `data-pebs-weiter` am Knopf (bei Umschaltern nur zugeklappt) hält er fest, was über dem Knopf steht, und neue Zeilen wachsen nach unten. Hier ohne Wirkung, weil die Karte `PebsPosition.anbinden` nicht aufruft.

## Belegformular ab 1.106.0 (mit peBs Einkäufe ab 1.14.0)

- Wunsch des Nutzers vom 29.12.2026 („eindeutig und endgültig“, Anlass: ein Bon, von dem die Texterkennung nur die Preise
  las): jeder Kassenbeleg als Formular, das er jederzeit von Hand ändern kann – Kopf (Belegdatum, Zahlungsvermerk,
  Absender, Gesamtsumme, MwSt., Netto, Brutto), je Zeile Stück, Einzelpreis, Gesamtpreis, Bezeichnung, daneben wohin es in
  der Einkaufsauswertung gehört (Auswahl mit Suchen beim Tippen und „Neu anlegen“, kein Paperless-Tag), ein großes Feld
  „Nicht für die Auswertung benötigte Textbereiche“. Kann Claude alles zuordnen, schließt sich der Beleg selbst ab; sonst
  Foto und Formular nebeneinander, „Speichern“/„Abschließen“, und der Beleg kommt wieder, bis er abgeschlossen ist.
- **Grundregel des Nutzers (29.12.2026, für alle peBs-Integrationen):** Alles, was er beim Import selbst entscheiden oder
  eingeben muss, steht nur noch hier im Assistenten – als Formular mit dem Unklaren (z. B. dem Foto) daneben. Andere
  Karten zeigen dafür höchstens einen Hinweis mit Sprung. Dies ist der erste Fall; weitere Integrationen folgen.
- Aufteilung: Die Regeln und Werte liegen in peBs Einkäufe (`beleg.py` dort: Formular, Speichern, von selbst
  abschließen, eigene Kategorien, Tags je Kategorie). Hier: Anzeige, Paperless und Claudes Lesung.
- Karte: Feld `beleg` eines Eintrags in „Zu entscheiden“ → `_belegHtml(f, pfad, schl)` (README „Belegformular in „Zu
  entscheiden““). Eingaben in `this._form["beleg:<Bon>"]` (`k.<Kopffeld>`, `z.<Zeile>.<Feld>`, `rest`) wie bei den
  anderen Formularen – so überstehen sie das Neuzeichnen; Zeilen (neu, gelöscht) in `_belegZeilen`. Ohne Neuzeichnen
  (die Schreibmarke bleibt): Liste unter „Gehört zu“ (`_belegKatZeigen`: filtert beim Tippen über Name und Beispiele,
  springt beim Öffnen zur gewählten, „… neu anlegen“ → `pebs_einkaeufe.beleg` mit `kategorie_neu`), Mitrechnen von
  Stück, Einzelpreis, Gesamtpreis und die Zeile „Die Zeilen ergeben …“ (`_belegVerdrahten`, `_belegSummeHtml`).
  Gespeichert wird der Name der Kategorie und beim Einsammeln (`_belegWerte`) zur Kennung aufgelöst. Bis 1.108.0 war
  von mehreren Belegen der erste offen; ab 1.109.0 sind alle zu (`_belegAuf`), siehe „Jede Zeile an ihrem Platz und
  zugeklappt“ unten: jedes offene Formular lädt sein Bild. Im
  aufgeklappten Dokument steht „Beleg bearbeiten“ (`_belegDokHtml`, `_belegHolen` → Dienst `beleg` mit `holen`) – auch
  für abgeschlossene. Anordnung über Container-Abfrage: ab 720 px Breite der Karte Beleg links (bleibt beim Rollen im
  Bild; ab 1.108.0 mit Teiler zum Ziehen, siehe „Volle Breite und Teiler ab 1.108.0“), sonst oben. Erklärung: „Belegformular – so geht's“ im Formular, dazu „Wichtig zu wissen“ und „So
  funktioniert's“ (Zu tun) – bei Änderungen alle drei und die Karte von peBs Einkäufe mitziehen.
  Im Browser prüfen: `tests/browser_beleg.py` (mit `tests/browser_beleg.html`, erfundene Daten).
- Ab 1.108.1 („keine Antwort“ in „Zu entscheiden“): In `_entsLaden` hing von 1.106.0 bis 1.108.0 das `else` an der
  Abfrage nach `beleg_listen` – jede Integration ohne Auswahllisten (alle außer peBs Einkäufe) bekam zusätzlich den
  roten Kasten „keine Antwort“, obwohl sie geantwortet hatte (dem Nutzer am 29.12.2026 bei Fahrtenbuch und
  Claude-Aufgaben aufgefallen). Der Kasten steht nur noch bei `ok` ≠ true oder einem Fehler des Aufrufs. Test:
  `test_keine_antwort_nur_ohne_antwort` (`tests/test_paket.py`).
- Volle Breite und Teiler ab 1.108.0 (Wunsch des Nutzers vom 29.12.2026: am Tablet die ganze Breite des Geräts nutzen,
  vor allem für vergrößerte Belege, und die Mitte zwischen Beleg und Formular verschieben können; nur Karte):
  `ha-card` hat keine Höchstbreite mehr – nur mit Klasse `schmal` 1100 px. Knopf `data-aktion="breite"` oben rechts neben
  „Neu laden“, je Gerät in `localStorage` (`BREITE_SPEICHER`: „schmal“ | „voll“, Standard voll; `_merkLesen`/`_merkSetzen`).
  Das Dashboard „Persönlicher Assistent“ ist eine Panel-Ansicht, begrenzt also selbst nicht. Teiler: `.beleg-spalten` hat ab
  720 px drei Spalten (Beleg | `.beleg-griff` 24 px | Formular), der Anteil des Belegs steht als `--beleg-teil` im
  `style` (aus `this._belegTeil`, `BELEG_TEIL_MIN`–`_MAX`, Standard `BELEG_TEIL_STANDARD`; je Gerät in
  `BELEG_TEIL_SPEICHER`). `_belegGriffVerdrahten` (aus `_belegVerdrahten`): Zeigerereignisse mit `setPointerCapture`,
  `touch-action: none`, beim Ziehen wird nur die CSS-Variable gesetzt – nie neu zeichnen (Eingaben und Schreibmarke
  bleiben); Loslassen merkt den Wert und ruft `_pdfsNeuZeichnen` (PDFs sind auf die Breite ihres Platzes gezeichnet, Bilder
  folgen über Prozent von selbst). Doppeltipp (selbst erkannt, kein `dblclick` – das kommt am Tablet nicht verlässlich)
  stellt zurück, Pfeiltasten 2 %. Ohne Bild (`ohne-bild`) eine Spalte, unter 720 px kein Griff (Beleg oben). In den Tests
  ist `ha-card` kein eigenes Element, deshalb `display: block` im CSS. Erklärt in „Belegformular – so geht's“, „Wichtig zu
  wissen“ und „So funktioniert's“ (Zu tun). Die anderen Karten des Dashboards (FRITZ!Box, Paperless-Ordnung) und die
  übrigen peBs-Karten haben ihre Breite noch – bei Wunsch dort ebenso (`ha-card.schmal`).
- Jede Zeile an ihrem Platz und zugeklappt ab 1.109.0 (mit peBs Einkäufe ab 1.15.0; Wunsch des Nutzers vom 29.12.2026,
  Anlass: ein Bon, bei dem der Text von Zeile 1 mit dem Preis von Zeile 2 und einem aus dem Dateinamen geratenen Namen in
  einer Formularzeile stand und eine Zeile ohne lesbaren Preis ganz fehlte). **Feste Regel:** je Artikelzeile des Belegs
  genau eine Formularzeile, in der Reihenfolge des Belegs, mit allen Feldern; eingetragen wird nur, was in genau dieser
  Zeile zu lesen war – nichts raten, nichts aus anderen Zeilen, Dateinamen oder Titeln. `EINKAUF_ANLEITUNG` („Zeile für
  Zeile“) sagt das Claude; `einkauf_pruefen` behält Positionen ohne Preis (`preis` 0, `preis_fehlt: true`) und ohne Text
  (`text` „(nicht lesbar)“) – nur ganz Leeres fällt weg. Karte: `_belegHtml` zeigt je Zeile Chips aus `offen_arten`
  („Preis fehlt“, „Bezeichnung fehlt“, „Zuordnung fehlt“), leere Preisfelder, Knopf „Zeile darüber“
  (`beleg-zeile-neu` mit `data-wert` = Zeile, fügt davor ein; ohne `data-wert` unten anhängen) – die Nummern zählen
  neu, die Reihenfolge geht so an `speichern`. Zugeklappt: Alle Formulare unter „Zu entscheiden“ sind zu
  (`_belegAuf` allein entscheidet; „der erste ist offen“ gibt es nicht mehr – der Nutzer wischte beim Rollen über die
  Felder); zugeklappt zeigt `_belegKurzHtml` nur die Liste „Noch offen“, „Beleg prüfen“ klappt auf, „Formular zuklappen“
  steht oben und unten. Nicht wieder von selbst aufklappen. Browsertest `tests/browser_beleg.py` deckt beides ab.
- Paperless: `daten["belege"]` (Paperless-Kennung → stand, tags, gesetzt = Kennungen der von hier gesetzten Tags).
  peBs Einkäufe meldet mit `beleg_stand` (`logik.beleg_stand_sauber`): offen → nichts tun; abgeschlossen mit `tags` →
  `_beleg_tags` setzt sie (fehlende anlegen, früher von hier gesetzte, die nicht mehr passen, wegnehmen; fremde Tags
  bleiben), Ereignis `pebs_assistent_paperless_geaendert`; abgeschlossen ohne `tags` (Belege von vor dem Formular) →
  nichts ändern. Nicht angekommene schickt peBs Einkäufe wieder (`ok_ids`), nach `BELEG_TAG_VERSUCHE` Fehlschlägen gilt
  es als angekommen (Fehler in `belege[…].fehler`). Aus dem Posteingang nimmt das Dokument danach die Regel in Home
  Assistant (Abschnitt „Paperless-Posteingang“), nicht dieser Code.
- Solange das Formular offen ist (`_beleg_wartet`, nur wenn es `pebs_einkaeufe.beleg` gibt – sonst alles wie bisher):
  `_paperless_eintragen` setzt Claudes `paperless.tags` nicht (Titel, Absender, Typ schon), `_nichts_grund` gibt „beleg“
  (kein „Fertiges schließt sich selbst ab“), `ordnung_ablauf.ohne_belege` nimmt das Dokument aus allen Befunden der
  Paperless-Ordnung, `dokument_stand` liefert `beleg` offen | abgeschlossen. Ein eben ausgewerteter Beleg, den peBs
  Einkäufe noch nicht gemeldet hat, gilt als offen.
- Claude: `EINKAUF_ANLEITUNG` verlangt zusätzlich mwst, netto, brutto, vermerk, rest und sagt, dass `paperless.tags`
  bei Belegen leer bleibt (`einkauf_pruefen` übernimmt die Felder; `rest` zeilenweise maskiert). Kein neuer Dienst für
  Claude, die Arbeitsanweisung ist unverändert.
- Geplante Aufgabe „Paperless – Tags vergeben“ (nicht in diesem Repo): überspringt seit 29.12.2026 Kassenbelege – sie
  fragt `pebs_assistent.dokument_stand` und lässt alles mit `beleg` ≠ "" aus. Feld nicht umbenennen, ohne den
  Aufgabentext anzupassen.
- Ändern sich Felder des Formulars oder der Dienste `beleg`/`beleg_stand`: im Repo peBs-ha-einkaeufe (`beleg.py`,
  `kern._belege_melden`, `kern._beleg_dienst`) mitziehen. Tests: `tests/test_beleg.py`.

## Auswahllisten von A bis Z (gemeinsamer Baustein, ab 1.110.0)

- Regel für alle peBs-Karten (Wunsch des Nutzers vom 30.12.2026): alle Pull-Down-Felder alphabetisch von A bis Z – deutsch
  sortiert, Groß/klein egal, Umlaute beim Grundbuchstaben, Zahlen nach ihrem Wert.
- Baustein `PebsAz` (steht vor „✕ zum Leeren“, in allen peBs-Karten gleich – Änderungen überall mitziehen), eingebunden mit
  `PebsAz.anbinden(…)` direkt nach `PebsLeeren.anbinden(…)`. Er sortiert nach jedem Zeichnen jede `<datalist>` und jedes
  `<select>` mit dem Attribut `data-pebs-az`; die Auswahl bleibt erhalten. Oben bleiben Einträge mit leerem Wert („alle“,
  „automatisch“, „bitte wählen“), unten Einträge zum Neuanlegen (Wert beginnt mit „+“ oder „__“, oder ist „-“).
- Kein `data-pebs-az` bekommen Listen mit eigener Reihenfolge: Zeiträume, Jahre, Sortierung, Zustand, Einheiten, Stufen,
  Ja/Nein. Eine `<datalist>` mit eigener Reihenfolge bekommt `data-pebs-az="aus"`.
- Hier gekennzeichnet – `pebs-assistent-karte.js`: `class="vt-wahl"`, `class="feld" name="m-ziel"`, `class="feld" name="postfach"`, `class="feld" data-key="${esc(fk)}" data-feld="${p}fuer"`.
- Neue Auswahllisten mit Namen (Personen, Kategorien, Konten, Gruppen …) immer mit `data-pebs-az` anlegen. Vorbild für
  Sortieren schon beim Erzeugen: peBs Geräteverwaltung (`az`, `azPaare`). Erklärt zugeklappt in der Hilfe der Karte
  („Auswahllisten von A bis Z“).

## Fragezeichen und Zahnrad (ab 1.112.0, gemeinsamer Baustein `PebsLeiste`)

- Regel des Nutzers für alle peBs-Karten (30.12.2026, Muster: peBs FRITZ!Box-Infos 1.14.0): Erklärungen stehen nur hinter
  einem Fragezeichen, Einstellungen nur hinter einem Zahnrad – beide rechts außen in einer schmalen Zeile über der Karte.
  Der Bereich geht direkt darunter auf: Erklärungen grün umrandet, Einstellungen blau (`#1976d2`), Kopf- und Fußzeile in
  der Rahmenfarbe, beide schließen auf ganzer Breite; Abschnitte als Balken.
- Bausteine `PebsKlappen` und `PebsLeiste` (unverändert aus peBs Familienaufgaben 1.25.0, Stand wie peBs-ha-youtube
  1.26.5) stehen in beiden Kartendateien (in `pebs-assistent-karte.js` nach „Auswahllisten von A bis Z“, in
  `pebs-paperless-ordnung-karte.js` vor „✕ zum Leeren“). `PebsKlappen.anbinden(shadowRoot)` in jeder Karte – gilt für
  jedes `<details>`; keine eigenen Pfeile mehr (`pebs-hilfe-pfeil`, `ca-pfeil` entfernt).
- Hauptkarte (`PebsAssistentKarte`): `_render()` ruft nach `_einsetzen(…)` `_plZeichnen()`. `hilfe` = [„Zum Reiter „…““,
  `_hilfeTab(tab)`], [„Allgemein“, `_hilfeAllgemein()`]; `einst` = `_einstellungenHtml()` (in try/catch), `einstHilfe` =
  `_hilfeTab("einstellungen")`. Ohne `schonen`: Der blaue Bereich wird bei jedem `_render` neu gesetzt und wie der Rest
  in `_verdrahten` gebunden; während in ein Feld getippt wird, zeichnet `_renderSchonend` ohnehin nicht neu.
  `neu` setzt vor `_render()` `this._ruhe = { liste: [], fokus: "" }` – sonst hielte das eigene Position-Halten
  (`_ruhigVorher`) die Karte fest und der neue Bereich läge über dem Bild.
- Den Reiter „Einstellungen“ gibt es nicht mehr (nicht in `TABS`). `_einstOeffnen(anker)` öffnet den blauen Bereich und
  rollt zu dessen Anfang bzw. gleitet zum Abschnitt (`data-anker="e:…"` wie bisher); dorthin führen `data-aktion="tab"
  data-wert="einstellungen"` (alle bisherigen Links), `_zuPdfPasswort()` und `tab: einstellungen` in der
  Kartenkonfiguration (`_einstAuf`). In „Zu überweisen“ (`nur_tab`) springen sie wie bisher in den Assistenten.
  „Als Standard“ erkennt die Einstellungen an `el.closest("#pl-einst-inhalt")`.
- „Zu überweisen“ (`PebsZahlungenKarte`): nur Fragezeichen („Zu dieser Karte“), keine eigenen Einstellungen.
- Chat-Archiv (`PebsChatArchivKarte`): `_caLeiste()` (in `_caKopfZeichnen`) – `hilfe` = `_caHilfeHtml()`, `einst` =
  Inhalt von `_caEinstellungenHtml()` ohne `<details>`-Rahmen („Ordner in Synology Drive“), `schonen: true` (die Karte
  zeichnet nur Teile neu und fängt Klicks an der Wurzel ab). Beides steht nicht mehr unter der Liste.
- Paperless-Ordnung: als eigene Karte Fragezeichen mit „Wichtig zu wissen“; eingebettet im Assistenten (`_nurAufgaben`)
  bleibt „So funktioniert's“ im Kasten (eigener Schattenbaum) und es gibt keine Zeile.
  Ab 1.122.1 steht in „Wichtig zu wissen“ auch der Inhalt der früheren Dashboard-Erklärung „Neu (29.12.2026): Hier nur noch
  ansehen“ (Wunsch des Nutzers vom 2.1.2027: zusammenführen, danach dort löschen). Die zweite, „Der Posteingang räumt sich
  selbst auf“, bleibt eine Karte `custom:pebs-erklaerung` im Dashboard (Text in Feldern änderbar) und erscheint über
  deren Schalter `im_fragezeichen` als weitere Zeile im Fragezeichen dieser Karte.
- `pebsEinstellungenPlatz()` = `PebsLeiste.platz(this)` und `pebsVersion` in allen vier Karten („peBs Menü-Zahlen“ hängt
  dort seine Schalter ein).
- Kleines Fragezeichen am Kasten (ab 1.113.0, Wunsch des Nutzers vom 31.12.2026 – gilt für alle peBs-Karten, wo ein
  einzelner Kasten eine eigene Erklärung hat): keine Zeile „… – so geht's“ mehr, sondern ein kleines grünes Fragezeichen
  rechts in der Überschrift des Kastens (Tippfläche 40 px; offen gefüllt, zu nur Umriss). Die Erklärung geht grün umrandet
  direkt unter der Überschrift auf, ein zweiter Tipp oder die Zeile „Zuklappen“ schließt sie. Baustein in der Karte:
  `_hilfeK(key, titel, punkte, nachsatz)` → `{ knopf, text }`, Zustand `_hkOffen`, Aktion `hk` (zeichnet neu), Stil
  `.hk-knopf`, `.hk-text`, `.hk-zu`, `.hk-zeile`. Wo Überschrift und Erklärung an verschiedenen Stellen entstehen, stehen
  die Platzhalter `HK_KNOPF`/`HK_TEXT` im HTML und `_hkEin(html, hk)` setzt sie ein (ohne `hk` fallen sie weg).
  Schlüssel je Dokument (`person:<id>`, `ablesen:<id>`, `verteilung:<id>`, `steuer-box:<id>`, `ablage:<id>`,
  `giro:<id>`, `beleg:<Bon>`), sonst fest (`haushalt`, `pdf-passwort`, `m-sammel`, `plo`, `dubletten-<Ort>`,
  `ent-<Domain>-<Gruppe>`). Kein Knopf im Knopf: in `h4.ent-kopf` (kein `<button>`) handelt das innerste `data-aktion`;
  bei „Paperless aufräumen“ ohne Fragen (Balken ist ein Knopf) steht das Fragezeichen in einer eigenen kleinen Zeile
  darunter. Die Punkte zu „Paperless aufräumen“ liefert `PebsPaperlessOrdnungKarte.hilfePunkte()` (statisch) – die
  eingebettete Karte zeigt selbst keine Erklärung mehr. Neue Kästen mit Erklärung genauso bauen, nicht mit `_hilfe(…)`;
  `_hilfe` ist nur noch für „Wichtig zu wissen“ und „So funktioniert's“ hinter dem Fragezeichen über der Karte.
  Geprüft am 31.12.2026 im Test-Browser mit erfundenen Daten (Dokument mit allen Kästen, Dubletten, „Zu entscheiden“,
  Einstellungen, Handy-Breite, Belegformular-Test); GiroCode, Sammelaktion der Mails und „Paperless aufräumen“ nur am
  Code geprüft.
- Geprüft am 31.12.2026 im Test-Browser (echtes Chrome, `tests/browser_beleg.html` mit erfundenen Daten): alle 6 Reiter
  mit Erklärungen, Einstellungen öffnen, „Als Standard“ speichert, `_zuPdfPasswort`, `_einstOeffnen` rollt nach oben,
  Zu überweisen, Chat-Archiv, Paperless-Ordnung. Nicht geprüft: Einstellungen mit echten Daten (Postfach, Haushalt,
  Anweisung), eingebettete Paperless-Ordnung, Handy; im echten Home Assistant vom Nutzer noch nicht angesehen.

## Sprung direkt zum Eintrag (ab 1.114.0)

- Wunsch des Nutzers vom 31.12.2026: Alle Fragen und Entscheidungen der peBs-Karten zentral hier; ein Tipp in der
  anderen Karte springt nicht nur zur Übersicht oder zur Gruppe, sondern genau zum Eintrag.
- `window.pebsAssistent.oeffnen(hass, { ansicht: "entscheiden", ziel: DOMAIN, gruppe, eintrag: <id> })` setzt
  `pebs_eintrag`. Karte: `_kontextLesen` (Feld `eintrag`), `_kontextEintragKey`/`_kontextEintrag`, in `_entsLaden`
  einmal `_zielSetzen` auf `[data-anker="ent:<domain>|<gruppe>|<id>"]`, in `_entHtml` die Klasse `ziel` (umrandet),
  in `_kontextHtml` die Zeile „… ist unten umrandet“ bzw. „… nicht mehr offen“.
- Die `id` ist die des Eintrags aus `assistent_offen` der Integration – sie muss über Neuladen hinweg gleich bleiben.
- Was bleibt in den Karten (Entscheidung des Nutzers, 31.12.2026/1.1.2027): Korrekturen und reines Eintragen;
  Bestellliste, Ordnerstruktur, Portainer-Updates, YourLoops, Urlaubsmodus, Familienaufgaben, Warmwasser,
  Logs-Auswertung (samt Neustart-Zentrale) und Update-Überwachung bleiben ganz, wie sie sind.
- In der Karte erklärt unter „Wichtig zu wissen“ („Sprung direkt zur Entscheidung“).

### Auch zu Zurückgestelltem und Erledigtem – und genau dorthin zurück (ab 1.126.0, Regel für alle peBs-Karten)

- Anlass (Nutzer, 2.1.2027, „Im Berater ansehen“ an einem zurückgestellten Hinweis von peBs Kontoauszüge): Der Sprung suchte nur
  unter den offenen Einträgen, blieb oben stehen und behauptete „nicht mehr offen“; „Zurück“ landete im ersten Reiter. Wunsch:
  hin genau zum Eintrag, zurück in denselben Reiter zu demselben Eintrag – ist er erledigt, zum nächsten. In allen Karten.
- **Hin:** `_kontextEintrag` findet auch `verworfen` (`wo`: offen, spaeter, zu); `_sprungZeigen` klappt dafür „Zurückgestellt“
  bzw. „Erledigt“ auf (`_verworfenHtml`, Schlüssel `<domain>|<gruppe>|spaeter` bzw. `<domain>|<gruppe>`). Zurückgestellt ist ein
  Eintrag mit `spaeter: true` oder „· später …“ in `unter` (`_istSpaeter`) – neue Integrationen: eines von beiden liefern.
  Der Bereich des Sprungs wird zuerst geladen und sofort gezeigt; `rueckweg.halten` hält den Eintrag oben im Bild, bis alle
  Integrationen geantwortet haben und nichts mehr nachrückt (vorher rutschte er durch nachladende Dokumente weg).
- **Zurück:** `frontend/pebs-rueckweg.js`, geladen mit der Karte auf jedem Dashboard. `oeffnen` ruft `merken`: Aus dem letzten
  Tipp folgen Karte, Knopf und die gleichartigen Knöpfe davor/danach; dazu die Ansicht der Karte (Felder, auf die `FELDER`
  passt: Reiter, Person, Filter, Suche, Aufgeklapptes). Die Kennung steht als `?pebs_rueck=…` im Link zurück und in der
  Adresse der Ausgangsseite (Zurück-Geste). `stand` merkt sich, was inzwischen erledigt ist. Nur im Browser (localStorage).
- **Die anderen Karten müssen nichts tun**, solange ihr Knopf seine Kennung in einem `data-`Merkmal trägt (`data-aktion="berater|<id>"`
  oder `data-id`) und dieselbe `eintrag`-Kennung an `oeffnen` geht. Felder mit neuen Namen für Reiter oder Filter: entweder in
  `FELDER` aufnehmen oder in der Karte `pebsZustand() { return ["_meinFeld"]; }`. Öffnet eine Karte ein Fenster außerhalb von
  sich, heißt dessen Feld `_dlgHost`.
- Jede Kennung, zu der eine Karte springt, muss in `assistent_offen` stehen (`eintraege` oder mit `mit_verworfen` in `verworfen`) –
  sonst endet der Sprung im Leeren. Am 2.1.2027 mit echten Daten für alle 15 Karten geprüft (rund 200 Knöpfe hin und zurück);
  einzige Ausnahme war peBs Einkäufe, dort mit 1.21.2 behoben.
- Test: `python tests/browser_rueckweg.py` (Musterkarte; offen, zurückgestellt, erledigt, beantwortet, Zurück-Geste, Neuladen,
  Fenster). Erklärt unter „Wichtig zu wissen“ („Sprung direkt zum Eintrag – und genau dorthin zurück“).

## „Claude fragen“ unter „Zu entscheiden“ (ab 1.123.0, gilt für alle Integrationen)

- Anlass (Nutzer, 2.1.2027: „kann ich hier nicht mehr Claude fragen“): Seit die Hinweise hier statt in den Karten beantwortet
  werden (1.114.0), fehlte an ihnen die Leiste „Weitergeben“. Er schrieb seine Frage in die Notiz – die liest niemand.
- `_entWg(a, g, e)` hängt die Leiste (Kopieren, Teilen, Als Aufgabe, Claude fragen) unter jeden offenen Eintrag aus
  `assistent_offen` – nicht an abgeschlossene und nicht an den Eintrag im aufgeklappten Dokument. Die Integrationen müssen
  dafür nichts tun. Text = `_entFrageText(e)`: alles Sichtbare samt Tabelle und Einzelheiten (höchstens 15 Zeilen).
- Kennung = `<Art>:<id>` mit `quelle` = Name der Integration. `ENT_FRAGE_ART` nennt die Bereiche, deren Karte dieselbe
  Kennung nutzt (`hinweis:`, `vorsorge:`, `befund:`) – Fragen, Antworten und die orange Zahl stehen dann an beiden Stellen.
  Zieht ein weiterer Bereich aus einer Karte hierher um, dort die bisherige Kennung eintragen.
- `hinweis:`-Einträge tragen `erledigen`, wenn die Integration `eintrag_erledigt` hat. `ERLEDIGT_ANLEITUNG` erlaubt das
  Abhaken seit 1.123.0 auch, wenn er einen Hinweis für falsch erklärt und Claude das nach dem Nachsehen genauso sieht.
- Feld `notiz` im Formular: überall der Zusatz „Wird nur gespeichert …“ (`_entFormHtml`).
- Regel: Zieht etwas aus einer Karte in den Assistenten um, vorher alle Knöpfe des Eintrags auflisten und mitnehmen.
- Test im Browser: `tests/browser_claude_fragen.py`. Erklärt unter „Wichtig zu wissen“ (Claude fragen unter „Zu entscheiden“).

## Zustand als helles Feld mit Liste (ab 1.115.0, gemeinsamer Baustein `PebsAuswahl`)

- Wunsch des Nutzers (1.1.2027): Auswahlfelder sollen überall aussehen wie „Gerätekategorie“ in peBs Geräteverwaltung –
  helles Feld mit Wert und Pfeil, darunter klappt die Liste auf. Vorlage war „Stand“ in peBs Hausanalyse Live 1.31.0; nach
  seiner Freigabe am 1.1.2027 in allen Karten mit Zustands-Auswahl in einem Rutsch eingebaut (Krankenkassenleistungen,
  Kontoauszüge, Strom & Wasser, Versicherungen, Google Play, Update-Überwachung, Logs-Auswertung, Assistent).
- `PebsAuswahl` steht vor „✕ zum Leeren“ und ist in allen diesen Karten gleich – Änderungen überall mitziehen. Eingebunden
  mit `PebsAuswahl.anbinden(this.shadowRoot, "select.st-wahl")` direkt nach `PebsLeeren.anbinden(…)`.
- Das `<select class="st-wahl">` bleibt im HTML der Karte und in den Tests, wie es ist: Der Baustein blendet es aus
  (`pebs-aw-quelle`), stellt dahinter `button.pebs-aw-knopf` und beim Antippen `.pebs-aw-box` (ab 9 Einträgen mit
  Suchfeld, Gruppen aus `<optgroup>`), setzt beim Antippen einer Zeile den Wert und löst `change` aus. Nach dem
  Neuzeichnen der Karte öffnet er eine offene Liste wieder (Schlüssel aus den `data-…`-Attributen des Felds).
- Weitere Auswahlfelder der Karte bekommen den Baustein über die Auswahl im zweiten Argument von `anbinden` – bisher
  bewusst nur der Zustand; die übrigen Felder (Zeitraum, Sortierung, Filter …) sind normale Auswahlfelder geblieben.
- Hilfe: „Wichtig zu wissen“ (Punkt „Zustand als helles Feld mit Liste“). Geprüft am 1.1.2027 nur der Baustein allein im
  Test-Browser (Handybreite), nicht diese Karte im Bild.

## „Für wen ist das Dokument?“ – eigene Gruppe unter „Zu entscheiden“ (ab 1.116.0)

Wunsch des Nutzers vom 1.1.2027: die Frage „Für wen?“ überall im Persönlichen Assistenten, wo es Sinn macht – beim
Assistenten selbst nur für Gesundheits-Dokumente (die meisten Briefe sind für niemand Bestimmtes).

- Der Assistent bietet jetzt selbst `pebs_assistent.assistent_offen` / `assistent_entscheiden` an (gleiche Form wie
  bei den anderen Integrationen); die Karte liest sie mit (`_anbieter()` schließt die eigene Domain nicht mehr aus).
- Gruppe `person` („Für wen ist das Dokument?“): `logik.person_frage_eintraege` – ausgewertete Dokumente, keine Mails,
  ohne Person (`person_von` leer und kein `fuer_hand`; „niemand Bestimmtes“ = `fuer_hand: ""` ist eine Antwort),
  `logik.gesundheit_dokument` (Wortteile in `art` und `paperless.dokumenttyp`, nicht im Titel; nicht bei
  „versicherung“, „beitrag“, „tierarzt“, „steuer“), hochgeladen ab dem festen Stichtag `PERSON_FRAGE_AB` = 2026-10-03
  (davor liegt der Altbestand). Ab 1.118.2 fest statt gleitender 90 Tage (Ja des Nutzers vom 1.1.2027): eine Frage
  bleibt stehen, bis sie beantwortet ist; es zählt `hochgeladen`, nicht das Datum auf dem Dokument. Ohne Personen in Home Assistant keine Einträge.
- Ab 1.118.1 nicht: Koch-/Backrezepte und Packungsfotos (`_GESUND_NICHT` „packung“, „etikett“; `auswertung.packung`) –
  die erste echte Liste hatte ein Kochrezept und drei Fotos derselben Packung; nach Person und Menge der Packungen
  fragt peBs Medikamente (Gruppe `packungen`, ebenfalls unter „Zu entscheiden“).
- Jede Frage nur einmal: Dokumente mit Ziel `krankenkasse` nicht, wenn peBs Krankenkassenleistungen selbst fragt;
  Laborbefunde (`auswertung.labor`) nicht, wenn peBs Laborwerte selbst fragt (`kern._eigene_entscheidungen`).
- Aktionen: `person` (Formular, Auswahl aus dem Haushalt) und `niemand` → beide über `_person_setzen` (wie der
  Dienst `person`); die Person gilt danach überall (Kostenaufstellung, Garantieliste). Ändern am Dokument („Für wen“).
- Verwandte Fragen der anderen: Medikamente `rezepte` (ab 1.31.0), Gehaltsabrechnungen `person` (ab 1.22.0),
  Krankenkasse `person`, Laborwerte `person`, Versicherungen Befund `daten_person`.
- Tests: `tests/test_kosten.py::test_fuer_wen_gesundheits_dokumente` und `::test_fuer_wen_im_assistenten`.

## `PebsAuswahl` Fassung 2 (ab 1.116.1)

- Nur der gemeinsame Baustein ist ersetzt (gleich in allen Karten damit): kann jetzt auch `<input list>` und „neu
  anlegen“ (`data-pebs-aw-neu`), gebraucht in Geräteverwaltung und Medikamente. Hier ändert sich nichts Sichtbares.
- Entscheidung des Nutzers (1.1.2027): In dieser Karte bleibt es beim Zustand – die übrigen Auswahlfelder nicht umbauen.

## „Stimmt nicht“ und eigene Antworten (ab 1.117.0)

- Wunsch des Nutzers (1.1.2027): „stimmt nicht“ und eigene Antworten nicht nur in der Hausanalyse, sondern in jeder
  Karte mit „Stand“/„Zustand“. In einem Rutsch eingebaut in Krankenkassenleistungen, Kontoauszüge, Strom & Wasser,
  Versicherungen, Google Play, Update-Überwachung und Logs-Auswertung (Vorlage: peBs Hausanalyse Live 1.28.0).
- `hinweise.py` (Block gleich in allen diesen Integrationen – Änderungen überall mitziehen): Zustand `falsch`
  („stimmt nicht“, Alias `stimmt_nicht`; Abschluss ohne Tun; Verbund: ignoriert). Eigene Antwort = Dienst-Wert
  `eigen:<Text>` (höchstens 60 Zeichen): `deuten` (Muster `DEUTUNG`, Reihenfolge zählt) → Zustand, sonst „zu klären“;
  „später“ ohne Tag = 30 Tage. Der Text steht als `eigen` an der Antwort und im Stand (`stand()`).
- Dienstschema: Der Zustand nimmt zusätzlich `eigen:…` (`vol.Match`). Mit Assistent: `assistent.py` – `FORM_ZUSTAND`
  mit `falsch`, Feld `eigene_antwort` (geht vor dem Zustand).
- Karte: `AUFGABE_STATUS` mit „stimmt nicht“; `select.st-wahl` trägt `data-pebs-aw-neu` (Neues über das Suchfeld von
  `PebsAuswahl`), `_hStatusWahl` schickt dann `eigen:<Text>`; `statusWahl(st, spaeter, eigen)` zeigt die Gruppe „eigene
  Antworten“ aus `EIGENE_ANTWORTEN` (gesammelt aus den Hinweisen, die eine tragen – keine eigene Liste im Speicher).
- Seit 1.118.0 wird daraus gelernt und nach Unklarem gefragt (nächster Abschnitt) – bis dahin bewusst nicht.
- Test: `tests/test_stimmt_nicht.py`. Karte nur mit `node --check` geprüft, nicht im Bild.
- Im Assistenten zusätzlich für die Aufgaben unter „Zu tun“ (ab 1.117.0): `logik.AUFGABE_STATUS` mit `falsch` (auch in
  `AUFGABE_ABSCHLUSS` und `AUFGABE_NICHT_GEMACHT` – bei Rechnungen wie „keine Zahlung nötig“; Claude darf es nicht
  vorschlagen). `kern.aufgabe_aendern` nimmt `status: eigen:<Text>` (gedeutet über `hinweise.deuten`, sonst „zu klären“,
  „später“ ohne Tag = 30 Tage), der Text steht als `eigen` an der Aufgabe, bis der Zustand wechselt. Karte:
  `statusWahl(st, a)` liest `a.eigen`. Paperless-Ordnung: `ordnung_beantworten` nimmt denselben Wert. Test:
  `tests/test_kern.py::test_aufgabe_stimmt_nicht_und_eigene_antwort`.

## Aus Antworten lernen, nach unklaren fragen (ab 1.118.0)

- Wunsch des Nutzers (1.1.2027): Die Karten sollen immer aus seinen Antworten lernen, und bei unklaren eigenen Antworten
  soll der Persönliche Assistent nachfragen – in allen eigenen Integrationen mit „Stand“/„Zustand“.
- `lernen.py` (gleich in Krankenkassenleistungen, Kontoauszüge, Strom & Wasser, Versicherungen, Google Play,
  Update-Überwachung, Logs-Auswertung, Assistent – Änderungen überall mitziehen; Vorlage Hausanalyse 1.28.0/1.30.0):
  Speicher `daten["lernen"]` = `wissen` (Antworten von Hand mit „stimmt nicht“, Notiz oder eigenem Text, höchstens 300) und
  `eigene` (Bedeutungen). Dieselbe Sache = Kennung ohne Datum (`spur`) oder gleicher Titel ohne Zahlen (`titel_spur`, nur zum
  Anzeigen). Ab zweimal „stimmt nicht“ zur selben Kennung: mittlere Stufe → Info, wichtige nie. Wird eine Antwort ersetzt
  oder zurückgenommen, fällt ihr Eintrag weg (`@lernend`).
- Unklar (`hinweise.deuten` leer) → Gruppe `antworten` in `assistent_offen` („Was bedeutet deine Antwort …?“, nur wenn es
  etwas zu fragen gibt); die Wahl gilt für alle gleichen Antworten, steht in `hinweise.GELERNT` und geht als Ereignis
  `pebs_antwort_bedeutung` an die anderen peBs-Integrationen – jede Frage nur einmal.
- Hier: Gemerkt wird nur, was über den Dienst `aufgabe` kommt (`kern._aufgabe_von_hand`), nicht, was Claude, Abgleich oder
  Automatik über `aufgabe_aendern` ändern. Dieselbe Sache = Text der Aufgabe und Absender (`aufgabe_titel`); angezeigt über
  `aufgaben_gelernt` (Dokumente, Mails) und `ordnung_kern._teilen` (Paperless aufräumen, Kennung `ordnung:<id>`). Claude bekommt
  `frueher_geantwortet` mit `offene_dokumente` und `offene_auftraege` (erklärt sich selbst, die Arbeitsanweisung bleibt gleich).
  Die Frage steht in `assistent_offen` des Assistenten selbst. Karte: `_aufgabeHtml`; Meldung aus `text` der Antwort.
- Karte: `wissenHtml` (blauer Kasten `.pebs-wissen`, Feld `wissen.satz`). Erklärt unter „Wichtig zu wissen“ („Lernt aus deinen
  Antworten“) samt Aufbewahrung. Neue Integrationen mit Hinweisen: `lernen.py` ebenso einbauen.
- Test: `tests/test_lernen.py`.

## Jede Frage bringt ihre Belege mit (ab 1.119.0, Regel für alle peBs-Integrationen)

- Kritik des Nutzers vom 2.1.2027: „Wie soll ich eine Person zuordnen, wenn du mir nicht mal sagst, um welche Abrechnung es
  geht?“ und „wenn da der Name drauf steht, warum fragst du mich da und guckst nicht selbst?“. Seitdem: erst selbst
  nachsehen, dann fragen – und jede Frage bringt Dokumente, Buchungen, Werte und Quellen mit. Ein Problem, das er an einer
  Stelle aufdeckt, gleich in allen Integrationen beheben.
- Karte: `_entVerlaufHtml`/`_entVerlaufEinsetzen` (Feld `verlauf`, Verlaufskarte von HA über `loadCardHelpers`, gebaut erst im
  Bild), `_entQuellenHtml` (Feld `quellen`); `pfadOk` erlaubt 2000 Zeichen (lange Pfade aus Synology Drive).
- Dienst `fragen_pruefen` (`logik.fragen_ohne_belege`, `BELEG_FELDER`): nach jedem neuen Fragetyp aufrufen – 0 ohne Belege.
- Dienst `pebs_medikamente.rezept` bekommt `dokument`/`paperless_id` mit (`_rezepte_melden`); Sensor „In Arbeit“ nennt unter
  `fehler_dokumente` die Dokumente mit Problem und den Grund – gelesen von `pyscript/claude_aufgaben.py` (nur in Home Assistant).

### „Was bedeutet deine Antwort …?“ zeigt die Hinweise dazu (ab 1.119.1)

- `lernen.py` (gleich in allen Integrationen damit): Die Frage bringt unter `details` die Hinweise mit, bei denen so geantwortet
  wurde – Titel, Tag, Text, Notiz (Regel vom 2.1.2027: Jede Frage bringt alles zum Beantworten mit).

## Dokument laden, ohne hängen zu bleiben (ab 1.121.0, gemeinsamer Baustein `PebsLaden`)

- Wunsch des Nutzers vom 2.1.2027: Ein Dokument blieb öfter bei „Wird geladen …“ stehen, und nur das Neuladen der ganzen Seite
  half – danach war alles zu, was offen war. Ursache: `fetch` ohne Zeitgrenze; der hängende Abruf blieb auch nach Zu- und
  Aufklappen gemerkt und hielt eine der wenigen gleichzeitigen Verbindungen des Browsers besetzt.
- Baustein `PebsLaden` (steht vor „✕ zum Leeren“, Beschreibung in seinem Kopf) – gleich in Assistent, Geräteverwaltung,
  Garantieablaufliste und Krankenkassenleistungen; Änderungen überall mitziehen, für neue Vorschauen unverändert übernehmen:
  „Neu laden“ lädt nur dieses Dokument; nach 20, 40 und 90 Sekunden ohne Lebenszeichen wird wirklich abgebrochen
  (`AbortController`) und von selbst neu versucht; danach steht da, woran es hing (Anmelden, Abholen, Öffnen).
- Hier: `_entDokLaden` (lädt), `_entDokNeuLaden` (Knopf; Zoom und Seitenzahl bleiben), `_entDokLeeren`/`_entDokWeg` (brechen
  ab). Was sich nicht laden ließ und zugeklappt wird, vergisst `_entDoksEinsetzen` – Aufklappen versucht es frisch.
- Nie wieder eine Vorschau mit eigenem `fetch`/`getDocument` bauen – `test_vorschau_haengt_nicht` prüft das.
- Erklärt zugeklappt unter „Wichtig zu wissen“ (Punkt „Dokument neu laden“). Geprüft im echten Browser mit einem Abruf, der nie
  antwortet (`tests/browser_laden.py` im Repo peBs-ha-assistent); den ursprünglichen Hänger beim Nutzer hat niemand gemessen –
  steht bei ihm „hing beim …“, ist das der nächste Anhaltspunkt.

## Signierte Links gelten mindestens eine Stunde (ab 1.119.2, Regel für alle peBs-Karten)

- Anlass 2.1.2027: Vorschauen luden mit `auth/sign_path` und `expires: 120`; die Abrufe kamen erst nach Ablauf an. Home
  Assistant zählt jeden abgelaufenen Link als falsche Anmeldung (`http.ban`) und sperrte die Internet-Adresse des Hauses
  (403 in der App, für alle Geräte im WLAN über Nabu Casa). Deshalb nie kürzer als `expires: 3600`.
- Die Sperre steht in `/config/ip_bans.yaml` und bleibt über einen Neustart bestehen; aufgehoben ist sie erst, wenn der
  Eintrag dort gelöscht und Home Assistant danach neu gestartet ist.

## Gemeinsame Ansicht ab 1.122.0 (Regel für alle peBs-Karten)

- Wunsch des Nutzers vom 2.1.2027: „Drucken“ und Zoomen mit zwei Fingern in allen Karten, in denen ein Dokument, ein Foto
  „oder sonst irgendwas“ angezeigt oder geöffnet wird. Deshalb einmal hier statt in jeder Karte: `frontend/pebs-ansehen.js`
  (erst bei Bedarf geladen, `?v=VERSION`), Aufruf `window.pebsAssistent.ansehen(hass, {…})` oder das Merkmal
  `data-pebs-ansehen` (JSON) an einem Link, Knopf oder Bild – der Hörer dafür sitzt am `document` in der Karte und stoppt den
  Tipp (die Karte selbst sieht ihn nicht). Angaben: README „Für andere peBs-Karten“.
- Ab 1.127.0 Feld `sprung` (Angaben für `oeffnen`): Knopf „Im Assistenten“ in der Ansicht (`springen`: erst den eigenen Schritt im
  Verlauf zurücknehmen, dann springen). Damit öffnet „ansehen“ in den anderen Karten an Ort und Stelle, und der Weg zum Eintrag
  bleibt – Nutzer: Einkäufe, Laborwerte, Kontoauszüge.
- **Neue Stellen, die eine Datei zeigen oder öffnen, immer so bauen**, nie mit `window.open` auf eine Datei. Ausdrückliche
  Knöpfe „In Paperless“ und „Öffnen“ bleiben, wie sie sind.
- Ansicht: `<dialog>` in einem eigenen Element am `body`. PDF: eine leere Zeichenfläche je Seite, gezeichnet wird nur in der
  Nähe (`IntersectionObserver`, `zeichnen`), Entferntes gibt seinen Speicher frei. Bild bei 100 % ganz zu sehen. Text als
  gezeichnete Seiten (ab 1.124.0 `pebs-blaetter.js`), Ton mit Abspieler. Geladen wird mit `PebsLaden` aus der Karte (`hilfen.laden`). Zoom: Baustein `PebsZoom` (gleich wie in den anderen Karten). Die
  Vorschau in der Karte selbst hat weiter `_fingerZoom`; `_druckSeite` nutzt `druckBlatt` von hier.
- Zurück-Taste: `history.pushState` mit derselben Adresse, `popstate` schließt. Das `popstate` sehen auch Home Assistant und
  die Karten (abfangen geht nicht, ihre Hörer waren zuerst da) – sie tun bei gleicher Adresse nichts.
- Drucken: wie in der Vorschau, dazu „Anhalten“ und die Seitenzahl am Knopf (Handbücher). Schließen während des Druckens lässt
  ihn zu Ende laufen.
- Fremde Bilder (peBs News, BVB): `bild.py`, POST `/api/pebs_assistent/bild` – nur https, nur Bilder, jede Station geprüft mit
  `oeffentliche_adresse`. Geht das nicht, zeigt die Ansicht das Bild direkt, drucken geht dann nicht.
- `PaperlessAnsicht`: Dokumente, die in der Liste stehen, auch für Nicht-Administratoren (dieselbe Datei gibt ihnen schon
  `DateiAnsicht`); alle anderen Kennungen weiter nur für Administratoren.
- Nutzer (Stand 2.1.2027): Geräteverwaltung, Garantieablaufliste, Krankenkassenleistungen, Fahrtenbuch, Hausanalyse,
  Medikamente, News, BVB-Infos, Einkäufe, Gehaltsabrechnungen, Strom & Wasser, Versicherungen. Ändern sich Angaben, dort
  mitziehen.

## Blätter und Bilder ab 1.124.0 (Word, Excel, Listen, Logos, Videos)

- Wunsch des Nutzers vom 2.1.2027: auch Word, Excel, Logos und Videos zoomen und drucken, und die Listen von Krankenkasse,
  Versicherungen und Strom & Wasser direkt drucken statt über ein Browserfenster (das öffnet die App nicht).
- `frontend/pebs-blaetter.js` (erst bei Bedarf geladen, `?v=` wie die Ansicht) macht aus HTML, Text, .docx, .xlsx, .odt und .ods
  gezeichnete Seiten. Das Ergebnis **verhält sich wie ein PDF von pdf.js** (`numPages`, `getPage` → `getViewport`/`render`,
  `destroy`) – deshalb gelten Vorschau, Zoom, scharfes Nachzeichnen und Drucken unverändert. Nur Browser-Bordmittel (`DOMParser`,
  `DecompressionStream`), keine fremde Bibliothek; HTML wird nur gelesen, nie in die Seite gesetzt.
- Aufbau: `Satz` setzt „Streifen“ (Zeile, Bild, Tabellenzeile), `Buch` verteilt sie auf Seiten (Tabellenkopf auf jeder Seite, zu hohe
  Zeilen werden geteilt), `alsPdf` verpackt sie. Maße in Punkt. Breite Tabellenblätter: quer und `mal` (verkleinert, bis alle Spalten
  passen). `Luft` gibt zwischendurch ab, `MAX_ZEILEN` je Blatt.
- Word und Excel sind bewusst vereinfacht (`VEREINFACHT` steht in der Leiste): keine Diagramme, Formen, Spalten; Kopf- und Fußzeile
  des ersten Abschnitts auf jeder Seite. In Paperless liegende Office-Dateien zeigen weiter dessen PDF (besser) – das hier greift
  nur, wenn die Datei selbst kommt. Alte .doc/.xls gehen nicht (`istAltesOffice`).
- Listen anderer Karten: `window.pebsAssistent.liste(hass, { titel, html, quer })` öffnet gleich mit Druckangaben. Dort der Helfer
  `pebsListe` (false ohne Assistenten → alter Weg). Neue Druck-Knöpfe für Listen nur so bauen, nie mit `window.open` + `print()`.
- Jedes Bild auf den Dashboards: zwei Finger auseinander (bzw. Strg + Mausrad) → Ansicht. Hörer am `window`, am Ende des Wegs: Was die
  Geste selbst verarbeitet (`preventDefault`), behält sie; ausgenommen Landkarten (`.leaflet-container`), `touch-action: none` und
  `data-pebs-kein-zoom`. Logos sind klein – 40 px daneben zählt noch. Ein einzelner Tipp bleibt der Karte. Nicht auf `touchstart`
  mit `passive: false` umstellen: Dann wartet jedes Rollen der Seite auf die Karte.
- YouTube-Bilder holt `groesser()` in der größten Fassung. `bild.py` lässt ab 1.124.0 auch SVG zu (Vereinslogos): gezeigt nur als
  `<img>`, darin läuft kein Programm.
- Laufende Videos: Baustein `PebsVideoZoom` in peBs BVB-Infos (die einzige Karte, in der Videos laufen).
- Prüfen: `tests/browser_ansehen.py` baut Word und Excel selbst (python-docx, openpyxl) und braucht die Seitenangabe
  `user-scalable=no` wie Home Assistant – sonst zoomt der Browser die ganze Seite mit.

## Aufklappen statt Springen, Doppelpfeil an jeder Zeile (ab 1.125.0)

- Regeln des Nutzers (2.1.2027) für alle peBs-Karten: (1) „So wenig wie möglich rumspringen“ – was er antippt, öffnet sich
  genau dort als aufklappender Bereich; springen darf nur der Weg in den Persönlichen Berater. (2) Jede aufklappbare Zeile
  hat rechts einen Doppelpfeil (kein einfacher Pfeil links – der sieht aus wie ein Haken), reagiert auf ganzer Breite und
  hat unten eine Zeile „Zuklappen“, ebenfalls auf ganzer Breite.
- Baustein `PebsKlappen` (Stand 02.01.2027, gleich in allen Karten) kann das auch für Bereiche mit eigenem Verfahren:
  `${PebsKlappen.kopf(offen)}` in die Zeile oben (`kopf(offen, true)` mit dem Wort „aufklappen“, `kopf(offen, false, true)`,
  wenn der Inhalt in derselben Zeile steckt), `${PebsKlappen.fuss('data-aktion="…"')}` ans Ende mit denselben data-Angaben,
  `${PebsKlappen.kopfKlein(offen)}` an kleine Knöpfe. Keine eigenen `mdi:chevron-up/down` mehr in solche Zeilen.
- Baustein `PebsEinblenden` („An Ort und Stelle aufklappen“, gleich in allen Karten): `PebsEinblenden.fuer(this)` mit `.aktionen` (wer
  bekommt den Doppelpfeil) und `.orte`; beim Antippen `.umschalten(el, () => html)`, nach jedem Zeichnen und vor dem Anbinden der
  Klicks `.zeichnen()`, beim Wechsel des Reiters `.leeren()`.
- Buchungen zeigt `PebsVerbund.buchungen(this, id, filter, text)` als Zeile „Buchungen: …“ an Ort und Stelle (Filter wie im Dienst
  `pebs_kontoauszuege.buchungen`), nie mehr ein Sprung in die Kontoauszüge.
- Zeilen mit `.pfeil-a` (Aufgaben, Rückfragen, Zahlungen, Steuer): Ein Klick-Zuhörer im Konstruktor leitet den Tipp in die Zeile an den
  Doppelpfeil weiter; Knöpfe, Auswahl, Links und markierter Text sind ausgenommen. `_hierZeigen` öffnet Dokument bzw. Mail (Aktion
  `zeige`) an Ort und Stelle, `_buchungenHtml` die Buchungen; die Aktion `kontoauszug` gibt es nicht mehr.
