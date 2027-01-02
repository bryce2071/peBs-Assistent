/* peBs Blätter (ab 1.124.0): macht aus Listen, Textdateien, Word- und Excel-Dateien gezeichnete Seiten – zum Ansehen, Zoomen
 * und Drucken in der gemeinsamen Ansicht (pebs-ansehen.js) und in der Vorschau des Assistenten. Alles läuft im Browser, nichts
 * wird gespeichert oder verschickt.
 *
 *   ausHtml(html, { titel, quer })   Liste einer Karte: Überschriften, Absätze, Aufzählungen, Tabellen (Kopf auf jeder Seite)
 *   ausText(text)                    Textdatei
 *   ausOffice(daten)                 .docx, .xlsx, .odt, .ods (Zip mit XML) – Text, Tabellen und Bilder, vereinfacht
 * Jede liefert ein Objekt, das sich verhält wie ein PDF von pdf.js (numPages, getPage → getViewport und render, destroy). Deshalb
 * gilt für die Seiten alles, was es für PDFs schon gibt: scharf nachzeichnen, nur die Seiten in der Nähe, drucken.
 *
 * Maße in Punkt (A4 = 595 × 842). Gesetzt wird in „Streifen“: eine Zeile Text, ein Bild oder eine Tabellenzeile. */
const A4 = { b: 595.28, h: 841.89 };
const SANS = 'Roboto, "Segoe UI", "Helvetica Neue", Arial, sans-serif';
const MONO = "ui-monospace, Menlo, Consolas, monospace";
const MAX_ZEILEN = 3000; // je Tabellenblatt – mehr braucht auf dem Tablet zu lange
const MAX_TEIL = 120 * 1024 * 1024; // entpackte Größe eines Teils der Datei
const H_GROESSE = { H1: 15, H2: 12, H3: 10.5, H4: 9.5 };
const BLOCK = new Set(["P", "DIV", "H1", "H2", "H3", "H4", "UL", "OL", "LI", "TABLE", "SECTION", "HR", "PRE", "BODY"]);
const esc = (t) => String(t ?? "").replace(/[&<>"']/g, (z) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[z]));
const klemme = (x, von, bis) => Math.max(von, Math.min(bis, x));

// ------------------------------------------------------------------ Text messen und umbrechen

const messer = document.createElement("canvas").getContext("2d");
const gemessen = new Map();
const art = (s) => `${s.i ? "italic " : ""}${s.b ? "bold " : ""}`;
const familie = (s) => (s.mono ? MONO : SANS);

function breite(text, s) {
  const k = `${s.b ? 1 : 0}${s.i ? 1 : 0}${s.mono ? 1 : 0}${text}`;
  let w = gemessen.get(k);
  if (w === undefined) {
    messer.font = `${art(s)}100px ${familie(s)}`;
    w = messer.measureText(text).width / 100;
    if (gemessen.size > 50000) gemessen.clear();
    gemessen.set(k, w);
  }
  return w * s.pt;
}

const pt = (w) => { const m = /^(-?[\d.]+)(pt|px)?/.exec(w || ""); return m ? Number(m[1]) * (m[2] === "px" ? 0.75 : 1) : 0; };

/* Stil eines Elements: erbt vom Umgebenden; gelesen werden nur Merkmal „style“ und die Art des Elements */
function stil(el, s) {
  const n = { ...s };
  const t = el.tagName;
  if (t === "B" || t === "STRONG" || t === "TH" || H_GROESSE[t]) n.b = true;
  if (t === "I" || t === "EM") n.i = true;
  if (t === "U") n.u = true;
  if (t === "PRE" || t === "CODE") { n.mono = true; n.pre = t === "PRE"; }
  if (H_GROESSE[t]) n.pt = H_GROESSE[t];
  if (t === "SMALL") { n.pt = s.pt * 0.85; n.farbe = "#555"; }
  if (!el.hasAttribute("style")) return n;
  const c = el.style;
  if (c.fontWeight) n.b = c.fontWeight === "bold" || Number(c.fontWeight) >= 600;
  if (c.fontStyle) n.i = c.fontStyle === "italic";
  if (c.textDecoration || c.textDecorationLine) n.u = /underline/.test(c.textDecoration || c.textDecorationLine);
  if (c.fontSize) n.pt = klemme(pt(c.fontSize) || n.pt, 4, 72);
  if (c.color) n.farbe = c.color;
  if (c.textAlign) n.seite = { right: "r", end: "r", center: "m" }[c.textAlign] || "";
  return n;
}

/* Inhalt ohne Blöcke als Liste: {t, s} | {um} | {bild, b, h} */
function laeufe(knoten, s, aus) {
  for (const k of knoten) {
    if (k.nodeType === 3) { if (k.data) aus.push({ t: s.pre ? k.data.replace(/\r\n?/g, "\n") : k.data.replace(/[ \n\r]+/g, " "), s }); continue; }
    if (k.nodeType !== 1) continue;
    if (k.tagName === "BR") aus.push({ um: true, s });
    else if (k.tagName === "IMG") aus.push({ bild: k.dataset.bild, b: pt(k.dataset.b), h: pt(k.dataset.h), s });
    else laeufe(k.childNodes, stil(k, s), aus);
  }
  return aus;
}

/* Läufe in Einheiten zerlegen, zwischen denen umgebrochen werden darf: Wörter (auch über Stilwechsel hinweg), Leerraum,
 * Tabulator, Zeilenende, Bild */
function einheiten(liste) {
  const aus = [];
  let wort = null;
  const zu = () => { if (wort) { aus.push(wort); wort = null; } };
  for (const l of liste) {
    if (l.um || l.bild) { zu(); aus.push(l); continue; }
    for (const stueck of l.t.split(l.s.pre ? /(\n|\t| +)/ : /(\t| +)/)) {
      if (!stueck) continue;
      if (stueck === "\n") { zu(); aus.push({ um: true, s: l.s }); continue; }
      if (stueck === "\t") { zu(); aus.push({ tab: true, s: l.s }); continue; }
      const w = breite(stueck, l.s);
      if (stueck[0] === " ") { zu(); aus.push({ raum: true, b: w, teile: [{ t: stueck, s: l.s, b: w }] }); continue; }
      const teile = stueck.split(/(?<=[^\d\s][-–/])(?=[^\s])/); // nach einem Bindestrich darf umgebrochen werden
      teile.forEach((t, i) => {
        if (i) zu();
        const tb = teile.length > 1 ? breite(t, l.s) : w;
        wort ||= { b: 0, teile: [] };
        wort.b += tb;
        wort.teile.push({ t, s: l.s, b: tb });
      });
    }
  }
  zu();
  return aus;
}

const gleich = (a, b) => a.pt === b.pt && !a.b === !b.b && !a.i === !b.i && !a.u === !b.u && a.farbe === b.farbe && !a.mono === !b.mono;

/* Einheiten in Zeilen der Breite b; jede Zeile als Streifen {h, ops} mit Stellen ab 0/0 */
function zeilen(liste, b, s, o = {}) {
  const fertig = [];
  let z = { x: 0, teile: [], pt: 0, bild: 0 };
  const ende = (leer) => {
    while (z.teile.length && z.teile[z.teile.length - 1].raum) z.x = z.teile.pop().x; // Leerraum am Ende zählt nicht
    const hoch = (z.pt || leer?.pt || s.pt) * 1.24 * (o.zeile || 1);
    const h = Math.max(hoch, z.bild + (z.bild ? 2 : 0));
    const grund = h - hoch * 0.24;
    const dx = s.seite === "r" ? b - z.x : s.seite === "m" ? (b - z.x) / 2 : 0;
    const ops = [];
    for (const t of z.teile) {
      if (t.bild) { ops.push({ bild: t.bild, x: t.x + dx, y: grund - t.h, b: t.b, h: t.h }); continue; }
      const vor = ops[ops.length - 1];
      if (vor?.t !== undefined && gleich(vor.s, t.s) && Math.abs(vor.x + vor.b - t.x - dx) < 0.01) { vor.t += t.t; vor.b += t.b; continue; }
      ops.push({ t: t.t, s: t.s, x: t.x + dx, y: grund, b: t.b });
    }
    fertig.push({ h, ops, grund });
    z = { x: 0, teile: [], pt: 0, bild: 0 };
  };
  const dazu = (t, raum) => { z.teile.push({ ...t, x: z.x, raum }); z.x += t.b; if (t.s) z.pt = Math.max(z.pt, t.s.pt); };
  for (const e of liste) {
    if (e.um) { ende(e.s); continue; }
    if (e.bild) {
      const m = Math.min(1, b / (e.b || 1), (o.hoch || A4.h) / (e.h || 1));
      if (z.x > 0 && z.x + e.b * m > b) ende();
      dazu({ bild: e.bild, b: e.b * m, h: e.h * m });
      z.bild = Math.max(z.bild, e.h * m);
      continue;
    }
    if (e.tab) {
      const ziel = (o.tabs || []).find((x) => x > z.x + 1) || (Math.floor((z.x + 1) / 35.4) + 1) * 35.4;
      if (ziel < b) { z.pt = Math.max(z.pt, e.s.pt); z.x = ziel; } else if (z.x > 0) ende();
      continue;
    }
    if (e.raum) { if (z.teile.length || s.pre) dazu(e.teile[0], true); continue; }
    if (z.x > 0 && z.x + e.b > b + 0.01) ende();
    for (const t of e.teile) {
      let rest = t;
      while (z.x + rest.b > b + 0.01 && rest.t.length > 1) { // ein einzelnes Wort breiter als der Platz: hart trennen
        let n = Math.max(1, Math.floor(rest.t.length * (b - z.x) / rest.b));
        while (n > 1 && breite(rest.t.slice(0, n), t.s) > b - z.x) n--;
        if (n < 1 || (z.x > 0 && breite(rest.t.slice(0, n), t.s) > b - z.x)) { ende(); continue; }
        const vorn = rest.t.slice(0, n);
        dazu({ t: vorn, s: t.s, b: breite(vorn, t.s) });
        ende();
        rest = { t: rest.t.slice(n), s: t.s, b: breite(rest.t.slice(n), t.s) };
      }
      dazu(rest);
    }
  }
  if (z.teile.length || !fertig.length) ende();
  return fertig;
}

// ------------------------------------------------------------------ Blöcke und Tabellen

/* Ab und zu abgeben, damit Home Assistant beim Setzen großer Tabellen bedienbar bleibt */
class Luft {
  constructor() { this.t = performance.now(); }
  async holen() {
    if (performance.now() - this.t < 24) return;
    await new Promise((ok) => { setTimeout(ok); });
    this.t = performance.now();
  }
}

class Satz {
  constructor(hoch) { this.hoch = hoch; this.luft = new Luft(); }

  /* Inhalt eines Elements als Streifen: {h, ops, vor, halten} | {zeile} | {seite} */
  async streifen(el, b, s) {
    const aus = [];
    let inline = [];
    const absatz = (liste, st, o = {}) => {
      const e = einheiten(liste);
      if (!o.immer && !e.some((x) => !x.raum && !x.um)) return;
      const links = o.links || 0;
      const z = zeilen(e, Math.max(20, b - links), st, { ...o, hoch: this.hoch });
      z.forEach((x, i) => {
        if (links) x.ops = x.ops.map((q) => ({ ...q, x: q.x + links }));
        if (!i && o.marke) x.ops.unshift({ t: o.marke, s: st, x: Math.max(0, links - (o.haengt || 12)), y: x.grund, b: breite(o.marke, st) });
        aus.push({ h: x.h, ops: x.ops, vor: i ? 0 : o.vor || 0, nach: i === z.length - 1 ? o.nach || 0 : 0, halten: !!o.halten });
      });
    };
    const leeren = () => { if (inline.length) absatz(laeufe(inline, s, []), s); inline = []; };
    for (const k of el.childNodes) {
      if (k.nodeType !== 1 || !BLOCK.has(k.tagName)) { inline.push(k); continue; }
      leeren();
      await this.luft.holen();
      const st = stil(k, s);
      const t = k.tagName;
      if (t === "HR") {
        if (k.dataset.seite !== undefined) aus.push({ seite: true });
        else aus.push({ h: 1, vor: 5, nach: 5, ops: [{ linie: true, x: 0, y: 0.5, b, farbe: "#bbb" }] });
      } else if (t === "TABLE") aus.push(...await this.tabelle(k, b, s));
      else if (t === "SECTION") aus.push({ seite: true, quer: k.dataset.quer === "1", mal: Number(k.dataset.mal) || 1 }, ...await this.streifen(k, Number(k.dataset.breite) || b, st));
      else if (t === "UL" || t === "OL") {
        let nr = 0;
        for (const li of k.children) {
          nr += 1;
          absatz(laeufe(li.childNodes, stil(li, st), []), stil(li, st), { links: 14, marke: t === "OL" ? `${nr}.` : "•", haengt: t === "OL" ? 14 : 10, vor: nr === 1 ? 2 : 1.5 });
        }
      } else if ([...k.children].some((x) => BLOCK.has(x.tagName))) aus.push(...await this.streifen(k, b, st));
      else {
        const d = k.dataset;
        const c = k.hasAttribute("style") ? k.style : {};
        const kopf = !!H_GROESSE[t];
        absatz(laeufe(k.childNodes, st, []), st, {
          links: pt(c.marginLeft), marke: d.marke, haengt: Number(d.haengt) || 0, zeile: Number(d.zeile) || 0, immer: d.immer !== undefined || t === "PRE",
          tabs: d.tabs ? d.tabs.split(",").map(Number) : null, halten: kopf || d.halten !== undefined,
          vor: c.marginTop ? pt(c.marginTop) : kopf ? (t === "H1" ? 0 : 10) : t === "P" ? 4 : 0, nach: c.marginBottom ? pt(c.marginBottom) : kopf ? 4 : t === "P" ? 2 : 0,
        });
      }
    }
    leeren();
    return aus;
  }

  async tabelle(el, platz, s) {
    const zeile = [...el.rows].map((r) => ({ r, zellen: [...r.cells], kopf: r.parentNode.tagName === "THEAD" }));
    if (!zeile.length) return [];
    if (!zeile.some((z) => z.kopf) && zeile.length > 1 && zeile[0].zellen.length > 1 && zeile[0].zellen.every((c) => c.tagName === "TH")) zeile[0].kopf = true;
    const gitter = el.dataset.gitter !== undefined;
    const ohne = el.dataset.ohne !== undefined;
    const px = gitter ? 3.5 : 4;
    const py = gitter ? 1.6 : 2.6;
    const anzahl = Math.max(...zeile.map((z) => z.zellen.reduce((n, c) => n + (c.colSpan || 1), 0)));
    let b;
    if (el.dataset.breiten) {
      b = el.dataset.breiten.split(",").map((x) => Math.max(6, Number(x) || 30));
      while (b.length < anzahl) b.push(40);
      const ganz = b.reduce((x, y) => x + y, 0);
      if (ganz > platz) b = b.map((x) => x * platz / ganz);
    } else b = await this.spalten(zeile, anzahl, platz, s, px);
    const aus = [];
    const koepfe = [];
    for (const z of zeile) {
      await this.luft.holen();
      let x = 0;
      let i = 0;
      const zellen = [];
      for (const c of z.zellen) {
        let w = 0;
        for (let n = c.colSpan || 1; n > 0 && i < b.length; n--) w += b[i++];
        const streifen = (await this.streifen(c, Math.max(8, w - 2 * px), stil(c, z.kopf ? { ...s, b: true } : s))).map((q) => (q.zeile ? flach(q) : q)).filter((q) => q.ops);
        const grund = c.hasAttribute("style") && c.style.backgroundColor ? c.style.backgroundColor : z.kopf ? "#ececec" : "";
        zellen.push({ x, b: w, streifen, grund, h: streifen.reduce((h, q, n) => h + (n ? q.vor || 0 : 0) + q.h + (q.nach || 0), 0) });
        x += w;
      }
      const reihe = { zeile: zellen, h: Math.max(s.pt * 1.24, ...zellen.map((c) => c.h)) + 2 * py, px, py, b: b.reduce((p, q) => p + q, 0), rahmen: ohne ? "" : gitter ? "gitter" : "linien", koepfe: z.kopf ? [] : koepfe };
      if (z.kopf) koepfe.push(reihe);
      aus.push(reihe);
    }
    aus[0].vor = 4;
    aus[aus.length - 1].nach = 6;
    return aus;
  }

  /* Spaltenbreiten wie im Browser: erst das längste Wort je Spalte, der Rest nach dem Bedarf */
  async spalten(zeile, anzahl, platz, s, px) {
    const eng = new Array(anzahl).fill(12);
    const kurz = new Array(anzahl).fill(12); // wie eng, aber Kurzes („100,00 €“, ein Datum) bleibt auf einer Zeile
    const weit = new Array(anzahl).fill(12);
    for (const z of zeile.slice(0, 600)) {
      await this.luft.holen();
      let i = 0;
      for (const c of z.zellen) {
        const n = c.colSpan || 1;
        if (n === 1) {
          const e = einheiten(laeufe(c.childNodes, stil(c, z.kopf ? { ...s, b: true } : s), []));
          let lang = 0;
          for (const x of e) {
            if (x.um) { lang = 0; continue; }
            lang += x.b || 0;
            if (!x.raum) eng[i] = Math.max(eng[i], (x.b || 0) + 2 * px + 0.5);
            weit[i] = Math.max(weit[i], lang + 2 * px + 0.5);
            if (lang < 70) kurz[i] = Math.max(kurz[i], lang + 2 * px + 0.5);
          }
          kurz[i] = Math.max(kurz[i], eng[i]);
        }
        i += n;
      }
    }
    const summe = (l) => l.reduce((a, c) => a + c, 0);
    const w = summe(weit);
    if (w <= platz) return weit.map((x) => x + (platz - w) * (x / w));
    for (const l of [kurz, eng]) {
      const e = summe(l);
      if (e <= platz) return l.map((x, i) => x + (platz - e) * (Math.max(0, weit[i] - x) / (summe(weit.map((q, n) => Math.max(0, q - l[n]))) || 1)));
    }
    const e = summe(eng);
    return eng.map((x) => x * platz / e);
  }
}

/* Tabellenzeile am Stück als einfacher Streifen (Tabelle in einer Zelle) */
function flach(r) {
  const ops = [];
  reiheSetzen(ops, r, 0, 0, r.h, r.zeile.map((c) => c.streifen));
  return { h: r.h, ops: [{ gruppe: ops, x: 0, y: 0 }], vor: r.vor, nach: r.nach };
}

function reiheSetzen(ops, r, x, y, h, streifen) {
  r.zeile.forEach((c, i) => {
    if (c.grund) ops.push({ x: x + c.x, y, b: c.b, h, grund: c.grund });
    let yy = y + r.py;
    streifen[i].forEach((q, n) => { yy += n ? q.vor || 0 : 0; ops.push({ gruppe: q.ops, x: x + c.x + r.px, y: yy }); yy += q.h + (q.nach || 0); });
    if (r.rahmen === "gitter") ops.push({ rahmen: true, x: x + c.x, y, b: c.b, h });
  });
  if (r.rahmen === "linien") ops.push({ linie: true, x, y: y + h, b: r.b, farbe: "#c4c4c4" });
}

// ------------------------------------------------------------------ Seiten

class Buch {
  constructor(format, quer) { Object.assign(this, { format, quer, mal: 1, seiten: [] }); this.neu(); }

  neu() {
    const { b, h } = this.format;
    const [sb, sh] = this.quer ? [Math.max(b, h), Math.min(b, h)] : [b, h];
    this.seite = { b: sb, h: sh, mal: this.mal, ops: [] };
    this.seiten.push(this.seite);
    const r = this.format.rand;
    Object.assign(this, { x: r.l * this.mal, y: r.o * this.mal, unten: (sh - r.u) * this.mal, leer: true });
  }

  platz() { return this.unten - this.y; }

  nimm(q) {
    if (q.seite) {
      const anders = q.quer !== undefined && (q.quer !== this.quer || q.mal !== this.mal);
      if (q.quer !== undefined) { this.quer = q.quer; this.mal = q.mal; }
      if (!this.leer) this.neu();
      else if (anders) { this.seiten.pop(); this.neu(); }
      return;
    }
    if (q.zeile) { this.reihe(q); return; }
    const vor = this.leer ? 0 : q.vor || 0;
    if (!this.leer && vor + q.h + (q.halten ? 30 : 0) > this.platz()) { this.neu(); this.nimm({ ...q, vor: 0 }); return; }
    this.y += vor;
    if (q.ops.length) this.seite.ops.push({ gruppe: q.ops, x: this.x, y: this.y });
    this.y += q.h + (q.nach || 0);
    this.leer = false;
  }

  reihe(r) {
    const voll = this.unten - this.format.rand.o * this.mal;
    const setzen = (q, h, streifen) => { reiheSetzen(this.seite.ops, q, this.x, this.y, h, streifen); this.y += h; this.leer = false; };
    const umbrechen = () => {
      this.neu();
      const kopf = r.koepfe || [];
      if (kopf.reduce((h, k) => h + k.h, 0) < voll * 0.3) for (const k of kopf) setzen(k, k.h, k.zeile.map((c) => c.streifen));
    };
    if (!this.leer) this.y += r.vor || 0;
    if (r.h > this.platz() && !this.leer && r.h < voll * 0.6) umbrechen();
    if (r.h <= this.platz()) { setzen(r, r.h, r.zeile.map((c) => c.streifen)); this.y += r.nach || 0; return; }
    // Zeile höher als der Platz: auf mehrere Seiten verteilen
    const rest = r.zeile.map((c) => [...c.streifen]);
    for (let runde = 0; rest.some((l) => l.length) && runde < 400; runde++) {
      const p = this.platz() - 2 * r.py;
      let hoch = 0;
      const teil = rest.map((l) => {
        const nimm = [];
        let y = 0;
        while (l.length) {
          const h = (nimm.length ? l[0].vor || 0 : 0) + l[0].h + (l[0].nach || 0);
          if (y + h > p && (nimm.length || !this.leer)) break;
          y += h;
          nimm.push(l.shift());
        }
        hoch = Math.max(hoch, y);
        return nimm;
      });
      if (hoch) setzen(r, hoch + 2 * r.py, teil);
      if (rest.some((l) => l.length)) umbrechen();
    }
    this.y += r.nach || 0;
  }
}

function malen(k, seite, scale, bilder) {
  k.save();
  k.fillStyle = "#fff";
  k.fillRect(0, 0, k.canvas.width, k.canvas.height);
  k.scale(scale / seite.mal, scale / seite.mal);
  k.textBaseline = "alphabetic";
  const los = (ops, dx, dy) => {
    for (const q of ops) {
      const x = q.x + dx;
      const y = q.y + dy;
      if (q.gruppe) los(q.gruppe, x, y);
      else if (q.grund) { k.fillStyle = q.grund; k.fillRect(x, y, q.b, q.h); }
      else if (q.rahmen) { k.strokeStyle = "#9a9a9a"; k.lineWidth = 0.5; k.strokeRect(x, y, q.b, q.h); }
      else if (q.linie) { k.fillStyle = q.farbe; k.fillRect(x, y - 0.25, q.b, 0.5); }
      else if (q.bild) { const b = bilder?.[q.bild]; if (b) k.drawImage(b, x, y, q.b, q.h); }
      else {
        k.fillStyle = q.s.farbe || "#111";
        k.font = `${art(q.s)}${q.s.pt}px ${familie(q.s)}`;
        k.fillText(q.t, x, y);
        if (q.s.u) k.fillRect(x, y + q.s.pt * 0.12, q.b, Math.max(0.4, q.s.pt * 0.05));
      }
    }
  };
  los(seite.ops, 0, 0);
  k.restore();
}

/* Verhält sich wie ein PDF von pdf.js – so weit, wie die Karten es brauchen */
function alsPdf(seiten, bilder, mehr = {}) {
  return {
    numPages: seiten.length, blaetter: true, ...mehr,
    destroy() { for (const b of Object.values(bilder || {})) b.close?.(); },
    async getPage(nr) {
      const s = seiten[nr - 1];
      if (!s) throw new Error(`Seite ${nr} gibt es nicht.`);
      return {
        getViewport: ({ scale = 1 }) => ({ width: s.b * scale, height: s.h * scale, scale }),
        render({ canvas, canvasContext, viewport }) {
          let halt = false;
          return {
            cancel() { halt = true; },
            promise: Promise.resolve().then(() => {
              if (halt) throw Object.assign(new Error("abgebrochen"), { name: "RenderingCancelledException" });
              malen(canvasContext || canvas.getContext("2d"), s, viewport.scale, bilder);
            }),
          };
        },
      };
    },
  };
}

/* HTML (nur Text, Tabellen, Aufzählungen) setzen. o: titel (Fußzeile), quer, pt, format {b, h, rand}, bilder, hinweis */
async function setzen(html, o = {}) {
  const dok = new DOMParser().parseFromString(html, "text/html"); // führt nichts aus und lädt nichts nach
  const format = { ...A4, rand: { l: 42, r: 42, o: 40, u: 44 }, ...o.format };
  const s = { pt: o.pt || 9, farbe: "#111", seite: "" };
  // Kopf- und Fußzeilen (Word): vorab setzen, damit der Platz für den Text stimmt
  const rand = [];
  for (const [was, seite] of [["kopf", "o"], ["fuss", "u"]]) {
    for (const [i, h] of (o[was] || []).entries()) {
      if (!h) continue;
      const teil = (await new Satz(format.h / 3).streifen(new DOMParser().parseFromString(h, "text/html").body, format.b - format.rand.l - format.rand.r, s)).map((q) => (q.zeile ? flach(q) : q)).filter((q) => q.ops);
      let y = 0;
      const ops = teil.map((q, n) => { y += n ? q.vor || 0 : 0; const g = { ops: q.ops, y }; y += q.h + (n < teil.length - 1 ? q.nach || 0 : 0); return g; });
      rand.push({ was, erste: i === 0, ops, h: y });
      format.rand[seite] = Math.max(format.rand[seite], format[`${was}Ab`] + y + 8);
    }
  }
  const innen = (quer) => (quer ? Math.max(format.b, format.h) : format.b) - format.rand.l - format.rand.r;
  const satz = new Satz((o.quer ? Math.min(format.b, format.h) : format.h) - format.rand.o - format.rand.u);
  const buch = new Buch(format, !!o.quer);
  for (const q of await satz.streifen(dok.body, innen(!!o.quer), s)) buch.nimm(q);
  const n = buch.seiten.length;
  buch.seiten.forEach((seite, i) => {
    const ersetzt = (ops) => ops.map((q) => (q.t && /[\uE001\uE002]/.test(q.t) ? { ...q, t: q.t.replaceAll(NUMMER, i + 1).replaceAll(ANZAHL, n) } : q));
    for (const r of rand) if (r.erste === (i === 0)) for (const g of r.ops) seite.ops.push({ gruppe: ersetzt(g.ops), x: format.rand.l, y: g.y + (r.was === "kopf" ? format.kopfAb : seite.h - format.fussAb - r.h) });
  });
  if (o.titel) {
    buch.seiten.forEach((seite, i) => {
      const f = { pt: 7.5, farbe: "#666" };
      const rechts = `Seite ${i + 1} von ${n}`;
      const y = seite.h - 22;
      let links = o.titel;
      while (links.length > 4 && breite(links, f) > seite.b - 2 * format.rand.l - 90) links = `${links.slice(0, -2).trimEnd()}…`;
      seite.ops.push({ t: links, s: f, x: format.rand.l, y, b: 0 }, { t: rechts, s: f, x: seite.b - format.rand.r - breite(rechts, f), y, b: 0 });
    });
  }
  return alsPdf(buch.seiten, o.bilder, { hinweis: o.hinweis || "" });
}

export const ausHtml = (html, o = {}) => setzen(html, { ...o, titel: o.titel || "" });

export function ausText(daten) {
  let text = daten;
  if (typeof daten !== "string") {
    try { text = new TextDecoder("utf-8", { fatal: true }).decode(daten); } catch (_err) { text = new TextDecoder("windows-1252").decode(daten); }
  }
  return setzen(`<pre>${esc(text.slice(0, 2000000)).replace(/\f/g, "\n")}</pre>`, { pt: 9 });
}

// ------------------------------------------------------------------ Word, Excel, OpenDocument (Zip mit XML)

const [SEITE, NUMMER, ANZAHL] = ["\uE000", "\uE001", "\uE002"]; // Merkzeichen: Seitenumbruch im Absatz, Seitenzahl, Anzahl der Seiten
const VEREINFACHT = "Vereinfacht dargestellt – Diagramme, Formen und genaue Anordnung zeigt nur das Original.";
export const istZip = (d) => d[0] === 0x50 && d[1] === 0x4b && d[2] === 0x03 && d[3] === 0x04;
export const istAltesOffice = (d) => d[0] === 0xd0 && d[1] === 0xcf && d[2] === 0x11 && d[3] === 0xe0;

/* Inhaltsverzeichnis der Zip-Datei; lesen(name) → Bytes oder null */
function zip(d) {
  const v = new DataView(d.buffer, d.byteOffset, d.byteLength);
  let e = d.length - 22;
  while (e >= 0 && e > d.length - 66000 && v.getUint32(e, true) !== 0x06054b50) e--;
  if (e < 0 || v.getUint32(e, true) !== 0x06054b50) throw new Error("Die Datei ist beschädigt (kein Inhaltsverzeichnis).");
  const teile = new Map();
  let p = v.getUint32(e + 16, true);
  for (let i = v.getUint16(e + 10, true); i > 0 && p + 46 <= d.length && v.getUint32(p, true) === 0x02014b50; i--) {
    const [n, x, k] = [v.getUint16(p + 28, true), v.getUint16(p + 30, true), v.getUint16(p + 32, true)];
    teile.set(new TextDecoder().decode(d.subarray(p + 46, p + 46 + n)).replace(/\\/g, "/"), { art: v.getUint16(p + 10, true), klein: v.getUint32(p + 20, true), gross: v.getUint32(p + 24, true), ort: v.getUint32(p + 42, true) });
    p += 46 + n + x + k;
  }
  return {
    hat: (name) => teile.has(name),
    async lesen(name) {
      const t = teile.get(name);
      if (!t) return null;
      if (t.gross > MAX_TEIL) throw new Error("Die Datei ist zu groß für die Ansicht.");
      const von = t.ort + 30 + v.getUint16(t.ort + 26, true) + v.getUint16(t.ort + 28, true);
      const roh = d.subarray(von, von + t.klein);
      if (t.art === 0) return roh;
      if (t.art !== 8) throw new Error("Die Datei ist auf eine Art gepackt, die hier nicht geht.");
      if (typeof DecompressionStream !== "function") throw new Error("Dieser Browser ist zu alt für Word- und Excel-Dateien.");
      // selbst lesen und mitzählen: die Größenangabe in der Datei muss nicht stimmen
      const leser = new Blob([roh]).stream().pipeThrough(new DecompressionStream("deflate-raw")).getReader();
      const stuecke = [];
      let n = 0;
      for (;;) {
        const { done, value } = await leser.read();
        if (done) break;
        n += value.length;
        if (n > MAX_TEIL) { leser.cancel().catch(() => {}); throw new Error("Die Datei ist zu groß für die Ansicht."); }
        stuecke.push(value);
      }
      const aus = new Uint8Array(n);
      let o = 0;
      for (const s of stuecke) { aus.set(s, o); o += s.length; }
      return aus;
    },
    async text(name) { const t = await this.lesen(name); return t ? new TextDecoder().decode(t) : ""; },
    async xml(name) { return alsXml(await this.text(name)); },
  };
}

const alsXml = (text) => {
  if (!text) return null;
  const x = new DOMParser().parseFromString(text, "application/xml");
  return x.querySelector("parsererror") ? null : x.documentElement;
};
// Namen ohne Vorsilbe: „w:p“ und „p“ sind dasselbe (Vorsilben sind je Programm verschieden)
const kinder = (el, name) => (el ? [...el.children].filter((c) => c.localName === name) : []);
const kind = (el, ...weg) => weg.reduce((e, name) => (e ? [...e.children].find((c) => c.localName === name) || null : null), el);
const alle = (el, name) => (el ? [...el.getElementsByTagNameNS("*", name)] : []);
const wert = (el, name = "val") => { if (!el) return ""; for (const a of el.attributes) if (a.localName === name) return a.value; return ""; };
const an = (el) => !!el && !["0", "false", "off", "none"].includes(wert(el));
const farbe = (w) => (/^[0-9a-f]{6}$/i.test(w || "") ? `#${w}` : "");

/* Ziele aus der .rels-Datei neben einem Teil: Kennung → Pfad in der Zip */
async function bezuege(z, teil) {
  const ordner = teil.split("/").slice(0, -1).join("/");
  const x = await z.xml(`${ordner}/_rels/${teil.split("/").pop()}.rels`);
  const aus = {};
  for (const r of x ? [...x.children] : []) {
    if (wert(r, "TargetMode") === "External") continue;
    const ziel = wert(r, "Target");
    const weg = (ziel.startsWith("/") ? ziel : `${ordner}/${ziel}`).split("/").filter(Boolean);
    const glatt = [];
    for (const t of weg) { if (t === "..") glatt.pop(); else if (t !== ".") glatt.push(t); }
    aus[wert(r, "Id")] = glatt.join("/");
  }
  return aus;
}

async function bildLaden(z, pfad, bilder) {
  if (!pfad || bilder[pfad] !== undefined) return;
  bilder[pfad] = null;
  const typ = { png: "image/png", jpg: "image/jpeg", jpeg: "image/jpeg", gif: "image/gif", bmp: "image/bmp", webp: "image/webp" }[pfad.split(".").pop().toLowerCase()];
  if (!typ) return; // z. B. .emf – kann kein Browser
  try { bilder[pfad] = await createImageBitmap(new Blob([await z.lesen(pfad)], { type: typ })); } catch (_err) { /* ohne dieses Bild */ }
}

// ---- Word

async function word(z) {
  const DOK = "word/document.xml";
  const koerper = kind(await z.xml(DOK), "body");
  if (!koerper) throw new Error("In der Word-Datei fehlt der Text.");
  const bilder = {};
  const stile = await z.xml("word/styles.xml");
  const nummern = await z.xml("word/numbering.xml");
  const vorlage = {};
  for (const s of kinder(stile, "style")) vorlage[wert(s, "styleId")] = s;
  const standard = kinder(stile, "style").find((s) => wert(s, "default") === "1" && wert(s, "type") === "paragraph");

  // Zeichen- und Absatzangaben: Dokument-Vorgabe → Vorlagenkette → direkt
  const zeichen = (rPr, n) => {
    if (!rPr) return n;
    const q = (name) => kind(rPr, name);
    if (q("b")) n.b = an(q("b"));
    if (q("i")) n.i = an(q("i"));
    if (q("u")) n.u = an(q("u"));
    if (q("caps")) n.gross = an(q("caps"));
    if (q("vanish")) n.weg = an(q("vanish"));
    if (q("sz")) n.pt = Number(wert(q("sz"))) / 2 || n.pt;
    if (q("color")) n.farbe = farbe(wert(q("color")));
    return n;
  };
  const absatzAngaben = (pPr, n) => {
    if (!pPr) return n;
    const q = (name) => kind(pPr, name);
    if (q("jc")) n.seite = wert(q("jc"));
    const a = q("spacing");
    if (a) {
      if (wert(a, "before")) n.vor = Number(wert(a, "before")) / 20;
      if (wert(a, "after")) n.nach = Number(wert(a, "after")) / 20;
      if (wert(a, "line") && wert(a, "lineRule") !== "exact" && wert(a, "lineRule") !== "atLeast") n.zeile = Number(wert(a, "line")) / 240;
    }
    const e = q("ind");
    if (e) {
      const l = wert(e, "left") || wert(e, "start");
      if (l) n.links = Number(l) / 20;
      if (wert(e, "hanging")) n.haengt = Number(wert(e, "hanging")) / 20;
    }
    if (q("numPr")) n.num = { id: wert(kind(q("numPr"), "numId")) || n.num?.id, ebene: Number(wert(kind(q("numPr"), "ilvl")) || 0) };
    if (q("tabs")) n.tabs = kinder(q("tabs"), "tab").filter((t) => wert(t) !== "clear").map((t) => Number(wert(t, "pos")) / 20);
    if (q("contextualSpacing")) n.dicht = an(q("contextualSpacing"));
    if (q("keepNext")) n.halten = an(q("keepNext"));
    if (q("pageBreakBefore")) n.seiteDavor = an(q("pageBreakBefore"));
    return n;
  };
  const kette = (id) => { const l = []; for (let s = vorlage[id]; s && l.length < 12; s = vorlage[wert(kind(s, "basedOn"))]) l.unshift(s); return l; };
  const grundR = zeichen(kind(stile, "docDefaults", "rPrDefault", "rPr"), { pt: 10 });
  const grundP = absatzAngaben(kind(stile, "docDefaults", "pPrDefault", "pPr"), { vor: 0, nach: 0, zeile: 1, links: 0 });

  // Aufzählungen: Zähler je Liste und Ebene
  const abstrakt = {};
  for (const a of kinder(nummern, "abstractNum")) abstrakt[wert(a, "abstractNumId")] = a;
  const liste = {};
  for (const n of kinder(nummern, "num")) liste[wert(n, "numId")] = abstrakt[wert(kind(n, "abstractNumId"))];
  const zaehler = {};
  const buchstabe = (n) => String.fromCharCode(97 + ((n - 1) % 26));
  const roemisch = (n) => [[10, "x"], [9, "ix"], [5, "v"], [4, "iv"], [1, "i"]].reduce((t, [w, r]) => { while (n >= w) { t += r; n -= w; } return t; }, "");
  const marke = (num) => {
    const ebene = kinder(liste[num?.id], "lvl").find((l) => Number(wert(l, "ilvl")) === num.ebene);
    if (!ebene) return null;
    const art_ = wert(kind(ebene, "numFmt"));
    const ang = absatzAngaben(kind(ebene, "pPr"), {});
    if (art_ === "bullet") return { t: "•", ...ang };
    if (art_ === "none") return { t: "", ...ang };
    const z_ = (zaehler[num.id] ||= []);
    z_[num.ebene] = (z_[num.ebene] ?? Number(wert(kind(ebene, "start")) || 1) - 1) + 1;
    z_.length = num.ebene + 1;
    const t = wert(kind(ebene, "lvlText")).replace(/%(\d)/g, (_m, e) => {
      const n = z_[Number(e) - 1] || 1;
      const f = wert(kind(kinder(liste[num.id], "lvl").find((l) => Number(wert(l, "ilvl")) === Number(e) - 1), "numFmt"));
      const w = /Letter/.test(f) ? buchstabe(n) : /Roman/.test(f) ? roemisch(n) : String(n);
      return /^upper/.test(f) ? w.toUpperCase() : w;
    });
    return { t, ...ang };
  };

  const css = (s, grund) => [s.b !== grund.b && `font-weight:${s.b ? "bold" : "normal"}`, s.i && "font-style:italic", s.u && "text-decoration:underline", s.pt !== grund.pt && `font-size:${s.pt}pt`, s.farbe && `color:${s.farbe}`].filter(Boolean).join(";");

  /* Inhalt eines Teils (Text, Kopf- oder Fußzeile) → HTML */
  const teil = async (wurzel, name) => {
    const ziel = await bezuege(z, name);
    const bild = async (el) => {
      const b = alle(el, "blip")[0] || alle(el, "imagedata")[0];
      const pfad = b && ziel[wert(b, "embed") || wert(b, "id")];
      if (!pfad) return "";
      await bildLaden(z, pfad, bilder);
      const m = bilder[pfad];
      if (!m) return "";
      const gr = alle(el, "extent")[0];
      const [w, h] = gr ? [Number(wert(gr, "cx")) / 12700, Number(wert(gr, "cy")) / 12700] : [m.width * 0.75, m.height * 0.75];
      return `<img data-bild="${esc(pfad)}" data-b="${w}" data-h="${h}">`;
    };
    const vorlageVon = (p) => (p?.localName === "p" ? wert(kind(p, "pPr", "pStyle")) || wert(standard, "styleId") : "-");
    const absatz = async (p, inTabelle) => {
      const pPr = kind(p, "pPr");
      const vor = kette(wert(kind(pPr, "pStyle")) || wert(standard, "styleId"));
      const r0 = { ...grundR };
      const a = { ...grundP, ...inTabelle };
      for (const s of vor) { zeichen(kind(s, "rPr"), r0); absatzAngaben(kind(s, "pPr"), a); }
      absatzAngaben(pPr, a);
      if (a.dicht) { // „Keinen Abstand zwischen Absätzen gleicher Formatierung“, z. B. Aufzählungen
        if (vorlageVon(p.previousElementSibling) === vorlageVon(p)) a.vor = 0;
        if (vorlageVon(p.nextElementSibling) === vorlageVon(p)) a.nach = 0;
      }
      let danach = ""; // Inhalt von Textfeldern: hinter den Absatz
      let innen = "";
      let feld = null; // laufendes Feld { was, wert } – Seitenzahlen setzt erst die Seite selbst ein
      const feldArt = (t) => (/\bNUMPAGES\b/.test(t) ? ANZAHL : /\bPAGE\b/.test(t) ? NUMMER : "");
      const lauf = async (el) => {
        for (const k of el.children) {
          const n = k.localName;
          if (n === "fldSimple" && feldArt(wert(k, "instr"))) { innen += feldArt(wert(k, "instr")); continue; }
          if (n === "r") {
            const s = { ...r0 };
            for (const v of kette(wert(kind(k, "rPr", "rStyle")))) zeichen(kind(v, "rPr"), s);
            zeichen(kind(k, "rPr"), s);
            if (s.weg) continue;
            let t = "";
            const c0 = css(s, r0);
            const ablegen = () => { innen += c0 && t ? `<span style="${c0}">${t}</span>` : t; t = ""; };
            for (const c of k.children) {
              const cn = c.localName;
              if (cn === "fldChar") {
                const w = wert(c, "fldCharType");
                if (w === "begin") feld = { was: "", wert: false };
                else if (w === "separate" && feld) { feld.wert = true; t += feldArt(feld.was); } else if (w === "end") { if (feld && !feld.wert) t += feldArt(feld.was); feld = null; }
              } else if (cn === "instrText") { if (feld) feld.was += c.textContent; }
              else if (feld?.wert && feldArt(feld.was)) continue; // die gespeicherte Zahl weglassen
              else if (cn === "t") t += esc(s.gross ? c.textContent.toUpperCase() : c.textContent);
              else if (cn === "tab") t += "\t";
              else if (cn === "noBreakHyphen") t += "‑";
              else if (cn === "sym") t += "•";
              else if (cn === "br" || cn === "cr") { if (wert(c, "type") === "page") { ablegen(); innen += SEITE; } else t += "<br>"; }
              else if (cn === "drawing" || cn === "pict" || cn === "object" || cn === "AlternateContent") {
                const q = cn === "AlternateContent" ? kind(c, "Choice") || c : c;
                t += await bild(q);
                for (const f of alle(q, "txbxContent")) danach += await bloecke(f);
              }
            }
            ablegen();
          } else if (["hyperlink", "ins", "smartTag", "fldSimple", "sdt", "sdtContent", "dir", "bdo"].includes(n)) await lauf(k);
        }
      };
      await lauf(p);
      const m = a.num && a.num.id !== "0" ? marke(a.num) : null;
      if (m) { if (pPr && !kind(pPr, "ind")) { a.links = m.links ?? a.links; } a.haengt ??= m.haengt ?? 18; }
      const st = [`font-size:${r0.pt}pt`, r0.b && "font-weight:bold", r0.i && "font-style:italic", r0.farbe && `color:${r0.farbe}`, /right|end/.test(a.seite || "") && "text-align:right", a.seite === "center" && "text-align:center",
        `margin-top:${klemme(a.vor, 0, 60)}pt`, `margin-bottom:${klemme(a.nach, 0, 60)}pt`, a.links > 0 && `margin-left:${klemme(a.links, 0, 300)}pt`].filter(Boolean).join(";");
      const merk = `${m?.t ? ` data-marke="${esc(m.t)}" data-haengt="${a.haengt || 12}"` : ""}${a.zeile && a.zeile !== 1 ? ` data-zeile="${klemme(a.zeile, 0.8, 3)}"` : ""}${a.tabs?.length ? ` data-tabs="${a.tabs.map((t) => t - (a.links || 0)).sort((x, y) => x - y).join(",")}"` : ""}${a.halten ? " data-halten" : ""}`;
      const stuecke = innen.split(SEITE); // Seitenumbruch im Absatz
      return (a.seiteDavor ? "<hr data-seite>" : "") + stuecke.map((t) => `<p style="${st}" data-immer${merk}>${t}</p>`).join("<hr data-seite>") + danach;
    };
    const tabelle = async (t) => {
      const spalten = kinder(kind(t, "tblGrid"), "gridCol").map((g) => Number(wert(g, "w")) / 20);
      const tPr = kind(t, "tblPr");
      const tStil = kette(wert(kind(tPr, "tblStyle")));
      const rand = kind(tPr, "tblBorders") || tStil.map((s) => kind(s, "tblPr", "tblBorders")).filter(Boolean).pop();
      const inZelle = {};
      for (const s of tStil) absatzAngaben(kind(s, "pPr"), inZelle);
      const mitRand = rand && [...rand.children].some((b) => !["none", "nil"].includes(wert(b)));
      let html = "";
      for (const r of kinder(t, "tr")) {
        let zellen = "";
        for (const c of kinder(r, "tc")) {
          const cPr = kind(c, "tcPr");
          const vm = kind(cPr, "vMerge");
          const fuell = farbe(wert(kind(cPr, "shd"), "fill"));
          zellen += `<td colspan="${Number(wert(kind(cPr, "gridSpan"))) || 1}"${fuell ? ` style="background-color:${fuell}"` : ""}>${vm && wert(vm) !== "restart" ? "" : await bloecke(c, inZelle)}</td>`;
        }
        html += kind(r, "trPr", "tblHeader") ? `<thead><tr>${zellen}</tr></thead>` : `<tr>${zellen}</tr>`;
      }
      return `<table ${mitRand ? "data-gitter" : "data-ohne"}${spalten.length ? ` data-breiten="${spalten.join(",")}"` : ""}>${html}</table>`;
    };
    const bloecke = async (el, inTabelle) => {
      let html = "";
      for (const k of el.children) {
        if (k.localName === "p") html += await absatz(k, inTabelle);
        else if (k.localName === "tbl") html += await tabelle(k);
        else if (["sdt", "sdtContent", "ins", "customXml"].includes(k.localName)) html += await bloecke(k, inTabelle);
      }
      return html;
    };
    return bloecke(wurzel);
  };

  // Seitenmaß, Ränder, Kopf- und Fußzeile des ersten Abschnitts
  const ab = alle(koerper, "sectPr");
  const erster = ab[0];
  const gr = kind(erster, "pgSz");
  const ra = kind(erster, "pgMar");
  const mass = (el, name, sonst) => { const w = Number(wert(el, name)) / 20; return w > 0 ? w : sonst; };
  const format = { b: klemme(mass(gr, "w", A4.b), 200, 1700), h: klemme(mass(gr, "h", A4.h), 200, 1700) };
  format.rand = { l: klemme(mass(ra, "left", 56), 20, format.b / 4), r: klemme(mass(ra, "right", 56), 20, format.b / 4), o: klemme(mass(ra, "top", 56), 20, 110), u: klemme(mass(ra, "bottom", 56), 20, 110) };
  const ziele = await bezuege(z, DOK);
  // [erste Seite, übrige Seiten]; eine eigene erste Seite gilt nur, wenn sie eingeschaltet ist
  const eigeneErste = an(kind(erster, "titlePg"));
  const zusatz = async (was) => {
    const lesen = async (typ) => {
      const ref = kinder(erster, was).find((r) => wert(r, "type") === typ);
      const name = ref && ziele[wert(ref, "id")];
      const x = name && await z.xml(name);
      const html = x ? await teil(x, name) : "";
      return /\S/.test(html.replace(/<(?!img)[^>]+>/g, "")) ? html : "";
    };
    const sonst = await lesen("default");
    return [eigeneErste ? await lesen("first") : sonst, sonst];
  };
  format.kopfAb = klemme(mass(ra, "header", 35), 10, 100);
  format.fussAb = klemme(mass(ra, "footer", 35), 10, 100);
  const kopf = await zusatz("headerReference");
  const fuss = await zusatz("footerReference");
  return setzen(await teil(koerper, DOK), { pt: grundR.pt, format, bilder, kopf, fuss, hinweis: VEREINFACHT });
}

// ---- Zahlen wie in Excel

const FORMATE = { 1: "0", 2: "0.00", 3: "#,##0", 4: "#,##0.00", 9: "0%", 10: "0.00%", 11: "0.00E+00", 14: "dd.mm.yyyy", 15: "d. mmm yy", 16: "d. mmm", 17: "mmm yy", 18: "hh:mm", 19: "hh:mm:ss", 20: "hh:mm", 21: "hh:mm:ss", 22: "dd.mm.yyyy hh:mm",
  37: "#,##0", 38: "#,##0", 39: "#,##0.00", 40: "#,##0.00", 41: "#,##0", 42: "#,##0 €", 43: "#,##0.00", 44: "#,##0.00 €", 45: "mm:ss", 46: "[h]:mm:ss", 47: "mm:ss" };
const MONATE = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember"];
const TAGE = ["Sonntag", "Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag"];

export function zahlText(x, format, ab1904 = false) {
  if (!Number.isFinite(x)) return String(x);
  const teile = (format || "").split(/;(?=(?:[^"]*"[^"]*")*[^"]*$)/);
  let f = x < 0 && teile.length > 1 ? teile[1] : x === 0 && teile.length > 2 ? teile[2] : teile[0];
  const eigenesMinus = x < 0 && teile.length > 1;
  f = f.replace(/\[\$([^\]-]*)[^\]]*\]/g, '"$1"').replace(/\[(?!h+\]|m+\]|s+\])[^\]]*\]/gi, "").replace(/_./g, " ").replace(/\*./g, "").replace(/\\(.)/g, '"$1"');
  const nackt = f.replace(/"[^"]*"/g, "");
  if (!f || /^(general|standard|@)$/i.test(nackt.trim())) return x.toLocaleString("de-DE", { useGrouping: false, maximumFractionDigits: 9 });
  if (/[dmyhst]/i.test(nackt) && !/[0#?]/.test(nackt.replace(/s\.0+/gi, ""))) {
    const d = new Date(Math.round((x + (ab1904 ? 1462 : 0) - 25569) * 86400) * 1000);
    const z = (n, l) => String(n).padStart(l, "0");
    let nachStunde = false;
    return f.replace(/"([^"]*)"|\[h+\]|y+|m+|d+|h+|s+(?:\.0+)?|AM\/PM|t+/gi, (t, fest, ort) => {
      if (fest !== undefined) return fest;
      const k = t.toLowerCase();
      const l = t.length;
      if (k[0] === "[") { nachStunde = true; return String(Math.floor(x * 24)); }
      if (k[0] === "y") return l > 2 ? d.getUTCFullYear() : z(d.getUTCFullYear() % 100, 2);
      if (k[0] === "d" || k[0] === "t") return l > 3 ? TAGE[d.getUTCDay()] : l === 3 ? TAGE[d.getUTCDay()].slice(0, 2) : z(d.getUTCDate(), l);
      if (k[0] === "h") { nachStunde = true; return z(d.getUTCHours(), l); }
      if (k[0] === "s") { nachStunde = false; return z(d.getUTCSeconds(), 2); }
      if (k[0] === "a") return "";
      if (nachStunde || /^[^a-z]*s/i.test(f.slice(ort + l))) { nachStunde = false; return z(d.getUTCMinutes(), l); } // „m“ nach Stunden oder vor Sekunden = Minuten
      return l > 3 ? MONATE[d.getUTCMonth()] : l === 3 ? MONATE[d.getUTCMonth()].slice(0, 3) : z(d.getUTCMonth() + 1, l);
    }).trim();
  }
  const muster = /[#0?][#0?,]*(?:\.[#0?]*)?(?:E[+-]0+)?/i.exec(nackt)?.[0];
  if (!muster) return f.replace(/"/g, "").trim();
  const prozent = nackt.includes("%");
  const [ganz, bruch = ""] = muster.replace(/E.*$/i, "").split(".");
  const n = (eigenesMinus ? Math.abs(x) : x) * (prozent ? 100 : 1);
  const text = /E/i.test(muster) ? n.toExponential(bruch.length).replace(".", ",")
    : n.toLocaleString("de-DE", { useGrouping: ganz.includes(","), minimumFractionDigits: (bruch.match(/0/g) || []).length, maximumFractionDigits: bruch.length, minimumIntegerDigits: klemme((ganz.match(/0/g) || []).length, 1, 21) });
  let gesetzt = false;
  return f.replace(/"([^"]*)"|[#0?][#0?,]*(?:\.[#0?]*)?(?:E[+-]0+)?/gi, (_t, fest) => { if (fest !== undefined) return fest; if (gesetzt) return ""; gesetzt = true; return text; }).replace(/\s+/g, " ").trim();
}

const spalteNr = (ref) => { let n = 0; for (const c of /^[A-Z]+/.exec(ref || "")?.[0] || "") n = n * 26 + c.charCodeAt(0) - 64; return n - 1; };

/* Blatt → <section>: so breit wie nötig; breite Tabellen quer und verkleinert, bis alle Spalten auf eine Seite passen */
function blattHtml(name, breiten, reihen, mehr, allein) {
  const summe = breiten.reduce((a, b) => a + b, 0);
  const hoch = A4.b - 48;
  const quer = A4.h - 48;
  const istQuer = summe > hoch * 1.05;
  const mal = klemme(summe / (istQuer ? quer : hoch), 1, 6);
  return `<section data-quer="${istQuer ? 1 : 0}" data-mal="${mal}" data-breite="${(istQuer ? quer : hoch) * mal}">${allein ? "" : `<h2 style="font-size:${10 * mal}pt">${esc(name)}</h2>`}${reihen.length ? `<table data-gitter data-breiten="${breiten.join(",")}">${reihen.join("")}</table>` : `<p>Dieses Blatt ist leer.</p>`}${mehr ? `<p>… ${mehr.toLocaleString("de-DE")} weitere Zeilen stehen nur in der Datei selbst.</p>` : ""}</section>`;
}
const BLATT_FORMAT = { ...A4, rand: { l: 24, r: 24, o: 26, u: 30 } };

async function excel(z) {
  const MAPPE = "xl/workbook.xml";
  const mappe = await z.xml(MAPPE);
  const ziele = await bezuege(z, MAPPE);
  const ab1904 = ["1", "true"].includes(wert(kind(mappe, "workbookPr"), "date1904"));
  const texte = kinder(await z.xml("xl/sharedStrings.xml"), "si").map((si) => alle(si, "t").filter((t) => t.parentNode.localName !== "rPh").map((t) => t.textContent).join(""));
  const st = await z.xml("xl/styles.xml");
  const formate = { ...FORMATE };
  for (const f of kinder(kind(st, "numFmts"), "numFmt")) formate[wert(f, "numFmtId")] = wert(f, "formatCode");
  const schriften = kinder(kind(st, "fonts"), "font").map((f) => ({ b: an(kind(f, "b")), i: an(kind(f, "i")), pt: Number(wert(kind(f, "sz"))) || 11, farbe: farbe(wert(kind(f, "color"), "rgb").slice(-6)) }));
  const fuellung = kinder(kind(st, "fills"), "fill").map((f) => (wert(kind(f, "patternFill"), "patternType") === "solid" ? farbe(wert(kind(f, "patternFill", "fgColor"), "rgb").slice(-6)) : ""));
  const zellstil = kinder(kind(st, "cellXfs"), "xf").map((x) => ({ format: formate[wert(x, "numFmtId")] || "", schrift: schriften[Number(wert(x, "fontId"))] || {}, grund: fuellung[Number(wert(x, "fillId"))] || "", seite: wert(kind(x, "alignment"), "horizontal") }));
  const blaetter = kinder(kind(mappe, "sheets"), "sheet").filter((s) => !/hidden/i.test(wert(s, "state")));
  const fertig = [];
  for (const b of blaetter.slice(0, 40)) {
    const text = await z.text(ziele[wert(b, "id")] || "");
    if (!text) continue;
    // nur die ersten Zeilen einlesen: ein Export mit zehntausend Buchungen legte sonst das Tablet lahm
    let ende = 0;
    let n = 0;
    for (; n < MAX_ZEILEN && ende >= 0; n++) ende = text.indexOf("</row>", ende + 1);
    const schluss = text.indexOf("</sheetData>");
    const gekuerzt = ende > 0 && schluss > ende + 6;
    const x = alsXml(gekuerzt ? text.slice(0, ende + 6) + text.slice(schluss) : text);
    if (!x) continue;
    const mehr = gekuerzt ? (text.slice(ende + 6, schluss).match(/<row[ >]/g) || []).length : 0;
    const verbunden = new Map();
    for (const m of kinder(kind(x, "mergeCells"), "mergeCell")) {
      const [von, bis] = wert(m, "ref").split(":");
      if (bis) verbunden.set(von, { bis: spalteNr(bis) });
    }
    const spalten = [];
    for (const c of kinder(kind(x, "cols"), "col")) for (let i = Number(wert(c, "min")) - 1; i < Math.min(Number(wert(c, "max")), 400); i++) spalten[i] = { weg: wert(c, "hidden") === "1", b: Number(wert(c, "width")) };
    const zeile = [];
    let letzte = -1;
    let zuletzt = -1;
    for (const r of kinder(kind(x, "sheetData"), "row")) {
      if (wert(r, "hidden") === "1") continue;
      const nr = (Number(wert(r, "r")) || zuletzt + 2) - 1;
      const zellen = [];
      let i = -1;
      for (const c of r.children) {
        i = wert(c, "r") ? spalteNr(wert(c, "r")) : i + 1;
        const s = zellstil[Number(wert(c, "s"))] || {};
        const art_ = wert(c, "t");
        const roh = kind(c, "v")?.textContent ?? "";
        let t = "";
        let rechts = false;
        if (art_ === "s") t = texte[Number(roh)] ?? "";
        else if (art_ === "inlineStr") t = alle(c, "t").map((q) => q.textContent).join("");
        else if (art_ === "b") t = roh === "1" ? "WAHR" : roh === "0" ? "FALSCH" : "";
        else if (art_ === "d") t = roh.slice(0, 10).split("-").reverse().join(".");
        else if (art_ === "str" || art_ === "e") t = roh;
        else if (roh !== "") { t = zahlText(Number(roh), s.format, ab1904); rechts = true; }
        if (t === "" && !s.grund) continue;
        if (t !== "" && i < 400) letzte = Math.max(letzte, i);
        zellen[i] = { t, s, rechts, bis: verbunden.get(wert(c, "r"))?.bis };
      }
      // einzelne leere Zeilen dazwischen bleiben als Abstand erhalten
      for (let l = zuletzt + 1; l < nr && l < zuletzt + 4 && zuletzt >= 0; l++) zeile.push([]);
      zuletzt = nr;
      zeile.push(zellen);
    }
    while (zeile.length && !zeile[zeile.length - 1].some((c) => c?.t)) zeile.pop();
    const sicht = [];
    for (let i = 0; i <= letzte; i++) if (!spalten[i]?.weg) sicht.push(i);
    const standardB = Number(wert(kind(x, "sheetFormatPr"), "defaultColWidth")) || 10.7;
    const breiten = sicht.map((i) => klemme((spalten[i]?.b || standardB) * 5.4 + 4, 10, 420));
    const reihen = zeile.map((zellen) => {
      let html = "";
      for (let k = 0; k < sicht.length; k++) {
        const i = sicht[k];
        const c = zellen[i];
        if (!c) { html += "<td></td>"; continue; }
        let spanne = 1;
        if (c.bis > i) spanne = sicht.filter((q) => q >= i && q <= c.bis).length || 1;
        else if (c.t && !c.rechts && !/center|right|fill/.test(c.s.seite || "")) { // langer Text läuft wie in Excel über leere Zellen rechts davon
          const will = c.t.length * (c.s.schrift?.pt || 11) * 0.5;
          let hat = breiten[k];
          while (k + spanne < sicht.length && hat < will && !zellen[sicht[k + spanne]]) { hat += breiten[k + spanne]; spanne += 1; }
        }
        const f = c.s.schrift || {};
        const seite = { right: "right", center: "center", centerContinuous: "center", left: "left" }[c.s.seite] || (c.rechts ? "right" : "");
        const css = [seite && `text-align:${seite}`, f.b && "font-weight:bold", f.i && "font-style:italic", f.pt && Math.abs(f.pt - 11) > 0.6 && `font-size:${f.pt * 0.91}pt`, f.farbe && f.farbe !== "#000000" && `color:${f.farbe}`, c.s.grund && `background-color:${c.s.grund}`].filter(Boolean).join(";");
        html += `<td${spanne > 1 ? ` colspan="${spanne}"` : ""}${css ? ` style="${css}"` : ""}>${esc(c.t).replace(/\n/g, "<br>")}</td>`;
        k += spanne - 1;
      }
      return `<tr>${html}</tr>`;
    });
    const fest = Number(wert(kind(x, "sheetViews", "sheetView", "pane"), "ySplit")) || (/^A1:/.test(wert(kind(x, "autoFilter"), "ref")) ? 1 : 0);
    if (fest > 0 && fest <= 4 && reihen.length > fest) reihen.splice(0, fest, `<thead>${reihen.slice(0, fest).join("")}</thead>`);
    if (reihen.length || blaetter.length === 1) fertig.push(blattHtml(wert(b, "name"), breiten, reihen, mehr, blaetter.length === 1));
  }
  return setzen(fertig.join("") || "<p>Die Tabelle ist leer.</p>", { pt: 10, format: BLATT_FORMAT, hinweis: VEREINFACHT });
}

// ---- OpenDocument (LibreOffice)

async function openDocument(z) {
  const x = await z.xml("content.xml");
  const stile = {};
  for (const s of [...alle(await z.xml("styles.xml"), "style"), ...alle(x, "style")]) stile[wert(s, "name")] = s;
  const listen = {};
  for (const s of [...alle(await z.xml("styles.xml"), "list-style"), ...alle(x, "list-style")]) listen[wert(s, "name")] = s;
  const css = (name, tiefe = 0) => {
    const s = stile[name];
    if (!s || tiefe > 10) return {};
    const aus = css(wert(s, "parent-style-name"), tiefe + 1);
    const t = kind(s, "text-properties");
    const p = kind(s, "paragraph-properties");
    for (const [attr, ziel] of [["font-weight", "font-weight"], ["font-style", "font-style"], ["font-size", "font-size"], ["color", "color"]]) { const w = wert(t, attr); if (w && !/%$/.test(w)) aus[ziel] = w; }
    if (wert(t, "text-underline-style") && wert(t, "text-underline-style") !== "none") aus["text-decoration"] = "underline";
    if (/end|right|center/.test(wert(p, "text-align"))) aus["text-align"] = wert(p, "text-align") === "center" ? "center" : "right";
    if (wert(p, "break-before") === "page") aus.seite = true;
    return aus;
  };
  const alsStil = (o) => Object.entries(o).filter(([k]) => k !== "seite").map(([k, v]) => `${k}:${v}`).join(";").replace(/"/g, "");
  const bilder = {};
  const punkt = (w) => { const m = /^([\d.]+)(cm|mm|in|pt)/.exec(w || ""); return m ? Number(m[1]) * { cm: 28.35, mm: 2.835, in: 72, pt: 1 }[m[2]] : 0; };
  const inhalt = async (el) => {
    let html = "";
    for (const k of el.childNodes) {
      if (k.nodeType === 3) { html += esc(k.data); continue; }
      const n = k.localName;
      if (n === "span" || n === "a") html += `<span style="${alsStil(css(wert(k, "style-name")))}">${await inhalt(k)}</span>`;
      else if (n === "tab") html += "\t";
      else if (n === "s") html += " ".repeat(Number(wert(k, "c")) || 1);
      else if (n === "line-break") html += "<br>";
      else if (n === "frame") {
        const pfad = wert(alle(k, "image")[0], "href");
        if (pfad) { await bildLaden(z, pfad, bilder); const m = bilder[pfad]; if (m) html += `<img data-bild="${esc(pfad)}" data-b="${punkt(wert(k, "width")) || m.width * 0.75}" data-h="${punkt(wert(k, "height")) || m.height * 0.75}">`; }
      } else if (!["annotation", "tracked-changes", "note", "soft-page-break"].includes(n) && k.children) html += await inhalt(k);
    }
    return html;
  };
  const bloecke = async (el, marke = "", tiefe = 0) => {
    let html = "";
    for (const k of el.children) {
      const n = k.localName;
      if (n === "h" || n === "p") {
        const c = css(wert(k, "style-name"));
        if (c.seite) html += "<hr data-seite>";
        if (n === "h" && !c["font-weight"]) c["font-weight"] = "bold";
        html += `<p data-immer style="${alsStil(c)};margin-bottom:3pt${tiefe ? `;margin-left:${tiefe * 18}pt` : ""}"${marke ? ` data-marke="${marke}" data-haengt="12"` : ""}>${await inhalt(k)}</p>`;
      } else if (n === "list") {
        const zahlen = !!kind(listen[wert(k, "style-name")], "list-level-style-number");
        for (const [i, li] of kinder(k, "list-item").entries()) html += await bloecke(li, zahlen ? `${i + 1}.` : "•", tiefe + 1);
      }
      else if (n === "table") {
        let t = "";
        for (const r of alle(k, "table-row")) { let c = ""; for (const q of r.children) c += `<td colspan="${Number(wert(q, "number-columns-spanned")) || 1}">${await bloecke(q)}</td>`; t += `<tr>${c}</tr>`; }
        html += `<table data-gitter>${t}</table>`;
      } else if (["section", "index-body", "table-of-content", "text-box"].includes(n)) html += await bloecke(k, "", tiefe);
    }
    return html;
  };
  const text = alle(x, "text").find((t) => t.parentNode.localName === "body");
  if (text) return setzen(await bloecke(text), { pt: 11, format: { ...A4, rand: { l: 56, r: 56, o: 56, u: 56 } }, bilder, hinweis: VEREINFACHT });
  const blaetter = kinder(alle(x, "spreadsheet")[0], "table");
  if (!blaetter.length) throw new Error("In dieser Datei ist kein Text und keine Tabelle.");
  const fertig = blaetter.map((b) => {
    const reihen = [];
    let breit = 0;
    for (const r of alle(b, "table-row")) {
      const zellen = [];
      for (const c of r.children) {
        const t = kinder(c, "p").map((p) => p.textContent).join("\n");
        const mal = t ? Math.min(Number(wert(c, "number-columns-repeated")) || 1, 200) : Math.min(Number(wert(c, "number-columns-repeated")) || 1, 50);
        for (let i = 0; i < mal; i++) zellen.push({ t, rechts: /float|currency|percentage|date/.test(wert(c, "value-type")) });
      }
      while (zellen.length && !zellen[zellen.length - 1].t) zellen.pop();
      breit = Math.max(breit, zellen.length);
      for (let i = Math.min(Number(wert(r, "number-rows-repeated")) || 1, zellen.length ? 200 : 2); i > 0 && reihen.length < MAX_ZEILEN; i--) reihen.push(zellen);
    }
    while (reihen.length && !reihen[reihen.length - 1].length) reihen.pop();
    const breiten = Array.from({ length: breit }, (_x, i) => klemme(Math.max(...reihen.slice(0, 300).map((r) => (r[i]?.t || "").length)) * 5.2 + 10, 30, 220));
    return blattHtml(wert(b, "name"), breiten, reihen.map((r) => `<tr>${breiten.map((_b, i) => `<td${r[i]?.rechts ? ` style="text-align:right"` : ""}>${esc(r[i]?.t || "")}</td>`).join("")}</tr>`), 0, blaetter.length === 1);
  });
  return setzen(fertig.join(""), { pt: 10, format: BLATT_FORMAT, hinweis: VEREINFACHT });
}

/* Datei (Bytes) → Seiten; wirft einen Fehler mit Text für die Karte, wenn es keine Word-, Excel- oder OpenDocument-Datei ist */
export async function ausOffice(daten) {
  if (istAltesOffice(daten)) throw new Error("Alte Word- und Excel-Dateien (.doc, .xls) lassen sich hier nicht anzeigen – liegen sie in Paperless, zeigt die Ansicht dessen PDF.");
  const z = istZip(daten) ? zip(daten) : null;
  if (z?.hat("word/document.xml")) return word(z);
  if (z?.hat("xl/workbook.xml")) return excel(z);
  if (z?.hat("content.xml") && z.hat("mimetype")) return openDocument(z);
  throw new Error("Diese Art Datei lässt sich hier nicht anzeigen.");
}
