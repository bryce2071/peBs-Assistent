"""Diagnosedaten (Einstellungen → Geräte & Dienste → peBs Assistent → Diagnose herunterladen).

Ohne Dokumenttexte und ohne Token: Stand je Dokument, Schritte (Drive, Paperless mit der Antwort der Verarbeitung)
und Fehler – damit sich Probleme mit Paperless oder WebDAV nachvollziehen lassen.
"""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant

from .const import VERSION


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry: Any) -> dict[str, Any]:
    kern = entry.runtime_data
    dokumente = []
    for d in kern.daten["dokumente"].values():
        a = d.get("auswertung") or {}
        dokumente.append({
            "id": d.get("id"), "datei": d.get("name"), "mime": d.get("mime"), "groesse": d.get("groesse"),
            "hochgeladen": d.get("hochgeladen"), "status": d.get("status"), "fehler": d.get("fehler"),
            "warnung": d.get("warnung"), "paperless_id": d.get("paperless_id"), "duplikat": d.get("duplikat"),
            "drive_pfad": d.get("drive_pfad"), "schritte": d.get("schritte"), "ablage": d.get("ablage"),
            "ausgewertet": a.get("stand"), "aufgaben": len(d.get("aufgaben") or []),
            "lokal_vorhanden": bool(d.get("lokal")), "quelle": d.get("quelle"), "art_fest": d.get("art_fest"),
            "weitergaben": [{"ziel": w.get("ziel"), "status": w.get("status"), "zeit": w.get("zeit")}
                            for w in d.get("weitergaben") or []],
            # Zahlungsabgleich ohne Beträge und Namen
            "zahlung": {k: (d.get("zahlung") or {}).get(k) for k in ("automatisch", "manuell", "vollstaendig", "beleg",
                                                                     "im_kontoauszug", "grund")}
            if d.get("zahlung") else None,
            "pdf_schutz": kern.schutz.diagnose(d),  # ab 1.57.0 – ohne Passwörter
            "zahlung_vorschlaege": len(d.get("zahlung_vorschlaege") or []),
            "zahlung_abgelehnt": len(d.get("zahlung_abgelehnt") or []),
        })
    st = kern.daten.get("beobachten") or {}
    return {
        "version": VERSION,
        "optionen": dict(entry.options),
        "pdf_passwoerter": kern.schutz.anzahl,  # nur wie viele – die Passwörter stehen nirgends sonst
        "geburtsdaten": len(kern._geburtsdaten()),  # noqa: SLF001 – ab 1.70.0, nur wie viele, ohne Namen und Daten
        "sofort": kern.sofort_status(),
        "lauf": kern.daten.get("lauf"),
        "abgleich": {k: (kern.daten.get("abgleich") or {}).get(k)
                     for k in ("zeit", "bis", "ab", "rechnungen", "vorschlaege", "vermutlich")},
        "stapel": {k: {"anzahl": v.get("anzahl"), "teile": len(v.get("teile") or {})}
                   for k, v in (kern.daten.get("stapel") or {}).items()},
        "dokumente": dokumente,
        "beobachten": {
            **{k: st.get(k) for k in ("pfad", "grundstand", "geprueft", "aenderung", "fehler")},
            "bekannt": len(st.get("bekannt") or {}), "wartend": len(st.get("kandidaten") or {}),
            "uebersprungen": [u.get("grund") for u in st.get("uebersprungen") or []],
            "dubletten": len((kern.daten.get("dubletten") or {}).get("liste") or []),
            "duplikate": {**{k: (st.get("duplikate") or {}).get(k) for k in ("stand", "zeit", "verschoben", "rest_anzahl")},
                          "gruende": [r.get("grund") for r in (st.get("duplikate") or {}).get("rest") or []]},
        },
        "umzug": {k: ((kern.daten.get("import") or {}).get("umzug") or {}).get(k)  # ohne Datei- und Ordnernamen
                  for k in ("status", "zeit", "versuche", "verschoben", "dokumente", "geloescht", "fehler")},
        "ziele": [{"ziel": z["ziel"], "da": z["da"], "ort": bool(z.get("ort"))} for z in kern.post.ziele_status()],
        # Rezeptliste ohne Medikamente und Namen: nur Zahlen je Quelle und Stand
        "rezepte": {
            "anzahl": len(kern.daten.get("rezepte") or {}),
            "je_quelle": {q: sum(1 for r in (kern.daten.get("rezepte") or {}).values() if r.get("quelle") == q)
                          for q in ("auswertung", "geteilt", "hand")},
            "eingeloest": sum(1 for r in (kern.daten.get("rezepte") or {}).values() if r.get("status") == "eingeloest"),
            "geteilt": [{"zeit": g.get("zeit"), "app": g.get("app"), "neu": g.get("neu"), "ergaenzt": g.get("ergaenzt")}
                        for g in (kern.daten.get("rezepte_stand") or {}).get("geteilt") or []],
        },
    }
