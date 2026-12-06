"""Tests voor de cyclus-regel in het ochtendbericht (cyclus.ochtend_zin + weather.py).

Geen netwerk en geen echte data/: alles met nep-bus, nep-klok en tmp_path.
Uitvoeren: pytest tests/test_cyclus_ochtend.py -v
"""

from datetime import date, datetime

import pytest

from modules.time import cyclus as c
from test_weather_vooruit import (  # noqa: F401  (fixtures en hulpjes van de weertests hergebruiken)
    NU, bus, wm, net_voor_ochtend,
)


class Klok:
    def __init__(self, nu):
        self.nu = nu

    def __call__(self):
        return self.nu


def maak_cyclus(bus, tmp_path, nu, starts):
    module = c.CyclusModule(bus, pad=str(tmp_path / "cyclus.json"), klok=Klok(nu), start_loop=False)
    for s in starts:
        module.registreer_start(s)
    return module


def met_modules(bus):
    bus.modules = {}
    return bus


# Cycli van 28 dagen: starts op 1 aug, 29 aug, 26 sep, 24 okt => volgende verwacht 21 nov
STARTS = [date(2026, 8, 1), date(2026, 8, 29), date(2026, 9, 26), date(2026, 10, 24)]


def test_ochtend_zin_vooraf(tmp_path):
    bus = met_modules(type("B", (), {"publish": lambda self, *a, **k: None})())
    module = maak_cyclus(bus, tmp_path, datetime(2026, 11, 19, 8, 0), STARTS)
    zin = module.ochtend_zin(datetime(2026, 11, 19, 8, 0))
    assert zin and "verwacht over" in zin and "Fleur" in zin


def test_ochtend_zin_komt_maar_een_keer(tmp_path):
    bus = met_modules(type("B", (), {"publish": lambda self, *a, **k: None})())
    module = maak_cyclus(bus, tmp_path, datetime(2026, 11, 19, 8, 0), STARTS)
    assert module.ochtend_zin(datetime(2026, 11, 19, 8, 0))
    assert module.ochtend_zin(datetime(2026, 11, 19, 8, 5)) is None
    assert module.controleer(datetime(2026, 11, 19, 9, 0)) == []       # ook geen losse melding meer


def test_ochtend_zin_niets_te_melden(tmp_path):
    bus = met_modules(type("B", (), {"publish": lambda self, *a, **k: None})())
    module = maak_cyclus(bus, tmp_path, datetime(2026, 11, 1, 8, 0), STARTS)
    assert module.ochtend_zin(datetime(2026, 11, 1, 8, 0)) is None


def test_ochtend_zin_zonder_gegevens(tmp_path):
    bus = met_modules(type("B", (), {"publish": lambda self, *a, **k: None})())
    module = maak_cyclus(bus, tmp_path, datetime(2026, 11, 1, 8, 0), [])
    assert module.ochtend_zin(datetime(2026, 11, 1, 8, 0)) is None


def test_ochtend_zin_te_laat(tmp_path):
    bus = met_modules(type("B", (), {"publish": lambda self, *a, **k: None})())
    module = maak_cyclus(bus, tmp_path, datetime(2026, 11, 24, 8, 0), STARTS)
    zin = module.ochtend_zin(datetime(2026, 11, 24, 8, 0))
    assert zin and "over tijd" in zin


def test_ochtend_publiceert_geen_losse_melding(tmp_path):
    gepubliceerd = []
    bus = type("B", (), {"publish": lambda self, e, d=None: gepubliceerd.append(e)})()
    bus.modules = {}
    module = maak_cyclus(bus, tmp_path, datetime(2026, 11, 19, 8, 0), STARTS)
    module.ochtend_zin(datetime(2026, 11, 19, 8, 0))
    assert gepubliceerd == []


# ----------------------------------------------------------------------
# in het ochtendbericht van weather.py
# ----------------------------------------------------------------------
def test_weerbericht_krijgt_de_cyclusregel(wm, bus, tmp_path, monkeypatch):
    net_voor_ochtend(monkeypatch)
    bus.modules = {}
    module = maak_cyclus(bus, tmp_path, NU.replace(day=1, month=11), STARTS)
    bus.modules["cyclus"] = module
    # NU is 19 oktober 2026: starts op 24 okt zijn dan nog toekomst; gebruik vroegere starts
    module.status["perioden"] = [{"start": d.isoformat(), "einde": None, "voorspeld": None}
                                 for d in (date(2026, 7, 4), date(2026, 8, 1), date(2026, 8, 29),
                                           date(2026, 9, 26))]       # verwacht 24 okt = over 5 dagen
    module.status["vooraf_dagen"] = 5
    module.status["gemeld"] = {}
    module.klok = Klok(NU)
    tekst = wm.check_ochtend_samenvatting(nu=NU)
    assert tekst and "Regenkans" in tekst and "Fleur: maandstonden verwacht over" in tekst
    assert bus.gepubliceerd[-1] == ("layer4_response", {"text": tekst})


def test_weerbericht_zonder_cyclusmodule_blijft_zoals_het_was(wm, bus, monkeypatch):
    net_voor_ochtend(monkeypatch)
    bus.modules = {}
    tekst = wm.check_ochtend_samenvatting(nu=NU)
    assert tekst and "Fleur" not in tekst


def test_weerbericht_cyclusfout_breekt_niets(wm, bus, monkeypatch):
    net_voor_ochtend(monkeypatch)

    class Kapot:
        def ochtend_zin(self, nu):
            raise RuntimeError("stuk")

    bus.modules = {"cyclus": Kapot()}
    tekst = wm.check_ochtend_samenvatting(nu=NU)
    assert tekst and "Fleur" not in tekst