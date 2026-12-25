"""Gemeinsame Werte der Sensoren und der To-do-Liste (ab 1.78.0).

Bei jeder Änderung rechnete jede Entität alles selbst – Zähler, Zahlungen, Aufgaben, je zwei- bis dreimal, über alle
Dokumente und Mails, im Hauptablauf von Home Assistant. Hier wird je Änderung einmal gerechnet und geteilt. Kommen
Änderungen dicht hintereinander, schreiben die Entitäten sofort und dann höchstens alle PAUSE_S Sekunden; die letzte
Änderung geht nie verloren. Die Karte ist davon unabhängig (eigenes Signal, rechnet immer frisch).
"""

from __future__ import annotations

from collections.abc import Callable
import time
from typing import Any

from homeassistant.core import callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect

from .const import SIGNAL_NEU
from .nach_start import async_call_later

PAUSE_S = 3.0


class Werte:
    def __init__(self, kern: Any) -> None:
        self._k = kern
        self._merk: dict[str, Any] = {}
        self._hoerer: list[Callable[[], None]] = []
        self._abmelden: Callable[[], None] | None = None
        self._timer: Callable[[], None] | None = None
        self._zuletzt = float("-inf")

    # ------------------------------------------------------------ Werte (je Änderung einmal gerechnet)

    def _einmal(self, name: str, rechnen: Callable[[], Any]) -> Any:
        if name not in self._merk:
            self._merk[name] = rechnen()
        return self._merk[name]

    def zaehler(self) -> dict[str, Any]:
        return self._einmal("zaehler", self._k.zaehler)

    def zahlungen(self) -> dict[str, Any]:
        return self._einmal("zahlungen", lambda: self._k.zahlungen_uebersicht(liste=True))

    def aufgaben(self) -> list[dict[str, Any]]:
        return self._einmal("aufgaben", self._k.aufgaben_liste)

    # ------------------------------------------------------------ Entitäten benachrichtigen

    @callback
    def anmelden(self, hoerer: Callable[[], None]) -> Callable[[], None]:
        """Eine Entität schreibt ab jetzt bei Änderungen ihren Zustand. Die Rückgabe meldet sie ab."""
        if not self._hoerer:
            self._merk.clear()
            self._abmelden = async_dispatcher_connect(self._k.hass, SIGNAL_NEU, self._geaendert)
        self._hoerer.append(hoerer)

        @callback
        def weg() -> None:
            if hoerer in self._hoerer:
                self._hoerer.remove(hoerer)
            if not self._hoerer:
                self._stoppen()

        return weg

    @callback
    def _stoppen(self) -> None:
        if self._abmelden:
            self._abmelden()
            self._abmelden = None
        if self._timer:
            self._timer()
            self._timer = None
        self._merk.clear()

    @callback
    def _geaendert(self) -> None:
        self._merk.clear()
        if self._timer:
            return  # schon geplant – nimmt diese Änderung mit
        rest = PAUSE_S - (time.monotonic() - self._zuletzt)
        if rest > 0:
            self._timer = async_call_later(self._k.hass, rest, self._schreiben)
        else:
            self._schreiben()

    @callback
    def _schreiben(self, _jetzt: Any = None) -> None:
        self._timer = None
        self._merk.clear()  # neuer Tag, zurückgestellte Aufgaben: nie mit alten Werten schreiben
        for hoerer in list(self._hoerer):
            hoerer()
        self._zuletzt = time.monotonic()
