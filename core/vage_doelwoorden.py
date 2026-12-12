# core/vage_doelwoorden.py
#
# Punt 26, vervolg (12 december 2026): EEN gedeelde lijst met woorden die te
# vaag zijn om als is_a-doelwoord te gebruiken, en een gedeelde lijst met
# bijvoeglijke woorden die per ongeluk als doelwoord kunnen opduiken.
#
# Waarom een eigen bestand: dezelfde lijst stond eerst los in
# core/semantic.py (_auto_extract_is_a) en in modules/knowledge/wikipedia_teacher.py
# (_extract_relations, daar zonder vage woorden). Een woord als "plek" moest
# daardoor op meerdere plekken apart worden bijgewerkt. Nu staat het op een plek.
#
# "Vaag" = het woord zegt niets over WAT iets is: "een plek waar iets kapot is"
# of "een toestel waarmee je gewicht meet" geeft geen bruikbare is_a.
# Concrete doelwoorden (dier, gereedschap, kledingstuk, hemellichaam) horen hier
# NIET in.
#
# Let op: modules/knowledge/knowledge_extractor.py ("extraheer") heeft een
# EIGEN lijst in data/extractie_regels.json ("vage_woorden"). Die staat hier niet
# in, want ze komt uit een bestand dat Kevin zelf kan aanpassen.

VAGE_DOELWOORDEN = frozenset({
    "situatie", "toestel", "stof", "ding", "voorwerp", "teken", "stuk",
    "object", "zaak", "middel", "manier", "plek", "plaats", "deel",
    "aantal", "groep",
})

BIJVOEGLIJKE_DOELWOORDEN = frozenset({
    "groot", "klein", "lang", "breed", "hoog", "laag", "oud", "nieuw",
    "goed", "slecht", "bekend", "veel", "weinig",
})

STOPWOORDEN_DOELWOORD = frozenset({
    "de", "het", "een", "ook", "wel", "niet", "van", "en", "of",
})


def is_vaag_doelwoord(woord):
    """True als dit woord geen bruikbaar is_a-doelwoord is."""
    w = (woord or "").strip().lower()
    return (
        not w
        or len(w) <= 2
        or w in STOPWOORDEN_DOELWOORD
        or w in BIJVOEGLIJKE_DOELWOORDEN
        or w in VAGE_DOELWOORDEN
    )