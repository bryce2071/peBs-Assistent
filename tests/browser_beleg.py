"""Belegformular (ab 1.106.0) im echten Browser – von Hand starten, nicht Teil von pytest:

    python -m http.server 8765 &        # im Hauptordner des Repos
    python tests/browser_beleg.py        # braucht playwright und Chrome/Chromium (CHROME=/pfad/zu/chrome)

Die Seite tests/browser_beleg.html lädt die Karte mit einem erfundenen Home Assistant (zwei Belege unter „Zu
entscheiden“). Geprüft wird, was sich nur im Browser zeigt: Suchen in „Gehört zu“, „neu anlegen“, Mitrechnen von Stück,
Einzelpreis und Gesamtpreis ohne Neuzeichnen, Zeile hinzufügen, Speichern; ab 1.109.0 zugeklappt mit der Liste, was
fehlt, Hinweise je Zeile und „Zeile darüber“; ab 1.108.0 volle Breite und der Teiler
zwischen Beleg und Formular. Bilder: tests/browser_beleg_*.png (nicht
einchecken). Alle Angaben frei erfunden.
"""

import asyncio
import json
import os

from playwright.async_api import async_playwright

SEITE = "http://127.0.0.1:8765/tests/browser_beleg.html"


async def main() -> None:
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=os.environ.get("CHROME") or None, args=["--no-sandbox"])
        for name, breite, hoehe in (("breit", 1500, 900), ("schmal", 400, 850)):
            pg = await b.new_page(viewport={"width": breite, "height": hoehe})
            fehler: list[str] = []
            pg.on("pageerror", lambda e: fehler.append(str(e)))
            await pg.goto(SEITE)
            await pg.wait_for_timeout(1500)
            await pg.evaluate("() => { window.karte._tab = 'zu_tun'; window.karte._render(); }")
            await pg.wait_for_timeout(500)
            # ab 1.109.0: zugeklappt – sichtbar ist nur die Liste, was fehlt (keine Eingabefelder); „Beleg prüfen“ klappt auf
            zu = await pg.evaluate("""() => { const r = window.karte.shadowRoot; return {
                belege: r.querySelectorAll('.beleg').length, felder: r.querySelectorAll('.beleg-zeile input').length,
                kurz: r.querySelectorAll('.beleg-kurz').length,
                punkte: [...r.querySelector('.beleg-kurz').querySelectorAll('li')].map(x => x.textContent) } }""")
            assert zu["belege"] == 0 and zu["felder"] == 0 and zu["kurz"] == 2 and len(zu["punkte"]) == 4, zu  # beide Belege zu
            assert zu["punkte"][3].startswith("Zeile 4"), zu
            await pg.screenshot(path=f"tests/browser_beleg_{name}_zu.png", full_page=True)
            await pg.evaluate("() => window.karte.shadowRoot.querySelector('[data-aktion=beleg-auf]').click()")
            await pg.wait_for_timeout(500)
            info = await pg.evaluate("""() => { const r = window.karte.shadowRoot; return {
                chips: [...r.querySelectorAll('.beleg-zeile')].map(z => [...z.querySelectorAll('.chip')].map(c => c.textContent).join('+')),
                preis4: r.querySelectorAll('.beleg-zeile')[3].querySelector('input[data-beleg-teil=preis]').value,
                zuKnoepfe: r.querySelectorAll('[data-aktion=beleg-auf]').length,
                belege: r.querySelectorAll('.beleg').length, zeilen: r.querySelectorAll('.beleg-zeile').length,
                spalten: getComputedStyle(r.querySelector('.beleg-spalten')).gridTemplateColumns.split(' ').length,
                fehler: window.fehler } }""")
            print(name, json.dumps(info, ensure_ascii=False), fehler)
            assert info["belege"] == 1 and info["zeilen"] == 4 and not info["fehler"] and not fehler
            # jede Zeile nennt, was ihr fehlt; der nicht gelesene Preis steht leer da; zuklappen geht oben und unten
            assert info["chips"] == ["", "Bezeichnung fehlt", "Zuordnung fehlt", "Preis fehlt"] and info["preis4"] == "", info
            assert info["zuKnoepfe"] == 3, info  # offener Beleg: oben und unten, der zweite (zu): einer
            assert info["spalten"] == (3 if name == "breit" else 1)  # Beleg | Griff | Formular bzw. untereinander
            await pg.screenshot(path=f"tests/browser_beleg_{name}.png", full_page=True)
            if name == "breit":
                # ab 1.108.0: volle Breite (Knopf schaltet auf schmal und zurück) und Teiler zwischen Beleg und Formular
                mass = """() => { const r = window.karte.shadowRoot; const q = (s) => r.querySelector(s); return {
                    karte: q('ha-card').offsetWidth, bild: q('.beleg-bild').offsetWidth, form: q('.beleg-form').offsetWidth,
                    griff: q('.beleg-griff').getBoundingClientRect().toJSON(), teil: localStorage.getItem('pebs-assistent-beleg-teil'),
                    breite: localStorage.getItem('pebs-assistent-breite') } }"""
                vor = await pg.evaluate(mass)
                assert vor["karte"] > 1100, vor  # nutzt die ganze Breite
                await pg.evaluate("() => window.karte.shadowRoot.querySelector('[data-aktion=breite]').click()")
                await pg.wait_for_timeout(200)
                schmal = await pg.evaluate(mass)
                assert schmal["karte"] == 1100 and schmal["breite"] == "schmal", schmal
                await pg.evaluate("() => window.karte.shadowRoot.querySelector('[data-aktion=breite]').click()")
                await pg.wait_for_timeout(200)
                vor = await pg.evaluate(mass)
                assert vor["karte"] > 1100 and vor["breite"] == "voll", vor
                x, y = vor["griff"]["x"] + vor["griff"]["width"] / 2, vor["griff"]["y"] + 60
                await pg.mouse.move(x, y)
                await pg.mouse.down()
                await pg.mouse.move(x + 80, y, steps=4)
                await pg.mouse.move(x + 160, y, steps=4)
                await pg.mouse.up()
                await pg.wait_for_timeout(200)
                nach = await pg.evaluate(mass)
                assert 150 <= nach["bild"] - vor["bild"] <= 170 and 150 <= vor["form"] - nach["form"] <= 170, (vor, nach)
                assert nach["teil"] and float(nach["teil"]) > 41, nach
                await pg.evaluate("() => window.karte._render()")  # Neuzeichnen behält die Aufteilung
                await pg.wait_for_timeout(200)
                wieder = await pg.evaluate(mass)
                assert abs(wieder["bild"] - nach["bild"]) <= 1, (nach, wieder)
                await pg.screenshot(path="tests/browser_beleg_geteilt.png", full_page=True)
                gx = wieder["griff"]["x"] + wieder["griff"]["width"] / 2
                await pg.mouse.click(gx, y)
                await pg.mouse.click(gx, y)  # Doppeltipp: zurück auf den Standard
                await pg.wait_for_timeout(200)
                zurueck = await pg.evaluate(mass)
                assert abs(zurueck["bild"] - vor["bild"]) <= 1 and float(zurueck["teil"]) == 41, (vor, zurueck)
                print("Teiler:", vor["bild"], "→", nach["bild"], "→", zurueck["bild"], "· Karte", vor["karte"])
                kat = "window.karte.shadowRoot.querySelectorAll('input[data-beleg-kat]')"
                await pg.evaluate(f"() => {kat}[2].focus()")
                await pg.keyboard.type("ker")  # „Kerzen“ steht in den Beispielen von „Haushaltsbedarf“
                await pg.wait_for_timeout(200)
                liste = await pg.evaluate("""() => [...window.karte.shadowRoot.querySelectorAll(
                    '.beleg-kat-liste:not([hidden]) button')].map(b => b.textContent)""")
                assert len(liste) == 2 and liste[0].startswith("Haushaltsbedarf") and "neu anlegen" in liste[1], liste
                await pg.evaluate("""() => window.karte.shadowRoot.querySelector(
                    '.beleg-kat-liste:not([hidden]) button').click()""")
                feld = "window.karte.shadowRoot.querySelector('input[data-beleg-teil=menge]')"
                await pg.evaluate(f"() => {{ {feld}.focus(); {feld}.select(); }}")
                await pg.keyboard.type("3")
                await pg.wait_for_timeout(150)
                preis, summe, noch = await pg.evaluate(f"""() => {{ const r = window.karte.shadowRoot; return [
                    r.querySelector('input[data-beleg-teil="preis"]').value, r.querySelector('.beleg-summe').textContent,
                    r.activeElement === {feld}] }}""")
                assert preis == "2,97" and "12,46" in summe and noch, (preis, summe, noch)  # gerechnet, Fokus bleibt
                await pg.evaluate(f"() => {kat}[1].focus()")
                await pg.keyboard.type("Zeitungen")
                await pg.wait_for_timeout(200)
                await pg.evaluate("""() => window.karte.shadowRoot.querySelector(
                    '.beleg-kat-liste:not([hidden]) button[data-kat-neu]').click()""")
                await pg.wait_for_timeout(300)
                await pg.evaluate("() => window.karte.shadowRoot.querySelector('[data-aktion=beleg-zeile-neu]:not([data-wert])').click()")
                await pg.wait_for_timeout(200)
                stand = await pg.evaluate(f"""() => {{ const r = window.karte.shadowRoot; return [
                    r.querySelectorAll('.beleg-zeile').length, {kat}[1].value, {feld}.value] }}""")
                assert stand == [5, "Zeitungen", "3"], stand  # Eingaben überstehen das Neuzeichnen
                # ab 1.109.0: „Zeile darüber“ an Zeile 1 setzt eine leere Zeile an den Anfang – die bisherigen rücken nach
                await pg.evaluate("() => window.karte.shadowRoot.querySelector('.beleg-zeile .beleg-z-davor').click()")
                await pg.wait_for_timeout(200)
                oben = await pg.evaluate("""() => { const z = [...window.karte.shadowRoot.querySelectorAll('.beleg-zeile')];
                    return [z.length, z[0].querySelector('b').textContent, z[0].querySelector('input').value,
                            z[1].querySelector('b').textContent, z[1].querySelector('input').value] }""")
                assert oben == [6, "Zeile 1", "", "Zeile 2", "Muster H-Milch 3,5 %"], oben
                await pg.evaluate("() => window.karte.shadowRoot.querySelector('.beleg-zeile input').focus()")
                await pg.keyboard.type("Brötchen")
                await pg.screenshot(path="tests/browser_beleg_zeilen.png", full_page=True)
                await pg.evaluate("""() => window.karte.shadowRoot.querySelector(
                    '[data-aktion="beleg-speichern"][data-wert="abschliessen"]').click()""")
                await pg.wait_for_timeout(600)
                daten = await pg.evaluate("""() => { const a = window.aufrufe.filter(m => m.service === 'beleg');
                    return a[a.length - 1].service_data }""")
                z = daten["werte"]["zeilen"]
                assert daten["aktion"] == "abschliessen" and daten["id"] == "d1" and len(z) == 6, daten
                assert (z[0]["name"], z[0]["key"], z[1]["key"], z[4]["key"], z[4]["preis"]) == ("Brötchen", "", "a#1", "d#1", "")
                assert (z[1]["menge"], z[1]["preis"], z[2]["kategorie"], z[3]["kategorie"]) == ("3", "2,97", "e_neu", "haushalt")
                print("gespeichert:", json.dumps(daten, ensure_ascii=False)[:200], "…")
            await pg.close()
        await b.close()
    print("OK")


asyncio.run(main())
