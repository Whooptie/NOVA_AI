# tests/test_definitie_voorstellen_dubbelzinnig.py
"""
Vervolg op tests/test_definitie_voorstellen.py (26 december 2026):

1. Voorstellen met een dubbelzinnig doelwoord (een doelwoord dat zelf meerdere
   betekenissen heeft, zoals "ruimte", "kern" of "scherm") komen als laatste.
2. De melding van "definities lezen" noemt hoeveel er nog zijn en hoeveel daarvan
   dubbelzinnig zijn.
3. Bevestigen van een voorstel maakt een nog onbekend doelwoord (bv. "bouwwerk") aan
   als nieuw woord, zodat de relatie niet aan een onbekend woord hangt.

Alles draait op een tijdelijke concepts.json (tmp_path).
"""
import pytest

import core.semantic as semantic_mod
from core.definitie_is_a import verzamel_voorstellen
from core.semantic import ConceptStore, SemanticConceptsModule
from modules.knowledge.definitie_voorstellen import DefinitieVoorstellen
from modules.knowledge.uncertainty import Uncertainty


def _sense(sid, definitie, pos="noun", relaties=None, status="confirmed"):
    return {"sense_id": sid, "definition": definitie, "pos": pos,
            "relations": relaties or [], "status": status}


def _concepten():
    return {
        # "kern" heeft twee betekenissen: een dubbelzinnig doelwoord
        "kern": {"senses": [_sense("kern#1", "het belangrijkste deel van iets"),
                            _sense("kern#2", "het binnenste deel van een atoom of een cel")]},
        # "ruimte" heeft maar een betekenis: eenduidig
        "ruimte": {"senses": [_sense("ruimte#1", "de plek waar iets in past")]},
        "kelder": {"senses": [_sense("kelder#1", "Een kelder is een ruimte onder de grond onder een huis.")]},
        "pit": {"senses": [_sense("pit#1", "Een pit is een kern die in een vrucht zit.")]},
        # nieuw doelwoord, dus niet dubbelzinnig
        "brug": {"senses": [_sense("brug#1", "Een brug is een bouwwerk waarmee je over water kunt.")]},
    }


def test_dubbelzinnig_doelwoord_wordt_gemarkeerd():
    per_woord = {v["woord"]: v for v in verzamel_voorstellen(_concepten())}
    assert per_woord["pit"]["dubbelzinnig"] is True
    assert per_woord["kelder"]["dubbelzinnig"] is False
    assert per_woord["brug"]["dubbelzinnig"] is False


def test_dubbelzinnige_voorstellen_komen_als_laatste():
    volgorde = [v["woord"] for v in verzamel_voorstellen(_concepten())]
    assert volgorde[-1] == "pit"
    assert set(volgorde[:-1]) == {"kelder", "brug"}


def test_afgewezen_betekenis_van_het_doelwoord_telt_niet_mee():
    concepten = _concepten()
    concepten["kern"]["senses"][1]["status"] = "rejected"
    per_woord = {v["woord"]: v for v in verzamel_voorstellen(concepten)}
    assert per_woord["pit"]["dubbelzinnig"] is False


class NepBus:
    def __init__(self):
        self.modules = {}
        self.gepubliceerd = []
        self.luisteraars = {}

    def subscribe(self, event, functie, *args, **kwargs):
        self.luisteraars.setdefault(event, []).append(functie)

    def publish(self, event, data=None):
        self.gepubliceerd.append((event, data or {}))
        for functie in self.luisteraars.get(event, []):
            functie(data or {})

    def teksten(self):
        return [d["text"] for e, d in self.gepubliceerd
                if e in ("layer4_response", "chat_response")]

    def leeg(self):
        self.gepubliceerd.clear()


@pytest.fixture
def omgeving(tmp_path, monkeypatch):
    echte_klasse = ConceptStore
    concepts = str(tmp_path / "data" / "concepts.json")
    log = str(tmp_path / "logs" / "concepts.jsonl")
    monkeypatch.setattr(semantic_mod, "ConceptStore", lambda: echte_klasse(concepts, log))
    bus = NepBus()
    sem = SemanticConceptsModule(bus)
    sem.store.concepts.update(_concepten())
    DefinitieVoorstellen(bus, sem=sem)
    Uncertainty(bus, sem)
    bus.leeg()
    return sem, bus


def test_melding_noemt_het_aantal_dubbelzinnige_voorstellen(omgeving):
    sem, bus = omgeving
    bus.publish("intent_definitie_voorstellen", {"aantal": 2})
    tekst = bus.teksten()[0]
    assert "2 voorstellen" in tekst
    assert "nog ongeveer 1" in tekst
    assert "waarvan 1 met een doelwoord dat meerdere betekenissen heeft" in tekst


def test_melding_zonder_dubbelzinnige_rest_noemt_ze_niet(omgeving):
    sem, bus = omgeving
    bus.publish("intent_definitie_voorstellen", {"aantal": 1})
    tekst = bus.teksten()[0]
    assert "nog ongeveer 2" in tekst
    assert "waarvan 1" in tekst        # pit is nog niet aan de beurt


def _nummer_van(bus, woord):
    uncertainty = next(f.__self__ for f in bus.luisteraars["intent_uncertainty_list"])
    return next(n for n, i in enumerate(uncertainty._lijst, 1) if i["word"] == woord)


def test_bevestigen_maakt_een_onbekend_doelwoord_aan(omgeving):
    sem, bus = omgeving
    bus.publish("intent_definitie_voorstellen", {"aantal": 2})
    assert sem.store.get_concept("bouwwerk") is None
    bus.publish("intent_uncertainty_list", {"word": None})
    nummer = _nummer_van(bus, "brug")
    bus.leeg()
    bus.publish("intent_uncertainty_keuze", {"actie": "bevestig", "nummer": nummer})
    assert sem.store.get_concept("bouwwerk") is not None
    tekst = bus.teksten()[-1]
    assert "Bevestigd" in tekst
    assert "'bouwwerk' kende ik nog niet" in tekst
    assert "teach bouwwerk" in tekst


def test_bevestigen_met_bekend_doelwoord_maakt_niets_aan(omgeving):
    sem, bus = omgeving
    bus.publish("intent_definitie_voorstellen", {"aantal": 2})
    bus.publish("intent_uncertainty_list", {"word": None})
    nummer = _nummer_van(bus, "kelder")
    aantal_voor = len(sem.store.concepts)
    bus.leeg()
    bus.publish("intent_uncertainty_keuze", {"actie": "bevestig", "nummer": nummer})
    assert len(sem.store.concepts) == aantal_voor
    assert "kende ik nog niet" not in bus.teksten()[-1]


def test_afwijzen_maakt_geen_doelwoord_aan(omgeving):
    sem, bus = omgeving
    bus.publish("intent_definitie_voorstellen", {"aantal": 2})
    bus.publish("intent_uncertainty_list", {"word": None})
    nummer = _nummer_van(bus, "brug")
    bus.leeg()
    bus.publish("intent_uncertainty_keuze", {"actie": "wijs_af", "nummer": nummer})
    assert sem.store.get_concept("bouwwerk") is None