"""Kern von peBs Assistent: Hochladen, Ablage im Import-Ordner, Paperless, Auswertung, Ablage, Sofort-Start.

Ablauf je Dokument
1. Hochladen (Karte): Datei landet in ``<config>/pebs_assistent/eingang/<id>/``; mehrere Fotos/PDFs eines
   Stapels werden vorher zu einem PDF zusammengefügt.
2. Synology Drive: Kopie in den Import-Ordner (Einstellung, z. B. „00 Eingang“) über die WebDAV-Integration.
3. Paperless-ngx: Datei hochladen (Tag „HA-Import“), auf die Texterkennung warten. Ist sie schon in Paperless
   (Duplikat), wird das vorhandene Dokument ausgewertet, dort aber nichts geändert.
   Ab 1.49.0: Hat ein PDF Seiten ohne Text (Scan ohne Texterkennung), ersetzt ``_schritt_text`` die Datei in Drive
   durch die archivierte Fassung aus Paperless mit dessen Texterkennung (Regeln in textebene.py, Stand in
   ``dok["textebene"]``; das Original bleibt in Paperless).
   Ab 1.93.0: Ist eine Seite Paperless als Bild zu groß, verkleinert ``_anders_senden`` die Datei (zu_gross.py), sendet
   sie neu und ersetzt danach die große in Drive (Stand in ``dok["verkleinert"]``).
   Ab 1.57.0 kommt davor ``schutz.schritt`` (entsperren.py): Ein PDF mit Passwort wird mit einem der hinterlegten
   Passwörter entsperrt – Drive und Paperless bekommen die Fassung ohne Passwort; passt keins, wartet das Dokument.
4. Status „wartet“: die geplante Claude-Aufgabe holt Text und Rahmendaten über ``offene_dokumente`` und schreibt das
   Ergebnis über ``auswertung_speichern`` zurück. Ist ein API-Token hinterlegt, startet die Aufgabe sofort.
5. Ergebnis: Titel, Absender, Typ, Datum, Tags und eine Notiz in Paperless; Aufgaben (muss/sollte) in der Karte und
   der To-do-Liste; Ablage in Synology Drive je nach Einstellung „aus“ (bleibt im Import-Ordner), „vorschlag“ (auf
   Knopfdruck) oder „automatisch“.

Posteingang (posteingang.py): Dateien, die direkt in den Import-Ordner gelegt werden, kommen nach 5 Minuten Ruhe
denselben Weg; ein Finanzguru-Export geht statt nach Paperless an peBs Kontoauszüge; nach der Texterkennung und der
Auswertung werden Fahrtenbuch, Krankenkasse, Versicherungen und Strom & Wasser angestoßen.

Paperless-Eingang (paperless_eingang.py): Dokumente, die ohne den Assistenten in Paperless ankommen (ohne den
Import-Tag), werden alle 2 Minuten übernommen – Original laden, anlegen wie einen Upload (quelle „paperless“,
paperless_id gesetzt). Ab 1.36.0 trägt die Auswertung bei ihnen wie bei eigenen Uploads Titel, Absender, Typ, Datum,
Tags und Notiz in Paperless ein (kein Duplikat); unter 1.35.0 schon ausgewertete holt der Takt nach.

E-Mail-Postfach (mails.py): alle eingehenden Mails kommen in eine eigene Liste; dieselbe Claude-Aufgabe wertet sie aus
(offene_dokumente liefert sie in „mails“, auswertung_speichern nimmt Kennungen m…). Aufgaben und Rückfragen zu Mails
laufen wie bei Dokumenten (``_eintrag`` findet beide; ``_dok`` nur Dokumente).

E-Rezepte (rezept_logik.py, ab 1.38.0): Rezeptliste in ``daten["rezepte"]`` (Kennungen r…) – aus der Auswertung eines
Dokuments (Feld „rezepte“, Regeln in ``rezept_anleitung`` von offene_dokumente), aus dem Teilen-Menü der
Home-Assistant-App (Ereignis mobile_app.share; Zugangscodes werden vorher entfernt) und von Hand (Dienst rezept).
Aufgaben „Rezept einlösen“ und Rezepte desselben Dokuments haken sich gegenseitig ab (Marken mit_rezept,
mit_aufgabe).
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
import copy
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from functools import partial
import hashlib
import json
import logging
import marshal
import os
import re
import time
from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.dispatcher import async_dispatcher_connect, async_dispatcher_send
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from . import bonzeile, dateien, logik, textebene, zu_gross
from . import hinweise as HW
from . import lernen as LN
from .altbestand import Altbestand
from .chat_archiv import ChatArchiv
from .aufraeumen import Aufraeumen
from .const import (
    ABLAGEORTE_S,
    ABGLEICH_ALLE_S,
    ABGLEICH_MAX_TAGE,
    ABGLEICH_PAUSE_S,
    ABGLEICH_START_S,
    ABGLEICH_TEXTE,
    ABGLEICH_VORLAUF_TAGE,
    ANTHROPIC_VERSION,
    AUFBEWAHREN_TAGE,
    AUFTRAG_LAEUFT_S,
    AUFTRAG_STUNDEN,
    AUFTRAG_UHRZEITEN,
    DIENST_FRAGE,
    BEOBACHTEN_S,
    CACHE_S,
    CONF_ABLAGE_WURZEL,
    CONF_BEOBACHTEN,
    CONF_BEZAHLT_TAG,
    CONF_EINSORTIEREN,
    CONF_ERLEDIGEN_TAG,
    CONF_IMPORT_ORDNER,
    CONF_IMPORT_TAG,
    CONF_MAIL_AUFBEWAHREN,
    CONF_MAIL_CLAUDE,
    CONF_MAIL_UEBERNEHMEN,
    CONF_PAPERLESS,
    CONF_PAPERLESS_EINGANG,
    CONF_POSTFACH,
    CONF_PLAN,
    CONF_REZEPTE_TEILEN,
    CONF_TERMINE,
    CONF_TERMINE_AUS,
    ALT_TAGE,
    ALT_WARTEN_S,
    CONF_ALTE_ABSCHLIESSEN,
    CONF_TEXTEBENE,
    CONF_UMBENENNEN,
    CONF_WEBDAV,
    DIENST_ABLEGEN,
    DIENST_ANWEISUNG,
    DIENST_ABSCHLIESSEN,
    DIENST_AUFGABE,
    DIENST_AUFTRAG,
    DIENST_AUFTRAG_SPEICHERN,
    DIENST_AUSWERTUNG,
    DIENST_CLAUDE_STARTEN,
    DIENST_CLAUDE_STATUS,
    DIENST_EINSTELLUNGEN,
    DIENST_ENTFERNEN,
    OFFICE_PAUSE_S,
    OFFICE_VERSUCHE,
    VERKLEINERN_VERSUCHE,
    DIENST_ORDNER_IMPORTIEREN,
    EREIGNIS_PAPERLESS,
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
    GERAETE_DOMAIN,
    STROM_WASSER_DOMAIN,
    STROM_WASSER_ZAEHLER,
    GERAETE_ERKANNT,
    GERAETE_VERSUCHE,
    DIENST_WEITERLEITEN,
    BELEG_DIENST,
    BELEG_DOMAIN,
    BELEG_TAG_VERSUCHE,
    BELEG_WARTEN_MIN,
    DIENST_BELEG_STAND,
    DIENST_EINKAUF_BELEGE,
    DIENST_EINKAUF_NACHHOLEN,
    DIENST_LABOR_BELEGE,
    DIENST_LABOR_NACHHOLEN,
    EINKAUF_DOKUMENTTYPEN,
    EINKAUF_DOMAIN,
    EINKAUF_KATEGORIEN,
    LABOR_DOMAIN,
    NAME,
    ZIEL_KRANKENKASSE,
    LABOR_NAMEN,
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
    DIENST_WIEDERHOLEN,
    DIENST_ZAHLUNG,
    DIENST_ZAHLUNGEN_ABGLEICHEN,
    DOMAIN,
    EINSORTIEREN_ARTEN,
    EINSORTIEREN_AUS,
    EINSORTIEREN_AUTO,
    FREMD_HALTEN_S,
    HOCHLADEN_URL,
    KEIN,
    KONTOAUSZUEGE_DOMAIN,
    KOSTEN_DOMAIN,
    KOSTEN_GRUPPEN,
    KONTOAUSZUEGE_EREIGNIS,
    MAIL_AEHNLICHE_MAX,
    MAIL_AUFBEWAHREN_TAGE,
    MAIL_CLAUDE_ARTEN,
    MAIL_JE_CLAUDE_ABRUF,
    MAIL_UEBERNEHMEN_ARTEN,
    MAX_ABGELEHNT,
    MAX_AUFTRAEGE_JE_DOKUMENT,
    MAX_FRAGEN,
    MAX_KONTEXT,
    ANTWORT_DIENST,
    ERLEDIGEN_DIENST,
    ERLEDIGEN_TIMEOUT_S,
    MAX_AUFTRAG_VERSUCHE,
    MAX_JE_ABRUF,
    MAX_DATEI_BYTES,
    MAX_DRIVE_BYTES,
    MAX_ORDNER,
    MAX_ABSCHLUSS,
    MAX_SAMMEL,
    MAX_SOFORT_JE_AUFTRAG,
    MAX_STAPEL_TEILE,
    ORDNER,
    ORDNER_TIEFE,
    ORDNERSTRUKTUR,
    PAPERLESS_LESEN_S,
    PAPERLESS_NACHFRAGEN_S,
    PAPERLESS_SCHLANGE_S,
    PAPERLESS_AENDERN_MAX,
    PAPERLESS_EINGANG_S,
    PAPERLESS_LISTE_MAX,
    PAPERLESS_OHNE,
    PAPERLESS_SUCHE_MAX,
    BELEG_SUCHE_AB_EURO,
    BELEG_SUCHE_MAX,
    BELEG_SUCHE_TAGE_NACH,
    BELEG_SUCHE_TAGE_VOR,
    DIENST_BELEG_SUCHEN,
    BON_DATEI_S,
    BONZEILEN_MAX,
    DIENST_BONZEILE,
    DIENST_DOKUMENT_STAND,
    DIENST_ENTSPERREN,
    DIENST_PDF_PASSWORT,
    DIENST_DUBLETTE,
    DIENST_UEBERALL_LOESCHEN,
    DIENST_ALTBESTAND,
    PAPERLESS_TEXT_MAX,
    PAPERLESS_WARTEN_S,
    QUELLE_PAPERLESS,
    REZEPT_AUFBEWAHREN_TAGE,
    REZEPT_GETEILT_MAX,
    MEDIKAMENTE_DOMAIN,
    MEDIKAMENTE_LISTE,
    MEDIKAMENTE_PACKUNG,
    MEDIKAMENTE_REZEPT,
    PACKUNG_VERSUCHE,
    REZEPT_MAX,
    ROUTINE_BETA,
    SCHLUESSEL_BYTES,
    SCHLUESSEL_S,
    SIGNAL_NEU,
    SOFORT_DATEI,
    SOFORT_LAEUFT_S,
    SOFORT_MAX_STUNDE,
    SOFORT_PAUSE_S,
    SPEICHER_SCHLUESSEL,
    SPEICHER_VERSION,
    STANDARD,
    STAPEL_WARTEN_S,
    STEUER_FELD,
    STEUER_JE_TAKT,
    STEUER_NACHTRAGEN_MAX,
    STEUER_TAG,
    TAKT_S,
    TEILEN_EREIGNIS,
    TEXT_ENDE,
    TEXT_KOPF,
    TEXTEBENE_VERSUCHE,
    TEXTEBENE_WIEDERHOLEN_S,
    VERSION,
    VORRECHNEN_AB,
    VORRECHNEN_S,
    WEITERGABE_WIEDERHOLEN_S,
    ZAHLUNG_MERK_MAX,
    ZIELE_AUSWERTUNG,
    ZIELE_SOFORT,
    ZU_TUN_ANSICHTEN,
)
from .nach_start import async_call_later, async_track_time_interval
from .logik import (
    ERLAUBTE_ENDUNGEN,
    STATUS_TEXT,
    abs_pfad,
    datum_sauber,
    dateiname_sauber,
    endung,
    frei_name,
    handlung_gesamt,
    ist_unter,
    maskieren,
    mehrzeilig,
    mime_von,
    naechste_frist,
    offene_aufgaben,
    rel_pfad_sauber,
    txt,
    wahr,
)
from . import mail_logik as ML
from . import rezept_logik as RL
from . import steuer_logik as SL
from . import girocode as GC
from .dubletten import Dubletten
from .entsperren import Entsperren
from .mails import Mailkorb
from .ordnung_kern import Ordnung
from .nas import Nas, NasFehler
from .pdf_bauen import ZusammenfuegenFehler, zusammenfuegen
from .paperless_eingang import PaperlessEingang
from .posteingang import Posteingang
from .seiten import SeitenFehler
from .quellen import Paperless, QuellenFehler, WebDav, ZielExistiert, paperless_zugang, webdav_zugang
from .werte_lesen import WerteLesen
from . import termin_logik as TL
from .termine import Termine
from .verbund import Verbund
from .werte import Werte

_LOGGER = logging.getLogger(__name__)
VERKLEINERT_WARNUNG = "Synology Drive: Die verkleinerte Fassung ließ sich nicht ablegen – dort liegt noch die große."

WOCHENTAGE = ("Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag")
MAX_SOFORT_JE_DOKUMENT = 3  # danach wartet ein Dokument auf den planmäßigen Lauf
MAX_DRIVE_VERSUCHE = 6
LOKAL_AUFHEBEN_TAGE = 14
TEXT_TOKEN_FALSCH = (
    "Der Token sieht nicht richtig aus – er beginnt mit „sk-ant-oat01-“ und wird beim Erzeugen nur einmal angezeigt "
    "(claude.ai/code/routines → Aufgabe → ⋯ → Bearbeiten → Auslöser + → API → Generate token)."
)


def _iso(zeit: datetime | None = None) -> str:
    return (zeit or dt_util.now()).isoformat(timespec="seconds")


def _zeit(iso: Any) -> datetime | None:
    try:
        t = datetime.fromisoformat(str(iso))
    except (TypeError, ValueError):
        return None
    return t if t.tzinfo else t.replace(tzinfo=dt_util.now().tzinfo)


def _kopie(wert: Any) -> Any:
    """Tiefe Kopie aus einfachen JSON-Typen (Dienst-Daten kommen teils als schreibgeschützte Typen)."""
    return json.loads(json.dumps(wert, ensure_ascii=False, default=str))


# ---------------------------------------------------------------- Start-Daten (sofort.json)


@dataclass(frozen=True)
class StartDaten:
    """API-Token und Adresse der geplanten Aufgabe – wie in sofort.json."""

    token: str = ""
    url: str = ""
    gesetzt: str = ""

    @property
    def aktiv(self) -> bool:
        return bool(self.token and self.url)

    @classmethod
    def aus_datei(cls, daten: dict[str, Any]) -> StartDaten:
        token = logik.token_sauber(daten.get("token")) or ""
        return cls(token=token, url=logik.routine_url(daten.get("url")) or "",
                   gesetzt=str(daten.get("gesetzt") or "") if token else "")

    def als_datei(self) -> dict[str, Any] | None:
        if self.token:
            return {"token": self.token, "url": self.url, "gesetzt": self.gesetzt}
        return {"url": self.url} if self.url else None

    def geaendert(self, *, token: str | None = None, url: str | None = None,
                  token_entfernen: bool = False) -> StartDaten:
        neu_token, gesetzt = self.token, self.gesetzt
        if token_entfernen:
            neu_token, gesetzt = "", ""
        elif token and token != self.token:
            neu_token, gesetzt = token, _iso()
        return StartDaten(token=neu_token, url=url or self.url, gesetzt=gesetzt)


def sofort_pfad(hass: HomeAssistant) -> str:
    return hass.config.path(ORDNER, SOFORT_DATEI)


async def async_start_daten_lesen(hass: HomeAssistant) -> StartDaten:
    return StartDaten.aus_datei(await hass.async_add_executor_job(dateien.sofort_lesen, sofort_pfad(hass)))


async def async_start_daten_schreiben(hass: HomeAssistant, daten: StartDaten) -> None:
    await hass.async_add_executor_job(dateien.sofort_schreiben, sofort_pfad(hass), daten.als_datei())


# ---------------------------------------------------------------- Kern


class _Luft:
    """Langes Rechnen in der Ereignisschleife in Stücke teilen (ab 1.103.2): holen() lässt Home Assistant nach
    VORRECHNEN_S kurz weiterarbeiten. Danach kann sich alles geändert haben – Einträge vor dem Ändern neu prüfen."""

    def __init__(self) -> None:
        self._seit = time.perf_counter()

    async def holen(self) -> None:
        if time.perf_counter() - self._seit > VORRECHNEN_S:
            await asyncio.sleep(0)
            self._seit = time.perf_counter()


class Dokumentenimport:
    """Hält die Dokumentenliste, verarbeitet Uploads und bedient Dienste, Karte, Sensoren und To-do-Liste."""

    def __init__(self, hass: HomeAssistant, entry: Any) -> None:
        self.hass = hass
        self.entry = entry
        self.opt: dict[str, Any] = {**STANDARD, **dict(entry.options or {})}
        self._store: Store = Store(hass, SPEICHER_VERSION, SPEICHER_SCHLUESSEL)
        # import: {bisher (zuletzt benutzter Import-Ordner), umzug (letzter Umzug nach einem Wechsel)}
        # rezepte: Rezeptliste (Kennung r… → Rezept), rezepte_stand: {geteilt: zuletzt Geteiltes zum Nachsehen}
        # zahlungen: Stand des Reiters Zahlungen (archiv_v: schon Bezahltes einmal archiviert, ab 1.42.0)
        # anzeige: je Home-Assistant-Benutzer {zu_tun: Standardansicht, gesehen: bis wann „Zu tun“ angesehen} (1.43.0)
        # weitergabe: {fahrtenbuch_abgleich: „Tankbeleg erkannt“ einmal im Fahrtenbuch nachgesehen (1.57.1)}
        # haushalt: {geburtsdaten: Name → JJJJ-MM-TT} – Alter der Personen für Claudes Auswertung (1.70.0); bewusst
        # hier und nicht in den Optionen (die stehen in der Diagnose, und Ändern lädt die Integration neu)
        self.daten: dict[str, Any] = {"dokumente": {}, "stapel": {}, "lauf": {}, "sofort": {}, "abgleich": {},
                                      "beobachten": {}, "fragen": {}, "anweisung": {}, "import": {},
                                      "paperless_eingang": {}, "rezepte": {}, "rezepte_stand": {}, "zahlungen": {},
                                      "anzeige": {}, "altbestand": {}, "pdf_schutz": {}, "weitergabe": {},
                                      "steuer": {}, "verbund": {"log": [], "links": []}, "haushalt": {},
                                      "dubletten": {}, "doppel_entfernt": {},
                                      # belege: Paperless-Kennung → Stand des Belegformulars in peBs Einkäufe (1.106.0)
                                      "belege": {}}  # dubletten: {liste: Meldungen „war eine Dublette“} (1.87.0)
        # ab 1.118.0: lernt aus deinen Antworten und fragt nach unklaren (lernen.py)
        self.daten["lernen"] = LN.leer()
        self.lernen = LN.Lernen(hass, DOMAIN, NAME, lambda: self.daten, self._eigene_neu_setzen, lambda: self._speichern(),
                                betroffen=self._mit_eigener_antwort)
        self._rezept_sync = False  # Rezepte und Aufgaben „Rezept einlösen“ gleichen sich gerade ab (keine Schleife)
        self._spaeter_tag = ""  # ab 1.61.0: Tag des letzten Takts – zurückgestellte Aufgaben kommen mit dem nächsten
        self._anweisung: dict[str, str] | None = None  # kurzer Text und Arbeitsanweisung aus dem Paket
        self.start = StartDaten()
        self._sem = asyncio.Semaphore(1)
        self._laufend: dict[str, Any] = {}
        # ab 1.103.1: Stand der Zahlung je Eintrag, solange sich an ihm nichts ändert (zahlung_status)
        self._zahlung_merk: dict[tuple[bool, str], tuple[bytes, dict[str, Any] | None]] = {}
        self._ergebnis_lauf: asyncio.Task[dict[str, Any]] | None = None  # ab 1.104.1: ergebnis_geteilt
        self._abmelden: list[Callable[[], None]] = []
        self._sofort_timer: Callable[[], None] | None = None
        self._abgleich_timer: Callable[[], None] | None = None
        self._bon_sperre = asyncio.Lock()  # Bonzeilen: die Datei eines Bons nur einmal laden
        self._bon_datei: tuple[int, float, bytes] | None = None  # (Paperless-Kennung, Zeit, PDF)
        self._abgleich_sperre = asyncio.Lock()  # Abgleich und Knöpfe der Karte nicht gleichzeitig
        self._tag_timer: dict[str, Callable[[], None]] = {}
        self._zaehler_sperre = asyncio.Lock()  # abgelesene Zählerstände nacheinander an peBs Strom & Wasser
        self._tag_sperre = asyncio.Lock()  # Tags nacheinander – sonst legen zwei Dokumente denselben Tag doppelt an
        self._steuer_laeuft = False  # ab 1.66.0: Abgleich der Steuer-Angaben mit Paperless (Tag und Feld) unterwegs
        self._steuer_warte: set[str] = set()  # Dokumente, deren Tag und Feld in Paperless nachzuziehen sind
        self._steuer_feld: dict[str, Any] | None = None  # Feld „Steuerjahr“ in Paperless (id, data_type), gemerkt
        self._schluessel: dict[str, dict[str, Any]] = {}
        self._cache: dict[str, tuple[float, Any]] = {}
        self._bereiche: tuple[float, list[dict[str, Any]]] | None = None  # weitere Ablage-Bereiche (Ordnerstruktur)
        self._eigene_name = ""  # Name der eigenen Ablage laut peBs Ordnerstruktur (z. B. „Meine Dateien“)
        self._stopp = False
        self.warte_pause = 3.0  # erste Pause beim Nachfragen in Paperless (Tests: 0)
        self.post = Posteingang(self)  # Import-Ordner beobachten, an andere peBs-Integrationen weitergeben
        self.pl_eingang = PaperlessEingang(self)  # Dokumente übernehmen, die direkt in Paperless ankommen
        self.nas = Nas(hass)  # Synology-NAS über die Synology-Integration (Link zur Oberfläche, Berichte lesen)
        self.mail = Mailkorb(self)  # E-Mail-Postfach: Liste, Abruf, Auswertung, Zuordnen, Ablegen
        self.aufraeumen = Aufraeumen(self)  # Paperless aufräumen lassen (Knöpfe in peBs Paperless-Ordnung)
        self.lesen = WerteLesen(self)  # Werte aus Seitenbildern lesen lassen (z. B. peBs Gehaltsabrechnungen)
        self.altbestand = Altbestand(self)  # ab 1.56.0: Altbestand in Paperless einmal durchsehen (in Schüben)
        self.dubletten = Dubletten(self)  # ab 1.87.0: was schon da ist, kommt ohne Rückfrage wieder weg
        self.schutz = Entsperren(self)  # PDFs mit Passwort entsperren (ab 1.57.0)
        self.termine = Termine(self)  # ab 1.60.0: Termine im Kalender für Rückfragen (prüfen, auf Wunsch verschieben)
        self.werte = Werte(self)  # ab 1.78.0: Sensoren und To-do-Liste rechnen je Änderung nur einmal
        self.ordnung = Ordnung(self)  # ab 1.105.0: Paperless-Ordnung (vorher in peBs Strom & Wasser)
        self.verbund = Verbund(self)  # ab 1.69.0: Zentrale für Meldungen, Aufgaben und Fragen aller peBs-Integrationen
        self.chats = ChatArchiv(self)  # ab 1.100.0: Claude Chat-Archiv (Wortlaut der Chats, Kopie in Drive)

    # ------------------------------------------------------------ Lebenszyklus

    async def async_laden(self) -> None:
        gespeichert = await self._store.async_load()
        if isinstance(gespeichert, dict):
            for schluessel in self.daten:
                if isinstance(gespeichert.get(schluessel), dict):
                    self.daten[schluessel] = gespeichert[schluessel]
        self._alte_zeitueberschreitungen()
        self._direkte_umstellen()
        await self.altbestand.async_laden()
        for dok in self.daten["dokumente"].values():  # Aufgaben von vor 1.43.0: Eingang = Auswertung des Dokuments
            logik.erstellt_nachtragen(dok)
        for rezept in self.daten["rezepte"].values():
            rezept.setdefault("med_status", rezept.get("status") or "offen")
        # „Werte lesen“: Seitenbilder liegen nur im Speicher – nach einem Neustart sind sie weg; abgeholte Aufträge
        # wieder fällig machen, damit Claude sie mit neu aufgelegten Seiten bekommt (ab 1.48.1)
        for f in self.daten["fragen"].values():
            for a in f.get("auftraege") or []:
                if a.get("lesen") and a.get("status") == "laeuft":
                    a["status"] = "faellig"
        # unter 1.74.0 über „Werte lesen“ gelesene Laborwerte an ihr Dokument schreiben (ab 1.74.1 gleich beim Lesen)
        self.aufraeumen.fehlgeschlagene_oeffnen()  # ab 1.100.2: Doppel, die nur scheinbar gelöscht wurden
        logik.labor_nachtragen(self.daten["dokumente"], self.daten["fragen"].values())
        await self.mail.async_laden()
        self._steuer_umstellen()  # ab 1.66.0: Aufgaben „… vormerken“ übernimmt die Steuerliste – einmal für alle
        self.start = await async_start_daten_lesen(self.hass)
        await self.schutz.async_laden()
        await self.chats.async_laden()
        await self.ordnung.async_laden()

    def _direkte_umstellen(self) -> None:
        """1.35.0 führte direkt in Paperless angekommene Dokumente als Duplikat (in Paperless nichts ändern). Ab 1.36.0
        trägt der Assistent auch bei ihnen die Auswertung ein – schon ausgewertete holt der Takt nach."""
        for dok in self.daten["dokumente"].values():
            if dok.get("quelle") != QUELLE_PAPERLESS or not dok.get("duplikat"):
                continue
            dok["duplikat"] = False
            ((dok.get("schritte") or {}).get("paperless") or {})["duplikat"] = False
            if dok.get("auswertung") and not dok.get("paperless_stand"):
                dok["paperless_nachtragen"] = 0  # Zahl der Versuche

    def _alte_zeitueberschreitungen(self) -> None:
        """Bis 1.1.4 galt eine Datei nach 45 Minuten als Fehler, auch wenn sie nur in der Warteschlange von Paperless
        stand. Solche Dateien werden wieder nachgefragt (siehe _abgelaufene_pruefen)."""
        for dok in self.daten["dokumente"].values():
            s = (dok.get("schritte") or {}).get("paperless") or {}
            if dok.get("status") == "fehler" and s.get("kennung") and not s.get("ok") and not s.get("aufgegeben") \
                    and not s.get("abgelaufen") and str(dok.get("fehler") or "").startswith(
                        "Paperless hat die Datei nach 45 Minuten"):
                s["abgelaufen"] = str(s.get("gesendet") or dok.get("hochgeladen") or "")

    async def async_start(self) -> None:
        self._abmelden.append(self.lernen.start())
        self._abmelden.append(async_track_time_interval(self.hass, self._takt, timedelta(seconds=TAKT_S)))
        # nach dem Start: liegengebliebene Schritte fortsetzen, wenn Paperless und WebDAV geladen sind
        self._abmelden.append(async_call_later(self.hass, 45, self._takt))
        # nach jedem Import in peBs Kontoauszüge alle Rechnungen abgleichen – und einmal kurz nach dem Start
        self._abmelden.append(self.hass.bus.async_listen(KONTOAUSZUEGE_EREIGNIS, self._kontoauszug_importiert))
        self._abmelden.append(async_call_later(self.hass, ABGLEICH_START_S, self._abgleich_nach_start))
        # Import-Ordner in Synology Drive jede Minute ansehen; Karten der anderen Integrationen in den Dashboards finden
        self._abmelden.append(async_track_time_interval(self.hass, self.post.pruefen,
                                                        timedelta(seconds=BEOBACHTEN_S)))
        self._abmelden.append(async_call_later(self.hass, 90, self.post.orte_laden))
        # einmal nach dem Update auf 1.57.1: „Tankbeleg erkannt“ im Fahrtenbuch nachsehen (wenn es gestartet ist)
        self._abmelden.append(async_call_later(self.hass, 150, self.post.fahrtenbuch_abgleichen))
        # Paperless alle 2 Minuten nach Dokumenten fragen, die ohne den Assistenten dort ankamen (erstmals nach 1 Min.)
        self._abmelden.append(async_track_time_interval(self.hass, self.pl_eingang.pruefen,
                                                        timedelta(seconds=PAPERLESS_EINGANG_S)))
        self._abmelden.append(async_call_later(self.hass, 60, self.pl_eingang.pruefen))
        self.mail.starten()  # Postfach: alle 10 Minuten und bei jeder neuen Mail laut IMAP-Integration
        self._abmelden += self.verbund.starten()  # peBs-Verbund: Einträge der Integrationen holen (ab 1.69.0)
        self._abmelden += self.ordnung.starten()
        self.chats.starten()  # Chat-Archiv: was in Drive fehlt, alle 15 Minuten nachholen (ab 1.100.0)
        # E-Rezepte aus dem Teilen-Menü der Home-Assistant-App (andere Freigaben bleiben unberührt)
        if self.opt.get(CONF_REZEPTE_TEILEN):
            self._abmelden.append(self.hass.bus.async_listen(TEILEN_EREIGNIS, self._geteilt))

    async def async_stop(self) -> None:
        self._stopp = True
        for abmelden in self._abmelden:
            abmelden()
        self._abmelden.clear()
        self.post.stoppen()
        self.mail.stoppen()
        self.chats.stoppen()
        self.ordnung.stoppen()
        if self._sofort_timer:
            self._sofort_timer()
            self._sofort_timer = None
        if self._abgleich_timer:
            self._abgleich_timer()
            self._abgleich_timer = None
        for abmelden in self._tag_timer.values():
            abmelden()
        self._tag_timer.clear()
        for aufgabe in list(self._laufend.values()):
            if hasattr(aufgabe, "cancel"):
                aufgabe.cancel()
        self._laufend.clear()
        await self._store.async_save(self.daten)
        await self.mail.async_sichern()
        await self.chats.async_sichern()

    @callback
    def _speichern(self, eintrag: dict[str, Any] | None = None) -> None:
        """Liste speichern und die Karte benachrichtigen – bei einer Mail (eintrag) die Mail-Liste."""
        if eintrag is not None and eintrag.get("mail"):
            self.mail.speichern()
            return
        self._rezepte_melden()
        self._store.async_delay_save(lambda: self.daten, 2)
        async_dispatcher_send(self.hass, SIGNAL_NEU)

    def _rezepte_melden(self) -> None:
        """peBs Medikamente: Wechselt ein Rezept auf „eingelöst“ (oder zurück auf „offen“), bucht peBs Medikamente den
        Zugang in den Bestand bzw. nimmt ihn zurück (Dienst pebs_medikamente.rezept). Gemeldet werden nur echte
        Wechsel (Marke med_status) – nichts, was schon vorher eingelöst war oder als eingelöst angelegt wird."""
        da = self.hass.services.has_service(MEDIKAMENTE_DOMAIN, MEDIKAMENTE_REZEPT)
        for r in self.daten["rezepte"].values():
            status = r.get("status") or "offen"
            if "med_status" not in r:
                r["med_status"] = status
                continue
            if r["med_status"] == status:
                continue
            r["med_status"] = status
            if not da:
                continue
            daten = {"id": r["id"], "status": status,
                     **{k: r.get(k) or "" for k in ("medikament", "menge", "fuer", "art", "dosierung")}}
            if r.get("dokument"):  # ab 1.119.0: das Dokument steht dann in der Frage „Für wen – zu welchem Artikel?“
                dok = self.daten["dokumente"].get(r["dokument"]) or {}
                daten["dokument"] = r["dokument"]
                if dok.get("paperless_id"):
                    daten["paperless_id"] = dok["paperless_id"]
            self.entry.async_create_background_task(self.hass, self._rezept_an_medikamente(r["id"], daten),
                                                    name=f"{DOMAIN}_rezept_{r['id']}")

    async def _rezept_an_medikamente(self, rezept_id: str, daten: dict[str, Any]) -> None:
        try:
            antwort = await self.hass.services.async_call(MEDIKAMENTE_DOMAIN, MEDIKAMENTE_REZEPT, daten,
                                                          blocking=True, return_response=True)
        except Exception as err:  # noqa: BLE001 - ein Fehler dort darf die Rezeptliste nicht aufhalten
            _LOGGER.warning("peBs Assistent: peBs Medikamente hat das Rezept nicht übernommen: %s", err)
            antwort = {"ok": False, "fehler": str(err)}
        r = self.daten["rezepte"].get(rezept_id)
        if r is None:
            return
        a = antwort if isinstance(antwort, dict) else {}
        text = txt(a.get("text") or ("" if a.get("ok") else f"peBs Medikamente: {a.get('fehler') or 'nicht erreichbar'}"),
                   200)
        if text:
            r["bestand"] = {"text": text, "zeit": _iso(), "gebucht": bool(a.get("gebucht")), "fehler": not a.get("ok")}
        else:
            r.pop("bestand", None)
        self._speichern()

    # ------------------------------------------------------------ Hilfen

    def _eingang(self, *teile: str) -> str:
        return self.hass.config.path(ORDNER, "eingang", *teile)

    def _paperless(self) -> Paperless | None:
        zugang = paperless_zugang(self.hass, self.opt.get(CONF_PAPERLESS) or None)
        return Paperless(self.hass, zugang) if zugang else None

    def _webdav(self) -> WebDav | None:
        if self.opt.get(CONF_WEBDAV) == KEIN:
            return None
        zugang = webdav_zugang(self.hass, self.opt.get(CONF_WEBDAV) or None)
        return WebDav(self.hass, zugang) if zugang else None

    @property
    def import_ordner(self) -> str:
        return abs_pfad(self.opt.get(CONF_IMPORT_ORDNER) or STANDARD[CONF_IMPORT_ORDNER])

    @property
    def ablage_wurzel(self) -> str:
        return abs_pfad(self.opt.get(CONF_ABLAGE_WURZEL) or STANDARD[CONF_ABLAGE_WURZEL])

    @property
    def import_rel(self) -> str:
        """Import-Ordner relativ zur Ablage-Wurzel ("" wenn er nicht darunter liegt)."""
        if ist_unter(self.import_ordner, self.ablage_wurzel):
            return self.import_ordner[len(self.ablage_wurzel.rstrip("/")):].strip("/")
        return ""

    async def ablage_bereiche(self, neu: bool = False) -> list[dict[str, Any]]:
        """Weitere Ablage-Bereiche aus peBs Ordnerstruktur, z. B. ein gemeinsamer Ordner – ohne die eigene Ablage:
        [{name, wurzel, gemeinsam, struktur}]. Leer, wenn peBs Ordnerstruktur fehlt oder keinen zweiten Bereich hat."""
        merk = self._bereiche
        if merk and not neu and time.monotonic() - merk[0] < ABLAGEORTE_S:
            return merk[1]
        aus: list[dict[str, Any]] = []
        if self.hass.services.has_service(ORDNERSTRUKTUR, "ablageorte"):
            try:
                antwort = await self.hass.services.async_call(ORDNERSTRUKTUR, "ablageorte", {}, blocking=True,
                                                              return_response=True)
            except Exception as err:  # noqa: BLE001 – ohne weitere Bereiche geht es mit der eigenen Ablage weiter
                _LOGGER.debug("peBs Assistent: Ablageorte von peBs Ordnerstruktur nicht lesbar: %s", err)
                antwort = None
            eigene = self.ablage_wurzel.rstrip("/")
            for b in (antwort or {}).get("bereiche") or []:
                w = logik.wurzel_sauber(b.get("wurzel"))
                if not w or w == "/":
                    continue
                if w.rstrip("/") == eigene:
                    self._eigene_name = txt(b.get("name"), 80)
                    continue
                if ist_unter(eigene, w) or ist_unter(w, eigene):
                    continue  # überschneidet sich mit der eigenen Ablage
                aus.append({"name": txt(b.get("name"), 80) or w.rsplit("/", 1)[-1], "wurzel": w,
                            "gemeinsam": bool(b.get("gemeinsam")), "struktur": bool(b.get("struktur"))})
        self._bereiche = (time.monotonic(), aus)
        return aus

    def _ablage_abs(self, ordner: str) -> str:
        """Zielordner als Pfad auf dem WebDAV-Server: „/…“ (weiterer Bereich) bleibt, sonst unter der Ablage-Wurzel."""
        return ordner if str(ordner).startswith("/") else abs_pfad(self.ablage_wurzel, ordner)

    def _ablage_rel(self, pfad: str) -> str:
        """Gegenstück: unter der Ablage-Wurzel relativ, in einem weiteren Bereich der vollständige Pfad."""
        if ist_unter(pfad, self.ablage_wurzel):
            return pfad[len(self.ablage_wurzel.rstrip("/")):].strip("/")
        return pfad

    def _ordner_cache_leeren(self) -> None:
        for schluessel in [k for k in self._cache if k == "ordner" or k.startswith("ordner:")]:
            self._cache.pop(schluessel, None)

    @property
    def einsortieren(self) -> str:
        wert = self.opt.get(CONF_EINSORTIEREN)
        return wert if wert in EINSORTIEREN_ARTEN else EINSORTIEREN_AUS

    def _dok(self, dok_id: Any) -> dict[str, Any] | None:
        return self.daten["dokumente"].get(str(dok_id or ""))

    def _eintrag(self, kennung: Any) -> dict[str, Any] | None:
        """Dokument – oder Mail (Kennung m…): Aufgaben, Rückfragen und Vergleich laufen bei beiden gleich."""
        kennung = str(kennung or "").strip()
        return self._dok(kennung) or (self.mail.mail(kennung) if ML.ist_mail_id(kennung.lower()) else None)

    def _sortiert(self) -> list[dict[str, Any]]:
        return sorted(self.daten["dokumente"].values(), key=lambda d: d.get("hochgeladen") or "")

    @staticmethod
    def _wartet(dok: dict[str, Any]) -> bool:
        return dok.get("status") == "wartet"

    def _haushalt(self) -> list[str]:
        namen = []
        for zustand in self.hass.states.async_all("person"):
            name = str(zustand.attributes.get("friendly_name") or zustand.entity_id.split(".", 1)[-1])
            if name and name not in namen:
                namen.append(name)
        return sorted(namen)

    def _geburtsdaten(self) -> dict[str, str]:
        """Ab 1.70.0: hinterlegte Geburtsdaten (Name → JJJJ-MM-TT), nur gültige."""
        return logik.geburtsdaten_sauber((self.daten.get("haushalt") or {}).get("geburtsdaten"), dt_util.now().date())

    def _personen(self) -> list[dict[str, Any]]:
        """Ab 1.70.0, für Claude: Personen im Haushalt mit Geburtsdatum und Alter (logik.personen_fuer_claude)."""
        return logik.personen_fuer_claude(self._haushalt(), self._geburtsdaten(), dt_util.now().date())

    def _geburtsdaten_setzen(self, roh: Any) -> tuple[bool, str]:
        """Geburtsdaten aus der Karte übernehmen: Name → Datum ("" entfernt); nur Personen im Haushalt.
        → (geändert, Fehlertext). Gespeichert in daten["haushalt"], nicht in den Optionen (kein Neuladen)."""
        if not isinstance(roh, dict):
            return False, "Geburtsdaten: Name → Datum (JJJJ-MM-TT)."
        heute = dt_util.now().date()
        haushalt = set(self._haushalt())
        jetzt = dict(self._geburtsdaten())
        neu = dict(jetzt)
        for name, wert in roh.items():
            n = txt(name, 60)
            if n not in haushalt:
                return False, f"„{n}“ ist keine Person in Home Assistant."
            d = logik.geburtsdatum_sauber(wert, heute)
            if d is None:
                return False, f"Geburtsdatum für {n}: bitte ein Datum aus der Vergangenheit (TT.MM.JJJJ)."
            if d:
                neu[n] = d
            else:
                neu.pop(n, None)
        if neu == jetzt:
            return False, ""
        self.daten.setdefault("haushalt", {})["geburtsdaten"] = neu
        self._speichern()
        return True, ""

    async def _namen(self, art: str, pl: Paperless, *, neu: bool = False) -> dict[str, int]:
        eintrag = self._cache.get(art)
        if eintrag and not neu and time.monotonic() - eintrag[0] < CACHE_S:
            return eintrag[1]
        namen = await pl.namen(art)
        self._cache[art] = (time.monotonic(), namen)
        return namen

    async def _name_id(self, pl: Paperless, art: str, name: str, *, anlegen: bool, auto: bool) -> int | None:
        name = txt(name, 128)
        if not name:
            return None
        nr = logik.name_finden(await self._namen(art, pl), name)
        if nr is None:
            nr = logik.name_finden(await self._namen(art, pl, neu=True), name)
        if nr is None and anlegen:
            try:
                nr = await pl.anlegen(art, name, auto=auto)
            except QuellenFehler:
                # Gleichzeitig anderswo angelegt (Paperless lehnt den doppelten Namen ab)? Dann den vorhandenen nehmen.
                nr = logik.name_finden(await self._namen(art, pl, neu=True), name)
                if nr is None:
                    raise
            self._cache.pop(art, None)
        return nr

    # ------------------------------------------------------------ Hochladen

    async def async_hochladen(self, inhalt: bytes, name: str, *, stapel: str = "", nr: int = 1, anzahl: int = 1,
                              titel: str = "", von: str = "", quelle: str = "karte", ziel: str = "",
                              herkunft: dict[str, str] | None = None) -> dict[str, Any]:
        """ziel: Integration, aus deren Karte hochgeladen wurde (z. B. „fahrtenbuch“) – sie bekommt das Dokument gleich
        nach der Texterkennung; herkunft: Seite, auf die der Link „zurück“ am Dokument führt."""
        name = dateiname_sauber(name or "Dokument")
        ziel = ziel if ziel in ZIELE_AUSWERTUNG else ""
        if endung(name) not in ERLAUBTE_ENDUNGEN:
            return {"ok": False, "fehler": f"Dateityp „{endung(name) or 'ohne Endung'}“ wird nicht unterstützt "
                                          "(PDF, Fotos, Text, Office-Dateien)."}
        if not inhalt:
            return {"ok": False, "fehler": "Die Datei ist leer."}
        titel = txt(titel, 120)
        if not stapel or anzahl <= 1:
            dok = await self._anlegen(inhalt, name, titel, von, quelle=quelle, ziel=ziel, herkunft=herkunft)
            erg = {"ok": True, "fertig": True, "id": dok["id"], "status": dok["status"]}
            if dok.get("art_fest") == "finanzguru":
                erg["erkannt"] = "Finanzguru-Export erkannt – geht an peBs Kontoauszüge, nicht an Paperless"
            return erg
        if not re.fullmatch(r"[a-z0-9]{8,32}", stapel):
            return {"ok": False, "fehler": "Ungültige Stapel-Kennung."}
        if anzahl > MAX_STAPEL_TEILE:
            return {"ok": False, "fehler": f"Höchstens {MAX_STAPEL_TEILE} Seiten je Dokument."}
        if not 1 <= nr <= anzahl:
            return {"ok": False, "fehler": "Ungültige Seitennummer."}
        st = self.daten["stapel"].setdefault(stapel, {"anzahl": anzahl, "teile": {}, "seit": _iso(),
                                                      "titel": titel, "von": von, "ziel": ziel,
                                                      "herkunft": herkunft})
        ordner = self._eingang(f"stapel-{stapel}")
        await self.hass.async_add_executor_job(dateien.schreiben, os.path.join(ordner, f"{nr:03d}-{name}"), inhalt)
        st["teile"][str(nr)] = name
        if len(st["teile"]) < int(st["anzahl"]):
            self._speichern()
            return {"ok": True, "fertig": False, "fehlen": int(st["anzahl"]) - len(st["teile"])}
        self.daten["stapel"].pop(stapel, None)
        try:
            pfade = await self.hass.async_add_executor_job(dateien.teile_liste, ordner)
            teile = [(os.path.basename(p)[4:], await self.hass.async_add_executor_job(dateien.lesen, p))
                     for p in pfade]
            pdf = await self.hass.async_add_executor_job(zusammenfuegen, teile, self.schutz.paare())
        except ZusammenfuegenFehler as err:
            self._speichern()
            return {"ok": False, "fehler": str(err)}
        finally:
            await self.hass.async_add_executor_job(dateien.ordner_loeschen, ordner)
        jetzt = dt_util.now()
        dok_name = dateiname_sauber(st.get("titel") or f"Scan {jetzt:%Y-%m-%d %H-%M}", ".pdf")
        dok = await self._anlegen(pdf, dok_name, st.get("titel") or "", st.get("von") or von,
                                  seiten_hochgeladen=len(teile), quelle=quelle, ziel=st.get("ziel") or ziel,
                                  herkunft=st.get("herkunft") or herkunft)
        return {"ok": True, "fertig": True, "id": dok["id"], "status": dok["status"], "seiten": len(teile)}

    async def _anlegen(self, inhalt: bytes, name: str, titel: str, von: str, seiten_hochgeladen: int = 1, *,
                       quelle: str = "karte", drive_pfad: str = "", ziel: str = "",
                       herkunft: dict[str, str] | None = None, paperless_id: int | None = None,
                       zusatz: dict[str, Any] | None = None) -> dict[str, Any]:
        """Dokument anlegen und verarbeiten. quelle: karte | dienst | drive (Datei liegt schon im Import-Ordner,
        drive_pfad) | drive-ordner (aus einem Unterordner des Import-Ordners) | paperless (kam direkt in Paperless an,
        paperless_id – nichts hochladen, die Auswertung trägt dort ein); zusatz: weitere Felder, z. B. aus_paperless."""
        dok_id = logik.neue_id()
        lokal = self._eingang(dok_id, name)
        await self.hass.async_add_executor_job(dateien.schreiben, lokal, inhalt)
        dok = {
            "id": dok_id, "name": name, "titel_eingabe": titel, "mime": mime_von(name), "groesse": len(inhalt),
            "seiten_hochgeladen": seiten_hochgeladen, "hochgeladen": _iso(), "von": von, "status": "neu",
            "schritte": {}, "lokal": lokal, "paperless_id": None, "duplikat": False, "drive_pfad": "",
            "auswertung": None, "aufgaben": [], "ablage": {}, "fehler": "", "warnung": "", "starts": 0,
            "quelle": quelle, "sha256": hashlib.sha256(inhalt).hexdigest(), "weitergaben": [],
        }
        if ziel:
            dok["ziel_hinweis"] = ziel
        if herkunft:
            dok["herkunft"] = herkunft
        if paperless_id is not None:
            dok["paperless_id"] = int(paperless_id)
        if zusatz:
            dok.update({k: v for k, v in zusatz.items() if k not in dok})
        if dok.get("altbestand"):  # ab 1.56.0: Altbestand bleibt nur in Paperless – keine Kopie nach Drive
            dok["schritte"]["drive"] = {"aus": True, "altbestand": True, "zeit": _iso()}
        if logik.finanzguru_erkennen(name, inhalt):  # geht an peBs Kontoauszüge – nicht an Paperless und Claude
            dok.update(art_fest="finanzguru", titel_eingabe=titel or logik.finanzguru_titel(name))
        elif endung(name) == ".pdf" and wahr(self.opt.get(CONF_TEXTEBENE, True)) and not dok.get("altbestand"):
            dok["textebene"] = {"status": "offen"}  # ab 1.49.0: nach Paperless die Textebene prüfen (_schritt_text)
        if drive_pfad:
            dok["drive_pfad"] = drive_pfad
            if quelle == "drive" and not dok.get("art_fest"):  # liegt schon im Import-Ordner – keine Kopie nötig
                dok["schritte"]["drive"] = {"ok": True, "fehler": "", "zeit": _iso(), "vorhanden": True}
        self.daten["dokumente"][dok_id] = dok
        self._speichern()
        self._verarbeiten_planen(dok_id)
        return dok

    # ------------------------------------------------------------ Verarbeitung (Drive, Paperless)

    @callback
    def _verarbeiten_planen(self, dok_id: str) -> None:
        if dok_id in self._laufend or self._stopp:
            return
        self._laufend[dok_id] = True  # gleich belegen, damit kein zweiter Lauf startet
        aufgabe = self.entry.async_create_background_task(
            self.hass, self._verarbeiten(dok_id), f"pebs_assistent {dok_id}")
        if self._laufend.get(dok_id) is True:  # sonst schon fertig (sofort gestartet und beendet)
            self._laufend[dok_id] = aufgabe

    async def _verarbeiten(self, dok_id: str) -> None:
        dok = self._dok(dok_id)
        try:
            if dok is None:
                return
            if dok.get("art_fest") == "finanzguru":  # Finanzguru-Export: an peBs Kontoauszüge, nicht an Paperless
                await self.post.kontoauszuege(dok)
                return
            if not await self.schutz.schritt(dok):  # ab 1.57.0: PDF mit Passwort, keins passt – wartet
                return
            await self._schritt_drive(dok)
            await self._schritt_paperless(dok)
            if self._dok(dok_id) is None:  # ab 1.87.0: war eine Dublette und ist schon weg
                return
            await self._verkleinert_ersetzen(dok)  # war sie Paperless zu groß: die kleinere Fassung nach Drive
            await self.schutz.ersetzen(dok)  # hat es eine alte Fassung mit Passwort ersetzt: die alte weg
            await self._schritt_text(dok)
        except asyncio.CancelledError:
            raise
        except Exception as err:  # noqa: BLE001 – Fehler gehören in die Liste, nicht ins Nichts
            _LOGGER.exception("peBs Assistent: Verarbeitung von %s fehlgeschlagen", dok_id)
            if dok is not None:
                dok.update(status="fehler", fehler=f"Unerwarteter Fehler: {type(err).__name__}: {err}"[:300])
        finally:
            self._laufend.pop(dok_id, None)
            if dok is not None:
                await self._lokal_aufraeumen(dok)
                self._speichern()

    async def _lokale_datei(self, dok: dict[str, Any]) -> bytes | None:
        """Hochgeladene Datei – liegt sie nicht mehr im Eingang, das Original aus Paperless oder (ab 1.93.0, solange es
        dort noch nicht ist) die Datei aus Synology Drive."""
        if dok.get("lokal") and await self.hass.async_add_executor_job(dateien.vorhanden, dok["lokal"]):
            return await self.hass.async_add_executor_job(dateien.lesen, dok["lokal"])
        pl = self._paperless()
        if pl and dok.get("paperless_id") and not dok.get("duplikat"):
            inhalt, _typ, _name = await pl.laden(dok["paperless_id"], original=True)
            return inhalt
        wd = self._webdav()
        if wd and not dok.get("paperless_id") and dok.get("drive_pfad") and \
                ((dok.get("schritte") or {}).get("drive") or {}).get("ok"):
            return await wd.laden(str(dok["drive_pfad"]), MAX_DRIVE_BYTES) or None
        return None

    async def _anders_senden(self, dok: dict[str, Any], s: dict[str, Any], ergebnis: str) -> bool:
        """Paperless konnte die Datei nicht verarbeiten – lässt sich das hier beheben? True = noch einmal senden.
        - Bild zu groß (zu_gross.py): Datei verkleinern, höchstens VERKLEINERN_VERSUCHE Mal.
        - Office-Datei nicht in ein PDF umgewandelt: nach einer Pause noch einmal, höchstens OFFICE_VERSUCHE Mal."""
        if zu_gross.umwandlung_fehlt(ergebnis):
            versuche = int(s.get("office_versuche") or 0)
            if versuche >= OFFICE_VERSUCHE:
                return False
            dok["schritte"]["paperless"] = {"office_versuche": versuche + 1, "fehler": ergebnis[:300]}
            self._speichern()
            await asyncio.sleep(OFFICE_PAUSE_S if self.warte_pause >= 1 else 0)
            return not self._stopp
        zahlen = zu_gross.meldung(ergebnis)
        if zahlen is None:
            return False
        v = dok.get("verkleinert") or {}
        if int(v.get("versuche") or 0) >= VERKLEINERN_VERSUCHE:
            return False
        try:
            inhalt = await self._lokale_datei(dok)
            if not inhalt:
                return False
            klein, was = await self.hass.async_add_executor_job(zu_gross.verkleinern, inhalt, *zahlen)
        except (QuellenFehler, zu_gross.ZuGrossFehler) as err:
            dok["verkleinert"] = {**v, "status": "fehler", "hinweis": str(err)[:300], "zeit": _iso()}
            return False
        if not dok.get("lokal"):
            dok["lokal"] = self._eingang(dok["id"], dok["name"])
        await self.hass.async_add_executor_job(dateien.schreiben, dok["lokal"], klein)
        dok["verkleinert"] = {
            "status": "offen", "versuche": int(v.get("versuche") or 0) + 1, "zeit": _iso(),
            "art": "bild" if "bild" in (was, v.get("art")) else was,
            "pixel": v.get("pixel") or zahlen[0], "erlaubt": zahlen[1],
            "groesse_vorher": v.get("groesse_vorher") or len(inhalt), "groesse": len(klein),
            "sha256_vorher": v.get("sha256_vorher") or hashlib.sha256(inhalt).hexdigest(),
            "sha256": hashlib.sha256(klein).hexdigest()}
        dok["groesse"] = len(klein)
        dok["schritte"]["paperless"] = {}
        self._speichern()
        _LOGGER.info("peBs Assistent: %s war Paperless zu groß (%s Megapixel) – verkleinert, neuer Versuch", dok["id"],
                     zu_gross.megapixel(zahlen[0]))
        return True

    async def _verkleinert_ersetzen(self, dok: dict[str, Any]) -> None:
        """Sobald Paperless die kleinere Fassung hat: die zu große Datei in Drive durch sie ersetzen – nur, wenn dort noch
        genau die alte liegt."""
        v = dok.get("verkleinert") or {}
        s = dok.get("schritte") or {}
        if v.get("status") != "offen" or not (s.get("paperless") or {}).get("ok"):
            return
        if dok.get("duplikat") or not (s.get("drive") or {}).get("ok") or not dok.get("drive_pfad"):
            return
        wd = self._webdav()
        if wd is None:
            return
        try:
            klein = await self._lokale_datei(dok)
            if not klein or hashlib.sha256(klein).hexdigest() != v.get("sha256"):
                raise QuellenFehler("Die verkleinerte Fassung ist nicht mehr da.")
            async with self._sem:  # nicht gleichzeitig einsortieren
                pfad = str(dok["drive_pfad"])
                da = hashlib.sha256(await wd.laden(pfad, MAX_DRIVE_BYTES)).hexdigest()
                if da == v["sha256"]:
                    v["status"] = "ersetzt"
                elif da != v.get("sha256_vorher"):
                    v.update(status="geaendert")  # hat inzwischen jemand geändert – bleibt, wie sie ist
                else:
                    ordner, name = pfad.rsplit("/", 1)
                    if ordner.rstrip("/") == self.import_ordner.rstrip("/"):
                        self.post.eigene_datei(name)  # die neue Fassung nicht als neue Datei importieren
                    await wd.hochladen(pfad, klein, dok.get("mime") or mime_von(name))
                    v["status"] = "ersetzt"
        except QuellenFehler as err:
            v["hinweis"] = str(err)[:200]
            dok["warnung"] = VERKLEINERT_WARNUNG
            self._speichern()
            return
        v.pop("hinweis", None)
        if dok.get("warnung") == VERKLEINERT_WARNUNG:
            dok["warnung"] = ""
        self._speichern()

    async def _schritt_drive(self, dok: dict[str, Any]) -> None:
        s = dok["schritte"].setdefault("drive", {})
        if dok.get("altbestand"):  # ab 1.56.0: Altbestand bleibt nur in Paperless
            s.update(aus=True, altbestand=True)
            return
        wd = self._webdav()
        if wd is None:
            s.update(aus=True)
            return
        s.pop("aus", None)
        if s.get("ok") or int(s.get("versuche") or 0) >= MAX_DRIVE_VERSUCHE:
            return
        if dok["status"] == "neu":
            dok["status"] = "drive"
            self._speichern()
        try:
            inhalt = await self._lokale_datei(dok)
            if inhalt is None:
                s.update(fehler="Die hochgeladene Datei ist nicht mehr vorhanden.", versuche=MAX_DRIVE_VERSUCHE)
                dok["warnung"] = "Synology Drive: Die hochgeladene Datei ist nicht mehr vorhanden."
                return
            async with self._sem:
                ordner = self.import_ordner
                await wd.ordner_anlegen(ordner)
                name = frei_name(dateiname_sauber(dok["name"]), await wd.namen(ordner))
                ziel = f"{ordner.rstrip('/')}/{name}"
                self.post.eigene_datei(name)  # die eigene Kopie im Import-Ordner nicht noch einmal importieren
                await wd.hochladen(ziel, inhalt, dok.get("mime") or mime_von(name))
        except QuellenFehler as err:
            s.update(ok=False, fehler=str(err), versuche=int(s.get("versuche") or 0) + 1, zeit=_iso())
            dok["warnung"] = f"Synology Drive: {err}"
            return
        s.update(ok=True, fehler="", zeit=_iso())
        dok["drive_pfad"] = ziel
        if str(dok.get("warnung") or "").startswith("Synology Drive"):
            dok["warnung"] = ""

    async def _schritt_paperless(self, dok: dict[str, Any]) -> None:
        s = dok["schritte"].setdefault("paperless", {})
        if s.get("ok") or s.get("aufgegeben"):
            return
        pl = self._paperless()
        if pl is None:
            dok.update(status="fehler", fehler="Paperless-ngx ist in Home Assistant nicht eingerichtet.")
            return
        if dok.get("quelle") == QUELLE_PAPERLESS and dok.get("paperless_id"):
            # kam direkt in Paperless an: nichts hochladen – die Auswertung trägt dort ein wie bei eigenen Uploads
            dok["duplikat"] = False
            s.update(ok=True, duplikat=False, fertig=_iso(), fehler="", gefunden_ueber="paperless",
                     sha256=dok.get("sha256") or "")
            await self._paperless_fertig(dok, pl)
            return
        if not s.get("kennung"):
            dok["status"] = "paperless"
            self._speichern()
            try:
                inhalt = await self._lokale_datei(dok)
                if inhalt is None:
                    s.update(aufgegeben=True)
                    dok.update(status="fehler", fehler="Die hochgeladene Datei ist nicht mehr vorhanden – bitte "
                                                       "neu hochladen.")
                    return
                md5, sha = hashlib.md5(inhalt).hexdigest(), hashlib.sha256(inhalt).hexdigest()  # noqa: S324
                s.update(md5=md5, sha256=sha)
                try:
                    vorhanden = await pl.suche_pruefsumme(sha, md5)
                except QuellenFehler:
                    vorhanden = None
                if vorhanden:  # schon in Paperless – nicht doppelt ablegen, dort nichts ändern
                    dok.update(paperless_id=vorhanden, duplikat=True)
                    s.update(ok=True, duplikat=True, fertig=_iso(), fehler="", gefunden_ueber="pruefsumme")
                    await self._paperless_fertig(dok, pl)
                    return
                async with self._sem:
                    tags = []
                    if self.opt.get(CONF_IMPORT_TAG):
                        tag = await self._name_id(pl, "tags", self.opt[CONF_IMPORT_TAG], anlegen=True, auto=False)
                        tags = [tag] if tag is not None else []
                    titel = logik.paperless_titel(dok.get("titel_eingabe") or os.path.splitext(dok["name"])[0])
                    kennung = await pl.senden(inhalt, dok["name"], dok.get("mime") or mime_von(dok["name"]),
                                              titel, tags)
            except QuellenFehler as err:
                s["versuche"] = int(s.get("versuche") or 0) + 1
                dok.update(status="fehler", fehler=f"Paperless: {err}")
                return
            s.update(kennung=kennung, gesendet=_iso(), fehler="")
            self._speichern()
        dok["status"] = "paperless"
        await self._paperless_warten(dok, pl)

    async def _paperless_warten(self, dok: dict[str, Any], pl: Paperless) -> None:
        """Auf die Texterkennung warten. Paperless arbeitet die Dateien nacheinander ab: Solange es eine Datei in der
        Warteschlange oder beim Lesen meldet, wird weiter gewartet (Grenzen: logik.paperless_abgelaufen)."""
        s = dok["schritte"]["paperless"]
        pause = self.warte_pause
        while not self._stopp:
            jetzt = dt_util.now()
            try:
                stand = await pl.verarbeitung(str(s["kennung"]))
            except QuellenFehler as err:
                stand = None
                s["fehler"] = str(err)
            zustand = logik.verarbeitung_stand(stand)
            if stand:
                s["antwort"] = {str(k): str(v)[:300] for k, v in list(stand.items())[:25]}
                s.update(gesehen=_iso(jetzt), fehler="")
            if zustand == "fertig":
                bezug = logik.verarbeitung_dokument(stand)
                if bezug is not None:
                    s["gefunden_ueber"] = "verarbeitung"
                else:
                    bezug = await self._nach_pruefsumme(dok, pl)
                if bezug is None:
                    s.update(aufgegeben=True)
                    dok.update(status="fehler", fehler="Paperless meldet Erfolg, das Dokument ist dort aber nicht "
                                                        "zu finden.")
                    return
                dok["paperless_id"] = int(bezug)
                s.update(ok=True, fertig=_iso(), fehler="", stand="fertig")
                await self._paperless_fertig(dok, pl)
                return
            if zustand == "fehler":
                ergebnis = logik.verarbeitung_meldung(stand)
                alt = None
                if logik.ist_duplikat(ergebnis):
                    alt = logik.duplikat_id(ergebnis) or logik.verarbeitung_dokument(stand)
                if logik.ist_duplikat(ergebnis) and not alt:
                    alt = await self._nach_pruefsumme(dok, pl)
                if alt and "trash" in ergebnis.lower():
                    s.update(aufgegeben=True, fehler=ergebnis[:500])
                    dok.update(paperless_id=alt, duplikat=True, status="fehler",
                               fehler=f"Das Dokument liegt in Paperless schon im Papierkorb (#{alt}) – dort "
                                      "wiederherstellen oder endgültig löschen und dann neu hochladen.")
                    return
                if alt:
                    dok.update(paperless_id=alt, duplikat=True)
                    s.update(ok=True, duplikat=True, fertig=_iso(), fehler="")
                    await self._paperless_fertig(dok, pl)
                    return
                if await self._anders_senden(dok, s, ergebnis):  # verkleinert bzw. zweiter Anlauf für Office
                    await self._schritt_paperless(dok)
                    return
                s = dok["schritte"]["paperless"]
                s.update(aufgegeben=True, fehler=ergebnis[:500])
                grund = zu_gross.erklaeren(ergebnis, (dok.get("verkleinert") or {}).get("hinweis") or "")
                dok.update(status="fehler", fehler="Paperless konnte die Datei nicht verarbeiten: "
                                                    + (grund or txt(ergebnis, 300) or "ohne Begründung"))
                return
            if zustand and zustand != s.get("stand"):  # wartet (Warteschlange) → liest (Texterkennung)
                s["stand"] = zustand
                if zustand == "liest":
                    s["begonnen"] = _iso(jetzt)
                self._speichern()
            abgelaufen = logik.paperless_abgelaufen(s, jetzt, ohne_nachricht_s=PAPERLESS_WARTEN_S,
                                                    lesen_s=PAPERLESS_LESEN_S, schlange_s=PAPERLESS_SCHLANGE_S)
            if abgelaufen:  # abgelaufen_bei: Stand, bei dem es hing ("" = Paperless hat nicht geantwortet)
                s.update(abgelaufen=_iso(jetzt), abgelaufen_bei=zustand)
                dok.update(status="fehler", fehler=abgelaufen)
                return
            await asyncio.sleep(pause)
            pause = min(30.0, pause * 1.5)

    # ------------------------------------------------------------ Textebene (ab 1.49.0)

    def _text_faellig(self, dok: dict[str, Any], jetzt: datetime | None = None) -> bool:
        """Textebene prüfen bzw. nachholen? Nur PDFs, die mit eingeschalteter Einstellung ankamen (Stand „offen“),
        sobald Paperless und Drive sie haben. Nach einem Fehler höchstens TEXTEBENE_VERSUCHE Mal – mit ``jetzt`` (Takt)
        erst, wenn seit dem letzten Versuch genug Zeit vergangen ist."""
        t = dok.get("textebene") or {}
        if t.get("status") != "offen" or self._stopp or not wahr(self.opt.get(CONF_TEXTEBENE, True)):
            return False
        s = dok.get("schritte") or {}
        if not (s.get("paperless") or {}).get("ok") or not dok.get("paperless_id"):
            return False
        if not (s.get("drive") or {}).get("ok") or not dok.get("drive_pfad"):
            return False
        versuche = int(t.get("versuche") or 0)
        if versuche >= TEXTEBENE_VERSUCHE:
            return False
        letzte = _zeit(t.get("zeit"))
        return jetzt is None or not versuche or letzte is None or \
            (jetzt - letzte).total_seconds() >= TEXTEBENE_WIEDERHOLEN_S * versuche

    @staticmethod
    def _text_ende(t: dict[str, Any], status: str, hinweis: str = "", *, wiederholbar: bool = False) -> None:
        """Endstand: vorhanden (hatte schon Text) | ersetzt | unveraendert (Grund in ``hinweis``)."""
        t.update(status=status, hinweis=hinweis, fertig=_iso(), fehler="", wiederholbar=wiederholbar)

    async def _schritt_text(self, dok: dict[str, Any]) -> None:
        """PDF mit Seiten ohne Text: die Datei in Drive durch die archivierte Fassung aus Paperless ersetzen, die dessen
        Texterkennung enthält – damit sich auch in Drive darin suchen und Text markieren lässt. Fehler (Paperless oder
        Drive nicht erreichbar) versucht der Takt später noch einmal; das Original bleibt immer in Paperless."""
        if not self._text_faellig(dok):
            return
        t = dok["textebene"]
        pl, wd = self._paperless(), self._webdav()
        if pl is None or wd is None:
            return
        t["zeit"] = _iso()
        try:
            await self._text_nachholen(dok, t, pl, wd)
        except QuellenFehler as err:
            t["versuche"] = int(t.get("versuche") or 0) + 1
            t["fehler"] = str(err)[:300]
            if t["versuche"] >= TEXTEBENE_VERSUCHE:
                self._text_ende(t, "unveraendert", f"Nicht geklappt: {err}"[:300], wiederholbar=True)
        self._speichern()

    async def _text_nachholen(self, dok: dict[str, Any], t: dict[str, Any], pl: Paperless, wd: WebDav) -> None:
        """Ersetzt wird nur, wenn alles passt:
        - Die Datei hat Seiten ohne Text (textebene.pruefen) – sonst Stand „vorhanden“.
        - In Paperless liegt genau diese Datei (MD5 des Originals) und eine archivierte Fassung.
        - Die Fassung lohnt sich (textebene.lohnt: gleiche Seitenzahl, keine Seite verliert Text, mindestens eine
          bekommt welchen).
        - In Drive liegt noch genau die geprüfte Datei – hat sie jemand geändert, bleibt sie, wie sie ist.
        Verschoben oder umbenannt wird nichts; während des Ersetzens kann nichts einsortiert werden (``_sem``)."""
        inhalt = None
        if dok.get("lokal") and await self.hass.async_add_executor_job(dateien.vorhanden, dok["lokal"]):
            inhalt = await self.hass.async_add_executor_job(dateien.lesen, dok["lokal"])
        if inhalt is None:  # später (Takt): die Datei aus Drive selbst
            inhalt = await wd.laden(str(dok.get("drive_pfad") or ""), MAX_DRIVE_BYTES)
        vorher = await self.hass.async_add_executor_job(textebene.pruefen, inhalt)
        t.update(seiten=int(vorher["seiten"]), ohne_text=len(vorher["ohne_text"]))
        if vorher["fehler"]:
            self._text_ende(t, "unveraendert", f"Nicht geprüft: {vorher['fehler']}.")
            return
        if not vorher["ohne_text"]:
            self._text_ende(t, "vorhanden")
            return
        meta = await pl.metadaten(dok["paperless_id"])
        if not meta:
            raise QuellenFehler("Paperless nennt keine Angaben zur Datei (Metadaten).")
        pruefsumme = str(meta.get("original_checksum") or "")
        if not pruefsumme or pruefsumme != hashlib.md5(inhalt).hexdigest():  # noqa: S324 – Paperless nennt MD5
            self._text_ende(t, "unveraendert", "In Paperless liegt nicht genau diese Datei – nichts ersetzt.")
            return
        if not meta.get("has_archive_version"):
            self._text_ende(t, "unveraendert", "Paperless hat keine Fassung mit Texterkennung angelegt.")
            return
        archiv, _typ, _name = await pl.laden(dok["paperless_id"])  # ohne original: die archivierte Fassung
        nachher = await self.hass.async_add_executor_job(textebene.pruefen, archiv)
        grund = textebene.lohnt(vorher, nachher)
        if grund:
            self._text_ende(t, "unveraendert", grund)
            return
        sha_vorher = hashlib.sha256(inhalt).hexdigest()
        async with self._sem:
            pfad = str(dok.get("drive_pfad") or "")  # erst jetzt lesen: kann inzwischen einsortiert worden sein
            jetzt_da = await wd.laden(pfad, MAX_DRIVE_BYTES)  # fehlt sie gerade, versucht es der Takt später
            if hashlib.sha256(jetzt_da).hexdigest() != sha_vorher:
                self._text_ende(t, "unveraendert", "Die Datei in Drive wurde inzwischen geändert – nichts ersetzt.")
                return
            ordner, name = pfad.rsplit("/", 1)
            if ordner.rstrip("/") == self.import_ordner.rstrip("/"):
                self.post.eigene_datei(name)  # die neue Fassung im Import-Ordner nicht als neue Datei importieren
            await wd.hochladen(pfad, archiv, "application/pdf")
        t.update(nachher_ohne=len(nachher["ohne_text"]), groesse=len(archiv),
                 sha256=hashlib.sha256(archiv).hexdigest())
        self._text_ende(t, "ersetzt")
        _LOGGER.info("peBs Assistent: Textebene von %s aus Paperless ergänzt (%s von %s Seiten ohne Text)",
                     dok["id"], len(vorher["ohne_text"]), vorher["seiten"])

    async def _abgelaufene_pruefen(self, jetzt: datetime) -> None:
        """Dateien, bei denen es in Paperless zu lange nicht weiterging, alle 15 Minuten noch einmal nachfragen
        (höchstens 2 Tage nach dem Senden). Hat sich ihr Stand geändert, geht es von selbst weiter."""
        pl: Paperless | None = None
        for dok in list(self.daten["dokumente"].values()):
            s = (dok.get("schritte") or {}).get("paperless") or {}
            if dok.get("status") != "fehler" or dok["id"] in self._laufend or not s.get("abgelaufen") or \
                    not s.get("kennung") or s.get("ok") or s.get("aufgegeben"):
                continue
            zuletzt = _zeit(s.get("nachgefragt") or s.get("abgelaufen"))
            gesendet = _zeit(s.get("gesendet"))
            if (zuletzt and (jetzt - zuletzt).total_seconds() < PAPERLESS_NACHFRAGEN_S) or \
                    (gesendet and jetzt - gesendet > timedelta(days=2)):
                continue
            pl = pl or self._paperless()
            if pl is None:
                return
            s["nachgefragt"] = _iso(jetzt)
            try:
                zustand = logik.verarbeitung_stand(await pl.verarbeitung(str(s["kennung"])))
            except QuellenFehler:
                continue
            if zustand and (zustand in ("fertig", "fehler") or zustand != (s.get("abgelaufen_bei") or "")):
                for schluessel in ("abgelaufen", "abgelaufen_bei", "nachgefragt"):
                    s.pop(schluessel, None)
                s["gesehen"] = _iso(jetzt)
                dok.update(status="paperless", fehler="")
                self._verarbeiten_planen(dok["id"])

    async def _paperless_nachtragen(self) -> None:
        """Direkt in Paperless angekommene Dokumente, die unter 1.35.0 schon ausgewertet wurden: Titel, Absender, Typ,
        Datum, Tags und Notiz jetzt in Paperless eintragen (je Dokument höchstens 5 Versuche)."""
        if self._paperless() is None:  # z. B. kurz nach dem Start noch nicht geladen – kein Versuch
            return
        for dok in list(self.daten["dokumente"].values()):
            versuche = dok.get("paperless_nachtragen")
            if versuche is None or dok["id"] in self._laufend or self._stopp:
                continue
            if not dok.get("auswertung") or dok.get("warte_auf_neu") or dok.get("paperless_stand") or \
                    int(versuche) >= 5:
                if dok.get("paperless_stand") or not dok.get("auswertung"):
                    dok.pop("paperless_nachtragen", None)  # erledigt bzw. die nächste Auswertung trägt ein
                continue
            erg = await self._paperless_eintragen(dok)
            if erg.get("ok"):
                dok.pop("paperless_nachtragen", None)
                self._tags_abgleichen_planen(dok["id"])
                _LOGGER.info("peBs Assistent: Auswertung von %s in Paperless nachgetragen", dok["id"])
            else:
                dok["paperless_nachtragen"] = int(versuche) + 1
            self._speichern()

    async def _nach_pruefsumme(self, dok: dict[str, Any], pl: Paperless) -> int | None:
        """Dokument in Paperless über die Prüfsumme der hochgeladenen Datei suchen."""
        s = dok["schritte"].setdefault("paperless", {})
        if not s.get("sha256") and dok.get("lokal") and await self.hass.async_add_executor_job(dateien.vorhanden,
                                                                                                dok["lokal"]):
            inhalt = await self.hass.async_add_executor_job(dateien.lesen, dok["lokal"])
            s.update(md5=hashlib.md5(inhalt).hexdigest(), sha256=hashlib.sha256(inhalt).hexdigest())  # noqa: S324
        seit = _zeit(s.get("gesendet") or dok.get("hochgeladen"))
        titel = logik.paperless_titel(dok.get("titel_eingabe") or os.path.splitext(dok["name"])[0])
        for _versuch in range(3):
            nr, weg = None, ""
            try:
                nr, weg = await pl.suche_pruefsumme(s.get("sha256") or "", s.get("md5") or ""), "pruefsumme"
                if nr is None and seit:
                    nr, weg = await pl.suche_neu(dok["name"], titel, seit - timedelta(minutes=2)), "name"
            except QuellenFehler as err:
                _LOGGER.debug("Suche nach dem Paperless-Dokument fehlgeschlagen: %s", err)
            if nr:
                s["gefunden_ueber"] = weg
                return nr
            await asyncio.sleep(self.warte_pause * 2)
        return None

    async def _paperless_fertig(self, dok: dict[str, Any], pl: Paperless) -> None:
        try:
            daten = await pl.dokument(dok["paperless_id"])
            inhalt = str(daten.get("content") or "").strip()
            dok["text_zeichen"] = len(inhalt)
            dok["zahlungsreferenzen"] = logik.zahlungsreferenzen(inhalt)  # ab 1.79.0, für den Zahlungsabgleich
            dok["seiten"] = daten.get("page_count")
            dok["paperless_titel"] = txt(daten.get("title"), 128)
        except QuellenFehler as err:
            _LOGGER.debug("Paperless-Dokument %s nicht lesbar: %s", dok.get("paperless_id"), err)
        else:
            if await self.dubletten.pruefen(dok, pl, daten):  # ab 1.87.0: vor Auswertung und Weitergabe
                return
        dok["fehler"] = ""
        dok["status"] = "wartet" if not dok.get("auswertung") or dok.get("warte_auf_neu") else (
            "abgelegt" if (dok.get("ablage") or {}).get("erledigt") else "ausgewertet")
        self._speichern()
        if dok["status"] == "wartet":
            self._sofort_planen()
        # das Fahrtenbuch erkennt Tankbelege selbst – ihm das Dokument gleich zeigen (nicht erst nach der Auswertung)
        fahrtenbuch = self.post.weitergabe(dok, "fahrtenbuch") or {}
        if fahrtenbuch.get("status") not in ("ok", "hinweis"):
            self.post.fahrtenbuch_anbieten(dok["id"])
        # aus der Karte einer Integration hochgeladen (z. B. Krankenkasse): ihr das Dokument gleich geben
        if dok.get("ziel_hinweis") in ZIELE_SOFORT:
            self.post.sofort_weitergeben(dok, dok["ziel_hinweis"])

    async def _lokal_aufraeumen(self, dok: dict[str, Any]) -> None:
        """Eingangsdatei löschen, sobald Paperless sie hat und Drive sie hat (oder Drive nicht genutzt wird) – beim
        Finanzguru-Export, sobald peBs Kontoauszüge ihn hat."""
        if not dok.get("lokal"):
            return
        s = dok.get("schritte") or {}
        drive = s.get("drive") or {}
        if (s.get("kontoauszuege") or {}).get("ok") or (
                (s.get("paperless") or {}).get("ok") and (drive.get("ok") or drive.get("aus"))):
            await self.hass.async_add_executor_job(dateien.ordner_loeschen, os.path.dirname(dok["lokal"]))
            dok["lokal"] = ""

    async def _takt(self, _jetzt: Any = None) -> None:
        """Alle 5 Minuten: liegengebliebene Schritte fortsetzen, Drive erneut versuchen, aufräumen."""
        if self._stopp:
            return
        jetzt = dt_util.now()
        for dok in list(self.daten["dokumente"].values()):
            if dok["id"] in self._laufend:
                continue
            s = dok.get("schritte") or {}
            drive = s.get("drive") or {}
            paperless = s.get("paperless") or {}
            if dok.get("status") in ("neu", "drive", "paperless"):
                self._verarbeiten_planen(dok["id"])
            elif dok.get("art_fest") == "finanzguru" and dok.get("status") == "fehler":
                ka = s.get("kontoauszuege") or {}  # z. B. peBs Kontoauszüge startete noch – ein paar Mal nachholen
                letzte = _zeit(ka.get("versucht"))
                if int(ka.get("versuche") or 0) < 3 and (
                        letzte is None or (jetzt - letzte).total_seconds() > WEITERGABE_WIEDERHOLEN_S):
                    dok.update(status="neu", fehler="")
                    self._verarbeiten_planen(dok["id"])
            elif not drive.get("ok") and not drive.get("aus") and drive.get("fehler") and \
                    int(drive.get("versuche") or 0) < MAX_DRIVE_VERSUCHE:
                letzte = _zeit(drive.get("zeit"))
                if letzte is None or jetzt - letzte > timedelta(minutes=5 * int(drive.get("versuche") or 1)):
                    self._verarbeiten_planen(dok["id"])
            elif self._text_faellig(dok, jetzt):  # ab 1.49.0: Textebene nach einem Fehler noch einmal
                self._verarbeiten_planen(dok["id"])
            elif dok.get("lokal") and paperless.get("ok"):
                hoch = _zeit(dok.get("hochgeladen"))
                if hoch and jetzt - hoch > timedelta(days=LOKAL_AUFHEBEN_TAGE):
                    await self.hass.async_add_executor_job(dateien.ordner_loeschen, os.path.dirname(dok["lokal"]))
                    dok["lokal"] = ""
        for dok in list(self.daten["dokumente"].values()):  # ab 1.76.0: Packung noch nicht bei peBs Medikamente
            stand = dok.get("packung_stand") or {}
            if stand.get("ok") is False and int(stand.get("versuche") or 0) < PACKUNG_VERSUCHE:
                await self._packung_melden(dok)
            stand = dok.get("geraete_stand") or {}
            if stand.get("ok") is False and int(stand.get("versuche") or 0) < GERAETE_VERSUCHE:
                await self._geraete_melden(dok)
        await self._abgelaufene_pruefen(jetzt)
        await self._paperless_nachtragen()
        try:  # ab 1.56.0: nächster Schub aus dem Altbestand, wenn er dran ist
            await self.altbestand.takt(jetzt)
        except Exception:  # noqa: BLE001 – der Takt soll weiterlaufen
            _LOGGER.exception("peBs Assistent: Altbestand – Schub fehlgeschlagen")
        await self.schutz.nachholen()  # ab 1.57.0: alte Fassung mit Passwort wegräumen, wenn es nicht gleich klappte
        self._steuer_planen()  # ab 1.66.0: Tag „Steuer“ und Feld „Steuerjahr“ in Paperless nachziehen
        letzter_abgleich = _zeit(self.daten["abgleich"].get("zeit"))
        if letzter_abgleich is None or (jetzt - letzter_abgleich).total_seconds() > ABGLEICH_ALLE_S:
            self._abgleich_planen()
        self._alte_abschliessen(jetzt)  # ab 1.94.0
        self._spaeter_wieder(jetzt.date())
        # unvollständige Stapel verwerfen
        for kennung, st in list(self.daten["stapel"].items()):
            seit = _zeit(st.get("seit"))
            if seit is None or (jetzt - seit).total_seconds() > STAPEL_WARTEN_S:
                self.daten["stapel"].pop(kennung, None)
                await self.hass.async_add_executor_job(dateien.ordner_loeschen, self._eingang(f"stapel-{kennung}"))
        # sehr alte, erledigte Dokumente aus der Liste nehmen (bleiben in Paperless und Drive)
        grenze = jetzt - timedelta(days=AUFBEWAHREN_TAGE)
        for dok in list(self.daten["dokumente"].values()):
            hoch = _zeit(dok.get("hochgeladen"))
            if hoch and hoch < grenze and not offene_aufgaben(dok) and dok.get("status") in ("ausgewertet",
                                                                                             "abgelegt") \
                    and not SL.behalten(dok, jetzt.date()) \
                    and not self.zahlung_offen(dok):  # Steuerliste (ab 1.66.0) und Rechnung ohne Buchung (ab 1.90.0)
                self.daten["dokumente"].pop(dok["id"], None)
        # Rezeptliste: eingelöste und abgelaufene Rezepte nach REZEPT_AUFBEWAHREN_TAGE aus der Liste
        RL.aufraeumen(self.daten["rezepte"], jetzt.date(), REZEPT_AUFBEWAHREN_TAGE, REZEPT_MAX)
        # verwaiste Eingangsordner
        bekannt = {d["id"] for d in self.daten["dokumente"].values()} | {f"stapel-{k}" for k in self.daten["stapel"]}
        for name in await self.hass.async_add_executor_job(dateien.unterordner, self._eingang()):
            if name not in bekannt:
                await self.hass.async_add_executor_job(dateien.ordner_loeschen, self._eingang(name))
        # Rückfragen: abgeholte ohne Antwort wieder freigeben (nach drei Versuchen aufgeben)
        for a, d in self._auftraege():
            gestartet = _zeit(a.get("gestartet"))
            if a.get("status") == "laeuft" and (gestartet is None or
                                                 (jetzt - gestartet).total_seconds() > AUFTRAG_LAEUFT_S):
                if int(a.get("versuche") or 0) >= MAX_AUFTRAG_VERSUCHE:
                    a.update(status="fehler", fehler="Claude hat die Rückfrage nicht beantwortet – bitte noch einmal "
                                                     "stellen.")
                else:
                    a["status"] = "faellig"
                if d.get("mail"):
                    self.mail.speichern()
        self.lesen.freigeben(jetzt=jetzt)  # Seitenbilder ohne laufenden Auftrag (oder zu alt) wegräumen
        # ausgefallenen Sofort-Start nachholen; fällig gewordene Rückfragen starten
        if self.start.aktiv and not self._sofort_timer:
            letzter = _zeit(self.daten["sofort"].get("letzter_start"))
            fehler_stand = _zeit(self.daten["sofort"].get("fehler_stand"))
            if self._sofort_ids() and (letzter is None or (jetzt - letzter).total_seconds() > SOFORT_LAEUFT_S):
                self._sofort_planen()
            elif (self._auftrag_ids_faellig() or self._fremd_wartet() or self.mail.sofort_ids(jetzt)) and not (
                    self.daten["sofort"].get("fehler") and fehler_stand and
                    (jetzt - fehler_stand).total_seconds() < 1800):
                self._sofort_planen()
        self._speichern()

    # ------------------------------------------------------------ Dienste

    async def async_dienst(self, name: str, daten: dict[str, Any]) -> dict[str, Any]:
        daten = _kopie(daten or {})
        mail_id = str(daten.get("id") or "").strip().lower()
        if mail_id.startswith("m") and ML.ist_mail_id(mail_id):  # Mails: eigene Wege, wo es Dokument-Schritte gibt
            if name == DIENST_NEU_AUSWERTEN:
                return self.mail.aktion({"aktion": "neu_auswerten", "id": mail_id}) or {}
            if name == DIENST_ENTFERNEN:
                return self.mail.aktion({"aktion": "entfernen", "id": mail_id}) or {}
            if name in (DIENST_WIEDERHOLEN, DIENST_ABLEGEN):
                return {"ok": False, "fehler": "Für Mails: Dienst „mail“ (zuordnen, ablegen)."}
        if name == DIENST_OFFENE:
            return await self._offene(daten)
        if name == DIENST_VERBUND_STATUS:
            return await self.verbund.status(daten)
        if name == DIENST_ZUSAMMENHANG:
            return await self.verbund.zusammenhang(daten)
        if name == DIENST_VERTEILUNG:
            return await self.verbund.verteilung(daten)
        if name == DIENST_CHAT_ARCHIV:
            return await self.chats.dienst(daten)
        if name == DIENST_KORRIGIEREN:
            return await self.verbund.korrigieren(daten)
        if name == DIENST_WEITERLEITEN:
            return self.post.weiterleiten(daten)
        if name == DIENST_AUSWERTUNG:
            if isinstance(daten.get("auswertungen"), list):  # mehrere auf einmal (vor allem Mails)
                ergebnisse = [await self._auswertung_speichern(x if isinstance(x, dict) else {})
                              for x in daten["auswertungen"][:30]]
                return {"ok": all(e.get("ok") for e in ergebnisse), "ergebnisse": ergebnisse}
            return await self._auswertung_speichern(daten)
        if name == DIENST_MAILS_ABRUFEN:
            return await self.mail.abrufen(grund=txt(daten.get("grund") or daten.get("fuer"), 40) or "hand",
                                           ab=str(daten.get("ab") or ""))
        if name == DIENST_MAIL:
            return await self._mail_dienst(daten)
        if name == DIENST_POSTFACH_LESEN:
            return await self.mail.postfach_lesen(daten)
        if name == DIENST_NAS_BERICHTE:
            try:
                return {"ok": True, "adresse": self.nas.adresse(),
                        **(await self.nas.berichte(txt(daten.get("name"), 120)))}
            except NasFehler as err:
                return {"ok": False, "fehler": str(err), "adresse": self.nas.adresse()}
        if name == DIENST_NAS_BERICHT:
            try:
                return await self.nas.bericht_schalten(txt(daten.get("id"), 200), str(daten.get("aktion") or ""))
            except NasFehler as err:
                return {"ok": False, "fehler": str(err)}
        if name == DIENST_PFADE:
            return self._pfade_umziehen(daten)
        if name == DIENST_LAUF:
            return self._lauf(daten)
        if name == DIENST_AUFGABE:
            return self._aufgabe_von_hand(daten)
        if name == DIENST_NEU_AUSWERTEN:
            return self._neu_auswerten(daten)
        if name == DIENST_ABLEGEN:
            return await self._ablegen_dienst(daten)
        if name == DIENST_ABSCHLIESSEN:
            return self._abschliessen(daten)
        if name == DIENST_ORDNER:
            return await self._ordner()
        if name == DIENST_PAPERLESS_UEBERNEHMEN:
            return await self.pl_eingang.von_hand(daten)
        if name == DIENST_ORDNER_IMPORTIEREN:
            return self.post.doch_importieren(daten.get("namen"))
        if name == DIENST_WIEDERHOLEN:
            if daten.get("ids") not in (None, "", []):
                return await self._viele(daten, self._wiederholen)
            return await self._wiederholen(daten)
        if name == DIENST_ENTFERNEN:
            if daten.get("ids") not in (None, "", []):
                return await self._viele(daten, self._entfernen)
            return await self._entfernen(daten)
        if name == DIENST_EINSTELLUNGEN:
            return self._einstellungen(daten)
        if name == DIENST_PRUEFEN:
            return await self._pruefen()
        if name == DIENST_SCHLUESSEL_VORBEREITEN:
            return self._schluessel_vorbereiten()
        if name == DIENST_SCHLUESSEL_SETZEN:
            return await self._schluessel_setzen(daten)
        if name == DIENST_SOFORT_TEST:
            return await self._sofort_test()
        if name == DIENST_IMPORTIEREN:
            return await self._importieren(daten)
        if name == DIENST_AUFTRAG:
            if str(daten.get("aktion") or "").strip().lower() == "termin_zurueck":
                return await self.termine.zurueck(daten)
            if str(daten.get("aktion") or "").strip().lower() == "erledigt_zurueck":  # ab 1.68.0
                return await self._erledigt_zurueck(daten)
            return self._auftrag(daten)
        if name == DIENST_FRAGE:
            return self._frage(daten)
        if name == DIENST_OFFENE_AUFTRAEGE:
            return await self._offene_auftraege(daten)
        if name == DIENST_AUFTRAG_SPEICHERN:
            return await self._auftrag_speichern_pruefen(daten)
        if name == DIENST_ORDNUNG_DATEN:
            return self.ordnung.karte(txt(daten.get("bereich"), 20))
        if name == DIENST_ORDNUNG_BEANTWORTEN:
            return self.ordnung.beantworten(txt(daten.get("hinweis_id"), 60), txt(daten.get("antwort"), 90),
                                            daten.get("notiz"), daten.get("spaeter"))
        if name == DIENST_PAPERLESS_PRUEFEN:
            try:
                return await self.ordnung.pruefen()
            except QuellenFehler as err:
                return {"ok": False, "fehler": str(err)}
        if name == DIENST_PAPERLESS_AUFRAEUMEN:
            return await self.ordnung.aufraeumen(daten)
        if name == DIENST_PAPERLESS_ZUSAMMENFUEHREN:
            von = daten.get("von")
            return await self.ordnung.zusammenfuehren(
                txt(daten.get("art"), 20), [str(x) for x in (von if isinstance(von, list) else [von] if von else [])],
                txt(daten.get("nach"), 128), wahr(daten.get("probelauf")))
        if name == DIENST_PAPERLESS_AUFTRAG:
            return await self.aufraeumen.dienst(daten)
        if name == DIENST_WERTE_LESEN:
            return await self.lesen.dienst(daten)
        if name == DIENST_PAPERLESS_SUCHEN:
            return await self._paperless_suchen(daten)
        if name == DIENST_BELEG_SUCHEN:
            return await self._beleg_suchen(daten)
        if name == DIENST_DOKUMENT_STAND:
            doks = logik.dokument_stand(self.daten["dokumente"].values(), daten.get("paperless_ids"))
            for pid, x in doks.items():  # ab 1.106.0: offen = der Beleg wartet im Formular, noch keine Tags setzen
                x["beleg"] = self.beleg_stand(int(pid))
            for pid in {str(p) for p in daten.get("paperless_ids") or [] if str(p).isdigit()} - set(doks):
                if stand := self.beleg_stand(int(pid)):
                    doks[pid] = {"beleg": stand}
            return {"ok": True, "dokumente": doks}
        if name == DIENST_BELEG_STAND:
            return await self._beleg_stand_dienst(daten)
        if name == DIENST_BONZEILE:
            try:
                erg = await self.bonzeile(daten.get("paperless_id"), daten.get("nr"), daten.get("preise"))
            except QuellenFehler as err:
                return {"ok": False, "fehler": str(err)}
            if erg is None and self._bon_datei:
                try:
                    preise = [float(str(p).replace(",", ".")) for p in daten.get("preise") or []][:BONZEILEN_MAX]
                except ValueError:
                    preise = []
                return {"ok": True, "gefunden": False, "diagnose": await self.hass.async_add_executor_job(
                    bonzeile.diagnose, self._bon_datei[2], preise)}
            return {"ok": True, "gefunden": erg is not None, **(erg[1] if erg else {})}
        if name == DIENST_UEBERALL_LOESCHEN:
            return await self._ueberall_loeschen(daten)
        if name == DIENST_DUBLETTE:
            return await self.dubletten.dienst(daten)
        if name == DIENST_ALTBESTAND:
            return await self.altbestand.dienst(daten)
        if name == DIENST_PDF_PASSWORT:
            return await self.schutz.dienst_passwort(daten)
        if name == DIENST_ENTSPERREN:
            return await self.schutz.dienst_entsperren(daten)
        if name == DIENST_PAPERLESS_LISTE:
            return await self._paperless_liste(daten)
        if name == DIENST_PAPERLESS_AENDERN:
            return await self._paperless_aendern(daten)
        if name == DIENST_PAPERLESS_TITEL:
            return await self._paperless_titel(daten)
        if name == DIENST_KONTOAUSZUG_SUCHEN:
            return await self._kontoauszug_suchen(daten)
        if name == DIENST_ZAHLUNGEN_ABGLEICHEN:
            return await self._zahlungen_abgleichen()
        if name == DIENST_ZAHLUNG:
            return await self._zahlung_dienst(daten)
        if name == DIENST_CLAUDE_STARTEN:
            return self._claude_starten(daten)
        if name == DIENST_CLAUDE_STATUS:
            return self.claude_status()
        if name == DIENST_VERGLEICH:
            return self._vergleich_setzen(daten)
        if name == DIENST_ANWEISUNG:
            return await self._anweisung_abholen(daten)
        if name == DIENST_REZEPT:
            return self._rezept_dienst(daten)
        if name == DIENST_KOSTEN_BELEGE:
            return await self._kosten_belege(daten)
        if name == DIENST_EINKAUF_BELEGE:
            return self._einkauf_belege()
        if name == DIENST_EINKAUF_NACHHOLEN:
            return await self._einkauf_nachholen(daten)
        if name == DIENST_LABOR_BELEGE:
            return self._labor_belege()
        if name == DIENST_LABOR_NACHHOLEN:
            return await self._labor_nachholen(daten)
        if name == DIENST_ABLESEN:
            return self._ablesen(daten)
        if name == DIENST_FRAGEN_PRUEFEN:  # ab 1.119.0
            return await self._fragen_pruefen()
        if name == DIENST_ASSISTENT_OFFEN:  # ab 1.116.0
            return self._eigene_entscheidungen()
        if name == DIENST_ASSISTENT_ENTSCHEIDEN:
            if str(daten.get("gruppe") or "") == LN.GRUPPE:  # ab 1.118.0: „Was bedeutet deine Antwort …?“
                return await self.lernen.entscheiden(str(daten.get("id") or ""), str(daten.get("aktion") or ""))
            return self._eigene_entscheiden(daten)
        if name == DIENST_PERSON:
            if daten.get("ids") not in (None, "", []):
                return await self._viele(daten, self._person_setzen)
            return self._person_setzen(daten)
        if name == DIENST_STEUER:
            return self._steuer_dienst(daten)
        if name == DIENST_STEUER_NACHTRAGEN:
            return self._steuer_nachtragen(daten)
        return {"ok": False, "fehler": f"Unbekannter Dienst {name}."}

    async def _kosten_belege(self, daten: dict[str, Any]) -> dict[str, Any]:
        """Für peBs Kostenaufstellung: ausgewertete Dokumente mit Betrag bzw. Zuordnung (Feld „kosten“), mit ihrer
        Zahlung laut Kontoauszügen und erledigten Aufgaben – ab einem Datum (ab, JJJJ-MM-TT). Nur lesen."""
        ab = logik.datum_sauber(daten.get("ab")) or ""
        heute = dt_util.now().date()
        bis = str(self.daten.get("abgleich", {}).get("bis") or "")
        aus = []
        luft = _Luft()  # ab 1.103.2: Home Assistant zwischendurch arbeiten lassen
        for dok in self._sortiert():
            await luft.holen()
            if dok.get("frage") or dok.get("mail"):
                continue
            if self._doppelt(dok):  # ab 1.63.0: dieselbe Rechnung wie ein anderes Dokument – zählt dort, nicht zweimal
                continue
            try:
                eintrag = logik.kosten_beleg(dok, self.zahlung_status(dok, heute, bis))
            except Exception:  # noqa: BLE001 – ein kaputtes Dokument soll die Liste nicht verhindern
                _LOGGER.debug("Kostenbeleg %s nicht lesbar", dok.get("id"), exc_info=True)
                continue
            if eintrag and (not ab or str(eintrag.get("datum") or "") >= ab):
                aus.append(eintrag)
        return {"ok": True, "anzahl": len(aus), "dokumente": aus}

    def _einkauf_belege(self) -> dict[str, Any]:
        """Für peBs Einkäufe: alle Kassenzettel mit dem Feld „einkauf“ (Positionen von Claude). Nur lesen."""
        aus = []
        for dok in self._sortiert():
            if dok.get("frage") or dok.get("mail"):
                continue
            try:
                eintrag = logik.einkauf_beleg(dok)
            except Exception:  # noqa: BLE001 – ein kaputtes Dokument soll die Liste nicht verhindern
                _LOGGER.debug("Kassenzettel %s nicht lesbar", dok.get("id"), exc_info=True)
                continue
            if eintrag:
                aus.append(eintrag)
        return {"ok": True, "anzahl": len(aus), "dokumente": aus}

    async def _einkauf_nachholen(self, daten: dict[str, Any]) -> dict[str, Any]:
        """Für peBs Einkäufe: Kassenzettel, die schon in Paperless liegen (Dokumenttyp, Standard „Kassenzettel“), von
        Claude lesen lassen – je Dokument ein Auftrag „Werte lesen“ mit art einkauf (höchstens max auf einmal).
        bekannte: Paperless-Kennungen, die peBs Einkäufe schon hat. Dokumente aus der Liste des Assistenten mit Feld
        „einkauf“ zählen als bekannt."""
        pl = self._paperless()
        if pl is None:
            return {"ok": False, "fehler": "Paperless-ngx ist in Home Assistant nicht eingerichtet."}
        herkunft = txt(daten.get("herkunft"), 60) or EINKAUF_DOMAIN
        # ab 1.105.0: jeder Beleg zählt – auch Quittungen und Tankbelege, wenn es diese Dokumenttypen gibt
        namen = [txt(daten.get("dokumenttyp"), 80)] if txt(daten.get("dokumenttyp"), 80) else list(EINKAUF_DOKUMENTTYPEN)
        typname = ", ".join(namen)
        try:
            maximal = max(1, min(20, int(daten.get("max") or 6)))
        except (TypeError, ValueError):
            maximal = 6
        bekannte = set(logik.zahlen_sauber(daten.get("bekannte"), 5000) or [])
        bekannte |= {int(d["paperless_id"]) for d in self.daten["dokumente"].values()
                     if d.get("paperless_id") and isinstance((d.get("auswertung") or {}).get("einkauf"), dict)}
        try:
            typen = await self._namen("document_types", pl)
            klein = {n.lower() for n in namen}
            nummern = [v for k, v in typen.items() if k.strip().lower() in klein]
            if not nummern:
                return {"ok": True, "gefunden": 0, "neu": [], "rest": 0, "dokumenttyp": typname,
                        "hinweis": f"In Paperless gibt es den Dokumenttyp „{typname}“ nicht."}
            gesamt, liste = 0, []
            for nr in nummern:
                for seite in range(1, 51):  # bis 1.104.1 nur die ersten 100
                    zahl, teil = await pl.liste(filter={"document_type__id": nr}, seite=seite, anzahl=100)
                    liste += teil
                    if seite * 100 >= zahl or not teil:
                        break
                gesamt += int(zahl)
        except QuellenFehler as err:
            return {"ok": False, "fehler": str(err)}
        # schon beauftragt (offen oder beantwortet) zählt wie bekannt
        for f in self._fragen():
            if f.get("herkunft") != herkunft:
                continue
            for a in f.get("auftraege") or []:
                lesen = a.get("lesen") or {}
                if lesen.get("art") == "einkauf" and a.get("status") not in ("abgebrochen", "gescheitert"):
                    bekannte.add(int(lesen.get("paperless_id") or 0))
        kandidaten = [int(x["id"]) for x in liste if int(x["id"]) not in bekannte]
        neu: list[int] = []
        for pid in kandidaten[:maximal]:
            erg = await self.lesen.dienst({
                "aktion": "neu", "art": "einkauf", "herkunft": herkunft, "schluessel": f"p{pid}",
                "paperless_id": pid, "titel": f"Kassenzettel (Paperless {pid})",
                "hinweis": "Älterer Kassenzettel aus Paperless – zuerst text lesen, bei Lücken die Bilder.",
                "wann": daten.get("wann") or "lauf"})
            if erg.get("ok") and not erg.get("schon"):
                neu.append(pid)
        return {"ok": True, "gefunden": int(gesamt), "neu": neu, "rest": max(0, len(kandidaten) - len(neu)),
                "dokumenttyp": typname}

    async def _kosten_gruppen(self) -> dict[str, Any] | None:
        """Gruppen und Kategorien aus peBs Kostenaufstellung (für das Feld „kosten“ der Auswertung) – None ohne sie."""
        if not self.hass.services.has_service(KOSTEN_DOMAIN, KOSTEN_GRUPPEN):
            return None
        try:
            r = await self.hass.services.async_call(KOSTEN_DOMAIN, KOSTEN_GRUPPEN, {}, blocking=True,
                                                    return_response=True)
        except Exception:  # noqa: BLE001 – ohne Kostenaufstellung geht die Auswertung genauso
            _LOGGER.debug("peBs Kostenaufstellung: Gruppen nicht lesbar", exc_info=True)
            return None
        if not isinstance(r, dict) or not r.get("gruppen"):
            return None
        return {"gruppen": r.get("gruppen"), "kategorien": r.get("kategorien") or []}

    async def _einkauf_kategorien(self) -> dict[str, Any] | None:
        """Kategorien aus peBs Einkäufe (für das Feld „einkauf“ eines Kassenbons) – None ohne sie (ab 1.51.0)."""
        if not self.hass.services.has_service(EINKAUF_DOMAIN, EINKAUF_KATEGORIEN):
            return None
        try:
            r = await self.hass.services.async_call(EINKAUF_DOMAIN, EINKAUF_KATEGORIEN, {}, blocking=True,
                                                    return_response=True)
        except Exception:  # noqa: BLE001 – ohne peBs Einkäufe geht die Auswertung genauso
            _LOGGER.debug("peBs Einkäufe: Kategorien nicht lesbar", exc_info=True)
            return None
        if not isinstance(r, dict) or not r.get("kategorien"):
            return None
        return {"kategorien": r.get("kategorien"), "konto": r.get("konto") or []}

    def _einkauf_kontext(self, kat: dict[str, Any]) -> dict[str, Any]:
        return {"einkauf_anleitung": logik.EINKAUF_ANLEITUNG, "einkauf_kategorien": kat["kategorien"],
                "einkauf_konto": kat["konto"]}

    # ------------------------------------------------------------ Packungsfotos für peBs Medikamente (ab 1.76.0)

    async def _packung_kontext(self) -> dict[str, Any]:
        """Regeln und vorhandene Artikel (nur Name und Kategorie) – leer ohne peBs Medikamente ab 1.4.0."""
        if not self.hass.services.has_service(MEDIKAMENTE_DOMAIN, MEDIKAMENTE_PACKUNG):
            return {}
        artikel: list[dict[str, Any]] = []
        try:
            r = await self.hass.services.async_call(MEDIKAMENTE_DOMAIN, MEDIKAMENTE_LISTE, {}, blocking=True,
                                                    return_response=True)
            artikel = [{"name": a.get("name"), "kategorie": a.get("kategorie")} for a in (r or {}).get("artikel") or []
                       if isinstance(a, dict)]
        except Exception:  # noqa: BLE001 – ohne die Liste geht es genauso
            _LOGGER.debug("peBs Medikamente: Artikel nicht lesbar", exc_info=True)
        return {"packung_anleitung": logik.PACKUNG_ANLEITUNG, "packung_artikel": artikel}

    async def _packung_melden(self, dok: dict[str, Any]) -> dict[str, Any]:
        """Angaben vom Packungsfoto an pebs_medikamente.packung geben; ist es nicht erreichbar, versucht es der Takt."""
        aus = dok.get("auswertung") or {}
        if not isinstance(aus.get("packung"), dict):
            dok.pop("packung_stand", None)
            return {"ok": False}
        daten = {"dokument": dok["id"], "paperless_id": dok.get("paperless_id"), "titel": aus.get("titel") or "",
                 "hochgeladen": dok.get("hochgeladen") or "", "packung": aus["packung"]}
        try:
            r = await self.hass.services.async_call(MEDIKAMENTE_DOMAIN, MEDIKAMENTE_PACKUNG, daten, blocking=True,
                                                    return_response=True)
        except Exception as err:  # noqa: BLE001 – ein Fehler dort darf die Auswertung nicht aufhalten
            _LOGGER.warning("peBs Assistent: peBs Medikamente hat das Packungsfoto nicht übernommen: %s", err)
            r = {"ok": False, "fehler": str(err)}
        r = r if isinstance(r, dict) else {}
        versuche = int((dok.get("packung_stand") or {}).get("versuche") or 0) + 1
        dok["packung_stand"] = {"ok": bool(r.get("ok")), "versuche": versuche,
                                "text": txt(r.get("text") or r.get("fehler"), 200)}
        self._speichern()
        return {"ok": bool(r.get("ok")), "text": dok["packung_stand"]["text"]}

    # ------------------------------------------------------------ Geräte für peBs Geräteverwaltung (ab 1.88.0)

    @staticmethod
    def angaben_fuer_integration(dok: dict[str, Any]) -> dict[str, Any]:
        """Was eine Integration zum Anlegen braucht: Titel, Absender, Art, Datum, Zusammenfassung, Eckdaten."""
        aus = dok.get("auswertung") or {}
        return {k: aus.get(k) for k in ("titel", "absender", "art", "datum", "zusammenfassung", "eckdaten")}

    async def _geraete_melden(self, dok: dict[str, Any]) -> dict[str, Any]:
        """Geräte eines Dokuments an pebs_geraeteverwaltung.geraete_erkannt – dort wird geprüft, ob es sie schon gibt.
        Auch mit leerer Liste, wenn vorher welche gemeldet waren (offene Fragen dazu fallen dann weg)."""
        if not self.hass.services.has_service(GERAETE_DOMAIN, GERAETE_ERKANNT):
            return {"ok": False}
        daten = {**self.angaben_fuer_integration(dok), "dokument": dok["id"], "paperless_id": dok.get("paperless_id"),
                 "geraete": (dok.get("auswertung") or {}).get("geraete") or []}
        try:
            r = await self.hass.services.async_call(GERAETE_DOMAIN, GERAETE_ERKANNT, daten, blocking=True,
                                                    return_response=True)
        except Exception as err:  # noqa: BLE001 – ein Fehler dort darf die Auswertung nicht aufhalten
            _LOGGER.warning("peBs Assistent: peBs Geräteverwaltung hat die Geräte nicht übernommen: %s", err)
            r = {"ok": False, "fehler": str(err)}
        r = r if isinstance(r, dict) else {}
        dok["geraete_stand"] = {"ok": bool(r.get("ok")), "text": txt(r.get("text") or r.get("fehler"), 400),
                                "versuche": int((dok.get("geraete_stand") or {}).get("versuche") or 0) + 1}
        if r.get("ok") and not daten["geraete"]:
            dok.pop("geraete_stand")
        self._speichern()
        return {"ok": bool(r.get("ok")), "text": txt(r.get("text") or r.get("fehler"), 400)}

    # ------------------------------------------------------------ Laborbefunde für peBs Laborwerte (ab 1.74.0)

    def _labor_belege(self) -> dict[str, Any]:
        """Für peBs Laborwerte: alle Laborbefunde mit dem Feld „labor“ (Werte, die Claude gelesen hat). Nur lesen."""
        aus = []
        for dok in self._sortiert():
            if dok.get("frage") or dok.get("mail"):
                continue
            try:
                eintrag = logik.labor_beleg(dok)
            except Exception:  # noqa: BLE001 – ein kaputtes Dokument soll die Liste nicht verhindern
                _LOGGER.debug("Laborbefund %s nicht lesbar", dok.get("id"), exc_info=True)
                continue
            if eintrag:
                aus.append(eintrag)
        return {"ok": True, "anzahl": len(aus), "dokumente": aus}

    async def _labor_namen(self) -> list[dict[str, Any]] | None:
        """Bekannte Werte aus peBs Laborwerte (Name, Einheit) – None ohne die Integration."""
        if not self.hass.services.has_service(LABOR_DOMAIN, LABOR_NAMEN):
            return None
        try:
            r = await self.hass.services.async_call(LABOR_DOMAIN, LABOR_NAMEN, {}, blocking=True, return_response=True)
        except Exception:  # noqa: BLE001 – ohne peBs Laborwerte geht die Auswertung genauso
            _LOGGER.debug("peBs Laborwerte: Namen nicht lesbar", exc_info=True)
            return None
        if not isinstance(r, dict):
            return None
        return [x for x in r.get("namen") or [] if isinstance(x, dict)]

    def _labor_kontext(self, namen: list[dict[str, Any]]) -> dict[str, Any]:
        return {"labor_anleitung": logik.LABOR_ANLEITUNG, "labor_namen": namen}

    async def _labor_nachholen(self, daten: dict[str, Any]) -> dict[str, Any]:
        """Für peBs Laborwerte: Laborbefunde, die schon da sind, von Claude lesen lassen – je Dokument ein Auftrag
        „Werte lesen“ mit art labor (höchstens max auf einmal). Zuerst Dokumente hier, die vor 1.74.0 ausgewertet
        wurden und nach einem Laborbefund aussehen (logik.labor_kandidat; Schlüssel = Kennung des Dokuments), dann
        Dokumente nur in Paperless mit einem Dokumenttyp wie „Laborbefund“ oder „Befund“ (Schlüssel p<Kennung>).
        bekannte (Paperless-Kennungen) und bekannte_dokumente (Kennungen hier) hat peBs Laborwerte schon."""
        herkunft = txt(daten.get("herkunft"), 60) or LABOR_DOMAIN
        try:
            maximal = max(1, min(20, int(daten.get("max") or 6)))
        except (TypeError, ValueError):
            maximal = 6
        bekannte = set(logik.zahlen_sauber(daten.get("bekannte"), 5000) or [])
        bekannte_dok = set(logik.ids_sauber(daten.get("bekannte_dokumente"), 5000) or [])
        for f in self._fragen():  # schon beauftragt (offen oder beantwortet) zählt wie bekannt
            if f.get("herkunft") != herkunft:
                continue
            for a in f.get("auftraege") or []:
                lesen = a.get("lesen") or {}
                if lesen.get("art") == "labor" and a.get("status") not in ("abgebrochen", "gescheitert"):
                    bekannte.add(int(lesen.get("paperless_id") or 0))
                    bekannte_dok.add(str(f.get("schluessel") or ""))
        kandidaten: list[tuple[str, int, str]] = []
        hier: set[int] = set()
        for dok in self._sortiert():
            pid = dok.get("paperless_id")
            if isinstance(pid, int) and not isinstance(pid, bool):
                hier.add(pid)
            if dok["id"] in bekannte_dok or pid in bekannte or not logik.labor_kandidat(dok):
                continue
            kandidaten.append((dok["id"], int(pid), txt((dok.get("auswertung") or {}).get("titel"), 120)
                               or f"Dokument {dok['id']}"))
        hinweis = ""
        pl = self._paperless()
        if pl is not None:
            try:
                typen = await self._namen("document_types", pl)
                nummern = [nr for name, nr in typen.items() if re.search(r"labor|befund", name, re.IGNORECASE)]
                for nr in nummern[:5]:
                    _gesamt, liste = await pl.liste(filter={"document_type__id": nr}, seite=1, anzahl=100)
                    for x in liste:
                        pid = int(x["id"])
                        if pid in bekannte or pid in hier or any(k[1] == pid for k in kandidaten):
                            continue
                        kandidaten.append((f"p{pid}", pid, txt(x.get("title"), 120) or f"Paperless {pid}"))
            except QuellenFehler as err:
                hinweis = f"Paperless nicht lesbar: {err}"
        neu: list[int] = []
        auftraege: list[dict[str, Any]] = []
        for schluessel, pid, titel in kandidaten[:maximal]:
            erg = await self.lesen.dienst({
                "aktion": "neu", "art": "labor", "herkunft": herkunft, "schluessel": schluessel, "paperless_id": pid,
                "titel": titel, "hinweis": "Älterer Laborbefund – zuerst text lesen, bei Lücken die Bilder. Ist es "
                                           "kein Laborbefund, labor weglassen und das in antwort sagen.",
                "wann": daten.get("wann") or "lauf"})
            if erg.get("ok") and not erg.get("schon"):
                neu.append(pid)
                auftraege.append({"schluessel": schluessel, "auftrag": erg.get("auftrag"), "paperless_id": pid})
        return {"ok": True, "gefunden": len(kandidaten), "neu": neu, "neu_auftraege": auftraege,
                "rest": max(0, len(kandidaten) - len(neu)),
                "hinweis": hinweis or ("" if kandidaten else "Keine weiteren Laborbefunde gefunden.")}

    async def _offene(self, daten: dict[str, Any]) -> dict[str, Any]:
        """Für die geplante Claude-Aufgabe: Dokumente, die auf die Auswertung warten, mit Text und Rahmendaten – dazu
        wartende Mails (mails_offen, mails[] mit mail_ziele, mail_labels und mail_kategorien)."""
        ids = logik.ids_sauber(daten.get("ids"))
        try:
            maximal = max(1, min(5, int(daten.get("max") or MAX_JE_ABRUF)))
        except (TypeError, ValueError):
            maximal = MAX_JE_ABRUF
        try:
            max_mails = max(0, min(15, int(daten.get("max_mails") if daten.get("max_mails") is not None
                                           else MAIL_JE_CLAUDE_ABRUF)))
        except (TypeError, ValueError):
            max_mails = MAIL_JE_CLAUDE_ABRUF
        wartend = [d for d in self._sortiert() if self._wartet(d) and (ids is None or d["id"] in ids)]
        wartend.sort(key=lambda d: bool(d.get("altbestand")))  # ab 1.56.0: neue Dokumente vor dem Altbestand
        jetzt = dt_util.now()
        heute = jetzt.date()
        mails_wartend = self.mail.wartend()
        antwort: dict[str, Any] = {
            "heute": heute.isoformat(),
            "wochentag": WOCHENTAGE[heute.weekday()],
            "anzahl_offen": len(wartend),
            "mails_offen": len(mails_wartend),
            "auftraege_offen": sum(1 for a, _d in self._auftraege() if self._auftrag_ist_faellig(a, jetzt)),
            "einsortieren": self.einsortieren,
            "haushalt": self._haushalt(),
            # ab 1.70.0: Alter je Person (Karte › Einstellungen › Haushalt) und die Regeln für Ausnahmen (Schritt 2e)
            "personen": self._personen(),
            "aufgaben_anleitung": logik.AUFGABEN_ANLEITUNG,
            "ziele": self.post.ziele_fuer_auswertung(),
            "vergleich_anleitung": logik.VERGLEICH_ANLEITUNG,  # Schritt 2n und Rückfragen (Schritt 4)
            "rezept_anleitung": RL.REZEPT_ANLEITUNG,  # Schritt 2o: E-Rezepte in die Rezeptliste
            "dokumente": [],
            "fehler": [],
        }
        if wartend or mails_wartend:  # Schritt 2r (ab 1.66.0): steuerlich wichtig? – Steuerliste, Tag und Feld
            antwort["steuer_anleitung"] = SL.STEUER_ANLEITUNG
            if wissen := self.lernen.fuer_claude():  # ab 1.118.0: deine früheren Antworten auf Aufgaben
                antwort["frueher_geantwortet"] = wissen
        if wartend and (kosten := await self._kosten_gruppen()):  # Schritt 2p: Zuordnung für peBs Kostenaufstellung
            antwort["kosten_gruppen"] = kosten
            antwort["kosten_anleitung"] = logik.KOSTEN_ANLEITUNG
        if wartend and (kat := await self._einkauf_kategorien()):  # Schritt 2q: Kassenbons für peBs Einkäufe
            antwort.update(self._einkauf_kontext(kat))
        if wartend and (labor := await self._labor_namen()) is not None:  # Schritt 2s: Laborbefunde (ab 1.74.0)
            antwort.update(self._labor_kontext(labor))
        if wartend and (packung := await self._packung_kontext()):  # Schritt 2t: Packungsfotos (ab 1.76.0)
            antwort.update(packung)
        if wartend and self.hass.services.has_service(GERAETE_DOMAIN, GERAETE_ERKANNT):  # Schritt 2u (ab 1.88.0)
            antwort["geraete_anleitung"] = logik.GERAETE_ANLEITUNG
        if mails_wartend and max_mails:
            antwort["mails"] = await self.mail.fuer_claude(max_mails)
            antwort["mail_anleitung"] = ML.MAIL_ANLEITUNG
            antwort["mail_ziele"] = self.mail.ziele_fuer_auswertung()
            antwort["mail_kategorien"] = list(ML.KATEGORIEN)
            antwort["mail_geraete"] = {s: g["name"] for s, g in self.mail.geraete().items()}
            if self.mail.daten["stand"].get("gmail"):
                antwort["mail_labels"] = await self.mail.labels()
        if not wartend:
            return antwort
        pl = self._paperless()
        if pl is None:
            antwort["fehler"].append("Paperless-ngx ist in Home Assistant nicht eingerichtet.")
            return antwort
        namen: dict[str, dict[str, int]] = {}
        for art in ("correspondents", "document_types", "tags"):
            try:
                namen[art] = await self._namen(art, pl)
            except QuellenFehler as err:
                antwort["fehler"].append(f"Paperless-Namen ({art}): {err}")
                namen[art] = {}
        antwort["paperless"] = {
            "korrespondenten": sorted(namen["correspondents"], key=str.lower),
            "dokumenttypen": sorted(namen["document_types"], key=str.lower),
            "tags": sorted([t for t in namen["tags"] if t not in (self.opt.get(CONF_IMPORT_TAG),
                                                                     self.opt.get(CONF_ERLEDIGEN_TAG))],
                           key=str.lower),
        }
        if self.einsortieren != EINSORTIEREN_AUS:
            antwort["ablage"] = await self._ablage_rahmen()
        rueck = {art: {nr: n for n, nr in liste.items()} for art, liste in namen.items()}
        for dok in wartend[:maximal]:
            eintrag = {
                "id": dok["id"], "datei": dok["name"], "hochgeladen": dok.get("hochgeladen"),
                "von": dok.get("von") or "", "titel_eingabe": dok.get("titel_eingabe") or "",
                "seiten": dok.get("seiten") or dok.get("seiten_hochgeladen"), "paperless_id": dok.get("paperless_id"),
                "duplikat": bool(dok.get("duplikat")), "neu_auswerten": bool(dok.get("warte_auf_neu")),
            }
            if dok.get("warte_auf_neu") and dok.get("auswertung"):
                eintrag["bisher"] = {k: dok["auswertung"].get(k) for k in ("titel", "art", "absender", "datum",
                                                                           "vergleich")}
            if dok.get("ziel_wunsch"):  # ab 1.88.0: von Hand an eine Integration gegeben, die Claudes Felder braucht
                eintrag["wunsch"] = [f"{w.get('name')}: {w.get('hinweis')}" for w in dok["ziel_wunsch"]]
            if (herkunft := self.mail.herkunft_fuer_claude(dok)) is not None:
                eintrag["aus_mail"] = herkunft
            try:
                d = await pl.dokument(dok["paperless_id"])
            except QuellenFehler as err:
                antwort["fehler"].append(f"{dok['id']}: {err}")
                continue
            inhalt = str(d.get("content") or "")
            text, gekuerzt = logik.text_kuerzen(inhalt, TEXT_KOPF, TEXT_ENDE)
            eintrag.update(
                text=text, text_gekuerzt=gekuerzt, zeichen=len(inhalt.strip()),
                paperless_jetzt={
                    "titel": d.get("title") or "",
                    "korrespondent": rueck["correspondents"].get(d.get("correspondent") or -1, ""),
                    "dokumenttyp": rueck["document_types"].get(d.get("document_type") or -1, ""),
                    "tags": [rueck["tags"].get(t, "") for t in d.get("tags") or [] if rueck["tags"].get(t)],
                    "datum": str(d.get("created_date") or d.get("created") or "")[:10],
                },
            )
            if eigen := logik.abgelesen_text(dok.get("abgelesen")):  # ab 1.103.0
                eintrag["text"] = f"[Vom Nutzer selbst vom Dokument abgelesen]\n{eigen}\n\n{text}".rstrip()
                eintrag["zeichen"] += len(eigen)
                eintrag["hinweis"] = (
                    "Der Nutzer hat das Dokument angesehen und selbst eingetragen, was draufsteht (oben im Text). Diese "
                    "Angaben gelten: Titel, Art, Datum, Eckdaten und Ablage danach richten, keine Aufgabe zum Ansehen."
                    + (" Der Zählerstand wird schon in peBs Strom & Wasser eingetragen – dafür keine Aufgabe."
                       if dok["abgelesen"].get("zaehler") else ""))
            elif not inhalt.strip():
                eintrag["hinweis"] = "Paperless hat keinen Text erkannt (Foto zu unscharf oder leere Seite?)."
            antwort["dokumente"].append(eintrag)
        return antwort

    async def _mail_dienst(self, daten: dict[str, Any]) -> dict[str, Any]:
        """Karte: eine Mail zuordnen (ziel), als Dokument übernehmen (anhaenge, mail_pdf), in Gmail ablegen (label,
        archivieren), im Postfach löschen oder in den Spam-Ordner verschieben (loeschen, spam – auch mit ids; die Mail
        kommt sofort aus der Liste), vom Newsletter abmelden (abmelden) – oder einfache Aktionen (gesehen, ungesehen,
        ausblenden, einblenden, behalten, entfernen, neu_auswerten, erledigt, wieder_oeffnen, pruefen_lassen)."""
        einfach = self.mail.aktion(daten)
        if einfach is not None:
            return einfach
        aktion = str(daten.get("aktion") or "").strip().lower()
        roh = daten.get("ids") or daten.get("id")
        mails = [x for x in (self.mail.mail(i) for i in (roh if isinstance(roh, list) else [roh])[:MAIL_AEHNLICHE_MAX])
                 if x is not None]
        nur_postfach = self._nur_postfach(daten.get("postfach"))  # „ähnliche Mails“, die nur noch in Gmail stehen
        if aktion in ("loeschen", "spam"):
            if not mails and not nur_postfach:
                return {"ok": False, "fehler": "Unbekannte Mail-Kennung."}
            return await self.mail.verschieben(mails, aktion, nur_postfach)
        if aktion == "ablegen" and (isinstance(daten.get("ids"), list) or nur_postfach):
            if not mails and not nur_postfach:
                return {"ok": False, "fehler": "Unbekannte Mail-Kennung."}
            return await self.mail.ablegen_viele(mails, nur_postfach, daten.get("label"),
                                                 wahr(daten.get("archivieren")))
        if aktion in ("zuordnen", "uebernehmen") and isinstance(daten.get("ids"), list):
            return await self._zuordnen_viele(mails, aktion, daten)
        m = self.mail.mail(daten.get("id"))
        if m is None:
            return {"ok": False, "fehler": "Unbekannte Mail-Kennung."}
        if aktion == "abmelden":
            return await self.mail.abmelden(m)
        if aktion in ("zuordnen", "uebernehmen"):
            if aktion == "uebernehmen" and not daten.get("ziel"):
                daten = {**daten, "ziel": "dokument"}
            erg = await self.mail.zuordnen(m, daten)
            m["gesehen"] = m.get("gesehen") or _iso()
            self.mail.speichern()
            return erg
        if aktion == "ablegen":
            return await self.mail.ablegen(m, daten.get("label"), wahr(daten.get("archivieren")))
        return {"ok": False, "fehler": f"Unbekannte Aktion „{txt(aktion, 30)}“ (zuordnen, uebernehmen, ablegen, "
                                       "loeschen, spam, abmelden, erledigt, wieder_oeffnen, pruefen_lassen, gesehen, "
                                       "ungesehen, ausblenden, einblenden, behalten, entfernen, neu_auswerten)."}

    @staticmethod
    def _nur_postfach(roh: Any) -> list[dict[str, Any]]:
        """Ähnliche Mails aus Gmail, die nicht in der Liste stehen: [{uid, gm_msgid, betreff}] – nur Ziffern als
        Kennungen; Schlüssel „p<Nachrichtenkennung>“."""
        aus: list[dict[str, Any]] = []
        for x in roh if isinstance(roh, list) else []:
            if not isinstance(x, dict):
                continue
            uid, msgid = str(x.get("uid") or "").strip(), str(x.get("gm_msgid") or "").strip()
            if msgid.isdigit() and (not uid or uid.isdigit()) and not any(e["gm_msgid"] == msgid for e in aus):
                aus.append({"id": f"p{msgid}", "uid": uid, "gm_msgid": msgid, "betreff": txt(x.get("betreff"), 120)})
        return aus[:MAIL_AEHNLICHE_MAX]

    async def _zuordnen_viele(self, mails: list[dict[str, Any]], aktion: str, daten: dict[str, Any]
                              ) -> dict[str, Any]:
        """„Ähnliche Mails“ zuordnen bzw. als Dokument übernehmen – je Mail wie per Knopf, mit dem, was Claude zum
        Übernehmen vorschlägt (sonst die Dokument-Anhänge, sonst der Mailtext als PDF)."""
        if not mails:
            return {"ok": False, "fehler": "Unbekannte Mail-Kennung."}
        ziel = str(daten.get("ziel") or "").strip().lower() or ("dokument" if aktion == "uebernehmen" else "")
        ok = 0
        fehler: list[str] = []
        for m in mails:
            erg = await self.mail.zuordnen(m, {"ziel": ziel})
            m["gesehen"] = m.get("gesehen") or _iso()
            if erg.get("ok"):
                ok += 1
            else:
                fehler.append(f"„{txt(m.get('betreff'), 50)}“: {erg.get('fehler') or 'nicht übernommen'}")
        self.mail.speichern()
        return {"ok": bool(ok), "anzahl": ok, "fehler": " ".join(fehler[:5])}

    async def _importieren(self, daten: dict[str, Any]) -> dict[str, Any]:
        """Datei aus dem Konfigurationsordner, /share oder /media importieren (z. B. aus Automationen)."""
        roh = str(daten.get("pfad") or "").strip()
        if not roh:
            return {"ok": False, "fehler": "Kein Pfad angegeben."}
        voll = os.path.realpath(roh if os.path.isabs(roh) else self.hass.config.path(roh))
        erlaubt = [os.path.realpath(self.hass.config.config_dir), "/share", "/media"]
        eigener = os.path.realpath(self.hass.config.path(ORDNER))
        if not any(voll == e or voll.startswith(e + os.sep) for e in erlaubt) or voll.startswith(eigener + os.sep):
            return {"ok": False, "fehler": "Nur Dateien aus dem Konfigurationsordner, /share oder /media."}
        if endung(voll) not in ERLAUBTE_ENDUNGEN:
            return {"ok": False, "fehler": f"Dateityp „{endung(voll) or 'ohne Endung'}“ wird nicht unterstützt."}

        def lesen() -> bytes | None:
            if not os.path.isfile(voll) or os.path.getsize(voll) > MAX_DATEI_BYTES:
                return None
            return dateien.lesen(voll)

        inhalt = await self.hass.async_add_executor_job(lesen)
        if inhalt is None:
            return {"ok": False, "fehler": "Datei nicht gefunden oder größer als 15 MB."}
        erg = await self.async_hochladen(inhalt, os.path.basename(voll), titel=str(daten.get("titel") or ""),
                                         von=txt(daten.get("von"), 60) or "Dienst", quelle="dienst")
        if erg.get("ok") and wahr(daten.get("loeschen")):
            await self.hass.async_add_executor_job(os.remove, voll)
            erg["geloescht"] = True
        return erg

    async def _ablage_rahmen(self) -> dict[str, Any]:
        """Ordner unter der Ablage-Wurzel (ohne Import-Ordner) und – aus peBs Ordnerstruktur – die weiterer Bereiche,
        z. B. eines gemeinsamen Ordners (vollständige Pfade). Nur, wenn Einsortieren eingeschaltet ist. Ordner mit „_“
        vorne (Duplikate, Unsortiertes) stehen nicht darin. Die Regeln dazu stehen in „anleitung“."""
        rahmen: dict[str, Any] = {"wurzel": self.ablage_wurzel, "import_ordner": self.import_rel,
                                  "umbenennen": bool(self.opt.get(CONF_UMBENENNEN)), "ordner": [], "gekuerzt": False,
                                  "weitere": [], "anleitung": logik.ABLAGE_ANLEITUNG}
        wd = self._webdav()
        if wd is None:
            rahmen["fehler"] = "WebDAV ist nicht eingerichtet – Einsortieren nicht möglich."
            return rahmen
        ergebnis = await self._ordnerliste(wd, "ordner", self.ablage_wurzel)
        if isinstance(ergebnis, str):
            rahmen["fehler"] = ergebnis
            return rahmen
        rahmen.update(ordner=ergebnis[0], gekuerzt=ergebnis[1])
        weitere = []
        for b in await self.ablage_bereiche():
            liste = await self._ordnerliste(wd, f"ordner:{b['wurzel']}", b["wurzel"])
            if isinstance(liste, str):
                weitere.append({**b, "ordner": [], "gekuerzt": False, "fehler": liste})
            else:
                weitere.append({**b, "ordner": [abs_pfad(b["wurzel"], rel) for rel in liste[0]], "gekuerzt": liste[1]})
        rahmen["weitere"] = weitere
        if self._eigene_name:
            rahmen["name"] = self._eigene_name
        return rahmen

    async def _ordnerliste(self, wd: WebDav, schluessel: str, wurzel: str) -> tuple[list[str], bool] | str:
        """Ordner unter ``wurzel`` (relativ, ohne Import-Ordner und Ordner mit „_“ vorne) – gemerkt für CACHE_S;
        bei einem Fehler dessen Text."""
        eintrag = self._cache.get(schluessel)
        if eintrag and time.monotonic() - eintrag[0] < CACHE_S:
            return eintrag[1]
        try:
            ausnahmen = [self.import_ordner, self.chats.ordner]  # ab 1.100.0: nie ins Chat-Archiv einsortieren
            pfade, gekuerzt = await wd.ordner_baum(wurzel, ORDNER_TIEFE, MAX_ORDNER, ausnahmen)
        except QuellenFehler as err:
            return str(err)
        ordner = [o for o in logik.ordner_filtern(pfade, wurzel, ausnahmen)
                  if not any(t.startswith("_") for t in o.split("/"))]
        self._cache[schluessel] = (time.monotonic(), (ordner, gekuerzt))
        return ordner, gekuerzt

    async def _auswertung_speichern(self, daten: dict[str, Any]) -> dict[str, Any]:
        kennung = str(daten.get("id") or "").strip().lower()
        if ML.ist_mail_id(kennung):  # mit „pruefung“ statt „auswertung“: nur die Spam-Prüfung (nur_pruefen)
            return self.mail.auswertung_speichern(kennung, daten.get("auswertung"), daten.get("pruefung"))
        dok = self.daten["dokumente"].get(kennung)
        if dok is None:
            return {"ok": False, "fehler": "Unbekannte Dokument-Kennung."}
        if not ((dok.get("schritte") or {}).get("paperless") or {}).get("ok"):
            return {"ok": False, "fehler": "Das Dokument ist in Paperless noch nicht fertig verarbeitet."}
        if isinstance(daten.get("auswertung"), dict) and daten["auswertung"].get("dublette_von") and \
                await self.dubletten.von_claude(dok, daten["auswertung"]["dublette_von"]):  # ab 1.87.0
            return {"ok": True, "id": dok["id"], "dublette": True,
                    "hinweise": ["War eine Dublette – gelöscht und gemeldet, nichts weiter zu tun."]}
        heute = dt_util.now().date()
        datei = dok.get("drive_pfad") or dok["name"]
        weitere = ([b["wurzel"] for b in await self.ablage_bereiche()] if self.einsortieren != EINSORTIEREN_AUS
                   else [])
        aus, fehler, hinweise = logik.auswertung_pruefen(
            daten.get("auswertung"), heute=heute, endung_datei=endung(datei) or ".pdf",
            einsortieren=self.einsortieren, import_rel=self.import_rel, weitere_wurzeln=weitere,
            ziele_erlaubt=ZIELE_AUSWERTUNG)
        if fehler:
            return {"ok": False, "fehler": " ".join(fehler), "hinweise": hinweise}
        # E-Rezepte (Screenshot der E-Rezept-App, Rezeptausdruck …): kommen in die Rezeptliste
        roh = daten.get("auswertung") if isinstance(daten.get("auswertung"), dict) else {}
        # Kassenbon für peBs Einkäufe (ab 1.51.0): stimmt die Summe nicht, einmal zurück an Claude
        einkauf, e_hinweise, e_pruefung = logik.einkauf_pruefen(roh.get("einkauf"), heute)
        hinweise += e_hinweise
        if einkauf is not None and not e_pruefung.get("stimmt"):
            dok["einkauf_versuche"] = int(dok.get("einkauf_versuche") or 0) + 1
            if dok["einkauf_versuche"] < 2:
                self._speichern()
                return {"ok": False, "fehler": (
                    f"einkauf: Die Positionen ergeben {e_pruefung['positionen']:.2f}, der Bon {e_pruefung['summe']:.2f} "
                    f"(Differenz {e_pruefung['differenz']:.2f}). Prüfe fehlende Zeilen, Mengen („x 2“), Rabatte und "
                    "Pfand und sende einmal neu – beim zweiten Mal wird übernommen, was da ist. Erfinde keine Zeile "
                    "(auch keine „nicht lesbare“), nur damit die Summe stimmt: Findest du nichts, sende unverändert und "
                    "schreib in hinweis, was vermutlich fehlt."), "hinweise": hinweise}
            hinweise.append("einkauf: Summe stimmt nicht – übernommen; peBs Einkäufe bietet an, den Bon neu lesen zu "
                            "lassen.")
        dok.pop("einkauf_versuche", None)
        if einkauf is not None:
            aus["einkauf"] = einkauf
        # Laborbefund für peBs Laborwerte (ab 1.74.0): Werte wie gedruckt – ohne gültige Werte bleibt das Feld weg
        labor, l_hinweise = logik.labor_pruefen(roh.get("labor"), heute)
        hinweise += l_hinweise
        if labor is not None:
            aus["labor"] = labor
        # Packungsfoto für peBs Medikamente (ab 1.76.0): wird dort ein Vorschlag unter „Zu entscheiden“
        packung, p_hinweise = logik.packung_pruefen(roh.get("packung"), heute)
        hinweise += p_hinweise
        if packung is not None:
            aus["packung"] = packung
        if geraete := logik.geraete_pruefen(roh.get("geraete")):  # ab 1.88.0 für peBs Geräteverwaltung
            aus["geraete"] = geraete
        rezepte, r_hinweise = RL.rezepte_pruefen(roh.get("rezepte"), heute)
        hinweise += r_hinweise
        aus["rezepte"] = rezepte
        aus["stand"] = _iso()
        bisher = dok.get("auswertung") or {}
        if not aus["vergleich"] and bisher.get("vergleich") and bisher.get("vergleich_von") in ("rueckfrage", "hand"):
            # Vergleich aus einer Rückfrage oder von Hand bleibt, wenn die neue Auswertung keinen hat
            aus.update(vergleich=bisher["vergleich"], vergleich_von=bisher["vergleich_von"])
        # ab 1.66.0: steuerlich wichtig? (Schritt 2r, Regeln in steuer_anleitung) – fehlt es, bleibt ein früherer Eintrag
        steuer, s_hinweise = SL.steuer_pruefen(roh.get("steuer"), heute)
        hinweise += s_hinweise
        if steuer is not None:
            aus.update(steuer=steuer, steuer_von="auswertung")
        elif isinstance(bisher.get("steuer"), dict):
            aus.update(steuer=bisher["steuer"], steuer_von=bisher.get("steuer_von") or "auswertung")
        else:
            hinweise.append("steuer fehlt – bitte nach steuer_anleitung angeben (auch {\"relevant\": false}).")
        # Kam das Dokument aus einer Mail, behalten gleich lautende Aufgaben deren Eingang (sie waren schon „neu“)
        aus_mail = self.mail.mail((dok.get("aus_mail") or {}).get("id"))
        dok["aufgaben"] = logik.aufgaben_zusammenfuehren(
            dok.get("aufgaben") or [], aus.pop("aufgaben"), jetzt=_iso(),
            frueher=logik.aufgaben_eingang((aus_mail or {}).get("aufgaben") or []))
        self.dubletten.aufgabe_dazu(dok)  # ab 1.87.0: eine offene Dubletten-Frage bleibt eine Aufgabe
        dok["auswertung"] = aus
        dok["warte_auf_neu"] = False
        dok.pop("ziel_wunsch", None)
        dok["fehler"] = ""
        ablage = dok.setdefault("ablage", {})
        if aus["ablage"] and not ablage.get("erledigt") and not dok.get("altbestand"):  # Altbestand: nur Paperless
            ablage.update(vorschlag=aus["ablage"]["ordner"], neu=aus["ablage"]["neu"],
                          dateiname=aus["ablage"]["dateiname"], grund=aus["ablage"]["grund"], fehler="")
        dok["status"] = "abgelegt" if ablage.get("erledigt") else "ausgewertet"
        rezept_erg = self._rezepte_aus_auswertung(dok, rezepte)
        self._steuer_aufgaben_schliessen(dok)  # Aufgaben „… für die Steuererklärung vormerken“ übernimmt die Liste
        self._speichern()
        ergebnis: dict[str, Any] = {"ok": True, "id": dok["id"], "hinweise": hinweise}
        if rezepte or rezept_erg["entfernt"]:
            ergebnis["rezepte"] = rezept_erg
        if (dok.get("aus_mail") or {}).get("id"):  # Aufgaben der Mail stehen jetzt beim Dokument
            ergebnis["mail_aufgaben_uebergeben"] = self.mail.aufgaben_uebergeben(dok["aus_mail"]["id"], dok)
        ergebnis["paperless"] = await self._paperless_eintragen(dok)
        self._steuer_planen([dok["id"]])  # Tag „Steuer“ und Feld „Steuerjahr“ in Paperless
        if self.einsortieren == EINSORTIEREN_AUTO and ablage.get("vorschlag") and not ablage.get("erledigt"):
            ergebnis["ablage"] = await self._ablegen(dok, ablage["vorschlag"], ablage.get("dateiname") or "",
                                                     neu_erlaubt=bool(ablage.get("neu")))
        elif dok.get("altbestand"):
            ergebnis["ablage"] = {"ok": True, "hinweis": "Altbestand – die Datei bleibt nur in Paperless."}
        elif self.einsortieren == EINSORTIEREN_AUS:
            ergebnis["ablage"] = {"ok": True, "hinweis": "Einsortieren ist aus – die Datei bleibt im Import-Ordner."}
        # an andere peBs-Integrationen weitergeben (Fahrtenbuch, Krankenkasse, Versicherungen, Strom & Wasser)
        ergebnis["weitergabe"] = self.post.nach_auswertung(dok)
        dok.pop("packung_stand", None)
        if packung is not None:
            ergebnis["packung"] = await self._packung_melden(dok)
        if aus.get("geraete") or dok.get("geraete_stand"):
            ergebnis["geraete"] = await self._geraete_melden(dok)
        self._speichern()
        if logik.rechnung_aus_dokument(dok) is not None:  # vielleicht schon bezahlt – in peBs Kontoauszüge nachsehen
            self._abgleich_planen()
        return ergebnis

    async def _paperless_eintragen(self, dok: dict[str, Any]) -> dict[str, Any]:
        """Titel, Absender, Typ, Datum, Tags und Notiz in Paperless setzen (nicht bei Duplikaten)."""
        pl = self._paperless()
        if pl is None or not dok.get("paperless_id"):
            return {"ok": False, "fehler": "Paperless-ngx ist nicht erreichbar oder das Dokument fehlt dort."}
        if dok.get("duplikat"):
            return {"ok": True, "hinweis": f"War schon in Paperless (#{dok['paperless_id']}) – dort nichts geändert."}
        a = dok["auswertung"]
        p = a["paperless"]
        try:
            korrespondent = await self._name_id(pl, "correspondents", p["korrespondent"], anlegen=True, auto=True)
            typ = await self._name_id(pl, "document_types", p["dokumenttyp"], anlegen=True, auto=True)
            tags: list[int] = []
            unbekannt: list[str] = []
            # ab 1.106.0: Ein Kassenbeleg bekommt seine Tags erst nach dem Abschließen im Belegformular – aus den
            # Kategorien von peBs Einkäufe (_beleg_tags); bis dahin bleibt er im Posteingang von Paperless
            for name in ([] if self._beleg_wartet(dok) else p["tags"]):
                nr = await self._name_id(pl, "tags", name, anlegen=False, auto=False)
                if nr is None:
                    unbekannt.append(name)
                elif nr not in tags:
                    tags.append(nr)
            if self.opt.get(CONF_IMPORT_TAG):
                nr = await self._name_id(pl, "tags", self.opt[CONF_IMPORT_TAG], anlegen=True, auto=False)
                if nr is not None and nr not in tags:
                    tags.append(nr)
            erledigen = None
            if self.opt.get(CONF_ERLEDIGEN_TAG):
                erledigen = await self._name_id(pl, "tags", self.opt[CONF_ERLEDIGEN_TAG],
                                                anlegen=bool(offene_aufgaben(dok)), auto=False)
            aktuell = await pl.dokument(dok["paperless_id"])
            alle = [int(t) for t in aktuell.get("tags") or []]
            alle += [t for t in tags if t not in alle]
            if erledigen is not None:
                if offene_aufgaben(dok) and erledigen not in alle:
                    alle.append(erledigen)
                elif not offene_aufgaben(dok) and erledigen in alle:
                    alle.remove(erledigen)
            werte: dict[str, Any] = {"title": logik.paperless_titel(p["titel"]), "tags": alle}
            if korrespondent is not None:
                werte["correspondent"] = korrespondent
            if typ is not None:
                werte["document_type"] = typ
            await pl.aendern(dok["paperless_id"], werte)
            if p.get("datum"):
                await pl.datum_setzen(dok["paperless_id"], p["datum"])
            notiz = await pl.notiz(dok["paperless_id"], logik.notiz_text(a, dok["aufgaben"], dt_util.now().date()))
        except QuellenFehler as err:
            dok["warnung"] = f"Paperless: {err}"[:300]
            return {"ok": False, "fehler": str(err)}
        dok["paperless_stand"] = _iso()
        if str(dok.get("warnung") or "").startswith("Paperless"):
            dok["warnung"] = ""
        aus: dict[str, Any] = {"ok": True, "notiz": notiz}
        if unbekannt:
            aus["hinweis"] = "Diese Tags gibt es in Paperless nicht und wurden nicht angelegt: " + ", ".join(unbekannt)
        return aus

    async def _ablegen(self, dok: dict[str, Any], ordner_rel: str, dateiname: str, *, neu_erlaubt: bool,
                       manuell: bool = False, umbenennen: bool | None = None) -> dict[str, Any]:
        """Datei in den Zielordner verschieben – aus dem Import-Ordner oder, schon einsortiert, in einen anderen Ordner.

        Fehlende Ordner nur, wenn erlaubt (oder von Hand). ``umbenennen``: None = Einstellung „Umbenennen“, True = den
        übergebenen Namen nehmen (Feld in der Karte), False = Namen behalten.
        """
        ablage = dok.setdefault("ablage", {})
        wd = self._webdav()
        if wd is None:
            return {"ok": False, "fehler": "WebDAV ist in Home Assistant nicht eingerichtet."}
        if not ((dok.get("schritte") or {}).get("drive") or {}).get("ok") or not dok.get("drive_pfad"):
            return {"ok": False, "fehler": "Die Datei liegt noch nicht in Synology Drive."}
        weitere = [b["wurzel"] for b in await self.ablage_bereiche()]
        rel = logik.ablage_ordner_sauber(ordner_rel, weitere)
        if not rel:
            if str(ordner_rel or "").strip().startswith("/"):
                return {"ok": False, "fehler": "Kein gültiger Zielordner – ein Pfad mit „/“ vorne muss in einem Bereich "
                                               "liegen, den peBs Ordnerstruktur nennt (z. B. dem gemeinsamen Ordner)."}
            return {"ok": False, "fehler": "Kein gültiger Zielordner."}
        ziel_ordner = self._ablage_abs(rel)
        if ist_unter(ziel_ordner, self.import_ordner):
            return {"ok": False, "fehler": "Der Zielordner darf nicht der Import-Ordner sein."}
        alt_pfad = dok["drive_pfad"]
        alt_ordner, alt_name = alt_pfad.rsplit("/", 1)
        umb = bool(self.opt.get(CONF_UMBENENNEN)) if umbenennen is None else umbenennen
        name = (dateiname_sauber(dateiname, endung(alt_name)) if (dateiname and umb) else "") or alt_name
        if ziel_ordner.rstrip("/") == alt_ordner.rstrip("/") and name == alt_name:
            return {"ok": False, "fehler": "Die Datei liegt schon in diesem Ordner."}
        neu: list[str] = []
        try:
            async with self._sem:
                if not await wd.existiert(ziel_ordner):
                    if not (neu_erlaubt or manuell):
                        ablage["fehler"] = f"Den Ordner „{rel}“ gibt es nicht – bitte das Ziel prüfen."
                        return {"ok": False, "fehler": ablage["fehler"]}
                    neu = await wd.ordner_anlegen(ziel_ordner)
                vorhandene = await wd.namen(ziel_ordner)
                if ziel_ordner.rstrip("/") == alt_ordner.rstrip("/"):
                    vorhandene.discard(alt_name)  # nur umbenennen: der eigene Name ist kein Hindernis
                for _versuch in range(2):
                    name = frei_name(name, vorhandene)
                    ziel = f"{ziel_ordner}/{name}"
                    try:
                        await wd.verschieben(alt_pfad, ziel)
                        break
                    except ZielExistiert:
                        vorhandene.add(name)
                else:
                    raise QuellenFehler("Am Ziel gibt es schon eine Datei mit diesem Namen.")
        except QuellenFehler as err:
            ablage["fehler"] = str(err)[:300]
            return {"ok": False, "fehler": str(err)}
        if ist_unter(alt_pfad, self.import_ordner):
            ablage["von"] = alt_pfad  # für „Zurück in den Import-Ordner“
        dok["drive_pfad"] = ziel
        neue_ordner = [self._ablage_rel(p) for p in neu]
        ablage.update(erledigt=_iso(), ziel=ziel, ordner=rel, fehler="", neue_ordner=neue_ordner,
                      angelegt=[*(ablage.get("angelegt") or []), *neue_ordner])
        ablage.pop("zurueck", None)
        if dok.get("auswertung"):
            dok["status"] = "abgelegt"
        geloescht = await self._leere_ordner_weg(dok, wd)
        self._ordner_cache_leeren()
        self._speichern()
        return {"ok": True, "ziel": ziel, "ordner": rel, "neue_ordner": neue_ordner, "geloeschte_ordner": geloescht}

    def _pfade_umziehen(self, daten: dict[str, Any]) -> dict[str, Any]:
        """peBs Ordnerstruktur hat Dateien oder Ordner verschoben: die gemerkten Pfade der Dokumente nachziehen.

        ``wege``: [{von, nach}] mit vollständigen Pfaden auf dem WebDAV-Server (Datei oder Ordner). Es wird nichts
        verschoben, nur der Pfad im Dokument geändert – wie nach „Einsortieren“."""
        wege = logik.wege_sauber(daten.get("wege"))
        geaendert: list[str] = []
        for dok in self.daten["dokumente"].values():
            alt = dok.get("drive_pfad")
            neu = logik.pfad_umziehen(alt, wege)
            if not neu or neu == alt:
                continue
            dok["drive_pfad"] = neu
            ablage = dok.get("ablage")
            if isinstance(ablage, dict):
                if ablage.get("ziel") == alt:
                    ablage["ziel"] = neu
                    ablage["ordner"] = self._ablage_rel(neu.rsplit("/", 1)[0])
                if ablage.get("von"):
                    ablage["von"] = logik.pfad_umziehen(ablage["von"], wege) or ablage["von"]
            geaendert.append(dok["id"])
        if geaendert:
            self._ordner_cache_leeren()
            self._speichern()
        return {"ok": True, "wege": len(wege), "geaendert": len(geaendert), "dokumente": geaendert}

    async def _leere_ordner_weg(self, dok: dict[str, Any], wd: WebDav) -> list[str]:
        """Ordner, die beim Einsortieren dieses Dokuments angelegt wurden und jetzt leer sind, wieder löschen.

        Nur diese Ordner, nur ganz leere (auch versteckte Einträge zählen) und nie der Ordner der Datei samt seinen
        Oberordnern. Rückgabe: gelöschte Ordner (relativ zur Ablage).
        """
        ablage = dok.get("ablage") or {}
        angelegt = [a for a in ablage.get("angelegt") or [] if rel_pfad_sauber(a)]
        if not angelegt or self.einsortieren == EINSORTIEREN_AUS:
            return []
        hier = (dok.get("drive_pfad") or "").rsplit("/", 1)[0]
        wurzeln = [self.ablage_wurzel, *[b["wurzel"] for b in await self.ablage_bereiche()]]
        geloescht: list[str] = []
        try:
            async with self._sem:
                for rel in sorted(set(angelegt), key=lambda x: x.count("/"), reverse=True):  # tiefste zuerst
                    pfad = self._ablage_abs(rel)
                    if ist_unter(hier, pfad) or ist_unter(pfad, self.import_ordner) or not any(
                            ist_unter(pfad, w) and pfad.rstrip("/") != w.rstrip("/") for w in wurzeln):
                        continue
                    inhalt = await wd.eintraege(pfad, "1")
                    if inhalt is None:  # gibt es schon nicht mehr
                        geloescht.append(rel)
                        continue
                    if any(e["pfad"].rstrip("/") != pfad.rstrip("/") for e in inhalt):
                        continue  # nicht leer – bleibt
                    await wd.loeschen(pfad, ordner=True)
                    geloescht.append(rel)
        except QuellenFehler as err:
            _LOGGER.warning("peBs Assistent: leeren Ordner nicht gelöscht: %s", err)
        if geloescht:
            ablage["angelegt"] = [a for a in angelegt if a not in geloescht]
        return geloescht

    async def _ablage_zurueck(self, dok: dict[str, Any]) -> dict[str, Any]:
        """Einsortieren rückgängig: Datei zurück in den Import-Ordner (alter Name), Dokument wieder in die Liste."""
        ablage = dok.setdefault("ablage", {})
        if not ablage.get("erledigt"):
            return {"ok": False, "fehler": "Das Dokument ist nicht einsortiert."}
        wd = self._webdav()
        if wd is None:
            return {"ok": False, "fehler": "WebDAV ist in Home Assistant nicht eingerichtet."}
        if not dok.get("drive_pfad"):
            return {"ok": False, "fehler": "Die Datei liegt nicht in Synology Drive."}
        alt_pfad = dok["drive_pfad"]
        if not ist_unter(alt_pfad, self.import_ordner):
            von = ablage.get("von") or ""
            name = (von if ist_unter(von, self.import_ordner) else alt_pfad).rsplit("/", 1)[-1]
            ordner = self.import_ordner.rstrip("/")
            try:
                async with self._sem:
                    await wd.ordner_anlegen(ordner)
                    vorhandene = await wd.namen(ordner)
                    for _versuch in range(2):
                        name = frei_name(name, vorhandene)
                        ziel = f"{ordner}/{name}"
                        self.post.eigene_datei(name)  # nicht als neue Datei im Import-Ordner einlesen
                        try:
                            await wd.verschieben(alt_pfad, ziel)
                            break
                        except ZielExistiert:
                            vorhandene.add(name)
                    else:
                        raise QuellenFehler("Im Import-Ordner gibt es schon eine Datei mit diesem Namen.")
            except QuellenFehler as err:
                return {"ok": False, "fehler": str(err)}
            dok["drive_pfad"] = ziel
        for schluessel in ("erledigt", "ziel", "ordner", "neue_ordner", "fehler"):
            ablage.pop(schluessel, None)
        ablage["zurueck"] = _iso()
        if dok.get("status") == "abgelegt":
            dok["status"] = "ausgewertet"
        dok["abgeschlossen"] = ""
        dok["auto_zu_nein"] = True
        geloescht = await self._leere_ordner_weg(dok, wd)
        self._ordner_cache_leeren()
        self._speichern()
        return {"ok": True, "ziel": dok["drive_pfad"], "geloeschte_ordner": geloescht}

    @callback
    def _lauf(self, daten: dict[str, Any]) -> dict[str, Any]:
        """Rückmeldung der geplanten Aufgabe nach jedem Lauf."""
        abgeholt = self.daten["anweisung"]
        self.daten["lauf"] = {
            "zeit": _iso(), "text": txt(daten.get("text"), 300), "fehler": txt(daten.get("fehler"), 300),
            "anzahl": int(daten.get("anzahl") or 0) if str(daten.get("anzahl") or "0").isdigit() else 0,
            "sofort": wahr(daten.get("sofort")),
            # Hat der Lauf die Arbeitsanweisung aus der Integration geholt (kurzer Text in der Aufgabe)?
            "anweisung": abgeholt.get("version") if logik.anweisung_im_lauf(abgeholt.get("abgeholt"),
                                                                           dt_util.now()) else None,
        }
        sofort = self.daten["sofort"]
        sofort["gemeldet"] = _iso()
        nachstarten = sofort.pop("nachstarten", False)
        self._speichern()
        # danach gleich weiter, wenn noch etwas wartet – auch Mails, die gewünscht geprüft werden (je Lauf höchstens 40)
        if (nachstarten or self._sofort_ids() or self._auftrag_ids_faellig() or self._fremd_wartet() or
                self.mail.sofort_ids()) and self.start.aktiv:
            self._sofort_planen()
        return {"ok": True}

    # ------------------------------------------------------------ Anweisung für die Claude-Aufgabe

    async def _anweisung_texte(self) -> dict[str, str]:
        if self._anweisung is None:
            self._anweisung = await self.hass.async_add_executor_job(dateien.anweisung_lesen)
        return self._anweisung

    async def _anweisung_abholen(self, daten: dict[str, Any]) -> dict[str, Any]:
        """Für die Claude-Aufgabe (kurzer Text): die Arbeitsanweisung dieser Version, mit Name und Bundesland."""
        texte = await self._anweisung_texte()
        name, bundesland = txt(daten.get("name"), 60), txt(daten.get("bundesland"), 60)
        alt = self.daten["anweisung"]
        self.daten["anweisung"] = {"abgeholt": _iso(), "version": VERSION, "name": name or alt.get("name") or "",
                                   "bundesland": bundesland or alt.get("bundesland") or ""}
        self._speichern()
        text = logik.anweisung_einsetzen(texte["arbeitsanweisung"], name, bundesland)
        antwort: dict[str, Any] = {"ok": True, "version": VERSION, "text": text}
        if not name or not bundesland:
            antwort["hinweis"] = "name und bundesland fehlen – <Name> und <Bundesland> bleiben im Text stehen."
        return antwort

    async def anweisung_anzeige(self) -> dict[str, Any]:
        """Für die Karte (Einstellungen): kurzer Text zum Einfügen, Arbeitsanweisung zum Nachlesen, wann abgeholt."""
        texte = await self._anweisung_texte()
        a = self.daten["anweisung"]
        name, bundesland = a.get("name") or "", a.get("bundesland") or ""
        lauf = self.daten["lauf"]
        return {
            "version": VERSION,
            "aufgabe": logik.anweisung_einsetzen(texte["aufgabe"], name, bundesland),
            "text": logik.anweisung_einsetzen(texte["arbeitsanweisung"], name, bundesland),
            "abgeholt": a.get("abgeholt"), "abgeholt_version": a.get("version"),
            "lauf_zeit": lauf.get("zeit"), "lauf_anweisung": lauf.get("anweisung"),
        }

    @callback
    def aufgabe_aendern(self, daten: dict[str, Any]) -> dict[str, Any]:
        """Aufgabe abhaken, wieder öffnen, umbenennen, Frist ändern oder ausblenden (Karte und To-do-Liste). Ab 1.59.0
        schließt status auch ohne Tun ab: hat_sich_erledigt, abgelehnt („nein – mache ich nicht“), ignoriert. Ab 1.61.0
        stellt spaeter (Tag) sie bis zu diesem Tag zurück; leer, ein anderer Zustand oder abhaken holt sie zurück."""
        dok = self._eintrag(daten.get("id"))
        if dok is None:
            return {"ok": False, "fehler": "Unbekannte Dokument-Kennung."}
        aufgabe = next((a for a in dok.get("aufgaben") or [] if a.get("id") == daten.get("aufgabe")), None)
        if aufgabe is None:
            return {"ok": False, "fehler": "Unbekannte Aufgabe."}
        status = None
        if "status" in daten:  # offen, zu_pruefen, zu_klaeren, wartet – abgeschlossen: erledigt und ab 1.59.0
            status = logik.status_sauber(daten.get("status"))  # hat_sich_erledigt, abgelehnt, ignoriert
            eigen = HW.eigen_text(daten.get("status"))  # ab 1.117.0: eigene Antwort „eigen:<Text>“
            if eigen:  # gedeutet (erledigt, stimmt nicht, später …), sonst „zu klären“
                status = HW.deuten(eigen) or "zu_klaeren"
                if status == "spaeter":
                    status = "offen"
                    if not daten.get("spaeter"):
                        daten = {**daten, "spaeter": (dt_util.now().date() + timedelta(
                            days=HW.EIGEN_SPAETER_TAGE)).isoformat()}
            if status is None:
                return {"ok": False, "fehler": "Unbekannter Zustand (offen, zu_pruefen, zu_klaeren, wartet, erledigt, "
                                              "hat_sich_erledigt, abgelehnt, ignoriert, falsch)."}
        heute = dt_util.now().date()
        spaeter = None
        if "spaeter" in daten:  # ab 1.61.0: zurückstellen bis zu einem Tag („“ = gleich wieder unter „Zu tun“)
            spaeter, fehler = logik.spaeter_sauber(daten.get("spaeter"), heute)
            if fehler:
                return {"ok": False, "fehler": fehler}
        war_mit_zahlung = bool(aufgabe.get("mit_zahlung")) and bool(aufgabe.get("erledigt"))
        war_mit_doppelt = bool(aufgabe.get("mit_doppelt")) and bool(aufgabe.get("erledigt"))
        # ab 1.96.0: von selbst als vermutlich erledigt abgeschlossen – gehört dir, sobald du sie öffnest oder umstellst
        mit_vermutung = (logik.aufgabe_status(aufgabe), aufgabe.get("erledigt")) if aufgabe.get("mit_vermutung") \
            else None
        if "status" in daten or "erledigt" in daten:
            aufgabe.pop("mit_mail", None)  # von Hand geändert: „Wieder öffnen“ einer erledigten Mail lässt sie in Ruhe
            aufgabe.pop("mit_zahlung", None)  # ebenso „Wieder offen“ im Reiter Zahlungen
            aufgabe.pop("mit_doppelt", None)  # ebenso „Nicht doppelt“ (ab 1.63.0)
            aufgabe.pop("mit_termin", None)  # ebenso „Rückgängig“ einer Terminänderung (ab 1.60.0)
            if not self._rezept_sync:  # ebenso ein wieder offenes Rezept
                aufgabe.pop("mit_rezept", None)
        if status is not None:
            war = logik.aufgabe_status(aufgabe)
            aufgabe["status"] = status
            if HW.eigen_text(daten.get("status")):  # der eigene Text bleibt an der Aufgabe, bis der Zustand wechselt
                aufgabe["eigen"] = HW.eigen_text(daten.get("status"))
            else:
                aufgabe.pop("eigen", None)
            # Abgeschlossen – mit oder ohne Tun – ist sie am Zeitpunkt in „erledigt“. Ein Wechsel zwischen den
            # Abschlüssen behält ihn; nur „erledigt“ nach „ignoriert“ usw. heißt: jetzt getan (zählt etwa als Tag der
            # Zahlung, ab dem die Buchung gesucht wird)
            if status not in logik.AUFGABE_ABSCHLUSS:
                aufgabe["erledigt"] = None
            elif not aufgabe.get("erledigt") or (status == "erledigt" and war != "erledigt"):
                aufgabe["erledigt"] = _iso()
        elif "erledigt" in daten:  # Haken (Karte, To-do-Liste): andere Zustände bleiben beim Öffnen erhalten
            if wahr(daten.get("erledigt")):
                # Schon ohne Tun abgeschlossen (die To-do-Liste schickt den Haken z. B. beim Umbenennen mit): bleibt so
                if logik.aufgabe_status(aufgabe) not in logik.AUFGABE_NICHT_GEMACHT:
                    aufgabe.update(erledigt=aufgabe.get("erledigt") or _iso(), status="erledigt")
            else:
                aufgabe["erledigt"] = None
                if aufgabe.get("status") in logik.AUFGABE_ABSCHLUSS:
                    aufgabe["status"] = "offen"
        if spaeter:  # zurückstellen – eine abgeschlossene Aufgabe ist damit wieder offen, ab ihrem Tag
            if aufgabe.get("erledigt"):
                aufgabe["erledigt"] = None
                if aufgabe.get("status") in logik.AUFGABE_ABSCHLUSS:
                    aufgabe["status"] = "offen"
            self._spaeter_setzen(aufgabe, spaeter, heute)
        elif aufgabe.get("spaeter") and (spaeter == "" or "status" in daten or "erledigt" in daten):
            self._spaeter_weg(aufgabe, heute)  # „jetzt zurückholen“, ein anderer Zustand oder abgehakt
        if mit_vermutung and (logik.aufgabe_status(aufgabe), aufgabe.get("erledigt")) != mit_vermutung:
            self._vermutung_loesen(dok, aufgabe)
        if "notiz" in daten:
            aufgabe["notiz"] = maskieren(txt(daten.get("notiz"), 300))
        if "geloescht" in daten:
            aufgabe["geloescht"] = wahr(daten.get("geloescht"))
        if "text" in daten and txt(daten.get("text"), 300) and txt(daten.get("text"), 300) != aufgabe["text"]:
            aufgabe.setdefault("text_original", aufgabe["text"])
            aufgabe["text"] = txt(daten.get("text"), 300)
        if "bis" in daten:
            aufgabe["bis"] = datum_sauber(daten.get("bis"), dt_util.now().date()) or None
            aufgabe["bis_geaendert"] = True
        if ("status" in daten or "erledigt" in daten) and not self._rezept_sync and not dok.get("mail"):
            self._rezepte_nach_aufgabe(dok, aufgabe)  # „Rezept einlösen“ abgehakt: Rezepte als eingelöst markieren
        if ("status" in daten or "erledigt" in daten) and aufgabe.get("system") == "weiterleiten":
            self.post.weiterleiten_beantwortet(dok, aufgabe)  # „Weiterleiten an …?“ mit Ja oder Nein (ab 1.85.0)
        if war_mit_zahlung and isinstance(dok.get("zahlung_hand"), dict) and not self._vollstaendig(dok):
            if not aufgabe.get("erledigt"):
                # Die Aufgabe, die „Als bezahlt markieren“ abgehakt hat, ist wieder offen: dann ist es auch nicht bezahlt
                dok.pop("zahlung_hand", None)
                self._archiv_loesen(dok)
            elif not any(logik.aufgabe_gemacht(a) for a in logik.zahlungsaufgaben(dok)):
                # … oder jetzt ohne Tun abgeschlossen (ab 1.59.0): keine Zahlung nötig – es wird keine Buchung gesucht
                dok["zahlung_hand"]["art"] = "keine"
        if war_mit_doppelt and not aufgabe.get("erledigt") and self._doppelt(dok):
            # Die Aufgabe, die das Aussortieren als Doppel abgeschlossen hat, ist wieder offen (ab 1.63.0): dann ist der
            # Eintrag auch nicht mehr doppelt – und wird es nicht von selbst wieder
            self._doppelt_aufheben(dok, merken=True)
        if ("status" in daten or "erledigt" in daten) and self._keine_zahlung(dok):
            dok.pop("zahlung_vorschlaege", None)  # nichts zu zahlen – unsichere Vorschläge braucht es nicht mehr
        self._speichern(dok)
        if not dok.get("mail"):
            self._tags_abgleichen_planen(dok["id"])
        return {"ok": True, "handlung": handlung_gesamt(dok), "status": logik.aufgabe_status(aufgabe),
                "spaeter": aufgabe.get("spaeter") if logik.aufgabe_spaeter(aufgabe, heute) else ""}

    # ------------------------------------------------------------ Aus Antworten lernen (ab 1.118.0, lernen.py)

    @staticmethod
    def aufgabe_titel(dok: dict[str, Any], aufgabe: dict[str, Any]) -> str:
        """Woran dieselbe Sache wiedererkannt wird: Text der Aufgabe und Absender."""
        absender = (dok.get("auswertung") or {}).get("absender") or dok.get("von_name") or ""
        return f"{aufgabe.get('text') or ''}{f' – {absender}' if absender else ''}"

    def _aufgabe_von_hand(self, daten: dict[str, Any]) -> dict[str, Any]:
        """Dienst aufgabe (Karte): wie ``aufgabe_aendern``, dazu merken, was du geantwortet hast. Was Claude, der Abgleich
        oder die Automatik ändern, geht an ``aufgabe_aendern`` direkt und zählt nicht als deine Antwort."""
        erg = self.aufgabe_aendern(daten)
        if not erg.get("ok"):
            return erg
        if {"status", "erledigt", "notiz"} & set(daten):
            dok = self._eintrag(daten.get("id")) or {}
            a = next((x for x in dok.get("aufgaben") or [] if x.get("id") == daten.get("aufgabe")), {})
            self.lernen.antwort_merken(f"{dok.get('id')}:{a.get('id')}", self.aufgabe_titel(dok, a), {
                "status": logik.aufgabe_status(a), "eigen": a.get("eigen") or "", "zeit": _iso(),
                "notiz": a.get("notiz") if "notiz" in daten else ""})
            self._store.async_delay_save(lambda: self.daten, 2)
        if text := LN.verstanden(daten.get("status")):
            erg["text"] = text
        return erg

    def aufgaben_gelernt(self, dok: dict[str, Any], aufgaben: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Für die Karte: an offene Aufgaben schreiben, was du früher zur selben Sache geantwortet hast."""
        if not self.lernen.lern["wissen"]:
            return aufgaben
        for a in aufgaben:
            if not a.get("erledigt"):
                hid = f"{dok.get('id')}:{a.get('id')}"
                eigene = next((w.get("zeit") for w in self.lernen.lern["wissen"] if w.get("id") == hid), "")
                if w := self.lernen.frueher(hid, self.aufgabe_titel(dok, a), eigene):
                    a["wissen"] = w
        return aufgaben

    def _mit_eigener_antwort(self, k: str) -> list[str]:
        aus = [f"{a['dok']}:{a['id']}" for a in self.aufgaben_liste() if LN.schluessel(a.get("eigen")) == k]
        return aus + [f"ordnung:{i}" for i, a in self.ordnung.daten["antworten"].items()
                      if isinstance(a, dict) and LN.schluessel(a.get("eigen")) == k]

    async def _eigene_neu_setzen(self, hid: str, wert: str) -> dict[str, Any]:
        vorn, _, rest = hid.partition(":")
        if vorn == "ordnung":
            return self.ordnung.beantworten(rest, wert, None, None)
        return self._aufgabe_von_hand({"id": vorn, "aufgabe": rest, "status": wert})

    @callback
    def _alte_abschliessen(self, jetzt: datetime) -> int:
        """Im Takt (ab 1.94.0): alte Dokumente mit „nichts zu tun“ von selbst abschließen – dieselbe Prüfung wie „Alle
        abschließen“ (_nichts_grund), Datum älter als ALT_TAGE, frühestens ALT_WARTEN_S nach der Auswertung. Jedes nur
        einmal (auto_zu); was du zurückholst oder neu auswerten lässt, bleibt offen (auto_zu_nein)."""
        if not wahr(self.opt.get(CONF_ALTE_ABSCHLIESSEN, True)):
            return 0
        heute, bis, n = jetzt.date(), str(self.daten.get("abgleich", {}).get("bis") or ""), 0
        for dok in self.daten["dokumente"].values():
            if dok.get("abgeschlossen") or not logik.alt_ohne_aufgabe(dok, heute, ALT_TAGE):
                continue
            stand = _zeit((dok.get("auswertung") or {}).get("stand"))
            if stand and (jetzt - stand).total_seconds() < ALT_WARTEN_S:
                continue
            if self._nichts_grund(dok, heute, bis) == "":
                dok["abgeschlossen"] = dok["auto_zu"] = _iso()
                n += 1
        if n:
            _LOGGER.info("peBs Assistent: %s alte Dokumente ohne Aufgabe abgeschlossen", n)
            self._speichern()
        return n

    def _spaeter_wieder(self, heute: date) -> None:
        """Im Takt (ab 1.61.0): Mit einem neuen Tag kommen zurückgestellte Aufgaben wieder – Karte, Sensor und
        To-do-Liste erfahren es, auch wenn sich sonst nichts ändert."""
        tag, vorher = heute.isoformat(), self._spaeter_tag
        if tag == vorher:
            return
        self._spaeter_tag = tag
        if vorher and any(vorher < str(a.get("spaeter") or "")[:10] <= tag and not a.get("erledigt")
                          for e in [*self.daten["dokumente"].values(), *self.mail.daten["mails"].values()]
                          for a in e.get("aufgaben") or []):
            async_dispatcher_send(self.hass, SIGNAL_NEU)

    @staticmethod
    def _spaeter_setzen(aufgabe: dict[str, Any], tag: str, heute: date) -> None:
        """Zurückstellen bis tag (ab 1.61.0): Eingang wird der Beginn dieses Tages – dann steht sie dort als „neu“
        wieder unter „Zu tun“. Der Eingang davor bleibt in erstellt_vorher (beim erneuten Zurückstellen der erste)."""
        if not logik.aufgabe_spaeter(aufgabe, heute):
            aufgabe["erstellt_vorher"] = aufgabe.get("erstellt")
        beginn = date.fromisoformat(tag)
        aufgabe["spaeter"] = tag
        aufgabe["erstellt"] = _iso(datetime(beginn.year, beginn.month, beginn.day, tzinfo=dt_util.now().tzinfo))

    @staticmethod
    def _spaeter_weg(aufgabe: dict[str, Any], heute: date) -> None:
        """Nicht mehr zurückgestellt: vor ihrem Tag zurückgeholt (auch abgehakt), gilt der Eingang davor wieder; danach
        (schon wieder da) bleibt der Tag, an dem sie wiederkam."""
        if str(aufgabe.get("spaeter") or "")[:10] > heute.isoformat() and aufgabe.get("erstellt_vorher"):
            aufgabe["erstellt"] = aufgabe["erstellt_vorher"]
        aufgabe.pop("spaeter", None)
        aufgabe.pop("erstellt_vorher", None)

    # ------------------------------------------------------------ E-Rezepte (Rezeptliste)

    def _rezepte_aus_auswertung(self, dok: dict[str, Any], rezepte: list[dict[str, Any]]) -> dict[str, Any]:
        """Rezepte einer Auswertung in die Rezeptliste übernehmen (gleiche ergänzen, nicht mehr genannte desselben
        Dokuments entfernen) und die Aufgaben „Rezept einlösen“ danach richten."""
        erg = RL.rezepte_uebernehmen(self.daten["rezepte"], rezepte, quelle="auswertung", jetzt=_iso(),
                                     dokument=dok["id"])
        self._rezept_aufgaben_abgleichen(dok["id"])
        return {k: erg[k] for k in ("neu", "ergaenzt", "eingeloest", "entfernt")}

    def _rezept_aufgaben_abgleichen(self, dok_id: str) -> None:
        """Aufgaben „Rezept einlösen“ eines Dokuments nach seinen Rezepten richten: Ohne Frist bekommen sie die
        früheste „einlösbar bis“; sind alle ihre Rezepte eingelöst, werden sie abgehakt (Marke mit_rezept) – ist wieder
        eins offen, öffnen sich die so abgehakten wieder."""
        dok = self._dok(dok_id)
        rezepte = [r for r in self.daten["rezepte"].values() if r.get("dokument") == dok_id]
        if dok is None or not rezepte:
            return
        self._rezept_sync = True
        try:
            for a in dok.get("aufgaben") or []:
                if a.get("geloescht") or not RL.rezept_aufgabe(a.get("text")):
                    continue
                offen = [r for r in RL.aufgabe_betrifft(a.get("text"), rezepte) if r.get("status") != "eingeloest"]
                fristen = sorted(r["einloesbar_bis"] for r in offen if r.get("einloesbar_bis"))
                if fristen and not a.get("bis") and not a.get("bis_geaendert"):
                    a["bis"] = fristen[0]
                if not offen and not a.get("erledigt"):
                    self.aufgabe_aendern({"id": dok_id, "aufgabe": a["id"], "status": "erledigt",
                                          "notiz": RL.NOTIZ_AUTOMATISCH})
                    a["mit_rezept"] = True
                elif offen and a.get("erledigt") and a.get("mit_rezept"):
                    self.aufgabe_aendern({"id": dok_id, "aufgabe": a["id"], "status": "offen"})
                    a.pop("mit_rezept", None)
                    if a.get("notiz") == RL.NOTIZ_AUTOMATISCH:
                        a["notiz"] = ""
        finally:
            self._rezept_sync = False

    def _rezepte_nach_aufgabe(self, dok: dict[str, Any], aufgabe: dict[str, Any]) -> None:
        """Aufgabe „Rezept einlösen“ von Hand abgehakt (Karte, To-do-Liste): ihre offenen Rezepte gelten als eingelöst
        (Marke mit_aufgabe); wieder geöffnet – oder ab 1.59.0 ohne Tun abgeschlossen (hat sich erledigt, nein – mache
        ich nicht, ignoriert; dann ist nichts eingelöst) –, sind die so markierten wieder offen."""
        if not RL.rezept_aufgabe(aufgabe.get("text")):
            return
        rezepte = [r for r in self.daten["rezepte"].values() if r.get("dokument") == dok["id"]]
        jetzt = _iso()
        gemacht = logik.aufgabe_gemacht(aufgabe)
        for r in RL.aufgabe_betrifft(aufgabe.get("text"), rezepte):
            if gemacht and r.get("status") != "eingeloest":
                RL.rezept_status(r, True, jetzt=jetzt)
                r["mit_aufgabe"] = True
            elif not gemacht and r.get("mit_aufgabe"):
                RL.rezept_status(r, False, jetzt=jetzt)

    def _rezept_dienst(self, daten: dict[str, Any]) -> dict[str, Any]:
        """Karte: Rezept eintragen (anlegen), ändern (Felder wie in der Auswertung; leeres einloesbar_bis = aus
        Ausstellung und Art berechnen), als eingelöst markieren (eingeloest, optional am), wieder öffnen (offen) oder
        entfernen. Aufgaben „Rezept einlösen“ des Dokuments ziehen mit."""
        aktion = str(daten.get("aktion") or "").strip().lower()
        heute = dt_util.now().date()
        jetzt = _iso()
        bestand = self.daten["rezepte"]
        if aktion == "anlegen":
            neu, hinweise = RL.rezept_pruefen({k: v for k, v in daten.items() if k in RL.FELDER}, heute)
            if neu is None or not neu["medikament"]:
                return {"ok": False, "fehler": "Bitte das Medikament eintragen."}
            eintrag = RL.neues_rezept(neu, quelle="hand", jetzt=jetzt)
            bestand[eintrag["id"]] = eintrag
            RL.aufraeumen(bestand, heute, REZEPT_AUFBEWAHREN_TAGE, REZEPT_MAX)
            self._speichern()
            return {"ok": True, "id": eintrag["id"], "hinweise": hinweise}
        r = bestand.get(str(daten.get("id") or "").strip())
        if r is None:
            return {"ok": False, "fehler": "Dieses Rezept steht nicht mehr in der Liste."}
        hinweise = []
        if aktion == "aendern":
            ok, fehler, hinweise = RL.rezept_aendern(r, {f: daten[f] for f in RL.FELDER if f in daten}, heute=heute,
                                                     jetzt=jetzt)
            if not ok:
                return {"ok": False, "fehler": fehler}
        elif aktion in ("eingeloest", "offen"):
            RL.rezept_status(r, aktion == "eingeloest", jetzt=jetzt, am=daten.get("am"), heute=heute)
            r.pop("mit_aufgabe", None)
        elif aktion == "entfernen":
            bestand.pop(r["id"], None)
        else:
            return {"ok": False, "fehler": f"Unbekannte Aktion „{txt(aktion, 30)}“ (anlegen, aendern, eingeloest, "
                                           "offen, entfernen)."}
        if r.get("dokument"):
            self._rezept_aufgaben_abgleichen(r["dokument"])
        self._speichern()
        return {"ok": True, "id": r["id"], "hinweise": hinweise}

    @callback
    def _geteilt(self, ereignis: Any) -> None:
        """Home-Assistant-App: „Teilen“ → Home Assistant. Hat es mit einem E-Rezept zu tun, kommt es in die Rezeptliste;
        zum Nachsehen bleibt, was ankam – ohne Zugangscode. Alles andere bleibt unberührt."""
        erg = RL.teilen_lesen(getattr(ereignis, "data", None), dt_util.now().date())
        if erg is None:
            return
        jetzt = _iso()
        uebernahme = RL.rezepte_uebernehmen(self.daten["rezepte"], erg["rezepte"], quelle="geteilt", jetzt=jetzt)
        stand = self.daten["rezepte_stand"]
        eintrag = {"zeit": jetzt, "app": erg["app"], "text": erg["text"], "rezepte": uebernahme["ids"],
                   "neu": uebernahme["neu"], "ergaenzt": uebernahme["ergaenzt"]}
        stand["geteilt"] = [eintrag, *(stand.get("geteilt") or [])][:REZEPT_GETEILT_MAX]
        _LOGGER.debug("peBs Assistent: E-Rezept geteilt – %s neu, %s ergänzt", uebernahme["neu"],
                      uebernahme["ergaenzt"])
        self._speichern()

    def rezepte_anzeige(self) -> list[dict[str, Any]]:
        """Rezeptliste für Karte und Sensor: sortiert, mit Tagen bis zum Ablauf, Stand und Text, dazu Titel des
        Dokuments und ob eine offene Aufgabe „Rezept einlösen“ es schon unter „Zu tun“ zeigt (aufgabe_offen). Ab
        1.59.0 aufgabe_zu: Ist ihre Aufgabe ohne Tun abgeschlossen (hat sich erledigt, nein – mache ich nicht,
        ignoriert), der Zustand als Text – dann steht das Rezept nicht unter „Zu tun“, bleibt aber offen."""
        heute = dt_util.now().date()
        alle = list(self.daten["rezepte"].values())
        aus = []
        for r in RL.sortiert(alle):
            e = RL.rezept_anzeige(r, heute)
            dok = self._dok(r.get("dokument"))
            e["aufgabe_offen"] = False
            e["aufgabe_zu"] = ""
            if dok is None:
                e["dokument"] = ""
            else:
                e["dok_titel"] = (dok.get("auswertung") or {}).get("titel") or dok.get("titel_eingabe") or dok["name"]
                geschwister = [x for x in alle if x.get("dokument") == dok["id"]]
                eigene = [a for a in dok.get("aufgaben") or [] if RL.rezept_aufgabe(a.get("text"))
                          and not a.get("geloescht")
                          and any(x["id"] == r["id"] for x in RL.aufgabe_betrifft(a.get("text"), geschwister))]
                e["aufgabe_offen"] = any(not a.get("erledigt") for a in eigene)
                ohne_tun = [logik.aufgabe_status(a) for a in eigene if a.get("erledigt")
                            and logik.aufgabe_status(a) in logik.AUFGABE_NICHT_GEMACHT]
                if ohne_tun and not e["aufgabe_offen"]:
                    e["aufgabe_zu"] = logik.AUFGABE_STATUS_TEXT[ohne_tun[0]]
            aus.append(e)
        return aus

    @callback
    def _tags_abgleichen_planen(self, dok_id: str) -> None:
        if not self.opt.get(CONF_ERLEDIGEN_TAG) and not self.opt.get(CONF_BEZAHLT_TAG):
            return
        if alt := self._tag_timer.pop(dok_id, None):
            alt()
        self._tag_timer[dok_id] = async_call_later(self.hass, 5, partial(self._tags_abgleichen, dok_id))

    async def _tags_abgleichen(self, dok_id: str, _jetzt: Any = None) -> None:
        """Tags in Paperless: „Zu erledigen“, solange Aufgaben offen sind; „Bezahlt“, sobald die Zahlung einer
        Rechnung in peBs Kontoauszüge gefunden ist (beide Namen in den Einstellungen, leer = keiner)."""
        self._tag_timer.pop(dok_id, None)
        async with self._tag_sperre:
            dok = self._dok(dok_id)
            pl = self._paperless()
            if dok is None or pl is None or not dok.get("paperless_id") or dok.get("duplikat") or not dok.get(
                    "auswertung"):
                return
            dazu: list[int] = []
            weg: list[int] = []
            bezahlt = self.opt.get(CONF_BEZAHLT_TAG) or ""
            try:
                for name, an in ((self.opt.get(CONF_ERLEDIGEN_TAG), bool(offene_aufgaben(dok))),
                                 (bezahlt, self._bezahlt_stand(dok) is not None)):
                    if not name:
                        continue
                    nr = await self._name_id(pl, "tags", name, anlegen=an, auto=False)
                    if nr is not None:
                        (dazu if an else weg).append(nr)
                if dazu or weg:
                    await pl.tags_setzen(dok["paperless_id"], dazu, weg)
            except QuellenFehler as err:
                _LOGGER.warning("peBs Assistent: Tag in Paperless nicht angepasst: %s", err)
                return
            stand = self._bezahlt_stand(dok)
            if stand is not None and stand.get("tag") != bezahlt:
                stand["tag"] = bezahlt  # gesetzt – nach dem Start nicht noch einmal
                self._speichern()

    # ------------------------------------------------------------ Belegformular (ab 1.106.0, peBs Einkäufe ab 1.14.0)

    def _beleg_formular_da(self) -> bool:
        return self.hass.services.has_service(BELEG_DOMAIN, BELEG_DIENST)

    def beleg_stand(self, pid: int) -> str:
        """offen | abgeschlossen | "" (kein Kassenbeleg bzw. peBs Einkäufe ohne Formular). Ein gerade ausgewerteter
        Beleg, den peBs Einkäufe noch nicht gemeldet hat, gilt als offen."""
        if not self._beleg_formular_da():
            return ""
        merk = self.daten["belege"].get(str(pid))
        if merk:
            return str(merk.get("stand") or "")
        return "offen" if any(d.get("paperless_id") == pid and not d.get("duplikat") and self._beleg_wartet(d)
                              for d in self.daten["dokumente"].values()) else ""

    def _beleg_wartet(self, dok: dict[str, Any]) -> bool:
        """Ist das Dokument ein Kassenbeleg, dessen Formular noch nicht abgeschlossen ist?"""
        if not isinstance((dok.get("auswertung") or {}).get("einkauf"), dict) or not self._beleg_formular_da():
            return False
        merk = self.daten["belege"].get(str(dok.get("paperless_id") or ""))
        if merk:
            return merk.get("stand") != "abgeschlossen"
        # noch nichts von peBs Einkäufe gehört: kurz nach der Auswertung ist das normal – meldet es sich gar nicht
        # (der Beleg wurde dort kein Bon), soll das Dokument nicht für immer im Posteingang warten
        stand = dt_util.parse_datetime(str((dok.get("auswertung") or {}).get("stand") or ""))
        return stand is None or dt_util.now() - stand < timedelta(minutes=BELEG_WARTEN_MIN)

    def belege_offen(self) -> set[int]:
        """Paperless-Kennungen der Belege, die noch im Formular warten (die Paperless-Ordnung lässt sie in Ruhe)."""
        if not self._beleg_formular_da():
            return set()
        aus = {int(pid) for pid, x in self.daten["belege"].items() if x.get("stand") == "offen" and pid.isdigit()}
        for d in self.daten["dokumente"].values():
            if d.get("paperless_id") and self._beleg_wartet(d):
                aus.add(int(d["paperless_id"]))
        return aus

    async def _beleg_stand_dienst(self, daten: dict[str, Any]) -> dict[str, Any]:
        """Dienst beleg_stand: peBs Einkäufe meldet je Beleg, ob das Formular offen oder abgeschlossen ist, und beim
        Abschließen die Tags aus den Kategorien. Die setzt der Assistent in Paperless (fehlende legt er an, vorher von
        hier gesetzte, die nicht mehr passen, nimmt er weg); danach nimmt die Regel in Home Assistant das Dokument aus
        dem Posteingang. Antwort: ok_ids = angekommen (peBs Einkäufe schickt den Rest beim nächsten Lauf wieder)."""
        belege = logik.beleg_stand_sauber(daten.get("belege"))
        if not belege:
            return {"ok": False, "fehler": "Keine Belege genannt (Feld belege)."}
        ok_ids: list[int] = []
        fehler: list[str] = []
        geaendert = False
        for b in belege:
            pid = b["paperless_id"]
            merk = self.daten["belege"].setdefault(str(pid), {})
            if merk.get("stand") != b["stand"]:
                merk.update(stand=b["stand"], zeit=_iso())
                geaendert = True
            if b["tags"] is None or b["tags"] == merk.get("tags"):
                ok_ids.append(pid)
                continue
            grund = await self._beleg_tags(pid, b["tags"], merk)
            if grund:
                merk["versuche"] = int(merk.get("versuche") or 0) + 1
                fehler.append(f"#{pid}: {grund}")
                if merk["versuche"] >= BELEG_TAG_VERSUCHE:  # nicht ewig wiederholen lassen
                    merk.update(tags=b["tags"], fehler=grund[:200])
                    ok_ids.append(pid)
            else:
                merk.pop("versuche", None)
                merk.pop("fehler", None)
                ok_ids.append(pid)
            geaendert = True
        if geaendert:
            self._speichern()
            async_dispatcher_send(self.hass, SIGNAL_NEU)
        return {"ok": not fehler, "ok_ids": ok_ids, "fehler": "; ".join(fehler)[:500]}

    async def _beleg_tags(self, pid: int, namen: list[str], merk: dict[str, Any]) -> str:
        """Tags eines abgeschlossenen Belegs in Paperless setzen. Rückgabe: "" oder der Grund, warum es nicht ging."""
        pl = self._paperless()
        if pl is None:
            return "Paperless-ngx ist nicht erreichbar."
        async with self._tag_sperre:
            try:
                dazu: list[int] = []
                for name in namen:
                    nr = await self._name_id(pl, "tags", name, anlegen=True, auto=False)
                    if nr is not None and nr not in dazu:
                        dazu.append(nr)
                weg = [int(n) for n in merk.get("gesetzt") or [] if int(n) not in dazu]
                await pl.tags_setzen(pid, dazu, weg)
            except QuellenFehler as err:
                _LOGGER.warning("peBs Assistent: Tags des Belegs #%s nicht gesetzt: %s", pid, err)
                return str(err)[:200]
        merk.update(tags=list(namen), gesetzt=dazu, gesetzt_am=_iso())
        self.hass.bus.async_fire(EREIGNIS_PAPERLESS, {"herkunft": BELEG_DOMAIN, "schluessel": "", "auftrag": "",
                                                      "was": "tags", "anzahl": 1, "paperless_id": pid})
        return ""

    def _bezahlt_stand(self, dok: dict[str, Any]) -> dict[str, Any] | None:
        """Woran der Tag „Bezahlt“ hängt: die gefundene Zahlung – sonst „Als bezahlt markieren“ bzw. ab 1.71.0 „Bar
        bezahlt“ von Hand (überwiesen oder bar, nicht „keine Zahlung nötig“). None: nicht bezahlt."""
        if self._vollstaendig(dok):
            return dok["zahlung"]
        h = dok.get("zahlung_hand")
        return h if isinstance(h, dict) and (h.get("art") or "ueberwiesen") in ("ueberwiesen", "bar") else None

    @callback
    def _neu_auswerten(self, daten: dict[str, Any]) -> dict[str, Any]:
        ids = logik.ids_sauber(daten.get("ids") or daten.get("id"), MAX_SAMMEL) or []
        einzeln = set(ids)
        if wahr(daten.get("alle_im_import")):
            ohne = wahr(daten.get("nur_ohne_vorschlag"))
            ids += [d["id"] for d in self.daten["dokumente"].values() if d.get("auswertung") and
                    not (d.get("ablage") or {}).get("erledigt") and not d.get("abgeschlossen") and
                    not (ohne and (d.get("ablage") or {}).get("vorschlag")) and d["id"] not in ids]
        neu = 0
        for dok_id in ids:
            dok = self._dok(dok_id)
            if dok is None or not ((dok.get("schritte") or {}).get("paperless") or {}).get("ok"):
                continue
            dok.update(warte_auf_neu=True, starts=0, status="wartet")
            if dok_id in einzeln:
                dok["auto_zu_nein"] = True
                dok["abgeschlossen"] = ""  # wer ein Dokument neu auswerten lässt, arbeitet wieder daran
            neu += 1
        if not neu:
            return {"ok": False, "fehler": "Kein passendes Dokument (es muss in Paperless verarbeitet sein)."}
        self._speichern()
        return {"ok": True, "anzahl": neu, "sofort": self._sofort_planen()}

    async def _ablegen_dienst(self, daten: dict[str, Any]) -> dict[str, Any]:
        """Einsortieren (Karte): ein Dokument – auf Wunsch gleich abschließen –, in einen anderen Ordner, zurück in den
        Import-Ordner oder mehrere auf einmal (``ids``, jeweils in den vorgeschlagenen Ordner)."""
        if daten.get("ids") not in (None, "", []):
            if wahr(daten.get("zurueck")):
                return await self._viele(daten, self._ablage_zurueck_dienst)
            return await self._ablegen_alle(daten)
        dok = self._dok(daten.get("id"))
        if dok is None:
            return {"ok": False, "fehler": "Unbekannte Dokument-Kennung."}
        if wahr(daten.get("zurueck")):
            return await self._ablage_zurueck(dok)
        ablage = dok.setdefault("ablage", {})
        ordner = txt(daten.get("ordner"), 300)
        abschliessen = wahr(daten.get("abschliessen"))
        if ablage.get("erledigt") and not ordner and "dateiname" not in daten:
            if not abschliessen:
                return {"ok": False, "fehler": "Das Dokument ist schon abgelegt."}
            return {"ok": True, "ziel": dok.get("drive_pfad"), **self._abschluss(dok, daten)}
        if ablage.get("erledigt"):
            ordner = ordner or ablage.get("ordner") or ""  # nur umbenennen
        ordner = ordner or ablage.get("vorschlag") or ""
        if not ordner:
            return {"ok": False, "fehler": "Kein Zielordner angegeben."}
        if "dateiname" in daten:  # Feld in der Karte: dieser Name gilt, auch wenn „Umbenennen“ aus ist
            dateiname = txt(daten.get("dateiname"), 150)
            umbenennen: bool | None = bool(dateiname)
        else:
            dateiname, umbenennen = ("" if ablage.get("erledigt") else ablage.get("dateiname") or ""), None
        ergebnis = await self._ablegen(dok, ordner, dateiname, neu_erlaubt=True, manuell=True, umbenennen=umbenennen)
        if ergebnis.get("ok") and abschliessen:
            ergebnis.update(self._abschluss(dok, daten))
        return ergebnis

    async def _ablegen_alle(self, daten: dict[str, Any]) -> dict[str, Any]:
        """„Alle einsortieren“: jedes Dokument in seinen vorgeschlagenen Ordner (Name nach der Einstellung). Mit
        ``abschliessen`` werden die abgeschlossen, bei denen nichts mehr zu tun ist – Aufgaben werden nie abgehakt. Mit
        ``ordner`` (ab 1.82.0, mehrere markieren) kommen alle in diesen Ordner, auch schon einsortierte."""
        fest = txt(daten.get("ordner"), 300)
        ids = logik.ids_sauber(daten.get("ids"), MAX_SAMMEL) or []
        abschliessen = wahr(daten.get("abschliessen"))
        eingeordnet: list[str] = []
        abgeschlossen: list[str] = []
        offen: list[str] = []
        fehler: list[dict[str, str]] = []
        for dok_id in ids:
            dok = self._dok(dok_id)
            if dok is None:
                continue
            ablage = dok.setdefault("ablage", {})
            titel = (dok.get("auswertung") or {}).get("titel") or dok.get("name") or dok_id
            if fest or not ablage.get("erledigt"):
                if not (fest or ablage.get("vorschlag")):
                    fehler.append({"id": dok_id, "titel": titel, "fehler": "Kein Ordner-Vorschlag."})
                    continue
                name = "" if ablage.get("erledigt") else ablage.get("dateiname") or ""  # einsortiert: Name bleibt
                erg = await self._ablegen(dok, fest or ablage["vorschlag"], name, neu_erlaubt=True, manuell=True)
                if not erg.get("ok"):
                    fehler.append({"id": dok_id, "titel": titel, "fehler": erg.get("fehler") or "Fehler"})
                    continue
                eingeordnet.append(dok_id)
            if abschliessen and not dok.get("abgeschlossen"):
                if offene_aufgaben(dok):
                    offen.append(dok_id)
                else:
                    dok["abgeschlossen"] = _iso()
                    abgeschlossen.append(dok_id)
        self._speichern()
        return {"ok": bool(eingeordnet or abgeschlossen) or not fehler, "eingeordnet": len(eingeordnet),
                "abgeschlossen": len(abgeschlossen), "offen": len(offen), "fehler": fehler,
                "ids_abgeschlossen": abgeschlossen, "ids_eingeordnet": eingeordnet}

    async def _ablage_zurueck_dienst(self, daten: dict[str, Any]) -> dict[str, Any]:
        dok = self._dok(daten.get("id"))
        return await self._ablage_zurueck(dok) if dok else {"ok": False, "fehler": "Unbekannte Dokument-Kennung."}

    async def _viele(self, daten: dict[str, Any], einzeln: Any) -> dict[str, Any]:
        """Ab 1.82.0 – einen Dienst für ein Dokument (``einzeln``) der Reihe nach für ``ids`` ausführen. Antwort: ok
        (mindestens eins geklappt), anzahl, ids (geklappt) und fehler (Liste mit id, titel, fehler)."""
        geklappt: list[str] = []
        fehler: list[dict[str, str]] = []
        for dok_id in logik.ids_sauber(daten.get("ids"), MAX_SAMMEL) or []:
            dok = self._dok(dok_id)
            if dok is None:
                continue
            titel = (dok.get("auswertung") or {}).get("titel") or dok.get("name") or dok_id
            erg = einzeln({**{k: v for k, v in daten.items() if k != "ids"}, "id": dok_id})
            if hasattr(erg, "__await__"):
                erg = await erg
            if erg.get("ok"):
                geklappt.append(dok_id)
            else:
                fehler.append({"id": dok_id, "titel": titel, "fehler": erg.get("fehler") or "Fehler"})
        if not geklappt and not fehler:
            fehler.append({"id": "", "titel": "", "fehler": "Unbekannte Dokument-Kennung."})
        return {"ok": bool(geklappt), "anzahl": len(geklappt), "ids": geklappt, "fehler": fehler}

    @callback
    def _abschluss(self, dok: dict[str, Any], daten: dict[str, Any]) -> dict[str, Any]:
        """Dokument abschließen; mit ``aufgaben_erledigen`` werden offene Aufgaben dabei abgehakt."""
        erledigt = 0
        if wahr(daten.get("aufgaben_erledigen")):
            jetzt = _iso()
            for a in offene_aufgaben(dok):
                a.update(erledigt=jetzt, status="erledigt")
                a.pop("mit_rezept", None)
                self._rezepte_nach_aufgabe(dok, a)  # „Rezept einlösen“ mit abgehakt: Rezepte als eingelöst markieren
                erledigt += 1
            if erledigt:
                self._tags_abgleichen_planen(dok["id"])  # Tag „Zu erledigen“ in Paperless entfernen
        if not dok.get("abgeschlossen"):
            dok["abgeschlossen"] = _iso()
        self._speichern()
        return {"abgeschlossen": dok["abgeschlossen"], "aufgaben_erledigt": erledigt,
                "aufgaben_offen": len(offene_aufgaben(dok))}

    @callback
    def _abschliessen(self, daten: dict[str, Any]) -> dict[str, Any]:
        """Dokumente aus der Liste nehmen (bleiben unter „Abgeschlossen“) oder mit ``wieder_oeffnen`` zurückholen. Ab
        1.65.0 mit ``nichts_zu_tun``: nur, was „nichts zu tun“ trägt und keinen Blick mehr braucht
        (_nichts_abschliessen)."""
        roh = daten.get("ids") if daten.get("ids") not in (None, "", []) else daten.get("id")
        ids = logik.ids_sauber(roh, MAX_ABSCHLUSS)
        if wahr(daten.get("nichts_zu_tun")) and not wahr(daten.get("wieder_oeffnen")):
            return self._nichts_abschliessen(ids)
        doks = [d for d in (self._dok(i) for i in ids or []) if d is not None]
        if not doks:
            return {"ok": False, "fehler": "Unbekannte Dokument-Kennung."}
        if wahr(daten.get("wieder_oeffnen")):
            for dok in doks:
                dok["abgeschlossen"] = ""
                dok["auto_zu_nein"] = True  # von dir zurückgeholt – nicht wieder von selbst abschließen
            self._speichern()
            return {"ok": True, "anzahl": len(doks)}
        ergebnisse = [self._abschluss(dok, daten) for dok in doks]
        return {"ok": True, "anzahl": len(doks), "aufgaben_erledigt": sum(e["aufgaben_erledigt"] for e in ergebnisse),
                "aufgaben_offen": sum(e["aufgaben_offen"] for e in ergebnisse)}

    def _nichts_grund(self, dok: dict[str, Any], heute: date, bis: str,
                      rechnung: dict[str, Any] | None | bool = False) -> str | None:
        """Ab 1.65.0: logik.nichts_zu_tun_grund mit dem Stand der Zahlung (``rechnung``: schon berechnet wie in
        ergebnis(), sonst False) und „liegt noch zum Einsortieren im Import-Ordner“ (nur, wenn Einsortieren an ist)."""
        if dok.get("abgeschlossen") or handlung_gesamt(dok) != "nein":
            return None
        if self._beleg_wartet(dok) and not dok.get("warte_auf_neu") and dok.get("status") not in logik.STATUS_IN_ARBEIT:
            return "beleg"  # ab 1.106.0: das Belegformular ist noch offen (peBs Einkäufe)
        if rechnung is False:
            rechnung = self.zahlung_status(dok, heute, bis)
        pfad = dok.get("drive_pfad") or ""
        einsortieren = (self.einsortieren != EINSORTIEREN_AUS and bool(pfad) and ist_unter(pfad, self.import_ordner)
                        and not (dok.get("ablage") or {}).get("erledigt"))
        return logik.nichts_zu_tun_grund(dok, str((rechnung or {}).get("stand") or ""), einsortieren)

    @callback
    def _nichts_abschliessen(self, ids: list[str] | None) -> dict[str, Any]:
        """Ab 1.65.0 – „Alle mit „nichts zu tun“ abschließen“ (Karte): die genannten Dokumente (``ids`` – was die Karte
        zeigt und nicht abgewählt ist), ohne ``ids`` alle; abgeschlossen wird nur, was jetzt noch „nichts zu tun“ trägt
        und keinen Blick mehr braucht (logik.nichts_zu_tun_grund). Aufgaben, Paperless und Drive bleiben, wie sie sind.
        Antwort: anzahl, ids (für „Rückgängig“: abschliessen mit ids und wieder_oeffnen), uebersprungen und gruende
        (Grund → Anzahl; „anders“ = genannt, aber inzwischen nicht mehr „nichts zu tun“ oder schon abgeschlossen)."""
        heute = dt_util.now().date()
        bis = str(self.daten.get("abgleich", {}).get("bis") or "")
        if ids is None:
            doks = list(self.daten["dokumente"].values())
        else:
            doks = [d for d in (self._dok(i) for i in ids) if d is not None]
            if not doks:
                return {"ok": False, "fehler": "Unbekannte Dokument-Kennung."}
        jetzt = _iso()
        zu: list[str] = []
        gruende: dict[str, int] = {}
        for dok in doks:
            grund = self._nichts_grund(dok, heute, bis)
            if grund == "":
                dok["abgeschlossen"] = jetzt
                zu.append(dok["id"])
            elif grund or ids is not None:
                gruende[grund or "anders"] = gruende.get(grund or "anders", 0) + 1
        aus: dict[str, Any] = {"ok": bool(zu), "anzahl": len(zu), "ids": zu, "uebersprungen": sum(gruende.values()),
                               "gruende": gruende}
        if zu:
            self._speichern()
        else:
            aus["fehler"] = ("Keins mehr abzuschließen – inzwischen gibt es bei allen etwas zu tun oder zu prüfen."
                             if ids is not None else "Kein Dokument mit „nichts zu tun“, das sich abschließen lässt.")
        return aus

    async def _ordner(self) -> dict[str, Any]:
        """Vorhandene Ordner unter der Ablage für die Auswahl in der Karte – nur, wenn Einsortieren an ist."""
        if self.einsortieren == EINSORTIEREN_AUS:
            return {"ok": False, "fehler": "Einsortieren ist aus – deine Ordner in Drive werden nicht angesehen."}
        rahmen = await self._ablage_rahmen()
        if rahmen.get("fehler"):
            return {"ok": False, "fehler": rahmen["fehler"]}
        return {"ok": True, "ordner": rahmen["ordner"], "gekuerzt": rahmen["gekuerzt"], "wurzel": rahmen["wurzel"],
                "name": rahmen.get("name") or "", "weitere": [{k: b.get(k) for k in ("name", "wurzel", "gemeinsam",
                                                                                   "ordner", "gekuerzt", "fehler")}
                                                            for b in rahmen.get("weitere") or []]}

    async def _wiederholen(self, daten: dict[str, Any]) -> dict[str, Any]:
        dok = self._dok(daten.get("id"))
        if dok is None:
            return {"ok": False, "fehler": "Unbekannte Dokument-Kennung."}
        if wahr(daten.get("ohne_entsperren")):  # ab 1.57.0: PDF mit Passwort so verarbeiten, wie es ist
            self.schutz.ohne_entsperren(dok)
        if dok.get("art_fest") == "finanzguru":  # Finanzguru-Export: nur die Übergabe an peBs Kontoauszüge
            ka = dok.setdefault("schritte", {}).setdefault("kontoauszuege", {})
            if ka.get("ok"):
                return {"ok": True, "hinweis": "Schon an peBs Kontoauszüge übergeben."}
            ka["versuche"] = 0
            dok.update(status="neu", fehler="", warnung="")
            self._speichern()
            self._verarbeiten_planen(dok["id"])
            return {"ok": True}
        if dok.get("auswertung") and any(w.get("status") == "fehler" for w in dok.get("weitergaben") or []):
            self.post.nach_auswertung(dok)  # Weitergabe an andere Integrationen noch einmal versuchen
        s = dok.setdefault("schritte", {})
        paperless = s.setdefault("paperless", {})
        pl = self._paperless()
        if not paperless.get("ok") and paperless.get("kennung") and pl is not None:
            nr = await self._nach_pruefsumme(dok, pl)  # vielleicht ist es dort längst angekommen
            if nr and not paperless.get("duplikat"):
                dok["paperless_id"] = nr
                paperless.update(ok=True, fertig=_iso(), fehler="", aufgegeben=False)
                dok.update(fehler="", warnung="")
                await self._paperless_fertig(dok, pl)
                if self._dok(dok["id"]) is None:
                    return {"ok": True, "hinweis": "War eine Dublette – gelöscht."}
        if not paperless.get("ok"):
            if paperless.get("aufgegeben") or not paperless.get("kennung"):
                s["paperless"] = {}
            else:  # dieselbe Verarbeitung weiter abwarten – alle Fristen beginnen neu
                for schluessel in ("abgelaufen", "abgelaufen_bei", "nachgefragt", "gesehen", "begonnen", "stand"):
                    paperless.pop(schluessel, None)
                paperless["gesendet"] = _iso()
        if not (s.get("drive") or {}).get("ok"):
            s["drive"] = {}
        t = dok.get("textebene") or {}
        if t.get("wiederholbar") or (t.get("status") == "offen" and t.get("versuche")):
            t.update(status="offen", versuche=0, fehler="", wiederholbar=False)  # Textebene gleich noch einmal
        dok.update(fehler="", warnung="")
        if not s["paperless"].get("ok"):
            dok["status"] = "neu"
        self._speichern()
        self._verarbeiten_planen(dok["id"])
        ergebnis: dict[str, Any] = {"ok": True}
        ablage = dok.get("ablage") or {}
        if ablage.get("fehler") and ablage.get("vorschlag") and self.einsortieren == EINSORTIEREN_AUTO:
            ergebnis["ablage"] = await self._ablegen(dok, ablage["vorschlag"], ablage.get("dateiname") or "",
                                                     neu_erlaubt=bool(ablage.get("neu")))
        return ergebnis

    async def _entfernen(self, daten: dict[str, Any]) -> dict[str, Any]:
        """Aus der Liste nehmen; auf Wunsch auch in Paperless (Papierkorb) und Drive löschen."""
        dok = self._dok(daten.get("id"))
        if dok is None:
            return {"ok": False, "fehler": "Unbekannte Dokument-Kennung."}
        hinweise = []
        if wahr(daten.get("paperless_loeschen")) and dok.get("paperless_id"):
            if dok.get("duplikat"):
                hinweise.append("In Paperless nicht gelöscht – es war schon vorher dort.")
            else:
                pl = self._paperless()
                if pl is None:
                    return {"ok": False, "fehler": "Paperless-ngx ist nicht eingerichtet."}
                try:
                    await pl.loeschen(dok["paperless_id"])
                except QuellenFehler as err:
                    return {"ok": False, "fehler": f"Paperless: {err}"}
                hinweise.append("In Paperless gelöscht (Papierkorb).")
        if wahr(daten.get("drive_loeschen")) and self._drive_eigen(dok):
            wd = self._webdav()
            if wd is None:
                return {"ok": False, "fehler": "WebDAV ist nicht eingerichtet."}
            try:
                await wd.loeschen(dok["drive_pfad"])
            except QuellenFehler as err:
                return {"ok": False, "fehler": f"Synology Drive: {err}"}
            hinweise.append("In Synology Drive gelöscht.")
        await self._aus_liste(dok)
        self._speichern()
        return {"ok": True, "hinweise": hinweise}

    @staticmethod
    def _drive_eigen(dok: dict[str, Any]) -> bool:
        """Liegt die Datei in Synology Drive, weil der Assistent sie dort abgelegt hat? (Nur die wird mit gelöscht.)"""
        return bool(dok.get("drive_pfad") and ((dok.get("schritte") or {}).get("drive") or {}).get("ok"))

    async def _aus_liste(self, dok: dict[str, Any]) -> None:
        """Dokument aus der Liste nehmen: laufende Verarbeitung anhalten, eigene Dateien hier löschen, Beleg von der
        Buchung lösen, Rezepte aus seiner Auswertung mitnehmen (ohne zu speichern)."""
        if aufgabe := self._laufend.pop(dok["id"], None):
            if hasattr(aufgabe, "cancel"):
                aufgabe.cancel()
        if dok.get("lokal"):
            await self.hass.async_add_executor_job(dateien.ordner_loeschen, os.path.dirname(dok["lokal"]))
        if dok.get("zahlung"):
            await self._belege_loesen(dok["id"])  # die Rechnung hängt dann auch nicht mehr an der Buchung
        # Rezepte aus seiner Auswertung gehen mit; geteilte und von Hand geänderte bleiben – ohne Dokument
        for r in [r for r in self.daten["rezepte"].values() if r.get("dokument") == dok["id"]]:
            if r.get("hand") or r.get("quelle") != "auswertung":
                r["dokument"] = ""
            else:
                self.daten["rezepte"].pop(r["id"], None)
        self.daten["dokumente"].pop(dok["id"], None)

    async def _ueberall_loeschen(self, daten: dict[str, Any]) -> dict[str, Any]:
        """Ab 1.54.0: ein Dokument überall löschen – in Paperless (Papierkorb, dort wiederherstellbar), im Assistenten
        jeden Eintrag mit dieser Paperless-Kennung samt der Datei, die der Assistent in Synology Drive abgelegt hat, und
        offene Aufträge „Werte lesen“ dazu. Für Knöpfe anderer peBs-Karten (z. B. „Dokument überall löschen“ in peBs
        Gehaltsabrechnungen), nur Administratoren, nie für die Claude-Aufgabe. Klappt Paperless nicht, bleibt alles,
        wie es war; eine Datei in Drive, die sich nicht löschen lässt, nennt die Antwort (der Eintrag geht trotzdem)."""
        dok = None
        kennung = txt(daten.get("id"), 40)
        if kennung:
            dok = self._dok(kennung)
            if dok is None:
                return {"ok": False, "fehler": "Unbekannte Dokument-Kennung – nichts gelöscht."}
        pid: int | None = None
        if daten.get("paperless_id") not in (None, ""):
            try:  # auch 4711.0 aus einem Zahlenfeld
                zahl = float(str(daten.get("paperless_id")).strip())
                pid = int(zahl) if zahl.is_integer() else 0
            except (TypeError, ValueError, OverflowError):
                pid = 0
            if pid <= 0:
                return {"ok": False, "fehler": "paperless_id: bitte die Kennung des Dokuments in Paperless (eine Zahl)."}
        if dok is not None and dok.get("paperless_id"):
            if pid is not None and pid != int(dok["paperless_id"]):
                return {"ok": False, "fehler": "id und paperless_id gehören zu verschiedenen Dokumenten – nichts "
                                               "gelöscht."}
            pid = int(dok["paperless_id"])
        if pid is None and dok is None:
            return {"ok": False, "fehler": "Welches Dokument? paperless_id (oder id) fehlt – nichts gelöscht."}
        doks = [d for d in self._sortiert() if pid is not None and str(d.get("paperless_id") or "") == str(pid)]
        if dok is not None and dok not in doks:
            doks.append(dok)
        orte: list[str] = []
        hinweise: list[str] = []
        if pid is not None:
            pl = self._paperless()
            if pl is None:
                return {"ok": False, "fehler": "Paperless-ngx ist nicht eingerichtet – nichts gelöscht."}
            try:
                await pl.loeschen(pid)
            except QuellenFehler as err:
                return {"ok": False, "fehler": f"Paperless: {err} – nichts gelöscht."}
            orte.append("in Paperless (Papierkorb)")
        drive = 0
        for d in doks:
            if self._drive_eigen(d):
                wd = self._webdav()
                try:
                    if wd is None:
                        raise QuellenFehler("WebDAV ist nicht eingerichtet")
                    await wd.loeschen(d["drive_pfad"])
                    drive += 1
                except QuellenFehler as err:
                    hinweise.append(f"Die Datei in Synology Drive ließ sich nicht löschen ({err}) – bitte von Hand: "
                                    f"{d['drive_pfad']}")
            await self._aus_liste(d)
        abgebrochen = self.lesen.abbrechen_fuer(pid) if pid is not None else 0
        if doks or abgebrochen:
            self._speichern()
        if doks:
            orte.append("im Assistenten" + (f" ({len(doks)} Einträge)" if len(doks) > 1 else ""))
        if drive:
            orte.append("in Synology Drive" + (f" ({drive} Dateien)" if drive > 1 else ""))
        if pid is not None:
            self.hass.bus.async_fire(EREIGNIS_PAPERLESS, {
                "herkunft": txt(daten.get("herkunft"), 60), "schluessel": "", "auftrag": "", "was": "loeschen",
                "anzahl": 1, "paperless_id": pid})
        text = "Gelöscht " + (", ".join(orte[:-1]) + " und " + orte[-1] if len(orte) > 1 else orte[0]) + "."
        _LOGGER.info("peBs Assistent: Dokument überall gelöscht (Paperless %s, %s im Assistenten, %s in Drive)", pid,
                     len(doks), drive)
        return {"ok": True, "text": " ".join([text, *hinweise]), "paperless": pid is not None, "assistent": len(doks),
                "drive": drive, "abgebrochen": abgebrochen, "hinweise": hinweise}

    @callback
    def _einstellungen(self, daten: dict[str, Any]) -> dict[str, Any]:
        haushalt_neu = False
        if "geburtsdaten" in daten:  # ab 1.70.0: in daten["haushalt"], nicht in den Optionen (kein Neuladen)
            haushalt_neu, fehler = self._geburtsdaten_setzen(daten["geburtsdaten"])
            if fehler:
                return {"ok": False, "fehler": fehler}
        neu = dict(self.entry.options or {})
        if daten.get("einsortieren") in EINSORTIEREN_ARTEN:
            neu[CONF_EINSORTIEREN] = daten["einsortieren"]
        if "umbenennen" in daten:
            neu[CONF_UMBENENNEN] = wahr(daten["umbenennen"])
        if "beobachten" in daten:
            neu[CONF_BEOBACHTEN] = wahr(daten["beobachten"])
            if neu[CONF_BEOBACHTEN] and not self.post.an:
                self.post.neu_beginnen()  # was jetzt schon (länger) im Ordner liegt, bleibt liegen
        if "paperless_eingang" in daten:
            neu[CONF_PAPERLESS_EINGANG] = wahr(daten["paperless_eingang"])
            if neu[CONF_PAPERLESS_EINGANG] and not self.pl_eingang.an:
                self.pl_eingang.neu_beginnen()  # was schon in Paperless liegt, bleibt dort
                self._speichern()
        if "rezepte_teilen" in daten:
            neu[CONF_REZEPTE_TEILEN] = wahr(daten["rezepte_teilen"])
        if "alte_abschliessen" in daten:
            neu[CONF_ALTE_ABSCHLIESSEN] = wahr(daten["alte_abschliessen"])
        if "textebene" in daten:
            neu[CONF_TEXTEBENE] = wahr(daten["textebene"])
        if "termine" in daten:  # ab 1.60.0: Termine im Kalender für Rückfragen
            neu[CONF_TERMINE] = wahr(daten["termine"])
        if "termine_aus" in daten:  # Kalender, die Claude nicht sehen soll
            roh = daten.get("termine_aus")
            liste = roh if isinstance(roh, list) else re.split(r"[\s,;]+", str(roh or ""))
            neu[CONF_TERMINE_AUS] = sorted({str(x).strip() for x in liste
                                            if re.fullmatch(r"calendar\.[a-z0-9_]+", str(x).strip())})
        if "postfach" in daten:
            wert = str(daten.get("postfach") or "").strip()
            if wert and wert not in {p["wert"] for p in self.mail.postfaecher()}:
                return {"ok": False, "fehler": "Dieses Postfach gibt es nicht – eine IMAP-Integration wählen."}
            neu[CONF_POSTFACH] = wert
        if str(daten.get("mail_claude") or "") in MAIL_CLAUDE_ARTEN:
            neu[CONF_MAIL_CLAUDE] = str(daten["mail_claude"])
        if str(daten.get("mail_uebernehmen") or "") in MAIL_UEBERNEHMEN_ARTEN:
            neu[CONF_MAIL_UEBERNEHMEN] = str(daten["mail_uebernehmen"])
        if "mail_aufbewahren" in daten:
            try:
                tage = int(daten["mail_aufbewahren"])
            except (TypeError, ValueError):
                tage = 0
            if tage not in MAIL_AUFBEWAHREN_TAGE:
                return {"ok": False, "fehler": "Aufbewahren: 14, 30, 45, 90 oder 180 Tage."}
            neu[CONF_MAIL_AUFBEWAHREN] = tage
        if neu == dict(self.entry.options or {}):
            return {"ok": True, "geaendert": haushalt_neu}
        self.hass.config_entries.async_update_entry(self.entry, options=neu)
        return {"ok": True, "geaendert": True}

    async def _pruefen(self) -> dict[str, Any]:
        """Verbindungen prüfen, ohne Ordner aufzulisten (nur der Import- und der Ablage-Ordner selbst)."""
        aus: dict[str, Any] = {"paperless": {}, "webdav": {}}
        pl = self._paperless()
        if pl is None:
            aus["paperless"] = {"ok": False, "fehler": "Paperless-ngx ist in Home Assistant nicht eingerichtet."}
        else:
            try:
                aus["paperless"] = {**await pl.pruefen(), "url": pl.url}
            except QuellenFehler as err:
                aus["paperless"] = {"ok": False, "fehler": str(err)}
        wd = self._webdav()
        if wd is None:
            aus["webdav"] = {"ok": False, "fehler": "WebDAV ist nicht eingerichtet oder abgeschaltet."}
        else:
            try:
                aus["webdav"] = {
                    "ok": True,
                    "ablage_wurzel": await wd.existiert(self.ablage_wurzel),
                    "import_ordner": await wd.existiert(self.import_ordner),
                }
                if not aus["webdav"]["ablage_wurzel"]:
                    aus["webdav"].update(ok=False, fehler=f"Den Ordner „{self.ablage_wurzel}“ gibt es nicht.")
            except QuellenFehler as err:
                aus["webdav"] = {"ok": False, "fehler": str(err)}
        aus["ok"] = bool(aus["paperless"].get("ok") and (aus["webdav"].get("ok") or wd is None))
        return aus

    # ------------------------------------------------------------ Rückfragen an Claude (Aufträge je Dokument)

    def _auftraege(self) -> list[tuple[dict[str, Any], dict[str, Any]]]:
        """Alle Rückfragen mit ihrem Dokument – bzw. mit ihrer Frage aus einer anderen peBs-Karte."""
        return ([(a, d) for d in self._sortiert() for a in d.get("auftraege") or []]
                + [(a, m) for m in self.mail.aelteste_zuerst() for a in m.get("auftraege") or []]
                + [(a, f) for f in self._fragen() for a in f.get("auftraege") or []])

    def _fragen(self) -> list[dict[str, Any]]:
        """Fragen aus anderen peBs-Karten (je Eintrag eine), älteste zuerst."""
        return sorted(self.daten["fragen"].values(), key=lambda f: f.get("erstellt") or "")

    def _auftrag_finden(self, kennung: Any) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
        k = str(kennung or "").strip()
        return next(((a, d) for a, d in self._auftraege() if a.get("id") == k), (None, None))

    @staticmethod
    def _auftrag_ist_faellig(a: dict[str, Any], jetzt: datetime) -> bool:
        """Für die Claude-Aufgabe fällig: sofort, „mit dem nächsten Lauf“ oder der geplante Zeitpunkt ist erreicht."""
        if a.get("status") == "faellig":
            return True
        zeitpunkt = _zeit(a.get("faellig"))
        return a.get("status") == "geplant" and zeitpunkt is not None and zeitpunkt <= jetzt

    def _auftrag_ids_faellig(self) -> list[str]:
        """Fällige Rückfragen, für die Home Assistant die Aufgabe selbst startet („mit dem nächsten Lauf“ wartet)."""
        jetzt = dt_util.now()
        return [a["id"] for a, _d in self._auftraege() if a.get("wann") != "lauf" and
                self._auftrag_ist_faellig(a, jetzt) and int(a.get("starts") or 0) < MAX_SOFORT_JE_AUFTRAG]

    def _naechster_lauf(self) -> datetime | None:
        return logik.naechster_lauf(self.opt.get(CONF_PLAN), dt_util.now())

    def naechster_lauf_iso(self) -> str:
        """Nächster geplanter Lauf laut den eingetragenen Uhrzeiten (für Karte und Sensor)."""
        naechster = self._naechster_lauf()
        return _iso(naechster) if naechster else ""

    def _auftrag_hinweis(self, a: dict[str, Any], ort: str = "hier beim Dokument") -> str:
        jetzt = dt_util.now()
        lauf = self._naechster_lauf()
        beim_lauf = f"beim nächsten geplanten Lauf ({logik.zeit_text(lauf, jetzt)})" if lauf else \
            "beim nächsten geplanten Lauf"
        if a["wann"] == "lauf":
            return f"Claude beantwortet die Frage {beim_lauf}."
        zeitpunkt = _zeit(a.get("faellig"))
        if not self.start.aktiv:
            frueh = "" if a["wann"] == "sofort" else f", frühestens {logik.zeit_text(zeitpunkt, jetzt)}"
            return f"Ohne Token für den Sofort-Start beantwortet Claude die Frage {beim_lauf}{frueh}."
        if a["wann"] == "sofort":
            return f"Claude kümmert sich gleich darum – die Antwort erscheint {ort}."
        return f"Geplant für {logik.zeit_text(zeitpunkt, jetzt)} – die Antwort erscheint {ort}."

    def _auftrag(self, daten: dict[str, Any]) -> dict[str, Any]:
        """Karte: Rückfrage an Claude zu einem Dokument stellen (aktion neu) oder eine vorhandene abbrechen,
        entfernen, als gelesen markieren oder einen Vorschlag daraus übernehmen."""
        aktion = str(daten.get("aktion") or "neu").strip().lower()
        jetzt = dt_util.now()
        if aktion == "neu":
            dok = self._eintrag(daten.get("id"))
            if dok is None:
                return {"ok": False, "fehler": "Unbekannte Dokument-Kennung."}
            text = mehrzeilig(daten.get("text"), 1000)
            if not text:
                return {"ok": False, "fehler": "Bitte eine Frage oder einen Auftrag eingeben."}
            wann, zeitpunkt, fehler = logik.auftrag_faellig(daten.get("wann"), daten.get("stunden"), jetzt,
                                                           AUFTRAG_UHRZEITEN)
            if fehler:
                return {"ok": False, "fehler": fehler}
            auftrag: dict[str, Any] = {
                "id": logik.neue_id("q"), "text": text, "wann": wann, "faellig": _iso(zeitpunkt) if zeitpunkt else "",
                "status": "faellig" if wann in ("sofort", "lauf") else "geplant", "erstellt": _iso(jetzt),
                "starts": 0, "versuche": 0,
            }
            liste = dok.setdefault("auftraege", [])
            liste.append(auftrag)
            del liste[:-MAX_AUFTRAEGE_JE_DOKUMENT]
            self._speichern(dok)
            if wann == "sofort":
                self._sofort_planen()
            return {"ok": True, "auftrag": auftrag["id"], "hinweis": self._auftrag_hinweis(auftrag)}
        a, dok = self._auftrag_finden(daten.get("auftrag"))
        if a is None or dok is None:
            return {"ok": False, "fehler": "Unbekannte Rückfrage."}
        if aktion == "abbrechen":
            if a.get("status") == "beantwortet":
                return {"ok": False, "fehler": "Die Rückfrage ist schon beantwortet."}
            a.update(status="abgebrochen", beendet=_iso(jetzt))
            if a.get("lesen"):
                self.lesen.freigeben(a["id"])
        elif aktion == "entfernen":
            dok["auftraege"] = [x for x in dok.get("auftraege") or [] if x is not a]
            if dok.get("frage") and not dok["auftraege"]:
                self.daten["fragen"].pop(dok["id"], None)
        elif aktion == "gelesen":
            a["gelesen"] = _iso(jetzt)
        elif aktion == "uebernehmen":
            vorschlaege = a.get("vorschlaege") or []
            try:
                nr = int(daten.get("vorschlag"))
            except (TypeError, ValueError):
                nr = -1
            if not 0 <= nr < len(vorschlaege):
                return {"ok": False, "fehler": "Unbekannter Vorschlag."}
            v = vorschlaege[nr]
            ergebnis = self.aufgabe_aendern({"id": dok["id"], "aufgabe": v["aufgabe"], "status": v["status"],
                                             "notiz": v.get("notiz") or ""})
            if not ergebnis.get("ok"):
                return ergebnis
            v["uebernommen"] = _iso(jetzt)
            a["gelesen"] = a.get("gelesen") or _iso(jetzt)
            if not dok.get("frage") and logik.zahlungs_aufgabe(v.get("aufgabe_text")):
                self._abgleich_planen()
        else:
            return {"ok": False, "fehler": f"Unbekannte Aktion „{aktion}“."}
        self._speichern(dok)
        return {"ok": True}

    def frage_werte(self, daten: dict[str, Any]) -> tuple[dict[str, Any], str]:
        """Eintrag einer anderen peBs-Karte prüfen: herkunft, schluessel, titel, kontext, pfad → (Werte, Fehler)."""
        herkunft = txt(daten.get("herkunft"), 60)
        schluessel = txt(daten.get("schluessel") or daten.get("key"), 40).lower()
        titel = txt(daten.get("titel"), 160)
        kontext = mehrzeilig(daten.get("kontext"), MAX_KONTEXT)
        pfad = str(daten.get("pfad") or "").strip()
        if not herkunft or not re.fullmatch(r"[a-z0-9:_-]{2,40}", schluessel):
            return {}, "Herkunft und Schlüssel des Eintrags fehlen."
        if not titel and not kontext:
            return {}, "Zum Eintrag fehlt der Text."
        if len(pfad) > 300 or not re.fullmatch(r"/[^\\\s<>\"'`]*", pfad):
            pfad = ""
        # ab 1.68.0: Eintrag, den Claude abhaken darf (z. B. ein offener Hinweis) – sonst None
        # ab 1.97.0: Reiter der Karte, an dem gefragt wurde (Baustein „Weitergeben“, pebsReiter der Karte) – für die orange
        # Zahl am Reiter dort
        return {"herkunft": herkunft, "schluessel": schluessel, "titel": titel, "kontext": kontext, "pfad": pfad,
                "erledigen": logik.erledigen_sauber(daten.get("erledigen")),
                "reiter": logik.reiter_sauber(daten.get("reiter"))}, ""

    def frage_holen(self, werte: dict[str, Any]) -> dict[str, Any]:
        """Eintrag (herkunft + schluessel) holen oder anlegen und auf den aktuellen Stand bringen."""
        jetzt = dt_util.now()
        f = next((x for x in self.daten["fragen"].values()
                  if x.get("herkunft") == werte["herkunft"] and x.get("schluessel") == werte["schluessel"]), None)
        if f is None:
            f = {"id": logik.neue_id("f"), "frage": True, "herkunft": werte["herkunft"],
                 "schluessel": werte["schluessel"], "erstellt": _iso(jetzt), "auftraege": []}
            self.daten["fragen"][f["id"]] = f
        # der Eintrag kann sich inzwischen geändert haben: immer den aktuellen Stand nehmen – auch, ob Claude ihn noch
        # abhaken darf (ein schon erledigter Hinweis kommt ohne „erledigen“)
        f.update(titel=werte["titel"] or f.get("titel") or werte["herkunft"], kontext=werte["kontext"],
                 pfad=werte["pfad"] or f.get("pfad") or "", geaendert=_iso(jetzt), erledigen=werte.get("erledigen"))
        if werte.get("reiter"):
            f["reiter"] = werte["reiter"]
        return f

    @staticmethod
    def auftrag_neu(text: str, wann: str, zeitpunkt: datetime | None) -> dict[str, Any]:
        """Neue Rückfrage (fällig sofort bzw. mit dem nächsten Lauf, sonst geplant)."""
        return {
            "id": logik.neue_id("q"), "text": text, "wann": wann, "faellig": _iso(zeitpunkt) if zeitpunkt else "",
            "status": "faellig" if wann in ("sofort", "lauf") else "geplant", "erstellt": _iso(dt_util.now()),
            "starts": 0, "versuche": 0,
        }

    def _frage(self, daten: dict[str, Any]) -> dict[str, Any]:
        """Andere peBs-Karte (Knopf „Claude fragen“): Frage an Claude zu einem Eintrag – etwa einer Buchung oder
        einem Hinweis. Je Eintrag (herkunft + schluessel) eine Frage; weitere Fragen dazu kommen als Rückfragen
        hinzu. Claude bekommt den Text des Eintrags (kontext) wie den Text eines Dokuments und antwortet über
        dieselbe Aufgabe (offene_auftraege → auftrag_speichern)."""
        werte, fehler = self.frage_werte(daten)
        if fehler:
            return {"ok": False, "fehler": fehler}
        text = mehrzeilig(daten.get("text"), 1000)
        if not text:
            return {"ok": False, "fehler": "Bitte eine Frage oder einen Auftrag eingeben."}
        jetzt = dt_util.now()
        wann, zeitpunkt, fehler = logik.auftrag_faellig(daten.get("wann"), daten.get("stunden"), jetzt,
                                                       AUFTRAG_UHRZEITEN)
        if fehler:
            return {"ok": False, "fehler": fehler}
        f = self.frage_holen(werte)
        auftrag = self.auftrag_neu(text, wann, zeitpunkt)
        # ab 1.68.0: „Antworten“ unter einer Antwort von Claude – worauf er antwortet (Kennung einer Rückfrage hier)
        auf = txt(daten.get("antwort_auf"), 40)
        if auf and any(x.get("id") == auf for x in f["auftraege"]):
            auftrag["antwort_auf"] = auf
        # ab 1.76.0: Antwort gleich an die fragende Integration geben (z. B. peBs Medikamente: nur mit PZN angelegt)
        if an := logik.antwort_an_sauber(daten.get("antwort_an")):
            auftrag["antwort_an"] = an
        f["auftraege"].append(auftrag)
        del f["auftraege"][:-MAX_AUFTRAEGE_JE_DOKUMENT]
        self._fragen_kuerzen()
        self._speichern()
        if wann == "sofort":
            self._sofort_planen()
        return {"ok": True, "frage": f["id"], "auftrag": auftrag["id"],
                "hinweis": self._auftrag_hinweis(auftrag, "hier unter dem Eintrag und im peBs Assistent")}

    def _fragen_kuerzen(self) -> None:
        """Höchstens MAX_FRAGEN Einträge: zuerst fallen die ältesten ohne offene Rückfrage weg."""
        zu_viel = len(self.daten["fragen"]) - MAX_FRAGEN
        if zu_viel <= 0:
            return
        offen = ("geplant", "faellig", "laeuft")
        kandidaten = [f for f in self._fragen() if not any(a.get("status") in offen for a in f.get("auftraege") or [])]
        for f in kandidaten[:zu_viel]:
            self.daten["fragen"].pop(f["id"], None)

    def fragen_fuer(self, herkunft: str = "") -> dict[str, Any]:
        """Fragen aus anderen peBs-Karten mit Antworten – für die Karte, aus der gefragt wurde (Websocket)."""
        liste = [self._frage_anzeige(f) for f in self._fragen() if not herkunft or f.get("herkunft") == herkunft]
        return {"fragen": liste, "sofort": self.start.aktiv, "naechster_lauf": self.naechster_lauf_iso()}

    @staticmethod
    def _frage_anzeige(f: dict[str, Any]) -> dict[str, Any]:
        # „Werte lesen“ (ab 1.48.0): ohne Werte und Antwort – die bleiben bei der Integration, die lesen lässt
        return {k: f.get(k) for k in ("id", "herkunft", "schluessel", "titel", "pfad", "erstellt", "geaendert")} | {
            "auftraege": [{k: v for k, v in a.items() if k not in ("werte", "unsicher", "antwort", "lesen")}
                          | {"lesen": True} if a.get("lesen") else a for a in f.get("auftraege") or []]}

    def _frage_kontext(self, f: dict[str, Any]) -> dict[str, Any]:
        """Wie ein Dokument für die Claude-Aufgabe: text ist der Eintrag aus der anderen Karte."""
        return {
            "id": f["id"], "datei": "", "hochgeladen": f.get("erstellt"), "titel": f.get("titel") or "",
            "art": f"Frage aus {f.get('herkunft')}", "herkunft": f.get("herkunft") or "", "absender": "",
            "datum": str(f.get("erstellt") or "")[:10], "fuer": "", "zusammenfassung": "", "handlung": {},
            "eckdaten": [], "aufgaben": [], "paperless_id": None, "text": f.get("kontext") or "",
            "text_gekuerzt": False,
            # ab 1.68.0: Claude darf den Eintrag abhaken (Feld erledigt, Regeln in erledigt_anleitung)
            **({"erledigen": {"was": e.get("was") or f.get("titel") or ""}} if (e := f.get("erledigen")) else {}),
        }

    def _auftrag_kontext(self, dok: dict[str, Any]) -> dict[str, Any]:
        """Was die Claude-Aufgabe zum Dokument einer Rückfrage wissen muss (ohne Text)."""
        aus = dok.get("auswertung") or {}
        return {
            "id": dok["id"], "datei": dok.get("name"), "hochgeladen": dok.get("hochgeladen"),
            "titel": aus.get("titel") or dok.get("titel_eingabe") or dok.get("name"),
            "art": aus.get("art") or "", "absender": aus.get("absender") or "", "datum": aus.get("datum") or "",
            "fuer": aus.get("fuer") or "", "zusammenfassung": aus.get("zusammenfassung") or "",
            "handlung": aus.get("handlung") or {}, "eckdaten": aus.get("eckdaten") or [],
            "vergleich": aus.get("vergleich") or [],
            "steuer": self._steuer_eintrag(dok, dt_util.now().date()),  # ab 1.66.0 (None: nicht geprüft)
            "aufgaben": [{"id": x["id"], "text": x["text"], "bis": x.get("bis"), "stufe": x.get("stufe"),
                          "status": logik.aufgabe_status(x), "notiz": x.get("notiz") or ""}
                         for x in dok.get("aufgaben") or [] if not x.get("geloescht")],
            "paperless_id": dok.get("paperless_id"),
            # Stand des automatischen Zahlungsabgleichs (z. B. „Bezahlt am 22.10.2026 · 46,00 €“)
            "zahlung": (logik.rechnung_status(dok, logik.rechnung_aus_dokument(dok), dt_util.now().date(),
                                              str(self.daten.get("abgleich", {}).get("bis") or ""),
                                              self._kontoauszuege_ab()) or {}).get("text", ""),
        }

    async def _offene_auftraege(self, daten: dict[str, Any]) -> dict[str, Any]:
        """Für die Claude-Aufgabe: fällige Rückfragen mit ihrem Dokument (Auswertung, Aufgaben, Text). Die
        abgeholten gelten als „in Arbeit“; ohne Antwort sind sie nach einer Stunde wieder fällig. Mit „termine“ (ab
        1.60.0) stattdessen nur Termine aus den freigegebenen Google-Kalendern suchen – holt keine Rückfragen ab."""
        if isinstance(daten.get("termine"), dict):
            return await self.termine.suchen(daten["termine"])
        try:
            maximal = max(1, min(5, int(daten.get("max") or MAX_JE_ABRUF)))
        except (TypeError, ValueError):
            maximal = MAX_JE_ABRUF
        jetzt = dt_util.now()
        faellig = sorted(((a, d) for a, d in self._auftraege() if self._auftrag_ist_faellig(a, jetzt)),
                         key=lambda x: str(x[0].get("faellig") or x[0].get("erstellt") or ""))
        antwort: dict[str, Any] = {
            "heute": jetzt.date().isoformat(), "jetzt": _iso(jetzt), "wochentag": WOCHENTAGE[jetzt.weekday()],
            "anzahl_offen": len(faellig), "haushalt": self._haushalt(), "auftraege": [], "fehler": [],
        }
        if faellig:
            antwort["vergleich_anleitung"] = logik.VERGLEICH_ANLEITUNG
            # ab 1.70.0: Alter je Person und „hat_sich_erledigt“ für Aufgaben, die laut Antwort nicht nötig sind
            antwort["personen"] = self._personen()
            antwort["aufgaben_anleitung"] = logik.AUFGABEN_ANLEITUNG
            # ab 1.66.0: Steuerliste – Fragen dazu beantworten, steuer eines Dokuments auf Wunsch ändern
            antwort["steuer_anleitung"] = SL.STEUER_ANLEITUNG
            antwort["steuer_uebersicht"] = SL.uebersicht(self.steuer_jahre())
            if wissen := self.lernen.fuer_claude():
                antwort["frueher_geantwortet"] = wissen
            if kalender := self.termine.fuer_claude():  # ab 1.60.0: Termine prüfen und auf Wunsch verschieben
                antwort.update(termine_anleitung=TL.TERMINE_ANLEITUNG, termine_kalender=kalender)
        if not faellig:
            return antwort
        pl = self._paperless()
        if pl is None:
            antwort["fehler"].append("Paperless-ngx ist in Home Assistant nicht eingerichtet.")
        else:
            namen: dict[str, list[str]] = {}
            for art in ("correspondents", "document_types", "tags"):
                try:
                    namen[art] = sorted(await self._namen(art, pl), key=str.lower)
                except QuellenFehler as err:
                    antwort["fehler"].append(f"Paperless-Namen ({art}): {err}")
                    namen[art] = []
            antwort["paperless"] = {"korrespondenten": namen["correspondents"],
                                    "dokumenttypen": namen["document_types"], "tags": namen["tags"]}
        geliefert = 0
        for a, dok in faellig:
            if geliefert >= maximal:
                break
            kontext = self._frage_kontext(dok) if dok.get("frage") else self._auftrag_kontext(dok)
            if a.get("paperless"):  # Aufräum-Auftrag aus peBs Paperless-Ordnung (ab 1.39.0)
                if pl is None:
                    continue
                try:
                    pk = await self.aufraeumen.kontext(a, pl)
                except QuellenFehler as err:
                    antwort["fehler"].append(f"{a['id']}: {err}")
                    continue
                if pk is None:  # inzwischen erledigt – Claude muss nichts mehr tun
                    a.update(status="beantwortet", beantwortet=_iso(jetzt), gelesen=None, fehler="",
                             antwort="Schon erledigt – bei diesen Dokumenten ist inzwischen alles eingetragen.")
                    antwort["anzahl_offen"] = max(0, antwort["anzahl_offen"] - 1)
                    continue
                kontext["paperless_auftrag"] = pk
            if a.get("lesen"):  # Werte aus Seitenbildern lesen (ab 1.48.0)
                if pl is None:
                    continue
                try:
                    wl = await self.lesen.kontext(a, pl)
                except QuellenFehler as err:
                    antwort["fehler"].append(f"{a['id']}: {err}")
                    continue
                if wl is None:  # die Plätze für Seitenbilder sind belegt – kommt mit dem nächsten Abruf
                    antwort["hinweis"] = "Weitere Rückfragen warten auf freie Plätze für Seitenbilder: erst die " \
                                         "abgeholten beantworten, dann erneut holen."
                    continue
                kontext["werte_lesen"] = wl
            geliefert += 1
            if dok.get("mail"):  # Rückfrage zu einer Mail: Text aus der Liste, Absender und Betreff dazu
                text, gekuerzt = logik.text_kuerzen(maskieren(await self.mail.text(dok["id"])), TEXT_KOPF, TEXT_ENDE)
                kontext.update(art=f"E-Mail{': ' + kontext['art'] if kontext.get('art') else ''}",
                               titel=kontext.get("titel") or dok.get("betreff") or "",
                               absender=kontext.get("absender") or dok.get("von_name") or dok.get("von") or "",
                               datum=kontext.get("datum") or str(dok.get("datum") or "")[:10],
                               betreff=dok.get("betreff") or "", von=dok.get("von") or "",
                               anhaenge=[x["name"] for x in dok.get("anhaenge") or []], text=text,
                               text_gekuerzt=gekuerzt)
            elif pl is not None and dok.get("paperless_id") and not dok.get("frage"):
                try:
                    inhalt = str((await pl.dokument(dok["paperless_id"])).get("content") or "")
                    text, gekuerzt = logik.text_kuerzen(inhalt, TEXT_KOPF, TEXT_ENDE)
                    kontext.update(text=text, text_gekuerzt=gekuerzt)
                except QuellenFehler as err:
                    antwort["fehler"].append(f"{dok['id']}: {err}")
            frueher = [{"frage": x.get("text"), "antwort": x.get("antwort"), "beantwortet": x.get("beantwortet")}
                       for x in dok.get("auftraege") or [] if x is not a and x.get("status") == "beantwortet"][-3:]
            eintrag = {"auftrag": a["id"], "frage": a["text"], "erstellt": a.get("erstellt"), "dokument": kontext,
                       "frueher": frueher}
            # ab 1.68.0: Antwort auf eine frühere Antwort von Claude („Antworten“ in der Karte)
            vorher = next((x for x in dok.get("auftraege") or [] if a.get("antwort_auf") and
                           x.get("id") == a["antwort_auf"]), None)
            if vorher is not None:
                eintrag["antwort_auf"] = {"frage": vorher.get("text"), "antwort": vorher.get("antwort") or "",
                                          "beantwortet": vorher.get("beantwortet")}
            antwort["auftraege"].append(eintrag)
            a.update(status="laeuft", gestartet=_iso(jetzt), versuche=int(a.get("versuche") or 0) + 1)
            if dok.get("mail"):
                self.mail.speichern()
        if any(x["dokument"].get("erledigen") for x in antwort["auftraege"]):
            antwort["erledigt_anleitung"] = logik.ERLEDIGT_ANLEITUNG  # ab 1.68.0
        self._speichern()
        return antwort

    async def _auftrag_speichern_pruefen(self, daten: dict[str, Any]) -> dict[str, Any]:
        """auftrag_speichern: Bei Aufräum-Aufträgen (ab 1.39.0) erst die Entscheidung im Feld „paperless“ prüfen –
        Fehler gehen an Claude zurück (beim zweiten Versuch wird übernommen, was passt) –, dann speichern und im
        Hintergrund in Paperless eintragen."""
        a, dok = self._auftrag_finden(daten.get("auftrag") or daten.get("id"))
        plan: dict[str, Any] | None = None
        hinweise: list[str] = []
        if a is not None and a.get("paperless") and a.get("status") != "abgebrochen" and \
                daten.get("paperless") not in (None, "", {}, []):
            plan, fehler = await self.aufraeumen.plan_pruefen(a, daten.get("paperless"))
            if fehler:
                a["plan_fehler"] = int(a.get("plan_fehler") or 0) + 1
                if plan is None or a["plan_fehler"] < 2:
                    self._speichern()
                    return {"ok": False, "fehler": "paperless: " + " ".join(fehler) + " – korrigieren und einmal neu "
                                                   "senden (beim zweiten Mal wird übernommen, was passt)."}
                hinweise = fehler
        if a is not None and dok is not None and a.get("lesen") and a.get("status") != "abgebrochen":
            return self._werte_speichern(a, dok, daten)
        termine: list[dict[str, Any]] | None = None
        termin_hinweise: list[str] = []
        if a is not None and dok is not None and a.get("status") != "abgebrochen" and \
                daten.get("termine") not in (None, "", [], {}):
            # ab 1.60.0: Termine im Kalender – erst die Antwort prüfen (nichts eintragen, was ohnehin abgelehnt würde) …
            aufgaben = {x["id"]: x["text"] for x in dok.get("aufgaben") or [] if not x.get("geloescht")}
            _sauber, fehler = logik.auftrag_antwort_pruefen(daten, aufgaben)
            if fehler:
                return {"ok": False, "fehler": " ".join(fehler)}
            # … dann eintragen; Fehler einmal zurück an Claude, beim zweiten Mal wird gespeichert, was geklappt hat
            termine, termin_fehler = await self.termine.aendern(a, dok, daten["termine"])
            if termin_fehler:
                a["termine_fehler"] = int(a.get("termine_fehler") or 0) + 1
                if a["termine_fehler"] < 2:
                    if termine:  # schon Verschobenes merken (Grundlage für „Rückgängig“)
                        a["termine"] = TL.ergebnisse_merken(a.get("termine") or [], termine)
                    self._speichern(dok)
                    return {"ok": False, "fehler": " ".join(termin_fehler) + " Korrigieren und einmal neu senden (beim "
                                                   "zweiten Mal wird mit dem gespeichert, was geklappt hat).",
                            **({"termine": [{x: e[x] for x in ("titel", "status", "vorher_text", "nachher_text")}
                                            for e in termine]} if termine else {})}
                termin_hinweise = termin_fehler
        # ab 1.68.0: „erledigt“ – den Eintrag der anderen peBs-Karte abhaken lassen. Erst die Antwort prüfen (nichts
        # abhaken für eine Antwort, die abgelehnt würde), dann abhaken, dann speichern – so steht das Ergebnis gleich
        # unter der Antwort.
        erledigt: dict[str, Any] | None = None
        erledigt_hinweis = ""
        if a is not None and dok is not None and wahr(daten.get("erledigt")) and a.get("status") != "abgebrochen":
            if dok.get("frage") and dok.get("erledigen"):
                aufgaben = {x["id"]: x["text"] for x in dok.get("aufgaben") or [] if not x.get("geloescht")}
                _sauber, fehler = logik.auftrag_antwort_pruefen(daten, aufgaben)
                if fehler:
                    return {"ok": False, "fehler": " ".join(fehler)}
                erledigt = await self._eintrag_erledigen(dok, a, antwort=str(daten.get("antwort") or ""))
            else:
                erledigt_hinweis = ("erledigt: geht nur bei Rückfragen mit dokument.erledigen – nicht übernommen; in "
                                    "der antwort sagen, wo er selbst abhaken kann.")
        erg = self._auftrag_speichern(daten)
        if erg.get("ok") and termine is not None and a is not None and dok is not None:
            erg["termine"] = self.termine.nach_antwort(a, dok, termine)
            if termin_hinweise:
                erg["termine"]["nicht_eingetragen"] = termin_hinweise
            self._speichern(dok)
        if erg.get("ok") and erledigt is not None and a is not None:
            a["erledigt"] = erledigt
            if erledigt["ok"]:  # die Sache ist erledigt – unter „Zu tun“ gibt es dazu nichts mehr zu lesen
                a["gelesen"] = a.get("gelesen") or _iso()
            self._speichern()
            erg["erledigt"] = {"ok": erledigt["ok"], "text": erledigt["text"]}
        elif erg.get("ok") and erledigt_hinweis:
            erg["hinweise"] = [*(erg.get("hinweise") or []), erledigt_hinweis]
        if erg.get("ok") and a is not None and a.get("antwort_an") and a.get("status") == "beantwortet":
            erg["uebergeben"] = await self._antwort_geben(a, str(daten.get("antwort") or ""))
        if erg.get("ok") and a is not None and a.get("paperless") and plan is None:
            self.ordnung.bald()  # nichts einzutragen – gleich neu prüfen, ob eine Frage bleibt
        if not erg.get("ok") or a is None or dok is None or plan is None:
            return erg
        a.update(paperless_plan=plan, paperless_hinweise=hinweise, paperless_stand="laeuft")
        self._speichern()
        self.entry.async_create_background_task(self.hass, self.aufraeumen.ausfuehren(a["id"]),
                                                f"{DOMAIN}_paperless_auftrag")
        return {**erg, "paperless": {"eintragen": len(plan["dokumente"]), "vorschlaege": len(plan["vorschlaege"]),
                                     "so_lassen": len(plan["so_lassen"]), "nicht_uebernommen": hinweise,
                                     "hinweis": "Die Integration trägt die Entscheidungen jetzt in Paperless ein."}}

    async def _antwort_geben(self, a: dict[str, Any], antwort: str) -> dict[str, Any]:
        """Ab 1.76.0: Claudes Antwort an die Integration geben, die gefragt hat (<domain>.claude_antwort mit ziel,
        auftrag, antwort). Hat sie sie übernommen, ist die Antwort gelesen – unter „Zu tun“ steht dann nichts."""
        an = logik.antwort_an_sauber(a.get("antwort_an"))
        if an is None or not self.hass.services.has_service(an["domain"], ANTWORT_DIENST):
            return {"ok": False, "text": "Die Integration nimmt keine Antworten an."}
        try:
            async with asyncio.timeout(ERLEDIGEN_TIMEOUT_S):
                r = await self.hass.services.async_call(an["domain"], ANTWORT_DIENST, {
                    "ziel": an["ziel"], "auftrag": a["id"], "antwort": mehrzeilig(antwort, 4000)}, blocking=True,
                    return_response=True)
        except Exception as err:  # noqa: BLE001 – die Antwort ist gespeichert und bleibt im Assistenten lesbar
            _LOGGER.warning("peBs Assistent: %s hat die Antwort nicht übernommen: %s", an["domain"], err)
            r = {"ok": False, "fehler": str(err)}
        r = r if isinstance(r, dict) else {}
        if r.get("ok"):
            a["gelesen"] = a.get("gelesen") or _iso()
        self._speichern()
        return {"ok": bool(r.get("ok")), "text": txt(r.get("text") or r.get("fehler"), 200)}

    async def _eintrag_erledigen(self, f: dict[str, Any], a: dict[str, Any], antwort: str = "",
                                 rueckgaengig: bool = False) -> dict[str, Any]:
        """Ab 1.68.0: den Eintrag einer anderen peBs-Karte abhaken lassen – bzw. das Abhaken zurücknehmen – über den
        festen Dienst <domain>.eintrag_erledigt dieser Integration (ziel, auftrag, grund = die Frage, antwort; zum
        Zurücknehmen rueckgaengig und ziele = was damals abgehakt wurde). Gibt {ok, text, ziele, zeit, von} zurück;
        ein Fehler dort hält die Antwort nicht auf."""
        e = logik.erledigen_sauber(f.get("erledigen"))
        name = f.get("herkunft") or "Die Karte"
        jetzt = _iso()
        if e is None:
            return {"ok": False, "text": "Diesen Eintrag kann Claude nicht abhaken.", "ziele": [], "zeit": jetzt,
                    "von": "claude"}
        if not self.hass.services.has_service(e["domain"], ERLEDIGEN_DIENST):
            return {"ok": False, "ziele": [], "zeit": jetzt, "von": "claude",
                    "text": f"{name} kann Einträge noch nicht von Claude abhaken lassen – bitte dort selbst abhaken."}
        if rueckgaengig:
            daten: dict[str, Any] = {"ziel": e["ziel"], "auftrag": a["id"], "rueckgaengig": True,
                                     "ziele": [str(z) for z in (a.get("erledigt") or {}).get("ziele") or []][:20]}
        else:
            daten = {"ziel": e["ziel"], "auftrag": a["id"], "grund": mehrzeilig(a.get("text"), 500),
                     "antwort": mehrzeilig(antwort, 1000)}
        try:
            async with asyncio.timeout(ERLEDIGEN_TIMEOUT_S):
                r = await self.hass.services.async_call(e["domain"], ERLEDIGEN_DIENST, daten, blocking=True,
                                                        return_response=True)
        except Exception as err:  # noqa: BLE001 – ein Fehler dort darf die Antwort nicht aufhalten
            _LOGGER.warning("peBs Assistent: %s hat den Eintrag nicht %s: %s", name,
                            "zurückgenommen" if rueckgaengig else "abgehakt", err)
            r = {"ok": False, "fehler": str(err) or "keine Antwort"}
        r = r if isinstance(r, dict) else {}
        ok = bool(r.get("ok"))
        text = txt(r.get("text"), 300) or ("" if ok else f"{name}: {txt(r.get('fehler'), 200) or 'keine Antwort'}")
        return {"ok": ok, "text": text, "zeit": jetzt, "von": "claude",
                "ziele": [txt(z, 160) for z in r.get("ziele") or [] if isinstance(z, str) and z.strip()][:20]}

    async def _erledigt_zurueck(self, daten: dict[str, Any]) -> dict[str, Any]:
        """Karte: Abhaken durch Claude zurücknehmen (ab 1.68.0) – der Eintrag steht danach wieder offen."""
        a, f = self._auftrag_finden(daten.get("auftrag"))
        if a is None or f is None:
            return {"ok": False, "fehler": "Unbekannte Rückfrage."}
        e = a.get("erledigt") or {}
        if not e.get("ok") or e.get("zurueck"):
            return {"ok": False, "fehler": "Hier ist nichts abgehakt, was sich zurücknehmen ließe."}
        r = await self._eintrag_erledigen(f, a, rueckgaengig=True)
        if not r["ok"]:
            return {"ok": False, "fehler": r["text"] or "Zurücknehmen ging nicht."}
        e.update(zurueck=r["zeit"], zurueck_text=r["text"])
        self._speichern()
        return {"ok": True, "text": r["text"] or "Zurückgenommen – der Eintrag steht wieder offen."}

    @callback
    def _werte_speichern(self, a: dict[str, Any], f: dict[str, Any], daten: dict[str, Any]) -> dict[str, Any]:
        """auftrag_speichern bei „Werte lesen“ (ab 1.48.0): Werte prüfen – Fehler gehen einmal an Claude zurück, beim
        zweiten Versuch wird übernommen, was passt –, dann wie jede Antwort speichern und die Integration
        benachrichtigen."""
        if a["lesen"].get("art") == "einkauf":
            return self._einkauf_lesen_speichern(a, f, daten)
        if a["lesen"].get("art") == "labor":
            return self._labor_lesen_speichern(a, f, daten)
        werte, unsicher, fehler = self.lesen.pruefen(a, daten)
        if fehler:
            a["werte_fehler"] = int(a.get("werte_fehler") or 0) + 1
            if a["werte_fehler"] < 2:
                self._speichern()
                return {"ok": False, "fehler": "werte: " + " ".join(fehler) + " Korrigieren und einmal neu senden "
                                               "(beim zweiten Mal wird übernommen, was passt)."}
        erg = self._auftrag_speichern(daten)
        if not erg.get("ok"):
            return erg
        # schon „gelesen“: die Antwort ist für die Integration, nicht für die Liste „Zu tun“
        a.update(werte=werte, unsicher=unsicher, gelesen=a.get("beantwortet"))
        self._speichern()
        self.lesen.beantwortet(a, f)
        return {**erg, "werte": len(werte), **({"nicht_uebernommen": fehler} if fehler else {})}

    @callback
    def _einkauf_lesen_speichern(self, a: dict[str, Any], f: dict[str, Any], daten: dict[str, Any]) -> dict[str, Any]:
        """auftrag_speichern bei „Kassenzettel lesen“ (ab 1.51.0): Feld einkauf prüfen – stimmt die Summe nicht, einmal
        zurück an Claude –, dann speichern und peBs Einkäufe benachrichtigen. Steht der Bon versehentlich unter werte,
        wird er auch genommen."""
        roh = daten.get("einkauf") if isinstance(daten.get("einkauf"), dict) else None
        if roh is None and isinstance(daten.get("werte"), dict) and daten["werte"].get("positionen"):
            roh = daten["werte"]
        einkauf, hinweise, pruefung = logik.einkauf_pruefen(roh, dt_util.now().date())
        if einkauf is not None and not pruefung.get("stimmt"):
            a["werte_fehler"] = int(a.get("werte_fehler") or 0) + 1
            if a["werte_fehler"] < 2:
                self._speichern()
                return {"ok": False, "fehler": (
                    f"einkauf: Die Positionen ergeben {pruefung['positionen']:.2f}, der Bon {pruefung['summe']:.2f}. "
                    "Sieh dir die Bilder an, prüfe fehlende Zeilen, Mengen, Rabatte und Pfand und sende einmal neu "
                    "(beim zweiten Mal wird übernommen, was da ist).")}
        erg = self._auftrag_speichern(daten)
        if not erg.get("ok"):
            return erg
        a.update(einkauf=einkauf, einkauf_pruefung=pruefung, gelesen=a.get("beantwortet"))
        self._speichern()
        self.lesen.beantwortet(a, f)
        return {**erg, "positionen": len((einkauf or {}).get("positionen") or []),
                **({"hinweise": hinweise} if hinweise else {})}

    @callback
    def _labor_lesen_speichern(self, a: dict[str, Any], f: dict[str, Any], daten: dict[str, Any]) -> dict[str, Any]:
        """auftrag_speichern bei „Laborbefund lesen“ (ab 1.74.0): Feld labor prüfen, speichern, peBs Laborwerte
        benachrichtigen. Steht der Befund versehentlich unter werte, wird er auch genommen. Ohne labor (kein
        Laborbefund) zählt nur die Antwort."""
        roh = daten.get("labor") if isinstance(daten.get("labor"), dict) else None
        if roh is None and isinstance(daten.get("werte"), dict) and isinstance(daten["werte"].get("werte"), list):
            roh = daten["werte"]
        labor, hinweise = logik.labor_pruefen(roh, dt_util.now().date())
        erg = self._auftrag_speichern(daten)
        if not erg.get("ok"):
            return erg
        a.update(labor=labor, gelesen=a.get("beantwortet"))
        # Liegt der Befund als Dokument hier (Schlüssel = seine Kennung, dasselbe Paperless-Dokument), stehen die Werte
        # ab 1.74.1 auch in seiner Auswertung: Chip „N Laborwerte“ am Dokument, labor_belege liefert ihn – und wird
        # das Dokument gelöscht, verschwinden seine Werte in peBs Laborwerte mit. „fuer“ bleibt im Feld labor (die
        # Person des Dokuments ändert sich dadurch nicht – sie zählt auch in peBs Kostenaufstellung).
        dok = self.daten["dokumente"].get(str(f.get("schluessel") or ""))
        if labor is not None and dok is not None and isinstance(dok.get("auswertung"), dict) and dok["auswertung"] \
                and str(dok.get("paperless_id")) == str(a["lesen"].get("paperless_id")):
            dok["auswertung"]["labor"] = labor
        self._speichern()
        self.lesen.beantwortet(a, f)
        return {**erg, "laborwerte": len((labor or {}).get("werte") or []),
                **({"hinweise": hinweise} if hinweise else {})}

    @callback
    def _auftrag_speichern(self, daten: dict[str, Any]) -> dict[str, Any]:
        """Antwort der Claude-Aufgabe auf eine Rückfrage speichern (mit Vorschlägen und Quellen)."""
        a, dok = self._auftrag_finden(daten.get("auftrag") or daten.get("id"))
        if a is None or dok is None:
            return {"ok": False, "fehler": "Unbekannte Rückfrage – die Kennung q… aus offene_auftraege nehmen."}
        if a.get("status") == "abgebrochen":
            return {"ok": False, "fehler": "Die Rückfrage wurde inzwischen abgebrochen."}
        aufgaben = {x["id"]: x["text"] for x in dok.get("aufgaben") or [] if not x.get("geloescht")}
        sauber, fehler = logik.auftrag_antwort_pruefen(daten, aufgaben)
        if fehler:
            return {"ok": False, "fehler": " ".join(fehler)}
        # Klärt die Antwort alten oder neuen Betrag, ersetzt ihr Vergleich den bisherigen (nur bei Dokumenten)
        vergleich, hinweise = [], []
        if daten.get("vergleich") and dok.get("auswertung") and not dok.get("frage"):
            vergleich, hinweise = logik.vergleich_pruefen(daten["vergleich"], dt_util.now().date())
        # ab 1.66.0: klärt die Antwort, ob und wie das Dokument steuerlich zählt, ersetzt steuer den Eintrag
        steuer = None
        if daten.get("steuer") not in (None, "", {}) and dok.get("auswertung") and not dok.get("frage"):
            steuer, s_hinweise = SL.steuer_pruefen(daten["steuer"], dt_util.now().date())
            hinweise = [*hinweise, *s_hinweise]
        a.update(sauber, status="beantwortet", beantwortet=_iso(), gelesen=None, fehler="", vergleich=len(vergleich))
        if vergleich:
            dok["auswertung"].update(vergleich=vergleich, vergleich_von="rueckfrage")
        if steuer is not None:
            dok["auswertung"].update(steuer=steuer, steuer_von="rueckfrage")
            a["steuer"] = True
            self._steuer_aufgaben_schliessen(dok)
            if not dok.get("mail"):
                self._steuer_planen([dok["id"]])
        self._speichern(dok)
        if not dok.get("frage") and not dok.get("mail") and not self._vollstaendig(dok) and \
                logik.rechnung_aus_dokument(dok) is not None:
            self._abgleich_planen()
        return {"ok": True, **({"hinweise": hinweise} if hinweise else {})}

    @callback
    def _ablesen(self, daten: dict[str, Any]) -> dict[str, Any]:
        """„Was steht drauf?“ (ab 1.103.0): eigene Angaben zu einem nicht lesbaren Dokument. Hakt die Aufgabe zum Ansehen
        ab, trägt einen Zählerstand in peBs Strom & Wasser ein und lässt Claude mit den Angaben neu auswerten."""
        dok = self._dok(daten.get("id"))
        if dok is None:
            return {"ok": False, "fehler": "Unbekannte Dokument-Kennung."}
        alt = dok.get("abgelesen") or {}
        if wahr(daten.get("zurueck")):
            if not alt:
                return {"ok": False, "fehler": "Zu diesem Dokument ist nichts eingetragen."}
            for a in dok.get("aufgaben") or []:
                if a.get("id") in (alt.get("aufgaben") or []) and a.get("erledigt"):
                    a.update(erledigt=None, status="offen")
            dok.pop("abgelesen")
            if alt.get("zaehler"):
                self._zaehler_planen(dok, None)
            text = "Zurückgenommen – die Angaben sind entfernt."
        else:
            neu, fehler = logik.ablesen_pruefen(daten, dt_util.now().date())
            if neu is None:
                return {"ok": False, "fehler": fehler}
            if neu.get("zaehler") and not self.hass.services.has_service(STROM_WASSER_DOMAIN, STROM_WASSER_ZAEHLER):
                return {"ok": False, "fehler": "peBs Strom & Wasser ist gerade nicht erreichbar – der Zählerstand kann "
                                               "nicht eingetragen werden."}
            aufgaben = logik.ansehen_aufgaben(dok)
            for a in aufgaben:
                a.update(erledigt=_iso(), status="erledigt")
                a.pop("spaeter", None)
            neu.update(zeit=_iso(), aufgaben=[*(alt.get("aufgaben") or []), *(a["id"] for a in aufgaben)])
            dok["abgelesen"] = neu
            if neu.get("zaehler"):
                neu["zaehler"]["status"] = "laeuft"
                self._zaehler_planen(dok, neu["zaehler"])
            elif alt.get("zaehler"):
                self._zaehler_planen(dok, None)
            text = "Gespeichert" + (" – Aufgabe abgehakt." if aufgaben else ".")
            if neu.get("zaehler"):
                text += f" {logik.abgelesen_text({'zaehler': neu['zaehler']})} geht an peBs Strom & Wasser."
        self._speichern(dok)
        self._tags_abgleichen_planen(dok["id"])
        claude = self._neu_auswerten({"id": dok["id"]})
        if claude.get("ok"):
            text += " Claude wertet das Dokument damit neu aus."
        return {"ok": True, "text": text, "angaben": logik.abgelesen_text(dok.get("abgelesen"))}

    def _zaehler_planen(self, dok: dict[str, Any], z: dict[str, Any] | None) -> None:
        """Zählerstand im Hintergrund eintragen (z) oder entfernen (None): peBs Strom & Wasser rechnet danach neu, das
        dauert auf kleinen Rechnern 1–2 Minuten. Feste Kennung je Dokument – Ändern überschreibt statt zu verdoppeln."""
        self.entry.async_create_background_task(self.hass, self._zaehler_melden(dok, z), f"{DOMAIN}_zaehler")

    async def _zaehler_melden(self, dok: dict[str, Any], z: dict[str, Any] | None) -> None:
        eid = f"assistent_{dok['id']}"
        daten = {"loeschen": eid} if z is None else {
            "id": eid, "sparte": z["sparte"], "stand": z["stand"], "datum": z["datum"],
            "notiz": f"vom Foto abgelesen (peBs Assistent, Paperless #{dok.get('paperless_id')})"}
        async with self._zaehler_sperre:  # nacheinander, sonst überholt ein Rückgängig das Eintragen
            try:
                await self.hass.services.async_call(STROM_WASSER_DOMAIN, STROM_WASSER_ZAEHLER, daten, blocking=True)
                fehler = ""
            except Exception as err:  # noqa: BLE001 – steht am Dokument, dort lässt es sich wiederholen
                _LOGGER.warning("peBs Assistent: Zählerstand nicht an peBs Strom & Wasser übergeben: %s", err)
                fehler = txt(str(err), 200) or type(err).__name__
        if z is not None:
            z.update(status="fehler" if fehler else "ok", fehler=fehler)
            self._speichern(dok)

    async def _fragen_pruefen(self) -> dict[str, Any]:
        """Ab 1.119.0 (Regel des Nutzers vom 2.1.2027): Bringt jede offene Frage aller Integrationen ihre Belege mit?
        Nur Anzahlen und Kennungen – keine Inhalte."""
        je: dict[str, Any] = {}
        for domain, dienste in sorted(self.hass.services.async_services().items()):
            if DIENST_ASSISTENT_OFFEN not in dienste:
                continue
            try:
                r = self._eigene_entscheidungen() if domain == DOMAIN else await self.hass.services.async_call(
                    domain, DIENST_ASSISTENT_OFFEN, {}, blocking=True, return_response=True)
            except Exception as err:  # noqa: BLE001 – eine Integration darf die Prüfung nicht abbrechen
                je[domain] = {"fehler": txt(str(err), 200) or type(err).__name__}
                continue
            je[domain] = logik.fragen_ohne_belege((r or {}).get("gruppen"))
        ohne = sum(len(x.get("ohne") or []) for x in je.values())
        return {"ok": True, "fragen": sum(x.get("fragen") or 0 for x in je.values()), "ohne_belege": ohne,
                "integrationen": je}

    def _eigene_entscheidungen(self) -> dict[str, Any]:
        """Ab 1.116.0 (Wunsch des Nutzers vom 1.1.2027): eigene Gruppe unter „Zu entscheiden“ – „Für wen ist das
        Dokument?“ bei Gesundheits-Dokumenten ohne Person. Gleiche Form wie assistent_offen der anderen Integrationen;
        die Karte liest sie wie deren Gruppen. Nach Laborbefunden und Krankenkassen-Unterlagen fragen deren
        Integrationen selbst (jede Frage nur einmal)."""
        hat = self.hass.services.has_service
        ohne = {ZIEL_KRANKENKASSE} if hat("pebs_kk_leistungen", "assistent_entscheiden") else set()
        eintraege = logik.person_frage_eintraege(
            self.daten["dokumente"].values(), self._haushalt(), ohne,
            labor_da=hat(LABOR_DOMAIN, "assistent_entscheiden"))
        return {"ok": True, "name": NAME, "gruppen": self.lernen.gruppen([logik.person_frage_gruppe(eintraege)])}

    def _eigene_entscheiden(self, daten: dict[str, Any]) -> dict[str, Any]:
        if str(daten.get("gruppe") or "") != logik.PERSON_GRUPPE:
            return {"ok": False, "fehler": "Unbekannte Gruppe."}
        aktion = str(daten.get("aktion") or "").strip().lower()
        werte = daten.get("werte") if isinstance(daten.get("werte"), dict) else {}
        if aktion == "person":
            person = txt(werte.get("person"), 60)
            if not person:
                return {"ok": False, "fehler": "Bitte eine Person wählen."}
            if person not in self._haushalt():
                return {"ok": False, "fehler": f"„{person}“ ist keine Person in Home Assistant."}
        elif aktion == "niemand":
            person = ""
        else:
            return {"ok": False, "fehler": "Unbekannte Aktion (person, niemand)."}
        erg = self._person_setzen({"id": daten.get("id"), "person": person})
        if not erg.get("ok"):
            return {"ok": False, "fehler": erg.get("fehler") or "Nicht gespeichert."}
        return {"ok": True, "text": erg.get("text") or "Gespeichert."}

    @callback
    def _person_setzen(self, daten: dict[str, Any]) -> dict[str, Any]:
        """Für wen ein Dokument ist, von Hand (ab 1.47.0): person = Name (aus dem Haushalt), „“ = niemand Bestimmtes;
        automatisch = wieder die Person aus der Auswertung. Bleibt beim neuen Auswerten erhalten; peBs Kostenaufstellung
        liest danach neu (Signal beim Speichern)."""
        dok = self._dok(daten.get("id"))
        if dok is None:
            return {"ok": False, "fehler": "Unbekannte Dokument-Kennung."}
        if wahr(daten.get("automatisch")):
            dok.pop("fuer_hand", None)
        elif "person" in daten:
            dok["fuer_hand"] = txt(daten.get("person"), 60)
        else:
            return {"ok": False, "fehler": "„person“ fehlt (Name, leer = niemand Bestimmtes) – oder „automatisch“."}
        self._speichern(dok)
        person = logik.person_von(dok)
        if person["von"] == "hand":
            text = f"Für {person['name']}." if person["name"] else "Für niemand Bestimmtes."
        else:
            text = f"Wieder automatisch: {person['name']}." if person["name"] else "Wieder automatisch (keine Person)."
        return {"ok": True, "person": person, "text": text}

    def _vergleich_setzen(self, daten: dict[str, Any]) -> dict[str, Any]:
        """Vergleich vorher → nachher eines Dokuments (oder einer Mail) von Hand setzen; eine leere Liste entfernt
        ihn."""
        dok = self._eintrag(daten.get("id"))
        if dok is None or not dok.get("auswertung"):
            return {"ok": False, "fehler": "Unbekannte Dokument-Kennung oder Dokument noch nicht ausgewertet."}
        if "vergleich" not in daten:
            return {"ok": False, "fehler": "„vergleich“ fehlt: Liste mit name, alt, neu, einheit, ab, quelle – leere "
                                           "Liste entfernt den Vergleich."}
        roh = daten.get("vergleich")
        vergleich, hinweise = logik.vergleich_pruefen(roh, dt_util.now().date())
        if roh not in (None, "", [], {}) and not vergleich:
            return {"ok": False, "fehler": " ".join(hinweise) or "Kein gültiger Vergleich (neu fehlt)."}
        dok["auswertung"].update(vergleich=vergleich, vergleich_von="hand" if vergleich else "")
        self._speichern(dok)
        return {"ok": True, "vergleich": logik.vergleich_anzeige(vergleich), "hinweise": hinweise}

    # ------------------------------------------------------------ Steuer (ab 1.66.0)

    def _steuer_zahltag(self, e: dict[str, Any]) -> str:
        """Tag der Zahlung: gefunden in peBs Kontoauszüge, sonst „Als bezahlt markieren“ (überwiesen) – "" ohne."""
        z = e.get("zahlung")
        if isinstance(z, dict) and self._vollstaendig(e) and (tag := datum_sauber(str(z.get("datum") or "")[:10])):
            return tag
        h = e.get("zahlung_hand")
        if isinstance(h, dict) and (h.get("art") or "ueberwiesen") in ("ueberwiesen", "bar"):  # bar ab 1.71.0
            return datum_sauber(str(h.get("datum") or h.get("zeit") or "")[:10])
        return ""

    def _steuer_eintrag(self, e: dict[str, Any], heute: date) -> dict[str, Any] | None:
        """Zeile der Steuerliste für ein Dokument bzw. eine Mail – auch „nicht relevant“; None: nicht geprüft."""
        if e.get("frage"):
            return None
        s, von = SL.wirksam(e, heute)
        if s is None:
            return None
        aus = e.get("auswertung") or {}
        mail = bool(e.get("mail"))
        titel = aus.get("titel") or (e.get("betreff") if mail else e.get("titel_eingabe") or e.get("name")) or ""
        person = (aus.get("fuer") or "") if mail else logik.person_von(e)["name"]
        return SL.eintrag_bauen(
            s, von, kennung=e["id"], mail=mail, titel=titel, absender=aus.get("absender") or "",
            datum=aus.get("datum") or "", person=person, bezahlt=self._steuer_zahltag(e),
            faellig=str((aus.get("zahlung") or {}).get("faellig") or ""), paperless_id=e.get("paperless_id"))

    def steuer_liste(self, heute: date | None = None) -> list[dict[str, Any]]:
        """Alle Steuer-Einträge (auch „nicht relevant“) – ohne aussortierte Doppel und ohne Mails, deren Beleg als
        Dokument übernommen wurde (der zählt dort)."""
        heute = heute or dt_util.now().date()
        aus = []
        for dok in self._sortiert():
            if dok.get("frage") or not dok.get("auswertung") or self._doppelt(dok):
                continue
            try:
                if (e := self._steuer_eintrag(dok, heute)) is not None:
                    aus.append(e)
            except Exception:  # noqa: BLE001 – ein kaputtes Dokument soll die Liste nicht verhindern
                _LOGGER.debug("Steuer-Eintrag %s nicht lesbar", dok.get("id"), exc_info=True)
        for m in self.mail.neueste_zuerst():
            if not m.get("auswertung") or m.get("dokumente") or self._doppelt(m):
                continue
            a = m["auswertung"]
            if a.get("spam") or a.get("phishing"):
                continue
            try:
                if (e := self._steuer_eintrag(m, heute)) is not None:
                    aus.append(e)
            except Exception:  # noqa: BLE001
                _LOGGER.debug("Steuer-Eintrag %s nicht lesbar", m.get("id"), exc_info=True)
        return aus

    def steuer_jahre(self, heute: date | None = None) -> list[dict[str, Any]]:
        heute = heute or dt_util.now().date()
        return SL.jahre(self.steuer_liste(heute), heute)

    def steuer_anzeige(self, heute: date) -> dict[str, Any]:
        """Für den Reiter „Steuer“: relevante Einträge, Jahre mit Summen und fehlenden Bescheinigungen, Bereiche,
        Dokumente ohne Steuer-Prüfung je Jahr (ausgewertet vor 1.66.0 oder ohne Angabe) und Stand in Paperless."""
        liste = self.steuer_liste(heute)
        relevante = [e for e in liste if e["relevant"]]
        geprueft = {e["id"] for e in liste}
        ungeprueft: dict[str, list[str]] = {}
        for dok in self._sortiert():
            if dok.get("frage") or not dok.get("auswertung") or dok["id"] in geprueft or self._doppelt(dok):
                continue
            jahr = str((dok.get("auswertung") or {}).get("datum") or "")[:4]
            if jahr.isdigit():
                ungeprueft.setdefault(jahr, []).append(dok["id"])
        pl = {"tag": STEUER_TAG, "feld": STEUER_FELD, "fehler": 0, "offen": 0}
        for dok in self.daten["dokumente"].values():
            st = dok.get("steuer_paperless") or {}
            pl["fehler"] += 1 if st.get("fehler") else 0
            pl["offen"] += 1 if self._steuer_offen(dok, heute) else 0
        if isinstance(self._steuer_feld, dict) and self._steuer_feld.get("hinweis"):
            pl["feld_hinweis"] = self._steuer_feld["hinweis"]
        return {"eintraege": relevante, "jahre": SL.jahre(liste, heute),
                "bereiche": [{"bereich": k, "name": n, "wo": w, "icon": i} for k, n, w, i in SL.BEREICHE],
                "nicht_relevant": len(liste) - len(relevante), "ungeprueft": ungeprueft, "paperless": pl}

    @callback
    def _steuer_aufgaben_schliessen(self, e: dict[str, Any]) -> int:
        """Aufgaben, die nur das Vormerken für die Steuererklärung verlangen, schließen („hat sich erledigt“, Marke
        mit_steuer) – sobald der Eintrag steuerlich wichtig ist. Aufgaben mit mehr (einreichen, abgleichen …)
        bleiben offen."""
        s, _von = SL.wirksam(e, dt_util.now().date())
        if not s or not s.get("relevant"):
            return 0
        jetzt = _iso()
        anzahl = 0
        for a in e.get("aufgaben") or []:
            if a.get("erledigt") or a.get("geloescht") or not SL.nur_vormerken(a.get("text_original") or a.get("text")):
                continue
            a.update(erledigt=jetzt, status="hat_sich_erledigt", mit_steuer=True,
                     notiz=txt(f"{a.get('notiz') + ' – ' if a.get('notiz') else ''}In die Steuerliste übernommen "
                               "(Reiter „Steuer“).", 300))
            anzahl += 1
        return anzahl

    @callback
    def _steuer_umstellen(self) -> None:
        """Einmal mit 1.66.0: offene Aufgaben „… für die Steuererklärung vormerken“ aller Dokumente und Mails schließen
        – die Steuerliste übernimmt sie (auch abgehakte stehen dort, abgeleitet aus der Aufgabe)."""
        stand = self.daten.setdefault("steuer", {})
        if stand.get("umstellung") == 1:
            return
        doks = sum(self._steuer_aufgaben_schliessen(d) for d in self.daten["dokumente"].values())
        mails = sum(self._steuer_aufgaben_schliessen(m) for m in self.mail.daten["mails"].values())
        stand.update(umstellung=1, umgestellt=_iso(), aufgaben=doks + mails)
        if mails:
            self.mail.speichern()

    def _steuer_dienst(self, daten: dict[str, Any]) -> dict[str, Any]:
        """Karte (Dienst steuer): aktion setzen (von Hand: relevant, jahr, art, posten, jaehrlich, hinweis – bleibt beim
        neuen Auswerten), automatisch (wieder Claudes Eintrag) oder liste (nur lesen)."""
        aktion = str(daten.get("aktion") or ("liste" if not daten.get("id") else "setzen")).strip().lower()
        heute = dt_util.now().date()
        if aktion == "liste":
            return {"ok": True, **self.steuer_anzeige(heute)}
        e = self._eintrag(daten.get("id"))
        if e is None or e.get("frage"):
            return {"ok": False, "fehler": "Unbekannte Kennung (Dokument d… oder Mail m…)."}
        if aktion == "automatisch":
            e.pop("steuer_hand", None)
        elif aktion == "setzen":
            roh = {k: daten.get(k) for k in ("relevant", "jahr", "art", "posten", "bereich", "betrag", "jaehrlich",
                                             "hinweis") if k in daten}
            s, hinweise = SL.steuer_pruefen(roh, heute, relevant_standard=True)
            if s is None:
                return {"ok": False, "fehler": "Nichts angegeben (relevant, posten …)."}
            if s.get("relevant") and not s.get("jahr") and "jahr" in daten and daten.get("jahr") not in (None, ""):
                return {"ok": False, "fehler": " ".join(hinweise) or "Jahr nicht lesbar."}
            vorher, vorher_von = SL.wirksam(e, heute)
            if s.get("relevant") and not s.get("jahr"):  # Jahr „automatisch“: Claudes Jahr bleibt der Rückfall
                auto = (vorher or {}).get("jahr") if vorher_von != "hand" else (vorher or {}).get("jahr_auto")
                if isinstance(auto, int):
                    s["jahr_auto"] = auto
            e["steuer_hand"] = s
        else:
            return {"ok": False, "fehler": "Unbekannte Aktion (setzen, automatisch, liste)."}
        e["steuer_hand_zeit"] = _iso()
        self._steuer_aufgaben_schliessen(e)
        self._speichern(e)
        if not e.get("mail"):
            self._steuer_planen([e["id"]])
        eintrag = self._steuer_eintrag(e, heute)
        return {"ok": True, "steuer": eintrag, "text": self._steuer_text(eintrag)}

    @staticmethod
    def _steuer_text(e: dict[str, Any] | None) -> str:
        if e is None:
            return "Nicht geprüft."
        if not e.get("relevant"):
            return "Nicht steuerrelevant."
        teile = [f"{p['name']}{(' ' + logik.euro_text(p['betrag'])) if isinstance(p.get('betrag'), (int, float)) else ''}"
                 for p in e.get("posten") or []]
        return f"Steuer {e.get('jahr') or '?'}: " + ", ".join(teile) + "."

    def _steuer_nachtragen(self, daten: dict[str, Any]) -> dict[str, Any]:
        """Viele Dokumente bzw. Mails auf einmal (Claude im Chat, Administratoren): eintraege = [{id, steuer}] – setzt
        auswertung.steuer mit steuer_von „nachtrag“. Ohne ueberschreiben bleibt ein Eintrag aus Auswertung, Rückfrage
        oder Nachtrag; von Hand Gesetztes bleibt immer (es gilt vor allem anderen)."""
        roh = daten.get("eintraege")
        if not isinstance(roh, list) or not roh:
            return {"ok": False, "fehler": "„eintraege“ fehlt: Liste mit id und steuer."}
        if len(roh) > STEUER_NACHTRAGEN_MAX:
            return {"ok": False, "fehler": f"Höchstens {STEUER_NACHTRAGEN_MAX} Einträge je Aufruf."}
        heute = dt_util.now().date()
        ueberschreiben = wahr(daten.get("ueberschreiben"))
        gesetzt: list[str] = []
        uebersprungen: list[dict[str, str]] = []
        fehler: list[dict[str, str]] = []
        mails = False
        for x in roh:
            if not isinstance(x, dict):
                continue
            kennung = str(x.get("id") or "").strip().lower()
            e = self._eintrag(kennung)
            if e is None or e.get("frage") or not e.get("auswertung"):
                fehler.append({"id": kennung, "grund": "unbekannt oder nicht ausgewertet"})
                continue
            s, hinweise = SL.steuer_pruefen(x.get("steuer"), heute)
            if s is None:
                fehler.append({"id": kennung, "grund": " ".join(hinweise) or "steuer fehlt"})
                continue
            if isinstance(e["auswertung"].get("steuer"), dict) and not ueberschreiben:
                uebersprungen.append({"id": kennung, "grund": "hat schon einen Eintrag"})
                continue
            e["auswertung"].update(steuer=s, steuer_von="nachtrag")
            self._steuer_aufgaben_schliessen(e)
            gesetzt.append(kennung)
            mails = mails or bool(e.get("mail"))
        if mails:
            self.mail.speichern()
        self._speichern()
        self._steuer_planen([k for k in gesetzt if not ML.ist_mail_id(k)])
        return {"ok": True, "gesetzt": len(gesetzt), "ids": gesetzt, "uebersprungen": uebersprungen, "fehler": fehler}

    # Paperless: Tag „Steuer“ und Feld „Steuerjahr“ so halten, wie die Steuerliste es sagt

    def _steuer_soll(self, dok: dict[str, Any], heute: date) -> dict[str, Any] | None:
        """{tag, jahr}, wie es in Paperless stehen soll – None, wenn das Dokument nicht in Frage kommt (Mail, kein
        Paperless, Duplikat – dort ändert der Assistent nichts –, nicht ausgewertet)."""
        if dok.get("mail") or dok.get("frage") or not dok.get("paperless_id") or dok.get("duplikat") or \
                not dok.get("auswertung"):
            return None
        e = None if self._doppelt(dok) else self._steuer_eintrag(dok, heute)
        if e and e["relevant"]:
            return {"tag": True, "jahr": e["jahr"]}
        return {"tag": False, "jahr": None}

    def _steuer_offen(self, dok: dict[str, Any], heute: date) -> bool:
        soll = self._steuer_soll(dok, heute)
        if soll is None:
            return False
        st = dok.get("steuer_paperless") or {}
        if st.get("fehler") and int(st.get("versuche") or 0) >= 5:
            return False  # nach fünf Fehlversuchen erst wieder nach einer Änderung (dann ist „fehler“ weg)
        if soll["tag"]:
            return not st.get("tag") or st.get("jahr") != soll["jahr"]
        return bool(st.get("tag") or st.get("jahr"))  # nicht (mehr) wichtig: nur Eigenes zurücknehmen

    @callback
    def _steuer_planen(self, ids: list[str] | None = None) -> None:
        """Tag und Feld in Paperless nachziehen – ids, sonst alle offenen (höchstens STEUER_JE_TAKT) – im Hintergrund,
        nacheinander (unter der Sperre der Tags)."""
        nach_aenderung = ids is not None
        if ids is None:
            heute = dt_util.now().date()
            ids = [d["id"] for d in self.daten["dokumente"].values() if self._steuer_offen(d, heute)][:STEUER_JE_TAKT]
        for kennung in ids:
            # nach einer Änderung wieder von vorn versuchen – im Takt nicht (sonst nie Schluss nach fünf Fehlern)
            if nach_aenderung and (dok := self._dok(kennung)) is not None and (dok.get("steuer_paperless") or {}).get(
                    "fehler"):
                dok["steuer_paperless"]["versuche"] = 0
            self._steuer_warte.add(kennung)
        if not self._steuer_warte or self._steuer_laeuft or self._stopp or self._paperless() is None:
            return
        self._steuer_laeuft = True
        self.entry.async_create_background_task(self.hass, self._steuer_abgleichen(), f"{DOMAIN}_steuer")

    async def _steuer_abgleichen(self) -> None:
        geaendert = False
        try:
            while self._steuer_warte and not self._stopp:
                dok = self._dok(self._steuer_warte.pop())
                heute = dt_util.now().date()
                if dok is None or not self._steuer_offen(dok, heute):
                    continue
                async with self._tag_sperre:
                    await self._steuer_paperless(dok, heute)
                geaendert = True
        finally:
            self._steuer_laeuft = False
        if geaendert:
            self._speichern()

    async def _steuer_feld_holen(self, pl: Paperless, anlegen: bool) -> dict[str, Any]:
        """Feld „Steuerjahr“ in Paperless (gemerkt): {ok, id, data_type} – ok False mit hinweis, wenn es nicht geht
        (Paperless ohne Felder, Feld mit anderem Typ). Angelegt wird es als Ganzzahl."""
        if isinstance(self._steuer_feld, dict) and (self._steuer_feld.get("ok") or self._steuer_feld.get("fest")):
            return self._steuer_feld
        try:
            felder = await pl.felder()
            feld = next((f for n, f in felder.items() if n.lower() == STEUER_FELD.lower()), None)
            if feld is None and anlegen:
                feld = await pl.feld_anlegen(STEUER_FELD, "integer")
        except QuellenFehler as err:
            self._steuer_feld = {"ok": False, "hinweis": f"Feld „{STEUER_FELD}“ nicht nutzbar: {err}"[:200]}
            return self._steuer_feld
        if feld is None:
            return {"ok": False}
        if feld.get("data_type") not in ("integer", "string", "longtext", "float"):
            self._steuer_feld = {"ok": False, "fest": True, "hinweis": (
                f"Das Feld „{STEUER_FELD}“ in Paperless hat den Typ „{feld.get('data_type')}“ – der Assistent trägt "
                "das Jahr nur in ein Feld vom Typ Ganzzahl oder Text ein.")}
            return self._steuer_feld
        self._steuer_feld = {"ok": True, "id": int(feld["id"]), "data_type": feld.get("data_type")}
        return self._steuer_feld

    async def _steuer_paperless(self, dok: dict[str, Any], heute: date) -> None:
        """Tag „Steuer“ und Feld „Steuerjahr“ eines Dokuments setzen bzw. zurücknehmen. Zurückgenommen wird nur, was
        der Assistent gesetzt hat – einen Tag, der schon vorher da war, lässt er stehen."""
        soll = self._steuer_soll(dok, heute)
        pl = self._paperless()
        if soll is None or pl is None:
            return
        st = dok.setdefault("steuer_paperless", {})
        try:
            tag = await self._name_id(pl, "tags", STEUER_TAG, anlegen=soll["tag"], auto=False)
            if not soll["tag"] and (not st.get("tag") or st.get("tag_vorher")):
                tag = None  # nicht vom Assistenten gesetzt – bleibt, wie es ist
            feld = await self._steuer_feld_holen(pl, anlegen=soll["jahr"] is not None)
            feld_id = feld["id"] if feld.get("ok") and (soll["jahr"] is not None or st.get("feld")) else None
            wert: Any = None
            if feld_id is not None and soll["jahr"] is not None:
                wert = soll["jahr"] if feld.get("data_type") == "integer" else (
                    float(soll["jahr"]) if feld.get("data_type") == "float" else str(soll["jahr"]))
            erg = await pl.steuer_setzen(int(dok["paperless_id"]), tag=tag, tag_an=soll["tag"], feld=feld_id,
                                         wert=wert)
        except QuellenFehler as err:
            st.update(fehler=str(err)[:200], versuche=int(st.get("versuche") or 0) + 1, zeit=_iso())
            return
        if soll["tag"] and not st.get("tag"):
            st["tag_vorher"] = bool(erg.get("tag_vorher"))
        st.update(tag=soll["tag"], jahr=soll["jahr"], feld=feld_id is not None and soll["jahr"] is not None,
                  zeit=_iso(), fehler="", versuche=0)
        if not soll["tag"]:
            st.pop("tag_vorher", None)

    @staticmethod
    def _treffer(d: dict[str, Any], rueck: dict[str, dict[int, str]]) -> dict[str, Any]:
        return {
            "paperless_id": int(d["id"]), "titel": txt(d.get("title"), 128),
            "datum": str(d.get("created_date") or d.get("created") or "")[:10],
            "korrespondent": rueck["correspondents"].get(d.get("correspondent") or -1, ""),
            "dokumenttyp": rueck["document_types"].get(d.get("document_type") or -1, ""),
            "tags": [rueck["tags"][t] for t in d.get("tags") or [] if t in rueck["tags"]],
            "seiten": d.get("page_count"),
        }

    async def bonzeile(self, pid: Any, nr: Any, preise: Any) -> tuple[bytes, dict[str, Any]] | None:
        """Ab 1.101.0: Bild einer Zeile eines Kassenzettels (bonzeile.py) – nur für Dokumente aus der Liste. Die Datei
        bleibt kurz im Speicher, weil die Karte meist mehrere Zeilen desselben Bons zeigt."""
        try:
            kennung, zeile = int(str(pid)), int(str(nr))
            werte = [float(str(p).replace(",", ".")) for p in preise or []][:BONZEILEN_MAX]
        except (TypeError, ValueError):
            return None
        pl = self._paperless()
        if pl is None or not werte or not any(str(d.get("paperless_id") or "") == str(kennung)
                                              for d in self.daten["dokumente"].values()):
            return None
        async with self._bon_sperre:
            alt = self._bon_datei
            if alt is None or alt[0] != kennung or time.monotonic() - alt[1] > BON_DATEI_S:
                inhalt, _typ, _name = await pl.laden(kennung)
                alt = self._bon_datei = (kennung, time.monotonic(), inhalt)
        try:
            return await self.hass.async_add_executor_job(bonzeile.ausschnitt, alt[2], werte, zeile)
        except SeitenFehler as err:
            raise QuellenFehler(str(err)) from err

    async def _beleg_suchen(self, daten: dict[str, Any]) -> dict[str, Any]:
        """Ab 1.53.0 (Karte, „Beleg suchen“ unter „Zu entscheiden“): Zu einer Zahlung ohne Datei passende Dokumente in
        Paperless – mit dem Betrag (alle Schreibweisen) oder einer Nummer aus dem Buchungstext im Text, aus der Zeit
        von BELEG_SUCHE_TAGE_VOR Tagen vor bis BELEG_SUCHE_TAGE_NACH Tage nach der Zahlung. Nur lesen."""
        pl = self._paperless()
        if pl is None:
            return {"ok": False, "fehler": "Paperless-ngx ist in Home Assistant nicht eingerichtet."}
        heute = dt_util.now().date()
        tag = datum_sauber(daten.get("datum"), heute)
        betraege = logik.beleg_betraege(daten.get("betrag"), BELEG_SUCHE_AB_EURO)
        text = txt(daten.get("text"), 800)
        nummern = logik.beleg_nummern(text, betraege)
        gesucht = betraege[:1] + nummern
        if not gesucht:
            return {"ok": True, "treffer": [], "gesucht": [],
                    "hinweis": "Kein Betrag ab 5 € und keine Nummer im Buchungstext – danach lässt sich nicht suchen."}
        filter_: dict[str, Any] = {}
        if tag:
            t = date.fromisoformat(tag)
            von = (t - timedelta(days=BELEG_SUCHE_TAGE_VOR)).isoformat()
            bis = (t + timedelta(days=BELEG_SUCHE_TAGE_NACH)).isoformat()
            filter_.update(created__gte=von, created__date__gte=von, created__date__lte=bis,
                           created__lt=(date.fromisoformat(bis) + timedelta(days=1)).isoformat())
        try:
            namen = {art: await self._namen(art, pl) for art in ("correspondents", "document_types", "tags")}
            gefunden: dict[int, dict[str, Any]] = {}
            for wert, art in [(x, "betrag") for x in betraege] + [(x, "nummer") for x in nummern]:
                for d in await pl.suchen(filter={**filter_, "content__icontains": wert}, anzahl=8):
                    e = gefunden.setdefault(int(d["id"]), {"d": d, "betrag": "", "nummern": []})
                    if art == "betrag":
                        e["betrag"] = e["betrag"] or wert
                    elif wert not in e["nummern"]:
                        e["nummern"].append(wert)
        except QuellenFehler as err:
            return {"ok": False, "fehler": str(err)}
        rueck = {art: {nr: n for n, nr in liste.items()} for art, liste in namen.items()}
        woerter = {w for w in logik.suchbegriffe(text) if len(w) >= 4 and not any(z.isdigit() for z in w)}
        doks = {int(d["paperless_id"]): d["id"] for d in self.daten["dokumente"].values()
                if str(d.get("paperless_id") or "").isdigit()}

        def wertung(e: dict[str, Any]) -> tuple[int, int]:
            x = self._treffer(e["d"], rueck)
            name = f"{x['korrespondent']} {x['titel']}".lower()
            punkte = 3 * bool(e["betrag"]) + 2 * len(e["nummern"]) + int(any(w.lower() in name for w in woerter))
            abstand = abs((date.fromisoformat(x["datum"]) - date.fromisoformat(tag)).days) \
                if tag and len(x["datum"]) == 10 else 9999
            return -punkte, abstand

        treffer = []
        for e in sorted(gefunden.values(), key=wertung)[:BELEG_SUCHE_MAX]:
            x = self._treffer(e["d"], rueck)
            x["warum"] = " · ".join(([f"Betrag {e['betrag']}"] if e["betrag"] else []) +
                                    [f"Nummer {n}" for n in e["nummern"]])
            x["auszug"] = (logik.auszuege(e["d"].get("content"), [e["betrag"], *e["nummern"]] if e["betrag"] else
                                          e["nummern"], breite=70, maximal=1) or [""])[0]
            x["dokument"] = doks.get(x["paperless_id"], "")
            treffer.append(x)
        return {"ok": True, "treffer": treffer, "gesucht": gesucht, "mehr": max(0, len(gefunden) - len(treffer)),
                "hinweis": "" if treffer else "Nichts Passendes in Paperless gefunden."}

    async def _paperless_liste(self, daten: dict[str, Any]) -> dict[str, Any]:
        """Zum Aufräumen: Dokumente in Paperless ohne Korrespondent, Dokumenttyp oder Tags (oder bestimmte Kennungen)
        seitenweise nach Kennung – mit Titel, Datum, Dateiname, Zuordnung und dem Anfang des Textes (ohne IBAN und
        lange Nummern). Nur lesen; mit „namen“ auch alle Korrespondenten und Dokumenttypen samt Zahl der Dokumente."""
        pl = self._paperless()
        if pl is None:
            return {"ok": False, "fehler": "Paperless-ngx ist in Home Assistant nicht eingerichtet."}
        ohne = logik.auswahl_sauber(daten.get("ohne"), PAPERLESS_OHNE)
        ids = logik.zahlen_sauber(daten.get("ids"), PAPERLESS_LISTE_MAX)
        mit_namen = wahr(daten.get("namen"))
        filter_: dict[str, Any] = {}
        if "korrespondent" in ohne:
            filter_["correspondent__isnull"] = "1"
        if "dokumenttyp" in ohne:
            filter_["document_type__isnull"] = "1"
        if "tags" in ohne:
            filter_["is_tagged"] = "0"
        if ids:
            filter_["id__in"] = ",".join(str(nr) for nr in ids)
        if not filter_ and not mit_namen:
            return {"ok": False, "fehler": "Bitte ohne (korrespondent, dokumenttyp, tags) oder ids angeben – oder namen: "
                                           "true für die Liste der Korrespondenten und Dokumenttypen."}
        try:
            seite = max(1, int(daten.get("seite") or 1))
        except (TypeError, ValueError):
            seite = 1
        try:
            anzahl = max(1, min(PAPERLESS_LISTE_MAX, int(daten.get("anzahl") or 25)))
        except (TypeError, ValueError):
            anzahl = 25
        try:
            laenge = max(0, min(PAPERLESS_TEXT_MAX, int(daten["textlaenge"] if daten.get("textlaenge") is not None
                                                        else 400)))
        except (TypeError, ValueError):
            laenge = 400
        antwort: dict[str, Any] = {"ok": True}
        try:
            if mit_namen:
                antwort["korrespondenten"] = await pl.uebersicht("correspondents")
                antwort["dokumenttypen"] = await pl.uebersicht("document_types")
            if not filter_:
                return antwort
            namen = {art: await self._namen(art, pl) for art in ("correspondents", "document_types", "tags")}
            gesamt, gefunden = await pl.liste(filter=filter_, seite=seite, anzahl=anzahl)
        except QuellenFehler as err:
            return {"ok": False, "fehler": str(err)}
        rueck = {art: {nr: n for n, nr in liste.items()} for art, liste in namen.items()}
        dokumente = []
        for d in gefunden:
            eintrag = self._treffer(d, rueck)
            eintrag.update(dateiname=txt(d.get("original_file_name"), 160),
                           hinzugefuegt=str(d.get("added") or "")[:10], link=pl.link(int(d["id"])))
            if laenge:
                eintrag["anfang"] = maskieren(logik.textanfang(d.get("content"), laenge))
            dokumente.append(eintrag)
        antwort.update(gesamt=gesamt, seite=seite, seiten=max(1, -(-gesamt // anzahl)), anzahl=len(dokumente),
                       dokumente=dokumente)
        if not gesamt:
            antwort["hinweis"] = "Keine Dokumente – hier ist schon aufgeräumt."
        elif not dokumente:
            antwort["hinweis"] = f"Seite {seite} gibt es nicht mehr – es sind {gesamt} Dokumente."
        return antwort

    async def _paperless_aendern(self, daten: dict[str, Any]) -> dict[str, Any]:
        """Zum Aufräumen: Korrespondent und/oder Dokumenttyp bei einem oder mehreren Paperless-Dokumenten setzen oder
        entfernen. Ein schon anders belegtes Feld bleibt, außer mit „ueberschreiben“; fehlende Namen legt nur „anlegen“
        an (wie in der Oberfläche mit „Automatisch“). Die Antwort nennt je Dokument den Wert vorher – zum
        Rückgängigmachen."""
        pl = self._paperless()
        if pl is None:
            return {"ok": False, "fehler": "Paperless-ngx ist in Home Assistant nicht eingerichtet."}
        roh = daten.get("dokumente")
        ids = logik.zahlen_sauber(roh, PAPERLESS_AENDERN_MAX + 1)
        if not ids:
            return {"ok": False, "fehler": "dokumente: Paperless-Kennungen angeben (Liste oder „12, 13“)."}
        if len(ids) > PAPERLESS_AENDERN_MAX:
            return {"ok": False, "fehler": f"Höchstens {PAPERLESS_AENDERN_MAX} Dokumente je Aufruf."}
        entfernen = logik.auswahl_sauber(daten.get("entfernen"), ("korrespondent", "dokumenttyp"))
        felder = (("korrespondent", "correspondents", "correspondent"),
                  ("dokumenttyp", "document_types", "document_type"))
        ziele: dict[str, int | None] = {}
        angelegt: list[str] = []
        try:
            for feld, art, pfeld in felder:
                name = txt(daten.get(feld), 128)
                if feld in entfernen:
                    if name:
                        return {"ok": False, "fehler": f"{feld}: entweder einen Namen setzen oder entfernen."}
                    ziele[pfeld] = None
                    continue
                if not name:
                    continue
                nr = await self._name_id(pl, art, name, anlegen=False, auto=True)
                if nr is None:
                    if not wahr(daten.get("anlegen")):
                        aehnlich = logik.aehnliche_namen(await self._namen(art, pl), name)
                        return {"ok": False, "aehnlich": aehnlich,
                                "fehler": f"{feld} „{name}“ gibt es in Paperless nicht – mit anlegen: true wird er neu "
                                          "angelegt." + (f" Ähnlich: {', '.join(aehnlich)}." if aehnlich else "")}
                    nr = await self._name_id(pl, art, name, anlegen=True, auto=True)
                    angelegt.append(name)
                ziele[pfeld] = nr
            if not ziele:
                return {"ok": False, "fehler": "korrespondent und/oder dokumenttyp angeben – oder entfernen."}
            namen = {art: await self._namen(art, pl, neu=bool(angelegt)) for _f, art, _p in felder}
        except QuellenFehler as err:
            return {"ok": False, "fehler": str(err)}
        rueck = {pfeld: {nr: n for n, nr in namen[art].items()} for _f, art, pfeld in felder}
        feldname = {pfeld: feld for feld, _a, pfeld in felder}

        def anzeige(pfeld: str, nr: Any) -> str:
            return rueck[pfeld].get(nr, f"#{nr}") if nr is not None else ""

        ueberschreiben = wahr(daten.get("ueberschreiben"))
        geaendert: list[dict[str, Any]] = []
        uebersprungen: list[dict[str, Any]] = []
        fehler: list[dict[str, Any]] = []
        for nr in ids:
            try:
                d = await pl.dokument(nr)
            except QuellenFehler as err:
                fehler.append({"paperless_id": nr, "fehler": str(err)})
                continue
            werte: dict[str, Any] = {}
            gruende: list[str] = []
            for pfeld, neu in ziele.items():
                alt = d.get(pfeld)
                if alt == neu:
                    gruende.append(f"{feldname[pfeld]} ist schon „{anzeige(pfeld, alt)}“" if neu is not None
                                   else f"{feldname[pfeld]} ist schon leer")
                elif alt is not None and neu is not None and not ueberschreiben:
                    gruende.append(f"{feldname[pfeld]} ist „{anzeige(pfeld, alt)}“ – mit ueberschreiben: true "
                                   "ersetzen")
                else:
                    werte[pfeld] = neu
            titel = txt(d.get("title"), 128)
            if not werte:
                uebersprungen.append({"paperless_id": nr, "titel": titel, "grund": "; ".join(gruende)})
                continue
            try:
                await pl.aendern(nr, werte)
            except QuellenFehler as err:
                fehler.append({"paperless_id": nr, "titel": titel, "fehler": str(err)})
                continue
            eintrag: dict[str, Any] = {
                "paperless_id": nr, "titel": titel,
                "vorher": {feldname[pf]: anzeige(pf, d.get(pf)) for pf in werte},
                "nachher": {feldname[pf]: anzeige(pf, wert) for pf, wert in werte.items()},
            }
            if gruende:
                eintrag["hinweis"] = "; ".join(gruende)
            geaendert.append(eintrag)
        if geaendert:
            _LOGGER.info("peBs Assistent: in Paperless %s Dokument(e) aufgeräumt (%s)", len(geaendert),
                         ", ".join(f"{feldname[pf]} → {anzeige(pf, wert) or 'leer'}" for pf, wert in ziele.items()))
        aus: dict[str, Any] = {"ok": bool(geaendert) or not fehler, "geaendert": geaendert,
                               "anzahl": len(geaendert), "uebersprungen": uebersprungen, "fehler": fehler}
        if angelegt:
            aus["angelegt"] = angelegt
        return aus

    async def _paperless_titel(self, daten: dict[str, Any]) -> dict[str, Any]:
        """Zum Aufräumen: je Dokument einen eigenen Titel setzen – etwa für „Titel sieht aus wie ein Dateiname“ aus
        peBs Paperless-Ordnung. ``titel`` ist {Kennung: Titel} oder eine Liste von {dokument, titel}; „Tankbeleg …“
        wird wie bei der Auswertung zu „Tankquittung …“. Die Antwort nennt je Dokument den Titel vorher – zum
        Rückgängigmachen."""
        pl = self._paperless()
        if pl is None:
            return {"ok": False, "fehler": "Paperless-ngx ist in Home Assistant nicht eingerichtet."}
        paare, fehler = logik.titel_paare(daten.get("titel"))
        if not paare and not fehler:
            return {"ok": False, "fehler": "titel: {\"<Kennung>\": \"Neuer Titel\"} oder eine Liste von {dokument, "
                                           "titel} angeben."}
        if len(paare) > PAPERLESS_AENDERN_MAX:
            return {"ok": False, "fehler": f"Höchstens {PAPERLESS_AENDERN_MAX} Dokumente je Aufruf."}
        geaendert: list[dict[str, Any]] = []
        uebersprungen: list[dict[str, Any]] = []
        for nr, titel in paare:
            neu = logik.paperless_titel(titel)
            try:
                alt = str((await pl.dokument(nr)).get("title") or "")
                if alt == neu:
                    uebersprungen.append({"paperless_id": nr, "titel": alt, "grund": "hat schon diesen Titel"})
                    continue
                await pl.aendern(nr, {"title": neu})
            except QuellenFehler as err:
                fehler.append({"paperless_id": nr, "fehler": str(err)})
                continue
            geaendert.append({"paperless_id": nr, "vorher": alt, "nachher": neu, "link": pl.link(nr)})
        if geaendert:
            _LOGGER.info("peBs Assistent: in Paperless %s Titel geändert (%s)", len(geaendert),
                         ", ".join(str(e["paperless_id"]) for e in geaendert)[:300])
        return {"ok": bool(geaendert) or not fehler, "anzahl": len(geaendert), "geaendert": geaendert,
                "uebersprungen": uebersprungen, "fehler": fehler}

    async def _paperless_suchen(self, daten: dict[str, Any]) -> dict[str, Any]:
        """Für die Claude-Aufgabe: in Paperless suchen oder ein Dokument lesen – nur lesen. Texte ohne IBAN und
        lange Nummern."""
        pl = self._paperless()
        if pl is None:
            return {"ok": False, "fehler": "Paperless-ngx ist in Home Assistant nicht eingerichtet."}
        namen: dict[str, dict[str, int]] = {}
        try:
            for art in ("correspondents", "document_types", "tags"):
                namen[art] = await self._namen(art, pl)
        except QuellenFehler as err:
            return {"ok": False, "fehler": str(err)}
        rueck = {art: {nr: n for n, nr in liste.items()} for art, liste in namen.items()}
        if str(daten.get("dokument") or "").strip():
            try:
                nr = int(str(daten["dokument"]).strip())
                d = await pl.dokument(nr)
            except ValueError:
                return {"ok": False, "fehler": "dokument: die Paperless-Kennung (Zahl) aus den Treffern angeben."}
            except QuellenFehler as err:
                return {"ok": False, "fehler": str(err)}
            text, gekuerzt = logik.text_kuerzen(str(d.get("content") or ""), 20000, 3000)
            return {"ok": True, "dokument": {**self._treffer(d, rueck), "text": maskieren(text),
                                             "text_gekuerzt": gekuerzt}}
        text = txt(daten.get("text"), 300)
        filter_: dict[str, Any] = {}
        for feld, art, param in (("dokumenttyp", "document_types", "document_type__id"),
                                 ("korrespondent", "correspondents", "correspondent__id"),
                                 ("tag", "tags", "tags__id__all")):
            name = txt(daten.get(feld), 128)
            if not name:
                continue
            nr = logik.name_finden(namen[art], name)
            if nr is None:
                vorhanden = ", ".join(sorted(namen[art], key=str.lower)[:80])
                return {"ok": False, "fehler": f"{feld} „{name}“ gibt es in Paperless nicht – vorhanden: {vorhanden}."}
            filter_[param] = nr
        heute = dt_util.now().date()
        von, bis = datum_sauber(daten.get("von"), heute), datum_sauber(daten.get("bis"), heute)
        if von:  # beide Schreibweisen: je nach Paperless-Fassung gilt die eine oder die andere
            filter_.update(created__gte=von, created__date__gte=von)
        if bis:
            filter_.update(created__lt=(date.fromisoformat(bis) + timedelta(days=1)).isoformat(),
                           created__date__lte=bis)
        if not text and not filter_:
            return {"ok": False, "fehler": "Bitte text und/oder einen Filter (dokumenttyp, korrespondent, tag, von, "
                                           "bis) angeben."}
        try:
            anzahl = max(1, min(PAPERLESS_SUCHE_MAX, int(daten.get("max") or 5)))
        except (TypeError, ValueError):
            anzahl = 5
        try:
            gefunden = await pl.suchen(text=logik.paperless_suchtext(text), filter=filter_,
                                       anzahl=anzahl * 3 if von or bis else anzahl)
        except QuellenFehler as err:
            return {"ok": False, "fehler": str(err)}
        begriffe = logik.suchbegriffe(text)
        treffer = []
        for d in gefunden:
            eintrag = self._treffer(d, rueck)
            if eintrag["datum"] and ((von and eintrag["datum"] < von) or (bis and eintrag["datum"] > bis)):
                continue  # falls diese Paperless-Fassung die Datumsfilter nicht kennt
            eintrag["auszuege"] = logik.auszuege(d.get("content"), begriffe)
            treffer.append(eintrag)
            if len(treffer) >= anzahl:
                break
        return {"ok": True, "anzahl": len(treffer), "treffer": treffer,
                "hinweis": "" if treffer else "Keine Treffer – andere Wörter, einen größeren Zeitraum oder weniger "
                                              "Filter versuchen."}

    # ------------------------------------------------------------ Zahlungen: peBs Kontoauszüge

    def _kontoauszuege_da(self) -> bool:
        return self.hass.services.has_service(KONTOAUSZUEGE_DOMAIN, "buchungen")

    async def _buchungen(self, filter_: dict[str, Any]) -> dict[str, Any]:
        """Buchungen aus peBs Kontoauszüge (Dienst buchungen, nur lesen)."""
        antwort = await self.hass.services.async_call(KONTOAUSZUEGE_DOMAIN, "buchungen", filter_, blocking=True,
                                                      return_response=True)
        return antwort if isinstance(antwort, dict) else {}

    async def _kontoauszug_suchen(self, daten: dict[str, Any]) -> dict[str, Any]:
        """Für die Claude-Aufgabe: Buchungen in peBs Kontoauszüge suchen (nur lesen; ohne IBAN und lange Nummern)."""
        if not self._kontoauszuege_da():
            return {"ok": False, "fehler": "peBs Kontoauszüge ist in Home Assistant nicht eingerichtet."}
        heute = dt_util.now().date()
        filter_: dict[str, Any] = {k: txt(daten.get(k), 200) for k in ("suche", "konto", "kategorie")
                                   if txt(daten.get(k), 200)}
        richtung = str(daten.get("richtung") or "").strip().lower()
        if richtung in ("ein", "aus"):
            filter_["richtung"] = richtung
        for feld in ("von", "bis"):
            if wert := datum_sauber(daten.get(feld), heute):
                filter_[feld] = wert
        for feld in ("min", "max"):
            if (wert := logik.betrag_zahl(daten.get(feld))) is not None:
                filter_[feld] = wert
        try:
            anzahl = max(1, min(50, int(daten.get("anzahl") or 20)))
        except (TypeError, ValueError):
            anzahl = 20
        try:
            erg = await self._buchungen({**filter_, "pro_seite": anzahl, "sortierung": "datum_ab"})
        except Exception as err:  # noqa: BLE001 – Fehler der anderen Integration gehen an die Aufgabe zurück
            return {"ok": False, "fehler": f"peBs Kontoauszüge: {err}"}
        buchungen = [{
            "id": b.get("id"), "datum": b.get("datum"), "konto": b.get("konto"), "betrag": b.get("betrag"),
            "gegenpartei": maskieren(txt(b.get("gegenpartei"), 120)), "zweck": maskieren(txt(b.get("zweck"), 300)),
            "kategorie": "/".join(x for x in (b.get("kategorie"), b.get("unterkategorie")) if x),
            "notiz": maskieren(txt(b.get("notiz"), 200)),
            # schon einer Rechnung zugeordnet (vom Zahlungsabgleich des Assistenten)
            "rechnung": "; ".join(txt(x.get("titel"), 100) for x in b.get("belege") or [] if isinstance(x, dict)),
        } for b in erg.get("buchungen") or [] if isinstance(b, dict)]
        return {"ok": True, "anzahl": int(erg.get("anzahl") or len(buchungen)), "gezeigt": len(buchungen),
                "von": erg.get("von"), "bis": erg.get("bis"), "buchungen": buchungen,
                "hinweis": "" if buchungen else "Keine Buchungen – andere Wörter, einen größeren Zeitraum oder nur den "
                                                "Betrag (min und max) versuchen."}

    @callback
    def _kontoauszug_importiert(self, _ereignis: Any = None) -> None:
        self._abgleich_planen()

    @callback
    def _abgleich_nach_start(self, _jetzt: Any = None) -> None:
        self._zahlungen_nachziehen()
        self._abgleich_planen()
        if bezahlt := self.opt.get(CONF_BEZAHLT_TAG):
            for dok in self._sortiert():
                if (stand := self._bezahlt_stand(dok)) is not None and stand.get("tag") != bezahlt:
                    self._tags_abgleichen_planen(dok["id"])

    @callback
    def _abgleich_planen(self) -> None:
        """Kurz sammeln (mehrere Auswertungen oder ein Import), dann alle Rechnungen abgleichen. Ohne peBs Kontoauszüge
        werden ab 1.63.0 gleich die Doppel aussortiert (mit ihnen läuft das am Anfang jedes Abgleichs)."""
        if self._stopp or self._abgleich_timer is not None:
            return
        if not self._kontoauszuege_da():
            self._doppelte_pruefen()
            return
        self._abgleich_timer = async_call_later(self.hass, ABGLEICH_PAUSE_S, self._abgleich_ausloesen)

    async def _abgleich_ausloesen(self, _jetzt: Any = None) -> None:
        self._abgleich_timer = None
        if not self._stopp:
            await self._zahlungen_abgleichen()

    def _rechnungen(self) -> list[tuple[dict[str, Any], dict[str, Any]]]:
        """Alle ausgewerteten Dokumente, die eine Zahlung erwarten (Rechnung, Lastschrift, Erstattung …)."""
        aus = []
        for dok in self._sortiert():
            if not dok.get("auswertung") or dok.get("warte_auf_neu") or dok.get("frage"):
                continue
            if (r := logik.rechnung_aus_dokument(dok)) is not None:
                aus.append((dok, r))
        return aus

    @staticmethod
    def _mail_zahlbar(m: dict[str, Any]) -> bool:
        """Mail mit Zahlungsaufgabe für den Reiter Zahlungen und den Abgleich: ausgewertet, kein Spam und kein Phishing
        (auch nicht von Hand in den Spam-Ordner gelegt). Hat ein Dokument ihre Aufgaben übernommen, sind sie an der Mail
        ausgeblendet – dann zählt nur das Dokument."""
        a = m.get("auswertung") or {}
        return bool(a) and not m.get("warte_auf_neu") and not a.get("spam") and not a.get("phishing") \
            and ML.stand_im_postfach(m) != "spam" and bool(logik.zahlungsaufgaben(m))

    def _rechnungen_mails(self) -> list[tuple[dict[str, Any], dict[str, Any]]]:
        """Mails mit Zahlungsaufgabe und erkennbarem Betrag (ab 1.42.0) – die Rechnung steckt im Mailtext oder in einem
        Anhang, der (noch) nicht als Dokument übernommen ist."""
        return [(m, r) for m in self.mail.aelteste_zuerst()
                if self._mail_zahlbar(m) and (r := logik.rechnung_aus_dokument(m)) is not None]

    def zahlung_status(self, e: dict[str, Any], heute: date, bis: str, ab: str | None = None) -> dict[str, Any] | None:
        """Stand der Zahlung eines Dokuments oder einer Mail (Karte, Sensor, Übersicht) – None: es geht um kein Geld.
        ab: erster Tag der Kontoauszüge (sonst der vom letzten Abgleich).

        Ab 1.103.1 wird nur neu gerechnet, was sich geändert hat: Verglichen wird der Inhalt des ganzen Eintrags (als
        Bytes, ab 1.109.1 ohne Prüfsumme) samt heute, bis und ab – so kann nichts veralten, auch wenn ein Eintrag irgendwo direkt geändert
        wird. Vorher rechnete jede Änderung alle Dokumente und Mails neu (rund eine halbe Sekunde Stillstand)."""
        if ab is None:
            ab = self._kontoauszuege_ab()
        try:
            # Fassung 2: ohne Verweise auf gleiche Objekte – gleicher Inhalt ergibt immer dieselben Bytes
            # Bewusst keine Prüfsumme aus hashlib (ab 1.109.1): Ab 2 KB gibt sie den Hauptablauf frei, und solange im
            # Hintergrund etwas rechnet, dauert das Zurückholen je Eintrag bis zu 5 ms – zusammen 4–9 s Stillstand.
            abdruck = marshal.dumps((heute.toordinal(), bis, ab, e), 2)
        except ValueError:  # etwas anderes als einfache Werte: ohne Merken rechnen
            return self._zahlung_rechnen(e, heute, bis, ab)
        wo = (bool(e.get("mail")), str(e.get("id") or ""))
        merk = self._zahlung_merk.get(wo)
        if merk is None or merk[0] != abdruck:
            st = self._zahlung_rechnen(e, heute, bis, ab)
            if st and st.get("stand") == "doppelt":  # hängt auch an der anderen Rechnung – immer frisch
                self._zahlung_merk.pop(wo, None)
                return st
            if len(self._zahlung_merk) > ZAHLUNG_MERK_MAX:  # gelöschte Einträge nicht ewig behalten
                self._zahlung_merk.clear()
            merk = self._zahlung_merk[wo] = (abdruck, st)
        return None if merk[1] is None else {
            k: copy.deepcopy(v) if isinstance(v, (dict, list)) else v for k, v in merk[1].items()}

    def zahlung_grundlage(self) -> tuple[str, str, str]:
        """Woran der Stand aller Zahlungen zugleich hängt: Tag und Zeitraum der Kontoauszüge."""
        return (dt_util.now().date().isoformat(), str(self.daten.get("abgleich", {}).get("bis") or ""),
                self._kontoauszuege_ab())

    def zahlungen_viele(self) -> bool:
        return len(self.daten["dokumente"]) + len(self.mail.daten["mails"]) > VORRECHNEN_AB

    async def zahlungen_vorrechnen(self, bis: str | None = None, ab: str | None = None) -> None:
        """Nach dem Start und an jedem neuen Tag ist alles neu zu rechnen: in kleinen Stücken, damit Home Assistant
        dazwischen weiterarbeitet. Danach kommen Sensoren und Karte mit dem Gemerkten aus (ab 1.103.1)."""
        heute = dt_util.now().date()
        if bis is None:
            bis = str(self.daten.get("abgleich", {}).get("bis") or "")
        luft = _Luft()
        for e in [*self.daten["dokumente"].values(), *self.mail.daten["mails"].values()]:
            self.zahlung_status(e, heute, bis, ab)
            await luft.holen()

    def _zahlung_rechnen(self, e: dict[str, Any], heute: date, bis: str, ab: str) -> dict[str, Any] | None:
        if not e.get("auswertung") or e.get("warte_auf_neu") or e.get("frage"):
            return None
        if e.get("mail") and not self._mail_zahlbar(e):
            return None
        st = logik.rechnung_status(e, logik.rechnung_oder_aufgabe(e), heute, bis,
                                   ab)
        if st and st.get("stand") == "doppelt":  # ab 1.63.0: die behaltene Rechnung dazu (Karte: Text und Sprung)
            st["doppelt_zu"] = self._doppelt_zu(e, heute, bis)
        return st

    def _vermutlich_abhaken(self, heute: date, bis: str, ab: str) -> int:
        """Ab 1.96.0 (Wunsch des Nutzers): Offene Zahlungsaufgaben von Rechnungen, die als vermutlich erledigt gelten
        (älter als die Kontoauszüge, keine Zahlung gefunden – Stand „vermutlich“), mit „hat sich erledigt“ abschließen:
        Marke mit_vermutung (logik.markierung zählt sie nicht – der Stand bleibt „vermutlich“), Notiz
        logik.vermutung_notiz, die alte Notiz in zahlung_vermutlich (zeit, ab, aufgaben, notizen). Von Hand geänderte
        Aufgaben (vermutlich_nein, aufgabe_aendern) bleiben, wie sie sind. Antwort: Zahl der abgeschlossenen."""
        if not ab:
            return 0
        jetzt, notiz = _iso(), logik.vermutung_notiz(ab)
        anzahl, docs, mails = 0, False, False
        for e in [*self.daten["dokumente"].values(), *self.mail.daten["mails"].values()]:
            offen = [a for a in logik.zahlungsaufgaben(e, offen=True) if not a.get("vermutlich_nein")]
            if not offen or (self.zahlung_status(e, heute, bis, ab) or {}).get("stand") != "vermutlich":
                continue
            v = e["zahlung_vermutlich"] if isinstance(e.get("zahlung_vermutlich"), dict) else {}
            v.update(zeit=jetzt, ab=ab)
            for a in offen:
                v.setdefault("notizen", {})[a["id"]] = a.get("notiz") or ""
                v["aufgaben"] = [*(x for x in v.get("aufgaben") or [] if x != a["id"]), a["id"]]
                if a.get("spaeter"):
                    self._spaeter_weg(a, heute)
                a.update(erledigt=jetzt, status="hat_sich_erledigt", notiz=notiz, mit_vermutung=True)
                a.pop("mit_mail", None)
                anzahl += 1
            e["zahlung_vermutlich"] = v
            if e.get("mail"):
                mails = True
            else:
                docs = True
                self._tags_abgleichen_planen(e["id"])
        if docs:
            self._speichern()
        if mails:
            self.mail.speichern()
        if anzahl:
            _LOGGER.info("peBs Assistent: %s Zahlungsaufgaben vermutlich erledigter Rechnungen abgeschlossen", anzahl)
        return anzahl

    def _vermutung_loesen(self, e: dict[str, Any], aufgabe: dict[str, Any]) -> None:
        """Ab 1.96.0: Eine von selbst als vermutlich erledigt abgeschlossene Zahlungsaufgabe hast du geändert – sie gehört
        jetzt dir: Marke weg, nie wieder von selbst (vermutlich_nein), die alte Notiz statt „Automatisch: vermutlich
        erledigt …“."""
        aufgabe.pop("mit_vermutung", None)
        aufgabe["vermutlich_nein"] = True
        v = e.get("zahlung_vermutlich") if isinstance(e.get("zahlung_vermutlich"), dict) else {}
        notizen = v.get("notizen") or {}
        if str(aufgabe.get("notiz") or "").startswith(logik.VERMUTUNG_NOTIZ_ANFANG):
            aufgabe["notiz"] = notizen.get(aufgabe["id"], "")
        notizen.pop(aufgabe["id"], None)
        v["aufgaben"] = [x for x in v.get("aufgaben") or [] if x != aufgabe["id"]]
        if not v["aufgaben"]:
            e.pop("zahlung_vermutlich", None)

    def _kontoauszuege_ab(self) -> str:
        """Ab 1.64.0: erster Tag, ab dem Zahlungen gesucht werden – die erste Buchung in peBs Kontoauszüge (vom letzten
        Abgleich). Rechnungen davor ohne gefundene Zahlung gelten als vermutlich erledigt (logik.vor_kontoauszuegen)."""
        return str(self.daten.get("abgleich", {}).get("ab") or "")

    # ------------------------------------------------------------------ GiroCode (ab 1.98.0)

    async def girocode(self, eid: Any, iban: Any = "") -> dict[str, Any]:
        """GiroCode für eine offene Überweisung (Reiter Zahlungen, Knopf „GiroCode“; Websocket pebs_assistent/girocode).

        Die IBAN kommt bei jedem Abruf neu aus dem Text der Rechnung (Paperless) bzw. der Mail (girocode.im_text) –
        gespeichert wird keine; mit ``iban`` die gewählte oder eingetippte. Jede IBAN prüft peBs Kontoauszüge über ihre
        Kennung (_giro_pruefen): eigenes Konto (fällt aus der Wahl), bekannt, neu oder – Warnung – das Geld ging an
        diesen Empfänger bisher an eine andere IBAN. Antwort: name, iban, iban_anzeige, betrag, zweck, rf, quelle,
        pruefung {art, text}, kandidaten [{iban, anzeige, art}], qr (Zeilen aus 0/1), hinweis bzw. fehler."""
        e = self._eintrag(eid)
        if e is None:
            return {"ok": False, "fehler": "Diesen Eintrag gibt es nicht mehr."}
        st = self.zahlung_status(e, dt_util.now().date(), str(self.daten.get("abgleich", {}).get("bis") or ""))
        if not logik.zu_ueberweisen(st):
            return {"ok": False, "fehler": "Diese Zahlung ist nicht (mehr) zu überweisen."}
        gewaehlt = GC.kompakt(iban)
        if gewaehlt and not GC.gueltig(gewaehlt):
            return {"ok": False, "eingabe": True,
                    "fehler": "Diese IBAN stimmt nicht – Länge oder Prüfziffer passen nicht. Bitte noch einmal von der "
                              "Rechnung abschreiben."}
        namen = [x for x in (logik.rechnung_oder_aufgabe(e) or {}).get("empfaenger") or [] if x]
        hinweis = ""
        try:
            text = await self._giro_text(e)
        except QuellenFehler as err:
            text, hinweis = "", f"Den Text der Rechnung konnte der Assistent nicht laden ({err})."
        funde = sorted((f for f in GC.im_text(text) if not f["eigen"]), key=lambda f: (-f["rang"], f["stelle"]))
        kandidaten: list[dict[str, Any]] = []
        for f in funde[:GC.KANDIDATEN_MAX]:
            pruefung = await self._giro_pruefen(f["iban"], namen)
            if pruefung["art"] != "eigen":  # eines der eigenen Konten – kein Empfänger
                kandidaten.append({**f, "pruefung": pruefung})
        kandidaten.sort(key=lambda k: k["pruefung"]["art"] != "bekannt")  # schon bezahlte IBAN zuerst
        wahl = next((k for k in kandidaten if k["iban"] == gewaehlt), None) if gewaehlt else \
            (kandidaten[0] if kandidaten else None)
        if gewaehlt and wahl is None:  # eingetippt
            wahl = {"iban": gewaehlt, "name": "", "bic": "", "hand": True,
                    "pruefung": await self._giro_pruefen(gewaehlt, namen)}
        zweck = str(st.get("zweck") or "")
        if zweck and st.get("zweck_name") not in (None, "", "Verwendungszweck") and not GC.rf_gueltig(zweck):
            zweck = f"{st['zweck_name']} {zweck}"
        betrag = logik.offener_betrag(st) or None
        antwort: dict[str, Any] = {
            "ok": True, "hinweis": hinweis, "betrag": betrag, "zweck": GC.zeile(zweck, 140),
            "kandidaten": [{"iban": k["iban"], "anzeige": GC.anzeige(k["iban"]), "art": k["pruefung"]["art"]}
                           for k in kandidaten],
        }
        if wahl is None:
            antwort.update(iban="", qr=[], name=GC.zeile(namen[0] if namen else "", 70), hinweis=hinweis or (
                "In der Rechnung steht keine IBAN, die der Assistent sicher lesen kann – bitte von der Rechnung "
                "abschreiben." if text.strip() else "Zu dieser Zahlung gibt es keinen Text, in dem eine IBAN stehen "
                "könnte – bitte von der Rechnung abschreiben."))
            return antwort
        name = GC.zeile(wahl.get("name") or (namen[0] if namen else "") or (e.get("auswertung") or {}).get("absender")
                        or "", 70)
        antwort.update(iban=wahl["iban"], iban_anzeige=GC.anzeige(wahl["iban"]), name=name, bic=wahl.get("bic") or "",
                       quelle="hand" if wahl.get("hand") else "text", pruefung=wahl["pruefung"],
                       rf=GC.rf_gueltig(zweck), qr=[])
        try:
            inhalt = GC.epc_text(name, wahl["iban"], betrag, zweck, wahl.get("bic"))
        except ValueError as err:
            antwort["fehler"] = str(err)
            return antwort
        antwort["qr"] = await self.hass.async_add_executor_job(GC.qr, inhalt)
        return antwort

    async def _giro_text(self, e: dict[str, Any]) -> str:
        """Text, in dem die IBAN steht: die Mail selbst bzw. das Dokument in Paperless (mit Texterkennung)."""
        if e.get("mail"):
            return await self.mail.text(e["id"])
        pl = self._paperless()
        if pl is None or not e.get("paperless_id"):
            return ""
        return str((await pl.dokument(e["paperless_id"])).get("content") or "")

    async def _giro_pruefen(self, iban: str, namen: list[str]) -> dict[str, Any]:
        """IBAN mit peBs Kontoauszüge prüfen – nur über die Kennung (girocode.kennung), nie mit der IBAN selbst.
        art: eigen | bekannt | anders (Warnung) | neu | ungeprueft, text für die Karte."""
        if not self._kontoauszuege_da():
            return {"art": "ungeprueft",
                    "text": "Nicht mit den Kontoauszügen geprüft – peBs Kontoauszüge ist nicht eingerichtet."}
        k = GC.kennung(iban)
        try:
            alle = (await self._buchungen({"kennung": k, "pro_seite": 1})).get("kennung")
        except Exception:  # noqa: BLE001 – ältere peBs Kontoauszüge kennen das Feld nicht (Schema lehnt es ab)
            alle = None
        if not isinstance(alle, dict):
            return {"art": "ungeprueft", "text": "Nicht mit den Kontoauszügen geprüft – dafür braucht es peBs "
                                                 "Kontoauszüge ab Version 1.49.0."}
        if alle.get("eigenes_konto"):
            return {"art": "eigen", "text": "Achtung: Das ist eines deiner eigenen Konten."}
        if alle.get("gleich"):
            n = int(alle["gleich"])
            z = alle.get("gleich_zuletzt") or {}
            return {"art": "bekannt", "text": f"Bekannt: Mit dieser IBAN gibt es "
                    f"{'eine Buchung' if n == 1 else f'{n} Buchungen'} in den Kontoauszügen – zuletzt am "
                    f"{logik.datum_de(z.get('datum') or '')} ({logik.euro_text(abs(float(z.get('betrag') or 0)))})."}
        woerter = logik.empfaenger_suchwoerter(namen[0]) if namen else ""
        if woerter:
            try:
                fremd = (await self._buchungen({"kennung": k, "empfaenger": woerter, "richtung": "aus",
                                                "pro_seite": 1})).get("kennung") or {}
            except Exception:  # noqa: BLE001
                fremd = {}
            if fremd.get("ueberwiesen_anders"):
                z = fremd.get("anders_zuletzt") or {}
                return {"art": "anders", "text": f"Achtung: Deine Überweisungen an {namen[0]} gingen bisher an eine "
                        f"andere IBAN – zuletzt am {logik.datum_de(z.get('datum') or '')} "
                        f"({logik.euro_text(abs(float(z.get('betrag') or 0)))}). Prüf die Rechnung, bevor du bezahlst, "
                        "und frag im Zweifel beim Empfänger nach – über eine Telefonnummer, die du schon kennst, nicht "
                        "über eine aus dieser Rechnung."}
        return {"art": "neu", "text": "Neu: Mit dieser IBAN gibt es noch keine Buchung in den Kontoauszügen – vor dem "
                                      "Freigeben Empfänger und IBAN mit der Rechnung vergleichen."}

    @staticmethod
    def _doppelt(e: dict[str, Any]) -> bool:
        """Ab 1.63.0: als doppelt aussortiert (dieselbe Rechnung wie ein anderer Eintrag)."""
        return isinstance(e.get("zahlung_doppelt"), dict)

    def _doppelt_zu(self, e: dict[str, Any], heute: date, bis: str) -> dict[str, Any] | None:
        """Die behaltene Rechnung eines Doppels: Kennung, Titel, Empfänger, Stand und Text – None, wenn es sie nicht
        mehr gibt (dann holt _doppelte_pruefen das Doppel zurück)."""
        h = self._eintrag((e.get("zahlung_doppelt") or {}).get("von"))
        if h is None or h is e:
            return None
        st = logik.rechnung_status(h, logik.rechnung_oder_aufgabe(h), heute, bis, self._kontoauszuege_ab()) or {}
        return {"id": h["id"], "mail": bool(h.get("mail")),
                "titel": txt((h.get("auswertung") or {}).get("titel") or h.get("betreff") or h.get("name"), 120),
                "empfaenger": st.get("empfaenger") or "", "stand": st.get("stand") or "", "text": st.get("text") or ""}

    @staticmethod
    def _zahlung_ids(dok: dict[str, Any]) -> list[str]:
        z = dok.get("zahlung") if isinstance(dok.get("zahlung"), dict) else {}
        ids = [str(x) for x in z.get("buchungen") or [] if x]
        return ids or ([str(z["buchung"])] if z.get("buchung") else [])

    @staticmethod
    def _keine_zahlung(dok: dict[str, Any]) -> bool:
        """Von Hand „Keine Zahlung nötig“ – ab 1.59.0 auch alle Zahlungsaufgaben ohne Tun abgeschlossen (hat sich
        erledigt, nein – mache ich nicht, ignoriert): sicher Gefundenes zählt trotzdem, unsichere Vorschläge nicht."""
        h = dok.get("zahlung_hand")
        if isinstance(h, dict):
            return h.get("art") == "keine"
        mark = logik.markierung(dok, logik.rechnung_oder_aufgabe(dok) or {})
        return bool(mark) and mark["art"] == "keine"

    @staticmethod
    def _bar(dok: dict[str, Any]) -> bool:
        """Ab 1.71.0: bar bezahlt – von Hand („Bar bezahlt“) oder laut Auswertung (logik.bar_bezahlt, nicht mit „Doch
        nicht bar bezahlt“ verneint). Dafür wird keine Buchung gesucht."""
        h = dok.get("zahlung_hand")
        if isinstance(h, dict) and h.get("art") == "bar":
            return True
        return (logik.rechnung_oder_aufgabe(dok) or {}).get("art") == "bar"

    @classmethod
    def _ohne_vorschlaege(cls, dok: dict[str, Any]) -> bool:
        """Keine unsicheren Vorschläge mehr: „Keine Zahlung nötig“ – und ab 1.67.0 auch, was du als bezahlt bestätigt
        hast („Als bezahlt markieren“ bei fehlender Buchung – bis 1.96.0 „Ist bezahlt“ –, „Keine Zahlung gefunden –
        trotzdem erledigt“): Die Sache ist beendet.
        Ab 1.71.0 ebenso bar bezahlt (_bar). Sicher Gefundenes zählt weiter (steht dann still unter „Bezahlt &
        archiviert“)."""
        h = dok.get("zahlung_hand")
        return cls._keine_zahlung(dok) or (isinstance(h, dict) and bool(h.get("bestaetigt"))) or cls._bar(dok)

    def _suche_behalten(self, e: dict[str, Any], vergeben: set[str], ohne: set[str] | None = None
                        ) -> list[dict[str, Any]]:
        """Ab 1.67.0: Mögliche Zahlungen aus „Nochmals suchen“ (Marke suche) bleiben beim nächsten Abgleich stehen –
        solange ihre Buchung frei und nicht verworfen ist und noch Vorschläge gewünscht sind. ohne: schon dabei."""
        if self._ohne_vorschlaege(e):
            return []
        eigene = set(self._zahlung_ids(e))
        weg = set(e.get("zahlung_abgelehnt") or []) | (ohne or set()) | (vergeben - eigene)
        return [v for v in e.get("zahlung_vorschlaege") or [] if v.get("suche") and v.get("buchung") not in weg]

    @staticmethod
    def _vollstaendig(dok: dict[str, Any]) -> bool:
        z = dok.get("zahlung")
        return isinstance(z, dict) and z.get("vollstaendig", True) is not False

    async def _erste_buchung(self, heute: date) -> str:
        """Ab 1.64.0: Tag der ersten Buchung in peBs Kontoauszüge – der Dienst buchungen gibt ohne Filter in „von“ den
        frühesten Tag aller Buchungen zurück (sonst zählt die erste Buchung nach Datum); "" ohne Buchungen."""
        erg = await self._buchungen({"pro_seite": 1, "sortierung": "datum_auf"})
        tage = [erg.get("von")] + [b.get("datum") for b in erg.get("buchungen") or [] if isinstance(b, dict)]
        return next((t for t in (datum_sauber(str(x or "")[:10], heute) for x in tage) if t), "")

    async def _alle_buchungen(self, von: str, bis: str) -> list[dict[str, Any]]:
        """Alle Buchungen eines Zeitraums aus peBs Kontoauszüge (seitenweise, ohne Umbuchungen)."""
        alle: list[dict[str, Any]] = []
        for seite in range(1, 31):
            erg = await self._buchungen({"von": von, "bis": bis, "umbuchungen": False, "pro_seite": 1000,
                                         "seite": seite, "sortierung": "datum_auf"})
            alle += [b for b in erg.get("buchungen") or [] if isinstance(b, dict)]
            if seite >= int(erg.get("seiten") or 1):
                break
        return alle

    async def _zahlungen_abgleichen(self) -> dict[str, Any]:
        """Alle Rechnungen mit den Buchungen in peBs Kontoauszüge abgleichen (logik.zahlung_finden). Sicher Gefundenes
        wird zugeordnet: Zahlungsaufgaben abgehakt, die Rechnung an die Buchung gehängt, in Paperless „Bezahlt“.
        Unsichere Treffer stehen als Vorschlag zum Bestätigen beim Dokument."""
        if not self._kontoauszuege_da():
            return {"ok": False, "fehler": "peBs Kontoauszüge ist in Home Assistant nicht eingerichtet."}
        async with self._abgleich_sperre:
            return await self._abgleichen()

    async def _zahlungsreferenzen_nachholen(self) -> None:
        """Ab 1.79.0: Rechnungen ohne gefundene Zahlung (oder mit abweichendem Betrag), deren Text noch nicht nach einer
        Zahlungsreferenz durchgesehen ist (vor 1.79.0 angekommen), einmal aus Paperless nachlesen – je Abgleich höchstens
        ABGLEICH_TEXTE. Ohne Paperless oder nach ein paar Fehlern beim nächsten Abgleich weiter."""
        offen = [d for d, _r in self._rechnungen() if d.get("paperless_id") and "zahlungsreferenzen" not in d
                 and not self._doppelt(d) and (not self._vollstaendig(d) or d["zahlung"].get("differenz"))]
        if not offen or (pl := self._paperless()) is None:
            return
        fehler = 0
        for dok in offen[:ABGLEICH_TEXTE]:
            try:
                d = await pl.dokument(dok["paperless_id"])
            except QuellenFehler as err:
                _LOGGER.debug("Zahlungsreferenz: Paperless-Dokument %s nicht lesbar: %s", dok["paperless_id"], err)
                fehler += 1
                if fehler >= 3:
                    return
                continue
            dok["zahlungsreferenzen"] = logik.zahlungsreferenzen(d.get("content"))

    async def _abgleichen(self, suche: str = "") -> dict[str, Any]:
        """Der Abgleich (unter _abgleich_sperre). suche (ab 1.67.0, „Nochmals suchen“): Kennung eines Eintrags – ist er
        danach noch nicht bezahlt, sucht _gruendlich_suchen mit denselben Buchungen weiter (Ergebnis unter „suche“)."""
        await self._zahlungsreferenzen_nachholen()  # ab 1.79.0
        self._doppelte_pruefen()  # ab 1.63.0: Doppel zuerst aussortieren – die Buchung gehört der behaltenen Rechnung
        luft = _Luft()  # ab 1.103.2: am Stück stand Home Assistant hier bis zu 29 Sekunden still
        heute = dt_util.now().date()
        rechnungen = self._rechnungen()
        pruefen = [(d, r) for d, r in rechnungen if not self._vollstaendig(d) and not self._doppelt(d)]
        mails = self._rechnungen_mails()  # nach den Dokumenten – was ein Dokument hat, bekommt keine Mail
        mails_pruefen = [(m, r) for m, r in mails if not self._vollstaendig(m) and not self._doppelt(m)]
        # schon zugeordnet, aber die Rechnung hängt noch nicht an der Buchung (z. B. aus 1.14 mit Notiz)
        hat_belege = self.hass.services.has_service(KONTOAUSZUEGE_DOMAIN, "belege")
        await self._mail_belege_pruefen({m["id"] for m, _r in mails})  # ab 1.90.0
        belege_fehlen = [(d, r) for d, r in rechnungen + (mails if hat_belege else [])
                         if self._vollstaendig(d) and not d["zahlung"].get("beleg")
                         and (hat_belege or not d["zahlung"].get("im_kontoauszug"))]
        starts = [logik.fenster(r, heute)[0] for _d, r in pruefen + mails_pruefen]
        starts += [str(d["zahlung"].get("erste") or d["zahlung"].get("datum") or "")[:10] for d, _r in belege_fehlen]
        starts = [s for s in starts if datum_sauber(s, heute)]
        buchungen: list[dict[str, Any]] = []
        bis = ""
        grenze = (heute - timedelta(days=ABGLEICH_MAX_TAGE)).isoformat()
        roh: list[dict[str, Any]] = []
        try:
            erste = await self._erste_buchung(heute)  # ab 1.64.0: ab wann es Buchungen gibt
            if starts:
                von = max(grenze, (date.fromisoformat(min(starts)) - timedelta(days=ABGLEICH_VORLAUF_TAGE)).isoformat())
                roh = await self._alle_buchungen(von, heute.isoformat())
        except Exception as err:  # noqa: BLE001 – peBs Kontoauszüge kann gerade starten oder fehlen
            _LOGGER.warning("peBs Assistent: peBs Kontoauszüge nicht abfragbar: %s", err)
            self.daten["abgleich"] = {**self.daten.get("abgleich", {}), "zeit": _iso(),
                                      "text": f"peBs Kontoauszüge nicht abfragbar: {err}"[:200]}
            self._speichern()
            return {"ok": False, "fehler": f"peBs Kontoauszüge: {err}"}
        # Ab hier werden Zahlungen gesucht: die erste Buchung, höchstens ABGLEICH_MAX_TAGE zurück. Rechnungen davor ohne
        # gefundene Zahlung gelten als vermutlich erledigt (logik.vor_kontoauszuegen). Ohne Buchungen bleibt der alte Tag.
        ab = max(erste, grenze) if erste else self._kontoauszuege_ab()
        if starts:
            await luft.holen()
            for x in roh:
                if b := logik.buchung_vorbereiten(x):
                    buchungen.append(b)
                await luft.holen()
            bis = max((b["datum"] for b in buchungen), default="")
            if not buchungen:  # peBs Kontoauszüge startet noch oder hat keine Buchungen: Vorschläge nicht verwerfen
                self.daten["abgleich"] = {**self.daten.get("abgleich", {}), "zeit": _iso(),
                                          "text": "peBs Kontoauszüge hat (noch) keine Buchungen für den Zeitraum",
                                          **({"ab": ab} if ab else {})}
                self._speichern()
                return {"ok": True, "geprueft": 0, "bezahlt": [], "teilweise": 0, "vorschlaege": 0, "unklar": 0,
                        "bis": "", "text": self.daten["abgleich"]["text"]}
        nach_id = {b["id"]: b for b in buchungen}
        haeufig = await self.hass.async_add_executor_job(
            logik.haeufige_nummern, [r for _d, r in rechnungen + mails], buchungen)
        nummern = {d["id"]: {x["wert"] for x in r["referenzen"] if x["fest"] and x["wert"] not in haeufig}
                   for d, r in rechnungen if not self._doppelt(d)}  # ein Doppel ist keine eigene Rechnung
        vergeben = {i for d, _r in rechnungen for i in self._zahlung_ids(d)}
        bezahlt: list[str] = []
        vorschlaege = teilweise = 0
        neu_belege: list[dict[str, Any]] = []
        # ab 1.79.0: zuerst mehrere Rechnungen mit derselben Zahlungsreferenz, die zusammen abgebucht wurden
        for g in logik.gemeinsame_zahlungen([(d, r) for d, r in rechnungen if not self._doppelt(d)], buchungen):
            for dok, r in g["rechnungen"]:
                andere = [d["id"] for d, _r in g["rechnungen"] if d["id"] != dok["id"]]
                alt = dok["zahlung"] if self._vollstaendig(dok) else {}
                if alt and alt.get("gemeinsam") == andere:
                    continue  # steht schon so da
                neu_belege += self._zahlung_setzen(
                    dok, r, g["buchungen"], manuell=bool(alt.get("manuell")), gemeinsam=andere,
                    grund=f"Zahlungsreferenz der Rechnung im Verwendungszweck, {len(g['rechnungen'])} Rechnungen ergeben "
                          f"zusammen genau {logik.euro_text(g['summe'])}")
                if not alt:
                    bezahlt.append((dok.get("auswertung") or {}).get("titel") or dok["name"])
            vergeben |= {b["id"] for b in g["buchungen"]}
        for dok, r in sorted(((d, r) for d, r in pruefen if not self._vollstaendig(d)), key=lambda x: (not nummern.get(x[0]["id"]), x[1]["datum"] or "9999")):
            await luft.holen()
            if self._eintrag(dok["id"]) is not dok or self._vollstaendig(dok) or self._doppelt(dok):
                continue  # inzwischen entfernt oder von Hand erledigt
            if (erg := await self._zahlung_im_hintergrund(dok, r, buchungen, vergeben, nummern, haeufig, heute)) is None:
                continue
            if erg["stand"] in ("bezahlt", "teilweise"):
                neu_belege += self._zahlung_setzen(dok, r, erg["buchungen"], grund=erg.get("grund") or "",
                                                   hinweis=erg.get("hinweis") or "",
                                                   vollstaendig=erg["stand"] == "bezahlt")
                vergeben |= {b["id"] for b in erg["buchungen"]}
                if erg["stand"] == "bezahlt":
                    bezahlt.append((dok.get("auswertung") or {}).get("titel") or dok["name"])
                else:
                    teilweise += 1
            elif erg["stand"] == "vorschlag" and not self._ohne_vorschlaege(dok) and not logik.vor_kontoauszuegen(r, ab):
                # (älter als die Kontoauszüge: vermutlich erledigt – unsichere Vorschläge wären dort meist falsch)
                neu = [self._vorschlag_eintrag(v["buchung"], v["grund"]) for v in erg["vorschlaege"]]
                dok["zahlung_vorschlaege"] = neu + self._suche_behalten(dok, vergeben, {v["buchung"] for v in neu})
                vorschlaege += 1
            elif behalten := self._suche_behalten(dok, vergeben):  # ab 1.67.0: aus „Nochmals suchen“
                dok["zahlung_vorschlaege"] = behalten
                vorschlaege += 1
            else:
                dok.pop("zahlung_vorschlaege", None)
        # Mails mit Zahlungsaufgabe (Rechnung im Mailtext oder in einem nicht übernommenen Anhang) – ab 1.90.0 auch mit
        # Beleg an der Buchung, bis ein Dokument die Mail ablöst (_mail_belege_pruefen)
        nummern_mails = {**nummern, **{m["id"]: {x["wert"] for x in r["referenzen"] if x["fest"] and x["wert"] not in
                                                 haeufig} for m, r in mails if not self._doppelt(m)}}
        vergeben |= {i for m, _r in mails for i in self._zahlung_ids(m)}
        for m, r in sorted(mails_pruefen, key=lambda x: (not nummern_mails.get(x[0]["id"]), x[1]["datum"] or "9999")):
            await luft.holen()
            if self._eintrag(m["id"]) is not m or self._vollstaendig(m) or self._doppelt(m):
                continue
            if (erg := await self._zahlung_im_hintergrund(m, r, buchungen, vergeben, nummern_mails, haeufig, heute)) is None:
                continue
            if erg["stand"] in ("bezahlt", "teilweise"):
                neu_belege += self._zahlung_setzen(m, r, erg["buchungen"], grund=erg.get("grund") or "",
                                                   hinweis=erg.get("hinweis") or "",
                                                   vollstaendig=erg["stand"] == "bezahlt")
                vergeben |= {b["id"] for b in erg["buchungen"]}
                if erg["stand"] == "bezahlt":
                    bezahlt.append((m.get("auswertung") or {}).get("titel") or m.get("betreff") or "E-Mail")
                else:
                    teilweise += 1
            elif erg["stand"] == "vorschlag" and not self._ohne_vorschlaege(m) and not logik.vor_kontoauszuegen(r, ab):
                neu = [self._vorschlag_eintrag(v["buchung"], v["grund"]) for v in erg["vorschlaege"]]
                m["zahlung_vorschlaege"] = neu + self._suche_behalten(m, vergeben, {v["buchung"] for v in neu})
                vorschlaege += 1
            elif behalten := self._suche_behalten(m, vergeben):  # ab 1.67.0: aus „Nochmals suchen“
                m["zahlung_vorschlaege"] = behalten
                vorschlaege += 1
            else:
                m.pop("zahlung_vorschlaege", None)
        if mails:
            self.mail.speichern()
        # Zahlungen, die schon zugeordnet sind, aber noch nicht als Beleg an der Buchung stehen (z. B. aus 1.14)
        for dok, r in belege_fehlen:
            neu_belege += self._beleg_eintraege(dok, r, [nach_id.get(i) or {"id": i} for i in self._zahlung_ids(dok)])
        await self._belege_schreiben(neu_belege, nach_id)
        gesucht: dict[str, Any] | None = None
        if suche:  # ab 1.67.0: „Nochmals suchen“ – mit denselben Buchungen weiter gefasst für diesen einen Eintrag
            gesucht = self._gruendlich_suchen(suche, [x for x in pruefen + mails_pruefen if x[0]["id"] == suche],
                                              buchungen, haeufig, nummern_mails, vergeben, heute, bis)
        pruefen = pruefen + mails_pruefen
        # Sensoren und Karte rechnen während der Pausen mit diesem Stand (ab 1.109.1) – sonst rechneten beide abwechselnd
        # alles neu, einmal mit dem alten und einmal mit dem neuen Zeitraum
        bis = bis or str(self.daten.get("abgleich", {}).get("bis") or "")
        self.daten["abgleich"] = {**self.daten.get("abgleich", {}), "bis": bis, "ab": ab}
        await self.zahlungen_vorrechnen(bis, ab)  # ab 1.103.2: danach reicht das Gemerkte
        abgehakt = self._vermutlich_abhaken(heute, bis, ab)  # ab 1.96.0
        ohne = [(d, r) for d, r in pruefen if not self._vollstaendig(d) and not d.get("zahlung_vorschlaege")]
        # ab 1.64.0: älter als die Kontoauszüge – ohne Markierung vermutlich erledigt, mit ihr erledigt
        alt = [(d, r) for d, r in ohne if logik.vor_kontoauszuegen(r, ab)]
        vor = sum(1 for d, r in alt if (logik.rechnung_status(d, r, heute, bis, ab) or {}).get("stand") == "vermutlich")
        offen = len(ohne) - len(alt)
        teile = [f"{len(pruefen)} offene Rechnung{'en' if len(pruefen) != 1 else ''} geprüft" if pruefen
                 else "keine offenen Rechnungen"]
        if bezahlt:
            teile.append(f"{len(bezahlt)} bezahlt gefunden")
        if teilweise:
            teile.append(f"{teilweise} teilweise bezahlt")
        if vorschlaege:
            teile.append(f"{vorschlaege} mit möglicher Zahlung zum Bestätigen")
        if offen and pruefen:
            teile.append(f"{offen} noch ohne Zahlung")
        if vor:
            teile.append(f"{vor} älter als die Kontoauszüge (vermutlich erledigt)")
        if abgehakt:
            teile.append(f"{abgehakt} Zahlungsaufgabe{'n' if abgehakt != 1 else ''} vermutlich erledigter Rechnungen "
                         f"als „hat sich erledigt“ abgeschlossen")
        if bis:
            teile.append(f"Kontoauszüge {'vom ' + logik.datum_de(ab) + ' ' if ab else ''}bis {logik.datum_de(bis)}")
        self.daten["abgleich"] = {"zeit": _iso(), "text": ", ".join(teile), "bezahlt": bezahlt[-10:],
                                  "bis": bis or self.daten.get("abgleich", {}).get("bis", ""), "ab": ab,
                                  "rechnungen": len(rechnungen) + len(mails), "vorschlaege": vorschlaege,
                                  "vermutlich": vor, "vermutlich_abgehakt": abgehakt}
        self._speichern()
        if bezahlt:
            _LOGGER.info("peBs Assistent: %s Rechnungen in peBs Kontoauszüge bezahlt gefunden", len(bezahlt))
        return {"ok": True, "geprueft": len(pruefen), "bezahlt": bezahlt, "teilweise": teilweise,
                "vorschlaege": vorschlaege, "unklar": vorschlaege, "bis": bis, "text": ", ".join(teile),
                **({"suche": gesucht} if suche else {})}

    async def _zahlung_im_hintergrund(self, e: dict[str, Any], r: dict[str, Any], buchungen: list[dict[str, Any]],
                               vergeben: set[str], nummern: dict[str, set[str]], haeufig: set[str], heute: date
                               ) -> dict[str, Any] | None:
        """Ab 1.110.1: logik.zahlung_finden für einen Eintrag im Hintergrund – eine einzige Rechnung gegen alle Buchungen
        hielt Home Assistant sonst 1 bis 2 Sekunden an. Der Hintergrund bekommt nur Kopien bzw. Listen dieses Abgleichs.
        None: Der Eintrag wurde inzwischen entfernt, bezahlt, aussortiert oder ein Vorschlag verworfen – nichts tun."""
        eid, eigene, nein = e["id"], set(self._zahlung_ids(e)), set(e.get("zahlung_abgelehnt") or [])
        frei = vergeben - eigene

        def rechnen() -> dict[str, Any]:
            fremde = {n for k, v in nummern.items() if k != eid for n in v}
            return logik.zahlung_finden(r, buchungen, vergeben=frei, abgelehnt=nein, haeufig=haeufig,
                                        fremde_nummern=fremde, dok_id=eid, heute=heute)

        erg = await self.hass.async_add_executor_job(rechnen)
        if self._eintrag(eid) is not e or self._vollstaendig(e) or self._doppelt(e) \
                or set(self._zahlung_ids(e)) != eigene or set(e.get("zahlung_abgelehnt") or []) != nein:
            return None
        return erg

    def _gruendlich_suchen(self, eid: str, eintrag: list[tuple[dict[str, Any], dict[str, Any]]],
                           buchungen: list[dict[str, Any]], haeufig: set[str], nummern: dict[str, set[str]],
                           vergeben: set[str], heute: date, bis: str) -> dict[str, Any] | None:
        """Ab 1.67.0, am Ende des Abgleichs für „Nochmals suchen“: Ist der Eintrag noch nicht (vollständig) bezahlt,
        weiter gefasst suchen (logik.zahlung_suchen). Neue Treffer kommen als mögliche Zahlung mit Marke suche zu den
        Vorschlägen; gemerkt wird die Suche in zahlung_suche (zeit, bis, treffer = Vorschläge danach, neu). None:
        nichts gesucht (bezahlt, doppelt oder nicht im Abgleich – etwa ohne erkannten Betrag)."""
        if not eintrag:
            return None
        e, r = eintrag[0]
        if self._vollstaendig(e) or self._doppelt(e):
            return None
        neu: list[dict[str, Any]] = []
        if not self._ohne_vorschlaege(e) and buchungen:
            eigene = set(self._zahlung_ids(e))
            fremde = {n for k, v in nummern.items() if k != eid for n in v}
            schon = {str(v.get("buchung")) for v in e.get("zahlung_vorschlaege") or []}
            neu = logik.zahlung_suchen(r, buchungen, vergeben=vergeben - eigene,
                                       abgelehnt=set(e.get("zahlung_abgelehnt") or []), haeufig=haeufig,
                                       fremde_nummern=fremde, dok_id=eid, ohne=schon | eigene, heute=heute)
        if neu:
            e["zahlung_vorschlaege"] = list(e.get("zahlung_vorschlaege") or []) + [
                {**self._vorschlag_eintrag(v["buchung"], v["grund"]), "suche": True} for v in neu]
        e["zahlung_suche"] = {"zeit": _iso(), "bis": bis, "treffer": len(e.get("zahlung_vorschlaege") or []),
                              "neu": len(neu)}
        if e.get("mail"):
            self.mail.speichern()
        return e["zahlung_suche"]

    @staticmethod
    def _vorschlag_eintrag(b: dict[str, Any], grund: str) -> dict[str, Any]:
        """Mögliche Zahlung für die Karte – ab 1.52.0 mit allen Angaben der Buchung und dem Empfänger
        (logik.zahlung_angaben), ohne IBAN und lange Nummern."""
        return logik.zahlung_angaben(b, grund)

    def _zahlung_setzen(self, dok: dict[str, Any], r: dict[str, Any], buchungen: list[dict[str, Any]], *,
                        grund: str, hinweis: str = "", vollstaendig: bool = True, manuell: bool = False,
                        gemeinsam: list[str] | None = None) -> list[dict[str, Any]]:
        """Zahlung am Dokument merken und – wenn vollständig – offene Zahlungsaufgaben abhaken. Antwort: Einträge
        für den Dienst belege von peBs Kontoauszüge. gemeinsam (ab 1.79.0): Kennungen der anderen Rechnungen, die
        dieselbe Buchung mitbezahlt hat – der Unterschied zum Rechnungsbetrag ist dann deren Anteil."""
        buchungen = sorted(buchungen, key=lambda b: str(b.get("datum") or ""))
        summe = round(sum(abs(float(b.get("_betrag") or b.get("betrag") or 0)) for b in buchungen), 2)
        erste, letzte = buchungen[0], buchungen[-1]
        differenz = round(summe - float(r["betrag"]), 2) if vollstaendig and not gemeinsam else 0.0
        alt = dok.get("zahlung") if isinstance(dok.get("zahlung"), dict) else {}
        abgehakt = list(alt.get("abgehakt") or [])
        if vollstaendig:
            ein = r.get("richtung") == "ein"
            teile = [f"{'Zugeordnet' if manuell else 'Automatisch'}: {'eingegangen' if ein else 'bezahlt'} am "
                     f"{logik.datum_de(str(letzte.get('datum')))} – {txt(erste.get('gegenpartei'), 60) or 'Buchung'}, "
                     f"{logik.euro_text(summe)}"]
            if d := logik.differenz_text(differenz, r.get("richtung") or "aus"):
                teile.append(f"({d})")
            if gemeinsam:
                teile.append(f"({logik.gemeinsam_text({'gemeinsam': gemeinsam, 'richtung': r.get('richtung')})})")
            notiz = " ".join(teile) + " (peBs Kontoauszüge)"
            for aufgabe_id in r.get("aufgaben") or []:
                erg = self.aufgabe_aendern({"id": dok["id"], "aufgabe": aufgabe_id, "status": "erledigt",
                                            "notiz": notiz})
                if erg.get("ok") and aufgabe_id not in abgehakt:
                    abgehakt.append(aufgabe_id)
        dok["zahlung"] = {
            "buchung": str(erste.get("id")), "buchungen": [str(b.get("id")) for b in buchungen],
            "datum": letzte.get("datum"), "erste": erste.get("datum"), "betrag": summe, "rechnung": r["betrag"],
            "differenz": differenz, "richtung": r.get("richtung") or "aus",
            "gegenpartei": txt(erste.get("gegenpartei"), 80) or "Buchung", "konto": txt(erste.get("konto"), 60),
            "grund": txt(grund, 200), "hinweis": txt(hinweis, 300), "automatisch": not manuell, "manuell": manuell,
            "vollstaendig": vollstaendig, "zeit": _iso(), "abgehakt": abgehakt, "beleg": False,
            "im_kontoauszug": False, **({"gemeinsam": list(gemeinsam)} if gemeinsam else {}),
        }
        dok.pop("zahlung_vorschlaege", None)
        if vollstaendig:  # bezahlt: alles dazu als erledigt ablegen (ab 1.42.0)
            self._zahlung_archivieren(dok, "bestaetigt" if manuell else "gefunden")
        if dok.get("mail"):  # Mails: keine Tags in Paperless; Beleg an der Buchung ab 1.90.0
            self.mail.speichern()
            if not self.hass.services.has_service(KONTOAUSZUEGE_DOMAIN, "belege"):
                return []
        else:
            self._tags_abgleichen_planen(dok["id"])
        return self._beleg_eintraege(dok, r, buchungen)

    def _beleg_eintraege(self, dok: dict[str, Any], r: dict[str, Any], buchungen: list[dict[str, Any]]
                         ) -> list[dict[str, Any]]:
        """Für peBs Kontoauszüge: die Rechnung an jede ihrer Buchungen hängen (Titel, Art, Datum, Betrag, Hinweis)."""
        aus = dok.get("auswertung") or {}
        z = dok.get("zahlung") or {}
        if z.get("vollstaendig", True) is False:
            hinweis = f"Teilzahlung – bisher {logik.euro_text(z.get('betrag'))} von {logik.euro_text(r['betrag'])}"
        else:
            hinweis = logik.differenz_text(z.get("differenz"), r.get("richtung") or "aus") or logik.gemeinsam_text(z)
            if len(buchungen) > 1:
                hinweis = f"in {len(buchungen)} Zahlungen" + (f", {hinweis}" if hinweis else "")
        return [{"buchung": str(b.get("id")), "quelle": DOMAIN, "id": dok["id"],
                 "titel": txt(aus.get("titel") or dok.get("betreff") or dok.get("name"), 160),
                 "art": txt(aus.get("art") or "Rechnung", 40) + (" (E-Mail)" if dok.get("mail") else ""),
                 "datum": aus.get("datum") or "", "betrag": r["betrag"], "hinweis": txt(hinweis, 200)}
                for b in buchungen if b.get("id")]

    async def _belege_schreiben(self, eintraege: list[dict[str, Any]], nach_id: dict[str, dict[str, Any]]) -> None:
        """Rechnungen an die Buchungen in peBs Kontoauszüge hängen (Dienst belege, ab 1.11.0); ältere Versionen
        bekommen wie bisher eine Notiz an der Buchung."""
        if not eintraege:
            return
        dok_ids = {e["id"] for e in eintraege}
        if self.hass.services.has_service(KONTOAUSZUEGE_DOMAIN, "belege"):
            try:
                erg = await self.hass.services.async_call(KONTOAUSZUEGE_DOMAIN, "belege", {"eintraege": eintraege},
                                                          blocking=True, return_response=True)
            except Exception as err:  # noqa: BLE001
                _LOGGER.warning("peBs Assistent: Rechnung nicht an die Buchung gehängt: %s", err)
                return
            fehlend = set((erg or {}).get("fehlend") or []) if isinstance(erg, dict) else set()
            for dok_id in dok_ids:
                if (dok := self._eintrag(dok_id)) and isinstance(dok.get("zahlung"), dict):
                    dok["zahlung"].update(beleg=True, im_kontoauszug=not set(self._zahlung_ids(dok)) <= fehlend)
                    if dok.get("mail"):
                        self.mail.speichern()
            await self._alte_notizen_aufraeumen(eintraege, nach_id)
            return
        if not self.hass.services.has_service(KONTOAUSZUEGE_DOMAIN, "buchung"):
            return
        for e in eintraege:  # peBs Kontoauszüge vor 1.11.0: Notiz an der Buchung
            alt = txt((nach_id.get(e["buchung"]) or {}).get("notiz"), 300)
            if "peBs Assistent" in alt:
                continue
            neu = (f"{alt} · " if alt else "") + f"peBs Assistent: Zahlung zu „{e['titel']}“ (automatisch zugeordnet)"
            try:
                await self.hass.services.async_call(KONTOAUSZUEGE_DOMAIN, "buchung", {"id": e["buchung"],
                                                                                     "notiz": neu[:500]},
                                                    blocking=True)
            except Exception as err:  # noqa: BLE001
                _LOGGER.warning("peBs Assistent: Notiz in peBs Kontoauszüge nicht gesetzt: %s", err)
                continue
            if (dok := self._dok(e["id"])) and isinstance(dok.get("zahlung"), dict):
                dok["zahlung"]["im_kontoauszug"] = True

    async def _alte_notizen_aufraeumen(self, eintraege: list[dict[str, Any]], nach_id: dict[str, dict[str, Any]]
                                       ) -> None:
        """Notizen „peBs Assistent: Zahlung zu …“ (bis 1.14) entfernen – die Rechnung steht jetzt als Beleg da."""
        for e in eintraege:
            notiz = str((nach_id.get(e["buchung"]) or {}).get("notiz") or "")
            if "peBs Assistent: Zahlung zu" not in notiz:
                continue
            rest = " · ".join(t for t in re.split(r"\s·\s", notiz) if not t.startswith("peBs Assistent: Zahlung zu"))
            try:
                await self.hass.services.async_call(KONTOAUSZUEGE_DOMAIN, "buchung",
                                                    {"id": e["buchung"], "notiz": rest.strip() or None}, blocking=True)
            except Exception as err:  # noqa: BLE001
                _LOGGER.debug("peBs Assistent: alte Notiz nicht entfernt: %s", err)

    async def _mail_belege_pruefen(self, gueltig: set[str]) -> None:
        """Ab 1.90.0: Zählt eine Mail nicht mehr als Rechnung (ein Dokument hat sie übernommen, Spam), nimmt der Abgleich
        ihren Beleg von der Buchung – die gehört dann dem Dokument."""
        for m in self.mail.aelteste_zuerst():
            z = m.get("zahlung")
            if m["id"] not in gueltig and isinstance(z, dict) and z.get("beleg"):
                await self._belege_loesen(m["id"])
                z["beleg"] = False

    def zahlung_offen(self, e: dict[str, Any]) -> bool:
        """Ab 1.90.0: Rechnung, deren Zahlung noch nicht gefunden ist – bleibt über die Aufbewahrung hinaus in der Liste,
        damit weiter gesucht wird. Bestätigtes, bar Bezahltes und Doppel nicht."""
        st = self.zahlung_status(e, dt_util.now().date(), str(self.daten.get("abgleich", {}).get("bis") or ""))
        return bool(st) and (bool(st.get("ohne_buchung")) or st["stand"] in (
            "vorschlag", "fehlt", "markiert", "erwartet", "offen", "ueberfaellig", "teilweise"))

    async def _belege_loesen(self, dok_id: str) -> None:
        if not self.hass.services.has_service(KONTOAUSZUEGE_DOMAIN, "belege"):
            return
        try:
            await self.hass.services.async_call(KONTOAUSZUEGE_DOMAIN, "belege", {"eintraege": [
                {"quelle": DOMAIN, "id": dok_id, "entfernen": True}]}, blocking=True, return_response=True)
        except Exception as err:  # noqa: BLE001
            _LOGGER.warning("peBs Assistent: Rechnung nicht von der Buchung gelöst: %s", err)

    async def _zahlung_dienst(self, daten: dict[str, Any]) -> dict[str, Any]:
        """Karte (und peBs Kontoauszüge): mögliche Zahlung bestätigen (zuordnen), verwerfen (ablehnen), eine
        Zuordnung lösen oder jetzt abgleichen (pruefen). Ab 1.42.0 (Reiter Zahlungen) auch: von Hand als bezahlt
        markieren (bezahlt; art keine = keine Zahlung nötig; datum = Tag der Überweisung), das zurücknehmen (offen) und
        eine fehlende Buchung als bezahlt bestätigen (bestaetigen) – für Dokumente und Mails. Ab 1.63.0: als doppelt
        aussortieren (doppelt mit von = Kennung der behaltenen Rechnung) und das zurücknehmen (nicht_doppelt). Ab
        1.67.0: für einen Eintrag nochmals suchen (suchen) und ohne gefundene Zahlung als erledigt abschließen
        (erledigt). Ab 1.71.0: bar bezahlt (bezahlt mit art bar), „Doch nicht bar bezahlt“ (nicht_bar, mit zurueck
        wieder bar) und „Rückgängig“ nach „Bar bezahlt“ (bar_zurueck – die Markierung davor kommt zurück)."""
        aktion = str(daten.get("aktion") or "").strip().lower()
        if aktion == "pruefen":
            return await self._zahlungen_abgleichen()
        dok = self._eintrag(daten.get("id"))
        if dok is None:
            return {"ok": False, "fehler": "Unbekannte Kennung (Dokument d… oder Mail m…)."}
        if aktion == "suchen":  # nimmt die Sperre selbst (der ganze Abgleich läuft darunter)
            return await self._zahlung_suchen(dok)
        mail = bool(dok.get("mail"))
        buchung = str(daten.get("buchung") or "").strip()
        async with self._abgleich_sperre:
            if aktion == "zuordnen":
                v = next((x for x in dok.get("zahlung_vorschlaege") or [] if x.get("buchung") == buchung), None)
                r = logik.rechnung_aus_dokument(dok)
                if v is None or r is None:
                    return {"ok": False, "fehler": "Diese Zahlung steht nicht mehr zur Auswahl – bitte neu laden."}
                b = {"id": v["buchung"], "datum": v.get("datum"), "_betrag": v.get("betrag"),
                     "gegenpartei": v.get("gegenpartei"), "konto": v.get("konto")}
                dok["zahlung_abgelehnt"] = [x for x in dok.get("zahlung_abgelehnt") or [] if x != buchung]
                belege = self._zahlung_setzen(dok, r, [b], grund="von dir bestätigt", manuell=True)
                self._speichern(dok)
                await self._belege_schreiben(belege, {})
                self._speichern(dok)
                return {"ok": True, "text": "Zahlung zugeordnet."}
            if aktion == "ablehnen":
                dok["zahlung_vorschlaege"] = [x for x in dok.get("zahlung_vorschlaege") or []
                                              if x.get("buchung") != buchung]
                if not dok["zahlung_vorschlaege"]:
                    dok.pop("zahlung_vorschlaege")
                self._ablehnen(dok, [buchung])
                self._speichern(dok)
                return {"ok": True, "text": "Vorschlag verworfen."}
            if aktion == "loesen":
                z = dok.get("zahlung") if isinstance(dok.get("zahlung"), dict) else None
                if z is None:
                    if buchung:
                        self._ablehnen(dok, [buchung])
                        self._speichern(dok)
                    await self._belege_loesen(dok["id"])  # z. B. aus peBs Kontoauszüge: dort sicher lösen
                    return {"ok": True, "text": "Keine Zuordnung mehr vorhanden."}
                self._ablehnen(dok, self._zahlung_ids(dok))
                for aufgabe in dok.get("aufgaben") or []:  # automatisch abgehakte Aufgaben wieder öffnen
                    if aufgabe.get("id") in (z.get("abgehakt") or []) and aufgabe.get("erledigt") and str(
                            aufgabe.get("notiz") or "").startswith(("Automatisch:", "Zugeordnet:")):
                        aufgabe.update(erledigt=None, status="offen", notiz="")
                dok.pop("zahlung", None)
                if not dok.get("zahlung_hand"):  # von Hand als bezahlt markiert: bleibt abgelegt
                    self._archiv_loesen(dok)
                self._speichern(dok)
                if not mail:
                    self._tags_abgleichen_planen(dok["id"])
                await self._belege_loesen(dok["id"])
                return {"ok": True, "text": "Zuordnung gelöst."}
            if aktion == "bezahlt":
                return self._bezahlt_markieren(dok, daten)
            if aktion == "offen":
                return self._markierung_loesen(dok)
            if aktion == "bestaetigen":
                return self._markierung_bestaetigen(dok)
            if aktion == "erledigt":
                return self._trotzdem_erledigt(dok)
            if aktion == "doppelt":
                return self._doppelt_dienst(dok, daten)
            if aktion == "nicht_doppelt":
                return self._nicht_doppelt(dok)
            if aktion == "nicht_bar":
                return self._nicht_bar(dok, zurueck=wahr(daten.get("zurueck")))
            if aktion == "bar_zurueck":
                return self._bar_zurueck(dok)
        return {"ok": False, "fehler": f"Unbekannte Aktion „{aktion}“ (zuordnen, ablehnen, loesen, pruefen, bezahlt, "
                                       f"offen, bestaetigen, suchen, erledigt, doppelt, nicht_doppelt, nicht_bar, "
                                       f"bar_zurueck)."}

    # ------------------------------------------------------------ Nochmals suchen, trotzdem erledigt (ab 1.67.0)

    async def _zahlung_suchen(self, e: dict[str, Any]) -> dict[str, Any]:
        """„Nochmals suchen“ an einer Zahlung, die noch nicht gefunden ist: zuerst der ganze Abgleich (neue Buchungen,
        sicher Gefundenes wird wie immer zugeordnet und archiviert), dann für diesen Eintrag weiter gefasst
        (_gruendlich_suchen). Treffer stehen als mögliche Zahlung zum Bestätigen da; ohne Treffer bietet die Karte
        „Keine Zahlung gefunden – trotzdem erledigt“ an (zahlung_suche)."""
        if not self._kontoauszuege_da():
            return {"ok": False, "fehler": "peBs Kontoauszüge ist in Home Assistant nicht eingerichtet."}
        if self._vollstaendig(e):
            return {"ok": True, "ergebnis": "bezahlt", "text": "Schon bezahlt – die Zahlung steht in den Kontoauszügen."}
        if self._doppelt(e):
            return {"ok": False, "fehler": "Als doppelt aussortiert – bezahlt wird die andere. „Nicht doppelt“ holt "
                                          "sie zurück."}
        if self._keine_zahlung(e):
            return {"ok": False, "fehler": "Schon als „Keine Zahlung nötig“ erledigt – „Wieder offen“ holt sie zurück."}
        if self._bar(e):  # ab 1.71.0
            return {"ok": False, "fehler": "Bar bezahlt – dafür sucht der Assistent keine Buchung. „Doch nicht bar "
                                          "bezahlt“ bzw. „Wieder offen“ holt sie zurück."}
        if logik.rechnung_aus_dokument(e) is None:
            return {"ok": False, "fehler": "Ohne erkannten Betrag sucht der Assistent nicht – abhaken geht trotzdem."}
        async with self._abgleich_sperre:
            erg = await self._abgleichen(suche=e["id"])
        if not erg.get("ok"):
            return {"ok": False, "fehler": erg.get("fehler") or "Abgleich nicht möglich."}
        bis = f" (Kontoauszüge bis {logik.datum_de(erg['bis'])})" if erg.get("bis") else ""
        z = e.get("zahlung") if isinstance(e.get("zahlung"), dict) else None
        if z and self._vollstaendig(e):
            archiv = e.get("zahlung_archiv") or {}
            abgelegt = " und archiviert" if archiv.get("abgeschlossen") or archiv.get("mail_erledigt") else ""
            return {"ok": True, "ergebnis": "bezahlt",
                    "text": f"Zahlung gefunden: {logik.euro_text(z.get('betrag'))} am "
                            f"{logik.datum_de(str(z.get('datum') or ''))} – bezahlt{abgelegt}."}
        s = erg.get("suche")
        if s is None:
            return {"ok": True, "ergebnis": "keine", "text": (erg.get("text") or "Nichts gefunden") + "."}
        n = len(e.get("zahlung_vorschlaege") or [])
        if n:
            neu = f" ({s['neu']} neu)" if s.get("neu") and s["neu"] < n else ""
            return {"ok": True, "ergebnis": "vorschlag",
                    "text": f"{n} mögliche Zahlung{'en' if n != 1 else ''}{neu} gefunden{bis} – bitte bestätigen oder "
                            f"verwerfen."}
        rest = " – der Rest ist noch offen" if z else ""
        return {"ok": True, "ergebnis": "keine",
                "text": f"Keine passende Zahlung gefunden{bis}{rest}. Ist sie trotzdem erledigt: „Keine Zahlung "
                        f"gefunden – trotzdem erledigt“."}

    def _trotzdem_erledigt(self, e: dict[str, Any]) -> dict[str, Any]:
        """„Keine Zahlung gefunden – trotzdem erledigt“ (nach „Nochmals suchen“): wie „Als bezahlt markieren“ und gleich
        bestätigt – offene Zahlungsaufgaben abgehakt (Marke mit_zahlung, alte Notiz gemerkt), zahlung_hand mit
        bestaetigt und grund „nicht_gefunden“, archiviert. Danach weder „Buchung fehlt“ noch unsichere Vorschläge
        (_ohne_vorschlaege); findet der Abgleich die Buchung später doch sicher, steht sie dabei. „Wieder offen“
        (_markierung_loesen) nimmt alles zurück."""
        if self._vollstaendig(e):
            return {"ok": True, "text": "Schon bezahlt – die Zahlung steht in den Kontoauszügen."}
        if self._doppelt(e):
            return {"ok": False, "fehler": "Als doppelt aussortiert – bezahlt wird die andere. „Nicht doppelt“ holt "
                                          "sie zurück."}
        heute = dt_util.now().date().isoformat()
        jetzt = _iso()
        alt = e.get("zahlung_hand") if isinstance(e.get("zahlung_hand"), dict) else {}
        notizen = dict(alt.get("notizen") or {})
        abgehakt = list(alt.get("aufgaben") or [])
        notiz = f"Keine Zahlung gefunden – von dir am {logik.datum_de(heute)} als erledigt bestätigt"
        for a in logik.zahlungsaufgaben(e, offen=True):
            notizen.setdefault(a["id"], a.get("notiz") or "")
            a.update(erledigt=jetzt, status="erledigt", notiz=notiz, mit_zahlung=True)
            a.pop("mit_mail", None)
            if a["id"] not in abgehakt:
                abgehakt.append(a["id"])
        e["zahlung_hand"] = {"zeit": alt.get("zeit") or jetzt, "datum": alt.get("datum") or heute,
                             "art": "ueberwiesen", "aufgaben": abgehakt, "notizen": notizen, "bestaetigt": heute,
                             "grund": "nicht_gefunden"}
        e.pop("zahlung_vorschlaege", None)  # die Sache ist beendet – keine unsicheren Vorschläge mehr
        self._zahlung_archivieren(e, "hand")
        self._speichern(e)
        if not e.get("mail"):
            self._tags_abgleichen_planen(e["id"])
        archiv = e.get("zahlung_archiv") or {}
        if archiv.get("abgeschlossen") or archiv.get("mail_erledigt"):
            text = "Als erledigt abgehakt und archiviert – ohne Buchung, kein Hinweis mehr."
        elif archiv.get("offen"):
            text = (f"Als erledigt abgehakt – {archiv['offen']} weitere "
                    f"{'Aufgabe bleibt' if archiv['offen'] == 1 else 'Aufgaben bleiben'} offen.")
        else:
            text = "Als erledigt abgehakt – ohne Buchung, kein Hinweis mehr."
        return {"ok": True, "text": text, "archiviert": bool(archiv.get("abgeschlossen") or archiv.get("mail_erledigt"))}

    # ------------------------------------------------------------ Reiter Zahlungen: von Hand bezahlt, archivieren

    def _bezahlt_markieren(self, e: dict[str, Any], daten: dict[str, Any]) -> dict[str, Any]:
        """„Als bezahlt markieren“ (bzw. „Keine Zahlung nötig“ mit art keine, ab 1.71.0 „Bar bezahlt“ mit art bar):
        offene Zahlungsaufgaben abhaken (Marke mit_zahlung, alte Notiz gemerkt), zahlung_hand setzen und alles dazu
        ablegen. Der Abgleich sucht die Buchung weiter – wird sie gefunden, steht es auf „bezahlt“; fehlt sie eine Woche
        später noch, zeigt der Reiter einen Hinweis. Bei bar wird keine Buchung gesucht; eine Markierung davor merkt
        zahlung_hand.vorher für „Rückgängig“ (_bar_zurueck)."""
        if self._vollstaendig(e):
            return {"ok": True, "text": "Schon bezahlt – die Zahlung steht in den Kontoauszügen."}
        if self._doppelt(e):
            return {"ok": False, "fehler": "Als doppelt aussortiert – bezahlt wird die andere. „Nicht doppelt“ holt "
                                          "sie zurück."}
        art = str(daten.get("art") or "ueberwiesen").strip().lower()
        if art not in logik.HAND_ARTEN:
            return {"ok": False, "fehler": "Unbekannte Art (ueberwiesen, keine oder bar)."}
        heute = dt_util.now().date()
        tag = logik.hand_datum(daten.get("datum"), heute)
        jetzt = _iso()
        alt = e.get("zahlung_hand") if isinstance(e.get("zahlung_hand"), dict) else {}
        notizen = dict(alt.get("notizen") or {})
        abgehakt = list(alt.get("aufgaben") or [])
        # ab 1.64.0: älter als die Kontoauszüge – dort wird keine Buchung gesucht
        vor = logik.vor_kontoauszuegen(logik.rechnung_oder_aufgabe(e), self._kontoauszuege_ab())
        if art == "keine":
            notiz = f"Keine Zahlung nötig – von dir am {logik.datum_de(heute.isoformat())} markiert"
        elif art == "bar":
            notiz = f"Bar bezahlt – von dir am {logik.datum_de(heute.isoformat())} markiert"
        else:
            notiz = f"Von dir als bezahlt markiert ({logik.datum_de(tag)})" + (
                "" if vor else " – die Buchung wird in den Kontoauszügen gesucht")
        # ab 1.71.0: die Markierung vor „Bar bezahlt“ für „Rückgängig“ (bei nochmal „Bar bezahlt“ bleibt sie)
        vorher: dict[str, Any] = dict(alt.get("vorher") or {}) if art == "bar" and alt.get("art") == "bar" else {}
        if art == "bar" and alt and alt.get("art") != "bar":
            vorher = {k: alt[k] for k in ("zeit", "datum", "art", "bestaetigt", "grund") if alt.get(k)}
            # schon damit abgehakte Aufgaben tragen jetzt die Notiz von „Bar bezahlt“ (die alte kommt mit zurück)
            for a in e.get("aufgaben") or []:
                if a.get("id") in abgehakt and a.get("erledigt") and a.get("mit_zahlung") and not a.get("geloescht"):
                    vorher.setdefault("notizen", {})[a["id"]] = a.get("notiz") or ""
                    a["notiz"] = notiz
        for a in logik.zahlungsaufgaben(e, offen=True):
            notizen.setdefault(a["id"], a.get("notiz") or "")
            a.update(erledigt=jetzt, status="erledigt", notiz=notiz, mit_zahlung=True)
            a.pop("mit_mail", None)
            if a["id"] not in abgehakt:
                abgehakt.append(a["id"])
        e["zahlung_hand"] = {"zeit": jetzt, "datum": tag, "art": art, "aufgaben": abgehakt, "notizen": notizen,
                             "bestaetigt": "", **({"vorher": vorher} if vorher else {})}
        if art in ("keine", "bar"):  # nichts mehr zu suchen – unsichere Vorschläge braucht es nicht mehr
            e.pop("zahlung_vorschlaege", None)
        self._zahlung_archivieren(e, {"keine": "keine", "bar": "bar"}.get(art, "hand"))
        self._speichern(e)
        if not e.get("mail"):
            self._tags_abgleichen_planen(e["id"])
        if art == "ueberwiesen" and not vor:
            self._abgleich_planen()  # steht die Buchung schon in den Kontoauszügen, gleich finden
        archiv = e.get("zahlung_archiv") or {}
        abgelegt = archiv.get("abgeschlossen") or archiv.get("mail_erledigt")
        text = {"keine": "Keine Zahlung nötig – erledigt", "bar": "Bar bezahlt"}.get(art, "Als bezahlt markiert")
        if abgelegt:
            text += " und archiviert"
        elif archiv.get("offen"):
            text += f" – {archiv['offen']} weitere {'Aufgabe bleibt' if archiv['offen'] == 1 else 'Aufgaben bleiben'} offen"
        if art == "bar":
            text += " – es wird keine Buchung gesucht"
        return {"ok": True, "text": text + ("." if art in ("keine", "bar") or vor else
                                            ". Die Buchung wird in den Kontoauszügen gesucht."),
                "archiviert": bool(abgelegt)}

    def _bar_zurueck(self, e: dict[str, Any]) -> dict[str, Any]:
        """Ab 1.71.0 – „Rückgängig“ gleich nach „Bar bezahlt“: War die Rechnung vorher schon als bezahlt markiert
        (Buchung wird gesucht, Buchung fehlt, bestätigt), kommt genau diese Markierung samt Notizen zurück; sonst wie
        „Wieder offen“ (_markierung_loesen)."""
        h = e.get("zahlung_hand") if isinstance(e.get("zahlung_hand"), dict) else None
        if h is None or h.get("art") != "bar":
            return {"ok": False, "fehler": "Nicht als „Bar bezahlt“ markiert."}
        vorher = h.get("vorher") if isinstance(h.get("vorher"), dict) else None
        if not vorher:
            return self._markierung_loesen(e)
        for a in e.get("aufgaben") or []:
            if a.get("id") in (vorher.get("notizen") or {}):
                a["notiz"] = vorher["notizen"][a["id"]]
        neu = {k: v for k, v in h.items() if k not in ("vorher", "zeit", "datum", "art", "bestaetigt", "grund")}
        neu.update({k: v for k, v in vorher.items() if k != "notizen"})
        neu.setdefault("art", "ueberwiesen")
        neu.setdefault("bestaetigt", "")
        e["zahlung_hand"] = neu
        self._speichern(e)
        if not e.get("mail"):
            self._tags_abgleichen_planen(e["id"])
        if neu["art"] == "ueberwiesen":
            self._abgleich_planen()
        st = self.zahlung_status(e, dt_util.now().date(), str(self.daten.get("abgleich", {}).get("bis") or "")) or {}
        return {"ok": True, "text": f"Zurückgenommen – {st.get('text') or 'wie vorher'}."}

    def _nicht_bar(self, e: dict[str, Any], *, zurueck: bool = False) -> dict[str, Any]:
        """Ab 1.71.0 – „Doch nicht bar bezahlt“: Die Auswertung sagt bar, das stimmt aber nicht. dok["bar_nein"]
        schaltet die Erkennung für diesen Eintrag ab (logik.rechnung_aus_dokument) – danach gilt die Rechnung wie jede
        andere (zu überweisen, Buchung wird gesucht …). Mit zurueck („Rückgängig“) wird wieder erkannt."""
        if zurueck:
            e.pop("bar_nein", None)
            if self._bar(e):  # wieder bar: unsichere Vorschläge aus der Zwischenzeit sind überholt
                e.pop("zahlung_vorschlaege", None)
        else:
            e["bar_nein"] = True
        self._speichern(e)
        self._abgleich_planen()  # nun wieder mit Vorschlägen bzw. ohne – gleich nachziehen
        st = self.zahlung_status(e, dt_util.now().date(), str(self.daten.get("abgleich", {}).get("bis") or "")) or {}
        if zurueck:
            return {"ok": True, "stand": st.get("stand") or "",
                    "text": "Wieder laut Beleg bar bezahlt." if st.get("stand") == "bar" else "Zurückgenommen."}
        return {"ok": True, "stand": st.get("stand") or "",
                "text": f"Nicht bar bezahlt – jetzt: {st.get('text') or 'wie jede andere Rechnung'}."}

    def _markierung_loesen(self, e: dict[str, Any]) -> dict[str, Any]:
        """„Wieder offen“: die Markierung zurücknehmen – die dabei abgehakten Zahlungsaufgaben (ohne Knopf: alle
        abgehakten) öffnen, alte Notizen zurück, Abschluss bzw. „erledigt“ der Mail zurücknehmen."""
        if self._vollstaendig(e):
            return {"ok": False, "fehler": "Die Zahlung steht schon in den Kontoauszügen – zurücknehmen mit "
                                          "„Zuordnung lösen“."}
        if self._doppelt(e):  # ab 1.63.0: bei einem Doppel heißt „Wieder offen“ „Nicht doppelt“
            return self._nicht_doppelt(e)
        h = e.pop("zahlung_hand", None)
        h = h if isinstance(h, dict) else None
        r = logik.rechnung_oder_aufgabe(e) or {}
        wieder = set(h.get("aufgaben") or []) if h else set(r.get("zahlungsaufgaben") or [])
        notizen = (h or {}).get("notizen") or {}
        geoeffnet = 0
        for a in e.get("aufgaben") or []:
            if a.get("id") in wieder and a.get("erledigt") and not a.get("geloescht"):
                a.update(erledigt=None, status="offen")
                if h:
                    a["notiz"] = notizen.get(a["id"], "")
                a.pop("mit_zahlung", None)
                a.pop("mit_mail", None)
                geoeffnet += 1
        self._archiv_loesen(e)
        self._speichern(e)
        if not e.get("mail"):
            self._tags_abgleichen_planen(e["id"])
        if (logik.rechnung_oder_aufgabe(e) or {}).get("art") == "bar":  # ab 1.71.0: laut Beleg weiter bar bezahlt
            return {"ok": True, "text": "Markierung zurückgenommen – laut Beleg bar bezahlt, es wird keine Buchung "
                                        "gesucht. Stimmt das nicht: „Doch nicht bar bezahlt“.", "aufgaben": geoeffnet}
        if logik.vor_kontoauszuegen(r, self._kontoauszuege_ab()):  # ab 1.64.0
            return {"ok": True, "text": "Markierung zurückgenommen – die Rechnung ist älter als die Kontoauszüge und "
                                        "steht wieder unter „Vermutlich erledigt“.", "aufgaben": geoeffnet}
        return {"ok": True, "text": "Wieder offen – steht unter „Zu überweisen“.", "aufgaben": geoeffnet}

    def _markierung_bestaetigen(self, e: dict[str, Any]) -> dict[str, Any]:
        """„Als bezahlt markieren“ bei fehlender Buchung (bis 1.96.0 „Ist bezahlt“; PayPal, von einem anderen Konto …):
        kein Hinweis mehr; abgelegt bleibt es."""
        h = e.get("zahlung_hand") if isinstance(e.get("zahlung_hand"), dict) else None
        if h is None:
            mark = logik.markierung(e, logik.rechnung_oder_aufgabe(e) or {})
            if mark is None:
                return {"ok": False, "fehler": "Nicht als bezahlt markiert – zuerst „Als bezahlt markieren“."}
            h = {"zeit": _iso(), "datum": mark["datum"], "art": "ueberwiesen", "aufgaben": [], "notizen": {}}
            e["zahlung_hand"] = h
        h["bestaetigt"] = dt_util.now().date().isoformat()
        self._zahlung_archivieren(e, "hand")
        self._speichern(e)
        if not e.get("mail"):
            self._tags_abgleichen_planen(e["id"])
        return {"ok": True, "text": "Als bezahlt markiert – der Hinweis „Buchung fehlt“ ist weg."}

    def _zahlung_archivieren(self, e: dict[str, Any], grund: str) -> None:
        """Bezahlt (gefunden, bestätigt oder von Hand): alles dazu als erledigt ablegen. Die Zahlungsaufgaben sind schon
        abgehakt; ist sonst nichts mehr offen, wird das Dokument abgeschlossen und die Mail, aus der es kam, als
        erledigt markiert (bei einer Mail: sie selbst). In Paperless folgt „Bezahlt“ statt „Zu erledigen“. Gemerkt in
        zahlung_archiv – „Wieder offen“ bzw. „Zuordnung lösen“ holen genau das zurück. Nur einmal je Zahlung: wer danach
        selbst wieder öffnet, bleibt dabei."""
        if isinstance(e.get("zahlung_archiv"), dict):
            return
        rest = len(offene_aufgaben(e))
        archiv: dict[str, Any] = {"zeit": _iso(), "grund": grund, "offen": rest, "abgeschlossen": False,
                                  "mail_erledigt": False, "mail": ""}
        if not rest:
            if e.get("mail"):
                if not e.get("erledigt"):
                    self.mail._erledigen(e, False)  # noqa: SLF001 – gleiche Regeln wie der Knopf „Erledigt“
                    archiv["mail_erledigt"] = True
            else:
                if not e.get("abgeschlossen"):
                    e["abgeschlossen"] = _iso()
                    archiv["abgeschlossen"] = True
                m = self.mail.mail((e.get("aus_mail") or {}).get("id"))
                if m is not None and not m.get("erledigt") and not offene_aufgaben(m):
                    self.mail._erledigen(m, False)  # noqa: SLF001
                    archiv["mail"] = m["id"]
                    self.mail.speichern()
        e["zahlung_archiv"] = archiv

    def _archiv_loesen(self, e: dict[str, Any]) -> None:
        """Gegenstück zu _zahlung_archivieren: Abschluss und „erledigt“ zurücknehmen, die es selbst gesetzt hat."""
        archiv = e.pop("zahlung_archiv", None)
        if not isinstance(archiv, dict):
            return
        if archiv.get("abgeschlossen") and e.get("abgeschlossen"):
            e["abgeschlossen"] = ""
        if archiv.get("mail_erledigt") and e.get("mail"):
            e["erledigt"] = None
        if archiv.get("mail") and (m := self.mail.mail(archiv["mail"])) is not None and m.get("erledigt"):
            m["erledigt"] = None
            self.mail.speichern()

    # ------------------------------------------------------------ Doppelte Rechnungen (ab 1.63.0)

    @callback
    def _doppelte_pruefen(self) -> int:
        """Dieselbe Rechnung zweimal (zwei Dokumente oder Dokument und Mail): die zweite wird als doppelt aussortiert
        (logik.doppelte_rechnungen, _doppelt_markieren). Gibt es die behaltene nicht mehr (entfernt, gelöscht), kommt
        das Doppel zurück; ist sie selbst ein Doppel, zeigt es auf die, die bleibt. Läuft am Anfang jedes Abgleichs
        (ohne peBs Kontoauszüge aus _abgleich_planen). Antwort: Zahl der neu aussortierten."""
        alle = [*self.daten["dokumente"].values(), *self.mail.daten["mails"].values()]
        nach_id = {str(e.get("id")): e for e in alle}
        geaendert: set[str] = set()  # „dok“ und/oder „mail“ – was gespeichert werden muss
        for e in alle:
            d = e.get("zahlung_doppelt")
            if not isinstance(d, dict):
                continue
            ziel, kette = nach_id.get(str(d.get("von") or "")), {e["id"]}
            while ziel is not None and self._doppelt(ziel) and ziel["id"] not in kette:
                kette.add(ziel["id"])
                ziel = nach_id.get(str(ziel["zahlung_doppelt"].get("von") or ""))
            if ziel is None or ziel["id"] in kette:  # die behaltene gibt es nicht mehr (oder im Kreis): wieder da
                self._doppelt_aufheben(e, merken=False)
                _LOGGER.info("peBs Assistent: %s ist nicht mehr doppelt – die behaltene Rechnung fehlt", e["id"])
            elif ziel["id"] != d.get("von"):
                d.update(self._doppelt_angaben(ziel), von=ziel["id"])
            else:
                continue
            geaendert.add("mail" if e.get("mail") else "dok")
        heute = dt_util.now().date()
        bis = str(self.daten.get("abgleich", {}).get("bis") or "")
        eintraege = []
        for e in alle:
            if not e.get("auswertung") or e.get("warte_auf_neu") or e.get("frage") or \
                    (e.get("mail") and not self._mail_zahlbar(e)):
                continue
            if (r := logik.rechnung_aus_dokument(e)) is not None:
                # ohne ab (1.64.0): auch Doppel von Rechnungen, die älter als die Kontoauszüge sind, werden erkannt
                eintraege.append((e, r, logik.rechnung_status(e, r, heute, bis)))
        neu = logik.doppelte_rechnungen(eintraege)
        for kennung, info in neu.items():
            e = nach_id[kennung]
            self._doppelt_markieren(e, nach_id[info["von"]], hand=False, grund=info["grund"], speichern=False)
            geaendert.add("mail" if e.get("mail") else "dok")
            _LOGGER.info("peBs Assistent: %s als doppelt zu %s aussortiert (%s)", kennung, info["von"], info["grund"])
        if "dok" in geaendert:
            self._speichern()
        if "mail" in geaendert:
            self.mail.speichern()
        return len(neu)

    @staticmethod
    def _doppelt_angaben(haupt: dict[str, Any]) -> dict[str, Any]:
        """Was ein Doppel von der behaltenen Rechnung für seinen Text braucht (bleibt, auch wenn sie später fehlt)."""
        r = logik.rechnung_oder_aufgabe(haupt) or {}
        return {"titel": txt((haupt.get("auswertung") or {}).get("titel") or haupt.get("betreff") or haupt.get("name"),
                             120),
                "empfaenger": txt((r.get("empfaenger") or [""])[0], 100), "betrag": r.get("betrag"),
                "datum": r.get("datum") or ""}

    def _doppelt_markieren(self, e: dict[str, Any], haupt: dict[str, Any], *, hand: bool, grund: str,
                           speichern: bool = True) -> None:
        """e ist dieselbe Rechnung wie haupt: offene Zahlungsaufgaben – und gleich lautende Aufgaben, die haupt auch hat –
        mit „hat sich erledigt“ abschließen (Marke mit_doppelt, alte Notiz gemerkt), unsichere Vorschläge weg und, ist
        sonst nichts offen, archivieren (_zahlung_archivieren mit grund „doppelt“). Gemerkt in zahlung_doppelt – „Nicht
        doppelt“ (_doppelt_aufheben) holt genau das zurück."""
        jetzt = _iso()
        angaben = self._doppelt_angaben(haupt)
        notiz = f"Doppelt – dieselbe Zahlung wie „{txt(angaben['titel'], 80)}“ (bezahlt wird dort)"
        zahlung = {a["id"] for a in logik.zahlungsaufgaben(e, offen=True)}
        gleich = logik.aufgaben_texte(haupt)
        notizen: dict[str, str] = {}
        zu: list[str] = []
        for a in e.get("aufgaben") or []:
            if a.get("erledigt") or a.get("geloescht"):
                continue
            if a.get("id") in zahlung or logik.aufgaben_texte({"aufgaben": [a]}) & gleich:
                notizen[a["id"]] = a.get("notiz") or ""
                a.update(erledigt=jetzt, status="hat_sich_erledigt", notiz=notiz, mit_doppelt=True)
                a.pop("mit_mail", None)
                zu.append(a["id"])
        e["zahlung_doppelt"] = {"von": haupt["id"], "zeit": jetzt, "hand": hand, "grund": txt(grund, 120),
                                **angaben, "aufgaben": zu, "notizen": notizen}
        if haupt["id"] in (e.get("doppelt_nein") or []):  # von Hand doch doppelt
            e["doppelt_nein"] = [x for x in e["doppelt_nein"] if x != haupt["id"]]
            if not e["doppelt_nein"]:
                e.pop("doppelt_nein")
        e.pop("zahlung_vorschlaege", None)
        self._zahlung_archivieren(e, "doppelt")
        if speichern:
            self._speichern(e)
        if not e.get("mail"):
            self._tags_abgleichen_planen(e["id"])

    def _doppelt_aufheben(self, e: dict[str, Any], *, merken: bool) -> int:
        """Gegenstück zu _doppelt_markieren: die dabei abgeschlossenen Aufgaben wieder öffnen (nur solche, die noch die
        Marke mit_doppelt tragen – von Hand Geändertes bleibt), alte Notizen zurück, das Archivieren zurücknehmen.
        merken (von Hand „Nicht doppelt“): dieses Paar sortiert die Erkennung nie wieder von selbst aus (doppelt_nein).
        Antwort: Zahl der wieder geöffneten Aufgaben."""
        d = e.pop("zahlung_doppelt", None)
        if not isinstance(d, dict):
            return 0
        if merken and d.get("von"):
            e["doppelt_nein"] = [*(x for x in e.get("doppelt_nein") or [] if x != d["von"]),
                                 d["von"]][-logik.DOPPELT_NEIN_MAX:]
        notizen = d.get("notizen") or {}
        wieder = set(d.get("aufgaben") or [])
        geoeffnet = 0
        for a in e.get("aufgaben") or []:
            if a.get("id") in wieder and a.get("mit_doppelt") and a.get("erledigt") and not a.get("geloescht"):
                a.update(erledigt=None, status="offen", notiz=notizen.get(a["id"], ""))
                a.pop("mit_doppelt", None)
                geoeffnet += 1
        if (e.get("zahlung_archiv") or {}).get("grund") == "doppelt":
            self._archiv_loesen(e)
        return geoeffnet

    def _doppelt_dienst(self, e: dict[str, Any], daten: dict[str, Any]) -> dict[str, Any]:
        """Knopf „Doppelt“ im Reiter Zahlungen: e ist dieselbe Rechnung wie von (Kennung d… oder m…) – e wird
        aussortiert, bezahlt wird nur die andere. Ist die andere selbst ein Doppel, gilt die, auf die sie zeigt."""
        haupt = self._eintrag(daten.get("von"))
        if haupt is None or haupt["id"] == e["id"]:
            return {"ok": False, "fehler": "Doppelt zu welcher Zahlung? (von = Kennung d… oder m… einer anderen)"}
        if isinstance(e.get("zahlung"), dict):
            return {"ok": False, "fehler": "Diese Zahlung steht schon in den Kontoauszügen – markiere die andere als "
                                          "doppelt."}
        kette: set[str] = set()
        while self._doppelt(haupt) and haupt["id"] not in kette:
            kette.add(haupt["id"])
            von = str(haupt["zahlung_doppelt"].get("von") or "")
            if von == e["id"]:
                return {"ok": False, "fehler": "Die andere ist schon als Doppel dieser Zahlung aussortiert – dort steht "
                                              "„Nicht doppelt“."}
            if (weiter := self._eintrag(von)) is None:
                break
            haupt = weiter
        if self._doppelt(e):  # war einer anderen zugeordnet
            self._doppelt_aufheben(e, merken=False)
        self._doppelt_markieren(e, haupt, hand=True, grund="von dir als doppelt markiert")
        archiv = e.get("zahlung_archiv") or {}
        abgelegt = (archiv.get("abgeschlossen") or archiv.get("mail_erledigt")) and archiv.get("grund") == "doppelt"
        return {"ok": True, "von": haupt["id"], "archiviert": bool(abgelegt),
                "text": f"Als doppelt aussortiert{' und archiviert' if abgelegt else ''} – bezahlt wird nur die andere."}

    def _nicht_doppelt(self, e: dict[str, Any]) -> dict[str, Any]:
        """„Nicht doppelt“: zurück in die Liste; dieses Paar sortiert die Erkennung nicht wieder aus."""
        if not self._doppelt(e):
            return {"ok": True, "text": "Nicht als doppelt aussortiert."}
        geoeffnet = self._doppelt_aufheben(e, merken=True)
        self._speichern(e)
        if not e.get("mail"):
            self._tags_abgleichen_planen(e["id"])
        self._abgleich_planen()  # jetzt ist es wieder eine eigene Rechnung – vielleicht steht die Zahlung schon da
        st = self.zahlung_status(e, dt_util.now().date(), str(self.daten.get("abgleich", {}).get("bis") or ""))
        wo = "steht wieder unter „Zu überweisen“" if logik.zu_ueberweisen(st) else "steht wieder in der Liste"
        return {"ok": True, "text": f"Nicht doppelt – {wo}.", "aufgaben": geoeffnet}

    @callback
    def _zahlungen_nachziehen(self) -> None:
        """Einmal ab 1.42.0: schon Bezahltes ablegen wie künftig jede Zahlung – Dokumente und Mails mit gefundener
        Zahlung bzw. abgehakten Zahlungsaufgaben, an denen nichts mehr offen ist. Schon Abgeschlossenes bleibt, wie es
        ist."""
        stand = self.daten["zahlungen"]
        if stand.get("archiv_v"):
            return
        heute = dt_util.now().date()
        bis = str(self.daten.get("abgleich", {}).get("bis") or "")
        anzahl = 0
        for e in self._sortiert() + self.mail.aelteste_zuerst():
            if isinstance(e.get("zahlung_archiv"), dict) or offene_aufgaben(e):
                continue
            if e.get("erledigt") if e.get("mail") else e.get("abgeschlossen"):
                continue
            st = self.zahlung_status(e, heute, bis)
            if st and st["stand"] in ("bezahlt", "erledigt", "markiert", "fehlt", "keine"):
                self._zahlung_archivieren(e, "nachgezogen")
                anzahl += 1
        stand.update(archiv_v=1, nachgezogen=anzahl, zeit=_iso())
        self._speichern()
        if anzahl:
            self.mail.speichern()
            _LOGGER.info("peBs Assistent: %s bezahlte Rechnungen archiviert", anzahl)

    def zahlungen_uebersicht(self, *, liste: bool = False) -> dict[str, Any]:
        """Alles, was zu zahlen ist (Reiter Zahlungen, Sensor „Zu überweisen“): Dokumente und Mails mit Rechnung bzw.
        Zahlungsaufgabe – je Stand gezählt; offene (zu überweisen) mit Summe und nächster Fälligkeit."""
        heute = dt_util.now().date()
        bis = str(self.daten.get("abgleich", {}).get("bis") or "")
        staende: dict[str, int] = {}
        offen: list[tuple[dict[str, Any], dict[str, Any]]] = []
        ohne = 0  # ab 1.90.0: Gruppe „Ohne Buchung“
        lastschriften = 0  # ab 1.99.0: Gruppe „Lastschriften & Gutschriften“ (erwartet, nicht schon „Ohne Buchung“)
        for e in list(self.daten["dokumente"].values()) + list(self.mail.daten["mails"].values()):
            st = self.zahlung_status(e, heute, bis)
            if not st:
                continue
            staende[st["stand"]] = staende.get(st["stand"], 0) + 1
            ohne += bool(st.get("ohne_buchung"))
            lastschriften += st["stand"] == "erwartet" and not st.get("ohne_buchung")
            if logik.zu_ueberweisen(st):
                offen.append((e, st))
        offen.sort(key=lambda x: x[1].get("faellig") or "9999-12-31")
        aus: dict[str, Any] = {
            "anzahl": len(offen), "summe": round(sum(logik.offener_betrag(st) for _e, st in offen), 2),
            "ohne_betrag": sum(1 for _e, st in offen if not st.get("betrag")),
            "ueberfaellig": staende.get("ueberfaellig", 0),
            "naechste_faelligkeit": next((st["faellig"] for _e, st in offen if st.get("faellig")), None),
            "zu_bestaetigen": staende.get("vorschlag", 0), "buchung_fehlt": staende.get("fehlt", 0),
            "markiert": staende.get("markiert", 0), "erwartet": staende.get("erwartet", 0), "staende": staende,
            "doppelt": staende.get("doppelt", 0),  # ab 1.63.0: als doppelt aussortiert (zählen nicht mit)
            "ohne_buchung": ohne, "lastschriften": lastschriften,
            "bis": bis or None, "ab": self._kontoauszuege_ab() or None,
            "vermutlich": staende.get("vermutlich", 0),  # ab 1.64.0: älter als die Kontoauszüge
        }
        if liste:
            aus["liste"] = [{"titel": ((e.get("auswertung") or {}).get("titel") or e.get("betreff") or e.get("name")
                                       or ""), "empfaenger": st.get("empfaenger") or "", "betrag": st.get("betrag"),
                             "rest": logik.offener_betrag(st) or None, "faellig": st.get("faellig") or None,
                             "stand": st["stand"], "quelle": "mail" if e.get("mail") else "dokument"}
                            for e, st in offen[:15]]
        return aus

    @staticmethod
    def _ablehnen(dok: dict[str, Any], ids: list[str]) -> None:
        alt = [x for x in dok.get("zahlung_abgelehnt") or [] if x not in ids]
        dok["zahlung_abgelehnt"] = (alt + [i for i in ids if i])[-MAX_ABGELEHNT:]

    def rechnungen_uebersicht(self) -> dict[str, Any]:
        """Zahlen für den Filter „Rechnungen“ in der Karte (ohne abgeschlossene Dokumente, wie die Liste)."""
        heute = dt_util.now().date()
        bis = str(self.daten.get("abgleich", {}).get("bis") or "")
        staende: dict[str, int] = {}
        for dok, r in self._rechnungen():
            if dok.get("abgeschlossen"):
                continue
            if st := logik.rechnung_status(dok, r, heute, bis, self._kontoauszuege_ab()):
                staende[st["stand"]] = staende.get(st["stand"], 0) + 1
        return {"anzahl": sum(staende.values()), **staende}

    # ------------------------------------------------------------ Sofort-Start der geplanten Aufgabe

    def _sofort_ids(self) -> list[str]:
        return [d["id"] for d in self._sortiert() if self._wartet(d) and
                int(d.get("starts") or 0) < MAX_SOFORT_JE_DOKUMENT]

    @callback
    def _sofort_planen(self) -> str:
        """Nach der Sammelpause die geplante Aufgabe starten. Rückgabe: geplant | aus."""
        if not self.start.aktiv or self._stopp:
            return "aus"
        if self._sofort_timer is None:
            self._sofort_timer = async_call_later(self.hass, SOFORT_PAUSE_S, self._sofort_ausloesen)
        return "geplant"

    async def _sofort_ausloesen(self, _jetzt: Any = None) -> None:
        self._sofort_timer = None
        ids = self._sofort_ids()
        fragen = self._auftrag_ids_faellig()
        mails = self.mail.sofort_ids()
        vorher = len(self.daten["sofort"].get("fremd") or {})
        fremd = await self._fremd_offen() if self.start.aktiv else {}
        if (not ids and not fragen and not fremd and not mails) or not self.start.aktiv:
            if len(self.daten["sofort"].get("fremd") or {}) != vorher:
                self._speichern()  # erledigte Start-Bitten anderer Integrationen sind weggefallen
            return
        sofort = self.daten["sofort"]
        jetzt = dt_util.now()
        letzter = _zeit(sofort.get("letzter_start"))
        gemeldet = _zeit(sofort.get("gemeldet"))
        if letzter and (gemeldet is None or gemeldet < letzter) and \
                (jetzt - letzter).total_seconds() < SOFORT_LAEUFT_S:
            sofort["nachstarten"] = True  # ein Lauf ist noch unterwegs – danach noch einmal
            self._speichern()
            return
        starts = logik.starts_stunde(sofort.get("starts"), jetzt)
        if len(starts) >= SOFORT_MAX_STUNDE:
            sofort.update(starts=starts, fehler=f"Schon {len(starts)} Sofort-Starts in der letzten Stunde – die "
                          "Dokumente kommen beim nächsten Lauf dran.", fehler_stand=_iso(jetzt))
            self._speichern()
            return
        zeilen = ["assistent-dokumente ids=" + ",".join(ids[:12])] if ids else []
        if fragen:
            zeilen.append("assistent-auftraege ids=" + ",".join(fragen[:12]))
        if mails:
            zeilen.append(f"assistent-mails anzahl={len(mails)}")
        zeilen += [logik.fremd_zeile(quelle, kennungen) for quelle, kennungen in fremd.items()]
        antwort = await self._routine_feuern("\n".join(zeilen))
        if antwort.get("ok"):
            starts.append(_iso(jetzt))
            sofort.update(starts=starts, letzter_start=_iso(jetzt), session_url=antwort.get("session_url") or "",
                          fehler="", fehler_stand="", letzte_ids=ids[:12] + fragen[:12])
            for quelle in fremd:
                (sofort.get("fremd") or {}).pop(quelle, None)
            for dok_id in ids[:12]:
                if dok := self._dok(dok_id):
                    dok["starts"] = int(dok.get("starts") or 0) + 1
            for kennung in fragen[:12]:
                if (a := self._auftrag_finden(kennung)[0]) is not None:
                    a["starts"] = int(a.get("starts") or 0) + 1
            if mails:
                self.mail.gestartet(mails, jetzt)
                self.mail.speichern()
            _LOGGER.info("peBs Assistent: Aufgabe sofort gestartet für %s",
                         ", ".join(ids[:12] + fragen[:12] + sorted(fremd) + ([f"{len(mails)} Mails"] if mails else [])))
        else:
            sofort.update(starts=starts, fehler=logik.sofort_fehlertext(antwort), fehler_stand=_iso(jetzt))
            _LOGGER.warning("peBs Assistent: Sofort-Start fehlgeschlagen (HTTP %s)", antwort.get("status"))
        self._speichern()

    @callback
    def mail_neu(self) -> None:
        """Neue Mails im Postfach: Sofort-Start, wenn die Einstellung es erlaubt (sonst beim nächsten Lauf)."""
        if self.start.aktiv and self.mail.sofort_ids():
            self._sofort_planen()

    # ------------------------------------------------------------ Start-Bitten anderer peBs-Integrationen

    def _fremd_wartet(self) -> bool:
        return bool(self.daten["sofort"].get("fremd"))

    async def _fremd_offen(self) -> dict[str, list[str]]:
        """Wartende Start-Bitten anderer Integrationen, die noch etwas offen haben. Jede wird vorher gefragt
        (``offene_auftraege`` mit ``nur_anzahl``) – hat ein Lauf ihre Rückfragen inzwischen beantwortet, entfällt der
        Start. Alte Bitten (über zwei Stunden) übernimmt der geplante Lauf."""
        fremd = self.daten["sofort"].get("fremd") or {}
        jetzt = dt_util.now()
        aus: dict[str, list[str]] = {}
        for quelle, eintrag in list(fremd.items()):
            seit = _zeit((eintrag or {}).get("seit"))
            if seit is None or (jetzt - seit).total_seconds() > FREMD_HALTEN_S:
                fremd.pop(quelle, None)
                continue
            if self.hass.services.has_service(quelle, "offene_auftraege"):
                try:
                    stand = await self.hass.services.async_call(quelle, "offene_auftraege", {"nur_anzahl": True},
                                                                blocking=True, return_response=True)
                except Exception as err:  # noqa: BLE001 – im Zweifel trotzdem starten
                    _LOGGER.debug("peBs Assistent: %s.offene_auftraege nicht abfragbar: %s", quelle, err)
                    stand = None
                if isinstance(stand, dict) and int(stand.get("anzahl_offen") or 0) == 0:
                    fremd.pop(quelle, None)
                    continue
            aus[quelle] = list((eintrag or {}).get("ids") or [])
        return aus

    @callback
    def _claude_starten(self, daten: dict[str, Any]) -> dict[str, Any]:
        """Für andere peBs-Integrationen: die Claude-Aufgabe für ihre Rückfragen starten – mit Sammelpause, ohne
        einen laufenden Lauf zu stören (dann direkt danach) und innerhalb der Stundengrenze. Der Token bleibt hier."""
        quelle = logik.quelle_sauber(daten.get("quelle"))
        if not quelle:
            return {"ok": False, "fehler": "quelle: Domain der Integration angeben, z. B. pebs_versicherungen."}
        if not self.start.aktiv:
            return {"ok": True, "start": "aus", "hinweis": "Kein Sofort-Start eingerichtet – die Rückfragen kommen "
                                                           "beim nächsten geplanten Lauf dran.",
                    "naechster_lauf": self.naechster_lauf_iso()}
        fremd = self.daten["sofort"].setdefault("fremd", {})
        eintrag = fremd.setdefault(quelle, {"ids": [], "seit": _iso()})
        eintrag["ids"] = list(dict.fromkeys([*eintrag.get("ids", []), *logik.fremd_ids(daten.get("ids"))]))[-12:]
        self._speichern()
        start = self._sofort_planen()
        status = self.claude_status()
        hinweis = "Die Aufgabe startet direkt nach dem laufenden Lauf." if status["laeuft"] else \
            "Die Aufgabe startet gleich."
        return {"ok": True, "start": start, "laeuft": status["laeuft"], "hinweis": hinweis,
                "naechster_lauf": status["naechster_lauf"]}

    def claude_status(self) -> dict[str, Any]:
        """Für andere peBs-Integrationen: Sofort-Start möglich, geplante Läufe, ob gerade ein Lauf unterwegs ist und
        welche Start-Bitten noch warten – ohne Token und Adresse."""
        s = self.daten["sofort"]
        jetzt = dt_util.now()
        letzter = _zeit(s.get("letzter_start"))
        gemeldet = _zeit(s.get("gemeldet"))
        laeuft = bool(letzter and (gemeldet is None or gemeldet < letzter) and
                      (jetzt - letzter).total_seconds() < SOFORT_LAEUFT_S)
        return {
            "ok": True, "aktiv": self.start.aktiv, "plan": logik.plan_liste(self.opt.get(CONF_PLAN)) or [],
            "naechster_lauf": self.naechster_lauf_iso(), "letzter_start": s.get("letzter_start") or "",
            "gemeldet": s.get("gemeldet") or "", "laeuft": laeuft,
            "geplant": self._sofort_timer is not None or bool(s.get("nachstarten")),
            "wartet": {q: list((e or {}).get("ids") or []) for q, e in (s.get("fremd") or {}).items()},
            "fehler": s.get("fehler") or "", "fehler_stand": s.get("fehler_stand") or "",
            "starts_letzte_stunde": len(logik.starts_stunde(s.get("starts"), jetzt)),
        }

    async def _routine_feuern(self, text: str) -> dict[str, Any]:
        """Geplante Claude-Aufgabe starten (POST …/fire). Antwort ohne Token: ok, status, session_url bzw. meldung."""
        import aiohttp  # noqa: PLC0415

        kopf = {
            "Authorization": f"Bearer {self.start.token}",
            "anthropic-version": ANTHROPIC_VERSION,
            "anthropic-beta": ROUTINE_BETA,
            "Content-Type": "application/json",
            "User-Agent": f"HomeAssistant-peBs-Assistent/{VERSION}",
        }
        try:
            async with async_get_clientsession(self.hass).post(
                self.start.url, data=json.dumps({"text": text}).encode("utf-8"), headers=kopf,
                timeout=aiohttp.ClientTimeout(total=30),
            ) as antwort:
                roh = await antwort.text()
                status = int(antwort.status or 0)
        except TimeoutError:
            return {"ok": False, "status": 0, "meldung": "keine Antwort innerhalb von 30 Sekunden"}
        except Exception as err:  # noqa: BLE001
            return {"ok": False, "status": 0, "meldung": type(err).__name__}
        try:
            daten = json.loads(roh or "{}")
        except ValueError:
            daten = {}
        daten = daten if isinstance(daten, dict) else {}
        if status >= 400 or status == 0:
            fehler = daten.get("error")
            return {"ok": False, "status": status,
                    "meldung": str(fehler.get("message") or "")[:200] if isinstance(fehler, dict) else ""}
        return {"ok": True, "status": status, "session_url": str(daten.get("claude_code_session_url") or "")[:300]}

    async def _sofort_test(self) -> dict[str, Any]:
        if not self.start.aktiv:
            return {"ok": False, "fehler": "Token oder Adresse der geplanten Aufgabe fehlen."}
        antwort = await self._routine_feuern("assistent-test")
        if not antwort.get("ok"):
            return {"ok": False, "fehler": logik.sofort_fehlertext(antwort)}
        self.daten["sofort"].update(letzter_start=_iso(), session_url=antwort.get("session_url") or "", fehler="")
        self._speichern()
        return {"ok": True, "session_url": antwort.get("session_url") or ""}

    def sofort_status(self) -> dict[str, Any]:
        """Stand des Sofort-Starts für Karte und Sensor – ohne Token."""
        s = self.daten["sofort"]
        return {
            "aktiv": self.start.aktiv, "token": bool(self.start.token), "url": bool(self.start.url),
            "token_seit": self.start.gesetzt[:10], "letzter_start": s.get("letzter_start") or "",
            "gemeldet": s.get("gemeldet") or "", "session_url": s.get("session_url") or "",
            "fehler": s.get("fehler") or "", "fehler_stand": s.get("fehler_stand") or "",
            "geplant": self._sofort_timer is not None,
        }

    async def async_start_daten_aendern(self, *, token: str | None = None, url: str | None = None,
                                        token_entfernen: bool = False) -> None:
        neu = self.start.geaendert(token=token, url=url, token_entfernen=token_entfernen)
        if neu == self.start:
            return
        await async_start_daten_schreiben(self.hass, neu)
        if neu.token != self.start.token:
            self.daten["sofort"].update(fehler="", fehler_stand="")
        self.start = neu
        self._speichern()
        if self.start.aktiv and (self._sofort_ids() or self._auftrag_ids_faellig() or self._fremd_wartet()):
            self._sofort_planen()

    def _schluessel_vorbereiten(self) -> dict[str, Any]:
        jetzt = time.time()
        for kennung in [k for k, v in self._schluessel.items() if v["bis"] < jetzt]:
            self._schluessel.pop(kennung, None)
        if len(self._schluessel) > 20:
            self._schluessel.clear()
        kennung, block = logik.neuer_schluessel(SCHLUESSEL_BYTES)
        self._schluessel[kennung] = {"schluessel": block, "bis": jetzt + SCHLUESSEL_S}
        return {"id": kennung, "schluessel": block, "gueltig_s": SCHLUESSEL_S}

    def schluessel_nehmen(self, kennung: Any) -> str | None:
        """Einmalschlüssel (Base64) zu dieser Kennung – nur einmal und nur, solange er gilt (ab 1.57.0 auch für die
        Passwörter von PDFs)."""
        eintrag = self._schluessel.pop(str(kennung or ""), None)
        if eintrag is None or eintrag["bis"] < time.time():
            return None
        return eintrag["schluessel"]

    async def _schluessel_setzen(self, daten: dict[str, Any]) -> dict[str, Any]:
        """Token aus der Karte (Token XOR Einmalschlüssel) und/oder Adresse der Aufgabe übernehmen."""
        url = None
        if str(daten.get("adresse") or "").strip():
            url = logik.routine_eingabe(daten.get("adresse"))
            if not url:
                return {"ok": False, "fehler": "Die Adresse muss so aussehen: https://api.anthropic.com/v1/"
                                               "claude_code/routines/trig_…/fire (oder nur die Kennung trig_…)."}
        token = None
        if daten.get("wert"):
            eintrag = self._schluessel.pop(str(daten.get("id") or ""), None)
            if eintrag is None or eintrag["bis"] < time.time():
                return {"ok": False, "fehler": "Die Eingabe ist abgelaufen – bitte noch einmal speichern."}
            token = logik.token_sauber(logik.entschluesseln(daten.get("wert"), eintrag["schluessel"]))
            if not token:
                return {"ok": False, "fehler": TEXT_TOKEN_FALSCH}
        await self.async_start_daten_aendern(token=token, url=url,
                                             token_entfernen=wahr(daten.get("token_entfernen")))
        return {"ok": True, "sofort": self.sofort_status()}

    # ------------------------------------------------------------ Anzeige (Karte, Sensoren, To-do-Liste)

    def fehler_dokumente(self) -> list[dict[str, Any]]:
        """Ab 1.119.0: welche Dokumente hinter „mit Problem“ stehen und warum (Sensor „In Arbeit“, für „Claude-Aufgaben“)."""
        aus = []
        for d in self.daten["dokumente"].values():
            grund = (d.get("fehler") if d.get("status") == "fehler" else "") or d.get("warnung") or \
                (d.get("ablage") or {}).get("fehler") or ("Fehler" if d.get("status") == "fehler" else "")
            if grund:
                aus.append({"id": d["id"], "paperless_id": d.get("paperless_id"), "titel": txt(
                    (d.get("auswertung") or {}).get("titel") or d.get("titel_eingabe") or d.get("name") or "Dokument", 120), "grund": txt(grund, 300)})
        return aus[:10]

    def zaehler(self) -> dict[str, Any]:
        doks = list(self.daten["dokumente"].values())
        mails = list(self.mail.daten["mails"].values())
        heute = dt_util.now().date()
        alle = [(a, d) for d in doks + mails for a in offene_aufgaben(d)]
        offen = [(a, d) for a, d in alle if not logik.aufgabe_spaeter(a, heute)]  # ohne zurückgestellte (ab 1.61.0)
        auftraege = [a for a, _d in self._auftraege()]
        fristen = sorted(a["bis"] for a, _d in offen if a.get("bis"))
        return {
            "in_arbeit": sum(1 for d in doks if d.get("status") in ("neu", "drive", "paperless")),
            "bei_paperless": sum(1 for d in doks if d.get("status") == "paperless"),
            "wartet": sum(1 for d in doks if d.get("status") == "wartet"),
            "fehler": sum(1 for d in doks if d.get("status") == "fehler" or d.get("warnung")
                          or (d.get("ablage") or {}).get("fehler")),
            "muss": sum(1 for a, _d in offen if a.get("stufe") == "muss"),
            "sollte": sum(1 for a, _d in offen if a.get("stufe") != "muss"),
            "spaeter": len(alle) - len(offen),
            "naechste_frist": fristen[0] if fristen else None,
            "dokumente": len(doks),
            # „Werte lesen“ zählt nicht mit – die Karte zeigt diese Aufträge nicht (sie gehören zur Integration)
            "rueckfragen": sum(1 for a in auftraege
                               if a.get("status") in ("geplant", "faellig", "laeuft") and not a.get("lesen")),
            "werte_lesen": sum(1 for a in auftraege
                               if a.get("status") in ("geplant", "faellig", "laeuft") and a.get("lesen")),
            "antworten_neu": sum(1 for a in auftraege
                                 if a.get("status") == "beantwortet" and not a.get("gelesen")),
            "fragen": len(self.daten["fragen"]),
            # ab 1.95.0: alles, was in ein Claude-Feld eingegeben wurde, zählt orange, bis die Antwort gesehen ist
            **self._claude_zaehler(auftraege),
            "abgeschlossen": sum(1 for d in doks if d.get("abgeschlossen")),
            "zahlung_vorschlaege": sum(1 for d in doks if d.get("zahlung_vorschlaege") and not d.get("zahlung")
                                       and not d.get("abgeschlossen")),
            **self._rezepte_zaehler(),
            **self.mail.zaehler(),
            "paperless_offen": self.ordnung.offen,  # ab 1.105.0
        }

    def _claude_zaehler(self, auftraege: list[dict[str, Any]]) -> dict[str, Any]:
        """Ab 1.95.0 – Fragen und Wünsche an Claude als orange Zahl. claude_offen: alle (Rückfragen zu Dokumenten und
        Mails, Fragen aus anderen peBs-Karten), solange Claude dran ist oder die Antwort bzw. „nicht beantwortet“
        ungelesen ist (wie „Rückfragen an Claude“ in der Karte). Für peBs Menü-Zahlen je Frage aus einer anderen Karte:
        claude_orte (Dashboard/Tab, an dem gefragt wurde) und claude_schluessel (Schlüssel des Eintrags dort) – ohne
        „nicht beantwortet“, denn das liest nur diese Karte als gelesen (die anderen lesen nur Antworten). Ab 1.97.0
        claude_reiter: je Integration (herkunft) und Reiter ihrer Karte – für die Zahl am Reiter in der Karte selbst."""
        grenze = _iso(dt_util.now() - timedelta(days=30))  # wie _rueckfragen in der Karte
        orte: dict[str, int] = {}
        schluessel: dict[str, int] = {}
        reiter: dict[str, dict[str, int]] = {}
        for f in self._fragen():
            n = sum(1 for a in f.get("auftraege") or [] if logik.rueckfrage_zaehlt(a, fehler=False))
            if not n:
                continue
            if o := logik.ort_schluessel(f.get("pfad")):
                orte[o] = orte.get(o, 0) + n
            if k := str(f.get("schluessel") or ""):
                schluessel[k] = schluessel.get(k, 0) + n
            # ab 1.97.0: je Integration und Reiter der Karte ("" = ohne Reiter bzw. vor 1.97.0 gefragt)
            je = reiter.setdefault(str(f.get("herkunft") or ""), {})
            r = str(f.get("reiter") or "")
            je[r] = je.get(r, 0) + n
        return {"claude_offen": sum(1 for a in auftraege if logik.rueckfrage_zaehlt(a, grenze)),
                "claude_orte": orte, "claude_schluessel": schluessel, "claude_reiter": reiter}

    def _rezepte_zaehler(self) -> dict[str, Any]:
        """Offene Rezepte, davon bald (höchstens 7 Tage) und abgelaufene, und der nächste Ablauf."""
        heute = dt_util.now().date()
        offen = [RL.rezept_anzeige(r, heute) for r in self.daten["rezepte"].values() if r.get("status") != "eingeloest"]
        fristen = sorted(r["einloesbar_bis"] for r in offen if r.get("einloesbar_bis") and r["stand"] != "abgelaufen")
        return {
            "rezepte_offen": len(offen),
            "rezepte_bald": sum(1 for r in offen if r["stand"] == "bald"),
            "rezepte_abgelaufen": sum(1 for r in offen if r["stand"] == "abgelaufen"),
            "rezepte_naechster_ablauf": fristen[0] if fristen else None,
        }

    def _paperless_reihe(self) -> dict[str, int]:
        """Je Datei bei Paperless: wie viele eigene Dateien vor ihr an der Reihe sind (Paperless arbeitet sie in der
        Reihenfolge des Sendens ab; Dateien aus anderen Quellen kommen eventuell noch dazu)."""
        offen = []
        for d in self.daten["dokumente"].values():
            s = (d.get("schritte") or {}).get("paperless") or {}
            if d.get("status") == "paperless" and s.get("stand") in ("wartet", "liest"):
                offen.append((str(s.get("gesendet") or ""), d["id"]))
        return {dok_id: platz for platz, (_gesendet, dok_id) in enumerate(sorted(offen))}

    def aufgaben_liste(self) -> list[dict[str, Any]]:
        """Alle nicht ausgeblendeten Aufgaben mit dem zugehörigen Dokument bzw. der Mail (für die To-do-Liste)."""
        aus = []
        for dok in self._sortiert() + self.mail.aelteste_zuerst():
            if not dok.get("aufgaben"):
                continue
            a_dok = dok.get("auswertung") or {}
            vergleich = "\n".join(v["zeile"] for v in logik.vergleich_anzeige(a_dok.get("vergleich")))
            for a in dok.get("aufgaben") or []:
                if a.get("geloescht"):
                    continue
                aus.append({**a, "status": logik.aufgabe_status(a), "dok": dok["id"],
                            "dok_titel": ("✉ " if dok.get("mail") else "") + (a_dok.get("titel") or dok["name"]),
                            "dok_absender": a_dok.get("absender") or "",
                            "dok_zusammenfassung": a_dok.get("zusammenfassung") or "",
                            "dok_vergleich": vergleich})
        return aus

    # ------------------------------------------------------------ Ansicht je Benutzer (Karte, ab 1.43.0)

    def anzeige_fuer(self, benutzer: str | None) -> dict[str, Any]:
        """Wie „Zu tun“ für diesen Benutzer aussieht: Standardansicht (frist | eingang) und bis zu welchem Eingang er
        die Liste zuletzt angesehen hat (gesehen; leer = noch nie – die Karte nimmt dann die letzten 24 Stunden)."""
        a = self.daten["anzeige"].get(str(benutzer or "")) or {}
        return {"zu_tun": a.get("zu_tun") if a.get("zu_tun") in ZU_TUN_ANSICHTEN else ZU_TUN_ANSICHTEN[0],
                "gesehen": a.get("gesehen") or None}

    @callback
    def anzeige_setzen(self, benutzer: str | None, *, zu_tun: Any = None, gesehen: Any = None) -> dict[str, Any]:
        """Standardansicht merken bzw. „Zu tun“ bis zu diesem Eingang als angesehen merken. gesehen rückt nur vor und
        nie über jetzt hinaus. Ohne Benachrichtigung der Karten (keine neuen Daten) – nur gespeichert."""
        schluessel = str(benutzer or "")
        a = dict(self.daten["anzeige"].get(schluessel) or {})
        if zu_tun is not None:
            if zu_tun not in ZU_TUN_ANSICHTEN:
                return {"ok": False, "fehler": f"Ansicht: {' oder '.join(ZU_TUN_ANSICHTEN)}."}
            a["zu_tun"] = zu_tun
        if gesehen is not None:
            t = _zeit(gesehen)
            if t is None:
                return {"ok": False, "fehler": "gesehen: Zeitpunkt im ISO-Format."}
            jetzt = dt_util.now()
            t = min(t, jetzt).astimezone(jetzt.tzinfo)
            bisher = _zeit(a.get("gesehen"))
            if bisher is None or t > bisher:
                a["gesehen"] = _iso(t)
        if a != (self.daten["anzeige"].get(schluessel) or {}):
            self.daten["anzeige"][schluessel] = a
            self._store.async_delay_save(lambda: self.daten, 2)
        return {"ok": True, **self.anzeige_fuer(schluessel)}

    async def ergebnis_geteilt(self) -> dict[str, Any]:
        """Alles für die Karte, in Stücken gerechnet (ab 1.104.1). Nach jeder Änderung laden alle offenen Karten auf
        allen Geräten gleichzeitig neu – sie teilen sich eine Rechnung, solange sich dazwischen nichts geändert hat.
        Nur lesen: Mehrere Aufrufer bekommen dasselbe Ergebnis."""
        if (lauf := self._ergebnis_lauf) is None:
            lauf = self._ergebnis_lauf = self.entry.async_create_background_task(
                self.hass, self._ergebnis_rechnen(), "peBs Assistent: Anzeige")

            @callback
            def fertig() -> None:
                """Fertig oder überholt (es hat sich etwas geändert): Der Nächste rechnet neu."""
                if self._ergebnis_lauf is lauf:
                    self._ergebnis_lauf = None

            abmelden = async_dispatcher_connect(self.hass, SIGNAL_NEU, fertig)
            lauf.add_done_callback(lambda _lauf: (abmelden(), fertig()))
        try:
            # shield: Geht ein Gerät offline, rechnet es für die anderen weiter
            return await asyncio.shield(lauf)
        except asyncio.CancelledError:
            if lauf.cancelled():  # die Integration wird gerade neu geladen
                raise HomeAssistantError("peBs Assistent wird gerade neu geladen.") from None
            raise

    async def _ergebnis_rechnen(self) -> dict[str, Any]:
        await self.zahlungen_vorrechnen()
        luft, rahmen, doks = _Luft(), self._anzeige_rahmen(), []
        for dok in self._anzeige_reihe():
            if dok["id"] in self.daten["dokumente"]:  # während der Pausen entfernt?
                doks.append(self._dok_anzeige(dok, *rahmen))
            await luft.holen()
        teile = {}
        for name, rechnen in self._anzeige_teile(rahmen[1]).items():
            await asyncio.sleep(0)
            teile[name] = rechnen()
        await asyncio.sleep(0)
        return self.ergebnis(doks, teile)

    def _anzeige_teile(self, heute: date) -> dict[str, Callable[[], Any]]:
        """Was über alle Dokumente und Mails rechnet – einzeln, damit dazwischen Luft ist."""
        return {"mails": self.mail.fuer_zu_tun, "rechnungen": self.rechnungen_uebersicht,
                "zahlungen": self.zahlungen_uebersicht, "zaehler": self.zaehler,
                "steuer": lambda: self.steuer_anzeige(heute)}  # steuer ab 1.66.0: Reiter „Steuer“

    def _anzeige_rahmen(self) -> tuple[str, date, dict[str, int], str]:
        zugang = paperless_zugang(self.hass, self.opt.get(CONF_PAPERLESS) or None)
        return ((zugang or {}).get("url") or "", dt_util.now().date(), self._paperless_reihe(),
                str(self.daten.get("abgleich", {}).get("bis") or ""))

    def _anzeige_reihe(self) -> list[dict[str, Any]]:
        return sorted(self.daten["dokumente"].values(), key=lambda d: d.get("hochgeladen") or "", reverse=True)

    def _dok_anzeige(self, dok: dict[str, Any], pl_url: str, heute: date, reihe: dict[str, int],
                     bis: str) -> dict[str, Any]:
        """Ein Dokument, wie es die Karte bekommt."""
        eintrag = {k: v for k, v in dok.items() if k not in ("lokal", "schritte", "aufgaben", "sha256")}
        eintrag["aufgaben"] = self.aufgaben_gelernt(
            dok, [{**a, "status": logik.aufgabe_status(a)} for a in dok.get("aufgaben") or []])
        ek = (dok.get("auswertung") or {}).get("einkauf")
        if isinstance(ek, dict):  # Kassenbon (ab 1.51.0): die Positionen zeigt peBs Einkäufe – hier nur kurz
            eintrag["auswertung"] = {**dok["auswertung"], "einkauf": {
                "haendler": ek.get("haendler") or "", "summe": ek.get("summe"),
                "anzahl": sum(1 for p in ek.get("positionen") or [] if (p.get("typ") or "ware") == "ware")}}
        lab = (dok.get("auswertung") or {}).get("labor")
        if isinstance(lab, dict):  # Laborbefund (ab 1.74.0): die Werte zeigt peBs Laborwerte – hier nur kurz
            eintrag["auswertung"] = {**(eintrag.get("auswertung") or dok["auswertung"]), "labor": {
                "labor": lab.get("labor") or "", "datum": lab.get("datum") or "",
                "anzahl": len(lab.get("werte") or [])}}
        s = dok.get("schritte") or {}
        pl_stand = (s.get("paperless") or {}).get("stand") if dok.get("status") == "paperless" else ""
        if dok.get("warte_auf_neu") and dok.get("status") == "wartet":
            status_text = "Wird neu ausgewertet"
        elif dok.get("status") == "paperless":
            status_text = logik.paperless_status_text(pl_stand, reihe.get(dok["id"], 0))
        else:
            status_text = STATUS_TEXT.get(dok.get("status") or "", dok.get("status") or "")
        rechnung = self.zahlung_status(dok, heute, bis)
        eintrag.update(
            status_text=status_text,
            paperless_stand=pl_stand or "",
            vergleich=logik.vergleich_anzeige((dok.get("auswertung") or {}).get("vergleich")),
            handlung=handlung_gesamt(dok),
            frist=naechste_frist(dok),
            frist_tage=logik.tage_bis(naechste_frist(dok), heute),
            paperless_url=f"{pl_url}/documents/{dok['paperless_id']}/details" if pl_url and dok.get(
                "paperless_id") else "",
            drive_ok=bool((s.get("drive") or {}).get("ok")),
            drive_aus=bool((s.get("drive") or {}).get("aus")),
            paperless_ok=bool((s.get("paperless") or {}).get("ok")),
            im_import=bool(dok.get("drive_pfad")) and ist_unter(dok.get("drive_pfad") or "", self.import_ordner),
            rechnung=rechnung,
            person=logik.person_von(dok),
            steuer=self._steuer_eintrag(dok, heute),  # ab 1.66.0: Steuer-Eintrag mit Steuerjahr (None: ungeprüft)
            # ab 1.65.0: "" = kommt bei „Alle mit „nichts zu tun“ abschließen“ mit, sonst der Grund (None: trägt
            # nicht „nichts zu tun“ oder ist schon abgeschlossen)
            nichts_grund=self._nichts_grund(dok, heute, bis, rechnung),
        )
        eintrag.pop("zahlung_abgelehnt", None)
        if isinstance(dok.get("pdf_schutz"), dict):
            eintrag["pdf_schutz"] = {k: v for k, v in dok["pdf_schutz"].items() if k != "sha256_vorher"}
        return eintrag

    def ergebnis(self, doks: list[dict[str, Any]] | None = None, teile: dict[str, Any] | None = None) -> dict[str, Any]:
        """Alles für die Karte (doks, teile: schon gerechnet von _ergebnis_rechnen)."""
        zugang = paperless_zugang(self.hass, self.opt.get(CONF_PAPERLESS) or None)
        pl_url = (zugang or {}).get("url") or ""
        heute = dt_util.now().date()
        if doks is None:
            rahmen = self._anzeige_rahmen()
            doks = [self._dok_anzeige(dok, *rahmen) for dok in self._anzeige_reihe()]
        if teile is None:
            teile = {name: rechnen() for name, rechnen in self._anzeige_teile(heute).items()}
        return {
            "version": VERSION,
            "einstellungen": {
                "einsortieren": self.einsortieren,
                "umbenennen": bool(self.opt.get(CONF_UMBENENNEN)),
                "import_ordner": self.import_ordner,
                "ablage_wurzel": self.ablage_wurzel,
                "plan": logik.plan_liste(self.opt.get(CONF_PLAN)) or [],
                "naechster_lauf": self.naechster_lauf_iso(),
                "auftrag_uhrzeiten": AUFTRAG_UHRZEITEN,
                "auftrag_stunden": list(AUFTRAG_STUNDEN),
                "kontoauszuege": self._kontoauszuege_da(),
                "paperless_url": pl_url,
                "paperless": bool(zugang),
                "webdav": self.opt.get(CONF_WEBDAV) != KEIN and webdav_zugang(
                    self.hass, self.opt.get(CONF_WEBDAV) or None) is not None,
                "import_tag": self.opt.get(CONF_IMPORT_TAG) or "",
                "erledigen_tag": self.opt.get(CONF_ERLEDIGEN_TAG) or "",
                "bezahlt_tag": self.opt.get(CONF_BEZAHLT_TAG) or "",
                "hochladen_url": HOCHLADEN_URL,
                "mail_aufbewahren_tage": list(MAIL_AUFBEWAHREN_TAGE),
                "rezepte_teilen": bool(self.opt.get(CONF_REZEPTE_TEILEN)),
                "alte_abschliessen": wahr(self.opt.get(CONF_ALTE_ABSCHLIESSEN, True)),
                "alt_tage": ALT_TAGE,
                "textebene": wahr(self.opt.get(CONF_TEXTEBENE, True)),
                "haushalt": self._haushalt(),
                # ab 1.70.0: Einstellungen › Haushalt – Geburtsdaten (Name → JJJJ-MM-TT) und das Alter daraus
                "geburtsdaten": self._geburtsdaten(),
                "personen": self._personen(),
            },
            "rezepte": self.rezepte_anzeige(),
            "pdf_passwoerter": self.schutz.anzeige(),
            "rezepte_geteilt": list(self.daten["rezepte_stand"].get("geteilt") or []),
            "postfach": self.mail.status(),
            "beobachten": self.post.status(),
            "paperless_eingang": self.pl_eingang.status(),
            "dubletten": self.dubletten.anzeige(pl_url),
            "altbestand": self.altbestand.status(),
            "termine": self.termine.status(),
            "ziele": self.post.ziele_status(),
            "sofort": self.sofort_status(),
            "lauf": self.daten["lauf"],
            "abgleich": self.daten["abgleich"],
            **teile,
            "dokumente": doks,
            "fragen": [self._frage_anzeige(f) for f in reversed(self._fragen())],
            "verbund": self.verbund.uebersicht(),  # ab 1.69.0: Zentrale (Einstellungen)
        }
