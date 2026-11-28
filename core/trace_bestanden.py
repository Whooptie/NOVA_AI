# core/trace_bestanden.py
#
# Live brein-weergave (nova_state.md, punt 79): ALLE json- en jsonl-bestanden zichtbaar.
#
# WAT DOET DIT?
#   1. BestandsBewaker: kijkt om de paar seconden of een .json- of .jsonl-bestand in je project
#      veranderd is (andere grootte of ander tijdstip van laatste wijziging) of nieuw is. Elke
#      verandering wordt doorgegeven, zodat de pagina dat bestand kan laten oplichten. Er wordt
#      NIETS aan je code veranderd en niets uit de bestanden gelezen: alleen map-info (naam,
#      grootte, tijd). Een nieuw bestand wordt vanzelf opgemerkt.
#   2. bouw_bestandskaart(): zoekt bij elk bestand welke modules het noemen. Dat gebeurt door in de
#      broncode van elke module te tellen hoe vaak de bestandsnaam er in staat ("emotion_state.json"
#      staat in emotion_engine.py). Dat is een GOK op basis van de tekst, niet een meting van wie
#      er echt schrijft: een bestand dat door twee modules genoemd wordt, hangt aan de module die
#      het vaakst voorkomt. De pagina laat alle genoemde modules zien als je erop tikt.
#
# GEEN BESTANDEN NEGEREN:
#   Alles wat .json of .jsonl heet wordt getoond (behalve .git, __pycache__ en virtuele omgevingen).
#   Bestanden die vaak veranderen (interactions.jsonl) worden niet weggelaten maar krijgen per
#   verandering een zachtere flits: de pagina rekent daarvoor met "a", het aantal veranderingen
#   in de laatste minuut.
#
# PRIVACY: alleen bestandsnamen en mapnamen, nooit de inhoud.
#
# VEILIGHEID: elke fout (bestand weg tijdens het lezen, geen rechten) wordt overgeslagen; de bewaker
#   draait in een eigen achtergrondthread en kan Nova nooit stoppen.
#
# PUUR SYMBOLISCH: tellen en vergelijken. Geen ML.

import inspect
import os
import re
import threading
import time
from collections import deque
from pathlib import Path

EXTENSIES = (".json", ".jsonl")
NEGEER_MAPPEN = {".git", "__pycache__", "node_modules", ".venv", "venv", "env", "site-packages", ".pytest_cache", ".mypy_cache"}
STANDAARD_INTERVAL = 2.0          # seconden tussen twee controles
MAX_BESTANDEN = 5000              # veiligheidsgrens voor een heel grote projectmap
MINUUT = 60.0


def scan_bestanden(root, extensies=EXTENSIES, negeer_mappen=NEGEER_MAPPEN):
    """
    {relatief pad (met /): (tijd_laatste_wijziging_ns, grootte)} van alle .json/.jsonl onder root.
    Leest de bestanden niet, kijkt alleen naar de map-info.
    """
    uit = {}
    root = Path(root)
    stapel = [str(root)]
    while stapel and len(uit) < MAX_BESTANDEN:
        map_pad = stapel.pop()
        try:
            with os.scandir(map_pad) as ingang:
                for item in ingang:
                    try:
                        if item.is_dir(follow_symlinks=False):
                            if item.name not in negeer_mappen:
                                stapel.append(item.path)
                        elif item.name.endswith(extensies) and item.is_file(follow_symlinks=False):
                            info = item.stat(follow_symlinks=False)
                            rel = os.path.relpath(item.path, str(root)).replace(os.sep, "/")
                            uit[rel] = (info.st_mtime_ns, info.st_size)
                    except OSError:
                        continue
        except OSError:
            continue
    return uit


class BestandsBewaker:
    """Controleert op de achtergrond of json-bestanden veranderen en meldt dat via een functie."""

    def __init__(self, root, op_wijziging, interval=STANDAARD_INTERVAL, klok=time.time):
        self.root = Path(root)
        self.op_wijziging = op_wijziging
        self.interval = interval
        self._klok = klok
        self._vorige = None
        self._tijden = {}                     # pad -> deque van momenten van verandering
        self._stop = threading.Event()
        self._thread = None

    # ---------- een controle (los te testen zonder thread) ----------
    def controleer(self):
        """Eén ronde: vergelijkt met de vorige ronde en meldt veranderingen. Geeft de lijst meldingen terug."""
        nu = self._klok()
        huidig = scan_bestanden(self.root)
        meldingen = []
        if self._vorige is not None:                  # de eerste ronde is alleen het beginpunt
            for pad, kenmerk in huidig.items():
                vroeger = self._vorige.get(pad)
                if vroeger == kenmerk:
                    continue
                tijden = self._tijden.setdefault(pad, deque(maxlen=500))
                tijden.append(nu)
                while tijden and nu - tijden[0] > MINUUT:
                    tijden.popleft()
                meldingen.append({"pad": pad, "nieuw": vroeger is None, "aantal_minuut": len(tijden)})
        self._vorige = huidig
        for melding in meldingen:
            try:
                self.op_wijziging(melding)
            except Exception:
                pass
        return meldingen

    def lijst(self):
        """Alle bestandspaden die de laatste ronde bestonden (voor de pagina)."""
        return sorted(self._vorige or scan_bestanden(self.root))

    # ---------- thread ----------
    def start(self):
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop.clear()
        self._vorige = None
        self._thread = threading.Thread(target=self._lus, name="brein_bestanden", daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        thread, self._thread = self._thread, None
        if thread is not None and thread is not threading.current_thread():
            thread.join(timeout=1.0)

    def _lus(self):
        while not self._stop.is_set():
            try:
                self.controleer()
            except Exception:
                pass
            self._stop.wait(self.interval)


# ----------------------------------------------------------------------
# Welke module hoort bij welk bestand? (gok op basis van de broncode)
# ----------------------------------------------------------------------

def _bron_van(instantie):
    try:
        pad = inspect.getsourcefile(type(instantie))
        return Path(pad) if pad else None
    except (TypeError, OSError):
        return None


def bouw_bestandskaart(bestandspaden, modules, max_eigenaars=4):
    """
    bestandspaden: lijst relatieve paden. modules: {naam: instantie}.
    Geeft {pad: [modulenamen]}, meest genoemde eerst; een leeg lijstje als geen enkele module het noemt.
    """
    teksten = {}                                  # bronbestand -> tekst (elk bestand maar 1x lezen)
    for naam, instantie in (modules or {}).items():
        bron = _bron_van(instantie)
        if bron is None:
            continue
        sleutel = str(bron)
        if sleutel not in teksten:
            try:
                teksten[sleutel] = bron.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                teksten[sleutel] = ""
    uit = {}
    for pad in bestandspaden:
        bestandsnaam = pad.rsplit("/", 1)[-1]
        scores = []
        for naam, instantie in modules.items():
            bron = _bron_van(instantie)
            tekst = teksten.get(str(bron), "") if bron is not None else ""
            n = tekst.count(bestandsnaam) if tekst else 0
            if n:
                scores.append((-n, naam))
        scores.sort()
        uit[pad] = [naam for _, naam in scores[:max_eigenaars]]
        if not uit[pad]:                          # niemand noemt de naam: eerst de vaste regels, dan de map
            vast = _vaste_eigenaar(pad, modules)
            uit[pad] = [vast] if vast else _buren_in_map(pad, modules)[:max_eigenaars]
    return uit


# Bestanden waarvan de naam in de code uit stukjes wordt opgebouwd (bv. f"interactions_{tijd}.jsonl"), dus
# nergens als geheel voorkomt. Vaste regels, door Kevin bevestigd: core/memory.py maakt de back-ups
# (data/backups/interactions_<tijd>.db en .jsonl, zie backup_data()).
VASTE_EIGENAARS = (
    (re.compile(r"(^|/)backups/"), "memory"),
)


def _vaste_eigenaar(pad, modules):
    for patroon, module in VASTE_EIGENAARS:
        if patroon.search(pad) and module in (modules or {}):
            return module
    return None


def _buren_in_map(pad, modules):
    """
    Een bestand dat in geen enkele module bij naam staat (bv. een logbestand dat een tool schrijft), hoort
    waarschijnlijk bij een module uit dezelfde map. Dat is een gok op een gok: een bestand in
    identity/personality/ gaat naar een module in identity/personality/. Staan er meer modules in die map,
    dan komt de module die de meeste woorden met de bestandsnaam deelt eerst, daarna alfabetisch.
    """
    map_van_pad = pad.rsplit("/", 1)[0] if "/" in pad else ""
    if not map_van_pad:
        return []
    stam = pad.rsplit("/", 1)[-1].rsplit(".", 1)[0].lower().split("_")
    kandidaten = []
    for naam, instantie in (modules or {}).items():
        bron = _bron_van(instantie)
        if bron is None:
            continue
        map_van_bron = bron.parent.as_posix()
        if map_van_bron == map_van_pad or map_van_bron.endswith("/" + map_van_pad):
            gedeeld = len(set(stam) & set(naam.lower().split("_")))
            kandidaten.append((-gedeeld, naam))
    kandidaten.sort()
    return [naam for _, naam in kandidaten]


# ----------------------------------------------------------------------
# Welke modules noemen elkaar? (basisvorm voor de pagina, ook als Nova nog niets deed)
# ----------------------------------------------------------------------

_bandencache = {}


def bouw_bandenkaart(modules, max_banden=800):
    """
    Geeft [[naam_a, naam_b, aantal]] voor elk paar modules waarvan de ene de andere bij naam noemt in
    zijn broncode: "emotion" tussen aanhalingstekens (bv. modules.get("emotion")) of een bestandsnaam met
    een underscore of van minstens 8 letters (bv. emotion_engine). De richting telt niet: a-b en b-a worden
    samengevoegd. Het is een GOK op basis van tekst (een naam in commentaar telt ook mee), geen meting.
    De pagina gebruikt dit als zwakke trekkracht, zodat er vanaf het begin een vorm is.
    """
    modules = dict(modules or {})
    bronnen = {}
    for naam, inst in modules.items():
        bron = _bron_van(inst)
        if bron is not None:
            bronnen[naam] = bron
    sleutel = tuple(sorted((n, str(b)) for n, b in bronnen.items()))
    if sleutel in _bandencache:
        return _bandencache[sleutel]

    teksten = {}
    for bron in set(bronnen.values()):
        try:
            teksten[bron] = bron.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            teksten[bron] = ""

    patronen = {}                                  # naam -> gecompileerd patroon
    for naam, inst in modules.items():
        stam = str(getattr(type(inst), "__module__", naam)).rsplit(".", 1)[-1]
        delen = []
        for k in {naam, stam}:
            if not k:
                continue
            if "_" in k or len(k) >= 8:
                delen.append(r"\b" + re.escape(k) + r"\b")
            else:
                delen.append(r"[\"']" + re.escape(k) + r"[\"']")
        if delen:
            patronen[naam] = re.compile("|".join(delen))

    som = {}
    for a, bron_a in bronnen.items():
        tekst = teksten.get(bron_a, "")
        if not tekst:
            continue
        for b, patroon in patronen.items():
            if b == a or bronnen.get(b) == bron_a:
                continue
            n = len(patroon.findall(tekst))
            if n:
                paar = tuple(sorted((a, b)))
                som[paar] = som.get(paar, 0) + n
    banden = [[a, b, n] for (a, b), n in sorted(som.items(), key=lambda x: -x[1])[:max_banden]]
    _bandencache.clear()
    _bandencache[sleutel] = banden
    return banden