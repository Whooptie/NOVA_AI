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
from core import state_store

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

_STORES = state_store.STORES


def _gedeelde_store(pad):
    """Eén store per pad, gedeeld met de andere body-modules."""
    return state_store.gedeelde_store(pad)


class NovaCyclus:
    def __init__(self, event_bus, store=None):
        self.event_bus = event_bus
        self._store = store or _gedeelde_store(STATE_PAD)
        self._store.registreer(
            "nova_cyclus",
            {"anker": "", "lengte": START_LENGTE, "dag": 0, "laatste_dag": 0, "laatste_datum": ""},
        )
        self._state = self._store.get("nova_cyclus")

        if not self._state.get("anker"):
            # eerste start: ergens midden in een cyclus, nooit op dag 0
            self._state["lengte"] = START_LENGTE
            terug = random.randint(0, START_LENGTE - 1)
            self._state["anker"] = str(date.fromtimestamp(clock.now()) - timedelta(days=terug))
            # een verse seed mag geen nieuwe cyclus lijken
            self._state["laatste_dag"] = 0
            self._state["laatste_datum"] = ""

        self._werk_bij()

    # ---------------- rekenwerk ----------------
    def _werk_bij(self) -> None:
        vandaag = clock.lokaal_datum(clock.now())
        anker = date.fromisoformat(self._state["anker"])
        lengte = max(MIN_LENGTE, min(MAX_LENGTE, int(self._state["lengte"])))
        verstreken = max(0, (vandaag - anker).days)
        dag = verstreken % lengte

        # alleen een echte nieuwe cyclus: de dag is gezakt én de kalender is
        # opgeschoven. Zet de klok terug of staat het anker in de toekomst, dan
        # wordt dag ook 0 maar mag de lengte niet wandelen.
        vorige_datum = self._state.get("laatste_datum") or ""
        if (
            vorige_datum
            and dag < int(self._state.get("laatste_dag", 0))
            and vandaag.isoformat() > vorige_datum
        ):
            stap = random.choice((-3, -2, -1, 1, 2, 3))
            self._state["lengte"] = max(MIN_LENGTE, min(MAX_LENGTE, lengte + stap))
            self._state["anker"] = str(vandaag)
            dag = 0

        self._state["laatste_dag"] = dag
        self._state["laatste_datum"] = vandaag.isoformat()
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