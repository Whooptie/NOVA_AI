# tests/test_brein_eiland.py
# Het concepten-eiland van de breinpagina: genummerde graaf, haakjes, nieuwe concepten, privacy.

import json
import time

from core.event_bus import EventBus
from core.trace_concepten import ConceptenEiland
from modules.network.brein_stream import (
    BreinStream, bouw_topologie, maak_begrip_item, maak_nieuw_item,
)


def _rel(doel):
    return {"type": "is_a", "target": doel, "confidence": 1.0, "source": "user", "status": "confirmed"}


class _Store:
    """Een kleine nep-ConceptStore met dezelfde vorm als de echte (concepts-dict, functies met 'word' eerst)."""
    def __init__(self):
        self.concepts = {
            "hond": {"senses": [{"relations": [_rel("dier")]}]},
            "dier": {"senses": [{"relations": []}]},
            "kat": {"senses": [{"relations": [_rel("dier")]}]},
        }

    def get_concept(self, word):
        return self.concepts.get(word)

    def helper(self, x):          # eerste parameter is geen woord: geen haakje
        return x


class _Sem:
    def __init__(self):
        self.store = _Store()


def _bus():
    bus = EventBus()
    bus.register_module("semantic", _Sem())
    return bus


def test_bouw_geeft_alleen_nummers():
    eiland = ConceptenEiland(_bus())
    assert eiland.bouw()
    top = eiland.topologie()
    assert top["n"] == 3 and len(top["e"]) == 4          # twee lijnen: hond-dier, kat-dier
    tekst = json.dumps(top)
    assert "hond" not in tekst and "dier" not in tekst


def test_naam_alleen_op_verzoek():
    eiland = ConceptenEiland(_bus())
    eiland.bouw()
    nummer = eiland.index["hond"]
    assert eiland.naam_van(nummer)["naam"] == "hond"
    assert eiland.naam_van(999) is None and eiland.naam_van(-1) is None and eiland.naam_van("x") is None


def test_haakje_meldt_nummer_en_roept_origineel_aan():
    bus = _bus()
    eiland = ConceptenEiland(bus)
    eiland.bouw()
    assert eiland.zet_haakjes()
    gezien = []
    bus.tracer.voeg_begrip_toe(lambda van, i, keten: gezien.append(i))
    bus.tracer.zet(True)
    store = bus.modules["semantic"].store
    assert store.get_concept("hond") is not None          # de echte functie draait gewoon
    assert gezien == [eiland.index["hond"]]
    assert not getattr(store.helper, "_brein_haakje", False)
    eiland.haal_haakjes_weg()
    assert not getattr(store.get_concept, "_brein_haakje", False)


def test_haakje_doet_niets_als_tracer_uit_staat():
    bus = _bus()
    eiland = ConceptenEiland(bus)
    eiland.bouw()
    eiland.zet_haakjes()
    gezien = []
    bus.tracer.voeg_begrip_toe(lambda van, i, keten: gezien.append(i))
    bus.modules["semantic"].store.get_concept("hond")
    assert gezien == []


def test_ververs_geeft_alleen_nieuwe_concepten():
    bus = _bus()
    eiland = ConceptenEiland(bus)
    eiland.bouw()
    assert eiland.ververs() is None
    bus.modules["semantic"].store.concepts["poes"] = {"senses": [{"relations": [_rel("kat")]}]}
    update = eiland.ververs()
    assert update["van"] == 3 and len(update["g"]) == 1
    assert sorted(update["e"]) == sorted([3, eiland.index["kat"]])
    assert eiland.ververs() is None
    assert "poes" not in json.dumps(maak_nieuw_item(update))


def test_begrip_item_bevat_geen_woord():
    item = maak_begrip_item("semantic", 7, None)
    assert item["ci"] == 7 and item["s"] == "c"


def test_topologie_bevat_eiland_en_geen_namen():
    bus = _bus()
    eiland = ConceptenEiland(bus)
    eiland.bouw()
    top = bouw_topologie(bus, None, eiland)
    assert top["eiland"]["n"] == 3
    assert "hond" not in json.dumps(top["eiland"])
    assert bouw_topologie(bus, None, None)["eiland"] is None


def test_zonder_concepten_geen_eiland():
    bus = EventBus()
    assert ConceptenEiland(bus).bouw() is False


def test_los_concept_krijgt_groep_van_zijn_buren_als_het_een_lijn_krijgt():
    bus = _bus()
    bus.modules["semantic"].store.concepts["wolk"] = {"senses": [{"relations": []}]}       # een los concept
    eiland = ConceptenEiland(bus)
    eiland.bouw()
    nr = eiland.index["wolk"]
    assert eiland.groep[nr] == -1 and eiland.graad[nr] == 0
    eiland.groep[eiland.index["kat"]] = groep_kat = 4          # in zo'n kleine graaf vormt zich geen echte groep: er zelf een geven
    bus.modules["semantic"].store.concepts["wolk"] = {"senses": [{"relations": [_rel("kat")]}]}   # nu gelinkt
    update = eiland.ververs()
    assert update["w"] == [nr, groep_kat]
    assert eiland.groep[nr] == groep_kat
    item = maak_nieuw_item(update)
    assert item["cw"] == [nr, groep_kat]
    assert eiland.ververs() is None


def test_nieuwe_groep_alleen_als_er_een_buur_met_groep_is():
    bus = _bus()
    bus.modules["semantic"].store.concepts["a"] = {"senses": [{"relations": []}]}
    bus.modules["semantic"].store.concepts["b"] = {"senses": [{"relations": []}]}
    eiland = ConceptenEiland(bus)
    eiland.bouw()
    bus.modules["semantic"].store.concepts["a"] = {"senses": [{"relations": [_rel("b")]}]}   # twee losse concepten aan elkaar
    update = eiland.ververs()
    assert update["w"] == []                                                  # geen van beide had een groep om over te nemen