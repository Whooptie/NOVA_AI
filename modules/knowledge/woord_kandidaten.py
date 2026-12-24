# modules/knowledge/woord_kandidaten.py
#
# Punt 83 -- nieuwe woorden leren uit definities en voorbeeldzinnen.
#
# Het probleem: als Kevin "teach ziekte Een ziekte is een toestand waarin je
# lichaam niet goed werkt" typt, ontstaat er geen concept "toestand" of
# "lichaam". Nova leert dus niets bij uit de woorden ROND het woord dat Kevin
# uitlegt.
#
# Wat deze module doet (100% symbolisch, geen ML, geen embeddings):
#   1. Ze luistert mee op "teach_concept" (definitie) en "teach_example"
#      (voorbeeldzin). Ze verandert daar niets aan; semantic doet zijn werk
#      zoals altijd.
#   2. Uit de tekst haalt ze de inhoudswoorden, met dezelfde filter als de
#      bestaande auto-learn in response_pipeline.py: minstens 3 letters, geen
#      stopwoord, een echt Nederlands woord volgens simplemma, geen vervoegde
#      vorm op -e, en detect_pos() zegt "noun". Daar komt bij: het woord is
#      nog geen concept, is niet het woord dat net uitgelegd wordt, en is
#      geen meervoud van een woord dat Nova al kent.
#   3. Een woord wordt GEEN concept. Het komt in een teller
#      (data/woord_kandidaten.json). Pas als hetzelfde woord in DREMPEL
#      verschillende teksten voorkomt, wordt het een voorstel. Zo vallen
#      eenmalige woorden ("gooide", "redde") weg.
#   4. Nova toont de voorstellen alleen als Kevin erom vraagt, en slaat
#      NIETS op zolang Kevin niet bevestigt (zelfde besluit 1A als bij
#      knowledge_proposals.py).
#
# Commando's (de router zet ze om in events):
#   nieuwe woorden          -> toont de voorstellen (hoogstens 10)
#   neem woord 2 over       -> voorstel 2 wordt een (leeg) concept
#   neem alle woorden over  -> alle getoonde voorstellen
#   laat woord 2 vallen     -> voorstel 2 komt nooit meer terug
#
# Waarom andere commando's dan "neem 2 over" en "laat 2 vallen"? Die horen
# bij knowledge_proposals.py (Wikipedia-voorstellen). Twee lijsten met
# dezelfde commando's zouden elkaar in de weg zitten.
#
# Bekende beperkingen (eerlijk):
#   - Een woord wordt opgeslagen zoals het in de tekst staat. "gordijnen"
#     blijft "gordijnen" als "gordijn" nog geen concept is; bij het
#     overnemen past semantic.auto_learn() wel de bestaande meervoudsregel
#     toe. Dezelfde reden als in response_pipeline.py: een lemma wordt nooit
#     opgeslagen (fiets -> fietsen, vergiet -> vergieten), enkel gebruikt om
#     te beoordelen.
#   - Vervoegde werkwoorden die detect_pos() niet kent kunnen er nog
#     doorheen glippen. Het is een voorstel, geen besluit: Kevin zegt nee.
#
# Luistert op:
#   teach_concept                      {"word", "meaning"}
#   teach_example                      {"word", "sentence"}
#   intent_woord_kandidaten_toon       {}
#   intent_woord_kandidaten_neem       {"nummer": int|None, "alles": bool}
#   intent_woord_kandidaten_vallen     {"nummer": int}

import json
import os
import re
import tempfile
import time

from modules.paths import get_project_root

try:
    from core.nl_stopwoorden import STOPWOORDEN
except Exception:
    STOPWOORDEN = frozenset()

try:
    import simplemma
except Exception:
    simplemma = None

try:
    from modules.chat.response_pipeline import AUTO_LEARN_EXTRA_STOPWOORDEN
except Exception:
    AUTO_LEARN_EXTRA_STOPWOORDEN = frozenset()

PROJECT_ROOT = get_project_root(__file__)
STANDAARD_PAD = PROJECT_ROOT / "data" / "woord_kandidaten.json"

DREMPEL = 2                     # in zoveel VERSCHILLENDE teksten moet een woord staan
MAX_VOORSTELLEN = 10            # per keer tonen
LIJST_GELDIG_SECONDEN = 600     # nummers blijven 10 minuten geldig (zoals knowledge_proposals)
MAX_KANDIDATEN = 500            # zo groot mag de teller worden; oudste eenmalige vallen weg
MIN_LENGTE = 4                  # korter dan dit is zelden een bruikbaar naamwoord

_WOORD = re.compile(r"[a-zà-ÿ]+")


def _leeg():
    return {"kandidaten": {}, "afgewezen": []}


class WoordKandidaten:
    def __init__(self, event_bus, sem=None, pad=None, nu=time.time):
        self.event_bus = event_bus
        self.sem = sem
        self.pad = pad or STANDAARD_PAD
        self.nu = nu
        self.data = self._laad()
        self._lijst = []          # laatst getoonde voorstellen (woorden)
        self._lijst_tijd = 0.0

        event_bus.subscribe("teach_concept", self._on_teach_concept)
        event_bus.subscribe("teach_example", self._on_teach_example)
        event_bus.subscribe("intent_woord_kandidaten_toon", self.on_toon)
        event_bus.subscribe("intent_woord_kandidaten_neem", self.on_neem)
        event_bus.subscribe("intent_woord_kandidaten_vallen", self.on_vallen)
        event_bus.publish("module_loaded", {"name": "woord_kandidaten"})

    # ---------------------------------------------------------
    # Opslag
    # ---------------------------------------------------------
    def _laad(self):
        try:
            with open(self.pad, "r", encoding="utf-8") as f:
                d = json.load(f)
            if (isinstance(d, dict) and isinstance(d.get("kandidaten"), dict)
                    and isinstance(d.get("afgewezen"), list)):
                return d
        except Exception:
            pass
        return _leeg()

    def _bewaar(self):
        """Atomisch schrijven: eerst een tijdelijk bestand, dan vervangen."""
        try:
            map_ = os.path.dirname(str(self.pad)) or "."
            os.makedirs(map_, exist_ok=True)
            fd, tmp = tempfile.mkstemp(dir=map_, suffix=".tmp")
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(self.data, f, ensure_ascii=False, indent=2)
            os.replace(tmp, self.pad)
        except Exception:
            pass   # een teller die niet bewaard kan worden mag Nova nooit breken

    # ---------------------------------------------------------
    # Filter (zelfde idee als response_pipeline._auto_learn_from_sentence)
    # ---------------------------------------------------------
    def _heeft_concept(self, woord):
        try:
            return bool(self.sem.store.has_concept(woord))
        except Exception:
            return False

    def _is_al_concept(self, woord):
        """True als het woord (of zijn enkelvoud) nu al een concept is."""
        if self._heeft_concept(woord):
            return True
        enkel = self._enkelvoud(woord)
        return enkel != woord and self._heeft_concept(enkel)

    def _enkelvoud(self, woord):
        """Enkel om te beoordelen of we dit woord al kennen als meervoud."""
        try:
            return self.sem.teach_engine._normalize_plural_if_noun(woord, "noun")
        except Exception:
            return woord

    def _is_kandidaat(self, woord, doelwoord):
        if len(woord) < MIN_LENGTE:
            return False
        if woord in STOPWOORDEN or woord in AUTO_LEARN_EXTRA_STOPWOORDEN:
            return False
        if woord in self.data["afgewezen"]:
            return False

        if simplemma is not None:
            try:
                if not simplemma.is_known(woord, lang="nl"):
                    return False
                grondvorm = simplemma.lemmatize(woord, lang="nl")
                # vervoegde vorm op -e (nieuwe, grote, werkte): overslaan
                if (woord.endswith("e") and grondvorm != woord
                        and not grondvorm.endswith("e")):
                    return False
            except Exception:
                pass

        try:
            if self.sem.sense_engine.detect_pos(woord) != "noun":
                return False
        except Exception:
            return False

        if self._heeft_concept(woord):
            return False
        enkel = self._enkelvoud(woord)
        if enkel != woord and (self._heeft_concept(enkel) or enkel in self.data["afgewezen"]):
            return False
        if doelwoord and (woord == doelwoord or enkel == doelwoord):
            return False
        return True

    # ---------------------------------------------------------
    # Tellen
    # ---------------------------------------------------------
    def verwerk_tekst(self, tekst, doelwoord=""):
        """Telt de kandidaat-woorden uit één tekst. Geeft het aantal geteld."""
        tekst = (tekst or "").strip()
        if not tekst:
            return 0
        doelwoord = (doelwoord or "").strip().lower()
        sleutel = tekst.lower()        # een identieke tekst telt maar één keer
        geteld = 0
        gezien = set()
        for woord in _WOORD.findall(sleutel):
            if woord in gezien:
                continue
            gezien.add(woord)
            if not self._is_kandidaat(woord, doelwoord):
                continue
            item = self.data["kandidaten"].setdefault(
                woord, {"teksten": [], "voorbeeld": tekst, "eerste": self.nu()})
            if sleutel in item["teksten"]:
                continue
            item["teksten"].append(sleutel)
            geteld += 1
        if geteld:
            self._snoei()
            self._bewaar()
        return geteld

    def _snoei(self):
        """Houd de teller klein: eerst vallen de oudste woorden met 1 tekst weg."""
        k = self.data["kandidaten"]
        if len(k) <= MAX_KANDIDATEN:
            return
        eenmalig = sorted((w for w, i in k.items() if len(i["teksten"]) < DREMPEL),
                          key=lambda w: k[w]["eerste"])
        for w in eenmalig[: len(k) - MAX_KANDIDATEN]:
            del k[w]

    def _on_teach_concept(self, data, event_type=None):
        data = data or {}
        self.verwerk_tekst(data.get("meaning", ""), data.get("word", ""))

    def _on_teach_example(self, data, event_type=None):
        data = data or {}
        self.verwerk_tekst(data.get("sentence", ""), data.get("word", ""))

    # ---------------------------------------------------------
    # Voorstellen tonen en beslissen
    # ---------------------------------------------------------
    def voorstellen(self):
        """Woorden die in minstens DREMPEL teksten stonden, meest voorkomend eerst.

        Woorden die ondertussen een concept zijn geworden (bv. met 'teach' geleerd
        zonder eerst 'neem woord N over') worden overgeslagen: de teller keek
        daar alleen bij het tellen naar, niet meer bij het tonen van de lijst
        (18 december 2026)."""
        k = self.data["kandidaten"]
        woorden = [w for w, i in k.items()
                   if len(i["teksten"]) >= DREMPEL and not self._is_al_concept(w)]
        woorden.sort(key=lambda w: (-len(k[w]["teksten"]), w))
        return woorden[:MAX_VOORSTELLEN]

    def _zeg(self, tekst):
        self.event_bus.publish("chat_response", {"source": "woord_kandidaten", "text": tekst,
                                                 "instant": True})

    def _lijst_actueel(self):
        return bool(self._lijst) and (self.nu() - self._lijst_tijd) < LIJST_GELDIG_SECONDEN

    def on_toon(self, data=None, event_type=None):
        lijst = self.voorstellen()
        if not lijst:
            self._zeg("Ik heb nog geen nieuwe woorden om voor te stellen. Een woord "
                      f"komt pas in de lijst als het in {DREMPEL} verschillende definities "
                      "of voorbeeldzinnen staat.")
            return
        self._lijst = lijst
        self._lijst_tijd = self.nu()
        regels = ["Deze woorden kwamen vaker voor in wat je me leerde en zijn nog geen concept:"]
        for n, woord in enumerate(lijst, 1):
            item = self.data["kandidaten"][woord]
            regels.append(f"{n}. {woord} ({len(item['teksten'])}x) - bv. \"{item['voorbeeld']}\"")
        regels.append("Typ 'neem woord N over', 'neem alle woorden over' of 'laat woord N vallen'.")
        self._zeg("\n".join(regels))

    def _kies(self, nummer):
        if not self._lijst_actueel():
            self._zeg("Typ eerst 'nieuwe woorden' om de lijst te zien (de nummers blijven "
                      "10 minuten geldig).")
            return None
        if nummer is None or not (1 <= nummer <= len(self._lijst)):
            self._zeg(f"Kies een nummer tussen 1 en {len(self._lijst)}.")
            return None
        return self._lijst[nummer - 1]

    def _verwijder(self, woord):
        self.data["kandidaten"].pop(woord, None)
        self._lijst = [w for w in self._lijst if w != woord]

    def on_neem(self, data, event_type=None):
        data = data or {}
        if data.get("alles"):
            if not self._lijst_actueel():
                self._zeg("Typ eerst 'nieuwe woorden' om de lijst te zien.")
                return
            woorden = list(self._lijst)
        else:
            woord = self._kies(data.get("nummer"))
            if woord is None:
                return
            woorden = [woord]

        genomen = []
        for woord in woorden:
            try:
                self.sem.auto_learn(woord)
                genomen.append(woord)
            except Exception:
                continue
            self._verwijder(woord)
        self._bewaar()
        if genomen:
            self._zeg("Opgeslagen als nieuw woord: " + ", ".join(genomen) +
                      ". Ze hebben nog geen betekenis; leer ze met 'teach <woord> <betekenis>'.")
        else:
            self._zeg("Dat lukte niet; er is niets opgeslagen.")

    def on_vallen(self, data, event_type=None):
        woord = self._kies((data or {}).get("nummer"))
        if woord is None:
            return
        if woord not in self.data["afgewezen"]:
            self.data["afgewezen"].append(woord)
        self._verwijder(woord)
        self._bewaar()
        self._zeg(f"Goed, '{woord}' stel ik niet meer voor.")


def init_module(event_bus, sem=None):
    return WoordKandidaten(event_bus, sem=sem)