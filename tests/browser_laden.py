"""„Neu laden“ an einer Dokument-Vorschau (ab 1.121.0) im echten Browser – von Hand starten wie browser_doppel.py
(dazu python -m http.server 8765 im Hauptordner); alle Angaben erfunden. Dauert rund eine Minute: Der hängende Abruf
läuft wirklich in die Zeitgrenze von 20 Sekunden."""

import asyncio
import os
import re

from browser_doppel import JS, PLO, pdf
from playwright.async_api import async_playwright

SEITE = PLO + ".querySelectorAll('.dub-seite')"


async def main() -> None:
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=os.environ.get("CHROME") or None, args=["--no-sandbox"])
        ctx = await b.new_context(viewport={"width": 1200, "height": 1000}, has_touch=True)
        pg = await ctx.new_page()
        fehler: list[str] = []
        pg.on("pageerror", lambda e: fehler.append(str(e)))
        rufe: dict[str, int] = {}
        abgebrochen: list[str] = []
        pg.on("requestfailed", lambda r: abgebrochen.append(r.url.rsplit("/", 1)[1]))
        verhalten = {"12": ["haengt"], "14": ["haengt"], "15": ["502"]}  # je Dokument die ersten Antworten, danach normal

        async def datei(r):
            nr = r.request.url.rsplit("/", 1)[1]
            rufe[nr] = rufe.get(nr, 0) + 1
            was = (verhalten.get(nr) or []).pop(0) if verhalten.get(nr) else ""
            if was == "haengt":
                return  # nie beantworten – genau das Bild, das der Nutzer gesehen hat
            if was == "502":
                await r.fulfill(status=502, body="Paperless antwortet nicht.")
                return
            await r.fulfill(body=pdf("Muster " + nr), content_type="application/pdf")
        await pg.route(re.compile("/api/pebs_assistent/(paperless|datei)/"), datei)
        await pg.goto("http://127.0.0.1:8765/tests/browser_fragen.html")
        await pg.wait_for_timeout(1500)
        await pg.add_script_tag(url="/custom_components/pebs_assistent/frontend/pebs-paperless-ordnung-karte.js", type="module")
        await pg.wait_for_timeout(500)
        await pg.evaluate(JS)
        await pg.wait_for_timeout(1500)

        async def auf(n: int) -> None:
            await pg.evaluate(f"{PLO}.querySelectorAll('.pl-paar-kopf')[{n}].querySelector('ha-icon').click()")

        async def text(n: int) -> str:
            return await pg.evaluate(f"({SEITE}[{n}].querySelector('.pebs-laden-text') || {{}}).textContent || ''")

        async def seiten(n: int) -> int:
            return await pg.evaluate(f"{SEITE}[{n}].querySelectorAll('canvas').length")

        # 1. Ein Dokument hängt: links ist da, rechts steht „Wird geladen“ mit Sekunden und „Neu laden“
        await auf(0)
        await pg.wait_for_timeout(5200)
        assert await seiten(0) == 2 and await seiten(1) == 0
        t = await text(1)
        print("haengt:", t)
        assert re.fullmatch(r"Wird geladen … \d s", t)
        await pg.evaluate(f"{SEITE}[1].scrollIntoView({{block: 'start'}})")
        await pg.screenshot(path="tests/browser_laden_haengt.png")
        # Antippen lädt nur das rechte neu: links bleiben dieselben Seiten stehen, nichts klappt zu, nichts rollt weg
        await pg.evaluate(f"window.links = {SEITE}[0].querySelector('canvas'); window.scrollTo(0, 60); window.hoch = scrollY")
        await pg.evaluate(f"{SEITE}[1].querySelector('[data-dok-aktion=neu-laden]').click()")
        await pg.wait_for_timeout(1500)
        assert await seiten(1) == 2 and rufe["12"] == 2 and rufe["11"] == 1
        lage = await pg.evaluate(f"[window.links === {SEITE}[0].querySelector('canvas'), scrollY, window.hoch]")
        assert lage[0] and abs(lage[1] - lage[2]) <= 2, lage
        assert abgebrochen == ["12"], abgebrochen  # der hängende Abruf ist wirklich weg, nicht nur vergessen

        # 2. ⟳ in der Leiste: Zoom und Seitenzahl bleiben
        await pg.evaluate(f"{SEITE}[1].querySelector('[data-dok-aktion=groesser]').click()")
        await pg.wait_for_timeout(700)
        await pg.evaluate(f"{SEITE}[1].querySelector('.ent-dok-leiste [data-dok-aktion=neu-laden]').click()")
        await pg.wait_for_timeout(1500)
        assert await pg.evaluate(f"{SEITE}[1].querySelector('.ent-dok-zoom').textContent") == "150 %"
        assert await seiten(1) == 2 and rufe["12"] == 3 and rufe["11"] == 1
        await pg.evaluate(f"{SEITE}[1].scrollIntoView({{block: 'start'}})")
        await pg.screenshot(path="tests/browser_laden_fertig.png")
        await auf(0)

        # 3. Von selbst: nach 20 Sekunden ohne Lebenszeichen ein neuer Versuch (Neuzeichnen zwischendurch stört nicht)
        await auf(1)
        await pg.wait_for_timeout(8000)
        await pg.evaluate("window.karte._render()")
        assert rufe["14"] == 1 and "Wird geladen" in await text(1)
        for _ in range(30):
            await pg.wait_for_timeout(500)
            if rufe["14"] == 2:
                break
        await pg.wait_for_timeout(1500)
        assert rufe["14"] == 2 and await seiten(1) == 2, (rufe, await text(1))
        await auf(1)

        # 4. Ein Fehler der Gegenstelle steht gleich da, „Neu laden“ holt es
        await auf(2)
        await pg.wait_for_timeout(1500)
        meldung = await pg.evaluate(f"{SEITE}[0].textContent")
        assert "Paperless antwortet nicht." in meldung and "Neu laden" in meldung
        await pg.evaluate(f"{SEITE}[0].querySelector('[data-dok-aktion=neu-laden]').click()")
        await pg.wait_for_timeout(1500)
        assert await seiten(0) == 2
        await auf(2)

        # 5. Hängt auch der dritte Versuch, steht da, woran es lag (Uhr vorgespult)
        verhalten["11"] = ["haengt"] * 3
        rufe["11"] = 0
        await pg.evaluate("for (const [k, c] of [...window.karte._entDoks]) { window.karte._entDokWeg(c); window.karte._entDoks.delete(k); }")
        await pg.clock.install()
        await auf(0)
        for _ in range(160):
            await pg.clock.run_for(1000)
            if rufe["11"] == 2 and not fehler and "2. Versuch" in await text(0) and not getattr(main, "gezeigt", False):
                main.gezeigt = True
                print("2. Versuch:", await text(0))
        meldung = await pg.evaluate(f"{SEITE}[0].textContent")
        print("nach drei Versuchen:", re.sub(r"\s+", " ", meldung)[:200])
        assert rufe["11"] == 3 and "auch beim 3. Versuch nichts mehr an (hing beim Abholen)" in meldung and "Neu laden" in meldung
        assert main.gezeigt
        await pg.evaluate(f"{SEITE}[0].scrollIntoView({{block: 'start'}})")
        await pg.screenshot(path="tests/browser_laden_fehler.png")
        assert not fehler, fehler
        assert not await pg.evaluate("window.fehler"), await pg.evaluate("window.fehler")
        await b.close()
    print("alles gut")


if __name__ == "__main__":
    asyncio.run(main())
