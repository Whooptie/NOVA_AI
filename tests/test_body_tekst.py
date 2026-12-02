import pytest

from modules.body import body_tekst as tekst


def test_fragment_herhaalt_niet():
    eerste = tekst.fragment("clitoris")
    assert tekst.fragment("clitoris", eerste) != eerste


def test_kies_herhaalt_niet():
    eerste = tekst.kies("ontmaagd", "vulva")
    assert tekst.kies("ontmaagd", "vulva", laatste=eerste) != eerste


def test_onbekende_zone_valt_terug():
    assert tekst.kies("ontmaagd", "nek")
    assert tekst.fragment("nek")


def test_tepel_krijgt_eigen_rij():
    assert tekst._klasse("ontmaagd", "tepel_links") == "tepel"
    assert tekst._klasse("gewend", "tepel_links") == "gewend"


def test_verhuld_en_klinisch():
    assert tekst._woord("clitoris", True) == "dat puntje"
    assert tekst._woord("clitoris", False) == "mijn clit"


def test_kies_gebruikt_het_woord():
    assert any("dat puntje" in tekst.kies("ontmaagd", "clitoris", True) for _ in range(30))
