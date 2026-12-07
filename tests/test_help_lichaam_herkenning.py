"""Elk voorbeeldcommando in 'help lichaam' moet echt door zijn poort.

Drie poorten: de lichaamspoort (detect_body), de kledingpoort
(detect_kledingvraag/detect_kleding) en het debug-register. Zo faalt een
voorbeeldzin die alleen in de help-tekst mooi klinkt.
"""

import pkgutil

import pytest

import modules
from core.intent_router import IntentRouter
from modules.debug.debug_commands import DebugCommands
from modules.help.topics import lichaam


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


class FakeLoader:
    loaded_modules = {}


@pytest.fixture
def router():
    r = IntentRouter.__new__(IntentRouter)
    r.event_bus = FakeBus()
    r._emit_topic = lambda *a, **kw: None
    r._topic_al_ge_emit = False
    return r


@pytest.fixture
def debug():
    return DebugCommands(FakeBus(), FakeLoader())


def test_elke_aanraking_komt_door_de_lichaamspoort(router):
    for zin in lichaam.alle_commandos("body_state"):
        assert router.detect_body(zin) is True, zin
        assert (
            router.event_bus.van("intent_body")
            or router.event_bus.van("intent_lichaam_feedback")
        ), zin
        router.event_bus.events.clear()


def test_los_stop_gaat_naar_het_lichaam(router):
    assert router.detect_body("stop") is True
    assert router.event_bus.van("intent_body")


def test_los_nee_blijft_bij_de_ja_nee_afhandeling(router):
    # "nee" is ook het antwoord op Nova's eigen vragen; dat staat verderop
    # in route() en mag hier niet ingehaald worden.
    assert router.detect_body("nee") is False


def test_elk_kledingvoorbeeld_komt_door_de_kledingpoort(router):
    for zin in lichaam.alle_commandos("kleding"):
        assert router.detect_kledingvraag(zin) or router.detect_kleding(zin), zin
        assert (
            router.event_bus.van("intent_kleding")
            or router.event_bus.van("intent_kledingvraag")
        ), zin
        router.event_bus.events.clear()


def test_elk_doelvoorbeeld_komt_ergens_door(router, debug):
    for zin in lichaam.alle_commandos("doelen"):
        assert router.detect_doel(zin) or debug.is_debug_command(zin), zin
        router.event_bus.events.clear()


def test_elk_verhaalvoorbeeld_is_een_debug_commando(debug):
    for zin in lichaam.alle_commandos("verhaal"):
        assert debug.is_debug_command(zin) is True, zin


def test_elke_module_in_het_help_bestand_bestaat():
    namen = {
        naam.rsplit(".", 1)[-1]
        for _, naam, _ in pkgutil.walk_packages(modules.__path__, prefix="modules.")
    }
    for sectie in lichaam.SECTIES:
        module = sectie.get("module")
        if module is None:
            continue
        assert module in namen, module