# tests/test_doelbetekenis.py
"""
Punt 65 (26 december 2026): een relatie onthoudt welke betekenis van het doelwoord
bedoeld is (optioneel veld "target_sense_id", bv. "ruimte#1").

- add_relation() en confirm_relation() slaan het veld op als het meegegeven wordt.
- 'definities lezen' vult het veld meteen in als het doelwoord maar 1 betekenis heeft.
- 'bevestig N' vraagt welke betekenis als het doelwoord er meerdere heeft;
  'bevestig N met 1' bewaart de keuze.
- Oude relaties zonder het veld blijven werken.
"""
import pytest

import core.semantic as semantic_mod
from core.definitie_is_a import verzamel_voorstellen
from core.intent_router import IntentRouter
from core.semantic import ConceptStore, SemanticConceptsModule
from modules.knowledge.definitie_voorstellen import DefinitieVoorstellen
from modules.knowledge.uncertainty import Uncertainty


def _sense(sid, definitie, pos="noun", relaties=None, status="confirmed"):
    return {"sense_id": sid, "definition": definitie, "pos": pos,
            "relations": relaties or [], "status": status}


def _concepten():
    concepten = _ruwe_concepten()
    for record in concepten.values():
        record["metadata"] = {}
    return concepten


def _ruwe_concepten():
    return {
        "ruimte": {"senses": [_sense("ruimte#1", "de plek waar iets in past"),
                              _sense("ruimte#2", "het gebied buiten de aarde")]},
        "gebouw": {"senses": [_sense("gebouw#1", "een bouwwerk met muren en een dak")]},
        "kelder": {"senses": [_sense("kelder#1", "Een kelder is een ruimte onder de grond onder een huis.")]},
        "school": {"senses": [_sense("school#1", "Een school is een gebouw waar kinderen les krijgen.")]},
    }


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


def _relatie(sem, woord, sense_id, doel):
    sense = next(s for s in sem.store.concepts[woord]["senses"] if s["sense_id"] == sense_id)
    return next(r for r in sense["relations"] if r["target"] == doel)


def _nummer_van(bus, woord):
    uncertainty = next(f.__self__ for f in bus.luisteraars["intent_uncertainty_list"])
    return next(n for n, i in enumerate(uncertainty._lijst, 1) if i["word"] == woord)


# ---------- opslaan ----------

def test_add_relation_bewaart_target_sense_id(omgeving):
    sem, bus = omgeving
    assert sem.add_relation("kelder", "is_a", "ruimte", sense_id="kelder#1",
                            target_sense_id="ruimte#1")
    assert _relatie(sem, "kelder", "kelder#1", "ruimte")["target_sense_id"] == "ruimte#1"


def test_add_relation_zonder_target_sense_id_laat_veld_weg(omgeving):
    sem, bus = omgeving
    assert sem.add_relation("kelder", "is_a", "ruimte", sense_id="kelder#1")
    assert "target_sense_id" not in _relatie(sem, "kelder", "kelder#1", "ruimte")


def test_confirm_relation_kan_target_sense_id_zetten(omgeving):
    sem, bus = omgeving
    sem.add_relation("kelder", "is_a", "ruimte", sense_id="kelder#1", source="auto_extract")
    sem.confirm_relation("kelder", "kelder#1", "is_a", "ruimte", target_sense_id="ruimte#2")
    rel = _relatie(sem, "kelder", "kelder#1", "ruimte")
    assert rel["status"] == "confirmed" and rel["target_sense_id"] == "ruimte#2"


def test_confirm_relation_zonder_veld_werkt_als_vroeger(omgeving):
    sem, bus = omgeving
    sem.add_relation("kelder", "is_a", "ruimte", sense_id="kelder#1", source="auto_extract")
    assert sem.confirm_relation("kelder", "kelder#1", "is_a", "ruimte")
    assert "target_sense_id" not in _relatie(sem, "kelder", "kelder#1", "ruimte")


# ---------- voorstellen ----------

def test_voorstel_met_eenduidig_doelwoord_krijgt_doel_sense_id():
    per_woord = {v["woord"]: v for v in verzamel_voorstellen(_concepten())}
    assert per_woord["school"]["doel_sense_id"] == "gebouw#1"
    assert per_woord["kelder"]["doel_sense_id"] is None   # ruimte heeft 2 betekenissen


def test_definities_lezen_zet_target_sense_id_bij_eenduidig_doelwoord(omgeving):
    sem, bus = omgeving
    bus.publish("intent_definitie_voorstellen", {"aantal": 5})
    assert _relatie(sem, "school", "school#1", "gebouw")["target_sense_id"] == "gebouw#1"
    assert "target_sense_id" not in _relatie(sem, "kelder", "kelder#1", "ruimte")


# ---------- bevestigen ----------

def _lijst_en_nummer(bus, woord):
    bus.publish("intent_uncertainty_list", {"word": None})
    return _nummer_van(bus, woord)


def test_lijst_markeert_doelwoord_met_meerdere_betekenissen(omgeving):
    sem, bus = omgeving
    bus.publish("intent_definitie_voorstellen", {"aantal": 5})
    bus.leeg()
    bus.publish("intent_uncertainty_list", {"word": None})
    tekst = bus.teksten()[-1]
    assert "kelder is een ruimte*" in tekst
    assert "school is een gebouw*" not in tekst
    assert "bevestig 3 met 1" in tekst


def test_bevestigen_zonder_keuze_vraagt_welke_betekenis(omgeving):
    sem, bus = omgeving
    bus.publish("intent_definitie_voorstellen", {"aantal": 5})
    nummer = _lijst_en_nummer(bus, "kelder")
    bus.leeg()
    bus.publish("intent_uncertainty_keuze", {"actie": "bevestig", "nummer": nummer})
    tekst = bus.teksten()[-1]
    assert "meer dan één betekenis" in tekst
    assert "1. de plek waar iets in past" in tekst
    assert "2. het gebied buiten de aarde" in tekst
    assert f"bevestig {nummer} met 1" in tekst
    # nog niets bevestigd
    assert _relatie(sem, "kelder", "kelder#1", "ruimte")["status"] == "unverified"


def test_bevestigen_met_keuze_bewaart_de_betekenis(omgeving):
    sem, bus = omgeving
    bus.publish("intent_definitie_voorstellen", {"aantal": 5})
    nummer = _lijst_en_nummer(bus, "kelder")
    bus.leeg()
    bus.publish("intent_uncertainty_keuze",
                {"actie": "bevestig", "nummer": nummer, "doel_nummer": 1})
    rel = _relatie(sem, "kelder", "kelder#1", "ruimte")
    assert rel["status"] == "confirmed"
    assert rel["target_sense_id"] == "ruimte#1"
    assert "Bedoeld: ruimte = de plek waar iets in past" in bus.teksten()[-1]


def test_bevestigen_met_ongeldig_keuzenummer_doet_niets(omgeving):
    sem, bus = omgeving
    bus.publish("intent_definitie_voorstellen", {"aantal": 5})
    nummer = _lijst_en_nummer(bus, "kelder")
    bus.leeg()
    bus.publish("intent_uncertainty_keuze",
                {"actie": "bevestig", "nummer": nummer, "doel_nummer": 5})
    assert "kies een nummer van 1 t/m 2" in bus.teksten()[-1]
    assert _relatie(sem, "kelder", "kelder#1", "ruimte")["status"] == "unverified"


def test_bevestigen_bij_eenduidig_doelwoord_vraagt_niets(omgeving):
    sem, bus = omgeving
    bus.publish("intent_definitie_voorstellen", {"aantal": 5})
    nummer = _lijst_en_nummer(bus, "school")
    bus.leeg()
    bus.publish("intent_uncertainty_keuze", {"actie": "bevestig", "nummer": nummer})
    rel = _relatie(sem, "school", "school#1", "gebouw")
    assert rel["status"] == "confirmed" and rel["target_sense_id"] == "gebouw#1"
    assert "meer dan één betekenis" not in bus.teksten()[-1]


def test_afwijzen_vraagt_nooit_om_een_betekenis(omgeving):
    sem, bus = omgeving
    bus.publish("intent_definitie_voorstellen", {"aantal": 5})
    nummer = _lijst_en_nummer(bus, "kelder")
    bus.leeg()
    bus.publish("intent_uncertainty_keuze", {"actie": "wijs_af", "nummer": nummer})
    assert "Afgewezen" in bus.teksten()[-1]


def test_oude_relatie_zonder_veld_met_meerdere_betekenissen_vraagt_ook(omgeving):
    sem, bus = omgeving
    sem.add_relation("kelder", "is_a", "ruimte", sense_id="kelder#1", source="auto_extract")
    nummer = _lijst_en_nummer(bus, "kelder")
    bus.leeg()
    bus.publish("intent_uncertainty_keuze", {"actie": "bevestig", "nummer": nummer})
    assert "meer dan één betekenis" in bus.teksten()[-1]


# ---------- router ----------

@pytest.mark.parametrize("zin,verwacht", [
    ("bevestig 3", {"actie": "bevestig", "nummer": 3}),
    ("bevestig 3 met 1", {"actie": "bevestig", "nummer": 3, "doel_nummer": 1}),
    ("bevestig nummer 12 met betekenis 2", {"actie": "bevestig", "nummer": 12, "doel_nummer": 2}),
    ("wijs af 4", {"actie": "wijs_af", "nummer": 4}),
])
def test_router_herkent_bevestig_met_keuze(zin, verwacht):
    router = IntentRouter.__new__(IntentRouter)
    router.event_bus = NepBus()
    assert router.detect_uncertainty_keuze(zin) is True
    gekregen = [d for e, d in router.event_bus.gepubliceerd if e == "intent_uncertainty_keuze"]
    assert gekregen == [verwacht]