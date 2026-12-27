"""Gemeinsame Hilfen: Attrappen laden, Home Assistant mit Paperless und WebDAV aufbauen, Dienste aufrufen.

Paperless und WebDAV sind hier kleine Nachbauten im Speicher (``FakePaperless``, ``FakeWebDav``); alle Beispieldaten
sind frei erfunden.
"""

from __future__ import annotations

from datetime import timedelta, timezone
from email.utils import format_datetime
import hashlib
from pathlib import Path
import sys
from typing import Any

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import ha_attrappe  # noqa: E402

ha_attrappe.installieren()

PAKET = Path(__file__).resolve().parents[1] / "custom_components" / "pebs_assistent"
TOKEN = "sk-ant-oat01-" + "A1b2C3d4E5" * 8
ROUTINE = "trig_01TestAufgabe0000000000"


class FakePaperless:
    """Paperless im Speicher: Dokumente, Namen, Verarbeitungen."""

    def __init__(self) -> None:
        from custom_components.pebs_assistent import quellen  # noqa: PLC0415

        self.quellen = quellen
        self.url = "http://paperless.test:8000"
        self.namen_daten: dict[str, dict[str, int]] = {
            "correspondents": {"Stadtwerke Musterstadt": 3},
            "document_types": {"Rechnung": 5, "Bescheid": 6},
            "tags": {"Haus": 7, "Steuer": 8},
        }
        self.dokumente: dict[int, dict[str, Any]] = {}
        self.aufgaben: dict[str, list[dict[str, Any]]] = {}
        self.gesendet: list[dict[str, Any]] = []
        self.notizen: list[tuple[int, str]] = []
        self.geaendert: list[tuple[int, dict[str, Any]]] = []
        self.daten_gesetzt: list[tuple[int, str]] = []
        self.geloescht: list[int] = []
        self.angelegt: list[tuple[str, str, bool]] = []
        self.text = "Musterstadt Stadtwerke\nRechnung Nr. 4711 vom 01.12.2026\nBetrag 123,45 EUR zahlbar bis 20.12.2026"
        self.naechste_id = 100
        self.naechste_name = 200
        self.modus = "ok"  # ok | duplikat | fehler | haengt | schlange | liest_ewig
        self.nicht_erreichbar = False
        self.uhr_schritt_min = 0  # so viele Minuten vergehen bei jeder Nachfrage zur Verarbeitung
        self.suchen_aufrufe: list[dict[str, Any]] = []
        self.neu_aufrufe: list[dict[str, Any]] = []
        self.laden_fehler: set[int] = set()  # Originale, deren Laden fehlschlägt
        self.geladen: list[int] = []
        self.posteingang: set[int] = set()  # Kennungen der Posteingangs-Tags
        self.papierkorb: dict[int, dict[str, Any]] = {}
        self.notiz_texte: dict[int, list[str]] = {}
        self.archiv: bytes | None = None  # ab 1.49.0: archivierte Fassung (mit Texterkennung) neuer Dokumente
        self.felder_daten: dict[str, dict[str, Any]] = {}  # ab 1.66.0: benutzerdefinierte Felder (Steuerjahr)

    def link(self, dok_id: int | None) -> str:
        return f"{self.url}/documents/{dok_id}/details" if dok_id else ""

    def _pruefe(self) -> None:
        if self.nicht_erreichbar:
            raise self.quellen.QuellenFehler("Paperless nicht erreichbar (Test).")

    async def pruefen(self) -> dict[str, Any]:
        self._pruefe()
        return {"ok": True, "tags": len(self.namen_daten["tags"])}

    async def namen(self, art: str) -> dict[str, int]:
        self._pruefe()
        return dict(self.namen_daten[art])

    async def anlegen(self, art: str, name: str, *, auto: bool) -> int:
        self._pruefe()
        self.naechste_name += 1
        self.namen_daten[art][name] = self.naechste_name
        self.angelegt.append((art, name, auto))
        return self.naechste_name

    async def senden(self, daten: bytes, dateiname: str, mime: str, titel: str, tags: list[int]) -> str:
        self._pruefe()
        kennung = f"task-{len(self.gesendet) + 1}"
        self.gesendet.append({"daten": daten, "datei": dateiname, "mime": mime, "titel": titel, "tags": tags})
        if self.modus == "duplikat":
            self.dokumente[42] = {"id": 42, "title": "Alt", "content": self.text, "tags": [7]}
            self.aufgaben[kennung] = [{"task_id": kennung, "status": "FAILURE",
                                       "result": f"Not consuming {dateiname}: It is a duplicate of Alt (#42)."}]
        elif self.modus == "fehler":
            self.aufgaben[kennung] = [{"task_id": kennung, "status": "FAILURE", "result": "Kaputte Datei"}]
        elif self.modus == "haengt":
            self.aufgaben[kennung] = [{"task_id": kennung, "status": "PENDING"}]
        elif self.modus == "liest_ewig":
            self.aufgaben[kennung] = [{"task_id": kennung, "status": "STARTED"}]
        elif self.modus == "schlange":  # Paperless 3: klein geschriebener Status, Kennung in related_document_ids
            self.naechste_id += 1
            nr = self.naechste_id
            self.dokumente[nr] = {"id": nr, "title": titel, "content": self.text, "tags": list(tags),
                                  "page_count": 2}
            self.aufgaben[kennung] = [{"task_id": kennung, "status": "pending"} for _ in range(3)] + [
                {"task_id": kennung, "status": "started"},
                {"task_id": kennung, "status": "success", "related_document_ids": [nr],
                 "result_data": {"document_id": nr}}]
        elif self.modus == "ohne_kennung":
            self.naechste_id += 1
            nr = self.naechste_id
            self.dokumente[nr] = {"id": nr, "title": titel, "content": self.text, "tags": list(tags),
                                  "md5": hashlib.md5(daten).hexdigest()}
            self.aufgaben[kennung] = [{"task_id": kennung, "status": "SUCCESS", "result": "Erfolg", "related_document":
                                       None}]
        else:
            self.naechste_id += 1
            nr = self.naechste_id
            self.dokumente[nr] = {"id": nr, "title": titel, "content": self.text, "tags": list(tags),
                                  "correspondent": 3, "document_type": None, "created": "2026-12-07",
                                  "page_count": 1, "datei": daten,
                                  "original_md5": hashlib.md5(daten).hexdigest()}  # noqa: S324
            if self.archiv is not None:
                self.dokumente[nr]["archiv"] = self.archiv
            self.aufgaben[kennung] = [{"task_id": kennung, "status": "STARTED"},
                                      {"task_id": kennung, "status": "SUCCESS", "related_document": str(nr)}]
        return kennung

    async def verarbeitung(self, kennung: str) -> dict[str, Any] | None:
        if self.uhr_schritt_min:
            ha_attrappe.UHR.vor(minutes=self.uhr_schritt_min)
        self._pruefe()
        if self.modus == "haengt":
            ha_attrappe.UHR.vor(minutes=5)
        liste = self.aufgaben.get(kennung) or []
        return liste.pop(0) if len(liste) > 1 else (liste[0] if liste else None)

    async def suche_neu(self, dateiname: str, titel: str, seit: str) -> int | None:
        if not getattr(self, "titelsuche", False):
            return None
        return next((nr for nr, d in self.dokumente.items() if d.get("title") == titel), None)

    async def suche_pruefsumme(self, *werte: str) -> int | None:
        self._pruefe()
        return next((nr for nr, d in self.dokumente.items() if d.get("md5") and d.get("md5") in werte), None)

    async def suchen(self, *, text: str = "", filter: dict[str, Any] | None = None, anzahl: int = 5  # noqa: A002
                     ) -> list[dict[str, Any]]:
        self._pruefe()
        self.suchen_aufrufe.append({"text": text, "filter": dict(filter or {}), "anzahl": anzahl})
        aus = []
        for nr, d in sorted(self.dokumente.items(), reverse=True):
            inhalt = str(d.get("content") or "").lower()
            if text and not all(w.lower().strip('"') in inhalt for w in text.split()):
                continue
            typ = (filter or {}).get("document_type__id")
            if typ is not None and d.get("document_type") != typ:
                continue
            teil = (filter or {}).get("content__icontains")
            if teil and str(teil).lower() not in inhalt:
                continue
            erstellt = str(d.get("created") or "2026-09-30")[:10]
            if (filter or {}).get("created__date__gte") and erstellt < filter["created__date__gte"]:
                continue
            if (filter or {}).get("created__date__lte") and erstellt > filter["created__date__lte"]:
                continue
            aus.append({"id": nr, "title": d.get("title"), "created": d.get("created") or "2026-09-30",
                        "document_type": d.get("document_type"), "correspondent": d.get("correspondent"),
                        "tags": d.get("tags") or [], "content": d.get("content") or "", "page_count": 1})
        return aus[:anzahl]

    async def uebersicht(self, art: str) -> list[dict[str, Any]]:
        self._pruefe()
        feld = {"correspondents": "correspondent", "document_types": "document_type"}.get(art)
        return [{"name": n, "id": nr, "anzahl": sum(1 for d in self.dokumente.values() if feld and d.get(feld) == nr)}
                for n, nr in sorted(self.namen_daten[art].items(), key=lambda x: x[0].lower())]

    async def liste(self, *, filter: dict[str, Any], seite: int = 1, anzahl: int = 25  # noqa: A002
                    ) -> tuple[int, list[dict[str, Any]]]:
        self._pruefe()
        self.listen_aufrufe = [*getattr(self, "listen_aufrufe", []), {"filter": dict(filter), "seite": seite,
                                                                       "anzahl": anzahl}]
        nur = {int(x) for x in str(filter.get("id__in") or "").split(",") if x}
        aus = []
        for nr, d in sorted(self.dokumente.items()):
            if filter.get("correspondent__isnull") and d.get("correspondent") is not None:
                continue
            if filter.get("document_type__isnull") and d.get("document_type") is not None:
                continue
            if filter.get("is_tagged") == "0" and d.get("tags"):
                continue
            if filter.get("document_type__id") is not None and d.get("document_type") != filter["document_type__id"]:
                continue
            if nur and nr not in nur:
                continue
            teil = filter.get("content__icontains")
            if teil and str(teil).lower() not in str(d.get("content") or "").lower():
                continue
            aus.append({"id": nr, "title": d.get("title"), "created": d.get("created") or "2026-09-30",
                        "added": d.get("added") or "2026-12-07T09:30:00+01:00",
                        "original_file_name": d.get("original_file_name") or f"{d.get('title')}.pdf",
                        "correspondent": d.get("correspondent"), "document_type": d.get("document_type"),
                        "tags": d.get("tags") or [], "content": d.get("content") or "",
                        "page_count": d.get("page_count") or 1})
        if filter.get("ordering") == "-id":
            aus.reverse()
        start = (seite - 1) * anzahl
        return len(aus), aus[start:start + anzahl]

    async def dokument(self, dok_id: int) -> dict[str, Any]:
        self._pruefe()
        if dok_id not in self.dokumente:
            raise self.quellen.QuellenFehler(f"Dokument {dok_id} fehlt")
        return dict(self.dokumente[dok_id])

    async def gibt_es(self, dok_id: int) -> bool:
        self._pruefe()
        return dok_id in self.dokumente

    async def aendern(self, dok_id: int, werte: dict[str, Any]) -> dict[str, Any]:
        self._pruefe()
        self.geaendert.append((dok_id, dict(werte)))
        self.dokumente[dok_id].update(werte)
        return self.dokumente[dok_id]

    async def datum_setzen(self, dok_id: int, datum: str) -> None:
        self.daten_gesetzt.append((dok_id, datum))

    async def notiz(self, dok_id: int, text: str) -> bool:
        self.notizen.append((dok_id, text))
        return True

    async def tags_setzen(self, dok_id: int, dazu: list[int], weg: list[int]) -> None:
        tags = [t for t in self.dokumente[dok_id].get("tags") or [] if t not in weg]
        tags += [t for t in dazu if t not in tags]
        self.dokumente[dok_id]["tags"] = tags

    async def felder(self) -> dict[str, dict[str, Any]]:
        """Benutzerdefinierte Felder (ab 1.66.0): Name → {id, data_type}."""
        self._pruefe()
        return {n: dict(f) for n, f in self.felder_daten.items()}

    async def feld_anlegen(self, name: str, data_type: str = "integer") -> dict[str, Any]:
        self._pruefe()
        self.naechste_name += 1
        self.felder_daten[name] = {"id": self.naechste_name, "data_type": data_type}
        self.angelegt.append(("custom_fields", name, False))
        return dict(self.felder_daten[name])

    async def steuer_setzen(self, dok_id: int, *, tag: int | None, tag_an: bool, feld: int | None,
                            wert: Any) -> dict[str, Any]:
        """Wie Paperless.steuer_setzen – über aendern, damit Tests die Änderungen in geaendert sehen."""
        self._pruefe()
        d = self.dokumente[dok_id]
        tags = list(d.get("tags") or [])
        werte: dict[str, Any] = {}
        vorher = tag is not None and tag in tags
        if tag is not None:
            neu = tags + [tag] if tag_an and not vorher else [t for t in tags if t != tag] if not tag_an else tags
            if neu != tags:
                werte["tags"] = neu
        if feld is not None:
            felder = [dict(f) for f in d.get("custom_fields") or []]
            alt = next((f for f in felder if f["field"] == feld), None)
            if wert is None and alt is not None:
                werte["custom_fields"] = [f for f in felder if f["field"] != feld]
            elif wert is not None and alt is None:
                werte["custom_fields"] = [*felder, {"field": feld, "value": wert}]
            elif wert is not None and alt is not None and alt.get("value") != wert:
                werte["custom_fields"] = [{**f, "value": wert} if f["field"] == feld else f for f in felder]
        if werte:
            await self.aendern(dok_id, werte)
        return {"tag_vorher": vorher, "geaendert": bool(werte)}

    async def laden(self, dok_id: int, *, original: bool = False, vorschau: bool = False) -> tuple[bytes, str, str]:
        self._pruefe()
        if dok_id in self.laden_fehler:
            raise self.quellen.QuellenFehler(f"Paperless: Datei {dok_id} nicht abrufbar (500).")
        self.geladen.append(dok_id)
        d = self.dokumente.get(dok_id) or {}
        if not original and not vorschau and "archiv" in d:  # wie Paperless: ohne original die archivierte Fassung
            return d["archiv"], "application/pdf", "x.pdf"
        return d.get("datei", b"%PDF-1.4 test"), d.get("mime_type", "application/pdf"), "x.pdf"

    async def metadaten(self, dok_id: int) -> dict[str, Any]:
        self._pruefe()
        d = self.dokumente.get(dok_id)
        if d is None:
            return {}
        return {"original_checksum": d.get("original_md5", ""), "has_archive_version": "archiv" in d}

    def direkt(self, nr: int, titel: str, *, datei: bytes | None = None, stunden_alt: float = 1,
               original: str | None = None, mime: str = "application/pdf", tags: list[int] | None = None) -> None:
        """Test: Dokument kommt ohne den Assistenten in Paperless an (Scan-App, Mail-Regel …)."""
        hinzu = ha_attrappe.UHR.now() - timedelta(hours=stunden_alt)
        self.dokumente[nr] = {"id": nr, "title": titel, "content": self.text, "tags": list(tags or []),
                              "added": hinzu.isoformat(), "original_file_name": original if original is not None
                              else f"{titel}.pdf", "mime_type": mime,
                              "datei": datei if datei is not None else f"%PDF-1.4 {titel}".encode(), "page_count": 1}

    async def neue_dokumente(self, seit: Any, *, ohne_tag: int | None = None, maximal: int = 300
                             ) -> list[dict[str, Any]]:
        from datetime import datetime  # noqa: PLC0415

        self._pruefe()
        self.neu_aufrufe.append({"seit": seit, "ohne_tag": ohne_tag})
        aus = []
        for nr, d in sorted(self.dokumente.items(), key=lambda kv: str(kv[1].get("added") or "")):
            if not d.get("added") or datetime.fromisoformat(d["added"]) <= seit:
                continue
            if ohne_tag is not None and ohne_tag in (d.get("tags") or []):
                continue
            aus.append({"id": nr, "title": d.get("title"), "added": d["added"],
                        "original_file_name": d.get("original_file_name"), "mime_type": d.get("mime_type"),
                        "tags": list(d.get("tags") or [])})
        return aus[:maximal]

    async def loeschen(self, dok_id: int) -> None:
        self.geloescht.append(dok_id)
        if dok_id in self.dokumente:
            self.papierkorb[dok_id] = self.dokumente.pop(dok_id)

    # ---- Paperless aufräumen lassen (ab 1.39.0)
    async def posteingang_tags(self) -> set[int]:
        self._pruefe()
        return set(self.posteingang)

    async def mit_korrespondenten(self, kennungen: list[int]) -> list[dict[str, Any]]:
        self._pruefe()
        return [{"id": nr, "correspondent": d.get("correspondent"), "document_type": d.get("document_type"),
                 "tags": list(d.get("tags") or [])} for nr, d in sorted(self.dokumente.items())
                if d.get("correspondent") in kennungen]

    async def pruefsumme(self, dok_id: int) -> str:
        return str((self.dokumente.get(dok_id) or {}).get("md5") or "")

    async def notizen_lesen(self, dok_id: int) -> list[str]:
        return list(self.notiz_texte.get(dok_id, []))

    async def papierkorb_zurueck(self, kennungen: list[int]) -> None:
        self._pruefe()
        for nr in kennungen:
            if nr in self.papierkorb:
                self.dokumente[nr] = self.papierkorb.pop(nr)


class FakeWebDav:
    """WebDAV-Server im Speicher (mit Änderungszeit je Datei wie getlastmodified)."""

    def __init__(self) -> None:
        from custom_components.pebs_assistent import quellen  # noqa: PLC0415

        self.quellen = quellen
        self.ordner: set[str] = {"/home", "/home/Drive", "/home/Drive/Versicherungen",
                                 "/home/Drive/Versicherungen/Auto", "/home/Drive/Haus", "/home/Drive/#recycle"}
        self.dateien: dict[str, bytes] = {}
        self.zeiten: dict[str, str] = {}
        self.baum_aufrufe = 0
        self.kaputt = False
        self.hochgeladen: list[str] = []
        self.geladen: list[str] = []
        self.verschoben: list[tuple[str, str]] = []
        self.ordner_geloescht: list[str] = []

    @staticmethod
    def _zeit(stunden_alt: float = 0) -> str:
        zeit = ha_attrappe.UHR.now() - timedelta(hours=stunden_alt)
        return format_datetime(zeit.astimezone(timezone.utc), usegmt=True)

    def ablegen(self, pfad: str, daten: bytes, *, stunden_alt: float = 0) -> None:
        """Test: Datei „von außen“ in Drive legen (fehlende Ordner werden angelegt)."""
        teile = [t for t in pfad.strip("/").split("/")[:-1] if t]
        for i in range(1, len(teile) + 1):
            self.ordner.add("/" + "/".join(teile[:i]))
        self.dateien[pfad] = daten
        self.zeiten[pfad] = self._zeit(stunden_alt)

    def _eintrag(self, pfad: str, ordner: bool) -> dict[str, Any]:
        daten = b"" if ordner else self.dateien[pfad]
        return {"pfad": pfad, "name": pfad.rsplit("/", 1)[-1], "ordner": ordner, "groesse": len(daten),
                "geaendert": "" if ordner else self.zeiten.get(pfad, ""),
                "etag": "" if ordner else hashlib.md5(daten).hexdigest()}  # noqa: S324

    async def eintraege(self, pfad: str, tiefe: str = "1") -> list[dict[str, Any]] | None:
        self._pruefe()
        p = "/" + pfad.strip("/")
        if p in self.dateien:
            return [self._eintrag(p, False)]
        if p not in self.ordner:
            return None
        aus = [self._eintrag(p, True)]
        if tiefe == "0":
            return aus
        aus += [self._eintrag(d, False) for d in sorted(self.dateien) if d.rsplit("/", 1)[0] == p]
        aus += [self._eintrag(o, True) for o in sorted(self.ordner) if o != p and o.rsplit("/", 1)[0] == p]
        return aus

    async def laden(self, pfad: str, maximal: int) -> bytes:
        self._pruefe()
        if pfad not in self.dateien:
            raise self.quellen.QuellenFehler(f"„{pfad}“ gibt es nicht mehr.")
        self.geladen.append(pfad)
        return self.dateien[pfad]

    def _pruefe(self) -> None:
        if self.kaputt:
            raise self.quellen.QuellenFehler("WebDAV nicht erreichbar (Test).")

    async def existiert(self, pfad: str) -> bool:
        self._pruefe()
        return pfad.rstrip("/") in self.ordner or pfad in self.dateien

    async def ordner_anlegen(self, pfad: str) -> list[str]:
        self._pruefe()
        teile = [t for t in pfad.strip("/").split("/") if t]
        neu = []
        for i in range(1, len(teile) + 1):
            stueck = "/" + "/".join(teile[:i])
            if stueck not in self.ordner:
                self.ordner.add(stueck)
                neu.append(stueck)
        return neu

    async def namen(self, ordner: str) -> set[str]:
        self._pruefe()
        o = ordner.rstrip("/")
        return {p.rsplit("/", 1)[-1] for p in list(self.dateien) + list(self.ordner) if p.rsplit("/", 1)[0] == o}

    async def hochladen(self, pfad: str, daten: bytes, mime: str) -> None:
        self._pruefe()
        assert pfad.rsplit("/", 1)[0] in self.ordner, pfad
        self.dateien[pfad] = daten
        self.zeiten[pfad] = self._zeit()
        self.hochgeladen.append(pfad)

    async def verschieben(self, von: str, nach: str, ordner: bool = False) -> None:
        self._pruefe()
        if ordner:
            if nach in self.ordner or nach in self.dateien:
                raise self.quellen.ZielExistiert(nach)
            if von not in self.ordner:
                raise self.quellen.QuellenFehler("fehlt")
            assert nach.rsplit("/", 1)[0] in self.ordner, nach
            for d in [x for x in self.dateien if x.startswith(von + "/")]:
                self.dateien[nach + d[len(von):]] = self.dateien.pop(d)
                self.zeiten[nach + d[len(von):]] = self.zeiten.pop(d, "")
            for o in [x for x in self.ordner if x == von or x.startswith(von + "/")]:
                self.ordner.discard(o)
                self.ordner.add(nach + o[len(von):])
            self.verschoben.append((von, nach))
            return
        if nach in self.dateien:
            raise self.quellen.ZielExistiert(nach)
        if von not in self.dateien:
            raise self.quellen.QuellenFehler("fehlt")
        assert nach.rsplit("/", 1)[0] in self.ordner, nach
        self.dateien[nach] = self.dateien.pop(von)
        self.zeiten[nach] = self.zeiten.pop(von, "")
        self.verschoben.append((von, nach))

    async def loeschen(self, pfad: str, ordner: bool = False) -> None:
        self._pruefe()
        if ordner:  # wie WebDAV: samt Inhalt
            p = pfad.rstrip("/")
            for d in [x for x in self.dateien if x.startswith(p + "/")]:
                self.dateien.pop(d)
            self.ordner -= {o for o in self.ordner if o == p or o.startswith(p + "/")}
            self.ordner_geloescht.append(p)
            return
        self.dateien.pop(pfad, None)

    async def ordner_baum(self, wurzel: str, tiefe: int, maximal: int, ausnahmen: list[str]
                          ) -> tuple[list[str], bool]:
        self.baum_aufrufe += 1
        return sorted(o for o in self.ordner if o.startswith(wurzel.rstrip("/") + "/")), False


@pytest.fixture(autouse=True)
def _zuruecksetzen() -> None:
    from datetime import datetime  # noqa: PLC0415

    ha_attrappe.UHR.stellen(datetime(2026, 12, 7, 12, 0, tzinfo=ha_attrappe.ZEITZONE))
    ha_attrappe.SITZUNG.aufrufe.clear()
    ha_attrappe.SITZUNG.antworten.clear()


@pytest.fixture
def hass(tmp_path: Path) -> ha_attrappe.FakeHass:
    h = ha_attrappe.FakeHass(str(tmp_path))
    h.config_entries.liste.append(ha_attrappe.ConfigEntry(
        h, {}, domain="paperless_ngx", entry_id="pl1", title="Paperless",
        data={"url": "http://paperless.test:8000", "api_key": "geheim", "verify_ssl": True}))
    h.config_entries.liste.append(ha_attrappe.ConfigEntry(
        h, {}, domain="webdav", entry_id="wd1", title="Drive",
        data={"url": "https://drive.test:5006", "username": "u", "password": "p", "verify_ssl": True}))
    h.states.setzen("person.peter", "home", {"friendly_name": "Peter"})
    h.states.setzen("person.gast", "not_home", {"friendly_name": "Gast"})
    return h


@pytest.fixture
def paperless() -> FakePaperless:
    return FakePaperless()


@pytest.fixture
def webdav() -> FakeWebDav:
    return FakeWebDav()


async def einrichten(hass: ha_attrappe.FakeHass, paperless: FakePaperless | None, webdav: FakeWebDav | None,
                     optionen: dict[str, Any] | None = None) -> Any:
    """Integration wie Home Assistant einrichten und starten; liefert den Kern."""
    from custom_components import pebs_assistent  # noqa: PLC0415

    if not hass.services.has_service("pebs_assistent", "lauf"):  # andere Integrationen zählen nicht
        assert await pebs_assistent.async_setup(hass, {}) is True
    entry = ha_attrappe.ConfigEntry(hass, dict(optionen or {}))
    hass.config_entries.liste.append(entry)
    assert await pebs_assistent.async_setup_entry(hass, entry) is True
    entry.state = ha_attrappe.ConfigEntryState.LOADED
    kern = entry.runtime_data
    kern._paperless = lambda: paperless  # noqa: SLF001
    kern._webdav = lambda: webdav  # noqa: SLF001
    kern.warte_pause = 0.0
    hass.spaeter.clear()  # Start-Verzögerung nicht ausführen
    return kern


async def fertig(kern: Any) -> None:
    """Warten, bis alle Verarbeitungen durch sind."""
    import asyncio  # noqa: PLC0415

    for _ in range(200):
        aufgaben = [a for a in kern.entry.aufgaben if not a.done()]
        if not aufgaben:
            return
        await asyncio.gather(*aufgaben, return_exceptions=True)


async def dienst(hass: ha_attrappe.FakeHass, name: str, user_id: str | None = None, **daten: Any) -> Any:
    return await hass.services.async_call("pebs_assistent", name, daten, blocking=True, return_response=True,
                                          user_id=user_id)


AUSWERTUNG = {
    "art": "Rechnung",
    "titel": "Stromrechnung Dezember 2026",
    "absender": "Stadtwerke Musterstadt",
    "datum": "2026-12-01",
    "fuer": "Peter",
    "zusammenfassung": "Abrechnung für Strom. Betrag 123,45 €, zahlbar bis 20.12.2026 per Überweisung.",
    "handlung": {"stufe": "muss", "text": "Rechnung bis 20.12. überweisen."},
    "aufgaben": [{"text": "123,45 € an Stadtwerke Musterstadt überweisen", "bis": "2026-12-20", "stufe": "muss"},
                 {"text": "Zählerstand im Januar melden", "stufe": "sollte"}],
    "eckdaten": [{"name": "Betrag", "wert": "123,45 €"}, {"name": "Rechnungsnummer", "wert": "4711"},
                 {"name": "IBAN", "wert": "DE89 3704 0044 0532 0130 00"}],
    "paperless": {"titel": "Stromrechnung Dezember 2026", "korrespondent": "Stadtwerke Musterstadt",
                  "dokumenttyp": "Rechnung", "tags": ["Haus", "Gibtsnicht"], "datum": "2026-12-01"},
    "ablage": {"ordner": "Haus/Strom", "neu": True, "dateiname": "2026-12-01 Stadtwerke Musterstadt – Stromrechnung",
               "grund": "Unterordner Strom neben Haus"},
    "sicherheit": "hoch",
    "hinweis": "",
}


# ---------------------------------------------------------------- asynchrone Tests ohne Zusatzpaket


def pytest_configure(config: Any) -> None:
    config.addinivalue_line("markers", "asyncio: Test läuft in einer eigenen Ereignisschleife")


@pytest.hookimpl(tryfirst=True)
def pytest_pyfunc_call(pyfuncitem: Any) -> bool | None:
    import asyncio  # noqa: PLC0415
    import inspect  # noqa: PLC0415

    if not inspect.iscoroutinefunction(pyfuncitem.obj):
        return None
    argumente = {name: pyfuncitem.funcargs[name] for name in pyfuncitem._fixtureinfo.argnames}  # noqa: SLF001
    asyncio.run(pyfuncitem.obj(**argumente))
    return True


@pytest.fixture(autouse=True)
def _entitaeten_ohne_pause(monkeypatch: pytest.MonkeyPatch) -> None:
    """Sensoren und To-do-Liste schreiben in den Tests jede Änderung sofort (sonst höchstens alle PAUSE_S Sekunden)."""
    from custom_components.pebs_assistent import werte  # noqa: PLC0415
    monkeypatch.setattr(werte, "PAUSE_S", 0.0)
