# core/trace_hulpen.py
#
# Live brein-weergave (nova_state.md, punt 79): ook de HULPBESTANDEN doen mee.
#
# WAAROM?
#   trace_router omhult alleen objecten: de geladen modules en wat daarin verstopt zit.
#   Bestanden met alleen losse functies (self_query, forecast, controles, graph_data, ...) of een
#   klasse die nergens als module bij de bus hangt, bleven daardoor onzichtbaar, terwijl ze
#   wel iets doen. Dit bestand zoekt ze zelf op: elk project-bestand dat is geladen en nog geen
#   bolletje heeft, krijgt er een (naam = bestandsnaam), met zijn publieke functies.
#
# HOE?
#   - Losse functies (def op bestandsniveau): omhuld op het bestand zelf. Ook bestanden die de
#     functie al met "from x import f" hadden binnengehaald krijgen de omhulde versie.
#   - Klassen worden NIET omhuld (dat zou voor elk object in het hele programma gelden en kan andere
#     onderdelen verstoren); een klasse zie je wel via de module die haar gebruikt.
#   - Namen die met een keuzewoord beginnen (BESLIS_PREFIXEN in trace_router) doen ook mee als ze
#     met een underscore beginnen en krijgen een "treffer".
#   - De bolletjes komen in tracer.sub_modules; de pagina maakt er vanzelf bolletjes van.
#   Een nieuw bestand doet na een herstart vanzelf mee. Je hoeft nergens een lijst bij te houden.
#
# VEILIGHEID:
#   - Staat de tracer uit, dan roept de omhulling direct de echte functie aan.
#   - Uitkomst en fouten van de echte functie gaan ongewijzigd door.
#   - Generator- en async-functies, properties, staticmethod en classmethod blijven ongemoeid.
#   - Elke functie wordt maar 1x omhuld. Niet omhulbaar: overgeslagen, nooit een crash.
#   - De bestanden van de tracer zelf (trace_*, tracer, event_bus, module_loader, brein_stream) blijven buiten beeld.
#
# PUUR SYMBOLISCH: namen en tijd. Geen ML.

import inspect
import os
import sys

from core.trace_router import (
    PROJECT_PREFIXEN, UITGESLOTEN_MODULES, _is_beslissing, _maak_omhulling,
)

# bestanden die nooit een bolletje krijgen: het meetsysteem zelf en de bus
UITGESLOTEN_HULPEN = {"tracer", "event_bus", "module_loader", "brein_stream", "logger", "trace_hulpen"} | set(UITGESLOTEN_MODULES)


def _is_uitgesloten(stam):
    return stam in UITGESLOTEN_HULPEN or stam.startswith("trace_")


def _korte(pad):
    return str(pad or "?").rsplit(".", 1)[-1]


def _bedekte_namen(event_bus):
    """Alle namen die al een bolletje hebben: modules, verstopte objecten en de bestanden van hun klassen."""
    namen = set()
    instanties = dict(getattr(event_bus, "modules", None) or {})
    instanties.update(dict(getattr(getattr(event_bus, "tracer", None), "sub_modules", None) or {}))
    for naam, inst in instanties.items():
        namen.add(naam)
        namen.add(_korte(getattr(type(inst), "__module__", naam)))
    return namen


def _eigen_modules(project_root):
    """{modulenaam: module} van geladen bestanden uit het project (geen __init__, geen tests)."""
    wortel = os.path.abspath(project_root) if project_root else None
    gevonden = {}
    for naam, module in list(sys.modules.items()):
        if not naam.startswith(PROJECT_PREFIXEN) or module is None:
            continue
        pad = getattr(module, "__file__", None)
        if not pad or os.path.basename(pad) == "__init__.py" or not pad.endswith(".py"):
            continue
        if wortel and not os.path.abspath(pad).startswith(wortel + os.sep):
            continue
        gevonden[naam] = module
    return gevonden


def _functie_ok(naam, f):
    if not inspect.isfunction(f) or inspect.iscoroutinefunction(f) or inspect.isgeneratorfunction(f):
        return False
    if getattr(f, "_getraceerd", False):
        return False
    if naam.startswith("__"):
        return False
    return not naam.startswith("_") or _is_beslissing(naam)


def installeer(event_bus, project_root=None):
    """
    Geeft {"omhuld": aantal, "bestanden": [namen], "overgeslagen": [(label, reden)]}.
    Draai dit NA trace_punten en trace_router (dan weten we welke bestanden al een bolletje hebben).
    """
    resultaat = {"omhuld": 0, "bestanden": [], "overgeslagen": []}
    tracer = getattr(event_bus, "tracer", None)
    if tracer is None:
        resultaat["overgeslagen"].append(("*", "bus heeft geen tracer"))
        return resultaat
    bedekt = _bedekte_namen(event_bus)
    modules = _eigen_modules(project_root)
    gebruikt = set()

    for modulepad, module in sorted(modules.items()):
        stam = _korte(modulepad)
        if _is_uitgesloten(stam) or stam in bedekt or stam in gebruikt:
            continue
        proxy = type(stam, (), {"__module__": modulepad})()          # een leeg object per bestand met de juiste herkomst
        aantal = 0

        for fnaam, f in list(vars(module).items()):                    # losse functies op bestandsniveau
            try:
                if not _functie_ok(fnaam, f) or getattr(f, "__module__", None) != modulepad:
                    continue
                omhuld = _maak_omhulling(tracer, f"{stam}.{fnaam}", f, _is_beslissing(fnaam) or fnaam.startswith("detect_"))
                setattr(module, fnaam, omhuld)
                for ander in modules.values():                         # "from x import f" in andere bestanden
                    if vars(ander).get(fnaam) is f:
                        setattr(ander, fnaam, omhuld)
                setattr(proxy, fnaam, omhuld)
                aantal += 1
            except Exception as e:
                resultaat["overgeslagen"].append((f"{stam}.{fnaam}", f"kon niet omhullen: {type(e).__name__}"))

        if aantal:
            gebruikt.add(stam)
            try:
                tracer.sub_modules[stam] = proxy
            except Exception:
                pass
            resultaat["bestanden"].append(stam)
            resultaat["omhuld"] += aantal
    resultaat["bestanden"].sort()
    return resultaat