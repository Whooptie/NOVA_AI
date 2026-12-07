# tests/test_verhaal.py
"""Verhaal: alleen getagde gebeurtenissen, één afsluiting per daggrens."""

import json

import pytest

from core import clock
from core.intent_router import IntentRouter

from modules.body import body_state as bs
from modules.body import verhaal as vh
from modules.body import verhaal_tekst as tekst


@pytest.fixture(autouse=True)
def _lege_store_cache():
    bs._STORES.clear()
    vh._STORES.clear()
    yield
    bs._STORES.clear()
    vh._STORES.clear()


class NepCtx:
    def __init__(self, mag=True):
        self.mag = mag

    def can_interrupt(self):
        return self.mag


class StubStore:
    """State die al op schijf stond, zonder de echte store te gebruiken."""

    def __init__(self, state):
        self._state = state
        self.touches = 0

    def registreer(self, naam, default):
        self._state.setdefault(naam, default)

    def get(self, naam):
        return self._state[naam]

    def touch(self, naam):
        self.touches += 1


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
def verhaal(tmp_path, monkeypatch):
    fake = clock.FakeClock(100_000.0)
    clock.set_provider(fake)
    # de herhaling zwijgt tussen 21 en 9 uur; begin de testklok binnen het venster
    while not (vh.HERHALING_STIL[0] <= clock.lokaal_uur(clock.now()) < vh.HERHALING_STIL[1]):
        fake.advance(3600)
    monkeypatch.setattr(vh, "STATE_PAD", tmp_path / "state.json")
    monkeypatch.setattr(vh, "VERHAAL_PAD", tmp_path / "verhaal.jsonl")
    bus = FakeBus()
    v = vh.Verhaal(bus)
    yield v, bus, fake
    clock.reset()


def _regels(v):
    return v.laatste(100)


def test_geen_tag_geen_regel(verhaal):
    v, _, _ = verhaal
    v.on_reactie({"klasse": "rem"})
    v.on_reactie({"klasse": "feedback", "bron": "feedback"})
    v.on_reactie({"klasse": "awareness"})
    assert _regels(v) == []


def test_climax_geeft_een_regel(verhaal):
    v, _, _ = verhaal
    v.on_reactie({"klasse": "climax", "zone": "clitoris"})
    regels = _regels(v)
    assert len(regels) == 1
    assert regels[0]["tag"] == "climax"
    assert regels[0]["zone"] == ["clitoris"]


def test_dagcap_en_teller(verhaal):
    v, _, _ = verhaal
    for _ in range(vh.DAG_CAP + 3):
        v.on_reactie({"klasse": "climax", "zone": "clitoris"})
    assert len(_regels(v)) == vh.DAG_CAP
    assert v.vandaag()["overgeslagen"] == 3


def _events(bus, naam):
    if hasattr(bus, "van"):
        return bus.van(naam)
    return [d for n, d in bus.events if n == naam]


def test_rem_geeft_geen_herinnering(verhaal):
    v, bus, _ = verhaal
    for _ in range(3):
        v.on_reactie({"klasse": "climax"})
    v.on_aanraking({"rem": True})
    assert _events(bus, "verhaal_herinnering") == []


def test_rem_sluit_de_dag_wel_af(verhaal):
    v, _, fake = verhaal
    for _ in range(2):
        v.on_reactie({"klasse": "climax"})
    fake.advance(86400)
    v.on_aanraking({"rem": True})
    assert [r["tag"] for r in _regels(v)].count("dag") == 1


def test_mislukte_afsluiting_wordt_opnieuw_geprobeerd(verhaal, tmp_path, monkeypatch):
    v, _, fake = verhaal
    for _ in range(2):
        v.on_reactie({"klasse": "climax"})
    gisteren = v._state["laatste_dag"]
    fake.advance(86400)

    monkeypatch.setattr(vh, "VERHAAL_PAD", tmp_path / "nergens" / "verhaal.jsonl")
    v.on_aanraking({})
    assert v._state["laatste_dag"] == gisteren

    monkeypatch.setattr(vh, "VERHAAL_PAD", tmp_path / "verhaal.jsonl")
    v.on_aanraking({})
    assert [r["tag"] for r in _regels(v)].count("dag") == 1


def test_afsluiting_is_idempotent(verhaal):
    v, _, fake = verhaal
    for _ in range(2):
        v.on_reactie({"klasse": "climax"})
    gisteren = v._state["laatste_dag"]
    fake.advance(86400)
    v.on_aanraking({})
    # crash vóór het opslaan: de state denkt nog dat de dag open is
    v._state["laatste_dag"] = gisteren
    v.on_aanraking({})
    assert [r["tag"] for r in _regels(v)].count("dag") == 1


def test_tweede_afsluiting_overleeft_een_herstart(verhaal):
    """De crash valt tussen het schrijven en het opslaan: na een herstart
    denkt de state nog dat de dag open is, terwijl de regel er al staat."""
    import copy

    v, _, fake = verhaal
    for _ in range(2):
        v.on_reactie({"klasse": "climax"})
    gisteren = v._state["laatste_dag"]
    fake.advance(86400)
    v.on_aanraking({})
    assert [r["tag"] for r in _regels(v)].count("dag") == 1

    state = {"verhaal": copy.deepcopy(v._state)}
    state["verhaal"]["laatste_dag"] = gisteren
    v2 = vh.Verhaal(FakeBus(), store=StubStore(state))
    v2.on_aanraking({})
    assert [r["tag"] for r in _regels(v2)].count("dag") == 1


def test_kleding_alleen_bij_uit(verhaal):
    v, _, _ = verhaal
    v.on_kleding({"items": {"hoodie": "aan"}})
    assert _regels(v) == []
    v.on_kleding({"items": {"hoodie": "uit"}})
    regel = _regels(v)[0]
    assert regel["tag"] == "kleding"
    assert regel["wat"] == "kleding: hoodie"
    assert regel["betrokken"] == ["hoodie"]
    v.on_kleding({"stand": {"hoodie": "uit"}})
    assert len(_regels(v)) == 1


def test_eerste_aanraking_van_de_dag_sluit_af(verhaal):
    v, _, fake = verhaal
    v.on_reactie({"klasse": "climax", "zone": "clitoris"})
    v.on_reactie({"klasse": "aftercare"})
    fake.advance(86400)
    v.on_aanraking({})
    assert _regels(v)[-1]["tag"] == "dag"


def test_afsluiting_maar_een_keer_per_dag(verhaal):
    v, _, fake = verhaal
    v.on_reactie({"klasse": "climax"})
    v.on_reactie({"klasse": "aftercare"})
    fake.advance(86400)
    v.on_aanraking({})
    v.on_aanraking({})
    v.on_aanraking({})
    assert [r["tag"] for r in _regels(v)].count("dag") == 1


def test_een_regel_is_geen_afsluiting_waard(verhaal):
    v, _, fake = verhaal
    v.on_reactie({"klasse": "climax"})
    fake.advance(86400)
    v.on_aanraking({})
    assert "dag" not in [r["tag"] for r in _regels(v)]


def test_afsluiting_noemt_de_delen(verhaal):
    v, _, fake = verhaal
    v.on_reactie({"klasse": "climax"})
    v.on_reactie({"klasse": "climax"})
    fake.advance(86400)
    v.on_aanraking({})
    assert "2 keer climax" in _regels(v)[-1]["wat"]


def test_herhaling_bij_drie_keer(verhaal):
    v, bus, _ = verhaal
    bus.modules["context_manager"] = NepCtx()
    for _ in range(3):
        v.on_reactie({"klasse": "grens"})
    assert v.herhaling() in tekst.HERINNERING["grens"]


def test_herhaling_niet_bij_twee(verhaal):
    v, bus, _ = verhaal
    bus.modules["context_manager"] = NepCtx()
    for _ in range(2):
        v.on_reactie({"klasse": "grens"})
    assert v.herhaling() is None


def test_herhaling_zwijgt_buiten_de_uren(verhaal):
    v, bus, fake = verhaal
    bus.modules["context_manager"] = NepCtx()
    for _ in range(3):
        v.on_reactie({"klasse": "grens"})
    fake.advance(15 * 3600)
    assert v.herhaling() is None


def test_herhaling_fail_closed(verhaal):
    v, bus, _ = verhaal
    for _ in range(3):
        v.on_reactie({"klasse": "grens"})
    assert v.herhaling() is None


def test_herhaling_max_een_per_dag(verhaal):
    v, bus, fake = verhaal
    bus.modules["context_manager"] = NepCtx()
    for _ in range(3):
        v.on_reactie({"klasse": "grens"})
    assert v.herhaling() is not None
    fake.advance(3600)
    assert v.herhaling() is None


def test_herhaling_publiceert(verhaal):
    v, bus, _ = verhaal
    bus.modules["context_manager"] = NepCtx()
    for _ in range(3):
        v.on_reactie({"klasse": "grens"})
    v.on_aanraking({})
    assert bus.van("verhaal_herinnering")


def test_bevat(verhaal):
    v, _, _ = verhaal
    v.on_reactie({"klasse": "grens"})
    v.on_reactie({"klasse": "climax"})
    assert len(v.bevat("grens")) == 1


def test_laatste_begrensd(verhaal):
    v, _, _ = verhaal
    for _ in range(5):
        v.on_reactie({"klasse": "climax"})
    assert len(v.laatste(2)) == 2


def test_na_herstart_geen_tweede_afsluiting(verhaal, monkeypatch):
    v, _, fake = verhaal
    v.on_reactie({"klasse": "climax"})
    v.on_reactie({"klasse": "aftercare"})
    fake.advance(86400)
    v.on_aanraking({})
    v2 = vh.Verhaal(FakeBus())
    v2.on_aanraking({})
    assert [r["tag"] for r in _regels(v2)].count("dag") == 1


def test_herstart_met_de_echte_store(verhaal):
    """Zelfde crashscenario, maar nu met de echte store in plaats van een stub."""
    from core import state_store

    v, _, fake = verhaal
    for _ in range(2):
        v.on_reactie({"klasse": "climax"})
    gisteren = v._state["laatste_dag"]
    fake.advance(86400)
    v.on_aanraking({})
    v._state["laatste_dag"] = gisteren          # crash vóór het opslaan
    v._store.flush(force=True)

    pad = v._store._pad
    state_store.STORES.clear()                   # herstart: geheugen leeg
    v2 = vh.Verhaal(FakeBus(), store=state_store.gedeelde_store(pad))
    assert v2._state["laatste_dag"] == gisteren
    v2.on_aanraking({})
    assert [r["tag"] for r in _regels(v2)].count("dag") == 1