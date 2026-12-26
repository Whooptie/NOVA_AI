# core/doelbetekenis.py
#
# Punt 65 -- eenmalig vullen van "target_sense_id" bij bestaande relaties.
#
# Een relatie kan een optioneel veld "target_sense_id" hebben ("ruimte#1"): welke
# betekenis van het doelwoord bedoeld is. Nieuwe relaties krijgen het vanzelf (Nova
# vult het in als het doelwoord precies 1 betekenis heeft, of Kevin kiest het).
# Dit bestand doet hetzelfde voor relaties die al vóór punt 65 bestonden.
#
# De regel is bewust voorzichtig, dezelfde als bij nieuwe relaties:
#   - heeft het doelwoord precies 1 echte betekenis (niet afgewezen, niet "unknown"),
#     dan wordt die ingevuld;
#   - heeft het er meerdere, dan blijft het veld leeg (Nova kan niet raden welke
#     bedoeld is) en komt de relatie in de lijst "dubbelzinnig";
#   - een relatie die het veld al heeft, een afgewezen relatie en een relatie op een
#     afgewezen betekenis blijven ongemoeid.
#
# Pure functies zonder bestand of Nova: ze werken op het dict uit concepts.json.
# 100% symbolisch (tellen en opzoeken).


def _echte_betekenissen(record):
    """Betekenissen van een concept die echt zijn: niet afgewezen, geen "unknown"."""
    return [
        s for s in (record or {}).get("senses", [])
        if s.get("status") != "rejected"
        and (s.get("definition") or "").strip().lower() not in ("", "unknown")
        and s.get("sense_id")
    ]


def vul_doelbetekenissen(concepten, toepassen=True):
    """Loopt langs alle relaties en vult target_sense_id waar het zeker is.

    toepassen=False: alleen tellen, niets veranderen (proefrun).

    Geeft een dict:
      "totaal"            aantal relaties (niet afgewezen, op niet-afgewezen betekenissen)
      "al_gevuld"         hadden het veld al
      "gevuld"            kregen (of krijgen, bij een proefrun) het veld nu
      "dubbelzinnig"      lijst van dicts {woord, sense_id, type, doel, status, opties}
                          met een doelwoord dat meerdere betekenissen heeft
      "doel_onbekend"     doelwoord bestaat niet als concept
      "doel_zonder_betekenis"  doelwoord bestaat, maar heeft nog geen echte betekenis
    """
    uitkomst = {
        "totaal": 0, "al_gevuld": 0, "gevuld": 0, "dubbelzinnig": [],
        "doel_onbekend": 0, "doel_zonder_betekenis": 0,
    }
    for woord, record in concepten.items():
        if not isinstance(record, dict):
            continue
        for sense in record.get("senses", []):
            if sense.get("status") == "rejected":
                continue
            for rel in sense.get("relations", []):
                if rel.get("status") == "rejected" or not rel.get("target"):
                    continue
                uitkomst["totaal"] += 1
                if rel.get("target_sense_id"):
                    uitkomst["al_gevuld"] += 1
                    continue
                doel = (rel.get("target") or "").lower().strip()
                doel_record = concepten.get(doel)
                if doel_record is None:
                    uitkomst["doel_onbekend"] += 1
                    continue
                echte = _echte_betekenissen(doel_record)
                if not echte:
                    uitkomst["doel_zonder_betekenis"] += 1
                elif len(echte) == 1:
                    uitkomst["gevuld"] += 1
                    if toepassen:
                        rel["target_sense_id"] = echte[0]["sense_id"]
                else:
                    uitkomst["dubbelzinnig"].append({
                        "woord": woord,
                        "sense_id": sense.get("sense_id", woord),
                        "type": rel.get("type"),
                        "doel": doel,
                        "status": rel.get("status", "confirmed"),
                        "opties": [s["sense_id"] for s in echte],
                    })
    return uitkomst