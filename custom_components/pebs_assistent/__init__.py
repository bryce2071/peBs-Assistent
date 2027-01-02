"""peBs Assistent – Dokumente hochladen, in Synology Drive und Paperless-ngx ablegen und von einer geplanten
Claude-Aufgabe auswerten lassen: Was ist es, was steht drin, muss oder sollte ich etwas tun – und bis wann?

Hochladen in der Karte ``custom:pebs-assistent-karte`` (wird automatisch auf allen Dashboards geladen). Es
werden keine eigenen Zugangsdaten gespeichert: Paperless und Synology Drive laufen über die Zugänge der Integrationen
Paperless-ngx und WebDAV. Die Auswertung schreibt eine geplante Claude-Aufgabe über die Dienste zurück
(``offene_dokumente`` → ``auswertung_speichern`` → ``lauf``); ein API-Token startet sie direkt nach dem Hochladen.
Rückfragen zu einem Dokument stellt die Karte über ``auftrag``, Fragen zu Einträgen anderer peBs-Karten (Knopf
„Claude fragen“, z. B. zu einer Buchung) kommen über ``frage`` und werden wie Rückfragen beantwortet; die Aufgabe holt sie mit ``offene_auftraege``, sucht bei
Bedarf mit ``kontoauszug_suchen`` (peBs Kontoauszüge) oder ``paperless_suchen`` (nur lesen) und antwortet mit
``auftrag_speichern``. Jede Rechnung wird nach jedem Import in peBs Kontoauszüge mit den Buchungen abgeglichen
(``zahlung`` bestätigt, verwirft oder löst eine Zuordnung). Andere
peBs-Integrationen (z. B. peBs Versicherungen & Verträge) lassen ihre Rückfragen von derselben Aufgabe beantworten:
``claude_status`` (Sofort-Start möglich, Plan, Lauf unterwegs) und ``claude_starten`` (Aufgabe für sie starten).
Zum Aufräumen in Paperless (etwa ein Befund aus peBs Paperless-Ordnung, an Claude weitergegeben):
``paperless_liste`` (Dokumente ohne Korrespondent, Dokumenttyp oder Tags, nur lesen) und ``paperless_aendern``
(Korrespondent bzw. Dokumenttyp setzen oder entfernen) – nur für Administratoren, nicht Teil der geplanten Aufgabe.

E-Mail-Postfach: alle eingehenden Mails (Zugang einer IMAP-Integration, nur lesend) – Liste im Reiter „E-Mails“
(Websocket ``mails``, ``mail_text``), Auswertung durch dieselbe Claude-Aufgabe, Zuordnen und Ablegen über den Dienst
``mail``, Abruf über ``mails_abrufen``. Dexcom (peBs Medikamente) bekommt seine Mails direkt und liest über
``postfach_lesen``.

Paperless-Eingang: Dokumente, die ohne den Assistenten in Paperless ankommen (ohne den Import-Tag), übernimmt er alle
2 Minuten in seine Liste und lässt sie auswerten; die Auswertung trägt er wie bei eigenen Uploads in Paperless ein.
Übersprungene holt die Karte mit ``paperless_uebernehmen``.

E-Rezepte: Rezeptliste mit Ablaufdatum – aus der Auswertung (Feld ``rezepte``, Screenshot der E-Rezept-App oder
Rezeptausdruck), aus dem Teilen-Menü der Home-Assistant-App (Ereignis ``mobile_app.share``, ohne Zugangscode) und von
Hand über ``rezept``; „Rezept einlösen“-Aufgaben und Rezepte haken sich gegenseitig ab.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import aiohttp
import voluptuous as vol
from aiohttp import web
from homeassistant.components import frontend, websocket_api
from homeassistant.components.http import HomeAssistantView, StaticPathConfig
from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, ServiceCall, ServiceResponse, SupportsResponse, callback
from homeassistant.exceptions import ServiceValidationError, Unauthorized
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_create_clientsession, async_get_clientsession
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.typing import ConfigType

from . import bild, dateien, drucken, logik
from .const import (
    BILD_URL,
    CONF_NUR_ADMINS,
    DATEI_URL,
    DRUCKEN_URL,
    BONZEILE_URL,
    PAPERLESS_DATEI_URL,
    DIENST_ABLEGEN,
    DIENST_ABSCHLIESSEN,
    DIENST_AUFGABE,
    DIENST_AUFTRAG,
    DIENST_AUFTRAG_SPEICHERN,
    DIENST_AUSWERTUNG,
    DIENST_CLAUDE_STARTEN,
    DIENST_CLAUDE_STATUS,
    DIENST_FRAGE,
    DIENST_EINSTELLUNGEN,
    DIENST_ENTFERNEN,
    DIENST_ORDNER_IMPORTIEREN,
    DIENST_IMPORTIEREN,
    DIENST_KONTOAUSZUG_SUCHEN,
    DIENST_KOSTEN_BELEGE,
    DIENST_LAUF,
    DIENST_MAIL,
    DIENST_MAILS_ABRUFEN,
    DIENST_NEU_AUSWERTEN,
    DIENST_OFFENE,
    DIENST_OFFENE_AUFTRAEGE,
    DIENST_ORDNER,
    DIENST_PAPERLESS_AENDERN,
    DIENST_PAPERLESS_LISTE,
    DIENST_PAPERLESS_SUCHEN,
    DIENST_BELEG_SUCHEN,
    DIENST_BONZEILE,
    DIENST_DOKUMENT_STAND,
    DIENST_DUBLETTE,
    DIENST_UEBERALL_LOESCHEN,
    DIENST_ALTBESTAND,
    DIENST_PDF_PASSWORT,
    DIENST_ENTSPERREN,
    DIENST_PAPERLESS_TITEL,
    DIENST_PAPERLESS_UEBERNEHMEN,
    DIENST_ABLESEN,
    DIENST_PERSON,
    DIENST_ASSISTENT_OFFEN,
    DIENST_FRAGEN_PRUEFEN,
    DIENST_ASSISTENT_ENTSCHEIDEN,
    DIENST_STEUER,
    DIENST_STEUER_NACHTRAGEN,
    DIENST_VERBUND_STATUS,
    DIENST_ZUSAMMENHANG,
    DIENST_CHAT_ARCHIV,
    DIENST_KORRIGIEREN,
    DIENST_VERTEILUNG,
    DIENST_WEITERLEITEN,
    DIENST_BELEG_STAND,
    DIENST_EINKAUF_BELEGE,
    DIENST_EINKAUF_NACHHOLEN,
    DIENST_LABOR_BELEGE,
    DIENST_LABOR_NACHHOLEN,
    DIENST_ORDNUNG_BEANTWORTEN,
    DIENST_ORDNUNG_DATEN,
    DIENST_PAPERLESS_AUFRAEUMEN,
    DIENST_PAPERLESS_AUFTRAG,
    DIENST_PAPERLESS_PRUEFEN,
    DIENST_PAPERLESS_ZUSAMMENFUEHREN,
    DIENST_WERTE_LESEN,
    DIENST_PFADE,
    DIENST_NAS_BERICHT,
    DIENST_NAS_BERICHTE,
    DIENST_POSTFACH_LESEN,
    DIENST_PRUEFEN,
    DIENST_REZEPT,
    DIENST_SCHLUESSEL_SETZEN,
    DIENST_SCHLUESSEL_VORBEREITEN,
    DIENST_SOFORT_TEST,
    DIENST_VERGLEICH,
    DIENST_ANWEISUNG,
    DIENST_WIEDERHOLEN,
    DIENST_ZAHLUNG,
    DIENST_ZAHLUNGEN_ABGLEICHEN,
    DOMAIN,
    HOCHLADEN_URL,
    KARTE_URL,
    ORDNUNG_KARTE_URL,
    MAIL_ORDNER,
    MAIL_SPEICHER,
    MAX_DATEI_BYTES,
    NAME,
    NUR_ADMIN,
    NUR_ANTWORT,
    ORDNER,
    SIGNAL_CHATS,
    SIGNAL_NEU,
    SPEICHER_SCHLUESSEL,
    SPEICHER_VERSION,
    STATIC_URL,
    VORSCHAU_URL,
    WS_ABO,
    WS_DATEN,
    WS_FRAGEN,
    WS_AEHNLICHE,
    WS_MAIL_TEXT,
    WS_ANWEISUNG,
    WS_ANZEIGE,
    WS_CHAT,
    WS_CHATS,
    WS_CHATS_ABO,
    WS_GIROCODE,
    WS_MAILS,
    WS_MAILS_GMAIL,
    WS_ORT,
)
from .kern import Dokumentenimport, sofort_pfad
from .mails import oeffentliche_adresse
from .quellen import QuellenFehler

PLATFORMS = [Platform.SENSOR, Platform.TODO, Platform.IMAGE]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
DIENSTE = (
    DIENST_OFFENE, DIENST_AUSWERTUNG, DIENST_LAUF, DIENST_AUFGABE, DIENST_NEU_AUSWERTEN, DIENST_ABLEGEN,
    DIENST_WIEDERHOLEN, DIENST_ORDNER_IMPORTIEREN, DIENST_ENTFERNEN, DIENST_EINSTELLUNGEN, DIENST_PRUEFEN, DIENST_SCHLUESSEL_VORBEREITEN,
    DIENST_SCHLUESSEL_SETZEN, DIENST_SOFORT_TEST, DIENST_IMPORTIEREN, DIENST_AUFTRAG, DIENST_OFFENE_AUFTRAEGE,
    DIENST_AUFTRAG_SPEICHERN, DIENST_PAPERLESS_SUCHEN, DIENST_KONTOAUSZUG_SUCHEN, DIENST_ZAHLUNGEN_ABGLEICHEN,
    DIENST_CLAUDE_STARTEN, DIENST_CLAUDE_STATUS, DIENST_FRAGE, DIENST_VERGLEICH, DIENST_ABSCHLIESSEN,
    DIENST_ORDNER, DIENST_ZAHLUNG, DIENST_MAILS_ABRUFEN, DIENST_MAIL, DIENST_POSTFACH_LESEN, DIENST_ANWEISUNG,
    DIENST_NAS_BERICHTE, DIENST_NAS_BERICHT, DIENST_PFADE, DIENST_PAPERLESS_LISTE, DIENST_PAPERLESS_AENDERN,
    DIENST_PAPERLESS_TITEL, DIENST_PAPERLESS_UEBERNEHMEN, DIENST_REZEPT, DIENST_PAPERLESS_AUFTRAG,
    DIENST_KOSTEN_BELEGE, DIENST_ABLESEN, DIENST_PERSON, DIENST_WERTE_LESEN, DIENST_EINKAUF_BELEGE, DIENST_EINKAUF_NACHHOLEN, DIENST_BELEG_SUCHEN,
    DIENST_BELEG_STAND,
    DIENST_DOKUMENT_STAND, DIENST_BONZEILE, DIENST_ORDNUNG_DATEN, DIENST_ORDNUNG_BEANTWORTEN,
    DIENST_PAPERLESS_PRUEFEN, DIENST_PAPERLESS_AUFRAEUMEN, DIENST_PAPERLESS_ZUSAMMENFUEHREN,
    DIENST_UEBERALL_LOESCHEN, DIENST_DUBLETTE, DIENST_LABOR_BELEGE, DIENST_LABOR_NACHHOLEN,
    DIENST_ALTBESTAND, DIENST_PDF_PASSWORT, DIENST_ENTSPERREN, DIENST_STEUER, DIENST_STEUER_NACHTRAGEN,
    DIENST_VERBUND_STATUS, DIENST_ZUSAMMENHANG, DIENST_VERTEILUNG, DIENST_WEITERLEITEN, DIENST_KORRIGIEREN,
    DIENST_CHAT_ARCHIV, DIENST_ASSISTENT_OFFEN, DIENST_ASSISTENT_ENTSCHEIDEN,
    DIENST_FRAGEN_PRUEFEN,
)
# Geprüft wird im Kern selbst (die Auswertung ist ein verschachteltes Objekt).
_DIENST_SCHEMA = vol.Schema({}, extra=vol.ALLOW_EXTRA)

type DokConfigEntry = ConfigEntry[Dokumentenimport]


def _geladen(hass: HomeAssistant) -> Dokumentenimport | None:
    for eintrag in hass.config_entries.async_entries(DOMAIN):
        if eintrag.state is ConfigEntryState.LOADED:
            return eintrag.runtime_data
    return None


def _darf(kern: Dokumentenimport, benutzer: Any) -> bool:
    """Dokumente können vertraulich sein: standardmäßig nur für Administratoren."""
    return not kern.opt.get(CONF_NUR_ADMINS) or bool(benutzer and benutzer.is_admin)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Dienste, Websocket-Befehle und Upload einmalig anmelden (sie greifen auf den geladenen Eintrag zu)."""

    async def _ausfuehren(call: ServiceCall) -> ServiceResponse:
        kern = _geladen(hass)
        if kern is None:
            raise ServiceValidationError(f"{NAME} ist nicht eingerichtet oder noch nicht geladen.")
        if call.context.user_id:
            benutzer = await hass.auth.async_get_user(call.context.user_id)
            if not _darf(kern, benutzer) or (call.service in NUR_ADMIN and not (benutzer and benutzer.is_admin)):
                raise Unauthorized(context=call.context)
        return await kern.async_dienst(call.service, dict(call.data))

    for name in DIENSTE:
        hass.services.async_register(
            DOMAIN, name, _ausfuehren, schema=_DIENST_SCHEMA,
            supports_response=SupportsResponse.ONLY if name in NUR_ANTWORT else SupportsResponse.OPTIONAL,
        )
    websocket_api.async_register_command(hass, ws_daten)
    websocket_api.async_register_command(hass, ws_abonnieren)
    websocket_api.async_register_command(hass, ws_ort)
    websocket_api.async_register_command(hass, ws_fragen)
    websocket_api.async_register_command(hass, ws_mails)
    websocket_api.async_register_command(hass, ws_mails_gmail)
    websocket_api.async_register_command(hass, ws_mail_text)
    websocket_api.async_register_command(hass, ws_aehnliche)
    websocket_api.async_register_command(hass, ws_anweisung)
    websocket_api.async_register_command(hass, ws_anzeige)
    websocket_api.async_register_command(hass, ws_girocode)
    websocket_api.async_register_command(hass, ws_chats)
    websocket_api.async_register_command(hass, ws_chat)
    websocket_api.async_register_command(hass, ws_chats_abonnieren)
    hass.http.register_view(HochladenAnsicht(hass))
    hass.http.register_view(DateiAnsicht(hass))
    hass.http.register_view(DruckenAnsicht(hass))
    hass.http.register_view(BildAnsicht(hass))
    hass.http.register_view(VorschauAnsicht(hass))
    hass.http.register_view(PaperlessAnsicht(hass))
    hass.http.register_view(BonzeileAnsicht(hass))
    return True


# ---------------------------------------------------------------- Websocket (für die Karte)


@websocket_api.websocket_command({vol.Required("type"): WS_DATEN})
@websocket_api.async_response
async def ws_daten(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    kern = _geladen(hass)
    if kern is None:
        connection.send_error(msg["id"], "nicht_geladen", f"{NAME} ist nicht eingerichtet oder noch nicht geladen.")
        return
    if not _darf(kern, connection.user):
        connection.send_error(msg["id"], websocket_api.ERR_UNAUTHORIZED,
                              "Dokumente – in den Einstellungen nur für Administratoren freigegeben.")
        return
    erg = await kern.ergebnis_geteilt()  # ab 1.104.1: in Stücken und einmal für alle, die gleichzeitig fragen
    # Ansicht je Benutzer: Standard von „Zu tun“ und bis wann er die Liste angesehen hat (Markierung „neu“)
    connection.send_result(msg["id"], {**erg, "anzeige": kern.anzeige_fuer(_benutzer_id(connection))})


def _benutzer_id(connection: Any) -> str:
    return str(getattr(getattr(connection, "user", None), "id", "") or "")


@websocket_api.websocket_command({vol.Required("type"): WS_ANZEIGE, vol.Optional("zu_tun"): str,
                                  vol.Optional("gesehen"): str})
@callback
def ws_anzeige(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Je Benutzer: Standardansicht von „Zu tun“ (zu_tun: frist | eingang) merken bzw. die Liste bis zu diesem Eingang
    als angesehen merken (gesehen, ISO-Zeitpunkt). Antwort: die Ansicht danach."""
    kern = _geladen(hass)
    if kern is None:
        connection.send_error(msg["id"], "nicht_geladen", f"{NAME} ist nicht eingerichtet oder noch nicht geladen.")
        return
    if not _darf(kern, connection.user):
        connection.send_error(msg["id"], websocket_api.ERR_UNAUTHORIZED, "Nur für Administratoren freigegeben.")
        return
    erg = kern.anzeige_setzen(_benutzer_id(connection), zu_tun=msg.get("zu_tun"), gesehen=msg.get("gesehen"))
    if not erg.get("ok"):
        connection.send_error(msg["id"], "ungueltig", erg.get("fehler") or "Ungültige Angabe.")
        return
    connection.send_result(msg["id"], {k: v for k, v in erg.items() if k != "ok"})


@websocket_api.websocket_command({vol.Required("type"): WS_ABO})
@callback
def ws_abonnieren(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Meldet der Karte jede Änderung (die Karte holt dann die Daten neu)."""

    @callback
    def neu() -> None:
        connection.send_message(websocket_api.event_message(msg["id"], {"neu": True}))

    connection.subscriptions[msg["id"]] = async_dispatcher_connect(hass, SIGNAL_NEU, neu)
    connection.send_result(msg["id"])


@websocket_api.websocket_command({vol.Required("type"): WS_ORT})
@websocket_api.async_response
async def ws_ort(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Wo steht die Karte des Assistenten (Dashboard-Pfad und Name)? Für den Sprung aus anderen peBs-Karten –
    „darf“ sagt, ob dieser Benutzer die Karte sehen darf."""
    kern = _geladen(hass)
    if kern is None:
        connection.send_error(msg["id"], "nicht_geladen", f"{NAME} ist nicht eingerichtet oder noch nicht geladen.")
        return
    ort = await kern.post.ort_assistent()
    connection.send_result(msg["id"], {"pfad": (ort or {}).get("pfad") or "", "titel": (ort or {}).get("titel") or "",
                                       "darf": _darf(kern, connection.user)})


@websocket_api.websocket_command({vol.Required("type"): WS_FRAGEN, vol.Optional("herkunft"): str})
@callback
def ws_fragen(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Fragen an Claude aus anderen peBs-Karten (Knopf „Claude fragen“) mit den Antworten – für die Karte, aus der
    gefragt wurde (herkunft = Name der Integration)."""
    kern = _geladen(hass)
    if kern is None:
        connection.send_error(msg["id"], "nicht_geladen", f"{NAME} ist nicht eingerichtet oder noch nicht geladen.")
        return
    if not _darf(kern, connection.user):
        connection.send_error(msg["id"], websocket_api.ERR_UNAUTHORIZED,
                              "Fragen an Claude – in den Einstellungen nur für Administratoren freigegeben.")
        return
    connection.send_result(msg["id"], kern.fragen_fuer(str(msg.get("herkunft") or "")))


@websocket_api.websocket_command({
    vol.Required("type"): WS_MAILS, vol.Optional("filter"): str, vol.Optional("suche"): str,
    vol.Optional("anzahl"): int, vol.Optional("ab"): int, vol.Optional("mail"): str,  # „id“ ist die Nachrichtennummer
    vol.Optional("auswahl"): bool,
})
@callback
def ws_mails(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Reiter „E-Mails“: Mails mit Filter (alle, ungesehen, zu_tun, wichtig, wartet, werbung, zugeordnet, phishing,
    ausgeblendet), Suche und Seiten – dazu die Zahl je Filter und der Stand des Postfachs; mit auswahl (ab 1.75.0)
    alle Treffer in Kurzform für „Alle in dieser Auswahl bearbeiten“."""
    kern = _geladen(hass)
    if kern is None:
        connection.send_error(msg["id"], "nicht_geladen", f"{NAME} ist nicht eingerichtet oder noch nicht geladen.")
        return
    if not _darf(kern, connection.user):
        connection.send_error(msg["id"], websocket_api.ERR_UNAUTHORIZED,
                              "E-Mails – in den Einstellungen nur für Administratoren freigegeben.")
        return
    connection.send_result(msg["id"], kern.mail.liste(str(msg.get("filter") or "alle"), str(msg.get("suche") or ""),
                                                      int(msg.get("anzahl") or 50), int(msg.get("ab") or 0),
                                                      str(msg.get("mail") or ""), bool(msg.get("auswahl"))))


@websocket_api.websocket_command({vol.Required("type"): WS_MAILS_GMAIL, vol.Required("suche"): str,
                                  vol.Optional("max"): int})
@websocket_api.async_response
async def ws_mails_gmail(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
                         ) -> None:
    """„Alle in dieser Auswahl bearbeiten“ mit „im ganzen Gmail-Konto suchen“ (ab 1.75.0): Mails mit allen
    Suchwörtern, die nicht in der Liste stehen – nur lesend."""
    kern = _geladen(hass)
    if kern is None:
        connection.send_error(msg["id"], "nicht_geladen", f"{NAME} ist nicht eingerichtet oder noch nicht geladen.")
        return
    if not _darf(kern, connection.user):
        connection.send_error(msg["id"], websocket_api.ERR_UNAUTHORIZED, "Nur für Administratoren freigegeben.")
        return
    connection.send_result(msg["id"], await kern.mail.gmail_suchen(msg["suche"], msg.get("max") or 0))


@websocket_api.websocket_command({vol.Required("type"): WS_AEHNLICHE, vol.Required("mail"): str,
                                  vol.Optional("art"): str, vol.Optional("postfach"): bool,
                                  vol.Optional("muster"): str})
@websocket_api.async_response
async def ws_aehnliche(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Ähnliche Mails einer Mail (gleicher Absender, gleicher Betreff bzw. alle des Absenders) – aus der Liste und den
    älteren, die nur noch in Gmail stehen: die Liste, die die Karte vor einer Aktion für alle zeigt."""
    kern = _geladen(hass)
    if kern is None:
        connection.send_error(msg["id"], "nicht_geladen", f"{NAME} ist nicht eingerichtet oder noch nicht geladen.")
        return
    if not _darf(kern, connection.user):
        connection.send_error(msg["id"], websocket_api.ERR_UNAUTHORIZED, "Nur für Administratoren freigegeben.")
        return
    m = kern.mail.mail(msg["mail"])
    if m is None:
        connection.send_error(msg["id"], "unbekannt", "Diese Mail ist nicht mehr in der Liste.")
        return
    connection.send_result(msg["id"], await kern.mail.aehnliche(m, art=msg.get("art") or "betreff",
                                                                postfach_auch=msg.get("postfach", True),
                                                                muster=msg.get("muster") or ""))


@websocket_api.websocket_command({vol.Required("type"): WS_MAIL_TEXT, vol.Required("mail"): str})
@websocket_api.async_response
async def ws_mail_text(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Ganzer Text einer Mail (wie gespeichert – Links nur als Domain)."""
    kern = _geladen(hass)
    if kern is None:
        connection.send_error(msg["id"], "nicht_geladen", f"{NAME} ist nicht eingerichtet oder noch nicht geladen.")
        return
    if not _darf(kern, connection.user):
        connection.send_error(msg["id"], websocket_api.ERR_UNAUTHORIZED, "Nur für Administratoren freigegeben.")
        return
    m = kern.mail.mail(msg["mail"])
    if m is None:
        connection.send_error(msg["id"], "unbekannt", "Diese Mail ist nicht mehr in der Liste.")
        return
    connection.send_result(msg["id"], {"id": m["id"], "text": await kern.mail.text(m["id"]),
                                       "anhaenge": m.get("anhaenge") or []})


@websocket_api.websocket_command({vol.Required("type"): WS_GIROCODE, vol.Required("eintrag"): str,
                                  vol.Optional("iban"): str})
@websocket_api.async_response
async def ws_girocode(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Ab 1.98.0: GiroCode für eine offene Überweisung (Reiter Zahlungen) – IBAN aus dem Text der Rechnung oder
    eingetippt, geprüft mit peBs Kontoauszüge, dazu der QR-Code. Gespeichert wird nichts."""
    kern = _geladen(hass)
    if kern is None:
        connection.send_error(msg["id"], "nicht_geladen", f"{NAME} ist nicht eingerichtet oder noch nicht geladen.")
        return
    if not _darf(kern, connection.user):
        connection.send_error(msg["id"], websocket_api.ERR_UNAUTHORIZED, "Nur für Administratoren freigegeben.")
        return
    connection.send_result(msg["id"], await kern.girocode(msg["eintrag"], msg.get("iban") or ""))


def _chat_kern(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
               ) -> Dokumentenimport | None:
    """Claude Chat-Archiv: lesen dürfen ab 1.100.1 alle angemeldeten Benutzer (Wunsch des Nutzers: in seinem Home
    Assistant ist nur die Familie, und die darf alles sehen) – unabhängig von „Nur Administratoren“, das für die
    Dokumente gilt. Ändern (speichern, Titel, löschen, Ordner, Drive) geht nur über den Dienst ``chat_archiv`` und
    bleibt Administratoren vorbehalten (``NUR_ADMIN``)."""
    kern = _geladen(hass)
    if kern is None:
        connection.send_error(msg["id"], "nicht_geladen", f"{NAME} ist nicht eingerichtet oder noch nicht geladen.")
        return None
    return kern


@websocket_api.websocket_command({vol.Required("type"): WS_CHATS, vol.Optional("suche"): str})
@websocket_api.async_response
async def ws_chats(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Ab 1.100.0: Liste der Chats (ohne Texte), Ordner in Drive – mit suche dazu die Treffer der Volltextsuche."""
    kern = _chat_kern(hass, connection, msg)
    if kern is not None:
        connection.send_result(msg["id"], await kern.chats.liste(str(msg.get("suche") or "")))


@websocket_api.websocket_command({vol.Required("type"): WS_CHAT, vol.Required("chat"): str,
                                  vol.Optional("markdown"): bool})
@websocket_api.async_response
async def ws_chat(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Ab 1.100.0: ein Chat im Wortlaut – mit markdown nur der Text, wie er in Synology Drive steht (zum Kopieren)."""
    kern = _chat_kern(hass, connection, msg)
    if kern is None:
        return
    chat = await kern.chats.chat(msg["chat"], bool(msg.get("markdown")))
    if chat is None:
        connection.send_error(msg["id"], "unbekannt", "Diesen Chat gibt es im Archiv nicht (mehr).")
        return
    connection.send_result(msg["id"], chat)


@websocket_api.websocket_command({vol.Required("type"): WS_CHATS_ABO})
@callback
def ws_chats_abonnieren(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Ab 1.100.0: meldet der Karte des Chat-Archivs jede Änderung (chat = Kennung des geänderten Chats)."""
    if _chat_kern(hass, connection, msg) is None:
        return

    @callback
    def neu(kennung: str = "") -> None:
        connection.send_message(websocket_api.event_message(msg["id"], {"chat": kennung}))

    connection.subscriptions[msg["id"]] = async_dispatcher_connect(hass, SIGNAL_CHATS, neu)
    connection.send_result(msg["id"])


@websocket_api.websocket_command({vol.Required("type"): WS_ANWEISUNG})
@websocket_api.async_response
async def ws_anweisung(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Einstellungen: kurzer Text für die Claude-Aufgaben, Arbeitsanweisung zum Nachlesen, wann Claude sie holte."""
    kern = _geladen(hass)
    if kern is None:
        connection.send_error(msg["id"], "nicht_geladen", f"{NAME} ist nicht eingerichtet oder noch nicht geladen.")
        return
    if not _darf(kern, connection.user):
        connection.send_error(msg["id"], websocket_api.ERR_UNAUTHORIZED, "Nur für Administratoren freigegeben.")
        return
    connection.send_result(msg["id"], await kern.anweisung_anzeige())


# ---------------------------------------------------------------- HTTP: hochladen, Datei und Vorschau ansehen


class HochladenAnsicht(HomeAssistantView):
    """POST: Datei (Feld ``datei``) hochladen; Seiten eines Dokuments mit ``stapel``, ``nr`` und ``anzahl``.
    Optional ``ziel`` (Integration, aus deren Karte hochgeladen wird) sowie ``herkunft`` und ``herkunft_text``
    (Seite für den Link zurück)."""

    url = HOCHLADEN_URL
    name = "api:pebs_assistent:hochladen"
    requires_auth = True

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass

    async def post(self, request: web.Request) -> web.Response:
        kern = _geladen(self.hass)
        if kern is None:
            return self.json({"ok": False, "fehler": f"{NAME} ist nicht geladen."}, status_code=503)
        benutzer = request.get("hass_user")
        if not _darf(kern, benutzer):
            return self.json({"ok": False, "fehler": "Nur für Administratoren freigegeben."}, status_code=403)
        try:
            daten = await request.post()
        except ValueError:
            return self.json({"ok": False, "fehler": "Datei zu groß (höchstens 15 MB je Datei)."}, status_code=413)
        datei = daten.get("datei")
        if datei is None or not hasattr(datei, "file"):
            return self.json({"ok": False, "fehler": "Keine Datei erhalten."}, status_code=400)
        inhalt = await self.hass.async_add_executor_job(datei.file.read, MAX_DATEI_BYTES + 1)
        if len(inhalt) > MAX_DATEI_BYTES:
            return self.json({"ok": False, "fehler": "Datei zu groß (höchstens 15 MB je Datei)."}, status_code=413)

        def zahl(feld: str, standard: int) -> int:
            try:
                return int(str(daten.get(feld) or standard))
            except ValueError:
                return standard

        erg = await kern.async_hochladen(
            inhalt, str(getattr(datei, "filename", "") or "Dokument.pdf"), stapel=str(daten.get("stapel") or ""),
            nr=zahl("nr", 1), anzahl=zahl("anzahl", 1), titel=str(daten.get("titel") or ""),
            von=str(getattr(benutzer, "name", "") or ""), ziel=str(daten.get("ziel") or "").strip(),
            herkunft=logik.herkunft_pruefen(daten.get("herkunft"), daten.get("herkunft_text")),
        )
        return self.json(erg, status_code=200 if erg.get("ok") else 400)


class DateiAnsicht(HomeAssistantView):
    """GET: Dokument ansehen – aus Paperless (archivierte PDF mit Texterkennung), solange nötig aus dem Eingang.
    So geht das auch unterwegs über die Home-Assistant-App, obwohl Paperless nur zu Hause erreichbar ist."""

    url = DATEI_URL + "/{dok_id}"
    name = "api:pebs_assistent:datei"
    requires_auth = True

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass

    async def get(self, request: web.Request, dok_id: str) -> web.StreamResponse:
        kern = _geladen(self.hass)
        if kern is None or not _darf(kern, request.get("hass_user")):
            return web.Response(status=403, text="Nicht erlaubt")
        dok = kern.daten["dokumente"].get(dok_id)
        if dok is None:
            return web.Response(status=404, text="Dokument nicht gefunden")
        kopf = {"Cache-Control": "private, no-store"}
        pl = kern._paperless()  # noqa: SLF001
        if pl and dok.get("paperless_id"):
            try:
                inhalt, typ, name = await pl.laden(dok["paperless_id"], original=request.query.get("art") ==
                                                   "original")
            except QuellenFehler as err:
                return web.Response(status=502, text=str(err))
            name = name or dok.get("name") or "dokument.pdf"
            kopf["Content-Disposition"] = f'inline; filename="{_ascii(name)}"'
            return web.Response(body=inhalt, content_type=typ.split(";")[0], headers=kopf)
        if dok.get("lokal") and await self.hass.async_add_executor_job(dateien.vorhanden, dok["lokal"]):
            kopf["Content-Disposition"] = f'inline; filename="{_ascii(os.path.basename(dok["lokal"]))}"'
            return web.FileResponse(dok["lokal"], headers={**kopf, "Content-Type": dok.get("mime") or
                                                           "application/octet-stream"})
        return web.Response(status=404, text="Datei noch nicht verfügbar")


class DruckenAnsicht(HomeAssistantView):
    """Ab 1.120.0: GET nennt die Drucker (Integration IPP), POST druckt eine Seite (Feld ``seite``, JPEG) – mit
    ``drucker`` (Kennung), ``titel``, ``farbe`` (1) und ``exemplare``. Gespeichert wird nichts."""

    url = DRUCKEN_URL
    name = "api:pebs_assistent:drucken"
    requires_auth = True

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass

    def _erlaubt(self, request: web.Request) -> bool:
        kern = _geladen(self.hass)
        return kern is not None and _darf(kern, request.get("hass_user"))

    async def get(self, request: web.Request) -> web.Response:
        if not self._erlaubt(request):
            return self.json({"ok": False, "fehler": "Nicht erlaubt."}, status_code=403)
        return self.json({"ok": True, "drucker": [{"id": d["id"], "name": d["name"]} for d in drucken.drucker(self.hass)]})

    async def post(self, request: web.Request) -> web.Response:
        if not self._erlaubt(request):
            return self.json({"ok": False, "fehler": "Nicht erlaubt."}, status_code=403)
        try:
            daten = await request.post()
            exemplare = int(str(daten.get("exemplare") or 1))
        except ValueError:
            return self.json({"ok": False, "fehler": "Die Seite ist zu groß oder die Angaben stimmen nicht."},
                             status_code=400)
        seite = daten.get("seite")
        ziel = next((d for d in drucken.drucker(self.hass) if d["id"] == str(daten.get("drucker") or "")), None)
        if ziel is None or not hasattr(seite, "file"):
            return self.json({"ok": False, "fehler": "Drucker oder Seite fehlt."}, status_code=400)
        bild = await self.hass.async_add_executor_job(seite.file.read, MAX_DATEI_BYTES)
        try:
            erg = await drucken.seite_drucken(
                async_get_clientsession(self.hass, verify_ssl=ziel["pruefen"]), ziel, bild, exemplare=exemplare,
                titel=str(daten.get("titel") or ""), farbe=str(daten.get("farbe") or "") == "1")
        except drucken.DruckFehler as err:
            return self.json({"ok": False, "fehler": str(err)})
        return self.json(erg)


class BildAnsicht(HomeAssistantView):
    """Ab 1.122.0: POST {"url": …} holt ein fremdes Bild für die gemeinsame Ansicht (bild.py) – nur https, nur Bilder, nie
    aus dem eigenen Netz. Gespeichert wird nichts."""

    url = BILD_URL
    name = "api:pebs_assistent:bild"
    requires_auth = True

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self._sitzung: Any = None

    async def post(self, request: web.Request) -> web.Response:
        kern = _geladen(self.hass)
        if kern is None or not _darf(kern, request.get("hass_user")):
            return web.Response(status=403, text="Nicht erlaubt")
        try:
            daten = await request.json()
        except ValueError:
            daten = None
        url = daten.get("url") if isinstance(daten, dict) else None
        if not isinstance(url, str) or not 0 < len(url) <= 4000:
            return web.Response(status=400, text="Adresse fehlt")
        if self._sitzung is None:  # eigene Sitzung ohne Cookies; Home Assistant schließt sie beim Beenden
            self._sitzung = async_create_clientsession(self.hass, cookie_jar=aiohttp.DummyCookieJar())

        async def oeffentlich(name: str) -> bool:
            return await self.hass.async_add_executor_job(oeffentliche_adresse, name)

        try:
            inhalt, typ = await bild.holen(self._sitzung, url, oeffentlich)
        except bild.BildFehler as err:
            return web.Response(status=502, text=str(err))
        return web.Response(body=inhalt, content_type=typ, headers={
            "Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"})


class VorschauAnsicht(HomeAssistantView):
    """GET: Vorschaubild der ersten Seite aus Paperless."""

    url = VORSCHAU_URL + "/{dok_id}"
    name = "api:pebs_assistent:vorschau"
    requires_auth = True

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass

    async def get(self, request: web.Request, dok_id: str) -> web.StreamResponse:
        kern = _geladen(self.hass)
        if kern is None or not _darf(kern, request.get("hass_user")):
            return web.Response(status=403, text="Nicht erlaubt")
        dok = kern.daten["dokumente"].get(dok_id)
        pl = kern._paperless()  # noqa: SLF001
        if dok is None or pl is None or not dok.get("paperless_id"):
            return web.Response(status=404, text="Keine Vorschau")
        try:
            inhalt, typ, _name = await pl.laden(dok["paperless_id"], vorschau=True)
        except QuellenFehler:
            return web.Response(status=404, text="Keine Vorschau")
        return web.Response(body=inhalt, content_type=typ.split(";")[0],
                            headers={"Cache-Control": "private, max-age=86400"})


class PaperlessAnsicht(HomeAssistantView):
    """GET: Dokument aus Paperless über seine Kennung – für Einträge anderer peBs-Integrationen unter „Zu entscheiden“
    (z. B. eine Gehaltsabrechnung, deren Beträge sich nicht lesen ließen), die nicht in der Liste des Assistenten
    stehen. Jede Kennung nur für Administratoren; was in der Liste steht, darf jeder ansehen, der die Liste sehen darf
    (ab 1.122.0 – dieselbe Datei gibt ihm auch DateiAnsicht)."""

    url = PAPERLESS_DATEI_URL + "/{pid}"
    name = "api:pebs_assistent:paperless"
    requires_auth = True

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass

    async def get(self, request: web.Request, pid: str) -> web.StreamResponse:
        kern = _geladen(self.hass)
        benutzer = request.get("hass_user")
        if kern is None or not benutzer or not (benutzer.is_admin or (_darf(kern, benutzer) and any(
                str(d.get("paperless_id") or "") == pid for d in kern.daten["dokumente"].values()))):
            return web.Response(status=403, text="Nicht erlaubt")
        if not pid.isdigit() or len(pid) > 12:
            return web.Response(status=404, text="Dokument nicht gefunden")
        pl = kern._paperless()  # noqa: SLF001
        if pl is None:
            return web.Response(status=404, text="Paperless ist nicht eingerichtet")
        try:
            inhalt, typ, name = await pl.laden(int(pid))
        except QuellenFehler as err:
            return web.Response(status=502, text=str(err))
        kopf = {"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff",
                "Content-Disposition": f'inline; filename="{_ascii(name or f"dokument-{pid}.pdf")}"'}
        return web.Response(body=inhalt, content_type=typ.split(";")[0], headers=kopf)


class BonzeileAnsicht(HomeAssistantView):
    """GET: eine Zeile eines Kassenzettels als Bild (ab 1.101.0) – neben den Feldern unter „Zu entscheiden“. preise: die
    Beträge aller Zeilen von oben, mit „_“ getrennt. Nur Kassenzettel, die hier in der Liste stehen."""

    url = BONZEILE_URL + "/{pid}/{nr}/{preise}"
    name = "api:pebs_assistent:bonzeile"
    requires_auth = True

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass

    async def get(self, request: web.Request, pid: str, nr: str, preise: str) -> web.StreamResponse:
        kern = _geladen(self.hass)
        if kern is None or not _darf(kern, request.get("hass_user")):
            return web.Response(status=403, text="Nicht erlaubt")
        try:
            erg = await kern.bonzeile(pid, nr, preise.split("_"))
        except QuellenFehler as err:
            return web.Response(status=502, text=str(err))
        if erg is None:
            return web.Response(status=404, text="Diese Zeile findet sich auf dem Bild nicht.")
        return web.Response(body=erg[0], content_type="image/jpeg", headers={"Cache-Control": "private, max-age=600"})


def _ascii(name: str) -> str:
    return "".join(z if 32 <= ord(z) < 127 and z not in '"\\' else "_" for z in name)[:120]


# ---------------------------------------------------------------- Eintrag


async def async_setup_entry(hass: HomeAssistant, entry: DokConfigEntry) -> bool:
    kern = Dokumentenimport(hass, entry)
    await kern.async_laden()
    entry.runtime_data = kern
    entry.async_on_unload(kern.async_stop)
    await kern.zahlungen_vorrechnen()  # ab 1.103.1: in Stücken, bevor die Sensoren alles auf einmal brauchen
    await _karte_anmelden(hass)
    entry.async_on_unload(lambda: _karte_abmelden(hass))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    await kern.async_start()
    entry.async_on_unload(entry.add_update_listener(_optionen_geaendert))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: DokConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: DokConfigEntry) -> None:
    """Beim Entfernen Liste, Eingang und Token löschen (Paperless und Synology Drive bleiben unverändert)."""
    from homeassistant.helpers.storage import Store  # noqa: PLC0415

    await Store(hass, SPEICHER_VERSION, SPEICHER_SCHLUESSEL).async_remove()
    await Store(hass, 1, MAIL_SPEICHER).async_remove()
    await hass.async_add_executor_job(dateien.ordner_loeschen, hass.config.path(ORDNER, MAIL_ORDNER))
    await hass.async_add_executor_job(dateien.sofort_schreiben, sofort_pfad(hass), None)
    await hass.async_add_executor_job(dateien.ordner_loeschen, hass.config.path(ORDNER, "eingang"))


async def _optionen_geaendert(hass: HomeAssistant, entry: DokConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def _karte_anmelden(hass: HomeAssistant) -> None:
    """Karte ausliefern und auf allen Dashboards laden (keine Dashboard-Ressource nötig)."""
    merker = hass.data.setdefault(DOMAIN, {})
    if not merker.get("statisch"):
        await hass.http.async_register_static_paths(
            [StaticPathConfig(STATIC_URL, str(Path(__file__).parent / "frontend"), True)]
        )
        merker["statisch"] = True
    frontend.add_extra_js_url(hass, KARTE_URL)
    frontend.add_extra_js_url(hass, ORDNUNG_KARTE_URL)
    merker["karte"] = True


def _karte_abmelden(hass: HomeAssistant) -> None:
    merker = hass.data.setdefault(DOMAIN, {})
    if merker.pop("karte", False):
        frontend.remove_extra_js_url(hass, KARTE_URL)
        frontend.remove_extra_js_url(hass, ORDNUNG_KARTE_URL)
