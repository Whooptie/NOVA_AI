# tests/test_publicatie.py
# De breinpagina ziet welke module een event op de bus zet (punt 79): alleen de naam van het event, nooit de inhoud.

import threading

import core.event_bus as eb
from core.event_bus import EventBus
from modules.network.brein_stream import BreinStream, _Kijker


def _bus(tmp_path, monkeypatch):
    monkeypatch.setattr(eb, "_LOGBESTAND", tmp_path / "logs" / "handler_fouten.log")
    return EventBus()


def test_publish_meldt_afzender_en_event(tmp_path, monkeypatch):
    bus = _bus(tmp_path, monkeypatch)
    gezien = []
    bus.tracer.voeg_publicatie_toe(lambda van, ev, k: gezien.append((van, ev, k)))
    bus.tracer.zet(True)
    bus.publish("test_event", {"geheim": "mag niet getoond"})
    assert len(gezien) == 1
    van, ev, keten = gezien[0]
    assert ev == "test_event" and van == "test_publicatie" and keten is None
    assert "geheim" not in repr(gezien)


def test_geen_melding_als_de_tracer_uit_staat(tmp_path, monkeypatch):
    bus = _bus(tmp_path, monkeypatch)
    gezien = []
    bus.tracer.voeg_publicatie_toe(lambda van, ev, k: gezien.append(ev))
    bus.publish("test_event", {})
    assert gezien == []


def test_publish_vanuit_een_andere_thread_vindt_toch_de_afzender(tmp_path, monkeypatch):
    bus = _bus(tmp_path, monkeypatch)
    gezien = []
    bus.tracer.voeg_publicatie_toe(lambda van, ev, k: gezien.append(van))
    bus.tracer.zet(True)
    t = threading.Thread(target=lambda: bus.publish("uit_thread", {}))
    t.start()
    t.join()
    assert gezien == ["test_publicatie"]


def test_publish_binnen_een_antwoord_krijgt_de_keten(tmp_path, monkeypatch):
    bus = _bus(tmp_path, monkeypatch)
    gezien = []
    bus.tracer.voeg_publicatie_toe(lambda van, ev, k: gezien.append((ev, k)))
    bus.tracer.zet(True)
    bus.subscribe("chat_message", lambda data: bus.publish("antwoord_event", {}))
    bus.publish("chat_message", {"text": "hoi"})
    assert gezien[0] == ("chat_message", None)           # de keten begint pas na deze melding
    assert gezien[1][0] == "antwoord_event" and gezien[1][1] is not None


def test_foute_luisteraar_stoort_publish_niet(tmp_path, monkeypatch):
    bus = _bus(tmp_path, monkeypatch)
    ontvangen = []
    bus.subscribe("x", lambda data: ontvangen.append(data))
    bus.tracer.voeg_publicatie_toe(lambda van, ev, k: 1 / 0)
    bus.tracer.zet(True)
    bus.publish("x", {"a": 1})
    assert ontvangen == [{"a": 1}]                       # het bericht kwam toch aan


def test_verwijderen_van_luisteraar(tmp_path, monkeypatch):
    bus = _bus(tmp_path, monkeypatch)
    gezien = []

    def f(van, ev, k):
        gezien.append(ev)

    bus.tracer.voeg_publicatie_toe(f)
    bus.tracer.zet(True)
    bus.tracer.verwijder_publicatie(f)
    bus.publish("x", {})
    assert gezien == []


def test_brein_stream_zet_publicatie_om_naar_item_zonder_inhoud(tmp_path, monkeypatch):
    bus = _bus(tmp_path, monkeypatch)
    stream = BreinStream(bus, poort=0, token="t", start=False)
    kijker = _Kijker()
    stream._kijkers.append(kijker)
    stream._op_publicatie("client_bridge", "activity_detected", None)
    stream._op_publicatie(None, "onbekend", None)        # zonder afzender: niets
    items = list(kijker.wachtrij)
    assert items == [{"s": "p", "m": "client_bridge", "ev": "activity_detected", "k": None}]


def test_brein_stream_remt_hetzelfde_event_af(tmp_path, monkeypatch):
    bus = _bus(tmp_path, monkeypatch)
    stream = BreinStream(bus, poort=0, token="t", start=False)
    kijker = _Kijker()
    stream._kijkers.append(kijker)
    for _ in range(5):
        stream._op_publicatie("a", "snel_event", None)
    assert len(kijker.wachtrij) == 1


def test_client_bridge_meldt_binnenkomend_bericht_aan_tracer(tmp_path, monkeypatch):
    from modules.network.client_bridge import ClientBridge
    bus = _bus(tmp_path, monkeypatch)
    gezien = []
    bus.tracer.voeg_bekeken_toe(lambda soort, naam: gezien.append((soort, naam)))
    bridge = ClientBridge.__new__(ClientBridge)
    bridge.event_bus = bus
    bus.tracer.zet(False)
    bridge._meld_binnengekomen("focus_status")
    assert gezien == []                                   # tracer uit: niets
    bus.tracer.zet(True)
    bridge._meld_binnengekomen("focus_status")
    bridge._meld_binnengekomen(None)
    assert gezien == [("module", "client_bridge")]