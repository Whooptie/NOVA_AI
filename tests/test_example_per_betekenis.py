# tests/test_example_per_betekenis.py
"""
Tests voor "example <woord>#<n> <zin>" (24 december 2026): een voorbeeldzin
hoort bij de gevraagde betekenis, en zonder #n bij de eerste betekenis die
niet afgewezen is (voorheen altijd de eerste, ook als die afgewezen was).
"""
import pytest

import core.semantic as semantic_mod
from core.event_bus import EventBus
from core.intent_router import IntentRouter
from core.semantic import ConceptStore, SemanticConceptsModule


@pytest.fixture
def omgeving(tmp_path, monkeypatch):
    echte_klasse = ConceptStore
    concepts = str(tmp_path / "data" / "concepts.json")
    log = str(tmp_path / "logs" / "concepts.jsonl")
    monkeypatch.setattr(semantic_mod, "ConceptStore", lambda: echte_klasse(concepts, log))
    bus = EventBus()
    sem = SemanticConceptsModule(bus)
    router = IntentRouter(bus)
    antwoorden = []
    bus.subscribe("chat_response", lambda d, *a, **k: antwoorden.append(d.get("text", "")))
    return sem, router, antwoorden


def _twee_betekenissen(sem, woord="baan"):
    sem.sense_engine.add_sense(woord, "werk waar je geld mee verdient", source="user", confidence=1.0)
    sem.sense_engine.add_sense(woord, "een weg of strook om op te rijden", source="user", confidence=1.0)


def _voorbeelden(sem, woord):
    return [s.get("examples", []) for s in sem.store.get_concept(woord)["senses"]]


def test_zonder_nummer_komt_de_zin_bij_betekenis_1(omgeving):
    sem, router, _ = omgeving
    _twee_betekenissen(sem)
    router.handle_example("example baan Ik zoek een nieuwe baan.")
    assert _voorbeelden(sem, "baan") == [["Ik zoek een nieuwe baan."], []]


def test_met_nummer_komt_de_zin_bij_die_betekenis(omgeving):
    sem, router, _ = omgeving
    _twee_betekenissen(sem)
    router.handle_example("example baan#2 De auto rijdt over de baan.")
    assert _voorbeelden(sem, "baan") == [[], ["De auto rijdt over de baan."]]


def test_onbestaand_nummer_geeft_melding_en_niets_opgeslagen(omgeving):
    sem, router, antwoorden = omgeving
    _twee_betekenissen(sem)
    router.handle_example("example baan#5 Een zin.")
    assert _voorbeelden(sem, "baan") == [[], []]
    assert any("geen actieve betekenis 5" in a for a in antwoorden)


def test_afgewezen_eerste_betekenis_wordt_overgeslagen(omgeving):
    sem, router, _ = omgeving
    _twee_betekenissen(sem, "hemel")
    sem.sense_engine.reject_sense("hemel", "hemel#1", reason="test")
    router.handle_example("example hemel De zon staat aan de hemel.")
    assert _voorbeelden(sem, "hemel") == [[], ["De zon staat aan de hemel."]]


def test_afgewezen_betekenis_met_nummer_wordt_geweigerd(omgeving):
    sem, router, antwoorden = omgeving
    _twee_betekenissen(sem, "hemel")
    sem.sense_engine.reject_sense("hemel", "hemel#1", reason="test")
    router.handle_example("example hemel#1 Een zin.")
    assert _voorbeelden(sem, "hemel") == [[], []]
    assert any("geen actieve betekenis 1" in a for a in antwoorden)