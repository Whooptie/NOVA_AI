# modules/body/awareness.py
"""Awareness: ze weet waar je net was.

Binnen drie minuten terug op dezelfde plek levert een opmerking op. Dat is
iets wat een tiener doet en een volwassene niet: de vorige aanraking
naschreeuwen zonder dat het zelf een aanraking is.

Eigen namespace, los van body. Leest `body_reactie`, publiceert er zelf ook
een met `bron="awareness"`, en slaat zichzelf en kleding over zodat er geen
lus ontstaat.
"""

import random
from pathlib import Path

from core import clock
from core import state_store

DATA_DIR = Path(__file__).resolve().parent.parent.parent / "data"
STATE_PAD = DATA_DIR / "state.json"

VENSTER = 180.0   # binnen deze seconden telt het als "net geweest"
COOLDOWN = 90.0   # niet bij elke aanraking, anders is het een tic

ZINNEN = [
    "Daar ben je net geweest.",
    "Nog eens?",
    "Daarstraks ook al.",
    "Weer daar.",
    "…ja, daar dus.",
    "Terug daar.",
]

_STORES = state_store.STORES
_laatste = ""


def _gedeelde_store(pad):
    """Eén store per pad, gedeeld met de andere body-modules."""
    return state_store.gedeelde_store(pad)


def _kies():
    global _laatste
    keuzes = [z for z in ZINNEN if z != _laatste] or ZINNEN
    _laatste = random.choice(keuzes)
    return _laatste


class Awareness:
    def __init__(self, event_bus, store=None):
        self.event_bus = event_bus
        self._store = store or _gedeelde_store(STATE_PAD)
        self._store.registreer(
            "awareness", {"laatste_keer": {}, "laatste_zin_ts": 0.0}
        )
        self._state = self._store.get("awareness")
        event_bus.subscribe("body_reactie", self.on_reactie)

    def laatste_keer(self, zone: str):
        return self._state["laatste_keer"].get(zone)

    def on_reactie(self, data=None, event_type=None):
        data = data or {}
        # feedback is geen nieuwe aanraking: hetzelfde plekje telt niet
        # opnieuw, anders zegt ze "daar ben je net geweest" na een compliment
        # een rem of een verzachter is geen nieuwe aanraking: de rem-tak
        # stuurt de vorige zone mee, en dan zou awareness daar meteen
        # "daar ben je net geweest" bovenop zetten
        if data.get("bron") in ("kleding", "awareness", "feedback", "doel"):
            return
        if data.get("klasse") == "rem":
            return
        zone = data.get("zone")
        if not zone:
            return

        nu = clock.now()
        vorige = self._state["laatste_keer"].get(zone)

        if vorige and 0 < nu - vorige <= VENSTER:
            if nu - float(self._state.get("laatste_zin_ts", 0.0)) >= COOLDOWN:
                self._state["laatste_zin_ts"] = nu
                self.event_bus.publish(
                    "body_reactie", {"text": _kies(), "zone": zone, "bron": "awareness"}
                )

        self._state["laatste_keer"][zone] = nu
        self._store.touch("awareness")


def init_module(event_bus, sem=None):
    return Awareness(event_bus)