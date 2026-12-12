# tools/woorden_importeren.py
#
# Punt 85 (a) -- eenmalig: haal kandidaat-woorden uit ALLE bestaande definities en
# voorbeeldzinnen in data/concepts.json en zet de beste in de teller van
# modules/knowledge/woord_kandidaten.py (data/woord_kandidaten.json).
#
# Waarom een eigen script met een STRENGERE test dan de gewone teller?
# Gemeten op 12 december 2026 (4442 teksten): de gewone filter geeft 921
# voorstellen, en daarvan is het merendeel ruis (werkwoordsvormen als "groeit",
# bijvoeglijke naamwoorden als "klein", functiewoorden als "zoals"). Dat is niet
# te beoordelen. Dit script houdt alleen woorden over die:
#   1. door de gewone filter van de teller komen (zelfde regels als in de chat),
#   2. in minstens 2 verschillende teksten staan,
#   3. in minstens 2 van die teksten DIRECT NA EEN LIDWOORD staan ("een dorp",
#      "het glas", "de kust") en dat in minstens de helft van hun teksten,
#   4. geen vervoegd werkwoord zijn ("groeit", "draagt", "kreeg"),
#   5. geen bijvoeglijk naamwoord zijn (een vorm op -e komt ook in de teksten voor:
#      "grote" -> "groot"),
#   6. niet op de lijst met vage woorden staan ("deel", "stuk", "manier", ...).
# 100% symbolisch (tellen en lemmatiseren met simplemma), geen ML.
#
# Eerlijk over de beperkingen:
#   - Regel 5 gooit soms een echt woord weg ("feest", "rand", "kuil"): een vorm
#     als "feeste" bestaat niet, maar simplemma kan een andere vorm op -e aan
#     hetzelfde woord koppelen. Liever een woord te weinig dan 900 te veel.
#   - Infinitieven ("bewegen") worden niet herkend; ze vallen meestal af omdat ze
#     bijna nooit direct na een lidwoord staan (regel 3).
#   - Dit script leest concepts.json maar SCHRIJFT NOOIT in concepts.json. Het
#     werkt op een tijdelijke kopie.
#
# Gebruik (vanuit de projectmap, in de container):
#   python tools/woorden_importeren.py              # alleen tonen (proefrun)
#   python tools/woorden_importeren.py --schrijf    # echt in de teller zetten
#
# Na --schrijf: typ in Nova /reboot, zodat ze het bijgewerkte bestand inlaadt, en
# typ geen teach- of example-regels tussen --schrijf en /reboot (Nova zou het
# bestand dan met haar oude stand overschrijven).
# Daarna: 'nieuwe woorden', 'neem woord N over', 'laat woord N vallen'.

import argparse
import json
import os
import re
import shutil
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

LIDWOORDEN = (
    "een", "de", "het", "zijn", "haar", "hun", "deze", "dit", "elke", "veel",
    "meer", "geen", "dat", "die",
)
_NA_LIDWOORD = re.compile(
    r"\b(?:" + "|".join(LIDWOORDEN) + r")\s+(?:\w+e\s+)?(\w+)")
_WOORD = re.compile(r"[a-zà-ÿ]+")

# Woorden die niets zeggen over WAT iets is. Zelfde idee als `vaag` in
# core/semantic.py (_auto_extract_is_a), met een paar bijgevoegd.
VAAG = {
    "situatie", "toestel", "stof", "ding", "dingen", "voorwerp", "teken", "stuk",
    "object", "zaak", "middel", "manier", "deel", "geheel", "vorm", "punt",
    "paar", "aantal", "soort", "type", "kant", "stand", "rest", "begin",
    "midden", "keer",
}

MIN_TEKSTEN = 2          # in hoeveel teksten het woord moet staan
MIN_NA_LIDWOORD = 2      # in hoeveel daarvan direct na een lidwoord
MIN_AANDEEL = 0.5        # en in welk deel van al zijn teksten


# ---------------------------------------------------------------- pure functies
def woorden_na_lidwoord(tekst):
    """De woorden die in deze tekst direct na een lidwoord (of bezitswoord) staan."""
    t = (tekst or "").lower()
    return {m.group(1) for m in _NA_LIDWOORD.finditer(t)}


def is_werkwoordsvorm(woord, lemma_functie):
    """Werkwoord, in twee gevallen:
    1. een vervoegde vorm: de woordenlijst kent een infinitief op -en of -aan, maar het
       woord zelf eindigt niet op -en ("groeit" -> "groeien", "ontstaat" -> "ontstaan");
    2. een infinitief: lang woord op -en dat de woordenlijst niet naar iets anders
       terugbrengt ("veranderen", "inademen"). Een meervoud ("borden") wordt WEL
       teruggebracht (-> "bord") en valt hier dus niet onder. Bewust vanaf 7 letters,
       zodat korte woorden als "regen" en "keuken" niet sneuvelen."""
    l = lemma_functie(woord)
    if not l:
        return False
    if l != woord and l.endswith(("en", "aan")) and not woord.endswith("en"):
        return True
    return l == woord and woord.endswith("en") and len(woord) >= 7


def bijvoeglijke_stammen(alle_woorden, lemma_functie):
    """Woorden waarvan een vorm op -e in de teksten staat ("grote" -> "groot")."""
    stammen = set()
    for w in alle_woorden:
        if w.endswith("e") and len(w) > 3:
            l = lemma_functie(w)
            if l and l != w and not l.endswith("en"):
                stammen.add(l)
    return stammen


def verzamel_teksten(concepts):
    """Alle (tekst, doelwoord) uit definities en voorbeeldzinnen van niet-afgewezen betekenissen."""
    uit = []
    for woord, concept in concepts.items():
        for sense in concept.get("senses", []):
            if sense.get("status") == "rejected":
                continue
            d = sense.get("definition")
            if d and d != "unknown":
                uit.append((d, woord))
            for e in sense.get("examples") or []:
                if e:
                    uit.append((e, woord))
    return uit


def kies(kandidaten, na_lidwoord, adjectieven, lemma_functie):
    """kandidaten: {woord: {"teksten": [...]}}. Geeft de gekozen woorden terug."""
    gekozen = {}
    for w, item in kandidaten.items():
        n = len(item["teksten"])
        if n < MIN_TEKSTEN:
            continue
        a = na_lidwoord.get(w, 0)
        if a < MIN_NA_LIDWOORD or a / n < MIN_AANDEEL:
            continue
        if w in VAAG or w in adjectieven:
            continue
        if is_werkwoordsvorm(w, lemma_functie):
            continue
        gekozen[w] = item
    return gekozen


# ---------------------------------------------------------------- hoofdwerk
def _lemma_functie():
    import simplemma

    def lemma(w):
        try:
            return simplemma.lemmatize(w, lang="nl")
        except Exception:
            return w
    return lemma


def bereken(concepts_pad):
    """Rekent alles uit op een TIJDELIJKE kopie. Geeft (gekozen, aantal_teksten, aantal_gewone_kandidaten)."""
    os.chdir(ROOT)
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))

    import core.semantic as semantic_mod
    from core.event_bus import EventBus
    import modules.knowledge.woord_kandidaten as wk

    map_ = tempfile.mkdtemp(prefix="woorden_importeren_")
    try:
        kopie = os.path.join(map_, "concepts.json")
        shutil.copy(str(concepts_pad), kopie)
        echte_klasse = semantic_mod.ConceptStore
        semantic_mod.ConceptStore = lambda: echte_klasse(kopie, os.path.join(map_, "log.jsonl"))
        try:
            bus = EventBus()
            sem = semantic_mod.SemanticConceptsModule(bus)
        finally:
            semantic_mod.ConceptStore = echte_klasse

        wk.MAX_KANDIDATEN = 10 ** 7        # in dit script mag niets wegsnoeien
        teller = wk.WoordKandidaten(bus, sem, pad=os.path.join(map_, "wk.json"))

        with open(kopie, "r", encoding="utf-8") as f:
            concepts = json.load(f)
        concepts = concepts.get("concepts", concepts)
        teksten = verzamel_teksten(concepts)

        alle_woorden = set()
        na_lidwoord = Counter()
        gezien_per_woord = {}
        for tekst, doel in teksten:
            teller.verwerk_tekst(tekst, doel)
            alle_woorden.update(_WOORD.findall(tekst.lower()))
            sleutel = tekst.lower()
            for w in woorden_na_lidwoord(tekst):
                if sleutel not in gezien_per_woord.setdefault(w, set()):
                    gezien_per_woord[w].add(sleutel)
                    na_lidwoord[w] += 1

        lemma = _lemma_functie()
        adjectieven = bijvoeglijke_stammen(alle_woorden, lemma)
        gekozen = kies(teller.data["kandidaten"], na_lidwoord, adjectieven, lemma)
        return gekozen, len(teksten), len(teller.data["kandidaten"])
    finally:
        shutil.rmtree(map_, ignore_errors=True)


def schrijf(gekozen, kandidaten_pad):
    """Voegt de gekozen woorden samen met wat er al in de teller staat (atomair)."""
    try:
        with open(kandidaten_pad, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not (isinstance(data, dict) and isinstance(data.get("kandidaten"), dict)
                and isinstance(data.get("afgewezen"), list)):
            raise ValueError
    except Exception:
        data = {"kandidaten": {}, "afgewezen": []}

    afgewezen = set(data["afgewezen"])
    nieuw = samengevoegd = overgeslagen = 0
    for w, item in gekozen.items():
        if w in afgewezen:
            overgeslagen += 1
            continue
        bestaand = data["kandidaten"].get(w)
        if bestaand is None:
            data["kandidaten"][w] = {
                "teksten": list(item["teksten"]),
                "voorbeeld": item.get("voorbeeld", ""),
                "eerste": item.get("eerste", time.time()),
            }
            nieuw += 1
        else:
            vereniging = list(dict.fromkeys(list(bestaand["teksten"]) + list(item["teksten"])))
            if len(vereniging) != len(bestaand["teksten"]):
                bestaand["teksten"] = vereniging
                samengevoegd += 1

    map_ = os.path.dirname(str(kandidaten_pad)) or "."
    os.makedirs(map_, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=map_, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(tmp, kandidaten_pad)
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
    return nieuw, samengevoegd, overgeslagen


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0] if __doc__ else "")
    p.add_argument("--schrijf", action="store_true",
                   help="echt in data/woord_kandidaten.json zetten (zonder: alleen tonen)")
    p.add_argument("--concepts", default=str(ROOT / "data" / "concepts.json"))
    p.add_argument("--kandidaten", default=None)
    args = p.parse_args(argv)

    if not os.path.exists(args.concepts):
        print(f"Ik vind {args.concepts} niet. Start dit script vanuit de projectmap.")
        return 1

    gekozen, n_teksten, n_gewoon = bereken(args.concepts)
    print(f"Teksten bekeken: {n_teksten}")
    print(f"Kandidaten met de gewone filter: {n_gewoon} (waarvan de meeste ruis)")
    print(f"Na de strengere test: {len(gekozen)} woorden")
    rij = sorted(gekozen.items(), key=lambda x: (-len(x[1]["teksten"]), x[0]))
    print("Eerste 60: " + ", ".join(f"{w} ({len(i['teksten'])}x)" for w, i in rij[:60]))

    if not args.schrijf:
        print("\nProefrun: er is niets opgeslagen. Met --schrijf zet ik ze in de teller.")
        return 0

    import modules.knowledge.woord_kandidaten as wk
    pad = args.kandidaten or str(wk.STANDAARD_PAD)
    nieuw, samen, overgeslagen = schrijf(gekozen, pad)
    print(f"\nOpgeslagen in {pad}: {nieuw} nieuw, {samen} aangevuld, "
          f"{overgeslagen} overgeslagen (eerder afgewezen).")
    print("Typ nu in Nova /reboot en daarna 'nieuwe woorden'. Typ eerst geen teach- of example-regels.")
    return 0


if __name__ == "__main__":
    sys.exit(main())