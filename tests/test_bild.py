"""Fremde Bilder für die gemeinsame Ansicht (ab 1.122.0) – nur https, nur Bilder, nie aus dem eigenen Netz."""

import asyncio
from types import SimpleNamespace

import pytest
from conftest import einrichten

from custom_components import pebs_assistent
from custom_components.pebs_assistent import bild


class _Sitzung:
    def __init__(self, *antworten):
        self.antworten, self.geholt = list(antworten), []

    def get(self, url, headers, allow_redirects, timeout):
        assert allow_redirects is False
        self.geholt.append(url)
        status, kopf, inhalt = self.antworten.pop(0)

        class R:
            content = SimpleNamespace()

            async def __aenter__(self):
                return self

            async def __aexit__(self, *_a):
                return False

        async def stuecke(_n):
            yield inhalt

        r = R()
        r.status, r.headers, r.content.iter_chunked = status, kopf, stuecke
        return r


async def _aussen(name):
    return name.endswith("example.org")


def _holen(s, url):
    return asyncio.run(bild.holen(s, url, _aussen))


def test_bild_holen_mit_weiterleitung():
    s = _Sitzung((302, {"Location": "/neu.jpg"}, b""), (200, {"Content-Type": "image/jpeg; x=1"}, b"bild"))
    assert _holen(s, "https://bilder.example.org/alt.jpg") == (b"bild", "image/jpeg")
    assert s.geholt[-1] == "https://bilder.example.org/neu.jpg"


def test_bild_logo_als_svg():
    """Ab 1.124.0: Vereinslogos kommen oft als SVG; eine Webseite statt eines Bildes bleibt abgelehnt."""
    s = _Sitzung((200, {"Content-Type": "image/svg+xml"}, b"<svg/>"), (200, {"Content-Type": "text/html"}, b"<html>"))
    assert _holen(s, "https://bilder.example.org/logo.svg") == (b"<svg/>", "image/svg+xml")
    with pytest.raises(bild.BildFehler):
        _holen(s, "https://bilder.example.org/logo.svg")


@pytest.mark.parametrize("url", ["http://bilder.example.org/a.jpg", "https://192.168.1.5/a.jpg", "https://nas.local/a",
                                 "https://a:b@bilder.example.org/a.jpg", "https://bilder.example.org:8443/a.jpg",
                                 "file:///etc/passwd", "https://[kaputt"])
def test_bild_adresse_abgelehnt(url):
    s = _Sitzung()
    with pytest.raises(bild.BildFehler):
        _holen(s, url)
    assert not s.geholt


def test_bild_weiterleitung_ins_eigene_netz():
    s = _Sitzung((301, {"Location": "https://192.168.1.5/geheim.png"}, b""))
    with pytest.raises(bild.BildFehler):
        _holen(s, "https://bilder.example.org/a.jpg")
    assert len(s.geholt) == 1


def test_bild_nur_bilder(monkeypatch):
    with pytest.raises(bild.BildFehler, match="kein Bild"):
        _holen(_Sitzung((200, {"Content-Type": "text/html"}, b"<html>")), "https://bilder.example.org/a")
    monkeypatch.setattr(bild, "MAX_BYTES", 3)
    with pytest.raises(bild.BildFehler, match="zu groß"):
        _holen(_Sitzung((200, {"Content-Type": "image/png"}, b"1234")), "https://bilder.example.org/a.png")


async def test_bild_ansicht(hass, paperless, webdav, monkeypatch):
    await einrichten(hass, paperless, webdav)
    monkeypatch.setattr(pebs_assistent, "oeffentliche_adresse", lambda name: name.endswith("example.org"))
    ansicht = pebs_assistent.BildAnsicht(hass)
    ansicht._sitzung = _Sitzung((200, {"Content-Type": "image/png"}, b"bild"))

    class Anfrage(dict):
        async def json(self):
            return self["inhalt"]

    wer = SimpleNamespace(is_admin=True)
    r = await ansicht.post(Anfrage(hass_user=wer, inhalt={"url": "https://bilder.example.org/a.png"}))
    assert r.kwargs["body"] == b"bild" and r.kwargs["content_type"] == "image/png"
    assert (await ansicht.post(Anfrage(hass_user=wer, inhalt={"url": "https://nas.local/a.png"}))).kwargs["status"] == 502
    assert (await ansicht.post(Anfrage(hass_user=wer, inhalt=[]))).kwargs["status"] == 400
