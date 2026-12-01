# tests/test_gesteldheid.py
import time

import pytest

from core import clock
from core.state_store import StateStore
from core.clock import lokaal_uur
from modules.body.gesteldheid import Gesteldheid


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


class NepWeer:
    def __init__(self, temp):
        self.temp = temp
        self.gevraagd = 0

    def huidige_temperatuur(self):
        self.gevraagd += 1
        return self.temp


def _op_uur(tmp_path, uur):
    clock.set_provider(clock.FakeClock(time.mktime((2026, 11, 29, uur, 0, 0, 0, 0, -1))))
    return Gesteldheid(NepBus(), store=StateStore(tmp_path / "s.json"))


def test_temperatuur_komt_van_weer(tmp_path):
    try:
        g = _op_uur(tmp_path, 12)
        g.event_bus.modules["weather"] = NepWeer(11.5)
        g.on_chat({})
        assert g.temperatuur() == 11.5
    finally:
        clock.reset()


def test_zonder_weer_geen_temperatuur(tmp_path):
    try:
        g = _op_uur(tmp_path, 12)
        g.on_chat({})
        assert g.temperatuur() is None
    finally:
        clock.reset()


def test_temperatuur_wordt_niet_elke_beurt_gelezen(tmp_path):
    try:
        g = _op_uur(tmp_path, 12)
        weer = NepWeer(9.0)
        g.event_bus.modules["weather"] = weer
        g.on_chat({})
        g.on_chat({})
        assert weer.gevraagd == 1
    finally:
        clock.reset()


def test_temperatuur_ververst_na_tien_minuten(tmp_path):
    try:
        g = _op_uur(tmp_path, 12)
        weer = NepWeer(9.0)
        g.event_bus.modules["weather"] = weer
        g.on_chat({})
        clock.set_provider(clock.FakeClock(clock.now() + 700))
        g.on_chat({})
        assert weer.gevraagd == 2
    finally:
        clock.reset()


def test_s_nachts_wordt_ze_moe(tmp_path):
    try:
        g = _op_uur(tmp_path, 12)
        clock.set_provider(clock.FakeClock(clock.now() + 15 * 3600))
        assert g.vermoeidheid() > 0.5
    finally:
        clock.reset()


def test_overdag_zakt_vermoeidheid(tmp_path):
    try:
        g = _op_uur(tmp_path, 23)
        g._state["vermoeidheid"] = 0.8
        clock.set_provider(clock.FakeClock(clock.now() + 60 * 60))
        assert g.vermoeidheid() < 0.8
    finally:
        clock.reset()


def test_stijfheid_stijgt_bij_stilte(tmp_path):
    try:
        g = _op_uur(tmp_path, 12)
        clock.set_provider(clock.FakeClock(clock.now() + 60 * 60))
        assert g.stijfheid() > 0.0
    finally:
        clock.reset()


def test_aanraking_maakt_losser(tmp_path):
    try:
        g = _op_uur(tmp_path, 12)
        g._state["stijfheid"] = 0.5
        g.on_reactie({"zone": "rug"})
        assert g.stijfheid() == pytest.approx(0.2)
    finally:
        clock.reset()

def test_eigen_stijfzin_maakt_niet_losser(tmp_path):
    try:
        g = _op_uur(tmp_path, 12)
        g._state["stijfheid"] = 0.5
        g.on_reactie({"text": "Ik zit stijf.", "zone": None, "bron": "gesteldheid"})
        assert g.stijfheid() == pytest.approx(0.5)
    finally:
        clock.reset()


def test_kleding_maakt_niet_losser(tmp_path):
    try:
        g = _op_uur(tmp_path, 12)
        g._state["stijfheid"] = 0.5
        g.on_reactie({"text": "Topje uit.", "zone": "torso", "bron": "kleding"})
        assert g.stijfheid() == pytest.approx(0.5)
    finally:
        clock.reset()


def test_fleur_cyclus_raakt_haar_vermoeidheid_niet(tmp_path):
    try:
        g = _op_uur(tmp_path, 12)
        g.event_bus.modules["cyclus"] = NepCyclus(0.9)
        clock.set_provider(clock.FakeClock(clock.now() + 60 * 60))
        assert g.vermoeidheid() < 0.5
    finally:
        clock.reset()


def test_uur_volgt_belgische_tijd():
    from datetime import datetime, timezone
    ts = datetime(2026, 1, 15, 22, 0, tzinfo=timezone.utc).timestamp()
    assert lokaal_uur(ts) == 23


def test_waarden_overleven_herstart(tmp_path):
    store = StateStore(tmp_path / "s.json")
    g = Gesteldheid(NepBus(), store=store)
    g._state["vermoeidheid"] = 0.6
    store.flush(True)

    g2 = Gesteldheid(NepBus(), store=StateStore(tmp_path / "s.json"))
    assert g2.vermoeidheid() == pytest.approx(0.6, abs=0.05)


def test_moe_zegt_ze_iets(tmp_path):
    try:
        g = _op_uur(tmp_path, 12)
        g._state["vermoeidheid"] = 0.8
        g.on_chat({})
        assert g.event_bus.van("body_reactie")
    finally:
        clock.reset()


def test_cooldown_remt(tmp_path):
    try:
        g = _op_uur(tmp_path, 12)
        g._state["vermoeidheid"] = 0.8
        g.on_chat({})
        g._state["laatste_zin_ts"] = clock.now() + 10
        g.on_chat({})
        assert len(g.event_bus.van("body_reactie")) == 1
    finally:
        clock.reset()


def test_stijf_zegt_ze_iets(tmp_path):
    try:
        g = _op_uur(tmp_path, 12)
        g._state["stijfheid"] = 0.8
        g.on_chat({})
        assert g.event_bus.van("body_reactie")
    finally:
        clock.reset()


class NepCyclus:
    def __init__(self, bonus):
        self._bonus = bonus

    def vermoeidheid_bonus(self):
        return self._bonus


def test_cyclus_maakt_moeer(tmp_path):
    try:
        g = _op_uur(tmp_path, 12)
        g.event_bus.modules["nova_cyclus"] = NepCyclus(0.5)
        clock.set_provider(clock.FakeClock(clock.now() + 60 * 60))
        assert g.vermoeidheid() > 0.3
    finally:
        clock.reset()