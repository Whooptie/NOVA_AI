# tests/test_body_closeness.py
"""Closeness (fase 9): alleen op expliciete woorden, nooit op aanwezigheid."""

import pytest

from core import clock
from core.intent_router import IntentRouter

from modules.body import body_state as bs
from modules.body import body_tekst as tekst


@pytest.fixture(autouse=True)
def _lege_store_cache():
    bs._STORES.clear()
    yield
    bs._STORES.clear()


class NepCtx:
    def can_interrupt(self):
        return True


class FakeBus:
    def __init__(self):
        self.events = []
        self.modules = {}

    def subscribe(self, *_a, **_k):
        pass

    def publish(self, event, data=None):
        self.events.append((event, data))

    def van(self, naam):
        return [d for n, d in self.events if n == naam]


@pytest.fixture
def state(tmp_path, monkeypatch):
    fake = clock.FakeClock(100_000.0)
    clock.set_provider(fake)
    monkeypatch.setattr(bs, "STATE_PAD", tmp_path / "state.json")
    monkeypatch.setattr(bs, "MAP_PAD", tmp_path / "map.json")
    monkeypatch.setattr(bs, "APPEARANCE_PAD", tmp_path / "app.json")
    (tmp_path / "map.json").write_text(
        '{"nodes": {"tepel_links": {"gevoeligheid": 0.9, "comfort_zone": 0.45}}}',
        encoding="utf-8",
    )
    (tmp_path / "app.json").write_text("{}", encoding="utf-8")
    bus = FakeBus()
    s = bs.BodyState(bus)
    yield s, bus, fake
    clock.reset()


def test_closeness_begint_op_nul(state):
    s, _, _ = state
    assert s.closeness() == 0.0


def test_positief_woord_verhoogt(state):
    s, _, _ = state
    s.on_feedback({"richting": "op"})
    assert s.closeness() > 0


def test_negatief_woord_verlaagt(state):
    s, _, _ = state
    s.persistent["closeness"] = 0.5
    s.on_feedback({"richting": "neer"})
    assert s.closeness() < 0.5


def test_zakt_niet_onder_nul(state):
    s, _, _ = state
    s.on_feedback({"richting": "neer"})
    assert s.closeness() == 0.0


def test_blijft_onder_een(state):
    s, _, _ = state
    for _ in range(100):
        s.on_feedback({"richting": "op"})
    assert s.closeness() <= bs.CLOSENESS_CAP
    assert s.closeness() > 0.99


def test_stijging_wordt_trager(state):
    s, _, _ = state
    s.on_feedback({"richting": "op"})
    eerste = s.closeness()
    s.on_feedback({"richting": "op"})
    assert s.closeness() - eerste < eerste


def test_feedback_geeft_een_zin(state):
    s, bus, _ = state
    s.on_feedback({"richting": "op"})
    assert bus.van("body_reactie")[-1]["text"] in tekst.FEEDBACK_OP


def test_negatieve_feedback_gebruikt_de_andere_lijst(state):
    s, bus, _ = state
    s.on_feedback({"richting": "neer"})
    assert bus.van("body_reactie")[-1]["text"] in tekst.FEEDBACK_NEER


def test_feedback_herhaalt_niet(state):
    s, bus, _ = state
    for _ in range(10):
        s.on_feedback({"richting": "op"})
    zinnen = [d["text"] for d in bus.van("body_reactie")]
    for a, b in zip(zinnen, zinnen[1:]):
        assert a != b


def test_closeness_zakt_met_de_tijd(state):
    s, _, fake = state
    s.persistent["closeness"] = 0.5
    s.persistent["laatste_event_ts"] = clock.now()
    fake.advance(600)
    s._decay()
    assert s.closeness() < 0.5


def test_closeness_staat_in_de_snapshot(state):
    s, _, _ = state
    s.persistent["closeness"] = 0.4
    assert s.snapshot()["closeness"] == pytest.approx(0.4)


def test_hoge_closeness_verlaagt_de_spraakdrempel(state):
    s, _, _ = state
    laag = s.spraak_drempel(0.85, 0.2)
    s.persistent["closeness"] = 1.0
    assert s.spraak_drempel(0.85, 0.2) < laag


def test_closeness_rekt_de_initiatiefband_op(state):
    s, bus, _ = state
    bus.modules = {"context_manager": NepCtx()}
    s.persistent["telling"]["tepel_links"] = 2
    s.persistent["nieuwsgierigheid"]["tepel_links"] = 0.6
    assert s._initiatief_mag("tepel_links", 0.78) is False
    s.persistent["closeness"] = 1.0
    assert s._initiatief_mag("tepel_links", 0.78) is True


class NepBus:
    def __init__(self):
        self.events = []
        self.modules = {}

    def subscribe(self, naam, fn):
        pass

    def publish(self, naam, data=None):
        self.events.append((naam, data))

    def van(self, naam):
        return [d for n, d in self.events if n == naam]


@pytest.fixture
def router():
    r = IntentRouter.__new__(IntentRouter)
    r.event_bus = NepBus()
    r._emit_topic = lambda *a, **kw: None
    return r


def test_router_positief(router):
    assert router.detect_lichaam_feedback("dat vond ik fijn") is True
    assert router.event_bus.van("intent_lichaam_feedback")[0]["richting"] == "op"


def test_router_negatief(router):
    assert router.detect_lichaam_feedback("laat maar") is True
    assert router.event_bus.van("intent_lichaam_feedback")[0]["richting"] == "neer"


def test_router_aanraking_blijft_bij_body(router):
    assert router.detect_lichaam_feedback("raak mijn rug aan") is False


def test_router_intensiteit_blijft_bij_body(router):
    assert router.detect_lichaam_feedback("iets harder") is False


def test_router_gewone_zin(router):
    assert router.detect_lichaam_feedback("hoe laat is het") is False


def test_feedback_staat_direct_na_body():
    r = IntentRouter.__new__(IntentRouter)
    onderwerpen = [naam for naam, _ in r._build_intent_tabel_deel1()]
    assert onderwerpen.index("lichaam_feedback") == onderwerpen.index("body") + 1