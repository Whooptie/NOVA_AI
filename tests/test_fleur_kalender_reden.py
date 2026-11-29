"""Tests voor reden bij niet doorgegaan, Fleur-stemmingen, leren en de tip (fleur_kalender.py).

Nep-bus, nep-klok en tijdelijk bestand: de echte data/ blijft onaangeroerd.
Uitvoeren: pytest tests/test_fleur_kalender_reden.py -v
"""

from datetime import date, datetime, timedelta

import pytest

from modules.time import cyclus as c
from modules.time import fleur_kalender as fk
from test_fleur_kalender import NepBus, Klok, zeg, laatste_item


@pytest.fixture
def opstelling(tmp_path):
    bus = NepBus()
    klok = Klok(datetime(2026, 11, 28, 13, 55))     # zaterdag
    module = fk.FleurKalender(bus, pad=str(tmp_path / "fk.json"), klok=klok)
    bus.modules["fleur_kalender"] = module
    return module, bus, klok, tmp_path / "fk.json"


def voeg(module, datum, soort="seks", afloop="gedaan", begon="kevin", tijd="21:00", redenen=None, wilde=None):
    regel = {"datum": datum, "tijd": tijd, "soort": soort, "begon": begon, "afloop": afloop, "wilde_niet": wilde}
    if redenen:
        regel["redenen"] = redenen
    module.status["items"].append(regel)


def stem(module, datum, naam, tijd="20:00", sterkte=2):
    module.status["items"].append({"type": "stemming", "datum": datum, "tijd": tijd,
                                   "stemming": naam, "sterkte": sterkte})


# ----------------------------------------------------------------------
# reden bij niet doorgegaan
# ----------------------------------------------------------------------
@pytest.mark.parametrize("zin", [
    "fleur seks wilde die te moe", "fleur seks ze wilde niet te moe", "fleur seks ze was te moe",
    "fleur seks ze wilde niet, moe", "fleur seks ik probeerde maar ze wilde niet omdat ze moe was",
])
def test_reden_betekent_niet_doorgegaan(opstelling, zin):
    afgehandeld, antw = zeg(opstelling, zin)
    assert afgehandeld and "niet doorgegaan" in antw and "reden: moe" in antw
    i = laatste_item(opstelling[0])
    assert i["soort"] == "seks" and i["afloop"] == "niet doorgegaan" and i["redenen"] == ["moe"]


def test_bijnaam_van_reden_wordt_herkend(opstelling):
    zeg(opstelling, "fleur seks ze was vermoeid")
    assert laatste_item(opstelling[0])["redenen"] == ["moe"]


def test_twee_redenen(opstelling):
    zeg(opstelling, "fleur seks wilde niet, moe en hoofdpijn")
    assert laatste_item(opstelling[0])["redenen"] == ["moe", "hoofdpijn"]


def test_wie_wilde_niet_wordt_ingevuld(opstelling):
    zeg(opstelling, "fleur seks ik begon ze was te moe")
    i = laatste_item(opstelling[0])
    assert i["begon"] == "kevin" and i["wilde_niet"] == "fleur"


def test_zonder_reden_blijft_alles_zoals_het_was(opstelling):
    zeg(opstelling, "fleur seks ik begon")
    i = laatste_item(opstelling[0])
    assert "redenen" not in i and i["afloop"] == "gedaan"


def test_onbekende_reden_vraagt_en_voegt_toe(opstelling):
    module = opstelling[0]
    _, vraag = zeg(opstelling, "fleur seks ik probeerde maar ze wilde niet bezorgd")
    assert "'bezorgd' ken ik nog niet" in vraag and "'reden'" in vraag
    assert module.status["items"] == []
    _, antw = zeg(opstelling, "ja")
    assert "Nieuwe reden toegevoegd: bezorgd" in antw
    assert "bezorgd" in module.status["redenen"]
    assert laatste_item(module)["redenen"] == ["bezorgd"] and laatste_item(module)["afloop"] == "niet doorgegaan"


def test_onbekende_reden_als_bijnaam(opstelling):
    module = opstelling[0]
    zeg(opstelling, "fleur seks ze wilde niet slapjes")
    _, antw = zeg(opstelling, "moe")
    assert "andere naam voor moe" in antw
    assert "slapjes" in module.status["redenen"]["moe"]
    assert laatste_item(module)["redenen"] == ["moe"]
    zeg(opstelling, "fleur seks ze was slapjes")
    assert laatste_item(module)["redenen"] == ["moe"]


def test_onbekende_reden_nee_noteert_niets(opstelling):
    module = opstelling[0]
    zeg(opstelling, "fleur seks ze wilde niet bezorgd")
    _, antw = zeg(opstelling, "nee")
    assert "niets" in antw and module.status["items"] == []


def test_laatste_reden_achteraf(opstelling):
    module = opstelling[0]
    zeg(opstelling, "fleur seks ik probeerde maar ze wilde niet")
    assert "redenen" not in laatste_item(module)
    _, antw = zeg(opstelling, "fleur laatste reden hoofdpijn")
    assert "Reden 'hoofdpijn' gezet" in antw
    assert laatste_item(module)["redenen"] == ["hoofdpijn"]


def test_laatste_reden_zonder_niet_doorgegaan(opstelling):
    zeg(opstelling, "fleur seks ik begon")
    assert "nog geen 'niet doorgegaan'" in zeg(opstelling, "fleur laatste reden moe")[1]


def test_laatste_reden_onbekend(opstelling):
    zeg(opstelling, "fleur seks ze wilde niet")
    assert "nog niet als reden" in zeg(opstelling, "fleur laatste reden raar")[1]


def test_redenen_beheren(opstelling):
    module = opstelling[0]
    assert "moe (ook: vermoeid" in zeg(opstelling, "fleur redenen")[1]
    assert "Nieuwe reden toegevoegd: jaloers" in zeg(opstelling, "fleur reden toevoegen jaloers")[1]
    assert "ken ik al" in zeg(opstelling, "fleur reden toevoegen moe")[1]
    assert "verwijderd" in zeg(opstelling, "fleur reden verwijderen jaloers")[1]
    assert "jaloers" not in module.status["redenen"]


def test_overzicht_toont_redenen(opstelling):
    module = opstelling[0]
    voeg(module, "2026-11-01", afloop="niet doorgegaan", redenen=["moe"])
    voeg(module, "2026-11-05", afloop="niet doorgegaan", redenen=["moe", "hoofdpijn"])
    voeg(module, "2026-11-09")
    antw = zeg(opstelling, "fleur overzicht")[1]
    assert "Redenen bij niet doorgegaan: moe 2x, hoofdpijn 1x" in antw


def test_kalender_toont_reden(opstelling):
    voeg(opstelling[0], "2026-11-03", afloop="niet doorgegaan", redenen=["moe"], begon="kevin", wilde="fleur")
    antw = zeg(opstelling, "fleur kalender")[1]
    assert "reden: moe" in antw


def test_bestaande_regels_zonder_redenen_werken_nog(opstelling):
    voeg(opstelling[0], "2026-11-03", afloop="niet doorgegaan")
    assert "niet doorgegaan" in zeg(opstelling, "fleur laatste")[1]
    assert "1x niet doorgegaan" in zeg(opstelling, "fleur overzicht")[1]


# ----------------------------------------------------------------------
# stemmingen van Fleur
# ----------------------------------------------------------------------
@pytest.mark.parametrize("zin", ["fleur moe", "fleur is moe", "fleur voelt zich moe", "fleur was moe"])
def test_stemming_noteren(opstelling, zin):
    afgehandeld, antw = zeg(opstelling, zin)
    assert afgehandeld and "stemming van Fleur" in antw and "moe" in antw
    i = laatste_item(opstelling[0])
    assert i["type"] == "stemming" and i["stemming"] == "moe" and i["datum"] == "2026-11-28"
    assert i["tijd"] == "13:55" and i["sterkte"] == 2


def test_stemming_bijnaam_en_sterkte(opstelling):
    zeg(opstelling, "fleur is heel kwaad")
    i = laatste_item(opstelling[0])
    assert i["stemming"] == "boos" and i["sterkte"] == 3
    zeg(opstelling, "fleur is een beetje verdrietig")
    assert laatste_item(opstelling[0])["sterkte"] == 1


def test_stemming_met_datum_en_uur(opstelling):
    zeg(opstelling, "fleur blij gisteren om 20:15")
    i = laatste_item(opstelling[0])
    assert i["stemming"] == "blij" and i["datum"] == "2026-11-27" and i["tijd"] == "20:15"


def test_stemming_telt_niet_als_activiteit(opstelling):
    module = opstelling[0]
    zeg(opstelling, "fleur boos")
    assert module.items() == [] and len(module.stemmingen()) == 1
    assert "Er staat nog niets" not in zeg(opstelling, "fleur laatste")[1]


def test_stemming_in_kalender_en_overzicht(opstelling):
    module = opstelling[0]
    stem(module, "2026-11-10", "moe")
    stem(module, "2026-11-12", "moe")
    stem(module, "2026-11-12", "blij", tijd="22:00")
    voeg(module, "2026-11-12", soort="knuffelen")
    kal = zeg(opstelling, "fleur kalender")[1]
    assert "Fleur: moe" in kal and "Stemming Fleur: moe 2x, blij 1x" in kal
    assert "Stemming Fleur (3 noteringen op 2 dagen): moe 2x, blij 1x" in zeg(opstelling, "fleur overzicht")[1]


def test_onbekende_stemming_met_is_vraagt(opstelling):
    module = opstelling[0]
    _, vraag = zeg(opstelling, "fleur is chagrijnig")       # bijnaam van prikkelbaar: bekend
    assert "Genoteerd" in vraag and laatste_item(module)["stemming"] == "prikkelbaar"
    _, vraag = zeg(opstelling, "fleur is gezellig")
    assert "'gezellig' ken ik nog niet" in vraag and "'stemming'" in vraag
    assert len(module.status["items"]) == 1
    _, antw = zeg(opstelling, "ja")
    assert "Nieuwe stemming toegevoegd: gezellig" in antw
    assert laatste_item(module)["stemming"] == "gezellig"


def test_onbekend_woord_zonder_intro_kan_soort_of_stemming_zijn(opstelling):
    module = opstelling[0]
    _, vraag = zeg(opstelling, "fleur massage")
    assert "'soort'" in vraag and "'stemming'" in vraag
    zeg(opstelling, "stemming")
    assert "massage" in module.status["stemmingen"] and laatste_item(module)["type"] == "stemming"


def test_onbekend_woord_met_wie_is_altijd_een_soort(opstelling):
    _, vraag = zeg(opstelling, "fleur massage ik begon")
    assert "'stemming'" not in vraag and "'soort'" in vraag


def test_stemmingen_beheren(opstelling):
    module = opstelling[0]
    assert "blij (ook: vrolijk" in zeg(opstelling, "fleur stemmingen")[1]
    zeg(opstelling, "fleur stemming toevoegen nerveus")
    assert "nerveus" in module.status["stemmingen"]
    assert "verwijderd" in zeg(opstelling, "fleur stemming verwijderen nerveus")[1]


def test_stemming_ongedaan(opstelling):
    module = opstelling[0]
    zeg(opstelling, "fleur boos")
    antw = zeg(opstelling, "fleur kalender laatste ongedaan")[1]
    assert "stemming boos" in antw and module.status["items"] == []


def test_stemming_met_onleesbare_datum(opstelling):
    assert "datum" in zeg(opstelling, "fleur moe 31 februari")[1]


def test_soort_wint_van_stemming_bij_gedeeld_woord(opstelling):
    # "pijn" staat bij stemmingen en redenen, maar niet bij soorten: dit blijft een stemming
    zeg(opstelling, "fleur pijn")
    assert laatste_item(opstelling[0])["type"] == "stemming"


def test_vraag_met_vraagteken_wordt_niet_genoteerd(opstelling):
    assert zeg(opstelling, "fleur moe?")[0] is False


# ----------------------------------------------------------------------
# cyclus-guard
# ----------------------------------------------------------------------
def test_cyclus_laat_kalenderzin_met_ongesteld_met_rust(tmp_path):
    bus = NepBus()
    klok = Klok(datetime(2026, 11, 28, 13, 55))
    kal = fk.FleurKalender(bus, pad=str(tmp_path / "k.json"), klok=klok)
    cy = c.CyclusModule(bus, pad=str(tmp_path / "c.json"), klok=klok, start_loop=False)
    bus.modules.update({"fleur_kalender": kal, "cyclus": cy})
    assert cy.verwerk_zin("fleur seks ze is ongesteld") is False
    assert cy.starts() == []
    assert kal.verwerk_zin("fleur seks ze is ongesteld") is True
    assert laatste_item(kal)["redenen"] == ["ongesteld"]
    # en de gewone zin blijft werken
    assert cy.verwerk_zin("fleur is ongesteld geworden") is True
    assert len(cy.starts()) == 1


def test_cyclus_werkt_zonder_kalendermodule(tmp_path):
    bus = NepBus()
    klok = Klok(datetime(2026, 11, 28, 13, 55))
    cy = c.CyclusModule(bus, pad=str(tmp_path / "c.json"), klok=klok, start_loop=False)
    bus.modules["cyclus"] = cy
    assert cy.verwerk_zin("fleur is ongesteld geworden") is True


# ----------------------------------------------------------------------
# leren: inzichten over niet doorgegaan, redenen en stemming
# ----------------------------------------------------------------------
def test_inzicht_niet_doorgegaan_met_redenen_en_stemming(opstelling):
    module = opstelling[0]
    for n in range(6):
        voeg(module, f"2026-11-{n + 1:02d}", afloop="gedaan", begon="kevin")
    for n, datum in enumerate(["2026-11-10", "2026-11-12", "2026-11-14", "2026-11-16"]):
        voeg(module, datum, afloop="niet doorgegaan", begon="kevin", wilde="fleur", redenen=["moe"], tijd="01:00")
        stem(module, datum, "moe")
    antw = zeg(opstelling, "fleur inzichten")[1]
    assert "Niet doorgegaan: 4 van 10 pogingen (40%)" in antw
    assert "Redenen die genoteerd stonden: moe 4x" in antw
    assert "Daarvan probeerde jij 4x en Fleur 0x" in antw
    assert "Meestal 's nachts" in antw
    assert "4 keer was dat 'moe'" in antw


def test_inzicht_stemming_verband_met_cyclus(opstelling):
    module, bus, klok, pad = opstelling
    cy = c.CyclusModule(bus, pad=str(pad) + ".cyclus", klok=klok, start_loop=False)
    bus.modules["cyclus"] = cy
    starts = [date(2026, 8, 1) + timedelta(days=28 * n) for n in range(4)]
    for s in starts:
        cy.registreer_start(s)
    for s in starts[:3]:                       # elke cyclus: 'prikkelbaar' op dag 22 t/m 25 (luteaal)
        for dag in (22, 23, 24, 25):
            stem(module, (s + timedelta(days=dag)).isoformat(), "prikkelbaar")
    antw = zeg(opstelling, "fleur inzichten")[1]
    assert "Verband tussen Fleur's stemming en haar cyclus" in antw
    assert "'prikkelbaar'" in antw and "na de eisprong: 12 van 12" in antw


def test_inzicht_stemming_te_weinig_data(opstelling):
    module, bus, klok, pad = opstelling
    bus.modules["cyclus"] = c.CyclusModule(bus, pad=str(pad) + ".cyclus", klok=klok, start_loop=False)
    stem(module, "2026-11-10", "moe")
    assert "nog te weinig stemmingen" in zeg(opstelling, "fleur inzichten")[1]


# ----------------------------------------------------------------------
# tip
# ----------------------------------------------------------------------
def test_tip_met_te_weinig_gegevens(opstelling):
    voeg(opstelling[0], "2026-11-20")
    antw = zeg(opstelling, "fleur tip")[1]
    assert "nog te weinig" in antw and "minstens 30" in antw and "Laatst: 8 dagen geleden" in antw


def test_tip_met_genoeg_gegevens(opstelling):
    module = opstelling[0]
    d = date(2026, 9, 1)
    n = 0
    while n < 36:                                   # 36 pogingen: vrijdag lukt altijd, zondag nooit
        if d.weekday() == 4:
            voeg(module, d.isoformat(), afloop="gedaan")
            n += 1
        elif d.weekday() == 6:
            voeg(module, d.isoformat(), afloop="niet doorgegaan", redenen=["moe"])
            n += 1
        d += timedelta(days=1)
    antw = zeg(opstelling, "fleur tip")[1]
    assert "op basis van 36 pogingen" in antw
    assert "vr 4 dec" in antw and "100% ging door" in antw
    assert "Zij beslist" in antw
    assert antw.index("vr 4 dec") < (antw.index("zo 29 nov") if "zo 29 nov" in antw else 10 ** 6)


def test_tip_per_soort_en_onbekende_soort(opstelling):
    assert "ken ik niet als soort" in zeg(opstelling, "fleur tip blabla")[1]
    assert "Tip (knuffelen)" in zeg(opstelling, "fleur tip knuffelen")[1]


def test_tip_noemt_stemming_van_vandaag(opstelling):
    module = opstelling[0]
    d = date(2026, 9, 1)
    for n in range(32):
        voeg(module, (d + timedelta(days=n)).isoformat(), afloop="gedaan" if n % 2 else "niet doorgegaan")
    stem(module, "2026-11-28", "moe")
    for datum in ("2026-09-02", "2026-09-04", "2026-09-06"):
        stem(module, datum, "moe")
    antw = zeg(opstelling, "fleur tip")[1]
    assert "Vandaag staat 'moe' genoteerd" in antw


# ----------------------------------------------------------------------
# "gevraagd" en bijnamen van rug
# ----------------------------------------------------------------------
@pytest.mark.parametrize("zin", ["fleur rugje gevraagd en gedaan", "fleur rug gevraagd", "fleur rug ze vroeg erom"])
def test_gevraagd_betekent_fleur_begon(opstelling, zin):
    afgehandeld, antw = zeg(opstelling, zin)
    assert afgehandeld and "Fleur begon" in antw
    i = laatste_item(opstelling[0])
    assert i["soort"] == "rug" and i["begon"] == "fleur" and i["afloop"] == "gedaan"


def test_ik_heb_gevraagd_blijft_kevin(opstelling):
    zeg(opstelling, "fleur rug ik heb gevraagd")
    assert laatste_item(opstelling[0])["begon"] == "kevin"


def test_gevraagd_maar_niet_doorgegaan(opstelling):
    zeg(opstelling, "fleur rugje gevraagd maar niet gedaan, te moe")
    i = laatste_item(opstelling[0])
    assert i["afloop"] == "niet doorgegaan" and i["begon"] == "fleur" and i["redenen"] == ["moe"]


def test_oude_opslag_krijgt_nieuwe_bijnamen(tmp_path):
    import json
    pad = tmp_path / "oud.json"
    pad.write_text(json.dumps({"soorten": {"rug": ["rugmassage"], "seks": []}, "items": []}), encoding="utf-8")
    module = fk.FleurKalender(NepBus(), pad=str(pad), klok=Klok(datetime(2026, 11, 29, 10, 0)))
    assert module.soort_van("rugje") == "rug"