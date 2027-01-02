/* peBs Paperless-Ordnung – Karte (kommt seit 1.105.0 mit dem peBs Assistenten, vorher mit peBs Strom & Wasser)
 * custom:pebs-paperless-ordnung-karte
 * - Im eigenen Tab: nur ansehen – Zahlen, was gerade in Arbeit ist und die Liste der Importe. Hier gibt es bewusst
 *   nichts zu entscheiden (Wunsch des Nutzers vom 29.12.2026).
 * - Mit teil: "aufgaben" (so baut die Karte des Assistenten sie in „Zu tun“ › „Paperless aufräumen“ ein): die Fragen,
 *   die Claude nicht selbst klären konnte, dazu Zurückgestelltes und Erledigtes.
 * Daten: Dienst pebs_assistent.ordnung_daten; Regeln, was Frage ist und was läuft: ordnung_ablauf.py.
 */

const VERSION = "1.125.0";
const DOMAIN = "pebs_assistent";
const HERKUNFT = "Paperless-Ordnung";
const ASSISTENT = "pebs_assistent";
// Paperless aufräumen lassen (ab 1.15.0): was Claude je Befund erledigt – Rückfrage vor dem Start
const PL_FRAGE = {
  tags: (n) => `Claude vergibt ${n} Dokument${n === 1 ? "" : "en"} passende Tags – nur vorhandene, es kommt nur etwas dazu. Neue Tags schlägt Claude nur vor; die legst du hier mit „Übernehmen“ an.`,
  korrespondent: (n) => `Claude ordnet ${n} Dokument${n === 1 ? "" : "en"} den Absender zu – vorhandene Korrespondenten zuerst, neue nur bei eindeutigem Absender (mit Zuweisung „Automatisch“). Nichts wird überschrieben; eigene Fotos oder Notizen ohne Absender schlägt Claude zum „So lassen“ vor.`,
  dokumenttyp: (n) => `Claude ordnet ${n} Dokument${n === 1 ? "" : "en"} einen vorhandenen Dokumenttyp zu. Nichts wird überschrieben; neue Typen schlägt Claude nur vor.`,
  titel: (n) => `Claude gibt ${n} Dokument${n === 1 ? "" : "en"} einen sprechenden Titel (Absender, Art, Zeitraum).`,
  datum: (n) => `Claude liest bei ${n} Dokument${n === 1 ? "" : "en"} das Ausstellungsdatum aus dem Text und trägt es ein, wenn es eindeutig ist.`,
  posteingang: (n) => `Claude ergänzt bei ${n} Dokument${n === 1 ? "" : "en"} im Posteingang, was fehlt (Korrespondent, Typ, Tags, Titel). Vorhandenes bleibt; danach nimmt Home Assistant sie von selbst aus dem Posteingang.`,
  doppel: (n) => `Claude vergleicht ${n} Gruppe${n === 1 ? "" : "n"} möglicher Doppel am Inhalt und schlägt vor, welches Dokument bleibt. Gelöscht wird erst, wenn du hier „Übernehmen“ drückst.`,
};
const PL_OFFEN = ["geplant", "faellig", "laeuft"];
// Von Hand zuordnen (ab 1.16.0, Dokumenttypen ab 1.17.0): Befund-Aktion → was die Karte selbst zuordnen lässt
// (pebs_assistent.paperless_auftrag mit aktion zuordnen, ab peBs Assistent 1.44.0). feld = Feld im Dienst, namen = Liste
// aus pebs_assistent.paperless_liste (namen: true); akk/dem für die Texte („einen …“, „… zuordnen“).
const PL_HAND = {
  korrespondent: { wort: "Korrespondent", akk: "Korrespondenten", dem: "dem Korrespondenten", mehrzahl: "Korrespondenten", feld: "korrespondent", namen: "korrespondenten", icon: "mdi:account-arrow-right-outline" },
  dokumenttyp: { wort: "Dokumenttyp", akk: "Dokumenttyp", dem: "dem Dokumenttyp", mehrzahl: "Dokumenttypen", feld: "dokumenttyp", namen: "dokumenttypen", icon: "mdi:file-document-edit-outline" },
};
// Namen vergleichen wie der Assistent (logik._norm) – und für die Suche zusätzlich ohne Umlaute
const plNorm = (s) => String(s ?? "").toLowerCase().replace(/[^a-z0-9äöüß]+/g, " ").trim();
const plFalt = (s) => plNorm(s).replace(/ä/g, "ae").replace(/ö/g, "oe").replace(/ü/g, "ue").replace(/ß/g, "ss");
// Treffer für die Suche: gleich, beginnt so, Wortanfang, enthält, ohne Leerzeichen, alle Wörter – dann die meisten Dokumente
const plSuchen = (liste, text) => {
  const q = plFalt(text);
  if (!q) return [];
  const qk = q.replace(/ /g, "");
  const woerter = q.split(" ");
  const bewertet = [];
  for (const x of liste || []) {
    const n = plFalt(x.name);
    let rang = -1;
    if (n === q) rang = 0;
    else if (n.startsWith(q)) rang = 1;
    else if (` ${n}`.includes(` ${q}`)) rang = 2;
    else if (n.includes(q)) rang = 3;
    else if (qk.length >= 3 && n.replace(/ /g, "").includes(qk)) rang = 4;
    else if (woerter.length > 1 && woerter.every((w) => n.includes(w))) rang = 5;
    if (rang >= 0) bewertet.push([rang, x]);
  }
  return bewertet.sort((a, b) => a[0] - b[0] || (b[1].anzahl || 0) - (a[1].anzahl || 0) || String(a[1].name).localeCompare(String(b[1].name), "de")).map((e) => e[1]);
};
// Auftragstexte aus peBs Assistent (paperless_regeln.AUFGABEN) → so heißen sie, wenn alles erledigt ist (ab 1.32.1).
// „Tags vergeben“ und „Sprechende Titel vergeben“ passen für beides.
// Zeile mit ✓/✗ je Dokument (Posteingang ab 1.33.0, fertige Aufträge ab 1.34.0); gut: true | false | null (läuft) | "info"
const E_PUNKT = (gut, text) => (gut === "info" ? `<li class="info"><ha-icon icon="mdi:information-outline"></ha-icon><span>${text}</span></li>` : `<li class="${gut === null ? "offen" : gut ? "gut" : "fehlt"}"><ha-icon icon="${gut === null ? "mdi:progress-clock" : gut ? "mdi:check" : "mdi:close"}"></ha-icon><span>${text}</span></li>`);
// Tags ohne inhaltliche Aussage (wie ordnung.STATUS_TAGS, dazu der Posteingangs-Tag)
const E_STATUS_TAGS = ["_neu", "_todo", "ha-import", "bezahlt"];
// Belege, die bewusst nicht in peBs Einkäufe gehen (logik.EINKAUF_ANLEITUNG im Assistenten) – leer = müsste dort sein
const keinEinkauf = (d) => {
  const text = `${(d.tags || []).join(" ")} ${d.titel}`;
  // ab 1.35.0 zählt jeder Beleg als Einkauf – ältere kommen erst mit „Ältere Kassenzettel nachholen“ dorthin
  return /restaurant|imbiss|caf[eé]|gasth(aus|of)|pizzeria|tanken|tankquittung|tankbeleg|quittung/i.test(text) && !/kassen(bon|zettel)/i.test(`${d.typ} ${d.titel}`)
    ? "Noch nicht in Einkäufe: vor der neuen Regel „jeder Beleg zählt“ gelesen – in Einkäufe über „nachholen“ dazunehmen" : "";
};
const PL_FERTIG = { "Posteingang abarbeiten": "Posteingang abgearbeitet", "Korrespondenten zuordnen": "Korrespondenten zugeordnet", "Dokumenttypen zuordnen": "Dokumenttypen zugeordnet", "Ausstellungsdatum prüfen": "Ausstellungsdatum geprüft", "Mögliche Doppel prüfen": "Mögliche Doppel geprüft" };
const BEFUND_NAMEN = { ordnung_posteingang: "Dokumente im Posteingang", ordnung_unplausibel: "Unplausibles Ausstellungsdatum", ordnung_dateiname: "Titel sieht aus wie ein Dateiname", ordnung_doppelt: "Mögliche Doppel", ordnung_ohne_typ: "Ohne Dokumenttyp", ordnung_ohne_korr: "Ohne Korrespondent", ordnung_ohne_tag: "Ohne Tag" };
const STATUS_SENSOR = "sensor.pebs_assistent_in_arbeit";

// Feste Farbe je Sache (Farbe folgt der Bedeutung, nie dem Rang)
const FARBEN = {
  hell: ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"],
  dunkel: ["#338ced", "#e76624", "#00a888", "#d28e05", "#e24d8b", "#0aac23", "#9887ef", "#eb6263"],
};
const F = { strom: 0, gas: 1, wasser: 2, pv: 3, wallbox: 4, einspeisung: 5, wp: 6, steuer: 7 };
const STATUS_FARBE = { hoch: "#dc3c3d", mittel: "#f18a59", niedrig: "#2f8fd8", info: "#8a8a8a", gut: "#0aac23" };
const SCHWERE_TEXT = { hoch: "Wichtig", mittel: "Prüfen", niedrig: "Tipp", info: "Info" };
const SCHWERE_ICON = { hoch: "mdi:alert-circle", mittel: "mdi:alert", niedrig: "mdi:lightbulb-on-outline", info: "mdi:information-outline" };
// Hinweise abhaken (ab 1.26.0) – dieselben Zustände wie „Zu tun“ im peBs Assistenten, gleich in den peBs-Karten mit
// Hinweisen. Abgeschlossen sind erledigt und die drei ohne Tun (nichts zu tun, nein – mache ich nicht, ignoriert);
// „später“ stellt einen Hinweis bis zu einem Tag zurück.
const AUFGABE_STATUS = [["offen", "offen"], ["zu_pruefen", "zu prüfen"], ["zu_klaeren", "zu klären"], ["wartet", "wartet auf Antwort"], ["erledigt", "erledigt"], ["hat_sich_erledigt", "nichts zu tun"], ["abgelehnt", "nein – mache ich nicht"], ["ignoriert", "ignoriert"], ["falsch", "stimmt nicht"]];
const STATUS_NAME = { ...Object.fromEntries(AUFGABE_STATUS), spaeter: "später" };
const STATUS_ABSCHLUSS = ["erledigt", "hat_sich_erledigt", "abgelehnt", "ignoriert", "falsch"];
const STATUS_OHNE_TUN = { hat_sich_erledigt: "mdi:minus-circle-outline", abgelehnt: "mdi:close-circle-outline", ignoriert: "mdi:cancel", falsch: "mdi:alert-remove-outline" };
const tagIso = (d) => new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
const tagPlus = (n) => { const d = new Date(); d.setHours(12, 0, 0, 0); d.setDate(d.getDate() + n); return tagIso(d); };
const monatPlus = (n) => {
  const d = new Date(); d.setHours(12, 0, 0, 0);
  const t = d.getDate(); d.setDate(1); d.setMonth(d.getMonth() + n);
  d.setDate(Math.min(t, new Date(d.getFullYear(), d.getMonth() + 1, 0).getDate()));
  return tagIso(d);
};
const tagText = (iso) => new Date(`${String(iso).slice(0, 10)}T12:00:00`).toLocaleDateString("de-DE", { weekday: "short", day: "2-digit", month: "2-digit", year: String(iso).slice(0, 4) === String(new Date().getFullYear()) ? undefined : "2-digit" });
const SPAETER_WAHL = [["Morgen", () => tagPlus(1)], ["In 3 Tagen", () => tagPlus(3)], ["In 1 Woche", () => tagPlus(7)], ["In 2 Wochen", () => tagPlus(14)], ["In 1 Monat", () => monatPlus(1)]];
// Auswahl an jedem Hinweis: was noch zu tun ist (mit „später …“), darunter die Abschlüsse – wie im Assistenten
const EIGENE_ANTWORTEN = new Set();
const stEsc = (t) => String(t == null ? "" : t).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
// eigene Antworten (ab 1.117): Wert „eigen:<Text>“, gesammelt aus den Hinweisen, die eine tragen
const statusWahl = (st, spaeter = "", eigen = "") => {
  if (eigen) EIGENE_ANTWORTEN.add(String(eigen));
  const eigene = [...EIGENE_ANTWORTEN].sort((a, b) => a.localeCompare(b, "de")).map((t) => [`eigen:${t}`, t]);
  const wahl = eigen ? `eigen:${eigen}` : st;
  return [
    ["noch zu tun", [...AUFGABE_STATUS.filter(([k]) => !STATUS_ABSCHLUSS.includes(k)), ["spaeter", st === "spaeter" && spaeter ? `später – ab ${tagText(spaeter)}` : "später …"]]],
    ["abschließen", AUFGABE_STATUS.filter(([k]) => STATUS_ABSCHLUSS.includes(k))],
    ...(eigene.length ? [["eigene Antworten", eigene]] : []),
  ].map(([titel, liste]) => `<optgroup label="${titel}">${liste.map(([k, n]) => `<option value="${stEsc(k)}" ${k === wahl ? "selected" : ""}>${stEsc(n)}</option>`).join("")}</optgroup>`).join("");
};

const fmtEur = new Intl.NumberFormat("de-DE", { style: "currency", currency: "EUR" });
const fmtEur0 = new Intl.NumberFormat("de-DE", { style: "currency", currency: "EUR", maximumFractionDigits: 0 });
const fmtZahl = (x, n = 2) => new Intl.NumberFormat("de-DE", { maximumFractionDigits: n }).format(x);
const leer = (x) => x === null || x === undefined || Number.isNaN(x);
const eur = (x) => (leer(x) ? "–" : fmtEur.format(x));
const eur0 = (x) => (leer(x) ? "–" : fmtEur0.format(x));
const ct = (x) => (leer(x) ? "–" : `${fmtZahl(x, 2)} ct`);
const datum = (iso) => {
  if (!iso) return "–";
  const t = String(iso).slice(0, 10).split("-");
  return t.length === 3 ? `${t[2]}.${t[1]}.${t[0]}` : String(iso);
};
const monat = (ym) => { const [j, m] = String(ym).split("-"); return `${["Jan", "Feb", "Mär", "Apr", "Mai", "Jun", "Jul", "Aug", "Sep", "Okt", "Nov", "Dez"][Number(m) - 1] || m} ${String(j).slice(2)}`; };
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
/* Ab 1.122.0: Dokument aus Paperless in der gemeinsamen Ansicht (Ansehen, Zoomen, Drucken) statt im neuen Fenster */
const ansehenMerkmal = (id, titel, link) => (Number(id) > 0 ? ` data-pebs-ansehen="${esc(JSON.stringify({ paperless_id: Number(id), titel: titel || `Paperless #${id}`, link }))}"` : "");
// Was du früher zur selben Sache geantwortet hast (lernen.py)
const wissenHtml = (x) => (x?.wissen?.satz ? `<p class="pebs-wissen"><ha-icon icon="mdi:school-outline"></ha-icon><span>${esc(x.wissen.satz)}</span></p>` : "");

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

// ------------------------------------------------------------------ Auf- und Zuklappen (gleich in allen peBs-Karten)
// Jeder aufklappbare Bereich (<details>) zeigt rechts in seiner Überschrift einen Doppelpfeil als Markierung: nach unten =
// lässt sich aufklappen, nach oben = ist offen. Die ganze Zeile der Überschrift reagiert auf Tipp und Klick, ein Tipp auf
// eine offene Überschrift klappt den Bereich wieder zu. Ist ein Bereich offen, steht an seinem Ende die Zeile „Zuklappen“
// mit Doppelpfeil nach oben – auch sie reagiert auf ganzer Breite. Danach rollt die Überschrift wieder ins Bild, falls sie
// nach oben hinausgeschoben war. Am Aufbau der Karte ändert sich nichts: Pfeil und Zeile unten sind reine Gestaltung
// (::after), der Tipp auf die Zeile unten wird an der Wurzel abgefangen; die Karte erfährt das Zuklappen wie gewohnt über
// „toggle“. Ausnehmen: <details data-pebs-klapp="aus"> (z. B. Menüs, die nur wie ein Aufklapp-Bereich gebaut sind).
// Bereiche mit eigenem Verfahren (die Karte merkt sich selbst, was offen ist, und zeichnet neu; ab 02.01.2027): In die Zeile
// oben kommt ${PebsKlappen.kopf(offen)} – Doppelpfeil rechts, mit kopf(offen, true) steht davor „aufklappen“ bzw.
// „zuklappen“, mit kopf(offen, false, true) sitzt der Pfeil oben (der aufgeklappte Inhalt steckt in derselben Zeile). Ans
// Ende des offenen Bereichs kommt ${PebsKlappen.fuss(`data-aktion="…"`)} mit genau den data-Angaben der Zeile oben: eine
// Zeile über die ganze Breite, die dasselbe auslöst; danach rollt die Zeile oben wieder ins Bild. Ein kleiner Knopf oder Link,
// der darunter etwas aufklappt, bekommt ${PebsKlappen.kopfKlein(offen)}: kleiner Doppelpfeil hinter dem Text.
// Einbinden: PebsKlappen.anbinden(shadowRoot) – auch für Fenster mit eigener Wurzel; mehrfaches Anbinden schadet nicht.
class PebsKlappen {
  static anbinden(wurzel) {
    if (!wurzel) return null;
    let k = PebsKlappen.gebunden.get(wurzel);
    if (!k) {
      k = new PebsKlappen(wurzel);
      PebsKlappen.gebunden.set(wurzel, k);
    }
    return k;
  }

  constructor(wurzel) {
    this.wurzel = wurzel;
    try {
      const blatt = new CSSStyleSheet();
      blatt.replaceSync(PebsKlappen.stil());
      wurzel.adoptedStyleSheets = [...(wurzel.adoptedStyleSheets || []), blatt];
    } catch (e) {
      return; // ältere Browser oder Tests ohne echtes DOM: ohne Pfeil und ohne Zeile unten
    }
    if (typeof wurzel.addEventListener !== "function") return;
    wurzel.addEventListener("click", (e) => this.klick(e));
    wurzel.addEventListener("click", (e) => this.fussKlick(e), true);
    wurzel.addEventListener("keydown", (e) => {
      if (e.defaultPrevented || (e.key !== "Enter" && e.key !== " ") || !e.target?.classList?.contains("pebs-klapp-fuss")) return;
      e.preventDefault();
      e.target.click();
    });
  }

  // Angaben für die Zeile oben eines Bereichs mit eigenem Verfahren
  static kopf(auf, wort = false, innen = false) {
    return ` data-pebs-kopf="${auf ? "auf" : "zu"}"${wort ? " data-pebs-wort" : ""}${innen ? " data-pebs-innen" : ""}`;
  }

  // kleiner Doppelpfeil hinter einem Knopf oder Link, der darunter etwas aufklappt
  static kopfKlein(auf) {
    return ` data-pebs-auf="${auf ? "auf" : "zu"}"`;
  }

  // Zeile „Zuklappen“ unten; angaben = dieselben data-Angaben wie in der Zeile oben
  static fuss(angaben, text = "Zuklappen") {
    return `<div class="pebs-klapp-fuss" role="button" tabindex="0" ${angaben}>${text}</div>`;
  }

  // Tipp auf „Zuklappen“ unten: Die Karte klappt selbst zu (gleiche data-Angaben) – hier rollt nur die Zeile oben ins Bild
  fussKlick(e) {
    const f = e.target?.closest?.(".pebs-klapp-fuss");
    if (!f || typeof requestAnimationFrame !== "function") return;
    const daten = [...f.attributes].filter((a) => a.name.startsWith("data-") && !/^data-pebs-(kopf|auf|wort|innen|weiter)$/.test(a.name));
    if (!daten.length) return;
    const passt = (el) => daten.every((a) => el.getAttribute(a.name) === a.value);
    const wahl = daten.map((a) => `[${a.name}]`).join("");
    const zeigen = (rest) => {
      const kopf = [...this.wurzel.querySelectorAll(`[data-pebs-kopf]${wahl}, [data-pebs-auf]${wahl}`)].find(passt);
      if (kopf && (kopf.getAttribute("data-pebs-kopf") || kopf.getAttribute("data-pebs-auf")) === "zu") {
        if (typeof PebsPosition !== "undefined" && PebsPosition.zeigen) return PebsPosition.zeigen(kopf);
        const r = kopf.getBoundingClientRect();
        const hoehe = window.innerHeight || document.documentElement.clientHeight;
        if (r.top < 64 || r.top > hoehe - 40) kopf.scrollIntoView({ block: "center", behavior: "auto" });
      } else if (rest) setTimeout(() => zeigen(rest - 1), 120);
    };
    requestAnimationFrame(() => requestAnimationFrame(() => zeigen(5)));
  }

  // Ein Klick, der den Bereich selbst trifft (nicht seinen Inhalt), und zwar in der Zeile ganz unten
  klick(e) {
    const d = e.target;
    if (!d || d.localName !== "details" || !d.open || d.getAttribute("data-pebs-klapp") === "aus") return;
    if (!PebsKlappen.inZeileUnten(d, e.clientY)) return;
    e.preventDefault();
    d.open = false;
    const kopf = d.querySelector(":scope > summary") || d;
    const zeigen = () => {
      const r = kopf.getBoundingClientRect();
      const hoehe = window.innerHeight || document.documentElement.clientHeight;
      if (r.top < 64 || r.bottom > hoehe) kopf.scrollIntoView({ block: "center", behavior: "auto" });
    };
    if (typeof requestAnimationFrame === "function") requestAnimationFrame(zeigen);
    else zeigen();
  }

  static inZeileUnten(d, y) {
    const r = d.getBoundingClientRect();
    let hoehe = 40, rand = 0;
    try {
      const zeile = getComputedStyle(d, "::after"), eigen = getComputedStyle(d);
      const px = (v) => parseFloat(v) || 0;
      hoehe = (px(zeile.height) || 20) + px(zeile.paddingTop) + px(zeile.paddingBottom) + px(zeile.borderTopWidth);
      rand = px(eigen.paddingBottom) + px(eigen.borderBottomWidth);
    } catch (e) {
      /* dann mit den üblichen Maßen */
    }
    return y >= r.bottom - rand - hoehe - 1 && y <= r.bottom;
  }

  static pfeil(pfad) {
    const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path fill="#8a8a8a" d="${pfad}"/></svg>`;
    return `url("data:image/svg+xml,${encodeURIComponent(svg)}")`;
  }

  static stil() {
    const K = `details:not([data-pebs-klapp="aus"])`;
    const runter = PebsKlappen.pfeil("M16.59,5.59L18,7L12,13L6,7L7.41,5.59L12,10.17L16.59,5.59M16.59,11.59L18,13L12,19L6,13L7.41,11.59L12,16.17L16.59,11.59Z");
    const hoch = PebsKlappen.pfeil("M7.41,18.41L6,17L12,11L18,17L16.59,18.41L12,13.83L7.41,18.41M7.41,12.41L6,11L12,5L18,11L16.59,12.41L12,7.83L7.41,12.41Z");
    return `
      ${K} > summary { cursor: pointer; list-style: none; position: relative; box-sizing: border-box; padding-right: 30px;
        min-height: 28px; -webkit-tap-highlight-color: transparent; }
      ${K} > summary::-webkit-details-marker { display: none; }
      ${K} > summary::marker { content: ""; }
      ${K} > summary::after { content: ""; position: absolute; right: 4px; top: 50%; width: 22px; height: 22px;
        margin: -11px 0 0; padding: 0; border: 0; transform: none; background: ${runter} center / 22px 22px no-repeat; }
      ${K}[open] > summary::after { background-image: ${hoch}; }
      ${K}[open]::after { content: "Zuklappen"; display: block; box-sizing: content-box; height: 20px; line-height: 20px;
        margin: 8px 0 0; padding: 10px 30px 10px 4px; border-top: 1px solid var(--divider-color, rgba(127, 127, 127, 0.3));
        color: var(--secondary-text-color, #727272); font-size: 13px; font-weight: 400; text-align: left; cursor: pointer;
        background: ${hoch} right 4px center / 22px 22px no-repeat; -webkit-tap-highlight-color: transparent; }
      [data-pebs-kopf] { position: relative; box-sizing: border-box; cursor: pointer; padding-right: 34px !important;
        -webkit-tap-highlight-color: transparent; }
      [data-pebs-kopf][data-pebs-innen] { padding-right: 0 !important; }
      [data-pebs-kopf]::after { content: ""; position: absolute; right: 6px; top: 50%; width: 22px; height: 22px; margin: -11px 0 0;
        padding: 0; border: 0; transform: none; background: #8a8a8a; pointer-events: none;
        -webkit-mask: ${runter} center / 22px 22px no-repeat; mask: ${runter} center / 22px 22px no-repeat; }
      [data-pebs-kopf="auf"]::after { -webkit-mask-image: ${hoch}; mask-image: ${hoch}; }
      [data-pebs-kopf][data-pebs-innen]::after { top: 10px; margin: 0; }
      [data-pebs-kopf][data-pebs-wort] { padding-right: 112px !important; }
      [data-pebs-kopf][data-pebs-wort]::before { content: "aufklappen"; position: absolute; right: 31px; top: 50%; height: 20px;
        margin: -10px 0 0; line-height: 20px; font-size: 12px; font-weight: 600; color: var(--primary-color, #03a9f4);
        white-space: nowrap; pointer-events: none; }
      [data-pebs-kopf="auf"][data-pebs-wort]::before { content: "zuklappen"; }
      [data-pebs-kopf][data-pebs-wort]::after { background: var(--primary-color, #03a9f4); }
      [data-pebs-auf]::after { content: ""; display: inline-block; flex: none; width: 16px; height: 16px; margin: 0 -2px 0 4px; padding: 0;
        border: 0; vertical-align: -3px; background: currentColor; -webkit-mask: ${runter} center / 16px 16px no-repeat;
        mask: ${runter} center / 16px 16px no-repeat; }
      [data-pebs-auf="auf"]::after { -webkit-mask-image: ${hoch}; mask-image: ${hoch}; }
      :is(.kpi, .kachel)[data-pebs-auf] { position: relative; }
      :is(.kpi, .kachel)[data-pebs-auf]::after { position: absolute; top: 7px; right: 8px; margin: 0; background: #8a8a8a; }
      .pebs-klapp-fuss { display: block; box-sizing: border-box; width: 100%; margin: 8px 0 2px; padding: 8px 34px 8px 10px;
        min-height: 36px; line-height: 20px; border: 0; border-radius: 8px; font-size: 13px; font-weight: 600; text-align: left;
        color: var(--secondary-text-color, #727272); cursor: pointer; user-select: none; -webkit-user-select: none;
        background: ${hoch} right 6px center / 22px 22px no-repeat rgba(127, 127, 127, 0.14);
        -webkit-tap-highlight-color: transparent; }
      @media (max-width: 480px) {
        [data-pebs-kopf][data-pebs-wort] { padding-right: 34px !important; }
        [data-pebs-kopf][data-pebs-wort]::before { display: none; }
      }
    `;
  }
}
PebsKlappen.gebunden = new WeakMap();
// ------------------------------------------------------------------ Ende „Auf- und Zuklappen“

// ------------------------------------------------------------------ Fragezeichen und Zahnrad (gleich in allen peBs-Karten)
// Über der Karte steht rechts außen eine schmale Zeile mit zwei Zeichen: Fragezeichen = Erklärungen (grün umrandet),
// Zahnrad = Einstellungen (blau umrandet). Nur die Zeichen öffnen (nicht die Zeile, kein Pfeil nach unten); der Bereich
// geht direkt darunter auf und schiebt die Karte nach unten. Oben und unten hat er je eine Zeile in der Rahmenfarbe mit
// Pfeil nach oben, die auf ganzer Breite schließt. Die Erklärungen sind nach Abschnitten gegliedert (Balken über die
// ganze Breite): „Zu den Einstellungen“ (nur solange sie offen sind), „Zum Reiter …“ (nur der gerade offene), „Allgemein“.
// Muster: peBs FRITZ!Box-Infos 1.14.0 (Wünsche des Nutzers vom 30.12.2026); Stand des Bausteins: 30.12.2026.
//
// Einbinden (Karten, die alles neu zeichnen – shadowRoot.innerHTML = …):
//   direkt nach dem Zeichnen, vor dem Anbinden der Klicks:
//     PebsLeiste.zeichnen(this, { hilfe: () => [[titel, html], …], einst: () => html, geaendert: bool, neu: () => this._render() });
//   hilfe  – Abschnitte der Erklärungen; leere fallen weg. Fehlt hilfe, gibt es kein Fragezeichen.
//   einst  – eigene Einstellungen der Karte als HTML (wird in den blauen Bereich gesetzt). Fehlt einst, zeigt die Karte
//            das Zahnrad nur, wenn „peBs Menü-Zahlen“ Schalter für sie hat (es fragt dann pebsEinstellungenPlatz() ab).
//   einstHilfe – Erklärung zu den Einstellungen (HTML), steht bei offenen Einstellungen als erster Abschnitt.
//   geaendert – oranger Punkt am Zahnrad (nicht gespeicherte Änderungen).
//   schonen – true: Erklärungen und Einstellungen nur bei Änderung neu setzen, die Einstellungen nie, während darin
//            getippt wird (für Karten, die nur Teile neu zeichnen und ihre Klicks an der Wurzel abfangen).
//   neu    – zeichnet die Karte neu, wenn ein Bereich auf- oder zugeht. Fehlt neu (Karten, die ihr Gerüst nur einmal bauen),
//            zeichnet nur der Baustein seine Zeile und Bereiche neu.
//   In der Karte außerdem: pebsEinstellungenPlatz() { return PebsLeiste.platz(this); }
// Der Baustein hält seine Zeile und die beiden Bereiche in einem eigenen Knoten und setzt ihn nach jedem Zeichnen wieder
// an den Anfang – so überleben die Schalter von „peBs Menü-Zahlen“ das Neuzeichnen. Offen/zu merkt er sich selbst:
// PebsLeiste.offen(karte, "einst" | "hilfe") und PebsLeiste.oeffnen(karte, name, auf = true, zeichnen = true).
class PebsLeiste {
  static stand(karte) {
    return (karte._pl ||= { hilfe: false, einst: false, mz: 0, knoten: null, opt: {}, gebunden: false });
  }

  static offen(karte, name) { return !!PebsLeiste.stand(karte)[name === "hilfe" ? "hilfe" : "einst"]; }

  static oeffnen(karte, name, auf = true, zeichnen = true) {
    const p = PebsLeiste.stand(karte), n = name === "hilfe" ? "hilfe" : "einst";
    if (p[n] === !!auf) return;
    p[n] = !!auf;
    if (!zeichnen) return;
    if (typeof p.opt.neu === "function") p.opt.neu(); else PebsLeiste.zeichnen(karte, p.opt); // ohne „neu“ zeichnet nur der Baustein neu
  }

  // Für „peBs Menü-Zahlen“ (ab 2.14.0): Platz für seine Schalter, solange die Einstellungen offen sind
  static platz(karte) {
    const p = PebsLeiste.stand(karte), neu = !PebsLeiste.mzDa(p);
    p.mz = Date.now();
    if (neu && p.knoten) PebsLeiste.leiste(karte); // jetzt ist bekannt, dass es Schalter gibt: Zahnrad zeigen
    return p.einst && p.knoten ? p.knoten.querySelector("#pl-mz") : null;
  }

  static mzDa(p) { return Date.now() - p.mz < 20000; }

  static esc(s) { return String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c])); }

  static bauen(karte) {
    const p = PebsLeiste.stand(karte);
    if (p.knoten) return p.knoten;
    const k = p.knoten = document.createElement("div");
    k.id = "pl";
    const zu = (name, icon, text) => `<div id="pl-${name}" class="pl pl-${name}" hidden><button type="button" class="pl-zu" data-pl="${name}-zu" title="${text} schließen"><ha-icon icon="${icon}"></ha-icon><span>${text}</span><i class="pl-version"></i><b>▴</b></button><div id="pl-${name}-inhalt" class="pl-inhalt"></div>${name === "einst" ? `<div id="pl-mz" class="pl-inhalt pl-mz"></div>` : ""}<button type="button" class="pl-zu unten" data-pl="${name}-zu" data-unten="1" title="${text} schließen"><b>▴</b>${text} schließen</button></div>`;
    k.innerHTML = `<style>${PebsLeiste.stil()}</style><div id="pl-leiste"></div>${zu("hilfe", "mdi:help-circle-outline", "Erklärungen")}${zu("einst", "mdi:cog-outline", "Einstellungen")}`;
    return k;
  }

  static binden(karte) {
    const p = PebsLeiste.stand(karte), w = karte.shadowRoot;
    if (p.gebunden || !w || typeof w.addEventListener !== "function") return;
    p.gebunden = true;
    w.addEventListener("click", (ev) => {
      const el = (ev.composedPath?.() || []).find((x) => x?.dataset?.pl);
      if (!el || !p.knoten?.contains(el)) return;
      ev.stopPropagation();
      const a = el.dataset.pl;
      if (a === "hilfe") PebsLeiste.oeffnen(karte, "hilfe", !p.hilfe);
      else if (a === "einst") PebsLeiste.oeffnen(karte, "einst", !p.einst);
      else if (a === "hilfe-zu" || a === "einst-zu") {
        PebsLeiste.oeffnen(karte, a.startsWith("hilfe") ? "hilfe" : "einst", false);
        // unten geschlossen: die Zeile mit den Zeichen wieder ins Bild holen (nur so weit wie nötig)
        if (el.dataset.unten) {
          const z = p.knoten.querySelector("#pl-leiste");
          if (typeof PebsPosition !== "undefined" && PebsPosition.zeigen) PebsPosition.zeigen(z);
        }
      }
    }, true);
  }

  static leiste(karte) {
    const p = PebsLeiste.stand(karte), o = p.opt, ziel = p.knoten.querySelector("#pl-leiste");
    const mitHilfe = typeof o.hilfe === "function", mitEinst = typeof o.einst === "function" || PebsLeiste.mzDa(p);
    if (!mitEinst && p.einst) p.einst = false;
    const html = !mitHilfe && !mitEinst ? "" : `<div class="pl-leiste">${mitHilfe ? `<button type="button" class="pl-knopf pl-k-hilfe${p.hilfe ? " an" : ""}" data-pl="hilfe" aria-expanded="${p.hilfe}" aria-label="Erklärungen" title="Erklärungen zu dem, was gerade offen ist"><ha-icon icon="mdi:help-circle-outline"></ha-icon></button>` : ""}${mitEinst ? `<button type="button" class="pl-knopf pl-k-einst${p.einst ? " an" : ""}" data-pl="einst" aria-expanded="${p.einst}" aria-label="Einstellungen" title="Einstellungen${o.geaendert ? " – nicht gespeicherte Änderungen" : ""}"><ha-icon icon="mdi:cog-outline"></ha-icon>${o.geaendert ? `<span class="pl-punkt">•</span>` : ""}</button>` : ""}</div>`;
    if (p.leisteHtml !== html) { ziel.innerHTML = html; p.leisteHtml = html; }
  }

  static zeichnen(karte, opt = {}) {
    const w = karte.shadowRoot;
    if (!w || typeof document === "undefined" || typeof w.insertBefore !== "function") return; // Tests ohne echtes DOM: ohne Zeile
    const p = PebsLeiste.stand(karte);
    p.opt = opt;
    const k = PebsLeiste.bauen(karte);
    PebsLeiste.binden(karte);
    if (w.firstChild !== k) w.insertBefore(k, w.firstChild);
    // Versionsnummer der Karte rechts in der Kopfzeile beider Bereiche (opt.version), statt unten in den Erklärungen
    k.querySelectorAll(".pl-version").forEach((v) => { const nr = opt.version || karte.pebsVersion; const s = nr ? `Version ${nr}` : ""; if (v.textContent !== s) v.textContent = s; });
    PebsLeiste.leiste(karte);
    const teil = (titel, html) => (html ? `<div class="pl-teil"><div class="pl-titel">${titel}</div>${html}</div>` : "");
    const hilfe = k.querySelector("#pl-hilfe"), einst = k.querySelector("#pl-einst");
    // zuerst die Einstellungen: Ihre Erklärung („Zu den Einstellungen“) kann dabei erst entstehen
    einst.hidden = !p.einst;
    const eigen = p.einst && typeof opt.einst === "function" ? opt.einst() || "" : "";
    const ziel = k.querySelector("#pl-einst-inhalt");
    // schonen: Bereich nur bei Änderung neu setzen und nie, während darin getippt wird (Karten, die nur Teile neu zeichnen)
    const aktiv = w.activeElement, tippt = opt.schonen && aktiv && ziel.contains(aktiv) && /^(INPUT|TEXTAREA|SELECT)$/.test(aktiv.tagName);
    if (!(opt.schonen && (tippt || p.einstHtml === eigen))) { ziel.innerHTML = eigen; p.einstHtml = eigen; }
    ziel.hidden = !eigen;
    const hilfeAuf = p.hilfe && typeof opt.hilfe === "function";
    hilfe.hidden = !hilfeAuf;
    const hilfeHtml = hilfeAuf
      ? (p.einst && opt.einstHilfe ? teil("Zu den Einstellungen", typeof opt.einstHilfe === "function" ? opt.einstHilfe() : opt.einstHilfe) : "")
        + (opt.hilfe() || []).filter(Boolean).map(([t, h]) => teil(t, h)).join("")
      : "";
    // schonen: Aufgeklapptes bleibt offen, solange sich der Text nicht ändert
    if (!(opt.schonen && p.hilfeHtml === hilfeHtml)) { k.querySelector("#pl-hilfe-inhalt").innerHTML = hilfeHtml; p.hilfeHtml = hilfeHtml; }
  }

  static stil() {
    const grund = "var(--card-background-color, var(--ha-card-background, #fff))";
    return `
      #pl { display: block; color: var(--primary-text-color); font-size: 14px; }
      .pl-leiste { display: flex; justify-content: flex-end; align-items: center; gap: 2px; min-height: 32px; padding: 0 8px; }
      .pl-knopf { position: relative; flex: none; display: flex; align-items: center; justify-content: center; width: 40px; height: 32px; padding: 0; border: 0; border-radius: 8px; background: none; color: var(--secondary-text-color); cursor: pointer; --mdc-icon-size: 20px; }
      .pl-knopf:hover, .pl-knopf:focus-visible { color: var(--primary-color); background: color-mix(in srgb, var(--primary-color) 10%, transparent); outline: none; }
      .pl-knopf.pl-k-einst.an { color: #1976d2; } .pl-knopf.pl-k-hilfe.an { color: var(--success-color, #43a047); }
      .pl-punkt { position: absolute; top: -2px; right: 4px; font-size: 20px; line-height: 1; color: var(--accent-color, #ff9800); }
      .pl { --pl-farbe: #1976d2; --pl-grund: color-mix(in srgb, var(--primary-text-color) 7%, ${grund}); --pl-kopf: color-mix(in srgb, var(--primary-text-color) 28%, ${grund});
        margin: 0 8px 8px; border: 2px solid var(--pl-farbe); border-radius: 12px; overflow: hidden; background: var(--pl-grund); color: var(--primary-text-color); }
      .pl[hidden], .pl-inhalt[hidden] { display: none; }
      .pl-hilfe { --pl-farbe: var(--success-color, #43a047); --pl-grund: color-mix(in srgb, var(--success-color, #43a047) 9%, ${grund}); --pl-kopf: color-mix(in srgb, var(--success-color, #43a047) 46%, ${grund}); }
      .pl-zu { display: flex; align-items: center; gap: 8px; width: 100%; min-height: 26px; margin: 0; padding: 2px 12px; border: 0; border-radius: 0; background: var(--pl-farbe); font: inherit; font-size: 13px; font-weight: 600; color: #fff; cursor: pointer; text-align: left; --mdc-icon-size: 16px; }
      .pl-zu span { flex: 1; min-width: 0; } .pl-zu .pl-version { flex: none; font-style: normal; font-weight: 400; font-size: 12px; opacity: .9; } .pl-zu b { flex: none; font-size: 13px; padding: 0 6px; }
      .pl-zu.unten { justify-content: center; font-weight: 500; } .pl-zu.unten b { padding: 0 6px 0 0; }
      .pl-inhalt { padding: 6px 12px 8px; } .pl-mz:empty { display: none; } .pl-inhalt:not([hidden]) + .pl-mz { border-top: 1px solid var(--divider-color); }
      .pl-titel { margin: 10px -12px 4px; padding: 6px 12px; background: var(--pl-kopf); font-size: 12px; font-weight: 700; text-transform: uppercase; letter-spacing: .04em; color: var(--primary-text-color); }
      .pl-hilfe .pl-inhalt { padding-top: 0; } .pl-hilfe .pl-teil:first-child > .pl-titel { margin-top: 0; }
      .pl-einst #pl-einst-inhalt h3, .pl-einst #pl-einst-inhalt h4 { margin: 14px -12px 8px; padding: 6px 12px; background: var(--pl-kopf); font-size: 13.5px; font-weight: 700; display: flex; align-items: center; gap: 6px; }
      .pl-einst #pl-einst-inhalt > :first-child > h4:first-child, .pl-einst #pl-einst-inhalt > h4:first-child { margin-top: -6px; }
      /* Einstellungen, die die Karte bisher als eigenen Kasten (.einst) in sich zeigte: ohne dessen Rahmen */
      #pl .pl-einst .einst { border: 0; border-radius: 0; padding: 0; margin: 0; background: none; }
      /* Einstellungen, die die Karte bisher als Fenster (.dialog) zeigte: hier ohne Kasten, Schatten und feste Breite */
      #pl .pl-einst .dialog { position: static; width: auto; max-width: none; max-height: none; margin: 0; padding: 0; border: 0; border-radius: 0; box-shadow: none; background: none; overflow: visible; transform: none; animation: none; }
      /* … oder als Kasten in der Kopfzeile (.panel.settings mit eigener Überschrift .p-title) */
      #pl .pl-einst .panel { max-width: none; margin: 0; padding: 0; border: 0; border-radius: 0; box-shadow: none; background: none; }
      #pl .pl-einst .panel > .p-title:first-child { display: none; }
      /* Erklärungen als Zeilen – gleich, wie die Karte ihre zugeklappten Erklärungen baut (details.pebs-hilfe, .hilfe, .erkl …) */
      #pl .pl-hilfe details { margin: 0; padding: 0; border: 0; border-radius: 0; background: none; box-shadow: none; }
      #pl .pl-hilfe details + details { border-top: 1px solid color-mix(in srgb, var(--pl-farbe) 18%, transparent); }
      #pl .pl-hilfe details > summary { display: flex; align-items: center; gap: 6px; margin: 0; padding: 8px 0; font-size: 14px; font-weight: 400; color: var(--primary-text-color); cursor: pointer; list-style: none; }
      #pl .pl-hilfe details > summary::-webkit-details-marker { display: none; }
      #pl .pl-hilfe details > summary ha-icon { --mdc-icon-size: 18px; flex: none; color: var(--secondary-text-color); transform: none; }
      #pl .pl-hilfe details > summary .pebs-hilfe-pfeil, #pl .pl-hilfe details > summary .pfeil, #pl .pl-hilfe details > summary ha-icon[icon^="mdi:chevron"] { display: none; }
      #pl .pl-hilfe details > :not(summary) { font-size: 13.5px; line-height: 1.45; color: var(--primary-text-color); }
      #pl .pl-hilfe details ul { margin: 0; padding-left: 18px; display: flex; flex-direction: column; gap: 5px; }
      #pl .pl-hilfe details p { margin: 6px 0 0; }
      /* Aufklappbare Zeilen hinterlegt: zugeklappt grau, aufgeklappt oben und unten in der Farbe des Bereichs (hellgrün bzw. hellblau) */
      .pl { --pl-zeile: color-mix(in srgb, var(--primary-text-color) 9%, var(--pl-grund)); --pl-zeile-offen: color-mix(in srgb, var(--pl-farbe) 26%, var(--pl-grund)); }
      #pl .pl details > summary { background-color: var(--pl-zeile); }
      #pl .pl details[open] > summary, #pl .pl details[open]::after { background-color: var(--pl-zeile-offen); }
      #pl .pl details[open]::after { border-top: 0; color: var(--primary-text-color); }
      #pl .pl-hilfe details > summary { margin: 0 -12px; padding: 4px 42px 4px 12px; min-height: 0; }
      #pl .pl-hilfe details > summary::after { right: 12px; }
      #pl .pl-hilfe details[open]::after { margin: 10px -12px 0; padding: 2px 42px 2px 12px; background-position: right 12px center; }
      #pl .pl-einst details[open]::after { padding-top: 2px; padding-bottom: 2px; }
      /* Keine feinen Trennlinien zwischen den Abschnitten der Einstellungen: Die Überschriften-Balken trennen schon */
      #pl .pl-einst #pl-einst-inhalt section { border-top: 0; border-bottom: 0; margin: 0; padding: 0; }
      /* Kein Leerraum vor den Überschriften-Balken: oben direkt unter der Kopfzeile, dazwischen nur 6 px Luft zum Inhalt davor */
      #pl .pl-einst .pl-inhalt { padding-top: 0; }
      #pl .pl-einst #pl-einst-inhalt h3, #pl .pl-einst #pl-einst-inhalt h4 { margin-top: 6px; }
      #pl .pl-einst #pl-einst-inhalt > :first-child > h3:first-child, #pl .pl-einst #pl-einst-inhalt > :first-child > h4:first-child, #pl .pl-einst #pl-einst-inhalt > h3:first-child, #pl .pl-einst #pl-einst-inhalt > h4:first-child { margin-top: 0; }
      #pl .pl-einst #pl-einst-inhalt section > :last-child { margin-bottom: 0; }
      #pl .pl-einst #pl-einst-inhalt hr { display: none; }
      #pl .pl-hilfe details > :not(summary) { margin-top: 8px; }
      @media print { #pl { display: none; } }
    `;
  }
}
// ------------------------------------------------------------------ Ende „Fragezeichen und Zahnrad“

// ─── Auswahl als helles Feld mit Liste (gemeinsamer Baustein „PebsAuswahl“, Fassung 2 vom 1.1.2027) ───────────────────────────
// Wunsch des Nutzers (1.1.2027): Auswahlfelder sollen überall aussehen wie „Gerätekategorie“ in peBs Geräteverwaltung –
// helles Feld mit dem jetzigen Wert und Pfeil, antippen klappt darunter die Liste auf (ab 9 Einträgen mit Suchfeld).
// Gleich in allen peBs-Karten; Änderungen in allen Karten mitziehen.
// Einbinden: PebsAuswahl.anbinden(shadowRoot, "select.st-wahl") – das <select> bleibt im HTML der Karte (und in den
// Tests) unverändert; der Baustein blendet es aus, setzt beim Antippen einer Zeile seinen Wert und löst „change“ aus,
// die Karte merkt also nichts. Nach dem Neuzeichnen der Karte wird eine offene Liste wieder geöffnet.
// Fassung 2: (a) auch für <input list="…"> (Feld mit Vorschlägen): die Vorschläge stehen als Liste da, ein neuer Text
// wird über das Suchfeld angelegt („… neu anlegen“), der Baustein setzt den Wert und löst „input“ und „change“ aus
// (data-pebs-aw-neu="aus": nur Vorhandenes). (b) <select data-pebs-aw-neu>: Neues über das Suchfeld – der Baustein hängt
// eine <option> mit dem Text an und wählt sie; der Wert des Attributs nennt eine Option, die dann nicht gezeigt wird
// (z. B. „Neuer Grund …“). (c) Felder ohne st-wahl füllen die Zeile (pebs-aw-feld); data-pebs-aw-schmal: nur so breit
// wie der Text.
class PebsAuswahl {
  static anbinden(wurzel, auswahl = "select[data-pebs-auswahl]") {
    if (!wurzel || typeof wurzel.querySelectorAll !== "function" || typeof document === "undefined") return null;
    if (!wurzel.__pebsAuswahl) wurzel.__pebsAuswahl = new PebsAuswahl(wurzel, auswahl);
    return wurzel.__pebsAuswahl;
  }

  constructor(wurzel, auswahl) {
    this.wurzel = wurzel;
    this.auswahl = auswahl;
    this.offen = null; // { key, text, rollen }
    this.geplant = false;
    const an = (art, f) => { if (typeof wurzel.addEventListener === "function") wurzel.addEventListener(art, f, true); };
    an("click", (e) => this.klick(e));
    an("input", (e) => this.tippen(e));
    an("keydown", (e) => this.taste(e));
    if (typeof MutationObserver === "function") new MutationObserver(() => this.planen()).observe(wurzel, { childList: true, subtree: true });
    this.planen();
  }

  planen() {
    if (this.geplant) return;
    this.geplant = true;
    Promise.resolve().then(() => { this.geplant = false; try { this.pruefen(); } catch (e) { /* die Karte bleibt bedienbar */ } });
  }

  stil() {
    const w = this.wurzel;
    if (w.querySelector && w.querySelector("style[data-pebs-auswahl]")) return;
    const s = document.createElement("style");
    s.setAttribute("data-pebs-auswahl", "");
    s.textContent = PebsAuswahl.CSS;
    w.appendChild(s);
  }

  schluessel(sel, nr) {
    const teile = [...sel.attributes].filter((a) => a.name.startsWith("data-") && !["data-vorher", "data-spaeter", "data-pebs-aw", "data-pebs-x"].includes(a.name)).map((a) => `${a.name}=${a.value}`);
    return `${teile.join("|") || sel.name || sel.className.replace(/\s*pebs-aw-quelle/, "").replace(/\bst-(?!wahl)\S+/g, "").trim()}#${nr}`;
  }

  istFeld(sel) { return sel.tagName === "INPUT"; }

  // Einträge der Quelle: [{ gruppe }] und [{ wert, text, an, aus }]
  eintraege(sel) {
    if (this.istFeld(sel)) {
      const id = sel.getAttribute("list");
      const dl = id ? [...this.wurzel.querySelectorAll("datalist")].find((d) => d.id === id) : null;
      const werte = dl ? [...dl.querySelectorAll("option")].map((o) => o.value).filter(Boolean) : [];
      if (sel.value && !werte.some((w) => w.toLowerCase() === sel.value.toLowerCase())) werte.push(sel.value);
      const leer = sel.value && !sel.required ? [{ wert: "", text: (sel.getAttribute("placeholder") || "").trim() || "– kein Eintrag –", an: false }] : [];
      return [...leer, ...[...new Set(werte)].map((w) => ({ wert: w, text: w, an: w === sel.value }))];
    }
    const weg = sel.hasAttribute("data-pebs-aw-neu") ? sel.getAttribute("data-pebs-aw-neu") : null;
    const aus = [];
    const eine = (o) => { if (!o.hidden && !(weg && o.value === weg)) aus.push({ wert: o.value, text: o.textContent, an: o.selected, aus: o.disabled }); };
    for (const kind of sel.children) {
      if (kind.tagName === "OPTGROUP") { aus.push({ gruppe: kind.label }); [...kind.children].forEach(eine); } else if (kind.tagName === "OPTION") eine(kind);
    }
    return aus;
  }

  neuErlaubt(sel) { return this.istFeld(sel) ? sel.getAttribute("data-pebs-aw-neu") !== "aus" && !sel.readOnly : sel.hasAttribute("data-pebs-aw-neu"); }

  text(sel) {
    if (this.istFeld(sel)) return sel.value;
    const o = sel.options && sel.options[sel.selectedIndex];
    return o ? o.textContent : "";
  }

  pruefen() {
    const w = this.wurzel;
    const alle = [...w.querySelectorAll(this.auswahl)];
    if (!alle.length) { this.offen = null; return; }
    this.stil();
    const zahl = new Map();
    for (const sel of alle) {
      const roh = this.schluessel(sel, 0);
      const nr = zahl.get(roh) || 0;
      zahl.set(roh, nr + 1);
      const key = this.schluessel(sel, nr);
      let k = sel.nextElementSibling;
      if (!k || !k.classList || !k.classList.contains("pebs-aw-knopf")) {
        k = document.createElement("button");
        k.type = "button";
        k.innerHTML = `<span></span><ha-icon icon="mdi:chevron-down"></ha-icon>`;
        sel.classList.add("pebs-aw-quelle");
        sel.after(k);
      }
      const feld = !sel.classList.contains("st-wahl");
      const klassen = `pebs-aw-knopf ${feld ? (sel.hasAttribute("data-pebs-aw-schmal") ? "pebs-aw-schmal" : "pebs-aw-feld") : ""} ${[...sel.classList].filter((c) => /^st-/.test(c) && c !== "st-wahl").join(" ")}`.replace(/\s+/g, " ").trim();
      if (k.className !== klassen) k.className = klassen;
      if (k.dataset.pebsAw !== key) k.dataset.pebsAw = key;
      if (sel.dataset.pebsAw !== key) sel.dataset.pebsAw = key;
      const t = this.text(sel);
      const zeigen = t || (this.istFeld(sel) ? (sel.getAttribute("placeholder") || "").trim() || "Auswählen …" : "");
      if (k.firstElementChild.textContent !== zeigen) k.firstElementChild.textContent = zeigen;
      if (k.firstElementChild.classList.contains("pebs-aw-leer") !== !t) k.firstElementChild.classList.toggle("pebs-aw-leer", !t);
      const titel = sel.getAttribute("aria-label") || sel.title || "Auswahl";
      if (k.title !== (sel.title || "")) k.title = sel.title || "";
      if (k.getAttribute("aria-label") !== `${titel}: ${t}`) k.setAttribute("aria-label", `${titel}: ${t}`);
      if (k.disabled !== !!sel.disabled) k.disabled = !!sel.disabled;
      const auf = !!this.offen && this.offen.key === key;
      if (k.getAttribute("aria-expanded") !== String(auf)) {
        k.setAttribute("aria-expanded", String(auf));
        k.lastElementChild.setAttribute("icon", `mdi:chevron-${auf ? "up" : "down"}`);
      }
      const box = k.nextElementSibling && k.nextElementSibling.classList && k.nextElementSibling.classList.contains("pebs-aw-box") ? k.nextElementSibling : null;
      if (auf && !box) this.kasten(sel, k);
      if (!auf && box) box.remove();
    }
    if (this.offen && !alle.some((s) => s.dataset.pebsAw === this.offen.key)) this.offen = null;
  }

  zeilen(sel, text) {
    const esc = (s) => String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
    const klein = String(text || "").trim().toLowerCase();
    const alle = this.eintraege(sel);
    let html = "";
    let kopf = "";
    for (const o of alle) {
      if (o.gruppe !== undefined) { kopf = `<div class="pebs-aw-gruppe">${esc(o.gruppe)}</div>`; continue; }
      if (klein && !o.text.toLowerCase().includes(klein)) continue;
      html += `${kopf}<button type="button" class="pebs-aw-zeile${o.an ? " an" : ""}" data-wert="${esc(o.wert)}"${o.aus ? " disabled" : ""}>${esc(o.text)}</button>`;
      kopf = "";
    }
    const neu = String(text || "").trim().replace(/\s+/g, " ");
    if (neu && this.neuErlaubt(sel) && !alle.some((o) => o.gruppe === undefined && o.wert !== "" && o.text.trim().toLowerCase() === klein)) html += `<button type="button" class="pebs-aw-zeile pebs-aw-neu" data-wert="${esc(neu)}" data-neu="1">„${esc(neu)}“ neu anlegen</button>`;
    if (!html && this.istFeld(sel) && !klein) return `<div class="pebs-aw-gruppe">noch nichts vorhanden – oben eintippen</div>`;
    return html || `<div class="pebs-aw-gruppe">nichts gefunden</div>`;
  }

  kasten(sel, k) {
    const o = this.offen;
    const box = document.createElement("div");
    box.className = "pebs-aw-box";
    box.dataset.pebsAwBox = o.key;
    const neu = this.neuErlaubt(sel);
    const viele = neu || this.eintraege(sel).length > 8;
    box.innerHTML = `${viele ? `<input type="search" class="pebs-aw-suche" maxlength="${Number(sel.getAttribute("maxlength")) || 80}" placeholder="${neu ? "Suchen oder neu …" : "Suchen …"}" aria-label="${neu ? "In der Liste suchen oder neu eingeben" : "In der Liste suchen"}" autocomplete="off">` : ""}<div class="pebs-aw-liste"></div>`;
    const liste = box.lastElementChild;
    if (viele) box.firstElementChild.value = o.text || "";
    liste.innerHTML = this.zeilen(sel, o.text);
    k.after(box);
    if (o.rollen) liste.scrollTop = o.rollen;
    liste.addEventListener("scroll", () => { if (this.offen) this.offen.rollen = liste.scrollTop; }, { passive: true });
    if (o.fokus && viele) { try { box.firstElementChild.focus({ preventScroll: true }); } catch (e) { /* ohne Fokus weiter */ } }
  }

  quelle(el) {
    const key = el && el.dataset && (el.dataset.pebsAw || (el.closest(".pebs-aw-box") || {}).dataset?.pebsAwBox);
    return key ? [...this.wurzel.querySelectorAll(this.auswahl)].find((s) => s.dataset.pebsAw === key) : null;
  }

  ziel(e) {
    const weg = typeof e.composedPath === "function" ? e.composedPath() : [e.target];
    for (const el of weg) {
      if (el === this.wurzel) break;
      if (el && el.classList && (el.classList.contains("pebs-aw-knopf") || el.classList.contains("pebs-aw-zeile") || el.classList.contains("pebs-aw-box"))) return el;
    }
    return null;
  }

  klick(e) {
    const el = this.ziel(e);
    if (!el) return;
    e.stopPropagation();
    if (el.classList.contains("pebs-aw-box")) return; // Suchfeld und Zwischenraum: nichts weiter
    e.preventDefault();
    if (el.classList.contains("pebs-aw-knopf")) {
      if (el.disabled) return;
      const key = el.dataset.pebsAw;
      this.offen = this.offen && this.offen.key === key ? null : { key, text: "", rollen: 0 };
      this.pruefen();
      const box = this.offen && el.nextElementSibling;
      if (box && typeof PebsPosition !== "undefined" && typeof PebsPosition.zeigen === "function") { try { PebsPosition.zeigen(box, { ganz: true }); } catch (x) { /* bleibt, wo es ist */ } }
      return;
    }
    const sel = this.quelle(el);
    if (!sel || el.disabled) return;
    this.waehlen(sel, el.dataset.wert);
  }

  waehlen(sel, wert) {
    const anders = sel.value !== wert;
    this.offen = null;
    if (!this.istFeld(sel) && ![...sel.options].some((o) => o.value === wert)) { // neu angelegt
      const o = document.createElement("option");
      o.value = wert;
      o.textContent = wert;
      o.setAttribute("data-pebs-aw-eigen", ""); // die Karte erkennt daran: eben neu angelegt
      sel.appendChild(o);
    }
    sel.value = wert;
    this.pruefen();
    if (anders && this.istFeld(sel)) sel.dispatchEvent(new Event("input", { bubbles: true }));
    if (anders) sel.dispatchEvent(new Event("change", { bubbles: true }));
    this.planen();
  }

  tippen(e) {
    const feld = e.target && e.target.classList && e.target.classList.contains("pebs-aw-suche") ? e.target : (typeof e.composedPath === "function" ? e.composedPath()[0] : null);
    if (!feld || !feld.classList || !feld.classList.contains("pebs-aw-suche") || !this.offen) return;
    e.stopPropagation();
    const sel = this.quelle(feld);
    if (!sel) return;
    this.offen.text = feld.value;
    this.offen.fokus = true;
    this.offen.rollen = 0;
    feld.nextElementSibling.innerHTML = this.zeilen(sel, feld.value);
  }

  taste(e) {
    const feld = typeof e.composedPath === "function" ? e.composedPath()[0] : e.target;
    if (!feld || !feld.classList || !feld.classList.contains("pebs-aw-suche") || !this.offen) return;
    if (e.key === "Escape") { e.stopPropagation(); this.offen = null; this.pruefen(); return; }
    if (e.key !== "Enter") return;
    e.preventDefault();
    e.stopPropagation();
    const z = feld.nextElementSibling.querySelectorAll("button.pebs-aw-zeile:not([disabled])");
    const sel = this.quelle(feld);
    if (z.length === 1 && sel) this.waehlen(sel, z[0].dataset.wert);
  }
}
PebsAuswahl.CSS = `
  select.pebs-aw-quelle, input.pebs-aw-quelle { display:none !important; }
  button.pebs-aw-knopf.pebs-aw-feld { display:flex; width:100%; justify-content:space-between; min-height:36px; font-size:inherit; }
  button.pebs-aw-knopf.pebs-aw-schmal { font-size:inherit; min-height:36px; }
  button.pebs-aw-knopf > span.pebs-aw-leer { color:var(--secondary-text-color, #727272); }
  button.pebs-aw-zeile.pebs-aw-neu { color:var(--primary-color, #257de0); font-weight:600; }
  button.pebs-aw-knopf { display:inline-flex; align-items:center; gap:6px; max-width:100%; min-height:30px; box-sizing:border-box; margin:0; font:inherit; font-size:.86rem; line-height:1.2; font-weight:400; text-align:left; padding:5px 8px 5px 10px; border-radius:10px; border:1px solid var(--divider-color, rgba(127,127,127,.35)); background:var(--card-background-color, #fff); color:var(--primary-text-color, #212121); cursor:pointer; }
  button.pebs-aw-knopf > span { min-width:0; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
  button.pebs-aw-knopf ha-icon { --mdc-icon-size:18px; flex:none; color:var(--secondary-text-color, #727272); }
  button.pebs-aw-knopf[disabled] { opacity:.55; cursor:default; }
  button.pebs-aw-knopf:focus-visible, button.pebs-aw-zeile:focus-visible { outline:2px solid var(--primary-color, #257de0); outline-offset:1px; }
  button.pebs-aw-knopf.st-zu_pruefen > span { color: color-mix(in srgb, var(--warning-color, #ffa600) 70%, var(--primary-text-color, #212121)); font-weight:600; }
  button.pebs-aw-knopf.st-zu_klaeren > span { color: color-mix(in srgb, #e65100 75%, var(--primary-text-color, #212121)); font-weight:600; }
  button.pebs-aw-knopf.st-wartet > span, button.pebs-aw-knopf.st-spaeter > span { color: var(--primary-color, #257de0); font-weight:600; }
  button.pebs-aw-knopf.st-erledigt > span { color: var(--success-color, #43a047); }
  .pebs-aw-box { flex:1 1 100%; width:100%; box-sizing:border-box; border:1px solid var(--divider-color, rgba(127,127,127,.35)); border-radius:12px; padding:8px 10px; margin:6px 0; background:var(--secondary-background-color, rgba(127,127,127,.04)); color:var(--primary-text-color, #212121); font-size:.86rem; font-weight:400; font-style:normal; text-align:left; white-space:normal; cursor:default; }
  input.pebs-aw-suche { display:block; width:100%; box-sizing:border-box; font:inherit; font-size:.88rem; padding:7px 9px; margin:0 0 6px; border-radius:10px; border:1px solid var(--divider-color, rgba(127,127,127,.35)); background:var(--card-background-color, #fff); color:var(--primary-text-color, #212121); }
  .pebs-aw-liste { max-height:min(70vh, 560px); overflow-y:auto; overscroll-behavior:contain; }
  button.pebs-aw-zeile { display:block; width:100%; box-sizing:border-box; margin:0; text-align:left; font:inherit; color:inherit; background:none; border:0; border-top:1px solid var(--divider-color, rgba(127,127,127,.35)); border-radius:0; padding:9px 8px; cursor:pointer; overflow-wrap:anywhere; }
  button.pebs-aw-zeile:first-child, .pebs-aw-gruppe + button.pebs-aw-zeile { border-top:0; }
  button.pebs-aw-zeile.an { background:rgba(37,125,224,.12); }
  button.pebs-aw-zeile:hover { background:rgba(127,127,127,.12); }
  button.pebs-aw-zeile[disabled] { opacity:.5; cursor:default; }
  .pebs-aw-gruppe { font-size:.72rem; letter-spacing:.04em; text-transform:uppercase; color:var(--secondary-text-color, #727272); padding:8px 8px 3px; }
`;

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
// Buchungen an Ort und Stelle (ab 02.01.2027, statt Sprung in die Kontoauszüge): PebsVerbund.buchungen(karte, id, filter,
// text) gibt eine Zeile „Buchungen: <text>“ zurück, die beim Antippen die Buchungen aus peBs Kontoauszüge darunter zeigt –
// filter wie im Dienst „buchungen“ (suche, ids, vertraege …). Fehlt peBs Kontoauszüge, fehlt die Zeile.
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
    const kopf = `<div class="pebs-vb-kopf" data-pebs-vb-auf="${k}"${PebsKlappen.kopf(auf, true)} role="button" tabindex="0" title="${auf ? "Zuklappen" : "Alles zeigen, was die anderen peBs-Integrationen dazu wissen"}">`
      + `<ha-icon icon="mdi:link-variant"></ha-icon><span><b>Dazu in anderen Integrationen:</b> ${esc(d.kurz || `${d.anzahl} Treffer`)}</span></div>`;
    return kopf + erledigt + (auf ? `<div class="pebs-vb-inhalt">${PebsVerbund.voll(k)}</div>${PebsKlappen.fuss(`data-pebs-vb-auf="${k}"`)}` : "");
  }

  // Zeile „Buchungen“, die sich an Ort und Stelle öffnet
  static buchungen(karte, id, filter, text = "") {
    if (!karte?._hass?.services?.pebs_kontoauszuege?.buchungen || !filter) return "";
    const k = `b${PebsVerbund.schluessel({ herkunft: "buchungen", id: `${id}|${JSON.stringify(filter)}` })}`;
    const alt = PebsVerbund.listen.get(k) || {};
    PebsVerbund.listen.set(k, { ...alt, filter, text, zeigen: alt.zeigen || 25 });
    PebsVerbund.binden(karte);
    return `<div class="pebs-vb pebs-vb-b" data-pebs-vb="${k}">${PebsVerbund.buchZeile(k)}</div>`;
  }

  static buchZeile(k) {
    const esc = PebsVerbund.esc;
    const e = PebsVerbund.listen.get(k);
    if (!e) return "";
    const auf = PebsVerbund.offen.has(k);
    const kopf = `<div class="pebs-vb-kopf" data-pebs-vb-auf="${k}"${PebsKlappen.kopf(auf, true)} role="button" tabindex="0" aria-expanded="${auf}"><ha-icon icon="mdi:bank-outline"></ha-icon><span><b>Buchungen:</b> ${esc(e.text || "aus den Kontoauszügen")}</span></div>`;
    if (!auf) return kopf;
    const r = e.r;
    const eur = (v) => `${Number(v || 0).toLocaleString("de-DE", { minimumFractionDigits: 2, maximumFractionDigits: 2 })} €`;
    const tag = (s) => String(s || "").slice(0, 10).split("-").reverse().join(".");
    const liste = (r && r.buchungen) || [];
    const innen = e.fehler ? `<div class="pebs-vb-klein">${esc(e.fehler)}</div>` : !r ? `<div class="pebs-vb-klein">Buchungen werden geladen …</div>`
      : liste.map((b) => {
        const fund = b.zweck_fund || {};
        return `<div class="pebs-vb-buchung"><div class="pebs-vb-btitel"><b>${esc(b.name_eigen || b.gegenpartei || "Buchung")}</b><b class="${b.betrag < 0 ? "minus" : "plus"}">${eur(b.betrag)}</b></div>`
          + `<div class="pebs-vb-klein">${tag(b.datum)} · ${esc(b.konto || "")} · ${esc(b.kategorie || "")}${b.umbuchung ? " · Umbuchung, zählt nicht mit" : ""}</div>`
          + `<div>${b.betrag > 0 ? "Absender" : "Empfänger"}: <b>${esc(b.empfaenger || b.gegenpartei || "nicht angegeben")}</b></div>`
          + (fund.text ? `<div class="pebs-vb-zweck">${esc(fund.text)}</div>` : "")
          + (b.zweck ? `<div class="${fund.text ? "pebs-vb-klein" : "pebs-vb-zweck"}">${esc(b.zweck)}</div>` : fund.text ? "" : `<div class="minus">Kein Verwendungszweck angegeben</div>`)
          + (b.notiz ? `<div class="pebs-vb-klein">Notiz: ${esc(b.notiz)}</div>` : "") + "</div>";
      }).join("") || `<div class="pebs-vb-klein">Keine passende Buchung in den Kontoauszügen gefunden.</div>`;
    const rest = r ? r.anzahl - liste.length : 0;
    return `${kopf}<div class="pebs-vb-inhalt">${innen}${rest > 0 ? `<div><button type="button" class="pebs-vb-mehr" data-pebs-vb-mehr="${k}" data-pebs-weiter>Weitere ${Math.min(50, rest)} von ${rest} zeigen</button></div>` : ""}</div>${PebsKlappen.fuss(`data-pebs-vb-auf="${k}"`)}`;
  }

  static async buchLaden(karte, k) {
    const e = PebsVerbund.listen.get(k);
    if (!e || !karte?._hass) return;
    try {
      const w = await karte._hass.callWS({ type: "call_service", domain: "pebs_kontoauszuege", service: "buchungen", service_data: { sortierung: "datum_ab", ...e.filter, pro_seite: e.zeigen }, return_response: true });
      PebsVerbund.listen.set(k, { ...PebsVerbund.listen.get(k), r: (w && w.response) || { buchungen: [], anzahl: 0 }, fehler: "" });
    } catch (x) {
      PebsVerbund.listen.set(k, { ...PebsVerbund.listen.get(k), fehler: `Buchungen nicht geladen: ${x.message || x}` });
    }
    PebsVerbund.zeichnen(k);
  }

  // Treffer aus den Kontoauszügen: statt „Öffnen“ die Buchung bzw. die Zahlungen des Vertrags gleich dort
  static buchTreffer(t) {
    const q = new URLSearchParams(String(t.link?.pfad || "").split("?")[1] || "");
    const suche = q.get("pebs_suche"), vertrag = q.get("pebs_vertrag");
    const karte = PebsVerbund.karteZuletzt || [...PebsVerbund.karten][0];
    if ((!suche && !vertrag) || !/kontoausz/i.test(t.domain || "") && !vertrag) return "";
    return PebsVerbund.buchungen(karte, `treffer:${suche || vertrag}`, suche ? { suche } : { vertraege: [vertrag] }, suche ? "diese Buchung ganz" : "alle Zahlungen dieses Vertrags");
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
        const buch = PebsVerbund.buchTreffer({ ...t, domain: g.domain || t.domain || "" });
        const link = !buch && t.link && t.link.pfad ? `<a href="#" data-pebs-vb-link="${esc(t.link.pfad)}" title="Dort öffnen">Öffnen</a>` : "";
        return `<div class="pebs-vb-treffer"><div class="pebs-vb-titel">${esc(t.titel || "")}${stand}${link}</div>${t.text ? `<div class="pebs-vb-text">${esc(t.text)}</div>` : ""}${buch}</div>`;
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
      w.querySelectorAll(`[data-pebs-vb="${k}"]`).forEach((el) => { el.innerHTML = PebsVerbund.listen.has(k) ? PebsVerbund.buchZeile(k) : PebsVerbund.zeile(k); });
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
      const mehr = t.closest("[data-pebs-vb-mehr]");
      const auf = link || mehr ? null : t.closest("[data-pebs-vb-auf]");
      if (!link && !auf && !mehr) return;
      if (ev.type === "keydown" && ev.key !== "Enter" && ev.key !== " ") return;
      ev.preventDefault();
      ev.stopPropagation();
      if (link) {
        PebsVerbund.navigieren(link.dataset.pebsVbLink);
        return;
      }
      if (mehr) {
        const e = PebsVerbund.listen.get(mehr.dataset.pebsVbMehr);
        if (e) e.zeigen += 50;
        PebsVerbund.buchLaden(karte, mehr.dataset.pebsVbMehr);
        return;
      }
      const k = auf.dataset.pebsVbAuf;
      if (PebsVerbund.offen.has(k)) PebsVerbund.offen.delete(k);
      else {
        PebsVerbund.offen.add(k);
        const r = PebsVerbund.cache.get(k);
        if (PebsVerbund.listen.has(k)) PebsVerbund.buchLaden(karte, k);
        else if (!r || !r.voll) PebsVerbund.vollLaden(karte, k);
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
PebsVerbund.listen = new Map(); // Buchungen an Ort und Stelle: Schlüssel → { filter, text, zeigen, r, fehler }
PebsVerbund.offen = new Set();
PebsVerbund.wartend = new Set();
PebsVerbund.karten = new Set();
PebsVerbund.karteZuletzt = null;
PebsVerbund.uhr = null;
PebsVerbund.STIL = `.pebs-vb { margin:6px 0 0; font-size:.85rem; line-height:1.35; }
  .pebs-vb:empty { display:none; }
  .pebs-vb .pebs-vb-kopf { min-height:34px; box-sizing:border-box; }
  .pebs-vb .pebs-vb-buchung { padding:5px 0; border-bottom:1px solid var(--divider-color, #ddd); overflow-wrap:anywhere; color:var(--primary-text-color, #212121); }
  .pebs-vb .pebs-vb-btitel { display:flex; justify-content:space-between; gap:10px; }
  .pebs-vb .pebs-vb-btitel .minus, .pebs-vb .minus { color:var(--error-color, #db4437); } .pebs-vb .plus { color:var(--success-color, #43a047); }
  .pebs-vb .pebs-vb-zweck { color:var(--info-color, #039be5); font-weight:500; }
  .pebs-vb .pebs-vb-mehr { font:inherit; font-size:.8rem; border:1px solid var(--divider-color, #ddd); border-radius:14px; padding:4px 10px; cursor:pointer;
    background:var(--card-background-color, #fff); color:var(--primary-text-color, #212121); }
  .pebs-vb .pebs-vb-kopf { display:flex; align-items:center; gap:6px; padding:5px 8px; border-radius:8px; cursor:pointer;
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

class PebsPaperlessOrdnungKarte extends HTMLElement {
  // Rückmeldung beim Speichern (Knopf blinkt, dann ✓ oder ✗)
  get _sp() {
    if (!this.__sp) this.__sp = new PebsSpeichern(this.shadowRoot);
    return this.__sp;
  }

  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    PebsPosition.anbinden(this.shadowRoot);
    this._mk = new PebsMarkieren(this.shadowRoot, { tips: ".tooltip" });
    PebsLeeren.anbinden(this.shadowRoot); // ✕ zum Leeren in allen Eingabe- und Suchfeldern
    PebsAuswahl.anbinden(this.shadowRoot, "select.st-wahl"); // Zustand als helles Feld mit Liste
    PebsKlappen.anbinden(this.shadowRoot); // Doppelpfeil und Zeile „Zuklappen“ an allem Aufklappbaren
    PebsAktualisieren.anbinden(this.shadowRoot); // animierte Aktualisieren-Knöpfe
    this._tab = "uebersicht";
    this._offen = new Set();
    this._d = null;
    this._fehler = null;
    this._breite = 600;
    this._rechner = {};
    // „Von Hand zuordnen“ (ab 1.16.0): Häkchen, Filter, Suche und Trefferliste ändern nur ihren Teil der Karte
    this.shadowRoot.addEventListener("change", (ev) => this._plHandAenderung(ev));
    this.shadowRoot.addEventListener("input", (ev) => this._plHandEingabe(ev));
    this.shadowRoot.addEventListener("click", (ev) => this._plHandKlick(ev));
  }

  static getStubConfig() { return {}; }
  setConfig(config) {
    this._config = config || {};
    this._importMax = this._importMax || 50;
    this._tab = "ordnung";
  }
  // Die Karte des Assistenten erkennt daran, dass sie die Fragen einbauen kann
  static get AUFGABEN() { return true; }
  get _nurAufgaben() { return this._config?.teil === "aufgaben"; }
  get _nurZahlen() { return !this._nurAufgaben; }


  getCardSize() { return 14; }

  connectedCallback() {
    // ab 1.20.0 (peBs-Verbund): Link aus einer anderen peBs-Karte – Hinweis zeigen
    if (!this._ortHoerer) this._ortHoerer = () => setTimeout(() => this._sprungLesen(), 0);
    window.addEventListener("location-changed", this._ortHoerer);
    window.addEventListener("popstate", this._ortHoerer);
    this._sprungLesen();
    if (!this._beobachter) {
      this._beobachter = new ResizeObserver((e) => {
        const b = Math.floor(e[0].contentRect.width);
        if (b > 0 && Math.abs(b - this._breite) > 24) {
          this._breite = b;
          clearTimeout(this._rz);
          this._rz = setTimeout(() => this._render(), 150);
        }
      });
      this._beobachter.observe(this);
    }
  }
  // Link auf eine bestimmte Frage (?pebs_hinweis=ordnung_…) – nur im Assistenten
  _sprungLesen() {
    const id = this._nurAufgaben ? new URLSearchParams(location.search).get("pebs_hinweis") : "";
    const k = id ? location.pathname + location.search : "";
    if (!k || k === this._sprungZuletzt) return;
    this._sprungZuletzt = k;
    this._sprung = id;
    this._sprungAusfuehren();
  }

  _sprungAusfuehren() {
    const id = this._sprung;
    if (!id || !this._d) return;
    this._sprung = null;
    const h = (this._d.hinweise || []).find((x) => x.id === id);
    if (h && !h.offen) { // zugeklappter Bereich der Paperless-Ordnung (ab 1.32.0)
      (this._hBereich = this._hBereich || new Set()).add(h.antwort?.status === "spaeter" ? "pl-spaeter" : "pl-erledigt");
      this._render();
    }
    const ziel = [...this.shadowRoot.querySelectorAll("[data-hinweis-id]")].find((x) => x.dataset.hinweisId === id);
    if (!ziel) return;
    for (let p = ziel.parentElement; p; p = p.parentElement) if (p.tagName === "DETAILS") p.open = true;
    requestAnimationFrame(() => PebsPosition.zeigen(ziel, { oben: true }));
  }

  disconnectedCallback() {
    if (this._ortHoerer) {
      window.removeEventListener("location-changed", this._ortHoerer);
      window.removeEventListener("popstate", this._ortHoerer);
    }
    clearTimeout(this._arbeitUhr);
    if (this._beobachter) { this._beobachter.disconnect(); this._beobachter = null; }
  }

  set hass(hass) {
    const erst = !this._hass;
    this._hass = hass;
    if (PebsWeitergeben.claudeNeu(this, hass) && !erst && this._d) this._render();
    const at = hass.states[STATUS_SENSOR]?.attributes || {};
    // Neu laden, wenn geprüft wurde, sich die Zahl der Fragen oder die Arbeit an Dokumenten ändert
    const stand = [at.paperless_stand, at.paperless_offen, at.uebertragen, at.bei_paperless, at.wartet_auf_auswertung, at.dokumente].join("|");
    const dunkel = !!hass.themes?.darkMode;
    if (dunkel !== this._dunkel) { this._dunkel = dunkel; if (this._d) this._render(); }
    if (erst || (stand && stand !== this._stand)) {
      this._stand = stand;
      this._laden();
    }
  }

  get _farben() { return this._dunkel ? FARBEN.dunkel : FARBEN.hell; }
  _f(name) { return this._farben[F[name] ?? 7]; }

  async _laden() {
    if (!this._hass || this._laedt) return;
    this._laedt = true;
    try {
      const r = await this._hass.callWS({ type: "call_service", domain: DOMAIN, service: "ordnung_daten", service_data: {}, return_response: true });
      this._d = r.response || r;
      this._fehler = null;
      this._plHandAufraeumen();
      if (this._nurZahlen) this._importeLaden(); // läuft nebenher
      else {
        this._plFragenLaden(); // Aufträge an Claude
        this._eingangLaden(); // Stand je Dokument
      }
      clearTimeout(this._arbeitUhr); // solange gearbeitet wird, jede halbe Minute nachsehen
      if ((this._d.ordnung?.arbeit || []).length && this.isConnected) this._arbeitUhr = setTimeout(() => this._laden(), 30000);
    } catch (err) {
      this._fehler = err?.message || String(err);
    }
    this._laedt = false;
    this._render();
    if (this._sprung) this._sprungAusfuehren();  // ab 1.20.0: Link wartete auf die Daten
  }

  async _dienst(service, daten, neuLaden = true) {
    try {
      await this._hass.callWS({ type: "call_service", domain: DOMAIN, service, service_data: daten, return_response: true });
      if (neuLaden) await this._laden();
      return true;
    } catch (err) {
      this._letzterFehler = `Fehler: ${err?.message || err}`;
      this._meldung(this._letzterFehler);
      return false;
    }
  }

  /* Meldung über dem Inhalt; mit aktion = { aktion, text } ein Knopf darin (z. B. „Rückgängig“, ab 1.26.0) – dann
     bleibt sie länger stehen. Sie übersteht das Neuzeichnen und bleibt beim Rollen oben im Bild. */
  _meldung(text, aktion = null) {
    this._mInhalt = { text, aktion, bis: Date.now() + (aktion ? 15000 : 6000) };
    clearTimeout(this._mt);
    this._mt = setTimeout(() => { this._mInhalt = null; this._meldungZeigen(); }, aktion ? 15000 : 6000);
    this._meldungZeigen();
  }

  _meldungZeigen() {
    const m = this.shadowRoot.querySelector(".meldung");
    if (!m) return;
    const i = this._mInhalt;
    if (!i || Date.now() > i.bis) { m.hidden = true; m.textContent = ""; return; }
    m.innerHTML = `${esc(i.text)}${i.aktion ? ` <button class="link meldung-knopf" data-aktion="${esc(i.aktion.aktion)}"><ha-icon icon="mdi:undo-variant"></ha-icon>${esc(i.aktion.text)}</button>` : ""}`;
    m.hidden = false;
    m.querySelector("[data-aktion]")?.addEventListener("click", (ev) => { ev.stopPropagation(); this._aktion(ev.currentTarget, ev); });
  }

  // ------------------------------------------------------------------ Rahmen

  _render() {
    if (this._mk.halten(() => this._render())) return;
    if (this._plHandTippt()) return; // wird gerade getippt: nach dem Verlassen des Felds
    const d = this._d;
    let inhalt;
    if (this._fehler) inhalt = `<div class="leer">Daten konnten nicht geladen werden: ${esc(this._fehler)}</div>`;
    else if (!d) inhalt = `<div class="leer">Lade Daten …</div>`;
    else {
      try { inhalt = this._tab_ordnung(); } catch (err) { inhalt = `<div class="leer">Anzeige fehlgeschlagen: ${esc(err?.message || err)}</div>`; }
    }
    const teil = this._nurAufgaben;
    this.shadowRoot.innerHTML = `
      <style>${this._css()}${teil ? this.vorschau?.stil || "" : ""}</style>
      <ha-card${teil ? ' class="teil"' : ""}>
        ${teil ? "" : `<div class="kopf">
          <div><div class="titel">Paperless-Ordnung</div>
            <div class="unter">${pebsStand(d?.stand)}${d?.fehler ? ` · <span class="warn">${esc(d.fehler)}</span>` : ""}</div></div>
          <div class="knoepfe"><button class="knopf" data-aktion="aktualisieren" data-pebs-ak title="Paperless neu lesen"><ha-icon icon="mdi:refresh"></ha-icon><span>Aktualisieren</span></button></div>
        </div>`}
        <div class="meldung" hidden></div>
        <div class="inhalt">${inhalt}</div>
        <div class="tooltip" hidden></div>
        ${teil ? "" : `<div class="fuss">Nur zum Ansehen – entschieden wird im Persönlichen Assistenten · peBs Assistent v${VERSION}</div>`}
      </ha-card>`;
    // ab 1.112.0: Erklärungen hinter dem Fragezeichen über der Karte – nicht, wenn die Karte im Assistenten eingebettet ist
    if (!teil) PebsLeiste.zeichnen(this, { hilfe: d ? () => [["Allgemein", this._hilfeAllgemein()]] : undefined, neu: () => this._render() });
    this._verdrahten();
    this._meldungZeigen();
    if (teil) this.vorschau?.einsetzen(); // ab 1.120.0: Dokumente der offenen Vergleiche
  }

  pebsEinstellungenPlatz() { return this._nurAufgaben ? null : PebsLeiste.platz(this); }

  get pebsVersion() { return VERSION; }

  /* Zugeklappte Erklärung; ob offen oder zu, bleibt beim Neuzeichnen erhalten. Leere Punkte (false, "") fallen weg. */
  _hilfe(key, titel, punkte, nachsatz = "") {
    this._offenMerken();
    return `<details class="pebs-hilfe" data-hilfe="${key}"${this._hilfeOffen.has(key) ? " open" : ""}><summary><ha-icon icon="mdi:help-circle-outline"></ha-icon><span>${titel}</span></summary><div class="pebs-hilfe-text"><ul>${punkte.filter(Boolean).map((p) => `<li>${p}</li>`).join("")}</ul>${nachsatz ? `<p>${nachsatz}</p>` : ""}</div></details>`;
  }

  /* Merkt, welche <details data-hilfe="…"> offen sind (Erklärungen, „alle zeigen“ bei Befunden). */
  _offenMerken() {
    if (!this._hilfeOffen) {
      this._hilfeOffen = new Set();
      const wurzel = this.shadowRoot || this;
      // Der Klick merkt den neuen Zustand sofort (falls gleich neu gezeichnet wird), „toggle“ gleicht danach ab.
      wurzel.addEventListener("click", (ev) => {
        const el = ev.target.closest?.("summary")?.parentElement;
        if (el?.dataset?.hilfe) { if (el.open) this._hilfeOffen.delete(el.dataset.hilfe); else this._hilfeOffen.add(el.dataset.hilfe); }
      }, true);
      wurzel.addEventListener("toggle", (ev) => {
        const el = ev.target;
        if (el?.dataset?.hilfe) { if (el.open) this._hilfeOffen.add(el.dataset.hilfe); else this._hilfeOffen.delete(el.dataset.hilfe); }
      }, true);
    }
  }

  /* ab 1.113.0: Die Erklärung zu „Paperless aufräumen“ zeigt der Assistent hinter dem kleinen Fragezeichen an seiner
     Überschrift (dort _ploHtml) – hier nur die Punkte. */
  static hilfePunkte() {
    return [
      "<b>Claude zuerst, du nur bei Fragen (neu in 1.105):</b> Kommt ein Dokument nach Paperless, ergänzt Claude von selbst Absender, Dokumenttyp, Tags und Titel. Fehlende Tags legt er selbst an. Hier steht nur, was er nicht klären konnte – oder was du freigeben musst, etwa Kopien löschen, einen neuen Dokumenttyp oder einen Tag, zu dem es schon einen ähnlichen gibt.",
      "<b>Ein Dokument, eine Stelle:</b> Solange es im Posteingang liegt, steht es nur dort – mit allem, was fehlt. Was gerade in Arbeit ist, siehst du im Tab Paperless-Ordnung.",
      "<b>Mögliche Doppel nebeneinander (neu in 1.120):</b> Die Zeile mit dem Doppelpfeil öffnet beide Dokumente. „Dieses behalten“ entscheidet sofort: Das andere geht in den Papierkorb von Paperless, seine Tags und Notizen gehen vorher mit, und führt der Assistent nur die Kopie, zieht ihr Eintrag mit Aufgaben um. „Beide behalten“ merkt sich, dass es kein Doppel ist. „Rückgängig“ steht danach in der Meldung, später unter „Erledigt“.",
      "<b>Erledigt</b> (unten, zugeklappt): alles, was Claude von selbst gemacht hat, je Auftrag mit den Dokumenten und „Rückgängig“. Dort steht auch, was er bewusst so gelassen hat; „Wieder zeigen“ holt es zurück.",
      "<b>Abhaken:</b> Der Kreis vor einer Frage hakt sie ab, die Auswahl daneben kennt dieselben Zustände wie deine Aufgaben (später, nichts zu tun, ignoriert …). Kommen danach neue Dokumente dazu, geht die Frage wieder auf.",
      "<b>Von Hand zuordnen:</b> Dokumente ankreuzen, Absender oder Dokumenttyp suchen oder neu anlegen, „Zuordnen“. Nichts wird überschrieben.",
      "<b>Zusammenführen und Löschen:</b> Fast gleiche Namen und unbenutzte Tags löscht Claude nie von selbst. Vor jedem Schritt wird geprüft und gefragt.",
      "Ändern dürfen in Paperless nur Administratoren von Home Assistant.",
    ];
  }

  _hilfeAllgemein() {
    return this._hilfe("allgemein", "Wichtig zu wissen", [
      "<b>Fragezeichen (neu in 1.112):</b> Diese Erklärungen stehen jetzt hinter dem Fragezeichen rechts über der Karte. Aufklappbare Zeilen zeigen rechts einen Doppelpfeil und haben unten die Zeile „Zuklappen“.",
      "<b>Nur ansehen (neu in 1.105):</b> Hier gibt es nichts mehr zu entscheiden – du siehst nur Zahlen, was gerade in Arbeit ist und die Liste der Importe. Claude räumt Paperless von selbst auf: Titel, Absender, Dokumenttyp und Tags. Fehlende Tags legt er selbst an. Kann er etwas nicht klären, kommt die Frage im Persönlichen Assistenten unter „Zu tun“ › „Paperless aufräumen“. Alles andere steht dort gleich unter „Erledigt“.",
      "<b>Gerade in Arbeit</b> (blinkt): Dokumente, die eben importiert, ausgewertet oder ergänzt werden. So lange gibt es zu ihnen keine Frage. Sind sie fertig, verschwinden sie hier von selbst. Claude bekommt am Tag höchstens 100 Dokumente, der Rest kommt am nächsten Tag dran.",
      "<b>Posteingang:</b> Ein Dokument im Posteingang steht nur dort, mit allem, was noch fehlt – auch dem Titel.",
      "<b>Importiert:</b> alle Dokumente in Paperless mit Tag und Uhrzeit des Imports, neueste zuerst. Suchen geht nach Titel, Absender, Typ und Tag. Antippen öffnet das Dokument im Persönlichen Assistenten.",
      "Gelesen werden dafür nur Titel, Datum, Typ, Absender und Tags. Geprüft wird nach jeder Änderung, sonst alle sechs Stunden.",
      "Dokumente bleiben immer in Paperless. Sind Absender, Typ und ein Tag gesetzt, fällt nur die Markierung „Posteingang“ weg.",
    ]);
  }

  _verdrahten() {
    const root = this.shadowRoot;
    root.querySelectorAll("[data-tab]").forEach((b) => b.addEventListener("click", () => { this._tab = b.dataset.tab; this._render(); }));
    root.querySelectorAll("[data-aktion]").forEach((b) => b.addEventListener("click", (ev) => this._aktion(b, ev)));
    root.querySelectorAll("select.st-wahl[data-hinweis]").forEach((el) => el.addEventListener("change", () => this._hStatusWahl(el)));
    root.querySelector('input[name="h-spaeter-datum"]')?.addEventListener("change", (ev) => { if (this._hSpaeter) this._hSpaeter.tag = ev.target.value; });
    root.querySelectorAll("form[data-form]").forEach((f) => f.addEventListener("submit", (ev) => { ev.preventDefault(); this._formular(f, ev.submitter); }));
    root.querySelectorAll("[data-rechner]").forEach((f) => {
      const neu = () => this._rechnen(f);
      f.addEventListener("input", neu);
      f.addEventListener("change", neu);
      neu();
    });
    this._importVerdrahten(root);
    const tip = root.querySelector(".tooltip");
    root.querySelectorAll("[data-tip]").forEach((el) => {
      el.addEventListener("mousemove", (ev) => {
        const karte = root.querySelector("ha-card").getBoundingClientRect();
        tip.innerHTML = el.dataset.tip;
        tip.hidden = false;
        const x = ev.clientX - karte.left + 14;
        tip.style.left = `${Math.min(x, karte.width - 250)}px`;
        tip.style.top = `${ev.clientY - karte.top + 14}px`;
      });
      el.addEventListener("mouseleave", () => { tip.hidden = true; });
    });
    // „Von Hand zuordnen“: „Alle markieren“ (auch halb), Zähler und Knopf nach dem Neuzeichnen richtig setzen
    for (const [bid, st] of Object.entries(this._plHand || {})) if (st.offen) this._plHandAuffrischen(bid);
  }

  async _aktion(el, ev) {
    const a = el.dataset.aktion;
    if (a && a.startsWith("h-")) return this._hAktion(a, el);
    if (a === "aktualisieren") {
      // Animierter Knopf: ⟳ dreht sich, bis Dokumente, Mails und Preise neu geholt sind, danach ✓ bzw. Grund
      return PebsAktualisieren.anbinden(this.shadowRoot).aktualisieren(el, async () => { const r = await this._ruf(DOMAIN, "paperless_pruefen", {}); await this._laden(); return r.ok !== false || r.fehler || false; });
    }
    if (a === "aufklappen") {
      const id = el.dataset.id;
      if (this._offen.has(id)) this._offen.delete(id); else this._offen.add(id);
      return this._render();
    }
    if (a === "zu-gruppe") return PebsPosition.zeigen(this.shadowRoot.querySelector(`[data-gruppe="${el.dataset.ziel}"]`));
    // „Notiz speichern“ zeigt am Knopf, ob es geklappt hat
    const mitRueckmeldung = (dienst, daten) => (/speichern/i.test(el.textContent || "")
      ? this._sp.speichern(el, async () => {
        this._letzterFehler = "";
        return (await this._dienst(dienst, daten)) || this._letzterFehler || false;
      })
      : this._dienst(dienst, daten));
    if (a === "antwort") {
      const daten = { hinweis_id: el.dataset.hinweis, antwort: el.dataset.antwort };
      if (el.dataset.antwort === "notiz") daten.notiz = this.shadowRoot.querySelector(`textarea[data-notiz="${CSS.escape(el.dataset.hinweis)}"]`)?.value || "";
      return mitRueckmeldung("ordnung_beantworten", daten);
    }
    if (a === "zusammenfuehren") return this._zusammenfuehren(el);
    if (a === "pl-pruefen") return this._plPruefen(el);
    if (a === "plo-oeffnen") return this._eingangOeffnen({ ansicht: "paperless" });
    if (a === "eingang-oeffnen") return this._eingangOeffnen({ ansicht: "dokument", dokument: el.dataset.dok });
    if (a === "eingang-bon") return this._eingangBon(el.dataset.bon);
    if (a === "eingang-zeilen") return this._eingangOeffnen({ ansicht: "entscheiden", ziel: "pebs_einkaeufe", gruppe: "kategorie" });
    if (a === "eingang-tag") return this._eingangTag(el);
    if (a === "pl-claude") return this._plStarten(el);
    if (a === "pl-auftrag") return this._plAuftrag(el);
    if (a === "pl-paar") {
      if (ev?.target?.closest?.("a")) return undefined; // Link zum Dokument
      const k = el.dataset.key;
      if (this._plPaare.has(k)) this._plPaare.delete(k); else this._plPaare.add(k);
      return this._render();
    }
    if (a === "pl-behalten") return this._plBehalten(el);
    if (a === "pl-paar-zurueck") return this._plPaarZurueck();
    if (a === "pl-weg") return this._plWeg(el);
    if (a === "pl-so-lassen") return this._plSoLassen(el);
    if (a === "pl-wieder") return this._plWiederZeigen(el);
    if (a === "pl-leer") return this._plUnbenutzt(el);
    if (a === "pl-hand-auf") return this._plHandUmschalten(el);
    if (a === "pl-hand-zuordnen") return this._plHandZuordnen(el);
    return undefined;
  }

  // Speichern zeigt am Knopf „Wird gespeichert …“, dann „✓ Gespeichert“ oder „✗ Nicht gespeichert“ mit Grund
  async _formular(f, knopf) {
    return this._sp.speichern(knopf || f.querySelector('[type="submit"]'), () => this._formularSpeichern(f));
  }

  // Ergebnis: true = gespeichert, Text = nicht gespeichert (mit Grund), false = Fehler (steht in der Meldung)
  async _formularSpeichern(f) {
    const art = f.dataset.form;
    const w = (n) => f.querySelector(`[name="${n}"]`)?.value?.trim();
    const zahl = (n) => { const v = w(n); return v === undefined || v === "" ? undefined : Number(String(v).replace(/\./g, "").replace(",", ".")); };
    const daten = {};
    const setze = (namen, alsZahl = false) => namen.forEach((n) => { const v = alsZahl ? zahl(n) : w(n); if (v !== undefined && v !== "" && !Number.isNaN(v)) daten[n] = v; });
    const fehlt = (text) => { this._meldung(text); return text; };
    const speichern = async (dienst, text) => {
      this._letzterFehler = "";
      if (await this._dienst(dienst, daten)) { this._meldung(text); return true; }
      return this._letzterFehler || false;
    };
    if (art === "zaehler") {
      setze(["sparte", "datum", "zaehler", "notiz"]); setze(["stand"], true);
      if (!daten.datum || daten.stand === undefined) return fehlt("Bitte Datum und Stand angeben.");
      return speichern("zaehlerstand_eintragen", "Zählerstand gespeichert.");
    }
    if (art === "abrechnung") {
      setze(["sparte", "von", "bis", "lieferant", "notiz"]); setze(["menge", "kosten", "abschlag_neu"], true);
      if (!daten.von || !daten.bis || daten.menge === undefined) return fehlt("Bitte Zeitraum und Menge angeben.");
      return speichern("abrechnung_eintragen", "Abrechnung gespeichert.");
    }
    if (art === "tarif") {
      setze(["sparte", "lieferant", "tarif", "beginn", "ende", "bonus_datum", "preisgarantie_bis", "notiz"]);
      setze(["ap_ct_brutto", "gp_monat_brutto", "bonus_eur", "laufzeit_monate", "kuendigungsfrist_monate", "abschlag_eur"], true);
      if (!daten.lieferant || !daten.beginn) return fehlt("Bitte Lieferant und Beginn angeben.");
      return speichern("tarif_eintragen", "Tarif gespeichert.");
    }
    if (art === "tarifcheck") { // ab 1.30.0: Smart Meter, Schwelle, Ladeleistung des Autos
      setze(["smart_meter"]); setze(["schwelle_eur", "auto_kwh_h"], true);
      return speichern("tarifcheck_einstellen", "Einstellungen gespeichert – der Tarif-Check rechnet neu.");
    }
    if (art === "grundsteuer") {
      setze(["objekt", "abbuchung", "notiz"]); setze(["jahresbetrag", "flaeche", "bodenrichtwert", "hebesatz", "anteil"], true);
      if (!daten.objekt) return fehlt("Bitte das Objekt angeben.");
      return speichern("grundsteuer_eintragen", "Grundsteuer gespeichert.");
    }
    return undefined;
  }

  // ------------------------------------------------------------------ Rechner (im Browser, ohne Speichern)

  _rechnen(f) {
    const art = f.dataset.rechner;
    const z = (n) => { const v = f.querySelector(`[name="${n}"]`)?.value; return v === undefined || v === "" ? 0 : Number(String(v).replace(/\./g, "").replace(",", ".")) || 0; };
    const aus = f.querySelector(".ergebnis");
    if (!aus) return;
    if (art === "angebot") {
      const s = this._d.strom || {}; const p = s.prognose || {};
      const kw = z("kwh") || s.kwh_jahr || 0;
      if (!z("ap") || !kw) { aus.innerHTML = `<div class="klein">Arbeitspreis${kw ? "" : " und Verbrauch"} des Angebots eintragen – der Vergleich erscheint sofort.</div>`; return; }
      const jahr = kw * z("ap") / 100 + 12 * z("gp");
      const j1 = jahr - z("bonus");
      const jetzt = p.ap_ct ? kw * p.ap_ct / 100 + 12 * (p.gp_monat || 0) : null;
      const gv = (s.vergleich || {}).grundversorgung;
      const gvJahr = gv ? kw * gv.ap_ct / 100 + 12 * gv.gp_monat : null;
      aus.innerHTML = `<table class="fakten"><tr><th>Angebot im 1. Jahr</th><td class="zahl"><b>${eur0(j1)}</b> (${ct(kw ? j1 / kw * 100 : null)}/kWh)</td></tr>
        <tr><th>Angebot ab dem 2. Jahr</th><td class="zahl">${eur0(jahr)}</td></tr>
        ${jetzt !== null ? `<tr><th>Aktueller Tarif ohne Bonus</th><td class="zahl">${eur0(jetzt)} <span class="${jahr < jetzt ? "runter" : "rauf"}">(${jahr < jetzt ? "–" : "+"}${eur0(Math.abs(jahr - jetzt))})</span></td></tr>` : ""}
        ${gvJahr !== null ? `<tr><th>${esc(gv.name)}</th><td class="zahl">${eur0(gvJahr)}</td></tr>` : ""}</table>`;
    } else if (art === "grundsteuer") {
      const t = this._d.tabellen?.grundsteuer || { messzahl_promille: 1.3, wohnen_abschlag: 0.3, hebesatz_b: null };
      const wohnen = f.querySelector('[name="wohnen"]')?.checked;
      if (!z("flaeche") || !z("brw")) { aus.innerHTML = `<div class="klein">Grundstücksfläche und Bodenrichtwert eintragen.</div>`; return; }
      if (!z("hebesatz") && !t.hebesatz_b) { aus.innerHTML = `<div class="klein">Hebesatz eintragen – er steht im Grundsteuerbescheid der Gemeinde.</div>`; return; }
      const wert = z("flaeche") * z("brw");
      const mz = t.messzahl_promille / 1000 * (wohnen ? 1 - t.wohnen_abschlag : 1);
      const mess = wert * mz; const steuer = mess * (z("hebesatz") || t.hebesatz_b) / 100;
      aus.innerHTML = `<table class="fakten"><tr><th>Grundsteuerwert</th><td class="zahl">${eur0(wert)}</td></tr><tr><th>Messbetrag (${fmtZahl(mz * 1000, 2)} ‰)</th><td class="zahl">${eur(mess)}</td></tr>
        <tr><th>Grundsteuer im Jahr</th><td class="zahl"><b>${eur(steuer)}</b></td></tr><tr><th>Je Rate (vierteljährlich)</th><td class="zahl">${eur(steuer / 4)}</td></tr></table>`;
    } else if (art === "erbschaft") {
      const e = this._d.tabellen?.erbschaftsteuer;
      if (!e) return;
      const rel = f.querySelector('[name="verwandt"]')?.value || "kind";
      const klasse = e.klassen[rel] || 3; const frei = e.freibetraege[rel] ?? e.freibetraege.klasse3;
      let vers = 0;
      if (rel === "ehegatte") vers = e.versorgung_ehegatte;
      if (rel === "kind" && f.querySelector('[name="alter"]')?.value !== "") {
        const alter = z("alter"); const st = e.versorgung_kind.find((x) => alter < x.bis_alter); vers = st ? st.wert : 0;
      }
      const vermietet = z("vermietet") * (1 - e.vermietet_ansatz);
      const wert = Math.max(0, z("wert") - z("heim") - vermietet);
      const pflichtig = Math.floor(Math.max(0, wert - frei - vers) / 100) * 100;
      const satz = (b) => { let vorher = null; for (const [g, s] of e.stufen) { if (g === null || b <= g) return [s[klasse - 1], vorher]; vorher = g; } return [e.stufen[e.stufen.length - 1][1][klasse - 1], vorher]; };
      const [p, vorher] = satz(pflichtig);
      let steuer = pflichtig * p / 100; let haerte = false;
      if (vorher && pflichtig > vorher) {
        const [pv] = satz(vorher); const grenz = vorher * pv / 100 + (p <= 30 ? 0.5 : 0.75) * (pflichtig - vorher);
        if (grenz < steuer) { steuer = grenz; haerte = true; }
      }
      aus.innerHTML = `<table class="fakten"><tr><th>Steuerklasse</th><td class="zahl">${["", "I", "II", "III"][klasse]}</td></tr><tr><th>Freibetrag</th><td class="zahl">${eur0(frei)}</td></tr>
        ${vers ? `<tr><th>Versorgungsfreibetrag</th><td class="zahl">${eur0(vers)}</td></tr>` : ""}${vermietet ? `<tr><th>Abschlag vermietete Wohnungen (10 %)</th><td class="zahl">${eur0(vermietet)}</td></tr>` : ""}
        <tr><th>Steuerpflichtig</th><td class="zahl">${eur0(pflichtig)}</td></tr><tr><th>Steuersatz</th><td class="zahl">${p} %</td></tr>
        <tr><th>Erbschaftsteuer</th><td class="zahl"><b>${eur0(steuer)}</b>${haerte ? " (mit Härteausgleich)" : ""}</td></tr></table>`;
    } else if (art === "garten") {
      const t = this._d.wasser?.tarif || {};
      const menge = z("m3"); const spar = menge * (t.schmutz_m3 || 0); const einmal = z("kosten") || 150;
      aus.innerHTML = `<table class="fakten"><tr><th>Ersparnis Abwassergebühr je Jahr</th><td class="zahl"><b>${eur(spar)}</b></td></tr><tr><th>Einmalige Kosten (Zähler, Einbau)</th><td class="zahl">${eur0(einmal)}</td></tr>
        <tr><th>Amortisiert nach</th><td class="zahl">${spar ? `${fmtZahl(einmal / spar, 1)} Jahren` : "–"}</td></tr></table>`;
    }
  }

  // ------------------------------------------------------------------ Bausteine

  _kachel(titel, wert, unter = "", icon = "", ziel = "") {
    return `<div class="kachel${ziel ? " klick" : ""}"${ziel ? ` data-aktion="zu-tab" data-ziel="${ziel}"` : ""}>${icon ? `<ha-icon icon="${icon}"></ha-icon>` : ""}<div class="k-titel">${esc(titel)}</div><div class="k-wert">${wert}</div>${unter ? `<div class="k-unter">${unter}</div>` : ""}</div>`;
  }

  _schwere(s) {
    return `<span class="schwere" style="--f:${STATUS_FARBE[s] || STATUS_FARBE.info}"><ha-icon icon="${SCHWERE_ICON[s] || SCHWERE_ICON.info}"></ha-icon>${SCHWERE_TEXT[s] || s}</span>`;
  }

  // ------------------------------------------------------------------ Hinweise abhaken (ab 1.26.0) – wie „Zu tun“
  // im peBs Assistenten: Kreis vor dem Titel, darunter der Stand („wieder da“, „kommt … wieder“, „erledigt am …“,
  // „… in … am …“ aus einer anderen peBs-Integration) und die Auswahl mit allen Zuständen; „später …“ fragt nach dem
  // Tag. Gilt unter jedem Hinweis und unter den Paperless-Befunden (gleiche Kennung).

  _hStand(h) {
    const s = h.antwort || {};
    return { s, st: s.status || "offen", zu: !!s.zu };
  }

  // ab 1.28.0: Reiter für die Fragen an Claude (Baustein „Weitergeben“ schickt ihn mit) und die orange Zahl je Eintrag
  // bzw. Bereich – Schlüssel wie bei PebsWeitergeben.knoepfe, roh = fertige Schlüssel (Aufträge „Claude räumt auf“: pl-…)
  pebsReiter() { return this._tab; }

  _czMit(roh, ...ids) { return PebsWeitergeben.claudeZahl(this, PebsWeitergeben.claudeAnzahl(this, HERKUNFT, ...ids) + PebsWeitergeben.claudeOffen(this, roh)); }

  _hHaken(h) {
    const { s, st, zu } = this._hStand(h);
    const ohneTun = zu ? STATUS_OHNE_TUN[st] || "" : "";
    return `<button class="haken ${zu ? "an" : ""} ${ohneTun ? "ohne-tun" : ""}" data-aktion="h-haken" data-id="${esc(h.id)}" data-wert="${zu ? "offen" : "erledigt"}" data-vorher="${esc(st)}" data-spaeter="${esc(s.spaeter || "")}" title="${zu ? `wieder öffnen (${esc(STATUS_NAME[st] || st)})` : "erledigt"}"><ha-icon icon="${zu ? ohneTun || "mdi:checkbox-marked-circle" : "mdi:checkbox-blank-circle-outline"}"></ha-icon></button>`;
  }

  // Stand und Auswahl eines Hinweises
  _antwortText(h) {
    const { s, st, zu } = this._hStand(h);
    const vb = s.verbund;
    const marke = !zu ? "" : vb ? `${STATUS_NAME[st] || st} in ${vb.von_name || vb.von}${vb.zeit ? ` am ${datum(vb.zeit)}` : ""}` : `${STATUS_NAME[st] || st}${s.zeit ? ` am ${datum(s.zeit)}` : ""}${s.von === "claude" ? " · von Claude" : ""}`;
    return `${wissenHtml(h)}<div class="chips h-chips">${[
      s.wieder ? `<span class="chip wieder"><ha-icon icon="mdi:alarm"></ha-icon>wieder da</span>` : "",
      st === "spaeter" ? `<span class="chip spaeter"><ha-icon icon="mdi:alarm-snooze"></ha-icon>kommt ${esc(tagText(s.spaeter))} wieder</span><button class="link klein-link" data-aktion="h-zurueckholen" data-id="${esc(h.id)}" data-spaeter="${esc(s.spaeter)}">jetzt zurückholen</button>` : "",
      marke ? `<span class="chip ${st === "erledigt" ? "gut" : ""}">${esc(marke)}</span>` : "",
      `<select class="st-wahl st-${esc(st)}" data-pebs-aw-neu data-hinweis="${esc(h.id)}" data-vorher="${esc(st)}" data-spaeter="${esc(s.spaeter || "")}" title="Zustand ändern" aria-label="Zustand von „${esc(h.titel || "")}“">${statusWahl(st, s.spaeter, s.eigen)}</select>`,
    ].join("")}</div>${s.notiz ? `<div class="antwort"><ha-icon icon="mdi:note-text-outline"></ha-icon> Notiz: ${esc(s.notiz)}</div>` : ""}`;
  }

  // „Später …“-Formular (nur am gewählten Hinweis) und die Notiz
  _antwortKnoepfe(h) {
    const a = h.antwort;
    return `${this._hSpaeter?.id === h.id ? this._hSpaeterHtml(h.id) : ""}<div class="knoepfe klein">
      <details class="notiz"><summary>Notiz</summary><textarea data-notiz="${esc(h.id)}" rows="2">${esc(a?.notiz || "")}</textarea><button class="knopf flach" data-aktion="antwort" data-hinweis="${esc(h.id)}" data-antwort="notiz">Notiz speichern</button></details></div>`;
  }

  /* Wann soll der Hinweis wiederkommen? Ein Tipp auf einen Tag stellt ihn zurück, ein eigener Tag mit „Übernehmen“. */
  _hSpaeterHtml(hid) {
    const knopf = ([text, tag]) => { const t = tag(); return `<button class="knopf flach" data-aktion="h-spaeter-setzen" data-id="${esc(hid)}" data-wert="${t}">${text} <small>${esc(tagText(t))}</small></button>`; };
    return `<div class="spaeter-form" data-anker="h-spaeter:${esc(hid)}">
      <div class="klein"><ha-icon icon="mdi:alarm-snooze"></ha-icon>Wann soll der Hinweis wiederkommen? Bis dahin steht er zugeklappt unter „Zurückgestellt“, ab dem Tag wieder oben – mit „wieder da“.</div>
      <div class="knoepfe klein">${SPAETER_WAHL.map(knopf).join("")}</div>
      <div class="sf-zeile"><input type="date" name="h-spaeter-datum" min="${tagPlus(1)}" max="${tagPlus(730)}" value="${esc(this._hSpaeter?.tag || "")}" aria-label="Eigener Tag">
        <button class="knopf flach" data-aktion="h-spaeter-datum" data-id="${esc(hid)}">Übernehmen</button>
        <button class="knopf flach" data-aktion="h-spaeter-abbrechen">Abbrechen</button></div>
    </div>`;
  }

  async _hAntwort(id, status, spaeter = "", zurueck = null) {
    let r;
    try {
      r = (await this._hass.callWS({ type: "call_service", domain: DOMAIN, service: "ordnung_beantworten", service_data: { hinweis_id: id, antwort: status, ...(spaeter ? { spaeter } : {}) }, return_response: true }))?.response;
    } catch (err) {
      this._meldung(`Fehler: ${err?.message || err}`);
      return;
    }
    if (r?.ok === false) { this._meldung(r.fehler || "Nicht gespeichert."); return; }
    this._hSpaeter = null;
    PebsVerbund.vergessen(); // die Zentrale erledigt dasselbe in den anderen Integrationen
    await this._laden();
    const v = zurueck || r?.vorher || { status: "offen", spaeter: "" };
    this._hZurueck = { id, status: v.status === "spaeter" && v.spaeter ? "spaeter" : v.status || "offen", spaeter: v.status === "spaeter" ? v.spaeter || "" : "" };
    this._hZurueck.text = this._hZurueck.status === "spaeter" ? `Wieder zurückgestellt – kommt ${tagText(this._hZurueck.spaeter)} wieder.` : `Wieder „${STATUS_NAME[this._hZurueck.status] || this._hZurueck.status}“.`;
    this._meldung(r?.text || "Gespeichert.", { aktion: "h-zurueck", text: "Rückgängig" });
  }

  async _hStatusWahl(el) {
    const id = el.dataset.hinweis;
    const vorher = el.dataset.vorher || "offen";
    const wahl = el.selectedOptions && el.selectedOptions[0];
      const neu = wahl && wahl.hasAttribute("data-pebs-aw-eigen") ? `eigen:${el.value.trim()}` : el.value; // neu eingetippt = eigene Antwort
    el.blur();
    const zurueck = { status: vorher, spaeter: el.dataset.spaeter || "" };
    if (neu === "spaeter") { // erst den Tag wählen – ein Tipp darauf stellt zurück
      el.value = vorher;
      this._hSpaeter = { id, tag: "", vorher: zurueck };
      this._render();
      PebsPosition.zeigen(this.shadowRoot.querySelector(`[data-anker="h-spaeter:${CSS.escape(id)}"]`), { ganz: true });
      return;
    }
    if (neu === vorher) return;
    await this._hAntwort(id, neu, "", zurueck);
  }

  async _hAktion(a, el) {
    const id = el.dataset.id;
    if (a === "h-haken") { await this._hAntwort(id, el.dataset.wert, "", { status: el.dataset.vorher || "offen", spaeter: el.dataset.spaeter || "" }); return; }
    if (a === "h-zurueckholen") { await this._hAntwort(id, "offen", "", { status: "spaeter", spaeter: el.dataset.spaeter || "" }); return; }
    if (a === "h-spaeter-setzen") { await this._hAntwort(id, "spaeter", el.dataset.wert, this._hSpaeter?.vorher); return; }
    if (a === "h-spaeter-datum") {
      const tag = this.shadowRoot.querySelector('input[name="h-spaeter-datum"]')?.value || this._hSpaeter?.tag || "";
      if (!tag || tag < tagPlus(1)) { this._meldung("Bitte einen Tag ab morgen wählen."); return; }
      await this._hAntwort(id, "spaeter", tag, this._hSpaeter?.vorher);
      return;
    }
    if (a === "h-spaeter-abbrechen") { this._hSpaeter = null; this._render(); return; }
    if (a === "h-zurueck") {
      const z = this._hZurueck;
      if (!z) return;
      this._hZurueck = null;
      try {
        const r = (await this._hass.callWS({ type: "call_service", domain: DOMAIN, service: "ordnung_beantworten", service_data: { hinweis_id: z.id, antwort: z.status, ...(z.status === "spaeter" ? { spaeter: z.spaeter } : {}) }, return_response: true }))?.response;
        PebsVerbund.vergessen();
        await this._laden();
        this._meldung(r?.ok === false ? r.fehler || "Nicht zurückgesetzt." : z.text);
      } catch (err) {
        this._meldung(`Fehler: ${err?.message || err}`);
      }
      return;
    }
    if (a === "h-bereich") {
      const k = el.dataset.wert;
      this._hBereich = this._hBereich || new Set();
      if (this._hBereich.has(k)) this._hBereich.delete(k); else this._hBereich.add(k);
      this._render();
      PebsPosition.zeigen(this.shadowRoot.querySelector(`[data-anker="h-bereich:${CSS.escape(k)}"]`));
    }
  }

  // Abschnitt mit sichtbarem Text (z. B. Vertrag, Prognose, Objekt) – der Text wird beim Tippen gelesen
  _bereichWg(id, titel, bereich = ".karte") {
    return PebsWeitergeben.knoepfe(this, { id, titel, dom: bereich, quelle: HERKUNFT, tags: ["Haus"] });
  }

  // ------------------------------------------------------------------ Diagramme (SVG)

  get _w() { return Math.max(280, Math.min(this._breite - 32, 1100)); }

  _achse(max, min = 0) {
    const spanne = max - min;
    if (!spanne || spanne <= 0) return { max: max || 1, min, schritte: [min, max || 1] };
    const roh = spanne / 4;
    const p = 10 ** Math.floor(Math.log10(roh));
    const s = [1, 2, 2.5, 5, 10].map((x) => x * p).find((x) => x >= roh) || roh;
    const oben = Math.ceil(max / s) * s; const unten = Math.floor(min / s) * s;
    const schritte = [];
    for (let v = unten; v <= oben + 1e-9; v += s) schritte.push(Math.round(v * 1e6) / 1e6);
    return { max: oben, min: unten, schritte };
  }

  _saeulen({ labels, reihen, hoehe = 230, markiere = -1, kurz = (v) => eur0(v), lang = (v) => eur(v), tipZusatz = null, gruppiert = false }) {
    const W = this._w; const links = 58; const rechts = 8; const oben = 18; const unten = 26;
    const H = hoehe; const ih = H - oben - unten; const iw = W - links - rechts;
    const summen = labels.map((_, i) => reihen.reduce((a, r) => a + Math.max(0, r.werte[i] || 0), 0));
    const maxWert = gruppiert ? Math.max(...reihen.flatMap((r) => r.werte.map((v) => v || 0)), 0) : Math.max(...summen, 0);
    const ax = this._achse(maxWert);
    const band = iw / Math.max(labels.length, 1);
    const bw = gruppiert ? Math.min(18, (band * 0.75) / Math.max(1, reihen.length)) : Math.min(26, band * 0.62);
    const y = (v) => oben + ih - (v / ax.max) * ih;
    let s = `<svg class="diagramm" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" role="img">`;
    for (const t of ax.schritte) s += `<line x1="${links}" x2="${W - rechts}" y1="${y(t)}" y2="${y(t)}" class="gitter"/><text x="${links - 6}" y="${y(t) + 4}" class="achse" text-anchor="end">${esc(kurz(t))}</text>`;
    s += `<line x1="${links}" x2="${W - rechts}" y1="${y(0)}" y2="${y(0)}" class="basis"/>`;
    const schritt = Math.ceil(labels.length / Math.max(1, Math.floor(iw / 46)));
    labels.forEach((lab, i) => {
      const mitte = links + band * i + band / 2;
      if (gruppiert) {
        const breite = bw * reihen.length + 2 * (reihen.length - 1);
        reihen.forEach((r, j) => {
          const v = Math.max(0, r.werte[i] || 0); if (!v) return;
          const x = mitte - breite / 2 + j * (bw + 2);
          s += `<rect x="${x}" y="${y(v)}" width="${bw}" height="${Math.max(0, y(0) - y(v))}" rx="3" fill="${r.farbe}"${r.hell ? ' fill-opacity="0.45"' : ""}/>`;
        });
      } else {
        const x = mitte - bw / 2;
        let basis = 0;
        const sichtbar = reihen.filter((r) => (r.werte[i] || 0) > 0);
        sichtbar.forEach((r, j) => {
          const v = r.werte[i] || 0;
          const y0 = y(basis); const y1 = y(basis + v);
          const h = Math.max(0, y0 - y1 - (j > 0 ? 2 : 0));
          const oberstes = j === sichtbar.length - 1;
          const deck = (i === markiere ? 0.55 : 1) * (r.hell ? 0.45 : 1);
          const muster = deck < 1 ? ` fill-opacity="${deck}"` : "";
          if (oberstes && h > 4) {
            const r4 = 4; const yb = y0 - (j > 0 ? 2 : 0);
            s += `<path d="M${x},${yb} V${y1 + r4} Q${x},${y1} ${x + r4},${y1} H${x + bw - r4} Q${x + bw},${y1} ${x + bw},${y1 + r4} V${yb} Z" fill="${r.farbe}"${muster}/>`;
          } else if (h > 0) s += `<rect x="${x}" y="${y1}" width="${bw}" height="${h}" fill="${r.farbe}"${muster}/>`;
          basis += v;
        });
        const labelSchritt = band < 46 ? Math.ceil(46 / band) : 1;
        if (summen[i] > 0 && i % labelSchritt === 0) s += `<text x="${mitte}" y="${y(summen[i]) - 5}" class="wert" text-anchor="middle">${esc(kurz(summen[i]))}</text>`;
      }
      if (i % schritt === 0) s += `<text x="${mitte}" y="${H - 8}" class="achse" text-anchor="middle">${esc(lab)}${i === markiere ? "*" : ""}</text>`;
      const tip = `<b>${esc(lab)}${i === markiere ? " (laufend)" : ""}</b><br>${reihen.filter((r) => !leer(r.werte[i])).slice().reverse().map((r) => `<i style="background:${r.farbe}"></i>${esc(r.name)}: ${esc(lang(r.werte[i]))}`).join("<br>")}${!gruppiert && reihen.length > 1 ? `<br><b>Summe: ${esc(lang(summen[i]))}</b>` : ""}${tipZusatz ? tipZusatz(i) : ""}`;
      s += `<rect x="${links + band * i}" y="${oben}" width="${band}" height="${ih}" fill="transparent" data-tip="${esc(tip)}"/>`;
    });
    return s + "</svg>";
  }

  // Breite einer Spalte im zweispaltigen Raster (.zwei, Spalten ab 300 px)
  get _wHalb() { return this._w >= 640 ? Math.floor((this._w - 10) / 2) - 24 : this._w - 24; }

  _balkenH(zeilen, { kurz = (v) => eur0(v), breiteName = 170, halb = false } = {}) {
    if (!zeilen.length) return "";
    const W = halb ? this._wHalb : this._w; const zh = 30; const H = zeilen.length * zh + 8;
    const links = Math.min(breiteName, W * 0.42); const rechts = 80;
    const max = Math.max(...zeilen.map((z) => Math.abs(z.wert)), 1);
    const iw = W - links - rechts;
    let s = `<svg class="diagramm" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" role="img">`;
    zeilen.forEach((z, i) => {
      const y = 4 + i * zh; const b = Math.max(2, (Math.abs(z.wert) / max) * iw); const bh = 16;
      const name = z.name.length > 30 ? `${z.name.slice(0, 29)}…` : z.name;
      s += `<text x="${links - 8}" y="${y + bh / 2 + 5}" class="achse" text-anchor="end">${esc(name)}</text>`;
      s += `<path d="M${links},${y + 4} H${links + b - 4} Q${links + b},${y + 4} ${links + b},${y + 8} V${y + bh} Q${links + b},${y + bh + 4} ${links + b - 4},${y + bh + 4} H${links} Z" fill="${z.farbe}"${z.wert < 0 ? ' fill-opacity="0.45"' : ""}/>`;
      s += `<text x="${links + b + 6}" y="${y + bh / 2 + 5}" class="wert">${esc(kurz(z.wert))}</text>`;
      s += `<rect x="0" y="${y}" width="${W}" height="${zh}" fill="transparent" data-tip="${esc(z.tip || `<b>${esc(z.name)}</b><br>${esc(kurz(z.wert))}`)}"/>`;
    });
    return s + "</svg>";
  }

  // ------------------------------------------------------------------ Tab: Ordnung (Paperless)

  _tab_ordnung() {
    const o = this._d.ordnung;
if (!o) return `<div class="leer">${this._d.fehler ? esc(this._d.fehler) : "Paperless wird zum ersten Mal gelesen – das dauert nach einem Neustart ein paar Minuten."}</div>`;
    if (this._nurAufgaben) return this._ordnungAufgaben(o);
    return this._ordnungHinweis() + this._arbeitHtml(o) + this._ordnungZahlen(o) + this._importeHtml();
  }

  // Woran gerade gearbeitet wird: je Dokument eine Zeile, blinkend, ohne Knöpfe
  _arbeitHtml(o) {
    const je = new Map();
    for (const x of o.arbeit || []) {
      const k = x.id || x.titel;
      if (!je.has(k)) je.set(k, { titel: x.titel, texte: [] });
      je.get(k).texte.push(x.text);
    }
    if (!je.size) return "";
    const liste = [...je.values()];
    return `<h3>Gerade in Arbeit (${liste.length})</h3>${liste.slice(0, 20).map((x) => `<div class="arb"><ha-icon icon="mdi:robot-outline"></ha-icon><div><b>${esc(x.titel || "Neues Dokument")}</b><div class="klein">${x.texte.map(esc).join(" · ")} …</div></div></div>`).join("")}${liste.length > 20 ? `<div class="klein">… und ${liste.length - 20} weitere</div>` : ""}`;
  }

  // Wie viel im Persönlichen Assistenten zu entscheiden ist – mit Sprung dorthin
  _ordnungHinweis() {
    const n = this._d.kennzahlen?.ordnung?.hinweise_offen || 0;
    return `<div class="hinweis plo-hin"><span>${n ? `<b>${n} ${n === 1 ? "Frage" : "Fragen"} an dich</b> im Persönlichen Assistenten unter „Zu tun“.` : "Keine offenen Fragen – Claude räumt von selbst auf."}</span> <button class="knopf flach" data-aktion="plo-oeffnen"><ha-icon icon="mdi:arrow-right"></ha-icon><span>Zum Assistenten</span></button></div>`;
  }

  // ---- Importe (ab 1.35.0): alles, was in Paperless liegt, nach dem Tag des Imports – nur ansehen und suchen
  async _importeLaden() {
    try { this._importe = (await this._ruf(DOMAIN, "ordnung_daten", { bereich: "importe" })).importe || []; } catch (_err) { this._importe = null; }
    this._render();
  }

  _importeHtml() {
    return `<h3>Importiert</h3>${this._importe === undefined ? '<div class="leer klein">Lade Liste …</div>' : !this._importe ? '<div class="leer klein">Die Liste ließ sich nicht laden – „Aktualisieren“ versucht es noch einmal.</div>'
      : `<input type="search" class="imp-suche" placeholder="Suchen: Titel, Absender, Typ, Tag" value="${esc(this._importSuche || "")}"><div class="imp-liste">${this._importListe()}</div>`}`;
  }

  _importListe() {
    const worte = String(this._importSuche || "").toLowerCase().split(/\s+/).filter(Boolean);
    const alle = (this._importe || []).filter((x) => { const t = `${x.titel} ${x.korrespondent} ${x.typ} ${(x.tags || []).join(" ")}`.toLowerCase(); return worte.every((w) => t.includes(w)); });
    if (!alle.length) return '<div class="leer klein">Nichts gefunden.</div>';
    let tag = "";
    const zeit = (x) => { const d = new Date(x.importiert); return Number.isNaN(d.getTime()) ? null : d; };
    const zeilen = alle.slice(0, this._importMax).map((x) => {
      const d = zeit(x);
      const t = d ? d.toLocaleDateString("de-DE", { weekday: "short", day: "2-digit", month: "2-digit", year: "numeric" }) : "ohne Datum";
      const kopf = t !== tag ? `<h4>${esc(t)}</h4>` : "";
      tag = t;
      return `${kopf}<div class="imp"><span class="klein imp-zeit">${d ? d.toLocaleTimeString("de-DE", { hour: "2-digit", minute: "2-digit" }) : "–"}</span><div><button class="link" data-imp="${esc(String(x.id))}">${esc(x.titel || `Dokument ${x.id}`)}</button><div class="klein">${[x.korrespondent, x.typ, ...(x.tags || [])].filter(Boolean).map(esc).join(" · ") || "ohne Angaben"}</div></div></div>`;
    }).join("");
    const rest = alle.length - this._importMax;
    return `<div class="klein">${alle.length} ${alle.length === 1 ? "Dokument" : "Dokumente"}, neueste zuerst</div>${zeilen}${rest > 0 ? `<button class="knopf flach" data-imp-mehr data-pebs-weiter>Weitere zeigen (${rest})</button>` : ""}`;
  }

  // Tippen im Suchfeld und „Weitere zeigen“ ändern nur die Liste – das Feld behält Fokus und Tastatur
  _importVerdrahten(root) {
    const liste = root.querySelector(".imp-liste");
    if (!liste) return;
    root.querySelector(".imp-suche").addEventListener("input", (ev) => { this._importSuche = ev.target.value; this._importMax = 50; liste.innerHTML = this._importListe(); });
    liste.addEventListener("click", (ev) => {
      if (ev.target.closest?.("[data-imp-mehr]")) { this._importMax += 100; liste.innerHTML = this._importListe(); return; }
      const id = ev.target.closest?.("[data-imp]")?.dataset.imp;
      if (id) this._importOeffnen(id);
    });
  }

  async _importOeffnen(id) {
    let dok = "";
    try { dok = (await this._ruf(ASSISTENT, "dokument_stand", { paperless_ids: [Number(id)] })).dokumente?.[id]?.dokument || ""; } catch (_err) { /* dann Paperless */ }
    if (dok) { await this._eingangOeffnen({ ansicht: "dokument", dokument: dok }); return; }
    const basis = this._d?.ordnung?.url;
    const link = basis ? `${basis}/documents/${id}/details` : "";
    if (await window.pebsAssistent?.ansehen?.(this._hass, { paperless_id: Number(id), titel: (this._importe || []).find((x) => String(x.id) === String(id))?.titel || `Paperless #${id}`, link })) return;
    if (link) window.open(link, "_blank", "noopener");
    else this._meldung("Der Persönliche Assistent kennt dieses Dokument nicht.");
  }

  _ordnungZahlen(o) {
    const k = o.kennzahlen || {};
    let teil = `<section class="kacheln">${this._kachel("Dokumente", fmtZahl(o.anzahl, 0), `${k.typen} Typen · ${k.tags} Tags · ${k.korrespondenten} Korrespondenten`, "mdi:file-document-multiple-outline")}
      ${this._kachel("Ordnungsgrad", `${o.ordnungsgrad} %`, "Typ, Korrespondent und sprechender Titel", "mdi:broom")}
      ${this._kachel("Posteingang", fmtZahl(k.posteingang, 0), "in Arbeit oder mit Frage", "mdi:inbox")}
      ${this._kachel("Ohne Typ / Korrespondent", `${k.ohne_typ} / ${k.ohne_korrespondent}`, `${k.ohne_tag} ohne Tag`, "mdi:tag-off-outline")}
      ${this._kachel("Mögliche Doppel", fmtZahl(k.doppelt, 0), `${k.dateinamen} Titel wie Dateinamen`, "mdi:content-duplicate")}
      ${k.sensibel ? this._kachel("Zugangsdaten als Dokument", fmtZahl(k.sensibel, 0), "Frage im Assistenten", "mdi:lock-alert-outline") : ""}</section>`;
    const jj = o.je_jahr || [];
    if (jj.length) teil += `<h3>Dokumente je Ausstellungsjahr</h3>${this._saeulen({ labels: jj.map((j) => j.jahr), kurz: (x) => fmtZahl(x, 0), lang: (x) => fmtZahl(x, 0), reihen: [{ name: "Dokumente", farbe: this._f("strom"), werte: jj.map((j) => j.anzahl) }] })}`;
    const mm = o.je_monat || [];
    if (mm.length) teil += `<h3>Neu abgelegt je Monat</h3>${this._saeulen({ labels: mm.map((m) => monat(m.monat)), hoehe: 180, kurz: (x) => fmtZahl(x, 0), lang: (x) => fmtZahl(x, 0), reihen: [{ name: "abgelegt", farbe: this._f("einspeisung"), werte: mm.map((m) => m.anzahl) }] })}`;
    teil += `<div class="zwei"><div><h4>Häufigste Typen</h4>${this._balkenH((o.je_typ || []).slice(0, 8).map((x) => ({ name: x.name, wert: x.anzahl, farbe: x.name === "ohne Typ" ? STATUS_FARBE.info : this._f("wp") })), { kurz: (x) => fmtZahl(x, 0), breiteName: 140, halb: true })}</div>
      <div><h4>Häufigste Korrespondenten</h4>${this._balkenH((o.je_korrespondent || []).slice(0, 8).map((x) => ({ name: x.name, wert: x.anzahl, farbe: x.name === "ohne Korrespondent" ? STATUS_FARBE.info : this._f("gas") })), { kurz: (x) => fmtZahl(x, 0), breiteName: 140, halb: true })}</div></div>`;
    return teil;
  }

  _ordnungAufgaben(o) {
    // Wichtige Befunde sind zugleich Hinweise (gleiche Kennung): abhaken wie „Zu tun“ (ab 1.26.0, vorher Erledigt und
    // Ignorieren) und Notiz direkt am Befund (ab 1.11.0)
    const hinweise = new Map((this._d.hinweise || []).filter((h) => h.bereich === "ordnung").map((h) => [h.id, h]));
    // Gerade zusammengeführt (ab 1.12.3): bleibt stehen, auch wenn der Befund danach verschwindet
    const fertig = (this._zfFertig || []).slice(0, 5);
    const meldungen = (this._plMeldungen || []).slice(0, 5);
    // Ab 1.32.0 getrennt: oben nur, was noch zu tun ist; Zurückgestelltes und Erledigtes je in einem zugeklappten Bereich
    // ganz unten. Ein abgehakter Befund bleibt oben, solange dazu noch ein Vorschlag auf dich wartet.
    const befunde = o.befunde || [];
    const stand = (b) => { const w = hinweise.get(b.id)?.antwort; return !w ? "offen" : w.zu ? "zu" : w.status === "spaeter" ? "spaeter" : "offen"; };
    const oben = befunde.filter((b) => stand(b) === "offen" || this._plWartet(b));
    const spaeter = befunde.filter((b) => stand(b) === "spaeter" && !oben.includes(b));
    const zu = befunde.filter((b) => stand(b) === "zu" && !oben.includes(b));
    const claude = (liste) => this._czMit(liste.map((b) => `pl-${b.id}`), liste.map((b) => [`ordnung:${b.titel}`, `hinweis:${b.id}`]));
    const meldung = (liste) => (liste.length ? `<div class="hinweis">${liste.map((t) => esc(t)).join("<br>")}</div>` : "");
    const rest = this._plOhneBefund(o);
    return `${this._nurAufgaben ? "" : `<h3>Was noch zu tun ist${claude(oben)}</h3>`}${this._plLeiste(o)}${meldung(fertig)}${meldung(meldungen)}
      ${oben.map((b) => this._befund(b, hinweise.get(b.id))).join("")}${rest || (oben.length ? "" : `<div class="leer klein">Keine Fragen offen.</div>`)}
      ${(o.vorschlaege || []).length ? `<h3>Vorschläge</h3><ul class="tipps">${o.vorschlaege.map((t) => `<li>${esc(t)}</li>`).join("")}</ul>
      ${PebsWeitergeben.knoepfe(this, { id: "ordnung:vorschlaege", titel: "Paperless aufräumen: Vorschläge", text: o.vorschlaege.map((t) => `• ${t}`).join("\n"), quelle: HERKUNFT, tags: ["Ordnung"] })}` : ""}
      ${this._plBereich("pl-spaeter", "Zurückgestellt", "mdi:alarm-snooze", spaeter.length, claude(spaeter), () => spaeter.map((b) => this._befund(b, hinweise.get(b.id), true)).join(""))}
      ${this._plErledigt(o, zu, hinweise, claude(zu))}`;
  }

  // Ein Befund: oben mit allem, was sich tun lässt; ruhig = unter „Zurückgestellt“ und „Erledigt“ nur Dokumente und Zustand
  _befund(b, h, ruhig = false) {
    const zu = !!h?.antwort?.zu;
    const neu = h?.antwort?.neu_dazu;
    return `<div class="befund" data-key="${esc(b.id)}" data-hinweis-id="${esc(b.id)}"><div class="b-kopf">${h ? this._hHaken(h) : ""}${ruhig ? "" : this._schwere(b.schwere)}<b>${esc(b.titel)}</b>${this._czMit([`pl-${b.id}`], `ordnung:${b.titel}`, `hinweis:${b.id}`)}<span class="chip">${b.anzahl}</span>${neu && !zu ? `<span class="chip wieder">wieder offen: ${neu} neu dazugekommen</span>` : ""}${b.ausgenommen ? `<span class="klein">· ${b.ausgenommen} bewusst so gelassen</span>` : ""}</div>${ruhig ? "" : `<p>${esc(b.text)}</p>`}
        ${zu && !ruhig ? `<div class="hinweis">Abgehakt – hier wartet aber noch etwas von Claude auf dich. Danach rutscht der Befund nach unten zu „Erledigt“.</div>` : ""}
        ${!ruhig && this._plHandOffen(b) ? "" : this._befundDoks(b)}
        ${!ruhig && (b.gruppen || []).length ? `<ul class="klein gruppen">${b.gruppen.map((g, i) => this._gruppe(b, g, i)).join("")}</ul>` : ""}
        ${ruhig ? "" : `${(b.eintraege || []).length ? this._plLeer(b) : (b.namen || []).length ? `<div class="klein">${b.namen.map(esc).join(", ")}</div>` : ""}${b.aktion ? this._plKnopf(b) : ""}${this._plHandPanel(b)}${this._plPanel(b)}${this._plPaareOhne(b)}`}${h ? this._antwortText(h) : ""}${this._bereichWg(`ordnung:${b.titel}`, `Paperless aufräumen: ${b.titel}`, ".befund")}${h ? this._antwortKnoepfe(h) : ""}</div>`;
  }

  // Fast gleiche Einträge: Zeile mit Auswahl „… behalten“ und Knopf „Zusammenführen“ (ab 1.12.0). Vorgeschlagen wird
  // der Eintrag mit den meisten Dokumenten. Ohne Kennungen (alte Daten) nur die Zeile.
  _gruppe(b, g, i) {
    const zeile = g.map((x) => `${esc(x.name)} (${x.anzahl})`).join(" ≈ ");
    const art = g[0]?.art;
    const ARTNAME = { korrespondent: "Korrespondent", typ: "Dokumenttyp", tag: "Tag" };
    if (!ARTNAME[art] || g.some((x) => x.id === undefined || x.id === null)) return `<li>${zeile}</li>`;
    const ziel = g.reduce((a, x) => (x.anzahl > a.anzahl ? x : a), g[0]);
    const schluessel = `${b.id}:${i}`;
    return `<li>${b.id === "ordnung_aehnliche_tags" ? "" : `${ARTNAME[art]}: `}${zeile}
      <div class="zusammen"><select data-ziel="${esc(schluessel)}" title="Dieser Eintrag bleibt, die anderen gehen in ihm auf">${g.map((x) => `<option value="${esc(String(x.id))}"${x === ziel ? " selected" : ""}>${esc(x.name)} behalten</option>`).join("")}</select>
      <button class="knopf flach" data-aktion="zusammenfuehren" data-gruppe="${esc(schluessel)}" data-ids="${esc(g.map((x) => x.id).join(","))}" title="Dokumente umstellen und die übrigen Schreibweisen in Paperless löschen"><ha-icon icon="mdi:call-merge"></ha-icon><span>Zusammenführen</span></button></div></li>`;
  }

  // Ab 1.12.3: erst ein Probelauf (ändert nichts) – die Rückfrage zeigt dann alles, was passiert: Dokumente, Unter-Tags,
  // Zuweisungsregel, Ansichten, Mailregeln, Workflows und was nicht übernommen werden kann. Der Knopf zeigt den Stand
  // („Wird geprüft …“, „Wird zusammengeführt …“, danach ✓ oder ✗ mit Grund).
  async _zusammenfuehren(el) {
    const schluessel = el.dataset.gruppe || "";
    const trenn = schluessel.lastIndexOf(":");
    const befund = (this._d.ordnung?.befunde || []).find((x) => x.id === schluessel.slice(0, trenn));
    const g = befund?.gruppen?.[Number(schluessel.slice(trenn + 1))];
    if (!g || !g.length) return undefined;
    const wahl = this.shadowRoot.querySelector(`select[data-ziel="${CSS.escape(schluessel)}"]`)?.value;
    const ziel = g.find((x) => String(x.id) === wahl) || g[0];
    const andere = g.filter((x) => x !== ziel);
    if (!andere.length) return undefined;
    const daten = { art: ziel.art, von: andere.map((x) => `#${x.id}`), nach: `#${ziel.id}` };
    const dienst = async (probelauf) => {
      const r = await this._hass.callWS({ type: "call_service", domain: DOMAIN, service: "paperless_zusammenfuehren", service_data: { ...daten, probelauf }, return_response: true });
      const erg = r?.response || r || {};
      if (erg.ok === false && erg.fehler) throw new Error(erg.fehler);
      return erg;
    };
    let plan = null;
    await this._sp.speichern(el, async () => {
      plan = await dienst(true); // wirft bei einem Hindernis – der Grund steht dann am Knopf
      return null; // keine ✓-Anzeige: gleich kommt die Rückfrage
    }, { laeuft: "Wird geprüft …", fehler: "✗ Geht so nicht" });
    if (!plan) return undefined;
    const liste = (xs) => (xs || []).map((t) => `• ${t}`).join("\n");
    const frage = `${andere.map((x) => `„${x.name}“`).join(" und ")} in „${ziel.name}“ zusammenführen?\n\n`
      + `Das passiert:\n${liste(plan.schritte)}${(plan.warnungen || []).length ? `\n\nGut zu wissen:\n${liste(plan.warnungen)}` : ""}`;
    if (!confirm(frage)) return undefined;
    return this._sp.speichern(el, async () => {
      const erg = await dienst(false);
      (this._zfFertig = this._zfFertig || []).unshift(`${erg.ok ? "✓" : "✗"} ${erg.meldung || "Zusammengeführt."}`);
      await this._laden();
      this._meldung(erg.meldung || "Zusammengeführt.");
      return erg.ok ? true : (erg.meldung || false);
    }, { laeuft: "Wird zusammengeführt …", ok: "✓ Zusammengeführt", fehler: "✗ Nicht zusammengeführt" });
  }

  // Dokumente eines Befunds: die ersten 8, der Rest zum Aufklappen (ab 1.12.0 kommen alle mit, vorher nur 8 Beispiele).
  // Aufgeklappt gehen alle Titel auch beim Kopieren und Teilen mit.
  _befundDoks(b) {
    const alle = (b.dokumente && b.dokumente.length ? b.dokumente : b.beispiele) || [];
    if (!alle.length) return "";
    if (b.id === "ordnung_posteingang" && alle[0].fehlt) return this._eingangZeilen(b, alle);
    const dokImAssistenten = (x) => this._eingang?.dok?.[String(x.id)]?.dokument;
    const link = (x) => (dokImAssistenten(x) ? `<button class="link" data-aktion="eingang-oeffnen" data-dok="${esc(dokImAssistenten(x))}" title="Im Persönlichen Assistenten öffnen">${esc(x.titel || x.id)}</button>`
      : x.url ? `<a href="${esc(x.url)}" target="_blank" rel="noopener"${ansehenMerkmal(x.id, x.titel, x.url)}>${esc(x.titel || x.id)}</a>` : esc(x.titel || x.id));
    const rest = alle.slice(8);
    const fehlt = Math.max(0, (b.anzahl || 0) - alle.length);
    const key = `ordnung-alle-${b.id}`;
    this._offenMerken();
    const mehr = rest.length
      ? `<details class="b-alle" data-hilfe="${esc(key)}"${this._hilfeOffen.has(key) ? " open" : ""}><summary>Alle ${b.anzahl} zeigen (+${rest.length + fehlt})</summary>${rest.map(link).join(" · ")}${fehlt ? ` … (+${fehlt})` : ""}</details>`
      : (fehlt ? ` … (+${fehlt})` : "");
    return `<div class="klein">${alle.slice(0, 8).map(link).join(" · ")}${mehr}</div>`;
  }

  // ------------------------------------------------------------------ Posteingang: je Dokument eine Zeile (ab 1.33.0)
  // Fakten statt Vermutungen: was gesetzt ist, was fehlt und warum, wo die Datei in Synology Drive liegt, offene Aufgaben
  // (pebs_assistent.dokument_stand) und beim Kassenzettel, ob jede Zeile in peBs Einkäufe steht (pebs_einkaeufe.bon_stand).
  // Antippen öffnet das Dokument im Persönlichen Assistenten, nicht in Paperless.

  async _eingangLaden() {
    // alle Befunde: Auch dort öffnet ein Titel das Dokument im Assistenten, wenn er es kennt
    // ab 1.34.0 dazu die Dokumente fertiger Aufträge – mit Absender, Typ und Tags von jetzt (paperless_liste)
    const auftrag = this._plDokIds();
    const ids = [...new Set([...(this._d?.ordnung?.befunde || []).flatMap((b) => (b.dokumente || []).map((x) => x.id)), ...auftrag])];
    if (!ids.length || !this._hass) return;
    if (this._eingangLaeuft) { this._eingangNochmal = true; return; }
    this._eingangLaeuft = true;
    const hole = async (domain, service) => {
      if (!this._hass.services?.[domain]?.[service]) return null;
      try { return await this._ruf(domain, service, { paperless_ids: ids }); } catch (_err) { return null; }
    };
    const holeJetzt = async () => {
      if (!auftrag.length || !this._hass.services?.[ASSISTENT]?.paperless_liste) return null;
      try { return await this._ruf(ASSISTENT, "paperless_liste", { ids: auftrag, anzahl: 100, textlaenge: 0 }); } catch (_err) { return null; }
    };
    const [dok, bon, jetzt] = await Promise.all([hole(ASSISTENT, "dokument_stand"), hole("pebs_einkaeufe", "bon_stand"), holeJetzt()]);
    this._eingangLaeuft = false;
    if (this._eingangNochmal) { this._eingangNochmal = false; setTimeout(() => this._eingangLaden(), 0); }
    const neu = { dok: dok?.dokumente || null, bon: bon?.bons || null, jetzt: jetzt?.dokumente ? Object.fromEntries(jetzt.dokumente.map((x) => [String(x.paperless_id), x])) : null };
    const stand = JSON.stringify(neu);
    if (stand === this._eingangText) return;
    this._eingangText = stand;
    this._eingang = neu;
    this._render();
  }

  _eingangZeilen(b, alle) {
    const st = this._eingang || {};
    const punkt = E_PUNKT;
    const WOHER = { absender_typ: "vom selben Absender und Typ", typ: "vom selben Dokumenttyp", absender: "vom selben Absender" };
    const wartet = new Set(this._plAuftraege(b).flatMap((x) => this._plVorschlaege(x, true).flatMap(([v]) => v.dokumente || [])).map((x) => Number(x?.id ?? x?.paperless_id ?? x)));
    return `<div class="eingang">${alle.map((d) => {
      const dok = st.dok?.[String(d.id)];
      const punkte = [];
      punkte.push(d.korrespondent ? punkt(true, `Absender: ${esc(d.korrespondent)}`) : punkt(false, "Absender fehlt – es ist kein Korrespondent eingetragen"));
      punkte.push(d.typ ? punkt(true, `Dokumenttyp: ${esc(d.typ)}`) : punkt(false, "Dokumenttyp fehlt – es ist keiner eingetragen"));
      if ((d.tags || []).length) punkte.push(punkt(true, `Tag: ${d.tags.map(esc).join(", ")}`));
      else {
        const v = d.tag_auswahl;
        const setzen = !!this._hass?.services?.pyscript?.paperless_ordnung_tags_setzen;
        punkte.push(punkt(false, `<b>Tag fehlt</b> – es ist kein inhaltlicher Tag eingetragen${d.fehlt.filter((f) => f !== "titel").length > 1 ? "" : "; nur deshalb liegt es noch hier"}.${v
          ? ` Andere Dokumente ${WOHER[v.grund] || ""} tragen: ${v.tags.map((t) => `„${esc(t.name)}“ (${t.anzahl} von ${v.von})`).join(", ")}.${setzen ? ` Welcher passt?<div class="knoepfe klein">${v.tags.map((t) => `<button class="knopf flach" data-aktion="eingang-tag" data-pid="${esc(d.id)}" data-name="${esc(t.name)}"><ha-icon icon="mdi:tag-plus-outline"></ha-icon><span>„${esc(t.name)}“ setzen</span></button>`).join("")}</div>` : ""} Passt keiner, vergibt ihn unten „Claude: Fehlendes ergänzen“.`
          : ""}`));
      }
      if (wartet.has(Number(d.id))) punkte.push(punkt(null, "Vorschlag von Claude steht unten – dein OK fehlt noch"));
      if ((d.fehlt || []).includes("titel")) punkte.push(punkt(false, "Der Titel sieht aus wie ein Dateiname"));
      punkte.push(...this._dokOrte(d, punkt));
      const fehlt = punkte.filter((x) => x.startsWith('<li class="fehlt"')).length;
      const offen = punkte.filter((x) => x.startsWith('<li class="offen"')).length;
      const urteil = fehlt ? `<span class="chip fehlt">${fehlt} offen</span>` : offen ? `<span class="chip">läuft</span>` : `<span class="chip gut">alles in Ordnung</span>`;
      const titel = `${esc(d.titel || `Dokument ${d.id}`)}${d.datum ? ` <span class="klein">${esc(datum(d.datum))}</span>` : ""}`;
      return `<div class="e-dok"><div class="e-kopf">${dok ? `<button class="link" data-aktion="eingang-oeffnen" data-dok="${esc(dok.dokument)}" title="Im Persönlichen Assistenten öffnen">${titel}</button>` : `<b>${titel}</b>`}${urteil}</div>
        <ul class="klein e-punkte">${punkte.join("")}</ul>${!d.fehlt.length ? `<div class="klein">Vollständig – Home Assistant nimmt es von selbst aus dem Posteingang. Hast du es selbst dorthin zurückgelegt, bleibt es liegen.</div>` : ""}</div>`;
    }).join("")}</div>`;
  }

  // Wo ein Dokument noch angekommen ist: Synology Drive, Aufgaben, Einkäufe (für Posteingang und fertige Aufträge)
  _dokOrte(d, punkt) {
    const st = this._eingang || {};
    const dok = st.dok?.[String(d.id)];
    const bon = st.bon?.[String(d.id)];
    const kassenzettel = bon || /kassen(bon|zettel)|quittung/i.test(`${d.typ} ${d.titel}`);
    const punkte = [];
    if (st.dok) {
      if (!dok) punkte.push(punkt("info", `Kam nicht über den Persönlichen Assistenten – er kennt es nicht und hat es nicht nach Synology Drive gelegt.${d.url ? ` <a href="${esc(d.url)}" target="_blank" rel="noopener">In Paperless ansehen</a>` : ""}`));
      else {
        punkte.push(dok.drive ? punkt(true, `Synology Drive${dok.einsortiert ? "" : " (noch nicht einsortiert)"}: ${esc(dok.drive)}`) : punkt(false, "Liegt nicht in Synology Drive"));
        if (!dok.ausgewertet) punkte.push(punkt(null, "Von Claude noch nicht ausgewertet"));
        else punkte.push(dok.aufgaben ? punkt(null, `${dok.aufgaben} offene Aufgabe${dok.aufgaben === 1 ? "" : "n"}`) : punkt(true, "Keine offenen Aufgaben"));
      }
    }
    if (st.bon && kassenzettel) {
      const nie = bon ? "" : keinEinkauf(d);
      if (!bon && nie) punkte.push(punkt("info", nie));
      else if (!bon) punkte.push(punkt(false, "Kassenzettel ist nicht in Einkäufe angekommen"));
      else {
        const u = bon.unlesbar || [];
        const n = bon.zeilen;
        punkte.push(bon.zaehlt ? punkt(true, `Kassenzettel in Einkäufe: ${n} Zeile${n === 1 ? "" : "n"}`) : punkt(null, "Kassenzettel in Einkäufe, zählt dort nicht mit (so eingestellt)"));
        punkte.push(bon.stimmt ? punkt(true, `Summe stimmt: ${eur(bon.summe)}`) : punkt(false, `Summe stimmt nicht: auf dem Bon ${eur(bon.summe)}, Abweichung ${eur(bon.differenz)}`));
        if ((bon.artikel || []).length) {
          const auf = `<ul>${bon.artikel.map((q) => `<li>${esc(q.name)}, ${eur(q.preis)} → <b>${esc(q.kategorie)}</b></li>`).join("")}</ul><button class="link" data-aktion="eingang-bon" data-bon="${esc(bon.bon)}">Kassenzettel in Einkäufe öffnen</button>`;
          const key = `e-art-${d.id}`; // bis 5 Zeilen gleich sichtbar, sonst zugeklappt
          this._offenMerken();
          punkte.push(punkt("info", bon.artikel.length <= 5 ? `So zählt es in Einkäufe:${auf}` : `<details class="pl-details" data-hilfe="${esc(key)}"${this._hilfeOffen.has(key) ? " open" : ""}><summary>So zählen die ${bon.artikel.length} Artikel in Einkäufe</summary>${auf}</details>`));
        }
        if (!u.length) punkte.push(punkt(true, "Jede Zeile gelesen"));
        else punkte.push(punkt(bon.liest_neu ? null : false, `<b>${u.length} von ${n} Zeilen nicht lesbar:</b> ${u.map((x) => `Zeile ${x.nr} (${eur(x.preis)})`).join(", ")}${bon.liest_neu ? " – Claude liest sie gerade noch einmal am Bild" : ""}<div class="knoepfe klein"><button class="knopf" data-aktion="eingang-zeilen"><ha-icon icon="mdi:receipt-text-edit-outline"></ha-icon><span>Zeilen mit Bild eintragen</span></button></div>`));
      }
    }
    return punkte;
  }

  // ------------------------------------------------------------------ Fertige Aufträge: Fakten je Dokument (ab 1.34.0)
  // Wunsch vom 29.12.2026: bei jedem Dokument eines Auftrags sehen, welches es ist, was Claude gemacht hat und wie es jetzt
  // in Paperless und Einkäufe steht – auch wenn nichts zu ändern war („Schon erledigt“).

  _plDokIds() {
    const alle = (this._plListe || []).flatMap((f) => (f.auftraege || []).filter((x) => x.paperless && x.paperless.was !== "doppel" && x.status === "beantwortet").slice(-3).reverse());
    return [...new Set(alle.flatMap((x) => (x.paperless.dokumente || []).map(Number)))].slice(0, 100);
  }

  _plFakten(x) {
    const ids = (x.paperless?.dokumente || []).map(Number);
    if (!ids.length || x.paperless.was === "doppel" || this._plInArbeit(x)) return "";
    const st = this._eingang || {};
    const pe = x.paperless_ergebnis || {};
    const punkt = E_PUNKT;
    let ergaenzt = 0;
    let probleme = 0;
    const zeilen = ids.map((id) => {
      const j = st.jetzt?.[String(id)];
      const dok = st.dok?.[String(id)];
      const g = (pe.geaendert || []).filter((y) => Number(y.paperless_id) === id);
      const f = (pe.fehler || []).filter((y) => Number(y.paperless_id) === id);
      const u = (pe.uebersprungen || []).filter((y) => Number(y.paperless_id) === id);
      const s = ((x.paperless_plan || {}).so_lassen || []).find((y) => Number(y.paperless_id) === id);
      const punkte = [];
      if (f.length) { probleme += 1; punkte.push(...f.map((y) => punkt(false, `Nicht geklappt: ${esc(y.text || "")}`))); }
      if (g.length) {
        ergaenzt += 1;
        punkte.push(...g.map((y) => punkt(!y.zurueck || "info", `<b>${x.hand ? "Von Hand" : "Claude hat"} eingetragen:</b> ${esc(y.text || "")}${y.herkunft ? ` (${esc(y.herkunft)})` : ""}${y.zurueck ? " – wieder zurückgenommen" : ""}`)));
      } else if (!f.length) punkte.push(punkt("info", `<b>Nichts geändert</b>${s?.grund ? `: ${esc(s.grund)}` : u[0]?.grund ? `: ${esc(u[0].grund)}` : " – es war schon alles eingetragen"}`));
      const d = { id, titel: j?.titel || g[0]?.titel || dok?.titel || "", typ: j?.dokumenttyp || "", tags: [] };
      if (j) {
        d.tags = (j.tags || []).filter((t) => !E_STATUS_TAGS.includes(String(t).toLowerCase()));
        punkte.push(punkt(!!j.korrespondent, j.korrespondent ? `Absender: ${esc(j.korrespondent)}` : "Absender fehlt"));
        punkte.push(punkt(!!j.dokumenttyp, j.dokumenttyp ? `Dokumenttyp: ${esc(j.dokumenttyp)}` : "Dokumenttyp fehlt"));
        punkte.push(punkt(d.tags.length ? true : s ? "info" : false, d.tags.length ? `Tags: ${d.tags.map(esc).join(", ")}` : s ? "Kein inhaltlicher Tag – bewusst so gelassen" : "Tag fehlt"));
      } else if (st.jetzt) punkte.push(punkt("info", "Liegt nicht mehr in Paperless (gelöscht oder im Papierkorb)"));
      if (j || !st.jetzt) if ((d.fehlt || []).includes("titel")) punkte.push(punkt(false, "Der Titel sieht aus wie ein Dateiname"));
      punkte.push(...this._dokOrte(d, punkt));
      const fehlt = punkte.filter((y) => y.startsWith('<li class="fehlt"')).length;
      const titel = `${esc(d.titel || `Dokument ${id}`)}${j?.datum ? ` <span class="klein">${esc(datum(j.datum))}</span>` : ""}`;
      const kopf = dok ? `<button class="link" data-aktion="eingang-oeffnen" data-dok="${esc(dok.dokument)}" title="Im Persönlichen Assistenten öffnen">${titel}</button>` : `<b>${this._plDok(id, d.titel, j?.link || "")}</b>`;
      return `<div class="e-dok"><div class="e-kopf">${kopf}${fehlt ? `<span class="chip fehlt">${fehlt} offen</span>` : j ? `<span class="chip gut">vollständig</span>` : ""}</div><ul class="klein e-punkte">${punkte.join("")}</ul></div>`;
    });
    const n = ids.length;
    const rest = n - ergaenzt - probleme;
    const summe = [ergaenzt ? `${ergaenzt} ergänzt` : "", rest > 0 ? `${rest} unverändert` : "", probleme ? `${probleme} mit Fehler` : ""].filter(Boolean).join(", ");
    const key = `pl-fakten-${x.id}`;
    this._offenMerken();
    const mehr = zeilen.length > 5 ? `<details class="pl-details" data-hilfe="${esc(key)}"${this._hilfeOffen.has(key) ? " open" : ""}><summary>Weitere ${zeilen.length - 5} zeigen</summary><div class="eingang">${zeilen.slice(5).join("")}</div></details>` : "";
    return `<div class="klein"><b>${n} Dokument${n === 1 ? "" : "e"} geprüft: ${summe}</b> – so stehen sie jetzt da:</div><div class="eingang">${zeilen.slice(0, 5).join("")}</div>${mehr}`;
  }

  async _eingangBon(bon) {
    const pe = window.pebsEinkaeufe;
    const ok = pe?.oeffnen ? await pe.oeffnen(this._hass, { bon }) : false;
    if (ok === false) this._meldung("Die Karte von Einkäufe steht auf keinem Dashboard.");
  }

  async _eingangOeffnen(ziel) {
    const pa = window.pebsAssistent;
    const ok = pa?.oeffnen ? await pa.oeffnen(this._hass, { ...ziel, zurueck: location.pathname + location.search, zurueckText: this._nurAufgaben ? "Zurück zu „Zu tun“" : "Zurück zur Paperless-Ordnung", herkunft: "Paperless-Ordnung" }) : false;
    if (!ok) this._meldung("Die Karte des Persönlichen Assistenten steht auf keinem Dashboard.");
  }

  // Den vorgeschlagenen (vorhandenen) Tag setzen – danach nimmt die Regel das Dokument aus dem Posteingang
  async _eingangTag(el) {
    return this._sp.speichern(el, async () => {
      const r = await this._ruf("pyscript", "paperless_ordnung_tags_setzen", { zuordnung: { [el.dataset.pid]: [el.dataset.name] }, notiz: "Paperless-Ordnung: Posteingang" });
      if (typeof r.fehler === "string" && r.fehler) return r.fehler;
      const p = await this._ruf(DOMAIN, "paperless_pruefen", {});
      await this._laden();
      return p.ok !== false;
    }, { laeuft: "Wird gesetzt …", ok: "✓ Tag gesetzt", fehler: "✗ Nicht gesetzt" });
  }

  // ------------------------------------------------------------------ Paperless aufräumen lassen (ab 1.15.0)
  // Knöpfe „Claude: …“ je Befund geben die Dokumente als Auftrag an den peBs Assistenten (pebs_assistent.paperless_auftrag,
  // Schlüssel pl-<Befund>). Stand, Antwort, Ergebnis und Vorschläge kommen über den Websocket pebs_assistent/fragen.

  async _ruf(domain, service, daten) {
    const r = await this._hass.callWS({ type: "call_service", domain, service, service_data: daten, return_response: true });
    return (r && r.response) || r || {};
  }

  get _plDa() { return !!this._hass?.services?.[ASSISTENT]?.paperless_auftrag; }

  async _plFragenLaden() {
    clearTimeout(this._plUhr);
    if (!this._hass || this._plLaedt || !this._plDa) return;
    this._plLaedt = true;
    let liste = null;
    try {
      const r = await this._hass.callWS({ type: "pebs_assistent/fragen", herkunft: HERKUNFT });
      liste = ((r && r.fragen) || []).filter((f) => String(f.schluessel || "").startsWith("pl-"));
      this._plSofort = r ? r.sofort !== false : true;
      this._plNaechster = (r && r.naechster_lauf) || "";
    } catch (err) {
      liste = null; // ohne Recht (Assistent nur für Administratoren) oder ältere Fassung: kein Bereich
    }
    this._plLaedt = false;
    const neu = JSON.stringify(liste);
    const offen = (liste || []).some((f) => (f.auftraege || []).some((x) => x.paperless && (PL_OFFEN.includes(x.status) || x.paperless_stand === "laeuft")));
    if (neu !== this._plStand) {
      const vorher = this._plStand;
      this._plStand = neu;
      this._plListe = liste;
      this._eingangLaden(); // Fakten zu den Dokumenten der Aufträge (ab 1.34.0)
      if (vorher !== undefined || liste?.length) this._render();
    }
    if (offen && this.isConnected !== false) this._plUhr = setTimeout(() => this._plFragenLaden(), 15000);
  }

  _plFinden(id) {
    for (const f of this._plListe || []) for (const x of f.auftraege || []) if (x.id === id) return x;
    return null;
  }

  // ---- Offen und erledigt trennen (ab 1.32.0). Ein Auftrag kann beides haben: Offene Vorschläge stehen oben beim
  // Befund, was daraus schon eingetragen, übernommen oder verworfen ist, unten unter „Erledigt“.

  _plVorschlaege(x, offen) {
    return ((x.paperless_plan || {}).vorschlaege || []).map((v, i) => [v, i]).filter(([v]) => (!v.erledigt && !v.verworfen) === offen);
  }

  // Antwort noch nicht gesehen (bzw. gerade erst gezeigt) – bis zur ersten Entscheidung dazu
  _plNeu(x) {
    return x.status === "beantwortet" && (!x.gelesen || PebsWeitergeben.neuGezeigt.has(x.id))
      && !(this._plVorschlaege(x, false).length && !this._plVorschlaege(x, true).length);
  }

  _plInArbeit(x) { return PL_OFFEN.includes(x.status) || (x.status === "beantwortet" && x.paperless_stand === "laeuft"); }

  _plLassen(x, b) {
    return ((x.paperless_plan || {}).so_lassen || []).filter((s) => (b.dokumente || []).some((d) => d.id === s.paperless_id));
  }

  // Nicht geklappt: bleibt beim Befund stehen, bis es einen neueren Auftrag gibt oder er entfernt wird
  _plFehler(x, b) {
    return !this._plInArbeit(x) && !["beantwortet", "abgebrochen"].includes(x.status) && !!(b.dokumente || []).length && this._plAuftraege(b)[0]?.id === x.id;
  }

  // Was an einem Auftrag noch offen ist (b = sein Befund; ohne Dokumente, wenn es ihn nicht mehr gibt)
  _plOffen(x, b) {
    return this._plInArbeit(x) || this._plNeu(x) || this._plFehler(x, b) || !!this._plVorschlaege(x, true).length || !!this._plLassen(x, b).length;
  }

  _plWartet(b) { return this._plAuftraege(b).some((x) => this._plOffen(x, b)); }

  _plHatErledigtes(x, b) {
    if (this._plInArbeit(x) || this._plNeu(x)) return !!this._plVorschlaege(x, false).length;
    return !this._plOffen(x, b) || !!x.paperless_ergebnis || !!this._plVorschlaege(x, false).length;
  }

  // Ganz fertig: beantwortet, eingetragen, ohne Fehler, und es wartet nichts mehr auf eine Entscheidung
  _plGanzFertig(x, b) {
    return x.status === "beantwortet" && !this._plInArbeit(x) && !(x.paperless_ergebnis?.fehler || []).length
      && !this._plVorschlaege(x, true).length && !this._plLassen(x, b).length;
  }

  // Überschrift eines Auftrags: „Posteingang abarbeiten – …“, fertig „Posteingang abgearbeitet – …“ (ab 1.32.1)
  _plText(x, b) {
    const text = String(x.text || "");
    const alt = this._plGanzFertig(x, b) ? Object.keys(PL_FERTIG).find((t) => text.startsWith(t)) : null;
    return alt ? PL_FERTIG[alt] + text.slice(alt.length) : text;
  }

  _plName(f) { return BEFUND_NAMEN[String(f.schluessel).slice(3)] || String(f.titel || "").replace(/^Paperless aufräumen: /, ""); }

  // Offenes zu Befunden, die es nicht mehr gibt (z. B. ein Vorschlag, dessen Dokumente schon Tags haben)
  _plOhneBefund(o) {
    const da = new Set((o.befunde || []).map((b) => `pl-${b.id}`));
    return (this._plListe || []).filter((f) => !da.has(f.schluessel)).map((f) => {
      const panel = this._plPanel({ id: String(f.schluessel).slice(3), titel: "", dokumente: [] });
      return panel ? `<div class="befund" data-key="${esc(f.schluessel)}"><div class="b-kopf"><b>${esc(this._plName(f))}</b>${this._czMit([f.schluessel])}</div>${panel}</div>` : "";
    }).join("");
  }

  // Zugeklappter Bereich wie „Erledigt“ bei den Hinweisen: Knopf oben und unten, Anzahl nur in Klammern
  _plBereich(key, titel, icon, n, claude, inhalt, auchLeer = false) {
    if (!n && !auchLeer) return "";
    this._hBereich = this._hBereich || new Set();
    const auf = this._hBereich.has(key);
    const oben = `<button class="aufklapp bereich" data-aktion="h-bereich" data-wert="${key}" data-anker="h-bereich:${key}"${PebsKlappen.kopf(auf, true)} aria-expanded="${auf}"><ha-icon icon="${icon}"></ha-icon><span class="ek-text">${titel}${n ? ` (${n})` : ""}${claude}</span></button>`;
    return auf ? `${oben}${inhalt()}${PebsKlappen.fuss(`data-aktion="h-bereich" data-wert="${key}"`, `„${titel}“ zuklappen`)}` : oben;
  }

  // „Erledigt“ ganz unten: abgehakte Befunde, fertige Aufträge (je Auftrag eine Zeile zum Aufklappen, mit „Rückgängig“)
  // und was gelöscht, behalten oder bewusst so gelassen wurde
  _plErledigt(o, zu, hinweise, claude) {
    const da = new Map((o.befunde || []).map((b) => [`pl-${b.id}`, b]));
    const gruppen = (this._plListe || []).map((f) => {
      const b = da.get(f.schluessel) || { id: String(f.schluessel).slice(3), titel: "", dokumente: [] };
      return { f, b, liste: this._plAuftraege(b).filter((x) => this._plHatErledigtes(x, b)) };
    }).filter((g) => g.liste.length);
    const verwaltet = this._plVerwaltet(o);
    const n = zu.length + gruppen.reduce((m, g) => m + g.liste.length, 0);
    return this._plBereich("pl-erledigt", "Erledigt", "mdi:check-all", n, claude, () => {
      this._offenMerken();
      return `${zu.map((b) => this._befund(b, hinweise.get(b.id), true)).join("")}${gruppen.map((g) => `<div class="befund pl-fertig" data-key="${esc(g.f.schluessel)}:fertig"><div class="b-kopf"><ha-icon icon="mdi:check-circle-outline"></ha-icon><b>${esc(this._plName(g.f))}</b><span class="klein">· von Claude${g.liste.some((x) => x.hand) ? " bzw. von Hand" : ""} erledigt</span></div>${g.liste.map((x) => {
        const key = `pl-fertig-${x.id}`;
        return `<details class="pl-details" data-hilfe="${esc(key)}"${this._hilfeOffen.has(key) ? " open" : ""}><summary>${esc(this._plText(x, g.b))} <span class="klein">· ${x.status === "beantwortet" && !this._plInArbeit(x) && !this._plGanzFertig(x, g.b) ? "teilweise " : ""}${esc(this._plStandText(x))}</span></summary>${this._plKarte(x, g.b, true)}</details>`;
      }).join("")}</div>`).join("")}${verwaltet}`;
    }, !!verwaltet);
  }

  _plAuftraege(b) {
    const f = (this._plListe || []).find((x) => x.schluessel === `pl-${b.id}`);
    return f ? (f.auftraege || []).filter((x) => x.paperless).slice().reverse() : [];
  }

  _plLeiste(o) {
    const stand = o.stand ? `${datum(o.stand)} ${String(o.stand).slice(11, 16)}` : "";
    return `<div class="pl-leiste"><button class="knopf flach" data-aktion="pl-pruefen" data-pebs-ak data-pebs-ak-text="Wird geprüft …|Geprüft|Nicht geprüft" title="Nur die Paperless-Übersicht neu lesen und die Befunde neu zählen – schneller als Aktualisieren"><ha-icon icon="mdi:refresh"></ha-icon><span>Nochmals prüfen</span></button>${stand ? `<span class="klein">Zuletzt geprüft: ${esc(stand)}</span>` : ""}</div>`;
  }

  _plKnopf(b) {
    if (!this._plDa) return `<div class="klein pl-hinweis">Aufräumen durch Claude braucht peBs Assistent ab 1.39.</div>`;
    const offen = this._plAuftraege(b).some((x) => PL_OFFEN.includes(x.status));
    const n = b.aktion.was === "doppel" ? (b.doppel_gruppen || []).length : (b.dokumente || []).length;
    if (!PL_FRAGE[b.aktion.was]) return "";
    return `<div class="pl-aktion"><button class="knopf" data-aktion="pl-claude" data-befund="${esc(b.id)}"${offen || !n ? " disabled" : ""} title="${esc(offen ? "Claude ist schon beauftragt" : PL_FRAGE[b.aktion.was](n))}"><ha-icon icon="mdi:robot-outline"></ha-icon><span>Claude noch einmal versuchen lassen</span></button>${this._plHandKnopf(b)}${offen ? `<span class="klein">Claude ist beauftragt …</span>` : ""}</div>`;
  }

  async _plStarten(el) {
    const b = (this._d.ordnung?.befunde || []).find((x) => x.id === el.dataset.befund);
    if (!b || !b.aktion || !PL_FRAGE[b.aktion.was]) return undefined;
    const doppel = b.aktion.was === "doppel";
    const ids = (b.dokumente || []).map((d) => d.id);
    const n = doppel ? (b.doppel_gruppen || []).length : ids.length;
    const sofort = this._plSofort === false ? "\n\nOhne Token für den Sofort-Start kommt Claude beim nächsten geplanten Lauf dran." : "";
    if (!n || !confirm(`${PL_FRAGE[b.aktion.was](n)}${sofort}\n\nJetzt an Claude geben?`)) return undefined;
    return this._sp.speichern(el, async () => {
      const r = await this._ruf(ASSISTENT, "paperless_auftrag", {
        aktion: "neu", was: b.aktion.was, ...(doppel ? { gruppen: b.doppel_gruppen } : { dokumente: ids }), herkunft: HERKUNFT,
        schluessel: `pl-${b.id}`, titel: `Paperless aufräumen: ${b.titel}`, kontext: `${b.titel}: ${b.text}`,
        pfad: `${window.location.pathname}${window.location.search}`.slice(0, 300), wann: "sofort",
      });
      if (!r.ok) return r.fehler || false;
      this._plMeldung(r.hinweis || "An Claude gegeben.");
      await this._plFragenLaden();
      return true;
    }, { laeuft: "Wird beauftragt …", ok: "✓ Beauftragt", fehler: "✗ Nicht beauftragt" });
  }

  _plMeldung(text) {
    (this._plMeldungen = this._plMeldungen || []).unshift(text);
    this._plMeldungen = this._plMeldungen.slice(0, 5);
    this._render();
  }

  _plStandText(x) {
    const zt = PebsWeitergeben.zeitText;
    if (x.hand) return `von Hand eingetragen ${zt(x.beantwortet)}`; // „Von Hand zuordnen“ (ab 1.16.0)
    if (x.status === "geplant") return `geplant für ${zt(x.faellig)}`;
    if (x.status === "faellig") return this._plSofort === false || x.wann === "lauf" ? `kommt beim nächsten Lauf dran${this._plNaechster ? ` (${zt(this._plNaechster)})` : ""}` : "Claude wird gestartet …";
    if (x.status === "laeuft") return `Claude arbeitet daran${x.gestartet ? ` (seit ${zt(x.gestartet)})` : ""}`;
    if (x.status === "beantwortet") return x.paperless_stand === "laeuft" ? "wird in Paperless eingetragen …" : `erledigt ${zt(x.beantwortet)}`;
    if (x.status === "abgebrochen") return "abgebrochen";
    return x.fehler || "nicht erledigt";
  }

  _plTitel(id) {
    if (!this._plTitelMap) this._plTitelMap = new Map();
    const m = this._plTitelMap;
    if (!m.size || m.__stand !== this._d?.stand) {
      m.clear();
      (this._d.ordnung?.befunde || []).forEach((b) => (b.dokumente || []).forEach((d) => m.set(d.id, d)));
      m.__stand = this._d?.stand;
    }
    return m.get(Number(id)) || null;
  }

  _plDok(id, titel = "", link = "") {
    const d = this._plTitel(id);
    const t = titel || d?.titel || `#${id}`;
    const basis = this._d?.ordnung?.url;
    const url = link || d?.url || (basis ? `${basis}/documents/${Number(id)}/details` : "");
    return url ? `<a href="${esc(url)}" target="_blank" rel="noopener"${ansehenMerkmal(id, t, url)}>${esc(t)}</a>` : esc(t);
  }

  // ------------------------------------------------------------------ Doppel nebeneinander (ab 1.120.0)
  // Wunsch des Nutzers vom 2.1.2027: Doppelpfeil rechts, beide Dokumente laden, Tipp auf links oder rechts entscheidet
  // gleich – ohne Rückfrage, dafür mit „Rückgängig“. Die Vorschau kommt aus der Karte des Assistenten (this.vorschau).

  get _plPaare() { return (this._plPaarAuf = this._plPaarAuf || new Set()); }

  _plPaarHtml(key, text, ids, daten, rat = 0, grund = "", knoepfe = "") {
    if (!this.vorschau) return `<li>${text}${knoepfe}</li>`;
    const auf = this._plPaare.has(key);
    const wo = Object.entries(daten).map(([k, w]) => ` data-${k}="${esc(w)}"`).join("");
    const kopf = `<div class="pl-paar-kopf" data-aktion="pl-paar" data-key="${esc(key)}" role="button" tabindex="0" aria-expanded="${auf}" title="${auf ? "Zuklappen" : "Beide nebeneinander ansehen"}"><span>${text}</span><ha-icon icon="mdi:chevron-double-${auf ? "up" : "down"}"></ha-icon></div>`;
    if (!auf) return `<li class="pl-paar" data-key="paar-${esc(key)}">${kopf}${knoepfe}</li>`;
    const seite = (id) => {
      const d = this._plTitel(id);
      const pfad = this.vorschau.pfad({ paperless_id: id });
      const empfohlen = id === rat;
      return `<div class="dub-seite"><button class="knopf dub-wahl${empfohlen || !rat ? "" : " flach"}" data-aktion="pl-behalten" data-wahl="${id}"${wo}><ha-icon icon="mdi:check"></ha-icon><span>Dieses behalten</span></button>
        <div><b>${esc(d?.titel || `Dokument ${id}`)}</b></div><div class="klein">Nr. ${id}${d?.datum ? ` · ${esc(datum(d.datum))}` : ""}${empfohlen ? ` · <b>Empfehlung von Claude</b>${grund ? `: ${esc(grund)}` : ""}` : ""}</div>
        ${pfad ? `<div class="ent-dok" data-ent-dok="${esc(pfad)}" data-ent-dok-key="${esc(`pl-paar:${key}:${id}`)}"></div>` : `<div class="klein">Ansehen dürfen es nur Administratoren.</div>`}</div>`;
    };
    return `<li class="pl-paar auf" data-key="paar-${esc(key)}">${kopf}<div class="dub-paar">${ids.map(seite).join("")}</div>
      <div class="knoepfe"><button class="knopf flach" data-aktion="pl-behalten" data-wahl="beide"${wo}><ha-icon icon="mdi:content-copy"></ha-icon><span>${ids.length > 2 ? "Alle" : "Beide"} behalten</span></button></div>
      <div class="pl-paar-zu" data-aktion="pl-paar" data-key="${esc(key)}" role="button" tabindex="0"><ha-icon icon="mdi:chevron-double-up"></ha-icon>Zuklappen</div></li>`;
  }

  // Mögliche Doppel, zu denen Claude (noch) nichts vorgeschlagen hat – ebenso zum Vergleichen und Entscheiden
  _plPaareOhne(b) {
    if (!this.vorschau || b.aktion?.was !== "doppel") return "";
    const belegt = new Set(this._plAuftraege(b).flatMap((x) => (this._plInArbeit(x) ? x.paperless.dokumente || [] 
      // schon Entschiedenes steht bis zum nächsten Prüfen noch im Befund – nicht noch einmal fragen
      : ((x.paperless_plan || {}).vorschlaege || []).filter((v) => !v.verworfen && !v.wieder_da).flatMap((v) => [v.behalten, ...(v.loeschen || [])]))));
    const frei = (b.doppel_gruppen || []).filter((g) => !g.some((id) => belegt.has(id)));
    if (!frei.length) return "";
    return `<div class="pl-vorschlaege"><b>Ohne Vorschlag von Claude – du entscheidest</b><ul class="klein">${frei.map((g) => this._plPaarHtml(`g${g.join("-")}`, `Doppel? ${g.map((id) => this._plDok(id)).join(" – ")}`, g, { befund: b.id, gruppe: g.join(",") })).join("")}</ul></div>`;
  }

  async _plBehalten(el) {
    const { auftrag, nr, befund, gruppe, wahl } = el.dataset;
    const b = (this._d.ordnung?.befunde || []).find((x) => x.id === befund);
    const v = auftrag ? this._plFinden(auftrag)?.paperless_plan?.vorschlaege?.[Number(nr)] : null;
    const ids = gruppe ? gruppe.split(",").map(Number) : v ? [v.behalten, ...(v.loeschen || [])] : [];
    return this._sp.speichern(el, async () => {
      let r;
      if (wahl === "beide") {
        // „So lassen“ gilt dauerhaft, sonst kämen sie beim nächsten Prüfen wieder
        r = await this._ruf(DOMAIN, "paperless_aufraeumen", { aktion: "ausnehmen", befund: "ordnung_doppelt", dokumente: ids });
        if (!r.ok) return r.fehler || false;
        if (auftrag) await this._ruf(ASSISTENT, "paperless_auftrag", { aktion: "verwerfen", auftrag, vorschlag: nr });
        this._plLetztes = { ids };
        this._meldung("Beide bleiben und gelten nicht mehr als doppelt.", { aktion: "pl-paar-zurueck", text: "Rückgängig" });
      } else {
        r = await this._ruf(ASSISTENT, "paperless_auftrag", auftrag
          ? { aktion: "uebernehmen", auftrag, vorschlag: nr, behalten: wahl }
          : { aktion: "doppel", was: "doppel", gruppen: [ids], behalten: wahl, herkunft: HERKUNFT, schluessel: `pl-${befund}`, titel: `Paperless aufräumen: ${b?.titel || "Mögliche Doppel"}`, kontext: "Mögliche Doppel", pfad: `${window.location.pathname}${window.location.search}`.slice(0, 300) });
        if (!r.ok) return r.fehler || false;
        this._plLetztes = { auftrag: auftrag || r.auftrag, vorschlag: auftrag ? nr : "0" };
        this._meldung(r.text || "Übernommen.", { aktion: "pl-paar-zurueck", text: "Rückgängig" });
      }
      await this._plFragenLaden();
      if (wahl === "beide") await this._laden();
      return true;
    }, { laeuft: "Wird übernommen …", ok: "✓ Entschieden", fehler: "✗ Nicht übernommen" });
  }

  async _plPaarZurueck() {
    const l = this._plLetztes;
    if (!l) return;
    this._plLetztes = null;
    const r = l.ids ? await this._ruf(DOMAIN, "paperless_aufraeumen", { aktion: "einbeziehen", befund: "ordnung_doppelt", dokumente: l.ids })
      : await this._ruf(ASSISTENT, "paperless_auftrag", { aktion: "rueckgaengig", auftrag: l.auftrag, vorschlag: l.vorschlag });
    this._meldung(r.ok ? "Zurückgenommen – das Doppel ist wieder offen." : r.fehler || (r.text || "Ging nicht."));
    await this._plFragenLaden();
    await this._laden();
  }

  _plVorschlag(x, v, i, b) {
    let text = "";
    if (v.art === "tag" || v.art === "dokumenttyp") {
      const n = (v.dokumente || []).length;
      text = `Neuer ${v.art === "tag" ? "Tag" : "Dokumenttyp"} <b>„${esc(v.name)}“</b> für ${n} Dokument${n === 1 ? "" : "e"}: ${(v.dokumente || []).map((d) => this._plDok(d)).join(" · ")}`;
    } else if (v.art === "doppel") {
      text = `Doppel: <b>behalten</b> ${this._plDok(v.behalten)} – <b>in den Papierkorb</b> ${(v.loeschen || []).map((d) => this._plDok(d)).join(", ")}${v.grund ? ` <span class="klein">(${esc(v.grund)})</span>` : ""}`;
    }
    let stand = "";
    if (v.erledigt) stand = `<div class="klein gruen">✓ ${esc(v.ergebnis || "übernommen")}${v.wieder_da ? " – wieder zurückgeholt" : ""}</div>`;
    else if (v.verworfen) stand = `<div class="klein">verworfen</div>`;
    else stand = `<div class="knoepfe klein"><button class="knopf" data-aktion="pl-auftrag" data-pl="uebernehmen" data-auftrag="${esc(x.id)}" data-nr="${i}" data-befund="${esc(b.id)}"><ha-icon icon="mdi:check"></ha-icon><span>Übernehmen</span></button><button class="knopf flach" data-aktion="pl-auftrag" data-pl="verwerfen" data-auftrag="${esc(x.id)}" data-nr="${i}" data-befund="${esc(b.id)}"><span>Verwerfen</span></button></div>`;
    if (v.art === "doppel" && !v.erledigt && !v.verworfen) {
      if (v.fehler) stand = `<div class="klein rot">${esc(v.fehler)}</div>${stand}`;
      return this._plPaarHtml(`${x.id}-${i}`, text, [v.behalten, ...(v.loeschen || [])], { auftrag: x.id, nr: i, befund: b.id }, v.behalten, v.grund || "", stand);
    }
    return `<li>${text}${stand}</li>`;
  }

  // Was eingetragen wurde (je Dokument)
  _plErgebnis(x) {
    const pe = x.paperless_ergebnis;
    let html = "";
    if (pe) {
      const geaendert = pe.geaendert || [];
      const uebersprungen = pe.uebersprungen || [];
      const fehler = pe.fehler || [];
      const zeile = [`${geaendert.length} Dokument${geaendert.length === 1 ? "" : "e"} geändert`, uebersprungen.length ? `${uebersprungen.length} übersprungen` : "", fehler.length ? `${fehler.length} mit Fehler` : ""].filter(Boolean).join(" · ");
      const key = `pl-erg-${x.id}`;
      this._offenMerken();
      const jeDok = x.paperless?.was !== "doppel"; // ab 1.34.0 steht das je Dokument in _plFakten
      const ohne = fehler.filter((f) => !f.paperless_id);
      if (jeDok && ohne.length) html += `<ul class="klein">${ohne.map((f) => `<li class="rot">${esc(f.text || "")}</li>`).join("")}</ul>`;
      if (!jeDok && (geaendert.length || uebersprungen.length || fehler.length)) html += `<details class="pl-details" data-hilfe="${esc(key)}"${this._hilfeOffen.has(key) ? " open" : ""}><summary>${geaendert.length ? "✓ " : ""}In Paperless eingetragen: ${esc(zeile)}</summary><ul class="klein">${geaendert.map((g) => `<li${g.zurueck ? ' class="zurueck"' : ""}>${this._plDok(g.paperless_id, g.titel, g.link)} – ${esc(g.text || "")}${g.herkunft ? ` <span class="klein">(${esc(g.herkunft)})</span>` : ""}${g.zurueck ? " <i>(zurückgenommen)</i>" : ""}</li>`).join("")}${uebersprungen.map((u) => `<li class="grau">${this._plDok(u.paperless_id, u.titel)} – übersprungen: ${esc(u.grund || "")}</li>`).join("")}${fehler.map((f) => `<li class="rot">${f.paperless_id ? `${this._plDok(f.paperless_id)}: ` : ""}${esc(f.text || "")}</li>`).join("")}</ul></details>`;
      if ((pe.angelegt || []).length) html += `<div class="klein">Neu angelegt: ${pe.angelegt.map((n) => `„${esc(n)}“`).join(", ")}</div>`;
      if (pe.rueckgaengig) html += `<div class="klein">Rückgängig ${esc(PebsWeitergeben.zeitText(pe.rueckgaengig.zeit))}: ${pe.rueckgaengig.anzahl} zurückgesetzt${(pe.rueckgaengig.bleibt || []).length ? `, ${pe.rueckgaengig.bleibt.length} inzwischen von Hand geändert – so gelassen` : ""}.</div>`;
    }
    if ((x.paperless_hinweise || []).length) html += `<details class="pl-details"><summary class="klein">${x.paperless_hinweise.length} Entscheidung${x.paperless_hinweise.length === 1 ? "" : "en"} nicht übernommen</summary><ul class="klein">${x.paperless_hinweise.map((t) => `<li>${esc(t)}</li>`).join("")}</ul></details>`;
    return html;
  }

  _plVorschlagListe(x, b, offen) {
    const vs = this._plVorschlaege(x, offen);
    if (!vs.length) return "";
    return `<div class="pl-vorschlaege"><b>${offen ? "Vorschläge von Claude – dein OK fehlt noch" : "Entschiedene Vorschläge"}</b>${offen && vs.length > 1 ? ` <button class="knopf flach" data-aktion="pl-auftrag" data-pl="uebernehmen" data-auftrag="${esc(x.id)}" data-nr="alle" data-befund="${esc(b.id)}"><span>Alle übernehmen</span></button>` : ""}<ul class="klein">${vs.map(([v, i]) => this._plVorschlag(x, v, i, b)).join("")}</ul></div>`;
  }

  // Ein Auftrag. fertig = unter „Erledigt“: Antwort, Eingetragenes, Entschiedenes, „Rückgängig“; sonst oben beim Befund:
  // laufende und neue Aufträge ganz, von früheren nur, was noch auf dich wartet
  _plKarte(x, b, fertig = false) {
    const arbeit = this._plInArbeit(x);
    const neu = !fertig && this._plNeu(x);
    if (neu && !x.gelesen && !PebsWeitergeben.neuGezeigt.has(x.id)) {
      PebsWeitergeben.neuGezeigt.add(x.id);
      this._hass.callWS({ type: "call_service", domain: ASSISTENT, service: "auftrag", service_data: { aktion: "gelesen", auftrag: x.id } }).catch(() => {});
    }
    const ganz = fertig || neu || this._plFehler(x, b);
    const lassen = fertig ? [] : this._plLassen(x, b);
    const pe = x.paperless_ergebnis || {};
    const zurueck = ganz && ((pe.geaendert || []).some((g) => !g.zurueck) || ((x.paperless_plan || {}).vorschlaege || []).some((v) => (v.geloescht || []).length && !v.wieder_da));
    const weg = arbeit || neu || (fertig ? !this._plOffen(x, b) : !this._plHatErledigtes(x, b));
    return `<div class="pl-auftrag${arbeit ? " laeuft" : ""}${x.hand ? " hand" : ""}" data-key="${esc(x.id)}">${fertig ? "" : `<div class="pl-kopf"><ha-icon icon="${x.hand ? "mdi:account-check-outline" : arbeit ? "mdi:robot-outline" : "mdi:robot-happy-outline"}"></ha-icon><div><div>${esc(this._plText(x, b))}</div><div class="klein">${ganz || arbeit ? esc(this._plStandText(x)) : "wartet auf dich – was daraus schon erledigt ist, steht unten unter „Erledigt“"}${neu ? " · <b>neu</b>" : ""}</div></div></div>`}
        ${x.antwort && ganz ? `<div class="pl-antwort">${esc(x.antwort)}</div>` : ""}${x.status === "beantwortet" && ganz ? this._plFakten(x) + this._plErgebnis(x) : ""}${this._plVorschlagListe(x, b, !fertig)}
        ${lassen.length ? `<div class="pl-vorschlaege"><b>Claude meint, diese bleiben besser so:</b><ul class="klein">${lassen.map((s) => `<li>${this._plDok(s.paperless_id)}${s.grund ? ` – ${esc(s.grund)}` : ""}</li>`).join("")}</ul><div class="knoepfe klein"><button class="knopf flach" data-aktion="pl-so-lassen" data-befund="${esc(b.id)}" data-ids="${esc(lassen.map((s) => s.paperless_id).join(","))}"><ha-icon icon="mdi:check-all"></ha-icon><span>So lassen (${lassen.length})</span></button></div></div>` : ""}
        <div class="knoepfe klein">${zurueck ? `<button class="knopf flach" data-aktion="pl-auftrag" data-pl="rueckgaengig" data-auftrag="${esc(x.id)}" data-befund="${esc(b.id)}"><ha-icon icon="mdi:undo"></ha-icon><span>Rückgängig</span></button>` : ""}${weg ? `<button class="knopf flach" data-aktion="pl-weg" data-auftrag="${esc(x.id)}" data-pl="${PL_OFFEN.includes(x.status) ? "abbrechen" : "entfernen"}"><span>${PL_OFFEN.includes(x.status) ? "Abbrechen" : "Entfernen"}</span></button>` : ""}</div></div>`;
  }

  // Oben beim Befund: nur Aufträge, an denen noch etwas offen ist
  _plPanel(b) {
    const liste = this._plAuftraege(b).filter((x) => this._plOffen(x, b));
    return liste.length ? `<div class="pl-panel">${liste.map((x) => this._plKarte(x, b)).join("")}</div>` : "";
  }

  async _plPruefen(el) {
    return PebsAktualisieren.anbinden(this.shadowRoot).aktualisieren(el, async () => {
      const r = await this._ruf(DOMAIN, "paperless_pruefen", {});
      await this._laden();
      if (r.text) this._meldung(r.text);
      return r.ok !== false;
    }, { laeuft: "Wird geprüft …", ok: "Geprüft", fehler: "Nicht geprüft" });
  }

  async _plAuftrag(el) {
    const art = el.dataset.pl;
    const auftrag = el.dataset.auftrag;
    const x = this._plFinden(auftrag);
    if (art === "uebernehmen") {
      const vs = (x?.paperless_plan?.vorschlaege || []);
      const nr = el.dataset.nr;
      const gewaehlt = nr === "alle" ? vs.filter((v) => !v.erledigt && !v.verworfen) : [vs[Number(nr)]].filter(Boolean);
      if (!gewaehlt.length) return undefined;
      const loeschen = gewaehlt.filter((v) => v.art === "doppel").reduce((n, v) => n + (v.loeschen || []).length, 0);
      const neu = gewaehlt.filter((v) => v.art !== "doppel").map((v) => `„${v.name}“`);
      const frage = [neu.length ? `${neu.join(", ")} in Paperless anlegen und zuordnen.` : "", loeschen ? `${loeschen} Kopie${loeschen === 1 ? "" : "n"} in den Papierkorb von Paperless legen (30 Tage wiederherstellbar) – vorher gehen Tags, Notizen und fehlende Angaben ans behaltene Dokument.` : ""].filter(Boolean).join("\n");
      if (!confirm(`${frage}\n\nÜbernehmen?`)) return undefined;
    }
    const handWort = x?.hand ? (PL_HAND[x.paperless?.was]?.wort || "Name") : "";
    if (art === "rueckgaengig" && !confirm(x?.hand
      ? `Diese Zuordnung zurücknehmen? Dokumente, die inzwischen anders zugeordnet wurden, bleiben so; ein dafür neu angelegter ${handWort} bleibt in Paperless.`
      : "Alles zurücknehmen, was dieser Auftrag in Paperless eingetragen hat? Was inzwischen jemand von Hand geändert hat, bleibt so; gelöschte Doppel kommen aus dem Papierkorb zurück.")) return undefined;
    const texte = { uebernehmen: ["Wird übernommen …", "✓ Übernommen", "✗ Nicht übernommen"], verwerfen: ["…", "Verworfen", "✗ Ging nicht"], rueckgaengig: ["Wird zurückgenommen …", "✓ Zurückgenommen", "✗ Nicht zurückgenommen"] }[art] || ["…", "✓", "✗"];
    return this._sp.speichern(el, async () => {
      const r = await this._ruf(ASSISTENT, "paperless_auftrag", { aktion: art, auftrag, ...(el.dataset.nr !== undefined ? { vorschlag: el.dataset.nr } : {}) });
      if (!r.ok) return r.fehler || false;
      if (r.text) this._plMeldung(r.text);
      if (art === "rueckgaengig" && x?.hand) {
        // „Von Hand zuordnen“ zurückgenommen: die Dokumente stehen gleich wieder im Befund (ohne ✓)
        const st = this._plHand?.[el.dataset.befund];
        for (const nr of x.paperless?.dokumente || []) st?.fertig.delete(nr);
        this._ruf(DOMAIN, "paperless_pruefen", {}).catch(() => {}).then(() => this._laden());
      }
      await this._plFragenLaden();
      return true;
    }, { laeuft: texte[0], ok: texte[1], fehler: texte[2] });
  }

  async _plWeg(el) {
    const art = el.dataset.pl;
    if (art === "entfernen" && !confirm("Den Auftrag hier und im peBs Assistenten entfernen? In Paperless ändert sich dadurch nichts.")) return undefined;
    return this._sp.speichern(el, async () => {
      const r = await this._ruf(ASSISTENT, "auftrag", { aktion: art, auftrag: el.dataset.auftrag });
      if (r && r.ok === false) return r.fehler || false;
      await this._plFragenLaden();
      return true;
    });
  }

  async _plSoLassen(el) {
    const ids = String(el.dataset.ids || "").split(",").map(Number).filter(Boolean);
    if (!ids.length) return undefined;
    return this._sp.speichern(el, async () => {
      const r = await this._ruf(DOMAIN, "paperless_aufraeumen", { aktion: "ausnehmen", befund: el.dataset.befund, dokumente: ids });
      if (r.text) this._plMeldung(r.text);
      await this._laden();
      return true;
    }, { laeuft: "Wird gemerkt …", ok: "✓ Bleibt so", fehler: "✗ Ging nicht" });
  }

  async _plWiederZeigen(el) {
    return this._sp.speichern(el, async () => {
      const r = await this._ruf(DOMAIN, "paperless_aufraeumen", { aktion: "einbeziehen", befund: el.dataset.befund });
      if (r.text) this._plMeldung(r.text);
      await this._laden();
      return true;
    }, { laeuft: "…", ok: "✓ Zählt wieder", fehler: "✗ Ging nicht" });
  }

  // ------------------------------------------------------------------ Von Hand zuordnen (ab 1.16.0)
  // Unter „Ohne Korrespondent“: Dokumente markieren (einzeln, alle bzw. alle gefilterten), einen Korrespondenten aus
  // allen in Paperless suchen (pebs_assistent.paperless_liste mit namen) oder neu eingeben, „Zuordnen“. Eingetragen
  // wird vom peBs Assistenten (paperless_auftrag, aktion zuordnen, ab 1.44.0) – ohne zu überschreiben; das Ergebnis
  // steht dann als „Von Hand: …“ beim Befund, mit Rückgängig. Markierung, Filter und Suche stehen je Befund in
  // this._plHand und überstehen das Neuzeichnen; Häkchen, Tippen und Trefferliste ändern nur ihren Teil der Karte.

  get _plHandDa() {
    if (!this._plDa) return false;
    const o = this._hass?.services?.[ASSISTENT]?.paperless_auftrag?.fields?.aktion?.selector?.select?.options;
    if (!Array.isArray(o)) return true; // ohne Beschreibung des Dienstes: er sagt es dann selbst
    return o.some((x) => (x && typeof x === "object" ? x.value : x) === "zuordnen");
  }
  // Im Posteingang: erst der fehlende Absender, dann der fehlende Dokumenttyp
  _plHandCfg(b) {
    const was = b?.aktion?.was === "posteingang" ? ["korrespondent", "dokumenttyp"].find((w) => (b.dokumente || []).some((d) => (d.fehlt || []).includes(w))) : b?.aktion?.was;
    return PL_HAND[was] || null;
  }

  _plHandBefund(bid) { return (this._d?.ordnung?.befunde || []).find((x) => x.id === bid) || null; }

  _plHandStand(bid) {
    if (!this._plHand) this._plHand = {};
    if (!this._plHand[bid]) this._plHand[bid] = { offen: false, wahl: new Set(), filter: "", suche: "", wert: null, fertig: new Map() };
    return this._plHand[bid];
  }

  _plHandOffen(b) {
    return !!(this._plHandCfg(b) && this._plHandDa && this._plHand?.[b.id]?.offen && (b.dokumente || []).length);
  }

  _plHandKnopf(b) {
    const cfg = this._plHandCfg(b);
    if (!cfg || !(b.dokumente || []).length) return "";
    if (!this._plHandDa) return `<span class="klein">Von Hand zuordnen braucht peBs Assistent ab 1.44.</span>`;
    const offen = this._plHandOffen(b);
    return `<button class="knopf flach${offen ? " an" : ""}" data-aktion="pl-hand-auf" data-befund="${esc(b.id)}" aria-expanded="${offen}" title="Dokumente markieren und einen ${esc(cfg.akk)} aus Paperless wählen oder neu anlegen"><ha-icon icon="${offen ? "mdi:close" : cfg.icon}"></ha-icon><span>${offen ? "Auswahl schließen" : "Von Hand zuordnen"}</span></button>`;
  }

  _plHandUmschalten(el) {
    const st = this._plHandStand(el.dataset.befund);
    st.offen = !st.offen;
    if (st.offen) this._plNamenLaden();
    this._render();
  }

  // Alle Korrespondenten (und Dokumenttypen) aus Paperless mit Zahl der Dokumente – gemerkt für 10 Minuten
  async _plNamenLaden(erzwingen = false) {
    if (!this._hass || this._plNamenLaedt) return;
    const alt = this._plNamen;
    if (!erzwingen && alt && Date.now() - alt.zeit < (alt.fehler ? 30000 : 600000)) return;
    this._plNamenLaedt = true;
    let neu;
    try {
      const r = await this._ruf(ASSISTENT, "paperless_liste", { namen: true });
      if (r.ok === false) throw new Error(r.fehler || "keine Antwort");
      neu = { zeit: Date.now(), korrespondenten: r.korrespondenten || [], dokumenttypen: r.dokumenttypen || [], fehler: "" };
    } catch (err) {
      neu = { korrespondenten: [], dokumenttypen: [], ...(alt || {}), zeit: Date.now(), fehler: String(err?.message || err) };
    }
    this._plNamen = neu;
    this._plNamenLaedt = false;
    for (const [bid, st] of Object.entries(this._plHand || {})) {
      if (!st.offen) continue;
      if (!st.wert) st.wert = this._plHandGenau(this._plHandCfg(this._plHandBefund(bid)), st.suche);
      this._plHandAuffrischen(bid, { treffer: true });
    }
  }

  _plHandListeNamen(cfg) { return (cfg && this._plNamen && this._plNamen[cfg.namen]) || []; }

  // Genau so (ohne Groß-/Kleinschreibung, Satzzeichen und Umlaut-Schreibweise) heißt schon einer: gleich gewählt
  _plHandGenau(cfg, text) {
    const t = String(text || "").trim();
    if (!cfg || !t) return null;
    const liste = this._plHandListeNamen(cfg);
    const x = liste.find((n) => plNorm(n.name) === plNorm(t)) || liste.find((n) => plFalt(n.name) === plFalt(t));
    return x ? { id: x.id, name: x.name, anzahl: x.anzahl, neu: false } : null;
  }

  // Angezeigte Dokumente (Filter: alle Wörter im Titel oder in der Kennung)
  _plHandSichtbar(b) {
    const st = this._plHandStand(b.id);
    const docs = b.dokumente || [];
    const f = plFalt(st.filter);
    if (!f) return docs;
    const woerter = f.split(" ");
    return docs.filter((d) => {
      const t = plFalt(`${d.titel || ""} ${d.id}`);
      return woerter.every((w) => t.includes(w));
    });
  }

  // Nach neuen Daten: Was nicht mehr im Befund steht, braucht kein ✓ mehr (kommt es zurück, etwa nach Rückgängig,
  // ist es wieder normal wählbar)
  _plHandAufraeumen() {
    for (const [bid, st] of Object.entries(this._plHand || {})) {
      const da = new Set(((this._plHandBefund(bid) || {}).dokumente || []).map((d) => d.id));
      for (const nr of [...st.fertig.keys()]) if (!da.has(nr)) st.fertig.delete(nr);
    }
  }

  _plHandMarkiert(b) {
    const st = this._plHandStand(b.id);
    return (b.dokumente || []).map((d) => d.id).filter((nr) => st.wahl.has(nr) && !st.fertig.has(nr));
  }

  // Was Claude zum „So lassen“ vorgeschlagen hat (neuester Auftrag zuerst): Kennung → Grund
  _plHandLassen(b) {
    const m = new Map();
    for (const x of this._plAuftraege(b)) {
      for (const s of (x.paperless_plan || {}).so_lassen || []) if (!m.has(s.paperless_id)) m.set(s.paperless_id, s.grund || "");
    }
    return m;
  }

  _plHandPanel(b) {
    if (!this._plHandOffen(b)) return "";
    const cfg = this._plHandCfg(b);
    const st = this._plHandStand(b.id);
    this._plNamenLaden(); // nur, wenn die Liste fehlt oder alt ist
    const bid = esc(b.id);
    const mehr = Math.max(0, (b.anzahl || 0) - (b.dokumente || []).length);
    return `<div class="pl-hand" data-pl-hand-panel="${bid}">
      <div class="pl-hand-schritt">1. Dokumente markieren</div>
      <input type="search" class="pl-hand-feld" data-pl-hand="filter" data-befund="${bid}" placeholder="Dokumente filtern (Titel)" value="${esc(st.filter)}" autocomplete="off" enterkeyhint="done">
      <label class="pl-hand-alle"><input type="checkbox" data-pl-hand="alle" data-befund="${bid}"><span data-pl-hand-alle="${bid}">Alle markieren</span></label>
      <ul class="pl-hand-liste" data-pl-hand-liste="${bid}">${this._plHandListe(b)}</ul>
      ${mehr ? `<div class="klein">… und ${mehr} weitere – sie stehen hier, sobald die ersten zugeordnet sind.</div>` : ""}
      <div class="pl-hand-schritt">2. ${esc(cfg.akk)} wählen</div>
      <input type="search" class="pl-hand-feld" data-pl-hand="suche" data-befund="${bid}" placeholder="Name suchen oder neu eingeben" value="${esc(st.suche)}" autocomplete="off" enterkeyhint="done">
      <div class="pl-hand-treffer" data-pl-hand-treffer="${bid}">${this._plHandTreffer(b)}</div>
      <div class="pl-hand-schritt">3. Zuordnen</div>
      <div class="pl-hand-fuss"><button class="knopf" data-aktion="pl-hand-zuordnen" data-befund="${bid}"><ha-icon icon="${cfg.icon}"></ha-icon><span>Zuordnen</span></button><span class="klein" data-pl-hand-stand="${bid}"></span></div>
    </div>`;
  }

  _plHandListe(b) {
    const st = this._plHandStand(b.id);
    const docs = this._plHandSichtbar(b);
    if (!docs.length) return `<li class="klein">${st.filter.trim() ? "Kein Titel passt zum Filter." : "Keine Dokumente."}</li>`;
    const lassen = this._plHandLassen(b);
    const basis = this._d?.ordnung?.url;
    return docs.map((d) => {
      const fertig = st.fertig.get(d.id);
      const url = d.url || (basis ? `${basis}/documents/${Number(d.id)}/details` : "");
      const lass = lassen.has(d.id) ? `<span class="klein pl-hand-grund">Claude: so lassen${lassen.get(d.id) ? ` – ${esc(lassen.get(d.id))}` : ""}</span>` : "";
      return `<li${fertig !== undefined ? ' class="fertig"' : ""}><label><input type="checkbox" data-pl-hand="dok" data-befund="${esc(b.id)}" value="${esc(String(d.id))}"${st.wahl.has(d.id) && fertig === undefined ? " checked" : ""}${fertig !== undefined ? " disabled" : ""}><span class="pl-hand-titel">${esc(d.titel || `#${d.id}`)}${d.datum ? ` <span class="klein">${esc(datum(d.datum))}</span>` : ""}${fertig !== undefined ? ` <span class="klein gruen">✓ ${esc(fertig)}</span>` : ""}${lass}</span></label>${url ? `<a class="pl-hand-link" href="${esc(url)}" target="_blank" rel="noopener" title="Dokument ansehen"${ansehenMerkmal(d.id, d.titel, url)}><ha-icon icon="mdi:file-eye-outline"></ha-icon></a>` : ""}</li>`;
    }).join("");
  }

  _plHandTreffer(b) {
    const cfg = this._plHandCfg(b);
    const st = this._plHandStand(b.id);
    const n = this._plNamen;
    const liste = this._plHandListeNamen(cfg);
    const bid = esc(b.id);
    let kopf = "";
    if (this._plNamenLaedt && !liste.length) kopf = `<div class="klein">${esc(cfg.mehrzahl)} werden aus Paperless geladen …</div>`;
    else if (n && n.fehler) kopf = `<div class="klein rot">${esc(cfg.mehrzahl)} nicht geladen (${esc(n.fehler)}) – ein Name geht trotzdem: Gibt es ihn schon, wird der vorhandene genommen.</div>`;
    const w = st.wert;
    if (w) {
      const zusatz = w.neu ? " – wird neu angelegt (Zuweisung „Automatisch“)" : w.anzahl !== undefined ? ` <span class="klein">· bisher ${w.anzahl} Dokument${w.anzahl === 1 ? "" : "e"}</span>` : "";
      return `${kopf}<div class="pl-hand-gewaehlt"><ha-icon icon="${w.neu ? "mdi:plus-circle-outline" : "mdi:check-circle-outline"}"></ha-icon><span><b>${esc(w.name)}</b>${zusatz}</span><button type="button" class="knopf flach" data-pl-hand="aendern" data-befund="${bid}"><span>Ändern</span></button></div>`;
    }
    const text = String(st.suche || "").trim();
    if (!text) return `${kopf}<div class="klein">${liste.length ? `Namen tippen – ${liste.length} ${esc(cfg.mehrzahl)} in Paperless.` : "Namen tippen."}</div>`;
    const treffer = plSuchen(liste, text);
    const zeige = treffer.slice(0, 8);
    let html = `${kopf}<div class="pl-hand-vorschlaege">`;
    html += zeige.map((x) => `<button type="button" class="pl-hand-k" data-pl-hand="wahl" data-befund="${bid}" data-nr="${esc(String(x.id))}"><b>${esc(x.name)}</b><span class="klein">${x.anzahl || 0} Dok.</span></button>`).join("");
    html += `<button type="button" class="pl-hand-k neu" data-pl-hand="neu" data-befund="${bid}"><ha-icon icon="mdi:plus"></ha-icon><span>„${esc(text.replace(/\s+/g, " ").slice(0, 128))}“ neu anlegen</span></button></div>`;
    if (treffer.length > zeige.length) html += `<div class="klein">${treffer.length - zeige.length} weitere – genauer tippen.</div>`;
    else if (!treffer.length) html += `<div class="klein">Kein ${esc(cfg.wort)} passt – neu anlegen oder anders schreiben.</div>`;
    return html;
  }

  // Teile des offenen Bereichs neu setzen, ohne die Karte neu zu zeichnen (Tastatur und Blickposition bleiben)
  _plHandAuffrischen(bid, teile = {}) {
    const root = this.shadowRoot;
    const b = this._plHandBefund(bid);
    const st = this._plHand?.[bid];
    if (!root || !b || !st || !st.offen) return;
    const cfg = this._plHandCfg(b);
    if (!cfg) return;
    const q = CSS.escape(bid);
    if (teile.liste) {
      const ul = root.querySelector(`[data-pl-hand-liste="${q}"]`);
      if (ul) ul.innerHTML = this._plHandListe(b);
    }
    if (teile.treffer) {
      const t = root.querySelector(`[data-pl-hand-treffer="${q}"]`);
      if (t) t.innerHTML = this._plHandTreffer(b);
    }
    const sichtbar = this._plHandSichtbar(b).filter((d) => !st.fertig.has(d.id));
    const drin = sichtbar.filter((d) => st.wahl.has(d.id)).length;
    const markiert = this._plHandMarkiert(b).length;
    const alle = root.querySelector(`input[data-pl-hand="alle"][data-befund="${q}"]`);
    if (alle) {
      alle.checked = sichtbar.length > 0 && drin === sichtbar.length;
      alle.indeterminate = drin > 0 && drin < sichtbar.length;
      alle.disabled = !sichtbar.length;
    }
    const alleText = root.querySelector(`[data-pl-hand-alle="${q}"]`);
    if (alleText) alleText.textContent = `${st.filter.trim() ? `Alle ${sichtbar.length} angezeigten markieren` : "Alle markieren"} · ${markiert} von ${(b.dokumente || []).length} markiert`;
    const stand = root.querySelector(`[data-pl-hand-stand="${q}"]`);
    if (stand) {
      stand.textContent = !markiert ? "Erst oben Dokumente markieren."
        : !st.wert ? `${markiert} markiert – jetzt einen ${cfg.akk} wählen.`
          : `${markiert} Dokument${markiert === 1 ? "" : "e"} → „${st.wert.name}“${st.wert.neu ? " (neu)" : ""}`;
    }
    const knopf = root.querySelector(`button[data-aktion="pl-hand-zuordnen"][data-befund="${q}"]`);
    if (knopf) knopf.classList.toggle("aus", !(markiert && st.wert));
  }

  // Ändern sich Auswahl oder Wahl, gilt ein alter Grund am Knopf („✗ Nichts markiert“) nicht mehr
  _plHandFehlerWeg(bid) {
    const knopf = this.shadowRoot.querySelector(`button[data-aktion="pl-hand-zuordnen"][data-befund="${CSS.escape(bid)}"]`);
    const s = this.__sp?.stand;
    if (knopf && s && s.phase === "fehler" && knopf._pebsSp && knopf._pebsSp.merkmal === s.merkmal) this.__sp.beenden();
  }

  // Häkchen: ein Dokument oder „Alle markieren“ (nur die angezeigten)
  _plHandAenderung(ev) {
    const el = ev.target;
    const art = el?.dataset?.plHand;
    if (art !== "dok" && art !== "alle") return;
    const bid = el.dataset.befund;
    const b = this._plHandBefund(bid);
    if (!b) return;
    const st = this._plHandStand(bid);
    if (art === "dok") {
      const nr = Number(el.value);
      if (el.checked) st.wahl.add(nr);
      else st.wahl.delete(nr);
    } else {
      for (const d of this._plHandSichtbar(b)) {
        if (st.fertig.has(d.id)) continue;
        if (el.checked) st.wahl.add(d.id);
        else st.wahl.delete(d.id);
      }
      this.shadowRoot.querySelectorAll(`input[data-pl-hand="dok"][data-befund="${CSS.escape(bid)}"]`).forEach((c) => {
        if (!c.disabled) c.checked = st.wahl.has(Number(c.value));
      });
    }
    this._plHandFehlerWeg(bid);
    this._plHandAuffrischen(bid);
  }

  // Tippen: Filter der Dokumente bzw. Suche nach dem Namen (ein genau getippter vorhandener ist gleich gewählt)
  _plHandEingabe(ev) {
    const el = ev.target;
    const art = el?.dataset?.plHand;
    if (art !== "filter" && art !== "suche") return;
    const bid = el.dataset.befund;
    const b = this._plHandBefund(bid);
    if (!b) return;
    const st = this._plHandStand(bid);
    if (art === "filter") {
      st.filter = el.value;
      this._plHandAuffrischen(bid, { liste: true });
      return;
    }
    st.suche = el.value;
    if (st.wert && plFalt(st.wert.name) !== plFalt(st.suche)) st.wert = null;
    if (!st.wert) st.wert = this._plHandGenau(this._plHandCfg(b), st.suche);
    this._plHandFehlerWeg(bid);
    this._plHandAuffrischen(bid, { treffer: true });
  }

  // Treffer antippen, „… neu anlegen“ oder „Ändern“
  _plHandKlick(ev) {
    const el = ev.target?.closest?.("[data-pl-hand]");
    const art = el?.dataset?.plHand;
    if (art !== "wahl" && art !== "neu" && art !== "aendern") return;
    const bid = el.dataset.befund;
    const b = this._plHandBefund(bid);
    const cfg = this._plHandCfg(b);
    if (!b || !cfg) return;
    const st = this._plHandStand(bid);
    if (art === "wahl") {
      const x = this._plHandListeNamen(cfg).find((n) => String(n.id) === el.dataset.nr);
      if (!x) return;
      st.wert = { id: x.id, name: x.name, anzahl: x.anzahl, neu: false };
      st.suche = x.name;
    } else if (art === "neu") {
      const name = String(st.suche || "").trim().replace(/\s+/g, " ").slice(0, 128);
      if (!name) return;
      st.wert = this._plHandGenau(cfg, name) || { id: null, name, neu: true };
      st.suche = st.wert.name;
    } else {
      st.wert = null;
      st.suche = "";
    }
    const feld = this.shadowRoot.querySelector(`input[data-pl-hand="suche"][data-befund="${CSS.escape(bid)}"]`);
    if (feld) {
      feld.value = st.suche;
      if (art === "aendern") feld.focus();
    }
    this._plHandFehlerWeg(bid);
    this._plHandAuffrischen(bid, { treffer: true });
  }

  // Während in einem Feld von „Von Hand zuordnen“ getippt wird, wartet das Neuzeichnen (sonst ginge die Tastatur zu);
  // nach dem Verlassen des Felds holt die Karte es nach – kurz verzögert, damit ein Tipp auf einen Treffer noch zählt.
  _plHandTippt() {
    const el = this.shadowRoot?.activeElement;
    if (!el || el.localName !== "input" || el.type !== "search" || (!el.dataset?.plHand && !el.classList.contains("imp-suche"))) return false;
    if (!this._plNachTippen) {
      this._plNachTippen = true;
      el.addEventListener("blur", () => setTimeout(() => {
        this._plNachTippen = false;
        this._render();
      }, 300), { once: true });
    }
    return true;
  }

  async _plHandZuordnen(el) {
    const bid = el.dataset.befund;
    const b = this._plHandBefund(bid);
    const cfg = this._plHandCfg(b);
    if (!b || !cfg) return undefined;
    const st = this._plHandStand(bid);
    const ids = this._plHandMarkiert(b);
    if (!ids.length) return this._sp.speichern(el, async () => "Erst oben Dokumente markieren.", { fehler: "✗ Nichts markiert" });
    if (!st.wert) return this._sp.speichern(el, async () => `Erst einen ${cfg.akk} wählen oder einen neuen Namen eingeben.`, { fehler: `✗ Kein ${cfg.wort}` });
    const w = st.wert;
    const n = ids.length;
    const frage = `${n} Dokument${n === 1 ? "" : "e"} ${cfg.dem} „${w.name}“ zuordnen?`
      + (w.neu ? `\n\n„${w.name}“ wird in Paperless neu angelegt (Zuweisung „Automatisch“) – gibt es ihn anders geschrieben schon, wird der vorhandene genommen.` : "")
      + `\n\nDokumente, die inzwischen einen anderen ${cfg.akk} haben, bleiben so. „Rückgängig“ steht danach beim Befund.`;
    if (!confirm(frage)) return undefined;
    return this._sp.speichern(el, async () => {
      const r = await this._ruf(ASSISTENT, "paperless_auftrag", {
        aktion: "zuordnen", was: cfg.feld, dokumente: ids, [cfg.feld]: w.id ? `#${w.id}` : w.name, anlegen: !!w.neu,
        herkunft: HERKUNFT, schluessel: `pl-${b.id}`, titel: `Paperless aufräumen: ${b.titel}`, kontext: `${b.titel}: ${b.text}`,
        pfad: `${window.location.pathname}${window.location.search}`.slice(0, 300),
      });
      if ((r.geaendert || []).length || (r.uebersprungen || []).length) this._plHandNachher(st, r);
      if (!r.ok) return r.fehler || false;
      this._plMeldung(`✓ ${r.text || "Zugeordnet."}`);
      await this._plFragenLaden();
      return true;
    }, { laeuft: "Wird zugeordnet …", ok: "✓ Zugeordnet", fehler: "✗ Nicht zugeordnet" });
  }

  // Nach dem Zuordnen: Zugeordnetes mit ✓ zeigen, Auswahl leeren, Paperless gleich neu prüfen (sonst ~20 s später)
  _plHandNachher(st, r) {
    for (const nr of r.geaendert || []) {
      st.wahl.delete(nr);
      st.fertig.set(nr, r.name || st.wert?.name || "");
    }
    if ((r.geaendert || []).length) {
      st.wert = null;
      st.suche = "";
    }
    if ((r.angelegt || []).length) this._plNamen = null; // der neue gehört jetzt zur Liste
    this._ruf(DOMAIN, "paperless_pruefen", {}).catch(() => {}).then(() => this._laden());
  }

  // Unbenutzte Tags und Typen: je Eintrag Löschen und Behalten, dazu Alle löschen
  _plLeer(b) {
    const art = (e) => (e.art === "tag" ? "Tag" : "Dokumenttyp");
    const knopf = (e, aktion, text, flach = true) => `<button class="knopf${flach ? " flach" : ""}" data-aktion="pl-leer" data-pl="${aktion}" data-art="${esc(e.art)}" data-pid="${esc(e.id)}" data-name="${esc(e.name)}"><span>${text}</span></button>`;
    return `<ul class="pl-leer">${b.eintraege.map((e) => `<li><span><b>${esc(e.name)}</b> <span class="klein">${art(e)}</span></span><span class="knoepfe klein">${knopf(e, "loeschen", "Löschen")}${knopf(e, "behalten", "Behalten")}</span></li>`).join("")}</ul>
      ${b.eintraege.length > 1 ? `<div class="knoepfe klein"><button class="knopf flach" data-aktion="pl-leer" data-pl="alle"><ha-icon icon="mdi:delete-sweep-outline"></ha-icon><span>Alle löschen</span></button></div>` : ""}`;
  }

  _plVerwaltet(o) {
    const u = o.unbenutzt || {};
    const art = (e) => (e.art === "tag" ? "Tag" : "Dokumenttyp");
    const teile = [];
    this._offenMerken();
    const block = (key, titel, inhalt) => `<details class="pl-details" data-hilfe="${key}"${this._hilfeOffen.has(key) ? " open" : ""}><summary>${titel}</summary>${inhalt}</details>`;
    if ((u.vorbereitet || []).length) teile.push(`<div class="klein">Zählen nicht als unbenutzt (vorbereitet): ${u.vorbereitet.map((v) => `<b>${esc(v.name)}</b> (${art(v)}) – ${esc(v.grund)}`).join(" · ")}</div>`);
    if ((u.behalten || []).length) teile.push(block("pl-behalten", `Bewusst behalten (${u.behalten.length})`, `<ul class="pl-leer">${u.behalten.map((e) => `<li><span><b>${esc(e.name || e.id)}</b> <span class="klein">${art(e)}${e.zeit ? ` · seit ${datum(e.zeit)}` : ""}</span></span><span class="knoepfe klein"><button class="knopf flach" data-aktion="pl-leer" data-pl="nicht_behalten" data-art="${esc(e.art)}" data-pid="${esc(e.id)}" data-name="${esc(e.name || "")}"><span>Nicht mehr behalten</span></button></span></li>`).join("")}</ul>`));
    if ((o.geloescht || []).length) teile.push(block("pl-geloescht", `Zuletzt gelöscht (${o.geloescht.length})`, `<ul class="pl-leer">${o.geloescht.map((e) => `<li><span><b>${esc(e.name)}</b> <span class="klein">${art(e)}${e.zeit ? ` · ${datum(e.zeit)}` : ""}</span></span><span class="knoepfe klein"><button class="knopf flach" data-aktion="pl-leer" data-pl="wiederherstellen" data-art="${esc(e.art)}" data-pid="${esc(e.id)}" data-name="${esc(e.name || "")}"><ha-icon icon="mdi:restore"></ha-icon><span>Wiederherstellen</span></button></span></li>`).join("")}</ul>`));
    const aus = Object.entries(o.ausnahmen || {}).filter(([, ids]) => (ids || []).length);
    if (aus.length) teile.push(block("pl-gelassen", `Bewusst so gelassen (${aus.reduce((n, [, ids]) => n + ids.length, 0)})`, `<ul class="pl-leer">${aus.map(([bid, ids]) => `<li><span><b>${esc(BEFUND_NAMEN[bid] || bid)}</b> <span class="klein">${ids.length} Dokument${ids.length === 1 ? "" : "e"}</span></span><span class="knoepfe klein"><button class="knopf flach" data-aktion="pl-wieder" data-befund="${esc(bid)}"><span>Wieder zeigen</span></button></span></li>`).join("")}</ul>`));
    return teile.length ? `<div class="pl-verwaltet">${teile.join("")}</div>` : "";
  }

  async _plUnbenutzt(el) {
    const aktion = el.dataset.pl;
    const daten = aktion === "alle" ? { alle: true } : { art: el.dataset.art, id: Number(el.dataset.pid), name: el.dataset.name || "" };
    const name = el.dataset.name ? `„${el.dataset.name}“` : "";
    if (aktion === "behalten" || aktion === "nicht_behalten") {
      return this._sp.speichern(el, async () => {
        const r = await this._ruf(DOMAIN, "paperless_aufraeumen", { aktion, ...daten });
        if (r.text) this._plMeldung(r.text);
        await this._laden();
        return true;
      }, { laeuft: "…", ok: aktion === "behalten" ? "✓ Bleibt" : "✓ Zählt wieder", fehler: "✗ Ging nicht" });
    }
    if (aktion === "wiederherstellen") {
      return this._sp.speichern(el, async () => {
        const r = await this._ruf(DOMAIN, "paperless_aufraeumen", { aktion, ...daten });
        if (r.text) this._plMeldung(r.text);
        await this._laden();
        return r.ok !== false || r.fehler || false;
      }, { laeuft: "Wird wiederhergestellt …", ok: "✓ Wieder da", fehler: "✗ Nicht wiederhergestellt" });
    }
    // Löschen (einer oder alle): erst frisch prüfen lassen, dann mit Rückfrage
    let plan = null;
    await this._sp.speichern(el, async () => {
      plan = await this._ruf(DOMAIN, "paperless_aufraeumen", { aktion: "pruefen", ...daten });
      const geht = (plan.ergebnisse || []).filter((x) => x.loeschbar);
      if (!geht.length) return plan.fehler || plan.text || "Lässt sich nicht löschen.";
      return null; // gleich kommt die Rückfrage
    }, { laeuft: "Wird geprüft …", fehler: "✗ Geht nicht" });
    const geht = (plan?.ergebnisse || []).filter((x) => x.loeschbar);
    if (!geht.length) return undefined;
    const bleibt = (plan.ergebnisse || []).filter((x) => !x.loeschbar);
    const frage = `${aktion === "alle" ? geht.map((x) => `„${x.name}“`).join(", ") : name} in Paperless löschen?\n\nGeprüft: kein Dokument, keine Ansicht, Mailregel oder kein Workflow nutzt ${geht.length === 1 ? "ihn" : "sie"}. Unter „Zuletzt gelöscht“ lässt ${geht.length === 1 ? "er sich" : "sich jeder"} wiederherstellen (Name, Farbe, Zuweisungsregel).${bleibt.length ? `\n\nBleibt: ${bleibt.map((x) => `„${x.name}“ (${x.grund})`).join("; ")}` : ""}`;
    if (!confirm(frage)) return undefined;
    return this._sp.speichern(el, async () => {
      const r = await this._ruf(DOMAIN, "paperless_aufraeumen", { aktion: "loeschen", ...daten });
      if (r.text) this._plMeldung(r.text);
      await this._laden();
      return (r.ergebnisse || []).some((x) => x.geloescht) ? true : (r.fehler || r.text || false);
    }, { laeuft: "Wird gelöscht …", ok: "✓ Gelöscht", fehler: "✗ Nicht gelöscht" });
  }

  // ------------------------------------------------------------------ Stil

  _css() {
    const dunkel = this._dunkel;
    return `
      :host { display: block; --ink: var(--primary-text-color, ${dunkel ? "#efefef" : "#191919"}); --ink2: var(--secondary-text-color, ${dunkel ? "#9c9c9c" : "#666666"});
        --gitter: ${dunkel ? "#303030" : "#e7e7e7"}; --basis: ${dunkel ? "#474747" : "#c2c2c2"}; --flaeche: var(--card-background-color, ${dunkel ? "#191919" : "#ffffff"});
        --rand: ${dunkel ? "rgba(255,255,255,.10)" : "rgba(11,11,11,.10)"}; --akzent: var(--primary-color, #257de0); }
      ha-card { padding: 12px 16px 8px; position: relative; color: var(--ink); }
      ha-card.teil { padding: 0; border: 0; box-shadow: none; background: none; } .kopf[hidden], .fuss[hidden] { display: none; }
      @keyframes plo-blinken { 50% { opacity: .35; } }
      .arb { display: flex; gap: 10px; align-items: flex-start; padding: 6px 0; border-bottom: 1px solid var(--rand); } .arb > div { min-width: 0; overflow-wrap: anywhere; }
      .arb ha-icon { color: var(--akzent); animation: plo-blinken 1.4s ease-in-out infinite; } @media (prefers-reduced-motion: reduce) { .arb ha-icon { animation: none; } }
      .plo-hin { display: flex; gap: 8px; align-items: center; justify-content: space-between; flex-wrap: wrap; }
      .imp { display: flex; gap: 10px; padding: 6px 0; border-bottom: 1px solid var(--rand); } .imp > div { min-width: 0; overflow-wrap: anywhere; } .imp-zeit { flex: 0 0 42px; padding-top: 2px; }
      .imp-suche { width: 100%; box-sizing: border-box; font: inherit; padding: 8px 10px; margin: 4px 0 8px; border: 1px solid var(--rand); border-radius: 8px; background: none; color: var(--ink); }
      .kopf { display: flex; justify-content: space-between; align-items: flex-start; gap: 8px; }
      .titel { font-size: 20px; font-weight: 600; }
      .unter { color: var(--ink2); font-size: 12px; margin: 2px 0 8px; }
      .warn { color: ${STATUS_FARBE.hoch}; }
      .knoepfe { display: flex; gap: 6px; flex-wrap: wrap; align-items: center; }
      .knopf { display: inline-flex; align-items: center; gap: 4px; border: 1px solid var(--akzent); background: var(--akzent); color: var(--text-primary-color, #fff); border-radius: 18px; padding: 5px 12px; font: inherit; font-size: 13px; cursor: pointer; }
      .knopf.flach { background: transparent; color: var(--akzent); border-color: var(--rand); }
      .knopf ha-icon { --mdc-icon-size: 18px; }
      .knopf.dreht ha-icon { animation: drehen 1s linear infinite; } @keyframes drehen { to { transform: rotate(360deg); } }
      .tabs { display: flex; gap: 4px; overflow-x: auto; padding: 4px 0 8px; border-bottom: 1px solid var(--rand); scrollbar-width: thin; }
      .tab { display: inline-flex; align-items: center; gap: 4px; border: 0; background: transparent; color: var(--ink2); padding: 6px 10px; border-radius: 16px; cursor: pointer; white-space: nowrap; font: inherit; font-size: 13px; }
      .tab.an { background: color-mix(in srgb, var(--akzent) 14%, transparent); color: var(--akzent); font-weight: 600; }
      .tab ha-icon { --mdc-icon-size: 18px; }
      .inhalt { padding-top: 8px; }
      .meldung { background: color-mix(in srgb, var(--akzent) 12%, var(--flaeche)); padding: 6px 10px; border-radius: 8px; margin-top: 8px; font-size: 13px; position: sticky; top: 8px; z-index: 3; }
      .link { border: 0; background: none; color: var(--akzent); cursor: pointer; padding: 0; font: inherit; font-size: inherit; text-align: left; }
      .meldung-knopf { font-size: 13px; font-weight: 600; margin-left: 6px; text-decoration: underline; text-underline-offset: 2px; vertical-align: baseline; }
      .meldung-knopf ha-icon { --mdc-icon-size: 15px; vertical-align: -2px; margin-right: 2px; }
      /* Hinweise abhaken (ab 1.26.0) – wie „Zu tun“ im peBs Assistenten */
      .eingang { display: grid; gap: 8px; margin: 6px 0; } .e-dok { border: 1px solid var(--linie, var(--divider-color)); border-radius: 10px; padding: 8px 10px; }
      .e-kopf { display: flex; gap: 8px; align-items: center; justify-content: space-between; flex-wrap: wrap; } .e-kopf .link { font-weight: 600; text-decoration: underline; text-underline-offset: 2px; min-height: 32px; }
      .e-punkte { list-style: none; margin: 4px 0 0; padding: 0; display: grid; gap: 4px; } .e-punkte li { display: flex; gap: 6px; align-items: flex-start; overflow-wrap: anywhere; } .e-punkte li > span { min-width: 0; }
      .e-punkte ha-icon { flex: none; --mdc-icon-size: 16px; } .e-punkte .gut > ha-icon { color: ${STATUS_FARBE.gut}; } .e-punkte .fehlt > ha-icon { color: var(--error-color, #c62828); }
      .chip.fehlt { color: var(--error-color, #c62828); border-color: color-mix(in srgb, var(--error-color, #c62828) 50%, transparent); }
      .b-kopf > .haken { flex: none; border: 0; background: none; cursor: pointer; padding: 0; color: var(--ink2); line-height: 0; }
      .haken ha-icon { --mdc-icon-size: 22px; } .haken.an { color: ${STATUS_FARBE.gut}; } .haken.an.ohne-tun { color: var(--ink2); }
      .befund.erledigt:not(.ohne-tun) .b-kopf b { text-decoration: line-through; } .befund.ohne-tun .b-kopf b { font-style: italic; }
      .befund.zurueck { border-style: dashed; }
      .h-chips { display: flex; flex-wrap: wrap; align-items: center; gap: 4px; margin: 6px 0 2px; }
      .h-chips .chip { display: inline-flex; align-items: center; gap: 3px; } .h-chips .chip ha-icon { --mdc-icon-size: 13px; }
      .chip.gut { color: ${STATUS_FARBE.gut}; border-color: color-mix(in srgb, ${STATUS_FARBE.gut} 50%, transparent); }
      .chip.spaeter { color: var(--akzent); border-color: color-mix(in srgb, var(--akzent) 50%, transparent); }
      .chip.wieder { background: var(--akzent); color: var(--text-primary-color, #fff); border-color: var(--akzent); font-weight: 600; }
      .klein-link { font-size: 11px; text-decoration: underline; }
      .pebs-wissen { display: flex; gap: 6px; align-items: flex-start; margin: 6px 0; padding: 5px 8px; border-radius: 8px; font-size: 13px; line-height: 1.4; background: color-mix(in srgb, var(--info-color, #039be5) 10%, transparent); border: 1px solid color-mix(in srgb, var(--info-color, #039be5) 40%, transparent); }
      .pebs-wissen ha-icon { --mdc-icon-size: 18px; flex: none; color: var(--info-color, #039be5); }
      .st-wahl { border: 1px solid var(--rand); border-radius: 10px; background: transparent; color: var(--ink2); font: inherit; font-size: 11px; padding: 0 4px; height: 20px; cursor: pointer; }
      .st-wahl option, .st-wahl optgroup { color: initial; }
      .st-wahl.st-zu_pruefen { color: ${this._dunkel ? "#f5c542" : "#8a6100"}; border-color: color-mix(in srgb, #f2a600 60%, transparent); font-weight: 600; }
      .st-wahl.st-zu_klaeren { color: ${this._dunkel ? "#f2a66f" : "#a6501d"}; border-color: color-mix(in srgb, ${STATUS_FARBE.mittel} 60%, transparent); font-weight: 600; }
      .st-wahl.st-wartet, .st-wahl.st-spaeter { color: var(--akzent); border-color: color-mix(in srgb, var(--akzent) 60%, transparent); font-weight: 600; }
      .st-wahl.st-erledigt { color: ${STATUS_FARBE.gut}; }
      .st-wahl.st-hat_sich_erledigt, .st-wahl.st-abgelehnt, .st-wahl.st-ignoriert { color: var(--ink2); font-style: italic; }
      .spaeter-form { display: grid; gap: 6px; margin: 4px 0 8px; padding: 8px 10px; border: 1px solid color-mix(in srgb, var(--akzent) 45%, transparent); border-radius: 10px; }
      .spaeter-form > .klein ha-icon { --mdc-icon-size: 16px; margin-right: 4px; vertical-align: -3px; }
      .spaeter-form .knopf small { color: inherit; opacity: .85; font-weight: 400; margin-left: 2px; }
      .sf-zeile { display: flex; gap: 6px; align-items: center; flex-wrap: wrap; } .sf-zeile input { width: auto; min-width: 150px; }
      .aufklapp { border: 0; font: inherit; cursor: pointer; display: flex; align-items: center; }
      .aufklapp.bereich { width: 100%; box-sizing: border-box; margin: 12px 0 6px; padding: 6px 10px; border-radius: 8px; gap: 8px; background: color-mix(in srgb, var(--ink) ${this._dunkel ? 10 : 6}%, transparent); color: var(--ink2); font-size: 13px; font-weight: 600; text-align: left; }
      .aufklapp.bereich ha-icon { --mdc-icon-size: 16px; color: var(--ink2); flex: none; }
      .aufklapp .ek-text { min-width: 0; display: inline-flex; align-items: center; gap: 6px; }
      .aufklapp.fuss-knopf { width: 100%; box-sizing: border-box; justify-content: flex-end; gap: 2px; margin: 8px 0 14px; padding: 6px 10px; border-radius: 8px; background: color-mix(in srgb, var(--ink) ${this._dunkel ? 10 : 6}%, transparent); color: var(--ink2); font-size: 12px; font-weight: 600; }
      .aufklapp.fuss-knopf ha-icon { --mdc-icon-size: 18px; color: var(--ink2); flex: none; }
      .fuss { color: var(--ink2); font-size: 11px; padding-top: 10px; text-align: center; }
      h3 { font-size: 15px; margin: 18px 0 6px; } h4 { font-size: 13px; margin: 6px 0 4px; }
      p { font-size: 13px; }
      .leer { padding: 24px; text-align: center; color: var(--ink2); } .leer.klein { padding: 8px; font-size: 13px; }
      .klein, small { font-size: 12px; color: var(--ink2); }
      .kacheln { display: grid; grid-template-columns: repeat(auto-fill, minmax(155px, 1fr)); gap: 8px; }
      .kachel { border: 1px solid var(--rand); border-radius: 12px; padding: 10px; position: relative; }
      .kachel.klick { cursor: pointer; } .kachel.klick:hover { border-color: var(--akzent); }
      .kachel ha-icon { position: absolute; right: 8px; top: 8px; color: var(--ink2); --mdc-icon-size: 18px; }
      .k-titel { font-size: 12px; color: var(--ink2); padding-right: 22px; } .k-wert { font-size: 20px; font-weight: 600; margin: 2px 0; font-variant-numeric: tabular-nums; } .k-unter { font-size: 11px; color: var(--ink2); }
      .zwei { display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 10px; }
      .karte { border: 1px solid var(--rand); border-radius: 12px; padding: 8px 10px; margin: 6px 0; }
      .diagramm { display: block; max-width: 100%; overflow: visible; }
      .diagramm text { font-family: system-ui, -apple-system, "Segoe UI", sans-serif; }
      .gitter { stroke: var(--gitter); stroke-width: 1; } .basis { stroke: var(--basis); stroke-width: 1; } .heute { stroke: ${STATUS_FARBE.hoch}; stroke-width: 1; stroke-dasharray: 3 3; }
      .achse { fill: var(--ink2); font-size: 11px; font-variant-numeric: tabular-nums; } .wert { fill: var(--ink); font-size: 11px; font-variant-numeric: tabular-nums; }
      .innen { fill: #fff; font-size: 11px; font-weight: 600; }
      .referenz { fill: none; stroke-width: 2; stroke-dasharray: 5 4; }
      .spanne { stroke: var(--ink2); stroke-width: 1.2; }
      .ring { stroke: var(--flaeche); stroke-width: 2; }
      .legende { display: flex; flex-wrap: wrap; gap: 4px 12px; font-size: 12px; margin: 6px 0; color: var(--ink2); }
      .legende i { display: inline-block; width: 10px; height: 10px; border-radius: 3px; margin-right: 5px; vertical-align: -1px; }
      .tooltip { position: absolute; z-index: 5; max-width: 260px; background: var(--flaeche); color: var(--ink); border: 1px solid var(--rand); border-radius: 8px; padding: 6px 8px; font-size: 12px; box-shadow: 0 2px 8px rgba(0,0,0,.18); pointer-events: none; }
      .tooltip i, .pebs-mk-inhalt i { display: inline-block; width: 8px; height: 8px; border-radius: 2px; margin-right: 4px; }
      section { margin-bottom: 10px; }
      details summary { cursor: pointer; color: var(--akzent); font-size: 12px; margin: 4px 0; }
      details.tabelle { overflow-x: auto; }
      details.b-alle { margin-top: 2px; } details.b-alle > summary { margin: 2px 0; }
      table { border-collapse: collapse; width: 100%; font-size: 12px; } th, td { text-align: left; padding: 3px 6px; border-bottom: 1px solid var(--rand); vertical-align: top; }
      td.zahl, th.zahl { text-align: right; font-variant-numeric: tabular-nums; }
      .fakten th { color: var(--ink2); font-weight: 400; width: 38%; } .fakten td { font-variant-numeric: tabular-nums; }
      .schwere { display: inline-flex; align-items: center; gap: 3px; font-size: 11px; font-weight: 600; color: var(--f); border: 1px solid var(--f); border-radius: 10px; padding: 0 6px 0 3px; white-space: nowrap; }
      .schwere ha-icon { --mdc-icon-size: 14px; } ha-icon.bereich { --mdc-icon-size: 16px; color: var(--ink2); }
      .chip { font-size: 11px; border-radius: 10px; padding: 0 6px; border: 1px solid var(--rand); color: var(--ink2); white-space: nowrap; }
      .befund { border: 1px solid var(--rand); border-radius: 12px; padding: 8px 10px; margin: 6px 0; }
      .gruppe { background: color-mix(in srgb, var(--f) ${dunkel ? 16 : 11}%, var(--flaeche)); border: 1px solid color-mix(in srgb, var(--f) 40%, transparent); border-left: 6px solid var(--f); border-radius: 12px; padding: 10px 12px; margin: 22px 0; }
      .gruppe > h3 { display: flex; align-items: center; gap: 8px; font-size: 17px; margin: 0 0 8px; } .gruppe > h3 ha-icon { --mdc-icon-size: 22px; color: var(--f); flex: none; }
      .gruppe > .befund { background: var(--flaeche); margin: 8px 0 0; } .gruppe > .klein { margin-top: 8px; }
      .g-zahl { display: inline-flex; align-items: center; justify-content: center; box-sizing: border-box; min-width: 20px; height: 20px; padding: 0 6px; border-radius: 10px; font-size: 12px; font-weight: 600; line-height: 1; flex: none; background: var(--accent-color, #ff9800); color: var(--text-accent-color, #fff); }
      .g-summe { display: flex; flex-wrap: wrap; align-items: center; gap: 6px 8px; margin: 10px 0; font-size: 14px; } .g-gesamt { display: inline-flex; align-items: center; gap: 6px; font-weight: 600; } .g-plus { color: var(--ink2); }
      .g-chip { display: inline-flex; align-items: center; gap: 6px; font: inherit; font-size: 13px; cursor: pointer; color: var(--ink); background: color-mix(in srgb, var(--f) ${dunkel ? 16 : 11}%, var(--flaeche)); border: 1px solid color-mix(in srgb, var(--f) 40%, transparent); border-radius: 18px; padding: 5px 10px; }
      .g-chip ha-icon { --mdc-icon-size: 18px; color: var(--f); }
      .pl-leiste { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; margin: 2px 0 6px; }
      .pl-aktion { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; margin: 8px 0 2px; }
      .pl-aktion .knopf[disabled] { opacity: .55; cursor: default; }
      .knopf.aus { opacity: .55; } .knopf.aus:is(.pebs-sp-ok, .pebs-sp-fehler) { opacity: 1; } .knopf.flach.an { background: color-mix(in srgb, var(--akzent) 14%, transparent); }
      .pl-hand { border: 1px solid var(--rand); border-radius: 10px; padding: 8px 10px; margin: 8px 0; background: color-mix(in srgb, var(--akzent) 3%, transparent); }
      .pl-hand-schritt { font-size: 13px; font-weight: 600; margin: 10px 0 4px; } .pl-hand-schritt:first-child { margin-top: 0; }
      .pl-hand-feld { width: 100%; margin: 2px 0 6px; padding: 7px 8px; font-size: 14px; }
      .pl-hand-alle { display: flex; align-items: center; gap: 8px; font-size: 13px; padding: 4px 0; cursor: pointer; }
      ul.pl-hand-liste { list-style: none; padding: 0; margin: 0 0 4px; max-height: 360px; overflow-y: auto; border-top: 1px solid var(--rand); }
      ul.pl-hand-liste li { display: flex; align-items: flex-start; gap: 6px; border-bottom: 1px dashed var(--rand); }
      ul.pl-hand-liste li.fertig { opacity: .6; }
      ul.pl-hand-liste label { flex: 1; min-width: 0; display: flex; gap: 8px; align-items: flex-start; padding: 6px 0; cursor: pointer; font-size: 13px; }
      .pl-hand input[type="checkbox"] { width: 18px; height: 18px; margin: 1px 0 0; flex: none; accent-color: var(--akzent); }
      .pl-hand-titel { min-width: 0; overflow-wrap: anywhere; } .pl-hand-grund { display: block; }
      .pl-hand-link { flex: none; padding: 6px 2px; color: var(--ink2); } .pl-hand-link ha-icon { --mdc-icon-size: 16px; }
      .pl-hand-vorschlaege { display: flex; flex-direction: column; gap: 4px; margin: 2px 0 4px; }
      .pl-hand-k { display: flex; justify-content: space-between; align-items: center; gap: 8px; width: 100%; text-align: left; border: 1px solid var(--rand); background: var(--flaeche); color: var(--ink); border-radius: 8px; padding: 7px 10px; font: inherit; font-size: 13px; cursor: pointer; }
      .pl-hand-k:hover { border-color: var(--akzent); } .pl-hand-k ha-icon { --mdc-icon-size: 18px; }
      .pl-hand-k.neu { justify-content: flex-start; color: var(--akzent); border-style: dashed; }
      .pl-hand-gewaehlt { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; padding: 6px 10px; border-radius: 8px; background: color-mix(in srgb, ${STATUS_FARBE.gut} 12%, transparent); font-size: 13px; }
      .pl-hand-gewaehlt > ha-icon { color: ${STATUS_FARBE.gut}; --mdc-icon-size: 20px; } .pl-hand-gewaehlt > span { flex: 1; min-width: 0; }
      .pl-hand-fuss { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
      .pl-auftrag.hand { border-left-color: ${STATUS_FARBE.gut}; } .pl-auftrag.hand .pl-kopf > ha-icon { color: ${STATUS_FARBE.gut}; }
      .pl-hinweis { margin: 6px 0; color: var(--ink2); }
      .pl-panel { margin: 6px 0; }
      .pl-auftrag { border-left: 3px solid var(--akzent); background: color-mix(in srgb, var(--akzent) 5%, transparent); border-radius: 8px; padding: 6px 10px; margin: 6px 0; font-size: 13px; }
      .pl-auftrag.laeuft { border-left-color: ${STATUS_FARBE.mittel}; }
      .pl-kopf { display: flex; gap: 8px; align-items: flex-start; } .pl-kopf > ha-icon { color: var(--akzent); --mdc-icon-size: 20px; }
      .pl-antwort { margin: 6px 0 4px; white-space: pre-wrap; }
      .pl-details { margin: 4px 0; } .pl-details summary { cursor: pointer; font-size: 13px; }
      .pl-details li.zurueck { opacity: .6; } .pl-details li.grau { color: var(--ink2); } .pl-details li.rot, .rot { color: ${STATUS_FARBE.hoch}; }
      .pl-paar { list-style: none; margin-left: -18px !important; } .pl-paar + .pl-paar { border-top: 1px solid var(--rand); padding-top: 4px; }
      .pl-paar-kopf { display: flex; align-items: center; gap: 10px; cursor: pointer; padding: 6px 2px; min-height: 32px; } .pl-paar-kopf > span { flex: 1; min-width: 0; } .pl-paar-kopf > ha-icon { --mdc-icon-size: 22px; flex: none; color: var(--akzent); }
      .pl-paar-zu { display: flex; justify-content: center; align-items: center; gap: 6px; cursor: pointer; padding: 6px; margin-top: 6px; border-radius: 8px; background: color-mix(in srgb, var(--akzent) 10%, transparent); --mdc-icon-size: 18px; }
      .pl-vorschlaege { margin: 6px 0; } .pl-vorschlaege li { margin: 4px 0 6px; }
      .gruen { color: ${STATUS_FARBE.gut}; }
      ul.pl-leer { list-style: none; padding: 0; margin: 6px 0; } ul.pl-leer li { display: flex; justify-content: space-between; align-items: center; gap: 8px; flex-wrap: wrap; padding: 3px 0; border-bottom: 1px dashed var(--rand); }
      .pl-verwaltet { margin: 8px 0; }
      .befund.pl-fertig .b-kopf > ha-icon { color: ${STATUS_FARBE.gut}; --mdc-icon-size: 20px; }
      ul.gruppen li { margin: 4px 0 8px; } .zusammen { display: flex; gap: 6px; flex-wrap: wrap; align-items: center; margin-top: 4px; }
      .zusammen select { max-width: 100%; } .zusammen .knopf[disabled] { opacity: .6; cursor: progress; }
      .b-kopf { display: flex; gap: 6px; align-items: center; flex-wrap: wrap; } .befund p { margin: 6px 0; font-size: 13px; }
      .b-zahlen { display: flex; gap: 10px; flex-wrap: wrap; font-size: 12px; margin-top: 4px; }
      .spar { color: ${dunkel ? "#53c556" : "#006c10"}; font-weight: 600; } .rauf { color: ${STATUS_FARBE.hoch}; } .runter { color: ${dunkel ? "#53c556" : "#006c10"}; } .frist { color: var(--akzent); } .seit { color: var(--ink2); }
      .quellen { font-size: 11px; color: var(--ink2); margin: 4px 0; } .quellen a, a { color: var(--akzent); cursor: pointer; text-decoration: none; }
      .antwort { font-size: 12px; color: var(--ink2); margin: 4px 0; } .antwort ha-icon { --mdc-icon-size: 14px; }
      .knoepfe.klein .knopf { font-size: 12px; padding: 3px 9px; }
      details.notiz { display: inline-block; } details.notiz textarea { width: 100%; min-width: 220px; }
      select, input, textarea { font: inherit; font-size: 13px; padding: 4px 6px; border: 1px solid var(--rand); border-radius: 6px; background: var(--flaeche); color: var(--ink); box-sizing: border-box; }
      .vertrag { border: 1px solid var(--rand); border-radius: 12px; margin: 6px 0; }
      .v-kopf { display: flex; gap: 10px; align-items: center; padding: 8px 10px; cursor: pointer; }
      .kat { width: 6px; align-self: stretch; border-radius: 3px; flex: none; }
      .v-name { flex: 1; min-width: 0; } .v-name b { display: block; } .v-unter { font-size: 12px; color: var(--ink2); }
      .v-rechts { display: flex; gap: 6px; align-items: center; } .v-detail { padding: 0 10px 10px 26px; }
      ul.klein { padding-left: 18px; margin: 4px 0; } ul.tipps li, ol.schritte-liste li { margin: 4px 0; font-size: 13px; }
      .formular { display: grid; grid-template-columns: repeat(auto-fill, minmax(190px, 1fr)); gap: 6px 10px; margin: 8px 0; font-size: 12px; }
      .formular label { display: flex; flex-direction: column; gap: 2px; color: var(--ink2); } .formular label.zeile { flex-direction: row; align-items: center; gap: 6px; }
      .formular .knoepfe, .formular .ergebnis { grid-column: 1 / -1; } .formular.reihe { align-items: end; }
      .ergebnis table { max-width: 520px; }
      .hinweis { font-size: 12px; color: var(--ink); background: color-mix(in srgb, var(--akzent) 8%, transparent); border-radius: 8px; padding: 6px 10px; margin: 6px 0; }
      .wechsel-oben { border: 2px solid var(--wf); border-radius: 12px; padding: 12px 14px; margin: 6px 0 12px; background: color-mix(in srgb, var(--wf) 9%, transparent); }
      .wechsel-oben .wo-gross { display: flex; align-items: center; gap: 8px; color: var(--wf); font-size: 22px; font-weight: 700; line-height: 1.25; }
      .wechsel-oben .wo-gross ha-icon { --mdc-icon-size: 26px; flex: none; }
      .wechsel-oben .wo-tipp { margin-top: 6px; font-size: 15px; line-height: 1.45; }
      .wechsel-oben .wo-noch { color: var(--ink2); font-size: 13px; }
      .wechsel-oben div.wo-noch { margin-top: 6px; }
      .chip.warn { color: ${STATUS_FARBE.mittel}; border-color: color-mix(in srgb, ${STATUS_FARBE.mittel} 50%, transparent); }
      .urteil { border-left: 4px solid var(--f); } .urteil p { margin: 4px 0 8px; font-size: 13px; line-height: 1.45; }
      .u-status { display: flex; align-items: center; gap: 6px; font-weight: 600; font-size: 15px; margin: 2px 0 4px; } .u-status ha-icon { --mdc-icon-size: 22px; color: var(--f); flex: none; }
      ul.gruende { list-style: none; padding: 0; margin: 4px 0 8px; display: grid; gap: 6px; } ul.gruende li { display: flex; gap: 8px; align-items: flex-start; font-size: 13px; line-height: 1.4; } ul.gruende ha-icon { --mdc-icon-size: 18px; color: var(--ink2); flex: none; margin-top: 1px; }
      .warnliste { margin: 4px 0; padding-left: 18px; font-size: 12px; color: var(--ink2); } .warnliste li { margin: 2px 0; }
      .wissen { border: 1px solid var(--rand); border-radius: 12px; padding: 8px 10px; margin: 6px 0; } .wissen p { margin: 4px 0; }
      .schritte { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 8px; } .schritt { border: 1px solid var(--rand); border-radius: 12px; padding: 8px 10px; } .schritt p { margin: 4px 0; }
      .fortschritt { display: flex; align-items: center; gap: 10px; margin: 4px 0 8px; font-size: 13px; } .balken { flex: 1; height: 10px; border-radius: 5px; background: var(--gitter); overflow: hidden; } .balken i { display: block; height: 100%; border-radius: 5px; }
      .liste-tab { margin: 6px 0; }
      .frist-zeile { display: flex; gap: 12px; padding: 8px 4px; border-bottom: 1px solid var(--rand); } .frist-zeile.vorbei { opacity: .55; }
      .frist-zeile.wichtig .f-datum { color: var(--akzent); font-weight: 600; } .frist-zeile ha-icon { --mdc-icon-size: 16px; color: var(--ink2); }
      .f-datum { min-width: 86px; font-variant-numeric: tabular-nums; } .f-datum small { display: block; }
      details.neu { margin: 10px 0; }
      @media print { .tabs, .knoepfe, details.neu, form, details.pebs-hilfe { display: none; } }
      details.pebs-hilfe { border: 1px dashed var(--divider-color); border-radius: 10px; padding: 6px 10px; margin: 8px 0; }
      details.pebs-hilfe > summary { cursor: pointer; list-style: none; display: flex; gap: 6px; align-items: center; color: var(--akzent); font-size: 13px; font-weight: 500; margin: 0; }
      details.pebs-hilfe > summary::-webkit-details-marker { display: none; }
      details.pebs-hilfe > summary ha-icon { --mdc-icon-size: 18px; flex: none; }
      .pebs-hilfe-text { font-size: 13px; line-height: 1.45; padding-top: 6px; color: var(--primary-text-color); }
      .pebs-hilfe-text ul { margin: 0; padding-left: 18px; display: flex; flex-direction: column; gap: 5px; }
      .pebs-hilfe-text p { margin: 6px 0 0; } .pebs-hilfe-text b { font-weight: 600; }
    `;
  }
}

if (!customElements.get("pebs-paperless-ordnung-karte")) {
  customElements.define("pebs-paperless-ordnung-karte", PebsPaperlessOrdnungKarte);
  window.customCards = window.customCards || [];
  window.customCards.push({ type: "pebs-paperless-ordnung-karte", name: "peBs Paperless-Ordnung", description: "Nur ansehen: Zahlen aus Paperless, was gerade in Arbeit ist und die Liste der Importe", preview: false });
}
