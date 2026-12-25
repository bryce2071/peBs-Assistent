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
