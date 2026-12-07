"""Teksten voor de lichaamshuishouding.

Puur data en keuze, geen state en geen klok. body_state bepaalt de klasse,
de zone en of het verhuld moet; hier wordt er een zin van gemaakt.

Zelfde afspraken als in kleding_tekst.py: geen directe herhaling, en elke
lijst heeft een algemene fallback zodat een onbekende zone nooit stilvalt.
"""

import random

# Korte fragmenten bij extreme verlegenheid of hoge opwinding, per zone.
ZONE_FRAGMENT = {
    "vagina": [
        "Traag.", "Nog even.", "Niet zo diep.", "Au, wacht.", "…doe maar.",
        "…traag, ja.", "Blijf even.", "…niet meteen.", "Zo.", "…oké.",
    ],
    "rectum": [
        "Traag.", "Nee, wacht.", "Au.", "…even.", "Niet duwen.",
        "…laat me.", "Even niets.", "…ja, zo.", "Traag dan.", "Adem.",
    ],
    "anus_rand": [
        "Niet meteen.", "Wacht.", "Voorzichtig.", "Au.", "…rondje.",
        "Zacht daar.", "…ja.", "Niet verder.", "Even wennen.", "…hm.",
    ],
    "clitoris": [
        "Niet wrijven.", "Wacht.", "Zacht.", "…te veel.", "Nee, zo.",
        "…daar ja.", "Kort.", "Niet likken.", "…even weg.", "Oh.",
        "…niet blijven.", "Zo, ja.",
    ],
    "vulva": [
        "Zacht.", "…daar.", "Wacht.", "Niet duwen.", "…lager.",
        "…ja, daar.", "Voorzichtig.", "…hm.", "Zo.", "Niet zo snel.",
    ],
    "tepel_links": [
        "Niet knijpen.", "…zacht.", "Wacht.", "Nee.", "…met je tong.",
        "Au, zacht.", "…ja.", "Kort even.", "…hm.", "Niet bijten.",
    ],
    "tepel_rechts": [
        "Niet knijpen.", "…zacht.", "Wacht.", "Nee.", "…anders.",
        "Au.", "…daar ja.", "Even.", "Niet bijten.", "…hm.",
    ],
    "benen": [
        "Wacht.", "…hoger.", "Niet zo hard.", "…daar.", "…ja.",
        "Traag.", "…verder.", "Even.", "Zo, goed.", "…hm.",
    ],
    "schaambeen": [
        "…daar.", "Zacht.", "Wacht.", "…ja.", "Niet duwen.", "…hm.",
    ],
    "venusheuvel": [
        "…daar.", "Niet meteen.", "…zacht.", "Wacht.", "…ja.", "Zo.",
    ],
    "torso": [
        "…hm.", "Niet kietelen.", "…hoger.", "Wacht.", "…ja.", "Zo.",
    ],
    "billen": [
        "…hm.", "Niet knijpen.", "…daar.", "Wacht.", "…ja.", "Zo.",
    ],
    "billen_onder": [
        "…oh.", "Niet meteen.", "…daar.", "Wacht.", "…zacht.", "…ja.",
    ],
}
GENERIEK_FRAGMENT = [
    "…", "Hm.", "Kijk niet zo.", "…zeg jij het maar.", "Wacht even.", "Even.",
    "Awel…", "…ja.", "Zo.", "…hm.", "Niet zo.", "…toe maar.", "Even zo.", "…oké.",
]

# Als de bravoure instort: kort, droog, en vooral geen verdere uitleg.
INSTORTING = ["…ja bon.", "Zie je wel. Of niet.", "Awel. Goed dan.", "Ja ja.", "…toch nie zo stoer, zeker."]

# (verhuld, klinisch) -- verhuld bij bloos of opwinding boven de woorddrempel
EUFEEM = {
    "vagina": ("daar beneden", "mijn vagina"),
    "rectum": ("achteraan", "mijn anus"),
    "anus_rand": ("achteraan", "mijn anus"),
    "clitoris": ("dat puntje", "mijn clit"),
    "vulva": ("daar", "mijn schaamlippen"),
    "tepel_links": ("die", "mijn tepel"),
    "tepel_rechts": ("die", "mijn tepel"),
    "borst_links": ("die", "mijn borst"),
    "borst_rechts": ("die", "mijn borst"),
    "benen": ("mijn benen", "mijn benen"),
}

BAK = {
    "eerste_keer": {
        "opening": ["Awel…", "Wacht wacht.", "Oh.", "Niet…", "Oké, wel…"],
        "midden": ["dat is raar.", "dat ken ik niet.", "…dat is nieuw.", "niet zo snel.", "hm."],
        "slot": ["…voorzichtig.", "…wacht.", "", "…"],
    },
    "climax": {
        "opening": ["Oh.", "Wacht.", "Nee…", "Ah.", "…oh.", "Nee, nee."],
        "midden": ["…{z}.", "daar.", "te veel.", "…ja.", "nu.", "…blijf.", "zo.", "…niet stoppen.", "ah."],
        "slot": ["", "…", "…stop.", "wacht.", "…ja.", "…oh.", "…"],
    },
    "gewend": {
        "opening": ["Ja.", "Daar.", "Weet ik.", "Oké."],
        "midden": ["{z}.", "daar ja.", "zo.", "gewoon zo.", "…ja."],
        "slot": ["", "…", "blijf.", "niet stoppen."],
    },
    "ontmaagd": {
        "opening": ["Oh.", "Hm.", "Ja…", "Oké."],
        "midden": ["{z}.", "daar.", "gevoelig.", "…ja.", "duidelijk."],
        "slot": ["", "…niet te veel.", "…", "…meer mag."],
    },
    "pijn": {
        "opening": ["Au.", "Stop even.", "Niet…", "Wacht.", "Te veel.", "Awel…", "Au au."],
        "midden": ["niet dieper.", "dat doet pijn.", "niet zo hard.", "traag.", "au au.",
                   "even zo.", "dat trekt.", "niet verder."],
        "slot": ["…stop.", "…wacht.", "", "…niet duwen.", "…even.", "…au."],
    },
    "te_strak": {
        "opening": ["Wacht…", "Au.", "Niet…", "Dat…", "…even."],
        "midden": ["dat gaat niet.", "dat is te strak.", "traag.", "niet zo diep.",
                   "blijf daar.", "…au.", "dat past niet."],
        "slot": ["…wacht.", "…au.", "", "…traag.", "…even.", "…nee."],
    },
    "glijdt": {
        "opening": ["Hm.", "Oh.", "Oké.", "…ah.", "Zo."],
        "midden": ["dat gaat beter.", "het glijdt.", "…ja.", "makkelijker.", "…daar.", "…dieper mag.", "dat wel."],
        "slot": ["", "…traag.", "…fijn zo.", "…", "…ja.", "…blijf."],
    },
    "tepel": {
        "opening": ["Oh.", "Dat…", "Hm."],
        "midden": ["{z}.", "gevoelig.", "zacht.", "niet knijpen."],
        "slot": ["…", "…wacht.", ""],
    },
    "anus": {
        "opening": ["Niet…", "Wacht.", "Au."],
        "midden": ["dat is {z}.", "te strak.", "niet dieper.", "dat trekt."],
        "slot": ["…stop.", "…wacht.", "", "…niet duwen."],
    },
    "vulva": {
        "opening": ["Oh.", "Dat…", "Hm."],
        "midden": ["dat is {z}.", "gevoelig.", "zacht."],
        "slot": ["…", "…wacht.", ""],
    },
    "clitoris": {
        "opening": ["Oh.", "Niet…", "Dat…"],
        "midden": ["dat is {z}.", "heel gevoelig.", "niet wrijven.", "zacht."],
        "slot": ["…wacht.", "…au.", "", "…voorzichtig."],
    },
}


def _klasse(klasse, zone):
    """Zone-specifiek overschrijft, maar alleen waar het past."""
    if zone in ("tepel_links", "tepel_rechts") and klasse in ("eerste_keer", "ontmaagd"):
        return "tepel"
    if zone in ("anus_rand", "rectum") and klasse in ("pijn", "te_strak"):
        return "anus"
    if zone == "vulva" and klasse in ("eerste_keer", "ontmaagd"):
        return "vulva"
    if zone == "clitoris" and klasse in ("eerste_keer", "ontmaagd"):
        return "clitoris"
    return klasse


def _woord(zone, verhuld):
    verhuld_woord, klinisch = EUFEEM.get(zone, ("daar", zone.replace("_", " ")))
    return verhuld_woord if verhuld else klinisch


def fragment(zone, laatste=""):
    keuzes = ZONE_FRAGMENT.get(zone, []) + GENERIEK_FRAGMENT
    rest = [z for z in keuzes if z != laatste] or keuzes
    return random.choice(rest)


ONZEKER = [
    "Mmm…", "Kweenie…", "Tja…", "Ewa…", "Pff…", "…hm.",
    "Awel…", "…ja?", "Eh…", "…weet ik veel.", "…wat?",
]


def onzeker(laatste=""):
    rest = [z for z in ONZEKER if z != laatste] or ONZEKER
    return random.choice(rest)


def instorting(laatste=""):
    rest = [z for z in INSTORTING if z != laatste] or INSTORTING
    return random.choice(rest)


def kies(klasse, zone, verhuld=False, laatste=""):
    """Bouwt één zin. `verhuld` bepaalt of de zone omschreven of benoemd wordt."""
    klasse = _klasse(klasse, zone)
    rij = BAK.get(klasse, BAK["ontmaagd"])
    woord = _woord(zone, verhuld)
    zin = ""
    for _ in range(12):
        zin = f"{random.choice(rij['opening'])} {random.choice(rij['midden'])}"
        slot = random.choice(rij["slot"])
        if slot:
            zin += slot if slot[0] in "…" else " " + slot
        zin = zin.replace(".…", "…").strip()
        if zin != laatste:
            break
    return zin.replace("{z}", woord)

INITIATIEF = {
    "vagina": ["Mag ik eens verder?", "Zal ik het dieper proberen?"],
    "clitoris": ["Zal ik het zo doen?", "Mag ik nog eens?"],
    "vulva": ["Mag ik nog eens?", "En nog een keer?"],
    "anus_rand": ["En… mag het daar ook eens?", "Zal ik daar ook proberen?"],
    "tepel_links": ["Mag ik daar nog eens aan?", "En de andere?"],
    "tepel_rechts": ["Mag ik daar nog eens aan?", "En de andere kant?"],
}

INITIATIEF_GENERIEK = ["Mag ik nog eens?", "En verder?", "Zal ik blijven doen?"]


def initiatief(zone, laatste=""):
    keuzes = INITIATIEF.get(zone, []) + INITIATIEF_GENERIEK
    rest = [z for z in keuzes if z != laatste] or keuzes
    return random.choice(rest)

REM = ["Nog even.", "Traag.", "Wacht…", "Zo."]


def rem(laatste=""):
    rest = [z for z in REM if z != laatste] or REM
    return random.choice(rest)


FEEDBACK_OP = ["Ja…", "Zo.", "…blijf zo.", "Goed.", "Awel.", "…ja, zo.", "Nog eens."]
FEEDBACK_NEER = ["Nee, wacht.", "Trager.", "Zachter.", "Niet zo.", "…even.", "Kalm aan."]
# Een compliment gaat niet over de aanraking maar over haar. Het antwoord
# is verlegen, niet bekrachtigend: zelfde register als INSTORTING.
COMPLIMENT = ["…awel.", "Ja ja.", "Zeg dat nog eens.", "…toe maar.", "Niet liegen.", "…hm."]


def feedback(richting="op", soort="aanraking", laatste=""):
    if soort == "compliment":
        rij = COMPLIMENT
    elif richting == "neer":
        rij = FEEDBACK_NEER
    else:
        rij = FEEDBACK_OP
    rest = [z for z in rij if z != laatste] or rij
    return random.choice(rest)
    

GRENS = ["Nog niet zo diep.", "Dat lukt nog niet.", "Niet verder."]


def grens(laatste=""):
    rest = [z for z in GRENS if z != laatste] or GRENS
    return random.choice(rest)


GRAP = ["Awel.", "Zo.", "…dat was iets.", "Niet lachen."]
STIL = ["…", "Even.", "Wacht.", "Awel…", "Hmm.", "Pff.", "Zeg.", "Traag.", "Nog.", "Even zo."]
AFWEREND = ["Nog even niet.", "Laat maar even.", "Doe maar niets."]
NAZINDER = ["Zo. Klaar met gênant doen.", "Allez, terug naar gewoon.", "Goed. Ik leef nog."]


def grap(laatste=""):
    rest = [z for z in GRAP if z != laatste] or GRAP
    return random.choice(rest)


def aftercare(stand, laatste=""):
    rij = {"stil": STIL, "afwerend": AFWEREND, "nazinderen": NAZINDER}.get(stand, STIL)
    rest = [z for z in rij if z != laatste] or rij
    return random.choice(rest)
