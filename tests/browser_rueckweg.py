"""Sprung in den Assistenten und zurück (ab 1.126.0) im echten Browser – von Hand starten: python tests/browser_rueckweg.py
(braucht playwright; Programm über CHROME). Eine Musterkarte mit Reitern, Filter, Aufgeklapptem und Fenster springt zu
offenen, zurückgestellten und erledigten Einträgen; alle Angaben erfunden."""

import asyncio
import json
import os
from pathlib import Path

from playwright.async_api import async_playwright

FE = Path(__file__).resolve().parent.parent / "custom_components" / "pebs_assistent" / "frontend"


def eintrag(n: int, unter: str = "", offen: bool = True) -> dict:
    return {"id": f"h{n}", "datum": "2026-12-01", "titel": f"Hinweis {n}", "unter": unter, "hinweis": "Text " * 40,
            "aktionen": [{"key": "erledigt", "name": "Erledigt", "haupt": True}] if offen else [{"key": "offen", "name": "Wieder öffnen"}]}


OFFEN = {"ok": True, "name": "Muster", "gruppen": [{
    "key": "hinweise", "titel": "Muster: Hinweise", "leer": "Nichts offen.",
    "eintraege": [eintrag(n) for n in range(1, 9)],
    "verworfen": [eintrag(20, "Prüfen · später bis 15.01.2027", False), eintrag(21, "Prüfen · später bis 15.01.2027", False),
                  *[eintrag(n, "Prüfen · erledigt", False) for n in range(30, 50)]]}]}

HTML = """<!doctype html><meta charset=utf-8><style>body{margin:0;font:14px Arial;--primary-color:#09c}</style><script>
customElements.define("ha-icon",class extends HTMLElement{});customElements.define("ha-card",class extends HTMLElement{});
window.meldungen=[];const OFFEN=__OFFEN__;
class Muster extends HTMLElement{ // steht für jede peBs-Karte: springt über window.pebsAssistent, sonst weiß sie nichts
  constructor(){super();this.attachShadow({mode:"open"});this._tab="uebersicht";this._offen=new Set();this._suche="";
    this.shadowRoot.addEventListener("click",(e)=>this.tipp(e));}
  set hass(h){const erst=!this._hass;this._hass=h;if(erst){this._render();setTimeout(()=>{this._d=true;this._render()},400);}}
  eintraege(){const g=OFFEN.gruppen[0];const s=(e)=>/später/.test(e.unter);return [g.eintraege,g.verworfen.filter(s),g.verworfen.filter((e)=>!s(e))];}
  _render(){const [o,s,z]=this._d?this.eintraege():[[],[],[]];
    const zeile=(e)=>`<div data-hinweis="${e.id}" style="height:110px;border:1px solid #ccc">${e.titel}<button data-aktion="berater|${e.id}">Im Berater</button><button data-aktion="fenster|${e.id}">Fenster</button></div>`;
    const teil=(k,l)=>l.length?`<button data-aktion="auf|${k}" aria-expanded="${this._offen.has(k)}">${k} ${l.length}</button>${this._offen.has(k)?l.map(zeile).join(""):""}`:"";
    this.shadowRoot.innerHTML=`<div class="tabs">${["uebersicht","pruefungen"].map((t)=>`<button data-aktion="tab|${t}" class="${this._tab===t?"an":""}">${t}</button>`).join("")}</div>
      <input value="${this._suche}">${this._tab==="pruefungen"?`<div style="height:300px"></div>${o.map(zeile).join("")}${teil("spaeter",s)}${teil("erledigt",z)}`:"<div style='height:900px'>Übersicht</div>"}`;}
  async tipp(e){const a=e.target.closest("[data-aktion]")?.dataset.aktion.split("|");if(!a)return;
    if(a[0]==="tab"){this._tab=a[1];this._render();}
    if(a[0]==="auf"){this._offen[this._offen.has(a[1])?"delete":"add"](a[1]);this._render();}
    if(a[0]==="berater"){this._render(); /* zeichnet neu, der Knopf ist weg */await this.hin(a[1]);}
    if(a[0]==="fenster"){this._dlgHost=document.createElement("div");this._dlgHost.attachShadow({mode:"open"}).innerHTML="<button>Im Berater</button>";
      this._dlgHost.style="position:fixed;top:100px;left:300px;z-index:9";document.body.append(this._dlgHost);
      this._dlgHost.shadowRoot.querySelector("button").addEventListener("click",async()=>{await this.hin(a[1]);this._dlgHost.remove();});}}
  hin(id){return window.pebsAssistent.oeffnen(this._hass,{ansicht:"entscheiden",ziel:"muster",gruppe:"hinweise",eintrag:id,zurueckText:"Zurück zum Muster",herkunft:"Muster"});}
}
customElements.define("muster-karte",Muster);
const warte=(ms)=>new Promise((r)=>setTimeout(r,ms));
const ruf=async(m)=>{await warte(60);if(m.type==="pebs_assistent/ort")return{pfad:"/assistent/alles",darf:true};
  if(m.type==="pebs_assistent/daten")return __DATEN__;
  if(m.service==="assistent_offen"){if(m.domain==="langsam")await warte(1200);return{response:m.domain==="muster"?structuredClone(OFFEN):{ok:true,name:"Langsam",gruppen:[]}};}
  if(m.service==="assistent_entscheiden"){const g=OFFEN.gruppen[0],q=m.service_data;const von=q.aktion==="offen"?g.verworfen:g.eintraege;const[e]=von.splice(von.findIndex((x)=>x.id===q.id),1);
    if(q.aktion==="offen"){e.unter="";e.aktionen=[{key:"erledigt",name:"Erledigt"}];g.eintraege.push(e);}else{e.unter="Prüfen · erledigt";e.aktionen=[{key:"offen",name:"Wieder öffnen"}];g.verworfen.push(e);}
    return{response:{ok:true}};}
  return m.type==="call_service"?{response:{ok:true}}:null;};
const d=()=>({assistent_offen:{},assistent_entscheiden:{}});
const hass={callWS:ruf,services:{pebs_assistent:{},muster:d(),langsam:d()},states:{},user:{id:"u",is_admin:true},themes:{},locale:{language:"de"},language:"de",connection:{subscribeMessage:async()=>()=>{}}};
const SEITEN={"/seite/muster":"muster-karte","/assistent/alles":"pebs-assistent-karte"};
class HA extends HTMLElement{ort(){if(this.pfad===location.pathname)return;this.pfad=location.pathname;this.replaceChildren();window.scrollTo(0,0);
  setTimeout(()=>{const e=document.createElement(SEITEN[location.pathname]);e.setConfig?.({type:"custom:x"});this.replaceChildren(e);e.hass=hass;},60);}}
customElements.define("home-assistant",HA);
</script><script type="module">await import("/fe/pebs-assistent-karte.js");const h=document.createElement("home-assistant");h.style="display:block;padding-bottom:700px";h.hass=hass;
h.addEventListener("hass-notification",(e)=>meldungen.push(e.detail.message));document.body.append(h);addEventListener("location-changed",()=>h.ort());addEventListener("popstate",()=>h.ort());h.ort();window.fertig=true;</script>"""

DATEN = {"version": "x", "einstellungen": {}, "dokumente": [], "aufgaben": [], "ziele": [], "rezepte": [], "zaehler": {}}


async def main() -> None:
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=os.environ.get("CHROME") or None, args=["--no-sandbox"])
        html = HTML.replace("__OFFEN__", json.dumps(OFFEN)).replace("__DATEN__", json.dumps(DATEN))

        async def antwort(route):
            pfad = "/" + route.request.url.split("://", 1)[1].split("/", 1)[1].split("?")[0]
            if pfad.startswith("/fe/"):
                await route.fulfill(body=(FE / pfad[4:]).read_bytes(), content_type="text/javascript")
            elif pfad in ("/seite/muster", "/assistent/alles"):
                await route.fulfill(body=html, content_type="text/html")
            else:
                await route.fulfill(status=404, body="")

        async def neu(reiter: bool = True):
            pg = await (await b.new_context(viewport={"width": 1000, "height": 800})).new_page()
            pg.fehler = []
            pg.on("pageerror", lambda e: pg.fehler.append(str(e)))
            await pg.route("**/*", antwort)
            await pg.goto("http://ha.test/seite/muster")
            await pg.wait_for_function("() => window.fertig && document.querySelector('muster-karte')?._d")
            if reiter:
                await pg.click("muster-karte >> [data-aktion='tab|pruefungen']")
                await pg.evaluate("() => { const k = document.querySelector('muster-karte'); k._suche = 'abc'; k._render(); }")
            return pg

        ziel = ("() => { const z = document.querySelector('pebs-assistent-karte')?.shadowRoot.querySelector('.ent.ziel'); "
                "return z ? [z.dataset.anker, Math.round(z.getBoundingClientRect().top)] : null; }")
        muster = ("(id) => { const k = document.querySelector('muster-karte'); const e = k?.shadowRoot.querySelector(`[data-aktion=\"berater|${id}\"]`); "
                  "return { tab: k?._tab, suche: k?._suche, y: e ? Math.round(e.getBoundingClientRect().top) : null, adresse: location.pathname + location.search }; }")

        async def hin(pg, knopf: str) -> int:
            el = pg.locator(f"muster-karte >> [data-aktion='{knopf}']")
            await el.scroll_into_view_if_needed()
            y = round((await el.bounding_box())["y"])
            await el.click()
            return y

        async def im_berater(pg, anker: str) -> None:
            await pg.wait_for_function(f"() => {{ const z = ({ziel})(); return z && z[0].startsWith('{anker}') && z[1] > 60 && z[1] < 400; }}", timeout=8000)
            await pg.wait_for_timeout(1600)  # die langsame Integration ist jetzt auch da – der Eintrag steht noch
            z = await pg.evaluate(ziel)
            assert 60 < z[1] < 400, z

        async def zurueck(pg, geste: bool = False) -> None:
            if geste:
                await pg.go_back()
            else:
                await pg.click("pebs-assistent-karte >> .kontext [data-aktion=zurueck]")
            await pg.wait_for_function("() => document.querySelector('muster-karte')?._d")
            await pg.wait_for_timeout(1500)

        async def tun(pg, aktion: str) -> None:
            await pg.click(f"pebs-assistent-karte >> .ent.ziel [data-ent={aktion}]")
            await pg.wait_for_timeout(700)

        # offen, zurückgestellt, erledigt – hin genau zum Eintrag, zurück an dieselbe Stelle (Knopf und Zurück-Geste)
        for nr, auf, anker, geste in ((6, "", "ent:", False), (20, "spaeter", "weg:", False), (45, "erledigt", "weg:", True)):
            pg = await neu()
            if auf:
                await pg.click(f"muster-karte >> [data-aktion='auf|{auf}']")
            y = await hin(pg, f"berater|h{nr}")
            await im_berater(pg, f"{anker}muster|hinweise|h{nr}")
            await zurueck(pg, geste)
            m = await pg.evaluate(muster, f"h{nr}")
            print(f"h{nr}", y, m)
            assert m["tab"] == "pruefungen" and m["suche"] == "abc" and abs(m["y"] - y) < 12 and m["adresse"] == "/seite/muster" and not pg.fehler, pg.fehler

        # im Berater erledigt: zurück beim nächsten, auch nach Neuladen der Seite dort
        pg = await neu()
        y = await hin(pg, "berater|h3")
        await im_berater(pg, "ent:muster|hinweise|h3")
        await pg.reload()
        await im_berater(pg, "ent:muster|hinweise|h3")
        await tun(pg, "erledigt")
        assert "zum nächsten Eintrag" in await pg.evaluate("() => document.querySelector('pebs-assistent-karte').shadowRoot.querySelector('.kontext').textContent")
        await zurueck(pg)
        m = await pg.evaluate(muster, "h4")
        print("h3 erledigt → h4", y, m, await pg.evaluate("() => meldungen"))
        assert m["tab"] == "pruefungen" and abs(m["y"] - y) < 30 and await pg.evaluate("() => meldungen.length") == 1 and not pg.fehler

        # zurückgestellt → wieder geöffnet: derselbe Eintrag, jetzt unter den offenen
        pg = await neu()
        await pg.click("muster-karte >> [data-aktion='auf|spaeter']")
        await hin(pg, "berater|h21")
        await im_berater(pg, "weg:muster|hinweise|h21")
        await tun(pg, "offen")
        await zurueck(pg)
        m = await pg.evaluate(muster, "h21")
        print("h21 wieder offen", m)
        assert 60 < m["y"] < 800

        # aus einem Fenster, das die Karte außerhalb von sich öffnet
        pg = await neu()
        y = await hin(pg, "fenster|h5")
        r = await pg.evaluate("() => { const r = document.querySelector('muster-karte')._dlgHost.getBoundingClientRect(); return [r.x + 10, r.y + 8]; }")
        await pg.mouse.click(*r)
        await im_berater(pg, "ent:muster|hinweise|h5")
        await zurueck(pg)
        m = await pg.evaluate(muster, "h5")
        print("Fenster", y, m)
        assert m["tab"] == "pruefungen" and abs(m["y"] - y) < 30 and not pg.fehler
        await b.close()


asyncio.run(main())
