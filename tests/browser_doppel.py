"""Doppel nebeneinander, Finger-Zoom und Drucken (ab 1.120.0) im echten Browser – von Hand starten wie browser_beleg.py
(dazu python -m http.server 8765 im Hauptordner); alle Angaben erfunden."""

import asyncio
import io
import os
import re

from playwright.async_api import async_playwright
from reportlab.pdfgen import canvas


def pdf(text: str) -> bytes:
    b = io.BytesIO()
    c = canvas.Canvas(b, pagesize=(595, 842))
    for n in (1, 2):
        c.setFillColorRGB(0.8, 0, 0)
        c.setFont("Helvetica", 30)
        c.drawString(60, 760, f"{text} Seite {n}")
        c.rect(60, 100, 470, 600)
        c.showPage()
    c.save()
    return b.getvalue()


JS = """() => {
  const k = window.karte, h = k._hass;
  const v = (a, b) => ({art: 'doppel', behalten: a, loeschen: [b], grund: 'gleiches Schreiben, besser lesbar'});
  const auf = {id: 'q1', text: 'Mögliche Doppel prüfen – 2 Gruppen', status: 'beantwortet', gelesen: '2027-01-02T10:00:00+01:00',
    beantwortet: '2027-01-02T10:00:00+01:00', paperless_stand: 'fertig', paperless: {was: 'doppel', dokumente: [11, 12, 13, 14], gruppen: []},
    paperless_plan: {vorschlaege: [v(11, 12), v(13, 14)], so_lassen: []}};
  const doks = [11, 12, 13, 14, 15, 16].map((id) => ({id, titel: 'Musterschreiben ' + id, datum: '2026-12-09'}));
  const alt = h.callWS.bind(h);
  window.rufe = []; window.drucke = [];
  const neu = {...h, services: {...h.services, pebs_assistent: {...h.services.pebs_assistent, ordnung_daten: {}, paperless_auftrag: {}, paperless_aufraeumen: {}}},
    async callWS(m) {
      if (m.type === 'pebs_assistent/daten') { const d = await alt(m); d.zaehler.paperless_offen = 1; return d; }
      if (m.type === 'pebs_assistent/fragen') return {sofort: true, fragen: [{id: 'f', schluessel: 'pl-ordnung_doppelt', titel: 'x', auftraege: [auf]}]};
      if (m.service === 'ordnung_daten') return {response: {stand: '2027-01-02T10:00:00+01:00', hinweise: [], ordnung: {url: 'https://example.org', vorschlaege: [], befunde: [
        {id: 'ordnung_doppelt', titel: 'Mögliche Doppel', text: 'Gleicher Titel.', schwere: 'niedrig', anzahl: 6, dokumente: doks, aktion: {was: 'doppel'}, doppel_gruppen: [[11, 12], [13, 14], [15, 16]]}]}}};
      if (['paperless_auftrag', 'paperless_aufraeumen'].includes(m.service)) { window.rufe.push(m.service_data);
        if (m.service_data.aktion === 'uebernehmen') auf.paperless_plan.vorschlaege[Number(m.service_data.vorschlag)].erledigt = 'x';
        return {response: {ok: true, text: '1 Kopie in den Papierkorb gelegt.', auftrag: 'q9'}}; }
      return alt(m);
    },
    async fetchWithAuth(u, o) { const j = (x) => ({status: 200, json: async () => x});
      if (!o?.body) return j({ok: true, drucker: [{id: 'd1', name: 'Musterdrucker'}]});
      const s = o.body.get('seite'); const b = await createImageBitmap(s); window.drucke.push([o.body.get('farbe'), o.body.get('titel'), b.width, b.height, s.type, s.size]);
      const c = document.createElement('canvas'); c.width = b.width; c.height = b.height; const x = c.getContext('2d'); x.drawImage(b, 0, 0);
      const p = x.getImageData(0, 0, b.width, b.height).data; let dunkel = 0, bunt = 0; for (let i = 0; i < p.length; i += 4) { if (p[i] < 128) dunkel++; if (Math.abs(p[i] - p[i + 1]) > 12) bunt++; }
      window.drucke.push([dunkel > 1000, bunt]); return j({ok: true}); }};
  k.hass = neu; k._tab = 'zu_tun'; return k._laden().then(() => k._render()); }"""
PLO = "window.karte._plo.shadowRoot"


async def main() -> None:
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=os.environ.get("CHROME") or None, args=["--no-sandbox"])
        for name, breite in (("breit", 1200), ("schmal", 400)):
            ctx = await b.new_context(viewport={"width": breite, "height": 1000}, has_touch=True, device_scale_factor=2)
            pg = await ctx.new_page()
            fehler: list[str] = []
            pg.on("pageerror", lambda e: fehler.append(str(e)))

            async def datei(r):
                await r.fulfill(body=pdf("Muster " + r.request.url.rsplit("/", 1)[1]), content_type="application/pdf")
            await pg.route(re.compile("/api/pebs_assistent/(paperless|datei)/"), datei)
            await pg.goto("http://127.0.0.1:8765/tests/browser_fragen.html")
            await pg.wait_for_timeout(1500)
            await pg.add_script_tag(url="/custom_components/pebs_assistent/frontend/pebs-paperless-ordnung-karte.js", type="module")
            await pg.wait_for_timeout(500)
            await pg.evaluate(JS)
            await pg.wait_for_timeout(1500)
            assert await pg.evaluate(f"{PLO}.querySelectorAll('.pl-paar').length") == 3
            await pg.evaluate(f"{PLO}.querySelector('.pl-paar-kopf ha-icon').click()")
            await pg.wait_for_timeout(2500)
            lage = await pg.evaluate(f"""[...{PLO}.querySelectorAll('.dub-seite')].map(x => {{ const r = x.getBoundingClientRect(); return [Math.round(r.x), Math.round(r.y), x.querySelectorAll('canvas').length] }})""")
            print(name, lage)
            assert [x[2] for x in lage] == [2, 2] and (lage[0][1] == lage[1][1]) == (breite > 800)
            await pg.screenshot(path=f"tests/browser_doppel_{name}.png", full_page=True)
            # zwei Finger auseinander, dann zusammen – über das echte Touch-Ereignis
            await pg.evaluate(f"{PLO}.querySelector('.ent-dok-seiten').scrollIntoView({{block: 'center'}})")
            m = await pg.evaluate(f"(() => {{ const r = {PLO}.querySelector('.ent-dok-seiten').getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2] }})()")
            cdp = await ctx.new_cdp_session(pg)

            async def finger(von, bis):
                def punkte(d):
                    return [{"x": m[0] - d, "y": m[1], "id": 1}, {"x": m[0] + d, "y": m[1], "id": 2}]
                await cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": punkte(von)})
                for i in range(1, 9):
                    await cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": punkte(von + (bis - von) * i / 8)})
                await cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
                await pg.wait_for_timeout(1200)
                return await pg.evaluate(f"""(() => {{ const r = {PLO}.querySelector('.ent-dok-seiten'); const c = r.querySelector('canvas'); return {{zoom: r.parentNode.querySelector('.ent-dok-zoom').textContent, css: c.clientWidth / r.clientWidth, schaerfe: c.width / c.clientWidth, links: r.scrollLeft, seite: window.visualViewport.scale, n: r.querySelectorAll('canvas').length}} }})()""")
            gross = await finger(40, 100)
            print("auseinander", gross)
            assert 2.3 < gross["css"] < 2.7 and gross["links"] > 50 and gross["seite"] == 1 and gross["n"] == 2 and gross["schaerfe"] > 1.5
            await pg.evaluate("window.karte._plo._render()")  # Neuzeichnen hält Zoom und Stelle
            await pg.wait_for_timeout(300)
            assert abs(await pg.evaluate(f"{PLO}.querySelector('.ent-dok-seiten').scrollLeft") - gross["links"]) < 3
            klein = await finger(100, 40)
            print("zusammen", klein)
            assert klein["zoom"] == "100 %"
            await pg.evaluate(f"{PLO}.querySelector('[data-dok-aktion=groesser]').click()")
            await pg.wait_for_timeout(600)
            assert await pg.evaluate(f"{PLO}.querySelector('.ent-dok-zoom').textContent") == "150 %"
            # Drucken
            await pg.evaluate(f"{PLO}.querySelector('[data-dok-aktion=drucken]').click()")
            await pg.wait_for_timeout(300)
            await pg.screenshot(path=f"tests/browser_druck_{name}.png")
            await pg.evaluate(f"{PLO}.querySelector('[data-dok-aktion=druck-los]').click()")
            await pg.wait_for_timeout(5000)
            drucke = await pg.evaluate("window.drucke")
            print(drucke, await pg.evaluate(f"{PLO}.querySelector('.ent-dok-druck').textContent"))
            assert drucke[0][:1] + drucke[0][2:5] == ["0", 2480, 3508, "image/jpeg"] and drucke[1] == [True, 0] and len(drucke) == 4
            # rechts behalten, zurücknehmen, beide behalten, Gruppe ohne Vorschlag
            await pg.evaluate(f"{PLO}.querySelectorAll('[data-aktion=pl-behalten]')[1].click()")
            await pg.wait_for_timeout(1200)
            assert await pg.evaluate(f"{PLO}.querySelector('.meldung').textContent.includes('Rückgängig')")
            await pg.evaluate(f"{PLO}.querySelector('.meldung [data-aktion]').click()")
            await pg.wait_for_timeout(500)
            await pg.evaluate(f"{PLO}.querySelectorAll('.pl-paar-kopf')[1].click()")
            await pg.wait_for_timeout(1500)
            await pg.evaluate(f"{PLO}.querySelector('[data-aktion=pl-behalten]').click()")
            await pg.wait_for_timeout(600)
            await pg.evaluate(f"{PLO}.querySelector('[data-wahl=beide]').click()")
            await pg.wait_for_timeout(600)
            rufe = await pg.evaluate("window.rufe")
            for r in rufe:
                print(r)
            assert rufe[0]["behalten"] == "12" and rufe[1]["vorschlag"] == "0" and rufe[2]["gruppen"] == [[15, 16]] and rufe[3]["aktion"] == "ausnehmen"
            assert not fehler and not await pg.evaluate("window.fehler.length"), (fehler, await pg.evaluate("window.fehler"))
            assert await pg.evaluate("document.documentElement.scrollWidth") <= breite
            await ctx.close()
        await b.close()


if __name__ == "__main__":
    asyncio.run(main())
