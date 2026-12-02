import pytest

from core import clock
from core.state_store import StateStore
from modules.body.body_state import BodyState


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
def opzet(tmp_path):
    fake = clock.FakeClock(50_000.0)
    clock.set_provider(fake)
    store = StateStore(tmp_path / "state.json")
    bus = NepBus()
    yield BodyState(bus, store=store), bus, store, fake
    clock.reset()


def test_state_wordt_gepubliceerd(opzet):
    bs, bus, _, _ = opzet
    bs.on_body({"text": "tepel", "type": "aanraking"})
    assert bus.van("state_body")
    assert bus.van("state_body")[0]["bloos"] > 0


def test_publicatie_gedebounced(opzet):
    bs, bus, _, _ = opzet
    bs.on_body({"text": "tepel", "type": "aanraking"})
    bs.on_body({"text": "tepel", "type": "aanraking"})
    assert len(bus.van("state_body")) == 1


def test_na_debounce_weer_een_publicatie(opzet):
    bs, bus, _, fake = opzet
    bs.on_body({"text": "tepel", "type": "aanraking"})
    fake.advance(1.0)
    bs.on_body({"text": "vulva", "type": "aanraking"})
    assert len(bus.van("state_body")) == 2


def test_body_reactie_niet_layer4(opzet):
    bs, bus, _, _ = opzet
    bs.on_body({"text": "clitoris", "type": "aanraking"})
    assert bus.van("body_reactie")
    assert not bus.van("layer4_response")


def test_snapshot_is_kopie(opzet):
    bs, _, _, _ = opzet
    snap = bs.snapshot()
    snap["nat"]["vulva"] = 9.0
    assert bs.persistent["nat"]["vulva"] != 9.0


def test_state_overleeft_herstart(tmp_path):
    store = StateStore(tmp_path / "state.json")
    bus = NepBus()
    bs = BodyState(bus, store=store)
    bs.on_body({"text": "tepel", "type": "aanraking"})
    store.flush(True)

    bs2 = BodyState(NepBus(), store=StateStore(tmp_path / "state.json"))
    assert bs2.persistent["bloos"] > 0


def test_nat_stijgt_minder_na_ervaring(opzet):
    bs, _, _, _ = opzet
    bs.persistent["nat"]["tepel_links"] = 0.0
    bs.persistent["ervaring"]["tepel_links"] = 0.0
    bs.on_body({"text": "tepel", "type": "aanraking"})
    vers = bs.persistent["nat"]["tepel_links"]

    bs.persistent["nat"]["tepel_links"] = 0.0
    bs.persistent["ervaring"]["tepel_links"] = 1.0
    bs.on_body({"text": "tepel", "type": "aanraking"})
    assert bs.persistent["nat"]["tepel_links"] < vers


class NepKleding:
    def __init__(self, bonus):
        self._bonus = bonus

    def drempel_bonus(self, zone):
        return self._bonus


def test_venusheuvel_bouwt_opwinding_op(opzet):
    bs, _, _, _ = opzet
    bs.persistent["nat"]["venusheuvel"] = 0.0
    bs.on_body({"text": "venusheuvel", "type": "aanraking"})
    assert bs.persistent["nat"]["venusheuvel"] > 0


def test_rug_bouwt_geen_opwinding_op(opzet):
    bs, _, _, _ = opzet
    bs.persistent["nat"]["rug"] = 0.0
    bs.on_body({"text": "rug", "type": "aanraking"})
    assert bs.persistent["nat"]["rug"] == 0.0


def test_bedekte_zone_geeft_halve_opbouw(opzet):
    bs, _, _, _ = opzet
    bs.persistent["nat"]["venusheuvel"] = 0.0
    bs.on_body({"text": "venusheuvel", "type": "aanraking"})
    bloot = bs.persistent["nat"]["venusheuvel"]

    bs.persistent["nat"]["venusheuvel"] = 0.0
    bs.event_bus.modules["kleding"] = NepKleding(0.20)
    bs.on_body({"text": "venusheuvel", "type": "aanraking"})

    assert bs.persistent["nat"]["venusheuvel"] == pytest.approx(bloot / 2, rel=0.05)


def test_penetratie_telt_niet_als_bedekt(opzet):
    bs, _, _, _ = opzet
    bs.persistent["nat"]["vagina"] = 0.0
    bs.on_body({"text": "vagina", "type": "penetratie"})
    bloot = bs.persistent["nat"]["vagina"]

    bs.persistent["nat"]["vagina"] = 0.0
    bs.event_bus.modules["kleding"] = NepKleding(0.20)
    bs.on_body({"text": "vagina", "type": "penetratie"})

    assert bs.persistent["nat"]["vagina"] == pytest.approx(bloot, rel=0.05)