"""Synology-NAS über die Integration „Synology DSM“ von Home Assistant (DSM-Web-API).

Adresse und Konto kommen aus dieser Integration – so wie das Postfach den Zugang der IMAP-Integration mitbenutzt. Die
Karte verlinkt damit die Oberfläche der NAS (``adresse``), etwa bei einer Mail, die ein Bericht der NAS ist. Gelesen
wird nur auf Anfrage (Dienst ``nas_berichte``): die Berichtsprofile des Speicher-Analysators. Der Speicher-Analysator
ist nur für Administratoren – ist das Konto der Integration keins, meldet DSM Fehler 105 und die Antwort sagt das.
Aufgerufen wird per POST an ``/webapi/entry.cgi``, damit das Passwort nicht in einer Adresse steht.
"""

from __future__ import annotations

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


class NasFehler(Exception):
    """Die NAS ist nicht eingerichtet, nicht erreichbar oder lehnt ab (Text für die Karte)."""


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
            raise NasFehler(f"{was}: {FEHLER.get(code, 'Fehler')} (DSM-Fehler {code}).")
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

    async def berichte(self) -> dict[str, Any]:
        """Berichtsprofile des Speicher-Analysators so, wie die NAS sie liefert, dazu die Versionen der Schnittstellen.
        Wirft NasFehler (nicht eingerichtet, nicht erreichbar, kein Administrator, kein Speicher-Analysator)."""
        sid = await self._anmelden()
        try:
            info = self._ergebnis(await self._senden({"api": "SYNO.API.Info", "version": "1", "method": "query",
                                                      "query": ",".join(BERICHT_APIS)}), "Schnittstellen der NAS")
            if not isinstance(info, dict) or "SYNO.Core.Report" not in info:
                raise NasFehler("Auf der NAS ist der Speicher-Analysator nicht installiert.")
            version = str((info["SYNO.Core.Report"] or {}).get("maxVersion") or 1)
            liste = self._ergebnis(await self._senden({"api": "SYNO.Core.Report", "version": version,
                                                       "method": "list", "_sid": sid}), "Berichte lesen")
        finally:
            await self._abmelden(sid)
        return {"api": info, "berichte": liste}
