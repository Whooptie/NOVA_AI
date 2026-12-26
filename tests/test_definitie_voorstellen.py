# tests/test_definitie_voorstellen.py
"""
Tests voor is_a-voorstellen uit definities (punt 91, 26 december 2026):
core/definitie_is_a.py (de zoekregels), modules/knowledge/definitie_voorstellen.py
(het klaarzetten) en het commando "definities lezen" in de router.

Alles draait op een tijdelijke concepts.json (tmp_path); je echte data wordt nooit
aangeraakt.
"""
import pytest

import core.semantic as semantic_mod
from core.definitie_is_a import verzamel_voorstellen, vind_doelwoord
from core.intent_router import IntentRouter
from core.semantic import ConceptStore, SemanticConceptsModule
from modules.knowledge.definitie_voorstellen import DefinitieVoorstellen

ZN = frozenset({"water", "ruimte", "plant", "vocht"})
BN = frozenset()


def _doel(woord, definitie, zn=ZN, bn=BN):
    gevonden = vind_doelwoord(woord, definitie, zn, bn)
    return gevonden["doel"] if gevonden else None


# ---------------------------------------------------------
# vind_doelwoord()
# ---------------------------------------------------------
@pytest.mark.parametrize("woord,definitie,verwacht", [
    # bijvoeglijk naamwoord eerst, doelwoord al bekend
    ("nectar", "Nectar is het zoete vocht in een bloem waar bijen van drinken.", "vocht"),
    # onverbogen bijvoeglijk naamwoord uit de vaste lijst
    ("spons", "Een spons is een zacht voorwerp dat water opzuigt.", None),   # voorwerp = vaag
    # nieuw doelwoord achter een lidwoord
    ("brug", "Een brug is een bouwwerk waarmee je over water kunt.", "bouwwerk"),
    # verbogen bijvoeglijk naamwoord op -e
    ("hol", "Een hol is een ondergrondse ruimte waarin een dier woont.", "ruimte"),
    # zonder onderwerp
    ("garage", "de ruimte bij een huis waar je een auto in zet", "ruimte"),
    # zin eindigt na het doelwoord
    ("wc", "Een wc is een toilet.", "toilet"),
])
def test_doelwoord_gevonden(woord, definitie, verwacht):
    assert _doel(woord, definitie) == verwacht


@pytest.mark.parametrize("woord,definitie", [
    ("regel", "Een regel is een lijn tekst op een pagina."),                  # volgt geen volgwoord
    ("rivier", "Een rivier is een grote stroom water die naar zee loopt."),  # 'stroom' is vaag
    ("handvat", "Een handvat is het deel van een voorwerp."),                 # vaag doelwoord
    ("koken", "Koken is het bereiden van eten door het te verhitten."),       # werkwoord
    ("hitte", "Hitte is zeer hoge warmte in de lucht."),                      # geen lidwoord na 'is'
    ("zand", "Zand bestaat uit heel kleine korrels steen."),                  # andere vorm
    ("lens", "De lens in het oog is het doorzichtige deel achter de pupil."),  # begint met woord
    ("racket", "Een racket is een snaren- of houten bat met een handvat."),   # koppelteken
    ("tak", "Een tak is een los gedeelte van iets groters."),                 # vaag
    ("steun", "Een steun is een stuk dat iets overeind houdt."),              # 'stuk' vaag
])
def test_geen_doelwoord(woord, definitie):
    assert _doel(woord, definitie) is None


def test_doelwoord_is_niet_het_woord_zelf():
    assert _doel("boom", "Een boom is een boom met een stam.") is None


def test_bekend_en_nieuw_worden_onderscheiden():
    bekend = vind_doelwoord("nectar", "Nectar is het zoete vocht in een bloem.", ZN, BN)
    nieuw = vind_doelwoord("brug", "Een brug is een bouwwerk waarmee je over water kunt.", ZN, BN)
    assert bekend["bekend"] is True
    assert nieuw["bekend"] is False


def test_overgeslagen_woorden_worden_teruggegeven():
    gevonden = vind_doelwoord("hol", "Een hol is een ondergrondse ruimte waarin een dier woont.", ZN, BN)
    assert gevonden["overgeslagen"] == ["ondergrondse"]


# ---------------------------------------------------------
# verzamel_voorstellen()
# ---------------------------------------------------------
def _sense(sid, definitie, pos="noun", relaties=None, status="confirmed"):
    return {"sense_id": sid, "definition": definitie, "pos": pos,
            "relations": relaties or [], "status": status}


def _concepten():
    return {
        "ruimte": {"senses": [_sense("ruimte#1", "de plek waar iets in past")]},
        "kelder": {"senses": [_sense("kelder#1", "Een kelder is een ruimte onder de grond onder een huis.")]},
        "hal": {"senses": [_sense("hal#1", "Een hal is een ruime ruimte bij de ingang.",
                                  relaties=[{"type": "is_a", "target": "ruimte", "status": "confirmed"}])]},
        "zolder": {"senses": [_sense("zolder#1", "Een zolder is een ruimte onder het dak.",
                                     relaties=[{"type": "is_a", "target": "ruimte", "status": "rejected"}])]},
        "kast": {"senses": [_sense("kast#1", "Een kast is een ruimte met deuren.", status="rejected")]},
        "slapen": {"senses": [_sense("slapen#1", "Slapen is een rust voor je lichaam.", pos="verb")]},
        "kamer": {"senses": [_sense("kamer#1", "Een kamer is een ruimte in een huis.")]},
    }


def test_alleen_senses_zonder_is_a_en_zonder_afwijzing():
    woorden = [v["woord"] for v in verzamel_voorstellen(_concepten())]
    assert "kelder" in woorden and "kamer" in woorden
    assert "hal" not in woorden          # heeft al een is_a
    assert "kast" not in woorden         # afgewezen betekenis
    assert "slapen" not in woorden       # geen zelfstandig naamwoord


def test_zolder_met_afgewezen_is_a_wordt_opnieuw_voorgesteld_maar_niet_het_zelfde_doelwoord():
    # De afgewezen relatie telt niet als "heeft is_a", maar hetzelfde doelwoord komt niet terug.
    woorden = [v["woord"] for v in verzamel_voorstellen(_concepten())]
    assert "zolder" not in woorden


def test_bekende_doelwoorden_komen_eerst():
    concepten = _concepten()
    concepten["brug"] = {"senses": [_sense("brug#1", "Een brug is een bouwwerk waarmee je over water kunt.")]}
    voorstellen = verzamel_voorstellen(concepten)
    bekend = [v["bekend"] for v in voorstellen]
    assert bekend == sorted(bekend, reverse=True)


# ---------------------------------------------------------
# Module + router
# ---------------------------------------------------------
class NepBus:
    def __init__(self):
        self.modules = {}
        self.gepubliceerd = []
        self.luisteraars = {}

    def subscribe(self, event, functie, *args, **kwargs):
        self.luisteraars.setdefault(event, []).append(functie)

    def publish(self, event, data=None):
        self.gepubliceerd.append((event, data or {}))
        for functie in self.luisteraars.get(event, []):
            functie(data or {})

    def events(self, naam):
        return [d for e, d in self.gepubliceerd if e == naam]

    def leeg(self):
        self.gepubliceerd.clear()


@pytest.fixture
def omgeving(tmp_path, monkeypatch):
    echte_klasse = ConceptStore
    concepts = str(tmp_path / "data" / "concepts.json")
    log = str(tmp_path / "logs" / "concepts.jsonl")
    monkeypatch.setattr(semantic_mod, "ConceptStore", lambda: echte_klasse(concepts, log))
    bus = NepBus()
    sem = SemanticConceptsModule(bus)
    sem.store.concepts.update({
        "ruimte": {"senses": [_sense("ruimte#1", "de plek waar iets in past")]},
        "kelder": {"senses": [_sense("kelder#1", "Een kelder is een ruimte onder de grond onder een huis.")]},
        "brug": {"senses": [_sense("brug#1", "Een brug is een bouwwerk waarmee je over water kunt.")]},
    })
    module = DefinitieVoorstellen(bus, sem=sem)
    bus.modules["definitie_voorstellen"] = module
    bus.leeg()
    return sem, bus


def _relaties(sem, woord):
    return sem.store.get_concept(woord)["senses"][0]["relations"]


def test_voorstellen_worden_onbevestigd_klaargezet(omgeving):
    sem, bus = omgeving
    bus.publish("intent_definitie_voorstellen", {"aantal": None})
    kelder = _relaties(sem, "kelder")
    assert len(kelder) == 1
    assert kelder[0]["type"] == "is_a" and kelder[0]["target"] == "ruimte"
    assert kelder[0]["status"] == "unverified"
    assert kelder[0]["source"] == "auto_extract"
    assert kelder[0]["confidence"] == pytest.approx(0.8)
    brug = _relaties(sem, "brug")
    assert brug[0]["target"] == "bouwwerk"
    assert brug[0]["confidence"] == pytest.approx(0.7)


def test_het_antwoord_noemt_het_aantal_en_het_vervolgcommando(omgeving):
    sem, bus = omgeving
    bus.publish("intent_definitie_voorstellen", {"aantal": None})
    tekst = bus.events("layer4_response")[0]["text"]
    assert "2 voorstellen" in tekst
    assert "wat weet je niet zeker" in tekst


def test_aantal_beperkt_het_aantal_voorstellen(omgeving):
    sem, bus = omgeving
    bus.publish("intent_definitie_voorstellen", {"aantal": 1})
    gezet = [w for w in ("kelder", "brug") if _relaties(sem, w)]
    assert len(gezet) == 1
    assert "nog ongeveer 1" in bus.events("layer4_response")[0]["text"]


def test_tweede_keer_zet_niets_dubbel_klaar(omgeving):
    sem, bus = omgeving
    bus.publish("intent_definitie_voorstellen", {"aantal": None})
    bus.leeg()
    bus.publish("intent_definitie_voorstellen", {"aantal": None})
    assert len(_relaties(sem, "kelder")) == 1
    assert "geen definities meer" in bus.events("layer4_response")[0]["text"]


def test_afgewezen_voorstel_komt_niet_terug(omgeving):
    sem, bus = omgeving
    bus.publish("intent_definitie_voorstellen", {"aantal": None})
    _relaties(sem, "kelder")[0]["status"] = "rejected"
    bus.leeg()
    bus.publish("intent_definitie_voorstellen", {"aantal": None})
    assert len(_relaties(sem, "kelder")) == 1


def test_voorstellen_worden_opgeslagen(omgeving, tmp_path):
    sem, bus = omgeving
    bus.publish("intent_definitie_voorstellen", {"aantal": None})
    import json
    opgeslagen = json.load(open(tmp_path / "data" / "concepts.json", encoding="utf-8"))
    assert opgeslagen["kelder"]["senses"][0]["relations"][0]["status"] == "unverified"


@pytest.mark.parametrize("zin,aantal", [
    ("definities lezen", None),
    ("Definities lezen!", None),
    ("lees de definities", None),
    ("voorstellen uit definities", None),
    ("definities lezen 20", 20),
])
def test_router_herkent_het_commando(omgeving, zin, aantal):
    sem, bus = omgeving
    router = IntentRouter(bus, sem)
    bus.leeg()
    router.route({"text": zin})
    assert bus.events("intent_definitie_voorstellen") == [{"aantal": aantal}]


def test_router_negeert_het_commando_zonder_module(omgeving):
    sem, bus = omgeving
    del bus.modules["definitie_voorstellen"]
    router = IntentRouter(bus, sem)
    bus.leeg()
    router.route({"text": "definities lezen"})
    assert bus.events("intent_definitie_voorstellen") == []