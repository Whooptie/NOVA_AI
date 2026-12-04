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


class NepKleding:
    def __init__(self, bonus):
        self.bonus = bonus
        self.gevraagd = []

    def drempel_bonus(self, zone):
        self.gevraagd.append(zone)
        return self.bonus


@pytest.fixture
def bs(tmp_path):
    fake = clock.FakeClock(20_000.0)
    clock.set_provider(fake)
    yield BodyState(NepBus(), store=StateStore(tmp_path / "s.json"))
    clock.reset()


def test_short_is_een_zone(bs):
    bs.on_body({"text": "raak mijn short aan", "type": "aanraking"})
    assert bs.event_bus.van("body_reactie")


def test_hoodie_is_een_zone(bs):
    bs.on_body({"text": "steek je hand onder mijn hoodie", "type": "aanraking"})
    assert bs.event_bus.van("body_reactie")


def test_kleding_verhoogt_de_drempel(bs):
    bs._zin = lambda klasse, zone, bloos, drempel, arousal=None: str(drempel)

    bs.on_body({"text": "raak mijn short aan", "type": "aanraking"})
    zonder = float(bs.event_bus.van("body_reactie")[0]["text"])

    bs.persistent["ervaring"] = {}
    bs.event_bus.modules["kleding"] = NepKleding(0.15)
    bs.on_body({"text": "raak mijn short aan", "type": "aanraking"})
    met = float(bs.event_bus.van("body_reactie")[1]["text"])

    assert met > zonder


def test_zonder_kleding_geen_bonus(bs):
    bs._zin = lambda klasse, zone, bloos, drempel, arousal=None: str(drempel)

    bs.on_body({"text": "raak mijn short aan", "type": "aanraking"})

    assert float(bs.event_bus.van("body_reactie")[0]["text"]) < 0.9


def test_kleding_wordt_per_zone_gevraagd(bs):
    nep = NepKleding(0.15)
    bs.event_bus.modules["kleding"] = nep

    bs.on_body({"text": "raak mijn short aan", "type": "aanraking"})

    assert nep.gevraagd == ["venusheuvel"]


class NepGesteldheid:
    def __init__(self, stijfheid):
        self._stijfheid = stijfheid

    def stijfheid(self):
        return self._stijfheid


def test_stijfheid_verhoogt_de_drempel(bs):
    bs._zin = lambda klasse, zone, bloos, drempel, arousal=None: str(drempel)

    bs.on_body({"text": "raak mijn short aan", "type": "aanraking"})
    zonder = float(bs.event_bus.van("body_reactie")[0]["text"])

    bs.persistent["ervaring"] = {}
    bs.event_bus.modules["gesteldheid"] = NepGesteldheid(1.0)
    bs.on_body({"text": "raak mijn short aan", "type": "aanraking"})
    met = float(bs.event_bus.van("body_reactie")[1]["text"])

    assert met > zonder


class NepCyclus:
    def __init__(self, bloos, prikkel):
        self._bloos = bloos
        self._prikkel = prikkel

    def bloos_drempel(self):
        return self._bloos

    def prikkelbaar(self):
        return self._prikkel


def test_luteaal_verlaagt_de_drempel(bs):
    bs._zin = lambda klasse, zone, bloos, drempel, arousal=None: str(drempel)
    bs.event_bus.modules["nova_cyclus"] = NepCyclus(-0.10, 0.25)

    bs.on_body({"text": "raak mijn short aan", "type": "aanraking"})

    assert float(bs.event_bus.van("body_reactie")[0]["text"]) < 0.85