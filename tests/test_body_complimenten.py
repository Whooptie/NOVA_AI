# tests/test_body_complimenten.py
"""Complimenten en verzachters (fase 9): woorden, geen aanwezigheid."""

import pytest

from core import clock
from core.intent_router import IntentRouter

from modules.body import awareness
from modules.body import body_state as bs
from modules.body import body_tekst as tekst


@pytest.fixture(autouse=True)
def _lege_store_cache():
    bs._STORES.clear()
    awareness._STORES.clear()
    yield
    bs._STORES.clear()
    awareness._STORES.clear()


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


def test_compliment_verhoogt_closeness(state):
    s, _, _ = state
    s.on_feedback({"richting": "op", "soort": "compliment"})
    assert s.closeness() > 0


def test_feedback_zet_geen_tweede_waardering(state):
    """microlearning.py zet waardering al op raw_user_message; het lichaam
    mag er geen tweede bovenop zetten."""
    s, bus, _ = state
    s.on_feedback({"richting": "op", "soort": "compliment"})
    assert bus.van("emotion_trigger") == []


def test_compliment_antwoordt_uit_de_complimentlijst(state):
    s, bus, _ = state
    s.on_feedback({"richting": "op", "soort": "compliment"})
    assert bus.van("body_reactie")[-1]["text"] in tekst.COMPLIMENT


def test_feedback_heeft_een_eigen_bron(state):
    s, bus, _ = state
    s.on_feedback({"richting": "op"})
    assert bus.van("body_reactie")[-1]["bron"] == "feedback"


def test_stille_feedback_geeft_geen_bubble(state):
    s, bus, _ = state
    s.on_feedback({"richting": "neer", "stil": True})
    assert bus.van("body_reactie") == []
    assert s.closeness() == 0.0


def test_stille_feedback_verschuift_wel(state):
    s, bus, _ = state
    s.persistent["closeness"] = 0.5
    s.on_feedback({"richting": "neer", "stil": True})
    assert s.closeness() < 0.5


def test_awareness_slaat_feedback_over(tmp_path, monkeypatch):
    monkeypatch.setattr(awareness, "STATE_PAD", tmp_path / "state.json")
    bus = FakeBus()
    a = awareness.Awareness(bus)
    a.on_reactie({"text": "x", "zone": "tepel_links", "bron": "feedback"})
    assert bus.van("body_reactie") == []
    assert a.laatste_keer("tepel_links") is None


def test_awareness_slaat_rem_over(tmp_path, monkeypatch):
    """Een rem is geen nieuwe aanraking; de rem-tak stuurt de vorige zone mee."""
    monkeypatch.setattr(awareness, "STATE_PAD", tmp_path / "state.json")
    bus = FakeBus()
    a = awareness.Awareness(bus)
    a.on_reactie({"text": "x", "zone": "tepel_links"})
    a.on_reactie({"text": "stop", "zone": "tepel_links", "klasse": "rem"})
    assert bus.van("body_reactie") == []


def test_awareness_telt_aanraking_wel(tmp_path, monkeypatch):
    monkeypatch.setattr(awareness, "STATE_PAD", tmp_path / "state.json")
    bus = FakeBus()
    a = awareness.Awareness(bus)
    a.on_reactie({"text": "x", "zone": "tepel_links"})
    assert a.laatste_keer("tepel_links") is not None


@pytest.fixture
def router():
    r = IntentRouter.__new__(IntentRouter)
    r.event_bus = FakeBus()
    r._emit_topic = lambda *a, **kw: None
    r._topic_al_ge_emit = False
    return r


def test_router_compliment(router):
    assert router.detect_lichaam_feedback("ik vind je mooi") is True
    assert router.event_bus.van("intent_lichaam_feedback")[0]["soort"] == "compliment"


def test_router_kort_compliment_met_je(router):
    assert router.detect_lichaam_feedback("je bent knap") is True


def test_router_kale_mooie_dag_is_geen_compliment(router):
    assert router.detect_lichaam_feedback("wat een mooie dag") is False


def test_router_verzachter(router):
    # een verzachter gaat via het lichaam, niet via de losse feedbackdetector
    assert router.detect_lichaam_feedback("iets rustiger") is False
    router.detect_body("iets rustiger")
    assert router.event_bus.van("intent_lichaam_feedback")[0]["richting"] == "neer"


def test_router_harder_blijft_bij_body(router):
    assert router.detect_lichaam_feedback("harder") is False


def test_body_geeft_stille_feedback_door(router):
    assert router.detect_body("iets harder") is True
    feedback = router.event_bus.van("intent_lichaam_feedback")[0]
    assert feedback["stil"] is True
    assert feedback["richting"] == "op"


def test_body_trager_geeft_rem_richting(router):
    assert router.detect_body("trager") is True
    assert router.event_bus.van("intent_lichaam_feedback")[0]["richting"] == "neer"


def test_router_niet_harder_is_negatief(router):
    assert router.detect_lichaam_feedback("niet harder") is False
    router.detect_body("niet harder")
    assert router.event_bus.van("intent_lichaam_feedback")[0]["richting"] == "neer"


def test_body_niet_harder_geeft_een_zachte_stap(router):
    router.detect_body("niet harder")
    assert router.event_bus.van("intent_body")[0]["sterkte"] == 0.25
    assert router.event_bus.van("intent_body")[0]["diepte"] == 0.4


def test_router_niet_mooi_is_negatief(router):
    router.detect_lichaam_feedback("je bent niet mooi")
    assert router.event_bus.van("intent_lichaam_feedback")[0]["richting"] == "neer"


def test_niet_slecht_blijft_positief(router):
    router.detect_lichaam_feedback("niet slecht")
    assert router.event_bus.van("intent_lichaam_feedback")[0]["richting"] == "op"


def test_gewone_harder_blijft_hard(router):
    router.detect_body("harder")
    assert router.event_bus.van("intent_body")[0]["sterkte"] == 0.8


def test_niet_sneller_is_negatief_en_zacht(router):
    router.detect_body("niet sneller")
    feedback = router.event_bus.van("intent_lichaam_feedback")[0]
    assert feedback["richting"] == "neer"
    assert router.event_bus.van("intent_body")[0]["sterkte"] == 0.25


def test_sneller_alleen_is_een_versterker(router):
    router.detect_body("sneller")
    assert router.event_bus.van("intent_body")[0]["sterkte"] == 0.8
    assert router.event_bus.van("intent_lichaam_feedback")[0]["richting"] == "op"


def test_niet_trager_is_een_goedkeuring(router):
    router.detect_body("niet trager")
    feedback = router.event_bus.van("intent_lichaam_feedback")[0]
    assert feedback["richting"] == "op"
    assert router.event_bus.van("intent_body")[0]["sterkte"] == 0.5


def test_niet_zachter_is_een_goedkeuring(router):
    router.detect_body("niet zachter")
    assert router.event_bus.van("intent_lichaam_feedback")[0]["richting"] == "op"


def test_niet_langzamer_is_een_goedkeuring(router):
    router.detect_body("niet langzamer")
    assert router.event_bus.van("intent_lichaam_feedback")[0]["richting"] == "op"


def test_trager_alleen_blijft_negatief_en_zacht(router):
    router.detect_body("trager")
    assert router.event_bus.van("intent_lichaam_feedback")[0]["richting"] == "neer"
    assert router.event_bus.van("intent_body")[0]["sterkte"] == 0.25


def test_niet_meer_doen_blijft_negatief(router):
    assert router.detect_lichaam_feedback("niet meer doen") is True
    assert router.event_bus.van("intent_lichaam_feedback")[0]["richting"] == "neer"


def test_nie_trager_is_ook_een_goedkeuring(router):
    router.detect_body("nie trager")
    assert router.event_bus.van("intent_lichaam_feedback")[0]["richting"] == "op"
    assert router.event_bus.van("intent_body")[0]["sterkte"] == 0.5


def test_iets_rustiger_geeft_een_zachte_stap(router):
    router.detect_body("iets rustiger")
    assert router.event_bus.van("intent_lichaam_feedback")[0]["richting"] == "neer"
    assert router.event_bus.van("intent_body")[0]["sterkte"] == 0.25


def test_niet_rustiger_is_een_goedkeuring(router):
    router.detect_body("niet rustiger")
    assert router.event_bus.van("intent_lichaam_feedback")[0]["richting"] == "op"
    assert router.event_bus.van("intent_body")[0]["sterkte"] == 0.5