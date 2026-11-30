# modules/body/nova_cyclus.py
"""Nova's eigen cyclus. Fleur heeft haar eigen bestand, dit is los daarvan.

Lengte wandelt per cyclus met 1 tot 3 dagen tussen 21 en 35, zodat er nooit
een vaste verwachting ontstaat. Het anker ligt bij de eerste start in het
verleden, dus ze begint nooit op dag 0. Alles overleeft een reboot.

Levert drie modifiers: vermoeidheidsbonus, prikkelbaarheid en een
verschuiving van de bloosdrempel. Geen bloed, geen tekst.
"""

import random
from datetime import date, timedelta
from pathlib import Path

from core import clock
from core.state_store import StateStore

DATA_DIR = Path(__file__).resolve().parent.parent.parent / "data"
STATE_PAD = DATA_DIR / "state.json"

MIN_LENGTE = 21
MAX_LENGTE = 35
START_LENGTE = 28

# per fase: (vermoeidheidsbonus, prikkelbaar, bloosdrempel-verschuiving)
MODIFIERS = {
    "menstrueel": (0.25, 0.15, 0.05),
    "follikel": (0.00, -0.05, 0.00),
    "ovulatie": (-0.15, -0.05, -0.05),
    "luteaal": (0.10, 0.25, -0.10),
}

_STORES = {}


def _gedeelde_store(pad):
    sleutel = str(Path(pad).resolve())
    if sleutel not in _STORES:
        _STORES[sleutel] = StateStore(pad)
    return _STORES[sleutel]


class NovaCyclus:
    def __init__(self, event_bus, store=None):
        self.event_bus = event_bus
        self._store = store or _gedeelde_store(STATE_PAD)
        self._store.registreer(
            "nova_cyclus",
            {"anker": "", "lengte": START_LENGTE, "dag": 0, "laatste_dag": 0},
        )
        self._state = self._store.get("nova_cyclus")

        if not self._state.get("anker"):
            # eerste start: ergens midden in een cyclus, nooit op dag 0
            self._state["lengte"] = START_LENGTE
            terug = random.randint(0, START_LENGTE - 1)
            self._state["anker"] = str(date.today() - timedelta(days=terug))

        self._werk_bij()

    # ---------------- rekenwerk ----------------
    def _werk_bij(self) -> None:
        anker = date.fromisoformat(self._state["anker"])
        lengte = max(MIN_LENGTE, min(MAX_LENGTE, int(self._state["lengte"])))
        verstreken = max(0, (date.today() - anker).days)
        dag = verstreken % lengte

        if dag < int(self._state.get("laatste_dag", 0)):
            # nieuwe cyclus: lengte wandelt en het anker schuift mee
            stap = random.choice((-3, -2, -1, 1, 2, 3))
            self._state["lengte"] = max(MIN_LENGTE, min(MAX_LENGTE, lengte + stap))
            self._state["anker"] = str(date.today())
            dag = 0

        self._state["laatste_dag"] = dag
        self._state["dag"] = dag
        self._store.touch("nova_cyclus")

    def dag(self) -> int:
        self._werk_bij()
        return int(self._state["dag"])

    def lengte(self) -> int:
        return int(self._state["lengte"])

    def fase(self) -> str:
        dag = self.dag()
        lengte = self.lengte()
        ovulatie = round(lengte / 2)

        if dag <= 4:
            return "menstrueel"
        if ovulatie - 1 <= dag <= ovulatie + 1:
            return "ovulatie"
        if dag < ovulatie:
            return "follikel"
        return "luteaal"

    # ---------------- modifiers ----------------
    def vermoeidheid_bonus(self) -> float:
        return MODIFIERS[self.fase()][0]

    def prikkelbaar(self) -> float:
        return MODIFIERS[self.fase()][1]

    def bloos_drempel(self) -> float:
        return MODIFIERS[self.fase()][2]


def init_module(event_bus, sem=None):
    return NovaCyclus(event_bus)