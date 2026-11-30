# tests/test_awareness.py
import pytest

from core import clock
from core.state_store import StateStore
from modules.body.awareness import Awareness


class NepBus:
    def __init__(self):
        self.events = []

    def subscribe(self, naam, fn):
        pass

    def publish(self, naam, data=None):
        self.events.append((naam, data))

    def van(self, naam):
        return [d for n, d in self.events if n == naam]


@pytest.fixture
def a(tmp_path):
    fake = clock.FakeClock(90_000.0)
    clock.set_provider(fake)
    yield Awareness(NepBus(), store=StateStore(tmp_path / "s.json")), fake
    clock.reset()


def _tik(aw, zone="tepel_links", bron=None):
    aw.on_reactie({"text": "au", "zone": zone, "bron": bron})


def test_eerste_keer_zwijgt(a):
    aw, _ = a
    _tik(aw)
    assert not aw.event_bus.van("body_reactie")


def test_binnen_het_venster_zegt_ze_iets(a):
    aw, fake = a
    _tik(aw)
    fake.advance(60)
    _tik(aw)
    assert aw.event_bus.van("body_reactie")


def test_buiten_het_venster_zwijgt_ze(a):
    aw, fake = a
    _tik(aw)
    fake.advance(300)
    _tik(aw)
    assert not aw.event_bus.van("body_reactie")


def test_cooldown_remt_af(a):
    aw, fake = a
    _tik(aw)
    fake.advance(60)
    _tik(aw)
    fake.advance(30)
    _tik(aw)
    assert len(aw.event_bus.van("body_reactie")) == 1


def test_andere_zone_telt_niet(a):
    aw, fake = a
    _tik(aw, "tepel_links")
    fake.advance(30)
    _tik(aw, "vulva")
    assert not aw.event_bus.van("body_reactie")


def test_kleding_reactie_negeert_ze(a):
    aw, fake = a
    _tik(aw)
    fake.advance(30)
    _tik(aw, bron="kleding")
    assert not aw.event_bus.van("body_reactie")


def test_ze_lust_zichzelf_niet(a):
    aw, fake = a
    _tik(aw)
    fake.advance(30)
    _tik(aw)
    assert len(aw.event_bus.van("body_reactie")) == 1


def test_overleeft_herstart(tmp_path):
    store = StateStore(tmp_path / "s.json")
    aw = Awareness(NepBus(), store=store)
    _tik(aw)
    store.flush(True)

    aw2 = Awareness(NepBus(), store=StateStore(tmp_path / "s.json"))
    assert aw2.laatste_keer("tepel_links") is not None