"""Gemeinsame Ansicht (ab 1.122.0: groß ansehen, zoomen, drucken, Zurück-Taste) im echten Browser – von Hand starten wie
browser_doppel.py (dazu python -m http.server 8765 im Hauptordner); alle Angaben erfunden."""

import asyncio
import io
import os
import re

import docx
from openpyxl import Workbook
from PIL import Image
from playwright.async_api import async_playwright
from reportlab.pdfgen import canvas


def pdf(seiten: int) -> bytes:
    b = io.BytesIO()
    c = canvas.Canvas(b, pagesize=(595, 842))
    for n in range(1, seiten + 1):
        c.setFillColorRGB(0.8, 0, 0)
        c.setFont("Helvetica", 30)
        c.drawString(60, 760, f"Muster Seite {n}")
        c.rect(60, 100, 470, 600)
        c.showPage()
    c.save()
    return b.getvalue()


def foto() -> bytes:
    b = io.BytesIO()
    Image.new("RGB", (900, 1400), "teal").save(b, "PNG")
    return b.getvalue()


def word() -> bytes:
    d = docx.Document()
    d.sections[0].header.paragraphs[0].text = "Musterfirma"
    d.add_paragraph("Ein Absatz mit ").add_run("fettem Text").bold = True
    t = d.add_table(rows=0, cols=2)
    for n in range(80):
        z = t.add_row().cells
        z[0].text, z[1].text = f"Zeile {n}", "Inhalt " * 12
    b = io.BytesIO()
    d.save(b)
    return b.getvalue()


def excel() -> bytes:
    w = Workbook()
    for n in range(120):
        w.active.append([f"Posten {n}", n * 1.5, "Notiz"])
    w.create_sheet("Zweites")["A1"] = "Hallo"
    b = io.BytesIO()
    w.save(b)
    return b.getvalue()


LOGO = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 20"><circle cx="10" cy="10" r="9" fill="gold"/></svg>'
SEITE = """<!doctype html><meta charset=utf-8><meta name="viewport" content="width=device-width, user-scalable=no, viewport-fit=cover, initial-scale=1"><body style="margin:0;height:3000px"><home-assistant></home-assistant><muster-karte></muster-karte>
<script>customElements.define("ha-icon", class extends HTMLElement {});
window.drucke = []; window.fremd = []; window.karteKlick = 0; window.tasten = 0; document.addEventListener("keydown", () => window.tasten++); window.fenster = []; window.open = (u) => { window.fenster.push(u); return null; };
document.querySelector("home-assistant").hass = { services: { pebs_assistent: {} }, user: {},
  async callWS(m) { return { path: m.path }; },
  async fetchWithAuth(u, o) { const j = (x) => ({ status: 200, json: async () => x });
    if (u.endsWith("/bild")) { window.fremd.push(JSON.parse(o.body).url); return fetch("/api/foto"); }
    if (!o?.body) return j({ ok: true, drucker: [{ id: "d1", name: "Musterdrucker" }] });
    const b = await createImageBitmap(o.body.get("seite")); window.drucke.push([o.body.get("titel"), o.body.get("farbe"), b.width, b.height]); await new Promise((f) => setTimeout(f, window.langsam || 0)); return j({ ok: true }); } };
const k = document.querySelector("muster-karte"); const m = (o) => "data-pebs-ansehen='" + JSON.stringify(o) + "'";
k.attachShadow({ mode: "open" }).innerHTML = `<a id=pdf href="https://example.org/documents/7/details" ${m({ paperless_id: 7, titel: "Musterhandbuch", link: "https://example.org/documents/7/details" })}>Handbuch</a>
<a id=weg href="https://example.org/documents/8/details" ${m({ paperless_id: 8, titel: "Gesperrt", link: "https://example.org/documents/8/details" })}>x</a>
<img id=foto src="/api/foto" width=60 data-pebs-ansehen='{"titel":"Musterfoto"}'><button id=fremd ${m({ bild: "https://bilder.example.org/a.jpg", titel: "Meldung", drucken: true })}>x</button>
<button id=text ${m({ pfad: "/api/text", titel: "Notiz" })}>x</button><button id=word ${m({ pfad: "/api/word", titel: "Muster.docx" })}>x</button><button id=excel ${m({ pfad: "/api/excel", titel: "Muster.xlsx" })}>x</button>
<button id=alt ${m({ pfad: "/api/alt", titel: "Alt.doc" })}>x</button><button id=sprung ${m({ dokument: "d1", titel: "Kassenzettel", sprung: { ansicht: "dokument", dokument: "d1" } })}>x</button>
<hui-muster><div style="position:absolute;top:300px;left:150px"><button id=zeile><img id=logo src="/api/logo" width=30 height=30><b>Musterverein</b></button></div><div class=leaflet-container style="position:absolute;top:600px;left:150px"><img src="/api/foto" width=100 height=100></div></hui-muster>`;
k.shadowRoot.addEventListener("click", () => window.karteKlick++);
</script><script type=module src="/custom_components/pebs_assistent/frontend/pebs-assistent-karte.js"></script>"""
W = "document.querySelector('.pebs-ansehen')?.shadowRoot"
LAGE = f"""() => {{ const w = {W}; if (!w) return null; const t = w.querySelector('.seiten img, .seiten canvas'), q = t?.getBoundingClientRect(), s = w.querySelector('.seiten');
  return {{ p: w.querySelector('.prozent')?.textContent, b: t?.offsetWidth, h: t?.offsetHeight, x: q?.left, y: q?.top, n: s.querySelectorAll('canvas').length, sh: s.clientHeight, sb: s.clientWidth,
    px: [...s.querySelectorAll('canvas')].filter((c) => c.width > 1).map((c) => c.width), text: s.textContent.trim(), leiste: w.querySelector('.leiste').textContent.replace(/\\s+/g, ' ').trim(), dh: w.querySelector('.druck').offsetHeight, druck: w.querySelector('.druck').textContent.replace(/\\s+/g, ' ').trim() }} }}"""


async def finger(cdp, x, y, von, bis) -> None:
    def punkte(a):
        return [{"x": x - a / 2, "y": y, "id": 1}, {"x": x + a / 2, "y": y, "id": 2}]
    await cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": punkte(von)})
    for i in range(1, 11):
        await cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": punkte(von + (bis - von) * i / 10)})
    await cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})


async def main() -> None:
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=os.environ.get("CHROME") or "/usr/bin/google-chrome", args=["--no-sandbox"])
        for name, breite, hoehe in (("tablet", 1200, 800), ("handy", 400, 850)):
            ctx = await b.new_context(viewport={"width": breite, "height": hoehe}, has_touch=True, is_mobile=True, device_scale_factor=2)  # wie Home Assistant: die Seite selbst zoomt nicht
            pg = await ctx.new_page()
            fehler: list[str] = []
            pg.on("pageerror", lambda e: fehler.append(str(e)))

            async def api(r):
                u = r.request.url
                if "paperless/8" in u:
                    await r.fulfill(status=403, body="Nicht erlaubt")
                elif "foto" in u:
                    await r.fulfill(body=foto(), content_type="image/png")
                elif "logo" in u:
                    await r.fulfill(body=LOGO, content_type="image/svg+xml")
                elif "word" in u:
                    await r.fulfill(body=word(), content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document")
                elif "excel" in u:
                    await r.fulfill(body=excel(), content_type="application/octet-stream")
                elif "alt" in u:
                    await r.fulfill(body=b"\xd0\xcf\x11\xe0" + b"x" * 90, content_type="application/msword")
                elif "text" in u:
                    await r.fulfill(body="Zeile eins\n" + "lang " * 60 + "\nÄpfel", content_type="text/plain; charset=utf-8")
                else:
                    await r.fulfill(body=pdf(40), content_type="application/pdf")
            await pg.route(re.compile("/api/"), api)
            await pg.route("**/seite.html*", lambda r: r.fulfill(body=SEITE, content_type="text/html"))
            await pg.goto("http://127.0.0.1:8765/seite.html?davor")
            await pg.goto("http://127.0.0.1:8765/seite.html")
            await pg.wait_for_function("() => window.pebsAssistent?.ansehen")
            tipp = lambda i: pg.evaluate("(i) => document.querySelector('muster-karte').shadowRoot.getElementById(i).click()", i)
            knopf = lambda a: pg.evaluate(f"(a) => {W}.querySelector(`[data-a=${{a}}]`).click()", a)
            cdp = await ctx.new_cdp_session(pg)

            # Knopf „Im Assistenten“ (ab 1.127.0): Ansicht zu, eigener Schritt im Verlauf zurück, dann erst der Sprung
            await pg.evaluate("() => { window.pebsAssistent.oeffnen = async (_h, o) => { window.gesprungen = o; history.pushState({}, '', '?pebs=dokument'); return true; }; }")
            await tipp("sprung")
            await pg.wait_for_timeout(1500)
            a = await pg.evaluate(LAGE)
            assert a["n"] == 40 and "Im Assistenten" in a["leiste"] and "Drucken" in a["leiste"], a
            await knopf("sprung")
            await pg.wait_for_timeout(900)
            g = await pg.evaluate(f"() => [!!({W}), window.gesprungen, location.search, window.karteKlick]")
            assert g[0] is False and g[1] == {"ansicht": "dokument", "dokument": "d1"} and g[2] == "?pebs=dokument", g
            await pg.go_back()
            await pg.wait_for_timeout(200)
            assert await pg.evaluate("() => location.search") == ""

            # PDF mit 40 Seiten: nur nahe Seiten gezeichnet, Zoom hält die Stelle, scharf nachgezeichnet
            await tipp("pdf")
            await pg.wait_for_timeout(1800)
            a = await pg.evaluate(LAGE)
            assert a["n"] == 40 and 1 <= len(a["px"]) <= 6 and a["p"] == "100 %" and "Drucken" in a["leiste"] and "In Paperless" in a["leiste"], a
            assert a["b"] >= a["sb"] - 40, a
            await pg.screenshot(path=f"/tmp/ansehen_{name}_pdf.png")
            x, y = breite / 2 + 40, 400
            await finger(cdp, x, y, 80, 200)
            await pg.wait_for_timeout(1500)
            z = await pg.evaluate(LAGE)
            assert z["p"] == "250 %" and abs((x - a["x"]) / a["b"] - (x - z["x"]) / z["b"]) < .01 and abs((y - a["y"]) / a["h"] - (y - z["y"]) / z["h"]) < .01, (a, z)
            assert max(z["px"]) > max(a["px"]), (a["px"], z["px"])
            await knopf("kleiner")
            await pg.wait_for_timeout(300)
            assert (await pg.evaluate(LAGE))["p"] == "200 %"
            await pg.evaluate(f"{W}.querySelector('.seiten').scrollTo(0, 1e6)")
            await pg.wait_for_timeout(1500)
            e = await pg.evaluate(LAGE)
            assert 1 <= len(e["px"]) <= 6, e

            # Drucken: Seiten 2 bis 4, dann anhalten
            await knopf("drucken")
            await pg.wait_for_timeout(300)
            d = (await pg.evaluate(LAGE))["druck"]
            assert "Jetzt drucken (40 Seiten)" in d and "Musterdrucker" in d, d
            await pg.screenshot(path=f"/tmp/ansehen_{name}_druck.png")
            await pg.evaluate(f"""() => {{ for (const [f, v] of [['von', 2], ['bis', 4]]) {{ const i = {W}.querySelector(`[data-druck=${{f}}]`); i.value = v; i.dispatchEvent(new Event('input', {{bubbles: true}})); }} }}""")
            assert "Jetzt drucken (3 Seiten)" in (await pg.evaluate(LAGE))["druck"]
            await knopf("druck-los")
            await pg.wait_for_function(f"() => {W}.querySelector('.druck').textContent.includes('angekommen')", timeout=30000)
            dr = await pg.evaluate("window.drucke")
            assert dr == [[f"Musterhandbuch – Seite {n}", "0", 2480, 3508] for n in (2, 3, 4)], dr
            await knopf("druck-zu")
            await knopf("drucken")
            await pg.evaluate("window.langsam = 400")
            await pg.wait_for_timeout(300)
            await knopf("druck-los")
            await pg.wait_for_timeout(500)
            await knopf("druck-halt")
            await pg.wait_for_function(f"() => {W}.querySelector('.druck').textContent.includes('Angehalten')", timeout=30000)
            assert len(await pg.evaluate("window.drucke")) < 10
            await pg.evaluate("window.langsam = 0")

            # Kreuz: zu, Verlauf wie vorher; die Karte selbst hat den Tipp nicht bekommen
            await knopf("zu")
            await pg.wait_for_timeout(500)
            v = await pg.evaluate("[window.karteKlick, location.search]")
            assert await pg.evaluate(LAGE) is None and v == [0, ""], v

            # Foto: bei 100 % ganz zu sehen; Zurück-Taste schließt nur die Ansicht
            await tipp("foto")
            await pg.wait_for_timeout(700)
            f = await pg.evaluate(LAGE)
            assert f["h"] <= f["sh"] and f["b"] <= f["sb"] and f["p"] == "100 %" and f["dh"] == 0, f
            await pg.screenshot(path=f"/tmp/ansehen_{name}_foto.png")
            await finger(cdp, breite / 2, 400, 80, 240)
            await pg.wait_for_timeout(300)
            assert (await pg.evaluate(LAGE))["p"] == "300 %"
            await pg.evaluate("history.back()")
            await pg.wait_for_timeout(500)
            assert await pg.evaluate(LAGE) is None and await pg.evaluate("location.pathname + location.search") == "/seite.html"

            # fremdes Bild: über Home Assistant geholt, gleich mit Druckangaben
            await tipp("fremd")
            await pg.wait_for_timeout(700)
            assert "Jetzt drucken" in (await pg.evaluate(LAGE))["druck"] and await pg.evaluate("window.fremd") == ["https://bilder.example.org/a.jpg"]
            n = len(await pg.evaluate("window.drucke"))
            await knopf("druck-los")
            await pg.wait_for_timeout(1200)
            assert len(await pg.evaluate("window.drucke")) == n + 1

            # eine zweite Ansicht ersetzt die erste (Textdatei), Esc schließt
            await tipp("text")
            await pg.wait_for_timeout(600)
            assert (await pg.evaluate(LAGE))["n"] == 1 and await pg.evaluate("document.querySelectorAll('.pebs-ansehen').length") == 1
            await pg.screenshot(path=f"/tmp/ansehen_{name}_text.png")
            await pg.keyboard.press("Escape")
            await pg.wait_for_timeout(500)
            assert await pg.evaluate(LAGE) is None and await pg.evaluate("[location.search, window.tasten]") == ["", 0]

            # Word, Excel und eine Liste als Seiten: zoomen, scharf nachzeichnen, drucken (ab 1.124.0)
            for was, seiten in (("word", 3), ("excel", 3)):
                await tipp(was)
                await pg.wait_for_timeout(1500)
                o = await pg.evaluate(LAGE)
                assert o["n"] >= seiten and "Vereinfacht" in o["leiste"] and "Öffnen" in o["leiste"] and o["px"], o
                await pg.screenshot(path=f"/tmp/ansehen_{name}_{was}.png")
                await finger(cdp, breite / 2, 400, 80, 200)
                await pg.wait_for_timeout(700)
                g = await pg.evaluate(LAGE)
                assert g["p"] == "250 %" and max(g["px"]) > max(o["px"]), g
                await knopf("zu")
                await pg.wait_for_timeout(400)
            await tipp("alt")
            await pg.wait_for_timeout(500)
            assert ".doc, .xls" in (await pg.evaluate(LAGE))["text"]
            await knopf("zu")
            await pg.wait_for_timeout(400)
            await pg.evaluate("""() => window.pebsAssistent.liste(document.querySelector('home-assistant').hass, { titel: 'Musterliste – Stand heute', quer: true,
              html: `<h1>Musterliste</h1><table><thead><tr><th>Name</th><th>Wert</th></tr></thead><tbody>${Array.from({ length: 90 }, (_x, i) => `<tr><td>Eintrag ${i}</td><td>${'Text '.repeat(i % 30)}</td></tr>`).join('')}</tbody></table>` })""")
            await pg.wait_for_timeout(1200)
            li = await pg.evaluate(LAGE)
            assert li["n"] >= 3 and f"Jetzt drucken ({li['n']} Seiten)" in li["druck"] and "Öffnen" not in li["leiste"] and li["b"] > li["h"], li
            await pg.screenshot(path=f"/tmp/ansehen_{name}_liste.png")
            await knopf("druck-los")
            await pg.wait_for_function(f"() => {W}.querySelector('.druck').textContent.includes('angekommen')", timeout=30000)
            assert (await pg.evaluate("window.drucke")).pop() == [f"Musterliste – Stand heute – Seite {li['n']}", "0", 2480, 3508]
            await knopf("zu")
            await pg.wait_for_timeout(400)

            # jedes Bild: zwei Finger auseinander öffnen es groß, zusammen oder auf einer Landkarte passiert nichts
            await finger(cdp, 170, 315, 120, 40)
            await finger(cdp, 200, 650, 40, 160)
            await pg.wait_for_timeout(300)
            assert await pg.evaluate(LAGE) is None
            await finger(cdp, 170, 315, 40, 160)
            await pg.wait_for_timeout(700)
            lo = await pg.evaluate(LAGE)
            assert lo and lo["p"] == "100 %" and lo["b"] > 300 and "Drucken" in lo["leiste"], lo
            assert await pg.evaluate(f"[{W}.querySelector('.titel').textContent, visualViewport.scale]") == ["Musterverein", 1]
            await pg.screenshot(path=f"/tmp/ansehen_{name}_logo.png")
            await knopf("zu")
            await pg.wait_for_timeout(400)

            # „Neu laden“ lädt nur diese Datei neu
            await tipp("pdf")
            await pg.wait_for_timeout(1200)
            await knopf("neu")
            await pg.wait_for_timeout(1200)
            assert (await pg.evaluate(LAGE))["n"] == 40
            await knopf("zu")
            await pg.wait_for_timeout(500)

            # nicht erlaubt: Grund und Knopf nach Paperless
            await tipp("weg")
            await pg.wait_for_timeout(500)
            g = await pg.evaluate(LAGE)
            assert "nur Administratoren" in g["text"] and "In Paperless" in g["text"], g
            await knopf("link")
            assert await pg.evaluate("window.fenster") == ["https://example.org/documents/8/details"]
            await knopf("zu")
            await pg.wait_for_timeout(500)
            await pg.evaluate("history.back()")
            await pg.wait_for_timeout(800)
            assert await pg.evaluate("location.search") == "?davor"
            assert not fehler, fehler
            print(name, "ok")
            await ctx.close()
        await b.close()


asyncio.run(main())
