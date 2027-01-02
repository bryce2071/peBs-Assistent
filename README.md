# peBs Persönlicher Assistent für Home Assistant

Briefe, Rechnungen und Bescheide einfach in Home Assistant hochladen – auch als Handyfoto mit mehreren Seiten – oder
direkt in den Import-Ordner in Synology Drive legen; was ohne den Assistenten in Paperless landet (Scan-App, Mail-Regel
von Paperless), übernimmt er ebenfalls. Die Datei landet in **Synology Drive** (Import-Ordner) und in
**Paperless-ngx** (Texterkennung). Eine geplante **Claude-Aufgabe** wertet sie aus: Was ist es, was steht drin – und
vor allem: **musst oder solltest du etwas tun, bis wann?** Die Aufgaben stehen in der Karte und in einer To-do-Liste,
Titel, Absender, Typ, Datum, Tags und eine Notiz kommen nach Paperless. Auf Wunsch wird die Datei in Synology Drive
einsortiert (passender Ordner, neue Ordner bei Bedarf, sprechender Dateiname). Der Assistent ist der **eine
Posteingang** für die anderen peBs-Integrationen: Finanzguru-Exporte gehen an peBs Kontoauszüge, Tankbelege ans
Fahrtenbuch, Unterlagen der Krankenkasse, Versicherungen und Strom & Wasser an die passende Integration. Auch alle
**eingehenden E-Mails** landen hier: Claude beurteilt sie, prüft sie auf Spam und Phishing, schlägt ein Gmail-Label
und die Anhänge vor, die als Dokument abgelegt werden sollten, und Mails für Dexcom (in peBs Medikamente) gehen direkt
dorthin. Mails lassen sich als erledigt markieren, im Postfach löschen, in den Spam-Ordner verschieben – und von
Newslettern meldest du dich mit einem Tipp ab, sobald Absender und Link geprüft sind. **E-Rezepte** landen in einer
Rezeptliste mit dem Tag, bis zu dem sie gelten – aus Screenshots und Rezeptausdrucken, aus dem Teilen-Menü der
Home-Assistant-App oder von Hand.

*English: Upload letters, invoices and notices in Home Assistant (also multi-page phone photos) or drop them into the
Synology Drive import folder. The file is stored in Synology Drive (import folder) and Paperless-ngx (OCR). A scheduled Claude task analyses it: what it is, a short
summary and – most importantly – whether you must or should do something, and by when. Tasks show up in the card and
a to-do list; title, sender, type, date, tags and a note are written to Paperless. Optionally the file is filed into a
matching Synology Drive folder. Single inbox for the other peBs integrations (Finanzguru exports, fuel receipts, health
insurance, insurance and utility documents) – including all incoming e-mails (IMAP), judged by Claude (spam and
phishing check, suggested Gmail label, attachments to file as documents); mark mails as done, delete them or move them
to spam, and unsubscribe from newsletters (RFC 8058 one-click via Home Assistant) once sender and link are verified.
German e-prescriptions (E-Rezept) end up in a prescription list with their expiry date – from screenshots and
printouts, from the share menu of the Home Assistant app (access code removed) or entered by hand.
German user interface.*

> **Start von Home Assistant (ab 1.78.0):** Neu eingelesen wird erst, wenn Home Assistant fertig gestartet ist – so hält das
> Einlesen den Start nicht auf. Ein paar Minuten danach ist alles aktuell.

## Funktionen

- **Hochladen** in der Karte: PDF, Fotos (auch direkt mit der Handykamera, mehrere Seiten → ein PDF, Reihenfolge
  änderbar), Text- und Office-Dateien. Große Fotos werden vorher verkleinert.
- **Ablage**: Kopie in den Import-Ordner in Synology Drive (Standard `/home/Drive/HA Dokumentenimport`) und Import nach
  Paperless mit dem Tag „HA-Import“.
- **Jede Zeile des Belegs an ihrem Platz, Formular zugeklappt** (ab 1.109.0, mit peBs Einkäufe ab 1.15.0): Im
  Belegformular hat jede Artikelzeile des Belegs ihre Zeile in der Reihenfolge des Belegs – eingetragen ist nur, was in
  genau dieser Zeile zu lesen war („Preis fehlt“, „Bezeichnung fehlt“, „Zuordnung fehlt“ je Zeile). „Zeile darüber“ fügt
  eine fehlende Zeile an der richtigen Stelle ein. Unter „Zu entscheiden“ steht das Formular zugeklappt da und nennt nur,
  was fehlt; „Beleg prüfen“ klappt es auf.
- **Volle Breite und Teiler** (ab 1.108.0): Die Karte nutzt die ganze Breite des Geräts; der Knopf mit den zwei Pfeilen
  oben rechts schaltet auf die schmale Ansicht (höchstens 1100 Pixel) und zurück – je Gerät gemerkt. Im Belegformular
  steht zwischen Beleg und Formular ein Griff: ziehen gibt dem Beleg oder dem Formular mehr Platz (je Gerät gemerkt),
  Doppeltipp stellt zurück.
- **Belegformular** (ab 1.106.0, mit peBs Einkäufe ab 1.14.0): Jeder Kassenbeleg (Bon, Quittung, Restaurant, Tanken)
  ist ein Formular, das sich jederzeit von Hand ändern lässt – Kopf (Belegdatum, Uhrzeit, Absender, Zahlungsvermerk,
  Gesamtsumme, MwSt., Netto, Brutto), je Zeile Stück, Einzelpreis, Gesamtpreis, Bezeichnung, „Gehört zu“ (Kategorie
  der Einkaufsauswertung: Tippen sucht in der Liste, „… neu anlegen“ legt eine eigene an) und „Für“, dazu das Feld
  „Nicht für die Auswertung benötigte Textbereiche“. Kann Claude alles zuordnen, ist der Beleg von selbst
  abgeschlossen; sonst steht er unter „Zu tun“ › „Zu entscheiden“ › „Einkäufe: Beleg prüfen“ mit dem Beleg daneben,
  bis nichts mehr offen ist („Speichern“, „Abschließen“). Abgeschlossene: im Dokument „Beleg bearbeiten“. Das Formular
  gibt es nur im Assistenten; die Werte hält peBs Einkäufe (Dienst `pebs_einkaeufe.beleg`).
  In Paperless bekommt ein Beleg erst nach dem Abschließen seine Tags – aus den Kategorien, die peBs Einkäufe mit
  `pebs_assistent.beleg_stand` meldet (fehlende Tags werden angelegt) – und verlässt erst dann den Posteingang; bis
  dahin setzt der Assistent Claudes Tags aus der Auswertung nicht, lässt „Paperless aufräumen“ den Beleg aus und
  schließt das Dokument nicht von selbst ab.
- **Dokument neu laden** (ab 1.121.0): Hängt eine Dokument-Vorschau, lädt „Neu laden“ nur dieses eine Dokument neu – alles
  andere bleibt offen. Kommt 20 Sekunden lang nichts an, versucht die Karte es von selbst noch einmal (bis zu dreimal) und
  schreibt dazu, woran es hing.
- **Doppel nebeneinander, Finger-Zoom, Drucken** (ab 1.120.0): „Mögliche Doppel“ unter „Paperless aufräumen“ öffnen
  sich mit dem Doppelpfeil nebeneinander (am Handy untereinander); „Dieses behalten“ entscheidet sofort, mit
  „Rückgängig“. Jede Dokument-Vorschau lässt sich mit zwei Fingern vergrößern und hat einen Knopf „Drucken“: Die Seiten
  gehen als A4-Bild über IPP an einen Drucker, den die Home-Assistant-Integration „Internet Printing Protocol“ kennt –
  er muss JPEG annehmen (AirPrint). Gespeichert wird nichts.
- **Ansehen, zoomen und drucken in allen peBs-Karten** (ab 1.122.0): Ein Tipp auf ein Dokument oder Foto öffnet in jeder
  peBs-Karte dieselbe große Ansicht – Plus/Minus, zwei Finger, „Drucken“, „Öffnen“ und „In Paperless“. Kreuz, Esc oder
  Zurück-Taste schließen sie. Große PDFs zeichnen nur die Seiten in der Nähe; gespeichert wird beim Drucken nichts.
- **Dubletten** (ab 1.87.0): Jedes neue Dokument wird nach der Texterkennung, vor der Auswertung, mit allem in Paperless
  verglichen. Dieselbe Datei oder derselbe erkannte Text bei gleicher Seitenzahl = Dublette: Das neue Exemplar wird
  gelöscht (Paperless: Papierkorb, dazu die Datei in Synology Drive), das ältere bleibt; die Karte meldet es, ohne
  Aufgabe, mit „Zurückholen“. Nur bei fast gleichem Text mit denselben Zahlen fragt sie „Ist das doppelt?“ (eine
  Aufgabe) und zeigt dazu beide Dokumente nebeneinander (ab 1.89.0). Andere Datumsangaben, Beträge oder Nummern: kein Doppel. Altbestand wird nie angefasst.
- **Direkt in Drive ablegen**: Dateien, die du (z. B. am PC oder mit der Drive-App) direkt in den Import-Ordner legst,
  werden automatisch importiert – **5 Minuten nach der letzten Änderung** im Ordner, damit du weitere Dateien
  nachlegen kannst. Ein **Unterordner wird ein Dokument**: Fotos und PDFs darin werden nach Namen sortiert zu einem
  PDF zusammengefügt (im Import-Ordner abgelegt), die Originale wandern nach `_Originale/<Ordner>`. Was beim
  Einschalten schon im Ordner liegt, bleibt liegen; eigene Kopien des Assistenten werden nie noch einmal importiert.
  Ordner mit `_` vorne (`_Originale`, `_Unsortiert` von peBs Ordnerstruktur …) bleiben immer liegen. Hochladen in der
  Karte wartet nicht. Abschaltbar in der Karte unter Einstellungen.
- **Datei zu groß für Paperless** (ab 1.93.0): Lehnt Paperless eine Seite als Bild ab (mehr als 179 Megapixel), verkleinert
  der Assistent die Datei, sendet sie neu und ersetzt danach die große in Drive. Ist nur das Seitenmaß übergroß, bleibt
  das Bild unverändert scharf. Scheitert die Umwandlung einer Office-Datei, versucht er es bis zu zweimal erneut.
- **Doppelte Dateien im Import-Ordner**: Eine Datei, deren Inhalt genau gleich schon in Paperless liegt, wird gelöscht und
  gemeldet (ab 1.87.0; bis 1.86 wanderte sie nach `_Duplikate`, was dort liegt, bleibt). Lässt sich das Dokument in
  Paperless nicht finden, wandert sie weiter nach `_Duplikate`. Die Datei eines Dokuments aus der Liste bleibt.
- **Direkt in Paperless** (ab 1.35.0): Dokumente, die ohne den Assistenten in Paperless ankommen – Scan-App mit
  Upload nach Paperless, Mail-Regel von Paperless, Hochladen in Paperless selbst –, übernimmt er **alle 2 Minuten** in
  seine Liste. Erkannt werden sie daran, dass ihnen der Import-Tag („HA-Import“) fehlt, den alles bekommt, was der
  Assistent selbst hochlädt. Er lädt das Original, legt eine Kopie in den Import-Ordner in Drive und lässt das
  Dokument auswerten (Aufgaben, Weitergabe, Einsortieren wie bei jedem Upload). Ab 1.36.0 trägt er die Auswertung
  **wie bei eigenen Uploads in Paperless ein** – Titel, Absender, Typ, Datum, Tags (dann auch „HA-Import“, „Zu
  erledigen“ bzw. „Bezahlt“) und eine Notiz; unter 1.35.0 schon ausgewertete trägt er nach dem Update nach.
  Übersprungen wird, was schon in der Liste steht (gleiches Paperless-Dokument oder gleicher Inhalt), unbekannte
  Dateitypen und Dateien über 50 MB. Beim allerersten Start nimmt er die letzten 3 Tage mit, nach
  dem Wiedereinschalten nur, was danach kommt; gesucht wird jeweils in den letzten 7 Tagen. Höchstens 20 am Tag von
  selbst (Schutz beim Nachimportieren eines Archivs) – mehr steht in der Karte unter „Nicht übernommen“ mit „Doch
  übernehmen“. Abschaltbar in der Karte unter Einstellungen.
- **Altbestand einmal durchsehen** (ab 1.56.0): Einstellungen › „Altbestand in Paperless einmal durchsehen“ (Dienst
  `altbestand`) merkt sich alle Dokumente in Paperless ohne den Import-Tag, die nicht in der Liste stehen (zuletzt
  hinzugefügte zuerst), und übernimmt sie in **Schüben zu 15** (so viele schafft ein Claude-Lauf) – der nächste
  frühestens 3,5 Stunden später und erst, wenn Claude den vorigen ausgewertet hat; etwa 100 am Tag. Ausgewertet wird
  wie bei einem neu angekommenen Dokument (Aufgaben, Weitergabe an Einkäufe, Versicherungen, Krankenkasse … und Titel,
  Absender, Typ, Datum, Tags und Notiz in Paperless), nur **ohne Kopie nach Drive** und ohne Ablagevorschlag; neue
  Dokumente kommen bei Claude immer zuerst dran, das Tageslimit von „Direkt in Paperless“ gilt dafür nicht. Die
  bisherigen Angaben in Paperless merkt sich der Assistent (eigener Speicher) – `altbestand` mit `zuruecksetzen`
  stellt sie wieder her. Anhalten, Fortsetzen, „Nächster Schub jetzt“ und Abbrechen in der Karte.
- **Scans ohne Texterkennung** (ab 1.49.0): Hat ein PDF Seiten ohne Text – etwa ein Scan, den die Scan-App exportiert
  hat, bevor ihre Texterkennung fertig war, oder Fotos, die zu einem PDF zusammengefügt wurden –, ersetzt der
  Assistent die Datei in Drive durch die **archivierte Fassung aus Paperless mit dessen Texterkennung**, sobald
  Paperless fertig ist. Dann lässt sich auch in Drive darin suchen und Text markieren. Ersetzt wird nur, wenn in
  Paperless genau diese Datei liegt (Prüfsumme), die Fassung dieselbe Seitenzahl hat, keine Seite Text verliert und
  mindestens eine welchen bekommt – und nur, wenn die Datei in Drive seit dem Import niemand geändert hat. Name und Ort
  bleiben, das Original bleibt in Paperless. Sind Paperless oder Drive nicht erreichbar, versucht er es noch zweimal
  (im Abstand von 15 und 30 Minuten). Am Dokument steht unter „Ablage & Abschluss“, was daraus wurde. Gilt für PDFs,
  die ankommen, während der Schalter an ist; abschaltbar in der Karte unter Einstellungen. Für die Auswertung braucht
  Claude das nicht – sie nimmt ohnehin den Text aus Paperless.
- **PDFs mit Passwort** (ab 1.57.0): Ein PDF mit Passwort (z. B. eine Gehaltsabrechnung) kann weder Paperless noch
  Claude lesen. In der Karte unter Einstellungen → „PDFs mit Passwort“ hinterlegst du die Passwörter (mit Bezeichnung,
  z. B. „Gehaltsabrechnungen“). Kommt ein PDF mit Passwort an – hochgeladen, im Import-Ordner, als Mail-Anhang, als
  Teil eines Stapels oder direkt in Paperless –, probiert der Assistent sie der Reihe nach (das zuletzt passende
  zuerst) und schreibt eine **Fassung ohne Passwort**; nur sie bekommen Drive und Paperless. Lag die Datei schon im
  Import-Ordner, wird sie dort ersetzt (nur, wenn sie noch genau so daliegt); kam sie direkt in Paperless an, lädt er
  die Fassung ohne Passwort hoch und legt die alte danach in den Papierkorb von Paperless. **Passt keins**, wartet das
  Dokument mit „Passwort fehlt“ – Drive und Paperless bekommen noch nichts; ein neu hinterlegtes Passwort versucht es
  gleich noch einmal, „Ohne Entsperren weiter“ verarbeitet es mit Passwort wie früher. Ein PDF, das ohne Passwort
  öffnet und nur nicht gedruckt oder geändert werden darf, bleibt, wie es ist. **Ältere PDFs mit Passwort**, die
  schon in Paperless liegen (auch unter „Zu entscheiden“, etwa „Beträge nicht lesbar“ aus peBs Gehaltsabrechnungen),
  zeigt die Vorschau mit „Entsperren und neu einlesen“: Die Fassung ohne Passwort kommt als neues Dokument, übernimmt
  in Paperless Titel, Absender, Typ, Tags und eigene Felder der alten (was noch leer ist), und die alte kommt überall
  weg – wie „Dokument überall löschen“ (Paperless-Papierkorb, die eigene Datei in Drive, der Eintrag im Assistenten).
- **Import-Ordner wechseln** (Einstellungen der Integration): Der Inhalt des bisherigen Ordners zieht in den neuen um –
  nichts wird überschrieben (gleiche Namen bekommen „ (2)“, gleichnamige Ordner wie `_Originale` werden
  zusammengeführt), die Dokumente behalten ihre Datei, und der bisherige Ordner wird gelöscht, wenn danach nichts mehr
  darin liegt (Systemdateien wie `.DS_Store` zählen nicht). Was im neuen Ordner schon liegt, wird nicht importiert;
  was im bisherigen noch auf den Import wartete, schon. Kein Umzug, wenn der neue Ordner im bisherigen liegt, der
  bisherige die Ablage selbst ist oder mehr als 500 Einträge hat. Ist Synology Drive nicht erreichbar, versucht der
  Assistent es jede Minute erneut; bis dahin sieht er keinen der beiden Ordner an.
- **Weitergabe an andere peBs-Integrationen** (je Dokument steht in der Karte, was daraus wurde, mit Link zur Karte
  der Integration):
  - **Finanzguru-Export** (`…-Export-Alle_Buchungen.xlsx` oder eine Excel-Datei mit den Spalten des Exports): sofort an
    **peBs Kontoauszüge** – in deren Ordner gelegt und dort importiert („Danke! … 37 neue Buchungen übernommen“). Er
    geht weder an Paperless noch an Claude.
  - **Tankbeleg**: Nach der Texterkennung bekommt das **Fahrtenbuch** jedes Dokument angeboten; es erkennt Tankbelege
    selbst und schlägt eine Tankung vor bzw. hängt den Beleg an. Eingetragen wird die Tankung hier unter „Zu tun“ ›
    „Zu entscheiden“ (meist fehlt nur der km-Stand). Kann es Liter und Preis nicht lesen, obwohl die Auswertung bzw.
    der Upload aus dem Fahrtenbuch einen Tankbeleg sagt, übernimmt es ihn trotzdem (Werte trägst du dann ein); nur
    wenn auch das nicht geht, gibt es eine Aufgabe „Tankung im Fahrtenbuch eintragen“. Titel, die mit „Tankbeleg“
    beginnen, heißen in Paperless „Tankquittung …“ (so übersieht das Fahrtenbuch sie nicht).
  - Nach der Auswertung (Feld `ziel`): **peBs Krankenkassenleistungen**, **peBs Versicherungen & Verträge** und
    **peBs Strom & Wasser** werden angestoßen, Paperless neu zu lesen (mehrere Dokumente → ein Anstoß). Kam der
    Upload aus deren Karte, bekommen sie das Dokument schon nach der Texterkennung.
- **E-Mail-Postfach** (Reiter „E-Mails“, eingeschaltet unter Einstellungen › E-Mail-Postfach): Der Assistent benutzt
  den Zugang einer **IMAP-Integration** (bei Gmail mit App-Passwort) und sieht das Postfach alle 10 Minuten und bei
  jeder neuen Mail an – beim Einschalten die letzten 3 Tage, ältere auf Wunsch („Ältere Mails dazuholen“). Er liest
  nur: im Postfach wird nichts als gelesen markiert, verschoben oder gelöscht – außer du legst eine Mail per Knopf in
  Gmail ab, löschst sie oder verschiebst sie in den Spam-Ordner.
  - **Vorsortiert** nach festen Regeln (Newsletter, Werbung, Versand …). Mails von Dexcom und DHL-Mails zu
    Dexcom-Sendungen gehen sofort an den Dexcom-Teil von **peBs Medikamente** (ab 1.1.0, Dienst
    `pebs_medikamente.dexcom_mails_uebernehmen`; solange es ihn nicht gibt, an die frühere Integration peBs Dexcom
    Sensorbestand, `dexcom_bestand.mails_uebernehmen`), ohne Claude – deren Knopf „Mails holen“ lässt einfach den
    Assistenten nachsehen.
  - **Claude wertet alle anderen aus** – mit derselben Aufgabe wie die Dokumente, wählbar sofort (nach etwa 10
    Minuten), höchstens stündlich, höchstens alle 3 Stunden (Standard) oder nur bei den geplanten Läufen; nachts
    (22:00–06:30) startet kein eigener Lauf, und steht ein geplanter Lauf in der nächsten Dreiviertelstunde an,
    warten die Mails auf ihn (ab 1.21.2). Ergebnis: Kategorie, Zusammenfassung, **muss / sollte / nichts zu tun**
    mit Aufgaben (unter „Zu tun“ mit ✉ und in der To-do-Liste), wichtig, **Phishing-Verdacht**, ein **Gmail-Label**
    als Ablage-Vorschlag, welche **Anhänge** (oder der Mailtext als PDF) als Dokument abgelegt werden sollten und
    zu welcher **peBs-Integration** sie gehören. Die Regeln dafür liefert der Assistent der Aufgabe selbst mit
    (`mail_anleitung`).
  - **Zuordnen und übernehmen**: Anhänge und/oder der Mailtext als PDF gehen wie ein Upload nach Drive und Paperless,
    werden als Dokument ausgewertet und – mit Ziel – an peBs Strom & Wasser, Versicherungen, Krankenkasse oder
    Fahrtenbuch weitergegeben. Einstellbar: Claude schlägt vor und du übernimmst per Knopf (Standard) oder
    automatisch. Ist das Dokument ausgewertet, stehen die Aufgaben der Mail dort (die Auswertung des Dokuments kennt
    sie) – nichts doppelt unter „Zu tun“, und die Zahlung wird am Dokument abgeglichen.
  - **In Gmail ablegen**: Label setzen (fehlende werden angelegt), auf Wunsch aus dem Posteingang nehmen. Zum Suchen
    ins Feld tippen: darunter stehen die passenden vorhandenen Labels zum Antippen (Wortteile in beliebiger
    Reihenfolge; steht ein Label fest, seine Unterlabels).
  - **Erledigt**: nimmt eine Mail aus „Alle“ (Filter „Erledigt“, Suche, „Wieder öffnen“); offene Aufgaben werden auf
    Wunsch mit abgehakt – „Wieder öffnen“ holt genau diese zurück. Eine noch nicht ausgewertete Mail braucht danach
    keine Auswertung mehr.
  - **Im Postfach löschen** (Papierkorb, bei Gmail 30 Tage wiederherstellbar) und **In den Spam-Ordner** (Gmail lernt
    daraus): nach einer Rückfrage im Postfach verschoben (IMAP `MOVE`, gefunden über die Gmail-Nachrichtenkennung)
    und sofort aus der Liste genommen; im Filter „Spam-Verdacht“ auch alle auf einmal.
  - **Diese Mails abstellen**: Claude ermittelt bei jeder Mail, warum sie kommt und wie sie an der Quelle aufhört
    (`abstellen`: abmelden, Einstellung in einem Konto oder einer App, eigenes Gerät, nicht nötig, nicht möglich) –
    mit kurzen Schritten und, wo es passt, einem Knopf: zur Oberfläche der NAS (Adresse aus der Synology-Integration),
    der FRITZ!Box oder zu den Automatisierungen von Home Assistant, bzw. zur Einstellungsseite des Absenders (nur
    https auf seiner Domain). Filter „Abstellbar“; ältere Mails prüft „Von Claude prüfen lassen“ nach.
  - **Berichte der NAS abschalten**: Bei einem Bericht des Speicher-Analysators zeigt die Karte deine Berichte (der
    passende zuerst, mit Zeitplan und Empfängern) – mit „E-Mail-Versand aus“, „Bericht aus“ bzw. „wieder an“ und
    „Löschen“, jeweils nach einer Rückfrage. Das Profil geht unverändert bis auf diesen Punkt an die NAS zurück, danach
    liest der Assistent nach, ob sie es übernommen hat (und meldet, falls sie mehr geändert hat).
  - **Ähnliche Mails**: Gleicher Absender und gleicher Betreff (Zahlen und Datum egal), ein eigener Betreff mit „*“ als
    Platzhalter (der Betreff der Mail steht schon im Feld, z. B. „Container * wurde unerwartet beendet“) oder alles
    von diesem Absender –
    aus der Liste und auf Wunsch aus dem ganzen Gmail-Konto („Alle Nachrichten“: Posteingang, Archiv, alle Labels –
    ohne Papierkorb und Spam; höchstens 300 auf einmal). Erst die Liste mit
    Datum, Betreff, Absender und Anzahl (einzelne abwählbar), dann für alle: ablegen (Label), erledigt, als Dokument
    bzw. an das gewählte Ziel, im Postfach löschen, Spam – jeweils nach einer Rückfrage.
  - **Mehrere markieren** (ab 1.80.0): Kästchen vor jeder Mail; für die markierten steht unten eine Leiste mit
    Erledigt, Ablegen (ein Label für alle oder je Mail Claudes Vorschlag), Gesehen/Ungesehen, Löschen und unter
    „Mehr …“ Spam, als Dokument, Ausblenden, Neu auswerten, Aus der Liste nehmen.
  - **Alle in dieser Auswahl bearbeiten** (ab 1.75.0): Mit Suche oder Filter (z. B. „Paket“ unter „Ungesehen“) steht
    über der Liste „Alle N bearbeiten …“ – dasselbe wie bei „Ähnliche Mails“ für die Treffer: alle Treffer in Kurzform
    (Websocket `pebs_assistent/mails` mit `auswahl`, höchstens 300, neueste zuerst), einzelne abwählbar; mit Suchwort
    und Filter „Alle“ auf Wunsch auch Mails, die nur noch in Gmail liegen (`pebs_assistent/mails_gmail`: jedes
    Suchwort wörtlich, nur lesend). Dann Label (Claudes häufigster Vorschlag zum Antippen) und „Alle ablegen“, alle
    erledigt, alle als Dokument bzw. an das gewählte Ziel, alle im Postfach löschen, alle in den Spam – jeweils nach
    einer Rückfrage, über den Dienst `mail` mit `ids` (und `postfach`).
  - **Suchfelder behalten den Fokus** (ab 1.75.0): Beim Tippen in die Suche (E-Mails, Dokumente) zeichnet die Karte
    die Liste neu, ohne das Feld anzufassen – vorher schloss sich auf Tablet und Handy nach jedem Buchstaben die
    Tastatur.
  - **Noch in Gmail?** Bei jedem Abruf (alle 10 Minuten, sofort mit „Mails holen“ oder ⟳ im Reiter E-Mails) sieht der
    Assistent nach, ob jede Mail der Liste noch in „Alle Nachrichten“ liegt (ein `UID FETCH` je 200 Mails). Fehlt eine,
    sucht er sie über ihre Nachrichtenkennung im Papierkorb und im Spam-Ordner (nur lesend). Dann heißt der Knopf
    „In Gmail nicht zu öffnen, da …“ mit dem Grund (im Papierkorb, im Spam-Ordner, endgültig gelöscht), oben in der
    Mail steht derselbe Grund – bei Papierkorb und Spam mit Link zu diesem Ordner in Gmail –, und Claude wertet sie
    nicht mehr aus. Anhänge lassen sich aus Papierkorb und Spam weiter übernehmen. Holst du eine Mail in Gmail
    zurück, ist „In Gmail öffnen“ beim nächsten Abruf wieder da.
  - **Spam-Prüfung**: Jede Auswertung sagt `spam` (mit Grund) und `phishing`. Claude sieht dazu, was der Mailserver
    beim Empfang über den Absender festgestellt hat (Authentication-Results: DKIM, SPF, DMARC). „Von Claude prüfen
    lassen“ (mit Anzahl) startet die Auswertung bzw. Prüfung aller noch nicht geprüften Mails sofort – je Lauf bis zu
    40, weitere Läufe folgen von selbst; schon ausgewertete Mails werden nur geprüft (`nur_pruefen` → `pruefung`),
    Zusammenfassung und Aufgaben bleiben.
  - **Vom Newsletter abmelden**: Der Assistent liest die Abmelde-Wege jeder Mail (List-Unsubscribe mit https und
    mailto, Ein-Klick nach RFC 8058, Abmelde-Links im Text) und zeigt eine Abmelde-Box. Anklickbar wird sie nur, wenn
    alles passt: Absender vom Mailserver bestätigt (DMARC, ausgerichtete DKIM-Signatur oder SPF – sonst nur mit
    ausdrücklichem OK von Claude), Claude sieht weder Spam noch Phishing und hält das Abmelden für unbedenklich, und
    die Adresse ist sauber (https, keine IP-Adresse, keine Anmeldedaten, kein ungewöhnlicher Port, kein Kurzlink, keine
    verwechselbare Schreibweise) und gehört zum Absender, zur signierenden Domain oder zu einem bekannten
    Newsletter-Dienst. Mit Ein-Klick (DKIM-Signatur über List-Unsubscribe und List-Unsubscribe-Post) meldet Home
    Assistant selbst ab – ein POST ohne Cookies, ohne Weiterleitungen, nur an öffentliche Adressen –, sonst öffnet die
    Karte die Abmeldeseite bzw. eine vorbereitete Abmelde-Mail. Bei Spam gibt es bewusst keinen Abmelde-Knopf. Kommt
    nach einer Abmeldung (oder nach „Spam“) wieder Post von diesem Absender, steht das an der Mail, und Claude sieht
    es. Mails von vor 1.24.0 werden einmal nachgelesen (nur lesend).
  - Filter (ungesehen, zu tun, wichtig, wartet auf Claude, Abmelden möglich, Werbung, zugeordnet, Spam-Verdacht,
    erledigt, ausgeblendet), Suche, „Alle als gesehen markieren“, Rückfrage an Claude zu einer Mail, Link „In Gmail
    öffnen“. Mails ohne offene Aufgaben verschwinden nach 45 Tagen aus der Liste (einstellbar 14–180, Werbung nach
    14 Tagen) – im Postfach bleiben sie.
- **Zentrale Stelle für die anderen peBs-Karten:** Ihre Hochladen-Knöpfe (Fahrtenbuch „+ Tanken“ und „Beleg
  hochladen“, Krankenkasse, Versicherungen & Verträge „Dokument hochladen“ bei „Bezahlt, aber kein Vertrag“) springen
  hierher – oben steht, wofür hochgeladen wird, dazu „Zurück zu …“; das Dokument
  behält den Link zurück. Hinweise wie „8 Tankzahlungen laut Konto ohne Eintrag“ springen in „Zu entscheiden“,
  gefiltert auf genau diese Einträge.
- **Kostenaufstellung** (ab 1.45.0, mit peBs Kostenaufstellung): Claude ordnet Rechnungen und Belege mit Betrag bei
  der Auswertung einer Gruppe (Fahrzeug, Haus …) und Kategorie zu (Feld `kosten`, Regeln in `kosten_anleitung`, Gruppen
  in `kosten_gruppen` von `offene_dokumente`). Der Chip am Dokument zeigt die Zuordnung und springt in die
  Kostenaufstellung; Unklares steht unter „Zu entscheiden“ › „Kosten zuordnen“ (Auswahlfelder für Gruppe und Kategorie).
- **Kassenzettel für peBs Einkäufe** (ab 1.51.0, mit peBs Einkäufe): Bei einem Kassenbon liest Claude jede Zeile mit
  Produkt, Sorte, Menge, Packungsgröße, Preis, Kategorie und Person (Feld `einkauf`, Regeln in `einkauf_anleitung`,
  Kategorien in `einkauf_kategorien` und `einkauf_konto` von `offene_dokumente`). Ergeben die Positionen nicht die
  Summe des Bons, geht die Auswertung einmal an Claude zurück. peBs Einkäufe holt die Bons mit `einkauf_belege`; am
  Dokument steht der Chip „N Artikel“, der in die Karte von peBs Einkäufe springt. Ältere Kassenzettel aus Paperless
  liest Claude über „Werte lesen“ mit `art: einkauf` (Dienst `einkauf_nachholen`, Seitenbilder bei Bedarf).
- **Für wen** (ab 1.47.0): Im aufgeklappten Dokument steht unter den Eckdaten die Box „Für“ – die Person, die Claude
  erkannt hat (Feld `fuer`: Patient, versicherte Person, für wen gekauft, sonst Empfänger), per Tipp auf einen Namen
  änderbar (Personen in Home Assistant), „niemand Bestimmtes“ oder zurück auf „automatisch“ (Dienst `person`, gemerkt
  in `fuer_hand`, bleibt beim neuen Auswerten). `kosten_belege` gibt sie als `person`/`person_von` an peBs
  Kostenaufstellung (ab 1.3.0) – dort hat jede Person eine Gruppe (Arzt, Zahnarzt, Kleidung, Mittagessen …). Die Box
  zeigt daneben die Zuordnung in der Kostenaufstellung; Claude kann Belege direkt der Gruppe einer Person zuordnen
  (`kosten_anleitung`).
- **peBs-Verbund** (ab 1.69.0): Der Assistent ist die Zentrale für Meldungen, Aufgaben und Fragen aller
  peBs-Integrationen. Was an einer Stelle erledigt, ignoriert oder wieder geöffnet wird, gilt überall, wo dieselbe Sache
  steht – mit „erledigt in … am …“ und „Wieder zeigen“; Claude-Fragen dazu werden abgelegt, Aufgaben aus „Als Aufgabe“
  abgehakt. Unter jedem Eintrag in den peBs-Karten steht zugeklappt „Dazu in anderen Integrationen: …“. Aufbau und
  Dienste für die Integrationen: [docs/verbund.md](docs/verbund.md).
- **Zu entscheiden** (im Reiter „Zu tun“): Einträge aller peBs-Integrationen, die die Dienste `assistent_offen` und
  `assistent_entscheiden` anbieten – derzeit das Fahrtenbuch mit Tankbelegen ohne Tankung und Tankzahlungen laut
  peBs Kontoauszüge ohne Eintrag: eintragen (fehlende Werte wie km-Stand oder Liter), verwerfen, wiederherstellen.
  Passt ein Eintrag zu einem Dokument (gleiches Paperless-Dokument), steht er auch dort.
  Ab 1.46.0: Bereiche mit mehr als 5 Einträgen zugeklappt, Details je Eintrag (z. B. jede Zahlung mit eigenen
  Knöpfen) und das Dokument direkt im Eintrag, über den Eingabefeldern.
  Ab 1.55.0: Werte zum Vergleichen stehen als kleine Tabelle direkt im Eintrag – z. B. alles, was Claude für peBs
  Gehaltsabrechnungen aus einem Scan gelesen hat (fett = wird übernommen, orange = Claude war unsicher, grau = bleibt).
  Ab 1.58.1: Rechts im Balken jedes Bereichs (z. B. „Kosten zuordnen“) steht „zuklappen“ bzw. „aufklappen“ – der ganze
  Balken ist der Knopf; „N Einträge anzeigen“ entfällt. Ab 1.58.2 steht „… zuklappen“ zusätzlich rechtsbündig am Ende
  jedes offenen Bereichs (ebenso bei „Erledigt …“, „Beantwortete Rückfragen …“, den zugeklappten Gruppen im Reiter
  Zahlungen und „Eingelöst“ bei den Rezepten); danach steht der zugeklappte Balken oben im Bild.
- **Auswertung** durch eine geplante Claude-Aufgabe (Vorlage: [docs/auswertung-vorlage.md](docs/auswertung-vorlage.md)):
  Art, Titel, Absender, Datum, für wen, Zusammenfassung, **muss / sollte / nichts zu tun** mit Begründung, Aufgaben
  mit Fristen (Zahlungsziele, Einspruchsfristen mit Bekanntgabe-Regel), Eckdaten (ohne Konto-, Steuer- oder
  Ausweisnummern) und – wenn sich ein Betrag ändert – vorher → nachher. Mit API-Token startet sie direkt nach dem
  Hochladen, sonst beim nächsten geplanten Lauf.
- **Anweisung für Claude aus der Integration** (ab 1.21.0): In der Claude-Aufgabe steht nur ein kurzer, fester Text
  mit den Sicherheitsregeln. Die Arbeitsanweisung holt Claude bei jedem Lauf mit `pebs_assistent.anweisung` – sie
  kommt mit jedem Update, niemand muss mehr etwas einfügen. In der Karte unter Einstellungen → „Anweisung für Claude“
  stehen beide Texte zum Nachlesen und Kopieren, dazu, ob der letzte Lauf die Arbeitsanweisung geholt hat (sonst ein
  Hinweis, dass eine Aufgabe noch den alten, langen Text hat).
- **Vorher → nachher** (Beitrags- oder Preisanpassung, neuer Abschlag, neue Miete oder Rente): ganz oben im Dokument
  alter und neuer Betrag mit dem Datum, ab dem er gilt, daneben der Unterschied – **rot** = teurer bzw. weniger
  Einnahme, **grün** = günstiger bzw. mehr Einnahme –, mit Prozent und (bei Beträgen je Monat, Quartal …) aufs Jahr
  gerechnet. Dasselbe farbige Kästchen (z. B. „▲ +6,50 €/Monat“) steht in der Dokumentliste und an den Aufgaben unter
  „Zu tun“; die Zeile auch in der To-do-Liste, in der Notiz in Paperless und beim Kopieren/Teilen. Steht der alte
  Betrag nicht im Schreiben, sucht Claude ihn ab 1.37.0 schon bei der Auswertung selbst: zuerst in früheren
  Schreiben zum selben Vertrag in Paperless (Vertrags- oder Kundennummer, „vorher: … (Paperless 426)“), sonst die
  letzte Abbuchung in peBs Kontoauszüge („vorher: Abbuchung …“); zahlt der Arbeitgeber (Direktversicherung), nur in
  Paperless, auch in der letzten Gehaltsabrechnung. Die Regeln dafür kommen als `vergleich_anleitung` mit
  `offene_dokumente` und `offene_auftraege` (`logik.VERGLEICH_ANLEITUNG`). Eine
  Rückfrage kann den Vergleich nachtragen oder berichtigen (Feld `vergleich` in `auftrag_speichern`); von Hand mit
  dem Dienst `vergleich`. Eine neue Auswertung ohne Vergleich behält einen aus einer Rückfrage oder von Hand.
- **E-Rezepte** (ab 1.38.0, Reiter „Rezepte“): eine Rezeptliste mit „einlösbar bis“ – aus drei Quellen:
  - **Auswertung**: Screenshot der E-Rezept-App oder einer Kassen-App, Foto/PDF des Rezeptausdrucks oder ein
    Privatrezept hochladen (oder in den Import-Ordner legen). Claude liefert je Arzneimittel Medikament, Menge,
    Dosierung, Praxis, für wen, Ausstellung, Art, Rezept-ID und Stand (Feld `rezepte` in `auswertung_speichern`; die
    Regeln kommen als `rezept_anleitung` mit `offene_dokumente`, `rezept_logik.REZEPT_ANLEITUNG`) und legt die Aufgabe
    „Rezept einlösen: …“ an. In der Notiz in Paperless steht, welche Rezepte erkannt wurden.
  - **Teilen**: In der E-Rezept-App „Teilen“ → Home Assistant (Home-Assistant-App für Android oder iPhone,
    Ereignis `mobile_app.share`). Übernommen wird nur, was aus einer E-Rezept-App kommt oder eine Rezept-ID bzw. einen
    Rezept-Link trägt; andere Freigaben bleiben unberührt. Den Zugangscode entfernt der Assistent vorher. Was ankam,
    steht unter „Zuletzt geteilt“. Abschaltbar unter Einstellungen › E-Rezepte (Option `rezepte_teilen`).
  - **Von Hand** in der Karte (Dienst `rezept`).
  Dasselbe Rezept aus zwei Quellen wird über die Rezept-ID (sonst Medikament und Ausstellung) zusammengeführt.
  **Einlösbar bis**: steht es im Dokument, gilt das; sonst Kassenrezept 28 Tage nach der Ausstellung, Privatrezept
  3 Monate („berechnet“). Ein abgelaufenes Kassenrezept zeigt, bis wann es meist noch als Privatrezept geht. Orange
  = höchstens 7 Tage, rot = abgelaufen (auch in der Kopfzeile). **Eingelöst** im Reiter hakt die Aufgabe „Rezept
  einlösen“ des Dokuments mit ab – und umgekehrt; „Wieder offen“ nimmt beides zurück. Rezepte ohne eigene Aufgabe
  (geteilt, von Hand) stehen unter „Zu tun“ › „Rezepte einlösen“. Eingelöste und abgelaufene fallen nach 120 Tagen
  aus der Liste.
  **peBs Medikamente** (ab 1.40.0, falls eingerichtet): Wechselt ein Rezept auf „eingelöst“ (oder zurück auf „offen“),
  ruft der Assistent `pebs_medikamente.rezept` auf – der Zugang landet im Bestand des passenden Artikels bzw. wird
  zurückgenommen. Was dort passiert ist, steht am Rezept („Im Bestand: +100 Tabletten …“, orange: dort zuordnen).
  Schon vorher eingelöste Rezepte werden nicht nachgebucht.
- **Packungsfotos** (ab 1.76.0, mit peBs Medikamente ab 1.4.0): Ist ein Dokument das Foto einer Medikamentenpackung, eines
  Etiketts oder Strichcodes, liefert Claude das Feld `packung` (Regeln: `packung_anleitung`, `logik.PACKUNG_ANLEITUNG`);
  ab 1.77.0 auch bei Nahrungsergänzung, mit EAN – entschieden wird am Produkt, nie an der Nummer;
  der Assistent gibt es an `pebs_medikamente.packung`. Dort wird ein Vorschlag unter „Zu entscheiden“ daraus – buchen
  oder neu anlegen. Der Eintrag nennt im Feld `dokumente` die Paperless-Kennungen aller Fotos und steht an jedem davon.
  Der Dienst `frage` nimmt `antwort_an` (`domain`, `ziel`): Claudes Antwort geht dann gleich an
  `<domain>.claude_antwort` (`ziel`, `auftrag`, `antwort`) – so füllt peBs Medikamente Artikel aus, die nur mit PZN
  angelegt wurden.
- **Paperless**: Titel, Korrespondent und Dokumenttyp (vorhandene bevorzugt, sonst neu), passende vorhandene Tags,
  Ausstellungsdatum und eine Notiz mit Zusammenfassung, vorher → nachher und Aufgaben. Solange etwas zu tun ist,
  trägt das Dokument den Tag „Zu erledigen“; ist die Zahlung einer Rechnung gefunden, den Tag „Bezahlt“ (beide Namen
  einstellbar).
- **Zu tun** – die zentrale Liste: Aufgaben nach Fälligkeit (überfällig, nächste 7 Tage, später, ohne Frist) in der
  Karte und in der To-do-Liste `todo.pebs_assistent_zu_tun` – abhaken, Frist ändern, umbenennen. Jede Aufgabe hat einen
  Zustand (offen, zu prüfen, zu klären, wartet auf Antwort, erledigt) und eine Notiz; aufgeklappt zeigt sie das ganze
  Dokument bzw. die ganze Mail – denselben Eintrag wie unter „Dokumente“ und „E-Mails“, keine Kopie. Darüber stehen
  die **Rückfragen an Claude** (siehe unten). Unter „Erledigt“ (letzte 30 Tage) steht ein Dokument erst, wenn alle
  seine Aufgaben erledigt sind; hakt man im aufgeklappten Dokument eine Aufgabe ab, bleibt es unter der nächsten
  offenen aufgeklappt.
- **Später** (ab 1.61.0): „später …“ in der Auswahl einer Aufgabe stellt sie bis zu einem Tag zurück (morgen, in 3 Tagen,
  in 1 bzw. 2 Wochen, in 1 Monat oder ein eigener Tag; Dienst `aufgabe` mit `spaeter`, leer = zurückholen). Bis dahin
  steht sie zugeklappt unter „Zurückgestellt“ – nicht in der Liste, nicht in den Zahlen (Sensor: Attribut `spaeter`)
  und nicht in der To-do-Liste; ab dem Tag ist sie wieder da und „neu“ (ihr Eingang wird der Beginn dieses Tages).
  Ein anderer Zustand, „jetzt zurückholen“ oder abhaken holt sie früher zurück; neu auswerten behält „später“.
- **Abschließen, ohne es zu tun** (ab 1.59.0): In der Auswahl jeder Aufgabe stehen unter „abschließen“ neben
  „erledigt“ **nichts zu tun** (bis 1.72.0 „hat sich erledigt“), **nein – mache ich nicht** und **ignoriert** (Dienst `aufgabe` mit `status`
  `hat_sich_erledigt`, `abgelehnt`, `ignoriert`). Die Aufgabe ist abgeschlossen wie eine erledigte – nicht mehr unter
  „Zu tun“, in der To-do-Liste abgehakt (Zustand in der Beschreibung) –, trägt aber ihren Zustand mit grauem Symbol.
  Nach dem Wechsel steht oben eine Meldung mit „Rückgängig“, die beim Rollen unter der Kopfleiste bleibt. Was sonst
  folgt: Zahlungsaufgaben so abgeschlossen heißen „keine Zahlung“ (keine Suche nach der Buchung, kein „Buchung fehlt“,
  keine unsicheren Vorschläge); „Rezept einlösen“ löst dabei kein Rezept ein – es bleibt offen, steht aber nicht mehr
  unter „Zu tun“; sind alle Aufgaben eines Dokuments so abgeschlossen, steht dort „Nichts mehr zu tun“. Neu auswerten
  behält den Abschluss. **Nichts zu tun** kann Claude ab 1.70.0 in einer Rückfrage vorschlagen (wenn eine Aufgabe
  laut Antwort nicht nötig ist, etwa weil eine Ausnahme greift) – übernommen wird erst mit deinem Tipp; **nein – mache
  ich nicht** und **ignoriert** entscheidest nur du.
- **Ausnahmen und Altersgrenzen** (ab 1.70.0): Einstellungen › **Haushalt – Geburtsdaten** – je Person aus Home
  Assistant ein Geburtsdatum (Dienst `einstellungen` mit `geburtsdaten` {Name: JJJJ-MM-TT}, leer entfernt; gespeichert
  in `.storage/pebs_assistent.daten`, nicht in den Optionen). Claude bekommt bei Auswertung und Rückfrage `personen`
  (Name, Geburtsdatum, Alter) und die Regeln `aufgaben_anleitung`: Nennt ein Schreiben eine Ausnahme, die für die
  Person gilt (z. B. Kinder unter 18 von Zuzahlungen befreit), gibt es keine Aufgabe, und das Dokument steht mit dem
  Grund bei „nichts zu tun“; ist unklar, ob eine Bedingung zutrifft, beginnt die Aufgabe mit „Nur falls …“.
- **Neues unter „Zu tun“ finden** (ab 1.43.0): Über der Liste schalten „Nach Frist“ und **„Neueste zuerst“** um – dann
  steht oben, was zuletzt dazukam (Heute, Gestern, Letzte 7 Tage, Älter; je Aufgabe Uhrzeit bzw. Tag des Eingangs).
  Die **Standardansicht** beim Öffnen merkt „Als Standard“ über der Liste oder Einstellungen › Liste „Zu tun“. Was seit
  dem letzten Blick auf die Liste dazukam, trägt ein blaues **neu** (Aufgabe fett); wie viele, steht auch in der
  Kopfzeile („12 Aufgaben offen (3 neu)“ – ein Tipp zeigt das Neueste zuerst). Angesehen ist die Liste, wenn sie 4
  Sekunden zu sehen war; die Markierungen bleiben, bis man den Reiter wechselt, die Seite verlässt oder die App in den
  Hintergrund geht. Beim ersten Mal gilt als neu, was in den letzten 24 Stunden kam. Eingang ist das Feld `erstellt`
  jeder Aufgabe (seit wann sie unter „Zu tun“ steht; Aufgaben von vor 1.43.0 bekamen die Zeit der Auswertung).
  Standardansicht und „zuletzt angesehen“ merkt sich der Assistent je Home-Assistant-Benutzer (nur dessen Kennung) in
  `.storage/pebs_assistent.daten` – gleich auf allen Geräten.
- **Rückfrage an Claude**: zu jedem Dokument und jeder Mail eine Frage oder einen Auftrag stellen – sofort, in 1–12
  Stunden, heute Mittag, heute Abend, morgen früh oder mit dem nächsten geplanten Lauf (steht in der Karte). Claude
  sucht dafür bei Bedarf in peBs Kontoauszüge und in Paperless (nur lesen), antwortet beim Dokument und schlägt
  Zustände für die Aufgaben vor, die man mit einem Tipp übernimmt. Jede Rückfrage steht unter „Zu tun“ ›
  **Rückfragen an Claude** als eigener Eintrag – auch die aus anderen peBs-Karten („Claude fragen“): solange Claude
  noch dran ist mit dem geplanten Zeitpunkt, beantwortet grün markiert („neue Antwort von Claude“) mit dem Anfang der
  Antwort. Aufgeklappt zeigt der Eintrag das ganze Dokument bzw. die ganze Mail mit Frage und Antwort (die neue ganz
  oben). Ist die Antwort gelesen (aufgeklappt und wieder zugeklappt), steht der Eintrag zugeklappt unter
  „Beantwortete Rückfragen“ (letzte 30 Tage). „… neue Antworten von Claude“ und „… Rückfragen offen“ oben in der Karte
  führen direkt dorthin.
- **Antworten und abhaken lassen** (ab 1.68.0): In den anderen peBs-Karten steht unter der letzten Antwort von
  Claude **Antworten** – das Feld öffnet sich dort, die Antwort geht mit `antwort_auf` als weitere Frage zum selben
  Eintrag, und Claude bekommt die frühere Antwort in `offene_auftraege` (`antwort_auf`). Schickt die Karte mit der
  Frage `erledigen` (`domain` mit „pebs_“ vorne, `ziel`, `was` – nur bei Einträgen, die sich abhaken lassen, z. B.
  offenen Hinweisen in peBs Kontoauszüge), darf Claude den Eintrag abhaken, wenn die Frage sagt, dass die Sache
  erledigt oder in Ordnung ist: `auftrag_speichern` mit `erledigt: true` (Regeln in `erledigt_anleitung`, kommt mit
  `offene_auftraege`). Der Assistent ruft dann nur den festen Dienst `<domain>.eintrag_erledigt` auf (`ziel`,
  `auftrag`, `grund` = die Frage, `antwort` → `ok`, `text`, `ziele`), merkt das Ergebnis an der Rückfrage (`erledigt`)
  und setzt sie auf gelesen – unter „Zu tun“ bleibt nichts. „Rückgängig“ unter der Antwort ruft `auftrag` mit
  `aktion: erledigt_zurueck` (der Dienst dort mit `rueckgaengig` und `ziele`). Ohne `erledigen` oder ohne den Dienst
  bei der Integration wird nichts abgehakt (die Antwort sagt dann, warum).
- **Termine im Kalender** (ab 1.60.0): Fragt eine Rückfrage nach einem Termin („Prüf im Kalender …“, „Verschieb den
  Termin auf …“), sucht Claude in den Google-Kalendern – über `offene_auftraege` mit `termine` (Text, Zeitraum), aus
  den Kalendern der Google-Integration von Home Assistant, die unter Einstellungen › „Termine im Kalender“ nicht
  abgewählt sind. Verschieben gibt Claude mit `auftrag_speichern` im Feld `termine` zurück (Kalender, Termin, neuer
  Beginn, optional Ende und die Aufgabe, die damit erledigt ist); eintragen tut der Assistent über die Google Calendar
  API mit der Anmeldung der Google-Integration (Home Assistant selbst kann Google-Termine nicht verschieben). Er tut das
  nur, wenn die Frage es verlangt (ein Wort wie „verschieb“, „verleg“, „änder“ zusammen mit „Termin“ oder
  „Kalender“), nur bei einzelnen eigenen Terminen ohne Gäste in Kalendern mit Schreibrecht, ändert nur Beginn und Ende
  und schickt niemandem eine Nachricht (`sendUpdates=none`); Serientermine, Einladungen anderer, Termine mit Gästen und
  Geburtstage nennt Claude nur. Steht der Termin schon richtig, ändert sich nichts. Unter der Antwort steht, was
  geschah, mit Link in Google Kalender und „Rückgängig“ (`auftrag` mit `aktion: termin_zurueck`, `nr`; nur solange der
  Termin noch auf der neuen Zeit steht). Die Aufgabe dazu hakt der Assistent ab (Marke `mit_termin`), Rückgängig
  öffnet sie wieder.
- **Rückfragen anderer peBs-Integrationen**: Dieselbe Claude-Aufgabe beantwortet auch die Rückfragen aus
  [peBs Versicherungen & Verträge](https://github.com/bryce2071/peBs-ha-versicherungs-vertrags-uebersicht) und
  [peBs Hausanalyse Live](https://github.com/bryce2071/peBs-ha-live-hausanalysen). Diese starten die Aufgabe über
  `claude_starten` – mit dem Token, der Sammelpause und der Stundengrenze des Assistenten; läuft gerade ein Lauf,
  startet sie direkt danach, und hat ein Lauf die Rückfragen inzwischen beantwortet, entfällt der Start (vorher fragt
  der Assistent dort `offene_auftraege` mit `nur_anzahl`). Im Text des Starts steht je Integration eine Zeile wie
  „hausanalyse-auftraege ids=…“.
- **Zahlungsabgleich mit peBs Kontoauszüge – für jede Rechnung**: Nach jedem Import dort, nach jeder Auswertung,
  nach dem Start und spätestens alle 6 Stunden wird jede Rechnung mit den Buchungen verglichen – auch Lastschriften,
  Beitragsrechnungen, Kaufbelege und Erstattungen, schon abgehakte und solche ohne Zahlungsaufgabe (nicht aber
  Preiserhöhungen oder reine Informationen). **Sicher** zugeordnet wird bei
  - Rechnungsnummer im Verwendungszweck – mit genauem Betrag immer, mit anderem Betrag, wenn auch der Empfänger passt
    (oder die Nummer lang ist): Mahngebühr und Zinsen (bis 25 € bzw. 25 % mehr), Skonto (bis 3 % weniger),
    Teilzahlungen (zusammengezählt; bis dahin „teilweise bezahlt“),
  - Zahlungsreferenz der Rechnung im Verwendungszweck (ab 1.79.0, siehe unten) – wie eine Rechnungsnummer, auch für
    mehrere Rechnungen in einer Abbuchung,
  - Betrag auf den Cent und Empfänger oder Kunden-/Vertragsnummer – eindeutig; bei wiederkehrenden Beiträgen nur die
    Abbuchung nahe der Fälligkeit (nicht die des Vormonats),
  - Betrag mit Cent auf den Cent, am selben Tag und ähnlicher Name (Kartenzahlung vor Ort, z. B. „Zahnpraxis“).

  Dann werden offene Zahlungsaufgaben abgehakt („Automatisch: bezahlt am …“), die Rechnung hängt in peBs
  Kontoauszüge (ab 1.11.0) an der Buchung – mit Link zurück zum Dokument – und bekommt in Paperless den Tag
  „Bezahlt“. **Unsichere** Treffer (nur der Betrag, mehrere gleich gute Abbuchungen, Empfänger mit anderem Betrag)
  stehen beim Dokument als „Mögliche Zahlung gefunden“ mit „Ja, das ist die Zahlung“ / „Nein“ und als Hinweis unter
  „Zu tun“. Eine falsche Zuordnung nimmt „Zuordnung lösen“ wieder weg (auch in peBs Kontoauszüge); automatisch
  abgehakte Aufgaben werden dann wieder offen, und diese Buchung wird der Rechnung nicht noch einmal zugeordnet.
  Eine Buchung mit der Nummer einer anderen Rechnung oder schon einer anderen Rechnung zugeordnet bleibt außen vor.
  Ab 1.62.1 zählen Datum (auch mit Uhrzeit) und Geldbetrag nie als Nummer – weder aus Eckdaten wie „Rechnungsdatum“,
  „Bestelldatum“ oder „Rechnungsbetrag“ noch aus Aufgaben oder der Referenz der Auswertung (`logik._keine_nummer`,
  `_REFERENZ_NICHT_NAME`); sonst passte das Datum zu jeder Kartenzahlung dieses Tages.
  Eine Nummer, die in mindestens drei Buchungen steht, gilt als Kunden- oder Vertragsnummer – ab 1.67.0 nicht, wenn es
  höchstens vier Buchungen innerhalb von 45 Tagen sind (`HAEUFIG_BUENDEL_MAX`, `HAEUFIG_BUENDEL_TAGE`): das Bündel um
  eine Rechnung, etwa Zahlung nach der Mahnung, dieselbe Rechnung noch einmal bezahlt und die Rückzahlung der doppelten
  Zahlung. Bis 1.66 wurde eine solche Zahlung nie gefunden, wenn derselbe Empfänger regelmäßig denselben Betrag bekommt
  (wiederkehrend: nur die Abbuchung nahe der Fälligkeit). Kam genau der Rechnungsbetrag mit der Nummer zurück, zählt die
  andere Zahlung mit der Nummer (etwa die mit Mahngebühr); der Hinweis an der Zahlung nennt weitere Buchungen mit der
  Nummer – jeden Betrag – und die Rückzahlung („… – vielleicht doppelt bezahlt; zurückgezahlt: …“).
  - **Zahlungsreferenz** (ab 1.79.0): Steht auf der Rechnung „Zahlungsreferenz(nummer) …“ bzw. „Payment reference …“,
    liest der Assistent sie aus dem Text in Paperless (`logik.zahlungsreferenzen`; ältere offene Rechnungen holt der
    Abgleich nach) und sucht die Buchung mit dieser Kennung. **Mehrere Rechnungen, eine Abbuchung**: Tragen mehrere
    Rechnungen dieselbe Referenz und ergeben sie zusammen auf den Cent die Buchung(en), sind alle bezahlt
    (`logik.gemeinsame_zahlungen`, `zahlung.gemeinsam`). Passt die Summe nicht, gelten die Toleranzen wie bei der
    Rechnungsnummer, sonst bleibt es ein Vorschlag. Buchungen
    desselben Empfängers mit anderem Betrag und ohne die Referenz schlägt er für solche Rechnungen nicht mehr vor.
  - **Orte** (ab 1.79.1): Länder und große Städte im Namen des Empfängers (`logik._EMPFAENGER_ORTE`) zählen nicht für
    „Empfänger passt“, außer der Name hat sonst kein besonderes Wort – bei Kartenzahlungen steht der Ort des Ladens im
    Buchungstext.
  - **Älter als die Kontoauszüge** (ab 1.64.0): Liegt eine Rechnung vor der ersten Buchung in peBs Kontoauszüge –
    etwa aus dem Altbestand –, kann ihre Zahlung dort nicht stehen. Ohne gefundene Zahlung gilt sie als **vermutlich
    erledigt** („Vermutlich erledigt – Zahlungsdatensätze erst nach dem Rechnungsdatum vorhanden (Kontoauszüge ab
    …)“): nicht unter „Zu überweisen“ und nicht im Sensor, keine Lastschrift erwartet, kein „überfällig“, kein
    „Buchung fehlt“ und keine unsicheren Vorschläge. Maßgeblich ist das Rechnungsdatum, ohne eines die Fälligkeit,
    sonst der Eingang. Sicher gefundene Zahlungen zählen weiter; als bezahlt markiert, abgehakt oder selbst
    abgeschlossen ist die Rechnung erledigt (ohne Suche nach einer Buchung), laut Beleg bezahlt bleibt sie das. Die
    erste Buchung fragt jeder Abgleich bei peBs Kontoauszüge ab (`buchungen` ohne Filter, Feld `von`) und merkt sie
    sich in `abgleich.ab`. Gesucht wird seitdem in allen Kontoauszügen ab der ersten Buchung (höchstens 10 Jahre zurück,
    bis 1.62: 3 Jahre). Der Abgleich ist dafür schneller geworden: Empfänger (Ähnlichkeit der Namen) und fremde
    Rechnungsnummern prüft er nur noch bei Buchungen, die sonst passen könnten – bei vielen alten Rechnungen stand Home
    Assistant sonst einige Sekunden.
    Ab 1.96.0 schließt der Abgleich offene Zahlungsaufgaben solcher Rechnungen selbst als „hat sich erledigt“ ab (Notiz
    „Automatisch: vermutlich erledigt …“, gemerkt in `zahlung_vermutlich`); die Rechnung bleibt „vermutlich erledigt“.
    Öffnest oder änderst du so eine Aufgabe, gehört sie dir: alte Notiz zurück, nie wieder von selbst
    (`vermutlich_nein`).
- **Zahlungen** (Reiter „Zahlungen“, ab 1.42.0 – im Dashboard Finanzen als eigene Karte
  `custom:pebs-zahlungen-karte`, z. B. Ansicht „Zu überweisen“): alles, was zu überweisen ist, an einer Stelle – jede
  Rechnung aus Dokumenten und jede Mail mit Zahlungsaufgabe, nach Fälligkeit, mit Summe, Empfänger, Verwendungszweck
  (Rechnungs-, Kunden- oder Vertragsnummer) und „Kopieren“ für die Banking-App. Gruppen: Buchung fehlt, Zahlung
  gefunden? (bestätigen), Zu überweisen, Bezahlt – Buchung wird gesucht, Lastschriften & Gutschriften, Bezahlt &
  archiviert (90 Tage), Doppelt – aussortiert (ab 1.63.0, 90 Tage) und ab 1.64.0 „Vermutlich erledigt – älter als die
  Kontoauszüge“ (zugeklappt, mit „Als bezahlt markieren“ und „Keine Zahlung nötig“). Oben steht, welchen Zeitraum die
  Kontoauszüge abdecken („vom … bis …“).
  - **GiroCode** (ab 1.98.0): An jeder Zahlung unter „Zu überweisen“ (auch im Kasten „Zahlung“ von Dokument und Mail)
    öffnet „GiroCode“ direkt darunter einen QR-Code nach EPC069-12 (Version 002, UTF-8) mit Empfänger, IBAN, offenem
    Betrag und Verwendungszweck (eine Gläubigerreferenz „RF…“ ins Feld dafür) – zum Scannen mit der Banking-App
    (Überweisung per QR-Code bzw. Foto), dazu jede Angabe zum Kopieren und „Als Bild speichern“ (PNG). Die IBAN liest
    der Assistent bei jedem Öffnen frisch aus dem Text der Rechnung in Paperless bzw. der Mail und prüft Länge und
    Prüfziffer (bei DE/AT werden Lesefehler wie O statt 0 behoben, wenn die Prüfziffer dann stimmt); gespeichert wird
    keine. Die eigene Bankverbindung („Ihre IBAN“, „Ihr Konto“, „Zahlungspflichtiger“ …) und die eigenen Konten aus
    peBs Kontoauszüge kommen nicht in den Code; stehen mehrere IBANs auf der Rechnung, lässt sich wählen, findet er keine,
    wird sie abgetippt. Geprüft wird mit peBs Kontoauszüge (ab 1.49.0) nur über eine Prüfsumme der IBAN: **Bekannt**
    (schon Buchungen mit dieser IBAN), **Neu** oder **Achtung**, wenn eigene Überweisungen an diesen Empfänger bisher an
    eine andere IBAN gingen – das typische Zeichen einer gefälschten Rechnung. Websocket `pebs_assistent/girocode`
    (`eintrag`, optional `iban`).
  - **Dokument gleich darunter** (ab 1.62.0): Der Chip, der sagt, woher eine Zahlung kommt („Rechnung vom …“,
    „E-Mail“), ist ein Knopf – er zeigt die Datei direkt unter der Zahlung (dieselbe Vorschau wie „Ansehen“: Seiten,
    Zoom, „Öffnen“), bei einer Mail ihren gespeicherten Text mit „In Gmail öffnen“. So lässt sich eine gefundene
    Zahlung prüfen, bevor man sie bestätigt, ohne den Eintrag aufzuklappen. Im Dokument bzw. in der Mail hat der
    Kasten „Mögliche Zahlung gefunden – ist es diese?“ dafür „Dokument hier anzeigen“ über den Vorschlägen.
  - **Als bezahlt markieren** (Dienst `zahlung`, `aktion: bezahlt`; bis 1.51.1 hieß der Knopf „Bezahlt“; ab 1.96.1
    heißt jeder Knopf, der als bezahlt markiert, so – auch bei „Vermutlich erledigt“ und „Buchung fehlt“) hakt die
    Zahlungsaufgaben ab und **archiviert**: Ist sonst nichts offen, wird das Dokument abgeschlossen und die Mail, aus
    der es kam, als erledigt markiert; in Paperless „Bezahlt“ statt „Zu erledigen“. **Keine Zahlung nötig** (`art: keine`) ebenso, ohne dass eine Buchung erwartet wird.
  - **Bar bezahlt** (ab 1.71.0): Eine Barzahlung steht in keinem Kontoauszug, also sucht der Assistent dafür keine
    Buchung (Stand `bar`: nicht zu überweisen, kein „Buchung wird gesucht“, kein „Buchung fehlt“, keine unsicheren
    Vorschläge; eine sicher passende Buchung zählt trotzdem). Erkannt an der Auswertung (`logik.bar_bezahlt`):
    `zahlung.art` „bar“, Eckdaten wie „Zahlart: bar“ oder ein Satz wie „Bar bezahlt“ bzw. „Betrag bar erhalten“ – nicht
    verneint, ohne andere Zahlart in den Eckdaten („EC-Karte“, „bar oder Überweisung“), ohne offene Zahlungsaufgabe und
    ohne Fälligkeit nach dem Rechnungsdatum. Text „Laut Beleg bar bezahlt – keine Buchung zu erwarten“, auch wenn die
    Rechnung schon als bezahlt markiert war. Von Hand: Knopf **Bar bezahlt** (`aktion: bezahlt`, `art: bar`) bei offenen
    Rechnungen, „Buchung wird gesucht“ und „Buchung fehlt“ – abgehakt und archiviert wie „Als bezahlt markieren“, in
    Paperless „Bezahlt“, ohne Suche; „Rückgängig“ (`aktion: bar_zurueck`) holt die Markierung davor zurück. Stimmt die
    Erkennung nicht: **Doch nicht bar bezahlt** (`aktion: nicht_bar`, mit `zurueck: true` wieder bar). Kassenzettel
    (Dokumenttyp) zählen ab 1.71.0 wie Kassenbons als „laut Beleg bezahlt“.
  - **Trotzdem geprüft**: Der Abgleich sucht die Überweisung weiter. Gefunden → bezahlt, die Rechnung hängt an der
    Buchung. Reichen die Kontoauszüge eine Woche über den Tag von „Als bezahlt markieren“ hinaus und die Buchung fehlt, steht sie
    unter **Buchung fehlt** (bis 60 Tage danach) – „Als bezahlt markieren“ (`bestaetigen`; bis 1.96.0 „Ist bezahlt“)
    oder „Wieder offen“ (`offen`).
    Abgehakte Zahlungsaufgaben unter „Zu tun“ zählen genauso.
  - **Automatisch**: Findet der Abgleich eine Zahlung sicher, ist sie ohne Zutun bezahlt und archiviert; „Zuordnung
    lösen“ holt alles zurück. Schon Bezahltes wurde beim Update auf 1.42.0 einmal so archiviert.
  - **Nochmals suchen** (ab 1.67.0, Dienst `zahlung`, `aktion: suchen`): an jeder Zahlung, die noch nicht gefunden ist
    (zu überweisen, überfällig, teilweise bezahlt, „Buchung wird gesucht“, „Buchung fehlt“, erwartete Lastschrift), im
    Reiter und im Kasten „Zahlung“ des Dokuments. Erst läuft der ganze Abgleich (neue Buchungen, sichere Treffer wie
    immer), dann für diesen Eintrag eine weiter gefasste Suche (`logik.zahlung_suchen`): die Rechnungsnummer mit jedem
    Betrag, der genaue Betrag mit Empfänger bzw. Kunden-/Vertragsnummer auch Monate nach der Fälligkeit und bei
    wiederkehrenden Beträgen (aus einem Vertrag in peBs Kontoauszüge nur die Buchung nächst der Fälligkeit), ein Betrag
    bis 10 € bzw. 20 % mehr oder 3 % weniger (Mahngebühr, Skonto) mit Empfänger – nicht aus einem Vertrag –, der genaue
    Betrag mit ähnlichem Namen, bei krummen Beträgen der Betrag allein. Nicht: Buchungen mit der Nummer einer anderen
    Rechnung oder einer gleichen Aufbaus mit anderem Ende (meist die Rechnung eines anderen Quartals). Höchstens fünf Treffer stehen
    als „Mögliche Zahlung gefunden – ist eine davon die richtige?“ zum Bestätigen da (Marke `suche`; sie bleiben beim
    nächsten Abgleich stehen, verworfene kommen nicht wieder); gemerkt wird die Suche in `zahlung_suche` (`zeit`, `bis`,
    `treffer`, `neu`). Antwort: `ergebnis` bezahlt | vorschlag | keine und `text`.
  - **Keine Zahlung gefunden – trotzdem erledigt** (ab 1.67.0, `aktion: erledigt`): Hat „Nochmals suchen“ nichts gefunden,
    steht an der Zahlung, wann gesucht wurde, und dieser Knopf (bei Treffern „Keine davon – trotzdem erledigt“). Wie „Als
    bezahlt markieren“ und gleich bestätigt: Zahlungsaufgaben abgehakt („Keine Zahlung gefunden – von dir am … als erledigt
    bestätigt“), archiviert, `zahlung_hand` mit `bestaetigt` und `grund: nicht_gefunden` – kein „Buchung fehlt“ und, wie
    nach „Als bezahlt markieren“ bei „Buchung fehlt“, keine unsicheren Vorschläge mehr (sicher Gefundenes zählt weiter). „Wieder offen“ nimmt es zurück.
    Bei „Buchung fehlt“ heißt der Knopf zu den Kontoauszügen jetzt „Kontoauszüge“ (bis 1.66 „Suchen“).
  - **Mails**: Mails mit Zahlungsaufgabe (Rechnung im Mailtext oder in einem noch nicht übernommenen Anhang) stehen
    mit in der Liste und werden genauso abgeglichen – ohne Beleg an der Buchung (der gehört dem Dokument); Spam und
    Phishing nie. Übernimmst du den Anhang als Dokument, steht nur noch das Dokument da.
  - **Doppelt** (ab 1.63.0): Dieselbe Rechnung zweimal – etwa als Scan direkt in Paperless und noch einmal über den
    Assistenten (der Altbestand übernimmt dann beide), als Mail und als Dokument oder als Rechnung und
    Bestellbestätigung derselben Bestellung – wird von selbst aussortiert: gleiche feste Nummer (Rechnungs-, Vorgangs-,
    Bestellnummer – keine Kunden- oder Vertragsnummer), Betrag auf den Cent, Rechnungsdatum höchstens 3 Tage auseinander
    (sonst die Fälligkeit), ein gemeinsames Wort im Empfänger; zwei verschiedene „Rechnungsnummer“-Eckdaten heißen zwei
    Rechnungen. Behalten wird die bezahlte bzw. als bezahlt markierte, sonst Dokument vor Mail, selbst Hochgeladenes vor
    dem Altbestand, das ältere; aussortiert wird, was offen, erwartet oder nur von Hand markiert ist – nie etwas mit
    „Keine Zahlung nötig“. Das Doppel: Zahlungsaufgabe „nichts zu tun“ (Notiz, Marke `mit_doppelt`), ohne weitere
    offene Aufgaben archiviert, nicht in Summe, Sensor und `kosten_belege`, im Abgleich ohne eigene Buchung. Von Hand:
    Dienst `zahlung` mit `aktion: doppelt`, `id` und `von` (die behaltene), zurück mit `aktion: nicht_doppelt` – das
    Paar wird danach nie wieder von selbst aussortiert (`doppelt_nein`). Fehlt die behaltene später, kommt das Doppel
    zurück.
  - Sensor `sensor.pebs_assistent_zu_ueberweisen`: Anzahl offener Zahlungen; Attribute `summe`, `ohne_betrag`,
    `ueberfaellig`, `naechste_faelligkeit`, `zu_bestaetigen`, `buchung_fehlt`, `bezahlt_markiert`, `erwartet`,
    `ohne_buchung` (ab 1.90.0: Buchung überfällig und nicht gefunden, auch Abgeschlossenes), `lastschriften` (ab 1.99.0:
    Bereich „Lastschriften & Gutschriften“, also `erwartet` ohne die unter `ohne_buchung`), `doppelt` (ab 1.63.0),
    `kontoauszuege_bis`, ab 1.64.0 `kontoauszuege_ab` und `vermutlich_erledigt`, `liste` (nicht im
    Verlauf).
- **Steuer** (ab 1.66.0, Reiter „Steuer“): Was für die Einkommensteuererklärung zählt, sammelt der Assistent von
  selbst. Claude prüft bei jeder Auswertung (Feld `steuer`, Regeln in `steuer_logik.STEUER_ANLEITUNG` – kommen als
  `steuer_anleitung` mit `offene_dokumente` und `offene_auftraege`, kein neues Einfügen der Anweisung), ob ein Dokument
  steuerlich wichtig ist, und gibt Art (Beleg, Bescheinigung, Bescheid), Steuerjahr und Posten mit Bereich und Betrag
  an. Bereiche wie in ELSTER: Einkünfte & Bescheinigungen, Werbungskosten, Versicherungen & Vorsorge,
  Krankheitskosten, Handwerker & haushaltsnahe Dienste, Spenden & Mitgliedsbeiträge, Kinder, Sonstiges. Eine private
  Unfallversicherung, die auch bei der Arbeit gilt, kommt halb und halb zu Werbungskosten und Vorsorge. Mails nur,
  wenn die Mail selbst der Beleg ist. Aufgaben „… für die Steuererklärung vormerken“ gibt es nicht mehr: Solche, die nur
  das Vormerken verlangen, schließt der Assistent mit „nichts zu tun“ (Marke `mit_steuer`; mit 1.66.0 einmal für
  alle alten), Aufgaben mit mehr (einreichen, abgleichen …) bleiben offen; aus alten Vormerk-Aufgaben leitet er einen
  Eintrag ab („aus einer Aufgabe übernommen – bitte prüfen“).
  - **Steuerjahr:** Belege zählen im Jahr der Zahlung – hat der Zahlungsabgleich die Abbuchung gefunden (oder „Als
    bezahlt markieren“), deren Tag; bei Beiträgen, die in den 10 Tagen um den Jahreswechsel abgebucht werden, Claudes
    Jahr. Bescheinigungen und Bescheide gelten für das Jahr, das sie nennen.
  - **Reiter „Steuer“:** je Jahr die Bereiche mit Summe und Anzahl (Tipp springt zur Gruppe), Bescheinigungen, die es
    fürs Vorjahr gab und noch fehlen („Noch nicht da“), Dokumente ohne Steuer-Prüfung mit „Neu auswerten lassen“, je
    Posten eine Zeile mit Betrag, Grund für das Jahr, Aufteilung („Teil 1 von 2“, „50 %“) und „Ändern“ / „Nicht
    steuerrelevant“ / „Automatisch“; der Pfeil klappt das Dokument auf. „Als Text kopieren“ und „CSV“ (Semikolon,
    Komma) geben die Liste des Jahres weiter. Im Dokument steht dasselbe im Kasten „Steuer“ unter „Für“, in der Liste
    der Chip „Steuer 2026“.
  - **Von Hand** (Dienst `steuer`, `aktion` `setzen` mit `relevant`, `jahr` – leer = automatisch –, `art`, `posten`,
    `jaehrlich`, `hinweis`; `automatisch`; `liste`): gilt vor Claude und bleibt beim neuen Auswerten
    (`dok["steuer_hand"]`). In einer Rückfrage kann Claude den Eintrag ändern (`auftrag_speichern` mit `steuer`), wenn
    die Frage es klärt; Claude bekommt dazu `steuer_uebersicht` (Summen je Jahr, fehlende Bescheinigungen).
  - **Paperless:** jedes steuerrelevante Dokument bekommt den Tag „Steuer“ und das benutzerdefinierte Feld
    „Steuerjahr“ (Ganzzahl, beim ersten Mal angelegt; ein vorhandenes Textfeld geht auch). Ändert sich das Jahr, zieht
    der Takt nach; ist ein Dokument nicht mehr steuerrelevant, nimmt der Assistent nur zurück, was er gesetzt hat
    (`dok["steuer_paperless"]`). Duplikate und Mails fasst er nicht an.
  - **Aufbewahren:** steuerlich Wichtiges bleibt in der Liste des Assistenten bis Ende des übernächsten Jahres nach dem
    Steuerjahr (sonst gehen Dokumente nach 400 Tagen und Mails nach der eingestellten Zeit).
  - **Nachtragen** (Dienst `steuer_nachtragen`, nur Administratoren, nicht für die Claude-Aufgabe): `eintraege` =
    [{`id`, `steuer`}] für viele Dokumente bzw. Mails auf einmal (Claude im Chat); ohne `ueberschreiben` bleibt ein
    vorhandener Eintrag.
- **Rechnungen** (Filter im Reiter Dokumente): alle Rechnungen mit dem Stand ihrer Zahlung – zu bestätigen,
  überfällig, offen, Lastschrift erwartet, teilweise oder bezahlt (mit Datum, Betrag und Differenz), ab 1.64.0 auch
  „vermutlich erledigt“ (unter „Bezahlt“) –, wann zuletzt abgeglichen wurde und welchen Zeitraum die Kontoauszüge
  abdecken. „In den Kontoauszügen ansehen“ springt zur Buchung.
- **Einsortieren in Synology Drive**: „aus“ (Standard – alles bleibt im Import-Ordner, die übrigen Ordner werden nicht
  angesehen), „vorschlag“ (Ordner wird vorgeschlagen, Ablegen per Knopf) oder „automatisch“.
- **Zwei Ablagen**: Nennt peBs Ordnerstruktur einen weiteren Drive-Bereich (Dienst `pebs_ordnerstruktur.ablageorte`,
  z. B. einen gemeinsamen Ordner der Familie), sieht Claude dessen Ordner mit (`ablage.weitere`, vollständige Pfade mit
  „/“ vorne). Ab 1.32.0 kommt alles in den gemeinsamen Bereich – Haushalt, Familie und Gesundheit ebenso wie Arbeit
  und Beruf, Fotos, Technik, Wissen und Hobbys; in die eigene Ablage nur, was dort einen passenden Ordner hat und im
  gemeinsamen Bereich keinen. Der Import-Ordner darf auch im gemeinsamen Bereich liegen. Die Regeln kommen mit
  den Daten (`ablage.anleitung`) – nach einem Update muss nichts neu eingefügt werden. Ordner mit „_“ vorne
  (Duplikate, Unsortiertes) stehen nicht in den Listen.
- **Pfade bleiben aktuell** (ab 1.31.0): Verschiebt peBs Ordnerstruktur Dateien oder Ordner (Auflösen, Umbenennen/
  Verschieben, in den anderen Bereich, Rückgängig), ruft sie danach `pebs_assistent.pfade_umziehen` auf; die Dokumente
  zeigen dann auf den neuen Ort. Verschoben wird dabei nichts.
- **Ablage & Abschluss** in jedem Dokument: eine Leiste zeigt den Ablauf (hochgeladen → Paperless → ausgewertet →
  Aufgaben → einsortiert → abgeschlossen). Ordner mit vorhandenen Ordnern zum Antippen (fehlt einer, wird er angelegt),
  Dateiname je Dokument (auch wenn „Umbenennen“ aus ist) und die Knöpfe **Einsortieren & abschließen**, **Nur
  einsortieren** und **Nur abschließen** – bei offenen Aufgaben fragt die Karte, ob sie mit abgehakt werden. Danach:
  **Anderer Ordner / Name**, **Zurück in den Import-Ordner** (dafür angelegte, jetzt leere Ordner werden gelöscht) und
  „Rückgängig“ direkt in der Meldung.
- **Abgeschlossen** heißt nicht gelöscht: Auswertung, Aufgaben und Antworten bleiben, das Dokument steht nur noch unter
  dem Filter „Abgeschlossen“ und in der Suche; „Wieder in die Liste“ holt es zurück, eine neue Antwort von Claude
  ebenso.
- **Alle einsortieren**: Dokumente mit Ordner-Vorschlag im Import-Ordner in einem Rutsch einsortieren – vorher prüfen und
  abwählen, auf Wunsch gleich abschließen, wenn nichts mehr zu tun ist. „Vorschläge holen“ lässt Claude die Dokumente
  ohne Vorschlag noch einmal ansehen.
- **Mehrere Dokumente markieren** (ab 1.82.0): Kästchen vor jedem Dokument; für die markierten steht unten eine Leiste
  mit Abschließen, Ablegen (alle in einen Ordner oder je Dokument Claudes Vorschlag), Neu auswerten und unter „Mehr …“
  Person, Erneut versuchen und Entfernen. Dienste `ablegen`, `person`, `wiederholen` und `entfernen` nehmen dafür `ids`.
- **Alte Dokumente schließen sich selbst ab** (ab 1.94.0): Mit „nichts zu tun“ und einem Datum, das mehr als 90 Tage
  zurückliegt, kommt ein Dokument 30 Minuten nach der Auswertung von selbst unter „Abgeschlossen“; die Liste meldet es mit
  „Ansehen“ und „Alle zurückholen“. Abschaltbar in den Einstellungen.
- **Alle mit „nichts zu tun“ abschließen** (ab 1.65.0): Oben in der Liste (Filter „Alle“ und „Im Import-Ordner“, auch
  mit Suche) steht, wie viele Dokumente „nichts zu tun“ tragen; „Alle abschließen …“ zeigt sie zum Prüfen und Abwählen
  und schließt sie in einem Rutsch ab, „Rückgängig“ in der Meldung holt sie zurück. Aufgaben, Paperless und Drive
  bleiben unverändert, erwartete Lastschriften werden weiter gesucht. In der Liste bleibt, was noch einen Blick braucht:
  eine Zahlung, die offen oder zu bestätigen ist, eine neue Antwort oder laufende Rückfrage an Claude, etwas „zu
  entscheiden“, ein Problem, ein Dokument in Arbeit und – solange Einsortieren an ist – was noch im Import-Ordner liegt.
- **Paperless aufräumen** (ab 1.33.0): Gibt man Claude einen Befund wie „Ohne Korrespondent“ (etwa aus peBs
  Paperless-Ordnung), listet Claude die betroffenen Dokumente mit `pebs_assistent.paperless_liste` (Titel, Datum,
  Dateiname, Anfang des Textes ohne IBAN und lange Nummern) und trägt mit `pebs_assistent.paperless_aendern`
  Korrespondent bzw. Dokumenttyp ein – vorhandene Namen zuerst, neue nur mit `anlegen` (Zuordnung „Automatisch“,
  damit Paperless künftige Dokumente selbst erkennt). Schon anders Eingetragenes bleibt, außer mit
  `ueberschreiben`; die Antwort nennt je Dokument den Wert vorher, `entfernen` macht es rückgängig. Beide Dienste
  sind nur für Administratoren und nicht Teil der geplanten Aufgabe.
  Ab 1.34.0 setzt `pebs_assistent.paperless_titel` je Dokument einen eigenen, sprechenden Titel (Absender, Art,
  Zeitraum) – für den Befund „Titel sieht aus wie ein Dateiname“; die Liste dazu liefert peBs Strom & Wasser mit
  `daten` und `bereich: ordnung` (`dokumente` je Befund), den Text liest Claude mit `paperless_liste` und `ids`.
- **Paperless-Ordnung** (ab 1.105.0, vorher in peBs Strom & Wasser): Fehlt einem Dokument in Paperless etwas – Absender,
  Dokumenttyp, Tags, Titel –, ergänzt Claude es von selbst. Nur was er nicht klären kann, wird eine Frage unter „Zu tun“ ›
  „Paperless aufräumen“; Fertiges steht dort zugeklappt unter „Erledigt“, mit „Rückgängig“. Die eigene Karte
  `type: custom:pebs-paperless-ordnung-karte` ist nur zum Ansehen: Zahlen, was gerade in Arbeit ist und die Liste der
  Importe. Dienste: `ordnung_daten`, `ordnung_beantworten`, `paperless_pruefen`, `paperless_aufraeumen`,
  `paperless_zusammenfuehren`.
- **Paperless aufräumen lassen** (ab 1.39.0): In der Paperless-Ordnung hat jeder passende
  Befund einen Knopf – Tags vergeben, Korrespondenten bzw. Dokumenttypen zuordnen, sprechende Titel, Datum prüfen,
  Posteingang abarbeiten, mögliche Doppel prüfen. Er ruft `pebs_assistent.paperless_auftrag` auf; der Auftrag wird wie
  eine Frage aus einer anderen Karte gespeichert (je 20 Dokumente ein Teil) und von der Claude-Aufgabe erledigt:
  `offene_auftraege` liefert dazu `paperless_auftrag` (Dokumente frisch aus Paperless mit Textanfang, Vorbilder anderer
  Dokumente desselben Korrespondenten, Regeln in `anleitung`), Claude speichert die Entscheidung mit
  `auftrag_speichern` im Feld `paperless`. Eingetragen wird vom Assistenten selbst – geprüft: nur Dokumente des
  Auftrags, vorhandene Namen (neue Korrespondenten nur, wenn Claude sie unter `neu.korrespondenten` nennt, mit
  „Automatisch“), Tags nur dazu, nichts überschreiben, Posteingangs-, Import-, Zu-erledigen- und Bezahlt-Tag nie.
  Fehler gehen an Claude zurück; beim zweiten Versuch wird übernommen, was passt. Neue Tags legt er ab 1.104.0 selbst an,
  wenn es nichts Ähnliches gibt. Ähnliche Tags, neue Typen sowie das
  Löschen von Doppeln sind nur Vorschläge (`paperless_auftrag` mit `uebernehmen` bzw. `verwerfen`): Doppel kommen in
  den Papierkorb von Paperless, vorher gehen Tags, Notizen, fehlender Korrespondent, Typ, Speicherpfad und eigene
  Felder ans behaltene Dokument; mit Archivnummer werden sie nie gelöscht.
  Ab 1.100.2 auch Kopien, die der Assistent führt, wenn er das behaltene Dokument ebenfalls führt: Der Eintrag geht mit,
  die Datei in Drive bleibt. Geht es nicht (z. B. offene Aufgaben), bleibt der Vorschlag offen und nennt den Grund.
  `rueckgaengig` nimmt zurück, was seitdem niemand von Hand geändert hat, und holt gelöschte Doppel aus dem Papierkorb.
  Nach jeder Änderung meldet das Ereignis `pebs_assistent_paperless_geaendert` (herkunft, schluessel, auftrag, was,
  anzahl) – peBs Strom & Wasser liest dann die Paperless-Übersicht neu.
- **Von Hand zuordnen** (ab 1.44.0): In der Karte Paperless-Ordnung markierst du Dokumente eines Befunds (einzeln oder
  alle) und wählst einen Korrespondenten aus der Liste aller Korrespondenten in Paperless oder legst einen neuen an.
  Die Karte ruft `pebs_assistent.paperless_auftrag` mit `aktion: zuordnen` auf (`was` korrespondent oder dokumenttyp,
  `dokumente`, `korrespondent` bzw. `dokumenttyp` als „#12“ aus der Liste oder Name, `anlegen` für einen neuen mit
  Zuweisung „Automatisch“). Ohne Claude, aber nach denselben Regeln: nichts überschreiben, vorher/nachher gemerkt. Das
  Ergebnis steht als eigener Eintrag „Von Hand: …“ beim Befund – mit „Rückgängig“; im Reiter „Zu tun“ des Assistenten
  erscheint es nicht (keine Frage an Claude).
- **Dokument ansehen** über Home Assistant – auch unterwegs ohne VPN, obwohl Paperless nur zu Hause erreichbar ist.
- **Ruhiges Aufklappen**: Was man aufklappt (ein Dokument, eine Aufgabe mit ihrem Dokument, einen Eintrag unter „Zu
  entscheiden“, „Erledigt“), bleibt erst an seinem Platz, gleitet dann sanft so weit ins Bild, dass sein Anfang zu
  sehen ist (ab 1.50.0), und trägt einen kräftigen Rahmen, solange es offen ist. Zuklappen lässt es stehen. Aktualisiert sich die Karte im
  Hintergrund (neue Daten, Meldung oben), bleibt stehen, was man gerade liest; der Fokus bleibt auf dem angetippten Knopf.
- **Balken über den Bereichen** (ab 1.58.0): Jede Überschrift der Karte steht auf einem farbigen Balken. Unter „Zu tun“
  haben die vier Bereiche (Zu entscheiden, Rückfragen an Claude, Rezepte einlösen, Aufgaben) einen kräftigen Balken mit
  Streifen links, die Gruppen darin einen helleren; „Überfällig“ und „Buchung fehlt“ rot, neue Antworten grün,
  Erledigtes und Archiviertes grau. Zugeklappte Bereiche („Erledigt …“, „Bezahlt & archiviert“, „Eingelöst“) sind
  ebenso Balken mit dem Pfeil rechts. Die Farben folgen der Primärfarbe des Designs, hell wie dunkel.
  Ab 1.58.1 tragen die Balken der vier Bereiche ihre Zahl, und die Übersicht „Hier: … zu entscheiden · … Rückfragen an
  Claude · … Aufgaben“ (ebenso „(N neu)“ und „neue Antwort von Claude“) springt so, dass der Balken direkt unter der
  Kopfleiste steht – vorher stand er ganz unten am Bildrand. Hinweise ohne eigenen Bereich (mögliche Zahlung gefunden,
  Buchung fehlt, Dokumente werden noch ausgewertet) stehen über „Zu entscheiden“.
- **Claude Chat-Archiv** (ab 1.100.0): Claude schreibt nach jeder Antwort im Chat deine Nachricht und die eigene
  Antwort im vollen Wortlaut hierher (Dienst `chat_archiv`, nur Administratoren) – so lässt sich jedes Chatfenster
  gleich schließen und alles später nachlesen. Die Karte `custom:pebs-chat-archiv-karte` (eigener Kartentyp, z. B. als
  Tab „Claude Chat-Archiv“) zeigt die Chats nach Monaten, sucht in allen (Titel und Text, ohne Groß-/Kleinschreibung,
  Sprung zur Fundstelle mit ↑ ↓), kopiert einen ganzen Chat in die Zwischenablage und löscht ihn auf Wunsch (nur Administratoren). Je Chat
  legt der Assistent eine Markdown-Datei in Synology Drive ab: `<Ordner>/<Jahr>/<MM Monat>/<JJJJ-MM-TT HH-MM
  Titel>.md`, aktualisiert nach jeder Nachricht; der Ordner ist in der Karte einstellbar (ohne Einstellung
  `<Ablage-Wurzel>/Claude Chat-Archiv`), schlägt das Schreiben fehl, versucht er es alle 15 Minuten wieder. Doppelt wird
  nichts gespeichert: Schickt Claude Einträge noch einmal (Zeitüberschreitung, Überlappung), kommt nur Neues dazu.
  Gesichert wird der Gesprächstext, keine Zwischenschritte. Lesen, durchsuchen und kopieren dürfen ab 1.100.1 alle
  Benutzer von Home Assistant; löschen und den Ordner ändern nur Administratoren (bei allen anderen fehlen die Knöpfe).
- Sensoren `sensor.pebs_assistent_zu_tun` (offene Aufgaben, nächste Frist, Zahlungen zu bestätigen),
  `sensor.pebs_assistent_in_arbeit` und `sensor.pebs_assistent_rezepte` (offene Rezepte; Attribute `bald`,
  `abgelaufen`, `naechster_ablauf` und die Liste – Medikamente nicht im Verlauf).

## So spielt alles zusammen

```
Karte custom:pebs-assistent-karte ──► Integration „peBs Assistent“ ──► Synology Drive (WebDAV-Integration)
        ▲                                   │      ▲               └─► Paperless-ngx (Integration Paperless-ngx)
        │                                   │      │ offene_dokumente / auswertung_speichern / lauf
        └──── Aufgaben, Zusammenfassung ◄───┘      │
                                     geplante Claude-Aufgabe „peBs Assistent – Dokumente auswerten“
                                     (MCP-Verbindung zu Home Assistant; Sofort-Start per API-Token)
```

Die Dokumente liegen nur in deinem Home Assistant, Paperless und Synology Drive – nie in diesem Repository.

## Voraussetzungen

- Home Assistant 2025.6 oder neuer
- Integration **Paperless-ngx** (Token mit Schreibrechten) – Pflicht
- Integration **WebDAV** mit Zugang zu Synology Drive – für die Ablage in Drive
- Claude mit geplanten Aufgaben und einer MCP-Verbindung zu Home Assistant (z. B. ha-mcp) für die Auswertung
- für die E-Mails: Integration **IMAP** (ihr Zugang wird mitbenutzt)

## Installation

1. Marketplace (HACS) → Benutzerdefinierte Repositories → `https://github.com/bryce2071/peBs-ha-assistent`, Kategorie
   Integration → herunterladen → Home Assistant neu starten.
2. Einstellungen → Geräte & Dienste → Integration hinzufügen → **peBs Assistent**: Paperless- und WebDAV-Zugang,
   Import-Ordner, Ablage-Ordner, Einsortieren (zunächst „aus“), Tags (importiert, zu erledigen, bezahlt).
3. In Claude eine geplante Aufgabe mit dem **kurzen Text** aus `docs/auswertung-vorlage.md` anlegen (oder aus der
   Karte: Einstellungen → „Anweisung für Claude“ → Kopieren; `<Name>` und `<Bundesland>` ersetzen), z. B. 06:33 und
   19:33, und ihr **nur die Verbindung ha-mcp** geben – keine Gmail-, Kalender- oder anderen Verbindungen.
   Für den Sofort-Start einen API-Token erzeugen: im Browser [claude.ai/code/routines](https://claude.ai/code/routines)
   öffnen → Aufgabe anklicken → Menü ⋯ neben dem Namen → **Bearbeiten** (Edit) → in der Zeile **Auslöser** (Trigger)
   auf **+** → **API** → **Generate token**. Den Token (beginnt mit `sk-ant-oat01-`, wird nur einmal angezeigt) und die
   **Fire URL** in der Karte unter **Einstellungen** eintragen; Speichern ist nicht nötig. Eine im Chat angelegte
   Aufgabe (claude.ai/scheduled-task/…) hat nur einen Zeitplan und keinen API-Auslöser – dann unter
   claude.ai/code/routines eine zweite Aufgabe mit derselben Anweisung, Auslöser **API** und dem Konnektor zu Home
   Assistant anlegen (der Token erscheint beim Erstellen) und deren Fire URL eintragen.
4. Karte `type: custom:pebs-assistent-karte` in ein Dashboard setzen (wird automatisch geladen, keine Ressource nötig).
   Optionen: `tab` (zu_tun, zahlungen, mails, dokumente, rezepte, einstellungen), `titel`. Nur die Zahlungen – etwa als
   Ansicht im Dashboard Finanzen: `type: custom:pebs-zahlungen-karte` (Option `titel`, Standard „Zu überweisen“).
5. Für die E-Mails: die Integration **IMAP** einrichten (Einstellungen → Geräte & Dienste → Integration hinzufügen →
   IMAP; bei Gmail `imap.gmail.com` mit einem App-Passwort) und in der Karte unter **Einstellungen › E-Mail-Postfach**
   auswählen.

## Für andere peBs-Karten

Die Karte wird auf allen Dashboards geladen und stellt `window.pebsAssistent` bereit:

```js
const ok = await window.pebsAssistent.oeffnen(hass, {
  ansicht: "hochladen",            // oder "entscheiden"
  ziel: "fahrtenbuch",             // hochladen: Ziel der Weitergabe; entscheiden: Domain der Integration
  gruppe: "tankzahlungen",         // nur entscheiden: diese Gruppe zeigen
  titel: "Tankbeleg hochladen",
  zurueck: location.pathname + location.search,
  zurueckText: "Zurück zur Tankbelege-Übersicht",
  herkunft: "Fahrtenbuch › Tanken",
  dateien: [],                     // optional: schon gewählte Dateien (z. B. abgelegt)
});
// false: Assistent nicht eingerichtet, Karte auf keinem Dashboard oder nicht freigegeben – eigener Weg
```

Ab 1.122.0 zeigt `await window.pebsAssistent.ansehen(hass, {…})` eine Datei in der gemeinsamen Ansicht (zoomen, drucken).
Angaben: `titel` und eine Quelle – `pfad` (`/api/…`, wird signiert), `paperless_id`, `dokument` (Kennung im Assistenten),
`bild` (Adresse; fremde Bilder holt Home Assistant) oder `pdf` (geladenes pdf.js-Dokument) –, dazu `link`/`linkText` (Knopf
daneben), `drucken: true` (gleich mit den Druckangaben) und ab 1.127.0 `sprung` (Angaben für `oeffnen`, siehe oben: Knopf
„Im Assistenten“). Ohne Programm genügt das Merkmal `data-pebs-ansehen` mit
denselben Angaben als JSON an einem Link, Knopf oder Bild; ohne Assistenten bleibt ein Link ein gewöhnlicher Link.
Ab 1.124.0 zeigt sie auch Word, Excel, OpenDocument und Textdateien (vereinfacht, im Browser gesetzt) und Listen:
`window.pebsAssistent.liste(hass, { titel, html, quer })` macht aus Überschriften, Absätzen, Aufzählungen und Tabellen
(`<thead>` steht auf jeder Seite) Druckseiten und öffnet gleich die Druckangaben. Jedes Bild auf den Dashboards öffnet sich
mit zwei Fingern (bzw. Strg + Mausrad); Titel aus `data-titel` oder `alt`, ausnehmen mit `data-pebs-kein-zoom`.

Gesprungen wird zur ersten Karte des Assistenten (Websocket `pebs_assistent/ort`) mit
`?pebs=hochladen|entscheiden|dokument` und `pebs_ziel`, `pebs_gruppe`, `pebs_dok`, `pebs_titel`, `pebs_zurueck`,
`pebs_zurueck_text`, `pebs_herkunft`. Der Upload nimmt dazu die Felder `ziel`, `herkunft` und `herkunft_text` an.
Mit `ansicht: "dokument"` und `dokument: "d…"` klappt der Assistent ein Dokument auf – so öffnet peBs Kontoauszüge
die Rechnung zu einer Buchung.

Ab 1.114.0 springt `ansicht: "entscheiden"` mit `eintrag: "<id des Eintrags>"` (zusammen mit `ziel` und `gruppe`)
direkt zu diesem einen Eintrag (`pebs_eintrag`): Die Gruppe steht wie bisher da, der Eintrag ist umrandet und rollt
ins Bild, sobald die Einträge geladen sind. Ab 1.126.0 gilt das auch für Zurückgestelltes und Erledigtes (`verworfen`): Die
Liste klappt dafür auf. Der Link zurück (`zurueck`) führt seitdem in denselben Reiter und zu demselben Eintrag der aufrufenden
Karte, bei einem erledigten zum nächsten – die Karte muss dafür nichts tun (`pebs-rueckweg.js`, Einzelheiten in der CLAUDE.md). Regel seit 31.12.2026: Fragen und Entscheidungen der peBs-Karten stehen nur
noch hier; in der eigenen Karte bleibt eine Markierung, deren Tipp mit `eintrag` hierher springt, und was hier
entschieden ist, verschwindet dort (bleiben dürfen Korrekturen und reines Eintragen).

**Entscheidungen** liefert eine Integration über `<domain>.assistent_offen` (Antwort `{ok, name, gruppen: [{key,
titel, icon, text, leer, eintraege, verworfen}]}`, je Eintrag `id`, `datum`, `titel`, `unter`, `betrag`, `hinweis`,
`paperless_id`, `bild`/`datei` (zu `datei` auf Wunsch `datei_text` und `datei_icon` für den Knopf, sonst „Beleg
ansehen“ – z. B. „Nachricht anhören“ bei peBs FRITZ!Box-Infos) sowie `felder` (`key`, `name`, `typ` zahl|datum|ja_nein|text|auswahl, `pflicht`, `wert`,
`einheit`, `schritt`, `min`, `max`, `hinweis`; bei `auswahl` `optionen` [{wert, name}]) und `aktionen` (`key`, `name`, `icon`, `formular`, `haupt`, `frage`,
`art: "hochladen"`)) und nimmt sie mit `<domain>.assistent_entscheiden` (`gruppe`, `id`, `aktion`, `werte`,
`trotzdem`) entgegen – Antwort `{ok, text}` oder `{ok: false, fehler, frage}` (Rückfrage, dann mit `trotzdem`).
Ab 1.8.0 darf ein Eintrag `art` tragen: `"vorschlag"` (z. B. eine vorgeschlagene Regel – orange umrandet, Glühbirne
statt Datum, Chip „Vorschlag“) oder `"regel"` (eine angelegte Regel unter `verworfen`, Filter-Symbol); die Zeile zu
`verworfen` zählt Regeln eigens („Regel (1)“ bzw. „Regeln (N)“). Vorbild: Regeln „kein Tankbeleg“ in peBs Fahrtenbuch.
Ab 1.53.1 dürfen `hinweis` (je Eintrag) und `text` (je Gruppe) Zeilenumbrüche („\n“) enthalten: Der Hinweis zeigt sie
als neue Zeilen, `text` jede Zeile als eigenen Punkt unter „Woher kommen die Einträge?“. Texte sagen, was jeder Knopf
tut; ein Knopf mit `formular` öffnet erst die Felder und zeigt das im Namen („Kategorie wählen …“), eine `auswahl` ohne
Vorgabe beginnt mit einer leeren Option („– bitte wählen –“) – Vorbild: „Artikel ohne Namen“ in peBs Einkäufe (ab 1.4.0).
Eine Aktion mit `frage` fragt vorher im Eintrag nach (der Knopf zum Bestätigen ist rot) – z. B. „Dokument überall löschen“ in peBs Gehaltsabrechnungen, das dafür `pebs_assistent.ueberall_loeschen` aufruft (ab 1.54.0). Ein PDF mit
Passwort kann die Karte nicht zeigen – sie sagt das dann ausdrücklich, statt nur „No password given“; ab 1.57.0
bietet sie Administratoren dort „Entsperren und neu einlesen“ an (Dienst `pebs_assistent.entsperren`) bzw. „Passwort
hinterlegen“, solange keins hinterlegt ist.

Ab 1.111.0 darf eine Gruppe `oben: true` tragen: Die Karte zeigt sie dann als Allererstes in „Zu tun“ – noch vor
„Hier:“ und allen Hinweisen, mit ihrem eigenen Balken, nicht unter „Zu entscheiden“. Gedacht für Weniges, das sofort
gesehen werden soll – Nutzer: peBs FRITZ!Box-Infos ab 1.11.0 (Gruppe `ab`, Nachrichten auf dem Anrufbeantworter mit dem
gesprochenen Text im `hinweis`, `datei` „Nachricht anhören“ und der Aktion „In der FRITZ!Box löschen“ mit `frage`).

Ab 1.120.0 im Feld `paar` je Seite zusätzlich `behalten` (Schlüssel der Aktion, die diese Seite behält) für den Knopf
„Dieses behalten“.

Ab 1.91.0: `paar` je Eintrag (beide Dokumente direkt unter der Frage „Ist das doppelt?“) und `meldungen` neben `gruppen`
(von selbst aussortierte Dubletten mit „OK“ und „Zurückholen“) – Aufbau in [docs/verbund.md](docs/verbund.md), „Dubletten“.

Ab 1.46.0 kann ein Eintrag `details` mitbringen – Zeilen `{id, datum, titel, text, betrag, angaben: [[Name, Wert]],
link: {pfad, suche, text, icon}, aktionen: [{key, name, icon}]}` (z. B. die einzelnen Zahlungen eines Vertrags) und
`details_titel` für den Knopf. Die Karte zeigt sie aufklappbar unter dem Eintrag („Details immer zeigen“ je Bereich,
Standard an); ein Knopf an einer Zeile ruft `assistent_entscheiden` mit der `id` der Zeile auf (ohne `frage`), `link`
springt mit `?pebs_suche=` zur Seite. Hat ein Eintrag `paperless_id` (oder `datei`), zeigt die Karte das Dokument im
Eintrag – mit offenem Formular immer über den Feldern, sonst über „Dokument anzeigen“: Seiten mit pdf.js
(`frontend/pdfjs`, erst bei Bedarf geladen) bzw. das Bild, mit Zoom und „Öffnen“. Dokumente, die nicht in der Liste
des Assistenten stehen, kommen über `/api/pebs_assistent/paperless/<Kennung>` (nur Administratoren). Bereiche mit mehr
als 5 Einträgen sind zugeklappt (Kopf antippen); offen/zu merkt sich der Browser je Bereich.

Ab 1.55.0 kann ein Eintrag `tabelle` mitbringen – Zeilen `{name, wert, einheit, hinweis, blass, unsicher}` (`wert` als
Zahl oder Text; mit `einheit: "€"` als Betrag) – und `tabelle_titel`. Die Karte zeigt sie immer offen unter dem
Hinweis: Name, Wert, rechts der `hinweis` (auf dem Handy darunter); `blass` grau (bleibt, wie es ist), `unsicher`
orange mit ⚠ (genau prüfen). Gedacht für Werte, die man mit dem Dokument im Eintrag vergleichen soll – z. B. „Von Claude
gelesen“ in peBs Gehaltsabrechnungen (ab 1.8.0). Ist das Formular eines Eintrags offen, blendet die Karte einen
Hauptknopf ohne Formular (`haupt` ohne `formular`, etwa „Übernehmen“ der angezeigten Werte) aus – dann speichert das
„Speichern“ des Formulars, und Getipptes geht nicht an ihm vorbei verloren.

Ab 1.52.0 zeigt die Karte die Datei überall, wo etwas zu klären ist: Ein Eintrag oder eine **Zeile seiner Details**
kann `dokument` (Kennung eines Dokuments im Assistenten – geht vor), `paperless_id` oder `datei` mitbringen; jede Zeile
mit Datei bekommt ihren eigenen Knopf „Dokument anzeigen“ (z. B. zwei gleiche Kassenzettel, zwei Abrechnungen eines
Monats). Reihenfolge: `dokument` (wenn es in der Liste des Assistenten steht) › Dokument mit derselben `paperless_id` ›
`datei` der Integration › Paperless direkt (nur Administratoren). Kommt die Datei von der Integration selbst, trägt der
Knopf deren `datei_text`/`datei_icon` (z. B. „Nachricht anhören“); Sprachnachrichten (`audio/*`) spielen im Eintrag, das
Vorschaubild (`bild`) öffnet die Datei ebenfalls im Eintrag. „Ansehen“ im aufgeklappten Dokument zeigt die Seiten im
Dokument (mit „Öffnen“ für ein eigenes Fenster).

Ab 1.73.0 kann ein Eintrag `bezuege` mitbringen – Liste `art:wert` wie im peBs-Verbund (`buchung:<Kennung>`,
`bestellnr:…`, `vertragsnr:…`, `paperless:…`, Beschreibung in `docs/verbund.md`). Mit ihnen und mit `paperless_id`/
`dokument` des Eintrags zeigt die Karte darunter zugeklappt „Dazu in anderen Integrationen“: was die übrigen
peBs-Integrationen (nicht die, von der der Eintrag kommt) und die eigenen Dokumente und Mails dazu wissen. Ohne Bezug
und ohne Treffer keine Zeile. Nutzer: Fahrtenbuch ab 1.15.0 (Tankbelege und Tankzahlungen), Kostenaufstellung ab
1.11.0, Gehaltsabrechnungen ab 1.11.0. Ab 1.73.3 auch `schluessel` – der Schlüssel aus „Weitergeben“ in der Karte der
Integration (`PebsWeitergeben.schluessel`); dann zeigt die Zeile auch Aufgaben und Claude-Fragen, die dort daraus
entstanden sind (peBs FRITZ!Box-Infos ab 1.5.0: der letzte Anruf eines Rückrufs).

Ab 1.119.0 dazu `verlauf` (`{entitaeten: [...], stunden: 72}` – Diagramm der Messwerte im Eintrag) und `quellen`
(`[{titel, url}]` – zum Antippen, nur http/https). **Regel (2.1.2027): Jede Frage bringt alles mit, was man zum Beantworten
braucht** – Dokumente, Buchungen, Werte, Quellen; nie nur ein Name oder Dateiname, nie „ansehen in der Karte“. Und: erst
selbst nachsehen (Name auf dem Dokument, Eingang auf dem Konto), nur bei Unsicherheit fragen. `pebs_assistent.fragen_pruefen`
nennt alle offenen Fragen ohne Belege.

**Mögliche Zahlungen** (Zahlungsabgleich, ab 1.52.0) zeigen alle Angaben der Buchung (`logik.zahlung_angaben`):
Empfänger, ganzer Buchungstext (ohne IBAN), Konto, Umsatzart, Kategorie, eigener Name, Vertrag, Notiz. Bucht PayPal bei
Bank oder Karte ab, ist der Empfänger das PayPal-Konto (Feld `empfaenger`/`paypal_fuer` von peBs Kontoauszüge ab
1.27.0, sonst am Text erkannt); Umbuchungen kommen nie als Vorschlag. Die Frage nennt Rechnungsdatum, Fälligkeit und
Empfänger der Rechnung; die Eckdaten einer Rechnung beginnen mit dem Rechnungsdatum.

**Beleg suchen** (ab 1.53.0): Zahlungen ohne Datei unter „Zu entscheiden“ (Zeilen der Details, sonst Einträge ohne
Details – mit `betrag` und `datum`) bekommen den Knopf „Beleg suchen“ (nur Administratoren). Er ruft den Dienst
`beleg_suchen` (`betrag`, `datum`, `text` – Empfänger und Verwendungszweck): Paperless-Dokumente mit dem Betrag in allen
Schreibweisen (`logik.beleg_betraege`, ab 5 €) oder einer Nummer aus dem Text (`logik.beleg_nummern` – ohne IBAN, Datum,
Betrag) im Inhalt, von 400 Tagen vor bis 60 Tage nach der Zahlung; Betrag und Nummer zuerst, dann der nächste Tag.
Antwort `treffer` (paperless_id, titel, datum, korrespondent, dokumenttyp, warum, auszug, dokument), `gesucht`, `mehr`,
`hinweis`. Nur lesen.

**Werte lesen lassen** (ab 1.48.0): Konnte die Texterkennung die Zahlen eines Scans nicht lesen, gibt eine
Integration das Dokument mit `pebs_assistent.werte_lesen` an Claude (nur Administratoren, mit `return_response`):

```yaml
action: pebs_assistent.werte_lesen
data:
  aktion: neu                       # neu | stand | abbrechen
  herkunft: pebs_gehaltsabrechnungen
  schluessel: d512                  # Eintrag in der Integration (je Eintrag ein offener Auftrag)
  titel: Gehaltsabrechnung März 2026
  paperless_id: 512
  felder:                           # typ: zahl | text | datum | monat | jahr
    - {key: brutto, name: Gesamt-Brutto, typ: zahl, einheit: "€"}
    - {key: monat, name: Abrechnungsmonat, typ: monat}
  hinweis: Monatswerte, nicht die Jahreswerte.
  wann: lauf                        # oder sofort (startet die Aufgabe)
```

Die Claude-Aufgabe bekommt den Auftrag mit `offene_auftraege` (Block `werte_lesen`: `anleitung`, `hinweis`,
`felder`, `bilder`, `text`); dafür schneidet der Assistent die Seiten des Originals aus Paperless in Bilder (je Seite
obere und untere Hälfte, Graustufen, höchstens drei Seiten) und legt sie auf die Bild-Entitäten
`image.pebs_assistent_seite_1` … `_6`, die Claude mit `ha_get_camera_image` ansieht. Die Antwort kommt mit
`auftrag_speichern` (`werte` – nur keys aus `felder`, `null` = steht nicht auf dem Dokument –, `unsicher`, `antwort`)
und wird geprüft; danach meldet das Ereignis `pebs_assistent_werte_gelesen` (`herkunft`, `schluessel`, `auftrag`,
`anzahl` – ohne Werte), und die Integration holt die Werte mit `aktion: stand` (`herkunft`, optional `schluessel` als
Liste; je Eintrag `status`, `werte`, `unsicher`, `antwort`, `beantwortet`). Die Karte des Assistenten zeigt diese
Aufträge nicht.

Mit `art: einkauf` (ab 1.51.0, ohne `felder`) liest Claude einen ganzen Kassenzettel für peBs Einkäufe: Es bekommt
`einkauf_anleitung`, `einkauf_kategorien`, `einkauf_konto` und `haushalt` dazu, sieht die Bilder bei Bedarf an und
speichert mit `auftrag_speichern` unter `einkauf` (unter `werte` wird er auch genommen). Stimmt die Summe nicht, geht
es einmal zurück an Claude. `aktion: stand` liefert dann je Eintrag `art: einkauf`, `einkauf` und `einkauf_pruefung` – ab 1.51.1 auch `dok`, die Kennung des Dokuments im Assistenten mit derselben Paperless-Kennung (sonst leer).

### Belegformular in „Zu entscheiden“ (ab 1.106.0)

Ein Eintrag aus `assistent_offen` mit dem Feld `beleg` wird als Formular gezeigt (der erste offen, weitere über „Beleg
prüfen“), mit dem Dokument des Eintrags (`dokument`/`paperless_id`) daneben. `beleg`: `id`, `kopf` {datum, uhrzeit,
absender, vermerk, summe, mwst, netto, brutto}, `zeilen` [{key, menge, einzelpreis, preis, name, text, kategorie, fuer,
offen}], `rest`, `hinweis`, `offen` (Texte), `offen_arten`, `zu`, `von`, `hand`, `liest`, `zurueck`, `neu_lesen`,
`mehr_zeilen`. Die Auswahllisten kommen einmal je Antwort im Feld `beleg_listen` {kategorien [{wert, name, beispiele,
eigen}], personen, vermerke}. Gespeichert wird über `pebs_einkaeufe.beleg` (`aktion` speichern | abschliessen |
zuruecksetzen | neu_lesen | nicht_zaehlen | kategorie_neu | holen, `id`, `werte` {kopf, zeilen, rest}); die Antwort
bringt das neue Formular (`beleg`) mit. Derzeit nutzt das nur peBs Einkäufe – die Karte ruft diesen Dienst fest auf.
`window.pebsAssistent.oeffnen(hass, { ansicht: "dokument", dokument, beleg: true })` öffnet im Dokument gleich das
Formular.

## Dienste

| Dienst | Zweck |
|---|---|
| `pebs_assistent.offene_dokumente` | für die Claude-Aufgabe: wartende Dokumente mit Text und Rahmendaten |
| `pebs_assistent.beleg_stand` | ab 1.106.0, für peBs Einkäufe: `belege` [{`paperless_id`, `stand` offen/abgeschlossen, `tags`}] – merkt den Stand des Belegformulars und setzt nach dem Abschließen die Tags in Paperless (ohne `tags` ändert sich dort nichts); Antwort `ok_ids` |
| `pebs_assistent.chat_archiv` | ab 1.100.0: Claude Chat-Archiv (nur Administratoren) – `aktion` speichern (Standard: `chat` = Kennung, `titel`, `eintraege` [{rolle nutzer/claude/hinweis, text, zeit}], `ersetzen`), `stand` (mit `chat`: Anzahl und letzte Einträge; ohne: die letzten Chats), `titel`, `loeschen` (auch die Datei in Drive), `ordner` (Ordner in Drive, leer = Standard), `drive` (jetzt nach Drive schreiben) |
| `pebs_assistent.korrigieren` | ab 1.88.0: zurücknehmen, ändern oder weitergeben, was ein Dokument in einer anderen peBs-Integration bewirkt hat (nur Administratoren) |
| `pebs_assistent.auswertung_speichern` | Ergebnis speichern, Paperless und Ablage aktualisieren |
| `pebs_assistent.lauf` | Rückmeldung der Aufgabe nach jedem Lauf |
| `pebs_assistent.aufgabe` | Aufgabe abhaken, Zustand (ab 1.59.0 auch abschließen ohne Tun: `hat_sich_erledigt`, `abgelehnt`, `ignoriert`), ab 1.61.0 `spaeter` (zurückstellen bis zu einem Tag), Frist/Text ändern, ausblenden |
| `pebs_assistent.neu_auswerten` | Dokument(e) erneut auswerten lassen (`alle_im_import`, `nur_ohne_vorschlag`) |
| `pebs_assistent.ablegen` | Datei in einen Ordner unter dem Ablage-Ordner (oder, mit „/“ vorne, in einem weiteren Bereich aus peBs Ordnerstruktur) verschieben – mit `dateiname` umbenennen, mit `abschliessen` (und `aufgaben_erledigen`) gleich abschließen, schon einsortiert in einen anderen Ordner, mit `zurueck` zurück in den Import-Ordner, mit `ids` mehrere in ihre vorgeschlagenen Ordner |
| `pebs_assistent.abschliessen` | Dokument(e) aus der Liste nehmen (bleiben unter „Abgeschlossen“), auf Wunsch offene Aufgaben abhaken; `wieder_oeffnen` holt sie zurück; ab 1.65.0 mit `nichts_zu_tun` nur Dokumente, die „nichts zu tun“ tragen und keinen Blick mehr brauchen (die mit `ids` genannten, ohne `ids` alle – Antwort mit `ids` für Rückgängig, `uebersprungen` und `gruende`) |
| `pebs_assistent.ordner` | vorhandene Ordner unter dem Ablage-Ordner und in weiteren Bereichen (`weitere`) für die Auswahl in der Karte (nur, wenn Einsortieren an ist) |
| `pebs_assistent.ordner_importieren` | Dateien (`namen`), die im Import-Ordner liegen geblieben sind, doch importieren |
| `pebs_assistent.wiederholen` | fehlgeschlagene Schritte wiederholen; ab 1.57.0 mit `ohne_entsperren: true` ein PDF mit Passwort, zu dem kein Passwort passt, so verarbeiten, wie es ist |
| `pebs_assistent.pdf_passwort` | ab 1.57.0: Passwort für PDFs mit Passwort hinterlegen – `aktion: neu` mit `id` und `wert` (Passwort als UTF-8 XOR Einmalschlüssel aus `schluessel_vorbereiten`, Base64, wie der Token) und `bezeichnung` – oder entfernen (`aktion: entfernen`, `kennung`). Antwort `passwoerter` (Kennung, Bezeichnung, seit, wie oft gepasst, zuletzt – nie das Passwort) und `versucht` (gesperrte Dokumente, die gleich noch einmal versucht werden); nur Administratoren |
| `pebs_assistent.entsperren` | ab 1.57.0: ein Dokument mit Passwort (`id` und/oder `paperless_id`) mit einem hinterlegten Passwort entsperren und neu einlesen; sobald Paperless die neue Fassung hat, übernimmt sie Titel, Absender, Typ, Tags und eigene Felder der alten (was noch leer ist), und die alte kommt überall weg wie mit `ueberall_loeschen`. Antwort `id` (das neue Dokument) und `text`; nur Administratoren, nie für die Claude-Aufgabe |
| `pebs_assistent.entfernen` | aus der Liste nehmen, optional in Paperless/Drive löschen |
| `pebs_assistent.ueberall_loeschen` | ab 1.54.0: ein Dokument überall löschen – `paperless_id` (und/oder `id`): in Paperless (Papierkorb, dort wiederherstellbar), jeden Eintrag im Assistenten mit dieser Kennung samt der Datei, die der Assistent in Synology Drive abgelegt hat, und offene Aufträge „Werte lesen“ dazu; `herkunft` geht mit dem Ereignis `pebs_assistent_paperless_geaendert` (`was: loeschen`, `paperless_id`) mit. Klappt Paperless nicht, bleibt alles, wie es war; eine Datei in Drive, die sich nicht löschen lässt, nennt die Antwort (`text`, `paperless`, `assistent`, `drive`, `abgebrochen`, `hinweise`). Für Knöpfe anderer peBs-Karten (z. B. „Dokument überall löschen“ in peBs Gehaltsabrechnungen), nur Administratoren |
| `pebs_assistent.einstellungen` | Einsortieren, Umbenennen, Import-Ordner beobachten (`beobachten`), direkt in Paperless angekommene Dokumente übernehmen (`paperless_eingang`), E-Rezepte aus dem Teilen-Menü übernehmen (`rezepte_teilen`), bei Scans die Textebene nachtragen (`textebene`, ab 1.49.0), Termine im Kalender für Rückfragen (`termine`, `termine_aus` = Kalender, die Claude nicht sehen soll; ab 1.60.0) und das E-Mail-Postfach ändern |
| `pebs_assistent.rezept` | Rezeptliste: `aktion` `anlegen` (Felder `medikament`, `menge`, `dosierung`, `praxis`, `fuer`, `art` kasse/privat/sonstige, `ausgestellt`, `einloesbar_bis` – leer = berechnen, `rezept_id`, `notiz`), `aendern` (mit `id`), `eingeloest` (optional `am`), `offen` oder `entfernen`; Aufgaben „Rezept einlösen“ des Dokuments ziehen mit |
| `pebs_assistent.kosten_belege` | für peBs Kostenaufstellung (ab 1.45.0): ausgewertete Dokumente mit Betrag bzw. Zuordnung durch Claude (Feld `kosten`), Zahlung laut Kontoauszügen (`buchungen`, `bezahlt_am`), erledigte Aufgaben, ab 1.47.0 `person` und `person_von` (hand, claude) – ab `ab` (nur lesen) |
| `pebs_assistent.einkauf_belege` | für peBs Einkäufe (ab 1.51.0): alle ausgewerteten Kassenzettel mit dem Feld `einkauf` (Positionen von Claude), `person`, `stand`, `paperless_id` (nur lesen) |
| `pebs_assistent.einkauf_nachholen` | für peBs Einkäufe (ab 1.51.0): Kassenzettel, die schon in Paperless liegen (`dokumenttyp`, Standard „Kassenzettel“), von Claude lesen lassen – je Dokument ein Auftrag „Werte lesen“ mit `art: einkauf`, ohne `bekannte` und schon Beauftragte, höchstens `max` (1–20) auf einmal, `wann` lauf oder sofort (nur Administratoren) |
| `pebs_assistent.person` | für wen ein Dokument ist (ab 1.47.0): `id`, `person` (Name, leer = niemand Bestimmtes) oder `automatisch: true` (wieder Claudes Person) |
| `pebs_assistent.steuer` | Steuerliste (ab 1.66.0): `aktion` `setzen` (`id`, `relevant`, `jahr` – leer = automatisch –, `art` beleg/bescheinigung/bescheid, `posten` mit `bereich`, `betrag`, `hinweis`, `anteil`, `jaehrlich`, `hinweis`), `automatisch` (wieder Claudes Eintrag) oder `liste` (Einträge, Jahre mit Summen und fehlenden Bescheinigungen, ungeprüfte Dokumente) |
| `pebs_assistent.steuer_nachtragen` | ab 1.66.0: `eintraege` = Liste mit `id` und `steuer` (wie das Feld der Auswertung) für viele Dokumente bzw. Mails auf einmal, `ueberschreiben` – nur Administratoren, nicht für die Claude-Aufgabe |
| `pebs_assistent.altbestand` | Altbestand in Paperless einmal durchsehen (ab 1.56.0): `aktion` `start`, `pause`, `weiter`, `jetzt` (nächster Schub ohne Wartezeit, sobald der vorige ausgewertet ist), `abbrechen`, `stand` oder `zuruecksetzen` (Titel, Absender, Typ, Datum und Tags in Paperless wie vor dem Übernehmen – mit `paperless_id` nur eins); Antwort mit Stand (gesamt, offen, uebernommen, uebersprungen, in_arbeit, ausgewertet, arten, ziele, naechster_schub) (nur Administratoren) |
| `pebs_assistent.paperless_uebernehmen` | ein Dokument, das direkt in Paperless ankam und übersprungen wurde (z. B. Tageslimit), doch übernehmen (`paperless_id`) |
| `pebs_assistent.verbindung_pruefen` | Paperless und Drive prüfen (ohne Ordner aufzulisten) |
| `pebs_assistent.datei_importieren` | Datei aus `/config`, `/share` oder `/media` wie einen Upload verarbeiten (z. B. aus Automationen; nur Administratoren) |
| `pebs_assistent.auftrag` | Rückfrage an Claude stellen, abbrechen, entfernen oder einen Vorschlag daraus übernehmen; ab 1.60.0 eine Terminänderung zurücknehmen (`aktion: termin_zurueck`, `auftrag`, `nr`); ab 1.68.0 das Abhaken durch Claude zurücknehmen (`aktion: erledigt_zurueck`, `auftrag`) |
| `pebs_assistent.offene_auftraege` | für die Claude-Aufgabe: fällige Rückfragen mit ihrem Dokument (ab 1.60.0 mit `termine_anleitung` und `termine_kalender`); mit `termine` (`text`, `von`, `bis`, `kalender`) stattdessen nur Termine aus den freigegebenen Google-Kalendern suchen |
| `pebs_assistent.auftrag_speichern` | für die Claude-Aufgabe: Antwort mit Vorschlägen, Quellen und ggf. Vergleich vorher → nachher speichern; ab 1.60.0 mit `termine` Termine verschieben, wenn die Frage es verlangt; ab 1.68.0 mit `erledigt: true` den Eintrag der anderen peBs-Karte abhaken lassen (nur bei Rückfragen mit `dokument.erledigen`) |
| `pebs_assistent.anweisung` | für die Claude-Aufgabe (kurzer Text): Arbeitsanweisung dieser Version holen, mit `name` und `bundesland` eingesetzt |
| `pebs_assistent.vergleich` | Vergleich vorher → nachher eines Dokuments von Hand setzen (`id`, `vergleich`: Liste mit `name`, `alt`, `neu`, `einheit`, `ab`, `quelle`, `hinweis`, `einnahme`) oder mit leerer Liste entfernen |
| `pebs_assistent.kontoauszug_suchen` | für die Claude-Aufgabe: Buchungen in peBs Kontoauszüge suchen (nur lesen) |
| `pebs_assistent.paperless_suchen` | für die Claude-Aufgabe: in Paperless suchen oder ein Dokument lesen (nur lesen) |
| `pebs_assistent.paperless_liste` | zum Aufräumen: Dokumente `ohne` Korrespondent, Dokumenttyp und/oder Tags (oder `ids`) seitenweise nach Kennung (`seite`, `anzahl` bis 100) mit Titel, Datum, Dateiname, Zuordnung und `anfang` des Textes (`textlaenge` 0–2000, ohne IBAN und lange Nummern); `namen: true` liefert alle Korrespondenten und Dokumenttypen mit Zahl der Dokumente (nur lesen, nur Administratoren) |
| `pebs_assistent.paperless_aendern` | zum Aufräumen: `korrespondent` und/oder `dokumenttyp` (Namen wie in Paperless) bei bis zu 100 `dokumente`n setzen – unbekannte Namen nur mit `anlegen` (sonst Antwort mit ähnlichen Namen), anders Eingetragenes nur mit `ueberschreiben`, `entfernen` leert; Antwort `geaendert` mit `vorher`/`nachher`, `uebersprungen`, `fehler` (nur Administratoren) |
| `pebs_assistent.paperless_auftrag` | Paperless aufräumen lassen (Knöpfe in peBs Paperless-Ordnung): `aktion` `neu` mit `was` (tags, korrespondent, dokumenttyp, titel, datum, posteingang, doppel), `dokumente` bzw. `gruppen` (Doppel), `herkunft`, `schluessel`, `titel`, `kontext`, `pfad`, `wann` (sofort, lauf) – `zuordnen` (von Hand, ab 1.44.0: `was` korrespondent oder dokumenttyp, `dokumente`, `korrespondent` bzw. `dokumenttyp` als „#12“ oder Name, `anlegen`, dazu `herkunft`, `schluessel`, `titel`, `kontext`, `pfad`) – oder `rueckgaengig`, `uebernehmen`/`verwerfen` (`auftrag`, `vorschlag` Nummer oder alle) (nur Administratoren) |
| `pebs_assistent.paperless_titel` | zum Aufräumen: je Dokument einen eigenen Titel setzen – `titel` als Objekt Kennung → Titel (oder Liste mit `dokument` und `titel`, höchstens 100); „Tankbeleg …“ wird „Tankquittung …“; Antwort `geaendert` mit `vorher`/`nachher`, `uebersprungen` (Titel schon so), `fehler` (nur Administratoren) |
| `pebs_assistent.zahlungen_abgleichen` | alle Rechnungen jetzt mit peBs Kontoauszüge abgleichen |
| `pebs_assistent.zahlung` | mögliche Zahlung bestätigen (`aktion: zuordnen`, `id`, `buchung`), verwerfen (`ablehnen`), Zuordnung lösen (`loesen`), abgleichen (`pruefen`), von Hand bezahlt (`bezahlt`, optional `datum`, `art: keine` = keine Zahlung nötig, ab 1.71.0 `art: bar` = bar bezahlt, ohne Suche), zurücknehmen (`offen`), fehlende Buchung bestätigen (`bestaetigen`), ab 1.67.0 für einen Eintrag nochmals suchen (`suchen`) und ohne gefundene Zahlung als erledigt abschließen (`erledigt`), ab 1.71.0 „Doch nicht bar bezahlt“ (`nicht_bar`, mit `zurueck: true` wieder bar) und „Bar bezahlt“ rückgängig (`bar_zurueck`) – `id` eines Dokuments (d…) oder einer Mail (m…) |
| `pebs_assistent.claude_starten` | für andere peBs-Integrationen: die Claude-Aufgabe für deren Rückfragen starten |
| `pebs_assistent.claude_status` | für andere peBs-Integrationen: Sofort-Start möglich, geplante Läufe, Lauf unterwegs |
| `pebs_assistent.mails_abrufen` | Postfach jetzt ansehen (`ab`: ältere Mails ab diesem Tag dazuholen) und genau nachsehen, ob jede Mail noch in Gmail liegt (Antwort `nicht_in_gmail`) – auch der Knopf „Mails holen“ in peBs Dexcom |
| `pebs_assistent.mail` | eine Mail zuordnen (`ziel`), als Dokument übernehmen (`anhaenge`, `mail_pdf`), in Gmail ablegen (`label`, `archivieren`), als erledigt markieren (`erledigt`, `aufgaben_erledigen`) bzw. `wieder_oeffnen`, im Postfach löschen (`loeschen`) oder in den Spam-Ordner verschieben (`spam`; beide auch mit `ids`, die Mail kommt sofort aus der Liste), vom Newsletter abmelden (`abmelden`), von Claude prüfen lassen (`pruefen_lassen`, mit `alle` alle ungeprüften), gesehen/ungesehen (`alle`), ausblenden, einblenden, behalten, entfernen, neu auswerten |
| `pebs_assistent.nas_berichte` | Berichtsprofile des Speicher-Analysators der Synology-NAS lesen – mit Adresse und Konto der Synology-Integration (`name`: der passende ist markiert; nur Administratoren) |
| `pebs_assistent.pfade_umziehen` | gemerkte Pfade der Dokumente nachziehen, nachdem peBs Ordnerstruktur Dateien verschoben hat: `wege` = Liste mit `von` und `nach` (vollständige Pfade, Datei oder Ordner; es wird nichts verschoben) |
| `pebs_assistent.nas_bericht` | einen Bericht der NAS schalten: `aktion` `mail_aus`, `aus`, `an` oder `loeschen` für `id` (nur Administratoren; danach wird nachgelesen) |
| `pebs_assistent.postfach_lesen` | für andere peBs-Integrationen: bestimmte Mails lesen (`suche` als Gmail-Suche, `absender`, `ab`, `bekannte`, `uids`, `max`, `text_len`; nur Administratoren) |

Mails geben `offene_dokumente` (in `mails`, mit `mail_anleitung`, `echtheit`, `abmelden` – nur Domains – und bei
schon ausgewerteten `nur_pruefen`) und `auswertung_speichern` (Kennung `m…`, mehrere auf einmal mit `auswertungen`,
statt `auswertung` auch nur `pruefung` mit `spam`, `spam_grund`, `phishing`, `abmelden_ok`, `abmelden_grund`) mit aus
bzw. nehmen sie an; Aufgaben, Rückfragen und Vergleich laufen über `aufgabe`,
`auftrag` und `vergleich` wie bei Dokumenten. Eine Integration mit eigener Mail-Auswertung meldet sich in
`const.MAIL_ZIELE` an und bietet einen Dienst, der `{"mails": [{uid, datum, von, betreff, text, id}]}` annimmt und
`{"ok": true, "mails": {"<uid>": {"typ": "…", "text": "…"}}}` antwortet (`typ` „andere“ oder leer = nicht erkannt).

## Datenschutz

- Standardmäßig sehen nur Administratoren die Karte und dürfen die Dienste nutzen.
- Der Dokumenttext geht zur Auswertung an Claude (über die geplante Aufgabe) – wie bei jeder Auswertung durch eine KI.
- Konto-, Steuer-, Versicherten- und Ausweisnummern werden aus den Eckdaten herausgefiltert, IBANs in Texten
  unkenntlich gemacht – auch in Suchergebnissen aus Paperless und peBs Kontoauszüge, die die Claude-Aufgabe für
  Rückfragen liest. Aufgabentexte stehen nicht im Verlauf der Datenbank.
- Paperless aufräumen: `paperless_liste` liest nur (Textanfang ohne IBAN und lange Nummern), `paperless_aendern`
  ändert nur Korrespondent und Dokumenttyp, `paperless_titel` nur Titel – alle nur für Administratoren, auch wenn
  die Karte für alle freigegeben ist. Was geändert wurde, steht in der Antwort und im Verlauf des Dokuments in Paperless.
- Paperless aufräumen lassen (ab 1.39.0): Claude ändert in Paperless nichts selbst, sondern nennt Entscheidungen; der
  Assistent trägt nur ein, was zum Auftrag passt (Regeln oben), und merkt sich vorher/nachher für „Rückgängig“.
  Löschen nur nach Zustimmung in der Karte, in den Papierkorb von Paperless. „Von Hand zuordnen“ (ab 1.44.0) schreibt
  nur, was du in der Karte markiert und gewählt hast – ebenfalls ohne zu überschreiben und mit „Rückgängig“.
- Termine (ab 1.60.0): Bei einer Rückfrage bekommt Claude von den gefundenen Terminen Titel, Zeit, Ort und den Anfang
  der Beschreibung – ohne HTML, Links und Zugangscodes, lange Nummern unkenntlich –, nur aus den Kalendern, die unter
  Einstellungen › „Termine im Kalender“ nicht abgewählt sind; ganz aus mit dem Schalter dort. Der Assistent nutzt die
  Anmeldung der Google-Integration nur für diese Suche, das Verschieben und „Rückgängig“.
- E-Mails: Der Assistent liest nur (`BODY.PEEK`), ändert im Postfach nichts außer dem, was du per Knopf auslöst:
  Label setzen, in den Papierkorb, in den Spam-Ordner. Papierkorb und Spam-Ordner sieht er nur lesend an, um zu
  sagen, wo eine Mail geblieben ist.
- NAS: Für den Link zur Oberfläche, `nas_berichte` und `nas_bericht` nimmt der Assistent Adresse und Konto der
  Synology-Integration von Home Assistant (Anmeldung per POST, danach Abmeldung). Geändert wird nur auf Knopfdruck
  nach einer Rückfrage. Der Speicher-Analysator ist nur für Administratoren – sonst sagt die Antwort das. Kopfzeilen, Abmelde-Wege und Auswertung liegen in
  `.storage/pebs_assistent.mails`, der Text je Mail in `<config>/pebs_assistent/mails/` – beides wird mit der Mail aus
  der Liste gelöscht. Claude bekommt den Text ohne IBANs und lange Nummern, Links nur als Domain (auch die
  Abmelde-Links – nie den Link selbst); Anhänge sieht Claude erst, wenn sie als Dokument übernommen sind.
- Abmelden: Die Ein-Klick-Abmeldung schickt Home Assistant nur auf deinen Tipp an den Server des Absenders (POST
  „List-Unsubscribe=One-Click“ ohne Cookies und Weiterleitungen; Adressen im eigenen Netz werden abgelehnt).
  Abmeldeseiten öffnest du selbst im Browser – ohne Referrer.
- Werte lesen (ab 1.48.0): Die Seitenbilder liegen nur im Speicher von Home Assistant und nur, solange Claude liest
  (nach der Antwort, spätestens nach 75 Minuten zeigen die Bild-Entitäten wieder „Platz N ist frei“); die Entitäten
  sind ausgeblendet, im Verlauf steht nur der Zeitpunkt. Wer in Home Assistant Entitäten ansehen darf, könnte ein
  belegtes Bild in dieser Zeit öffnen. Die gelesenen Werte gibt nur `werte_lesen` mit `stand` heraus (nur
  Administratoren) – nicht die Karte des Assistenten.
- E-Rezepte: Der Zugangscode (64 Zeichen – wer ihn mit der Rezept-ID hat, kann das Rezept einlösen) wird aus allem
  Geteilten entfernt, bevor der Assistent etwas speichert, und Claude schreibt ihn nicht ab. Home Assistant selbst
  hebt das Ereignis `mobile_app.share` wie jedes Ereignis einige Tage in seiner Datenbank auf – wer das nicht möchte,
  schließt es im Recorder aus (`recorder: exclude: event_types: - mobile_app.share`). Die Medikamente stehen nicht
  im Verlauf des Sensors `sensor.pebs_assistent_rezepte`; die Diagnose enthält nur Zahlen.
- Claude Chat-Archiv (ab 1.100.0): Der Wortlaut der Chats liegt je Chat in `<config>/pebs_assistent/chats/` (die
  Liste ohne Texte in `.storage/pebs_assistent.chats`) und als Markdown-Datei im eingestellten Ordner in Synology Drive
  – sehen kann ihn dort jeder, der den Ordner öffnen darf. In Home Assistant können ab 1.100.1 alle Benutzer die
  Chats lesen und durchsuchen (Websocket-Befehle, unabhängig von „Nur Administratoren“, das für die Dokumente gilt);
  speichern, löschen und den Ordner ändern (Dienst `chat_archiv`) nur Administratoren. Gelöscht wird nur auf
  Knopfdruck eines Administrators (hier und die Datei in Drive). Home Assistant hebt Dienstaufrufe einige Tage in seiner Datenbank auf (große nicht).
- API-Token und Adresse der Aufgabe liegen in `<config>/pebs_assistent/sofort.json` (Rechte 600), nie in Dienst-
  Antworten, Sensoren oder im Log; die Karte schickt den Token verschlüsselt mit einem Einmalschlüssel.
- Passwörter für PDFs (ab 1.57.0) liegen genauso in `<config>/pebs_assistent/pdf_passwoerter.json` (Rechte 600) –
  nicht in den Einstellungen der Integration, nie in Dienst-Antworten, der Karte, der Diagnose, im Log oder bei
  Claude; die Karte schickt sie mit einem Einmalschlüssel, im Protokoll von Home Assistant steht nur ein wertloser
  Wert. Wie jede Datei im Konfigurationsordner sind sie in den Sicherungen von Home Assistant enthalten. Die entsperrten
  Fassungen liegen ohne Passwort in Drive und Paperless – so wie alle anderen Dokumente dort.

## Sicherheit der Claude-Aufgabe

- **Feste Regeln im kurzen Text:** Welche Dienste Claude aufrufen darf, keine Mails, nichts kaufen oder bezahlen,
  keine persönlichen Daten ins Web – das steht nur im kurzen Text der Aufgabe und geht immer vor. Verlangt die
  Arbeitsanweisung aus der Integration etwas anderes, tut Claude es nicht und meldet es. Ein Update kann also den
  Ablauf ändern, aber nicht erweitern, was Claude darf; dafür muss der Nutzer den kurzen Text selbst ändern.
- **Nur die Verbindung ha-mcp:** Gmail-, Kalender- und andere Verbindungen braucht die Aufgabe nicht. Ohne sie kann
  auch ein präpariertes Dokument oder eine präparierte Mail Claude zu nichts anderem bringen – Texte aus Dokumenten
  und Mails sind für Claude ohnehin nur Daten.
- **Termine (ab 1.60.0):** Auch hier braucht Claude keine Kalender-Verbindung: Claude sucht über `offene_auftraege` und
  nennt Verschiebungen in `auftrag_speichern` – eintragen tut der Assistent selbst und geprüft, nur wenn die Frage des
  Nutzers es verlangt, nur Beginn und Ende einzelner eigener Termine ohne Gäste, ohne Nachricht an andere und mit
  „Rückgängig“. Anlegen, Löschen und Einladen gibt es dafür nicht. Ausschalten: Einstellungen › „Termine im Kalender“.
- **Vertrauen:** Die Arbeitsanweisung kommt aus diesem Repository – wie der Code der Integration, der in Home Assistant
  ohnehin mit vollen Rechten läuft. Sie ändert sich nur mit einem Update, das du selbst im Marketplace anstößt, und
  steht in der Karte zum Nachlesen. Wer sie lieber selbst kontrolliert, trägt statt des kurzen Texts den ganzen Text
  ein (Karte: „Ganzen Text kopieren“) – dann nach jedem Update erneut.

## Lizenz

MIT

## Haftungsausschluss

Privates Hobbyprojekt – kostenlos und ohne Gewähr. Die Nutzung erfolgt auf eigene Gefahr; prüfe Ergebnisse und
Einstellungen selbst, bevor du dich darauf verlässt. Auswertungen und Vorschläge, auch die von Claude, können sich irren und sind keine Rechts-,
Steuer- oder Finanzberatung.

*Private hobby project, provided free of charge and without any warranty – use at your own risk.*
