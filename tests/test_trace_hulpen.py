# tests/test_trace_hulpen.py
#
# Test core/trace_hulpen.py (punt 79): hulpbestanden zonder eigen module krijgen toch een bolletje.
#
# Uitvoeren: pytest tests/test_trace_hulpen.py -v

import importlib.util
import sys

import pytest

import core.event_bus as eb
from core.event_bus import EventBus
from core.trace_hulpen import installeer
from modules.network.brein_stream import bouw_topologie


@pytest.fixture(autouse=True)
def log_in_tmp(tmp_path, monkeypatch):
    monkeypatch.setattr(eb, "_LOGBESTAND", tmp_path / "logs" / "handler_fouten.log")


def _maak_bestand(tmp_path, monkeypatch, stam, tekst, groep="modules.demo"):
    pad = tmp_path / f"{stam}.py"
    pad.write_text(tekst, encoding="utf-8")
    naam = f"{groep}.{stam}"
    spec = importlib.util.spec_from_file_location(naam, pad)
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, naam, module)
    spec.loader.exec_module(module)
    return module


def _records(bus):
    gezien = []
    bus.tracer.voeg_toe(lambda r: gezien.append(r))
    bus.tracer.zet(True)
    return gezien


def test_losse_functie_wordt_omhuld_en_meldt_zich(tmp_path, monkeypatch):
    m = _maak_bestand(tmp_path, monkeypatch, "hulp_a", "def rekenen(x):\n    return x * 2\n\ndef _intern():\n    return 1\n")
    bus = EventBus()
    r = installeer(bus, tmp_path)
    assert r["bestanden"] == ["hulp_a"] and r["omhuld"] == 1
    gezien = _records(bus)
    assert m.rekenen(4) == 8                                   # uitkomst ongewijzigd
    assert getattr(m.rekenen, "_getraceerd", False)
    assert not getattr(m._intern, "_getraceerd", False)        # een gewone privé-functie blijft ongemoeid
    assert any(str(x.get("handler", "")).endswith("hulp_a.rekenen") for x in gezien)
    assert "hulp_a" in bus.tracer.sub_modules


def test_staat_de_tracer_uit_dan_gebeurt_er_niets_extra(tmp_path, monkeypatch):
    m = _maak_bestand(tmp_path, monkeypatch, "hulp_b", "def werk():\n    return 'ok'\n")
    bus = EventBus()
    installeer(bus, tmp_path)
    gezien = []
    bus.tracer.voeg_toe(lambda r: gezien.append(r))
    assert m.werk() == "ok" and gezien == []


def test_fouten_gaan_ongewijzigd_door(tmp_path, monkeypatch):
    m = _maak_bestand(tmp_path, monkeypatch, "hulp_c", "def stuk():\n    raise ValueError('kapot')\n")
    bus = EventBus()
    installeer(bus, tmp_path)
    bus.tracer.zet(True)
    with pytest.raises(ValueError, match="kapot"):
        m.stuk()


def test_from_import_in_een_ander_bestand_krijgt_de_omhulde_versie(tmp_path, monkeypatch):
    m = _maak_bestand(tmp_path, monkeypatch, "hulp_d", "def delen(x):\n    return x / 2\n")
    ander = _maak_bestand(tmp_path, monkeypatch, "gebruiker_d", "from modules.demo.hulp_d import delen\n")
    bus = EventBus()
    installeer(bus, tmp_path)
    assert ander.delen is m.delen and getattr(ander.delen, "_getraceerd", False)


def test_klassen_blijven_ongemoeid(tmp_path, monkeypatch):
    m = _maak_bestand(tmp_path, monkeypatch, "hulp_e", "class Dingen:\n    def doe(self):\n        return 5\n\ndef los():\n    return 1\n")
    bus = EventBus()
    r = installeer(bus, tmp_path)
    assert not getattr(m.Dingen.doe, "_getraceerd", False)       # een klasse wordt niet omhuld
    assert m.Dingen().doe() == 5 and r["omhuld"] == 1            # alleen de losse functie

def test_beslisfunctie_krijgt_een_treffer(tmp_path, monkeypatch):
    m = _maak_bestand(tmp_path, monkeypatch, "hulp_f", "def _kies(x):\n    return 'ja' if x else None\n")
    bus = EventBus()
    installeer(bus, tmp_path)
    gezien = _records(bus)
    m._kies(1); m._kies(0)
    treffers = [x.get("treffer") for x in gezien if str(x.get("handler", "")).endswith("hulp_f._kies")]
    assert treffers == [True, False]


def test_bestand_dat_al_een_bolletje_heeft_wordt_overgeslagen(tmp_path, monkeypatch):
    _maak_bestand(tmp_path, monkeypatch, "hulp_g", "class G:\n    def x(self):\n        return 1\n")
    bus = EventBus()
    bus.register_module("g_module", sys.modules["modules.demo.hulp_g"].G())     # de klasse zit al in een geregistreerde module
    assert installeer(bus, tmp_path)["bestanden"] == []


def test_het_meetsysteem_zelf_en_generators_blijven_buiten_beeld(tmp_path, monkeypatch):
    _maak_bestand(tmp_path, monkeypatch, "trace_iets", "def a():\n    return 1\n")
    m = _maak_bestand(tmp_path, monkeypatch, "hulp_h", "def lijst():\n    yield 1\n")
    bus = EventBus()
    r = installeer(bus, tmp_path)
    assert r["bestanden"] == [] and not getattr(m.lijst, "_getraceerd", False)


def test_tweede_keer_installeren_omhult_niets_dubbel(tmp_path, monkeypatch):
    m = _maak_bestand(tmp_path, monkeypatch, "hulp_i", "def een():\n    return 1\n")
    bus = EventBus()
    installeer(bus, tmp_path)
    eerste = m.een
    r2 = installeer(bus, tmp_path)
    assert m.een is eerste and r2["omhuld"] == 0


def test_bestand_buiten_het_project_wordt_genegeerd(tmp_path, monkeypatch):
    _maak_bestand(tmp_path, monkeypatch, "hulp_j", "def een():\n    return 1\n")
    bus = EventBus()
    assert installeer(bus, tmp_path / "ergens_anders")["bestanden"] == []


def test_pagina_krijgt_een_bolletje_met_groep_en_functies(tmp_path, monkeypatch):
    _maak_bestand(tmp_path, monkeypatch, "hulp_k", "def a():\n    return 1\ndef b():\n    return 2\n", groep="modules.weer.sub")
    bus = EventBus()
    installeer(bus, tmp_path)
    t = bouw_topologie(bus)
    mod = [m for m in t["modules"] if m["n"] == "hulp_k"]
    assert mod and mod[0]["g"] == "weer" and mod[0]["a"] == "hulp_k"
    assert sorted(t["functies"]["hulp_k"]) == ["hulp_k.a", "hulp_k.b"]