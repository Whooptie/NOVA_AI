# tests/test_brein_verbindingen.py
#
# Test de uitbreiding van punt 79: wie roept wie aan (lijnen tussen modules), objecten die in een
# module verstopt zitten (tone_engine, behavior_modifiers) en de json-bestanden (core/trace_bestanden.py).
#
# Uitvoeren: pytest tests/test_brein_verbindingen.py -v

import http.client
import json
import time

import pytest

import core.event_bus as eb
from core.event_bus import EventBus
from core.trace_bestanden import BestandsBewaker, bouw_bestandskaart, scan_bestanden
from core.trace_router import installeer_auto
from core.tracer import Tracer
from modules.network import brein_stream as bs
from modules.network.brein_stream import (
    BreinStream, bouw_topologie, groep_van, maak_bestand_item, maak_record_voor_pagina,
)


@pytest.fixture(autouse=True)
def rustig(tmp_path, monkeypatch):
    monkeypatch.setattr(eb, "_LOGBESTAND", tmp_path / "logs" / "handler_fouten.log")
    monkeypatch.setattr(bs, "load_dotenv", None)
    monkeypatch.setattr(bs, "BATCH_SECONDEN", 0.02)
    leeg = tmp_path / "leeg_project"
    leeg.mkdir()
    monkeypatch.setattr(bs, "PROJECT_ROOT", leeg)


# ----------------------------------------------------------------------
# Tracer: "van"
# ----------------------------------------------------------------------

def test_geneste_aanroep_kent_zijn_aanroeper():
    t = Tracer()
    t.zet(True)
    a = t.begin("emotion")
    b = t.begin("personality")
    c = t.begin("behavior_modifiers")
    t.trace("behavior_modifiers.apply_impulsivity", c)
    t.trace("personality.update_state", b)
    t.trace("emotion.apply_trigger", a)
    van = {r["module"]: r["van"] for r in t.alle_records()}
    assert van == {"behavior_modifiers": "personality", "personality": "emotion", "emotion": None}


def test_los_signaal_uit_een_lus_kent_de_lopende_aanroeper_en_zonder_niets():
    t = Tracer()
    t.zet(True)
    t.trace("lus.tik")                                   # niemand loopt: geen "van"
    start = t.begin("a")
    t.trace("b.werk")                                    # een los signaal tijdens a
    t.trace("a.hoofd", start)
    records = {r["handler"]: r["van"] for r in t.alle_records()}
    assert records["lus.tik"] is None
    assert records["b.werk"] == "a"


def test_bus_handler_weet_wie_het_event_stuurde():
    bus = EventBus()
    bus.tracer.zet(True)

    class Ontvanger:
        def luister(self, data):
            pass

    ontvanger = Ontvanger()
    bus.subscribe("ping", ontvanger.luister)
    start = bus.tracer.begin("zender")                   # een omhulde functie van "zender" publiceert
    bus.publish("ping", {})
    bus.tracer.trace("zender.stuur", start)
    handler = [r for r in bus.tracer.alle_records() if r["soort"] == "handler"][0]
    assert handler["van"] == "zender"


def test_stapel_blijft_in_evenwicht_bij_een_fout():
    t = Tracer()
    t.zet(True)
    start = t.begin("a")
    t.trace("a.kapot", start)
    assert t._stapel() == [] and t._namen() == []


# ----------------------------------------------------------------------
# trace_router: verstopte objecten
# ----------------------------------------------------------------------

class Rekenaar:                                           # lijkt op ToneEngine: zit in een andere module
    def reken(self):
        return 42


class Kern:
    def __init__(self, bus):
        self.event_bus = bus
        self.rekenaar = Rekenaar()
        self.getal = 5

    def start(self):
        return self.rekenaar.reken()


def test_verstopt_object_wordt_omhuld_en_geeft_een_van():
    bus = EventBus()
    kern = Kern(bus)
    res = installeer_auto(bus, {"kern": kern}, prefixen=(__name__.split(".")[0],))
    assert "tests" not in res["verborgen"]
    # de klasse heet in dit bestand "test_brein_verbindingen": dat wordt de naam
    assert "test_brein_verbindingen" in res["verborgen"]
    bus.tracer.zet(True)
    kern.start()
    records = {r["handler"]: r["van"] for r in bus.tracer.alle_records()}
    assert records["test_brein_verbindingen.reken"] == "kern"
    assert "test_brein_verbindingen" in bus.tracer.sub_modules


def test_de_bus_en_de_tracer_zelf_worden_nooit_omhuld():
    bus = EventBus()
    kern = Kern(bus)
    res = installeer_auto(bus, {"kern": kern}, prefixen=("core.", __name__.split(".")[0]))
    assert "event_bus" not in res["verborgen"]
    assert not getattr(bus.publish, "_getraceerd", False)


def test_module_die_alleen_bij_de_bus_geregistreerd_is_doet_mee():
    bus = EventBus()
    alleen_bus = Rekenaar()
    bus.register_module("emotion", alleen_bus)
    res = installeer_auto(bus, {})
    assert res["per_module"].get("emotion") == 1


def test_zonder_prefixen_en_zonder_attributen_geen_crash():
    bus = EventBus()

    class Slots:
        __slots__ = ()

        def werk(self):
            return 1

    res = installeer_auto(bus, {"slots": Slots()}, prefixen=("nergens.",))
    assert res["verborgen"] == []


# ----------------------------------------------------------------------
# Pagina-velden
# ----------------------------------------------------------------------

def test_record_voor_pagina_bevat_van():
    r = {"soort": "trace", "module": "emotion", "pad": "emotion", "handler": "emotion.apply_trigger",
         "event": None, "duur_ms": 1.0, "eigen_ms": 0.5, "keten": 1, "treffer": None, "van": "microlearning"}
    assert maak_record_voor_pagina(r)["v"] == "microlearning"
    r["van"] = None
    assert maak_record_voor_pagina(r)["v"] is None


def test_bestand_item_heeft_alleen_pad_en_aantallen():
    item = maak_bestand_item({"pad": "data/a.json", "nieuw": True, "aantal_minuut": 3, "geheim": "x"})
    assert item == {"s": "b", "b": "data/a.json", "a": 3, "nw": True}


def test_groep_van_kent_identity():
    class X:
        pass
    X.__module__ = "identity.emotion.emotion_engine"
    assert groep_van(X()) == "identity"


# ----------------------------------------------------------------------
# Bestanden
# ----------------------------------------------------------------------

def test_scan_vindt_json_en_jsonl_en_slaat_git_en_cache_over(tmp_path):
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "a.json").write_text("{}")
    (tmp_path / "data" / "log.jsonl").write_text("{}\n")
    (tmp_path / "data" / "notitie.txt").write_text("x")
    (tmp_path / ".git").mkdir()
    (tmp_path / ".git" / "x.json").write_text("{}")
    (tmp_path / "__pycache__").mkdir()
    (tmp_path / "__pycache__" / "y.json").write_text("{}")
    assert sorted(scan_bestanden(tmp_path)) == ["data/a.json", "data/log.jsonl"]


def test_bewaker_eerste_ronde_is_beginpunt_dan_wijziging_nieuw_en_aantal(tmp_path):
    (tmp_path / "a.json").write_text("{}")
    gehoord = []
    klok = [1000.0]
    w = BestandsBewaker(tmp_path, gehoord.append, klok=lambda: klok[0])
    assert w.controleer() == []                          # alleen een beginpunt
    (tmp_path / "a.json").write_text('{"x": 1}')         # andere grootte
    m = w.controleer()
    assert [x["pad"] for x in m] == ["a.json"] and m[0]["nieuw"] is False and m[0]["aantal_minuut"] == 1
    klok[0] += 5
    (tmp_path / "a.json").write_text('{"x": 12345}')
    assert w.controleer()[0]["aantal_minuut"] == 2       # twee veranderingen binnen een minuut
    (tmp_path / "b.json").write_text("{}")               # een nieuw bestand wordt vanzelf opgemerkt
    nieuw = w.controleer()
    assert [x["pad"] for x in nieuw] == ["b.json"] and nieuw[0]["nieuw"] is True
    klok[0] += 120
    (tmp_path / "a.json").write_text('{"x": 1}')
    assert w.controleer()[0]["aantal_minuut"] == 1       # na een minuut telt het oude niet meer mee
    assert len(gehoord) == 4


def test_bewaker_meldt_niets_als_niets_verandert(tmp_path):
    (tmp_path / "a.json").write_text("{}")
    w = BestandsBewaker(tmp_path, lambda m: None)
    w.controleer()
    assert w.controleer() == []


def test_bewaker_leest_nooit_de_inhoud(tmp_path):
    (tmp_path / "geheim.json").write_text('{"wachtwoord": "ZEER-GEHEIM"}')
    w = BestandsBewaker(tmp_path, lambda m: None)
    w.controleer()
    (tmp_path / "geheim.json").write_text('{"wachtwoord": "ZEER-GEHEIM-2"}')
    meldingen = w.controleer()
    assert "GEHEIM" not in json.dumps(meldingen)
    assert set(meldingen[0]) == {"pad", "nieuw", "aantal_minuut"}


def test_een_fout_in_de_luisteraar_stopt_de_bewaker_niet(tmp_path):
    (tmp_path / "a.json").write_text("{}")

    def kapot(m):
        raise RuntimeError("boem")

    w = BestandsBewaker(tmp_path, kapot)
    w.controleer()
    (tmp_path / "a.json").write_text('{"a": 1}')
    assert len(w.controleer()) == 1


def test_bewaker_thread_start_en_stopt(tmp_path):
    (tmp_path / "a.json").write_text("{}")
    gehoord = []
    w = BestandsBewaker(tmp_path, gehoord.append, interval=0.02)
    w.start()
    time.sleep(0.1)
    (tmp_path / "a.json").write_text('{"a": 12}')
    for _ in range(100):
        if gehoord:
            break
        time.sleep(0.02)
    w.stop()
    assert gehoord and gehoord[0]["pad"] == "a.json"
    assert w._thread is None


def test_bestandskaart_koppelt_een_bestand_aan_de_module_die_de_naam_noemt(tmp_path):
    class Emotie:
        pass

    # de klasse moet uit een echt bronbestand komen: gebruik een klasse uit het project
    from identity.emotion.emotion_engine import EmotionEngine
    from identity.expression.tone_engine import ToneEngine

    modules = {"emotion": EmotionEngine.__new__(EmotionEngine), "tone_engine": ToneEngine.__new__(ToneEngine)}
    kaart = bouw_bestandskaart(["identity/emotion/emotion_state.json", "identity/expression/style_profiles.json",
                                "data/onbekend.json"], modules)
    assert kaart["identity/emotion/emotion_state.json"] == ["emotion"]
    assert kaart["identity/expression/style_profiles.json"] == ["tone_engine"]
    assert kaart["data/onbekend.json"] == []


def test_topologie_met_root_bevat_bestanden_en_zonder_root_niet(tmp_path):
    bus = EventBus()
    (tmp_path / "x.json").write_text("{}")
    assert bouw_topologie(bus)["bestanden"] == []
    assert [b["b"] for b in bouw_topologie(bus, tmp_path)["bestanden"]] == ["x.json"]


def test_topologie_bevat_verstopte_objecten():
    bus = EventBus()
    bus.tracer.sub_modules = {"tone_engine": Rekenaar()}
    namen = [m["n"] for m in bouw_topologie(bus)["modules"]]
    assert "tone_engine" in namen


# ----------------------------------------------------------------------
# Stream: bestanden bewaken zolang iemand kijkt
# ----------------------------------------------------------------------

def test_bewaker_draait_alleen_zolang_er_een_kijker_is(tmp_path):
    bus = EventBus()
    stream = BreinStream(bus, poort=0, token="t", host="127.0.0.1", root=tmp_path, bewaker_interval=0.02)
    try:
        assert stream._bewaker is None                   # niemand kijkt: niets draait
        kijker = bs._Kijker()
        assert stream._meld_aan(kijker)
        assert stream._bewaker is not None and stream._bewaker._thread is not None
        for _ in range(100):                             # wacht tot de bewaker zijn beginpunt heeft
            if stream._bewaker._vorige is not None:
                break
            time.sleep(0.02)
        (tmp_path / "n.json").write_text("{}")
        for _ in range(150):
            items = kijker.haal(0.05)
            if any(i["s"] == "b" for i in items):
                break
        else:
            pytest.fail("geen bestandsmelding ontvangen")
        stream._meld_af(kijker)
        assert stream._bewaker is None
    finally:
        stream.shutdown()


# ----------------------------------------------------------------------
# Bandenkaart: modules die elkaar bij naam noemen (basisvorm voor de pagina)
# ----------------------------------------------------------------------

def test_bandenkaart_vindt_modules_die_elkaar_noemen():
    from core.trace_bestanden import bouw_bandenkaart
    from identity.emotion.emotion_engine import EmotionEngine
    from identity.personality.microlearning import MicroLearning
    from identity.personality.personality_engine import PersonalityEngine

    modules = {
        "emotion": EmotionEngine.__new__(EmotionEngine),
        "microlearning": MicroLearning.__new__(MicroLearning),
        "personality": PersonalityEngine.__new__(PersonalityEngine),
    }
    banden = bouw_bandenkaart(modules)
    paren = {(a, b) for a, b, _ in banden}
    # microlearning doet event_bus.modules.get("personality") en .get("emotion")
    assert ("microlearning", "personality") in paren
    assert ("emotion", "microlearning") in paren
    assert all(n > 0 for _, _, n in banden)
    assert all(a < b for a, b, _ in banden)              # een paar staat maar 1x, ongeacht de richting


def test_bandenkaart_zonder_bronbestand_geeft_een_lege_lijst():
    from core.trace_bestanden import bouw_bandenkaart
    assert bouw_bandenkaart({}) == []
    assert bouw_bandenkaart({"x": 5}) == []              # een getal heeft geen broncode: overslaan, geen crash


def test_topologie_bevat_altijd_een_banden_lijst():
    bus = EventBus()
    assert bouw_topologie(bus)["banden"] == []


# ----------------------------------------------------------------------
# Een afgebroken verbinding is normaal en mag geen foutmelding in de console geven
# ----------------------------------------------------------------------

def test_afgebroken_verbinding_geeft_geen_foutmelding(capsys):
    import socket
    import struct

    bus = EventBus()
    stream = BreinStream(bus, poort=0, token="t", host="127.0.0.1")
    try:
        poort = stream._server.server_address[1]
        for _ in range(3):
            s = socket.create_connection(("127.0.0.1", poort), timeout=2)
            s.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))   # sluiten = harde reset
            s.close()
        time.sleep(0.4)
        # de server doet daarna gewoon zijn werk
        c = http.client.HTTPConnection("127.0.0.1", poort, timeout=2)
        c.request("GET", "/")
        assert c.getresponse().status == 200
        c.close()
    finally:
        stream.shutdown()
    uit = capsys.readouterr()
    assert "Traceback" not in uit.err and "ConnectionResetError" not in uit.err


def test_echte_fouten_blijven_wel_zichtbaar(capsys):
    server = bs._StilleServer(("127.0.0.1", 0), bs.BaseHTTPRequestHandler)
    try:
        try:
            raise ValueError("echte fout")
        except ValueError:
            server.handle_error(None, ("127.0.0.1", 1))
    finally:
        server.server_close()
    assert "ValueError" in capsys.readouterr().err


def test_topologie_bevat_functies_die_de_tracer_kan_zien():
    from core.trace_punten import installeer as installeer_punten

    class Weer:
        def check_nu(self):
            return 1

        def on_vraag(self, data):
            return 2

    bus = EventBus()
    weer = Weer()
    bus.register_module("weer", weer)
    bus.subscribe("vraag", weer.on_vraag)
    installeer_punten(bus, {"weer": weer}, {"weer": ["check_nu"]})
    top = bouw_topologie(bus)
    assert "weer.check_nu" in top["functies"]["weer"]
    assert any(n.endswith("Weer.on_vraag") for n in top["functies"]["weer"])
    # de namen zijn code, geen data van Kevin
    assert all(isinstance(n, str) for namen in top["functies"].values() for n in namen)


def test_topologie_functies_zonder_eigen_attributen_crasht_niet():
    class Slots:
        __slots__ = ()

    bus = EventBus()
    bus.register_module("slots", Slots())
    assert bouw_topologie(bus)["functies"] == {}


def test_bestand_zonder_naamtreffer_gaat_naar_module_in_dezelfde_map(tmp_path):
    from core.trace_bestanden import bouw_bestandskaart

    (tmp_path / "identity" / "personality").mkdir(parents=True)
    bron = tmp_path / "identity" / "personality" / "personality_engine.py"
    bron.write_text("x = 1\n")
    ander = tmp_path / "modules"
    ander.mkdir()
    (ander / "weer.py").write_text("y = 2\n")

    class Mod:
        pass

    import sys
    import types
    for naam, pad in (("personality_mod", bron), ("weer_mod", ander / "weer.py")):
        m = types.ModuleType(naam)
        m.__file__ = str(pad)
        sys.modules[naam] = m
    A = type("A", (), {"__module__": "personality_mod"})
    B = type("B", (), {"__module__": "weer_mod"})
    kaart = bouw_bestandskaart(["identity/personality/training_log.jsonl", "tests/benchmark/x.json"],
                               {"personality": A(), "weer": B()})
    assert kaart["identity/personality/training_log.jsonl"] == ["personality"]
    assert kaart["tests/benchmark/x.json"] == []          # geen module in die map: blijft los


def test_buren_in_map_zonder_modules_geeft_leeg(tmp_path):
    from core.trace_bestanden import _buren_in_map
    assert _buren_in_map("data/x.json", {}) == []
    assert _buren_in_map("x.json", {}) == []


def test_backups_horen_bij_memory_ook_zonder_naamtreffer():
    from core.trace_bestanden import bouw_bestandskaart
    kaart = bouw_bestandskaart(["data/backups/interactions_20261128.jsonl", "data/andere/x.json"],
                               {"memory": object(), "weer": object()})
    assert kaart["data/backups/interactions_20261128.jsonl"] == ["memory"]
    assert kaart["data/andere/x.json"] == []


def test_vaste_regel_zonder_die_module_doet_niets():
    from core.trace_bestanden import _vaste_eigenaar
    assert _vaste_eigenaar("data/backups/x.json", {"weer": object()}) is None