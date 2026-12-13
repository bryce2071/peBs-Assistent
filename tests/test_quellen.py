"""Paperless und WebDAV auf HTTP-Ebene: Adressen, Kopfzeilen, Seiten der Listen, PROPFIND, Fehler."""

import sys

import pytest

import ha_attrappe


class FormData:
    def __init__(self):
        self.felder = []

    def add_field(self, name, wert, **kw):
        self.felder.append((name, wert, kw))


class BasicAuth:
    def __init__(self, user, pw):
        self.user, self.pw = user, pw


sys.modules["aiohttp"].FormData = FormData
sys.modules["aiohttp"].BasicAuth = BasicAuth


class Inhalt:
    def __init__(self, daten):
        self.daten = daten

    async def iter_chunked(self, n):
        yield self.daten


class Antwort:
    def __init__(self, status, text="", headers=None, roh=b""):
        self.status, self._text, self.headers = status, text, headers or {}
        self.content = Inhalt(roh)
        self.content_length = len(roh)

    async def text(self, errors="strict"):
        return self._text

    async def __aenter__(self):
        return self

    async def __aexit__(self, *a):
        return None


class Sitzung:
    def __init__(self, antworten):
        self.antworten = antworten
        self.aufrufe = []

    def request(self, methode, url, **kw):
        self.aufrufe.append((methode, str(url), kw))
        return self.antworten.pop(0)

    def get(self, url, **kw):
        return self.request("GET", url, **kw)


def paperless(antworten):
    from custom_components.pebs_assistent import quellen

    pl = quellen.Paperless(ha_attrappe.FakeHass("/tmp"), {"url": "http://pl:8000", "token": "T", "ssl": True})
    pl.session = Sitzung(antworten)
    return pl


def webdav(antworten, url="https://nas:5006"):
    from custom_components.pebs_assistent import quellen

    wd = quellen.WebDav(ha_attrappe.FakeHass("/tmp"), {"url": url, "user": "u", "pw": "p", "ssl": True})
    wd.session = Sitzung(antworten)
    return wd


@pytest.mark.asyncio
async def test_paperless_namen_mit_seiten_und_anlegen():
    pl = paperless([
        Antwort(200, '{"count": 3, "next": "http://anders:9/api/tags/?page=2&page_size=500", "results": '
                     '[{"id": 1, "name": "A"}, {"id": 2, "name": "B"}]}'),
        Antwort(200, '{"count": 3, "next": null, "results": [{"id": 3, "name": "C"}]}'),
        Antwort(201, '{"id": 9, "name": "Neu"}'),
        Antwort(400, '{"name": ["exists"]}'),
        Antwort(200, '{"next": null, "results": [{"id": 4, "name": "doppelt"}]}'),
    ])
    assert await pl.namen("tags") == {"A": 1, "B": 2, "C": 3}
    methode, url, kw = pl.session.aufrufe[1]
    assert url == "http://pl:8000/api/tags/" and kw["params"]["page"] == "2"  # eigene Adresse, nicht „anders“
    assert kw["headers"]["Authorization"] == "Token T"
    assert await pl.anlegen("tags", "Neu", auto=False) == 9
    assert pl.session.aufrufe[2][2]["json"]["matching_algorithm"] == 0
    assert await pl.anlegen("correspondents", "Doppelt", auto=True) == 4


@pytest.mark.asyncio
async def test_paperless_liste_und_uebersicht():
    pl = paperless([
        Antwort(200, '{"count": 3, "next": "http://pl:8000/api/documents/?page=2", "results": '
                     '[{"id": 5, "title": "A"}, {"id": 7, "title": "B"}, {"title": "ohne Kennung"}]}'),
        Antwort(404, '{"detail": "Invalid page."}'),
        Antwort(200, '{"count": 3, "results": [{"id": 5}]}'),
        Antwort(200, '{"count": 2, "next": null, "results": [{"id": 3, "name": "Stadtwerke Musterstadt", '
                     '"document_count": 12}, {"id": 4, "name": "Ohne Zahl"}]}'),
        Antwort(400, '{"correspondent__isnull": ["Unsinn"]}'),
    ])
    gesamt, docs = await pl.liste(filter={"correspondent__isnull": "1"}, seite=1, anzahl=500)
    assert gesamt == 3 and [d["id"] for d in docs] == [5, 7]
    params = pl.session.aufrufe[0][2]["params"]
    assert params["page_size"] == 100 and params["ordering"] == "id" and params["correspondent__isnull"] == "1"
    assert "original_file_name" in params["fields"] and "content" in params["fields"]
    assert await pl.liste(filter={"correspondent__isnull": "1"}, seite=9) == (3, [])  # Seite hinter dem Ende
    assert pl.session.aufrufe[2][2]["params"]["page"] == 1
    assert await pl.uebersicht("correspondents") == [{"name": "Stadtwerke Musterstadt", "id": 3, "anzahl": 12},
                                                      {"name": "Ohne Zahl", "id": 4, "anzahl": 0}]
    with pytest.raises(Exception, match="lehnt die Liste ab"):
        await pl.liste(filter={"correspondent__isnull": "x"})


@pytest.mark.asyncio
async def test_paperless_senden_und_verarbeitung():
    pl = paperless([Antwort(200, '"0c9e8f5a-1234"'), Antwort(200, '[{"task_id": "0c9e8f5a-1234", "status": '
                                                                  '"SUCCESS", "related_document": "77"}]'),
                    Antwort(401, "nope")])
    assert await pl.senden(b"%PDF", "a.pdf", "application/pdf", "Titel", [3, 4]) == "0c9e8f5a-1234"
    _m, url, kw = pl.session.aufrufe[0]
    assert url.endswith("/api/documents/post_document/")
    felder = [(n, w) for n, w, _ in kw["data"].felder]
    assert ("title", "Titel") in felder and ("tags", "3") in felder and ("tags", "4") in felder
    stand = await pl.verarbeitung("0c9e8f5a-1234")
    assert stand["related_document"] == "77" and pl.session.aufrufe[1][2]["params"] == {"task_id": "0c9e8f5a-1234"}
    from custom_components.pebs_assistent.quellen import QuellenFehler
    with pytest.raises(QuellenFehler, match="Token"):
        await pl.dokument(1)


@pytest.mark.asyncio
async def test_paperless_datum_rueckfall_und_laden():
    pl = paperless([Antwort(400, '{"created": ["bad"]}'), Antwort(200, "{}"),
                    Antwort(200, "", {"Content-Type": "application/pdf", "Content-Disposition":
                                      'attachment; filename="Rechnung.pdf"'}, b"%PDF-1.7")])
    await pl.datum_setzen(5, "2026-12-01")
    assert pl.session.aufrufe[1][2]["json"] == {"created_date": "2026-12-01"}
    inhalt, typ, name = await pl.laden(5)
    assert inhalt == b"%PDF-1.7" and typ == "application/pdf" and name == "Rechnung.pdf"


PROPFIND = """<?xml version="1.0" encoding="utf-8"?>
<d:multistatus xmlns:d="DAV:">
 <d:response><d:href>/home/Drive/</d:href><d:propstat><d:prop><d:resourcetype><d:collection/></d:resourcetype></d:prop></d:propstat></d:response>
 <d:response><d:href>/home/Drive/HA%20Dokumentenimport/</d:href><d:propstat><d:prop><d:resourcetype><d:collection/></d:resourcetype></d:prop></d:propstat></d:response>
 <d:response><d:href>https://nas:5006/home/Drive/Haus/</d:href><d:propstat><d:prop><d:resourcetype><d:collection/></d:resourcetype></d:prop></d:propstat></d:response>
 <d:response><d:href>/home/Drive/%23recycle/</d:href><d:propstat><d:prop><d:resourcetype><d:collection/></d:resourcetype></d:prop></d:propstat></d:response>
 <d:response><d:href>/home/Drive/R%C3%BCckmeldung%20%E2%80%93%20Bank.pdf</d:href><d:propstat><d:prop><d:resourcetype/><d:getcontentlength>12</d:getcontentlength></d:prop></d:propstat></d:response>
</d:multistatus>"""
LEER = """<?xml version="1.0"?><d:multistatus xmlns:d="DAV:"><d:response><d:href>/home/Drive/Haus/</d:href><d:propstat><d:prop><d:resourcetype><d:collection/></d:resourcetype></d:prop></d:propstat></d:response></d:multistatus>"""


@pytest.mark.asyncio
async def test_webdav_liste_baum_und_adressen():
    wd = webdav([Antwort(207, PROPFIND), Antwort(207, PROPFIND), Antwort(207, LEER)])
    eintraege = await wd.eintraege("/home/Drive")
    namen = {e["name"]: e["ordner"] for e in eintraege}
    assert namen["Rückmeldung – Bank.pdf"] is False and namen["Haus"] is True
    methode, url, kw = wd.session.aufrufe[0]
    assert methode == "PROPFIND" and url == "https://nas:5006/home/Drive/" and kw["headers"]["Depth"] == "1"
    baum, gekuerzt = await wd.ordner_baum("/home/Drive", 2, 100, ["/home/Drive/HA Dokumentenimport"])
    assert baum == ["/home/Drive/Haus"] and not gekuerzt  # Import-Ordner und #recycle fehlen


@pytest.mark.asyncio
async def test_webdav_anlegen_hochladen_verschieben():
    wd = webdav([
        Antwort(404), Antwort(207, LEER), Antwort(207, LEER), Antwort(404), Antwort(201), Antwort(404),
        Antwort(201),  # ordner_anlegen: ganz → /home → /home/Drive → /home/Drive/HA Dokumentenimport → MKCOL
        Antwort(201),  # PUT
        Antwort(201), Antwort(412),  # MOVE ok, MOVE Ziel existiert
    ], url="https://nas:5006/webdav")
    neu = await wd.ordner_anlegen("/home/Drive/HA Dokumentenimport/Neu")
    assert neu == ["/home/Drive/HA Dokumentenimport", "/home/Drive/HA Dokumentenimport/Neu"]
    mkcol = [a for a in wd.session.aufrufe if a[0] == "MKCOL"]
    assert mkcol[0][1] == "https://nas:5006/webdav/home/Drive/HA%20Dokumentenimport/"
    await wd.hochladen("/home/Drive/HA Dokumentenimport/Brief ä.pdf", b"x", "application/pdf")
    assert wd.session.aufrufe[-1][1] == "https://nas:5006/webdav/home/Drive/HA%20Dokumentenimport/Brief%20%C3%A4.pdf"
    await wd.verschieben("/home/Drive/a.pdf", "/home/Drive/Haus/b – c.pdf")
    kopf = wd.session.aufrufe[-1][2]["headers"]
    assert kopf["Destination"] == "https://nas:5006/webdav/home/Drive/Haus/b%20%E2%80%93%20c.pdf"
    assert kopf["Overwrite"] == "F"
    from custom_components.pebs_assistent.quellen import ZielExistiert
    with pytest.raises(ZielExistiert):
        await wd.verschieben("/home/Drive/a.pdf", "/home/Drive/Haus/b.pdf")


@pytest.mark.asyncio
async def test_paperless_suche_neu_mit_zeitzonen():
    from datetime import datetime
    from zoneinfo import ZoneInfo

    pl = paperless([
        Antwort(200, '{"results": [{"id": 5, "added": "2026-12-07T12:36:00Z"}]}'),  # 13:36 Berlin
        Antwort(200, '{"results": [{"id": 6, "added": "2026-12-07T13:00:00+01:00"}]}'),
        Antwort(200, '{"results": []}'),
        Antwort(200, '{"count": 9, "results": [{"id": 1}, {"id": 2}, {"id": 3}, {"id": 4}, {"id": 5}]}'),
        Antwort(200, '{"results": [{"id": 7}]}'),
    ])
    seit = datetime(2026, 12, 7, 13, 30, tzinfo=ZoneInfo("Europe/Berlin"))
    assert await pl.suche_neu("a.txt", "A", seit) == 5
    assert await pl.suche_neu("a.txt", "", seit) is None  # zu alt
    assert await pl.suche_neu("", "A", seit) is None
    assert await pl.suche_pruefsumme("sha", "md5") == 7  # erste Suche liefert „alles“ → nicht raten
