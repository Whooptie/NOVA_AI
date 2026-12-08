"""Doelen (fase 11): iets willen, klein gehouden."""

import pytest

from core import clock
from modules.body import doelen as dl
from modules.body import doelen_tekst as tekst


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


class FakeCtx:
    def __init__(self):
        self.mag = True

    def can_interrupt(self):
        return self.mag


class FakeBody:
    def __init__(self):
        self.persistent = {
            "nieuwsgierigheid": {}, "comfort_zone": {}, "telling": {},
            "ervaring": {}, "laatste_initiatief_ts": 0.0,
        }

    def nieuwsgierigheid(self, zone):
        return self.persistent["nieuwsgierigheid"].get(zone, 0.0)

    def comfort_zone(self, zone):
        # een nieuwe zone staat laag: anders haalt geen enkele zone de
        # comfortdrempel van de afleiding
        return self.persistent["comfort_zone"].get(zone, 0.3)


@pytest.fixture
def omgeving(tmp_path, monkeypatch):
    fake = clock.FakeClock(100_000.0)
    clock.set_provider(fake)
    monkeypatch.setattr(dl, "STATE_PAD", tmp_path / "state.json")
    bus = FakeBus()
    ctx = FakeCtx()
    body = FakeBody()
    bus.modules = {"context_manager": ctx, "body_state": body}
    d = dl.Doelen(bus, thread=False)
    for _ in range(48):
        if dl.STIL[0] <= clock.lokaal_uur(clock.now()) < dl.STIL[1]:
            break
        fake.advance(3600)
    # standaard is haar lichaam vandaag aangeraakt; tests die dat niet
    # willen, zetten laatste_event_ts zelf terug
    body.persistent["laatste_event_ts"] = clock.now()
    yield d, bus, fake, ctx, body
    clock.reset()


def _open(d):
    return [x["bron"] for x in d.open_doelen()]


def test_expliciet_doel_komt_er_in(omgeving):
    d, bus, _, _, _ = omgeving
    d.on_nieuw({"tekst": "samen douchen"})
    assert _open(d) == ["expliciet"]
    assert bus.van("body_reactie")[-1]["text"] in tekst.BEVESTIG


def test_max_drie_open(omgeving):
    d, bus, _, _, _ = omgeving
    for i in range(4):
        d.on_nieuw({"tekst": f"doel {i}"})
    assert len(d.open_doelen()) == 3
    assert bus.van("body_reactie")[-1]["text"] in tekst.VOL


def test_verlopen_doel_verdwijnt(omgeving):
    d, _, fake, _, _ = omgeving
    d.on_nieuw({"tekst": "iets"})
    fake.advance(dl.LEVEN + 1)
    d.tick()
    assert d.open_doelen() == []


def _volgende_kans(fake, body=None):
    """Rust voorbij, de klok terug binnen 09:00-21:00, en weer een aanraking.

    Zonder dat laatste schuift zes uur op en landt de tik op de volgende
    dag, waar de dagpoort hem tegenhoudt.
    """
    fake.advance(dl.RUST + 1)
    while not (dl.STIL[0] <= clock.lokaal_uur(clock.now()) < dl.STIL[1]):
        fake.advance(3600)
    if body is not None:
        body.persistent["laatste_event_ts"] = clock.now()


def test_na_drie_pogingen_sterft_het(omgeving, monkeypatch):
    # leeftijd ruim zetten, zodat alleen het aantal pogingen telt
    monkeypatch.setattr(dl, "LEVEN", 30 * 86400)
    d, _, fake, _, body = omgeving
    d.on_nieuw({"tekst": "iets"})
    for _ in range(3):
        d.tick()
        _volgende_kans(fake, body)
    d.tick()
    assert d.open_doelen() == []


def test_geen_voorstel_buiten_stil(omgeving):
    d, bus, fake, _, _ = omgeving
    d.on_nieuw({"tekst": "iets"})
    bus.events.clear()
    while dl.STIL[0] <= clock.lokaal_uur(clock.now()) < dl.STIL[1]:
        fake.advance(3600)
    d.tick()
    assert bus.van("body_reactie") == []


def test_geen_voorstel_zonder_can_interrupt(omgeving):
    d, bus, _, ctx, _ = omgeving
    d.on_nieuw({"tekst": "iets"})
    bus.events.clear()
    ctx.mag = False
    d.tick()
    assert bus.van("body_reactie") == []


def test_wacht_op_een_initiatiefvoorstel(omgeving):
    d, bus, _, _, body = omgeving
    d.on_nieuw({"tekst": "iets"})
    bus.events.clear()
    body.persistent["laatste_initiatief_ts"] = clock.now()
    d.tick()
    assert bus.van("body_reactie") == []


def test_rust_tussen_twee_voorstellen(omgeving):
    d, bus, fake, _, _ = omgeving
    d.on_nieuw({"tekst": "iets"})
    d.tick()
    bus.events.clear()
    fake.advance(dl.RUST // 2)
    d.tick()
    assert bus.van("body_reactie") == []
    fake.advance(dl.RUST // 2 + 1)
    d.tick()
    assert bus.van("body_reactie")


def test_voorstel_draagt_bron_doel_en_zone(omgeving):
    d, bus, _, _, body = omgeving
    body.persistent["nieuwsgierigheid"]["rug"] = 0.8
    body.persistent["comfort_zone"]["rug"] = 0.2
    body.persistent["telling"]["rug"] = 3
    d.tick()
    voorstel = bus.van("body_reactie")[-1]
    assert voorstel["bron"] == "doel"
    assert voorstel["zone"] == "rug"


def test_klaar_sluit_en_maakt_plek_vrij(omgeving):
    d, bus, _, _, _ = omgeving
    d.on_nieuw({"tekst": "iets"})
    d.tick()
    d.on_klaar({})
    assert d.open_doelen() == []
    assert bus.van("body_reactie")[-1]["text"] in tekst.KLAAR


def test_laat_maar_sluit_ook(omgeving):
    d, bus, _, _, _ = omgeving
    d.on_nieuw({"tekst": "iets"})
    d.tick()
    d.on_laat({})
    assert d.open_doelen() == []
    assert bus.van("body_reactie")[-1]["text"] in tekst.LATEN


def test_geforceerde_tik_negeert_de_onderbrekingspoort(omgeving):
    d, bus, _, ctx, _ = omgeving
    d.on_nieuw({"tekst": "iets"})
    bus.events.clear()
    ctx.mag = False
    d.tick(forceer=True)
    assert bus.van("body_reactie")


def test_klaar_zonder_voorstel_sluit_het_open_doel(omgeving):
    d, bus, _, _, _ = omgeving
    d.on_nieuw({"tekst": "iets"})
    d.on_klaar({})
    assert d.open_doelen() == []
    assert bus.van("body_reactie")[-1]["text"] in tekst.KLAAR


def test_klaar_na_verloop_sluit_niets_meer(omgeving, monkeypatch):
    monkeypatch.setattr(dl, "LEVEN", 60)
    d, bus, fake, _, _ = omgeving
    d.on_nieuw({"tekst": "iets"})
    d.tick()
    fake.advance(120)
    # geen tick, geen nieuw doel: meteen "klaar" op een verlopen doel
    d.on_klaar({})
    assert d.open_doelen() == []
    assert bus.van("body_reactie")[-1]["text"] in tekst.LATEN


def test_verlopen_laatste_geeft_geen_valse_klaar(omgeving, monkeypatch):
    monkeypatch.setattr(dl, "LEVEN", 60)
    d, bus, fake, _, _ = omgeving
    d.on_nieuw({"tekst": "eerste"})
    d.tick()
    fake.advance(120)
    d.on_nieuw({"tekst": "tweede"})
    assert d._state["laatste"] is None
    d.on_klaar({})
    assert d.open_doelen() == []
    assert bus.van("body_reactie")[-1]["text"] in tekst.KLAAR


def test_klaar_zonder_voorstel_zegt_laat_maar(omgeving):
    d, bus, _, _, _ = omgeving
    d.on_klaar({})
    assert bus.van("body_reactie")[-1]["text"] in tekst.LATEN


def test_afleiden_alleen_boven_de_drempel(omgeving):
    d, _, _, _, body = omgeving
    body.persistent["nieuwsgierigheid"]["rug"] = 0.3
    body.persistent["telling"]["rug"] = 3
    assert d.afleiden() is None
    body.persistent["nieuwsgierigheid"]["rug"] = 0.6
    assert d.afleiden() == ("nieuwsgierig", "rug")


def test_afleiden_vraagt_een_aanraking(omgeving):
    d, _, _, _, body = omgeving
    body.persistent["nieuwsgierigheid"]["rug"] = 0.9
    assert d.afleiden() is None
    body.persistent["telling"]["rug"] = 1
    assert d.afleiden() == ("nieuwsgierig", "rug")


def test_hoogste_nieuwsgierigheid_wint(omgeving):
    d, _, _, _, body = omgeving
    body.persistent["nieuwsgierigheid"]["rug"] = 0.5
    body.persistent["telling"]["rug"] = 2
    body.persistent["nieuwsgierigheid"]["billen"] = 0.8
    body.persistent["telling"]["billen"] = 2
    assert d.afleiden() == ("nieuwsgierig", "billen")


def test_afleiden_grens_binnen_de_marge(omgeving):
    d, _, _, _, body = omgeving
    body.persistent["ervaring"]["rectum"] = 0.18
    assert d.afleiden() == ("grens", "rectum")
    body.persistent["ervaring"]["rectum"] = 0.10
    assert d.afleiden() is None


def test_hooguit_twee_eigen_doelen_per_dag(omgeving):
    d, _, fake, _, body = omgeving
    for zone in ("rug", "billen", "benen"):
        body.persistent["nieuwsgierigheid"][zone] = 0.9
        body.persistent["telling"][zone] = 3
    # binnen dezelfde dag blijven: aanvullen wacht niet op de rusttijd
    for _ in range(3):
        d.tick()
        fake.advance(60)
    assert len(d.open_doelen()) == 2


def test_dubbel_doel_wordt_geweigerd(omgeving):
    d, bus, _, _, _ = omgeving
    d.on_nieuw({"tekst": "samen douchen"})
    d.on_nieuw({"tekst": "Samen douchen"})
    assert len(d.open_doelen()) == 1
    assert bus.van("body_reactie")[-1]["text"] in tekst.BESTAAT


def test_tick_zonder_iets_doet_niets(omgeving):
    d, bus, _, _, _ = omgeving
    d.tick()
    assert bus.van("body_reactie") == []


def test_geen_voorstel_zonder_aanraking_vandaag(omgeving):
    d, bus, _, _, body = omgeving
    body.persistent["laatste_event_ts"] = 0.0
    body.persistent["nieuwsgierigheid"]["rug"] = 0.8
    body.persistent["telling"]["rug"] = 3
    d.tick()
    assert bus.van("body_reactie") == []
    assert d.open_doelen() == []


def test_geen_voorstel_na_een_aanraking_van_een_andere_dag(omgeving):
    d, bus, _, _, body = omgeving
    body.persistent["laatste_event_ts"] = clock.now() - 86400
    body.persistent["nieuwsgierigheid"]["rug"] = 0.8
    body.persistent["telling"]["rug"] = 3
    d.tick()
    assert bus.van("body_reactie") == []


def test_aanraking_vandaag_laat_wel_door(omgeving):
    d, bus, _, _, body = omgeving
    body.persistent["laatste_event_ts"] = clock.now() - 3600
    body.persistent["nieuwsgierigheid"]["rug"] = 0.8
    body.persistent["telling"]["rug"] = 3
    d.tick()
    assert bus.van("body_reactie")[-1]["zone"] == "rug"


def test_geforceerde_tik_negeert_de_dagpoort(omgeving):
    d, bus, _, _, body = omgeving
    body.persistent["laatste_event_ts"] = 0.0
    body.persistent["nieuwsgierigheid"]["rug"] = 0.8
    body.persistent["telling"]["rug"] = 3
    d.tick(forceer=True)
    assert bus.van("body_reactie")