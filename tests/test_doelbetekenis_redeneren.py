# tests/test_doelbetekenis_redeneren.py
"""
Punt 65, stap 3 (26 december 2026): de redeneerketens en de graaf volgen
"target_sense_id". Staat er bij `hal is_a ruimte` dat ruimte#1 bedoeld is, dan loopt
de keten verder via de ouders van ruimte#1 en niet ook via die van ruimte#2.
Relaties zonder het veld gedragen zich als vroeger (het hele woord).
"""
import pytest

import core.semantic as semantic_mod
from core.semantic import ConceptStore, SemanticConceptsModule
from modules.knowledge.graph_data import volledige_graaf


def _rel(rel_type, doel, doel_sense=None):
    rel = {"type": rel_type, "target": doel, "confidence": 1.0, "source": "user",
           "status": "confirmed"}
    if doel_sense:
        rel["target_sense_id"] = doel_sense
    return rel


def _sense(sid, definitie, relaties=None, status="confirmed"):
    return {"sense_id": sid, "definition": definitie, "pos": "noun",
            "relations": relaties or [], "status": status}


def _concepten(met_veld=True):
    """ruimte#1 is een plek, ruimte#2 is een gebied; hal en schip wijzen naar ruimte."""
    t1 = "ruimte#1" if met_veld else None
    return {
        "ruimte": {"metadata": {}, "senses": [
            _sense("ruimte#1", "de plek waar iets in past",
                   [_rel("is_a", "plek"), _rel("part_of", "gebouw"), _rel("causes", "gezelligheid")]),
            _sense("ruimte#2", "het gebied buiten de aarde",
                   [_rel("is_a", "gebied"), _rel("part_of", "heelal"), _rel("causes", "gewichtloosheid")]),
        ]},
        "hal": {"metadata": {}, "senses": [
            _sense("hal#1", "een ruime ruimte bij de ingang",
                   [_rel("is_a", "ruimte", t1), _rel("part_of", "ruimte", t1),
                    _rel("causes", "ruimte", t1)]),
        ]},
        "plek": {"metadata": {}, "senses": [_sense("plek#1", "een stuk van de ruimte")]},
        "gebied": {"metadata": {}, "senses": [_sense("gebied#1", "een stuk land of ruimte")]},
    }


@pytest.fixture
def maak(tmp_path, monkeypatch):
    def _maak(met_veld=True):
        echte_klasse = ConceptStore
        concepts = str(tmp_path / ("met" if met_veld else "zonder") / "concepts.json")
        log = str(tmp_path / ("met" if met_veld else "zonder") / "log.jsonl")
        monkeypatch.setattr(semantic_mod, "ConceptStore", lambda: echte_klasse(concepts, log))

        class Bus:
            modules = {}
            def subscribe(self, *a, **k): pass
            def publish(self, *a, **k): pass

        sem = SemanticConceptsModule(Bus())
        sem.store.concepts.update(_concepten(met_veld))
        return sem
    return _maak


# ---------- relatie_engine ----------

def test_get_relatie_doelen_geeft_paren_met_betekenis(maak):
    sem = maak()
    assert sem.relation_engine.get_relatie_doelen("hal", "is_a") == [("ruimte", "ruimte#1")]
    assert sem.relation_engine.get_relatie_doelen("ruimte", "is_a") == [("plek", None), ("gebied", None)]


def test_get_relatie_doelen_beperkt_tot_een_betekenis(maak):
    sem = maak()
    assert sem.relation_engine.get_relatie_doelen("ruimte", "is_a", "ruimte#2") == [("gebied", None)]


def test_onbekende_betekenis_valt_terug_op_het_hele_woord(maak):
    sem = maak()
    assert sem.relation_engine.get_relatie_doelen("ruimte", "is_a", "ruimte#9") == [
        ("plek", None), ("gebied", None)]


def test_get_relations_blijft_woorden_geven(maak):
    sem = maak()
    assert sem.relation_engine.get_relations("hal", "is_a") == ["ruimte"]


# ---------- is_a ----------

def test_is_a_keten_volgt_alleen_de_gekozen_betekenis(maak):
    sem = maak(met_veld=True)
    assert sem.reasoning_engine.is_a_chained("hal", "plek")[0] is True
    assert sem.reasoning_engine.is_a_chained("hal", "gebied")[0] is False


def test_is_a_keten_zonder_veld_volgt_alle_betekenissen(maak):
    sem = maak(met_veld=False)
    assert sem.reasoning_engine.is_a_chained("hal", "plek")[0] is True
    assert sem.reasoning_engine.is_a_chained("hal", "gebied")[0] is True


def test_is_a_voorouders_volgen_de_gekozen_betekenis(maak):
    sem = maak(met_veld=True)
    assert sem.reasoning_engine._is_a_voorouders("hal") == ["ruimte", "plek"]
    sem2 = maak(met_veld=False)
    assert set(sem2.reasoning_engine._is_a_voorouders("hal")) == {"ruimte", "plek", "gebied"}


def test_woord_zelf_met_meerdere_betekenissen_start_nog_op_woordniveau(maak):
    sem = maak(met_veld=True)
    assert sem.reasoning_engine.is_a_chained("ruimte", "plek")[0] is True
    assert sem.reasoning_engine.is_a_chained("ruimte", "gebied")[0] is True


# ---------- part_of en causes ----------

def test_part_of_keten_volgt_de_gekozen_betekenis(maak):
    sem = maak(met_veld=True)
    assert sem.reasoning_engine.part_of_chained("hal", "gebouw")[0] is True
    assert sem.reasoning_engine.part_of_chained("hal", "heelal")[0] is False
    assert maak(met_veld=False).reasoning_engine.part_of_chained("hal", "heelal")[0] is True


def test_causes_keten_volgt_de_gekozen_betekenis(maak):
    sem = maak(met_veld=True)
    assert sem.reasoning_engine.causes_chained("hal", "gezelligheid")[0] is True
    assert sem.reasoning_engine.causes_chained("hal", "gewichtloosheid")[0] is False


def test_get_all_effects_volgt_de_gekozen_betekenis(maak):
    sem = maak(met_veld=True)
    woorden = [e["woord"] for e in sem.reasoning_engine.get_all_effects("hal")]
    assert "gezelligheid" in woorden and "gewichtloosheid" not in woorden
    zonder = [e["woord"] for e in maak(met_veld=False).reasoning_engine.get_all_effects("hal")]
    assert "gezelligheid" in zonder and "gewichtloosheid" in zonder


def test_cirkel_met_betekenissen_geeft_geen_oneindige_lus(maak):
    sem = maak(met_veld=True)
    sem.store.concepts["ruimte"]["senses"][0]["relations"].append(_rel("is_a", "hal", None))
    assert sem.reasoning_engine.is_a_chained("hal", "nietbestaand")[0] is False


# ---------- terugval ----------

def test_ketens_werken_met_een_engine_zonder_betekenisfunctie(maak):
    sem = maak(met_veld=True)

    class OudeEngine:
        def get_relations(self, woord, relation_type=None):
            return sem.relation_engine.get_relations(woord, relation_type)

    sem.reasoning_engine.relation_engine = OudeEngine()
    assert sem.reasoning_engine.is_a_chained("hal", "gebied")[0] is True


# ---------- graaf ----------

def test_graaf_hangt_de_edge_aan_de_gekozen_tak(maak):
    sem = maak(met_veld=True)
    graaf = volledige_graaf(sem.store.concepts, per_betekenis=True)
    doelen = [e["naar"] for e in graaf["edges"] if e["van"].startswith("hal") and e["type"] == "is_a"]
    assert doelen == ["ruimte#1"]


def test_graaf_zonder_veld_verbindt_met_de_stam(maak):
    sem = maak(met_veld=False)
    graaf = volledige_graaf(sem.store.concepts, per_betekenis=True)
    doelen = [e["naar"] for e in graaf["edges"] if e["van"].startswith("hal") and e["type"] == "is_a"]
    assert doelen == ["ruimte"]