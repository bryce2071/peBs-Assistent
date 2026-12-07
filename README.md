# peBs Assistent für Home Assistant

Briefe, Rechnungen und Bescheide einfach in Home Assistant hochladen – auch als Handyfoto mit mehreren Seiten. Die
Datei landet in **Synology Drive** (Import-Ordner) und in **Paperless-ngx** (Texterkennung). Eine geplante
**Claude-Aufgabe** wertet sie aus: Was ist es, was steht drin – und vor allem: **musst oder solltest du etwas tun, bis
wann?** Die Aufgaben stehen in der Karte und in einer To-do-Liste, Titel, Absender, Typ, Datum, Tags und eine Notiz
kommen nach Paperless. Auf Wunsch wird die Datei in Synology Drive einsortiert (passender Ordner, neue Ordner bei
Bedarf, sprechender Dateiname).

*English: Upload letters, invoices and notices in Home Assistant (also multi-page phone photos). The file is stored in
Synology Drive (import folder) and Paperless-ngx (OCR). A scheduled Claude task analyses it: what it is, a short
summary and – most importantly – whether you must or should do something, and by when. Tasks show up in the card and
a to-do list; title, sender, type, date, tags and a note are written to Paperless. Optionally the file is filed into a
matching Synology Drive folder. German user interface.*

## Funktionen

- **Hochladen** in der Karte: PDF, Fotos (auch direkt mit der Handykamera, mehrere Seiten → ein PDF, Reihenfolge
  änderbar), Text- und Office-Dateien. Große Fotos werden vorher verkleinert.
- **Ablage**: Kopie in den Import-Ordner in Synology Drive (Standard `/home/Drive/HA Dokumentenimport`) und Import nach
  Paperless mit dem Tag „HA-Import“. Ist die Datei schon in Paperless (Duplikat), wird das vorhandene Dokument
  ausgewertet, dort aber nichts geändert.
- **Auswertung** durch eine geplante Claude-Aufgabe (Vorlage: [docs/auswertung-vorlage.md](docs/auswertung-vorlage.md)):
  Art, Titel, Absender, Datum, für wen, Zusammenfassung, **muss / sollte / nichts zu tun** mit Begründung, Aufgaben
  mit Fristen (Zahlungsziele, Einspruchsfristen mit Bekanntgabe-Regel), Eckdaten (ohne Konto-, Steuer- oder
  Ausweisnummern). Mit API-Token startet sie direkt nach dem Hochladen, sonst beim nächsten geplanten Lauf.
- **Paperless**: Titel, Korrespondent und Dokumenttyp (vorhandene bevorzugt, sonst neu), passende vorhandene Tags,
  Ausstellungsdatum und eine Notiz mit Zusammenfassung und Aufgaben. Solange etwas zu tun ist, trägt das Dokument
  den Tag „Zu erledigen“.
- **Zu tun**: Aufgaben nach Fälligkeit (überfällig, nächste 7 Tage, später, ohne Frist) in der Karte und in der
  To-do-Liste `todo.pebs_assistent_zu_tun` – abhaken, Frist ändern, umbenennen.
- **Einsortieren in Synology Drive**: „aus“ (Standard – alles bleibt im Import-Ordner, die übrigen Ordner werden nicht
  angesehen), „vorschlag“ (Ordner wird vorgeschlagen, Ablegen per Knopf) oder „automatisch“.
- **Dokument ansehen** über Home Assistant – auch unterwegs ohne VPN, obwohl Paperless nur zu Hause erreichbar ist.
- Sensoren `sensor.pebs_assistent_zu_tun` (offene Aufgaben, nächste Frist) und `sensor.pebs_assistent_in_arbeit`.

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

## Installation

1. Marketplace (HACS) → Benutzerdefinierte Repositories → `https://github.com/bryce2071/peBs-Assistent`, Kategorie
   Integration → herunterladen → Home Assistant neu starten.
2. Einstellungen → Geräte & Dienste → Integration hinzufügen → **peBs Assistent**: Paperless- und WebDAV-Zugang,
   Import-Ordner, Ablage-Ordner, Einsortieren (zunächst „aus“), Tags.
3. In Claude eine geplante Aufgabe mit der Vorlage aus `docs/auswertung-vorlage.md` anlegen (z. B. 06:33 und 19:33).
   Für den Sofort-Start einen API-Token erzeugen: im Browser [claude.ai/code/routines](https://claude.ai/code/routines)
   öffnen → Aufgabe anklicken → Menü ⋯ neben dem Namen → **Bearbeiten** (Edit) → in der Zeile **Auslöser** (Trigger)
   auf **+** → **API** → **Generate token**. Den Token (beginnt mit `sk-ant-oat01-`, wird nur einmal angezeigt) und die
   **Fire URL** in der Karte unter **Einstellungen** eintragen; Speichern ist nicht nötig. Eine im Chat angelegte
   Aufgabe (claude.ai/scheduled-task/…) hat nur einen Zeitplan und keinen API-Auslöser – dann unter
   claude.ai/code/routines eine zweite Aufgabe mit derselben Anweisung, Auslöser **API** und dem Konnektor zu Home
   Assistant anlegen (der Token erscheint beim Erstellen) und deren Fire URL eintragen.
4. Karte `type: custom:pebs-assistent-karte` in ein Dashboard setzen (wird automatisch geladen, keine Ressource nötig).
   Optionen: `tab` (zu_tun, dokumente, einstellungen), `titel`.

## Dienste

| Dienst | Zweck |
|---|---|
| `pebs_assistent.offene_dokumente` | für die Claude-Aufgabe: wartende Dokumente mit Text und Rahmendaten |
| `pebs_assistent.auswertung_speichern` | Ergebnis speichern, Paperless und Ablage aktualisieren |
| `pebs_assistent.lauf` | Rückmeldung der Aufgabe nach jedem Lauf |
| `pebs_assistent.aufgabe` | Aufgabe abhaken, Frist/Text ändern, ausblenden |
| `pebs_assistent.neu_auswerten` | Dokument(e) erneut auswerten lassen |
| `pebs_assistent.ablegen` | Datei in einen Ordner unter dem Ablage-Ordner verschieben |
| `pebs_assistent.wiederholen` | fehlgeschlagene Schritte wiederholen |
| `pebs_assistent.entfernen` | aus der Liste nehmen, optional in Paperless/Drive löschen |
| `pebs_assistent.einstellungen` | Einsortieren und Umbenennen ändern |
| `pebs_assistent.verbindung_pruefen` | Paperless und Drive prüfen (ohne Ordner aufzulisten) |
| `pebs_assistent.datei_importieren` | Datei aus `/config`, `/share` oder `/media` wie einen Upload verarbeiten (z. B. aus Automationen; nur Administratoren) |

## Datenschutz

- Standardmäßig sehen nur Administratoren die Karte und dürfen die Dienste nutzen.
- Der Dokumenttext geht zur Auswertung an Claude (über die geplante Aufgabe) – wie bei jeder Auswertung durch eine KI.
- Konto-, Steuer-, Versicherten- und Ausweisnummern werden aus den Eckdaten herausgefiltert, IBANs in Texten
  unkenntlich gemacht. Aufgabentexte stehen nicht im Verlauf der Datenbank.
- API-Token und Adresse der Aufgabe liegen in `<config>/pebs_assistent/sofort.json` (Rechte 600), nie in Dienst-
  Antworten, Sensoren oder im Log; die Karte schickt den Token verschlüsselt mit einem Einmalschlüssel.

## Lizenz

MIT
