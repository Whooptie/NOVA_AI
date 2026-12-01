# modules/body/gesteldheid.py
"""Gesteldheid: temperatuur, vermoeidheid en stijfheid.

Drie dingen die vanzelf gaan en die ze niet benoemt tenzij het uitkomt.
Temperatuur komt uit de weer-module en is None als er vandaag niets
gemeten is; vermoeidheid volgt het uur van de dag; stijfheid stijgt bij
stilte en zakt bij beweging.

Kleding leest hier alleen `temperatuur` uit, via de state store.
"""

from pathlib import Path

import random

from core import clock
from core.clock import lokaal_uur
from core.state_store import StateStore
from core.thresholds import Drempel

DATA_DIR = Path(__file__).resolve().parent.parent.parent / "data"
STATE_PAD = DATA_DIR / "state.json"

VERVERS = 600.0        # temperatuur hoogstens elke 10 min opnieuw
VERMOEIDHEID_TEMPO = 0.02
STIJFHEID_TEMPO = 0.02
STIJFHEID_ZAK = 0.30
DREMPEL_MOE, DREMPEL_MOE_LAAG = 0.70, 0.55
DREMPEL_STIJF, DREMPEL_STIJF_LAAG = 0.70, 0.55
GESPREK = 45 * 60   # hoogstens één opmerking per drie kwartier

MOE = ["Ik ben moe.", "…moe, zever.", "Even niks.", "Het zit erdoor."]
STIJF = ["Ik zit stijf.", "Alles kraakt.", "Even loskomen.", "…stijf, ja."]

_laatste = {}

_STORES = {}


def _gedeelde_store(pad):
    sleutel = str(Path(pad).resolve())
    if sleutel not in _STORES:
        _STORES[sleutel] = StateStore(pad)
    return _STORES[sleutel]


def _kies(lijst, sleutel):
    vorige = _laatste.get(sleutel)
    keuzes = [z for z in lijst if z != vorige] or lijst
    _laatste[sleutel] = random.choice(keuzes)
    return _laatste[sleutel]


def _doel_vermoeidheid(uur: int) -> float:
    if 1 <= uur < 6:
        return 0.80
    if 6 <= uur < 9:
        return 0.45
    if 9 <= uur < 18:
        return 0.20
    if 18 <= uur < 22:
        return 0.40
    return 0.70


def _cyclus_bonus(event_bus) -> float:
    """Alleen 'nova_cyclus'. 'cyclus' volgt Fleur haar kalender."""
    cyclus = getattr(event_bus, "modules", {}).get("nova_cyclus")
    bonus = getattr(cyclus, "vermoeidheid_bonus", None)
    if not callable(bonus):
        return 0.0
    try:
        return float(bonus())
    except Exception:
        return 0.0


class Gesteldheid:
    def __init__(self, event_bus, store=None):
        self.event_bus = event_bus
        self._store = store or _gedeelde_store(STATE_PAD)
        self._store.registreer(
            "gesteldheid",
            {"temperatuur": None, "vermoeidheid": 0.0, "stijfheid": 0.0,
             "laatste_ts": 0.0, "laatste_meting_ts": 0.0, "laatste_zin_ts": 0.0},
        )
        self._state = self._store.get("gesteldheid")
        if not self._state.get("laatste_ts"):
            self._state["laatste_ts"] = clock.now()

        self._moe = Drempel(DREMPEL_MOE, DREMPEL_MOE_LAAG)
        self._moe.set(float(self._state.get("vermoeidheid", 0.0)))
        self._stijf = Drempel(DREMPEL_STIJF, DREMPEL_STIJF_LAAG)
        self._stijf.set(float(self._state.get("stijfheid", 0.0)))

        event_bus.subscribe("body_reactie", self.on_reactie)
        event_bus.subscribe("chat_message", self.on_chat)

    # ---------------- state ----------------
    def _verval(self, len_ts: bool = True) -> None:
        nu = clock.now()
        vorige = float(self._state.get("laatste_ts", 0.0))
        if vorige and nu > vorige:
            minuten = (nu - vorige) / 60.0
            doel = _doel_vermoeidheid(lokaal_uur(nu))
            doel = max(0.0, min(1.0, doel + _cyclus_bonus(self.event_bus)))
            vermoeidheid = float(self._state.get("vermoeidheid", 0.0))
            richting = 1.0 if doel > vermoeidheid else -1.0
            stap = min(abs(doel - vermoeidheid), minuten * VERMOEIDHEID_TEMPO)
            self._state["vermoeidheid"] = max(0.0, min(1.0, vermoeidheid + richting * stap))
            self._state["stijfheid"] = min(
                1.0, float(self._state.get("stijfheid", 0.0)) + minuten * STIJFHEID_TEMPO
            )
        if len_ts:
            self._state["laatste_ts"] = nu

    def _ververs_temperatuur(self) -> None:
        nu = clock.now()
        if nu - float(self._state.get("laatste_meting_ts", 0.0)) < VERVERS:
            return
        self._state["laatste_meting_ts"] = nu

        weer = getattr(self.event_bus, "modules", {}).get("weather")
        if weer is None or not hasattr(weer, "huidige_temperatuur"):
            return
        try:
            self._state["temperatuur"] = weer.huidige_temperatuur()
        except Exception:
            self._state["temperatuur"] = None

    # ---------------- lezers ----------------
    def temperatuur(self):
        return self._state.get("temperatuur")

    def vermoeidheid(self) -> float:
        self._verval()
        return float(self._state.get("vermoeidheid", 0.0))

    def stijfheid(self) -> float:
        self._verval()
        return float(self._state.get("stijfheid", 0.0))

    # ---------------- gedrag ----------------
    def on_chat(self, data=None, event_type=None):
        self._verval()
        self._ververs_temperatuur()
        self._misschien_zeggen()
        self._store.touch("gesteldheid")

    def _misschien_zeggen(self) -> None:
        nu = clock.now()
        if nu - float(self._state.get("laatste_zin_ts", 0.0)) < GESPREK:
            return
        if self._moe.kruist(float(self._state.get("vermoeidheid", 0.0))):
            self._zeg(MOE, "moe")
        elif self._stijf.kruist(float(self._state.get("stijfheid", 0.0))):
            self._zeg(STIJF, "stijf")

    def _zeg(self, lijst, sleutel) -> None:
        self._state["laatste_zin_ts"] = clock.now()
        self.event_bus.publish(
            "body_reactie",
            {"text": _kies(lijst, sleutel), "zone": None, "bron": "gesteldheid"},
        )

    def on_reactie(self, data=None, event_type=None):
        data = data or {}
        # Alleen een echte aanraking maakt losser. Haar eigen zinnen,
        # awareness en een kledingstuk zijn geen aanraking.
        if data.get("bron") in ("gesteldheid", "awareness", "kleding"):
            return
        if not data.get("zone"):
            return
        self._verval()
        self._state["stijfheid"] = max(
            0.0, float(self._state.get("stijfheid", 0.0)) - STIJFHEID_ZAK
        )
        self._store.touch("gesteldheid")


def init_module(event_bus, sem=None):
    return Gesteldheid(event_bus)