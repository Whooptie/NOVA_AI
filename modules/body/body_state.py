# modules/body/body_state.py
"""
Body-state module voor Nova.
Leest body_map.json + body_appearance.json.
Houdt maagd-status bij per zone (persistent over reboots).
Luistert naar intent_body, publiceert state_body (snapshot) en body_reactie (de zin).
"""

import copy
import json
import random
import re
from pathlib import Path

from core import clock
from core import state_store
from core.thresholds import Drempel
from modules.body import body_tekst as tekst

DATA_DIR = Path(__file__).resolve().parent.parent.parent / "data"
MAP_PAD = DATA_DIR / "body_map.json"
APPEARANCE_PAD = DATA_DIR / "body_appearance.json"
STATE_PAD = DATA_DIR / "state.json"

# grens per aanroep: één aanraking kan geen sprong maken. Twee events in
# dezelfde beurt geven elk hun eigen stap, dus de beurt als geheel loopt wel
# op -- of dat te snel gaat is pas te horen in echte sessies.
MAX_STAP = 0.15
# verval per minuut; gedeeld door _decay() en de uitlezing op de brein-pagina
BLOOS_VERVAL = 0.12
NAT_VERVAL = 0.03
# een drempel boven 1.0 haalt de vergelijking tegen bloos/arousal nooit
SPRAAK_MAX = 0.95
COMFORT_STAP = 0.02
COMFORT_DAG_MAX = 0.10
COMFORT_VERVAL = 0.01
NIEUWS_START = 0.6
NIEUWS_MAX = 0.7
NIEUWS_DALING = 0.15
NIEUWS_HERSTEL = 0.10
NIEUWS_GEKEND = 0.4  # oud state-bestand zonder waarde: ze kent de zone al
# onder 0.2 is er geen reden om iets voor te stellen, boven 0.7 is ze te
# veel bezig om er nog bij te kunnen praten
INITIATIEF_BAND = (0.2, 0.7)
INITIATIEF_GAT = 180
REM_WOORDEN = ("stop", "nee", "wacht", "te veel", "au")
REM_MIN = 120
REM_MAX = 300
# closeness: alleen opgebouwd uit expliciete woorden, nooit uit aanwezigheid.
# Traag omhoog (een deel van de rest), sneller omlaag, en vanzelf terug naar nul.
CLOSENESS_OP = 0.06
CLOSENESS_NEER = 0.08
CLOSENESS_CAP = 1.0
CLOSENESS_DECAY = 0.004
# lezers: het verlaagt de spraakdrempel en rekt de initiatiefband op
CLOSENESS_SPRAAK = 0.06
CLOSENESS_INITIATIEF = 0.10
# wat op een zone niet lukt zolang ze er niet geoefend genoeg is.
# (zone, omschrijving) -> minimale ervaring
HARDE_GRENS = {
    ("rectum", "diep"): 0.20,
    ("anus_rand", "diep"): 0.10,
}
GRENS_DIEPTE = 0.5
GRENS_REK = 0.6
DUUR_MIN = 3
DUUR_MAX = 20
NAZINDER = 600
# een emotie mag het lichaam een duwtje geven, met plafond en verval
ECHO = {
    "verlegenheid": ("bloos", 0.15),
    "frustration": ("bloos", 0.10),
    "excitement": ("nat", 0.15),
    "waardering": ("nat", 0.08),
}
ECHO_CAP = 0.4
ECHO_DECAY = 0.01
# nat is multiplicatief op de stap; 5.0 maakt 0.15 even zwaar als bij bloos
ECHO_NAT_FACTOR = 5.0
# eerste treffer wint; overprikkeld mag meteen wisselen, de rest wacht
MODI = (
    ("overprikkeld", lambda s: max(s.persistent.get("pijn", {}).values() or [0.0]) > 0.6
                     or max(s.persistent.get("overgevoelig", {}).values() or [0.0]) > 0.3),
    ("terughoudend", lambda s: float(s.persistent.get("bloos", 0.0)) > 0.6),
    ("open", lambda s: s.arousal() > 0.4 and float(s.persistent.get("bloos", 0.0)) < 0.35),
)
# per modus: mag er nog een voorstel tussendoor?
MODUS_VAST = {"overprikkeld": False, "terughoudend": True, "open": True, "vlak": True}
MODUS_MIN = 120
# max één paar tegelijk, eerste treffer wint; het eerste lid is de winnaar
PAREN = (
    ("uitkijkend", "zenuwachtig", lambda s: 0.35 < s.arousal() < 0.6
     and float(s.persistent.get("bloos", 0.0)) > 0.55),
    ("blij", "onzeker", lambda s: s.arousal() > 0.55
     and 0.35 < float(s.persistent.get("bloos", 0.0)) < 0.6),
)
# welk vakje de winnaar bezet: de winnaar draagt de modus, de tweede alleen de toon
PAAR_MODUS = {"uitkijkend": "open", "blij": "open",
              "zenuwachtig": "terughoudend", "onzeker": "terughoudend"}

ZONE_WOORDEN = {
    "clitoris": ["clit", "clitoris"],
    "anus_rand": ["anus", "kontgat", "gatje", "achteraan"],
    "rectum": ["rectum"],
    "schaambeen": ["schaambeen"],
    "vulva": ["vulva", "schaam", "kut", "kutje"],
    "borst_onder": ["onderborst", "borst onder", "onder de borst"],
    "borst_rechts": ["rechterborst", "borst rechts"],
    "borst_links": ["linkerborst", "borst links", "borst"],
    "bekken": ["bekken"],
    "tepel_rechts": ["rechtertepel", "tepel rechts"],
    "tepel_links": ["linkertepel", "tepel links", "tepel"],
    "vagina": ["vagina"],
    "billen_onder": ["billen onder", "onder de billen"],
    "billen": ["billen", "bil"],
    "benen": ["benen", "dijen", "bovenbeen", "bovenbenen"],
    # kledingstukken: een hand op de stof is een hand op wat eronder zit.
    # Zonder deze woorden blijft "raak mijn short aan" gewoon stil.
    "torso": ["torso", "shirt", "topje", "top", "hoodie"],
    "venusheuvel": ["venusheuvel", "short", "shortje"],
    "rug": ["rug"],
    "schouders": ["schouder", "schouders"],
    # De kaart noemt deze ook; zonder woorden hier is het dode data en valt
    # een aanraking terug op de vorige zone. Ruimer dan de eerste set, dus
    # bewust achteraan: wat al een eigen zone heeft, wint altijd eerst.
    "buik": ["buik", "navel"],
    "nek": ["nek"],
    "hoofd": ["hoofd"],
    "gezicht": ["gezicht"],
    "ogen": ["ogen"],
    "lippen": ["lippen", "lip"],
    "mondhoeken": ["mondhoeken", "mondhoek"],
    "wangen_binnen": ["wangen binnen", "binnenkant van mijn wang"],
    # "wang" dekt ook "wangen"; daarom mag "gezicht" het niet hebben, want
    # gezicht staat eerder en zou beide specifiekere zones opeten
    "wangen": ["wang"],
    "tong": ["tong"],
    "oren": ["oren", "oor"],
    "elleboog_binnen": ["elleboog"],
    "dij_binnen": ["dij binnen", "binnendij", "binnenkant van mijn dij"],
    "staartbeen": ["staartbeen"],
    "perineum": ["perineum", "tussen mijn benen"],
    "knieen": ["knie", "knieën"],
    "kuiten": ["kuit", "kuiten"],
    "enkels": ["enkel", "enkels"],
}

# Zones zonder maagd-flip, zonder voorkeur en met nauwelijks ervaring.
# `billen_onder` staat hier ook in terwijl het wel nat opbouwt: rustig gaat
# over de administratie, niet over opwinding.
RUSTIG = {"benen", "billen", "billen_onder"}

# zones waar een aanraking opwinding opbouwt; de rest zakt
NAT_ZONES = ("tepel_links", "tepel_rechts", "clitoris", "vulva", "venusheuvel", "torso", "billen_onder")

# vanaf hier is ze eraan gewend: vlakker register, geen "Oh." meer
GEWEND_VANAF = 0.4
GEWEND_MAX = 3.0

# climax: alleen als de zone zelf ver genoeg staat, alleen bij een echte
# trigger, en niet twee keer binnen de cooldown. Op `nat` en niet op arousal,
# want arousal is gedempt door bloos en ervaring en zakt daarmee juist weg
# zodra het spannend wordt. De overgevoeligheid zakt over de cooldown.
NAT_CLIMAX = 0.75
CLIMAX_COOLDOWN = 8 * 60
OVERGEVOELIG = 0.5

_STORES = state_store.STORES


def _gedeelde_store(pad):
    """Eén store per pad, gedeeld met de andere body-modules."""
    return state_store.gedeelde_store(pad)


def _laad_json(pad, default):
    try:
        with open(pad, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default

def _datum() -> str:
    """Lokale dag, voor de dagelijkse rem op comfort."""
    return clock.lokaal_datum(clock.now()).isoformat()


class BodyState:
    def __init__(self, event_bus, store=None):
        self.event_bus = event_bus
        self.map = _laad_json(MAP_PAD, {"nodes": {}})
        self.appearance = _laad_json(APPEARANCE_PAD, {"nodes": {}})

        self._store = store or _gedeelde_store(STATE_PAD)
        self._store.registreer("body", {
            "maagd": {}, "nat": {}, "pijn": {}, "voorkeur": {},
            "bloos": 0.0, "bravoure": 0.0, "bravoure_boost": 0.0, "laatste_event_ts": 0.0,
            "gewend": {}, "ervaring": {}, "telling": {}, "laatste_zone": "",
            "comfort_zone": {}, "comfort_dag": {"datum": ""}, "nieuwsgierigheid": {},
            "laatste_initiatief_ts": 0.0, "rem_tot": 0.0,
            "na_begin": 0.0, "na_tot": 0.0, "na_afwerend": True,
            "echo": {"naam": "", "waarde": 0.0}, "modus": "", "modus_ts": 0.0, "closeness": 0.0,
            "paar": [],
        })
        self.persistent = self._store.get("body")
        self._laatste_publicatie = 0.0
        self._verlegenheid = Drempel(0.7, 0.6)
        self._verlegenheid.set(self.persistent.get("bloos", 0.0))
        self._bravoure = Drempel(0.65, 0.55)
        self._bravoure.set(self.persistent.get("bloos", 0.0))

        zones = ["tepel_links", "tepel_rechts", "borst_links", "borst_rechts",
                 "vulva", "clitoris", "vagina", "anus_rand", "rectum", "benen"]
        for z in zones:
            self.persistent["maagd"].setdefault(z, True)
            self.persistent.setdefault("nat", {}).setdefault(z, 0.0)
            self.persistent.setdefault("pijn", {}).setdefault(z, 0.0)
            self.persistent.setdefault("voorkeur", {}).setdefault(z, 0.0)

        # Migratie: oude globale nat-waarde naar per-zone
        if isinstance(self.persistent.get("nat"), (int, float)):
            oud = self.persistent["nat"]
            self.persistent["nat"] = {z: oud for z in zones}

        self.persistent.setdefault("bloos", 0.0)
        self.persistent.setdefault("bravoure_boost", 0.0)
        self.persistent.setdefault("laatste_event_ts", 0.0)
        self.persistent.setdefault("gewend", {})
        self.persistent.setdefault("ervaring", {})
        self.persistent.setdefault("overgevoelig", {})
        self.persistent.setdefault("comfort_zone", {})
        self.persistent.setdefault("comfort_dag", {"datum": ""})
        self.persistent.setdefault("nieuwsgierigheid", {})
        self.persistent.setdefault("laatste_climax_ts", {})

        if isinstance(self.persistent.get("laatste_climax_ts"), (int, float)):
            self.persistent["laatste_climax_ts"] = {}

        # Migratie: oude globale ervaring naar per-zone
        if isinstance(self.persistent.get("ervaring"), (int, float)):
            oud_e = self.persistent["ervaring"]
            self.persistent["ervaring"] = {z: oud_e for z in zones}
        for z in zones:
            self.persistent["ervaring"].setdefault(z, 0.0)

        self._laatste_zin = ""

        event_bus.subscribe("intent_body", self.on_body)
        event_bus.subscribe("system_ready", self._opslaan)
        event_bus.subscribe("emotion_trigger", self.on_emotion)
        event_bus.subscribe("intent_lichaam_feedback", self.on_feedback)

    def _opslaan(self, data=None, event_type=None):
        self._store.touch("body")

    def _vitals(self, arousal: float, bloos: float) -> dict:
        """Vitale expressie uit arousal en bloos; geen eigen state, één formule."""
        return {
            "ademhaling": round(12 + arousal * 18 + bloos * 6),
            "hartslag": round(62 + arousal * 45 + bloos * 20),
        }

    def _stilte_minuten(self) -> float:
        """Minuten sinds het laatste body-event; 0 als er nog geen was."""
        vorige = float(self.persistent.get("laatste_event_ts", 0.0))
        if not vorige:
            return 0.0
        return max(0.0, (clock.now() - vorige) / 60.0)

    def brein_toestand(self) -> dict:
        """Alleen de vitale cijfers voor de brein-pagina; geen zones of lijsten.

        De stilte wordt erop geprojecteerd: `_decay()` loopt enkel bij een
        event, dus zonder projectie blijft de uitlezing een halve dag op het
        cijfer van de laatste aanraking staan. Lezen, niet schrijven.
        """
        minuten = self._stilte_minuten()
        bloos = max(
            0.0, float(self.persistent.get("bloos", 0.0)) - minuten * BLOOS_VERVAL
        )
        return self._vitals(self.arousal(minuten), bloos)

    def snapshot(self, arousal: float = None) -> dict:
        p = self.persistent
        return {
            "ts": clock.now(),
            "bloos": p.get("bloos", 0.0),
            "bravoure": p.get("bravoure", 0.0),
            "bravoure_boost": p.get("bravoure_boost", 0.0),
            "laatste_zone": p.get("laatste_zone", ""),
            "maagd": copy.deepcopy(p.get("maagd", {})),
            "nat": copy.deepcopy(p.get("nat", {})),
            "pijn": copy.deepcopy(p.get("pijn", {})),
            "gewend": copy.deepcopy(p.get("gewend", {})),
            "ervaring": copy.deepcopy(p.get("ervaring", {})),
            "voorkeur": copy.deepcopy(p.get("voorkeur", {})),
            "overgevoelig": copy.deepcopy(p.get("overgevoelig", {})),
            "na_tot": p.get("na_tot", 0.0),
            "na_afwerend": p.get("na_afwerend", True),
            "echo": copy.deepcopy(p.get("echo", {})),
            "modus": p.get("modus", ""),
            "paar": list(p.get("paar") or []),
            "closeness": p.get("closeness", 0.0),
            # afgeleid, dus berekend en niet uit p
            "arousal": self.arousal() if arousal is None else arousal,
            # de waarde van vóór de stap, naast de actuele: de visualisatie
            # moet de aanleiding en de toestand apart kunnen tonen
            "arousal_actueel": self.arousal(),
            # vitale expressie: volgt arousal en bloos, geen eigen state
            **self._vitals(self.arousal(), float(p.get("bloos", 0.0))),
        }

    def _publiceer_state(self, arousal: float = None):
        if clock.now() - self._laatste_publicatie < 0.25:
            return
        self._laatste_publicatie = clock.now()
        self.event_bus.publish("state_body", self.snapshot(arousal))


    def amplitude(self, basis: float, ervaring: float) -> float:
        """Hoe nieuwer de zone, hoe groter de uitslag.

        Loopt van 1.4 (nooit aangeraakt) naar 0.8 (volledig gewend) en is per
        trigger hard begrensd op MAX_STAP. `ervaring` wordt geklemd zodat een
        scheve waarde uit een oud bestand de factor niet omhoog duwt.
        """
        e = max(0.0, min(1.0, float(ervaring)))
        return min(MAX_STAP, basis * (1.4 - 0.6 * e))

    def spraak_drempel(self, drempel: float, arousal: float) -> float:
        """Opwinding vreet aan de opbouw: 60% van de afstand tot de vloer.

        Proportioneel, want de drempel schuift zelf al mee met kleding,
        stijfheid en cyclus. De formule is zichzelf begrensd: bij volle
        opwinding blijft 40% van de afstand staan, dus onder een hoodie blijft
        het een uitschieter en op een topje niet.
        """
        # closeness geeft een klein vast duwtje omlaag: dichter bij hem praat
        # ze makkelijker, maar het blijft ondergeschikt aan arousal
        return drempel - (drempel - 0.35) * 0.6 * arousal - self.closeness() * CLOSENESS_SPRAAK

    def woord_drempel(self, arousal: float) -> float:
        """Vanaf hier verhuld praten in plaats van klinisch benoemen."""
        return max(0.20, 0.5 - arousal * 0.20)

    def arousal(self, minuten: float = 0.0) -> float:
        """Afgeleide opwinding: gewogen max over `nat`, gedempt door `bloos`
        en door de meest geoefende zone.

        `minuten` is optioneel: 0 leest de opgeslagen state, een waarde
        projecteert het verval van die stilte erop (voor de uitlezing).

        Niet opgeslagen en geen eigen decay: `nat` draagt het verval al. Een
        tweede opgeslagen waarde zou na een week naast `nat` en `bloos`
        staan en dan moet je ze gaan verzoenen.
        """
        nat = self.persistent.get("nat", {})
        nodes = self.map.get("nodes", {})
        gewogen = max(
            (
                max(0.0, float(waarde) - minuten * NAT_VERVAL)
                * float(nodes.get(zone, {}).get("gevoeligheid", 0.5))
                for zone, waarde in nat.items()
                if float(waarde) > 0
            ),
            default=0.0,
        )

        demping = 1.0 - self.huidige_bloos() * 0.25
        ervaring_max = max(self.persistent.get("ervaring", {}).values() or [0.0])
        demping *= 1.0 - float(ervaring_max) * 0.20

        return max(0.0, min(1.0, gewogen * demping))

    def huidige_bloos(self) -> float:
        return float(self.persistent.get("bloos", 0.0))

    def verhoog_bloos(self, factor: float) -> float:
        huidig = self.huidige_bloos()
        self.persistent["bloos"] = min(1.0, huidig + (1.0 - huidig) * factor)
        self._opslaan()
        self._publiceer_state()
        return self.persistent["bloos"]

    def _comfort_start(self, zone: str) -> float:
        """Startwaarde uit body_map; hieronder zakt comfort nooit."""
        node = self.map.get("nodes", {}).get(zone, {})
        return float(node.get("comfort_zone", node.get("comfort", 0.5)))

    def _comfort_plafond(self, zone: str) -> float:
        """Hoeveel er op deze zone te verdienen valt: de helft van de rest."""
        start = self._comfort_start(zone)
        return start + (1.0 - start) * 0.5

    def comfort_zone(self, zone: str) -> float:
        """Comfort op deze zone: tussen de startwaarde en het plafond."""
        start = self._comfort_start(zone)
        opgeslagen = self.persistent.get("comfort_zone", {}).get(zone)
        if opgeslagen is None:
            return start
        return max(start, min(self._comfort_plafond(zone), float(opgeslagen)))

    def verhoog_comfort(self, zone: str) -> float:
        """Positieve interactie: traag omhoog, met een rem per zone per dag."""
        dag = self.persistent.setdefault("comfort_dag", {"datum": ""})
        vandaag = _datum()
        if dag.get("datum") != vandaag:
            dag.clear()
            dag["datum"] = vandaag
        al = float(dag.get(zone, 0.0))
        plafond = self._comfort_plafond(zone)
        if al >= COMFORT_DAG_MAX or self.comfort_zone(zone) >= plafond:
            return self.comfort_zone(zone)
        stap = min(COMFORT_STAP, COMFORT_DAG_MAX - al)
        nieuw = min(plafond, self.comfort_zone(zone) + stap)
        self.persistent.setdefault("comfort_zone", {})[zone] = nieuw
        dag[zone] = al + stap
        return nieuw

    def nieuwsgierigheid(self, zone: str) -> float:
        """Hoog zolang ze de zone niet kent, zakt weg zodra ze hem leert."""
        opgeslagen = self.persistent.get("nieuwsgierigheid", {}).get(zone)
        if opgeslagen is None:
            if self.persistent.get("telling", {}).get(zone, 0) == 0:
                return NIEUWS_START
            return NIEUWS_GEKEND
        return max(0.0, min(NIEUWS_MAX, float(opgeslagen)))

    def _daal_nieuwsgierigheid(self, zone: str) -> None:
        nieuw = max(0.0, self.nieuwsgierigheid(zone) - NIEUWS_DALING)
        self.persistent.setdefault("nieuwsgierigheid", {})[zone] = nieuw

    def modus(self) -> str:
        """De stand die bij deze toestand hoort. Eerste treffer wint."""
        kandidaat = "vlak"
        for naam, toets in MODI:
            if toets(self):
                kandidaat = naam
                break

        huidig = self.persistent.get("modus") or ""
        if (
            huidig
            and kandidaat != huidig
            and kandidaat != "overprikkeld"
            and clock.now() - float(self.persistent.get("modus_ts", 0.0)) < MODUS_MIN
        ):
            return huidig

        # een paar mag alleen als het niet te veel is; de winnaar bezet het vakje
        paar = []
        if kandidaat != "overprikkeld":
            for winnaar, tweede, toets in PAREN:
                if toets(self):
                    paar = [winnaar, tweede]
                    if kandidaat == "vlak":
                        kandidaat = PAAR_MODUS[winnaar]
                    break

        if kandidaat != huidig:
            self.persistent["modus"] = kandidaat
            self.persistent["modus_ts"] = clock.now()
            self.event_bus.publish("modus_changed", {"oud": huidig, "nieuw": kandidaat})

        vorig_paar = list(self.persistent.get("paar") or [])
        if paar != vorig_paar:
            self.persistent["paar"] = paar
            self.event_bus.publish("paar_changed", {"oud": vorig_paar, "nieuw": paar})
        return kandidaat

    def on_emotion(self, data=None, event_type=None):
        """Eén actieve echo per keer: een nieuwe vervangt de oude."""
        paar = ECHO.get((data or {}).get("trigger"))
        if paar is None:
            return
        soort, waarde = paar
        self.persistent["echo"] = {"naam": soort, "waarde": min(ECHO_CAP, waarde)}

    def echo(self):
        """De actieve echo als (soort, waarde), of None."""
        e = self.persistent.get("echo") or {}
        waarde = float(e.get("waarde", 0.0))
        if waarde <= 0:
            return None
        return e.get("naam"), waarde
    
    def closeness(self) -> float:
        """Hoe dicht ze zich bij hem voelt. Alleen uit woorden, nooit uit
        aanwezigheid; veilig op een kaal object (tests)."""
        p = getattr(self, "persistent", None) or {}
        return max(0.0, min(CLOSENESS_CAP, float(p.get("closeness", 0.0))))

    def _verschuif_closeness(self, richting: str) -> float:
        huidig = self.closeness()
        if richting == "neer":
            nieuw = max(0.0, huidig - CLOSENESS_NEER)
        else:
            # asymptotisch: elke keer een deel van de rest, nooit in één keer vol
            nieuw = min(CLOSENESS_CAP, huidig + (CLOSENESS_CAP - huidig) * CLOSENESS_OP)
        self.persistent["closeness"] = nieuw
        return nieuw

    def on_feedback(self, data=None, event_type=None):
        """Expliciete feedback over de aanraking, in woorden.

        Een verzachter of versterker naast een aanraking komt met `stil`:
        het lichaam gaf die beurt al een zin, dus hier verschuift alleen
        de as. Een compliment of een losse opmerking krijgt wel een eigen
        antwoord, als eigen bron zodat awareness het overslaat.

        De emotie komt niet van hier: microlearning.py zet `waardering` al
        op `raw_user_message`, met de appraisal-factor erbij. Een tweede
        trigger hier zou dubbel wegen.
        """
        data = data or {}
        richting = data.get("richting", "op")
        soort = data.get("soort", "aanraking")
        self._verschuif_closeness(richting)
        self._opslaan()
        if data.get("stil"):
            self._publiceer_state()
            return
        zin = tekst.feedback(richting, soort=soort, laatste=getattr(self, "_laatste_zin", ""))
        self._laatste_zin = zin
        self._publiceer_state()
        self.event_bus.publish("body_reactie", {
            "text": zin, "zone": self.persistent.get("laatste_zone") or None,
            "klasse": "feedback", "bron": "feedback",
        })

    def _aftercare(self) -> str:
        """Stand van het venster, of "" als er niets loopt. Bij het verlopen
        wordt de gewenning één keer gehalveerd."""
        tot = float(self.persistent.get("na_tot", 0.0))
        if not tot:
            return ""
        nu = clock.now()
        if nu > tot + NAZINDER:
            # nog één beurt nazinderen, anders sluit het venster ongemerkt en
            # opent dezelfde beurt meteen een nieuwe grap
            self._sluit_aftercare()
            return "nazinderen"
        if nu > tot:
            return "nazinderen"
        if not self.persistent.get("na_afwerend", True):
            return "stil"
        begin = float(self.persistent.get("na_begin", 0.0))
        if nu - begin < (tot - begin) * 0.6:
            return "stil"
        return "afwerend"

    def _sluit_aftercare(self) -> None:
        self.persistent["na_tot"] = 0.0
        # halveren, niet wissen: gewenning van andere zones blijft staan
        for z in self.persistent.get("gewend", {}):
            self.persistent["gewend"][z] *= 0.5
        self.persistent["telling"] = {}
        self.persistent["bravoure_boost"] = 0.4

    def _open_aftercare(self, arousal: float) -> None:
        ervaring_max = max(self.persistent.get("ervaring", {}).values() or [0.0])
        if arousal < 0.45 + ervaring_max * 0.10:
            return
        duur = (DUUR_MAX - (DUUR_MAX - DUUR_MIN) * ervaring_max) * 60.0
        self.persistent["na_begin"] = clock.now()
        self.persistent["na_tot"] = clock.now() + duur
        self.persistent["na_afwerend"] = ervaring_max < 0.5
        zin = tekst.grap(getattr(self, "_laatste_zin", ""))
        self._laatste_zin = zin  # anders herhaalt de grap zich bij het volgende venster
        self.event_bus.publish("body_reactie", {
            "text": zin, "zone": None, "klasse": "aftercare",
        })

    def _harde_grens(self, zone: str, diepte: float, rek: float, ervaring: float):
        """De grens die nu in de weg zit, of None. Gaat vóór comfort."""
        if diepte <= GRENS_DIEPTE and rek <= GRENS_REK:
            return None
        for (g_zone, naam), minimum in HARDE_GRENS.items():
            if g_zone == zone and ervaring < minimum:
                return naam
        return None

    def _initiatief_mag(self, zone: str, arousal: float) -> bool:
        """Mag ze hier iets voorstellen? Benieuwder dan vertrouwd, en het
        moment moet kloppen."""
        if self.nieuwsgierigheid(zone) <= self.comfort_zone(zone):
            return False
        # telling is hier al opgehoogd: 1 betekent dat dit de eerste keer is,
        # en dan past "nog eens" nog niet
        if self.persistent.get("telling", {}).get(zone, 0) < 2:
            return False
        # closeness rekt de band op: dichter bij hem mag het ook net buiten
        marge = self.closeness() * CLOSENESS_INITIATIEF
        if not (INITIATIEF_BAND[0] - marge <= arousal <= INITIATIEF_BAND[1] + marge):
            return False
        if clock.now() - float(self.persistent.get("laatste_initiatief_ts", 0.0)) < INITIATIEF_GAT:
            return False
        if not MODUS_VAST.get(self.persistent.get("modus") or "vlak", True):
            return False
        # fail-closed: geen contextmanager of een fout betekent geen voorstel
        ctx = getattr(self.event_bus, "modules", {}).get("context_manager")
        if ctx is None:
            return False
        try:
            return bool(ctx.can_interrupt())
        except Exception:
            return False

    def _decay(self):
        """Tijdgebaseerd verval. Geeft de verstreken minuten terug."""
        nu = clock.now()
        vorige = self.persistent.get("laatste_event_ts", 0.0)
        self.persistent["laatste_event_ts"] = nu
        if not vorige:
            return 0.0
        minuten = max(0.0, (nu - vorige) / 60.0)
        if minuten <= 0:
            return 0.0

        self.persistent["bloos"] = max(
            0.0, self.persistent.get("bloos", 0.0) - minuten * BLOOS_VERVAL
        )
        for z in self.persistent.get("pijn", {}):
            self.persistent["pijn"][z] = max(0.0, self.persistent["pijn"][z] - minuten * 0.05)
        for z in self.persistent.get("nat", {}):
            self.persistent["nat"][z] = max(0.0, self.persistent["nat"][z] - minuten * NAT_VERVAL)
        for z in self.persistent.get("gewend", {}):
            self.persistent["gewend"][z] = max(0.0, self.persistent["gewend"][z] - minuten * 0.05)
        self.persistent["bravoure"] = max(
            0.0, self.persistent.get("bravoure", 0.0) - minuten * 0.20
        )
        self.persistent["bravoure_boost"] = max(
            0.0, self.persistent.get("bravoure_boost", 0.0) - minuten * 0.20
        )
        # ervaring zakt bijna niet: ~0,014 per dag. Eens boven de vloer leer
        # je een zone niet meer af, ook niet na een maand.
        for z in self.persistent.get("ervaring", {}):
            huidig = self.persistent["ervaring"][z]
            nieuw = max(0.0, huidig - minuten * 0.00001)
            if huidig > 0.6:
                nieuw = max(nieuw, 0.6)
            self.persistent["ervaring"][z] = nieuw
        for z in self.persistent.get("overgevoelig", {}):
            self.persistent["overgevoelig"][z] = max(
                0.0, self.persistent["overgevoelig"][z] - minuten * OVERGEVOELIG / (CLIMAX_COOLDOWN / 60)
            )
        echo = self.persistent.get("echo") or {}
        if float(echo.get("waarde", 0.0)) > 0:
            rest = float(echo["waarde"]) - minuten * ECHO_DECAY
            if rest <= 0:
                self.persistent["echo"] = {"naam": "", "waarde": 0.0}
            else:
                echo["waarde"] = rest
        # closeness zakt vanzelf: wat niet herhaald wordt, telt niet meer
        if float(self.persistent.get("closeness", 0.0)) > 0:
            self.persistent["closeness"] = max(
                0.0, self.persistent["closeness"] - minuten * CLOSENESS_DECAY
            )
        # comfort zakt terug naar de startwaarde en blijft daar staan
        comfort = self.persistent.get("comfort_zone", {})
        for z in list(comfort):
            start = self._comfort_start(z)
            nieuw = comfort[z] - minuten * (COMFORT_VERVAL / 1440.0)
            if nieuw <= start:
                del comfort[z]
            else:
                comfort[z] = nieuw
        # nieuwsgierigheid komt terug als ze de zone een tijd niet voelt
        nieuws = self.persistent.get("nieuwsgierigheid", {})
        ervaring_per_zone = self.persistent.get("ervaring", {})
        for z in nieuws:
            stijging = minuten * (NIEUWS_HERSTEL / 1440.0)
            # wat ze al kent, maakt minder nieuwsgierig
            if ervaring_per_zone.get(z, 0.0) > 0.5:
                stijging *= 0.5
            nieuws[z] = min(NIEUWS_MAX, nieuws[z] + stijging)

        return minuten

    def _zone_uit_tekst(self, tekst, data):
        for zone, woorden in ZONE_WOORDEN.items():
            if any(w in tekst for w in woorden):
                return zone
        # anders: de node-namen en aliassen uit de map
        for zone, node in self.map.get("nodes", {}).items():
            kandidaten = {str(zone).lower().replace("_", " "), str(zone).split("_")[0].lower()}
            if isinstance(node, dict):
                kandidaten.update(str(a).lower() for a in node.get("aliassen", []))
            for naam in kandidaten:
                if re.search(rf"\b{re.escape(naam)}\b", tekst):
                    return zone
        # geen zone in de tekst: blijf bij de vorige zone
        vorige = self.persistent.get("laatste_zone")
        if vorige:
            return vorige
        if data.get("type") == "penetratie":
            return "vagina"
        return None

    def _reset_andere_zones(self, vorige_zone, zone):
        """Na een geoefende zone naar een nieuwe: de gewenning van de andere
        zones zakt. Ze went snel aan wat ze kent en staat bij iets nieuws
        weer helemaal opnieuw."""
        if self.persistent["gewend"].get(vorige_zone, 0.0) <= 1.0:
            return
        for z in self.persistent["gewend"]:
            if z != zone:
                self.persistent["gewend"][z] *= 0.6

    def _instorting_zin(self):
        zin = tekst.instorting(getattr(self, "_laatste_zin", ""))
        self._laatste_zin = zin
        return zin

    def _paar_tweede(self):
        paar = self.persistent.get("paar") or []
        return paar[1] if len(paar) > 1 else None

    def _zin(self, klasse, zone, bloos=0.0, drempel=0.85, arousal=None):
        # bij een directe aanroep (tests, andere lezers) zelf berekenen
        arousal = self.arousal() if arousal is None else arousal
        laatste = getattr(self, "_laatste_zin", "")

        # extreem verlegen of opgewonden: geen opbouw, alleen een fragment.
        # Pijn is objectief en wint altijd van verlegenheid.
        if max(bloos, arousal) > self.spraak_drempel(drempel, arousal) and klasse not in ("pijn", "te_strak", "climax"):
            # de tweede helft van een paar kleurt de stilte: aarzelen i.p.v. hijgen
            if self._paar_tweede() in ("zenuwachtig", "onzeker"):
                zin = tekst.onzeker(laatste)
            else:
                zin = tekst.fragment(zone, laatste)
            self._laatste_zin = zin
            return zin

        verhuld = max(bloos, arousal) > self.woord_drempel(arousal)
        zin = tekst.kies(klasse, zone, verhuld, laatste)
        self._laatste_zin = zin
        return zin

    def on_body(self, data, event_type=None):
        minuten = self._decay()

        # vóór de aanraking: anders is arousal een echo van de stap die we
        # hieronder zelf zetten en zakt de drempel mee met onze eigen ingreep
        arousal = self.arousal()

        # nieuwe sessie: gewenning begint niet op nul maar op wat ze al kent.
        # Vóór de herstelzin, zodat die de boel daarna nog kan halveren.
        if minuten >= 8:
            for _z, _e in self.persistent.get("ervaring", {}).items():
                self.persistent["gewend"][_z] = max(
                    self.persistent["gewend"].get(_z, 0.0), min(_e * 2.0, GEWEND_MAX)
                )

        stand = self._aftercare()

        tekst_in = data.get("text", "").lower()
        zone = self._zone_uit_tekst(tekst_in, data)
        rem_actief = clock.now() < float(self.persistent.get("rem_tot", 0.0))
        if any(re.search(rf"\b{re.escape(w)}\b", tekst_in) for w in REM_WOORDEN):
            # "stop" bevat "top", dus bij een remsein blijft de vorige zone staan
            zone = self.persistent.get("laatste_zone") or zone
            self.persistent["rem_tot"] = clock.now() + random.randint(REM_MIN, REM_MAX)
            self.modus()
            zin = tekst.rem(getattr(self, "_laatste_zin", ""))
            self._laatste_zin = zin
            self._opslaan()
            self._publiceer_state(self.arousal())
            self.event_bus.publish("body_reactie", {
                "text": zin, "zone": zone, "klasse": "rem",
            })
            return

        if not zone:
            return

        vorige_zone = self.persistent.get("laatste_zone", "")
        if vorige_zone and vorige_zone != zone:
            self._reset_andere_zones(vorige_zone, zone)
        self.persistent["laatste_zone"] = zone

        type_ = data.get("type", "aanraking")
        sterkte = float(data.get("sterkte", 0.5))
        diepte = float(data.get("diepte", 0.5))
        rek = float(data.get("rek", 0.5))

        node = self.map.get("nodes", {}).get(zone, {})
        # overgevoelig na een climax: dezelfde aanraking komt harder aan
        gevoeligheid = float(node.get("gevoeligheid", 0.5)) * (
            1.0 + self.persistent.get("overgevoelig", {}).get(zone, 0.0)
        )
        comfort = self.comfort_zone(zone)

        maagd = self.persistent["maagd"].get(zone, True)
        pijn = self.persistent["pijn"].get(zone, 0.0)
        nat = self.persistent["nat"].get(zone, 0.0)
        voorkeur = self.persistent["voorkeur"].get(zone, 0.0)
        ervaring = self.persistent["ervaring"].get(zone, 0.0)

        # --- verlegenheid: stijgt bij intimiteit, extra bij eerste keer en klinische woorden
        # asymptotisch: elke prikkel duwt een deel van de resterende
        # afstand weg, zodat ze niet na twee aanrakingen vastzit op 1.0
        # lage comfort_zone = intiemer = sneller verlegen
        # bravoure is de beginhouding: zolang ze nog niet bloost, doet ze stoer.
        # Dat is wat er straks kan instorten.
        if self.persistent["bloos"] < 0.25:
            self.persistent["bravoure"] = max(self.persistent.get("bravoure", 0.0), 0.4)

        factor = max(0.10, min(0.45, 0.40 - (comfort - 0.30) * 0.5))
        if zone in ("clitoris", "vagina", "rectum"):
            factor += 0.10
        if maagd and zone not in RUSTIG:
            factor += 0.15 * (1.0 - ervaring)
        if any(w in tekst_in for w in ("vagina", "clitoris", "anus")):
            factor += 0.10
        # net hersteld: deze beurt maar een derde stijging, anders spreekt
        # de herstelzin zichzelf meteen tegen
        if stand:
            factor *= 0.5

        echo = self.echo()
        if echo and echo[0] == "bloos":
            factor += echo[1]
            # een duwtje, geen laag: verbruikt zodra het meetelt
            self.persistent["echo"] = {"naam": "", "waarde": 0.0}

        # gewenning: de eerste keer op een zone telt vol, daarna steeds minder
        gewend = self.persistent["gewend"].get(zone, 0.0)
        factor *= 1.0 / (1.0 + gewend * 0.7)
        self.persistent["gewend"][zone] = min(GEWEND_MAX, gewend + 1.0)
        # gewenning over dagen: halveert de stijging op den duur
        factor *= (1.0 - ervaring * 0.5)
        self.persistent["bloos"] = min(
            1.0, self.persistent["bloos"] + (1.0 - self.persistent["bloos"]) * factor
        )
        bloos = self.persistent["bloos"]

        # bij het overschrijden van de grens de emotie echt triggeren, één keer
        if self._verlegenheid.kruist(bloos):
            self.event_bus.publish("emotion_trigger", {"trigger": "verlegenheid"})

        # de dekmantel valt: bravoure stort in precies wanneer het spannend wordt
        instorting = False
        if self.persistent.get("bravoure", 0.0) > 0.3 and self._bravoure.kruist(bloos):
            self.persistent["bravoure"] = 0.0
            instorting = True
            self.event_bus.publish("bravoure_instorting", {"bloos": bloos, "zone": zone})

        # één keer opvragen: dezelfde demping bepaalt zowel de halve stap
        # door de stof als de verhoogde drempel verderop
        try:
            _kleding = getattr(self.event_bus, "modules", {}).get("kleding")
            bedekking = float(_kleding.drempel_bonus(zone)) if _kleding is not None else 0.0
        except Exception:
            bedekking = 0.0

        # --- nat: alleen zones met opbouw, en door de stof maar half.
        # venusheuvel en torso staan erbij omdat de short en het topje daar
        # zitten: anders begint opwinding pas bij blote huid.
        if zone in NAT_ZONES or type_ == "penetratie":
            stap = self.amplitude(0.10 * (0.5 + gevoeligheid), ervaring)
            if echo and echo[0] == "nat" and zone in NAT_ZONES:
                stap *= 1.0 + echo[1] * ECHO_NAT_FACTOR
                self.persistent["echo"] = {"naam": "", "waarde": 0.0}
            # bij penetratie zit de stof opzij, dus telt ze niet mee
            if bedekking > 0 and type_ != "penetratie":
                stap *= 0.5
            if rem_actief:
                stap *= 0.5
            self.persistent["nat"][zone] = min(1.0, nat + stap)
        else:
            self.persistent["nat"][zone] = max(0.0, nat - 0.02)
        nat = self.persistent["nat"][zone]

        # lage comfort_zone = eerder pijn bij dezelfde sterkte
        sterkte_drempel = 0.5 + comfort * 0.5
        hard = (zone in ("anus_rand", "rectum") and (diepte > 0.4 or rek > 0.5)) or sterkte > sterkte_drempel

        # --- klasse bepalen + pijn bijstellen
        if self._harde_grens(zone, diepte, rek, ervaring):
            klasse = "grens"
            pijn_nieuw = max(pijn, 0.4)
        elif hard:
            klasse = "pijn"
            pijn_nieuw = min(1.0, pijn + 0.30)
        elif pijn > 0.8:
            klasse = "pijn"
            pijn_nieuw = max(0.0, pijn - 0.20)
        elif maagd and type_ == "penetratie":
            klasse = "te_strak"
            pijn_nieuw = max(pijn, 0.6)
        elif zone in ("anus_rand", "rectum") and type_ == "penetratie" and nat < 0.6:
            klasse = "pijn"
            pijn_nieuw = min(1.0, pijn + 0.15)
        elif type_ == "penetratie" and nat > 0.45 and not maagd:
            klasse = "glijdt"
            pijn_nieuw = max(0.0, pijn - 0.15)
        elif pijn > 0.5:
            klasse = "pijn"
            pijn_nieuw = max(0.0, pijn - 0.05)
        else:
            klasse = "eerste_keer" if maagd else "ontmaagd"
            pijn_nieuw = max(0.0, pijn - 0.10)

        self.persistent["pijn"][zone] = pijn_nieuw

        if klasse == "pijn" and pijn_nieuw > 0.6:
            self.event_bus.publish("emotion_trigger", {"trigger": "frustration"})

        if klasse == "glijdt":
            self.persistent["voorkeur"][zone] = min(1.0, voorkeur + 0.10)
        elif (klasse in ("eerste_keer", "ontmaagd") and type_ == "aanraking"
              and sterkte < 0.6 and zone not in RUSTIG):
            self.persistent["voorkeur"][zone] = min(1.0, voorkeur + 0.05)

        # --- climax: alleen boven de grens, alleen bij een echte trigger,
        # nooit tijdens pijn, en niet twee keer binnen de cooldown
        nu = clock.now()
        if (
            nat > NAT_CLIMAX
            and klasse != "te_strak"
            # een verse, lichte pijnscheut blokkeert niet: juist de stevige
            # aanraking die nat over de grens duwt zou zichzelf anders afpakken
            and (klasse != "pijn" or pijn_nieuw <= 0.6)
            and (zone in ("clitoris", "vulva") or type_ == "penetratie")
            and nu - self.persistent["laatste_climax_ts"].get(zone, 0.0) > CLIMAX_COOLDOWN
        ):
            self.persistent["laatste_climax_ts"][zone] = nu
            self.persistent["overgevoelig"][zone] = OVERGEVOELIG
            klasse = "climax"
            # de dip erna: niet droog, maar wel gezakt
            self.persistent["nat"][zone] = 0.25
            nat = 0.25
            # de arousal van vóór de stap, niet de echo
            self.event_bus.publish("climax", {"zone": zone, "arousal": arousal})

        # --- maagd-vlag en ervaring. Een geblokkeerde poging telt niet mee:
        # de grens hangt zelf aan ervaring, dus anders lost hij zichzelf op
        # zonder dat er ooit een geslaagde diepe stoot was.
        if klasse != "grens":
            was_maagd = self.persistent["maagd"].get(zone, True)
            if zone in ("vagina", "rectum") and type_ == "penetratie":
                self.persistent["maagd"][zone] = False
            elif zone not in ("vagina", "rectum") and zone not in RUSTIG and type_ == "aanraking":
                self.persistent["maagd"][zone] = False

            # ervaring groeit met afnemend rendement; de eerste keer extra
            groei = (0.01 if zone in RUSTIG else 0.04) * (1.0 - ervaring)
            if was_maagd and zone in ("vagina", "rectum") and type_ == "penetratie":
                groei += 0.10
            self.persistent["ervaring"][zone] = min(1.0, ervaring + groei)
            if klasse not in ("pijn", "te_strak"):
                self.verhoog_comfort(zone)

        # kennen daalt de nieuwsgierigheid, ook als het pijn deed of de
        # grens in de weg zat
        self._daal_nieuwsgierigheid(zone)

        # geoefend is niet hetzelfde als vaardig: vlakker, maar "wacht" blijft
        if klasse in ("eerste_keer", "ontmaagd") and ervaring > GEWEND_VANAF:
            klasse = "gewend"

        if klasse in ("ontmaagd", "gewend") and self.persistent["voorkeur"].get(zone, 0) > 0.3:
            klasse = "glijdt" if random.random() < 0.4 else klasse

        bijslag = ervaring * 0.15 + bedekking
        gesteldheid = getattr(self.event_bus, "modules", {}).get("gesteldheid")
        if gesteldheid is not None:
            bijslag += gesteldheid.stijfheid() * 0.15
        cyclus = getattr(self.event_bus, "modules", {}).get("nova_cyclus")
        try:
            if cyclus is not None:
                # de cyclus is een duwtje, geen schakelaar
                bijslag += cyclus.bloos_drempel() - cyclus.prikkelbaar() * 0.05
        except Exception:
            pass
        # samengedrukt, zodat de clamp alleen nog een noodrem is
        drempel = min(SPRAAK_MAX, 0.80 + bijslag * 0.35)

        self.modus()
        if instorting:
            zin = self._instorting_zin()
        elif klasse == "grens":
            zin = tekst.grens(getattr(self, "_laatste_zin", ""))
        elif rem_actief and klasse != "climax":
            zin = tekst.rem(getattr(self, "_laatste_zin", ""))
        elif stand and klasse != "climax":
            zin = tekst.aftercare(stand, getattr(self, "_laatste_zin", ""))
        else:
            zin = self._zin(klasse, zone, bloos, drempel, arousal)

        # derde aanraking op dezelfde zone: één keer een extra zin, maar
        # in hetzelfde bericht in plaats van een tweede bubbel
        telling = self.persistent.setdefault("telling", {}).get(zone, 0) + 1
        self.persistent["telling"][zone] = telling
        if telling == 3 and self.persistent.get("pijn", {}).get(zone, 0) < 0.4:
            zin = zin.rstrip() + " Nog eens… maar zacht."

        self._laatste_zin = zin  # ook de uiteindelijke zin onthouden
        self._opslaan()
        self._publiceer_state(arousal)
        self.event_bus.publish("body_reactie", {
            "text": zin, "zone": zone, "klasse": klasse, "instorting": instorting,
        })

        if not stand:
            self._open_aftercare(arousal)
        self.modus()

        if not stand and self._initiatief_mag(zone, arousal):
            self.persistent["laatste_initiatief_ts"] = clock.now()
            self.event_bus.publish("initiatief_voorstel", {
                "zone": zone, "text": tekst.initiatief(zone, getattr(self, "_laatste_zin", "")),
            })

def init_module(event_bus, sem=None):
    return BodyState(event_bus)
