"""Ab 1.46.0: Dokument aus Paperless über seine Kennung für „Zu entscheiden“ (z. B. Gehaltsabrechnungen) – nur
Administratoren, nur Ziffern als Kennung."""

from __future__ import annotations

from types import SimpleNamespace

from conftest import einrichten

from custom_components.pebs_assistent import PaperlessAnsicht


async def test_paperless_dokument_nur_fuer_administratoren(hass, paperless, webdav):
    await einrichten(hass, paperless, webdav)
    paperless.direkt(4711, "Entgeltabrechnung Muster", datei=b"%PDF-1.7 muster")
    ansicht = PaperlessAnsicht(hass)
    admin = {"hass_user": SimpleNamespace(is_admin=True)}
    gast = {"hass_user": SimpleNamespace(is_admin=False)}

    r = await ansicht.get(admin, "4711")
    assert r.kwargs["body"] == b"%PDF-1.7 muster" and r.kwargs["content_type"] == "application/pdf"
    assert r.kwargs["headers"]["Cache-Control"] == "private, no-store"
    assert r.kwargs["headers"]["Content-Disposition"].startswith("inline;")
    assert (await ansicht.get(gast, "4711")).kwargs["status"] == 403
    assert (await ansicht.get({}, "4711")).kwargs["status"] == 403
    assert (await ansicht.get(admin, "47a1")).kwargs["status"] == 404
    assert (await ansicht.get(admin, "1" * 13)).kwargs["status"] == 404
    paperless.laden_fehler.add(4711)
    assert (await ansicht.get(admin, "4711")).kwargs["status"] == 502


async def test_dokument_aus_der_liste_fuer_alle_die_sie_sehen_duerfen(hass, paperless, webdav):
    """Ab 1.122.0 (gemeinsame Ansicht): was in der Liste steht, gibt es auch ohne Administrator – sonst nichts."""
    kern = await einrichten(hass, paperless, webdav, {"nur_admins": False})
    paperless.direkt(4711, "Rechnung Muster", datei=b"%PDF-1.7 muster")
    paperless.direkt(4712, "Anderes Muster", datei=b"%PDF-1.7 anderes")
    kern.daten["dokumente"]["dmuster"] = {"id": "dmuster", "paperless_id": 4711}
    ansicht = PaperlessAnsicht(hass)
    gast = {"hass_user": SimpleNamespace(is_admin=False)}
    assert (await ansicht.get(gast, "4711")).kwargs["body"] == b"%PDF-1.7 muster"
    assert (await ansicht.get(gast, "4712")).kwargs["status"] == 403
    assert (await ansicht.get({}, "4711")).kwargs["status"] == 403
    kern.opt["nur_admins"] = True
    assert (await ansicht.get(gast, "4711")).kwargs["status"] == 403
