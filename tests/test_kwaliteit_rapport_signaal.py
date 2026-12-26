# tests/test_kwaliteit_rapport_signaal.py
"""
Tests voor de lijst "betekenissen zonder signaalwoorden" in
tools/kwaliteit_rapport.py. Het script LEEST alleen; alles draait op
een tijdelijk concepts.json-bestand (tmp_path).
"""
import importlib.util
import json
import os

import pytest

PAD = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "tools", "kwaliteit_rapport.py",
)


@pytest.fixture(scope="module")
def rapport():
    spec = importlib.util.spec_from_file_location("kwaliteit_rapport", PAD)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _sense(sid, definitie="een betekenis", signaal=None, status="confirmed"):
    sense = {"sense_id": sid, "definition": definitie, "examples": ["zin"],
             "relations": [], "status": status}
    if signaal is not None:
        sense["signaalwoorden"] = signaal
    return sense


def test_woord_met_een_betekenis_telt_niet(rapport):
    data = {"hond": {"senses": [_sense("hond#1")]}}
    assert rapport.analyseer(data)["meerdere_zonder_signaal"] == []


def test_meerduidig_woord_zonder_signaalwoorden_telt_per_betekenis(rapport):
    data = {"bank": {"senses": [_sense("bank#1"), _sense("bank#2")]}}
    assert rapport.analyseer(data)["meerdere_zonder_signaal"] == [
        ("bank", "bank#1"), ("bank", "bank#2"),
    ]


def test_betekenis_met_signaalwoorden_telt_niet(rapport):
    data = {"bank": {"senses": [
        _sense("bank#1", signaal=["geld"]),
        _sense("bank#2"),
    ]}}
    assert rapport.analyseer(data)["meerdere_zonder_signaal"] == [("bank", "bank#2")]


def test_lege_lijst_telt_als_ontbrekend(rapport):
    data = {"bank": {"senses": [
        _sense("bank#1", signaal=[]),
        _sense("bank#2", signaal=["zitten"]),
    ]}}
    assert rapport.analyseer(data)["meerdere_zonder_signaal"] == [("bank", "bank#1")]


def test_afgewezen_betekenis_telt_niet_mee(rapport):
    data = {"bank": {"senses": [
        _sense("bank#1"),
        _sense("bank#2", status="rejected"),
    ]}}
    # Er blijft maar één actieve betekenis over: niets te kiezen.
    assert rapport.analyseer(data)["meerdere_zonder_signaal"] == []


def test_betekenis_zonder_echte_definitie_telt_niet_mee(rapport):
    data = {"bank": {"senses": [
        _sense("bank#1"),
        _sense("bank#2", definitie="unknown"),
    ]}}
    assert rapport.analyseer(data)["meerdere_zonder_signaal"] == []


def test_alleen_signaal_toont_de_lijst(rapport, tmp_path, capsys):
    pad = tmp_path / "concepts.json"
    pad.write_text(json.dumps(
        {"bank": {"senses": [_sense("bank#1"), _sense("bank#2")]}}
    ), encoding="utf-8")
    import sys
    oud = sys.argv
    sys.argv = ["kwaliteit_rapport.py", "--bestand", str(pad), "--alleen", "signaal"]
    try:
        assert rapport.main() == 0
    finally:
        sys.argv = oud
    uit = capsys.readouterr().out
    assert "zonder signaalwoorden: 2" in uit
    assert "bank / bank#1" in uit
    assert "bank / bank#2" in uit