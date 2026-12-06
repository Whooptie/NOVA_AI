import json
import time

import pytest

from core import clock

from modules.body.body_state import BodyState, CLIMAX_COOLDOWN, GEWEND_MAX, MAX_STAP, NIEUWS_MAX, SPRAAK_MAX, ECHO_CAP 
from modules.body.body_tekst import GENERIEK_FRAGMENT, INSTORTING, ZONE_FRAGMENT
from modules.body import body_tekst as tekst

@pytest.fixture(autouse=True)
def _lege_store_cache():
    from modules.body import body_state
    body_state._STORES.clear()
    yield
    body_state._STORES.clear()

from modules.body import body_state as bs


class FakeBus:
    def __init__(self):
        self.events = []

    def subscribe(self, *_a, **_k):
        pass

    def publish(self, event, data=None):
        self.events.append((event, data))


@pytest.fixture
def state(tmp_path, monkeypatch):
    monkeypatch.setattr(bs, "STATE_PAD", tmp_path / "state.json")
    monkeypatch.setattr(bs, "MAP_PAD", tmp_path / "map.json")
    monkeypatch.setattr(bs, "APPEARANCE_PAD", tmp_path / "app.json")
    (tmp_path / "map.json").write_text(json.dumps({"nodes": {
        "vagina": {"gevoeligheid": 0.8, "comfort_zone": 0.4},
        "clitoris": {"gevoeligheid": 0.95, "comfort_zone": 0.35},
        "tepel_links": {"gevoeligheid": 0.9, "comfort_zone": 0.45},
    }}), encoding="utf-8")
    (tmp_path / "app.json").write_text("{}", encoding="utf-8")
    bus = FakeBus()
    return bs.BodyState(bus), bus


def _penetratie():
    return {"text": "erin", "type": "penetratie", "sterkte": 0.5, "diepte": 0.8, "rek": 0.4}


def test_pijn_softlock_breekt(state):
    s, _ = state
    s.persistent["pijn"]["vagina"] = 0.9
    for _ in range(4):
        s.on_body(_penetratie())
    assert s.persistent["pijn"]["vagina"] < 0.6


def test_nat_is_per_zone(state):
    s, _ = state
    s.on_body({"text": "tepel", "type": "aanraking", "sterkte": 0.4})
    assert s.persistent["nat"]["tepel_links"] > 0
    assert s.persistent["nat"]["vagina"] == 0


def test_nat_zakt_met_tijd(state):
    s, _ = state
    s.persistent["nat"]["clitoris"] = 1.0
    s.persistent["laatste_event_ts"] = time.time() - 600
    s.on_body({"text": "tepel", "type": "aanraking", "sterkte": 0.4})
    assert s.persistent["nat"]["clitoris"] < 1.0


def test_bloos_stijgt_en_zakt(state):
    s, _ = state
    s.on_body({"text": "clitoris", "type": "aanraking", "sterkte": 0.4})
    hoog = s.persistent["bloos"]
    assert hoog > 0.3
    s.persistent["laatste_event_ts"] = time.time() - 1800
    s.on_body({"text": "tepel", "type": "aanraking", "sterkte": 0.4})
    assert s.persistent["bloos"] < hoog


def test_nazinderen_na_het_venster(state):
    s, bus = state
    s.persistent["na_begin"] = clock.now() - 1200
    s.persistent["na_tot"] = clock.now() - 60
    s.on_body({"text": "tepel", "type": "aanraking", "sterkte": 0.4})
    teksten = [d["text"] for e, d in bus.events if e == "body_reactie"]
    assert teksten[-1] in tekst.NAZINDER


def test_maagd_flip(state):
    s, _ = state
    assert s.persistent["maagd"]["vagina"] is True
    s.on_body(_penetratie())
    assert s.persistent["maagd"]["vagina"] is False


def test_geen_dubbele_zin(state):
    s, bus = state
    for _ in range(12):
        s.persistent["bloos"] = 0.0
        s.on_body({"text": "tepel", "type": "aanraking", "sterkte": 0.4})
    zinnen = [d["text"] for e, d in bus.events if e == "body_reactie"]
    for a, b in zip(zinnen, zinnen[1:]):
        assert a != b


def test_fragmenten_herhalen_niet(state):
    s, bus = state
    for _ in range(10):
        s.persistent["bloos"] = 0.95
        s.on_body({"text": "clitoris", "type": "aanraking", "sterkte": 0.4})
    zinnen = [d["text"] for e, d in bus.events if e == "body_reactie"]
    for a, b in zip(zinnen, zinnen[1:]):
        assert a != b


def test_verlegenheid_triggert_maar_een_keer(state):
    s, bus = state
    s.persistent["bloos"] = 0.6
    s.on_body({"text": "tepel", "type": "aanraking", "sterkte": 0.4})
    s.on_body({"text": "tepel", "type": "aanraking", "sterkte": 0.4})
    triggers = [d for e, d in bus.events
                if e == "emotion_trigger" and d.get("trigger") == "verlegenheid"]
    assert len(triggers) == 1


def test_bravoure_gezet_bij_lage_bloos(state):
    s, _ = state
    s.on_body({"text": "tepel", "type": "aanraking", "sterkte": 0.4})
    assert s.persistent["bravoure"] >= 0.4


def test_instorting_bij_overschrijding(state):
    s, bus = state
    s.persistent["bloos"] = 0.64
    s.persistent["bravoure"] = 0.4
    s.on_body({"text": "tepel", "type": "aanraking", "sterkte": 0.4})
    assert s.persistent["bravoure"] == 0.0
    assert len([d for e, d in bus.events if e == "bravoure_instorting"]) == 1
    zinnen = [d["text"] for e, d in bus.events if e == "body_reactie"]
    assert zinnen[-1] in INSTORTING


def test_geen_instorting_zonder_bravoure(state):
    s, bus = state
    s.persistent["bloos"] = 0.64
    s.persistent["bravoure"] = 0.0
    s.on_body({"text": "tepel", "type": "aanraking", "sterkte": 0.4})
    assert not [d for e, d in bus.events if e == "bravoure_instorting"]
    zinnen = [d["text"] for e, d in bus.events if e == "body_reactie"]
    assert zinnen[-1] not in INSTORTING


def test_instorting_herwapent(state_met_klok):
    s, fake = state_met_klok
    s.persistent["bloos"] = 0.64
    s.persistent["bravoure"] = 0.4
    s.on_body({"text": "tepel", "type": "aanraking", "sterkte": 0.4})
    assert _instortingen(s) == 1

    fake.advance(400)  # _decay zakt ver onder de onderdrempel: de drempel herwapent
    for _ in range(10):
        # gewenning hoort hier niet: die houdt bloos laag en heeft eigen tests
        s.persistent["gewend"] = {}
        s.on_body({"text": "tepel", "type": "aanraking", "sterkte": 0.4})

    assert _instortingen(s) == 2


def test_gewone_aanraking_zet_bravoure_boost_niet(state):
    """bravoure_boost is van expression_injector: alleen na een herstelpiek."""
    s, _ = state
    s.on_body({"text": "tepel", "type": "aanraking", "sterkte": 0.4})
    assert s.persistent["bravoure"] >= 0.4
    assert s.persistent["bravoure_boost"] == 0.0


def test_cross_zone_reset(state):
    s, _ = state
    s.persistent["laatste_zone"] = "tepel_links"
    s.persistent["gewend"] = {"tepel_links": 2.0, "clitoris": 1.0, "vagina": 1.0}
    s.on_body({"text": "clitoris", "type": "aanraking", "sterkte": 0.4})
    assert s.persistent["gewend"]["tepel_links"] == pytest.approx(1.2)
    assert s.persistent["gewend"]["vagina"] == pytest.approx(0.6)
    assert s.persistent["gewend"]["clitoris"] == pytest.approx(2.0)


def test_geen_reset_bij_precies_een(state):
    s, _ = state
    s.persistent["laatste_zone"] = "tepel_links"
    s.persistent["gewend"] = {"tepel_links": 1.0, "vagina": 1.0}
    s.on_body({"text": "clitoris", "type": "aanraking", "sterkte": 0.4})
    assert s.persistent["gewend"]["vagina"] == pytest.approx(1.0)


def test_geen_reset_bij_dezelfde_zone(state):
    s, _ = state
    s.persistent["laatste_zone"] = "clitoris"
    s.persistent["gewend"] = {"clitoris": 2.0, "vagina": 1.0}
    s.on_body({"text": "clitoris", "type": "aanraking", "sterkte": 0.4})
    assert s.persistent["gewend"]["vagina"] == pytest.approx(1.0)


@pytest.fixture
def state_met_klok(tmp_path, monkeypatch):
    fake = clock.FakeClock(100_000.0)
    clock.set_provider(fake)
    monkeypatch.setattr(bs, "STATE_PAD", tmp_path / "state.json")
    monkeypatch.setattr(bs, "MAP_PAD", tmp_path / "map.json")
    monkeypatch.setattr(bs, "APPEARANCE_PAD", tmp_path / "app.json")
    (tmp_path / "map.json").write_text(json.dumps({"nodes": {
        "tepel_links": {"gevoeligheid": 0.9, "comfort_zone": 0.45},
        "clitoris": {"gevoeligheid": 0.95, "comfort_zone": 0.35},
    }}), encoding="utf-8")
    (tmp_path / "app.json").write_text("{}", encoding="utf-8")
    s = bs.BodyState(FakeBus())
    yield s, fake
    clock.reset()


def _instortingen(s):
    return len([d for e, d in s.event_bus.events if e == "bravoure_instorting"])


def test_arousal_stijgt_met_nat(state):
    s, _ = state
    s.persistent["nat"]["tepel_links"] = 0.8
    assert s.arousal() > 0


def test_arousal_wordt_gedempt_door_bloos(state):
    s, _ = state
    s.persistent["nat"]["tepel_links"] = 0.8
    laag = s.arousal()
    s.persistent["bloos"] = 1.0
    assert s.arousal() < laag


def test_arousal_wordt_gedempt_door_ervaring(state):
    s, _ = state
    s.persistent["nat"]["tepel_links"] = 0.8
    laag = s.arousal()
    s.persistent["ervaring"]["tepel_links"] = 1.0
    assert s.arousal() < laag


def test_arousal_wordt_niet_opgeslagen(state):
    s, _ = state
    s.persistent["nat"]["tepel_links"] = 0.8
    assert "arousal" not in s.persistent


def test_arousal_blijft_onder_een(state):
    s, _ = state
    for zone in s.persistent["nat"]:
        s.persistent["nat"][zone] = 1.0
    assert 0.0 <= s.arousal() <= 1.0


def test_amplitude_daalt_met_ervaring():
    s = BodyState.__new__(BodyState)
    assert s.amplitude(0.10, 0.0) > s.amplitude(0.10, 1.0)


def test_amplitude_is_hard_begrensd():
    s = BodyState.__new__(BodyState)
    assert s.amplitude(0.50, 0.0) == MAX_STAP


def test_amplitude_klemt_ervaring():
    s = BodyState.__new__(BodyState)
    assert s.amplitude(0.10, -2.0) == s.amplitude(0.10, 0.0)
    assert s.amplitude(0.10, 3.0) == s.amplitude(0.10, 1.0)


def test_spraakdrempel_zakt_met_opwinding():
    s = BodyState.__new__(BodyState)
    assert s.spraak_drempel(0.85, 0.0) == pytest.approx(0.85)
    assert s.spraak_drempel(0.85, 1.0) == pytest.approx(0.55)


def test_spraakdrempel_houdt_veertig_procent_van_de_afstand():
    s = BodyState.__new__(BodyState)
    # bij volle opwinding blijft 40% van de afstand tot de vloer staan
    assert s.spraak_drempel(0.85, 1.0) - 0.35 == pytest.approx(0.5 * 0.4)


def test_woorddrempel_zakt_met_opwinding():
    s = BodyState.__new__(BodyState)
    assert s.woord_drempel(0.0) == pytest.approx(0.5)
    assert s.woord_drempel(1.0) == pytest.approx(0.30)


def test_opwinding_geeft_een_fragment(state):
    s, _ = state
    s.persistent["nat"]["clitoris"] = 1.0
    zin = s._zin("tepel", "clitoris", 0.0, 0.85)
    assert zin in ZONE_FRAGMENT.get("clitoris", []) + GENERIEK_FRAGMENT


def test_zonder_opwinding_geen_fragment(state):
    s, _ = state
    zin = s._zin("tepel", "tepel_links", 0.0, 0.85)
    assert zin not in ZONE_FRAGMENT.get("tepel_links", []) + GENERIEK_FRAGMENT

def test_arousal_wordt_voor_de_aanraking_gelezen(state):
    s, _ = state
    s.persistent["nat"]["clitoris"] = 1.0
    s.persistent["bloos"] = 0.0
    voor = s.arousal()

    gezien = {}

    def nep(klasse, zone, bloos, drempel, arousal=None):
        gezien["a"] = arousal
        return "x"

    s._zin = nep
    s.on_body({"text": "tepel", "type": "aanraking"})

    assert gezien["a"] == pytest.approx(voor)
    assert gezien["a"] > s.arousal()


def test_spraakdrempel_knipt_een_hoge_drempel_harder():
    s = BodyState.__new__(BodyState)
    assert s.spraak_drempel(1.05, 1.0) == pytest.approx(0.63)


def test_spraakdrempel_blijft_onder_de_drempel():
    s = BodyState.__new__(BodyState)
    assert s.spraak_drempel(1.05, 1.0) < 1.05
    assert s.spraak_drempel(0.85, 1.0) == pytest.approx(0.55)


def test_gewenning_zakt_met_vijf_per_minuut(state_met_klok):
    s, fake = state_met_klok
    s.on_body({"text": "tepel", "type": "aanraking"})
    begin = s.persistent["gewend"]["tepel_links"]
    fake.advance(60)
    s.on_body({"text": "tepel", "type": "aanraking"})
    assert s.persistent["gewend"]["tepel_links"] == pytest.approx(begin - 0.05 + 1.0)


def test_gewenning_begint_niet_op_nul_na_stilte(state_met_klok):
    s, fake = state_met_klok
    s.persistent["ervaring"]["tepel_links"] = 0.5
    s.on_body({"text": "tepel", "type": "aanraking"})
    s.persistent["gewend"]["tepel_links"] = 0.0
    fake.advance(9 * 60)
    s.on_body({"text": "tepel", "type": "aanraking"})
    assert s.persistent["gewend"]["tepel_links"] > 1.0


def test_ervaring_zakt_niet_onder_de_vloer(state_met_klok):
    s, fake = state_met_klok
    s.on_body({"text": "tepel", "type": "aanraking"})
    s.persistent["ervaring"]["tepel_links"] = 0.8
    fake.advance(60 * 24 * 30)
    s.on_body({"text": "tepel", "type": "aanraking"})
    assert s.persistent["ervaring"]["tepel_links"] >= 0.6


def test_geoefende_zone_geeft_het_gewend_register(state):
    s, _ = state
    s.persistent["ervaring"]["tepel_links"] = 0.5
    gezien = {}

    def nep(klasse, zone, bloos, drempel, arousal=None):
        gezien["k"] = klasse
        return "x"

    s._zin = nep
    s.on_body({"text": "tepel", "type": "aanraking"})
    assert gezien["k"] == "gewend"


def test_nette_zone_blijft_ontmaagd(state):
    s, _ = state
    s.persistent["ervaring"]["tepel_links"] = 0.2
    gezien = {}

    def nep(klasse, zone, bloos, drempel, arousal=None):
        gezien["k"] = klasse
        return "x"

    s._zin = nep
    s.on_body({"text": "tepel", "type": "aanraking"})
    assert gezien["k"] in ("eerste_keer", "ontmaagd")


def test_instorting_herwapent_met_gewenning(state_met_klok):
    """Zonder de gewenning weg te halen: kan een geoefende zone nog instorten?"""
    s, fake = state_met_klok
    s.persistent["bloos"] = 0.64
    s.persistent["bravoure"] = 0.4
    s.on_body({"text": "tepel", "type": "aanraking", "sterkte": 0.4})
    assert _instortingen(s) == 1

    fake.advance(400)
    for _ in range(30):
        s.on_body({"text": "tepel", "type": "aanraking", "sterkte": 0.4})

    assert _instortingen(s) == 2


def _climaxen(s):
    return [d for n, d in s.event_bus.events if n == "climax"]

def test_climax_boven_de_grens(state_met_klok):
    s, _ = state_met_klok
    s.persistent["nat"]["clitoris"] = 1.0
    s.on_body({"text": "clitoris", "type": "aanraking", "sterkte": 0.4})
    assert _climaxen(s)


def test_geen_climax_onder_de_grens(state_met_klok):
    s, _ = state_met_klok
    s.persistent["nat"]["clitoris"] = 0.3
    s.on_body({"text": "clitoris", "type": "aanraking", "sterkte": 0.4})
    assert not _climaxen(s)


def test_geen_climax_bij_pijn(state_met_klok):
    s, _ = state_met_klok
    s.persistent["nat"]["vagina"] = 1.0
    s.persistent["pijn"]["vagina"] = 0.5
    s.on_body({"text": "vagina", "type": "penetratie", "sterkte": 0.95, "diepte": 0.9})
    assert not _climaxen(s)


def test_tweede_climax_binnen_cooldown_genegeerd(state_met_klok):
    s, fake = state_met_klok
    s.persistent["nat"]["clitoris"] = 1.0
    s.on_body({"text": "clitoris", "type": "aanraking", "sterkte": 0.4})
    assert len(_climaxen(s)) == 1

    fake.advance(120)
    s.persistent["nat"]["clitoris"] = 1.0
    s.on_body({"text": "clitoris", "type": "aanraking", "sterkte": 0.4})
    assert len(_climaxen(s)) == 1


def test_na_cooldown_weer_mogelijk(state_met_klok):
    s, fake = state_met_klok
    s.persistent["nat"]["clitoris"] = 1.0
    s.on_body({"text": "clitoris", "type": "aanraking", "sterkte": 0.4})

    fake.advance(CLIMAX_COOLDOWN + 10)
    s.persistent["nat"]["clitoris"] = 1.0
    s.on_body({"text": "clitoris", "type": "aanraking", "sterkte": 0.4})
    assert len(_climaxen(s)) == 2


def test_overgevoeligheid_zakt(state_met_klok):
    s, fake = state_met_klok
    s.persistent["nat"]["clitoris"] = 1.0
    s.on_body({"text": "clitoris", "type": "aanraking", "sterkte": 0.4})
    assert s.persistent["overgevoelig"]["clitoris"] > 0

    fake.advance(6 * 60)
    s.on_body({"text": "clitoris", "type": "aanraking", "sterkte": 0.4})
    assert s.persistent["overgevoelig"]["clitoris"] == pytest.approx(0.125, abs=0.01)


def test_gewend_stopt_op_het_plafond(state):
    s, _ = state
    for _ in range(40):
        s.on_body({"text": "tepel", "type": "aanraking"})
    assert s.persistent["gewend"]["tepel_links"] == GEWEND_MAX


def test_climax_is_haalbaar_vanaf_nul(state_met_klok):
    s, _ = state_met_klok
    for _ in range(30):
        s.on_body({"text": "clitoris", "type": "aanraking", "sterkte": 0.4})
    assert _climaxen(s)


def test_cooldown_is_per_zone(state_met_klok):
    s, fake = state_met_klok
    s.persistent["nat"]["clitoris"] = 1.0
    s.persistent["nat"]["vulva"] = 1.0
    s.on_body({"text": "clitoris", "type": "aanraking", "sterkte": 0.4})
    s.on_body({"text": "vulva", "type": "aanraking", "sterkte": 0.4})
    assert len(_climaxen(s)) == 2


def test_kies_gebruikt_het_woord():
    import random

    random.seed(3)
    assert any("dat puntje" in tekst.kies("ontmaagd", "clitoris", True) for _ in range(30))


def test_comfort_begint_op_de_startwaarde(state):
    s, _ = state
    assert s.comfort_zone("vagina") == pytest.approx(0.4)
    assert s.comfort_zone("onbekend") == pytest.approx(0.5)


def test_comfort_stijgt_bij_een_aanraking(state):
    s, _ = state
    s.on_body({"text": "vagina", "zone": "vagina", "type": "aanraking", "sterkte": 0.5})
    assert s.comfort_zone("vagina") == pytest.approx(0.42)


def test_comfort_rem_per_dag(state):
    s, _ = state
    for _ in range(20):
        s.verhoog_comfort("vagina")
    assert s.comfort_zone("vagina") == pytest.approx(0.5)


def test_nieuwe_dag_heft_de_rem_op(state):
    s, _ = state
    for _ in range(20):
        s.verhoog_comfort("vagina")
    s.persistent["comfort_dag"]["datum"] = "1999-01-01"
    s.verhoog_comfort("vagina")
    assert s.comfort_zone("vagina") == pytest.approx(0.52)


def test_comfort_nooit_boven_het_plafond(state):
    s, _ = state
    for _ in range(200):
        s.persistent["comfort_dag"]["datum"] = "x"
        s.verhoog_comfort("vagina")
    assert s.comfort_zone("vagina") == pytest.approx(0.7)


def test_decay_stopt_op_de_startwaarde(state):
    s, _ = state
    s.persistent["comfort_zone"]["vagina"] = 0.55
    s.persistent["laatste_event_ts"] = clock.now() - 86400 * 30
    s._decay()
    assert s.comfort_zone("vagina") == pytest.approx(0.4)
    assert "vagina" not in s.persistent["comfort_zone"]


def test_pijn_verhoogt_comfort_niet(state):
    s, _ = state
    s.on_body({"text": "vagina", "zone": "vagina", "type": "aanraking", "sterkte": 0.95})
    assert s.comfort_zone("vagina") == pytest.approx(0.4)


def test_dezelfde_sterkte_is_pijn_zonder_comfort(state):
    s, bus = state
    s.on_body({"text": "vagina", "zone": "vagina", "type": "aanraking", "sterkte": 0.8})
    klassen = [d["klasse"] for n, d in bus.events if n == "body_reactie"]
    assert klassen[-1] == "pijn"


def test_pijn_drempel_schuift_mee_met_comfort(state):
    s, bus = state
    s.persistent["comfort_zone"]["vagina"] = 0.7
    s.on_body({"text": "vagina", "zone": "vagina", "type": "aanraking", "sterkte": 0.8})
    klassen = [d["klasse"] for n, d in bus.events if n == "body_reactie"]
    assert klassen[-1] != "pijn"


def test_nieuwsgierigheid_hoog_bij_onbekende_zone(state):
    s, _ = state
    assert s.nieuwsgierigheid("vagina") == pytest.approx(0.6)


def test_nieuwsgierigheid_bij_oude_state_zonder_waarde(state):
    s, _ = state
    s.persistent["telling"]["vagina"] = 1
    assert s.nieuwsgierigheid("vagina") == pytest.approx(0.4)


def test_aanraking_verlaagt_nieuwsgierigheid(state):
    s, _ = state
    s.on_body({"text": "vagina", "zone": "vagina", "type": "aanraking", "sterkte": 0.5})
    assert s.nieuwsgierigheid("vagina") == pytest.approx(0.45)


def test_nieuwsgierigheid_zakt_naar_nul(state):
    s, _ = state
    s.persistent["nieuwsgierigheid"]["vagina"] = 0.05
    s._daal_nieuwsgierigheid("vagina")
    assert s.nieuwsgierigheid("vagina") == pytest.approx(0.0)


def test_nieuwsgierigheid_herstelt_na_stilte(state):
    s, _ = state
    s.persistent["nieuwsgierigheid"]["vagina"] = 0.2
    s.persistent["laatste_event_ts"] = clock.now() - 86400 * 10
    s._decay()
    assert s.nieuwsgierigheid("vagina") == pytest.approx(NIEUWS_MAX)


def test_nieuwsgierigheid_niet_boven_max(state):
    s, _ = state
    s.persistent["nieuwsgierigheid"]["vagina"] = 0.69
    s.persistent["laatste_event_ts"] = clock.now() - 86400 * 5
    s._decay()
    assert s.nieuwsgierigheid("vagina") == pytest.approx(NIEUWS_MAX)


def test_pijn_verlaagt_nieuwsgierigheid_ook(state):
    s, _ = state
    s.on_body({"text": "vagina", "zone": "vagina", "type": "aanraking", "sterkte": 0.95})
    assert s.nieuwsgierigheid("vagina") == pytest.approx(0.45)


def test_ervaring_halveert_de_herstel_stijging(state):
    s, _ = state
    s.persistent["nieuwsgierigheid"]["vagina"] = 0.2
    s.persistent["ervaring"]["vagina"] = 0.9
    s.persistent["laatste_event_ts"] = clock.now() - 86400 * 2
    s._decay()
    met_ervaring = s.nieuwsgierigheid("vagina")

    s.persistent["nieuwsgierigheid"]["vagina"] = 0.2
    s.persistent["ervaring"]["vagina"] = 0.1
    s.persistent["laatste_event_ts"] = clock.now() - 86400 * 2
    s._decay()
    zonder_ervaring = s.nieuwsgierigheid("vagina")

    assert met_ervaring < zonder_ervaring


def test_schaambeen_is_een_eigen_zone(state):
    s, _ = state
    assert s._zone_uit_tekst("over mijn schaambeen", {}) == "schaambeen"
    assert s._zone_uit_tekst("over mijn schaamstreek", {}) == "vulva"


def test_billen_onder_bouwt_op(state):
    s, _ = state
    s.on_body({"text": "billen onder", "type": "aanraking", "sterkte": 0.5})
    assert s.persistent["nat"]["billen_onder"] > 0.0


class NepGesteldheid:
    def stijfheid(self):
        return 1.0


def test_hoge_drempel_blijft_haalbaar(state, monkeypatch):
    s, bus = state
    monkeypatch.setattr(tekst, "fragment", lambda zone, laatste="": "FRAGMENT")
    bus.modules = {"gesteldheid": NepGesteldheid()}
    s.persistent["ervaring"]["vagina"] = 1.0
    s.persistent["bloos"] = 0.96
    s.on_body({"text": "vagina", "type": "aanraking", "sterkte": 0.5})
    teksten = [d["text"] for n, d in bus.events if n == "body_reactie"]
    assert teksten and "FRAGMENT" in teksten[-1]


def test_lage_bloes_geeft_geen_fragment(state, monkeypatch):
    s, bus = state
    monkeypatch.setattr(tekst, "fragment", lambda zone, laatste="": "FRAGMENT")
    s.persistent["ervaring"]["vagina"] = 1.0
    s.persistent["bloos"] = 0.1
    s.on_body({"text": "vagina", "type": "aanraking", "sterkte": 0.3})
    teksten = [d["text"] for n, d in bus.events if n == "body_reactie"]
    assert teksten and "FRAGMENT" not in teksten[-1]


def test_bedekte_geoefende_zone_blijft_onder_het_plafond(state):
    s, bus = state
    s._zin = lambda klasse, zone, bloos, drempel, arousal=None: str(drempel)

    class NepKleding:
        def drempel_bonus(self, zone):
            return 0.20

    bus.modules = {"kleding": NepKleding()}
    s.persistent["ervaring"]["vagina"] = 1.0
    s.on_body({"text": "vagina", "type": "aanraking", "sterkte": 0.5})
    teksten = [d["text"] for n, d in bus.events if n == "body_reactie"]
    # bedekt én geoefend telt nog op, en blijft onder de noodrem
    assert 0.85 < float(teksten[-1]) < SPRAAK_MAX


class NepCtx:
    def __init__(self, mag):
        self.mag = mag

    def can_interrupt(self):
        return self.mag


def test_geen_initiatief_buiten_can_interrupt(state, monkeypatch):
    s, bus = state
    bus.modules = {"context_manager": NepCtx(False)}
    monkeypatch.setattr(s, "arousal", lambda minuten=0.0: 0.4)
    s.persistent["telling"]["vagina"] = 2
    s.on_body({"text": "vagina", "type": "aanraking", "sterkte": 0.5})
    assert not [d for n, d in bus.events if n == "initiatief_voorstel"]


def test_initiatief_bij_nieuwsgierigheid_boven_comfort(state, monkeypatch):
    s, bus = state
    bus.modules = {"context_manager": NepCtx(True)}
    monkeypatch.setattr(s, "arousal", lambda minuten=0.0: 0.4)
    s.persistent["telling"]["vagina"] = 2
    s.persistent["nieuwsgierigheid"]["vagina"] = 0.6
    s.on_body({"text": "vagina", "type": "aanraking", "sterkte": 0.5})
    voorstellen = [d for n, d in bus.events if n == "initiatief_voorstel"]
    assert voorstellen and voorstellen[0]["zone"] == "vagina"
    assert voorstellen[0]["text"].endswith("?")


def test_geen_tweede_initiatief_binnen_het_gat(state, monkeypatch):
    s, bus = state
    bus.modules = {"context_manager": NepCtx(True)}
    monkeypatch.setattr(s, "arousal", lambda minuten=0.0: 0.4)
    s.on_body({"text": "vagina", "type": "aanraking", "sterkte": 0.5})
    s.persistent["nieuwsgierigheid"]["vagina"] = 0.6
    s.persistent["telling"]["vagina"] = 2
    s.on_body({"text": "vagina", "type": "aanraking", "sterkte": 0.5})
    assert len([d for n, d in bus.events if n == "initiatief_voorstel"]) == 1


def test_geen_initiatief_als_het_al_vertrouwd_is(state, monkeypatch):
    s, bus = state
    bus.modules = {"context_manager": NepCtx(True)}
    monkeypatch.setattr(s, "arousal", lambda minuten=0.0: 0.4)
    s.persistent["comfort_zone"]["vagina"] = 0.7
    s.persistent["telling"]["vagina"] = 2
    s.on_body({"text": "vagina", "type": "aanraking", "sterkte": 0.5})
    assert not [d for n, d in bus.events if n == "initiatief_voorstel"]


def test_geen_initiatief_buiten_de_arousalband(state, monkeypatch):
    s, bus = state
    bus.modules = {"context_manager": NepCtx(True)}
    monkeypatch.setattr(s, "arousal", lambda minuten=0.0: 0.95)
    s.persistent["telling"]["vagina"] = 2
    s.on_body({"text": "vagina", "type": "aanraking", "sterkte": 0.5})
    assert not [d for n, d in bus.events if n == "initiatief_voorstel"]


def test_initiatief_herhaalt_het_laatste_niets():
    eerste = tekst.initiatief("vagina")
    assert eerste
    assert tekst.initiatief("vagina", eerste) != eerste


def test_stop_breekt_de_aanraking_af(state):
    s, bus = state
    s.on_body({"text": "vagina", "type": "aanraking", "sterkte": 0.5})
    nat_voor = s.persistent["nat"]["vagina"]
    s.on_body({"text": "stop", "type": "aanraking", "sterkte": 0.9})
    laatste = [d for n, d in bus.events if n == "body_reactie"][-1]
    assert laatste["klasse"] == "rem"
    assert laatste["zone"] == "vagina"
    assert s.persistent["nat"]["vagina"] == pytest.approx(nat_voor)


def test_stop_zet_een_rem_venster(state):
    s, _ = state
    s.on_body({"text": "vagina", "type": "aanraking", "sterkte": 0.5})
    s.on_body({"text": "stop", "type": "aanraking", "sterkte": 0.9})
    assert s.persistent["rem_tot"] > clock.now()


def test_binnen_de_rem_geen_gewone_zin(state):
    s, bus = state
    s.on_body({"text": "vagina", "type": "aanraking", "sterkte": 0.5})
    s.on_body({"text": "stop", "type": "aanraking", "sterkte": 0.9})
    s.on_body({"text": "vagina", "type": "aanraking", "sterkte": 0.5})
    teksten = [d["text"] for n, d in bus.events if n == "body_reactie"]
    assert teksten[-1] in tekst.REM


def test_na_de_rem_weer_gewoon(state):
    s, bus = state
    s.persistent["rem_tot"] = clock.now() - 1
    s.on_body({"text": "vagina", "type": "aanraking", "sterkte": 0.5})
    teksten = [d["text"] for n, d in bus.events if n == "body_reactie"]
    assert teksten[-1] not in tekst.REM


def test_stop_raakt_comfort_niet(state):
    s, _ = state
    s.on_body({"text": "vagina", "type": "aanraking", "sterkte": 0.5})
    voor = s.comfort_zone("vagina")
    s.on_body({"text": "stop", "type": "aanraking", "sterkte": 0.9})
    assert s.comfort_zone("vagina") == pytest.approx(voor)


def test_rem_herhaalt_niet():
    eerste = tekst.rem()
    assert eerste
    assert tekst.rem(eerste) != eerste


def test_geen_initiatief_bij_de_eerste_aanraking(state, monkeypatch):
    s, bus = state
    bus.modules = {"context_manager": NepCtx(True)}
    monkeypatch.setattr(s, "arousal", lambda minuten=0.0: 0.4)
    s.on_body({"text": "vagina", "type": "aanraking", "sterkte": 0.5})
    assert not [d for n, d in bus.events if n == "initiatief_voorstel"]


def test_climax_tijdens_rem_krijgt_een_climaxzin(state):
    s, bus = state
    s.persistent["rem_tot"] = clock.now() + 60
    s.persistent["maagd"]["vagina"] = False
    s.persistent["nat"]["vagina"] = 0.9
    s.on_body({"text": "vagina", "type": "penetratie", "sterkte": 0.4, "diepte": 0.3})
    reacties = [d for n, d in bus.events if n == "body_reactie" and d["klasse"] != "aftercare"]
    assert reacties[-1]["klasse"] == "climax"
    assert reacties[-1]["text"] not in tekst.REM


def test_billen_groeit_traag(state):
    s, _ = state
    s.on_body({"text": "billen", "type": "aanraking", "sterkte": 0.4})
    assert s.persistent["ervaring"]["billen"] == pytest.approx(0.01)


def _diep(zone):
    return {"text": zone, "type": "penetratie", "sterkte": 0.5, "diepte": 0.9, "rek": 0.2}


def test_harde_grens_op_rectum(state):
    s, bus = state
    s.on_body(_diep("rectum"))
    laatste = [d for n, d in bus.events if n == "body_reactie"][-1]
    assert laatste["klasse"] == "grens"
    assert laatste["text"] in tekst.GRENS


def test_harde_grens_verdwijnt_met_ervaring(state):
    s, bus = state
    s.persistent["ervaring"]["rectum"] = 0.5
    s.on_body(_diep("rectum"))
    laatste = [d for n, d in bus.events if n == "body_reactie"][-1]
    assert laatste["klasse"] != "grens"


def test_harde_grens_wint_van_comfort(state):
    s, bus = state
    s.persistent["comfort_zone"]["rectum"] = 0.9
    s.on_body(_diep("rectum"))
    laatste = [d for n, d in bus.events if n == "body_reactie"][-1]
    assert laatste["klasse"] == "grens"


def test_ondiep_op_rectum_geeft_geen_grens(state):
    s, bus = state
    s.on_body({"text": "rectum", "type": "penetratie", "sterkte": 0.4, "diepte": 0.3, "rek": 0.2})
    laatste = [d for n, d in bus.events if n == "body_reactie"][-1]
    assert laatste["klasse"] != "grens"


def test_grens_herhaalt_niet():
    eerste = tekst.grens()
    assert eerste
    assert tekst.grens(eerste) != eerste


def test_grens_geeft_geen_comfort(state):
    s, _ = state
    voor = s.comfort_zone("rectum")
    s.on_body(_diep("rectum"))
    assert s.comfort_zone("rectum") == pytest.approx(voor)


def test_instorting_wint_van_een_grens(state):
    s, bus = state
    s.persistent["bloos"] = 0.64
    s.persistent["bravoure"] = 0.5
    s.on_body(_diep("rectum"))
    laatste = [d for n, d in bus.events if n == "body_reactie"][-1]
    assert laatste["klasse"] == "grens"
    assert laatste["text"] in tekst.INSTORTING
    assert [d for n, d in bus.events if n == "bravoure_instorting"]


def test_aftercare_opent_bij_hoge_arousal(state, monkeypatch):
    s, bus = state
    monkeypatch.setattr(s, "arousal", lambda minuten=0.0: 0.9)
    s.on_body({"text": "vagina", "type": "aanraking", "sterkte": 0.5})
    assert s.persistent["na_tot"] > clock.now()
    assert [d for n, d in bus.events if n == "body_reactie"][-1]["text"] in tekst.GRAP


def test_aftercare_blokkeert_een_voorstel(state, monkeypatch):
    s, bus = state
    monkeypatch.setattr(s, "arousal", lambda minuten=0.0: 0.9)
    s.persistent["telling"]["vagina"] = 5
    s.persistent["nieuwsgierigheid"]["vagina"] = 0.6
    bus.modules = {"context_manager": NepCtx(True)}
    s.on_body({"text": "vagina", "type": "aanraking", "sterkte": 0.5})
    s.on_body({"text": "vagina", "type": "aanraking", "sterkte": 0.5})
    assert not [d for n, d in bus.events if n == "initiatief_voorstel"]
    assert [d for n, d in bus.events if n == "body_reactie"][-1]["text"] in tekst.STIL


def test_aftercare_halveert_gewend_bij_het_sluiten(state):
    s, _ = state
    # andere zone, want de aangeraakte zone krijgt er meteen weer 1.0 bij
    s.persistent["gewend"] = {"clitoris": 2.0}
    s.persistent["telling"] = {"vagina": 4}
    s.persistent["na_begin"] = clock.now() - 4000
    s.persistent["na_tot"] = clock.now() - 601
    s.on_body({"text": "vagina", "type": "aanraking", "sterkte": 0.5})
    assert s.persistent["gewend"]["clitoris"] == pytest.approx(1.0)
    assert s.persistent["telling"] == {"vagina": 1}


def test_aftercare_is_korter_met_ervaring(state):
    s, _ = state
    s.persistent["ervaring"]["clitoris"] = 0.9
    s.persistent["nat"]["clitoris"] = 1.0
    s.on_body({"text": "clitoris", "type": "aanraking", "sterkte": 0.4})
    assert s.persistent["na_tot"] - clock.now() < 600
    assert s.persistent["na_afwerend"] is False


def test_aftercare_blijft_mogelijk_bij_volle_ervaring(state):
    s, _ = state
    s.persistent["ervaring"]["clitoris"] = 1.0
    s.persistent["nat"]["clitoris"] = 1.0
    s.on_body({"text": "clitoris", "type": "aanraking", "sterkte": 0.4})
    assert s.persistent["na_tot"] > clock.now()


def test_aftercare_blijft_weg_bij_lage_arousal(state, monkeypatch):
    s, _ = state
    monkeypatch.setattr(s, "arousal", lambda minuten=0.0: 0.3)
    s.on_body({"text": "vagina", "type": "aanraking", "sterkte": 0.5})
    assert not s.persistent["na_tot"]


def test_aftercare_herhaalt_niet():
    eerste = tekst.aftercare("stil")
    assert eerste
    assert tekst.aftercare("stil", eerste) != eerste


def test_grens_laat_ervaring_en_maagd_staan(state):
    s, _ = state
    s.on_body(_diep("rectum"))
    assert s.persistent["ervaring"]["rectum"] == pytest.approx(0.0)
    assert s.persistent["maagd"]["rectum"] is True


def test_geen_initiatief_zonder_context_manager(state, monkeypatch):
    s, bus = state
    monkeypatch.setattr(s, "arousal", lambda minuten=0.0: 0.4)
    s.persistent["telling"]["vagina"] = 2
    s.persistent["nieuwsgierigheid"]["vagina"] = 0.6
    s.on_body({"text": "vagina", "type": "aanraking", "sterkte": 0.5})
    assert not [d for n, d in bus.events if n == "initiatief_voorstel"]


def test_geen_initiatief_als_can_interrupt_klapt(state, monkeypatch):
    class Kapot:
        def can_interrupt(self):
            raise RuntimeError("boem")

    s, bus = state
    bus.modules = {"context_manager": Kapot()}
    monkeypatch.setattr(s, "arousal", lambda minuten=0.0: 0.4)
    s.persistent["telling"]["vagina"] = 2
    s.persistent["nieuwsgierigheid"]["vagina"] = 0.6
    s.on_body({"text": "vagina", "type": "aanraking", "sterkte": 0.5})
    assert not [d for n, d in bus.events if n == "initiatief_voorstel"]


def test_venster_kan_opnieuw_openen_na_sluiten(state, monkeypatch):
    s, _ = state
    monkeypatch.setattr(s, "arousal", lambda minuten=0.0: 0.9)
    s.persistent["na_begin"] = clock.now() - 4000
    s.persistent["na_tot"] = clock.now() - 601
    s.on_body({"text": "vagina", "type": "aanraking", "sterkte": 0.5})
    assert not s.persistent["na_tot"]  # deze beurt sluit en nazindert
    s.on_body({"text": "vagina", "type": "aanraking", "sterkte": 0.5})
    assert s.persistent["na_tot"] > clock.now()


def test_venster_overleeft_een_herstart(state):
    s, bus = state
    s.persistent["na_begin"] = clock.now() - 100
    s.persistent["na_tot"] = clock.now() + 600
    s._opslaan()
    nieuw = bs.BodyState(bus)
    assert nieuw.persistent["na_tot"] > clock.now()
    assert nieuw._aftercare() in ("stil", "afwerend")


def test_snapshot_draagt_beide_arousalwaarden(state):
    s, _ = state
    s.persistent["nat"]["vagina"] = 0.8
    snap = s.snapshot(0.1)
    assert snap["arousal"] == pytest.approx(0.1)
    assert snap["arousal_actueel"] > 0.1


def test_echo_zet_een_waarde(state):
    s, _ = state
    s.on_emotion({"trigger": "verlegenheid"})
    assert s.echo() == ("bloos", pytest.approx(0.15))


def test_echo_stapelt_niet(state):
    s, _ = state
    for _ in range(10):
        s.on_emotion({"trigger": "verlegenheid"})
    # een nieuwe echo vervangt de oude in plaats van erbij op te tellen
    assert s.echo() == ("bloos", pytest.approx(0.15))


def test_onbekende_trigger_doet_niets(state):
    s, _ = state
    s.on_emotion({"trigger": "iets_anders"})
    assert s.echo() is None


def test_echo_zakt_weg(state):
    s, _ = state
    s.on_emotion({"trigger": "verlegenheid"})
    s.persistent["laatste_event_ts"] = clock.now() - 60 * 60
    s._decay()
    assert s.echo() is None


def test_bloos_echo_verhoogt_de_stap(state):
    s, _ = state

    def schoon():
        s.persistent["bloos"] = 0.0
        s.persistent["gewend"] = {}
        s.persistent["telling"] = {}
        s.persistent["ervaring"] = {}
        s.persistent["comfort_zone"] = {}
        s.persistent["maagd"] = {}

    schoon()
    s.on_body({"text": "tepel", "type": "aanraking", "sterkte": 0.4})
    zonder = s.persistent["bloos"]

    schoon()
    s.on_emotion({"trigger": "verlegenheid"})
    s.on_body({"text": "tepel", "type": "aanraking", "sterkte": 0.4})
    assert s.persistent["bloos"] > zonder


def test_nat_echo_verhoogt_de_stap(state):
    s, _ = state

    def schoon():
        s.persistent["nat"]["vulva"] = 0.0
        s.persistent["gewend"] = {}
        s.persistent["telling"] = {}
        s.persistent["ervaring"] = {}
        s.persistent["comfort_zone"] = {}
        s.persistent["maagd"] = {}
        s.persistent["bloos"] = 0.0

    schoon()
    s.on_body({"text": "vulva", "type": "aanraking", "sterkte": 0.4})
    zonder = s.persistent["nat"]["vulva"]

    schoon()
    s.on_emotion({"trigger": "excitement"})
    s.on_body({"text": "vulva", "type": "aanraking", "sterkte": 0.4})
    assert s.persistent["nat"]["vulva"] > zonder


def test_modus_overprikkeld_bij_pijn(state):
    s, _ = state
    s.persistent["pijn"]["vagina"] = 0.8
    assert s.modus() == "overprikkeld"


def test_modus_terughoudend_bij_hoge_bloos(state):
    s, _ = state
    s.persistent["bloos"] = 0.7
    assert s.modus() == "terughoudend"


def test_modus_open_bij_opwinding_zonder_bloos(state):
    s, _ = state
    s.persistent["nat"]["clitoris"] = 1.0
    assert s.modus() == "open"


def test_modus_valt_terug_op_vlak(state):
    s, _ = state
    assert s.modus() == "vlak"


def test_modus_wisselt_niet_binnen_de_minimumduur(state):
    s, _ = state
    s.modus()
    s.persistent["bloos"] = 0.7
    assert s.modus() == "vlak"


def test_overprikkeld_wisselt_meteen(state):
    s, _ = state
    s.modus()
    s.persistent["pijn"]["vagina"] = 0.9
    assert s.modus() == "overprikkeld"


def test_modus_changed_alleen_bij_een_wissel(state):
    s, bus = state
    s.modus()
    s.modus()
    assert len([d for n, d in bus.events if n == "modus_changed"]) == 1

def test_echo_boven_de_cap_wordt_geklemd(state_met_klok, monkeypatch):
    b, _ = state_met_klok
    monkeypatch.setitem(bs.ECHO, "excitement", ("bloos", 0.9))
    b.on_emotion({"trigger": "excitement"})
    assert b.echo() == ("bloos", ECHO_CAP)


def test_echo_wordt_bij_toepassing_verbruikt(state_met_klok):
    b, _ = state_met_klok
    b.persistent["echo"] = {"naam": "bloos", "waarde": 0.15}
    b.on_body({"text": "tepel_links", "type": "aanraking", "sterkte": 0.5})
    eerste = b.persistent["bloos"]
    assert eerste > 0.5
    assert b.persistent["echo"]["waarde"] == 0.0
    b.on_body({"text": "tepel_links", "type": "aanraking", "sterkte": 0.5})
    tweede = b.persistent["bloos"] - eerste
    # tweede aanraking: gewenning en minder restruimte, maar geen echo meer
    assert tweede < eerste * 0.5


def test_overprikkeld_blokkeert_een_voorstel(state, monkeypatch):
    s, bus = state
    bus.modules = {"context_manager": NepCtx(True)}
    monkeypatch.setattr(s, "arousal", lambda minuten=0.0: 0.4)
    s.persistent["telling"]["vagina"] = 2
    s.persistent["nieuwsgierigheid"]["vagina"] = 0.6
    s.persistent["pijn"]["vagina"] = 0.9
    s.on_body({"text": "vagina", "type": "aanraking", "sterkte": 0.5})
    assert not [d for n, d in bus.events if n == "initiatief_voorstel"]


def test_nat_echo_blijft_op_een_zone_zonder_nat(state_met_klok):
    b, _ = state_met_klok
    b.persistent["echo"] = {"naam": "nat", "waarde": 0.15}
    b.on_body({"text": "benen", "type": "aanraking", "sterkte": 0.5})
    assert b.persistent["echo"]["waarde"] == 0.15


def test_paar_zet_open_vanuit_vlak(state_met_klok, monkeypatch):
    b, _ = state_met_klok
    monkeypatch.setattr(b, "arousal", lambda minuten=0.0: 0.45)
    b.persistent["bloos"] = 0.57
    b.modus()
    assert b.persistent["paar"] == ["uitkijkend", "zenuwachtig"]
    assert b.persistent["modus"] == "open"


def test_paar_verlegt_terughoudend_niet(state_met_klok, monkeypatch):
    b, _ = state_met_klok
    monkeypatch.setattr(b, "arousal", lambda minuten=0.0: 0.45)
    b.persistent["bloos"] = 0.7
    b.modus()
    assert b.persistent["paar"] == ["uitkijkend", "zenuwachtig"]
    assert b.persistent["modus"] == "terughoudend"


def test_maar_een_paar_en_de_eerste_wint(state_met_klok, monkeypatch):
    b, _ = state_met_klok
    monkeypatch.setattr(b, "arousal", lambda minuten=0.0: 0.58)
    b.persistent["bloos"] = 0.57
    b.modus()
    assert b.persistent["paar"] == ["uitkijkend", "zenuwachtig"]


def test_overprikkeld_laat_geen_paar_toe(state_met_klok, monkeypatch):
    b, _ = state_met_klok
    monkeypatch.setattr(b, "arousal", lambda minuten=0.0: 0.45)
    b.persistent["bloos"] = 0.7
    b.persistent["pijn"]["vagina"] = 0.9
    b.modus()
    assert b.persistent["modus"] == "overprikkeld"
    assert b.persistent["paar"] == []


def test_paar_valt_weg_zonder_combinatie(state_met_klok, monkeypatch):
    b, _ = state_met_klok
    monkeypatch.setattr(b, "arousal", lambda minuten=0.0: 0.45)
    b.persistent["bloos"] = 0.7
    b.modus()
    assert b.persistent["paar"]
    b.persistent["modus_ts"] = 0.0
    monkeypatch.setattr(b, "arousal", lambda minuten=0.0: 0.4)
    b.persistent["bloos"] = 0.2
    b.modus()
    assert b.persistent["paar"] == []


def test_snapshot_draagt_het_paar(state_met_klok, monkeypatch):
    b, _ = state_met_klok
    monkeypatch.setattr(b, "arousal", lambda minuten=0.0: 0.45)
    b.persistent["bloos"] = 0.7
    b.modus()
    assert b.snapshot()["paar"] == ["uitkijkend", "zenuwachtig"]


def test_kutje_is_vulva(state):
    s, bus = state
    s.on_body({"text": "ik raak je kutje aan", "type": "aanraking", "sterkte": 0.5})
    laatste = [d for n, d in bus.events if n == "body_reactie"][-1]
    assert laatste["zone"] == "vulva"


def test_paar_kleurt_de_stilte(state_met_klok, monkeypatch):
    b, _ = state_met_klok
    monkeypatch.setattr(b, "arousal", lambda minuten=0.0: 0.95)
    monkeypatch.setattr(bs.tekst, "fragment", lambda z, l="": "FRAG")
    monkeypatch.setattr(bs.tekst, "onzeker", lambda l="": "ONZ")
    b.persistent["paar"] = ["uitkijkend", "zenuwachtig"]
    assert b._zin("aanraking", "tepel_links", 0.95, 0.5, 0.95) == "ONZ"


def test_zonder_paar_de_gewone_stilte(state_met_klok, monkeypatch):
    b, _ = state_met_klok
    monkeypatch.setattr(b, "arousal", lambda minuten=0.0: 0.95)
    monkeypatch.setattr(bs.tekst, "fragment", lambda z, l="": "FRAG")
    monkeypatch.setattr(bs.tekst, "onzeker", lambda l="": "ONZ")
    assert b._zin("aanraking", "tepel_links", 0.95, 0.5, 0.95) == "FRAG"


def test_vitals_volgen_arousal(state_met_klok, monkeypatch):
    b, _ = state_met_klok
    monkeypatch.setattr(b, "arousal", lambda minuten=0.0: 0.1)
    laag = b.snapshot()["hartslag"]
    monkeypatch.setattr(b, "arousal", lambda minuten=0.0: 0.9)
    assert b.snapshot()["hartslag"] > laag
    assert 55 <= b.snapshot()["hartslag"] <= 140


def test_brein_toestand_geeft_alleen_cijfers(state_met_klok, monkeypatch):
    b, _ = state_met_klok
    monkeypatch.setattr(b, "arousal", lambda minuten=0.0: 0.5)
    t = b.brein_toestand()
    assert set(t) == {"ademhaling", "hartslag"}
    assert t["hartslag"] > t["ademhaling"]
