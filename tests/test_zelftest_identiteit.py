"""De bewaker hangt als eigen stap in de zelftest en meldt zonder te blokkeren."""

from modules.body import identiteitsbewaker as bw
from modules.diagnose.zelftest import Zelftest, _STAPPEN, _VANGNET, beoordeel, maak_rapport


def test_identiteit_draait_in_elke_modus():
    assert dict(_STAPPEN)["identiteit"] == ("snel", "volledig", "alles")


def test_stap_geeft_de_vier_controles():
    res = Zelftest._stap_identiteit(object())
    assert res["gelukt"] is True
    assert {"zones", "kleding", "echo", "schaduw"} <= set(res)


def test_schone_identiteit_is_ok():
    schoon = {"zones": [], "kleding": [], "echo": [], "gelukt": True}
    assert beoordeel({"identiteit": schoon})["status"] == "ok"


def test_afwijking_is_let_op_geen_fout():
    vies = {"zones": ["zone 'navel' staat in body_map.json maar de router kent ze niet"],
            "kleding": [], "echo": [], "gelukt": True}
    oordeel = beoordeel({"identiteit": vies})
    assert oordeel["status"] == "let_op"
    assert oordeel["punten"] == ["identiteit: 1 afwijking tussen de data en de code"]


def test_crash_komt_in_het_vangnet():
    def stuk():
        raise RuntimeError("boem")

    res = {"identiteit": Zelftest._veilig(stuk, "identiteit", _VANGNET["identiteit"])}
    oordeel = beoordeel(res)
    assert oordeel["status"] == "let_op"
    assert "identiteit niet gecontroleerd" in oordeel["punten"][0]
    assert res["identiteit"]["zones"] == []


def test_rapport_noemt_de_afwijking():
    vies = {"zones": ["zone 'navel' staat in body_map.json maar de router kent ze niet"],
            "kleding": [], "echo": [], "gelukt": True}
    tekst = maak_rapport({"modus": "snel", "status": "let_op", "identiteit": vies,
                          "punten": ["identiteit: 1 afwijking tussen de data en de code"]})
    assert "\u2022 Bewaker: afwijkingen" in tekst
    assert "    - [zones] zone 'navel'" in tekst


def test_rapport_zegt_het_als_alles_gelijk_is():
    schoon = {"zones": [], "kleding": [], "echo": [], "gelukt": True}
    assert maak_rapport({"modus": "snel", "status": "ok", "identiteit": schoon}) == \
        "Zelftest (snel) klaar: alles in orde.\n\u2022 Bewaker: data en code gelijk."


def test_schaduw_vindt_een_verborgen_zone(monkeypatch):
    monkeypatch.setattr(bw.body_module, "ZONE_WOORDEN",
                        {"gezicht": ["gezicht", "wang"], "wangen": ["wangen"]})
    assert bw.controleer_schaduw() == [
        "zone 'wangen' wordt volledig overschaduwd door een eerdere zone"]


def test_schaduw_laat_een_deels_bedekte_zone_staan(monkeypatch):
    monkeypatch.setattr(bw.body_module, "ZONE_WOORDEN",
                        {"benen": ["benen"], "perineum": ["perineum", "tussen mijn benen"]})
    assert bw.controleer_schaduw() == []


def test_echte_router_heeft_geen_schaduw():
    assert bw.controleer_schaduw() == []