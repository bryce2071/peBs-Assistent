/* peBs Assistent – Karte
 * Wird von der Integration ausgeliefert und auf allen Dashboards geladen: type: custom:pebs-assistent-karte
 * Hochladen (Dateien oder Fotos, mehrere Seiten = ein PDF), Aufgaben (zu tun), Dokumente mit Auswertung und
 * Weitergabe an andere peBs-Integrationen, Einstellungen (Einsortieren, Import-Ordner beobachten, direkt in Paperless
 * angekommene Dokumente übernehmen, Sofort-Auswertung).
 * Je Dokument „Ablage & Abschluss“: Ablauf-Leiste, Ordner (mit vorhandenen Ordnern zum Antippen) und Dateiname,
 * Einsortieren & abschließen, Nur einsortieren, Nur abschließen, Anderer Ordner, Zurück in den Import-Ordner; abgeschlossene
 * Dokumente stehen unter dem Filter „Abgeschlossen“. Oben in der Liste: „Alle einsortieren“ (Dienste ablegen, abschliessen,
 * ordner) und ab 1.65.0 „Alle mit „nichts zu tun“ abschließen“ (Dienst abschliessen mit nichts_zu_tun, Feld nichts_grund).
 * Unter der Auswertung jedes Dokuments und jeder Antwort von Claude: Kopieren, Teilen (Android: Auswahl der App) und Als
 * Aufgabe in peBs Familienaufgaben (Baustein „Weitergeben“). Fragen aus anderen peBs-Karten (Knopf „Claude fragen“)
 * beantwortet dieselbe Claude-Aufgabe; sie stehen unter „Zu tun“ (Dienst frage, Websocket pebs_assistent/fragen).
 * „Zu tun“ ist die zentrale Liste: Aufgaben (je Aufgabe eine Zeile, Schlüssel <Eintrag>:<Aufgabe>) und „Rückfragen an
 * Claude“ (je Dokument, Mail oder Frage aus einer anderen Karte eine Zeile, Schlüssel <Eintrag>:rueckfrage). Aufgeklappt
 * steht darunter der ganze Eintrag – derselbe wie in „Dokumente“ bzw. „E-Mails“, keine Kopie. Erledigte Aufgaben und
 * beantwortete Rückfragen der letzten 30 Tage stehen zugeklappt darunter. Ab 1.43.0: Ansicht „Nach Frist“ oder
 * „Neueste zuerst“ (nach dem Eingang erstellt der Aufgabe), Standardansicht und „zuletzt angesehen“ je Benutzer über den
 * Websocket-Befehl pebs_assistent/anzeige (pebs_assistent/daten liefert sie als anzeige); „neu“ an allem, was seit dem
 * letzten Blick auf die Liste kam (_besuchBeginnen/_besuchEnde, nach NEU_GESEHEN_S Sekunden _gesehenMerken).
 * E-Mails (Reiter „E-Mails“): alle eingehenden Mails des Postfachs (IMAP-Integration), ausgewertet von derselben
 * Claude-Aufgabe – zuordnen (peBs Dexcom direkt, sonst als Dokument mit Ziel), als Dokument übernehmen, in Gmail ablegen
 * (Label beim Tippen aus den vorhandenen wählen). Oben in jeder aufgeklappten Mail: Erledigt, Im Postfach löschen,
 * In den Spam-Ordner (beides nimmt sie sofort aus der Liste) und – wenn es einen Abmelde-Link gibt – die Abmelde-Box
 * (Ein-Klick über Home Assistant oder Abmeldeseite, nur wenn Absender, Link und Claudes Spam-Prüfung passen). Über der
 * Liste „Von Claude prüfen lassen“ für Mails ohne Spam-Prüfung.
 * Liste über den Websocket-Befehl pebs_assistent/mails, Text über pebs_assistent/mail_text, Aktionen über den Dienst mail.
 * Daten über den Websocket-Befehl pebs_assistent/daten, Änderungen über die Dienste der Integration.
 * Rezepte (Reiter „Rezepte“, ab 1.38.0): Rezeptliste mit „einlösbar bis“ – aus der Auswertung (Screenshot der
 * E-Rezept-App, Rezeptausdruck), aus dem Teilen-Menü der Home-Assistant-App (ohne Zugangscode) und von Hand. Eintragen,
 * Ändern, Eingelöst / Wieder offen, Entfernen über den Dienst rezept; „Zuletzt geteilt“ zeigt, was die App schickt.
 * Rezepte ohne eigene Aufgabe stehen unter „Zu tun“ › „Rezepte einlösen“; die Aufgabe „Rezept einlösen“ eines Dokuments
 * und seine Rezepte haken sich gegenseitig ab (in der Integration).
 * Ruhiges Aufklappen: Was aufgeklappt wird, bleibt erst stehen, gleitet dann an den oberen Rand und trägt einen
 * kräftigen Rahmen; beim Neuzeichnen bleibt stehen, was oben im Bild ist (Elemente mit data-anker, _ruhigVorher/-Nachher);
 * Aufgeklapptes rollt nur so weit ins Bild, dass sein Anfang zu sehen ist (PebsPosition.zeigen); Sprung-Links (Übersicht
 * „Hier:“ oben in „Zu tun“, „(N neu)“, „neue Antwort von Claude“) bringen ihr Ziel ab 1.58.1 an den oberen Rand.
 * Zahlungen (Reiter „Zahlungen“, ab 1.42.0): alles, was zu überweisen ist – Rechnungen aus Dokumenten und Mails mit
 * Zahlungsaufgabe, nach Fälligkeit; „Als bezahlt markieren“ (Dienst zahlung, aktion bezahlt) hakt ab und archiviert, der Abgleich
 * mit peBs Kontoauszüge sucht die Buchung trotzdem weiter („Buchung fehlt“ nach einer Woche ohne). Eigener Kartentyp
 * custom:pebs-zahlungen-karte (nur dieser Reiter, z. B. als Ansicht im Dashboard Finanzen) – Sprünge aus anderen
 * peBs-Karten gehen weiter an die Karte des Assistenten.
 * Optionen: tab (zu_tun | zahlungen | mails | dokumente | rezepte | einstellungen), nur_tab (nur dieser Reiter), titel.
 *
 * Zentrale Stelle für andere peBs-Karten:
 * - window.pebsAssistent.oeffnen(hass, {ansicht: "hochladen" | "entscheiden" | "dokument", ziel, gruppe, dokument, titel,
 *   zurueck, zurueckText, herkunft, dateien}) springt hierher (Adresse mit ?pebs=…); oben steht dann, worum es geht, und
 *   ein Link zurück. „dokument“ klappt ein Dokument auf (z. B. die Rechnung zu einer Buchung in peBs Kontoauszüge).
 * - Rechnungen: Jede Rechnung wird mit peBs Kontoauszüge abgeglichen (Dienst zahlung: bestätigen, verwerfen, lösen);
 *   Filter „Rechnungen“ im Reiter Dokumente.
 * - „Zu entscheiden“ (im Reiter Zu tun): Einträge jeder Integration mit den Diensten assistent_offen und
 *   assistent_entscheiden (z. B. Fahrtenbuch: Tankbelege ohne Tankung, Tankzahlungen laut Konto ohne Eintrag).
 *   Ab 1.46: Bereiche mit mehr als ENT_ZU_AB Einträgen sind zugeklappt (Kopf antippen; Wahl je Bereich gemerkt), und
 *   ein Eintrag kann details mitbringen (Zeilen mit Datum, Text, Betrag, Angaben, Link, Knöpfen je Zeile).
 * - Ab 1.48: Aufträge „Werte lesen“ (lesen) anderer Integrationen stehen nicht unter „Rückfragen an Claude“.
 * - Ab 1.51: Kassenbons mit Positionen (Feld einkauf) tragen den Chip „N Artikel“ – er springt mit
 *   window.pebsEinkaeufe.oeffnen in die Karte von peBs Einkäufe.
 * - Ab 1.76: Packungsfotos (Feld packung) werden in peBs Medikamente ein Eintrag unter „Zu entscheiden“; ein Eintrag kann
 *   mit dokumente (Paperless-Kennungen) an mehreren Dokumenten stehen.
 * - Ab 1.74: Laborbefunde mit Werten (Feld labor) tragen den Chip „N Laborwerte“ – er springt mit
 *   window.pebsLaborwerte.oeffnen in die Karte von peBs Laborwerte (je Person der neueste Stand jedes Werts).
 * - Ab 1.53: „Beleg suchen“ an Zahlungen ohne Datei (Dienst beleg_suchen), oben nur Dringendes (Zahlen an den Reitern,
 *   Aufteilung oben im Reiter Zu tun), Ablage mit „Von:“/„Nach:“/„Name:“ kompakt.
 * - Ab 1.52: Datei überall im Eintrag – Feld dokument (Kennung im Assistenten) vor paperless_id und datei, auch je Zeile
 *   der details; Sprachnachrichten (audio/*) spielen im Eintrag; „Ansehen“ im Dokument zeigt die Seiten im Eintrag.
 * - Ab 1.58: Überschriften als Balken – h3 für die Bereiche in „Zu tun“ (Zu entscheiden, Rückfragen an Claude, Rezepte
 *   einlösen, Aufgaben; kräftig mit Streifen links), h4 für Gruppen und Abschnitte (hell; rot/grün/grau je Bedeutung),
 *   zugeklappte Bereiche über _bereichKnopf (Klasse aufklapp bereich). Farben über --balken* in _css().
 * - Ab 1.58.1: Bereiche unter „Zu entscheiden“ mit „zuklappen“/„aufklappen“ rechts im Balken (kein Knopf mehr am Ende
 *   bzw. darunter), Zahlen in den h3-Balken, Hinweise ohne Bereich über „Zu entscheiden“, Sprung-Links an den oberen Rand.
 * - Ab 1.58.2: „… zuklappen“ zusätzlich am Ende jedes offenen Bereichs (_fussKnopf) – Zu entscheiden, Erledigt,
 *   Beantwortete Rückfragen, zugeklappte Gruppen in Zahlungen, Eingelöst bei den Rezepten.
 */
const VERSION = "1.111.0";
const ABLESEN_ZAEHLER = { strom: ["Strom (Bezug, 1.8.0)", "kWh"], einspeisung: ["Einspeisung (2.8.0)", "kWh"], wasser: ["Wasser", "m³"], gas: ["Gas", "m³"] };
const BONZEILE = "/api/pebs_assistent/bonzeile/"; // ab 1.101: Bild einer Zeile eines Kassenzettels
/* Paperless-Kennungen eines Eintrags in „Zu entscheiden“: sein Dokument und (ab 1.76) weitere im Feld dokumente. */
const entPaperless = (e) => [e.paperless_id, ...(Array.isArray(e.dokumente) ? e.dokumente : [])].map(Number).filter((n) => n > 0);
const DOMAIN = "pebs_assistent";
// „Zu entscheiden“: Bereiche mit mehr Einträgen sind zugeklappt; Wahl je Bereich und „Details immer zeigen“ im Browser
const ENT_ZU_AB = 5;
const ENT_ANSICHT_SPEICHER = "pebs-assistent-zu-entscheiden";
// Dokument im Eintrag („Zu entscheiden“): pdf.js aus frontend/pdfjs, erst bei Bedarf geladen; höchstens so viele gemerkt
const PDFJS_VERSION = "6.2.108";
const PDFJS_BASIS = new URL("./pdfjs/", import.meta.url).href;
const ENT_DOK_MERKEN = 4;
const ENT_DOK_ZOOM = [1, 1.5, 2, 3];
const HERKUNFT = "peBs Assistent";
const TABS = [
  ["zu_tun", "Zu tun", "mdi:clipboard-check-outline"],
  ["zahlungen", "Zahlungen", "mdi:bank-transfer-out"],
  ["mails", "E-Mails", "mdi:email-outline"],
  ["dokumente", "Dokumente", "mdi:file-document-multiple-outline"],
  ["rezepte", "Rezepte", "mdi:pill"],
  ["steuer", "Steuer", "mdi:calculator-variant-outline"], // ab 1.66.0: Steuerliste
  ["einstellungen", "Einstellungen", "mdi:cog-outline"],
];
// Rezepte: Art (wie im Dienst rezept) und Symbol je Stand
const REZEPT_ART = [["kasse", "Kassenrezept"], ["privat", "Privatrezept"], ["sonstige", "Sonstiges"]];
const REZEPT_ICON = { offen: "mdi:pill", bald: "mdi:pill", unbekannt: "mdi:pill", abgelaufen: "mdi:pill-off", eingeloest: "mdi:check-circle-outline" };
const FILTER = [
  ["alle", "Alle"], ["antworten", "Neue Antworten"], ["zu_tun", "Mit Aufgaben"], ["rechnungen", "Rechnungen"], ["arbeit", "In Arbeit"], ["fehler", "Probleme"], ["import", "Im Import-Ordner"], ["abgeschlossen", "Abgeschlossen"],
];
// Stand der Zahlung einer Rechnung (vom Abgleich mit peBs Kontoauszüge): Reihenfolge, Farbe, Symbol, kurzer Text
const RECHNUNG_STAND = {
  vorschlag: [0, "akzent", "mdi:bank-transfer", "Zahlung gefunden?"],
  fehlt: [1, "muss", "mdi:bank-remove", "Buchung fehlt"],
  ueberfaellig: [2, "muss", "mdi:alert-circle-outline", "überfällig"],
  teilweise: [3, "sollte", "mdi:circle-half-full", "teilweise bezahlt"],
  offen: [4, "", "mdi:cash-clock", "offen"],
  erwartet: [5, "", "mdi:timer-sand", "erwartet"],
  markiert: [6, "gut", "mdi:check-circle-outline", "als bezahlt markiert"],
  erledigt: [7, "", "mdi:check", "bezahlt, ohne Buchung"],
  // ab 1.64.0: älter als die erste Buchung in peBs Kontoauszüge, keine Zahlung gefunden – vermutlich erledigt
  vermutlich: [8, "", "mdi:history", "vermutlich erledigt"],
  keine: [9, "", "mdi:cancel", "keine Zahlung nötig"],
  doppelt: [9, "", "mdi:content-duplicate", "doppelt – aussortiert"], // ab 1.63: dieselbe Rechnung wie ein anderer Eintrag
  beleg: [10, "", "mdi:receipt-text-check-outline", "laut Beleg bezahlt"],
  bar: [10, "gut", "mdi:cash-check", "bar bezahlt"], // ab 1.71: laut Beleg oder von Hand – keine Buchung zu erwarten
  bezahlt: [11, "gut", "mdi:bank-check", "bezahlt"],
};
const RECHNUNG_GRUPPEN = [
  ["alle", "Alle", () => true],
  ["offen", "Offen", (st) => ["ueberfaellig", "offen", "erwartet", "teilweise", "fehlt"].includes(st)],
  ["bestaetigen", "Zu bestätigen", (st) => st === "vorschlag"],
  ["bezahlt", "Bezahlt", (st) => ["bezahlt", "erledigt", "beleg", "bar", "markiert", "keine", "doppelt", "vermutlich"].includes(st)],
];
// Reiter Zahlungen: Gruppen in dieser Reihenfolge – Schlüssel, Überschrift, Symbol, Stände, zugeklappt
const ZL = "zahlung"; // aufgeklappte Zeile im Reiter Zahlungen: „<Eintrag>:zahlung“
// Reiter Steuer (ab 1.66.0): aufgeklappte Zeile „<Eintrag>:steuer:<Posten>“; Arten wie in steuer_logik.ARTEN
const ST = "steuer";
const STEUER_ART = [["beleg", "Beleg"], ["bescheinigung", "Bescheinigung"], ["bescheid", "Bescheid"]];
const STEUER_MAX_POSTEN = 4;
const ZAHLUNGS_GRUPPEN = [
  ["fehlt", "Buchung fehlt", "mdi:bank-remove", ["fehlt"], false],
  ["bestaetigen", "Zahlung gefunden? Bitte bestätigen", "mdi:bank-transfer", ["vorschlag"], false],
  ["ueberweisen", "Zu überweisen", "mdi:bank-transfer-out", ["ueberfaellig", "offen", "teilweise"], false],
  // ab 1.90.0: Buchung müsste längst da sein und ist nicht gefunden (Feld ohne_buchung) – auch schon Abgeschlossenes
  ["ohne", "Ohne Buchung", "mdi:bank-off-outline", [], true],
  ["markiert", "Bezahlt – Buchung wird gesucht", "mdi:timer-sand", ["markiert"], false],
  ["erwartet", "Lastschriften & Gutschriften", "mdi:calendar-sync-outline", ["erwartet"], true],
  ["archiv", "Bezahlt & archiviert", "mdi:archive-check-outline", ["bezahlt", "erledigt", "beleg", "bar", "keine"], true],
  ["doppelt", "Doppelt – aussortiert", "mdi:content-duplicate", ["doppelt"], true], // ab 1.63
  // ab 1.64.0: Rechnungen vor der ersten Buchung in peBs Kontoauszüge (etwa aus dem Altbestand) – nicht zu überweisen
  ["vermutlich", "Vermutlich erledigt – älter als die Kontoauszüge", "mdi:history", ["vermutlich"], true],
];
// Gruppe einer Zahlung im Reiter Zahlungen: „Ohne Buchung“ geht vor dem Stand (ab 1.90.0)
const zGruppe = (r) => (r?.ohne_buchung ? "ohne" : (ZAHLUNGS_GRUPPEN.find(([, , , staende]) => staende.includes(r?.stand)) || [])[0] || null);
const Z_ZAEHLT = ["fehlt", "bestaetigen", "ueberweisen", "ohne"]; // diese Gruppen ergeben die Zahl am Reiter (orange)
// ab 1.63: Stände, bei denen eine Zahlung von Hand als Doppel einer anderen aussortiert werden kann (Knopf „Doppelt“)
const DOPPELT_KNOPF = ["offen", "ueberfaellig", "vorschlag", "erwartet", "markiert", "fehlt"];
// ab 1.67: Stände ohne gefundene Zahlung, bei denen „Nochmals suchen“ steht – und danach, wenn nichts gefunden wurde,
// „Keine Zahlung gefunden – trotzdem erledigt“ (bei „Buchung fehlt“ macht das schon „Als bezahlt markieren“)
const SUCHE_STAENDE = ["ueberfaellig", "offen", "teilweise", "markiert", "fehlt", "erwartet"];
const Z_GRAU = ["archiv", "doppelt", "vermutlich"]; // Gruppen im Reiter Zahlungen mit grauem Balken (Erledigtes)
// ab 1.71: „Bar bezahlt“ – abhaken und archivieren wie „Als bezahlt markieren“, aber ohne Suche nach einer Buchung
const BAR_KNOPF = (id) => `<button class="knopf klein flach" data-aktion="z-bar" data-dok="${id}" title="Bar bezahlt: abhaken und archivieren – ohne Suche nach einer Buchung und ohne „Buchung fehlt“"><ha-icon icon="mdi:cash"></ha-icon>Bar bezahlt</button>`;
// ab 1.98.0: steht unter „Zu überweisen“ (wie logik.zu_ueberweisen) – nur dort gibt es den GiroCode
const zuUeberweisen = (r) => ["ueberfaellig", "offen", "teilweise"].includes(r?.stand) && r?.richtung !== "ein";
// ab 1.98.0: GiroCode – Prüfung der IBAN mit peBs Kontoauszüge → Klasse des Kastens und Symbol
const GIRO_PRUEFUNG = {
  bekannt: ["gut", "mdi:shield-check-outline"],
  neu: ["", "mdi:shield-outline"],
  anders: ["muss", "mdi:shield-alert-outline"],
  eigen: ["sollte", "mdi:account-alert-outline"],
  ungeprueft: ["", "mdi:shield-off-outline"],
};
// QR-Code (Zeilen aus „1“ = dunkel und „0“, ohne Rand) als SVG: immer schwarz auf Weiß mit vier Modulen Rand – im
// dunklen Design liest eine Banking-App ihn sonst nicht.
const giroSvg = (zeilen) => {
  const n = zeilen.length;
  const g = n + 8;
  let d = "";
  zeilen.forEach((z, y) => {
    for (let x = 0; x < n;) {
      if (z[x] !== "1") { x++; continue; }
      let l = 1;
      while (x + l < n && z[x + l] === "1") l++;
      d += `M${x + 4} ${y + 4}h${l}v1h-${l}z`;
      x += l;
    }
  });
  return `<svg class="giro-qr" viewBox="0 0 ${g} ${g}" shape-rendering="crispEdges" role="img" aria-label="GiroCode"><rect width="${g}" height="${g}" fill="#fff"/><path d="${d}" fill="#000"/></svg>`;
};
// Derselbe QR-Code als PNG (zum Speichern): 10 Pixel je Modul.
const giroPng = (zeilen, skala = 10) => new Promise((fertig) => {
  const n = zeilen.length;
  const c = document.createElement("canvas");
  c.width = c.height = (n + 8) * skala;
  const k = c.getContext("2d");
  k.fillStyle = "#fff";
  k.fillRect(0, 0, c.width, c.height);
  k.fillStyle = "#000";
  zeilen.forEach((z, y) => { for (let x = 0; x < n; x++) if (z[x] === "1") k.fillRect((x + 4) * skala, (y + 4) * skala, skala, skala); });
  c.toBlob(fertig, "image/png");
});
const ARCHIV_TAGE = 90; // so lange stehen Bezahlte unter „Bezahlt & archiviert“
const IN_ARBEIT = ["neu", "drive", "paperless", "wartet"];
// ab 1.65.0: warum ein Dokument mit „nichts zu tun“ bei „Alle abschließen“ in der Liste bleibt – nichts_grund von der
// Integration (logik.nichts_zu_tun_grund), „entscheiden“ kennt nur die Karte; Text nach der Anzahl, in dieser Reihenfolge
const NICHTS_GRUND = [
  ["zahlung", "mit offener oder zu bestätigender Zahlung"],
  ["rueckfrage", "mit neuer Antwort oder laufender Rückfrage an Claude"],
  ["entscheiden", "mit etwas „zu entscheiden“"],
  ["problem", "mit Problem"],
  ["arbeit", "in Arbeit"],
  ["einsortieren", "zum Einsortieren im Import-Ordner"],
  ["beleg", "mit offenem Belegformular"],
];
const STATUS_FARBE = { neu: "info", drive: "info", paperless: "info", wartet: "warten", ausgewertet: "gut", abgelegt: "gut", weitergegeben: "gut", fehler: "fehler" };
const STATUS_ICON = { neu: "mdi:upload", drive: "mdi:cloud-upload-outline", paperless: "mdi:text-recognition", wartet: "mdi:timer-sand", ausgewertet: "mdi:check", abgelegt: "mdi:folder-check-outline", weitergegeben: "mdi:share-circle", fehler: "mdi:alert-circle-outline" };
const VERTEILUNG_MERKEN_MS = 60000; // „Verarbeitet und weitergeleitet an“: Antwort der Integrationen so lange merken
const WEITER_KLASSE = { ok: "gut", fehler: "fehler", hinweis: "sollte" };
const WEITER_ICON = { ok: "mdi:share-circle", fehler: "mdi:alert-circle-outline", hinweis: "mdi:alert-outline", laeuft: "mdi:progress-clock", geplant: "mdi:timer-sand" };
const ordnerName = (pfad) => String(pfad || "").split("/").filter(Boolean).pop() || "";
const statusIcon = (d) => (d.status === "paperless" && d.paperless_stand === "wartet" ? "mdi:tray-full" : STATUS_ICON[d.status] || "mdi:circle-small");
// Zustände einer Aufgabe. Ab 1.59.0 drei Abschlüsse, bei denen nichts getan wurde: abgeschlossen ist eine Aufgabe an
// a.erledigt (Zeitpunkt), a.status sagt, wie – erledigt, nichts zu tun, nein – mache ich nicht, ignoriert.
const AUFGABE_STATUS = [["offen", "offen"], ["zu_pruefen", "zu prüfen"], ["zu_klaeren", "zu klären"], ["wartet", "wartet auf Antwort"], ["erledigt", "erledigt"], ["hat_sich_erledigt", "nichts zu tun"], ["abgelehnt", "nein – mache ich nicht"], ["ignoriert", "ignoriert"]];
const STATUS_NAME = Object.fromEntries(AUFGABE_STATUS);
const STATUS_ABSCHLUSS = ["erledigt", "hat_sich_erledigt", "abgelehnt", "ignoriert"];
const STATUS_OHNE_TUN = { hat_sich_erledigt: "mdi:minus-circle-outline", abgelehnt: "mdi:close-circle-outline", ignoriert: "mdi:cancel" }; // Symbol im Kreis links
// Auswahl in jeder Aufgabe: was noch zu tun ist (ab 1.61.0 mit „später …“), darunter die Abschlüsse
const statusWahl = (st, a = null) => [
  ["noch zu tun", [...AUFGABE_STATUS.filter(([k]) => !STATUS_ABSCHLUSS.includes(k)), ["spaeter", st === "spaeter" && a?.spaeter ? `später – ab ${kurzDatum(a.spaeter)}` : "später …"]]],
  ["abschließen", AUFGABE_STATUS.filter(([k]) => STATUS_ABSCHLUSS.includes(k))],
].map(([titel, liste]) => `<optgroup label="${titel}">${liste.map(([k, n]) => `<option value="${k}" ${k === st ? "selected" : ""}>${n}</option>`).join("")}</optgroup>`).join("");
// Ab 1.61.0: „später“ – zurückgestellt bis zu einem Tag (a.spaeter, JJJJ-MM-TT). Bis dahin steht die Aufgabe nur unter
// „Zurückgestellt“; ab dem Tag ist sie wieder da und „neu“ (der Assistent setzt ihren Eingang auf den Beginn des Tages).
const spaeterAktiv = (a) => !!(a && !a.erledigt && !a.geloescht && a.spaeter && tageBis(a.spaeter) > 0);
const tagIso = (d) => new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
const tagPlus = (tage) => { const d = new Date(); d.setHours(12, 0, 0, 0); d.setDate(d.getDate() + tage); return tagIso(d); };
const monatPlus = (n) => {
  const d = new Date(); d.setHours(12, 0, 0, 0);
  const t = d.getDate(); d.setDate(1); d.setMonth(d.getMonth() + n);
  d.setDate(Math.min(t, new Date(d.getFullYear(), d.getMonth() + 1, 0).getDate()));
  return tagIso(d);
};
const tagText = (iso) => new Date(`${String(iso).slice(0, 10)}T12:00:00`).toLocaleDateString("de-DE", { weekday: "short", day: "2-digit", month: "2-digit" });
const SPAETER_WAHL = [["Morgen", () => tagPlus(1)], ["In 3 Tagen", () => tagPlus(3)], ["In 1 Woche", () => tagPlus(7)], ["In 2 Wochen", () => tagPlus(14)], ["In 1 Monat", () => monatPlus(1)]];
// „Zu tun“ › Rückfragen an Claude: aufgeklappte Zeile „<Eintrag>:rueckfrage“; Stände, in denen Claude noch dran ist
const RF = "rueckfrage";
const RF_OFFEN = ["geplant", "faellig", "laeuft"];
const euro = (x) => `${Number(x || 0).toLocaleString("de-DE", { minimumFractionDigits: 2, maximumFractionDigits: 2 })} €`;
const EINSORTIEREN = [
  ["aus", "Aus", "Alles bleibt im Import-Ordner – deine übrigen Ordner werden nicht angesehen."],
  ["vorschlag", "Vorschlag", "Die Auswertung schlägt einen Ordner vor, du legst per Knopf ab."],
  ["automatisch", "Automatisch", "Direkt nach der Auswertung einsortieren, fehlende Ordner anlegen."],
];
const BILD = /\.(jpe?g|png|webp|gif|tiff?|bmp|heic|heif)$/i;
// E-Mails: Symbol je Kategorie, Filter, Einstellungen
const KAT_ICON = {
  persoenlich: "mdi:account-outline", rechnung: "mdi:receipt-text-outline", vertrag: "mdi:file-sign", bestellung: "mdi:cart-outline",
  versand: "mdi:truck-delivery-outline", termin: "mdi:calendar-clock", behoerde: "mdi:bank-outline", gesundheit: "mdi:medical-bag",
  bank: "mdi:piggy-bank-outline", newsletter: "mdi:newspaper-variant-outline", werbung: "mdi:tag-outline", benachrichtigung: "mdi:bell-outline",
  sicherheit: "mdi:shield-key-outline", sonstiges: "mdi:email-outline",
};
// Liegt eine Mail nicht mehr in Gmail (Stand vom letzten Abruf): Symbol je Grund
const POSTFACH_ICON = { papierkorb: "mdi:trash-can-outline", spam: "mdi:alert-octagon-outline", geloescht: "mdi:delete-forever-outline", weg: "mdi:email-off-outline" };
const MAIL_FILTER = [
  ["alle", "Alle"], ["ungesehen", "Ungesehen"], ["zu_tun", "Mit Aufgaben"], ["wichtig", "Wichtig"], ["wartet", "Wartet auf Claude"],
  ["abmelden", "Abmelden möglich"], ["abstellbar", "Abstellbar"], ["zugeordnet", "Zugeordnet"], ["werbung", "Werbung & Newsletter"], ["spam", "Spam-Verdacht"],
  ["erledigt", "Erledigt"], ["ausgeblendet", "Ausgeblendet"],
];
const DOK_JE_LAUF = 15; // so viele Dokumente wertet Claude je Lauf aus (Arbeitsanweisung)
const BREITE_SPEICHER = "pebs-assistent-breite"; // ab 1.108.0, je Gerät: "schmal" = Karte höchstens 1100 px, sonst volle Breite
const BELEG_TEIL_SPEICHER = "pebs-assistent-beleg-teil"; // ab 1.108.0, je Gerät: Anteil des Belegs neben dem Formular in Prozent
const BELEG_TEIL_STANDARD = 41;
const BELEG_TEIL_MIN = 18;
const BELEG_TEIL_MAX = 78;
const AUTO_ZU_SPEICHER = "pebs-assistent-auto-zu"; // Meldung „automatisch abgeschlossen“ ausgeblendet bis (Zeitpunkt)
const DUB_ZEIGEN = 5; // so viele Meldungen „war eine Dublette“ stehen gleich da – der Rest mit „Alle N anzeigen“ (ab 1.107.0)
const DOK_MARK_MAX = 150; // so viele Dokumente auf einmal ankreuzen – so viele zeigt die Liste (Dienste: MAX_SAMMEL)
const MARK_MAX = 300; // so viele Mails auf einmal ankreuzen (wie MAIL_AEHNLICHE_MAX im Dienst mail)
const MAIL_CLAUDE = [
  ["sofort", "Sofort", "Etwa 10 Minuten sammeln, dann auswerten."],
  ["1", "Stündlich", "Höchstens einmal je Stunde ein eigener Lauf."],
  ["3", "Alle 3 Stunden", "Höchstens alle 3 Stunden ein eigener Lauf."],
  ["lauf", "Nur geplant", "Nur bei den geplanten Läufen."],
];
const MAIL_UEBERNEHMEN = [
  ["vorschlag", "Vorschlag", "Claude schlägt vor, du übernimmst per Knopf."],
  ["automatisch", "Automatisch", "Was Claude vorschlägt, kommt gleich nach Paperless."],
];
const PARAM = "pebs"; // ?pebs=hochladen|entscheiden&pebs_ziel=…&pebs_zurueck=…
// Was oben steht, wenn eine andere peBs-Karte zum Hochladen hierher springt (Schlüssel = Ziel der Weitergabe)
const HOCHLADEN_TEXT = {
  fahrtenbuch: { titel: "Tankbeleg hochladen", icon: "mdi:gas-station", text: "Foto oder PDF vom Tankbeleg wählen und hochladen. Paperless liest ihn, das Fahrtenbuch macht daraus eine Tankung – eingetragen wird gleich hier, meist fehlt nur der km-Stand." },
  krankenkasse: { titel: "Unterlagen der Krankenkasse hochladen", icon: "mdi:medical-bag", text: "Leistungsauskunft, Patientenquittung, Medikationsliste oder Krankmeldung (am besten als PDF). Nach der Texterkennung bekommt peBs Krankenkassenleistungen sie sofort; die Person erkennt die Integration selbst." },
  versicherungen: { titel: "Versicherungsunterlagen hochladen", icon: "mdi:shield-check-outline", text: "Versicherungsschein, Nachtrag, Beitragsrechnung oder Vertragsunterlagen. Nach der Texterkennung liest peBs Versicherungen & Verträge sie gleich ein." },
  strom_wasser: { titel: "Rechnung hochladen", icon: "mdi:lightning-bolt-outline", text: "Strom-, Gas- oder Wasserrechnung, Abschlag oder Bescheid. Nach der Texterkennung liest peBs Strom & Wasser sie gleich ein." },
};
// Nur Seiten dieser Home-Assistant-Oberfläche („/dashboard-x/y…“) – keine fremden Adressen
const pfadOk = (p) => typeof p === "string" && p.length <= 300 && /^\/[^/\\\s<>"'`][^\\\s<>"'`]*$/.test(p);
const navigieren = (pfad) => {
  history.pushState(null, "", pfad);
  window.dispatchEvent(new CustomEvent("location-changed", { detail: { replace: false } }));
};
// Zahl aus einem Eingabefeld: „1.234,5“, „48,12“, „48.12“; ganz: „97.205“ ist 97205 (km-Stand)
const zahlLesen = (t, ganz = false) => {
  let s = String(t ?? "").trim().replace(/\s/g, "");
  if (!s) return null;
  if (s.includes(",")) s = s.replace(/\./g, "").replace(",", ".");
  else if (ganz) s = s.replace(/\./g, "");
  const x = Number(s);
  return Number.isFinite(x) ? x : NaN;
};
const MAX_BYTES = 15 * 1024 * 1024;
const GLEITEN_STOPP = ["wheel", "touchstart", "pointerdown", "keydown"]; // beenden das sanfte Gleiten nach oben
// „Zu tun“ (ab 1.43.0): Ansicht nach Frist oder neueste zuerst (Standard je Benutzer) und Markierung „neu“ – was seit
// dem letzten Blick auf die Liste dazukam (je Benutzer, auf allen Geräten; Eingang = Feld erstellt der Aufgabe)
const ZU_TUN_ANSICHTEN = [
  ["frist", "Nach Frist", "mdi:calendar-clock", "Überfällig, nächste 7 Tage, später, ohne Frist"],
  ["eingang", "Neueste zuerst", "mdi:sort-clock-descending-outline", "Was zuletzt dazukam, steht oben – nach Tagen"],
];
const EINGANG_GRUPPEN = [["Heute", 0], ["Gestern", 1], ["Letzte 7 Tage", 6], ["Älter", Infinity]]; // Tage zurück
const NEU_ERSTMALS_H = 24; // noch nie angesehen: neu ist, was in den letzten 24 Stunden kam
const NEU_GESEHEN_S = 4; // so lange muss die Liste zu sehen sein, damit sie als angesehen gilt
const NEU_LADEN_S = 60; // zurück zur Liste: ältere Daten erst neu holen (Stand der anderen Geräte)
const NEU_TITEL = "Seit deinem letzten Blick auf diese Liste dazugekommen";

const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
/* ab 1.62.2: Anfangs- und End-Tag eines Knopfs, der auch im Kopf eines Eintrags (button.d-kopf) stehen kann. Dort als
   <span role="button">: Ein <button> im <button> beendet der Browser den Kopf schon vor dem inneren Knopf – der Rest der
   Kopfzeile, der Pfeil und das Aufgeklappte rutschen aus dem Rahmen (sah aus wie „Rahmen geht nicht ganz herum“).
   Der Klick geht trotzdem nur an den Chip: _verdrahten lässt nur das innerste Element mit data-aktion handeln. */
const kopfKnopf = (imKopf) => (imKopf ? ['span role="button"', "span"] : ["button", "button"]);
// ab 1.53.1: Text einer Integration mit Zeilenumbrüchen → je Zeile ein Punkt der Hilfe (escaped)
const absaetze =(s) => String(s ?? "").split("\n").map((t) => t.trim()).filter(Boolean).map(esc);
const datum = (iso) => {
  if (!iso) return "–";
  const s = String(iso).slice(0, 10);
  return s.length === 10 ? `${s.slice(8, 10)}.${s.slice(5, 7)}.${s.slice(0, 4)}` : s;
};
const kurzDatum = (iso) => (iso ? `${String(iso).slice(8, 10)}.${String(iso).slice(5, 7)}.` : "");
const zeit = (iso) => {
  if (!iso) return "–";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return String(iso);
  const heute = new Date();
  const uhr = d.toLocaleTimeString("de-DE", { hour: "2-digit", minute: "2-digit" });
  if (d.toDateString() === heute.toDateString()) return `heute ${uhr}`;
  const gestern = new Date(heute); gestern.setDate(heute.getDate() - 1);
  if (d.toDateString() === gestern.toDateString()) return `gestern ${uhr}`;
  return `${d.toLocaleDateString("de-DE", { day: "2-digit", month: "2-digit", year: "numeric" })} ${uhr}`;
};
/* Beginn des Tages vor „tage“ Tagen (0 = heute) in Millisekunden – für die Gruppen von „Neueste zuerst“. */
const tagBeginn = (tage = 0) => { const d = new Date(); d.setHours(0, 0, 0, 0); d.setDate(d.getDate() - tage); return d.getTime(); };
/* Eingang einer Aufgabe kurz (unter den Überschriften Heute, Gestern …): heute und gestern die Uhrzeit, sonst Wochentag
   und Tag, aus einem anderen Jahr mit Jahr. */
const eingangText = (ms) => {
  if (!ms) return "";
  const d = new Date(ms);
  if (ms >= tagBeginn(1)) return d.toLocaleTimeString("de-DE", { hour: "2-digit", minute: "2-digit" });
  const jahr = d.getFullYear() !== new Date().getFullYear() ? { year: "numeric" } : {};
  return d.toLocaleDateString("de-DE", { weekday: "short", day: "2-digit", month: "2-digit", ...jahr });
};
const heuteIso = () => { const d = new Date(); return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10); };
const tageBis = (iso) => (iso ? Math.round((new Date(String(iso).slice(0, 10)) - new Date(heuteIso())) / 86400000) : null);
const fristText = (iso) => {
  const t = tageBis(iso);
  if (t === null) return "";
  if (t < -1) return `seit ${-t} Tagen überfällig`;
  if (t === -1) return "seit gestern überfällig";
  if (t === 0) return "heute fällig";
  if (t === 1) return "morgen fällig";
  if (t <= 14) return `in ${t} Tagen fällig`;
  return `bis ${datum(iso)}`;
};
const fristKlasse = (iso) => { const t = tageBis(iso); return t === null ? "" : t < 0 ? "ueber" : t <= 7 ? "bald" : ""; };
const groesse = (b) => (b > 1048576 ? `${(b / 1048576).toFixed(1).replace(".", ",")} MB` : `${Math.max(1, Math.round(b / 1024))} kB`);
const zufall = (n = 16) => Array.from(crypto.getRandomValues(new Uint8Array(n)), (x) => "abcdefghijklmnopqrstuvwxyz0123456789"[x % 36]).join("");
const norm = (s) => String(s ?? "").toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "");

// ------------------------------------------------------------------ Position halten (gleich in allen peBs-Karten)
// Was man antippt, bleibt beim Neuzeichnen der Karte genau an seiner Stelle auf dem Bildschirm – auch wenn sie kurz
// nachlädt (solange hält die Karte ihre Höhe). Verschwindet es (z. B. ein erledigter Eintrag), rückt das Nächste an
// seine Stelle. Zeichnet die Karte ohne Tippen neu (neue Daten), bleibt stehen, was oben im Bild ist. Rollt man selbst
// (Wischen, Mausrad, Tasten), tippt man außerhalb der Karte oder ändert sich die Größe des Bildes (Tastatur auf dem
// Handy), hält der Baustein nichts mehr fest; Elemente in einem Fenster über der Seite hält er nie. Von selbst rollt
// eine Karte nie mehr ganz nach oben: PebsPosition.zeigen(el) bringt Aufgeklapptes nur so weit ins Bild, dass sein
// Anfang zu sehen ist ({ ganz: true }: das ganze Element, wenn es passt); nur Sprünge aus einer anderen Karte dürfen
// mit { oben: true } an den oberen Rand. Erkannt werden Elemente am Merkmal (data-…, id, name, for, href; sonst Tag und
// Klassen) und ihrer Nummer darunter – so übersteht der Halt das Neuzeichnen (innerHTML).
// „Weitere zeigen“ (Attribut data-pebs-weiter am Knopf, bei Umschaltern nur im zugeklappten Zustand): gehalten wird,
// was über dem Knopf steht, nicht der Knopf oder das Nächste – neue Zeilen wachsen nach unten, die Ansicht bleibt stehen.
// Einbinden: PebsPosition.anbinden(this.shadowRoot) direkt nach attachShadow; mehrfaches Anbinden schadet nicht.
class PebsPosition {
  static anbinden(wurzel) {
    if (!wurzel || typeof MutationObserver === "undefined" || typeof wurzel.addEventListener !== "function") return null;
    let p = PebsPosition.gebunden.get(wurzel);
    if (!p) {
      try {
        p = new PebsPosition(wurzel);
      } catch (_e) {
        return null; // Tests ohne echtes DOM: ohne Halt
      }
      PebsPosition.gebunden.set(wurzel, p);
    }
    return p;
  }

  // Element ins Bild bringen, ohne zu springen: nur wenn sein Anfang nicht zu sehen ist, und nur so weit wie nötig.
  static zeigen(el, { oben = false, ganz = false, glatt = true } = {}) {
    if (!el?.isConnected || typeof el.getBoundingClientRect !== "function") return;
    for (const w of [el.shadowRoot, el.getRootNode?.()]) {
      const p = w && PebsPosition.gebunden.get(w);
      if (!p) continue;
      p.loslassen(); // die Karte will selbst dorthin – nichts mehr festhalten …
      p.frei = Date.now() + 1200; // … auch nicht beim gleich folgenden Neuzeichnen
    }
    const r = el.getBoundingClientRect();
    if (!r.height && !r.width) return;
    const kopf = PebsPosition.kopf(el);
    const hoehe = window.innerHeight || document.documentElement.clientHeight || 0;
    let dy = 0;
    if (oben || r.top < kopf) dy = r.top - kopf - 8;
    else {
      // so viel vom Anfang soll zu sehen sein: ein Drittel des Bildes – mit ganz das ganze Element, wenn es passt
      const passt = ganz && r.height <= hoehe - kopf - 16;
      const anfang = passt ? r.height : Math.min(r.height, Math.max(80, (hoehe - kopf) * 0.33));
      if (r.top + anfang > hoehe) dy = Math.min(r.top + anfang - hoehe + 8, r.top - kopf - 8);
    }
    if (Math.abs(dy) >= 1) PebsPosition.rollen(el, dy, glatt);
  }

  // Unterkante der Kopfleiste von Home Assistant (Titel und Tabs) – darunter beginnt das Sichtbare
  static kopf(start) {
    let n = start;
    for (let i = 0; i < 40 && n; i += 1) {
      const host = n.getRootNode?.()?.host;
      if (!host) break;
      if (host.localName === "hui-root") {
        const r = host.shadowRoot?.querySelector(".header")?.getBoundingClientRect();
        if (r) return r.height > 0 ? Math.max(0, r.bottom) : 0;
        break;
      }
      n = host;
    }
    try {
      const h = parseFloat(getComputedStyle(document.documentElement).getPropertyValue("--header-height"));
      return Number.isFinite(h) && h > 0 ? h : 56;
    } catch (_e) {
      return 56;
    }
  }

  // Der Bereich, in dem die Karte rollt (in Home Assistant meist die ganze Seite)
  static rollbar(start) {
    for (let n = start; n;) {
      n = n.assignedSlot || n.parentElement || n.parentNode?.host || null;
      if (!n || n === document.body || n === document.documentElement) break;
      let oy = "";
      try {
        oy = getComputedStyle(n).overflowY;
      } catch (_e) {
        oy = "";
      }
      if (["auto", "scroll", "overlay"].includes(oy) && n.scrollHeight > n.clientHeight + 1) return n;
    }
    return document.scrollingElement || document.documentElement;
  }

  // Rollen; gibt den Bereich zurück und wie weit er sich (sofort) bewegt hat
  static rollen(start, dy, glatt = false) {
    const s = PebsPosition.rollbar(start);
    const vorher = s.scrollTop;
    let ruhig = false;
    try {
      ruhig = matchMedia("(prefers-reduced-motion: reduce)").matches;
    } catch (_e) {
      ruhig = false;
    }
    try {
      s.scrollBy({ top: dy, behavior: glatt && !ruhig ? "smooth" : "instant" });
    } catch (_e) {
      s.scrollTop += dy;
    }
    return { s, bewegt: s.scrollTop - vorher };
  }

  // Merkmal eines Elements, das das Neuzeichnen übersteht (leer: keins)
  static merkmal(el) {
    if (!el || el.nodeType !== 1 || !el.attributes) return "";
    const teile = [];
    for (const a of el.attributes) {
      const stark = (a.name.startsWith("data-") && !a.name.startsWith("data-pebs")) ||
        ["id", "name", "for", "href"].includes(a.name);
      if (stark && a.value.length <= 300) teile.push(`[${a.name}="${window.CSS.escape(a.value)}"]`);
    }
    if (teile.length) return el.localName + teile.join("");
    const klassen = [...(el.classList || [])].filter((k) => !/^(auf|zu|offen|aktiv|an|aus|busy|laeuft|neu|gewaehlt|markiert)$/.test(k));
    return klassen.length ? el.localName + klassen.map((k) => `.${window.CSS.escape(k)}`).join("") : "";
  }

  static global() {
    if (PebsPosition.angemeldet) return;
    PebsPosition.angemeldet = true;
    const nutzer = () => {
      const t = Date.now();
      for (const p of PebsPosition.alle) {
        if (!p.wurzel.host?.isConnected) PebsPosition.alle.delete(p); // kommt beim nächsten Tippen wieder dazu
        p.bewegt = t;
        p.loslassen();
      }
    };
    let startY = null;
    window.addEventListener("wheel", nutzer, { passive: true, capture: true });
    window.addEventListener("touchstart", (ev) => { startY = ev.touches?.[0]?.clientY ?? null; }, { passive: true, capture: true });
    window.addEventListener("touchmove", (ev) => {
      const y = ev.touches?.[0]?.clientY;
      if (startY === null || y === undefined || Math.abs(y - startY) > 10) nutzer(); // kleines Zittern beim Tippen zählt nicht
    }, { passive: true, capture: true });
    window.addEventListener("keydown", (ev) => {
      const t = ev.composedPath?.()[0];
      if (t && (t.isContentEditable || ["input", "textarea", "select"].includes(t.localName))) return;
      if (["PageDown", "PageUp", "ArrowDown", "ArrowUp", "Home", "End", " "].includes(ev.key)) nutzer();
    }, true);
    // Ein Tipp außerhalb einer Karte (auch auf die Bildlaufleiste) beendet ihren Halt
    window.addEventListener("pointerdown", (ev) => {
      const pfad = ev.composedPath?.() || [];
      for (const p of PebsPosition.alle) if (!pfad.includes(p.wurzel)) p.loslassen();
    }, { passive: true, capture: true });
    // Tastatur auf dem Handy, Drehen, anderes Fenster: das Bild ändert sich – der Browser rollt dann selbst
    window.addEventListener("resize", nutzer, { passive: true });
    window.visualViewport?.addEventListener("resize", nutzer, { passive: true });
  }

  constructor(wurzel) {
    this.wurzel = wurzel;
    this.halt = null; // nach dem Tippen: { kette, seit, ende, max, hoehe }
    this.oben = null; // ohne Tippen: was oben im Bild ist
    this.bewegt = 0;
    this.gerollt = 0;
    this.min = null;
    this.box = null;
    this.uhr = null;
    this.bild = 0;
    this.frei = 0; // bis dahin hält der Baustein nichts fest (die Karte rollt selbst, zeigen)
    const merken = (ev) => this.tippen(ev);
    wurzel.addEventListener("pointerdown", merken, true);
    wurzel.addEventListener("click", merken, true);
    wurzel.addEventListener("change", merken, true);
    wurzel.addEventListener("keydown", (ev) => { if (ev.key === "Enter" || ev.key === " ") merken(ev); }, true);
    PebsPosition.global();
    this.zeichnenAbfangen();
    this.beob = new MutationObserver(() => this.neu());
    this.beob.observe(wurzel, { childList: true, subtree: true });
  }

  // Zeichnet die Karte alles neu (wurzel.innerHTML = …), ist die neue ha-card einen Moment lang leer. Der Browser
  // rollte dann ganz nach oben. Deshalb vorher die Höhe festhalten; neu() gibt sie wieder frei.
  zeichnenAbfangen() {
    const art = typeof ShadowRoot === "undefined" ? null : Object.getOwnPropertyDescriptor(ShadowRoot.prototype, "innerHTML")
      || Object.getOwnPropertyDescriptor(window.Element?.prototype || {}, "innerHTML");
    if (!art?.set || !(this.wurzel instanceof ShadowRoot)) return;
    const p = this;
    Object.defineProperty(this.wurzel, "innerHTML", {
      configurable: true,
      get() { return art.get.call(this); },
      set(html) {
        const host = this.host;
        if (!p.min && host?.isConnected && host.style) {
          const h = host.getBoundingClientRect().height;
          if (h && PebsPosition.rollbar(host).scrollTop >= 1) {
            p.min = { alt: host.style.minHeight };
            host.style.minHeight = `${Math.round(h)}px`;
          }
        }
        art.set.call(this, html);
      },
    });
  }

  // Die neue ha-card, solange sie ihren Inhalt noch nicht zeigt (Lit zeichnet erst im nächsten Schritt)
  unfertig() {
    const k = this.wurzel.querySelector("ha-card");
    return k?.shadowRoot && !k.shadowRoot.querySelector("slot") ? k : null;
  }

  tippen(ev) {
    const jetzt = Date.now();
    if (ev.type !== "pointerdown" && this.halt && jetzt - this.halt.seit < 800) return; // schon gemerkt
    const host = this.wurzel.host;
    if (!host?.isConnected) return;
    const pfad = ev.composedPath?.() || [];
    const ziel = pfad.find((n) => n?.nodeType === 1 && n.getRootNode?.() === this.wurzel);
    const kette = [];
    for (let el = ziel; el && kette.length < 8; el = el.parentElement) {
      const k = this.eintrag(el);
      if (k) kette.push(k);
    }
    // Eindeutige Merkmale (data-…, id) zuerst: Klassen allein treffen nach dem Aufklappen leicht die nächste Zeile
    kette.sort((a, b) => b.sel.includes("[") - a.sel.includes("["));
    const oben = this.obenFinden();
    if (oben) kette.push(oben); // zur Not: was oben im Bild ist
    const weiter = pfad.find((n) => n?.nodeType === 1 && n.hasAttribute?.("data-pebs-weiter"));
    const fest = weiter ? this.darueber(weiter) : null;
    if (fest) kette.splice(0, kette.length, fest);
    if (!kette.length) return;
    PebsPosition.alle.add(this);
    this.anschliessen();
    this.mindestEnde();
    this.halt = { kette, seit: jetzt, ende: jetzt + PebsPosition.FENSTER, max: jetzt + PebsPosition.MAX,
      hoehe: host.getBoundingClientRect().height || 0 };
    this.wecker();
  }

  // Was über einem Knopf „Weitere zeigen“ steht (am Knopf hochsteigen, bis davor etwas mit Merkmal kommt)
  darueber(knopf) {
    for (let n = knopf; n && n.getRootNode?.() === this.wurzel; n = n.parentElement) {
      const oben = n.getBoundingClientRect().top;
      for (let v = n.previousElementSibling; v; v = v.previousElementSibling) {
        const k = v.getBoundingClientRect().bottom <= oben + 1 ? this.eintrag(v) : null;
        if (k) return { ...k, danach: null, davor: null };
      }
    }
    return null;
  }

  eintrag(el) {
    const sel = PebsPosition.merkmal(el);
    if (!sel) return null;
    const r = el.getBoundingClientRect();
    if (!r.height && !r.width) return null;
    return { sel, nr: this.nummer(el, sel), top: r.top, danach: this.nachbar(el, "nextElementSibling"),
      davor: this.nachbar(el, "previousElementSibling") };
  }

  nachbar(el, richtung) {
    let n = el[richtung];
    for (let i = 0; n && i < 6; i += 1, n = n[richtung]) {
      const sel = PebsPosition.merkmal(n);
      const r = n.getBoundingClientRect();
      if (sel && (r.height || r.width)) return { sel, nr: this.nummer(n, sel), top: r.top };
    }
    return null;
  }

  nummer(el, sel) {
    try {
      return Math.max(0, [...this.wurzel.querySelectorAll(sel)].indexOf(el));
    } catch (_e) {
      return 0;
    }
  }

  finden(sel, nr) {
    try {
      return this.wurzel.querySelectorAll(sel)[nr] || null;
    } catch (_e) {
      return null;
    }
  }

  // Nach dem Neuzeichnen (MutationObserver – noch vor dem nächsten Bild)
  neu(versuch = 0) {
    const jetzt = Date.now();
    if (this.halt && jetzt > this.halt.ende) this.loslassen(false);
    const host = this.wurzel.host;
    if (!host?.isConnected) {
      this.mindestEnde();
      return;
    }
    const karte = versuch < 5 ? this.unfertig() : null;
    if (karte) { // erst messen, wenn die ha-card fertig ist – noch vor dem nächsten Bild, notfalls im nächsten
      const weiter = () => this.neu(versuch + 1);
      if (versuch < 4) Promise.resolve(karte.updateComplete).then(weiter, weiter);
      else requestAnimationFrame(weiter);
      return;
    }
    PebsPosition.alle.add(this);
    this.anschliessen(); // ab jetzt merkt sich der Baustein beim Rollen, was oben im Bild ist
    if (jetzt < this.frei) {
      // die Karte rollt gerade selbst (zeigen) – nichts festhalten
    } else if (this.halt) {
      this.halt.ende = Math.min(this.halt.max, Math.max(this.halt.ende, jetzt + PebsPosition.NACHLAUF));
      this.mindestHalten(); // erst die Höhe halten, dann messen – sonst rollt der Browser schon nach oben
      if (this.halten(this.halt.kette, true)) this.mindestEnde();
      this.wecker();
    } else if (this.oben && jetzt - this.bewegt > 400 && jetzt - this.gerollt > 200) {
      this.halten([this.oben], false); // nicht, während die Seite noch rollt (Schwung nach dem Wischen)
    }
    if (!this.halt) this.mindestEnde();
    this.oben = this.obenFinden();
  }

  halten(kette, tipp) {
    for (const k of kette) {
      let el = this.finden(k.sel, k.nr);
      let soll = k.top;
      if (!el && k.danach) el = this.finden(k.danach.sel, k.danach.nr); // das Nächste rückt an die Stelle
      if (!el && k.davor) {
        el = this.finden(k.davor.sel, k.davor.nr);
        soll = k.davor.top;
      }
      if (!el) continue;
      const r = el.getBoundingClientRect();
      if (!r.height && !r.width) continue;
      const dy = r.top - soll;
      if (Math.abs(dy) < 1) return true;
      const { s, bewegt } = PebsPosition.rollen(this.wurzel.host, dy, false);
      if (Math.abs(bewegt) >= 1 && Math.abs(el.getBoundingClientRect().top - r.top) < 0.5) {
        // bleibt beim Rollen stehen (z. B. in einem Fenster über der Seite): zurück, das Nächste versuchen
        try {
          s.scrollBy({ top: -bewegt, behavior: "instant" });
        } catch (_e) {
          s.scrollTop -= bewegt;
        }
        continue;
      }
      return true;
    }
    return !tipp;
  }

  // Was oben im Bild ist (nur wenn die Karte oben aus dem Bild ragt)
  obenFinden() {
    const host = this.wurzel.host;
    if (!host?.isConnected || typeof this.wurzel.elementFromPoint !== "function") return null;
    const kopf = PebsPosition.kopf(host);
    const h = host.getBoundingClientRect();
    if (h.top >= kopf || h.bottom <= kopf + 20) return null;
    const x = Math.min(Math.max(h.left + h.width / 2, 1), (window.innerWidth || 1) - 1);
    let el = this.wurzel.elementFromPoint(x, kopf + 12);
    for (; el && el.getRootNode?.() === this.wurzel; el = el.parentElement) {
      const k = this.eintrag(el);
      if (k) return k;
    }
    return null;
  }

  anschliessen() {
    const s = PebsPosition.rollbar(this.wurzel.host);
    if (s === this.box) return;
    const auf = s === document.scrollingElement || s === document.documentElement ? window : s;
    if (this.box) (this.box === document.scrollingElement || this.box === document.documentElement ? window : this.box)
      .removeEventListener("scroll", this.beimRollen);
    this.beimRollen = this.beimRollen || (() => {
      this.gerollt = Date.now();
      if (this.bild) return;
      this.bild = requestAnimationFrame(() => {
        this.bild = 0;
        if (!this.halt) this.oben = this.obenFinden();
      });
    });
    auf.addEventListener("scroll", this.beimRollen, { passive: true });
    this.box = s;
  }

  mindestHalten() {
    const host = this.wurzel.host;
    if (this.min || !host?.style || !this.halt?.hoehe) return;
    this.min = { alt: host.style.minHeight };
    host.style.minHeight = `${Math.round(this.halt.hoehe)}px`;
  }

  mindestEnde() {
    const host = this.wurzel.host;
    if (!this.min) return;
    if (host?.style) host.style.minHeight = this.min.alt;
    this.min = null;
  }

  wecker() {
    clearTimeout(this.uhr);
    const h = this.halt;
    if (!h) return;
    this.uhr = setTimeout(() => {
      if (this.halt === h && Date.now() >= h.ende) this.loslassen();
      else if (this.halt === h) this.wecker();
    }, Math.max(50, h.ende - Date.now() + 20));
  }

  loslassen(freigeben = true) {
    this.halt = null;
    clearTimeout(this.uhr);
    if (freigeben) this.mindestEnde();
  }
}
PebsPosition.gebunden = new WeakMap();
PebsPosition.alle = new Set();
PebsPosition.angemeldet = false;
PebsPosition.FENSTER = 2500; // so lange nach dem Tippen hält der Baustein fest …
PebsPosition.NACHLAUF = 1500; // … und nach jedem Neuzeichnen noch so lange (die Antwort des Diensts kommt später) …
PebsPosition.MAX = 10000; // … höchstens aber so lange

// ------------------------------------------------------------------ Rückmeldung beim Speichern (gleich in allen peBs-Karten)
// Der gedrückte Knopf blinkt „Wird gespeichert …“, danach steht dort „✓ Gespeichert“ oder „✗ Nicht gespeichert“ mit dem
// Grund darunter. Der Zustand hängt am Merkmal des Knopfs (Aktion, Formular, Kennung, Beschriftung) und übersteht so
// das Neuzeichnen der Karte. arbeit() meldet: false = nicht gespeichert, Text = nicht gespeichert mit Grund,
// Fehler werfen = nicht gespeichert mit Fehlertext, null = abgebrochen bzw. Rückfrage (keine Anzeige),
// alles andere = gespeichert.
class PebsSpeichern {
  constructor(wurzel) {
    this.wurzel = wurzel;
    this.stand = null;
    this.geaendert = new Set();
    try {
      const blatt = new CSSStyleSheet();
      blatt.replaceSync(PebsSpeichern.STIL);
      wurzel.adoptedStyleSheets = [...wurzel.adoptedStyleSheets, blatt];
    } catch (e) {
      /* ohne eigenen Stil: nur der Text am Knopf wechselt */
    }
    this.beobachter = typeof MutationObserver === "undefined" ? null : new MutationObserver(() => this.anwenden());
  }

  static merkmal(knopf) {
    const attr = (el) => [...el.attributes]
      .filter((a) => /^(data-|id$|name$|value$|type$)/.test(a.name))
      .map((a) => `${a.name}=${a.value}`).join(",");
    const teile = [`${knopf.tagName}[${attr(knopf)}]`];
    const form = knopf.closest("form");
    if (form) {
      teile.push(`form[${attr(form)}]`);
      form.querySelectorAll('input[type="hidden"]').forEach((i) => teile.push(`${i.name}=${i.value}`));
    }
    for (let el = knopf.parentElement; el; el = el.parentElement) {
      const d = el.dataset || {};
      if (el !== form && (d.id || d.key || d.uid)) {
        teile.push(`${el.tagName}[${d.id || ""},${d.key || ""},${d.uid || ""}]`);
        break;
      }
    }
    teile.push(knopf._pebsSp ? knopf._pebsSp.text : (knopf.textContent || "").trim());
    return teile.join("|");
  }

  // arbeit ausführen und den Stand am Knopf zeigen; texte: {laeuft, ok, fehler} ersetzt die Standardtexte
  async speichern(knopf, arbeit, texte = {}) {
    if (!knopf || !knopf.isConnected) return arbeit();
    const merkmal = PebsSpeichern.merkmal(knopf);
    if (this.stand && this.stand.merkmal === merkmal && this.stand.phase === "laeuft") return undefined; // läuft schon
    this.beenden();
    const s = {
      merkmal, phase: "laeuft", grund: "",
      texte: { laeuft: "Wird gespeichert …", ok: "✓ Gespeichert", fehler: "✗ Nicht gespeichert", ...texte },
    };
    this.stand = s;
    this.anwenden();
    const beginn = Date.now();
    let ergebnis;
    let grund = "";
    try {
      ergebnis = await arbeit();
    } catch (e) {
      ergebnis = false;
      grund = String(e?.message || e || "");
    }
    if (ergebnis === null && !grund) {
      if (this.stand === s) this.beenden();
      return null;
    }
    if (typeof ergebnis === "string") grund = ergebnis;
    const ok = ergebnis !== false && typeof ergebnis !== "string" && !grund;
    const rest = 450 - (Date.now() - beginn); // „Wird gespeichert …“ kurz sichtbar lassen
    if (rest > 0) await new Promise((fertig) => setTimeout(fertig, rest));
    if (this.stand !== s) return ergebnis;
    s.phase = ok ? "ok" : "fehler";
    s.grund = ok ? "" : grund;
    this.anwenden();
    clearTimeout(this.uhr);
    this.uhr = setTimeout(() => {
      if (this.stand === s) this.beenden();
    }, ok ? 2500 : 6000);
    return ergebnis;
  }

  anwenden() {
    const s = this.stand;
    if (!s || !this.wurzel) return;
    this.beobachter?.disconnect();
    try {
      for (const k of this.wurzel.querySelectorAll("button")) {
        const merk = k._pebsSp ? k._pebsSp.merkmal : PebsSpeichern.merkmal(k);
        if (merk === s.merkmal) this.zeigen(k, s);
      }
    } finally {
      this.beobachter?.observe(this.wurzel, { childList: true, subtree: true });
    }
  }

  zeigen(k, s) {
    if (!k._pebsSp) {
      k._pebsSp = { merkmal: s.merkmal, html: k.innerHTML, text: (k.textContent || "").trim(), phase: "" };
      this.geaendert.add(k);
    }
    if (k._pebsSp.phase === s.phase) return;
    k._pebsSp.phase = s.phase;
    k.classList.remove("pebs-sp-laeuft", "pebs-sp-ok", "pebs-sp-fehler");
    k.classList.add(`pebs-sp-${s.phase}`);
    k.textContent = s.texte[s.phase];
    if (s.phase === "laeuft") k.setAttribute("aria-busy", "true");
    else k.removeAttribute("aria-busy");
    // Liegt der Knopf nach dem Neuzeichnen in einem zugeklappten Bereich, steht der Stand an dessen Überschrift
    let zu = null;
    for (let el = k.parentElement; el && el !== this.wurzel; el = el.parentElement) {
      if (el.tagName === "DETAILS" && !el.open) zu = el;
    }
    const ueberschrift = zu && zu.querySelector(":scope > summary");
    k._pebsSpMarke?.remove();
    k._pebsSpMarke = null;
    if (ueberschrift) {
      const m = document.createElement("span");
      m.className = `pebs-sp-marke pebs-sp-${s.phase}`;
      m.textContent = s.texte[s.phase];
      ueberschrift.appendChild(m);
      k._pebsSpMarke = m;
    }
    k._pebsSpGrund?.remove();
    if (s.phase === "fehler" && s.grund) {
      const g = document.createElement("span");
      g.className = "pebs-sp-grund";
      g.setAttribute("role", "alert");
      g.textContent = s.grund;
      if (k.parentElement) k.parentElement.appendChild(g); // unter die Knopfreihe, nicht zwischen die Knöpfe
      else k.insertAdjacentElement("afterend", g);
      k._pebsSpGrund = g;
    }
  }

  beenden() {
    clearTimeout(this.uhr);
    this.stand = null;
    this.beobachter?.disconnect();
    for (const k of this.geaendert) {
      k._pebsSpGrund?.remove();
      k._pebsSpMarke?.remove();
      if (k.isConnected && k._pebsSp) {
        k.innerHTML = k._pebsSp.html;
        k.classList.remove("pebs-sp-laeuft", "pebs-sp-ok", "pebs-sp-fehler");
        k.removeAttribute("aria-busy");
      }
      delete k._pebsSp;
      delete k._pebsSpGrund;
      delete k._pebsSpMarke;
    }
    this.geaendert.clear();
  }
}
PebsSpeichern.STIL = `
  .pebs-sp-laeuft { pointer-events:none; cursor:progress; animation:pebs-sp-blinken .9s ease-in-out infinite; }
  .pebs-sp-ok { background:var(--success-color, #43a047) !important; border-color:var(--success-color, #43a047) !important; color:#fff !important; }
  .pebs-sp-fehler { background:var(--error-color, #db4437) !important; border-color:var(--error-color, #db4437) !important; color:#fff !important; }
  .pebs-sp-marke { display:inline-block; margin-left:8px; padding:1px 8px; border-radius:10px; font-size:.78rem; font-weight:600; vertical-align:middle; }
  .pebs-sp-grund { display:block; flex-basis:100%; margin-top:4px; color:var(--error-color, #db4437); font-size:.8rem; line-height:1.3; }
  @keyframes pebs-sp-blinken { 50% { opacity:.35; } }
  @media (prefers-reduced-motion: reduce) { .pebs-sp-laeuft { animation:none; opacity:.6; } }
`;

// ------------------------------------------------------------------ Animierter Aktualisieren-Knopf (gleich in allen peBs-Karten)
// Knöpfe, die Daten neu holen, tragen data-pebs-ak. Gedrückt dreht sich das ⟳, ein Lichtstreifen läuft über den Knopf und
// dort steht „Wird aktualisiert …“; danach steht kurz „Aktualisiert“ mit ✓ (grün) oder „Nicht aktualisiert“ (rot, Grund
// darunter). Läuft eine Aktualisierung im Hintergrund (Zeitplan, anderes Gerät), setzt die Karte data-pebs-ak="laeuft" –
// dann dreht sich der Knopf ebenso (ohne ✓ am Ende). Der Zustand hängt am Merkmal des Knopfs (Aktion,
// Kennung, Beschriftung) und übersteht das Neuzeichnen der Karte; die Drehung läuft dabei ohne Sprung weiter. Eigene
// Texte: data-pebs-ak-text="Wird eingelesen …|Eingelesen|Nicht eingelesen" am Knopf oder optionen beim Drücken.
// Einbinden: PebsAktualisieren.anbinden(shadowRoot) – auch für Fenster mit eigener Wurzel; mehrfaches Anbinden schadet nicht.
// Drücken: PebsAktualisieren.anbinden(wurzel).aktualisieren(knopf, arbeit, optionen). arbeit() meldet: false = nicht
// aktualisiert, Text = nicht aktualisiert mit Grund, Fehler werfen = nicht aktualisiert mit Fehlertext, null = abgebrochen
// (keine Anzeige), alles andere = aktualisiert. optionen: { laeuft, ok, fehler } ersetzt die Texte; warten (ms, Standard
// 15 s): so lange weiterdrehen, wie die Karte den Knopf danach noch als laufend zeigt.
class PebsAktualisieren {
  static anbinden(wurzel) {
    if (!wurzel) return null;
    let a = PebsAktualisieren.gebunden.get(wurzel);
    if (!a) {
      a = new PebsAktualisieren(wurzel);
      PebsAktualisieren.gebunden.set(wurzel, a);
    }
    return a;
  }

  constructor(wurzel) {
    this.wurzel = wurzel;
    this.staende = new Map(); // Merkmal → { phase, beginn, texte, grund }
    this.extern = new Map(); // Merkmal → Beginn einer Aktualisierung, die die Karte als laufend zeigt
    this.geaendert = new Set();
    try {
      const blatt = new CSSStyleSheet();
      blatt.replaceSync(PebsAktualisieren.STIL);
      wurzel.adoptedStyleSheets = [...wurzel.adoptedStyleSheets, blatt];
    } catch (e) {
      /* ohne eigenen Stil: nur Symbol und Text wechseln */
    }
    this.beobachter = typeof MutationObserver === "undefined" ? null : new MutationObserver(() => this.anwenden());
    this.anwenden();
  }

  static merkmal(knopf) {
    if (knopf._pebsAk) return knopf._pebsAk.merkmal;
    const attr = (el) => [...el.attributes]
      .filter((a) => /^(data-|id$|name$|value$|type$)/.test(a.name) && !a.name.startsWith("data-pebs-"))
      .map((a) => `${a.name}=${a.value}`).join(",");
    const teile = [`${knopf.tagName}[${attr(knopf)}]`];
    for (let el = knopf.parentElement; el; el = el.parentElement) {
      const d = el.dataset || {};
      if (d.id || d.key || d.uid) {
        teile.push(`${el.tagName}[${d.id || ""},${d.key || ""},${d.uid || ""}]`);
        break;
      }
    }
    teile.push((knopf.textContent || "").trim());
    return teile.join("|");
  }

  static texte(knopf, s) {
    const [laeuft, ok, fehler] = String(knopf.getAttribute("data-pebs-ak-text") || "").split("|");
    const eigen = Object.fromEntries(Object.entries({ laeuft, ok, fehler }).filter(([, t]) => t));
    return { ...PebsAktualisieren.TEXTE, ...eigen, ...(s ? s.texte : {}) };
  }

  // Zeigt die Karte den Knopf (nach dem Neuzeichnen) als laufend?
  laeuftExtern(merkmal) {
    if (typeof this.wurzel.querySelectorAll !== "function") return false;
    return [...this.wurzel.querySelectorAll('[data-pebs-ak="laeuft"]')].some((k) => PebsAktualisieren.merkmal(k) === merkmal);
  }

  // arbeit ausführen und den Stand am Knopf zeigen
  async aktualisieren(knopf, arbeit, optionen = {}) {
    if (!knopf || !knopf.isConnected) return arbeit();
    if (!knopf.hasAttribute("data-pebs-ak")) knopf.setAttribute("data-pebs-ak", "");
    const merkmal = PebsAktualisieren.merkmal(knopf);
    const alt = this.staende.get(merkmal);
    if (alt && alt.phase === "laeuft") return undefined; // läuft schon
    clearTimeout(alt?.uhr);
    const { warten = 15000, ...texte } = optionen || {};
    const s = { merkmal, phase: "laeuft", beginn: this.extern.get(merkmal) ?? Date.now(), grund: "", texte };
    this.staende.set(merkmal, s);
    this.anwenden();
    const start = Date.now();
    let ergebnis;
    let grund = "";
    try {
      ergebnis = await arbeit();
    } catch (e) {
      ergebnis = false;
      grund = String(e?.message || e || "");
    }
    if (ergebnis === null && !grund) {
      if (this.staende.get(merkmal) === s) this.loesen(merkmal);
      return null;
    }
    if (typeof ergebnis === "string") grund = ergebnis;
    const ok = ergebnis !== false && typeof ergebnis !== "string" && !grund;
    const rest = 1000 - (Date.now() - start); // mindestens eine Umdrehung – man sieht, dass der Druck ankam
    if (rest > 0) await new Promise((fertig) => setTimeout(fertig, rest));
    // Zeigt die Karte noch „läuft“ (Arbeit im Hintergrund), weiterdrehen, bis sie fertig meldet
    const bis = Date.now() + warten;
    while (ok && this.staende.get(merkmal) === s && Date.now() < bis && this.laeuftExtern(merkmal)) {
      await new Promise((fertig) => setTimeout(fertig, 250));
    }
    if (this.staende.get(merkmal) !== s) return ergebnis;
    this.extern.delete(merkmal); // das ✓ kommt von hier, nicht noch einmal vom Ende im Hintergrund
    s.phase = ok ? "ok" : "fehler";
    s.grund = ok ? "" : grund;
    this.anwenden();
    s.uhr = setTimeout(() => {
      if (this.staende.get(merkmal) === s) this.loesen(merkmal);
    }, ok ? 2200 : 6000);
    return ergebnis;
  }

  loesen(merkmal) {
    clearTimeout(this.staende.get(merkmal)?.uhr);
    this.staende.delete(merkmal);
    this.anwenden();
  }

  anwenden() {
    if (!this.wurzel || typeof this.wurzel.querySelectorAll !== "function") return;
    this.beobachter?.disconnect();
    try {
      const jetzt = Date.now();
      const knoepfe = [...this.wurzel.querySelectorAll("[data-pebs-ak]")];
      const gesehen = new Map(); // Merkmal → läuft laut Karte
      for (const k of knoepfe) {
        const m = PebsAktualisieren.merkmal(k);
        gesehen.set(m, gesehen.get(m) || k.getAttribute("data-pebs-ak") === "laeuft");
      }
      // Lauf im Hintergrund zu Ende (oder Knopf nicht mehr zu sehen): einfach wieder normal – das ✓ gibt es nur nach dem Drücken
      for (const m of this.extern.keys()) {
        if (!gesehen.get(m)) this.extern.delete(m);
      }
      for (const [m, laeuft] of gesehen) {
        if (laeuft && !this.extern.has(m)) this.extern.set(m, this.staende.get(m)?.beginn ?? jetzt);
      }
      for (const k of this.geaendert) {
        if (!k.isConnected) {
          k._pebsAkGrund?.remove();
          this.geaendert.delete(k);
        }
      }
      for (const k of knoepfe) {
        const m = PebsAktualisieren.merkmal(k);
        const s = this.staende.get(m);
        const phase = s ? s.phase : this.extern.has(m) ? "laeuft" : "";
        this.zeigen(k, phase, s, s?.beginn ?? this.extern.get(m) ?? jetzt);
      }
    } finally {
      this.beobachter?.observe(this.wurzel, { childList: true, subtree: true, attributes: true, attributeFilter: ["data-pebs-ak"] });
    }
  }

  zeigen(k, phase, s, beginn) {
    if (!phase) {
      if (k._pebsAk) this.zuruecksetzen(k);
      return;
    }
    const grund = phase === "fehler" && s ? s.grund : "";
    if (!k._pebsAk) {
      k._pebsAk = {
        merkmal: PebsAktualisieren.merkmal(k), html: k.innerHTML, phase: "", grund: "",
        titel: k.getAttribute("title"), aria: k.getAttribute("aria-label"),
      };
      this.geaendert.add(k);
    }
    if (k._pebsAk.phase === phase && k._pebsAk.grund === grund) return;
    if (phase === "laeuft" && k._pebsAk.phase !== "laeuft") {
      k.style.setProperty("--pebs-ak-phase", `-${(Date.now() - beginn) % 1000}ms`); // Drehung ohne Sprung fortsetzen
    }
    k._pebsAk.phase = phase;
    k._pebsAk.grund = grund;
    const texte = PebsAktualisieren.texte(k, s);
    const vorlage = document.createElement("template");
    vorlage.innerHTML = k._pebsAk.html;
    const inhalt = vorlage.content;
    const symbol = { laeuft: "mdi:refresh", ok: "mdi:check", fehler: "mdi:alert-circle-outline" }[phase];
    let ikon = inhalt.querySelector("ha-icon");
    if (!ikon) {
      ikon = document.createElement("ha-icon");
      const anderes = inhalt.querySelector("ha-svg-icon, svg");
      if (anderes) anderes.replaceWith(ikon);
      else inhalt.prepend(ikon);
    }
    ikon.setAttribute("icon", symbol);
    ikon.classList.add("pebs-ak-ikon");
    // Beschriftung: der erste Text außerhalb des Symbols bekommt den neuen Text (Leerzeichen davor und danach bleiben),
    // weitere Texte werden leer
    let beschriftet = false;
    const gang = document.createTreeWalker(inhalt, NodeFilter.SHOW_TEXT);
    for (let t = gang.nextNode(); t; t = gang.nextNode()) {
      if (ikon.contains(t) || !t.nodeValue.trim()) continue;
      const [, vor, , nach] = t.nodeValue.match(/^(\s*)([\s\S]*?)(\s*)$/);
      t.nodeValue = beschriftet ? "" : vor + texte[phase] + nach;
      beschriftet = true;
    }
    k.replaceChildren(inhalt);
    k.classList.remove("pebs-ak-laeuft", "pebs-ak-ok", "pebs-ak-fehler");
    k.classList.add(`pebs-ak-${phase}`);
    k.classList.toggle("pebs-ak-rund", !beschriftet);
    if (phase === "laeuft") k.setAttribute("aria-busy", "true");
    else k.removeAttribute("aria-busy");
    const titel = grund ? `${texte[phase]}: ${grund}` : texte[phase];
    k.setAttribute("title", titel);
    if (!beschriftet) k.setAttribute("aria-label", titel);
    k._pebsAkGrund?.remove();
    k._pebsAkGrund = null;
    if (grund && beschriftet) {
      const g = document.createElement("span");
      g.className = "pebs-ak-grund";
      g.setAttribute("role", "alert");
      g.textContent = grund;
      if (k.parentElement) k.parentElement.appendChild(g); // unter die Knopfreihe, nicht zwischen die Knöpfe
      else k.insertAdjacentElement("afterend", g);
      k._pebsAkGrund = g;
    }
  }

  zuruecksetzen(k) {
    const a = k._pebsAk;
    k._pebsAkGrund?.remove();
    k.innerHTML = a.html;
    k.classList.remove("pebs-ak-laeuft", "pebs-ak-ok", "pebs-ak-fehler", "pebs-ak-rund");
    k.removeAttribute("aria-busy");
    k.style.removeProperty("--pebs-ak-phase");
    if (a.titel === null) k.removeAttribute("title");
    else k.setAttribute("title", a.titel);
    if (a.aria === null) k.removeAttribute("aria-label");
    else k.setAttribute("aria-label", a.aria);
    delete k._pebsAk;
    delete k._pebsAkGrund;
    this.geaendert.delete(k);
  }
}
PebsAktualisieren.gebunden = new WeakMap();
PebsAktualisieren.TEXTE = { laeuft: "Wird aktualisiert …", ok: "Aktualisiert", fehler: "Nicht aktualisiert" };
PebsAktualisieren.STIL = `
  [data-pebs-ak] { transition:transform .12s ease, background-color .25s ease, border-color .25s ease, color .25s ease; }
  [data-pebs-ak]:active { transform:scale(.94); }
  [data-pebs-ak] ha-icon { display:inline-flex; transition:transform .45s ease; }
  @media (hover: hover) {
    [data-pebs-ak]:not(.pebs-ak-laeuft, .pebs-ak-ok, .pebs-ak-fehler, :disabled):hover ha-icon { transform:rotate(180deg); }
  }
  .pebs-ak-laeuft, .pebs-ak-ok, .pebs-ak-fehler { position:relative; overflow:hidden; opacity:1 !important; }
  .pebs-ak-laeuft { pointer-events:none; cursor:progress; }
  .pebs-ak-laeuft .pebs-ak-ikon { animation:pebs-ak-drehen 1s linear infinite; animation-delay:var(--pebs-ak-phase, 0ms); }
  .pebs-ak-laeuft:not(.pebs-ak-rund)::after {
    content:""; position:absolute; inset:0; border-radius:inherit; pointer-events:none;
    background:linear-gradient(105deg, transparent 30%, rgba(255,255,255,.5) 50%, transparent 70%) no-repeat;
    background:linear-gradient(105deg, transparent 30%, color-mix(in srgb, currentColor 40%, transparent) 50%, transparent 70%) no-repeat;
    background-size:250% 100%; animation:pebs-ak-streifen 1.4s ease-in-out infinite;
  }
  .pebs-ak-laeuft.pebs-ak-rund { color:var(--primary-color, #03a9f4) !important; animation:pebs-ak-puls 1.2s ease-out infinite; }
  .pebs-ak-ok { background:var(--success-color, #43a047) !important; border-color:var(--success-color, #43a047) !important; color:#fff !important; }
  .pebs-ak-fehler { background:var(--error-color, #db4437) !important; border-color:var(--error-color, #db4437) !important; color:#fff !important;
    animation:pebs-ak-wackeln .45s ease-in-out; }
  .pebs-ak-ok .pebs-ak-ikon { animation:pebs-ak-hupf .5s cubic-bezier(.3, 1.6, .5, 1) both; }
  .pebs-ak-grund { display:block; flex-basis:100%; margin-top:4px; color:var(--error-color, #db4437); font-size:.8rem; line-height:1.3; }
  @keyframes pebs-ak-drehen { to { transform:rotate(360deg); } }
  @keyframes pebs-ak-streifen { from { background-position:130% 0; } to { background-position:-30% 0; } }
  @keyframes pebs-ak-puls {
    from { box-shadow:0 0 0 0 rgba(3, 169, 244, .45); box-shadow:0 0 0 0 color-mix(in srgb, var(--primary-color, #03a9f4) 45%, transparent); }
    to { box-shadow:0 0 0 10px rgba(3, 169, 244, 0); box-shadow:0 0 0 10px color-mix(in srgb, var(--primary-color, #03a9f4) 0%, transparent); }
  }
  @keyframes pebs-ak-hupf { from { transform:scale(.2) rotate(-120deg); opacity:0; } to { transform:none; opacity:1; } }
  @keyframes pebs-ak-wackeln { 20%, 60% { transform:translateX(-3px); } 40%, 80% { transform:translateX(3px); } }
  @media (prefers-reduced-motion: reduce) {
    .pebs-ak-laeuft .pebs-ak-ikon { animation-duration:2.5s; }
    .pebs-ak-laeuft::after, .pebs-ak-laeuft.pebs-ak-rund, .pebs-ak-ok .pebs-ak-ikon, .pebs-ak-fehler { animation:none; }
  }
`;

// ------------------------------------------------------------------ Zeile „Zuletzt aktualisiert“ (gleich in allen peBs-Karten)
// Steht neben jedem Aktualisieren-Knopf: immer mit Datum und Uhrzeit, z. B. „Zuletzt aktualisiert: 27.12.2026, 17:13 Uhr“.
// zeit: ISO-Text, Millisekunden oder leer (dann „noch nie“). Reiner Text ohne HTML.
const pebsStand = (zeit) => {
  const d = new Date(typeof zeit === "string" ? zeit.trim().replace(/^(\d{4}-\d{2}-\d{2}) (?=\d)/, "$1T") : zeit || NaN);
  if (Number.isNaN(d.getTime())) return "Zuletzt aktualisiert: noch nie";
  const z = (n) => String(n).padStart(2, "0");
  return `Zuletzt aktualisiert: ${z(d.getDate())}.${z(d.getMonth() + 1)}.${d.getFullYear()}, ${z(d.getHours())}:${z(d.getMinutes())} Uhr`;
};
// ------------------------------------------------------------------ Ende „Animierter Aktualisieren-Knopf“

// ------------------------------------------------------------------ Auswahllisten von A bis Z (gleich in allen peBs-Karten)
// Regel des Nutzers (30.12.2026): Auswahllisten sind alphabetisch von A bis Z sortiert – deutsch, Groß/klein egal, Umlaute
// beim Grundbuchstaben, Zahlen nach ihrem Wert. Sortiert werden alle <datalist> (Vorschläge beim Tippen) und jedes
// <select> mit dem Attribut data-pebs-az. Oben bleiben Einträge mit leerem Wert („alle“, „automatisch“, „bitte wählen“),
// unten Einträge zum Neuanlegen (Wert beginnt mit „+“ oder „__“, oder ist „-“). Die Auswahl bleibt erhalten. Kein
// data-pebs-az bekommen Listen mit eigener Reihenfolge: Zeiträume, Jahre, Sortierung, Zustand, Einheiten, Stufen.
// Eine <datalist> mit eigener Reihenfolge bekommt data-pebs-az="aus".
// Einbinden: PebsAz.anbinden(shadowRoot) – auch für Fenster mit eigener Wurzel; mehrfaches Anbinden schadet nicht.
class PebsAz {
  static vergleich(a, b) {
    return String(a ?? "").localeCompare(String(b ?? ""), "de", { sensitivity: "base", numeric: true });
  }

  static ordnen(wurzel) {
    for (const liste of wurzel.querySelectorAll("select[data-pebs-az], datalist")) {
      if (liste.getAttribute("data-pebs-az") === "aus") continue;
      const wahl = liste.tagName === "SELECT";
      const vorher = wahl ? liste.value : null;
      let bewegt = false;
      for (const eltern of [liste, ...liste.querySelectorAll("optgroup")]) {
        const alt = [...eltern.children].filter((o) => o.tagName === "OPTION");
        if (alt.length < 2) continue;
        const neu = alt.map((o, i) => {
          const wert = o.hasAttribute("value") ? o.getAttribute("value") : o.textContent.trim();
          const rang = !wahl ? 1 : wert === "" ? 0 : /^(\+|__)|^-$/.test(wert) ? 2 : 1;
          return { o, i, rang, text: (wahl ? o.textContent : wert || o.textContent).trim() };
        }).sort((a, b) => a.rang - b.rang || (a.rang === 1 ? PebsAz.vergleich(a.text, b.text) : 0) || a.i - b.i).map((x) => x.o);
        if (neu.every((o, i) => o === alt[i])) continue;
        const platz = alt.map((o) => { const p = document.createComment(""); eltern.replaceChild(p, o); return p; });
        platz.forEach((p, i) => eltern.replaceChild(neu[i], p));
        bewegt = true;
      }
      if (bewegt && wahl && liste.value !== vorher) liste.value = vorher;
    }
  }

  static anbinden(wurzel) {
    if (!wurzel || PebsAz.gebunden.has(wurzel) || typeof MutationObserver === "undefined") return;
    PebsAz.gebunden.add(wurzel);
    const beobachter = new MutationObserver(() => lauf());
    const lauf = () => {
      beobachter.disconnect(); // das eigene Umsortieren nicht wieder beobachten
      try { PebsAz.ordnen(wurzel); } catch (_e) { /* eine Liste, die sich nicht sortieren lässt, bleibt, wie sie ist */ }
      beobachter.observe(wurzel, { childList: true, subtree: true });
    };
    lauf();
  }
}
PebsAz.gebunden = new WeakSet();
// ------------------------------------------------------------------ Ende „Auswahllisten von A bis Z“

// ------------------------------------------------------------------ ✕ zum Leeren (gleich in allen peBs-Karten)
// Jedes Eingabe- und Suchfeld (Text, Zahl, Suche, E-Mail, Telefon, Passwort, mehrzeilig) zeigt rechts ein ✕, sobald etwas
// drinsteht: in Suchfeldern immer, in den anderen Feldern, solange man darin schreibt (am Rechner auch beim Darüberfahren).
// Ein Tipp aufs ✕ leert das Feld und meldet das der Karte wie getippt: „input“ sofort, „change“ beim Verlassen des Felds –
// oder sofort, wenn das Feld nicht ausgewählt war. Ein Suchfeld, das nicht ausgewählt war, wird dabei nicht ausgewählt
// (am Handy geht keine Tastatur auf). Strg+Z direkt danach holt den Text zurück. Am Aufbau der Karte ändert sich nichts:
// Das ✕ ist ein Hintergrundbild im Feld, ein Tipp in seinen Bereich wird abgefangen. Ohne ✕ bleiben Datum und Uhrzeit,
// schreibgeschützte Felder und Felder mit data-pebs-x="aus" (z. B. mit eigenem Knopf zum Leeren).
// Einbinden: PebsLeeren.anbinden(shadowRoot) – auch für Fenster mit eigener Wurzel; mehrfaches Anbinden schadet nicht.
class PebsLeeren {
  static anbinden(wurzel) {
    if (!wurzel) return null;
    let l = PebsLeeren.gebunden.get(wurzel);
    if (!l) {
      l = new PebsLeeren(wurzel);
      PebsLeeren.gebunden.set(wurzel, l);
    }
    return l;
  }

  constructor(wurzel) {
    this.wurzel = wurzel;
    this.treffer = null;
    this.ueber = null;
    try {
      const blatt = new CSSStyleSheet();
      blatt.replaceSync(PebsLeeren.stil());
      wurzel.adoptedStyleSheets = [...(wurzel.adoptedStyleSheets || []), blatt];
    } catch (e) {
      return; // ältere Browser oder Tests ohne echtes DOM: ohne ✕
    }
    if (typeof wurzel.addEventListener !== "function") return;
    this.markieren(wurzel);
    if (typeof MutationObserver !== "undefined") {
      new MutationObserver((liste) => {
        for (const m of liste) for (const n of m.addedNodes) if (n.nodeType === 1) this.markieren(n);
      }).observe(wurzel, { childList: true, subtree: true });
    }
    const an = (art, f) => wurzel.addEventListener(art, f, true);
    an("pointerdown", (e) => this.runter(e));
    an("mousedown", (e) => {
      // Ohne frisches pointerdown hier prüfen: Am Handy schluckt der Griff zum Vergrößern niedriger Textfelder (unten rechts,
      // für Finger größer) die Berührung, nur mousedown und click kommen an (seit 28.12.2026).
      const t = this.treffer;
      if (!t || t.el !== e.target || Date.now() - t.zeit > 2500) this.runter(e);
      if (this.treffer && this.treffer.el === e.target) e.preventDefault(); // Fokus und Einfügemarke bleiben, wo sie sind
    });
    an("click", (e) => this.klick(e));
    an("pointerover", (e) => {
      if (e.pointerType === "mouse") this.breite(e.target);
    });
    an("pointermove", (e) => this.zeiger(e));
    an("pointerout", (e) => {
      if (e.target === this.ueber) this.zeiger(null);
    });
    an("focusin", (e) => this.breite(e.target));
    an("focusout", (e) => this.verlassen(e.target));
    an("input", (e) => {
      if (e.isTrusted && e.target) delete e.target._pebsLeerAlt; // danach selbst getippt: Strg+Z wie gewohnt
      if (e.target && e.target.localName === "textarea") this.breite(e.target); // Rollbalken kann dazukommen
    });
    an("change", (e) => {
      if (e.target) delete e.target._pebsLeerOffen;
    });
    an("keydown", (e) => this.taste(e));
  }

  static feld(el) {
    if (!el || el.nodeType !== 1) return false;
    if (el.localName === "textarea") return true;
    return el.localName === "input" && PebsLeeren.TYPEN.includes(el.type);
  }

  static suche(el) {
    if (el.type === "search" || el.getAttribute("role") === "searchbox") return true;
    const d = el.dataset ? Object.values(el.dataset) : [];
    const text = [el.name, el.getAttribute("class"), el.getAttribute("aria-label"), el.getAttribute("placeholder"), ...d].join(" ");
    return /such|search|filter/i.test(text);
  }

  // Felder kennzeichnen; ohne Platzhalter bekommen sie einen leeren, damit :placeholder-shown „leer“ anzeigt
  markieren(knoten) {
    const liste = PebsLeeren.feld(knoten) ? [knoten] : knoten.querySelectorAll ? knoten.querySelectorAll("input, textarea") : [];
    for (const el of liste) {
      if (!PebsLeeren.feld(el) || el.hasAttribute("data-pebs-x")) continue;
      const suche = PebsLeeren.suche(el);
      el.setAttribute("data-pebs-x", suche ? "suche" : "");
      if (!(el.getAttribute("placeholder") || "").trim()) el.setAttribute("placeholder", " ");
      if (suche && el.isConnected) this.breite(el);
    }
  }

  aktiv(el) {
    const a = el && el.getAttribute("data-pebs-x");
    return a !== null && a !== undefined && a !== "aus";
  }

  // Schmale Felder bekommen ein kleineres ✕; in mehrzeiligen Feldern rückt es links neben den Rollbalken
  breite(el) {
    if (!PebsLeeren.feld(el) || !this.aktiv(el)) return;
    if (el.localName === "textarea") {
      const st = getComputedStyle(el);
      const rb = el.offsetWidth - el.clientWidth - (parseFloat(st.borderLeftWidth) || 0) - (parseFloat(st.borderRightWidth) || 0);
      const neu = rb > 0 ? `${rb}px` : "";
      if (el.style.getPropertyValue("--pebs-x-rb") !== neu) {
        if (neu) el.style.setProperty("--pebs-x-rb", neu);
        else el.style.removeProperty("--pebs-x-rb");
      }
      return;
    }
    const w = el.offsetWidth;
    if (w) el.toggleAttribute("data-pebs-x-eng", w < 110);
  }

  leer(el) {
    try {
      return el.matches(":placeholder-shown");
    } catch (e) {
      return !el.value;
    }
  }

  // Ist das ✕ gerade zu sehen?
  sichtbar(el, e) {
    if (!this.aktiv(el) || el.readOnly || el.disabled || this.leer(el)) return false;
    if (el.getAttribute("data-pebs-x") === "suche" || this.wurzel.activeElement === el) return true;
    if (!e || e.pointerType !== "mouse") return false;
    try {
      return matchMedia("(any-hover: hover)").matches;
    } catch (x) {
      return true;
    }
  }

  // Liegt der Zeiger auf dem ✕? Rechts im Feld, bei mehrzeiligen Feldern oben rechts
  imX(el, e) {
    const r = el.getBoundingClientRect();
    if (!r.width) return false;
    const st = getComputedStyle(el);
    const rechts = el.localName === "textarea" // mehrzeilig: links vom Rollbalken
      ? r.left + (parseFloat(st.borderLeftWidth) || 0) + el.clientWidth
      : r.right - (parseFloat(st.borderRightWidth) || 0);
    const breite = el.hasAttribute("data-pebs-x-eng") ? 26 : 34;
    if (e.clientX < rechts - breite || e.clientX > rechts + 1) return false;
    if (el.localName === "textarea") return e.clientY <= r.top + (parseFloat(st.borderTopWidth) || 0) + 34;
    return true;
  }

  runter(e) {
    this.treffer = null;
    const el = e.target;
    if (e.button || !PebsLeeren.feld(el) || !this.sichtbar(el, e) || !this.imX(el, e)) return;
    this.treffer = { el, fokus: this.wurzel.activeElement === el, zeit: Date.now() };
  }

  klick(e) {
    const t = this.treffer;
    this.treffer = null;
    if (!t || t.el !== e.target || e.button || Date.now() - t.zeit > 2500 || !this.imX(t.el, e)) return;
    e.preventDefault();
    e.stopImmediatePropagation();
    this.leeren(t.el, t.fokus);
  }

  leeren(el, fokus) {
    el._pebsLeerAlt = el.value;
    el.value = "";
    this.melden(el, fokus);
    if (fokus && !el.isConnected) this.wiederfinden(el); // die Karte hat das Feld neu gezeichnet: dort weiterschreiben
  }

  // input sofort; change beim Verlassen des Felds wie beim Tippen – oder sofort, wenn es nicht ausgewählt ist
  melden(el, fokus) {
    let ereignis;
    try {
      ereignis = new InputEvent("input", { bubbles: true, composed: true, inputType: "deleteContentBackward" });
    } catch (x) {
      ereignis = new Event("input", { bubbles: true, composed: true });
    }
    el.dispatchEvent(ereignis);
    if (fokus && el.isConnected && this.wurzel.activeElement === el) el._pebsLeerOffen = true;
    else el.dispatchEvent(new Event("change", { bubbles: true }));
  }

  verlassen(el) {
    if (!el || !el._pebsLeerOffen) return;
    delete el._pebsLeerOffen;
    el.dispatchEvent(new Event("change", { bubbles: true }));
  }

  wiederfinden(alt) {
    const merkmal = (el) => [el.localName, el.type, el.name, el.getAttribute("class"),
      ...[...el.attributes].filter((a) => a.name.startsWith("data-") && !a.name.startsWith("data-pebs-x")).map((a) => `${a.name}=${a.value}`)].join("|");
    const m = merkmal(alt);
    const gleich = [...this.wurzel.querySelectorAll("input, textarea")].filter((el) => merkmal(el) === m);
    if (gleich.length === 1) {
      try {
        gleich[0].focus({ preventScroll: true });
      } catch (x) {
        /* nichts */
      }
    }
  }

  // Strg+Z gleich nach dem Leeren holt den Text zurück
  taste(e) {
    const el = e.target;
    if (!el || el._pebsLeerAlt === undefined || el.value !== "") return;
    if (!(e.ctrlKey || e.metaKey) || e.shiftKey || e.altKey || String(e.key).toLowerCase() !== "z") return;
    e.preventDefault();
    const alt = el._pebsLeerAlt;
    delete el._pebsLeerAlt;
    el.value = alt;
    const offen = el._pebsLeerOffen;
    delete el._pebsLeerOffen;
    el.dispatchEvent(new Event("input", { bubbles: true, composed: true }));
    if (!offen) el.dispatchEvent(new Event("change", { bubbles: true })); // war das Leeren schon gemeldet, auch das Zurückholen
  }

  // Maus über dem ✕: Hand als Zeiger, ✕ dunkler
  zeiger(e) {
    const el = e && e.pointerType === "mouse" && PebsLeeren.feld(e.target) && this.sichtbar(e.target, e) && this.imX(e.target, e)
      ? e.target : null;
    if (el === this.ueber) return;
    if (this.ueber) this.ueber.removeAttribute("data-pebs-x-ueber");
    this.ueber = el;
    if (el) el.setAttribute("data-pebs-x-ueber", "");
  }

  static stil() {
    const bild = (deckung) => `url("data:image/svg+xml,${encodeURIComponent(
      `<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'><circle cx='12' cy='12' r='10' fill='#7a7a7a' fill-opacity='${deckung}'/>`
      + "<path d='M8.2 8.2l7.6 7.6M15.8 8.2l-7.6 7.6' stroke='#fff' stroke-width='2.2' stroke-linecap='round'/></svg>")}")`;
    const v = '[data-pebs-x]:not([data-pebs-x="aus"]):not(:placeholder-shown):read-write';
    const zu = (z) => [`${v}:is(:focus, [data-pebs-x="suche"])${z}`];
    const ueber = (z) => [`${v}:hover${z}`];
    const regel = (sel, inhalt) => `${sel.join(", ")} { ${inhalt} }`;
    const an = `padding-right:30px !important; background-image:${bild(0.6)} !important; background-repeat:no-repeat !important;
      background-size:18px 18px !important; background-position:right 7px center !important; background-origin:padding-box !important;`;
    const eng = "padding-right:24px !important; background-size:15px 15px !important; background-position:right 5px center !important;";
    const oben = "background-position:right calc(7px + var(--pebs-x-rb, 0px)) top 7px !important;";
    const ohneDreher = "-webkit-appearance:none; appearance:none; margin:0;";
    return `
      ${regel(zu(""), an)}
      ${regel(zu("[data-pebs-x-eng]"), eng)}
      ${regel(zu("").map((s) => `textarea${s}`), oben)}
      ${regel(zu("[data-pebs-x-eng]").map((s) => `input[type="number"]${s}::-webkit-inner-spin-button`), ohneDreher)}
      @media (any-hover: hover) {
        ${regel(ueber(""), an)}
        ${regel(ueber("[data-pebs-x-eng]"), eng)}
        ${regel(ueber("").map((s) => `textarea${s}`), oben)}
        ${regel(ueber("[data-pebs-x-eng]").map((s) => `input[type="number"]${s}::-webkit-inner-spin-button`), ohneDreher)}
        ${v}[data-pebs-x-ueber] { cursor:pointer !important; background-image:${bild(0.9)} !important; }
      }
      textarea[data-pebs-x]:not([data-pebs-x="aus"]):read-write { padding-right:30px !important; }
      input[type="search"][data-pebs-x]:not([data-pebs-x="aus"])::-webkit-search-cancel-button { -webkit-appearance:none; appearance:none; display:none; }
    `;
  }
}
PebsLeeren.TYPEN = ["text", "search", "number", "email", "url", "tel", "password"];
PebsLeeren.gebunden = new WeakMap();
// ------------------------------------------------------------------ Ende „✕ zum Leeren“

// ------------------------------------------------------------------ Markieren und kopieren (gleich in allen peBs-Karten)
// Home Assistant sperrt im Dashboard das Markieren (hui-root: user-select:none). Der Baustein macht Texte und Zahlen der
// Karte wieder markierbar (am Handy lange drücken, am Rechner ziehen oder doppelklicken); Knöpfe, Reiter und Schalter
// bleiben ausgenommen. Solange etwas markiert oder ein Zettel offen ist, hält halten() das Neuzeichnen an und holt es
// danach nach. Der Klick am Ende einer Markierung löst nichts aus. In Diagrammen öffnet ein Tipp auf einen Teil mit
// data-tip (HTML) oder SVG-<title> einen Zettel mit den Werten: Er bleibt stehen, bis woanders getippt wird, lässt sich
// markieren und kopiert mit „Kopieren“ alles. zeigen(html|{text}, ereignis, element[, behaelter]) öffnet ihn auch für eigene Tooltips.
// Optionen: nurIn = nur diese Teile markierbar, tips = eigene Tooltips der Karte (bei offenem Zettel ausgeblendet),
// aktionen = weitere Teile, die selbst etwas tun (dort kein Zettel), titel = auch der Hinweistext (title) von HTML-Teilen.
class PebsMarkieren {
  constructor(wurzel, optionen = {}) {
    this.wurzel = wurzel;
    this.opt = optionen;
    this.wartet = new Map(); // aufgeschobenes Neuzeichnen, je Aufruf nur das letzte
    this.zettelEl = null;
    this.tippsBlatt = null;
    try {
      const blatt = new CSSStyleSheet();
      blatt.replaceSync(PebsMarkieren.stil(optionen));
      const neu = [blatt];
      if (optionen.tips) {
        this.tippsBlatt = new CSSStyleSheet();
        this.tippsBlatt.replaceSync(`${optionen.tips} { visibility:hidden !important; }`);
        this.tippsBlatt.disabled = true;
        neu.push(this.tippsBlatt);
      }
      wurzel.adoptedStyleSheets = [...(wurzel.adoptedStyleSheets || []), ...neu];
    } catch (e) {
      /* ältere Browser: ohne eigenen Stil */
    }
    if (!wurzel || typeof wurzel.addEventListener !== "function") return; // ohne echtes DOM (Tests)
    wurzel.addEventListener("pointerdown", (e) => this._runter(e), true);
    wurzel.addEventListener("click", (e) => this._klickVorher(e), true);
    wurzel.addEventListener("click", (e) => this._klickNachher(e));
    PebsMarkieren.global();
  }

  static stil(o) {
    return `${o.nurIn || ":host"} { -webkit-user-select:text; user-select:text; -webkit-touch-callout:default; }
    ${PebsMarkieren.NICHT_MARKIERBAR} { -webkit-user-select:none; user-select:none; }
    input, textarea, [contenteditable]:not([contenteditable="false"]) { -webkit-user-select:text; user-select:text; }
    .pebs-mk-zettel { position:absolute; z-index:30; box-sizing:border-box; min-width:130px; max-width:min(300px, calc(100% - 8px));
      padding:8px 10px 6px; border-radius:10px; border:1px solid var(--divider-color, #ddd); text-align:left; white-space:normal;
      background:var(--card-background-color, var(--ha-card-background, #fff)); color:var(--primary-text-color, #212121);
      box-shadow:0 4px 14px rgba(0,0,0,.22); font-size:.82rem; line-height:1.4; font-weight:normal; letter-spacing:normal;
      -webkit-user-select:text; user-select:text; pointer-events:auto; cursor:auto; }
    .pebs-mk-inhalt { overflow-wrap:anywhere; }
    .pebs-mk-inhalt.pebs-mk-text { white-space:pre-line; }
    .pebs-mk-leiste { display:flex; justify-content:flex-end; gap:6px; margin-top:6px; }
    .pebs-mk-zettel button { all:unset; display:inline-flex; align-items:center; box-sizing:border-box; padding:3px 10px; min-height:26px;
      border-radius:13px; border:1px solid var(--divider-color, #ddd); font:inherit; font-size:.78rem; line-height:1.2;
      color:var(--primary-color, #03a9f4); background:transparent; cursor:pointer; -webkit-user-select:none; user-select:none; }
    .pebs-mk-zettel button:focus-visible { outline:2px solid var(--primary-color, #03a9f4); outline-offset:1px; }
    .pebs-mk-zettel button.pebs-mk-zu { color:var(--secondary-text-color, #727272); }`;
  }

  // Markierter Text in dieser Karte?
  markiert() {
    let s = null;
    try {
      s = this.wurzel.getSelection ? this.wurzel.getSelection() : document.getSelection();
    } catch (e) {
      s = null;
    }
    if (!s || s.isCollapsed || !s.rangeCount || !String(s).trim()) return false;
    const drin = (n) => !!n && (n === this.wurzel.host || this.wurzel.contains(n));
    if (drin(s.anchorNode) || drin(s.focusNode)) return true;
    try {
      const r = s.getComposedRanges ? s.getComposedRanges({ shadowRoots: [this.wurzel] })[0] : null;
      return !!r && (drin(r.startContainer) || drin(r.endContainer));
    } catch (e) {
      return false;
    }
  }

  belegt() {
    if (this.zettelEl && !this.zettelEl.isConnected) this.zettelZu(false);
    return !!this.zettelEl || this.markiert();
  }

  // Am Anfang des Neuzeichnens: if (this._mk.halten(() => this._render())) return; – später kommt jeder Aufruf einmal dran
  halten(weiter) {
    if (!this.belegt()) return false;
    const k = String(weiter);
    this.wartet.delete(k);
    this.wartet.set(k, weiter);
    PebsMarkieren.wartende.add(this);
    return true;
  }

  nachholen() {
    if (PebsMarkieren.unten || this.belegt()) return;
    PebsMarkieren.wartende.delete(this);
    const alle = [...this.wartet.values()];
    this.wartet.clear();
    alle.forEach((f) => {
      try {
        f();
      } catch (e) {
        console.error(e);
      }
    });
  }

  // Knopf antippen beendet die Markierung, damit er wirkt; in Text tippen erledigt der Browser selbst
  _runter(e) {
    if (e.button || !this.markiert()) return;
    let weg = !!this.opt.nurIn;
    for (const el of e.composedPath()) {
      if (el === this.wurzel) break;
      if (!el || el.nodeType !== 1) continue;
      if (el.matches(PebsMarkieren.STEUERUNG)) {
        weg = true;
        break;
      }
      const st = getComputedStyle(el);
      const us = st.userSelect || st.webkitUserSelect;
      if (us && us !== "auto") {
        weg = us === "none";
        break;
      }
    }
    if (weg) {
      try {
        document.getSelection().removeAllRanges();
      } catch (e2) {
        /* nichts */
      }
    }
  }

  // Ende einer Markierung (ziehen, doppelt oder dreifach klicken): nicht auf- und zuklappen oder auswählen
  _klickVorher(e) {
    if (e.button || !this.markiert()) return;
    let zusammenfassung = false;
    for (const el of e.composedPath()) {
      if (el === this.wurzel) break;
      if (!el || el.nodeType !== 1) continue;
      if (el.matches(PebsMarkieren.STEUERUNG)) return;
      if (el.localName === "summary") zusammenfassung = true;
    }
    e.stopImmediatePropagation();
    e.stopPropagation();
    if (zusammenfassung) e.preventDefault();
  }

  _klickNachher(e) {
    if (e.button || this.markiert()) return;
    let quelle = null;
    for (const el of e.composedPath()) {
      if (el === this.wurzel) break;
      if (!el || el.nodeType !== 1) continue;
      if (el.classList.contains("pebs-mk-zettel") || el.matches(PebsMarkieren.AKTION)) return;
      if (this.opt.aktionen && el.matches(this.opt.aktionen)) return;
      if (!quelle) quelle = PebsMarkieren.quelle(el, this.opt.titel);
    }
    if (!quelle) return;
    // erst nach den Klick-Handlern der Karte: zeichnet sie dabei neu, war es eine Aktion – dann kein Zettel
    const pfad = e.composedPath();
    const ort = { clientX: e.clientX, clientY: e.clientY, composedPath: () => pfad };
    setTimeout(() => {
      if (quelle.el.isConnected && !this.markiert()) {
        this.zeigen(quelle.html != null ? quelle.html : { text: quelle.text }, ort, quelle.el);
      }
    }, 0);
  }

  static quelle(el, mitTitel) {
    const tip = el.getAttribute("data-tip");
    if (tip && tip.trim()) return { el, html: tip };
    if (typeof SVGElement !== "undefined" && el instanceof SVGElement) {
      const t = [...el.children].find((k) => k.localName === "title");
      const text = t ? t.textContent.trim() : "";
      if (text) return { el, text };
    }
    const titel = mitTitel ? (el.getAttribute("title") || "").trim() : "";
    return titel ? { el, text: titel } : null;
  }

  // Zettel mit den Werten (html: Text mit HTML der Karte, sonst { text }); behaelter: wohin (auch die Wurzel selbst)
  zeigen(inhaltWert, ereignis, el, behaelter) {
    this.zettelZu(false);
    const pfad = ereignis && ereignis.composedPath ? ereignis.composedPath() : [];
    // Kind ohne eigenes Schatten-DOM (dort würde der Zettel nicht gezeigt), sonst die Wurzel selbst
    const ohne = (x) => x && x.nodeType === 1 && !x.shadowRoot && !/^(style|link|script|template)$/.test(x.localName);
    behaelter = behaelter
      || pfad.find((x) => x && x.localName === "ha-card" && this.wurzel.contains(x))
      || (el && el.closest && el.closest("ha-card"))
      || this.wurzel.querySelector("ha-card")
      || [...this.wurzel.children].find(ohne)
      || this.wurzel;
    const mass = behaelter.host || behaelter; // an der Wurzel selbst: an der Karte messen
    const z = document.createElement("div");
    z.className = "pebs-mk-zettel";
    z.setAttribute("role", "dialog");
    z.setAttribute("aria-label", "Werte");
    z.innerHTML = '<div class="pebs-mk-inhalt"></div><div class="pebs-mk-leiste">'
      + '<button type="button" class="pebs-mk-kopieren">Kopieren</button>'
      + '<button type="button" class="pebs-mk-zu" title="Schließen" aria-label="Schließen">✕</button></div>';
    const inhalt = z.firstElementChild;
    if (typeof inhaltWert === "string") inhalt.innerHTML = inhaltWert;
    else {
      inhalt.textContent = (inhaltWert && inhaltWert.text) || "";
      inhalt.classList.add("pebs-mk-text");
    }
    z.querySelector(".pebs-mk-kopieren").addEventListener("click", async (ev) => {
      ev.stopPropagation();
      const k = ev.currentTarget;
      const ok = await PebsMarkieren.kopieren(inhalt.innerText.trim());
      k.textContent = ok ? "✓ Kopiert" : "✗ Nicht kopiert";
      clearTimeout(k._uhr);
      k._uhr = setTimeout(() => { k.textContent = "Kopieren"; }, 1800);
    });
    z.querySelector(".pebs-mk-zu").addEventListener("click", (ev) => {
      ev.stopPropagation();
      this.zettelZu();
    });
    if (getComputedStyle(mass).position === "static") mass.style.position = "relative";
    behaelter.appendChild(z);
    this.zettelEl = z;
    PebsMarkieren.offen.add(this);
    if (this.tippsBlatt) this.tippsBlatt.disabled = false;
    this._legen(z, mass, ereignis, el);
  }

  _legen(z, b, e, el) {
    const er = el && el.getBoundingClientRect ? el.getBoundingClientRect() : b.getBoundingClientRect();
    const x = e && e.clientX ? e.clientX : er.left + er.width / 2;
    const y = e && e.clientY ? e.clientY : er.top + er.height / 2;
    const br = b.getBoundingClientRect();
    const ox = br.left + b.clientLeft;
    const oy = br.top + b.clientTop;
    const zb = z.offsetWidth;
    const zh = z.offsetHeight;
    const bb = b.clientWidth;
    const bh = b.clientHeight;
    const links = Math.max(4, Math.min(x - ox - zb / 2, bb - zb - 4));
    let oben = y - oy + 16;
    if (oben + zh > bh - 4 && y - oy - zh - 16 >= 4) oben = y - oy - zh - 16;
    const st = getComputedStyle(b);
    const schneidet = st.overflowX !== "visible" || st.overflowY !== "visible";
    if (schneidet && (oben + zh > bh - 2 || oben < 2 || zb > bb - 8)) {
      // Karte zu klein und schneidet ab: über allem am Bildschirm festmachen
      z.style.position = "fixed";
      const fl = Math.max(4, Math.min(x - zb / 2, window.innerWidth - zb - 4));
      const fo = y + 16 + zh > window.innerHeight - 4 ? Math.max(4, y - zh - 16) : y + 16;
      z.style.left = `${fl}px`;
      z.style.top = `${fo}px`;
      const ist = z.getBoundingClientRect(); // ein Vorfahr mit transform verschiebt „fixed“ – ausgleichen
      z.style.left = `${2 * fl - ist.left}px`;
      z.style.top = `${2 * fo - ist.top}px`;
      return;
    }
    z.style.left = `${links}px`;
    z.style.top = `${oben}px`;
  }

  zettelZu(nachholen = true) {
    if (this.zettelEl) this.zettelEl.remove();
    this.zettelEl = null;
    PebsMarkieren.offen.delete(this);
    if (this.tippsBlatt) this.tippsBlatt.disabled = true;
    if (nachholen) PebsMarkieren.spaeter();
  }

  static async kopieren(text) {
    try {
      if (navigator.clipboard && window.isSecureContext) {
        await navigator.clipboard.writeText(text);
        return true;
      }
    } catch (e) {
      /* weiter mit dem alten Weg */
    }
    const feld = document.createElement("textarea");
    feld.value = text;
    feld.setAttribute("readonly", "");
    feld.style.cssText = "position:fixed;top:0;left:0;width:1px;height:1px;opacity:0;";
    document.body.appendChild(feld);
    feld.select();
    let ok = false;
    try {
      ok = document.execCommand("copy");
    } catch (e) {
      ok = false;
    }
    feld.remove();
    return ok;
  }

  static spaeter(ms = 150) {
    clearTimeout(PebsMarkieren.uhr);
    PebsMarkieren.uhr = setTimeout(() => [...PebsMarkieren.wartende].forEach((m) => m.nachholen()), ms);
  }

  static global() {
    if (PebsMarkieren.bereit || typeof document === "undefined" || typeof document.addEventListener !== "function") return;
    PebsMarkieren.bereit = true;
    document.addEventListener("selectionchange", () => PebsMarkieren.spaeter());
    window.addEventListener("pointerdown", (e) => {
      PebsMarkieren.unten = true;
      const pfad = e.composedPath();
      [...PebsMarkieren.offen].forEach((m) => {
        if (!pfad.includes(m.zettelEl)) m.zettelZu();
      });
      // Tipp außerhalb einer wartenden Karte beendet deren Markierung – wo nichts markierbar ist, hebt der Browser
      // sie sonst nicht auf und die Karte bliebe angehalten
      if (!e.button) {
        [...PebsMarkieren.wartende].forEach((m) => {
          if (!pfad.includes(m.wurzel.host) && m.markiert()) {
            try {
              document.getSelection().removeAllRanges();
            } catch (e2) {
              /* nichts */
            }
          }
        });
      }
    }, true);
    const hoch = () => {
      PebsMarkieren.unten = false;
      PebsMarkieren.spaeter(300);
    };
    window.addEventListener("pointerup", hoch, true);
    window.addEventListener("pointercancel", hoch, true);
    window.addEventListener("keydown", (e) => {
      if (e.key === "Escape") [...PebsMarkieren.offen].forEach((m) => m.zettelZu());
    }, true);
  }
}
PebsMarkieren.wartende = new Set();
PebsMarkieren.offen = new Set();
PebsMarkieren.unten = false;
PebsMarkieren.LEER = { halten: () => false, zeigen() {}, zettelZu() {}, markiert: () => false };
PebsMarkieren.STEUERUNG = "button, a[href], input, select, textarea, label, option, [role=tab], [role=link], [role=menuitem], "
  + "[role=option], [role=checkbox], [role=switch], [role=slider], [contenteditable]:not([contenteditable=false]), ha-icon-button, "
  + "ha-button, mwc-button, ha-switch, ha-checkbox, ha-radio, ha-select, ha-textfield, ha-slider, ha-formfield";
PebsMarkieren.AKTION = `${PebsMarkieren.STEUERUNG}, summary, [role=button], [data-aktion], [data-action], [data-a], [data-tab], [data-pick], [onclick]`;
PebsMarkieren.NICHT_MARKIERBAR = "button, label, select, option, [role=tab], [role=switch], [role=checkbox], [draggable=true], "
  + "ha-icon, ha-svg-icon, ha-state-icon, ha-icon-button, ha-button, mwc-button, ha-switch, ha-checkbox, ha-radio, ha-slider, ha-select";
// ------------------------------------------------------------------ Ende „Markieren und kopieren“

// ------------------------------------------------------------------ Weitergeben (gleich in allen peBs-Karten)
// Unter jeder Einschätzung und jedem Eintrag – Befunden, Hinweisen, Empfehlungen, Fristen, Buchungen, Antworten von
// Claude … – stehen vier Knöpfe: „Kopieren“ legt Titel und Text in die Zwischenablage (auch ohne HTTPS). „Teilen“ schickt
// sie an eine App: in der Android-App von Home Assistant über die Android-Auswahl „Teilen mit …“ (ein intent:-Link, den
// die App an Android weiterreicht), im Browser mit HTTPS über die Teilen-Funktion des Systems, sonst wird kopiert.
// „Als Aufgabe“ öffnet das Formular „Neue Aufgabe“ von peBs Familienaufgaben vorausgefüllt über der Seite (ohne
// Familienaufgaben fehlt der Knopf). „Claude fragen“ schickt eine Frage samt Text des Eintrags an den peBs Assistenten
// (Dienst frage); dieselbe Claude-Aufgabe, die dort die Dokumente auswertet, beantwortet sie. Frage, Stand und Antwort
// stehen danach unter dem Eintrag (Websocket pebs_assistent/fragen) – die Antwort wieder mit Kopieren, Teilen, Als
// Aufgabe. Unter der letzten Antwort steht „Antworten“: Das Feld öffnet sich genau dort, die Antwort geht mit
// antwort_auf als weitere Frage zum selben Eintrag (Assistent ab 1.68.0). Mit erledigen = { domain, ziel, was } – nur
// bei Einträgen, die sich abhaken lassen, z. B. offenen Hinweisen – darf Claude den Eintrag abhaken, wenn die Frage
// sagt, dass er erledigt ist: Der Assistent ruft dann <domain>.eintrag_erledigt auf (ziel, auftrag, grund, antwort →
// ok, text, ziele); das Ergebnis steht unter der Antwort, mit „Rückgängig“ (Dienst auftrag, aktion erledigt_zurueck).
// Angelegte Aufgaben merkt sich peBs Familienaufgaben (ab 1.13.0, Feld „verweis“ = Schlüssel des Eintrags,
// Dienst verweise): Unter dem Eintrag steht dann auf jedem Gerät „Als Aufgabe angelegt: …“ mit Link, erledigte mit
// „erledigt“, gelöschte nicht mehr (bei älteren Fassungen nur auf dem Gerät, das sie angelegt hat).
// Karte: PebsWeitergeben.knoepfe(this, { id, titel, text, quelle, tags, aufgabe, notiz, kopieren, betreff, frist,
// geplant, fragen, dom }[, { klasse, kompakt }]) gibt die Leiste als HTML zurück – id = fester Schlüssel des Eintrags
// (sonst der Titel), quelle = Name der Integration, aufgabe = Titel der Aufgabe (sonst titel), notiz = Notiz der Aufgabe
// (sonst Titel, Text und Herkunft), kopieren = nur dieser Text beim Kopieren, frist bzw. geplant = Frist bzw. Termin der
// Aufgabe (JJJJ-MM-TT; vergangene Daten bleiben leer), fragen: false = ohne „Claude fragen“ (z. B. wo die Karte eigene
// Rückfragen hat), dom: true bzw. ein CSS-Selektor = den Text erst beim Tippen aus dem umgebenden Bereich lesen (was
// dort zu sehen ist, ohne Knöpfe und Eingabefelder) – für Abschnitte, deren Text sich schwer zusammensetzen lässt.
// Klicks und Eingaben fängt der Baustein selbst an this.shadowRoot ab, in der Erfassungsphase – so klappt ein
// umgebender Klick-Bereich nichts auf oder zu. PebsWeitergeben.text(...teile) setzt Zeilen ohne leere Teile zusammen.
// Fragen an Claude als orange Zahl (ab 27.12.2026, Assistent ab 1.97.0): Eine Frage zählt vom Senden, bis ihre Antwort
// gesehen ist. claudeOffen(karte, { id, quelle } …) = Zahl je Eintrag (auch mehrere oder Listen; ein Text = fertiger
// Schlüssel), claudeReiter(karte, quelle, reiter) = Zahl je Reiter (ohne reiter: alle der Integration), claudeZahl(karte,
// n) = das orange Zeichen dafür (leer bei 0), claudeNeu(karte, hass) in set hass = haben sich die Zahlen geändert (dann
// neu zeichnen). Den Reiter schickt der Baustein beim Fragen mit – die Karte nennt ihn mit pebsReiter() (Wert wie am
// Reiter). Quelle: sensor.pebs_assistent_in_arbeit (claude_schluessel, claude_reiter). peBs Menü-Zahlen macht die Zahl
// grau, wenn „Fragen an Claude“ dort für die Karte nicht mitzählt.
class PebsWeitergeben {
  static knoepfe(karte, e, opt = {}) {
    if (!karte || !e || !(e.titel || e.text)) return "";
    const k = PebsWeitergeben.schluessel(e);
    PebsWeitergeben.ablegen(karte, k, e);
    PebsWeitergeben.binden(karte);
    if (!PebsWeitergeben.karten) PebsWeitergeben.karten = new Set();
    PebsWeitergeben.karten.add(karte);
    PebsWeitergeben.verweiseLaden(karte);
    const esc = PebsWeitergeben.esc;
    const knopf = (art, icon, text, hinweis) => `<button type="button" class="pebs-wg-knopf" data-pebs-wg="${art}" data-pebs-wg-k="${k}" title="${esc(hinweis)}"><ha-icon icon="${icon}"></ha-icon><span>${text}</span></button>`;
    const fragen = PebsWeitergeben.fragenDa(karte, e);
    if (fragen) PebsWeitergeben.fragenLaden(karte, e.quelle);
    const klassen = ["pebs-wg", opt.klasse || "", opt.kompakt ? "pebs-wg-kompakt" : ""].filter(Boolean).join(" ");
    return `<div class="${esc(klassen)}" data-pebs-wg-leiste="${k}">`
      + knopf("kopieren", "mdi:content-copy", "Kopieren", "Text in die Zwischenablage kopieren")
      + knopf("teilen", "mdi:share-variant", "Teilen", "An eine App senden, z. B. WhatsApp oder E-Mail")
      + (PebsWeitergeben.aufgabenDa(karte) ? knopf("aufgabe", "mdi:clipboard-plus-outline", "Als Aufgabe", "Als Aufgabe in peBs Familienaufgaben anlegen – das Formular öffnet sich vorausgefüllt") : "")
      + (fragen ? knopf("fragen", "mdi:chat-question-outline", "Claude fragen", "Frage zu diesem Eintrag an Claude – die Antwort erscheint hier") : "")
      + `<div class="pebs-wg-unten" data-pebs-wg-unten="${k}">${PebsWeitergeben.untenHtml(karte, k, e)}</div></div>`;
  }

  // Zeilen zusammensetzen: leere Teile fallen weg, Listen werden aufgelöst
  static text(...teile) {
    return teile.flat(3).map((t) => (t === null || t === undefined || t === false ? "" : String(t).trim())).filter(Boolean).join("\n");
  }

  static schluessel(e) {
    const s = `${e.quelle || ""}|${e.id || e.titel || e.text || ""}`;
    let h = 0x811c9dc5;
    for (let i = 0; i < s.length; i += 1) {
      h ^= s.charCodeAt(i);
      h = Math.imul(h, 0x01000193) >>> 0;
    }
    return `w${h.toString(36)}`;
  }

  static ablegen(karte, k, e) {
    if (!karte.__pebsWg) karte.__pebsWg = new Map();
    const m = karte.__pebsWg;
    m.delete(k);
    m.set(k, e);
    if (m.size > 800) [...m.keys()].slice(0, 400).forEach((alt) => m.delete(alt));
  }

  static binden(karte) {
    const w = karte.shadowRoot;
    if (!w || typeof w.addEventListener !== "function") return;
    if (!w.__pebsWgBlatt) {
      try {
        w.__pebsWgBlatt = new CSSStyleSheet();
        w.__pebsWgBlatt.replaceSync(PebsWeitergeben.STIL);
      } catch (x) {
        w.__pebsWgBlatt = "ohne"; // ältere Browser: ohne eigenen Stil
      }
    }
    // Setzt eine Karte ihre Stile später neu, den eigenen wieder dazunehmen
    if (w.__pebsWgBlatt !== "ohne" && Array.isArray(w.adoptedStyleSheets) && !w.adoptedStyleSheets.includes(w.__pebsWgBlatt)) {
      try {
        w.adoptedStyleSheets = [...w.adoptedStyleSheets, w.__pebsWgBlatt];
      } catch (x) {
        /* ohne eigenen Stil */
      }
    }
    if (w.__pebsWgAn) return;
    w.__pebsWgAn = true;
    w.addEventListener("click", (ev) => {
      const el = ev.target && ev.target.closest ? ev.target.closest("[data-pebs-wg]") : null;
      if (el) {
        ev.preventDefault();
        ev.stopPropagation();
        PebsWeitergeben.klick(karte, el);
      } else if (ev.target && ev.target.closest && ev.target.closest(".pebs-wg-form")) {
        ev.stopPropagation(); // Tipp ins Frage-Feld: nichts auf- oder zuklappen
      }
    }, true);
    // Eingaben im Frage-Feld merken (übersteht das Neuzeichnen der Karte) und nicht an die Karte weitergeben
    const eingabe = (ev) => {
      const el = ev.target;
      if (!el || !el.dataset || !el.dataset.pebsWgFeld) return;
      ev.stopPropagation();
      const f = karte.__pebsWgFrage;
      if (f) f[el.dataset.pebsWgFeld] = el.value;
      PebsWeitergeben.schreibmarke(karte, el);
    };
    w.addEventListener("input", eingabe, true);
    w.addEventListener("change", eingabe, true);
    w.addEventListener("keydown", (ev) => {
      if (ev.target && ev.target.dataset && ev.target.dataset.pebsWgFeld) ev.stopPropagation();
    }, true);
    ["focusin", "keyup", "pointerup"].forEach((art) => w.addEventListener(art, (ev) => PebsWeitergeben.schreibmarke(karte, ev.target), true));
    // Verlässt man das Frage-Feld selbst (es ist danach noch da), bleibt es beim Neuzeichnen unausgewählt
    w.addEventListener("focusout", (ev) => {
      const el = ev.target;
      if (!el || !el.dataset || el.dataset.pebsWgFeld !== "text") return;
      setTimeout(() => {
        const f = karte.__pebsWgFrage;
        if (f && el.isConnected && w.activeElement !== el) f.tippt = 0;
      }, 0);
    }, true);
    // Zeichnet die Karte neu, während im Frage-Feld getippt wird: Feld wieder auswählen, Schreibmarke an dieselbe Stelle
    if (!w.__pebsWgBeobachter && typeof MutationObserver === "function") {
      w.__pebsWgBeobachter = new MutationObserver(() => {
        const f = karte.__pebsWgFrage;
        if (!f || !f.tippt || Date.now() - f.tippt > 300000) return;
        const feld = w.querySelector(`[data-pebs-wg-unten="${f.k}"] textarea`);
        if (!feld || w.activeElement === feld || (w.activeElement && w.activeElement !== feld)) return;
        const pos = Math.min(typeof f.pos === "number" ? f.pos : feld.value.length, feld.value.length);
        try {
          feld.focus({ preventScroll: true }); // löst „focusin“ aus und würde die Stelle überschreiben – daher vorher gemerkt
          feld.setSelectionRange(pos, pos);
          f.pos = pos;
        } catch (x) {
          /* Feld nicht auswählbar */
        }
      });
      w.__pebsWgBeobachter.observe(w, { childList: true, subtree: true });
    }
  }

  // Merkt, dass im Frage-Feld getippt wird, und wo die Schreibmarke steht
  static schreibmarke(karte, el) {
    if (!el || !el.dataset || el.dataset.pebsWgFeld !== "text") return;
    const f = karte.__pebsWgFrage;
    if (!f) return;
    f.tippt = Date.now();
    if (typeof el.selectionStart === "number") f.pos = el.selectionStart;
  }

  static async klick(karte, el) {
    const art = el.dataset.pebsWg;
    if (art === "oeffnen") {
      PebsWeitergeben.navigieren(el.getAttribute("href"));
      return;
    }
    if (el.disabled) return;
    const k = el.dataset.pebsWgK;
    const e = karte.__pebsWg && karte.__pebsWg.get(k);
    if (art === "frage-weg") {
      await PebsWeitergeben.frageWeg(karte, el);
      return;
    }
    if (art === "erledigt-zurueck") {
      await PebsWeitergeben.erledigtZurueck(karte, el);
      return;
    }
    if (!e) return;
    if (e.dom) {
      e.text = PebsWeitergeben.bereichText(el, e);
      if (e.text.startsWith(`${e.titel}\n`)) e.text = e.text.slice(e.titel.length + 1);
    }
    if (art === "kopieren") {
      const ok = await PebsWeitergeben.kopieren(PebsWeitergeben.kopierText(e));
      PebsWeitergeben.meldung(karte, el, ok ? "Kopiert" : "Kopieren ging nicht", ok);
    } else if (art === "teilen") {
      await PebsWeitergeben.teilen(karte, el, e);
    } else if (art === "aufgabe") {
      await PebsWeitergeben.alsAufgabe(karte, el, e, k);
    } else if (art === "fragen") {
      PebsWeitergeben.fragenFormular(karte, k);
    } else if (art === "antworten") {
      PebsWeitergeben.fragenFormular(karte, k, el.dataset.pebsWgQ || "");
    } else if (art === "fragen-zu") {
      karte.__pebsWgFrage = null;
      PebsWeitergeben.aktualisieren(karte, k);
    } else if (art === "senden") {
      await PebsWeitergeben.fragenSenden(karte, el, e, k);
    }
  }

  // Sichtbarer Text des Bereichs um die Leiste (ohne Knöpfe, Felder, Symbole und Erklärungen)
  static bereichText(el, e) {
    const leiste = el && el.closest ? el.closest("[data-pebs-wg-leiste]") : null;
    if (!leiste) return e.text || "";
    const wurzel = (typeof e.dom === "string" && leiste.closest(e.dom)) || leiste.parentElement;
    return PebsWeitergeben.domText(wurzel);
  }

  static domText(wurzel) {
    if (!wurzel) return "";
    const BLOCK = /^(DIV|P|LI|TR|H[1-6]|SECTION|TABLE|THEAD|TBODY|UL|OL|DL|DT|DD|DETAILS|SUMMARY|FIGURE|ARTICLE|HEADER|FOOTER|BLOCKQUOTE|PRE|HA-CARD)$/;
    const WEG = /^(BUTTON|SELECT|OPTION|INPUT|TEXTAREA|SCRIPT|STYLE|SVG|HA-ICON|DATALIST|TEMPLATE|CANVAS|IMG)$/;
    // Anzeigeart laut Stil: Ausgeblendetes fällt weg; Kästchen in der Zeile (Chips, Marken) bekommen Abstand
    const anzeige = (n) => {
      try {
        return typeof getComputedStyle === "function" && n.isConnected ? getComputedStyle(n).display || "" : "";
      } catch (_) {
        return "";
      }
    };
    let aus = "";
    const gehe = (n) => {
      if (n.nodeType === 3) {
        aus += n.nodeValue.replace(/\s+/g, " ");
        return;
      }
      if (n.nodeType !== 1) return;
      const t = String(n.tagName).toUpperCase();
      const kl = n.classList;
      if (WEG.test(t) || (kl && (kl.contains("pebs-wg") || kl.contains("pebs-hilfe") || kl.contains("pebs-mk-zettel")))) return;
      if (t === "BR") {
        aus += "\n";
        return;
      }
      const d = n === wurzel ? "" : anzeige(n);
      if (d === "none") return;
      const block = BLOCK.test(t);
      const kaestchen = !block && d !== "" && d !== "inline" && d !== "contents" && !/^table-/.test(d);
      if (block) aus += "\n";
      else if (kaestchen) aus += " ";
      if (t === "DETAILS" && !n.open) {
        const kopf = [...n.children].find((c) => String(c.tagName).toUpperCase() === "SUMMARY");
        if (kopf) gehe(kopf);
        aus += "\n";
        return;
      }
      n.childNodes.forEach(gehe);
      if (t === "TH") aus += ": ";
      else if (t === "TD") aus += "  ";
      if (block) aus += "\n";
      else if (kaestchen) aus += " ";
    };
    gehe(wurzel);
    return aus.split("\n").map((z) => z.replace(/[ \t]+/g, " ").trim()).filter(Boolean).join("\n");
  }

  static kopierText(e) {
    if (e.kopieren !== undefined && e.kopieren !== null) return String(e.kopieren);
    return [e.titel, e.text].map((x) => String(x || "").trim()).filter(Boolean).join("\n\n");
  }

  static teilText(e) {
    const teile = [e.titel, e.text].map((x) => String(x || "").trim()).filter(Boolean);
    if (e.quelle) teile.push(`– aus ${e.quelle} (Home Assistant)`);
    return teile.join("\n\n");
  }

  static kuerzen(t, n) {
    const x = String(t || "").trim();
    return x.length <= n ? x : `${x.slice(0, n - 1).trimEnd()}…`;
  }

  // Zwischenablage – ohne HTTPS (lokale Adresse, VPN) gibt es navigator.clipboard nicht, dann über ein Textfeld
  static async kopieren(text) {
    try {
      if (navigator.clipboard && window.isSecureContext) {
        await navigator.clipboard.writeText(text);
        return true;
      }
    } catch (x) {
      /* weiter mit dem alten Weg */
    }
    const feld = document.createElement("textarea");
    feld.value = text;
    feld.setAttribute("readonly", "");
    feld.style.cssText = "position:fixed;top:0;left:0;width:1px;height:1px;opacity:0;";
    document.body.appendChild(feld);
    feld.select();
    try {
      feld.setSelectionRange(0, text.length);
    } catch (x) {
      /* nicht überall nötig */
    }
    let ok = false;
    try {
      ok = document.execCommand("copy");
    } catch (x) {
      ok = false;
    }
    feld.remove();
    return ok;
  }

  // Android-App von Home Assistant (WebView mit der Schnittstelle „externalApp“)
  static androidApp() {
    const ua = (typeof navigator !== "undefined" && navigator.userAgent) || "";
    return !!window.externalApp || (/Android/i.test(ua) && /Home ?Assistant\//i.test(ua));
  }

  // Die WebView der Android-App kennt navigator.share nicht – dort öffnet ein intent:-Link die Auswahl „Teilen mit …“
  static async teilen(karte, el, e) {
    const titel = e.betreff || e.titel || "";
    const text = PebsWeitergeben.teilText(e);
    if (PebsWeitergeben.androidApp()) {
      const k = encodeURIComponent;
      window.location.href = `intent:#Intent;action=android.intent.action.SEND;type=text/plain;S.android.intent.extra.SUBJECT=${k(titel)};S.android.intent.extra.TEXT=${k(text)};end`;
      return;
    }
    if (navigator.share) {
      try {
        await navigator.share({ title: titel, text });
        return;
      } catch (err) {
        if (err && err.name === "AbortError") return; // Auswahl geschlossen
      }
    }
    const ok = await PebsWeitergeben.kopieren(text);
    PebsWeitergeben.meldung(karte, el, ok ? "Kopiert – in der App einfügen" : "Teilen geht hier nicht", ok);
  }

  static aufgabenDa(karte) {
    const h = karte && karte._hass;
    return !!((h && h.services && h.services.familienaufgaben)
      || (typeof customElements !== "undefined" && customElements.get(PebsWeitergeben.FA_KARTE)));
  }

  // Sprunglink zur Aufgabe auf der Seite mit der Karte von peBs Familienaufgaben (Option „Link“ der Integration)
  static faLink(hass, id) {
    const st = (hass && hass.states) || {};
    let s = st["sensor.familienaufgaben"];
    if (!s) {
      const n = Object.keys(st).find((x) => x.startsWith("sensor.familienaufgaben") && "in_planung" in ((st[x] && st[x].attributes) || {}));
      s = n ? st[n] : null;
    }
    const basis = (s && s.attributes && s.attributes.link) || "/familienaufgaben";
    return `${basis}${basis.includes("?") ? "&" : "?"}aufgabe=${encodeURIComponent(id)}`;
  }

  // Formular von peBs Familienaufgaben vorausgefüllt über dieser Seite (ab Familienaufgaben 1.10.0); ältere Fassungen
  // legen nach Rückfrage direkt an. Abbrechen, Schließen oder die Zurück-Taste legen nichts an.
  static async alsAufgabe(karte, el, e, k) {
    const hass = karte._hass;
    const vorlage = {
      titel: PebsWeitergeben.kuerzen(String(e.aufgabe || e.titel || e.text || "").replace(/\s+/g, " "), 120),
      notiz: PebsWeitergeben.kuerzen(e.notiz || PebsWeitergeben.teilText(e), 5000),
      tags: Array.isArray(e.tags) ? e.tags : e.tags ? [e.tags] : [],
      quelle: e.quelle || "",
      verweis: k,
    };
    const tag = (x) => (/^\d{4}-\d{2}-\d{2}$/.test(String(x || "")) ? String(x) : "");
    if (tag(e.frist)) vorlage.frist = tag(e.frist);
    if (tag(e.geplant)) vorlage.geplant = tag(e.geplant);
    const K = typeof customElements !== "undefined" ? customElements.get(PebsWeitergeben.FA_KARTE) : null;
    let r = null;
    el.disabled = true;
    try {
      if (K && typeof K.neueAufgabe === "function") {
        r = await K.neueAufgabe(hass, vorlage); // null = abgebrochen
      } else if (hass && hass.services && hass.services.familienaufgaben && hass.services.familienaufgaben.speichern) {
        // eslint-disable-next-line no-alert
        if (!confirm(`Aufgabe „${vorlage.titel}“ in peBs Familienaufgaben anlegen?`)) return;
        const aufgabe = { titel: vorlage.titel, notiz: vorlage.notiz, tags: vorlage.tags, verweis: k };
        if (vorlage.frist && vorlage.frist >= PebsWeitergeben.heute()) aufgabe.frist = vorlage.frist;
        if (vorlage.geplant && vorlage.geplant >= PebsWeitergeben.heute()) aufgabe.geplant = vorlage.geplant;
        const w = await hass.callWS({ type: "call_service", domain: "familienaufgaben", service: "speichern", service_data: { aufgabe }, return_response: true });
        const a = (w && w.response) || {};
        if (!a.ok || !a.aufgabe) throw new Error(a.fehler || "Speichern ging nicht.");
        r = { id: a.aufgabe.id, titel: a.aufgabe.titel };
        PebsWeitergeben.meldung(karte, el, "Aufgabe angelegt", true);
      } else {
        PebsWeitergeben.meldung(karte, el, "peBs Familienaufgaben fehlt", false);
      }
    } catch (err) {
      PebsWeitergeben.meldung(karte, el, `Ging nicht: ${(err && err.message) || err}`, false);
    } finally {
      el.disabled = false;
    }
    if (r && r.id) {
      const mitVerweis = !!(hass && hass.services && hass.services.familienaufgaben && hass.services.familienaufgaben.verweise);
      PebsWeitergeben.merken(k, { id: r.id, titel: r.titel || vorlage.titel, link: r.link || PebsWeitergeben.faLink(hass, r.id), verweis: mitVerweis });
      PebsWeitergeben.aktualisieren(karte, k);
      PebsWeitergeben.verweiseLaden(karte, true);
    }
  }

  static heute() {
    const d = new Date();
    return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  }

  // Angelegte Aufgaben aus peBs Familienaufgaben (ab 1.13.0): Verweis → { id, titel, status, link } – für alle Karten
  // der Seite zusammen, höchstens einmal je Minute (sofort = nach dem Anlegen); ohne den Dienst bleibt es beim Gerät
  static async verweiseLaden(karte, sofort = false) {
    const hass = karte && karte._hass;
    if (!hass || !hass.services || !hass.services.familienaufgaben || !hass.services.familienaufgaben.verweise) return;
    if (typeof hass.callWS !== "function") return;
    const s = PebsWeitergeben.server || (PebsWeitergeben.server = { zeit: 0, laeuft: null, liste: null });
    if (s.laeuft) {
      if (!sofort) return;
      await s.laeuft;
    }
    if (!sofort && Date.now() - s.zeit < 60000) return;
    const start = Date.now();
    s.zeit = start;
    s.laeuft = (async () => {
      try {
        const w = await hass.callWS({ type: "call_service", domain: "familienaufgaben", service: "verweise", service_data: {}, return_response: true });
        const v = w && w.response && w.response.verweise;
        if (v && typeof v === "object") {
          s.liste = v;
          s.stand = start;
        }
      } catch (x) {
        /* ohne Liste: nur, was dieses Gerät sich gemerkt hat */
      }
    })();
    await s.laeuft;
    s.laeuft = null;
    for (const kk of [...(PebsWeitergeben.karten || [])]) {
      if (!kk.isConnected) PebsWeitergeben.karten.delete(kk);
      else if (kk.shadowRoot && typeof kk.shadowRoot.querySelectorAll === "function") {
        kk.shadowRoot.querySelectorAll("[data-pebs-wg-unten]").forEach((u) => PebsWeitergeben.angelegtZeigen(kk, u.dataset.pebsWgUnten));
      }
    }
  }

  // Aufgabe zu einem Eintrag: aus peBs Familienaufgaben (jedes Gerät), sonst was sich dieses Gerät gemerkt hat
  static angelegt(k) {
    const liste = PebsWeitergeben.server && PebsWeitergeben.server.liste;
    const a = liste && liste[k];
    if (a && a.id) return { id: a.id, titel: a.titel, link: a.link, erledigt: a.status === "erledigt" };
    const g = PebsWeitergeben.gemerkt()[k] || null;
    // mit Verweis angelegt, laut der Liste (geholt nach dem Anlegen) aber nicht mehr da: inzwischen gelöscht
    if (g && (g.verweis || g.server) && liste && (PebsWeitergeben.server.stand || 0) > (g.zeit || 0)) return null;
    return g;
  }

  static angelegtHtml(k) {
    const a = PebsWeitergeben.angelegt(k);
    if (!a || !a.link) return "";
    const esc = PebsWeitergeben.esc;
    return `<span class="pebs-wg-angelegt"><ha-icon icon="mdi:clipboard-check-outline"></ha-icon><span>Als Aufgabe angelegt: <a href="${esc(a.link)}" data-pebs-wg="oeffnen" title="In peBs Familienaufgaben öffnen">${esc(a.titel || "öffnen")}</a>${a.erledigt ? " · erledigt" : ""}</span></span>`;
  }

  // Nur den Hinweis „Als Aufgabe angelegt“ unter einer Leiste erneuern (das Frage-Feld bleibt, wie es ist)
  static angelegtZeigen(karte, k) {
    const w = karte.shadowRoot;
    if (!w || typeof w.querySelectorAll !== "function") return;
    const neu = PebsWeitergeben.angelegtHtml(k);
    w.querySelectorAll(`[data-pebs-wg-unten="${k}"]`).forEach((u) => {
      const alt = u.querySelector(".pebs-wg-angelegt");
      if ((alt ? alt.outerHTML : "") === neu) return;
      if (alt) alt.remove();
      if (neu) u.insertAdjacentHTML("afterbegin", neu);
    });
  }

  // Angelegte Aufgaben je Eintrag auf diesem Gerät (Browser bzw. App) – peBs Familienaufgaben gleicht den Speicher ab,
  // daher nach 20 Sekunden neu lesen
  static gemerkt() {
    if (!PebsWeitergeben.liste || Date.now() - (PebsWeitergeben.listeZeit || 0) > 20000) {
      PebsWeitergeben.listeZeit = Date.now();
      let d = {};
      try {
        d = JSON.parse(window.localStorage.getItem(PebsWeitergeben.SPEICHER) || "{}") || {};
      } catch (x) {
        d = {};
      }
      PebsWeitergeben.liste = d && typeof d === "object" ? d : {};
    }
    return PebsWeitergeben.liste;
  }

  static merken(k, a) {
    PebsWeitergeben.liste = null; // andere Karten haben vielleicht inzwischen etwas gemerkt
    const d = PebsWeitergeben.gemerkt();
    d[k] = { ...a, zeit: Date.now() };
    const alle = Object.entries(d);
    if (alle.length > 300) alle.sort((x, y) => (x[1].zeit || 0) - (y[1].zeit || 0)).slice(0, alle.length - 300).forEach(([n]) => delete d[n]);
    try {
      window.localStorage.setItem(PebsWeitergeben.SPEICHER, JSON.stringify(d));
    } catch (x) {
      /* ohne Speicher nur bis zum Neuladen */
    }
  }

  // Unter den Knöpfen: angelegte Aufgabe, Hinweis nach dem Senden, Frage-Feld, Fragen mit Antworten
  static untenHtml(karte, k, e) {
    const esc = PebsWeitergeben.esc;
    let html = PebsWeitergeben.angelegtHtml(k);
    if (!e || e.fragen === false) return html;
    const h = PebsWeitergeben.hinweise.get(k);
    if (h && Date.now() - h.zeit < 120000) html += `<div class="pebs-wg-klein">${esc(h.text)}</div>`;
    const f = karte.__pebsWgFrage;
    if (f && f.k === k && !f.auf) html += PebsWeitergeben.formularHtml(f, k, e); // „Antworten“: unter der Antwort
    return html + PebsWeitergeben.fragenHtml(karte, k, e);
  }

  // Nach einer Änderung nur die Teile unter den Knöpfen neu zeichnen (die Karte selbst bleibt, wie sie ist)
  static aktualisieren(karte, k) {
    const w = karte.shadowRoot;
    if (!w || typeof w.querySelectorAll !== "function") return;
    const e = karte.__pebsWg && karte.__pebsWg.get(k);
    w.querySelectorAll(`[data-pebs-wg-unten="${k}"]`).forEach((u) => {
      u.innerHTML = PebsWeitergeben.untenHtml(karte, k, e);
    });
  }

  // ---- Claude fragen (über den peBs Assistenten)

  static fragenDa(karte, e) {
    if (!e || e.fragen === false || !e.quelle) return false;
    const h = karte && karte._hass;
    if (!(h && h.services && h.services.pebs_assistent && h.services.pebs_assistent.frage)) return false;
    const c = PebsWeitergeben.fragenCache.get(e.quelle);
    return !(c && c.darf === false);
  }

  static fragenLaden(karte, herkunft, jetzt = false) {
    const hass = karte && karte._hass;
    if (!hass || typeof hass.callWS !== "function") return Promise.resolve();
    let c = PebsWeitergeben.fragenCache.get(herkunft);
    if (!c) {
      c = { zeit: 0, liste: [], darf: true, laedt: null, karten: new Set() };
      PebsWeitergeben.fragenCache.set(herkunft, c);
    }
    c.karten.add(karte);
    if (c.laedt) return c.laedt;
    if (!jetzt && Date.now() - c.zeit < 120000) return Promise.resolve();
    c.laedt = hass.callWS({ type: "pebs_assistent/fragen", herkunft }).then((r) => {
      c.liste = (r && r.fragen) || [];
      c.sofort = !!(r && r.sofort);
      c.naechster = (r && r.naechster_lauf) || "";
      c.darf = true;
    }).catch((err) => {
      if (err && (err.code === "unauthorized" || /unauthori/i.test(String(err.message || err.code || "")))) c.darf = false;
    }).finally(() => {
      c.zeit = Date.now();
      c.laedt = null;
      [...c.karten].forEach((kt) => {
        if (kt.isConnected === false) {
          c.karten.delete(kt);
          return;
        }
        (kt.__pebsWg ? [...kt.__pebsWg.entries()] : []).forEach(([k, e]) => {
          if (e.quelle === herkunft) PebsWeitergeben.aktualisieren(kt, k);
        });
      });
      // Offene Fragen: in einer Minute wieder nachsehen
      clearTimeout(c.uhr);
      if (c.karten.size && c.liste.some((f) => (f.auftraege || []).some((x) => PebsWeitergeben.OFFEN.includes(x.status)))) {
        c.uhr = setTimeout(() => {
          const kt = [...c.karten].find((x) => x.isConnected !== false);
          if (kt) PebsWeitergeben.fragenLaden(kt, herkunft, true);
        }, 60000);
      }
    });
    return c.laedt;
  }

  // auf = Kennung der Antwort von Claude, auf die man antwortet („Antworten“) – das Feld steht dann unter ihr
  static fragenFormular(karte, k, auf = "") {
    const alt = karte.__pebsWgFrage;
    karte.__pebsWgFrage = alt && alt.k === k && (alt.auf || "") === auf ? null : { k, text: "", wann: "sofort", auf };
    if (alt && alt.k !== k) PebsWeitergeben.aktualisieren(karte, alt.k);
    PebsWeitergeben.aktualisieren(karte, k);
    if (karte.__pebsWgFrage) {
      const feld = karte.shadowRoot && karte.shadowRoot.querySelector(`[data-pebs-wg-unten="${k}"] textarea`);
      if (feld) feld.focus();
    }
  }

  static formularHtml(f, k, e) {
    const esc = PebsWeitergeben.esc;
    const c = PebsWeitergeben.fragenCache.get(e.quelle) || {};
    const optionen = [["sofort", c.sofort === false ? "Sofort (ohne Token: beim nächsten Lauf)" : "Sofort"], ["stunden:1", "In 1 Stunde"],
      ["stunden:3", "In 3 Stunden"], ["morgen", "Morgen früh"], ["lauf", "Mit dem nächsten Lauf"]];
    const platz = f.auf ? "Deine Antwort – z. B. „Passt so, ist für mich in Ordnung“"
      : "Frage an Claude zu diesem Eintrag – z. B. „Was ist das?“ oder „Was soll ich tun?“";
    const abhaken = e.erledigen ? " Schreibst du, dass die Sache für dich erledigt oder in Ordnung ist, hakt Claude den Eintrag selbst ab – mit „Rückgängig“ darunter." : "";
    return `<div class="pebs-wg-form${f.auf ? " pebs-wg-antwort" : ""}"><textarea data-pebs-wg-feld="text" rows="2" placeholder="${esc(platz)}">${esc(f.text || "")}</textarea>`
      + `<div class="pebs-wg-zeile"><select data-pebs-wg-feld="wann">${optionen.map(([w, t]) => `<option value="${w}"${w === f.wann ? " selected" : ""}>${esc(t)}</option>`).join("")}</select>`
      + `<button type="button" class="pebs-wg-knopf" data-pebs-wg="senden" data-pebs-wg-k="${k}"><ha-icon icon="mdi:send"></ha-icon><span>Senden</span></button>`
      + `<button type="button" class="pebs-wg-knopf pebs-wg-leise" data-pebs-wg="fragen-zu" data-pebs-wg-k="${k}"><span>Abbrechen</span></button></div>`
      + `<div class="pebs-wg-klein">${f.auf ? "Claude sieht dazu seine Antwort darüber und den Text dieses Eintrags." : "Claude bekommt dazu den Text dieses Eintrags (wie bei „Kopieren“) und kann in peBs Kontoauszüge und Paperless nachsehen – nur lesend."}${abhaken} Beantwortet wird über die Claude-Aufgabe des peBs Assistenten.</div></div>`;
  }

  static async fragenSenden(karte, el, e, k) {
    const f = karte.__pebsWgFrage || {};
    const feld = karte.shadowRoot && karte.shadowRoot.querySelector(`[data-pebs-wg-unten="${k}"] textarea`);
    const text = String((feld && feld.value) || f.text || "").trim();
    if (!text) {
      PebsWeitergeben.meldung(karte, el, "Bitte eine Frage eingeben", false);
      return;
    }
    const [wann, stunden] = String(f.wann || "sofort").split(":");
    if (e.dom) e.text = PebsWeitergeben.bereichText(el, e);
    el.disabled = true;
    try {
      const r = await karte._hass.callWS({
        type: "call_service", domain: "pebs_assistent", service: "frage", return_response: true,
        service_data: {
          herkunft: e.quelle, schluessel: k, titel: PebsWeitergeben.kuerzen(e.titel || "", 160),
          kontext: PebsWeitergeben.kuerzen([e.titel, e.text].filter(Boolean).join("\n\n"), 4000), text, wann,
          ...(stunden ? { stunden: Number(stunden) } : {}), pfad: `${window.location.pathname}${window.location.search}`.slice(0, 300),
          ...(f.auf ? { antwort_auf: f.auf } : {}), ...(e.erledigen ? { erledigen: e.erledigen } : {}),
          ...(PebsWeitergeben.reiterVon(karte) ? { reiter: PebsWeitergeben.reiterVon(karte) } : {}),
        },
      });
      const a = (r && r.response) || {};
      if (!a.ok) throw new Error(a.fehler || "Senden ging nicht.");
      karte.__pebsWgFrage = null;
      PebsWeitergeben.hinweise.set(k, { text: a.hinweis || "Gesendet.", zeit: Date.now() });
      PebsWeitergeben.aktualisieren(karte, k);
      await PebsWeitergeben.fragenLaden(karte, e.quelle, true);
    } catch (err) {
      PebsWeitergeben.meldung(karte, el, `Ging nicht: ${(err && err.message) || err}`, false);
    } finally {
      el.disabled = false;
    }
  }

  // ---- Fragen an Claude zählen (orange Zahl am Eintrag, am Bereich und am Reiter)

  static reiterVon(karte) {
    try {
      const r = karte && typeof karte.pebsReiter === "function" ? karte.pebsReiter() : "";
      const t = String(r || "").trim();
      return /^[^\s<>"'`\\/?#&]{1,40}$/.test(t) ? t : "";
    } catch (x) {
      return "";
    }
  }

  static claudeWerte(karte) {
    const h = karte && karte._hass;
    const st = h && h.states && h.states[PebsWeitergeben.CLAUDE_SENSOR];
    return (st && st.attributes) || {};
  }

  static claudeOffen(karte, ...eintraege) {
    const s = PebsWeitergeben.claudeWerte(karte).claude_schluessel;
    if (!s || typeof s !== "object") return 0;
    return eintraege.flat(4).filter(Boolean).reduce((n, e) => {
      const k = typeof e === "string" ? e : PebsWeitergeben.schluessel(e);
      return n + (Number(s[k]) || 0);
    }, 0);
  }

  static claudeAnzahl(karte, quelle, ...ids) {
    return PebsWeitergeben.claudeOffen(karte, ids.flat(4).filter((id) => id !== undefined && id !== null && id !== "").map((id) => ({ id: String(id), quelle })));
  }

  static claudeJeReiter(karte, quelle, reiter = [], rest = reiter[0]) {
    const r = PebsWeitergeben.claudeWerte(karte).claude_reiter;
    const q = r && typeof r === "object" && r[quelle] && typeof r[quelle] === "object" ? r[quelle] : {};
    const aus = {};
    reiter.forEach((x) => { aus[x] = 0; });
    Object.entries(q).forEach(([x, n]) => {
      const ziel = Object.prototype.hasOwnProperty.call(aus, x) ? x : rest;
      if (ziel !== undefined) aus[ziel] = (aus[ziel] || 0) + (Number(n) || 0);
    });
    return aus;
  }

  static claudeReiter(karte, quelle, reiter) {
    const r = PebsWeitergeben.claudeWerte(karte).claude_reiter;
    const q = r && typeof r === "object" ? r[quelle] : null;
    if (!q || typeof q !== "object") return 0;
    if (reiter === undefined || reiter === null) return Object.values(q).reduce((n, x) => n + (Number(x) || 0), 0);
    return Number(q[String(reiter)]) || 0;
  }

  static claudeZahl(karte, n, opt = {}) {
    const z = Number(n) || 0;
    if (z <= 0) return "";
    if (karte) PebsWeitergeben.binden(karte);
    const titel = opt.titel || `${z === 1 ? "1 Frage" : `${z} Fragen`} an Claude – offen oder die Antwort noch nicht gesehen`;
    return `<span class="pebs-claude-zahl" title="${PebsWeitergeben.esc(titel)}"><ha-icon icon="mdi:chat-question-outline"></ha-icon>${z > 99 ? "99+" : z}</span>`;
  }

  static claudeNeu(karte, hass) {
    const st = hass && hass.states && hass.states[PebsWeitergeben.CLAUDE_SENSOR];
    if (!karte || karte.__pebsClaudeObj === st) return false;
    karte.__pebsClaudeObj = st;
    const a = (st && st.attributes) || {};
    const stand = JSON.stringify([a.claude_schluessel || null, a.claude_reiter || null]);
    const erst = karte.__pebsClaudeStand === undefined;
    if (karte.__pebsClaudeStand === stand) return false;
    karte.__pebsClaudeStand = stand;
    return !erst;
  }

  static zeitText(iso) {
    if (!iso) return "";
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) return "";
    const heute = new Date();
    const uhr = d.toLocaleTimeString("de-DE", { hour: "2-digit", minute: "2-digit" });
    if (d.toDateString() === heute.toDateString()) return `heute ${uhr}`;
    const morgen = new Date(heute.getTime() + 86400000);
    if (d.toDateString() === morgen.toDateString()) return `morgen ${uhr}`;
    return `${d.toLocaleDateString("de-DE", { day: "2-digit", month: "2-digit" })} ${uhr}`;
  }

  static fragenHtml(karte, k, e) {
    const c = PebsWeitergeben.fragenCache.get(e.quelle);
    const f = c && (c.liste || []).find((x) => x.schluessel === k);
    if (!f || !(f.auftraege || []).length) return "";
    const esc = PebsWeitergeben.esc;
    const zt = PebsWeitergeben.zeitText;
    const lauf = `beim nächsten Lauf${c.naechster ? ` (${zt(c.naechster)})` : ""}`;
    const liste = f.auftraege.slice(-5);
    const offenesFeld = karte.__pebsWgFrage && karte.__pebsWgFrage.k === k ? karte.__pebsWgFrage : null;
    return liste.map((x, i) => {
      const stand = {
        geplant: `geplant für ${zt(x.faellig)}`,
        faellig: x.wann === "lauf" || !c.sofort ? `kommt ${lauf} dran` : "Claude wird gestartet …",
        laeuft: `Claude arbeitet daran${x.gestartet ? ` (seit ${zt(x.gestartet)})` : ""}`,
        beantwortet: `beantwortet ${zt(x.beantwortet)}`,
        abgebrochen: "abgebrochen",
        fehler: x.fehler || "nicht beantwortet",
      }[x.status] || x.status;
      const neu = x.status === "beantwortet" && (!x.gelesen || PebsWeitergeben.neuGezeigt.has(x.id));
      if (x.status === "beantwortet" && !x.gelesen && !PebsWeitergeben.neuGezeigt.has(x.id)) {
        PebsWeitergeben.neuGezeigt.add(x.id);
        karte._hass.callWS({ type: "call_service", domain: "pebs_assistent", service: "auftrag", service_data: { aktion: "gelesen", auftrag: x.id } }).catch(() => {});
      }
      const offen = PebsWeitergeben.OFFEN.includes(x.status);
      let html = `<div class="pebs-wg-auftrag${neu ? " pebs-wg-neu" : ""}"><div class="pebs-wg-q"><ha-icon icon="mdi:account-question-outline"></ha-icon><div><div class="pebs-wg-text">${esc(x.text)}</div><div class="pebs-wg-klein">${esc(stand)}${neu ? " · <b>neu</b>" : ""}</div></div></div>`;
      if (x.antwort) {
        const quellen = (x.quellen || []).map((q) => q.titel || (q.paperless_id ? `Paperless #${q.paperless_id}` : "")).filter(Boolean);
        const wg = PebsWeitergeben.knoepfe(karte, {
          id: `antwort:${x.id}`, titel: `Antwort von Claude: ${e.titel || ""}`, fragen: false, quelle: e.quelle, tags: e.tags,
          aufgabe: `${e.titel || ""}: ${String(x.text || "").split("\n")[0]}`, kopieren: x.antwort,
          text: [`Frage (${zt(x.erstellt)}):\n${x.text}`, `Antwort von Claude (${zt(x.beantwortet)}):\n${x.antwort}`, x.erledigt && x.erledigt.ok && !x.erledigt.zurueck ? `Von Claude abgehakt: ${x.erledigt.text}` : "", quellen.length ? `Quellen:\n${quellen.map((q) => `• ${q}`).join("\n")}` : "", `Zum Eintrag:\n${e.text || ""}`].filter(Boolean).join("\n\n"),
        }, { kompakt: true });
        html += `<div class="pebs-wg-a"><ha-icon icon="mdi:robot-outline"></ha-icon><div><div class="pebs-wg-text">${esc(x.antwort)}</div>${quellen.length ? `<div class="pebs-wg-klein">Quellen: ${esc(quellen.join(" · "))}</div>` : ""}${PebsWeitergeben.erledigtHtml(k, x)}${wg}</div></div>`;
      }
      // „Antworten“ nur unter der letzten Antwort – das Feld öffnet sich direkt darunter
      const antworten = i === liste.length - 1 && x.status === "beantwortet" ? `<button type="button" class="pebs-wg-knopf" data-pebs-wg="antworten" data-pebs-wg-k="${k}" data-pebs-wg-q="${esc(x.id)}" title="Claude auf diese Antwort antworten – direkt hier"><ha-icon icon="mdi:reply-outline"></ha-icon><span>Antworten</span></button>` : "";
      html += `<div class="pebs-wg-zeile">${antworten}<button type="button" class="pebs-wg-knopf pebs-wg-leise" data-pebs-wg="frage-weg" data-pebs-wg-k="${k}" data-pebs-wg-q="${esc(x.id)}" data-pebs-wg-aktion="${offen ? "abbrechen" : "entfernen"}"><span>${offen ? "Abbrechen" : "Entfernen"}</span></button></div>`;
      if (offenesFeld && offenesFeld.auf === x.id) html += PebsWeitergeben.formularHtml(offenesFeld, k, e);
      return `${html}</div>`;
    }).join("");
  }

  static async frageWeg(karte, el) {
    const k = el.dataset.pebsWgK;
    const e = karte.__pebsWg && karte.__pebsWg.get(k);
    el.disabled = true;
    try {
      await karte._hass.callWS({ type: "call_service", domain: "pebs_assistent", service: "auftrag", return_response: true, service_data: { aktion: el.dataset.pebsWgAktion, auftrag: el.dataset.pebsWgQ } });
    } catch (err) {
      PebsWeitergeben.meldung(karte, el, `Ging nicht: ${(err && err.message) || err}`, false);
    }
    if (e) await PebsWeitergeben.fragenLaden(karte, e.quelle, true);
  }

  // Ab Assistent 1.68.0: Claude hat den Eintrag abgehakt (bzw. es ging nicht, bzw. es ist zurückgenommen)
  static erledigtHtml(k, x) {
    const r = x && x.erledigt;
    if (!r || !r.text) return "";
    const esc = PebsWeitergeben.esc;
    const zt = PebsWeitergeben.zeitText;
    if (r.zurueck) return `<div class="pebs-wg-erl pebs-wg-erl-zurueck"><ha-icon icon="mdi:undo-variant"></ha-icon><span>${esc(r.zurueck_text || "Abhaken zurückgenommen")} · ${esc(zt(r.zurueck))}</span></div>`;
    if (!r.ok) return `<div class="pebs-wg-erl pebs-wg-erl-fehler"><ha-icon icon="mdi:alert-circle-outline"></ha-icon><span>Nicht abgehakt: ${esc(r.text)}</span></div>`;
    return `<div class="pebs-wg-erl"><ha-icon icon="mdi:check-circle-outline"></ha-icon><span>${esc(String(r.text).replace(/\.\s*$/, ""))} – von Claude${r.zeit ? `, ${esc(zt(r.zeit))}` : ""}</span>`
      + `<button type="button" class="pebs-wg-knopf pebs-wg-leise" data-pebs-wg="erledigt-zurueck" data-pebs-wg-k="${k}" data-pebs-wg-q="${esc(x.id)}" title="Den Eintrag wieder öffnen"><ha-icon icon="mdi:undo-variant"></ha-icon><span>Rückgängig</span></button></div>`;
  }

  static async erledigtZurueck(karte, el) {
    const k = el.dataset.pebsWgK;
    const e = karte.__pebsWg && karte.__pebsWg.get(k);
    el.disabled = true;
    try {
      const r = await karte._hass.callWS({ type: "call_service", domain: "pebs_assistent", service: "auftrag", return_response: true, service_data: { aktion: "erledigt_zurueck", auftrag: el.dataset.pebsWgQ } });
      const a = (r && r.response) || {};
      if (!a.ok) throw new Error(a.fehler || "Zurücknehmen ging nicht.");
      PebsWeitergeben.hinweise.set(k, { text: a.text || "Zurückgenommen.", zeit: Date.now() });
    } catch (err) {
      PebsWeitergeben.meldung(karte, el, `Ging nicht: ${(err && err.message) || err}`, false);
    } finally {
      el.disabled = false;
    }
    if (e) await PebsWeitergeben.fragenLaden(karte, e.quelle, true);
  }

  // Kurze Rückmeldung am Knopf (ist er inzwischen neu gezeichnet, am neuen)
  static meldung(karte, el, text, ok = true) {
    const w = karte.shadowRoot;
    if (el && !el.isConnected && w && typeof w.querySelector === "function") {
      el = w.querySelector(`[data-pebs-wg="${el.dataset.pebsWg}"][data-pebs-wg-k="${el.dataset.pebsWgK}"]`) || el;
    }
    if (!el || !el.isConnected) return;
    if (el.__pebsWgVorher === undefined) el.__pebsWgVorher = el.innerHTML;
    el.innerHTML = `<ha-icon icon="${ok ? "mdi:check" : "mdi:alert-circle-outline"}"></ha-icon><span>${PebsWeitergeben.esc(text)}</span>`;
    el.classList.toggle("pebs-wg-ok", !!ok);
    el.classList.toggle("pebs-wg-fehler", !ok);
    clearTimeout(el.__pebsWgUhr);
    el.__pebsWgUhr = setTimeout(() => {
      el.innerHTML = el.__pebsWgVorher;
      el.__pebsWgVorher = undefined;
      el.classList.remove("pebs-wg-ok", "pebs-wg-fehler");
    }, 2500);
  }

  static navigieren(pfad) {
    if (!pfad) return;
    if (/^https?:/i.test(pfad)) {
      window.open(pfad, "_blank", "noopener");
      return;
    }
    window.history.pushState(null, "", pfad);
    window.dispatchEvent(new CustomEvent("location-changed", { detail: { replace: false } }));
  }

  static esc(s) {
    return String(s === null || s === undefined ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  }
}
PebsWeitergeben.FA_KARTE = "familienaufgaben-karte";
PebsWeitergeben.SPEICHER = "pebs-weitergeben-aufgaben";
PebsWeitergeben.OFFEN = ["geplant", "faellig", "laeuft"];
PebsWeitergeben.liste = null;
PebsWeitergeben.fragenCache = new Map(); // Herkunft → { zeit, liste, darf, sofort, naechster, laedt, karten, uhr }
PebsWeitergeben.hinweise = new Map(); // Schlüssel → Hinweis nach dem Senden
PebsWeitergeben.neuGezeigt = new Set(); // Antworten, die beim Zeigen neu waren (bleiben bis zum Neuladen markiert)
PebsWeitergeben.CLAUDE_SENSOR = "sensor.pebs_assistent_in_arbeit"; // Zahlen der Fragen an Claude (Assistent ab 1.97.0)
PebsWeitergeben.STIL = `.pebs-claude-zahl { display:inline-flex; align-items:center; justify-content:center; gap:2px; box-sizing:border-box;
    min-width:20px; height:20px; padding:0 6px 0 4px; margin-inline-start:6px; border-radius:10px; font-size:12px; font-weight:600; line-height:1;
    letter-spacing:0; vertical-align:middle; flex:none; white-space:nowrap; background:var(--accent-color, #ff9800); color:var(--text-accent-color, #fff); }
  .pebs-claude-zahl ha-icon { --mdc-icon-size:13px; width:13px; height:13px; display:inline-flex; flex:none; margin:0; color:inherit; }
  .pebs-wg { display:flex; flex-wrap:wrap; align-items:center; gap:6px; margin:8px 0 2px; }
  .pebs-wg .pebs-wg-knopf.pebs-wg-knopf { all:unset; box-sizing:border-box; display:inline-flex; align-items:center; gap:5px; min-height:30px;
    padding:4px 12px; margin:0; border-radius:16px; border:1px solid var(--divider-color, #ddd); font:inherit; font-size:.85rem; line-height:1.2;
    white-space:nowrap; color:var(--primary-color, #03a9f4); background:transparent; cursor:pointer; -webkit-user-select:none; user-select:none; }
  .pebs-wg .pebs-wg-knopf.pebs-wg-knopf ha-icon { --mdc-icon-size:18px; width:18px; height:18px; display:inline-flex; flex:none; margin:0; color:inherit; }
  .pebs-wg .pebs-wg-knopf.pebs-wg-knopf:hover { background:rgba(var(--rgb-primary-color, 3, 169, 244), .08); }
  .pebs-wg .pebs-wg-knopf.pebs-wg-knopf:focus-visible { outline:2px solid var(--primary-color, #03a9f4); outline-offset:1px; }
  .pebs-wg .pebs-wg-knopf.pebs-wg-knopf[disabled] { opacity:.55; cursor:progress; }
  .pebs-wg .pebs-wg-knopf.pebs-wg-knopf.pebs-wg-ok { color:var(--success-color, #43a047); border-color:currentColor; }
  .pebs-wg .pebs-wg-knopf.pebs-wg-knopf.pebs-wg-fehler { color:var(--error-color, #db4437); border-color:currentColor; white-space:normal; }
  .pebs-wg .pebs-wg-knopf.pebs-wg-knopf.pebs-wg-leise { color:var(--secondary-text-color, #727272); }
  .pebs-wg.pebs-wg-kompakt { margin:6px 0 0; gap:4px; }
  .pebs-wg.pebs-wg-kompakt .pebs-wg-knopf.pebs-wg-knopf { min-height:26px; padding:2px 9px; font-size:.78rem; }
  .pebs-wg.pebs-wg-kompakt .pebs-wg-knopf.pebs-wg-knopf ha-icon { --mdc-icon-size:16px; width:16px; height:16px; }
  .pebs-wg .pebs-wg-unten { flex-basis:100%; min-width:0; display:flex; flex-direction:column; gap:6px; }
  .pebs-wg .pebs-wg-unten:empty { display:none; }
  .pebs-wg .pebs-wg-angelegt { display:flex; align-items:center; gap:6px; font-size:.82rem; color:var(--secondary-text-color, #727272); }
  .pebs-wg .pebs-wg-angelegt ha-icon { --mdc-icon-size:16px; width:16px; height:16px; display:inline-flex; flex:none; margin:0; color:var(--success-color, #43a047); }
  .pebs-wg .pebs-wg-angelegt a { color:var(--primary-color, #03a9f4); cursor:pointer; text-decoration:none; }
  .pebs-wg .pebs-wg-klein { font-size:.78rem; line-height:1.35; color:var(--secondary-text-color, #727272); }
  .pebs-wg .pebs-wg-form { display:flex; flex-direction:column; gap:6px; padding:8px; border:1px solid var(--divider-color, #ddd); border-radius:10px; }
  .pebs-wg .pebs-wg-form textarea { box-sizing:border-box; width:100%; min-height:54px; resize:vertical; margin:0; font:inherit; font-size:.9rem;
    padding:6px 8px; border-radius:8px; border:1px solid var(--divider-color, #ddd); background:var(--card-background-color, #fff); color:var(--primary-text-color, #212121); }
  .pebs-wg .pebs-wg-form select { box-sizing:border-box; max-width:100%; margin:0; font:inherit; font-size:.85rem; padding:4px 6px; border-radius:8px;
    border:1px solid var(--divider-color, #ddd); background:var(--card-background-color, #fff); color:var(--primary-text-color, #212121); }
  .pebs-wg .pebs-wg-zeile { display:flex; flex-wrap:wrap; align-items:center; gap:6px; }
  .pebs-wg .pebs-wg-auftrag { border:1px solid var(--divider-color, #ddd); border-radius:10px; padding:6px 10px; font-size:.88rem; line-height:1.4; }
  .pebs-wg .pebs-wg-auftrag.pebs-wg-neu { border-color:var(--success-color, #43a047); }
  .pebs-wg .pebs-wg-q, .pebs-wg .pebs-wg-a { display:flex; align-items:flex-start; gap:8px; }
  .pebs-wg .pebs-wg-q > div, .pebs-wg .pebs-wg-a > div { min-width:0; flex:1; }
  .pebs-wg .pebs-wg-a { margin-top:6px; padding-top:6px; border-top:1px dashed var(--divider-color, #ddd); }
  .pebs-wg .pebs-wg-q > ha-icon, .pebs-wg .pebs-wg-a > ha-icon { --mdc-icon-size:18px; width:18px; height:18px; display:inline-flex; flex:none; margin:1px 0 0; color:var(--secondary-text-color, #727272); }
  .pebs-wg .pebs-wg-a > ha-icon { color:var(--primary-color, #03a9f4); }
  .pebs-wg .pebs-wg-text { white-space:pre-line; overflow-wrap:anywhere; }
  .pebs-wg .pebs-wg-auftrag .pebs-wg-zeile { margin-top:4px; }
  .pebs-wg .pebs-wg-auftrag .pebs-wg-form.pebs-wg-antwort { margin-top:6px; }
  .pebs-wg .pebs-wg-erl { display:flex; flex-wrap:wrap; align-items:center; gap:6px; margin-top:6px; padding:4px 8px; border-radius:8px;
    font-size:.85rem; line-height:1.35; background:rgba(67, 160, 71, .1); }
  .pebs-wg .pebs-wg-erl > span { flex:1; min-width:160px; overflow-wrap:anywhere; }
  .pebs-wg .pebs-wg-erl > ha-icon { --mdc-icon-size:18px; width:18px; height:18px; display:inline-flex; flex:none; margin:0; color:var(--success-color, #43a047); }
  .pebs-wg .pebs-wg-erl.pebs-wg-erl-fehler { background:rgba(219, 68, 55, .08); }
  .pebs-wg .pebs-wg-erl.pebs-wg-erl-fehler > ha-icon { color:var(--error-color, #db4437); }
  .pebs-wg .pebs-wg-erl.pebs-wg-erl-zurueck { background:transparent; padding-left:0; color:var(--secondary-text-color, #727272); }
  .pebs-wg .pebs-wg-erl.pebs-wg-erl-zurueck > ha-icon { color:inherit; }
  @media print { .pebs-wg { display:none !important; } }`;
// ------------------------------------------------------------------ Ende „Weitergeben“

// ------------------------------------------------------------------ Verbund (gleich in allen peBs-Karten)
// peBs-Verbund: Unter jedem Eintrag (Meldung, Hinweis, Aufgabe, Frage …) steht eingeklappt eine Kurzzeile „Dazu in
// anderen Integrationen: …“ – was die Zentrale im peBs Assistenten (Dienst zusammenhang, ab Assistent 1.69.0) zu
// diesem Eintrag in den anderen peBs-Integrationen findet: dieselbe Sache dort (mit Stand), Buchungen, Bestellungen,
// Dokumente, Mails, Claude-Fragen und Aufgaben. Antippen klappt alles auf, „Öffnen“ springt zum Eintrag. Wurde
// dieselbe Sache woanders erledigt, steht darunter „Erledigt in … am …“. Ohne die Zentrale fehlt die Zeile; findet
// sie nichts, auch.
// Karte: PebsVerbund.html(karte, { herkunft, id, schluessel, bezuege }) gibt die Zeile als HTML zurück – herkunft =
// Domain der Integration, id = Kennung des Eintrags dort, schluessel = Schlüssel aus „Weitergeben“
// (PebsWeitergeben.schluessel, daran hängen Claude-Fragen und Aufgaben), bezuege = Liste „art:wert“ (buchung:…,
// vertrag:…, bestellnr:…, vertragsnr:…, paperless:…, mail:…; Beschreibung in docs/verbund.md im Repo
// peBs-ha-assistent). Die Kurzzeilen aller gezeigten Einträge holt der Baustein gesammelt mit einem Aufruf kurz nach
// dem Zeichnen (gemerkt PebsVerbund.MERKEN_MS), das Aufgeklappte beim Antippen. Er zeichnet nur seine eigene Zeile
// neu – die Karte muss dafür nichts tun. Klicks fängt er an this.shadowRoot ab (Erfassungsphase).
class PebsVerbund {
  static html(karte, e) {
    if (!karte || !e || !e.herkunft || !e.id || !PebsVerbund.da(karte)) return "";
    const k = PebsVerbund.schluessel(e);
    PebsVerbund.eintraege.set(k, {
      herkunft: String(e.herkunft), id: String(e.id), schluessel: e.schluessel ? String(e.schluessel) : "",
      bezuege: (Array.isArray(e.bezuege) ? e.bezuege : []).map(String).slice(0, 80),
    });
    PebsVerbund.binden(karte);
    PebsVerbund.planen(karte, k);
    return `<div class="pebs-vb" data-pebs-vb="${k}">${PebsVerbund.zeile(k)}</div>`;
  }

  static da(karte) {
    const s = karte && karte._hass && karte._hass.services;
    return !!(s && s.pebs_assistent && s.pebs_assistent.zusammenhang);
  }

  static schluessel(e) {
    const s = `${e.herkunft}|${e.id}`;
    let h = 0x811c9dc5;
    for (let i = 0; i < s.length; i += 1) {
      h ^= s.charCodeAt(i);
      h = Math.imul(h, 0x01000193) >>> 0;
    }
    return `v${h.toString(36)}`;
  }

  // Kurzzeile (zugeklappt) bzw. alles (aufgeklappt)
  static zeile(k) {
    const esc = PebsVerbund.esc;
    const r = PebsVerbund.cache.get(k);
    if (!r || !r.daten) return "";
    const d = r.daten;
    const erledigt = d.erledigt && d.erledigt.text
      ? `<div class="pebs-vb-erledigt"><ha-icon icon="mdi:check-circle-outline"></ha-icon><span>${esc(d.erledigt.text)}</span></div>` : "";
    if (!d.anzahl) return erledigt;
    const auf = PebsVerbund.offen.has(k);
    const kopf = `<div class="pebs-vb-kopf" data-pebs-vb-auf="${k}" role="button" tabindex="0" title="${auf ? "Zuklappen" : "Alles zeigen, was die anderen peBs-Integrationen dazu wissen"}">`
      + `<ha-icon icon="mdi:link-variant"></ha-icon><span><b>Dazu in anderen Integrationen:</b> ${esc(d.kurz || `${d.anzahl} Treffer`)}</span>`
      + `<ha-icon class="pebs-vb-pfeil" icon="mdi:chevron-${auf ? "up" : "down"}"></ha-icon></div>`;
    return kopf + erledigt + (auf ? `<div class="pebs-vb-inhalt">${PebsVerbund.voll(k)}</div>` : "");
  }

  static voll(k) {
    const esc = PebsVerbund.esc;
    const r = PebsVerbund.cache.get(k);
    const v = r && r.voll;
    if (!v) return `<div class="pebs-vb-klein">${r && r.vollFehler ? esc(r.vollFehler) : "Wird geladen …"}</div>`;
    const gruppen = v.gruppen || [];
    if (!gruppen.length) return `<div class="pebs-vb-klein">Nichts mehr gefunden.</div>`;
    return gruppen.map((g) => `<div class="pebs-vb-gruppe"><div class="pebs-vb-gname">${g.icon ? `<ha-icon icon="${esc(g.icon)}"></ha-icon>` : ""}${esc(g.name || g.domain || "")}</div>`
      + (g.treffer || []).map((t) => {
        const stand = t.status_text ? `<span class="pebs-vb-stand${t.status && t.status !== "offen" ? " zu" : ""}">${esc(t.status_text)}</span>` : "";
        const link = t.link && t.link.pfad ? `<a href="#" data-pebs-vb-link="${esc(t.link.pfad)}" title="Dort öffnen">Öffnen</a>` : "";
        return `<div class="pebs-vb-treffer"><div class="pebs-vb-titel">${esc(t.titel || "")}${stand}${link}</div>${t.text ? `<div class="pebs-vb-text">${esc(t.text)}</div>` : ""}</div>`;
      }).join("") + "</div>").join("");
  }

  // Kurzzeilen gesammelt holen: alle Einträge der Karte ohne frische Antwort mit einem Aufruf
  static planen(karte, k) {
    const r = PebsVerbund.cache.get(k);
    if (r && (r.laedt || Date.now() - r.zeit < PebsVerbund.MERKEN_MS)) return;
    PebsVerbund.wartend.add(k);
    PebsVerbund.karteZuletzt = karte;
    clearTimeout(PebsVerbund.uhr);
    PebsVerbund.uhr = setTimeout(() => PebsVerbund.laden(), 80);
  }

  static async laden() {
    const karte = PebsVerbund.karteZuletzt;
    const hass = karte && karte._hass;
    const keys = [...PebsVerbund.wartend].slice(0, 120);
    PebsVerbund.wartend.clear();
    if (!hass || typeof hass.callWS !== "function" || !keys.length) return;
    const liste = keys.map((k) => ({ ref: k, ...PebsVerbund.eintraege.get(k) })).filter((e) => e.herkunft);
    keys.forEach((k) => PebsVerbund.cache.set(k, { ...(PebsVerbund.cache.get(k) || {}), laedt: true, zeit: Date.now() }));
    let antwort = null;
    try {
      const w = await hass.callWS({ type: "call_service", domain: "pebs_assistent", service: "zusammenhang", service_data: { eintraege: liste }, return_response: true });
      antwort = (w && w.response && w.response.eintraege) || {};
    } catch (x) {
      antwort = {};
    }
    keys.forEach((k) => {
      const alt = PebsVerbund.cache.get(k) || {};
      PebsVerbund.cache.set(k, { ...alt, laedt: false, zeit: Date.now(), daten: antwort[k] || { anzahl: 0 }, voll: alt.voll && antwort[k] ? alt.voll : null });
      PebsVerbund.zeichnen(k);
    });
  }

  static async vollLaden(karte, k) {
    const hass = karte && karte._hass;
    const e = PebsVerbund.eintraege.get(k);
    if (!hass || !e) return;
    try {
      const w = await hass.callWS({ type: "call_service", domain: "pebs_assistent", service: "zusammenhang", service_data: { eintraege: [{ ref: k, ...e }], voll: true }, return_response: true });
      const d = w && w.response && w.response.eintraege && w.response.eintraege[k];
      const alt = PebsVerbund.cache.get(k) || {};
      PebsVerbund.cache.set(k, { ...alt, daten: d || alt.daten, voll: d || { gruppen: [] }, vollFehler: "", zeit: Date.now() });
    } catch (x) {
      const alt = PebsVerbund.cache.get(k) || {};
      PebsVerbund.cache.set(k, { ...alt, vollFehler: `Nicht geladen: ${x.message || x}` });
    }
    PebsVerbund.zeichnen(k);
  }

  // nur die eigene Zeile neu zeichnen – in allen Karten, die sie zeigen
  static zeichnen(k) {
    for (const karte of PebsVerbund.karten) {
      const w = karte.shadowRoot;
      if (!w || typeof w.querySelectorAll !== "function") continue;
      w.querySelectorAll(`[data-pebs-vb="${k}"]`).forEach((el) => { el.innerHTML = PebsVerbund.zeile(k); });
    }
  }

  static binden(karte) {
    PebsVerbund.karten.add(karte);
    const w = karte.shadowRoot;
    if (!w || typeof w.addEventListener !== "function") return;
    if (!w.__pebsVbBlatt) {
      try {
        w.__pebsVbBlatt = new CSSStyleSheet();
        w.__pebsVbBlatt.replaceSync(PebsVerbund.STIL);
      } catch (x) {
        w.__pebsVbBlatt = "ohne";
      }
    }
    if (w.__pebsVbBlatt !== "ohne" && Array.isArray(w.adoptedStyleSheets) && !w.adoptedStyleSheets.includes(w.__pebsVbBlatt)) {
      try {
        w.adoptedStyleSheets = [...w.adoptedStyleSheets, w.__pebsVbBlatt];
      } catch (x) {
        /* ohne eigenen Stil */
      }
    }
    if (w.__pebsVbAn) return;
    w.__pebsVbAn = true;
    const handeln = (ev) => {
      const t = ev.target && ev.target.closest ? ev.target : null;
      if (!t) return;
      const link = t.closest("[data-pebs-vb-link]");
      const auf = link ? null : t.closest("[data-pebs-vb-auf]");
      if (!link && !auf) return;
      if (ev.type === "keydown" && ev.key !== "Enter" && ev.key !== " ") return;
      ev.preventDefault();
      ev.stopPropagation();
      if (link) {
        PebsVerbund.navigieren(link.dataset.pebsVbLink);
        return;
      }
      const k = auf.dataset.pebsVbAuf;
      if (PebsVerbund.offen.has(k)) PebsVerbund.offen.delete(k);
      else {
        PebsVerbund.offen.add(k);
        const r = PebsVerbund.cache.get(k);
        if (!r || !r.voll) PebsVerbund.vollLaden(karte, k);
      }
      PebsVerbund.zeichnen(k);
    };
    w.addEventListener("click", handeln, true);
    w.addEventListener("keydown", handeln, true);
  }

  static navigieren(pfad) {
    if (!pfad) return;
    window.history.pushState(null, "", pfad);
    window.dispatchEvent(new CustomEvent("location-changed", { detail: { replace: false } }));
  }

  // nach einer eigenen Antwort (Erledigt, Ignorieren …): Kurzzeilen neu holen
  static vergessen() {
    PebsVerbund.cache.clear();
  }

  static esc(s) {
    return String(s === null || s === undefined ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  }
}
PebsVerbund.MERKEN_MS = 120000;
PebsVerbund.eintraege = new Map(); // Schlüssel → { herkunft, id, schluessel, bezuege }
PebsVerbund.cache = new Map(); // Schlüssel → { zeit, laedt, daten, voll, vollFehler }
PebsVerbund.offen = new Set();
PebsVerbund.wartend = new Set();
PebsVerbund.karten = new Set();
PebsVerbund.karteZuletzt = null;
PebsVerbund.uhr = null;
PebsVerbund.STIL = `.pebs-vb { margin:6px 0 0; font-size:.85rem; line-height:1.35; }
  .pebs-vb:empty { display:none; }
  .pebs-vb .pebs-vb-kopf { display:flex; align-items:flex-start; gap:6px; padding:5px 8px; border-radius:8px; cursor:pointer;
    border:1px dashed var(--divider-color, #ddd); color:var(--secondary-text-color, #727272); -webkit-user-select:none; user-select:none; }
  .pebs-vb .pebs-vb-kopf:hover { background:rgba(var(--rgb-primary-color, 3, 169, 244), .06); }
  .pebs-vb .pebs-vb-kopf:focus-visible { outline:2px solid var(--primary-color, #03a9f4); outline-offset:1px; }
  .pebs-vb .pebs-vb-kopf b { color:var(--primary-text-color, #212121); font-weight:600; }
  .pebs-vb .pebs-vb-kopf > span { flex:1; min-width:0; overflow-wrap:anywhere; }
  .pebs-vb ha-icon { --mdc-icon-size:16px; width:16px; height:16px; display:inline-flex; flex:none; margin:1px 0 0; }
  .pebs-vb .pebs-vb-kopf > ha-icon:first-child { color:var(--primary-color, #03a9f4); }
  .pebs-vb .pebs-vb-erledigt { display:flex; align-items:center; gap:6px; margin:4px 2px 0; color:var(--success-color, #43a047); font-size:.82rem; }
  .pebs-vb .pebs-vb-inhalt { margin:4px 0 0 10px; padding-left:10px; border-left:2px solid var(--divider-color, #ddd); display:flex; flex-direction:column; gap:8px; }
  .pebs-vb .pebs-vb-gname { display:flex; align-items:center; gap:5px; font-weight:600; font-size:.8rem; color:var(--secondary-text-color, #727272);
    text-transform:none; margin-bottom:2px; }
  .pebs-vb .pebs-vb-treffer { padding:3px 0; }
  .pebs-vb .pebs-vb-titel { display:flex; flex-wrap:wrap; align-items:baseline; gap:6px; color:var(--primary-text-color, #212121); overflow-wrap:anywhere; }
  .pebs-vb .pebs-vb-titel a { color:var(--primary-color, #03a9f4); text-decoration:none; font-size:.8rem; cursor:pointer; }
  .pebs-vb .pebs-vb-text { font-size:.8rem; color:var(--secondary-text-color, #727272); white-space:pre-line; overflow-wrap:anywhere; }
  .pebs-vb .pebs-vb-stand { font-size:.72rem; padding:0 6px; border-radius:8px; border:1px solid var(--warning-color, #ffa600); color:var(--warning-color, #ffa600); }
  .pebs-vb .pebs-vb-stand.zu { border-color:var(--success-color, #43a047); color:var(--success-color, #43a047); }
  .pebs-vb .pebs-vb-klein { font-size:.8rem; color:var(--secondary-text-color, #727272); }
  @media print { .pebs-vb { display:none !important; } }`;
// ------------------------------------------------------------------ Ende „Verbund“

class PebsAssistentKarte extends HTMLElement {
  // Rückmeldung beim Speichern (Knopf blinkt, dann ✓ oder ✗)
  get _sp() {
    if (!this.__sp) this.__sp = new PebsSpeichern(this.shadowRoot);
    return this.__sp;
  }

  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._mk = new PebsMarkieren(this.shadowRoot);
    PebsLeeren.anbinden(this.shadowRoot); // ✕ zum Leeren in allen Eingabe- und Suchfeldern
    PebsAz.anbinden(this.shadowRoot); // Auswahllisten von A bis Z
    PebsAktualisieren.anbinden(this.shadowRoot); // animierte Aktualisieren-Knöpfe
    this._tab = null;
    this._filter = "alle";
    this._rechnungsGruppe = "alle"; // Unterauswahl im Filter „Rechnungen“
    this._suche = "";
    this._offen = null; // geöffnetes Dokument
    this._stapel = []; // ausgewählte Seiten vor dem Hochladen
    this._zusammen = true;
    this._titel = "";
    this._fortschritt = [];
    this._signiert = new Map();
    this._erledigtAuf = false;
    this._ploAuf = false; // ab 1.105.0: „Paperless aufräumen“ aufgeklappt, obwohl nichts Dringendes offen ist
    this._spaeterAuf = false; // ab 1.61.0: Bereich „Zurückgestellt“ unter „Zu tun“
    this._spaeterForm = null; // ab 1.61.0: offene Tag-Auswahl für „später …“ ({key, tag, zurueck})
    this._statusZurueck = null; // ab 1.59.0: was „Rückgängig“ in der Meldung zurücksetzt ({daten, text})
    this._rfAuf = false; // „Beantwortete Rückfragen“ in „Zu tun“ aufgeklappt
    this._aufAufgabe = null; // in „Zu tun“ aufgeklappte Zeile (Eintrag:Aufgabe bzw. Eintrag:rueckfrage)
    this._ablesenAuf = ""; // Dokument, dessen „Was steht drauf?“ gerade geändert wird
    this._entwurf = {}; // angefangene Rückfragen je Dokument {text, wann}
    this._neuGezeigt = new Map(); // Rückfrage → Dokument: Antworten, die beim Öffnen neu waren (bleiben markiert, bis es wieder zu ist)
    this._d = null;
    this._fehler = null;
    this._kontext = null; // Sprung aus einer anderen peBs-Karte (?pebs=…): {art, ziel, gruppe, titel, zurueck, …}
    this._ents = null; // Entscheidungen anderer Integrationen: [{domain, name, gruppen, fehler}]
    this._entsZeit = 0;
    this._form = {}; // Eingaben je Eintrag (Schlüssel domain|gruppe|id)
    this._formAuf = null; // Eintrag mit offenem Formular
    this._formAktion = null;
    this._entsFrage = null; // Rückfrage der Integration (z. B. km-Stand): {key, aktion, text, werte}
    this._bestaetigen = null; // „key|aktion“, das noch bestätigt werden muss
    this._verworfenAuf = new Set();
    this._entDetails = new Map(); // Details je Eintrag von Hand auf- (true) oder zugeklappt (false)
    this._entAnsicht = this._entAnsichtLesen(); // je Bereich: {auf, details} – im Browser gemerkt
    this._schmal = this._merkLesen(BREITE_SPEICHER) === "schmal"; // ab 1.108.0: sonst volle Breite des Geräts
    this._belegTeil = this._belegTeilSauber(this._merkLesen(BELEG_TEIL_SPEICHER)); // ab 1.108.0: Teiler zwischen Beleg und Formular
    this._dubAnsicht = new Map(); // Dubletten-Frage: beide Dokumente von Hand ein- oder ausgeblendet (ab 1.89.0)
    this._dubAlle = new Set(); // Meldungen „war eine Dublette“, bei denen alle eingeblendet sind: "dub" (eigene), "ent" (andere Integrationen) – ab 1.107.0
    this._entDokAuf = new Set(); // Einträge mit „Dokument anzeigen“ (mit offenem Formular immer)
    this._entDoks = new Map(); // Adresse des Dokuments → {el, pdf, zoom, seiten, bis, …} (bleibt beim Neuzeichnen)
    this._belegZeilen = new Map(); // ab 1.106.0 Belegformular: Schlüssel → Zeilen [{zid, basis, weg}]
    this._belegDok = new Map(); // Dokument → {laedt} | {form} | {fehler} („Beleg bearbeiten“ im Dokument)
    this._belegListen = null; // Auswahllisten von peBs Einkäufe (Kategorien, Personen, Zahlungsvermerke)
    this._belegBusy = null;
    this._belegFrage = null;
    this._belegAuf = new Set(); // Einträge unter „Zu entscheiden“, deren Formular du aufgeklappt hast
    // ab 1.109.0 stehen alle Formulare zugeklappt da (Wunsch des Nutzers: sonst wischt er beim Rollen über die Felder);
    // sichtbar ist nur, was fehlt – „Beleg prüfen“ klappt auf.
    this._belegSuche = new Map(); // ab 1.53: „Beleg suchen“ je Eintrag bzw. Zeile → {laedt} | {treffer, gesucht, hinweis, mehr} | {fehler}
    this._hochZiel = null; // Upload für einen Eintrag (z. B. Beleg zu einer Tankzahlung): {ziel, titel}
    this._abschlussFrage = null; // offene Aufgaben beim Abschließen: {dok, art: "abschliessen" | "einsortieren-abschliessen"}
    this._anderOrdner = null; // Dokument, bei dem „Anderer Ordner / Name“ aufgeklappt ist
    this._ordner = null; // vorhandene Ordner unter der Ablage: {liste, gekuerzt, fehler, zeit, laedt}
    this._ebenZu = new Set(); // eben abgeschlossene Dokumente bleiben sichtbar, bis sie zugeklappt werden
    this._sammel = false; // „Alle einsortieren“ aufgeklappt
    this._sammelAus = new Set(); // dort abgewählt
    this._sammelAbschliessen = true;
    this._nichts = false; // ab 1.65.0: „Alle mit „nichts zu tun“ abschließen“ aufgeklappt
    this._nichtsAus = new Set(); // dort abgewählt
    this._nichtsZurueck = null; // Kennungen, die „Rückgängig“ in der Meldung danach wieder in die Liste holt
    this._mailFilter = "alle"; // Reiter E-Mails
    this._mailSuche = "";
    this._mailAnzahl = 50;
    this._mailListe = null; // {mails, gesamt, zahlen, postfach, labels}
    this._mailAuf = null; // aufgeklappte Mail
    this._mailText = new Map(); // ganzer Text je Mail (nach „Ganzen Text anzeigen“)
    this._zMailText = new Map(); // ab 1.62: Text je Mail für die Anzeige an der Zahlung → {laedt} | {text} | {fehler}
    this._giro = new Map(); // ab 1.98: offener GiroCode je Eintrag → {laedt, daten, fehler, eingabe_fehler, eintippen}
    this._mailWahl = {}; // Zuordnen/Ablegen je Mail: {ziel, anhaenge: Set, mail_pdf, label, archivieren}
    this._mailEntfernen = null;
    this._mailFrage = null; // Rückfrage vor Erledigt (mit offenen Aufgaben), Löschen, Spam: {id, art} – id "*" = alle in der Liste
    this._labels = null; // Gmail-Labels, falls die Mail-Liste noch nicht geladen ist (Mail in „Zu tun“ aufgeklappt)
    this._aehnlich = null; // „Ähnliche Mails“ einer Mail: {mail, art, postfach, laedt, daten, fehler, aus: Set, frage}
    // ab 1.75.0: „Alle in dieser Auswahl bearbeiten“ (Suche und Filter im Reiter E-Mails) aufgeklappt –
    // {aus: Set (abgewählt), frage, gmail (auch im ganzen Gmail-Konto), gmailDaten, gmailLaedt, gmailFehler, gmailSuche, gmailNr}
    // ab 1.80.0: Mails in der Liste ankreuzen – {ids: Set, auf (ablegen | mehr | ""), frage, abhaken, erledigt}
    this._mMark = { ids: new Set(), auf: "", frage: null, abhaken: true, erledigt: false };
    this._dMark = { ids: new Set(), auf: "", frage: null, abhaken: true, abschliessen: true }; // Dokumente (ab 1.82.0)
    this._dMarkZurueck = null; // „Rückgängig“ in der Meldung danach: {dienst, daten, text}
    this._mMarkZurueck = null; // „Rückgängig“ in der Meldung danach: {ids, aktion, text}
    this._nas = {}; // Berichte // Berichte der NAS je Mail: {laedt} | {liste} | {fehler}
    this._nasFrage = null; // Rückfrage vor dem Schalten eines NAS-Berichts: {mail, id, aktion}
    this._rezeptForm = null; // Rezept eintragen bzw. ändern: {id ("neu" oder r…), werte}
    this._rezeptEntfernen = null; // Rezept, bei dem „Entfernen“ noch bestätigt werden muss
    this._rezepteFertigAuf = false; // „Eingelöst“ im Reiter Rezepte aufgeklappt
    this._zAuf = new Set(); // aufgeklappte Gruppen im Reiter Zahlungen (Lastschriften, Bezahlt & archiviert)
    this._zDoppeltWahl = null; // ab 1.63: Zahlung, an der „Doppelt – zu welcher Zahlung?“ offen ist
    this._zuTunAnsicht = null; // „frist“ | „eingang“, eben umgeschaltet – sonst die Standardansicht des Benutzers
    this._neuSeit = null; // Blick auf „Zu tun“: Grenze für „neu“ (ms), fest, bis der Blick endet
    this._neuUhr = null; // nach NEU_GESEHEN_S Sekunden Liste: als angesehen merken
    this._standardBis = 0; // „Als Standard“ bleibt nach dem Speichern kurz stehen (Rückmeldung am Knopf)
    this._geladenUm = 0;
  }

  static getStubConfig() { return {}; }

  setConfig(config) {
    this._config = config || {};
    if (this._config.tab && TABS.some((t) => t[0] === this._config.tab)) this._tab = this._config.tab;
  }

  /* Nur ein Reiter (Option nur_tab, z. B. custom:pebs-zahlungen-karte im Dashboard Finanzen): ohne Reiterleiste,
     Hochladen und allgemeine Hinweise. */
  _nurTab() { return !!this._config?.nur_tab && TABS.some((t) => t[0] === this._config.tab); }

  getCardSize() { return 10; }

  set hass(hass) {
    const erst = !this._hass;
    this._hass = hass;
    const dunkel = !!hass.themes?.darkMode;
    if (dunkel !== this._dunkel) { this._dunkel = dunkel; if (this._d) this._render(); }
    if (this._plo?.isConnected) this._plo.hass = hass;
    if (erst) { this._laden(); this._abonnieren(); }
  }

  connectedCallback() {
    if (this._hass) this._abonnieren();
    if (!this._ortHoerer) this._ortHoerer = () => setTimeout(() => this._kontextLesen(), 0);
    window.addEventListener("location-changed", this._ortHoerer);
    window.addEventListener("popstate", this._ortHoerer);
    // Wer selbst wischt, tippt oder eine Taste drückt, während ein Element nach oben gleitet, hat Vorrang
    if (!this._gleitenStopp) this._gleitenStopp = (e) => { if (e.isTrusted && this._ziel && Date.now() - this._ziel.seit > 50) this._ziel = null; };
    for (const art of GLEITEN_STOPP) window.addEventListener(art, this._gleitenStopp, { capture: true, passive: true });
    // „Zu tun“: App im Hintergrund beendet den Blick auf die Liste, zurück beginnt ein neuer (Markierung „neu“)
    if (!this._sichtbar) this._sichtbar = () => { if (document.visibilityState === "hidden") this._besuchEnde(); else this._zuTunWieder(); };
    document.addEventListener("visibilitychange", this._sichtbar);
    this._kontextLesen();
    this._zuTunWieder();
  }

  disconnectedCallback() {
    this._besuchEnde();
    for (const c of this._entDoks?.values() || []) this._entDokWeg(c);
    this._entDoks?.clear();
    if (this._sichtbar) document.removeEventListener("visibilitychange", this._sichtbar);
    if (this._abo) { Promise.resolve(this._abo).then((ab) => ab && ab()).catch(() => {}); this._abo = null; }
    if (this._ortHoerer) {
      window.removeEventListener("location-changed", this._ortHoerer);
      window.removeEventListener("popstate", this._ortHoerer);
    }
    if (this._gleitenStopp) for (const art of GLEITEN_STOPP) window.removeEventListener(art, this._gleitenStopp, { capture: true });
  }

  /* Adresse mit ?pebs=… (Sprung aus einer anderen peBs-Karte): worum es geht und wohin „zurück“ führt. */
  _kontextLesen() {
    const q = new URLSearchParams(location.search);
    // ab 1.105.0: Sprung zu „Paperless aufräumen“ (?pebs=paperless bzw. ein Hinweis der Paperless-Ordnung)
    const plo = q.get(PARAM) === "paperless" || (q.get("pebs_hinweis") || "").startsWith("ordnung_") ? location.pathname + location.search : "";
    if (plo && plo !== this._ploSprung && !this._nurTab()) {
      this._ploAuf = true;
      this._tab = "zu_tun";
      this._zielSetzen('[data-anker="plo"]', "oben", 4000);
      if (this._hass) this._render();
    }
    this._ploSprung = plo;
    const art = q.get(PARAM);
    const gueltig = ["hochladen", "entscheiden", "dokument"].includes(art);
    const schluessel = gueltig ? location.pathname + location.search : "";
    if ((this._kontext?.schluessel || "") === schluessel) return;
    if (!gueltig) {
      this._kontext = null;
      if (this._hass) this._render();
      return;
    }
    const zurueck = q.get("pebs_zurueck") || "";
    const kurz = (k, n) => String(q.get(k) || "").slice(0, n);
    this._kontext = {
      art, schluessel, ziel: kurz("pebs_ziel", 40), gruppe: kurz("pebs_gruppe", 40), titel: kurz("pebs_titel", 120),
      zurueck: pfadOk(zurueck) ? zurueck : "", zurueckText: kurz("pebs_zurueck_text", 80), herkunft: kurz("pebs_herkunft", 120), alle: false,
      dok: kurz("pebs_dok", 40),
    };
    if (art === "dokument" && q.get("pebs_beleg") && this._kontext.dok && this._hass) setTimeout(() => { if (!this._belegDok.has(this._kontext?.dok)) this._belegHolen(this._kontext.dok); }, 600); // ab 1.106.0
    this._hochZiel = null;
    const mit = window.pebsAssistent?._mitgegeben;
    if (art === "hochladen" && mit?.dateien?.length && Date.now() - mit.zeit < 60000) {
      window.pebsAssistent._mitgegeben = null;
      this._dateienDazu(mit.dateien);
    }
    if (art === "entscheiden") {
      this._tab = "zu_tun";
      this._formAuf = null;
      this._entsLaden(true);
    }
    const alsMail = art === "dokument" && /^m/.test(this._kontext.dok); // ab 1.90.0: Rechnung nur in einer Mail
    if (alsMail) {
      Object.assign(this, { _tab: "mails", _mailFilter: "alle", _mailSuche: "", _mSammel: null, _mailAuf: this._kontext.dok, _aufAufgabe: null });
      if (this._hass) this._mailZeigen(this._kontext.dok);
    } else if (art === "dokument") { // das Dokument aufklappen (etwa die Rechnung zu einer Buchung)
      this._tab = "dokumente";
      this._filter = "alle";
      this._suche = "";
      this._offen = this._kontext.dok;
      if (this._offen) this._antwortenGelesen(this._offen);
    }
    if (this._hass) {
      this._zielSetzen(art === "dokument" && this._kontext.dok
        ? `[data-anker="${alsMail ? "mail" : "dok"}:${CSS.escape(this._kontext.dok)}"]` : '[data-anker="kontext"]', "oben", 4000);
      this._render();
    }
  }

  async _abonnieren() {
    if (this._abo || !this._hass?.connection?.subscribeMessage) return;
    this._abo = this._hass.connection.subscribeMessage(() => this._ladenBald(), { type: `${DOMAIN}/abonnieren` }).catch(() => null);
  }

  _ladenBald() { clearTimeout(this._lt); this._lt = setTimeout(() => this._laden(), 400); }

  async _laden() {
    if (!this._hass) return;
    try {
      this._d = await this._hass.callWS({ type: `${DOMAIN}/daten` });
      this._fehler = null;
      this._geladenUm = Date.now();
    } catch (err) {
      this._fehler = err?.message || String(err);
    }
    if (!this._tab) this._tab = this._offeneAufgaben().length || this._rueckfragen().oben.length ? "zu_tun" : "dokumente";
    if (this._tab === "mails") await this._mailsLaden(this._kontext?.art === "dokument" && this._mailAuf === this._kontext.dok ? this._mailAuf : null);
    // Hat eine Weitergabe etwas ergeben (z. B. Tankung vorgeschlagen), die Entscheidungen gleich neu holen
    const sig = JSON.stringify(this._dokumente().map((d) => [d.id, d.status, (d.weitergaben || []).map((w) => w.status)]));
    if (!this._nurTab()) this._entsLaden(sig !== this._weiterSig && this._weiterSig !== undefined);
    if (!this._nurTab()) this._kostenLaden();
    this._weiterSig = sig;
    // Steht das Dokument jetzt unter einer anderen Aufgabe, gleitet es dorthin mit
    if (this._aufNachziehen()) this._zielSetzen(`[data-anker="block:${CSS.escape(this._aufAufgabe)}"]`);
    this._renderSchonend();
  }

  /* Nicht neu zeichnen, während in ein Feld der Karte getippt wird – sonst gingen Eingaben verloren. Ausnahme ab 1.75.0:
     Suchfelder (data-feld-bleibt) bleiben beim Neuzeichnen stehen (_einsetzen) – dort darf die Liste darunter neu. */
  _renderSchonend() {
    const aktiv = this.shadowRoot.activeElement;
    if (aktiv && aktiv === this._plo && ["INPUT", "TEXTAREA", "SELECT"].includes(aktiv.shadowRoot?.activeElement?.tagName)) {
      this._spaeter = true; // ab 1.105.0: in „Paperless aufräumen“ wird gerade getippt
      aktiv.shadowRoot.activeElement.addEventListener("blur", () => setTimeout(() => this._renderSchonend(), 300), { once: true });
      return;
    }
    if (aktiv && ["INPUT", "TEXTAREA", "SELECT"].includes(aktiv.tagName) && aktiv.type !== "checkbox" && !aktiv.dataset?.feldBleibt) {
      this._spaeter = true;
      return;
    }
    this._render();
  }

  // ------------------------------------------------------------------ Ruhig bleiben beim Neuzeichnen
  // Die Karte zeichnet mit innerHTML neu. Dabei verliert der Browser seinen Halt (Scroll-Verankerung) und den Fokus:
  // Klappt weiter oben etwas zu oder erscheint oben eine Meldung, verrutscht sonst alles. Deshalb merkt sich _render(),
  // was gerade angetippt wurde bzw. oben im Bild steht (Elemente mit data-anker), und rückt es vor dem nächsten Bild
  // wieder an dieselbe Stelle – noch bevor etwas zu sehen ist. Ein gerade geöffnetes Element (_zielSetzen) rollt danach
  // nur so weit ins Bild, dass sein Anfang zu sehen ist (PebsPosition.zeigen) – an den oberen Rand („oben“) nur bei
  // Sprüngen aus einer anderen Karte und (ab 1.58.1) bei den Sprung-Links der Karte selbst (Übersicht „Hier:“ in Zu
  // tun, „(N neu)“, „neue Antwort von Claude“). Bei „Bewegung reduzieren“ (Bedienungshilfen) springt es ohne Gleiten.

  /* Selektor, über den sich das Element nach dem Neuzeichnen wiederfindet: data-anker oder Aktion und Kennungen. */
  _merkmal(el) {
    const d = el?.dataset;
    if (!d) return "";
    if (d.anker) return `[data-anker="${CSS.escape(d.anker)}"]`;
    if (!d.aktion) return "";
    const teile = ["aktion", "dok", "key", "wert", "auftrag", "nr", "ent", "aufgabe", "pfad"]
      .filter((k) => d[k] !== undefined).map((k) => `[data-${k}="${CSS.escape(d[k])}"]`);
    const klasse = el.classList?.[0] ? `.${CSS.escape(el.classList[0])}` : "";
    return `${el.localName}${klasse}${teile.join("")}`;
  }

  /* Das Element und seine Vorfahren mit data-anker samt Lage – in dieser Reihenfolge Halt nach dem Neuzeichnen. */
  _kette(el) {
    const aus = [];
    const dazu = (n) => {
      const sel = this._merkmal(n);
      if (sel && !aus.some((x) => x.sel === sel)) aus.push({ sel, top: n.getBoundingClientRect().top });
    };
    for (let n = el; n && n.nodeType === 1; n = n.parentElement) {
      if (n === el || n.dataset?.anker) dazu(n);
      // Ein Rahmen, den es nach dem Zuklappen nicht mehr gibt, nennt, was dann an seiner Stelle steht
      const ersatz = n.dataset?.ankerErsatz && this.shadowRoot.querySelector(`[data-anker="${CSS.escape(n.dataset.ankerErsatz)}"]`);
      if (ersatz) dazu(ersatz);
    }
    return aus;
  }

  /* Oberkante des sichtbaren Bereichs: unter der Kopfleiste (dieselbe Höhe wie scroll-margin-top der Anker). */
  _obenKante() {
    const el = this.shadowRoot.querySelector("[data-anker]");
    const m = el ? parseFloat(getComputedStyle(el).scrollMarginTop) : NaN;
    return Number.isFinite(m) && m > 0 ? m : 66;
  }

  /* Was steht oben im Bild? Das tiefste Element mit data-anker an der Oberkante – oder das erste darunter. */
  _obenAnker() {
    const oben = this._obenKante();
    const unten = window.innerHeight || document.documentElement.clientHeight || 0;
    let best = null;
    for (const el of this.shadowRoot.querySelectorAll("[data-anker]")) {
      if (best && !best.contains(el)) break;
      const r = el.getBoundingClientRect();
      if (!r.height || r.bottom <= oben) continue;
      if (r.top >= unten) break;
      best = el;
    }
    return best;
  }

  /* Vor dem Neuzeichnen: Halt merken. Steht noch einer aus (kein Bild seit dem letzten Neuzeichnen), gilt der weiter. */
  _ruhigVorher() {
    const klick = this._klick;
    this._klick = null;
    if (this._ruhe || !this.isConnected || !this.shadowRoot.querySelector("ha-card")) return;
    const liste = [];
    const dazu = (el) => {
      if (el?.isConnected) for (const x of this._kette(el)) if (!liste.some((y) => y.sel === x.sel)) liste.push(x);
    };
    const z = this._zielAktiv();
    if (z) dazu(this.shadowRoot.querySelector(z.sel)); // gleitet gerade nach oben: dort halten, dann weitergleiten
    if (klick) dazu(klick);
    dazu(this._obenAnker());
    const a = this.shadowRoot.activeElement;
    const fokus = a && !["input", "textarea", "select"].includes(a.localName) ? this._merkmal(a) : "";
    this._ruhe = { liste, fokus };
  }

  /* Nach dem Neuzeichnen, vor dem nächsten Bild (dann ist auch ha-card fertig): Halt anwenden, Fokus, Gleiten. */
  _ruhigNachher() {
    const r = this._ruhe;
    if (r?.geplant) return;
    if (r) r.geplant = true;
    if (!r && !this._zielAktiv()) return;
    requestAnimationFrame(() => {
      if (this._ruhe === r) this._ruhe = null;
      if (!this.isConnected) return;
      let d = 0;
      for (const x of r?.liste || []) {
        const b = this.shadowRoot.querySelector(x.sel)?.getBoundingClientRect();
        if (!b || (!b.height && !b.width)) continue;
        d = b.top - x.top;
        if (Math.abs(d) >= 1) this._scrollen(d);
        break;
      }
      // Den angetippten Knopf wieder auswählen – nur wenn der Fokus sonst verloren wäre
      const doc = document.activeElement;
      if (r?.fokus && !this.shadowRoot.activeElement && (!doc || doc === document.body)) {
        try { this.shadowRoot.querySelector(r.fokus)?.focus({ preventScroll: true }); } catch (_e) { /* nicht auswählbar */ }
      }
      const z = this._zielAktiv();
      if (z && (!z.los || Math.abs(d) >= 1)) {
        const el = this.shadowRoot.querySelector(z.sel);
        if (el) { z.los = true; this._hinGleiten(el, z.block); }
      }
    });
  }

  /* Element nach dem nächsten Neuzeichnen ins Bild bringen: „anfang“ = nur so weit, dass sein Anfang zu sehen ist,
     „oben“ = an den oberen Rand (nur bei Sprüngen aus einer anderen Karte und bei Sprung-Links wie „Hier: … Aufgaben“ –
     nie beim Auf- oder Zuklappen). */
  _zielSetzen(sel, block = "anfang", dauer = 1600) {
    this._ziel = { sel, block, seit: Date.now(), bis: Date.now() + dauer, los: false };
  }

  _zielAktiv() {
    const z = this._ziel;
    return z && Date.now() < z.bis ? z : null;
  }

  _hinGleiten(el, block = "anfang") {
    PebsPosition.zeigen(el, { oben: block === "oben" });
  }

  /* Den Bereich, in dem die Karte rollt (in Home Assistant meist die ganze Seite), ohne Animation verschieben. */
  _scrollen(dy) {
    let s = null;
    for (let n = this; n && !s;) {
      n = n.assignedSlot || n.parentElement || n.parentNode?.host || null;
      if (!n || n === document.body || n === document.documentElement) break;
      const oy = getComputedStyle(n).overflowY;
      if (["auto", "scroll", "overlay"].includes(oy) && n.scrollHeight > n.clientHeight + 1) s = n;
    }
    s = s || document.scrollingElement || document.documentElement;
    try { s.scrollBy({ top: dy, behavior: "instant" }); } catch (_e) { s.scrollTop += dy; }
  }

  async _dienst(name, daten = {}, antwort = true) {
    try {
      const r = await this._hass.callWS({ type: "call_service", domain: DOMAIN, service: name, service_data: daten, return_response: antwort });
      return antwort ? r?.response : r;
    } catch (err) {
      this._letzterFehler = `Fehler: ${err?.message || err}`;
      this._meldung(this._letzterFehler, true);
      return null;
    }
  }

  /* aktion: Knopf in der Meldung, z. B. {name: "zurueck-import", dok, text: "Rückgängig"} – dann bleibt sie länger stehen. */
  _meldung(text, fehler = false, aktion = null) {
    this._hinweis = { text, fehler, aktion };
    clearTimeout(this._ht);
    this._ht = setTimeout(() => { this._hinweis = null; this._renderSchonend(); }, aktion ? 15000 : 7000);
    this._renderSchonend();
  }

  // ------------------------------------------------------------------ Daten

  _dokumente() { return this._d?.dokumente || []; }

  /* Dokumente und Mails mit Aufgaben oder Rückfragen – alles, was unter „Zu tun“ stehen kann. */
  _eintraege() { return [...this._dokumente(), ...(this._d?.mails || [])]; }

  /* Alles, wozu es Rückfragen an Claude gibt: Dokumente, Mails und Fragen aus anderen peBs-Karten. */
  // Ohne „Von Hand zuordnen“ aus peBs Paperless-Ordnung (ab 1.44.0, Feld hand): das sind keine Fragen an Claude –
  // Ergebnis und Rückgängig stehen dort unter dem Befund.
  /* „Von Hand zuordnen“ (hand) und „Werte lesen“ (lesen, ab 1.48.0) gehören zu ihrer Integration, nicht in „Zu tun“. */
  _rfEintraege() { return [...this._eintraege(), ...(this._d?.fragen || []).map((f) => ({ ...f, frage: true, auftraege: (f.auftraege || []).filter((x) => !x.hand && !x.lesen && !x.auto) }))]; }

  /* Rückfrage noch nicht erledigt: Claude ist noch dran, die Antwort (bzw. „nicht beantwortet“) ist ungelesen – oder sie
     ist gerade aufgeklappt (dann bleibt sie stehen, bis sie wieder zu ist). */
  _rfAktuell(x, grenze) {
    if (RF_OFFEN.includes(x.status) || this._neuGezeigt.has(x.id)) return true;
    if (x.status === "beantwortet") return !x.gelesen;
    return x.status === "fehler" && !x.gelesen && String(x.erstellt || "") >= grenze;
  }

  /* „Zu tun“ › Rückfragen an Claude, je Eintrag eine Zeile mit der wichtigsten Rückfrage. oben: noch nicht erledigt –
     neue Antworten zuerst, dann nicht beantwortete, dann was Claude noch beantwortet. unten: alle Rückfragen erledigt,
     die letzte in den vergangenen 30 Tagen – neueste zuerst. */
  /* Rückfragen, die in der Zahl am Reiter stecken: neue Antworten und nicht beantwortete (nicht, was noch läuft) */
  _rfNeu() { return this._rueckfragen().oben.filter((e) => ["beantwortet", "fehler"].includes(e.x.status)); }

  /* Ab 1.95.0: woraus die Zahl der Fragen an Claude besteht – neue Antworten bzw. nicht beantwortet, in Arbeit */
  _rfTitel() {
    const neu = this._rfNeu().length, arbeit = this._rueckfragen().oben.length - neu;
    return [neu && `${neu} ${neu === 1 ? "Antwort" : "Antworten"} zu lesen`, arbeit && `${arbeit} in Arbeit bei Claude`].filter(Boolean).join(", ");
  }

  _rueckfragen() {
    const grenze = new Date(Date.now() - 30 * 86400000).toISOString();
    const rang = { beantwortet: 0, fehler: 1, laeuft: 2, faellig: 3, geplant: 4 };
    const oben = [];
    const unten = [];
    for (const d of this._rfEintraege()) {
      const alle = d.auftraege || [];
      if (!alle.length) continue;
      const aktuell = alle.filter((x) => this._rfAktuell(x, grenze)).sort((x, y) => (rang[x.status] ?? 9) - (rang[y.status] ?? 9));
      if (aktuell.length) { oben.push({ d, x: aktuell[0], zahl: aktuell.length }); continue; }
      const x = alle[alle.length - 1];
      const wann = String(x.beantwortet || x.beendet || x.erstellt || "");
      if (wann >= grenze) unten.push({ d, x, zahl: alle.length, wann });
    }
    const zuletzt = (e) => String(e.x.beantwortet || e.x.gestartet || e.x.erstellt || "");
    oben.sort((a, b) => (rang[a.x.status] ?? 9) - (rang[b.x.status] ?? 9) || zuletzt(b).localeCompare(zuletzt(a)));
    unten.sort((a, b) => b.wann.localeCompare(a.wann));
    return { oben, unten };
  }

  _offeneAufgaben() {
    const aus = [];
    // ohne zurückgestellte („später“, ab 1.61.0) – die stehen unter „Zurückgestellt“ (_spaeterAufgaben)
    for (const d of this._eintraege()) for (const a of d.aufgaben || []) if (!a.erledigt && !a.geloescht && !spaeterAktiv(a)) aus.push({ a, d });
    return aus.sort((x, y) => String(x.a.bis || "9999").localeCompare(String(y.a.bis || "9999")) || (x.a.stufe === "muss" ? -1 : 1));
  }

  /* Ab 1.61.0: zurückgestellte Aufgaben – nach dem Tag, an dem sie wiederkommen. */
  _spaeterAufgaben() {
    const aus = [];
    for (const d of this._eintraege()) for (const a of d.aufgaben || []) if (spaeterAktiv(a)) aus.push({ a, d });
    return aus.sort((x, y) => String(x.a.spaeter).localeCompare(String(y.a.spaeter)));
  }

  /* Erledigtes der letzten 30 Tage – von einem Dokument erst, wenn keine seiner Aufgaben mehr offen ist. Bis dahin
     bleibt es mit seinen erledigten Aufgaben bei der offenen (dort aufklappen). */
  _erledigteAufgaben() {
    const grenze = new Date(Date.now() - 30 * 86400000).toISOString();
    const aus = [];
    for (const d of this._eintraege()) {
      const alle = (d.aufgaben || []).filter((a) => !a.geloescht);
      if (alle.some((a) => !a.erledigt)) continue;
      for (const a of alle) if (String(a.erledigt) >= grenze) aus.push({ a, d });
    }
    return aus.sort((x, y) => String(y.a.erledigt).localeCompare(String(x.a.erledigt)));
  }

  // ------------------------------------------------------------------ „Zu tun“: Ansicht und „neu“ (ab 1.43.0)

  /* Gezeigte Ansicht: eben umgeschaltet, sonst die Standardansicht des Benutzers (Einstellungen bzw. „Als Standard“). */
  _ansicht() { return this._zuTunAnsicht || this._standardAnsicht(); }

  _standardAnsicht() { return this._d?.anzeige?.zu_tun === "eingang" ? "eingang" : "frist"; }

  /* Eingang einer Aufgabe – seit wann sie hier steht – in Millisekunden; 0 = unbekannt. */
  _eingang(a) { const t = Date.parse(a?.erstellt || ""); return Number.isFinite(t) ? t : 0; }

  /* Ab wann eine Aufgabe als neu gilt: während des Blicks auf die Liste fest, sonst bis wohin der Benutzer sie zuletzt
     angesehen hat (auf irgendeinem Gerät) – noch nie: die letzten 24 Stunden. */
  _neuGrenze() {
    if (this._neuSeit !== null) return this._neuSeit;
    const g = Date.parse(this._d?.anzeige?.gesehen || "");
    return Number.isFinite(g) ? g : Date.now() - NEU_ERSTMALS_H * 3600000;
  }

  _istNeu(a, grenze = this._neuGrenze()) { return !a.erledigt && !a.geloescht && !spaeterAktiv(a) && this._eingang(a) > grenze; }

  /* Der Blick auf die Liste beginnt (sie wird gezeigt, die Seite ist zu sehen): Grenze für „neu“ festhalten – die
     Markierungen bleiben, bis der Blick endet – und nach ein paar Sekunden merken, dass alles bis zum neuesten Eingang
     angesehen ist. */
  _besuchBeginnen() {
    this._neuSeit = this._neuGrenze();
    clearTimeout(this._neuUhr);
    this._neuUhr = setTimeout(() => this._gesehenMerken(), NEU_GESEHEN_S * 1000);
  }

  /* Anderer Reiter, Seite verlassen, App im Hintergrund: beim nächsten Blick gilt der neue Stand. */
  _besuchEnde() {
    clearTimeout(this._neuUhr);
    this._neuUhr = null;
    this._neuSeit = null;
  }

  /* Zurück auf der Seite bzw. in der App: Steht „Zu tun“ offen, beginnt ein neuer Blick – mit dem Stand der anderen
     Geräte, wenn die Daten älter als eine Minute sind. */
  _zuTunWieder() {
    if (!this._hass || !this._d || this._tab !== "zu_tun" || document.visibilityState === "hidden") return;
    this._besuchEnde();
    if (Date.now() - this._geladenUm > NEU_LADEN_S * 1000) this._laden(); else this._renderSchonend();
  }

  /* Die Liste war ein paar Sekunden zu sehen: bis zum neuesten Eingang als angesehen merken (je Benutzer, für alle
     Geräte). Was danach kommt, ist beim nächsten Blick neu; die Markierungen dieses Blicks bleiben stehen. */
  async _gesehenMerken() {
    this._neuUhr = null;
    if (this._tab !== "zu_tun" || this._neuSeit === null || !this.isConnected || document.visibilityState === "hidden" || !this._d || !this._hass) return;
    let bis = Date.parse(this._d.anzeige?.gesehen || "") || 0;
    let neuester = "";
    for (const { a } of this._offeneAufgaben()) {
      const t = this._eingang(a);
      if (t > bis) { bis = t; neuester = a.erstellt; }
    }
    if (!neuester) return;
    try {
      const r = await this._hass.callWS({ type: `${DOMAIN}/anzeige`, gesehen: neuester });
      if (r && this._d) this._d.anzeige = r;
    } catch (_e) { /* beim nächsten Blick wieder */ }
  }

  /* Wurde die Aufgabe erledigt (oder gelöscht), unter der ein Dokument in „Zu tun“ aufgeklappt ist, und hat das
     Dokument noch offene Aufgaben, bleibt es aufgeklappt – unter seiner nächsten offenen Aufgabe statt mit nach
     „Erledigt“ zu wandern. true = verschoben. */
  _aufNachziehen() {
    const k = this._aufAufgabe;
    if (!k || k.endsWith(`:${RF}`) || k.endsWith(`:${ZL}`)) return false; // aufgeklappte Rückfrage bzw. Zahlung: bleibt, wo sie ist
    const d = this._eintraege().find((x) => k.startsWith(`${x.id}:`));
    if (!d) return false;
    const a = (d.aufgaben || []).find((x) => String(x.id) === k.slice(String(d.id).length + 1));
    if (a && !a.erledigt && !a.geloescht && !spaeterAktiv(a)) return false; // zurückgestellt: wie erledigt weg
    const naechste = this._offeneAufgaben().find((x) => x.d.id === d.id);
    if (!naechste) return false;
    this._aufAufgabe = `${d.id}:${naechste.a.id}`;
    return true;
  }

  _titelVon(d) { return d.mail ? d.auswertung?.titel || d.betreff || "E-Mail" : d.auswertung?.titel || d.titel_eingabe || d.name; }

  /* Antworten von Claude zum Dokument, die noch keiner angesehen hat. mitOffen: auch die, die beim Aufklappen
     neu waren – sie bleiben markiert, bis das Dokument wieder zu ist. */
  _neueAntworten(d, mitOffen = true) {
    return (d.auftraege || []).filter((x) => x.status === "beantwortet" && (!x.gelesen || (mitOffen && this._neuGezeigt.has(x.id))));
  }

  _gefiltert() {
    const s = norm(this._suche.trim());
    return this._dokumente().filter((d) => {
      if (this._filter === "abgeschlossen") { if (!d.abgeschlossen) return false; }
      else if (d.abgeschlossen && !this._ebenZu.has(d.id) && !this._neueAntworten(d).length && !(s && this._filter === "alle")) return false;
      if (this._filter === "antworten" && !this._neueAntworten(d).length) return false;
      if (this._filter === "zu_tun" && !["muss", "sollte"].includes(d.handlung)) return false;
      if (this._filter === "rechnungen" && !(d.rechnung && (RECHNUNG_GRUPPEN.find((g) => g[0] === this._rechnungsGruppe) || RECHNUNG_GRUPPEN[0])[2](d.rechnung.stand))) return false;
      if (this._filter === "arbeit" && !IN_ARBEIT.includes(d.status)) return false;
      if (this._filter === "fehler" && !(d.status === "fehler" || d.warnung || d.ablage?.fehler)) return false;
      if (this._filter === "import" && !d.im_import) return false;
      if (!s) return true;
      const a = d.auswertung || {};
      return norm([d.name, a.titel, a.absender, a.art, a.zusammenfassung, a.fuer, d.person?.name, d.titel_eingabe, ...(d.aufgaben || []).map((x) => x.text)].join(" ")).includes(s);
    });
  }

  // ------------------------------------------------------------------ Zeichnen

  _render() {
    if (this._mk.halten(() => this._render())) return;
    this._ruhigVorher();
    this._spaeter = false;
    if (this._tab !== "zu_tun" && this._neuSeit !== null) this._besuchEnde(); // anderer Reiter: Blick auf „Zu tun“ vorbei
    const z = this._d?.zaehler || {};
    const nur = this._nurTab();
    const titel = this._config?.titel || (nur && this._tab === "zahlungen" ? "Zu überweisen" : "peBs Assistent");
    const offen = this._offeneAufgaben();
    let unter = "";
    if (this._d && nur && this._tab === "zahlungen") unter = this._zahlungenUnter();
    else if (this._d) {
      // ab 1.53: oben nur noch, was dringend ist oder in keinem Reiter steht – die Zahlen stehen an den Reitern
      // (Zu tun, Zahlungen, E-Mails …), die Aufteilung von „Zu tun“ oben in dessen Reiter (_zuTunUebersicht)
      const teile = [];
      const zu = this._d.zahlungen || {};
      if (zu.buchung_fehlt) teile.push(`<button class="link kopf-link" data-aktion="tab" data-wert="zahlungen" title="Anzeigen"><span class="rot">${zu.buchung_fehlt === 1 ? "1 Buchung fehlt" : `${zu.buchung_fehlt} Buchungen fehlen`}</span></button>`);
      if (z.naechste_frist) teile.push(`<span class="${(tageBis(z.naechste_frist) ?? 1) < 0 ? "rot" : ""}">nächste Frist ${datum(z.naechste_frist)}</span>`);
      if (z.antworten_neu) teile.push(`<button class="link gruen kopf-link" data-aktion="antworten" title="Anzeigen">${z.antworten_neu} ${z.antworten_neu === 1 ? "neue Antwort" : "neue Antworten"} von Claude</button>`);
      if (z.rezepte_bald) teile.push(`<button class="link kopf-link" data-aktion="tab" data-wert="rezepte" title="Anzeigen">${z.rezepte_bald} ${z.rezepte_bald === 1 ? "Rezept läuft" : "Rezepte laufen"} bald ab</button>`);
      if (z.rezepte_abgelaufen) teile.push(`<button class="link kopf-link" data-aktion="tab" data-wert="rezepte" title="Anzeigen"><span class="rot">${z.rezepte_abgelaufen} ${z.rezepte_abgelaufen === 1 ? "Rezept" : "Rezepte"} abgelaufen</span></button>`);
      if (this._d.einstellungen?.naechster_lauf) teile.push(`nächster Lauf ${zeit(this._d.einstellungen.naechster_lauf)}`);
      const uebertragung = (z.in_arbeit || 0) - (z.bei_paperless || 0);
      if (uebertragung > 0) teile.push(`${uebertragung} in Übertragung`);
      if (z.bei_paperless) teile.push(`${z.bei_paperless} bei Paperless`);
      if (z.wartet) teile.push(`${z.wartet} ${z.wartet === 1 ? "wartet" : "warten"} auf Auswertung`);
      if (z.fehler) teile.push(`<span class="rot">${z.fehler} mit Problem</span>`);
      unter = teile.join(" · ") || "Nichts Dringendes";
    }
    // Listen mit eigenem Rollbalken (data-rollen, z. B. „Alle einsortieren“) bleiben beim Neuzeichnen, wo sie waren
    const rollen = [...this.shadowRoot.querySelectorAll("[data-rollen]")].filter((el) => el.scrollTop > 0).map((el) => [el.dataset.rollen, el.scrollTop]);
    this._einsetzen(`
      <style>${this._css()}</style>
      <ha-card class="${this._schmal ? "schmal" : "voll"}">
        <div class="kopf" data-anker="kopf">
          <div><div class="titel"><ha-icon icon="${nur && this._tab === "zahlungen" ? "mdi:bank-transfer-out" : "mdi:file-document-check-outline"}"></ha-icon>${esc(titel)}</div><div class="unter">${unter}</div>${this._geladenUm ? `<div class="unter">${pebsStand(this._geladenUm)}</div>` : ""}</div>
          <div class="knoepfe"><button class="rund" data-aktion="breite" title="${this._schmal ? "Volle Breite des Geräts nutzen" : "Schmale Ansicht (höchstens 1100 Pixel breit)"}" aria-label="${this._schmal ? "Volle Breite" : "Schmale Ansicht"}"><ha-icon icon="${this._schmal ? "mdi:arrow-expand-horizontal" : "mdi:arrow-collapse-horizontal"}"></ha-icon></button><button class="rund" data-aktion="laden" data-pebs-ak title="Neu laden"><ha-icon icon="mdi:refresh"></ha-icon></button></div>
        </div>
        ${this._kontextHtml()}
        ${this._fehler ? `<div class="meldung fehler">${esc(this._fehler)}</div>` : ""}
        ${this._hinweis ? `<div class="meldung fluechtig ${this._hinweis.fehler ? "fehler" : ""}">${esc(this._hinweis.text)}${this._hinweis.aktion ? ` <button class="link meldung-knopf" data-aktion="${esc(this._hinweis.aktion.name)}" data-dok="${esc(this._hinweis.aktion.dok)}"><ha-icon icon="mdi:undo-variant"></ha-icon>${esc(this._hinweis.aktion.text)}</button>` : ""}</div>` : ""}
        ${this._d && !nur ? this._hilfeAllgemein() : ""}
        ${this._d && !nur && this._hochladenZeigen() ? this._hochladenHtml() : ""}
        ${this._d ? `${nur ? "" : `<div class="tabs" data-anker="tabs">${TABS.map(([k, n, i]) => {
          // „Zu tun“ zählt auch alle Fragen an Claude (ab 1.95.0 auch, solange Claude dran ist), bis die Antwort gesehen ist
          const zu = this._d.zahlungen || {};
          const zahl = k === "zu_tun" ? offen.length + this._entsOffen().length + this._rezepteZuTun().length + this._rueckfragen().oben.length + this._ploN() : k === "zahlungen" ? (zu.anzahl || 0) + (zu.zu_bestaetigen || 0) + (zu.buchung_fehlt || 0) + (zu.ohne_buchung || 0) : k === "dokumente" ? this._dokumente().filter((d) => !d.abgeschlossen).length : k === "mails" ? z.mails_neu || 0 : k === "rezepte" ? z.rezepte_offen || 0 : 0;
          const titelZahl = k === "zu_tun" ? this._zuTunTeile(offen).map((t) => t.text).join(", ") : k === "zahlungen" ? [zu.anzahl ? `${zu.anzahl} zu überweisen` : "", zu.zu_bestaetigen ? `${zu.zu_bestaetigen} zu bestätigen` : "", zu.buchung_fehlt ? `${zu.buchung_fehlt} als bezahlt markiert, Buchung fehlt` : "", zu.ohne_buchung ? `${zu.ohne_buchung} ohne Buchung` : ""].filter(Boolean).join(", ") : "";
          return `<button class="tab ${this._tab === k ? "an" : ""}" data-aktion="tab" data-wert="${k}"${titelZahl ? ` title="${esc(titelZahl)}"` : ""}><ha-icon icon="${i}"></ha-icon><span>${n}</span>${zahl ? `<span class="zahl">${zahl}</span>` : ""}</button>`;
        }).join("")}</div>`}
        <div class="inhalt">${this._hilfeTab(this._tab)}${this._tab === "zu_tun" ? this._zuTunHtml() : this._tab === "zahlungen" ? this._zahlungenHtml() : this._tab === "einstellungen" ? this._einstellungenHtml() : this._tab === "mails" ? this._mailsHtml() : this._tab === "rezepte" ? this._rezepteHtml() : this._tab === "steuer" ? this._steuerHtml() : this._dokumenteHtml()}</div>` : `<div class="leer">${this._fehler ? "" : "Lade …"}</div>`}
        <div class="fuss">peBs Assistent ${VERSION}${nur ? ` · <button class="link" data-aktion="assistent-oeffnen">Persönlichen Assistenten öffnen</button>` : ""}</div>
      </ha-card>`);
    for (const [k, top] of rollen) {
      const el = this.shadowRoot.querySelector(`[data-rollen="${CSS.escape(k)}"]`);
      if (el) el.scrollTop = top;
    }
    this._verdrahten();
    this._ruhigNachher();
  }

  /* Inhalt einsetzen (ab 1.75.0). Wird gerade in ein Suchfeld getippt (data-feld-bleibt), bleiben das Feld und seine
     Vorfahren stehen, und nur alles daneben wird ersetzt: Mit innerHTML verlor das Feld nach jedem Buchstaben den Fokus –
     auf Tablet und Handy schloss sich die Tastatur, und man musste für jeden Buchstaben neu hineintippen. Merkmale des
     neuen Felds und der Vorfahren werden übernommen, der getippte Text nicht. Passt der Aufbau nicht (z. B. anderer
     Reiter), wie bisher alles ersetzen. */
  _einsetzen(html) {
    const w = this.shadowRoot;
    const feld = w.activeElement;
    const name = feld?.localName === "input" ? feld.dataset.feldBleibt : "";
    let vorlage = null;
    let neu = null;
    if (name && feld.isConnected) {
      vorlage = document.createElement("template");
      vorlage.innerHTML = html;
      neu = vorlage.content.querySelector(`input[data-feld-bleibt="${CSS.escape(name)}"]`);
    }
    const kette = (el, wurzel) => { const k = []; for (let n = el; n && n !== wurzel; n = n.parentNode) k.unshift(n); return k; };
    const alt = neu ? kette(feld, w) : [];
    const ziel = neu ? kette(neu, vorlage.content) : [];
    if (!neu || !alt.length || alt.length !== ziel.length || alt.some((n, i) => n.localName !== ziel[i].localName)) {
      w.innerHTML = html;
      return;
    }
    let eltern = w;
    let neueEltern = vorlage.content;
    alt.forEach((bleibt, i) => {
      const ersatz = ziel[i];
      for (const n of [...eltern.childNodes]) if (n !== bleibt) n.remove();
      const kinder = [...neueEltern.childNodes];
      const stelle = kinder.indexOf(ersatz);
      for (const n of kinder.slice(0, stelle)) eltern.insertBefore(n, bleibt);
      for (const n of kinder.slice(stelle + 1)) eltern.appendChild(n);
      // Merkmale übernehmen – im Feld nicht „value“ (dort steht, was getippt wird); bei eigenen Elementen wie ha-card
      // nichts entfernen (sie setzen Merkmale auch selbst)
      const ohneWert = (a) => bleibt === feld && a === "value";
      if (!bleibt.localName.includes("-")) for (const a of [...bleibt.attributes]) if (!ersatz.hasAttribute(a.name) && !ohneWert(a.name)) bleibt.removeAttribute(a.name);
      for (const a of [...ersatz.attributes]) if (!ohneWert(a.name) && bleibt.getAttribute(a.name) !== a.value) bleibt.setAttribute(a.name, a.value);
      eltern = bleibt;
      neueEltern = ersatz;
    });
  }

  /* Nach einer Suche neu zeichnen: Das Feld bleibt dabei stehen (data-feld-bleibt, _einsetzen) und behält Fokus und
     Tastatur; nur falls es doch ersetzt wurde (Text markiert, Aufbau anders), das neue wieder auswählen. */
  _sucheZeichnen(feld) {
    const fokus = this.shadowRoot.activeElement === feld;
    const pos = feld.selectionStart;
    this._render();
    const neu = this.shadowRoot.querySelector(`input[name="${CSS.escape(feld.name)}"]`);
    if (fokus && neu && neu !== feld) {
      neu.focus();
      try { neu.setSelectionRange(pos, pos); } catch (_e) { /* nicht auswählbar */ }
    }
  }

  /* Im Sprung „entscheiden“ steht die Liste gleich unter dem Hinweis – hochladen nur für einen Eintrag. */
  _hochladenZeigen() {
    const k = this._kontext;
    return !(k?.art === "entscheiden" && !k.alle && !this._hochZiel && !this._stapel.length);
  }

  _hochladenHtml() {
    const e = this._d.einstellungen || {};
    if (!e.paperless) return `<div class="meldung fehler">Paperless-ngx ist in Home Assistant nicht eingerichtet – Hochladen geht erst danach.</div>`;
    const n = this._stapel.length;
    const nurSeiten = this._stapel.every((s) => BILD.test(s.name) || /\.pdf$/i.test(s.name));
    const seiten = this._stapel.map((s, i) => `
      <div class="seite">
        ${s.vorschau ? `<img src="${s.vorschau}" alt="">` : `<ha-icon icon="${/\.pdf$/i.test(s.name) ? "mdi:file-pdf-box" : "mdi:file-outline"}"></ha-icon>`}
        <div class="s-name">${n > 1 ? `${i + 1}. ` : ""}${esc(s.name)}<small>${groesse(s.datei.size)}</small></div>
        <div class="s-knoepfe">
          ${i > 0 ? `<button class="mini" data-aktion="hoch" data-nr="${i}" title="nach vorne"><ha-icon icon="mdi:arrow-up"></ha-icon></button>` : ""}
          <button class="mini" data-aktion="weg" data-nr="${i}" title="entfernen"><ha-icon icon="mdi:close"></ha-icon></button>
        </div>
      </div>`).join("");
    const fortschritt = this._fortschritt.length ? `<div class="fortschritt">${this._fortschritt.map((f) => `<div class="${f.fehler ? "rot" : ""}">${esc(f.text)}</div>`).join("")}</div>` : "";
    const ziel = this._hochladenZiel();
    const zielKopf = ziel ? `<div class="h-ziel"><ha-icon icon="${esc((HOCHLADEN_TEXT[ziel.ziel] || {}).icon || "mdi:file-upload-outline")}"></ha-icon><span>${esc(ziel.titel)}${ziel.ziel ? ` – geht an ${esc(this._zielName(ziel.ziel))}` : ""}</span>${this._hochZiel ? `<button class="mini" data-aktion="hoch-ziel-weg" title="Ohne Ziel hochladen"><ha-icon icon="mdi:close"></ha-icon></button>` : ""}</div>` : "";
    return `
      <div class="hochladen ${n ? "aktiv" : ""} ${ziel ? "mit-ziel" : ""}" data-anker="hochladen">
        ${zielKopf}
        <div class="h-zeile">
          <label class="knopf gross"><ha-icon icon="mdi:file-upload-outline"></ha-icon><span>${n ? "Weitere Datei" : "Dokument hochladen"}</span><input type="file" name="dateien" accept="application/pdf,image/*,.txt,.eml,.docx,.xlsx,.odt" multiple hidden></label>
          <label class="knopf gross flach"><ha-icon icon="mdi:camera-outline"></ha-icon><span>${n ? "Seite fotografieren" : "Foto"}</span><input type="file" name="foto" accept="image/*" capture="environment" hidden></label>
        </div>
        ${n ? `
          <div class="stapel">${seiten}</div>
          <div class="h-optionen">
            ${n > 1 && nurSeiten ? `<label class="schalter"><input type="checkbox" name="zusammen" ${this._zusammen ? "checked" : ""}><span>Alle ${n} Seiten sind <b>ein</b> Dokument</span></label>` : ""}
            <input class="feld" name="titel" placeholder="Titel (optional, z. B. Brief Finanzamt)" value="${esc(this._titel)}">
          </div>
          <div class="knoepfe"><button class="knopf" data-aktion="senden" ${this._sendet ? "disabled" : ""}><ha-icon icon="mdi:send"></ha-icon><span>${this._sendet ? "Wird hochgeladen …" : `Hochladen${n > 1 ? (this._zusammen && nurSeiten ? " als 1 Dokument" : ` (${n} Dokumente)`) : ""}`}</span></button>
          <button class="knopf flach" data-aktion="verwerfen" ${this._sendet ? "disabled" : ""}>Verwerfen</button></div>` : `<div class="klein">PDF, Fotos oder Office-Dateien – sie landen in Drive unter „${esc(ordnerName(e.import_ordner))}“ und in Paperless; danach wertet Claude sie aus. Finanzguru-Exporte gehen direkt an peBs Kontoauszüge.${this._beob()?.an ? ` Dateien kannst du auch direkt in Drive in „${esc(ordnerName(e.import_ordner))}“ legen – Import ${this._beob().ruhe_min || 5} Minuten nach der letzten.` : ""}</div>${this._wartendHtml()}`}
        ${fortschritt}
      </div>`;
  }

  /* eingang: Zeile in „Neueste zuerst“ – zeigt, wann die Aufgabe kam. „neu“ (blau) steht nur in der Liste. */
  _aufgabeHtml(a, d, mitDok = true, { eingang = false } = {}) {
    const fk = fristKlasse(a.bis);
    const zurueck = spaeterAktiv(a); // ab 1.61.0: zurückgestellt bis a.spaeter
    const st = zurueck ? "spaeter" : a.status || (a.erledigt ? "erledigt" : "offen");
    const schluessel = `${d.id}:${a.id}`;
    const auf = mitDok && this._aufAufgabe === schluessel;
    // Marker nur in der Liste – im aufgeklappten Dokument steht die Antwort selbst ganz oben
    const neu = mitDok && this._neueAntworten(d).length > 0;
    const istNeu = mitDok && this._istNeu(a);
    const kam = eingang ? this._eingang(a) : 0;
    // Ab 1.59.0: ohne Tun abgeschlossen (nichts zu tun, nein – mache ich nicht, ignoriert) – eigenes Symbol, grau
    const ohneTun = a.erledigt ? STATUS_OHNE_TUN[st] || "" : "";
    // Halt beim Neuzeichnen: offene und erledigte Zeilen getrennt, damit eine abgehakte Aufgabe nicht „mitwandert“
    const anker = `${!mitDok ? "dok-aufgabe" : a.erledigt ? "erledigt" : "aufgabe"}:${schluessel}`;
    const zeile = `
      <div class="aufgabe ${a.erledigt ? "erledigt" : ""} ${ohneTun ? "ohne-tun" : ""} ${auf ? "auf" : ""} ${istNeu ? "ist-neu" : ""}" data-anker="${esc(anker)}">
        <button class="haken ${a.erledigt ? "an" : ""} ${ohneTun ? "ohne-tun" : ""}" data-aktion="haken" data-dok="${esc(d.id)}" data-aufgabe="${esc(a.id)}" data-wert="${a.erledigt ? "0" : "1"}" title="${a.erledigt ? `wieder öffnen (${esc(STATUS_NAME[st] || "erledigt")})` : "erledigt"}"><ha-icon icon="${a.erledigt ? ohneTun || "mdi:checkbox-marked-circle" : "mdi:checkbox-blank-circle-outline"}"></ha-icon></button>
        <div class="a-text">
          <div>${esc(a.text)}</div>
          ${a.notiz ? `<div class="a-notiz"><ha-icon icon="mdi:note-text-outline"></ha-icon><span>${esc(a.notiz)}</span></div>` : ""}
          ${mitDok && a.system === "weiterleiten" && !a.erledigt && !zurueck ? this._weiterleitenKnoepfe(a, d) : ""}
          <div class="chips">
            ${istNeu ? `<span class="chip neu-eingang" title="${NEU_TITEL}"><ha-icon icon="mdi:creation"></ha-icon>neu</span>` : ""}
            ${kam ? `<span class="chip eingang-chip" title="Eingegangen ${esc(zeit(a.erstellt))}"><ha-icon icon="mdi:inbox-arrow-down"></ha-icon>${esc(eingangText(kam))}</span>` : ""}
            ${neu ? `<button class="chip neu-antwort" data-aktion="antwort" data-key="${esc(schluessel)}" data-dok="${esc(d.id)}" title="Antwort lesen"><ha-icon icon="mdi:robot-outline"></ha-icon>neue Antwort von Claude</button>` : ""}
            <span class="chip ${a.stufe === "muss" ? "muss" : "sollte"}">${a.stufe === "muss" ? "muss" : "sollte"}</span>
            ${a.bis ? `<span class="chip frist ${a.erledigt ? "" : fk}"><ha-icon icon="mdi:calendar-clock"></ha-icon>${a.erledigt ? datum(a.bis) : esc(fristText(a.bis))}</span>` : ""}
            ${a.erledigt ? `<span class="chip">${ohneTun ? esc(STATUS_NAME[st]) : "erledigt"} ${esc(zeit(a.erledigt))}</span>` : ""}
            ${mitDok ? `<button class="link" data-aktion="aufgabe-auf" data-key="${esc(schluessel)}" data-dok="${esc(d.id)}"><ha-icon icon="${d.mail ? "mdi:email-outline" : "mdi:file-document-outline"}"></ha-icon>${esc(this._titelVon(d))}</button>${this._vergleichChip(d)}` : ""}
            ${mitDok && d.herkunft?.pfad ? `<button class="chip herkunft" data-aktion="ort" data-pfad="${esc(d.herkunft.pfad)}" title="Zurück, wo hochgeladen wurde"><ha-icon icon="mdi:arrow-left"></ha-icon>${esc(d.herkunft.text)}</button>` : ""}
            ${zurueck ? `<span class="chip spaeter" title="Zurückgestellt – bis dahin nicht unter „Zu tun“"><ha-icon icon="mdi:alarm-snooze"></ha-icon>kommt ${esc(tagText(a.spaeter))} wieder</span><button class="link" data-aktion="spaeter-weg" data-dok="${esc(d.id)}" data-aufgabe="${esc(a.id)}" data-wert="${esc(a.spaeter)}">jetzt zurückholen</button>` : ""}
            <select class="st-wahl st-${st}" data-dok="${esc(d.id)}" data-aufgabe="${esc(a.id)}" data-vorher="${esc(st)}" data-spaeter="${esc(zurueck ? a.spaeter : "")}" title="Zustand ändern">${statusWahl(st, a)}</select>
          </div>
        </div>
        ${mitDok ? `<button class="mini pfeil-a" data-aktion="aufgabe-auf" data-key="${esc(schluessel)}" data-dok="${esc(d.id)}" title="${auf ? "Zuklappen" : "Dokument aufklappen"}"><ha-icon icon="${auf ? "mdi:chevron-up" : "mdi:chevron-down"}"></ha-icon></button>` : ""}
      </div>${this._spaeterForm?.key === schluessel ? this._spaeterFormHtml(a, d, schluessel) : ""}`;
    if (!auf) return mitDok && a.system === "dublette" && !a.erledigt && !zurueck ? zeile + this._dubletteInZeile(d) : zeile; // ab 1.89.0
    // Aufgabe mit aufgeklapptem Dokument: beides in einem kräftigen Rahmen. Nach dem Zuklappen hält die Zeile allein.
    return `<div class="auf-block" data-anker="block:${esc(schluessel)}" data-anker-ersatz="${esc(anker)}">${zeile}
      <div class="einbettung">${d.mail ? this._mailHtml(d, schluessel) : this._dokHtml(d, schluessel)}</div></div>`;
  }

  /* Ab 1.61.0: Wann soll die Aufgabe wiederkommen? Ein Tipp auf einen Tag stellt sie zurück (mit „Wird zurückgestellt …“
     am Knopf), ein eigener Tag mit „Übernehmen“. Liegt die Frist vor einem Tag, ist er blass und darunter steht ein
     Hinweis – sonst wäre die Frist vorbei, bevor die Aufgabe wiederkommt. */
  _spaeterFormHtml(a, d, schluessel) {
    const frist = a.bis ? String(a.bis).slice(0, 10) : "";
    const knopf = ([text, tag]) => {
      const t = tag();
      return `<button class="knopf klein${frist && t > frist ? " flach" : ""}" data-aktion="spaeter-setzen" data-dok="${esc(d.id)}" data-aufgabe="${esc(a.id)}" data-wert="${t}">${text} <small>${esc(tagText(t))}</small></button>`;
    };
    const hinweis = frist ? `<div class="klein sf-frist"><ha-icon icon="mdi:calendar-alert"></ha-icon>Frist: ${esc(fristText(frist))} (${esc(datum(frist))}) – kommt die Aufgabe erst danach wieder, ist sie vorbei.</div>` : "";
    return `<div class="spaeter-form" data-anker="spaeter:${esc(schluessel)}">
      <div class="klein"><ha-icon icon="mdi:alarm-snooze"></ha-icon>Wann soll die Aufgabe wiederkommen? Bis dahin steht sie unter „Zurückgestellt“, ab dem Tag wieder hier – als „neu“.</div>
      <div class="knoepfe">${SPAETER_WAHL.map(knopf).join("")}</div>
      <div class="sf-zeile"><input class="feld" type="date" name="spaeter-datum" min="${tagPlus(1)}" max="${tagPlus(730)}" value="${esc(this._spaeterForm?.tag || "")}" aria-label="Eigener Tag">
        <button class="knopf klein" data-aktion="spaeter-datum" data-dok="${esc(d.id)}" data-aufgabe="${esc(a.id)}">Übernehmen</button>
        <button class="knopf klein flach" data-aktion="spaeter-abbrechen">Abbrechen</button></div>
      ${hinweis}
    </div>`;
  }

  _zuTunHtml() {
    const k = this._kontext;
    if (k?.art === "entscheiden" && !k.alle) return this._entsHtml(k);
    if (this._neuSeit === null && document.visibilityState !== "hidden") this._besuchBeginnen(); // Markierung „neu“
    const offen = this._offeneAufgaben();
    const erledigt = this._erledigteAufgaben();
    const wartend = this._dokumente().filter((d) => ["neu", "drive", "paperless", "wartet"].includes(d.status));
    const rf = this._rueckfragen();
    // Ab 1.58.1: oben, was zu keinem Bereich gehört (Übersicht zum Hinspringen, Hinweise) – stand ein Hinweis zwischen
    // „Zu entscheiden“ und „Rückfragen an Claude“, sah er aus wie das Ende von „Kosten zuordnen“.
    let html = this._entsHtml(null, "oben") + this._dublettenHtml() + this._entMeldungenHtml() + this._zuTunUebersicht(offen);
    if (wartend.length) html += `<div class="hinweis"><ha-icon icon="mdi:timer-sand"></ha-icon>${wartend.length} ${wartend.length === 1 ? "Dokument wird" : "Dokumente werden"} noch ausgewertet – ${this._sofortSatz()}</div>`;
    const zuBestaetigen = this._eintraege().filter((d) => d.rechnung?.stand === "vorschlag");
    if (zuBestaetigen.length) html += `<div class="hinweis zahlung"><ha-icon icon="mdi:bank-transfer"></ha-icon><div>${zuBestaetigen.length === 1 ? "Für eine Rechnung wurde eine mögliche Zahlung gefunden" : `Für ${zuBestaetigen.length} Rechnungen wurden mögliche Zahlungen gefunden`} – bitte bestätigen: ${zuBestaetigen.slice(0, 5).map((d) => `<button class="link" data-aktion="zeige" data-dok="${esc(d.id)}">${esc(this._titelVon(d))}</button>`).join(" · ")}${zuBestaetigen.length > 5 ? ` · <button class="link" data-aktion="tab" data-wert="zahlungen">alle ${zuBestaetigen.length}</button>` : ""}</div></div>`;
    const fehlt = this._eintraege().filter((d) => d.rechnung?.stand === "fehlt");
    if (fehlt.length) html += `<div class="hinweis zahlung fehlt"><ha-icon icon="mdi:bank-remove"></ha-icon><div>${fehlt.length === 1 ? `Für „${esc(this._titelVon(fehlt[0]))}“ fehlt die Buchung` : `Für ${fehlt.length} als bezahlt markierte Rechnungen fehlen die Buchungen`} in den Kontoauszügen – <button class="link" data-aktion="tab" data-wert="zahlungen">im Reiter Zahlungen ansehen</button></div></div>`;
    html += this._entsHtml(null, "rest");
    // Ab 1.58: die vier Bereiche (Zu entscheiden, Rückfragen an Claude, Rezepte einlösen, Aufgaben) als h3 mit
    // kräftigem Balken, Gruppen darin als h4 mit hellem Balken, zugeklappte Bereiche als Balken-Knopf (_bereichKnopf).
    // Jede Rückfrage als eigener Eintrag – zu Dokumenten, Mails und aus anderen Karten
    // Ab 1.58.1 mit Zahl im Balken (wie „Hier:“) – so ist gleich klar, dass das die „21 Aufgaben“ sind
    // ab 1.95.0: alles, was in ein Claude-Feld eingegeben wurde, zählt orange mit – auch, solange Claude noch dran ist
    if (rf.oben.length) html += `<h3 data-anker="rueckfragen"><ha-icon icon="mdi:chat-question-outline"></ha-icon>Rückfragen an Claude<span class="zahl" title="${esc(this._rfTitel())}">${rf.oben.length}</span></h3>${rf.oben.map((e) => this._rfZeileHtml(e)).join("")}`;
    // Offene Rezepte ohne eigene Aufgabe (geteilt, von Hand) – die übrigen stehen als Aufgabe „Rezept einlösen“ unten
    const rezepte = this._rezepteZuTun();
    if (rezepte.length) html += `<h3 data-anker="rezepte-zu-tun"><ha-icon icon="mdi:pill"></ha-icon>Rezepte einlösen<span class="zahl">${rezepte.length}</span></h3>${rezepte.map((r) => this._rezeptZuTunHtml(r)).join("")}`;
    html += this._ploHtml();
    const aufgabenKopf = `<h3 data-anker="aufgaben"><ha-icon icon="mdi:format-list-checks"></ha-icon>Aufgaben${offen.length ? `<span class="zahl">${offen.length}</span>` : ""}</h3>`;
    if (!offen.length) html += this._entsOffen().length || rf.oben.length || rezepte.length || this._ploN() ? `${aufgabenKopf}<div class="leer klein">Keine offenen Aufgaben.</div>` : `<div class="leer"><ha-icon icon="mdi:check-decagram-outline"></ha-icon><div>Nichts zu tun.</div></div>`;
    else if (this._ansicht() === "eingang") html += aufgabenKopf + this._sortierungHtml(offen) + this._nachEingangHtml(offen);
    else {
      html += aufgabenKopf + this._sortierungHtml(offen);
      const gruppen = [["Überfällig", (a) => tageBis(a.bis) !== null && tageBis(a.bis) < 0, "ueberfaellig"], ["Nächste 7 Tage", (a) => tageBis(a.bis) !== null && tageBis(a.bis) <= 7], ["Später", (a) => a.bis], ["Ohne Frist", () => true]];
      const vergeben = new Set();
      for (const [name, pruef, klasse] of gruppen) {
        const teil = offen.filter((x) => !vergeben.has(x) && pruef(x.a));
        teil.forEach((x) => vergeben.add(x));
        if (teil.length) html += `<h4 ${klasse ? `class="${klasse}" ` : ""}data-anker="gruppe:${esc(name)}">${name}<span class="zahl">${teil.length}</span></h4>${teil.map((x) => this._aufgabeHtml(x.a, x.d)).join("")}`;
      }
    }
    // Ab 1.61.0: zurückgestellte Aufgaben („später“) – zugeklappt, oben und unten zuklappbar
    const zurueck = this._spaeterAufgaben();
    if (zurueck.length) {
      html += this._bereichKnopf({ aktion: "spaeter-auf", anker: "aufklapp:spaeter", auf: this._spaeterAuf, icon: "mdi:alarm-snooze", text: `Zurückgestellt (${zurueck.length})`, grau: true });
      if (this._spaeterAuf) html += zurueck.map((x) => this._aufgabeHtml(x.a, x.d)).join("") + this._fussKnopf({ aktion: "spaeter-auf", text: "„Zurückgestellt“ zuklappen", grau: true });
    }
    if (erledigt.length) {
      html += this._bereichKnopf({ aktion: "erledigt-auf", anker: "aufklapp:erledigt", auf: this._erledigtAuf, icon: "mdi:check-circle-outline", text: `Erledigt in den letzten 30 Tagen (${erledigt.length})`, grau: true });
      if (this._erledigtAuf) html += erledigt.map((x) => this._aufgabeHtml(x.a, x.d)).join("") + this._fussKnopf({ aktion: "erledigt-auf", text: "„Erledigt“ zuklappen", grau: true });
    }
    if (rf.unten.length) {
      html += this._bereichKnopf({ aktion: "rueckfragen-auf", anker: "aufklapp:rueckfragen", auf: this._rfAuf, icon: "mdi:chat-question-outline", text: `Beantwortete Rückfragen der letzten 30 Tage (${rf.unten.length})`, grau: true });
      if (this._rfAuf) html += rf.unten.map((e) => this._rfZeileHtml(e, true)).join("") + this._fussKnopf({ aktion: "rueckfragen-auf", text: "„Beantwortete Rückfragen“ zuklappen", grau: true });
    }
    return html;
  }

  /* Ab 1.58: Kopf eines zugeklappten Bereichs als Balken wie die Überschriften – Symbol, Text, rechts der Pfeil.
     grau = Erledigtes bzw. Archiviertes. wert/key gehen als data-wert/data-key an den Knopf. */
  _bereichKnopf({ aktion, anker, auf, icon, text, grau = false, wert = "", key = "" }) {
    const daten = `${wert ? ` data-wert="${esc(wert)}"` : ""}${key ? ` data-key="${esc(key)}"` : ""}`;
    return `<button class="aufklapp bereich${grau ? " grau" : ""}" data-aktion="${aktion}"${daten} data-anker="${esc(anker)}" aria-expanded="${auf ? "true" : "false"}" title="${auf ? "Zuklappen" : "Aufklappen"}"><ha-icon icon="${icon}"></ha-icon><span class="bereich-text">${text}</span><ha-icon class="bereich-pfeil" icon="${auf ? "mdi:chevron-up" : "mdi:chevron-down"}"></ha-icon></button>`;
  }

  /* Ab 1.58.2: „… zuklappen“ zusätzlich am Ende eines offenen Bereichs – rechtsbündig, als heller Balken wie oben, damit
     man bei langen Listen nicht zurück nach oben muss. Gleiche Aktion wie oben; danach gleitet der zugeklappte Balken ins
     Bild (die Handler setzen dafür auch beim Zuklappen ihr Ziel), der nächste Bereich steht gleich darunter. Erste
     Klasse „fuss-knopf“ und kein data-anker: _merkmal soll ihn nicht mit dem Balken oben verwechseln. */
  _fussKnopf({ aktion, text, key = "", wert = "", grau = false }) {
    const daten = `${wert ? ` data-wert="${esc(wert)}"` : ""}${key ? ` data-key="${esc(key)}"` : ""}`;
    return `<button class="fuss-knopf aufklapp${grau ? " grau" : ""}" data-aktion="${aktion}"${daten} aria-expanded="true" title="${esc(text)}"><span>${esc(text)}</span><ha-icon icon="mdi:chevron-up"></ha-icon></button>`;
  }

  /* Über den Aufgaben: Ansicht wählen (nach Frist | neueste zuerst), wie viele neu sind und „Als Standard“, wenn die
     gezeigte Ansicht nicht die gespeicherte ist – nach dem Speichern bleibt es kurz mit „✓ Gespeichert“ stehen. */
  /* Ab 1.53: woraus die Zahl am Reiter „Zu tun“ besteht – zum Springen oben im Reiter und als Hinweis am Reiter. */
  /* Ab 1.105.0: alles, was in Paperless zu entscheiden ist (eigene Karte pebs-paperless-ordnung-karte.js,
     Teil „aufgaben“) – als ein Element eingebaut, das über das Neuzeichnen hinweg bestehen bleibt. */
  _ploDa() {
    return !this._nurTab() && !!this._hass?.services?.[DOMAIN]?.ordnung_daten && !!customElements.get("pebs-paperless-ordnung-karte")?.AUFGABEN;
  }

  _ploN() { return this._ploDa() ? Number(this._d?.zaehler?.paperless_offen) || 0 : 0; }

  _ploHtml() {
    if (!this._ploDa()) return "";
    const n = this._ploN();
    const platz = '<div data-plo></div>';
    if (n) return `<h3 data-anker="plo"><ha-icon icon="mdi:broom"></ha-icon>Paperless aufräumen<span class="zahl">${n}</span></h3>${platz}`;
    return this._bereichKnopf({ aktion: "plo-auf", anker: "plo", auf: this._ploAuf, icon: "mdi:broom", text: "Paperless aufräumen – keine Fragen", grau: true })
      + (this._ploAuf ? platz + this._fussKnopf({ aktion: "plo-auf", text: "„Paperless aufräumen“ zuklappen", grau: true }) : "");
  }

  _ploEinsetzen() {
    const platz = this.shadowRoot?.querySelector("[data-plo]");
    if (!platz) return;
    if (!this._plo) {
      this._plo = document.createElement("pebs-paperless-ordnung-karte");
      this._plo.setConfig({ type: "custom:pebs-paperless-ordnung-karte", teil: "aufgaben" });
    }
    platz.appendChild(this._plo);
    this._plo.hass = this._hass;
  }

  _zuTunTeile(offen) {
    const ne = this._entsOffen().length;
    const rf = this._rueckfragen().oben.length; // ab 1.95.0: alle Fragen an Claude, bis die Antwort gesehen ist
    const rz = this._rezepteZuTun().length;
    const pl = this._ploN();
    const neu = offen.filter((x) => this._istNeu(x.a, this._neuGrenze())).length;
    return [
      ne && { aktion: "ents-zeigen", n: ne, name: "Zu entscheiden", icon: "mdi:scale-balance", text: `${ne} zu entscheiden` },
      rf && { aktion: "rueckfragen-zeigen", n: rf, name: "Fragen an Claude", icon: "mdi:chat-question-outline", text: `${rf} ${rf === 1 ? "Frage" : "Fragen"} an Claude (${this._rfTitel()})` },
      rz && { aktion: "rezepte-zeigen", n: rz, name: "Rezepte einlösen", icon: "mdi:pill", text: `${rz} ${rz === 1 ? "Rezept" : "Rezepte"} einlösen` },
      pl && { aktion: "plo-zeigen", n: pl, name: "Paperless aufräumen", icon: "mdi:broom", text: `${pl} in Paperless aufzuräumen` },
      offen.length && { aktion: "aufgaben-zeigen", n: offen.length, name: "Aufgaben", icon: "mdi:format-list-checks", text: `${offen.length} ${offen.length === 1 ? "Aufgabe" : "Aufgaben"}`, neu },
    ].filter(Boolean);
  }

  _zuTunUebersicht(offen) {
    const teile = this._zuTunTeile(offen);
    if (teile.length < 2) return "";
    // Ab 1.84.0 als Rechnung: die Zahl am Reiter = die orangen Zahlen der Bereiche; grau zählt nicht mit
    const zaehlt = teile.filter((t) => !t.grau);
    const chip = (t) => `<button class="g-chip" data-aktion="${t.aktion}"><ha-icon icon="${t.icon}"></ha-icon><span>${esc(t.name)}</span><span class="g-zahl${t.grau ? " grau" : ""}">${t.n}</span></button>${t.neu ? ` <button class="link kopf-link akzent-text" data-aktion="neu-zeigen" title="${NEU_TITEL}">(${t.neu} neu)</button>` : ""}`;
    return `<div class="zu-tun-uebersicht g-summe" data-anker="zu-tun-uebersicht">${zaehlt.length ? `<span class="g-gesamt"><span class="g-zahl">${zaehlt.reduce((n, t) => n + t.n, 0)}</span> zu tun =</span>` : ""}${zaehlt.map(chip).join('<span class="g-plus">+</span>')}${teile.filter((t) => t.grau).map(chip).join("")}</div>`;
  }

  _sortierungHtml(offen) {
    const ansicht = this._ansicht();
    const grenze = this._neuGrenze();
    const neu = offen.filter((x) => this._istNeu(x.a, grenze)).length;
    const wahl = ZU_TUN_ANSICHTEN.map(([k, n, i]) => `<button class="pchip ${ansicht === k ? "an" : ""}" data-aktion="zu-tun-ansicht" data-wert="${k}" aria-pressed="${ansicht === k}"><ha-icon icon="${i}"></ha-icon>${n}</button>`).join("");
    const standard = ansicht !== this._standardAnsicht() || Date.now() < this._standardBis
      ? `<button class="link" data-aktion="zu-tun-standard" data-wert="${ansicht}" title="Beim Öffnen immer so zeigen (für dich, auf allen Geräten)"><ha-icon icon="mdi:pin-outline"></ha-icon>Als Standard</button>` : "";
    return `<div class="sortierung" data-anker="sortierung"><div class="pchips">${wahl}</div>${neu ? `<span class="chip neu-eingang" title="${NEU_TITEL}"><ha-icon icon="mdi:creation"></ha-icon>${neu} neu</span>` : ""}${standard}</div>`;
  }

  /* „Neueste zuerst“: nach Eingang, neueste oben – Heute, Gestern, letzte 7 Tage, älter; die Aufgaben eines Eintrags
     bleiben beieinander (nach Frist, „muss“ vor „sollte“). Jede Zeile zeigt, wann sie kam. */
  _nachEingangHtml(offen) {
    const stufe = (x) => (x.a.stufe === "muss" ? 0 : 1);
    const liste = [...offen].sort((x, y) => this._eingang(y.a) - this._eingang(x.a) || String(x.d.id).localeCompare(String(y.d.id))
      || String(x.a.bis || "9999").localeCompare(String(y.a.bis || "9999")) || stufe(x) - stufe(y));
    let html = "";
    const vergeben = new Set();
    for (const [name, tage] of EINGANG_GRUPPEN) {
      const ab = Number.isFinite(tage) ? tagBeginn(tage) : -Infinity;
      const teil = liste.filter((x) => !vergeben.has(x) && this._eingang(x.a) >= ab);
      teil.forEach((x) => vergeben.add(x));
      if (teil.length) html += `<h4 data-anker="eingang:${esc(name)}">${name}<span class="zahl">${teil.length}</span></h4>${teil.map((x) => this._aufgabeHtml(x.a, x.d, true, { eingang: true })).join("")}`;
    }
    return html;
  }

  /* Eine Zeile unter „Rückfragen an Claude“: die Frage, ihr Stand bzw. der Anfang der Antwort und der Eintrag dazu.
     Aufgeklappt steht darunter der ganze Eintrag – Dokument oder Mail wie in den anderen Reitern (mit allen Rückfragen
     und dem Feld für die nächste), bei einer Frage aus einer anderen Karte deren Fragen und Antworten. Wer aufklappt,
     hat die Antwort gelesen; nach dem Zuklappen wandert die Zeile zu den beantworteten (fertig). */
  _rfZeileHtml({ d, x, zahl }, fertig = false) {
    const key = `${d.id}:${RF}`;
    const auf = this._aufAufgabe === key;
    const neu = x.status === "beantwortet" && (!x.gelesen || this._neuGezeigt.has(x.id));
    // Halt beim Neuzeichnen: oben und unten getrennt, damit eine gelesene Rückfrage nicht „mitwandert“
    const anker = `${fertig ? "rf-fertig" : "rf"}:${d.id}`;
    const [icon, klasse] = neu ? ["mdi:robot-outline", "gut"] : x.status === "fehler" ? ["mdi:alert-circle-outline", "fehler"]
      : RF_OFFEN.includes(x.status) ? [x.status === "laeuft" ? "mdi:progress-clock" : "mdi:timer-sand", "warten"] : ["mdi:chat-question-outline", ""];
    const stand = neu ? `<span class="chip neu-antwort"><ha-icon icon="mdi:robot-outline"></ha-icon>neue Antwort von Claude</span>`
      : `<span class="chip ${x.status === "fehler" ? "fehler" : RF_OFFEN.includes(x.status) ? "warten" : ""}"><ha-icon icon="${x.status === "beantwortet" ? "mdi:check" : icon}"></ha-icon>${esc(this._auftragStand(x, true))}</span>`;
    const mehr = fertig ? (zahl > 1 ? `${zahl} Rückfragen` : "") : zahl > 1 ? `+${zahl - 1} weitere` : "";
    const titel = d.frage ? d.titel || "Eintrag" : this._titelVon(d);
    const symbol = d.frage ? "mdi:chat-question-outline" : d.mail ? "mdi:email-outline" : "mdi:file-document-outline";
    const antwort = String(x.antwort || "").replace(/\s+/g, " ").trim();
    const vorschau = antwort.length > 160 ? `${antwort.slice(0, 157).trimEnd()} …` : antwort;
    const zeile = `
      <div class="aufgabe rf ${fertig ? "fertig" : ""} ${auf ? "auf" : ""}" data-anker="${esc(anker)}">
        <span class="rf-symbol ${klasse}"><ha-icon icon="${icon}"></ha-icon></span>
        <div class="a-text">
          <div>${esc(String(x.text || "").split("\n")[0])}</div>
          ${vorschau ? `<div class="a-notiz rf-antwort"><ha-icon icon="mdi:robot-outline"></ha-icon><span>${esc(vorschau)}</span></div>` : ""}
          <div class="chips">
            ${stand}${mehr ? `<span class="chip">${esc(mehr)}</span>` : ""}
            <button class="link" data-aktion="aufgabe-auf" data-key="${esc(key)}" data-dok="${esc(d.id)}"><ha-icon icon="${symbol}"></ha-icon>${esc(titel)}</button>${d.frage ? "" : this._vergleichChip(d)}
            ${d.frage && d.herkunft ? `<span class="chip">aus ${esc(d.herkunft)}</span>` : ""}
          </div>
        </div>
        <button class="mini pfeil-a" data-aktion="aufgabe-auf" data-key="${esc(key)}" data-dok="${esc(d.id)}" title="${auf ? "Zuklappen" : "Aufklappen"}"><ha-icon icon="${auf ? "mdi:chevron-up" : "mdi:chevron-down"}"></ha-icon></button>
      </div>`;
    if (!auf) return zeile;
    const inhalt = d.frage ? this._frageInhaltHtml(d) : d.mail ? this._mailHtml(d, key) : this._dokHtml(d, key);
    return `<div class="auf-block" data-anker="block:${esc(key)}" data-anker-ersatz="${esc(anker)}">${zeile}
      <div class="einbettung">${inhalt}</div></div>`;
  }

  /* Aufgeklappte Frage aus einer anderen peBs-Karte (Knopf „Claude fragen“): zurück zum Eintrag, dann alle Fragen mit
     Antworten. „Entfernen“ an der letzten löscht die Frage hier und dort. */
  _frageInhaltHtml(f) {
    return `<div class="frage-eintrag" data-frage-id="${esc(f.id)}">
      ${f.pfad ? `<div class="knoepfe"><button class="knopf klein flach" data-aktion="ort" data-pfad="${esc(f.pfad)}"><ha-icon icon="mdi:arrow-left"></ha-icon>Zum Eintrag in ${esc(f.herkunft || "der Karte")}</button></div>` : ""}
      ${(f.auftraege || []).map((x) => this._auftragHtml(x, f)).join("")}</div>`;
  }

  _sofortSatz() {
    const s = this._d?.sofort || {};
    const plan = (this._d?.einstellungen?.plan || []).join(" und ");
    if (s.aktiv && !s.fehler) return "die Auswertung startet automatisch.";
    return `Auswertung beim nächsten geplanten Lauf${plan ? ` (${plan} Uhr)` : ""}.${s.aktiv ? "" : " Mit einem Token geht es sofort (Einstellungen)."}`;
  }

  _statusChip(d) {
    const f = STATUS_FARBE[d.status] || "info";
    return `<span class="status ${f}"><ha-icon icon="${statusIcon(d)}"></ha-icon>${esc(d.status_text || d.status)}</span>`;
  }

  _handlungChip(d) {
    if (d.handlung === "muss") return `<span class="chip muss">${d.frist ? esc(fristText(d.frist)) : "muss erledigt werden"}</span>`;
    if (d.handlung === "sollte") return `<span class="chip sollte">${d.frist ? `sollte ${esc(fristText(d.frist))}` : "sollte erledigt werden"}</span>`;
    if (d.handlung === "erledigt") return `<span class="chip gut">erledigt</span>`;
    if (d.handlung === "nein") return `<span class="chip">nichts zu tun</span>`;
    return "";
  }

  /* Ab 1.94.0: in den letzten 7 Tagen von selbst abgeschlossene alte Dokumente (nur Meldung, zählt nirgends mit). */
  _autoZuListe() {
    const ab = Date.now() - 7 * 86400000;
    return this._dokumente().filter((d) => d.abgeschlossen && d.auto_zu === d.abgeschlossen && Date.parse(d.auto_zu) > ab);
  }

  _autoZuHtml() {
    const n = this._filter === "alle" && !this._suche.trim() ? this._autoZuListe().length : 0;
    let weg = "";
    try { weg = localStorage.getItem(AUTO_ZU_SPEICHER) || ""; } catch (_err) { /* ohne Speicher bleibt die Meldung stehen */ }
    if (!n || this._autoZuListe().every((d) => d.auto_zu <= weg)) return "";
    return `<div class="hinweis-box gut" data-anker="auto-zu"><ha-icon icon="mdi:archive-check-outline"></ha-icon><div><div>${n === 1 ? "1 Dokument" : `${n} Dokumente`} ohne Aufgabe automatisch abgeschlossen.</div><div class="knoepfe"><button class="knopf klein flach" data-aktion="filter" data-wert="abgeschlossen">Ansehen</button><button class="knopf klein flach" data-aktion="auto-zu-zurueck"><ha-icon icon="mdi:undo-variant"></ha-icon>${n === 1 ? "Zurückholen" : "Alle zurückholen"}</button><button class="knopf klein flach" data-aktion="auto-zu-weg">Ausblenden</button></div></div></div>`;
  }

  /* Die Dokumente der Auswahl in der Reihenfolge der Liste (Rechnungen nach Stand und Fälligkeit). */
  _gefiltertSortiert() {
    const liste = this._gefiltert();
    if (this._filter === "rechnungen") {
      liste.sort((x, y) => (RECHNUNG_STAND[x.rechnung?.stand]?.[0] ?? 99) - (RECHNUNG_STAND[y.rechnung?.stand]?.[0] ?? 99)
        || String(x.rechnung?.faellig || "9999").localeCompare(String(y.rechnung?.faellig || "9999")));
    }
    return liste;
  }

  /* Was davon zu sehen ist – nur das lässt sich ankreuzen. */
  _gefiltertSicht() { return this._gefiltertSortiert().slice(0, DOK_MARK_MAX); }

  // ------------------------------------------------------------------ Dubletten (ab 1.87.0)
  // Meldung „war eine Dublette“ in „Zu tun“ und „Dokumente“, bis sie mit „OK“ weggeklickt ist – keine Aufgabe, zählt
  // nirgends mit. Unsichere Fälle stehen als Frage am Dokument (_dubletteFrageHtml).

  _dubletteZeileHtml(m, mitOk) {
    const wo = m.orte?.length ? `gelöscht in ${esc(m.orte.join(" und "))}` : "nur der neue Eintrag entfernt";
    const wie = m.art === "text" ? "gleicher Text" : m.art === "hand" ? "von dir bestätigt" : "gleiche Datei";
    return `<div class="dub-zeile" data-anker="dub:${esc(m.id)}"><div><b>„${esc(m.name)}“ war eine Dublette</b> – ${wo}.</div>
      <div class="klein">Schon vorhanden als „${esc(m.titel)}“ (Paperless #${esc(String(m.original))}) · ${wie} · ${esc(zeit(m.zeit))}${m.zurueck ? " · zurückgeholt" : ""}</div>
      ${m.hinweis ? `<div class="klein orange-text">${esc(m.hinweis)}</div>` : ""}
      <div class="knoepfe">${mitOk ? `<button class="knopf klein" data-aktion="dub-ok" data-wert="${esc(m.id)}"><ha-icon icon="mdi:check"></ha-icon>OK</button>` : ""}
        ${m.dok ? `<button class="knopf klein flach" data-aktion="zeige" data-dok="${esc(m.dok)}"><ha-icon icon="mdi:file-document-outline"></ha-icon>Vorhandenes zeigen</button>` : m.url ? `<a class="knopf klein flach" href="${esc(m.url)}" target="_blank" rel="noopener"><ha-icon icon="mdi:open-in-new"></ha-icon>Vorhandenes in Paperless</a>` : ""}
        ${m.zurueckholbar ? `<button class="knopf klein flach" data-aktion="dub-zurueck" data-wert="${esc(m.id)}"><ha-icon icon="mdi:undo-variant"></ha-icon>${m.geloescht ? "Doch keine – zurückholen" : "Trotzdem auswerten"}</button>` : ""}</div></div>`;
  }

  /* Ab 1.107.0 (Wunsch des Nutzers: jede Dublette selbst sehen, bevor er „OK“ sagt – nie „die ersten waren es, also
     die anderen auch“): Die ersten DUB_ZEIGEN stehen da, „Alle N anzeigen“ blendet den Rest darunter ein. Der
     Sammelknopf bestätigt nur, was zu sehen ist („Diese 5 OK“); „Alle N OK“ gibt es erst, wenn alle eingeblendet sind. */
  _dubMehrHtml(wo, anzahl, aktion) {
    if (anzahl <= DUB_ZEIGEN) return "";
    const auf = this._dubAlle.has(wo);
    return auf
      ? `<button class="link dub-mehr" data-aktion="${aktion}" data-wert="0" aria-expanded="true"><ha-icon icon="mdi:chevron-up"></ha-icon>Nur die ersten ${DUB_ZEIGEN} zeigen</button>`
      : `<button class="knopf klein flach dub-mehr" data-aktion="${aktion}" data-wert="1" aria-expanded="false"><ha-icon icon="mdi:chevron-down"></ha-icon>Alle ${anzahl} anzeigen – noch ${anzahl - DUB_ZEIGEN} weitere</button>`;
  }

  _dublettenHtml() {
    const neu = (this._d?.dubletten || []).filter((m) => !m.gesehen);
    if (!neu.length) return "";
    const sicht = this._dubAlle.has("dub") ? neu : neu.slice(0, DUB_ZEIGEN);
    const alle = sicht.length === neu.length;
    const kopf = neu.length > 1 ? `<div class="knoepfe"><button class="knopf klein flach" data-aktion="dub-ok" data-wert="${alle ? "" : esc(sicht.map((m) => m.id).join(","))}"><ha-icon icon="mdi:check-all"></ha-icon>${alle ? `Alle ${neu.length} OK` : `Diese ${sicht.length} OK`}</button></div>` : "";
    return `<div class="hinweis-box gut" data-anker="dubletten"><ha-icon icon="mdi:content-duplicate"></ha-icon><div class="dub-liste">${sicht.map((m) => this._dubletteZeileHtml(m, true)).join("")}${this._dubMehrHtml("dub", neu.length, "dub-alle")}${kopf}${this._dubletteHilfe("meldung")}</div></div>`;
  }

  _dubletteHilfe(ort) {
    return this._hilfe(`dubletten-${ort}`, "Dubletten – so geht's", [
      `<b>Wann?</b> Jedes neue Dokument wird vor der Auswertung mit allem verglichen, was in Paperless liegt – egal ob hochgeladen, im Import-Ordner, per Mail oder direkt in Paperless angekommen.`,
      `<b>Sicher doppelt</b> – dieselbe Datei oder derselbe erkannte Text bei gleicher Seitenzahl: Das neue Exemplar wird gelöscht (Paperless: Papierkorb, dazu die Datei in Synology Drive). Das ältere bleibt mit Auswertung und Aufgaben, wie es ist. Du bekommst nur diese Meldung, keine Aufgabe.`,
      `<b>Unsicher</b> – fast derselbe Text mit denselben Zahlen, z. B. zweimal gescannt: Dann steht unter „Zu tun“ und am Dokument die Frage „Ist das doppelt?“. Darunter siehst du beide Dokumente nebeneinander (am Handy untereinander) und antwortest gleich dort mit Ja oder Nein. „Ja“ löscht nur das neue.`,
      `<b>Kein Doppel</b> ist ein ähnliches Schreiben mit anderem Datum, Betrag oder anderer Nummer (Monatsrechnungen) oder an eine andere Person im Haushalt.`,
      `<b>Alle ansehen</b> (neu in 1.107): Sind es mehr als ${DUB_ZEIGEN} Meldungen, stehen zuerst die ersten ${DUB_ZEIGEN} da. „Alle … anzeigen“ blendet die übrigen darunter ein – jede mit Namen, dem vorhandenen Dokument und „Vorhandenes zeigen“. Der Sammelknopf bestätigt nur, was du siehst: „Diese ${DUB_ZEIGEN} OK“, solange nicht alle eingeblendet sind, „Alle … OK“ erst danach. So wird nie etwas abgehakt, das du nicht gesehen hast.`,
      `<b>Zurückholen</b>: Zählt nur der Text, kann z. B. eine digital unterschriebene Fassung als doppelt gelten. „Doch keine – zurückholen“ holt sie aus dem Papierkorb von Paperless, solange er sie noch hat, und lässt sie auswerten.`,
    ]);
  }

  /* Unsicher: die Frage – am Dokument und (ab 1.89.0) gleich unter ihrer Zeile in „Zu tun“ –, darunter beide Dokumente
     zum Vergleichen (nebeneinander, schmal untereinander), dann Ja und Nein. Vorschau wie „Ansehen“ (_entDoksEinsetzen). */
  _dubletteFrageHtml(d, zeigen = true) {
    const f = d.dublette_frage;
    if (!f) return "";
    const alt = this._entDokPfad({ paperless_id: f.id });
    const url = (this._d?.einstellungen?.paperless_url || "").replace(/\/$/, "");
    const auf = this._dubAnsicht.has(d.id) ? this._dubAnsicht.get(d.id) : zeigen;
    const seite = (key, kopf, name, pfad) => `<div class="dub-seite"><div><b>${kopf}</b></div><div class="klein">${name}</div>
        ${pfad ? `<div class="ent-dok" data-ent-dok="${esc(pfad)}" data-ent-dok-key="${esc(key)}"></div>` : url ? `<a class="knopf klein flach" href="${esc(url)}/documents/${esc(String(f.id))}/details" target="_blank" rel="noopener"><ha-icon icon="mdi:open-in-new"></ha-icon>In Paperless ansehen</a>` : ""}</div>`;
    return `<div class="hinweis-box sollte" data-anker="dubfrage:${esc(d.id)}"><ha-icon icon="mdi:content-duplicate"></ha-icon><div class="dub-frage"><b>Ist das doppelt?</b>
      <div>Sieht aus wie „${esc(f.titel)}“ (Paperless #${esc(String(f.id))})${f.gleich ? ` – ${f.gleich} % gleicher Text` : f.art === "claude" ? " – meint Claude" : ""}.</div>
      <button class="link" data-aktion="dub-auf" data-dok="${esc(d.id)}" data-wert="${auf ? "0" : "1"}" aria-expanded="${auf ? "true" : "false"}"><ha-icon icon="${auf ? "mdi:chevron-up" : "mdi:file-compare"}"></ha-icon>${auf ? "Dokumente ausblenden" : "Beide Dokumente zeigen"}</button>
      ${auf ? `<div class="dub-paar">${seite(`dubn:${d.id}`, "Neu – „Ja“ löscht dieses", `${esc(d.name)} · ${esc(zeit(d.hochgeladen))}`, `/api/${DOMAIN}/datei/${encodeURIComponent(d.id)}`)}${seite(`duba:${d.id}:${f.id}`, "Schon vorhanden – bleibt", `${esc(f.titel)} · Paperless #${esc(String(f.id))}`, alt)}</div>` : ""}
      <div class="knoepfe"><button class="knopf klein" data-aktion="dub-ja" data-dok="${esc(d.id)}"><ha-icon icon="mdi:delete-outline"></ha-icon>Ja, das neue löschen</button><button class="knopf klein flach" data-aktion="dub-nein" data-dok="${esc(d.id)}">Nein, beide behalten</button></div>${this._dubletteHilfe("frage")}</div></div>`;
  }

  /* Ab 1.91.0: dieselbe Meldung aus anderen peBs-Integrationen (assistent_offen, Feld meldungen) – was sie selbst als
     Dublette aussortiert haben. Keine Aufgabe, zählt nirgends mit; „OK“ und „Zurückholen“ gehen an die Integration. */
  _entMeldungenHtml() {
    const alle = (this._ents || []).flatMap((a) => (Array.isArray(a.meldungen) ? a.meldungen : []).map((m) => ({ a, m })));
    if (!alle.length) return "";
    const zeile = ({ a, m }) => {
      const key = `${a.domain}|${m.id}`;
      const busy = this._entsBusy === `meldung:${key}`;
      const pfad = this._entDokPfad(m);
      const auf = !!pfad && this._entDokAuf.has(`meldung:${key}`);
      return `<div class="dub-zeile" data-anker="entmeldung:${esc(key)}"><div><b>${esc(m.titel || "War eine Dublette")}</b></div>
        <div class="klein">${esc(a.name)}${m.text ? ` · ${esc(m.text)}` : ""}</div>
        <div class="knoepfe">${busy ? `<span class="klein"><ha-icon icon="mdi:progress-clock"></ha-icon> wird gespeichert …</span>` : `<button class="knopf klein" data-aktion="ent-meldung" data-key="${esc(key)}" data-ent="ok"><ha-icon icon="mdi:check"></ha-icon>OK</button>
          ${m.zurueck ? `<button class="knopf klein flach" data-aktion="ent-meldung" data-key="${esc(key)}" data-ent="zurueck"><ha-icon icon="mdi:undo-variant"></ha-icon>Doch keine – zurückholen</button>` : ""}`}${pfad ? this._entDokKnopf(`meldung:${key}`, m, pfad, auf) : ""}</div>
        ${auf ? `<div class="ent-dok" data-ent-dok="${esc(pfad)}" data-ent-dok-key="meldung:${esc(key)}"></div>` : ""}</div>`;
    };
    const sicht = this._dubAlle.has("ent") ? alle : alle.slice(0, DUB_ZEIGEN);
    const ganz = sicht.length === alle.length;
    const ok = alle.length > 1 ? `<div class="knoepfe"><button class="knopf klein flach" data-aktion="ent-meldung" data-key="${ganz ? "" : esc(sicht.map(({ a, m }) => `${a.domain}|${m.id}`).join("\n"))}" data-ent="ok"><ha-icon icon="mdi:check-all"></ha-icon>${ganz ? `Alle ${alle.length} OK` : `Diese ${sicht.length} OK`}</button></div>` : "";
    return `<div class="hinweis-box gut" data-anker="entmeldungen"><ha-icon icon="mdi:content-duplicate"></ha-icon><div class="dub-liste">${sicht.map(zeile).join("")}${this._dubMehrHtml("ent", alle.length, "entmeld-alle")}${ok}</div></div>`;
  }

  async _entMeldungTun(key, aktion) {
    const ziele = (this._ents || []).flatMap((a) => (a.meldungen || []).map((m) => ({ a, m }))).filter(({ a, m }) => !key || String(key).split("\n").includes(`${a.domain}|${m.id}`));
    this._entsBusy = `meldung:${key}`;
    this._render();
    let text = "";
    let fehler = "";
    for (const { a, m } of ziele) {
      try {
        const r = (await this._hass.callWS({ type: "call_service", domain: a.domain, service: "assistent_entscheiden", service_data: { gruppe: "meldung", id: String(m.id), aktion }, return_response: true }))?.response;
        if (r?.ok) text = r.text || text;
        else fehler = r?.fehler || "Nicht gespeichert.";
      } catch (err) {
        fehler = err?.message || String(err);
      }
    }
    this._entsBusy = null;
    if (fehler) this._meldung(fehler, true);
    else this._meldung(aktion === "ok" ? "Gesehen." : text || "Zurückgeholt.");
    await this._entsLaden(true);
    this._render();
  }

  /* Ab 1.91.0: Feld paar eines Eintrags – die beiden (höchstens vier) Dokumente bzw. Einträge, um die es geht, direkt
     unter der Frage: nebeneinander, schmal untereinander. Der oberste solche Eintrag ist gleich offen, die weiteren mit
     einem Tipp (sonst lüde die Liste alle Dokumente). */
  _entPaarHtml(key, e, praefix) {
    const paar = (Array.isArray(e.paar) ? e.paar : []).filter((x) => x && typeof x === "object").slice(0, 4);
    if (paar.length < 2) return "";
    const k = `ent:${key}`;
    const erster = praefix || !this._entPaarErster || this._entPaarErster === key;
    if (!praefix && !this._entPaarErster) this._entPaarErster = key;
    const auf = this._dubAnsicht.has(k) ? this._dubAnsicht.get(k) : !!erster;
    const seite = (x, nr) => {
      const pfad = this._entDokPfad(x);
      const angaben = (Array.isArray(x.angaben) ? x.angaben : []).filter((y) => Array.isArray(y) && y[1] !== undefined && y[1] !== null && String(y[1]).trim() !== "");
      return `<div class="dub-seite"><div><b>${esc(x.titel || `Nr. ${nr + 1}`)}</b></div>${x.text ? `<div class="klein">${esc(x.text)}</div>` : ""}
        ${angaben.length ? `<div class="ent-d-angaben dub-angaben">${angaben.map(([n, v, anders]) => `<span class="${anders ? "orange-text" : ""}"><i>${esc(n)}:</i> ${esc(v)}</span>`).join("")}</div>` : ""}
        ${pfad ? `<div class="ent-dok" data-ent-dok="${esc(pfad)}" data-ent-dok-key="${esc(`${praefix}paar:${key}:${nr}`)}"></div>` : `<div class="klein">Kein Dokument dazu.</div>`}</div>`;
    };
    return `<div class="ent-paar" data-anker="${praefix}entpaar:${esc(key)}"><button class="link" data-aktion="dub-auf" data-dok="${esc(k)}" data-wert="${auf ? "0" : "1"}" aria-expanded="${auf ? "true" : "false"}"><ha-icon icon="${auf ? "mdi:chevron-up" : "mdi:file-compare"}"></ha-icon>${auf ? "Vergleich ausblenden" : paar.length === 2 ? "Beide zeigen" : `Alle ${paar.length} zeigen`}</button>
      ${auf ? `<div class="dub-paar">${paar.map(seite).join("")}</div>` : ""}</div>`;
  }

  /* In „Zu tun“ sind die Dokumente der obersten Frage gleich offen, bei weiteren mit einem Tipp – sonst lüde die Liste alle. */
  _dubletteInZeile(d) {
    return this._dubletteFrageHtml(d, this._offeneAufgaben().find((x) => x.a.system === "dublette")?.d.id === d.id);
  }

  /* Einstellungen: die letzten Dubletten, zugeklappt. */
  _dublettenEinstellungHtml() {
    const alle = this._d?.dubletten || [];
    return `<h4 data-anker="e:dubletten"><ha-icon icon="mdi:content-duplicate"></ha-icon> Dubletten</h4>
      <div class="klein">Was schon da ist, wird von selbst gelöscht und gemeldet; gefragt wird nur, wenn es nicht sicher ist.</div>
      ${alle.length ? `<details class="ab-weg"><summary class="klein">Zuletzt gelöscht (${alle.length})</summary><div class="dub-liste">${alle.map((m) => this._dubletteZeileHtml(m, false)).join("")}</div></details>` : `<div class="klein">Bisher keine gefunden.</div>`}${this._dubletteHilfe("einstellungen")}`;
  }

  _dokumenteHtml() {
    const liste = this._gefiltertSortiert();
    const antworten = this._dokumente().some((d) => this._neueAntworten(d).length);
    const zu = this._dokumente().filter((d) => d.abgeschlossen).length;
    const zeigen = (k) => (k === "import" ? this._d.einstellungen?.webdav : k === "antworten" ? antworten || this._filter === k : k === "abgeschlossen" ? zu || this._filter === k : k === "rechnungen" ? (this._d.rechnungen?.anzahl || 0) > 0 || this._filter === k : true);
    const filter = FILTER.filter(([k]) => zeigen(k)).map(([k, n]) => `<button class="pchip ${this._filter === k ? "an" : ""} ${k === "antworten" ? "gruen" : ""}" data-aktion="filter" data-wert="${k}">${k === "antworten" ? `<ha-icon icon="mdi:robot-outline"></ha-icon>${n}` : k === "abgeschlossen" ? `<ha-icon icon="mdi:archive-check-outline"></ha-icon>${n} (${zu})` : n}</button>`).join("");
    let html = `<div class="suchzeile" data-anker="suche"><ha-icon icon="mdi:magnify"></ha-icon><input name="suche" data-pebs-x="aus" data-feld-bleibt="suche" placeholder="Suchen (Titel, Absender, Inhalt)" value="${esc(this._suche)}" autocomplete="off"><button class="x" data-aktion="suche-leer" ${this._suche ? "" : "hidden"}><ha-icon icon="mdi:close"></ha-icon></button></div><div class="pchips" data-anker="filter">${filter}</div>`;
    html += this._dublettenHtml();
    html += this._autoZuHtml();
    if (this._filter === "rechnungen") html += this._rechnungenKopfHtml();
    if (!this._dokumente().length) return html + `<div class="leer"><ha-icon icon="mdi:tray-arrow-up"></ha-icon><div>Noch keine Dokumente – oben hochladen.</div></div>`;
    const kaesten = this._sammelHtml() + this._nichtsHtml(liste);
    html += kaesten;
    // ab 1.82.0: Kästchen – nicht, solange oben eine eigene Liste zum Abwählen offen ist (sonst zwei Auswahlen)
    this._dMarkAus = /class="sammel (nichts )?offen"/.test(kaesten);
    this._dMarkPruefen(liste.slice(0, DOK_MARK_MAX));
    if (!liste.length) return html + `<div class="leer klein">${this._filter === "antworten" && !this._suche ? "Keine ungelesenen Antworten von Claude mehr." : this._filter === "abgeschlossen" && !this._suche ? "Noch nichts abgeschlossen." : this._filter === "rechnungen" ? "Keine Rechnungen für diese Auswahl." : "Keine Dokumente für diese Auswahl."}</div>`;
    if (!this._dMarkAus && liste.length > 1 && !this._dMark.ids.size) html += `<div class="knoepfe"><button class="knopf klein flach" data-aktion="dmark-alle"><ha-icon icon="mdi:checkbox-multiple-marked-outline"></ha-icon>${liste.length > DOK_MARK_MAX ? `Die ersten ${DOK_MARK_MAX} markieren` : "Alle markieren"}</button></div>`;
    html += `<div class="liste">${liste.slice(0, DOK_MARK_MAX).map((d) => this._dokHtml(d)).join("")}</div>`;
    return html + this._dMarkHtml();
  }

  // ------------------------------------------------------------------ Mehrere Dokumente ankreuzen (ab 1.82.0)
  // Wie bei den Mails (_mMark…): Kästchen vor jedem Dokument der Liste, unten im Bild eine Leiste mit den Aktionen für
  // alle angekreuzten. Es zählt nur, was in der Liste zu sehen ist.

  _dMarkPruefen(sicht) {
    const da = new Set(this._dMarkAus ? [] : sicht.map((d) => d.id));
    const s = this._dMark;
    const vorher = s.ids.size;
    for (const id of [...s.ids]) if (!da.has(id)) s.ids.delete(id);
    if (s.ids.size !== vorher) s.frage = null; // die Rückfrage galt für eine andere Zahl
    if (vorher && !s.ids.size) this._dMarkLeeren();
  }

  _dMarkLeeren() {
    this._dMark = { ids: new Set(), auf: "", frage: null, abhaken: true, abschliessen: true };
    delete this._form["ablage:*dmark"];
  }

  /* Die angekreuzten Dokumente, in der Reihenfolge der Liste. */
  _dMarkListe() { return this._gefiltertSicht().filter((d) => this._dMark.ids.has(d.id)); }

  _dMarkOrdner() { return String(this._form["ablage:*dmark"]?.ordner || "").trim(); }

  /* Lässt sich die Datei einsortieren? (dieselbe Bedingung wie unter „Ablage & Abschluss“) */
  _dAblegbar(d) {
    const e = this._d.einstellungen || {};
    return !IN_ARBEIT.includes(d.status) && e.einsortieren !== "aus" && e.webdav !== false && !!d.auswertung && !!d.drive_ok && !!d.drive_pfad;
  }

  _dVorschlag(d) { return this._dAblegbar(d) && !d.ablage?.erledigt && !!d.ablage?.vorschlag; }

  _dProblem(d) { return d.status === "fehler" || !!d.warnung || !!d.ablage?.fehler || !!d.textebene?.wiederholbar || (d.weitergaben || []).some((w) => w.status === "fehler"); }

  _dZahl(n) { return `${n} ${n === 1 ? "Dokument" : "Dokumente"}`; }

  /* „ Nicht geklappt: …“ aus der Fehlerliste der Dienste (höchstens drei mit Namen). */
  _dFehlerText(fehler) {
    const f = Array.isArray(fehler) ? fehler : [];
    if (!f.length) return "";
    return ` ${f.length} nicht: ${f.slice(0, 3).map((x) => `${x.titel} (${x.fehler})`).join("; ")}${f.length > 3 ? ` und ${f.length - 3} weitere` : ""}.`;
  }

  _dFehlerErster(r) { return Array.isArray(r?.fehler) ? r.fehler[0]?.fehler || "" : r?.fehler || ""; }

  _dMarkHtml() {
    const liste = this._dMarkAus ? [] : this._dMarkListe();
    if (!liste.length) return "";
    const s = this._dMark;
    const n = liste.length;
    const alle = this._gefiltertSicht().length;
    const knopf = (aktion, wert, icon, text, klasse = "flach") => `<button class="knopf klein ${klasse}" data-aktion="${aktion}" data-wert="${esc(wert)}"><ha-icon icon="${icon}"></ha-icon>${text}</button>`;
    let html = `<div class="mm-leiste" data-rollen="dm-leiste" role="group" aria-label="Markierte Dokumente"><div class="mm-kopf"><b>${n} markiert</b>${n < alle ? `<button class="link" data-aktion="dmark-alle">Alle ${alle} markieren</button>` : ""}<button class="link mm-weg" data-aktion="dmark-leer"><ha-icon icon="mdi:close"></ha-icon>Aufheben</button></div>`;
    if (s.frage) return `${html}${this._dMarkFrageHtml(liste)}</div>`;
    if (s.auf === "ablegen") html += this._dMarkAblegenHtml(liste);
    if (s.auf === "mehr") {
      const namen = [...new Set([...(this._d.einstellungen?.haushalt || []), ...liste.map((d) => this._personVon(d).name).filter(Boolean)])];
      const chip = (wert, text) => `<button class="pchip" data-aktion="dmark-los" data-wert="${esc(wert)}">${esc(text)}</button>`;
      html += `<div class="mm-form"><div class="ms-teil"><ha-icon icon="mdi:account-outline"></ha-icon>Für wen</div><div class="pchips">${namen.map((x) => chip(`person:${x}`, x)).join("")}${chip("person:", "niemand Bestimmtes")}${chip("person-auto", "automatisch")}</div></div>`;
      html += `<div class="knoepfe mm-mehr">${liste.some((d) => this._dProblem(d)) ? knopf("dmark-los", "wiederholen", "mdi:restart", "Erneut versuchen") : ""}${liste.some((d) => d.abgeschlossen) && !liste.every((d) => d.abgeschlossen) ? knopf("dmark-los", "wieder_oeffnen", "mdi:archive-arrow-up-outline", "Wieder in die Liste") : ""}${knopf("dmark-los", "entfernen", "mdi:delete-outline", "Entfernen …", "flach rot")}</div>`;
    }
    html += `<div class="knoepfe">${[
      liste.every((d) => d.abgeschlossen) ? knopf("dmark-los", "wieder_oeffnen", "mdi:archive-arrow-up-outline", "Wieder in die Liste") : knopf("dmark-los", "abschliessen", "mdi:archive-check-outline", "Abschließen", "gruen-knopf"),
      this._d.einstellungen?.einsortieren !== "aus" ? knopf("dmark-auf", "ablegen", "mdi:folder-move-outline", "Ablegen …", s.auf === "ablegen" ? "" : "flach") : "",
      liste.some((d) => d.paperless_ok) ? knopf("dmark-los", "neu_auswerten", "mdi:refresh", "Neu auswerten") : "",
      knopf("dmark-auf", "mehr", "mdi:dots-horizontal", "Mehr …", s.auf === "mehr" ? "" : "flach"),
    ].join("")}</div>`;
    return `${html}</div>`;
  }

  /* „Ablegen …“ in der Leiste: ein Ordner für alle oder je Dokument Claudes Vorschlag. */
  _dMarkAblegenHtml(liste) {
    const kann = liste.filter((d) => this._dAblegbar(d));
    const mit = liste.filter((d) => this._dVorschlag(d));
    let html = `<div class="mm-form"><div class="ms-teil"><ha-icon icon="mdi:folder-move-outline"></ha-icon>In Synology Drive ablegen</div>`;
    if (!kann.length) return `${html}<div class="klein">Keins der markierten Dokumente lässt sich ablegen – sie liegen nur in Paperless (Altbestand) oder sind noch in Arbeit.</div></div>`;
    if (kann.length < liste.length) html += `<div class="klein">Gilt für ${kann.length} von ${liste.length} – die übrigen liegen nur in Paperless (Altbestand) oder sind noch in Arbeit und bleiben, wie sie sind.</div>`;
    if (mit.length) {
      const je = new Map();
      for (const d of mit) je.set(d.ablage.vorschlag, (je.get(d.ablage.vorschlag) || 0) + 1);
      html += `<div class="knoepfe"><button class="knopf klein" data-aktion="dmark-los" data-wert="vorschlag"><ha-icon icon="mdi:robot-outline"></ha-icon>Wie Claude vorschlägt${mit.length < liste.length ? ` (${mit.length} von ${liste.length})` : ""}</button></div>`;
      html += `<div class="klein">${[...je].map(([o, x]) => `${x} × ${esc(o)}`).join(" · ")}</div>`;
    }
    const ordner = this._form["ablage:*dmark"]?.ordner || "";
    html += `<div class="ablage-zeile"><input class="feld" name="ordner-dmark" data-key="ablage:*dmark" data-feld="ordner" data-ordner-feld="*dmark" value="${esc(ordner)}" placeholder="${mit.length ? "Oder ein Ordner für alle" : "Ordner, z. B. Versicherungen/Auto"}" aria-label="Ordner für alle markierten" autocomplete="off" spellcheck="false"><button class="knopf klein" data-aktion="dmark-los" data-wert="ablegen"><ha-icon icon="mdi:folder-move-outline"></ha-icon>Ablegen</button></div>`;
    html += `<div class="ordner-info" data-ordner-info="*dmark">${this._ordnerInfo(ordner, "*dmark")}</div>`;
    html += `<label class="schalter"><input type="checkbox" name="dmark-abschliessen" ${this._dMark.abschliessen ? "checked" : ""}><span>danach abschließen, wenn nichts mehr zu tun ist</span></label>`;
    return `${html}</div>`;
  }

  _dMarkFrageHtml(liste) {
    const f = this._dMark.frage;
    const n = this._dZahl(liste.length);
    const offen = liste.reduce((x, d) => x + this._mOffen(d).length, 0);
    const ja = (text, icon, klasse = "") => `<div class="knoepfe"><button class="knopf klein ${klasse}" data-aktion="dmark-ja" data-wert="${f}"><ha-icon icon="${icon}"></ha-icon>${text}</button><button class="knopf klein flach" data-aktion="dmark-nein">Abbrechen</button></div>`;
    if (f === "abschliessen") return `<div class="frage abschluss"><b>${n} abschließen?</b><div class="klein">${offen === 1 ? "Eine Aufgabe ist" : `${offen} Aufgaben sind`} noch offen.</div><label class="schalter"><input type="checkbox" name="dmark-abhaken" ${this._dMark.abhaken ? "checked" : ""}><span>offene Aufgaben dabei als erledigt abhaken – sonst bleiben sie unter „Zu tun“</span></label>${ja("Abschließen", "mdi:archive-check-outline")}</div>`;
    if (f === "neu_auswerten") return `<div class="frage abschluss"><b>${n} neu auswerten?</b><div class="klein">Claude schafft etwa ${DOK_JE_LAUF} je Lauf – das dauert also mehrere Läufe. Abgeschlossene kommen dabei zurück in die Liste.</div>${ja("Neu auswerten", "mdi:refresh")}</div>`;
    return `<div class="frage"><b>${n} aus der Liste nehmen?</b><div class="klein">Dabei gehen Auswertung, Aufgaben und Antworten verloren${offen ? ` – auch ${offen === 1 ? "eine offene Aufgabe" : `${offen} offene Aufgaben`}` : ""}. Nur wegräumen? Dafür gibt es „Abschließen“.</div>
      ${liste.some((d) => d.paperless_id && !d.duplikat) ? `<label class="schalter"><input type="checkbox" name="dmark-pl"><span>auch in Paperless löschen (Papierkorb)</span></label>` : ""}
      ${liste.some((d) => d.drive_ok && d.drive_pfad) ? `<label class="schalter"><input type="checkbox" name="dmark-dr"><span>auch in Synology Drive löschen</span></label>` : ""}${ja("Entfernen", "mdi:delete-outline", "rot-voll")}</div>`;
  }

  /* Aktion für alle angekreuzten ausführen (el: der Knopf). */
  async _dMarkAusfuehren(el, aktion) {
    const s = this._dMark;
    const alle = this._dMarkListe();
    const person = aktion.startsWith("person");
    const passt = { abschliessen: (d) => !d.abgeschlossen || this._mOffen(d).length, wieder_oeffnen: (d) => d.abgeschlossen, vorschlag: (d) => this._dVorschlag(d), ablegen: (d) => this._dAblegbar(d), neu_auswerten: (d) => d.paperless_ok, wiederholen: (d) => this._dProblem(d) }[aktion];
    const liste = passt ? alle.filter(passt) : alle;
    if (!liste.length) { this._meldung("Für keins der markierten Dokumente möglich.", true); return; }
    const ids = liste.map((d) => d.id);
    const ordner = this._dMarkOrdner();
    const haken = (name) => !!this.shadowRoot.querySelector(`input[name=${name}]`)?.checked;
    const [dienst, daten] = person ? ["person", { ids, ...(aktion === "person-auto" ? { automatisch: true } : { person: aktion.slice(7) }) }]
      : aktion === "abschliessen" ? ["abschliessen", { ids, aufgaben_erledigen: s.frage === "abschliessen" && s.abhaken }]
      : aktion === "wieder_oeffnen" ? ["abschliessen", { ids, wieder_oeffnen: true }]
      : aktion === "vorschlag" ? ["ablegen", { ids, abschliessen: s.abschliessen }]
      : aktion === "ablegen" ? ["ablegen", { ids, ordner, abschliessen: s.abschliessen }]
      : aktion === "entfernen" ? ["entfernen", { ids, paperless_loeschen: haken("dmark-pl"), drive_loeschen: haken("dmark-dr") }]
      : [aktion, { ids }];
    const warOffen = liste.filter((d) => !d.abgeschlossen).map((d) => d.id);
    const warEinsortiert = new Set(liste.filter((d) => d.ablage?.erledigt).map((d) => d.id));
    await this._sp.speichern(el, async () => {
      const r = await this._dienst(dienst, daten);
      if (!r) return false;
      const fehler = Array.isArray(r.fehler) ? r.fehler : [];
      if (!r.ok) {
        const grund = this._dFehlerErster(r) || "Nicht ausgeführt.";
        this._meldung(`Nicht ausgeführt.${this._dFehlerText(fehler) || ` ${grund}`}`, true);
        this._ladenBald();
        return grund;
      }
      const n = this._dZahl(r.anzahl ?? r.eingeordnet ?? ids.length);
      this._dMarkZurueck = null;
      let text = "";
      if (aktion === "abschliessen") {
        text = `${n} abgeschlossen${r.aufgaben_erledigt ? `, ${r.aufgaben_erledigt} ${r.aufgaben_erledigt === 1 ? "Aufgabe" : "Aufgaben"} abgehakt` : ""} – jetzt unter „Abgeschlossen“.`;
        if (warOffen.length) this._dMarkZurueck = { dienst: "abschliessen", daten: { ids: warOffen, wieder_oeffnen: true }, text: "Wieder in der Liste." };
      } else if (aktion === "vorschlag" || aktion === "ablegen") {
        text = `${n} ${aktion === "ablegen" ? `in „${ordner}“` : "nach Claudes Vorschlag"} abgelegt${r.abgeschlossen ? `, ${r.abgeschlossen} abgeschlossen` : ""}${r.offen ? `, ${r.offen} mit offenen Aufgaben ${r.offen === 1 ? "bleibt" : "bleiben"} in der Liste` : ""}.`;
        const gelegt = r.ids_eingeordnet || [];
        // zurück geht es nur in den Import-Ordner – deshalb nicht, wenn etwas vorher schon woanders einsortiert war
        if (gelegt.length && !gelegt.some((id) => warEinsortiert.has(id))) this._dMarkZurueck = { dienst: "ablegen", daten: { ids: gelegt, zurueck: true }, text: "Zurück im Import-Ordner." };
        this._ordner = null;
      } else if (person) text = `${n}: ${aktion === "person-auto" ? "Person wieder automatisch" : aktion === "person:" ? "für niemand Bestimmtes" : `für ${aktion.slice(7)}`}.`;
      else text = { wieder_oeffnen: `${n} wieder in der Liste.`, neu_auswerten: `${n} zum Auswerten an Claude – ${this._sofortSatz()}`, wiederholen: `${n}: wird erneut versucht.`, entfernen: `${n} aus der Liste genommen${daten.paperless_loeschen ? ", in Paperless im Papierkorb (außer, was schon vorher dort war)" : ""}${daten.drive_loeschen ? ", in Drive gelöscht (soweit vom Assistenten dort abgelegt)" : ""}.` }[aktion];
      const ausgelassen = alle.length - liste.length;
      if (ausgelassen) text += ` ${ausgelassen} ausgelassen (nicht möglich oder nicht nötig).`;
      if (["abschliessen", "entfernen"].includes(aktion) && ids.includes(this._offen)) this._offen = null;
      for (const id of ids) this._ebenZu.delete(id);
      // Nach „Für wen“ bleiben die Kreuze stehen (gleich danach z. B. „Abschließen“); was nicht geklappt hat, auch
      if (person) { s.frage = null; s.auf = ""; if (this._hass?.services?.pebs_kostenaufstellung) for (const ms of [50000, 80000]) setTimeout(() => { this._kostenZeit = 0; this._kostenLaden(); }, ms); }
      else { this._dMarkLeeren(); for (const f of fehler) if (f.id) this._dMark.ids.add(f.id); }
      this._meldung(`${text}${this._dFehlerText(fehler)}`, fehler.length > 0, this._dMarkZurueck ? { name: "dmark-zurueck", dok: "", text: "Rückgängig" } : null);
      await this._laden();
      return true;
    }, { laeuft: "Wird ausgeführt …", ok: "✓ Ausgeführt", fehler: "✗ Nicht ausgeführt" });
  }

  /* einbettung: Schlüssel der Aufgabe, unter der das Dokument in „Zu tun“ aufgeklappt ist (dann immer offen). */
  _dokHtml(d, einbettung = null) {
    const a = d.auswertung || {};
    const auf = einbettung ? true : this._offen === d.id;
    const klick = einbettung ? `data-aktion="aufgabe-auf" data-key="${esc(einbettung)}" data-dok="${esc(d.id)}"` : `data-aktion="dok" data-dok="${esc(d.id)}"`;
    const fuer = this._personVon(d).name;
    const zeile2 = [a.absender, a.datum ? datum(a.datum) : "", a.art, fuer ? `für ${fuer}` : ""].filter(Boolean).map(esc).join(" · ") || `${esc(d.name)} · hochgeladen ${esc(zeit(d.hochgeladen))}`;
    const vorschau = d.paperless_ok ? this._signiert.get(`v:${d.id}`)?.pfad : "";
    const neu = this._neueAntworten(d).length > 0;
    const laeuft = (d.auftraege || []).some((x) => ["geplant", "faellig", "laeuft"].includes(x.status));
    const wahl = !einbettung && !this._dMarkAus; // Kästchen (ab 1.82.0) nur in der Liste – neben dem Knopf, nicht darin
    const markiert = wahl && this._dMark.ids.has(d.id);
    // Im Kopf (button.d-kopf) kein <button> – Chips mit imKopf als <span> (kopfKnopf), sonst geht der Rahmen nicht ganz
    // herum. Der Test test_kopfzeilen_ohne_knopf_im_knopf prüft das.
    return `
      <div class="dok ${markiert ? "markiert" : ""} ${auf ? "auf" : ""}" data-id="${esc(d.id)}" data-anker="dok:${esc(d.id)}">
        <div class="m-zeile">${wahl ? `<label class="m-haken" title="Markieren"><input type="checkbox" data-dmark="${esc(d.id)}" aria-label="${esc(`Markieren: ${this._titelVon(d)}`)}" ${markiert ? "checked" : ""}></label>` : ""}<button class="d-kopf" ${klick}>
          <div class="d-bild">${vorschau ? `<img src="${esc(vorschau)}" alt="" loading="lazy">` : `<ha-icon icon="mdi:file-document-outline"></ha-icon>`}</div>
          <div class="d-text">
            <div class="d-titel">${esc(this._titelVon(d))}</div>
            <div class="d-unter">${zeile2}</div>
            <div class="chips">${neu ? `<span class="chip neu-antwort"><ha-icon icon="mdi:robot-outline"></ha-icon>neue Antwort von Claude</span>` : ""}${this._entsFuerDok(d).length ? `<span class="chip sollte"><ha-icon icon="mdi:scale-balance"></ha-icon>zu entscheiden</span>` : ""}${!["ausgewertet", "abgelegt", "weitergegeben"].includes(d.status) ? this._statusChip(d) : ""}${this._filter === "rechnungen" && d.rechnung ? "" : this._handlungChip(d)}${this._vergleichChip(d)}${this._weiterChips(d)}${this._rechnungChip(d)}${this._kostenChip(d, true)}${this._einkaufChip(d, true)}${this._laborChip(d, true)}${d.steuer?.relevant ? `<span class="chip" title="Steht in der Steuerliste (Reiter Steuer)"><ha-icon icon="mdi:calculator-variant-outline"></ha-icon>Steuer${d.steuer.jahr ? ` ${esc(d.steuer.jahr)}` : ""}</span>` : ""}${!neu && laeuft ? `<span class="chip"><ha-icon icon="mdi:chat-processing-outline"></ha-icon>Rückfrage offen</span>` : ""}${d.warnung || d.ablage?.fehler ? `<span class="chip fehler"><ha-icon icon="mdi:alert-outline"></ha-icon>Problem</span>` : ""}${d.pdf_schutz?.status === "gesperrt" ? `<span class="chip fehler"><ha-icon icon="mdi:file-lock-outline"></ha-icon>Passwort fehlt</span>` : ""}${d.quelle === "paperless" ? `<span class="chip">direkt in Paperless</span>` : d.duplikat ? `<span class="chip">war schon in Paperless</span>` : ""}${d.abgeschlossen ? `<span class="chip gut"><ha-icon icon="mdi:archive-check-outline"></ha-icon>abgeschlossen</span>` : ""}</div>
          </div>
          <ha-icon class="pfeil" icon="${auf ? "mdi:chevron-up" : "mdi:chevron-down"}"></ha-icon>
        </button></div>
        ${auf ? this._detailHtml(d) : ""}
      </div>`;
  }

  /* Stand der Zahlung als Chip in der Liste: bezahlt, teilweise, „Zahlung gefunden?“ und Lastschrift erwartet immer;
     offen, überfällig und abgehakt nur im Filter „Rechnungen“ (sonst sagen das schon die Aufgaben). */
  /* peBs Kostenaufstellung (ab 1.45.0): Gruppe und Kategorie je Dokument – der Chip springt in die Kostenaufstellung. */
  async _kostenLaden() {
    const sv = this._hass?.services?.pebs_kostenaufstellung;
    if (!sv?.zuordnungen || this._kostenLaeuft || (this._kostenZeit && Date.now() - this._kostenZeit < 30000)) return;
    this._kostenLaeuft = true;
    try {
      const r = await this._hass.callWS({ type: "call_service", domain: "pebs_kostenaufstellung", service: "zuordnungen", service_data: {}, return_response: true });
      const neu = r?.response?.dokumente || {};
      const geaendert = JSON.stringify(neu) !== JSON.stringify(this._kosten || {});
      this._kosten = neu;
      this._kostenZeit = Date.now();
      if (geaendert) this._renderSchonend();
    } catch (_err) {
      this._kosten = this._kosten || {};
    } finally {
      this._kostenLaeuft = false;
    }
  }

  /* Für wen ein Dokument ist (ab 1.47.0): von Hand gewählt (fuer_hand) vor dem, was Claude erkannt hat (fuer). */
  _personVon(d) {
    if (d.person && typeof d.person === "object") return d.person;
    if (typeof d.fuer_hand === "string") return { name: d.fuer_hand, von: "hand" };
    const fuer = d.auswertung?.fuer || "";
    return { name: fuer, von: fuer ? "claude" : "" };
  }

  /* „Was steht drauf?“ (ab 1.103.0): Dokument ohne erkannten Text ansehen und gleich darunter eintragen, was draufsteht –
     freier Text und/oder Zählerstand. Speichern hakt die Aufgabe zum Ansehen ab. */
  _ablesenHtml(d) {
    const ab = d.abgelesen;
    const unklar = d.auswertung?.sicherheit === "niedrig" || (d.aufgaben || []).some((x) => !x.erledigt && !x.geloescht && /text nicht (erkannt|lesbar)/i.test(x.text || ""));
    if (!ab && !unklar) return "";
    const key = `ablesen:${d.id}`;
    const auf = !ab || this._ablesenAuf === d.id;
    const z = ab?.zaehler;
    const kopf = `<div class="person-kopf"><ha-icon icon="mdi:text-box-edit-outline"></ha-icon><b>Was steht drauf?</b><span class="klein">${ab ? "von dir abgelesen" : "Der Text wurde nicht sicher erkannt – ansehen und hier eintragen"}</span></div>`;
    const zahl = (x) => Number(x).toLocaleString("de-DE", { maximumFractionDigits: 3 });
    const stand = z ? `<div><b>Zählerstand ${esc((ABLESEN_ZAEHLER[z.sparte] || [z.sparte])[0])}: ${esc(zahl(z.stand))} ${esc((ABLESEN_ZAEHLER[z.sparte] || ["", ""])[1])}</b> am ${esc(datum(z.datum))}</div>
      <div class="klein ${z.status === "ok" ? "gruen" : ""}">${z.status === "ok" ? "✓ In peBs Strom &amp; Wasser eingetragen" : z.status === "fehler" ? `✗ Nicht in peBs Strom &amp; Wasser eingetragen: ${esc(z.fehler || "Fehler")} – über „Ändern“ noch einmal speichern` : Date.now() - Date.parse(ab.zeit) > 900000 ? "Unklar, ob der Stand in peBs Strom &amp; Wasser ankam – über „Ändern“ noch einmal speichern" : "Wird in peBs Strom &amp; Wasser eingetragen (1–2 Minuten) …"}</div>` : "";
    const fertig = ab && !auf ? `${stand}${ab.text ? `<div>${esc(ab.text).replace(/\n/g, "<br>")}</div>` : ""}
      <div class="knoepfe"><button class="knopf klein flach" data-aktion="ablesen-auf" data-dok="${esc(d.id)}"><ha-icon icon="mdi:pencil-outline"></ha-icon>Ändern</button><button class="knopf klein flach" data-aktion="ablesen-zurueck" data-dok="${esc(d.id)}"><ha-icon icon="mdi:undo"></ha-icon>Rückgängig</button></div>` : "";
    let formular = "";
    if (auf) {
      const f = this._form[key] || {};
      const wert = (n, sonst) => esc(f[n] ?? sonst ?? "");
      const sparte = f.sparte ?? z?.sparte ?? "";
      const feld = (n) => `data-feld="${n}" data-key="${esc(key)}"`;
      const zaehler = this._hass?.services?.pebs_strom_wasser?.zaehlerstand_eintragen ? `<div class="klein ablesen-titel">Ist es ein Zähler? Dann den Stand hier – er geht an peBs Strom &amp; Wasser:</div>
        <div class="ablesen-zeile">
          <select class="feld" ${feld("sparte")} aria-label="Zähler"><option value="">Zähler wählen …</option>${Object.entries(ABLESEN_ZAEHLER).map(([k, [n, e]]) => `<option value="${k}" ${k === sparte ? "selected" : ""}>${esc(n)} (${esc(e)})</option>`).join("")}</select>
          <input class="feld" ${feld("stand")} inputmode="decimal" autocomplete="off" placeholder="Zählerstand, z. B. 1234,5" aria-label="Zählerstand" value="${wert("stand", z ? String(z.stand).replace(".", ",") : "")}">
          <label class="klein">abgelesen am <input class="feld" type="date" ${feld("datum")} value="${wert("datum", z?.datum || d.auswertung?.datum)}"></label>
        </div>` : "";
      formular = `<div class="ent-dok" data-ent-dok="/api/${DOMAIN}/datei/${encodeURIComponent(d.id)}" data-ent-dok-key="${esc(key)}"></div>
        ${zaehler}
        <div class="klein ablesen-titel">Sonst, oder zusätzlich, in eigenen Worten:</div>
        <textarea class="feld" ${feld("text")} data-pebs-x="" rows="2" maxlength="2000" placeholder="Was steht drauf? Absender, Datum, Betrag, worum es geht …">${wert("text", ab?.text)}</textarea>
        <div class="knoepfe"><button class="knopf klein" data-aktion="ablesen" data-dok="${esc(d.id)}"><ha-icon icon="mdi:check"></ha-icon>Speichern und abhaken</button>${ab ? `<button class="knopf klein flach" data-aktion="ablesen-zu" data-dok="${esc(d.id)}">Abbrechen</button>` : ""}</div>`;
    }
    const hilfe = this._hilfe("ablesen", "Was steht drauf? – so geht's", [
      `Erscheint bei Dokumenten, deren Text nicht oder nur unsicher erkannt wurde – das Bild steht direkt darüber.`,
      `<b>Zählerstand:</b> Zähler, Stand und Tag eintragen – der Stand steht danach in peBs Strom &amp; Wasser beim passenden Zähler (Quelle „von Hand“). Punkt trennt Tausender, Komma die Nachkommastellen.`,
      `<b>Text:</b> Ein paar Stichworte genügen. Claude wertet das Dokument damit neu aus: Titel, Datum, Ordner und was zu tun ist.`,
      `<b>Speichern und abhaken</b> erledigt die Aufgabe „Dokument ansehen“ gleich mit. <b>Ändern</b> und <b>Rückgängig</b> stehen danach hier; Rückgängig entfernt auch den Zählerstand wieder.`,
    ]);
    return `<div class="person-box ablesen-box" data-anker="ablesen:${esc(d.id)}">${kopf}${fertig}${formular}${hilfe}</div>`;
  }

  /* Box „Für“: Person per Tipp wählen (Personen aus Home Assistant, „niemand Bestimmtes“), zurück auf automatisch,
     dazu Gruppe und Kategorie in peBs Kostenaufstellung – die richtet sich nach der Person. */
  _personHtml(d) {
    const p = this._personVon(d);
    const claude = d.auswertung?.fuer || "";
    const haushalt = this._d?.einstellungen?.haushalt || [];
    const namen = [...new Set([...haushalt, ...(p.name ? [p.name] : []), ...(claude ? [claude] : [])])];
    const chip = (wert, text, an) => `<button class="pchip ${an ? "an" : ""}" data-aktion="person" data-dok="${esc(d.id)}" data-wert="${esc(wert)}">${esc(text)}</button>`;
    const chips = namen.map((n) => chip(n, n, p.name === n)).join("") + chip("", "niemand Bestimmtes", p.von === "hand" && !p.name);
    const herkunft = p.von === "hand"
      ? `von dir gewählt · <button class="link" data-aktion="person-auto" data-dok="${esc(d.id)}">automatisch${claude ? ` (Claude: ${esc(claude)})` : ""}</button>`
      : p.von === "claude" ? "von Claude erkannt – tippen zum Ändern" : "Claude hat keine bestimmte Person erkannt";
    const kosten = this._kostenChip(d);
    const kostenDa = !!this._hass?.services?.pebs_kostenaufstellung;
    const k = this._kosten?.[d.id];
    const kostenZeile = kosten ? `<div class="person-kosten"><span class="klein">Kostenaufstellung</span>${kosten}</div>`
      : kostenDa && this._kosten && (!k || k.status === "aus") ? `<div class="klein">Zählt in keiner Gruppe der Kostenaufstellung${p.name ? ` – bei ${esc(p.name)} nur Ausgaben wie Arzt, Kleidung oder Mittagessen` : ""}.</div>` : "";
    const hilfe = this._hilfe("person", "Für – so geht's", [
      `Claude trägt bei der Auswertung ein, für wen das Dokument ist – den Patienten, die versicherte Person oder für wen etwas gekauft wurde, sonst den Empfänger. Zur Auswahl stehen die Personen in Home Assistant.`,
      `Ein Tipp auf einen Namen ändert es, <b>niemand Bestimmtes</b> nimmt die Person weg. Deine Wahl bleibt auch beim „Neu auswerten“; <b>automatisch</b> holt wieder Claudes Person.`,
      kostenDa && `<b>Kostenaufstellung</b> (peBs Kostenaufstellung ab 1.3): Jede Person hat dort eine eigene Gruppe. Ausgaben wie Arzt, Zahnarzt, Apotheke, Kleidung, Friseur, Mittagessen oder eigene Einkäufe zählen bei der Person, für die das Dokument ist – an sie adressierte Haushaltsrechnungen (Strom, Versicherung des Hauses) nicht. Von Hand gewählt zählt es immer bei ihr. Die Kostenaufstellung zieht nach einer Änderung in etwa einer Minute nach; der Knopf bei „Kostenaufstellung“ springt hinein.`,
    ]);
    return `<div class="person-box" data-anker="person:${esc(d.id)}">
      <div class="person-kopf"><ha-icon icon="mdi:account-outline"></ha-icon><b>Für</b><span class="klein">${herkunft}</span></div>
      <div class="pchips">${chips}</div>${kostenZeile}${hilfe}</div>`;
  }

  /* Kassenbon mit Positionen (ab 1.51.0): Chip springt in peBs Einkäufe zu diesem Bon.
     imKopf (ab 1.62.2): im Kopf eines Eintrags (button.d-kopf) als <span> – siehe kopfKnopf. */
  _einkaufChip(d, imKopf = false) {
    const e = d.auswertung?.einkauf;
    if (!e || !this._hass?.services?.pebs_einkaeufe) return "";
    const [auf, zu] = kopfKnopf(imKopf);
    return `<${auf} class="chip kosten-chip" data-aktion="einkauf-oeffnen" data-dok="${esc(d.id)}" title="In peBs Einkäufe öffnen – Positionen, Kategorien und Preise"><ha-icon icon="mdi:cart-outline"></ha-icon>${esc(e.anzahl ?? 0)} Artikel${e.haendler ? ` · ${esc(e.haendler)}` : ""}</${zu}>`;
  }

  /* Laborbefund mit Werten (ab 1.74.0): Chip springt in peBs Laborwerte zu diesem Befund.
     imKopf: im Kopf eines Eintrags (button.d-kopf) als <span> – siehe kopfKnopf. */
  _laborChip(d, imKopf = false) {
    const l = d.auswertung?.labor;
    if (!l || !this._hass?.services?.pebs_laborwerte) return "";
    const [auf, zu] = kopfKnopf(imKopf);
    return `<${auf} class="chip kosten-chip" data-aktion="labor-oeffnen" data-dok="${esc(d.id)}" title="In peBs Laborwerte öffnen – je Person der neueste Stand jedes Werts"><ha-icon icon="mdi:test-tube"></ha-icon>${esc(l.anzahl ?? 0)} Laborwerte</${zu}>`;
  }

  /* imKopf (ab 1.62.2): im Kopf eines Eintrags (button.d-kopf) als <span> – siehe kopfKnopf. */
  _kostenChip(d, imKopf = false) {
    const k = this._kosten?.[d.id];
    if (!k || k.status === "aus") return "";
    const [auf, zu] = kopfKnopf(imKopf);
    if (k.status === "offen") return `<${auf} class="chip kosten-chip offen" data-aktion="kosten-oeffnen" data-dok="${esc(d.id)}" title="peBs Kostenaufstellung: noch keiner Gruppe zugeordnet – unter „Zu entscheiden“"><ha-icon icon="mdi:folder-alert-outline"></ha-icon>Kosten: zuordnen</${zu}>`;
    return `<${auf} class="chip kosten-chip" data-aktion="kosten-oeffnen" data-dok="${esc(d.id)}" title="In der Kostenaufstellung öffnen (${esc(k.von === "claude" ? "von Claude zugeordnet" : k.von === "hand" ? "von dir zugeordnet" : "automatisch zugeordnet")})"><ha-icon icon="${esc(k.icon || "mdi:folder-outline")}"></ha-icon>${esc(k.gruppe_name)}${k.kategorie_name ? ` · ${esc(k.kategorie_name)}` : ""}</${zu}>`;
  }

  _rechnungChip(d) {
    const r = d.rechnung;
    if (!r) return "";
    const [, klasse, icon, text] = RECHNUNG_STAND[r.stand] || [];
    if (!text) return "";
    if (!["bezahlt", "teilweise", "vorschlag", "erwartet", "fehlt", "markiert", "doppelt"].includes(r.stand) && !r.ohne_buchung && this._filter !== "rechnungen") return "";
    let wort = text;
    if (r.ohne_buchung) wort = "ohne Buchung"; // ab 1.90.0
    else if (r.stand === "bezahlt") wort = `${d.zahlung?.richtung === "ein" ? "eingegangen" : "bezahlt"}${d.zahlung?.datum ? ` ${datum(d.zahlung.datum)}` : ""}`;
    else if (r.stand === "erwartet") wort = `${r.richtung === "ein" ? "Gutschrift" : "Lastschrift"} erwartet${r.faellig ? ` ${datum(r.faellig)}` : ""}`;
    else if (r.stand === "ueberfaellig" && r.faellig) wort = `überfällig seit ${datum(r.faellig)}`;
    else if (r.stand === "offen" && r.faellig) wort = `offen · fällig ${datum(r.faellig)}`;
    return `<span class="chip ${klasse === "akzent" ? "akzent" : klasse}"><ha-icon icon="${icon}"></ha-icon>${esc(wort)}${r.betrag && r.stand !== "bezahlt" ? ` · ${esc(euro(r.betrag))}` : ""}</span>`;
  }

  /* Oben im Filter „Rechnungen“: Zahlen, Unterauswahl, Stand des Abgleichs, „Jetzt abgleichen“. */
  _rechnungenKopfHtml() {
    const u = this._d.rechnungen || {};
    const ab = this._d.abgleich || {};
    const zahl = (g) => this._dokumente().filter((d) => d.rechnung && !d.abgeschlossen && g[2](d.rechnung.stand)).length;
    const gruppen = RECHNUNG_GRUPPEN.map((g) => `<button class="pchip ${this._rechnungsGruppe === g[0] ? "an" : ""}" data-aktion="rechnungs-gruppe" data-wert="${g[0]}">${g[1]} <b>${zahl(g)}</b></button>`).join("");
    const teile = [];
    if (u.bezahlt) teile.push(`${u.bezahlt} bezahlt`);
    if (u.vorschlag) teile.push(`<span class="akzent-text">${u.vorschlag} zu bestätigen</span>`);
    if (u.ueberfaellig) teile.push(`<span class="rot">${u.ueberfaellig} überfällig</span>`);
    if (u.offen) teile.push(`${u.offen} offen`);
    const erwartet = (richtung) => this._dokumente().filter((d) => d.rechnung?.stand === "erwartet" && !d.abgeschlossen && (d.rechnung.richtung === "ein") === (richtung === "ein")).length;
    if (erwartet("aus")) teile.push(`${erwartet("aus")} ${erwartet("aus") === 1 ? "Lastschrift" : "Lastschriften"} erwartet`);
    if (erwartet("ein")) teile.push(`${erwartet("ein")} ${erwartet("ein") === 1 ? "Gutschrift" : "Gutschriften"} erwartet`);
    if (u.teilweise) teile.push(`${u.teilweise} teilweise bezahlt`);
    if (u.vermutlich) teile.push(`${u.vermutlich} vermutlich erledigt (älter als die Kontoauszüge)`);
    const stand = ab.zeit ? `Abgleich ${esc(zeit(ab.zeit))}${ab.bis ? ` · ${this._kontoauszugZeitraum(ab)}` : ""}` : "Noch kein Abgleich";
    return `<div class="rechnungen-kopf" data-anker="rechnungen"><div><b>${u.anzahl || 0} ${u.anzahl === 1 ? "Rechnung" : "Rechnungen"}</b>${teile.length ? ` · ${teile.join(" · ")}` : ""}</div>
      <div class="klein">${stand}${this._d.einstellungen?.kontoauszuege ? "" : " · peBs Kontoauszüge ist nicht eingerichtet"}</div>
      <div class="pchips">${gruppen}${this._d.einstellungen?.kontoauszuege ? `<button class="knopf klein flach" data-aktion="abgleichen"><ha-icon icon="mdi:bank-transfer"></ha-icon>Jetzt abgleichen</button>` : ""}</div></div>`;
  }

  /* Ab 1.79: Eine Buchung hat mehrere Rechnungen bezahlt (gleiche Zahlungsreferenz) – welche noch dazugehören. */
  _gemeinsamHtml(z) {
    const andere = z.gemeinsam.map((id) => (this._d.dokumente || []).find((x) => x.id === id)).filter(Boolean)
      .map((x) => `„${esc(x.auswertung?.titel || x.name)}“${x.zahlung?.rechnung ? ` (${esc(euro(x.zahlung.rechnung))})` : ""}`);
    const n = z.gemeinsam.length;
    return `Diese Rechnung: ${esc(euro(z.rechnung))} – zusammen mit ${n} ${n === 1 ? "weiteren Rechnung" : "weiteren Rechnungen"} ${z.richtung === "ein" ? "eingegangen" : "abgebucht"}${andere.length ? `: ${andere.join(", ")}` : ""}`;
  }

  /* Zahlung im aufgeklappten Dokument: gefunden (mit Buchung, Grund, Differenz, „Zuordnung lösen“), Vorschläge zum
     Bestätigen oder – noch offen – der Stand mit Fälligkeit. */
  _zahlungHtml(d) {
    const r = d.rechnung;
    const z = d.zahlung;
    if (!r && !z) return "";
    const ka = (this._d.ziele || []).find((x) => x.ziel === "kontoauszuege");
    if (z) {
      const ein = z.richtung === "ein";
      const teil = z.vollstaendig === false;
      const diff = Number(z.differenz || 0);
      const differenz = Math.abs(diff) < 0.005 || teil ? "" : ein ? `${euro(Math.abs(diff))} ${diff > 0 ? "mehr" : "weniger"} als erwartet`
        : diff > 0 ? `${euro(diff)} mehr als die Rechnung (z. B. Mahngebühr)` : `${euro(-diff)} weniger als die Rechnung (z. B. Skonto)`;
      const zeilen = [
        `${esc(z.gegenpartei)}, ${esc(euro(z.betrag))}${(z.buchungen || []).length > 1 ? ` in ${z.buchungen.length} Zahlungen (zuletzt ${esc(datum(z.datum))})` : ""}${z.konto ? ` · ${esc(z.konto)}` : ""}${teil ? ` – Rechnung ${esc(euro(z.rechnung))}` : ""}`,
        differenz ? esc(differenz) : "",
        z.gemeinsam?.length ? this._gemeinsamHtml(z) : "",
        `${z.manuell ? "Von dir bestätigt" : "Automatisch in peBs Kontoauszüge gefunden"}${z.grund && !z.manuell ? `: ${esc(z.grund)}` : ""}.${z.beleg ? " Die Rechnung steht dort an der Buchung." : z.im_kontoauszug ? " Dort an der Buchung vermerkt." : ""}`,
        z.hinweis ? `<span class="orange-text">${esc(z.hinweis)}</span>` : "",
        teil ? "Die übrigen Aufgaben bleiben offen, bis der Rest bezahlt ist." : "",
      ].filter(Boolean).map((t) => `<div>${t}</div>`).join("");
      const suche = this._kontoSuche(z);
      const knoepfe = `<div class="knoepfe">${ka?.ort && suche ? `<button class="knopf klein flach" data-aktion="kontoauszug" data-pfad="${esc(ka.ort.pfad)}" data-suche="${esc(suche)}"><ha-icon icon="mdi:bank-outline"></ha-icon>In den Kontoauszügen ansehen</button>` : ""}
        ${this._loesenFrage === d.id ? "" : `<button class="knopf klein flach" data-aktion="zahlung-loesen-frage" data-dok="${esc(d.id)}"><ha-icon icon="mdi:link-variant-off"></ha-icon>Zuordnung lösen</button>`}</div>`;
      const frage = this._loesenFrage === d.id ? `<div class="frage"><b>Zuordnung zu dieser Buchung lösen?</b><div class="klein">Automatisch abgehakte Aufgaben werden wieder offen; diese Buchung wird der Rechnung nicht noch einmal zugeordnet.</div>
        <div class="knoepfe"><button class="knopf klein rot-voll" data-aktion="zahlung-loesen" data-dok="${esc(d.id)}">Lösen</button><button class="knopf klein flach" data-aktion="zahlung-loesen-nein">Abbrechen</button></div></div>` : "";
      return `<div class="hinweis-box ${teil ? "sollte" : "gut"}" data-anker="zahlung:${esc(d.id)}"><ha-icon icon="${teil ? "mdi:circle-half-full" : "mdi:bank-check"}"></ha-icon><div><b>${teil ? `Teilweise ${ein ? "eingegangen" : "bezahlt"}` : `${ein ? "Eingegangen" : "Bezahlt"} am ${esc(datum(z.datum))}`}</b>${zeilen}${knoepfe}${frage}</div></div>`;
    }
    if (r.stand === "vorschlag") {
      const vs = (d.zahlung_vorschlaege || []).map((v) => this._zVorschlagHtml(d.id, v, true)).join("");
      const vom = r.datum || d.auswertung?.datum;
      // ab 1.62: das Dokument (bzw. die Mail) gleich hier über den Vorschlägen ansehen – nicht erst unten mit „Ansehen“
      const q = this._zQuelleTeile(d, `zb:${d.id}`);
      // ab 1.67: aus „Nochmals suchen“ – weiter gefasst, deshalb nur zum Bestätigen; keine davon → die Sache beenden
      const gesucht = (d.zahlung_vorschlaege || []).some((v) => v.suche);
      const satz = gesucht ? "Gefunden mit „Nochmals suchen“ – weiter gefasst als der Abgleich (auch lange nach der Fälligkeit, mit anderem Betrag), deshalb nur zum Bestätigen." : "Nicht ganz sicher – deshalb fragt der Assistent nach.";
      const keine = gesucht ? `<div class="knoepfe"><button class="knopf klein flach" data-aktion="z-erledigt" data-dok="${esc(d.id)}" title="Keine davon ist die Zahlung, die Rechnung ist aber erledigt (bar, von einem anderen Konto, verrechnet …): abhaken und archivieren – ohne weitere Vorschläge"><ha-icon icon="mdi:check-decagram-outline"></ha-icon>Keine davon – trotzdem erledigt</button></div>` : "";
      return `<div class="hinweis-box akzent" data-anker="zahlung:${esc(d.id)}"><ha-icon icon="mdi:bank-transfer"></ha-icon><div><b>${gesucht ? "Mögliche Zahlung gefunden – ist eine davon die richtige?" : "Mögliche Zahlung gefunden – ist es diese?"}</b><div class="klein">Rechnung${vom ? ` vom ${esc(datum(vom))}` : ""} über ${esc(euro(r.betrag))}${r.faellig ? `, fällig ${esc(datum(r.faellig))}` : ""}${r.empfaenger && typeof r.empfaenger === "string" ? ` an ${esc(r.empfaenger)}` : ""}. ${satz} Zuordnen zur Zahlung, mit der der Empfänger das Geld bekommen hat.</div>${q.knopf ? `<div class="z-quelle">${q.knopf}</div>` : ""}${q.ansicht}${vs}${keine}</div></div>`;
    }
    const [, klasse, icon] = RECHNUNG_STAND[r.stand] || [];
    const betrag = r.betrag ? `${r.richtung === "ein" ? "Erwartet" : "Rechnung über"} ${esc(euro(r.betrag))}` : "Betrag nicht erkannt – abgeglichen wird erst mit Betrag";
    const satz = r.ab ? "Die Kontoauszüge beginnen erst nach dem Rechnungsdatum – dort kann die Zahlung nicht stehen. Deshalb steht die Rechnung nicht unter „Zu überweisen“." : r.ohne_buchung ? "Die Buchung müsste längst da sein. Der Assistent sucht nach jedem Import weiter – im Reiter Zahlungen steht die Rechnung unter „Ohne Buchung“." : {
      markiert: "Die Buchung wird trotzdem in peBs Kontoauszüge gesucht – gefunden steht sie hier mit Datum.",
      fehlt: "Reichen die Kontoauszüge eine Woche weiter und die Überweisung ist nicht da, ist sie vielleicht nicht rausgegangen.",
      keine: "Es wird keine Buchung erwartet.",
      // ab 1.71: bar bezahlt – laut Beleg (Auswertung) oder von Hand
      bar: r.bar === "hand" ? "Bar bezahlt steht in keinem Kontoauszug – deshalb wird keine Buchung gesucht und kein „Buchung fehlt“ gemeldet."
        : "So steht es in der Auswertung (etwa „Zahlart: bar“). Bar bezahlt steht in keinem Kontoauszug – deshalb wird keine Buchung gesucht und nichts gemeldet.",
      doppelt: "Bezahlt wird nur die behaltene – diese zählt weder in der Summe noch in der Kostenaufstellung.",
      erwartet: "Nichts zu tun – sobald die Buchung in peBs Kontoauszüge ist, steht es hier.",
    }[r.stand] || (r.betrag ? "Der Assistent sucht nach jedem Import in peBs Kontoauszüge danach und hakt die Zahlung dann selbst ab." : "");
    const box = ["muss", "gut", "sollte"].includes(klasse) ? klasse : "";
    return `<div class="hinweis-box ${box}" data-anker="zahlung:${esc(d.id)}"><ha-icon icon="${icon || "mdi:cash-clock"}"></ha-icon><div><b>Zahlung: ${esc(r.text || "")}</b><div class="klein">${betrag}.${satz ? ` ${esc(satz)}` : ""}</div>${this._zahlungKnoepfe(d)}</div></div>`;
  }

  /* „Kontoauszüge vom 24.05.2022 bis 18.12.2026“ (ab 1.64.0 mit der ersten Buchung; ohne sie wie bisher nur „bis …“). */
  _kontoauszugZeitraum(ab) {
    return `Kontoauszüge ${ab?.ab ? `vom ${esc(datum(ab.ab))} ` : ""}bis ${esc(datum(ab?.bis))}`;
  }

  /* Suchtext für peBs Kontoauszüge: erstes Wort der Gegenpartei und der Betrag („stadtwerke 128,45“). */
  _kontoSuche(z) {
    const wort = String(z.gegenpartei || "").toLowerCase().split(/[^a-z0-9äöüß]+/).find((w) => w.length >= 3) || "";
    const betrag = Number(z.buchungen?.length > 1 ? NaN : z.betrag);
    return [wort, Number.isFinite(betrag) ? betrag.toFixed(2).replace(".", ",") : ""].filter(Boolean).join(" ");
  }

  // ------------------------------------------------------------------ Reiter Zahlungen (ab 1.42.0)

  /* Dokumente und Mails, bei denen es um Geld geht – mit Stand aus dem Abgleich mit peBs Kontoauszüge. */
  _zahlungsEintraege() { return this._eintraege().filter((e) => e.rechnung?.stand); }

  /* Tag für „Bezahlt & archiviert“: Buchung, Markierung, Ablage, sonst das Datum des Dokuments. */
  _zahlungTag(e) {
    return String(e.zahlung?.datum || (e.rechnung?.stand === "doppelt" && e.rechnung.doppelt_zeit) || e.rechnung?.markiert
      || e.zahlung_archiv?.zeit || e.auswertung?.datum || "").slice(0, 10);
  }

  /* Kopfzeile der Karte im Dashboard Finanzen (custom:pebs-zahlungen-karte). */
  _zahlungenUnter() {
    const u = this._d.zahlungen || {};
    const teile = [u.anzahl ? `${u.anzahl} ${u.anzahl === 1 ? "Zahlung" : "Zahlungen"} offen` : "nichts zu überweisen"];
    if (u.ueberfaellig) teile.push(`<span class="rot">${u.ueberfaellig} überfällig</span>`);
    if (u.naechste_faelligkeit && !u.ueberfaellig) teile.push(`nächste ${esc(fristText(u.naechste_faelligkeit))}`);
    if (u.zu_bestaetigen) teile.push(`${u.zu_bestaetigen} zu bestätigen`);
    if (u.buchung_fehlt) teile.push(`<span class="rot">${u.buchung_fehlt === 1 ? "1 Buchung fehlt" : `${u.buchung_fehlt} Buchungen fehlen`}</span>`);
    return teile.join(" · ");
  }

  _zahlungenHtml() {
    const e = this._d.einstellungen || {};
    const u = this._d.zahlungen || {};
    const ab = this._d.abgleich || {};
    const ka = (this._d.ziele || []).find((x) => x.ziel === "kontoauszuege");
    const alle = this._zahlungsEintraege();
    const grenze = new Date(Date.now() - ARCHIV_TAGE * 86400000).toISOString().slice(0, 10);
    const stand = e.kontoauszuege ? `${ab.zeit ? `Abgleich ${esc(zeit(ab.zeit))}` : "Noch kein Abgleich"}${ab.bis ? ` · ${this._kontoauszugZeitraum(ab)}` : ""}`
      : "peBs Kontoauszüge ist nicht eingerichtet – abhaken geht trotzdem, geprüft wird dann nichts.";
    let html = `<div class="z-kopf" data-anker="z-kopf">
      <div class="z-summe"><span class="z-betrag">${esc(euro(u.summe || 0))}</span><span>${u.anzahl ? `zu überweisen${this._nurTab() ? "" : ` – ${u.anzahl} ${u.anzahl === 1 ? "Zahlung" : "Zahlungen"}${u.ueberfaellig ? `, <span class="rot">${u.ueberfaellig} überfällig</span>` : ""}`}${u.ohne_betrag ? ` (dazu ${u.ohne_betrag} ohne erkannten Betrag)` : ""}` : "nichts zu überweisen"}</span></div>
      <div class="klein">${stand}</div>
      ${e.kontoauszuege ? `<div class="knoepfe"><button class="knopf klein flach" data-aktion="abgleichen"><ha-icon icon="mdi:bank-transfer"></ha-icon>Jetzt abgleichen</button>${ka?.ort ? `<button class="knopf klein flach" data-aktion="kontoauszug" data-pfad="${esc(ka.ort.pfad)}" data-suche=""><ha-icon icon="mdi:bank-outline"></ha-icon>Kontoauszüge</button>` : ""}</div>` : ""}
    </div>`;
    const faellig = (x) => String(x.rechnung.faellig || x.auswertung?.datum || "9999-12-31");
    const ordnen = {
      fehlt: (a, b) => String(a.rechnung.markiert).localeCompare(String(b.rechnung.markiert)),
      markiert: (a, b) => String(b.rechnung.markiert).localeCompare(String(a.rechnung.markiert)),
      archiv: (a, b) => this._zahlungTag(b).localeCompare(this._zahlungTag(a)),
      doppelt: (a, b) => this._zahlungTag(b).localeCompare(this._zahlungTag(a)),
      ohne: (a, b) => (b.rechnung.faellig || b.rechnung.datum || "").localeCompare(a.rechnung.faellig || a.rechnung.datum || ""),
    };
    let zahl = 0;
    for (const [key, name, icon, , zu] of ZAHLUNGS_GRUPPEN) {
      let liste = alle.filter((x) => zGruppe(x.rechnung) === key);
      if (key === "archiv" || key === "doppelt") liste = liste.filter((x) => this._zahlungTag(x) >= grenze);
      if (!liste.length) continue;
      zahl += liste.length;
      liste.sort(ordnen[key] || ((a, b) => faellig(a).localeCompare(faellig(b))));
      const auf = !zu || this._zAuf.has(key);
      const grau = Z_GRAU.includes(key);
      const orange = this._nurTab() ? key === "ueberweisen" : Z_ZAEHLT.includes(key);
      const anzahl = `<span class="g-zahl${orange ? "" : " grau"}">${liste.length}</span>`;
      if (zu) html += this._bereichKnopf({ aktion: "z-gruppe", wert: key, anker: `zg:${key}`, auf, icon, text: orange || key === "ohne" || key === "erwartet" ? `${name} ${anzahl}` : `${name} (${liste.length})`, grau });
      else html += `<h4 class="z-gruppe ${key}" data-anker="zg:${key}"><ha-icon icon="${icon}"></ha-icon>${name}${anzahl}</h4>`;
      if (auf && key === "ohne") html += `<div class="klein z-erklaerung">Zu diesen Rechnungen müsste die Buchung längst in den Kontoauszügen stehen, gefunden ist sie nicht. Der Assistent sucht nach jedem Import weiter. Ist eine trotzdem erledigt, nimmt „Bar bezahlt“, „Trotzdem erledigt“ oder „Keine Zahlung nötig“ sie hier weg.</div>`;
      if (auf && key === "vermutlich") html += `<div class="klein z-erklaerung">Diese Rechnungen sind älter als die erste Buchung in peBs Kontoauszüge${ab.ab ? ` (${esc(datum(ab.ab))})` : ""} – die Zahlung kann dort nicht stehen. Deshalb gelten sie als vermutlich erledigt und stehen nicht unter „Zu überweisen“; offene Zahlungsaufgaben dazu schließt der Assistent selbst als „hat sich erledigt“ ab.</div>`;
      if (auf) html += liste.map((x) => this._zahlungZeileHtml(x, key, ka)).join("") + (zu ? this._fussKnopf({ aktion: "z-gruppe", wert: key, text: `„${name}“ zuklappen`, grau }) : "");
    }
    if (!zahl) html += `<div class="leer"><ha-icon icon="mdi:check-decagram-outline"></ha-icon><div>Nichts zu überweisen.</div></div>`;
    return html;
  }

  /* Eine Zahlung: Empfänger und Betrag, Fälligkeit, Verwendungszweck, woher (Dokument oder Mail), die Knöpfe – und
     aufgeklappt darunter der ganze Eintrag (dasselbe Dokument bzw. dieselbe Mail wie in den anderen Reitern). */
  _zahlungZeileHtml(e, gruppe, ka = null) {
    const r = e.rechnung;
    const key = `${e.id}:${ZL}`;
    const auf = this._aufAufgabe === key;
    const anker = `z:${gruppe}:${e.id}`;
    const titel = this._titelVon(e);
    const name = r.empfaenger || titel;
    const [, klasse, icon] = RECHNUNG_STAND[r.stand] || [];
    const rest = r.stand === "teilweise" && Number.isFinite(Number(r.rest));
    const betrag = rest ? euro(r.rest) : r.betrag ? euro(r.betrag) : "";
    const chips = [];
    if (["ueberweisen", "bestaetigen"].includes(gruppe) && r.faellig) chips.push(`<span class="chip frist ${fristKlasse(r.faellig)}"><ha-icon icon="mdi:calendar-clock"></ha-icon>${esc(fristText(r.faellig))}</span>`);
    if (gruppe === "erwartet" || (gruppe === "ohne" && r.stand === "erwartet")) chips.push(`<span class="chip"><ha-icon icon="mdi:calendar-sync-outline"></ha-icon>${r.richtung === "ein" ? "Gutschrift" : "Lastschrift"}${r.faellig ? ` ${esc(datum(r.faellig))}` : ""}</span>`);
    if (rest) chips.push(`<span class="chip sollte"><ha-icon icon="mdi:circle-half-full"></ha-icon>Rest von ${esc(euro(r.betrag))}</span>`);
    if (r.zweck) chips.push(`<span class="chip" title="${esc(r.zweck_name || "Verwendungszweck")}"><ha-icon icon="mdi:pound"></ha-icon>${esc(r.zweck)}</span>`);
    // ab 1.62: woher die Zahlung kommt, ist ein Knopf – Dokument bzw. Mail gleich hier unter den Chips ansehen (etwa bevor
    // du eine gefundene Zahlung bestätigst oder für die IBAN), ohne den ganzen Eintrag aufzuklappen
    const quelle = this._zQuelleTeile(e, `z:${e.id}`, { name: `${e.mail ? "E-Mail" : e.auswertung?.art || "Dokument"}${e.auswertung?.datum ? ` vom ${datum(e.auswertung.datum)}` : ""}` });
    chips.push(quelle.knopf);
    // ab 1.63: Doppel – an der aussortierten die behaltene (antippen springt hin), an der behaltenen, wie viele es gibt
    if (r.stand === "doppelt") {
      const h = r.doppelt_zu;
      if (h) chips.push(`<button class="chip sprung" data-aktion="z-doppelt-zeigen" data-wert="${esc(h.id)}" title="Zur behaltenen Zahlung springen"><ha-icon icon="mdi:arrow-right-circle-outline"></ha-icon>behalten: ${esc(h.empfaenger || h.titel || "andere Zahlung")}</button>`);
    } else {
      const doppel = this._doppelVon(e.id);
      if (doppel.length) chips.push(`<button class="chip sprung" data-aktion="z-doppelt-zeigen" data-wert="${esc(doppel[0].id)}" title="Dieselbe Rechnung kam noch ${doppel.length === 1 ? "einmal" : `${doppel.length}-mal`} – steht unter „Doppelt – aussortiert“"><ha-icon icon="mdi:content-duplicate"></ha-icon>${doppel.length} Doppel aussortiert</button>`);
    }
    if (["archiv", "markiert", "ohne"].includes(gruppe) && (e.mail ? e.erledigt : e.abgeschlossen)) chips.push(`<span class="chip gut"><ha-icon icon="mdi:archive-check-outline"></ha-icon>archiviert</span>`);
    // Offene sagen ihre Fälligkeit im Chip – der Text („Offen – fällig am …“) wäre doppelt
    const text = (gruppe === "ueberweisen" && !rest) || gruppe === "bestaetigen" ? "" : r.text;
    const kopieren = ["ueberweisen", "fehlt"].includes(gruppe) && !auf ? [
      betrag && ["Betrag", (rest ? r.rest : r.betrag).toFixed(2).replace(".", ",")],
      r.empfaenger && ["Empfänger", r.empfaenger],
      r.zweck && [r.zweck_name || "Verwendungszweck", r.zweck],
    ].filter(Boolean).map(([n, w]) => `<button class="link" data-aktion="z-kopieren" data-wert="${esc(w)}" title="${esc(w)}"><ha-icon icon="mdi:content-copy"></ha-icon>${esc(n)}</button>`).join(" ") : "";
    const zeile = `
      <div class="z-zeile ${auf ? "auf" : ""} ${r.stand === "doppelt" ? "doppelt" : ""}" data-anker="${esc(anker)}">
        <span class="z-symbol ${klasse || ""}"><ha-icon icon="${icon || "mdi:cash"}"></ha-icon></span>
        <div class="z-text">
          <div class="z-oben"><span class="z-name">${esc(name)}</span><span class="z-wert ${r.stand === "ueberfaellig" ? "rot" : ""}">${betrag ? esc(betrag) : `<span class="klein">Betrag ?</span>`}</span></div>
          ${name !== titel ? `<div class="d-unter">${esc(titel)}</div>` : ""}
          ${text ? `<div class="z-stand ${klasse || ""}">${esc(text)}</div>` : ""}
          ${r.stand === "doppelt" ? this._doppeltInfoHtml(r) : ""}
          <div class="chips">${chips.join("")}</div>
          ${quelle.ansicht}
          ${kopieren ? `<div class="z-kopieren"><span class="klein">Kopieren:</span> ${kopieren}</div>` : ""}
          ${!auf && gruppe === "bestaetigen" ? this._zVorschlaegeHtml(e) : ""}
          ${auf ? "" : this._zahlungKnoepfe(e, ka)}
        </div>
        <button class="mini pfeil-a" data-aktion="aufgabe-auf" data-key="${esc(key)}" data-dok="${esc(e.id)}" title="${auf ? "Zuklappen" : "Aufklappen"}"><ha-icon icon="${auf ? "mdi:chevron-up" : "mdi:chevron-down"}"></ha-icon></button>
      </div>`;
    if (!auf) return zeile;
    // Aufgeklappt: Zeile und Eintrag zusammen in einem kräftigen Rahmen (wie unter „Zu tun“)
    return `<div class="auf-block" data-anker="block:${esc(key)}" data-anker-ersatz="${esc(anker)}">${zeile}
      <div class="einbettung">${e.mail ? this._mailHtml(e, key) : this._dokHtml(e, key)}</div></div>`;
  }

  /* ab 1.62: Dokument bzw. Mail einer Zahlung gleich an Ort und Stelle zeigen – im Reiter Zahlungen unter den Chips der
     Zeile (Chip „Rechnung vom …“, Schlüssel z:<Eintrag>) und im Kasten „Mögliche Zahlung gefunden“ im Dokument bzw. in der
     Mail (Knopf, Schlüssel zb:<Eintrag>). Eigene Schlüssel je Platz, damit „Ansehen“ unten im Dokument unabhängig bleibt.
     Dokumente über dieselbe Vorschau wie „Ansehen“ (_entDokAuf, _entDoksEinsetzen: Seiten, Zoom, „Öffnen“), Mails mit
     ihrem gespeicherten Text (Websocket pebs_assistent/mail_text, gemerkt in _zMailText) und „In Gmail öffnen“.
     name: Text des Chips; ohne name ein Knopf „Dokument hier anzeigen“ bzw. „Mail hier anzeigen“. */
  _zQuelleTeile(e, key, { name = "" } = {}) {
    const mail = !!e.mail;
    if (!mail && e.art_fest === "finanzguru") {
      return { knopf: name ? `<span class="chip"><ha-icon icon="mdi:file-document-outline"></ha-icon>${esc(name)}</span>` : "", ansicht: "" };
    }
    const auf = this._entDokAuf.has(key);
    const anker = `entdok:${key}`;
    const icon = auf ? "mdi:chevron-up" : mail ? "mdi:email-open-outline" : "mdi:file-eye-outline";
    const was = mail ? "Mail" : "Dokument";
    const daten = `data-aktion="${mail ? "z-mail" : "ent-dok"}" data-key="${esc(key)}"${mail ? ` data-mail="${esc(e.id)}"` : ""} data-anker-ziel="${esc(anker)}" aria-expanded="${auf ? "true" : "false"}"`;
    const knopf = name
      ? `<button class="chip dok-chip ${auf ? "an" : ""}" ${daten} title="${auf ? `${was} ausblenden` : `${was} gleich hier ${mail ? "lesen" : "ansehen"}`}"><ha-icon icon="${icon}"></ha-icon>${esc(name)}</button>`
      : `<button class="knopf klein flach" ${daten}><ha-icon icon="${icon}"></ha-icon>${auf ? `${was} ausblenden` : `${was} hier anzeigen`}</button>`;
    if (!auf) return { knopf, ansicht: "" };
    if (!mail) return { knopf, ansicht: `<div class="ent-dok z-ansicht" data-ent-dok="/api/${DOMAIN}/datei/${encodeURIComponent(e.id)}" data-ent-dok-key="${esc(key)}" data-anker="${esc(anker)}"></div>` };
    const t = this._zMailText.get(e.id);
    const kopf = `<div class="klein z-mail-kopf"><b>${esc(e.betreff || "(ohne Betreff)")}</b> · ${esc(e.von_name || e.von || "")}${e.datum ? ` · ${esc(zeit(e.datum))}` : ""}</div>`;
    const inhalt = !t || t.laedt ? `<div class="klein ent-dok-laedt"><ha-icon icon="mdi:timer-sand"></ha-icon> Wird geladen …</div>`
      : t.fehler ? `<div class="hinweis-box fehler"><ha-icon icon="mdi:alert-outline"></ha-icon><div>Text nicht geladen: ${esc(t.fehler)}<div class="knoepfe"><button class="knopf klein flach" data-aktion="z-mail" data-key="${esc(key)}" data-mail="${esc(e.id)}" data-wert="neu"><ha-icon icon="mdi:restart"></ha-icon>Erneut versuchen</button></div></div></div>`
        : `<div class="mailtext">${esc(t.text || "(kein Text)")}</div>`;
    const gmail = this._gmailKnopf(e);
    return { knopf, ansicht: `<div class="z-ansicht z-mail" data-anker="${esc(anker)}">${kopf}${inhalt}${gmail ? `<div class="knoepfe">${gmail}</div>` : ""}</div>` };
  }

  /* Mögliche Zahlungen gleich in der Zeile bestätigen oder verwerfen (dieselben Knöpfe wie im Dokument) – ab 1.67 bei
     Treffern aus „Nochmals suchen“ darunter „Keine davon – trotzdem erledigt“. */
  _zVorschlaegeHtml(e) {
    const vs = e.zahlung_vorschlaege || [];
    const keine = vs.some((v) => v.suche) ? `<div class="knoepfe"><button class="knopf klein flach" data-aktion="z-erledigt" data-dok="${esc(e.id)}" title="Keine davon ist die Zahlung, die Rechnung ist aber erledigt (bar, von einem anderen Konto, verrechnet …): abhaken und archivieren – ohne weitere Vorschläge"><ha-icon icon="mdi:check-decagram-outline"></ha-icon>Keine davon – trotzdem erledigt</button></div>` : "";
    return vs.map((v) => this._zVorschlagHtml(e.id, v)).join("") + keine;
  }

  /* Eine mögliche Zahlung (ab 1.52): Empfänger, ganzer Buchungstext und alle Angaben der Buchung – bei PayPal, wer das
     Geld wirklich bekommen hat (eine Abbuchung durch PayPal ging an das PayPal-Konto). */
  _zVorschlagHtml(dokId, v, imDokument = false) {
    const pp = String(v.empfaenger || "").startsWith("PayPal");
    const empf = v.empfaenger || v.gegenpartei || "Buchung";
    const angaben = [["Konto", v.konto], ["Art", v.umsatzart], ["Kategorie im Konto", v.kategorie],
      ["Im Export", v.gegenpartei && v.gegenpartei !== empf ? v.gegenpartei : ""], ["Eigener Name", v.name],
      ["Vertrag", v.vertrag], ["Notiz", v.notiz]].filter(([, x]) => x);
    return `<div class="z-vorschlag"${imDokument ? ` data-id="${esc(dokId)}" data-key="${esc(v.buchung)}"` : ""}>
        <div><b>${esc(datum(v.datum))} · ${esc(euro(v.betrag))}</b> · Empfänger: <b>${esc(empf)}</b>${pp && v.fuer ? ` <span class="klein">(für ${esc(v.fuer)})</span>` : ""}</div>
        ${v.zweck ? `<div class="klein z-zweck">${esc(v.zweck)}</div>` : `<div class="klein grau">ohne Verwendungszweck</div>`}
        ${angaben.length ? `<div class="klein z-angaben">${angaben.map(([k, x]) => `<span><i>${esc(k)}:</i> ${esc(x)}</span>`).join("")}</div>` : ""}
        ${v.paypal ? `<div class="klein ${pp ? "orange-text" : ""}"><ha-icon icon="mdi:swap-horizontal"></ha-icon> ${esc(v.paypal)}</div>` : ""}
        <div class="klein">${esc(v.grund || "")}${v.suche ? " · gefunden mit „Nochmals suchen“" : ""}</div>
        <div class="knoepfe"><button class="knopf klein" data-aktion="zahlung-ja" data-dok="${esc(dokId)}" data-buchung="${esc(v.buchung)}"><ha-icon icon="mdi:check"></ha-icon>Ja, das ist die Zahlung</button><button class="knopf klein flach" data-aktion="zahlung-nein" data-dok="${esc(dokId)}" data-buchung="${esc(v.buchung)}"><ha-icon icon="mdi:close"></ha-icon>Nein</button></div></div>`;
  }

  /* Knöpfe je Stand: offen → Als bezahlt markieren, Keine Zahlung nötig; Buchung fehlt → Als bezahlt markieren (bestaetigen),
     Wieder offen – jeder Knopf, der als bezahlt markiert, heißt so (Wunsch des Nutzers; bis 1.96.0 „Ist bezahlt“); markiert bzw.
     ohne Buchung erledigt → Wieder offen; gefunden → In den Kontoauszügen ansehen. Ab 1.67 an jeder noch nicht gefundenen
     Zahlung „Nochmals suchen“ und – hat die Suche nichts gefunden – „Keine Zahlung gefunden – trotzdem erledigt“. Ab 1.71
     „Bar bezahlt“ bei offen, „Buchung wird gesucht“ und „Buchung fehlt“; bei bar von Hand „Wieder offen“, laut Beleg
     „Doch nicht bar bezahlt“. */
  _zahlungKnoepfe(e, ka = null) {
    const r = e.rechnung;
    if (!r) return "";
    ka = ka || (this._d?.ziele || []).find((x) => x.ziel === "kontoauszuege");
    const k = [];
    const id = esc(e.id);
    // ab 1.67: Nochmals suchen – nur mit peBs Kontoauszüge und erkanntem Betrag (ohne Betrag wird nicht abgeglichen)
    const suchbar = !!this._d?.einstellungen?.kontoauszuege && !!r.betrag && (SUCHE_STAENDE.includes(r.stand) || !!r.ohne_buchung);
    const s = suchbar && e.zahlung_suche?.zeit && !(e.zahlung_vorschlaege || []).length ? e.zahlung_suche : null;
    if (r.ohne_buchung) { // ab 1.90.0: gleich beenden können, auch ohne vorher nochmals zu suchen
      k.push(`<button class="knopf klein" data-aktion="z-erledigt" data-dok="${id}" title="Die Zahlung steht nicht in den Kontoauszügen, ist aber erledigt (von einem anderen Konto, verrechnet …): abhaken und archivieren – ohne weitere Hinweise"><ha-icon icon="mdi:check-decagram-outline"></ha-icon>Trotzdem erledigt</button>`);
      if (r.richtung !== "ein") k.push(BAR_KNOPF(id));
      k.push(`<button class="knopf klein flach" data-aktion="z-keine" data-dok="${id}"><ha-icon icon="mdi:cancel"></ha-icon>Keine Zahlung nötig</button>`);
    } else if (s && r.stand !== "fehlt") k.push(`<button class="knopf klein" data-aktion="z-erledigt" data-dok="${id}" title="Die Zahlung steht nicht in den Kontoauszügen, ist aber erledigt (bar, von einem anderen Konto, verrechnet …): abhaken und archivieren – ohne „Buchung fehlt“ und ohne weitere Vorschläge"><ha-icon icon="mdi:check-decagram-outline"></ha-icon>Keine Zahlung gefunden – trotzdem erledigt</button>`);
    if (["ueberfaellig", "offen", "teilweise"].includes(r.stand) && r.richtung !== "ein") {
      // ab 1.98: GiroCode zum Scannen mit der Banking-App – IBAN frisch aus der Rechnung, geprüft mit den Kontoauszügen
      const giroAuf = this._giro.has(e.id);
      k.push(`<button class="knopf klein flach" data-aktion="z-giro" data-dok="${id}" aria-expanded="${giroAuf ? "true" : "false"}" title="GiroCode zum Scannen mit der Banking-App – Empfänger, IBAN, Betrag und Verwendungszweck sind dann ausgefüllt"><ha-icon icon="${giroAuf ? "mdi:chevron-up" : "mdi:qrcode"}"></ha-icon>GiroCode</button>`);
      // nach einer Suche ohne Treffer ist „trotzdem erledigt“ der Hauptknopf (ab 1.67)
      k.push(`<button class="knopf klein${s ? " flach" : ""}" data-aktion="z-bezahlt" data-dok="${id}"><ha-icon icon="mdi:check"></ha-icon>Als bezahlt markieren</button>`);
      k.push(BAR_KNOPF(id));
      k.push(`<button class="knopf klein flach" data-aktion="z-keine" data-dok="${id}"><ha-icon icon="mdi:cancel"></ha-icon>Keine Zahlung nötig</button>`);
    }
    if (r.stand === "vermutlich") { // ab 1.64.0: bestätigen, was vermutlich erledigt ist – archiviert wie sonst auch
      k.push(`<button class="knopf klein flach" data-aktion="z-bezahlt" data-dok="${id}" title="Als bezahlt markieren und archivieren"><ha-icon icon="mdi:check"></ha-icon>Als bezahlt markieren</button>`);
      k.push(`<button class="knopf klein flach" data-aktion="z-keine" data-dok="${id}"><ha-icon icon="mdi:cancel"></ha-icon>Keine Zahlung nötig</button>`);
    }
    if (r.stand === "markiert" && r.richtung !== "ein") k.push(BAR_KNOPF(id)); // ab 1.71: doch bar – nicht mehr suchen
    if (r.stand === "fehlt") {
      k.push(`<button class="knopf klein" data-aktion="z-bestaetigen" data-dok="${id}" title="Ist bezahlt, nur nicht in den Kontoauszügen (PayPal, von einem anderen Konto …): der Hinweis „Buchung fehlt“ geht weg"><ha-icon icon="mdi:check-all"></ha-icon>Als bezahlt markieren</button>`);
      if (r.richtung !== "ein") k.push(BAR_KNOPF(id));
      k.push(`<button class="knopf klein flach" data-aktion="z-offen" data-dok="${id}" title="Nicht bezahlt – wieder unter „Zu überweisen“"><ha-icon icon="mdi:undo-variant"></ha-icon>Wieder offen</button>`);
    }
    if (["markiert", "keine"].includes(r.stand) || (r.stand === "erledigt" && r.markiert) || (r.stand === "bar" && r.bar === "hand")) k.push(`<button class="knopf klein flach" data-aktion="z-offen" data-dok="${id}"><ha-icon icon="mdi:undo-variant"></ha-icon>Wieder offen</button>`);
    // ab 1.71: laut Auswertung bar bezahlt, stimmt aber nicht – dann wie jede andere Rechnung (zu überweisen, Buchung wird gesucht)
    if (r.stand === "bar" && r.bar === "beleg") k.push(`<button class="knopf klein flach" data-aktion="z-nicht-bar" data-dok="${id}" title="Die Auswertung sagt bar bezahlt – das stimmt nicht: wieder wie jede andere Rechnung behandeln"><ha-icon icon="mdi:cash-remove"></ha-icon>Doch nicht bar bezahlt</button>`);
    // ab 1.63: dieselbe Rechnung steht schon in der Liste – diese aussortieren bzw. zurückholen
    if ((DOPPELT_KNOPF.includes(r.stand) || r.ohne_buchung) && !e.zahlung && this._zahlungsEintraege().some((x) => x.id !== e.id && x.rechnung.stand !== "doppelt")) k.push(`<button class="knopf klein flach" data-aktion="z-doppelt-wahl" data-dok="${id}" aria-expanded="${this._zDoppeltWahl === e.id ? "true" : "false"}" title="Dieselbe Rechnung steht schon in der Liste – diese aussortieren"><ha-icon icon="mdi:content-duplicate"></ha-icon>Doppelt</button>`);
    if (r.stand === "doppelt") k.push(`<button class="knopf klein flach" data-aktion="z-nicht-doppelt" data-dok="${id}" title="Doch eine eigene Rechnung – zurück in die Liste"><ha-icon icon="mdi:undo-variant"></ha-icon>Nicht doppelt</button>`);
    if (suchbar) k.push(`<button class="knopf klein flach" data-aktion="z-suchen" data-dok="${id}" title="Jetzt mit peBs Kontoauszüge abgleichen und für diese Rechnung weiter gefasst suchen – auch lange nach der Fälligkeit und mit anderem Betrag"><ha-icon icon="mdi:magnify"></ha-icon>Nochmals suchen</button>`);
    const suche = e.zahlung ? this._kontoSuche(e.zahlung) : r.stand === "fehlt" || r.ohne_buchung ? this._kontoSuche({ gegenpartei: r.empfaenger, betrag: r.betrag }) : "";
    // (bis 1.66 hieß der Knopf bei „Buchung fehlt“ „Suchen“ – seit „Nochmals suchen“ wie sonst „Kontoauszüge“)
    if (ka?.ort && suche && (["bezahlt", "fehlt", "teilweise"].includes(r.stand) || r.ohne_buchung)) k.push(`<button class="knopf klein flach" data-aktion="kontoauszug" data-pfad="${esc(ka.ort.pfad)}" data-suche="${esc(suche)}"><ha-icon icon="mdi:bank-outline"></ha-icon>Kontoauszüge</button>`);
    const gesucht = s ? `<div class="klein z-gesucht"><ha-icon icon="mdi:magnify-remove-outline"></ha-icon>Nochmals gesucht ${esc(zeit(s.zeit))}${s.bis ? ` (Kontoauszüge bis ${esc(datum(s.bis))})` : ""}: ${Number(s.treffer) > 0 ? `${s.treffer === 1 ? "eine mögliche Zahlung" : `${esc(String(s.treffer))} mögliche Zahlungen`} – keine war es` : "keine passende Zahlung gefunden"}.</div>` : "";
    return gesucht + (k.length ? `<div class="knoepfe">${k.join("")}</div>` : "") + (this._zDoppeltWahl === e.id && r.stand !== "doppelt" ? this._doppeltWahlHtml(e) : "")
      + (this._giro.has(e.id) && zuUeberweisen(r) ? this._giroHtml(e) : "");
  }

  /* ab 1.98.0: GiroCode einer offenen Überweisung – direkt unter den Knöpfen der Zahlung. Die IBAN liest der
     Assistent bei jedem Öffnen frisch aus der Rechnung bzw. Mail (gespeichert wird keine) und prüft sie mit peBs
     Kontoauszüge (nur über eine Prüfsumme). Dazu die Angaben zum Kopieren, weitere IBANs der Rechnung zur Wahl,
     „Andere IBAN eintippen“ und „Als Bild speichern“. */
  _giroHtml(e) {
    const z = this._giro.get(e.id) || {};
    const id = esc(e.id);
    const kopf = `<div class="giro-kopf"><ha-icon icon="mdi:qrcode"></ha-icon><b>GiroCode</b><span class="klein">zum Scannen mit deiner Banking-App</span></div>`;
    const hilfe = this._hilfe(`giro:${e.id}`, "GiroCode – so geht's", [
      `Der Code enthält <b>Empfänger, IBAN, Betrag und Verwendungszweck</b> dieser Zahlung (Standard „GiroCode“ bzw. EPC-QR-Code). In deiner Banking-App die Überweisung per QR-Code bzw. Foto öffnen und den Code scannen – das Formular ist ausgefüllt, du prüfst und gibst frei. Ändern kannst du dort noch alles.`,
      `<b>Auf demselben Handy</b> lässt sich der Code nicht abfotografieren: die Karte am PC oder Tablet öffnen und mit dem Handy scannen. Kann deine Banking-App Bilder öffnen, geht auch „Als Bild speichern“; sonst die Angaben mit einem Tipp einzeln kopieren.`,
      `<b>Woher die IBAN kommt:</b> Der Assistent liest sie bei jedem Öffnen frisch aus der Rechnung (bei Mails aus dem Mailtext) und prüft Länge und Prüfziffer – gespeichert wird sie nicht. Deine eigene Bankverbindung („Ihre IBAN“, „Ihr Konto“ …) und deine Konten aus peBs Kontoauszüge kommen nicht in den Code. Stehen mehrere IBANs drauf, wählst du unten; findet er keine (etwa bei einem unscharfen Scan), tippst du sie von der Rechnung ab.`,
      `<b>Geprüft mit peBs Kontoauszüge</b> – nur über eine Prüfsumme, die IBAN selbst geht dort nicht hin: <b>Bekannt</b> heißt, mit dieser IBAN gab es schon Buchungen. <b>Neu</b> heißt, noch keine – bei einer neuen Firma normal. <b class="rot">Achtung</b> heißt: An diesen Empfänger gingen deine Überweisungen bisher an eine andere IBAN. So sehen gefälschte Rechnungen aus – dann nicht bezahlen, sondern beim Empfänger nachfragen, über eine Telefonnummer, die du schon kennst.`,
      `<b>Empfängerüberprüfung:</b> Deine Bank prüft seit Oktober 2025 vor jeder Überweisung, ob Name und IBAN zusammenpassen. Meldet die App, dass der Name nicht passt, nicht einfach bestätigen.`,
      `<b>Danach:</b> „Als bezahlt markieren“ – oder einfach warten: Mit dem Verwendungszweck aus dem Code findet der Abgleich die Überweisung nach dem nächsten Import in peBs Kontoauszüge selbst.`,
    ]);
    if (z.laedt && !z.daten) return `<div class="giro" data-anker="giro:${id}">${kopf}<div class="klein ent-dok-laedt"><ha-icon icon="mdi:timer-sand"></ha-icon> Wird erstellt – der Assistent liest die IBAN aus der Rechnung …</div></div>`;
    if (z.fehler && !z.daten) return `<div class="giro" data-anker="giro:${id}">${kopf}<div class="hinweis-box fehler"><ha-icon icon="mdi:alert-outline"></ha-icon><div>${esc(z.fehler)}<div class="knoepfe"><button class="knopf klein flach" data-aktion="z-giro" data-dok="${id}" data-wert="neu"><ha-icon icon="mdi:restart"></ha-icon>Erneut versuchen</button></div></div></div>${hilfe}</div>`;
    const d = z.daten || {};
    const betrag = Number(d.betrag) > 0 ? Number(d.betrag) : 0;
    const felder = [
      ["Empfänger", d.name],
      ["IBAN", d.iban_anzeige, d.iban],
      d.bic && ["BIC", d.bic],
      ["Betrag", betrag ? euro(betrag) : "", betrag ? betrag.toFixed(2).replace(".", ",") : ""],
      [d.rf ? "Referenz" : "Verwendungszweck", d.zweck],
    ].filter((x) => x && x[1]).map(([n, w, kopie]) => `<div class="giro-feld"><span class="klein">${esc(n)}</span><button class="link giro-wert" data-aktion="z-kopieren" data-wert="${esc(kopie || w)}" title="${esc(n)} kopieren"><span>${esc(w)}</span><ha-icon icon="mdi:content-copy"></ha-icon></button></div>`).join("");
    const p = d.pruefung;
    const [klasse, icon] = GIRO_PRUEFUNG[p?.art] || ["", "mdi:information-outline"];
    const pruefung = p ? `<div class="hinweis-box giro-pruefung ${klasse}"><ha-icon icon="${icon}"></ha-icon><div>${esc(p.text)}</div></div>` : "";
    const andere = (d.kandidaten || []).filter((k) => k.iban !== d.iban);
    const wahl = andere.length ? `<div class="klein giro-andere">${d.quelle === "hand" ? "Auf der Rechnung" : "Weitere IBAN auf der Rechnung"}: ${andere.map((k) => `<button class="chip" data-aktion="z-giro" data-dok="${id}" data-wert="${esc(k.iban)}" title="GiroCode mit dieser IBAN"><ha-icon icon="${(GIRO_PRUEFUNG[k.art] || [])[1] || "mdi:bank-outline"}"></ha-icon>${esc(k.anzeige)}</button>`).join(" ")}</div>` : "";
    const w = this._form[`giro:${e.id}`] || {};
    const eingabe = !d.iban || z.eintippen ? `<div class="giro-eingabe"><input data-key="giro:${id}" data-feld="iban" placeholder="IBAN von der Rechnung abschreiben" value="${esc(w.iban || "")}" autocomplete="off" autocapitalize="characters" spellcheck="false"><button class="knopf klein" data-aktion="z-giro-hand" data-dok="${id}"><ha-icon icon="mdi:qrcode-plus"></ha-icon>GiroCode erstellen</button></div>${z.eingabe_fehler ? `<div class="klein rot">${esc(z.eingabe_fehler)}</div>` : ""}` : "";
    const knoepfe = [
      d.qr?.length && `<button class="knopf klein flach" data-aktion="z-giro-bild" data-dok="${id}"><ha-icon icon="mdi:image-move"></ha-icon>Als Bild speichern</button>`,
      d.iban && !z.eintippen && `<button class="knopf klein flach" data-aktion="z-giro-eintippen" data-dok="${id}"><ha-icon icon="mdi:form-textbox"></ha-icon>Andere IBAN eintippen</button>`,
      `<button class="knopf klein flach" data-aktion="z-giro" data-dok="${id}"><ha-icon icon="mdi:chevron-up"></ha-icon>GiroCode schließen</button>`,
    ].filter(Boolean).join("");
    const hinweis = d.hinweis ? `<div class="klein giro-hinweis">${esc(d.hinweis)}</div>` : "";
    const fehler = d.fehler ? `<div class="hinweis-box fehler"><ha-icon icon="mdi:alert-outline"></ha-icon><div>${esc(d.fehler)}</div></div>` : "";
    const laedt = z.laedt ? `<div class="klein ent-dok-laedt"><ha-icon icon="mdi:timer-sand"></ha-icon> Wird neu erstellt …</div>` : "";
    return `<div class="giro" data-anker="giro:${id}">${kopf}${laedt}
      <div class="giro-inhalt">${d.qr?.length ? `<div class="giro-bild">${giroSvg(d.qr)}</div>` : ""}<div class="giro-felder">${felder}${pruefung}</div></div>
      ${fehler}${hinweis}${wahl}${eingabe}<div class="knoepfe">${knoepfe}</div>${hilfe}</div>`;
  }

  /* GiroCode holen (Websocket pebs_assistent/girocode) – mit iban die gewählte bzw. eingetippte. */
  async _giroHolen(id, iban = "") {
    const z = this._giro.get(id) || {};
    this._giro.set(id, { ...z, laedt: true, fehler: "", eingabe_fehler: "" });
    this._render();
    try {
      const r = await this._hass.callWS({ type: `${DOMAIN}/girocode`, eintrag: id, ...(iban ? { iban } : {}) });
      if (r?.ok === false && r.eingabe) this._giro.set(id, { ...z, laedt: false, eingabe_fehler: r.fehler || "IBAN stimmt nicht.", eintippen: true });
      else if (r?.ok === false) this._giro.set(id, { laedt: false, fehler: r.fehler || "GiroCode nicht möglich." });
      else {
        this._giro.set(id, { laedt: false, daten: r });
        if (iban) delete this._form[`giro:${id}`];
      }
    } catch (err) {
      this._giro.set(id, { ...z, laedt: false, fehler: z.daten ? "" : (err?.message || String(err)), eingabe_fehler: z.daten ? (err?.message || String(err)) : "" });
    }
    this._render();
  }

  // ------------------------------------------------------------------ Doppelte Rechnungen (ab 1.63.0)

  /* Als doppelt aussortierte Einträge, deren behaltene Zahlung id ist. */
  _doppelVon(id) { return this._zahlungsEintraege().filter((x) => x.rechnung.stand === "doppelt" && x.rechnung.doppelt_von === id); }

  /* Gruppe im Reiter Zahlungen, in der ein Eintrag steht (für den Sprung zwischen Doppel und behaltener Zahlung). */
  _zGruppeVon(e) { return zGruppe(e?.rechnung); }

  /* Unter dem Text eines Doppels: warum aussortiert und wie es um die behaltene Zahlung steht. */
  _doppeltInfoHtml(r) {
    const h = r.doppelt_zu;
    const teile = [r.doppelt_grund ? `Grund: ${r.doppelt_grund}` : "", h ? (h.text ? `Die behaltene: ${h.text}` : "") : "Die behaltene steht nicht mehr in der Liste – beim nächsten Abgleich kommt diese zurück."].filter(Boolean);
    return teile.length ? `<div class="klein z-doppelt-info">${esc(teile.join(" · "))}</div>` : "";
  }

  /* Wofür „Doppelt“ zur Auswahl stellt: die anderen Zahlungen, ähnlichste zuerst – gleicher Betrag, gleicher
     Verwendungszweck, ein Wort im Empfänger oder Titel gemeinsam, dann nach Abstand des Datums. */
  _doppeltKandidaten(e) {
    const r = e.rechnung || {};
    const stopp = new Set(["gmbh", "und", "der", "die", "das", "von", "für", "fuer", "rechnung", "zahlung", "mbh", "co", "kg", "ag"]);
    const woerter = (x) => new Set(String(`${x.rechnung?.empfaenger || ""} ${this._titelVon(x)}`).toLowerCase().split(/[^a-z0-9äöüß]+/).filter((w) => w.length >= 3 && !stopp.has(w)));
    const nummer = (z) => String(z || "").toLowerCase().replace(/[^a-z0-9]/g, "");
    const tag = (x) => Date.parse(x.rechnung?.datum || x.auswertung?.datum || x.rechnung?.faellig || "") || 0;
    const meine = woerter(e);
    const t0 = tag(e);
    return this._zahlungsEintraege().filter((x) => x.id !== e.id && x.rechnung.stand !== "doppelt").map((x) => {
      const rx = x.rechnung;
      let punkte = 0;
      if (r.betrag && rx.betrag && Math.abs(Number(r.betrag) - Number(rx.betrag)) < 0.005) punkte += 4;
      if (r.zweck && rx.zweck && nummer(r.zweck) === nummer(rx.zweck)) punkte += 3;
      const ihre = woerter(x);
      if ([...meine].some((w) => ihre.has(w))) punkte += 2;
      return { x, punkte, abstand: t0 && tag(x) ? Math.abs(t0 - tag(x)) : Infinity };
    }).sort((a, b) => b.punkte - a.punkte || a.abstand - b.abstand).slice(0, 6).map((k) => k.x);
  }

  /* „Doppelt – zu welcher Zahlung?“ (unter den Knöpfen): je Kandidat ein Knopf, der diese Zahlung aussortiert. */
  _doppeltWahlHtml(e) {
    const zeile = (x) => {
      const rx = x.rechnung;
      const titel = this._titelVon(x);
      const woher = `${x.mail ? "E-Mail" : x.auswertung?.art || "Dokument"}${x.auswertung?.datum ? ` vom ${datum(x.auswertung.datum)}` : ""}`;
      const angaben = [rx.betrag ? euro(rx.betrag) : "Betrag ?", woher, RECHNUNG_STAND[rx.stand]?.[3] || ""].filter(Boolean).join(" · ");
      return `<button class="z-dw-zeile" data-aktion="z-doppelt" data-dok="${esc(e.id)}" data-von="${esc(x.id)}"><ha-icon icon="${x.mail ? "mdi:email-outline" : "mdi:file-document-outline"}"></ha-icon><span><b>${esc(rx.empfaenger || titel)}</b>${rx.empfaenger && titel !== rx.empfaenger ? `<span class="klein">${esc(titel)}</span>` : ""}<span class="klein">${esc(angaben)}</span></span></button>`;
    };
    const kandidaten = this._doppeltKandidaten(e);
    return `<div class="z-doppelt-wahl" data-anker="dw:${esc(e.id)}"><b>Doppelt – zu welcher Zahlung?</b>
      <div class="klein">Diese hier wird aussortiert: Zahlungsaufgabe „nichts zu tun“, ohne weitere offene Aufgaben archiviert, zählt nicht mehr in der Summe. Bezahlt wird nur die gewählte. „Nicht doppelt“ holt sie jederzeit zurück.</div>
      ${kandidaten.length ? `<div class="z-dw-liste">${kandidaten.map(zeile).join("")}</div>` : `<div class="klein">Keine andere Zahlung in der Liste.</div>`}
      <div class="knoepfe"><button class="knopf klein flach" data-aktion="z-doppelt-nein"><ha-icon icon="mdi:close"></ha-icon>Abbrechen</button></div></div>`;
  }

  /* Im Persönlichen Assistenten öffnen (aus der Karte „peBs Zahlungen“): ein Dokument aufgeklappt, sonst die Karte. */
  async _imAssistenten(id = null) {
    const pa = window.pebsAssistent;
    let ok = false;
    if (id && pa?.oeffnen) ok = await pa.oeffnen(this._hass, { ansicht: "dokument", dokument: id, zurueck: location.pathname + location.search, zurueckText: `Zurück zu „${this._config?.titel || "Zu überweisen"}“`, herkunft: "Zahlungen" });
    else if (pa?.ort) {
      try { const ort = await pa.ort(this._hass); if (ort?.pfad && pfadOk(ort.pfad) && ort.darf !== false) { navigieren(ort.pfad); ok = true; } } catch (_err) { ok = false; }
    }
    if (!ok) this._meldung("Die Karte des Persönlichen Assistenten steht auf keinem Dashboard.", true);
  }

  _wannOptionen() {
    const e = this._d?.einstellungen || {};
    const uhr = { mittag: "12:00", abend: "18:00", morgen: "07:00", ...(e.auftrag_uhrzeiten || {}) };
    const jetzt = new Date();
    const hm = `${String(jetzt.getHours()).padStart(2, "0")}:${String(jetzt.getMinutes()).padStart(2, "0")}`;
    const opt = [["sofort", this._d?.sofort?.aktiv ? "Sofort" : "Sofort (ohne Token: beim nächsten Lauf)"]];
    for (const n of e.auftrag_stunden || [1, 2, 3, 6, 12]) opt.push([`stunden:${n}`, n === 1 ? "In 1 Stunde" : `In ${n} Stunden`]);
    if (hm < uhr.mittag) opt.push(["mittag", `Heute Mittag (${uhr.mittag})`]);
    if (hm < uhr.abend) opt.push(["abend", `Heute Abend (${uhr.abend})`]);
    opt.push(["morgen", `${hm < uhr.morgen ? "Heute" : "Morgen"} früh (${uhr.morgen})`]);
    opt.push(["lauf", `Mit dem nächsten Lauf${e.naechster_lauf ? ` (${zeit(e.naechster_lauf)})` : ""}`]);
    return opt;
  }

  /* Stand einer Rückfrage in Worten; kurz für die Zeile unter „Rückfragen an Claude“. */
  _auftragStand(x, kurz = false) {
    const e = this._d?.einstellungen || {};
    const lauf = `beim nächsten Lauf${e.naechster_lauf ? ` (${zeit(e.naechster_lauf)})` : ""}`;
    return {
      geplant: `geplant für ${zeit(x.faellig)}`,
      faellig: x.wann === "lauf" || !this._d?.sofort?.aktiv ? lauf : "Claude wird gestartet …",
      laeuft: kurz ? "Claude arbeitet daran" : `Claude arbeitet daran (seit ${zeit(x.gestartet)})`,
      beantwortet: `beantwortet ${zeit(x.beantwortet)}`,
      abgebrochen: "abgebrochen",
      fehler: kurz ? "nicht beantwortet" : x.fehler || "nicht beantwortet",
    }[x.status] || x.status;
  }

  _auftragHtml(x, d = null) {
    const e = this._d.einstellungen || {};
    const stand = this._auftragStand(x);
    const offen = ["geplant", "faellig", "laeuft"].includes(x.status);
    const neu = x.status === "beantwortet" && (!x.gelesen || this._neuGezeigt.has(x.id));
    let html = `<div class="auftrag ${neu ? "neu" : ""}" data-anker="auftrag:${esc(x.id)}"><div class="q"><ha-icon icon="mdi:account-question-outline"></ha-icon><div><div>${esc(x.text).replace(/\n/g, "<br>")}</div><div class="klein">${esc(stand)}</div></div></div>`;
    if (x.antwort) {
      const pl = e.paperless_url;
      const quellen = (x.quellen || []).map((q) => (pl ? `<a href="${esc(pl)}/documents/${Number(q.paperless_id)}/details" target="_blank" rel="noopener">${esc(q.titel || `Paperless #${q.paperless_id}`)}</a>` : esc(q.titel || `Paperless #${q.paperless_id}`))).join(" · ");
      const vorschlaege = (x.vorschlaege || []).map((v, i) => `<div class="vorschlag"><ha-icon icon="mdi:lightbulb-on-outline"></ha-icon><div><div>„${esc(v.aufgabe_text)}“ → <b>${esc(STATUS_NAME[v.status] || v.status)}</b>${v.notiz ? ` – ${esc(v.notiz)}` : ""}</div>${v.uebernommen ? `<div class="klein gruen">übernommen ${esc(zeit(v.uebernommen))}</div>` : `<button class="knopf klein" data-aktion="uebernehmen" data-auftrag="${esc(x.id)}" data-nr="${i}"><ha-icon icon="mdi:check"></ha-icon>Übernehmen</button>`}</div></div>`).join("");
      const vg = x.vergleich && d && !d.frage ? `<div class="klein gruen">Vorher → nachher oben im Dokument eingetragen.</div>` : "";
      // Aufräum-Auftrag aus peBs Paperless-Ordnung (ab 1.39.0): Stand des Eintragens; Details, Vorschläge und
      // Rückgängig stehen in der Karte Paperless-Ordnung unter dem Befund
      const pe = x.paperless ? x.paperless_ergebnis : null;
      const plZeile = !x.paperless ? "" : pe
        ? `<div class="klein gruen">In Paperless eingetragen: ${(pe.geaendert || []).length} Dokument${(pe.geaendert || []).length === 1 ? "" : "e"} geändert${(pe.uebersprungen || []).length ? `, ${pe.uebersprungen.length} übersprungen` : ""}${(pe.fehler || []).length ? `, ${pe.fehler.length} mit Fehler` : ""} – Einzelheiten, Vorschläge und „Rückgängig“ ${d && d.pfad ? `<a href="${esc(d.pfad)}">in der Paperless-Ordnung</a>` : "in der Paperless-Ordnung"} unter dem Befund.</div>`
        : (x.paperless_stand === "laeuft" ? `<div class="klein">Wird gerade in Paperless eingetragen …</div>` : "");
      html += `<div class="a-antwort"><ha-icon icon="mdi:robot-outline"></ha-icon><div><div class="antwort-text">${esc(x.antwort).replace(/\n/g, "<br>")}</div>${quellen ? `<div class="klein">Quellen: ${quellen}</div>` : ""}${vg}${plZeile}${vorschlaege}${this._termineHtml(x)}${this._erledigtHtml(x)}</div></div>`;
      html += this._antwortWg(x, d);
    }
    html += `<div class="knoepfe"><button class="knopf klein flach ${offen ? "" : "rot"}" data-aktion="${offen ? "auftrag-abbrechen" : "auftrag-entfernen"}" data-auftrag="${esc(x.id)}">${offen ? "Abbrechen" : "Entfernen"}</button></div></div>`;
    return html;
  }

  /* ab 1.60: Termine, die Claude zu dieser Rückfrage im Kalender verschoben oder geprüft hat – mit „Rückgängig“. */
  _termineHtml(x) {
    return (x.termine || []).map((t, i) => {
      const titel = `„${esc(t.titel)}“${t.kalender_name ? ` <span class="klein">(${esc(t.kalender_name)})</span>` : ""}`;
      let icon = "mdi:calendar-check";
      let klasse = "";
      let kopf;
      if (t.zurueck) { icon = "mdi:calendar-refresh"; kopf = `<b>Zurückgenommen:</b> ${titel} steht wieder auf <b>${esc(t.vorher_text)}</b>`; }
      else if (t.status === "verschoben") kopf = `<b>Termin verschoben:</b> ${titel} von ${esc(t.vorher_text)} auf <b>${esc(t.nachher_text)}</b>`;
      else if (t.status === "schon_so") kopf = `<b>Termin geprüft:</b> ${titel} steht schon auf <b>${esc(t.nachher_text)}</b> – nichts geändert`;
      else { icon = "mdi:calendar-alert"; klasse = "fehler"; kopf = `<b>Nicht verschoben:</b> ${titel} – ${esc(t.fehler || "Fehler")}`; }
      const unten = [
        t.abgehakt && !t.zurueck ? "Aufgabe dazu abgehakt" : "",
        t.zurueck ? `zurückgenommen ${esc(zeit(t.zurueck))}` : t.status === "verschoben" ? `verschoben ${esc(zeit(t.zeit))}` : "",
        t.link ? `<a href="${esc(t.link)}" target="_blank" rel="noopener">In Google Kalender öffnen</a>` : "",
      ].filter(Boolean).join(" · ");
      const knopf = t.status === "verschoben" && !t.zurueck ? `<button class="knopf klein flach" data-aktion="termin-zurueck" data-auftrag="${esc(x.id)}" data-nr="${i}"><ha-icon icon="mdi:undo-variant"></ha-icon>Rückgängig</button>` : "";
      return `<div class="termin ${klasse}"><ha-icon icon="${icon}"></ha-icon><div><div>${kopf}</div>${unten ? `<div class="klein">${unten}</div>` : ""}${knopf}</div></div>`;
    }).join("");
  }

  /* ab 1.68: Claude hat den Eintrag der anderen peBs-Karte abgehakt (z. B. einen Hinweis in peBs Kontoauszüge), weil die
     Frage sagt, dass er erledigt ist – mit „Rückgängig“; sonst warum nicht bzw. dass es zurückgenommen ist. */
  _erledigtHtml(x) {
    const r = x.erledigt;
    if (!r || !r.text) return "";
    if (r.zurueck) return `<div class="termin"><ha-icon icon="mdi:undo-variant"></ha-icon><div><div><b>Zurückgenommen:</b> ${esc(r.zurueck_text || "Der Eintrag steht wieder offen.")}</div><div class="klein">${esc(zeit(r.zurueck))}</div></div></div>`;
    if (!r.ok) return `<div class="termin fehler"><ha-icon icon="mdi:alert-circle-outline"></ha-icon><div><div><b>Nicht abgehakt:</b> ${esc(r.text)}</div></div></div>`;
    return `<div class="termin"><ha-icon icon="mdi:check-circle-outline"></ha-icon><div><div><b>Von Claude abgehakt:</b> ${esc(r.text)}</div><div class="klein">${esc(zeit(r.zeit))}</div><button class="knopf klein flach" data-aktion="erledigt-zurueck" data-auftrag="${esc(x.id)}"><ha-icon icon="mdi:undo-variant"></ha-icon>Rückgängig</button></div></div>`;
  }

  // ------------------------------------------------------------------ Weitergeben: Kopieren, Teilen, Als Aufgabe

  /* peBs-Verbund (ab 1.72.0): „Dazu in anderen Integrationen“ unter Dokument bzw. Mail. Die Bezüge (Paperless-Kennung,
     zugeordnete Buchung, Rechnungs- und Kunden-/Vertragsnummern) setzt die Zentrale selbst ein; der Schlüssel ist der aus
     „Weitergeben“ (daran hängen Aufgaben aus „Als Aufgabe“). */
  _verbundZeile(art, e) {
    if (!e || !e.id || !e.auswertung) return "";
    const schluessel = PebsWeitergeben.schluessel({ quelle: HERKUNFT, id: `${art}:${e.id}` });
    return PebsVerbund.html(this, { herkunft: DOMAIN, id: e.id, schluessel });
  }

  /* Auswertung eines Dokuments: Eckdaten, Zusammenfassung, was zu tun ist, Aufgaben, Hinweise, Zahlung. */
  _auswertungWg(d) {
    const a = d.auswertung || {};
    const h = a.handlung || {};
    const titel = this._titelVon(d);
    const fuer = this._personVon(d).name;
    const kopf = [a.absender, a.datum ? datum(a.datum) : "", a.art, fuer ? `für ${fuer}` : ""].filter(Boolean).join(" · ");
    const stufe = { muss: "Du musst etwas tun", sollte: "Du solltest etwas tun", nein: "Nichts zu tun" }[h.stufe] || "";
    const aufgaben = (d.aufgaben || []).filter((x) => !x.geloescht).map((x) => `• ${x.text}${x.stufe ? ` (${x.stufe}${x.bis ? `, bis ${datum(x.bis)}` : ""})` : x.bis ? ` (bis ${datum(x.bis)})` : ""}${x.erledigt ? ` – ${STATUS_OHNE_TUN[x.status] ? STATUS_NAME[x.status] : "erledigt"}` : ""}${x.notiz ? ` – ${x.notiz}` : ""}`);
    const eck = (a.eckdaten || []).map((x) => `• ${x.name}: ${x.wert}`);
    const vergleich = (d.vergleich || []).map((v) => `• ${v.zeile}`);
    const text = [
      kopf,
      vergleich.length ? `Vorher → nachher:\n${vergleich.join("\n")}` : "",
      a.zusammenfassung,
      h.text ? `${stufe ? `${stufe}: ` : ""}${h.text}` : "",
      aufgaben.length ? `Aufgaben:\n${aufgaben.join("\n")}` : "",
      eck.length ? `Eckdaten:\n${eck.join("\n")}` : "",
      a.hinweis ? `Hinweis: ${a.hinweis}` : "",
      a.sicherheit === "niedrig" ? "Die Auswertung ist unsicher – bitte das Dokument selbst ansehen." : "",
      d.zahlung ? `${d.zahlung.richtung === "ein" ? "Eingegangen" : "Bezahlt"} am ${datum(d.zahlung.datum)}: ${d.zahlung.gegenpartei}, ${euro(d.zahlung.betrag)}${d.zahlung.vollstaendig === false ? ` (Teilzahlung, Rechnung ${euro(d.zahlung.rechnung)})` : ""} (laut peBs Kontoauszüge)` : d.rechnung ? `Zahlung: ${d.rechnung.text}` : "",
    ].filter(Boolean).join("\n\n");
    const tun = ["muss", "sollte"].includes(h.stufe) && h.text && !["erledigt", "nein"].includes(d.handlung);
    return PebsWeitergeben.knoepfe(this, { id: `dok:${d.id}`, titel: `Dokument: ${titel}`, aufgabe: tun ? `${titel}: ${h.text}` : titel, text, quelle: HERKUNFT, tags: ["Dokumente"], fragen: false });
  }

  /* Antwort von Claude: Kopieren nimmt nur die Antwort; Teilen und Aufgabe mit Dokument, Frage, Quellen, Vorschlägen. */
  _antwortWg(x, d) {
    const dok = d ? (d.frage ? d.titel || "" : this._titelVon(d)) : "";
    const quellen = (x.quellen || []).map((q) => `• ${q.titel || `Paperless #${q.paperless_id}`}`);
    const vorschlaege = (x.vorschlaege || []).map((v) => `• „${v.aufgabe_text}“ → ${STATUS_NAME[v.status] || v.status}${v.notiz ? ` – ${v.notiz}` : ""}${v.uebernommen ? " (übernommen)" : ""}`);
    const termine = (x.termine || []).map((t) => `• ${t.titel}: ${t.zurueck ? `zurückgenommen, wieder ${t.vorher_text}` : t.status === "verschoben" ? `verschoben von ${t.vorher_text} auf ${t.nachher_text}` : t.status === "schon_so" ? `steht schon auf ${t.nachher_text}` : `nicht verschoben (${t.fehler || "Fehler"})`}`);
    const text = [
      dok ? `Dokument: ${dok}` : "",
      `Frage${x.erstellt ? ` (${zeit(x.erstellt)})` : ""}:\n${x.text || ""}`,
      `Antwort von Claude${x.beantwortet ? ` (${zeit(x.beantwortet)})` : ""}:\n${x.antwort || ""}`,
      termine.length ? `Termine:\n${termine.join("\n")}` : "",
      x.erledigt && x.erledigt.ok && !x.erledigt.zurueck ? `Von Claude abgehakt: ${x.erledigt.text}` : "",
      vorschlaege.length ? `Vorschläge:\n${vorschlaege.join("\n")}` : "",
      quellen.length ? `Quellen:\n${quellen.join("\n")}` : "",
    ].filter(Boolean).join("\n\n");
    const frage = String(x.text || "").split("\n")[0];
    const herkunft = d && d.frage ? d.herkunft : "";
    const zumEintrag = d && d.frage && d.kontext ? `Zum Eintrag${herkunft ? ` aus ${herkunft}` : ""}:\n${d.kontext}` : "";
    return PebsWeitergeben.knoepfe(this, { id: `auftrag:${x.id}`, titel: `${herkunft ? "Frage an Claude" : "Rückfrage an Claude"}${dok ? `: ${dok}` : ""}`, aufgabe: dok ? `${dok}: ${frage}` : frage, text: [text, zumEintrag].filter(Boolean).join("\n\n"), kopieren: x.antwort || "", quelle: herkunft || HERKUNFT, tags: herkunft ? [] : ["Dokumente"], fragen: false });
  }

  /* oben: Rückfragen, deren neue Antwort schon ganz oben im Dokument steht. */
  _rueckfrageHtml(d, oben = []) {
    const entwurf = this._entwurf[d.id] || {};
    const opt = this._wannOptionen();
    const wahl = opt.some(([k]) => k === entwurf.wann) ? entwurf.wann : "sofort";
    let html = `<h4 data-anker="rf:${esc(d.id)}"><ha-icon icon="mdi:chat-question-outline"></ha-icon> Rückfrage an Claude</h4>`;
    html += (d.auftraege || []).filter((x) => !oben.includes(x)).map((x) => this._auftragHtml(x, d)).join("");
    // data-pebs-x="": ein normales Feld. Wegen „Such …“ im Beispieltext hielt der Baustein „✕ zum Leeren“ es sonst für
    // ein Suchfeld und maß es aus, bevor die Karte fertig gezeichnet war – die Seite sprang dabei ganz nach oben.
    html += `<textarea class="feld" name="frage" data-pebs-x="" data-dok="${esc(d.id)}" rows="2" placeholder="Frage oder Auftrag, z. B. „Such in den Kontoauszügen, ob das bezahlt ist.“">${esc(entwurf.text || "")}</textarea>
      <div class="frage-zeile"><select class="feld" name="wann" data-dok="${esc(d.id)}">${opt.map(([k, n]) => `<option value="${k}" ${k === wahl ? "selected" : ""}>${esc(n)}</option>`).join("")}</select>
      <button class="knopf klein" data-aktion="fragen" data-dok="${esc(d.id)}"><ha-icon icon="mdi:send"></ha-icon>Senden</button></div>`;
    return html;
  }

  _detailHtml(d) {
    const a = d.auswertung || {};
    const e = this._d.einstellungen || {};
    const ab = d.ablage || {};
    const ansehenAuf = this._entDokAuf.has(`dok:${d.id}`);
    let html = `<div class="detail">`;
    // Neue Antworten zuerst – deretwegen wurde das Dokument meist aufgeklappt
    const neue = this._neueAntworten(d);
    if (neue.length) html += `<div class="neue-antworten" data-anker="neu:${esc(d.id)}"><h4><ha-icon icon="mdi:robot-outline"></ha-icon> ${neue.length === 1 ? "Neue Antwort" : "Neue Antworten"} von Claude</h4>${neue.map((x) => this._auftragHtml(x, d)).join("")}</div>`;
    if (d.herkunft?.pfad) html += `<div class="herkunft-zeile"><button class="knopf klein flach" data-aktion="ort" data-pfad="${esc(d.herkunft.pfad)}"><ha-icon icon="mdi:arrow-left"></ha-icon>Zurück zu „${esc(d.herkunft.text)}“</button><span class="klein">dort hochgeladen</span></div>`;
    if (d.aus_mail?.id) html += `<div class="herkunft-zeile"><button class="knopf klein flach" data-aktion="zeige-mail" data-dok="${esc(d.aus_mail.id)}"><ha-icon icon="mdi:email-outline"></ha-icon>Aus der E-Mail „${esc(d.aus_mail.betreff || "")}“</button><span class="klein">${esc(d.aus_mail.von || "")}</span></div>`;
    const ents = this._entsFuerDok(d);
    if (ents.length) html += `<div class="ent-im-dok"><h4><ha-icon icon="mdi:scale-balance"></ha-icon> Jetzt entscheiden</h4>${ents.map((x) => this._entHtml(x.a, x.g, x.e, false, "dok-")).join("")}</div>`;
    else if (d.ziel_hinweis === "fahrtenbuch" && !(d.weitergaben || []).some((w) => w.ziel === "fahrtenbuch" && ["ok", "hinweis", "fehler"].includes(w.status))) html += `<div class="hinweis"><ha-icon icon="mdi:gas-station"></ha-icon>Sobald Paperless den Beleg gelesen hat, schlägt das Fahrtenbuch die Tankung vor – eintragen dann gleich hier (meist 1–2 Minuten).</div>`;
    if (d.status === "fehler" || d.fehler) html +=`<div class="hinweis-box fehler"><ha-icon icon="mdi:alert-circle-outline"></ha-icon><div><b>${esc(d.fehler || "Fehler")}</b></div></div>`;
    if (d.warnung) html += `<div class="hinweis-box warnung"><ha-icon icon="mdi:alert-outline"></ha-icon><div>${esc(d.warnung)}</div></div>`;
    html += this._dubletteFrageHtml(d); // ab 1.87.0
    html += this._pdfSchutzHtml(d);
    if (!d.auswertung) {
      html += this._verteilungHtml(d);
      const reihe = d.status === "paperless" && d.paperless_stand === "wartet" ? " – Paperless liest die Dateien nacheinander." : "";
      if (d.art_fest !== "finanzguru") html += `<div class="hinweis"><ha-icon icon="${statusIcon(d)}"></ha-icon>${esc(d.status_text)}${reihe}${d.status === "wartet" ? ` – ${esc(this._sofortSatz())}` : ""}</div>`;
    } else {
      if (d.warte_auf_neu) html += `<div class="hinweis"><ha-icon icon="mdi:timer-sand"></ha-icon>Wird neu ausgewertet – ${esc(this._sofortSatz())}</div>`;
      html += this._vergleichHtml(d);
      html += `<p class="zusammenfassung" data-anker="zus:${esc(d.id)}">${esc(a.zusammenfassung).replace(/\n/g, "<br>")}</p>`;
      html += this._ablesenHtml(d); // ab 1.103.0
      html += this._handlungHtml(a.handlung || {}, d);
      const aufgaben = (d.aufgaben || []).filter((x) => !x.geloescht && !(x.system === "weiterleiten" && !x.erledigt)); // offene Frage: im Kasten „Weiterleiten an?“
      if (aufgaben.length) html += aufgaben.map((x) => this._aufgabeHtml(x, d, false)).join("");
      // ab 1.52: bei Rechnungen Rechnungsdatum und Fälligkeit gleich bei den Eckdaten (für die Zuordnung der Zahlung)
      const eck = [...(a.eckdaten || [])];
      const rDatum = d.rechnung?.datum || (d.rechnung ? a.datum : "");
      if (d.rechnung && rDatum && !eck.some((x) => /datum/i.test(x.name || ""))) eck.unshift({ name: "Rechnungsdatum", wert: datum(rDatum) });
      if (d.rechnung?.faellig && d.rechnung.faellig !== rDatum && !eck.some((x) => /fällig|faellig/i.test(x.name || ""))) eck.splice(1, 0, { name: "Fällig am", wert: datum(d.rechnung.faellig) });
      if (eck.length) html += `<table class="eck" data-anker="eck:${esc(d.id)}">${eck.map((x) => `<tr><td>${esc(x.name)}</td><td>${esc(x.wert)}</td></tr>`).join("")}</table>`;
      if (a.hinweis) html += `<div class="hinweis"><ha-icon icon="mdi:information-outline"></ha-icon>${esc(a.hinweis)}</div>`;
      if (a.sicherheit === "niedrig") html += `<div class="hinweis"><ha-icon icon="mdi:help-circle-outline"></ha-icon>Die Auswertung ist unsicher – bitte das Dokument selbst ansehen.</div>`;
      html += this._verteilungHtml(d); // ab 1.85.0
      html += this._belegDokHtml(d); // ab 1.106.0: Belegformular (peBs Einkäufe)
      html += this._personHtml(d);
      html += this._steuerBoxHtml(d); // ab 1.66.0
      html += this._zahlungHtml(d);
      html += this._auswertungWg(d);
      html += this._verbundZeile("dok", d); // ab 1.72.0
      html += this._rueckfrageHtml(d, neue);
    }
    html += this._ablageHtml(d);
    html += `<div class="meta" data-anker="meta:${esc(d.id)}">${esc(d.name)} · hochgeladen ${esc(zeit(d.hochgeladen))}${d.von ? ` von ${esc(d.von)}` : ""}${d.seiten ? ` · ${d.seiten} ${d.seiten === 1 ? "Seite" : "Seiten"}` : ""}${d.paperless_id ? ` · Paperless #${d.paperless_id}` : ""}${d.quelle === "paperless" ? " (kam direkt in Paperless an)" : d.duplikat ? " (war schon vorher dort – dort nichts geändert)" : ""}${a.stand ? ` · ausgewertet ${esc(zeit(a.stand))}` : ""}</div>`;
    html += `<div class="knoepfe">
      ${d.art_fest !== "finanzguru" ? `<button class="knopf klein" data-aktion="ent-dok" data-key="dok:${esc(d.id)}" data-anker-ziel="entdok:dok:${esc(d.id)}"><ha-icon icon="${ansehenAuf ? "mdi:chevron-up" : "mdi:file-eye-outline"}"></ha-icon>${ansehenAuf ? "Ausblenden" : "Ansehen"}</button>` : ""}
      ${d.paperless_url ? `<a class="knopf klein flach" href="${esc(d.paperless_url)}" target="_blank" rel="noopener"><ha-icon icon="mdi:open-in-new"></ha-icon>Paperless</a>` : ""}
      ${d.paperless_ok ? `<button class="knopf klein flach" data-aktion="neu" data-dok="${esc(d.id)}" data-pebs-ak data-pebs-ak-text="Wird angefordert …|Angefordert|Nicht angefordert"><ha-icon icon="mdi:refresh"></ha-icon>Neu auswerten</button>` : ""}
      ${d.auswertung && this._hass?.services?.pebs_geraeteverwaltung?.aus_dokument ? `<button class="knopf klein flach" data-aktion="geraet-uebernehmen" data-dok="${esc(d.id)}" title="Mit den Eckdaten in peBs Geräteverwaltung anlegen"><ha-icon icon="mdi:devices"></ha-icon>Als Gerät übernehmen</button>` : ""}
      ${d.status === "fehler" || d.warnung || ab.fehler || d.textebene?.wiederholbar || (d.weitergaben || []).some((w) => w.status === "fehler") ? `<button class="knopf klein flach" data-aktion="wiederholen" data-dok="${esc(d.id)}"><ha-icon icon="mdi:restart"></ha-icon>Erneut versuchen</button>` : ""}
      <button class="knopf klein flach rot" data-aktion="entfernen-frage" data-dok="${esc(d.id)}"><ha-icon icon="mdi:delete-outline"></ha-icon>Entfernen</button>
    </div>`;
    // ab 1.52: „Ansehen“ zeigt die Datei gleich hier (Seiten, Zoom, „Öffnen“ für ein eigenes Fenster)
    if (ansehenAuf) html += `<div class="ent-dok" data-ent-dok="/api/${DOMAIN}/datei/${encodeURIComponent(d.id)}" data-ent-dok-key="dok:${esc(d.id)}" data-anker="entdok:dok:${esc(d.id)}"></div>`;
    if (this._entfernenFrage === d.id) {
      html += `<div class="frage"><b>„${esc(this._titelVon(d))}“ aus der Liste nehmen?</b>
        <div class="klein">Dabei gehen Auswertung, Aufgaben und Antworten verloren. Nur wegräumen? Dafür gibt es „Abschließen“ unter Ablage &amp; Abschluss.</div>
        ${d.paperless_id && !d.duplikat ? `<label class="schalter"><input type="checkbox" name="pl-loeschen"><span>auch in Paperless löschen (Papierkorb)</span></label>` : ""}
        ${d.drive_ok && d.drive_pfad ? `<label class="schalter"><input type="checkbox" name="dr-loeschen"><span>auch in Synology Drive löschen</span></label>` : ""}
        <div class="knoepfe"><button class="knopf klein rot-voll" data-aktion="entfernen" data-dok="${esc(d.id)}">Entfernen</button><button class="knopf klein flach" data-aktion="entfernen-nein">Abbrechen</button></div></div>`;
    }
    return html + `</div>`;
  }

  /* Anweisung für Claude (Einstellungen): In den Aufgaben steht nur ein kurzer, fester Text mit den Sicherheitsregeln;
     die Arbeitsanweisung holt Claude bei jedem Lauf mit dem Dienst „anweisung“ – sie kommt mit jedem Update. */
  _anweisungHtml() {
    const a = this._anw;
    const l = this._d?.lauf || {};
    // laden, wenn noch nicht da (nach einem Fehler höchstens jede Minute) oder wenn ein neuer Lauf gemeldet wurde
    if ((!a && !(this._anwFehler && Date.now() - (this._anwFehlerZeit || 0) < 60000)) || (a && l.zeit && a.lauf_zeit !== l.zeit)) this._anweisungLaden();
    let html = `<h4 data-anker="e:anweisung"><ha-icon icon="mdi:script-text-outline"></ha-icon> Anweisung für Claude</h4>`;
    if (!a) return html + `<div class="klein">${this._anwFehler ? "Nicht verfügbar – bitte Home Assistant neu starten." : "Lade …"}</div>`;
    html += `<div class="klein">In den Claude-Aufgaben steht nur ein kurzer, fester Text mit den Sicherheitsregeln. Die Arbeitsanweisung (Version ${esc(a.version)}) holt Claude bei jedem Lauf aus der Integration – sie kommt mit jedem Update.</div>`;
    if (l.zeit && l.anweisung) {
      html += `<div class="klein gruen">✓ Letzter Lauf (${esc(zeit(l.zeit))}) mit der Arbeitsanweisung ${esc(l.anweisung)}${l.anweisung !== a.version ? " – inzwischen gibt es eine neuere, der nächste Lauf holt sie" : ""}.</div>`;
    } else if (l.zeit) {
      html += `<div class="hinweis-box warnung"><ha-icon icon="mdi:alert-outline"></ha-icon><div><b>Der letzte Lauf (${esc(zeit(l.zeit))}) hat die Arbeitsanweisung nicht geholt.</b><div>Die Aufgabe hat wohl noch einen eingefügten langen Text – neue Funktionen kommen dann nicht an. Den kurzen Text unten in beide Claude-Aufgaben eintragen (geplant und Sofort).</div></div></div>`;
    }
    if (a.abgeholt) html += `<div class="klein">Zuletzt von Claude geholt: ${esc(zeit(a.abgeholt))} (Version ${esc(a.abgeholt_version || "?")})</div>`;
    html += `<details class="anw" data-anker="e:anweisung-kurz"><summary>Kurzer Text für die Claude-Aufgaben</summary>
        <div class="klein">Als Anweisung in beide Aufgaben eintragen (claude.ai/code/routines → Aufgabe → ⋯ → Bearbeiten) und der Aufgabe <b>nur die Verbindung ha-mcp</b> geben – keine Gmail-, Kalender- oder anderen Verbindungen.${a.aufgabe.includes("<Name>") || a.aufgabe.includes("<Bundesland>") ? " &lt;Name&gt; und &lt;Bundesland&gt; vorher ersetzen." : ""}</div>
        <pre class="anw-text">${esc(a.aufgabe)}</pre>
        <div class="knoepfe"><button class="knopf klein flach" data-aktion="anw-kopieren" data-wert="aufgabe"><ha-icon icon="mdi:content-copy"></ha-icon>Kopieren</button></div>
      </details>
      <details class="anw" data-anker="e:anweisung-voll"><summary>Arbeitsanweisung zum Nachlesen (${a.text.length.toLocaleString("de-DE")} Zeichen)</summary>
        <div class="klein">So arbeitet Claude mit dieser Version. Wer sie lieber selbst kontrolliert, trägt statt des kurzen Texts diesen ganzen Text in die Aufgaben ein – dann aber nach jedem Update neu.</div>
        <pre class="anw-text">${esc(a.text)}</pre>
        <div class="knoepfe"><button class="knopf klein flach" data-aktion="anw-kopieren" data-wert="text"><ha-icon icon="mdi:content-copy"></ha-icon>Ganzen Text kopieren</button></div>
      </details>`;
    return html;
  }

  async _anweisungLaden() {
    if (this._anwLaedt || !this._hass) return;
    this._anwLaedt = true;
    try {
      this._anw = await this._hass.callWS({ type: `${DOMAIN}/anweisung` });
      this._anwFehler = false;
    } catch (_err) {
      this._anwFehler = true;
      this._anwFehlerZeit = Date.now();
      if (!this._anw) { this._anwLaedt = false; this._renderSchonend(); return; }
    }
    // nach einem neuen Lauf erst wieder laden, wenn sich lauf.zeit ändert (sonst Schleife bei Fehlern)
    if (this._anw) this._anw.lauf_zeit = this._d?.lauf?.zeit || this._anw.lauf_zeit;
    this._anwLaedt = false;
    this._renderSchonend();
  }

  /* Vorher → nachher (Beitrag, Preis, Abschlag …) ganz oben im Dokument: rot = teurer bzw. weniger Einnahme, grün =
     günstiger bzw. mehr Einnahme. Texte und Farbe kommen fertig aus der Integration (logik.vergleich_anzeige). */
  _vergleichHtml(d) {
    const liste = d.vergleich || [];
    if (!liste.length) return "";
    const posten = liste.map((v) => {
      const je = v.je ? `<span class="vg-je">/${esc(v.je)}</span>` : "";
      let diff;
      if (v.farbe === "rot" || v.farbe === "gruen") {
        const unter = [v.wort, v.prozent_text, v.jahr_text].filter(Boolean).map(esc).join(" · ");
        diff = `<div class="vg-diff ${v.farbe}"><ha-icon icon="${v.diff > 0 ? "mdi:arrow-up-bold" : "mdi:arrow-down-bold"}"></ha-icon><div><b>${esc(v.diff_text)}${v.zeichen === "%" ? "" : je}</b><small>${unter}</small></div></div>`;
      } else if (v.farbe === "grau") {
        diff = `<div class="vg-diff grau"><ha-icon icon="mdi:equal"></ha-icon><div><b>unverändert</b></div></div>`;
      } else {
        diff = `<div class="vg-diff offen"><ha-icon icon="mdi:help-circle-outline"></ha-icon><div><b>vorher unbekannt</b><small>Rückfrage unten, z. B. „Such die letzte Abbuchung“</small></div></div>`;
      }
      const unten = [v.quelle ? `vorher: ${esc(v.quelle)}` : "", v.hinweis ? esc(v.hinweis) : ""].filter(Boolean).join(" · ");
      return `<div class="vg-posten">
        <div class="vg-name">${esc(v.name)}</div>
        <div class="vg-zeile">
          <div class="vg-wert alt"><small>vorher</small><b>${v.alt_text ? `${esc(v.alt_text)}${je}` : "?"}</b></div>
          <ha-icon class="vg-pfeil" icon="mdi:arrow-right"></ha-icon>
          <div class="vg-wert neu"><small>${v.ab_text ? `ab ${esc(v.ab_text)}` : "neu"}</small><b>${esc(v.neu_text)}${je}</b></div>
          ${diff}
        </div>
        ${unten ? `<div class="vg-quelle">${unten}</div>` : ""}
      </div>`;
    }).join("");
    return `<div class="vergleich" data-anker="vergleich:${esc(d.id)}">${posten}</div>`;
  }

  /* Farbiges Kästchen in der Liste und bei den Aufgaben: Unterschied des ersten Vergleichs mit bekanntem Vorher. */
  _vergleichChip(d) {
    const v = (d.vergleich || []).find((x) => x.kurz && (x.farbe === "rot" || x.farbe === "gruen"));
    if (!v) return "";
    return `<span class="chip vg ${v.farbe}" title="${esc(v.zeile)}"><ha-icon icon="${v.diff > 0 ? "mdi:arrow-up-bold" : "mdi:arrow-down-bold"}"></ha-icon>${esc(v.kurz)}</span>`;
  }

  // ------------------------------------------------------------------ Ablage & Abschluss

  /* Ablauf eines Dokuments als Leiste: erledigte Schritte grün, der nächste hervorgehoben. */
  _ablaufHtml(d) {
    const e = this._d.einstellungen || {};
    const ab = d.ablage || {};
    const alle = (d.aufgaben || []).filter((x) => !x.geloescht);
    const offen = alle.filter((x) => !x.erledigt);
    const schritte = [["fertig", "mdi:tray-arrow-up", "Hochgeladen"]];
    const fg = d.art_fest === "finanzguru";
    if (!fg) {
      if (d.paperless_ok) schritte.push(["fertig", "mdi:text-recognition", "Paperless"]);
      else schritte.push([d.status === "fehler" ? "fehler" : "offen", "mdi:text-recognition", "Paperless"]);
      if (d.auswertung) schritte.push(["fertig", "mdi:robot-outline", "Ausgewertet"]);
      else schritte.push(["offen", "mdi:robot-outline", d.status === "wartet" ? "wird ausgewertet" : "Auswertung"]);
      if (d.auswertung) {
        if (offen.length) schritte.push([offen.some((x) => x.stufe === "muss") ? "muss" : "sollte", "mdi:clipboard-text-outline", offen.length === 1 ? "1 Aufgabe offen" : `${offen.length} Aufgaben offen`]);
        else schritte.push(["fertig", "mdi:clipboard-check-outline", !alle.length ? "nichts zu tun" : alle.some((x) => !STATUS_OHNE_TUN[x.status]) ? "Aufgaben erledigt" : "Aufgaben abgeschlossen"]);
      }
      if (ab.erledigt) schritte.push(["fertig", "mdi:folder-check-outline", "Einsortiert"]);
      else if (e.einsortieren === "aus" || !d.drive_ok) schritte.push(["aus", "mdi:folder-outline", d.drive_ok ? "bleibt im Import-Ordner" : "nicht in Drive"]);
      else schritte.push(["offen", "mdi:folder-move-outline", "Einsortieren"]);
    } else {
      const w = (d.weitergaben || []).find((x) => x.ziel === "kontoauszuege");
      schritte.push([w?.status === "ok" ? "fertig" : w?.status === "fehler" || d.status === "fehler" ? "fehler" : "offen", "mdi:bank-transfer", "Kontoauszüge"]);
    }
    schritte.push([d.abgeschlossen ? "fertig" : "offen", "mdi:archive-check-outline", "Abgeschlossen"]);
    const jetzt = schritte.findIndex(([art]) => art === "offen");
    return `<div class="ablauf">${schritte.map(([art, icon, text], i) => `${i ? `<ha-icon class="ablauf-pfeil" icon="mdi:chevron-right"></ha-icon>` : ""}<span class="schritt ${art}${i === jetzt ? " jetzt" : ""}"><ha-icon icon="${art === "fertig" ? "mdi:check-circle" : icon}"></ha-icon>${esc(text)}</span>`).join("")}</div>`;
  }

  /* Stand der Textebene unter dem Ort in Drive (ab 1.49.0): Hatte ein PDF Seiten ohne Text, ersetzt der Assistent die
     Datei in Drive durch die Fassung aus Paperless mit dessen Texterkennung. */
  /* Ab 1.93.0: Datei war Paperless als Bild zu groß und wurde verkleinert. */
  _verkleinertZeile(d) {
    const v = d.verkleinert || {};
    if (!v.pixel) return "";
    const mp = Math.round(v.pixel / 1e6), max = Math.round((v.erlaubt || 178956970) / 1e6);
    const wie = v.art === "bild" ? "das Bild wurde heruntergerechnet" : "nur das Seitenmaß ist jetzt kleiner, das Bild behält seine volle Schärfe";
    const drive = v.status === "ersetzt" ? " Die große Datei in Drive ist ersetzt." : v.status === "geaendert" ? " In Drive wurde die Datei inzwischen geändert – dort bleibt sie, wie sie ist." : "";
    return `<div class="klein">Für Paperless verkleinert: ${mp} Megapixel, erlaubt sind ${max} – ${wie}.${drive}</div>`;
  }

  _textebeneZeile(d) {
    const t = d.textebene || {};
    const seiten = (n) => `${n} ${Number(n) === 1 ? "Seite" : "Seiten"}`;
    if (t.status === "ersetzt") return `<div class="klein gruen">Text aus Paperless ergänzt – in Drive jetzt durchsuchbar (vorher ${t.ohne_text === t.seiten ? `alle ${seiten(t.seiten)}` : `${t.ohne_text} von ${seiten(t.seiten)}`} ohne Text${t.nachher_ohne ? `, ${t.nachher_ohne} weiterhin ohne` : ""}). Das Original bleibt in Paperless.</div>`;
    if (t.status === "vorhanden") return `<div class="klein">Mit Textebene – in Drive durchsuchbar.</div>`;
    if (t.status === "unveraendert") return `<div class="klein">Textebene nicht ergänzt: ${esc(t.hinweis || "")}</div>`;
    if (t.status === "offen" && t.fehler) return `<div class="klein orange">Textebene wird noch ergänzt – zuletzt: ${esc(t.fehler)} (nächster Versuch von selbst)</div>`;
    return "";
  }

  /* Name, der im Feld steht, solange nichts geändert wurde: Vorschlag (bei „Umbenennen“) oder der jetzige Name. */
  _nameStart(d) {
    const ab = d.ablage || {};
    const jetzt = String(d.drive_pfad || "").split("/").pop();
    return !ab.erledigt && this._d?.einstellungen?.umbenennen && ab.dateiname ? ab.dateiname : jetzt;
  }

  /* Namensvorschlag „JJJJ-MM-TT Absender – Inhalt“: von Claude (bei „Umbenennen“) oder aus Datum, Absender und Titel. */
  _nameVorschlag(d) {
    const ab = d.ablage || {};
    if (ab.dateiname) return ab.dateiname;
    const a = d.auswertung || {};
    const jetzt = String(d.drive_pfad || d.name || "").split("/").pop();
    const endung = (jetzt.match(/\.[A-Za-z0-9]{2,5}$/) || [""])[0].toLowerCase();
    const kopf = [String(a.datum || "").slice(0, 10), a.absender].filter(Boolean).join(" ");
    const name = [kopf, a.titel].filter(Boolean).join(" – ").replace(/[\\/:*?"<>|]+/g, " ").replace(/\s+/g, " ").trim();
    return name ? `${name.slice(0, 130)}${endung}` : "";
  }

  /* Ablage & Abschluss: Ablauf, Ort in Drive, einsortieren (Ordner, Name), abschließen, rückgängig. */
  _ablageHtml(d) {
    const e = this._d.einstellungen || {};
    const ab = d.ablage || {};
    const id = esc(d.id);
    let html = `<div class="ablage-bereich" data-anker="ablage:${id}"><h4><ha-icon icon="mdi:folder-arrow-right-outline"></ha-icon> Ablage &amp; Abschluss</h4>${this._ablaufHtml(d)}`;
    const kannAblegen = !IN_ARBEIT.includes(d.status) && e.einsortieren !== "aus" && !!d.auswertung && d.drive_ok &&
      !!d.drive_pfad && e.webdav !== false;
    // ab 1.53: „Von:“ (wo die Datei jetzt liegt) und unten „Nach:“ (Ordner) – kompakt in einer Zeile je Angabe
    if (d.drive_pfad || d.drive_aus === false) html += `<div class="ab-zeile"><span class="ab-label">${kannAblegen && !ab.erledigt ? "Von:" : "Liegt in:"}</span><div class="pfad">${esc(d.drive_pfad || "noch nicht in Drive")}</div></div>`;
    else if (d.altbestand) html += `<div class="ab-zeile"><span class="ab-label">Liegt in:</span><div class="pfad">nur in Paperless (Altbestand – keine Kopie in Drive)</div></div>`;
    html += this._verkleinertZeile(d) + this._textebeneZeile(d);
    if (IN_ARBEIT.includes(d.status)) return `${html}</div>`; // erst, wenn Drive, Paperless und Auswertung durch sind
    const w = this._form[`ablage:${d.id}`] || {};
    let knoepfe = "";
    if (ab.erledigt) {
      html += `<div class="hinweis-box gut"><ha-icon icon="mdi:folder-check-outline"></ha-icon><div><b>Einsortiert in „${esc(ab.ordner || "")}“</b><div class="klein">${esc(zeit(ab.erledigt))}${(ab.neue_ordner || []).length ? ` · neu angelegt: ${esc(ab.neue_ordner.join(", "))}` : ""}</div></div></div>`;
      if (this._anderOrdner === d.id && kannAblegen) {
        html += this._ablageFelder(d, w, true);
        knoepfe += `<button class="knopf klein" data-aktion="verschieben" data-dok="${id}"><ha-icon icon="mdi:folder-move-outline"></ha-icon>Verschieben</button><button class="knopf klein flach" data-aktion="ander-ordner" data-dok="${id}">Abbrechen</button>`;
      } else {
        if (!d.abgeschlossen) knoepfe += `<button class="knopf klein" data-aktion="abschliessen" data-dok="${id}"><ha-icon icon="mdi:archive-check-outline"></ha-icon>Abschließen</button>`;
        if (kannAblegen) knoepfe += `<button class="knopf klein flach" data-aktion="ander-ordner" data-dok="${id}"><ha-icon icon="mdi:folder-swap-outline"></ha-icon>Anderer Ordner / Name</button>`;
        if (d.drive_ok && e.webdav !== false) knoepfe += `<button class="knopf klein flach" data-aktion="zurueck-import" data-dok="${id}"><ha-icon icon="mdi:undo-variant"></ha-icon>Zurück in den Import-Ordner</button>`;
      }
    } else if (kannAblegen) {
      html += this._ablageFelder(d, w, false);
      if (ab.fehler) html += `<div class="klein rot">${esc(ab.fehler)}</div>`;
      if (!d.abgeschlossen) knoepfe += `<button class="knopf klein" data-aktion="einsortieren-abschliessen" data-dok="${id}"><ha-icon icon="mdi:folder-check-outline"></ha-icon>Einsortieren &amp; abschließen</button>`;
      knoepfe += `<button class="knopf klein ${d.abgeschlossen ? "" : "flach"}" data-aktion="ablegen" data-dok="${id}"><ha-icon icon="mdi:folder-move-outline"></ha-icon>${d.abgeschlossen ? "Einsortieren" : "Nur einsortieren"}</button>`;
      if (!d.abgeschlossen) knoepfe += `<button class="knopf klein flach" data-aktion="abschliessen" data-dok="${id}"><ha-icon icon="mdi:archive-check-outline"></ha-icon>Nur abschließen</button>`;
    } else {
      if (e.einsortieren === "aus" && d.im_import) html += `<div class="klein">Bleibt im Import-Ordner, bis „Einsortieren“ eingeschaltet ist (Einstellungen).</div>`;
      if (!d.abgeschlossen) knoepfe += `<button class="knopf klein" data-aktion="abschliessen" data-dok="${id}"><ha-icon icon="mdi:archive-check-outline"></ha-icon>Abschließen</button>`;
    }
    if (d.abgeschlossen) {
      html += `<div class="klein">${d.auto_zu && d.auto_zu === d.abgeschlossen ? "Automatisch abgeschlossen (alt, nichts zu tun)" : "Abgeschlossen"} ${esc(zeit(d.abgeschlossen))} – steht nur noch unter „Abgeschlossen“ und in der Suche.</div>`;
      knoepfe += `<button class="knopf klein flach" data-aktion="wieder-oeffnen" data-dok="${id}"><ha-icon icon="mdi:archive-arrow-up-outline"></ha-icon>Wieder in die Liste</button>`;
    }
    if (knoepfe) html += `<div class="knoepfe">${knoepfe}</div>`;
    if (this._abschlussFrage?.dok === d.id) html += this._abschlussFrageHtml(d);
    html += this._hilfe("ablage", "Ablage &amp; Abschluss – so geht's", [
      `Die <b>Leiste</b> zeigt, wo das Dokument steht: hochgeladen → Paperless → ausgewertet → Aufgaben → einsortiert → abgeschlossen. Der nächste Schritt ist blau umrandet, offene Aufgaben rot (muss) oder orange (sollte).`,
      kannAblegen && `<b>Von / Nach</b> (neu in 1.53): „Von:“ ist, wo die Datei jetzt liegt (meist der Import-Ordner), „Nach:“ der Ordner, in den sie kommt, „Name:“ ihr neuer Dateiname.`,
      kannAblegen && `<b>Ordner</b>: Claudes Vorschlag steht schon drin. Beim Tippen erscheinen passende vorhandene Ordner zum Antippen; steht der Ordner schon fest, siehst du seine Unterordner. „Neuer Ordner“ heißt: Er wird beim Einsortieren angelegt.`,
      kannAblegen && `<b>Dateiname</b>: Änderst du ihn, bekommt die Datei diesen Namen – auch wenn „Umbenennen“ in den Einstellungen aus ist. „Vorschlag übernehmen“ setzt einen Namen wie „JJJJ-MM-TT Absender – Inhalt“ ein (aus Datum, Absender und Titel der Auswertung); die Endung bleibt.`,
      `<b>Einsortieren &amp; abschließen</b> verschiebt die Datei und nimmt das Dokument aus der Liste. <b>Nur einsortieren</b> lässt es in der Liste, <b>Nur abschließen</b> lässt die Datei, wo sie ist. Sind noch Aufgaben offen, fragt die Karte, ob sie mit abgehakt werden – sonst bleiben sie unter „Zu tun“.`,
      `<b>Abgeschlossen</b> heißt nicht gelöscht: Auswertung, Aufgaben und Antworten bleiben. Der Filter „Abgeschlossen“ und die Suche finden das Dokument, „Wieder in die Liste“ holt es zurück. Kommt eine neue Antwort von Claude, steht es von selbst wieder in der Liste.`,
      `<b>Zwei Ablagen (neu in 1.29):</b> Nennt peBs Ordnerstruktur einen weiteren Bereich (z. B. einen gemeinsamen Ordner der Familie), sieht Claude dessen Ordner mit und schlägt seit 1.32 alles für den gemeinsamen Bereich vor; deine Ablage nur, wenn nur sie einen passenden Ordner hat. Ordner im weiteren Bereich stehen mit „/“ vorne (vollständiger Pfad, z. B. „/Familie/02 Versicherungen“), deine Ablage ohne „/“. Unter dem Ordnerfeld steht, in welchem Bereich ein Ordner liegt; tippe auf „… “ eines Bereichs, um dessen Ordner zu sehen. Passt Claudes Wahl nicht, ändere einfach den Ordner.`,
      `Schon einsortiert? <b>Anderer Ordner / Name</b> verschiebt oder benennt die Datei um. <b>Zurück in den Import-Ordner</b> macht das Einsortieren rückgängig (alter Name, wieder in der Liste); Ordner, die nur dafür angelegt wurden und jetzt leer sind, werden gelöscht. Gleich nach dem Einsortieren geht das auch mit „Rückgängig“ in der Meldung oben.`,
    ]);
    return `${html}</div>`;
  }

  /* Felder Ordner und Dateiname; verschieben: schon einsortiert (Start = jetziger Ordner und Name). */
  _ablageFelder(d, w, verschieben) {
    const ab = d.ablage || {};
    const id = esc(d.id);
    const key = esc(`ablage:${d.id}`);
    const ordner = w.ordner ?? (verschieben ? ab.ordner || "" : ab.vorschlag || "");
    const start = this._nameStart(d);
    const name = w.name ?? start;
    const nv = verschieben ? "" : this._nameVorschlag(d);
    const vorschlag = nv && nv !== name ? nv : "";
    return `<div class="ablage-felder">
      <label class="ab-zeile ab-feld"><span class="ab-label">Nach:</span><input class="feld" name="ordner-${id}" data-key="${key}" data-feld="ordner" data-ordner-feld="${id}" value="${esc(ordner)}" placeholder="Ordner, z. B. Versicherungen/Auto" aria-label="Ordner" autocomplete="off" spellcheck="false"></label>
      <div class="ab-einzug">
        <div class="ordner-info" data-ordner-info="${id}">${this._ordnerInfo(ordner, d.id)}</div>
        ${!verschieben && ab.grund ? `<div class="klein">Vorschlag von Claude: ${esc(ab.grund)}</div>` : ""}
      </div>
      <label class="ab-zeile ab-feld"><span class="ab-label">Name:</span><input class="feld" name="name-${id}" data-key="${key}" data-feld="name" value="${esc(name)}" aria-label="Dateiname" autocomplete="off" spellcheck="false"></label>
      ${vorschlag ? `<div class="ab-einzug"><button class="link name-vorschlag" data-aktion="name-vorschlag" data-dok="${id}"><ha-icon icon="mdi:auto-fix"></ha-icon>Vorschlag übernehmen: „${esc(vorschlag)}“</button></div>` : ""}
    </div>`;
  }

  /* Unter dem Ordnerfeld: gibt es den Ordner schon? Passende vorhandene Ordner zum Antippen. */
  _ordnerInfo(wert, dokId) {
    const o = this._ordner;
    if (!o?.liste) return o?.fehler ? `<div class="klein">${esc(o.fehler)}</div>` : "";
    const roh = String(wert || "").trim().replace(/\\/g, "/").replace(/\/{2,}/g, "/");
    const abs = roh.startsWith("/"); // „/…“ = Ordner in einem weiteren Bereich (z. B. dem gemeinsamen Ordner)
    const rel = (abs ? "/" : "") + roh.replace(/^\/+|\/+$/g, "");
    const bereiche = o.bereiche || [];
    let html = "";
    if (rel.replace(/^\//, "")) {
      const bereich = abs ? bereiche.find((b) => norm(rel).startsWith(`${norm(b.wurzel)}/`)) : null;
      const wurzelSelbst = abs ? bereiche.find((b) => norm(rel) === norm(b.wurzel)) : null;
      if (wurzelSelbst) html += `<div class="klein">Bereich ${esc(wurzelSelbst.name)} – wähle einen Ordner darin:</div>`;
      else if (abs && !bereich) html += `<div class="klein orange">Ein Ordner mit „/“ vorne muss in einem weiteren Bereich liegen${bereiche.length ? ` (${bereiche.map((b) => esc(b.wurzel)).join(", ")})` : " – es gibt keinen"}. Für deine Ablage ohne „/“ schreiben.</div>`;
      else {
        const da = o.liste.some((x) => norm(x) === norm(rel));
        const wo = bereich ? ` · Bereich: ${esc(bereich.name)}` : bereiche.length ? ` · ${esc(o.name || "deine Ablage")}` : "";
        html += da ? `<div class="klein gruen">✓ Ordner ist vorhanden${wo}</div>` : `<div class="klein orange">Neuer Ordner – wird beim Einsortieren angelegt${wo}</div>`;
      }
    }
    const treffer = this._ordnerTreffer(rel, o.liste);
    const name = (x) => { const b = bereiche.find((y) => norm(y.wurzel) === norm(x)); return b ? `${b.name} …` : x; };
    if (treffer.length) html += `<div class="ordner-treffer">${treffer.map((x) => `<button type="button" class="chip ordner-chip" data-wahl="${esc(x)}" data-dok="${esc(dokId)}">${esc(name(x))}</button>`).join("")}</div>`;
    return html;
  }

  _ordnerTreffer(rel, liste) {
    const kinder = (eltern) => liste.filter((x) => { const i = x.lastIndexOf("/"); return norm(i < 0 ? "" : x.slice(0, i)) === eltern; });
    const n = norm(rel);
    const wurzeln = (this._ordner?.bereiche || []).map((b) => b.wurzel); // weitere Bereiche zum Antippen
    if (!n) return [...kinder("").slice(0, Math.max(4, 12 - wurzeln.length)), ...wurzeln];
    const w = wurzeln.find((x) => norm(x) === n.replace(/\/$/, ""));
    if (w) return kinder(norm(w)).slice(0, 12);
    if (liste.some((x) => norm(x) === n)) return kinder(n).slice(0, 10); // steht fest: Unterordner zum Weitergehen
    const woerter = n.split(/[\s/]+/).filter(Boolean);
    let aus = liste.filter((x) => woerter.every((w) => norm(x).includes(w)))
      .sort((a, b) => (norm(b).startsWith(n) - norm(a).startsWith(n)) || a.split("/").length - b.split("/").length || a.localeCompare(b, "de"))
      .slice(0, 8);
    if (!aus.length && n.includes("/")) aus = kinder(n.slice(0, n.lastIndexOf("/"))).slice(0, 10); // neu: was es daneben gibt
    return aus;
  }

  _ordnerInfoNeu(dokId) {
    const r = this.shadowRoot;
    const feld = [...r.querySelectorAll("input[data-ordner-feld]")].find((x) => x.dataset.ordnerFeld === dokId);
    const ziel = [...r.querySelectorAll("[data-ordner-info]")].find((x) => x.dataset.ordnerInfo === dokId);
    if (!feld || !ziel) return;
    ziel.innerHTML = this._ordnerInfo(feld.value, dokId);
    this._ordnerChipsVerdrahten(ziel);
  }

  _ordnerChipsVerdrahten(wurzel) {
    wurzel.querySelectorAll("[data-wahl]").forEach((el) => {
      el.addEventListener("mousedown", (ev) => ev.preventDefault()); // das Feld behält die Schreibmarke
      el.addEventListener("click", (ev) => {
        ev.preventDefault();
        const id = el.dataset.dok;
        const feld = [...this.shadowRoot.querySelectorAll("input[data-ordner-feld]")].find((x) => x.dataset.ordnerFeld === id);
        if (!feld) return;
        feld.value = el.dataset.wahl;
        (this._form[`ablage:${id}`] ||= {}).ordner = feld.value;
        this._ordnerInfoNeu(id);
      });
    });
  }

  /* Vorhandene Ordner einmal laden (10 Minuten gültig) – nur, wenn ein Ordnerfeld oder „Alle einsortieren“ offen ist. */
  async _ordnerLaden() {
    const o = this._ordner;
    if (o?.laedt || (o && Date.now() - o.zeit < 10 * 60000)) return;
    this._ordner = { ...(o || {}), laedt: true, zeit: Date.now() };
    let r = null;
    try {
      r = (await this._hass.callWS({ type: "call_service", domain: DOMAIN, service: "ordner", service_data: {}, return_response: true }))?.response;
    } catch (_err) { /* ohne Liste geht es auch – der Ordner wird dann einfach angelegt */ }
    this._ordner = r?.ok ? { liste: [...(r.ordner || []), ...(r.weitere || []).flatMap((b) => b.ordner || [])], bereiche: r.weitere || [], name: r.name || "", gekuerzt: !!r.gekuerzt, zeit: Date.now() } : { liste: null, fehler: r?.fehler || "", zeit: Date.now() };
    this.shadowRoot.querySelectorAll("[data-ordner-info]").forEach((el) => this._ordnerInfoNeu(el.dataset.ordnerInfo));
    if (this._sammel) this._renderSchonend();
  }

  _abschlussFrageHtml(d) {
    const offen = (d.aufgaben || []).filter((x) => !x.erledigt && !x.geloescht);
    const mit = this._abschlussFrage.art === "einsortieren-abschliessen";
    return `<div class="frage abschluss"><b>„${esc(this._titelVon(d))}“ ${mit ? "einsortieren und " : ""}abschließen?</b>
      <div class="klein">Noch ${offen.length === 1 ? "eine Aufgabe" : `${offen.length} Aufgaben`} offen:</div>
      <ul class="klein-liste">${offen.map((x) => `<li>${esc(x.text)}${x.bis ? ` (bis ${esc(datum(x.bis))})` : ""}</li>`).join("")}</ul>
      <label class="schalter"><input type="checkbox" name="aufgaben-erledigen"><span>offene Aufgaben dabei als erledigt abhaken</span></label>
      <div class="klein">Sonst bleiben sie unter „Zu tun“, bis du sie abhakst.</div>
      <div class="knoepfe"><button class="knopf klein" data-aktion="abschluss-ja" data-dok="${esc(d.id)}"><ha-icon icon="mdi:check"></ha-icon>${mit ? "Einsortieren &amp; abschließen" : "Abschließen"}</button><button class="knopf klein flach" data-aktion="abschluss-nein">Abbrechen</button></div></div>`;
  }

  /* Dokumente, die im Import-Ordner liegen und einsortiert werden könnten. */
  _sammelKandidaten() {
    return this._dokumente().filter((d) => !d.abgeschlossen && d.im_import && d.drive_ok && d.auswertung && !d.ablage?.erledigt && !IN_ARBEIT.includes(d.status));
  }

  /* Oben in der Liste: „Alle einsortieren“ (mit Ordner-Vorschlag) und „Vorschläge holen“ (ohne). */
  _sammelHtml() {
    const e = this._d.einstellungen || {};
    if (e.einsortieren === "aus" || !["alle", "import"].includes(this._filter) || this._suche) return "";
    const alle = this._sammelKandidaten();
    const mit = alle.filter((d) => d.ablage?.vorschlag);
    const ohne = alle.filter((d) => !d.ablage?.vorschlag);
    if (!mit.length && !ohne.length) return "";
    if (!this._sammel || !mit.length) {
      const teile = [];
      if (mit.length) teile.push(`${mit.length} ${mit.length === 1 ? "Dokument hat" : "Dokumente haben"} einen Ordner-Vorschlag`);
      if (ohne.length) teile.push(`${ohne.length} ${ohne.length === 1 ? "hat" : "haben"} noch keinen`);
      return `<div class="sammel"><ha-icon icon="mdi:folder-multiple-outline"></ha-icon><div><div>Im Import-Ordner: ${teile.join(", ")}.</div><div class="knoepfe">${mit.length ? `<button class="knopf klein" data-aktion="sammel-auf"><ha-icon icon="mdi:folder-move-outline"></ha-icon>Alle einsortieren …</button>` : ""}${ohne.length ? `<button class="knopf klein flach" data-aktion="sammel-vorschlag"><ha-icon icon="mdi:folder-search-outline"></ha-icon>Vorschläge holen (${ohne.length})</button>` : ""}</div></div></div>`;
    }
    const liste = this._ordner?.liste;
    const gewaehlt = mit.filter((d) => !this._sammelAus.has(d.id)).length;
    const zeilen = mit.map((d) => {
      const neu = liste && !liste.some((x) => norm(x) === norm(d.ablage.vorschlag));
      const offen = (d.aufgaben || []).some((x) => !x.erledigt && !x.geloescht);
      return `<label class="sammel-zeile"><input type="checkbox" name="sammel-dok" data-dok="${esc(d.id)}" ${this._sammelAus.has(d.id) ? "" : "checked"}><span><b>${esc(this._titelVon(d))}</b><small>→ ${esc(d.ablage.vorschlag)}${neu ? " <i>(neuer Ordner)</i>" : ""}${offen ? " · Aufgaben offen" : ""}</small></span></label>`;
    }).join("");
    return `<div class="sammel offen"><div class="sammel-kopf"><ha-icon icon="mdi:folder-multiple-outline"></ha-icon><b>Alle einsortieren</b></div>
      <div class="klein">Jedes Dokument kommt in den Ordner, den Claude vorschlägt${e.umbenennen ? ", mit dem vorgeschlagenen Namen" : ""}. Was du selbst einsortieren willst, hier abwählen.</div>
      <div class="sammel-liste" data-rollen="sammel">${zeilen}</div>
      <label class="schalter"><input type="checkbox" name="sammel-abschliessen" ${this._sammelAbschliessen ? "checked" : ""}><span>danach abschließen, wenn nichts mehr zu tun ist</span></label>
      <div class="knoepfe"><button class="knopf klein" data-aktion="sammel-los" ${gewaehlt ? "" : "disabled"}><ha-icon icon="mdi:folder-move-outline"></ha-icon>${gewaehlt === 1 ? "1 Dokument einsortieren" : `${gewaehlt} Dokumente einsortieren`}</button><button class="knopf klein flach" data-aktion="sammel-zu">Abbrechen</button></div>
      ${ohne.length ? `<div class="klein">${ohne.length === 1 ? "Ein Dokument hat" : `${ohne.length} Dokumente haben`} noch keinen Ordner-Vorschlag: <button class="link" data-aktion="sammel-vorschlag">Vorschläge holen</button></div>` : ""}</div>`;
  }

  /* Ab 1.65.0 – „Alle mit „nichts zu tun“ abschließen“: Dokumente der Auswahl mit „nichts zu tun“, getrennt in die, die
     mitkommen (nichts_grund "" von der Integration – logik.nichts_zu_tun_grund – und nichts „zu entscheiden“, das kennt
     nur die Karte), und die, die noch einen Blick brauchen (bleiben: Grund → Anzahl, Texte in NICHTS_GRUND). */
  _nichtsTeilen(liste) {
    const ents = new Set(this._entsOffen().flatMap((x) => entPaperless(x.e)));
    const mit = [];
    const bleiben = {};
    for (const d of liste) {
      if (d.abgeschlossen || typeof d.nichts_grund !== "string") continue; // null: trägt nicht „nichts zu tun“
      const grund = d.nichts_grund || (d.paperless_id && ents.has(Number(d.paperless_id)) ? "entscheiden" : "");
      if (grund) bleiben[grund] = (bleiben[grund] || 0) + 1;
      else mit.push(d);
    }
    return { mit, bleiben };
  }

  _nichtsKnopfText(n) {
    return `<ha-icon icon="mdi:archive-check-outline"></ha-icon>${n === 1 ? "1 Dokument abschließen" : `${n} Dokumente abschließen`}`;
  }

  /* Oben in der Liste (Filter „Alle“ und „Im Import-Ordner“, auch mit Suche – dann für die Dokumente dieser Auswahl):
     zugeklappt die Zahl mit „Alle abschließen …“, aufgeklappt die Liste zum Abwählen wie bei „Alle einsortieren“. */
  _nichtsHtml(liste) {
    if (!["alle", "import"].includes(this._filter)) return "";
    const { mit, bleiben } = this._nichtsTeilen(liste);
    if (!mit.length) return "";
    const auswahl = this._filter !== "alle" || this._suche.trim() ? " in dieser Auswahl" : "";
    if (!this._nichts) {
      return `<div class="sammel nichts" data-anker="nichts"><ha-icon icon="mdi:archive-check-outline"></ha-icon><div><div>${mit.length === 1 ? "1 Dokument" : `${mit.length} Dokumente`}${auswahl} mit „nichts zu tun“.</div><div class="knoepfe"><button class="knopf klein" data-aktion="nichts-auf"><ha-icon icon="mdi:archive-check-outline"></ha-icon>${mit.length === 1 ? "Abschließen …" : "Alle abschließen …"}</button></div></div></div>`;
    }
    const gewaehlt = mit.filter((d) => !this._nichtsAus.has(d.id)).length;
    const zeilen = mit.map((d) => {
      const a = d.auswertung || {};
      const unter = [a.absender, a.datum ? datum(a.datum) : "", a.art].filter(Boolean).map(esc).join(" · ");
      return `<label class="sammel-zeile"><input type="checkbox" name="nichts-dok" data-dok="${esc(d.id)}" ${this._nichtsAus.has(d.id) ? "" : "checked"}><span><b>${esc(this._titelVon(d))}</b>${unter ? `<small>${unter}</small>` : ""}</span></label>`;
    }).join("");
    const rest = NICHTS_GRUND.filter(([k]) => bleiben[k]).map(([k, t]) => `${bleiben[k]} ${t}`);
    const zahl = Object.values(bleiben).reduce((s, n) => s + n, 0);
    return `<div class="sammel nichts offen" data-anker="nichts"><div class="sammel-kopf"><ha-icon icon="mdi:archive-check-outline"></ha-icon><b>Alle mit „nichts zu tun“ abschließen</b></div>
      <div class="klein">Sie kommen aus der Liste und stehen danach unter „Abgeschlossen“ – Auswertung und Antworten bleiben, in Paperless und Drive ändert sich nichts. Was noch in der Liste bleiben soll, hier abwählen.</div>
      <div class="sammel-liste" data-rollen="nichts">${zeilen}</div>
      ${rest.length ? `<div class="klein">${zahl === 1 ? "Bleibt in der Liste, weil es noch einen Blick braucht" : "Bleiben in der Liste, weil sie noch einen Blick brauchen"}: ${esc(rest.join(", "))}.</div>` : ""}
      <div class="knoepfe"><button class="knopf klein" data-aktion="nichts-los" ${gewaehlt ? "" : "disabled"}>${this._nichtsKnopfText(gewaehlt)}</button><button class="knopf klein flach" data-aktion="nichts-zu">Abbrechen</button></div></div>`;
  }

  /* Einsortieren, Einsortieren & abschließen, Verschieben (schon einsortiert). erledigen: Antwort auf die Rückfrage. */
  async _einsortierenTun(el, dok, art, erledigen = null) {
    const d = this._dokumente().find((x) => x.id === dok);
    if (!d) return;
    const k = `ablage:${dok}`;
    const r0 = this.shadowRoot;
    const ordnerFeld = [...r0.querySelectorAll("input[data-ordner-feld]")].find((x) => x.dataset.ordnerFeld === dok);
    const nameFeld = [...r0.querySelectorAll("input[data-feld=name]")].find((x) => x.dataset.key === k);
    const ordner = String(ordnerFeld?.value ?? this._form[k]?.ordner ?? "").trim();
    if (!ordner) { this._meldung("Bitte einen Ordner eintragen.", true); return; }
    const abschliessen = art === "einsortieren-abschliessen";
    const offen = (d.aufgaben || []).filter((x) => !x.erledigt && !x.geloescht);
    if (abschliessen && offen.length && erledigen === null) { this._abschlussFrage = { dok, art }; this._render(); return; }
    const daten = { id: dok, ordner };
    const name = String(nameFeld?.value ?? this._form[k]?.name ?? "").trim();
    if (nameFeld && name !== this._nameStart(d)) daten.dateiname = name;
    if (abschliessen) { daten.abschliessen = true; if (erledigen) daten.aufgaben_erledigen = true; }
    await this._sp.speichern(el, async () => {
      const r = await this._dienst("ablegen", daten);
      if (!r) return false;
      if (!r.ok) return r.fehler || "Nicht einsortiert.";
      delete this._form[k];
      this._abschlussFrage = null;
      this._anderOrdner = null;
      this._ordner = null; // neu angelegte Ordner beim nächsten Mal mitladen
      if (abschliessen) this._ebenZu.add(dok);
      const wo = `„${r.ordner || ordner}“`;
      const teile = [art === "verschieben" ? `Verschoben nach ${wo}.` : abschliessen ? `Einsortiert in ${wo} und abgeschlossen – steht jetzt unter „Abgeschlossen“.` : `Einsortiert in ${wo}.`];
      if ((r.neue_ordner || []).length) teile.push(`Neu angelegt: ${r.neue_ordner.join(", ")}.`);
      if ((r.geloeschte_ordner || []).length) teile.push(`Leer und gelöscht: ${r.geloeschte_ordner.join(", ")}.`);
      if (r.aufgaben_erledigt) teile.push(`${r.aufgaben_erledigt} ${r.aufgaben_erledigt === 1 ? "Aufgabe" : "Aufgaben"} abgehakt.`);
      this._meldung(teile.join(" "), false, art === "verschieben" ? null : { name: "zurueck-import", dok, text: "Rückgängig" });
      this._ladenBald();
      return true;
    }, { laeuft: "Wird einsortiert …", ok: "✓ Einsortiert", fehler: "✗ Nicht einsortiert" });
  }

  /* „Als Gerät übernehmen“ (ab 1.81.0): Eckdaten an peBs Geräteverwaltung geben und dort das Gerät zum Prüfen öffnen. */
  async _geraetUebernehmen(el, dok) {
    const d = this._dokumente().find((x) => x.id === dok);
    if (!d?.auswertung) return;
    const a = d.auswertung;
    let ziel = "";
    await this._sp.speichern(el, async () => {
      let r;
      try {
        r = (await this._hass.callWS({ type: "call_service", domain: "pebs_geraeteverwaltung", service: "aus_dokument", return_response: true,
          service_data: { dokument: d.id, paperless_id: d.paperless_id || "", titel: this._titelVon(d), absender: a.absender || "", art: a.art || "", datum: a.datum || "", zusammenfassung: a.zusammenfassung || "", eckdaten: (a.eckdaten || []).map((x) => ({ name: x.name, wert: x.wert })) } }))?.response;
      } catch (err) {
        return String(err?.message || err);
      }
      if (!r?.ok) return r?.fehler || "Nicht übernommen.";
      this._meldung(r.text);
      if (r.pfad) ziel = `${r.pfad}?${r.parameter}=${encodeURIComponent(r.id)}&${r.parameter}_form=1`;
      return true;
    }, { laeuft: "Wird übernommen …", ok: "✓ Übernommen", fehler: "✗ Nicht übernommen" });
    if (!ziel) return;
    history.pushState(null, "", ziel);
    window.dispatchEvent(new CustomEvent("location-changed", { detail: { replace: false } }));
  }

  async _abschliessenTun(el, dok, erledigen = null) {
    const d = this._dokumente().find((x) => x.id === dok);
    if (!d) return;
    const offen = (d.aufgaben || []).filter((x) => !x.erledigt && !x.geloescht);
    if (offen.length && erledigen === null) { this._abschlussFrage = { dok, art: "abschliessen" }; this._render(); return; }
    await this._sp.speichern(el, async () => {
      const r = await this._dienst("abschliessen", { id: dok, ...(erledigen ? { aufgaben_erledigen: true } : {}) });
      if (!r) return false;
      if (!r.ok) return r.fehler || "Nicht abgeschlossen.";
      this._abschlussFrage = null;
      this._ebenZu.add(dok);
      this._meldung(`Abgeschlossen${r.aufgaben_erledigt ? `, ${r.aufgaben_erledigt} ${r.aufgaben_erledigt === 1 ? "Aufgabe" : "Aufgaben"} abgehakt` : ""} – steht jetzt unter „Abgeschlossen“.`, false, { name: "wieder-oeffnen", dok, text: "Rückgängig" });
      this._ladenBald();
      return true;
    }, { laeuft: "Wird abgeschlossen …", ok: "✓ Abgeschlossen", fehler: "✗ Nicht abgeschlossen" });
  }

  /* Was laut Auswertung zu tun ist. Sind die Aufgaben dazu inzwischen erledigt, nicht mehr rot oder orange: d.handlung
     ist der Stand der offenen Aufgaben (muss | sollte | erledigt | nein), h.stufe der der Auswertung. */
  _handlungHtml(h, d) {
    let stufe = { muss: ["Du musst etwas tun", "muss", "mdi:alert-decagram-outline"], sollte: ["Du solltest etwas tun", "sollte", "mdi:lightbulb-on-outline"], nein: ["Nichts zu tun", "gut", "mdi:check-circle-outline"] }[h.stufe] || ["", "", "mdi:information-outline"];
    let vorbei = false;
    if (["muss", "sollte"].includes(h.stufe) && ["erledigt", "nein"].includes(d.handlung)) {
      stufe = [d.handlung === "erledigt" ? "Erledigt" : "Nichts mehr zu tun", "gut", "mdi:check-circle-outline"];
      vorbei = true;
    } else if (h.stufe === "muss" && d.handlung === "sollte") {
      const n = (d.aufgaben || []).filter((x) => !x.erledigt && !x.geloescht).length;
      stufe = [`Pflicht erledigt – noch ${n} ${n === 1 ? "Empfehlung" : "Empfehlungen"} offen`, "gut", "mdi:check-circle-outline"];
      vorbei = true;
    }
    return `<div class="hinweis-box ${stufe[1]}" data-anker="handlung:${esc(d.id)}"><ha-icon icon="${stufe[2]}"></ha-icon><div><b>${esc(stufe[0])}</b><div${vorbei ? ` class="vorbei"` : ""}>${esc(h.text)}</div></div></div>`;
  }

  _beob() { return this._d?.beobachten || null; }

  _ort(ziel) { return (this._d?.ziele || []).find((z) => z.ziel === ziel)?.ort || null; }

  /* Kurz unter dem Hochladen: Dateien, die in Drive auf den Import warten. */
  _wartendHtml() {
    const b = this._beob();
    if (!b?.an || !(b.wartend || []).length) return "";
    const n = b.wartend.length;
    return `<div class="hinweis"><ha-icon icon="mdi:folder-clock-outline"></ha-icon>In Drive ${n === 1 ? "wartet 1 Eintrag" : `warten ${n} Einträge`} auf den Import${b.import_um ? ` (ab ${esc(zeit(b.import_um))}, wenn nichts mehr dazukommt)` : ""}: ${b.wartend.slice(0, 4).map((w) => esc(w.name)).join(", ")}${n > 4 ? " …" : ""}</div>`;
  }

  _weiterChips(d) {
    return (d.weitergaben || []).filter((w) => w.text).map((w) => `<span class="chip ${WEITER_KLASSE[w.status] || ""}"><ha-icon icon="mdi:arrow-right-circle-outline"></ha-icon>${esc(w.kurz || w.name)}</span>`).join("");
  }

  /* „Verarbeitet und weitergeleitet an“ (ab 1.85.0): alle Stellen, an denen das Dokument angekommen ist, untereinander –
     je Integration mit Bereich und Sprung, dazu eigene Reiter, Paperless und Drive. Die Integrationen fragt der Dienst
     „verteilung“ beim Aufklappen (gemerkt VERTEILUNG_MERKEN_MS, neu nach jeder Änderung am Dokument). Bis die Antwort da
     ist, steht der Stand der Weitergaben da. Ersetzt die einzelnen Kästen der Weitergaben (bis 1.84). */
  _verteilungHtml(d) {
    const v = this._verteilungHolen(d);
    const r = v?.daten;
    const stand = (st) => ({ ok: ["mdi:check-circle", "gut"], hinweis: ["mdi:alert-outline", "sollte"], fehler: ["mdi:alert-circle-outline", "fehler"], weg: ["mdi:close-circle-outline", "aus"] }[st] || ["mdi:progress-clock", ""]);
    const zeile = (name, orte, { status = "ok", text = "", korrektur = "" } = {}) => {
      const [icon, klasse] = stand(status);
      return `<li class="vt-ziel ${klasse}"><ha-icon icon="${icon}"></ha-icon><div class="vt-text"><b>${esc(name)}</b>${text ? `<div class="klein">${esc(text)}</div>` : ""}${korrektur}${orte.map((o) => `<div class="vt-ort ${o.korrektur?.weg ? "weg" : ""}"><span>${esc(o.titel)}${o.text ? ` <span class="klein">${esc(o.text)}</span>` : ""}</span>${o.knopf || ""}</div>${o.kKnopf || ""}`).join("")}</div></li>`;
    };
    const sprung = (pfad) => (pfad ? `<button class="link" data-aktion="ort" data-pfad="${esc(pfad)}">Öffnen</button>` : "");
    let zeilen = "";
    if (r) {
      zeilen += (r.ziele || []).map((z) => zeile(z.name, (z.orte || []).map((o) => ({ ...o, knopf: sprung(o.pfad), kKnopf: this._korrekturHtml(d, z.domain, o.korrektur) })), { status: z.status, text: z.text, korrektur: this._korrekturHtml(d, z.domain, z.korrektur) })).join("");
      if ((r.eigen || []).length) zeilen += zeile("peBs Assistent", r.eigen.map((o) => ({ ...o, titel: `Reiter ${o.titel}`, kKnopf: this._korrekturHtml(d, DOMAIN, o.korrektur), knopf: this._nurTab() ? "" : `<button class="link" data-aktion="tab" data-wert="${esc(o.reiter)}">Öffnen</button>` })));
    } else {
      zeilen += (d.weitergaben || []).filter((w) => w.text).map((w) => zeile(w.name, [], { status: w.status, text: w.text })).join("");
    }
    const pl = d.paperless_id ? zeile("Paperless", [{ titel: `Dokument #${d.paperless_id}`, knopf: d.paperless_url ? `<a class="link" href="${esc(d.paperless_url)}" target="_blank" rel="noopener">Öffnen</a>` : "" }]) : "";
    const ordner = d.drive_ok && String(d.drive_pfad || "").includes("/") ? String(d.drive_pfad).slice(0, String(d.drive_pfad).lastIndexOf("/")) || "/" : "";
    const dr = ordner ? zeile("Synology Drive", [{ titel: ordner, text: d.im_import ? "(Import-Ordner – noch nicht einsortiert)" : "" }]) : "";
    // „Weiterleiten an …?“: Claude war unsicher – das wartet auf Ja oder Nein (dieselbe Aufgabe steht unter „Zu tun“)
    const offen = (d.aufgaben || []).filter((x) => x.system === "weiterleiten" && !x.erledigt && !x.geloescht);
    const frage = offen.length ? `<div class="vt-frage" data-anker="vtfrage:${esc(d.id)}"><div class="person-kopf"><ha-icon icon="mdi:help-circle-outline"></ha-icon><b>Weiterleiten an?</b><span class="klein">noch nicht weitergeleitet – Claude ist unsicher</span></div>
      ${offen.map((x) => `<div class="vt-ort"><span>${esc((this._d?.ziele || []).find((z) => z.ziel === x.ziel)?.name || x.text)}</span>${this._weiterleitenKnoepfe(x, d)}</div>`).join("")}</div>` : "";
    // „Gehört zu“ (ab 1.88.0): alle peBs-Integrationen, die Dokumente annehmen und dieses noch nicht haben
    const wahl = this._korrigierenDa() ? r?.moeglich || [] : [];
    const zurueck = (r?.ziele || []).some((z) => z.status === "weg");
    const auf = this._vtWahl?.dok === d.id ? wahl.find((z) => z.domain === this._vtWahl.domain && z.wahl?.length) : null;
    const hand = wahl.length ? `<div class="vt-hand" data-anker="vthand:${esc(d.id)}"><span class="klein">${zurueck ? "Gehört stattdessen zu:" : "Fehlt etwas? Gehört auch zu:"}</span> ${wahl.map((z) => `<button class="pchip ${auf?.domain === z.domain ? "an" : ""}" data-aktion="korr" data-tun="${z.wahl?.length ? "wahl" : "annehmen"}" data-dok="${esc(d.id)}" data-domain="${esc(z.domain)}">${esc(z.name.replace(/^peBs /, ""))}</button>`).join("")}</div>
      ${auf ? `<label class="vt-korr"><span class="klein">${esc(auf.name.replace(/^peBs /, ""))} – wohin?</span>${this._korrekturWahl(d, auf.domain, "", "annehmen", "Bitte wählen …", auf.wahl, "")}</label>` : ""}` : "";
    if (!zeilen && !pl && !dr && !frage) return "";
    const laedt = !r && v?.laedt ? `<div class="klein">Die Integrationen werden gefragt …</div>` : "";
    const fehler = v?.fehler && !r ? `<div class="klein rot">Die Integrationen ließen sich nicht fragen: ${esc(v.fehler)}</div>` : "";
    const stumm = r?.stumm?.length ? `<div class="klein orange">Keine Antwort von ${esc(r.stumm.join(", "))} – dort kann das Dokument trotzdem liegen.</div>` : "";
    const keine = r && !(r.ziele || []).length && !(r.stumm || []).length && d.auswertung ? `<div class="klein">Keine andere Integration hat dieses Dokument übernommen – es ist nur abgelegt.</div>` : "";
    return `<div class="person-box vt-box" data-anker="verteilung:${esc(d.id)}">
      <div class="person-kopf"><ha-icon icon="mdi:share-variant-outline"></ha-icon><b>Verarbeitet und weitergeleitet an</b></div>
      ${laedt}${fehler}${keine}<ul class="vt-liste">${zeilen}${pl}${dr}</ul>${stumm}${frage}${hand}
      ${this._hilfe("verteilung", "Verarbeitet und weitergeleitet – so geht's", [
        `Hier steht jede Stelle, an der <b>genau dieses Dokument</b> angekommen ist, mit dem Bereich dort – etwa „Gehaltsabrechnungen: Lohnsteuerbescheinigungen · 2025“ oder der Vertrag in den Versicherungen. „Öffnen“ springt hin. Gefragt wird beim Aufklappen, die Liste ist also immer der jetzige Stand.`,
        `<b>Grüner Haken</b>: liegt dort. <b>Uhr</b>: wird gerade übergeben. <b>Orange</b>: übergeben, aber dort gibt es keinen Eintrag zu diesem Dokument – dann lohnt ein Blick, ob es richtig erkannt wurde. <b>Rot</b>: hat nicht geklappt, „Erneut versuchen“ steht unten.`,
        `<b>Weiterleiten an?</b> Ist Claude sicher, geht das Dokument automatisch weiter. Ist Claude unsicher (oder das Dokument schlecht lesbar), wird nichts weitergegeben, bis du mit <b>Ja</b> oder <b>Nein</b> antwortest – hier oder unter „Zu tun“, dort steht dieselbe Frage. Eine Tankung schlägt das Fahrtenbuch immer nur vor, sie steht unter „Zu entscheiden“.`,
        `<b>Falsch erkannt?</b> (neu in 1.88) Unter jedem Eintrag steht, wie du ihn zurücknimmst – „War kein Gerät“, „Keine Versicherung“, „Kein Einkauf“ … Das Dokument zählt dort dann nicht mehr, auch nach einem neuen Auswerten; gelöscht wird es nicht, und <b>Rückgängig</b> holt es zurück. Stimmt nur die Zuordnung nicht, wählst du daneben den richtigen Vertrag, das richtige Gerät oder die richtige Kostengruppe.`,
        `<b>Gehört auch zu / Gehört stattdessen zu</b>: Hier stehen alle peBs-Integrationen, die Dokumente annehmen und dieses noch nicht haben. Ein Tipp gibt es dorthin. Braucht die Integration gelesene Werte (Einkäufe, Laborwerte, Medikamente, Gehaltsabrechnungen), liest Claude das Dokument dafür noch einmal – das dauert ein paar Minuten. Bleibt eine Integration danach orange, hat sie darin nichts gefunden.`,
        `<b>Geräte</b>: Nennt ein Dokument ein Gerät, prüft die Geräteverwaltung, ob es schon in der Liste steht. Neu und eindeutig: automatisch angelegt. Schon da: Dokument angehängt. Vielleicht schon da: Du wirst gefragt, ob es dasselbe ist.`,
        `<b>Passt es nirgends hin</b>, bleibt es einfach in Paperless abgelegt; ist etwas zu tun, steht es unter „Zu tun“.`,
        `Manche Integrationen holen sich neue Dokumente erst nach einigen Minuten (die Gehaltsabrechnungen z. B. etwa anderthalb Minuten nach der Auswertung). Fehlt etwas gleich nach dem Import, klappe das Dokument kurz darauf noch einmal auf.`,
        `<b>Unterschied zu „Dazu in anderen Integrationen“</b> weiter unten: Dort steht auch Verwandtes, etwa eine Buchung mit derselben Rechnungsnummer, dazu Fragen und Aufgaben.`,
      ])}</div>`;
  }

  _korrigierenDa() {
    return !!this._hass?.services?.[DOMAIN]?.korrigieren && !!this._hass?.user?.is_admin;
  }

  /* Knöpfe an einem Ort (ab 1.88.0): „War kein Gerät“/„Keine Versicherung“ …, Auswahl „Anderer Vertrag …“ bzw. nach dem
     Zurücknehmen „Rückgängig“. Offene Fragen beantwortet man im Kasten „Jetzt entscheiden“ oder gleich hier. */
  _korrekturHtml(d, domain, k) {
    if (!k || !this._korrigierenDa()) return "";
    const laeuft = this._vtLaeuft === `${d.id}|${domain}|${k.id || ""}`;
    if (laeuft) return `<div class="vt-korr"><span class="klein">Wird geändert …</span></div>`;
    const knopf = (tun, icon, text) => `<button class="knopf klein flach" data-aktion="korr" data-tun="${tun}" data-dok="${esc(d.id)}" data-domain="${esc(domain)}" data-eintrag="${esc(k.id || "")}"><ha-icon icon="${icon}"></ha-icon>${esc(text)}</button>`;
    if (k.weg) return `<div class="vt-korr">${knopf("zurueck", "mdi:undo", "Rückgängig")}</div>`;
    return `<div class="vt-korr">${k.weg_text ? knopf("weg", "mdi:close", k.weg_text) : ""}${k.wahl?.length ? this._korrekturWahl(d, domain, k.id, "aendern", `${k.wahl_titel || "Ändern"} …`, k.wahl, k.aktuell) : ""}</div>`;
  }

  _korrekturWahl(d, domain, eintrag, tun, titel, wahl, aktuell) {
    return `<select data-pebs-az class="vt-wahl" data-tun="${tun}" data-dok="${esc(d.id)}" data-domain="${esc(domain)}" data-eintrag="${esc(eintrag || "")}" aria-label="${esc(titel)}"><option value="">${esc(titel)}</option>${wahl.filter((o) => String(o.wert) !== String(aktuell || "")).map((o) => `<option value="${esc(o.wert)}">${esc(o.name)}</option>`).join("")}</select>`;
  }

  async _korrigieren(dok, domain, aktion, eintrag = "", wert = "") {
    if (this._vtLaeuft) return;
    this._vtLaeuft = `${dok}|${domain}|${eintrag}`;
    this._vtWahl = null;
    this._render();
    let r = null;
    try {
      r = await this._dienst("korrigieren", { id: dok, domain, aktion, eintrag, wert });
    } finally {
      this._vtLaeuft = "";
    }
    if (r) this._meldung(r.ok ? r.text || "Gespeichert." : r.fehler || "Nicht geändert.", !r.ok);
    this._verteilungNeu(dok);
    this._ladenBald();
    // manche Integrationen rechnen kurz nach – dann stimmt die Liste ohne erneutes Aufklappen
    setTimeout(() => this._verteilungNeu(dok), 4000);
  }

  /* Liste eines Dokuments neu holen; das Bisherige bleibt so lange stehen. */
  _verteilungNeu(dok) {
    const v = this._verteilung?.get(dok);
    if (v && !v.laedt) v.zeit = 0;
    if (this.isConnected) this._renderSchonend();
  }

  /* Ja/Nein zu „Weiterleiten an …?“ – schließt die Aufgabe (erledigt = ja, abgelehnt = nein). */
  _weiterleitenKnoepfe(a, d) {
    const k = (wert, icon, text, flach) => `<button class="knopf klein ${flach ? "flach" : ""}" data-aktion="weiter-antwort" data-dok="${esc(d.id)}" data-aufgabe="${esc(a.id)}" data-wert="${wert}"><ha-icon icon="${icon}"></ha-icon>${text}</button>`;
    return `<span class="vt-ja">${k("erledigt", "mdi:check", "Ja", false)}${k("abgelehnt", "mdi:close", "Nein", true)}</span>`;
  }

  /* Antwort des Dienstes „verteilung“ zu einem Dokument – gemerkt, sonst holen und danach neu zeichnen. */
  _verteilungHolen(d) {
    if (!this._hass?.services?.[DOMAIN]?.verteilung) return null;
    this._verteilung = this._verteilung || new Map();
    const sig = JSON.stringify([d.status, d.paperless_id, d.drive_pfad, d.auswertung?.stand, (d.weitergaben || []).map((w) => [w.ziel, w.status, w.zeit]), d.zahlung?.buchung, d.steuer?.relevant]);
    const alt = this._verteilung.get(d.id);
    if (alt && (alt.laedt || (alt.sig === sig && Date.now() - alt.zeit < VERTEILUNG_MERKEN_MS))) return alt;
    const neu = { sig, zeit: Date.now(), laedt: true, daten: alt?.daten || null, fehler: "" };
    this._verteilung.set(d.id, neu);
    this._hass.callWS({ type: "call_service", domain: DOMAIN, service: "verteilung", service_data: { id: d.id }, return_response: true }).then((w) => {
      const r = w?.response;
      if (r?.ok) neu.daten = r; else neu.fehler = r?.fehler || "keine Antwort";
    }).catch((x) => { neu.fehler = x?.message || String(x); }).finally(() => {
      neu.laedt = false;
      neu.zeit = Date.now();
      this._renderSchonend();
    });
    return neu;
  }

  _beobachtenHtml() {
    const e = this._d.einstellungen || {};
    const b = this._beob() || {};
    const name = ordnerName(e.import_ordner);
    let html = `<h4 data-anker="e:beobachten"><ha-icon icon="mdi:folder-eye-outline"></ha-icon> Dateien direkt in Synology Drive ablegen</h4>
      <label class="schalter"><input type="checkbox" name="beobachten" ${b.an ? "checked" : ""} ${e.webdav ? "" : "disabled"}><span>Dateien, die ich direkt in „${esc(name)}“ lege, automatisch importieren</span></label>
      <div class="klein">Import ${b.ruhe_min || 5} Minuten nach der letzten Änderung im Ordner – so bleibt Zeit, weitere Dateien nachzulegen. Ein Unterordner wird <b>ein</b> Dokument: Fotos und PDFs darin werden nach Namen sortiert zusammengefügt, die Originale kommen nach „_Originale“. Dateien, deren Inhalt schon in Paperless liegt, werden gelöscht und als Dublette gemeldet. Ordner mit „_“ vorne (z. B. „_Unsortiert“ von peBs Ordnerstruktur) bleiben liegen. Hochladen hier in der Karte wartet nicht.</div>`;
    if (!e.webdav) return html + `<div class="klein">Dafür muss die WebDAV-Integration (Synology Drive) eingerichtet sein.</div>`;
    html += this._umzugHtml(b);
    if (!b.an) return html;
    if (b.fehler) html += `<div class="hinweis-box fehler"><ha-icon icon="mdi:alert-outline"></ha-icon><div>${esc(b.fehler)}</div></div>`;
    const teile = [`zuletzt angesehen ${esc(zeit(b.geprueft))}`];
    if ((b.wartend || []).length) teile.push(`${b.wartend.length} ${b.wartend.length === 1 ? "Eintrag wartet" : "Einträge warten"}${b.import_um ? ` – Import ab ${esc(zeit(b.import_um))}` : ""}`);
    html += `<div class="klein">${teile.join(" · ")}</div>`;
    if ((b.wartend || []).length) html += `<ul class="klein-liste">${b.wartend.map((w) => `<li>${w.ordner ? "📁 " : ""}${esc(w.name)}${w.ordner ? ` (${w.anzahl} ${w.anzahl === 1 ? "Datei" : "Dateien"})` : ""}${w.leer ? " – noch leer bzw. nicht fertig übertragen" : ""}${w.fehler ? ` – <span class="rot">${esc(w.fehler)}</span>` : ""}</li>`).join("")}</ul>`;
    if ((b.importiert || []).length) html += `<div class="klein">Zuletzt importiert: ${b.importiert.map((x) => `${esc(x.name)} (${esc(zeit(x.zeit))})${x.hinweis ? ` – ${esc(x.hinweis)}` : ""}`).join(" · ")}</div>`;
    if ((b.uebersprungen || []).length) html += `<div class="klein">Übersprungen: ${b.uebersprungen.map((x) => `${esc(x.name)} – ${esc(x.grund)}`).join(" · ")}</div>`;
    const dup = b.duplikate;
    if (dup) {
      html += `<div class="klein">Durchsicht vom ${esc(zeit(dup.zeit))}: ${dup.verschoben || 0} schon importierte ${dup.verschoben === 1 ? "Datei" : "Dateien"} nach „_Duplikate“ verschoben.</div>`;
      if ((dup.rest || []).length) html += `<details class="ab-weg"><summary class="klein">Lagen bei der Durchsicht ohne Dokument im Import-Ordner (${dup.rest_anzahl})</summary><ul class="klein-liste">${dup.rest.map((x) => `<li>${esc(x.name)} – ${esc(x.grund)} <button class="knopf klein flach" data-aktion="doch-importieren" data-name="${esc(x.name)}"><ha-icon icon="mdi:import"></ha-icon>Doch importieren</button></li>`).join("")}</ul></details>`;
    }
    return html;
  }

  /* Dokumente, die ohne den Assistenten in Paperless ankommen (Scan-App, Mail-Regel von Paperless …). */
  _paperlessEingangHtml() {
    const e = this._d.einstellungen || {};
    const p = this._d.paperless_eingang || {};
    let html = `<h4 data-anker="e:paperless-eingang"><ha-icon icon="mdi:file-document-arrow-right-outline"></ha-icon> Dokumente, die direkt in Paperless ankommen</h4>
      <label class="schalter"><input type="checkbox" name="paperless_eingang" ${p.an ? "checked" : ""} ${e.paperless ? "" : "disabled"}><span>Auch übernehmen und auswerten lassen, was ohne den Assistenten in Paperless landet (Scan-App, Mail-Regel von Paperless, Hochladen in Paperless)</span></label>
      <div class="klein">Alle ${p.takt_min || 2} Minuten sieht der Assistent nach, was neu in Paperless ist und nicht den Tag „${esc(e.import_tag || "HA-Import")}“ trägt. Er nimmt es in die Liste, legt eine Kopie in den Import-Ordner und lässt Claude auswerten. Danach trägt er wie bei allem, was über ihn kommt, Titel, Absender, Dokumenttyp, Datum, Tags (auch „${esc(e.import_tag || "HA-Import")}“${e.erledigen_tag ? `, „${esc(e.erledigen_tag)}“, solange etwas zu tun ist` : ""}) und eine Notiz in Paperless ein. Höchstens ${p.max_tag || 20} am Tag von selbst; mehr (z. B. beim Nachimportieren eines Archivs) holst du mit „Doch übernehmen“.</div>`;
    if (!e.paperless) return html + `<div class="klein">Dafür muss die Integration Paperless-ngx eingerichtet sein.</div>`;
    if (!p.an) return html;
    if (p.fehler) html += `<div class="hinweis-box fehler"><ha-icon icon="mdi:alert-outline"></ha-icon><div>${esc(p.fehler)}</div></div>`;
    const teile = [p.geprueft ? `zuletzt nachgesehen ${esc(zeit(p.geprueft))}` : "noch nicht nachgesehen"];
    if (p.beginn) teile.push(`übernimmt, was seit ${esc(zeit(p.beginn))} ankam`);
    if (p.heute) teile.push(`in den letzten 24 Stunden ${p.heute} übernommen`);
    html += `<div class="klein">${teile.join(" · ")}</div>`;
    if ((p.uebernommen || []).length) html += `<div class="klein">Zuletzt übernommen: ${p.uebernommen.map((x) => `<button class="link" data-aktion="zeige" data-dok="${esc(x.dok)}">${esc(x.titel)}</button> (Paperless #${esc(String(x.id))}, ${esc(zeit(x.zeit))})`).join(" · ")}</div>`;
    if ((p.uebersprungen || []).length) {
      html += `<div class="klein">Nicht übernommen:</div><ul class="klein-liste">${p.uebersprungen.map((x) => `<li>${esc(x.titel)} (Paperless #${esc(String(x.id))}) – ${esc(x.grund)}${x.nachholbar ? ` <button class="knopf klein flach" data-aktion="pl-uebernehmen" data-nr="${esc(String(x.id))}"><ha-icon icon="mdi:download-outline"></ha-icon>Doch übernehmen</button>` : ""}</li>`).join("")}</ul>`;
    }
    return html;
  }

  /* Altbestand (ab 1.56.0): einmal alles durchsehen, was schon vor dem Assistenten in Paperless lag – in Schüben. */
  _altbestandHtml() {
    const e = this._d.einstellungen || {};
    const a = this._d.altbestand || {};
    const st = a.status || "aus";
    let html = `<h4 data-anker="e:altbestand"><ha-icon icon="mdi:archive-search-outline"></ha-icon> Altbestand in Paperless einmal durchsehen</h4>
      <div class="klein">Alles, was schon in Paperless lag, bevor es den Assistenten gab, wertet Claude einmal aus – wie ein neu angekommenes Dokument: Aufgaben unter „Zu tun“, Weitergabe (Kassenzettel an Einkäufe, Versicherungsunterlagen an Versicherungen, Krankmeldungen an die Krankenkasse …), Titel, Absender, Typ, Datum, Tags und Notiz in Paperless. Die Dateien bleiben nur in Paperless – keine Kopie nach Drive. In Schüben zu ${a.schub || 15}, frühestens alle ${String(a.abstand_h || 3.5).replace(".", ",")} Stunden (etwa 100 am Tag).</div>`;
    if (!e.paperless) return html + `<div class="klein">Dafür muss die Integration Paperless-ngx eingerichtet sein.</div>`;
    if (a.fehler) html += `<div class="hinweis-box fehler"><ha-icon icon="mdi:alert-outline"></ha-icon><div>${esc(a.fehler)}</div></div>`;
    if (st !== "aus" || a.gesamt) {
      const erledigt = Math.max(0, (a.gesamt || 0) - (a.offen || 0));
      const teile = [`${erledigt} von ${a.gesamt || 0} durchgesehen`];
      if (a.in_arbeit) teile.push(`${a.in_arbeit} ${a.in_arbeit === 1 ? "wartet" : "warten"} auf Claude`);
      if (a.uebersprungen_anzahl) teile.push(`${a.uebersprungen_anzahl} übersprungen`);
      if (st === "laeuft" && a.naechster_schub && a.offen) teile.push(`nächster Schub frühestens ${esc(zeit(a.naechster_schub))}`);
      if (st === "pause") teile.push("angehalten");
      if (st === "fertig") teile.push(a.abgebrochen ? `abgebrochen ${esc(zeit(a.fertig))}` : `fertig ${esc(zeit(a.fertig))}`);
      const proz = a.gesamt ? Math.round(100 * erledigt / a.gesamt) : 100;
      html += `<div class="ab-balken"><div style="width:${proz}%"></div></div><div class="klein">${teile.join(" · ")}</div>`;
      if ((a.ziele || []).length) html += `<div class="klein"><b>Weitergegeben:</b> ${a.ziele.map(([n, z]) => `${esc(n)} ${z}`).join(" · ")}</div>`;
      if ((a.arten || []).length) html += `<div class="klein"><b>Gefunden:</b> ${a.arten.map(([n, z]) => `${esc(n)} ${z}`).join(" · ")}${a.aufgaben_offen ? ` · <b>${a.aufgaben_offen}</b> offene Aufgaben` : ""}</div>`;
      if ((a.uebersprungen || []).length) html += `<details class="ab-weg"><summary class="klein">Übersprungen (${a.uebersprungen_anzahl})</summary><ul class="klein-liste">${a.uebersprungen.map((x) => `<li>${esc(x.titel)} (Paperless #${esc(String(x.id))}) – ${esc(x.grund)}</li>`).join("")}</ul></details>`;
    }
    const k = [];
    if (st === "aus" || st === "fertig") k.push(`<button class="knopf klein" data-aktion="ab-start"><ha-icon icon="mdi:play-outline"></ha-icon>${a.gesamt ? "Noch einmal durchsehen" : "Durchsicht starten"}</button>`);
    if (st === "laeuft") k.push(`<button class="knopf klein flach" data-aktion="ab-jetzt"><ha-icon icon="mdi:fast-forward-outline"></ha-icon>Nächster Schub jetzt</button>`, `<button class="knopf klein flach" data-aktion="ab-pause"><ha-icon icon="mdi:pause"></ha-icon>Anhalten</button>`);
    if (st === "pause") k.push(`<button class="knopf klein" data-aktion="ab-weiter"><ha-icon icon="mdi:play-outline"></ha-icon>Fortsetzen</button>`);
    if (st === "laeuft" || st === "pause") k.push(`<button class="knopf klein flach" data-aktion="ab-abbrechen"><ha-icon icon="mdi:stop"></ha-icon>Abbrechen</button>`);
    return html + `<div class="knoepfe">${k.join("")}</div>`;
  }

  /* ab 1.60: Termine im Kalender – Claude darf bei Rückfragen in die Google-Kalender sehen und auf Wunsch verschieben. */
  _termineEinstellungHtml() {
    const t = this._d?.termine || { an: false, kalender: [] };
    const zugriff = { owner: "änderbar", writer: "änderbar", reader: "nur lesen", freeBusyReader: "nur frei/belegt" };
    let html = `<h4 data-anker="e:termine"><ha-icon icon="mdi:calendar-search"></ha-icon> Termine im Kalender (Rückfragen)</h4>
      <label class="schalter"><input type="checkbox" name="termine" ${t.an ? "checked" : ""}><span>Claude darf bei Rückfragen in deine Google-Kalender sehen und Termine verschieben, wenn du darum bittest</span></label>`;
    if (!(t.kalender || []).length) return html + `<div class="klein">Keine Google-Kalender gefunden – dafür muss die Google-Integration (Google Calendar) in Home Assistant eingerichtet sein.</div>`;
    html += `<div class="klein">Diese Kalender darf Claude sehen (Haken weg = ausgeblendet):</div><div class="termin-kalender">${t.kalender.map((k) => `<label class="schalter"><input type="checkbox" name="termin-kalender" value="${esc(k.entity_id)}" ${k.frei ? "checked" : ""} ${t.an ? "" : "disabled"}><span>${esc(k.name)}${k.zugriff ? ` <span class="klein">· ${esc(zugriff[k.zugriff] || k.zugriff)}</span>` : ""}</span></label>`).join("")}</div>`;
    return html + `<div class="klein">Verschoben werden nur einzelne eigene Termine ohne Gäste und nur, wenn du in der Rückfrage darum bittest – Serientermine, Einladungen anderer und Termine mit Gästen nennt Claude dir nur. Niemand bekommt eine Nachricht. Jede Änderung steht unter der Antwort und lässt sich dort zurücknehmen.</div>`;
  }

  /* ab 1.70: Haushalt – Geburtsdaten. Claude bekommt daraus das Alter (personen) und prüft Altersregeln selbst, etwa
     „Kinder unter 18 von Zuzahlungen befreit“ – solche Schreiben kommen ohne Aufgabe als „nichts zu tun“. Jedes Feld
     speichert beim Ändern (kein Speichern-Knopf: ein Neuzeichnen verliert so nichts). Die Erklärung ist zugeklappt. */
  _haushaltHtml() {
    const e = this._d?.einstellungen || {};
    const namen = e.haushalt || [];
    const daten = e.geburtsdaten || {};
    const alter = Object.fromEntries((e.personen || []).map((p) => [p.name, p.alter]));
    let html = `<h4 data-anker="e:haushalt"><ha-icon icon="mdi:account-group-outline"></ha-icon> Haushalt – Geburtsdaten für Claude</h4>
      <div class="klein">Mit dem Alter prüft Claude Altersregeln selbst – etwa, dass Kinder unter 18 keine Zuzahlungen leisten. Solche Schreiben kommen dann ohne Aufgabe als „nichts zu tun“.</div>`;
    if (!namen.length) return html + `<div class="klein">Keine Personen in Home Assistant gefunden (Einstellungen › Personen).</div>`;
    html += `<div class="gd-liste">${namen.map((n) => `<label class="gd-zeile"><span class="gd-name">${esc(n)}</span><input class="feld" type="date" name="geburtsdatum" data-name="${esc(n)}" value="${esc(daten[n] || "")}" max="${heuteIso()}"><span class="klein gd-alter">${alter[n] != null ? `${alter[n]} Jahre` : "kein Datum"}</span></label>`).join("")}</div>`;
    return html + this._hilfe("haushalt", "Wozu? So funktioniert's", [
      `Claude kennt sonst nur die <b>Namen</b> der Personen in Home Assistant, nicht ihr Alter. Ein Schreiben, das für ein Kind gar nicht gilt – etwa zu Zuzahlungen, von denen Kinder und Jugendliche unter 18 befreit sind –, bekäme sonst eine Aufgabe wie für einen Erwachsenen.`,
      `Mit Geburtsdatum bekommt Claude bei jeder Auswertung und jeder Rückfrage das <b>aktuelle Alter</b> – es rechnet sich jeden Tag neu, du musst nichts nachtragen. Nennt ein Schreiben eine Ausnahme oder Bedingung (Altersgrenze, Befreiung, „nur für Neukunden“ …), die für die Person gilt, gibt es dafür keine Aufgabe: Das Dokument steht bei „nichts zu tun“, und unter „Was ist zu tun?“ steht der Grund in einem Satz.`,
      `Greift eine Altersgrenze erst später, sagt Claude, ab wann sie gilt (mit Datum). Ist unklar, ob eine Bedingung zutrifft – zum Beispiel ohne Geburtsdatum –, beginnt die Aufgabe mit „Nur falls …“ und ist höchstens „sollte“.`,
      `<b>Speichern:</b> Jedes Feld speichert, sobald du ein Datum gewählt hast; Feld leeren entfernt es. Die Liste sind die Personen aus Home Assistant (Einstellungen › Personen). Die Geburtsdaten bleiben in Home Assistant – Claude bekommt nur Name, Geburtsdatum und Alter.`,
      `Gilt für neue Auswertungen. Ein schon ausgewertetes Dokument mit so einer Aufgabe: „Neu auswerten“ – oder Claude fragen; schlägt Claude dann „nichts zu tun“ vor, steht das Dokument nach „Übernehmen“ bei „nichts zu tun“.`,
    ]);
  }

  /* Scans ohne Texterkennung (ab 1.49.0): Text aus Paperless in die Datei in Drive übernehmen. */
  _textebeneHtml() {
    const e = this._d.einstellungen || {};
    const ersetzt = this._dokumente().filter((d) => d.textebene?.status === "ersetzt").length;
    let html = `<h4 data-anker="e:textebene"><ha-icon icon="mdi:text-recognition"></ha-icon> Scans ohne Texterkennung</h4>
      <label class="schalter"><input type="checkbox" name="textebene" ${e.textebene ? "checked" : ""} ${e.paperless && e.webdav ? "" : "disabled"}><span>Hat ein PDF Seiten ohne Text, die Datei in Drive durch die Fassung aus Paperless mit dessen Texterkennung ersetzen</span></label>
      <div class="klein">Für Scans, die ohne Texterkennung ankommen – etwa aus einer Scan-App, die exportiert hat, bevor ihre Texterkennung fertig war, oder aus Fotos zusammengefügt. Danach kannst du auch in Drive darin suchen und Text markieren. Ersetzt wird nur, wenn Paperless auf den Seiten ohne Text etwas erkannt hat, die Seitenzahl gleich ist und die Datei in Drive seit dem Import niemand geändert hat; das Original bleibt in Paperless. Gilt für PDFs, die ankommen, während der Schalter an ist.</div>`;
    if (!e.paperless || !e.webdav) return html + `<div class="klein">Dafür müssen Paperless-ngx und die WebDAV-Integration (Synology Drive) eingerichtet sein.</div>`;
    if (ersetzt) html += `<div class="klein">Bisher bei ${ersetzt} ${ersetzt === 1 ? "Dokument" : "Dokumenten"} ergänzt – am Dokument unter „Ablage &amp; Abschluss“.</div>`;
    return html;
  }

  /* ab 1.57: PDFs mit Passwort – hinterlegte Passwörter (nur Bezeichnung und wie oft sie gepasst haben, nie das Passwort
     selbst), neues eintragen (verschlüsselt mit dem Einmalschlüssel wie der Token), entfernen mit Rückfrage. */
  _pdfPasswortHtml() {
    const liste = this._d?.pdf_passwoerter || [];
    const admin = !!this._hass?.user?.is_admin;
    const gesperrt = this._dokumente().filter((d) => d.pdf_schutz?.status === "gesperrt").length;
    let html = `<h4 data-anker="e:pdf-passwort"><ha-icon icon="mdi:file-lock-open-outline"></ha-icon> PDFs mit Passwort</h4>
      <div class="klein">Kommt ein PDF mit Passwort an – hochgeladen, im Import-Ordner, als Mail-Anhang oder direkt in Paperless –, probiert der Assistent die hier hinterlegten Passwörter. Passt eins, bekommen Drive und Paperless die Fassung ohne Passwort, und alles läuft weiter wie sonst. Passt keins, wartet das Dokument mit einem Hinweis.</div>`;
    if (gesperrt) html += `<div class="hinweis-box warnung"><ha-icon icon="mdi:file-lock-outline"></ha-icon><div>${gesperrt === 1 ? "1 PDF wartet" : `${gesperrt} PDFs warten`} auf ein passendes Passwort – nach dem Speichern geht es von selbst weiter.</div></div>`;
    html += liste.length ? `<ul class="klein-liste pw-liste">${liste.map((p) => this._pdfPasswortZeile(p, admin)).join("")}</ul>` : `<div class="klein">Noch kein Passwort hinterlegt.</div>`;
    html += this._pdfAlleHtml(liste.length, admin);
    if (admin) {
      html += `<div class="pw-neu" data-anker="e:pdf-passwort-neu">
        <input class="feld" name="pdf_pw_name" placeholder="Wofür, z. B. Gehaltsabrechnungen" maxlength="60" autocomplete="off">
        <div class="pw-zeile"><input class="feld" name="pdf_pw" type="password" placeholder="Passwort des PDFs" maxlength="127" autocomplete="new-password" autocapitalize="off" spellcheck="false">
        <button class="mini" data-aktion="pdf-pw-zeigen" title="Passwort zeigen bzw. verbergen" aria-label="Passwort zeigen bzw. verbergen"><ha-icon icon="mdi:eye-outline"></ha-icon></button></div>
        <div class="knoepfe"><button class="knopf klein" data-aktion="pdf-pw-speichern"><ha-icon icon="mdi:content-save-outline"></ha-icon>Speichern</button></div>
      </div>`;
    } else {
      html += `<div class="klein">Passwörter hinterlegen können nur Administratoren.</div>`;
    }
    html += this._hilfe("pdf-passwort", "PDFs mit Passwort – so geht's", [
      `<b>Hinterlegen</b>: Wofür das Passwort ist (z. B. „Gehaltsabrechnungen“) hilft nur dir beim Auseinanderhalten. Das Passwort wird verschlüsselt übertragen, liegt nur in Home Assistant in einer eigenen Datei und wird nirgends mehr angezeigt – auch nicht in der Diagnose, und Claude bekommt es nie. Zum Ändern entfernen und neu eintragen.`,
      `<b>Wann es probiert wird</b>: bei jedem PDF mit Passwort, das ankommt – das zuletzt passende Passwort zuerst. Je Passwort steht, wie oft es gepasst hat. Ein PDF, das sich nur nicht drucken oder ändern lässt, aber ohne Passwort öffnet, bleibt, wie es ist.`,
      `<b>Was dann passiert</b>: Drive und Paperless bekommen nur die Fassung ohne Passwort. Lag die Datei schon im Import-Ordner, wird sie dort ersetzt – nur wenn sie noch genau so daliegt. Kam sie direkt in Paperless an, lädt der Assistent die Fassung ohne Passwort hoch und legt die alte danach in den Papierkorb von Paperless.`,
      `<b>Passt keins</b>, wartet das Dokument mit „Passwort fehlt“ – Drive und Paperless bekommen noch nichts. Speicherst du hier ein Passwort, versucht er es gleich noch einmal. „Ohne Entsperren weiter“ am Dokument verarbeitet es mit Passwort wie früher.`,
      `<b>Ältere PDFs mit Passwort</b>, die schon in Paperless liegen (auch unter „Zu entscheiden“, etwa „Beträge nicht lesbar“ aus peBs Gehaltsabrechnungen): In der Vorschau steht „Entsperren und neu einlesen“. Die Fassung ohne Passwort kommt als neues Dokument nach Drive und Paperless, übernimmt Titel, Absender, Typ und Tags, und die alte kommt überall weg – in Paperless in den Papierkorb, dort wiederherstellbar.`,
      `<b>Altbestand</b>: Bei der einmaligen Durchsicht von Paperless ersetzt der Assistent nichts von selbst – ein PDF mit Passwort bekommt nur einen Hinweis. „Alle entsperren und neu einlesen“ (hier, sobald solche Dokumente in der Liste stehen) erledigt sie in einem Rutsch; die neuen Fassungen bleiben wie der übrige Altbestand nur in Paperless. Dasselbe gilt für Dokumente, die mit „Ohne Entsperren weiter“ durchliefen.`,
    ]);
    return html;
  }

  /* Dokumente der Liste, die mit Passwort in Paperless liegen (Altbestand oder „Ohne Entsperren weiter“) – alle auf
     einmal entsperren und neu einlesen (je Dokument der Dienst entsperren, nacheinander). */
  _pdfAlte() { return this._dokumente().filter((d) => ["altbestand", "ohne"].includes(d.pdf_schutz?.status)); }

  _pdfAlleHtml(passwoerter, admin) {
    const alte = this._pdfAlte();
    const l = this._pdfAlleLauf;
    if (l?.laeuft) return `<div class="hinweis"><ha-icon icon="mdi:timer-sand"></ha-icon>Wird entsperrt und neu eingelesen … ${l.fertig} von ${l.anzahl}</div>`;
    let html = l?.text ? `<div class="hinweis"><ha-icon icon="mdi:lock-open-variant-outline"></ha-icon>${esc(l.text)}</div>` : "";
    if (!alte.length) return html;
    html += `<div class="klein">${alte.length === 1 ? "1 Dokument liegt" : `${alte.length} Dokumente liegen`} mit Passwort in Paperless (Altbestand oder „Ohne Entsperren weiter“) – Paperless und Claude können ${alte.length === 1 ? "es" : "sie"} nicht lesen.</div>`;
    if (!admin || !passwoerter || !this._hass?.services?.[DOMAIN]?.entsperren) return html;
    if (this._pdfAlleFrage) {
      return html + `<div class="frage"><b>${alte.length === 1 ? "Dieses Dokument" : `Alle ${alte.length}`} entsperren und neu einlesen?</b><div class="klein">Mit den hinterlegten Passwörtern: Die Fassung ohne Passwort kommt als neues Dokument und übernimmt Titel, Absender, Typ und Tags aus Paperless; sobald Paperless sie hat, kommt die alte überall weg – in Paperless in den Papierkorb (dort wiederherstellbar), samt ihrem Eintrag hier mit Auswertung und Aufgaben. Wo kein Passwort passt, bleibt alles, wie es ist.</div><div class="knoepfe"><button class="knopf klein" data-aktion="pdf-alle"><ha-icon icon="mdi:lock-open-variant-outline"></ha-icon>Ja, entsperren</button><button class="knopf klein flach" data-aktion="pdf-alle-nein">Abbrechen</button></div></div>`;
    }
    return html + `<div class="knoepfe"><button class="knopf klein flach" data-aktion="pdf-alle-frage"><ha-icon icon="mdi:lock-open-variant-outline"></ha-icon>${alte.length === 1 ? "Entsperren und neu einlesen" : "Alle entsperren und neu einlesen"}</button></div>`;
  }

  async _pdfAlleEntsperren() {
    const ids = this._pdfAlte().map((d) => d.id);
    const l = { laeuft: true, anzahl: ids.length, fertig: 0, ok: 0, fehler: [] };
    this._pdfAlleLauf = l;
    this._pdfAlleFrage = false;
    this._renderSchonend();
    for (const id of ids) {
      this._letzterFehler = "";
      const r = await this._dienst("entsperren", { id }, true);
      l.fertig += 1;
      if (r?.ok) l.ok += 1;
      else l.fehler.push(r?.fehler || this._letzterFehler || "nicht entsperrt");
      this._renderSchonend();
    }
    l.laeuft = false;
    const gruende = [...new Set(l.fehler)];
    l.text = `${l.ok === 1 ? "1 Dokument wird" : `${l.ok} Dokumente werden`} ohne Passwort neu eingelesen.${l.fehler.length ? ` Nicht entsperrt: ${l.fehler.length} (${gruende.slice(0, 2).join(" · ")}).` : ""}`;
    this._meldung(l.text, !l.ok);
    this._ladenBald();
  }

  _pdfPasswortZeile(p, admin) {
    const frage = this._pwWegFrage === p.id;
    const genutzt = p.anzahl ? `${p.anzahl}× gepasst, zuletzt ${esc(zeit(p.zuletzt))}` : "noch nie gebraucht";
    const knopf = !admin ? "" : frage
      ? `<span class="klein">Wirklich entfernen? PDFs mit diesem Passwort warten dann wieder.</span> <button class="knopf klein rot-voll" data-aktion="pdf-pw-weg" data-wert="${esc(p.id)}">Entfernen</button> <button class="knopf klein flach" data-aktion="pdf-pw-weg-nein">Abbrechen</button>`
      : `<button class="knopf klein flach rot" data-aktion="pdf-pw-weg-frage" data-wert="${esc(p.id)}">Entfernen</button>`;
    return `<li data-anker="pw:${esc(p.id)}"><ha-icon icon="mdi:key-outline"></ha-icon> <b>${esc(p.name || "Passwort")}</b> · seit ${esc(datum(p.gesetzt))} · ${genutzt} ${knopf}</li>`;
  }

  /* Neues Passwort speichern – wie der Token: Passwort (UTF-8) XOR Einmalschlüssel, damit es nicht lesbar im
     Protokoll von Home Assistant steht. Ergebnis für die Rückmeldung am Knopf: true oder der Grund. */
  async _pdfPasswortSpeichern() {
    const feld = this.shadowRoot.querySelector("input[name=pdf_pw]");
    const nameFeld = this.shadowRoot.querySelector("input[name=pdf_pw_name]");
    const passwort = feld?.value || "";
    const nein = (text) => { this._meldung(text, true); return text; };
    if (!passwort) return nein("Bitte das Passwort eintragen.");
    this._letzterFehler = "";
    const s = await this._dienst("schluessel_vorbereiten");
    if (!s) return this._letzterFehler || false;
    const block = Uint8Array.from(atob(s.schluessel), (c) => c.charCodeAt(0));
    const t = new TextEncoder().encode(passwort);
    if (t.length > block.length) return nein("Das Passwort ist zu lang.");
    const wert = btoa(String.fromCharCode(...t.map((b, i) => b ^ block[i])));
    const r = await this._dienst("pdf_passwort", { aktion: "neu", id: s.id, wert, bezeichnung: (nameFeld?.value || "").trim() });
    if (!r) return this._letzterFehler || false;
    if (!r.ok) return nein(r.fehler || "Nicht gespeichert.");
    if (feld) feld.value = "";
    if (nameFeld) nameFeld.value = "";
    if (this._d) this._d.pdf_passwoerter = r.passwoerter || this._d.pdf_passwoerter;
    const n = r.versucht || 0;
    this._meldung(r.hinweis || (n ? `Gespeichert – ${n === 1 ? "1 PDF mit Passwort wird" : `${n} PDFs mit Passwort werden`} jetzt noch einmal versucht.` : "Gespeichert – PDFs mit diesem Passwort werden ab jetzt entsperrt."));
    this._ladenBald();
    return true;
  }

  /* „Passwort hinterlegen“: zu den Einstellungen, Abschnitt „PDFs mit Passwort“ (aus „Zu überweisen“: in den Assistenten). */
  _zuPdfPasswort() {
    if (this._nurTab()) { this._imAssistenten(); return; }
    this._tab = "einstellungen";
    this._zielSetzen('[data-anker="e:pdf-passwort"]', "anfang", 4000);
    this._render();
  }

  /* ab 1.57: am Dokument – wartet (Passwort fehlt), ohne Entsperren weiter oder entsperrt (womit, was mit der alten
     Fassung ist). */
  _pdfSchutzHtml(d) {
    const s = d.pdf_schutz;
    if (!s) return "";
    if (s.status === "gesperrt") {
      const admin = !!this._hass?.user?.is_admin;
      return `<div class="knoepfe">${admin ? `<button class="knopf klein" data-aktion="pdf-passwort-ort"><ha-icon icon="mdi:key-plus"></ha-icon>Passwort hinterlegen</button>` : ""}<button class="knopf klein flach" data-aktion="ohne-entsperren" data-dok="${esc(d.id)}"><ha-icon icon="mdi:file-lock-outline"></ha-icon>Ohne Entsperren weiter</button></div>`;
    }
    if (s.status === "ohne") return `<div class="hinweis"><ha-icon icon="mdi:file-lock-outline"></ha-icon>PDF mit Passwort – ohne Entsperren weiterverarbeitet: In Drive und Paperless liegt es mit Passwort. Mit einem passenden hinterlegten Passwort bietet „Ansehen“ „Entsperren und neu einlesen“ an.</div>`;
    if (s.status === "altbestand") return `<div class="hinweis"><ha-icon icon="mdi:file-lock-outline"></ha-icon>PDF mit Passwort – liegt so in Paperless, deshalb können Paperless und Claude es nicht lesen. „Ansehen“ → „Entsperren und neu einlesen“ (mit einem hinterlegten Passwort) legt eine Fassung ohne Passwort an; sie bleibt wie der übrige Altbestand nur in Paperless.</div>`;
    if (s.status !== "entsperrt") return "";
    const teile = [`PDF mit Passwort – entsperrt${s.name ? ` mit dem Passwort „${esc(s.name)}“` : ""}${s.zeit ? ` (${esc(zeit(s.zeit))})` : ""}. Drive und Paperless haben die Fassung ohne Passwort.`];
    if (s.drive === "geaendert") teile.push("In Drive lag inzwischen eine geänderte Datei – sie blieb, wie sie ist.");
    const e = s.ersetzt;
    if (e?.erledigt) teile.push(`Die alte Fassung mit Passwort ist weg${e.text ? ` – ${esc(e.text)}` : "."}`);
    else if (e && !e.fehler) teile.push("Die alte Fassung mit Passwort kommt weg, sobald Paperless diese hat.");
    if (s.signiert) teile.push("Das PDF war digital signiert – in der Fassung ohne Passwort gilt die Signatur nicht mehr.");
    return `<div class="hinweis"><ha-icon icon="mdi:lock-open-variant-outline"></ha-icon>${teile.join(" ")}</div>`;
  }

  /* Import-Ordner gewechselt: Stand des Umzugs (läuft noch) bzw. Ergebnis der letzten 30 Tage. */
  _umzugHtml(b) {
    const u = b?.umzug;
    if (!u) return "";
    const von = esc(ordnerName(u.von) || u.von || "");
    const nach = esc(ordnerName(u.nach) || u.nach || "");
    if (b.umzug_wartet) return `<div class="hinweis-box warnung"><ha-icon icon="mdi:folder-sync-outline"></ha-icon><div>Import-Ordner gewechselt – der Inhalt von „${von}“ zieht nach „${nach}“ um${u.fehler ? `. Noch nicht geklappt: ${esc(u.fehler)} (Versuch ${u.versuche || 1}, jede Minute neu)` : " …"}</div></div>`;
    const alt = Date.now() - new Date(u.zeit || 0).getTime() > 30 * 86400000;
    if (alt) return "";
    const n = Number(u.verschoben) || 0;
    const teile = [];
    if (u.status === "uebersprungen") teile.push(esc(u.hinweis || "nichts verschoben"));
    else {
      teile.push(`${n} ${n === 1 ? "Eintrag" : "Einträge"} verschoben`);
      if (u.dokumente) teile.push(`${u.dokumente} ${u.dokumente === 1 ? "Dokument" : "Dokumente"} angepasst`);
      teile.push(u.geloescht ? `„${von}“ gelöscht` : `„${von}“ ist geblieben`);
      if ((u.rest || []).length) teile.push(`noch darin: ${u.rest.map(esc).join(", ")}`);
      if (u.hinweis) teile.push(esc(u.hinweis));
    }
    const fehler = u.fehler ? `<div class="klein rot">${esc(u.fehler)}</div>` : "";
    return `<div class="klein">Umzug ${esc(zeit(u.zeit))} von „${von}“ nach „${nach}“: ${teile.join(" · ")}.</div>${fehler}`;
  }

  _zieleHtml() {
    const ziele = this._d.ziele || [];
    if (!ziele.length) return "";
    return `<h4 data-anker="e:ziele"><ha-icon icon="mdi:share-variant-outline"></ha-icon> Weitergabe an andere peBs-Integrationen</h4>
      <div class="klein">Erkennt der Assistent ein Dokument für eine dieser Integrationen, gibt er es weiter und schreibt am Dokument dazu, was daraus wurde.</div>
      <ul class="klein-liste">${ziele.map((z) => `<li>${z.da ? "✓" : "–"} <b>${esc(z.name)}</b>${z.ort ? ` <button class="link" data-aktion="ort" data-pfad="${esc(z.ort.pfad)}">(${esc(z.ort.titel)})</button>` : ""}: ${esc(z.was)}${z.da ? "" : " – nicht eingerichtet"}</li>`).join("")}</ul>`;
  }

  /* peBs-Verbund (ab 1.69.0): Der Assistent ist die Zentrale für Meldungen, Aufgaben und Fragen aller
     peBs-Integrationen (verbund.py, docs/verbund.md) – welche Integrationen ihre Einträge melden und was zuletzt an
     einer Stelle erledigt und überall nachgezogen wurde. */
  _verbundHtml() {
    const v = this._d.verbund || {};
    const quellen = v.quellen || [];
    const namen = Object.fromEntries(quellen.map((q) => [q.domain, q.name]));
    const stand = { erledigt: "erledigt", ignoriert: "ignoriert", spaeter: "später", offen: "wieder offen" };
    const liste = quellen.map((q) => `<div class="klein">• <b>${esc(q.name)}</b>: ${q.eintraege} Einträge, davon ${q.offen} offen</div>`).join("")
      || `<div class="klein">Noch meldet keine Integration ihre Einträge – das tun peBs Kontoauszüge ab 1.32.0 und peBs Familienaufgaben ab 1.18.0, weitere folgen.</div>`;
    const log = (v.log || []).slice(0, 12).map((x) => {
      const mehr = [x.weiter?.length ? `auch in ${x.weiter.length} weiteren Einträgen` : "", x.fragen ? `${x.fragen} Claude-Frage${x.fragen === 1 ? "" : "n"}` : "", x.aufgaben ? `${x.aufgaben} Aufgabe${x.aufgaben === 1 ? "" : "n"}` : ""].filter(Boolean).join(", ");
      return `<div class="klein">${esc(zeit(x.zeit))} · ${esc(x.titel || x.id)} – ${esc(stand[x.status] || x.status)} in ${esc(namen[x.herkunft] || x.herkunft)}${mehr ? ` (${esc(mehr)})` : ""}</div>`;
    }).join("");
    return `<h4 data-anker="e:verbund"><ha-icon icon="mdi:link-variant"></ha-icon> peBs-Verbund – Meldungen, Aufgaben und Fragen aller Integrationen</h4>
      <div class="klein">Erledigst, ignorierst oder öffnest du eine Meldung in einer peBs-Integration, gilt das hier zentral auch für dieselbe Sache in den anderen Integrationen, für Claude-Fragen und für Aufgaben, die daraus entstanden sind. Unter jedem Eintrag steht zugeklappt „Dazu in anderen Integrationen: …“.</div>
      ${liste}${log ? `<div class="klein" style="margin-top:6px"><b>Zuletzt überall nachgezogen:</b></div>${log}` : ""}`;
  }

  _einstellungenHtml() {
    const e = this._d.einstellungen || {};
    const s = this._d.sofort || {};
    const l = this._d.lauf || {};
    const p = this._pruefung;
    const modus = EINSORTIEREN.map(([k, n, t]) => `<button class="wahl ${e.einsortieren === k ? "an" : ""}" data-aktion="einsortieren" data-wert="${k}"><b>${n}</b><small>${t}</small></button>`).join("");
    const std = this._standardAnsicht();
    const ansichten = ZU_TUN_ANSICHTEN.map(([k, n, , t]) => `<button class="wahl ${std === k ? "an" : ""}" data-aktion="zu-tun-standard" data-wert="${k}" aria-pressed="${std === k}"><b>${n}</b><small>${t}</small></button>`).join("");
    const wer = this._hass?.user?.name;
    return `
      <h4 data-anker="e:zu-tun"><ha-icon icon="mdi:clipboard-check-outline"></ha-icon> Liste „Zu tun“ – Standardansicht</h4>
      <div class="wahlen">${ansichten}</div>
      <div class="klein">So zeigt „Zu tun“ die Aufgaben beim Öffnen – gilt für dich${wer ? ` (${esc(wer)})` : ""} auf allen Geräten. Umschalten geht jederzeit über der Liste. <b>neu</b> (blau) steht an allem, was seit deinem letzten Blick auf die Liste dazukam.</div>

      <h4 data-anker="e:einsortieren"><ha-icon icon="mdi:folder-move-outline"></ha-icon> Einsortieren in Synology Drive</h4>
      <div class="wahlen">${modus}</div>
      <label class="schalter"><input type="checkbox" name="umbenennen" ${e.umbenennen ? "checked" : ""}><span>Beim Einsortieren umbenennen (JJJJ-MM-TT Absender – Inhalt)</span></label>
      ${e.einsortieren !== "aus" && this._dokumente().some((d) => d.im_import && d.auswertung) ? `<div class="knoepfe"><button class="knopf klein flach" data-aktion="alle-ablage"><ha-icon icon="mdi:folder-search-outline"></ha-icon>Ordner für alle Dokumente im Import-Ordner bestimmen</button></div>` : ""}
      <div class="klein">Import-Ordner: ${esc(e.import_ordner)} · Ablage unter: ${esc(e.ablage_wurzel)}</div>

      <h4 data-anker="e:alte"><ha-icon icon="mdi:archive-check-outline"></ha-icon> Alte Dokumente</h4>
      <label class="schalter"><input type="checkbox" name="alte-abschliessen" ${e.alte_abschliessen ? "checked" : ""}><span>Dokumente ohne Aufgabe automatisch abschließen</span></label>
      <div class="klein">Ist nichts zu tun, zu klären oder zu bezahlen, kommt es etwa eine halbe Stunde nach der Auswertung von selbst unter „Abgeschlossen“. In der Suche bleibt es.</div>

      ${this._beobachtenHtml()}

      ${this._paperlessEingangHtml()}
      ${this._dublettenEinstellungHtml()}

      ${this._altbestandHtml()}

      ${this._textebeneHtml()}

      ${this._pdfPasswortHtml()}

      ${this._rezepteEinstellungHtml()}

      ${this._zieleHtml()}

      ${this._verbundHtml()}

      ${this._postfachHtml()}

      ${this._termineEinstellungHtml()}

      ${this._haushaltHtml()}

      <h4 data-anker="e:claude"><ha-icon icon="mdi:robot-outline"></ha-icon> Auswertung durch Claude</h4>
      <div class="kacheln">
        <div class="kachel"><div class="k-titel">Sofort nach dem Hochladen</div><div class="k-wert ${s.aktiv ? "gruen" : ""}">${s.aktiv ? "an" : "aus"}</div><div class="k-unter">${s.token ? `Token seit ${esc(datum(s.token_seit))}` : "kein Token"}${s.url ? "" : " · keine Aufgabe"}</div></div>
        <div class="kachel"><div class="k-titel">Geplante Läufe</div><div class="k-wert">${esc((e.plan || []).join(" · ") || "–")}</div><div class="k-unter">täglich${e.naechster_lauf ? ` · nächster ${esc(zeit(e.naechster_lauf))}` : ""}</div></div>
        <div class="kachel"><div class="k-titel">Letzte Auswertung</div><div class="k-wert klein-wert">${esc(zeit(l.zeit))}</div><div class="k-unter">${esc(l.text || "")}${l.fehler ? ` · <span class="rot">${esc(l.fehler)}</span>` : ""}</div></div>
      </div>
      ${s.fehler ? `<div class="hinweis-box fehler"><ha-icon icon="mdi:alert-outline"></ha-icon><div>${esc(s.fehler)}<div class="klein">${esc(zeit(s.fehler_stand))}</div></div></div>` : ""}
      ${s.letzter_start ? `<div class="klein">Zuletzt gestartet ${esc(zeit(s.letzter_start))}${s.session_url ? ` · <a href="${esc(s.session_url)}" target="_blank" rel="noopener">Lauf ansehen</a>` : ""}</div>` : ""}
      <details class="token" data-anker="e:token" ${s.aktiv ? "" : "open"}><summary>Token und Aufgabe eintragen</summary>
        <ol class="klein">
          <li>Im Browser <a href="https://claude.ai/code/routines" target="_blank" rel="noopener">claude.ai/code/routines</a> öffnen und die Aufgabe „peBs Assistent – Dokumente auswerten“ anklicken. Die Chat-Ansicht (claude.ai/scheduled-task/…) bietet keinen API-Auslöser.</li>
          <li>Menü ⋯ neben dem Namen → <b>Bearbeiten</b> (Edit) → in der Zeile <b>Auslöser</b> (Trigger) auf <b>+</b> → <b>API</b>. Es erscheinen „Fire URL“ und „Token“.</li>
          <li><b>Generate token</b> → den Token sofort kopieren. Er beginnt mit sk-ant-oat01- und wird nur einmal angezeigt; Speichern ist nicht nötig.</li>
          <li>Steht die Aufgabe dort nicht (sie wurde im Chat angelegt): dort eine neue Aufgabe „peBs Assistent – Sofort auswerten“ mit dem kurzen Text aus „Anweisung für Claude“ (unten), Auslöser <b>API</b> und nur dem Konnektor ha-mcp anlegen – der Token erscheint beim Erstellen. Die bisherige Aufgabe läuft weiter nach Zeitplan.</li>
          <li>Token hier eintragen, dazu die Fire URL (…/routines/trig_…/fire) als Startadresse${s.url ? ", wenn sie zu einer anderen Aufgabe gehört als die eingetragene" : ""}.</li>
        </ol>
        <input class="feld" name="adresse" placeholder="${s.url ? "Startadresse ist eingetragen – nur zum Ändern" : "Startadresse (Fire URL) oder trig_…"}" autocomplete="off">
        <input class="feld" name="token" type="password" placeholder="Token (sk-ant-oat01-…)" autocomplete="off">
        <div class="knoepfe"><button class="knopf klein" data-aktion="token"><ha-icon icon="mdi:content-save-outline"></ha-icon>Speichern</button>
        ${s.aktiv ? `<button class="knopf klein flach" data-aktion="test"><ha-icon icon="mdi:play-outline"></ha-icon>Testen</button>` : ""}
        ${s.token ? `<button class="knopf klein flach rot" data-aktion="token-weg">Token entfernen</button>` : ""}</div>
      </details>

      ${this._anweisungHtml()}

      <h4 data-anker="e:zahlungen"><ha-icon icon="mdi:bank-check"></ha-icon> Zahlungen (peBs Kontoauszüge)</h4>
      ${e.kontoauszuege ? `<div class="klein">Jede Rechnung (auch Lastschrift, Beitragsrechnung, Kaufbeleg oder Erstattung) wird nach jedem Import in peBs Kontoauszüge, nach jeder Auswertung und nach dem Start mit den Buchungen abgeglichen. Sicher gefundene Zahlungen werden zugeordnet: Zahlungsaufgaben abgehakt, die Rechnung an die Buchung gehängt${e.bezahlt_tag ? `, in Paperless Tag „${esc(e.bezahlt_tag)}“` : ""}. Unsichere stehen beim Dokument zum Bestätigen. Übersicht: Reiter Dokumente › Filter „Rechnungen“.</div>
      ${this._d.abgleich?.zeit ? `<div class="klein">Zuletzt ${esc(zeit(this._d.abgleich.zeit))}: ${esc(this._d.abgleich.text || "")}</div>` : ""}
      <div class="knoepfe"><button class="knopf klein flach" data-aktion="abgleichen"><ha-icon icon="mdi:bank-transfer"></ha-icon>Jetzt abgleichen</button></div>` : `<div class="klein">peBs Kontoauszüge ist nicht eingerichtet – ohne die Integration werden Zahlungen nicht automatisch erkannt.</div>`}

      <h4 data-anker="e:verbindungen"><ha-icon icon="mdi:lan-connect"></ha-icon> Verbindungen</h4>
      <div class="knoepfe"><button class="knopf klein flach" data-aktion="pruefen"><ha-icon icon="mdi:check-network-outline"></ha-icon>Paperless und Drive prüfen</button></div>
      ${p ? `<ul class="klein-liste">
        <li>${p.paperless?.ok ? "✓" : "✗"} Paperless ${p.paperless?.ok ? `erreichbar (${esc(p.paperless.url || "")})` : esc(p.paperless?.fehler || "")}</li>
        <li>${p.webdav?.ok ? "✓" : "✗"} Synology Drive ${p.webdav?.ok ? `erreichbar${p.webdav.import_ordner ? "" : " – Import-Ordner wird beim ersten Hochladen angelegt"}` : esc(p.webdav?.fehler || "")}</li></ul>` : ""}
      <div class="klein">Weitere Einstellungen (Paperless- und WebDAV-Zugang, Ordner, Tags, wer die Karte sehen darf): Einstellungen → Geräte &amp; Dienste → peBs Assistent → Konfigurieren.</div>`;
  }

  // ------------------------------------------------------------------ Rezepte

  _rezepte() { return this._d?.rezepte || []; }

  /* Offene Rezepte, zu denen keine offene Aufgabe „Rezept einlösen“ unter „Zu tun“ steht (geteilt, von Hand …). */
  /* Offene Rezepte für „Zu tun“ – ohne die, die dort schon als offene Aufgabe stehen, und ab 1.59.0 ohne die, deren
     Aufgabe ohne Tun abgeschlossen ist (aufgabe_zu: „ignoriert“ …). Im Reiter „Rezepte“ bleiben sie offen. */
  _rezepteZuTun() { return this._rezepte().filter((r) => r.status !== "eingeloest" && !r.aufgabe_offen && !r.aufgabe_zu); }

  /* Ablauf als Chip: orange in höchstens 7 Tagen, rot abgelaufen, grün eingelöst; „(berechnet)“, wenn der Assistent
     ihn aus Ausstellung und Art gerechnet hat. */
  _rezeptFristChip(r) {
    const klasse = r.stand === "abgelaufen" ? "frist ueber" : r.stand === "bald" ? "frist bald" : r.stand === "eingeloest" ? "gut" : "";
    const icon = r.stand === "eingeloest" ? "mdi:check" : r.stand === "unbekannt" ? "mdi:calendar-question" : "mdi:calendar-clock";
    return `<span class="chip ${klasse}"><ha-icon icon="${icon}"></ha-icon>${esc(r.text)}${r.bis_berechnet && r.stand !== "eingeloest" ? " (berechnet)" : ""}</span>`;
  }

  _rezeptHerkunft(r) {
    if (r.dokument) return `<button class="link" data-aktion="zeige" data-dok="${esc(r.dokument)}" title="Dokument öffnen"><ha-icon icon="mdi:file-document-outline"></ha-icon>${esc(r.dok_titel || "Dokument")}</button>`;
    return r.quelle === "geteilt" ? `<span class="chip"><ha-icon icon="mdi:share-variant-outline"></ha-icon>geteilt</span>` : `<span class="chip"><ha-icon icon="mdi:pencil-outline"></ha-icon>von Hand</span>`;
  }

  /* Reiter „Rezepte“: offene Rezepte nach Ablauf, darunter zugeklappt die eingelösten; oben „Rezept eintragen“, unten
     „Zuletzt geteilt“ (was die Home-Assistant-App beim Teilen geschickt hat – ohne Zugangscode). */
  // ------------------------------------------------------------------ Reiter Steuer (ab 1.66.0)

  /* Steuer-Eintrag eines Dokuments bzw. einer Mail (auch „nicht relevant“): aus dem Dokument, sonst aus der Liste. */
  _steuerEintrag(id) {
    const d = this._dokumente().find((x) => x.id === id);
    if (d && d.steuer !== undefined) return d.steuer;
    return (this._d?.steuer?.eintraege || []).find((e) => e.id === id) || null;
  }

  /* Gewähltes Steuerjahr – sonst von Januar bis Juli das Vorjahr (dann ist meist dessen Erklärung dran), danach das
     laufende Jahr, sonst das neueste mit Einträgen. */
  _steuerJahrWahl(jahre) {
    const liste = jahre.map((j) => j.jahr);
    if (this._steuerJahr && liste.includes(this._steuerJahr)) return this._steuerJahr;
    const jetzt = new Date();
    const j = jetzt.getFullYear();
    if (jetzt.getMonth() <= 6 && liste.includes(j - 1)) return j - 1;
    return liste.includes(j) ? j : liste[0];
  }

  _steuerHtml() {
    const st = this._d.steuer || {};
    const jahre = st.jahre || [];
    const alle = st.eintraege || [];
    const ohneJahr = alle.filter((e) => !e.jahr);
    if (!jahre.length) {
      return `<div class="leer klein"><ha-icon icon="mdi:calculator-variant-outline"></ha-icon><div>Noch nichts Steuerrelevantes in der Liste. Claude prüft jedes neue Dokument und trägt es hier ein.</div></div>${this._steuerUngeprueftHtml(st, null)}${this._steuerOhneJahrHtml(ohneJahr)}`;
    }
    const jahr = this._steuerJahrWahl(jahre);
    const j = jahre.find((x) => x.jahr === jahr) || jahre[0];
    const eintraege = alle.filter((e) => e.jahr === j.jahr);
    let html = `<div class="steuer-kopf" data-anker="st-kopf">
      <div class="pchips">${jahre.map((x) => `<button class="pchip ${x.jahr === j.jahr ? "an" : ""}" data-aktion="steuer-jahr" data-wert="${esc(x.jahr)}">${esc(x.jahr)}${x.anzahl ? ` <span class="pz">${esc(x.anzahl)}</span>` : ""}</button>`).join("")}</div>
      ${eintraege.length ? `<div class="knoepfe"><button class="knopf klein flach" data-aktion="steuer-kopieren" data-wert="${esc(j.jahr)}"><ha-icon icon="mdi:content-copy"></ha-icon>Als Text kopieren</button><button class="knopf klein flach" data-aktion="steuer-csv" data-wert="${esc(j.jahr)}"><ha-icon icon="mdi:file-delimited-outline"></ha-icon>CSV</button></div>` : ""}
    </div>`;
    if (j.bereiche.length) {
      html += `<table class="eck st-summen" data-anker="st-summen:${esc(j.jahr)}">${j.bereiche.map((b) => `<tr>
        <td><button class="link" data-aktion="steuer-bereich" data-wert="${esc(b.bereich)}"><ha-icon icon="${esc(b.icon)}"></ha-icon>${esc(b.name)}</button>${b.wo ? `<span class="klein">${esc(b.wo)}</span>` : ""}</td>
        <td>${b.summe || !b.ohne_betrag ? esc(euro(b.summe)) : "–"}<span class="klein">${b.anzahl} ${b.anzahl === 1 ? "Eintrag" : "Einträge"}${b.ohne_betrag ? `, ${b.ohne_betrag} ohne Betrag` : ""}</span></td></tr>`).join("")}</table>`;
    } else html += `<div class="klein">Für ${esc(j.jahr)} ist noch nichts eingetragen.</div>`;
    if (j.fehlend?.length) {
      html += `<div class="hinweis"><ha-icon icon="mdi:file-alert-outline"></ha-icon><div><b>Noch nicht da</b> (gab es für ${esc(j.jahr - 1)}): ${j.fehlend.map((f) => `${esc(f.titel || "Bescheinigung")}${f.absender ? ` – ${esc(f.absender)}` : ""}`).join(" · ")}<div class="klein">Jahresbescheinigungen kommen meist bis Ende Februar, die der Banken bis März. Kommt eine nicht mehr (Vertrag beendet), einfach übergehen.</div></div></div>`;
    }
    html += this._steuerUngeprueftHtml(st, j.jahr);
    for (const b of j.bereiche) {
      const zeilen = [];
      for (const e of eintraege) (e.posten || []).forEach((p, i) => { if (p.bereich === b.bereich) zeilen.push(this._steuerZeileHtml(e, p, i)); });
      html += `<h4 class="st-gruppe" data-anker="st-gruppe:${esc(b.bereich)}"><ha-icon icon="${esc(b.icon)}"></ha-icon>${esc(b.name)}<span class="st-summe">${b.summe || !b.ohne_betrag ? esc(euro(b.summe)) : ""}</span></h4>${zeilen.join("")}`;
    }
    html += this._steuerOhneJahrHtml(ohneJahr);
    if (st.nicht_relevant) html += `<div class="klein st-fuss">${esc(st.nicht_relevant)} ${st.nicht_relevant === 1 ? "Dokument ist" : "Dokumente sind"} als „nicht steuerrelevant“ geprüft – sie stehen nicht hier; im Dokument kannst du das im Kasten „Steuer“ ändern.</div>`;
    const pl = st.paperless || {};
    if (pl.fehler || pl.feld_hinweis) html += `<div class="hinweis"><ha-icon icon="mdi:alert-outline"></ha-icon><div>${pl.feld_hinweis ? `${esc(pl.feld_hinweis)} ` : ""}${pl.fehler ? `${esc(pl.fehler)} ${pl.fehler === 1 ? "Dokument konnte" : "Dokumente konnten"} in Paperless noch nicht markiert werden – der Assistent versucht es später noch einmal.` : ""}</div></div>`;
    return html;
  }

  /* Dokumente ohne Steuer-Prüfung (ausgewertet vor 1.66.0 oder ohne Angabe) – mit „Neu auswerten lassen“. */
  _steuerUngeprueftHtml(st, jahr) {
    const u = st.ungeprueft || {};
    const ids = jahr ? (u[String(jahr)] || []) : Object.values(u).flat();
    if (!ids.length) return "";
    return `<div class="hinweis"><ha-icon icon="mdi:help-circle-outline"></ha-icon><div>${ids.length === 1 ? "Ein Dokument" : `${ids.length} Dokumente`}${jahr ? ` aus ${esc(jahr)}` : ""} hat Claude noch nicht auf Steuer geprüft (ausgewertet vor 1.66 oder ohne Angabe). <button class="link" data-aktion="steuer-neu-auswerten" data-wert="${esc(ids.slice(0, 20).join(","))}">Neu auswerten lassen${ids.length > 20 ? " (die ersten 20)" : ""}</button></div></div>`;
  }

  _steuerOhneJahrHtml(liste) {
    if (!liste.length) return "";
    const zeilen = [];
    for (const e of liste) (e.posten || []).forEach((p, i) => zeilen.push(this._steuerZeileHtml(e, p, i)));
    return `<h4 class="st-gruppe" data-anker="st-gruppe:ohne-jahr"><ha-icon icon="mdi:calendar-question"></ha-icon>Ohne Steuerjahr – bitte bei „Ändern“ wählen</h4>${zeilen.join("")}`;
  }

  /* Eine Zeile je Posten: Titel, Betrag dieses Postens, woraus sich das Jahr ergibt, Aufteilung; aufgeklappt das
     Dokument wie im Reiter Zahlungen (Schlüssel „<Eintrag>:steuer:<Posten>“). Mails springen in den Reiter E-Mails. */
  _steuerZeileHtml(e, p, i) {
    const key = `${e.id}:${ST}:${i}`;
    const auf = this._aufAufgabe === key;
    const d = e.mail ? null : this._dokumente().find((x) => x.id === e.id);
    const chips = [];
    if (e.datum) chips.push(`<span class="chip"><ha-icon icon="mdi:calendar"></ha-icon>${esc(e.art_text || "Beleg")} vom ${esc(datum(e.datum))}</span>`);
    if (e.jahr_text) chips.push(`<span class="chip ${e.jahr_von === "hand" ? "akzent" : ""}" title="Woraus sich das Steuerjahr ergibt"><ha-icon icon="mdi:calendar-check-outline"></ha-icon>${["zahlung", "zehn_tage"].includes(e.jahr_von) ? "" : "Steuerjahr "}${esc(e.jahr_text)}</span>`);
    if (e.person) chips.push(`<span class="chip"><ha-icon icon="mdi:account-outline"></ha-icon>${esc(e.person)}</span>`);
    if (p.anteil) chips.push(`<span class="chip"><ha-icon icon="mdi:chart-pie"></ha-icon>${esc(p.anteil)} %</span>`);
    if ((e.posten || []).length > 1) chips.push(`<span class="chip" title="${esc(e.posten.map((x) => `${x.name}${typeof x.betrag === "number" ? ` ${euro(x.betrag)}` : ""}`).join(" · "))}">Teil ${i + 1} von ${e.posten.length}</span>`);
    if (e.jaehrlich) chips.push(`<span class="chip"><ha-icon icon="mdi:calendar-sync-outline"></ha-icon>jährlich</span>`);
    chips.push(`<span class="chip ${e.von === "aufgabe" ? "sollte" : ""}">${esc(e.von_text || "")}</span>`);
    if (e.mail) chips.push(`<button class="chip sprung" data-aktion="zeige-mail" data-dok="${esc(e.id)}"><ha-icon icon="mdi:email-outline"></ha-icon>E-Mail</button>`);
    const formHier = this._steuerForm?.id === e.id && this._steuerForm.ort === key;
    const knoepfe = formHier ? this._steuerFormHtml(e.id) : `<div class="knoepfe">
      <button class="knopf klein flach" data-aktion="steuer-form" data-dok="${esc(e.id)}" data-key="${esc(key)}"><ha-icon icon="mdi:pencil-outline"></ha-icon>Ändern</button>
      <button class="knopf klein flach" data-aktion="steuer-nein" data-dok="${esc(e.id)}"><ha-icon icon="mdi:close-circle-outline"></ha-icon>Nicht steuerrelevant</button>
      ${e.von === "hand" ? `<button class="knopf klein flach" data-aktion="steuer-auto" data-dok="${esc(e.id)}"><ha-icon icon="mdi:robot-outline"></ha-icon>Automatisch</button>` : ""}</div>`;
    const zeile = `<div class="z-zeile ${auf ? "auf" : ""}" data-anker="st:${esc(key)}">
      <span class="z-symbol"><ha-icon icon="${e.mail ? "mdi:email-outline" : "mdi:file-document-outline"}"></ha-icon></span>
      <div class="z-text">
        <div class="z-oben"><span class="z-name">${esc(e.titel || "Dokument")}</span><span class="z-wert">${typeof p.betrag === "number" ? esc(euro(p.betrag)) : `<span class="klein">ohne Betrag</span>`}</span></div>
        ${e.absender ? `<div class="d-unter">${esc(e.absender)}</div>` : ""}
        ${p.hinweis ? `<div class="z-stand">${esc(p.hinweis)}</div>` : ""}
        ${e.hinweis ? `<div class="r-notiz"><ha-icon icon="mdi:information-outline"></ha-icon>${esc(e.hinweis)}</div>` : ""}
        <div class="chips">${chips.join("")}</div>
        ${auf && !formHier ? "" : knoepfe}
      </div>
      ${d ? `<button class="mini pfeil-a" data-aktion="aufgabe-auf" data-key="${esc(key)}" data-dok="${esc(e.id)}" title="${auf ? "Zuklappen" : "Dokument aufklappen"}"><ha-icon icon="${auf ? "mdi:chevron-up" : "mdi:chevron-down"}"></ha-icon></button>` : ""}
    </div>`;
    if (!auf || !d) return zeile;
    return `<div class="auf-block" data-anker="block:${esc(key)}" data-anker-ersatz="st:${esc(key)}">${zeile}<div class="einbettung">${this._dokHtml(d, key)}</div></div>`;
  }

  /* Kasten „Steuer“ im Dokument (unter „Für“): Steuerjahr, Posten, woher – Ändern, Nicht steuerrelevant, Automatisch. */
  _steuerBoxHtml(d) {
    const e = d.steuer || null;
    const ort = `box:${d.id}`;
    const form = this._steuerForm?.id === d.id && this._steuerForm.ort === ort ? this._steuerFormHtml(d.id) : "";
    const kopf = (text) => `<div class="person-kopf"><ha-icon icon="mdi:calculator-variant-outline"></ha-icon><b>Steuer</b><span class="klein">${text}</span></div>`;
    const knopf = (aktion, icon, text) => `<button class="knopf klein flach" data-aktion="${aktion}" data-dok="${esc(d.id)}" data-key="${esc(ort)}"><ha-icon icon="${icon}"></ha-icon>${text}</button>`;
    const auto = e?.von === "hand" ? knopf("steuer-auto", "mdi:robot-outline", "Automatisch") : "";
    let inhalt;
    if (!e) {
      inhalt = kopf("noch nicht geprüft") + (form || `<div class="knoepfe">${knopf("steuer-form", "mdi:plus", "Als steuerrelevant eintragen")}${knopf("steuer-nein", "mdi:close-circle-outline", "Nicht steuerrelevant")}</div>`);
    } else if (!e.relevant) {
      inhalt = kopf(`nicht steuerrelevant · ${esc(e.von_text || "")}`)
        + (e.hinweis ? `<div class="r-notiz"><ha-icon icon="mdi:information-outline"></ha-icon>${esc(e.hinweis)}</div>` : "")
        + (form || `<div class="knoepfe">${knopf("steuer-form", "mdi:pencil-outline", "Doch steuerrelevant")}${auto}</div>`);
    } else {
      const posten = (e.posten || []).map((p) => `<div class="st-posten"><span>${esc(p.name)}${p.anteil ? ` (${esc(p.anteil)} %)` : ""}</span> <b>${typeof p.betrag === "number" ? esc(euro(p.betrag)) : "ohne Betrag"}</b>${p.hinweis ? ` <span class="klein">– ${esc(p.hinweis)}</span>` : ""}</div>`).join("");
      inhalt = kopf(`${e.jahr ? `Steuerjahr ${esc(e.jahr)}` : "Steuerjahr offen"}${e.jahr_text ? ` · ${esc(e.jahr_text)}` : ""} · ${esc(e.von_text || "")}`) + posten
        + (e.hinweis ? `<div class="r-notiz"><ha-icon icon="mdi:information-outline"></ha-icon>${esc(e.hinweis)}</div>` : "")
        + (form || `<div class="knoepfe">${knopf("steuer-form", "mdi:pencil-outline", "Ändern")}${knopf("steuer-nein", "mdi:close-circle-outline", "Nicht steuerrelevant")}${auto}${e.jahr ? `<button class="knopf klein flach" data-aktion="steuer-zeigen" data-wert="${esc(e.jahr)}"><ha-icon icon="mdi:calculator-variant-outline"></ha-icon>Im Reiter Steuer</button>` : ""}</div>`);
    }
    const hilfe = this._hilfe("steuer-box", "Steuer – so geht's", [
      `Claude prüft bei der Auswertung, ob das Dokument für die Einkommensteuererklärung zählt, ordnet es einem Bereich zu (z. B. Werbungskosten, Versicherungen &amp; Vorsorge, Krankheitskosten, Handwerker) und nennt den Betrag, der zählt. Alles Steuerrelevante steht gesammelt im Reiter <b>Steuer</b>; in Paperless trägt es den Tag „${esc(this._d?.steuer?.paperless?.tag || "Steuer")}“ und das Feld „${esc(this._d?.steuer?.paperless?.feld || "Steuerjahr")}“.`,
      `Das <b>Steuerjahr</b> ist bei Belegen das Jahr der Zahlung – hat der Abgleich die Abbuchung in den Kontoauszügen gefunden, ihr Tag. Bescheinigungen gelten für das Jahr, das sie nennen.`,
      `<b>Ändern</b> öffnet Steuerjahr, Art, Posten mit Bereich und Betrag (mehrere für eine Aufteilung, etwa 50:50) und einen Hinweis. Deine Angaben gelten vor denen von Claude und bleiben beim „Neu auswerten“; <b>Automatisch</b> holt Claudes Eintrag zurück. <b>Nicht steuerrelevant</b> nimmt das Dokument aus der Liste – Tag und Feld in Paperless nimmt der Assistent dann zurück, wenn er sie gesetzt hat.`,
    ]);
    return `<div class="person-box steuer-box" data-anker="steuer:${esc(d.id)}">${inhalt}${hilfe}</div>`;
  }

  /* Formular „Ändern“ (Zustand in _steuerForm: id, ort, jahr, auto_jahr, art, hinweis, jaehrlich, posten). Gelesen wird
     beim Speichern im Formular des Knopfs (_steuerFormLesen) – es steht immer nur an einem Ort. */
  _steuerFormHtml(id) {
    const f = this._steuerForm;
    const jetzt = new Date().getFullYear();
    const jahre = [];
    for (let j = jetzt + 1; j >= jetzt - 4; j--) jahre.push(j);
    if (f.jahr && !jahre.includes(Number(f.jahr))) jahre.push(Number(f.jahr));
    const bereiche = this._d?.steuer?.bereiche || [];
    return `<div class="rezept-form steuer-form" data-anker="st-form:${esc(id)}">
      <div class="rf-zeile">
        <label class="ab-feld">Steuerjahr<select class="feld" data-st-feld="jahr"><option value="" ${!f.jahr ? "selected" : ""}>automatisch${f.auto_jahr ? ` (${esc(f.auto_jahr)})` : ""}</option>${jahre.map((j) => `<option value="${j}" ${String(f.jahr) === String(j) ? "selected" : ""}>${j}</option>`).join("")}</select></label>
        <label class="ab-feld">Art<select class="feld" data-st-feld="art">${STEUER_ART.map(([k, n]) => `<option value="${k}" ${k === (f.art || "beleg") ? "selected" : ""}>${n}</option>`).join("")}</select></label>
      </div>
      ${f.posten.map((p, i) => `<div class="st-posten-block" data-st-posten="${i}">
        <div class="st-p-zeile">
          <label class="ab-feld">Bereich${f.posten.length > 1 ? ` ${i + 1}` : ""}<select class="feld" data-st-p="bereich">${bereiche.map((b) => `<option value="${esc(b.bereich)}" ${b.bereich === p.bereich ? "selected" : ""}>${esc(b.name)}</option>`).join("")}</select></label>
          <label class="ab-feld">Betrag in €<input class="feld" data-st-p="betrag" inputmode="decimal" value="${esc(p.betrag ?? "")}" placeholder="z. B. 53,00" autocomplete="off"></label>
          ${f.posten.length > 1 ? `<button class="mini" data-aktion="steuer-posten-weg" data-wert="${i}" title="Diesen Posten entfernen"><ha-icon icon="mdi:close"></ha-icon></button>` : "<span></span>"}
        </div>
        <label class="ab-feld">Hinweis${f.posten.length > 1 ? ` zu ${i + 1}` : ""}<input class="feld" data-st-p="hinweis" value="${esc(p.hinweis || "")}" placeholder="z. B. 50 % beruflicher Anteil" autocomplete="off"></label>
      </div>`).join("")}
      ${f.posten.length < STEUER_MAX_POSTEN ? `<button class="link" data-aktion="steuer-posten-dazu"><ha-icon icon="mdi:plus"></ha-icon>Weiterer Posten (Aufteilung, z. B. 50:50)</button>` : ""}
      <label class="ab-feld">Hinweis zum Beleg<input class="feld" data-st-feld="hinweis" value="${esc(f.hinweis || "")}" autocomplete="off"></label>
      <label class="schalter"><input type="checkbox" data-st-feld="jaehrlich" ${f.jaehrlich ? "checked" : ""}><span>Kommt jedes Jahr (Bescheinigung) – fehlt sie im nächsten Jahr, steht das im Reiter Steuer</span></label>
      <div class="knoepfe"><button class="knopf klein" data-aktion="steuer-speichern" data-dok="${esc(id)}"><ha-icon icon="mdi:content-save-outline"></ha-icon>Speichern</button><button class="knopf klein flach" data-aktion="steuer-abbrechen">Abbrechen</button></div>
    </div>`;
  }

  _steuerFormLesen(wurzel) {
    const f = this._steuerForm;
    if (!f || !wurzel) return;
    const feld = (n) => wurzel.querySelector(`[data-st-feld="${n}"]`);
    if (feld("jahr")) f.jahr = feld("jahr").value;
    if (feld("art")) f.art = feld("art").value;
    if (feld("hinweis")) f.hinweis = feld("hinweis").value;
    if (feld("jaehrlich")) f.jaehrlich = feld("jaehrlich").checked;
    const posten = [...wurzel.querySelectorAll("[data-st-posten]")].map((b) => ({
      bereich: b.querySelector('[data-st-p="bereich"]')?.value || "sonstiges",
      betrag: b.querySelector('[data-st-p="betrag"]')?.value ?? "",
      hinweis: b.querySelector('[data-st-p="hinweis"]')?.value ?? "",
      anteil: f.posten[Number(b.dataset.stPosten)]?.anteil,
    }));
    if (posten.length) f.posten = posten;
  }

  _steuerFormOeffnen(id, ort) {
    const e = this._steuerEintrag(id);
    const relevant = !!e?.relevant;
    const zahl = (x) => (typeof x === "number" ? x.toFixed(2).replace(".", ",") : "");
    this._steuerForm = {
      id, ort,
      jahr: e?.jahr_von === "hand" && e.jahr ? String(e.jahr) : "",
      auto_jahr: e?.jahr_von !== "hand" ? e?.jahr || null : null,
      art: e?.art || "beleg",
      hinweis: relevant ? e.hinweis || "" : "",
      jaehrlich: !!e?.jaehrlich,
      posten: relevant && e.posten?.length ? e.posten.map((p) => ({ bereich: p.bereich, betrag: zahl(p.betrag), hinweis: p.hinweis || "", anteil: p.anteil }))
        : [{ bereich: "sonstiges", betrag: "", hinweis: "" }],
    };
  }

  /* „Als Text kopieren“: die Liste des Jahres mit Summen je Bereich – zum Einfügen in eine Notiz oder Mail. */
  _steuerText(jahr) {
    const st = this._d?.steuer || {};
    const j = (st.jahre || []).find((x) => x.jahr === jahr);
    if (!j) return "";
    const eintraege = (st.eintraege || []).filter((e) => e.jahr === jahr);
    const zeilen = [`Steuerliste ${jahr} (peBs Assistent, Stand ${new Date().toLocaleDateString("de-DE")})`, ""];
    for (const b of j.bereiche) {
      zeilen.push(`${b.name}${b.wo ? ` (${b.wo})` : ""}: ${b.summe || !b.ohne_betrag ? euro(b.summe) : "ohne Betrag"}`);
      for (const e of eintraege) for (const p of e.posten || []) {
        if (p.bereich !== b.bereich) continue;
        const teile = [e.datum ? datum(e.datum) : "", e.absender, e.titel].filter(Boolean).join(" – ");
        zeilen.push(`- ${teile}: ${typeof p.betrag === "number" ? euro(p.betrag) : "ohne Betrag"}${p.hinweis ? ` (${p.hinweis})` : ""}${e.bezahlt ? ` · bezahlt am ${datum(e.bezahlt)}` : ""}`);
      }
      zeilen.push("");
    }
    if (j.fehlend?.length) zeilen.push(`Noch nicht da: ${j.fehlend.map((f) => `${f.titel}${f.absender ? ` – ${f.absender}` : ""}`).join("; ")}`);
    return zeilen.join("\n").trim();
  }

  /* „CSV“: eine Zeile je Posten, Semikolon und Komma wie in Excel und LibreOffice auf Deutsch. */
  _steuerCsv(jahr) {
    const st = this._d?.steuer || {};
    const feld = (x) => { const t = String(x ?? ""); return /[";\n]/.test(t) ? `"${t.replace(/"/g, '""')}"` : t; };
    const zeilen = [["Steuerjahr", "Bereich", "Wo in der Erklärung", "Betrag", "Titel", "Absender", "Datum", "Bezahlt am", "Person", "Art", "Hinweis", "Paperless"].join(";")];
    const wo = Object.fromEntries((st.bereiche || []).map((b) => [b.bereich, b.wo]));
    for (const e of (st.eintraege || []).filter((x) => x.jahr === jahr)) {
      for (const p of e.posten || []) {
        zeilen.push([jahr, p.name, wo[p.bereich] || "", typeof p.betrag === "number" ? p.betrag.toFixed(2).replace(".", ",") : "", e.titel, e.absender, e.datum ? datum(e.datum) : "", e.bezahlt ? datum(e.bezahlt) : "", e.person, e.art_text, [p.hinweis, e.hinweis].filter(Boolean).join(" – "), e.paperless_id ? `#${e.paperless_id}` : ""].map(feld).join(";"));
      }
    }
    return zeilen.join("\r\n");
  }

  _rezepteHtml() {
    const alle = this._rezepte();
    const offen = alle.filter((r) => r.status !== "eingeloest");
    const fertig = alle.filter((r) => r.status === "eingeloest");
    const e = this._d.einstellungen || {};
    let html = `<div class="knoepfe"><button class="knopf klein" data-aktion="rezept-neu"><ha-icon icon="mdi:plus"></ha-icon>Rezept eintragen</button></div>`;
    if (this._rezeptForm?.id === "neu") html += this._rezeptFormHtml(null);
    html += offen.length ? `<div class="r-liste">${offen.map((r) => this._rezeptHtml(r)).join("")}</div>`
      : `<div class="leer klein"><ha-icon icon="mdi:pill"></ha-icon><div>Keine offenen Rezepte.</div></div>`;
    if (fertig.length) {
      html += this._bereichKnopf({ aktion: "rezepte-fertig-auf", anker: "aufklapp:rezepte", auf: this._rezepteFertigAuf, icon: "mdi:check-circle-outline", text: `Eingelöst (${fertig.length})`, grau: true });
      if (this._rezepteFertigAuf) html += `<div class="r-liste">${fertig.map((r) => this._rezeptHtml(r)).join("")}</div>${this._fussKnopf({ aktion: "rezepte-fertig-auf", text: "„Eingelöst“ zuklappen", grau: true })}`;
    }
    if (!e.rezepte_teilen) html += `<div class="hinweis"><ha-icon icon="mdi:share-off-outline"></ha-icon><div>E-Rezepte aus dem Teilen-Menü der Home-Assistant-App werden nicht übernommen – einschalten unter <button class="link" data-aktion="tab" data-wert="einstellungen">Einstellungen › E-Rezepte</button>.</div></div>`;
    return html + this._geteiltHtml();
  }

  _rezeptHtml(r) {
    const fertig = r.status === "eingeloest";
    const bearbeiten = this._rezeptForm?.id === r.id;
    const chips = [this._rezeptFristChip(r)];
    if (r.privat_bis) chips.push(`<span class="chip sollte lang">meist noch bis ${esc(datum(r.privat_bis))} als Privatrezept (selbst bezahlen)</span>`);
    if (r.fuer) chips.push(`<span class="chip"><ha-icon icon="mdi:account-outline"></ha-icon>${esc(r.fuer)}</span>`);
    if (r.art && r.art !== "kasse") chips.push(`<span class="chip">${esc(r.art_text || r.art)}</span>`);
    if (r.ausgestellt) chips.push(`<span class="chip">ausgestellt ${esc(datum(r.ausgestellt))}</span>`);
    if (r.praxis) chips.push(`<span class="chip"><ha-icon icon="mdi:stethoscope"></ha-icon>${esc(r.praxis)}</span>`);
    chips.push(this._rezeptHerkunft(r));
    if (r.aufgabe_offen && !fertig) chips.push(`<span class="chip">als Aufgabe unter „Zu tun“</span>`);
    else if (r.aufgabe_zu && !fertig) chips.push(`<span class="chip">Aufgabe „${esc(r.aufgabe_zu)}“ – nicht unter „Zu tun“</span>`);
    const knoepfe = this._rezeptEntfernen === r.id
      ? `<span class="klein">Aus der Rezeptliste nehmen?</span><button class="knopf klein rot-voll" data-aktion="rezept-entfernen-ja" data-rezept="${esc(r.id)}">Ja, entfernen</button><button class="knopf klein flach" data-aktion="rezept-entfernen-nein">Nein</button>`
      : `${fertig ? `<button class="knopf klein flach" data-aktion="rezept-offen" data-rezept="${esc(r.id)}"><ha-icon icon="mdi:undo-variant"></ha-icon>Wieder offen</button>`
        : `<button class="knopf klein" data-aktion="rezept-eingeloest" data-rezept="${esc(r.id)}"><ha-icon icon="mdi:check"></ha-icon>Eingelöst</button>`}
        <button class="knopf klein flach" data-aktion="rezept-bearbeiten" data-rezept="${esc(r.id)}"><ha-icon icon="mdi:pencil-outline"></ha-icon>${r.medikament ? "Ändern" : "Ergänzen"}</button>
        <button class="knopf klein flach rot" data-aktion="rezept-entfernen" data-rezept="${esc(r.id)}">Entfernen</button>`;
    return `<div class="rezept ${esc(r.stand)} ${bearbeiten ? "auf" : ""}" data-anker="rezept:${esc(r.id)}" data-id="${esc(r.id)}">
      <ha-icon icon="${REZEPT_ICON[r.stand] || "mdi:pill"}"></ha-icon>
      <div class="r-text">
        <div class="r-titel">${esc(r.titel)}${r.menge ? ` <small>${esc(r.menge)}</small>` : ""}</div>
        ${r.dosierung ? `<div class="r-notiz">Dosierung: ${esc(r.dosierung)}</div>` : ""}
        ${r.notiz ? `<div class="r-notiz"><ha-icon icon="mdi:note-text-outline"></ha-icon>${esc(r.notiz)}</div>` : ""}
        ${r.rezept_id && r.medikament ? `<div class="r-notiz">Rezept-ID ${esc(r.rezept_id)}</div>` : ""}
        ${this._rezeptBestandHtml(r)}
        <div class="chips">${chips.join("")}</div>
        ${bearbeiten ? this._rezeptFormHtml(r) : `<div class="knoepfe">${knoepfe}</div>`}
      </div>
    </div>`;
  }

  /* peBs Medikamente (ab 1.40.0): Was das Einlösen im Bestand gebucht hat – oder dass es dort zuzuordnen ist. */
  _rezeptBestandHtml(r) {
    const b = r.bestand;
    if (!b?.text) return "";
    const klasse = b.fehler ? "rot" : b.gebucht ? "gruen" : "orange";
    const seite = this._hass?.panels?.["pebs-medikamente"] ? (b.gebucht ? "bestand" : "heute") : "";
    const link = seite ? ` <button class="link" data-aktion="medikamente-oeffnen" data-wert="${seite}"><ha-icon icon="mdi:open-in-app"></ha-icon>Öffnen</button>` : "";
    return `<div class="r-notiz ${klasse}"><ha-icon icon="mdi:package-variant-closed-check"></ha-icon><span>${esc(b.text)}${link}</span></div>`;
  }

  /* „Zu tun“ › Rezepte einlösen: Kreis = eingelöst, Link in die Rezeptliste. */
  _rezeptZuTunHtml(r) {
    return `<div class="aufgabe" data-anker="rezept-zt:${esc(r.id)}">
      <button class="haken" data-aktion="rezept-eingeloest" data-rezept="${esc(r.id)}" title="eingelöst"><ha-icon icon="mdi:checkbox-blank-circle-outline"></ha-icon></button>
      <div class="a-text">
        <div>Rezept einlösen: ${esc(r.titel)}${r.menge ? ` <small>${esc(r.menge)}</small>` : ""}</div>
        <div class="chips">${this._rezeptFristChip(r)}${r.privat_bis ? `<span class="chip sollte lang">meist noch bis ${esc(datum(r.privat_bis))} als Privatrezept</span>` : ""}${r.fuer ? `<span class="chip"><ha-icon icon="mdi:account-outline"></ha-icon>${esc(r.fuer)}</span>` : ""}${this._rezeptHerkunft(r)}
          <button class="link" data-aktion="rezept-zeigen" data-rezept="${esc(r.id)}"><ha-icon icon="mdi:pill"></ha-icon>In der Rezeptliste</button></div>
      </div>
    </div>`;
  }

  /* Rezept eintragen (r = null) oder ändern. „Einlösbar bis“ leer = aus Ausstellung und Art berechnen. */
  _rezeptFormHtml(r) {
    const w = this._rezeptForm?.werte || {};
    const id = r ? r.id : "neu";
    const start = { medikament: r?.medikament || "", menge: r?.menge || "", dosierung: r?.dosierung || "", praxis: r?.praxis || "",
      fuer: r?.fuer || "", art: r?.art || "kasse", ausgestellt: r?.ausgestellt || "", einloesbar_bis: r && !r.bis_berechnet ? r.einloesbar_bis || "" : "", notiz: r?.notiz || "" };
    const wert = (k) => esc(w[k] ?? start[k]);
    const haushalt = this._d?.einstellungen?.haushalt || [];
    const art = w.art ?? start.art;
    const berechnet = r?.bis_berechnet && r.einloesbar_bis ? ` Berechnet: ${esc(datum(r.einloesbar_bis))}.` : "";
    return `<div class="rezept-form" data-anker="rezept-form:${esc(id)}">
      <label class="ab-feld">Medikament<input class="feld" data-rezept-feld="medikament" value="${wert("medikament")}" placeholder="z. B. Ibuprofen 600 mg Filmtabletten" autocomplete="off"></label>
      <div class="rf-zeile">
        <label class="ab-feld">Menge<input class="feld" data-rezept-feld="menge" value="${wert("menge")}" placeholder="z. B. N2, 50 Stück" autocomplete="off"></label>
        <label class="ab-feld">Für<input class="feld" data-rezept-feld="fuer" value="${wert("fuer")}" list="rezept-haushalt-${esc(id)}" autocomplete="off"></label>
      </div>
      <datalist id="rezept-haushalt-${esc(id)}">${haushalt.map((n) => `<option value="${esc(n)}"></option>`).join("")}</datalist>
      <div class="rf-zeile">
        <label class="ab-feld">Dosierung<input class="feld" data-rezept-feld="dosierung" value="${wert("dosierung")}" placeholder="z. B. 1-0-1" autocomplete="off"></label>
        <label class="ab-feld">Praxis<input class="feld" data-rezept-feld="praxis" value="${wert("praxis")}" autocomplete="off"></label>
      </div>
      <div class="rf-zeile">
        <label class="ab-feld">Art<select class="feld" data-rezept-feld="art">${REZEPT_ART.map(([k, n]) => `<option value="${k}" ${k === art ? "selected" : ""}>${n}</option>`).join("")}</select></label>
        <label class="ab-feld">Ausgestellt am<input class="feld" type="date" data-rezept-feld="ausgestellt" value="${wert("ausgestellt")}"></label>
        <label class="ab-feld">Einlösbar bis<input class="feld" type="date" data-rezept-feld="einloesbar_bis" value="${wert("einloesbar_bis")}"></label>
      </div>
      <div class="klein rf-hinweis">„Einlösbar bis“ leer lassen, dann rechnet der Assistent: Kassenrezept 28 Tage nach der Ausstellung, Privatrezept 3 Monate.${berechnet}</div>
      <label class="ab-feld">Notiz<textarea class="feld" data-rezept-feld="notiz" rows="2">${wert("notiz")}</textarea></label>
      <div class="knoepfe"><button class="knopf klein" data-aktion="rezept-speichern" data-rezept="${esc(id)}"><ha-icon icon="mdi:content-save-outline"></ha-icon>Speichern</button><button class="knopf klein flach" data-aktion="rezept-abbrechen">Abbrechen</button></div>
    </div>`;
  }

  /* Was die Home-Assistant-App zuletzt an Home Assistant geteilt hat (nur, was mit E-Rezepten zu tun hat) –
     zum Nachsehen, ob der Name des Medikaments mitkommt. Zugangscodes sind schon entfernt. */
  _geteiltHtml() {
    const g = this._d?.rezepte_geteilt || [];
    if (!g.length) return "";
    const offen = this._hilfeOffen?.has("rezepte-geteilt");
    return `<details class="anw" data-hilfe="rezepte-geteilt" data-anker="rezepte:geteilt"${offen ? " open" : ""}><summary>Zuletzt geteilt (${g.length}) – was die App schickt</summary>
      ${g.map((x) => {
        const was = [x.neu ? `${x.neu} ${x.neu === 1 ? "Rezept" : "Rezepte"} neu` : "", x.ergaenzt ? `${x.ergaenzt} ergänzt` : ""].filter(Boolean).join(", ") || "kein Rezept erkannt";
        return `<div class="geteilt"><div class="klein">${esc(zeit(x.zeit))}${x.app ? ` · ${esc(x.app)}` : ""} · ${esc(was)}</div><div class="anw-text">${esc(x.text || "(kein Text – die App hat nur ein Bild oder eine Datei geteilt)")}</div></div>`;
      }).join("")}</details>`;
  }

  _rezepteEinstellungHtml() {
    const e = this._d.einstellungen || {};
    return `<h4 data-anker="e:rezepte"><ha-icon icon="mdi:pill"></ha-icon> E-Rezepte</h4>
      <label class="schalter"><input type="checkbox" name="rezepte_teilen" ${e.rezepte_teilen ? "checked" : ""}><span>E-Rezepte übernehmen, die ich in der Home-Assistant-App über „Teilen“ an Home Assistant schicke</span></label>
      <div class="klein">Übernommen wird nur, was aus der E-Rezept-App kommt oder eine Rezept-ID bzw. einen Rezept-Link trägt – alles andere, was du an Home Assistant teilst, bleibt unberührt. Den Zugangscode entfernt der Assistent vorher; gespeichert wird er nicht. Die Rezeptliste steht im Reiter „Rezepte“; Screenshots und Rezeptausdrucke erkennt Claude bei der Auswertung ohnehin.</div>`;
  }

  // ------------------------------------------------------------------ E-Mails

  _pf() { return this._mailListe?.postfach || this._d?.postfach || {}; }

  _mailFinden(id) {
    return (this._mailListe?.mails || []).find((m) => m.id === id) || (this._d?.mails || []).find((m) => m.id === id) || null;
  }

  async _mailsLaden(zeigen = null) {
    if (!this._hass) return;
    try {
      this._mailListe = await this._hass.callWS({ type: `${DOMAIN}/mails`, filter: this._mailFilter, suche: this._mailSuche.trim(), anzahl: this._mailAnzahl, ...(zeigen ? { mail: zeigen } : {}), ...(this._mSammel ? { auswahl: true } : {}) });
      this._mailFehler = null;
      this._mMarkPruefen();
    } catch (err) {
      this._mailFehler = err?.message || String(err);
    }
  }

  /* Sprung zu einer Mail (aus Zu tun, einem Dokument oder einer Antwort): Reiter E-Mails, aufgeklappt. */
  async _mailZeigen(id) {
    this._tab = "mails";
    this._mailFilter = "alle";
    this._mailSuche = "";
    this._mSammel = null;
    this._mailAuf = id;
    this._aufAufgabe = null;
    await this._mailsLaden(id);
    this._mailGesehen(id);
    this._antwortenGelesen(id);
    this._zielSetzen(`[data-anker="mail:${CSS.escape(id)}"]`, "anfang", 4000);
    this._render();
  }

  _mailGesehen(id) {
    const m = this._mailFinden(id);
    if (m && !m.gesehen) {
      m.gesehen = new Date().toISOString();
      this._dienst("mail", { id, aktion: "gesehen" }, false);
    }
  }

  _mailSatz() {
    const pf = this._pf();
    const plan = (this._d?.einstellungen?.plan || []).join(" und ");
    const geplant = `beim nächsten geplanten Lauf${plan ? ` (${plan} Uhr)` : ""}`;
    if (!this._d?.sofort?.aktiv) return `Claude wertet sie ${geplant} aus.`;
    return {
      sofort: "Claude wertet sie in etwa 10 Minuten aus (nachts beim Lauf am Morgen).",
      1: "Claude wertet sie spätestens in einer Stunde aus (nachts beim Lauf am Morgen).",
      3: "Claude wertet sie spätestens in drei Stunden aus (nachts beim Lauf am Morgen).",
      lauf: `Claude wertet sie ${geplant} aus.`,
    }[pf.claude || "3"] || `Claude wertet sie ${geplant} aus.`;
  }

  /* Meldung nach „Von Claude prüfen lassen“. */
  _pruefSatz(r) {
    const n = r?.anzahl || 0;
    if (!n) return r?.hinweis || "Alle Mails sind schon geprüft.";
    const wer = n === 1 ? "Eine Mail geht" : `${n} Mails gehen`;
    if (r.sofort === "geplant") return `${wer} an Claude – die Prüfung startet gleich${r.laeufe > 1 ? ` (${r.laeufe} Läufe nacheinander, je bis zu 40 Mails)` : ""}.`;
    return `${wer} an Claude – ohne Sofort-Start beim nächsten geplanten Lauf${r.naechster_lauf ? ` (${zeit(r.naechster_lauf)})` : ""}.`;
  }

  _mailsHtml() {
    const pf = this._pf();
    if (!pf.an) return `<div class="leer"><ha-icon icon="mdi:email-off-outline"></ha-icon><div>Noch kein Postfach eingerichtet.</div><div class="klein">Unter <button class="link" data-aktion="tab" data-wert="einstellungen">Einstellungen › E-Mail-Postfach</button> die IMAP-Integration wählen – dann stehen hier alle eingehenden Mails, von Claude ausgewertet.</div></div>`;
    const l = this._mailListe;
    const zahlen = l?.zahlen || {};
    const ungeprueft = pf.mails_ungeprueft || 0;
    // „Von Claude prüfen lassen“: Mails ohne Spam-Prüfung (noch nicht ausgewertet oder vor der Spam-Prüfung ausgewertet)
    const pruefKnopf = ungeprueft ? `<button class="knopf klein" data-aktion="mails-pruefen-lassen" data-pebs-ak data-pebs-ak-text="Wird angefordert …|Angefordert|Nicht angefordert" title="Spam, Phishing und Abmelde-Links prüfen – sofort"><ha-icon icon="mdi:robot-outline"></ha-icon>Von Claude prüfen lassen (${ungeprueft})</button>` : "";
    let html = `<div class="m-stand" data-anker="m-stand"><span>${esc(pf.konto || "Postfach")}${pf.zeit ? ` · abgerufen ${esc(zeit(pf.zeit))}` : ""}${pf.mails_wartend ? ` · ${pf.mails_wartend} ${pf.mails_wartend === 1 ? "wartet" : "warten"} auf Claude` : ""}</span>
      <span class="m-knoepfe">${pruefKnopf}<button class="knopf klein flach" data-aktion="mails-abrufen" data-pebs-ak data-pebs-ak-text="Wird abgerufen …|Abgerufen|Nicht abgerufen"><ha-icon icon="mdi:refresh"></ha-icon>Mails holen</button></span></div>`;
    if (pf.fehler) html += `<div class="hinweis-box fehler"><ha-icon icon="mdi:alert-outline"></ha-icon><div>${esc(pf.fehler)}<div class="klein">${esc(zeit(pf.fehler_zeit))}</div></div></div>`;
    if (this._mailFehler) html += `<div class="meldung fehler">${esc(this._mailFehler)}</div>`;
    html += `<div class="suchzeile" data-anker="m-suche"><ha-icon icon="mdi:magnify"></ha-icon><input name="mail-suche" data-pebs-x="aus" data-feld-bleibt="mail-suche" placeholder="Suchen (Absender, Betreff, Inhalt, Label)" value="${esc(this._mailSuche)}" autocomplete="off"><button class="x" data-aktion="mail-suche-leer" ${this._mailSuche ? "" : "hidden"}><ha-icon icon="mdi:close"></ha-icon></button></div>`;
    const sichtbar = MAIL_FILTER.filter(([k]) => ["alle", "ungesehen", "zu_tun", "wichtig"].includes(k) || zahlen[k] || this._mailFilter === k);
    html += `<div class="pchips" data-anker="m-filter">${sichtbar.map(([k, n]) => `<button class="pchip ${this._mailFilter === k ? "an" : ""} ${k === "spam" ? "rot-chip" : ""} ${k === "abmelden" ? "akzent-chip" : ""}" data-aktion="mail-filter" data-wert="${k}">${n}${zahlen[k] != null ? ` <span class="pz">${zahlen[k]}</span>` : ""}</button>`).join("")}</div>`;
    if (!l) return html + `<div class="leer klein">Lade …</div>`;
    if (!l.mails.length) return html + `<div class="leer klein">${this._mailSuche || this._mailFilter !== "alle" ? "Keine Mails für diese Auswahl." : "Noch keine Mails – das Postfach wird alle 10 Minuten angesehen."}</div>`;
    if (this._mailFilter === "abmelden") html += `<div class="klein filter-satz">Alle Mails mit Abmelde-Weg. Aufklappen zeigt den Abmelde-Knopf – anklickbar erst, wenn Absender und Link geprüft sind und Claude keinen Spam sieht.</div>`;
    if (this._mailFilter === "abstellbar") html += `<div class="klein filter-satz">Mails, die ein Konto, eine App oder eines deiner Geräte (z. B. die NAS) verschickt. Aufklappen zeigt, wo du sie abschaltest – mit Link dorthin.</div>`;
    if (this._mailFilter === "erledigt") html += `<div class="klein filter-satz">Als erledigt markierte Mails – „Wieder öffnen“ holt eine zurück in die Liste.</div>`;
    if (this._mailFilter === "spam") {
      const spam = l.mails.filter((m) => m.spam || m.phishing);
      if (spam.length) html += `<div class="knoepfe rechts"><button class="knopf klein rot-voll" data-aktion="mail-frage" data-wert="spam_alle" data-mail="*"><ha-icon icon="mdi:alert-octagon-outline"></ha-icon>${spam.length === 1 ? "In den Spam-Ordner" : `Alle ${spam.length} in den Spam-Ordner`}</button></div>`;
      if (this._mailFrage?.art === "spam_alle") html += this._mailFrageHtml({ id: "*", alle: spam });
    }
    html += this._mSammelHtml(l);
    const oben = [];
    if (!this._mSammel && l.mails.length > 1 && !this._mMarkListe().length) oben.push(`<button class="knopf klein flach" data-aktion="mmark-alle"><ha-icon icon="mdi:checkbox-multiple-marked-outline"></ha-icon>Alle markieren</button>`);
    if (zahlen.ungesehen && !["ausgeblendet", "erledigt"].includes(this._mailFilter)) oben.push(`<button class="knopf klein flach" data-aktion="mails-gesehen"><ha-icon icon="mdi:email-open-multiple-outline"></ha-icon>Alle als gesehen markieren</button>`);
    if (oben.length) html += `<div class="knoepfe rechts">${oben.join("")}</div>`;
    html += `<div class="liste">${l.mails.map((m) => this._mailHtml(m)).join("")}</div>`;
    if (l.gesamt > l.mails.length) html += `<div class="knoepfe"><button class="knopf klein flach" data-aktion="mail-mehr"><ha-icon icon="mdi:chevron-down"></ha-icon>Weitere laden (${l.gesamt - l.mails.length} älter)</button></div>`;
    return html + this._mMarkHtml();
  }

  // ------------------------------------------------------------------ Mehrere Mails ankreuzen (ab 1.80.0)
  // Kästchen vor jeder Mail der Liste; sobald eins angekreuzt ist, steht unten im Bild eine Leiste mit den Aktionen
  // (klebt am unteren Rand, damit beim Ankreuzen nichts verrutscht). Ausgeführt wird über den Dienst mail mit ids. Es
  // zählt nur, was in der Liste zu sehen ist: Was nach dem Laden nicht mehr dabei ist, verliert sein Kreuz. Solange
  // „Alle in dieser Auswahl bearbeiten“ offen ist, gibt es keine Kästchen (sonst zwei Auswahlen nebeneinander).

  _mMarkPruefen() {
    const da = new Set((this._mailListe?.mails || []).map((m) => m.id));
    const s = this._mMark;
    const vorher = s.ids.size;
    for (const id of [...s.ids]) if (!da.has(id)) s.ids.delete(id);
    if (s.ids.size !== vorher) s.frage = null; // die Rückfrage galt für eine andere Zahl
    if (!s.ids.size) s.auf = "";
  }

  _mMarkLeeren() {
    this._mMark = { ids: new Set(), auf: "", frage: null, abhaken: true, erledigt: false };
    delete this._mailWahl["*mark"];
  }

  /* Die angekreuzten Mails, in der Reihenfolge der Liste. */
  _mMarkListe() { return this._mSammel ? [] : (this._mailListe?.mails || []).filter((m) => this._mMark.ids.has(m.id)); }

  /* Angekreuzte mit einem Label-Vorschlag von Claude, der noch nicht abgelegt ist: Label → Kennungen. */
  _mMarkVorschlaege(liste) {
    const je = new Map();
    for (const m of liste) if (m.ablage?.label && !m.ablage.erledigt) je.set(m.ablage.label, [...(je.get(m.ablage.label) || []), m.id]);
    return je;
  }

  _mMarkHtml() {
    const liste = this._mMarkListe();
    if (!liste.length) return "";
    const s = this._mMark;
    const pf = this._pf();
    const n = liste.length;
    const mails = `${n} ${n === 1 ? "Mail" : "Mails"}`;
    const alle = Math.min(this._mailListe.mails.length, MARK_MAX);
    const offen = liste.reduce((x, m) => x + this._mOffen(m).length, 0);
    const knopf = (aktion, wert, icon, text, klasse = "flach") => `<button class="knopf klein ${klasse}" data-aktion="${aktion}" data-wert="${wert}"><ha-icon icon="${icon}"></ha-icon>${text}</button>`;
    let html = `<div class="mm-leiste" data-rollen="mm-leiste" role="group" aria-label="Markierte Mails"><div class="mm-kopf"><b>${n} markiert</b>${n < alle ? `<button class="link" data-aktion="mmark-alle">Alle ${alle} markieren</button>` : ""}<button class="link mm-weg" data-aktion="mmark-leer"><ha-icon icon="mdi:close"></ha-icon>Aufheben</button></div>`;
    if (s.frage) html += this._mMarkFrageHtml(liste, mails, offen);
    else {
      const knoepfe = [
        liste.every((m) => m.erledigt) ? knopf("mmark-los", "wieder_oeffnen", "mdi:backup-restore", "Wieder öffnen") : knopf("mmark-los", "erledigt", "mdi:check", "Erledigt", "gruen-knopf"),
        pf.gmail ? knopf("mmark-auf", "ablegen", "mdi:tag-arrow-right-outline", "Ablegen …", s.auf === "ablegen" ? "" : "flach") : "",
        liste.some((m) => !m.gesehen) ? knopf("mmark-los", "gesehen", "mdi:email-open-outline", "Gesehen") : knopf("mmark-los", "ungesehen", "mdi:email-mark-as-unread", "Ungesehen"),
        knopf("mmark-los", "loeschen", "mdi:trash-can-outline", "Löschen", "flach rot"),
        knopf("mmark-auf", "mehr", "mdi:dots-horizontal", "Mehr …", s.auf === "mehr" ? "" : "flach"),
      ];
      if (s.auf === "ablegen" && pf.gmail) html += this._mMarkAblegenHtml(liste, offen);
      if (s.auf === "mehr") {
        html += `<div class="knoepfe mm-mehr">${knopf("mmark-los", "spam", "mdi:alert-octagon-outline", "In den Spam", "flach rot")}${knopf("mmark-los", "uebernehmen", "mdi:file-move-outline", "Als Dokument …")}${liste.every((m) => m.ausgeblendet) ? knopf("mmark-los", "einblenden", "mdi:eye-outline", "Einblenden") : knopf("mmark-los", "ausblenden", "mdi:eye-off-outline", "Ausblenden")}${knopf("mmark-los", "neu_auswerten", "mdi:robot-outline", "Neu auswerten")}${knopf("mmark-los", "entfernen", "mdi:playlist-remove", "Aus der Liste nehmen", "flach rot")}</div>`;
      }
      html += `<div class="knoepfe">${knoepfe.join("")}</div>`;
    }
    return html + `</div>`;
  }

  _mOffen(m) { return (m.aufgaben || []).filter((x) => !x.erledigt && !x.geloescht); }

  /* „Ablegen …“ in der Leiste: ein Label für alle oder je Mail Claudes Vorschlag. */
  _mMarkAblegenHtml(liste, offen) {
    const w = this._mailWahlVon({ id: "*mark" });
    const je = this._mMarkVorschlaege(liste);
    const mit = [...je.values()].reduce((x, ids) => x + ids.length, 0);
    let html = `<div class="mm-form"><div class="ms-teil"><ha-icon icon="mdi:tag-outline"></ha-icon>In Gmail ablegen</div>`;
    if (mit) {
      html += `<div class="knoepfe"><button class="knopf klein" data-aktion="mmark-los" data-wert="vorschlag"><ha-icon icon="mdi:robot-outline"></ha-icon>Wie Claude vorschlägt${mit < liste.length ? ` (${mit} von ${liste.length})` : ""}</button></div>`;
      html += `<div class="klein">${[...je].map(([label, ids]) => `${ids.length} × ${esc(label)}`).join(" · ")}${mit < liste.length ? " – die übrigen haben keinen offenen Vorschlag und bleiben, wie sie sind" : ""}</div>`;
    }
    html += `<div class="ablage-zeile"><input class="feld" name="m-label" data-mail="*mark" data-label-feld="*mark" value="${esc(w.label)}" placeholder="${mit ? "Oder ein Label für alle" : "Label suchen oder neu"}" autocomplete="off" spellcheck="false"><button class="knopf klein" data-aktion="mmark-los" data-wert="ablegen"><ha-icon icon="mdi:tag-arrow-right-outline"></ha-icon>Ablegen</button></div>`;
    html += `<div class="ordner-info" data-label-info="*mark">${this._labelInfo(w.label, "*mark")}</div>`;
    html += `<label class="schalter"><input type="checkbox" name="m-archiv" data-mail="*mark" ${w.archivieren ? "checked" : ""}><span>dabei aus dem Posteingang nehmen (archivieren)</span></label>`;
    html += `<label class="schalter"><input type="checkbox" name="mmark-erledigt" ${this._mMark.erledigt ? "checked" : ""}><span>und als erledigt markieren${offen ? ` – ${offen === 1 ? "die offene Aufgabe bleibt" : `die ${offen} offenen Aufgaben bleiben`} unter „Zu tun“` : ""}</span></label>`;
    return html + `</div>`;
  }

  _mMarkFrageHtml(liste, mails, offen) {
    const f = this._mMark.frage;
    const gmail = this._pf().gmail;
    const nein = `<button class="knopf klein flach" data-aktion="mmark-nein">Abbrechen</button>`;
    const ja = (text, icon, klasse = "") => `<div class="knoepfe"><button class="knopf klein ${klasse}" data-aktion="mmark-ja" data-wert="${f}"><ha-icon icon="${icon}"></ha-icon>${text}</button>${nein}</div>`;
    const weg = offen ? `<div class="klein">${offen === 1 ? "Eine offene Aufgabe fällt" : `${offen} offene Aufgaben fallen`} dabei weg.</div>` : "";
    if (f === "erledigt") return `<div class="frage abschluss"><b>${mails} als erledigt markieren?</b><div class="klein">${offen === 1 ? "Eine Aufgabe ist" : `${offen} Aufgaben sind`} noch offen.</div><label class="schalter"><input type="checkbox" name="mmark-abhaken" ${this._mMark.abhaken ? "checked" : ""}><span>offene Aufgaben dabei als erledigt abhaken – sonst bleiben sie unter „Zu tun“</span></label>${ja("Erledigt", "mdi:check")}</div>`;
    if (f === "loeschen") return `<div class="frage"><b>${mails} im Postfach löschen?</b><div class="klein">In den Papierkorb deines Postfachs${gmail ? " (in Gmail 30 Tage wiederherstellbar)" : ""} und sofort aus dieser Liste.</div>${weg}${ja("Im Postfach löschen", "mdi:trash-can-outline", "rot-voll")}</div>`;
    if (f === "spam") return `<div class="frage"><b>${mails} in den Spam-Ordner verschieben?</b><div class="klein">Sie sind danach sofort aus dieser Liste weg${gmail ? "; Gmail lernt daraus" : ""}.</div>${weg}${ja("In den Spam-Ordner", "mdi:alert-octagon-outline", "rot-voll")}</div>`;
    if (f === "entfernen") return `<div class="frage"><b>${mails} aus der Liste nehmen?</b><div class="klein">Im Postfach bleiben sie, wie sie sind; hier kommen sie nicht wieder.</div>${weg}${ja("Aus der Liste nehmen", "mdi:playlist-remove", "rot-voll")}</div>`;
    const w = this._mailWahlVon({ id: "*mark" });
    const ziele = this._mailZiele();
    return `<div class="frage abschluss"><b>${mails} als Dokument übernehmen?</b><div class="klein">Je Mail, was Claude vorschlägt, sonst die Dokument-Anhänge, sonst der Mailtext als PDF.</div>${ziele.length > 1 ? `<div class="ms-ziel"><span class="klein">Ziel</span><select data-pebs-az class="feld" name="m-ziel" data-mail="*mark">${ziele.map((z) => `<option value="${esc(z.wert)}" ${w.ziel === z.wert ? "selected" : ""}>${esc(z.name)}</option>`).join("")}</select></div>` : ""}${ja("Übernehmen", "mdi:file-move-outline")}</div>`;
  }

  /* Aktion für alle angekreuzten ausführen (el: der Knopf, zeigt „Wird ausgeführt …“). */
  async _mMarkAusfuehren(el, aktion) {
    const s = this._mMark;
    const liste = this._mMarkListe();
    if (!liste.length) return;
    let ids = liste.map((m) => m.id);
    const w = this._mailWahlVon({ id: "*mark" });
    const ablegen = aktion === "ablegen" || aktion === "vorschlag";
    const auchErledigt = ablegen && s.erledigt;
    const auftraege = [];
    if (aktion === "vorschlag") {
      const je = this._mMarkVorschlaege(liste);
      for (const [label, x] of je) auftraege.push({ aktion: "ablegen", ids: x, label, archivieren: !!w.archivieren });
      ids = [...je.values()].flat();
    } else if (aktion === "ablegen") auftraege.push({ aktion, ids, label: (w.label || "").trim(), archivieren: !!w.archivieren });
    else if (aktion === "erledigt") auftraege.push({ aktion, ids, aufgaben_erledigen: s.abhaken });
    else if (aktion === "uebernehmen") auftraege.push({ aktion, ids, ziel: w.ziel || "dokument" });
    else auftraege.push({ aktion, ids });
    // „Rückgängig“ nimmt nur zurück, was sich hier geändert hat
    const war = { erledigt: (m) => m.erledigt, ausblenden: (m) => m.ausgeblendet, gesehen: (m) => m.gesehen }[aktion];
    const geaendert = war ? liste.filter((m) => !war(m)).map((m) => m.id) : [];
    await this._sp.speichern(el, async () => {
      let n = 0;
      let fehlte = 0;
      let aufgaben = 0;
      const fehler = [];
      let geklappt = 0;
      for (const daten of auftraege) {
        const r = await this._dienst("mail", daten);
        if (r?.ok) { geklappt += 1; n += r.anzahl ?? daten.ids.length; fehlte += r.fehlte || 0; aufgaben += r.aufgaben_erledigt || 0; }
        if (!r?.ok || r.fehler) fehler.push(r?.fehler || this._letzterFehler || "unbekannt");
      }
      if (!geklappt) return fehler[0] || false;
      let erledigtText = "";
      if (auchErledigt && !fehler.length) {
        const r = await this._dienst("mail", { aktion: "erledigt", ids, aufgaben_erledigen: false });
        if (r?.ok) erledigtText = " und als erledigt markiert";
        else fehler.push(`nicht als erledigt markiert – ${r?.fehler || this._letzterFehler || "unbekannt"}`);
      } else if (auchErledigt) fehler.push("deshalb auch nicht als erledigt markiert");
      const mails = `${n} ${n === 1 ? "Mail" : "Mails"}`;
      const text = {
        ablegen: `${mails} unter „${(w.label || "").trim()}“ abgelegt${erledigtText}`, vorschlag: `${mails} nach Claudes Vorschlag abgelegt${erledigtText}`,
        erledigt: `${mails} erledigt${aufgaben ? `, ${aufgaben} ${aufgaben === 1 ? "Aufgabe" : "Aufgaben"} abgehakt` : ""} – jetzt unter „Erledigt“`,
        wieder_oeffnen: `${mails} wieder offen`, gesehen: `${mails} als gesehen markiert`, ungesehen: `${mails} als ungesehen markiert`,
        ausblenden: `${mails} ausgeblendet`, einblenden: `${mails} wieder eingeblendet`, neu_auswerten: `${mails} zum Auswerten an Claude`,
        entfernen: `${mails} aus der Liste genommen`, uebernehmen: `${mails} übernommen`,
        loeschen: `${mails} in den Papierkorb gelegt`, spam: `${mails} in den Spam-Ordner verschoben`,
      }[aktion];
      const zurueck = { erledigt: ["wieder_oeffnen", "Wieder in der Liste – offen."], ausblenden: ["einblenden", "Wieder eingeblendet."], gesehen: ["ungesehen", "Wieder ungesehen."] }[aktion];
      this._mMarkZurueck = zurueck && geaendert.length ? { ids: geaendert, aktion: zurueck[0], text: zurueck[1] } : null;
      if (["erledigt", "ausblenden", "entfernen", "loeschen", "spam"].includes(aktion) || erledigtText) { if (ids.includes(this._mailAuf)) this._mailAuf = null; }
      // Nach Ablegen und Gesehen bleiben die Kreuze stehen (gleich danach z. B. „Erledigt“), sonst sind die Mails versorgt
      if (fehler.length) { s.frage = null; } else if ((ablegen && !erledigtText) || ["gesehen", "ungesehen"].includes(aktion)) Object.assign(s, { frage: null, auf: "" });
      else this._mMarkLeeren();
      this._meldung(`${text}.${fehlte ? ` ${fehlte} ${fehlte === 1 ? "war" : "waren"} im Postfach nicht mehr da.` : ""}${fehler.length ? ` Nicht geklappt: ${[...new Set(fehler)].join("; ")}` : ""}`, !!fehler.length, this._mMarkZurueck ? { name: "mmark-zurueck", dok: "", text: "Rückgängig" } : null);
      await this._laden();
      return true;
    }, { laeuft: "Wird ausgeführt …", ok: "✓ Ausgeführt", fehler: "✗ Nicht ausgeführt" });
  }

  // ------------------------------------------------------------------ Alle in dieser Auswahl bearbeiten (ab 1.75.0)
  // Für die Treffer von Suche und Filter dasselbe wie bei „Ähnliche Mails“: erst alle Treffer in Kurzform
  // (pebs_assistent/mails mit auswahl, höchstens 300, neueste zuerst) – mit Suchwort und Filter „Alle“ auf Wunsch dazu,
  // was nur noch in Gmail liegt (pebs_assistent/mails_gmail) –, einzelne abwählbar; dann ablegen, erledigt, als
  // Dokument, löschen oder Spam für alle angehakten, jeweils mit Rückfrage – über den Dienst mail mit ids (und postfach)
  // wie „Ähnliche Mails“. Label, „aus dem Posteingang nehmen“ und Ziel stehen in _mailWahl["*auswahl"].

  /* Eine Auswahl gibt es nur mit Suche oder einem anderen Filter als „Alle“ – sonst wären es alle Mails. */
  _mSammelMoeglich() { return !!this._mailSuche.trim() || this._mailFilter !== "alle"; }

  /* Im ganzen Gmail-Konto: nur mit Suchwort und Filter „Alle“ (ungesehen, wichtig … kennt nur die Liste). */
  _mSammelGmailMoeglich() { return !!this._pf().gmail && !!this._mailSuche.trim() && this._mailFilter === "alle"; }

  /* Suche oder Filter haben sich geändert: wieder alles angehakt, keine Rückfrage, Gmail-Treffer neu holen (der Aufrufer
     startet das nach dem Laden der Liste). Ohne Auswahl geht die Box zu. */
  _mSammelNeu() {
    const s = this._mSammel;
    if (!s) return;
    if (!this._mSammelMoeglich()) { this._mSammel = null; return; }
    s.aus.clear();
    Object.assign(s, { frage: null, gmailDaten: null, gmailSuche: "", gmailFehler: "" });
  }

  _mSammelStand() {
    const s = this._mSammel || { aus: new Set() };
    const liste = this._mailListe?.auswahl || [];
    const mitGmail = !!s.gmail && this._mSammelGmailMoeglich();
    const gmail = mitGmail && s.gmailSuche === this._mailSuche.trim() ? s.gmailDaten?.postfach || [] : [];
    const an = (k) => !s.aus.has(k);
    return { s, liste, gmail, mitGmail, an, nL: liste.filter((x) => an(x.id)).length, nG: gmail.filter((x) => an(`p${x.gm_msgid}`)).length };
  }

  /* Ist der Knopf für diese Aktion gesperrt? Erledigt und als Dokument nur für Mails der Liste, Ablegen nur mit Label. */
  _mSammelGesperrt(aktion, st, label) {
    if (aktion === "ablegen") return !label || !(st.nL + st.nG);
    return ["erledigt", "uebernehmen"].includes(aktion) ? !st.nL : !(st.nL + st.nG);
  }

  _mSammelZahl(st) {
    const max = this._mailListe?.auswahl_max || 300;
    const mehr = (this._mailListe?.gesamt || 0) > st.liste.length || (st.mitGmail && !!st.s.gmailDaten?.postfach_mehr);
    return `<b>${st.nL + st.nG} ${st.nL + st.nG === 1 ? "Mail" : "Mails"}</b> ausgewählt${st.mitGmail ? ` – ${st.nL} in der Liste, ${st.nG} nur in Gmail` : ""}${mehr ? ` (es gibt weitere – höchstens ${max} auf einmal)` : ""}`;
  }

  /* Nach dem Abwählen bzw. Label-Tippen: Zahl, Knöpfe und „Alle abwählen“ anpassen – ohne neu zu zeichnen. */
  _mSammelKnoepfeNeu() {
    const r = this.shadowRoot;
    if (!this._mSammel || !r.querySelector('[data-anker="m-sammel"]')) return;
    const st = this._mSammelStand();
    const label = (this._mailWahlVon({ id: "*auswahl" }).label || "").trim();
    const zahl = r.querySelector("[data-msammel-zahl]");
    if (zahl) zahl.innerHTML = this._mSammelZahl(st);
    r.querySelectorAll("button[data-aktion=msammel-frage]").forEach((b) => { b.disabled = this._mSammelGesperrt(b.dataset.wert, st, label); });
    const link = r.querySelector("button[data-aktion=msammel-alle]");
    if (link) {
      const alle = !st.s.aus.size;
      link.dataset.wert = alle ? "aus" : "an";
      link.textContent = alle ? "Alle abwählen" : "Alle auswählen";
    }
  }

  /* Häufigster Label-Vorschlag von Claude unter den Treffern (noch nicht abgelegte) – zum Antippen. */
  _mSammelVorschlag(liste) {
    const zahl = new Map();
    for (const x of liste) if (x.label) zahl.set(x.label, (zahl.get(x.label) || 0) + 1);
    let best = null;
    for (const [label, anzahl] of zahl) if (!best || anzahl > best.anzahl) best = { label, anzahl };
    return best;
  }

  async _mSammelGmailLaden() {
    const s = this._mSammel;
    if (!s) return;
    if (!s.gmail || !this._mSammelGmailMoeglich()) {
      Object.assign(s, { gmailDaten: null, gmailLaedt: false, gmailFehler: "", gmailSuche: "" });
      this._renderSchonend();
      return;
    }
    const suche = this._mailSuche.trim();
    const nr = ++s.gmailNr;
    Object.assign(s, { gmailLaedt: true, gmailFehler: "" });
    this._renderSchonend();
    let daten = null;
    let fehler = "";
    try {
      const frei = Math.max(1, (this._mailListe?.auswahl_max || 300) - (this._mailListe?.auswahl?.length || 0));
      daten = await this._hass.callWS({ type: `${DOMAIN}/mails_gmail`, suche, max: frei });
      if (daten && daten.ok === false) { fehler = daten.fehler || "Nicht gesucht."; daten = null; }
    } catch (err) {
      fehler = `Gmail nicht durchsucht: ${err?.message || err}`;
    }
    if (this._mSammel !== s || s.gmailNr !== nr) return; // inzwischen anders gesucht
    Object.assign(s, { gmailLaedt: false, gmailDaten: daten, gmailFehler: fehler, gmailSuche: suche });
    this._renderSchonend();
  }

  _mSammelHtml(l) {
    if (!this._mSammelMoeglich() || !l?.gesamt) return "";
    const n = l.gesamt;
    const filterName = MAIL_FILTER.find(([k]) => k === this._mailFilter)?.[1] || this._mailFilter;
    const wo = [this._mailFilter !== "alle" ? `unter „${esc(filterName)}“` : "", this._mailSuche.trim() ? `mit „${esc(this._mailSuche.trim())}“` : ""].filter(Boolean).join(" ");
    if (!this._mSammel) {
      return `<div class="sammel m-sammel" data-anker="m-sammel"><ha-icon icon="mdi:checkbox-multiple-marked-outline"></ha-icon><div><div>${n === 1 ? "1 Mail" : `${n} Mails`} ${wo} – ablegen, erledigt, als Dokument, löschen oder Spam für alle auf einmal.</div><div class="knoepfe"><button class="knopf klein" data-aktion="msammel-auf"><ha-icon icon="mdi:checkbox-multiple-marked-outline"></ha-icon>${n === 1 ? "Bearbeiten …" : `Alle ${n} bearbeiten …`}</button></div></div></div>`;
    }
    const pf = this._pf();
    const st = this._mSammelStand();
    const { s } = st;
    let html = `<div class="sammel m-sammel offen" data-anker="m-sammel"><div class="sammel-kopf"><ha-icon icon="mdi:checkbox-multiple-marked-outline"></ha-icon><b>Alle in dieser Auswahl bearbeiten</b></div>`;
    html += `<div class="klein">Alle Mails ${wo} – die Auswahl folgt der Suche und dem Filter oben. Was nicht dazugehören soll, hier abwählen; dann ein Knopf für alle angehakten, jeweils mit Rückfrage.</div>`;
    html += this._hilfe("m-sammel", "So geht's", [
      `Ändert sich die Suche oder der Filter, ist wieder alles angehakt. Gezeigt werden bis zu 300 Treffer, neueste zuerst.`,
      pf.gmail && `<b>Auch im ganzen Gmail-Konto suchen</b> (nur mit Suchwort und Filter „Alle“): dazu Mails mit allen Suchwörtern, die nicht (mehr) in der Liste stehen – Posteingang, Archiv, alle Labels, nicht Papierkorb und Spam. Gmail sucht ganze Wörter, auch im Text der Mail; ablegen, löschen und Spam gelten auch für sie.`,
      pf.gmail && `<b>Ablegen</b>: Label eintippen (die passenden vorhandenen erscheinen zum Antippen) oder Claudes häufigsten Vorschlag antippen, dann „Alle ablegen“ – fehlt das Label, wird es angelegt; auf Wunsch kommen die Mails dabei aus dem Posteingang.`,
      `<b>Alle erledigt</b> hakt offene Aufgaben mit ab, <b>Alle als Dokument</b> übernimmt je Mail, was Claude vorschlägt (sonst die Dokument-Anhänge, sonst den Mailtext als PDF) – mit dem Ziel darüber. Beides gilt nur für Mails in der Liste.`,
      `<b>Alle im Postfach löschen</b> legt sie in den Papierkorb (Gmail hebt sie dort 30 Tage auf), <b>Alle in den Spam</b> verschiebt sie in den Spam-Ordner – danach sind sie sofort aus der Liste weg.`,
    ]);
    if (this._mSammelGmailMoeglich()) html += `<label class="schalter"><input type="checkbox" name="msammel-gmail" ${s.gmail ? "checked" : ""}><span>auch im ganzen Gmail-Konto suchen – Posteingang, Archiv, alle Labels (ohne Papierkorb und Spam)</span></label>`;
    else if (pf.gmail && this._mailSuche.trim()) html += `<div class="klein">Im ganzen Gmail-Konto suchen geht mit dem Filter „Alle“.</div>`;
    if (!this._mailListe?.auswahl) return html + `<div class="klein"><ha-icon icon="mdi:timer-sand"></ha-icon> Wird geladen …</div></div>`;
    if (st.mitGmail) {
      if (s.gmailLaedt) html += `<div class="klein"><ha-icon icon="mdi:timer-sand"></ha-icon> Gmail wird durchsucht …</div>`;
      else if (s.gmailFehler) html += `<div class="klein rot">${esc(s.gmailFehler)}</div>`;
      else if (s.gmailDaten?.postfach_fehler) html += `<div class="klein orange-text">${esc(s.gmailDaten.postfach_fehler)}</div>`;
    }
    html += `<div class="aehnlich-zahl" data-msammel-zahl>${this._mSammelZahl(st)}</div>`;
    const zeile = (k, x, nurGmail) => `<label class="aehnlich-zeile"><input type="checkbox" data-msammel="${esc(k)}" ${st.an(k) ? "checked" : ""}><span class="ae-datum">${esc(datum(x.datum))}</span><span class="ae-text"><span class="ae-betreff">${esc(x.betreff || "(ohne Betreff)")}</span><span class="ae-von">${esc(x.von || "")}${nurGmail ? " · nur in Gmail" : ""}${x.erledigt ? " · erledigt" : ""}${x.abgelegt ? ` · unter ${esc(x.abgelegt)}` : ""}${x.nicht_in_gmail ? " · nicht mehr in Gmail" : ""}</span></span></label>`;
    html += `<div class="aehnlich-liste" data-rollen="m-sammel">${st.liste.map((x) => zeile(x.id, x, false)).join("")}${st.gmail.map((x) => zeile(`p${x.gm_msgid}`, x, true)).join("")}</div>`;
    html += `<div class="knoepfe"><button class="link" data-aktion="msammel-alle" data-wert="${s.aus.size ? "an" : "aus"}">${s.aus.size ? "Alle auswählen" : "Alle abwählen"}</button></div>`;
    const w = this._mailWahlVon({ id: "*auswahl" });
    const label = (w.label || "").trim();
    if (pf.gmail) {
      html += `<div class="ms-teil"><ha-icon icon="mdi:tag-outline"></ha-icon>In Gmail ablegen</div>`;
      html += `<div class="ablage-zeile"><input class="feld" name="m-label" data-mail="*auswahl" data-label-feld="*auswahl" value="${esc(w.label)}" placeholder="Label suchen oder neu, z. B. Finanzen/Versicherungen" autocomplete="off" spellcheck="false"><button class="knopf klein" data-aktion="msammel-frage" data-wert="ablegen" ${this._mSammelGesperrt("ablegen", st, label) ? "disabled" : ""}><ha-icon icon="mdi:tag-arrow-right-outline"></ha-icon>Alle ablegen</button></div>`;
      html += `<div class="ordner-info" data-label-info="*auswahl">${this._labelInfo(w.label, "*auswahl")}</div>`;
      const vorschlag = this._mSammelVorschlag(st.liste);
      if (vorschlag) html += `<div class="klein ms-vorschlag">Claude schlägt bei ${vorschlag.anzahl} von ${st.liste.length} vor: <button type="button" class="chip ordner-chip" data-label-wahl="${esc(vorschlag.label)}" data-mail="*auswahl"><ha-icon icon="mdi:tag-outline"></ha-icon>${esc(vorschlag.label)}</button></div>`;
      html += `<label class="schalter"><input type="checkbox" name="m-archiv" data-mail="*auswahl" ${w.archivieren ? "checked" : ""}><span>dabei aus dem Posteingang nehmen (archivieren)</span></label>`;
    }
    const ziele = this._mailZiele();
    const ziel = ziele.find((z) => z.wert === w.ziel) || ziele[ziele.length - 1];
    html += `<div class="ms-teil"><ha-icon icon="mdi:checkbox-multiple-marked-outline"></ha-icon>Für alle angehakten</div>`;
    if (ziele.length > 1) html += `<div class="ms-ziel"><span class="klein">Als Dokument mit Ziel</span><select data-pebs-az class="feld" name="m-ziel" data-mail="*auswahl">${ziele.map((z) => `<option value="${esc(z.wert)}" ${ziel?.wert === z.wert ? "selected" : ""}>${esc(z.name)}</option>`).join("")}</select></div>`;
    const knopf = (aktion, icon, text, klasse = "") => `<button class="knopf klein ${klasse}" data-aktion="msammel-frage" data-wert="${aktion}" ${this._mSammelGesperrt(aktion, st, label) ? "disabled" : ""}><ha-icon icon="${icon}"></ha-icon>${text}</button>`;
    html += `<div class="knoepfe">${knopf("erledigt", "mdi:check", "Alle erledigt", "flach")}${knopf("uebernehmen", "mdi:file-move-outline", ziel && ziel.wert !== "dokument" ? `Alle an ${esc(ziel.name)}` : "Alle als Dokument", "flach")}${knopf("loeschen", "mdi:trash-can-outline", "Alle im Postfach löschen", "flach rot")}${knopf("spam", "mdi:alert-octagon-outline", "Alle in den Spam", "flach rot")}</div>`;
    if (s.frage) {
      const nurListe = s.frage === "erledigt" || s.frage === "uebernehmen";
      const nn = nurListe ? st.nL : st.nL + st.nG;
      const was = {
        ablegen: `unter „${esc(label)}“ ablegen${w.archivieren ? " und aus dem Posteingang nehmen" : ""}`,
        erledigt: "als erledigt markieren – offene Aufgaben werden mit abgehakt",
        uebernehmen: `${ziel && ziel.wert !== "dokument" ? `an ${esc(ziel.name)} geben` : "als Dokument übernehmen"} – je Mail, was Claude vorschlägt, sonst die Dokument-Anhänge, sonst der Mailtext als PDF`,
        loeschen: "im Postfach löschen – in den Papierkorb, Gmail hebt sie dort 30 Tage auf",
        spam: "in den Spam-Ordner verschieben",
      }[s.frage];
      const rot = s.frage === "loeschen" || s.frage === "spam";
      html += `<div class="frage" data-anker="m-sammel-frage"><b>${nn} ${nn === 1 ? "Mail" : "Mails"} ${was}?</b>${nurListe && st.nG ? `<div class="klein">Nur die ${st.nL} in der Liste – die ${st.nG} nur in Gmail bleiben, wie sie sind.</div>` : ""}<div class="knoepfe"><button class="knopf klein ${rot ? "rot-voll" : ""}" data-aktion="msammel-ja">Ja, bei ${nn} ${nn === 1 ? "Mail" : "Mails"}</button><button class="knopf klein flach" data-aktion="msammel-nein">Abbrechen</button></div></div>`;
    }
    html += `<div class="knoepfe rechts"><button class="knopf klein flach" data-aktion="msammel-zu"><ha-icon icon="mdi:chevron-up"></ha-icon>Schließen</button></div></div>`;
    return html;
  }

  _mailChips(m) {
    const c = [];
    const ab = m.abmelden || {};
    if (m.erledigt) c.push(`<span class="chip gut"><ha-icon icon="mdi:check-circle-outline"></ha-icon>erledigt</span>`);
    if (m.postfach_kurz) c.push(`<span class="chip" title="${esc(m.postfach_satz || "")}"><ha-icon icon="${POSTFACH_ICON[m.postfach_stand] || "mdi:email-off-outline"}"></ha-icon>${esc(m.postfach_kurz)}</span>`);
    if (this._neueAntworten(m).length) c.push(`<span class="chip neu-antwort"><ha-icon icon="mdi:robot-outline"></ha-icon>neue Antwort von Claude</span>`);
    if (m.phishing) c.push(`<span class="chip fehler"><ha-icon icon="mdi:hook"></ha-icon>Phishing-Verdacht</span>`);
    else if (m.spam) c.push(`<span class="chip fehler"><ha-icon icon="mdi:alert-octagon-outline"></ha-icon>Spam-Verdacht</span>`);
    if (m.nach_abmeldung) c.push(m.nach_abmeldung.art === "spam" ? `<span class="chip fehler"><ha-icon icon="mdi:alert-octagon-outline"></ha-icon>Absender schon als Spam verschoben</span>` : `<span class="chip ${m.nach_abmeldung.art === "one_click" ? "fehler" : "sollte"}"><ha-icon icon="mdi:bell-alert-outline"></ha-icon>trotz Abmeldung</span>`);
    if (m.status === "wartet" && m.wartet) c.push(`<span class="status warten"><ha-icon icon="mdi:timer-sand"></ha-icon>${m.warte_auf_neu ? "wird neu ausgewertet" : "wartet auf Claude"}</span>`);
    else if (m.pruefen) c.push(`<span class="status warten"><ha-icon icon="mdi:timer-sand"></ha-icon>Prüfung wartet</span>`);
    if (ab.status === "ok") c.push(`<span class="chip akzent"><ha-icon icon="mdi:bell-off-outline"></ha-icon>Abmelden möglich</span>`);
    else if (ab.status === "pruefen") c.push(`<span class="chip"><ha-icon icon="mdi:bell-off-outline"></ha-icon>Abmelde-Link – noch ungeprüft</span>`);
    else if (ab.status === "abgemeldet") c.push(`<span class="chip gut"><ha-icon icon="mdi:bell-check-outline"></ha-icon>abgemeldet</span>`);
    if (["einstellung", "geraet"].includes(m.abstellen?.art)) c.push(`<span class="chip akzent" title="${esc(m.abstellen.quelle || "")}"><ha-icon icon="mdi:cog-outline"></ha-icon>abstellbar</span>`);
    const zumDok = m.uebergeben?.dok && !["muss", "sollte"].includes(m.handlung);
    c.push(zumDok ? `<span class="chip"><ha-icon icon="mdi:file-move-outline"></ha-icon>Aufgaben beim Dokument</span>` : this._handlungChip(m));
    if (m.wichtig && !["muss", "sollte"].includes(m.handlung)) c.push(`<span class="chip sollte"><ha-icon icon="mdi:star-outline"></ha-icon>wichtig</span>`);
    if (m.kategorie_name) c.push(`<span class="chip">${esc(m.kategorie_name)}</span>`);
    c.push(this._vergleichChip(m));
    if ((m.anhaenge || []).length) c.push(`<span class="chip"><ha-icon icon="mdi:paperclip"></ha-icon>${m.anhaenge.length}</span>`);
    for (const z of m.zuordnungen || []) c.push(`<span class="chip ${WEITER_KLASSE[z.status] || ""}"><ha-icon icon="mdi:arrow-right-circle-outline"></ha-icon>${esc(z.kurz || z.name)}</span>`);
    if (m.ablage?.erledigt) c.push(`<span class="chip gut"><ha-icon icon="mdi:tag-check-outline"></ha-icon>${esc(m.ablage.label)}</span>`);
    else if (m.ablage?.label) c.push(`<span class="chip"><ha-icon icon="mdi:tag-arrow-right-outline"></ha-icon>${esc(m.ablage.label)}?</span>`);
    if (!this._neueAntworten(m).length && (m.auftraege || []).some((x) => ["geplant", "faellig", "laeuft"].includes(x.status))) c.push(`<span class="chip"><ha-icon icon="mdi:chat-processing-outline"></ha-icon>Rückfrage offen</span>`);
    return c.filter(Boolean).join("");
  }

  /* einbettung: Schlüssel der Aufgabe, unter der die Mail in „Zu tun“ aufgeklappt ist (dann immer offen). */
  _mailHtml(m, einbettung = null) {
    const auf = einbettung ? true : this._mailAuf === m.id;
    const klick = einbettung ? `data-aktion="aufgabe-auf" data-key="${esc(einbettung)}" data-dok="${esc(m.id)}"` : `data-aktion="mail" data-mail="${esc(m.id)}"`;
    const von = m.von_name || m.von || "";
    const wahl = !einbettung && !this._mSammel; // Kästchen (ab 1.80.0) nur in der Liste – neben dem Knopf, nicht darin
    const markiert = wahl && this._mMark.ids.has(m.id);
    return `
      <div class="dok mail ${markiert ? "markiert" : ""} ${auf ? "auf" : ""} ${m.gesehen ? "" : "ungesehen"} ${m.erledigt && !einbettung ? "erledigt" : ""}" data-id="${esc(m.id)}" data-anker="mail:${esc(m.id)}">
        <div class="m-zeile">${wahl ? `<label class="m-haken" title="Markieren"><input type="checkbox" data-mmark="${esc(m.id)}" aria-label="${esc(`Markieren: ${m.betreff || "(ohne Betreff)"}`)}" ${markiert ? "checked" : ""}></label>` : ""}<button class="d-kopf" ${klick}>
          <div class="d-bild m-bild ${m.phishing || m.spam ? "rot" : ""}"><ha-icon icon="${m.phishing ? "mdi:hook" : m.spam ? "mdi:alert-octagon-outline" : m.erledigt ? "mdi:check-circle-outline" : KAT_ICON[m.kategorie] || "mdi:email-outline"}"></ha-icon></div>
          <div class="d-text">
            <div class="m-oben"><span class="m-von">${m.gesehen ? "" : `<span class="punkt" title="ungesehen"></span>`}${esc(von)}</span><span class="m-zeit">${esc(zeit(m.datum))}</span></div>
            <div class="d-titel">${esc(m.betreff || "(ohne Betreff)")}</div>
            ${m.vorschau ? `<div class="d-unter">${esc(m.vorschau)}</div>` : ""}
            <div class="chips">${this._mailChips(m)}</div>
          </div>
          <ha-icon class="pfeil" icon="${auf ? "mdi:chevron-up" : "mdi:chevron-down"}"></ha-icon>
        </button></div>
        ${auf ? this._mailDetailHtml(m) : ""}
      </div>`;
  }

  /* Wohin eine Mail gehen kann: Integrationen mit eigener Mail-Auswertung (Dexcom), Dokument-Ziele, nur als Dokument. */
  _mailZiele() {
    const pf = this._pf();
    const aus = (pf.ziele || []).filter((z) => z.da).map((z) => ({ wert: z.ziel, name: z.name, mail: true, ort: z.ort }));
    for (const z of this._d?.ziele || []) if (z.da && z.ziel !== "kontoauszuege") aus.push({ wert: z.ziel, name: z.name, ort: z.ort });
    aus.push({ wert: "dokument", name: "Nur als Dokument ablegen (Drive, Paperless)" });
    return aus;
  }

  _mailWahlVon(m) {
    let w = this._mailWahl[m.id];
    if (w) return w;
    const ziele = this._mailZiele();
    const vorschlag = (m.ziel_vorschlag || []).find((z) => ziele.some((x) => x.wert === z));
    const ueb = m.uebernehmen || [];
    const dokumente = (m.anhaenge || []).filter((a) => a.dokument);
    let anh = dokumente.filter((a) => ueb.includes(a.name)).map((a) => a.nr);
    let pdf = ueb.includes("mail");
    if (!anh.length && !pdf) { anh = dokumente.map((a) => a.nr); pdf = !anh.length; }
    w = { ziel: vorschlag || "dokument", anhaenge: new Set(anh), mail_pdf: pdf, label: m.ablage?.label || "", archivieren: !!m.ablage?.archivieren };
    this._mailWahl[m.id] = w;
    return w;
  }

  _mailDetailHtml(m) {
    const a = m.auswertung || {};
    let html = `<div class="detail">`;
    const neue = this._neueAntworten(m);
    if (neue.length) html += `<div class="neue-antworten"><h4><ha-icon icon="mdi:robot-outline"></ha-icon> ${neue.length === 1 ? "Neue Antwort" : "Neue Antworten"} von Claude</h4>${neue.map((x) => this._auftragHtml(x, m)).join("")}</div>`;
    html += this._mailSchnellHtml(m);
    if (m.phishing) html += `<div class="hinweis-box fehler"><ha-icon icon="mdi:hook"></ha-icon><div><b>Verdacht auf Phishing</b><div>${esc(a.hinweis || "Keine Links öffnen, keine Daten eingeben – im Zweifel beim Absender auf bekanntem Weg nachfragen.")}</div>${this._spamKnopf(m)}</div></div>`;
    else if (m.spam) html += `<div class="hinweis-box fehler"><ha-icon icon="mdi:alert-octagon-outline"></ha-icon><div><b>Claude hält das für Spam</b>${m.spam_grund ? `<div>${esc(m.spam_grund)}</div>` : ""}<div class="klein">Nicht antworten, nichts anklicken – auch nicht „Abmelden“: Das bestätigt nur, dass deine Adresse gelesen wird.</div>${this._spamKnopf(m)}</div></div>`;
    if (m.nach_abmeldung && !m.spam && !m.phishing) {
      const na = m.nach_abmeldung;
      const wann = esc(datum(na.zeit));
      const satz = na.art === "spam" ? `Mails dieses Absenders hast du am ${wann} in den Spam-Ordner verschoben – trotzdem kam diese.`
        : na.art === "one_click" ? `Du hast dich am ${wann} von diesem Absender abgemeldet – trotzdem kam diese Mail. Das spricht für Spam.`
          : `Am ${wann} hast du die Abmeldung geöffnet – trotzdem kam diese Mail. Hast du die Abmeldung dort bestätigt? Sonst spricht das für Spam.`;
      html += `<div class="hinweis-box warnung"><ha-icon icon="mdi:bell-alert-outline"></ha-icon><div>${satz}${this._spamKnopf(m)}</div></div>`;
    }
    html += this._mailAbmeldenHtml(m);
    html += this._mailAbstellenHtml(m);
    if (m.status === "wartet" && m.wartet) html += `<div class="hinweis"><ha-icon icon="mdi:timer-sand"></ha-icon>${m.warte_auf_neu ? "Wird neu ausgewertet" : "Noch nicht ausgewertet"} – ${esc(this._mailSatz())}</div>`;
    else if (m.pruefen) html += `<div class="hinweis"><ha-icon icon="mdi:timer-sand"></ha-icon>Wartet auf die Prüfung (Spam, wie man sie abstellt) – ${esc(this._d?.sofort?.aktiv ? "Claude ist gleich dran." : this._mailSatz())}</div>`;
    else if (m.status === "wartet" && m.erledigt) html += `<div class="hinweis"><ha-icon icon="mdi:check"></ha-icon>Erledigt, bevor Claude sie ausgewertet hat – „Von Claude auswerten lassen“ unten holt das nach.</div>`;
    else if (m.status === "wartet" && m.postfach_stand) html += `<div class="hinweis"><ha-icon icon="mdi:timer-off-outline"></ha-icon>Nicht ausgewertet – sie liegt nicht mehr in Gmail, deshalb lässt Claude sie aus. „Von Claude auswerten lassen“ unten holt das trotzdem nach.</div>`;
    if (m.auswertung) {
      html += this._vergleichHtml(m);
      html += `<p class="zusammenfassung">${esc(a.zusammenfassung).replace(/\n/g, "<br>")}</p>`;
      // Stehen die Aufgaben jetzt beim Dokument, sagt das der Hinweis darunter – kein „Nichts mehr zu tun“
      if (!(m.uebergeben?.dok && !["muss", "sollte"].includes(m.handlung))) html += this._handlungHtml(a.handlung || {}, m);
      const aufgaben = (m.aufgaben || []).filter((x) => !x.geloescht);
      if (aufgaben.length) html += aufgaben.map((x) => this._aufgabeHtml(x, m, false)).join("");
      const ueb = m.uebergeben;
      if (ueb?.dok) html += `<div class="hinweis-box gut"><ha-icon icon="mdi:file-move-outline"></ha-icon><div>${ueb.anzahl ? `${ueb.anzahl === 1 ? "Die Aufgabe dieser Mail steht" : "Die Aufgaben dieser Mail stehen"} jetzt beim Dokument` : "Zu dieser Mail gibt es das Dokument"} <button class="link" data-aktion="zeige" data-dok="${esc(ueb.dok)}">${esc(ueb.titel || "Dokument")}</button> – dort abhaken, auch die Zahlung wird dort abgeglichen.</div></div>`;
      if ((a.eckdaten || []).length) html += `<table class="eck">${a.eckdaten.map((x) => `<tr><td>${esc(x.name)}</td><td>${esc(x.wert)}</td></tr>`).join("")}</table>`;
      html += this._zahlungHtml(m); // Rechnung im Mailtext: abgleichen, bezahlt markieren (ab 1.42.0)
      if (a.hinweis && !m.phishing) html += `<div class="hinweis"><ha-icon icon="mdi:information-outline"></ha-icon>${esc(a.hinweis)}</div>`;
      if (a.sicherheit === "niedrig") html += `<div class="hinweis"><ha-icon icon="mdi:help-circle-outline"></ha-icon>Die Auswertung ist unsicher – bitte die Mail selbst ansehen.</div>`;
    }
    html += this._mailZuordnenHtml(m);
    html += this._mailAblageHtml(m);
    html += this._mailAehnlicheHtml(m);
    const text = this._mailText.get(m.id);
    html += `<h4><ha-icon icon="mdi:text-long"></ha-icon> Mail</h4>`;
    if (text != null) html += `<div class="mailtext">${esc(text || "(kein Text)")}</div>`;
    html += `<div class="knoepfe">${text == null ? `<button class="knopf klein flach" data-aktion="mail-text" data-mail="${esc(m.id)}"><ha-icon icon="mdi:text-box-outline"></ha-icon>Ganzen Text anzeigen</button>` : `<button class="knopf klein flach" data-aktion="mail-text-zu" data-mail="${esc(m.id)}"><ha-icon icon="mdi:chevron-up"></ha-icon>Text zuklappen</button>`}${this._gmailKnopf(m)}</div>`;
    if (m.auswertung) html += this._mailWg(m) + this._verbundZeile("mail", m); // Zeile ab 1.72.0
    html += this._rueckfrageHtml(m, neue);
    const an = (m.an || []).join(", ");
    html += `<div class="meta">Von ${esc(m.von_name ? `${m.von_name} <${m.von}>` : m.von)}${m.echtheit ? ` (${esc(m.echtheit)})` : ""}${an ? ` · an ${esc(an)}` : ""} · ${esc(zeit(m.datum))}${(m.labels || []).length ? ` · Labels: ${esc(m.labels.join(", "))}` : ""}${m.posteingang && !m.postfach_stand ? " · im Posteingang" : ""}${a.stand ? ` · ausgewertet ${esc(zeit(a.stand))}` : ""}${a.geprueft ? ` · auf Spam geprüft ${esc(zeit(a.geprueft))}` : ""}${m.postfach_geprueft ? ` · ${m.postfach_kurz ? esc(m.postfach_kurz) : "liegt in Gmail"} (nachgesehen ${esc(zeit(m.postfach_geprueft))})` : m.postfach_kurz ? ` · ${esc(m.postfach_kurz)}` : ""}</div>`;
    html += `<div class="knoepfe">
      <button class="knopf klein flach" data-aktion="mail-aktion" data-wert="neu_auswerten" data-mail="${esc(m.id)}" data-pebs-ak data-pebs-ak-text="Wird angefordert …|Angefordert|Nicht angefordert"><ha-icon icon="mdi:refresh"></ha-icon>${m.auswertung ? "Neu auswerten" : "Von Claude auswerten lassen"}</button>
      <button class="knopf klein flach" data-aktion="mail-aktion" data-wert="${m.gesehen ? "ungesehen" : "gesehen"}" data-mail="${esc(m.id)}"><ha-icon icon="${m.gesehen ? "mdi:email-mark-as-unread" : "mdi:email-open-outline"}"></ha-icon>${m.gesehen ? "Ungesehen" : "Gesehen"}</button>
      <button class="knopf klein flach" data-aktion="mail-aktion" data-wert="${m.ausgeblendet ? "einblenden" : "ausblenden"}" data-mail="${esc(m.id)}"><ha-icon icon="${m.ausgeblendet ? "mdi:eye-outline" : "mdi:eye-off-outline"}"></ha-icon>${m.ausgeblendet ? "Einblenden" : "Ausblenden"}</button>
      <button class="knopf klein flach rot" data-aktion="mail-entfernen-frage" data-mail="${esc(m.id)}"><ha-icon icon="mdi:playlist-remove"></ha-icon>Aus der Liste nehmen</button>
    </div>`;
    if (this._mailEntfernen === m.id) html += `<div class="frage"><b>„${esc(m.betreff)}“ aus der Liste nehmen?</b><div class="klein">Im Postfach bleibt die Mail, wie sie ist; hier taucht sie nicht wieder auf.</div><div class="knoepfe"><button class="knopf klein rot-voll" data-aktion="mail-aktion" data-wert="entfernen" data-mail="${esc(m.id)}">Aus der Liste nehmen</button><button class="knopf klein flach" data-aktion="mail-entfernen-nein">Abbrechen</button></div></div>`;
    return html + `</div>`;
  }

  /* Oben in der aufgeklappten Mail: Erledigt bzw. Wieder öffnen, Im Postfach löschen, In den Spam-Ordner – darunter die
     Rückfrage dazu (Löschen und Spam nehmen die Mail sofort aus der Liste). */
  _mailSchnellHtml(m) {
    const id = esc(m.id);
    let html = `<div class="m-schnell" data-anker="m-schnell:${id}">`;
    html += m.erledigt
      ? `<button class="knopf klein flach" data-aktion="mail-wieder-oeffnen" data-mail="${id}"><ha-icon icon="mdi:backup-restore"></ha-icon>Wieder öffnen</button>`
      : `<button class="knopf klein gruen-knopf" data-aktion="mail-erledigt" data-mail="${id}" title="Als erledigt markieren – sie steht dann unter „Erledigt“"><ha-icon icon="mdi:check"></ha-icon>Erledigt</button>`;
    if (m.im_postfach !== false) {
      html += `<button class="knopf klein flach rot" data-aktion="mail-frage" data-wert="loeschen" data-mail="${id}" title="In den Papierkorb des Postfachs – und aus dieser Liste"><ha-icon icon="mdi:trash-can-outline"></ha-icon>Im Postfach löschen</button>`;
      html += `<button class="knopf klein flach rot" data-aktion="mail-frage" data-wert="spam" data-mail="${id}" title="In den Spam-Ordner des Postfachs – und aus dieser Liste"><ha-icon icon="mdi:alert-octagon-outline"></ha-icon>Spam</button>`;
    }
    html += `</div>`;
    if (m.erledigt) html += `<div class="klein">Erledigt ${esc(zeit(m.erledigt))} – steht nur noch unter „Erledigt“ und in der Suche.</div>`;
    if (m.postfach_stand) {
      const ordner = m.gmail_ordner ? ` <a class="link m-ordner" href="${esc(m.gmail_ordner)}" target="_blank" rel="noopener"><ha-icon icon="mdi:open-in-new"></ha-icon>${m.postfach_stand === "spam" ? "Spam-Ordner" : "Papierkorb"} in Gmail öffnen</a>` : "";
      const weg = ["geloescht", "weg"].includes(m.postfach_stand) ? " „Aus der Liste nehmen“ unten räumt sie hier weg." : "";
      html += `<div class="hinweis m-nicht-da"><ha-icon icon="${POSTFACH_ICON[m.postfach_stand] || "mdi:email-off-outline"}"></ha-icon><span>${esc(m.postfach_satz || "Die Mail liegt nicht mehr in Gmail.")}${weg}${ordner}</span></div>`;
    }
    if (this._mailFrage?.id === m.id) html += this._mailFrageHtml(m);
    return html;
  }

  /* „In Gmail öffnen“ – liegt die Mail laut letztem Nachsehen nicht mehr in Gmail (Papierkorb, Spam, gelöscht) oder
     fehlt ihr die Gmail-Kennung, steht dort stattdessen „In Gmail nicht zu öffnen, da …“ mit dem Grund. */
  _gmailKnopf(m) {
    if (m.gmail_grund) return `<button class="knopf klein flach m-gmail-nicht" disabled title="${esc(m.postfach_satz || "")}"><ha-icon icon="mdi:email-off-outline"></ha-icon><span>In Gmail nicht zu öffnen, da ${esc(m.gmail_grund)}</span></button>`;
    return m.gmail_link ? `<a class="knopf klein flach" href="${esc(m.gmail_link)}" target="_blank" rel="noopener"><ha-icon icon="mdi:open-in-new"></ha-icon>In Gmail öffnen</a>` : "";
  }

  _spamKnopf(m) {
    if (m.im_postfach === false) return "";
    return `<div class="knoepfe"><button class="knopf klein rot-voll" data-aktion="mail-frage" data-wert="spam" data-mail="${esc(m.id)}"><ha-icon icon="mdi:alert-octagon-outline"></ha-icon>In den Spam-Ordner verschieben</button></div>`;
  }

  /* Rückfrage vor Löschen, Spam (eine oder alle im Filter „Spam-Verdacht“) und Erledigt mit offenen Aufgaben. */
  _mailFrageHtml(m) {
    const f = this._mailFrage || {};
    const id = esc(m.id);
    const nein = `<button class="knopf klein flach" data-aktion="mail-frage-nein">Abbrechen</button>`;
    const gmail = this._pf().gmail;
    if (f.art === "spam_alle") {
      const liste = m.alle || [];
      return `<div class="frage"><b>${liste.length === 1 ? "Diese Mail" : `Alle ${liste.length} Mails`} in den Spam-Ordner verschieben?</b>
        <ul class="klein-liste">${liste.slice(0, 8).map((x) => `<li>${esc(x.von_name || x.von)} – ${esc(x.betreff)}</li>`).join("")}${liste.length > 8 ? `<li>… und ${liste.length - 8} weitere</li>` : ""}</ul>
        <div class="klein">Sie werden im Postfach als Spam abgelegt${gmail ? " (Gmail lernt daraus)" : ""} und sofort aus dieser Liste genommen.</div>
        <div class="knoepfe"><button class="knopf klein rot-voll" data-aktion="mail-spam-alle-ja"><ha-icon icon="mdi:alert-octagon-outline"></ha-icon>In den Spam-Ordner</button>${nein}</div></div>`;
    }
    const offen = (m.aufgaben || []).filter((x) => !x.erledigt && !x.geloescht);
    const weg = offen.length ? `<div class="klein">${offen.length === 1 ? "Die offene Aufgabe dieser Mail fällt" : `Die ${offen.length} offenen Aufgaben dieser Mail fallen`} dabei weg.</div>` : "";
    if (f.art === "loeschen") {
      return `<div class="frage"><b>„${esc(m.betreff)}“ im Postfach löschen?</b><div class="klein">Die Mail kommt in den Papierkorb deines Postfachs${gmail ? " (in Gmail 30 Tage wiederherstellbar)" : ""} und sofort aus dieser Liste.</div>${weg}
        <div class="knoepfe"><button class="knopf klein rot-voll" data-aktion="mail-loeschen-ja" data-mail="${id}"><ha-icon icon="mdi:trash-can-outline"></ha-icon>Im Postfach löschen</button>${nein}</div></div>`;
    }
    if (f.art === "spam") {
      return `<div class="frage"><b>„${esc(m.betreff)}“ in den Spam-Ordner verschieben?</b><div class="klein">Die Mail wird im Postfach als Spam abgelegt${gmail ? " – Gmail lernt daraus und sortiert ähnliche Mails künftig selbst aus –" : ""} und sofort aus dieser Liste genommen.</div>${weg}
        <div class="knoepfe"><button class="knopf klein rot-voll" data-aktion="mail-spam-ja" data-mail="${id}"><ha-icon icon="mdi:alert-octagon-outline"></ha-icon>In den Spam-Ordner</button>${nein}</div></div>`;
    }
    if (f.art === "erledigt") {
      return `<div class="frage abschluss"><b>„${esc(m.betreff)}“ als erledigt markieren?</b>
        <div class="klein">Noch ${offen.length === 1 ? "eine Aufgabe" : `${offen.length} Aufgaben`} offen:</div>
        <ul class="klein-liste">${offen.map((x) => `<li>${esc(x.text)}${x.bis ? ` (bis ${esc(datum(x.bis))})` : ""}</li>`).join("")}</ul>
        <label class="schalter"><input type="checkbox" name="m-aufgaben-erledigen" data-mail="${id}" checked><span>offene Aufgaben dabei als erledigt abhaken</span></label>
        <div class="klein">Sonst bleiben sie unter „Zu tun“, bis du sie abhakst.</div>
        <div class="knoepfe"><button class="knopf klein" data-aktion="mail-erledigt" data-wert="ja" data-mail="${id}"><ha-icon icon="mdi:check"></ha-icon>Erledigt</button>${nein}</div></div>`;
    }
    return "";
  }

  /* Abmelden vom Newsletter: anklickbar nur, was die Integration geprüft hat (Absender echt, Link sauber, Claude: kein
     Spam). Ein-Klick schickt Home Assistant selbst; sonst öffnet der Link die Abmeldeseite bzw. das Mailprogramm. */
  _mailAbmeldenHtml(m) {
    const b = m.abmelden || {};
    if (!b.status) return "";
    const id = esc(m.id);
    if (b.status === "ok") {
      const knopf = b.art === "one_click"
        ? `<button class="knopf gross abmelden-knopf" data-aktion="mail-abmelden" data-mail="${id}"><ha-icon icon="mdi:bell-off-outline"></ha-icon>Jetzt abmelden</button>`
        : `<a class="knopf gross abmelden-knopf" href="${esc(b.url)}" target="_blank" rel="noopener noreferrer" referrerpolicy="no-referrer" data-abmelden-link="${id}"><ha-icon icon="${b.art === "mail" ? "mdi:email-arrow-right-outline" : "mdi:open-in-new"}"></ha-icon>${b.art === "mail" ? "Abmelde-Mail schreiben" : "Abmeldeseite öffnen"}</a>`;
      const satz = b.art === "one_click" ? "Ein Tipp genügt: Home Assistant schickt die Abmeldung direkt an den Absender – es öffnet sich keine Webseite."
        : b.art === "mail" ? "Öffnet dein Mailprogramm mit der fertigen Abmelde-Mail – du musst sie nur noch absenden."
          : `Öffnet die Abmeldeseite von ${b.domain} in einem neuen Fenster – dort falls nötig noch bestätigen.`;
      return `<div class="abmelden-box" data-anker="abmelden:${id}"><div class="ab-kopf"><ha-icon icon="mdi:bell-off-outline"></ha-icon><b>Vom Newsletter abmelden</b></div>
        ${b.text ? `<div class="klein orange-text">${esc(b.text)}</div>` : ""}<div class="knoepfe">${knopf}</div><div class="klein">${esc(satz)}</div>
        ${(b.geprueft || []).length ? `<ul class="geprueft">${b.geprueft.map((x) => `<li><ha-icon icon="mdi:check"></ha-icon>${esc(x)}</li>`).join("")}</ul>` : ""}</div>`;
    }
    if (b.status === "abgemeldet") return `<div class="hinweis-box gut"><ha-icon icon="mdi:bell-check-outline"></ha-icon><div><b>Abgemeldet</b> am ${esc(zeit(b.zeit))}${b.domain ? ` (${esc(b.domain)})` : ""}.<div class="klein">Kommt danach trotzdem noch Post von diesem Absender, steht das an der Mail. Die Mail selbst kannst du jetzt löschen oder als erledigt markieren.</div></div></div>`;
    if (b.status === "pruefen") return `<div class="hinweis-box akzent"><ha-icon icon="mdi:bell-off-outline"></ha-icon><div><b>Abmelde-Link gefunden</b><div class="klein">Claude prüft vorher, ob Absender und Link echt und ungefährlich sind – erst dann wird er hier anklickbar.${m.pruefen || m.wartet ? " Die Prüfung ist schon angefordert." : ""}</div><div class="knoepfe"><button class="knopf klein" data-aktion="mail-aktion" data-wert="pruefen_lassen" data-mail="${id}" data-pebs-ak data-pebs-ak-text="Wird angefordert …|Angefordert|Nicht angefordert"><ha-icon icon="mdi:robot-outline"></ha-icon>Jetzt prüfen lassen</button></div></div></div>`;
    if (b.status === "spam") return `<div class="hinweis-box fehler"><ha-icon icon="mdi:bell-cancel-outline"></ha-icon><div>${esc(b.text)}</div></div>`;
    return `<div class="hinweis-box warnung"><ha-icon icon="mdi:bell-cancel-outline"></ha-icon><div><b>Abmelden hier nicht empfohlen</b><div class="klein">${esc(b.text)}</div>${m.gmail_link && !m.gmail_grund ? `<div class="klein">Hast du den Newsletter wirklich bestellt, geht es auch in Gmail über „Abbestellen“ neben dem Absender.</div>` : ""}</div></div>`;
  }

  /* Wie diese Post aufhört (Claude: abstellen): bei Newslettern reicht „Abmelden“ oben; bei Konten, Apps und
     Websites die Einstellung beim Absender (Link nur auf dessen Domain); bei eigenen Geräten – NAS, FRITZ!Box, Home
     Assistant – der Weg dorthin mit Link zur Oberfläche. Persönliches und Pflichtpost: eine Zeile. */
  _mailAbstellenHtml(m) {
    const ab = m.abstellen || {};
    const id = esc(m.id);
    if (!ab.art) {
      if (ab.geprueft !== false || !m.auswertung || m.spam || m.phishing) return "";
      return `<div class="klein abstellen-zeile"><ha-icon icon="mdi:help-circle-outline"></ha-icon><span>Wie du solche Mails abstellst, hat Claude noch nicht ermittelt.${m.pruefen || m.wartet ? " Die Prüfung ist angefordert." : ` <button class="link" data-aktion="mail-aktion" data-wert="pruefen_lassen" data-mail="${id}" data-pebs-ak data-pebs-ak-text="Wird angefordert …|Angefordert|Nicht angefordert">Jetzt prüfen lassen</button>`}</span></div>`;
    }
    const grund = ab.grund ? ` – ${esc(ab.grund)}` : "";
    if (ab.art === "nicht_noetig") return `<div class="klein abstellen-zeile"><ha-icon icon="mdi:account-outline"></ha-icon><span>Nichts abzustellen${grund}.</span></div>`;
    if (ab.art === "nicht_moeglich") return `<div class="klein abstellen-zeile"><ha-icon icon="mdi:lock-outline"></ha-icon><span>Abstellen nicht möglich${grund}.</span></div>`;
    if (ab.art === "abmelden" && m.abmelden?.status) return `<div class="klein abstellen-zeile"><ha-icon icon="mdi:bell-off-outline"></ha-icon><span>Abstellen: über „Vom Newsletter abmelden“ oben${grund}.</span></div>`;
    let html = `<div class="abstellen-box" data-anker="abstellen:${id}"><div class="ab-kopf"><ha-icon icon="${ab.art === "geraet" ? "mdi:server-network" : "mdi:cog-outline"}"></ha-icon><b>Diese Mails abstellen</b></div>`;
    if (ab.quelle) html += `<div><b>${esc(ab.quelle)}</b>${ab.name ? ` · „${esc(ab.name)}“` : ""}</div>`;
    else if (ab.name) html += `<div><b>„${esc(ab.name)}“</b></div>`;
    if (ab.grund) html += `<div class="klein">${esc(ab.grund)}</div>`;
    if ((ab.schritte || []).length) html += `<ol class="ab-schritte">${ab.schritte.map((s) => `<li>${esc(s)}</li>`).join("")}</ol>`;
    const knoepfe = [];
    if (ab.geraet_link) knoepfe.push(`<a class="knopf klein" href="${esc(ab.geraet_link)}" target="_blank" rel="noopener"><ha-icon icon="mdi:open-in-new"></ha-icon>${esc(ab.geraet_name || "Gerät")} öffnen</a>`);
    if (ab.geraet_pfad) knoepfe.push(`<button class="knopf klein" data-aktion="ort" data-pfad="${esc(ab.geraet_pfad)}"><ha-icon icon="mdi:robot-outline"></ha-icon>Automatisierungen öffnen</button>`);
    if (ab.link) knoepfe.push(`<a class="knopf klein flach" href="${esc(ab.link)}" target="_blank" rel="noopener noreferrer" referrerpolicy="no-referrer"><ha-icon icon="mdi:open-in-new"></ha-icon>Einstellungen bei ${esc(ab.link_domain || "dem Absender")} öffnen</a>`);
    if (knoepfe.length) html += `<div class="knoepfe">${knoepfe.join("")}</div>`;
    if (ab.art === "geraet" && ab.geraet === "nas" && !ab.geraet_link) html += `<div class="klein">Mit der Synology-Integration in Home Assistant steht hier ein Link zu deiner NAS.</div>`;
    if (ab.geraet === "nas" && ab.app === "speicher_analysator" && ab.geraet_link && this._hass?.user?.is_admin) {
      const n = this._nas[m.id];
      html += n ? this._nasBerichteHtml(m, n) : `<div class="knoepfe"><button class="knopf klein flach" data-aktion="nas-berichte" data-mail="${id}"><ha-icon icon="mdi:file-chart-outline"></ha-icon>Bericht auf der NAS anzeigen und abschalten</button></div>`;
    }
    return html + `</div>`;
  }

  /* Berichte des Speicher-Analysators auf der NAS (über die Synology-Integration): der zur Mail passende zuerst, je
     Bericht E-Mail-Versand aus, Bericht aus bzw. wieder an, löschen – jeweils mit Rückfrage; danach liest der
     Assistent nach, ob die NAS es übernommen hat. */
  _nasBerichteHtml(m, n) {
    const mid = esc(m.id);
    if (n.laedt) return `<div class="klein"><ha-icon icon="mdi:timer-sand"></ha-icon> Frage die NAS …</div>`;
    if (n.fehler) return `<div class="klein rot">${esc(n.fehler)}</div><div class="knoepfe"><button class="knopf klein flach" data-aktion="nas-berichte" data-mail="${mid}"><ha-icon icon="mdi:refresh"></ha-icon>Noch einmal fragen</button></div>`;
    const liste = [...(n.liste || [])].sort((a, b) => (b.passt ? 1 : 0) - (a.passt ? 1 : 0));
    if (!liste.length) return `<div class="klein">Auf der NAS gibt es keine Berichte des Speicher-Analysators (mehr).</div>`;
    let html = `<div class="nas-berichte">`;
    for (const b of liste) {
      const daten = `data-id="${esc(b.id)}" data-mail="${mid}"`;
      html += `<div class="nas-bericht ${b.passt ? "passt" : ""}"><div><b>${esc(b.name)}</b>${b.passt ? ` <span class="chip akzent">passt zu dieser Mail</span>` : ""}</div>`;
      html += `<div class="klein">${b.an ? `läuft ${esc(b.zeitplan)}` : "ausgeschaltet"} · ${(b.mail || []).length ? `Mail an ${esc(b.mail.join(", "))}` : "verschickt keine Mail"}</div><div class="knoepfe">`;
      if ((b.mail || []).length) html += `<button class="knopf klein" data-aktion="nas-frage" data-wert="mail_aus" ${daten}><ha-icon icon="mdi:email-off-outline"></ha-icon>E-Mail-Versand aus</button>`;
      html += b.an ? `<button class="knopf klein flach" data-aktion="nas-frage" data-wert="aus" ${daten}><ha-icon icon="mdi:pause-circle-outline"></ha-icon>Bericht aus</button>`
        : `<button class="knopf klein flach" data-aktion="nas-frage" data-wert="an" ${daten}><ha-icon icon="mdi:play-circle-outline"></ha-icon>Wieder einschalten</button>`;
      html += `<button class="knopf klein flach rot" data-aktion="nas-frage" data-wert="loeschen" ${daten}><ha-icon icon="mdi:delete-outline"></ha-icon>Löschen</button></div>`;
      const f = this._nasFrage;
      if (f && f.mail === m.id && f.id === b.id) {
        const [frage, satz] = {
          mail_aus: [`E-Mail-Versand für „${esc(b.name)}“ ausschalten?`, `Der Bericht läuft weiter (${esc(b.zeitplan)}) und liegt wie bisher auf der NAS – es kommt nur keine Mail mehr.`],
          aus: [`Bericht „${esc(b.name)}“ ausschalten?`, "Er wird nicht mehr erstellt und nicht mehr verschickt. Wieder einschalten geht hier oder im Speicher-Analysator."],
          an: [`Bericht „${esc(b.name)}“ wieder einschalten?`, "Er läuft dann wieder nach seinem Zeitplan."],
          loeschen: [`Bericht „${esc(b.name)}“ auf der NAS löschen?`, "Das lässt sich nicht rückgängig machen; die bisher erstellten Berichte bleiben im Zielordner der NAS. Brauchst du ihn vielleicht noch: lieber nur ausschalten."],
        }[f.aktion] || ["", ""];
        html += `<div class="frage"><b>${frage}</b><div class="klein">${satz}</div><div class="knoepfe"><button class="knopf klein ${f.aktion === "loeschen" ? "rot-voll" : ""}" data-aktion="nas-ja" data-mail="${mid}">${f.aktion === "loeschen" ? "Löschen" : "Ja"}</button><button class="knopf klein flach" data-aktion="nas-nein" data-mail="${mid}">Abbrechen</button></div></div>`;
      }
      html += `</div>`;
    }
    return html + `</div>`;
  }

  /* Ähnliche Mails (gleicher Absender und gleicher Betreff – Zahlen und Datum egal – bzw. alle des Absenders): erst
     die Liste mit Datum, Betreff, Absender und Anzahl – aus der Liste und auf Wunsch die älteren, die nur noch in Gmail
     liegen –, einzelne abwählbar; dann die Aktion für alle angehakten, mit Rückfrage. */
  _mailAehnlicheHtml(m) {
    const id = esc(m.id);
    const s = this._aehnlich?.mail === m.id ? this._aehnlich : null;
    const pf = this._pf();
    let html = `<h4><ha-icon icon="mdi:email-multiple-outline"></ha-icon> Ähnliche Mails</h4>`;
    if (!s) return html + `<div class="klein">Dasselbe für alle Mails dieser Art – ablegen, erledigt, löschen, Spam, als Dokument: Erst siehst du die Liste mit Betreff, Absender, Datum und Anzahl${pf.gmail ? " – aus dem ganzen Gmail-Konto, nicht nur dem Posteingang" : ""}, dann führst du aus.</div><div class="knoepfe"><button class="knopf klein flach" data-aktion="aehnlich-suchen" data-mail="${id}"><ha-icon icon="mdi:magnify"></ha-icon>Ähnliche Mails suchen</button></div>`;
    html += `<div class="pchips">${[["betreff", "Gleicher Absender und Betreff"], ["muster", "Eigener Betreff mit *"], ["absender", "Alles von diesem Absender"]].map(([w, n]) => `<button class="pchip ${s.art === w ? "an" : ""}" data-aktion="aehnlich-art" data-wert="${w}" data-mail="${id}">${n}</button>`).join("")}</div>`;
    if (s.art === "muster") {
      html += `<div class="ablage-zeile"><input class="feld" name="aehnlich-muster" data-mail="${id}" value="${esc(s.muster ?? m.betreff ?? "")}" placeholder="Betreff, * für beliebigen Text" autocomplete="off" spellcheck="false"><button class="knopf klein" data-aktion="aehnlich-muster-suchen" data-mail="${id}"><ha-icon icon="mdi:magnify"></ha-icon>Suchen</button></div>`;
      html += `<div class="klein">Der Betreff dieser Mail steht schon drin – ändere ihn und setze <b>*</b> für Text, der sich ändern darf, z. B. „… Container * in Container Manager wurde unerwartet beendet“. Groß- und Kleinschreibung ist egal; gesucht wird beim selben Absender.</div>`;
    }
    if (pf.gmail) html += `<label class="schalter"><input type="checkbox" name="aehnlich-postfach" data-mail="${id}" ${s.postfach ? "checked" : ""}><span>im ganzen Gmail-Konto suchen – Posteingang, Archiv, alle Labels (ohne Papierkorb und Spam)</span></label>`;
    if (s.laedt) return html + `<div class="klein"><ha-icon icon="mdi:timer-sand"></ha-icon> Wird gesucht …</div>`;
    if (s.fehler) return html + `<div class="klein rot">${esc(s.fehler)}</div>`;
    if (!s.daten) return html;
    const d = s.daten || {};
    const liste = d.liste || [];
    const gmail = s.postfach ? d.postfach || [] : [];
    const an = (k) => !s.aus.has(k);
    const nL = liste.filter((x) => an(x.id)).length;
    const nG = gmail.filter((x) => an(`p${x.gm_msgid}`)).length;
    html += `<div class="aehnlich-zahl"><b>${nL + nG} ${nL + nG === 1 ? "Mail" : "Mails"}</b> ausgewählt – ${nL} in der Liste${s.postfach && pf.gmail ? `, ${nG} nur noch in Gmail` : ""}${d.postfach_mehr ? ` (es gibt weitere – höchstens ${d.max} auf einmal)` : ""}</div>`;
    if (s.art === "betreff") html += `<div class="klein">Absender ${esc(m.von_name ? `${m.von_name} <${m.von}>` : m.von)}, Betreff wie „${esc(m.betreff || "")}“ – Zahlen und Datum dürfen sich unterscheiden.</div>`;
    else if (s.art === "muster") html += `<div class="klein">Absender ${esc(m.von_name ? `${m.von_name} <${m.von}>` : m.von)}, Betreff passend zu „${esc(d.muster || s.muster || "")}“.</div>`;
    else if (pf.konto && String(m.von || "").toLowerCase() === String(pf.konto).toLowerCase()) html += `<div class="klein orange-text">Achtung: Der Absender ist deine eigene Adresse (z. B. weil die NAS über dein Gmail-Konto verschickt) – „Alles von diesem Absender“ trifft auch deine eigenen Mails. Lieber „Gleicher Absender und Betreff“.</div>`;
    if (d.postfach_fehler) html += `<div class="klein orange-text">${esc(d.postfach_fehler)}</div>`;
    const zeile = (k, x, nurGmail) => `<label class="aehnlich-zeile"><input type="checkbox" data-aehnlich="${esc(k)}" ${an(k) ? "checked" : ""}><span class="ae-datum">${esc(datum(x.datum))}</span><span class="ae-text"><span class="ae-betreff">${esc(x.betreff || "(ohne Betreff)")}</span><span class="ae-von">${esc(x.von || "")}${x.diese ? " · diese Mail" : ""}${nurGmail ? " · nur in Gmail" : ""}${x.erledigt ? " · erledigt" : ""}${x.nicht_in_gmail ? " · nicht mehr in Gmail" : ""}</span></span></label>`;
    html += `<div class="aehnlich-liste">${liste.map((x) => zeile(x.id, x, false)).join("")}${gmail.map((x) => zeile(`p${x.gm_msgid}`, x, true)).join("")}</div>`;
    const w = this._mailWahlVon(m);
    const label = (w.label || "").trim();
    const ziel = this._mailZiele().find((z) => z.wert === w.ziel);
    const knopf = (aktion, icon, text, klasse = "") => {
      const nurListe = aktion === "erledigt" || aktion === "uebernehmen";
      const aus = (nurListe ? !nL : !(nL + nG)) || (aktion === "ablegen" && !label);
      return `<button class="knopf klein ${klasse}" data-aktion="aehnlich-frage" data-wert="${aktion}" data-mail="${id}" ${aus ? "disabled" : ""}><ha-icon icon="${icon}"></ha-icon>${text}</button>`;
    };
    html += `<div class="knoepfe">${pf.gmail ? knopf("ablegen", "mdi:tag-arrow-right-outline", label ? `Alle unter „${esc(label)}“ ablegen` : "Alle ablegen – Label oben eintragen") : ""}${knopf("erledigt", "mdi:check", "Alle erledigt", "flach")}${knopf("uebernehmen", "mdi:file-move-outline", ziel && ziel.wert !== "dokument" ? `Alle an ${esc(ziel.name)}` : "Alle als Dokument", "flach")}${knopf("loeschen", "mdi:trash-can-outline", "Alle im Postfach löschen", "flach rot")}${knopf("spam", "mdi:alert-octagon-outline", "Alle in den Spam", "flach rot")}</div>`;
    if (s.frage) {
      const nurListe = s.frage === "erledigt" || s.frage === "uebernehmen";
      const n = nurListe ? nL : nL + nG;
      const was = {
        ablegen: `unter „${esc(label)}“ ablegen${w.archivieren ? " und aus dem Posteingang nehmen" : ""}`,
        erledigt: "als erledigt markieren – offene Aufgaben werden mit abgehakt",
        uebernehmen: `${ziel && ziel.wert !== "dokument" ? `an ${esc(ziel.name)} geben` : "als Dokument übernehmen"} – je Mail, was Claude vorschlägt, sonst die Dokument-Anhänge, sonst der Mailtext als PDF`,
        loeschen: "im Postfach löschen – in den Papierkorb, Gmail hebt sie dort 30 Tage auf",
        spam: "in den Spam-Ordner verschieben",
      }[s.frage];
      const rot = s.frage === "loeschen" || s.frage === "spam";
      html += `<div class="frage"><b>${n} ${n === 1 ? "Mail" : "Mails"} ${was}?</b>${nurListe && nG ? `<div class="klein">Nur die ${nL} in der Liste – die ${nG} nur in Gmail bleiben, wie sie sind.</div>` : ""}<div class="knoepfe"><button class="knopf klein ${rot ? "rot-voll" : ""}" data-aktion="aehnlich-ja" data-mail="${id}">Ja, bei ${n} ${n === 1 ? "Mail" : "Mails"}</button><button class="knopf klein flach" data-aktion="aehnlich-nein" data-mail="${id}">Abbrechen</button></div></div>`;
    }
    return html;
  }

  /* muster: eigener Betreff mit „*“ (art „muster“). Ohne muster bei art „muster“ nur das Feld zeigen, noch nicht suchen. */
  async _aehnlichLaden(mailId, art, postfach, muster = null) {
    this._aehnlich = { mail: mailId, art, postfach, muster, laedt: art !== "muster" || muster !== null, daten: null, fehler: "", aus: new Set(), frage: null };
    if (art === "muster" && muster === null) {
      this._aehnlich.muster = this._mailFinden(mailId)?.betreff || "";
      this._render();
      return;
    }
    this._render();
    let daten = null;
    let fehler = "";
    try {
      daten = await this._hass.callWS({ type: `${DOMAIN}/aehnliche`, mail: mailId, art, postfach, ...(art === "muster" ? { muster } : {}) });
      if (daten && daten.ok === false) { fehler = daten.fehler || "Nicht gesucht."; daten = null; }
    } catch (err) {
      fehler = `Nicht gesucht: ${err?.message || err}`;
    }
    const s = this._aehnlich;
    if (s?.mail !== mailId || s.art !== art || s.postfach !== postfach || (art === "muster" && s.muster !== muster)) return;
    Object.assign(s, { laedt: false, daten, fehler });
    this._render();
  }

  _mailZuordnenHtml(m) {
    const ziele = this._mailZiele();
    const w = this._mailWahlVon(m);
    let html = `<h4><ha-icon icon="mdi:share-variant-outline"></ha-icon> Zuordnen und als Dokument übernehmen</h4>`;
    for (const z of m.zuordnungen || []) {
      const ort = ziele.find((x) => x.wert === z.ziel)?.ort;
      html += `<div class="hinweis-box ${WEITER_KLASSE[z.status] || ""}"><ha-icon icon="${WEITER_ICON[z.status] || "mdi:share-circle"}"></ha-icon><div><b>${esc(z.name)}</b>${z.von === "regel" ? ` <span class="klein">(automatisch)</span>` : z.von === "claude" ? ` <span class="klein">(von Claude)</span>` : ""}<div>${esc(z.text)}</div>${ort && ["ok", "hinweis"].includes(z.status) ? `<div class="knoepfe"><button class="knopf klein flach" data-aktion="ort" data-pfad="${esc(ort.pfad)}"><ha-icon icon="mdi:arrow-right"></ha-icon>${esc(ort.titel)} öffnen</button></div>` : ""}</div></div>`;
    }
    if ((m.dokumente || []).length) html += `<div class="klein">Als Dokument: ${m.dokumente.map((d) => d.da ? `<button class="link" data-aktion="zeige" data-dok="${esc(d.id)}"><ha-icon icon="mdi:file-document-outline"></ha-icon>${esc(d.titel || d.name)}</button>` : esc(d.name)).join(" · ")}</div>`;
    const vorschlag = (m.ziel_vorschlag || [])[0];
    const optionen = ziele.map((z) => `<option value="${esc(z.wert)}" ${w.ziel === z.wert ? "selected" : ""}>${esc(z.name)}${z.wert === vorschlag ? " – Vorschlag von Claude" : ""}</option>`).join("");
    const mailZiel = ziele.find((z) => z.wert === w.ziel)?.mail;
    html += `<div class="m-form"><select data-pebs-az class="feld" name="m-ziel" data-mail="${esc(m.id)}">${optionen}</select>`;
    if (!mailZiel) {
      html += (m.anhaenge || []).map((x) => `<label class="schalter ${x.dokument ? "" : "aus"}"><input type="checkbox" name="m-anhang" data-mail="${esc(m.id)}" value="${x.nr}" ${w.anhaenge.has(x.nr) ? "checked" : ""} ${x.dokument ? "" : "disabled"}><span><ha-icon icon="mdi:paperclip"></ha-icon> ${esc(x.name)} <small>${groesse(x.groesse || 0)}${x.dokument ? "" : " – nicht als Dokument"}${(m.uebernehmen || []).includes(x.name) ? " – Vorschlag von Claude" : ""}</small></span></label>`).join("");
      html += `<label class="schalter"><input type="checkbox" name="m-pdf" data-mail="${esc(m.id)}" ${w.mail_pdf ? "checked" : ""}><span><ha-icon icon="mdi:file-pdf-box"></ha-icon> Mailtext als PDF${(m.uebernehmen || []).includes("mail") ? " <small>– Vorschlag von Claude</small>" : ""}</span></label>`;
      if (["geloescht", "weg"].includes(m.postfach_stand) && (m.anhaenge || []).length) html += `<div class="klein">Anhänge lassen sich nicht mehr übernehmen, da ${esc(m.gmail_grund)} – der Mailtext als PDF geht weiter.</div>`;
    }
    const knopf = mailZiel ? `An ${esc(ziele.find((z) => z.wert === w.ziel)?.name || "die Integration")} geben` : w.ziel === "dokument" ? "Als Dokument übernehmen" : "Übernehmen und weitergeben";
    html += `<div class="knoepfe"><button class="knopf klein" data-aktion="mail-zuordnen" data-mail="${esc(m.id)}"><ha-icon icon="${mailZiel ? "mdi:send" : "mdi:file-move-outline"}"></ha-icon>${knopf}</button></div>`;
    html += `<div class="klein">${mailZiel ? "Die Integration wertet die Mail selbst aus und meldet, was sie erkannt hat." : "Das Ausgewählte geht wie ein Upload nach Drive und Paperless, wird als Dokument ausgewertet und – mit Ziel – an die Integration weitergegeben."}</div></div>`;
    return html;
  }

  _mailAblageHtml(m) {
    if (!this._pf().gmail) return "";
    const ab = m.ablage || {};
    const w = this._mailWahlVon(m);
    let html = `<h4><ha-icon icon="mdi:tag-outline"></ha-icon> In Gmail ablegen</h4>`;
    if (ab.erledigt) return html + `<div class="hinweis-box gut"><ha-icon icon="mdi:tag-check-outline"></ha-icon><div>Abgelegt unter <b>${esc(ab.label)}</b> (${esc(zeit(ab.erledigt))})${ab.archiviert ? " und aus dem Posteingang genommen" : ""}.</div></div>`;
    if (m.postfach_stand && m.gmail_grund) return html + `<div class="klein">Ablegen geht nur, solange die Mail in Gmail liegt – hier nicht, da ${esc(m.gmail_grund)}.</div>`;
    // Label suchen: beim Tippen erscheinen die passenden vorhandenen Labels zum Antippen (wie beim Ordner eines Dokuments)
    html += `<div class="ablage-zeile"><input class="feld" name="m-label" data-mail="${esc(m.id)}" data-label-feld="${esc(m.id)}" value="${esc(w.label)}" placeholder="Label suchen oder neu, z. B. Finanzen/Versicherungen" autocomplete="off" spellcheck="false"><button class="knopf klein" data-aktion="mail-ablegen" data-mail="${esc(m.id)}"><ha-icon icon="mdi:tag-arrow-right-outline"></ha-icon>Ablegen</button></div>`;
    html += `<div class="ordner-info" data-label-info="${esc(m.id)}">${this._labelInfo(w.label, m.id)}</div>`;
    html += `<label class="schalter"><input type="checkbox" name="m-archiv" data-mail="${esc(m.id)}" ${w.archivieren ? "checked" : ""}><span>dabei aus dem Posteingang nehmen (archivieren)</span></label>`;
    if (ab.label) html += `<div class="klein">Vorschlag von Claude: ${esc(ab.label)}${ab.neu ? " (neues Label)" : ""}${ab.grund ? ` – ${esc(ab.grund)}` : ""}</div>`;
    if (ab.fehler) html += `<div class="klein rot">${esc(ab.fehler)}</div>`;
    return html;
  }

  _labelListe() { return this._mailListe?.labels || this._labels || []; }

  /* Unter dem Label-Feld: gibt es das Label schon? Passende vorhandene Labels zum Antippen – Wörter in beliebiger
     Reihenfolge, Groß- und Kleinschreibung egal; steht ein Label fest, seine Unterlabels. */
  _labelInfo(wert, mailId) {
    const labels = this._labelListe();
    if (!labels.length) return this._labels === null && !this._mailListe ? `<div class="klein">Labels werden geladen …</div>` : "";
    const rel = String(wert || "").trim().replace(/\\/g, "/").replace(/\/{2,}/g, "/").replace(/^\/+|\/+$/g, "");
    let html = "";
    if (rel) {
      const da = labels.some((x) => norm(x) === norm(rel));
      html += da ? `<div class="klein gruen">✓ Label ist vorhanden</div>` : `<div class="klein orange">Neues Label – wird beim Ablegen angelegt</div>`;
    }
    const treffer = this._ordnerTreffer(rel, labels);
    if (treffer.length) html += `<div class="ordner-treffer">${treffer.map((x) => `<button type="button" class="chip ordner-chip" data-label-wahl="${esc(x)}" data-mail="${esc(mailId)}"><ha-icon icon="mdi:tag-outline"></ha-icon>${esc(x)}</button>`).join("")}</div>`;
    else if (rel && !labels.some((x) => norm(x) === norm(rel))) html += `<div class="klein">Kein vorhandenes Label passt zu „${esc(rel)}“.</div>`;
    return html;
  }

  _labelInfoNeu(mailId) {
    if (mailId === "*auswahl") this._mSammelKnoepfeNeu(); // „Alle in dieser Auswahl bearbeiten“: „Alle ablegen“ frei?
    const r = this.shadowRoot;
    const feld = [...r.querySelectorAll("input[data-label-feld]")].find((x) => x.dataset.labelFeld === mailId);
    const ziel = [...r.querySelectorAll("[data-label-info]")].find((x) => x.dataset.labelInfo === mailId);
    if (!feld || !ziel) return;
    ziel.innerHTML = this._labelInfo(feld.value, mailId);
    this._labelChipsVerdrahten(ziel);
  }

  _labelChipsVerdrahten(wurzel) {
    wurzel.querySelectorAll("[data-label-wahl]").forEach((el) => {
      el.addEventListener("mousedown", (ev) => ev.preventDefault()); // das Feld behält die Schreibmarke
      el.addEventListener("click", (ev) => {
        ev.preventDefault();
        const id = el.dataset.mail;
        const feld = [...this.shadowRoot.querySelectorAll("input[data-label-feld]")].find((x) => x.dataset.labelFeld === id);
        if (!feld) return;
        feld.value = el.dataset.labelWahl;
        this._mailWahlVon(this._mailFinden(id) || { id }).label = feld.value;
        this._labelInfoNeu(id);
      });
    });
  }

  /* Labels holen, wenn die Mail-Liste noch nicht geladen ist (Mail aufgeklappt unter „Zu tun“). */
  async _labelsLaden() {
    if (this._mailListe?.labels || this._labels !== null || this._labelsLaedt || !this._hass) return;
    this._labelsLaedt = true;
    try {
      const r = await this._hass.callWS({ type: `${DOMAIN}/mails`, filter: "alle", anzahl: 1 });
      this._labels = r?.labels || [];
    } catch (_err) {
      this._labels = [];
    }
    this._labelsLaedt = false;
    this.shadowRoot.querySelectorAll("[data-label-info]").forEach((el) => this._labelInfoNeu(el.dataset.labelInfo));
  }

  /* Weitergeben (Kopieren, Teilen, Als Aufgabe) unter der Auswertung einer Mail. */
  _mailWg(m) {
    const a = m.auswertung || {};
    const h = a.handlung || {};
    const titel = this._titelVon(m);
    const stufe = { muss: "Du musst etwas tun", sollte: "Du solltest etwas tun", nein: "Nichts zu tun" }[h.stufe] || "";
    const aufgaben = (m.aufgaben || []).filter((x) => !x.geloescht).map((x) => `• ${x.text}${x.bis ? ` (bis ${datum(x.bis)})` : ""}${x.erledigt ? ` – ${STATUS_OHNE_TUN[x.status] ? STATUS_NAME[x.status] : "erledigt"}` : ""}`);
    const text = [
      `E-Mail von ${m.von_name ? `${m.von_name} <${m.von}>` : m.von} · ${zeit(m.datum)}\nBetreff: ${m.betreff}`,
      (m.vergleich || []).length ? `Vorher → nachher:\n${m.vergleich.map((v) => `• ${v.zeile}`).join("\n")}` : "",
      a.zusammenfassung, h.text ? `${stufe ? `${stufe}: ` : ""}${h.text}` : "",
      aufgaben.length ? `Aufgaben:\n${aufgaben.join("\n")}` : "",
      (a.eckdaten || []).length ? `Eckdaten:\n${a.eckdaten.map((x) => `• ${x.name}: ${x.wert}`).join("\n")}` : "",
      a.hinweis ? `Hinweis: ${a.hinweis}` : "",
    ].filter(Boolean).join("\n\n");
    const tun = ["muss", "sollte"].includes(h.stufe) && h.text && !["erledigt", "nein"].includes(m.handlung);
    return PebsWeitergeben.knoepfe(this, { id: `mail:${m.id}`, titel: `E-Mail: ${titel}`, aufgabe: tun ? `${titel}: ${h.text}` : titel, text, quelle: HERKUNFT, tags: ["E-Mails"], fragen: false });
  }

  /* Einstellungen: Postfach, wann Claude Mails auswertet, Anhänge, Aufbewahren. */
  _postfachHtml() {
    const pf = this._d?.postfach || {};
    const faecher = pf.postfaecher || [];
    let html = `<h4 data-anker="e:postfach"><ha-icon icon="mdi:email-sync-outline"></ha-icon> E-Mail-Postfach</h4>`;
    if (!faecher.length && !pf.an) return html + `<div class="klein">Dafür zuerst die IMAP-Integration einrichten (Einstellungen → Geräte &amp; Dienste → Integration hinzufügen → IMAP; bei Gmail mit App-Passwort). Ihr Zugang wird hier mitbenutzt.</div>`;
    html += `<select data-pebs-az class="feld" name="postfach"><option value="" ${pf.an ? "" : "selected"}>Aus – keine Mails</option>${faecher.map((f) => `<option value="${esc(f.wert)}" ${pf.quelle === f.wert ? "selected" : ""}>${esc(f.name)}</option>`).join("")}</select>`;
    if (!pf.an) return html + `<div class="klein">Der Assistent liest nur: Im Postfach wird nichts als gelesen markiert, verschoben oder gelöscht – außer du legst eine Mail per Knopf in Gmail ab, löschst sie oder verschiebst sie in den Spam-Ordner.</div>`;
    if (!pf.eintrag_da) html += `<div class="hinweis-box fehler"><ha-icon icon="mdi:alert-outline"></ha-icon><div>Die gewählte IMAP-Integration gibt es nicht mehr – bitte ein Postfach wählen.</div></div>`;
    html += `<div class="kacheln">
      <div class="kachel"><div class="k-titel">Zuletzt geprüft</div><div class="k-wert klein-wert">${esc(zeit(pf.zeit))}</div><div class="k-unter">alle 10 Minuten und bei jeder neuen Mail</div></div>
      <div class="kachel"><div class="k-titel">In der Liste</div><div class="k-wert">${pf.mails || 0}</div><div class="k-unter">${pf.mails_wartend || 0} warten auf Claude · ${pf.mails_neu || 0} ungesehen</div></div>
      <div class="kachel"><div class="k-titel">Mails ab</div><div class="k-wert klein-wert">${esc(datum(pf.ab))}</div><div class="k-unter">beim Einschalten die letzten 3 Tage</div></div>
    </div>`;
    if (pf.fehler) html += `<div class="hinweis-box fehler"><ha-icon icon="mdi:alert-outline"></ha-icon><div>${esc(pf.fehler)}</div></div>`;
    html += `<div class="knoepfe"><button class="knopf klein flach" data-aktion="mails-abrufen" data-pebs-ak data-pebs-ak-text="Wird abgerufen …|Abgerufen|Nicht abgerufen"><ha-icon icon="mdi:refresh"></ha-icon>Mails holen</button>
      <input class="feld kurz" type="date" name="mails-ab" title="Ältere Mails ab diesem Tag"><button class="knopf klein flach" data-aktion="mails-ab"><ha-icon icon="mdi:history"></ha-icon>Ältere Mails dazuholen</button></div>`;
    html += `<div class="unter-titel">Neue Mails von Claude auswerten lassen</div><div class="wahlen">${MAIL_CLAUDE.map(([k, n, t]) => `<button class="wahl ${pf.claude === k ? "an" : ""}" data-aktion="mail-claude" data-wert="${k}"><b>${n}</b><small>${t}</small></button>`).join("")}</div>
      <div class="klein">Nachts (22:00–06:30) startet kein eigener Lauf für Mails – der Lauf am Morgen übernimmt sie; steht ein geplanter Lauf in der nächsten Dreiviertelstunde an, warten sie auf ihn.${this._d?.sofort?.aktiv ? "" : " Ohne Token (unten) nur bei den geplanten Läufen."}</div>`;
    html += `<div class="unter-titel">Anhänge, die Claude als Dokument vorschlägt</div><div class="wahlen">${MAIL_UEBERNEHMEN.map(([k, n, t]) => `<button class="wahl ${pf.uebernehmen === k ? "an" : ""}" data-aktion="mail-uebernehmen-art" data-wert="${k}"><b>${n}</b><small>${t}</small></button>`).join("")}</div>`;
    html += `<div class="frage-zeile"><span class="klein">Mails ohne offene Aufgaben bleiben</span><select class="feld kurz" name="mail-aufbewahren">${(this._d?.einstellungen?.mail_aufbewahren_tage || [14, 30, 45, 90, 180]).map((t) => `<option value="${t}" ${Number(pf.aufbewahren) === t ? "selected" : ""}>${t} Tage</option>`).join("")}</select><span class="klein">in der Liste (Werbung 14 Tage).</span></div>`;
    const ziele = pf.ziele || [];
    if (ziele.length) html += `<div class="klein">Bekommen ihre Mails direkt: ${ziele.map((z) => `${z.da ? "✓" : "–"} <b>${esc(z.name)}</b>${z.da ? "" : " (nicht eingerichtet oder zu alt)"}`).join(" · ")}</div>`;
    return html;
  }

  // ------------------------------------------------------------------ Erklärungen

  /* Zugeklappte Erklärung; ob offen oder zu, bleibt beim Neuzeichnen erhalten. Leere Punkte (false, "") fallen weg. */
  _hilfe(key, titel, punkte, nachsatz = "") {
    if (!this._hilfeOffen) {
      this._hilfeOffen = new Set();
      const wurzel = this.shadowRoot || this;
      // Der Klick merkt den neuen Zustand sofort (falls gleich neu gezeichnet wird), „toggle“ gleicht danach ab.
      wurzel.addEventListener("click", (ev) => {
        const d = ev.target.closest?.("summary")?.parentElement;
        if (d?.dataset?.hilfe) { if (d.open) this._hilfeOffen.delete(d.dataset.hilfe); else this._hilfeOffen.add(d.dataset.hilfe); }
      }, true);
      wurzel.addEventListener("toggle", (ev) => {
        const d = ev.target;
        if (d?.dataset?.hilfe) { if (d.open) this._hilfeOffen.add(d.dataset.hilfe); else this._hilfeOffen.delete(d.dataset.hilfe); }
      }, true);
    }
    return `<details class="pebs-hilfe" data-hilfe="${key}" data-anker="hilfe:${key}"${this._hilfeOffen.has(key) ? " open" : ""}><summary><ha-icon icon="mdi:help-circle-outline"></ha-icon><span>${titel}</span><ha-icon class="pebs-hilfe-pfeil" icon="mdi:chevron-down"></ha-icon></summary><div class="pebs-hilfe-text"><ul>${punkte.filter(Boolean).map((p) => `<li>${p}</li>`).join("")}</ul>${nachsatz ? `<p>${nachsatz}</p>` : ""}</div></details>`;
  }

  _hilfeAllgemein() {
    const e = this._d?.einstellungen || {};
    const plan = (e.plan || []).join(" und ");
    return this._hilfe("allgemein", "Wichtig zu wissen", [
"<b>Volle Breite (neu in 1.108):</b> Die Karte nutzt die ganze Breite des Geräts – am Tablet und am Rechner ist so mehr Platz, etwa für einen vergrößerten Beleg. Der Knopf mit den zwei Pfeilen oben rechts (neben „Neu laden“) schaltet auf die schmale Ansicht (höchstens 1100 Pixel) und zurück; jedes Gerät merkt sich das für sich. Im Belegformular lässt sich außerdem die Mitte zwischen Beleg und Formular verschieben (Griff dazwischen ziehen, Doppeltipp stellt zurück).",
"<b>Belegformular (neu in 1.106):</b> Jeder Kassenbeleg (Bon, Quittung, Restaurant, Tanken) ist ein Formular, das du jederzeit von Hand ändern kannst: Belegdatum, Zahlungsvermerk, Absender, Gesamtsumme, MwSt., Netto, Brutto und jede Zeile mit Stück, Einzelpreis, Gesamtpreis, Bezeichnung und „Gehört zu“ (wohin sie in der Einkaufsauswertung zählt – tippen sucht, „… neu anlegen“ legt eine Kategorie an), dazu ein großes Feld für alles, was die Auswertung nicht braucht. Kann Claude alles zuordnen, schließt sich der Beleg von selbst ab. Sonst steht er unter „Zu tun“ › „Zu entscheiden“ › „Einkäufe: Beleg prüfen“ – zugeklappt mit der Liste, was fehlt; aufgeklappt der Beleg links bzw. oben, das Formular daneben, jede Zeile des Belegs an ihrem Platz (neu in 1.109) –, bis nichts mehr offen ist. Abgeschlossene änderst du im Dokument unter „Beleg bearbeiten“. Das Formular gibt es nur hier im Assistenten; die Werte liegen in peBs Einkäufe (ab 1.14.0).",
"<b>Belege und Paperless (neu in 1.106):</b> Ein Kassenbeleg bekommt in Paperless erst nach dem Abschließen seine Tags – aus den Zuordnungen seiner Zeilen (z. B. Lotto → „Lotto“, Tanken → „Auto“ und „Tanken Benzin“), fehlende Tags legt der Assistent an – und verlässt erst dann den Posteingang. Bis dahin lassen ihn auch „Paperless aufräumen“ und die geplante Aufgabe „Paperless – Tags vergeben“ in Ruhe, und das Dokument schließt sich hier nicht von selbst ab.",
"<b>Paperless räumt sich selbst auf (neu in 1.105):</b> Fehlt einem Dokument in Paperless etwas, ergänzt Claude es von selbst – Absender, Dokumenttyp, Tags, Titel. Nur was er nicht klären kann, wird eine Frage unter „Zu tun“ › „Paperless aufräumen“ und zählt dort orange mit. Der Tab „Paperless-Ordnung“ ist nur noch zum Ansehen: Zahlen, was gerade in Arbeit ist und die Liste der Importe. peBs Strom &amp; Wasser braucht es dafür nicht mehr.",
      "<b>Jeder Beleg ist ein Einkauf (neu in 1.105):</b> Nicht nur Kassenzettel aus Läden, auch Belege von Restaurant, Imbiss, Tankstelle, Eintritt oder Friseur gehen jetzt mit allen Zeilen an peBs Einkäufe. Tankbelege gehen zusätzlich wie bisher ans Fahrtenbuch. Online-Bestellungen und Rechnungen zum Überweisen bleiben draußen. Lange Bons werden bis 1000 Zeilen gelesen (vorher 200).",
      "<b>Paperless-Ordnung legt fehlende Tags selbst an (neu in 1.104):</b> Passt kein vorhandener Tag (z. B. für Lotto auf einem Kassenbon), legt der Assistent ihn an und setzt ihn gleich. Gibt es schon einen ähnlichen, fragt er vorher. „Rückgängig“ steht beim Auftrag unter „Zu tun“ › „Paperless aufräumen“ › „Erledigt“.",
      "<b>Was steht drauf? (neu in 1.103):</b> Bei Dokumenten ohne erkannten Text steht im aufgeklappten Eintrag das Bild und direkt darunter ein Feld für das, was du abliest – ein Zählerstand (geht an peBs Strom &amp; Wasser) oder freier Text. „Speichern und abhaken“ erledigt die Aufgabe, Claude wertet das Dokument mit deinen Angaben neu aus.",
      "<b>Nicht lesbare Bonzeilen (neu in 1.101):</b> Unter „Zu entscheiden“ steht bei jeder Zeile eines Kassenzettels, die Claude nicht lesen konnte, welche Zeile es ist („Zeile 3 von 5“), darunter das Bild genau dieser Zeile. Über „Zeile eintragen …“ gibst du Bezeichnung, Stückzahl, Einzelpreis und Kategorie ein. Vorher liest Claude den Bon einmal von selbst mit den Bildern nach.",
      "<b>Claude Chat-Archiv (neu in 1.100):</b> Claude sichert jeden Chat nach jeder Antwort im vollen Wortlaut – deine Nachricht und die Antwort. Lesen, durchsuchen, kopieren und löschen im Dashboard „Sonstiges“, Tab „Claude Chat-Archiv“; dazu je Chat eine Textdatei in Synology Drive (Ordner dort unter „Ordner in Synology Drive“ einstellbar). So kannst du Chatfenster gleich schließen. Ab 1.100.1 lesen alle Benutzer mit; löschen und den Ordner ändern nur Administratoren.",
      "<b>Verarbeitet und weitergeleitet an (neu in 1.85):</b> Jedes aufgeklappte Dokument listet untereinander auf, wo es überall angekommen ist – jede peBs-Integration mit dem Bereich dort (z. B. Gehaltsabrechnungen: Lohnsteuerbescheinigungen · 2025, der Vertrag in den Versicherungen, die Gruppe in der Kostenaufstellung), dazu Zahlungen, Steuer, Rezepte, Paperless und der Ordner in Drive. „Öffnen“ springt hin. So siehst du beim Kontrollieren der Importe gleich, ob alles richtig gelandet ist. Ist Claude unsicher, wohin ein Dokument gehört, wird nichts automatisch weitergeleitet: „Weiterleiten an …?“ steht dann im Dokument und unter „Zu tun“ und wartet auf dein Ja oder Nein.",
      this._hass?.services?.pebs_geraeteverwaltung && "<b>Als Gerät übernehmen (neu in 1.81):</b> Unter jedem ausgewerteten Dokument (z. B. Rechnung, Typenschild, Systembericht) legt der Knopf ein Gerät in peBs Geräteverwaltung an – mit Seriennummer, Modell, Kaufpreis usw. aus den Eckdaten und dem Dokument gleich dabei. Danach öffnet sich das Gerät dort zum Prüfen und Ergänzen. Gibt es das Gerät schon (gleiche Seriennummer), werden nur leere Felder gefüllt.",
      this._anbieter().length && `<b>Dubletten aus allen Integrationen (neu in 1.91):</b> Auch die anderen peBs-Integrationen prüfen ihre Einträge auf Doppeltes. Was sicher doppelt ist, sortieren sie selbst aus – oben unter „Zu tun“ steht dann nur eine Meldung mit „OK“ und „Doch keine – zurückholen“, keine Aufgabe. Ist es nicht sicher, steht unter „Zu entscheiden“ die Frage „Ist das doppelt?“, und direkt darunter siehst du beide Dokumente nebeneinander (am Handy untereinander).`,
      "<b>Nach einem Neustart (neu in 1.78):</b> Neu eingelesen wird erst, wenn Home Assistant fertig gestartet ist – ein paar Minuten danach ist alles aktuell. So hält das Einlesen den Start nicht auf.",
      `Was du hochlädst, landet in Synology Drive im Import-Ordner „${esc(ordnerName(e.import_ordner) || "HA Dokumentenimport")}“ und in Paperless-ngx (Texterkennung, Tag „HA-Import“). Mehrere Fotos werden auf Wunsch zu <b>einem</b> PDF, große Fotos vorher verkleinert.`,
      `Ausgewertet wird von einer geplanten Claude-Aufgabe: Was ist es, was steht drin und vor allem, ob du etwas tun <b>musst</b> oder <b>solltest</b> und bis wann. Mit Token (Einstellungen) startet sie gleich nach dem Hochladen, sonst beim nächsten geplanten Lauf${plan ? ` (${esc(plan)} Uhr)` : ""}.`,
      `Das Ergebnis geht zurück nach Paperless: Titel, Absender, Dokumenttyp, Datum, passende Tags und eine Notiz. Solange etwas zu tun ist, trägt das Dokument dort den Tag „${esc(e.erledigen_tag || "Zu erledigen")}“${e.bezahlt_tag ? `; ist die Zahlung einer Rechnung in peBs Kontoauszüge gefunden, den Tag „${esc(e.bezahlt_tag)}“` : ""}.`,
      e.kontoauszuege && `<b>Rechnungen</b> gleicht der Assistent selbst mit peBs Kontoauszüge ab – auch Lastschriften und Zahlungen mit Mahngebühr – und hakt sie ab. Was zu überweisen ist, steht im Reiter „Zahlungen“; unsichere Treffer zum Bestätigen auch unter „Zu tun“.`,
      this._hass?.services?.pebs_medikamente && `<b>Packungsfotos (neu in 1.76):</b> Lade Fotos von Medikamentenpackungen, Etiketten oder Strichcodes hoch – ab 1.77 auch von Nahrungsergänzung wie Vitaminen. Claude liest Name, Inhalt, Haltbarkeit, Charge, PZN und EAN (fehlt etwas, schlägt Claude die Nummer im Internet nach). Danach trägt das Foto „zu entscheiden“: „… zum Bestand buchen“, „Ändern“ oder „Als Artikel anlegen“ mit Person, Menge, Haltbarkeit und Einnahme. Mehrere Fotos derselben Packung (innerhalb einer Stunde) stehen als ein Eintrag da. Gebucht wird erst nach deiner Bestätigung; zurücknehmen geht 7 Tage lang in peBs Medikamente im Verlauf. Legst du dort einen Artikel nur mit PZN oder EAN an, füllt Claude den Rest über den Assistenten aus.<br><b>Woran Claude eine Packung erkennt:</b> am Produkt auf dem Bild, nicht an der Nummer – eine EAN steht auf fast jeder Ware. Lebensmittel, Kosmetik, Haushalt und Technik bleiben gewöhnliche Dokumente. Am sichersten ist ein Foto der Vorderseite mit dem Namen, dazu eines mit der Nummer.<br><b>Dexcom-Etiketten (neu in 1.102):</b> Das Etikett eines Dexcom-Sensors trägt sich von selbst bei dem Sensor ein, der bis zu 24 Stunden vor oder nach dem Foto gesetzt wurde (peBs Medikamente ab 1.16, Reiter „Sensoren“) – kein Artikel, der Bestand ändert sich nicht. Nur wenn kein Sensor passt, steht es unter „Zu entscheiden“.`,
      this._hass?.services?.pebs_laborwerte && `<b>Laborbefunde (neu in 1.74):</b> Ist ein Dokument ein Laborbefund – oder ein Arztbrief mit Laborwerten –, liest Claude bei der Auswertung jeden Wert mit Einheit, Referenzbereich und Datum der Abnahme. peBs Laborwerte zeigt daraus je Person den neuesten Stand jedes Werts (ein neuerer Wert ersetzt den alten); am Dokument springt der Chip „N Laborwerte“ dorthin. Für wen der Befund ist, kommt aus „Für“ – änderst du es hier, gilt es auch dort. Ist es unklar, steht der Befund unter „Zu entscheiden“.`,
      `<b>Bar bezahlt (neu in 1.71):</b> Steht in der Auswertung, dass bar bezahlt wurde – etwa „Zahlart: bar“ oder „Bar bezahlt“ –, gilt die Rechnung als bezahlt: Sie steht nie unter „Zu überweisen“, und der Assistent sucht keine Buchung dafür (kein „Buchung wird gesucht“, kein „Buchung fehlt“). Erkennt er es nicht, tippst du an der Zahlung auf <b>Bar bezahlt</b> – auch dann, wenn du sie schon als bezahlt markiert hast. Einzelheiten im Reiter Zahlungen unter „So funktioniert's“.`,
      e.kontoauszuege && `<b>Zahlungsreferenz (neu in 1.79):</b> Nennt eine Rechnung ihre Zahlungsreferenz (z. B. Amazon oben rechts), ordnet der Assistent die Abbuchung mit derselben Referenz selbst zu – auch wenn eine Abbuchung mehrere Rechnungen zusammen bezahlt. Einzelheiten im Reiter Zahlungen unter „So funktioniert's“.`,
      e.kontoauszuege && `<b>Nochmals suchen (neu in 1.67):</b> Steht eine Zahlung noch offen, obwohl sie raus ist, tippe an ihr auf „Nochmals suchen“ – im Reiter Zahlungen oder im Kasten „Zahlung“ des Dokuments. Der Assistent gleicht sofort ab und sucht für diese Rechnung weiter gefasst; was er findet, steht zum Bestätigen da. Findet er nichts, beendet „Keine Zahlung gefunden – trotzdem erledigt“ die Sache: abgehakt, archiviert, kein „Buchung fehlt“ mehr. Außerdem erkennt der Abgleich jetzt Zahlungen, deren Rechnungsnummer auch in einer Zahlung nach Mahnung oder einer Rückzahlung steht. Einzelheiten im Reiter Zahlungen unter „So funktioniert's“.`,
      `<b>Steuer (neu in 1.66):</b> Was für die Steuererklärung zählt, erkennt Claude bei der Auswertung und der Assistent sammelt es im Reiter „Steuer“ – je Jahr nach Bereichen mit Summen, mit dem Steuerjahr nach dem Tag der Abbuchung und den Bescheinigungen, die noch fehlen; in Paperless mit Tag „Steuer“ und Feld „Steuerjahr“. Vormerken musst du nichts mehr.`,
      `Der Assistent ist der <b>eine Posteingang</b> für die anderen peBs-Integrationen: Finanzguru-Exporte gehen direkt an peBs Kontoauszüge (nicht an Paperless und Claude), Tankbelege ans Fahrtenbuch, Unterlagen von Krankenkasse, Versicherungen und Strom &amp; Wasser an die passende Integration. Am Dokument steht, was daraus wurde.`,
      `<b>Alles mit „nichts zu tun“ auf einmal abschließen (neu in 1.65):</b> Oben in der Dokumentenliste steht, wie viele Dokumente „nichts zu tun“ tragen. „Alle abschließen …“ zeigt sie zum Prüfen und Abwählen und nimmt sie dann in einem Rutsch aus der Liste – sie stehen unter „Abgeschlossen“, „Rückgängig“ in der Meldung holt sie zurück. Was noch einen Blick braucht, etwa eine offene Zahlung oder eine neue Antwort von Claude, bleibt in der Liste. Einzelheiten im Reiter Dokumente unter „So funktioniert's“.`,
      e.kontoauszuege && `<b>Zahlungsaufgaben vermutlich erledigter Rechnungen (neu in 1.96):</b> Ist eine Rechnung älter als die erste Buchung in peBs Kontoauszüge und gilt als vermutlich erledigt, schließt der Abgleich ihre offenen Zahlungsaufgaben selbst als „hat sich erledigt“ ab – Notiz „Automatisch: vermutlich erledigt …“. Sie stehen dann nicht mehr unter „Zu tun“. Öffnest oder änderst du eine, gehört sie dir: Sie bekommt ihre alte Notiz zurück und wird nie wieder von selbst abgeschlossen. Einzelheiten im Reiter Zahlungen unter „So funktioniert's“.`,
      e.kontoauszuege && `<b>Rechnungen älter als die Kontoauszüge (neu in 1.64):</b> Liegt eine Rechnung vor der ersten Buchung in peBs Kontoauszüge – etwa aus dem Altbestand –, kann ihre Zahlung dort nicht stehen. Ohne gefundene Zahlung gilt sie als vermutlich erledigt („Zahlungsdatensätze erst nach dem Rechnungsdatum vorhanden“) und steht im Reiter Zahlungen nicht unter „Zu überweisen“, sondern zugeklappt ganz unten. Gesucht wird jetzt in allen Kontoauszügen, nicht mehr nur in den letzten drei Jahren. Einzelheiten im Reiter Zahlungen unter „So funktioniert's“.`,
      e.kontoauszuege && `<b>Rechnung an der Zahlung ansehen (neu in 1.62):</b> Im Reiter Zahlungen ist der blaue Chip, der sagt, woher eine Zahlung kommt (etwa „Rechnung vom …“ oder „E-Mail“), ein Knopf: Antippen zeigt das Dokument bzw. den Text der Mail direkt darunter – vor allem, um bei „Zahlung gefunden? Bitte bestätigen“ nachzusehen, bevor du „Ja, das ist die Zahlung“ oder „Nein“ tippst. Im aufgeklappten Dokument geht das mit „Dokument hier anzeigen“ im Kasten „Mögliche Zahlung gefunden“. Einzelheiten im Reiter Zahlungen unter „So funktioniert's“.`,
      `<b>Termine im Kalender (neu in 1.60):</b> Fragst du Claude in einer Rückfrage nach einem Termin – etwa „Prüf im Kalender, ob der Termin schon verlegt ist“ oder „Verschieb den Termin auf den 23.02. um 16:30“ –, sieht Claude in deinen Google-Kalendern nach (über die Google-Integration von Home Assistant) und verschiebt den Termin, wenn du ausdrücklich darum bittest. Unter der Antwort steht dann „Termin verschoben: … von … auf …“ bzw. „Termin geprüft: steht schon auf …“ mit einem Link in Google Kalender und <b>Rückgängig</b>. Gehört eine Aufgabe dazu – etwa „Termin im Kalender verlegen“ –, hakt Claude sie gleich ab; Rückgängig öffnet sie wieder. Verschoben werden nur einzelne eigene Termine ohne Gäste, nie Serientermine oder Einladungen anderer, und niemand bekommt eine Nachricht. Angelegt oder gelöscht wird nichts. Welche Kalender Claude sehen darf, stellst du unter Einstellungen › „Termine im Kalender“ ein.`,
      `<b>Tankbeleg erkannt, aber keiner? (neu in 1.57.1):</b> Das Fahrtenbuch sieht sich jedes Dokument selbst an. Hält es eines für einen Tankbeleg, das laut Claudes Auswertung keiner ist, sieht der Assistent nach der Auswertung im Fahrtenbuch nach – ist der Vorschlag dort verworfen, verschwindet „Tankbeleg erkannt“ auch am Dokument. Seit Fahrtenbuch 1.13.1 zählen Lohnabrechnungen (Faktor 1,000) und Kassenbons mit „kg x €/kg“ dort ohnehin nicht mehr als Tankbeleg.`,
      `<b>Ältere Tankbelege (neu in 1.57.2):</b> Erkennt Claude einen Tankbeleg, der nicht gerade erst nach Paperless kam – etwa beim Durchsehen des Altbestands –, gibt der Assistent genau dieses Dokument ans Fahrtenbuch. Gehört er zu einer Tankung, die dort schon steht, hängt das Fahrtenbuch ihn an (oder meldet, dass sie schon einen Beleg hat); ist er älter als 60 Tage und keine Tankung passt, schlägt es keine neue vor. „Hat den Beleg in Paperless nicht gefunden“ samt Aufgabe gibt es dafür nicht mehr.`,
      `<b>Zuklappen oben und unten (neu in 1.58.2):</b> Jeder offene Bereich lässt sich zweimal zuklappen – oben über den Balken und rechtsbündig am Ende des Bereichs. Bei langen Listen musst du also nicht zurück nach oben; danach steht der zugeklappte Balken oben im Bild und der nächste Bereich gleich darunter. Das gilt für die Bereiche unter „Zu entscheiden“, „Erledigt …“ und „Beantwortete Rückfragen …“ unter „Zu tun“, die zugeklappten Gruppen im Reiter Zahlungen und „Eingelöst“ bei den Rezepten.`,
      `<b>Zuklappen oben, Sprünge an den Anfang (neu in 1.58.1):</b> In den Bereichen unter „Zu entscheiden“ (etwa „Kosten zuordnen“) steht rechts im Balken, was ein Tipp tut: „zuklappen“ bzw. „aufklappen“ – „N Einträge anzeigen“ unter einem zugeklappten Bereich gibt es nicht mehr. „Hier: … zu entscheiden · … Rückfragen · … Aufgaben“ oben im Reiter Zu tun springt jetzt so, dass der Balken direkt unter der Kopfleiste steht (vorher stand er ganz unten am Bildrand); die Balken der Bereiche tragen ihre Zahl. Hinweise wie „mögliche Zahlung gefunden – bitte bestätigen“ stehen über „Zu entscheiden“ statt zwischen zwei Bereichen.`,
      `<b>Balken über den Bereichen (neu in 1.58):</b> Jede Überschrift steht auf einem farbigen Balken, damit du die Bereiche schneller findest. Unter „Zu tun“ haben die vier Bereiche – Zu entscheiden, Rückfragen an Claude, Rezepte einlösen und Aufgaben (jetzt mit eigener Überschrift) – einen kräftigen Balken mit Streifen links, die Gruppen darin (etwa „Kosten zuordnen“ oder „Nächste 7 Tage“) einen helleren. Rot hinterlegt sind „Überfällig“ und „Buchung fehlt“, grün neue Antworten von Claude, grau Erledigtes und Archiviertes. Zugeklappte Bereiche wie „Erledigt …“ oder „Bezahlt &amp; archiviert“ sind ebenfalls Balken – der Pfeil rechts klappt auf. Genauso in den Reitern Zahlungen, Rezepte und Einstellungen und im aufgeklappten Dokument bzw. in der Mail.`,
      this._beob()?.an && `Dateien kannst du auch direkt in Drive in den Import-Ordner „${esc(ordnerName(e.import_ordner))}“ legen – importiert wird ${this._beob().ruhe_min || 5} Minuten nach der letzten Änderung, ein Unterordner wird <b>ein</b> Dokument. Ordner mit „_“ vorne (z. B. „_Unsortiert“) bleiben liegen.`,
      `<b>E-Mails</b> (Reiter „E-Mails“): ${this._d?.postfach?.an ? `Alle eingehenden Mails von ${esc(this._d.postfach.konto || "deinem Postfach")} stehen dort – alle 10 Minuten und bei jeder neuen Mail geholt, nur gelesen.` : "Mit einem Postfach (Einstellungen › E-Mail-Postfach) stehen dort alle eingehenden Mails."} Claude wertet jede aus (was ist es, musst oder solltest du etwas tun – die Aufgaben stehen unter „Zu tun“), schlägt ein Gmail-Label zum Ablegen vor und sagt, welche Anhänge als Dokument nach Paperless gehören und zu welcher peBs-Integration die Mail passt. Mails von Dexcom und DHL-Mails zu Dexcom-Sendungen gehen gleich an peBs Dexcom Sensorbestand – dessen Knopf „Mails holen“ fragt jetzt hier nach.`,
      `Die Hochladen-Knöpfe anderer peBs-Karten (z. B. „+ Tanken“ im Fahrtenbuch, Krankenkasse, ab Versicherungen & Verträge 1.24 „Dokument hochladen“ bei „Bezahlt, aber kein Vertrag“) springen hierher; oben steht dann, wofür hochgeladen wird, und ein Link zurück – den behält auch das Dokument. Was von Versicherungen kommt, geht nach dem Hochladen direkt dorthin.`,
      this._anbieter().length && `Was andere peBs-Integrationen von dir wissen wollen – etwa Tankbelege ohne Tankung oder Tankzahlungen laut Konto ohne Eintrag –, steht unter „Zu tun“ › „Zu entscheiden“: eintragen oder verwerfen, gleich hier.`,
      `<b>Altbestand einmal durchsehen (neu in 1.56):</b> Unter Einstellungen › „Altbestand in Paperless einmal durchsehen“ startest du eine einmalige Durchsicht von allem, was schon in Paperless lag, bevor es den Assistenten gab. Claude wertet jedes Dokument aus wie ein neu angekommenes – Aufgaben unter „Zu tun“, Weitergabe (z. B. Kassenzettel an peBs Einkäufe, Versicherungsunterlagen an peBs Versicherungen &amp; Verträge, Krankmeldungen an die Krankenkasse) und Titel, Absender, Typ, Datum, Tags und Notiz in Paperless. Die Dateien bleiben nur in Paperless, es gibt keine Kopie nach Drive und keinen Ablagevorschlag; in der Liste stehen sie „von Paperless (Altbestand)“. Es geht in Schüben zu 15 (so viele schafft ein Claude-Lauf), frühestens alle 3,5 Stunden – etwa 100 am Tag; neue Dokumente kommen immer zuerst dran. Anhalten, Fortsetzen, „Nächster Schub jetzt“ und Abbrechen gehen dort jederzeit. Die bisherigen Angaben in Paperless merkt sich der Assistent – zurücksetzen lassen sie sich über den Dienst „altbestand“ (zuruecksetzen).`,
      `<b>Zahlungen einzeln zählen (neu in 1.99):</b> Für den Reiter „Zahlungen“ schaltest du jeden Bereich für sich ein oder aus – „Zu überweisen“, „Ohne Buchung“, „Lastschriften &amp; Gutschriften“, dazu „Bitte bestätigen“ und „Buchung fehlt“. Die Schalter stehen im Balken über dieser Karte, sobald der Reiter „Zahlungen“ offen ist.`,
      `<b>Was links im Menü mitzählt (neu in 1.86):</b> Neben „Zu tun“ zählen jetzt auch „Zahlungen“, „E-Mails“, „Dokumente“ und „Rezepte“ links im Menü und oben am Tab mit. Im Balken über dieser Karte schaltest du das für jeden Reiter ein oder aus; „Alle“ zeigt alle Reiter auf einmal. Orange zählt mit, grau nicht. „Steuer“ hat keine offenen Punkte und zählt deshalb nicht.`,
      `<b>Oben und unten (neu in 1.53):</b> Die Zeile unter „peBs Assistent“ nennt nur noch, was dringend ist oder in keinem Reiter steht – nächste Frist, neue Antworten von Claude, fehlende Buchungen, Rezepte, was gerade verarbeitet wird, nächster Lauf. Wie viel es wo zu tun gibt, steht als Zahl an den <b>Reitern</b> darunter (mit der Maus darüber die Aufteilung); oben im Reiter „Zu tun“ steht, woraus die Zahl besteht – zu entscheiden, Rückfragen, Aufgaben (neu) – zum Hinspringen.`,
      this._anbieter().length && `<b>Beleg suchen (neu in 1.53):</b> Zahlungen ohne Datei unter „Zu entscheiden“ (z. B. bei „Kosten zuordnen“) haben den Knopf „Beleg suchen“: Der Assistent sucht in Paperless nach dem Betrag und Nummern aus dem Buchungstext und zeigt die Treffer zum Ansehen.`,
      this._anbieter().length && `<b>Datei beim Entscheiden (neu in 1.52):</b> Gehört zu einem Eintrag unter „Zu entscheiden“ eine Datei – Kassenzettel, Gehaltsabrechnung, Tankbeleg, Sprachnachricht –, zeigt „Dokument anzeigen“ sie gleich im Eintrag (mit offenem Formular steht sie über den Feldern). Einzelheiten im Reiter Zu tun unter „So funktioniert's“.`,
      this._anbieter().length && `<b>„Zu entscheiden“ übersichtlicher (neu in 1.46):</b> Bereiche mit mehr als ${ENT_ZU_AB} Einträgen sind zugeklappt (Kopf antippen), und jeder Eintrag zeigt seine Details – etwa die einzelnen Zahlungen mit Betrag und Verwendungszweck, mit Knöpfen je Zahlung. Einzelheiten im Reiter Zu tun unter „So funktioniert's“.`,
      e.textebene !== false && `<b>Scans ohne Text (neu in 1.49):</b> Hat ein PDF Seiten ohne Text – etwa ein Scan, den die Scan-App verschickt hat, bevor ihre Texterkennung fertig war, oder Fotos, die zu einem PDF zusammengefügt wurden –, ersetzt der Assistent die Datei in Drive durch die Fassung aus Paperless mit dessen Texterkennung. Dann kannst du auch in Drive darin suchen und Text markieren; das Original bleibt in Paperless. Am Dokument steht unter „Ablage &amp; Abschluss“, was daraus wurde. Für Claudes Auswertung braucht es das nicht – die liest ohnehin den Text aus Paperless.`,
      `<b>Werte lesen (neu in 1.48):</b> Konnte die Texterkennung in Paperless die Zahlen eines Scans nicht lesen – etwa bei Gehaltsabrechnungen –, gibt die betroffene peBs-Integration das Dokument hierher. Die Claude-Aufgabe sieht sich die Seiten dann als Bilder an (ausgeblendete Entitäten „Seite zum Lesen 1–6“, belegt nur, solange sie liest) und gibt die Werte als Vorschlag zurück – bestätigen oder ändern tust du sie in der Integration bzw. unter „Zu entscheiden“. Diese Aufträge stehen nicht unter „Rückfragen an Claude“.`,
      this._hass?.services?.pebs_kostenaufstellung && `<b>Kostenaufstellung (neu in 1.45):</b> Claude ordnet Rechnungen und Belege mit Betrag bei der Auswertung einer Gruppe der peBs Kostenaufstellung zu (z. B. „Kombi · Reifen &amp; Radwechsel“) – der Chip am Dokument zeigt das und springt dorthin. Was unklar bleibt, etwa Leasing oder Kfz-Versicherung bei zwei Autos, steht unter „Zu entscheiden“ › „Kosten zuordnen“: Vorschlag antippen, „Andere Gruppe …“ oder „Zählt nicht mit“ – Zahlungen eines Vertrags stehen zusammen, die Wahl gilt für alle.`,
      `<b>Ablage &amp; Abschluss</b> unten in jedem Dokument zeigt den Ablauf bis zum Schluss: einsortieren (Ordner und Name), abschließen – dann steht es nur noch unter „Abgeschlossen“, mit Auswertung und Antworten – oder rückgängig machen. Einzelheiten im Reiter Dokumente unter „So funktioniert's“.`,
      `<b>Neues unter „Zu tun“ finden (neu in 1.43):</b> Über der Liste schaltest du zwischen „Nach Frist“ und „Neueste zuerst“ um; welche beim Öffnen kommt, legst du mit „Als Standard“ oder unter Einstellungen fest. Was seit deinem letzten Blick auf die Liste dazukam, trägt ein blaues <b>neu</b> – wie viele, steht auch oben im Reiter („12 Aufgaben (3 neu)“). Einzelheiten im Reiter Zu tun unter „So funktioniert's“.`,
      `<b>Zahlungen (neu in 1.42):</b> Der Reiter „Zahlungen“ zeigt alles, was zu überweisen ist – aus Dokumenten und E-Mails, mit Summe, Fälligkeit und Verwendungszweck zum Kopieren. „Als bezahlt markieren“ hakt ab und archiviert (Dokument abgeschlossen, Mail erledigt, in Paperless „${esc(e.bezahlt_tag || "Bezahlt")}“); der Abgleich mit peBs Kontoauszüge sucht die Überweisung trotzdem und meldet, wenn sie eine Woche später nicht da ist. Findet er eine Zahlung selbst, ist sie ohne dein Zutun bezahlt und archiviert – Bezahltes von vorher wurde beim Update einmal so abgelegt. Im Dashboard Finanzen steht derselbe Reiter als „Zu überweisen“ (Karte „peBs Zahlungen“). Einzelheiten im Reiter unter „So funktioniert's“.`,
      `<b>E-Rezepte (neu in 1.38):</b> Der Reiter „Rezepte“ ist deine Rezeptliste mit dem Tag, bis zu dem jedes Rezept gilt. Screenshots der E-Rezept-App und Rezeptausdrucke erkennt Claude bei der Auswertung; aus der E-Rezept-App kannst du Rezepte auch über „Teilen“ → Home Assistant schicken (ohne Zugangscode) oder sie von Hand eintragen. Fehlt das Ablaufdatum, rechnet der Assistent (Kassenrezept 28 Tage, Privatrezept 3 Monate). Eingelöst im Reiter oder die Aufgabe „Rezept einlösen“ abgehakt – das andere zieht mit. Einzelheiten im Reiter Rezepte unter „So funktioniert's“.`,
      `<b>Beitragsdifferenz gleich mit (neu in 1.37):</b> Ändert ein Schreiben einen Beitrag, Preis oder Abschlag und nennt den alten Betrag nicht, sucht Claude ihn schon bei der Auswertung selbst – zuerst in früheren Schreiben zum selben Vertrag in Paperless, sonst in den Kontoauszügen (bei Beiträgen über den Arbeitgeber auch in der letzten Gehaltsabrechnung). Vorher → nachher steht dann gleich oben im Dokument, ohne Rückfrage. Findet Claude nichts Sicheres, steht unter „Hinweis“, wo gesucht wurde.`,
      `<b>Direkt in Paperless (neu in 1.35):</b> Kommt ein Dokument ohne den Assistenten in Paperless an – etwa aus einer Scan-App, die direkt nach Paperless hochlädt, über die Mail-Regel von Paperless oder in Paperless selbst hochgeladen –, übernimmt der Assistent es innerhalb von 2 Minuten in die Liste: Kopie in den Import-Ordner in Drive, Auswertung durch Claude (mit Token gleich), Aufgaben unter „Zu tun“, Weitergabe und Einsortieren wie bei jedem anderen Dokument. Erkannt wird es daran, dass ihm der Tag „${esc(e.import_tag || "HA-Import")}“ fehlt. <b>Seit 1.36</b> trägt er die Auswertung auch bei diesen Dokumenten in Paperless ein – Titel, Absender, Dokumenttyp, Datum, Tags (dann auch „${esc(e.import_tag || "HA-Import")}“) und eine Notiz –, genau wie bei allem, was über ihn kommt; „Auch in Paperless löschen“ beim Entfernen gilt dann ebenfalls. Abschalten und den Stand siehst du unter Einstellungen › „Dokumente, die direkt in Paperless ankommen“.`,
      `<b>Paperless aufräumen (neu in 1.33):</b> Gibst du Claude einen Befund wie „Ohne Korrespondent“ – etwa aus peBs Paperless-Ordnung über „Teilen“ –, liest Claude die betroffenen Dokumente über den Assistenten (Titel, Dateiname, Anfang des Textes) und trägt Korrespondent bzw. Dokumenttyp ein: vorhandene Namen zuerst, neue mit „Automatisch“, damit Paperless künftige Dokumente selbst erkennt. Schon Eingetragenes bleibt, wo du nichts anderes sagst; unsichere Dokumente lässt Claude offen und nennt sie dir. Jede Änderung lässt sich zurücknehmen – sie steht auch im Verlauf des Dokuments in Paperless. Nur für Administratoren; die geplante Aufgabe nutzt das nicht.`,
      `<b>Sprechende Titel (neu in 1.34):</b> Beim Befund „Titel sieht aus wie ein Dateiname“ (z. B. „Screenshot_…“, „PXL_…“, „2026-06-09 20-31“) liest Claude jedes Dokument und gibt ihm einen Titel aus Absender, Art und Zeitraum – etwa „Stadtwerke Jahresabrechnung Strom 2025“ –, je Dokument einen eigenen (Dienst „paperless_titel“). Claude nennt dir die alten Titel; zurückändern geht jederzeit. Neue Dokumente brauchen das nicht: Ihren Titel setzt Claude schon bei der Auswertung. Auch das nur für Administratoren und nicht in der geplanten Aufgabe.`,
      `<b>Alles in den gemeinsamen Bereich (neu in 1.32):</b> Gibt es einen gemeinsamen Bereich, schlägt Claude jedes Dokument dafür vor – Haushalt, Familie und Gesundheit ebenso wie Arbeit und Beruf, Fotos, Technik, Wissen und Hobbys. In die eigene Ablage kommt nur, was dort einen passenden Ordner hat und im gemeinsamen Bereich keinen. Liegt der Import-Ordner im gemeinsamen Bereich, können alle mit Zugriff Dateien hineinlegen.`,
      `<b>Pfade bleiben aktuell (neu in 1.31):</b> Verschiebt peBs Ordnerstruktur Dateien – Auflösen, Umbenennen/Verschieben, in den anderen Bereich, Rückgängig –, meldet sie die neuen Wege hierher, und die Dokumente zeigen auf den neuen Ort (Dienst „pfade_umziehen“). Verschoben wird dabei nichts.`,
      `Liegt eine Datei schon in Paperless, wird das vorhandene Dokument ausgewertet – dort wird dann nichts geändert.`,
      `Der Dokumenttext geht zur Auswertung an Claude. Konto-, Steuer-, Versicherten- und Ausweisnummern bleiben aus den Eckdaten heraus, IBANs werden unkenntlich gemacht.`,
      `<b>Weitergeben:</b> Unter der Auswertung jedes Dokuments und unter jeder Antwort von Claude stehen <b>Kopieren</b>, <b>Teilen</b> (an eine App, z. B. WhatsApp oder E-Mail – in der Android-App von Home Assistant erscheint „Teilen mit …“, dort „Nur einmal“ wählen) und <b>Als Aufgabe</b> (Formular „Neue Aufgabe“ von peBs Familienaufgaben, vorausgefüllt über dieser Seite, Tag #Dokumente). Einzelheiten unter „So funktioniert's“ im Reiter Dokumente.`,
      `<b>Claude fragen</b> in den anderen peBs-Karten (unter Buchungen, Hinweisen, Fristen …): Die Frage kommt samt Text des Eintrags hierher und wird von derselben Claude-Aufgabe beantwortet – mit Token sofort, sonst beim nächsten Lauf. Claude kann dabei in peBs Kontoauszüge, Paperless und deinen Google-Kalendern nachsehen (nur lesen – Termine verschiebt Claude nur, wenn du darum bittest). Die Antwort steht dort unter dem Eintrag und hier unter „Zu tun“.`,
      `<b>Antworten und abhaken lassen</b> (neu in 1.68): In den anderen peBs-Karten steht unter der letzten Antwort von Claude <b>Antworten</b> – das Feld öffnet sich gleich dort, die Antwort geht als weitere Frage zum selben Eintrag, und Claude sieht dazu seine Antwort. Schreibst du bei einem Eintrag, den man abhaken kann (z. B. einem offenen Hinweis in peBs Kontoauszüge), dass er für dich erledigt oder in Ordnung ist, hakt Claude ihn dort ab – du drückst nichts mehr, weder dort noch hier. Unter der Antwort steht dann „Von Claude abgehakt: …“ mit <b>Rückgängig</b>, und die Rückfrage gilt als gelesen (unter „Zu tun“ bleibt nichts). Bei einer Frage oder Zweifeln hakt Claude nichts ab. Die Karte muss das können (peBs Kontoauszüge ab 1.33.0); sonst steht dort, warum nicht.`,
      `<b>Doppel wirklich löschen (neu in 1.100.2):</b> „Übernehmen“ bei möglichen Doppeln in der Paperless-Ordnung löscht jetzt auch Kopien, die hier in der Liste stehen (seit dem Durchsehen des Altbestands fast alle): Die Kopie kommt in den Papierkorb von Paperless, ihr Eintrag hier geht mit, die Datei in Synology Drive bleibt liegen. „Rückgängig“ holt beides zurück. Kopien mit offenen Aufgaben, offener Rückfrage, von dir markierter Zahlung oder Archivnummer bleiben – der Vorschlag bleibt dann offen und nennt den Grund, statt mit ✓ zu verschwinden.`,
      `<b>Neu in 1.39 – Paperless aufräumen lassen:</b> In der Karte <b>Paperless-Ordnung</b> (peBs Strom &amp; Wasser) hat jeder passende Befund einen Knopf, mit dem Claude die Arbeit erledigt – Tags vergeben, Korrespondenten oder Dokumenttypen zuordnen, sprechende Titel, Datum prüfen, Posteingang abarbeiten, mögliche Doppel prüfen. Das kommt als Auftrag hierher (je 20 Dokumente ein Teil, unter „Zu tun“ › „Rückfragen an Claude“) und wird von derselben Claude-Aufgabe erledigt. Claude entscheidet nur; eintragen tut der Assistent selbst und geprüft: nur Dokumente des Auftrags, vorhandene Namen (neue Korrespondenten mit „Automatisch“), Tags nur dazu, nichts überschreiben, Posteingangs- und Sondertags nie. Neue Tags oder Dokumenttypen und das Löschen von Doppeln schlägt Claude nur vor – umgesetzt wird erst mit „Übernehmen“ in der Paperless-Ordnung (Doppel kommen in den Papierkorb von Paperless, vorher gehen Tags, Notizen und fehlende Angaben ans behaltene Dokument; mit Archivnummer oder vom Assistenten geführte Dokumente werden nie gelöscht). „Rückgängig“ nimmt alles zurück, was seitdem niemand von Hand geändert hat, und holt gelöschte Doppel aus dem Papierkorb.`,
      `<b>Speichern</b> (Token, „Zu entscheiden“): Der Knopf blinkt „Wird gespeichert …“ und zeigt danach „✓ Gespeichert“ – klappt es nicht, steht dort rot „✗ Nicht gespeichert“ mit dem Grund darunter. Ist ein Eintrag danach erledigt, verschwindet er aus der Liste.`,
      `<b>Markieren und kopieren:</b> Texte und Zahlen lange antippen (Handy, Tablet) oder mit der Maus ziehen bzw. doppelt klicken – dann wie gewohnt kopieren. Solange etwas markiert ist, aktualisiert sich die Karte nicht, damit die Markierung bleibt; danach holt sie es nach.`,
      `<b>Auswahllisten von A bis Z (neu in 1.110):</b> Auswahllisten mit Namen – zum Beispiel Personen, Kategorien, Konten oder Gruppen – sind alphabetisch sortiert, ebenso die Vorschläge, die beim Tippen in einem Feld erscheinen. Umlaute stehen bei ihrem Grundbuchstaben (Ä bei A), Groß- und Kleinschreibung spielt keine Rolle. Einträge wie „alle“, „automatisch“ oder „bitte wählen“ bleiben oben, ein Eintrag zum Neuanlegen bleibt unten. Listen mit eigener Reihenfolge – Zeiträume, Jahre, Sortierung, Zustand, Einheiten – bleiben, wie sie sind.`,
      `<b>✕ zum Leeren:</b> Steht in einem Such- oder Eingabefeld etwas, zeigt es rechts ein ✕ – in Suchfeldern immer, in den anderen Feldern, während du darin schreibst (am Rechner auch beim Darüberfahren). Ein Tipp darauf leert das Feld; ein Suchfeld leert sich, ohne dass die Tastatur aufgeht. Strg+Z holt den Text gleich danach zurück. Datum und Uhrzeit haben kein ✕.`,
      `<b>Zuletzt aktualisiert (neu in 1.92):</b> Beim ⟳ steht immer mit Datum und Uhrzeit, wann die Daten zuletzt geholt wurden. Drückst du darauf, dreht es sich, bis es fertig ist – danach steht dort die neue Zeit.`,
      `<b>Neu laden und Neu auswerten:</b> Drückst du das ⟳ oben, dreht es sich mit pulsierendem Ring, bis Dokumente und Entscheidungen neu geladen sind – danach kurz ein grünes ✓. „Neu auswerten“ an einem Dokument dreht sein ⟳ mit Lichtstreifen, bis die neue Auswertung angefordert ist („Angefordert“ mit ✓, sonst rot mit dem Grund).`,
      `<b>Ruhiges Aufklappen:</b> Was du aufklappst – ein Dokument, eine Aufgabe mit ihrem Dokument, einen Eintrag unter „Zu entscheiden“ oder „Erledigt“ –, bleibt erst an seinem Platz und gleitet dann sanft so weit, dass sein Anfang gut zu sehen ist. Solange es offen ist, trägt es einen kräftigen farbigen Rahmen. Zuklappen lässt es stehen, wo es ist; ein anderes offenes Dokument klappt dabei zu, ohne dass die Liste springt. Wischst oder tippst du während des Gleitens, hört es auf. Ist am Gerät „Bewegung reduzieren“ an, springt es ohne Gleiten nach oben.`,
      `<b>Nichts verrutscht:</b> Aktualisiert sich die Karte, während du liest (neue Daten, eine Meldung oben, eine Antwort von Claude), bleibt stehen, was du gerade siehst. Der Fokus bleibt auf dem Knopf, den du angetippt hast – mit der Tastatur geht es dort weiter.`,
      `<b>peBs-Verbund (neu in 1.69):</b> Der Assistent ist die Zentrale für Meldungen, Aufgaben und Fragen aller peBs-Integrationen. Erledigst, ignorierst oder öffnest du etwas an einer Stelle wieder, gilt das überall, wo dieselbe Sache steht (gleiche Buchung, Bestellnummer, dasselbe Dokument, dieselbe Mail und gleiche Art der Meldung) – dort steht dann „erledigt in … am …“ mit „Wieder zeigen“. Claude-Fragen zu einem erledigten Eintrag werden abgebrochen bzw. als gelesen abgelegt, Aufgaben aus „Als Aufgabe“ in peBs Familienaufgaben abgehakt. Hakt Claude einen Eintrag nach deiner Frage ab, gilt auch das überall. Unter jedem Eintrag in den peBs-Karten steht zugeklappt „Dazu in anderen Integrationen: …“ – was die anderen dazu wissen, mit „Öffnen“. Welche Integrationen schon mitmachen, steht in den Einstellungen.`,
      `<b>Dazu in anderen Integrationen – auch hier (neu in 1.72):</b> Aufgeklappte Dokumente und Mails zeigen zugeklappt, was die anderen peBs-Integrationen dazu wissen: die Buchung in peBs Kontoauszüge (über die zugeordnete Zahlung oder die Rechnungs-, Kunden- bzw. Vertragsnummer), Hinweise dazu, Bestellungen und Aufgaben aus „Als Aufgabe“. Eine Aufgabe, die aus einem Hinweis entstanden ist, zeigt auch, was zu diesem Hinweis gehört (Buchung, Bestellung, Claude-Fragen). Wird etwas an einer Stelle erledigt, schließen auch die Claude-Fragen und Aufgaben der Einträge, an die es weitergeht.`,
      `<b>Dazu in anderen Integrationen – auch unter „Zu entscheiden“ (neu in 1.73):</b> Jeder Eintrag, den eine andere peBs-Integration hier zum Entscheiden hinlegt, zeigt zugeklappt, was die übrigen dazu wissen – über sein Dokument (Paperless) und die Bezüge, die die Integration mitgibt (z. B. beim Fahrtenbuch die Buchung einer Tankzahlung). So steht unter einer Tankzahlung die Buchung samt Verwendungszweck und ein Kassenzettel zur selben Zahlung, unter einem Beleg das Dokument und seine Buchung. Was die Integration selbst schon zeigt, steht dort nicht noch einmal.`,
      `<b>Ansicht bleibt stehen (neu in 1.50):</b> Aufgeklapptes und angesprungene Einträge rollen nur so weit ins Bild, dass ihr Anfang zu sehen ist – nicht mehr ganz nach oben. An den oberen Rand kommt etwas nur, wenn du ausdrücklich dorthin springst: aus einer anderen Karte hierher oder (seit 1.58.1) über die Links „Hier: …“ oben im Reiter Zu tun, „(N neu)“ und „neue Antwort von Claude“. Was du antippst oder oben im Bild steht, bleibt beim Neuzeichnen wie bisher an seiner Stelle.`,
    ]);
  }

  _hilfeTab(tab) {
    const e = this._d?.einstellungen || {};
    if (tab === "steuer") return this._hilfe("steuer", "So funktioniert's", [
      `Hier sammelt der Assistent, was für deine <b>Einkommensteuererklärung</b> zählt – von selbst: Claude prüft bei jeder Auswertung (Dokumente und E-Mails, die selbst der Beleg sind), ob etwas steuerlich wichtig ist, ordnet es einem Bereich zu und nennt den Betrag, der zählt. Aufgaben wie „… für die Steuererklärung vormerken“ gibt es dafür nicht mehr; alte solche Aufgaben hat der Assistent mit 1.66 übernommen und als „nichts zu tun“ abgeschlossen (Aufgaben, die mehr verlangen – etwa „bei der Krankenkasse einreichen“ oder „Werte abgleichen“ –, bleiben offen).`,
      `<b>Steuerjahr:</b> Belege zählen im Jahr der Zahlung. Hat der Abgleich die Abbuchung in peBs Kontoauszüge gefunden, gilt ihr Tag (an der Zeile „bezahlt am …“); bei Beiträgen, die in den 10 Tagen um den Jahreswechsel fällig sind und abgebucht werden, das Jahr, zu dem sie gehören. Bescheinigungen (Lohnsteuer, Bank, Krankenkasse) gelten für das Jahr, das sie nennen. Oben wählst du das Jahr – von Januar bis Juli steht zuerst das Vorjahr da, weil dann meist dessen Erklärung dran ist.`,
      `<b>Bereiche</b> wie in ELSTER: Einkünfte &amp; Bescheinigungen (Anlage N, KAP, SO, R), Werbungskosten, Versicherungen &amp; Vorsorge, Krankheitskosten, Handwerker &amp; haushaltsnahe Dienste, Spenden &amp; Mitgliedsbeiträge, Kinder, Sonstiges – oben mit Summe; ein Tipp auf den Namen springt zur Gruppe. Die Summe ist das, was du eintragen kannst; ob es sich auswirkt (Höchstbeträge, zumutbare Belastung, Pauschbeträge), rechnet die Steuersoftware.`,
      `<b>Aufteilung:</b> Ein Beleg kann in zwei Bereichen stehen – eine private Unfallversicherung, die auch bei der Arbeit gilt, zählt zur Hälfte als Werbungskosten (beruflicher Anteil) und zur Hälfte als Vorsorge; die Zeilen tragen dann „Teil 1 von 2“ und „50 %“.`,
      `<b>Noch nicht da:</b> Bescheinigungen, die es fürs Vorjahr gab (Lohnsteuer, Bank, Depot …) und die für das gewählte Jahr noch fehlen. Sie kommen meist bis Ende Februar bzw. März.`,
      `<b>Ändern:</b> Jede Zeile hat „Ändern“ (Steuerjahr, Art, Posten mit Bereich und Betrag, Hinweis; „Weiterer Posten“ teilt den Betrag 50:50 auf) und „Nicht steuerrelevant“. Deine Angaben gelten vor denen von Claude und bleiben beim „Neu auswerten“; „Automatisch“ holt Claudes Eintrag zurück. Dasselbe steht in jedem Dokument im Kasten „Steuer“ unter „Für“ – dort trägst du auch Dokumente ein, die Claude nicht für steuerrelevant hielt. Der Pfeil rechts klappt das Dokument gleich hier auf.`,
      `<b>In Paperless</b> bekommt jedes steuerrelevante Dokument den Tag „${esc(this._d?.steuer?.paperless?.tag || "Steuer")}“ und das Feld „${esc(this._d?.steuer?.paperless?.feld || "Steuerjahr")}“ mit dem Jahr (das Feld legt der Assistent beim ersten Mal an) – so findest du alles auch dort mit einem Filter. Ändert sich das Jahr (etwa weil die Abbuchung erst im Januar kam), zieht er das Feld nach; ist etwas nicht mehr steuerrelevant, nimmt er nur zurück, was er selbst gesetzt hat.`,
      `<b>Bleibt in der Liste,</b> bis die Erklärung sicher durch ist: Steuerrelevante Dokumente und Mails räumt der Assistent frühestens zwei Jahre nach dem Steuerjahr aus seiner Liste (sonst nach 400 Tagen bzw. der Aufbewahrungszeit der Mails) – in Paperless bleiben sie ohnehin.`,
      `<b>Weitergeben:</b> „Als Text kopieren“ legt die Liste des Jahres mit Summen in die Zwischenablage, „CSV“ lädt sie als Tabelle herunter (Excel, LibreOffice). In der App von Home Assistant klappt Herunterladen nicht immer – dann kopieren.`,
      `<b>Claude fragen:</b> In einer Rückfrage zu einem Dokument kannst du sagen, wie es steuerlich zählt („Das ist eine Spende – bitte eintragen“); Claude ändert dann den Eintrag. Claude kennt dabei auch die Summen je Jahr und die fehlenden Bescheinigungen. Keine Steuerberatung: Claude wendet die üblichen Regeln an und nennt Grenzen im Hinweis.`,
      `<b>Noch nicht geprüft:</b> Dokumente, die vor 1.66 ausgewertet wurden oder bei denen die Angabe fehlte, nennt ein Hinweis oben – mit „Neu auswerten lassen“.`,
    ]);
    if (tab === "zahlungen") return this._hilfe("zahlungen", "So funktioniert's", [
      `<b>Zahlen an den Bereichen (einzeln schaltbar seit 1.99):</b> Orange zählt mit, grau ist nur eine Anzahl. Im Assistenten steht über der Karte für jeden Bereich ein eigener Schalter: „Zu überweisen“, „Ohne Buchung“ und „Lastschriften &amp; Gutschriften“, bei Bedarf auch „Bitte bestätigen“ und „Buchung fehlt“ („Alle“ zeigt immer alle). Was eingeschaltet ist, ergibt zusammen die Zahl am Reiter, oben am Tab und links im Menü. „Lastschriften &amp; Gutschriften“ ist anfangs aus, weil dort nichts zu tun ist. Gilt für dich auf allen Geräten. Im Dashboard Finanzen zählt nur „Zu überweisen“.`,
      `<b>Ohne Buchung (neu in 1.90):</b> Alle Rechnungen, deren Buchung längst da sein müsste und nicht gefunden ist – auch schon abgeschlossene: Lastschriften und Gutschriften eine Woche nach dem Termin (ohne Termin 30 Tage nach dem Rechnungsdatum), laut Beleg bezahlte und abgeschlossene nach einer Woche. Gerechnet wird bis zum Ende der Kontoauszüge. <b>„Abschließen“ beendet die Suche nicht:</b> Es nimmt das Dokument nur aus der Liste „Dokumente“. Gesucht wird nach jedem Import weiter, und solange die Buchung fehlt, bleibt die Rechnung hier – auch nach 400 Tagen. Weg nehmen sie „Trotzdem erledigt“, „Bar bezahlt“ und „Keine Zahlung nötig“.`,
      `<b>Von der Buchung zur Rechnung:</b> In peBs Kontoauszüge steht an jeder zugeordneten Buchung die Rechnung mit Link hierher – seit 1.90 auch, wenn sie nur in einer E-Mail steckt. Umgekehrt führt „Kontoauszüge“ von der Rechnung zur Buchung.`,
      `Hier steht an einer Stelle, <b>was zu überweisen ist</b>: jede Rechnung aus deinen Dokumenten und jede E-Mail mit einer Zahlungsaufgabe (✉), nach Fälligkeit geordnet – überfällige rot, bald fällige orange. Oben steht die Summe aller offenen Beträge; teilweise bezahlte zählen mit dem Rest.`,
      `Je Zahlung: Empfänger und Betrag, die Fälligkeit, die Rechnungs-, Kunden- oder Vertragsnummer für den Verwendungszweck (#) und woher sie kommt (Dokument oder E-Mail). <b>Kopieren</b> legt Betrag, Empfänger oder Verwendungszweck in die Zwischenablage – zum Einfügen in der Banking-App. Die IBAN steht in der Rechnung selbst: den blauen Chip mit dem Dokument antippen, sie steht dann gleich darunter.`,
      `<b>GiroCode (neu in 1.98):</b> An jeder Zahlung unter „Zu überweisen“ steht <b>GiroCode</b>: ein QR-Code mit Empfänger, IBAN, Betrag und Verwendungszweck zum Scannen mit deiner Banking-App – auf dem Handy die Karte am PC oder Tablet zeigen, „Als Bild speichern“ oder die Angaben einzeln kopieren. Die IBAN liest der Assistent jedes Mal frisch aus der Rechnung (gespeichert wird sie nicht) und prüft sie mit peBs Kontoauszüge: <b>Bekannt</b>, <b>Neu</b> oder <b class="rot">Achtung</b>, wenn deine Überweisungen an diesen Empfänger bisher an eine andere IBAN gingen. Mehr dazu im GiroCode unter „GiroCode – so geht's“.`,
      `<b>Dokument gleich darunter (neu in 1.62):</b> Der blaue Chip, der sagt, woher eine Zahlung kommt (etwa „Rechnung vom …“ oder „E-Mail“), ist ein Knopf: Antippen zeigt die Datei direkt unter der Zahlung – mit Seiten, Zoom und „Öffnen“ für ein eigenes Fenster –, bei einer E-Mail ihren Text samt „In Gmail öffnen“; nochmal antippen blendet sie aus. So siehst du bei „Zahlung gefunden? Bitte bestätigen“ die Rechnung, bevor du „Ja, das ist die Zahlung“ oder „Nein“ tippst – ohne den Eintrag aufzuklappen. Im aufgeklappten Dokument steht dafür „Dokument hier anzeigen“ im Kasten „Mögliche Zahlung gefunden – ist es diese?“.`,
      `<b>Als bezahlt markieren</b> hakt die Zahlungsaufgabe ab und <b>archiviert alles dazu</b>: Ist am Dokument sonst nichts mehr offen, wird es abgeschlossen, und die Mail, aus der es kam, wird als erledigt markiert; in Paperless trägt es „${esc(e.bezahlt_tag || "Bezahlt")}“ statt „${esc(e.erledigen_tag || "Zu erledigen")}“. Unter „Zu tun“ steht nichts mehr dazu. Andere offene Aufgaben desselben Dokuments (etwa „Zählerstand melden“) bleiben stehen.`,
      `<b>Trotzdem in den Kontoauszügen geprüft:</b> Auch nach „Als bezahlt markieren“ sucht der Assistent die Überweisung in peBs Kontoauszüge – nach jedem Import, nach jeder Auswertung und spätestens alle 6 Stunden („Jetzt abgleichen“ sofort). Bis sie da ist, steht sie unter „Bezahlt – Buchung wird gesucht“; gefunden wandert sie zu „Bezahlt &amp; archiviert“, mit Datum und Buchung, und die Rechnung hängt in den Kontoauszügen an der Buchung.`,
      `<b class="rot">Buchung fehlt</b> (ganz oben): Reichen die Kontoauszüge eine Woche über den Tag hinaus, an dem du „Als bezahlt markieren“ gedrückt hast, und die Überweisung ist nicht dabei, ist sie vielleicht nicht rausgegangen. „Als bezahlt markieren“ (PayPal, von einem anderen Konto …) nimmt den Hinweis weg, „Bar bezahlt“ ebenso; „Wieder offen“ holt sie zurück unter „Zu überweisen“, „Kontoauszüge“ öffnet sie mit Empfänger und Betrag. Für Markierungen, die älter als 60 Tage sind, kommt kein Hinweis mehr.`,
      `<b>Automatisch bezahlt:</b> Findet der Abgleich die Zahlung selbst – Betrag auf den Cent mit Rechnungsnummer, Empfänger oder Vertragsnummer im Verwendungszweck; mit Rechnungsnummer auch mit Mahngebühr, Skonto oder in Raten –, ist sie ohne dein Zutun bezahlt, abgehakt und archiviert. Ein Datum oder ein Betrag zählt dabei nie als Nummer (seit 1.62.1 – vorher hielt der Abgleich etwa ein Bestelldatum für eine Rechnungsnummer und schlug Kartenzahlungen dieses Tages vor). Ist er sich nicht sicher, steht sie unter „Zahlung gefunden? Bitte bestätigen“: „Ja, das ist die Zahlung“ oder „Nein“ – die Rechnung dazu zeigt ein Tipp auf den blauen Chip gleich darüber. Rechnungen, die nur in einer Mail stehen, prüft er genauso.`,
      `<b>Zahlungsreferenz (neu in 1.79):</b> Auf manchen Rechnungen steht die Kennung, unter der abgebucht wird (bei Amazon oben rechts „Zahlungsreferenznummer“). Der Assistent liest sie aus dem Text des Dokuments und sucht die Buchung, in deren Verwendungszweck sie steht. Weicht der Betrag nur wenig ab, ist die Rechnung damit ohne dein Zutun bezahlt. <b>Mehrere Rechnungen, eine Abbuchung:</b> Tragen mehrere Rechnungen dieselbe Referenz und ergeben sie zusammen auf den Cent die Abbuchung, werden alle dieser Buchung zugeordnet; am Dokument steht, welche dazugehören. Passt die Summe nicht und ist der Unterschied groß (z. B. weil eine Rechnung fehlt), steht die Zahlung wie bisher zum Bestätigen da. Buchungen vom selben Empfänger mit anderem Betrag und ohne die Referenz schlägt er für solche Rechnungen nicht mehr vor.`,
      `<b>Orte zählen nicht als Empfänger (neu in 1.79.1):</b> Bei Kartenzahlungen steht der Ort des Ladens im Buchungstext. Ein Länder- oder Städtename im Namen des Absenders (etwa „… Baden-Württemberg“) reicht deshalb nicht mehr, damit eine Buchung als „Empfänger passt“ gilt – sonst kamen zu einem Schreiben der Bank Einkäufe aus der Umgebung als Vorschlag.`,
      `<b>Nochmals suchen (neu in 1.67):</b> An jeder Zahlung, die noch nicht gefunden ist – zu überweisen, überfällig, teilweise bezahlt, „Buchung wird gesucht“, „Buchung fehlt“, erwartete Lastschrift –, steht <b>Nochmals suchen</b>, auch im Kasten „Zahlung“ im Dokument. Der Assistent gleicht dann sofort mit peBs Kontoauszüge ab (neue Buchungen, sichere Treffer wie immer) und sucht danach nur für diese Rechnung weiter gefasst: die Rechnungsnummer mit jedem Betrag, den genauen Betrag mit Empfänger oder Kunden- bzw. Vertragsnummer auch Monate nach der Fälligkeit und bei Beträgen, die jeden Monat oder jedes Quartal gleich sind (aus einem Vertrag in peBs Kontoauszüge nur die Abbuchung nächst der Fälligkeit), einen Betrag mit Mahngebühr (bis 10 € bzw. 20 % mehr) oder Skonto, den genauen Betrag mit ähnlichem Namen. Zahlungen, die die Nummer einer anderen Rechnung tragen – auch eine gleichen Aufbaus mit anderem Ende, meist die Rechnung eines anderen Quartals –, schlägt er nicht vor.`,
      `<b>Was die Suche findet</b> (höchstens fünf Zahlungen), steht wie sonst unter „Zahlung gefunden? Bitte bestätigen“ – mit dem Zusatz „gefunden mit „Nochmals suchen““: „Ja, das ist die Zahlung“ ordnet sie zu, „Nein“ verwirft sie. Die Treffer bleiben stehen, bis du entschieden hast, auch wenn der Abgleich zwischendurch wieder läuft. Ist es keine davon, die Rechnung aber trotzdem erledigt: „Keine davon – trotzdem erledigt“.`,
      `<b>Keine Zahlung gefunden – trotzdem erledigt:</b> Findet die Suche nichts, steht an der Zahlung, wann gesucht wurde und bis wann die Kontoauszüge reichen, und dazu dieser Knopf – für bar bezahlt, von einem Konto, das nicht in peBs Kontoauszüge ist, verrechnet und Ähnliches. Er hakt die Zahlungsaufgabe ab (Notiz „Keine Zahlung gefunden – von dir am … als erledigt bestätigt“) und archiviert alles dazu wie „Als bezahlt markieren“ – nur ist die Sache damit beendet: kein „Buchung fehlt“, keine unsicheren Vorschläge mehr. Taucht die Buchung später doch sicher auf (etwa mit der Rechnungsnummer), steht sie still dabei. Gleich danach holt „Rückgängig“ alles zurück, später „Wieder offen“ unter „Bezahlt &amp; archiviert“. Bei „Buchung fehlt“ macht das schon „Als bezahlt markieren“; das beendet die Sache seit 1.67 genauso (auch keine Vorschläge mehr).`,
      `<b>Rechnungsnummer in mehreren Buchungen (neu in 1.67):</b> Eine Nummer, die in drei oder mehr Buchungen steht, hält der Abgleich für eine Kunden- oder Vertragsnummer. Liegen es höchstens vier Buchungen innerhalb von 45 Tagen, gilt sie jetzt weiter als Rechnungsnummer – das ist das Bündel um eine Rechnung: Zahlung nach Mahnung, dieselbe Rechnung noch einmal bezahlt, Rückzahlung der doppelten Zahlung. Vorher fand der Abgleich solche Zahlungen nicht, vor allem bei Empfängern, die jedes Quartal denselben Betrag bekommen. Ist genau der Rechnungsbetrag zurückgezahlt worden, zählt die andere Zahlung mit der Nummer (etwa die mit Mahngebühr); der Hinweis an der Zahlung nennt die übrigen Buchungen mit der Nummer und die Rückzahlung.`,
      `<b>Bar bezahlt (neu in 1.71):</b> Eine Barzahlung steht in keinem Kontoauszug. Steht in der Auswertung, dass bar bezahlt wurde – Eckdaten wie „Zahlart: bar“ oder ein Satz wie „Bar bezahlt“ bzw. „Betrag bar erhalten“ –, gilt die Rechnung deshalb als bezahlt: Sie steht nie unter „Zu überweisen“, der Assistent sucht keine Buchung dafür und schlägt keine vor, und es kommt kein „Buchung fehlt“. Sie steht unter „Bezahlt &amp; archiviert“ mit „Laut Beleg bar bezahlt – keine Buchung zu erwarten“; auch eine, die du vorher schon als bezahlt markiert hattest. Nicht erkannt wird bar, wenn eine andere Zahlart danebensteht („EC-Karte“, „bar oder Überweisung“), wenn es verneint ist, wenn noch eine Zahlungsaufgabe offen ist (etwa „Anzahlung bar, Rest überweisen“) oder wenn die Rechnung eine spätere Fälligkeit hat. Kartenzahlungen sucht er weiter – die stehen im Konto.`,
      `<b>Bar bezahlt von Hand:</b> Erkennt der Assistent es nicht, tippst du an der Zahlung auf <b>Bar bezahlt</b> – bei offenen Rechnungen, bei „Bezahlt – Buchung wird gesucht“ und bei „Buchung fehlt“. Das hakt die Zahlungsaufgabe ab (Notiz „Bar bezahlt – von dir am … markiert“) und archiviert alles wie „Als bezahlt markieren“, in Paperless mit „${esc(e.bezahlt_tag || "Bezahlt")}“ – nur ohne Suche nach einer Buchung. Gleich danach holt „Rückgängig“ den Stand davor zurück (auch „Buchung wird gesucht“), später „Wieder offen“. Liegt die Erkennung falsch, macht <b>Doch nicht bar bezahlt</b> daraus wieder eine Rechnung wie jede andere (zu überweisen bzw. „Buchung wird gesucht“). Taucht doch eine sicher passende Buchung auf (etwa mit der Rechnungsnummer), steht sie still dabei.`,
      `<b>Keine Zahlung nötig</b> – etwa storniert, mit einer Gutschrift verrechnet oder schon anders erledigt: abgehakt und archiviert, ohne dass eine Buchung erwartet wird. Für bar Bezahltes ist „Bar bezahlt“ richtig – das bleibt bezahlt (auch für Paperless und die Kostenaufstellung).`,
      `<b>Doppelt (neu in 1.63):</b> Kommt dieselbe Rechnung zweimal an – etwa als Scan direkt in Paperless und noch einmal über den Assistenten, als Mail und als Dokument oder als Rechnung und Bestellbestätigung derselben Bestellung –, sortiert der Assistent die zweite von selbst aus. Dafür muss alles passen: dieselbe Rechnungs- bzw. Bestellnummer, der Betrag auf den Cent, das Rechnungsdatum höchstens 3 Tage auseinander (fehlt es: die Fälligkeit) und ein gemeinsames Wort im Empfänger. Behalten wird die schon bezahlte bzw. als bezahlt markierte, sonst das Dokument vor der Mail und die zuerst angekommene.`,
      `<b>Was mit dem Doppel passiert:</b> Es steht zugeklappt unter „Doppelt – aussortiert“ (durchgestrichener Betrag) mit dem Grund und dem Stand der behaltenen Zahlung; der Chip „behalten: …“ springt zu ihr, „1 Doppel aussortiert“ an der behaltenen zurück. Seine Zahlungsaufgabe steht auf „nichts zu tun“ (mit Notiz), ohne weitere offene Aufgaben ist es archiviert. Es zählt weder in der Summe noch im Sensor noch in peBs Kostenaufstellung, und der Abgleich ordnet die Buchung der behaltenen zu – so meldet keine von beiden später „Buchung fehlt“.`,
      `<b>Doppelt von Hand:</b> Erkennt der Assistent ein Doppel nicht selbst (etwa ohne gemeinsame Nummer), tippst du an der Zahlung auf <b>Doppelt</b> und wählst die andere – gleicher Betrag, Verwendungszweck und Empfänger stehen oben. <b>Nicht doppelt</b> holt eine aussortierte zurück (Aufgabe wieder offen, mit deiner alten Notiz); dieses Paar sortiert er danach nie wieder von selbst aus. Öffnest du die Zahlungsaufgabe des Doppels unter „Zu tun“ wieder, gilt dasselbe. Hast du eine der beiden schon mit „Keine Zahlung nötig“ erledigt, bleibt es dabei.`,
      `<b>Rückgängig:</b> Gleich nach dem Tippen steht oben „Rückgängig“, später an jeder Zahlung „Wieder offen“: Die Aufgabe ist wieder offen (mit deiner alten Notiz), das Dokument steht wieder in der Liste, die Mail nicht mehr unter „Erledigt“. Eine gefundene Zahlung nimmst du im aufgeklappten Eintrag mit „Zuordnung lösen“ zurück. Hakst du die Zahlungsaufgabe unter „Zu tun“ ab, gilt sie hier ebenso als bezahlt – mit derselben Prüfung. Schließt du sie dort mit „nichts zu tun“, „nein – mache ich nicht“ oder „ignoriert“ ab (neu in 1.59), steht sie unter „Bezahlt &amp; archiviert“ als „keine Zahlung“ – ohne Suche nach einer Buchung.`,
      `<b>Lastschriften &amp; Gutschriften</b> (zugeklappt): Rechnungen, die abgebucht werden, und erwartete Erstattungen – nichts zu tun; sie wandern von selbst zu „Bezahlt &amp; archiviert“, sobald die Buchung da ist. Bleibt eine aus, wandert sie zu „Ohne Buchung“.`,
      `<b>Bezahlt &amp; archiviert</b> (zugeklappt): alles der letzten ${ARCHIV_TAGE} Tage, neueste zuerst. Der Pfeil rechts klappt jeden Eintrag ganz auf – Dokument bzw. Mail mit Auswertung, Aufgaben, „Ansehen“ und „In den Kontoauszügen ansehen“.`,
      `<b>Vermutlich erledigt – älter als die Kontoauszüge</b> (neu in 1.64, zugeklappt, ganz unten): Liegt eine Rechnung vor der ersten Buchung in peBs Kontoauszüge${this._d?.abgleich?.ab ? ` (bei dir der ${esc(datum(this._d.abgleich.ab))})` : ""} – etwa aus dem Altbestand –, kann ihre Zahlung dort nicht stehen. Findet der Abgleich keine Zahlung, steht sie deshalb nicht unter „Zu überweisen“ und nicht bei den Lastschriften, sondern hier mit „Vermutlich erledigt – Zahlungsdatensätze erst nach dem Rechnungsdatum vorhanden“; im Sensor zählt sie nicht mit, und es gibt weder „überfällig“ noch „Buchung fehlt“ oder unsichere Vorschläge dazu. Maßgeblich ist das Rechnungsdatum (ohne eines die Fälligkeit). Eine sicher gefundene Zahlung – etwa mit der Rechnungsnummer im Verwendungszweck – zählt trotzdem als bezahlt. „Als bezahlt markieren“ bzw. „Keine Zahlung nötig“ archivieren sie wie sonst; was du als bezahlt markiert oder abgehakt hast, steht als erledigt unter „Bezahlt &amp; archiviert“, ohne dass eine Buchung gesucht wird. Gesucht wird in allen Kontoauszügen ab der ersten Buchung (bis 1.62 nur in den letzten drei Jahren). <b>Neu in 1.96:</b> Offene Zahlungsaufgaben solcher Rechnungen schließt der Abgleich selbst als „hat sich erledigt“ ab (Notiz „Automatisch: vermutlich erledigt …“, im Stand „Zahlungsaufgabe von selbst abgeschlossen“); die Rechnung bleibt dabei „vermutlich erledigt“ und ist nicht von dir markiert. Öffnest oder änderst du so eine Aufgabe, gehört sie dir – mit ihrer alten Notiz, und der Assistent fasst sie nie wieder von selbst an.`,
      `Ein Dokument, das du selbst abgeschlossen hast und an dem keine Zahlungsaufgabe mehr offen ist, gilt als erledigt („Abgeschlossen am … – keine Buchung gefunden“) und steht nicht unter „Zu überweisen“.`,
      `Den Betrag erkennt Claude bei der Auswertung. Fehlt er, steht „Betrag ?“ – dann wird nicht abgeglichen, abhaken geht trotzdem. Übernimmst du den Anhang einer Mail als Dokument, gehen ihre Aufgaben ans Dokument; dann steht hier nur noch das Dokument. Spam und Phishing stehen nie hier.`,
      `Der Sensor <b>„peBs Assistent Zu überweisen“</b> zählt die offenen Zahlungen; Summe, nächste Fälligkeit, überfällige, zu bestätigende und fehlende Buchungen stehen in seinen Attributen – etwa für eine Kachel oder eine Erinnerung. Seit 1.64 auch, ab wann die Kontoauszüge reichen (kontoauszuege_ab) und wie viele Rechnungen vermutlich erledigt sind (vermutlich_erledigt).`,
      this._nurTab() && `Diese Ansicht ist der Reiter „Zahlungen“ des peBs Assistenten (Karte „peBs Zahlungen“). Hochladen, „Zu tun“, E-Mails und Dokumente über „Persönlichen Assistenten öffnen“ ganz unten.`,
    ]);
    if (tab === "zu_tun") return this._hilfe("zu_tun", "So funktioniert's", [
      `<b>Woraus die Zahl besteht (neu in 1.84):</b> Oben steht die Rechnung „… zu tun = Zu entscheiden + Fragen an Claude + Aufgaben …“ – antippen springt zum Bereich. Jeder Bereich und jede Gruppe darin („Überfällig“, „Nächste 7 Tage“ …) hat ihre eigene orange Zahl, zusammen ergeben sie die am Reiter und links im Menü. <b>Neu in 1.95:</b> Alles, was du in ein Claude-Feld eingibst – Rückfragen zu Dokumenten und Mails, Fragen und Wünsche über „Claude fragen“ in den anderen peBs-Karten –, zählt orange mit, vom Absenden, bis du die Antwort gesehen hast; also auch, solange Claude noch daran arbeitet (bis 1.94 stand das grau daneben und zählte nicht). <b>Neu in 1.97:</b> Die anderen peBs-Karten zeigen dieselbe Zahl (orange mit Sprechblase) am Eintrag, an dem du gefragt hast, an seinem Bereich und am Reiter der Karte – dafür merkt sich der Assistent, an welchem Reiter gefragt wurde. Fragen, die vor 1.97 gestellt wurden, stehen nur am Eintrag und links im Menü.`,
      `Hier steht an einer Stelle, was zu tun ist: die Aufgaben aus allen Dokumenten und E-Mails (✉ vor dem Namen) – nach Fälligkeit geordnet (überfällig, nächste 7 Tage, später, ohne Frist) oder mit dem Neuesten zuerst –, und darüber deine Rückfragen an Claude. <b>muss</b> (rot) heißt Pflicht – etwa eine Zahlung oder Einspruchsfrist –, <b>sollte</b> (orange) eine Empfehlung.`,
      `<b>Balken (neu in 1.58):</b> Die vier Bereiche – Zu entscheiden, Rückfragen an Claude, Rezepte einlösen und Aufgaben – stehen auf einem kräftigen Balken mit Streifen links, ihre Gruppen (z. B. „Fehlende Gehaltsabrechnungen“ oder „Nächste 7 Tage“) auf einem helleren. „Überfällig“ ist rot hinterlegt, „Erledigt …“ und „Beantwortete Rückfragen …“ grau. Ein Balken mit Pfeil rechts klappt beim Antippen auf oder zu. „Aufgaben“ oben in der Zeile „Hier:“ springt zur gleichnamigen Überschrift – seit 1.58.1 steht sie dann direkt unter der Kopfleiste, ebenso bei „zu entscheiden“, „Rückfragen an Claude“, „(N neu)“ und „neue Antwort von Claude“. Hinweise, die zu keinem Bereich gehören (mögliche Zahlung gefunden, Buchung fehlt, Dokumente werden noch ausgewertet), stehen über „Zu entscheiden“.`,
      `<b>Nach Frist oder Neueste zuerst</b> (neu in 1.43): Die beiden Knöpfe über den Aufgaben schalten um. „Neueste zuerst“ stellt oben hin, was zuletzt dazukam – unter Heute, Gestern, Letzte 7 Tage und Älter, an jeder Aufgabe mit Uhrzeit bzw. Tag des Eingangs. Welche Ansicht beim Öffnen kommt, ist deine <b>Standardansicht</b>: „Als Standard“ neben den Knöpfen merkt die gerade gezeigte (der Knopf blinkt „Wird gespeichert …“, dann „✓ Gespeichert“), ebenso Einstellungen › Liste „Zu tun“. Sie gilt für deinen Home-Assistant-Benutzer auf allen Geräten. Die Frist steht in beiden Ansichten an jeder Aufgabe; Überfälliges bleibt rot.`,
      `<b class="akzent-text">neu</b> (blau, Aufgabe fett): kam seit deinem letzten Blick auf diese Liste dazu – egal, auf welchem Gerät du zuletzt geschaut hast. Über der Liste und oben im Reiter („12 Aufgaben (3 neu)“) steht, wie viele; ein Tipp darauf zeigt die Liste mit dem Neuesten zuerst. Angesehen ist die Liste, wenn sie ${NEU_GESEHEN_S} Sekunden zu sehen war – kürzer hereinschauen lässt die Markierungen stehen. Solange du hier bist, bleiben sie; beim nächsten Öffnen (nach einem anderen Reiter, einer anderen Seite oder wenn die App im Hintergrund war) trägt nur noch Neueres „neu“. Beim allerersten Mal gilt als neu, was in den letzten ${NEU_ERSTMALS_H} Stunden kam.`,
      `<b>Eingang</b> heißt: seit wann die Aufgabe hier steht – meist die Auswertung durch Claude. Neu auswerten lässt gleiche Aufgaben, wo sie sind; übernimmt ein Dokument die Aufgaben seiner Mail, behalten gleich lautende den Eingang der Mail. Aufgaben von vor 1.43 haben den Zeitpunkt der Auswertung ihres Dokuments bzw. ihrer Mail.`,
      `Kreis links antippen = erledigt. Mit dem Zustand daneben (offen, zu prüfen, zu klären, wartet auf Antwort) siehst du, woran eine Aufgabe gerade hängt.`,
      `<b>Später (neu in 1.61):</b> In der Auswahl an jeder Aufgabe steht unter „noch zu tun“ <b>später …</b>. Danach wählst du, wann sie wiederkommen soll – morgen, in 3 Tagen, in 1 Woche, in 2 Wochen, in 1 Monat oder einen eigenen Tag („Übernehmen“). Bis dahin steht sie zugeklappt unter <b>„Zurückgestellt“</b> (unter den Aufgaben, mit „kommt … wieder“): nicht in der Liste, nicht in der Zahl am Reiter, im Sensor und in der To-do-Liste. Ab dem Tag steht sie wieder unter „Aufgaben“ und trägt „neu“. Hat sie eine Frist, steht beim Zurückstellen ein Hinweis, und Tage nach der Frist sind blass. „jetzt zurückholen“ an der Aufgabe oder ein anderer Zustand in der Auswahl holt sie sofort zurück, abhaken schließt sie wie gewohnt ab; gleich danach steht oben „Rückgängig“.`,
      `<b>Abschließen, ohne es zu tun (neu in 1.59):</b> In der Auswahl an jeder Aufgabe stehen unter „abschließen“ neben „erledigt“ drei Antworten für das, was du nicht machst: <b>nichts zu tun</b> (nicht mehr nötig, etwa schon anders geregelt – früher „hat sich erledigt“), <b>nein – mache ich nicht</b> (du hast dich dagegen entschieden – z. B. die Lohnsteuerbescheinigung nicht für die Steuer vormerken) und <b>ignoriert</b> (betrifft dich nicht). Die Aufgabe geht aus der Liste wie eine erledigte und steht mit ihrem Zustand unter „Erledigt in den letzten 30 Tagen“ – mit grauem Symbol statt grünem Haken (− nichts zu tun, ✕ nein, ⊘ ignoriert). Gleich danach steht oben „Rückgängig“; später holen der Kreis links oder die Auswahl sie zurück. Eine so abgeschlossene Zahlungsaufgabe gilt im Reiter „Zahlungen“ als „keine Zahlung“ – keine Suche nach der Buchung, kein „Buchung fehlt“. „Rezept einlösen“ markiert dabei kein Rezept als eingelöst; es bleibt im Reiter „Rezepte“ offen, steht aber nicht mehr unter „Zu tun“. Sind alle Aufgaben eines Dokuments so abgeschlossen, steht dort „Nichts mehr zu tun“ statt „Erledigt“. In der To-do-Liste sind sie abgehakt, der Zustand steht in der Beschreibung.`,
      `Ein <b class="rot">rotes</b> oder <b class="gruen">grünes</b> Kästchen neben dem Dokumentnamen (z. B. „+5,00 €/Monat“): Das Dokument ändert einen Betrag – rot teurer, grün günstiger. Aufgeklappt steht ganz oben vorher → ab wann, mit Prozent und Betrag im Jahr.`,
      `Dieselben Aufgaben stehen in der To-do-Liste „Zu tun“ des peBs Assistenten – abhaken, Frist ändern oder umbenennen geht auch dort.`,
      `Pfeil rechts oder Dokumentname klappt das ganze Dokument auf: Zusammenfassung, Eckdaten, Ablage und Rückfrage an Claude. Aufgabe und Dokument stehen dann zusammen in einem kräftigen Rahmen und gleiten sanft ins Bild. Unter der Auswertung stehen dort <b>Kopieren</b>, <b>Teilen</b> und <b>Als Aufgabe</b> – etwa um die Aufgabe in peBs Familienaufgaben jemandem aus der Familie zu geben.`,
      this._hass?.services?.pebs_einkaeufe?.beleg && `<b>Beleg prüfen (neu in 1.106):</b> Unter „Zu entscheiden“ › „Einkäufe: Beleg prüfen“ stehen Kassenbelege, bei denen Claude nicht alles zuordnen konnte – als Formular mit dem Beleg daneben. Jeder steht zugeklappt da und nennt nur, was fehlt, Zeile für Zeile (neu in 1.109); „Beleg prüfen“ klappt das Formular auf. Jede Zeile des Belegs hat dort ihre Zeile in der Reihenfolge des Belegs – eingetragen ist nur, was zu lesen war. Trag ein, was fehlt (orange markiert, oben als Liste), und tipp „Abschließen“ – ist danach nichts mehr offen, verschwindet der Beleg; sonst bleibt er, bis er abgeschlossen ist. Stehen Beleg und Formular nebeneinander, verschiebt der Griff dazwischen die Mitte (neu in 1.108) – mehr Platz für den Beleg oder fürs Formular. Alles Weitere steht im Formular unter „Belegformular – so geht's“.`,
      this._anbieter().length && `<b>Ganz oben (neu in 1.111.0):</b> Manche Integrationen stellen einen Bereich an den Anfang von „Zu tun“ – noch vor „Hier:“ und allen Hinweisen. So stehen die <b>Nachrichten auf dem Anrufbeantworter</b> (peBs FRITZ!Box-Infos ab 1.11.0) immer als Erstes da: mit dem gesprochenen Text zum Lesen, „Nachricht anhören“ und „In der FRITZ!Box löschen“. Sie zählen bei „zu entscheiden“ mit; die Zahl im Balken „Zu entscheiden“ nennt nur die Bereiche darunter.`,
      this._anbieter().length && `<b>Zu entscheiden</b> (oben): Einträge anderer peBs-Integrationen, z. B. vom Fahrtenbuch oder der Kostenaufstellung (Gruppe und Kategorie wählen). „Als Tankung eintragen“ fragt nur, was fehlt (meist km-Stand, bei Kontozahlungen auch Liter); „Kein Tankbeleg“ bzw. „Verwerfen“ nimmt den Eintrag weg – unter „Verworfen“ lässt er sich wiederherstellen. Zum Beleg einer Zahlung: „Beleg hochladen“. Unter einem Eintrag steht zugeklappt „Dazu in anderen Integrationen“, wenn andere peBs-Integrationen etwas dazu wissen (Buchung, Kassenzettel, Dokument …) – antippen klappt es auf.`,
      this._anbieter().length && `<b>Bereiche zuklappen (neu in 1.46):</b> Ein Bereich unter „Zu entscheiden“ mit mehr als ${ENT_ZU_AB} Einträgen ist zugeklappt – so bist du schnell beim nächsten. Den ganzen Balken antippen klappt auf oder zu; rechts darin steht, was ein Tipp tut – „zuklappen“ bzw. „aufklappen“; seit 1.58.2 steht „… zuklappen“ zusätzlich rechtsbündig am Ende jedes offenen Bereichs – danach steht der zugeklappte Balken oben im Bild. Was du wählst, merkt sich dieser Browser je Bereich.`,
      this._anbieter().length && `<b>Beleg suchen (neu in 1.53):</b> Hat eine Zahlung unter „Zu entscheiden“ keine Datei – etwa eine Buchung bei „Kosten zuordnen“, eine Tankzahlung oder eine Gutschrift –, sucht „Beleg suchen“ in Paperless nach Dokumenten mit dem Betrag (auch „1.234,56“ und „1234,56“) oder einer Nummer aus dem Buchungstext (Steuer-, Rechnungs-, Kunden- oder Vertragsnummer), von gut einem Jahr vor bis zwei Monate nach der Zahlung. Die besten Treffer stehen darunter – mit Grund („Betrag … · Nummer …“) und der Stelle im Text; „Dokument anzeigen“ zeigt sie gleich hier. Kleinere Beträge als 5 € stehen auf zu vielen Belegen – dann wird nur nach Nummern gesucht. Nur für Administratoren; geändert wird dabei nichts.`,
      `<b>Datei gleich hier ansehen (neu in 1.52):</b> Überall, wo etwas zu klären ist, zeigt der Eintrag seine Datei: „Dokument anzeigen“ unter „Zu entscheiden“ – etwa den Kassenzettel zu „Kategorie unklar“ oder die Gehaltsabrechnung zu einer abweichenden Gutschrift –, bei mehreren Dateien in jeder Zeile der Details (zwei gleiche Kassenzettel, zwei Abrechnungen eines Monats). Fotos und PDFs mit Zoom, Sprachnachrichten vom Anrufbeantworter spielen gleich ab („Nachricht anhören“). Öffnest du ein Formular („Ändern“, „Als Tankung eintragen“ …), steht die Datei schon darüber. Auch „Ansehen“ im aufgeklappten Dokument zeigt die Seiten hier statt in einem neuen Fenster; „Öffnen“ über den Seiten holt das eigene Fenster.`,
      this._anbieter().length && `<b>Gelesene Werte gleich im Eintrag (neu in 1.55):</b> Bringt ein Eintrag Werte zum Vergleichen mit – etwa „Von Claude gelesen“ bei peBs Gehaltsabrechnungen: alles, was Claude aus dem Scan gelesen hat –, stehen sie als kleine Tabelle direkt unter dem Hinweis, rechts daneben, was bisher galt. <b>Fett</b> heißt: neu oder anders – das speichert „Übernehmen“; <span class="orange-text">orange mit ⚠</span>: Claude war unsicher, bitte genau prüfen; grau: bleibt, wie es ist. „Dokument anzeigen“ zeigt das Dokument darunter zum Vergleichen. Stimmt etwas nicht, öffnet „Ändern“ die Felder; solange sie offen sind, speichert ihr „Speichern“ – „Übernehmen“ ist dann ausgeblendet, damit Getipptes nicht verloren geht.`,
      this._anbieter().length && `<b>Details (neu in 1.46):</b> Bringt eine Integration Einzelheiten mit – bei der Kostenaufstellung jede einzelne Zahlung mit Datum, Betrag, Verwendungszweck, Konto und Kategorie –, stehen sie unter dem Eintrag. „Details immer zeigen“ je Bereich (an = aufgeklappt), einzeln über den Pfeil. Knöpfe an einer Zeile entscheiden nur diese Zahlung, die Knöpfe unter dem Eintrag („Alle → …“, „Alle zählen nicht mit“) alle; die Meldung danach nennt die Zahlung und wie viele offen bleiben. Was du ausgeschlossen hast, steht am Ende des Bereichs unter „Verworfen“ (zuletzt Verworfenes oben) – mit „Wiederherstellen“. „In den Kontoauszügen ansehen“ springt zur Buchung.`,
      `Kam ein Dokument aus einer anderen Karte, führt „Zurück zu …“ dorthin.`,
      `<b>Rückfragen an Claude</b> (oben): Jede Rückfrage steht hier als eigener Eintrag – zu einem Dokument, einer Mail (✉) oder aus einer anderen peBs-Karte (Knopf „Claude fragen“, z. B. zu einer Buchung). Solange Claude noch dran ist, steht dabei, wann (geplant für …, beim nächsten Lauf); eine neue Antwort ist <b class="gruen">grün</b> markiert, ihr Anfang steht gleich darunter. Jede Frage zählt orange mit (seit 1.95 auch, solange Claude noch daran arbeitet), bis du die Antwort gesehen hast – Fragen aus anderen Karten zählen zusätzlich dort im Menü, wo du gefragt hast. Aufklappen zeigt den ganzen Eintrag mit Frage und Antwort – derselbe wie unter „Dokumente“ bzw. „E-Mails“, also immer gleich aktuell; dort kannst du auch gleich weiterfragen. Bei Fragen aus anderen Karten springt „Zum Eintrag in …“ zurück, „Entfernen“ löscht die Frage hier und dort. Jede Antwort lässt sich kopieren, teilen oder als Aufgabe anlegen. Hat Claude dabei einen Termin im Kalender verschoben oder geprüft (seit 1.60) oder den Eintrag einer anderen Karte abgehakt (seit 1.68), steht das unter der Antwort – mit „Rückgängig“.`,
      `Grün markiert „neue Antwort von Claude“ an einer Aufgabe: eine ungelesene Antwort auf deine Rückfrage zu diesem Dokument – antippen zeigt sie.`,
      `<b>Rezepte einlösen</b>: Ein erkanntes Rezept steht hier als Aufgabe „Rezept einlösen“ mit dem Tag, bis zu dem es gilt. Abhaken markiert seine Rezepte im Reiter „Rezepte“ als eingelöst – „nichts zu tun“, „nein – mache ich nicht“ oder „ignoriert“ nicht. Geteilte und von Hand eingetragene Rezepte (ohne Dokument) stehen unter „Rezepte einlösen“ – der Kreis davor heißt eingelöst.`,
      e.kontoauszuege && `<b>Zahlungen</b>: Jede Rechnung wird mit peBs Kontoauszüge abgeglichen – nach jedem Import, nach jeder Auswertung und nach dem Start. Findet der Assistent die Zahlung sicher, hakt er die Zahlungsaufgabe selbst ab (Notiz „Automatisch: bezahlt am …“). Sicher heißt: Betrag auf den Cent mit Rechnungsnummer, Empfänger oder Vertragsnummer; die Rechnungsnummer im Verwendungszweck auch bei anderem Betrag (Mahngebühr, Skonto, Teilzahlungen); bei Kartenzahlung vor Ort Betrag mit Cent, gleicher Tag und ähnlicher Name. Ist er sich nicht sicher, steht oben „Für eine Rechnung wurde eine mögliche Zahlung gefunden“ – im Dokument mit „Ja, das ist die Zahlung“ oder „Nein“ entscheiden; „Dokument hier anzeigen“ zeigt die Rechnung gleich dabei. Alles, was zu überweisen ist, steht gesammelt im Reiter „Zahlungen“; dort archiviert „Als bezahlt markieren“ auch gleich Dokument und Mail.`,
      `Erledigtes der letzten 30 Tage steht ganz unten zum Aufklappen – von einem Dokument aber erst, wenn alle seine Aufgaben erledigt sind. Bis dahin bleibt es bei der offenen Aufgabe; hakst du im aufgeklappten Dokument eine ab, bleibt es offen und rückt unter die nächste offene.`,
      `<b>Beantwortete Rückfragen</b> der letzten 30 Tage stehen darunter, ebenfalls zum Aufklappen: Eine Rückfrage wandert dorthin, sobald du ihre Antwort aufgeklappt und wieder zugeklappt hast – abgebrochene und nicht beantwortete ebenso. Fragst du zum selben Eintrag noch einmal, steht er wieder oben.`,
    ]);
    if (tab === "mails") return this._hilfe("mails", "So funktioniert's", [
      `Hier stehen <b>alle eingehenden Mails</b> deines Postfachs, neueste zuerst – auch archivierte und mit Labels, nicht aber Gesendetes und Entwürfe. Geholt wird alle 10 Minuten und sofort, wenn die IMAP-Integration eine neue Mail meldet; „Mails holen“ holt gleich. Im Postfach ändert der Assistent nur etwas, wenn du es per Knopf auslöst: ablegen (Label), löschen, Spam.`,
      `Ein <b>blauer Punkt</b> heißt ungesehen – aufklappen markiert die Mail als gesehen; „Alle als gesehen markieren“ für den Rest. Die Zahl am Reiter zählt die ungesehenen.`,
      `<b>Oben in jeder aufgeklappten Mail</b>: <b>Erledigt</b> nimmt sie aus „Alle“ (sie steht dann unter „Erledigt“ und in der Suche; „Wieder öffnen“ holt sie zurück). Hat sie noch offene Aufgaben, fragt die Karte, ob sie mit abgehakt werden. Eine neue Mail, die du als erledigt markierst, muss Claude nicht mehr auswerten.`,
      `<b>Im Postfach löschen</b> legt die Mail in den Papierkorb deines Postfachs (Gmail hebt sie dort 30 Tage auf), <b>Spam</b> verschiebt sie in den Spam-Ordner (Gmail lernt daraus) – beides nach einer kurzen Rückfrage, und die Mail ist sofort aus dieser Liste weg. „Aus der Liste nehmen“ (unten) entfernt sie dagegen nur hier.`,
      `<b>Claude wertet jede Mail aus</b>: Zusammenfassung, Kategorie, ob du etwas tun <b>musst</b> oder <b>solltest</b> – mit Frist. Diese Aufgaben stehen zusätzlich unter „Zu tun“ (mit ✉) und in der To-do-Liste. Werbung und Newsletter bekommen nur eine kurze Einordnung. Wann Claude auswertet, stellst du unter Einstellungen ein (sofort, stündlich, alle 3 Stunden oder nur bei den geplanten Läufen; nachts nicht).`,
      `<b>Spam-Prüfung</b>: Claude prüft jede Mail auf <b class="rot">Spam</b> und <b class="rot">Phishing</b> – mit Hilfe dessen, was dein Mailserver beim Empfang über den Absender festgestellt hat (DKIM, SPF, DMARC; steht klein unten an der Mail). Bei Verdacht steht ein roter Hinweis mit Grund an der Mail und der Knopf „In den Spam-Ordner verschieben“; der Filter „Spam-Verdacht“ zeigt alle und verschiebt auf Wunsch alle auf einmal.`,
      `<b>Diese Mails abstellen</b>: Claude ermittelt bei jeder Mail, warum sie kommt und wie du sie an der Quelle abstellst. Bei Newslettern reicht „Abmelden“. Kommt sie von einem Konto, einer App oder Website, steht dort, wo du die Benachrichtigung ausschaltest – mit Link zur Einstellungsseite, wenn Claude sie sicher kennt und sie zum Absender gehört. Kommt sie von einem deiner Geräte (z. B. ein Bericht der NAS), steht der Weg dorthin mit einem Knopf zur NAS (über die Synology-Integration). Bei Berichten des Speicher-Analysators zeigt „Bericht auf der NAS anzeigen und abschalten“ deine Berichte (der passende zuerst) – mit <b>E-Mail-Versand aus</b> (der Bericht läuft weiter), <b>Bericht aus</b> bzw. wieder an und <b>Löschen</b>, jeweils nach einer Rückfrage; danach liest der Assistent nach, ob die NAS es übernommen hat. Dafür braucht die Synology-Integration ein Administrator-Konto. Persönliche Mails und Pflichtpost wie Rechnungen bekommen nur eine Zeile. Der Filter „Abstellbar“ zeigt alle Mails, die du so loswerden kannst.`,
      `<b>Von Claude prüfen lassen</b> (oben, mit Anzahl): Mails, die noch nicht ganz geprüft sind – neue, die auf die Auswertung warten, und ältere, denen die Spam-Prüfung oder „Diese Mails abstellen“ noch fehlt. Ein Tipp startet die Prüfung sofort (auch nachts); Claude nimmt je Lauf bis zu 40 Mails, weitere Läufe folgen von selbst. Schon ausgewertete Mails werden dabei nur geprüft – Zusammenfassung und Aufgaben bleiben.`,
      `<b>Vom Newsletter abmelden</b>: Hat eine Mail einen Abmelde-Link (Newsletter, Abo, Werbung), steht oben eine Abmelde-Box. Anklickbar wird sie erst, wenn alles passt: Der Absender ist vom Mailserver bestätigt, Claude sieht keinen Spam und kein Phishing, und der Link ist sauber – verschlüsselt (https), ein Name statt einer IP-Adresse, kein Kurzlink, und er gehört zum Absender oder zu einem bekannten Newsletter-Dienst (z. B. Mailchimp, Brevo, CleverReach). Was geprüft wurde, steht mit ✓ darunter. Bietet der Absender die <b>Ein-Klick-Abmeldung</b> an (wie der Gmail-Knopf „Abbestellen“), meldet Home Assistant dich mit „Jetzt abmelden“ direkt ab – es öffnet sich keine Webseite. Sonst öffnet „Abmeldeseite öffnen“ die Seite des Absenders bzw. „Abmelde-Mail schreiben“ dein Mailprogramm. Bei Spam gibt es bewusst keinen Abmelde-Knopf: Ein Klick bestätigt dort nur, dass deine Adresse gelesen wird. Kommt nach einer Abmeldung trotzdem noch Post von diesem Absender, steht „trotz Abmeldung“ an der Mail. Der Filter „Abmelden möglich“ zeigt alle Mails mit Abmelde-Weg.`,
      `<b>Zuordnen und als Dokument übernehmen</b>: Wähle das Ziel – z. B. peBs Versicherungen &amp; Verträge, Krankenkasse, Strom &amp; Wasser, Fahrtenbuch oder „Nur als Dokument ablegen“ – und was übernommen wird: Anhänge (PDF, Fotos, Office) und/oder der Mailtext als PDF. Das geht wie ein Upload nach Drive und Paperless, wird als Dokument ausgewertet und an die Integration weitergegeben; das Dokument zeigt dann „Aus der E-Mail …“. Was Claude vorschlägt, ist vorausgewählt und markiert.`,
      `<b>Aufgaben gehen mit dem Dokument mit</b>: Ist ein übernommener Anhang ausgewertet, stehen die Aufgaben der Mail beim Dokument (Claude kennt sie dabei) – an der Mail steht dann „Aufgaben beim Dokument“. So steht nichts doppelt unter „Zu tun“, und eine Rechnung wird am Dokument mit peBs Kontoauszüge abgeglichen und dort abgehakt.`,
      `<b>Dexcom</b> (in peBs Medikamente, früher peBs Dexcom Sensorbestand) bekommt seine Mails (Dexcom, Dexcom-Support, DHL zu Dexcom-Sendungen) automatisch – sie brauchen Claude nicht; an der Mail steht, was Dexcom erkannt hat. Andere Mails kannst du ihm über „Zuordnen“ geben. Läuft der Dexcom-Teil von peBs Medikamente noch nicht, gehen sie an peBs Dexcom Sensorbestand.`,
      `<b>In Gmail ablegen</b>: Claude schlägt ein Label vor (vorhandene bevorzugt). Zum <b>Suchen</b> einfach ins Feld tippen – darunter erscheinen die passenden vorhandenen Labels zum Antippen (Teile reichen, Reihenfolge egal, z. B. „vers kfz“); steht ein Label fest, siehst du seine Unterlabels. Grün heißt vorhanden, orange neu. „Ablegen“ setzt es – fehlt es, wird es angelegt –, auf Wunsch nimmt es die Mail aus dem Posteingang.`,
      `<b>Ähnliche Mails</b> (unten in jeder Mail): „Ähnliche Mails suchen“ zeigt alle Mails vom selben Absender mit gleichem Betreff – Zahlen und Datum dürfen sich unterscheiden – oder auf Wunsch alles von diesem Absender. Mit <b>„Eigener Betreff mit *“</b> steht der Betreff der Mail in einem Feld: ändere ihn und setze <b>*</b> für alles, was sich ändern darf (z. B. „… Container * in Container Manager wurde unerwartet beendet“), dann „Suchen“ oder Enter. Gesucht wird im ganzen Gmail-Konto – Posteingang, Archiv und alle Labels; Papierkorb und Spam nicht, dort liegen sie ja schon (höchstens 300 auf einmal, neueste zuerst). Du siehst Datum, Betreff, Absender und die Anzahl und kannst einzelne abwählen. Erst dann: <b>alle ablegen</b> (unter dem Label, das oben bei „In Gmail ablegen“ steht – samt „aus dem Posteingang nehmen“), <b>alle erledigt</b>, <b>alle als Dokument</b> (mit dem Ziel aus „Zuordnen“), <b>alle im Postfach löschen</b> oder <b>alle in den Spam</b> – jeweils nach einer Rückfrage mit der Anzahl. Erledigt und als Dokument gibt es nur für Mails in der Liste.`,
      `<b>Mehrere markieren</b> (neu in 1.80): Vor jeder Mail steht ein Kästchen. Sobald eins angekreuzt ist, erscheint unten eine Leiste für alle markierten: <b>Erledigt</b> (mit „Rückgängig“; bei offenen Aufgaben mit Rückfrage), <b>Ablegen …</b> (ein Label für alle oder „Wie Claude vorschlägt“ – jede Mail unter ihr vorgeschlagenes Label; auf Wunsch gleich als erledigt markieren), <b>Gesehen</b> bzw. <b>Ungesehen</b>, <b>Löschen</b> (Papierkorb des Postfachs) und unter <b>Mehr …</b> Spam, als Dokument übernehmen, ausblenden, neu auswerten, aus der Liste nehmen. Löschen, Spam, Übernehmen und Herausnehmen fragen vorher nach. „Alle markieren“ über der Liste kreuzt alle an, die gerade zu sehen sind (höchstens 300); nach Ablegen und Gesehen bleiben die Kreuze stehen, damit du gleich weitermachen kannst.`,
      `<b>Alle in dieser Auswahl bearbeiten</b> (neu in 1.75): Hast du gesucht oder einen Filter gewählt – etwa „Paket“ unter „Ungesehen“ –, steht über der Liste „Alle N bearbeiten …“. Aufgeklappt siehst du alle Treffer (bis 300, neueste zuerst) mit Datum, Betreff und Absender und kannst einzelne abwählen oder „Alle abwählen“. Mit Suchwort und Filter „Alle“ holt „auch im ganzen Gmail-Konto suchen“ dazu, was nicht (mehr) in der Liste steht – Gmail sucht dabei ganze Wörter, auch im Text. Dann wie bei „Ähnliche Mails“: <b>Label</b> eintippen oder Claudes häufigsten Vorschlag antippen und <b>„Alle ablegen“</b> (auf Wunsch aus dem Posteingang), <b>alle erledigt</b>, <b>alle als Dokument</b> (Ziel darüber), <b>alle im Postfach löschen</b> oder <b>alle in den Spam</b> – jeweils nach einer Rückfrage mit der Anzahl. Ändert sich Suche oder Filter, ist wieder alles angehakt.`,
      `<b>Rückfrage an Claude</b> und <b>Kopieren, Teilen, Als Aufgabe</b> funktionieren wie bei Dokumenten – etwa „Ist das schon bezahlt?“.`,
      `„Ganzen Text anzeigen“ zeigt den gespeicherten Text (Links nur als Adresse der Seite, damit nichts versehentlich angetippt wird); „In Gmail öffnen“ zeigt die Original-Mail. „Neu auswerten“ lässt Claude noch einmal ran – auf Wunsch auch sofort und nachts.`,
      `<b>Noch in Gmail?</b> Bei jedem Abruf sieht der Assistent nach, ob jede Mail der Liste noch in Gmail liegt – alle 10 Minuten von selbst und sofort mit „Mails holen“ oder ⟳ oben (im Reiter E-Mails). Liegt sie im <b>Papierkorb</b>, im <b>Spam-Ordner</b> oder ist sie <b>endgültig gelöscht</b>, heißt der Knopf unten „In Gmail nicht zu öffnen, da …“ mit dem Grund; oben in der Mail steht derselbe Grund, bei Papierkorb und Spam mit einem Link zu diesem Ordner in Gmail, und in der Liste ein Hinweis wie „im Gmail-Papierkorb“. Solche Mails wertet Claude nicht mehr aus. Holst du eine in Gmail zurück, ist „In Gmail öffnen“ beim nächsten Abruf wieder da. Wann zuletzt nachgesehen wurde, steht klein unten an der Mail.`,
      `Filter: ungesehen, mit Aufgaben, wichtig, wartet auf Claude, Abmelden möglich, zugeordnet, Werbung &amp; Newsletter, Spam-Verdacht, erledigt, ausgeblendet. „Ausblenden“ nimmt eine Mail aus „Alle“, „Aus der Liste nehmen“ ganz heraus – im Postfach bleibt sie bei beiden unverändert.`,
      `Die Liste hält Mails ${esc(String(this._pf().aufbewahren || 45))} Tage (Werbung 14 Tage) – mit offenen Aufgaben oder Rückfragen länger. Ihr Text liegt in Home Assistant und geht zur Auswertung an Claude; IBANs und lange Nummern werden dabei unkenntlich gemacht.`,
    ]);
    if (tab === "rezepte") return this._hilfe("rezepte", "So funktioniert's", [
      `Hier stehen deine <b>Rezepte</b> mit dem Tag, bis zu dem du sie einlösen kannst – offene zuerst, nach Ablauf geordnet. <b class="orange">Orange</b> heißt: in höchstens 7 Tagen, <b class="rot">rot</b>: abgelaufen. Eingelöste stehen zugeklappt darunter und fallen nach 120 Tagen aus der Liste.`,
      `<b>So kommen Rezepte hierher</b> – drei Wege: <b>1.</b> Screenshot der E-Rezept-App oder Foto bzw. PDF des Rezeptausdrucks hochladen oder in den Import-Ordner „${esc(ordnerName(e.import_ordner))}“ legen. Claude erkennt das Rezept bei der Auswertung (Medikament, Menge, Praxis, Ausstellung, für wen), legt die Aufgabe „Rezept einlösen“ an und trägt es hier ein. <b>2.</b> In der E-Rezept-App (oder einer anderen App) „Teilen“ → Home Assistant – das können die Home-Assistant-Apps für Android und iPhone; was dabei ankommt, steht unten unter „Zuletzt geteilt“. <b>3.</b> „Rezept eintragen“ oben.`,
      `<b>Einlösbar bis</b>: Steht es auf dem Rezept oder im Screenshot („einlösbar bis …“), gilt das. Sonst rechnet der Assistent: Kassenrezept 28 Tage nach der Ausstellung, Privatrezept 3 Monate – dann steht „(berechnet)“ dabei. Ein abgelaufenes Kassenrezept geht meist noch bis 3 Monate nach der Ausstellung als Privatrezept (du zahlst selbst); das steht dann am Rezept. Bei Entlass-, BtM- und T-Rezepten rechnet der Assistent nicht – trag das Datum dort von Hand ein.`,
      `<b>Eingelöst</b> hakt das Rezept ab – die Aufgabe „Rezept einlösen“ seines Dokuments gleich mit (Notiz „Automatisch: in der Rezeptliste als eingelöst markiert“). Umgekehrt genauso: Hakst du die Aufgabe unter „Zu tun“ oder in der To-do-Liste ab, gelten ihre Rezepte als eingelöst. „Wieder offen“ bzw. die Aufgabe wieder öffnen nimmt beides zurück. Zeigt ein Screenshot ein Rezept als eingelöst, übernimmt die Auswertung das auch.`,
      `Rezepte ohne eigene Aufgabe – geteilte und von Hand eingetragene – stehen unter „Zu tun“ › „Rezepte einlösen“; der Kreis davor markiert sie als eingelöst. Läuft eins bald ab oder ist es abgelaufen, steht das auch oben in der Kopfzeile.`,
      `<b>peBs Medikamente</b> (falls eingerichtet): Markierst du ein Rezept als eingelöst – hier, unter „Zu tun“ oder über seine Aufgabe –, bucht peBs Medikamente die Menge in den Bestand des passenden Artikels (Medikament, Stärke, für wen). Was dort passiert ist, steht am Rezept in <b class="gruen">Grün</b> („Im Bestand: +100 Tabletten …“); <b class="orange">orange</b> heißt, es ließ sich nicht sicher zuordnen – in peBs Medikamente unter „Heute › Rezept zuordnen“ den Artikel wählen. „Wieder offen“ nimmt den Zugang dort zurück. Schon vorher eingelöste Rezepte werden nicht nachgebucht.`,
      `<b>Ändern</b> (bzw. <b>Ergänzen</b>, wenn ein geteiltes Rezept noch keinen Namen hat): Medikament, Menge, Dosierung, Praxis, für wen, Art, Ausstellung und Ablauf. Was du änderst, bleibt – eine spätere Auswertung ergänzt nur noch Leeres. „Einlösbar bis“ leer lassen heißt: berechnen. <b>Entfernen</b> nimmt das Rezept nach einer Rückfrage aus der Liste; das Dokument bleibt. Entfernst du ein Dokument, gehen seine Rezepte mit – geteilte und geänderte bleiben.`,
      `<b>Teilen aus der E-Rezept-App</b>: Die Home-Assistant-App schickt nur Text und Links, keine Bilder. Ob dabei der Name des Medikaments mitkommt, siehst du unter „Zuletzt geteilt“. Fehlt er, steht das Rezept mit seiner Rezept-ID da – „Ergänzen“ trägt Namen und Datum nach. Kommt später der Screenshot dazu, führt der Assistent beides über die Rezept-ID (oder Medikament und Ausstellung) zu einem Rezept zusammen. Abschalten: Einstellungen › E-Rezepte.`,
      `<b>Zugangscode</b>: Mit Rezept-ID und Zugangscode (64 Zeichen) lässt sich ein E-Rezept einlösen. Den Zugangscode entfernt der Assistent aus allem Geteilten, bevor er etwas speichert, und Claude schreibt ihn bei der Auswertung nicht ab. Home Assistant selbst hebt geteilte Inhalte wie jedes Ereignis einige Tage in seiner Datenbank auf – wer das nicht möchte, trägt in configuration.yaml unter <code>recorder: exclude: event_types:</code> den Eintrag <code>mobile_app.share</code> ein.`,
      `Der Sensor <b>„Rezepte offen“</b> (sensor.pebs_assistent_rezepte) zählt die offenen Rezepte und nennt den nächsten Ablauf – für eine Kachel oder eine eigene Erinnerung. Die Medikamente stehen nicht im Verlauf der Datenbank. In Paperless steht in der Notiz des Dokuments, welche Rezepte darin erkannt wurden.`,
    ]);
    if (tab === "einstellungen") return this._hilfe("einstellungen", "So funktioniert's", [
      `<b>Liste „Zu tun“</b> (neu in 1.43): wie die Aufgaben beim Öffnen stehen – „Nach Frist“ (überfällig, nächste 7 Tage, später, ohne Frist) oder „Neueste zuerst“ (was zuletzt dazukam, oben, nach Tagen). Das gilt für deinen Home-Assistant-Benutzer auf allen Geräten; über der Liste lässt sich jederzeit umschalten, und „Als Standard“ dort merkt die gerade gezeigte.`,
      `<b>Einsortieren</b>: „Aus“ lässt alles im Import-Ordner, deine übrigen Ordner in Drive werden dann gar nicht angesehen. „Vorschlag“ nennt nach der Auswertung einen Ordner, du legst per Knopf ab (im Dokument unter „Ablage &amp; Abschluss“ oder mit „Alle einsortieren“ oben in der Liste). „Automatisch“ legt gleich ab und legt fehlende Ordner an. Auf Wunsch bekommt die Datei dabei einen Namen wie „JJJJ-MM-TT Absender – Inhalt“ – beim Einsortieren von Hand lässt sich der Name je Dokument ändern, auch wenn das hier aus ist.`,
      `<b>Direkt in Drive ablegen</b>: Ist der Schalter an, wird alles, was du in den Import-Ordner legst, ${this._beob()?.ruhe_min || 5} Minuten nach der letzten Änderung importiert. Ein Unterordner wird ein Dokument (Seiten nach Namen sortiert); was beim Einschalten schon dort liegt, bleibt liegen, ebenso Ordner mit „_“ vorne (z. B. „_Originale“, „_Unsortiert“ von peBs Ordnerstruktur).`,
      `<b>Dubletten</b> (neu in 1.87): Dieselbe Datei oder derselbe erkannte Text wie bei einem Dokument in Paperless wird von selbst gelöscht und nur gemeldet – ohne Aufgabe. Gefragt wird nur, wenn es nicht sicher ist. Das gilt auch für Dateien im Import-Ordner, die gleich schon importiert sind (bis 1.86 kamen sie nach „_Duplikate“; was dort liegt, bleibt). Die letzten stehen unter „Dubletten“ in den Einstellungen, mit „Zurückholen“. Bei mehr als ${DUB_ZEIGEN} Meldungen blendet „Alle … anzeigen“ jede einzelne ein; der Sammelknopf bestätigt nur, was du siehst (neu in 1.107).`,
      `<b>Datei zu groß für Paperless</b> (neu in 1.93): Paperless macht aus jeder Seite ein Bild und lehnt mehr als 179 Megapixel ab. Der Assistent verkleinert die Datei dann selbst, sendet sie neu und ersetzt danach die große Datei in Drive. Ist nur die Seite riesig (manche Scan-Apps legen sie mehrere Meter groß an), wird nur das Seitenmaß kleiner, das Bild bleibt scharf. Was gemacht wurde, steht am Dokument unter „Ablage &amp; Abschluss“.`,
      `<b>Word und Excel</b> (neu in 1.93): Kann Paperless eine Office-Datei nicht in ein PDF umwandeln, versucht es der Assistent von selbst noch bis zu zweimal – oft startet LibreOffice auf der NAS nur zu langsam.`,
      `<b>Liegen gebliebene Dateien</b> (neu in 1.93): Was beim Einschalten schon im Import-Ordner lag, holt „Doch importieren“ unter „Dateien direkt in Synology Drive ablegen“ nach.`,
      `<b>Direkt in Paperless</b>: Ist der Schalter an, sieht der Assistent alle 2 Minuten nach, was neu in Paperless ist und nicht den Tag „${esc(e.import_tag || "HA-Import")}“ trägt – also nicht von ihm kam (Scan-App, Mail-Regel von Paperless, Hochladen in Paperless). Er lädt das Original, legt eine Kopie in den Import-Ordner und lässt es auswerten; die Auswertung trägt er wie bei eigenen Uploads in Paperless ein (Titel, Absender, Typ, Datum, Tags, Notiz). Was schon in der Liste steht (gleiches Paperless-Dokument oder gleicher Inhalt), überspringt er. Beim ersten Start nimmt er die letzten 3 Tage mit, nach dem Wiedereinschalten nur, was danach kommt. Höchstens ${this._d?.paperless_eingang?.max_tag || 20} am Tag von selbst – mehr steht unter „Nicht übernommen“ mit „Doch übernehmen“.`,
      `<b>Altbestand in Paperless einmal durchsehen</b> (neu in 1.56): „Durchsicht starten“ merkt sich alle Dokumente in Paperless ohne den Tag „${esc(e.import_tag || "HA-Import")}“, die nicht in der Liste stehen – die zuletzt hinzugefügten zuerst – und übernimmt sie in Schüben zu 15, frühestens alle 3,5 Stunden, sobald Claude den vorigen Schub ausgewertet hat. Ausgewertet wird wie bei neuen Dokumenten (Aufgaben, Weitergabe, Angaben in Paperless), nur ohne Kopie nach Drive. Das Tageslimit für „direkt in Paperless“ gilt dafür nicht. Der Balken zeigt, wie weit es ist; „Weitergegeben“ und „Gefunden“ zählen, was dabei herauskam. Was nicht ging (Dateityp, leer, schon in der Liste, nicht mehr in Paperless), steht unter „Übersprungen“.`,
      `<b>Import-Ordner wechseln</b> (Einstellungen der Integration unter Geräte &amp; Dienste): Der Inhalt des bisherigen Ordners zieht in den neuen um. Nichts wird überschrieben – gleiche Namen bekommen „ (2)“, gleichnamige Ordner wie „_Originale“ werden zusammengeführt –, die Dokumente in der Liste behalten ihre Datei, und der alte Ordner wird gelöscht, wenn danach nichts mehr darin liegt. Was im neuen Ordner schon liegt, wird nicht importiert. Den Stand zeigt „Dateien direkt in Synology Drive ablegen“.`,
      `<b>Scans ohne Texterkennung</b> (neu in 1.49): Ist der Schalter an, prüft der Assistent jedes PDF, das ankommt, auf Seiten ohne Text. Hat es welche, ersetzt er die Datei in Drive durch die Fassung aus Paperless mit dessen Texterkennung – nur wenn Paperless dort etwas erkannt hat, die Seitenzahl gleich ist und niemand die Datei in Drive seit dem Import geändert hat. Das Original bleibt in Paperless. Ältere Dokumente lässt er, wie sie sind.`,
      `<b>PDFs mit Passwort</b> (neu in 1.57): Hinterlegte Passwörter probiert der Assistent bei jedem PDF mit Passwort, das ankommt – hochgeladen, im Import-Ordner, als Mail-Anhang oder direkt in Paperless. Passt eins, bekommen Drive und Paperless die Fassung ohne Passwort; lag die Datei schon im Import-Ordner, wird sie dort ersetzt, kam sie direkt in Paperless an, kommt die alte dort in den Papierkorb. Passt keins, wartet das Dokument mit einem Hinweis, bis du das Passwort hinterlegst. Die Passwörter werden verschlüsselt übertragen, liegen nur in Home Assistant und werden nirgends angezeigt – auch Claude bekommt sie nie.`,
      `<b>E-Rezepte</b>: Ist der Schalter an, kommt in die Rezeptliste (Reiter „Rezepte“), was du in der Home-Assistant-App aus der E-Rezept-App an Home Assistant teilst – oder was eine Rezept-ID bzw. einen Rezept-Link trägt. Alles andere, was du teilst (etwa Links für eigene Automationen), bleibt unberührt; der Zugangscode wird vorher entfernt.`,
      `<b>Weitergabe</b> zeigt, welche peBs-Integrationen Dokumente vom Assistenten bekommen (✓ = eingerichtet).`,
      `<b>Haushalt – Geburtsdaten</b> (neu in 1.70): Je Person aus Home Assistant ein Geburtsdatum. Claude bekommt daraus das aktuelle Alter und prüft Altersregeln selbst – ein Schreiben, das für ein Kind gar nicht gilt (z. B. Zuzahlungen, von denen Kinder unter 18 befreit sind), kommt dann ohne Aufgabe als „nichts zu tun“, mit dem Grund. Mehr in der zugeklappten Erklärung im Abschnitt.`,
      `<b>Termine im Kalender</b> (neu in 1.60): Ist der Schalter an, darf Claude bei Rückfragen in deine Google-Kalender sehen – über die Google-Integration von Home Assistant, mit deren Anmeldung – und einen Termin verschieben, wenn du in der Frage ausdrücklich darum bittest („verschieb“, „verleg“, „änder“ … zusammen mit „Termin“ oder „Kalender“). Darunter wählst du, welche Kalender Claude sehen darf; „änderbar“ bzw. „nur lesen“ ist die Freigabe in Google. Geändert werden nur Beginn und Ende einzelner eigener Termine ohne Gäste, ohne Nachricht an andere; Serientermine, Einladungen anderer, Termine mit Gästen und Geburtstage nennt Claude dir nur. Jede Änderung steht unter der Antwort, mit Link in Google Kalender und „Rückgängig“ (nur solange niemand den Termin inzwischen anders geändert hat).`,
      `<b>E-Mail-Postfach</b>: Der Assistent nutzt den Zugang einer IMAP-Integration (bei Gmail mit App-Passwort) und holt alle 10 Minuten und bei jeder neuen Mail. Beim Einschalten kommen die Mails der letzten 3 Tage; „Ältere Mails dazuholen“ holt ab einem Tag deiner Wahl. Wann Claude neue Mails auswertet: sofort (10 Minuten sammeln), höchstens stündlich, höchstens alle 3 Stunden oder nur bei den geplanten Läufen – nachts und kurz vor einem geplanten Lauf nie extra; „Von Claude prüfen lassen“ im Reiter E-Mails startet auf Wunsch sofort. Anhänge, die Claude als Dokument vorschlägt, übernimmst du per Knopf oder automatisch. Im Postfach ändert der Assistent nur etwas auf deinen Knopfdruck: Label setzen, in den Papierkorb, in den Spam-Ordner.`,
      `<b>Anweisung für Claude</b>: In den Claude-Aufgaben steht nur ein kurzer, fester Text mit den Sicherheitsregeln (welche Dienste erlaubt sind, keine Mails, nichts bezahlen, keine persönlichen Daten ins Web). Die eigentliche Arbeitsanweisung holt Claude bei jedem Lauf mit dem Dienst „anweisung“ – sie kommt mit jedem Update der Integration, du musst nichts mehr einfügen. Verlangt sie etwas gegen die festen Regeln, tut Claude es nicht und meldet es. Hier steht sie zum Nachlesen, dazu, ob der letzte Lauf sie geholt hat. Gib den Aufgaben nur die Verbindung ha-mcp – ohne Gmail, Kalender und andere Verbindungen kann auch ein präpariertes Dokument Claude zu nichts anderem bringen.`,
      `<b>Auswertung sofort</b>: Mit Token und Startadresse der Claude-Aufgabe beginnt die Auswertung direkt nach dem Hochladen, sonst zu den geplanten Zeiten. Der Token wird verschlüsselt übertragen und nirgends angezeigt.`,
      `Dieselbe Claude-Aufgabe beantwortet auch die <b>Rückfragen an Claude</b> aus peBs Versicherungen &amp; Verträge und peBs Hausanalyse Live. Für „sofort“ bitten diese Integrationen den Assistenten, sie zu starten – mit diesem Token, der kurzen Sammelpause und der Grenze an Starts je Stunde; läuft gerade ein Lauf, kommt der Start direkt danach. Ohne Token beantwortet Claude sie beim nächsten geplanten Lauf. Die Antworten stehen in der Karte der jeweiligen Integration. Ebenso die Fragen aus allen anderen peBs-Karten (Knopf „Claude fragen“) – die laufen über den Assistenten selbst.`,
      `<b>Zahlungen</b>: Nach jedem Import in peBs Kontoauszüge, nach jeder Auswertung, nach dem Start und spätestens alle 6 Stunden werden alle Rechnungen mit den Buchungen verglichen; „Jetzt abgleichen“ startet das sofort. Gefundene Rechnungen bekommen in Paperless den Tag „${esc(e.bezahlt_tag || "Bezahlt")}“ (Name oder aus: Einstellungen → Geräte &amp; Dienste → peBs Assistent → Konfigurieren, leer = kein Tag).`,
      `„Paperless und Drive prüfen“ testet beide Verbindungen, ohne Ordner aufzulisten. Zugänge, Ordner, Tags und wer die Karte sehen darf: Einstellungen → Geräte &amp; Dienste → peBs Assistent → Konfigurieren.`,
    ]);
    return this._hilfe("dokumente", "So funktioniert's", [
      `Alle hochgeladenen und importierten Dokumente – auch solche, die direkt in Paperless ankamen („von Paperless“) –, neueste zuerst. Die Suche findet Titel, Absender und Inhalt; die Filter zeigen etwa nur neue Antworten, Dokumente mit Aufgaben oder mit Problemen. Abgeschlossene stehen unter dem Filter <b>Abgeschlossen</b> – die Suche findet sie auch dann.`,
      `Der Status zeigt, wo ein Dokument gerade ist: hochgeladen → in Drive → bei Paperless (Texterkennung) → wartet auf die Auswertung → ausgewertet, abgelegt oder weitergegeben.`,
      `<b>Textebene</b> (neu in 1.49, unter „Ablage &amp; Abschluss“ beim Ort in Drive): Hat ein PDF Seiten ohne Text, holt der Assistent den Text aus Paperless – sobald Paperless mit der Texterkennung fertig ist, ersetzt er die Datei in Drive durch dessen Fassung mit Textebene. „Text aus Paperless ergänzt“ heißt: Die Datei in Drive ist jetzt durchsuchbar. „Mit Textebene“: Sie hatte schon Text, etwa aus der Texterkennung der Scan-App. „Nicht ergänzt“ nennt den Grund – Paperless hat auf diesen Seiten auch nichts erkannt, die Seitenzahl wich ab, die Datei in Drive wurde inzwischen geändert (dann bleibt sie, wie sie ist) oder Paperless bzw. Drive waren dreimal nicht erreichbar; im letzten Fall versucht es „Erneut versuchen“ noch einmal. Das Original bleibt immer in Paperless; Name und Ort in Drive ändern sich nicht.`,
      `<b>PDF mit Passwort</b> (neu in 1.57): Passt keins der hinterlegten Passwörter (Einstellungen → „PDFs mit Passwort“), steht das Dokument mit „Passwort fehlt“ in der Liste und wartet – Drive und Paperless bekommen noch nichts. „Passwort hinterlegen“ führt zu den Einstellungen, danach geht es von selbst weiter; „Ohne Entsperren weiter“ verarbeitet es mit Passwort wie früher. Ein entsperrtes Dokument nennt bei den Hinweisen, mit welchem Passwort. Ältere PDFs mit Passwort, die schon in Paperless liegen – auch unter „Zu entscheiden“ –, zeigt die Vorschau mit <b>Entsperren und neu einlesen</b>: Die Fassung ohne Passwort kommt als neues Dokument, übernimmt Titel, Absender, Typ und Tags aus Paperless, und die alte kommt überall weg (in Paperless in den Papierkorb).`,
      `Antippen klappt das Dokument auf: Zusammenfassung, was zu tun ist (grün, sobald das Nötige erledigt ist), Eckdaten, <b>Verarbeitet und weitergeleitet an</b> (neu in 1.85: alle Integrationen und Bereiche, in denen es angekommen ist) und der Ort in Drive. „Ansehen“ öffnet die Datei über Home Assistant – auch unterwegs ohne VPN.`,
      `<b>Was steht drauf?</b> (neu in 1.103): Wurde der Text nicht oder nur unsicher erkannt, steht oben im Dokument das Bild mit Eingabefeldern darunter – Zählerstand für peBs Strom &amp; Wasser oder freier Text für Claude.`,
      `<b>Für</b> (neu in 1.47): unter den Eckdaten, für wen das Dokument ist – von Claude erkannt, per Tipp auf einen Namen änderbar („niemand Bestimmtes“, „automatisch“). Danach richtet sich peBs Kostenaufstellung: Ausgaben wie Arzt, Zahnarzt, Kleidung oder Mittagessen zählen dort bei dieser Person; der Knopf daneben zeigt Gruppe und Kategorie.`,
      `Das aufgeklappte Dokument trägt einen kräftigen Rahmen und gleitet sanft an den oberen Rand. Ein anderes offenes Dokument klappt dabei zu, ohne dass die Liste springt; erneutes Antippen klappt es zu und lässt es an seinem Platz.`,
      `<b>Vorher → nachher</b> bei Beitrags- oder Preisanpassung, neuem Abschlag, neuer Miete oder Rente: ganz oben im Dokument alter und neuer Betrag mit dem Datum, ab dem er gilt, daneben der Unterschied – <b class="rot">rot</b> = teurer bzw. weniger Einnahme, <b class="gruen">grün</b> = günstiger bzw. mehr Einnahme, mit Prozent und aufs Jahr gerechnet. Dasselbe farbige Kästchen steht in der Liste und bei den Aufgaben, die Zeile auch beim Kopieren, Teilen, in der To-do-Liste und in der Notiz in Paperless.`,
      `Steht der alte Betrag nicht im Schreiben, sucht Claude ihn bei der Auswertung gleich selbst: zuerst in früheren Schreiben zum selben Vertrag in Paperless (über Vertrags- oder Kundennummer, „vorher: … (Paperless 426)“), sonst die letzte Abbuchung in peBs Kontoauszüge („vorher: Abbuchung …“). Zahlt der Arbeitgeber – etwa bei einer Direktversicherung –, gibt es keine Abbuchung; dann sieht Claude nur in Paperless nach, auch in der letzten Gehaltsabrechnung. Findet Claude nichts Sicheres, bleibt der Vergleich weg und unter „Hinweis“ steht, wo gesucht wurde. Stimmt etwas nicht, per Rückfrage nachhaken – die Antwort trägt den Vergleich oben ein. Ältere Dokumente bekommen ihn mit „Neu auswerten“.`,
      `<b>Rückfrage an Claude</b>: Frage oder Auftrag eintippen und wählen, wann – sofort, in ein paar Stunden, heute Mittag oder Abend, morgen früh oder mit dem nächsten Lauf. Claude liest dafür bei Bedarf in peBs Kontoauszüge und Paperless (nur lesen) und antwortet hier; vorgeschlagene Zustände übernimmst du mit einem Tipp. <b>Termine</b> (seit 1.60): Claude sieht in deinen Google-Kalendern nach und verschiebt einen Termin, wenn du ausdrücklich darum bittest („Verschieb den Termin auf …“) – was geändert wurde, steht unter der Antwort, mit „Rückgängig“; eine dazugehörige Aufgabe hakt Claude ab.`,
      `<b>Kopieren, Teilen, Als Aufgabe</b> unter der Auswertung: mit Absender, Datum, Art, vorher → nachher, Zusammenfassung, was zu tun ist, allen Aufgaben (mit muss/sollte und Frist), Eckdaten, Hinweis und Zahlung. Als Aufgabe: Titel = Dokument und was zu tun ist, Notiz = alles davon, Tag #Dokumente.`,
      `Unter jeder <b>Antwort von Claude</b> dieselben Knöpfe: Kopieren nimmt nur die Antwort, Teilen und Als Aufgabe auch Dokument, Frage, Vorschläge und Quellen. Nach dem Anlegen steht in der Leiste „Als Aufgabe angelegt: …“ mit Link – auf jedem Gerät (die Aufgabe merkt sich in peBs Familienaufgaben ab 1.13.0, aus welchem Eintrag sie kommt; erledigt mit „erledigt“ dahinter, gelöscht ohne Hinweis; vorher angelegte nur auf dem Gerät, mit dem sie angelegt wurden).`,
      `<b>Rechnungen</b> (Filter): alle Rechnungen mit dem Stand ihrer Zahlung – zu bestätigen zuerst, dann überfällig, offen, Lastschrift erwartet und bezahlt; darüber „Alle · Offen · Zu bestätigen · Bezahlt“, wann zuletzt abgeglichen wurde und welchen Zeitraum die Kontoauszüge abdecken. Rechnungen, die älter sind als die erste Buchung, ohne gefundene Zahlung zählen zu „Bezahlt“ als „vermutlich erledigt“ (neu in 1.64). Als Rechnung zählt jedes ausgewertete Dokument mit Betrag, das eine Zahlung erwartet – auch ohne Aufgabe (Lastschrift, Beitragsrechnung, Kaufbeleg, Erstattung), nicht aber Preiserhöhungen oder reine Informationen.`,
      `<b>Mögliche Zahlung prüfen (neu in 1.52):</b> Bei „Mögliche Zahlung gefunden – ist es diese?“ stehen das Rechnungsdatum (auch oben bei den Eckdaten), die Fälligkeit und der Empfänger der Rechnung, und jede mögliche Zahlung zeigt alles aus dem Kontoauszug: <b>Empfänger</b>, den ganzen Buchungstext, Konto, Art (z. B. SEPA-Lastschrift), Kategorie, Vertrag und Notiz. Bucht PayPal bei Bank oder Karte ab, ist der Empfänger dein PayPal-Konto („Empfänger: PayPal … (für …)“) – zuordnen gehört die Rechnung zur Zahlung, mit der der Empfänger das Geld bekommen hat, also zur Zahlung im PayPal-Konto. Deren Abbuchung bei der Bank ist eine Umbuchung und wird nie vorgeschlagen; nur wenn die Zahlung im PayPal-Konto in den Kontoauszügen fehlt, steht die Lastschrift von PayPal für sie (orange erklärt). Seit 1.62 zeigt „Dokument hier anzeigen“ im Kasten die Rechnung gleich dort, über den möglichen Zahlungen – nicht erst unten mit „Ansehen“ (bei einer Mail ihren Text).`,
      `<b>Zahlung im Dokument</b>: grün „Bezahlt am …“ mit Buchung, Konto und warum sie passt – bei abweichendem Betrag auch die Differenz (z. B. 3,50 € mehr durch eine Mahngebühr), bei Teilzahlungen „Teilweise bezahlt“. „In den Kontoauszügen ansehen“ springt zur Buchung in peBs Kontoauszüge, wo die Rechnung ebenfalls steht (mit Link hierher). „Zuordnung lösen“ nimmt eine falsche Zuordnung weg: automatisch abgehakte Aufgaben werden wieder offen, und diese Buchung wird der Rechnung nicht noch einmal zugeordnet. Unsichere Treffer stehen als „Mögliche Zahlung gefunden“ mit „Ja, das ist die Zahlung“ und „Nein“ da.`,
      `<b>Ablage &amp; Abschluss</b> (unten im aufgeklappten Dokument): Die Leiste zeigt den Ablauf – hochgeladen → Paperless → ausgewertet → Aufgaben → einsortiert → abgeschlossen. Darunter Ordner (passende vorhandene Ordner zum Antippen) und Dateiname, dann <b>Einsortieren &amp; abschließen</b>, <b>Nur einsortieren</b> oder <b>Nur abschließen</b>. Sind noch Aufgaben offen, fragt die Karte, ob sie mit abgehakt werden.`,
      `Schon einsortiert: <b>Anderer Ordner / Name</b> verschiebt oder benennt um, <b>Zurück in den Import-Ordner</b> macht das Einsortieren rückgängig – dafür angelegte, jetzt leere Ordner werden gelöscht. Direkt danach geht das auch mit „Rückgängig“ in der Meldung oben. Ein eben abgeschlossenes Dokument bleibt sichtbar, bis du es zuklappst.`,
      this._d?.einstellungen?.einsortieren !== "aus" && `<b>Alle einsortieren</b> (oben in der Liste, solange Dokumente mit Ordner-Vorschlag im Import-Ordner liegen): Liste prüfen, einzelne abwählen, dann in einem Rutsch einsortieren – auf Wunsch gleich abgeschlossen, wenn nichts mehr zu tun ist (offene Aufgaben werden dabei nie abgehakt). <b>Vorschläge holen</b> lässt Claude die Dokumente ohne Ordner-Vorschlag noch einmal ansehen.`,
      `<b>Ausnahmen und Altersgrenzen</b> (neu in 1.70): Nennt ein Schreiben eine Ausnahme, die für die Person gilt – etwa „Kinder unter 18 sind von Zuzahlungen befreit“ –, legt Claude dafür keine Aufgabe an; das Dokument steht bei „nichts zu tun“, der Grund unter „Was ist zu tun?“. Dafür braucht Claude das Alter: Einstellungen › „Haushalt – Geburtsdaten“. Ist unklar, ob eine Bedingung zutrifft, beginnt die Aufgabe mit „Nur falls …“. Ergibt eine <b>Rückfrage</b>, dass eine Aufgabe nicht nötig ist, schlägt Claude für sie „nichts zu tun“ vor (nicht „erledigt“ – das hieße, du hättest sie getan); nach „Übernehmen“ steht auch das Dokument bei „nichts zu tun“ und kommt bei „Alle abschließen“ mit.`,
      `<b>Mehrere markieren</b> (neu in 1.82): Vor jedem Dokument steht ein Kästchen. Sobald eins angekreuzt ist, erscheint unten eine Leiste für alle markierten: <b>Abschließen</b> (aus der Liste nehmen, mit „Rückgängig“; bei offenen Aufgaben mit der Frage, ob sie abgehakt werden), <b>Ablegen …</b> (alle in einen Ordner – auch schon einsortierte – oder „Wie Claude vorschlägt“, jedes in seinen Ordner), <b>Neu auswerten</b> und unter <b>Mehr …</b> die Person („Für“), Erneut versuchen (bei Problemen) und Entfernen (fragt nach, auf Wunsch auch in Paperless und Drive). „Alle markieren“ über der Liste kreuzt alle an, die gerade zu sehen sind – erst suchen oder filtern, dann alle markieren. Es gilt nur, was zu sehen ist: Ändert sich Suche oder Filter, fallen die Kreuze der ausgeblendeten Dokumente weg.`,
      `<b>Dokumente ohne Aufgabe schließen sich selbst ab</b> (seit 1.105 jedes, vorher nur ab 90 Tage alte): Ist nichts zu tun, kommt ein Dokument etwa eine halbe Stunde nach der Auswertung von selbst unter „Abgeschlossen“. Oben in der Liste steht dann, wie viele es waren – mit <b>Ansehen</b> und <b>Alle zurückholen</b>. In der Liste bleibt, was noch einen Blick braucht (offene Zahlung, Problem, neue Antwort, noch nicht einsortiert), was kein Datum hat und was du zurückgeholt hast oder neu auswerten lässt. Rechnungen ohne Buchung zählen im Reiter Zahlungen weiter mit. Abschalten: Einstellungen › „Alte Dokumente“.`,
      `<b>Alle mit „nichts zu tun“ abschließen</b> (neu in 1.65): Tragen Dokumente „nichts zu tun“, steht oben in der Liste, wie viele es sind. <b>Alle abschließen …</b> zeigt sie zum Prüfen – einzelne abwählen, dann mit „N Dokumente abschließen“ in einem Rutsch aus der Liste nehmen. Sie stehen danach unter „Abgeschlossen“ und in der Suche, mit Auswertung und Antworten; in Paperless und Drive ändert sich nichts (was im Import-Ordner liegt, bleibt dort), eine erwartete Lastschrift wird weiter gesucht. Direkt danach holt <b>Rückgängig</b> in der Meldung oben alle zurück, später „Wieder in die Liste“ im Dokument. Mit Suche oder im Filter „Im Import-Ordner“ gilt es nur für die Dokumente dieser Auswahl. Nicht dabei ist, was noch einen Blick braucht – das steht beim Abwählen darunter: eine Zahlung, die noch offen oder zu bestätigen ist, eine neue Antwort oder laufende Rückfrage an Claude, etwas „zu entscheiden“, ein Problem, ein Dokument in Arbeit und, solange Einsortieren an ist, was noch im Import-Ordner liegt (dafür „Alle einsortieren“ mit „danach abschließen“).`,
      `„Neu auswerten“ lässt Claude das Dokument noch einmal ansehen (ein abgeschlossenes kommt dabei zurück in die Liste), „Erneut versuchen“ wiederholt fehlgeschlagene Schritte.`,
      `„Entfernen“ löscht den Eintrag samt Auswertung, Aufgaben und Antworten aus der Liste – zum bloßen Wegräumen besser „Abschließen“. In Paperless oder Drive wird nur gelöscht, wenn du das dabei ankreuzt.`,
    ]);
  }

  // ------------------------------------------------------------------ Bedienung

  _verdrahten() {
    const r = this.shadowRoot;
    this._entDoksEinsetzen();
    this._ploEinsetzen();
    r.querySelectorAll("[data-aktion]").forEach((el) => el.addEventListener("click", (ev) => {
      // Nur das innerste Element mit data-aktion handelt (ab 1.62.2) – ein Chip im Kopf eines Eintrags springt, ohne
      // dass der Kopf dabei auf- oder zuklappt.
      if (ev.target instanceof Element && ev.target.closest("[data-aktion]") !== el) return;
      ev.preventDefault();
      this._klick = el; // was angetippt wurde, bleibt beim Neuzeichnen an seinem Platz (nur im selben Durchlauf)
      try { this._aktion(el); } finally { this._klick = null; }
    }));
    r.querySelectorAll("input[type=file]").forEach((el) => el.addEventListener("change", () => { this._dateienDazu([...(el.files || [])]); el.value = ""; }));
    const zone = r.querySelector(".hochladen");
    if (zone) {
      zone.addEventListener("dragover", (ev) => { ev.preventDefault(); zone.classList.add("ueber"); });
      zone.addEventListener("dragleave", () => zone.classList.remove("ueber"));
      zone.addEventListener("drop", (ev) => { ev.preventDefault(); zone.classList.remove("ueber"); this._dateienDazu([...(ev.dataTransfer?.files || [])]); });
    }
    const zus = r.querySelector("input[name=zusammen]");
    if (zus) zus.addEventListener("change", () => { this._zusammen = zus.checked; this._render(); });
    const titel = r.querySelector("input[name=titel]");
    if (titel) titel.addEventListener("input", () => { this._titel = titel.value; });
    // Suchfelder bleiben beim Neuzeichnen stehen (ab 1.75.0, data-feld-bleibt) – deshalb nur einmal verdrahten
    const suche = r.querySelector("input[name=suche]");
    if (suche && !suche.__pebsSuche) {
      suche.__pebsSuche = true;
      suche.addEventListener("input", () => {
        this._suche = suche.value;
        const x = suche.parentElement?.querySelector("button.x");
        if (x) x.hidden = !suche.value;
        clearTimeout(this._st);
        this._st = setTimeout(() => this._sucheZeichnen(suche), 250);
      });
    }
    const umb = r.querySelector("input[name=umbenennen]");
    if (umb) umb.addEventListener("change", async () => { await this._dienst("einstellungen", { umbenennen: umb.checked }, false); this._ladenBald(); });
    const beob = r.querySelector("input[name=beobachten]");
    if (beob) beob.addEventListener("change", async () => { await this._dienst("einstellungen", { beobachten: beob.checked }, false); this._meldung("Gespeichert."); setTimeout(() => this._laden(), 1500); });
    const plEin = r.querySelector("input[name=paperless_eingang]");
    if (plEin) plEin.addEventListener("change", async () => { await this._dienst("einstellungen", { paperless_eingang: plEin.checked }, false); this._meldung("Gespeichert."); setTimeout(() => this._laden(), 1500); });
    const rzTeilen = r.querySelector("input[name=rezepte_teilen]");
    if (rzTeilen) rzTeilen.addEventListener("change", async () => { await this._dienst("einstellungen", { rezepte_teilen: rzTeilen.checked }, false); this._meldung("Gespeichert."); setTimeout(() => this._laden(), 1500); });
    // ab 1.70: Geburtsdaten (Einstellungen › Haushalt) – je Feld beim Ändern speichern, leer = entfernen
    r.querySelectorAll("input[name=geburtsdatum]").forEach((feld) => feld.addEventListener("change", async () => {
      const erg = await this._dienst("einstellungen", { geburtsdaten: { [feld.dataset.name]: feld.value || "" } });
      if (!erg) return;
      if (erg.ok === false) { this._meldung(erg.fehler || "Nicht gespeichert.", true); return; }
      this._meldung(feld.value ? `Geburtsdatum für ${feld.dataset.name} gespeichert.` : `Geburtsdatum für ${feld.dataset.name} entfernt.`);
      setTimeout(() => this._laden(), 800);
    }));
    const alte = r.querySelector("input[name=alte-abschliessen]");
    if (alte) alte.addEventListener("change", async () => { await this._dienst("einstellungen", { alte_abschliessen: alte.checked }, false); this._meldung("Gespeichert."); setTimeout(() => this._laden(), 1500); });
    const textebene = r.querySelector("input[name=textebene]");
    if (textebene) textebene.addEventListener("change", async () => { await this._dienst("einstellungen", { textebene: textebene.checked }, false); this._meldung("Gespeichert."); setTimeout(() => this._laden(), 1500); });
    const termine = r.querySelector("input[name=termine]");
    if (termine) termine.addEventListener("change", async () => { await this._dienst("einstellungen", { termine: termine.checked }, false); this._meldung("Gespeichert."); setTimeout(() => this._laden(), 1500); });
    r.querySelectorAll("input[name=termin-kalender]").forEach((kb) => kb.addEventListener("change", async () => {
      const aus = [...r.querySelectorAll("input[name=termin-kalender]")].filter((x) => !x.checked).map((x) => x.value);
      await this._dienst("einstellungen", { termine_aus: aus }, false);
      this._meldung("Gespeichert.");
      setTimeout(() => this._laden(), 1500);
    }));
    // Rezept eintragen bzw. ändern: Eingaben mitschreiben (übersteht das Neuzeichnen)
    r.querySelectorAll("[data-rezept-feld]").forEach((el) => el.addEventListener(el.tagName === "SELECT" || el.type === "date" ? "change" : "input", () => {
      if (this._rezeptForm) this._rezeptForm.werte[el.dataset.rezeptFeld] = el.value;
    }));
    r.querySelectorAll("select.vt-wahl").forEach((el) => el.addEventListener("change", () => {
      if (el.value) this._korrigieren(el.dataset.dok, el.dataset.domain, el.dataset.tun, el.dataset.eintrag || "", el.value);
    }));
    r.querySelectorAll("select.st-wahl").forEach((el) => el.addEventListener("change", async () => {
      const ziel = { id: el.dataset.dok, aufgabe: el.dataset.aufgabe };
      const vorher = el.dataset.vorher || "offen";
      const neu = el.value;
      el.blur();
      // Was „Rückgängig“ wiederherstellt: zurückgestellt bis …, sonst der Zustand davor
      const zurueck = vorher === "spaeter" && el.dataset.spaeter ? { spaeter: el.dataset.spaeter } : { status: vorher };
      if (neu === "spaeter") { // ab 1.61.0: erst den Tag wählen – ein Tipp darauf stellt zurück
        el.value = vorher;
        this._spaeterForm = { key: `${ziel.id}:${ziel.aufgabe}`, tag: "", zurueck: vorher === "spaeter" || STATUS_ABSCHLUSS.includes(vorher) ? zurueck : { spaeter: "" } };
        this._zielSetzen(`[data-anker="spaeter:${CSS.escape(this._spaeterForm.key)}"]`);
        this._render();
        return;
      }
      const r2 = await this._dienst("aufgabe", { ...ziel, status: neu });
      if (r2 && !r2.ok) this._meldung(r2.fehler || "Nicht gespeichert.", true);
      else if (r2 && neu !== vorher) {
        // Ab 1.59.0 mit Meldung: Ein Abschluss nimmt die Aufgabe aus der Liste – „Rückgängig“ holt den alten Zustand
        this._statusZurueck = { daten: { ...ziel, ...zurueck }, text: zurueck.spaeter ? `Wieder zurückgestellt – kommt ${tagText(zurueck.spaeter)} wieder.` : `Wieder „${STATUS_NAME[vorher] || vorher}“.` };
        const text = STATUS_ABSCHLUSS.includes(neu) ? `Abgeschlossen: „${STATUS_NAME[neu]}“.` : `Zustand: „${STATUS_NAME[neu] || neu}“.`;
        this._meldung(text, false, { name: "status-zurueck", dok: ziel.id, text: "Rückgängig" });
      }
      this._ladenBald();
    }));
    // „später …“ (ab 1.61.0): eigener Tag – übersteht das Neuzeichnen
    r.querySelectorAll('input[name="spaeter-datum"]').forEach((el) => ["input", "change"].forEach((art) => el.addEventListener(art, () => { if (this._spaeterForm) this._spaeterForm.tag = el.value; })));
    const mSuche = r.querySelector("input[name=mail-suche]");
    if (mSuche && !mSuche.__pebsSuche) {
      mSuche.__pebsSuche = true;
      mSuche.addEventListener("input", () => {
        this._mailSuche = mSuche.value;
        const x = mSuche.parentElement?.querySelector("button.x");
        if (x) x.hidden = !mSuche.value;
        clearTimeout(this._mst);
        this._mst = setTimeout(async () => {
          this._mSammelNeu(); // „Alle in dieser Auswahl bearbeiten“: neue Auswahl
          await this._mailsLaden();
          if (this._mSammel?.gmail) this._mSammelGmailLaden();
          this._sucheZeichnen(mSuche);
        }, 350);
      });
    }
    const wahl = (el) => this._mailWahlVon(this._mailFinden(el.dataset.mail) || { id: el.dataset.mail });
    r.querySelectorAll("select[name=m-ziel]").forEach((el) => el.addEventListener("change", () => { wahl(el).ziel = el.value; el.blur(); this._render(); }));
    r.querySelectorAll("input[name=m-anhang]").forEach((el) => el.addEventListener("change", () => { const w = wahl(el); if (el.checked) w.anhaenge.add(Number(el.value)); else w.anhaenge.delete(Number(el.value)); }));
    r.querySelectorAll("input[name=m-pdf]").forEach((el) => el.addEventListener("change", () => { wahl(el).mail_pdf = el.checked; }));
    r.querySelectorAll("input[name=m-archiv]").forEach((el) => el.addEventListener("change", () => { wahl(el).archivieren = el.checked; }));
    // Label suchen: beim Tippen die passenden vorhandenen Labels unter dem Feld zeigen
    r.querySelectorAll("input[data-label-feld]").forEach((el) => {
      const neu = () => { wahl(el).label = el.value; this._labelInfoNeu(el.dataset.labelFeld); };
      el.addEventListener("input", neu);
      el.addEventListener("focus", () => { this._labelsLaden(); neu(); });
    });
    this._labelChipsVerdrahten(r);
    // ab 1.75.0: „Alle in dieser Auswahl bearbeiten“ – Abwählen ändert nur Zahl und Knöpfe (ohne Neuzeichnen bleiben
    // Liste, Rollstand und Fokus, wo sie sind)
    r.querySelectorAll("input[data-msammel]").forEach((el) => el.addEventListener("change", () => {
      const s = this._mSammel;
      if (!s) return;
      if (el.checked) s.aus.delete(el.dataset.msammel); else s.aus.add(el.dataset.msammel);
      if (s.frage) { s.frage = null; this._render(); return; }
      this._mSammelKnoepfeNeu();
    }));
    // ab 1.80.0: Mails ankreuzen – die Leiste steht unter der Liste, deshalb verrutscht nichts
    r.querySelectorAll("input[data-mmark]").forEach((el) => el.addEventListener("change", () => {
      const s = this._mMark;
      if (el.checked && s.ids.size >= MARK_MAX) { el.checked = false; this._meldung(`Höchstens ${MARK_MAX} Mails auf einmal.`, true); return; }
      if (el.checked) s.ids.add(el.dataset.mmark); else s.ids.delete(el.dataset.mmark);
      s.frage = null;
      if (!s.ids.size) this._mMarkLeeren();
      const id = el.dataset.mmark;
      this._render();
      this.shadowRoot.querySelector(`input[data-mmark="${CSS.escape(id)}"]`)?.focus({ preventScroll: true });
    }));
    // ab 1.82.0: Dokumente ankreuzen
    r.querySelectorAll("input[data-dmark]").forEach((el) => el.addEventListener("change", () => {
      const s = this._dMark;
      const id = el.dataset.dmark;
      if (el.checked) s.ids.add(id); else s.ids.delete(id);
      s.frage = null;
      if (!s.ids.size) this._dMarkLeeren();
      this._render();
      this.shadowRoot.querySelector(`input[data-dmark="${CSS.escape(id)}"]`)?.focus({ preventScroll: true });
    }));
    r.querySelectorAll("input[name=dmark-abhaken]").forEach((el) => el.addEventListener("change", () => { this._dMark.abhaken = el.checked; }));
    r.querySelectorAll("input[name=dmark-abschliessen]").forEach((el) => el.addEventListener("change", () => { this._dMark.abschliessen = el.checked; }));
    r.querySelectorAll("input[name=mmark-abhaken]").forEach((el) => el.addEventListener("change", () => { this._mMark.abhaken = el.checked; }));
    r.querySelectorAll("input[name=mmark-erledigt]").forEach((el) => el.addEventListener("change", () => { this._mMark.erledigt = el.checked; }));
    const msGmail = r.querySelector("input[name=msammel-gmail]");
    if (msGmail) msGmail.addEventListener("change", () => {
      const s = this._mSammel;
      if (!s) return;
      s.gmail = msGmail.checked;
      s.frage = null;
      this._mSammelGmailLaden();
    });
    r.querySelectorAll("input[data-aehnlich]").forEach((el) => el.addEventListener("change", () => {
      const s = this._aehnlich;
      if (!s) return;
      if (el.checked) s.aus.delete(el.dataset.aehnlich); else s.aus.add(el.dataset.aehnlich);
      s.frage = null;
      this._render();
    }));
    r.querySelectorAll("input[name=aehnlich-postfach]").forEach((el) => el.addEventListener("change", () => {
      const s = this._aehnlich;
      if (s) this._aehnlichLaden(s.mail, s.art, el.checked, s.art === "muster" && s.daten ? s.muster : null);
    }));
    // Eigener Betreff mit „*“: mittippen (ohne neu zu zeichnen), Enter sucht
    r.querySelectorAll("input[name=aehnlich-muster]").forEach((el) => {
      el.addEventListener("input", () => { if (this._aehnlich) this._aehnlich.muster = el.value; });
      el.addEventListener("keydown", (ev) => {
        if (ev.key !== "Enter") return;
        ev.preventDefault();
        const s = this._aehnlich;
        if (s) this._aehnlichLaden(s.mail, "muster", s.postfach, el.value);
      });
    });
    if (r.querySelector("input[data-label-feld]") && !this._labelListe().length) this._labelsLaden();
    // Abmeldeseite bzw. Abmelde-Mail: der Link öffnet sich wie gewohnt, die Karte merkt sich nur, dass er geöffnet wurde
    r.querySelectorAll("a[data-abmelden-link]").forEach((el) => el.addEventListener("click", () => {
      this._dienst("mail", { id: el.dataset.abmeldenLink, aktion: "abmelden" }).then((r2) => {
        if (r2 && !r2.ok) this._meldung(r2.fehler || "Nicht gemerkt.", true);
        this._ladenBald();
      });
    }));
    const postfach = r.querySelector("select[name=postfach]");
    if (postfach) postfach.addEventListener("change", async () => {
      const wert = postfach.value;
      if (wert && !window.confirm("Dieses Postfach im Assistenten einschalten? Alle eingehenden Mails (ab den letzten 3 Tagen) erscheinen dann im Reiter E-Mails, und Claude wertet sie aus – nur lesend. Im Postfach ändert sich nur etwas, wenn du es per Knopf auslöst (ablegen, löschen, Spam).")) { postfach.value = this._d?.postfach?.quelle || ""; return; }
      const r2 = await this._dienst("einstellungen", { postfach: wert });
      if (r2?.ok) this._meldung(wert ? "Postfach eingeschaltet – die ersten Mails erscheinen in etwa einer Minute." : "Postfach ausgeschaltet.");
      else if (r2) this._meldung(r2.fehler || "Nicht gespeichert.", true);
      setTimeout(() => this._laden(), 2000);
    });
    const aufbewahren = r.querySelector("select[name=mail-aufbewahren]");
    if (aufbewahren) aufbewahren.addEventListener("change", async () => {
      const r2 = await this._dienst("einstellungen", { mail_aufbewahren: Number(aufbewahren.value) });
      if (r2?.ok) this._meldung("Gespeichert."); else if (r2) this._meldung(r2.fehler || "Nicht gespeichert.", true);
      setTimeout(() => this._laden(), 1500);
    });
    r.querySelectorAll("textarea[name=frage]").forEach((el) => el.addEventListener("input", () => { (this._entwurf[el.dataset.dok] ||= {}).text = el.value; }));
    r.querySelectorAll("select[name=wann]").forEach((el) => el.addEventListener("change", () => { (this._entwurf[el.dataset.dok] ||= {}).wann = el.value; }));
    r.querySelectorAll("input, textarea, select").forEach((el) => {
      if (el.__pebsBlur) return; // Suchfelder bleiben beim Neuzeichnen stehen – nur einmal
      el.__pebsBlur = true;
      el.addEventListener("blur", () => { if (this._spaeter) setTimeout(() => { if (!["INPUT", "TEXTAREA", "SELECT"].includes(this.shadowRoot.activeElement?.tagName)) this._render(); }, 200); });
    });
    r.querySelectorAll("[data-feld]").forEach((el) => el.addEventListener(el.type === "checkbox" ? "change" : "input", () => {
      (this._form[el.dataset.key] ||= {})[el.dataset.feld] = el.type === "checkbox" ? el.checked : el.value;
    }));
    r.querySelectorAll("input[data-ordner-feld]").forEach((el) => {
      const neu = () => this._ordnerInfoNeu(el.dataset.ordnerFeld);
      el.addEventListener("input", neu);
      el.addEventListener("focus", neu);
    });
    this._ordnerChipsVerdrahten(r);
    this._belegVerdrahten(r); // ab 1.106.0
    r.querySelectorAll("input[name=sammel-dok]").forEach((el) => el.addEventListener("change", () => {
      if (el.checked) this._sammelAus.delete(el.dataset.dok); else this._sammelAus.add(el.dataset.dok);
      this._render();
    }));
    const sa = r.querySelector("input[name=sammel-abschliessen]");
    if (sa) sa.addEventListener("change", () => { this._sammelAbschliessen = sa.checked; });
    // „Alle mit „nichts zu tun“ abschließen“ (ab 1.65.0): nur den Knopf anpassen – ohne Neuzeichnen bleiben die Liste
    // und der Fokus, wo sie sind
    r.querySelectorAll("input[name=nichts-dok]").forEach((el) => el.addEventListener("change", () => {
      if (el.checked) this._nichtsAus.delete(el.dataset.dok); else this._nichtsAus.add(el.dataset.dok);
      const n = [...r.querySelectorAll("input[name=nichts-dok]")].filter((x) => x.checked).length;
      const knopf = r.querySelector("button[data-aktion=nichts-los]");
      if (knopf) { knopf.disabled = !n; knopf.innerHTML = this._nichtsKnopfText(n); }
    }));
    // Ordner nur für „Alle einsortieren“ – nicht für „Alle mit „nichts zu tun“ abschließen“ (.nichts, ab 1.65.0)
    if (r.querySelector("input[data-ordner-feld]") || r.querySelector(".sammel.offen:not(.nichts)")) this._ordnerLaden();
    if (this._tab === "dokumente" || (["zu_tun", "zahlungen", "steuer"].includes(this._tab) && this._aufAufgabe)) this._vorschauenSignieren();
    if (this._entsOffen().some((x) => x.e.bild)) this._entBilderSignieren();
  }

  async _vorschauenSignieren() {
    const jetzt = Date.now();
    const auswahl = ["zu_tun", "zahlungen", "steuer"].includes(this._tab) ? this._dokumente().filter((d) => this._aufAufgabe?.startsWith(`${d.id}:`)) : this._gefiltert().slice(0, 40);
    const offen = auswahl.filter((d) => d.paperless_ok && !(this._signiert.get(`v:${d.id}`)?.bis > jetzt));
    if (!offen.length) return;
    await Promise.all(offen.map(async (d) => {
      try {
        const r = await this._hass.callWS({ type: "auth/sign_path", path: `/api/${DOMAIN}/vorschau/${d.id}`, expires: 3600 });
        this._signiert.set(`v:${d.id}`, { pfad: r.path, bis: jetzt + 3500 * 1000 });
      } catch (_err) { /* ohne Vorschau weiter */ }
    }));
    this._renderSchonend();
  }

  async _dateienDazu(dateien) {
    for (const datei of dateien) {
      let d = datei;
      if (BILD.test(d.name) && !/\.hei[cf]$/i.test(d.name) && d.size > 8 * 1024 * 1024) d = await this._verkleinern(d);
      if (d.size > MAX_BYTES) { this._meldung(`„${d.name}“ ist größer als 15 MB.`, true); continue; }
      const eintrag = { datei: d, name: d.name, vorschau: "" };
      if (BILD.test(d.name) && !/\.hei[cf]$/i.test(d.name)) eintrag.vorschau = URL.createObjectURL(d);
      this._stapel.push(eintrag);
    }
    this._fortschritt = [];
    this._render();
  }

  async _verkleinern(datei) {
    try {
      const bild = await createImageBitmap(datei, { imageOrientation: "from-image" });
      const faktor = Math.min(1, 3500 / Math.max(bild.width, bild.height));
      const leinwand = document.createElement("canvas");
      leinwand.width = Math.round(bild.width * faktor);
      leinwand.height = Math.round(bild.height * faktor);
      leinwand.getContext("2d").drawImage(bild, 0, 0, leinwand.width, leinwand.height);
      const blob = await new Promise((ok) => leinwand.toBlob(ok, "image/jpeg", 0.88));
      return blob ? new File([blob], datei.name.replace(/\.[^.]+$/, "") + ".jpg", { type: "image/jpeg" }) : datei;
    } catch (_err) {
      return datei;
    }
  }

  async _senden() {
    if (this._sendet || !this._stapel.length) return;
    const url = this._d?.einstellungen?.hochladen_url || `/api/${DOMAIN}/hochladen`;
    const n = this._stapel.length;
    const nurSeiten = this._stapel.every((s) => BILD.test(s.name) || /\.pdf$/i.test(s.name));
    const zusammen = n > 1 && this._zusammen && nurSeiten;
    const stapel = zusammen ? zufall(16) : "";
    const titel = (this.shadowRoot.querySelector("input[name=titel]")?.value || this._titel || "").trim();
    const ziel = this._hochladenZiel();
    const k = this._kontext;
    const herkunft = k?.zurueck ? { pfad: k.zurueck, text: k.herkunft || k.zurueckText || "" } : null;
    const ids = [];
    this._sendet = true;
    this._fortschritt = [];
    this._render();
    let ok = 0;
    for (let i = 0; i < n; i++) {
      const s = this._stapel[i];
      const form = new FormData();
      form.append("datei", s.datei, s.name);
      if (zusammen) { form.append("stapel", stapel); form.append("nr", String(i + 1)); form.append("anzahl", String(n)); }
      if (titel && (zusammen || n === 1)) form.append("titel", titel);
      if (ziel?.ziel) form.append("ziel", ziel.ziel);
      if (herkunft) { form.append("herkunft", herkunft.pfad); form.append("herkunft_text", herkunft.text); }
      this._fortschritt.push({ text: `⏳ ${s.name} …` });
      this._render();
      let r;
      try {
        const antwort = this._hass.fetchWithAuth
          ? await this._hass.fetchWithAuth(url, { method: "POST", body: form })
          : await fetch(url, { method: "POST", body: form, headers: { Authorization: `Bearer ${this._hass.auth.data.access_token}` } });
        r = await antwort.json();
      } catch (err) {
        r = { ok: false, fehler: err?.message || String(err) };
      }
      const letzte = this._fortschritt[this._fortschritt.length - 1];
      if (r.ok) { ok++; if (r.id) ids.push(r.id); letzte.text = `✓ ${s.name}${r.fertig === false ? "" : r.erkannt ? ` – ${r.erkannt}` : " – übertragen, Auswertung folgt"}`; }
      else { letzte.text = `✗ ${s.name}: ${r.fehler || "Fehler"}`; letzte.fehler = true; if (zusammen) break; }
    }
    this._sendet = false;
    if (ok === n) {
      this._stapel.forEach((s) => s.vorschau && URL.revokeObjectURL(s.vorschau));
      this._stapel = [];
      this._titel = "";
      this._tab = "dokumente";
      this._filter = "alle";
      this._suche = "";
      this._hochZiel = null;
      // Mit Ziel bzw. aus einer anderen Karte: das neue Dokument gleich aufklappen – dort geht es weiter. Es steht erst
      // nach dem Neuladen in der Liste; dann rollt es ins Bild (aus einer anderen Karte an den oberen Rand).
      if (ziel && ids.length) {
        this._offen = ids[ids.length - 1];
        this._zielSetzen(`[data-anker="dok:${CSS.escape(this._offen)}"]`, k ? "oben" : "anfang", 6000);
      }
      if (k?.art === "hochladen" && ids.length) k.hochgeladen = true;
    }
    this._render();
    this._ladenBald();
  }

  /* Neue Antworten (und nicht beantwortete Rückfragen) als gelesen melden – in der Karte bleiben sie markiert und unter
     „Rückfragen an Claude“ stehen, bis der Eintrag wieder zu ist. Auch für Fragen aus anderen Karten. */
  _antwortenGelesen(dokId) {
    const d = this._rfEintraege().find((x) => x.id === dokId) || this._mailFinden(dokId);
    for (const x of d?.auftraege || []) {
      if (["beantwortet", "fehler"].includes(x.status) && !x.gelesen && !this._neuGezeigt.has(x.id)) {
        this._neuGezeigt.set(x.id, dokId);
        this._dienst("auftrag", { auftrag: x.id, aktion: "gelesen" }, false);
      }
    }
  }

  /* Nach dem Zuklappen gelten die Antworten eines Dokuments als gesehen. */
  _gezeigteAufraeumen() {
    const offen = new Set([this._offen, String(this._aufAufgabe || "").split(":")[0]].filter(Boolean));
    for (const [auftrag, dok] of this._neuGezeigt) if (!offen.has(dok)) this._neuGezeigt.delete(auftrag);
  }

  /* Ein Dokument mit neuer Antwort zeigen: unter der Aufgabe in „Zu tun“ (key) oder im Reiter Dokumente. */
  _antwortZeigen(dok, key = null, block = "anfang") {
    if (!key && String(dok).startsWith("m") && this._mailFinden(dok)) { this._mailZeigen(dok); return; }
    if (key) { this._aufAufgabe = key; } else { this._tab = "dokumente"; this._offen = dok; }
    this._entfernenFrage = null;
    this._antwortenGelesen(dok);
    this._gezeigteAufraeumen();
    // Die neue Antwort steht oben im aufgeklappten Dokument – Aufgabe bzw. Dokument gleiten ins Bild (block „oben“:
    // an den oberen Rand, für den Sprung-Link „neue Antwort von Claude“ in der Kopfzeile, ab 1.58.1)
    this._zielSetzen(key ? `[data-anker="block:${CSS.escape(key)}"]` : `[data-anker="dok:${CSS.escape(dok)}"]`, block);
    this._render();
  }

  async _oeffnen(id) {
    try {
      const r = await this._hass.callWS({ type: "auth/sign_path", path: `/api/${DOMAIN}/datei/${id}`, expires: 300 });
      window.open(r.path, "_blank", "noopener");
    } catch (err) {
      this._meldung(`Öffnen nicht möglich: ${err?.message || err}`, true);
    }
  }

  // Ergebnis für die Rückmeldung am Knopf: true = gespeichert, Text = nicht gespeichert (mit Grund)
  async _tokenSpeichern() {
    const adresse = (this.shadowRoot.querySelector("input[name=adresse]")?.value || "").trim();
    const token = (this.shadowRoot.querySelector("input[name=token]")?.value || "").trim();
    const nein = (text) => { this._meldung(text, true); return text; };
    if (!adresse && !token) return nein("Bitte Token und/oder Startadresse eintragen.");
    const daten = {};
    if (adresse) daten.adresse = adresse;
    this._letzterFehler = "";
    if (token) {
      const s = await this._dienst("schluessel_vorbereiten");
      if (!s) return this._letzterFehler || false;
      const block = Uint8Array.from(atob(s.schluessel), (c) => c.charCodeAt(0));
      const t = new TextEncoder().encode(token);
      if (t.length > block.length) return nein("Der Token ist zu lang.");
      daten.id = s.id;
      daten.wert = btoa(String.fromCharCode(...t.map((b, i) => b ^ block[i])));
    }
    const r = await this._dienst("schluessel_setzen", daten);
    if (r?.ok) {
      this._meldung(r.sofort?.aktiv ? "Gespeichert – neue Dokumente werden jetzt sofort ausgewertet." : "Gespeichert.");
      this._ladenBald();
      return true;
    }
    if (r) return nein(r.fehler || "Nicht gespeichert.");
    return this._letzterFehler || false;
  }

  async _aktion(el) {
    const a = el.dataset.aktion;
    const dok = el.dataset.dok;
    if (this._nurTab()) {
      if (a === "tab" && el.dataset.wert === this._tab) return;
      if (["tab", "rechnungen", "ents-zeigen", "rueckfragen-zeigen", "antworten"].includes(a)) { this._imAssistenten(); return; }
      if (a === "zeige" && dok) { this._imAssistenten(dok); return; }
      if (a === "zeige-mail" && dok) {
        // Mails mit Zahlung stehen in dieser Liste – dort aufklappen; andere nur im Assistenten (Reiter E-Mails)
        if (this._zahlungsEintraege().some((x) => x.id === dok)) {
          this._aufAufgabe = `${dok}:${ZL}`;
          this._zielSetzen(`[data-anker="block:${CSS.escape(this._aufAufgabe)}"]`);
          this._render();
        } else this._meldung("Diese Mail steht im Persönlichen Assistenten unter „E-Mails“.");
        return;
      }
    }
    if (a === "ablesen-auf" || a === "ablesen-zu") { // „Was steht drauf?“ (ab 1.103.0)
      this._ablesenAuf = a === "ablesen-auf" ? dok : "";
      delete this._form[`ablesen:${dok}`];
      this._render();
      return;
    }
    if (a === "ablesen" || a === "ablesen-zurueck") {
      const zurueck = a === "ablesen-zurueck";
      const daten = { id: dok };
      if (zurueck) daten.zurueck = true;
      else for (const f of this.shadowRoot.querySelectorAll(`[data-key="${CSS.escape(`ablesen:${dok}`)}"][data-feld]`)) daten[f.dataset.feld] = f.value.trim();
      await this._sp.speichern(el, async () => {
        const r = await this._dienst("ablesen", daten);
        if (!r?.ok) { if (r) this._meldung(r.fehler || "Nicht gespeichert.", true); return r?.fehler || this._letzterFehler || false; }
        delete this._form[`ablesen:${dok}`];
        this._ablesenAuf = "";
        this._meldung(r.text, false, zurueck ? null : { name: "ablesen-zurueck", dok, text: "Rückgängig" });
        this._ladenBald();
        return true;
      }, zurueck ? { ok: "✓ Zurückgenommen" } : {});
      return;
    }
    if ((a === "person" || a === "person-auto") && dok) { // „Für“: Person wählen bzw. zurück auf automatisch (ab 1.47.0)
      const daten = a === "person-auto" ? { id: dok, automatisch: true } : { id: dok, person: el.dataset.wert || "" };
      await this._sp.speichern(el, async () => {
        const r = await this._dienst("person", daten);
        if (!r?.ok) return r?.fehler || this._letzterFehler || false;
        const d = this._dokumente().find((x) => x.id === dok);
        if (d) {
          d.person = r.person;
          if (a === "person-auto") delete d.fuer_hand; else d.fuer_hand = daten.person;
        }
        if (this._hass?.services?.pebs_kostenaufstellung) {
          // die Kostenaufstellung rechnet nach dem Signal neu (sammelt etwa 45 Sekunden) – Chip danach neu holen
          this._meldung(`${r.text || "Gespeichert."} Die Kostenaufstellung zieht in etwa einer Minute nach.`);
          for (const ms of [50000, 80000]) setTimeout(() => { this._kostenZeit = 0; this._kostenLaden(); }, ms);
        }
        this._renderSchonend();
        return true;
      }, a === "person-auto" ? { ok: "✓ Automatisch" } : {});
      return;
    }
    // ---------------------------------------------------------------- Reiter und Kasten „Steuer“ (ab 1.66.0)
    if (a === "steuer-jahr") {
      this._steuerJahr = Number(el.dataset.wert) || null;
      this._aufAufgabe = null;
      this._steuerForm = null;
      this._render();
      return;
    }
    if (a === "steuer-bereich") {
      this._zielSetzen(`[data-anker="st-gruppe:${CSS.escape(el.dataset.wert || "")}"]`, "oben");
      this._render();
      return;
    }
    if (a === "steuer-zeigen") {
      this._tab = "steuer";
      this._steuerJahr = Number(el.dataset.wert) || null;
      this._aufAufgabe = null;
      this._zielSetzen('[data-anker="st-kopf"]', "oben");
      this._render();
      return;
    }
    if (a === "steuer-form" && dok) {
      this._steuerFormOeffnen(dok, el.dataset.key || `box:${dok}`);
      this._zielSetzen(`[data-anker="st-form:${CSS.escape(dok)}"]`);
      this._render();
      return;
    }
    if (a === "steuer-abbrechen") {
      this._steuerForm = null;
      this._render();
      return;
    }
    if (a === "steuer-posten-dazu" || a === "steuer-posten-weg") {
      this._steuerFormLesen(el.closest(".steuer-form"));
      const f = this._steuerForm;
      if (!f) return;
      if (a === "steuer-posten-weg") f.posten.splice(Number(el.dataset.wert), 1);
      else if (f.posten.length < STEUER_MAX_POSTEN) {
        // zweiter Posten einer Aufteilung: die Hälfte des ersten vorschlagen (Unfallversicherung: beruflich/privat)
        const erster = f.posten[0];
        const betrag = Number(String(erster?.betrag || "").replace(/\./g, "").replace(",", "."));
        if (f.posten.length === 1 && betrag > 0) {
          const halb = Math.round(betrag * 50) / 100;
          erster.betrag = halb.toFixed(2).replace(".", ",");
          erster.anteil = 50;
          f.posten.push({ bereich: erster.bereich === "werbungskosten" ? "vorsorge" : "werbungskosten", betrag: (Math.round((betrag - halb) * 100) / 100).toFixed(2).replace(".", ","), hinweis: "", anteil: 50 });
        } else f.posten.push({ bereich: "sonstiges", betrag: "", hinweis: "" });
      }
      this._render();
      return;
    }
    if (a === "steuer-speichern" && dok) {
      this._steuerFormLesen(el.closest(".steuer-form"));
      const f = this._steuerForm;
      if (!f) return;
      const daten = {
        aktion: "setzen", id: dok, relevant: true, art: f.art || "beleg", hinweis: f.hinweis || "", jaehrlich: !!f.jaehrlich,
        posten: f.posten.map((p) => ({ bereich: p.bereich, ...(String(p.betrag ?? "").trim() ? { betrag: String(p.betrag).trim() } : {}), ...(p.hinweis ? { hinweis: p.hinweis } : {}), ...(p.anteil ? { anteil: p.anteil } : {}) })),
      };
      if (f.jahr) daten.jahr = Number(f.jahr);
      await this._sp.speichern(el, async () => {
        const r = await this._dienst("steuer", daten);
        if (!r?.ok) return r?.fehler || this._letzterFehler || false;
        if (this._steuerForm === f) this._steuerForm = null;
        this._meldung(r.text || "Gespeichert.");
        await this._laden();
        return true;
      });
      return;
    }
    if ((a === "steuer-nein" || a === "steuer-auto") && dok) {
      const warHand = this._steuerEintrag(dok)?.von === "hand";
      await this._sp.speichern(el, async () => {
        const r = await this._dienst("steuer", a === "steuer-auto" ? { aktion: "automatisch", id: dok } : { aktion: "setzen", id: dok, relevant: false });
        if (!r?.ok) return r?.fehler || this._letzterFehler || false;
        this._steuerForm = null;
        if (a === "steuer-auto") this._meldung(`Wieder automatisch – ${r.text || ""}`);
        else this._meldung("Als „nicht steuerrelevant“ gespeichert – den Tag „Steuer“ und das Steuerjahr in Paperless nimmt der Assistent zurück, wenn er sie gesetzt hat.", false, warHand ? null : { name: "steuer-auto", dok, text: "Rückgängig" });
        await this._laden();
        return true;
      }, a === "steuer-auto" ? { ok: "✓ Automatisch" } : { ok: "✓ Gespeichert" });
      return;
    }
    if (a === "steuer-neu-auswerten") {
      const ids = String(el.dataset.wert || "").split(",").filter(Boolean);
      if (!ids.length) return;
      await this._sp.speichern(el, async () => {
        const r = await this._dienst("neu_auswerten", { ids });
        if (!r?.ok) return r?.fehler || this._letzterFehler || false;
        this._meldung(`${r.anzahl === 1 ? "Ein Dokument wird" : `${r.anzahl} Dokumente werden`} neu ausgewertet – ${this._sofortSatz()}`);
        await this._laden();
        return true;
      }, { ok: "✓ Angefordert" });
      return;
    }
    if (a === "steuer-kopieren" || a === "steuer-csv") {
      const jahr = Number(el.dataset.wert);
      if (a === "steuer-kopieren") {
        const ok = await PebsWeitergeben.kopieren(this._steuerText(jahr));
        this._meldung(ok ? `Steuerliste ${jahr} kopiert.` : "Kopieren ging nicht – Text lange antippen und markieren.", !ok);
        return;
      }
      const text = this._steuerCsv(jahr);
      try {
        const url = URL.createObjectURL(new Blob([`\ufeff${text}`], { type: "text/csv;charset=utf-8" }));
        const link = document.createElement("a");
        link.href = url;
        link.download = `Steuer ${jahr}.csv`;
        link.style.display = "none";
        (this.shadowRoot || document.body).appendChild(link);
        link.click();
        link.remove();
        setTimeout(() => URL.revokeObjectURL(url), 30000);
        this._meldung(`„Steuer ${jahr}.csv“ wird heruntergeladen (öffnet sich in Excel oder LibreOffice). Kommt nichts an – etwa in der App von Home Assistant –, „Als Text kopieren“ nehmen.`);
      } catch (_err) {
        const ok = await PebsWeitergeben.kopieren(text);
        this._meldung(ok ? "Herunterladen ging nicht – die Liste ist stattdessen als Tabelle kopiert." : "Herunterladen ging nicht.", !ok);
      }
      return;
    }
    // ab 1.106.0: Belegformular
    if (a === "beleg-speichern") { await this._belegSpeichern(el.dataset.key, el.dataset.wert === "abschliessen" ? "abschliessen" : "speichern"); return; }
    if (a === "beleg-zeile-neu" || a === "beleg-zeile-weg") {
      const f = this._belegFinden(el.dataset.key);
      if (!f) return;
      const z = this._belegZeilenVon(f);
      if (a === "beleg-zeile-neu") {
        // ab 1.109.0: mit data-wert (Zeile) davor einfügen – so bleibt die Reihenfolge des Belegs; sonst unten anhängen
        const neu = { zid: `n${Date.now().toString(36)}${z.length}`, basis: null };
        const vor = el.dataset.wert ? z.findIndex((y) => y.zid === el.dataset.wert) : -1;
        if (vor >= 0) z.splice(vor, 0, neu); else z.push(neu);
      }
      else { const x = z.find((y) => y.zid === el.dataset.wert); if (x) x.weg = true; }
      this._render();
      return;
    }
    if (a === "beleg-auf") {
      const key = el.dataset.key;
      if (this._belegAuf.has(key)) this._belegAuf.delete(key); else this._belegAuf.add(key);
      this._render();
      return;
    }
    if (a === "beleg-verwerfen") { this._belegLeeren(el.dataset.key); this._render(); return; }
    if (a === "beleg-tun") {
      const texte = { neu_lesen: ["Claude liest den Beleg mit den Bildern neu – deine Eingaben an diesem Beleg werden dabei ersetzt.", "Neu lesen lassen"], zuruecksetzen: ["Den Beleg wieder so herstellen, wie Claude ihn gelesen hat? Deine Änderungen gehen verloren.", "Zurücksetzen"], nicht_zaehlen: ["Diesen Beleg nicht mehr mitzählen? Er fällt aus allen Auswertungen (in peBs Einkäufe mit „Wieder mitzählen“ zurückzuholen).", "Nicht mitzählen"] }[el.dataset.wert];
      if (!texte) return;
      this._belegFrage = { fk: el.dataset.key, aktion: el.dataset.wert, text: texte[0], knopf: texte[1] };
      this._render();
      return;
    }
    if (a === "beleg-ja") { const fr = this._belegFrage; this._belegFrage = null; if (fr) await this._belegTun(fr.fk, fr.aktion); return; }
    if (a === "beleg-nein") { this._belegFrage = null; this._render(); return; }
    if (a === "beleg-dok") {
      const id = dok || el.dataset.key;
      if (this._belegDok.has(id)) { const v = this._belegDok.get(id); this._belegDok.delete(id); if (v?.form) this._belegLeeren(this._belegSchl(v.form)); this._render(); }
      else this._belegHolen(id);
      return;
    }
    if (a === "einkauf-oeffnen" && dok) {
      const ok = await window.pebsEinkaeufe?.oeffnen?.(this._hass, { bon: dok });
      if (!ok) this._meldung("Die Karte von peBs Einkäufe steht auf keinem Dashboard.", true);
      return;
    }
    if (a === "labor-oeffnen" && dok) {
      const ok = await window.pebsLaborwerte?.oeffnen?.(this._hass, { dokument: dok });
      if (!ok) this._meldung("Die Karte von peBs Laborwerte steht auf keinem Dashboard.", true);
      return;
    }
    if (a === "kosten-oeffnen" && dok) {
      const ok = await window.pebsKosten?.oeffnen?.(this._hass, { dokument: dok });
      if (!ok) this._meldung("Die Karte der Kostenaufstellung steht auf keinem Dashboard.", true);
      return;
    }
    if (a === "anw-kopieren") {
      const text = (this._anw || {})[el.dataset.wert] || "";
      const ok = text && await PebsWeitergeben.kopieren(text);
      this._meldung(ok ? "Kopiert – jetzt in die Claude-Aufgabe einfügen." : "Kopieren ging nicht – Text lange antippen und markieren.", !ok);
      return;
    }
    // ---------------------------------------------------------------- „Zu tun“: Ansicht, Standard, neu (ab 1.43.0)
    if (a === "zu-tun-ansicht") {
      if (el.dataset.wert === this._ansicht()) return;
      this._zuTunAnsicht = el.dataset.wert === "eingang" ? "eingang" : "frist";
      this._render();
      return;
    }
    if (a === "neu-zeigen") { // „3 neu“ oben: Liste mit dem Neuesten zuerst
      this._tab = "zu_tun";
      this._zuTunAnsicht = "eingang";
      this._zielSetzen('[data-anker="aufgaben"], [data-anker="sortierung"]', "oben"); // Sprung-Link (ab 1.58.1 oben)
      this._render();
      return;
    }
    if (a === "zu-tun-standard") { // „Als Standard“ über der Liste bzw. Einstellungen › Liste „Zu tun“
      const wert = el.dataset.wert === "eingang" ? "eingang" : "frist";
      const ausEinstellungen = this._tab === "einstellungen";
      if (ausEinstellungen && wert === this._standardAnsicht()) return;
      await this._sp.speichern(el, async () => {
        const r = await this._hass.callWS({ type: `${DOMAIN}/anzeige`, zu_tun: wert });
        if (this._d && r) this._d.anzeige = r;
        if (ausEinstellungen) this._zuTunAnsicht = null; // die Liste folgt dem neuen Standard
        this._standardBis = Date.now() + 3000; // „✓ Gespeichert“ bleibt am Knopf stehen
        this._renderSchonend();
        return true;
      });
      setTimeout(() => this._renderSchonend(), 3100);
      return;
    }
    if (a === "tab") {
      this._tab = el.dataset.wert;
      this._ebenZu.clear();
      if (this._filter === "antworten" && !this._dokumente().some((d) => this._neueAntworten(d).length)) this._filter = "alle";
      this._render();
      if (this._tab === "mails") { await this._mailsLaden(); this._render(); }
      return;
    }
    if (a === "breite") { // ab 1.108.0: volle Breite des Geräts oder schmal, je Gerät gemerkt
      this._schmal = !this._schmal;
      this._merkSetzen(BREITE_SPEICHER, this._schmal ? "schmal" : "voll");
      this._render();
      setTimeout(() => this._pdfsNeuZeichnen(), 60);
      return;
    }
    if (a === "laden") {
      // Animierter Knopf: ⟳ dreht sich, bis Dokumente, Mails und Entscheidungen neu geladen sind, danach ✓ – im Reiter
      // E-Mails sieht er vorher ins Postfach: neue Mails, und liegt jede noch in Gmail (sonst „nicht zu öffnen, da …“)?
      return PebsAktualisieren.anbinden(this.shadowRoot).aktualisieren(el, async () => {
        const holen = this._tab === "mails" && this._pf().an;
        const r = holen ? await this._dienst("mails_abrufen") : null;
        if (r?.ok && r.neu) this._meldung(`${r.neu} neue ${r.neu === 1 ? "Mail" : "Mails"}${r.mehr ? " – weitere folgen gleich" : ""}.`);
        await Promise.all([this._laden(), this._entsLaden(true)]);
        if (holen && !r?.ok) return r?.fehler || this._letzterFehler || "Postfach nicht erreichbar";
        return this._fehler || true;
      });
    }
    // ---------------------------------------------------------------- Rezepte
    const rezeptId = el.dataset.rezept || (a === "rezept-offen" ? dok : undefined); // „Rückgängig“ in der Meldung: data-dok
    if (a === "rezept-neu" || a === "rezept-bearbeiten") {
      const id = a === "rezept-neu" ? "neu" : rezeptId;
      this._rezeptForm = this._rezeptForm?.id === id ? null : { id, werte: {} };
      this._rezeptEntfernen = null;
      if (this._rezeptForm) this._zielSetzen(id === "neu" ? '[data-anker="rezept-form:neu"]' : `[data-anker="rezept:${CSS.escape(id)}"]`);
      this._render();
      if (this._rezeptForm && id === "neu") this.shadowRoot.querySelector('[data-rezept-feld="medikament"]')?.focus();
      return;
    }
    if (a === "rezept-abbrechen") { this._rezeptForm = null; this._render(); return; }
    if (a === "rezept-speichern") {
      const f = this._rezeptForm;
      if (!f) return;
      // was in den Feldern steht (auch ohne Tippen, z. B. ein gewähltes Datum)
      this.shadowRoot.querySelectorAll("[data-rezept-feld]").forEach((x) => { f.werte[x.dataset.rezeptFeld] = x.value; });
      await this._sp.speichern(el, async () => {
        const r = await this._dienst("rezept", f.id === "neu" ? { aktion: "anlegen", ...f.werte } : { aktion: "aendern", id: f.id, ...f.werte });
        if (!r?.ok) return r?.fehler || this._letzterFehler || false;
        if (this._rezeptForm === f) this._rezeptForm = null;
        if (r.hinweise?.length) this._meldung(r.hinweise.join(" "));
        await this._laden();
        return true;
      });
      return;
    }
    if (a === "rezept-eingeloest" || a === "rezept-offen") {
      const eingeloest = a === "rezept-eingeloest";
      const tun = async () => {
        const r = await this._dienst("rezept", { aktion: eingeloest ? "eingeloest" : "offen", id: rezeptId });
        if (!r?.ok) return r?.fehler || this._letzterFehler || false;
        this._meldung(eingeloest ? "Als eingelöst markiert." : "Wieder offen.", false, eingeloest ? { name: "rezept-offen", dok: rezeptId, text: "Rückgängig" } : null);
        await this._laden();
        return true;
      };
      // Der Kreis unter „Zu tun“ trägt nur ein Symbol – dort genügt die Meldung oben
      if (el.classList.contains("haken")) {
        const f = await tun();
        if (f !== true) this._meldung(f || "Nicht gespeichert.", true);
      } else await this._sp.speichern(el, tun, eingeloest ? { ok: "✓ Eingelöst" } : { ok: "✓ Wieder offen" });
      return;
    }
    if (a === "rezept-entfernen" || a === "rezept-entfernen-nein") {
      this._rezeptEntfernen = a === "rezept-entfernen" ? rezeptId : null;
      this._rezeptForm = null;
      this._render();
      return;
    }
    if (a === "rezept-entfernen-ja") {
      await this._sp.speichern(el, async () => {
        const r = await this._dienst("rezept", { aktion: "entfernen", id: rezeptId });
        if (!r?.ok) return r?.fehler || this._letzterFehler || false;
        this._rezeptEntfernen = null;
        this._meldung("Aus der Rezeptliste genommen.");
        await this._laden();
        return true;
      }, { laeuft: "Wird entfernt …", ok: "✓ Entfernt", fehler: "✗ Nicht entfernt" });
      return;
    }
    if (a === "rezepte-fertig-auf") {
      this._rezepteFertigAuf = !this._rezepteFertigAuf;
      this._zielSetzen('[data-anker="aufklapp:rezepte"]'); // ab 1.58.2 auch beim Zuklappen (Knopf am Ende)
      this._render();
      return;
    }
    if (a === "medikamente-oeffnen") {
      navigieren(`/pebs-medikamente?pebs_med=${encodeURIComponent(el.dataset.wert || "bestand")}`);
      return;
    }
    if (a === "rezept-zeigen") {
      this._tab = "rezepte";
      this._zielSetzen(`[data-anker="rezept:${CSS.escape(rezeptId || "")}"]`, "start", 3000);
      this._render();
      return;
    }
    // ---------------------------------------------------------------- E-Mails
    const mailId = el.dataset.mail;
    if (a === "mail") {
      this._mailAuf = this._mailAuf === mailId ? null : mailId;
      this._mailEntfernen = null;
      this._mailFrage = null;
      if (this._mailAuf) { this._mailGesehen(mailId); this._antwortenGelesen(mailId); this._zielSetzen(`[data-anker="mail:${CSS.escape(mailId)}"]`); }
      this._gezeigteAufraeumen();
      this._render();
      return;
    }
    if (a === "zeige-mail") { this._mailZeigen(dok); return; }
    if (a === "mail-filter") {
      this._mailFilter = el.dataset.wert; this._mailAnzahl = 50; this._mailAuf = null; this._mailFrage = null;
      this._mSammelNeu();
      await this._mailsLaden();
      if (this._mSammel?.gmail) this._mSammelGmailLaden();
      this._render();
      return;
    }
    if (a === "mails-pruefen-lassen") {
      // Animierter Knopf: alle noch nicht auf Spam geprüften Mails sofort an Claude
      return PebsAktualisieren.anbinden(this.shadowRoot).aktualisieren(el, async () => {
        const r = await this._dienst("mail", { aktion: "pruefen_lassen", alle: true });
        if (r?.ok) this._meldung(this._pruefSatz(r));
        else if (r) this._meldung(r.fehler || "Nicht angefordert.", true);
        await this._laden();
        return r?.ok ? true : r?.fehler || this._letzterFehler || false;
      });
    }
    if (a === "mail-frage") { this._mailFrage = { id: mailId, art: el.dataset.wert }; this._mailEntfernen = null; this._render(); return; }
    if (a === "mail-frage-nein") { this._mailFrage = null; this._render(); return; }
    if (a === "mail-erledigt") {
      const m = this._mailFinden(mailId);
      if (!m) return;
      const offen = (m.aufgaben || []).filter((x) => !x.erledigt && !x.geloescht);
      if (offen.length && el.dataset.wert !== "ja") { this._mailFrage = { id: mailId, art: "erledigt" }; this._render(); return; }
      const haken = this.shadowRoot.querySelector(`input[name="m-aufgaben-erledigen"][data-mail="${CSS.escape(mailId)}"]`);
      const r = await this._dienst("mail", { id: mailId, aktion: "erledigt", aufgaben_erledigen: haken ? haken.checked : true });
      if (r?.ok) {
        this._mailFrage = null;
        if (this._mailAuf === mailId && this._mailFilter !== "erledigt" && !this._mailSuche) this._mailAuf = null; // geht aus der Liste
        this._meldung(`Erledigt${r.aufgaben_erledigt ? `, ${r.aufgaben_erledigt} ${r.aufgaben_erledigt === 1 ? "Aufgabe" : "Aufgaben"} abgehakt` : ""} – steht jetzt unter „Erledigt“.`, false, { name: "mail-wieder-oeffnen", dok: mailId, text: "Rückgängig" });
      } else if (r) this._meldung(r.fehler || "Nicht gespeichert.", true);
      await this._laden();
      return;
    }
    if (a === "mail-wieder-oeffnen") {
      const id = mailId || dok;
      const r = await this._dienst("mail", { id, aktion: "wieder_oeffnen" });
      if (r?.ok) this._meldung("Wieder in der Liste – offen.");
      else if (r) this._meldung(r.fehler || "Nicht gespeichert.", true);
      await this._laden();
      return;
    }
    if (a === "mail-loeschen-ja" || a === "mail-spam-ja" || a === "mail-spam-alle-ja") {
      const aktion = a === "mail-loeschen-ja" ? "loeschen" : "spam";
      const ids = a === "mail-spam-alle-ja" ? (this._mailListe?.mails || []).filter((m) => m.spam || m.phishing).map((m) => m.id) : [mailId];
      if (!ids.length) return;
      await this._sp.speichern(el, async () => {
        const r = await this._dienst("mail", { ids, aktion });
        if (!r?.ok) return r?.fehler || this._letzterFehler || false;
        this._mailFrage = null;
        if (ids.includes(this._mailAuf)) this._mailAuf = null;
        ids.forEach((id) => this._mailText.delete(id));
        const n = (r.anzahl || 0) + (r.fehlte || 0);
        const wie = aktion === "loeschen" ? "in den Papierkorb gelegt" : "in den Spam-Ordner verschoben";
        const was = ids.length === 1 ? (r.anzahl ? `Im Postfach ${wie}` : "Im Postfach schon nicht mehr da") : `${n} ${n === 1 ? "Mail" : "Mails"} ${wie}`;
        this._meldung(`${was} – aus der Liste genommen.${r.fehler ? ` Nicht geklappt: ${r.fehler}` : ""}`, !!r.fehler);
        await this._laden();
        return true;
      }, aktion === "loeschen" ? { laeuft: "Wird gelöscht …", ok: "✓ Gelöscht", fehler: "✗ Nicht gelöscht" } : { laeuft: "Wird verschoben …", ok: "✓ Verschoben", fehler: "✗ Nicht verschoben" });
      return;
    }
    // ------------------------------------------------------ Mehrere Dokumente ankreuzen (ab 1.82.0)
    if (a.startsWith("dmark-")) {
      this._klick = null; // wie bei den Mails: Halt gibt die Liste, nicht der Knopf
      const s = this._dMark;
      if (a === "dmark-alle") { s.ids = new Set(this._gefiltertSicht().map((d) => d.id)); s.frage = null; this._render(); return; }
      if (a === "dmark-leer") { this._dMarkLeeren(); this._render(); return; }
      if (a === "dmark-nein") { s.frage = null; this._render(); return; }
      if (a === "dmark-auf") { s.auf = s.auf === el.dataset.wert ? "" : el.dataset.wert; this._render(); return; }
      if (a === "dmark-zurueck") {
        const z = this._dMarkZurueck;
        if (!z) return;
        this._dMarkZurueck = null;
        const r = await this._dienst(z.dienst, z.daten);
        if (r) this._meldung(r.ok ? `${z.text}${this._dFehlerText(r.fehler)}` : this._dFehlerErster(r) || "Nicht zurückgenommen.", !r.ok || Array.isArray(r.fehler) && r.fehler.length > 0);
        this._ordner = null;
        await this._laden();
        return;
      }
      const aktion = el.dataset.wert;
      if (a === "dmark-los") {
        const liste = this._dMarkListe();
        if (aktion === "entfernen" || (aktion === "abschliessen" && liste.some((d) => this._mOffen(d).length)) || (aktion === "neu_auswerten" && liste.length > DOK_JE_LAUF)) { s.frage = aktion; this._render(); return; }
        if (aktion === "ablegen" && !this._dMarkOrdner()) { this._meldung("Bitte erst einen Ordner eintragen oder antippen.", true); return; }
      }
      await this._dMarkAusfuehren(el, aktion);
      return;
    }
    // ------------------------------------------------------ Mehrere Mails ankreuzen (ab 1.80.0)
    if (a.startsWith("mmark-")) {
      this._klick = null; // die Leiste klebt unten und ändert ihre Höhe – Halt gibt die Liste, nicht der Knopf
      const s = this._mMark;
      if (a === "mmark-alle") { s.ids = new Set((this._mailListe?.mails || []).slice(0, MARK_MAX).map((m) => m.id)); s.frage = null; this._render(); return; }
      if (a === "mmark-leer") { this._mMarkLeeren(); this._render(); return; }
      if (a === "mmark-nein") { s.frage = null; this._render(); return; }
      if (a === "mmark-auf") {
        s.auf = s.auf === el.dataset.wert ? "" : el.dataset.wert;
        if (s.auf === "ablegen") this._labelsLaden();
        this._render();
        return;
      }
      if (a === "mmark-zurueck") {
        const z = this._mMarkZurueck;
        if (!z) return;
        this._mMarkZurueck = null;
        const r = await this._dienst("mail", { ids: z.ids, aktion: z.aktion });
        if (r?.ok) this._meldung(z.text);
        else if (r) this._meldung(r.fehler || "Nicht gespeichert.", true);
        await this._laden();
        return;
      }
      const aktion = el.dataset.wert;
      if (a === "mmark-los") {
        const fragen = ["loeschen", "spam", "entfernen", "uebernehmen"].includes(aktion) || (aktion === "erledigt" && this._mMarkListe().some((m) => this._mOffen(m).length));
        if (fragen) { s.frage = aktion; this._render(); return; }
        if (aktion === "ablegen" && !(this._mailWahlVon({ id: "*mark" }).label || "").trim()) { this._meldung("Bitte erst ein Label eintragen oder antippen.", true); return; }
      }
      await this._mMarkAusfuehren(el, aktion);
      return;
    }
    // ------------------------------------------------------ Alle in dieser Auswahl bearbeiten (ab 1.75.0)
    if (a === "msammel-auf") {
      this._mMarkLeeren(); // eine Auswahl zur Zeit
      this._mSammel = { aus: new Set(), frage: null, gmail: false, gmailDaten: null, gmailLaedt: false, gmailFehler: "", gmailSuche: "", gmailNr: 0 };
      this._zielSetzen('[data-anker="m-sammel"]');
      await this._mailsLaden();
      this._render();
      return;
    }
    if (a === "msammel-zu") { this._mSammel = null; this._zielSetzen('[data-anker="m-sammel"]'); await this._mailsLaden(); this._render(); return; }
    if (a === "msammel-alle") {
      const st = this._mSammelStand();
      if (!this._mSammel) return;
      if (el.dataset.wert === "aus") [...st.liste.map((x) => x.id), ...st.gmail.map((x) => `p${x.gm_msgid}`)].forEach((k) => st.s.aus.add(k));
      else st.s.aus.clear();
      st.s.frage = null;
      this._render();
      return;
    }
    if (a === "msammel-frage" || a === "msammel-nein") {
      if (!this._mSammel) return;
      if (a === "msammel-frage" && el.dataset.wert === "ablegen" && !(this._mailWahlVon({ id: "*auswahl" }).label || "").trim()) { this._meldung("Bitte erst ein Label eintragen oder antippen.", true); return; }
      this._mSammel.frage = a === "msammel-frage" ? el.dataset.wert : null;
      if (this._mSammel.frage) this._zielSetzen('[data-anker="m-sammel-frage"]');
      this._render();
      return;
    }
    if (a === "msammel-ja") {
      const s = this._mSammel;
      if (!s?.frage) return;
      const st = this._mSammelStand();
      const ids = st.liste.filter((x) => st.an(x.id)).map((x) => x.id);
      const postfach = st.gmail.filter((x) => st.an(`p${x.gm_msgid}`)).map((x) => ({ uid: x.uid, gm_msgid: x.gm_msgid, betreff: x.betreff }));
      const w = this._mailWahlVon({ id: "*auswahl" });
      const aktion = s.frage;
      const daten = { aktion, ids };
      if (["ablegen", "loeschen", "spam"].includes(aktion)) daten.postfach = postfach;
      if (aktion === "ablegen") Object.assign(daten, { label: (w.label || "").trim(), archivieren: !!w.archivieren });
      if (aktion === "erledigt") daten.aufgaben_erledigen = true;
      if (aktion === "uebernehmen") daten.ziel = w.ziel || "dokument";
      await this._sp.speichern(el, async () => {
        const r = await this._dienst("mail", daten);
        if (!r?.ok) return r?.fehler || this._letzterFehler || false;
        const n = r.anzahl ?? ids.length;
        const mails = `${n} ${n === 1 ? "Mail" : "Mails"}`;
        const gmail = r.nur_gmail ? ` (davon ${r.nur_gmail} nur in Gmail)` : "";
        const text = {
          ablegen: `${mails} unter „${r.label}“ abgelegt${gmail}${r.archiviert ? ", aus dem Posteingang genommen" : ""}.`,
          erledigt: `${mails} als erledigt markiert.`,
          uebernehmen: `${mails} übernommen – sie werden jetzt als Dokument ausgewertet.`,
          loeschen: `${mails} in den Papierkorb gelegt${gmail}.`,
          spam: `${mails} in den Spam-Ordner verschoben${gmail}.`,
        }[aktion];
        this._meldung(`${text}${r.fehlte ? ` ${r.fehlte} waren im Postfach nicht mehr da.` : ""}${r.fehler ? ` Nicht geklappt: ${r.fehler}` : ""}`, !!r.fehler);
        s.frage = null;
        if ((aktion === "loeschen" || aktion === "spam") && ids.includes(this._mailAuf)) this._mailAuf = null;
        await this._laden();
        if (s.gmail && this._mSammel === s && ["ablegen", "loeschen", "spam"].includes(aktion)) this._mSammelGmailLaden(); // Gmail hat sich geändert
        return true;
      }, { laeuft: "Wird ausgeführt …", ok: "✓ Ausgeführt", fehler: "✗ Nicht ausgeführt" });
      return;
    }
    if (a === "aehnlich-suchen" || a === "aehnlich-art" || a === "aehnlich-muster-suchen") {
      const s = this._aehnlich?.mail === mailId ? this._aehnlich : null;
      const postfach = s ? s.postfach : !!this._pf().gmail;
      if (a === "aehnlich-muster-suchen") {
        const text = this.shadowRoot.querySelector(`input[name="aehnlich-muster"][data-mail="${CSS.escape(mailId)}"]`)?.value ?? s?.muster ?? "";
        await this._aehnlichLaden(mailId, "muster", postfach, text);
        return;
      }
      await this._aehnlichLaden(mailId, a === "aehnlich-art" ? el.dataset.wert : "betreff", postfach);
      return;
    }
    if (a === "aehnlich-frage" || a === "aehnlich-nein") {
      if (this._aehnlich) { this._aehnlich.frage = a === "aehnlich-frage" ? el.dataset.wert : null; this._render(); }
      return;
    }
    if (a === "aehnlich-ja") {
      const s = this._aehnlich;
      const m = this._mailFinden(mailId);
      if (!s || !m || !s.frage) return;
      const d = s.daten || {};
      const ids = (d.liste || []).filter((x) => !s.aus.has(x.id)).map((x) => x.id);
      const postfach = s.postfach ? (d.postfach || []).filter((x) => !s.aus.has(`p${x.gm_msgid}`)).map((x) => ({ uid: x.uid, gm_msgid: x.gm_msgid, betreff: x.betreff })) : [];
      const w = this._mailWahlVon(m);
      const aktion = s.frage;
      const daten = { aktion, ids };
      if (["ablegen", "loeschen", "spam"].includes(aktion)) daten.postfach = postfach;
      if (aktion === "ablegen") Object.assign(daten, { label: (w.label || "").trim(), archivieren: !!w.archivieren });
      if (aktion === "erledigt") daten.aufgaben_erledigen = true;
      if (aktion === "uebernehmen") daten.ziel = w.ziel || "dokument";
      await this._sp.speichern(el, async () => {
        const r = await this._dienst("mail", daten);
        if (!r?.ok) return r?.fehler || this._letzterFehler || false;
        const n = r.anzahl ?? ids.length;
        const mails = `${n} ${n === 1 ? "Mail" : "Mails"}`;
        const gmail = r.nur_gmail ? ` (davon ${r.nur_gmail} nur in Gmail)` : "";
        const text = {
          ablegen: `${mails} unter „${r.label}“ abgelegt${gmail}${r.archiviert ? ", aus dem Posteingang genommen" : ""}.`,
          erledigt: `${mails} als erledigt markiert.`,
          uebernehmen: `${mails} übernommen – sie werden jetzt als Dokument ausgewertet.`,
          loeschen: `${mails} in den Papierkorb gelegt${gmail}.`,
          spam: `${mails} in den Spam-Ordner verschoben${gmail}.`,
        }[aktion];
        this._meldung(`${text}${r.fehlte ? ` ${r.fehlte} waren im Postfach nicht mehr da.` : ""}${r.fehler ? ` Nicht geklappt: ${r.fehler}` : ""}`, !!r.fehler);
        this._aehnlich = null;
        if ((aktion === "loeschen" || aktion === "spam") && ids.includes(this._mailAuf)) this._mailAuf = null;
        await this._laden();
        return true;
      }, { laeuft: "Wird ausgeführt …", ok: "✓ Ausgeführt", fehler: "✗ Nicht ausgeführt" });
      return;
    }
    if (a === "nas-berichte") {
      const m = this._mailFinden(mailId);
      this._nas[mailId] = { laedt: true };
      this._render();
      const r = await this._dienst("nas_berichte", { name: m?.abstellen?.name || "" });
      this._nas[mailId] = r?.ok ? { liste: r.liste || [] } : { fehler: r?.fehler || this._letzterFehler || "Die NAS ist gerade nicht erreichbar." };
      this._render();
      return;
    }
    if (a === "nas-frage" || a === "nas-nein") {
      this._nasFrage = a === "nas-frage" ? { mail: mailId, id: el.dataset.id, aktion: el.dataset.wert } : null;
      this._render();
      return;
    }
    if (a === "nas-ja") {
      const f = this._nasFrage;
      if (!f) return;
      await this._sp.speichern(el, async () => {
        const r = await this._dienst("nas_bericht", { id: f.id, aktion: f.aktion });
        if (!r?.ok) return r?.fehler || this._letzterFehler || false;
        this._nasFrage = null;
        this._nas[f.mail] = { liste: (r.liste || []).map((b) => ({ ...b, passt: b.id === f.id })) };
        this._meldung(r.text, !!(r.auch_geaendert || []).length);
        this._render();
        return true;
      }, { laeuft: "NAS wird geändert …", ok: "✓ Geändert", fehler: "✗ Nicht geändert" });
      return;
    }
    if (a === "mail-abmelden") {
      await this._sp.speichern(el, async () => {
        const r = await this._dienst("mail", { id: mailId, aktion: "abmelden" });
        if (r?.ok) this._meldung(`${r.text || "Abgemeldet."} Weitere Post von diesem Absender bekommt einen Hinweis.`);
        await this._laden();
        return r?.ok ? true : r?.fehler || this._letzterFehler || false;
      }, { laeuft: "Wird abgemeldet …", ok: "✓ Abgemeldet", fehler: "✗ Nicht abgemeldet" });
      return;
    }
    if (a === "mail-suche-leer") { this._mailSuche = ""; this._mSammelNeu(); await this._mailsLaden(); this._render(); return; }
    if (a === "mail-mehr") {
      this._mailAnzahl += 50;
      await this._mailsLaden();
      // Halt gibt die letzte Mail über dem Knopf, nicht der Knopf – die weiteren wachsen nach unten
      this._klick = [...this.shadowRoot.querySelectorAll('.mail[data-anker^="mail:"]')].pop() || null;
      this._render();
      return;
    }
    if (a === "mails-abrufen") {
      // Animierter Knopf: ⟳ dreht sich, bis das Postfach angesehen ist, danach ✓ bzw. Grund
      return PebsAktualisieren.anbinden(this.shadowRoot).aktualisieren(el, async () => {
        const r = await this._dienst("mails_abrufen");
        const weg = r?.nicht_in_gmail ? ` ${r.nicht_in_gmail} ${r.nicht_in_gmail === 1 ? "liegt" : "liegen"} nicht mehr in Gmail.` : "";
        if (r?.ok) this._meldung((r.neu ? `${r.neu} neue ${r.neu === 1 ? "Mail" : "Mails"}${r.mehr ? " – weitere folgen gleich" : ""}.` : "Keine neuen Mails.") + weg);
        else if (r) this._meldung(r.fehler || "Postfach nicht erreichbar.", true);
        await this._laden();
        if (this._tab === "mails") { await this._mailsLaden(); this._render(); }
        return r?.ok ? true : r?.fehler || this._letzterFehler || false;
      });
    }
    if (a === "mails-ab") {
      const ab = this.shadowRoot.querySelector("input[name=mails-ab]")?.value || "";
      if (!ab) { this._meldung("Bitte ein Datum wählen.", true); return; }
      await this._sp.speichern(el, async () => {
        const r = await this._dienst("mails_abrufen", { ab });
        if (r?.ok) { this._meldung(`${r.neu} ältere ${r.neu === 1 ? "Mail" : "Mails"} dazugeholt${r.mehr ? " – weitere folgen gleich" : ""}.`); this._ladenBald(); return true; }
        return r?.fehler || this._letzterFehler || false;
      }, { laeuft: "Wird geholt …", ok: "✓ Geholt", fehler: "✗ Nicht geholt" });
      return;
    }
    if (a === "mails-gesehen") { await this._dienst("mail", { aktion: "gesehen", alle: true }, false); await this._laden(); return; }
    if (a === "mail-text") {
      try {
        const r = await this._hass.callWS({ type: `${DOMAIN}/mail_text`, mail: mailId });
        this._mailText.set(mailId, r?.text || "");
      } catch (err) {
        this._meldung(`Text nicht geladen: ${err?.message || err}`, true);
      }
      this._render();
      return;
    }
    if (a === "mail-text-zu") { this._mailText.delete(mailId); this._render(); return; }
    if (a === "mail-zuordnen") {
      const m = this._mailFinden(mailId);
      if (!m) return;
      const w = this._mailWahlVon(m);
      const mailZiel = this._mailZiele().find((z) => z.wert === w.ziel)?.mail;
      const daten = { id: mailId, aktion: "zuordnen", ziel: w.ziel };
      if (!mailZiel) {
        daten.anhaenge = [...w.anhaenge];
        daten.mail_pdf = !!w.mail_pdf;
        if (!daten.anhaenge.length && !daten.mail_pdf) { this._meldung("Bitte Anhänge oder den Mailtext ankreuzen.", true); return; }
      }
      await this._sp.speichern(el, async () => {
        const r = await this._dienst("mail", daten);
        if (r?.ok) {
          this._meldung(mailZiel ? r.text || "Übergeben." : `Übernommen: ${(r.uebernommen || []).join(", ")}${r.fehler ? ` · ${r.fehler}` : ""}`);
          this._ladenBald();
          return true;
        }
        this._ladenBald();
        return r?.fehler || this._letzterFehler || false;
      }, mailZiel ? { laeuft: "Wird übergeben …", ok: "✓ Übergeben", fehler: "✗ Nicht übergeben" } : { laeuft: "Wird übernommen …", ok: "✓ Übernommen", fehler: "✗ Nicht übernommen" });
      return;
    }
    if (a === "mail-ablegen") {
      const m = this._mailFinden(mailId);
      if (!m) return;
      const w = this._mailWahlVon(m);
      const label = (this.shadowRoot.querySelector(`input[name="m-label"][data-mail="${CSS.escape(mailId)}"]`)?.value || w.label || "").trim();
      if (!label) { this._meldung("Bitte ein Label eingeben.", true); return; }
      await this._sp.speichern(el, async () => {
        const r = await this._dienst("mail", { id: mailId, aktion: "ablegen", label, archivieren: !!w.archivieren });
        if (r?.ok) { this._meldung(`In Gmail abgelegt: ${r.label}${r.neu ? " (neues Label)" : ""}${r.archiviert ? ", aus dem Posteingang genommen" : ""}.`); this._ladenBald(); return true; }
        this._ladenBald();
        return r?.fehler || this._letzterFehler || false;
      }, { laeuft: "Wird abgelegt …", ok: "✓ Abgelegt", fehler: "✗ Nicht abgelegt" });
      return;
    }
    if (a === "mail-aktion") {
      const aktion = el.dataset.wert;
      if (aktion === "neu_auswerten" || aktion === "pruefen_lassen") {
        return PebsAktualisieren.anbinden(this.shadowRoot).aktualisieren(el, async () => {
          const r = await this._dienst("mail", { id: mailId, aktion });
          if (r?.ok) this._meldung(aktion === "pruefen_lassen" ? this._pruefSatz(r) : r.sofort === "geplant" ? "Claude wertet die Mail gleich aus." : "Claude wertet die Mail beim nächsten geplanten Lauf aus.");
          else if (r) this._meldung(r.fehler, true);
          this._ladenBald();
          return r?.ok ? true : r?.fehler || this._letzterFehler || false;
        });
      }
      const r = await this._dienst("mail", { id: mailId, aktion });
      if (r && !r.ok) this._meldung(r.fehler || "Nicht gespeichert.", true);
      if (aktion === "entfernen" && r?.ok) { this._mailAuf = null; this._mailEntfernen = null; this._meldung("Aus der Liste genommen."); }
      if (aktion === "ungesehen") this._mailAuf = null;
      this._ladenBald();
      return;
    }
    if (a === "mail-entfernen-frage") { this._mailEntfernen = mailId; this._render(); return; }
    if (a === "mail-entfernen-nein") { this._mailEntfernen = null; this._render(); return; }
    if (a === "mail-claude" || a === "mail-uebernehmen-art") {
      const feld = a === "mail-claude" ? "mail_claude" : "mail_uebernehmen";
      if (el.classList.contains("an")) return;
      await this._sp.speichern(el, async () => {
        const r = await this._dienst("einstellungen", { [feld]: el.dataset.wert });
        if (r?.ok) { setTimeout(() => this._laden(), 1500); return true; }
        return r?.fehler || this._letzterFehler || false;
      });
      return;
    }
    if (a === "zurueck") { const z = this._kontext?.zurueck; if (z && pfadOk(z)) navigieren(z); return; }
    if (a === "kontext-alle") { if (this._kontext) this._kontext.alle = true; this._render(); return; }
    // Sprung-Links (Übersicht „Hier:“ oben im Reiter Zu tun): Ab 1.58.1 kommt der Bereich mit seinem Balken an den
    // oberen Rand – nur „bis der Anfang zu sehen ist“ ließ ihn ganz unten am Bildrand stehen, und man sah vor allem den
    // Bereich davor.
    if (a === "ents-zeigen") {
      this._tab = "zu_tun";
      this._zielSetzen('[data-anker="ents"], .ent-gruppe', "oben");
      this._render();
      return;
    }
    if (a === "aufgaben-zeigen" || a === "rezepte-zeigen") {
      this._tab = "zu_tun";
      this._zielSetzen(a === "aufgaben-zeigen" ? '[data-anker="aufgaben"], [data-anker="sortierung"]' : '[data-anker="rezepte-zu-tun"]', "oben");
      this._render();
      return;
    }
    if (a === "rueckfragen-zeigen") {
      this._tab = "zu_tun";
      this._zielSetzen('[data-anker="rueckfragen"]', "oben");
      this._render();
      return;
    }
    if (a === "rueckfragen-auf") {
      this._rfAuf = !this._rfAuf;
      this._zielSetzen('[data-anker="aufklapp:rueckfragen"]'); // ab 1.58.2 auch beim Zuklappen (Knopf am Ende)
      this._render();
      return;
    }
    if (a === "ent-bereich") {
      const gk = el.dataset.key;
      const f = (this._ents || []).find((x) => x.domain === gk.split("|")[0]);
      const g = (f?.gruppen || []).find((x) => x.key === gk.split("|").slice(1).join("|"));
      const auf = !this._entGruppeOffen(gk, (g?.eintraege || []).length);
      this._entAnsichtSetzen(gk, { auf });
      // zugeklappt: zum Bereich, damit der nächste gleich darunter steht
      this._zielSetzen(`[data-anker="entgruppe:${CSS.escape(gk)}"]`);
      this._render();
      return;
    }
    if (a === "ent-dok") {
      // Datei im Eintrag, in einer Zeile seiner Details oder im aufgeklappten Dokument zeigen bzw. ausblenden (ab 1.52)
      const k = el.dataset.key;
      if (this._entDokAuf.has(k)) this._entDokAuf.delete(k);
      else {
        this._entDokAuf.add(k);
        const anker = el.dataset.ankerZiel || el.closest("[data-anker]")?.dataset.anker || `ent:${k}`;
        this._zielSetzen(`[data-anker="${CSS.escape(anker)}"]`);
      }
      this._render();
      return;
    }
    if (a === "z-mail") {
      // ab 1.62: Text einer Mail gleich an der Zahlung zeigen bzw. ausblenden („Erneut versuchen“: data-wert="neu")
      const k = el.dataset.key;
      const id = el.dataset.mail;
      const neu = el.dataset.wert === "neu";
      if (!neu && this._entDokAuf.has(k)) { this._entDokAuf.delete(k); this._render(); return; }
      this._entDokAuf.add(k);
      this._zielSetzen(`[data-anker="${CSS.escape(`entdok:${k}`)}"]`);
      const t = this._zMailText.get(id);
      if (t?.laedt || (t && !t.fehler && !neu)) { this._render(); return; }
      this._zMailText.set(id, { laedt: true });
      this._render();
      try {
        const r = await this._hass.callWS({ type: `${DOMAIN}/mail_text`, mail: id });
        this._zMailText.set(id, { text: r?.text || "" });
      } catch (err) {
        this._zMailText.set(id, { fehler: err?.message || String(err) });
      }
      this._render();
      return;
    }
    if (a === "beleg-suchen") {
      const k = el.dataset.key;
      this._belegSuche.set(k, { laedt: true });
      this._render();
      try {
        const r = await this._hass.callWS({ type: "call_service", domain: DOMAIN, service: "beleg_suchen", service_data: { betrag: Number(el.dataset.betrag), datum: el.dataset.datum, text: el.dataset.text || "" }, return_response: true });
        const x = r?.response || {};
        this._belegSuche.set(k, x.ok === false ? { fehler: x.fehler || "unbekannt" } : { treffer: x.treffer || [], gesucht: x.gesucht || [], hinweis: x.hinweis || "", mehr: x.mehr || 0 });
      } catch (err) {
        this._belegSuche.set(k, { fehler: err?.message || String(err) });
      }
      this._render();
      return;
    }
    if (a === "beleg-suche-zu") { this._belegSuche.delete(el.dataset.key); this._render(); return; }
    if (a === "ent-details") {
      const k = el.dataset.key;
      this._entDetails.set(k, !this._entDetailsOffen(k));
      this._render();
      return;
    }
    if (a === "ent-details-immer") {
      const gk = el.dataset.key;
      this._entAnsichtSetzen(gk, { details: !this._entDetailsImmer(gk) });
      for (const k of [...this._entDetails.keys()]) if (k.startsWith(`${gk}|`)) this._entDetails.delete(k);
      this._render();
      return;
    }
    if (a === "ent-teil") {
      // Knopf an einer Zeile der Details: entscheidet nur diese Zeile (eigene Kennung der Integration)
      this._entTun(el.dataset.key, el.dataset.ent, { id: el.dataset.teil });
      return;
    }
    if (a === "ent-meldung") { await this._entMeldungTun(el.dataset.key, el.dataset.ent); return; } // ab 1.91.0
    if (a === "ent-link") {
      const pfad = el.dataset.pfad;
      if (!pfadOk(pfad)) return;
      const suche = el.dataset.suche || "";
      navigieren(suche ? `${pfad}?${new URLSearchParams({ pebs_suche: suche, pebs_t: String(Date.now()) }).toString()}` : pfad);
      return;
    }
    if (a === "verworfen-auf") {
      const k = el.dataset.key;
      if (this._verworfenAuf.has(k)) this._verworfenAuf.delete(k);
      else { this._verworfenAuf.add(k); this._zielSetzen(`[data-anker="aufklapp:verworfen:${CSS.escape(k)}"]`); }
      this._render();
      return;
    }
    if (a === "ent-form") {
      const k = el.dataset.key;
      const zu = this._formAuf === k;
      this._formAuf = zu ? null : k;
      this._formAktion = zu ? null : el.dataset.ent;
      this._entsFrage = null;
      // der Eintrag, in dem getippt wurde (er kann auch im aufgeklappten Dokument stehen), gleitet nach oben
      const anker = el.closest("[data-anker]")?.dataset.anker;
      if (!zu && anker) this._zielSetzen(`[data-anker="${CSS.escape(anker)}"]`);
      this._render();
      if (!zu) requestAnimationFrame(() => {
        const ent = anker && this.shadowRoot.querySelector(`[data-anker="${CSS.escape(anker)}"]`);
        const felder = [...(ent ? ent.querySelectorAll("input.feld") : this.shadowRoot.querySelectorAll(".ent.auf input.feld"))];
        const feld = felder.find((x) => !x.value) || felder[0];
        feld?.focus({ preventScroll: true }); // nicht selbst hinrollen – das Gleiten übernimmt das
      });
      return;
    }
    if (a === "ent-speichern") {
      const k = el.dataset.key;
      // Was gerade getippt wurde, steht schon in this._form (Eingabe-Ereignis); zur Sicherheit noch einmal lesen
      (el.closest(".ent") || this.shadowRoot).querySelectorAll(".ent-form [data-feld]").forEach((x) => { (this._form[k] ||= {})[x.dataset.feld] = x.type === "checkbox" ? x.checked : x.value; });
      const w = this._entWerte(k);
      // Der Knopf zeigt „Wird gespeichert …“, dann „✓ Gespeichert“ oder „✗ Nicht gespeichert“ mit Grund
      await this._sp.speichern(el, async () => {
        if (w.fehler) { this._meldung(w.fehler, true); return w.fehler; }
        return this._entTun(k, this._formAktion || "eintragen", { werte: w.werte });
      });
      return;
    }
    if (a === "ent-trotzdem") {
      const fr = this._entsFrage;
      if (fr) await this._sp.speichern(el, () => this._entTun(fr.key, fr.aktion, { werte: fr.werte, trotzdem: true }));
      return;
    }
    if (a === "ent-korrigieren") { this._entsFrage = null; this._render(); return; }
    if (a === "ent-tun") {
      const f = this._entFinden(el.dataset.key);
      const x = (f?.e.aktionen || []).find((y) => y.key === el.dataset.ent);
      if (x?.frage) { this._bestaetigen = `${el.dataset.key}§${x.key}`; this._render(); return; }
      this._entTun(el.dataset.key, el.dataset.ent);
      return;
    }
    if (a === "ent-ja") { this._entTun(el.dataset.key, el.dataset.ent); return; }
    if (a === "ent-nein") { this._bestaetigen = null; this._render(); return; }
    if (a === "ent-ansehen") { this._entAnsehen(el.dataset.key); return; }
    if (a === "ent-hochladen") {
      const f = this._entFinden(el.dataset.key);
      if (!f) return;
      const ziel = this._zielVonDomain(f.a.domain);
      this._hochZiel = { ziel, titel: `Beleg zu ${f.e.titel || "Eintrag"} vom ${datum(f.e.datum)}${Number.isFinite(Number(f.e.betrag)) ? ` (${euro(f.e.betrag)})` : ""}` };
      this._zielSetzen('[data-anker="hochladen"]', "center");
      this._render();
      return;
    }
    if (a === "hoch-ziel-weg") { this._hochZiel = null; this._render(); return; }
    if (a === "filter") { this._filter = el.dataset.wert; this._ebenZu.clear(); this._sammel = false; this._nichts = false; if (this._filter === "rechnungen") this._rechnungsGruppe = "alle"; this._render(); return; }
    if (a === "rechnungs-gruppe") { this._rechnungsGruppe = el.dataset.wert; this._render(); return; }
    if (a === "rechnungen") {
      this._tab = "dokumente";
      this._filter = "rechnungen";
      this._rechnungsGruppe = el.dataset.wert || "alle";
      this._suche = "";
      const nur = this._dokumente().filter((d) => d.rechnung?.stand === "vorschlag" && !d.abgeschlossen);
      if (this._rechnungsGruppe === "bestaetigen" && nur.length === 1) this._offen = nur[0].id;
      this._zielSetzen('[data-anker="rechnungen"]');
      this._render();
      return;
    }
    if (a === "zahlung-ja" || a === "zahlung-nein") {
      const ja = a === "zahlung-ja";
      await this._sp.speichern(el, async () => {
        const r = await this._dienst("zahlung", { aktion: ja ? "zuordnen" : "ablehnen", id: dok, buchung: el.dataset.buchung });
        if (!r) return this._letzterFehler || false;
        if (!r.ok) { this._meldung(r.fehler || "Nicht gespeichert.", true); return r.fehler || false; }
        this._meldung(ja ? "Zahlung zugeordnet – die Rechnung steht jetzt auch in peBs Kontoauszüge an der Buchung." : "Vorschlag verworfen.");
        this._ladenBald();
        return true;
      }, ja ? { laeuft: "Wird zugeordnet …", ok: "✓ Zugeordnet", fehler: "✗ Nicht zugeordnet" } : { laeuft: "Wird verworfen …", ok: "✓ Verworfen", fehler: "✗ Nicht verworfen" });
      return;
    }
    if (a === "zahlung-loesen-frage") { this._loesenFrage = dok; this._render(); return; }
    if (a === "zahlung-loesen-nein") { this._loesenFrage = null; this._render(); return; }
    if (a === "zahlung-loesen") {
      await this._sp.speichern(el, async () => {
        const r = await this._dienst("zahlung", { aktion: "loesen", id: dok });
        if (!r) return this._letzterFehler || false;
        if (!r.ok) { this._meldung(r.fehler || "Nicht gelöst.", true); return r.fehler || false; }
        this._loesenFrage = null;
        this._meldung("Zuordnung gelöst.");
        this._ladenBald();
        return true;
      }, { laeuft: "Wird gelöst …", ok: "✓ Gelöst", fehler: "✗ Nicht gelöst" });
      return;
    }
    if (a === "kontoauszug") {
      const pfad = el.dataset.pfad;
      if (pfadOk(pfad)) navigieren(`${pfad}?${new URLSearchParams({ pebs_suche: el.dataset.suche || "", pebs_t: String(Date.now()) }).toString()}`);
      return;
    }
    if (a === "suche-leer") { this._suche = ""; this._render(); return; }
    // Aufklappen: das Dokument bleibt erst stehen, wo es angetippt wurde, und gleitet dann an den oberen Rand
    if (a === "dok") {
      const auf = this._offen !== dok;
      this._offen = auf ? dok : null;
      this._entfernenFrage = null;
      this._abschlussFrage = null;
      this._anderOrdner = null;
      this._ebenZu.clear();
      if (auf) { this._antwortenGelesen(dok); this._zielSetzen(`[data-anker="dok:${CSS.escape(dok)}"]`); }
      this._gezeigteAufraeumen();
      this._render();
      return;
    }
    if (a === "aufgabe-auf") {
      const k = el.dataset.key;
      const auf = this._aufAufgabe !== k;
      this._aufAufgabe = auf ? k : null;
      this._entfernenFrage = null;
      if (auf) { this._antwortenGelesen(dok); this._zielSetzen(`[data-anker="block:${CSS.escape(k)}"]`); }
      if (auf && String(dok).startsWith("m")) this._mailGesehen(dok);
      this._gezeigteAufraeumen();
      this._render();
      return;
    }
    if (a === "antwort") { this._antwortZeigen(dok, el.dataset.key); return; }
    if (a === "antworten") {
      // Neue Antworten stehen unter „Zu tun“ › Rückfragen an Claude – ist es nur eine, gleich aufgeklappt
      const neu = this._rueckfragen().oben.filter((e) => e.x.status === "beantwortet" && !e.x.gelesen);
      this._tab = "zu_tun";
      if (neu.length === 1) { this._antwortZeigen(neu[0].d.id, `${neu[0].d.id}:${RF}`, "oben"); return; } // Sprung-Link
      this._zielSetzen('[data-anker="rueckfragen"]', "oben"); // Sprung-Link aus der Kopfzeile (ab 1.58.1 an den oberen Rand)
      this._render();
      return;
    }
    if (a === "fragen") {
      const text = (this.shadowRoot.querySelector(`textarea[name=frage][data-dok="${dok}"]`)?.value || "").trim();
      const wahl = this.shadowRoot.querySelector(`select[name=wann][data-dok="${dok}"]`)?.value || "sofort";
      if (!text) { this._meldung("Bitte eine Frage oder einen Auftrag eingeben.", true); return; }
      const [wann, stunden] = wahl.split(":");
      el.disabled = true;
      const r = await this._dienst("auftrag", { id: dok, text, wann, ...(stunden ? { stunden: Number(stunden) } : {}) });
      el.disabled = false;
      if (r?.ok) { delete this._entwurf[dok]; this._meldung(r.hinweis || "Gesendet."); }
      else if (r) this._meldung(r.fehler || "Nicht gesendet.", true);
      this._ladenBald();
      return;
    }
    if (a === "erledigt-zurueck") {
      await this._sp.speichern(el, async () => {
        const r = await this._dienst("auftrag", { auftrag: el.dataset.auftrag, aktion: "erledigt_zurueck" });
        this._ladenBald();
        if (r?.ok) { this._meldung(r.text || "Zurückgenommen."); return true; }
        if (r) { this._meldung(r.fehler || "Nicht zurückgenommen.", true); return r.fehler || false; }
        return false;
      });
      return;
    }
    if (a === "termin-zurueck") {
      if (!window.confirm("Diese Terminänderung zurücknehmen? Der Termin kommt in Google Kalender wieder auf die alte Zeit; eine dabei abgehakte Aufgabe ist wieder offen.")) return;
      await this._sp.speichern(el, async () => {
        const r = await this._dienst("auftrag", { auftrag: el.dataset.auftrag, aktion: "termin_zurueck", nr: Number(el.dataset.nr) });
        this._ladenBald();
        if (r?.ok) { this._meldung(r.text || "Zurückgenommen."); return true; }
        if (r) { this._meldung(r.fehler || "Nicht zurückgenommen.", true); return r.fehler || false; }
        return false;
      });
      return;
    }
    if (["auftrag-abbrechen", "auftrag-entfernen", "uebernehmen"].includes(a)) {
      const aktion = { "auftrag-abbrechen": "abbrechen", "auftrag-entfernen": "entfernen", uebernehmen: "uebernehmen" }[a];
      const r = await this._dienst("auftrag", { auftrag: el.dataset.auftrag, aktion, ...(a === "uebernehmen" ? { vorschlag: Number(el.dataset.nr) } : {}) });
      if (r && !r.ok) this._meldung(r.fehler || "Nicht gespeichert.", true);
      else if (a === "uebernehmen") this._meldung("Übernommen.");
      this._ladenBald();
      return;
    }
    if (["ab-start", "ab-jetzt", "ab-pause", "ab-weiter", "ab-abbrechen"].includes(a)) {
      const aktion = a.slice(3);
      if (aktion === "start" && !window.confirm("Alles in Paperless, was der Assistent noch nicht kennt, jetzt einmal von Claude auswerten lassen? Wie bei neuen Dokumenten: Aufgaben unter „Zu tun“, Weitergabe an die anderen peBs-Integrationen, Titel, Absender, Typ, Datum, Tags und Notiz in Paperless (die bisherigen Angaben merkt sich der Assistent). In Schüben zu 15, etwa 100 am Tag – das braucht Claude-Nutzung.")) return;
      if (aktion === "abbrechen" && !window.confirm("Durchsicht des Altbestands abbrechen? Was schon übernommen ist, bleibt in der Liste; der Rest bleibt unberührt.")) return;
      await this._sp.speichern(el, async () => {
        const r = await this._dienst("altbestand", { aktion });
        this._ladenBald();
        if (r?.ok) { this._meldung(r.text || "Gespeichert."); return true; }
        if (r) { this._meldung(r.fehler || "Nicht gespeichert.", true); return r.fehler || false; }
        return this._letzterFehler || false;
      }, { laeuft: aktion === "start" ? "Wird vorbereitet …" : "Wird gespeichert …", ok: "✓ Erledigt", fehler: "✗ Nicht gespeichert" });
      return;
    }
    if (a === "pl-uebernehmen") {
      await this._sp.speichern(el, async () => {
        const r = await this._dienst("paperless_uebernehmen", { paperless_id: Number(el.dataset.nr) });
        this._ladenBald();
        if (r?.ok) { this._meldung(r.hinweis || "Übernommen – Claude wertet es aus."); return true; }
        if (r) { this._meldung(r.fehler || "Nicht übernommen.", true); return r.fehler || false; }
        return this._letzterFehler || false;
      }, { laeuft: "Wird übernommen …", ok: "✓ Übernommen", fehler: "✗ Nicht übernommen" });
      return;
    }
    if (a === "z-bezahlt" || a === "z-keine") {
      const keine = a === "z-keine";
      await this._sp.speichern(el, async () => {
        const r = await this._dienst("zahlung", keine ? { aktion: "bezahlt", id: dok, art: "keine" } : { aktion: "bezahlt", id: dok });
        if (!r) return this._letzterFehler || false;
        if (!r.ok) { this._meldung(r.fehler || "Nicht gespeichert.", true); return r.fehler || false; }
        if (this._aufAufgabe === `${dok}:${ZL}`) this._aufAufgabe = null;
        this._meldung(r.text || "Gespeichert.", false, { name: "z-offen", dok, text: "Rückgängig" });
        this._ladenBald();
        return true;
      }, keine ? { laeuft: "Wird gespeichert …", ok: "✓ Erledigt", fehler: "✗ Nicht gespeichert" } : { laeuft: "Wird gespeichert …", ok: "✓ Als bezahlt markiert", fehler: "✗ Nicht gespeichert" });
      return;
    }
    if (a === "z-bar") { // ab 1.71: „Bar bezahlt“ – Rückgängig holt den Stand davor zurück (auch „Buchung wird gesucht“)
      await this._sp.speichern(el, async () => {
        const r = await this._dienst("zahlung", { aktion: "bezahlt", id: dok, art: "bar" });
        if (!r) return this._letzterFehler || false;
        if (!r.ok) { this._meldung(r.fehler || "Nicht gespeichert.", true); return r.fehler || false; }
        if (this._aufAufgabe === `${dok}:${ZL}`) this._aufAufgabe = null;
        this._meldung(r.text || "Bar bezahlt.", false, { name: "z-bar-zurueck", dok, text: "Rückgängig" });
        this._ladenBald();
        return true;
      }, { laeuft: "Wird gespeichert …", ok: "✓ Bar bezahlt", fehler: "✗ Nicht gespeichert" });
      return;
    }
    if (a === "z-nicht-bar" || a === "z-nicht-bar-zurueck" || a === "z-bar-zurueck") { // ab 1.71
      const nichtBar = a === "z-nicht-bar";
      await this._sp.speichern(el, async () => {
        const r = await this._dienst("zahlung", a === "z-bar-zurueck" ? { aktion: "bar_zurueck", id: dok }
          : { aktion: "nicht_bar", id: dok, zurueck: !nichtBar });
        if (!r) return this._letzterFehler || false;
        if (!r.ok) { this._meldung(r.fehler || "Nicht gespeichert.", true); return r.fehler || false; }
        this._meldung(r.text || "Gespeichert.", false, nichtBar ? { name: "z-nicht-bar-zurueck", dok, text: "Rückgängig" } : null);
        this._ladenBald();
        return true;
      }, nichtBar ? { laeuft: "Wird gespeichert …", ok: "✓ Nicht bar", fehler: "✗ Nicht gespeichert" } : { laeuft: "Wird zurückgenommen …", ok: "✓ Zurückgenommen", fehler: "✗ Nicht zurückgenommen" });
      return;
    }
    if (a === "z-suchen") { // ab 1.67: abgleichen und für diese Rechnung weiter gefasst suchen
      await this._sp.speichern(el, async () => {
        const r = await this._dienst("zahlung", { aktion: "suchen", id: dok });
        if (!r) return this._letzterFehler || false;
        if (!r.ok) { this._meldung(r.fehler || "Nicht gesucht.", true); return r.fehler || false; }
        if (r.ergebnis === "bezahlt" && this._aufAufgabe === `${dok}:${ZL}`) this._aufAufgabe = null;
        this._meldung(r.text || "Gesucht.");
        this._ladenBald();
        return true;
      }, { laeuft: "Wird gesucht …", ok: "✓ Gesucht", fehler: "✗ Nicht gesucht" });
      return;
    }
    if (a === "z-erledigt") { // ab 1.67: „Keine Zahlung gefunden – trotzdem erledigt“ bzw. „Keine davon – …“
      await this._sp.speichern(el, async () => {
        const r = await this._dienst("zahlung", { aktion: "erledigt", id: dok });
        if (!r) return this._letzterFehler || false;
        if (!r.ok) { this._meldung(r.fehler || "Nicht gespeichert.", true); return r.fehler || false; }
        if (this._aufAufgabe === `${dok}:${ZL}`) this._aufAufgabe = null;
        this._meldung(r.text || "Erledigt.", false, { name: "z-offen", dok, text: "Rückgängig" });
        this._ladenBald();
        return true;
      }, { laeuft: "Wird gespeichert …", ok: "✓ Erledigt", fehler: "✗ Nicht gespeichert" });
      return;
    }
    if (a === "z-offen" || a === "z-bestaetigen") {
      const offen = a === "z-offen";
      await this._sp.speichern(el, async () => {
        const r = await this._dienst("zahlung", { aktion: offen ? "offen" : "bestaetigen", id: dok });
        if (!r) return this._letzterFehler || false;
        if (!r.ok) { this._meldung(r.fehler || "Nicht gespeichert.", true); return r.fehler || false; }
        this._meldung(r.text || "Gespeichert.");
        this._ladenBald();
        return true;
      }, offen ? { laeuft: "Wird geöffnet …", ok: "✓ Wieder offen", fehler: "✗ Nicht geöffnet" } : { laeuft: "Wird gespeichert …", ok: "✓ Als bezahlt markiert", fehler: "✗ Nicht gespeichert" });
      return;
    }
    if (a === "z-doppelt-wahl") { // ab 1.63: „Doppelt – zu welcher Zahlung?“ öffnen bzw. schließen
      this._zDoppeltWahl = this._zDoppeltWahl === dok ? null : dok;
      if (this._zDoppeltWahl) this._zielSetzen(`[data-anker="dw:${CSS.escape(dok)}"]`);
      this._render();
      return;
    }
    if (a === "z-doppelt-nein") { this._zDoppeltWahl = null; this._render(); return; }
    if (a === "z-doppelt") {
      const von = el.dataset.von;
      await this._sp.speichern(el, async () => {
        const r = await this._dienst("zahlung", { aktion: "doppelt", id: dok, von });
        if (!r) return this._letzterFehler || false;
        if (!r.ok) { this._meldung(r.fehler || "Nicht gespeichert.", true); return r.fehler || false; }
        this._zDoppeltWahl = null;
        if (this._aufAufgabe === `${dok}:${ZL}`) this._aufAufgabe = null;
        this._meldung(r.text || "Als doppelt aussortiert.", false, { name: "z-nicht-doppelt", dok, text: "Rückgängig" });
        this._ladenBald();
        return true;
      }, { laeuft: "Wird aussortiert …", ok: "✓ Aussortiert", fehler: "✗ Nicht gespeichert" });
      return;
    }
    if (a === "z-nicht-doppelt") {
      await this._sp.speichern(el, async () => {
        const r = await this._dienst("zahlung", { aktion: "nicht_doppelt", id: dok });
        if (!r) return this._letzterFehler || false;
        if (!r.ok) { this._meldung(r.fehler || "Nicht gespeichert.", true); return r.fehler || false; }
        this._meldung(r.text || "Nicht doppelt.");
        this._ladenBald();
        return true;
      }, { laeuft: "Wird zurückgeholt …", ok: "✓ Zurückgeholt", fehler: "✗ Nicht gespeichert" });
      return;
    }
    if (a === "z-doppelt-zeigen") { // zwischen Doppel und behaltener Zahlung springen (Gruppe dafür aufklappen)
      const x = this._zahlungsEintraege().find((y) => y.id === el.dataset.wert);
      const g = this._zGruppeVon(x);
      if (!x || !g) { this._meldung("Die andere Zahlung steht nicht (mehr) in dieser Liste."); return; }
      if (ZAHLUNGS_GRUPPEN.find(([k]) => k === g)?.[4]) this._zAuf.add(g);
      this._zielSetzen(`[data-anker="z:${CSS.escape(g)}:${CSS.escape(x.id)}"]`, "anfang", 2500);
      this._render();
      return;
    }
    if (a === "z-gruppe") {
      const k = el.dataset.wert;
      if (this._zAuf.has(k)) this._zAuf.delete(k);
      else this._zAuf.add(k);
      this._zielSetzen(`[data-anker="zg:${CSS.escape(k)}"]`); // ab 1.58.2 auch beim Zuklappen (Knopf am Ende)
      this._render();
      return;
    }
    if (a === "z-giro") {
      // ab 1.98: GiroCode auf- und zuklappen; mit data-wert eine andere IBAN der Rechnung („neu“: erneut versuchen)
      const id = el.dataset.dok;
      const wert = el.dataset.wert || "";
      if (!wert && this._giro.has(id)) {
        this._giro.delete(id);
        delete this._form[`giro:${id}`];
        this._render();
        return;
      }
      this._zielSetzen(`[data-anker="${CSS.escape(`giro:${id}`)}"]`);
      await this._giroHolen(id, wert === "neu" ? "" : wert);
      return;
    }
    if (a === "z-giro-eintippen") {
      const id = el.dataset.dok;
      this._giro.set(id, { ...(this._giro.get(id) || {}), eintippen: true, eingabe_fehler: "" });
      this._render();
      this.shadowRoot.querySelector(`input[data-key="${CSS.escape(`giro:${id}`)}"]`)?.focus();
      return;
    }
    if (a === "z-giro-hand") {
      const id = el.dataset.dok;
      const feld = el.closest(".giro")?.querySelector("input[data-feld=iban]");
      const iban = String(feld?.value ?? this._form[`giro:${id}`]?.iban ?? "").replace(/\s+/g, "").toUpperCase();
      if (!iban) {
        this._giro.set(id, { ...(this._giro.get(id) || {}), eintippen: true, eingabe_fehler: "Bitte die IBAN von der Rechnung abschreiben." });
        this._render();
        return;
      }
      await this._giroHolen(id, iban);
      return;
    }
    if (a === "z-giro-bild") {
      const id = el.dataset.dok;
      const d = this._giro.get(id)?.daten;
      if (!d?.qr?.length) return;
      try {
        const blob = await giroPng(d.qr);
        const url = URL.createObjectURL(blob);
        const name = `GiroCode ${String(d.name || "Zahlung").replace(/[^0-9A-Za-zÄÖÜäöüß .-]+/g, " ").replace(/\s+/g, " ").trim().slice(0, 40)}${Number(d.betrag) > 0 ? ` ${Number(d.betrag).toFixed(2).replace(".", ",")} EUR` : ""}.png`;
        const link = document.createElement("a");
        link.href = url;
        link.download = name;
        link.style.display = "none";
        (this.shadowRoot || document.body).appendChild(link);
        link.click();
        link.remove();
        setTimeout(() => URL.revokeObjectURL(url), 30000);
        this._meldung(`„${name}“ wird gespeichert. Kommt nichts an – etwa in der App von Home Assistant –, den Code am PC oder Tablet zeigen und mit dem Handy scannen oder die Angaben einzeln kopieren.`);
      } catch (_err) {
        this._meldung("Als Bild speichern ging hier nicht – den Code am PC oder Tablet zeigen oder die Angaben einzeln kopieren.", true);
      }
      return;
    }
    if (a === "z-kopieren") {
      const wert = el.dataset.wert || "";
      const ok = wert && await PebsWeitergeben.kopieren(wert);
      this._meldung(ok ? `Kopiert: ${wert}` : "Kopieren ging nicht – Text lange antippen und markieren.", !ok);
      return;
    }
    if (a === "assistent-oeffnen") { this._imAssistenten(); return; }
    if (a === "abgleichen") {
      await this._sp.speichern(el, async () => {
        const r = await this._dienst("zahlungen_abgleichen");
        this._ladenBald();
        if (r?.ok) { this._meldung(`Abgleich: ${r.text}.`); return true; }
        if (r) { this._meldung(r.fehler || "Abgleich nicht möglich.", true); return r.fehler || false; }
        return this._letzterFehler || false;
      }, { laeuft: "Gleicht ab …", ok: "✓ Abgeglichen", fehler: "✗ Nicht abgeglichen" });
      return;
    }
    if (a === "zeige") { this._filter = "alle"; this._suche = ""; this._antwortZeigen(dok); return; }
    if (a === "erledigt-auf") {
      this._erledigtAuf = !this._erledigtAuf;
      this._zielSetzen('[data-anker="aufklapp:erledigt"]'); // ab 1.58.2 auch beim Zuklappen (Knopf am Ende)
      this._render();
      return;
    }
    if (a === "hoch") { const i = Number(el.dataset.nr); [this._stapel[i - 1], this._stapel[i]] = [this._stapel[i], this._stapel[i - 1]]; this._render(); return; }
    if (a === "weg") { const [s] = this._stapel.splice(Number(el.dataset.nr), 1); if (s?.vorschau) URL.revokeObjectURL(s.vorschau); this._render(); return; }
    if (a === "verwerfen") { this._stapel.forEach((s) => s.vorschau && URL.revokeObjectURL(s.vorschau)); this._stapel = []; this._titel = ""; this._fortschritt = []; this._render(); return; }
    if (a === "senden") { this._senden(); return; }
    if (a === "oeffnen") { this._oeffnen(dok); return; }
    if (a === "ort") {
      const pfad = el.dataset.pfad;
      if (pfad) { history.pushState(null, "", pfad); window.dispatchEvent(new CustomEvent("location-changed", { detail: { replace: false } })); }
      return;
    }
    if (a === "entfernen-frage") { this._entfernenFrage = dok; this._render(); return; }
    if (a === "entfernen-nein") { this._entfernenFrage = null; this._render(); return; }
    if (a === "haken") {
      await this._dienst("aufgabe", { id: dok, aufgabe: el.dataset.aufgabe, erledigt: el.dataset.wert === "1" }, false);
      this._ladenBald();
      return;
    }
    if (a === "weiter-antwort") { // „Weiterleiten an …?“ (ab 1.85.0)
      const ja = el.dataset.wert === "erledigt";
      const r = await this._dienst("aufgabe", { id: dok, aufgabe: el.dataset.aufgabe, status: el.dataset.wert });
      if (r) this._meldung(r.ok ? (ja ? "Wird weitergeleitet …" : "Wird nicht weitergeleitet.") : r.fehler || "Nicht gespeichert.", !r.ok);
      this._ladenBald();
      return;
    }
    if (a === "korr") { // „Verarbeitet und weitergeleitet an“ korrigieren (ab 1.88.0)
      const { tun, domain, eintrag } = el.dataset;
      if (tun === "wahl") {
        this._vtWahl = this._vtWahl?.dok === dok && this._vtWahl.domain === domain ? null : { dok, domain };
        this._render();
        return;
      }
      await this._korrigieren(dok, domain, tun, eintrag || "");
      return;
    }
    if (a === "status-zurueck") { // „Rückgängig“ nach einem Wechsel in der Auswahl einer Aufgabe (ab 1.59.0)
      const z = this._statusZurueck;
      this._statusZurueck = null;
      this._hinweis = null;
      if (!z) { this._renderSchonend(); return; }
      const r2 = await this._dienst("aufgabe", z.daten);
      if (r2?.ok) this._meldung(z.text);
      else if (r2) this._meldung(r2.fehler || "Nicht gespeichert.", true);
      this._ladenBald();
      return;
    }
    // Ab 1.61.0: „später …“ – zurückstellen bis zu einem Tag, eigenen Tag übernehmen, abbrechen, jetzt zurückholen
    if (a === "spaeter-setzen" || a === "spaeter-datum") {
      const f = this._spaeterForm;
      const tag = a === "spaeter-setzen" ? el.dataset.wert : this.shadowRoot.querySelector('input[name="spaeter-datum"]')?.value || f?.tag || "";
      if (!tag) { this._meldung("Bitte einen Tag wählen.", true); return; }
      const ziel = { id: dok, aufgabe: el.dataset.aufgabe };
      await this._sp.speichern(el, async () => {
        const r2 = await this._dienst("aufgabe", { ...ziel, spaeter: tag });
        if (!r2?.ok) return r2?.fehler || this._letzterFehler || false;
        const zurueck = f?.zurueck || { spaeter: "" };
        this._spaeterForm = null;
        this._statusZurueck = { daten: { ...ziel, ...zurueck }, text: zurueck.spaeter ? `Wieder zurückgestellt – kommt ${tagText(zurueck.spaeter)} wieder.` : zurueck.status ? `Wieder „${STATUS_NAME[zurueck.status] || zurueck.status}“.` : "Wieder unter „Zu tun“." };
        this._meldung(`Zurückgestellt – kommt ${tagText(tag)} wieder. Bis dahin unter „Zurückgestellt“.`, false, { name: "status-zurueck", dok, text: "Rückgängig" });
        this._ladenBald();
        return true;
      }, { laeuft: "Wird zurückgestellt …", ok: "✓ Zurückgestellt", fehler: "✗ Nicht zurückgestellt" });
      return;
    }
    if (a === "spaeter-abbrechen") { this._spaeterForm = null; this._render(); return; }
    if (a === "spaeter-weg") {
      const ziel = { id: dok, aufgabe: el.dataset.aufgabe };
      const r2 = await this._dienst("aufgabe", { ...ziel, spaeter: "" });
      if (r2?.ok) {
        this._statusZurueck = { daten: { ...ziel, spaeter: el.dataset.wert }, text: `Wieder zurückgestellt – kommt ${tagText(el.dataset.wert)} wieder.` };
        this._meldung("Zurückgeholt – steht wieder unter „Aufgaben“.", false, { name: "status-zurueck", dok, text: "Rückgängig" });
      } else if (r2) this._meldung(r2.fehler || "Nicht gespeichert.", true);
      this._ladenBald();
      return;
    }
    if (a === "plo-auf" || a === "plo-zeigen") {
      if (a === "plo-auf") this._ploAuf = !this._ploAuf;
      this._zielSetzen('[data-anker="plo"]', a === "plo-zeigen" ? "oben" : undefined);
      this._render();
      return;
    }
    if (a === "spaeter-auf") {
      this._spaeterAuf = !this._spaeterAuf;
      this._zielSetzen('[data-anker="aufklapp:spaeter"]'); // auch beim Zuklappen (Knopf am Ende) wie bei „Erledigt“
      this._render();
      return;
    }
    if (a === "neu") {
      // Animierter Knopf: ⟳ dreht sich, bis die neue Auswertung angefordert ist, danach ✓ bzw. Grund
      return PebsAktualisieren.anbinden(this.shadowRoot).aktualisieren(el, async () => {
        const r = await this._dienst("neu_auswerten", { id: dok });
        if (r?.ok) this._meldung(r.sofort === "geplant" ? "Wird gleich neu ausgewertet." : "Wird beim nächsten geplanten Lauf neu ausgewertet.");
        else if (r) this._meldung(r.fehler, true);
        this._ladenBald();
        return r?.ok ? true : r?.fehler || this._letzterFehler || false;
      });
    }
    if (a === "alle-ablage") {
      const r = await this._dienst("neu_auswerten", { alle_im_import: true });
      if (r?.ok) this._meldung(`${r.anzahl} Dokumente werden neu ausgewertet und bekommen dabei einen Ordner.`);
      else if (r) this._meldung(r.fehler, true);
      this._ladenBald();
      return;
    }
    // ab 1.57: PDFs mit Passwort
    if (a === "pdf-pw-speichern") { await this._sp.speichern(el, () => this._pdfPasswortSpeichern()); return; }
    if (a === "pdf-pw-zeigen") {
      const f = this.shadowRoot.querySelector("input[name=pdf_pw]");
      if (f) { f.type = f.type === "password" ? "text" : "password"; el.querySelector("ha-icon")?.setAttribute("icon", f.type === "password" ? "mdi:eye-outline" : "mdi:eye-off-outline"); }
      return;
    }
    if (a === "pdf-pw-weg-frage") { this._pwWegFrage = el.dataset.wert; this._render(); return; }
    if (a === "pdf-pw-weg-nein") { this._pwWegFrage = null; this._render(); return; }
    if (a === "pdf-pw-weg") {
      await this._sp.speichern(el, async () => {
        const r = await this._dienst("pdf_passwort", { aktion: "entfernen", kennung: el.dataset.wert });
        if (!r?.ok) return r?.fehler || this._letzterFehler || false;
        this._pwWegFrage = null;
        if (this._d) this._d.pdf_passwoerter = r.passwoerter || [];
        this._meldung("Passwort entfernt.");
        return true;
      }, { laeuft: "Wird entfernt …", ok: "✓ Entfernt", fehler: "✗ Nicht entfernt" });
      return;
    }
    if (a === "pdf-passwort-ort") { this._zuPdfPasswort(); return; }
    if (a === "pdf-alle-frage" || a === "pdf-alle-nein") { this._pdfAlleFrage = a === "pdf-alle-frage"; this._render(); return; }
    if (a === "pdf-alle") { await this._pdfAlleEntsperren(); return; }
    if (a === "ohne-entsperren" && dok) {
      const r = await this._dienst("wiederholen", { id: dok, ohne_entsperren: true });
      if (r?.ok) this._meldung("Wird mit Passwort weiterverarbeitet – Drive und Paperless bekommen es, wie es ist.");
      this._ladenBald();
      return;
    }
    if (a === "doch-importieren") {
      const r = await this._dienst("ordner_importieren", { namen: [el.dataset.name] });
      if (r?.ok) this._meldung(`Wird in etwa ${r.ruhe_min || 5} Minuten importiert.`);
      this._ladenBald();
      return;
    }
    if (a === "wiederholen") {
      const r = await this._dienst("wiederholen", { id: dok });
      if (r?.ok) this._meldung("Wird erneut versucht.");
      this._ladenBald();
      return;
    }
    if (["ablegen", "einsortieren-abschliessen", "verschieben"].includes(a)) { await this._einsortierenTun(el, dok, a); return; }
    if (a === "abschliessen") { await this._abschliessenTun(el, dok); return; }
    if (a === "geraet-uebernehmen") { await this._geraetUebernehmen(el, dok); return; }
    if (a === "abschluss-ja") {
      const f = this._abschlussFrage;
      if (!f || f.dok !== dok) return;
      const erledigen = !!this.shadowRoot.querySelector("input[name=aufgaben-erledigen]")?.checked;
      if (f.art === "einsortieren-abschliessen") await this._einsortierenTun(el, dok, f.art, erledigen);
      else await this._abschliessenTun(el, dok, erledigen);
      return;
    }
    if (a === "abschluss-nein") { this._abschlussFrage = null; this._render(); return; }
    if (a === "ander-ordner") { this._anderOrdner = this._anderOrdner === dok ? null : dok; delete this._form[`ablage:${dok}`]; this._render(); return; }
    if (a === "name-vorschlag") {
      const d = this._dokumente().find((x) => x.id === dok);
      const nv = d ? this._nameVorschlag(d) : "";
      if (nv) { (this._form[`ablage:${dok}`] ||= {}).name = nv; this._render(); }
      return;
    }
    if (a === "zurueck-import") {
      await this._sp.speichern(el, async () => {
        const r = await this._dienst("ablegen", { id: dok, zurueck: true });
        if (!r) return false;
        if (!r.ok) return r.fehler || "Nicht zurückgelegt.";
        this._ordner = null;
        this._anderOrdner = null;
        this._ebenZu.delete(dok);
        this._meldung(`Zurück im Import-Ordner – das Dokument steht wieder in der Liste.${(r.geloeschte_ordner || []).length ? ` Leere Ordner gelöscht: ${r.geloeschte_ordner.join(", ")}.` : ""}`);
        this._ladenBald();
        return true;
      }, { laeuft: "Wird zurückgelegt …", ok: "✓ Zurückgelegt", fehler: "✗ Nicht zurückgelegt" });
      return;
    }
    if (a === "wieder-oeffnen") {
      await this._sp.speichern(el, async () => {
        const r = await this._dienst("abschliessen", { id: dok, wieder_oeffnen: true });
        if (!r) return false;
        if (!r.ok) return r.fehler || "Nicht gespeichert.";
        this._ebenZu.delete(dok);
        this._meldung("Wieder in der Liste.");
        this._ladenBald();
        return true;
      }, { laeuft: "Wird zurückgeholt …", ok: "✓ Wieder in der Liste", fehler: "✗ Nicht gespeichert" });
      return;
    }
    if (a === "auto-zu-weg") { try { localStorage.setItem(AUTO_ZU_SPEICHER, this._autoZuListe().map((d) => d.auto_zu).sort().pop() || ""); } catch (_err) { this._meldung("Ausblenden geht in diesem Browser nicht.", true); } this._render(); return; }
    if (a === "auto-zu-zurueck") {
      const ids = this._autoZuListe().map((d) => d.id);
      await this._sp.speichern(el, async () => {
        const r = await this._dienst("abschliessen", { ids, wieder_oeffnen: true });
        if (!r?.ok) return r?.fehler || false;
        this._meldung(`${this._dZahl(r.anzahl)} wieder in der Liste – ${r.anzahl === 1 ? "es bleibt" : "sie bleiben"} dort, bis du ${r.anzahl === 1 ? "es" : "sie"} selbst abschließt.`);
        this._ladenBald();
        return true;
      }, { laeuft: "Wird zurückgeholt …", ok: "✓ Zurückgeholt", fehler: "✗ Nicht zurückgeholt" });
      return;
    }
    if (a === "sammel-auf") { this._dMarkLeeren(); this._sammel = true; this._sammelAus.clear(); this._render(); return; }
    if (a === "sammel-zu") { this._sammel = false; this._render(); return; }
    if (a === "sammel-los") {
      const ids = this._sammelKandidaten().filter((d) => d.ablage?.vorschlag && !this._sammelAus.has(d.id)).map((d) => d.id);
      if (!ids.length) return;
      await this._sp.speichern(el, async () => {
        const r = await this._dienst("ablegen", { ids, abschliessen: this._sammelAbschliessen });
        if (!r) return false;
        const teile = [`${r.eingeordnet} einsortiert`];
        if (r.abgeschlossen) teile.push(`${r.abgeschlossen} abgeschlossen`);
        if (r.offen) teile.push(`${r.offen} mit offenen Aufgaben ${r.offen === 1 ? "bleibt" : "bleiben"} in der Liste`);
        const fehler = r.fehler || [];
        if (fehler.length) teile.push(`${fehler.length} nicht: ${fehler.map((f) => `${f.titel} (${f.fehler})`).join("; ")}`);
        this._meldung(`${teile.join(", ")}.`, !r.ok || fehler.length > 0);
        if (r.eingeordnet) { this._sammel = false; this._sammelAus.clear(); this._ordner = null; }
        this._ladenBald();
        return r.ok ? true : fehler[0]?.fehler || "Nicht einsortiert.";
      }, { laeuft: "Wird einsortiert …", ok: "✓ Einsortiert", fehler: "✗ Nicht einsortiert" });
      return;
    }
    if (a === "nichts-auf") { this._dMarkLeeren(); this._nichts = true; this._nichtsAus.clear(); this._render(); return; }
    if (a === "nichts-zu") { this._nichts = false; this._render(); return; }
    if (a === "nichts-los") { // ab 1.65.0: alle mit „nichts zu tun“ abschließen – die Integration prüft jedes noch einmal
      const ids = this._nichtsTeilen(this._gefiltert()).mit.filter((d) => !this._nichtsAus.has(d.id)).map((d) => d.id);
      if (!ids.length) return;
      await this._sp.speichern(el, async () => {
        const r = await this._dienst("abschliessen", { ids, nichts_zu_tun: true });
        if (!r) return false;
        if (!r.ok) {
          this._meldung(r.fehler || "Nichts abgeschlossen.", true);
          this._ladenBald();
          return r.fehler || "Nichts abgeschlossen.";
        }
        const n = r.anzahl || 0;
        const ueber = r.uebersprungen || 0;
        this._nichts = false;
        this._nichtsAus.clear();
        this._nichtsZurueck = r.ids || [];
        this._meldung(`${n === 1 ? "1 Dokument" : `${n} Dokumente`} abgeschlossen – ${n === 1 ? "steht" : "stehen"} jetzt unter „Abgeschlossen“.${ueber ? ` ${ueber === 1 ? "Eins bleibt" : `${ueber} bleiben`} in der Liste, weil dort inzwischen etwas zu tun oder zu prüfen ist.` : ""}`, false, { name: "nichts-zurueck", dok: "", text: "Rückgängig" });
        this._ladenBald();
        return true;
      }, { laeuft: "Wird abgeschlossen …", ok: "✓ Abgeschlossen", fehler: "✗ Nicht abgeschlossen" });
      return;
    }
    if (a === "nichts-zurueck") { // „Rückgängig“ in der Meldung: genau die eben abgeschlossenen zurück in die Liste
      const ids = this._nichtsZurueck || [];
      this._nichtsZurueck = null;
      this._hinweis = null;
      if (!ids.length) { this._render(); return; }
      const r = await this._dienst("abschliessen", { ids, wieder_oeffnen: true });
      if (r?.ok) this._meldung(`${r.anzahl === 1 ? "1 Dokument" : `${r.anzahl} Dokumente`} wieder in der Liste.`);
      else if (r) this._meldung(r.fehler || "Nicht zurückgeholt.", true);
      this._ladenBald();
      return;
    }
    if (a === "sammel-vorschlag") {
      const r = await this._dienst("neu_auswerten", { alle_im_import: true, nur_ohne_vorschlag: true });
      if (r?.ok) this._meldung(`${r.anzahl} ${r.anzahl === 1 ? "Dokument wird" : "Dokumente werden"} neu ausgewertet und ${r.anzahl === 1 ? "bekommt" : "bekommen"} dabei einen Ordner-Vorschlag – ${this._sofortSatz()}`);
      else if (r) this._meldung(r.fehler, true);
      this._ladenBald();
      return;
    }
    if (a === "dub-ok") {
      // mehrere Kennungen (mit Komma) = „Diese N OK“: nur, was gerade zu sehen ist
      for (const id of (el.dataset.wert || "").split(",")) await this._dienst("dublette", { aktion: "gesehen", id });
      await this._laden();
      return;
    }
    if (a === "dub-alle" || a === "entmeld-alle") {
      const wo = a === "dub-alle" ? "dub" : "ent";
      if (el.dataset.wert === "1") this._dubAlle.add(wo); else this._dubAlle.delete(wo);
      this._render();
      return;
    }
    if (a === "dub-auf") { this._dubAnsicht.set(dok, el.dataset.wert === "1"); this._render(); return; }
    if (a === "dub-zurueck" || a === "dub-ja" || a === "dub-nein") {
      const r = await this._dienst("dublette", { aktion: a.slice(4), id: a === "dub-zurueck" ? el.dataset.wert : dok });
      if (r?.ok) { if (a === "dub-ja") { this._offen = null; if (String(this._aufAufgabe || "").startsWith(`${dok}:`)) this._aufAufgabe = null; this._gezeigteAufraeumen(); } this._meldung(r.text); }
      else if (r) this._meldung(r.fehler, true);
      this._ladenBald();
      return;
    }
    if (a === "entfernen") {
      const pl = !!this.shadowRoot.querySelector("input[name=pl-loeschen]")?.checked;
      const dr = !!this.shadowRoot.querySelector("input[name=dr-loeschen]")?.checked;
      const r = await this._dienst("entfernen", { id: dok, paperless_loeschen: pl, drive_loeschen: dr });
      if (r?.ok) { this._offen = null; this._entfernenFrage = null; this._gezeigteAufraeumen(); this._meldung(["Aus der Liste genommen.", ...(r.hinweise || [])].join(" ")); }
      else if (r) this._meldung(r.fehler, true);
      this._ladenBald();
      return;
    }
    if (a === "einsortieren") {
      const wert = el.dataset.wert;
      if (wert === this._d.einstellungen?.einsortieren) return;
      if (wert !== "aus" && !window.confirm("Einsortieren einschalten? Dafür sieht sich die Auswertung die Ordner unter dem Ablage-Ordner an. Bis die neue Ordnerstruktur steht, besser „Aus“ lassen.")) return;
      await this._dienst("einstellungen", { einsortieren: wert }, false);
      this._meldung("Gespeichert.");
      setTimeout(() => this._laden(), 1500);
      return;
    }
    if (a === "token") { await this._sp.speichern(el, () => this._tokenSpeichern()); return; }
    if (a === "token-weg") { const r = await this._dienst("schluessel_setzen", { token_entfernen: true }); if (r?.ok) this._meldung("Token entfernt."); this._ladenBald(); return; }
    if (a === "test") {
      const r = await this._dienst("sofort_test");
      if (r?.ok) this._meldung("Gestartet – die Aufgabe meldet sich in der Karte, sobald sie fertig ist.");
      else if (r) this._meldung(r.fehler, true);
      this._ladenBald();
      return;
    }
    if (a === "pruefen") { el.disabled = true; this._pruefung = await this._dienst("verbindung_pruefen"); this._render(); }
  }

  // ------------------------------------------------------------------ Sprung aus anderen Karten, Entscheidungen

  /* Oben: worum es geht (Hochladen für … / Entscheiden über …) und der Link zurück. */
  _kontextHtml() {
    const k = this._kontext;
    if (!k) return "";
    const zurueck = k.zurueck ? `<button class="knopf klein" data-aktion="zurueck"><ha-icon icon="mdi:arrow-left"></ha-icon><span>${esc(k.zurueckText || "Zurück")}</span></button>` : "";
    if (k.art === "dokument") {
      const mail = /^m/.test(k.dok || "");
      const d = mail ? this._mailFinden(k.dok) : this._dokumente().find((x) => x.id === k.dok);
      const text = mail && !d ? (this._mailListe ? "Diese E-Mail steht nicht mehr in der Liste." : "Lade …") : d ? `Aufgeklappt unten${k.herkunft ? ` – geöffnet aus „${esc(k.herkunft)}“` : ""}.` : this._d ? "Dieses Dokument steht nicht mehr in der Liste (entfernt oder älter als 400 Tage) – in Paperless ist es noch da." : "Lade …";
      return `<div class="kontext" data-anker="kontext"><div class="k-titel"><ha-icon icon="mdi:file-document-outline"></ha-icon><b>${esc(d ? this._titelVon(d) : k.titel || "Dokument")}</b></div>
        <div class="k-text">${text}</div>${zurueck ? `<div class="knoepfe">${zurueck}</div>` : ""}</div>`;
    }
    if (k.art === "hochladen") {
      const t = HOCHLADEN_TEXT[k.ziel] || {};
      const text = t.text || "Datei oder Foto wählen und hochladen – danach wertet Claude sie aus. Was zu tun ist, erledigst du gleich hier.";
      const fertig = k.hochgeladen ? `<div class="k-text gruen"><ha-icon icon="mdi:check-decagram-outline"></ha-icon> Hochgeladen – unten im Dokument geht es weiter${k.ziel === "fahrtenbuch" ? ": Sobald das Fahrtenbuch die Tankung vorschlägt, trägst du dort den km-Stand ein." : "."}</div>` : "";
      return `<div class="kontext ${k.hochgeladen ? "fertig" : ""}" data-anker="kontext"><div class="k-titel"><ha-icon icon="${esc(t.icon || "mdi:file-upload-outline")}"></ha-icon><b>${esc(k.titel || t.titel || "Dokument hochladen")}</b></div>
        <div class="k-text">${esc(text)}${k.herkunft ? ` Den Link zurück zu „${esc(k.herkunft)}“ hat das Dokument danach auch.` : ""}</div>${fertig}${zurueck ? `<div class="knoepfe">${zurueck}</div>` : ""}</div>`;
    }
    const g = this._entGruppe(k.ziel, k.gruppe);
    const n = g ? (g.eintraege || []).filter((e) => !e.art).length : null;
    const name = this._ents?.find((a) => a.domain === k.ziel)?.name || this._zielName(k.ziel) || "";
    return `<div class="kontext ${n === 0 ? "fertig" : ""}" data-anker="kontext"><div class="k-titel"><ha-icon icon="${esc(g?.icon || "mdi:scale-balance")}"></ha-icon><b>${esc(g?.titel || "Entscheidungen")}</b>${n ? `<span class="zahl">${n}</span>` : ""}${name ? `<small>${esc(name)}</small>` : ""}</div>
      <div class="k-text"><b>Hier triffst du die Entscheidungen.</b> ${g ? this._entWieText(g) : this._ents ? "Dazu gibt es gerade nichts." : "Lade …"}</div>
      ${g?.text ? this._hilfe(`ent-${k.ziel}-${g.key}`, "Woher kommen die Einträge?", absaetze(g.text)) : ""}
      ${n === 0 ? `<div class="k-text gruen"><ha-icon icon="mdi:check-decagram-outline"></ha-icon> ${esc(g.leer || "Alles entschieden.")}</div>` : ""}
      <div class="knoepfe">${zurueck}${k.alle ? "" : `<button class="knopf klein flach" data-aktion="kontext-alle">Alle Aufgaben zeigen</button>`}</div></div>`;
  }

  /* „Je Eintrag: „Als Tankung eintragen“ oder „Kein Tankbeleg“.“ – aus den Aktionen der Gruppe. */
  _entWieText(g) {
    const namen = [];
    for (const e of g.eintraege || []) if (!e.art) for (const x of e.aktionen || []) if (x.art !== "hochladen" && !namen.includes(x.name)) namen.push(x.name);
    if (!namen.length) return "";
    const liste = namen.map((n) => `„${esc(n)}“`);
    return `Je Eintrag: ${liste.length > 1 ? `${liste.slice(0, -1).join(", ")} oder ${liste[liste.length - 1]}` : liste[0]}. Entschiedenes verschwindet hier und in „${esc(this._ents?.find((a) => a.gruppen?.includes(g))?.name || "der Integration")}“.`;
  }

  /* Wofür gerade hochgeladen wird: Sprung „hochladen“ aus einer Karte oder „Beleg hochladen“ an einem Eintrag. */
  _hochladenZiel() {
    if (this._hochZiel) return this._hochZiel;
    const k = this._kontext;
    if (k?.art !== "hochladen") return null;
    return { ziel: k.ziel, titel: k.titel || HOCHLADEN_TEXT[k.ziel]?.titel || "Dokument hochladen" };
  }

  _zielName(ziel) { return (this._d?.ziele || []).find((z) => z.ziel === ziel)?.name || ""; }

  _zielVonDomain(domain) { return (this._d?.ziele || []).find((z) => z.domain === domain)?.ziel || ""; }

  /* Integrationen mit Entscheidungen: alle, die assistent_offen und assistent_entscheiden anbieten. */
  _anbieter() {
    const sv = this._hass?.services || {};
    return Object.keys(sv).filter((d) => d !== DOMAIN && sv[d]?.assistent_offen && sv[d]?.assistent_entscheiden).sort();
  }

  async _entsLaden(frisch = false) {
    if (!this._hass) return;
    if (this._entsLaeuft) { if (frisch) this._entsNochmal = true; return; }
    if (!frisch && this._ents && Date.now() - this._entsZeit < 20000) return;
    const domains = this._anbieter();
    if (!domains.length) { if (this._ents?.length) { this._ents = []; this._renderSchonend(); } else this._ents = []; return; }
    this._entsLaeuft = true;
    const aus = [];
    for (const domain of domains) {
      try {
        const r = await this._hass.callWS({ type: "call_service", domain, service: "assistent_offen", service_data: { mit_verworfen: true }, return_response: true });
        const res = r?.response;
        if (res?.ok) {
          aus.push({ domain, name: res.name || domain, gruppen: res.gruppen || [], meldungen: res.meldungen || [] });
          if (res.beleg_listen) this._belegListen = res.beleg_listen; // ab 1.106.0: Auswahllisten des Belegformulars
        } else aus.push({ domain, name: domain, gruppen: [], fehler: res?.fehler || "keine Antwort" }); // ab 1.108.1 nur noch ohne Antwort
      } catch (err) {
        aus.push({ domain, name: domain, gruppen: [], fehler: err?.message || String(err) });
      }
    }
    this._ents = aus;
    this._entsZeit = Date.now();
    this._entsLaeuft = false;
    if (this._entsNochmal) { this._entsNochmal = false; this._entsLaden(true); return; }
    this._renderSchonend();
  }

  _entsOffen() {
    const aus = [];
    for (const a of this._ents || []) for (const g of a.gruppen || []) for (const e of g.eintraege || []) aus.push({ a, g, e });
    return aus;
  }

  _entGruppe(domain, gruppe) {
    const a = (this._ents || []).find((x) => x.domain === domain);
    return (a?.gruppen || []).find((g) => g.key === gruppe) || (gruppe ? null : a?.gruppen?.[0] || null);
  }

  /* Eintrag zu einem Dokument (gleiches Paperless-Dokument) – etwa die vorgeschlagene Tankung zum Beleg. */
  _entsFuerDok(d) {
    if (!d.paperless_id) return [];
    // ab 1.76: dokumente = alle Dokumente eines Eintrags (z. B. mehrere Fotos derselben Packung)
    return this._entsOffen().filter((x) => entPaperless(x.e).includes(Number(d.paperless_id)));
  }

  _entSchluessel(a, g, e) { return `${a.domain}|${g.key}|${e.id}`; }

  _entFinden(key) {
    const [domain, gruppe, ...rest] = String(key || "").split("|");
    const id = rest.join("|");
    const a = (this._ents || []).find((x) => x.domain === domain);
    const g = (a?.gruppen || []).find((x) => x.key === gruppe);
    const e = [...(g?.eintraege || []), ...(g?.verworfen || [])].find((x) => String(x.id) === id);
    return a && g && e ? { a, g, e } : null;
  }

  /* Abschnitt „Zu entscheiden“ – im Sprung (k) nur die gewünschte Gruppe. */
  /* teil (ab 1.111.0, nur ohne Sprung k): "oben" = nur Bereiche, die die Integration mit `oben: true` schickt – sie
     stehen als Allererstes in „Zu tun“, noch vor Übersicht und Hinweisen (Wunsch des Nutzers vom 30.12.2026 für die
     Nachrichten auf dem Anrufbeantworter); "rest" = alle anderen unter „Zu entscheiden“. */
  _entsHtml(k, teil) {
    if (this._ents === null) return teil === "oben" ? "" : this._anbieter().length ? `<div class="hinweis"><ha-icon icon="mdi:timer-sand"></ha-icon>Lade Entscheidungen …</div>` : "";
    let html = "";
    let anzahl = 0;
    if (teil !== "rest") this._entPaarErster = null;
    for (const a of this._ents) {
      if (k && k.ziel && k.ziel !== a.domain) continue;
      if (a.fehler) html += `<div class="hinweis-box fehler"><ha-icon icon="mdi:alert-outline"></ha-icon><div><b>${esc(a.name)}</b><div>${esc(a.fehler)}</div></div></div>`;
      for (const g of a.gruppen || []) {
        if (k && k.gruppe && k.gruppe !== g.key) continue;
        if (!k && teil && (teil === "oben") !== !!g.oben) continue;
        const liste = g.eintraege || [];
        const weg = g.verworfen || [];
        if (!liste.length && !k) continue;
        anzahl += liste.length;
        const gk = `${a.domain}|${g.key}`;
        // im Sprung aus einer anderen Karte immer offen, sonst zugeklappt ab ENT_ZU_AB Einträgen (Wahl gemerkt)
        const offen = !!k || this._entGruppeOffen(gk, liste.length);
        const mitDetails = liste.some((e) => Array.isArray(e.details) && e.details.length);
        // Ab 1.58.1: rechts im Balken steht, was ein Tipp tut („zuklappen“/„aufklappen“) – der ganze Balken ist der
        // Knopf (kein eigener Knopf darin: _verdrahten hängt an jedes data-aktion einen Klick, beide würden schalten)
        const kopf = k ? "" : `<h4 class="ent-kopf" data-aktion="ent-bereich" data-key="${esc(gk)}" aria-expanded="${offen}" title="„${esc(g.titel)}“ ${offen ? "zuklappen" : "aufklappen"}"><ha-icon icon="${esc(g.icon || "mdi:scale-balance")}"></ha-icon><span class="ek-text"><span class="ek-titel">${esc(g.titel)}</span>${liste.length ? `<span class="zahl">${liste.length}</span>` : ""}<small class="von">${esc(a.name)}</small></span><span class="ek-schalter">${offen ? "zuklappen" : "aufklappen"}<ha-icon class="ent-kopf-pfeil" icon="${offen ? "mdi:chevron-up" : "mdi:chevron-down"}"></ha-icon></span></h4>`;
        if (!offen) {
          html += `<div class="ent-gruppe zu" data-anker="entgruppe:${esc(gk)}">${kopf}</div>`;
          continue;
        }
        const detailsSchalter = mitDetails && !k ? `<label class="schalter ent-details-immer"><input type="checkbox" data-aktion="ent-details-immer" data-key="${esc(gk)}" ${this._entDetailsImmer(gk) ? "checked" : ""}><span>Details immer zeigen</span></label>` : "";
        html += `<div class="ent-gruppe" data-anker="entgruppe:${esc(gk)}">
          ${kopf}
          ${k || !g.text ? "" : this._hilfe(`ent-${a.domain}-${g.key}`, "Woher kommen die Einträge?", absaetze(g.text))}
          ${detailsSchalter}
          ${g.fehler ? `<div class="hinweis-box fehler"><ha-icon icon="mdi:alert-outline"></ha-icon><div>${esc(g.fehler)}</div></div>` : ""}
          ${liste.map((e) => this._entHtml(a, g, e)).join("")}
          ${weg.length ? `<button class="aufklapp" data-aktion="verworfen-auf" data-key="${esc(gk)}" data-anker="aufklapp:verworfen:${esc(gk)}"><ha-icon icon="${this._verworfenAuf.has(gk) ? "mdi:chevron-up" : "mdi:chevron-down"}"></ha-icon>${this._verworfenText(weg)}</button>${this._verworfenAuf.has(gk) ? weg.map((e) => this._entHtml(a, g, e, true)).join("") : ""}` : ""}
          ${k ? "" : this._fussKnopf({ aktion: "ent-bereich", key: gk, text: `„${g.titel}“ zuklappen` })}
        </div>`;
      }
    }
    if (k) {
      const zurueck = k.zurueck && this._entGruppe(k.ziel, k.gruppe)?.eintraege?.length > 2 ? `<div class="knoepfe"><button class="knopf klein" data-aktion="zurueck"><ha-icon icon="mdi:arrow-left"></ha-icon><span>${esc(k.zurueckText || "Zurück")}</span></button></div>` : "";
      return html + zurueck;
    }
    if (teil === "oben") return html ? `<div class="ents ents-oben" data-anker="ents-oben">${html}</div>` : "";
    return html ? `<div class="ents" data-anker="ents"><h3><ha-icon icon="mdi:scale-balance"></ha-icon>Zu entscheiden${anzahl ? `<span class="zahl">${anzahl}</span>` : ""}</h3>${html}</div>` : "";
  }

  /* Adresse des Dokuments eines Eintrags (oder einer Zeile seiner Details): das genannte Dokument des Assistenten
     (Feld dokument, ab 1.52), sonst das mit derselben Paperless-Kennung, sonst die Datei, die die Integration selbst
     anbietet (datei – auch Fotos und Sprachnachrichten), sonst Paperless direkt (nur Administratoren). */
  _entDokPfad(e) {
    const datei = typeof e?.datei === "string" && pfadOk(e.datei) ? e.datei : "";
    const id = typeof e?.dokument === "string" ? e.dokument : "";
    if (id && this._dokumente().some((d) => d.id === id)) return `/api/${DOMAIN}/datei/${encodeURIComponent(id)}`;
    const pid = Number(e?.paperless_id);
    if (Number.isInteger(pid) && pid > 0) {
      const dok = this._dokumente().find((d) => Number(d.paperless_id) === pid);
      if (dok) return `/api/${DOMAIN}/datei/${encodeURIComponent(dok.id)}`;
      if (datei) return datei;
      return this._hass?.user?.is_admin ? `/api/${DOMAIN}/paperless/${pid}` : "";
    }
    return datei;
  }

  /* „Beleg suchen“ (ab 1.53): für Zahlungen ohne Datei (Betrag und Tag), nur Administratoren – die Suche in Paperless
     läuft über den Dienst beleg_suchen. */
  _belegSucheMoeglich(x) {
    return !!this._hass?.user?.is_admin && !!this._hass?.services?.[DOMAIN]?.beleg_suchen &&
      x?.betrag !== null && x?.betrag !== undefined && x?.betrag !== "" && Number.isFinite(Number(x.betrag)) &&
      Math.abs(Number(x.betrag)) >= 0.01 && /^\d{4}-\d{2}-\d{2}/.test(String(x?.datum || ""));
  }

  _belegSucheTeile(okey, x, text) {
    const s = this._belegSuche.get(okey);
    if (!s) return { knopf: `<button class="link" data-aktion="beleg-suchen" data-key="${esc(okey)}" data-betrag="${esc(x.betrag)}" data-datum="${esc(String(x.datum).slice(0, 10))}" data-text="${esc(String(text || "").slice(0, 600))}"><ha-icon icon="mdi:file-search-outline"></ha-icon>Beleg suchen</button>`, liste: "" };
    if (s.laedt) return { knopf: `<span class="klein"><ha-icon icon="mdi:progress-clock"></ha-icon> sucht in Paperless …</span>`, liste: "" };
    const zu = `<button class="link" data-aktion="beleg-suche-zu" data-key="${esc(okey)}"><ha-icon icon="mdi:close"></ha-icon>Suche schließen</button>`;
    if (s.fehler) return { knopf: zu, liste: `<div class="beleg-suche"><div class="klein rot">Suche nicht möglich: ${esc(s.fehler)}</div></div>` };
    const gesucht = (s.gesucht || []).length ? `Gesucht: ${esc(s.gesucht.join(" · "))}` : "";
    const treffer = (s.treffer || []).map((t) => {
      const tKey = `${okey}¶${t.paperless_id}`;
      const pfad = this._entDokPfad({ dokument: t.dokument, paperless_id: t.paperless_id });
      const auf = !!pfad && this._entDokAuf.has(tKey);
      return `<div class="beleg-treffer" data-anker="entd:${esc(tKey)}">
          <div><ha-icon icon="mdi:file-document-outline"></ha-icon> <b>${esc(t.titel || "Dokument")}</b>${t.datum ? ` · ${esc(datum(t.datum))}` : ""}${t.korrespondent ? ` · ${esc(t.korrespondent)}` : ""}${t.dokumenttyp ? ` · ${esc(t.dokumenttyp)}` : ""}</div>
          ${t.warum ? `<div class="klein">${esc(t.warum)}</div>` : ""}
          ${t.auszug ? `<div class="klein beleg-auszug">„${esc(t.auszug)}“</div>` : ""}
          ${pfad ? `<div class="knoepfe">${this._entDokKnopf(tKey, {}, pfad, auf)}</div>` : ""}
          ${auf ? `<div class="ent-dok" data-ent-dok="${esc(pfad)}" data-ent-dok-key="${esc(tKey)}" data-anker="entdok:${esc(tKey)}"></div>` : ""}
        </div>`;
    }).join("");
    const unten = treffer ? [gesucht, s.mehr ? `${s.mehr} weitere Treffer` : ""].filter(Boolean).join(" · ") : `${esc(s.hinweis || "Nichts Passendes in Paperless gefunden.")}${gesucht ? ` ${gesucht}.` : ""}`;
    return { knopf: zu, liste: `<div class="beleg-suche">${treffer}${unten ? `<div class="klein">${unten}</div>` : ""}</div>` };
  }

  /* Knopf „Dokument anzeigen“ (ab 1.52 überall, wo ein Eintrag oder eine Zeile eine Datei hat): zeigt sie im Eintrag –
     Seiten, Foto oder Sprachnachricht. Kommt die Datei von der Integration selbst, nimmt er deren Beschriftung
     (datei_text, z. B. „Nachricht anhören“). */
  _entDokKnopf(okey, e, pfad, auf) {
    const eigen = pfad === e?.datei && e?.datei_text;
    const text = auf ? (eigen ? "Ausblenden" : "Dokument ausblenden") : (eigen ? e.datei_text : "Dokument anzeigen");
    const icon = auf ? "mdi:chevron-up" : (eigen && e.datei_icon) || "mdi:file-eye-outline";
    return `<button class="link ent-dok-knopf" data-aktion="ent-dok" data-key="${esc(okey)}"><ha-icon icon="${esc(icon)}"></ha-icon>${esc(text)}</button>`;
  }

  /* Nach jedem Zeichnen: gemerkte Dokumente an ihren Platz (Seiten bleiben gezeichnet), neue laden. */
  _entDoksEinsetzen() {
    const plaetze = [...(this.shadowRoot?.querySelectorAll("[data-ent-dok]") || [])];
    for (const platz of plaetze) {
      const pfad = platz.dataset.entDok;
      // ab 1.52 je Platz (Eintrag, Zeile der Details, Dokument) ein eigenes Element – dieselbe Datei darf zweimal offen sein
      const schl = platz.dataset.entDokKey || pfad;
      let c = this._entDoks.get(schl);
      if (!c) {
        c = this._entDokNeu(pfad, schl);
        this._entDoks.set(schl, c);
        this._entDokLaden(c);
      }
      c.zeit = Date.now();
      if (c.passwort && !c.entsperren) this._entDokPasswortZeigen(c); // ab 1.57: Passwörter können sich geändert haben
      if (c.el.parentNode !== platz) platz.appendChild(c.el);
      if (c.pdf && c.breite !== this._entDokBreite(platz)) this._pdfZeichnen(c, platz);
    }
    // höchstens ENT_DOK_MERKEN Dokumente behalten (die zuletzt gezeigten)
    if (this._entDoks.size > ENT_DOK_MERKEN) {
      const sichtbar = new Set(plaetze.map((x) => x.dataset.entDokKey || x.dataset.entDok));
      const alt = [...this._entDoks.entries()].filter(([p]) => !sichtbar.has(p)).sort((a, b) => a[1].zeit - b[1].zeit);
      for (const [p, c] of alt.slice(0, this._entDoks.size - ENT_DOK_MERKEN)) { this._entDokWeg(c); this._entDoks.delete(p); }
    }
  }

  _entDokNeu(pfad, schl = pfad) {
    const el = document.createElement("div");
    el.className = "ent-dok-inhalt";
    el.innerHTML = `<div class="klein ent-dok-laedt"><ha-icon icon="mdi:timer-sand"></ha-icon> Wird geladen …</div>`;
    // eigene Klicks (Zoom, Seiten, Öffnen) – das Element bleibt über das Neuzeichnen hinweg bestehen
    el.addEventListener("click", (ev) => {
      const k = ev.target.closest?.("[data-dok-aktion]");
      if (!k) return;
      ev.preventDefault();
      ev.stopPropagation();
      this._entDokAktion(schl, k.dataset.dokAktion);
    });
    return { pfad, schl, el, zeit: Date.now(), zoom: 1, bis: 2, seiten: 0, pdf: null, bild: "", ton: "", aufgaben: [] };
  }

  _entDokWeg(c) {
    for (const t of c.aufgaben || []) { try { t.cancel(); } catch (_err) { /* schon fertig */ } }
    if (c.pdf) { try { c.pdf.destroy(); } catch (_err) { /* egal */ } }
    if (c.bild) URL.revokeObjectURL(c.bild);
    if (c.ton) URL.revokeObjectURL(c.ton);
    c.pdf = null;
    c.el.remove();
  }

  _entDokBreite(platz) {
    return Math.max(240, Math.floor((platz || this.shadowRoot?.querySelector(".ent-dok"))?.clientWidth || 600));
  }

  async _pdfLib() {
    if (!PebsAssistentKarte._pdfjs) {
      PebsAssistentKarte._pdfjs = import(`${PDFJS_BASIS}pdf.min.js?v=${PDFJS_VERSION}`).then((m) => {
        m.GlobalWorkerOptions.workerSrc = `${PDFJS_BASIS}pdf.worker.min.js?v=${PDFJS_VERSION}`;
        return m;
      }).catch((err) => { PebsAssistentKarte._pdfjs = null; throw err; });
    }
    return PebsAssistentKarte._pdfjs;
  }

  async _entDokLaden(c) {
    try {
      const s = await this._hass.callWS({ type: "auth/sign_path", path: c.pfad, expires: 120 });
      const antwort = await fetch(s.path);
      if (!antwort.ok) throw new Error((await antwort.text().catch(() => "")).slice(0, 200) || `Fehler ${antwort.status}`);
      const typ = (antwort.headers.get("Content-Type") || "").split(";")[0].trim().toLowerCase();
      const daten = new Uint8Array(await antwort.arrayBuffer());
      const istPdf = typ === "application/pdf" || (daten[0] === 0x25 && daten[1] === 0x50 && daten[2] === 0x44 && daten[3] === 0x46);
      if (/^image\/(png|jpe?g|gif|webp|bmp)$/.test(typ)) {
        c.bild = URL.createObjectURL(new Blob([daten], { type: typ }));
        if (c.pfad.startsWith(BONZEILE)) { c.el.innerHTML = `<img class="bonzeile-bild" src="${c.bild}" alt="Diese Zeile auf dem Kassenzettel">`; return; }
        c.el.innerHTML = `${this._entDokLeiste(c)}<div class="ent-dok-seiten"><img class="ent-dok-bild" src="${c.bild}" alt="Dokument"></div>`;
        this._entDokZoomSetzen(c);
        return;
      }
      if (/^audio\//.test(typ)) {
        // ab 1.52: Sprachnachricht (z. B. Anrufbeantworter aus peBs FRITZ!Box-Infos) gleich hier abspielen
        c.ton = URL.createObjectURL(new Blob([daten], { type: typ }));
        c.el.innerHTML = `${this._entDokLeiste(c)}<audio class="ent-dok-ton" controls preload="auto" src="${c.ton}"></audio>`;
        return;
      }
      if (!istPdf) throw new Error("Diese Datei lässt sich hier nicht anzeigen.");
      const lib = await this._pdfLib();
      c.pdf = await lib.getDocument({ data: daten, wasmUrl: `${PDFJS_BASIS}wasm/`, useSystemFonts: true, enableXfa: false }).promise;
      c.seiten = c.pdf.numPages;
      const platz = c.el.parentNode;
      await this._pdfZeichnen(c, platz);
    } catch (err) {
      // ab 1.54: ein PDF mit Passwort (pdf.js meldet nur „No password given“) verständlich erklären – ab 1.57 mit
      // „Entsperren und neu einlesen“ (hinterlegtes Passwort) bzw. „Passwort hinterlegen“
      if (err?.name === "PasswordException") { c.passwort = true; this._entDokPasswortZeigen(c); return; }
      c.fehler = err?.message || String(err);
      if (c.pfad.startsWith(BONZEILE)) { c.el.innerHTML = `<div class="klein">Kein Bild dieser Zeile: ${esc(c.fehler)} Der ganze Kassenzettel steht unter „Dokument anzeigen“.</div>`; return; }
      c.el.innerHTML = `<div class="hinweis-box fehler"><ha-icon icon="mdi:alert-outline"></ha-icon><div>Dokument lässt sich hier nicht zeigen: ${esc(c.fehler)}<div class="knoepfe"><button class="knopf klein flach" data-dok-aktion="oeffnen"><ha-icon icon="mdi:open-in-new"></ha-icon>In neuem Fenster öffnen</button></div></div></div>`;
    }
  }

  /* ab 1.57: Wozu gehört eine Vorschau? Dokument im Assistenten (…/datei/<id>) oder in Paperless (…/paperless/<Kennung>)
     – für „Entsperren und neu einlesen“. Dateien anderer Integrationen: null. */
  _entDokZiel(c) {
    const m = String(c.pfad || "").match(new RegExp(`^/api/${DOMAIN}/(datei|paperless)/([^/?#]+)`));
    if (!m) return null;
    if (m[1] === "datei") return { id: decodeURIComponent(m[2]) };
    const pid = Number(m[2]);
    return Number.isInteger(pid) && pid > 0 ? { paperless_id: pid } : null;
  }

  _entDokPasswortZeigen(c) {
    const ziel = this._entDokZiel(c);
    const kann = !!this._hass?.user?.is_admin && !!this._hass?.services?.[DOMAIN]?.entsperren && !!ziel;
    const pw = (this._d?.pdf_passwoerter || []).length;
    let text = "Das PDF ist mit einem Passwort geschützt. Deshalb lässt es sich hier nicht zeigen, und weder Paperless noch Claude können es lesen.";
    if (kann && pw) text += " „Entsperren und neu einlesen“ öffnet es mit einem hinterlegten Passwort und liest die Fassung ohne Passwort neu ein.";
    else if (kann) text += " Hinterlege das Passwort unter Einstellungen → „PDFs mit Passwort“ – dann lässt es sich hier entsperren und neu einlesen.";
    else text += " Im neuen Fenster fragt der Browser meist nach dem Passwort.";
    c.fehler = text;
    const oeffnen = `<button class="knopf klein flach" data-dok-aktion="oeffnen"><ha-icon icon="mdi:open-in-new"></ha-icon>In neuem Fenster öffnen</button>`;
    let unten;
    if (c.entsperren === "frage") {
      unten = `<div class="frage"><b>Entsperren und neu einlesen?</b><div class="klein">Die Fassung ohne Passwort kommt als neues Dokument nach Drive und Paperless und wird ausgewertet; Titel, Absender, Typ und Tags aus Paperless übernimmt sie. Sobald Paperless sie hat, kommt die alte mit Passwort weg: in Paperless in den Papierkorb (dort wiederherstellbar), dazu ihre Datei in Drive und ihr Eintrag hier samt Auswertung und Aufgaben.</div><div class="knoepfe"><button class="knopf klein" data-dok-aktion="entsperren"><ha-icon icon="mdi:lock-open-variant-outline"></ha-icon>Ja, neu einlesen</button><button class="knopf klein flach" data-dok-aktion="entsperren-nein">Abbrechen</button></div></div>`;
    } else if (c.entsperren === "laeuft") {
      unten = `<div class="klein"><ha-icon icon="mdi:timer-sand"></ha-icon> Wird entsperrt …</div>`;
    } else if (c.entsperren === "fertig") {
      unten = `<div class="knoepfe">${c.neuId ? `<button class="knopf klein" data-dok-aktion="neu-zeigen"><ha-icon icon="mdi:file-document-outline"></ha-icon>Zum neuen Dokument</button>` : ""}</div>`;
    } else {
      unten = `<div class="knoepfe">${kann && pw ? `<button class="knopf klein" data-dok-aktion="entsperren-frage"><ha-icon icon="mdi:lock-open-variant-outline"></ha-icon>Entsperren und neu einlesen</button>` : ""}${kann && !pw ? `<button class="knopf klein" data-dok-aktion="passwort-ort"><ha-icon icon="mdi:key-plus"></ha-icon>Passwort hinterlegen</button>` : ""}${oeffnen}</div>`;
    }
    const meldung = c.entsperrenText ? `<div class="klein${c.entsperren === "fertig" ? "" : " rot"}">${esc(c.entsperrenText)}</div>` : "";
    c.el.innerHTML = `<div class="hinweis-box ${c.entsperren === "fertig" ? "warnung" : "fehler"}"><ha-icon icon="${c.entsperren === "fertig" ? "mdi:lock-open-variant-outline" : "mdi:file-lock-outline"}"></ha-icon><div>${c.entsperren === "fertig" ? "" : esc(text)}${meldung}${unten}</div></div>`;
  }

  async _entDokEntsperren(c) {
    const ziel = this._entDokZiel(c);
    if (!ziel) return;
    c.entsperren = "laeuft";
    c.entsperrenText = "";
    this._entDokPasswortZeigen(c);
    this._letzterFehler = "";
    const r = await this._dienst("entsperren", ziel);
    if (r?.ok) {
      c.entsperren = "fertig";
      c.entsperrenText = r.text || "Entsperrt – wird neu eingelesen.";
      c.neuId = r.id || "";
      this._ladenBald();
    } else {
      c.entsperren = "";
      c.entsperrenText = r?.fehler || this._letzterFehler || "Nicht entsperrt.";
    }
    this._entDokPasswortZeigen(c);
  }

  _entDokLeiste(c) {
    const pdf = !!c.pdf;
    if (c.ton) return `<div class="knoepfe ent-dok-leiste"><button class="knopf klein flach" data-dok-aktion="oeffnen" title="In neuem Fenster öffnen"><ha-icon icon="mdi:open-in-new"></ha-icon>Öffnen</button></div>`;
    return `<div class="knoepfe ent-dok-leiste">
      <button class="knopf klein flach" data-dok-aktion="kleiner" title="Kleiner" ${c.zoom <= ENT_DOK_ZOOM[0] ? "disabled" : ""}><ha-icon icon="mdi:magnify-minus-outline"></ha-icon></button>
      <span class="klein">${Math.round(c.zoom * 100)} %</span>
      <button class="knopf klein flach" data-dok-aktion="groesser" title="Größer" ${c.zoom >= ENT_DOK_ZOOM[ENT_DOK_ZOOM.length - 1] ? "disabled" : ""}><ha-icon icon="mdi:magnify-plus-outline"></ha-icon></button>
      ${pdf && c.seiten > 1 ? `<span class="klein">${Math.min(c.bis, c.seiten)} von ${c.seiten} ${c.seiten === 1 ? "Seite" : "Seiten"}</span>` : ""}
      <button class="knopf klein flach" data-dok-aktion="oeffnen" title="In neuem Fenster öffnen"><ha-icon icon="mdi:open-in-new"></ha-icon>Öffnen</button>
    </div>`;
  }

  /* Seiten auf Canvas zeichnen: so breit wie der Platz (mal Zoom), scharf für die Pixeldichte des Geräts. */
  async _pdfZeichnen(c, platz) {
    if (!c.pdf) return;
    for (const t of c.aufgaben) { try { t.cancel(); } catch (_err) { /* egal */ } }
    c.aufgaben = [];
    const lauf = (c.lauf || 0) + 1;
    c.lauf = lauf;
    c.breite = this._entDokBreite(platz);
    const bis = Math.min(c.bis, c.seiten);
    // Höhe halten, bis die Seiten wieder da sind – sonst rutscht die Ansicht beim Nachladen weg
    const hoehe = c.el.offsetHeight;
    if (hoehe) c.el.style.minHeight = `${hoehe}px`;
    const fertig = () => { if (c.lauf === lauf && c.el) c.el.style.minHeight = ""; };
    c.el.innerHTML = `${this._entDokLeiste(c)}<div class="ent-dok-seiten"></div>${c.seiten > bis ? `<div class="knoepfe"><button class="knopf klein flach" data-dok-aktion="mehr"><ha-icon icon="mdi:chevron-down"></ha-icon>Weitere Seiten (${c.seiten - bis})</button></div>` : ""}`;
    const seiten = c.el.querySelector(".ent-dok-seiten");
    // Breite innen (ohne Rand und Abstand des Rahmens) – angehängt genau gemessen, sonst geschätzt
    const innen = Math.max(200, (seiten.clientWidth || c.breite - 14) - 2);
    const dichte = Math.min(window.devicePixelRatio || 1, 3);
    for (let nr = 1; nr <= bis; nr++) {
      if (c.lauf !== lauf || !c.pdf) { fertig(); return; }
      try {
        const seite = await c.pdf.getPage(nr);
        const v1 = seite.getViewport({ scale: 1 });
        const css = innen * c.zoom;
        const viewport = seite.getViewport({ scale: (css / v1.width) * dichte });
        const canvas = document.createElement("canvas");
        canvas.width = Math.floor(viewport.width);
        canvas.height = Math.floor(viewport.height);
        canvas.style.width = `${Math.floor(css)}px`;
        canvas.className = "ent-dok-seite";
        seiten.appendChild(canvas);
        const aufgabe = seite.render({ canvas, viewport });
        c.aufgaben.push(aufgabe);
        await aufgabe.promise;
      } catch (err) {
        if (err?.name === "RenderingCancelledException") { fertig(); return; }
        seiten.insertAdjacentHTML("beforeend", `<div class="klein rot">Seite ${nr} lässt sich nicht zeichnen: ${esc(err?.message || err)}</div>`);
      }
    }
    fertig();
  }

  _entDokZoomSetzen(c) {
    const img = c.el.querySelector(".ent-dok-bild");
    if (img) img.style.width = `${Math.round(c.zoom * 100)}%`;
  }

  async _entDokAktion(schl, aktion) {
    const c = this._entDoks.get(schl);
    if (!c) return;
    if (aktion === "oeffnen") {
      try {
        const s = await this._hass.callWS({ type: "auth/sign_path", path: c.pfad, expires: 300 });
        window.open(s.path, "_blank", "noopener");
      } catch (err) {
        this._meldung(`Öffnen nicht möglich: ${err?.message || err}`, true);
      }
      return;
    }
    if (aktion === "mehr") { c.bis = c.seiten; this._pdfZeichnen(c, c.el.parentNode); return; }
    // ab 1.57: PDF mit Passwort
    if (aktion === "entsperren-frage" || aktion === "entsperren-nein") {
      c.entsperren = aktion === "entsperren-frage" ? "frage" : "";
      c.entsperrenText = "";
      this._entDokPasswortZeigen(c);
      return;
    }
    if (aktion === "entsperren") { await this._entDokEntsperren(c); return; }
    if (aktion === "passwort-ort") { this._zuPdfPasswort(); return; }
    if (aktion === "neu-zeigen" && c.neuId) {
      if (this._nurTab()) { this._imAssistenten(c.neuId); return; }
      await this._laden();
      this._filter = "alle";
      this._suche = "";
      this._antwortZeigen(c.neuId);
      return;
    }
    const i = ENT_DOK_ZOOM.indexOf(c.zoom);
    if (aktion === "groesser" && i < ENT_DOK_ZOOM.length - 1) c.zoom = ENT_DOK_ZOOM[i + 1];
    else if (aktion === "kleiner" && i > 0) c.zoom = ENT_DOK_ZOOM[i - 1];
    else return;
    if (c.pdf) this._pdfZeichnen(c, c.el.parentNode);
    else {
      const leiste = c.el.querySelector(".ent-dok-leiste");
      if (leiste) leiste.outerHTML = this._entDokLeiste(c);
      this._entDokZoomSetzen(c);
    }
  }

  /* Bereiche in „Zu entscheiden“: offen/zu und „Details immer zeigen“ je Bereich (domain|gruppe), im Browser gemerkt. */
  _entAnsichtLesen() {
    try {
      const d = JSON.parse(window.localStorage.getItem(ENT_ANSICHT_SPEICHER) || "{}");
      return d && typeof d === "object" && !Array.isArray(d) ? d : {};
    } catch (_err) {
      return {};
    }
  }

  _entAnsichtSetzen(gk, werte) {
    this._entAnsicht = { ...this._entAnsicht, [gk]: { ...(this._entAnsicht[gk] || {}), ...werte } };
    try { window.localStorage.setItem(ENT_ANSICHT_SPEICHER, JSON.stringify(this._entAnsicht)); } catch (_err) { /* nur für diese Sitzung */ }
  }

  _entGruppeOffen(gk, anzahl) {
    const auf = this._entAnsicht[gk]?.auf;
    return typeof auf === "boolean" ? auf : anzahl <= ENT_ZU_AB;
  }

  _entDetailsImmer(gk) {
    const d = this._entAnsicht[gk]?.details;
    return typeof d === "boolean" ? d : true;
  }

  _entDetailsOffen(key) {
    if (this._entDetails.has(key)) return this._entDetails.get(key);
    const [domain, gruppe] = String(key).split("|");
    return this._entDetailsImmer(`${domain}|${gruppe}`);
  }

  /* Details eines Eintrags: z. B. die einzelnen Zahlungen eines Vertrags oder Empfängers – mit Knöpfen je Zeile. */
  _entDetailsHtml(key, e, busy) {
    const zeilen = (Array.isArray(e.details) ? e.details : []).filter((r) => r && typeof r === "object");
    if (!zeilen.length) return "";
    const auf = this._entDetailsOffen(key);
    const titel = e.details_titel || (zeilen.length > 1 ? `${zeilen.length} Einzelheiten` : "Details");
    const knopf = `<button class="link ent-details-knopf" data-aktion="ent-details" data-key="${esc(key)}"><ha-icon icon="${auf ? "mdi:chevron-up" : "mdi:chevron-down"}"></ha-icon>${esc(titel)}</button>`;
    if (!auf) return `<div class="ent-details-block">${knopf}</div>`;
    const html = zeilen.map((r) => {
      const tag = String(r.datum || "");
      const angaben = (Array.isArray(r.angaben) ? r.angaben : []).filter((x) => Array.isArray(x) && x[1] !== undefined && x[1] !== null && String(x[1]).trim() !== "");
      const link = r.link && pfadOk(r.link.pfad) ? `<button class="link" data-aktion="ent-link" data-pfad="${esc(r.link.pfad)}" data-suche="${esc(r.link.suche || "")}"><ha-icon icon="${esc(r.link.icon || "mdi:open-in-app")}"></ha-icon>${esc(r.link.text || "Ansehen")}</button>` : "";
      const knoepfe = (Array.isArray(r.aktionen) ? r.aktionen : []).map((x) => `<button class="knopf klein flach" data-aktion="ent-teil" data-key="${esc(key)}" data-teil="${esc(r.id)}" data-ent="${esc(x.key)}" ${busy ? "disabled" : ""}><ha-icon icon="${esc(x.icon || "mdi:check")}"></ha-icon>${esc(x.name)}</button>`).join("");
      // ab 1.52: eigene Datei je Zeile (z. B. jeder von zwei gleichen Kassenzetteln, beide Abrechnungen eines Monats)
      const rKey = `${key}§${r.id ?? ""}`;
      const rPfad = this._entDokPfad(r);
      const rAuf = !!rPfad && this._entDokAuf.has(rKey);
      const dokK = rPfad ? this._entDokKnopf(rKey, r, rPfad, rAuf) : "";
      // ab 1.53: Zahlung ohne Datei – den Beleg in Paperless suchen (Betrag, Nummern aus dem Buchungstext)
      const suche = !rPfad && this._belegSucheMoeglich(r) ? this._belegSucheTeile(rKey, r, `${r.titel || ""} ${r.text || ""}`) : null;
      return `<div class="ent-d-zeile"${rPfad ? ` data-anker="entd:${esc(rKey)}"` : ""}>
        <div class="ent-d-kopf">${tag ? `<b>${esc(datum(tag))}</b>` : ""}<span class="ent-d-titel">${esc(r.titel || "")}</span><span class="ent-d-betrag">${r.betrag !== null && r.betrag !== undefined && Number.isFinite(Number(r.betrag)) ? esc(euro(r.betrag)) : ""}</span></div>
        ${r.text ? `<div class="ent-d-text">${esc(r.text)}</div>` : ""}
        ${angaben.length ? `<div class="ent-d-angaben">${angaben.map(([k, v]) => `<span><i>${esc(k)}:</i> ${esc(v)}</span>`).join("")}</div>` : ""}
        ${link || knoepfe || dokK || suche ? `<div class="knoepfe ent-d-knoepfe">${knoepfe}${dokK}${suche?.knopf || ""}${link}</div>` : ""}
        ${rAuf ? `<div class="ent-dok" data-ent-dok="${esc(rPfad)}" data-ent-dok-key="${esc(rKey)}" data-anker="entdok:${esc(rKey)}"></div>` : ""}
        ${suche?.liste || ""}
      </div>`;
    }).join("");
    return `<div class="ent-details-block">${knopf}<div class="ent-details">${html}</div></div>`;
  }

  _verworfenText(weg) {
    const n = weg.filter((e) => !e.art).length;
    const r = weg.filter((e) => e.art === "regel").length;
    const teile = [n ? `Verworfen (${n})` : "", r ? `${r === 1 ? "Regel" : "Regeln"} (${r})` : ""].filter(Boolean);
    return `${teile.join(" · ")} – ${n ? "wiederherstellen" : ""}${n && r ? " oder " : ""}${r ? "löschen" : ""}`;
  }

  /* praefix: „dok-“ für den Eintrag im aufgeklappten Dokument (derselbe Eintrag steht dann auch oben in der Liste). */
  _entHtml(a, g, e, verworfen = false, praefix = "") {
    const key = this._entSchluessel(a, g, e);
    const auf = !verworfen && this._formAuf === key;
    const tag = String(e.datum || "");
    const dok = e.paperless_id ? this._dokumente().find((d) => Number(d.paperless_id) === Number(e.paperless_id)) : null;
    const bild = e.bild ? this._signiert.get(`e:${e.bild}`)?.pfad : "";
    const busy = this._entsBusy === key;
    // ab 1.55: Mit offenem Formular ist dessen „Speichern“ der Hauptknopf – ein Hauptknopf ohne Formular (z. B.
    // „Übernehmen“ der angezeigten Werte) verschwindet so lange, damit Getipptes nicht daran vorbei verloren geht.
    const knoepfe = (e.aktionen || []).filter((x) => !(auf && x.haupt && !x.formular && x.art !== "hochladen")).map((x) => {
      const ak = x.art === "hochladen" ? "ent-hochladen" : x.formular ? "ent-form" : "ent-tun";
      const an = x.formular && auf;
      return `<button class="knopf klein ${x.haupt && !an ? "" : "flach"}" data-aktion="${ak}" data-key="${esc(key)}" data-ent="${esc(x.key)}" ${busy ? "disabled" : ""}><ha-icon icon="${esc(x.icon || "mdi:check")}"></ha-icon>${esc(x.name)}</button>`;
    }).join("");
    const offeneFrage = this._bestaetigen?.startsWith(`${key}§`) ? (e.aktionen || []).find((x) => `${key}§${x.key}` === this._bestaetigen) : null;
    const art = e.art === "vorschlag" ? "vorschlag" : e.art === "regel" ? "regel" : "";
    // Dokument des Eintrags (Paperless bzw. Datei der Integration): mit offenem Formular immer, sonst auf Wunsch
    const paar = verworfen ? "" : this._entPaarHtml(key, e, praefix); // ab 1.91.0: beide Dokumente unter der Frage
    // ab 1.106.0: Eintrag mit Belegformular (Feld beleg) – Bild und Formular stehen immer nebeneinander offen
    // (im aufgeklappten Dokument – praefix – steht dafür „Beleg bearbeiten“). Von mehreren Belegen ist der erste
    // offen, die anderen klappt „Beleg prüfen“ auf: jedes offene Formular lädt sein Bild.
    const belegDa = !verworfen && !praefix && e.beleg && typeof e.beleg === "object" ? e.beleg : null;
    const belegOffen = !!belegDa && this._belegAuf.has(key); // ab 1.109.0: zugeklappt, bis du „Beleg prüfen“ tippst
    // zugeklappt steht nur da, was fehlt (je Zeile des Belegs ein Punkt) – ohne Eingabefelder, über die man wischt
    const belegKurz = belegDa && !belegOffen ? this._belegKurzHtml(belegDa) : "";
    const beleg = belegOffen ? belegDa : null;
    const belegKnopf = belegDa ? `<button class="knopf klein ${belegOffen ? "flach" : ""}" data-aktion="beleg-auf" data-key="${esc(key)}"><ha-icon icon="${belegOffen ? "mdi:chevron-up" : "mdi:receipt-text-edit-outline"}"></ha-icon>${belegOffen ? "Formular zuklappen" : "Beleg prüfen"}</button>` : "";
    const dokPfad = verworfen || paar ? "" : this._entDokPfad(e);
    const dokAuf = !beleg && !!dokPfad && (auf || this._entDokAuf.has(key));
    const dokKnopf = dokPfad && !auf && !belegDa ? this._entDokKnopf(key, e, dokPfad, dokAuf) : "";
    const suche = !verworfen && !paar && !dokPfad && !(Array.isArray(e.details) && e.details.length) && this._belegSucheMoeglich(e)
      ? this._belegSucheTeile(key, e, `${e.titel || ""} ${e.unter || ""} ${e.hinweis || ""}`) : null;
    return `<div class="ent ${auf ? "auf" : ""} ${verworfen ? "verworfen" : ""} ${art ? `ent-${art}` : ""}" data-anker="${praefix}${verworfen ? "weg" : "ent"}:${esc(key)}">
      <div class="ent-zeile">
        ${bild ? `<img class="ent-bild" src="${esc(bild)}" alt="" loading="lazy" data-aktion="${dokPfad && !auf ? "ent-dok" : "ent-ansehen"}" data-key="${esc(key)}" title="Beleg anzeigen">` : ""}
        ${art ? `<ha-icon class="ent-art" icon="${art === "vorschlag" ? "mdi:lightbulb-on-outline" : "mdi:filter-check-outline"}"></ha-icon>` : tag ? `<div class="ent-datum"><b>${esc(kurzDatum(tag))}</b><span>${esc(tag.slice(0, 4))}</span></div>` : ""}
        <div class="ent-text">
          ${art === "vorschlag" ? `<span class="chip vorschlag-chip">Vorschlag</span>` : ""}
          <div class="ent-titel">${esc(e.titel || "")}</div>
          ${e.unter ? `<div class="klein">${esc(e.unter)}</div>` : ""}
          ${e.hinweis ? `<div class="klein ent-hinweis">${esc(e.hinweis)}</div>` : ""}
          ${dok && this._tab === "zu_tun" ? `<button class="link" data-aktion="zeige" data-dok="${esc(dok.id)}"><ha-icon icon="mdi:file-document-outline"></ha-icon>${esc(this._titelVon(dok))}</button>` : ""}
          ${e.datei && !bild && !dokPfad ? `<button class="link" data-aktion="ent-ansehen" data-key="${esc(key)}"><ha-icon icon="${esc(e.datei_icon || "mdi:file-eye-outline")}"></ha-icon>${esc(e.datei_text || "Beleg ansehen")}</button>` : ""}
          ${dokKnopf}${suche?.knopf || ""}
        </div>
        <div class="ent-betrag">${e.betrag !== null && e.betrag !== undefined && Number.isFinite(Number(e.betrag)) ? esc(euro(e.betrag)) : ""}</div>
      </div>
      ${belegKurz}
      ${beleg ? `<div class="knoepfe beleg-oben">${belegKnopf}</div>` : ""}
      ${beleg ? this._belegHtml(beleg, dokPfad, `${praefix}beleg:${key}`) : ""}
      ${verworfen ? "" : this._entZeileHtml(praefix, key, e)}
      ${verworfen ? "" : this._entTabelleHtml(e)}
      ${paar}
      ${verworfen ? "" : this._entDetailsHtml(key, e, busy)}
      ${verworfen ? "" : this._entVerbundHtml(a, e)}
      <div class="knoepfe ent-knoepfe">${busy ? `<span class="klein"><ha-icon icon="mdi:progress-clock"></ha-icon> wird gespeichert …</span>` : knoepfe}${belegKnopf}</div>
      ${offeneFrage ? `<div class="frage"><b>${esc(offeneFrage.frage)}</b><div class="knoepfe"><button class="knopf klein rot-voll" data-aktion="ent-ja" data-key="${esc(key)}" data-ent="${esc(offeneFrage.key)}">${esc(offeneFrage.name)}</button><button class="knopf klein flach" data-aktion="ent-nein">Abbrechen</button></div></div>` : ""}
      ${dokAuf ? `<div class="ent-dok" data-ent-dok="${esc(dokPfad)}" data-ent-dok-key="${esc(praefix + key)}" data-anker="${praefix}entdok:${esc(key)}"></div>` : ""}
      ${suche?.liste || ""}
      ${auf ? this._entFormHtml(key, e) : ""}
    </div>`;
  }

  /* ab 1.73: „Dazu in anderen Integrationen“ (peBs-Verbund) unter jedem Eintrag in „Zu entscheiden“ – mit den Bezügen
     des Eintrags (Feld bezuege, z. B. buchung:…, bestellnr:…) und seines Dokuments (paperless_id, dokument). Die
     Zentrale sucht damit in allen anderen Integrationen (nicht in der, von der der Eintrag kommt) und bei den eigenen
     Dokumenten und Mails. Ohne Bezug und ohne Treffer keine Zeile. */
  _entVerbundHtml(a, e) {
    if (!a || !a.domain || !e || !e.id) return "";
    const bez = Array.isArray(e.bezuege) ? e.bezuege.map(String).filter(Boolean) : [];
    if (e.paperless_id) bez.push(`paperless:${e.paperless_id}`);
    if (e.dokument) bez.push(`dokument:${e.dokument}`);
    // ab 1.73.3: schluessel = Schlüssel aus „Weitergeben“ in der Karte der Integration (z. B. der Anruf beim
    // Rückruf der FRITZ!Box) – damit zeigt die Zeile auch Aufgaben und Claude-Fragen, die daraus entstanden sind
    const schluessel = e.schluessel ? String(e.schluessel) : "";
    if (!bez.length && !schluessel) return "";
    return PebsVerbund.html(this, { herkunft: a.domain, id: String(e.id), schluessel, bezuege: bez });
  }

  /* ab 1.55: Werte zum Vergleichen mit dem Dokument (Feld tabelle, z. B. was Claude aus einem Scan gelesen hat) –
     immer offen, gleich unter dem Hinweis. Zeile: name, wert (Zahl oder Text), einheit, hinweis; blass = bleibt, wie es
     ist (grau), unsicher = genau prüfen (orange mit ⚠). */
  _entTabelleHtml(e) {
    const zeilen = (Array.isArray(e.tabelle) ? e.tabelle : []).filter((r) => r && typeof r === "object" && r.name);
    if (!zeilen.length) return "";
    const wert = (r) => {
      const v = r.wert;
      const einheit = r.einheit ? ` ${r.einheit}` : "";
      if (v === null || v === undefined || v === "") return "–";
      if (typeof v === "number" && Number.isFinite(v)) return r.einheit === "€" ? euro(v) : `${v.toLocaleString("de-DE", { maximumFractionDigits: 3, useGrouping: false })}${einheit}`;
      return `${String(v)}${einheit}`;
    };
    const html = zeilen.map((r) => {
      const art = `${r.unsicher ? " unsicher" : ""}${r.blass ? " blass" : ""}`;
      return `<span class="ent-tab-name${art}">${r.unsicher ? `<ha-icon icon="mdi:alert-outline" title="genau prüfen"></ha-icon>` : ""}${esc(r.name)}</span><span class="ent-tab-wert${art}">${esc(wert(r))}</span><span class="ent-tab-hinweis${art}">${esc(r.hinweis || "")}</span>`;
    }).join("");
    return `<div class="ent-tab">${e.tabelle_titel ? `<div class="ent-tab-titel">${esc(e.tabelle_titel)}</div>` : ""}<div class="ent-tab-gitter">${html}</div></div>`;
  }

  /* ab 1.101: die nicht lesbare Zeile eines Kassenzettels als Bild direkt am Eintrag (Feld ausschnitt: paperless_id, nr,
     preise aller Zeilen) – der Assistent sucht die Beträge der Reihe nach im erkannten Text und schneidet aus. */
  _entZeileHtml(praefix, key, e) {
    const a = e?.ausschnitt;
    if (!a || !(Number(a.paperless_id) > 0) || !(Number(a.nr) > 0) || !Array.isArray(a.preise) || !a.preise.length) return "";
    const pfad = `${BONZEILE}${Number(a.paperless_id)}/${Number(a.nr)}/${a.preise.map((p) => (Number(p) || 0).toFixed(2)).join("_")}`;
    return `<div class="bonzeile"><div class="klein">So steht die Zeile auf dem Kassenzettel (hell unterlegt):</div><div class="ent-dok" data-ent-dok="${esc(pfad)}" data-ent-dok-key="${esc(`${praefix}zeile:${key}`)}"></div></div>`;
  }

  /* ------------------------------------------------------------------ Belegformular (ab 1.106.0)
     Wunsch des Nutzers vom 29.12.2026: jeder Kassenbeleg als Formular, das Foto daneben, alles von Hand änderbar –
     und nur hier im Assistenten (Grundregel für alle peBs-Integrationen). Das Formular liefert peBs Einkäufe (ab
     1.14.0): Feld beleg eines Eintrags unter „Zu entscheiden“ bzw. Dienst pebs_einkaeufe.beleg (holen, speichern,
     abschliessen, zuruecksetzen, neu_lesen, nicht_zaehlen, kategorie_neu). Eingaben liegen wie bei den anderen
     Formularen in this._form (Schlüssel „beleg:<Bon>“, Felder „k.<Kopffeld>“, „z.<Zeile>.<Feld>“, „rest“) und
     überstehen so das Neuzeichnen; die Zeilen (auch neue und gelöschte) merkt this._belegZeilen. */
  _belegSchl(f) { return `beleg:${f.id}`; }

  _belegZahl(x, stellen = 2) {
    if (x === null || x === undefined || x === "") return "";
    const n = Number(x);
    if (!Number.isFinite(n)) return "";
    return stellen === 2 ? n.toFixed(2).replace(".", ",") : String(Math.round(n * 1000) / 1000).replace(".", ",");
  }

  _belegKatName(wert) { return (this._belegListen?.kategorien || []).find((k) => k.wert === wert)?.name || ""; }

  /* Zeilen des Formulars: die vom Beleg plus die hier hinzugefügten, ohne die hier gelöschten. */
  _belegZeilenVon(f) {
    const fk = this._belegSchl(f);
    let z = this._belegZeilen.get(fk);
    if (!z) {
      z = (f.zeilen || []).map((x, i) => ({ zid: `a${i}`, basis: x }));
      this._belegZeilen.set(fk, z);
    }
    return z;
  }

  _belegWert(fk, feld, standard) {
    const w = this._form[fk];
    return w && feld in w ? w[feld] : standard;
  }

  /* ab 1.109.0 – der zugeklappte Beleg: nur was fehlt, als Liste (keine Felder). */
  _belegKurzHtml(f) {
    const offen = Array.isArray(f.offen) ? f.offen : [];
    if (f.liest) return `<div class="hinweis beleg-kurz"><ha-icon icon="mdi:timer-sand"></ha-icon>Claude liest diesen Beleg gerade neu.</div>`;
    if (!offen.length) return "";
    return `<div class="hinweis-box beleg-offen beleg-kurz"><ha-icon icon="mdi:alert-circle-outline"></ha-icon><div><b>Noch offen</b><ul>${offen.slice(0, 8).map((t) => `<li>${esc(t)}</li>`).join("")}</ul>${offen.length > 8 ? `<div class="klein">… und ${offen.length - 8} weitere</div>` : ""}<div class="klein">„Beleg prüfen“ klappt das Formular mit dem Beleg daneben auf.</div></div></div>`;
  }

  /* Das Formular. schl = Schlüssel für das Bild daneben, pfad = Adresse des Dokuments ("" = keins). */
  _belegHtml(f, pfad, schl) {
    if (!f || !f.id) return "";
    const fk = this._belegSchl(f);
    const L = this._belegListen || { kategorien: [], personen: [{ wert: "", name: "Familie" }], vermerke: [] };
    const busy = this._belegBusy === fk;
    const k = f.kopf || {};
    const feld = (name, text, wert, extra = "") => `<label class="ent-feld beleg-f-${name}"><span>${text}</span><input class="feld" data-key="${esc(fk)}" data-feld="k.${name}" value="${esc(this._belegWert(fk, `k.${name}`, wert))}" autocomplete="off" ${extra}></label>`;
    const fehlt = new Set(f.offen_arten || []);
    const kopf = `<div class="beleg-kopf">
        <label class="ent-feld${fehlt.has("datum") ? " beleg-fehlt" : ""}"><span>Belegdatum</span><input class="feld" type="date" data-key="${esc(fk)}" data-feld="k.datum" value="${esc(this._belegWert(fk, "k.datum", k.datum || ""))}"></label>
        ${feld("uhrzeit", "Uhrzeit", k.uhrzeit || "", 'inputmode="numeric" placeholder="HH:MM"')}
        <label class="ent-feld beleg-breit${fehlt.has("absender") ? " beleg-fehlt" : ""}"><span>Absender (von wem der Beleg ist)</span><input class="feld" data-key="${esc(fk)}" data-feld="k.absender" value="${esc(this._belegWert(fk, "k.absender", k.absender || ""))}" autocomplete="off"></label>
        <label class="ent-feld beleg-breit"><span>Zahlungsvermerk</span><select class="feld" data-key="${esc(fk)}" data-feld="k.vermerk">${(L.vermerke || []).map((v) => `<option value="${esc(v.wert)}" ${String(this._belegWert(fk, "k.vermerk", k.vermerk || "bezahlt")) === v.wert ? "selected" : ""}>${esc(v.name)}</option>`).join("")}</select></label>
        <label class="ent-feld${fehlt.has("summe") ? " beleg-fehlt" : ""}"><span>Gesamtsumme (€)</span><input class="feld" inputmode="decimal" data-key="${esc(fk)}" data-feld="k.summe" data-beleg-rechnen="${esc(fk)}" value="${esc(this._belegWert(fk, "k.summe", this._belegZahl(k.summe)))}" autocomplete="off"></label>
        ${feld("mwst", "MwSt. (€)", this._belegZahl(k.mwst), 'inputmode="decimal"')}
        ${feld("netto", "Netto (€)", this._belegZahl(k.netto), 'inputmode="decimal"')}
        ${feld("brutto", "Brutto (€)", this._belegZahl(k.brutto), 'inputmode="decimal"')}
      </div>`;
    const zeilen = this._belegZeilenVon(f).filter((z) => !z.weg).map((z, i) => {
      const b = z.basis || {};
      const p = `z.${z.zid}.`;
      const kat = this._belegWert(fk, `${p}kat`, this._belegKatName(b.kategorie || ""));
      const fuer = String(this._belegWert(fk, `${p}fuer`, b.fuer || ""));
      const getippt = this._form[fk] || {};
      // ab 1.109.0: je Zeile alles, was fehlt (Preis, Bezeichnung, Zuordnung) – weg, sobald du das Feld anfasst
      const fehltZ = (b.offen_arten || (b.offen ? [b.offen] : [])).filter((x) => !(x === "preis" ? (`${p}preis` in getippt || `${p}einzelpreis` in getippt) : x === "bezeichnung" ? (`${p}name` in getippt || `${p}kat` in getippt) : `${p}kat` in getippt));
      const offen = fehltZ.length > 0;
      const chips = fehltZ.map((x) => `<span class="chip sollte">${x === "preis" ? "Preis fehlt" : x === "bezeichnung" ? "Bezeichnung fehlt" : "Zuordnung fehlt"}</span>`).join("");
      const neuZ = !z.basis ? `<span class="chip">von dir eingefügt</span>` : "";
      const ein = (name, text, wert, klasse, extra = "") => `<label class="ent-feld ${klasse}"><span>${text}</span><input class="feld" data-key="${esc(fk)}" data-feld="${p}${name}" value="${esc(this._belegWert(fk, `${p}${name}`, wert))}" autocomplete="off" ${extra}></label>`;
      return `<div class="beleg-zeile${offen ? " beleg-fehlt" : ""}" data-beleg-zeile="${esc(z.zid)}">
          <div class="beleg-z-kopf"><b>Zeile ${i + 1}</b>${b.text && b.text !== b.name ? `<span class="klein">auf dem Beleg: „${esc(b.text)}“</span>` : ""}${chips}${neuZ}<button type="button" class="link beleg-z-davor" data-aktion="beleg-zeile-neu" data-key="${esc(fk)}" data-wert="${esc(z.zid)}" title="Eine leere Zeile über dieser einfügen – für eine Zeile des Belegs, die hier fehlt" ${busy ? "disabled" : ""}><ha-icon icon="mdi:table-row-plus-before"></ha-icon>Zeile darüber</button><button type="button" class="link beleg-z-weg" data-aktion="beleg-zeile-weg" data-key="${esc(fk)}" data-wert="${esc(z.zid)}" title="Diese Zeile aus dem Beleg nehmen" ${busy ? "disabled" : ""}><ha-icon icon="mdi:trash-can-outline"></ha-icon>Zeile löschen</button></div>
          <div class="beleg-z-felder">
            ${ein("name", "Bezeichnung", b.name || "", "beleg-z-name")}
            ${ein("menge", "Stück", this._belegZahl(b.menge ?? 1, 3), "beleg-z-zahl", `inputmode="decimal" data-beleg-rechnen="${esc(fk)}" data-beleg-teil="menge"`)}
            ${ein("einzelpreis", "Einzelpreis (€)", this._belegZahl(b.einzelpreis), "beleg-z-zahl", `inputmode="decimal" data-beleg-rechnen="${esc(fk)}" data-beleg-teil="einzelpreis"`)}
            ${ein("preis", "Gesamtpreis (€)", this._belegZahl(b.preis), "beleg-z-zahl", `inputmode="decimal" data-beleg-rechnen="${esc(fk)}" data-beleg-teil="preis"`)}
            <label class="ent-feld beleg-z-kat"><span>Gehört zu (tippen zum Suchen)</span><input class="feld" data-key="${esc(fk)}" data-feld="${p}kat" data-beleg-kat="${esc(fk)}" data-pebs-x="aus" value="${esc(kat)}" placeholder="– bitte wählen –" autocomplete="off" role="combobox" aria-expanded="false"><div class="beleg-kat-liste" hidden></div></label>
            <label class="ent-feld beleg-z-fuer"><span>Für</span><select data-pebs-az class="feld" data-key="${esc(fk)}" data-feld="${p}fuer">${(L.personen || []).map((x) => `<option value="${esc(x.wert)}" ${fuer === x.wert ? "selected" : ""}>${esc(x.name)}</option>`).join("")}</select></label>
          </div>
        </div>`;
    }).join("");
    const offenBox = (f.offen || []).length
      ? `<div class="hinweis-box beleg-offen"><ha-icon icon="mdi:alert-circle-outline"></ha-icon><div><b>Noch offen</b><ul>${f.offen.slice(0, 12).map((t) => `<li>${esc(t)}</li>`).join("")}</ul>${f.offen.length > 12 ? `<div class="klein">… und ${f.offen.length - 12} weitere</div>` : ""}</div></div>`
      : f.zu ? `<div class="hinweis-box beleg-fertig"><ha-icon icon="mdi:check-circle-outline"></ha-icon><div><b>Abgeschlossen</b> ${f.von === "claude" ? "– Claude konnte alles zuordnen." : f.von === "hand" ? "– von dir geprüft." : ""} Du kannst trotzdem alles ändern.</div></div>` : "";
    const liest = f.liest ? `<div class="hinweis"><ha-icon icon="mdi:timer-sand"></ha-icon>Claude liest diesen Beleg gerade neu – danach steht hier die neue Lesung.</div>` : "";
    const mehr = [
      f.neu_lesen ? `<button class="knopf klein flach" data-aktion="beleg-tun" data-key="${esc(fk)}" data-wert="neu_lesen" ${busy ? "disabled" : ""}><ha-icon icon="mdi:image-search-outline"></ha-icon>Claude neu lesen lassen</button>` : "",
      f.zurueck ? `<button class="knopf klein flach" data-aktion="beleg-tun" data-key="${esc(fk)}" data-wert="zuruecksetzen" ${busy ? "disabled" : ""}><ha-icon icon="mdi:restore"></ha-icon>Zurück auf Claudes Lesung</button>` : "",
      !f.aus ? `<button class="knopf klein flach" data-aktion="beleg-tun" data-key="${esc(fk)}" data-wert="nicht_zaehlen" ${busy ? "disabled" : ""}><ha-icon icon="mdi:eye-off-outline"></ha-icon>Kein Einkauf – nicht mitzählen</button>` : "",
    ].join("");
    const frage = this._belegFrage?.fk === fk ? `<div class="frage"><b>${esc(this._belegFrage.text)}</b><div class="knoepfe"><button class="knopf klein rot-voll" data-aktion="beleg-ja" data-key="${esc(fk)}">${esc(this._belegFrage.knopf)}</button><button class="knopf klein flach" data-aktion="beleg-nein">Abbrechen</button></div></div>` : "";
    const knoepfe = busy
      ? `<span class="klein beleg-speichert"><ha-icon icon="mdi:progress-clock"></ha-icon> wird gespeichert …</span>`
      : `<button class="knopf" data-aktion="beleg-speichern" data-key="${esc(fk)}" data-wert="abschliessen"><ha-icon icon="mdi:check-all"></ha-icon>Abschließen</button><button class="knopf flach" data-aktion="beleg-speichern" data-key="${esc(fk)}" data-wert="speichern"><ha-icon icon="mdi:content-save-outline"></ha-icon>Speichern</button>${this._form[fk] || (this._belegZeilen.get(fk) || []).some((z) => z.weg || !z.basis) ? `<button class="knopf flach" data-aktion="beleg-verwerfen" data-key="${esc(fk)}"><ha-icon icon="mdi:undo"></ha-icon>Eingaben verwerfen</button>` : ""}`;
    const bild = pfad
      ? `<div class="beleg-bild"><div class="klein">Der Beleg:</div><div class="ent-dok" data-ent-dok="${esc(pfad)}" data-ent-dok-key="${esc(schl)}"></div></div>`
      : `<div class="beleg-bild beleg-ohne"><div class="klein">Das Bild des Belegs ist hier nicht verfügbar${f.paperless_id ? " (liegt nur in Paperless – für Administratoren sichtbar)" : ""}.</div></div>`;
    return `<div class="beleg" data-anker="beleg:${esc(fk)}" data-beleg="${esc(fk)}">
      ${offenBox}${liest}
      <div class="beleg-spalten${pfad ? "" : " ohne-bild"}" style="--beleg-teil:${this._belegTeil}%">
        ${bild}
        ${pfad ? `<div class="beleg-griff" data-beleg-griff role="separator" aria-orientation="vertical" tabindex="0" aria-label="Aufteilung zwischen Beleg und Formular" title="Ziehen: dem Beleg oder dem Formular mehr Platz geben. Doppeltipp: zurück auf die Standard-Aufteilung."><span></span></div>` : ""}
        <div class="beleg-form">
          ${kopf}
          <div class="beleg-zeilen">${zeilen || `<div class="klein">Noch keine Zeile.</div>`}</div>
          <div class="knoepfe"><button class="knopf klein flach" data-aktion="beleg-zeile-neu" data-key="${esc(fk)}" ${busy ? "disabled" : ""}><ha-icon icon="mdi:plus"></ha-icon>Zeile unten hinzufügen</button></div>
          ${f.mehr_zeilen ? `<div class="klein orange">Dieser Beleg hat ${f.mehr_zeilen} weitere Zeilen, die das Formular nicht zeigt – er lässt sich nur in peBs Einkäufe ändern.</div>` : ""}
          <div class="beleg-summe" data-beleg-summe="${esc(fk)}">${this._belegSummeHtml(f)}</div>
          <label class="ent-feld beleg-rest"><span>Nicht für die Auswertung benötigte Textbereiche (Fußtexte usw.)</span><textarea class="feld" rows="5" data-key="${esc(fk)}" data-feld="rest">${esc(this._belegWert(fk, "rest", f.rest || ""))}</textarea></label>
          ${f.hinweis ? `<div class="klein">Claudes Notiz zum Beleg: „${esc(f.hinweis)}“</div>` : ""}
          ${frage}
          <div class="knoepfe beleg-knoepfe">${knoepfe}</div>
          ${mehr ? `<div class="knoepfe beleg-mehr">${mehr}</div>` : ""}
          ${this._hilfe("beleg", "Belegformular – so geht's", [
            "<b>Jede Zeile des Belegs hat ihre Zeile (neu in 1.109):</b> Das Formular zeigt die Zeilen in der Reihenfolge des Belegs – Zeile 1 ist die erste Artikelzeile, auch wenn Claude dort nichts oder nur einen Teil lesen konnte. Eingetragen ist nur, was in genau dieser Zeile zu lesen war; alles andere ist leer und orange markiert („Preis fehlt“, „Bezeichnung fehlt“, „Zuordnung fehlt“). Was gedruckt war, steht als „auf dem Beleg: …“ daneben. Fehlt doch einmal eine Zeile, setzt „Zeile darüber“ eine leere genau an die richtige Stelle; „Zeile unten hinzufügen“ hängt eine ans Ende. Ein fehlender Preis verhindert das Speichern nicht – der Beleg bleibt dann offen, bis er eingetragen ist.",
            "<b>Zugeklappt (neu in 1.109):</b> Unter „Zu entscheiden“ steht jeder Beleg zugeklappt da – sichtbar ist nur die Liste, was fehlt (z. B. „Zeile 1: Der Preis war nicht zu lesen“). „Beleg prüfen“ klappt das Formular auf, „Formular zuklappen“ oben und unten wieder zu. So wischst du beim Rollen nicht über die Eingabefelder.",
            "<b>Mehr Platz für den Beleg oder das Formular (neu in 1.108):</b> Stehen beide nebeneinander (Tablet quer, Rechner), ist dazwischen ein schmaler Griff. Zieh ihn nach rechts, bekommt der Beleg mehr Platz – etwa zum Vergrößern –, nach links das Formular. Die Aufteilung merkt sich jedes Gerät für sich; Doppeltipp auf den Griff stellt sie zurück. Die Lupen über dem Beleg vergrößern ihn zusätzlich.",
            "<b>Links bzw. oben der Beleg, daneben das Formular.</b> Alles, was Claude gelesen hat, steht schon drin – du änderst nur, was nicht stimmt oder fehlt. Orange markiert ist, was noch offen ist; oben steht es als Liste.",
            "<b>Nicht lesbare Zeile:</b> Kannst du die Bezeichnung auf dem Beleg lesen, trag sie ein. Ist sie auch dort nicht zu lesen, lass sie leer und wähl nur „Gehört zu“ – dann zählt die Zeile in dieser Kategorie mit.",
            "<b>Kopf:</b> Belegdatum, Uhrzeit, Absender (von wem der Beleg ist), Zahlungsvermerk (bezahlt, bar bezahlt, mit Karte bezahlt, noch nicht bezahlt …), Gesamtsumme, MwSt., Netto und Brutto. MwSt., Netto und Brutto dürfen leer bleiben, wenn sie nicht auf dem Beleg stehen.",
            "<b>Zeilen:</b> Bezeichnung, Stück, Einzelpreis und Gesamtpreis. Änderst du Stück oder Einzelpreis, rechnet das Formular den Gesamtpreis mit; änderst du den Gesamtpreis, den Einzelpreis. Bei loser Ware ist „Stück“ das Gewicht in kg bzw. die Liter. „Zeile darüber“ bzw. „Zeile unten hinzufügen“ für etwas, das fehlt, „Zeile löschen“ für etwas, das nicht auf dem Beleg steht. Unter den Zeilen steht, ob sie zusammen die Gesamtsumme ergeben.",
            "<b>Gehört zu:</b> wohin die Zeile in der Einkaufsauswertung zählt (kein Paperless-Tag). Ins Feld tippen sucht in der Liste – sie wird beim Schreiben kürzer; antippen wählt. Gibt es nichts Passendes, legt „… neu anlegen“ ganz unten in der Liste eine eigene Kategorie mit dem getippten Namen an. <b>Für:</b> für wen es war – Familie oder eine Person.",
            "<b>Nicht für die Auswertung benötigte Textbereiche:</b> alles Übrige vom Beleg (Kopf- und Fußtexte, Steuerblock, Hinweise). Es zählt nirgends mit und ist nur zum Nachlesen da.",
            "<b>Speichern</b> merkt alles. <b>Abschließen</b> speichert und sagt dazu: Ich habe den Beleg verglichen. Ist danach nichts mehr offen, verschwindet der Beleg aus „Zu entscheiden“ – sonst bleibt er stehen und nennt, was noch fehlt, bis er abgeschlossen ist. Konnte Claude alles zuordnen, schließt sich ein Beleg von selbst ab.",
            "<b>Jederzeit ändern:</b> Auch ein abgeschlossener Beleg lässt sich ändern – im Dokument unter „Beleg bearbeiten“ (oder in peBs Einkäufe im aufgeklappten Bon). Ist danach etwas offen, steht er wieder unter „Zu entscheiden“.",
            "<b>Was du speicherst, bleibt:</b> Claude überschreibt einen von Hand gespeicherten Beleg nicht mehr. „Claude neu lesen lassen“ schickt ihn mit den Bildern noch einmal an Claude (deine Eingaben werden dann ersetzt), „Zurück auf Claudes Lesung“ holt die Fassung von vor deinem ersten Speichern zurück. „Kein Einkauf – nicht mitzählen“ nimmt den Beleg aus allen Auswertungen.",
            "<b>Paperless:</b> Erst nach dem Abschließen bekommt das Dokument dort seine Tags – aus den Zuordnungen der Zeilen (z. B. Lotto → „Lotto“, Tanken → „Auto“ und „Tanken Benzin“) – und verlässt den Posteingang. Fehlende Tags legt der Assistent an. Die geplante Aufgabe „Paperless – Tags vergeben“ lässt Belege in Ruhe.",
          ])}
        </div>
      </div>
    </div>`;
  }

  /* Was gerade im Formular steht (auch ungespeichert): Summe der Zeilen gegen die Gesamtsumme. */
  _belegSummeHtml(f) {
    const fk = this._belegSchl(f);
    let s = 0;
    let unklar = false;
    for (const z of this._belegZeilenVon(f)) {
      if (z.weg) continue;
      const b = z.basis || {};
      const p = `z.${z.zid}.`;
      let x = zahlLesen(this._belegWert(fk, `${p}preis`, this._belegZahl(b.preis)));
      if (x === null) {
        const m = zahlLesen(this._belegWert(fk, `${p}menge`, this._belegZahl(b.menge ?? 1, 3)));
        const e = zahlLesen(this._belegWert(fk, `${p}einzelpreis`, this._belegZahl(b.einzelpreis)));
        x = e === null ? null : (m === null ? 1 : m) * e;
      }
      if (x === null) continue;
      if (Number.isNaN(x)) { unklar = true; continue; }
      s += x;
    }
    const summe = zahlLesen(this._belegWert(fk, "k.summe", this._belegZahl((f.kopf || {}).summe)));
    if (unklar) return `<span class="orange"><ha-icon icon="mdi:alert-outline"></ha-icon> In einer Zeile steht keine Zahl.</span>`;
    if (summe === null || Number.isNaN(summe)) return `Die Zeilen ergeben <b>${esc(euro(s))}</b> – die Gesamtsumme fehlt.`;
    const diff = Math.round((summe - s) * 100) / 100;
    if (Math.abs(diff) <= 0.05) return `<span class="gruen"><ha-icon icon="mdi:check"></ha-icon> Die Zeilen ergeben ${esc(euro(s))} – das ist die Gesamtsumme.</span>`;
    return `<span class="orange"><ha-icon icon="mdi:alert-outline"></ha-icon> Die Zeilen ergeben ${esc(euro(s))}, die Gesamtsumme ist ${esc(euro(summe))} – <b>${esc(euro(Math.abs(diff)))} ${diff > 0 ? "fehlen" : "zu viel"}</b>.</span>`;
  }

  /* Formular zu einem Schlüssel wiederfinden: Eintrag unter „Zu entscheiden“ oder im Dokument geholt. */
  _belegFinden(fk) {
    for (const x of this._entsOffen()) if (x.e.beleg && this._belegSchl(x.e.beleg) === fk) return x.e.beleg;
    for (const v of this._belegDok.values()) if (v.form && this._belegSchl(v.form) === fk) return v.form;
    return null;
  }

  /* ab 1.108.0 – je Gerät Gemerktes (Breite der Karte, Teiler im Belegformular) */
  _merkLesen(name) { try { return window.localStorage.getItem(name) || ""; } catch (_err) { return ""; } }

  _merkSetzen(name, wert) { try { window.localStorage.setItem(name, String(wert)); } catch (_err) { /* gilt dann nur, bis die Seite neu lädt */ } }

  _belegTeilSauber(wert) {
    const x = parseFloat(wert);
    return Number.isFinite(x) ? Math.round(Math.min(BELEG_TEIL_MAX, Math.max(BELEG_TEIL_MIN, x)) * 10) / 10 : BELEG_TEIL_STANDARD;
  }

  /* PDFs sind auf die Breite ihres Platzes gezeichnet – nach geänderter Breite (Teiler, volle Breite) neu zeichnen. Bilder
     folgen von selbst (Breite in Prozent). */
  _pdfsNeuZeichnen(wurzel) {
    for (const c of this._entDoks?.values() || []) {
      if (!c?.pdf || !c.el?.parentNode || (wurzel && !wurzel.contains(c.el))) continue;
      this._pdfZeichnen(c, c.el.parentNode);
    }
  }

  /* Teiler zwischen Beleg und Formular: ziehen (Finger, Stift, Maus) ändert nur die CSS-Variable – kein Neuzeichnen, die
     Eingaben und die Schreibmarke bleiben. Beim Loslassen je Gerät merken. Doppeltipp = Standard, Pfeiltasten = 2 %. */
  _belegGriffVerdrahten(griff) {
    const spalten = griff.closest(".beleg-spalten");
    if (!spalten) return;
    const setzen = (x) => { this._belegTeil = this._belegTeilSauber(x); spalten.style.setProperty("--beleg-teil", `${this._belegTeil}%`); };
    const fertig = () => {
      this._merkSetzen(BELEG_TEIL_SPEICHER, this._belegTeil);
      // die anderen offenen Belegformulare gleich mitziehen
      this.shadowRoot.querySelectorAll(".beleg-spalten").forEach((el) => el.style.setProperty("--beleg-teil", `${this._belegTeil}%`));
      this._pdfsNeuZeichnen(this.shadowRoot);
    };
    let zieht = false;
    let startX = 0;
    let bewegt = false;
    griff.addEventListener("pointerdown", (ev) => {
      if (ev.button > 0) return;
      ev.preventDefault();
      zieht = true;
      startX = ev.clientX;
      bewegt = false;
      try { griff.setPointerCapture(ev.pointerId); } catch (_err) { /* geht auch ohne */ }
      griff.classList.add("zieht");
    });
    griff.addEventListener("pointermove", (ev) => {
      if (!zieht || (!bewegt && Math.abs(ev.clientX - startX) < 4)) return;
      bewegt = true;
      const r = spalten.getBoundingClientRect();
      if (r.width > 0) setzen(((ev.clientX - r.left) / r.width) * 100);
    });
    const ende = (ev) => {
      if (!zieht) return;
      zieht = false;
      try { griff.releasePointerCapture(ev.pointerId); } catch (_err) { /* egal */ }
      griff.classList.remove("zieht");
      if (bewegt) { fertig(); return; }
      // Doppeltipp (zweimal kurz hintereinander, ohne zu ziehen): zurück auf die Standard-Aufteilung
      const jetzt = Date.now();
      if (ev.type === "pointerup" && jetzt - (this._belegGriffTipp || 0) < 400) { this._belegGriffTipp = 0; setzen(BELEG_TEIL_STANDARD); fertig(); } else this._belegGriffTipp = jetzt;
    };
    griff.addEventListener("pointerup", ende);
    griff.addEventListener("pointercancel", ende);
    griff.addEventListener("keydown", (ev) => {
      if (ev.key !== "ArrowLeft" && ev.key !== "ArrowRight") return;
      ev.preventDefault();
      setzen(this._belegTeil + (ev.key === "ArrowLeft" ? -2 : 2));
      fertig();
    });
  }

  /* Nach jedem Zeichnen: Suchen in „Gehört zu“ und Mitrechnen von Stück, Einzelpreis, Gesamtpreis – ohne Neuzeichnen,
     damit die Schreibmarke bleibt. */
  _belegVerdrahten(r) {
    r.querySelectorAll("[data-beleg-griff]").forEach((el) => this._belegGriffVerdrahten(el)); // ab 1.108.0
    r.querySelectorAll("input[data-beleg-kat]").forEach((el) => {
      const zeigen = (alle) => this._belegKatZeigen(el, alle);
      el.addEventListener("focus", () => { el.select(); zeigen(true); });
      el.addEventListener("input", () => zeigen(false));
      el.addEventListener("keydown", (ev) => {
        if (ev.key === "Escape") { this._belegKatZu(el); return; }
        if (ev.key !== "Enter") return;
        ev.preventDefault();
        const erster = el.parentElement?.querySelector(".beleg-kat-liste button");
        if (erster) erster.click();
      });
      el.addEventListener("blur", () => setTimeout(() => this._belegKatZu(el), 250));
    });
    r.querySelectorAll("input[data-beleg-rechnen]").forEach((el) => el.addEventListener("input", () => {
      const fk = el.dataset.belegRechnen;
      const zeile = el.closest("[data-beleg-zeile]");
      const teil = el.dataset.belegTeil;
      if (zeile && teil) {
        const f = (name) => zeile.querySelector(`input[data-beleg-teil="${name}"]`);
        const setzen = (ziel, x, stellen) => {
          if (!ziel || !Number.isFinite(x)) return;
          ziel.value = this._belegZahl(x, stellen);
          (this._form[fk] ||= {})[ziel.dataset.feld] = ziel.value;
        };
        const m = zahlLesen(f("menge")?.value);
        const e = zahlLesen(f("einzelpreis")?.value);
        const p = zahlLesen(f("preis")?.value);
        const menge = m === null || Number.isNaN(m) || m <= 0 ? 1 : m;
        if (teil === "preis") { if (p !== null && !Number.isNaN(p)) setzen(f("einzelpreis"), p / menge, 2); }
        else if (e !== null && !Number.isNaN(e)) setzen(f("preis"), Math.round(menge * e * 100) / 100, 2);
        else if (teil === "menge" && p !== null && !Number.isNaN(p)) setzen(f("einzelpreis"), p / menge, 2);
      }
      const form = this._belegFinden(fk);
      const ziel = [...this.shadowRoot.querySelectorAll("[data-beleg-summe]")].filter((x) => x.dataset.belegSumme === fk);
      if (form) for (const z of ziel) z.innerHTML = this._belegSummeHtml(form);
    }));
  }

  _belegKatZu(el) {
    const liste = el.parentElement?.querySelector(".beleg-kat-liste");
    if (liste) { liste.hidden = true; liste.innerHTML = ""; }
    el.setAttribute("aria-expanded", "false");
  }

  /* Liste unter „Gehört zu“: beim Tippen nur, was passt (Name oder Beispiele); ganz unten „… neu anlegen“. */
  _belegKatZeigen(el, alle) {
    const liste = el.parentElement?.querySelector(".beleg-kat-liste");
    if (!liste) return;
    const fk = el.dataset.belegKat;
    const t = norm(el.value).trim();
    const kats = this._belegListen?.kategorien || [];
    const genau = kats.find((k) => norm(k.name) === t);
    let treffer = alle || !t ? kats : kats.filter((k) => norm(k.name).includes(t) || norm(k.beispiele || "").includes(t));
    if (!alle && t) treffer = [...treffer].sort((a, b) => (norm(b.name).startsWith(t) - norm(a.name).startsWith(t)) || (norm(b.name).includes(t) - norm(a.name).includes(t)));
    const neu = el.value.trim().length >= 2 && !genau ? `<button type="button" class="beleg-kat-neu" data-kat-neu="1"><ha-icon icon="mdi:plus-circle-outline"></ha-icon>„${esc(el.value.trim())}“ neu anlegen</button>` : "";
    liste.innerHTML = treffer.map((k) => `<button type="button" data-kat="${esc(k.wert)}" class="${genau && genau.wert === k.wert ? "an" : ""}"><b>${esc(k.name)}</b>${k.beispiele ? `<small>${esc(k.beispiele)}</small>` : k.eigen ? "<small>von dir angelegt</small>" : ""}</button>`).join("")
      + (treffer.length ? "" : `<div class="klein">Nichts gefunden.</div>`) + neu;
    liste.hidden = false;
    el.setAttribute("aria-expanded", "true");
    const an = liste.querySelector("button.an");
    if (an && alle) liste.scrollTop = Math.max(0, an.offsetTop - 40); // springt zur gewählten
    liste.querySelectorAll("button").forEach((b) => {
      b.addEventListener("mousedown", (ev) => ev.preventDefault()); // das Feld behält die Schreibmarke
      b.addEventListener("click", async (ev) => {
        ev.preventDefault();
        ev.stopPropagation();
        let name = "";
        if (b.dataset.katNeu) name = await this._belegKatNeu(el.value.trim());
        else name = kats.find((k) => k.wert === b.dataset.kat)?.name || "";
        if (!name) return;
        el.value = name;
        (this._form[fk] ||= {})[el.dataset.feld] = name;
        this._belegKatZu(el);
        el.closest(".beleg-zeile")?.classList.remove("beleg-fehlt");
      });
    });
  }

  async _belegKatNeu(name) {
    let r;
    try {
      r = (await this._hass.callWS({ type: "call_service", domain: "pebs_einkaeufe", service: "beleg", service_data: { aktion: "kategorie_neu", name }, return_response: true }))?.response;
    } catch (err) { r = { ok: false, fehler: err?.message || String(err) }; }
    if (!r?.ok) { this._meldung(r?.fehler || "Die Kategorie wurde nicht angelegt.", true); return ""; }
    if (r.listen) this._belegListen = r.listen;
    return r.name || name;
  }

  /* Eingaben einsammeln: {werte} für den Dienst oder {fehler}. */
  _belegWerte(f) {
    const fk = this._belegSchl(f);
    const k = f.kopf || {};
    const w = (feld, standard) => String(this._belegWert(fk, feld, standard) ?? "").trim();
    const kopf = {
      datum: w("k.datum", k.datum || ""), uhrzeit: w("k.uhrzeit", k.uhrzeit || ""), absender: w("k.absender", k.absender || ""),
      vermerk: w("k.vermerk", k.vermerk || "bezahlt"), summe: w("k.summe", this._belegZahl(k.summe)),
      mwst: w("k.mwst", this._belegZahl(k.mwst)), netto: w("k.netto", this._belegZahl(k.netto)), brutto: w("k.brutto", this._belegZahl(k.brutto)),
    };
    const kats = this._belegListen?.kategorien || [];
    const zeilen = [];
    let nr = 0;
    for (const z of this._belegZeilenVon(f)) {
      if (z.weg) continue;
      nr += 1;
      const b = z.basis || {};
      const p = `z.${z.zid}.`;
      const katText = w(`${p}kat`, this._belegKatName(b.kategorie || ""));
      const kat = katText ? kats.find((x) => norm(x.name) === norm(katText)) : null;
      if (katText && !kat) return { fehler: `Zeile ${nr}: „${katText}“ gibt es bei „Gehört zu“ nicht – bitte aus der Liste wählen oder dort neu anlegen.` };
      zeilen.push({
        key: b.key || "", name: w(`${p}name`, b.name || ""), menge: w(`${p}menge`, this._belegZahl(b.menge ?? 1, 3)),
        einzelpreis: w(`${p}einzelpreis`, this._belegZahl(b.einzelpreis)), preis: w(`${p}preis`, this._belegZahl(b.preis)),
        kategorie: kat ? kat.wert : "", fuer: w(`${p}fuer`, b.fuer || ""),
      });
    }
    return { werte: { kopf, zeilen, rest: String(this._belegWert(fk, "rest", f.rest || "") ?? "") } };
  }

  _belegLeeren(fk) {
    delete this._form[fk];
    this._belegZeilen.delete(fk);
    if (this._belegFrage?.fk === fk) this._belegFrage = null;
  }

  /* Antwort des Dienstes übernehmen: Formular im Dokument erneuern, Liste „Zu entscheiden“ neu holen. */
  _belegAntwort(fk, r) {
    for (const [dk, v] of this._belegDok) if (v.form && this._belegSchl(v.form) === fk && r?.beleg) this._belegDok.set(dk, { ...v, form: r.beleg });
    if (r?.listen) this._belegListen = r.listen;
    this._entsLaden(true);
  }

  async _belegDienst(fk, daten) {
    const f = this._belegFinden(fk);
    if (!f) { this._meldung("Den Beleg gibt es nicht mehr.", true); this._entsLaden(true); return null; }
    this._belegBusy = fk;
    this._render();
    let r;
    try {
      r = (await this._hass.callWS({ type: "call_service", domain: "pebs_einkaeufe", service: "beleg", service_data: { id: f.id, ...daten }, return_response: true }))?.response;
    } catch (err) { r = { ok: false, fehler: err?.message || String(err) }; }
    this._belegBusy = null;
    return r || { ok: false, fehler: "Keine Antwort von peBs Einkäufe." };
  }

  async _belegSpeichern(fk, aktion) {
    const f = this._belegFinden(fk);
    if (!f) { this._meldung("Den Beleg gibt es nicht mehr.", true); return; }
    const e = this._belegWerte(f);
    if (e.fehler) { this._meldung(e.fehler, true); return; }
    const r = await this._belegDienst(fk, { aktion, werte: e.werte });
    if (!r) return;
    if (r.ok) {
      this._belegLeeren(fk);
      this._meldung(r.text || "Gespeichert.", false);
      this._belegAntwort(fk, r);
    } else this._meldung(r.fehler || "Nicht gespeichert.", true);
    this._render();
  }

  async _belegTun(fk, aktion) {
    const r = await this._belegDienst(fk, { aktion });
    if (!r) return;
    if (r.ok) {
      this._belegLeeren(fk);
      this._meldung(r.text || "Erledigt.");
      this._belegAntwort(fk, r);
    } else this._meldung(r.fehler || "Das ging nicht.", true);
    this._render();
  }

  /* „Beleg bearbeiten“ im Dokument: Formular von peBs Einkäufe holen (auch für abgeschlossene Belege). */
  async _belegHolen(dok) {
    const d = this._dokumente().find((x) => x.id === dok);
    if (!d) return;
    this._belegDok.set(dok, { laedt: true });
    this._render();
    let r;
    try {
      r = (await this._hass.callWS({ type: "call_service", domain: "pebs_einkaeufe", service: "beleg", service_data: { aktion: "holen", dokument: d.id, ...(d.paperless_id ? { paperless_id: d.paperless_id } : {}) }, return_response: true }))?.response;
    } catch (err) { r = { ok: false, fehler: err?.message || String(err) }; }
    if (!this._belegDok.has(dok)) return; // inzwischen zugeklappt
    if (r?.ok && r.beleg) {
      if (r.listen) this._belegListen = r.listen;
      this._belegDok.set(dok, { form: r.beleg });
    } else this._belegDok.set(dok, { fehler: r?.fehler || "peBs Einkäufe hat zu diesem Dokument keinen Beleg." });
    this._renderSchonend();
  }

  /* Im Dokument: Knopf „Beleg bearbeiten“ und – aufgeklappt – das Formular (ohne zweites Bild, wenn „Ansehen“ offen ist). */
  _belegDokHtml(d) {
    if (!d.auswertung?.einkauf || !this._hass?.services?.pebs_einkaeufe?.beleg) return "";
    const v = this._belegDok.get(d.id);
    const knopf = `<button class="knopf klein ${v ? "flach" : ""}" data-aktion="beleg-dok" data-dok="${esc(d.id)}"><ha-icon icon="${v ? "mdi:chevron-up" : "mdi:receipt-text-edit-outline"}"></ha-icon>${v ? "Belegformular zuklappen" : "Beleg bearbeiten"}</button>`;
    let innen = "";
    if (v?.laedt) innen = `<div class="hinweis"><ha-icon icon="mdi:timer-sand"></ha-icon>Lade das Belegformular …</div>`;
    else if (v?.fehler) innen = `<div class="hinweis-box fehler"><ha-icon icon="mdi:alert-outline"></ha-icon><div>${esc(v.fehler)}</div></div>`;
    else if (v?.form) innen = this._belegHtml(v.form, `/api/${DOMAIN}/datei/${encodeURIComponent(d.id)}`, `belegdok:${d.id}`);
    return `<div class="beleg-dok" data-anker="belegdok:${esc(d.id)}"><div class="knoepfe">${knopf}</div>${innen}${v?.form ? `<div class="knoepfe">${this._fussKnopf({ aktion: "beleg-dok", key: d.id, text: "Belegformular zuklappen" })}</div>` : ""}</div>`;
  }

  _entFormHtml(key, e) {
    const w = this._form[key] || {};
    const felder = (e.felder || []).map((f) => {
      const wert = f.key in w ? w[f.key] : f.wert;
      if (f.typ === "ja_nein") return `<label class="schalter ent-ja-nein"><input type="checkbox" data-feld="${esc(f.key)}" data-key="${esc(key)}" ${wert ? "checked" : ""}><span>${esc(f.name)}</span></label>`;
      if (f.typ === "auswahl") return `<label class="ent-feld"><span>${esc(f.name)}${f.pflicht ? " *" : ""}</span><select class="feld" data-feld="${esc(f.key)}" data-key="${esc(key)}">${(f.optionen || []).map((o) => `<option value="${esc(o.wert)}" ${String(o.wert) === String(wert ?? "") ? "selected" : ""}>${esc(o.name)}</option>`).join("")}</select>${f.hinweis ? `<small>${esc(f.hinweis)}</small>` : ""}</label>`;
      const typ = f.typ === "datum" ? "date" : "text";
      const stellen = Number(f.schritt) > 0 && Number(f.schritt) < 1 ? Math.min(3, (String(f.schritt).split(".")[1] || "00").length) : 0;
      const anzeige = f.typ === "zahl" && typeof wert === "number" ? wert.toFixed(stellen).replace(".", ",") : (wert ?? "");
      return `<label class="ent-feld"><span>${esc(f.name)}${f.einheit ? ` (${esc(f.einheit)})` : ""}${f.pflicht ? " *" : ""}</span><input class="feld" type="${typ}"${f.typ === "zahl" ? ' inputmode="decimal"' : ""} data-feld="${esc(f.key)}" data-key="${esc(key)}" value="${esc(anzeige)}" autocomplete="off">${f.hinweis ? `<small>${esc(f.hinweis)}</small>` : ""}</label>`;
    }).join("");
    const fr = this._entsFrage?.key === key ? `<div class="frage"><b>${esc(this._entsFrage.text)}</b><div class="knoepfe"><button class="knopf klein" data-aktion="ent-trotzdem" data-key="${esc(key)}">Trotzdem speichern</button><button class="knopf klein flach" data-aktion="ent-korrigieren">Korrigieren</button></div></div>` : "";
    return `<div class="ent-form">${felder}${fr}<div class="knoepfe"><button class="knopf klein" data-aktion="ent-speichern" data-key="${esc(key)}"><ha-icon icon="mdi:content-save-outline"></ha-icon>Speichern</button><button class="knopf klein flach" data-aktion="ent-form" data-key="${esc(key)}" data-ent="${esc(this._formAktion || "")}">Abbrechen</button></div></div>`;
  }

  /* Werte des offenen Formulars prüfen: {werte} oder {fehler}. */
  _entWerte(key) {
    const f0 = this._entFinden(key);
    if (!f0) return { fehler: "Den Eintrag gibt es nicht mehr." };
    const w = this._form[key] || {};
    const aus = {};
    const fehlt = [];
    for (const f of f0.e.felder || []) {
      const roh = f.key in w ? w[f.key] : f.wert;
      if (f.typ === "ja_nein") { aus[f.key] = !!roh; continue; }
      if (f.typ === "zahl") {
        const x = typeof roh === "number" ? roh : zahlLesen(roh, Number(f.schritt) === 1);
        if (x === null) { if (f.pflicht) fehlt.push(f.name); continue; }
        if (Number.isNaN(x)) return { fehler: `${f.name}: bitte eine Zahl eintragen.` };
        if ((f.min !== undefined && f.min !== null && x < f.min) || (f.max !== undefined && f.max !== null && x > f.max)) return { fehler: `${f.name}: ${String(x).replace(".", ",")} ist nicht möglich.` };
        aus[f.key] = x;
        continue;
      }
      const t = String(roh ?? "").trim();
      if (!t) { if (f.pflicht) fehlt.push(f.name); continue; }
      aus[f.key] = t;
    }
    if (fehlt.length) return { fehler: `Bitte ${fehlt.join(" und ")} eintragen.` };
    return { werte: aus };
  }

  /* Entscheidung an die Integration schicken (assistent_entscheiden). */
  // Ergebnis: true = gespeichert, null = Rückfrage („Stimmt das?“), Text = nicht gespeichert (mit Grund)
  async _entTun(key, aktion, extra = {}) {
    const f = this._entFinden(key);
    if (!f) { this._meldung("Den Eintrag gibt es nicht mehr.", true); this._entsLaden(true); return "Den Eintrag gibt es nicht mehr."; }
    this._entsBusy = key;
    this._bestaetigen = null;
    this._render();
    let r;
    try {
      r = (await this._hass.callWS({ type: "call_service", domain: f.a.domain, service: "assistent_entscheiden", service_data: { gruppe: f.g.key, id: f.e.id, aktion, ...extra }, return_response: true }))?.response;
    } catch (err) {
      r = { ok: false, fehler: err?.message || String(err) };
    }
    this._entsBusy = null;
    let ergebnis;
    if (r?.ok) {
      this._entsFrage = null;
      if (this._formAuf === key) { this._formAuf = null; this._formAktion = null; }
      delete this._form[key];
      this._meldung(r.text || "Erledigt.");
      ergebnis = true;
    } else if (r?.frage) {
      this._entsFrage = { key, aktion, text: r.fehler || "Stimmt das?", werte: extra.werte || {} };
      this._render();
      ergebnis = null;
    } else {
      this._meldung(r?.fehler || "Nicht gespeichert.", true);
      ergebnis = r?.fehler || "Nicht gespeichert.";
    }
    await this._entsLaden(true);
    if (f.a.domain === "pebs_kostenaufstellung") { this._kostenZeit = 0; this._kostenLaden(); }
    return ergebnis;
  }

  async _entAnsehen(key) {
    const f = this._entFinden(key);
    const pfad = f?.e.datei || f?.e.bild;
    if (!pfad) return;
    try {
      const r = await this._hass.callWS({ type: "auth/sign_path", path: pfad, expires: 300 });
      window.open(r.path, "_blank", "noopener");
    } catch (err) {
      this._meldung(`Öffnen nicht möglich: ${err?.message || err}`, true);
    }
  }

  /* Vorschaubilder der Einträge (angemeldete Adressen der Integration) für <img> signieren. */
  async _entBilderSignieren() {
    const jetzt = Date.now();
    const pfade = [...new Set(this._entsOffen().map((x) => x.e.bild).filter((b) => b && b.startsWith("/api/") && !(this._signiert.get(`e:${b}`)?.bis > jetzt)))].slice(0, 30);
    if (!pfade.length) return;
    await Promise.all(pfade.map(async (b) => {
      try {
        const r = await this._hass.callWS({ type: "auth/sign_path", path: b, expires: 3600 });
        this._signiert.set(`e:${b}`, { pfad: r.path, bis: jetzt + 3500 * 1000 });
      } catch (_err) { this._signiert.set(`e:${b}`, { pfad: "", bis: jetzt + 600 * 1000 }); }
    }));
    this._renderSchonend();
  }

  // ------------------------------------------------------------------ Stil

  _css() {
    const dunkel = this._dunkel;
    return `
      :host { display: block; --ink: var(--primary-text-color, ${dunkel ? "#efefef" : "#191919"}); --ink2: var(--secondary-text-color, ${dunkel ? "#9c9c9c" : "#666666"});
        --rand: ${dunkel ? "rgba(255,255,255,.12)" : "rgba(11,11,11,.10)"}; --akzent: var(--primary-color, #257de0); --wash: ${dunkel ? "rgba(255,255,255,.05)" : "rgba(11,11,11,.03)"};
        --rot: ${dunkel ? "#eb6263" : "#c62828"}; --orange: ${dunkel ? "#f2a66f" : "#b35400"}; --gruen: ${dunkel ? "#53c556" : "#1b7f1f"}; --gelb: ${dunkel ? "#e8c34a" : "#8a6d00"};
        --auf-gruen: ${dunkel ? "#0b1f0c" : "#ffffff"}; --auf-rot: ${dunkel ? "#2b0808" : "#ffffff"};
        --balken: color-mix(in srgb, var(--akzent) ${dunkel ? 17 : 10}%, transparent); --balken-hover: color-mix(in srgb, var(--akzent) ${dunkel ? 24 : 16}%, transparent);
        --balken-stark: color-mix(in srgb, var(--akzent) ${dunkel ? 30 : 20}%, transparent); --balken-grau: color-mix(in srgb, var(--ink) ${dunkel ? 10 : 6}%, transparent);
        --balken-rot: color-mix(in srgb, var(--rot) ${dunkel ? 22 : 11}%, transparent); --balken-gruen: color-mix(in srgb, var(--gruen) ${dunkel ? 20 : 11}%, transparent); }
      ha-card { display: block; padding: 12px 16px 8px; color: var(--ink); margin: 0 auto; box-sizing: border-box; }
      ha-card.schmal { max-width: 1100px; } /* ab 1.108.0: sonst volle Breite des Geräts (Knopf oben rechts, je Gerät gemerkt) */
      .kopf { display: flex; justify-content: space-between; align-items: flex-start; gap: 8px; }
      .titel { font-size: 20px; font-weight: 600; display: flex; align-items: center; gap: 8px; } .titel ha-icon { color: var(--akzent); }
      .unter { color: var(--ink2); font-size: 12px; margin: 2px 0 8px; }
      .rot { color: var(--rot); } .gruen { color: var(--gruen); }
      .knoepfe { display: flex; gap: 6px; flex-wrap: wrap; align-items: center; margin: 8px 0; }
      .knopf { display: inline-flex; align-items: center; gap: 5px; border: 1px solid var(--akzent); background: var(--akzent); color: var(--text-primary-color, #fff); border-radius: 18px; padding: 6px 14px; font: inherit; font-size: 13px; cursor: pointer; white-space: nowrap; text-decoration: none; }
      .knopf.flach { background: transparent; color: var(--akzent); border-color: var(--rand); }
      .knopf.klein { font-size: 12px; padding: 4px 10px; } .knopf ha-icon { --mdc-icon-size: 18px; } .knopf.klein ha-icon { --mdc-icon-size: 16px; }
      .knopf.gross { padding: 10px 16px; font-size: 14px; flex: 1; justify-content: center; }
      .knopf.rot { color: var(--rot); } .knopf.rot-voll { background: var(--rot); border-color: var(--rot); }
      .knopf[disabled] { opacity: .6; cursor: default; }
      .knopf.m-gmail-nicht[disabled] { opacity: 1; white-space: normal; text-align: left; color: var(--ink2); border-style: dashed; }
      .m-nicht-da .m-ordner { font-size: inherit; margin-left: 2px; text-decoration: underline; text-underline-offset: 2px; } .m-nicht-da .m-ordner ha-icon { --mdc-icon-size: 13px; }
      .rund { border: 0; background: transparent; color: var(--ink2); cursor: pointer; padding: 6px; border-radius: 50%; } .rund:hover { background: var(--wash); }
      .mini { border: 0; background: transparent; color: var(--ink2); cursor: pointer; padding: 2px; } .mini ha-icon { --mdc-icon-size: 18px; }
      .link { border: 0; background: none; color: var(--akzent); cursor: pointer; padding: 0; font: inherit; font-size: 12px; display: inline-flex; align-items: center; gap: 2px; text-align: left; }
      .link ha-icon { --mdc-icon-size: 14px; }
      a { color: var(--akzent); text-decoration: none; }
      .hochladen { border: 1.5px dashed var(--rand); border-radius: 14px; padding: 10px; margin: 4px 0 10px; }
      .hochladen.ueber { border-color: var(--akzent); background: var(--wash); } .hochladen.aktiv { border-style: solid; }
      .h-zeile { display: flex; gap: 8px; flex-wrap: wrap; }
      .stapel { display: flex; flex-direction: column; gap: 4px; margin: 8px 0; }
      .seite { display: flex; align-items: center; gap: 8px; border: 1px solid var(--rand); border-radius: 10px; padding: 4px 6px; }
      .seite img { width: 40px; height: 52px; object-fit: cover; border-radius: 4px; } .seite > ha-icon { --mdc-icon-size: 32px; color: var(--ink2); width: 40px; text-align: center; }
      .s-name { flex: 1; min-width: 0; font-size: 13px; overflow-wrap: anywhere; } .s-name small { display: block; color: var(--ink2); font-size: 11px; }
      .h-optionen { display: flex; flex-direction: column; gap: 6px; }
      .feld { width: 100%; box-sizing: border-box; border: 1px solid var(--rand); border-radius: 10px; padding: 8px 10px; background: transparent; color: var(--ink); font: inherit; font-size: 13px; margin: 4px 0; }
      .schalter { display: flex; align-items: center; gap: 8px; font-size: 13px; margin: 6px 0; cursor: pointer; }
      .fortschritt { font-size: 12px; margin-top: 6px; display: flex; flex-direction: column; gap: 2px; }
      .tabs { display: flex; gap: 4px; overflow-x: auto; padding: 2px 0 8px; border-bottom: 1px solid var(--rand); scrollbar-width: thin; }
      .tab { display: inline-flex; align-items: center; gap: 4px; border: 0; background: transparent; color: var(--ink2); padding: 6px 10px; border-radius: 16px; cursor: pointer; white-space: nowrap; font: inherit; font-size: 13px; }
      .tab.an { background: color-mix(in srgb, var(--akzent) 14%, transparent); color: var(--akzent); font-weight: 600; } .tab ha-icon { --mdc-icon-size: 18px; }
      .zahl { background: var(--akzent); color: var(--text-primary-color, #fff); border-radius: 10px; font-size: 11px; padding: 0 6px; font-weight: 600; }
      .inhalt { padding-top: 6px; }
      /* Ab 1.58: jede Überschrift ein Balken – h3 die Bereiche (kräftig, Streifen links), h4 die Gruppen darin (hell) */
      h3 { font-size: 15px; margin: 16px 0 8px; display: flex; align-items: center; gap: 8px; padding: 8px 12px; border-radius: 10px; background: var(--balken-stark); border-left: 4px solid var(--akzent); line-height: 1.3; }
      h3 ha-icon { --mdc-icon-size: 20px; color: var(--akzent); flex: none; }
      h4 { font-size: 13px; margin: 14px 0 6px; display: flex; align-items: center; gap: 6px; padding: 6px 10px; border-radius: 8px; background: var(--balken); line-height: 1.35; }
      h4 ha-icon { --mdc-icon-size: 16px; color: var(--akzent); flex: none; }
      h4.ueberfaellig { background: var(--balken-rot); color: var(--rot); }
      .aufklapp.bereich { width: 100%; box-sizing: border-box; margin: 14px 0 6px; padding: 6px 10px; border-radius: 8px; background: var(--balken); color: var(--ink); font-size: 13px; font-weight: 700; gap: 6px; text-align: left; line-height: 1.35; }
      .aufklapp.bereich ha-icon { --mdc-icon-size: 16px; color: var(--akzent); flex: none; }
      .aufklapp.bereich .bereich-text { min-width: 0; overflow-wrap: anywhere; }
      .aufklapp.bereich .bereich-pfeil { --mdc-icon-size: 20px; color: var(--ink2); }
      h3 .zahl, h4 .zahl { flex: none; }
      .aufklapp.bereich .bereich-pfeil { margin-left: auto; }
      .aufklapp.bereich.grau { background: var(--balken-grau); color: var(--ink2); } .aufklapp.bereich.grau ha-icon { color: var(--ink2); }
      @media (hover: hover) { h4.ent-kopf:hover, .aufklapp.bereich:hover { background: var(--balken-hover); } .aufklapp.bereich.grau:hover { background: color-mix(in srgb, var(--ink) ${dunkel ? 15 : 10}%, transparent); } }
      .meldung { background: color-mix(in srgb, var(--akzent) 12%, transparent); padding: 6px 10px; border-radius: 8px; margin: 6px 0; font-size: 13px; }
      .meldung.fehler { background: color-mix(in srgb, var(--rot) 14%, transparent); }
      /* Ab 1.59.0: Meldungen nach einem Tipp (mit „Rückgängig“) bleiben beim Rollen unter der Kopfleiste stehen –
         auch wer weiter unten in „Zu tun“ den Zustand einer Aufgabe ändert, sieht sie. Daher nicht durchsichtig. */
      .meldung.fluechtig { position: sticky; top: calc(var(--header-height, 56px) + var(--safe-area-inset-top, 0px) + 6px); z-index: 5;
        background: color-mix(in srgb, var(--akzent) 14%, var(--card-background-color, var(--ha-card-background, #fff))); box-shadow: 0 2px 8px rgba(0, 0, 0, .18); }
      .meldung.fluechtig.fehler { background: color-mix(in srgb, var(--rot) 16%, var(--card-background-color, var(--ha-card-background, #fff))); }
      .leer { padding: 24px 8px; text-align: center; color: var(--ink2); } .leer ha-icon { --mdc-icon-size: 36px; } .leer.klein { padding: 10px; font-size: 13px; }
      .klein:not(.knopf), small { font-size: 12px; color: var(--ink2); } .klein-wert { font-size: 15px !important; }
      .hinweis { display: flex; gap: 6px; align-items: flex-start; font-size: 12px; color: var(--ink2); background: var(--wash); border-radius: 8px; padding: 6px 10px; margin: 6px 0; } .hinweis ha-icon { --mdc-icon-size: 16px; flex: none; }
      .hinweis-box { display: flex; gap: 10px; border: 1px solid var(--rand); border-left: 4px solid var(--ink2); border-radius: 10px; padding: 8px 10px; margin: 8px 0; font-size: 13px; }
      .hinweis-box > ha-icon { flex: none; --mdc-icon-size: 20px; color: var(--ink2); }
      .hinweis-box.muss, .hinweis-box.fehler { border-left-color: var(--rot); } .hinweis-box.muss > ha-icon, .hinweis-box.fehler > ha-icon { color: var(--rot); }
      .hinweis-box.sollte, .hinweis-box.warnung { border-left-color: var(--orange); } .hinweis-box.sollte > ha-icon, .hinweis-box.warnung > ha-icon { color: var(--orange); }
      .hinweis-box.gut { border-left-color: var(--gruen); } .hinweis-box.gut > ha-icon { color: var(--gruen); } .hinweis-box .vorbei { color: var(--ink2); }
      [data-anker], .ent-gruppe { scroll-margin-top: calc(var(--header-height, 56px) + var(--safe-area-inset-top, 0px) + 10px); }
      .aufgabe { display: flex; gap: 8px; align-items: flex-start; padding: 7px 0; border-bottom: 1px solid var(--rand); }
      .aufgabe.erledigt .a-text > div:first-child { text-decoration: line-through; color: var(--ink2); }
      .haken { border: 0; background: none; cursor: pointer; padding: 0; color: var(--ink2); } .haken ha-icon { --mdc-icon-size: 24px; } .haken.an { color: var(--gruen); } .haken.an.ohne-tun { color: var(--ink2); }
      .a-text { flex: 1; min-width: 0; font-size: 14px; }
      .chips { display: flex; flex-wrap: wrap; gap: 4px; margin-top: 3px; align-items: center; }
      .chip { display: inline-flex; align-items: center; gap: 3px; font-size: 11px; border-radius: 10px; padding: 1px 8px; border: 1px solid var(--rand); color: var(--ink2); white-space: nowrap; } .chip ha-icon { --mdc-icon-size: 13px; }
      .chip.muss { color: var(--rot); border-color: color-mix(in srgb, var(--rot) 50%, transparent); font-weight: 600; }
      .chip.sollte { color: var(--orange); border-color: color-mix(in srgb, var(--orange) 50%, transparent); }
      .chip.gut { color: var(--gruen); border-color: color-mix(in srgb, var(--gruen) 50%, transparent); }
      .chip.fehler { color: var(--rot); border-color: color-mix(in srgb, var(--rot) 50%, transparent); }
      .chip.frist.ueber { background: var(--rot); color: #fff; border-color: var(--rot); } .chip.frist.bald { color: var(--orange); border-color: var(--orange); font-weight: 600; }
      .status { display: inline-flex; align-items: center; gap: 3px; font-size: 11px; border-radius: 10px; padding: 1px 8px 1px 5px; border: 1px solid var(--rand); } .status ha-icon { --mdc-icon-size: 13px; }
      .status.info { color: var(--akzent); } .status.warten { color: var(--gelb); } .status.gut { color: var(--gruen); } .status.fehler { color: var(--rot); border-color: var(--rot); }
      .aufklapp { border: 0; background: none; color: var(--ink2); font: inherit; font-size: 12px; cursor: pointer; display: flex; align-items: center; gap: 4px; padding: 10px 0 4px; }
      .suchzeile { display: flex; align-items: center; gap: 6px; border: 1px solid var(--rand); border-radius: 20px; padding: 2px 6px 2px 10px; margin: 4px 0; }
      .suchzeile ha-icon { --mdc-icon-size: 18px; color: var(--ink2); } .suchzeile input { border: 0; flex: 1; background: transparent; padding: 7px 2px; outline: none; color: var(--ink); font: inherit; font-size: 13px; }
      .x { border: 0; background: none; cursor: pointer; color: var(--ink2); padding: 2px; } .x[hidden] { display: none; }
      .ms-teil { display: flex; align-items: center; gap: 6px; font-weight: 600; margin: 12px 0 4px; } .ms-teil ha-icon { --mdc-icon-size: 18px; color: var(--akzent); }
      .ms-ziel { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; margin: 4px 0; } .ms-ziel select { flex: 1; min-width: 200px; }
      .ms-vorschlag { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; margin: 2px 0 4px; }
      .pchips { display: flex; gap: 6px; flex-wrap: wrap; margin: 6px 0; }
      .pchip { border: 1px solid var(--rand); background: transparent; color: var(--ink); border-radius: 16px; padding: 4px 12px; font: inherit; font-size: 12px; cursor: pointer; }
      .pchip.an { border-color: var(--akzent); background: color-mix(in srgb, var(--akzent) 12%, transparent); font-weight: 600; }
      .liste { display: flex; flex-direction: column; gap: 6px; }
      .dok { border: 1px solid var(--rand); border-radius: 12px; overflow: hidden; }
      /* Geöffnetes Element: kräftiger Rahmen in der Akzentfarbe mit leichtem Schein – als Schatten gezeichnet, damit
         beim Öffnen nichts verrutscht */
      .dok.auf, .ent.auf, .auf-block { border-color: var(--akzent); box-shadow: 0 0 0 3px var(--akzent), 0 0 0 7px color-mix(in srgb, var(--akzent) 18%, transparent); }
      .liste > .dok.auf { margin: 4px 0; } .ent.auf { margin: 10px 0; }
      .dok.auf > .d-kopf, .dok.auf > .m-zeile { background: color-mix(in srgb, var(--akzent) 8%, transparent); }
      .d-kopf { display: flex; gap: 10px; align-items: center; width: 100%; border: 0; background: none; color: var(--ink); text-align: left; padding: 8px 10px; cursor: pointer; font: inherit; }
      .d-kopf:hover { background: var(--wash); }
      .d-bild { width: 42px; height: 56px; flex: none; border-radius: 6px; overflow: hidden; background: var(--wash); display: flex; align-items: center; justify-content: center; }
      .d-bild img { width: 100%; height: 100%; object-fit: cover; } .d-bild ha-icon { color: var(--ink2); }
      .d-text { flex: 1; min-width: 0; } .d-titel { font-weight: 600; font-size: 14px; overflow-wrap: anywhere; } .d-unter { font-size: 12px; color: var(--ink2); overflow-wrap: anywhere; }
      .pfeil { color: var(--ink2); flex: none; }
      .detail { padding: 2px 12px 10px; border-top: 1px solid var(--rand); }
      .zusammenfassung { font-size: 14px; line-height: 1.45; margin: 8px 0; }
      details.anw { margin: 6px 0; } details.anw > summary { cursor: pointer; font-size: 13px; color: var(--akzent); padding: 4px 0; }
      .anw-text { white-space: pre-wrap; overflow-wrap: anywhere; font-family: inherit; font-size: 12px; line-height: 1.45; background: var(--wash); border: 1px solid var(--rand); border-radius: 10px; padding: 8px 10px; max-height: 340px; overflow: auto; margin: 6px 0; user-select: text; }
      .vergleich { container-type: inline-size; display: flex; flex-direction: column; gap: 10px; border: 1px solid var(--rand); border-radius: 12px; padding: 10px 12px; margin: 10px 0 6px; background: var(--wash); }
      .vg-posten + .vg-posten { border-top: 1px solid var(--rand); padding-top: 10px; }
      .vg-name { font-size: 12px; font-weight: 600; color: var(--ink2); margin-bottom: 4px; }
      .vg-zeile { display: flex; flex-wrap: wrap; align-items: center; gap: 6px 12px; }
      .vg-wert { display: flex; flex-direction: column; min-width: 7.5em; }
      .vg-wert small { font-size: 11px; color: var(--ink2); }
      .vg-wert b { font-size: 20px; font-weight: 600; font-variant-numeric: tabular-nums; white-space: nowrap; }
      .vg-wert.alt b { color: var(--ink2); font-weight: 500; }
      .vg-je { font-size: 12px; font-weight: 400; color: var(--ink2); margin-left: 1px; }
      .vg-pfeil { --mdc-icon-size: 20px; color: var(--ink2); }
      .vg-diff { margin-left: 6px; display: flex; align-items: center; gap: 8px; border-radius: 10px; padding: 6px 12px; border: 1px solid var(--rand); }
      .vg-diff > ha-icon { --mdc-icon-size: 22px; flex: none; }
      .vg-diff > div { display: flex; flex-direction: column; }
      .vg-diff b { font-size: 18px; white-space: nowrap; font-variant-numeric: tabular-nums; }
      .vg-diff small { font-size: 12px; }
      .vg-diff .vg-je { color: inherit; opacity: .85; }
      .vg-diff.rot { background: color-mix(in srgb, var(--rot) 14%, transparent); border-color: color-mix(in srgb, var(--rot) 55%, transparent); color: var(--rot); }
      .vg-diff.gruen { background: color-mix(in srgb, var(--gruen) 14%, transparent); border-color: color-mix(in srgb, var(--gruen) 55%, transparent); color: var(--gruen); }
      .vg-diff.grau, .vg-diff.offen { color: var(--ink2); } .vg-diff.offen { border-style: dashed; }
      .vg-diff.grau b, .vg-diff.offen b { font-size: 14px; }
      .vg-quelle { font-size: 12px; color: var(--ink2); margin-top: 4px; }
      @container (max-width: 460px) { .vg-diff { margin-left: 0; flex-basis: 100%; box-sizing: border-box; } .vg-wert b { font-size: 18px; } }
      .chip.vg { font-weight: 600; }
      .chip.vg.rot { background: var(--rot); color: var(--auf-rot); border-color: var(--rot); }
      .chip.vg.gruen { background: var(--gruen); color: var(--auf-gruen); border-color: var(--gruen); }
      table.eck { border-collapse: collapse; font-size: 13px; margin: 6px 0; width: 100%; } table.eck td { padding: 3px 6px; border-bottom: 1px solid var(--rand); vertical-align: top; } table.eck td:first-child { color: var(--ink2); width: 40%; }
      .pfad { font-size: 12px; font-family: var(--code-font-family, monospace); overflow-wrap: anywhere; background: var(--wash); border-radius: 6px; padding: 4px 8px; }
      .ablauf { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 2px; margin: 4px 0 8px; font-size: 12px; }
      .schritt { display: inline-flex; align-items: center; gap: 3px; padding: 2px 8px 2px 4px; border-radius: 12px; border: 1px solid var(--rand); color: var(--ink2); white-space: nowrap; } .schritt ha-icon { --mdc-icon-size: 15px; }
      .schritt.fertig { color: var(--gruen); border-color: color-mix(in srgb, var(--gruen) 45%, transparent); }
      .schritt.jetzt { color: var(--akzent); border-color: var(--akzent); font-weight: 600; background: color-mix(in srgb, var(--akzent) 10%, transparent); }
      .schritt.muss { color: var(--rot); border-color: var(--rot); font-weight: 600; } .schritt.sollte { color: var(--orange); border-color: var(--orange); font-weight: 600; }
      .schritt.fehler { color: var(--rot); border-color: var(--rot); } .schritt.aus { border-style: dashed; }
      .ablauf-pfeil { --mdc-icon-size: 14px; color: var(--ink2); opacity: .6; }
      .ablage-felder { display: flex; flex-direction: column; gap: 2px; margin: 4px 0 2px; }
      .ab-feld { display: flex; flex-direction: column; font-size: 12px; color: var(--ink2); } .ab-feld .feld { margin: 2px 0 0; color: var(--ink); }
      .beleg-suche { margin: 4px 0 6px; padding: 6px 8px; border: 1px dashed var(--rand); border-radius: 8px; display: flex; flex-direction: column; gap: 6px; }
      .beleg-treffer { font-size: 12px; } .beleg-treffer ha-icon { --mdc-icon-size: 15px; } .beleg-auszug { color: var(--ink2); font-style: italic; overflow-wrap: anywhere; }
      .zu-tun-uebersicht { margin: 0 0 8px; }
      .g-zahl { display: inline-flex; align-items: center; justify-content: center; box-sizing: border-box; min-width: 20px; height: 20px; padding: 0 6px; border-radius: 10px; font-size: 12px; font-weight: 600; line-height: 1; letter-spacing: 0; flex: none; background: var(--accent-color, #ff9800); color: var(--text-accent-color, #fff); }
      .g-zahl.grau { background: color-mix(in srgb, var(--secondary-text-color, #727272) 20%, transparent); color: var(--primary-text-color, #212121); }
      .g-summe { display: flex; flex-wrap: wrap; align-items: center; gap: 6px 8px; margin: 10px 0; font-size: 14px; } .g-gesamt { display: inline-flex; align-items: center; gap: 6px; font-weight: 600; } .g-plus { color: var(--secondary-text-color); }
      .g-chip { display: inline-flex; align-items: center; gap: 6px; font: inherit; font-size: 13px; cursor: pointer; color: var(--primary-text-color); background: color-mix(in srgb, var(--f, var(--primary-color)) 13%, var(--card-background-color, #fff)); border: 1px solid color-mix(in srgb, var(--f, var(--primary-color)) 40%, transparent); border-radius: 18px; padding: 5px 10px; }
      .g-chip ha-icon { --mdc-icon-size: 18px; color: var(--f, var(--primary-color)); }
      .g-bereich { background: color-mix(in srgb, var(--f, var(--primary-color)) 13%, var(--card-background-color, #fff)); border: 1px solid color-mix(in srgb, var(--f, var(--primary-color)) 40%, transparent); border-left: 6px solid var(--f, var(--primary-color)); border-radius: 12px; padding: 10px 12px; margin: 18px 0; }
      .g-bereich > h3, .g-bereich > h4 { display: flex; align-items: center; gap: 8px; font-size: 16px; margin: 0 0 8px; } .g-bereich > h3 ha-icon, .g-bereich > h4 ha-icon { --mdc-icon-size: 21px; color: var(--f, var(--primary-color)); flex: none; }
      .ab-zeile { display: grid; grid-template-columns: 58px minmax(0, 1fr); align-items: center; gap: 6px; margin: 2px 0; }
      .ab-zeile .ab-label { font-size: 12px; color: var(--ink2); font-weight: 600; }
      .ab-zeile.ab-feld .feld { margin: 0; padding: 5px 8px; border-radius: 8px; }
      .ab-einzug { margin-left: 64px; } .ab-einzug:empty { display: none; }
      @media (max-width: 420px) { .ab-zeile { grid-template-columns: 1fr; gap: 1px; } .ab-einzug { margin-left: 0; } }
      .ordner-info { display: flex; flex-direction: column; gap: 4px; margin: 2px 0 3px; } .ordner-info:empty { display: none; }
      .ordner-treffer { display: flex; flex-wrap: wrap; gap: 4px; }
      .chip.kosten-chip { cursor: pointer; background: transparent; font: inherit; font-size: 11px; color: var(--akzent); border-color: color-mix(in srgb, var(--akzent) 45%, transparent); }
      .person-box { border: 1px solid var(--rand); border-radius: 12px; padding: 8px 10px; margin: 8px 0; }
      .person-kopf { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; font-size: 13px; } .person-kopf ha-icon { --mdc-icon-size: 18px; color: var(--ink2); }
      .vt-liste { list-style: none; margin: 6px 0 2px; padding: 0; }
      .vt-ziel { display: flex; gap: 8px; align-items: flex-start; padding: 6px 0; border-top: 1px solid var(--rand); font-size: 13px; } .vt-ziel:first-child { border-top: 0; }
      .vt-ziel > ha-icon { flex: none; --mdc-icon-size: 18px; color: var(--ink2); } .vt-ziel.gut > ha-icon { color: var(--gruen); } .vt-ziel.sollte > ha-icon { color: var(--orange); } .vt-ziel.fehler > ha-icon { color: var(--rot); }
      .vt-frage { border-left: 4px solid var(--orange); background: color-mix(in srgb, var(--orange) 8%, transparent); border-radius: 8px; padding: 6px 10px; margin: 6px 0; font-size: 13px; } .vt-frage .vt-ort { align-items: center; margin-top: 4px; } .vt-ja { display: inline-flex; gap: 6px; flex: none; }
      .vt-korr { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; margin: 2px 0 6px; } .vt-wahl { max-width: min(100%, 260px); min-height: 32px; border: 1px solid var(--rand); border-radius: 10px; background: transparent; color: inherit; font: inherit; font-size: 13px; padding: 0 6px; } .vt-wahl option { color: initial; } .vt-ort.weg > span { color: var(--ink2); text-decoration: line-through; } .vt-ort.weg > span .klein { text-decoration: none; display: inline-block; } .vt-ziel.aus > ha-icon { color: var(--ink2); }
      .vt-hand { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; margin: 6px 0 2px; }
      .vt-text { flex: 1; min-width: 0; } .vt-ort { display: flex; gap: 10px; justify-content: space-between; align-items: baseline; overflow-wrap: anywhere; } .vt-ort > span { min-width: 0; } .vt-ort .link { flex: none; }
      .ablesen-box .feld { box-sizing: border-box; } .ablesen-box textarea.feld { width: 100%; }
      .ablesen-titel { margin: 8px 0 4px; } .ablesen-zeile { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; } .ablesen-zeile input[inputmode] { flex: 1 1 160px; min-width: 0; }
      .person-box .pchips { margin: 6px 0 2px; } .person-kosten { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; margin-top: 4px; }
      .chip.kosten-chip.offen { color: var(--orange); border-color: color-mix(in srgb, var(--orange) 50%, transparent); }
      .chip.ordner-chip { cursor: pointer; background: transparent; font: inherit; font-size: 12px; padding: 2px 9px; color: var(--akzent); border-color: color-mix(in srgb, var(--akzent) 45%, transparent); white-space: normal; text-align: left; }
      .klein.orange { color: var(--orange); } .klein.gruen { color: var(--gruen); }
      .link.name-vorschlag { margin: 2px 0 4px; overflow-wrap: anywhere; }
      .frage.abschluss { border-color: var(--orange); }
      .meldung-knopf { font-size: 13px; font-weight: 600; margin-left: 6px; text-decoration: underline; text-underline-offset: 2px; vertical-align: baseline; }
      .sammel { display: flex; gap: 8px; align-items: flex-start; border: 1px solid color-mix(in srgb, var(--akzent) 40%, var(--rand)); background: color-mix(in srgb, var(--akzent) 6%, transparent); border-radius: 12px; padding: 8px 10px; margin: 4px 0 8px; font-size: 13px; }
      .sammel > ha-icon { --mdc-icon-size: 20px; color: var(--akzent); flex: none; } .sammel .knoepfe { margin: 6px 0 0; }
      .sammel.offen { display: block; } .sammel-kopf { display: flex; align-items: center; gap: 6px; margin-bottom: 4px; } .sammel-kopf ha-icon { color: var(--akzent); --mdc-icon-size: 20px; }
      .sammel-liste { display: flex; flex-direction: column; margin: 6px 0; max-height: 340px; overflow-y: auto; border-top: 1px solid var(--rand); }
      .sammel-zeile { display: flex; gap: 8px; align-items: flex-start; padding: 5px 2px; border-bottom: 1px solid var(--rand); cursor: pointer; }
      .sammel-zeile span { display: flex; flex-direction: column; min-width: 0; overflow-wrap: anywhere; } .sammel-zeile small { color: var(--ink2); font-size: 12px; } .sammel-zeile input { margin-top: 3px; flex: none; }
      .meta { font-size: 11px; color: var(--ink2); margin-top: 10px; overflow-wrap: anywhere; }
      .frage { border: 1px solid var(--rot); border-radius: 10px; padding: 8px 10px; margin: 6px 0; font-size: 13px; }
      .wahlen { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 6px; }
      .wahl { border: 1px solid var(--rand); border-radius: 12px; background: transparent; color: var(--ink); text-align: left; padding: 8px 10px; cursor: pointer; font: inherit; display: flex; flex-direction: column; gap: 2px; }
      .wahl.an { border-color: var(--akzent); background: color-mix(in srgb, var(--akzent) 12%, transparent); } .wahl small { font-size: 11px; }
      .kacheln { display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: 8px; }
      .kachel { border: 1px solid var(--rand); border-radius: 12px; padding: 8px 10px; min-width: 0; }
      .k-titel { font-size: 12px; color: var(--ink2); } .k-wert { font-size: 20px; font-weight: 600; margin: 2px 0; } .k-unter { font-size: 11px; color: var(--ink2); overflow-wrap: anywhere; }
      details.token { border: 1px solid var(--rand); border-radius: 10px; padding: 6px 10px; margin: 8px 0; } details.token summary { cursor: pointer; font-size: 13px; }
      .gd-liste { display: flex; flex-direction: column; gap: 4px; margin: 6px 0; } .gd-zeile { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; } .gd-zeile .gd-name { min-width: 90px; font-size: 13px; } .gd-zeile .feld { width: auto; min-width: 150px; margin: 0; padding: 5px 8px; border-radius: 8px; } .gd-zeile .gd-alter { color: var(--ink2); }
      .pw-zeile { display: flex; gap: 6px; align-items: center; } .pw-zeile .feld { flex: 1; } ul.pw-liste { list-style: none; padding-left: 0; } ul.pw-liste li { margin: 4px 0; } .pw-neu { margin: 6px 0; }
      ol.klein, ul.klein-liste { padding-left: 18px; margin: 6px 0; font-size: 12px; } ul.klein-liste { color: var(--ink); }
      .fuss { color: var(--ink2); font-size: 11px; padding-top: 12px; text-align: center; }
      .aufgabe.auf { border-bottom-color: transparent; } .pfeil-a { align-self: center; }
      .auf-block { border: 1px solid var(--akzent); border-radius: 14px; margin: 10px -9px; padding: 0 8px 2px; }
      .auf-block > .aufgabe { border-bottom: 0; }
      .einbettung { margin: 0 0 8px 32px; } .auf-block .einbettung .dok.auf { border-color: var(--rand); box-shadow: none; }
      .a-notiz { display: flex; gap: 4px; align-items: flex-start; font-size: 12px; color: var(--ink2); margin-top: 2px; } .a-notiz ha-icon { --mdc-icon-size: 14px; flex: none; margin-top: 1px; }
      .st-wahl { border: 1px solid var(--rand); border-radius: 10px; background: transparent; color: var(--ink2); font: inherit; font-size: 11px; padding: 0 4px; height: 20px; cursor: pointer; }
      .st-wahl option { color: initial; }
      .st-wahl.st-zu_pruefen { color: var(--gelb); border-color: color-mix(in srgb, var(--gelb) 60%, transparent); font-weight: 600; }
      .st-wahl.st-zu_klaeren { color: var(--orange); border-color: color-mix(in srgb, var(--orange) 60%, transparent); font-weight: 600; }
      .st-wahl.st-wartet { color: var(--akzent); border-color: color-mix(in srgb, var(--akzent) 60%, transparent); font-weight: 600; }
      .st-wahl.st-erledigt { color: var(--gruen); }
      .st-wahl.st-hat_sich_erledigt, .st-wahl.st-abgelehnt, .st-wahl.st-ignoriert { color: var(--ink2); font-style: italic; }
      /* ab 1.61.0: „später“ – zurückgestellt bis zu einem Tag */
      .st-wahl.st-spaeter { color: var(--akzent); border-color: color-mix(in srgb, var(--akzent) 60%, transparent); font-weight: 600; }
      .chip.spaeter { color: var(--akzent); border-color: color-mix(in srgb, var(--akzent) 50%, transparent); }
      .spaeter-form { display: grid; gap: 6px; margin: 0 0 8px 32px; padding: 8px 10px; border: 1px solid color-mix(in srgb, var(--akzent) 45%, transparent); border-radius: 10px; }
      .spaeter-form > .klein ha-icon, .sf-frist ha-icon { --mdc-icon-size: 16px; margin-right: 4px; vertical-align: -3px; }
      .spaeter-form .knoepfe { flex-wrap: wrap; } .spaeter-form .knopf small { color: inherit; opacity: .85; font-weight: 400; margin-left: 2px; }
      .sf-zeile { display: flex; gap: 6px; align-items: center; flex-wrap: wrap; } .sf-zeile .feld { width: auto; min-width: 150px; }
      .sf-frist { color: var(--orange); }
      .chip.neu-antwort { background: var(--gruen); color: var(--auf-gruen); border-color: var(--gruen); font-weight: 600; }
      .sortierung { display: flex; align-items: center; flex-wrap: wrap; gap: 4px 10px; margin: 10px 0 0; } .sortierung .pchips { margin: 0; }
      .chip.neu-eingang { background: var(--akzent); color: var(--text-primary-color, #fff); border-color: var(--akzent); font-weight: 600; }
      .aufgabe.ist-neu .a-text > div:first-child { font-weight: 600; }
      .chip.warten { color: var(--gelb); border-color: color-mix(in srgb, var(--gelb) 55%, transparent); }
      .rf-symbol { flex: none; display: flex; color: var(--ink2); } .rf-symbol ha-icon { --mdc-icon-size: 24px; }
      .rf-symbol.gut { color: var(--gruen); } .rf-symbol.fehler { color: var(--rot); } .rf-symbol.warten { color: var(--gelb); }
      .aufgabe.rf.fertig .a-text > div:first-child { color: var(--ink2); } .rf-antwort span { overflow-wrap: anywhere; }
      button.chip { font-family: inherit; line-height: inherit; margin: 0; cursor: pointer; }
      .link.gruen { color: var(--gruen); } .kopf-link { font-weight: 600; text-decoration: underline; text-underline-offset: 2px; }
      .hinweis.antwort { color: var(--gruen); background: color-mix(in srgb, var(--gruen) 10%, transparent); } .hinweis.antwort .link { color: var(--gruen); font-weight: 600; text-decoration: underline; text-underline-offset: 2px; }
      .pchip.gruen:not(.an) { color: var(--gruen); border-color: color-mix(in srgb, var(--gruen) 60%, transparent); } .pchip ha-icon { --mdc-icon-size: 14px; vertical-align: -2px; margin-right: 3px; }
      .neue-antworten h4 { margin-top: 8px; color: var(--gruen); background: var(--balken-gruen); } .neue-antworten h4 ha-icon { color: var(--gruen); }
      .frage-eintrag { border: 1px solid var(--rand); border-radius: 12px; padding: 8px 10px; margin: 8px 0; } .fe-kopf { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; } .fe-kopf ha-icon { --mdc-icon-size: 18px; color: var(--akzent); flex: none; }
      .auftrag { border: 1px solid var(--rand); border-radius: 10px; padding: 6px 10px; margin: 6px 0; font-size: 13px; } .auftrag.neu { border-color: var(--gruen); }
      .auftrag .q, .a-antwort, .vorschlag { display: flex; gap: 8px; align-items: flex-start; }
      .auftrag ha-icon { --mdc-icon-size: 18px; color: var(--ink2); flex: none; margin-top: 1px; } .auftrag .knopf ha-icon { color: inherit; margin: 0; }
      .a-antwort { margin-top: 6px; padding-top: 6px; border-top: 1px dashed var(--rand); } .a-antwort > ha-icon { color: var(--akzent); }
      .antwort-text { line-height: 1.45; }
      .vorschlag { margin-top: 6px; background: var(--wash); border-radius: 8px; padding: 6px 8px; } .vorschlag > ha-icon { color: var(--orange); } .vorschlag .knopf { margin-top: 4px; }
      .termin { display: flex; gap: 8px; align-items: flex-start; margin-top: 6px; background: var(--wash); border-radius: 8px; padding: 6px 8px; } .termin > ha-icon { color: var(--gruen); } .termin.fehler > ha-icon { color: var(--rot); } .termin .knopf { margin-top: 4px; }
      .termin-kalender { display: flex; flex-direction: column; gap: 2px; margin: 4px 0 6px; }
      .auftrag .knoepfe { margin: 4px 0 0; }
      textarea.feld { resize: vertical; min-height: 44px; }
      .frage-zeile { display: flex; gap: 6px; align-items: center; flex-wrap: wrap; } .frage-zeile select { flex: 1; min-width: 180px; }
      details.pebs-hilfe { border: 1px dashed var(--divider-color, var(--rand)); border-radius: 10px; padding: 6px 10px; margin: 6px 0 8px; }
      details.pebs-hilfe > summary { cursor: pointer; list-style: none; display: flex; gap: 6px; align-items: center; color: var(--akzent); font-size: 13px; font-weight: 500; }
      details.pebs-hilfe > summary::-webkit-details-marker { display: none; }
      details.pebs-hilfe > summary ha-icon { --mdc-icon-size: 18px; flex: none; }
      details.pebs-hilfe .pebs-hilfe-pfeil { margin-left: auto; transition: transform .2s; }
      details.pebs-hilfe[open] .pebs-hilfe-pfeil { transform: rotate(180deg); }
      .pebs-hilfe-text { font-size: 13px; line-height: 1.45; padding-top: 6px; color: var(--ink); }
      .pebs-hilfe-text ul { margin: 0; padding-left: 18px; display: flex; flex-direction: column; gap: 5px; }
      .pebs-hilfe-text p { margin: 6px 0 0; } .pebs-hilfe-text b { font-weight: 600; }
      .kontext { border: 2px solid var(--akzent); border-radius: 14px; padding: 10px 12px; margin: 4px 0 10px; background: color-mix(in srgb, var(--akzent) 7%, transparent); }
      .kontext.fertig { border-color: var(--gruen); background: color-mix(in srgb, var(--gruen) 8%, transparent); }
      .k-titel { display: flex; align-items: center; gap: 8px; font-size: 15px; flex-wrap: wrap; } .k-titel ha-icon { color: var(--akzent); }
      .k-titel small { color: var(--ink2); font-size: 12px; font-weight: 400; }
      .k-text { font-size: 13px; line-height: 1.45; margin-top: 4px; } .k-text ha-icon { --mdc-icon-size: 16px; vertical-align: -3px; }
      .kontext .knoepfe { margin-bottom: 0; }
      .hochladen.mit-ziel { border-style: solid; border-color: var(--akzent); box-shadow: 0 0 0 3px color-mix(in srgb, var(--akzent) 16%, transparent); }
      .h-ziel { display: flex; align-items: center; gap: 6px; font-size: 13px; font-weight: 600; margin: 0 2px 8px; } .h-ziel ha-icon { --mdc-icon-size: 18px; color: var(--akzent); } .h-ziel span { flex: 1; }
      .ent-gruppe { margin-bottom: 10px; } .ent-gruppe h4 .von { color: var(--ink2); font-weight: 400; font-size: 11px; }
      .ent-gruppe.zu { margin-bottom: 4px; }
      /* Ab 1.58.1: links Titel, Zahl und Integration (umbrechend), rechts „zuklappen“/„aufklappen“ mit Pfeil */
      h4.ent-kopf { cursor: pointer; user-select: none; }
      h4.ent-kopf .ek-text { flex: 1; min-width: 0; display: flex; flex-wrap: wrap; align-items: center; gap: 2px 6px; } h4.ent-kopf .ek-titel { overflow-wrap: anywhere; }
      h4.ent-kopf .ek-schalter { flex: none; display: inline-flex; align-items: center; gap: 2px; font-size: 12px; font-weight: 600; color: var(--akzent); white-space: nowrap; }
      h4.ent-kopf .ek-schalter .ent-kopf-pfeil { --mdc-icon-size: 18px; color: var(--akzent); }
      /* Ab 1.58.2: „… zuklappen“ am Ende eines offenen Bereichs – rechtsbündig, heller Balken wie der Kopf */
      .aufklapp.fuss-knopf { width: 100%; box-sizing: border-box; justify-content: flex-end; gap: 2px; margin: 8px 0 14px; padding: 6px 10px; border-radius: 8px; background: var(--balken); color: var(--akzent); font-size: 12px; font-weight: 600; text-align: right; line-height: 1.35; }
      .aufklapp.fuss-knopf span { min-width: 0; overflow-wrap: anywhere; } .aufklapp.fuss-knopf ha-icon { --mdc-icon-size: 18px; color: var(--akzent); flex: none; }
      .aufklapp.fuss-knopf.grau { background: var(--balken-grau); color: var(--ink2); } .aufklapp.fuss-knopf.grau ha-icon { color: var(--ink2); }
      @media (hover: hover) { .aufklapp.fuss-knopf:hover { background: var(--balken-hover); } .aufklapp.fuss-knopf.grau:hover { background: var(--balken); } }
      .ent-details-immer { font-size: 12px; margin: 2px 0 4px; }
      .ent-dok { margin: 8px 0 4px; min-height: 60px; }
      .ent-dok-inhalt { border: 1px solid var(--rand); border-radius: 10px; padding: 6px; background: var(--card-background-color, #fff); }
      .ent-dok-leiste { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; margin: 0 0 6px; } .ent-dok-leiste ha-icon { --mdc-icon-size: 16px; }
      .ent-dok-seiten { overflow: auto; max-height: 75vh; -webkit-overflow-scrolling: touch; }
      .ent-dok-seite { display: block; margin: 0 0 6px; box-shadow: 0 0 0 1px var(--rand); background: #fff; }
      .ent-dok-bild { display: block; max-width: none; height: auto; }
      .ent-dok-laedt { padding: 10px 4px; }
      .ent-dok-ton { display: block; width: 100%; max-width: 520px; margin: 2px 0 4px; }
      .z-zweck { white-space: pre-wrap; word-break: break-word; margin: 2px 0; }
      .z-angaben { display: flex; flex-wrap: wrap; gap: 2px 12px; margin: 2px 0; } .z-angaben i { font-style: normal; color: var(--ink2); }
      .ent-d-zeile .ent-dok { margin: 6px 0 2px; }
      .detail > .ent-dok { margin: 8px 0; }
      .ent-details-block { margin: 2px 0 0 54px; } .ent-details-knopf { margin-top: 2px; }
      @media (max-width: 520px) { .ent-details-block { margin-left: 0; } }
      .ent-details { margin: 6px 0 0; border-top: 1px dashed var(--rand); }
      .ent-d-zeile { padding: 6px 0; border-bottom: 1px solid color-mix(in srgb, var(--rand) 60%, transparent); font-size: 12px; }
      .ent-d-zeile:last-child { border-bottom: 0; }
      .ent-d-kopf { display: flex; gap: 8px; align-items: baseline; } .ent-d-kopf b { white-space: nowrap; font-weight: 600; }
      .ent-d-titel { flex: 1; min-width: 0; overflow-wrap: anywhere; } .ent-d-betrag { white-space: nowrap; font-weight: 600; }
      .ent-d-text { color: var(--ink2); overflow-wrap: anywhere; margin-top: 2px; line-height: 1.35; }
      .ent-d-angaben { display: flex; flex-wrap: wrap; gap: 2px 12px; color: var(--ink2); margin-top: 2px; } .ent-d-angaben i { font-style: normal; color: var(--ink); }
      .ent-d-knoepfe { margin: 4px 0 0; } .ent-d-knoepfe .knopf.klein { padding: 4px 8px; } .ent-d-knoepfe ha-icon { --mdc-icon-size: 14px; }
      .ent { border: 1px solid var(--rand); border-radius: 12px; padding: 8px 10px; margin: 6px 0; }
      .ent.verworfen { opacity: .75; border-style: dashed; }
      .ent.ent-vorschlag { border-color: color-mix(in srgb, var(--orange) 55%, var(--rand)); background: color-mix(in srgb, var(--orange) 7%, transparent); }
      .ent.ent-regel { opacity: 1; }
      .ent-art { --mdc-icon-size: 26px; flex: none; width: 44px; color: var(--orange); text-align: center; } .ent.ent-regel .ent-art { color: var(--akzent); }
      .chip.vorschlag-chip { color: var(--orange); border-color: color-mix(in srgb, var(--orange) 55%, transparent); font-weight: 600; margin-bottom: 2px; }
      .ent-zeile { display: flex; gap: 10px; align-items: center; }
      .ent-bild { width: 40px; height: 54px; object-fit: cover; border-radius: 6px; cursor: zoom-in; flex: none; }
      .ent-datum { width: 44px; flex: none; display: flex; flex-direction: column; align-items: center; font-size: 13px; } .ent-datum span { font-size: 11px; color: var(--ink2); }
      .ent-text { flex: 1; min-width: 0; } .ent-titel { font-weight: 600; font-size: 14px; overflow-wrap: anywhere; } .ent-hinweis { color: var(--gruen); white-space: pre-line; }
      .ent-betrag { font-weight: 600; white-space: nowrap; font-size: 14px; }
      .ent-tab { margin: 6px 0 4px 54px; border: 1px solid var(--rand); border-radius: 10px; padding: 6px 10px; background: var(--wash); }
      .ent-tab-titel { font-size: 12px; font-weight: 600; color: var(--ink2); margin-bottom: 4px; }
      .ent-tab-gitter { display: grid; grid-template-columns: minmax(0, max-content) max-content minmax(0, 1fr); gap: 3px 14px; font-size: 13px; align-items: baseline; }
      .ent-tab-name { overflow-wrap: anywhere; } .ent-tab-name ha-icon { --mdc-icon-size: 14px; margin-right: 3px; vertical-align: -2px; }
      .ent-tab-wert { text-align: right; white-space: nowrap; font-weight: 600; font-variant-numeric: tabular-nums; }
      .ent-tab-hinweis { font-size: 12px; color: var(--ink2); overflow-wrap: anywhere; }
      .ent-tab-gitter .blass { color: var(--ink2); font-weight: 400; }
      .ent-tab-gitter .unsicher { color: var(--orange); }
      @media (max-width: 520px) { .ent-tab { margin-left: 0; } .ent-tab-gitter { grid-template-columns: minmax(0, 1fr) max-content; } .ent-tab-hinweis { grid-column: 1 / -1; margin: -2px 0 3px; } .ent-tab-hinweis:empty { display: none; } }
      .ent-knoepfe { margin: 6px 0 0; } .ent-knoepfe .klein ha-icon { --mdc-icon-size: 14px; }
      .bonzeile { margin: 8px 0 4px; } .bonzeile-bild { display: block; width: 100%; border: 1px solid var(--rand); border-radius: 8px; margin-top: 4px; }
      .beleg { margin: 8px 0 4px; container-type: inline-size; }
      .beleg-spalten { display: grid; grid-template-columns: minmax(0, 1fr); gap: 12px; align-items: start; }
      .beleg-bild { min-width: 0; max-height: 60vh; overflow: auto; border: 1px solid var(--rand); border-radius: 10px; padding: 4px 6px; }
      .beleg-bild .ent-dok { margin: 2px 0 0; } .beleg-bild.beleg-ohne { max-height: none; border-style: dashed; }
      .beleg-form { min-width: 0; } .beleg-griff { display: none; }
      /* breit genug (Tablet quer, Rechner): Beleg links und beim Rollen immer im Bild, Formular rechts */
      @container (min-width: 720px) {
        /* ab 1.108.0: Beleg | Griff zum Ziehen | Formular – der Anteil des Belegs steht in --beleg-teil (je Gerät gemerkt) */
        .beleg-spalten { grid-template-columns: minmax(160px, calc(var(--beleg-teil, 41%) - 12px)) 24px minmax(240px, 1fr); column-gap: 0; }
        .beleg-spalten.ohne-bild { grid-template-columns: minmax(0, 1fr); }
        .beleg-bild { position: sticky; top: 8px; max-height: calc(100vh - 90px); }
        .beleg-bild.beleg-ohne { position: static; grid-column: 1 / -1; }
        .beleg-griff { display: flex; justify-content: center; align-self: stretch; cursor: col-resize; touch-action: none; user-select: none; -webkit-user-select: none; outline: none; }
        .beleg-griff span { position: sticky; top: 38vh; display: block; width: 6px; height: 72px; border-radius: 3px; background: color-mix(in srgb, var(--ink) 32%, transparent); }
        .beleg-griff:hover span, .beleg-griff:focus-visible span, .beleg-griff.zieht span { background: var(--akzent); }
        .beleg-griff.zieht span { height: 110px; }
      }
      .beleg-kopf { display: grid; grid-template-columns: repeat(auto-fill, minmax(120px, 1fr)); gap: 4px 10px; align-items: end; }
      .beleg-kopf .beleg-breit { grid-column: span 2; }
      .beleg-zeilen { margin-top: 10px; display: flex; flex-direction: column; gap: 8px; }
      .beleg-zeile { border: 1px solid var(--rand); border-radius: 10px; padding: 6px 8px; }
      .beleg-zeile.beleg-fehlt { border-color: var(--orange); border-left-width: 4px; }
      .ent-feld.beleg-fehlt .feld { border-color: var(--orange); border-width: 2px; }
      .beleg-z-kopf { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; font-size: 12px; } .beleg-z-davor { margin-left: auto; } .beleg-kurz { margin: 6px 0 0; } .beleg-kurz ul { margin: 2px 0 0; padding-left: 18px; } .beleg-oben { margin: 6px 0; }
      .beleg-z-felder { display: grid; grid-template-columns: repeat(6, minmax(0, 1fr)); gap: 4px 8px; margin-top: 2px; }
      .beleg-z-name { grid-column: span 6; } .beleg-z-zahl { grid-column: span 2; } .beleg-z-kat { grid-column: span 4; position: relative; } .beleg-z-fuer { grid-column: span 2; }
      .beleg-kat-liste { position: absolute; z-index: 6; left: 0; right: 0; top: 100%; max-height: 260px; overflow: auto; background: var(--card-background-color, #fff); border: 1px solid var(--rand); border-radius: 10px; box-shadow: 0 6px 18px rgba(0,0,0,.25); padding: 4px; }
      .beleg-kat-liste button { display: block; width: 100%; text-align: left; border: 0; background: none; color: var(--ink); font: inherit; font-size: 13px; padding: 6px 8px; border-radius: 8px; cursor: pointer; }
      .beleg-kat-liste button:hover, .beleg-kat-liste button.an { background: var(--wash); } .beleg-kat-liste small { display: block; font-size: 11px; color: var(--ink2); }
      .beleg-kat-liste .beleg-kat-neu { color: var(--akzent); border-top: 1px dashed var(--rand); border-radius: 0 0 8px 8px; margin-top: 2px; } .beleg-kat-liste ha-icon { --mdc-icon-size: 16px; margin-right: 4px; }
      .beleg-summe { margin: 8px 0; font-size: 13px; } .beleg-summe ha-icon { --mdc-icon-size: 16px; }
      .beleg-rest textarea.feld { min-height: 90px; font-size: 12px; }
      .beleg-offen { border-left-color: var(--orange); } .beleg-offen > ha-icon { color: var(--orange); } .beleg-offen ul { margin: 2px 0 0; padding-left: 18px; }
      .beleg-fertig { border-left-color: var(--gruen); } .beleg-fertig > ha-icon { color: var(--gruen); }
      .beleg-knoepfe { margin-top: 10px; } .beleg-mehr { margin-top: 6px; }
      @keyframes pebs-beleg-blinken { 50% { opacity: .35; } } .beleg-speichert { animation: pebs-beleg-blinken 1s ease-in-out infinite; }
      .beleg-dok { margin: 8px 0; }
      .ent-form { display: grid; grid-template-columns: repeat(auto-fill, minmax(140px, 1fr)); gap: 4px 10px; margin-top: 8px; padding-top: 8px; border-top: 1px dashed var(--rand); align-items: start; }
      .ent-form .knoepfe, .ent-form .frage { grid-column: 1 / -1; }
      .ent-feld { display: flex; flex-direction: column; font-size: 12px; color: var(--ink2); } .ent-feld .feld { margin: 2px 0 0; color: var(--ink); } .ent-feld small { font-size: 11px; }
      .ent-ja-nein { align-self: center; margin-top: 14px; }
      .kontext details.pebs-hilfe { margin: 6px 0 2px; background: var(--card-background-color, transparent); }
      .ent-im-dok { margin: 6px 0; } .ent-im-dok h4 { color: var(--akzent); margin-top: 8px; } .ent-im-dok h4 ha-icon { color: var(--akzent); }
      .herkunft-zeile { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; margin: 8px 0 2px; }
      .chip.akzent { color: var(--akzent); border-color: color-mix(in srgb, var(--akzent) 60%, transparent); font-weight: 600; }
      .hinweis-box.akzent { border-left-color: var(--akzent); } .hinweis-box.akzent > ha-icon { color: var(--akzent); }
      .dub-liste, .dub-frage { min-width: 0; flex: 1; } .dub-mehr { margin: 6px 0; } .dub-paar { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(320px, 100%), 1fr)); gap: 10px; margin: 6px 0; } .dub-seite { min-width: 0; } .dub-angaben { margin: 4px 0; } .ent-paar { margin: 6px 0; font-size: 13.5px; } .dub-seite .ent-dok-seiten { max-height: 60vh; }
      @media (max-width: 760px) { .dub-seite .ent-dok-seiten { max-height: 42vh; } } .dub-zeile { overflow-wrap: anywhere; } .dub-zeile + .dub-zeile { border-top: 1px solid var(--rand); margin-top: 8px; padding-top: 8px; }
      .hinweis-box .knoepfe { margin-top: 6px; } .akzent-text { color: var(--akzent); font-weight: 600; } .orange-text { color: var(--orange); }
      .z-vorschlag { border: 1px solid var(--rand); border-radius: 10px; padding: 6px 8px; margin-top: 6px; background: var(--wash); }
      /* Reiter Zahlungen */
      .z-kopf { border: 1px solid var(--rand); border-radius: 12px; padding: 10px 12px; margin: 6px 0 4px; background: var(--wash); }
      .z-summe { display: flex; flex-wrap: wrap; align-items: baseline; gap: 4px 10px; font-size: 13px; }
      .z-betrag { font-size: 24px; font-weight: 700; font-variant-numeric: tabular-nums; }
      .z-kopf .knoepfe { margin: 6px 0 0; }
      .ab-balken { height: 6px; border-radius: 3px; background: var(--divider-color, #ddd); overflow: hidden; margin: 6px 0 4px; }
      .ab-balken > div { height: 100%; background: var(--akzent, var(--primary-color)); }
      .ab-weg summary { cursor: pointer; margin-top: 4px; }
      h4.z-gruppe.fehlt, h4.z-gruppe.fehlt ha-icon { color: var(--rot); } h4.z-gruppe.fehlt { background: var(--balken-rot); } h4.z-gruppe.bestaetigen ha-icon { color: var(--akzent); }
      .z-zeile { display: flex; gap: 8px; align-items: flex-start; padding: 8px 0; border-bottom: 1px solid var(--rand); }
      .z-zeile.auf { border-bottom-color: transparent; }
      .z-symbol { flex: none; display: flex; color: var(--ink2); padding-top: 2px; } .z-symbol ha-icon { --mdc-icon-size: 22px; }
      .z-symbol.muss { color: var(--rot); } .z-symbol.gut { color: var(--gruen); } .z-symbol.sollte { color: var(--orange); } .z-symbol.akzent { color: var(--akzent); }
      .z-text { flex: 1; min-width: 0; font-size: 14px; }
      .z-oben { display: flex; justify-content: space-between; align-items: baseline; gap: 8px; }
      .z-name { font-weight: 600; overflow-wrap: anywhere; }
      .z-wert { font-weight: 700; font-variant-numeric: tabular-nums; white-space: nowrap; } .z-wert.rot { color: var(--rot); }
      .z-erklaerung { margin: 2px 4px 8px; line-height: 1.4; }
      .z-gesucht { display: flex; gap: 4px; align-items: flex-start; margin-top: 6px; line-height: 1.4; color: var(--secondary-text-color); }
      .z-gesucht ha-icon { --mdc-icon-size: 16px; flex: none; margin-top: 1px; }
      .z-stand { font-size: 12px; color: var(--ink2); margin-top: 2px; } .z-stand.muss { color: var(--rot); } .z-stand.gut { color: var(--gruen); }
      .z-zeile.doppelt .z-wert { text-decoration: line-through; color: var(--ink2); font-weight: 600; }
      .z-doppelt-info { color: var(--ink2); margin-top: 2px; }
      .chip.sprung { color: var(--akzent); border-color: color-mix(in srgb, var(--akzent) 50%, transparent); }
      .z-doppelt-wahl { border: 1px solid var(--akzent); border-radius: 10px; padding: 8px 10px; margin: 6px 0; font-size: 13px; }
      .z-dw-liste { display: flex; flex-direction: column; gap: 6px; margin-top: 6px; }
      .z-dw-zeile { display: flex; gap: 8px; align-items: flex-start; width: 100%; text-align: left; font: inherit; color: inherit; background: var(--wash); border: 1px solid var(--rand); border-radius: 10px; padding: 6px 8px; cursor: pointer; }
      .z-dw-zeile:hover, .z-dw-zeile:focus-visible { border-color: var(--akzent); }
      .z-dw-zeile > span { display: flex; flex-direction: column; gap: 1px; min-width: 0; overflow-wrap: anywhere; }
      .z-dw-zeile ha-icon { --mdc-icon-size: 18px; color: var(--akzent); flex: none; margin-top: 1px; }
      .z-kopieren { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 10px; margin-top: 4px; }
      /* ab 1.98: GiroCode an der Zahlung */
      .giro { margin: 8px 0 2px; padding: 10px 12px; border: 1px solid var(--divider-color); border-radius: 10px; background: color-mix(in srgb, var(--akzent) 4%, transparent); }
      .giro-kopf { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; margin-bottom: 6px; }
      .giro-kopf ha-icon { --mdc-icon-size: 20px; color: var(--akzent); }
      .giro-inhalt { display: flex; gap: 14px; align-items: flex-start; flex-wrap: wrap; }
      .giro-bild { flex: 0 0 auto; width: min(240px, 100%); }
      .giro-qr { display: block; width: 100%; height: auto; border-radius: 6px; background: #fff; }
      .giro-felder { flex: 1 1 220px; min-width: 0; display: flex; flex-direction: column; gap: 6px; }
      .giro-feld { display: flex; flex-direction: column; }
      .giro-wert { display: inline-flex; align-items: center; gap: 6px; text-align: left; font-weight: 600; word-break: break-word; }
      .giro-wert ha-icon { --mdc-icon-size: 15px; flex: 0 0 auto; opacity: .7; }
      .giro-pruefung { margin: 2px 0 0; }
      .giro-andere { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 6px; margin-top: 8px; }
      .giro-hinweis { margin-top: 8px; }
      .giro-eingabe { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 8px; }
      .giro-eingabe input { flex: 1 1 220px; min-width: 0; font: inherit; letter-spacing: .04em; padding: 6px 8px; border: 1px solid var(--divider-color); border-radius: 6px; background: var(--card-background-color); color: var(--primary-text-color); }
      .giro .knoepfe { margin-top: 8px; }
      .z-text .knoepfe { margin: 6px 0 0; }
      /* ab 1.62: Dokument bzw. Mail gleich an der Zahlung (Chip in der Zeile, Knopf im Kasten „Mögliche Zahlung gefunden“) */
      .chip.dok-chip { background: transparent; font-size: 11px; color: var(--akzent); border-color: color-mix(in srgb, var(--akzent) 50%, transparent); font-weight: 600; }
      .chip.dok-chip:hover { background: color-mix(in srgb, var(--akzent) 10%, transparent); }
      .chip.dok-chip.an { background: var(--akzent); color: var(--text-primary-color, #fff); border-color: var(--akzent); }
      .z-ansicht { margin: 8px 0 4px; }
      .z-mail .mailtext { max-height: 60vh; margin: 4px 0 0; }
      .z-mail-kopf { overflow-wrap: anywhere; }
      .z-quelle { margin: 6px 0 2px; }
      .hinweis.zahlung.fehlt ha-icon { color: var(--rot); }
      .rechnungen-kopf { border: 1px solid var(--rand); border-radius: 12px; padding: 8px 10px; margin: 6px 0 8px; font-size: 13px; }
      .rechnungen-kopf .pchips { align-items: center; } .rechnungen-kopf .pchip b { margin-left: 2px; }
      .hinweis.zahlung ha-icon { color: var(--akzent); }
      .chip.herkunft { color: var(--akzent); border-color: color-mix(in srgb, var(--akzent) 50%, transparent); }
      .m-stand { display: flex; align-items: center; justify-content: space-between; gap: 8px; flex-wrap: wrap; font-size: 12px; color: var(--ink2); margin: 2px 0 4px; }
      .m-bild { height: 42px; border-radius: 50%; } .m-bild ha-icon { --mdc-icon-size: 22px; } .m-bild.rot ha-icon { color: var(--rot); }
      .mail.ungesehen { border-color: color-mix(in srgb, var(--akzent) 45%, var(--rand)); } .mail.ungesehen .d-titel { font-weight: 700; }
      .mail:not(.ungesehen) .d-titel { font-weight: 500; }
      .m-oben { display: flex; justify-content: space-between; gap: 8px; font-size: 12px; } .m-von { font-weight: 600; overflow-wrap: anywhere; display: inline-flex; align-items: center; gap: 5px; }
      .m-zeit { color: var(--ink2); white-space: nowrap; flex: none; }
      .punkt { width: 8px; height: 8px; border-radius: 50%; background: var(--akzent); flex: none; display: inline-block; }
      .mail .d-unter { display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
      .m-zeile { display: flex; align-items: stretch; } .m-zeile > .d-kopf { flex: 1; min-width: 0; }
      .m-haken { display: flex; align-items: center; justify-content: center; flex: none; width: 40px; cursor: pointer; } .m-haken input { width: 20px; height: 20px; margin: 0; cursor: pointer; accent-color: var(--akzent); } .m-haken + .d-kopf { padding-left: 0; }
      .dok.markiert { background: color-mix(in srgb, var(--akzent) 10%, transparent); border-color: var(--akzent); }
      .mm-leiste { position: sticky; bottom: calc(var(--safe-area-inset-bottom, 0px) + 6px); z-index: 4; max-height: calc(100vh - var(--header-height, 56px) - 40px); overflow-y: auto; box-sizing: border-box; margin: 8px 0 0; padding: 8px 10px;
        border: 1px solid var(--akzent); border-radius: 12px; background: var(--card-background-color, var(--ha-card-background, #fff)); box-shadow: 0 2px 12px rgba(0, 0, 0, .28); }
      .mm-leiste .knoepfe { margin: 6px 0 0; } .mm-kopf { display: flex; align-items: center; gap: 12px; font-size: 14px; } .mm-weg { margin-left: auto; } .mm-kopf ha-icon { --mdc-icon-size: 16px; }
      .mm-form { margin-top: 4px; } .mm-form .schalter { margin: 4px 0; }
      .mailtext { white-space: pre-wrap; font-size: 13px; line-height: 1.45; max-height: 420px; overflow: auto; background: var(--wash); border-radius: 8px; padding: 8px 10px; overflow-wrap: anywhere; }
      .m-form { border: 1px dashed var(--rand); border-radius: 10px; padding: 6px 10px; margin: 6px 0; } .m-form .schalter { margin: 4px 0; align-items: flex-start; } .m-form .schalter ha-icon { --mdc-icon-size: 15px; vertical-align: -2px; }
      .m-form .schalter.aus { opacity: .6; } .m-form .knoepfe { margin-bottom: 2px; }
      .pz { font-size: 11px; color: var(--ink2); margin-left: 2px; } .pchip.an .pz { color: inherit; }
      .pchip.rot-chip:not(.an) { color: var(--rot); border-color: color-mix(in srgb, var(--rot) 60%, transparent); }
      .knoepfe.rechts { justify-content: flex-end; margin: 0 0 6px; }
      .m-knoepfe { display: inline-flex; gap: 6px; flex-wrap: wrap; align-items: center; justify-content: flex-end; }
      .m-schnell { display: flex; gap: 6px; flex-wrap: wrap; align-items: center; margin: 2px 0 8px; }
      .knopf.gruen-knopf { background: var(--gruen); border-color: var(--gruen); color: var(--auf-gruen, #fff); }
      .mail.erledigt:not(.auf) { opacity: .72; } .mail.erledigt:not(.auf) .d-titel { text-decoration: line-through; text-decoration-color: color-mix(in srgb, var(--ink2) 60%, transparent); }
      .aehnlich-liste { max-height: 260px; overflow: auto; border: 1px solid var(--rand); border-radius: 8px; margin: 6px 0; }
      .aehnlich-zeile { display: flex; gap: 8px; align-items: flex-start; padding: 5px 8px; border-bottom: 1px solid var(--rand); font-size: 12px; cursor: pointer; } .aehnlich-zeile:last-child { border-bottom: 0; }
      .ae-datum { color: var(--ink2); white-space: nowrap; flex: none; min-width: 72px; } .ae-text { display: flex; flex-direction: column; min-width: 0; }
      .ae-betreff { overflow-wrap: anywhere; } .ae-von { color: var(--ink2); font-size: 11px; overflow-wrap: anywhere; }
      .aehnlich-zahl { font-size: 13px; margin: 6px 0 2px; }
      .nas-berichte { display: flex; flex-direction: column; gap: 6px; margin-top: 6px; } .nas-bericht { border: 1px solid var(--rand); border-radius: 10px; padding: 8px 10px; } .nas-bericht.passt { border-color: var(--akzent); }
      .abstellen-box { border: 1px solid color-mix(in srgb, var(--akzent) 55%, transparent); border-radius: 12px; padding: 10px 12px; margin: 8px 0; font-size: 13px; display: flex; flex-direction: column; gap: 4px; }
      .ab-schritte { margin: 4px 0 2px; padding-left: 20px; } .ab-schritte li { margin: 2px 0; }
      .abstellen-zeile { display: flex; gap: 6px; align-items: flex-start; margin: 6px 0; } .abstellen-zeile ha-icon { --mdc-icon-size: 15px; flex: none; color: var(--ink2); }
      .abmelden-box { border: 2px solid var(--akzent); border-radius: 12px; padding: 10px 12px; margin: 8px 0; background: color-mix(in srgb, var(--akzent) 7%, transparent); font-size: 13px; }
      .ab-kopf { display: flex; align-items: center; gap: 8px; font-size: 14px; } .ab-kopf ha-icon { color: var(--akzent); --mdc-icon-size: 22px; }
      .knopf.abmelden-knopf { font-size: 15px; font-weight: 600; }
      .geprueft { list-style: none; margin: 6px 0 0; padding: 0; font-size: 12px; color: var(--ink2); } .geprueft li { display: flex; gap: 5px; align-items: flex-start; margin: 2px 0; }
      .geprueft ha-icon { --mdc-icon-size: 14px; color: var(--gruen); flex: none; margin-top: 1px; }
      .pchip.akzent-chip:not(.an) { color: var(--akzent); border-color: color-mix(in srgb, var(--akzent) 60%, transparent); }
      .filter-satz { margin: 0 0 6px; color: var(--ink2); }
      .chip.ordner-chip ha-icon { --mdc-icon-size: 13px; margin-right: 2px; }
      .unter-titel { font-size: 12px; color: var(--ink2); margin: 10px 0 4px; font-weight: 600; }
      .feld.kurz { width: auto; min-width: 140px; margin: 0; }
      /* Rezepte */
      .orange { color: var(--orange); }
      .r-liste { display: flex; flex-direction: column; }
      .rezept { display: flex; gap: 8px; align-items: flex-start; padding: 8px 0; border-bottom: 1px solid var(--rand); }
      .rezept > ha-icon { --mdc-icon-size: 22px; color: var(--akzent); flex: none; margin-top: 1px; }
      .rezept.bald > ha-icon { color: var(--orange); } .rezept.abgelaufen > ha-icon { color: var(--rot); }
      .rezept.eingeloest > ha-icon, .rezept.unbekannt > ha-icon { color: var(--ink2); } .rezept.eingeloest > ha-icon { color: var(--gruen); }
      .rezept.eingeloest .r-titel { color: var(--ink2); font-weight: 500; }
      .r-text { flex: 1; min-width: 0; font-size: 14px; }
      .r-titel { font-weight: 600; overflow-wrap: anywhere; } .r-titel small { font-weight: 400; }
      .r-notiz { display: flex; gap: 4px; align-items: flex-start; font-size: 12px; color: var(--ink2); margin-top: 2px; white-space: pre-line; overflow-wrap: anywhere; }
      .r-notiz ha-icon { --mdc-icon-size: 14px; flex: none; margin-top: 1px; }
      .r-notiz.gruen { color: var(--gruen); } .r-notiz.orange { color: var(--orange); } .r-notiz.rot { color: var(--rot); } .r-notiz .link { margin-left: 4px; }
      .rezept .knoepfe { margin: 6px 0 0; }
      .chip.lang { white-space: normal; }
      .rezept-form { border: 1px solid var(--rand); border-radius: 12px; padding: 6px 10px 2px; margin: 6px 0; background: var(--wash); }
      .rezept-form .feld { margin: 2px 0 6px; color: var(--ink); }
      .rezept-form textarea.feld { resize: vertical; }
      .rf-zeile { display: flex; gap: 8px; flex-wrap: wrap; } .rf-zeile > .ab-feld { flex: 1 1 140px; min-width: 0; }
      .steuer-kopf { display: flex; flex-wrap: wrap; gap: 4px 12px; align-items: center; justify-content: space-between; margin: 2px 0 6px; } .steuer-kopf .pchips, .steuer-kopf .knoepfe { margin: 0; }
      table.st-summen td:first-child { width: auto; color: var(--ink); } table.st-summen td:last-child { text-align: right; white-space: nowrap; font-weight: 600; font-variant-numeric: tabular-nums; }
      table.st-summen .klein { display: block; font-weight: 400; } table.st-summen .link ha-icon { --mdc-icon-size: 16px; vertical-align: -3px; margin-right: 4px; }
      h4.st-gruppe .st-summe { margin-left: auto; font-variant-numeric: tabular-nums; } .st-fuss { margin: 10px 0 4px; }
      .st-posten { font-size: 13px; margin: 4px 0 2px; } .st-posten b { font-variant-numeric: tabular-nums; margin-left: 4px; }
      .steuer-form .st-p-zeile { display: grid; grid-template-columns: minmax(0, 1.5fr) minmax(0, 1fr) auto; gap: 8px; align-items: end; }
      .steuer-form .st-posten-block { border-top: 1px dashed var(--rand); padding-top: 4px; margin-top: 2px; } .steuer-form .st-p-zeile .mini { margin-bottom: 8px; }
      .rf-hinweis { margin: -2px 0 8px; }
      .geteilt { margin: 6px 0; } .geteilt + .geteilt { border-top: 1px solid var(--rand); padding-top: 6px; }
      .pebs-hilfe-text code { font-size: 12px; background: var(--wash); border-radius: 4px; padding: 0 3px; }
    `;
  }
}

/* Für andere peBs-Karten (die Karte wird auf allen Dashboards geladen): in den Assistenten springen –
 *   await window.pebsAssistent.oeffnen(hass, { ansicht: "hochladen" | "entscheiden" | "dokument", ziel: "fahrtenbuch",
 *     gruppe: "tankzahlungen", dokument: "d…", titel, zurueck: location.pathname + location.search,
 *     zurueckText: "Zurück zu …", herkunft: "Fahrtenbuch › Tanken", dateien: [File, …] })
 * Ergebnis false: Assistent nicht eingerichtet, Karte auf keinem Dashboard oder nicht freigegeben – dann bleibt
 * die aufrufende Karte bei ihrem eigenen Weg. */
window.pebsAssistent = Object.assign(window.pebsAssistent || {}, {
  version: VERSION,
  da(hass) { return !!(hass && hass.services && hass.services[DOMAIN]); },
  async ort(hass) {
    const c = this._ortCache;
    if (c && Date.now() - c.zeit < 5 * 60000) return c.wert;
    const wert = await hass.callWS({ type: `${DOMAIN}/ort` });
    this._ortCache = { zeit: Date.now(), wert };
    return wert;
  },
  async oeffnen(hass, auftrag = {}) {
    if (!this.da(hass)) return false;
    let ort;
    try { ort = await this.ort(hass); } catch (_err) { return false; }
    if (!ort || !pfadOk(ort.pfad) || ort.darf === false) return false;
    const q = new URLSearchParams();
    q.set(PARAM, ["entscheiden", "dokument", "paperless"].includes(auftrag.ansicht) ? auftrag.ansicht : "hochladen");
    const zurueck = auftrag.zurueck || location.pathname + location.search;
    for (const [k, v] of [["ziel", auftrag.ziel], ["gruppe", auftrag.gruppe], ["dok", auftrag.dokument], ["titel", auftrag.titel],
      ["zurueck", pfadOk(zurueck) ? zurueck : ""], ["zurueck_text", auftrag.zurueckText], ["herkunft", auftrag.herkunft],
      ["beleg", auftrag.beleg ? "1" : ""]]) { // beleg (ab 1.106.0): im Dokument gleich das Belegformular öffnen
      if (v) q.set(`${PARAM}_${k}`, String(v).slice(0, 300));
    }
    if (auftrag.dateien?.length) this._mitgegeben = { dateien: [...auftrag.dateien], zeit: Date.now() };
    navigieren(`${ort.pfad}?${q.toString()}`);
    return true;
  },
});

/* Nur der Reiter „Zahlungen“ – etwa als Ansicht „Zu überweisen“ im Dashboard Finanzen. Ein eigener Kartentyp, damit
 * Sprünge aus anderen peBs-Karten (window.pebsAssistent.oeffnen) weiter bei der vollständigen Karte des Assistenten
 * landen; Links, die einen anderen Reiter bräuchten, öffnen den Assistenten. Option: titel. */
class PebsZahlungenKarte extends PebsAssistentKarte {
  static getStubConfig() { return {}; }

  setConfig(config) { super.setConfig({ ...(config || {}), tab: "zahlungen", nur_tab: true }); }

  _kontextLesen() { /* Sprünge (?pebs=…) gelten der Karte des Assistenten */ }
}

/* ------------------------------------------------------------------ Claude Chat-Archiv (ab 1.100.0)
 * Der Wortlaut aller Chats mit Claude: Liste nach Monaten, Volltextsuche, Lesen, ganzen Chat kopieren, löschen. Claude
 * schreibt nach jeder Antwort Nachricht und Antwort über den Dienst chat_archiv hierher; der Assistent legt je Chat eine
 * Markdown-Datei in Synology Drive ab (Ordner einstellbar). Eigener Kartentyp – im Dashboard „Sonstiges“ als Tab
 * „Claude Chat-Archiv“ –, nur für Administratoren. Daten über die Websocket-Befehle chats, chat und chats_abonnieren. */
const CA_MONATE = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober",
  "November", "Dezember"];
const CA_ROLLE = { nutzer: "Du", claude: "Claude", hinweis: "Hinweis" };
const CA_OFFENE_MONATE = 2; // so viele Monate stehen aufgeklappt da, ältere zugeklappt

/* Für Suche und Markierung: klein, ohne Akzente – Zeichen für Zeichen (gleich wie chat_logik.norm im Assistenten). */
const caNorm = (s) => {
  const t = String(s ?? "");
  let aus = "";
  for (let i = 0; i < t.length; i++) {
    const z = t[i].normalize("NFD")[0].toLowerCase()[0];
    aus += z || t[i];
  }
  return aus;
};
const caWoerter = (suche) => caNorm(suche).split(/\s+/).filter(Boolean).slice(0, 8);
const caDatum = (iso) => {
  const d = new Date(iso || NaN);
  if (Number.isNaN(d.getTime())) return "";
  const z = (n) => String(n).padStart(2, "0");
  return `${z(d.getDate())}.${z(d.getMonth() + 1)}.${d.getFullYear()}, ${z(d.getHours())}:${z(d.getMinutes())} Uhr`;
};
const caKurz = (iso) => {
  const d = new Date(iso || NaN);
  if (Number.isNaN(d.getTime())) return "";
  const z = (n) => String(n).padStart(2, "0");
  return `${z(d.getDate())}.${z(d.getMonth() + 1)}., ${z(d.getHours())}:${z(d.getMinutes())}`;
};

/* Wenig Markdown – genug für Claudes Antworten: Überschriften, fett, kursiv, Code, Listen, Tabellen, Zitate, Links
 * (nur https/http). Alles wird vorher maskiert; es entsteht kein HTML aus dem Text selbst. */
const caMdInline = (t) => {
  let s = esc(t);
  s = s.replace(/`([^`\n]+)`/g, "<code>$1</code>");
  s = s.replace(/\*\*([^*\n]+?)\*\*/g, "<strong>$1</strong>");
  s = s.replace(/(^|[\s(„"])\*([^*\s][^*\n]*?)\*(?=[\s).,;:!?“"]|$)/g, "$1<em>$2</em>");
  s = s.replace(/\[([^\]\n]+)\]\((https?:\/\/[^\s)]+)\)/g, '<a href="$2" target="_blank" rel="noopener noreferrer">$1</a>');
  return s;
};
const caMd = (roh) => {
  const zeilen = String(roh ?? "").replace(/\r\n?/g, "\n").split("\n");
  const aus = [];
  let absatz = [];
  let liste = null;
  let tabelle = null;
  const absatzZu = () => { if (absatz.length) aus.push(`<p>${absatz.join("<br>")}</p>`); absatz = []; };
  const listeZu = () => { if (liste) aus.push(`<${liste.art}>${liste.punkte.map((p) => `<li>${p}</li>`).join("")}</${liste.art}>`); liste = null; };
  const tabelleZu = () => {
    if (tabelle) {
      const reihen = tabelle.filter((r) => !/^\s*\|?\s*:?-{2,}/.test(r));
      const zellen = (r) => r.trim().replace(/^\|/, "").replace(/\|$/, "").split("|").map((c) => caMdInline(c.trim()));
      const [kopf, ...rest] = reihen.map(zellen);
      aus.push(`<div class="ca-tab"><table><thead><tr>${(kopf || []).map((c) => `<th>${c}</th>`).join("")}</tr></thead><tbody>${rest.map((r) => `<tr>${r.map((c) => `<td>${c}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`);
    }
    tabelle = null;
  };
  const alleZu = () => { absatzZu(); listeZu(); tabelleZu(); };
  for (let i = 0; i < zeilen.length; i++) {
    const z = zeilen[i];
    if (/^\s*```/.test(z)) {
      alleZu();
      const code = [];
      for (i++; i < zeilen.length && !/^\s*```/.test(zeilen[i]); i++) code.push(zeilen[i]);
      aus.push(`<pre><code>${esc(code.join("\n"))}</code></pre>`);
      continue;
    }
    if (/^\s*\|.*\|\s*$/.test(z)) { absatzZu(); listeZu(); (tabelle = tabelle || []).push(z); continue; }
    tabelleZu();
    if (!z.trim()) { absatzZu(); listeZu(); continue; }
    let m = z.match(/^\s{0,3}(#{1,6})\s+(.*)$/);
    if (m) { absatzZu(); listeZu(); aus.push(`<div class="ca-h">${caMdInline(m[2])}</div>`); continue; }
    if (/^\s{0,3}([-*_])(\s*\1){2,}\s*$/.test(z)) { absatzZu(); listeZu(); aus.push("<hr>"); continue; }
    m = z.match(/^\s*>\s?(.*)$/);
    if (m) { absatzZu(); listeZu(); aus.push(`<blockquote>${caMdInline(m[1])}</blockquote>`); continue; }
    m = z.match(/^(\s*)([-*•]|\d+[.)])\s+(.*)$/);
    if (m) {
      absatzZu();
      const art = /\d/.test(m[2]) ? "ol" : "ul";
      if (!liste || liste.art !== art) { listeZu(); liste = { art, punkte: [] }; }
      liste.punkte.push(`${m[1].length >= 2 ? "&nbsp;&nbsp;" : ""}${caMdInline(m[3])}`);
      continue;
    }
    if (liste && /^\s{2,}\S/.test(z)) { liste.punkte[liste.punkte.length - 1] += `<br>${caMdInline(z.trim())}`; continue; }
    listeZu();
    absatz.push(caMdInline(z));
  }
  alleZu();
  return aus.join("");
};

class PebsChatArchivKarte extends HTMLElement {
  static getStubConfig() { return {}; }

  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    PebsPosition.anbinden(this.shadowRoot); // Position halten (gemeinsamer Baustein)
    this._mk = new PebsMarkieren(this.shadowRoot); // Text markieren und kopieren
    PebsLeeren.anbinden(this.shadowRoot); // ✕ zum Leeren im Suchfeld
    PebsAz.anbinden(this.shadowRoot); // Auswahllisten von A bis Z
    PebsAktualisieren.anbinden(this.shadowRoot); // animierter Aktualisieren-Knopf
    this._caDaten = null; // Antwort von chats (Liste, Ordner)
    this._caSuche = "";
    this._caTreffer = null; // Treffer der Volltextsuche je Chat
    this._caOffen = ""; // Kennung des geöffneten Chats
    this._caChat = null; // geöffneter Chat mit allen Einträgen
    this._caZiel = null; // Nummer des Eintrags, zu dem gesprungen wird
    this._caFehler = "";
    this._caGeladen = 0;
    this._caFrage = false; // Löschen bestätigen
    this._caMeldungText = null; // { text, fehler }
    this._caMonate = new Map(); // Monat → aufgeklappt (true/false), sonst Standard
    this._caMarken = [];
    this._caMarkeNr = 0;
    this._caListePos = ""; // zuletzt geöffneter Chat – beim Zurück wieder ins Bild
    this._caAufgebaut = false;
  }

  setConfig(config) { this._config = config || {}; }

  getCardSize() { return 10; }

  getGridOptions() { return { columns: "full" }; }

  set hass(hass) {
    const erstes = !this._hass;
    this._hass = hass;
    if (erstes) {
      this._caAufbauen();
      this._caLaden();
    }
    if (!this._caAbo) this._caAbonnieren();
  }

  connectedCallback() { if (this._hass && !this._caAbo) this._caAbonnieren(); }

  disconnectedCallback() {
    const abo = this._caAbo;
    this._caAbo = null;
    Promise.resolve(abo).then((ab) => { if (typeof ab === "function") ab(); }).catch(() => null);
  }

  // Ab 1.100.1 lesen alle Benutzer mit; löschen, „Erneut versuchen“ und den Ordner ändern nur Administratoren
  // (der Dienst chat_archiv lehnt es für andere ab – die Knöpfe fehlen dann).
  _caAdmin() { return this._hass?.user?.is_admin === true; }

  _caAbonnieren() {
    if (!this._hass?.connection?.subscribeMessage) return;
    this._caAbo = this._hass.connection.subscribeMessage((ev) => this._caGeaendert(ev?.chat || ""),
      { type: `${DOMAIN}/chats_abonnieren` }).catch(() => null);
  }

  _caGeaendert(kennung) {
    clearTimeout(this._caUhr);
    this._caUhr = setTimeout(async () => {
      await this._caLaden(false);
      if (this._caOffen && (!kennung || kennung === this._caOffen)) await this._caOeffnen(this._caOffen, null, true);
    }, 600);
  }

  // ---------------------------------------------------------------- Daten

  async _caLaden(zeichnen = true) {
    if (!this._hass) return;
    try {
      const d = await this._hass.callWS({ type: `${DOMAIN}/chats`, ...(this._caSuche.trim() ? { suche: this._caSuche } : {}) });
      this._caDaten = d;
      this._caTreffer = this._caSuche.trim() ? d.treffer || {} : null;
      this._caFehler = "";
      this._caGeladen = Date.now();
    } catch (err) {
      this._caFehler = err?.message || String(err);
    }
    if (zeichnen || !this._caOffen) this._caZeichnen();
    else this._caKopfZeichnen();
  }

  async _caOeffnen(kennung, nr = null, still = false) {
    try {
      const chat = await this._hass.callWS({ type: `${DOMAIN}/chat`, chat: kennung });
      const alt = this._caOffen === kennung ? this._caChat : null;
      this._caOffen = kennung;
      this._caChat = chat;
      this._caListePos = kennung;
      if (!still) { this._caZiel = nr; this._caFrage = false; }
      // Neue Einträge im offenen Chat: nur unten anhängen, damit die Ansicht stehen bleibt
      if (still && alt && this._caAnhaengen(alt, chat)) return;
      this._caZeichnen();
      if (!still) this._caHinRollen();
    } catch (err) {
      this._caMeldung(`Chat nicht geladen: ${err?.message || err}`, true);
    }
  }

  async _caDienst(daten) {
    try {
      const r = await this._hass.callWS({ type: "call_service", domain: DOMAIN, service: "chat_archiv", service_data: daten, return_response: true });
      return r?.response || null;
    } catch (err) {
      this._caMeldung(`Fehler: ${err?.message || err}`, true);
      return null;
    }
  }

  _caMeldung(text, fehler = false) {
    this._caMeldungText = { text, fehler };
    clearTimeout(this._caMeldungUhr);
    this._caMeldungUhr = setTimeout(() => { this._caMeldungText = null; this._caMeldungZeichnen(); }, fehler ? 9000 : 6000);
    this._caMeldungZeichnen();
  }

  // ---------------------------------------------------------------- Aufbau (einmal) und Zeichnen (nur der Inhalt)

  _caAufbauen() {
    if (this._caAufgebaut) return;
    this._caAufgebaut = true;
    this.shadowRoot.innerHTML = `<style>${this._caCss()}</style>
      <ha-card>
        <div class="ca-kopf">
          <div class="ca-titelzeile">
            <div class="ca-titel"><ha-icon icon="mdi:chat-processing-outline"></ha-icon><span>Claude Chat-Archiv</span></div>
            <button class="ca-rund" data-aktion="laden" data-pebs-ak title="Neu laden"><ha-icon icon="mdi:refresh"></ha-icon></button>
          </div>
          <div class="ca-unter" id="ca-unter"></div>
          <div class="ca-stand" id="ca-stand"></div>
          <div class="ca-suchzeile">
            <ha-icon icon="mdi:magnify"></ha-icon>
            <input type="search" name="ca-suche" placeholder="Alle Chats durchsuchen …" autocomplete="off" enterkeyhint="search">
          </div>
        </div>
        <div id="ca-meldung"></div>
        <div id="ca-inhalt" class="ca-inhalt"></div>
      </ha-card>`;
    const feld = this.shadowRoot.querySelector('input[name="ca-suche"]');
    feld.addEventListener("input", () => {
      this._caSuche = feld.value;
      clearTimeout(this._caSuchUhr);
      this._caSuchUhr = setTimeout(() => {
        if (this._caOffen && this._caSuche.trim()) { this._caOffen = ""; this._caChat = null; }
        this._caLaden();
      }, 300);
    });
    feld.addEventListener("keydown", (e) => { if (e.key === "Enter") feld.blur(); });
    this.shadowRoot.addEventListener("click", (e) => this._caKlick(e));
    this.shadowRoot.addEventListener("toggle", (e) => {
      const d = e.target;
      if (d?.dataset?.monat) this._caMonate.set(d.dataset.monat, d.open);
    }, true);
  }

  _caKopfZeichnen() {
    const d = this._caDaten;
    const unter = this.shadowRoot.getElementById("ca-unter");
    const stand = this.shadowRoot.getElementById("ca-stand");
    if (!unter || !stand) return;
    const n = d?.chats?.length || 0;
    unter.textContent = d ? `${n} ${n === 1 ? "Chat" : "Chats"} · Kopie je Chat in Synology Drive: ${d.ordner_anzeige || "–"}` : "";
    stand.textContent = pebsStand(this._caGeladen);
  }

  _caMeldungZeichnen() {
    const el = this.shadowRoot.getElementById("ca-meldung");
    if (!el) return;
    const m = this._caMeldungText;
    el.innerHTML = m ? `<div class="ca-meldung ${m.fehler ? "fehler" : ""}">${esc(m.text)}</div>` : "";
  }

  _caZeichnen() {
    this._caAufbauen();
    this._caKopfZeichnen();
    this._caMeldungZeichnen();
    const inhalt = this.shadowRoot.getElementById("ca-inhalt");
    if (!inhalt) return;
    if (this._caFehler && !this._caDaten) {
      inhalt.innerHTML = `<div class="ca-leer fehler">${esc(this._caFehler)}</div>`;
      return;
    }
    if (!this._caDaten) {
      inhalt.innerHTML = '<div class="ca-leer">Wird geladen …</div>';
      return;
    }
    inhalt.innerHTML = this._caOffen && this._caChat ? this._caLesenHtml() : this._caListeHtml();
    if (this._caOffen && this._caChat) this._caTrefferMarkieren();
  }

  // ---------------------------------------------------------------- Liste

  _caDriveText(c) {
    const d = c.drive || {};
    if (d.fehler) return '<span class="ca-drive fehler" title="Synology Drive: noch nicht gesichert">⚠ Drive</span>';
    if (!d.pfad || d.stand !== c.geaendert) return '<span class="ca-drive warte" title="Wird gleich in Synology Drive gesichert">⏳ Drive</span>';
    return '<span class="ca-drive ok" title="In Synology Drive gesichert">✓ Drive</span>';
  }

  _caListeHtml() {
    const d = this._caDaten;
    const suche = this._caSuche.trim();
    let chats = [...(d.chats || [])].sort((a, b) => String(b.beginn || "").localeCompare(String(a.beginn || "")));
    if (this._caTreffer) chats = chats.filter((c) => this._caTreffer[c.kennung]);
    const teile = [];
    if (suche) {
      const fund = chats.reduce((s, c) => s + (this._caTreffer[c.kennung]?.anzahl || 0), 0);
      teile.push(`<div class="ca-suchinfo">${chats.length ? `${chats.length} ${chats.length === 1 ? "Chat" : "Chats"} mit „${esc(suche)}“ · ${fund} ${fund === 1 ? "Fundstelle" : "Fundstellen"}` : `Kein Chat mit „${esc(suche)}“.`}</div>`);
    } else if (!chats.length) {
      teile.push(`<div class="ca-leer">Noch keine Chats im Archiv. Claude schreibt jeden Chat nach jeder Antwort hierher – sobald der erste gesichert ist, steht er hier.</div>`);
    }
    const monate = new Map();
    for (const c of chats) {
      const dt = new Date(c.beginn || c.angelegt || NaN);
      const schluessel = Number.isNaN(dt.getTime()) ? "ohne" : `${dt.getFullYear()}-${String(dt.getMonth() + 1).padStart(2, "0")}`;
      if (!monate.has(schluessel)) monate.set(schluessel, { name: Number.isNaN(dt.getTime()) ? "Ohne Datum" : `${CA_MONATE[dt.getMonth()]} ${dt.getFullYear()}`, chats: [] });
      monate.get(schluessel).chats.push(c);
    }
    let nr = 0;
    for (const [schluessel, m] of monate) {
      const offen = suche || (this._caMonate.has(schluessel) ? this._caMonate.get(schluessel) : nr < CA_OFFENE_MONATE)
        || m.chats.some((c) => c.kennung === this._caListePos);
      nr++;
      teile.push(`<details class="ca-monat" data-monat="${esc(schluessel)}" ${offen ? "open" : ""}>
        <summary><span>${esc(m.name)}</span><span class="ca-anzahl">${m.chats.length}</span><ha-icon class="ca-pfeil" icon="mdi:chevron-down"></ha-icon></summary>
        <div class="ca-liste">${m.chats.map((c) => this._caZeileHtml(c)).join("")}</div>
      </details>`);
    }
    teile.push(this._caEinstellungenHtml(), this._caHilfeHtml());
    return teile.join("");
  }

  _caZeileHtml(c) {
    const t = this._caTreffer?.[c.kennung];
    const zeit = caKurz(c.beginn);
    const bis = c.ende && caKurz(c.ende) !== zeit ? ` – ${caKurz(c.ende)}` : "";
    const stellen = (t?.stellen || []).map((s) => `<button class="ca-stelle" data-aktion="oeffnen" data-chat="${esc(c.kennung)}" data-nr="${s.nr}"><span class="ca-stelle-wer">${esc(CA_ROLLE[s.rolle] || s.rolle)}:</span> ${esc(s.ausschnitt)}</button>`).join("");
    return `<div class="ca-eintrag" data-chat-zeile="${esc(c.kennung)}">
      <button class="ca-zeile" data-aktion="oeffnen" data-chat="${esc(c.kennung)}">
        <span class="ca-z-titel">${esc(c.titel || c.kennung)}</span>
        <span class="ca-z-meta">${esc(zeit + bis)} · ${c.anzahl} ${c.anzahl === 1 ? "Eintrag" : "Einträge"}${t ? ` · ${t.anzahl} ${t.anzahl === 1 ? "Treffer" : "Treffer"}` : ""} · ${this._caDriveText(c)}</span>
        ${c.vorschau && !t ? `<span class="ca-z-vorschau">${esc(c.vorschau)}</span>` : ""}
      </button>${stellen}
    </div>`;
  }

  _caEinstellungenHtml() {
    const d = this._caDaten;
    const fehler = (d.chats || []).filter((c) => c.drive?.fehler);
    if (!this._caAdmin()) {
      return `<details class="ca-einst">
      <summary><ha-icon icon="mdi:folder-cog-outline"></ha-icon><span>Ordner in Synology Drive</span><ha-icon class="ca-pfeil" icon="mdi:chevron-down"></ha-icon></summary>
      <div class="ca-einst-inhalt">
        <div>Jetzt: <b>${esc(d.ordner_anzeige || "–")}</b>${d.standard ? " (Standard)" : ""}</div>
        <div class="ca-klein">Darin je Jahr und Monat ein Ordner und je Chat eine Datei „Datum Uhrzeit Titel.md“. Den Ordner ändern und Chats löschen kann nur ein Administrator.</div>
        ${fehler.length ? `<div class="ca-klein fehler">${fehler.length} ${fehler.length === 1 ? "Chat ist" : "Chats sind"} noch nicht in Drive: ${esc(fehler[0].drive.fehler)}</div>` : ""}
      </div>
    </details>`;
    }
    return `<details class="ca-einst">
      <summary><ha-icon icon="mdi:folder-cog-outline"></ha-icon><span>Ordner in Synology Drive</span><ha-icon class="ca-pfeil" icon="mdi:chevron-down"></ha-icon></summary>
      <div class="ca-einst-inhalt">
        <div>Jetzt: <b>${esc(d.ordner_anzeige || "–")}</b>${d.standard ? " (Standard)" : ""}</div>
        <div class="ca-klein">Darin je Jahr und Monat ein Ordner, z. B. „2026/12 Dezember“, und je Chat eine Datei „Datum Uhrzeit Titel.md“. Pfad mit „/“ vorne, so wie die WebDAV-Verbindung ihn sieht (z. B. „/Gemeinsame Dateien/…“) – „Meine Dateien/…“ geht auch. Leer = Standard (${esc(d.standard_anzeige || "")}).</div>
        ${d.webdav ? "" : '<div class="ca-klein fehler">Keine WebDAV-Verbindung im Assistenten eingestellt – ohne sie gibt es keine Kopie in Drive.</div>'}
        <div class="ca-ordnerzeile"><input type="text" name="ca-ordner" placeholder="${esc(d.ordner || "")}" value="${esc(d.standard ? "" : d.ordner || "")}"><button class="ca-knopf" data-aktion="ordner">Speichern</button></div>
        ${fehler.length ? `<div class="ca-klein fehler">${fehler.length} ${fehler.length === 1 ? "Chat ist" : "Chats sind"} noch nicht in Drive: ${esc(fehler[0].drive.fehler)}</div>` : ""}
        <button class="ca-knopf flach" data-aktion="drive-alle"><ha-icon icon="mdi:cloud-upload-outline"></ha-icon>Alle Chats neu nach Drive schreiben</button>
      </div>
    </details>`;
  }

  _caHilfeHtml() {
    const d = this._caDaten;
    const punkte = [
      "<b>Automatisch:</b> Claude schreibt nach jeder Antwort deine Nachricht und die eigene Antwort im vollen Wortlaut hierher – du musst nichts sagen und kannst das Chatfenster danach gleich schließen.",
      "<b>Was drinsteht:</b> der Gesprächstext, also deine Nachrichten und Claudes Antworten. Zwischenschritte (Suchen, Werkzeuge, Rechnungen im Hintergrund) stehen nicht drin – was dabei herauskam, steht in der Antwort. Hinweise (grau) sagen z. B., wenn der Anfang eines Chats nur als Zusammenfassung erhalten ist.",
      `<b>Synology Drive:</b> Je Chat eine Textdatei (Markdown) in „${esc(d?.ordner_anzeige || "")}“, darin je Jahr und Monat ein Ordner. Die Datei wird nach jeder Nachricht aktualisiert; ändert sich der Titel, kommt sie unter dem neuen Namen und die alte weg. ✓ Drive = gesichert, ⏳ = kommt gleich, ⚠ = hat nicht geklappt (der Assistent versucht es alle 15 Minuten wieder). Die Datei lässt sich mit jedem Texteditor öffnen. Den Ordner stellst du unter „Ordner in Synology Drive“ ein.`,
      "<b>Suchen:</b> Das Suchfeld sucht in allen Chats (Titel und Text, Groß-/Kleinschreibung egal). Ein Tipp auf eine Fundstelle öffnet den Chat genau dort; im Chat springen ↑ ↓ von Treffer zu Treffer.",
      "<b>Kopieren und löschen:</b> „Ganzen Chat kopieren“ legt den Text so in die Zwischenablage, wie er in Drive steht – zum Einfügen in einen neuen Chat mit Claude. „Chat löschen“ (nur Administratoren) löscht ihn hier und die Datei in Drive.",
      "<b>Ohne Verbindung:</b> Erreicht Claude Home Assistant gerade nicht, fehlt die Nachricht hier. Claude schickt beim nächsten Mal die fehlenden mit; doppelt wird nichts gespeichert.",
      "<b>Wer es sieht (ab 1.100.1):</b> Alle Benutzer dieses Home Assistant können die Chats lesen, durchsuchen und kopieren. Löschen, den Ordner ändern und „Erneut versuchen“ kann nur ein Administrator – bei allen anderen fehlen diese Knöpfe. In Drive sieht die Chats jeder, der den Ordner öffnen darf.",
    ];
    return `<details class="pebs-hilfe" data-hilfe="chat-archiv"><summary><ha-icon icon="mdi:help-circle-outline"></ha-icon>So funktioniert's<ha-icon class="pebs-hilfe-pfeil" icon="mdi:chevron-down"></ha-icon></summary><ul>${punkte.map((p) => `<li>${p}</li>`).join("")}</ul><div class="ca-klein">Neu in peBs Assistent 1.100 (28.12.2026), ab 1.100.1 für alle Benutzer lesbar.</div></details>`;
  }

  // ---------------------------------------------------------------- Lesen

  _caLesenHtml() {
    const c = this._caChat;
    const d = c.drive || {};
    const spanne = caDatum(c.beginn) + (c.ende && caDatum(c.ende) !== caDatum(c.beginn) ? ` bis ${caDatum(c.ende)}` : "");
    const admin = this._caAdmin();
    const drive = d.fehler
      ? `<span class="fehler">⚠ Noch nicht in Synology Drive: ${esc(d.fehler)}</span>${admin ? ' <button class="ca-knopf klein" data-aktion="drive-einer">Erneut versuchen</button>' : " – der Assistent versucht es alle 15 Minuten wieder."}`
      : d.pfad
        ? `${d.stand === c.geaendert ? "✓" : "⏳"} In Synology Drive: ${esc(d.anzeige || d.pfad)}${d.zeit ? ` · ${esc(caDatum(d.zeit))}` : ""}`
        : "⏳ Wird gleich in Synology Drive gesichert.";
    const frage = this._caFrage && admin ? `<div class="ca-frage">
        <div><b>Chat wirklich löschen?</b> Er verschwindet hier und die Datei in Synology Drive wird gelöscht. Das lässt sich nicht rückgängig machen.</div>
        <div class="ca-knoepfe"><button class="ca-knopf rot" data-aktion="loeschen">Ja, löschen</button><button class="ca-knopf flach" data-aktion="loeschen-nein">Abbrechen</button></div>
      </div>` : "";
    const woerter = caWoerter(this._caSuche);
    const nav = woerter.length ? `<div class="ca-nav" id="ca-nav"><span id="ca-nav-text"></span><button class="ca-rund klein" data-aktion="treffer-zurueck" title="Voriger Treffer"><ha-icon icon="mdi:chevron-up"></ha-icon></button><button class="ca-rund klein" data-aktion="treffer-vor" title="Nächster Treffer"><ha-icon icon="mdi:chevron-down"></ha-icon></button></div>` : "";
    return `<div class="ca-lesen">
      <button class="ca-knopf flach" data-aktion="zurueck"><ha-icon icon="mdi:arrow-left"></ha-icon>Alle Chats</button>
      <div class="ca-l-titel">${esc(c.titel || c.kennung)}</div>
      <div class="ca-l-meta">${esc(spanne)} · ${c.anzahl} ${c.anzahl === 1 ? "Eintrag" : "Einträge"}</div>
      <div class="ca-l-drive">${drive}</div>
      <div class="ca-knoepfe"><button class="ca-knopf" data-aktion="kopieren"><ha-icon icon="mdi:content-copy"></ha-icon>Ganzen Chat kopieren</button>${admin ? '<button class="ca-knopf flach" data-aktion="loeschen-frage"><ha-icon icon="mdi:delete-outline"></ha-icon>Chat löschen …</button>' : ""}</div>
      ${frage}${nav}
      <div class="ca-verlauf">${(c.eintraege || []).map((e, i) => this._caNachrichtHtml(e, i)).join("")}</div>
      <button class="ca-knopf flach" data-aktion="zurueck"><ha-icon icon="mdi:arrow-left"></ha-icon>Alle Chats</button>
    </div>`;
  }

  _caNachrichtHtml(e, i) {
    const rolle = CA_ROLLE[e.rolle] ? e.rolle : "hinweis";
    return `<div class="ca-msg ${rolle}" data-nr="${i}">
      <div class="ca-msg-kopf">${esc(CA_ROLLE[rolle])}${e.zeit ? ` · ${esc(caKurz(e.zeit))}` : ""}</div>
      <div class="ca-text">${caMd(e.text)}</div>
    </div>`;
  }

  _caAnhaengen(alt, neu) {
    const a = alt.eintraege || [];
    const n = neu.eintraege || [];
    if (n.length <= a.length || a.some((e, i) => e.text !== n[i]?.text || e.rolle !== n[i]?.rolle)) return false;
    const verlauf = this.shadowRoot.querySelector(".ca-verlauf");
    if (!verlauf) return false;
    verlauf.insertAdjacentHTML("beforeend", n.slice(a.length).map((e, i) => this._caNachrichtHtml(e, a.length + i)).join(""));
    const meta = this.shadowRoot.querySelector(".ca-l-meta");
    if (meta) meta.textContent = `${caDatum(neu.beginn)}${neu.ende && caDatum(neu.ende) !== caDatum(neu.beginn) ? ` bis ${caDatum(neu.ende)}` : ""} · ${neu.anzahl} ${neu.anzahl === 1 ? "Eintrag" : "Einträge"}`;
    return true;
  }

  _caTrefferMarkieren() {
    this._caMarken = [];
    const woerter = caWoerter(this._caSuche);
    const verlauf = this.shadowRoot.querySelector(".ca-verlauf");
    if (!woerter.length || !verlauf) return;
    const gang = document.createTreeWalker(verlauf, NodeFilter.SHOW_TEXT);
    const knoten = [];
    while (gang.nextNode()) if (gang.currentNode.parentElement?.closest(".ca-text")) knoten.push(gang.currentNode);
    for (const k of knoten) {
      const t = k.nodeValue;
      const n = caNorm(t);
      const stellen = [];
      for (const w of woerter) {
        for (let i = n.indexOf(w); i >= 0; i = n.indexOf(w, i + w.length)) stellen.push([i, i + w.length]);
      }
      if (!stellen.length) continue;
      stellen.sort((x, y) => x[0] - y[0]);
      const frag = document.createDocumentFragment();
      let pos = 0;
      for (const [a, b] of stellen) {
        if (a < pos) continue;
        if (a > pos) frag.append(t.slice(pos, a));
        const m = document.createElement("mark");
        m.className = "ca-mark";
        m.textContent = t.slice(a, b);
        frag.append(m);
        this._caMarken.push(m);
        pos = b;
      }
      if (pos < t.length) frag.append(t.slice(pos));
      k.replaceWith(frag);
    }
    this._caMarkeNr = 0;
    if (this._caZiel !== null) {
      const ab = this._caMarken.findIndex((m) => Number(m.closest(".ca-msg")?.dataset.nr) >= this._caZiel);
      this._caMarkeNr = Math.max(0, ab);
    }
    this._caNavText();
  }

  _caNavText() {
    const el = this.shadowRoot.getElementById("ca-nav-text");
    if (!el) return;
    const n = this._caMarken.length;
    el.textContent = n ? `Treffer ${this._caMarkeNr + 1} von ${n} für „${this._caSuche.trim()}“` : `„${this._caSuche.trim()}“ steht nur im Titel.`;
    this._caMarken.forEach((m, i) => m.classList.toggle("aktuell", i === this._caMarkeNr));
  }

  _caHinRollen() {
    requestAnimationFrame(() => {
      let ziel = null;
      if (this._caMarken.length) ziel = this._caMarken[this._caMarkeNr];
      else if (this._caZiel !== null) ziel = this.shadowRoot.querySelector(`.ca-msg[data-nr="${this._caZiel}"]`);
      PebsPosition.zeigen(ziel || this.shadowRoot.querySelector(".ca-lesen") || this, { ganz: !ziel });
    });
  }

  // ---------------------------------------------------------------- Knöpfe

  async _caKlick(e) {
    const el = e.target?.closest?.("[data-aktion]");
    if (!el || !this.shadowRoot.contains(el)) return;
    const a = el.dataset.aktion;
    if (a === "laden") {
      PebsAktualisieren.anbinden(this.shadowRoot).aktualisieren(el, async () => {
        await this._caLaden(false);
        if (this._caOffen) await this._caOeffnen(this._caOffen, null, true);
        else this._caZeichnen();
        return this._caFehler || true;
      });
      return;
    }
    if (a === "oeffnen") {
      const nr = el.dataset.nr !== undefined ? Number(el.dataset.nr) : null;
      await this._caOeffnen(el.dataset.chat, nr);
      return;
    }
    if (a === "zurueck") {
      this._caOffen = "";
      this._caChat = null;
      this._caFrage = false;
      this._caZeichnen();
      requestAnimationFrame(() => {
        const zeile = this._caListePos && this.shadowRoot.querySelector(`[data-chat-zeile="${CSS.escape(this._caListePos)}"]`);
        PebsPosition.zeigen(zeile || this.shadowRoot.querySelector("ha-card"), { ganz: true });
      });
      return;
    }
    if (a === "treffer-vor" || a === "treffer-zurueck") {
      const n = this._caMarken.length;
      if (!n) return;
      this._caMarkeNr = (this._caMarkeNr + (a === "treffer-vor" ? 1 : n - 1)) % n;
      this._caNavText();
      PebsPosition.zeigen(this._caMarken[this._caMarkeNr]);
      return;
    }
    if (a === "kopieren") {
      const r = await this._hass.callWS({ type: `${DOMAIN}/chat`, chat: this._caOffen, markdown: true }).catch((err) => {
        this._caMeldung(`Nicht kopiert: ${err?.message || err}`, true);
        return null;
      });
      if (!r?.markdown) return;
      const ok = await this._caZwischenablage(r.markdown);
      this._caMeldung(ok ? `Kopiert – ${r.markdown.length.toLocaleString("de-DE")} Zeichen in der Zwischenablage.`
        : "Kopieren hat nicht geklappt – der Browser erlaubt hier keine Zwischenablage. Text in der Datei in Synology Drive öffnen.", !ok);
      return;
    }
    if (a === "loeschen-frage" || a === "loeschen-nein") {
      this._caFrage = a === "loeschen-frage";
      this._caZeichnen();
      return;
    }
    if (a === "loeschen") {
      const r = await this._caDienst({ aktion: "loeschen", chat: this._caOffen });
      if (!r) return;
      if (!r.ok) { this._caMeldung(r.fehler || "Nicht gelöscht.", true); return; }
      this._caOffen = "";
      this._caChat = null;
      this._caFrage = false;
      this._caListePos = "";
      this._caMeldung(r.text || "Gelöscht.");
      await this._caLaden();
      return;
    }
    if (a === "drive-einer" || a === "drive-alle") {
      const r = await this._caDienst({ aktion: "drive", ...(a === "drive-einer" ? { chat: this._caOffen } : {}) });
      if (r) this._caMeldung(r.ok ? r.text || "Wird geschrieben." : r.fehler || "Nicht geklappt.", !r.ok);
      return;
    }
    if (a === "ordner") {
      const feld = this.shadowRoot.querySelector('input[name="ca-ordner"]');
      const r = await this._caDienst({ aktion: "ordner", ordner: feld?.value || "" });
      if (!r) return;
      this._caMeldung(r.ok ? r.text || "Gespeichert." : r.fehler || "Nicht gespeichert.", !r.ok);
      if (r.ok) await this._caLaden();
    }
  }

  async _caZwischenablage(text) {
    try {
      if (navigator.clipboard?.writeText) {
        await navigator.clipboard.writeText(text);
        return true;
      }
    } catch (err) {
      /* weiter mit dem Notweg */
    }
    try {
      const feld = document.createElement("textarea");
      feld.value = text;
      feld.setAttribute("readonly", "");
      feld.style.cssText = "position:fixed;top:0;left:0;opacity:0;";
      document.body.appendChild(feld);
      feld.select();
      const ok = document.execCommand("copy");
      feld.remove();
      return ok;
    } catch (err) {
      return false;
    }
  }

  // ---------------------------------------------------------------- Aussehen

  _caCss() {
    return `
      :host { --ca-akzent: var(--primary-color, #257de0); --ca-rand: var(--divider-color, rgba(127,127,127,.25)); --ca-grau: var(--secondary-text-color, #727272); }
      ha-card { padding: 14px 14px 10px; }
      .ca-titelzeile { display: flex; align-items: center; gap: 8px; }
      .ca-titel { display: flex; align-items: center; gap: 8px; font-size: 1.15rem; font-weight: 600; flex: 1; min-width: 0; }
      .ca-titel ha-icon { color: var(--ca-akzent); }
      .ca-unter, .ca-stand { color: var(--ca-grau); font-size: .85rem; margin-top: 2px; }
      .ca-suchzeile { display: flex; align-items: center; gap: 6px; margin: 10px 0 4px; border: 1px solid var(--ca-rand); border-radius: 10px; padding: 0 8px; background: var(--card-background-color, #fff); }
      .ca-suchzeile ha-icon { color: var(--ca-grau); --mdc-icon-size: 20px; flex: none; }
      .ca-suchzeile input { flex: 1; min-width: 0; border: 0; outline: 0; background: transparent; color: var(--primary-text-color); font: inherit; font-size: 1rem; padding: 10px 2px; }
      button { font: inherit; }
      .ca-rund { all: unset; box-sizing: border-box; display: inline-flex; align-items: center; justify-content: center; width: 38px; height: 38px; border-radius: 50%; cursor: pointer; color: var(--ca-akzent); border: 1px solid var(--ca-rand); flex: none; }
      .ca-rund.klein { width: 32px; height: 32px; }
      .ca-knopf { all: unset; box-sizing: border-box; display: inline-flex; align-items: center; gap: 6px; padding: 7px 14px; min-height: 36px; border-radius: 18px; cursor: pointer; background: var(--ca-akzent); color: var(--text-primary-color, #fff); font-size: .9rem; font-weight: 500; }
      .ca-knopf.flach { background: transparent; color: var(--ca-akzent); border: 1px solid var(--ca-rand); }
      .ca-knopf.rot { background: var(--error-color, #db4437); }
      .ca-knopf.klein { padding: 3px 10px; min-height: 28px; font-size: .82rem; }
      .ca-knopf ha-icon { --mdc-icon-size: 18px; }
      .ca-knoepfe { display: flex; flex-wrap: wrap; gap: 8px; margin: 8px 0; }
      .ca-meldung { margin: 8px 0; padding: 8px 12px; border-radius: 10px; background: color-mix(in srgb, var(--success-color, #43a047) 14%, transparent); }
      .ca-meldung.fehler, .ca-frage { background: color-mix(in srgb, var(--error-color, #db4437) 12%, transparent); }
      .ca-frage { margin: 8px 0; padding: 10px 12px; border-radius: 10px; }
      .fehler { color: var(--error-color, #db4437); }
      .ca-leer { padding: 18px 4px; color: var(--ca-grau); }
      .ca-suchinfo { margin: 8px 2px; color: var(--ca-grau); font-size: .9rem; }
      details.ca-monat, details.ca-einst { border-top: 1px solid var(--ca-rand); }
      details.ca-monat > summary, details.ca-einst > summary { list-style: none; cursor: pointer; display: flex; align-items: center; gap: 8px; padding: 10px 2px; font-weight: 600; }
      details > summary::-webkit-details-marker { display: none; }
      .ca-anzahl { color: var(--ca-grau); font-weight: 400; font-size: .85rem; }
      .ca-pfeil { margin-left: auto; transition: transform .2s; color: var(--ca-grau); }
      details[open] > summary .ca-pfeil, details[open] > summary .pebs-hilfe-pfeil { transform: rotate(180deg); }
      .ca-liste { display: flex; flex-direction: column; gap: 6px; padding-bottom: 10px; }
      .ca-eintrag { border: 1px solid var(--ca-rand); border-radius: 12px; overflow: hidden; }
      .ca-zeile { all: unset; box-sizing: border-box; display: flex; flex-direction: column; gap: 3px; width: 100%; padding: 10px 12px; cursor: pointer; }
      .ca-z-titel { font-weight: 600; overflow-wrap: anywhere; }
      .ca-z-meta { color: var(--ca-grau); font-size: .82rem; }
      .ca-z-vorschau { color: var(--secondary-text-color); font-size: .85rem; overflow: hidden; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; }
      .ca-drive.ok { color: var(--success-color, #43a047); }
      .ca-drive.warte { color: var(--ca-grau); }
      .ca-drive.fehler { color: var(--error-color, #db4437); }
      .ca-stelle { all: unset; box-sizing: border-box; display: block; width: 100%; padding: 7px 12px; border-top: 1px dashed var(--ca-rand); cursor: pointer; font-size: .85rem; line-height: 1.35; overflow-wrap: anywhere; }
      .ca-stelle-wer { color: var(--ca-akzent); font-weight: 600; }
      .ca-einst-inhalt { display: flex; flex-direction: column; gap: 8px; padding: 0 2px 12px; }
      .ca-einst-inhalt ha-icon, details.ca-einst > summary ha-icon:first-child { --mdc-icon-size: 20px; }
      .ca-klein { color: var(--ca-grau); font-size: .82rem; line-height: 1.4; }
      .ca-klein.fehler { color: var(--error-color, #db4437); }
      .ca-ordnerzeile { display: flex; gap: 8px; align-items: center; }
      .ca-ordnerzeile input { flex: 1; min-width: 0; padding: 8px 10px; border-radius: 8px; border: 1px solid var(--ca-rand); background: var(--card-background-color, #fff); color: var(--primary-text-color); font: inherit; }
      details.pebs-hilfe { border: 1px dashed var(--ca-rand); border-radius: 10px; padding: 6px 10px; margin: 10px 0 4px; }
      details.pebs-hilfe > summary { cursor: pointer; list-style: none; display: flex; gap: 6px; align-items: center; color: var(--ca-akzent); font-size: 13px; font-weight: 500; }
      details.pebs-hilfe > summary ha-icon { --mdc-icon-size: 18px; flex: none; }
      details.pebs-hilfe .pebs-hilfe-pfeil { margin-left: auto; transition: transform .2s; }
      details.pebs-hilfe ul { margin: 8px 0 4px; padding-left: 18px; font-size: .88rem; line-height: 1.45; }
      details.pebs-hilfe li { margin-bottom: 6px; }
      .ca-lesen { padding-top: 4px; }
      .ca-l-titel { font-size: 1.2rem; font-weight: 600; margin: 12px 0 2px; overflow-wrap: anywhere; }
      .ca-l-meta, .ca-l-drive { color: var(--ca-grau); font-size: .85rem; margin-top: 2px; overflow-wrap: anywhere; }
      .ca-nav { position: sticky; top: var(--header-height, 0px); z-index: 2; display: flex; align-items: center; gap: 6px; padding: 6px 8px; margin: 6px 0; border-radius: 10px; background: var(--card-background-color, #fff); border: 1px solid var(--ca-rand); font-size: .85rem; }
      .ca-nav span { flex: 1; min-width: 0; }
      .ca-verlauf { display: flex; flex-direction: column; gap: 10px; margin: 10px 0 14px; }
      .ca-msg { max-width: 92%; padding: 8px 12px 10px; border-radius: 14px; line-height: 1.45; overflow-wrap: anywhere; }
      .ca-msg.nutzer { align-self: flex-end; background: color-mix(in srgb, var(--ca-akzent) 14%, transparent); border-bottom-right-radius: 4px; }
      .ca-msg.claude { align-self: flex-start; background: var(--secondary-background-color, rgba(127,127,127,.1)); border-bottom-left-radius: 4px; }
      .ca-msg.hinweis { align-self: center; max-width: 100%; border: 1px dashed var(--ca-rand); color: var(--ca-grau); font-size: .88rem; }
      .ca-msg-kopf { font-size: .78rem; font-weight: 600; color: var(--ca-grau); margin-bottom: 4px; }
      .ca-text p { margin: 0 0 8px; }
      .ca-text p:last-child { margin-bottom: 0; }
      .ca-text ul, .ca-text ol { margin: 4px 0 8px; padding-left: 22px; }
      .ca-text li { margin: 2px 0; }
      .ca-text .ca-h { font-weight: 700; margin: 10px 0 4px; }
      .ca-text blockquote { margin: 4px 0; padding: 2px 10px; border-left: 3px solid var(--ca-rand); color: var(--secondary-text-color); }
      .ca-text code { font-family: var(--code-font-family, monospace); font-size: .86em; padding: 1px 4px; border-radius: 4px; background: rgba(127,127,127,.15); }
      .ca-text pre { overflow-x: auto; padding: 8px 10px; border-radius: 8px; background: rgba(127,127,127,.12); }
      .ca-text pre code { padding: 0; background: none; }
      .ca-text hr { border: 0; border-top: 1px solid var(--ca-rand); margin: 10px 0; }
      .ca-text a { color: var(--ca-akzent); }
      .ca-tab { overflow-x: auto; margin: 6px 0; }
      .ca-tab table { border-collapse: collapse; font-size: .86rem; }
      .ca-tab th, .ca-tab td { border: 1px solid var(--ca-rand); padding: 4px 8px; text-align: left; vertical-align: top; }
      mark.ca-mark { background: color-mix(in srgb, #ffc107 55%, transparent); color: inherit; border-radius: 3px; padding: 0 1px; }
      mark.ca-mark.aktuell { background: #ff9800; color: #000; }
    `;
  }
}

if (!customElements.get("pebs-assistent-karte")) {
  customElements.define("pebs-assistent-karte", PebsAssistentKarte);
  window.customCards = window.customCards || [];
  window.customCards.push({ type: "pebs-assistent-karte", name: "peBs Assistent", description: "Dokumente hochladen, von Claude auswerten lassen und sehen, was zu tun ist", preview: false });
  console.info(`%c peBs Assistent ${VERSION} `, "background:#257de0;color:#fff;border-radius:3px");
}
if (!customElements.get("pebs-zahlungen-karte")) {
  customElements.define("pebs-zahlungen-karte", PebsZahlungenKarte);
  window.customCards = window.customCards || [];
  window.customCards.push({ type: "pebs-zahlungen-karte", name: "peBs Zahlungen", description: "Alles, was zu überweisen ist – abhaken, mit den Kontoauszügen abgleichen und archivieren", preview: false });
}
if (!customElements.get("pebs-chat-archiv-karte")) {
  customElements.define("pebs-chat-archiv-karte", PebsChatArchivKarte);
  window.customCards = window.customCards || [];
  window.customCards.push({ type: "pebs-chat-archiv-karte", name: "peBs Claude Chat-Archiv", description: "Alle Chats mit Claude im Wortlaut – suchen, lesen, kopieren; Kopie je Chat in Synology Drive", preview: false });
}
