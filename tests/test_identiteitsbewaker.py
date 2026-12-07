"""De bewaker moet nul valse meldingen geven op de echte data.

`test_echte_data_is_schoon` leest `data/body_map.json` en
`identity/emotion/emotion_rules.json`. Die staan lokaal en niet in de publieke repo, dus
die ene test zegt enkel iets op een echte installatie; de rest werkt met tijdelijke
bestanden.
"""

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


def test_lijst_in_plaats_van_object_is_een_nette_melding(tmp_path):
    pad = tmp_path / "map.json"
    pad.write_text("[]", encoding="utf-8")
    regels = bw.controleer_zones(pad)
    assert len(regels) == 1
    assert "geen object" in regels[0]


def test_nodes_die_geen_object_is_telt_als_lege_kaart(tmp_path):
    pad = tmp_path / "map.json"
    pad.write_text('{"nodes": ["bekken"]}', encoding="utf-8")
    regels = bw.controleer_zones(pad)
    assert regels and all("bestaat in de code maar niet in de map" in r for r in regels)


def test_regels_als_lijst_geeft_een_nette_melding(tmp_path):
    pad = tmp_path / "regels.json"
    pad.write_text("[]", encoding="utf-8")
    regels = bw.controleer_echo(pad)
    assert len(regels) == 1
    assert "geen object" in regels[0]