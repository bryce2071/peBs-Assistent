"""E-Mail-Postfach des peBs Assistenten (gehört zum Kern – wie der Posteingang für Synology Drive).

Ablauf
1. Abruf alle 10 Minuten, bei jeder neuen Mail laut IMAP-Integration und auf Knopfdruck (auch aus peBs Dexcom):
   neue eingegangene Mails kommen in die Liste – Kopfzeilen, Anhänge, Vorschau. Der Text liegt in
   ``<config>/pebs_assistent/mails/<id>.txt``. Gelesen wird nur (``BODY.PEEK``), im Postfach ändert sich nichts.
2. Vorsortieren nach festen Regeln. Mails, die eine Integration selbst auswertet (Dexcom in peBs Medikamente), gehen
   gleich dorthin (Dienst ``mails_uebernehmen``) und brauchen Claude nicht.
3. Alle anderen wertet die Claude-Aufgabe aus (``offene_dokumente`` → ``mails[]`` → ``auswertung_speichern``): was
   ist es, muss oder sollte man etwas tun (Aufgaben unter „Zu tun“), Kategorie, Gmail-Label als Ablage-Vorschlag,
   welche Anhänge (oder der Mailtext) als Dokument abgelegt werden sollten und zu welcher peBs-Integration sie gehört.
4. In der Karte: zuordnen (Dexcom direkt, sonst als Dokument mit Ziel – Paperless, Drive und Weitergabe wie bei
   jedem Upload), in Gmail ablegen (Label, auf Wunsch aus dem Posteingang), gesehen, ausblenden, Rückfrage an Claude,
   als erledigt markieren, im Postfach löschen (Papierkorb) oder in den Spam-Ordner verschieben – beides nimmt die Mail
   sofort aus der Liste –, vom Newsletter abmelden (Ein-Klick über Home Assistant oder Abmeldeseite, nur nach Prüfung).
5. Spam-Prüfung: Jede Auswertung sagt spam/phishing und – wenn die Mail einen Abmelde-Weg hat – ob Abmelden
   unbedenklich ist. Mails, die vor dieser Prüfung ausgewertet wurden, prüft Claude auf Knopfdruck nach
   („Claude prüfen lassen“: nur_pruefen, Antwort pruefung statt auswertung).
6. Bei jedem Abruf (Gmail) wird nachgesehen, ob jede Mail der Liste noch in „Alle Nachrichten“ liegt, also in Gmail zu
   öffnen ist – sonst steht an der Mail, warum nicht (Papierkorb, Spam, gelöscht: m["postfach_stand"]). Solche Mails
   wertet Claude nicht mehr aus.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import datetime, timedelta
import email
from functools import partial
import ipaddress
import logging
import os
import socket
from typing import Any
from urllib.parse import urlsplit

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from . import dateien, logik, postfach
from . import mail_logik as ML
from . import steuer_logik as SL
from .const import (
    AUFBEWAHREN_TAGE,
    CONF_MAIL_AUFBEWAHREN,
    CONF_MAIL_CLAUDE,
    CONF_MAIL_UEBERNEHMEN,
    CONF_POSTFACH,
    MAIL_ABMELDUNGEN_MAX,
    MAIL_ABRUF_S,
    MAIL_AEHNLICHE_MAX,
    MAIL_AEHNLICHE_SUCHE,
    MAIL_ERSTER_ABRUF_TAGE,
    MAIL_GMAIL_MAX_SUCHEN,
    MAIL_GMAIL_NACHSEHEN_S,
    MAIL_JE_LAUF,
    MAIL_KOPF_V,
    MAIL_LABELS_S,
    MAIL_MAX,
    MAIL_MAX_JE_ABRUF,
    MAIL_NACH_ABMELDUNG_TAGE,
    MAIL_NACHLESEN_JE_ABRUF,
    MAIL_ORDNER,
    MAIL_RUHE,
    MAIL_SOFORT_PAUSE_S,
    MAIL_SPEICHER,
    MAIL_TEXT_MAX,
    MAIL_UEBERLAPPUNG_S,
    MAIL_VOR_PLAN_S,
    MAIL_WERBUNG_TAGE,
    MAIL_ZIELE,
    MAX_DATEI_BYTES,
    MAX_SOFORT_JE_MAIL,
    ORDNER,
    SIGNAL_NEU,
    VERSION,
    ZIEL_DOKUMENT,
    ZIELE,
)
from .nach_start import async_call_later, async_track_time_interval
from .logik import datum_sauber, handlung_gesamt, naechste_frist, offene_aufgaben, txt, wahr

_LOGGER = logging.getLogger(__name__)

FILTER = ("alle", "ungesehen", "zu_tun", "wichtig", "wartet", "abmelden", "abstellbar", "werbung", "zugeordnet", "spam",
          "phishing", "erledigt", "ausgeblendet")
# Wo erledigte Mails mitzählen (sonst stehen sie nur unter „Erledigt“ und in der Suche)
MIT_ERLEDIGTEN = ("erledigt", "zu_tun", "abmelden", "abstellbar", "werbung", "zugeordnet", "spam", "phishing")
AUFGABEN_ERLEDIGT_TAGE = 30
VERSCHIEBEN_ZIELE = {"loeschen": "papierkorb", "spam": "spam"}


def _iso(zeit: datetime | None = None) -> str:
    return (zeit or dt_util.now()).isoformat(timespec="seconds")


def _zeit(iso: Any) -> datetime | None:
    try:
        t = datetime.fromisoformat(str(iso))
    except (TypeError, ValueError):
        return None
    return t if t.tzinfo else t.replace(tzinfo=dt_util.now().tzinfo)


def _absender(m: dict[str, Any]) -> str:
    return f"{m.get('von_name')} <{m.get('von')}>" if m.get("von_name") else str(m.get("von") or "")


def in_ruhe(jetzt: datetime) -> bool:
    hm = jetzt.strftime("%H:%M")
    von, bis = MAIL_RUHE
    return hm >= von or hm < bis


class Mailkorb:
    """Mails aus dem Postfach: Liste, Abruf, Auswertung durch Claude, Zuordnen, Übernehmen, Ablegen."""

    def __init__(self, kern: Any) -> None:
        self.k = kern
        self.hass: HomeAssistant = kern.hass
        self._store: Store = Store(kern.hass, 1, MAIL_SPEICHER)
        # abmeldungen: je Mailingliste bzw. Absender (mail_logik.abmeldung_schluessel) {zeit, art, absender}
        self.daten: dict[str, Any] = {"mails": {}, "stand": {}, "bekannt": {}, "labels": [], "abmeldungen": {}}
        self._sperre = asyncio.Lock()
        self._nachlesen_sperre = asyncio.Lock()
        self._abmelden: list[Callable[[], None]] = []
        self._timer: Callable[[], None] | None = None
        self._web: Any = None  # eigene Sitzung für die Ein-Klick-Abmeldung (ohne Cookies)
        self._stopp = False

    # ------------------------------------------------------------ Lebenszyklus

    async def async_laden(self) -> None:
        gespeichert = await self._store.async_load()
        if isinstance(gespeichert, dict):
            for schluessel, standard in list(self.daten.items()):
                if isinstance(gespeichert.get(schluessel), type(standard)):
                    self.daten[schluessel] = gespeichert[schluessel]
        for m in self.daten["mails"].values():  # Aufgaben von vor 1.43.0: Eingang = Auswertung der Mail
            logik.erstellt_nachtragen(m)

    @callback
    def starten(self) -> None:
        if not self.an:
            return
        self._abmelden.append(async_track_time_interval(self.hass, self._zeitplan, timedelta(seconds=MAIL_ABRUF_S)))
        self._abmelden.append(self.hass.bus.async_listen("imap_content", self._imap_ereignis))
        self._abmelden.append(async_call_later(self.hass, 60, self._zeitplan))

    def stoppen(self) -> None:
        self._stopp = True
        for abmelden in self._abmelden:
            abmelden()
        self._abmelden.clear()
        if self._timer:
            self._timer()
            self._timer = None
        if self._web is not None:  # Sitzung der Ein-Klick-Abmeldung lösen (die Verbindungen gehören Home Assistant)
            try:
                self._web.detach()
            except Exception:  # noqa: BLE001
                pass
            self._web = None

    async def async_sichern(self) -> None:
        await self._store.async_save(self.daten)

    @callback
    def speichern(self) -> None:
        self._store.async_delay_save(lambda: self.daten, 5)
        async_dispatcher_send(self.hass, SIGNAL_NEU)

    # ------------------------------------------------------------ Zugang

    @property
    def quelle(self) -> str:
        return str(self.k.opt.get(CONF_POSTFACH) or "")

    @property
    def an(self) -> bool:
        return self.quelle.startswith("imap:")

    def _imap_eintrag(self) -> Any:
        if not self.an:
            return None
        return self.hass.config_entries.async_get_entry(self.quelle.split(":", 1)[1])

    def zugang(self) -> dict[str, Any] | None:
        eintrag = self._imap_eintrag()
        if eintrag is None:
            return None
        d = {**dict(eintrag.data or {}), **dict(getattr(eintrag, "options", None) or {})}
        return {"server": d.get("server"), "port": int(d.get("port") or 993), "benutzer": d.get("username"),
                "passwort": d.get("password"), "verify_ssl": d.get("verify_ssl", True), "ordner": ""}

    def konto(self) -> str:
        eintrag = self._imap_eintrag()
        return str(((eintrag.data if eintrag else None) or {}).get("username") or "")

    def postfaecher(self) -> list[dict[str, str]]:
        """IMAP-Integrationen zur Auswahl in der Karte."""
        return [{"wert": f"imap:{e.entry_id}", "name": str(e.title or (e.data or {}).get("username") or e.entry_id)}
                for e in self.hass.config_entries.async_entries("imap")]

    # ------------------------------------------------------------ Hilfen

    def _pfad(self, mail_id: str) -> str:
        return self.hass.config.path(ORDNER, MAIL_ORDNER, f"{mail_id}.txt")

    def mail(self, mail_id: Any) -> dict[str, Any] | None:
        return self.daten["mails"].get(str(mail_id or "").strip().lower())

    def neueste_zuerst(self) -> list[dict[str, Any]]:
        return sorted(self.daten["mails"].values(), key=lambda m: str(m.get("datum") or m.get("geholt") or ""),
                      reverse=True)

    def aelteste_zuerst(self) -> list[dict[str, Any]]:
        return list(reversed(self.neueste_zuerst()))

    @staticmethod
    def wartet(m: dict[str, Any]) -> bool:
        """Wartet auf Claude: noch nicht ausgewertet oder zur Spam-Prüfung vorgemerkt – erledigte und solche, die nicht
        mehr im Postfach liegen (Papierkorb, Spam, gelöscht), nur auf Wunsch."""
        offen = m.get("status") == "wartet" or bool(m.get("pruefen"))
        return offen and (not (m.get("erledigt") or ML.stand_im_postfach(m)) or bool(m.get("wunsch")))

    def wartend(self) -> list[dict[str, Any]]:
        """Mails, die auf die Auswertung (oder nur die Spam-Prüfung) durch Claude warten – neueste zuerst."""
        return [m for m in self.neueste_zuerst() if self.wartet(m)]

    def ungeprueft(self, *, ohne_angefordert: bool = False) -> list[dict[str, Any]]:
        """Mails, die Claude noch nicht ganz geprüft hat (Spam, Abmelde-Link, wie man sie abstellt): noch nicht
        ausgewertete und solche, die vor der Spam-Prüfung (1.24.0) bzw. vor „abstellen“ (1.26.0) ausgewertet wurden –
        ohne ausgeblendete, erledigte und die, die eine Integration nach fester Regel selbst auswertet (peBs Dexcom).
        ohne_angefordert: ohne die, für die „Claude prüfen lassen“ schon gedrückt wurde (Zahl am Knopf)."""
        aus = []
        for m in self.neueste_zuerst():
            if m.get("ausgeblendet") or m.get("erledigt") or ML.stand_im_postfach(m) or (
                    m.get("status") in ("regel", "zugeordnet") and not m.get("auswertung")):
                continue
            if ohne_angefordert and m.get("wunsch"):
                continue
            a = m.get("auswertung") or {}
            if m.get("status") == "wartet" or not a.get("spam_geprueft") or not a.get("abstellen_geprueft"):
                aus.append(m)
        return aus

    async def text(self, mail_id: str) -> str:
        return await self.hass.async_add_executor_job(dateien.text_lesen, self._pfad(mail_id))

    def mail_dienst(self, ziel: str) -> tuple[str, str] | None:
        """(Domain, Dienst), der die Mails des Ziels annimmt: der eigentliche, sonst ein früherer (Dexcom: vor peBs
        Medikamente 1.1.0 bzw. solange dessen Dexcom-Teil wartet, die Integration peBs Dexcom Sensorbestand)."""
        info = MAIL_ZIELE.get(ziel)
        if not info:
            return None
        for domain, dienst in ((info["domain"], info["dienst"]), *info.get("frueher", ())):
            if self.hass.services.has_service(domain, dienst):
                return domain, dienst
        return None

    def mail_ziel_da(self, ziel: str) -> bool:
        return self.mail_dienst(ziel) is not None

    def ziele_fuer_auswertung(self) -> dict[str, str]:
        """Für die Claude-Aufgabe: wohin eine Mail gehören kann (Mail-Ziele und Dokument-Ziele)."""
        aus = {z: i["was"] for z, i in MAIL_ZIELE.items() if self.mail_ziel_da(z)}
        aus.update(self.k.post.ziele_fuer_auswertung())
        return aus

    def ziele_status(self) -> list[dict[str, Any]]:
        """Für die Karte: Mail-Ziele mit Stand und Ort ihrer Karte."""
        self.k.post.orte_auffrischen()
        return [{"ziel": z, "name": i["name"], "kurz": i["kurz"], "was": i["was"], "da": self.mail_ziel_da(z),
                 "domain": (self.mail_dienst(z) or (i["domain"], ""))[0], "ort": self.k.post.orte.get(z), "mail": True}
                for z, i in MAIL_ZIELE.items()]

    # ------------------------------------------------------------ Abruf

    async def _zeitplan(self, _jetzt: Any = None) -> None:
        if self._stopp or not self.an:
            return
        try:
            await self.abrufen(grund="zeitplan")
            await self._uebergaben_nachholen()
            self.aufraeumen(dt_util.now())
            await self.nachlesen()
        except Exception:  # noqa: BLE001 – der Zeitplan läuft weiter
            _LOGGER.exception("peBs Assistent: Postfach-Abruf fehlgeschlagen")

    @callback
    def _imap_ereignis(self, ereignis: Any) -> None:
        """Neue Mail laut IMAP-Integration (gleiches Konto): kurz sammeln, dann abrufen."""
        daten = getattr(ereignis, "data", None) or {}
        konto = str(daten.get("username") or "").lower()
        if konto and self.konto() and konto != self.konto().lower():
            return
        self.abruf_planen(30)

    @callback
    def abruf_planen(self, sekunden: float) -> None:
        if self._stopp or self._timer is not None:
            return
        self._timer = async_call_later(self.hass, sekunden, self._geplant)

    async def _geplant(self, _jetzt: Any = None) -> None:
        self._timer = None
        await self._zeitplan()

    def _seit(self, jetzt: datetime) -> datetime:
        st = self.daten["stand"]
        ab = _zeit(st.get("ab"))
        if ab is None:
            ab = jetzt - timedelta(days=MAIL_ERSTER_ABRUF_TAGE)
            st["ab"] = _iso(ab)
        bis = _zeit(st.get("vollstaendig_bis"))
        if bis is None:
            return ab
        return max(ab, bis - timedelta(seconds=MAIL_UEBERLAPPUNG_S))

    async def abrufen(self, *, grund: str = "zeitplan", ab: str = "") -> dict[str, Any]:
        """Neue Mails holen. ab (JJJJ-MM-TT): ältere Mails ab diesem Tag dazuholen."""
        if not self.an:
            return {"ok": False, "fehler": "Kein Postfach eingerichtet – in der Karte unter Einstellungen › E-Mail."}
        zugang = self.zugang()
        st = self.daten["stand"]
        if zugang is None:
            st.update(fehler="Die gewählte IMAP-Integration gibt es nicht mehr – in der Karte ein Postfach wählen.",
                      fehler_zeit=_iso())
            self.speichern()
            return {"ok": False, "fehler": st["fehler"]}
        neue: list[dict[str, Any]] = []
        texte: list[tuple[str, str]] = []
        fehler_vorher = bool(st.get("fehler"))
        async with self._sperre:
            jetzt = dt_util.now()
            if ab:
                tag = datum_sauber(ab, jetzt.date())
                if tag and (_zeit(st.get("ab")) is None or tag < str(st.get("ab"))[:10]):
                    st["ab"] = _iso(datetime.fromisoformat(tag).replace(tzinfo=jetzt.tzinfo))
                    st.pop("vollstaendig_bis", None)
            erst = not st.get("zeit")
            seit = self._seit(jetzt)
            st["laeuft"] = _iso(jetzt)
            try:
                r = await self.hass.async_add_executor_job(partial(
                    postfach.abrufen, zugang, seit=seit, bekannte=set(self.daten["bekannt"]),
                    max_neu=MAIL_MAX_JE_ABRUF, text_len=MAIL_TEXT_MAX, tz=jetzt.tzinfo,
                    pruefen=self._pruefliste(jetzt, genau=grund != "zeitplan"), max_suchen=MAIL_GMAIL_MAX_SUCHEN))
            except postfach.AnmeldungFehler:
                st.update(fehler="Anmeldung am Postfach fehlgeschlagen – Zugangsdaten der IMAP-Integration prüfen "
                                 "(bei Gmail ein App-Passwort).", fehler_zeit=_iso(), laeuft="")
                self.speichern()
                return {"ok": False, "fehler": st["fehler"]}
            except Exception as err:  # noqa: BLE001 – Netz, Server: beim nächsten Mal wieder
                st.update(fehler=f"Postfach gerade nicht erreichbar ({txt(err, 150) or type(err).__name__}).",
                          fehler_zeit=_iso(), laeuft="")
                self.speichern()
                return {"ok": False, "fehler": st["fehler"]}
            if r.get("uidvalidity") and st.get("uidvalidity") and r["uidvalidity"] != st["uidvalidity"]:
                self.daten["bekannt"] = {}  # neu nummeriert: Mails werden über ihre Kennung wiedererkannt
            stand_neu = self._stand_uebernehmen(r.get("stand") or {}, jetzt)
            if r.get("stand_fehler"):
                _LOGGER.debug("peBs Assistent: Nachsehen in Gmail fehlgeschlagen: %s", r["stand_fehler"])
            for roh in r.get("neu") or []:
                eintrag = self._anlegen(roh, jetzt, gesehen=erst)
                self.daten["bekannt"][str(roh["uid"])] = [eintrag[0]["id"] if eintrag else "", _iso(jetzt)]
                if eintrag:
                    neue.append(eintrag[0])
                    texte.append((eintrag[0]["id"], eintrag[1]))
            st.update(zeit=_iso(jetzt), fehler="", fehler_zeit="", neu=len(neue), grund=grund, laeuft="",
                      uidvalidity=r.get("uidvalidity") or "", ordner=r.get("ordner") or "", gmail=bool(r.get("gmail")),
                      treffer=int(r.get("anzahl") or 0))
            if not r.get("mehr"):
                st["vollstaendig_bis"] = _iso(jetzt)
        for mail_id, text in texte:
            await self.hass.async_add_executor_job(dateien.text_schreiben, self._pfad(mail_id), text)
        if neue or fehler_vorher or grund != "zeitplan" or stand_neu:
            self.speichern()  # ohne Neues nichts schreiben (der Abruf läuft alle 10 Minuten)
        if r.get("mehr"):
            self.abruf_planen(20)
        weitergegeben = await self._regeln_anwenden(neue)
        if neue:
            self.k.mail_neu()
            if not self.daten.get("labels_zeit"):
                self.k.entry.async_create_background_task(self.hass, self.labels(neu=True), "pebs_assistent labels")
        return {"ok": True, "neu": len(neue), "mehr": bool(r.get("mehr")), "gesamt": len(self.daten["mails"]),
                "weitergegeben": weitergegeben, "nicht_in_gmail": sum(
                    1 for m in self.daten["mails"].values() if ML.stand_im_postfach(m)) if r.get("gmail") else 0}

    def _pruefliste(self, jetzt: datetime, *, genau: bool) -> list[dict[str, Any]]:
        """Für das Nachsehen in Gmail: alle Mails mit Gmail-Kennung. Wo eine schon fehlende jetzt ist (zurückgeholt,
        Papierkorb, Spam), wird bei jedem Abruf von Hand und sonst alle 6 Stunden genau nachgesehen – bei endgültig
        gelöschten nur noch alle 6 Stunden (zurück kommen sie nicht; so fällt nur ein Irrtum auf)."""
        aus = []
        for m in self.neueste_zuerst():
            if not m.get("gm_msgid"):
                continue
            bisher = ML.stand_im_postfach(m)
            geprueft = _zeit((m.get("postfach_stand") or {}).get("geprueft"))
            details = not bisher or geprueft is None or (genau and bisher != "geloescht") or \
                (jetzt - geprueft).total_seconds() > MAIL_GMAIL_NACHSEHEN_S
            aus.append({"id": m["id"], "uid": m.get("uid") or "", "gm_msgid": m["gm_msgid"], "bisher": bisher,
                        "details": details})
        return aus

    def _stand_uebernehmen(self, stand: dict[str, Any], jetzt: datetime) -> bool:
        """Ergebnis des Nachsehens an die Mails schreiben; True, wenn sich bei einer etwas geändert hat."""
        geaendert = False
        for mail_id, s in stand.items():
            m = self.mail(mail_id)
            if m is None or not isinstance(s, dict):
                continue
            alt = m.get("postfach_stand") or {}
            vorher = alt.get("status") or ("weg" if m.pop("im_postfach", None) is False else "da")
            status = str(s.get("status") or "da")
            if s.get("uid") and str(s["uid"]) != str(m.get("uid")):  # z. B. aus dem Papierkorb zurückgeholt
                m["uid"] = str(s["uid"])
                self.daten["bekannt"][str(s["uid"])] = [m["id"], _iso(jetzt)]
                geaendert = True
            m["postfach_stand"] = {
                "status": status,
                "geprueft": alt.get("geprueft") if s.get("ungeprueft") else _iso(jetzt),
                "seit": alt.get("seit") if vorher == status and alt.get("seit") else _iso(jetzt),
            }
            geaendert = geaendert or status != vorher
        return geaendert

    def _anlegen(self, roh: dict[str, Any], jetzt: datetime, *, gesehen: bool) -> tuple[dict[str, Any], str] | None:
        st = self.daten["stand"]
        mail_id = ML.mail_id(roh.get("gm_msgid"), roh.get("message_id"), roh.get("uid"), st.get("uidvalidity"))
        if (vorhanden := self.daten["mails"].get(mail_id)) is not None:
            vorhanden["uid"] = str(roh.get("uid"))  # z. B. nach neuer Nummerierung
            return None
        text = str(roh.get("text") or "")
        vor = ML.vorsortieren(roh.get("von") or "", roh.get("betreff") or "", text, liste=bool(roh.get("liste")),
                              gmail_kategorie=str(roh.get("gmail_kategorie") or ""))
        regel = vor["ziel"] if vor["ziel"] and self.mail_ziel_da(vor["ziel"]) else ""
        m: dict[str, Any] = {
            "id": mail_id, "mail": True, "uid": str(roh.get("uid")), "gm_msgid": str(roh.get("gm_msgid") or ""),
            "gm_thrid": str(roh.get("gm_thrid") or ""), "message_id": roh.get("message_id") or "",
            "datum": roh.get("datum") or _iso(jetzt), "geholt": _iso(jetzt),
            "von_name": roh.get("von_name") or "", "von": roh.get("von") or "", "an": roh.get("an") or [],
            "antwort_an": roh.get("antwort_an") or "", "betreff": roh.get("betreff") or "(ohne Betreff)",
            "vorschau": txt(text, 300), "zeichen": len(text), "anhaenge": roh.get("anhaenge") or [],
            "labels": roh.get("labels") or [], "posteingang": bool(roh.get("posteingang", True)),
            "gelesen_gmail": bool(roh.get("gelesen")), "gmail_wichtig": bool(roh.get("gmail_wichtig")),
            "gmail_kategorie": roh.get("gmail_kategorie") or "", "liste": bool(roh.get("liste")),
            "groesse": int(roh.get("groesse") or 0), "zu_gross": bool(roh.get("zu_gross")),
            "kategorie": vor["kategorie"], "regel_ziel": regel, "status": "regel" if regel else "wartet",
            "auswertung": None, "aufgaben": [], "auftraege": [], "zuordnungen": [], "dokumente": [], "ablage": {},
            "gesehen": _iso(jetzt) if gesehen else None, "ausgeblendet": False, "starts": 0,
        }
        m["name"] = m["betreff"]  # wie bei Dokumenten (Titel in Listen, Zahlungsabgleich)
        m["postfach_stand"] = {"status": "da", "geprueft": _iso(jetzt), "seit": _iso(jetzt)}
        self._kopf_setzen(m, roh, jetzt)
        self.daten["mails"][mail_id] = m
        return m, text

    def _kopf_setzen(self, m: dict[str, Any], angaben: dict[str, Any], jetzt: datetime) -> None:
        """Echtheit, Abmelde-Wege und Listenkennung an der Mail merken – und ob schon eine Abmeldung von dieser Liste
        bzw. diesem Absender vorliegt (kommt danach noch Post, steht das an der Mail und Claude sieht es)."""
        e = angaben.get("echtheit")
        m["echtheit"] = e if isinstance(e, dict) else {}
        m["abmelde_wege"] = angaben.get("abmelden") if isinstance(angaben.get("abmelden"), dict) else {}
        m["liste_id"] = str(angaben.get("liste_id") or "")
        m["kopf_v"] = MAIL_KOPF_V
        frueher = self.daten["abmeldungen"].get(ML.abmeldung_schluessel(m))
        eingang = _zeit(m.get("datum")) or jetzt
        seit = _zeit((frueher or {}).get("zeit"))
        # nach einer Abmeldung darf der Absender ein paar Tage brauchen – nach „Spam“ zählt jede weitere Mail
        warten = 0 if (frueher or {}).get("art") == "spam" else MAIL_NACH_ABMELDUNG_TAGE
        if frueher and seit and eingang > seit and (eingang - seit).days >= warten:
            m["nach_abmeldung"] = {"zeit": frueher["zeit"], "art": frueher.get("art") or ""}

    # ------------------------------------------------------------ Übergabe an Integrationen mit eigener Auswertung

    @staticmethod
    def zuordnung(m: dict[str, Any], ziel: str) -> dict[str, Any] | None:
        return next((z for z in m.get("zuordnungen") or [] if z.get("ziel") == ziel), None)

    def _zuordnung_setzen(self, m: dict[str, Any], ziel: str, status: str, text: str, von: str) -> None:
        liste = m.setdefault("zuordnungen", [])
        eintrag = self.zuordnung(m, ziel)
        if eintrag is None:
            eintrag = {"ziel": ziel, "versuche": 0}
            liste.append(eintrag)
        info = MAIL_ZIELE.get(ziel) or ZIELE.get(ziel) or {"name": "Dokument", "kurz": "Dokument"}
        eintrag.update(status=status, text=txt(text, 300), zeit=_iso(), name=info["name"], kurz=info["kurz"],
                       von=eintrag.get("von") or von)

    async def _regeln_anwenden(self, neue: list[dict[str, Any]]) -> dict[str, int]:
        je_ziel: dict[str, list[dict[str, Any]]] = {}
        for m in neue:
            if m.get("regel_ziel"):
                je_ziel.setdefault(m["regel_ziel"], []).append(m)
        aus = {}
        for ziel, liste in je_ziel.items():
            erg = await self.an_mail_ziel(ziel, liste, von="regel")
            aus[ziel] = int(erg.get("uebernommen") or 0)
        return aus

    async def _uebergaben_nachholen(self) -> None:
        """Gescheiterte Übergaben (z. B. Integration startete gerade) bis zu dreimal wiederholen."""
        je_ziel: dict[str, list[dict[str, Any]]] = {}
        for m in self.daten["mails"].values():
            for z in m.get("zuordnungen") or []:
                if z.get("ziel") in MAIL_ZIELE and z.get("status") == "fehler" and int(z.get("versuche") or 0) < 3:
                    je_ziel.setdefault(z["ziel"], []).append(m)
        for ziel, liste in je_ziel.items():
            await self.an_mail_ziel(ziel, liste, von="regel")

    async def an_mail_ziel(self, ziel: str, mails: list[dict[str, Any]], *, von: str) -> dict[str, Any]:
        """Mails an eine Integration geben, die sie selbst auswertet (Dexcom in peBs Medikamente)."""
        info = MAIL_ZIELE[ziel]
        if not mails:
            return {"ok": True, "uebernommen": 0}
        ziel_dienst = self.mail_dienst(ziel)
        if ziel_dienst is None:
            for m in mails:
                self._zuordnung_setzen(m, ziel, "fehler", f"{info['name']} ist nicht eingerichtet oder zu alt (Dienst "
                                                          f"{info['dienst']} fehlt).", von)
                if m.get("status") == "regel":
                    m["status"] = "wartet"
            self.speichern()
            return {"ok": False, "fehler": f"{info['name']} nimmt keine Mails an."}
        for m in mails:
            self._zuordnung_setzen(m, ziel, "laeuft", f"Wird an {info['name']} übergeben …", von)
        self.speichern()
        frisch = await self._frisch_lesen(mails, info.get("textart") or "")
        daten = []
        for m in mails:
            f = frisch.get(str(m["uid"])) or {}
            text = f.get("text") or await self.text(m["id"])
            daten.append({"uid": m["uid"], "datum": f.get("datum") or m.get("datum") or "",
                          "von": f.get("von") or _absender(m), "betreff": f.get("betreff") or m.get("betreff") or "",
                          "text": text[:8000], "id": m["id"]})
        try:
            async with asyncio.timeout(180):
                erg = await self.hass.services.async_call(*ziel_dienst, {"mails": daten}, blocking=True,
                                                          return_response=True)
        except Exception as err:  # noqa: BLE001 – Fehler der anderen Integration gehören an die Mail
            text = f"{info['name']}: {txt(err, 200) or type(err).__name__}"
            for m in mails:
                self._zuordnung_setzen(m, ziel, "fehler", text, von)
                z = self.zuordnung(m, ziel)
                z["versuche"] = int(z.get("versuche") or 0) + 1
            self.speichern()
            return {"ok": False, "fehler": text}
        je_uid = (erg or {}).get("mails") if isinstance(erg, dict) else {}
        je_uid = je_uid if isinstance(je_uid, dict) else {}
        anzahl = 0
        for m in mails:
            e = je_uid.get(str(m["uid"])) or {}
            erkannt = str(e.get("typ") or "") not in ("", "andere")
            if erkannt:
                anzahl += 1
                self._zuordnung_setzen(m, ziel, "ok", txt(e.get("text"), 200) or "übernommen", von)
                if m.get("status") in ("regel", "wartet") and von == "regel":
                    m["status"] = "zugeordnet"
            else:
                self._zuordnung_setzen(m, ziel, "hinweis", "übernommen, aber dort nicht als passende Mail erkannt",
                                       von)
                if m.get("status") == "regel":
                    m["status"] = "wartet"  # dann wertet Claude sie aus
        self.speichern()
        return {"ok": True, "uebernommen": anzahl, "text": (erg or {}).get("text") if isinstance(erg, dict) else ""}

    async def _frisch_lesen(self, mails: list[dict[str, Any]], textart: str) -> dict[str, dict[str, Any]]:
        """Für Integrationen, deren Erkennung auf eine bestimmte Textart abgestimmt ist (Dexcom: „einfach“): die Mails
        noch einmal aus dem Postfach lesen (eine Sitzung). Klappt das nicht, gilt der gespeicherte Text."""
        zugang = self.zugang()
        if not textart or zugang is None or not mails:
            return {}
        try:
            r = await self.hass.async_add_executor_job(partial(
                postfach.suchen, zugang, gmail_abfrage="", absender=[], ab=dt_util.now().date(), bekannte=[],
                max_n=len(mails), text_len=8000, tz=dt_util.now().tzinfo,
                nur_uids=[str(m["uid"]) for m in mails], textart=textart))
        except Exception as err:  # noqa: BLE001 – dann der gespeicherte Text
            _LOGGER.debug("peBs Assistent: Mails nicht neu gelesen (%s) – nehme den gespeicherten Text", err)
            return {}
        return {str(x.get("uid")): x for x in r.get("mails") or [] if isinstance(x, dict)}

    # ------------------------------------------------------------ Auswertung durch Claude

    async def fuer_claude(self, anzahl: int) -> list[dict[str, Any]]:
        auswahl = self.wartend()[:anzahl]
        if any(m.get("kopf_v") != MAIL_KOPF_V for m in auswahl):  # ältere Mails: Echtheit und Abmelde-Wege nachlesen
            await self.nachlesen([m for m in auswahl if m.get("kopf_v") != MAIL_KOPF_V])
        aus = []
        for m in auswahl:
            nur_pruefen = bool(m.get("pruefen")) and m.get("status") != "wartet" and bool(m.get("auswertung"))
            text, gekuerzt = ML.text_fuer_claude(await self.text(m["id"]), "werbung" if nur_pruefen else
                                                 m.get("kategorie") or "")
            eintrag = {
                "id": m["id"], "quelle": "mail", "datum": m.get("datum"), "von": _absender(m), "an": m.get("an")[:5],
                "antwort_an": m.get("antwort_an") or "", "betreff": m.get("betreff"),
                "labels": m.get("labels") or [], "im_posteingang": bool(m.get("posteingang")),
                "gmail_kategorie": m.get("gmail_kategorie") or "", "newsletter": bool(m.get("liste")),
                "vorsortiert": m.get("kategorie") or "",
                "anhaenge": [{"name": a["name"], "mime": a["mime"], "groesse": a["groesse"]}
                             for a in m.get("anhaenge") or []],
                "text": text, "text_gekuerzt": gekuerzt, "neu_auswerten": bool(m.get("warte_auf_neu")),
            }
            if not text.strip():
                eintrag["hinweis"] = "Die Mail hat keinen lesbaren Text (nur Bilder oder Anhänge)."
            als_dokument = []
            for d in m.get("dokumente") or []:
                dok = self.k.daten["dokumente"].get(d.get("id"))
                if dok is not None:
                    als_dokument.append({"titel": (dok.get("auswertung") or {}).get("titel") or dok.get("name"),
                                         "aufgaben": [x["text"] for x in offene_aufgaben(dok)]})
            if als_dokument:
                eintrag["als_dokument"] = als_dokument
            if m.get("warte_auf_neu") and m.get("auswertung"):
                eintrag["bisher"] = {k: m["auswertung"].get(k) for k in ("titel", "kategorie", "art")}
            if (echt := ML.echtheit_fuer_claude(m.get("echtheit") if m.get("kopf_v") else None)) is not None:
                eintrag["echtheit"] = echt
            if abm := ML.abmelden_fuer_claude(m):
                eintrag["abmelden"] = abm
            if nach := m.get("nach_abmeldung"):
                if nach.get("art") == "spam":
                    eintrag["spam_verschoben_am"] = str(nach.get("zeit") or "")[:10]
                else:
                    eintrag["abgemeldet_am"] = str(nach.get("zeit") or "")[:10]
                    eintrag["abmeldung_art"] = {"one_click": "ein_klick"}.get(nach.get("art"), "nur geöffnet")
            if nur_pruefen:  # schon ausgewertet: nur Spam und Abmelde-Link prüfen (Antwort pruefung)
                eintrag["nur_pruefen"] = True
                eintrag["bisher"] = {k: m["auswertung"].get(k) for k in ("titel", "kategorie", "zusammenfassung")}
            aus.append(eintrag)
        return aus

    async def labels(self, neu: bool = False) -> list[str]:
        """Eigene Gmail-Labels (zwischengespeichert)."""
        stand = _zeit(self.daten.get("labels_zeit"))
        if not neu and stand and (dt_util.now() - stand).total_seconds() < MAIL_LABELS_S:
            return list(self.daten.get("labels") or [])
        zugang = self.zugang()
        if zugang is None:
            return list(self.daten.get("labels") or [])
        try:
            labels = await self.hass.async_add_executor_job(postfach.labels_lesen, zugang)
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug("peBs Assistent: Gmail-Labels nicht lesbar: %s", err)
            return list(self.daten.get("labels") or [])
        self.daten["labels"] = labels[:400]
        self.daten["labels_zeit"] = _iso()
        self._store.async_delay_save(lambda: self.daten, 5)
        return list(self.daten["labels"])

    def pruefung_speichern(self, m: dict[str, Any], roh: Any) -> dict[str, Any]:
        """Nur die Spam-Prüfung einer schon ausgewerteten Mail (nur_pruefen): spam, phishing, abmelden_ok … kommen zur
        bisherigen Auswertung dazu; Aufgaben, Ablage und Zuordnungen bleiben."""
        if not m.get("auswertung"):
            return {"ok": False, "id": m["id"], "fehler": "Die Mail ist noch nicht ausgewertet – bitte eine ganze "
                                                          "auswertung senden."}
        pruefung, fehler, hinweise = ML.pruefung_pruefen(roh, von=m.get("von") or "", echtheit=m.get("echtheit"))
        if fehler:
            return {"ok": False, "id": m["id"], "fehler": " ".join(fehler)}
        a = m["auswertung"]
        a.update(pruefung, geprueft=_iso())
        if pruefung["phishing"] and not a.get("hinweis"):
            a["hinweis"] = "Verdacht auf Phishing – keine Links öffnen, keine Daten eingeben."
        m.update(pruefen=False, wunsch=False)
        self.speichern()
        return {"ok": True, "id": m["id"], "pruefung": True, "hinweise": hinweise}

    def auswertung_speichern(self, mail_id: str, roh: Any, pruefung: Any = None) -> dict[str, Any]:
        m = self.mail(mail_id)
        if m is None:
            return {"ok": False, "fehler": f"Unbekannte Mail-Kennung {txt(mail_id, 30)}."}
        if roh is None and pruefung is not None:
            return self.pruefung_speichern(m, pruefung)
        heute = dt_util.now().date()
        aus, fehler, hinweise = ML.mail_auswertung_pruefen(
            roh, heute=heute, ziele_erlaubt=tuple(self.ziele_fuer_auswertung()), labels=self.daten.get("labels") or [],
            anhaenge_namen=[a["name"] for a in m.get("anhaenge") or []], betreff=m.get("betreff") or "",
            von=m.get("von") or "", echtheit=m.get("echtheit"))
        if fehler:
            return {"ok": False, "id": m["id"], "fehler": " ".join(fehler), "hinweise": hinweise}
        aus["stand"] = _iso()
        bisher = m.get("auswertung") or {}
        if not aus["vergleich"] and bisher.get("vergleich") and bisher.get("vergleich_von") in ("rueckfrage", "hand"):
            aus.update(vergleich=bisher["vergleich"], vergleich_von=bisher["vergleich_von"])
        # ab 1.66.0: nur, wenn die Mail selbst ein steuerlich wichtiger Beleg ist (sonst weggelassen = nicht wichtig)
        steuer, s_hinweise = SL.steuer_pruefen(roh.get("steuer") if isinstance(roh, dict) else None, heute)
        hinweise += s_hinweise
        if steuer is not None:
            aus.update(steuer=steuer, steuer_von="auswertung")
        elif isinstance(bisher.get("steuer"), dict) and bisher.get("steuer_von") in ("rueckfrage", "nachtrag"):
            aus.update(steuer=bisher["steuer"], steuer_von=bisher["steuer_von"])
        m["aufgaben"] = logik.aufgaben_zusammenfuehren(m.get("aufgaben") or [], aus.pop("aufgaben"), jetzt=_iso())
        if m.get("erledigt"):  # als erledigt markiert, bevor Claude dran war: neue Aufgaben gleich mit abhaken
            for x in offene_aufgaben(m):
                x.update(erledigt=m["erledigt"], status="erledigt", mit_mail=True)
        m["auswertung"] = aus
        m["kategorie"] = aus["kategorie"]
        m["status"] = "ausgewertet"
        self.k._steuer_aufgaben_schliessen(m)  # noqa: SLF001 – ab 1.66.0: „… vormerken“ übernimmt die Steuerliste
        m["warte_auf_neu"] = False
        m["wunsch"] = False
        m["pruefen"] = False
        if aus["ablage"] and not (m.get("ablage") or {}).get("erledigt"):
            m["ablage"] = {**aus["ablage"], "fehler": ""}
        ziele = list(aus.get("ziel") or [])
        m["ziel_vorschlag"] = ziele
        ergebnis: dict[str, Any] = {"ok": True, "id": m["id"], "hinweise": hinweise}
        # Integrationen mit eigener Mail-Auswertung bekommen die Mail gleich; Dokumente nur auf Wunsch
        for z in ziele:
            if z in MAIL_ZIELE and self.zuordnung(m, z) is None:
                self.k.entry.async_create_background_task(self.hass, self.an_mail_ziel(z, [m], von="claude"),
                                                          f"pebs_assistent mail {z}")
                ergebnis.setdefault("weitergabe", []).append(z)
        if self.k.opt.get(CONF_MAIL_UEBERNEHMEN) == "automatisch" and aus.get("uebernehmen") and \
                not m.get("dokumente"):
            nrs = [a["nr"] for a in m.get("anhaenge") or [] if a["name"] in aus["uebernehmen"]]
            dok_ziel = next((z for z in ziele if z in ZIELE), "")
            self.k.entry.async_create_background_task(
                self.hass, self.uebernehmen(m, nrs, "mail" in aus["uebernehmen"], dok_ziel, von="automatisch"),
                "pebs_assistent mail übernehmen")
            ergebnis["uebernehmen"] = "automatisch"
        self.speichern()
        return ergebnis

    # ------------------------------------------------------------ Karte: zuordnen, übernehmen, ablegen

    async def zuordnen(self, m: dict[str, Any], daten: dict[str, Any]) -> dict[str, Any]:
        ziel = str(daten.get("ziel") or "").strip().lower()
        if ziel in MAIL_ZIELE:
            erg = await self.an_mail_ziel(ziel, [m], von="hand")
            z = self.zuordnung(m, ziel) or {}
            return {"ok": bool(erg.get("ok")) and z.get("status") in ("ok", "hinweis"),
                    "text": z.get("text") or erg.get("fehler") or "", "fehler": erg.get("fehler") or (
                        z.get("text") if z.get("status") == "fehler" else "")}
        if ziel != ZIEL_DOKUMENT and ziel not in ZIELE:
            return {"ok": False, "fehler": f"Unbekanntes Ziel „{txt(ziel, 30)}“."}
        if ziel in ZIELE and ziel != ZIEL_DOKUMENT and not self.k.post.da(ziel):
            return {"ok": False, "fehler": f"{ZIELE[ziel]['name']} ist nicht eingerichtet."}
        anhaenge = {a["nr"]: a for a in m.get("anhaenge") or []}
        nrs: list[int] = []
        for x in daten.get("anhaenge") or []:
            try:
                nr = int(x)
            except (TypeError, ValueError):
                continue
            if nr in anhaenge and nr not in nrs:
                nrs.append(nr)
        mail_pdf = wahr(daten.get("mail_pdf"))
        if not nrs and not mail_pdf:  # Vorgabe: was Claude vorschlägt, sonst alle Dokument-Anhänge, sonst die Mail
            vorschlag = (m.get("auswertung") or {}).get("uebernehmen") or []
            nrs = [a["nr"] for a in anhaenge.values() if a["name"] in vorschlag and a.get("dokument")]
            mail_pdf = "mail" in vorschlag
            if not nrs and not mail_pdf:
                nrs = [a["nr"] for a in anhaenge.values() if a.get("dokument")]
                mail_pdf = not nrs
        return await self.uebernehmen(m, nrs, mail_pdf, "" if ziel == ZIEL_DOKUMENT else ziel, von="hand")

    async def uebernehmen(self, m: dict[str, Any], nrs: list[int], mail_pdf: bool, ziel: str, *,
                          von: str) -> dict[str, Any]:
        """Anhänge (nrs) und/oder den Mailtext als PDF wie einen Upload verarbeiten (Drive, Paperless, Auswertung,
        Weitergabe an ziel)."""
        schluessel = ziel or ZIEL_DOKUMENT
        absender = m.get("von_name") or m.get("von") or ""
        if not nrs and not mail_pdf:
            return {"ok": False, "fehler": "Nichts ausgewählt – Anhänge oder den Mailtext ankreuzen."}
        self._zuordnung_setzen(m, schluessel, "laeuft", "Wird als Dokument übernommen …", von)
        self.speichern()
        fehler: list[str] = []
        neu: list[str] = []
        if nrs:
            zugang = self.zugang()
            try:
                if zugang is None:
                    raise postfach.PostfachFehler("Kein Postfach eingerichtet.")
                roh = await self.hass.async_add_executor_job(partial(
                    postfach.roh_holen, zugang, uid=m["uid"], gm_msgid=m.get("gm_msgid") or "",
                    uidvalidity=self.daten["stand"].get("uidvalidity") or ""))
                msg = email.message_from_bytes(roh)
            except Exception as err:  # noqa: BLE001
                msg = None
                fehler.append(f"Anhänge nicht geladen: {txt(err, 150) or type(err).__name__}")
            for nr in nrs if msg is not None else []:
                teil = ML.anhang(msg, nr)
                if teil is None:
                    fehler.append(f"Anhang {nr} nicht gefunden.")
                    continue
                name, _typ, inhalt = teil
                if logik.endung(name) not in logik.ERLAUBTE_ENDUNGEN:
                    fehler.append(f"„{name}“: Dateityp lässt sich nicht als Dokument ablegen.")
                    continue
                if len(inhalt) > MAX_DATEI_BYTES:
                    fehler.append(f"„{name}“ ist größer als 15 MB.")
                    continue
                erg = await self.k.async_hochladen(inhalt, name, von=f"E-Mail: {absender}"[:60], quelle="mail",
                                                   ziel=ziel)
                if erg.get("ok") and erg.get("id"):
                    self._dok_verknuepfen(m, erg["id"], name, ziel)
                    neu.append(name)
                else:
                    fehler.append(f"„{name}“: {erg.get('fehler') or 'nicht übernommen'}")
        if mail_pdf:
            text = await self.text(m["id"])
            kopf = [("Von", _absender(m)), ("An", ", ".join(m.get("an") or [])),
                    ("Datum", logik.datum_de(str(m.get("datum") or "")) + (f" {str(m.get('datum'))[11:16]}"
                                                                          if len(str(m.get("datum"))) > 15 else "")),
                    ("Betreff", m.get("betreff") or ""),
                    ("Anhänge", ", ".join(a["name"] for a in m.get("anhaenge") or []))]
            pdf = await self.hass.async_add_executor_job(
                _pdf_bauen, m.get("betreff") or "E-Mail", kopf, text or m.get("vorschau") or "",
                "Aus dem E-Mail-Postfach übernommen vom peBs Assistenten.")
            name = ML.pdf_dateiname(str(m.get("datum") or ""), absender, m.get("betreff") or "")
            erg = await self.k.async_hochladen(pdf, name, titel=txt(m.get("betreff"), 120),
                                               von=f"E-Mail: {absender}"[:60], quelle="mail", ziel=ziel)
            if erg.get("ok") and erg.get("id"):
                self._dok_verknuepfen(m, erg["id"], name, ziel)
                neu.append("Mailtext als PDF")
            else:
                fehler.append(f"Mailtext: {erg.get('fehler') or 'nicht übernommen'}")
        ziel_name = ZIELE[ziel]["name"] if ziel in ZIELE else ""
        if neu:
            text = "Als Dokument übernommen: " + ", ".join(neu) + (f" – geht an {ziel_name}" if ziel_name else "")
            if fehler:
                text += " · " + " ".join(fehler)
            self._zuordnung_setzen(m, schluessel, "ok" if not fehler else "hinweis", text, von)
        else:
            self._zuordnung_setzen(m, schluessel, "fehler", " ".join(fehler) or "Nichts übernommen.", von)
        self.speichern()
        return {"ok": bool(neu), "uebernommen": neu, "fehler": " ".join(fehler)}

    def _dok_verknuepfen(self, m: dict[str, Any], dok_id: str, name: str, ziel: str) -> None:
        m.setdefault("dokumente", []).append({"id": dok_id, "name": name, "ziel": ziel, "zeit": _iso()})
        dok = self.k.daten["dokumente"].get(dok_id)
        if dok is not None:
            dok["aus_mail"] = {"id": m["id"], "betreff": m.get("betreff") or "", "von": _absender(m)}

    def herkunft_fuer_claude(self, dok: dict[str, Any]) -> dict[str, Any] | None:
        """Für die Auswertung eines Dokuments aus einer Mail: worum es in der Mail ging und ihre offenen Aufgaben –
        die gehören ab jetzt zum Dokument (nach dem Speichern werden sie an der Mail ausgeblendet)."""
        m = self.mail(((dok.get("aus_mail") or {}).get("id")))
        if m is None:
            return None
        a = m.get("auswertung") or {}
        return {"betreff": m.get("betreff") or "", "von": _absender(m), "datum": str(m.get("datum") or "")[:10],
                "zusammenfassung": a.get("zusammenfassung") or m.get("vorschau") or "",
                "aufgaben": [{"text": x["text"], "bis": x.get("bis"), "stufe": x.get("stufe") or "sollte"}
                             for x in offene_aufgaben(m)]}

    def aufgaben_uebergeben(self, mail_id: str, dok: dict[str, Any]) -> int:
        """Ein Dokument aus dieser Mail ist ausgewertet – seine Auswertung kannte die offenen Aufgaben der Mail
        (aus_mail) und hat sie übernommen, soweit sie noch gelten. An der Mail werden sie ausgeblendet, damit nichts
        doppelt unter „Zu tun“ steht (und eine Zahlung nur am Dokument abgehakt wird)."""
        m = self.mail(mail_id)
        if m is None:
            return 0
        titel = txt((dok.get("auswertung") or {}).get("titel") or dok.get("name") or "Dokument", 120)
        anzahl = 0
        for x in offene_aufgaben(m):
            x.update(geloescht=True, notiz=txt(f"Steht jetzt beim Dokument „{titel}“.", 300))
            anzahl += 1
        if anzahl or (m.get("uebergeben") or {}).get("dok") != dok["id"]:
            m["uebergeben"] = {"dok": dok["id"], "titel": titel, "zeit": _iso(), "anzahl": anzahl
                               or int((m.get("uebergeben") or {}).get("anzahl") or 0)}
            self.speichern()
        return anzahl

    async def ablegen(self, m: dict[str, Any], label_roh: Any, archivieren: bool) -> dict[str, Any]:
        """In Gmail ablegen: Label setzen (fehlendes anlegen), auf Wunsch aus dem Posteingang nehmen."""
        label = ML.label_sauber(label_roh)
        if label is None:
            return {"ok": False, "fehler": "Bitte ein gültiges Label angeben, z. B. „Finanzen/Versicherungen“."}
        zugang = self.zugang()
        if zugang is None:
            return {"ok": False, "fehler": "Kein Postfach eingerichtet."}
        if not self.daten["stand"].get("gmail"):
            return {"ok": False, "fehler": "Labels gibt es nur bei Gmail."}
        ablage = m.setdefault("ablage", {})
        try:
            r = await self.hass.async_add_executor_job(partial(
                postfach.label_setzen, zugang, uid=m["uid"], gm_msgid=m.get("gm_msgid") or "", label=label,
                archivieren=archivieren, anlegen=True))
        except Exception as err:  # noqa: BLE001
            ablage["fehler"] = txt(err, 200) or type(err).__name__
            self.speichern()
            return {"ok": False, "fehler": ablage["fehler"]}
        ablage.update(label=label, erledigt=_iso(), archiviert=archivieren, fehler="")
        if label not in m.setdefault("labels", []):
            m["labels"].append(label)
        if archivieren:
            m["posteingang"] = False
        if r.get("neu") and label not in self.daten["labels"]:
            self.daten["labels"] = sorted([*self.daten["labels"], label], key=str.lower)
        self.speichern()
        return {"ok": True, "label": label, "neu": bool(r.get("neu")), "archiviert": archivieren}

    async def ablegen_viele(self, mails: list[dict[str, Any]], nur_postfach: list[dict[str, Any]], label_roh: Any,
                            archivieren: bool) -> dict[str, Any]:
        """„Ähnliche Mails“ in Gmail ablegen: ein Label für Mails der Liste und solche, die nur noch in Gmail stehen –
        in einer Sitzung (postfach.labels_setzen)."""
        label = ML.label_sauber(label_roh)
        if label is None:
            return {"ok": False, "fehler": "Bitte ein gültiges Label angeben, z. B. „Finanzen/Versicherungen“."}
        zugang = self.zugang()
        if zugang is None:
            return {"ok": False, "fehler": "Kein Postfach eingerichtet."}
        if not self.daten["stand"].get("gmail"):
            return {"ok": False, "fehler": "Labels gibt es nur bei Gmail."}
        eintraege = [{"id": m["id"], "uid": m.get("uid") or "", "gm_msgid": m.get("gm_msgid") or ""} for m in mails]
        eintraege += list(nur_postfach)
        try:
            r = await self.hass.async_add_executor_job(partial(
                postfach.labels_setzen, zugang, eintraege=eintraege, label=label, archivieren=archivieren,
                anlegen=True))
        except Exception as err:  # noqa: BLE001
            return {"ok": False, "fehler": f"Nicht abgelegt: {txt(err, 150) or type(err).__name__}"}
        je_mail = r.get("mails") or {}
        jetzt = _iso()
        in_liste = 0
        for m in mails:
            if (je_mail.get(m["id"]) or {}).get("ok"):
                in_liste += 1
                m.setdefault("ablage", {}).update(label=label, erledigt=jetzt, archiviert=archivieren, fehler="")
                if label not in m.setdefault("labels", []):
                    m["labels"].append(label)
                if archivieren:
                    m["posteingang"] = False
        nur_gmail = sum(1 for x in nur_postfach if (je_mail.get(x["id"]) or {}).get("ok"))
        fehlte = sum(1 for e in je_mail.values() if e.get("fehlt"))
        fehler = [e["fehler"] for e in je_mail.values() if e.get("fehler")]
        if r.get("neu") and label not in self.daten["labels"]:
            self.daten["labels"] = sorted([*self.daten["labels"], label], key=str.lower)
        self.speichern()
        return {"ok": bool(in_liste or nur_gmail), "label": label, "neu": bool(r.get("neu")),
                "anzahl": in_liste + nur_gmail, "nur_gmail": nur_gmail, "fehlte": fehlte, "archiviert": archivieren,
                "fehler": fehler[0] if fehler else ""}

    def aehnliche_in_liste(self, m: dict[str, Any], art: str, muster: str = "") -> list[dict[str, Any]]:
        """Mails der Liste vom selben Absender – bei art „betreff“ nur mit demselben Betreff-Muster (Zahlen egal), bei
        „muster“ passend zum eigenen Betreff mit „*“."""
        von = str(m.get("von") or "").lower()
        gleich = ML.betreff_muster(m.get("betreff"))

        def passt(x: dict[str, Any]) -> bool:
            if art == "betreff":
                return ML.betreff_muster(x.get("betreff")) == gleich
            return art != "muster" or ML.betreff_passt(muster, x.get("betreff"))

        return [x for x in self.neueste_zuerst() if str(x.get("von") or "").lower() == von and passt(x)]

    async def aehnliche(self, m: dict[str, Any], *, art: str = "betreff", postfach_auch: bool = True,
                        muster: str = "") -> dict[str, Any]:
        """„Ähnliche Mails“ für die Liste vor einer Aktion: gleicher Absender und gleiches Betreff-Muster (art
        „betreff“), eigener Betreff mit „*“ („muster“) bzw. alle Mails des Absenders („absender“) – aus der Liste und
        (Gmail, postfach_auch) die älteren, die nur noch im Postfach stehen. Zusammen höchstens MAIL_AEHNLICHE_MAX."""
        art = art if art in ("absender", "muster") else "betreff"
        muster = ML.muster_sauber(muster) if art == "muster" else ""
        if art == "muster" and not muster.replace("*", "").strip():
            return {"ok": False, "fehler": "Bitte einen Betreff eingeben – „*“ steht für beliebigen Text."}
        gmail = bool(self.daten["stand"].get("gmail"))
        liste = self.aehnliche_in_liste(m, art, muster)[:MAIL_AEHNLICHE_MAX]
        aus: dict[str, Any] = {
            "ok": True, "id": m["id"], "art": art, "von": m.get("von") or "", "von_name": m.get("von_name") or "",
            "muster": muster or (ML.betreff_muster(m.get("betreff")) if art == "betreff" else ""), "gmail": gmail,
            "liste": [{"id": x["id"], "betreff": x.get("betreff") or "", "von": _absender(x),
                       "datum": x.get("datum") or "", "diese": x["id"] == m["id"], "erledigt": bool(x.get("erledigt")),
                       "nicht_in_gmail": bool(ML.stand_im_postfach(x))} for x in liste],
            "postfach": [], "postfach_mehr": False, "postfach_fehler": "", "max": MAIL_AEHNLICHE_MAX}
        zugang = self.zugang()
        rest = MAIL_AEHNLICHE_MAX - len(liste)
        if postfach_auch and gmail and zugang is not None and m.get("von") and rest > 0:
            ausser = {str(x.get("gm_msgid")) for x in self.daten["mails"].values() if x.get("gm_msgid")}
            try:
                r = await self.hass.async_add_executor_job(partial(
                    postfach.aehnliche_suchen, zugang, von=m["von"], muster=aus["muster"], art=art, ausser=ausser,
                    max_n=rest, max_suche=MAIL_AEHNLICHE_SUCHE, tz=dt_util.now().tzinfo))
                aus["postfach"] = [{**x, "von": f"{x['von_name']} <{x['von']}>" if x.get("von_name") else x["von"]}
                                   for x in r.get("mails") or []]
                aus["postfach_mehr"] = bool(r.get("mehr"))
            except Exception as err:  # noqa: BLE001
                aus["postfach_fehler"] = f"Gmail gerade nicht durchsuchbar ({txt(err, 120) or type(err).__name__})."
        return aus

    async def verschieben(self, mails: list[dict[str, Any]], aktion: str,
                          nur_postfach: list[dict[str, Any]] | None = None) -> dict[str, Any]:
        """„Im Postfach löschen“ (Papierkorb) bzw. „In den Spam-Ordner“: im Postfach verschieben und die Mail sofort aus
        der Liste nehmen. Ist sie im Postfach schon weg (z. B. in Gmail gelöscht), kommt sie ebenfalls aus der Liste.
        nur_postfach: ähnliche Mails, die nicht in der Liste stehen ([{id, uid, gm_msgid}] aus „ähnliche Mails“)."""
        ziel = VERSCHIEBEN_ZIELE[aktion]
        zugang = self.zugang()
        if zugang is None:
            return {"ok": False, "fehler": "Kein Postfach eingerichtet."}
        extra = list(nur_postfach or [])
        eintraege = [{"id": m["id"], "uid": m.get("uid") or "", "gm_msgid": m.get("gm_msgid") or ""} for m in mails]
        eintraege += extra
        try:
            r = await self.hass.async_add_executor_job(partial(
                postfach.verschieben, zugang, eintraege=eintraege, ziel=ziel,
                uidvalidity=self.daten["stand"].get("uidvalidity") or ""))
        except postfach.AnmeldungFehler:
            return {"ok": False, "fehler": "Anmeldung am Postfach fehlgeschlagen – Zugangsdaten der IMAP-Integration "
                                           "prüfen (bei Gmail ein App-Passwort)."}
        except Exception as err:  # noqa: BLE001
            return {"ok": False, "fehler": f"Postfach gerade nicht erreichbar ({txt(err, 150) or type(err).__name__})."}
        je_mail = r.get("mails") or {}
        verschoben = fehlte = 0
        fehler: list[str] = []
        for m in mails:
            e = je_mail.get(m["id"]) or {}
            if e.get("ok") or e.get("fehlt"):
                verschoben += bool(e.get("ok"))
                fehlte += bool(e.get("fehlt"))
                if ziel == "spam" and e.get("ok"):  # Absender merken: kommt mehr, steht es gleich an der Mail
                    self._abmeldung_merken(m, "spam")
                self._weg(m)
            else:
                fehler.append(f"„{txt(m.get('betreff'), 60)}“: {e.get('fehler') or 'nicht verschoben'}")
        nur_gmail = 0
        for x in extra:
            e = je_mail.get(x["id"]) or {}
            nur_gmail += bool(e.get("ok"))
            fehlte += bool(e.get("fehlt"))
            if e.get("fehler"):
                fehler.append(f"„{txt(x.get('betreff'), 60) or 'Mail in Gmail'}“: {e['fehler']}")
        self.speichern()
        _LOGGER.info("peBs Assistent: %s Mails %s (%s schon nicht mehr im Postfach)", verschoben + nur_gmail,
                     "in den Spam-Ordner verschoben" if ziel == "spam" else "in den Papierkorb gelegt", fehlte)
        return {"ok": bool(verschoben or fehlte or nur_gmail), "anzahl": verschoben + nur_gmail,
                "nur_gmail": nur_gmail, "fehlte": fehlte, "ordner": r.get("ordner") or "", "fehler": " ".join(fehler)}

    # ------------------------------------------------------------ Abmelden vom Newsletter

    def _abmeldung_merken(self, m: dict[str, Any], art: str) -> None:
        ab = self.daten.setdefault("abmeldungen", {})
        ab[ML.abmeldung_schluessel(m)] = {"zeit": _iso(), "art": art, "absender": txt(_absender(m), 120)}
        if len(ab) > MAIL_ABMELDUNGEN_MAX:
            for schluessel, _w in sorted(ab.items(), key=lambda kv: str(kv[1].get("zeit") or ""))[
                    :len(ab) - MAIL_ABMELDUNGEN_MAX]:
                ab.pop(schluessel, None)

    async def abmelden(self, m: dict[str, Any]) -> dict[str, Any]:
        """Vom Newsletter abmelden – nur, was abmelden_bewerten freigibt. Ein-Klick: Home Assistant schickt die
        Abmeldung selbst (POST nach RFC 8058, ohne Cookies, ohne Weiterleitungen, nur an öffentliche Adressen) – es
        öffnet sich keine Webseite. Abmeldeseite bzw. Abmelde-Mail öffnet die Karte; hier wird nur gemerkt, dass sie
        geöffnet wurde."""
        b = ML.abmelden_bewerten(m)
        if b["status"] != "ok":
            return {"ok": False, "fehler": b.get("text") or "Für diese Mail ist Abmelden nicht freigegeben."}
        jetzt = _iso()
        if b["art"] != "one_click":
            m["abgemeldet"] = {"zeit": jetzt, "art": b["art"], "status": "geoeffnet", "domain": b["domain"]}
            self._abmeldung_merken(m, b["art"])
            self.speichern()
            return {"ok": True, "art": b["art"], "url": b["url"]}
        status, text = await self._ein_klick(b["url"])
        ok = 200 <= status < 300
        if not text:
            text = "Abgemeldet." if ok else (f"Der Absender hat weitergeleitet (HTTP {status}) – sicherheitshalber die "
                                            "Abmeldeseite öffnen." if 300 <= status < 400 else
                                            f"Der Absender hat die Abmeldung abgelehnt (HTTP {status}).")
        m["abgemeldet"] = {"zeit": jetzt, "art": "one_click", "status": "ok" if ok else "fehler", "text": text,
                           "domain": b["domain"], "http": status}
        if ok:
            self._abmeldung_merken(m, "one_click")
        self.speichern()
        _LOGGER.info("peBs Assistent: Ein-Klick-Abmeldung bei %s – HTTP %s", b["domain"], status)
        return {"ok": ok, "art": "one_click", "text": text, "fehler": "" if ok else text,
                "url": "" if ok else b["url"]}

    async def _ein_klick(self, url: str) -> tuple[int, str]:
        """POST „List-Unsubscribe=One-Click“ (RFC 8058). Rückgabe (HTTP-Status, Text bei einem Fehler vorher)."""
        host = (urlsplit(url).hostname or "").lower()
        if not await self.hass.async_add_executor_job(oeffentliche_adresse, host):
            return 0, "Die Adresse führt nicht ins Internet – abgebrochen."
        try:
            return await abmelden_senden(self, url), ""
        except Exception as err:  # noqa: BLE001
            return 0, f"Der Absender war nicht erreichbar ({txt(err, 100) or type(err).__name__})."

    # ------------------------------------------------------------ Ältere Mails: Kopfangaben nachlesen

    async def nachlesen(self, mails: list[dict[str, Any]] | None = None) -> int:
        """Echtheit, Abmelde-Wege und Listenkennung für Mails nachlesen, die vor 1.24.0 geholt wurden – ohne Angabe die
        neuesten MAIL_NACHLESEN_JE_ABRUF (läuft nach jedem Abruf, bis alle durch sind)."""
        if mails is None:
            mails = [m for m in self.neueste_zuerst() if m.get("kopf_v") != MAIL_KOPF_V][:MAIL_NACHLESEN_JE_ABRUF]
        zugang = self.zugang()
        if not mails or zugang is None:
            return 0
        async with self._nachlesen_sperre:
            mails = [m for m in mails if m.get("kopf_v") != MAIL_KOPF_V and m["id"] in self.daten["mails"]]
            if not mails:
                return 0
            try:
                r = await self.hass.async_add_executor_job(partial(
                    postfach.nachlesen, zugang, eintraege=[{"id": m["id"], "uid": m.get("uid") or "",
                                                            "gm_msgid": m.get("gm_msgid") or "",
                                                            "groesse": m.get("groesse") or 0} for m in mails],
                    uidvalidity=self.daten["stand"].get("uidvalidity") or ""))
            except Exception as err:  # noqa: BLE001 – beim nächsten Abruf wieder
                _LOGGER.debug("peBs Assistent: Kopfangaben nicht nachgelesen: %s", err)
                return 0
            jetzt = dt_util.now()
            for m in mails:
                angaben = (r.get("mails") or {}).get(m["id"])
                if angaben is None:
                    continue
                if angaben.get("fehlt"):  # nicht mehr im Postfach: nicht immer wieder versuchen
                    m.update(echtheit=m.get("echtheit") or {}, kopf_v=MAIL_KOPF_V)
                    if not ML.stand_im_postfach(m):  # wo genau, sieht der nächste Abruf nach
                        m["postfach_stand"] = {"status": "weg", "geprueft": None, "seit": _iso(jetzt)}
                else:
                    self._kopf_setzen(m, angaben, jetzt)
            self.speichern()
            return len(mails)

    def aktion(self, daten: dict[str, Any]) -> dict[str, Any] | None:
        """Einfache Aktionen ohne Postfach: gesehen, ungesehen, ausblenden, einblenden, behalten, entfernen,
        neu_auswerten, erledigt (mit aufgaben_erledigen), wieder_oeffnen, pruefen_lassen (ids oder alle ungeprüften).
        None = keine einfache Aktion."""
        aktion = str(daten.get("aktion") or "").strip().lower()
        if aktion not in ("gesehen", "ungesehen", "ausblenden", "einblenden", "behalten", "entfernen",
                          "neu_auswerten", "erledigt", "wieder_oeffnen", "pruefen_lassen"):
            return None
        if aktion == "gesehen" and wahr(daten.get("alle")):
            jetzt = _iso()
            anzahl = 0
            for m in self.daten["mails"].values():
                if not m.get("gesehen"):
                    m["gesehen"] = jetzt
                    anzahl += 1
            self.speichern()
            return {"ok": True, "anzahl": anzahl}
        if aktion == "pruefen_lassen" and wahr(daten.get("alle")):
            return self.pruefen_lassen(self.ungeprueft())
        roh = daten.get("ids") or daten.get("id")
        ids = roh if isinstance(roh, list) else [roh]
        mails = [m for m in (self.mail(i) for i in ids[:MAIL_MAX]) if m is not None]
        if not mails:
            return {"ok": False, "fehler": "Unbekannte Mail-Kennung."}
        if aktion == "pruefen_lassen":
            return self.pruefen_lassen(mails)
        erledigt = 0
        for m in mails:
            if aktion == "gesehen":
                m["gesehen"] = m.get("gesehen") or _iso()
            elif aktion == "ungesehen":
                m["gesehen"] = None
            elif aktion == "ausblenden":
                m.update(ausgeblendet=True, gesehen=m.get("gesehen") or _iso())
            elif aktion == "einblenden":
                m["ausgeblendet"] = False
            elif aktion == "behalten":
                m["behalten"] = wahr(daten.get("wert", True))
            elif aktion == "neu_auswerten":  # auf Wunsch: auch nachts und ohne Abstand zum letzten Start
                m.update(status="wartet", warte_auf_neu=bool(m.get("auswertung")), starts=0, wunsch=True,
                         erledigt=None)  # wer neu auswerten lässt, arbeitet wieder daran
            elif aktion == "erledigt":
                erledigt += self._erledigen(m, wahr(daten.get("aufgaben_erledigen", True)))
            elif aktion == "wieder_oeffnen":
                self._wieder_oeffnen(m)
            elif aktion == "entfernen":
                self._weg(m)
        self.speichern()
        erg: dict[str, Any] = {"ok": True, "anzahl": len(mails)}
        if aktion == "neu_auswerten":
            erg["sofort"] = self.k._sofort_planen()  # noqa: SLF001
        if aktion == "erledigt":
            erg["aufgaben_erledigt"] = erledigt
            erg["aufgaben_offen"] = sum(len(offene_aufgaben(m)) for m in mails)
        return erg

    @staticmethod
    def _erledigen(m: dict[str, Any], aufgaben_erledigen: bool) -> int:
        """Mail als erledigt markieren (gesehen, aus „Alle“, nicht mehr zu Claude); offene Aufgaben auf Wunsch mit
        abhaken – gemerkt (mit_mail), damit „Wieder öffnen“ genau diese zurückholt."""
        jetzt = _iso()
        m.update(erledigt=m.get("erledigt") or jetzt, gesehen=m.get("gesehen") or jetzt, wunsch=False)
        anzahl = 0
        if aufgaben_erledigen:
            for x in offene_aufgaben(m):
                x.update(erledigt=jetzt, status="erledigt", mit_mail=True)
                anzahl += 1
        return anzahl

    @staticmethod
    def _wieder_oeffnen(m: dict[str, Any]) -> None:
        m["erledigt"] = None
        for x in m.get("aufgaben") or []:
            if x.pop("mit_mail", False) and x.get("erledigt"):
                x["erledigt"] = None
                if x.get("status") == "erledigt":
                    x["status"] = "offen"

    def _weg(self, m: dict[str, Any]) -> None:
        """Aus der Liste nehmen (die UID bleibt bekannt – die Mail kommt nicht wieder), Text löschen."""
        self.daten["mails"].pop(m["id"], None)
        self.k.entry.async_create_background_task(self.hass, self._datei_loeschen(m["id"]),
                                                  "pebs_assistent mail löschen")

    def pruefen_lassen(self, mails: list[dict[str, Any]]) -> dict[str, Any]:
        """Knopf „Claude prüfen lassen“: noch nicht ausgewertete Mails gleich auswerten, schon ausgewertete nur auf Spam
        und den Abmelde-Link prüfen – sofort (auch nachts), je Lauf bis zu MAIL_JE_LAUF Mails; weitere Läufe folgen
        von selbst. Ohne Sofort-Start nimmt sie der nächste geplante Lauf."""
        if not mails:
            return {"ok": True, "anzahl": 0, "sofort": "nichts", "hinweis": "Alle Mails sind schon geprüft."}
        neu = pruefen = 0
        for m in mails:
            if m.get("status") == "wartet" or not m.get("auswertung"):
                m.update(status="wartet", wunsch=True, starts=0)
                neu += 1
            else:
                m.update(pruefen=True, wunsch=True, starts=0)
                pruefen += 1
        self.speichern()
        fehlt = [m for m in mails if m.get("kopf_v") != MAIL_KOPF_V]
        if fehlt:  # Echtheit und Abmelde-Wege schon einmal nachlesen, bis Claude die Mails holt
            self.k.entry.async_create_background_task(self.hass, self.nachlesen(fehlt[:200]),
                                                      "pebs_assistent mails nachlesen")
        sofort = self.k._sofort_planen()  # noqa: SLF001
        return {"ok": True, "anzahl": len(mails), "auswerten": neu, "pruefen": pruefen, "sofort": sofort,
                "laeufe": -(-len(mails) // MAIL_JE_LAUF), "naechster_lauf": self.k.naechster_lauf_iso()}

    # ------------------------------------------------------------ Für andere peBs-Integrationen

    async def postfach_lesen(self, daten: dict[str, Any]) -> dict[str, Any]:
        """Bestimmte Mails lesen (z. B. peBs Dexcom liest nach einer neuen Erkennung alle seine Mails neu)."""
        zugang = self.zugang()
        if zugang is None:
            return {"ok": False, "fehler": "Im peBs Assistenten ist kein Postfach eingerichtet."}
        heute = dt_util.now().date()
        ab = datum_sauber(daten.get("ab"), heute) or (heute - timedelta(days=365)).isoformat()
        absender = [txt(a, 100) for a in (daten.get("absender") or []) if txt(a, 100)][:10]
        try:
            max_n = max(1, min(300, int(daten.get("max") or 100)))
            text_len = max(200, min(MAIL_TEXT_MAX, int(daten.get("text_len") or 8000)))
        except (TypeError, ValueError):
            max_n, text_len = 100, 8000
        try:
            r = await self.hass.async_add_executor_job(partial(
                postfach.suchen, zugang, gmail_abfrage=txt(daten.get("suche"), 400), absender=absender,
                ab=datetime.fromisoformat(ab).date(), bekannte=[str(x) for x in daten.get("bekannte") or []][:5000],
                max_n=max_n, text_len=text_len, tz=dt_util.now().tzinfo,
                nur_uids=[str(x) for x in daten.get("uids") or []][:300] or None,
                textart="einfach" if str(daten.get("textart") or "") == "einfach" else ""))
        except postfach.AnmeldungFehler:
            return {"ok": False, "fehler": "Anmeldung am Postfach fehlgeschlagen (bei Gmail ein App-Passwort)."}
        except Exception as err:  # noqa: BLE001
            return {"ok": False, "fehler": f"Postfach gerade nicht erreichbar ({txt(err, 150)})."}
        return {"ok": True, **r}

    # ------------------------------------------------------------ Sofort-Start der Claude-Aufgabe für Mails

    def sofort_ids(self, jetzt: datetime | None = None) -> list[str]:
        """Wartende Mails, für die die Aufgabe jetzt gestartet werden darf (Einstellung, Ruhezeit, Abstand)."""
        jetzt = jetzt or dt_util.now()
        art = str(self.k.opt.get(CONF_MAIL_CLAUDE) or "3")
        wartend = [m for m in self.wartend() if int(m.get("starts") or 0) < MAX_SOFORT_JE_MAIL]
        if not wartend:
            return []
        if any(m.get("wunsch") for m in wartend):  # „Neu auswerten“ in der Karte: gleich
            return [m["id"] for m in wartend]
        if art == "lauf" or in_ruhe(jetzt):
            return []
        naechster = self.k._naechster_lauf()  # noqa: SLF001
        if naechster is not None and timedelta(0) <= naechster - jetzt <= timedelta(seconds=MAIL_VOR_PLAN_S):
            return []  # der geplante Lauf kommt gleich und nimmt die Mails mit
        letzter = _zeit(self.daten["stand"].get("sofort_start"))
        if art == "sofort":
            aelteste = min((_zeit(m.get("geholt")) or jetzt) for m in wartend)
            if (jetzt - aelteste).total_seconds() < MAIL_SOFORT_PAUSE_S:
                return []
            if letzter and (jetzt - letzter).total_seconds() < 15 * 60:
                return []
        else:
            try:
                stunden = max(1, int(art))
            except ValueError:
                stunden = 3
            if letzter and (jetzt - letzter).total_seconds() < stunden * 3600:
                return []
        return [m["id"] for m in wartend]

    def gestartet(self, ids: list[str], jetzt: datetime) -> None:
        """Ein Lauf nimmt höchstens MAIL_JE_LAUF Mails (die neuesten, wie fuer_claude sie liefert) – nur sie zählen als
        gestartet. So kommen bei vielen wartenden Mails (z. B. nach „Claude prüfen lassen“) alle nacheinander dran."""
        self.daten["stand"]["sofort_start"] = _iso(jetzt)
        for mail_id in ids[:MAIL_JE_LAUF]:
            if (m := self.mail(mail_id)) is not None:
                m["starts"] = int(m.get("starts") or 0) + 1

    # ------------------------------------------------------------ Aufräumen

    @staticmethod
    def behalten(m: dict[str, Any], jetzt: datetime) -> bool:
        if m.get("behalten") or offene_aufgaben(m):
            return True
        if SL.behalten(m, jetzt.date()):  # ab 1.66.0: steht in der Steuerliste – bleibt, bis die Erklärung durch ist
            return True
        grenze = (jetzt - timedelta(days=AUFGABEN_ERLEDIGT_TAGE)).isoformat()
        if any(str(a.get("erledigt") or "") > grenze for a in m.get("aufgaben") or []):
            return True
        if any(a.get("status") in ("geplant", "faellig", "laeuft") or (a.get("status") == "beantwortet" and
                                                                        not a.get("gelesen"))
               for a in m.get("auftraege") or []):
            return True
        return any(z.get("status") in ("laeuft", "geplant") for z in m.get("zuordnungen") or [])

    def aufraeumen(self, jetzt: datetime) -> int:
        try:
            tage = max(7, int(self.k.opt.get(CONF_MAIL_AUFBEWAHREN) or 45))
        except (TypeError, ValueError):
            tage = 45
        grenze = jetzt - timedelta(days=tage)
        werbung = jetzt - timedelta(days=MAIL_WERBUNG_TAGE)
        weg: list[str] = []
        kandidaten = []
        for m in self.daten["mails"].values():
            if self.behalten(m, jetzt):
                continue
            d = _zeit(m.get("datum")) or _zeit(m.get("geholt"))
            if d is None:
                continue
            # ab 1.90.0: Rechnung ohne gefundene Zahlung bleibt, eine gefundene so lange wie ein Dokument (Link an der Buchung)
            if self.k.zahlung_offen(m) or ((m.get("zahlung") or {}).get("beleg")
                                           and d > jetzt - timedelta(days=AUFBEWAHREN_TAGE)):
                continue
            kandidaten.append((d, m["id"]))
            if d < grenze or (m.get("kategorie") in ML.WERBUNG and not m.get("aufgaben") and d < werbung):
                weg.append(m["id"])
        zu_viel = len(self.daten["mails"]) - len(weg) - MAIL_MAX
        if zu_viel > 0:
            for _d, mail_id in sorted(kandidaten):
                if zu_viel <= 0:
                    break
                if mail_id not in weg:
                    weg.append(mail_id)
                    zu_viel -= 1
        for mail_id in weg:
            self.daten["mails"].pop(mail_id, None)
        if weg:
            ordner = self.hass.config.path(ORDNER, MAIL_ORDNER)
            self.k.entry.async_create_background_task(
                self.hass, self._dateien_aufraeumen(ordner), "pebs_assistent mails aufräumen")
        # bekannte UIDs: nur so lange, wie sie im Suchfenster auftauchen können
        alt = (jetzt - timedelta(days=10)).isoformat()
        for uid, wert in list(self.daten["bekannt"].items()):
            mail_id, geholt = (wert + ["", ""])[:2] if isinstance(wert, list) else ("", "")
            if mail_id not in self.daten["mails"] and str(geholt) < alt:
                self.daten["bekannt"].pop(uid, None)
        if weg:
            self.speichern()
        return len(weg)

    async def _datei_loeschen(self, mail_id: str) -> None:
        await self.hass.async_add_executor_job(dateien.loeschen, self._pfad(mail_id))

    async def _dateien_aufraeumen(self, ordner: str) -> None:
        namen = await self.hass.async_add_executor_job(dateien.dateien_in, ordner)
        for name in namen:
            if name.endswith(".txt") and name[:-4] not in self.daten["mails"]:
                await self.hass.async_add_executor_job(dateien.loeschen, os.path.join(ordner, name))

    # ------------------------------------------------------------ Anzeige

    def zaehler(self) -> dict[str, int]:
        mails = [m for m in self.daten["mails"].values() if not m.get("ausgeblendet")]
        return {
            "mails": len(mails),
            "mails_wartend": sum(1 for m in mails if self.wartet(m)),
            "mails_neu": sum(1 for m in mails if not m.get("gesehen")),
            "mails_zu_tun": sum(1 for m in mails if offene_aufgaben(m)),
            "mails_ungeprueft": len(self.ungeprueft(ohne_angefordert=True)),
            "mails_spam": sum(1 for m in mails if self._spam(m) and not m.get("erledigt")),
        }

    @staticmethod
    def _spam(m: dict[str, Any]) -> bool:
        a = m.get("auswertung") or {}
        return bool(a.get("spam") or a.get("phishing"))

    def status(self) -> dict[str, Any]:
        st = self.daten["stand"]
        z = self.zaehler()
        return {
            "an": self.an, "quelle": self.quelle, "eintrag_da": self._imap_eintrag() is not None,
            "konto": self.konto(), "zeit": st.get("zeit") or "", "fehler": st.get("fehler") or "",
            "fehler_zeit": st.get("fehler_zeit") or "", "neu": int(st.get("neu") or 0), "gmail": bool(st.get("gmail")),
            "ab": st.get("ab") or "", "laeuft": bool(st.get("laeuft")), "sofort_start": st.get("sofort_start") or "",
            "claude": str(self.k.opt.get(CONF_MAIL_CLAUDE) or "3"),
            "uebernehmen": str(self.k.opt.get(CONF_MAIL_UEBERNEHMEN) or "vorschlag"),
            "aufbewahren": int(self.k.opt.get(CONF_MAIL_AUFBEWAHREN) or 45), "labels": len(self.daten.get("labels") or []),
            "postfaecher": self.postfaecher(), "ziele": self.ziele_status(), **z,
        }

    def fuer_karte(self, m: dict[str, Any], *, kurz: bool = False) -> dict[str, Any]:
        a = m.get("auswertung") or {}
        heute = dt_util.now().date()
        dok_titel = {}
        for d in m.get("dokumente") or []:
            dok = self.k.daten["dokumente"].get(d.get("id"))
            dok_titel[d.get("id")] = ((dok or {}).get("auswertung") or {}).get("titel") or d.get("name")
        aus = {k: m.get(k) for k in ("id", "uid", "datum", "geholt", "von_name", "von", "an", "antwort_an", "betreff",
                                     "anhaenge", "labels", "posteingang", "gmail_wichtig", "gmail_kategorie", "liste",
                                     "kategorie", "status", "gesehen", "ausgeblendet", "behalten", "zuordnungen",
                                     "ablage", "ziel_vorschlag", "zu_gross", "warte_auf_neu", "auftraege", "name",
                                     "uebergeben")}
        aus.update(
            mail=True, vorschau=ML.kurz_text(m), titel=a.get("titel") or m.get("betreff") or "",
            kategorie_name=ML.KATEGORIEN.get(m.get("kategorie") or "", ""),
            auswertung=a or None, handlung=handlung_gesamt(m), frist=naechste_frist(m),
            frist_tage=logik.tage_bis(naechste_frist(m), heute),
            aufgaben=self.k.aufgaben_gelernt(
                m, [{**x, "status": logik.aufgabe_status(x)} for x in m.get("aufgaben") or []]),
            vergleich=logik.vergleich_anzeige(a.get("vergleich")),
            dokumente=[{**d, "titel": dok_titel.get(d.get("id")) or d.get("name"),
                        "da": d.get("id") in self.k.daten["dokumente"]} for d in m.get("dokumente") or []],
            gmail_link=ML.gmail_link(self.konto(), m.get("gm_thrid"), m.get("gm_msgid"))
            if self.daten["stand"].get("gmail") else "",
            phishing=bool(a.get("phishing")), wichtig=bool(a.get("wichtig")),
            uebernehmen=a.get("uebernehmen") or [],
            erledigt=m.get("erledigt") or None, spam=bool(a.get("spam")), spam_grund=a.get("spam_grund") or "",
            wartet=self.wartet(m), pruefen=bool(m.get("pruefen")),
            ungeprueft=bool(m.get("auswertung")) and not a.get("spam_geprueft"),
            abmelden=ML.abmelden_bewerten(m), nach_abmeldung=m.get("nach_abmeldung") or None,
            echtheit=ML.echtheit_stufe(m.get("echtheit"), m.get("von") or "")[1] if m.get("kopf_v") else "",
            abstellen=self._abstellen_karte(m),
            # Zahlung (ab 1.42.0, Reiter Zahlungen): Stand, gefundene Zahlung, „Bezahlt“ von Hand, Vorschläge, Ablage
            rechnung=self.k.zahlung_status(m, heute, str(self.k.daten.get("abgleich", {}).get("bis") or "")),
            zahlung=m.get("zahlung") or None, zahlung_hand=m.get("zahlung_hand") or None,
            zahlung_vorschlaege=m.get("zahlung_vorschlaege") or [], zahlung_archiv=m.get("zahlung_archiv") or None,
            zahlung_suche=m.get("zahlung_suche") or None,  # ab 1.67.0: zuletzt „Nochmals suchen“
            **self._gmail_stand(m),
        )
        if kurz:
            aus.pop("auftraege", None)
        return aus

    def geraete(self) -> dict[str, dict[str, str]]:
        """Eigene Geräte, von denen Mails kommen können (für Claude: mail_geraete, für die Karte: Link zur
        Oberfläche) – die NAS und die FRITZ!Box nur, wenn ihre Integration eingerichtet ist."""
        aus: dict[str, dict[str, str]] = {}
        for schluessel, (name, domain) in ML.GERAETE.items():
            if schluessel == "nas":
                if self.k.nas.da():
                    aus[schluessel] = {"name": name, "link": self.k.nas.adresse(), "pfad": ""}
            elif domain:
                eintraege = self.hass.config_entries.async_entries(domain)
                if eintraege:
                    host = str((eintraege[0].data or {}).get("host") or "").strip()
                    aus[schluessel] = {"name": name, "link": f"http://{host}/" if host else "", "pfad": ""}
            else:  # Home Assistant selbst: Mails aus Automatisierungen
                aus[schluessel] = {"name": name, "link": "", "pfad": "/config/automation/dashboard"}
        return aus

    def _abstellen_karte(self, m: dict[str, Any]) -> dict[str, Any]:
        """Für die Karte: wie diese Post aufhört – mit Link zum eigenen Gerät (NAS, FRITZ!Box, Automatisierungen) bzw.
        zur Einstellungsseite des Absenders (nur https auf seiner Domain, siehe mail_logik.abstellen_pruefen)."""
        a = m.get("auswertung") or {}
        ab = dict(a.get("abstellen") or {})
        if not ab.get("art"):
            return {"geprueft": bool(a.get("abstellen_geprueft"))}
        g = self.geraete().get(ab.get("geraet") or "") or {}
        ab.update(geprueft=True, geraet_name=g.get("name") or "", geraet_link=g.get("link") or "",
                  geraet_pfad=g.get("pfad") or "", app_name=ML.NAS_APPS.get(ab.get("app") or "", ""),
                  link_domain=urlsplit(ab["link"]).hostname or "" if ab.get("link") else "")
        return ab

    def _gmail_stand(self, m: dict[str, Any]) -> dict[str, Any]:
        """Für die Karte: liegt die Mail noch im Postfach? Sonst der Grund für „In Gmail nicht zu öffnen, da …“, ein
        Satz dazu, ein kurzer Chip und – bei Papierkorb und Spam – der Link zu diesem Ordner in Gmail."""
        stand = ML.stand_im_postfach(m)
        gmail = bool(self.daten["stand"].get("gmail"))
        grund = ML.POSTFACH_GRUND.get(stand, "")
        if gmail and not grund and not ML.gmail_link(self.konto(), m.get("gm_thrid"), m.get("gm_msgid")):
            grund = ML.POSTFACH_GRUND["kennung"]
        return {"im_postfach": not stand, "postfach_stand": stand, "gmail_grund": grund if gmail else "",
                "postfach_satz": ML.POSTFACH_SATZ.get(stand, ""), "postfach_kurz": ML.POSTFACH_KURZ.get(stand, ""),
                "gmail_ordner": ML.gmail_ordner_link(self.konto(), stand) if gmail else "",
                "postfach_geprueft": ((m.get("postfach_stand") or {}).get("geprueft") or "") if gmail else ""}

    @classmethod
    def _passt(cls, m: dict[str, Any], filter_: str, *, mit_erledigten: bool = False) -> bool:
        """Gehört die Mail zu diesem Filter? Erledigte stehen nur unter „Erledigt“, bei den Aufräum-Filtern (Spam,
        Abmelden, Werbung …) und in der Suche (mit_erledigten)."""
        if filter_ == "ausgeblendet":
            return bool(m.get("ausgeblendet"))
        if m.get("ausgeblendet"):
            return False
        if filter_ == "erledigt":
            return bool(m.get("erledigt"))
        if m.get("erledigt") and not mit_erledigten and filter_ not in MIT_ERLEDIGTEN:
            return False
        a = m.get("auswertung") or {}
        if filter_ == "ungesehen":
            return not m.get("gesehen")
        if filter_ == "zu_tun":
            return bool(offene_aufgaben(m))
        if filter_ == "wichtig":
            return bool(a.get("wichtig")) or bool(offene_aufgaben(m)) or bool(a.get("phishing"))
        if filter_ == "wartet":
            return cls.wartet(m)
        if filter_ == "abmelden":
            return ML.abmelden_bewerten(m)["status"] in ("ok", "pruefen")
        if filter_ == "abstellbar":
            return (a.get("abstellen") or {}).get("art") in ("einstellung", "geraet")
        if filter_ == "werbung":
            return m.get("kategorie") in ML.WERBUNG
        if filter_ == "zugeordnet":
            return bool(m.get("zuordnungen") or m.get("dokumente"))
        if filter_ == "spam":
            return cls._spam(m)
        if filter_ == "phishing":
            return bool(a.get("phishing"))
        return True

    @staticmethod
    def _suche_passt(m: dict[str, Any], woerter: list[str]) -> bool:
        if not woerter:
            return True
        a = m.get("auswertung") or {}
        heu = " ".join(str(x or "") for x in (m.get("betreff"), m.get("von"), m.get("von_name"), m.get("vorschau"),
                                              a.get("titel"), a.get("zusammenfassung"), a.get("art"),
                                              " ".join(m.get("labels") or []),
                                              " ".join(x.get("name", "") for x in m.get("anhaenge") or []))).lower()
        return all(w in heu for w in woerter)

    def liste(self, filter_: str = "alle", suche: str = "", anzahl: int = 50, ab: int = 0,
              mail_id: str = "", auswahl: bool = False) -> dict[str, Any]:
        """Reiter „E-Mails“. auswahl (ab 1.75.0, „Alle in dieser Auswahl bearbeiten“): dazu alle Treffer in Kurzform
        (höchstens MAIL_AEHNLICHE_MAX, neueste zuerst) – die Liste zum Abwählen vor einer Aktion für alle."""
        filter_ = filter_ if filter_ in FILTER else "alle"
        woerter = [w for w in str(suche or "").lower().split() if w][:8]
        alle = self.neueste_zuerst()
        zahlen = {f: sum(1 for m in alle if self._passt(m, f)) for f in FILTER}
        # die Suche findet auch erledigte Mails (wie abgeschlossene Dokumente)
        treffer = [m for m in alle if self._passt(m, filter_, mit_erledigten=bool(woerter))
                   and self._suche_passt(m, woerter)]
        anzahl = max(1, min(400, int(anzahl or 50)))
        ab = max(0, int(ab or 0))
        seite = treffer[ab:ab + anzahl]
        gesucht = self.mail(mail_id) if mail_id else None
        if gesucht is not None and gesucht not in seite:  # Sprung zu einer Mail: oben dazu
            seite = [gesucht, *seite]
        aus = {"mails": [self.fuer_karte(m) for m in seite], "gesamt": len(treffer), "zahlen": zahlen,
               "postfach": self.status(), "labels": list(self.daten.get("labels") or [])}
        if auswahl:
            aus["auswahl"] = [self._auswahl_eintrag(m) for m in treffer[:MAIL_AEHNLICHE_MAX]]
            aus["auswahl_max"] = MAIL_AEHNLICHE_MAX
        return aus

    @staticmethod
    def _auswahl_eintrag(m: dict[str, Any]) -> dict[str, Any]:
        """Kurzform einer Mail für die Liste zum Abwählen (wie bei „ähnliche Mails“) – mit Claudes Label-Vorschlag,
        solange die Mail noch nicht abgelegt ist."""
        ab = m.get("ablage") or {}
        return {"id": m["id"], "betreff": m.get("betreff") or "", "von": _absender(m), "datum": m.get("datum") or "",
                "erledigt": bool(m.get("erledigt")), "gesehen": bool(m.get("gesehen")),
                "nicht_in_gmail": bool(ML.stand_im_postfach(m)),
                "label": "" if ab.get("erledigt") else str(ab.get("label") or ""),
                "abgelegt": str(ab.get("label") or "") if ab.get("erledigt") else ""}

    async def gmail_suchen(self, suche: str, max_n: int = MAIL_AEHNLICHE_MAX) -> dict[str, Any]:
        """„Alle in dieser Auswahl bearbeiten“ mit „im ganzen Gmail-Konto suchen“ (ab 1.75.0): Mails mit allen
        Suchwörtern, die nicht in der Liste stehen – nur lesend (postfach.gmail_suchen). Aktionen dafür wie bei „ähnliche
        Mails“ über den Dienst mail mit postfach ([{uid, gm_msgid}])."""
        woerter = ML.gmail_woerter(suche)
        aus: dict[str, Any] = {"ok": True, "woerter": woerter, "postfach": [], "postfach_mehr": False,
                               "postfach_fehler": "", "max": MAIL_AEHNLICHE_MAX}
        if not woerter:
            return {**aus, "ok": False, "fehler": "Bitte oben erst einen Suchbegriff eingeben."}
        if not self.daten["stand"].get("gmail"):
            return {**aus, "ok": False, "fehler": "Das ganze Postfach lässt sich nur bei Gmail durchsuchen."}
        zugang = self.zugang()
        if zugang is None:
            return {**aus, "ok": False, "fehler": "Kein Postfach eingerichtet."}
        try:
            max_n = max(1, min(MAIL_AEHNLICHE_MAX, int(max_n or MAIL_AEHNLICHE_MAX)))
        except (TypeError, ValueError):
            max_n = MAIL_AEHNLICHE_MAX
        ausser = {str(x.get("gm_msgid")) for x in self.daten["mails"].values() if x.get("gm_msgid")}
        try:
            r = await self.hass.async_add_executor_job(partial(
                postfach.gmail_suchen, zugang, woerter=woerter, ausser=ausser, max_n=max_n,
                max_suche=MAIL_AEHNLICHE_SUCHE, tz=dt_util.now().tzinfo))
            aus["postfach"] = [{**x, "von": f"{x['von_name']} <{x['von']}>" if x.get("von_name") else x["von"]}
                               for x in r.get("mails") or []]
            aus["postfach_mehr"] = bool(r.get("mehr"))
        except Exception as err:  # noqa: BLE001
            aus["postfach_fehler"] = f"Gmail gerade nicht durchsuchbar ({txt(err, 120) or type(err).__name__})."
        return aus

    def fuer_zu_tun(self) -> list[dict[str, Any]]:
        """Mails mit Aufgaben oder Rückfragen – für den Reiter „Zu tun“ (die Liste selbst kommt über den Websocket)."""
        return [self.fuer_karte(m) for m in self.neueste_zuerst()
                if [x for x in m.get("aufgaben") or [] if not x.get("geloescht")] or m.get("auftraege")]


def _pdf_bauen(titel: str, kopf: list[tuple[str, str]], text: str, fuss: str) -> bytes:
    from .pdf_bauen import text_zu_pdf  # noqa: PLC0415

    return text_zu_pdf(titel, kopf, text, fuss)


def oeffentliche_adresse(host: str) -> bool:
    """Löst der Name nur zu Adressen im Internet auf (nicht ins eigene Netz, nicht auf Home Assistant selbst)? Schutz
    davor, dass ein Abmelde-Link Home Assistant Anfragen ins Heimnetz schicken lässt. Blockierend (DNS)."""
    if not host or "." not in host:
        return False
    try:
        infos = socket.getaddrinfo(host, 443, proto=socket.IPPROTO_TCP)
    except OSError:
        return False
    for info in infos:
        try:
            ip = ipaddress.ip_address(str(info[4][0]).split("%", 1)[0])
        except ValueError:
            return False
        if not ip.is_global or ip.is_multicast:
            return False
    return bool(infos)


async def abmelden_senden(korb: Mailkorb, url: str) -> int:
    """Ein-Klick-Abmeldung nach RFC 8058: POST mit „List-Unsubscribe=One-Click“ – ohne Cookies (eigene Sitzung), ohne
    Weiterleitungen zu folgen. Rückgabe: HTTP-Status."""
    import aiohttp  # noqa: PLC0415
    from homeassistant.helpers.aiohttp_client import async_create_clientsession  # noqa: PLC0415

    if korb._web is None:  # noqa: SLF001 – eine Sitzung je Start, Home Assistant schließt sie beim Beenden
        korb._web = async_create_clientsession(korb.hass, cookie_jar=aiohttp.DummyCookieJar())  # noqa: SLF001
    async with korb._web.post(  # noqa: SLF001
        url, data=b"List-Unsubscribe=One-Click", allow_redirects=False, timeout=aiohttp.ClientTimeout(total=20),
        headers={"Content-Type": "application/x-www-form-urlencoded",
                 "User-Agent": f"HomeAssistant-peBs-Assistent/{VERSION} (List-Unsubscribe One-Click)"},
    ) as antwort:
        return int(antwort.status or 0)
