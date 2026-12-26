# core/definitie_is_a.py
#
# Punt 91, vervolg (26 december 2026): is_a-voorstellen uit definities die NIET
# beginnen met "een X met/die/dat ...".
#
# Het probleem: TeachEngine._auto_extract_is_a() leidt alleen een is_a af als het
# eerste woord na "een" meteen het doelwoord is. Definities zoals
#     "Een rivier is een grote stroom water ..."      (bijvoeglijk naamwoord eerst)
#     "Een muur is een rechtopstaande wand van steen"  (idem)
#     "Een brug is een bouwwerk waarmee je ..."        (doelwoord is nieuw voor Nova)
# worden daardoor niet of verkeerd gelezen ("grote" is geen doelwoord).
#
# Wat deze module doet (puur symbolisch, geen ML, geen woordsoort-tagger):
#   1. Het onderwerp en het lidwoord worden weggehaald ("Een brug is een ...").
#   2. Bijvoeglijk ogende woorden worden overgeslagen (hoogstens 3). "Bijvoeglijk
#      ogend" is een vermoeden: een woord uit Nova's eigen lijst met bijvoeglijke
#      naamwoorden, een gewoon onverbogen bijvoeglijk woord ("zacht", "hard"), een
#      verbogen vorm op -e ("kleine", "plotselinge") of een typische uitgang
#      (-ig, -isch, -lijk, -baar, -zaam, -loos, -achtig).
#   3. Het eerste woord dat overblijft is het doelwoord, maar ALLEEN als daarna een
#      woord volgt dat een nieuwe zinsdeel inleidt (met, die, dat, van, voor, ...,
#      een voorzetsel) of de zin eindigt. "een stroom water" levert dus niets op:
#      daar volgt een zelfstandig naamwoord, en we weten niet wat het hoofdwoord is.
#   4. Het doelwoord mag niet vaag zijn ("deel", "onderdeel", "groep", "begin", ...),
#      geen werkwoord lijken (-en, -end), geen bijwoord zijn en niet het woord zelf.
#
# Twee soorten voorstellen:
#   bekend = True   het doelwoord is al een zelfstandig naamwoord in Nova's graaf.
#   bekend = False  het doelwoord is nieuw. Dit is een gok op de vorm van de zin;
#                   Nova weet het woord niet. Daarom lagere zekerheid (0.7 i.p.v. 0.8).
#
# Niets wordt hier opgeslagen. De module modules/knowledge/definitie_voorstellen.py
# zet de voorstellen als ONBEVESTIGDE relaties klaar; Kevin bevestigt of wijst af
# via "wat weet je niet zeker". Een afwijzing blijft staan (tombstone), dus een
# voorstel komt niet terug.
#
# Eerlijke beperkingen:
#   - Zonder woordsoort-tagger blijft het een heuristiek. Een voorstel is geen
#     besluit. Mijn indruk bij het doorlezen van 50 voorstellen op Kevin's graaf
#     (geen meting): ongeveer twee derde was bruikbaar.
#   - Soms is het doelwoord eigenlijk een synoniem ("een test is een proef",
#     "een bericht is een boodschap"). Kevin kan dat afwijzen en met "koppel ...
#     als synoniem" of een eigen zin vastleggen.
#   - Alleen definities in de vorm "X is/zijn een/de/het ..." of zonder onderwerp
#     ("de ruimte bij een huis ...") worden gelezen. "X bestaat uit ...",
#     "X betekent ..." en "X is wat je ..." niet.

import re

from core.vage_doelwoorden import is_vaag_doelwoord

# Woorden die als is_a-doelwoord weinig zeggen. Aanvulling op
# core/vage_doelwoorden.py; hier apart gehouden omdat deze lijst alleen voor de
# bijvoeglijk-eerst-extractie geldt en de gedeelde lijst (ook gebruikt door de
# bestaande extractie) niet verandert.
EXTRA_VAGE_DOELWOORDEN = frozenset({
    "geheel", "moment", "periode", "hoeveelheid", "soort", "type", "vorm",
    "kant", "iets", "wat", "reeks", "tijd", "toestand", "handeling", "gebied",
    "eigenschap", "begrip", "woord", "onderdeel", "binnenkant", "voorkant",
    "achterkant", "bovenkant", "onderkant", "naam", "midden", "punt", "eerste",
    "laatste", "andere", "gedeelte", "stel", "bundel", "begin", "einde", "stand",
    "recht", "kader", "stap", "wijze", "verzameling", "stroom", "verband",
    "overgang", "opeenvolging", "gebeurtenis", "iemand", "persoon",
})

# Woorden die voor een zelfstandig naamwoord kunnen staan zonder bijvoeglijk
# naamwoord te zijn ("zeer hoge warmte", "heel kleine korrels").
BIJWOORDEN = frozenset({
    "zeer", "heel", "erg", "vrij", "bijna", "meestal", "vaak", "ook", "niet",
    "geen", "alleen", "vooral", "langzaam", "snel", "steeds", "plots", "soms",
    "altijd", "nooit", "meer", "minder", "best", "nogal", "nog", "al", "pas",
    "ver", "onbedoeld", "meestal", "vrijwel", "tamelijk", "ongeveer",
})

# Onverbogen bijvoeglijke naamwoorden die vaak voor een "het"-woord staan
# ("een zacht voorwerp") en daarom niet aan de -e herkend worden.
ONVERBOGEN_BIJVOEGLIJK = frozenset({
    "zacht", "hard", "vast", "stevig", "sterk", "zwak", "traag", "warm", "koud",
    "heet", "zwart", "wit", "rood", "blauw", "groen", "geel", "grijs", "bruin",
    "dun", "dik", "kort", "lang", "breed", "smal", "diep", "hoog", "laag", "nat",
    "droog", "vol", "leeg", "licht", "zwaar", "zoet", "zuur", "bitter", "scherp",
    "stomp", "glad", "ruw", "rond", "plat", "recht", "krom", "oud", "jong",
    "nieuw", "mooi", "lelijk", "schoon", "vies", "goedkoop", "duur", "klein",
    "groot", "gewoon", "speciaal", "bijzonder", "belangrijk", "bekend",
    "eenvoudig", "moeilijk", "makkelijk", "gevaarlijk", "veilig", "gezond",
    "ziek", "dicht", "open", "los", "vrij", "gemeenschappelijk", "klein",
    "kunstmatig", "natuurlijk", "elektrisch", "rechtopstaand", "beweeglijk",
    "opvouwbaar", "zichtbaar", "doorzichtig", "plotseling", "tijdelijk",
})

# Uitgangen die vrijwel altijd een bijvoeglijk naamwoord aanduiden.
BIJVOEGLIJKE_UITGANGEN = ("ig", "isch", "lijk", "baar", "zaam", "loos", "achtig", "ief")

# Woorden die een nieuw zinsdeel inleiden (het doelwoord is dan "af").
VOLGWOORDEN = frozenset({
    "met", "die", "dat", "van", "voor", "uit", "waar", "om", "waarmee", "waarin",
    "waaruit", "waardoor", "waarop", "waarvoor", "waaraan", "en", "of", "zoals",
    "te", "wat",
})

VOORZETSELS = frozenset({
    "in", "op", "aan", "bij", "tussen", "binnen", "boven", "onder", "achter",
    "naast", "tegen", "rond", "zonder", "na", "door", "tot", "over",
})

LEESTEKENS = frozenset(",.;:()")

MAX_OVERGESLAGEN = 3

_LIDWOORD_BEGIN = re.compile(r"^(?:een|de|het|je)\s+")
_LIDWOORD_NA_IS = re.compile(r"^(?:een|de|het)\s+")
_TOKENS = re.compile(r"[a-zà-ÿ'-]+|[,.;:()]")


def _lijkt_bijvoeglijk(token, kent_zelfstandig, kent_bijvoeglijk):
    """Waarschijnlijk een bijvoeglijk naamwoord of bijwoord vóór het doelwoord."""
    if token in BIJWOORDEN:
        return True
    if token in kent_bijvoeglijk or token in ONVERBOGEN_BIJVOEGLIJK:
        return True
    if token in kent_zelfstandig:
        return False
    if len(token) > 4 and token.endswith("e"):
        return True
    return token.endswith(BIJVOEGLIJKE_UITGANGEN)


def _na_het_onderwerp(woord, definitie):
    """Geeft het stuk van de definitie waarin het doelwoord staat, zonder lidwoord.

    Twee vormen worden gelezen:
      "Een brug is een bouwwerk waarmee ..."  -> "bouwwerk waarmee ..."
      "de ruimte bij een huis waar ..."       -> "ruimte bij een huis waar ..."
    Alles anders geeft None: begint de definitie met het woord zelf maar niet als
    "X is een ..." ("Zand bestaat uit ...", "De lens in het oog is ..."), of staat
    er na "is" geen lidwoord ("Hitte is zeer hoge warmte").
    """
    tekst = (definitie or "").lower().strip()
    zonder = _LIDWOORD_BEGIN.sub("", tekst)
    onderwerp = re.escape(woord.lower().strip())
    m = re.match(rf"{onderwerp}\w*\s+(?:is|zijn)\s+(.*)", zonder)
    if m:
        rest = m.group(1)
        if not _LIDWOORD_NA_IS.match(rest):
            return None
        return _LIDWOORD_NA_IS.sub("", rest)
    if re.match(rf"{onderwerp}\w*(?:\s|$)", zonder):
        return None
    if not _LIDWOORD_NA_IS.match(tekst):
        return None
    return _LIDWOORD_NA_IS.sub("", tekst)


def vind_doelwoord(woord, definitie, kent_zelfstandig, kent_bijvoeglijk=frozenset()):
    """Zoekt het doelwoord voor een is_a-voorstel in een definitie.

    Geeft {"doel": str, "bekend": bool, "overgeslagen": [woorden]} of None.
    """
    rest = _na_het_onderwerp(woord, definitie)
    if not rest:
        return None

    tokens = _TOKENS.findall(rest)
    overgeslagen = []
    i = 0
    while (i < len(tokens) and tokens[i] not in LEESTEKENS
           and len(overgeslagen) < MAX_OVERGESLAGEN
           and _lijkt_bijvoeglijk(tokens[i], kent_zelfstandig, kent_bijvoeglijk)):
        overgeslagen.append(tokens[i])
        i += 1
    if i >= len(tokens):
        return None

    doel = tokens[i]
    if doel in LEESTEKENS or doel.endswith("-") or len(doel) < 4:
        return None
    if doel in VOLGWOORDEN or doel in VOORZETSELS or doel in BIJWOORDEN:
        return None
    if is_vaag_doelwoord(doel) or doel in EXTRA_VAGE_DOELWOORDEN:
        return None
    if doel == woord.lower().strip():
        return None

    bekend = doel in kent_zelfstandig
    if not bekend:
        # Een onbekend woord moet er als een zelfstandig naamwoord uitzien.
        if doel.endswith(("en", "end", "de", "te", "aan")) or doel.startswith("ge"):
            return None

    volgende = tokens[i + 1] if i + 1 < len(tokens) else None
    if volgende is not None and not (
        volgende in VOLGWOORDEN or volgende in VOORZETSELS or volgende in LEESTEKENS
    ):
        return None

    return {"doel": doel, "bekend": bekend, "overgeslagen": overgeslagen}


def _echte_definitie(sense):
    d = (sense.get("definition") or "").strip().lower()
    return d not in ("", "unknown")


def verzamel_voorstellen(concepten):
    """Loopt door alle concepten en geeft de is_a-voorstellen uit definities.

    Overgeslagen: afgewezen senses, senses zonder echte definitie, senses die geen
    zelfstandig naamwoord zijn, senses die al een (niet afgewezen) is_a hebben, en
    voorstellen waarvan het doelwoord al in de relaties staat (ook afgewezen).

    Geeft een lijst dicts: woord, sense_id, doel, bekend, dubbelzinnig, definitie,
    overgeslagen. Volgorde: eerst de voorstellen met een eenduidig doelwoord, dan die
    met een dubbelzinnig doelwoord (een doelwoord dat zelf meerdere betekenissen
    heeft, zoals "ruimte", "kern", "band" of "scherm": daar gaat het vaak mis, want
    de relatie bewaart alleen het woord, niet welke betekenis). Binnen elke groep
    eerst het bekende doelwoord (zekerder), dan op alfabet.
    """
    kent_zelfstandig = set()
    kent_bijvoeglijk = set()
    aantal_betekenissen = {}
    enige_sense = {}  # woord -> sense_id, alleen voor woorden met precies 1 echte betekenis
    for woord, record in concepten.items():
        echte = [s for s in record.get("senses", [])
                 if s.get("status") != "rejected" and _echte_definitie(s)]
        aantal_betekenissen[woord.lower()] = len(echte)
        if len(echte) == 1 and echte[0].get("sense_id"):
            enige_sense[woord.lower()] = echte[0]["sense_id"]
        for sense in record.get("senses", []):
            if sense.get("status") == "rejected" or not _echte_definitie(sense):
                continue
            if sense.get("pos") == "noun":
                kent_zelfstandig.add(woord.lower())
            elif sense.get("pos") == "adj":
                kent_bijvoeglijk.add(woord.lower())

    resultaat = []
    for woord, record in sorted(concepten.items()):
        for sense in record.get("senses", []):
            if sense.get("status") == "rejected" or not _echte_definitie(sense):
                continue
            if sense.get("pos") != "noun":
                continue
            relaties = sense.get("relations", [])
            if any(r.get("type") == "is_a" and r.get("status") != "rejected"
                   for r in relaties):
                continue
            gevonden = vind_doelwoord(
                woord, sense.get("definition"), kent_zelfstandig, kent_bijvoeglijk)
            if not gevonden:
                continue
            if any(r.get("target") == gevonden["doel"] for r in relaties):
                continue
            resultaat.append({
                "woord": woord,
                "sense_id": sense.get("sense_id", woord),
                "doel": gevonden["doel"],
                "bekend": gevonden["bekend"],
                "dubbelzinnig": aantal_betekenissen.get(gevonden["doel"], 0) > 1,
                "doel_sense_id": enige_sense.get(gevonden["doel"]),
                "overgeslagen": gevonden["overgeslagen"],
                "definitie": sense.get("definition") or "",
            })
    resultaat.sort(key=lambda v: (v["dubbelzinnig"], not v["bekend"], v["woord"], v["sense_id"]))
    return resultaat