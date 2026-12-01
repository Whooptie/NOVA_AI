# tests/test_nova_cyclus.py
import time
from datetime import date, timedelta

import pytest

from core import clock
from core.state_store import StateStore
from modules.body.nova_cyclus import NovaCyclus, MIN_LENGTE, MAX_LENGTE


class NepBus:
    def __init__(self):
        self.events = []

    def subscribe(self, naam, fn):
        pass

    def publish(self, naam, data=None):
        self.events.append((naam, data))


@pytest.fixture
def c(tmp_path):
    fake = clock.FakeClock(time.mktime((2026, 11, 29, 12, 0, 0, 0, 0, -1)))
    clock.set_provider(fake)
    yield NovaCyclus(NepBus(), store=StateStore(tmp_path / "s.json")), fake
    clock.reset()


def test_anker_ligt_in_het_verleden(c):
    cy, _ = c
    anker = date.fromisoformat(cy._state["anker"])
    assert anker <= date.today()
    assert cy.dag() < cy.lengte()


def test_nooit_op_dag_nul_bij_start(tmp_path):
    for _ in range(20):
        cy = NovaCyclus(NepBus(), store=StateStore(tmp_path / f"{_}.json"))
        if cy.dag() != 0:
            return
    pytest.fail("altijd dag 0")


def test_lengte_blijft_binnen_grenzen(c):
    cy, _ = c
    for _ in range(40):
        cy._state["anker"] = str(date.today() - timedelta(days=cy.lengte()))
        cy._werk_bij()
        assert MIN_LENGTE <= cy.lengte() <= MAX_LENGTE


def test_fases_volgen_de_dag(c):
    cy, _ = c
    cy._state["laatste_dag"] = 0
    cy._state["lengte"] = 28
    cy._state["anker"] = str(date.today())
    assert cy.fase() == "menstrueel"
    cy._state["anker"] = str(date.today() - timedelta(days=8))
    assert cy.fase() == "follikel"
    cy._state["anker"] = str(date.today() - timedelta(days=14))
    assert cy.fase() == "ovulatie"
    cy._state["anker"] = str(date.today() - timedelta(days=20))
    assert cy.fase() == "luteaal"


def test_modifiers_per_fase(c):
    cy, _ = c
    cy._state["laatste_dag"] = 0
    cy._state["lengte"] = 28
    cy._state["anker"] = str(date.today() - timedelta(days=20))
    assert cy.vermoeidheid_bonus() == pytest.approx(0.10)
    assert cy.prikkelbaar() == pytest.approx(0.25)
    assert cy.bloos_drempel() == pytest.approx(-0.10)


def test_overleeft_herstart(tmp_path):
    store = StateStore(tmp_path / "s.json")
    cy = NovaCyclus(NepBus(), store=store)
    anker = cy._state["anker"]
    store.flush(True)

    cy2 = NovaCyclus(NepBus(), store=StateStore(tmp_path / "s.json"))
    assert cy2._state["anker"] == anker