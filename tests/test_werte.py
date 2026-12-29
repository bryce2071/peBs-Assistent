"""werte.py: je Änderung einmal rechnen, dicht folgende Änderungen bündeln, die letzte nie verlieren."""

from __future__ import annotations

import asyncio
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

import ha_attrappe as ha
from custom_components.pebs_assistent import werte
from custom_components.pebs_assistent.const import SIGNAL_NEU


class Kern:
    def __init__(self, hass: Any) -> None:
        self.hass, self.stand, self.gerechnet = hass, 0, 0
        self.tag, self.vorgerechnet, self.entry = "a", 0, self

    def zahlung_grundlage(self) -> str:
        return self.tag

    def zahlungen_viele(self) -> bool:
        return True

    async def zahlungen_vorrechnen(self) -> None:
        self.vorgerechnet += 1
        await asyncio.sleep(0)

    def async_create_background_task(self, _hass: Any, ziel: Any, _name: str) -> asyncio.Task[Any]:
        self.aufgabe = asyncio.get_running_loop().create_task(ziel)
        return self.aufgabe

    def zaehler(self) -> dict[str, int]:
        self.gerechnet += 1
        return {"n": self.stand}


def _aufbau(tmp_path: Path) -> SimpleNamespace:
    hass = ha.FakeHass(str(tmp_path))
    k = Kern(hass)
    w = werte.Werte(k)
    gesehen: list[int] = []
    abmelden = [w.anmelden(lambda: gesehen.append(w.zaehler()["n"])) for _ in range(3)]

    def aendern(n: int) -> None:
        k.stand = n
        ha.async_dispatcher_send(hass, SIGNAL_NEU)

    return SimpleNamespace(hass=hass, k=k, gesehen=gesehen, abmelden=abmelden, aendern=aendern)


def test_einmal_rechnen_je_aenderung(tmp_path: Path) -> None:
    a = _aufbau(tmp_path)
    a.aendern(1)
    assert a.gesehen == [1, 1, 1] and a.k.gerechnet == 1
    a.aendern(2)
    assert a.gesehen[-1] == 2 and a.k.gerechnet == 2


def test_buendeln_und_letzte_aenderung(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(werte, "PAUSE_S", 60.0)
    a = _aufbau(tmp_path)
    for n in range(1, 21):
        a.aendern(n)
    assert a.gesehen == [1, 1, 1] and len(a.hass.spaeter) == 1  # sofort, dann genau ein Nachzügler
    asyncio.run(a.hass.spaeter_ausloesen())
    assert a.gesehen == [1, 1, 1, 20, 20, 20] and a.k.gerechnet == 2


def test_abmelden_raeumt_auf(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(werte, "PAUSE_S", 60.0)
    a = _aufbau(tmp_path)
    a.aendern(1)
    a.aendern(2)
    for ab in a.abmelden:
        ab()
    assert a.hass.spaeter == []
    a.aendern(3)
    assert a.gesehen == [1, 1, 1]


def test_neuer_tag_erst_vorrechnen(tmp_path: Path) -> None:
    async def lauf() -> None:
        a = _aufbau(tmp_path)
        a.k.tag = "b"
        a.aendern(1)
        a.aendern(2)  # kommt während des Vorrechnens dazu
        assert a.gesehen == []
        await a.k.aufgabe
        assert a.gesehen == [2, 2, 2] and a.k.vorgerechnet == 1 and a.k.gerechnet == 1
        a.aendern(3)
        assert a.gesehen[-1] == 3 and a.k.vorgerechnet == 1

    asyncio.run(lauf())


def test_gemerkter_stand_veraltet_nie() -> None:
    """zahlung_status merkt sich den Stand je Eintrag – jede direkte Änderung, ein neuer Tag oder neue Kontoauszüge
    ergeben sofort das, was frisch gerechnet herauskommt; die Rückgabe zu ändern, ändert nichts am Gemerkten."""
    from datetime import date  # noqa: PLC0415

    from custom_components.pebs_assistent.kern import Dokumentenimport  # noqa: PLC0415

    k = Dokumentenimport.__new__(Dokumentenimport)
    k._zahlung_merk, k.daten = {}, {"abgleich": {"ab": "2024-01-01"}}
    dok = {"id": "d1", "hochgeladen": "2026-12-01T10:00:00+01:00",
           "aufgaben": [{"id": "a1", "text": "Rechnung über 20 € überweisen", "bis": "2026-12-20", "stufe": "muss"}],
           "auswertung": {"art": "Rechnung", "titel": "Rechnung", "absender": "Muster GmbH", "datum": "2026-12-01",
                          "zahlung": {"betrag": 20.0, "faellig": "2026-12-20", "art": "ueberweisung"}}}

    def pruefen(tag: date, bis: str) -> Any:
        st = k.zahlung_status(dok, tag, bis)
        assert st == k.zahlung_status(dok, tag, bis) == k._zahlung_rechnen(dok, tag, bis, "2024-01-01")
        return st

    offen = pruefen(date(2026, 12, 10), "2026-12-09")
    offen["stand"] = "verändert"
    assert pruefen(date(2026, 12, 10), "2026-12-09")["stand"] == "offen"
    assert pruefen(date(2026, 12, 28), "2026-12-09")["stand"] == "ueberfaellig"
    dok["aufgaben"][0]["erledigt"] = "2026-12-27T10:00:00+01:00"
    assert pruefen(date(2026, 12, 28), "2026-12-09")["stand"] == "markiert"
    dok["auswertung"]["zahlung"]["betrag"] = 25.0
    assert pruefen(date(2026, 12, 28), "2026-12-09")["betrag"] == 25.0


def test_zahlung_stand_ohne_pruefsumme():
    """Ab 1.109.1: hashlib gibt ab 2 KB den Hauptablauf frei – mit Rechnungen im Hintergrund stand alles 4–9 Sekunden."""
    from pathlib import Path
    quelle = (Path(__file__).parents[1] / "custom_components/pebs_assistent/kern.py").read_text(encoding="utf-8")
    teil = quelle.split("def zahlung_status(")[1].split("\n    def ")[0]
    assert "hashlib." not in teil and "marshal.dumps(" in teil
