"""PDFs mit Passwort (ab 1.57.0): Passwörter hinterlegen, beim Eingang entsperren, bestehende neu einlesen.

- Die Passwörter stehen in ``<config>/pebs_assistent/pdf_passwoerter.json`` (Rechte 600) – nicht in den Einstellungen
  der Integration, nie in der Karte, im Log, in der Diagnose oder bei Claude. Die Karte schickt ein neues Passwort mit
  dem Einmalschlüssel wie den Token (Dienst ``pdf_passwort``); im Protokoll von Home Assistant steht dann nur ein
  wertloser Wert. Wie oft und wann zuletzt ein Passwort gepasst hat, steht in ``daten["pdf_schutz"]["stand"]``.
- Beim Eingang (``schritt`` – erster Schritt jeder Verarbeitung): Ist ein PDF gesperrt, probiert der Assistent die
  Passwörter der Reihe nach (pdf_schutz.entsperren). Passt eins, ersetzt die Fassung ohne Passwort die Datei im
  Eingang – Drive und Paperless bekommen nur sie. Lag die Datei schon im Import-Ordner (Quelle „drive“), wird sie dort
  ersetzt, wenn sie noch genau so daliegt. Kam sie direkt in Paperless an, lädt der Assistent die Fassung ohne Passwort
  hoch; sobald Paperless sie hat, kommt die alte in den Papierkorb (``ersetzen``). Passt keins, wartet das Dokument
  (Status „fehler“, ``pdf_schutz.status`` „gesperrt“): Ein neu hinterlegtes Passwort versucht es gleich noch einmal,
  „Ohne Entsperren weiter“ (``wiederholen`` mit ``ohne_entsperren``) verarbeitet es mit Passwort wie bisher.
- Bestehende Dokumente (Dienst ``entsperren``, Knopf an der Vorschau „PDF mit Passwort“): Original laden,
  entsperren, als neues Dokument anlegen (Quelle „entsperrt“). Sobald Paperless die neue Fassung hat, übernimmt sie
  Titel, Absender, Typ und Tags der alten (was noch leer ist), und die alte kommt überall weg – wie „Dokument überall
  löschen“ (Paperless-Papierkorb, die eigene Datei in Drive, der Eintrag hier).
- Dokumente, die schon in Paperless sind, fasst der Eingangs-Schritt nie an – nur dieser Dienst. Beim Altbestand
  (einmalige Durchsicht von Paperless, ``dok["altbestand"]``) steht nur ein Hinweis am Dokument (Status „altbestand“);
  neu eingelesen bleibt er Altbestand (nur Paperless, keine Kopie nach Drive).

``dok["pdf_schutz"]``: status entsperrt | gesperrt | ohne | altbestand, zeit, passwort (Kennung), name, sha256_vorher, signiert,
grund und fehler (gesperrt), versuche, drive (ersetzt | geaendert | fehler) mit drive_fehler, ersetzt (paperless_id,
id, angaben, erledigt, text, fehler, versuche).
"""

from __future__ import annotations

from datetime import datetime
import hashlib
import logging
import secrets
from typing import Any

from homeassistant.util import dt as dt_util

from . import dateien, logik, pdf_schutz
from .const import (
    DOMAIN,
    ENTSPERREN_VERSUCHE,
    MAX_DRIVE_BYTES,
    MAX_PASSWOERTER,
    ORDNER,
    PAPERLESS_VON,
    PASSWORT_DATEI,
    QUELLE_PAPERLESS,
)
from .logik import txt
from .quellen import QuellenFehler

_LOGGER = logging.getLogger(__name__)

QUELLE_ENTSPERRT = "entsperrt"  # neu eingelesene Fassung ohne Passwort (Dienst entsperren)
ORT = "Einstellungen → „PDFs mit Passwort“"
TEXT_KEINS = ("PDF mit Passwort – es ist noch kein Passwort hinterlegt. Trag es unter " + ORT + " ein, dann geht es "
              "von selbst weiter. Oder „Ohne Entsperren weiter“: Dann kommt es mit Passwort nach Drive und Paperless, "
              "wo es niemand lesen kann.")
TEXT_FALSCH = ("PDF mit Passwort – keins der hinterlegten Passwörter passt. Trag das richtige unter " + ORT + " ein, "
               "dann geht es von selbst weiter. Oder „Ohne Entsperren weiter“: Dann kommt es mit Passwort nach Drive "
               "und Paperless, wo es niemand lesen kann.")
TEXT_FEHLER = ("PDF mit Passwort – ließ sich nicht entsperren: {grund} „Erneut versuchen“ probiert es noch einmal, "
               "„Ohne Entsperren weiter“ verarbeitet es mit Passwort.")
TEXT_DRIVE = ("Synology Drive: Die Fassung ohne Passwort ließ sich dort nicht ablegen – in Drive liegt noch die Datei "
              "mit Passwort. „Erneut versuchen“ versucht es noch einmal.")


def _iso(zeit: datetime | None = None) -> str:
    return (zeit or dt_util.now()).isoformat(timespec="seconds")


def _sha(daten: bytes) -> str:
    return hashlib.sha256(daten).hexdigest()


def _pid(wert: Any) -> int | None:
    """Paperless-Kennung aus der Eingabe (auch 4711.0) – None, wenn keine angegeben ist, 0, wenn sie nicht passt."""
    if wert in (None, ""):
        return None
    try:
        zahl = float(str(wert).strip())
    except (TypeError, ValueError, OverflowError):
        return 0
    return int(zahl) if zahl.is_integer() and zahl > 0 else 0


def angaben_uebernehmen(alt: dict[str, Any], neu: dict[str, Any]) -> dict[str, Any]:
    """Was die neu eingelesene Fassung in Paperless von der alten übernimmt: den Titel, Absender und Typ, wenn sie
    noch keinen hat, und alle Tags der alten dazu. Leer = nichts zu ändern."""
    werte: dict[str, Any] = {}
    titel = txt(alt.get("title"), 128)
    if titel and titel != txt(neu.get("title"), 128):
        werte["title"] = titel
    for feld in ("correspondent", "document_type"):
        if alt.get(feld) and not neu.get(feld):
            werte[feld] = alt[feld]
    tags_neu = [t for t in neu.get("tags") or [] if isinstance(t, int)]
    tags = tags_neu + [t for t in alt.get("tags") or [] if isinstance(t, int) and t not in tags_neu]
    if tags != tags_neu:
        werte["tags"] = tags
    felder = [f for f in alt.get("custom_fields") or [] if isinstance(f, dict) and f.get("field") is not None]
    if felder and not neu.get("custom_fields"):
        werte["custom_fields"] = [{"field": f["field"], "value": f.get("value")} for f in felder]
    return werte


class Entsperren:
    """PDFs mit Passwort – am Kern als ``schutz``."""

    def __init__(self, kern: Any) -> None:
        self.k = kern
        self.hass = kern.hass
        self._liste: list[dict[str, str]] = []  # [{id, name, wert, gesetzt}] – nur hier, nie nach außen

    # ------------------------------------------------------------ Passwörter

    @property
    def pfad(self) -> str:
        return self.hass.config.path(ORDNER, PASSWORT_DATEI)

    @property
    def st(self) -> dict[str, Any]:
        return self.k.daten.setdefault("pdf_schutz", {})

    async def async_laden(self) -> None:
        daten = await self.hass.async_add_executor_job(dateien.geheim_lesen, self.pfad)
        self._liste = self._sauber(daten.get("passwoerter"))

    @staticmethod
    def _sauber(liste: Any) -> list[dict[str, str]]:
        aus: list[dict[str, str]] = []
        for p in liste if isinstance(liste, list) else []:
            if not isinstance(p, dict):
                continue
            wert = pdf_schutz.passwort_sauber(p.get("wert"))
            kennung = str(p.get("id") or "")
            if wert is None or not kennung or any(x["id"] == kennung for x in aus):
                continue
            aus.append({"id": kennung, "name": pdf_schutz.name_sauber(p.get("name")), "wert": wert,
                        "gesetzt": str(p.get("gesetzt") or "")})
        return aus[:MAX_PASSWOERTER]

    async def _sichern(self) -> None:
        daten = {"passwoerter": self._liste} if self._liste else None  # leer: Datei löschen
        await self.hass.async_add_executor_job(dateien.geheim_schreiben, self.pfad, daten)

    def paare(self) -> list[tuple[str, str]]:
        """[(Kennung, Passwort)] in der Reihenfolge, in der sie probiert werden (das zuletzt passende zuerst)."""
        stand = self.st.get("stand") or {}
        reihe = sorted(self._liste, key=lambda p: str((stand.get(p["id"]) or {}).get("zuletzt") or ""), reverse=True)
        return [(p["id"], p["wert"]) for p in reihe]

    @property
    def anzahl(self) -> int:
        return len(self._liste)

    def anzeige(self) -> list[dict[str, Any]]:
        """Für die Karte – ohne die Passwörter selbst."""
        stand = self.st.get("stand") or {}
        return [{"id": p["id"], "name": p["name"], "gesetzt": p["gesetzt"],
                 "anzahl": int((stand.get(p["id"]) or {}).get("anzahl") or 0),
                 "zuletzt": str((stand.get(p["id"]) or {}).get("zuletzt") or "")} for p in self._liste]

    def _name(self, kennung: str) -> str:
        return next((p["name"] for p in self._liste if p["id"] == kennung), "")

    def _benutzt(self, kennung: str) -> None:
        e = self.st.setdefault("stand", {}).setdefault(kennung, {})
        e.update(anzahl=int(e.get("anzahl") or 0) + 1, zuletzt=_iso())

    async def dienst_passwort(self, daten: dict[str, Any]) -> dict[str, Any]:
        """Dienst pdf_passwort: aktion neu (id + wert mit dem Einmalschlüssel, bezeichnung) oder entfernen (kennung)."""
        aktion = str(daten.get("aktion") or "neu")
        if aktion == "entfernen":
            kennung = str(daten.get("kennung") or "")
            if not any(p["id"] == kennung for p in self._liste):
                return {"ok": False, "fehler": "Dieses Passwort gibt es nicht (mehr)."}
            self._liste = [p for p in self._liste if p["id"] != kennung]
            (self.st.get("stand") or {}).pop(kennung, None)
            await self._sichern()
            self.k._speichern()  # noqa: SLF001
            _LOGGER.info("peBs Assistent: ein Passwort für PDFs entfernt (noch %s)", len(self._liste))
            return {"ok": True, "passwoerter": self.anzeige()}
        if aktion != "neu":
            return {"ok": False, "fehler": "aktion: neu oder entfernen."}
        block = self.k.schluessel_nehmen(daten.get("id"))
        if block is None:
            return {"ok": False, "fehler": "Die Eingabe ist abgelaufen – bitte noch einmal speichern."}
        passwort = pdf_schutz.passwort_sauber(logik.entschluesseln(daten.get("wert"), block, "utf-8"))
        if passwort is None:
            return {"ok": False, "fehler": f"Das Passwort muss 1 bis {pdf_schutz.MAX_PASSWORT} Zeichen haben (ohne "
                                           "Zeilenumbruch)."}
        name = pdf_schutz.name_sauber(daten.get("bezeichnung"))
        if any(p["wert"] == passwort for p in self._liste):
            return {"ok": True, "hinweis": "Dieses Passwort ist schon hinterlegt.", "passwoerter": self.anzeige(),
                    "versucht": 0}
        if len(self._liste) >= MAX_PASSWOERTER:
            return {"ok": False, "fehler": f"Es sind schon {MAX_PASSWOERTER} Passwörter hinterlegt – erst eins "
                                           "entfernen."}
        self._liste.append({"id": secrets.token_hex(4), "name": name, "wert": passwort, "gesetzt": _iso()})
        await self._sichern()
        _LOGGER.info("peBs Assistent: Passwort für PDFs hinterlegt (jetzt %s)", len(self._liste))
        versucht = await self.gesperrte_wiederholen()
        self.k._speichern()  # noqa: SLF001
        return {"ok": True, "passwoerter": self.anzeige(), "versucht": versucht}

    async def gesperrte_wiederholen(self) -> int:
        """Gesperrte Dokumente mit den jetzigen Passwörtern noch einmal versuchen (wie „Erneut versuchen“)."""
        ids = [d["id"] for d in self.k.daten["dokumente"].values()
               if (d.get("pdf_schutz") or {}).get("status") == "gesperrt"]
        for kennung in ids:
            await self.k._wiederholen({"id": kennung})  # noqa: SLF001
        return len(ids)

    # ------------------------------------------------------------ Eingang

    async def schritt(self, dok: dict[str, Any]) -> bool:
        """Erster Schritt der Verarbeitung: ein gesperrtes PDF entsperren. False = keins der Passwörter passt – das
        Dokument wartet (Status „fehler“), Drive und Paperless bekommen nichts."""
        s = dok.get("pdf_schutz") if isinstance(dok.get("pdf_schutz"), dict) else {}
        if dok.get("art_fest") or s.get("status") == "ohne":
            return True
        if s.get("status") == "entsperrt":
            if s.get("drive") == "fehler":
                await self._drive_ersetzen(dok, s)
            return True
        if dok.get("altbestand"):  # bleibt in Paperless, wie es ist – nur ein Hinweis; neu einlesen per Knopf
            await self._altbestand_markieren(dok)
            return True
        schritte = dok.get("schritte") or {}
        paperless, drive = schritte.get("paperless") or {}, schritte.get("drive") or {}
        if paperless.get("ok") or paperless.get("kennung") or (drive.get("ok") and not drive.get("vorhanden")):
            return True  # schon in Paperless bzw. Drive (oder unterwegs dorthin) – das macht nur „neu einlesen“
        if logik.endung(str(dok.get("name") or "")) != ".pdf" or not dok.get("lokal"):
            return True
        if not await self.hass.async_add_executor_job(dateien.vorhanden, dok["lokal"]):
            return True
        inhalt = await self.hass.async_add_executor_job(dateien.lesen, dok["lokal"])
        erg = await self.hass.async_add_executor_job(pdf_schutz.entsperren, inhalt, self.paare())
        if erg["status"] in ("offen", "unlesbar"):  # unlesbar: ob es ein Passwort hat, ist unklar – weiter wie bisher
            if s:
                dok.pop("pdf_schutz", None)
            return True
        if erg["status"] == "entsperrt":
            await self._uebernehmen(dok, inhalt, erg)
            return True
        text = TEXT_FEHLER.format(grund=erg["fehler"] or "unbekannter Grund.") if erg["status"] == "fehler" else (
            TEXT_FALSCH if self._liste else TEXT_KEINS)
        dok["pdf_schutz"] = {"status": "gesperrt", "zeit": _iso(), "grund": erg["status"], "fehler": erg["fehler"],
                             "versuche": int(s.get("versuche") or 0) + 1, "sha256_vorher": _sha(inhalt)}
        dok.update(status="fehler", fehler=text)
        _LOGGER.info("peBs Assistent: %s ist ein PDF mit Passwort – %s", dok["id"],
                     "keins der Passwörter passt" if erg["status"] == "falsch" else erg["fehler"])
        return False

    async def _altbestand_markieren(self, dok: dict[str, Any]) -> None:
        """Altbestand (einmalige Durchsicht von Paperless): Hat das PDF ein Passwort, steht das am Dokument – mit dem
        Weg „Entsperren und neu einlesen“. Automatisch ersetzt wird dort nichts."""
        if dok.get("pdf_schutz") or logik.endung(str(dok.get("name") or "")) != ".pdf" or not dok.get("lokal"):
            return
        if not await self.hass.async_add_executor_job(dateien.vorhanden, dok["lokal"]):
            return
        inhalt = await self.hass.async_add_executor_job(dateien.lesen, dok["lokal"])
        if await self.hass.async_add_executor_job(pdf_schutz.braucht_passwort, inhalt):
            dok["pdf_schutz"] = {"status": "altbestand", "zeit": _iso(), "sha256_vorher": _sha(inhalt)}

    async def _uebernehmen(self, dok: dict[str, Any], vorher: bytes, erg: dict[str, Any]) -> None:
        """Die Fassung ohne Passwort ersetzt die Datei im Eingang; Drive bzw. Paperless folgen."""
        neu: bytes = erg["daten"]
        await self.hass.async_add_executor_job(dateien.schreiben, dok["lokal"], neu)
        s: dict[str, Any] = {"status": "entsperrt", "zeit": _iso(), "passwort": erg["passwort"],
                             "name": self._name(erg["passwort"]), "sha256_vorher": _sha(vorher),
                             "signiert": bool(erg.get("signiert"))}
        dok.update(pdf_schutz=s, groesse=len(neu), sha256=_sha(neu))
        if str(dok.get("fehler") or "").startswith("PDF mit Passwort"):
            dok["fehler"] = ""
        self._benutzt(erg["passwort"])
        _LOGGER.info("peBs Assistent: PDF %s mit einem hinterlegten Passwort entsperrt", dok["id"])
        if dok.get("quelle") == "drive" and dok.get("drive_pfad"):
            await self._drive_ersetzen(dok, s)  # lag schon im Import-Ordner
        if dok.get("quelle") == QUELLE_PAPERLESS and dok.get("paperless_id"):
            # kam direkt in Paperless an: die Fassung ohne Passwort hochladen, die alte danach in den Papierkorb
            s["ersetzt"] = {"paperless_id": int(dok["paperless_id"])}
            dok["paperless_id"] = None
            dok.setdefault("schritte", {})["paperless"] = {}
        self.k._speichern()  # noqa: SLF001

    async def _drive_ersetzen(self, dok: dict[str, Any], s: dict[str, Any]) -> None:
        """Die Datei mit Passwort in Drive durch die Fassung ohne ersetzen – nur, wenn dort noch genau sie liegt."""
        wd = self.k._webdav()  # noqa: SLF001
        if wd is None:
            return
        try:
            inhalt = await self.k._lokale_datei(dok)  # noqa: SLF001
            if not inhalt:
                raise QuellenFehler("Die Fassung ohne Passwort ist hier nicht mehr vorhanden.")
            async with self.k._sem:  # noqa: SLF001 – nicht gleichzeitig einsortieren
                pfad = str(dok.get("drive_pfad") or "")
                jetzt_da = _sha(await wd.laden(pfad, MAX_DRIVE_BYTES))
                if jetzt_da == _sha(inhalt):
                    s["drive"] = "ersetzt"
                elif jetzt_da != s.get("sha256_vorher"):
                    s["drive"] = "geaendert"  # hat inzwischen jemand geändert – bleibt, wie es ist
                else:
                    ordner, name = pfad.rsplit("/", 1)
                    if ordner.rstrip("/") == self.k.import_ordner.rstrip("/"):
                        self.k.post.eigene_datei(name)  # die neue Fassung nicht als neue Datei importieren
                    await wd.hochladen(pfad, inhalt, "application/pdf")
                    s["drive"] = "ersetzt"
        except QuellenFehler as err:
            s.update(drive="fehler", drive_fehler=str(err)[:200])
            dok["warnung"] = TEXT_DRIVE
            return
        s.pop("drive_fehler", None)
        if dok.get("warnung") == TEXT_DRIVE:
            dok["warnung"] = ""

    @staticmethod
    def ohne_entsperren(dok: dict[str, Any]) -> bool:
        """„Ohne Entsperren weiter“: ein gesperrtes Dokument mit Passwort verarbeiten wie bisher."""
        s = dok.get("pdf_schutz") if isinstance(dok.get("pdf_schutz"), dict) else {}
        if s.get("status") != "gesperrt":
            return False
        s.update(status="ohne", zeit=_iso())
        return True

    # ------------------------------------------------------------ alte Fassung wegräumen

    async def ersetzen(self, dok: dict[str, Any]) -> None:
        """Nach Paperless: Hat die Fassung ohne Passwort eine alte mit Passwort ersetzt, kommt die alte überall weg
        (Paperless-Papierkorb, eigene Datei in Drive, ihr Eintrag hier) – vorher übernimmt die neue in Paperless ihre
        Angaben (nur beim Neu-Einlesen)."""
        s = dok.get("pdf_schutz") if isinstance(dok.get("pdf_schutz"), dict) else {}
        e = s.get("ersetzt") if isinstance(s.get("ersetzt"), dict) else None
        if not e or e.get("erledigt") or int(e.get("versuche") or 0) >= ENTSPERREN_VERSUCHE:
            return
        if not ((dok.get("schritte") or {}).get("paperless") or {}).get("ok") or not dok.get("paperless_id"):
            return
        pl = self.k._paperless()  # noqa: SLF001
        if pl is None:
            return
        neu_pid = int(dok["paperless_id"])
        alt_pid = _pid(e.get("paperless_id")) or None
        alt_dok = self.k._dok(e.get("id")) if e.get("id") else None  # noqa: SLF001
        if alt_dok is not None and alt_dok.get("paperless_id"):
            if alt_pid and int(alt_dok["paperless_id"]) != alt_pid:
                alt_dok = None  # gehört inzwischen zu einem anderen Paperless-Dokument – nur die alte Kennung weg
            else:
                alt_pid = int(alt_dok["paperless_id"])
        if alt_pid == neu_pid or (alt_dok is not None and alt_dok is dok):  # Paperless hält beide für dasselbe Dokument – nichts löschen
            e.update(erledigt=_iso(), text="In Paperless ist es dasselbe Dokument – nichts gelöscht.")
            return
        if alt_pid and e.get("angaben"):
            try:
                werte = angaben_uebernehmen(await pl.dokument(alt_pid), await pl.dokument(neu_pid))
                if werte:
                    await pl.aendern(neu_pid, werte)
            except QuellenFehler as err:  # die Auswertung trägt ohnehin ein – nur ein Komfort
                _LOGGER.debug("Angaben von Paperless #%s nicht übernommen: %s", alt_pid, err)
        daten: dict[str, Any] = {"herkunft": DOMAIN}
        if alt_pid:
            daten["paperless_id"] = alt_pid
        if alt_dok is not None:
            daten["id"] = alt_dok["id"]
        if len(daten) == 1:  # weder in Paperless noch hier noch etwas da
            e.update(erledigt=_iso(), text="")
            self.k._speichern()  # noqa: SLF001
            return
        erg = await self.k._ueberall_loeschen(daten)  # noqa: SLF001
        if erg.get("ok"):
            e.update(erledigt=_iso(), text=txt(erg.get("text"), 300), fehler="")
            if str(dok.get("warnung") or "").startswith("Die alte Fassung mit Passwort"):
                dok["warnung"] = ""
            _LOGGER.info("peBs Assistent: alte Fassung mit Passwort ersetzt (Paperless %s → %s)", alt_pid, neu_pid)
        else:
            e.update(versuche=int(e.get("versuche") or 0) + 1, fehler=txt(erg.get("fehler"), 300))
            dok["warnung"] = (f"Die alte Fassung mit Passwort ist noch da ({e['fehler']})"
                              + (f" – bitte selbst löschen: Paperless #{alt_pid}." if alt_pid else "."))
        self.k._speichern()  # noqa: SLF001

    async def nachholen(self) -> None:
        """Takt: alte Fassungen, deren Wegräumen nicht geklappt hat, noch einmal (höchstens ENTSPERREN_VERSUCHE)."""
        for dok in list(self.k.daten["dokumente"].values()):
            e = (dok.get("pdf_schutz") or {}).get("ersetzt") if isinstance(dok.get("pdf_schutz"), dict) else None
            if isinstance(e, dict) and not e.get("erledigt") and dok["id"] not in self.k._laufend:  # noqa: SLF001
                await self.ersetzen(dok)

    # ------------------------------------------------------------ bestehende Dokumente neu einlesen

    def _unterwegs(self, pid: int | None, kennung: str | None) -> dict[str, Any] | None:
        for d in self.k.daten["dokumente"].values():
            e = (d.get("pdf_schutz") or {}).get("ersetzt") if isinstance(d.get("pdf_schutz"), dict) else None
            if isinstance(e, dict) and not e.get("erledigt") and (
                    (pid and _pid(e.get("paperless_id")) == pid) or (kennung and e.get("id") == kennung)):
                return d
        return None

    async def dienst_entsperren(self, daten: dict[str, Any]) -> dict[str, Any]:
        """Dienst entsperren: ein Dokument mit Passwort (id im Assistenten und/oder paperless_id) entsperren und neu
        einlesen. Die alte Fassung kommt überall weg, sobald Paperless die neue hat."""
        kennung = txt(daten.get("id"), 40)
        dok = self.k._dok(kennung) if kennung else None  # noqa: SLF001
        if kennung and dok is None:
            return {"ok": False, "fehler": "Unbekannte Dokument-Kennung."}
        pid = _pid(daten.get("paperless_id"))
        if pid == 0:
            return {"ok": False, "fehler": "paperless_id: bitte die Kennung des Dokuments in Paperless (eine Zahl)."}
        if dok is None and pid:
            dok = next((d for d in self.k.daten["dokumente"].values() if _pid(d.get("paperless_id")) == pid), None)
        if dok is not None and dok.get("paperless_id"):
            if pid and pid != int(dok["paperless_id"]):
                return {"ok": False, "fehler": "id und paperless_id gehören zu verschiedenen Dokumenten."}
            pid = int(dok["paperless_id"])
        if dok is None and not pid:
            return {"ok": False, "fehler": "Welches Dokument? id oder paperless_id fehlt."}
        if not self._liste:
            return {"ok": False, "fehler": f"Es ist noch kein Passwort hinterlegt – unter {ORT} eintragen."}
        if (schon := self._unterwegs(pid, dok["id"] if dok else None)) is not None:
            return {"ok": True, "id": schon["id"], "text": "Wird schon neu eingelesen."}
        s = (dok or {}).get("pdf_schutz") if isinstance((dok or {}).get("pdf_schutz"), dict) else {}
        if dok is not None and s.get("status") == "gesperrt":  # wartet noch – wie „Erneut versuchen“
            await self.k._wiederholen({"id": dok["id"]})  # noqa: SLF001
            return {"ok": True, "id": dok["id"], "text": "Wird mit den hinterlegten Passwörtern noch einmal versucht."}
        pl = self.k._paperless()  # noqa: SLF001
        inhalt: bytes | None = None
        name, titel, von = "", "", PAPERLESS_VON
        try:
            if dok is not None:
                inhalt = await self.k._lokale_datei(dok)  # noqa: SLF001
                name, titel = str(dok.get("name") or ""), str(dok.get("titel_eingabe") or "")
                von = str(dok.get("von") or "") or von
            if not inhalt and pid and pl is not None:
                inhalt, _typ, _name = await pl.laden(pid, original=True)
            if not name and pid and pl is not None:
                x = await pl.dokument(pid)
                titel = txt(x.get("title"), 120)
                name = logik.paperless_dateiname(x.get("original_file_name"), titel, x.get("mime_type"))
        except QuellenFehler as err:
            return {"ok": False, "fehler": f"Paperless: {err}"}
        if not inhalt:
            return {"ok": False, "fehler": "Die Datei ist weder hier noch in Paperless zu finden."}
        erg = await self.hass.async_add_executor_job(pdf_schutz.entsperren, inhalt, self.paare())
        if erg["status"] == "offen":
            return {"ok": False, "fehler": "Dieses PDF hat kein Passwort – nichts zu entsperren."}
        if erg["status"] == "unlesbar":
            return {"ok": False, "fehler": erg["fehler"]}
        if erg["status"] == "falsch":
            return {"ok": False, "fehler": f"Keins der hinterlegten Passwörter passt – bitte das richtige unter {ORT} "
                                           "eintragen."}
        if erg["status"] != "entsperrt":
            return {"ok": False, "fehler": erg["fehler"] or "Ließ sich nicht entsperren."}
        self._benutzt(erg["passwort"])
        name = logik.dateiname_sauber(name or "Dokument", ".pdf")
        zusatz: dict[str, Any] = {"pdf_schutz": {
            "status": "entsperrt", "zeit": _iso(), "passwort": erg["passwort"], "name": self._name(erg["passwort"]),
            "sha256_vorher": _sha(inhalt), "signiert": bool(erg.get("signiert")),
            "ersetzt": {"paperless_id": pid, "id": dok["id"] if dok else None, "angaben": True}}}
        if dok is not None and dok.get("altbestand"):  # bleibt Altbestand: nur in Paperless, keine Kopie nach Drive
            zusatz["altbestand"] = True
        neu = await self.k._anlegen(  # noqa: SLF001
            erg["daten"], name, titel, von, quelle=QUELLE_ENTSPERRT,
            ziel=str((dok or {}).get("ziel_hinweis") or ""), herkunft=(dok or {}).get("herkunft"), zusatz=zusatz)
        _LOGGER.info("peBs Assistent: %s entsperrt und als %s neu eingelesen", dok["id"] if dok else f"#{pid}",
                     neu["id"])
        return {"ok": True, "id": neu["id"],
                "text": "Entsperrt – die Fassung ohne Passwort wird neu eingelesen. Sobald Paperless sie hat, kommt "
                        "die alte mit Passwort in den Papierkorb von Paperless."}

    # ------------------------------------------------------------ Diagnose

    @staticmethod
    def diagnose(dok: dict[str, Any]) -> dict[str, Any] | None:
        s = dok.get("pdf_schutz") if isinstance(dok.get("pdf_schutz"), dict) else None
        if not s:
            return None
        e = s.get("ersetzt") if isinstance(s.get("ersetzt"), dict) else {}
        return {"status": s.get("status"), "zeit": s.get("zeit"), "grund": s.get("grund"), "drive": s.get("drive"),
                "ersetzt": {"paperless_id": e.get("paperless_id"), "erledigt": e.get("erledigt"),
                            "fehler": e.get("fehler")} if e else None}
