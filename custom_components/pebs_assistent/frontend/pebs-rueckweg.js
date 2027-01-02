/* peBs Rückweg (ab 1.126.0) – aus dem Persönlichen Assistenten genau dorthin zurück, wo der Sprung begann.
 *
 * Wunsch des Nutzers vom 2.1.2027: Ein Sprung in den Berater endet genau am Eintrag – und „Zurück zu …“ führt wieder in
 * denselben Reiter und zu demselben Eintrag, nicht auf die erste Seite der Karte. Ist er im Berater erledigt, geht es
 * beim nächsten weiter. Gilt für jede peBs-Karte, die window.pebsAssistent.oeffnen aufruft; die Karten müssen dafür
 * nichts tun.
 *
 * merken():  beim Sprung. Aus dem letzten Tipp folgt, welcher Knopf in welcher Karte es war. Gemerkt werden die Karte,
 *            ihre Ansicht (Reiter, Filter, Aufgeklapptes – Felder, auf die FELDER passt), der Knopf mit seinen
 *            data-Merkmalen, die gleichartigen Knöpfe davor und dahinter und seine Höhe im Fenster. Die Kennung steht
 *            als ?pebs_rueck=… im Link zurück und in der Adresse der Ausgangsseite (für die Zurück-Geste).
 * stand():   der Assistent meldet nach jedem Laden, was offen, zurückgestellt und abgeschlossen ist. Daraus folgt beim
 *            Zurückkehren, welche Einträge inzwischen erledigt sind.
 * Rückkehr:  Adresse mit ?pebs_rueck=… → Karte suchen, Ansicht herstellen, Eintrag (oder den nächsten) auf die alte
 *            Höhe rollen und kurz umranden. Wer selbst wischt oder tippt, hat Vorrang.
 *
 * Eine Karte, deren Ansicht in Feldern mit anderen Namen steckt, nennt sie in pebsZustand() (Liste von Feldnamen).
 * Alles nur im Browser (localStorage), höchstens MAX Sprünge und TAGE Tage. */

const SPEICHER = "pebs-rueckweg";
const PARAM = "pebs_rueck";
const MAX = 20;
const TAGE = 60;
const WARTEN = 25000; // so lange darf die Karte nach der Rückkehr laden
const HALTEN = 2500; // so lange bleibt der Eintrag an seiner Stelle, während darüber noch etwas lädt
const ZEICHNEN = ["_neuZeichnen", "_darstellen", "_render"];

/* Felder der Karten, die die Ansicht ausmachen (Reiter, Person, Filter, Suche, Aufgeklapptes) – keine Daten. */
const FELDER = new RegExp(`^_(?:${[
  "tab", "reiter", "ansicht", "person", "zeitraum", "jahr", "zjahr", "monat", "monate24", "ag", "art", "sort", "seite", "anzahl",
  "f", "kf", "filter", "[kmae]filter", "nur\\w*", "suche", "bSuche", "bSort", "aboFilter", "aboSuche", "kaufZahl", "listenSuche", "listen",
  "bon(?:Filter|Kat|Laden|Zeit)", "produkt(?:Sort|Kat|Offen)", "mehr", "vMehr", "vertragGruppe", "planTage", "verlaufArt", "protArt",
  "auf", "offen", "zu", "zuWahl", "bereich", "hBereich", "hDetails", "hkOffen", "nAuf", "zAuf", "dokAuf", "gvAuf", "gruppeAuf", "tarifAuf",
  "aufOffen", "gesternAuf", "demnaechstAuf", "bloecke", "zzOffen", "gezeigt",
  "rechnungsGruppe", "mail(?:Filter|Suche|Anzahl|Auf)", "aufAufgabe", "erledigtAuf", "spaeterAuf", "rfAuf", "ploAuf", "rezepteFertigAuf",
  "entDetails", "verworfenAuf", "belegAuf",
].join("|")})$`);
const HAUPT = ["_tab", "_reiter", "_ansicht", "_person", "_jahr"]; // stellt die Karte beim Laden um, wird nachgestellt

// ------------------------------------------------------------------ Speicher

const lesen = () => {
  try {
    const d = JSON.parse(localStorage.getItem(SPEICHER) || "{}");
    return d && typeof d === "object" && !Array.isArray(d) ? d : {};
  } catch (_e) { return {}; }
};
const schreiben = (alle) => {
  const grenze = Date.now() - TAGE * 86400000;
  const neu = Object.values(alle).filter((r) => r?.id && r.zeit > grenze).sort((a, b) => b.zeit - a.zeit).slice(0, MAX);
  for (let n = neu.length; n > 0; n = Math.floor(n / 2)) { // voller Speicher: lieber weniger als gar nichts
    try { localStorage.setItem(SPEICHER, JSON.stringify(Object.fromEntries(neu.slice(0, n).map((r) => [r.id, r])))); return; } catch (_e) { /* weniger */ }
  }
};

// ------------------------------------------------------------------ Ansicht einer Karte

const einfach = (x) => x === null || ["string", "number", "boolean"].includes(typeof x);
const packen = (x, tiefe = 0) => {
  if (einfach(x)) return typeof x === "string" && x.length > 500 ? undefined : x;
  if (x instanceof Set) { const l = [...x]; return l.length <= 300 && l.every(einfach) ? { $s: l } : undefined; }
  if (x instanceof Map) { const l = [...x]; return l.length <= 300 && l.every(([k, v]) => einfach(k) && einfach(v)) ? { $m: l } : undefined; }
  if (Array.isArray(x)) return x.length <= 100 && x.every(einfach) ? [...x] : undefined;
  if (Object.getPrototypeOf(x) === Object.prototype && tiefe < 2) {
    const aus = {};
    for (const [k, v] of Object.entries(x)) { const p = packen(v, tiefe + 1); if (p === undefined) return undefined; aus[k] = p; }
    return aus;
  }
  return undefined;
};
const auspacken = (p) => {
  if (!p || typeof p !== "object") return p;
  if (Array.isArray(p)) return [...p];
  if (p.$s) return new Set(p.$s);
  if (p.$m) return new Map(p.$m);
  return Object.fromEntries(Object.entries(p).map(([k, v]) => [k, auspacken(v)]));
};

const felderVon = (karte) => {
  let eigene = [];
  try { eigene = karte.pebsZustand?.() || []; } catch (_e) { /* ohne */ }
  return [...new Set([...Object.keys(karte).filter((k) => FELDER.test(k)), ...eigene])];
};
const ansichtLesen = (karte) => {
  const aus = {};
  for (const k of felderVon(karte)) { const p = packen(karte[k]); if (p !== undefined) aus[k] = p; }
  return aus;
};
const ansichtSetzen = (karte, felder) => {
  for (const [k, p] of Object.entries(felder || {})) {
    const neu = auspacken(p);
    const alt = karte[k];
    try {
      if (neu instanceof Set && alt instanceof Set) { alt.clear(); neu.forEach((x) => alt.add(x)); }
      else if (neu instanceof Map && alt instanceof Map) { alt.clear(); neu.forEach((v, s) => alt.set(s, v)); }
      else if (neu && alt && typeof neu === "object" && !Array.isArray(neu) && Object.getPrototypeOf(alt) === Object.prototype) karte[k] = { ...alt, ...neu };
      else karte[k] = neu;
    } catch (_e) { /* Feld nur lesbar */ }
  }
  if (!(karte._hass || karte.hass)) return;
  const name = ZEICHNEN.find((n) => typeof karte[n] === "function");
  try { if (name) karte[name](); } catch (_e) { /* zeichnet gleich selbst */ }
};
const stimmt = (karte, felder) => HAUPT.every((k) => !(k in (felder || {})) || !einfach(felder[k]) || karte[k] === felder[k]);

// ------------------------------------------------------------------ Knöpfe und Einträge

const istKarte = (n) => n instanceof Element && n.localName.includes("-") && !!n.shadowRoot && !/^(?:hui|ha|home|partial|mwc|md|state|paper|app)-/.test(n.localName);
const KNOPF = "button, a[href], [data-aktion], [data-a], [role=button], summary";
const EINTRAG = ["data-hinweis", "data-anker", "data-eintrag", "data-befund", "data-zeile", "data-key", "data-id", "data-k", "data-vertrag", "data-dok", "data-punkt"];
const merkmale = (el) => [...el.attributes].filter((a) => a.name.startsWith("data-") && !/^data-(?:pebs|vorher|spaeter|anker$)/.test(a.name));
const fingerabdruck = (el) => { const m = merkmale(el); return m.length ? `${el.localName} ${m.map((a) => `${a.name}=${a.value}`).sort().join(" ")}` : ""; };
const aktionVon = (el) => String(el.dataset.aktion || el.dataset.a || "").split("|")[0];
const sichtbar = (el) => el.getClientRects().length > 0;

/* Gleichartige Knöpfe einer Karte („Im Berater entscheiden“, „… ansehen“) in der Reihenfolge, in der sie dastehen. */
const gleichartige = (wurzel, aktion, name) => [...wurzel.querySelectorAll(`[${name}]`)].filter((e) => aktionVon(e) === aktion && sichtbar(e));
const aktionsMerkmal = (el) => (el.dataset.aktion ? "data-aktion" : el.dataset.a ? "data-a" : "");

/* Der Eintrag um einen Knopf: der nächste Kasten mit eigener Kennung, sonst der größte, in dem nur dieser Knopf seiner
   Art steht. */
const eintragUm = (knopf, aktion, name) => {
  const wurzel = knopf.getRootNode();
  let bester = knopf;
  for (let n = knopf.parentElement; n && n !== wurzel && n.localName !== "ha-card"; n = n.parentElement) {
    const hoehe = n.getBoundingClientRect().height;
    if (EINTRAG.some((a) => n.hasAttribute(a)) && hoehe < innerHeight * 1.5) return n;
    if (hoehe > innerHeight * 0.9) break;
    if (name && gleichartige(n, aktion, name).length > 1) break;
    bester = n;
  }
  return bester;
};

/* Alle Elemente mit diesem Namen auf der Seite, durch alle Schattenbäume, in der Reihenfolge der Seite. */
const alle = (name) => {
  const aus = [];
  const lauf = (w) => { for (const el of w.querySelectorAll("*")) { if (el.localName === name) aus.push(el); if (el.shadowRoot) lauf(el.shadowRoot); } };
  lauf(document);
  return aus;
};

// ------------------------------------------------------------------ Merken

/* Was angetippt wurde: Merkmale und Höhe des Knopfs, sein Eintrag und die gleichartigen Knöpfe davor und dahinter. Gleich
   beim Tipp festgehalten – bis zum Sprung zeichnen viele Karten neu, und den Knopf gäbe es nicht mehr. */
const beschreiben = (knopf, wurzel) => {
  const name = aktionsMerkmal(knopf);
  const aktion = aktionVon(knopf);
  const gleich = name ? gleichartige(wurzel, aktion, name) : [];
  const drucke = gleich.map(fingerabdruck);
  const i = gleich.indexOf(knopf);
  const kasten = eintragUm(knopf, aktion, name);
  return {
    druck: fingerabdruck(knopf), aktion, merkmal: name,
    y: Math.round(kasten.getBoundingClientRect().top), yKnopf: Math.round(knopf.getBoundingClientRect().top),
    mal: i < 0 ? 0 : drucke.slice(0, i).filter((d) => d === drucke[i]).length,
    danach: i < 0 ? [] : drucke.slice(i + 1, i + 150), davor: i < 0 ? [] : drucke.slice(Math.max(0, i - 150), i).reverse(),
    kasten: kasten === knopf ? "" : fingerabdruckKasten(kasten),
  };
};
const fingerabdruckKasten = (el) => { const a = EINTRAG.map((n) => [n, el.getAttribute(n)]).find(([, w]) => w); return a ? `${a[0]}=${a[1]}` : ""; };

let klicks = [];
const klickMerken = (e) => {
  const k = { zeit: Date.now(), weg: e.composedPath(), karten: [], bild: null };
  try {
    k.karten = k.weg.filter(istKarte).reverse(); // außen → innen
    const innen = k.karten[k.karten.length - 1];
    const knopf = innen && k.weg.find((n) => n instanceof Element && n.getRootNode() === innen.shadowRoot && n.matches(KNOPF));
    if (knopf) k.bild = beschreiben(knopf, innen.shadowRoot);
  } catch (_e) { /* ohne Eintrag – Karte und Reiter genügen */ }
  klicks = [k, ...klicks].slice(0, 6);
};

/* Der Tipp, der den Sprung ausgelöst hat. Ein Fenster, das eine Karte außerhalb von sich öffnet (_dlgHost), gehört zu
   ihr – dann zählt der Tipp davor, der es geöffnet hat. */
const sprungTipp = () => {
  const k = klicks[0];
  if (!k || Date.now() - k.zeit > 20000) return null;
  if (k.karten.length) return k;
  const fenster = new Set(k.weg);
  return klicks.slice(1).find((v) => v.karten.some((n) => fenster.has(n._dlgHost) || fenster.has(n._dlg))) || null;
};

const adresseMit = (pfad, id) => {
  const [weg, rest = ""] = String(pfad).split("?");
  const uebrig = rest.split("&").filter((t) => t && !t.startsWith(`${PARAM}=`)); // die Kennung zuerst: gespeicherte Links enden nach 300 Zeichen
  return `${weg}?${[`${PARAM}=${id}`, ...uebrig].join("&")}`;
};
const adresseOhne = (pfad) => {
  const [weg, rest = ""] = String(pfad).split("?");
  const uebrig = rest.split("&").filter((t) => t && !t.startsWith(`${PARAM}=`));
  return uebrig.length ? `${weg}?${uebrig.join("&")}` : weg;
};

/* Beim Sprung in den Assistenten: gibt den Link zurück mit Kennung (ohne bekannten Tipp unverändert). */
export const merken = (auftrag, zurueck) => {
  let tipp = null;
  try { tipp = sprungTipp(); } catch (_e) { tipp = null; }
  if (!tipp) return zurueck;
  const id = Date.now().toString(36) + Math.random().toString(36).slice(2, 5);
  const gespeichert = lesen();
  gespeichert[id] = {
    id, zeit: Date.now(), y: 120,
    karten: tipp.karten.map((k) => ({ name: k.localName, nr: Math.max(0, alle(k.localName).indexOf(k)), felder: ansichtLesen(k) })),
    ziel: String(auftrag.ziel || ""), gruppe: String(auftrag.gruppe || ""), eintrag: String(auftrag.eintrag || ""),
    ...(tipp.bild || {}),
  };
  schreiben(gespeichert);
  klicks = [];
  try { history.replaceState(history.state, "", adresseMit(location.pathname + location.search, id)); } catch (_e) { /* ohne Zurück-Geste */ }
  return adresseMit(zurueck, id);
};

export const kennung = (pfad) => new URLSearchParams(String(pfad || "").split("?")[1] || "").get(PARAM) || "";

// ------------------------------------------------------------------ Was im Assistenten erledigt wurde

/* gruppen = Antwort von assistent_offen der Integration: 0 offen, 1 zurückgestellt, 2 abgeschlossen; fehlt = weg. */
export const istSpaeter = (e) => e?.spaeter === true || /(?:^|· )später\b/.test(String(e?.unter || ""));
export const stand = (id, domain, gruppen) => {
  const gespeichert = lesen();
  const r = gespeichert[id];
  if (!r || r.ziel !== domain) return;
  const jetzt = {};
  for (const g of gruppen || []) {
    for (const e of g.verworfen || []) jetzt[`${g.key}|${e.id}`] = istSpaeter(e) ? 1 : 2;
    for (const e of g.eintraege || []) jetzt[`${g.key}|${e.id}`] = 0;
  }
  if (!r.anfang) r.anfang = jetzt;
  r.erledigt = Object.keys(r.anfang).filter((k) => (jetzt[k] ?? 3) > r.anfang[k]);
  schreiben(gespeichert);
};

/* Ist der Eintrag hinter diesem Knopf erledigt? Die Stelle der Kennung im Fingerabdruck verrät der angetippte Knopf. */
const erledigtPruefer = (r) => {
  const erledigt = r.erledigt || [];
  if (!erledigt.length || !r.eintrag || !r.druck?.includes(r.eintrag)) return () => false;
  const kennungen = erledigt.map((k) => [k.slice(0, k.indexOf("|")), k.slice(k.indexOf("|") + 1)]);
  const werte = (druck) => druck.split(/ (?=data-)/).slice(1).map((t) => t.slice(t.indexOf("=") + 1));
  return (druck) => {
    const w = werte(druck);
    const gruppe = w.find((x) => kennungen.some(([g]) => g === x));
    return kennungen.some(([g, e]) => (!gruppe || gruppe === g) && w.some((x) => x === e || x.endsWith(`|${e}`)));
  };
};

// ------------------------------------------------------------------ Rückkehr

let lauf = 0;
let laufSeite = "";

const rollen = (el, dy) => {
  let s = null;
  for (let n = el; n && !s;) {
    n = n.assignedSlot || n.parentElement || n.parentNode?.host || null;
    if (!n || n === document.body || n === document.documentElement) break;
    if (["auto", "scroll", "overlay"].includes(getComputedStyle(n).overflowY) && n.scrollHeight > n.clientHeight + 1 && n.clientHeight > innerHeight * 0.4) s = n;
  }
  s = s || document.scrollingElement || document.documentElement;
  const vor = s.scrollTop;
  try { s.scrollBy({ top: dy, behavior: "instant" }); } catch (_e) { s.scrollTop += dy; }
  return Math.abs(s.scrollTop - vor) > 1;
};

/* Hört zu, ob der Nutzer selbst wischt, tippt oder eine Taste drückt – dann rollt nichts mehr von allein. */
const handHorcher = () => {
  const beginn = Date.now();
  const h = { eigenes: false };
  const hand = (e) => { if (e.isTrusted && Date.now() - beginn > 300) h.eigenes = true; };
  const arten = ["pointerdown", "wheel", "touchstart", "keydown"];
  for (const a of arten) window.addEventListener(a, hand, { capture: true, passive: true });
  h.ende = () => { for (const a of arten) window.removeEventListener(a, hand, true); };
  return h;
};

/* Ein Element an seine Stelle bringen und dort halten, solange darüber noch etwas lädt: finden() liefert es nach jedem
   Zeichnen neu, soll(el) die gewünschte Höhe im Fenster, fertig() true, sobald alles geladen ist. */
let haltenNr = 0;
export const halten = (finden, soll, fertig = () => true) => {
  const nr = ++haltenNr;
  const h = handHorcher();
  const beginn = Date.now();
  let ruhig = Date.now(); // seit wann es steht
  const schritt = () => {
    const um = Date.now();
    if (nr !== haltenNr || h.eigenes || um - beginn > WARTEN || (um - ruhig > HALTEN && fertig())) { h.ende(); return; }
    const el = finden();
    if (el?.isConnected) {
      const dy = el.getBoundingClientRect().top - soll(el);
      if (Math.abs(dy) > 4 && rollen(el, dy)) ruhig = um;
    } else ruhig = um;
    setTimeout(schritt, 90);
  };
  schritt();
};

const umranden = (el) => {
  const farbe = getComputedStyle(document.documentElement).getPropertyValue("--primary-color").trim() || "#03a9f4";
  try {
    el.animate([{ outline: `3px solid ${farbe}`, outlineOffset: "2px" }, { outline: `3px solid ${farbe}`, outlineOffset: "2px", offset: 0.75 },
      { outline: "3px solid transparent", outlineOffset: "2px" }], { duration: 4500 });
  } catch (_e) { /* ohne Rahmen */ }
};

const melden = (text) => document.querySelector("home-assistant")?.dispatchEvent(new CustomEvent("hass-notification", { detail: { message: text, duration: 5000 }, bubbles: true, composed: true }));

/* Den gemerkten Eintrag suchen: derselbe Knopf, sonst (erledigt oder weg) der nächste, dann der davor, dann der Kasten. */
const suchen = (r, wurzel, ohneWarten, nachbarReicht) => {
  if (!r.druck) return null;
  const weg = erledigtPruefer(r);
  const treffer = new Map();
  for (const el of wurzel.querySelectorAll(r.merkmal ? `[${r.merkmal}]` : KNOPF)) {
    if (!sichtbar(el)) continue;
    const d = fingerabdruck(el);
    if (d) treffer.set(d, [...(treffer.get(d) || []), el]);
  }
  if (!weg(r.druck)) {
    const selbst = treffer.get(r.druck);
    if (selbst) return { knopf: selbst[Math.min(r.mal || 0, selbst.length - 1)], art: "selbst" };
  }
  const da = (d) => d !== r.druck && treffer.has(d) && !weg(d);
  const nachbar = r.eintrag ? (r.danach || []).find(da) || (r.davor || []).find(da) : "";
  if (nachbar && (weg(r.druck) || ohneWarten || nachbarReicht())) return { knopf: treffer.get(nachbar)[0], art: "naechster" };
  if (!ohneWarten) return null;
  const [name, wert] = r.kasten ? [r.kasten.slice(0, r.kasten.indexOf("=")), r.kasten.slice(r.kasten.indexOf("=") + 1)] : ["", ""];
  const kasten = name && [...wurzel.querySelectorAll(`[${name}]`)].find((el) => el.getAttribute(name) === wert && sichtbar(el));
  if (kasten) return { kasten, art: "kasten" };
  const naechster = [...(r.danach || []), ...(r.davor || [])].find(da);
  return naechster ? { knopf: treffer.get(naechster)[0], art: "nachbar" } : null;
};

const zurueckkehren = (r) => {
  const nr = ++lauf;
  laufSeite = location.pathname;
  const beginn = Date.now();
  const gesetzt = new Map(); // Karte → wie oft ihre Ansicht gesetzt wurde
  const hand = handHorcher();
  let gefunden = 0;
  let seitDaten = 0;
  let seitNachbar = 0; // die Liste ist da, nur dieser Eintrag nicht: kurz warten, dann zum nächsten
  let gerahmt = null;

  const schritt = () => {
    if (nr !== lauf) { hand.ende(); return; }
    const um = Date.now();
    if (um - beginn > WARTEN || (gefunden && (hand.eigenes || um - gefunden > HALTEN))) { hand.ende(); return; }
    let innen = null;
    for (const k of r.karten) {
      const auf = alle(k.name);
      innen = auf[k.nr] || auf[0] || null;
      if (!innen?.shadowRoot) { innen = null; break; }
      const g = gesetzt.get(innen) || { mal: 0, zeit: 0 };
      if (!g.mal || (!gefunden && !hand.eigenes && !stimmt(innen, k.felder) && g.mal < 5 && um - g.zeit > 250)) {
        gesetzt.set(innen, { mal: g.mal + 1, zeit: um });
        ansichtSetzen(innen, k.felder);
      }
    }
    if (innen) {
      const laenge = innen.shadowRoot.querySelectorAll("button, [data-aktion], [data-a]").length;
      if (!seitDaten && laenge > 3) seitDaten = um; // die Karte hat Inhalt
      const fund = suchen(r, innen.shadowRoot, !!gefunden || (seitDaten && um - seitDaten > 3000), () => { seitNachbar ||= um; return um - seitNachbar > 800; });
      const el = fund && (fund.kasten || eintragUm(fund.knopf, r.aktion, r.merkmal));
      if (el) {
        if (!gefunden) {
          gefunden = um;
          if (fund.art === "naechster") melden("Erledigt – hier geht es mit dem nächsten Eintrag weiter.");
        }
        if (!hand.eigenes) {
          // derselbe Knopf: genau die Ansicht wie vor dem Sprung; sonst der Anfang des Eintrags auf der alten Höhe
          const bezug = fund.art === "selbst" ? fund.knopf : el;
          const rect = bezug.getBoundingClientRect();
          const soll = fund.art === "selbst" ? Math.max(100, Math.min(r.yKnopf ?? r.y, innerHeight - rect.height - 24))
            : Math.max(90, Math.min(r.y, innerHeight - rect.height - 16));
          if (Math.abs(rect.top - soll) > 4 && rollen(el, rect.top - soll)) gefunden = Math.min(um, gefunden + 400);
        }
        if (gerahmt !== el) { gerahmt = el; umranden(el); }
      }
    }
    setTimeout(schritt, gefunden ? 90 : 130);
  };
  schritt();
};

/* Adresse prüfen: Steht ?pebs_rueck=… darin, geht es dorthin zurück; danach verschwindet die Kennung aus der Adresse. */
const ortPruefen = () => {
  const id = kennung(location.pathname + location.search);
  if (!id) { if (location.pathname !== laufSeite) lauf += 1; return; } // andere Seite: eine laufende Rückkehr endet
  const r = lesen()[id];
  try { history.replaceState(history.state, "", adresseOhne(location.pathname + location.search)); } catch (_e) { /* bleibt stehen */ }
  if (r) zurueckkehren(r);
};

if (!window.__pebsRueckweg) {
  window.__pebsRueckweg = true;
  window.addEventListener("click", klickMerken, true);
  const bald = () => setTimeout(ortPruefen, 0);
  window.addEventListener("location-changed", bald);
  window.addEventListener("popstate", bald);
  ortPruefen();
}
