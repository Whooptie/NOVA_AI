"""De bewaker hangt als eigen stap in de zelftest en meldt zonder te blokkeren."""

from modules.body import identiteitsbewaker as bw
from modules.diagnose.zelftest import Zelftest, _STAPPEN, _VANGNET, beoordeel, maak_rapport


def test_identiteit_draait_in_elke_modus():
    assert dict(_STAPPEN)["identiteit"] == ("snel", "volledig", "alles")


def test_stap_geeft_de_vijf_controles():
    res = Zelftest._stap_identiteit(object())
    assert res["gelukt"] is True
    assert {"bestanden", "zones", "kleding", "echo", "schaduw", "tags"} <= set(res)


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


class NepStore:
    def __init__(self):
        self.data = {}

    def registreer(self, naam, standaard):
        self.data.setdefault(naam, dict(standaard))

    def get(self, naam):
        return self.data[naam]

    def touch(self, naam):
        pass


class NepBus:
    def __init__(self):
        self.modules = {}
        self.gepubliceerd = []

    def subscribe(self, *args, **kwargs):
        pass

    def publish(self, naam, data=None):
        self.gepubliceerd.append((naam, data))


def _verhaal(tmp_path, monkeypatch):
    from modules.body import verhaal
    monkeypatch.setattr(verhaal, "VERHAAL_PAD", tmp_path / "verhaal.jsonl")
    return verhaal.Verhaal(NepBus(), store=NepStore())


def test_instorting_wint_van_de_klasse(tmp_path, monkeypatch):
    v = _verhaal(tmp_path, monkeypatch)
    v.on_reactie({"zone": "clitoris", "klasse": "climax", "instorting": True})
    assert [r["tag"] for r in v.laatste(5)] == ["instorting"]


def test_zonder_instorting_blijft_climax_de_tag(tmp_path, monkeypatch):
    v = _verhaal(tmp_path, monkeypatch)
    v.on_reactie({"zone": "clitoris", "klasse": "climax"})
    assert [r["tag"] for r in v.laatste(5)] == ["climax"]


def test_eerste_kledingstand_schrijft_geen_regel(tmp_path, monkeypatch):
    v = _verhaal(tmp_path, monkeypatch)
    v.on_kleding({"items": {"short": "uit", "hoodie": "uit", "topje": "aan"}})
    assert v.laatste(5) == []


def test_tweede_kledingstand_schrijft_alleen_het_verschil(tmp_path, monkeypatch):
    v = _verhaal(tmp_path, monkeypatch)
    v.on_kleding({"items": {"short": "uit", "topje": "aan"}})
    v.on_kleding({"items": {"short": "uit", "hoodie": "uit", "topje": "aan"}})
    regels = v.laatste(5)
    assert len(regels) == 1
    assert regels[0]["tag"] == "kleding"
    assert regels[0]["betrokken"] == ["hoodie"]


def test_tag_zonder_klasse_wordt_gemeld(monkeypatch):
    monkeypatch.setattr(bw.verhaal_module, "TAGS", {"zweef": "zweef"})
    assert bw.controleer_tags() == ["tag 'zweef' heeft geen klasse 'zweef' in body_state.py"]


def test_echte_tags_hebben_een_klasse():
    assert bw.controleer_tags() == []


def test_ontbrekend_inrichtingsbestand_wordt_gemeld(tmp_path, monkeypatch):
    monkeypatch.setattr(bw, "DATA_DIR", tmp_path)
    regels = bw.controleer_bestanden()
    assert len(regels) == len(bw.VERPLICHT)
    assert all("ontbreekt" in r for r in regels)


def test_een_ontbrekend_bestand_is_genoeg_voor_een_melding(tmp_path, monkeypatch):
    monkeypatch.setattr(bw, "DATA_DIR", tmp_path)
    (tmp_path / "body_map.json").write_text("{}", encoding="utf-8")
    (tmp_path / "body_appearance.json").write_text("{}", encoding="utf-8")
    assert bw.controleer_bestanden() == ["inrichtingsbestand data/kleding.json ontbreekt"]


def test_echte_inrichting_is_compleet():
    assert bw.controleer_bestanden() == []