# modules/diagnose/controles_fleur.py
#
# Zelftest-controle voor de Fleur-modules (6 december 2026): "klopt alles rond Fleur?"
#
# WAT WORDT GECONTROLEERD? (sleutel in het zelftest-resultaat: "fleur")
#   - zijn de modules "cyclus" en "fleur_kalender" geladen?
#   - zijn hun gegevensbestanden (data/cyclus.json, data/fleur_kalender.json) leesbaar en kloppen
#     de datums erin (iso-datums, startdata in volgorde)?
#   - PRIVACY: staan die twee bestanden, en de leerlogs die ooit privézinnen konden bevatten,
#     in .gitignore? Zo niet, dan kan er privé-informatie op GitHub terechtkomen.
#
# PUUR SYMBOLISCH: bestanden lezen, datums controleren, regels van .gitignore vergelijken. Geen
# ML. Alleen LEZEN: niets hier past iets aan. In de rapporten staan alleen aantallen en
# bestandsnamen, nooit de inhoud van de Fleur-gegevens.
#
# Dit bestand heeft bewust GEEN init_module(): het is een hulpbestand, geen module.
#
# TESTS: tests/test_zelftest_fleur.py

import fnmatch
import json
from datetime import date
from pathlib import Path

MODULES = ("cyclus", "fleur_kalender")
DATABESTANDEN = {"cyclus": ("data", "cyclus.json"), "fleur_kalender": ("data", "fleur_kalender.json")}

# Bestanden die in .gitignore moeten staan, omdat er privézinnen in kunnen belanden.
BESCHERMD = (
    "data/cyclus.json",
    "data/fleur_kalender.json",
    "identity/personality/uncertain_signals.jsonl",
    "modules/preferences/sentiment_uncertain.jsonl",
    "logs/nova.log",
    "logs/handler_fouten.log",
)


def _mv(n, enkelvoud, meervoud):
    return f"{n} {enkelvoud if n == 1 else meervoud}"


# ----------------------------------------------------------------------------
# .gitignore lezen (een eenvoudige, eerlijke benadering van git)
# ----------------------------------------------------------------------------

def _regels(root):
    try:
        tekst = (Path(root) / ".gitignore").read_text(encoding="utf-8")
    except OSError:
        return None
    regels = []
    for ruw in tekst.splitlines():
        regel = ruw.strip()
        if regel and not regel.startswith("#"):
            regels.append(regel)
    return regels


def _past(regel, pad):
    """Past dit .gitignore-patroon op dit pad (met / als scheidingsteken)?"""
    patroon = regel.lstrip("/")
    if patroon.endswith("/"):
        return pad.startswith(patroon) or ("/" + patroon) in ("/" + pad)
    if "/" not in patroon:
        return fnmatch.fnmatch(pad.rsplit("/", 1)[-1], patroon)
    return fnmatch.fnmatch(pad, patroon)


def genegeerd(regels, pad):
    """
    True als het pad door .gitignore wordt genegeerd. De LAATSTE regel die past wint, net als
    in git. Het negeren van een map (zoals 'data/*') zegt hier genoeg voor de bestanden erin.
    """
    resultaat = False
    for regel in regels:
        ontkend = regel.startswith("!")
        patroon = regel[1:] if ontkend else regel
        if _past(patroon, pad):
            resultaat = not ontkend
    return resultaat


# ----------------------------------------------------------------------------
# De controle zelf
# ----------------------------------------------------------------------------

def _lees_data(pad):
    """-> (status, inhoud): 'ontbreekt', 'stuk' of 'ok'."""
    if not pad.is_file():
        return "ontbreekt", None
    try:
        with open(pad, encoding="utf-8") as f:
            return "ok", json.load(f)
    except (OSError, ValueError):
        return "stuk", None


def _is_datum(tekst):
    try:
        date.fromisoformat(str(tekst))
        return True
    except ValueError:
        return False


def _controleer_cyclus(data):
    """-> (aantal perioden, lijst problemen)."""
    problemen = []
    perioden = data.get("perioden") if isinstance(data, dict) else None
    if not isinstance(perioden, list):
        return 0, ["cyclus.json heeft geen lijst 'perioden'"]
    starts = []
    for p in perioden:
        start = p.get("start") if isinstance(p, dict) else None
        if not _is_datum(start):
            problemen.append("een startdatum in cyclus.json is geen geldige datum")
            continue
        starts.append(start)
        einde = p.get("einde")
        if einde is not None and (not _is_datum(einde) or einde < start):
            problemen.append("een einddatum in cyclus.json is ongeldig of ligt voor de start")
    if starts != sorted(starts):
        problemen.append("de startdata in cyclus.json staan niet op volgorde")
    if len(set(starts)) != len(starts):
        problemen.append("cyclus.json bevat dubbele startdata")
    return len(perioden), problemen[:3]


def _controleer_kalender(data):
    """-> (aantal noteringen, lijst problemen)."""
    problemen = []
    items = data.get("items") if isinstance(data, dict) else None
    if not isinstance(items, list):
        return 0, ["fleur_kalender.json heeft geen lijst 'items'"]
    slecht = sum(1 for i in items if not (isinstance(i, dict) and _is_datum(i.get("datum"))))
    if slecht:
        problemen.append(f"{_mv(slecht, 'notering in fleur_kalender.json heeft', 'noteringen in fleur_kalender.json hebben')} "
                         "geen geldige datum")
    return len(items), problemen


def check_fleur(bus, root):
    """Alles wat de Fleur-modules betreft. Alleen lezen. Crasht nooit op ontbrekende bestanden."""
    root = Path(root)
    geladen = getattr(bus, "modules", None)
    # Alleen modules die echt op schijf staan en een bus met geladen modules tellen mee: zo
    # geeft een kale testomgeving (zonder Fleur-bestanden) geen vals alarm.
    verwacht = {n for n in MODULES if (root / "modules" / "time" / f"{n}.py").is_file()}
    res = {"modules": {n: bool(geladen and n in geladen) for n in verwacht} if geladen else {},
           "data": {}, "problemen": [], "gitignore": None, "niet_beschermd": []}

    for naam, delen in DATABESTANDEN.items():
        status, inhoud = _lees_data(root.joinpath(*delen))
        aantal = 0
        if status == "stuk":
            res["problemen"].append(f"{'/'.join(delen)} is niet leesbaar (kapotte JSON)")
        elif status == "ok":
            aantal, problemen = (_controleer_cyclus if naam == "cyclus" else _controleer_kalender)(inhoud)
            res["problemen"].extend(problemen)
        res["data"][naam] = {"status": status, "aantal": aantal}

    regels = _regels(root)
    heeft_data = any(d["status"] != "ontbreekt" for d in res["data"].values())
    if regels is None:
        res["gitignore"] = False if heeft_data else None
    else:
        res["gitignore"] = True
        res["niet_beschermd"] = [pad for pad in BESCHERMD if not genegeerd(regels, pad)]
    return res


# ----------------------------------------------------------------------------
# Beoordelen en rapporteren
# ----------------------------------------------------------------------------

def beoordeel_fleur(f, vorig):
    fouten, opmerkingen = [], []
    for naam, geladen in f.get("modules", {}).items():
        if not geladen:
            opmerkingen.append(f"de module '{naam}' is niet geladen")
    fouten.extend(f.get("problemen", []))
    if f.get("gitignore") is False:
        opmerkingen.append("er is geen .gitignore gevonden: ik kan niet nagaan of privébestanden beschermd zijn")
    elif f.get("niet_beschermd"):
        fouten.append("niet in .gitignore, dus mogelijk op GitHub: " + ", ".join(f["niet_beschermd"]))
    return fouten, opmerkingen, []


def rapport_fleur(f):
    modules = f.get("modules", {})
    geladen = sum(1 for g in modules.values() if g)
    delen = [f"{geladen} van {len(modules)} modules geladen"] if modules else []
    cy = f.get("data", {}).get("cyclus", {})
    ka = f.get("data", {}).get("fleur_kalender", {})
    if cy.get("status") == "ok":
        delen.append(_mv(cy["aantal"], "periode", "perioden"))
    if ka.get("status") == "ok":
        delen.append(_mv(ka["aantal"], "notering", "noteringen"))
    if f.get("gitignore"):
        delen.append("privébestanden beschermd" if not f.get("niet_beschermd")
                     else f"{_mv(len(f['niet_beschermd']), 'bestand', 'bestanden')} niet beschermd")
    if not delen:
        return ["• Fleur: nog niets om te controleren."]
    return ["• Fleur: " + ", ".join(delen) + "."]


BEOORDELAARS = {"fleur": beoordeel_fleur}
RAPPORTEERDERS = {"fleur": rapport_fleur}