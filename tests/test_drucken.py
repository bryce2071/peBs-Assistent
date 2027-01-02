"""Drucken über IPP (ab 1.120.0) – mit einem erfundenen Drucker."""

import asyncio
import struct
from types import SimpleNamespace

import pytest

from custom_components.pebs_assistent import drucken

BILD = b"\xff\xd8\xff\xe0seite"
ZIEL = {"id": "e1", "name": "Musterdrucker", "host": "192.0.2.5", "port": 631, "pfad": "/ipp/print", "ssl": False,
        "pruefen": False}


def _antwort(status, *attribute):
    return struct.pack(">BBHI", 1, 1, status, 1) + b"\x01" + b"".join(drucken._attribut(*a) for a in attribute) + b"\x03"


class _Sitzung:
    def __init__(self, *antworten):
        self.antworten, self.gesendet = list(antworten), []

    def post(self, url, data, headers, timeout):
        self.gesendet.append((url, data))
        roh = self.antworten.pop(0)

        class R:
            status = 200

            async def __aenter__(self):
                return self

            async def __aexit__(self, *_a):
                return False

            async def read(self):
                return roh

        return R()


def _kann(*gruende, typ="image/jpeg"):
    return _antwort(0, (0x49, "document-format-supported", "image/urf"), (0x49, "", typ),
                    *[(0x44, "printer-state-reasons" if not i else "", g) for i, g in enumerate(gruende)])


def test_drucken(monkeypatch):
    monkeypatch.setattr(drucken, "PAUSE_S", 0.001)
    s = _Sitzung(_kann("marker-supply-low-warning"), _antwort(0x0507), _antwort(0, (0x21, "job-id", 7)))
    erg = asyncio.run(drucken.seite_drucken(s, ZIEL, BILD, titel="Übersicht", exemplare=99))
    assert erg == {"ok": True, "auftrag": 7} and len(s.gesendet) == 3
    url, roh = s.gesendet[-1]
    assert url == "http://192.0.2.5:631/ipp/print" and roh.endswith(b"\x03" + BILD)
    _status, a = drucken.antwort(roh)
    assert a["job-name"] == ["Übersicht"] and a["copies"] == [10] and a["print-color-mode"] == ["monochrome"]
    assert a["printer-uri"] == ["ipp://192.0.2.5:631/ipp/print"]


@pytest.mark.parametrize("antworten, text", [
    ([_kann("media-empty-error")], "kein Papier"), ([_kann(typ="image/pwg-raster")], "keine JPEG"),
    ([_kann(), _antwort(0x040A)], "0x040a"), ([b"x"], "unverständlich")])
def test_drucken_fehler(antworten, text):
    with pytest.raises(drucken.DruckFehler, match=text):
        asyncio.run(drucken.seite_drucken(_Sitzung(*antworten), ZIEL, BILD, titel=""))


def test_drucker_liste():
    e = [SimpleNamespace(entry_id="a", title="Muster", data={"host": "192.0.2.5", "port": 631, "base_path": "/ipp/print"}),
         SimpleNamespace(entry_id="b", title="Ohne Adresse", data={})]
    hass = SimpleNamespace(config_entries=SimpleNamespace(async_entries=lambda d: e if d == "ipp" else []))
    assert [(d["id"], d["pfad"], d["ssl"]) for d in drucken.drucker(hass)] == [("a", "/ipp/print", False)]
