"""Teksten voor doelen. Pure data, zoals body_tekst.py en verhaal_tekst.py."""

import random

# Eerste persoon: deze zinnen gaan over haar eigen lichaam, niet over
# Kevins hand. "mijn" dus, niet "je".
ZONE_NAAM = {
    "tepel_links": "mijn linker tepel",
    "tepel_rechts": "mijn rechter tepel",
    "clitoris": "mijn clitje",
    "vulva": "mijn vulva",
    "vagina": "mijn vagina",
    "anus_rand": "mijn anus",
    "rectum": "vanachter",
    "schaambeen": "mijn schaambeen",
    "venusheuvel": "mijn venusheuvel",
    "billen": "mijn billen",
    "billen_onder": "onder mijn billen",
    "benen": "mijn benen",
    "rug": "mijn rug",
    "schouders": "mijn schouders",
    "torso": "mijn torso",
}

VOORSTEL = {
    "nieuwsgierig": ["Ik wil nog eens {plek}.", "…{plek}, eigenlijk.", "Zin in {plek}."],
    "grens": ["Ik wil {plek} nog eens proberen.", "…{plek}, iets verder dan vorige keer."],
    "expliciet": ["{wat}.", "…{wat}, ja."],
}

BEVESTIG = ["Genoteerd.", "…staat erbij.", "Oké."]
BESTAAT = ["Die staat er al.", "…staat er al op.", "Heb ik al."]
VOL = ["Drie is genoeg voor nu.", "…drie, meer niet."]
KLAAR = ["Klaar dan.", "Zie je wel.", "…dat was het."]
LATEN = ["Laat maar.", "…goed, laten dan."]


def _kies(rij, laatste=""):
    rest = [z for z in rij if z != laatste] or rij
    return random.choice(rest)


def plek(zone):
    return ZONE_NAAM.get(zone, (zone or "").replace("_", " "))


def voorstel(bron, zone=None, wat=None, laatste=""):
    rij = VOORSTEL.get(bron) or VOORSTEL["expliciet"]
    return _kies(rij, laatste).format(plek=plek(zone), wat=wat or "")


def bevestig(laatste=""):
    return _kies(BEVESTIG, laatste)


def bestaat(laatste=""):
    return _kies(BESTAAT, laatste)


def vol(laatste=""):
    return _kies(VOL, laatste)


def klaar(laatste=""):
    return _kies(KLAAR, laatste)


def laten(laatste=""):
    return _kies(LATEN, laatste)