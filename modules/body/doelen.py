"""Doelen: iets willen zonder dat het al een vraag is.

Max drie open, elk doel sterft na drie voorstellen of drie dagen, zes uur
rust tussen twee voorstellen, alleen tussen 09:00 en 21:00, en nooit
bovenop een initiatiefvoorstel van het lichaam. Een dag waarop hij haar
lichaam niet heeft aangeraakt levert geen voorstel op: dan blijft het stil
en wacht het doel op een volgende aanraking. Ze voert niets uit: het enige
wat ze doet is voorstellen, via `body_reactie` met bron "doel".

Twee bronnen: een expliciete zin van Kevin (`intent_doel_nieuw`), en haar
eigen lichaam — een zone waar ze nieuwsgierig naar is, of een grens waar ze
bijna aan toe is. Nooit uit het lezen van zijn zinnen: dat doet het geheugen
al.
"""

import copy
import threading
import uuid
from pathlib import Path

from core import clock
from core import state_store
from modules.body import body_state as body_module
from modules.body import doelen_tekst as tekst

STATE_PAD = Path(__file__).resolve().parent.parent.parent / "data" / "state.json"

MAX_OPEN = 3
MAX_POGINGEN = 3
LEVEN = 3 * 86400
RUST = 6 * 3600
STIL = (9, 21)
WACHT_INITIATIEF = 600
TIK = 300
NIEUWS_DREMPEL = 0.40
COMFORT_MAX = 0.60
GRENS_MARGE = 0.05
# hooguit zoveel eigen doelen per dag
VULLING_DAG = 2


class Doelen:
    def __init__(self, event_bus, store=None, thread=True):
        self.event_bus = event_bus
        self._store = store or state_store.gedeelde_store(STATE_PAD)
        self._store.registreer("doelen", {"open": [], "vulling": {}, "laatste": None})
        self._state = self._store.get("doelen")
        self._state.setdefault("vulling", {})
        self._laatste = ""
        self._stop = threading.Event()
        self._thread = None

        event_bus.subscribe("intent_doel_nieuw", self.on_nieuw)
        event_bus.subscribe("intent_doel_klaar", self.on_klaar)
        event_bus.subscribe("intent_doel_laat", self.on_laat)

        if thread:
            self._thread = threading.Thread(target=self._lus, daemon=True)
            self._thread.start()

    # ---------------- lezen ----------------
    def open_doelen(self):
        return copy.deepcopy(self._state["open"])

    def _body(self):
        modules = getattr(self.event_bus, "modules", {}) or {}
        return modules.get("body_state") or modules.get("body")

    def _zeg(self, zin, zone=None, klasse="doel"):
        self._laatste = zin
        self.event_bus.publish("body_reactie", {
            "text": zin, "zone": zone, "klasse": klasse, "bron": "doel",
        })

    # ---------------- opruimen ----------------
    def _opruimen(self):
        nu = clock.now()
        gewijzigd = False

        hou = [
            d for d in self._state["open"]
            if d.get("pogingen", 0) < MAX_POGINGEN
            and nu - float(d.get("ontstaan", 0.0)) <= LEVEN
        ]
        if len(hou) != len(self._state["open"]):
            self._state["open"] = hou
            gewijzigd = True

        # wijst `laatste` nog naar een opgeruimd doel? Dan antwoordt
        # "doel klaar" straks alsof er iets gesloten is terwijl er niets
        # verandert. Losmaken, zodat _sluit() terugvalt op het jongste open doel.
        laatste = self._state.get("laatste")
        if laatste and laatste not in {d.get("id") for d in self._state["open"]}:
            self._state["laatste"] = None
            gewijzigd = True

        grens = clock.lokaal_datum(nu - 3 * 86400).isoformat()
        oud = [d for d in self._state["vulling"] if d < grens]
        if oud:
            for dag in oud:
                del self._state["vulling"][dag]
            gewijzigd = True

        if gewijzigd:
            self._store.touch("doelen")

    # ---------------- poorten ----------------
    def _kan_onderbreken(self):
        ctx = (getattr(self.event_bus, "modules", {}) or {}).get("context_manager")
        if ctx is None:
            return False
        try:
            return bool(ctx.can_interrupt())
        except Exception:
            return False

    def _vandaag_gevoeld(self):
        """Is haar lichaam vandaag al aangeraakt? Anders gaat er niets af."""
        body = self._body()
        if body is None:
            return False
        laatste = float(body.persistent.get("laatste_event_ts", 0.0))
        if not laatste:
            return False
        return clock.lokaal_datum(laatste) == clock.lokaal_datum(clock.now())

    def _wacht_nog(self):
        body = self._body()
        if body is None:
            return False
        vorige = float(body.persistent.get("laatste_initiatief_ts", 0.0))
        return vorige and clock.now() - vorige < WACHT_INITIATIEF

    # ---------------- afleiden ----------------
    def afleiden(self):
        """(bron, zone) uit haar eigen staat, of None."""
        body = self._body()
        if body is None:
            return None
        bezet = {d.get("zone") for d in self._state["open"]}
        telling = body.persistent.get("telling", {}) or {}

        kandidaten = [
            zone for zone in (body.persistent.get("nieuwsgierigheid", {}) or {})
            if zone not in bezet
            and telling.get(zone, 0) >= 1
            and body.nieuwsgierigheid(zone) >= NIEUWS_DREMPEL
            and body.comfort_zone(zone) <= COMFORT_MAX
        ]
        if kandidaten:
            # de hoogste nieuwsgierigheid wint, bij gelijke stand de laagste
            # comfort -- anders pakt ze altijd dezelfde zone, puur omdat die
            # toevallig eerst in de state staat
            kandidaten.sort(key=lambda z: (-body.nieuwsgierigheid(z), body.comfort_zone(z)))
            return "nieuwsgierig", kandidaten[0]

        ervaring = body.persistent.get("ervaring", {}) or {}
        for (zone, _naam), minimum in body_module.HARDE_GRENS.items():
            if zone in bezet:
                continue
            gat = minimum - float(ervaring.get(zone, 0.0))
            if 0.0 < gat <= GRENS_MARGE:
                return "grens", zone

        return None

    # ---------------- schrijven ----------------
    def on_nieuw(self, data=None, event_type=None):
        wat = ((data or {}).get("tekst") or "").strip()
        if not wat:
            return
        self._opruimen()
        if len(self._state["open"]) >= MAX_OPEN:
            self._zeg(tekst.vol(self._laatste))
            return
        bestaand = {
            (d.get("wat") or "").strip().lower()
            for d in self._state["open"] if d.get("wat")
        }
        if wat.lower() in bestaand:
            self._zeg(tekst.bestaat(self._laatste))
            return

        self._state["open"].append({
            "id": uuid.uuid4().hex[:8],
            "bron": "expliciet",
            "zone": None,
            "wat": wat,
            "ontstaan": clock.now(),
            "pogingen": 0,
            "laatste_poging_ts": 0.0,
        })
        self._store.touch("doelen")
        self._zeg(tekst.bevestig(self._laatste))

    def _sluit(self, zin):
        # eerst opruimen: een doel dat verlopen is hoort niet meer gesloten
        # te worden alsof het nog liep
        self._opruimen()
        laatste = self._state.get("laatste")
        if laatste and laatste not in {d.get("id") for d in self._state["open"]}:
            laatste = None
        if laatste is None:
            # nooit iets voorgesteld: dan het jongste open doel, anders
            # sluit "doel klaar" niets terwijl er wel een doel staat
            open_ = self._state["open"]
            if open_:
                laatste = max(open_, key=lambda d: d.get("ontstaan", 0.0))["id"]
        if laatste is None:
            self._zeg(tekst.laten(self._laatste))
            return
        self._state["open"] = [d for d in self._state["open"] if d.get("id") != laatste]
        self._state["laatste"] = None
        self._store.touch("doelen")
        self._zeg(zin)

    def on_klaar(self, data=None, event_type=None):
        self._sluit(tekst.klaar(self._laatste))

    def on_laat(self, data=None, event_type=None):
        self._sluit(tekst.laten(self._laatste))

    # ---------------- voorstellen ----------------
    def _kies(self):
        nu = clock.now()
        klaar = [
            d for d in self._state["open"]
            if nu - float(d.get("laatste_poging_ts", 0.0)) >= RUST
        ]
        if not klaar:
            return None
        return min(klaar, key=lambda d: d.get("ontstaan", 0.0))

    def _stel_voor(self, doel):
        doel["pogingen"] = doel.get("pogingen", 0) + 1
        doel["laatste_poging_ts"] = clock.now()
        self._state["laatste"] = doel["id"]
        self._store.touch("doelen")
        zin = tekst.voorstel(doel.get("bron"), doel.get("zone"), doel.get("wat"), self._laatste)
        self._zeg(zin, doel.get("zone"))

    def _vul_aan(self):
        if len(self._state["open"]) >= MAX_OPEN:
            return
        dag = clock.lokaal_datum(clock.now()).isoformat()
        if self._state["vulling"].get(dag, 0) >= VULLING_DAG:
            return
        gevonden = self.afleiden()
        if gevonden is None:
            return
        bron, zone = gevonden
        self._state["open"].append({
            "id": uuid.uuid4().hex[:8],
            "bron": bron,
            "zone": zone,
            "wat": None,
            "ontstaan": clock.now(),
            "pogingen": 0,
            "laatste_poging_ts": 0.0,
        })
        self._state["vulling"][dag] = self._state["vulling"].get(dag, 0) + 1
        self._store.touch("doelen")

    def tick(self, forceer=False):
        """Eén ronde. Publiceert hoogstens één keer.

        `forceer` slaat de twee zachte poorten over (mag ze onderbreken, en
        de wachttijd na een initiatiefvoorstel). Het tijdvenster blijft
        gelden: buiten 09:00-21:00 gebeurt er ook geforceerd niets.
        """
        self._opruimen()
        if not (STIL[0] <= clock.lokaal_uur(clock.now()) < STIL[1]):
            return
        # geen aanraking vandaag: geen voorstel, ook geen nieuw doel
        if not forceer and not self._vandaag_gevoeld():
            return
        if not forceer and not self._kan_onderbreken():
            return
        if not forceer and self._wacht_nog():
            return
        # Eerst aanvullen (hooguit één per dag), dan voorstellen: anders
        # verstopt een oud doel dat nog op zijn rust wacht de dagelijkse
        # aanvulling volledig.
        self._vul_aan()
        doel = self._kies()
        if doel is not None:
            self._stel_voor(doel)

    def _lus(self):
        while not self._stop.wait(TIK):
            try:
                self.tick()
            except Exception:
                continue

    def stop(self):
        self._stop.set()


def init_module(event_bus, sem=None):
    return Doelen(event_bus)