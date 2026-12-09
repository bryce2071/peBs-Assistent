"""Einrichtung und Optionen: Paperless und Synology Drive, Ablage, Tags, Zugriff und der Sofort-Start der Aufgabe."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry, ConfigEntryState, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import selector

from . import logik
from .const import (
    CONF_ABLAGE_WURZEL,
    CONF_BEZAHLT_TAG,
    CONF_EINSORTIEREN,
    CONF_ERLEDIGEN_TAG,
    CONF_IMPORT_ORDNER,
    CONF_IMPORT_TAG,
    CONF_NUR_ADMINS,
    CONF_PAPERLESS,
    CONF_PLAN,
    CONF_UMBENENNEN,
    CONF_WEBDAV,
    DOMAIN,
    EINSORTIEREN_ARTEN,
    FELD_ROUTINE,
    FELD_TOKEN,
    FELD_TOKEN_ENTFERNEN,
    KEIN,
    NAME,
    PAPERLESS_DOMAIN,
    ROUTINEN_SEITE,
    STANDARD,
    WEBDAV_DOMAIN,
)
from .kern import StartDaten, async_start_daten_lesen, async_start_daten_schreiben
from .quellen import Paperless, QuellenFehler, WebDav, paperless_zugang, webdav_zugang

ALLGEMEIN = (CONF_PAPERLESS, CONF_WEBDAV, CONF_IMPORT_ORDNER, CONF_ABLAGE_WURZEL, CONF_EINSORTIEREN, CONF_UMBENENNEN,
             CONF_IMPORT_TAG, CONF_ERLEDIGEN_TAG, CONF_BEZAHLT_TAG, CONF_NUR_ADMINS)
_TEXT = selector.TextSelector()
_GEHEIM = selector.TextSelector(selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD))


def _eintraege(hass: HomeAssistant, domain: str, mit_kein: bool) -> list[selector.SelectOptionDict]:
    optionen = [selector.SelectOptionDict(value=e.entry_id, label=e.title or domain)
                for e in hass.config_entries.async_entries(domain)]
    aus = [selector.SelectOptionDict(value="", label="automatisch"), *optionen]
    if mit_kein:
        aus.append(selector.SelectOptionDict(value=KEIN, label="nicht verwenden"))
    return aus


def _schema(hass: HomeAssistant, werte: dict[str, Any]) -> vol.Schema:
    s: dict[Any, Any] = {}
    for f in ALLGEMEIN:
        standard = werte.get(f, STANDARD.get(f))
        if f in (CONF_PAPERLESS, CONF_WEBDAV):
            domain = PAPERLESS_DOMAIN if f == CONF_PAPERLESS else WEBDAV_DOMAIN
            sel: Any = selector.SelectSelector(selector.SelectSelectorConfig(
                options=_eintraege(hass, domain, f == CONF_WEBDAV), mode=selector.SelectSelectorMode.DROPDOWN))
        elif f == CONF_EINSORTIEREN:
            sel = selector.SelectSelector(selector.SelectSelectorConfig(
                options=list(EINSORTIEREN_ARTEN), translation_key="einsortieren",
                mode=selector.SelectSelectorMode.LIST))
        elif f in (CONF_UMBENENNEN, CONF_NUR_ADMINS):
            sel = selector.BooleanSelector()
        else:
            sel = _TEXT
        s[vol.Optional(f, default=standard if standard is not None else "")] = sel
    return vol.Schema(s)


def _bereinigen(eingabe: dict[str, Any], alt: dict[str, Any]) -> tuple[dict[str, Any], dict[str, str]]:
    aus = dict(alt)
    fehler: dict[str, str] = {}
    for f in ALLGEMEIN:
        wert = eingabe.get(f, alt.get(f, STANDARD.get(f)))
        if f in (CONF_UMBENENNEN, CONF_NUR_ADMINS):
            aus[f] = bool(wert)
        elif f in (CONF_IMPORT_ORDNER, CONF_ABLAGE_WURZEL):
            pfad = logik.wurzel_sauber(wert)
            if pfad is None or pfad == "/":
                fehler[f] = "ordner_ungueltig"
            aus[f] = pfad or ""
        elif f == CONF_EINSORTIEREN:
            aus[f] = wert if wert in EINSORTIEREN_ARTEN else STANDARD[f]
        else:
            aus[f] = str(wert or "").strip()
    return aus, fehler


async def _verbindung(hass: HomeAssistant, werte: dict[str, Any]) -> dict[str, str]:
    """Zugänge prüfen – ohne Ordner aufzulisten (nur, ob der Ablage-Ordner selbst da ist)."""
    fehler: dict[str, str] = {}
    zugang = paperless_zugang(hass, werte.get(CONF_PAPERLESS) or None)
    if zugang is None:
        fehler[CONF_PAPERLESS] = "paperless_fehlt"
    else:
        try:
            await Paperless(hass, zugang).pruefen()
        except QuellenFehler:
            fehler[CONF_PAPERLESS] = "paperless_fehler"
    if werte.get(CONF_WEBDAV) != KEIN:
        zugang = webdav_zugang(hass, werte.get(CONF_WEBDAV) or None)
        if zugang is None:
            fehler[CONF_WEBDAV] = "webdav_fehlt"
        else:
            try:
                if not await WebDav(hass, zugang).existiert(werte[CONF_ABLAGE_WURZEL]):
                    fehler[CONF_ABLAGE_WURZEL] = "ordner_fehlt"
            except QuellenFehler:
                fehler[CONF_WEBDAV] = "webdav_fehler"
    return fehler


def _sofort_schema(werte: dict[str, Any], mit_entfernen: bool) -> vol.Schema:
    s: dict[Any, Any] = {
        vol.Optional(FELD_ROUTINE, description={"suggested_value": werte.get(FELD_ROUTINE, "")}): _TEXT,
        vol.Optional(FELD_TOKEN): _GEHEIM,
    }
    if mit_entfernen:
        s[vol.Optional(FELD_TOKEN_ENTFERNEN, default=False)] = selector.BooleanSelector()
    s[vol.Optional(CONF_PLAN, description={"suggested_value": werte.get(CONF_PLAN, STANDARD[CONF_PLAN])})] = _TEXT
    return vol.Schema(s)


def _sofort_pruefen(eingabe: dict[str, Any]) -> tuple[str, str, str, dict[str, str]]:
    """Adresse ("" = unverändert), Token ("" = keiner), Uhrzeiten und Fehler je Feld."""
    fehler: dict[str, str] = {}
    routine = logik.routine_eingabe(eingabe.get(FELD_ROUTINE))
    if routine is None:
        fehler[FELD_ROUTINE] = "routine_ungueltig"
    roh = str(eingabe.get(FELD_TOKEN) or "").strip()
    token = logik.token_sauber(roh) or ""
    if roh and not token:
        fehler[FELD_TOKEN] = "token_ungueltig"
    plan = logik.plan_liste(eingabe.get(CONF_PLAN))
    if plan is None:
        fehler[CONF_PLAN] = "plan_ungueltig"
    return routine or "", token, ", ".join(plan or []), fehler


def _token_stand(start: StartDaten) -> str:
    if not start.token:
        return "noch keiner hinterlegt"
    seit = start.gesetzt[:10]
    return f"hinterlegt seit {seit[8:10]}.{seit[5:7]}.{seit[:4]}" if len(seit) == 10 else "hinterlegt"


class AssistentConfigFlow(ConfigFlow, domain=DOMAIN):
    """Einrichtung: erst Paperless/Drive/Ablage, dann (optional) der Sofort-Start der Claude-Aufgabe."""

    VERSION = 1

    def __init__(self) -> None:
        self._daten: dict[str, Any] = {}

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if self._async_current_entries():
            return self.async_abort(reason="single_instance_allowed")
        if not self.hass.config_entries.async_entries(PAPERLESS_DOMAIN):
            return self.async_abort(reason="paperless_fehlt")
        werte = dict(STANDARD)
        fehler: dict[str, str] = {}
        if user_input is not None:
            werte, fehler = _bereinigen(user_input, werte)
            if not fehler:
                fehler = await _verbindung(self.hass, werte)
            if not fehler:
                self._daten = werte
                return await self.async_step_sofort()
        return self.async_show_form(step_id="user", data_schema=_schema(self.hass, werte), errors=fehler)

    async def async_step_sofort(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        start = await async_start_daten_lesen(self.hass)
        fehler: dict[str, str] = {}
        werte = {FELD_ROUTINE: start.url, CONF_PLAN: STANDARD[CONF_PLAN]}
        if user_input is not None:
            routine, token, plan, fehler = _sofort_pruefen(user_input)
            werte.update({k: v for k, v in user_input.items() if k in (FELD_ROUTINE, CONF_PLAN)})
            if not fehler:
                neu = start.geaendert(token=token or None, url=routine or None)
                if neu != start:
                    await async_start_daten_schreiben(self.hass, neu)
                return self.async_create_entry(title=NAME, data={}, options={**self._daten, CONF_PLAN: plan})
        return self.async_show_form(step_id="sofort", data_schema=_sofort_schema(werte, False), errors=fehler,
                                    description_placeholders={"routinen": ROUTINEN_SEITE,
                                                              "token": _token_stand(start)})

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return AssistentOptionsFlow()


class AssistentOptionsFlow(OptionsFlow):
    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return self.async_show_menu(step_id="init", menu_options=["allgemein", "sofort"])

    async def async_step_allgemein(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        alt = {**STANDARD, **(self.config_entry.options or {})}
        fehler: dict[str, str] = {}
        werte = alt
        if user_input is not None:
            werte, fehler = _bereinigen(user_input, alt)
            if not fehler:
                fehler = await _verbindung(self.hass, werte)
            if not fehler:
                return self.async_create_entry(data=werte)
        return self.async_show_form(step_id="allgemein", data_schema=_schema(self.hass, werte), errors=fehler)

    async def async_step_sofort(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        alt = {**STANDARD, **(self.config_entry.options or {})}
        geladen = self.config_entry.state is ConfigEntryState.LOADED
        start = self.config_entry.runtime_data.start if geladen else await async_start_daten_lesen(self.hass)
        fehler: dict[str, str] = {}
        werte = {FELD_ROUTINE: start.url, CONF_PLAN: alt.get(CONF_PLAN)}
        if user_input is not None:
            routine, token, plan, fehler = _sofort_pruefen(user_input)
            if not fehler:
                entfernen = bool(user_input.get(FELD_TOKEN_ENTFERNEN))
                if routine or token or entfernen:
                    if geladen:
                        await self.config_entry.runtime_data.async_start_daten_aendern(
                            token=token or None, url=routine or None, token_entfernen=entfernen)
                    else:
                        neu = start.geaendert(token=token or None, url=routine or None, token_entfernen=entfernen)
                        if neu != start:
                            await async_start_daten_schreiben(self.hass, neu)
                return self.async_create_entry(data={**alt, CONF_PLAN: plan})
        return self.async_show_form(step_id="sofort", data_schema=_sofort_schema(werte, True), errors=fehler,
                                    description_placeholders={"routinen": ROUTINEN_SEITE,
                                                              "token": _token_stand(start)})
