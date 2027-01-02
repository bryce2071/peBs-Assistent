# peBs-Verbund – Meldungen, Aufgaben und Fragen über alle peBs-Integrationen

Ab peBs Assistent 1.69.0. Ziel (Wunsch des Nutzers, Dez 2026): Bei jeder Meldung, Aufgabe oder Frage in einer
peBs-Integration steht, was die anderen Integrationen dazu wissen – und was an einer Stelle erledigt oder beantwortet
wird, ist überall erledigt und steht nicht mehr offen da.

Entscheidungen des Nutzers:

- Zentrale ist der **peBs Assistent** (Dienste `verbund_status` und `zusammenhang`, Code in `verbund.py`,
  Regeln ohne Home Assistant in `verbund_logik.py`).
- Erledigt an einer Stelle heißt **überall erledigt** – dort mit „erledigt in <Integration> am …“ und „Wieder zeigen“.
- **Dieselbe Sache** = gleiche Art der Meldung (`thema`) und mindestens ein gemeinsamer starker Bezug (gleiche Buchung,
  Bestellnummer, dasselbe Dokument, dieselbe Mail …) in verschiedenen Integrationen; dazu, was aus einem Eintrag
  entstanden ist (Claude-Fragen, Aufgaben). Was Claude darüber hinaus findet, kommt nur als Vorschlag zum Bestätigen
  (bestätigte Paare in `daten["verbund"]["links"]`; Vorschläge folgen).
- Anzeige: **eingeklappt mit Kurzzeile** („Dazu in anderen Integrationen: Bestellliste 2 · Dokumente · Claude-Fragen“),
  antippen zeigt alles.

## Bezüge

Texte `art:wert`, in allen Integrationen gleich. Stark (zählen für „dieselbe Sache“):

| Art | Wert | Wer kennt es |
|-----|------|--------------|
| `buchung` | uid einer Buchung in peBs Kontoauszüge (wie in deren Dienst `buchungen`, `belege`) | Kontoauszüge, Assistent (Zahlungsabgleich), Einkäufe, Fahrtenbuch, Kostenaufstellung, Google Play |
| `vertrag` | Kennung eines Vertrags in peBs Kontoauszüge | Kontoauszüge |
| `bestellnr` | Bestellnummer (groß, ohne Leerzeichen), z. B. `302-1234567-1234567`, `D01-…` | Bestellliste, Kontoauszüge, Garantien, Assistent (Mails/Dokumente) |
| `vertragsnr` | Vertrags-, Versicherungs- oder Kundennummer | Versicherungen, Kontoauszüge, Assistent |
| `rechnungsnr` | Rechnungsnummer | Assistent, Kontoauszüge |
| `paperless` | Kennung in Paperless-ngx | Assistent, Versicherungen, Gehaltsabrechnungen, Einkäufe … |
| `dokument` / `mail` | Kennung eines Dokuments bzw. einer Mail im Assistenten | Assistent |
| `aufgabe` | Kennung einer Aufgabe in peBs Familienaufgaben | Familienaufgaben |
| `eintrag` | Schlüssel eines Eintrags aus dem Baustein „Weitergeben“ (`w…`) – „ist daraus entstanden“ | alle |

Schwach (nur Anzeige, nie gemeinsames Erledigen): `haendler:<name klein>`, `konto:<Name>`, `person:<Name>`,
`betrag:<Cent>`, `produkt:<Name>`.

## Was eine Integration anbietet

1. **`<domain>.verbund_eintraege`** (nur Antwort): `{ok, name, karte, eintraege: [...]}` – je Eintrag
   `id` (fest), `art` (hinweis | aufgabe | frage | entscheidung …), `thema` (Art der Meldung, z. B. `neu`,
   `preiserhoehung`, `erstattung`; gleiche Sache nur bei gleichem Thema), `titel`, `text`, `status`
   (offen | erledigt | ignoriert | spaeter), `datum`, `zeit` (der letzten Antwort), `bezuege`, `schluessel` (Schlüssel
   aus „Weitergeben“, `PebsWeitergeben.schluessel` mit Quelle = Name der Karte und der id, die die Karte dort nutzt),
   `verbund` (falls aus der Zentrale: {von, von_name, status, zeit}), `link` ({karte: Kartentyp, parameter: {...}} –
   den Weg zum Dashboard kennt die Zentrale).
2. **`<domain>.verbund_status`**: `{id, status, von, von_name, notiz}` – Stand aus einer anderen Integration setzen
   (mit Vermerk woher) und **nicht** an die Zentrale zurückmelden. Antwort `{ok}`.
3. **`<domain>.verbund_suchen`** (nur Antwort): `{bezuege: [...]}` → `{ok, name, karte, treffer: [{art, id, titel,
   text, datum, betrag, bezug, stark, link}]}` – Daten der Integration zu Bezügen anderer (Bestellungen, Buchungen,
   Verträge, Garantien …). `bezug` = welcher gesuchte Bezug passte (genau wie angefragt).
4. Eigene Antwort des Nutzers (Erledigt, Ignorieren, Wieder zeigen …) an **`pebs_assistent.verbund_status`** melden:
   `{herkunft: <domain>, id, status, titel, schluessel, bezuege}` – nur, wenn es den Dienst gibt; Fehler schlucken.
5. Nach jeder Änderung der Einträge das Ereignis **`pebs_verbund_geaendert`** mit `{herkunft: <domain>}` feuern – die
   Zentrale holt dann neu (sonst spätestens alle 15 Minuten).
6. In der Karte unter jedem Eintrag den Baustein **`PebsVerbund`** (gleich in allen peBs-Karten, direkt nach
   „Weitergeben“): `PebsVerbund.html(this, {herkunft: DOMAIN, id, schluessel, bezuege})`. Bei Einträgen, die über die
   Zentrale erledigt wurden, die Marke „erledigt in <von_name> am <Datum>“ zeigen.
7. In der Karte die neuen Funktionen in den zugeklappten Erklärungen beschreiben (Wunsch des Nutzers).

8. **`<domain>.verbund_dokumente`** (nur Antwort, ab Assistent 1.85.0) – nur, wenn es kein `verbund_suchen` für
   Dokumente gibt, weil die Daten in der Integration bleiben sollen (Gehalt, Gesundheit): `{bezuege: ["paperless:…",
   "dokument:…"]}` → `{ok, name, karte, treffer: [{art, id, titel, text, bezug, link}]}`. `titel` ist nur der Bereich,
   in dem das Dokument liegt („Lohnsteuerbescheinigungen · 2025“) – keine Beträge, Namen oder Inhalte. Der Assistent
   zeigt ihn unter „Verarbeitet und weitergeleitet an“ (Dienst `verteilung`); `zusammenhang` fragt diesen Dienst nicht.
   Jede Integration, die Dokumente übernimmt, bietet `verbund_suchen` (mit `paperless:`/`dokument:`) oder diesen an.
9. **`<domain>.verbund_korrektur`** (ab Assistent 1.88.0) – damit lässt sich aus dem Dokument heraus zurücknehmen und
   ändern, was es in der Integration bewirkt hat, und es dorthin geben. Felder: `aktion`, `dokument` (d…), `paperless_id`,
   `id` (Posten), `wert`, `angaben` (nur `annehmen`: titel, absender, art, datum, zusammenfassung, eckdaten).
   - `stand` (Standard, ändert nichts) → `{ok, name, posten, annehmen, annehmen_wahl, lesen_hinweis}`. `posten`: `[{id,
     treffer, titel, text, weg, weg_text, wahl_titel, wahl: [{wert, name}], aktuell, offen}]` – `treffer` = `id` aus
     `verbund_suchen`/`verbund_dokumente` (der Posten gehört zu genau dieser Zeile); ein einzelner Posten ohne `treffer`
     gilt für das ganze Dokument. `weg: true` = zurückgenommen (die Karte zeigt „Rückgängig“).
   - `annehmen`: „“ (nimmt nichts an bzw. läuft über `const.ZIELE`), „direkt“ (Aktion `annehmen`, bei `annehmen_wahl` mit
     `wert`) oder „lesen“ (braucht ein Feld der Auswertung: Der Assistent lässt neu auswerten und gibt Claude
     `lesen_hinweis` als `wunsch` mit).
   - `weg`, `zurueck`, `aendern` (mit `wert`) → `{ok, text}` oder `{ok: false, fehler}`. `weg` löscht nie ein Dokument und
     gilt auch nach dem neuen Auswerten bzw. Einlesen. Keine Beträge, Werte oder Personen in `titel`/`text`, wenn die
     Daten in der Integration bleiben sollen.
   Wer den Dienst anbietet, steht von selbst unter „Gehört zu“ und bekommt die Knöpfe – im Assistenten ist nichts
   einzutragen.

## Was die Zentrale tut

- Holt Einträge (`verbund_eintraege`) nach dem Ereignis, 75 s nach dem Start und alle 15 Minuten.
- `verbund_status`: setzt den Stand bei derselben Sache in anderen Integrationen (deren `verbund_status`; „später“
  bleibt, wo es gewählt wurde), schließt Claude-Fragen zum Schlüssel (offene abgebrochen, beantwortete gelesen) und ruft
  `familienaufgaben.verbund_status` mit `verweis` = Schlüssel (Aufgaben aus „Als Aufgabe“). Verlauf in
  `daten["verbund"]["log"]` (Karte des Assistenten, Einstellungen).
- `zusammenhang`: `{eintraege: [{ref, herkunft, id, schluessel, bezuege}], voll}` → je `ref` `{anzahl, kurz,
  erledigt, gruppen}`; fragt jede Integration mit `verbund_suchen` einmal mit allen Bezügen (90 s gemerkt), dazu
  verwandte Einträge, eigene Dokumente und Mails, Claude-Fragen und Aufgaben (`familienaufgaben.verweise`).
- Claude hakt Einträge ab (ab Assistent 1.68.0, eigener Weg: Karte schickt `erledigen` mit der Frage, Claude setzt
  `erledigt`, der Assistent ruft `<domain>.eintrag_erledigt`). Die Integration meldet das Abhaken wie eine eigene
  Antwort an `pebs_assistent.verbund_status` – so ist dieselbe Sache auch woanders erledigt.
  Wer mitmacht (Wunsch des Nutzers vom 20./27.12.2026: Einträge soll Claude abhaken, nicht er), mit Ziel: peBs
  Kontoauszüge ab 1.33.0 (`hinweis:<id>`), peBs Krankenkassenleistungen ab 1.14.0 (`hinweis:<id>`), peBs Strom &
  Wasser ab 1.27.0 (`hinweis:<id>`), peBs Google Play ab 1.7.0 (`hinweis:<id>`; dort wie in Strom & Wasser jeder nicht
  abgeschlossene Hinweis, auch „zu prüfen“ oder „später“ – „Rückgängig“ stellt ihn wie davor), peBs FRITZ!Box-Infos ab
  1.7.0 (`rueckruf:<id>`, an der Anrufzeile mit offenem Rückruf) und peBs Garantieablaufliste ab 2.2.0
  (`garantie:<id>`, nur „Garantie läuft bald ab“ → „Alles in Ordnung“). Ohne diesen Weg, weil sie eigene Rückfragen
  haben: peBs Versicherungen & Verträge ab 1.31.0 und peBs Hausanalyse Live ab 1.23.0 – dort speichert Claude
  `auftrag_speichern` mit `"erledigt": "gewollt" | "geaendert"`, die Regeln kommen als `erledigt_anleitung` mit deren
  `offene_auftraege`. Überall gilt: zurücknehmen („Rückgängig“) nur, solange der Eintrag noch so steht, wie Claude ihn
  abgehakt hat; abhaken heißt nie bezahlen, kündigen, archivieren oder sonst ändern.

## Stand der Integrationen

| Integration | ab Version | Einträge | Status | Suchen |
|-------------|-----------|----------|--------|--------|
| peBs Assistent (Zentrale) | 1.69.0 (Zeile unter Dokumenten/Mails ab 1.72.0, unter „Zu entscheiden“ ab 1.73.0) | – | – | eigene Dokumente/Mails |
| peBs Kontoauszüge | 1.32.0 (vertragsnr ab 1.35.0, Google-Bestellnummer ab 1.36.0) | Hinweise | ja; `eintrag_erledigt` ab 1.33.0 | Buchungen, Verträge |
| peBs Familienaufgaben | 1.18.0 | Aufgaben mit Verweis | ja (Verweis) | Aufgaben |
| peBs Bestellliste | 1.14.0 | – | – | Bestellungen |
| peBs Versicherungen & Verträge | 1.25.0 | Befunde (Thema = Regel, „preis“ → „preiserhoehung“) | ja; Befunde abhaken über eigene Rückfragen ab 1.31.0 | Verträge (vertragsnr, paperless) |
| peBs Garantieablaufliste | 1.2.0 | – | `eintrag_erledigt` ab 2.2.0 („Garantie läuft bald ab“) | Garantien (bestellnr, paperless, dokument) |
| peBs Geräteverwaltung | 1.0.0 | – | – | Geräte (dokument, paperless, bestellnr) |
| peBs Einkäufe | 1.6.0 | – | – | Kassenzettel (dokument, paperless, buchung) |
| peBs Laborwerte | 1.0.0 | – | – | Befunde (dokument, paperless) – nur Datum, Labor und Zahl der Werte (Gesundheitsdaten bleiben dort) |
| peBs Google Play | 1.4.0 | Hinweise („preis“ → „preiserhoehung“, „unklar“ → „ausgeblieben“) | ja; `eintrag_erledigt` ab 1.7.0 | Abos und Käufe (bestellnr ohne „..N“) |
| peBs Strom & Wasser | 1.20.0 | Hinweise (Thema „sw_<Bereich>“) | ja; `eintrag_erledigt` ab 1.27.0 | – |
| peBs Fahrtenbuch | 1.15.0 („Zu entscheiden“ mit `bezuege`) | – | – | Tankungen (paperless, buchung) |
| peBs Kostenaufstellung | 1.11.0 („Zu entscheiden“ mit `bezuege`, Zeile unter Posten) | – | – | Posten (buchung, dokument, paperless, vertrag) |
| peBs Gehaltsabrechnungen | 1.11.0 („Zu entscheiden“ mit `bezuege`, Zeile unter Monaten) | – | – | – (Gehaltsdaten bleiben dort) |
| peBs Krankenkassenleistungen | 1.13.0 (Zeile unter Hinweisen und Dokumenten), 1.14.0 (Hinweise abhaken) | – | meldet Antworten auf Hinweise (Kennung nur als Prüfsumme, neutraler Titel, Schlüssel aus „Weitergeben“, keine Bezüge); `eintrag_erledigt` | – (Gesundheitsdaten bleiben dort) |
| peBs FRITZ!Box-Infos | 1.5.0 („Zu entscheiden“ mit `schluessel`) | – | meldet erledigt/ignoriert/offen je Anruf; `eintrag_erledigt` für Rückrufe ab 1.7.0 | – |
| peBs Hausanalyse Live | 1.19.0 (Zeile unter Befunden) | – | meldet Antworten auf Befunde (Schlüssel aus „Weitergeben“); Befunde abhaken über eigene Rückfragen ab 1.23.0 | – |
| peBs Kaufwünsche | 1.11.0 | – | meldet gekauft / wieder aktiv (Schlüssel aller Bereiche) | – |
| peBs Portainer-Updates | 1.16.0 | – | meldet installierte Version („Vor dem Update prüfen“) | – |
| übrige | folgen | | | |

`verbund_dokumente` bieten: peBs Gehaltsabrechnungen ab 1.14.0, peBs Krankenkassenleistungen ab 1.15.0, peBs Strom &
Wasser ab 1.23.0.

## Ursprung und eigene Dokumente (ab Assistent 1.72.0)

- Ein Eintrag mit Bezug `eintrag:<Schlüssel>` (z. B. eine Aufgabe aus „Als Aufgabe“) wird mit den Bezügen seines
  Ursprungs gesucht (`_such_bezuege`): Er zeigt dessen Buchung, Bestellung und Dokumente, dazu die Claude-Fragen zum
  Ursprung.
- `zusammenhang` findet einen Eintrag auch nur über `schluessel` (ohne herkunft/id).
- Dokumente und Mails des Assistenten (herkunft `pebs_assistent`, id = Kennung) bringen ihre Bezüge selbst mit
  (`_eigene_bezuege`): `dokument:`/`mail:`, `paperless:`, `buchung:` der zugeordneten Zahlung, `rechnungsnr:` (feste
  Nummern) bzw. `vertragsnr:` (Kunden-/Vertragsnummern) aus `logik.rechnung_oder_aufgabe`.
- `verbund_status`: Geht ein Stand an dieselbe Sache in einer anderen Integration, schließen auch deren Claude-Fragen
  und Aufgaben (Verweis = ihr Schlüssel), nicht nur die des Eintrags, an dem geantwortet wurde.
- Ab 1.72.2 auch, wenn der Ursprung ein Dokument oder eine Mail des Assistenten ist: Der Schlüssel aus „Weitergeben“
  (`quelle` „peBs Assistent“, `id` „dok:<Kennung>“ bzw. „mail:<Kennung>“) wird zurückgerechnet
  (`verbund_logik.wg_schluessel`, gleich wie `PebsWeitergeben.schluessel` in den Karten).
- „Dieselbe Sache“ über gleiches Thema und starken Bezug gilt ab 1.72.3 nur, wenn die Daten (`datum`) beider Einträge
  höchstens 120 Tage auseinander liegen (fehlt eins, zählt es nicht). `vertragsnr:` schreiben alle Integrationen nur
  mit Buchstaben und Ziffern, groß (peBs Kontoauszüge ab 1.35.0 aus den Buchungstexten, peBs Versicherungen & Verträge
  ab 1.25.0 aus den Verträgen).

## „Zu entscheiden“ (ab Assistent 1.73.0)

- Unter jedem Eintrag in „Zu entscheiden“ steht „Dazu in anderen Integrationen“. Bezüge: Feld `bezuege` des Eintrags
  (aus `assistent_offen` der Integration) und `paperless_id`/`dokument` des Eintrags. `herkunft` = Domain der
  Integration, `id` = Kennung des Eintrags – deren eigene Treffer zeigt die Zentrale dort nicht.
- Integrationen geben `bezuege` mit, wenn sie mehr wissen als das Dokument (Fahrtenbuch ab 1.15.0: `buchung:` der
  Tankzahlung bzw. der zum Tankbeleg passenden Abbuchung; Kostenaufstellung ab 1.11.0: Buchungen, Belege und Vertrag
  aller Zahlungen eines Eintrags).
- Ab 1.73.1 zeigt die Zentrale einen Treffer (gleiche `art` und `id`) je Eintrag nur einmal, auch wenn er über
  mehrere Bezüge passt – `verbund_suchen` darf je passendem Bezug einen Treffer liefern.
- Ab 1.73.3 darf ein Eintrag `schluessel` mitbringen (Schlüssel aus „Weitergeben“ in der Karte der Integration):
  Dann zeigt die Zeile auch Aufgaben und Claude-Fragen dazu, auch ganz ohne Bezüge. Meldet die Integration einen
  neuen Stand mit diesem Schlüssel an `verbund_status` (ohne eigene Einträge im Verbund geht das auch), schließen
  Aufgaben und Claude-Fragen mit.
- Ab 1.73.2 fasst sie ab drei Treffern einer Integration mit gleichem `titel` (z. B. „Kosten: Haus · Versicherung“ je
  Zahlung eines Vertrags) eine Zeile zusammen: „12 Einträge vom … bis …, zusammen … €“ (`verbund_logik.buendeln`,
  Feld `anzahl`; Link des neuesten). Integrationen liefern deshalb Einzeltreffer, keine eigenen Summenzeilen.

## Dubletten (ab Assistent 1.91.0, gilt für alle Integrationen)

Jede Integration prüft ihre eigenen Einträge. Dokumente in Paperless und Synology Drive löscht nur der Assistent.

- **Sicher doppelt**: selbst aussortieren (der ältere Eintrag bleibt) und melden – `assistent_offen` liefert neben
  `gruppen` das Feld `meldungen`: `[{id, titel, text, paperless_id | dokument | datei, zurueck}]`. Die Karte zeigt sie oben
  in „Zu tun“ mit „OK“ und (bei `zurueck: true`) „Doch keine – zurückholen“. Beides kommt als
  `assistent_entscheiden` mit `gruppe: "meldung"`, `id` und `aktion: ok | zurueck` zurück. Meldungen zählen nirgends mit
  (`nur_anzahl`, Sensoren); nach „OK“ liefert die Integration sie nicht mehr. Zurückgeholtes wird nie wieder von selbst
  aussortiert.
- **Unsicher**: ein Eintrag in `gruppen` mit der Frage „Ist das doppelt?“ und dem Feld `paar`: zwei bis vier
  `{titel, text, angaben: [[Name, Wert, anders?]], paperless_id | dokument | datei}`. Die Karte zeigt sie direkt unter der
  Frage nebeneinander, am Handy untereinander; `anders` (wahr) hebt eine abweichende Angabe hervor.
  Ab Assistent 1.120.0 dazu `behalten` je Seite: Schlüssel der Aktion, die genau diese Seite behält – die Karte zeigt dort
  „Dieses behalten“.
- **Kein Doppel**: anderes Datum, anderer Betrag, andere Nummer oder eine andere Person – nicht fragen.
