"""Einrichtung und Optionen: Zugänge prüfen, Ordner prüfen, Token und Aufgabe speichern."""

import os

import pytest

import ha_attrappe
from conftest import ROUTINE, TOKEN, einrichten
from custom_components.pebs_assistent import config_flow


class OkPaperless:
    def __init__(self, hass, zugang):
        pass

    async def pruefen(self):
        return {"ok": True}


class KaputtPaperless(OkPaperless):
    async def pruefen(self):
        raise config_flow.QuellenFehler("nein")


class OkWebDav:
    vorhanden = {"/home/Drive"}

    def __init__(self, hass, zugang):
        pass

    async def existiert(self, pfad):
        return pfad in self.vorhanden


def flow(hass, klasse=config_flow.AssistentConfigFlow):
    f = klasse()
    f.hass = hass
    return f


EINGABE = {"paperless_eintrag": "", "webdav_eintrag": "", "import_ordner": "/home/Drive/HA Dokumentenimport",
           "ablage_wurzel": "/home/Drive", "einsortieren": "aus", "umbenennen": True, "import_tag": "HA-Import",
           "erledigen_tag": "Zu erledigen", "nur_admins": True}


@pytest.mark.asyncio
async def test_einrichtung_mit_token(hass, monkeypatch):
    monkeypatch.setattr(config_flow, "Paperless", OkPaperless)
    monkeypatch.setattr(config_flow, "WebDav", OkWebDav)
    f = flow(hass)
    erg = await f.async_step_user()
    assert erg["type"] == "form" and erg["step_id"] == "user"
    erg = await f.async_step_user(dict(EINGABE))
    assert erg["type"] == "form" and erg["step_id"] == "sofort"
    erg = await f.async_step_sofort({"routine": ROUTINE, "token": "falsch", "plan": "06:33, 19:33"})
    assert erg["errors"] == {"token": "token_ungueltig"}
    erg = await f.async_step_sofort({"routine": ROUTINE, "token": TOKEN, "plan": "19:33, 6:33"})
    assert erg["type"] == "create_entry" and erg["options"]["plan"] == "06:33, 19:33"
    assert erg["options"]["einsortieren"] == "aus" and erg["options"]["ablage_wurzel"] == "/home/Drive"
    assert TOKEN not in str(erg)  # Token steht nur in sofort.json
    pfad = hass.config.path("pebs_assistent", "sofort.json")
    assert os.stat(pfad).st_mode & 0o777 == 0o600 and TOKEN in open(pfad).read()


@pytest.mark.asyncio
async def test_einrichtung_fehler(hass, monkeypatch):
    monkeypatch.setattr(config_flow, "Paperless", KaputtPaperless)
    monkeypatch.setattr(config_flow, "WebDav", OkWebDav)
    f = flow(hass)
    erg = await f.async_step_user({**EINGABE, "ablage_wurzel": "/home/../etc"})
    assert erg["errors"] == {"ablage_wurzel": "ordner_ungueltig"}
    erg = await f.async_step_user(dict(EINGABE))
    assert erg["errors"] == {"paperless_eintrag": "paperless_fehler"}
    monkeypatch.setattr(config_flow, "Paperless", OkPaperless)
    erg = await f.async_step_user({**EINGABE, "ablage_wurzel": "/home/Gibtsnicht"})
    assert erg["errors"] == {"ablage_wurzel": "ordner_fehlt"}
    erg = await f.async_step_user({**EINGABE, "webdav_eintrag": "keiner", "ablage_wurzel": "/home/Gibtsnicht"})
    assert erg["step_id"] == "sofort"  # ohne WebDAV wird der Ordner nicht geprüft


@pytest.mark.asyncio
async def test_ohne_paperless_abbruch(tmp_path):
    hass = ha_attrappe.FakeHass(str(tmp_path))
    erg = await flow(hass).async_step_user()
    assert erg == {"type": "abort", "reason": "paperless_fehlt"}


@pytest.mark.asyncio
async def test_optionen_token_ueber_geladenen_eintrag(hass, paperless, webdav, monkeypatch):
    monkeypatch.setattr(config_flow, "Paperless", OkPaperless)
    monkeypatch.setattr(config_flow, "WebDav", OkWebDav)
    kern = await einrichten(hass, paperless, webdav)
    f = config_flow.AssistentOptionsFlow()
    f.hass = hass
    f.config_entry = kern.entry
    assert (await f.async_step_init())["menu_options"] == ["allgemein", "sofort"]
    erg = await f.async_step_sofort({"routine": f"https://claude.ai/code/routines/{ROUTINE}", "token": TOKEN,
                                     "plan": "07:00"})
    assert erg["type"] == "create_entry" and erg["data"]["plan"] == "07:00"
    assert kern.start.aktiv and kern.start.url.endswith(f"{ROUTINE}/fire")
    erg = await f.async_step_sofort({"token_entfernen": True, "plan": "07:00"})
    assert not kern.start.token
    erg = await f.async_step_allgemein({**EINGABE, "einsortieren": "automatisch"})
    assert erg["type"] == "create_entry" and erg["data"]["einsortieren"] == "automatisch"
