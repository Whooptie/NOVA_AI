# tests/test_doelbetekenis_vullen.py
"""
Punt 65, laatste stap (26 december 2026): het veld "target_sense_id" wordt gevuld
  1. door de relatie-flow in de chat ("welke betekenis van toren?" -> je keuze wordt bewaard),
  2. automatisch bij elke nieuwe relatie met een doelwoord met precies 1 betekenis,
  3. eenmalig bij bestaande relaties met core/doelbetekenis.py en tools/doelbetekenis_vullen.py.
"""
import copy
import importlib.util
import json
import os

import pytest

import core.semantic as semantic_mod
from core.doelbetekenis import vul_doelbetekenissen
from core.semantic import ConceptStore, SemanticConceptsModule


def _rel(rel_type, doel, status="confirmed", doel_sense=None):
    rel = {"type": rel_type, "target": doel, "confidence": 1.0, "source": "user",
           "status": status}
    if doel_sense:
        rel["target_sense_id"] = doel_sense
    return rel


def _sense(sid, definitie, relaties=None, status="confirmed"):
    return {"sense_id": sid, "definition": definitie, "pos": "noun",
            "relations": relaties or [], "status": status}


def _concepten():
    return {
        "toren": {"metadata": {}, "senses": [
            _sense("toren#1", "een hoog gebouw"),
            _sense("toren#2", "een schaakstuk")]},
        "gebouw": {"metadata": {}, "senses": [_sense("gebouw#1", "een bouwwerk met een dak")]},
        "leeg": {"metadata": {}, "senses": [_sense("leeg#1", "unknown")]},
        "oud": {"metadata": {}, "senses": [
            _sense("oud#1", "niet nieuw", status="rejected"),
            _sense("oud#2", "al lang geleden")]},
        "kerk": {"metadata": {}, "senses": [_sense("kerk#1", "een gebouw voor de eredienst", [
            _rel("is_a", "gebouw"),                       # eenduidig: wordt gevuld
            _rel("related_to", "toren"),                  # dubbelzinnig: blijft leeg
            _rel("related_to", "bestaatniet"),            # onbekend doel
            _rel("related_to", "leeg"),                   # doel zonder betekenis
            _rel("related_to", "oud"),                    # 1 echte (andere afgewezen): gevuld
            _rel("part_of", "gebouw", status="rejected"), # afgewezen: telt niet
            _rel("is_a", "gebouw", doel_sense="gebouw#1"),  # heeft het al
        ])]},
        "oude kerk": {"metadata": {}, "senses": [_sense("oude kerk#1", "een kerk", [
            _rel("is_a", "gebouw")], status="rejected")]},
    }


# ---------- de pure functie ----------

def test_vul_doelbetekenissen_telt_en_vult():
    concepten = _concepten()
    uitkomst = vul_doelbetekenissen(concepten)
    assert uitkomst["totaal"] == 6
    assert uitkomst["al_gevuld"] == 1
    assert uitkomst["gevuld"] == 2
    assert uitkomst["doel_onbekend"] == 1
    assert uitkomst["doel_zonder_betekenis"] == 1
    assert [d["doel"] for d in uitkomst["dubbelzinnig"]] == ["toren"]
    assert uitkomst["dubbelzinnig"][0]["opties"] == ["toren#1", "toren#2"]
    relaties = {(r["type"], r["target"]): r for r in concepten["kerk"]["senses"][0]["relations"]}
    assert relaties[("is_a", "gebouw")].get("target_sense_id") == "gebouw#1"
    assert relaties[("related_to", "oud")]["target_sense_id"] == "oud#2"
    assert "target_sense_id" not in relaties[("related_to", "toren")]


def test_proefrun_verandert_niets():
    concepten = _concepten()
    voor = copy.deepcopy(concepten)
    uitkomst = vul_doelbetekenissen(concepten, toepassen=False)
    assert uitkomst["gevuld"] == 2
    assert concepten == voor


def test_relatie_op_afgewezen_betekenis_blijft_ongemoeid():
    concepten = _concepten()
    vul_doelbetekenissen(concepten)
    assert "target_sense_id" not in concepten["oude kerk"]["senses"][0]["relations"][0]


def test_tweede_run_vult_niets_meer():
    concepten = _concepten()
    vul_doelbetekenissen(concepten)
    assert vul_doelbetekenissen(concepten)["gevuld"] == 0


# ---------- nieuwe relaties ----------

@pytest.fixture
def sem(tmp_path, monkeypatch):
    echte_klasse = ConceptStore
    concepts = str(tmp_path / "data" / "concepts.json")
    log = str(tmp_path / "logs" / "concepts.jsonl")
    monkeypatch.setattr(semantic_mod, "ConceptStore", lambda: echte_klasse(concepts, log))

    class Bus:
        modules = {}
        def __init__(self): self.berichten = []
        def subscribe(self, *a, **k): pass
        def publish(self, event, data=None): self.berichten.append((event, data or {}))

    bus = Bus()
    module = SemanticConceptsModule(bus)
    module.store.concepts.update(_concepten())
    module.bus = bus
    return module


def _relatie(sem, woord, sense_id, doel):
    sense = next(s for s in sem.store.concepts[woord]["senses"] if s["sense_id"] == sense_id)
    return next(r for r in sense["relations"] if r["target"] == doel)


def test_enige_betekenis(sem):
    assert sem.store.enige_betekenis("gebouw") == "gebouw#1"
    assert sem.store.enige_betekenis("oud") == "oud#2"
    assert sem.store.enige_betekenis("toren") is None      # 2 betekenissen
    assert sem.store.enige_betekenis("leeg") is None       # nog geen echte betekenis
    assert sem.store.enige_betekenis("bestaatniet") is None


def test_add_relation_vult_eenduidig_doelwoord_zelf_in(sem):
    sem.store.concepts["school"] = {"metadata": {}, "senses": [_sense("school#1", "een plek om te leren")]}
    assert sem.add_relation("school", "is_a", "gebouw", sense_id="school#1")
    assert _relatie(sem, "school", "school#1", "gebouw")["target_sense_id"] == "gebouw#1"


def test_add_relation_laat_dubbelzinnig_doelwoord_leeg(sem):
    sem.store.concepts["school"] = {"metadata": {}, "senses": [_sense("school#1", "een plek om te leren")]}
    assert sem.add_relation("school", "related_to", "toren", sense_id="school#1")
    assert "target_sense_id" not in _relatie(sem, "school", "school#1", "toren")


def test_expliciete_keuze_wint_van_het_automatisch_invullen(sem):
    sem.store.concepts["school"] = {"metadata": {}, "senses": [_sense("school#1", "een plek om te leren")]}
    sem.add_relation("school", "related_to", "toren", sense_id="school#1", target_sense_id="toren#2")
    assert _relatie(sem, "school", "school#1", "toren")["target_sense_id"] == "toren#2"


def test_add_auto_relation_vult_eenduidig_doelwoord_in(sem):
    sem.store.concepts["school"] = {"metadata": {}, "senses": [_sense("school#1", "een plek om te leren")]}
    sense = sem.store.concepts["school"]["senses"][0]
    rel = {"type": "is_a", "target": "gebouw", "confidence": 0.5,
           "source": "auto_extract", "status": "unverified"}
    assert sem.store.add_auto_relation("school", sense, rel)
    assert rel["target_sense_id"] == "gebouw#1"


def test_add_auto_relation_laat_dubbelzinnig_doelwoord_leeg(sem):
    sem.store.concepts["school"] = {"metadata": {}, "senses": [_sense("school#1", "een plek om te leren")]}
    sense = sem.store.concepts["school"]["senses"][0]
    rel = {"type": "related_to", "target": "toren", "confidence": 0.5,
           "source": "auto_extract", "status": "unverified"}
    assert sem.store.add_auto_relation("school", sense, rel)
    assert "target_sense_id" not in rel


# ---------- de relatie-flow in de chat ----------

def _flow_ja(sem, subject, rel_type, obj, keuze=None):
    flow = sem.flow_engine
    flow.start_relation_flow(subject, rel_type, obj)
    if flow.pending_relation and flow.pending_relation.get("state") == "sense_choice_object":
        flow.handle_sense_choice(str(keuze))
    flow.handle_confirm("ja")


def test_flow_bewaart_de_gekozen_betekenis_van_het_doelwoord(sem):
    sem.store.concepts["pion"] = {"metadata": {}, "senses": [_sense("pion#1", "een schaakstuk")]}
    _flow_ja(sem, "pion", "related_to", "toren", keuze=2)
    assert _relatie(sem, "pion", "pion#1", "toren")["target_sense_id"] == "toren#2"


def test_flow_bewaart_ook_een_eenduidig_doelwoord(sem):
    sem.store.concepts["school"] = {"metadata": {}, "senses": [_sense("school#1", "een plek om te leren")]}
    _flow_ja(sem, "school", "is_a", "gebouw")
    assert _relatie(sem, "school", "school#1", "gebouw")["target_sense_id"] == "gebouw#1"


def test_flow_met_nieuw_doelwoord_zonder_echte_betekenis_laat_veld_weg(sem):
    sem.store.concepts["school"] = {"metadata": {}, "senses": [_sense("school#1", "een plek om te leren")]}
    _flow_ja(sem, "school", "related_to", "leeg")
    assert "target_sense_id" not in _relatie(sem, "school", "school#1", "leeg")


def test_flow_met_nummer_achter_doelwoord_bewaart_die_betekenis(sem):
    sem.store.concepts["pion"] = {"metadata": {}, "senses": [_sense("pion#1", "een schaakstuk")]}
    flow = sem.flow_engine
    flow.start_relation_flow("pion", "related_to", "toren", object_nr="2")
    flow.handle_confirm("ja")
    assert _relatie(sem, "pion", "pion#1", "toren")["target_sense_id"] == "toren#2"


# ---------- het script ----------

def _laad_script():
    pad = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                       "tools", "doelbetekenis_vullen.py")
    spec = importlib.util.spec_from_file_location("doelbetekenis_vullen", pad)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_script_proefrun_schrijft_niets(tmp_path, capsys, monkeypatch):
    bestand = tmp_path / "concepts.json"
    bestand.write_text(json.dumps(_concepten()), encoding="utf-8")
    voor = bestand.read_text(encoding="utf-8")
    script = _laad_script()
    monkeypatch.setattr("sys.argv", ["x", "--bestand", str(bestand)])
    assert script.main() == 0
    assert bestand.read_text(encoding="utf-8") == voor
    assert "Proefrun" in capsys.readouterr().out
    assert not (tmp_path / "concepts.json.voor_doelbetekenis").exists()


def test_script_schrijf_vult_maakt_reservekopie(tmp_path, capsys, monkeypatch):
    bestand = tmp_path / "concepts.json"
    bestand.write_text(json.dumps(_concepten()), encoding="utf-8")
    origineel = bestand.read_text(encoding="utf-8")
    script = _laad_script()
    monkeypatch.setattr("sys.argv", ["x", "--bestand", str(bestand), "--schrijf",
                                      "--toon-dubbelzinnig"])
    assert script.main() == 0
    uit = capsys.readouterr().out
    assert "kerk [kerk#1] -related_to-> toren: toren#1, toren#2" in uit
    nieuw = json.loads(bestand.read_text(encoding="utf-8"))
    relaties = {(r["type"], r["target"]): r for r in nieuw["kerk"]["senses"][0]["relations"]}
    assert relaties[("is_a", "gebouw")]["target_sense_id"] == "gebouw#1"
    assert (tmp_path / "concepts.json.voor_doelbetekenis").read_text(encoding="utf-8") == origineel
    assert not [p for p in os.listdir(tmp_path) if ".tmp" in p]   # geen tijdelijk bestand over