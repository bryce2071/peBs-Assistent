"""Paperless-ngx und Synology Drive (WebDAV).

Es werden keine eigenen Zugangsdaten gespeichert – genutzt werden die Zugänge der Integrationen Paperless-ngx und
WebDAV. Geschrieben wird nur, was zum Import gehört: hochladen, Ordner anlegen, verschieben, Metadaten und eine Notiz
in Paperless; gelöscht wird nur auf ausdrücklichen Wunsch (Dienst „entfernen“ mit den passenden Schaltern).
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
import logging
from typing import Any
from urllib.parse import parse_qsl, quote, unquote, urlsplit
import xml.etree.ElementTree as ET

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import KEIN, PAPERLESS_DOMAIN, WEBDAV_DOMAIN, ZEITLIMIT_S
from .logik import abs_pfad, ist_unter

_LOGGER = logging.getLogger(__name__)
MAX_LADEN = 80 * 1024 * 1024


class QuellenFehler(Exception):
    """Paperless oder WebDAV ist nicht erreichbar oder liefert Unerwartetes."""


class ZielExistiert(QuellenFehler):
    """Am Ziel liegt schon eine Datei mit diesem Namen."""


def _eintrag(hass: HomeAssistant, domain: str, wahl: str | None) -> Any:
    """Gewählter Eintrag einer Integration, sonst der erste geladene."""
    if wahl == KEIN:
        return None
    eintraege = [e for e in hass.config_entries.async_entries(domain) if not getattr(e, "disabled_by", None)]
    if wahl:
        return next((e for e in eintraege if e.entry_id == wahl), None)
    eintraege.sort(key=lambda e: getattr(e, "state", None) is not ConfigEntryState.LOADED)
    return eintraege[0] if eintraege else None


def paperless_zugang(hass: HomeAssistant, wahl: str | None) -> dict[str, Any] | None:
    e = _eintrag(hass, PAPERLESS_DOMAIN, wahl)
    if not e:
        return None
    d = dict(e.data or {})
    url = str(d.get("url") or "").strip().rstrip("/")
    token = str(d.get("api_key") or d.get("token") or "").strip()
    if not url or not token:
        return None
    return {"url": url, "token": token, "ssl": bool(d.get("verify_ssl", True)), "titel": e.title}


def webdav_zugang(hass: HomeAssistant, wahl: str | None) -> dict[str, Any] | None:
    e = _eintrag(hass, WEBDAV_DOMAIN, wahl)
    if not e:
        return None
    d = dict(e.data or {})
    url = str(d.get("url") or "").strip().rstrip("/")
    if not url:
        return None
    return {"url": url, "user": d.get("username") or "", "pw": d.get("password") or "",
            "ssl": bool(d.get("verify_ssl", True)), "titel": e.title}


def _url_objekt(url: str) -> Any:
    """Schon codierte Adresse so übergeben, dass aiohttp nichts mehr umschreibt."""
    try:
        from yarl import URL  # noqa: PLC0415
    except ImportError:  # pragma: no cover – in Home Assistant immer vorhanden
        return url
    return URL(url, encoded=True)


async def _lesen(antwort: Any, maximal: int) -> bytes:
    if antwort.content_length and antwort.content_length > maximal:
        raise QuellenFehler("Datei zu groß.")
    daten = bytearray()
    async for stueck in antwort.content.iter_chunked(1 << 16):
        daten += stueck
        if len(daten) > maximal:
            raise QuellenFehler("Datei zu groß.")
    return bytes(daten)


# ---------------------------------------------------------------- Paperless-ngx

ARTEN = ("correspondents", "document_types", "tags")
MATCH_KEINE = 0
MATCH_AUTO = 6
SUCH_FELDER = "id,title,created,created_date,correspondent,document_type,tags,content,page_count"
LISTE_FELDER = ("id,title,created,created_date,added,original_file_name,correspondent,document_type,tags,"
                "content,page_count")
NEU_FELDER = "id,title,added,original_file_name,mime_type,tags"  # Paperless-Eingang: neue Dokumente


class Paperless:
    """Schnittstelle von Paperless-ngx (Token aus der Integration Paperless-ngx)."""

    def __init__(self, hass: HomeAssistant, zugang: dict[str, Any]) -> None:
        self.zugang = zugang
        self.url = zugang["url"]
        self.session = async_get_clientsession(hass, verify_ssl=zugang["ssl"])

    def link(self, dok_id: int | None) -> str:
        return f"{self.url}/documents/{dok_id}/details" if dok_id else ""

    def _kopf(self, json_antwort: bool = True) -> dict[str, str]:
        k = {"Authorization": f"Token {self.zugang['token']}"}
        if json_antwort:
            k["Accept"] = "application/json"
        return k

    async def _anfrage(self, methode: str, pfad: str, *, params: dict[str, Any] | None = None,
                       json_daten: Any = None, form: Any = None, zeit: float = ZEITLIMIT_S,
                       erlaubt: tuple[int, ...] = ()) -> tuple[int, Any]:
        url = pfad if pfad.startswith("http") else f"{self.url}{pfad}"
        try:
            async with asyncio.timeout(zeit):
                async with self.session.request(methode, url, headers=self._kopf(), params=params, json=json_daten,
                                                data=form) as antwort:
                    status = int(antwort.status)
                    text = await antwort.text()
        except TimeoutError as err:
            raise QuellenFehler(f"Paperless antwortet nicht innerhalb von {int(zeit)} Sekunden.") from err
        except Exception as err:  # noqa: BLE001 – aiohttp.ClientError und Verbindungsfehler
            raise QuellenFehler(f"Paperless nicht erreichbar ({type(err).__name__}).") from err
        if status in (401, 403) and status not in erlaubt:
            raise QuellenFehler(f"Paperless lehnt den Zugang ab ({status}) – Token der Integration Paperless-ngx "
                                "prüfen.")
        if status >= 400 and status not in erlaubt:
            raise QuellenFehler(f"Paperless antwortet mit Fehler {status}: {text[:300]}")
        try:
            import json  # noqa: PLC0415

            inhalt = json.loads(text) if text.strip() else None
        except ValueError:
            inhalt = text
        return status, inhalt

    async def pruefen(self) -> dict[str, Any]:
        _status, daten = await self._anfrage("GET", "/api/tags/", params={"page_size": 1})
        return {"ok": True, "tags": int((daten or {}).get("count") or 0) if isinstance(daten, dict) else 0}

    async def namen(self, art: str) -> dict[str, int]:
        """Alle Namen einer Art (correspondents, document_types, tags) mit Kennung."""
        aus: dict[str, int] = {}
        params: dict[str, Any] | None = {"page_size": 500, "ordering": "name"}
        pfad = f"/api/{art}/"
        for _ in range(40):
            _status, daten = await self._anfrage("GET", pfad, params=params)
            if not isinstance(daten, dict):
                break
            for x in daten.get("results") or []:
                if x.get("name") and x.get("id") is not None:
                    aus[str(x["name"])] = int(x["id"])
            weiter = daten.get("next")
            if not weiter:
                break
            params = dict(parse_qsl(urlsplit(str(weiter)).query))  # eigene Adresse behalten
        return aus

    async def uebersicht(self, art: str) -> list[dict[str, Any]]:
        """Alle Namen einer Art mit Kennung und Zahl der Dokumente (zum Aufräumen: welcher von zwei ähnlichen Namen
        ist der gebräuchliche?)."""
        aus: list[dict[str, Any]] = []
        params: dict[str, Any] | None = {"page_size": 500, "ordering": "name"}
        pfad = f"/api/{art}/"
        for _ in range(40):
            _status, daten = await self._anfrage("GET", pfad, params=params)
            if not isinstance(daten, dict):
                break
            for x in daten.get("results") or []:
                if x.get("name") and x.get("id") is not None:
                    aus.append({"name": str(x["name"]), "id": int(x["id"]),
                                "anzahl": int(x.get("document_count") or 0)})
            weiter = daten.get("next")
            if not weiter:
                break
            params = dict(parse_qsl(urlsplit(str(weiter)).query))
        return aus

    async def liste(self, *, filter: dict[str, Any], seite: int = 1, anzahl: int = 25  # noqa: A002
                    ) -> tuple[int, list[dict[str, Any]]]:
        """Dokumente zu einem Filter seitenweise, nach Kennung geordnet (die Seiten bleiben beim Aufräumen stabil):
        Gesamtzahl und die Dokumente dieser Seite – nur lesen. Eine Seite hinter dem Ende ist leer."""
        params: dict[str, Any] = {"page": max(1, int(seite)), "page_size": max(1, min(100, int(anzahl))),
                                  "fields": LISTE_FELDER, "ordering": "id", **filter}
        status, daten = await self._anfrage("GET", "/api/documents/", params=params, zeit=ZEITLIMIT_S * 2,
                                            erlaubt=(400, 404))
        if status == 404:  # „Invalid page“ – Gesamtzahl trotzdem nennen
            params.update(page=1, page_size=1, fields="id")
            status, daten = await self._anfrage("GET", "/api/documents/", params=params, erlaubt=(400,))
            if status < 400 and isinstance(daten, dict):
                return int(daten.get("count") or 0), []
        if status == 400 or not isinstance(daten, dict):
            raise QuellenFehler(f"Paperless lehnt die Liste ab: {str(daten)[:200]}")
        treffer = [x for x in daten.get("results") or [] if isinstance(x, dict) and x.get("id") is not None]
        return int(daten.get("count") or 0), treffer

    async def anlegen(self, art: str, name: str, *, auto: bool) -> int:
        """Korrespondent, Dokumenttyp oder Tag anlegen. Tags der Integration lernen nicht automatisch (sonst
        vergäbe Paperless sie selbst), Korrespondenten und Typen wie in der Oberfläche mit „Automatisch“."""
        status, daten = await self._anfrage(
            "POST", f"/api/{art}/", json_daten={"name": name, "matching_algorithm": MATCH_AUTO if auto else
                                                MATCH_KEINE, "match": "", "is_insensitive": True},
            erlaubt=(400,))
        if status == 400:  # gibt es schon (Groß-/Kleinschreibung) – vorhandene Kennung holen
            for vorhanden, nr in (await self.namen(art)).items():
                if vorhanden.lower() == name.lower():
                    return nr
            raise QuellenFehler(f"Paperless legt „{name}“ nicht an: {str(daten)[:200]}")
        return int((daten or {})["id"])

    async def senden(self, daten: bytes, dateiname: str, mime: str, titel: str, tags: list[int]) -> str:
        """Datei an Paperless schicken (dort mit Texterkennung); Antwort ist die Kennung der Verarbeitung."""
        import aiohttp  # noqa: PLC0415

        form = aiohttp.FormData()
        form.add_field("document", daten, filename=dateiname, content_type=mime or "application/octet-stream")
        if titel:
            form.add_field("title", titel[:128])
        for t in tags:
            form.add_field("tags", str(t))
        _status, inhalt = await self._anfrage("POST", "/api/documents/post_document/", form=form,
                                              zeit=ZEITLIMIT_S * 2)
        kennung = str(inhalt or "").strip().strip('"')
        if not kennung or len(kennung) > 80:
            raise QuellenFehler(f"Paperless hat die Datei nicht angenommen: {kennung[:200]}")
        return kennung

    async def verarbeitung(self, kennung: str) -> dict[str, Any] | None:
        """Stand der Verarbeitung: status (PENDING, STARTED, SUCCESS, FAILURE …), result, related_document."""
        _status, daten = await self._anfrage("GET", "/api/tasks/", params={"task_id": kennung})
        liste = daten if isinstance(daten, list) else (daten or {}).get("results") if isinstance(daten, dict) else []
        for x in liste or []:
            if str(x.get("task_id") or "") == kennung or len(liste) == 1:
                return x
        return None

    async def suche_pruefsumme(self, *pruefsummen: str) -> int | None:
        """Dokument über die Prüfsumme der Originaldatei finden (MD5 bis Paperless 2, SHA-256 in neueren Fassungen)."""
        for wert in pruefsummen:
            if not wert:
                continue
            _status, daten = await self._anfrage("GET", "/api/documents/", params={"checksum__iexact": wert,
                                                                                   "fields": "id", "page_size": 5})
            treffer = (daten or {}).get("results") if isinstance(daten, dict) else None
            if treffer and len(treffer) < 5:  # bei „alle Dokumente“ (Filter unbekannt) nichts raten
                return int(treffer[0]["id"])
        return None

    async def suche_neu(self, dateiname: str, titel: str, seit: datetime) -> int | None:
        """Neuestes Dokument mit diesem Originalnamen oder Titel, das seit dem Zeitpunkt hinzugekommen ist."""
        for feld, wert in (("original_filename__iexact", dateiname), ("title__iexact", titel)):
            if not wert:
                continue
            _status, daten = await self._anfrage("GET", "/api/documents/", params={
                feld: wert, "ordering": "-added", "page_size": 3, "fields": "id,added"})
            for x in (daten or {}).get("results") or [] if isinstance(daten, dict) else []:
                try:
                    hinzu = datetime.fromisoformat(str(x.get("added") or "").replace("Z", "+00:00"))
                except ValueError:
                    continue
                if hinzu.tzinfo is None:
                    hinzu = hinzu.replace(tzinfo=seit.tzinfo)
                if hinzu >= seit:
                    return int(x["id"])
        return None

    async def neue_dokumente(self, seit: datetime, *, ohne_tag: int | None = None, maximal: int = 300
                             ) -> list[dict[str, Any]]:
        """Dokumente, die nach dem Zeitpunkt hinzugekommen sind, älteste zuerst – ohne die mit dem Tag (nur lesen).
        Kennt Paperless den genauen Zeitfilter nicht, wird nach Tag gefiltert und der Zeitpunkt hier geprüft."""
        grenze = seit.astimezone(timezone.utc)
        params: dict[str, Any] = {"added__gt": grenze.strftime("%Y-%m-%dT%H:%M:%SZ"), "ordering": "added",
                                  "page_size": 100, "fields": NEU_FELDER}
        if ohne_tag is not None:
            params["tags__id__none"] = str(int(ohne_tag))
        status, daten = await self._anfrage("GET", "/api/documents/", params=params, erlaubt=(400,))
        if status == 400:
            params.pop("added__gt")
            params["added__date__gte"] = grenze.date().isoformat()
            status, daten = await self._anfrage("GET", "/api/documents/", params=params, erlaubt=(400,))
        aus: list[dict[str, Any]] = []
        for _ in range(maximal // 100 + 1):
            if status == 400 or not isinstance(daten, dict):
                raise QuellenFehler(f"Paperless lehnt die Abfrage neuer Dokumente ab: {str(daten)[:200]}")
            for x in daten.get("results") or []:
                if not isinstance(x, dict) or x.get("id") is None:
                    continue
                try:
                    hinzu = datetime.fromisoformat(str(x.get("added") or "").replace("Z", "+00:00"))
                except ValueError:
                    hinzu = None
                if hinzu is not None and (hinzu if hinzu.tzinfo else hinzu.replace(tzinfo=timezone.utc)) <= grenze:
                    continue
                aus.append(x)
            weiter = daten.get("next")
            if not weiter or len(aus) >= maximal:
                break
            status, daten = await self._anfrage("GET", "/api/documents/",
                                                params=dict(parse_qsl(urlsplit(str(weiter)).query)), erlaubt=(400,))
        return aus[:maximal]

    async def suchen(self, *, text: str = "", filter: dict[str, Any] | None = None, anzahl: int = 5  # noqa: A002
                     ) -> list[dict[str, Any]]:
        """Dokumente suchen (nur lesen): Volltext über den Suchindex von Paperless und/oder Filter; ohne Text die
        neuesten zuerst. Lehnt der Suchindex die Anfrage ab, wird einfach im Text gesucht."""
        params: dict[str, Any] = {"page_size": max(1, min(50, int(anzahl))), "fields": SUCH_FELDER, **(filter or {})}
        if text:
            params["query"] = text
        else:
            params["ordering"] = "-created"
        status, daten = await self._anfrage("GET", "/api/documents/", params=params, erlaubt=(400,))
        if status == 400 and text:
            params.pop("query", None)
            params.update(content__icontains=text.replace('"', "").strip(), ordering="-created")
            status, daten = await self._anfrage("GET", "/api/documents/", params=params, erlaubt=(400,))
        if status == 400:
            raise QuellenFehler(f"Paperless lehnt die Suche ab: {str(daten)[:200]}")
        treffer = (daten or {}).get("results") if isinstance(daten, dict) else None
        return [x for x in treffer or [] if isinstance(x, dict) and x.get("id") is not None]

    async def dokument(self, dok_id: int) -> dict[str, Any]:
        _status, daten = await self._anfrage("GET", f"/api/documents/{int(dok_id)}/")
        if not isinstance(daten, dict):
            raise QuellenFehler(f"Paperless: Dokument {dok_id} nicht lesbar.")
        return daten

    async def gibt_es(self, dok_id: int) -> bool:
        """Gibt es das Dokument (noch)? False nur bei 404 – ist Paperless nicht erreichbar, kommt QuellenFehler."""
        status, _ = await self._anfrage("GET", f"/api/documents/{int(dok_id)}/", params={"fields": "id"},
                                        erlaubt=(404,))
        return status != 404

    async def aendern(self, dok_id: int, werte: dict[str, Any]) -> dict[str, Any]:
        _status, daten = await self._anfrage("PATCH", f"/api/documents/{int(dok_id)}/", json_daten=werte)
        return daten if isinstance(daten, dict) else {}

    async def datum_setzen(self, dok_id: int, datum: str) -> None:
        """Ausstellungsdatum setzen – neuere Versionen speichern ein Datum, ältere einen Zeitpunkt."""
        status, _ = await self._anfrage("PATCH", f"/api/documents/{int(dok_id)}/", json_daten={"created": datum},
                                        erlaubt=(400,))
        if status == 400:
            await self._anfrage("PATCH", f"/api/documents/{int(dok_id)}/", json_daten={"created_date": datum})

    async def notiz(self, dok_id: int, text: str) -> bool:
        status, _ = await self._anfrage("POST", f"/api/documents/{int(dok_id)}/notes/", json_daten={"note": text},
                                        erlaubt=(400, 403, 404))
        return status < 400

    async def tags_setzen(self, dok_id: int, dazu: list[int], weg: list[int]) -> None:
        daten = await self.dokument(dok_id)
        tags = [int(t) for t in daten.get("tags") or []]
        neu = [t for t in tags if t not in weg] + [t for t in dazu if t not in tags]
        if neu != tags:
            await self.aendern(dok_id, {"tags": neu})

    async def felder(self) -> dict[str, dict[str, Any]]:
        """Benutzerdefinierte Felder (ab 1.66.0 für „Steuerjahr“): Name → {id, data_type}. Ältere Versionen ohne
        Felder: leer."""
        aus: dict[str, dict[str, Any]] = {}
        params: dict[str, Any] | None = {"page_size": 100}
        pfad = "/api/custom_fields/"
        for _ in range(20):
            status, daten = await self._anfrage("GET", pfad, params=params, erlaubt=(404,))
            if status == 404 or not isinstance(daten, dict):
                break
            for x in daten.get("results") or []:
                if x.get("name") and x.get("id") is not None:
                    aus[str(x["name"])] = {"id": int(x["id"]), "data_type": str(x.get("data_type") or "")}
            weiter = daten.get("next")
            if not weiter:
                break
            params = dict(parse_qsl(urlsplit(str(weiter)).query))
        return aus

    async def feld_anlegen(self, name: str, data_type: str = "integer") -> dict[str, Any]:
        """Benutzerdefiniertes Feld anlegen – gibt es es schon (Groß-/Kleinschreibung), das vorhandene."""
        status, daten = await self._anfrage("POST", "/api/custom_fields/",
                                            json_daten={"name": name, "data_type": data_type}, erlaubt=(400,))
        if status == 400 or not isinstance(daten, dict) or daten.get("id") is None:
            for vorhanden, feld in (await self.felder()).items():
                if vorhanden.lower() == name.lower():
                    return feld
            raise QuellenFehler(f"Paperless legt das Feld „{name}“ nicht an: {str(daten)[:200]}")
        return {"id": int(daten["id"]), "data_type": str(daten.get("data_type") or data_type)}

    async def steuer_setzen(self, dok_id: int, *, tag: int | None, tag_an: bool, feld: int | None,
                            wert: Any) -> dict[str, Any]:
        """Ab 1.66.0: Tag „Steuer“ dazu bzw. weg (tag_an) und das Feld „Steuerjahr“ setzen bzw. entfernen (wert None)
        – in einem PATCH. Andere Tags und Felder bleiben, wie sie sind (Paperless ersetzt beim PATCH die ganze Liste
        der Felder, deshalb die vorhandenen mitschicken). Antwort: tag_vorher (war der Tag schon da), geaendert."""
        daten = await self.dokument(dok_id)
        werte: dict[str, Any] = {}
        tags = [int(t) for t in daten.get("tags") or []]
        tag_vorher = tag is not None and tag in tags
        if tag is not None:
            neu = tags + [tag] if tag_an and not tag_vorher else [t for t in tags if t != tag] if not tag_an else tags
            if neu != tags:
                werte["tags"] = neu
        if feld is not None:
            felder = [{"field": int(f["field"]), "value": f.get("value")} for f in daten.get("custom_fields") or []
                      if isinstance(f, dict) and f.get("field") is not None]
            alt = next((f for f in felder if f["field"] == feld), None)
            if wert is None and alt is not None:
                werte["custom_fields"] = [f for f in felder if f["field"] != feld]
            elif wert is not None and alt is None:
                werte["custom_fields"] = [*felder, {"field": feld, "value": wert}]
            elif wert is not None and alt is not None and alt.get("value") != wert:
                werte["custom_fields"] = [{**f, "value": wert} if f["field"] == feld else f for f in felder]
        if werte:
            await self.aendern(dok_id, werte)
        return {"tag_vorher": tag_vorher, "geaendert": bool(werte)}

    async def laden(self, dok_id: int, *, original: bool = False, vorschau: bool = False) -> tuple[bytes, str, str]:
        """Datei (archivierte PDF mit Texterkennung, Original oder Vorschaubild): Inhalt, Typ, Dateiname."""
        pfad = f"/api/documents/{int(dok_id)}/" + ("thumb/" if vorschau else "download/")
        params = {"original": "true"} if original and not vorschau else None
        try:
            async with asyncio.timeout(ZEITLIMIT_S * 2):
                async with self.session.get(f"{self.url}{pfad}", headers=self._kopf(False), params=params
                                            ) as antwort:
                    if antwort.status >= 400:
                        raise QuellenFehler(f"Paperless: Datei {dok_id} nicht abrufbar ({antwort.status}).")
                    inhalt = await _lesen(antwort, MAX_LADEN)
                    typ = antwort.headers.get("Content-Type", "application/octet-stream")
                    name = ""
                    dispo = antwort.headers.get("Content-Disposition", "")
                    if "filename=" in dispo:
                        name = unquote(dispo.split("filename=")[-1].strip('"; '))
                    return inhalt, typ, name
        except TimeoutError as err:
            raise QuellenFehler("Paperless antwortet nicht.") from err

    async def loeschen(self, dok_id: int) -> None:
        await self._anfrage("DELETE", f"/api/documents/{int(dok_id)}/", erlaubt=(404,))

    # ---- Paperless aufräumen lassen (ab 1.39.0)

    async def posteingang_tags(self) -> set[int]:
        """Kennungen der Posteingangs-Tags (die setzt Claude beim Aufräumen nie)."""
        aus: set[int] = set()
        params: dict[str, Any] | None = {"page_size": 500, "ordering": "name"}
        for _ in range(40):
            _status, daten = await self._anfrage("GET", "/api/tags/", params=params)
            if not isinstance(daten, dict):
                break
            aus |= {int(x["id"]) for x in daten.get("results") or [] if x.get("is_inbox_tag") and x.get("id")}
            weiter = daten.get("next")
            if not weiter:
                break
            params = dict(parse_qsl(urlsplit(str(weiter)).query))
        return aus

    async def mit_korrespondenten(self, kennungen: list[int]) -> list[dict[str, Any]]:
        """Alle Dokumente dieser Korrespondenten – nur Kennung, Korrespondent, Typ und Tags (für die Vorbilder)."""
        if not kennungen:
            return []
        aus: list[dict[str, Any]] = []
        params: dict[str, Any] = {"correspondent__id__in": ",".join(str(k) for k in kennungen), "page_size": 500,
                                  "fields": "id,correspondent,document_type,tags"}
        for _ in range(10):
            _status, daten = await self._anfrage("GET", "/api/documents/", params=params, zeit=ZEITLIMIT_S * 2)
            if not isinstance(daten, dict):
                break
            aus += [x for x in daten.get("results") or [] if isinstance(x, dict) and x.get("correspondent") in
                    kennungen]  # Paperless übergeht unlesbare Filter – nur passende zählen
            weiter = daten.get("next")
            if not weiter:
                break
            params = dict(parse_qsl(urlsplit(str(weiter)).query))
        return aus

    async def pruefsumme(self, dok_id: int) -> str:
        """Prüfsumme der Originaldatei (gleiche Datei = sicher doppelt); leer, wenn Paperless sie nicht nennt."""
        status, daten = await self._anfrage("GET", f"/api/documents/{int(dok_id)}/metadata/", erlaubt=(403, 404))
        return str((daten or {}).get("original_checksum") or "") if status < 400 and isinstance(daten, dict) else ""

    async def metadaten(self, dok_id: int) -> dict[str, Any]:
        """Angaben zur Datei (ab 1.49.0): original_checksum (MD5 des Originals), has_archive_version (Fassung mit
        Texterkennung vorhanden) …; leer, wenn Paperless sie nicht herausgibt."""
        status, daten = await self._anfrage("GET", f"/api/documents/{int(dok_id)}/metadata/", erlaubt=(403, 404))
        return daten if status < 400 and isinstance(daten, dict) else {}

    async def notizen_lesen(self, dok_id: int) -> list[str]:
        """Texte der Notizen eines Dokuments (beim Löschen eines Doppels gehen sie ans behaltene Dokument)."""
        status, daten = await self._anfrage("GET", f"/api/documents/{int(dok_id)}/notes/", erlaubt=(403, 404))
        liste = daten if isinstance(daten, list) else (daten or {}).get("results") if isinstance(daten, dict) else []
        return [str(x.get("note") or "") for x in liste or [] if isinstance(x, dict) and x.get("note")]

    async def papierkorb_zurueck(self, kennungen: list[int]) -> None:
        """Gelöschte Dokumente aus dem Papierkorb von Paperless zurückholen (Paperless ab 2.10)."""
        await self._anfrage("POST", "/api/trash/", json_daten={"documents": [int(k) for k in kennungen],
                                                               "action": "restore"})


# ---------------------------------------------------------------- Synology Drive über WebDAV

_DAV = "{DAV:}"
_PROPFIND = ('<?xml version="1.0" encoding="utf-8"?><d:propfind xmlns:d="DAV:"><d:prop><d:resourcetype/>'
             '<d:getcontentlength/><d:getlastmodified/><d:getetag/></d:prop></d:propfind>')


class WebDav:
    """WebDAV-Server (Synology Drive: „Meine Dateien“ liegt unter /home/Drive)."""

    def __init__(self, hass: HomeAssistant, zugang: dict[str, Any]) -> None:
        import aiohttp  # noqa: PLC0415

        self.zugang = zugang
        teile = urlsplit(zugang["url"])
        self.basis = f"{teile.scheme}://{teile.netloc}"
        self.wurzel = teile.path.rstrip("/")  # Pfad der WebDAV-Adresse selbst (meist leer)
        self.session = async_get_clientsession(hass, verify_ssl=zugang["ssl"])
        self.auth = aiohttp.BasicAuth(zugang["user"], zugang["pw"])

    def url(self, pfad: str, ordner: bool = False) -> str:
        voll = self.wurzel + "/" + str(pfad or "").strip("/")
        if ordner and not voll.endswith("/"):
            voll += "/"
        return self.basis + quote(voll, safe="/")

    def _eigener_pfad(self, href: str) -> str:
        p = unquote(urlsplit(href).path if "://" in href else href)
        if self.wurzel and p.startswith(self.wurzel):
            p = p[len(self.wurzel):]
        return "/" + p.strip("/")

    async def _anfrage(self, methode: str, pfad: str, *, kopf: dict[str, str] | None = None, daten: Any = None,
                       ordner: bool = False, zeit: float = ZEITLIMIT_S) -> tuple[int, str]:
        try:
            async with asyncio.timeout(zeit):
                async with self.session.request(methode, _url_objekt(self.url(pfad, ordner)), auth=self.auth,
                                                headers=kopf or {}, data=daten) as antwort:
                    status = int(antwort.status)
                    text = await antwort.text() if methode == "PROPFIND" else ""
        except TimeoutError as err:
            raise QuellenFehler(f"Synology Drive (WebDAV) antwortet nicht innerhalb von {int(zeit)} Sekunden.") from err
        except QuellenFehler:
            raise
        except Exception as err:  # noqa: BLE001
            raise QuellenFehler(f"Synology Drive (WebDAV) nicht erreichbar ({type(err).__name__}).") from err
        if status in (401, 403):
            raise QuellenFehler("WebDAV lehnt den Zugang ab – Benutzer/Passwort der WebDAV-Integration und die "
                                "Rechte am Ordner prüfen.")
        return status, text

    async def eintraege(self, pfad: str, tiefe: str = "1") -> list[dict[str, Any]] | None:
        """Inhalt eines Ordners (tiefe 1) oder nur der Eintrag selbst (tiefe 0); None, wenn es ihn nicht gibt."""
        status, text = await self._anfrage("PROPFIND", pfad, kopf={"Depth": tiefe, "Content-Type":
                                           "application/xml; charset=utf-8"}, daten=_PROPFIND.encode("utf-8"),
                                           ordner=tiefe == "1")
        if status == 404:
            return None
        if status >= 400:
            raise QuellenFehler(f"WebDAV antwortet mit Fehler {status} für „{pfad}“.")
        try:
            wurzel = ET.fromstring(text)
        except ET.ParseError as err:
            raise QuellenFehler(f"WebDAV-Antwort nicht lesbar: {err}") from err
        aus = []
        for r in wurzel.findall(f"{_DAV}response"):
            href = r.findtext(f"{_DAV}href") or ""
            prop = r.find(f"{_DAV}propstat/{_DAV}prop")
            if prop is None:
                continue
            eigen = self._eigener_pfad(href)
            try:
                groesse = int(prop.findtext(f"{_DAV}getcontentlength") or 0)
            except ValueError:
                groesse = 0
            aus.append({
                "pfad": eigen,
                "name": eigen.rsplit("/", 1)[-1],
                "ordner": prop.find(f"{_DAV}resourcetype/{_DAV}collection") is not None,
                "groesse": groesse,
                "geaendert": (prop.findtext(f"{_DAV}getlastmodified") or "").strip(),
                "etag": (prop.findtext(f"{_DAV}getetag") or "").strip().strip('"'),
            })
        return aus

    async def laden(self, pfad: str, maximal: int) -> bytes:
        """Datei herunterladen (höchstens ``maximal`` Bytes)."""
        try:
            async with asyncio.timeout(ZEITLIMIT_S * 3):
                async with self.session.get(_url_objekt(self.url(pfad)), auth=self.auth) as antwort:
                    status = int(antwort.status)
                    if status in (401, 403):
                        raise QuellenFehler("WebDAV lehnt den Zugang ab – Benutzer/Passwort der WebDAV-Integration "
                                            "und die Rechte am Ordner prüfen.")
                    if status == 404:
                        raise QuellenFehler(f"„{pfad}“ gibt es nicht mehr.")
                    if status >= 400:
                        raise QuellenFehler(f"Laden von „{pfad}“ fehlgeschlagen (WebDAV {status}).")
                    daten = bytearray()
                    async for stueck in antwort.content.iter_chunked(64 * 1024):
                        daten.extend(stueck)
                        if len(daten) > maximal:
                            break
        except TimeoutError as err:
            raise QuellenFehler(f"Synology Drive (WebDAV) liefert „{pfad}“ nicht rechtzeitig.") from err
        except QuellenFehler:
            raise
        except Exception as err:  # noqa: BLE001
            raise QuellenFehler(f"Synology Drive (WebDAV) nicht erreichbar ({type(err).__name__}).") from err
        if len(daten) > maximal:
            raise QuellenFehler(f"„{pfad.rsplit('/', 1)[-1]}“ ist größer als {maximal // (1024 * 1024)} MB.")
        return bytes(daten)

    async def existiert(self, pfad: str) -> bool:
        return await self.eintraege(pfad, "0") is not None

    async def ordner_anlegen(self, pfad: str) -> list[str]:
        """Ordner samt fehlender Elternordner anlegen; Rückgabe: neu angelegte Ordner."""
        if await self.existiert(pfad):
            return []
        teile = [t for t in pfad.strip("/").split("/") if t]
        neu = []
        for i in range(1, len(teile) + 1):
            stueck = "/" + "/".join(teile[:i])
            if await self.existiert(stueck):
                continue
            status, _ = await self._anfrage("MKCOL", stueck, ordner=True)
            if status not in (201, 405):
                raise QuellenFehler(f"Ordner „{stueck}“ lässt sich nicht anlegen (WebDAV {status}).")
            if status == 201:
                neu.append(stueck)
        return neu

    async def namen(self, ordner: str) -> set[str]:
        return {e["name"] for e in await self.eintraege(ordner, "1") or [] if e["pfad"] != "/" + ordner.strip("/")}

    async def hochladen(self, pfad: str, daten: bytes, mime: str) -> None:
        status, _ = await self._anfrage("PUT", pfad, kopf={"Content-Type": mime or "application/octet-stream"},
                                        daten=daten, zeit=ZEITLIMIT_S * 3)
        if status not in (200, 201, 204):
            raise QuellenFehler(f"Hochladen nach „{pfad}“ fehlgeschlagen (WebDAV {status}).")

    async def verschieben(self, von: str, nach: str, ordner: bool = False) -> None:
        """Datei (oder mit ``ordner`` einen ganzen Ordner) verschieben; ein vorhandenes Ziel wird nie überschrieben."""
        status, _ = await self._anfrage("MOVE", von, kopf={"Destination": self.url(nach, ordner), "Overwrite": "F"},
                                        ordner=ordner)
        if status == 412:
            raise ZielExistiert(f"„{nach}“ gibt es schon.")
        if status == 404:
            raise QuellenFehler(f"„{von}“ gibt es nicht mehr – wurde die Datei schon verschoben?")
        if status not in (201, 204):
            raise QuellenFehler(f"Verschieben nach „{nach}“ fehlgeschlagen (WebDAV {status}).")

    async def loeschen(self, pfad: str, ordner: bool = False) -> None:
        """Datei löschen – mit ``ordner`` einen Ordner (Achtung: samt Inhalt, vorher prüfen, ob er leer ist)."""
        status, _ = await self._anfrage("DELETE", pfad, ordner=ordner)
        if status not in (200, 204, 404):
            raise QuellenFehler(f"Löschen von „{pfad}“ fehlgeschlagen (WebDAV {status}).")

    async def ordner_baum(self, wurzel: str, tiefe: int, maximal: int, ausnahmen: list[str]
                          ) -> tuple[list[str], bool]:
        """Alle Ordner unter der Wurzel bis zur Tiefe (absolute Pfade) und ob die Liste gekürzt ist."""
        start = abs_pfad(wurzel)
        offen = [(start, 0)]
        ordner: list[str] = []
        abfragen = 0
        while offen:
            if len(ordner) >= maximal or abfragen >= 250:
                return ordner, True
            pfad, ebene = offen.pop(0)
            abfragen += 1
            eintraege = await self.eintraege(pfad, "1")
            if eintraege is None:
                if pfad == start:
                    raise QuellenFehler(f"Den Ablage-Ordner „{start}“ gibt es auf dem WebDAV-Server nicht.")
                continue
            for e in eintraege:
                if not e["ordner"] or e["pfad"].rstrip("/") == pfad.rstrip("/"):
                    continue
                if e["name"].startswith(("#", "@", ".")) or any(ist_unter(e["pfad"], a) for a in ausnahmen):
                    continue
                ordner.append(e["pfad"])
                if ebene + 1 < tiefe:
                    offen.append((e["pfad"], ebene + 1))
        return ordner, False
