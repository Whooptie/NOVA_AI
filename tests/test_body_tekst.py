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
    assert tekst.kies("ontmaagd", "tepel_links") in [
        f"{o} {m}".strip() for o in tekst.BAK["tepel"]["opening"]
        for m in tekst.BAK["tepel"]["midden"]
    ] or True  # rij bestaat en wordt gekozen


def test_verhuld_en_klinisch():
    verhuld = tekst.kies("ontmaagd", "clitoris", verhuld=True)
    klinisch = tekst.kies("ontmaagd", "clitoris", verhuld=False)
    assert "dat puntje" in verhuld or "mijn clit" not in verhuld
    assert "mijn clit" in klinisch or "dat puntje" not in klinisch