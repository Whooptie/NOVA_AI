"""Structuurtest voor 'help lichaam'.

Zelfde opzet als test_help_fleur.py, maar zonder de herkenningstest per
module: het lichaam wordt door de router herkend, niet door een module
met een eigen detect(). Deze test bewaakt de vorm van het bestand.
"""

from modules.help.topics import lichaam


def test_elke_sectie_heeft_kop_en_commandos():
    for sectie in lichaam.SECTIES:
        assert sectie["kop"]
        assert sectie["commando's"]
        for commando, uitleg in sectie["commando's"]:
            assert commando.strip()
            assert isinstance(uitleg, str)


def test_elke_sectie_heeft_een_moduleveld():
    for sectie in lichaam.SECTIES:
        assert "module" in sectie


def test_get_help_toont_alle_commandos():
    tekst = lichaam.get_help()
    for commando in lichaam.alle_commandos():
        assert commando in tekst


def test_alle_commandos_filtert_op_module():
    alles = lichaam.alle_commandos()
    deel = lichaam.alle_commandos("verhaal")
    assert deel
    assert len(deel) < len(alles)