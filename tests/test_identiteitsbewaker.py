"""De bewaker moet nul valse meldingen geven op de echte data."""

import json

from modules.body import identiteitsbewaker as bw


def test_echte_data_is_schoon():
    resultaat = bw.controleer()
    assert not bw.heeft_bevindingen(resultaat), resultaat


def test_zone_in_de_map_zonder_code(tmp_path):
    pad = tmp_path / "map.json"
    pad.write_text(json.dumps({"nodes": {"rug": {}, "bestaat_niet": {}}}), encoding="utf-8")
    regels = bw.controleer_zones(pad)
    assert any("bestaat_niet" in r and "router kent ze niet" in r for r in regels)


def test_zone_in_de_code_zonder_map(tmp_path):
    pad = tmp_path / "map.json"
    pad.write_text(json.dumps({"nodes": {}}), encoding="utf-8")
    regels = bw.controleer_zones(pad)
    assert any("niet in de map" in r for r in regels)


def test_ontbrekende_map(tmp_path):
    regels = bw.controleer_zones(tmp_path / "weg.json")
    assert regels and "ontbreekt" in regels[0]


def test_echo_trigger_zonder_regel(tmp_path):
    pad = tmp_path / "regels.json"
    pad.write_text(json.dumps({"mood_shifts": {}}), encoding="utf-8")
    regels = bw.controleer_echo(pad)
    assert len(regels) == len(bw.body_module.ECHO)