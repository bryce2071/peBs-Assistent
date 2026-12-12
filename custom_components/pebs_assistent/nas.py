"""Synology-NAS über die Integration „Synology DSM“ von Home Assistant (DSM-Web-API).

Adresse und Konto kommen aus dieser Integration – so wie das Postfach den Zugang der IMAP-Integration mitbenutzt. Die
Karte verlinkt damit die Oberfläche der NAS (``adresse``), etwa bei einer Mail, die ein Bericht der NAS ist. Gelesen
wird nur auf Anfrage (Dienst ``nas_berichte``): die Berichtsprofile des Speicher-Analysators. Geschaltet wird nur auf
Knopfdruck (Dienst ``nas_bericht``): E-Mail-Versand aus, Bericht aus bzw. an, Bericht löschen – das Profil geht dabei
unverändert bis auf diesen einen Punkt an die NAS zurück, danach wird nachgelesen, ob sie es übernommen hat. Der
Speicher-Analysator ist nur für Administratoren – ist das Konto der Integration keins, meldet DSM Fehler 105 und die
Antwort sagt das. Aufgerufen wird per POST an ``/webapi/entry.cgi``, damit das Passwort nicht in einer Adresse steht;
die Schnittstelle erwartet JSON-Werte (requestFormat JSON).
"""

from __future__ import annotations

import json
import re
from typing import Any

from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .logik import txt

DOMAIN_DSM = "synology_dsm"
BERICHT_APIS = ("SYNO.Core.Report", "SYNO.Core.Report.Config")
FEHLER = {
    100: "unbekannter Fehler", 101: "eine Angabe fehlt", 102: "diese Schnittstelle gibt es auf der NAS nicht",
    103: "diese Methode gibt es nicht", 104: "diese Version wird nicht unterstützt",
    105: "keine Berechtigung – das Konto der Synology-Integration ist kein Administrator",
    106: "Sitzung abgelaufen", 107: "Sitzung unterbrochen", 119: "Sitzung ungültig",
    400: "Benutzername oder Passwort falsch", 401: "Konto deaktiviert", 402: "keine Berechtigung",
    403: "Bestätigungscode der Zwei-Faktor-Anmeldung nötig", 404: "Zwei-Faktor-Anmeldung fehlgeschlagen",
    406: "Zwei-Faktor-Anmeldung ist vorgeschrieben", 407: "zu viele Fehlversuche – Adresse gesperrt",
    408: "Passwort abgelaufen", 409: "Passwort abgelaufen", 410: "Passwort muss geändert werden",
}


# Felder eines Berichtsprofils, die die NAS selbst führt – sie gehen beim Ändern nicht zurück
NUR_LESEN = ("status", "link", "is_analyzer_ready", "is_confirm_duplicate_running")
BERICHT_AKTIONEN = {"mail_aus": "E-Mail-Versand ausgeschaltet", "aus": "Bericht ausgeschaltet",
                    "an": "Bericht wieder eingeschaltet", "loeschen": "Bericht gelöscht"}
PARAMETER_FEHLER = (101, 114, 120)  # Angabe fehlt bzw. falsches Format


class NasFehler(Exception):
    """Die NAS ist nicht eingerichtet, nicht erreichbar oder lehnt ab (Text für die Karte)."""

    def __init__(self, text: str, code: int = 0) -> None:
        super().__init__(text)
        self.code = code


def _mails(b: dict[str, Any]) -> list[str]:
    roh = b.get("mail")
    werte = roh if isinstance(roh, list) else ([roh] if roh else [])
    return [str(x) for x in werte if str(x).strip()]


def bericht_kurz(b: dict[str, Any]) -> dict[str, Any]:
    """Für die Karte: Kennung, Name, an/aus, Zeitplan als Text und die Empfänger der Mail."""
    name = str(b.get("profile_name") or b.get("id") or "")
    an = bool(b.get("enable_schedule"))
    try:
        uhr = f"{int(b.get('hour') or 0):02d}:{int(b.get('minute') or 0):02d}"
    except (TypeError, ValueError):
        uhr = ""
    tage = str(b.get("week_day") or "")
    if not an:
        zeitplan = "ausgeschaltet"
    elif tage == "1111111":
        zeitplan = f"täglich um {uhr}" if uhr else "täglich"
    elif tage and set(tage) <= {"0", "1"}:
        zeitplan = f"an {tage.count('1')} Tagen je Woche" + (f" um {uhr}" if uhr else "")
    else:
        zeitplan = f"geplant um {uhr}" if uhr else "geplant"
    return {"id": str(b.get("id") or name), "name": name, "an": an, "zeitplan": zeitplan, "mail": _mails(b)}


def _woerter(s: str) -> set[str]:
    return {w for w in re.split(r"[^\w]+", str(s or "").lower()) if len(w) > 2}


def bericht_finden(berichte: list[dict[str, Any]], name: str) -> str:
    """Kennung des Berichts, der zum Namen aus der Mail passt: gleicher Name, einer im anderen enthalten, sonst die
    meisten gemeinsamen Wörter (mindestens die Hälfte); gibt es nur einen Bericht, dieser. Sonst leer."""
    kurz = [bericht_kurz(b) for b in berichte]
    ziel = " ".join(str(name or "").lower().split())
    if ziel:
        for b in kurz:
            if " ".join(b["name"].lower().split()) == ziel:
                return b["id"]
        enthalten = [b for b in kurz if b["name"] and (b["name"].lower() in ziel or ziel in b["name"].lower())]
        if len(enthalten) == 1:
            return enthalten[0]["id"]
        w = _woerter(ziel)
        bester, wert = "", 0.0
        for b in kurz:
            wb = _woerter(b["name"])
            gemeinsam = len(w & wb) / max(1, min(len(w), len(wb))) if w and wb else 0.0
            if gemeinsam > wert:
                bester, wert = b["id"], gemeinsam
        if wert >= 0.5:
            return bester
    return kurz[0]["id"] if len(kurz) == 1 else ""


class Nas:
    """Zugang zur NAS mit dem Konto der Synology-Integration."""

    def __init__(self, hass: Any) -> None:
        self.hass = hass

    def eintrag(self) -> Any:
        eintraege = self.hass.config_entries.async_entries(DOMAIN_DSM)
        return eintraege[0] if eintraege else None

    def da(self) -> bool:
        return bool(self.adresse())

    def _daten(self) -> dict[str, Any]:
        e = self.eintrag()
        return dict((e.data if e else None) or {})

    def adresse(self) -> str:
        """Oberfläche der NAS (DSM), z. B. https://192.168.1.10:5001/ – leer ohne Synology-Integration."""
        d = self._daten()
        host = str(d.get("host") or "").strip()
        if not host:
            return ""
        ssl = bool(d.get("ssl", True))
        try:
            port = int(d.get("port") or (5001 if ssl else 5000))
        except (TypeError, ValueError):
            port = 5001 if ssl else 5000
        if ":" in host and not host.startswith("["):  # IPv6
            host = f"[{host}]"
        return f"{'https' if ssl else 'http'}://{host}:{port}/"

    async def _senden(self, params: dict[str, str]) -> Any:
        """Ein Aufruf der DSM-Web-API; Antwort als JSON."""
        import aiohttp  # noqa: PLC0415

        basis = self.adresse()
        if not basis:
            raise NasFehler("Die Synology-Integration ist in Home Assistant nicht eingerichtet.")
        sitzung = async_get_clientsession(self.hass, verify_ssl=bool(self._daten().get("verify_ssl", False)))
        try:
            async with sitzung.post(basis + "webapi/entry.cgi", data=params,
                                    timeout=aiohttp.ClientTimeout(total=20)) as antwort:
                if antwort.status != 200:
                    raise NasFehler(f"Die NAS antwortet mit HTTP {antwort.status}.")
                return await antwort.json(content_type=None)
        except NasFehler:
            raise
        except Exception as err:  # noqa: BLE001 – aiohttp.ClientError, Zeitüberschreitung, kein JSON
            raise NasFehler(f"NAS nicht erreichbar: {txt(err, 120) or type(err).__name__}") from err

    @staticmethod
    def _ergebnis(antwort: Any, was: str) -> Any:
        if not isinstance(antwort, dict):
            raise NasFehler(f"{was}: unerwartete Antwort der NAS.")
        if not antwort.get("success"):
            try:
                code = int((antwort.get("error") or {}).get("code") or 100)
            except (TypeError, ValueError):
                code = 100
            raise NasFehler(f"{was}: {FEHLER.get(code, 'Fehler')} (DSM-Fehler {code}).", code)
        return antwort.get("data") or {}

    async def _anmelden(self) -> str:
        d = self._daten()
        params = {"api": "SYNO.API.Auth", "version": "6", "method": "login", "account": str(d.get("username") or ""),
                  "passwd": str(d.get("password") or ""), "format": "sid"}
        if d.get("device_token"):  # Zwei-Faktor-Anmeldung: das Gerät der Integration ist schon vertraut
            params["device_id"] = str(d["device_token"])
        daten = self._ergebnis(await self._senden(params), "Anmeldung an der NAS")
        sid = daten.get("sid") if isinstance(daten, dict) else None
        if not sid:
            raise NasFehler("Anmeldung an der NAS: keine Sitzung erhalten.")
        return str(sid)

    async def _abmelden(self, sid: str) -> None:
        try:
            await self._senden({"api": "SYNO.API.Auth", "version": "6", "method": "logout", "_sid": sid})
        except NasFehler:
            pass

    async def _version(self) -> tuple[dict[str, Any], str]:
        info = self._ergebnis(await self._senden({"api": "SYNO.API.Info", "version": "1", "method": "query",
                                                  "query": ",".join(BERICHT_APIS)}), "Schnittstellen der NAS")
        if not isinstance(info, dict) or "SYNO.Core.Report" not in info:
            raise NasFehler("Auf der NAS ist der Speicher-Analysator nicht installiert.")
        return info, str((info["SYNO.Core.Report"] or {}).get("maxVersion") or 1)

    async def _report(self, sid: str, version: str, methode: str, was: str, **params: Any) -> Any:
        werte = {k: json.dumps(v, ensure_ascii=False) for k, v in params.items()}
        return self._ergebnis(await self._senden({"api": "SYNO.Core.Report", "version": version, "method": methode,
                                                  "_sid": sid, **werte}), was)

    @staticmethod
    def _profile(daten: Any) -> list[dict[str, Any]]:
        roh = daten.get("reports") if isinstance(daten, dict) else daten
        return [b for b in roh or [] if isinstance(b, dict)] if isinstance(roh, list) else []

    async def berichte(self, name: str = "") -> dict[str, Any]:
        """Berichtsprofile des Speicher-Analysators so, wie die NAS sie liefert, dazu die Versionen der Schnittstellen
        und für die Karte eine kurze Liste (``bericht_kurz``; „passt“: der Bericht zum Namen aus der Mail). Wirft
        NasFehler (nicht eingerichtet, nicht erreichbar, kein Administrator, kein Speicher-Analysator)."""
        sid = await self._anmelden()
        try:
            info, version = await self._version()
            liste = await self._report(sid, version, "list", "Berichte lesen")
        finally:
            await self._abmelden(sid)
        profile = self._profile(liste)
        passt = bericht_finden(profile, name) if name else ""
        return {"api": info, "berichte": liste,
                "liste": [{**bericht_kurz(b), "passt": bericht_kurz(b)["id"] == passt} for b in profile]}

    async def bericht_schalten(self, kennung: str, aktion: str) -> dict[str, Any]:
        """Auf Knopfdruck: mail_aus (keine Mail mehr, der Bericht läuft weiter), aus bzw. an (Zeitplan), loeschen
        (Profil löschen – die bisherigen Berichte bleiben im Zielordner der NAS). Das Profil geht mit nur dieser
        Änderung zurück (set); danach wird nachgelesen. Antwort mit Text, der neuen kurzen Liste und – falls die NAS
        mehr geändert hat als gewollt – „auch_geaendert“."""
        if aktion not in BERICHT_AKTIONEN:
            raise NasFehler(f"Unbekannte Aktion „{txt(aktion, 20)}“ (mail_aus, aus, an, loeschen).")
        sid = await self._anmelden()
        try:
            _info, version = await self._version()
            profile = self._profile(await self._report(sid, version, "list", "Berichte lesen"))
            vorher = next((b for b in profile if str(b.get("id")) == kennung), None)
            if vorher is None:
                raise NasFehler(f"Den Bericht „{txt(kennung, 80)}“ gibt es auf der NAS nicht (mehr).")
            if aktion == "loeschen":
                try:
                    await self._report(sid, version, "delete", "Bericht löschen", id=[vorher["id"]])
                except NasFehler as err:
                    if err.code not in PARAMETER_FEHLER:
                        raise
                    await self._report(sid, version, "delete", "Bericht löschen", id=vorher["id"])
            else:
                neu = {k: v for k, v in vorher.items() if k not in NUR_LESEN}
                if aktion == "mail_aus":
                    neu["mail"] = []
                else:
                    neu["enable_schedule"] = aktion == "an"
                await self._report(sid, version, "set", "Bericht ändern", **neu)
            nachher = self._profile(await self._report(sid, version, "list", "Berichte nachlesen"))
        finally:
            await self._abmelden(sid)
        b = next((x for x in nachher if str(x.get("id")) == kennung), None)
        name = bericht_kurz(vorher)["name"]
        liste = [bericht_kurz(x) for x in nachher]
        if aktion == "loeschen":
            if b is not None:
                raise NasFehler(f"Die NAS hat den Bericht „{name}“ nicht gelöscht.")
            return {"ok": True, "text": f"Bericht „{name}“ auf der NAS gelöscht.", "liste": liste}
        if b is None:
            raise NasFehler(f"Der Bericht „{name}“ ist nach dem Ändern nicht mehr zu finden – bitte in DSM nachsehen.")
        geklappt = not _mails(b) if aktion == "mail_aus" else bool(b.get("enable_schedule")) == (aktion == "an")
        if not geklappt:
            raise NasFehler(f"Die NAS hat die Änderung an „{name}“ nicht übernommen.")
        anders = sorted(k for k in vorher if k not in NUR_LESEN and k not in ("mail", "enable_schedule")
                        and vorher.get(k) != b.get(k))
        zeitplan = bericht_kurz(b)["zeitplan"]
        text = {"mail_aus": f"Keine Mails mehr von „{name}“ – der Bericht läuft weiter ({zeitplan}).",
                "aus": f"Bericht „{name}“ ausgeschaltet – er wird nicht mehr erstellt und nicht mehr verschickt.",
                "an": f"Bericht „{name}“ wieder eingeschaltet ({zeitplan})."}[aktion]
        if anders:
            text += f" Achtung: Die NAS hat dabei auch {', '.join(anders)} geändert – bitte in DSM nachsehen."
        return {"ok": True, "text": text, "liste": liste, "auch_geaendert": anders}
