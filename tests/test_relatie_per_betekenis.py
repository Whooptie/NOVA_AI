# tests/test_relatie_per_betekenis.py
"""
Tests voor "baan#2 is een weg" (24 december 2026, punt 91): een #nummer achter
het subject of het object kiest die betekenis, zonder de vraag "welke
betekenis bedoel je?". Zonder #nummer blijft die vraag gewoon bestaan.

Alles draait op een tijdelijke concepts.json (tmp_path).
"""
import pytest

import core.semantic as semantic_mod
from core.event_bus import EventBus
from core.semantic import ConceptStore, SemanticConceptsModule


@pytest.fixture
def omgeving(tmp_path, monkeypatch):
    echte_klasse = ConceptStore
    concepts = str(tmp_path / "data" / "concepts.json")
    log = str(tmp_path / "logs" / "concepts.jsonl")
    monkeypatch.setattr(semantic_mod, "ConceptStore", lambda: echte_klasse(concepts, log))
    bus = EventBus()
    sem = SemanticConceptsModule(bus)
    se = sem.sense_engine
    se.add_sense("baan", "werk waar je geld mee verdient", source="user", confidence=1.0)
    se.add_sense("baan", "een weg of strook om op te rijden", source="user", confidence=1.0)
    se.add_sense("weg", "een smalle strook om over te rijden", source="user", confidence=1.0)
    se.add_sense("beroep", "werk dat je doet om geld te verdienen", source="user", confidence=1.0)
    antwoorden = []
    bus.subscribe("chat_response", lambda d, *a, **k: antwoorden.append(d.get("text", "")))
    return sem, antwoorden


def _relaties(sem, woord, sense_id):
    for s in sem.store.get_concept(woord)["senses"]:
        if s["sense_id"] == sense_id:
            return [(r["type"], r["target"]) for r in s.get("relations", [])
                    if r.get("status") != "rejected"]
    return None


def test_nummer_kiest_de_betekenis_zonder_vraag(omgeving):
    sem, antwoorden = omgeving
    assert sem._detect_relation("baan#2 is een weg") is True
    assert not any("meerdere betekenissen" in a for a in antwoorden)
    assert any("Mag ik onthouden dat 'baan'" in a for a in antwoorden)
    sem.handle_confirm("ja")
    assert _relaties(sem, "baan", "baan#2") == [("is_a", "weg")]
    assert _relaties(sem, "baan", "baan#1") == []


def test_ander_nummer_gaat_naar_die_betekenis(omgeving):
    sem, _ = omgeving
    sem._detect_relation("baan#1 is een beroep")
    sem.handle_confirm("ja")
    assert _relaties(sem, "baan", "baan#1") == [("is_a", "beroep")]
    assert _relaties(sem, "baan", "baan#2") == []


def test_zonder_nummer_vraagt_nova_nog_steeds_welke_betekenis(omgeving):
    sem, antwoorden = omgeving
    sem._detect_relation("baan is een beroep")
    assert any("meerdere betekenissen" in a for a in antwoorden)


def test_onbestaand_nummer_slaat_niets_op(omgeving):
    sem, antwoorden = omgeving
    assert sem._detect_relation("baan#5 is een weg") is True
    assert any("geen actieve betekenis 5" in a for a in antwoorden)
    assert sem.flow_engine.pending_relation is None
    assert _relaties(sem, "baan", "baan#1") == []
    assert _relaties(sem, "baan", "baan#2") == []


def test_afgewezen_betekenis_met_nummer_wordt_geweigerd(omgeving):
    sem, antwoorden = omgeving
    sem.sense_engine.reject_sense("baan", "baan#1", reason="test")
    sem._detect_relation("baan#1 is een beroep")
    assert any("geen actieve betekenis 1" in a for a in antwoorden)
    assert sem.flow_engine.pending_relation is None


def test_nummer_ook_bij_het_object(omgeving):
    sem, antwoorden = omgeving
    sem.sense_engine.add_sense("beroep", "een tweede betekenis", source="user", confidence=1.0)
    sem._detect_relation("weg is onderdeel van baan#2")
    assert not any("meerdere betekenissen" in a for a in antwoorden)
    sem.handle_confirm("ja")
    assert ("part_of", "baan") in _relaties(sem, "weg", "weg#1")


def test_woord_zonder_nummer_blijft_werken(omgeving):
    sem, antwoorden = omgeving
    sem._detect_relation("weg is een beroep")
    sem.handle_confirm("ja")
    assert ("is_a", "beroep") in _relaties(sem, "weg", "weg#1")


# ---- 24 december 2026: langste patroon eerst ----
@pytest.mark.parametrize("zin, patroon, soort", [
    ("golflengte is een eigenschap van golf", " is een eigenschap van ", "property_of"),
    ("rood is een kenmerk van brandweerwagen", " is een kenmerk van ", "property_of"),
    ("fido is een voorbeeld van hond", " is een voorbeeld van ", "instance_of"),
    ("fido is een instantie van hond", " is een instantie van ", "instance_of"),
    ("hond is een soort van dier", " is een soort van ", "is_a"),
    ("hond is een dier", " is een ", "is_a"),
    ("kat zijn dieren", " zijn ", "is_a"),
])
def test_langste_patroon_wint(zin, patroon, soort):
    from core.semantic import RelationParser
    gevonden = RelationParser().detect_relation(zin)
    assert gevonden == {"pattern": patroon, "relation_type": soort}


def test_eigenschap_geeft_geen_nieuw_woord_met_spaties(omgeving):
    sem, _ = omgeving
    sem.sense_engine.add_sense("golf", "een golf op het water", source="user", confidence=1.0)
    sem.sense_engine.add_sense("golflengte", "de afstand tussen twee toppen", source="user", confidence=1.0)
    sem._detect_relation("golflengte is een eigenschap van golf")
    sem.handle_confirm("ja")
    assert _relaties(sem, "golflengte", "golflengte#1") == [("property_of", "golf")]
    assert sem.store.get_concept("eigenschap van golf") is None