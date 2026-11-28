# tests/test_trace_toestand.py
#
# Test core/trace_toestand.py en de koppeling in brein_stream.py (punt 79): de TOESTAND van de
# identity-modules (alleen getallen) als kransje streepjes op de pagina.
#
# Uitvoeren: pytest tests/test_trace_toestand.py -v

import json
import time

import pytest

import core.event_bus as eb
from core.event_bus import EventBus
from core.trace_toestand import ToestandBewaker, verzamel_toestand, vlak
from modules.network import brein_stream as bs
from modules.network.brein_stream import BreinStream, maak_toestand_item


@pytest.fixture(autouse=True)
def rustig(tmp_path, monkeypatch):
    monkeypatch.setattr(eb, "_LOGBESTAND", tmp_path / "logs" / "handler_fouten.log")
    monkeypatch.setattr(bs, "load_dotenv", None)
    monkeypatch.setattr(bs, "BATCH_SECONDEN", 0.02)
    leeg = tmp_path / "leeg_project"
    leeg.mkdir()
    monkeypatch.setattr(bs, "PROJECT_ROOT", leeg)


class Gevoel:
    def __init__(self):
        self.state = {
            "current_mood": "positief_speels",          # tekst: mag er NOOIT in
            "intensity": 0.5,
            "affect": {"valence": "positief", "warmte": 0.6, "spanning": 0.3},
            "last_reaction": "warme_glimlach",
            "overstimulation": {"level": 0.0, "last_trigger_timestamp": 1795875196.2, "signs_active": []},
            "dramatic_flair": {"active": False, "level": 0.65},
            "groot": 123456789,
        }


class Karakter:
    def __init__(self):
        self.state = {"current_energy": 0.57, "context_flags": {"is_excited": True}}
        self.traits = {"curiosity": 0.875, "loyalty": 0.91}


class Eigen:
    def brein_toestand(self):
        return {"druk": 0.4, "naam": "geheim", "diep": {"a": 1}}


# ---------- vlak ----------

def test_vlak_houdt_alleen_getallen_en_vlaggen():
    uit = vlak(Gevoel().state)
    assert uit == {"intensity": 0.5, "affect.warmte": 0.6, "affect.spanning": 0.3, "overstimulation.level": 0.0,
                   "dramatic_flair.active": 0.0, "dramatic_flair.level": 0.65}
    assert "geheim" not in json.dumps(uit)


def test_vlak_laat_tekst_tijdstempels_en_grote_getallen_weg():
    uit = vlak({"tekst": "hallo", "tijd_timestamp": 5.0, "groot": 5000, "ok": 0.25, "lijst": [1, 2]})
    assert uit == {"ok": 0.25}


def test_vlak_met_vreemde_invoer_crasht_niet():
    assert vlak(None) == {} and vlak("tekst") == {} and vlak([1, 2]) == {}


def test_vlak_begrenst_het_aantal_waarden():
    uit = vlak({f"k{i}": 0.5 for i in range(500)})
    assert len(uit) <= 80


def test_vlak_stopt_bij_te_diepe_nesting():
    diep = {"a": {"b": {"c": {"d": {"e": 0.5}}}}}
    assert vlak(diep) == {}


# ---------- verzamelen ----------

def test_standaard_identity_modules_worden_gelezen_zonder_hun_code_aan_te_passen():
    bus = EventBus()
    bus.register_module("emotion", Gevoel())
    bus.register_module("personality", Karakter())
    bus.register_module("iets_anders", object())
    uit = verzamel_toestand(bus)
    assert set(uit) == {"emotion", "personality"}
    assert uit["personality"]["trait.curiosity"] == 0.875
    assert uit["personality"]["context_flags.is_excited"] == 1.0
    assert uit["emotion"]["affect.warmte"] == 0.6


def test_module_met_eigen_brein_toestand_doet_vanzelf_mee_maar_alleen_getallen():
    bus = EventBus()
    bus.register_module("nieuw_ding", Eigen())
    uit = verzamel_toestand(bus)
    assert uit == {"nieuw_ding": {"druk": 0.4, "diep.a": 1.0}}


def test_verstopte_module_doet_ook_mee():
    bus = EventBus()
    bus.tracer.sub_modules = {"tone": Eigen()}
    assert "tone" in verzamel_toestand(bus)


def test_een_kapotte_module_stopt_de_rest_niet():
    class Kapot:
        def brein_toestand(self):
            raise RuntimeError("boem")

    bus = EventBus()
    bus.register_module("kapot", Kapot())
    bus.register_module("emotion", Gevoel())
    assert set(verzamel_toestand(bus)) == {"emotion"}


# ---------- bewaker ----------

def test_bewaker_meldt_alleen_wat_veranderd_is():
    bus = EventBus()
    gevoel = Gevoel()
    bus.register_module("emotion", gevoel)
    bus.register_module("personality", Karakter())
    gehoord = []
    w = ToestandBewaker(bus, gehoord.append)
    eerste = w.controleer()
    assert set(eerste) == {"emotion", "personality"}          # de eerste ronde geeft alles
    assert w.controleer() == {}                                # niets veranderd: stil
    gevoel.state["affect"]["warmte"] = 0.9
    veranderd = w.controleer()
    assert set(veranderd) == {"emotion"} and veranderd["emotion"]["affect.warmte"] == 0.9
    assert len(gehoord) == 2


def test_bewaker_thread_start_en_stopt():
    bus = EventBus()
    gevoel = Gevoel()
    bus.register_module("emotion", gevoel)
    gehoord = []
    w = ToestandBewaker(bus, gehoord.append, interval=0.02)
    w.start()
    for _ in range(100):
        if gehoord:
            break
        time.sleep(0.02)
    gevoel.state["intensity"] = 0.9
    for _ in range(100):
        if len(gehoord) > 1:
            break
        time.sleep(0.02)
    w.stop()
    assert len(gehoord) >= 2 and w._thread is None


def test_fout_in_de_luisteraar_stopt_de_bewaker_niet():
    bus = EventBus()
    bus.register_module("emotion", Gevoel())

    def kapot(_):
        raise RuntimeError("boem")

    w = ToestandBewaker(bus, kapot)
    assert "emotion" in w.controleer()


# ---------- stream ----------

def test_toestand_item_heeft_alleen_s_en_st():
    assert maak_toestand_item({"emotion": {"a": 0.1}}) == {"s": "st", "st": {"emotion": {"a": 0.1}}}


def test_stream_stuurt_toestand_zolang_iemand_kijkt_en_een_latere_kijker_krijgt_hem_meteen(tmp_path):
    bus = EventBus()
    gevoel = Gevoel()
    bus.register_module("emotion", gevoel)
    stream = BreinStream(bus, poort=0, token="t", host="127.0.0.1", root=tmp_path,
                         bewaker_interval=0.05, toestand_interval=0.02)
    try:
        assert stream._toestand is None                        # niemand kijkt: niets draait
        eerste = bs._Kijker()
        assert stream._meld_aan(eerste)
        for _ in range(150):
            if any(i["s"] == "st" for i in eerste.haal(0.05)):
                break
        else:
            pytest.fail("geen toestand ontvangen")
        assert stream._toestand_nu["emotion"]["affect.warmte"] == 0.6
        gevoel.state["affect"]["warmte"] = 0.8
        for _ in range(150):
            items = [i for i in eerste.haal(0.05) if i["s"] == "st"]
            if items:
                assert items[0]["st"]["emotion"]["affect.warmte"] == 0.8
                break
        else:
            pytest.fail("verandering niet doorgegeven")
        stream._meld_af(eerste)
        assert stream._toestand is None and stream._toestand_nu == {}
    finally:
        stream.shutdown()


def test_pagina_gebruikt_alleen_tekstnodes_voor_de_toestand():
    pagina = (bs.PAGINA_BESTAND).read_text(encoding="utf-8")
    assert "toestandOntvangen" in pagina and "innerHTML" not in pagina