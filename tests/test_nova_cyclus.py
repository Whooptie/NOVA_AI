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
    assert anker <= date(2026, 11, 29)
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
        cy._state["anker"] = str(date(2026, 11, 29) - timedelta(days=cy.lengte()))
        cy._werk_bij()
        assert MIN_LENGTE <= cy.lengte() <= MAX_LENGTE


def test_fases_volgen_de_dag(c):
    cy, _ = c
    cy._state["laatste_dag"] = 0
    cy._state["lengte"] = 28
    cy._state["anker"] = str(date(2026, 11, 29))
    assert cy.fase() == "menstrueel"
    cy._state["anker"] = str(date(2026, 11, 29) - timedelta(days=8))
    assert cy.fase() == "follikel"
    cy._state["anker"] = str(date(2026, 11, 29) - timedelta(days=14))
    assert cy.fase() == "ovulatie"
    cy._state["anker"] = str(date(2026, 11, 29) - timedelta(days=20))
    assert cy.fase() == "luteaal"


def test_modifiers_per_fase(c):
    cy, _ = c
    cy._state["laatste_dag"] = 0
    cy._state["lengte"] = 28
    cy._state["anker"] = str(date(2026, 11, 29) - timedelta(days=20))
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


def test_zelfde_dag_geeft_dezelfde_dag(c):
    cy, _ = c
    eerste = cy.dag()
    anker = cy._state["anker"]
    assert cy.dag() == eerste
    assert cy._state["anker"] == anker


def test_klok_terug_start_geen_nieuwe_cyclus(c):
    cy, fake = c
    cy._state["anker"] = "2026-11-10"
    cy._state["lengte"] = 21
    assert cy.dag() == 19
    lengte = cy._state["lengte"]
    fake.advance(-5 * 86400)
    assert cy.dag() == 14
    assert cy._state["lengte"] == lengte
    assert cy._state["anker"] == "2026-11-10"


def test_echte_wikkel_start_wel_een_nieuwe_cyclus(c):
    cy, fake = c
    cy._state["anker"] = "2026-11-10"
    cy._state["lengte"] = 21
    assert cy.dag() == 19
    fake.advance(3 * 86400)
    assert cy.dag() == 0
    assert cy._state["anker"] == "2026-12-02"
