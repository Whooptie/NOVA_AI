# tests/test_woorden_importeren.py
"""
Tests voor tools/woorden_importeren.py (punt 85 a, 12 december 2026): een eenmalig
script dat kandidaat-woorden uit de bestaande definities en voorbeeldzinnen in de
teller van woord_kandidaten.py zet, met een strengere test dan de gewone filter.

Alles draait op tijdelijke bestanden (tmp_path); je echte data wordt nooit aangeraakt.
"""
import hashlib
import importlib.util
import json
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "tools" / "woorden_importeren.py"
_spec = importlib.util.spec_from_file_location("woorden_importeren_onder_test", SCRIPT)
wi = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(wi)


def _lemma(woord):
    """Klein nep-woordenboek, zodat de tests niet van simplemma's versie afhangen."""
    return {
        "groeit": "groeien", "kreeg": "krijgen", "ontstaat": "ontstaan",
        "grote": "groot", "kleine": "klein", "borden": "bord",
        "veranderen": "veranderen", "regen": "regen", "keuken": "keuken",
    }.get(woord, woord)


# ---------------------------------------------------------------- na een lidwoord
@pytest.mark.parametrize("tekst, verwacht", [
    ("Een dorp ligt aan de kust.", {"dorp", "kust"}),
    ("Het glas staat op de tafel.", {"glas", "tafel"}),
    ("Een grote hond blaft.", {"hond"}),               # bijvoeglijk woord met -e wordt overgeslagen
    ("Hij groeit snel.", set()),                        # geen lidwoord
    ("", set()),
    (None, set()),
])
def test_woorden_na_lidwoord(tekst, verwacht):
    assert wi.woorden_na_lidwoord(tekst) == verwacht


# ---------------------------------------------------------------- werkwoorden
@pytest.mark.parametrize("woord", ["groeit", "kreeg", "ontstaat", "veranderen"])
def test_werkwoorden_worden_herkend(woord):
    assert wi.is_werkwoordsvorm(woord, _lemma)


@pytest.mark.parametrize("woord", ["dorp", "borden", "regen", "keuken", "glas"])
def test_zelfstandige_naamwoorden_zijn_geen_werkwoord(woord):
    # "borden" wordt teruggebracht tot "bord" (een meervoud), "regen" en "keuken" zijn te kort
    assert not wi.is_werkwoordsvorm(woord, _lemma)


# ---------------------------------------------------------------- bijvoeglijke woorden
def test_bijvoeglijke_stammen():
    stammen = wi.bijvoeglijke_stammen({"grote", "kleine", "hond", "dorp"}, _lemma)
    assert stammen == {"groot", "klein"}


# ---------------------------------------------------------------- selectie
def _kand(n):
    return {"teksten": [f"tekst {i}" for i in range(n)], "voorbeeld": "x", "eerste": 1.0}


def test_kies_houdt_alleen_woorden_die_aan_alles_voldoen():
    kandidaten = {
        "dorp": _kand(4),          # goed
        "eenmalig": _kand(1),      # te weinig teksten
        "kust": _kand(4),          # staat niet vaak na een lidwoord
        "deel": _kand(4),          # vaag
        "groot": _kand(4),         # bijvoeglijk
        "groeit": _kand(4),        # werkwoord
    }
    na = {"dorp": 3, "eenmalig": 1, "kust": 1, "deel": 4, "groot": 4, "groeit": 4}
    gekozen = wi.kies(kandidaten, na, {"groot"}, _lemma)
    assert list(gekozen) == ["dorp"]


def test_kies_vraagt_ook_een_aandeel():
    # 2 van 10 teksten na een lidwoord is te weinig (minder dan de helft)
    assert wi.kies({"x": _kand(10)}, {"x": 2}, set(), _lemma) == {}
    assert list(wi.kies({"x": _kand(4)}, {"x": 2}, set(), _lemma)) == ["x"]


# ---------------------------------------------------------------- schrijven
def test_schrijf_maakt_een_nieuw_bestand(tmp_path):
    pad = tmp_path / "wk.json"
    nieuw, samen, over = wi.schrijf({"dorp": _kand(3)}, str(pad))
    assert (nieuw, samen, over) == (1, 0, 0)
    data = json.loads(pad.read_text(encoding="utf-8"))
    assert data["kandidaten"]["dorp"]["teksten"] == ["tekst 0", "tekst 1", "tekst 2"]
    assert data["afgewezen"] == []


def test_schrijf_voegt_samen_en_slaat_afgewezen_over(tmp_path):
    pad = tmp_path / "wk.json"
    pad.write_text(json.dumps({
        "kandidaten": {"dorp": {"teksten": ["tekst 0", "oud"], "voorbeeld": "v", "eerste": 5.0}},
        "afgewezen": ["kust"],
    }), encoding="utf-8")
    nieuw, samen, over = wi.schrijf({"dorp": _kand(2), "kust": _kand(3), "glas": _kand(2)}, str(pad))
    assert (nieuw, samen, over) == (1, 1, 1)
    data = json.loads(pad.read_text(encoding="utf-8"))
    assert data["kandidaten"]["dorp"]["teksten"] == ["tekst 0", "oud", "tekst 1"]
    assert "kust" not in data["kandidaten"]
    assert "glas" in data["kandidaten"]
    assert data["afgewezen"] == ["kust"]


def test_schrijf_met_kapot_bestand_begint_opnieuw(tmp_path):
    pad = tmp_path / "wk.json"
    pad.write_text("{kapot", encoding="utf-8")
    nieuw, _, _ = wi.schrijf({"dorp": _kand(2)}, str(pad))
    assert nieuw == 1
    assert "dorp" in json.loads(pad.read_text(encoding="utf-8"))["kandidaten"]


# ---------------------------------------------------------------- van begin tot eind
def _sense(woord, definitie, voorbeelden=()):
    return {"sense_id": f"{woord}#1", "definition": definitie, "pos": "noun",
            "examples": list(voorbeelden), "relations": [], "source": "user",
            "confidence": 1.0, "status": "confirmed", "audit_log": []}


def test_bereken_vindt_het_woord_en_raakt_het_origineel_niet_aan(tmp_path):
    concepts = {
        "pot": {"senses": [_sense("pot", "een houder met een deksel voor het dorp",
                                  ["Het dorp koopt een pot."])], "metadata": {}, "audit_log": []},
        "vaas": {"senses": [_sense("vaas", "een houder voor bloemen in het dorp",
                                   ["De vaas staat in een dorp."])], "metadata": {}, "audit_log": []},
        "mand": {"senses": [_sense("mand", "unknown")], "metadata": {}, "audit_log": []},
    }
    pad = tmp_path / "concepts.json"
    pad.write_text(json.dumps(concepts), encoding="utf-8")
    voor = hashlib.md5(pad.read_bytes()).hexdigest()

    gekozen, n_teksten, n_gewoon = wi.bereken(str(pad))

    assert hashlib.md5(pad.read_bytes()).hexdigest() == voor     # het origineel is onaangeroerd
    assert n_teksten == 4                                        # 2 definities + 2 voorbeelden; "unknown" telt niet
    assert "dorp" in gekozen
    assert len(gekozen["dorp"]["teksten"]) >= 2