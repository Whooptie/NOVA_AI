# tests/test_body_vitals.py
"""Vitals zakken weg als het stil wordt, zonder iets weg te schrijven."""

import pytest

from core import clock

from modules.body import body_state as bs


@pytest.fixture(autouse=True)
def _lege_store_cache():
    bs._STORES.clear()
    yield
    bs._STORES.clear()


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
        '{"nodes": {"tepel_links": {"gevoeligheid": 1.0, "comfort_zone": 0.45}}}',
        encoding="utf-8",
    )
    (tmp_path / "app.json").write_text("{}", encoding="utf-8")
    s = bs.BodyState(FakeBus())
    yield s, fake
    clock.reset()


def test_rust_is_de_vloer(state):
    s, _ = state
    assert s.brein_toestand() == {"ademhaling": 12, "hartslag": 62}


def test_na_een_aanraking_staan_de_cijfers_hoger(state):
    s, _ = state
    s.persistent["nat"]["tepel_links"] = 0.6
    s.persistent["bloos"] = 0.5
    assert s.brein_toestand()["hartslag"] > 62


def test_stilte_laat_ze_weer_zakken(state):
    s, fake = state
    s.persistent["nat"]["tepel_links"] = 0.6
    s.persistent["bloos"] = 0.5
    hoog = s.brein_toestand()["hartslag"]
    s.persistent["laatste_event_ts"] = clock.now()
    fake.advance(600)
    assert s.brein_toestand()["hartslag"] < hoog


def test_na_een_halve_dag_staat_het_op_de_vloer(state):
    s, fake = state
    s.persistent["nat"]["tepel_links"] = 1.0
    s.persistent["bloos"] = 1.0
    s.persistent["laatste_event_ts"] = clock.now()
    fake.advance(12 * 3600)
    assert s.brein_toestand() == {"ademhaling": 12, "hartslag": 62}


def test_lezen_schrijft_niets(state):
    s, fake = state
    s.persistent["bloos"] = 0.8
    s.persistent["laatste_event_ts"] = clock.now()
    fake.advance(600)
    s.brein_toestand()
    assert s.persistent["bloos"] == pytest.approx(0.8)


def test_zonder_event_ts_geen_projectie(state):
    s, _ = state
    s.persistent["bloos"] = 0.8
    assert s.brein_toestand()["hartslag"] > 62