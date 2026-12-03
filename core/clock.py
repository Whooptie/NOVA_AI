"""Injecteerbare klok. Enige tijdsbron voor state-modules.

Standaard tijd.time; tests zetten een FakeClock. Geen enkele state-module
roept nog time.time() rechtstreeks aan.
"""

import time as _time
from datetime import date, datetime

_provider = _time.time


def now() -> float:
    return _provider()


def now_int() -> int:
    return int(_provider())


def set_provider(fn) -> None:
    global _provider
    _provider = fn


def reset() -> None:
    global _provider
    _provider = _time.time


class FakeClock:
    """Alleen voor tests. Roepbaar als provider, met advance()/set()."""

    def __init__(self, start: float = 0.0) -> None:
        self._t = float(start)

    def __call__(self) -> float:
        return self._t

    def advance(self, seconden: float) -> None:
        self._t += float(seconden)

    def set(self, t: float) -> None:
        self._t = float(t)

LOKALE_TZ = "Europe/Brussels"


def lokaal_datum(ts: float) -> date:
    """De lokale dag in België. De container draait op UTC, dus zonder dit
    verspringt de dag om 01:00 of 02:00 plaatselijke tijd."""
    try:
        from zoneinfo import ZoneInfo
        return datetime.fromtimestamp(ts, ZoneInfo(LOKALE_TZ)).date()
    except Exception:
        return datetime.fromtimestamp(ts).date()


def lokaal_uur(ts: float) -> int:
    """Het uur in België. De container draait op UTC, dus zonder dit leest
    ze 23:00 plaatselijk als 22:00."""
    try:
        from zoneinfo import ZoneInfo
        return datetime.fromtimestamp(ts, ZoneInfo(LOKALE_TZ)).hour
    except Exception:
        return datetime.fromtimestamp(ts).hour