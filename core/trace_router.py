# core/trace_router.py
#
# Live brein-weergave (nova_state.md, punt 79): ALLE modules zichtbaar, automatisch.
#
# WAAROM?
#   core/tracer.py ziet alleen wat de EventBus aanroept, en core/trace_punten.py alleen
#   een vaste lijst. Maar de router (intent_router) roept ongeveer 54 detect_*()-functies
#   en de semantic-module rechtstreeks aan, en veel modules praten zo met elkaar.
#   Hier wordt bij het opstarten van ELKE geladen module elke publieke functie omhuld:
#   eerst meldt de functie zich bij de tracer (naam, duur), daarna doet hij precies wat
#   hij deed. Er is geen lijst om bij te houden: een module of functie die je later
#   bijbouwt, doet na de volgende herstart vanzelf mee.
#
# EXTRA VOOR DE ROUTER:
#   - Ook de detect_*()-functies en _route_*()-stappen (privaat) worden omhuld.
#   - Bij een detect_*() onthoudt het record "treffer": True als hij het bericht afhandelde.
#     De detectoren die niets vonden zijn de "zoekende" flitsen, de treffer is de winnaar.
#   - De intent-tabellen van de router houden de originele functies vast; die worden
#     daarom na het omhullen opnieuw opgebouwd.
#
# EIGEN TIJD:
#   Een omhulde functie die andere omhulde functies of EventBus-handlers aanroept, telt hun
#   tijd mee in "duur_ms". "eigen_ms" is de tijd zonder die kinderen, zodat de pagina niet de
#   verkeerde module als traag aanwijst. De stapel daarvoor zit in core/tracer.py.
#
# OBJECTEN DIE NERGENS ALS MODULE STAAN:
#   Sommige onderdelen leven verstopt in een andere module: ToneEngine zit in response_pipeline,
#   BehaviorModifiers in personality_engine. Ze zijn geen "geladen module" en bleven dus
#   onzichtbaar. Daarom wordt ook wat in het attribuut van een module zit (een niveau diep)
#   omhuld, als de klasse uit je eigen project komt (identity., modules., core., engines.).
#   De naam is de bestandsnaam van de klasse (tone_engine, behavior_modifiers). Ze komen in
#   tracer.sub_modules zodat de pagina er een bolletje voor kan maken. Ook modules die alleen
#   bij de EventBus geregistreerd zijn (personality, emotion) doen nu mee.
#
# VEILIGHEID:
#   - Staat de tracer uit, dan roept de omhulling direct de echte functie aan.
#   - Uitkomst en fouten van de echte functie gaan ongewijzigd door.
#   - Alleen gewone functies (def) van een klasse; geen properties, staticmethod,
#     classmethod, async-functies of modules. Dunder-namen en "_"-namen worden
#     overgeslagen (behalve de router-stappen hierboven).
#   - Elke functie wordt maar 1x omhuld; al omhulde functies (trace_punten) blijven zoals ze zijn.
#   - Wat niet omhuld kan worden, wordt overgeslagen, nooit een crash.
#
# PUUR SYMBOLISCH: namen en tijd. Geen ML.

import functools
import inspect

# klassen uit deze delen van het project tellen als "eigen onderdelen" (voor verstopte objecten)
PROJECT_PREFIXEN = ("identity.", "modules.", "core.", "engines.")

# modules die we bewust NIET omhullen (bv. omdat ze zelf elke regel loggen)
UITGESLOTEN_MODULES = {"logger", "brein_stream", "module_loader"}

# privé-functies van de router die wel meedoen
ROUTER_NAAM = "intent_router"
ROUTER_PREFIXEN = ("detect_", "_route_")

# BESLISSINGEN EN GEDACHTEN: een functie waarvan de naam begint met een van deze woorden (ook een privé-functie,
# ook in elke andere module) telt als een keuze. Hij wordt omhuld en krijgt een "treffer": True als hij iets koos,
# vond of besliste (een uitkomst die niet leeg of onwaar is). De pagina tekent daar een ring. Alleen de naam van het
# onderdeel en ja/nee gaan naar de pagina, nooit de uitkomst. Een nieuwe functie die zo heet doet na een herstart vanzelf mee.
BESLIS_PREFIXEN = ("kies", "_kies", "beslis", "_beslis", "bepaal", "_bepaal", "redeneer", "_redeneer",
                   "infer", "_infer", "evalueer", "_evalueer", "selecteer", "_selecteer", "classific", "_classific",
                   "decide", "_decide", "choose", "_choose", "select", "_select", "resolve", "_resolve",
                   "score", "_score", "rank", "_rank", "weeg", "_weeg", "herken", "_herken", "match", "_match")


def _is_beslissing(naam):
    return naam.startswith(BESLIS_PREFIXEN)


def _maak_omhulling(tracer, label, origineel, met_treffer):
    @functools.wraps(origineel)
    def omhulling(*args, **kwargs):
        if not tracer.aan:
            return origineel(*args, **kwargs)
        module = label.split(".", 1)[0]
        start = tracer.begin(module)
        treffer = None
        try:
            resultaat = origineel(*args, **kwargs)
            if met_treffer:
                try:
                    treffer = bool(resultaat)
                except Exception:
                    treffer = None
            return resultaat
        finally:
            tracer.trace(label, start, treffer=treffer)   # berekent duur en eigen tijd zelf
    omhulling._getraceerd = True
    return omhulling


def _functienamen(instantie, is_router):
    """Namen van gewone functies die op de KLASSE staan (niet via een property e.d.)."""
    namen = []
    for naam in dir(type(instantie)):
        if naam.startswith("__"):
            continue
        privaat = naam.startswith("_")
        if privaat and not ((is_router and naam.startswith(ROUTER_PREFIXEN)) or _is_beslissing(naam)):
            continue
        try:
            statisch = inspect.getattr_static(type(instantie), naam)
        except AttributeError:
            continue
        if not inspect.isfunction(statisch) or inspect.iscoroutinefunction(statisch):
            continue
        namen.append(naam)
    return namen


def _eigen_klasse(obj, prefixen):
    """True als obj een instantie is van een klasse uit ons eigen project (geen module, functie, getal, ...)."""
    if obj is None or inspect.ismodule(obj) or inspect.isclass(obj) or inspect.isroutine(obj):
        return False
    pad = str(getattr(type(obj), "__module__", "") or "")
    return pad.startswith(prefixen)


def _vind_verborgen(doelen, prefixen, negeer=()):
    """
    {naam: instantie} van objecten die in een attribuut van een module zitten (een niveau diep),
    nog geen module zijn en uit ons eigen project komen. Naam = bestandsnaam van de klasse.
    """
    bekend = {id(inst) for inst in doelen.values()} | {id(x) for x in negeer if x is not None}
    gevonden = {}
    for _modulenaam, instantie in sorted(doelen.items()):
        try:
            attributen = list(vars(instantie).items())
        except TypeError:
            continue
        for _attr, waarde in attributen:
            try:
                if id(waarde) in bekend or not _eigen_klasse(waarde, prefixen):
                    continue
                naam = str(type(waarde).__module__).rsplit(".", 1)[-1]
                if naam in doelen or naam in gevonden:
                    continue
                bekend.add(id(waarde))
                gevonden[naam] = waarde
            except Exception:
                continue
    return gevonden


def installeer_auto(event_bus, modules, uitgesloten=None, prefixen=PROJECT_PREFIXEN):
    """
    Omhult de publieke functies van alle geladen modules (en de detect_*/_route_* van de
    router), de modules die alleen bij de bus geregistreerd zijn en de objecten die in een
    module verstopt zitten. Geeft {"omhuld": aantal, "per_module": {naam: aantal},
    "verborgen": [namen], "overgeslagen": [(label, reden)]}.
    """
    resultaat = {"omhuld": 0, "per_module": {}, "verborgen": [], "overgeslagen": []}
    tracer = getattr(event_bus, "tracer", None)
    if tracer is None:
        resultaat["overgeslagen"].append(("*", "bus heeft geen tracer"))
        return resultaat
    uitgesloten = UITGESLOTEN_MODULES if uitgesloten is None else uitgesloten

    doelen = dict(modules or {})
    bekend = {id(inst) for inst in doelen.values()}
    for naam, inst in dict(getattr(event_bus, "modules", None) or {}).items():   # alleen bij de bus geregistreerd
        if inst is not None and id(inst) not in bekend and naam not in doelen:
            doelen[naam] = inst
            bekend.add(id(inst))
    doelen = {n: i for n, i in doelen.items() if i is not None and n not in uitgesloten and not inspect.ismodule(i)}
    try:
        verborgen = _vind_verborgen(doelen, prefixen, negeer=(event_bus, tracer))   # de bus zelf is geen module
    except Exception as e:
        verborgen = {}
        resultaat["overgeslagen"].append(("*", f"verborgen objecten zoeken mislukt: {type(e).__name__}"))
    verborgen = {n: i for n, i in verborgen.items() if n not in uitgesloten}
    for naam, inst in verborgen.items():
        doelen[naam] = inst
    resultaat["verborgen"] = sorted(verborgen)
    try:
        tracer.sub_modules = dict(verborgen)              # de pagina maakt hier bolletjes van
    except Exception:
        pass

    for modulenaam, instantie in sorted(doelen.items()):
        if instantie is None or modulenaam in uitgesloten or inspect.ismodule(instantie):
            continue
        is_router = modulenaam == ROUTER_NAAM
        try:
            namen = _functienamen(instantie, is_router)
        except Exception as e:
            resultaat["overgeslagen"].append((modulenaam, f"kon functies niet lezen: {type(e).__name__}"))
            continue
        aantal = 0
        for naam in namen:
            label = f"{modulenaam}.{naam}"
            try:
                if naam in vars(instantie):          # al een eigen (omhulde) versie op de instantie
                    continue
                huidig = getattr(instantie, naam)
                if not callable(huidig) or getattr(huidig, "_getraceerd", False):
                    continue
                met_treffer = naam.startswith("detect_") or _is_beslissing(naam)
                setattr(instantie, naam, _maak_omhulling(tracer, label, huidig, met_treffer))
                aantal += 1
            except Exception as e:                   # bv. __slots__ of een vergrendeld object
                resultaat["overgeslagen"].append((label, f"kon niet omhullen: {type(e).__name__}"))
        if aantal:
            resultaat["per_module"][modulenaam] = aantal
            resultaat["omhuld"] += aantal
        if is_router and aantal:
            _bouw_tabellen_opnieuw(instantie, resultaat)
    return resultaat


def _bouw_tabellen_opnieuw(router, resultaat):
    """De intent-tabellen bevatten de ORIGINELE detect-functies; bouw ze opnieuw op."""
    for bouwnaam in ("_build_intent_tabel_deel1", "_build_intent_tabel_deel2"):
        doelnaam = bouwnaam.replace("_build", "", 1)         # "_intent_tabel_deel1"
        bouw = getattr(router, bouwnaam, None)
        if not callable(bouw) or not hasattr(router, doelnaam):
            continue
        try:
            setattr(router, doelnaam, bouw())
        except Exception as e:
            resultaat["overgeslagen"].append((bouwnaam, f"tabel niet opnieuw opgebouwd: {type(e).__name__}"))