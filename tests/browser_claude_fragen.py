"""„Claude fragen“ unter „Zu entscheiden“ (ab 1.123.0) im echten Browser – von Hand starten wie browser_beleg.py
(`python -m http.server 8765` im Repo); alle Angaben erfunden."""

import asyncio
import os

from playwright.async_api import async_playwright


async def main() -> None:
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=os.environ.get("CHROME") or None, args=["--no-sandbox"])
        for name, breite in (("breit", 1200), ("schmal", 400)):
            pg = await b.new_page(viewport={"width": breite, "height": 1000})
            fehler: list[str] = []
            pg.on("pageerror", lambda e: fehler.append(str(e)))
            await pg.goto("http://127.0.0.1:8765/tests/browser_claude_fragen.html")
            await pg.wait_for_timeout(1500)
            await pg.evaluate("() => { window.karte._tab = 'zu_tun'; window.karte._render(); }")
            await pg.wait_for_timeout(500)
            knopf = pg.locator("[data-pebs-wg='fragen']")
            assert await knopf.count() == 2  # an jedem offenen Eintrag, nicht an abgeschlossenen
            await knopf.first.click()
            feld = pg.locator("textarea[data-pebs-wg-feld='text']")
            await feld.type("Sind das nicht zwei Monate?")
            await pg.evaluate("() => window.karte._render()")  # Getipptes übersteht das Neuzeichnen
            await pg.wait_for_timeout(300)
            assert await feld.input_value() == "Sind das nicht zwei Monate?"
            await feld.type(" Doch.")
            assert await feld.input_value() == "Sind das nicht zwei Monate? Doch."
            await pg.screenshot(path=f"tests/browser_claude_fragen_{name}_feld.png", full_page=True)
            await pg.locator("[data-pebs-wg='senden']").click()
            await pg.wait_for_timeout(600)
            d = await pg.evaluate("() => window.aufrufe.find((m) => m.service === 'frage')?.service_data")
            assert d["herkunft"] == "peBs Kontoauszüge" and d["erledigen"]["ziel"] == "hinweis:doppelt:1"
            assert "Kundennummer 11112222" in d["kontext"] and "28.12." in d["kontext"] and d["text"].endswith("Doch.")
            # dieselbe Kennung wie in der Karte von peBs Kontoauszüge („hinweis:<id>“)
            k = await pg.evaluate("""() => { let h = 0x811c9dc5; for (const c of 'peBs Kontoauszüge|hinweis:doppelt:1') {
                h ^= c.charCodeAt(0); h = Math.imul(h, 0x01000193) >>> 0; } return 'w' + h.toString(36); }""")
            assert d["schluessel"] == k
            text = await pg.evaluate("() => window.karte.shadowRoot.textContent")
            assert "Das sind zwei Monatsabschläge" in text and "Antworten" in text
            await pg.locator("[data-aktion='ent-form']").first.click()
            await pg.wait_for_timeout(400)
            assert "Wird nur gespeichert" in await pg.evaluate("() => window.karte.shadowRoot.textContent")
            await pg.screenshot(path=f"tests/browser_claude_fragen_{name}.png", full_page=True)
            breit = await pg.evaluate("() => document.documentElement.scrollWidth")
            fenster = await pg.evaluate("() => window.fehler")
            print(name, breit, fehler, fenster)
            assert breit <= breite and not fehler and not fenster
        await b.close()


asyncio.run(main())
