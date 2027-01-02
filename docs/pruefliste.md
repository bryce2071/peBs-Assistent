# Prüfliste vor jeder Änderung an einer peBs-Karte oder -Integration

Regel des Nutzers vom 2.1.2027 – der **erste Schritt** jeder Änderung: alle festen Regeln mitprüfen. Sind sie in der Karte
enthalten, die gerade geändert wird, und stimmen sie? Was fehlt oder falsch ist, gleich mit ändern und ihm danach sagen, was
es war. Nicht nur die Stelle ansehen, um die es geht.

Schnellprüfung: `python werkzeuge/karten_pruefen.py <Repo-Ordner> …` (hier im Repo; zeigt nur Abweichungen). Sie findet, was sich
am Text erkennen lässt. Ob ein Hilfetext **stimmt**, sieht man nur beim Lesen.

Kommt eine Regel dazu, hier eine Zeile ergänzen (und, wenn es geht, im Werkzeug).

## 1. Erklärungen und Neuigkeiten

- [ ] Die Hilfetexte hinter dem Fragezeichen **ganz lesen**, nicht nur einen Punkt ergänzen: Widerspricht ein alter Punkt dem neuen
      (etwa „öffnet in einem neuen Tab“, obwohl es jetzt gleich hier aufgeht)? Alte Punkte berichtigen.
- [ ] Neues steht als eigener Punkt mit „(neu in x.y)“ da – auf **jeder** beteiligten Karte, auch im Assistenten.
- [ ] Standardpunkte vorhanden: Fragezeichen und Zahnrad, Auf- und Zuklappen, Markieren und kopieren, ✕ zum Leeren, Ansicht
      bleibt stehen, Volle Breite, Auswahllisten von A bis Z, Zuletzt aktualisiert – jeweils, wo es das in der Karte gibt.
- [ ] Erklärungen nur hinter dem Fragezeichen (grün), Einstellungen nur hinter dem Zahnrad (blau), zu einem einzelnen Kasten das
      kleine Fragezeichen an dessen Überschrift.
- [ ] README und CLAUDE.md sagen dasselbe wie die Karte.

## 2. Bedienung

- [ ] Ganze Zeile antippbar, Doppelpfeil rechts, unten eine Zeile „Zuklappen“ (`PebsKlappen`).
- [ ] Angetipptes öffnet sich an Ort und Stelle, nichts springt nach oben (`PebsPosition`, `PebsEinblenden`, `data-pebs-weiter`).
- [ ] ✕ in jedem Feld (`PebsLeeren`), Texte und Zahlen markierbar (`PebsMarkieren`), Rückmeldung beim Speichern (`PebsSpeichern`).
- [ ] Jeder Knopf, der Daten holt, dreht sich; daneben „Zuletzt aktualisiert: TT.MM.JJJJ, HH:MM Uhr“ (`PebsAktualisieren`, `pebsStand`).
- [ ] Auswahllisten mit Namen von A bis Z (`data-pebs-az`); Listen mit eigener Reihenfolge (Zeiträume, Zustand …) nicht.
- [ ] Volle Breite: kein `max-width` in Pixeln und kein `margin: 0 auto` am äußeren Rahmen.
- [ ] Orange Zahlen führen durch: Menü → Tab → Reiter → Bereich → Eintrag, auf jeder Stufe dieselbe Summe; auch Fragen an Claude.
- [ ] Knöpfe, die etwas als bezahlt markieren, heißen „Als bezahlt markieren“.
- [ ] Alles lässt sich im gewohnten Editor von Home Assistant in Feldern ändern (`getConfigForm`), nicht nur im Code.

## 3. Dokumente, Bilder, Videos, Listen

- [ ] Jede Datei öffnet in der gemeinsamen Ansicht mit Zoom und „Drucken“ (`data-pebs-ansehen`), nie mit `window.open` – auch Treffer
      einer Suche. Ausdrückliche Knöpfe „Öffnen“ und „In Paperless“ bleiben.
- [ ] Listen druckt `window.pebsAssistent.liste`, eigene Vorschauen laden mit `PebsLaden`.
- [ ] Signierte Links gelten mindestens eine Stunde (`expires: 3600`).

## 4. Entscheiden und Automatik

- [ ] Fragen und Entscheidungen stehen im peBs Assistenten, in der Karte nur der Sprung genau zum Eintrag – und zurück.
- [ ] Jede Frage bringt alles mit, was man zum Beantworten braucht: Dokumente, Buchungen, Werte.
- [ ] Sicheres selbst erledigen und nur melden, bei Unsicherheit fragen; alles lässt sich rückgängig machen oder umhängen.
- [ ] Vor dem Anlegen auf Doppeltes prüfen; sicher Doppeltes löschen und melden, sonst fragen und beide zeigen.
- [ ] Beim Einlesen nie etwas Unlesbares still weglassen: zählen, zeigen und fragen (Grundregel, gilt für alles).
- [ ] Was an einer Stelle erledigt ist, ist überall erledigt (`docs/verbund.md`).
- [ ] Bereiche mit Zahlen oder Listen sagen, woher sie kommen und was zu tun ist („Für dich: …“).
- [ ] Ein gefundener Fehler wird gleich in allen Integrationen behoben, nicht nur an der einen Stelle.

## 5. Technik und Veröffentlichung

- [ ] Gemeinsame Bausteine unverändert und überall in derselben Fassung.
- [ ] Zeitgeber über `nach_start.py`; lange Schleifen in Stücken.
- [ ] Keine echten Namen, Adressen, Beträge oder Nummern in öffentlichen Repos; Lizenz und Haftungsausschluss vorhanden.
- [ ] In Übersetzungen und `services.yaml` keine spitzen und keine geschweiften Klammern in Texten.
- [ ] Versionsnummer an allen Stellen gleich, vor dem Hochladen neu abholen (andere Sitzungen arbeiten mit).

## 6. Vor der Antwort „fertig“

- [ ] Release und Prüfung auf GitHub grün, über den Marketplace genau diese Nummer installiert.
- [ ] Neustart nur in der Neustart-Zentrale eintragen (`pebs_logs_auswertung.neustart`), nie selbst auslösen.
- [ ] Dashboard „Sonstiges“, Tab „peBs HA GitHub-Repos“: Zeile des Repos prüfen; Sicherungs-Repo nachziehen.
- [ ] Ihm sagen, was beim Mitprüfen gefehlt hat und was nicht geprüft ist.
