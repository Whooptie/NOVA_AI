# tests/test_vage_doelwoorden_wikipedia.py
"""
Tests voor punt 26, vervolg (12 december 2026): de gedeelde lijst met vage
doelwoorden (core/vage_doelwoorden.py) en het gebruik daarvan in
modules/knowledge/wikipedia_teacher.py (_extract_relations).

Voorheen filterde alleen core/semantic.py (_auto_extract_is_a) vage doelwoorden;
een Wikipedia-definitie als "Een kust is een plek waar land en zee ..." gaf nog
steeds `kust is_a plek`.
"""
import pytest

from core.vage_doelwoorden import (
    BIJVOEGLIJKE_DOELWOORDEN,
    VAGE_DOELWOORDEN,
    is_vaag_doelwoord,
)
from modules.knowledge.wikipedia_teacher import WikipediaTeacher


@pytest.fixture
def teacher():
    class Bus:
        def subscribe(self, *a, **k):
            pass

        def publish(self, *a, **k):
            pass
    return WikipediaTeacher(Bus(), None)


# ---------------------------------------------------------------- de gedeelde lijst
@pytest.mark.parametrize("woord", [
    "plek", "plaats", "deel", "aantal", "groep", "situatie", "toestel", "stof",
    "ding", "voorwerp", "teken", "stuk", "object", "zaak", "middel", "manier",
])
def test_vage_woorden_zijn_vaag(woord):
    assert woord in VAGE_DOELWOORDEN
    assert is_vaag_doelwoord(woord)


@pytest.mark.parametrize("woord", ["dier", "gereedschap", "kledingstuk", "hemellichaam", "voertuig"])
def test_concrete_woorden_zijn_niet_vaag(woord):
    assert not is_vaag_doelwoord(woord)


@pytest.mark.parametrize("woord", ["", None, "  ", "de", "een", "of", "ab"])
def test_lege_stop_en_te_korte_woorden_zijn_vaag(woord):
    assert is_vaag_doelwoord(woord)


def test_bijvoeglijke_woorden_zijn_vaag_en_hoofdletters_maken_niet_uit():
    assert "groot" in BIJVOEGLIJKE_DOELWOORDEN
    assert is_vaag_doelwoord("Groot")
    assert is_vaag_doelwoord("  PLEK ")


def test_semantic_gebruikt_dezelfde_lijst():
    """De lijst in core/semantic.py komt uit het gedeelde bestand (niet meer los)."""
    import inspect
    import core.semantic as semantic_mod
    bron = inspect.getsource(semantic_mod.TeachEngine._auto_extract_is_a)
    assert "VAGE_DOELWOORDEN" in bron


# ---------------------------------------------------------------- Wikipedia-teacher
@pytest.mark.parametrize("woord, definitie", [
    ("kust", "Een kust is een plek waar land en zee elkaar ontmoeten."),
    ("dorp", "Een dorp is een plaats met huizen en een kerk."),
    ("hoek", "Een hoek is een deel van een ruimte."),
    ("kudde", "Een kudde is een groep dieren die samen leeft."),
    ("reeks", "Een reeks is een aantal dingen die na elkaar komen."),
    ("asbak", "Een asbak is een toestel waarmee je as opvangt."),
])
def test_vaag_doelwoord_geeft_geen_wikipedia_is_a(teacher, woord, definitie):
    assert teacher._extract_relations(woord, definitie) == []


def test_concreet_doelwoord_werkt_nog(teacher):
    rel = teacher._extract_relations("hond", "Een hond is een zoogdier dat blaft.")
    assert rel and rel[0]["target"] == "zoogdier"
    assert rel[0]["status"] == "unverified"
    assert rel[0]["source"] == "wikipedia"


def test_bijvoeglijk_doelwoord_blijft_gefilterd(teacher):
    assert teacher._extract_relations("olifant", "Een olifant is een groot dier.") == []