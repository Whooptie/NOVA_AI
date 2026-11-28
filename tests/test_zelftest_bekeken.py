# tests/test_zelftest_bekeken.py
# De zelftest laat de breinpagina zien welke bestanden hij leest en welke modules hij vergelijkt (punt 79).

import json

from core.event_bus import EventBus
from modules.diagnose.zelftest import Zelftest, check_data
from modules.network.brein_stream import BreinStream, _Kijker


def test_tracer_bekeken_alleen_als_hij_aan_staat():
    bus = EventBus()
    gezien = []
    bus.tracer.voeg_bekeken_toe(lambda soort, naam: gezien.append((soort, naam)))
    bus.tracer.bekeken("bestand", "data/a.json")
    assert gezien == []
    bus.tracer.zet(True)
    bus.tracer.bekeken("module", "weather")
    assert gezien == [("module", "weather")]


def test_tracer_bekeken_foute_luisteraar_stoort_niet():
    bus = EventBus()
    bus.tracer.zet(True)
    gezien = []
    bus.tracer.voeg_bekeken_toe(lambda s, n: 1 / 0)
    bus.tracer.voeg_bekeken_toe(lambda s, n: gezien.append(n))
    bus.tracer.bekeken("module", "x")
    assert gezien == ["x"]


def test_check_data_meldt_elk_gelezen_bestand(tmp_path):
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "a.json").write_text(json.dumps({"a": 1}))
    (tmp_path / "data" / "b.json").write_text("{kapot")
    gelezen = []
    res = check_data(tmp_path, bij_bestand=lambda p: gelezen.append(p.name))
    assert gelezen == ["a.json"]                       # alleen wat echt gelezen werd
    assert res["json_gecontroleerd"] == 1 and len(res["json_stuk"]) == 1


def test_check_data_werkt_zonder_callback(tmp_path):
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "a.json").write_text("{}")
    assert check_data(tmp_path)["json_gecontroleerd"] == 1


def _zelftest(tmp_path):
    bus = EventBus()
    zt = Zelftest(bus, project_root=tmp_path, historie_pad=tmp_path / "h.json", logbestand=tmp_path / "l.log")
    return bus, zt


def test_stap_data_geeft_pad_vanaf_projectmap(tmp_path):
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "a.json").write_text("{}")
    bus, zt = _zelftest(tmp_path)
    gezien = []
    bus.tracer.voeg_bekeken_toe(lambda s, n: gezien.append((s, n)))
    bus.tracer.zet(True)
    zt._stap_data()
    assert gezien == [("bestand", "data/a.json")]


def test_stap_data_met_tracer_uit_meldt_niets(tmp_path):
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "a.json").write_text("{}")
    bus, zt = _zelftest(tmp_path)
    gezien = []
    bus.tracer.voeg_bekeken_toe(lambda s, n: gezien.append(n))
    zt._stap_data()
    assert gezien == []


def test_stap_modules_meldt_elke_geladen_module(tmp_path):
    bus, zt = _zelftest(tmp_path)
    bus.modules = {"weather": object(), "chat": object()}
    gezien = []
    bus.tracer.voeg_bekeken_toe(lambda s, n: gezien.append((s, n)))
    bus.tracer.zet(True)
    zt._stap_modules()
    assert sorted(gezien) == [("module", "chat"), ("module", "weather")]


def test_brein_stream_zet_bekeken_om_naar_items_voor_de_pagina(tmp_path):
    stream = BreinStream(EventBus(), poort=0, token="t", start=False)
    kijker = _Kijker()
    stream._kijkers.append(kijker)
    stream._op_bekeken("module", "weather")
    stream._op_bekeken("bestand", "data/a.json")
    stream._op_bekeken("onzin", "x")
    items = list(kijker.wachtrij)
    assert items[0] == {"s": "mb", "v": "weather"}
    assert items[1]["s"] == "b" and items[1]["b"] == "data/a.json"
    assert len(items) == 2