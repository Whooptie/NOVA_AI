"""Tests voor modules/diagnose/controles_fleur.py (zelftest-controle voor de Fleur-modules).

Alles in tmp_path: er wordt niets van de echte data/ of .gitignore aangeraakt.
Uitvoeren: pytest tests/test_zelftest_fleur.py -v
"""

import json

import pytest

from modules.diagnose import controles_fleur as cf

GOEDE_GITIGNORE = """\
venv/
data/*
!data/concepts.json
logs/
identity/personality/uncertain_signals.jsonl
modules/preferences/sentiment_uncertain.jsonl
"""


class Bus:
    def __init__(self, modules=None):
        self.modules = modules or {}


@pytest.fixture
def root(tmp_path):
    (tmp_path / "modules" / "time").mkdir(parents=True)
    (tmp_path / "modules" / "time" / "cyclus.py").write_text("# x")
    (tmp_path / "modules" / "time" / "fleur_kalender.py").write_text("# x")
    (tmp_path / "data").mkdir()
    (tmp_path / ".gitignore").write_text(GOEDE_GITIGNORE)
    return tmp_path


def schrijf(root, naam, data):
    (root / "data" / naam).write_text(json.dumps(data), encoding="utf-8")


# ----------------------------------------------------------------------
# .gitignore lezen
# ----------------------------------------------------------------------
@pytest.mark.parametrize("regels,pad,verwacht", [
    (["data/*"], "data/cyclus.json", True),
    (["data/*", "!data/concepts.json"], "data/concepts.json", False),
    (["data/*", "!data/cyclus.json"], "data/cyclus.json", False),         # per ongeluk teruggezet
    (["logs/"], "logs/nova.log", True),
    (["*.xlsx"], "data/cyclus.json", False),
    (["identity/personality/uncertain_signals.jsonl"], "identity/personality/uncertain_signals.jsonl", True),
    (["uncertain_signals.jsonl"], "identity/personality/uncertain_signals.jsonl", True),
    ([], "data/cyclus.json", False),
])
def test_genegeerd(regels, pad, verwacht):
    assert cf.genegeerd(regels, pad) is verwacht


# ----------------------------------------------------------------------
# de controle
# ----------------------------------------------------------------------
def test_alles_in_orde(root):
    schrijf(root, "cyclus.json", {"perioden": [{"start": "2026-10-01", "einde": "2026-10-06"},
                                               {"start": "2026-10-29", "einde": None}]})
    schrijf(root, "fleur_kalender.json", {"items": [{"datum": "2026-11-01", "soort": "rug"}]})
    res = cf.check_fleur(Bus({"cyclus": 1, "fleur_kalender": 1}), root)
    fouten, opm, _ = cf.beoordeel_fleur(res, {})
    assert fouten == [] and opm == []
    tekst = cf.rapport_fleur(res)[0]
    assert "2 van 2 modules geladen" in tekst and "2 perioden" in tekst and "1 notering" in tekst
    assert "privébestanden beschermd" in tekst


def test_rapport_bevat_geen_inhoud(root):
    schrijf(root, "fleur_kalender.json", {"items": [{"datum": "2026-11-01", "soort": "geheimewoord"}]})
    res = cf.check_fleur(Bus({"cyclus": 1, "fleur_kalender": 1}), root)
    assert "geheimewoord" not in json.dumps(res) and "geheimewoord" not in cf.rapport_fleur(res)[0]


def test_kapotte_json_is_een_fout(root):
    (root / "data" / "cyclus.json").write_text("{kapot", encoding="utf-8")
    fouten, _, _ = cf.beoordeel_fleur(cf.check_fleur(Bus({"cyclus": 1, "fleur_kalender": 1}), root), {})
    assert any("cyclus.json is niet leesbaar" in f for f in fouten)


def test_slechte_datums_worden_gemeld(root):
    schrijf(root, "cyclus.json", {"perioden": [{"start": "2026-10-29"}, {"start": "2026-10-01"},
                                               {"start": "geen datum"},
                                               {"start": "2026-09-01", "einde": "2026-08-01"}]})
    schrijf(root, "fleur_kalender.json", {"items": [{"datum": "kapot"}, {"datum": "2026-11-01"}]})
    fouten, _, _ = cf.beoordeel_fleur(cf.check_fleur(Bus({"cyclus": 1, "fleur_kalender": 1}), root), {})
    tekst = " ".join(fouten)
    assert "geen geldige datum" in tekst and "niet op volgorde" in tekst and "ongeldig" in tekst


def test_dubbele_starts(root):
    schrijf(root, "cyclus.json", {"perioden": [{"start": "2026-10-01"}, {"start": "2026-10-01"}]})
    fouten, _, _ = cf.beoordeel_fleur(cf.check_fleur(Bus({"cyclus": 1, "fleur_kalender": 1}), root), {})
    assert any("dubbele" in f for f in fouten)


def test_data_in_gitignore_ontbreekt_is_een_fout(root):
    (root / ".gitignore").write_text("venv/\n")
    schrijf(root, "cyclus.json", {"perioden": []})
    res = cf.check_fleur(Bus({"cyclus": 1, "fleur_kalender": 1}), root)
    fouten, _, _ = cf.beoordeel_fleur(res, {})
    assert any("data/cyclus.json" in f and "GitHub" in f for f in fouten)
    assert "data/fleur_kalender.json" in res["niet_beschermd"]


def test_teruggezette_uitzondering_wordt_gezien(root):
    (root / ".gitignore").write_text(GOEDE_GITIGNORE + "!data/fleur_kalender.json\n")
    res = cf.check_fleur(Bus({"cyclus": 1, "fleur_kalender": 1}), root)
    assert res["niet_beschermd"] == ["data/fleur_kalender.json"]


def test_leerlog_niet_beschermd_wordt_gemeld(root):
    (root / ".gitignore").write_text("data/*\nlogs/\n")
    res = cf.check_fleur(Bus({"cyclus": 1, "fleur_kalender": 1}), root)
    assert "identity/personality/uncertain_signals.jsonl" in res["niet_beschermd"]


def test_module_niet_geladen_is_een_opmerking(root):
    res = cf.check_fleur(Bus({"cyclus": 1}), root)
    fouten, opm, _ = cf.beoordeel_fleur(res, {})
    assert fouten == [] and any("fleur_kalender" in o for o in opm)


def test_kale_omgeving_geeft_geen_vals_alarm(tmp_path):
    res = cf.check_fleur(Bus(), tmp_path)
    assert cf.beoordeel_fleur(res, {}) == ([], [], [])
    assert "nog niets" in cf.rapport_fleur(res)[0]


def test_geen_gitignore_maar_wel_data_is_een_opmerking(root):
    (root / ".gitignore").unlink()
    schrijf(root, "cyclus.json", {"perioden": []})
    _, opm, _ = cf.beoordeel_fleur(cf.check_fleur(Bus({"cyclus": 1, "fleur_kalender": 1}), root), {})
    assert any(".gitignore" in o for o in opm)


def test_is_een_hulpbestand_zonder_init_module():
    assert not hasattr(cf, "init_module")


def test_zelftest_kent_de_stap():
    from modules.diagnose import zelftest as z
    assert ("fleur", z._ALLE) in z._STAPPEN
    assert "fleur" in z._VOLGORDE and "fleur" in z._BEOORDELAARS and "fleur" in z._RAPPORTEERDERS