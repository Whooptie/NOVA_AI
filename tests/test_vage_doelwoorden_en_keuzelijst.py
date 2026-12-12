# tests/test_vage_doelwoorden_en_keuzelijst.py
"""
Tests voor twee kleine fixes van 12 december 2026, voortgekomen uit de controle
van 61 afgeleide is_a-relaties (9 december 2026).

1. Punt 26: `_auto_extract_is_a` leidt geen is_a meer af naar een vaag doelwoord
   (situatie, toestel, stof, ding, voorwerp, teken, stuk, ...). Concrete
   doelwoorden (dier, gereedschap, kledingstuk) werken nog zoals voorheen.
2. Punt 28: de keuzelijst van de relatie-flow ("ik ken meerdere betekenissen
   voor X, welke bedoel je?") toont geen afgewezen betekenissen meer.

Alles draait op een tijdelijke concepts.json (tmp_path); je echte data wordt
nooit aangeraakt.
"""
import pytest

import core.semantic as semantic_mod
from core.event_bus import EventBus
from core.semantic import ConceptStore, SemanticConceptsModule


@pytest.fixture
def omgeving(tmp_path, monkeypatch):
    echte_klasse = ConceptStore
    concepts = str(tmp_path / "data" / "concepts.json")
    log = str(tmp_path / "logs" / "concepts.jsonl")
    monkeypatch.setattr(semantic_mod, "ConceptStore", lambda: echte_klasse(concepts, log))
    bus = EventBus()
    sem = SemanticConceptsModule(bus)
    chat = []
    bus.subscribe("chat_response", lambda d, *a, **k: chat.append(d.get("text", "")))
    return sem, chat


def _is_a_doelwoorden(sem, woord):
    concept = sem.store.get_concept(woord)
    return [
        r["target"]
        for s in concept["senses"]
        for r in s.get("relations", [])
        if r.get("type") == "is_a"
    ]


# ---------------------------------------------------------------- punt 26
@pytest.mark.parametrize("definitie, vaag_doel", [
    ("een toestel waarmee je gewicht meet", "toestel"),
    ("een situatie waarin er te weinig eten is", "situatie"),
    ("een stof die vuil verwijdert", "stof"),
    ("een voorwerp dat ijzer aantrekt", "voorwerp"),
    ("een ding dat je kunt dragen", "ding"),
    ("een teken dat je rust hebt", "teken"),
    ("een stuk dat los zit", "stuk"),
])
def test_vaag_doelwoord_geeft_geen_is_a(omgeving, definitie, vaag_doel):
    sem, _ = omgeving
    sem.teach_engine.teach("testwoord", definitie)
    assert vaag_doel not in _is_a_doelwoorden(sem, "testwoord")
    assert _is_a_doelwoorden(sem, "testwoord") == []


def test_vaag_doelwoord_ook_in_de_vorm_met_is_een(omgeving):
    sem, _ = omgeving
    sem.teach_engine.teach("weegschaal", "Een weegschaal is een toestel dat gewicht meet.")
    assert _is_a_doelwoorden(sem, "weegschaal") == []


def test_concreet_doelwoord_werkt_nog(omgeving):
    sem, _ = omgeving
    sem.teach_engine.teach("hond", "een dier dat blaft")
    assert "dier" in _is_a_doelwoorden(sem, "hond")


def test_concreet_doelwoord_met_is_een_vorm(omgeving):
    sem, _ = omgeving
    sem.teach_engine.teach("planeet", "Een planeet is een hemellichaam dat rond een ster draait.")
    assert "hemellichaam" in _is_a_doelwoorden(sem, "planeet")


def test_afgeleide_relatie_blijft_unverified(omgeving):
    sem, _ = omgeving
    sem.teach_engine.teach("hond", "een dier dat blaft")
    rel = [
        r for s in sem.store.get_concept("hond")["senses"]
        for r in s.get("relations", []) if r["type"] == "is_a"
    ][0]
    assert rel["status"] == "unverified"


# ---------------------------------------------------------------- punt 28
def _maak_toestand(sem, wiki_afwijzen):
    s1 = sem.sense_engine.add_sense(
        "toestand", "de informatie over een dynamisch systeem", source="wikipedia",
        confidence=0.7, pos="noun")
    s2 = sem.sense_engine.add_sense(
        "toestand", "de manier waarop iets of iemand er op een bepaald moment aan toe is",
        source="user", confidence=1.0, pos="noun")
    sem.sense_engine.add_sense("vertraging", "iets dat te laat is", source="user",
                               confidence=1.0, pos="noun")
    if wiki_afwijzen:
        sem.reject_sense("toestand", s1["sense_id"])
    return s1, s2


def test_afgewezen_betekenis_staat_niet_meer_in_de_keuzelijst(omgeving):
    sem, chat = omgeving
    s1, s2 = _maak_toestand(sem, wiki_afwijzen=True)
    sem.flow_engine.start_relation_flow("vertraging", "is_a", "toestand")
    # Er is nog maar één echte betekenis: geen vraag, meteen de bevestiging.
    assert not any("meerdere betekenissen" in t for t in chat)
    assert any("Mag ik onthouden" in t for t in chat)
    assert sem.flow_engine.pending_relation["object_sense_id"] == s2["sense_id"]


def test_twee_echte_betekenissen_geven_nog_steeds_een_vraag(omgeving):
    sem, chat = omgeving
    _maak_toestand(sem, wiki_afwijzen=False)
    sem.flow_engine.start_relation_flow("vertraging", "is_a", "toestand")
    vraag = [t for t in chat if "meerdere betekenissen" in t]
    assert len(vraag) == 1
    assert "1. " in vraag[0] and "2. " in vraag[0]


def test_nummer_klopt_met_de_getoonde_lijst(omgeving):
    """Is er een afgewezen betekenis, dan telt de keuze alleen de zichtbare betekenissen."""
    sem, chat = omgeving
    sem.sense_engine.add_sense("bank", "een financieel instituut", source="user",
                               confidence=1.0, pos="noun")
    s_afgewezen = sem.sense_engine.add_sense("bank", "een zandbank in de zee", source="user",
                                             confidence=0.5, pos="noun")
    s_meubel = sem.sense_engine.add_sense("bank", "een zitmeubel", source="user",
                                          confidence=0.4, pos="noun")
    sem.reject_sense("bank", s_afgewezen["sense_id"])
    sem.sense_engine.add_sense("zitplaats", "een plek om te zitten", source="user",
                               confidence=1.0, pos="noun")
    sem.flow_engine.start_relation_flow("zitplaats", "is_a", "bank")
    vraag = [t for t in chat if "meerdere betekenissen" in t][0]
    assert "zandbank" not in vraag
    assert "2. een zitmeubel" in vraag
    sem.flow_engine.handle_sense_choice("2")
    assert sem.flow_engine.pending_relation["object_sense_id"] == s_meubel["sense_id"]


# ---------------------------------------------------------------- punt 26, vervolg (12 dec, avond)
# Live gezien: "beschadiging" kreeg uit "een plek waar iets kapot is" een is_a naar "plek".
@pytest.mark.parametrize("definitie, vaag_doel", [
    ("een plek waar iets kapot of minder goed is gemaakt", "plek"),
    ("een plek om kleren in te stoppen", "plek"),
    ("een deel van het lichaam", "deel"),
    ("een aantal dingen die na elkaar komen", "aantal"),
])
def test_plek_deel_en_aantal_geven_geen_is_a(omgeving, definitie, vaag_doel):
    sem, _ = omgeving
    sem.teach_engine.teach("testwoord", definitie)
    assert vaag_doel not in _is_a_doelwoorden(sem, "testwoord")
    assert _is_a_doelwoorden(sem, "testwoord") == []