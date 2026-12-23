# tests/test_woord_kandidaten.py
"""
Tests voor punt 83 (woord_kandidaten.py): nieuwe woorden uit definities en
voorbeeldzinnen als VOORSTEL, pas na een tweede tekst, en nooit zonder Kevins
bevestiging.

Alles draait op een tijdelijke concepts.json en een tijdelijk tellerbestand
(tmp_path); je echte data wordt nooit aangeraakt.
"""
import json

import pytest

import core.semantic as semantic_mod
from core.event_bus import EventBus
from core.intent_router import IntentRouter
from core.semantic import ConceptStore, SemanticConceptsModule
from modules.knowledge import woord_kandidaten as wk


@pytest.fixture
def omgeving(tmp_path, monkeypatch):
    echte_klasse = ConceptStore
    concepts = str(tmp_path / "data" / "concepts.json")
    log = str(tmp_path / "logs" / "concepts.jsonl")
    monkeypatch.setattr(semantic_mod, "ConceptStore", lambda: echte_klasse(concepts, log))
    bus = EventBus()
    sem = SemanticConceptsModule(bus)
    for woord in ["ziekte", "ramp", "mens", "gordijn"]:
        sem.sense_engine.add_sense(woord, f"een {woord}", source="user", confidence=1.0)
    pad = tmp_path / "data" / "woord_kandidaten.json"
    module = wk.WoordKandidaten(bus, sem=sem, pad=pad, nu=lambda: 1000.0)
    antwoorden = []
    bus.subscribe("chat_response", lambda d, *a, **k: antwoorden.append(d.get("text", "")))
    return bus, sem, module, antwoorden, pad


# ---------------------------------------------------------------- tellen
def test_een_woord_in_een_tekst_is_nog_geen_voorstel(omgeving):
    _, _, module, _, _ = omgeving
    module.verwerk_tekst("Een ziekte is een toestand waarin je lichaam niet goed werkt.", "ziekte")
    assert module.voorstellen() == []
    assert "toestand" in module.data["kandidaten"]


def test_een_woord_in_twee_teksten_wordt_een_voorstel(omgeving):
    _, _, module, _, _ = omgeving
    module.verwerk_tekst("Een ziekte is een toestand waarin je lichaam niet goed werkt.", "ziekte")
    module.verwerk_tekst("Verstikking is een toestand zonder genoeg lucht.", "verstikking")
    assert "toestand" in module.voorstellen()


def test_dezelfde_tekst_twee_keer_telt_een_keer(omgeving):
    _, _, module, _, _ = omgeving
    zin = "Een ziekte is een toestand waarin je lichaam niet goed werkt."
    module.verwerk_tekst(zin, "ziekte")
    module.verwerk_tekst(zin, "ziekte")
    assert len(module.data["kandidaten"]["toestand"]["teksten"]) == 1
    assert module.voorstellen() == []


def test_filter_slaat_bekende_en_nutteloze_woorden_over(omgeving):
    _, _, module, _, _ = omgeving
    module.verwerk_tekst("De ziekte van de mens is een ramp en het gordijn is dicht.", "ziekte")
    k = module.data["kandidaten"]
    assert "ziekte" not in k          # het woord zelf
    assert "mens" not in k            # bestaat al als concept
    assert "ramp" not in k
    assert "gordijn" not in k
    assert "de" not in k and "een" not in k and "het" not in k   # stopwoorden
    assert "van" not in k


def test_meervoud_van_een_bekend_woord_wordt_overgeslagen(omgeving):
    _, _, module, _, _ = omgeving
    module.verwerk_tekst("Ze hing de gordijnen op in de kamer.", "ophangen")
    assert "gordijnen" not in module.data["kandidaten"]


def test_lege_of_rare_invoer_geeft_geen_fout(omgeving):
    _, _, module, _, _ = omgeving
    assert module.verwerk_tekst("", "x") == 0
    assert module.verwerk_tekst(None, None) == 0
    assert module.verwerk_tekst("12345 !!! ?", "x") == 0


# ---------------------------------------------------------------- via de bus
def test_teach_en_example_events_worden_geteld(omgeving):
    bus, _, module, _, _ = omgeving
    bus.publish("teach_concept", {"word": "ziekte", "meaning": "Een ziekte is een toestand van het lichaam."})
    bus.publish("teach_example", {"word": "vertraging", "sentence": "Door de toestand ontstond vertraging."})
    assert "toestand" in module.voorstellen()


# ---------------------------------------------------------------- tonen en beslissen
def _maak_voorstel(module):
    module.verwerk_tekst("Een ziekte is een toestand van het lichaam.", "ziekte")
    module.verwerk_tekst("Verstikking is een toestand zonder lucht.", "verstikking")


def test_nieuwe_woorden_toont_lijst_met_nummer(omgeving):
    bus, _, module, antwoorden, _ = omgeving
    _maak_voorstel(module)
    bus.publish("intent_woord_kandidaten_toon", {})
    assert "1. toestand (2x)" in antwoorden[-1]


def test_nieuwe_woorden_zonder_voorstel_legt_uit_waarom(omgeving):
    bus, _, _, antwoorden, _ = omgeving
    bus.publish("intent_woord_kandidaten_toon", {})
    assert "nog geen nieuwe woorden" in antwoorden[-1]


def test_neem_woord_over_maakt_een_leeg_concept(omgeving):
    bus, sem, module, antwoorden, _ = omgeving
    _maak_voorstel(module)
    bus.publish("intent_woord_kandidaten_toon", {})
    assert not sem.store.has_concept("toestand")        # tot nu toe niets opgeslagen
    bus.publish("intent_woord_kandidaten_neem", {"nummer": 1, "alles": False})
    assert sem.store.has_concept("toestand")
    assert sem.store.get_concept("toestand")["senses"][0]["definition"] == "unknown"
    assert "toestand" not in module.data["kandidaten"]
    assert "Opgeslagen" in antwoorden[-1]


def test_laat_woord_vallen_komt_nooit_terug(omgeving):
    bus, sem, module, _, _ = omgeving
    _maak_voorstel(module)
    bus.publish("intent_woord_kandidaten_toon", {})
    bus.publish("intent_woord_kandidaten_vallen", {"nummer": 1})
    assert not sem.store.has_concept("toestand")
    module.verwerk_tekst("Een toestand is hier een toestand.", "iets")
    module.verwerk_tekst("Nog een toestand in een tekst.", "iets")
    assert "toestand" not in module.voorstellen()


def test_neem_alle_woorden_over(omgeving):
    bus, sem, module, _, _ = omgeving
    module.verwerk_tekst("Een toestand met veel gevolgen.", "ziekte")
    module.verwerk_tekst("Een toestand met weinig gevolgen.", "ziekte")
    bus.publish("intent_woord_kandidaten_toon", {})
    bus.publish("intent_woord_kandidaten_neem", {"nummer": None, "alles": True})
    assert sem.store.has_concept("toestand")
    assert sem.store.has_concept("gevolgen")


def test_nummer_zonder_lijst_of_buiten_bereik_doet_niets(omgeving):
    bus, sem, module, antwoorden, _ = omgeving
    _maak_voorstel(module)
    bus.publish("intent_woord_kandidaten_neem", {"nummer": 1, "alles": False})
    assert "Typ eerst 'nieuwe woorden'" in antwoorden[-1]
    assert not sem.store.has_concept("toestand")
    bus.publish("intent_woord_kandidaten_toon", {})
    bus.publish("intent_woord_kandidaten_neem", {"nummer": 9, "alles": False})
    assert "tussen 1 en 1" in antwoorden[-1]
    assert not sem.store.has_concept("toestand")


def test_lijst_verloopt_na_tien_minuten(omgeving):
    bus, sem, module, antwoorden, _ = omgeving
    _maak_voorstel(module)
    bus.publish("intent_woord_kandidaten_toon", {})
    module.nu = lambda: 1000.0 + wk.LIJST_GELDIG_SECONDEN + 1
    bus.publish("intent_woord_kandidaten_neem", {"nummer": 1, "alles": False})
    assert "Typ eerst 'nieuwe woorden'" in antwoorden[-1]
    assert not sem.store.has_concept("toestand")


# ---------------------------------------------------------------- opslag
def test_teller_blijft_bewaard_en_corrupt_bestand_geeft_leeg(omgeving, tmp_path):
    bus, sem, module, _, pad = omgeving
    module.verwerk_tekst("Een toestand met veel gevolgen.", "ziekte")
    assert json.loads(pad.read_text(encoding="utf-8"))["kandidaten"]["toestand"]
    nieuw = wk.WoordKandidaten(EventBus(), sem=sem, pad=pad)
    assert "toestand" in nieuw.data["kandidaten"]
    pad.write_text("{kapot", encoding="utf-8")
    assert wk.WoordKandidaten(EventBus(), sem=sem, pad=pad).data == {"kandidaten": {}, "afgewezen": []}


def test_snoeien_houdt_de_teller_klein(omgeving, monkeypatch):
    _, _, module, _, _ = omgeving
    monkeypatch.setattr(wk, "MAX_KANDIDATEN", 3)
    for i in range(6):
        module.data["kandidaten"][f"woord{i}"] = {"teksten": ["x"], "voorbeeld": "x", "eerste": float(i)}
    module._snoei()
    assert sorted(module.data["kandidaten"]) == ["woord3", "woord4", "woord5"]


# ---------------------------------------------------------------- router-commando's
@pytest.mark.parametrize("zin, verwacht", [
    ("nieuwe woorden", "toon"),
    ("Nieuwe woorden?", "toon"),
    ("woordkandidaten", "toon"),
    ("neem woord 2 over", "neem"),
    ("neem alle woorden over", "alles"),
    ("laat woord 3 vallen", "vallen"),
])
def test_commando_wordt_herkend(zin, verwacht):
    t = zin.lower().strip().rstrip("?.! ")
    r = IntentRouter
    treffers = {
        "toon": r._WK_TOON.match(t), "neem": r._WK_NEEM.match(t),
        "alles": r._WK_NEEM_ALLES.match(t), "vallen": r._WK_VALLEN.match(t),
    }
    assert treffers[verwacht]
    assert not any(v for k, v in treffers.items() if k != verwacht)


@pytest.mark.parametrize("zin", [
    "neem 2 over",              # van knowledge_proposals.py
    "neem alles over",          # idem
    "laat 2 vallen",            # idem
    "wat zijn nieuwe woorden",
    "neem woord over",
])
def test_andere_commando_s_blijven_ongemoeid(zin):
    t = zin.lower().strip()
    r = IntentRouter
    assert not (r._WK_TOON.match(t) or r._WK_NEEM.match(t)
                or r._WK_NEEM_ALLES.match(t) or r._WK_VALLEN.match(t))


# ---------------------------------------------------------------- woord is intussen een concept
def _zet_kandidaat(module, woord, aantal=3):
    module.data["kandidaten"][woord] = {
        "teksten": [f"tekst {i} met {woord}" for i in range(aantal)],
        "voorbeeld": f"Een voorbeeld met {woord}.",
        "eerste": 1.0,
    }


def test_woord_dat_intussen_een_concept_is_staat_niet_meer_in_de_lijst(omgeving):
    """Live gezien (18 december 2026): woorden die met 'teach' waren geleerd
    (zonder eerst 'neem woord N over') bleven in 'nieuwe woorden' staan."""
    _, sem, module, _, _ = omgeving
    _zet_kandidaat(module, "boterham")
    _zet_kandidaat(module, "dorp")
    assert module.voorstellen() == ["boterham", "dorp"]

    sem.sense_engine.add_sense("boterham", "een sneetje brood met beleg", source="user", confidence=1.0)
    assert module.voorstellen() == ["dorp"]


def test_nieuwe_woorden_toont_een_geleerd_woord_niet_meer(omgeving):
    bus, sem, module, antwoorden, _ = omgeving
    _zet_kandidaat(module, "boterham")
    _zet_kandidaat(module, "dorp")
    sem.sense_engine.add_sense("boterham", "een sneetje brood met beleg", source="user", confidence=1.0)
    bus.publish("intent_woord_kandidaten_toon", {})
    tekst = antwoorden[-1]
    assert "dorp" in tekst
    assert "boterham" not in tekst
    assert tekst.count("1. ") == 1 and "2. " not in tekst


def test_nummers_kloppen_na_het_overslaan_van_een_concept(omgeving):
    """Het getoonde nummer moet bij het juiste woord horen."""
    bus, sem, module, antwoorden, _ = omgeving
    _zet_kandidaat(module, "boterham", aantal=5)
    _zet_kandidaat(module, "dorp", aantal=4)
    _zet_kandidaat(module, "kust", aantal=3)
    sem.sense_engine.add_sense("boterham", "een sneetje brood", source="user", confidence=1.0)
    bus.publish("intent_woord_kandidaten_toon", {})
    bus.publish("intent_woord_kandidaten_vallen", {"nummer": 1})
    assert "dorp" in module.data["afgewezen"]
    assert "kust" not in module.data["afgewezen"]


def test_woord_zonder_concept_blijft_gewoon_voorgesteld(omgeving):
    _, _, module, _, _ = omgeving
    _zet_kandidaat(module, "kust")
    assert module.voorstellen() == ["kust"]


def test_zonder_semantic_blijft_alles_voorgesteld(tmp_path):
    """Zonder sem kan de teller niet controleren; dan blijft alles zichtbaar."""
    bus = EventBus()
    module = wk.WoordKandidaten(bus, sem=None, pad=tmp_path / "wk.json", nu=lambda: 1000.0)
    _zet_kandidaat(module, "kust")
    assert module.voorstellen() == ["kust"]