"""wang en wangen mogen niet door gezicht opgegeten worden."""

from types import SimpleNamespace

from modules.body.body_state import BodyState


def _zone(tekst):
    nep = SimpleNamespace(persistent={"laatste_zone": ""}, map={"nodes": {}})
    return BodyState._zone_uit_tekst(nep, tekst.lower(), {})


def test_wangen_wint_van_gezicht():
    assert _zone("raak mijn wangen aan") == "wangen"


def test_enkelvoudige_wang_is_ook_wangen():
    assert _zone("raak mijn wang aan") == "wangen"


def test_gezicht_blijft_gezicht():
    assert _zone("raak mijn gezicht aan") == "gezicht"


def test_binnenkant_van_de_wang_blijft_wangen_binnen():
    assert _zone("raak de binnenkant van mijn wang aan") == "wangen_binnen"