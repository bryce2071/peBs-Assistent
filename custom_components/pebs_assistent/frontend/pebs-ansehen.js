/* peBs Ansehen (ab 1.122.0): eine Datei groß ansehen, mit zwei Fingern zoomen und drucken – für alle peBs-Karten.
 *
 * Aufruf über die Karte des Assistenten (sie ist auf jedem Dashboard geladen und holt diese Datei erst bei Bedarf):
 *   window.pebsAssistent.ansehen(hass, { titel, …, drucken: true })
 * oder ohne Programm in der Karte: das Merkmal data-pebs-ansehen='{"titel": "…", …}' an einem Link, Knopf oder Bild –
 * ein Tipp darauf öffnet die Ansicht (Hörer in pebs-assistent-karte.js). Ohne den Assistenten bleibt ein Link ein Link.
 *
 * Woher die Datei kommt (das Erste, was angegeben ist):
 *   pdf            schon geladenes PDF (pdf.js)            pfad      Adresse in Home Assistant („/api/…“, wird signiert)
 *   paperless_id   Dokument in Paperless                    dokument  Dokument im Assistenten (Kennung „d…“)
 *   bild           Adresse eines Bildes (blob:, data:, diese Seite oder fremd – Fremdes holt Home Assistant, bild.py)
 *   html           Liste einer Karte (Überschriften, Absätze, Tabellen) – wird zu Seiten, quer: true = Querformat (ab 1.124.0)
 * Word, Excel, OpenDocument, Textdateien und Listen macht pebs-blaetter.js zu Seiten, die sich wie ein PDF verhalten.
 * Dazu: titel, link und linkText (Knopf daneben, z. B. „In Paperless“), drucken (gleich mit den Druckangaben öffnen),
 * sprung (ab 1.127.0: Angaben für window.pebsAssistent.oeffnen → Knopf „Im Assistenten“, der dorthin springt).
 *
 * PDFs zeichnen nur die Seiten in der Nähe des Ausschnitts (Handbücher mit hundert Seiten), nach dem Zoomen scharf neu.
 * Drucken: jede Seite als A4-Bild an /api/pebs_assistent/drucken (drucken.py) – gespeichert wird nichts. */
const API = "/api/pebs_assistent";
const ZOOM = [0.5, 0.75, 1, 1.5, 2, 3, 4, 5]; // Stufen der Knöpfe; mit zwei Fingern stufenlos dazwischen
const BLATT = { b: 2480, h: 3508, rand: 47 }; // Druckseite: A4 mit 300 dpi und rundum 4 mm Rand
let blaetterLaedt = null; // pebs-blaetter.js (ab 1.124.0), erst bei Bedarf
const blaetter = () => (blaetterLaedt ||= import(new URL(`./pebs-blaetter.js${new URL(import.meta.url).search}`, import.meta.url).href).catch((err) => { blaetterLaedt = null; throw err; }));
const NEU = `<button data-a="neu" title="Nur diese Datei neu laden"><ha-icon icon="mdi:refresh"></ha-icon>Neu laden</button>`;
const esc = (t) => String(t ?? "").replace(/[&<>"']/g, (z) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[z]));
const icon = (name) => `<ha-icon icon="mdi:${name}"></ha-icon>`;

// ------------------------------------------------------------------ Mit zwei Fingern zoomen (gleich in allen peBs-Karten)
// Jede angezeigte Datei (Seiten eines PDFs, Bild, Foto) lässt sich mit zwei Fingern größer und kleiner ziehen – die Stelle
// zwischen den Fingern bleibt dabei stehen. Am Rechner dasselbe mit Strg + Mausrad bzw. der Zwei-Finger-Geste am Touchpad.
// Gezoomt wird nur die Datei in ihrem Rahmen (der Behälter mit eigenem Rollbalken), nie die ganze Seite.
// Einbinden: PebsZoom.anbinden(shadowRoot, { wahl, stand, ende, min, max }) – mehrfaches Anbinden schadet nicht.
//   wahl   CSS-Auswahl der Behälter (rollbar, enthalten <img> bzw. <canvas>), z. B. ".ent-dok-seiten"
//   stand  (behaelter) → jetziger Zoom der Karte (1 = so breit wie der Platz); fehlt er, merkt sich der Baustein den Zoom
//   ende   (behaelter, zoom) → nach der Geste: die Karte übernimmt den Zoom (Knöpfe, Prozent, PDF scharf neu zeichnen)
// Während der Geste setzt der Baustein nur die Breite der Bilder/Seiten (Höhe folgt) und hält die Stelle fest; der Behälter
// trägt solange die Klasse „pebs-zoomt“, mit Zoom über 1 die Klasse „pebs-gezoomt“ (z. B. für align-items: flex-start).
// Im CSS der Karte für die Behälter: touch-action: pan-x pan-y (sonst zoomt mancher Browser die ganze Seite).
// Einzelnes Foto ohne Zoom-Knöpfe: <div class="pebs-zb"><img …></div>, dazu { wahl: ".pebs-zb", min: 1 } ohne stand/ende und
// im CSS .pebs-zb { overflow: auto; max-height: …; touch-action: pan-x pan-y; } – bei 100 % sieht es aus wie vorher.
// PDF nach der Geste: PebsZoom.scharf(…) zeichnet die Seiten in der neuen Größe nach und tauscht sie erst aus, wenn sie
// fertig sind (kein weißes Aufblitzen, der Ausschnitt bleibt). PebsZoom.skala(…) begrenzt die Bildpunkte je Seite.
const PebsZoom = {
  MIN: 0.5,
  MAX: 5, // gleiche Grenzen wie in der Vorschau des peBs Assistenten (dort eigenes Verfahren: _fingerZoom)
  PIXEL: 16000000, // höchstens so viele Bildpunkte je gezeichneter Seite – mehr zeigt das Gerät als leere Fläche
  PIXEL_ALLE: 80000000, // und für alle gezeichneten Seiten zusammen (Arbeitsspeicher am Handy)
  /* Maßstab für pdf.js: Seite v1 (Maßstab 1) in css Pixel Breite, scharf für die Pixeldichte, aber nie zu groß */
  skala(v1, css, seiten = 1) {
    const dichte = Math.min(window.devicePixelRatio || 1, 3);
    const grenze = Math.min(PebsZoom.PIXEL, PebsZoom.PIXEL_ALLE / Math.max(1, seiten));
    return Math.min((css / v1.width) * dichte, Math.sqrt(grenze / Math.max(1, v1.width * v1.height)));
  },
  /* Gezeichnete Seiten (canvas 1 = Seite 1 …) in ihrer jetzigen Breite scharf neu zeichnen. gilt() = false bricht ab. */
  async scharf(pdf, behaelter, gilt, aufgaben = []) {
    const alte = [...behaelter.querySelectorAll("canvas")];
    for (let i = 0; i < alte.length; i++) {
      if (!gilt()) return;
      try {
        const seite = await pdf.getPage(i + 1);
        const alt = alte[i];
        const viewport = seite.getViewport({ scale: PebsZoom.skala(seite.getViewport({ scale: 1 }), alt.offsetWidth, alte.length) });
        const neu = document.createElement("canvas");
        neu.width = Math.floor(viewport.width);
        neu.height = Math.floor(viewport.height);
        neu.className = alt.className;
        neu.style.cssText = alt.style.cssText;
        const aufgabe = seite.render({ canvas: neu, viewport });
        aufgaben.push(aufgabe);
        await aufgabe.promise;
        if (!gilt()) return;
        neu.style.cssText = alt.style.cssText;
        alt.replaceWith(neu);
      } catch (_err) { return; } // abgebrochen: die bisherigen Seiten bleiben stehen
    }
  },
  anbinden(wurzel, wahlen = {}) {
    if (!wurzel || !wahlen.wahl) return;
    const liste = wurzel.__pebsZoom || (wurzel.__pebsZoom = []);
    if (liste.some((w) => w.wahl === wahlen.wahl)) return;
    liste.push(wahlen);
    if (liste.length > 1) return; // die Hörer gibt es schon
    let g = null; // laufende Geste
    const finde = (ziel) => {
      for (const w of liste) {
        const el = ziel?.closest?.(w.wahl);
        if (el) return { el, w };
      }
      return null;
    };
    const teile = (el) => [...el.querySelectorAll("img, canvas")].filter((t) => t.offsetWidth > 0);
    const beginnen = (el, w, x, y) => {
      const jetzt = Number(w.stand ? w.stand(el) : el.__pebsZ) || 1;
      const alle = teile(el);
      // die Stelle unter den Fingern: das Bild bzw. die Seite dort und der Punkt darin als Anteil
      const weg = (t) => { const q = t.getBoundingClientRect(); return Math.max(q.top - y, y - q.bottom, 0); };
      const bei = alle.length ? alle.reduce((m, t) => (weg(t) < weg(m) ? t : m)) : null;
      const q = bei?.getBoundingClientRect();
      return {
        el, w, z0: jetzt, z: jetzt, bei,
        rx: q ? (x - q.left) / q.width : 0, ry: q ? (y - q.top) / q.height : 0,
        teile: alle.map((t) => ({ t, basis: t.offsetWidth / jetzt })),
      };
    };
    const setzen = (z, x, y) => {
      z = Math.min(g.w.max || PebsZoom.MAX, Math.max(g.w.min || PebsZoom.MIN, z));
      g.z = z; g.x = x; g.y = y;
      const normal = !g.w.ende && z <= 1.01; // einzelnes Foto: bei 100 % wieder genau wie vorher
      for (const { t, basis } of g.teile) {
        t.style.maxWidth = t.style.maxHeight = normal ? "" : "none";
        t.style.width = normal ? "" : `${Math.round(basis * z)}px`;
        t.style.height = normal ? "" : "auto";
      }
      g.el.classList.add("pebs-zoomt");
      g.el.classList.toggle("pebs-gezoomt", z > 1.01);
      const q = g.bei?.getBoundingClientRect();
      if (!q) return;
      g.el.scrollLeft += q.left + g.rx * q.width - x;
      g.el.scrollTop += q.top + g.ry * q.height - y;
    };
    const beenden = () => {
      if (!g) return;
      if (g.x !== undefined && g.z !== 1 && Math.abs(g.z - 1) < 0.06) setzen(1, g.x, g.y); // knapp daneben: wieder volle Breite
      const fertig = g;
      g = null;
      fertig.el.classList.remove("pebs-zoomt");
      const z = Math.round(fertig.z * 100) / 100;
      fertig.el.__pebsZ = z;
      if (Math.abs(z - fertig.z0) < 0.005) return;
      try { fertig.w.ende?.(fertig.el, z); } catch (_err) { /* die Ansicht bleibt, wie sie ist */ }
    };
    const mitte = (a, b) => [(a.clientX + b.clientX) / 2, (a.clientY + b.clientY) / 2];
    const abstand = (a, b) => Math.hypot(a.clientX - b.clientX, a.clientY - b.clientY) || 1;

    wurzel.addEventListener("touchstart", (ev) => {
      if (ev.touches.length !== 2) { if (ev.touches.length > 2) beenden(); return; }
      const f = finde(ev.target);
      if (!f) return;
      const [a, b] = ev.touches;
      const [x, y] = mitte(a, b);
      g = beginnen(f.el, f.w, x, y);
      g.d0 = abstand(a, b);
      if (ev.cancelable) ev.preventDefault();
    }, { passive: false });
    wurzel.addEventListener("touchmove", (ev) => {
      if (!g || ev.touches.length !== 2) return;
      if (ev.cancelable) ev.preventDefault();
      const [a, b] = ev.touches;
      const [x, y] = mitte(a, b);
      setzen(g.z0 * (abstand(a, b) / g.d0), x, y);
    }, { passive: false });
    const los = (ev) => { if (g && ev.touches.length < 2) beenden(); };
    wurzel.addEventListener("touchend", los);
    wurzel.addEventListener("touchcancel", los);

    // Rechner: Strg + Mausrad, Zwei-Finger-Geste am Touchpad (kommt als Mausrad mit Strg an)
    let radZeit = 0;
    wurzel.addEventListener("wheel", (ev) => {
      if (!ev.ctrlKey) return;
      const f = finde(ev.target);
      if (!f) return;
      ev.preventDefault();
      if (!g || g.el !== f.el || g.rad !== true) {
        beenden();
        g = beginnen(f.el, f.w, ev.clientX, ev.clientY);
        g.rad = true;
      }
      const schritt = Math.max(-60, Math.min(60, ev.deltaY));
      setzen(g.z * Math.exp(-schritt / 300), ev.clientX, ev.clientY);
      clearTimeout(radZeit);
      radZeit = setTimeout(() => { if (g?.rad) beenden(); }, 260);
    }, { passive: false });
  },
};

// ------------------------------------------------------------------ Drucken

/* Eine Seite als A4-Bild (JPEG): Querformat gedreht, eingepasst, ohne Farbe schon hier in Grau.
 * quelle = { pdf, nr } oder { bild: <img> bzw. <canvas> } */
export async function druckBlatt(quelle, farbe) {
  let was = quelle.bild;
  let b = was?.naturalWidth || was?.width;
  let h = was?.naturalHeight || was?.height;
  const [pb, ph] = [BLATT.b - 2 * BLATT.rand, BLATT.h - 2 * BLATT.rand];
  if (quelle.pdf) {
    const seite = await quelle.pdf.getPage(quelle.nr);
    const v1 = seite.getViewport({ scale: 1 });
    const quer = v1.width > v1.height;
    const viewport = seite.getViewport({ scale: Math.min(pb / (quer ? v1.height : v1.width), ph / (quer ? v1.width : v1.height)) });
    was = document.createElement("canvas");
    b = was.width = Math.floor(viewport.width);
    h = was.height = Math.floor(viewport.height);
    await seite.render({ canvas: was, viewport, intent: "print" }).promise;
  }
  if (!b || !h) throw new Error("Die Seite ist noch nicht geladen.");
  const blatt = document.createElement("canvas");
  blatt.width = BLATT.b;
  blatt.height = BLATT.h;
  const k = blatt.getContext("2d", { willReadFrequently: !farbe });
  k.fillStyle = "#fff";
  k.fillRect(0, 0, BLATT.b, BLATT.h);
  const quer = b > h;
  const m = Math.min(pb / (quer ? h : b), ph / (quer ? b : h));
  k.save();
  k.translate(BLATT.b / 2, BLATT.h / 2);
  if (quer) k.rotate(Math.PI / 2);
  k.drawImage(was, -b * m / 2, -h * m / 2, b * m, h * m);
  k.restore();
  if (!farbe) {
    const bild = k.getImageData(0, 0, BLATT.b, BLATT.h);
    const p = bild.data;
    for (let i = 0; i < p.length; i += 4) p[i] = p[i + 1] = p[i + 2] = (p[i] * 299 + p[i + 1] * 587 + p[i + 2] * 114) / 1000;
    k.putImageData(bild, 0, 0);
  }
  const blob = await new Promise((ok) => { blatt.toBlob(ok, "image/jpeg", 0.9); });
  if (!blob) throw new Error("Die Seite ließ sich nicht zum Drucken vorbereiten.");
  return blob;
}

/* GET: die Drucker, POST: eine Seite drucken */
async function druckRuf(hass, form) {
  const r = await hass.fetchWithAuth(`${API}/drucken`, form ? { method: "POST", body: form } : {});
  const e = await r.json().catch(() => null);
  if (!e) throw new Error(`Fehler ${r.status}`);
  if (!e.ok) throw new Error(e.fehler || "Nicht gedruckt.");
  return e;
}

const zahl = (w, max) => Math.max(1, Math.min(max, Math.round(Number(w)) || 1));

/* Datei, die weder PDF noch Bild ist, als Seiten (auch für die Vorschau in der Karte des Assistenten) – wirft sonst einen Fehler */
export async function alsSeiten(daten, typ) {
  const b = await blaetter();
  return /^text\/(plain|csv|markdown)$/.test(typ) ? b.ausText(daten) : b.ausOffice(daten);
}

/* Android-App von Home Assistant: Sie öffnet keine neuen Fenster, lädt aber herunter, was sie nicht zeigen kann */
const androidApp = () => !!window.externalApp || (/Android/i.test(navigator.userAgent) && /Home ?Assistant\//i.test(navigator.userAgent));

/* Vorschaubilder gibt es oft auch größer: YouTube-Videos und -Kanäle. Das Erste, das klappt, gilt. */
const groesser = (adresse) => {
  const yt = /^https:\/\/i\.ytimg\.com\/vi\/([\w-]{11})\//.exec(adresse);
  if (yt) return [`https://i.ytimg.com/vi/${yt[1]}/maxresdefault.jpg`, `https://i.ytimg.com/vi/${yt[1]}/hqdefault.jpg`, adresse];
  const kanal = /^https:\/\/yt\d?\.(?:ggpht|googleusercontent)\.com\/.*=s\d+/.test(adresse);
  return kanal ? [adresse.replace(/=s\d+/, "=s800"), adresse] : [adresse];
};

// ------------------------------------------------------------------ Ansicht

const STIL = `
  dialog { position: fixed; inset: 0; width: 100vw; height: 100vh; height: 100dvh; max-width: none; max-height: none; margin: 0; padding: 0; border: 0; box-sizing: border-box;
    background: var(--primary-background-color, #f2f2f2); color: var(--primary-text-color, #1c1c1c); font: 14px/1.4 var(--ha-font-family-body, Roboto, system-ui, sans-serif);
    padding: var(--safe-area-inset-top, env(safe-area-inset-top, 0px)) var(--safe-area-inset-right, 0px) var(--safe-area-inset-bottom, env(safe-area-inset-bottom, 0px)) var(--safe-area-inset-left, 0px); }
  dialog[open] { display: flex; flex-direction: column; }
  dialog::backdrop { background: rgba(0, 0, 0, .6); }
  .kopf { display: flex; align-items: center; gap: 8px; padding: 6px 6px 6px 14px; background: var(--card-background-color, #fff); }
  .titel { flex: 1; min-width: 0; font-size: 16px; font-weight: 600; overflow: hidden; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow-wrap: anywhere; }
  button { font: inherit; color: inherit; cursor: pointer; display: inline-flex; align-items: center; justify-content: center; gap: 6px; min-height: 40px; min-width: 40px; padding: 4px 12px;
    border: 1px solid var(--divider-color, rgba(127, 127, 127, .35)); border-radius: 10px; background: var(--card-background-color, #fff); -webkit-tap-highlight-color: transparent; }
  button.haupt { background: var(--primary-color, #03a9f4); border-color: transparent; color: var(--text-primary-color, #fff); font-weight: 600; }
  button:disabled { opacity: .45; cursor: default; }
  button:focus-visible { outline: 2px solid var(--primary-color, #03a9f4); outline-offset: 2px; }
  button ha-icon { --mdc-icon-size: 20px; }
  .zu { border: 0; min-width: 48px; min-height: 48px; } .zu ha-icon { --mdc-icon-size: 28px; }
  .leiste { display: flex; flex-wrap: wrap; align-items: center; gap: 6px 8px; padding: 0 14px 8px; background: var(--card-background-color, #fff); border-bottom: 1px solid var(--divider-color, rgba(127, 127, 127, .35)); }
  .prozent { min-width: 52px; text-align: center; font-variant-numeric: tabular-nums; } .klein { font-size: 13px; color: var(--secondary-text-color, #666); }
  .druck { padding: 10px 14px; background: var(--card-background-color, #fff); border-bottom: 1px solid var(--divider-color, rgba(127, 127, 127, .35)); display: flex; flex-wrap: wrap; align-items: center; gap: 8px 16px; }
  .druck[hidden] { display: none; } .druck > div { flex-basis: 100%; } .druck label { display: inline-flex; align-items: center; gap: 6px; }
  .druck select, .druck input { font: inherit; min-height: 38px; padding: 4px 8px; box-sizing: border-box; border: 1px solid var(--divider-color, rgba(127, 127, 127, .35)); border-radius: 8px; background: var(--card-background-color, #fff); color: inherit; }
  .druck input { width: 72px; } .druck select { max-width: 60vw; } .druck .knoepfe { display: inline-flex; flex-wrap: wrap; gap: 8px; }
  .rot { color: var(--error-color, #c62828); } .gruen { color: var(--success-color, #2e7d32); }
  .seiten { flex: 1; min-height: 0; overflow: auto; overscroll-behavior: contain; touch-action: pan-x pan-y; -webkit-overflow-scrolling: touch; padding: 8px; box-sizing: border-box;
    display: flex; flex-direction: column; align-items: safe center; gap: 10px; }
  .seiten:focus { outline: none; } .seiten.mitte { justify-content: safe center; }
  .seiten img, .seiten canvas { flex: none; display: block; height: auto; background: #fff; box-shadow: 0 1px 5px rgba(0, 0, 0, .35); -webkit-user-select: none; user-select: none; }
  .text { margin: auto; padding: 16px; max-width: 560px; text-align: center; } .text .knoepfe { display: flex; flex-wrap: wrap; justify-content: center; gap: 8px; margin-top: 12px; }
  .pebs-laden { justify-content: center; margin-top: 30vh; }
  audio { width: min(100%, 600px); margin: auto; }`;

let offen = null; // höchstens eine Ansicht

class Ansicht {
  constructor(hass, o, hilfen, erbt) {
    Object.assign(this, { hass, o, hilfen, z: 1, blaetter: [], seiten: 0, art: "", druck: null, weg: false });
    if (!o.pfad && Number(o.paperless_id) > 0) o.pfad = `${API}/paperless/${Number(o.paperless_id)}`;
    if (!o.pfad && o.dokument) o.pfad = `${API}/datei/${encodeURIComponent(o.dokument)}`;
    this.wirt = document.createElement("div");
    this.wirt.className = "pebs-ansehen";
    const w = this.wirt.attachShadow({ mode: "open" });
    w.innerHTML = `<style>${STIL}</style><dialog aria-label="${esc(o.titel || "Dokument")}">
      <div class="kopf"><span class="titel">${esc(o.titel || "Dokument")}</span><button class="zu" data-a="zu" title="Schließen" aria-label="Schließen">${icon("close")}</button></div>
      <div class="leiste"></div><div class="druck" hidden></div>
      <div class="seiten" tabindex="0" autofocus></div></dialog>`;
    this.dialog = w.querySelector("dialog");
    this.kasten = w.querySelector(".seiten");
    w.addEventListener("click", (ev) => {
      const a = ev.target.closest?.("[data-a]")?.dataset.a;
      if (a) this.aktion(a);
    });
    w.addEventListener("input", (ev) => {
      const f = ev.target.dataset?.druck;
      if (!f || !this.druck) return;
      this.druck[f] = ev.target.value;
      const los = w.querySelector("[data-a=druck-los] span");
      if (los) los.textContent = this.druckText();
    });
    this.dialog.addEventListener("cancel", (ev) => { ev.preventDefault(); this.zu(); }); // Esc bzw. Zurück-Geste im Browser
    this.dialog.addEventListener("close", () => this.zu());
    PebsZoom.anbinden(w, { wahl: ".seiten", stand: () => this.z, ende: (_el, z) => { this.z = z; this.leiste(); this.scharf(); } });
    this.groesse = () => { if (!this.blaetter.length && !this.bild) return; this.masse(); this.scharf(); };
    window.addEventListener("resize", this.groesse);
    // Zurück-Taste am Handy schließt die Ansicht, statt das Dashboard zu verlassen: ein eigener Schritt im Verlauf mit
    // derselben Adresse. Home Assistant und die Karten tun bei gleicher Adresse nichts (_sprungLesen, _kontextLesen).
    this.zurueck = () => { this.imVerlauf = false; this.zu(); };
    // Tasten gehören der Ansicht: Esc schlösse sonst auch ein Fenster der Karte darunter (Fahrtenbuch, CGM-Sensoren)
    this.wirt.addEventListener("keydown", (ev) => ev.stopPropagation());
    document.body.appendChild(this.wirt);
    this.dialog.showModal();
    if (!erbt) history.pushState(history.state, "", location.href); // sonst gilt der Schritt der vorigen Ansicht weiter
    this.imVerlauf = true;
    window.addEventListener("popstate", this.zurueck);
    this.leiste();
    if (o.drucken) this.druckAuf();
    this.laden();
  }

  $(wahl) { return this.wirt.shadowRoot.querySelector(wahl); }

  zu(ersetzt = false) {
    if (this.weg) return;
    this.weg = true;
    if (offen === this) offen = null;
    window.removeEventListener("resize", this.groesse);
    this.hilfen.laden.stopp(this.lade);
    this.beobachter?.disconnect();
    try { this.aufgabe?.cancel(); } catch (_err) { /* schon fertig */ }
    if (this.dialog.open) this.dialog.close();
    this.wirt.remove();
    window.removeEventListener("popstate", this.zurueck);
    if (this.imVerlauf && !ersetzt) history.back(); // den eigenen Schritt wieder wegnehmen
    if (!this.druck?.laeuft) this.freigeben(); // ein laufender Druck braucht das PDF noch
  }

  freigeben() {
    if (this.eigenesPdf) { try { this.pdf?.destroy(); } catch (_err) { /* egal */ } }
    if (this.adresse) URL.revokeObjectURL(this.adresse);
    this.pdf = null;
  }

  // ---------------------------------------------------------------- Laden

  /* Bild ohne Adresse in Home Assistant: blob:, data: und diese Seite direkt, Fremdes über Home Assistant (bild.py) */
  async holenBild(v) {
    const { o, hass } = this;
    if (!o.bild) throw new Error("Zu diesem Eintrag gibt es keine Datei.");
    v.schritt("Abholen");
    const url = new URL(o.bild, location.href);
    const fremd = /^https?:$/.test(url.protocol) && url.origin !== location.origin;
    let antwort;
    for (const adresse of fremd ? groesser(url.href) : [url.href]) {
      antwort = fremd
        ? await hass.fetchWithAuth(`${API}/bild`, { method: "POST", signal: v.signal, headers: { "Content-Type": "application/json" }, body: JSON.stringify({ url: adresse }) })
        : await fetch(adresse, { signal: v.signal });
      v.lebt();
      if (antwort.ok) break;
    }
    if (!antwort.ok) throw new Error((await antwort.text().catch(() => "")).slice(0, 200) || `Fehler ${antwort.status}`);
    const daten = new Uint8Array(await antwort.arrayBuffer());
    v.schritt("Öffnen");
    return { typ: (antwort.headers.get("Content-Type") || "").split(";")[0].trim().toLowerCase(), daten };
  }

  /* Laden über den Baustein PebsLaden der Karte: Zeitgrenze, neuer Versuch von selbst, „Neu laden“ nur für diese Datei */
  async laden() {
    if (this.o.pdf) { this.pdf = this.o.pdf; this.pdfZeigen(); return; }
    const { laden: L, basis, stand } = this.hilfen;
    const el = document.createElement("div");
    this.kasten.classList.remove("mitte");
    this.kasten.replaceChildren(el);
    this.lade = { el };
    await L.los(this.lade, async (v) => {
      if (this.o.html) {
        v.fertig();
        this.pdf = await (await blaetter()).ausHtml(this.o.html, { titel: this.o.titel, quer: !!this.o.quer });
        this.eigenesPdf = true;
        await this.pdfZeigen();
        return;
      }
      const { typ, daten } = this.o.pfad ? await L.holen(v, this.hass, this.o.pfad) : await this.holenBild(v);
      const istPdf = typ === "application/pdf" || (daten[0] === 0x25 && daten[1] === 0x50 && daten[2] === 0x44 && daten[3] === 0x46);
      if (istPdf) {
        const pdf = await L.pdf(v, basis, stand, daten);
        v.fertig();
        this.pdf = pdf;
        this.eigenesPdf = true;
        await this.pdfZeigen();
        return;
      }
      v.fertig();
      if (/^image\//.test(typ)) {
        this.adresse = URL.createObjectURL(new Blob([daten], { type: typ }));
        this.vektor = typ === "image/svg+xml";
        await this.bildZeigen(this.adresse);
      } else if (/^audio\//.test(typ)) {
        this.adresse = URL.createObjectURL(new Blob([daten], { type: typ }));
        this.art = "ton";
        this.kasten.innerHTML = `<audio controls preload="auto" src="${this.adresse}"></audio>`;
        this.leiste();
      } else {
        this.pdf = await alsSeiten(daten, typ);
        this.eigenesPdf = true;
        await this.pdfZeigen();
      }
    }, (err) => this.ladeFehler(err), NEU);
  }

  async ladeFehler(err) {
    if (this.weg) return;
    // Fremdes Bild, das Home Assistant nicht holen kann: wenigstens zeigen (drucken geht dann nicht)
    if (!this.o.pfad && /^https:/.test(this.o.bild || "") && !this.nurAnsehen) {
      this.nurAnsehen = `Dieses Bild lässt sich nicht drucken: ${err?.message || err}`;
      try { await this.bildZeigen(this.o.bild); return; } catch (_err) { /* dann die Meldung */ }
    }
    const text = err?.message || String(err);
    this.fehler(err?.name === "PasswordException" ? "Das PDF ist mit einem Passwort geschützt. Mit „Öffnen“ fragt der Browser danach."
      : text === "Nicht erlaubt" ? "Dieses Dokument dürfen hier nur Administratoren ansehen." : text);
  }

  /* Nur diese Datei noch einmal laden; Zoom und Druckangaben bleiben */
  neu() {
    if (this.druck?.laeuft || this.o.pdf || this.o.html) return;
    this.hilfen.laden.stopp(this.lade);
    this.beobachter?.disconnect();
    try { this.aufgabe?.cancel(); } catch (_err) { /* schon fertig */ }
    this.freigeben();
    Object.assign(this, { bild: null, blaetter: [], adresse: "", art: "", seiten: 0, fehlerText: "", nurAnsehen: "", eigenesPdf: false, vektor: false });
    this.leiste();
    this.laden();
  }

  fehler(text) {
    this.fehlerText = text;
    this.art = "";
    this.bild = null;
    this.druck = null;
    this.druckZeigen();
    this.leiste();
    this.kasten.innerHTML = `<div class="text"><div>${esc(text)}</div><div class="knoepfe">${this.o.pdf || this.o.html ? "" : NEU}${this.knoepfeAussen()}</div></div>`;
  }

  bereit(seiten, art) {
    this.seiten = seiten;
    this.art = art;
    if (this.druck && !this.druck.laeuft) { this.druck.bis = seiten; this.druckZeigen(); }
    this.leiste();
  }

  async bildZeigen(adresse) {
    const bild = new Image();
    bild.alt = this.o.titel || "Bild";
    bild.referrerPolicy = "no-referrer";
    await new Promise((ok, nein) => { bild.onload = ok; bild.onerror = () => nein(new Error("Das Bild lässt sich nicht anzeigen.")); bild.src = adresse; });
    if (this.weg) return;
    this.bild = bild;
    this.kasten.replaceChildren(bild);
    this.kasten.classList.add("mitte");
    this.bereit(1, "bild");
    this.masse();
  }

  async pdfZeigen() {
    const erste = (await this.pdf.getPage(1)).getViewport({ scale: 1 });
    if (this.weg) return;
    this.blaetter = Array.from({ length: this.pdf.numPages }, (_x, i) => {
      const el = document.createElement("canvas");
      el.width = el.height = 1;
      el.style.aspectRatio = `${erste.width} / ${erste.height}`; // bis die Seite gezeichnet ist: so groß wie die erste
      return { el, nr: i + 1, breite: 0, nah: false };
    });
    this.kasten.replaceChildren(...this.blaetter.map((s) => s.el));
    this.bereit(this.blaetter.length, "pdf");
    this.masse();
    const zu = new Map(this.blaetter.map((s) => [s.el, s]));
    this.beobachter = new IntersectionObserver((liste) => {
      for (const x of liste) zu.get(x.target).nah = x.isIntersecting;
      this.zeichnen();
    }, { root: this.kasten, rootMargin: "60% 0px" });
    for (const s of this.blaetter) this.beobachter.observe(s.el);
  }

  // ---------------------------------------------------------------- Größe und Zoom

  /* 100 % = PDF so breit wie der Platz, Bild ganz zu sehen (kleine Bilder höchstens dreifach) */
  masse() {
    const innen = Math.max(160, this.kasten.clientWidth - 16);
    let basis = innen;
    if (this.bild) basis = Math.max(120, Math.min(innen, (this.kasten.clientHeight - 16) * (this.bild.naturalWidth / (this.bild.naturalHeight || 1)), this.vektor ? Infinity : this.bild.naturalWidth * 3));
    this.basis = basis;
    this.setzen();
  }

  setzen() {
    for (const el of this.bild ? [this.bild] : this.blaetter.map((s) => s.el)) {
      el.style.maxWidth = "none";
      el.style.width = `${Math.round(this.basis * this.z)}px`;
      el.style.height = "auto";
    }
  }

  zoomAuf(z) {
    const k = this.kasten;
    const [mx, my] = [(k.scrollLeft + k.clientWidth / 2) / k.scrollWidth, (k.scrollTop + k.clientHeight / 2) / k.scrollHeight];
    this.z = z;
    this.setzen();
    k.scrollLeft = mx * k.scrollWidth - k.clientWidth / 2;
    k.scrollTop = my * k.scrollHeight - k.clientHeight / 2;
    this.leiste();
    this.scharf();
  }

  scharf() {
    if (!this.pdf || this.weg) return;
    try { this.aufgabe?.cancel(); } catch (_err) { /* schon fertig */ }
    this.zeichnen();
  }

  /* Nur die Seiten in der Nähe zeichnen, die nächste zur Mitte zuerst; weit Entferntes gibt seinen Speicher frei */
  async zeichnen() {
    if (this.zeichnet) return;
    this.zeichnet = true;
    try {
      while (!this.weg && this.pdf) {
        for (const s of this.blaetter) if (!s.nah && s.breite) { s.el.width = s.el.height = 1; s.breite = 0; }
        const r = this.kasten.getBoundingClientRect();
        const abstand = (s) => { const q = s.el.getBoundingClientRect(); return Math.abs((q.top + q.bottom) / 2 - (r.top + r.bottom) / 2); };
        const nahe = this.blaetter.filter((s) => s.nah);
        const dran = nahe.filter((s) => Math.abs(s.el.offsetWidth - s.breite) > 1).sort((a, b) => abstand(a) - abstand(b))[0];
        if (!dran) return;
        await this.blatt(dran, nahe.length);
      }
    } finally { this.zeichnet = false; }
  }

  async blatt(s, anzahl) {
    const css = s.el.offsetWidth;
    try {
      const seite = await this.pdf.getPage(s.nr);
      const v1 = seite.getViewport({ scale: 1 });
      s.el.style.aspectRatio = `${v1.width} / ${v1.height}`;
      const viewport = seite.getViewport({ scale: PebsZoom.skala(v1, css, anzahl) });
      const neu = document.createElement("canvas");
      neu.width = Math.floor(viewport.width);
      neu.height = Math.floor(viewport.height);
      this.aufgabe = seite.render({ canvas: neu, viewport });
      await this.aufgabe.promise;
      if (this.weg) return;
      s.el.width = neu.width;
      s.el.height = neu.height;
      s.el.getContext("2d").drawImage(neu, 0, 0); // erst fertig austauschen: kein weißes Aufblitzen
      s.breite = css;
    } catch (err) {
      if (err?.name !== "RenderingCancelledException") s.breite = css; // nicht lesbare Seite nicht endlos versuchen
    }
  }

  // ---------------------------------------------------------------- Knöpfe

  knoepfeAussen() {
    const { o } = this;
    const link = /^https?:/.test(o.link || "") ? `<button data-a="link">${icon("open-in-new")}${esc(o.linkText || "In Paperless")}</button>` : "";
    const fremd = !o.pfad && /^https:/.test(o.bild || "");
    const sprung = o.sprung && window.pebsAssistent?.oeffnen ? `<button data-a="sprung" title="Zu diesem Dokument im peBs Assistenten springen">${icon("arrow-right-bold-box-outline")}Im Assistenten</button>` : "";
    return `${o.pfad || fremd ? `<button data-a="oeffnen" title="In neuem Fenster öffnen">${icon("open-in-new")}Öffnen</button>` : ""}${link}${sprung}`;
  }

  leiste() {
    const zoom = ["pdf", "bild"].includes(this.art);
    this.$(".leiste").innerHTML = `${zoom ? `<button data-a="kleiner" title="Kleiner" aria-label="Kleiner" ${this.z <= ZOOM[0] ? "disabled" : ""}>${icon("magnify-minus-outline")}</button>
      <span class="prozent">${Math.round(this.z * 100)} %</span>
      <button data-a="groesser" title="Größer" aria-label="Größer" ${this.z >= ZOOM[ZOOM.length - 1] ? "disabled" : ""}>${icon("magnify-plus-outline")}</button>
      <button data-a="drucken" title="Auf dem Drucker zu Hause ausdrucken">${icon("printer-outline")}Drucken</button>` : ""}
      ${this.fehlerText ? "" : this.knoepfeAussen()}${this.art && !this.o.pdf && !this.o.html ? `<button data-a="neu" title="Neu laden" aria-label="Neu laden">${icon("refresh")}</button>` : ""}${zoom && this.seiten > 1 ? `<span class="klein">${this.seiten} Seiten</span>` : ""}${this.pdf?.hinweis ? `<span class="klein">${esc(this.pdf.hinweis)}</span>` : ""}`;
  }

  /* Zum Eintrag im Assistenten: erst schließen und den eigenen Schritt im Verlauf zurücknehmen, dann springen – sonst nähme
   * das Zurück gleich wieder den Sprung zurück. */
  springen() {
    const { hass, o } = this;
    let los = false;
    const weiter = () => { if (!los) { los = true; window.pebsAssistent.oeffnen(hass, o.sprung); } };
    window.addEventListener("popstate", () => setTimeout(weiter), { once: true });
    setTimeout(weiter, 500);
    this.zu();
  }

  async aktion(a) {
    if (a === "zu") this.zu();
    else if (a === "neu") this.neu();
    else if (a === "kleiner") this.zoomAuf([...ZOOM].reverse().find((x) => x < this.z - 0.01) || ZOOM[0]);
    else if (a === "groesser") this.zoomAuf(ZOOM.find((x) => x > this.z + 0.01) || ZOOM[ZOOM.length - 1]);
    else if (a === "link") window.open(this.o.link, "_blank", "noopener");
    else if (a === "sprung") this.springen();
    else if (a === "oeffnen") {
      if (!this.o.pfad) { window.open(this.o.bild, "_blank", "noopener,noreferrer"); return; }
      try {
        const s = await this.hass.callWS({ type: "auth/sign_path", path: this.o.pfad, expires: 3600 });
        // Word und Excel kann der Browser nicht zeigen: in der Android-App lädt die Seite selbst sie herunter und bleibt stehen
        if (this.pdf?.hinweis && androidApp()) location.assign(new URL(s.path, location.href).href);
        else window.open(s.path, "_blank", "noopener");
      } catch (err) { this.fehler(`Öffnen nicht möglich: ${err?.message || err}`); }
    } else if (a === "drucken" || a === "druck-zu") {
      if (!this.druck) this.druckAuf();
      else if (!this.druck.laeuft) { this.druck = null; this.druckZeigen(); }
    } else if (a === "druck-los") this.druckLos();
    else if (a === "druck-halt" && this.druck) { this.druck.halt = true; this.druck.laeuft = "Wird angehalten …"; this.druckZeigen(); }
  }

  // ---------------------------------------------------------------- Drucken

  druckText() {
    const d = this.druck;
    const von = zahl(d.von, this.seiten || 1);
    const n = Math.max(von, zahl(d.bis, this.seiten || 1)) - von + 1;
    return n > 1 ? `Jetzt drucken (${n} Seiten)` : "Jetzt drucken";
  }

  druckZeigen() {
    const ort = this.$(".druck");
    const d = this.druck;
    ort.hidden = !d;
    if (!d) { ort.innerHTML = ""; this.nachDruck(); return; }
    const zu = `<button data-a="druck-zu">Schließen</button>`;
    if (d.laedt) ort.innerHTML = `<div>Drucker wird gesucht …</div>`;
    else if (d.laeuft) ort.innerHTML = `<div>${icon("printer-outline")} ${esc(d.laeuft)}</div>${d.halt ? "" : `<button data-a="druck-halt">Anhalten</button>`}`;
    else if (d.fertig) ort.innerHTML = `<div class="gruen">✓ ${esc(d.fertig)}</div>${zu}`;
    else if (!d.drucker?.length) ort.innerHTML = `<div class="rot">${esc(d.fehler || "Home Assistant kennt keinen Drucker. Richte ihn unter Einstellungen → Geräte & Dienste mit „Internet Printing Protocol (IPP)“ ein.")}</div>${zu}`;
    else {
      const wahl = (name, liste) => `<select data-druck="${name}">${liste.map(([w, t]) => `<option value="${esc(w)}"${String(d[name]) === String(w) ? " selected" : ""}>${esc(t)}</option>`).join("")}</select>`;
      ort.innerHTML = `${d.fehler ? `<div class="rot">${esc(d.fehler)}</div>` : ""}<label>Drucker ${wahl("ziel", d.drucker.map((x) => [x.id, x.name]))}</label>
        <label>Farbe ${wahl("farbe", [["0", "Schwarzweiß"], ["1", "Farbe"]])}</label>
        ${this.seiten > 1 ? `<label>Seite <input type="number" inputmode="numeric" min="1" max="${this.seiten}" data-druck="von" value="${esc(d.von)}"> bis <input type="number" inputmode="numeric" min="1" max="${this.seiten}" data-druck="bis" value="${esc(d.bis)}"></label>` : ""}
        <label>Exemplare <input type="number" inputmode="numeric" min="1" max="10" data-druck="exemplare" value="${esc(d.exemplare)}"></label>
        <span class="knoepfe"><button class="haupt" data-a="druck-los" ${this.art ? "" : "disabled"}>${icon("printer")}<span>${esc(this.druckText())}</span></button>${zu}</span>`;
    }
    this.nachDruck();
  }

  /* Ein Bild soll bei 100 % ganz zu sehen sein – auch wenn die Druckangaben Platz brauchen */
  nachDruck() { if (this.bild && this.z === 1) this.masse(); }

  async druckAuf() {
    const d = { laedt: true, farbe: "0", von: 1, bis: this.seiten || 1, exemplare: 1, fehler: "" };
    this.druck = d;
    this.druckZeigen();
    try {
      d.drucker = (await druckRuf(this.hass)).drucker;
      d.ziel = d.drucker[0]?.id || "";
    } catch (err) { d.fehler = `Drucker nicht gefunden: ${err?.message || err}`; }
    d.laedt = false;
    if (this.seiten) d.bis = this.seiten;
    if (this.druck === d && !this.weg) this.druckZeigen();
  }

  async druckLos() {
    const d = this.druck;
    if (!d || d.laeuft || !this.art) return;
    if (this.nurAnsehen) { d.fehler = this.nurAnsehen; this.druckZeigen(); return; }
    const von = zahl(d.von, this.seiten);
    const bis = Math.max(von, zahl(d.bis, this.seiten));
    const titel = this.o.titel || "Dokument";
    const zeigen = () => { if (this.druck === d && !this.weg) this.druckZeigen(); };
    d.fehler = "";
    d.halt = false;
    let nr = von;
    try {
      for (; nr <= bis && !d.halt; nr++) {
        d.laeuft = `Seite ${nr - von + 1} von ${bis - von + 1} geht an den Drucker …`;
        zeigen();
        const form = new FormData();
        form.append("drucker", d.ziel);
        form.append("titel", bis > von ? `${titel} – Seite ${nr}` : titel);
        form.append("farbe", d.farbe);
        form.append("exemplare", String(zahl(d.exemplare, 10)));
        const quelle = this.pdf ? { pdf: this.pdf, nr } : { bild: this.bild };
        form.append("seite", await druckBlatt(quelle, d.farbe === "1"), `seite-${nr}.jpg`);
        await druckRuf(this.hass, form);
      }
      const n = nr - von;
      const wort = `${n} ${n === 1 ? "Seite ist" : "Seiten sind"} beim Drucker angekommen.`;
      if (nr <= bis) { d.fehler = `Angehalten – ${wort}`; d.von = nr; } else d.fertig = `${wort} Gespeichert wurde nichts.`;
    } catch (err) {
      d.fehler = `${nr > von ? `${nr - von} gesendet, ab Seite ${nr} nicht: ` : ""}${err?.message || err}`;
      d.von = nr;
    }
    d.laeuft = "";
    if (this.weg) this.freigeben(); else zeigen();
  }
}

/* Ansicht öffnen; eine schon offene geht dabei zu. hilfen: laden = PebsLaden, basis und stand = Ordner und Version von pdf.js */
export function ansehen(hass, o, hilfen) {
  const vorige = offen;
  vorige?.zu(true);
  offen = new Ansicht(hass, { ...o }, hilfen, !!vorige);
  return true;
}
