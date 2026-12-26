# tests/test_definitie_woord_router.py
"""
Tests voor het gat dat Kevin op 26 december 2026 vond: "wat is garage
onderhoud" ging naar Wikipedia, omdat ChatModule.on_definition het woord
opnieuw uit de ruwe zin afleidde ("garage onderhoud") in plaats van het
woord te gebruiken dat de router al geknipt had ("garage").

Alles draait op een tijdelijke concepts.json (tmp_path).
"""
import pytest

import core.semantic as semantic_mod
from core.semantic import ConceptStore, SemanticConceptsModule
from core.intent_router import IntentRouter

RUIMTE = "de ruimte bij een huis waar je een auto in zet"
WERKPLAATS = "de werkplaats waar auto's worden nagekeken en gerepareerd"


class NepBus:
    def __init__(self):
        self.modules = {}
        self.gepubliceerd = []

    def subscribe(self, *args, **kwargs):
        pass

    def publish(self, event, data=None):
        self.gepubliceerd.append((event, data or {}))

    def events(self, naam):
        return [d for e, d in self.gepubliceerd if e == naam]

    def leeg(self):
        self.gepubliceerd.clear()


@pytest.fixture
def omgeving(tmp_path, monkeypatch):
    echte_klasse = ConceptStore
    concepts = str(tmp_path / "data" / "concepts.json")
    log = str(tmp_path / "logs" / "concepts.jsonl")
    monkeypatch.setattr(
        semantic_mod, "ConceptStore", lambda: echte_klasse(concepts, log)
    )
    bus = NepBus()
    sem = SemanticConceptsModule(bus)
    bus.leeg()
    return sem, bus


def _voeg_toe(sem, woord, definitie, confidence, signaal):
    sense = sem.sense_engine.add_sense(
        woord, definitie, source="user", confidence=confidence
    )
    for s in sem.store.get_concept(woord)["senses"]:
        if s.get("sense_id") == sense["sense_id"]:
            s["signaalwoorden"] = signaal
    return sense


def _maak_garage(sem):
    _voeg_toe(sem, "garage", RUIMTE, 1.0, ["auto", "huis", "inrit", "parkeren"])
    _voeg_toe(sem, "garage", WERKPLAATS, 0.5, ["onderhoud", "reparatie", "monteur", "apk"])


def _stel_vraag(omgeving, zin):
    chat_mod = pytest.importorskip("modules.chat.chat")
    sem, bus = omgeving
    _maak_garage(sem)
    router = IntentRouter(bus, sem)
    chat = chat_mod.ChatModule(bus, sem)
    bus.leeg()
    router.route({"text": zin})
    chat.on_definition(bus.events("intent_definition")[0])
    return bus


def test_signaalwoord_achter_woord_geeft_de_juiste_betekenis(omgeving):
    bus = _stel_vraag(omgeving, "wat is garage onderhoud")
    antwoorden = bus.events("layer4_response")
    assert antwoorden == [{"text": f"garage betekent: {WERKPLAATS}"}]
    assert bus.events("intent_wiki") == []


def test_ander_signaalwoord_geeft_de_andere_betekenis(omgeving):
    bus = _stel_vraag(omgeving, "wat is garage inrit")
    antwoorden = bus.events("layer4_response")
    assert antwoorden == [{"text": f"garage betekent: {RUIMTE}"}]


def test_zonder_signaalwoord_in_staart_komt_de_keuzevraag(omgeving):
    bus = _stel_vraag(omgeving, "wat is garage kleur")
    vragen = bus.events("chat_response")
    assert vragen and "welke bedoel je" in vragen[0]["text"]
    assert bus.events("intent_wiki") == []


def test_chat_gebruikt_woord_van_router_alleen_als_zin_ermee_begint(omgeving):
    chat_mod = pytest.importorskip("modules.chat.chat")
    sem, bus = omgeving
    _maak_garage(sem)
    chat = chat_mod.ChatModule(bus, sem)
    bus.leeg()
    # Router-woord hoort niet bij de zin: het zelf afgeleide woord blijft.
    chat.on_definition({"text": "wat is onderhoud", "word": "garage"})
    assert bus.events("layer4_response") == [] or all(
        "garage betekent" not in e["text"] for e in bus.events("layer4_response")
    )