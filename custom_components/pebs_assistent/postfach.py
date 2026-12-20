"""Postfach lesen (IMAP) – blockierend, über ``hass.async_add_executor_job`` aufrufen.

Gelesen wird ausschließlich mit ``BODY.PEEK`` aus einem schreibgeschützt geöffneten Ordner: nichts wird als gelesen
markiert, verschoben oder gelöscht. Ausnahmen – nur auf Knopfdruck in der Karte – sind ``label_setzen`` (Gmail-Label
setzen, auf Wunsch aus dem Posteingang nehmen) und ``verschieben`` (in den Papierkorb oder den Spam-Ordner).

- Gmail (erkannt an der Server-Fähigkeit ``X-GM-EXT-1``): Ordner „Alle Nachrichten“ (Merkmal ``\\All``), Suche mit
  der Gmail-Syntax; eingehend = alles außer Gesendet, Entwürfe und Chats (an sich selbst geschickte Mails im
  Posteingang zählen mit). Dazu Nachrichten- und Unterhaltungskennung, Labels und die Gmail-Kategorie.
- Andere Anbieter: Posteingang mit ``SINCE``.
"""

from __future__ import annotations

from datetime import date, datetime, timezone
import email
from email.utils import parsedate_to_datetime
import imaplib
import re
import ssl
from typing import Any

from . import mail_logik as ML

ZEITLIMIT_S = 60
MAX_MAIL_BYTES = 40 * 1024 * 1024  # größere Mails: nur Kopfzeilen
_MONATE = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
# Ziele von „verschieben“ (Merkmal nach RFC 6154) und Namen, falls der Server kein Merkmal nennt
ZIEL_MERKMAL = {"papierkorb": "\\Trash", "spam": "\\Junk"}
SONDERORDNER_NAMEN = {
    "\\Trash": ("[Gmail]/Papierkorb", "[Google Mail]/Papierkorb", "[Gmail]/Trash", "[Google Mail]/Trash", "Papierkorb",
                "Trash", "Gelöschte Elemente", "Deleted Items", "Deleted", "INBOX.Trash", "INBOX.Papierkorb"),
    "\\Junk": ("[Gmail]/Spam", "[Google Mail]/Spam", "Spam", "Junk", "Junk-E-Mail", "Junk E-Mail", "Spamverdacht",
               "INBOX.Spam", "INBOX.Junk"),
}


class PostfachFehler(Exception):
    """Allgemeiner Fehler beim Postfach."""


class AnmeldungFehler(PostfachFehler):
    """Benutzername oder Passwort falsch (bei Gmail: App-Passwort nötig)."""


class VerbindungFehler(PostfachFehler):
    """Server nicht erreichbar."""


def _quote(s: str) -> str:
    return '"' + str(s).replace("\\", "\\\\").replace('"', '\\"') + '"'


def _imap_datum(tag: date) -> str:
    return f"{tag.day:02d}-{_MONATE[tag.month - 1]}-{tag.year}"


def _antwort_text(teil: Any) -> str:
    if isinstance(teil, tuple):
        return "".join(_antwort_text(x) for x in teil[:1])
    if isinstance(teil, bytes):
        return teil.decode("utf-8", errors="replace")
    return str(teil or "")


def _labels_lesen(s: str) -> list[str]:
    """Inhalt von X-GM-LABELS (…): Atome und Strings in Anführungszeichen, Namen in IMAP-UTF-7."""
    m = re.search(r"X-GM-LABELS \(", s)
    if not m:
        return []
    i = m.end()
    aus: list[str] = []
    while i < len(s) and s[i] != ")":
        if s[i] == " ":
            i += 1
            continue
        if s[i] == '"':
            j = i + 1
            wert = []
            while j < len(s) and s[j] != '"':
                if s[j] == "\\" and j + 1 < len(s):
                    j += 1
                wert.append(s[j])
                j += 1
            aus.append("".join(wert))
            i = j + 1
        else:
            j = i
            while j < len(s) and s[j] not in " )":
                j += 1
            aus.append(s[i:j])
            i = j
    return [ML.utf7_dekodieren(x) for x in aus if x]


def _meta_lesen(s: str) -> dict[str, Any]:
    def zahl(name: str) -> str:
        m = re.search(name + r" (\d+)", s)
        return m.group(1) if m else ""

    flags = re.search(r"FLAGS \(([^)]*)\)", s)
    return {"uid": zahl("UID"), "groesse": int(zahl("RFC822.SIZE") or 0), "gm_msgid": zahl("X-GM-MSGID"),
            "gm_thrid": zahl("X-GM-THRID"), "labels": _labels_lesen(s),
            "flags": (flags.group(1).split() if flags else [])}


class Sitzung:
    """Anmelden, Ordner wählen (Gmail: „Alle Nachrichten“), am Ende abmelden."""

    def __init__(self, zugang: dict[str, Any], *, schreiben: bool = False) -> None:
        self.z = zugang
        self.schreiben = schreiben
        self.v: imaplib.IMAP4_SSL | None = None
        self.gmail = False
        self.ordner = "INBOX"
        self.uidvalidity = ""

    def __enter__(self) -> Sitzung:
        kontext = ssl.create_default_context()
        if self.z.get("verify_ssl") is False:
            kontext.check_hostname = False
            kontext.verify_mode = ssl.CERT_NONE
        try:
            self.v = imaplib.IMAP4_SSL(self.z["server"], int(self.z.get("port") or 993), ssl_context=kontext,
                                       timeout=ZEITLIMIT_S)
        except Exception as err:  # noqa: BLE001
            raise VerbindungFehler(str(err)[:200] or type(err).__name__) from err
        try:
            self.v.login(self.z["benutzer"], self.z["passwort"])
        except imaplib.IMAP4.error as err:
            self._abmelden()
            raise AnmeldungFehler(str(err)[:200]) from err
        except Exception as err:  # noqa: BLE001
            self._abmelden()
            raise VerbindungFehler(str(err)[:200] or type(err).__name__) from err
        self.gmail = "X-GM-EXT-1" in (self.v.capabilities or ())
        self.ordner = self._ordner_finden()
        typ, _ = self.v.select(_quote(ML.utf7_kodieren(self.ordner)), readonly=not self.schreiben)
        if typ != "OK":
            self._abmelden()
            raise PostfachFehler(f"Ordner „{self.ordner}“ nicht gefunden.")
        try:
            antwort = self.v.response("UIDVALIDITY")[1]
            self.uidvalidity = _antwort_text((antwort or [b""])[0]).strip()
        except Exception:  # noqa: BLE001
            self.uidvalidity = ""
        return self

    def __exit__(self, *_: Any) -> None:
        self._abmelden()

    def _abmelden(self) -> None:
        if self.v is None:
            return
        try:
            self.v.logout()
        except Exception:  # noqa: BLE001
            pass
        self.v = None

    def ordner_liste(self) -> list[tuple[list[str], str]]:
        """(Merkmale, Name) aller Ordner bzw. Labels."""
        typ, liste = self.v.list()  # type: ignore[union-attr]
        aus = []
        for zeile in liste or []:
            text = _antwort_text(zeile)
            m = re.match(r'\(([^)]*)\)\s+(?:"[^"]*"|NIL)\s+(.*)$', text)
            if not m:
                continue
            name = m.group(2).strip()
            if name.startswith('"') and name.endswith('"'):
                name = name[1:-1].replace('\\"', '"').replace("\\\\", "\\")
            aus.append((m.group(1).split(), ML.utf7_dekodieren(name)))
        return aus

    def _ordner_finden(self) -> str:
        gewuenscht = str(self.z.get("ordner") or "").strip()
        if gewuenscht:
            return gewuenscht
        if self.gmail:
            for merkmale, name in self.ordner_liste():
                if "\\All" in merkmale:
                    return name
        return "INBOX"

    def suchen(self, kriterien: str) -> list[str]:
        """UID SEARCH mit Gmail-Syntax (X-GM-RAW) bzw. IMAP-Kriterien."""
        v = self.v
        assert v is not None
        if self.gmail:
            if kriterien.isascii():
                typ, daten = v.uid("SEARCH", "X-GM-RAW", _quote(kriterien))
            else:
                v.literal = kriterien.encode("utf-8")
                typ, daten = v.uid("SEARCH", "CHARSET", "UTF-8", "X-GM-RAW")
        else:
            typ, daten = v.uid("SEARCH", kriterien)
        if typ != "OK":
            raise PostfachFehler(f"Suche fehlgeschlagen: {_antwort_text((daten or [b''])[0])[:120]}")
        return [u.decode() if isinstance(u, bytes) else str(u) for u in ((daten or [b""])[0] or b"").split()]

    def metadaten(self, uids: list[str]) -> dict[str, dict[str, Any]]:
        """Größe, Merker und (Gmail) Kennungen und Labels – für viele Mails mit einem Befehl."""
        if not uids:
            return {}
        teile = "UID RFC822.SIZE FLAGS" + (" X-GM-MSGID X-GM-THRID X-GM-LABELS" if self.gmail else "")
        aus: dict[str, dict[str, Any]] = {}
        for start in range(0, len(uids), 100):
            stueck = ",".join(uids[start:start + 100])
            typ, daten = self.v.uid("FETCH", stueck, f"({teile})")  # type: ignore[union-attr]
            if typ != "OK":
                continue
            puffer = ""
            for eintrag in daten or []:
                if eintrag is None:
                    continue
                if isinstance(eintrag, tuple):  # Label als Literal: Kopf und Inhalt aneinanderhängen
                    puffer += _antwort_text(eintrag[0]) + _antwort_text(eintrag[1] if len(eintrag) > 1 else b"")
                    continue
                puffer += _antwort_text(eintrag)
                if puffer.count("(") <= puffer.count(")"):
                    meta = _meta_lesen(puffer)
                    if meta["uid"]:
                        aus[meta["uid"]] = meta
                    puffer = ""
        return aus

    def roh(self, uid: str) -> bytes | None:
        typ, daten = self.v.uid("FETCH", str(uid), "(BODY.PEEK[])")  # type: ignore[union-attr]
        if typ != "OK":
            return None
        for stueck in daten or []:
            if isinstance(stueck, tuple) and len(stueck) > 1 and isinstance(stueck[1], bytes):
                return stueck[1]
        return None

    def kopf_kurz(self, uids: list[str], tz: Any) -> list[dict[str, Any]]:
        """Betreff, Absender und Datum vieler Mails mit einem Befehl (nur lesend, BODY.PEEK) – mit UID und (Gmail)
        Nachrichtenkennung. Für „ähnliche Mails“."""
        if not uids:
            return []
        teile = "UID" + (" X-GM-MSGID" if self.gmail else "") + " BODY.PEEK[HEADER.FIELDS (SUBJECT FROM DATE)]"
        typ, daten = self.v.uid("FETCH", ",".join(uids), f"({teile})")  # type: ignore[union-attr]
        if typ != "OK":
            raise PostfachFehler(f"Kopfzeilen nicht lesbar: {_antwort_text((daten or [b''])[0])[:120]}")
        roh: list[tuple[dict[str, Any], bytes]] = []
        for teil in daten or []:
            if isinstance(teil, tuple) and len(teil) >= 2:
                roh.append((_meta_lesen(_antwort_text(teil[0])), teil[1] if isinstance(teil[1], bytes) else b""))
            elif isinstance(teil, bytes) and roh:  # UID oder Kennung erst nach dem Literal
                rest = _meta_lesen(_antwort_text(teil))
                for k in ("uid", "gm_msgid"):
                    if not roh[-1][0].get(k) and rest.get(k):
                        roh[-1][0][k] = rest[k]
        aus = []
        for meta, kopf in roh:
            if not meta.get("uid"):
                continue
            msg = email.message_from_bytes(kopf)
            name, adr = ML.adresse(msg.get("From"))
            aus.append({"uid": meta["uid"], "gm_msgid": meta.get("gm_msgid") or "",
                        "betreff": ML.kopf(msg.get("Subject")), "von": adr, "von_name": name,
                        "datum": _datum(str(msg.get("Date") or ""), tz)})
        return aus

    def kopf_roh(self, uid: str) -> bytes | None:
        typ, daten = self.v.uid("FETCH", str(uid), "(BODY.PEEK[HEADER])")  # type: ignore[union-attr]
        if typ != "OK":
            return None
        for stueck in daten or []:
            if isinstance(stueck, tuple) and len(stueck) > 1 and isinstance(stueck[1], bytes):
                return stueck[1]
        return None

    def uid_von_msgid(self, gm_msgid: str) -> str | None:
        if not self.gmail or not gm_msgid:
            return None
        typ, daten = self.v.uid("SEARCH", "X-GM-MSGID", str(gm_msgid))  # type: ignore[union-attr]
        if typ != "OK":
            return None
        uids = ((daten or [b""])[0] or b"").split()
        return uids[0].decode() if uids else None

    def faehigkeiten(self) -> set[str]:
        """Fähigkeiten des Servers nach der Anmeldung (Gmail nennt MOVE und UIDPLUS erst dann)."""
        try:
            typ, daten = self.v.capability()  # type: ignore[union-attr]
        except Exception:  # noqa: BLE001
            typ, daten = "NO", []
        roh = " ".join(_antwort_text(x) for x in (daten or []) if x) if typ == "OK" else ""
        return {x.upper() for x in roh.split()} | {str(x).upper() for x in (self.v.capabilities or ())}  # type: ignore[union-attr]

    def sonderordner(self, merkmal: str, liste: list[tuple[list[str], str]] | None = None) -> str:
        """Papierkorb (\\Trash) bzw. Spam-Ordner (\\Junk): am Merkmal des Servers (RFC 6154; Gmail auch auf Deutsch
        „[Gmail]/Papierkorb“), sonst an üblichen Namen. liste: schon geholte Ordnerliste (spart ein LIST)."""
        liste = self.ordner_liste() if liste is None else liste
        for merkmale, name in liste:
            if merkmal.lower() in (m.lower() for m in merkmale):
                return name
        for wunsch in SONDERORDNER_NAMEN.get(merkmal, ()):
            for merkmale, name in liste:
                if name.lower() == wunsch.lower() and "\\noselect" not in (m.lower() for m in merkmale):
                    return name
        return ""

    def vorhanden(self, uid: str) -> bool:
        typ, daten = self.v.uid("FETCH", str(uid), "(UID)")  # type: ignore[union-attr]
        return typ == "OK" and any(isinstance(x, (bytes, tuple)) and x for x in daten or [])

    def uid_verschieben(self, uid: str, ordner: str, faehig: set[str]) -> None:
        """Eine Mail in einen anderen Ordner: MOVE (RFC 6851), sonst kopieren, als gelöscht markieren und – mit UIDPLUS
        – genau diese Mail endgültig aus dem bisherigen Ordner nehmen."""
        v = self.v
        assert v is not None
        ziel = _quote(ML.utf7_kodieren(ordner))
        if "MOVE" in faehig:
            typ, daten = v.uid("MOVE", str(uid), ziel)
            if typ != "OK":
                raise PostfachFehler(f"Verschieben abgelehnt: {_antwort_text((daten or [b''])[0])[:120]}")
            return
        typ, daten = v.uid("COPY", str(uid), ziel)
        if typ != "OK":
            raise PostfachFehler(f"Kopieren abgelehnt: {_antwort_text((daten or [b''])[0])[:120]}")
        typ, daten = v.uid("STORE", str(uid), "+FLAGS.SILENT", "(\\Deleted)")
        if typ != "OK":
            raise PostfachFehler("Kopiert, aber am alten Platz nicht als gelöscht markiert.")
        if "UIDPLUS" in faehig:
            v.uid("EXPUNGE", str(uid))


def _datum(roh_datum: str, tz: Any) -> str:
    try:
        d = parsedate_to_datetime(roh_datum)
        if d.tzinfo is None:
            d = d.replace(tzinfo=timezone.utc)
        return d.astimezone(tz).isoformat(timespec="minutes")
    except Exception:  # noqa: BLE001
        return ""


def _mail_aus(s: Sitzung, uid: str, meta: dict[str, Any], *, text_len: int, tz: Any) -> dict[str, Any] | None:
    gross = meta.get("groesse", 0) > MAX_MAIL_BYTES
    roh = s.kopf_roh(uid) if gross else s.roh(uid)
    if roh is None:
        return None
    m = ML.mail_lesen(roh, text_len=text_len)
    if gross:
        m["text"] = "(Die Mail ist größer als 40 MB – nur die Kopfzeilen wurden gelesen.)"
        m["zu_gross"] = True
    m["datum"] = _datum(m.pop("datum_roh", ""), tz)
    m.update(uid=uid, gm_msgid=meta.get("gm_msgid") or "", gm_thrid=meta.get("gm_thrid") or "",
             labels=ML.labels_filtern(meta.get("labels") or []), gelesen="\\Seen" in (meta.get("flags") or []),
             gmail_wichtig="\\Important" in (meta.get("labels") or []),
             posteingang="\\Inbox" in (meta.get("labels") or []), groesse=meta.get("groesse") or len(roh))
    return m


def pruefen(zugang: dict[str, Any]) -> dict[str, Any]:
    """Anmelden und Ordner wählen – ohne etwas zu lesen. Liefert gmail, ordner."""
    with Sitzung(zugang) as s:
        return {"gmail": s.gmail, "ordner": s.ordner}


def abrufen(zugang: dict[str, Any], *, seit: datetime, bekannte: set[str], max_neu: int, text_len: int,
            tz: Any, pruefen: list[dict[str, Any]] | None = None, max_suchen: int = 150) -> dict[str, Any]:
    """Eingegangene Mails seit „seit“, die noch nicht bekannt sind (neueste zuerst, höchstens max_neu). Bei Gmail
    dazu in derselben Sitzung: Liegen die Mails aus pruefen ([{id, uid, gm_msgid, bisher, details}]) noch in „Alle
    Nachrichten“ – also in Gmail zu öffnen? Ergebnis unter „stand“ (siehe ``vorhanden_pruefen``)."""
    with Sitzung(zugang) as s:
        epoch = int(seit.timestamp())
        if s.gmail:
            uids = set(s.suchen(f"after:{epoch} -in:sent -in:drafts -in:chats"))
            uids |= set(s.suchen(f"after:{epoch} in:inbox in:sent"))  # an sich selbst geschickt
        else:
            uids = set(s.suchen(f"SINCE {_imap_datum(seit.date())}"))
        neu = sorted((u for u in uids if u not in bekannte), key=lambda u: int(u) if u.isdigit() else 0, reverse=True)
        auswahl = neu[:max_neu]
        kategorien: dict[str, str] = {}
        if s.gmail and auswahl:
            for kat in ML.GMAIL_KATEGORIEN:
                try:
                    for u in s.suchen(f"after:{epoch} category:{kat}"):
                        kategorien.setdefault(u, kat)
                except PostfachFehler:
                    continue
        metas = s.metadaten(auswahl)
        mails = []
        for uid in auswahl:
            m = _mail_aus(s, uid, metas.get(uid) or {}, text_len=text_len, tz=tz)
            if m is not None:
                m["gmail_kategorie"] = kategorien.get(uid, "")
                mails.append(m)
        aus = {"gmail": s.gmail, "ordner": s.ordner, "uidvalidity": s.uidvalidity, "anzahl": len(uids),
               "neu": mails, "mehr": len(neu) > len(auswahl)}
        if s.gmail and pruefen:  # zuletzt: wählt dafür eventuell Papierkorb und Spam aus
            try:
                aus["stand"] = vorhanden_pruefen(s, pruefen, max_suchen=max_suchen)
            except (PostfachFehler, imaplib.IMAP4.error, OSError) as err:
                aus["stand_fehler"] = str(err)[:150] or type(err).__name__
        return aus


def roh_holen(zugang: dict[str, Any], *, uid: str, gm_msgid: str = "", uidvalidity: str = "") -> bytes:
    """Rohtext einer Mail (für Anhänge und den Mailtext als PDF). Bei Gmail über die Nachrichtenkennung – liegt sie
    nicht mehr in „Alle Nachrichten“, auch aus dem Papierkorb oder dem Spam-Ordner (nur lesend)."""
    with Sitzung(zugang) as s:
        echte_uid = s.uid_von_msgid(gm_msgid) if gm_msgid else None
        if echte_uid is None and s.gmail and gm_msgid:
            echte_uid = _in_papierkorb_oder_spam(s, gm_msgid)  # wählt dabei diesen Ordner aus
            if echte_uid is None:
                raise PostfachFehler("Die Mail ist in Gmail nicht mehr zu finden – endgültig gelöscht.")
        if echte_uid is None:
            if uidvalidity and s.uidvalidity and uidvalidity != s.uidvalidity:
                raise PostfachFehler("Die Mail ist im Postfach nicht mehr zu finden.")
            echte_uid = uid
        roh = s.roh(echte_uid)
        if roh is None:
            raise PostfachFehler("Die Mail ist im Postfach nicht mehr zu finden.")
        return roh


def suchen(zugang: dict[str, Any], *, gmail_abfrage: str, absender: list[str], ab: date, bekannte: list[str],
           max_n: int, text_len: int, tz: Any, nur_uids: list[str] | None = None, textart: str = "") -> dict[str, Any]:
    """Für andere peBs-Integrationen (z. B. Dexcom): bestimmte Mails seit „ab“ lesen – Rohfelder uid, datum, von,
    betreff, text (wie deren eigener Abruf; textart „einfach“: Text wie ein einfacher Leser, siehe
    ``mail_logik.text_einfach``)."""
    bek = set(bekannte or [])
    with Sitzung(zugang) as s:
        if nur_uids:
            uids = [str(u) for u in nur_uids]
        elif s.gmail:
            abfrage = f"after:{ab.strftime('%Y/%m/%d')} " + (gmail_abfrage or "")
            uids = s.suchen(abfrage.strip())
        else:
            von = " ".join(f"FROM {_quote(a)}" for a in absender if a)
            kriterien = f"SINCE {_imap_datum(ab)}"
            if len(absender) > 1:
                kriterien += " " + "OR " * (len(absender) - 1) + von
            elif von:
                kriterien += " " + von
            uids = s.suchen(kriterien)
        mails = []
        for uid in reversed(uids):
            if uid in bek or len(mails) >= max_n:
                continue
            roh = s.roh(uid)
            if roh is None:
                continue
            msg = email.message_from_bytes(roh)
            name, adr = ML.adresse(msg.get("From"))
            text = (ML.text_einfach(msg, max(text_len, 200)) if textart == "einfach"
                    else ML.text_aus(msg, max(text_len, 200)))
            mails.append({"uid": uid, "datum": _datum(str(msg.get("Date") or ""), tz),
                          "von": f"{name} <{adr}>".strip() if name else adr, "betreff": ML.kopf(msg.get("Subject")),
                          "text": text})
        return {"uids": uids, "mails": mails, "ordner": s.ordner, "gmail": s.gmail}


def labels_lesen(zugang: dict[str, Any]) -> list[str]:
    """Eigene Gmail-Labels (bzw. Ordner) – ohne Posteingang und Systemordner."""
    with Sitzung(zugang) as s:
        aus = []
        for merkmale, name in s.ordner_liste():
            if "\\Noselect" in merkmale or "\\NoSelect" in merkmale or name.upper() == "INBOX":
                continue
            if name.startswith(("[Gmail]", "[Google Mail]")) or any(m in merkmale for m in (
                    "\\All", "\\Sent", "\\Drafts", "\\Junk", "\\Trash", "\\Flagged", "\\Important")):
                continue
            aus.append(name)
        return sorted(set(aus), key=str.lower)


def _label_anlegen(s: Sitzung, label: str, anlegen: bool) -> bool:
    """Fehlendes Gmail-Label anlegen (nur mit „anlegen“); True, wenn es neu ist."""
    kodiert = ML.utf7_kodieren(label)
    vorhanden = {name.lower() for _merkmale, name in s.ordner_liste()}
    if label.lower() in vorhanden:
        return False
    if not anlegen:
        raise PostfachFehler(f"Das Label „{label}“ gibt es nicht.")
    typ, daten = s.v.create(_quote(kodiert))  # type: ignore[union-attr]
    if typ != "OK" and "exist" not in _antwort_text((daten or [b""])[0]).lower():
        raise PostfachFehler(f"Label „{label}“ ließ sich nicht anlegen.")
    return True


def label_setzen(zugang: dict[str, Any], *, uid: str, gm_msgid: str, label: str, archivieren: bool,
                 anlegen: bool) -> dict[str, Any]:
    """Gmail-Label setzen (fehlendes Label nur mit „anlegen“) und auf Wunsch aus dem Posteingang nehmen."""
    with Sitzung(zugang, schreiben=True) as s:
        if not s.gmail:
            raise PostfachFehler("Labels gibt es nur bei Gmail.")
        echte_uid = s.uid_von_msgid(gm_msgid) or uid
        kodiert = ML.utf7_kodieren(label)
        neu = _label_anlegen(s, label, anlegen)
        typ, daten = s.v.uid("STORE", echte_uid, "+X-GM-LABELS", f"({_quote(kodiert)})")  # type: ignore[union-attr]
        if typ != "OK":
            raise PostfachFehler(f"Label nicht gesetzt: {_antwort_text((daten or [b''])[0])[:120]}")
        if archivieren:
            typ, daten = s.v.uid("STORE", echte_uid, "-X-GM-LABELS", "(\\Inbox)")  # type: ignore[union-attr]
            if typ != "OK":
                raise PostfachFehler("Label gesetzt, aber die Mail ließ sich nicht aus dem Posteingang nehmen.")
        return {"ok": True, "neu": neu}


def labels_setzen(zugang: dict[str, Any], *, eintraege: list[dict[str, Any]], label: str, archivieren: bool,
                  anlegen: bool) -> dict[str, Any]:
    """Ein Gmail-Label für viele Mails in einer Sitzung (für „ähnliche Mails“): fehlendes Label einmal anlegen, die
    Mails über ihre Nachrichtenkennung finden, Label je 100 auf einmal setzen (geht das nicht, einzeln) und auf Wunsch
    aus dem Posteingang nehmen. eintraege: [{id, uid, gm_msgid}]. Antwort {"neu", "mails": {kennung: {"ok"} |
    {"fehlt"} | {"fehler"}}}."""
    with Sitzung(zugang, schreiben=True) as s:
        if not s.gmail:
            raise PostfachFehler("Labels gibt es nur bei Gmail.")
        kodiert = _quote(ML.utf7_kodieren(label))
        neu = _label_anlegen(s, label, anlegen)
        uids = _echte_uids(s, eintraege)

        def setzen(menge: str) -> None:
            typ, daten = s.v.uid("STORE", menge, "+X-GM-LABELS", f"({kodiert})")  # type: ignore[union-attr]
            if typ != "OK":
                raise PostfachFehler(f"Label nicht gesetzt: {_antwort_text((daten or [b''])[0])[:120]}")
            if archivieren:
                typ, _d = s.v.uid("STORE", menge, "-X-GM-LABELS", "(\\Inbox)")  # type: ignore[union-attr]
                if typ != "OK":
                    raise PostfachFehler("Label gesetzt, aber nicht aus dem Posteingang genommen.")

        return {"ok": True, "neu": neu, "mails": _je_hundert(eintraege, uids, setzen)}


def _je_hundert(eintraege: list[dict[str, Any]], uids: dict[str, str | None], machen: Any) -> dict[str, Any]:
    """machen(uid-Menge) für die gefundenen Mails je 100 auf einmal; schlägt ein Block fehl, einzeln – so steht je Mail
    fest, ob es geklappt hat. Nicht gefundene: {"fehlt": True}."""
    aus: dict[str, dict[str, Any]] = {}
    gefunden: list[tuple[str, str]] = []
    for e in eintraege:
        kennung = str(e.get("id") or e.get("uid") or "")
        uid = uids.get(kennung)
        if uid:
            gefunden.append((kennung, uid))
        else:
            aus[kennung] = {"ok": False, "fehlt": True}
    for start in range(0, len(gefunden), 100):
        block = gefunden[start:start + 100]
        try:
            machen(",".join(u for _k, u in block))
        except (PostfachFehler, imaplib.IMAP4.error) as err:
            if len(block) == 1:
                aus[block[0][0]] = {"ok": False, "fehler": str(err)[:150] or type(err).__name__}
                continue
        else:
            aus.update({k: {"ok": True} for k, _u in block})
            continue
        for kennung, uid in block:
            try:
                machen(uid)
            except (PostfachFehler, imaplib.IMAP4.error) as err:
                aus[kennung] = {"ok": False, "fehler": str(err)[:150] or type(err).__name__}
                continue
            aus[kennung] = {"ok": True}
    return aus


def aehnliche_suchen(zugang: dict[str, Any], *, von: str, muster: str, art: str, ausser: set[str], max_n: int,
                     max_suche: int, tz: Any) -> dict[str, Any]:
    """Für „ähnliche Mails“: Mails desselben Absenders im ganzen Gmail-Konto („Alle Nachrichten“: Posteingang, Archiv,
    alle Labels – ohne Papierkorb und Spam), die nicht in der Liste stehen (ausser: deren Nachrichtenkennungen); bei
    art „betreff“ nur mit demselben Betreff-Muster (mail_logik.betreff_muster), bei „muster“ passend zum eigenen
    Betreff mit „*“ (mail_logik.betreff_passt). Nur lesend, neueste zuerst, höchstens
    max_suche Mails angesehen und max_n geliefert. Ist „Alle Nachrichten“ per IMAP ausgeblendet, wird nicht gesucht
    (sonst fände sich nur der Posteingang). Antwort {"mails": [{uid, gm_msgid, betreff, von, von_name, datum}],
    "mehr"}."""
    adr = str(von or "").strip().lower()
    if not re.fullmatch(r"[\w.+%'-]+@[\w-]+(\.[\w-]+)+", adr):
        return {"mails": [], "mehr": False}
    with Sitzung(zugang) as s:
        if not s.gmail:
            raise PostfachFehler("Ältere Mails lassen sich nur bei Gmail durchsuchen.")
        if s.sonderordner("\\All") != s.ordner:
            raise PostfachFehler("„Alle Nachrichten“ ist per IMAP ausgeblendet – in Gmail unter Einstellungen › Labels "
                                 "„In IMAP anzeigen“ einschalten, dann wird das ganze Konto durchsucht")
        abfrage = f"from:{adr}"
        woerter = [w for w in muster.split() if "#" not in w and len(w) >= 3][:12] if art == "betreff" else (
            ML.muster_woerter(muster) if art == "muster" else [])
        if woerter:  # Gmail sucht dann nur Mails mit diesen Wörtern im Betreff – genau prüft das Muster unten
            abfrage += f" subject:({' '.join(woerter)})"
        uids = sorted(s.suchen(abfrage), key=lambda u: int(u) if u.isdigit() else 0, reverse=True)
        aus: list[dict[str, Any]] = []
        mehr = len(uids) > max_suche
        for start in range(0, min(len(uids), max_suche), 100):
            for e in s.kopf_kurz(uids[start:start + 100], tz):
                if e["gm_msgid"] in ausser or e["von"] != adr:
                    continue
                if art == "betreff" and ML.betreff_muster(e["betreff"]) != muster:
                    continue
                if art == "muster" and not ML.betreff_passt(muster, e["betreff"]):
                    continue
                aus.append(e)
        aus.sort(key=lambda e: int(e["uid"]) if str(e["uid"]).isdigit() else 0, reverse=True)  # neueste zuerst
        return {"mails": aus[:max_n], "mehr": mehr or len(aus) > max_n}


def gmail_suchen(zugang: dict[str, Any], *, woerter: list[str], ausser: set[str], max_n: int, max_suche: int,
                 tz: Any) -> dict[str, Any]:
    """Für die Sammelaktionen der Suche (ab 1.75.0): Mails im ganzen Gmail-Konto („Alle Nachrichten“: Posteingang,
    Archiv, alle Labels – ohne Papierkorb und Spam) mit allen Suchwörtern, die nicht in der Liste stehen (ausser: deren
    Nachrichtenkennungen). Jedes Wort steht in Anführungszeichen – Gmail nimmt es wörtlich und sucht es in Absender,
    Betreff und Text (ganze Wörter). Nur lesend, neueste zuerst, höchstens max_suche angesehen und max_n geliefert. Ist
    „Alle Nachrichten“ per IMAP ausgeblendet, wird nicht gesucht (sonst fände sich nur der Posteingang). Antwort
    {"mails": [{uid, gm_msgid, betreff, von, von_name, datum}], "mehr"}."""
    teile = [f'"{w}"' for w in (str(x).replace('"', "").replace("\\", "").strip() for x in woerter or []) if w][:8]
    if not teile:
        return {"mails": [], "mehr": False}
    with Sitzung(zugang) as s:
        if not s.gmail:
            raise PostfachFehler("Das ganze Postfach lässt sich nur bei Gmail durchsuchen.")
        if s.sonderordner("\\All") != s.ordner:
            raise PostfachFehler("„Alle Nachrichten“ ist per IMAP ausgeblendet – in Gmail unter Einstellungen › Labels "
                                 "„In IMAP anzeigen“ einschalten, dann wird das ganze Konto durchsucht")
        uids = sorted(s.suchen(" ".join(teile)), key=lambda u: int(u) if u.isdigit() else 0, reverse=True)
        aus: list[dict[str, Any]] = []
        for start in range(0, min(len(uids), max_suche), 100):
            aus += [e for e in s.kopf_kurz(uids[start:start + 100], tz) if e["gm_msgid"] not in ausser]
            if len(aus) > max_n:
                break
        aus.sort(key=lambda e: int(e["uid"]) if str(e["uid"]).isdigit() else 0, reverse=True)  # neueste zuerst
        return {"mails": aus[:max_n], "mehr": len(uids) > max_suche or len(aus) > max_n}


def _echte_uids(s: Sitzung, eintraege: list[dict[str, Any]], uidvalidity: str = "") -> dict[str, str | None]:
    """UID je Kennung in dieser Sitzung – für viele Mails: bei Gmail erst alle gespeicherten UIDs mit einem Befehl je
    200 gegen die Nachrichtenkennung prüfen, nur die übrigen einzeln suchen (``_echte_uid``)."""
    aus: dict[str, str | None] = {}
    if s.gmail:
        bekannt: dict[str, str] = {}
        uids = [str(e.get("uid")) for e in eintraege if str(e.get("uid") or "").isdigit() and e.get("gm_msgid")]
        for start in range(0, len(uids), 200):
            typ, daten = s.v.uid("FETCH", ",".join(uids[start:start + 200]), "(UID X-GM-MSGID)")  # type: ignore
            if typ != "OK":
                continue
            for teil in daten or []:
                meta = _meta_lesen(_antwort_text(teil)) if teil else {}
                if meta.get("uid"):
                    bekannt[meta["uid"]] = meta.get("gm_msgid") or ""
        for e in eintraege:
            uid = str(e.get("uid") or "")
            if e.get("gm_msgid") and bekannt.get(uid) == str(e["gm_msgid"]):
                aus[str(e.get("id") or uid)] = uid
    for e in eintraege:
        kennung = str(e.get("id") or e.get("uid") or "")
        if kennung not in aus:
            aus[kennung] = _echte_uid(s, e, uidvalidity)
    return aus


def vorhanden_pruefen(s: Sitzung, eintraege: list[dict[str, Any]], *, max_suchen: int = 150) -> dict[str, Any]:
    """Liegt jede Mail noch in Gmail unter „Alle Nachrichten“ – lässt sie sich also in Gmail öffnen? Erst alle
    bekannten UIDs mit einem Befehl je 200 (dieselbe Nachrichtenkennung?), dann für die fehlenden mit „details“
    (höchstens max_suchen): unter neuer UID wieder da (aus dem Papierkorb zurückgeholt), im Papierkorb, im Spam –
    sonst endgültig gelöscht. Antwort je Kennung {"status": "da" | "papierkorb" | "spam" | "geloescht" | "weg"}, dazu
    "uid" bei neuer UID und "ungeprueft" bei Mails ohne genaues Nachsehen (Status bleibt der bisherige)."""
    v = s.v
    assert v is not None
    liste = s.ordner_liste()
    if not s.ordner or s.sonderordner("\\All", liste) != s.ordner:
        # Ist „Alle Nachrichten“ in Gmail für IMAP ausgeblendet, fehlten archivierte Mails nur scheinbar
        raise PostfachFehler("„Alle Nachrichten“ ist per IMAP nicht sichtbar – Nachsehen nicht möglich")
    nach_uid: dict[str, str] = {}
    uids = [str(e.get("uid")) for e in eintraege if str(e.get("uid") or "").isdigit()]
    for start in range(0, len(uids), 200):
        typ, daten = v.uid("FETCH", ",".join(uids[start:start + 200]), "(UID X-GM-MSGID)")
        if typ != "OK":
            raise PostfachFehler(f"Nachsehen fehlgeschlagen: {_antwort_text((daten or [b''])[0])[:120]}")
        for eintrag in daten or []:
            meta = _meta_lesen(_antwort_text(eintrag)) if eintrag else {}
            if meta.get("uid"):
                nach_uid[meta["uid"]] = meta.get("gm_msgid") or ""
    aus: dict[str, dict[str, Any]] = {}
    offen = []
    for e in eintraege:
        if e.get("gm_msgid") and nach_uid.get(str(e.get("uid"))) == str(e["gm_msgid"]):
            aus[str(e["id"])] = {"status": "da"}
        else:
            offen.append(e)
    suchen = [e for e in offen if e.get("details") and e.get("gm_msgid")][:max(0, max_suchen)]
    gesucht = {str(e["id"]) for e in suchen}
    for e in offen:  # ohne genaues Nachsehen: bleibt, wie es war (eine bisher vorhandene gilt weiter als da)
        if str(e["id"]) not in gesucht:
            aus[str(e["id"])] = {"status": e.get("bisher") or "da", "ungeprueft": True}
    rest = []
    for e in suchen:
        uid = s.uid_von_msgid(str(e["gm_msgid"]))
        if uid:
            aus[str(e["id"])] = {"status": "da", "uid": uid}
        else:
            rest.append(e)
    alle_ordner = True
    for merkmal, status in (("\\Trash", "papierkorb"), ("\\Junk", "spam")):
        if not rest:
            break
        ordner = s.sonderordner(merkmal, liste)
        typ = "NO"
        if ordner:
            typ, _ = v.select(_quote(ML.utf7_kodieren(ordner)), readonly=True)
        if typ != "OK":
            alle_ordner = False
            continue
        noch = []
        for e in rest:
            typ, daten = v.uid("SEARCH", "X-GM-MSGID", str(e["gm_msgid"]))
            if typ == "OK" and ((daten or [b""])[0] or b"").split():
                aus[str(e["id"])] = {"status": status}
            else:
                noch.append(e)
        rest = noch
    for e in rest:  # in keinem Ordner: endgültig gelöscht (fehlte ein Ordner, nur „nicht mehr zu finden“)
        aus[str(e["id"])] = {"status": "geloescht" if alle_ordner else "weg"}
    return aus


def _in_papierkorb_oder_spam(s: Sitzung, gm_msgid: str) -> str | None:
    """UID einer Gmail-Mail im Papierkorb oder im Spam-Ordner; wählt den Ordner, in dem sie liegt, nur lesend aus."""
    liste = s.ordner_liste()
    for merkmal in ("\\Trash", "\\Junk"):
        ordner = s.sonderordner(merkmal, liste)
        if not ordner:
            continue
        typ, _ = s.v.select(_quote(ML.utf7_kodieren(ordner)), readonly=True)  # type: ignore[union-attr]
        if typ == "OK" and (uid := s.uid_von_msgid(gm_msgid)):
            return uid
    return None


def _echte_uid(s: Sitzung, e: dict[str, Any], uidvalidity: str) -> str | None:
    """UID der Mail in dieser Sitzung: bei Gmail über die Nachrichtenkennung (sonst nicht mehr in „Alle Nachrichten“ –
    gelöscht, im Papierkorb oder im Spam), sonst die gespeicherte UID, solange der Ordner gleich nummeriert ist."""
    if s.gmail and e.get("gm_msgid"):
        return s.uid_von_msgid(str(e["gm_msgid"]))
    uid = str(e.get("uid") or "")
    if not uid.isdigit() or (uidvalidity and s.uidvalidity and uidvalidity != s.uidvalidity):
        return None
    return uid if s.vorhanden(uid) else None


def verschieben(zugang: dict[str, Any], *, eintraege: list[dict[str, Any]], ziel: str,
                uidvalidity: str = "") -> dict[str, Any]:
    """Mails in den Papierkorb (ziel „papierkorb“) oder den Spam-Ordner („spam“) – nur auf Knopfdruck in der Karte.
    eintraege: [{id, uid, gm_msgid}]. Bei Gmail wird die Mail über ihre Nachrichtenkennung gefunden und aus „Alle
    Nachrichten“ verschoben: Danach liegt sie wirklich im Papierkorb (30 Tage) bzw. im Spam, und Gmail lernt daraus.
    Antwort: ordner und je Kennung {"ok": True}, {"fehlt": True} (nicht mehr im Postfach) oder {"fehler": "…"}."""
    merkmal = ZIEL_MERKMAL.get(ziel)
    if merkmal is None:
        raise PostfachFehler(f"Unbekanntes Ziel „{ziel}“.")
    with Sitzung(zugang, schreiben=True) as s:
        ordner = s.sonderordner(merkmal)
        if not ordner:
            raise PostfachFehler("Papierkorb im Postfach nicht gefunden." if ziel == "papierkorb" else
                                 "Spam-Ordner im Postfach nicht gefunden.")
        faehig = s.faehigkeiten()
        uids = _echte_uids(s, eintraege, uidvalidity)
        aus = _je_hundert(eintraege, uids, lambda menge: s.uid_verschieben(menge, ordner, faehig))
        return {"ordner": ordner, "gmail": s.gmail, "mails": aus}


def nachlesen(zugang: dict[str, Any], *, eintraege: list[dict[str, Any]], uidvalidity: str = "",
              max_bytes: int = 2 * 1024 * 1024) -> dict[str, Any]:
    """Für Mails, die vor 1.24.0 geholt wurden: Echtheit des Absenders, Abmelde-Wege und Listenkennung nachlesen – nur
    lesend (``BODY.PEEK``). eintraege: [{id, uid, gm_msgid, groesse}]; größere Mails nur mit den Kopfzeilen. Antwort je
    Kennung die Angaben von ``mail_logik.kopf_angaben`` oder {"fehlt": True}."""
    aus: dict[str, dict[str, Any]] = {}
    with Sitzung(zugang) as s:
        for e in eintraege:
            kennung = str(e.get("id") or e.get("uid") or "")
            echte = _echte_uid(s, e, uidvalidity)
            roh = None
            if echte:
                roh = s.kopf_roh(echte) if int(e.get("groesse") or 0) > max_bytes else s.roh(echte)
            aus[kennung] = ML.kopf_angaben(email.message_from_bytes(roh)) if roh else {"fehlt": True}
    return {"mails": aus}
