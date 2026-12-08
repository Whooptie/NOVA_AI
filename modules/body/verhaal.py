# modules/body/verhaal.py
"""Autobiografisch geheugen van het lichaam.

Eén regel per betekenisvolle gebeurtenis, append-only in data/verhaal.jsonl.
De tag is de filter: geen tag, geen regel. Er wordt niets uitgesproken bij het
schrijven — de enige stem is `herhaling()`, en die komt alleen bij een aanraking.

De dagafsluiting hangt aan `intent_body`: de eerste aanraking na middernacht
schrijft de regel van gisteren, één keer. Geen thread, geen timer.
"""

import json
from pathlib import Path

from core import clock
from core import state_store
from modules.body import verhaal_tekst as tekst

DATA_DIR = Path(__file__).resolve().parent.parent.parent / "data"
VERHAAL_PAD = DATA_DIR / "verhaal.jsonl"
STATE_PAD = DATA_DIR / "state.json"

DAG_CAP = 20
HERHALING_DAGEN = 14
HERHALING_MIN = 3
HERHALING_RUST = 7 * 86400
HERHALING_GAT = 86400
HERHALING_STIL = (9, 21)
BEWAAR_DAGEN = 30
MIN_REGELS_VOOR_AFSLUITING = 2

# Welke klasse welke tag wordt. Eerste treffer wint; geen tag, geen regel.
TAGS = {
    "climax": "climax",
    "grens": "grens",
    "instorting": "instorting",
    "eerste_keer": "eerste_keer",
    "aftercare": "aftercare",
}

_STORES = state_store.STORES


def _gedeelde_store(pad):
    return state_store.gedeelde_store(pad)


def _datum(ts=None):
    return clock.lokaal_datum(clock.now() if ts is None else ts).isoformat()


class Verhaal:
    def __init__(self, event_bus, store=None):
        self.event_bus = event_bus
        self._store = store or _gedeelde_store(STATE_PAD)
        self._store.registreer("verhaal", {
            "laatste_dag": "", "per_dag": {}, "per_tag": {},
            "overgeslagen": {}, "laatst_gezegd": {}, "laatste_herinnering_ts": 0.0,
            "laatste_zin": "", "kleding": {},
        })
        self._state = self._store.get("verhaal")
        event_bus.subscribe("intent_body", self.on_aanraking)
        event_bus.subscribe("body_reactie", self.on_reactie)
        event_bus.subscribe("kleding_changed", self.on_kleding)

    # ---------------- schrijven ----------------

    def _schrijf(self, tag, data=None):
        """Eén regel, tenzij de dag vol is. Geeft True terug als ze er staat."""
        vandaag = _datum()
        self._state["laatste_dag"] = self._state.get("laatste_dag") or vandaag
        geteld = self._state["per_dag"].get(vandaag, 0)
        if geteld >= DAG_CAP:
            self._state["overgeslagen"][vandaag] = self._state["overgeslagen"].get(vandaag, 0) + 1
            self._store.touch("verhaal")
            return False

        data = data or {}
        zone = data.get("zone")
        zones = [zone] if isinstance(zone, str) and zone else list(zone or [])
        # `wat` en `betrokken` mogen door de aanroeper ingevuld worden; anders
        # is de tag zelf de beschrijving en de zone de betrokkene.
        regel = {
            "ts": clock.now(),
            "tag": tag,
            "zone": zones,
            "modus": self._modus(),
            "paar": self._paar(),
            "wat": data.get("wat") or (f"{tag}:{zone}" if zone else tag),
            "betrokken": list(data.get("betrokken") or zones),
            "emotie": data.get("emotie") or "",
        }
        try:
            VERHAAL_PAD.parent.mkdir(parents=True, exist_ok=True)
            with open(VERHAAL_PAD, "a", encoding="utf-8") as f:
                f.write(json.dumps(regel, ensure_ascii=False) + "\n")
        except OSError:
            return False

        self._state["per_dag"][vandaag] = geteld + 1
        self._state["per_tag"].setdefault(tag, []).append(clock.now())
        self._ruim_op()
        self._store.touch("verhaal")
        return True

    def _modus(self):
        body = getattr(self.event_bus, "modules", {}).get("body")
        try:
            return body.persistent.get("modus", "") if body is not None else ""
        except Exception:
            return ""

    def _paar(self):
        body = getattr(self.event_bus, "modules", {}).get("body")
        try:
            return list(body.persistent.get("paar") or []) if body is not None else []
        except Exception:
            return []

    def _ruim_op(self):
        grens = clock.now() - BEWAAR_DAGEN * 86400
        for tag in list(self._state["per_tag"]):
            self._state["per_tag"][tag] = [t for t in self._state["per_tag"][tag] if t >= grens]
            if not self._state["per_tag"][tag]:
                del self._state["per_tag"][tag]
        for dag in list(self._state["per_dag"]):
            if dag < _datum(grens):
                del self._state["per_dag"][dag]
        for dag in list(self._state["overgeslagen"]):
            if dag < _datum(grens):
                del self._state["overgeslagen"][dag]

    def on_reactie(self, data=None, event_type=None):
        data = data or {}
        # een instorting wint van de klasse: de zin is dan de instortingszin
        tag = "instorting" if data.get("instorting") else TAGS.get(data.get("klasse"))
        if tag:
            self._schrijf(tag, data)

    def on_kleding(self, data=None, event_type=None):
        """Alleen `uit` telt, en maar één regel per keer."""
        # kleding.py publiceert "items"; "stand" is de oudere, lossere vorm
        stand = (data or {}).get("items") or (data or {}).get("stand") or {}
        vorige = self._state.get("kleding") or {}
        if not vorige:
            # eerste keer: dit is de nulmeting, geen gebeurtenis. Anders
            # schrijft de eerste stand een regel voor elk stuk dat al uit is.
            self._state["kleding"] = dict(stand)
            self._store.touch("verhaal")
            return
        uit = [item for item, toestand in stand.items()
               if toestand == "uit" and vorige.get(item) != "uit"]
        self._state["kleding"] = dict(stand)
        self._store.touch("verhaal")
        if uit:
            self._schrijf("kleding", {
                "wat": "kleding: " + ", ".join(uit),
                "betrokken": uit,
            })

    # ---------------- dagafsluiting ----------------

    def _sluit_dag_af(self):
        vandaag = _datum()
        vorige = self._state.get("laatste_dag") or ""
        if not vorige:
            self._state["laatste_dag"] = vandaag
            self._store.touch("verhaal")
            return
        if vorige == vandaag:
            return
        if self._state["per_dag"].get(vorige, 0) >= MIN_REGELS_VOOR_AFSLUITING:
            # pas opschuiven als de regel er echt staat: mislukt het
            # schrijven, dan probeert de volgende aanraking het opnieuw
            if not self._schrijf_afsluiting(vorige):
                return
        self._state["laatste_dag"] = vandaag
        self._store.touch("verhaal")

    def _schrijf_afsluiting(self, dag):
        """De samenvattende regel van één dag. True als hij klaar is.

        Valt bewust BUITEN de dagcap: het is er hooguit één per dag, en hem
        wegduwen omdat de dag vol zat zou juist de afsluiting kosten. Het
        slechtste geval is dus 21 regels op een dag.
        """
        # Zelf lezen in plaats van via laatste(): die geeft [] voor "geen
        # regels" én voor "bestand onleesbaar", en dan zou een leesfout als
        # "niets te doen" doorgaan en de dag toch opschuiven.
        regels = []
        try:
            with open(VERHAAL_PAD, "r", encoding="utf-8") as f:
                for ruw in f:
                    ruw = ruw.strip()
                    if not ruw:
                        continue
                    try:
                        regels.append(json.loads(ruw))
                    except json.JSONDecodeError:
                        continue
        except OSError:
            return False

        # al afgesloten? Dan niets doen. Dekt het venster tussen het
        # schrijven en het opslaan van laatste_dag: crasht het proces
        # daartussen, dan zou een herstart dezelfde dag nog eens afsluiten.
        # Let op: zoeken in ALLE regels, niet in `gisteren` hieronder -- de
        # afsluitende regel draagt `ts` van het moment van schrijven (vandaag)
        # en hoort dus via zijn eigen `dag`-veld bij de dag die hij sluit.
        if any(r.get("tag") == "dag" and r.get("dag") == dag for r in regels):
            return True

        gisteren = [r for r in regels if _datum(r.get("ts", 0)) == dag]
        if not gisteren:
            return True
        per_tag = {}
        for r in gisteren:
            per_tag[r.get("tag")] = per_tag.get(r.get("tag"), 0) + 1
        delen = [f"{n} keer {tag}" if n > 1 else tag for tag, n in per_tag.items()]
        zin = tekst.afsluiting(delen, self._state.get("laatste_zin", ""))
        self._state["laatste_zin"] = zin
        regel = {"ts": clock.now(), "tag": "dag", "dag": dag, "zone": [], "modus": "",
                 "paar": [], "wat": zin}
        try:
            with open(VERHAAL_PAD, "a", encoding="utf-8") as f:
                f.write(json.dumps(regel, ensure_ascii=False) + "\n")
        except OSError:
            return False
        return True

    # ---------------- herhaling ----------------

    def herhaling(self):
        """De tag die vaak terugkomt en lang niet genoemd is, of None."""
        nu = clock.now()
        if not (HERHALING_STIL[0] <= clock.lokaal_uur(nu) < HERHALING_STIL[1]):
            return None
        laatste = float(self._state.get("laatste_herinnering_ts", 0.0))
        if laatste and nu - laatste < HERHALING_GAT:
            return None
        ctx = getattr(self.event_bus, "modules", {}).get("context_manager")
        if ctx is None:
            return None
        try:
            if not ctx.can_interrupt():
                return None
        except Exception:
            return None

        grens = nu - HERHALING_DAGEN * 86400
        kandidaten = [
            (tag, len([t for t in tijden if t >= grens]))
            for tag, tijden in self._state["per_tag"].items()
        ]
        kandidaten = [(tag, n) for tag, n in kandidaten if n >= HERHALING_MIN]
        kandidaten = [
            (tag, n) for tag, n in kandidaten
            if not self._state["laatst_gezegd"].get(tag)
            or nu - float(self._state["laatst_gezegd"][tag]) >= HERHALING_RUST
        ]
        if not kandidaten:
            return None
        tag, _ = max(kandidaten, key=lambda k: k[1])
        zin = tekst.herinnering(tag, self._state.get("laatste_zin", ""))
        if not zin:
            return None
        self._state["laatste_zin"] = zin
        self._state["laatst_gezegd"][tag] = nu
        self._state["laatste_herinnering_ts"] = nu
        self._store.touch("verhaal")
        return zin

    # ---------------- lezen ----------------

    def laatste(self, n=10):
        regels = []
        try:
            with open(VERHAAL_PAD, "r", encoding="utf-8") as f:
                for regel in f:
                    regel = regel.strip()
                    if not regel:
                        continue
                    try:
                        regels.append(json.loads(regel))
                    except json.JSONDecodeError:
                        continue
        except OSError:
            return []
        return regels[-int(n):]

    def bevat(self, tag):
        return [r for r in self.laatste(10_000) if r.get("tag") == tag]

    def vandaag(self):
        dag = _datum()
        return {
            "regels": [r for r in self.laatste(400) if _datum(r.get("ts", 0)) == dag],
            "overgeslagen": self._state["overgeslagen"].get(dag, 0),
        }

    # ---------------- trigger ----------------

    def on_aanraking(self, data=None, event_type=None):
        """De enige ingang voor de dagafsluiting en de herhaling.

        Een remsein is geen aanraking: de dag sluit er wel op af, maar er
        komt geen herinnering bovenop een "stop".
        """
        self._sluit_dag_af()
        if (data or {}).get("rem"):
            return
        zin = self.herhaling()
        if zin:
            self.event_bus.publish("verhaal_herinnering", {"text": zin})


def alle_tags():
    """Alle tags, inclusief de tag die niet via TAGS loopt (kleding)."""
    return sorted(list(TAGS) + ["kleding"])


def init_module(event_bus, sem=None):
    return Verhaal(event_bus)