"""Fragen mit Belegen (ab 1.119.0) im echten Browser – von Hand starten wie browser_beleg.py; alle Angaben erfunden."""

import asyncio
import os

from playwright.async_api import async_playwright


async def main() -> None:
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=os.environ.get("CHROME") or None, args=["--no-sandbox"])
        for name, breite in (("breit", 1200), ("schmal", 400)):
            pg = await b.new_page(viewport={"width": breite, "height": 900})
            fehler: list[str] = []
            pg.on("pageerror", lambda e: fehler.append(str(e)))
            await pg.goto("http://127.0.0.1:8765/tests/browser_fragen.html")
            await pg.wait_for_timeout(1500)
            await pg.evaluate("() => { window.karte._tab = 'zu_tun'; window.karte._render(); }")
            await pg.wait_for_timeout(800)
            await pg.evaluate("() => window.karte._render()")  # das Diagramm bleibt beim Neuzeichnen
            await pg.wait_for_timeout(500)
            info = await pg.evaluate("""() => { const r = window.karte.shadowRoot; return {
                gebaut: window.gebaut, verlauf: r.querySelector('.ent-verlauf')?.textContent,
                links: [...r.querySelectorAll('.ent-quellen a')].map(a => a.href), fehler: window.fehler,
                breit: document.documentElement.scrollWidth, text: r.textContent.includes('Abrechnung November') } }""")
            print(name, info, fehler)
            await pg.screenshot(path=f"tests/browser_fragen_{name}.png", full_page=True)
            assert info["gebaut"] == 1 and "sensor.vorlauf 72 h" in info["verlauf"] and info["links"] == ["https://example.org/a"]
            assert info["text"] and info["breit"] <= breite and not fehler
        await b.close()


asyncio.run(main())
