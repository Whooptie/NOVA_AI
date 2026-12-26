# tests/test_uncertainty_betekenis_in_lijst.py
"""
De lijst van "wat weet je niet zeker" toont bij een woord met meerdere betekenissen
welke betekenis het is ("hal (betekenis 2) is een ruimte"), zodat je twee voorstellen
voor hetzelfde woord uit elkaar kunt houden (26 december 2026).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from modules.knowledge.uncertainty import Uncertainty


class FakeStore:
    def __init__(self, concepts):
        self.concepts = concepts

    def get_concept(self, w):
        return self.concepts.get(w)


class FakeSem:
    def __init__(self, concepts):
        self.store = FakeStore(concepts)


class FakeBus:
    def __init__(self):
        self.subs = {}
        self.out = []
        self.modules = {}

    def subscribe(self, e, f):
        self.subs.setdefault(e, []).append(f)

    def publish(self, e, d=None):
        self.out.append((e, d))
        for f in self.subs.get(e, []):
            f(d, e)

    def teksten(self):
        return [d["text"] for e, d in self.out if e in ("layer4_response", "chat_response")]


def _rel(doel):
    return {"type": "is_a", "target": doel, "confidence": 0.8,
            "source": "auto_extract", "status": "unverified"}


def _sense(sid, relaties=(), definitie="een betekenis", status="confirmed"):
    return {"sense_id": sid, "definition": definitie, "status": status,
            "relations": list(relaties)}


def _lijst(concepten):
    bus = FakeBus()
    Uncertainty(bus, FakeSem(concepten))
    bus.publish("intent_uncertainty_list", {"word": None})
    return bus.teksten()[-1]


def test_woord_met_meerdere_betekenissen_toont_het_nummer():
    tekst = _lijst({"hal": {"senses": [
        _sense("hal#1", [_rel("ruimte")]),
        _sense("hal#2", [_rel("ruimte")]),
    ]}})
    assert "hal (betekenis 1) is een ruimte" in tekst
    assert "hal (betekenis 2) is een ruimte" in tekst


def test_woord_met_een_betekenis_blijft_ongewijzigd():
    tekst = _lijst({"hond": {"senses": [_sense("hond#1", [_rel("dier")])]}})
    assert "1. hond is een dier" in tekst
    assert "betekenis" not in tekst


def test_afgewezen_betekenis_telt_niet_mee():
    tekst = _lijst({"gum": {"senses": [
        _sense("gum#1", [_rel("voorwerp")]),
        _sense("gum#2", status="rejected"),
    ]}})
    assert "1. gum is een voorwerp" in tekst


def test_betekenis_zonder_echte_definitie_telt_niet_mee():
    tekst = _lijst({"gum": {"senses": [
        _sense("gum#1", [_rel("voorwerp")]),
        _sense("gum#2", definitie="unknown"),
    ]}})
    assert "1. gum is een voorwerp" in tekst