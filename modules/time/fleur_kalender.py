# modules/time/fleur_kalender.py

"""
fleur_kalender.py -- een privé-logboek van Kevin en Fleur: wat jullie doen, hoe
Fleur zich voelt, waarom iets niet doorging, met kalender, tellers, wat Nova
eruit leert en een tip.

Met Fleur's toestemming. Alles blijft lokaal in data/fleur_kalender.json
(niet op GitHub). Nova stuurt hier NOOIT uit zichzelf een bericht over en
antwoordt alleen op wat Kevin zegt; de antwoorden gaan niet naar de gsm.

WAT KEVIN KAN ZEGGEN (voorbeelden, alles begint met "fleur")

  Wat jullie doen
    fleur knuffelen ik begon                   -> datum en uur van nu worden zelf ingevuld
    fleur rug zij begon
    fleur seks samen
    fleur seks ik probeerde maar ze wilde niet -> "niet doorgegaan"
    fleur seks ze wilde niet, te moe           -> met reden
    fleur seks ze was te moe                   -> (een reden zonder "niet" telt ook als niet doorgegaan)
    fleur tetjes gisteren om 21:30             -> datum en/of uur zelf opgeven
    fleur laatste reden hoofdpijn              -> reden achteraf bij de laatste "niet doorgegaan"

  Hoe Fleur zich voelt (aparte notering, geen activiteit)
    fleur moe / fleur is boos / fleur voelt zich verdrietig
    fleur is heel moe / fleur is een beetje boos / fleur blij gisteren om 20:00

  Bekijken
    fleur kalender / fleur kalender oktober    -> de maand, per dag (activiteiten en stemming)
    fleur overzicht / fleur overzicht seks vorige maand   -> tellers en verhoudingen
    fleur inzichten                            -> wat Nova er uit leert
    fleur tip / fleur tip seks                 -> de komende dagen, op basis van het verleden
    fleur laatste / fleur laatste 10
    fleur kalender laatste ongedaan            -> de laatste notering weghalen

  Beheer
    fleur soorten / fleur soort toevoegen massage / fleur soort verwijderen massage
    fleur redenen / fleur reden toevoegen X / fleur reden verwijderen X
    fleur stemmingen / fleur stemming toevoegen X / fleur stemming verwijderen X

Een woord dat Nova nog niet kent vraagt ze eerst ("soort", "stemming", "reden",
"ja" voor de meest waarschijnlijke, "nee", of de naam van iets dat ze al kent als
het een andere naam daarvoor is).

HOE "LEERT" NOVA?
Puur tellen en vergelijken, geen ML en geen generatie:
  - woorden: een onbekend woord kan een nieuwe soort, stemming of reden worden,
    of een andere naam voor iets dat ze al kent;
  - weekdag en dagdeel waarop dingen vaak vallen;
  - wie het vaakst begint en of dat verandert;
  - hoe vaak iets niet doorging, waarom, en welke stemming er die dag genoteerd stond;
  - de gemiddelde tijd tussen twee keer;
  - het verband met Fleur's cyclusfase (uit cyclus.py), zowel voor wat jullie doen
    als voor haar stemming: komt iets in een fase vaker of minder vaak voor dan je
    op basis van het aantal dagen zou verwachten?
  - de tip: per weekdag en cyclusfase hoe vaak een poging doorging, voor de komende dagen.
Ze meldt pas iets vanaf genoeg gegevens en noemt het altijd een telling, geen
verklaring: bij weinig gegevens kan het gewoon toeval zijn. De tip zegt er
altijd bij waarop hij gebaseerd is, en dat Fleur zelf beslist.

Puur symbolisch: opslaan, tellen, procenten, vergelijken.
"""

import json
import os
import re
import threading
from datetime import date, datetime, timedelta

from modules.paths import get_project_root
from modules.time import cyclus as cyc

STANDAARD_SOORTEN = {
    "knuffelen": ["knuffel", "knuffels", "knuffeltje"],
    "poepie": ["poepje"],
    "rug": ["rugmassage", "rugje", "rugwrijven"],
    "tetjes": ["tetje"],
    "seks": [],
}
STANDAARD_REDENEN = {
    "moe": ["vermoeid", "uitgeput", "kapot"],
    "boos": ["kwaad"],
    "ziek": ["zieke"],
    "hoofdpijn": ["migraine"],
    "pijn": [],
    "stress": ["gestrest"],
    "geen zin": [],
    "ongesteld": ["maandstonden", "menstruatie"],
    "druk": ["drukte"],
    "verdrietig": ["triest"],
}
STANDAARD_STEMMINGEN = {
    "blij": ["vrolijk", "gelukkig"],
    "goed": [],
    "rustig": ["ontspannen"],
    "energiek": [],
    "moe": ["vermoeid"],
    "boos": ["kwaad"],
    "verdrietig": ["triest"],
    "gestrest": ["stress", "gespannen"],
    "prikkelbaar": ["geïrriteerd", "chagrijnig"],
    "ziek": [],
    "hoofdpijn": ["migraine"],
    "pijn": [],
    "angstig": ["bang"],
}
SOORTBOEKEN = ("soorten", "redenen", "stemmingen")
STANDAARDEN = {"soorten": STANDAARD_SOORTEN, "redenen": STANDAARD_REDENEN,
               "stemmingen": STANDAARD_STEMMINGEN}

KEVIN, FLEUR, SAMEN, ONBEKEND = "kevin", "fleur", "samen", "onbekend"
GEDAAN, NIET = "gedaan", "niet doorgegaan"
STEMMING = "stemming"

BEVESTIG_SECONDEN = 300
MIN_VOOR_INZICHT = 8          # minder noteringen = nog te weinig om iets op te merken
MIN_VOOR_CYCLUS_INZICHT = 12
MIN_STEMMING_FASE = 6
MIN_TIP = 30                  # minder pogingen = geen tip
MIN_VAK = 5                   # minder pogingen in één vakje (bv. vrijdag) = telt niet mee
TIP_DAGEN = 7
STANDAARD_LAATSTE = 5

DAGEN_KORT = ["ma", "di", "wo", "do", "vr", "za", "zo"]
DAGEN_LANG = ["maandag", "dinsdag", "woensdag", "donderdag", "vrijdag", "zaterdag", "zondag"]
MAANDEN_LANG = ["januari", "februari", "maart", "april", "mei", "juni", "juli", "augustus",
                "september", "oktober", "november", "december"]
DAGDELEN = [("nacht", 0, 6), ("ochtend", 6, 12), ("middag", 12, 18), ("avond", 18, 24)]
FASE_GROEPEN = ("tijdens de maandstonden", "voor de eisprong", "rond de eisprong", "na de eisprong")

RESERVED = {
    "kalender", "overzicht", "statistieken", "tellers", "teller", "inzichten", "inzicht", "leren",
    "soorten", "soort", "categorie", "categorieen", "categorieën", "laatste", "tip", "tips",
    "stemming", "stemmingen", "reden", "redenen",
    "is", "heeft", "wil", "wordt", "zit", "hoe", "wat", "wanneer", "welke", "waar", "wie", "kan",
    "moet", "mag", "ze", "zij", "haar", "de", "het", "een", "en", "maar", "ik", "jij", "je",
    "maandstonden", "cyclus", "melding", "vruchtbaar", "fase", "help", "ja", "nee", "die",
}
FILLER = {"maar", "en", "heb", "hebben", "had", "hadden", "gedaan", "net", "ook", "dan"}
VERBINDERS = {"omdat", "want", "wegens", "vanwege", "door", "te", "was", "had", "is", "heeft",
              "zich", "voelde", "voelt", "last", "van", "ze", "zij", "die", "ik", "dat", "het", "zo"}
STEMMING_INTRO = {"is", "was", "voelt", "voelde", "zich", "weer", "nog", "ook", "een", "gewoon", "wat"}
STERKTE = {"beetje": 1, "licht": 1, "erg": 3, "heel": 3, "zeer": 3, "super": 3, "enorm": 3,
           "ontzettend": 3, "extreem": 3}
STERKTE_TEKST = {1: "een beetje ", 2: "", 3: "heel "}

_BEGIN_WERKWOORD = (r"(?:begon|begonnen|startte|gestart|probeerde|geprobeerd|stelde voor|"
                    r"nam het initiatief)")
_WIE = r"(?P<wie>ik|zij|ze|fleur|die)"
_BEGIN_A = re.compile(rf"\b{_WIE}\s+(?:heb\s+|heeft\s+|had\s+|was\s+)?{_BEGIN_WERKWOORD}\b")
_BEGIN_B = re.compile(rf"\b{_BEGIN_WERKWOORD}\s+{_WIE}\b")
_GEVRAAGD = re.compile(r"\b(?:(?P<wie>ik|zij|ze|fleur|die)\s+(?:heb\s+|heeft\s+)?)?"
                       r"(?:gevraagd|vroeg erom|vroeg het|vroeg)\b")
_SAMEN = re.compile(r"\b(?:samen|allebei|beiden|wederzijds)\b")
_NIET_A = re.compile(
    r"\b(?:(?P<wie>ik|zij|ze|fleur|die)\s+)?(?:wilde|wou|wil)\s+"
    r"(?:(?P<wie2>ik|zij|ze|fleur|die)\s+)?(?:het\s+|dat\s+)?niet\b")
_NIET_B = re.compile(r"\b(?:niet doorgegaan|ging niet door|geweigerd|mislukt|niet gedaan)\b")
_WILDE = re.compile(r"\b(?:(?P<wie>ik|zij|ze|fleur|die)\s+)?(?:wilde|wou|wil)\b(?:\s+(?P<wie2>ik|zij|ze|die))?")
_TIJD = re.compile(r"\b(?:om|rond|omstreeks)\s+(\d{1,2})(?:\s*[:.hu]\s*(\d{2}))?(?:\s*uur\b|\s*u\b|\s*h\b)?")
_TIJD_LOS = re.compile(r"\b(\d{1,2}):(\d{2})\b")
_DATUM_WEG = re.compile(
    r"\b(?:op\s+|sinds\s+)?(?:eergisteren|gisteren|vandaag|daarnet|zonet|"
    r"(?:\d{1,3}|een|twee|drie|vier|vijf|zes|zeven|acht|negen|tien)\s+dagen?\s+geleden|"
    r"\d{1,2}\s*[/\-.]\s*\d{1,2}(?:\s*[/\-.]\s*\d{2,4})?|"
    r"\d{1,2}\s*(?:ste|de|e)?\s+(?:" + "|".join(sorted(cyc.MAANDEN, key=len, reverse=True)) + r")(?:\s+\d{4})?)\b")


# ======================================================================
# Pure hulpfuncties
# ======================================================================

def wie_label(wie):
    return {KEVIN: "jij", FLEUR: "Fleur", SAMEN: "jullie samen"}.get(wie, "")


def wie_van(woord):
    """'ik' -> Kevin, ze/zij/die/fleur -> Fleur, anders None."""
    if woord == "ik":
        return KEVIN
    return FLEUR if woord else None


def procent(deel, totaal):
    return round(100 * deel / totaal) if totaal else 0


def dagdeel(uur):
    for naam, van, tot in DAGDELEN:
        if van <= uur < tot:
            return naam
    return "nacht"


def lees_tijd(t):
    """Haalt een uur uit een zin ('om 21:30', 'om 9u', '21:30'). -> ((uur, min) | None, rest)."""
    for patroon in (_TIJD, _TIJD_LOS):
        m = patroon.search(t)
        if not m:
            continue
        uur = int(m.group(1))
        minuut = int(m.group(2)) if m.group(2) else 0
        if 0 <= uur <= 23 and 0 <= minuut <= 59:
            return (uur, minuut), (t[:m.start()] + " " + t[m.end():])
    return None, t


def lees_periode(spec, nu):
    """
    'deze maand' / 'vorige maand' / 'oktober' / 'oktober 2025' / 'dit jaar' / 'alles' ->
    (van, tot_exclusief, label, rest). Niets herkend = (None, None, 'alles', spec).
    """
    t = f" {spec.strip().lower()} "
    vandaag = nu.date()

    def maand(jaar, m):
        van = date(jaar, m, 1)
        tot = date(jaar + (m == 12), m % 12 + 1, 1)
        return van, tot, f"{MAANDEN_LANG[m - 1]} {jaar}"

    if " deze maand " in t:
        return (*maand(vandaag.year, vandaag.month), t.replace(" deze maand ", " ").strip())
    if " vorige maand " in t:
        j, m = (vandaag.year, vandaag.month - 1) if vandaag.month > 1 else (vandaag.year - 1, 12)
        return (*maand(j, m), t.replace(" vorige maand ", " ").strip())
    if " dit jaar " in t:
        return (date(vandaag.year, 1, 1), date(vandaag.year + 1, 1, 1), str(vandaag.year),
                t.replace(" dit jaar ", " ").strip())
    if " alles " in t:
        return None, None, "alles", t.replace(" alles ", " ").strip()
    for naam in sorted(cyc.MAANDEN, key=len, reverse=True):
        m = re.search(rf"\b{naam}\b(?:\s+(\d{{4}}))?", t)
        if m and len(naam) > 2:
            nr = cyc.MAANDEN[naam]
            if m.group(1):
                jaar = int(m.group(1))
            else:
                jaar = vandaag.year if nr <= vandaag.month else vandaag.year - 1
            rest = (t[:m.start()] + " " + t[m.end():]).strip()
            return (*maand(jaar, nr), rest)
    return None, None, "alles", t.strip()


def mediaan(getallen):
    g = sorted(getallen)
    midden = len(g) // 2
    return g[midden] if len(g) % 2 else (g[midden - 1] + g[midden]) / 2


# ======================================================================
# De module
# ======================================================================

class FleurKalender:
    def __init__(self, event_bus, pad=None, klok=None):
        self.event_bus = event_bus
        self.klok = klok or cyc.nu_lokaal
        self.pad = pad or (get_project_root(__file__) / "data" / "fleur_kalender.json")
        self.lock = threading.RLock()
        self.wachtend = None     # openstaande bevestigingsvraag
        self.status = self._laad()

    # ------------------------------------------------------------------
    # opslag
    # ------------------------------------------------------------------
    @staticmethod
    def _leeg():
        basis = {boek: {k: list(v) for k, v in STANDAARDEN[boek].items()} for boek in SOORTBOEKEN}
        basis["items"] = []
        return basis

    def _laad(self):
        basis = self._leeg()
        try:
            with open(self.pad, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                for boek in SOORTBOEKEN:
                    if isinstance(data.get(boek), dict) and data[boek]:
                        basis[boek] = {str(k): [str(a) for a in v if isinstance(a, str)]
                                       for k, v in data[boek].items() if isinstance(v, list)}
                for boek in SOORTBOEKEN:       # nieuwe standaard-bijnamen aanvullen bij oude opslag
                    for naam, bijnamen in STANDAARDEN[boek].items():
                        huidig = basis[boek].get(naam)
                        if huidig is not None:
                            huidig.extend(b for b in bijnamen
                                          if b not in huidig and self.zoek_in(basis[boek], b) is None)
                if isinstance(data.get("items"), list):
                    basis["items"] = [i for i in data["items"] if self._geldig(i)]
        except FileNotFoundError:
            pass
        except Exception as e:
            print(f"[FLEUR_KALENDER] Kon {self.pad} niet lezen, ik begin leeg: {e}")
        return basis

    @staticmethod
    def _geldig(i):
        if not isinstance(i, dict) or not i.get("datum"):
            return False
        return bool(i.get("stemming")) if i.get("type") == STEMMING else bool(i.get("soort"))

    def _bewaar(self):
        """Atomisch schrijven: eerst een tijdelijk bestand, dan vervangen."""
        try:
            os.makedirs(os.path.dirname(self.pad), exist_ok=True)
            tmp = f"{self.pad}.tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.status, f, ensure_ascii=False, indent=2)
            os.replace(tmp, self.pad)
        except Exception as e:
            print(f"[FLEUR_KALENDER] Opslaan mislukt: {e}")

    # ------------------------------------------------------------------
    # woordenboeken: soorten, redenen, stemmingen
    # ------------------------------------------------------------------
    @staticmethod
    def zoek_in(woordenboek, woord):
        for naam, bijnamen in woordenboek.items():
            if woord == naam or woord in bijnamen:
                return naam
        return None

    def zoek(self, boek, woord):
        """Het woord (of een bijnaam) -> de echte naam in dat boek, of None."""
        woord = woord.strip().lower()
        for naam, bijnamen in self.status[boek].items():
            if woord == naam or woord in bijnamen:
                return naam
        return None

    def soort_van(self, woord):
        return self.zoek("soorten", woord)

    def voeg_toe(self, boek, woord):
        woord = woord.strip().lower()
        label = {"soorten": "soort", "redenen": "reden", "stemmingen": "stemming"}[boek]
        if self.zoek(boek, woord):
            return f"'{woord}' ken ik al als {label}."
        self.status[boek][woord] = []
        self._bewaar()
        return f"Nieuwe {label} toegevoegd: {woord}."

    def voeg_bijnaam_toe(self, boek, woord, naam):
        woord = woord.strip().lower()
        if woord not in self.status[boek][naam]:
            self.status[boek][naam].append(woord)
            self._bewaar()

    def verwijder(self, boek, woord):
        label = {"soorten": "soort", "redenen": "reden", "stemmingen": "stemming"}[boek]
        naam = self.zoek(boek, woord)
        if naam is None:
            return f"'{woord}' ken ik niet als {label}."
        del self.status[boek][naam]
        self._bewaar()
        return f"{label.capitalize()} '{naam}' verwijderd. De oude noteringen blijven bewaard."

    def tekst_boek(self, boek):
        titel = {"soorten": "Soorten die ik ken", "redenen": "Redenen die ik ken",
                 "stemmingen": "Stemmingen die ik ken"}[boek]
        regels = [f"  {n}" + (f" (ook: {', '.join(b)})" if b else "") for n, b in self.status[boek].items()]
        return f"{titel}:\n" + "\n".join(regels)

    # ------------------------------------------------------------------
    # noteringen
    # ------------------------------------------------------------------
    def items(self):
        """Alleen de activiteiten (niet de stemmingen), op datum en uur."""
        return sorted((i for i in self.status["items"] if i.get("type") != STEMMING),
                      key=lambda i: (i["datum"], i.get("tijd") or "00:00"))

    def stemmingen(self):
        return sorted((i for i in self.status["items"] if i.get("type") == STEMMING),
                      key=lambda i: (i["datum"], i.get("tijd") or "00:00"))

    @staticmethod
    def _datum(i):
        return date.fromisoformat(i["datum"])

    def _wanneer(self, regel):
        return cyc.datum_kort(self._datum(regel)) + (f" om {regel['tijd']}" if regel.get("tijd") else "")

    def noteer(self, regel):
        with self.lock:
            self.status["items"].append(regel)
            self._bewaar()
        if regel.get("type") == STEMMING:
            return self._tekst_stemming_genoteerd(regel)
        return self._tekst_genoteerd(regel)

    def _tekst_genoteerd(self, regel):
        d = self._datum(regel)
        wanneer = self._wanneer(regel)
        soort = regel["soort"]
        acts = [i for i in self.status["items"] if i.get("type") != STEMMING]
        if regel["afloop"] == NIET:
            wie = []
            if regel["begon"] in (KEVIN, FLEUR):
                wie.append(f"{wie_label(regel['begon'])} probeerde")
            if regel.get("wilde_niet") in (KEVIN, FLEUR):
                wie.append(f"{wie_label(regel['wilde_niet'])} wilde niet")
            extra = f" ({', '.join(wie)})" if wie else ""
            reden = f", reden: {', '.join(regel['redenen'])}" if regel.get("redenen") else ""
            tel = sum(1 for i in acts if i["soort"] == soort and i["afloop"] == NIET
                      and i["datum"][:7] == regel["datum"][:7])
            return (f"Genoteerd: {soort} niet doorgegaan{extra}{reden}, {wanneer}. "
                    f"Niet doorgegaan: {tel}x in {MAANDEN_LANG[d.month - 1]}.")
        wie = ""
        if regel["begon"] == KEVIN:
            wie = ", jij begon"
        elif regel["begon"] == FLEUR:
            wie = ", Fleur begon"
        elif regel["begon"] == SAMEN:
            wie = ", jullie samen"
        deze_maand = sum(1 for i in acts if i["soort"] == soort and i["afloop"] == GEDAAN
                         and i["datum"][:7] == regel["datum"][:7])
        totaal = sum(1 for i in acts if i["soort"] == soort and i["afloop"] == GEDAAN)
        return (f"Genoteerd: {soort}, {wanneer}{wie}. "
                f"{soort.capitalize()}: {deze_maand}x in {MAANDEN_LANG[d.month - 1]}, {totaal}x in totaal.")

    def _tekst_stemming_genoteerd(self, regel):
        d = self._datum(regel)
        naam = regel["stemming"]
        sts = [i for i in self.status["items"] if i.get("type") == STEMMING and i["stemming"] == naam]
        deze_maand = sum(1 for i in sts if i["datum"][:7] == regel["datum"][:7])
        return (f"Genoteerd: stemming van Fleur: {STERKTE_TEKST.get(regel.get('sterkte', 2), '')}{naam}, "
                f"{self._wanneer(regel)}. {naam.capitalize()}: {deze_maand}x in "
                f"{MAANDEN_LANG[d.month - 1]}, {len(sts)}x in totaal.")

    def laatste_ongedaan(self):
        with self.lock:
            if not self.status["items"]:
                return "Er is niets om ongedaan te maken."
            weg = self.status["items"].pop()
            self._bewaar()
        naam = weg["stemming"] if weg.get("type") == STEMMING else weg["soort"]
        soort = "stemming " if weg.get("type") == STEMMING else ""
        return f"Verwijderd: {soort}{naam} van {cyc.datum_kort(self._datum(weg))}."

    def reden_bij_laatste(self, woord):
        """Zet een reden achteraf bij de laatst genoteerde 'niet doorgegaan'."""
        reden = self.zoek("redenen", woord)
        if reden is None:
            return (f"'{woord}' ken ik nog niet als reden. Voeg hem eerst toe met "
                    f"'fleur reden toevoegen {woord}'.")
        with self.lock:
            kandidaten = [i for i in self.status["items"]
                          if i.get("type") != STEMMING and i["afloop"] == NIET]
            if not kandidaten:
                return "Er staat nog geen 'niet doorgegaan' genoteerd."
            laatste = kandidaten[-1]
            redenen = laatste.setdefault("redenen", [])
            if reden not in redenen:
                redenen.append(reden)
            self._bewaar()
        return (f"Reden '{reden}' gezet bij {laatste['soort']} niet doorgegaan van "
                f"{cyc.datum_kort(self._datum(laatste))}.")

    # ------------------------------------------------------------------
    # een zin lezen
    # ------------------------------------------------------------------
    def _haal_redenen(self, t):
        """Zoekt bekende redenen in de tekst. -> (lijst redenen in volgorde van de zin, tekst zonder die woorden)."""
        gevonden = []
        namen = []
        for naam, bijnamen in self.status["redenen"].items():
            namen.extend((n, naam) for n in [naam] + list(bijnamen))
        for woord, naam in sorted(namen, key=lambda x: -len(x[0])):
            patroon = re.compile(rf"(?<!\w){re.escape(woord)}(?!\w)")
            m = patroon.search(t)
            if m:
                if naam not in [g[1] for g in gevonden]:
                    gevonden.append((m.start(), naam))
                t = patroon.sub(" ", t)
        return [naam for _, naam in sorted(gevonden)], t

    def _strip_datum_tijd(self, t, nu):
        """-> (tekst, datum | None, (uur, min) | None, heeft_datumvorm)."""
        tijd, t = lees_tijd(t)
        vorm = bool(_DATUM_WEG.search(t))
        datum = cyc.lees_datum(t, nu.date()) if vorm else None
        return _DATUM_WEG.sub(" ", t), datum, tijd, vorm

    def parse_log(self, rest, nu):
        """
        Leest 'seks ik probeerde maar ze wilde niet, te moe gisteren om 21:30' (zonder het voorste
        'fleur'). -> dict(...) of None als dit geen logzin is.
        """
        t = rest
        afloop, wilde_niet = GEDAAN, None

        m = _NIET_A.search(t)
        if m:
            afloop = NIET
            wilde_niet = wie_van(m.group("wie") or m.group("wie2"))
            t = t[:m.start()] + " " + t[m.end():]
        m = _NIET_B.search(t)
        if m:
            afloop = NIET
            t = t[:m.start()] + " " + t[m.end():]

        begon = ONBEKEND
        for patroon in (_BEGIN_A, _BEGIN_B):
            m = patroon.search(t)
            if m:
                begon = wie_van(m.group("wie"))
                t = t[:m.start()] + " " + t[m.end():]
                break
        else:
            m = _SAMEN.search(t)
            if m:
                begon = SAMEN
                t = t[:m.start()] + " " + t[m.end():]
            else:
                m = _GEVRAAGD.search(t)
                if m:                        # "rugje gevraagd en gedaan": zij vroeg erom
                    begon = wie_van(m.group("wie")) or FLEUR
                    t = t[:m.start()] + " " + t[m.end():]

        t, datum, tijd, vorm = self._strip_datum_tijd(t, nu)

        redenen, t = self._haal_redenen(t)
        if redenen:
            afloop = NIET                       # een reden betekent: het is niet doorgegaan
            m = _WILDE.search(t)
            if m:
                wilde_niet = wilde_niet or wie_van(m.group("wie") or m.group("wie2"))
                t = t[:m.start()] + " " + t[m.end():]

        woorden = [w for w in re.split(r"[\s,]+", t) if w and w not in FILLER]
        if afloop == NIET:
            woorden = [w for w in woorden if w not in VERBINDERS]

        reden_kandidaat = None
        if afloop == NIET and len(woorden) == 2:
            bekend = [w for w in woorden if self.soort_van(w)]
            if len(bekend) == 1:
                reden_kandidaat = [w for w in woorden if w != bekend[0]][0]
                woorden = bekend
        if len(woorden) != 1:
            return None

        if afloop == NIET and wilde_niet is None and begon in (KEVIN, FLEUR):
            wilde_niet = FLEUR if begon == KEVIN else KEVIN

        return {"woord": woorden[0], "begon": begon, "afloop": afloop, "wilde_niet": wilde_niet,
                "redenen": redenen, "reden_kandidaat": reden_kandidaat,
                "datum": datum, "tijd": tijd, "datumvorm": vorm}

    def parse_stemming(self, rest, nu):
        """
        Leest 'is heel moe gisteren om 20:00', 'blij', 'voelt zich verdrietig'.
        -> dict(woord, sterkte, datum, tijd, datumvorm, intro) of None.
        """
        t, datum, tijd, vorm = self._strip_datum_tijd(rest, nu)
        woorden = [w for w in re.split(r"[\s,]+", t) if w]
        sterkte = 2
        intro = False
        over = []
        for w in woorden:
            if w in STERKTE:
                sterkte = STERKTE[w]
            elif w in STEMMING_INTRO:
                intro = intro or w in ("is", "was", "voelt", "voelde", "zich")
            else:
                over.append(w)
        if len(over) != 1:
            return None
        return {"woord": over[0], "sterkte": sterkte, "datum": datum, "tijd": tijd,
                "datumvorm": vorm, "intro": intro}

    def herkent_logzin(self, tekst):
        """Voor cyclus.py: is dit een zin over wat jullie doen (met een bekende soort)?"""
        if not isinstance(tekst, str):
            return False
        t = " ".join(tekst.lower().strip().split()).rstrip("?!. ").strip()
        if not re.match(r"^fleur\b", t):
            return False
        try:
            p = self.parse_log(t[5:].strip(), self.klok())
        except Exception:
            return False
        return bool(p and self.soort_van(p["woord"]))

    def _tijdstip(self, p, nu):
        datum = p["datum"] or nu.date()
        if p["tijd"] is not None:
            tijd = f"{p['tijd'][0]:02d}:{p['tijd'][1]:02d}"
        elif p["datum"] is None:
            tijd = nu.strftime("%H:%M")     # geen datum en geen uur genoemd: nu
        else:
            tijd = None                     # wel een datum, geen uur: uur blijft leeg
        return datum.isoformat(), tijd

    def _regel_activiteit(self, soort, p, nu, redenen=None):
        datum, tijd = self._tijdstip(p, nu)
        regel = {"datum": datum, "tijd": tijd, "soort": soort, "begon": p["begon"],
                 "afloop": p["afloop"], "wilde_niet": p["wilde_niet"]}
        lijst = list(redenen if redenen is not None else p["redenen"])
        if lijst:
            regel["redenen"] = lijst       # alleen opslaan als er echt een reden is
        return regel

    def _regel_stemming(self, stemming, p, nu):
        datum, tijd = self._tijdstip(p, nu)
        return {"type": STEMMING, "datum": datum, "tijd": tijd, "stemming": stemming,
                "sterkte": p["sterkte"]}

    # ------------------------------------------------------------------
    # binnenkomend bericht
    # ------------------------------------------------------------------

    def _toon_pijl(self):
        """De router geeft hier een functie mee die de blauwe pijl toont; zo komt
        hij vóór het antwoord. Zonder router (tests) gebeurt er niets."""
        pijl = getattr(self, "pijl", None)
        if pijl:
            try:
                pijl()
            except Exception:
                pass
                
    def verwerk_zin(self, tekst):
        if not isinstance(tekst, str):
            return False
        t = " ".join(tekst.lower().strip().split())
        vraagteken = t.endswith("?")
        t = t.rstrip("?!. ").strip()
        if not t:
            return False

        antwoord = self._antwoord_op_vraag(t)
        if antwoord is None:
            antwoord = self._lees(t, vraagteken)
        if antwoord is None:
            return False
        self._toon_pijl()
        self.event_bus.publish("chat_response", {"text": antwoord, "instant": True})
        return True

    # --- antwoord op onze eigen vraag -----------------------------------
    def _vraag_stellen(self, woord, opties, standaard):
        """opties: {'soort': regel-of-None, 'stemming': ..., 'reden': ...}; niet-None = mogelijk."""
        self.wachtend = {"woord": woord, "opties": opties, "standaard": standaard,
                         "tijdstip": self.klok()}
        mogelijk = [k for k, v in opties.items() if v is not None]
        keuzes = " / ".join(f"'{k}'" for k in mogelijk)
        namen = []
        for k in mogelijk:
            boek = {"soort": "soorten", "stemming": "stemmingen", "reden": "redenen"}[k]
            namen.append(f"{k}: {', '.join(self.status[boek])}")
        return (f"'{woord}' ken ik nog niet. Is het een {keuzes}? Zeg {keuzes}, 'ja' ({standaard}), "
                f"'nee', of de naam van iets dat ik al ken als het een andere naam daarvoor is "
                f"({'; '.join(namen)}).")

    def _bevestig(self, keuze):
        """Voert de gekozen optie uit: woord toevoegen en de notering bewaren."""
        w = self.wachtend
        self.wachtend = None
        boek = {"soort": "soorten", "stemming": "stemmingen", "reden": "redenen"}[keuze]
        regel = w["opties"][keuze]
        tekst = self.voeg_toe(boek, w["woord"])
        return f"{tekst} {self._noteer_na_keuze(keuze, w['woord'], regel)}"

    def _noteer_na_keuze(self, keuze, naam, regel):
        regel = dict(regel)
        if keuze == "soort":
            regel["soort"] = naam
        elif keuze == "stemming":
            regel["stemming"] = naam
        else:
            regel["redenen"] = list(regel.get("redenen", [])) + [naam]
        return self.noteer(regel)

    def _antwoord_op_vraag(self, t):
        w = self.wachtend
        if w is None:
            return None
        if (self.klok() - w["tijdstip"]).total_seconds() > BEVESTIG_SECONDEN:
            self.wachtend = None
            return None
        mogelijk = [k for k, v in w["opties"].items() if v is not None]
        if t in ("ja", "jep", "jawel", "yes", "ok", "oke", "oké", "ja graag", "doe maar"):
            return self._bevestig(w["standaard"])
        if t in mogelijk:
            return self._bevestig(t)
        if t in ("nee", "neen", "nope", "nee hoor", "niet doen"):
            self.wachtend = None
            return "Oké, niets toegevoegd en niets genoteerd."
        for keuze in [w["standaard"]] + [k for k in mogelijk if k != w["standaard"]]:
            boek = {"soort": "soorten", "stemming": "stemmingen", "reden": "redenen"}[keuze]
            naam = self.zoek(boek, t)
            if naam:
                self.wachtend = None
                self.voeg_bijnaam_toe(boek, w["woord"], naam)
                regel = w["opties"][keuze]
                return (f"Onthouden: '{w['woord']}' is een andere naam voor {naam}. "
                        f"{self._noteer_na_keuze(keuze, naam, regel) if keuze != 'reden' else self._noteer_reden_bijnaam(regel, naam)}")
        self.wachtend = None      # iets anders gezegd: de vraag vervalt, een losse "ja" later doet niets
        return None

    def _noteer_reden_bijnaam(self, regel, naam):
        regel = dict(regel)
        regel["redenen"] = list(regel.get("redenen", [])) + [naam]
        return self.noteer(regel)

    # --- commando's en logzinnen ----------------------------------------
    def _lees(self, t, vraagteken):
        if not re.match(r"^fleur\b", t):
            return None
        rest = t[5:].strip()
        if not rest:
            return None
        nu = self.klok()

        if re.fullmatch(r"kalender laatste (?:ongedaan|weg|verwijderen)", rest):
            return self.laatste_ongedaan()
        m = re.fullmatch(r"kalender(?:\s+(.+))?", rest)
        if m:
            van, tot, label, _ = lees_periode(m.group(1) or "deze maand", nu)
            if van is None:
                van, tot, label, _ = lees_periode("deze maand", nu)
            return self.tekst_kalender(van, tot, label)
        m = re.fullmatch(r"(?:overzicht|statistieken|tellers?)(?:\s+(.+))?", rest)
        if m:
            return self._overzicht_uit_spec(m.group(1) or "", nu)
        if re.fullmatch(r"(?:inzichten?|leren)", rest):
            return self.tekst_inzichten(nu)
        m = re.fullmatch(r"tips?(?:\s+([a-zà-ÿ ]+))?", rest)
        if m:
            soort = self.soort_van(m.group(1)) if m.group(1) else None
            if m.group(1) and soort is None:
                return f"'{m.group(1)}' ken ik niet als soort. Probeer 'fleur soorten'."
            return self.tekst_tip(nu, soort)
        m = re.fullmatch(r"laatste(?:\s+(\d{1,2}))?", rest)
        if m:
            return self.tekst_laatste(int(m.group(1) or STANDAARD_LAATSTE))
        m = re.fullmatch(r"laatste reden\s+([a-zà-ÿ ]{2,30})", rest)
        if m:
            return self.reden_bij_laatste(m.group(1).strip())

        for boek, woorden in (("soorten", r"(?:soorten|categorie[eë]n)"), ("redenen", r"redenen"),
                              ("stemmingen", r"stemmingen")):
            if re.fullmatch(woorden, rest):
                return self.tekst_boek(boek)
        for boek, naam in (("soorten", r"(?:soort|categorie)"), ("redenen", r"reden"),
                           ("stemmingen", r"stemming")):
            m = re.fullmatch(rf"{naam}\s+toevoegen\s+([a-zà-ÿ ]{{2,30}})", rest)
            if m:
                return self.voeg_toe(boek, m.group(1))
            m = re.fullmatch(rf"{naam}\s+(?:verwijderen|weg)\s+([a-zà-ÿ ]{{2,30}})", rest)
            if m:
                return self.verwijder(boek, m.group(1))

        if vraagteken:
            return None

        # eerst: gaat het over hoe Fleur zich voelt?
        s = self.parse_stemming(rest, nu)
        if s is not None and not self.soort_van(s["woord"]):
            antwoord = self._lees_stemming(s, nu)
            if antwoord is not None:
                return antwoord

        p = self.parse_log(rest, nu)
        if p is None:
            return None

        if p["datumvorm"] and p["datum"] is None:
            # het ziet eruit als een datum, maar het is geen leesbare (of een toekomstige)
            if self.soort_van(p["woord"]):
                return ("Die datum kon ik niet lezen of hij ligt in de toekomst. "
                        "Probeer bijvoorbeeld '12 november', '12/11' of 'gisteren'.")
            return None

        soort = self.soort_van(p["woord"])
        if soort:
            if p["reden_kandidaat"]:
                kandidaat = p["reden_kandidaat"]
                if kandidaat in RESERVED or len(kandidaat) < 3 or not re.fullmatch(r"[a-zà-ÿ]+", kandidaat):
                    return None
                regel = self._regel_activiteit(soort, p, nu)
                return self._vraag_stellen(kandidaat, {"soort": None, "stemming": None, "reden": regel},
                                           "reden")
            return self.noteer(self._regel_activiteit(soort, p, nu))

        woord = p["woord"]
        if woord in RESERVED or len(woord) < 3 or not re.fullmatch(r"[a-zà-ÿ]+", woord):
            return None
        regel = self._regel_activiteit(woord, p, nu)
        opties = {"soort": regel, "stemming": None, "reden": None}
        if p["begon"] == ONBEKEND and p["afloop"] == GEDAAN:
            stem = dict(p, sterkte=2)
            opties["stemming"] = self._regel_stemming(woord, stem, nu)
        return self._vraag_stellen(woord, opties, "soort")

    def _lees_stemming(self, s, nu):
        if s["datumvorm"] and s["datum"] is None:
            return ("Die datum kon ik niet lezen of hij ligt in de toekomst. "
                    "Probeer bijvoorbeeld '12 november', '12/11' of 'gisteren'.")
        stemming = self.zoek("stemmingen", s["woord"])
        if stemming:
            return self.noteer(self._regel_stemming(stemming, s, nu))
        woord = s["woord"]
        if not s["intro"] or woord in RESERVED or len(woord) < 3 or not re.fullmatch(r"[a-zà-ÿ]+", woord):
            return None
        regel = self._regel_stemming(woord, s, nu)
        return self._vraag_stellen(woord, {"soort": None, "stemming": regel, "reden": None}, "stemming")

    # ------------------------------------------------------------------
    # kalender, laatste, overzicht
    # ------------------------------------------------------------------
    @staticmethod
    def _in_bereik(lijst, van, tot, datum_van):
        return [i for i in lijst if (van is None or datum_van(i) >= van) and (tot is None or datum_van(i) < tot)]

    def _in_periode(self, van, tot):
        return self._in_bereik(self.items(), van, tot, self._datum)

    def _stemmingen_in_periode(self, van, tot):
        return self._in_bereik(self.stemmingen(), van, tot, self._datum)

    @staticmethod
    def _kort(i):
        tekst = (f"{i['tijd']} " if i.get("tijd") else "") + i["soort"]
        if i["afloop"] == NIET:
            tekst += " niet doorgegaan"
            wie = []
            if i["begon"] in (KEVIN, FLEUR):
                wie.append(f"{wie_label(i['begon'])} probeerde")
            if i.get("wilde_niet") in (KEVIN, FLEUR):
                wie.append(f"{wie_label(i['wilde_niet'])} wilde niet")
            if i.get("redenen"):
                wie.append(f"reden: {', '.join(i['redenen'])}")
            if wie:
                tekst += f" ({', '.join(wie)})"
        elif i["begon"] in (KEVIN, FLEUR):
            tekst += f" ({wie_label(i['begon'])} begon)"
        elif i["begon"] == SAMEN:
            tekst += " (samen)"
        return tekst

    @staticmethod
    def _kort_stemming(i):
        return ((f"{i['tijd']} " if i.get("tijd") else "") +
                f"Fleur: {STERKTE_TEKST.get(i.get('sterkte', 2), '')}{i['stemming']}")

    def tekst_kalender(self, van, tot, label):
        items = self._in_periode(van, tot)
        stemmingen = self._stemmingen_in_periode(van, tot)
        if not items and not stemmingen:
            return f"Fleur-kalender {label}: er staat niets genoteerd."
        regels = [f"📅 Fleur-kalender {label}"]
        per_dag = {}
        for i in items:
            per_dag.setdefault(i["datum"], []).append((i.get("tijd") or "00:00", self._kort(i)))
        for i in stemmingen:
            per_dag.setdefault(i["datum"], []).append((i.get("tijd") or "00:00", self._kort_stemming(i)))
        for dag in sorted(per_dag):
            d = date.fromisoformat(dag)
            tekst = " · ".join(t for _, t in sorted(per_dag[dag], key=lambda x: x[0]))
            regels.append(f"  {DAGEN_KORT[d.weekday()]} {d.day:>2}  {tekst}")
        gedaan = [i for i in items if i["afloop"] == GEDAAN]
        niet = len(items) - len(gedaan)
        if items:
            regels.append(f"Totaal: {len(gedaan)}x gedaan" + (f", {niet}x niet doorgegaan." if niet else "."))
        per_soort = {}
        for i in gedaan:
            per_soort[i["soort"]] = per_soort.get(i["soort"], 0) + 1
        if per_soort:
            regels.append("Per soort: " + ", ".join(f"{s} {n}x" for s, n in sorted(per_soort.items(), key=lambda x: -x[1])))
        if stemmingen:
            regels.append("Stemming Fleur: " + self._telling([i["stemming"] for i in stemmingen]))
        return "\n".join(regels)

    @staticmethod
    def _telling(woorden):
        tel = {}
        for w in woorden:
            tel[w] = tel.get(w, 0) + 1
        return ", ".join(f"{w} {n}x" for w, n in sorted(tel.items(), key=lambda x: (-x[1], x[0])))

    def tekst_laatste(self, aantal):
        alles = sorted(self.status["items"], key=lambda i: (i["datum"], i.get("tijd") or "00:00"))
        items = alles[-max(1, min(aantal, 30)):]
        if not items:
            return "Er staat nog niets genoteerd."
        regels = [f"Laatste {len(items)} noteringen:"]
        for i in reversed(items):
            tekst = self._kort_stemming(i) if i.get("type") == STEMMING else self._kort(i)
            regels.append(f"  {cyc.datum_kort(self._datum(i))}  {tekst}")
        return "\n".join(regels)

    def _overzicht_uit_spec(self, spec, nu):
        van, tot, label, rest = lees_periode(spec, nu)
        soort = None
        for woord in rest.split():
            soort = self.soort_van(woord) or soort
        return self.tekst_overzicht(van, tot, label, soort)

    def tekst_overzicht(self, van=None, tot=None, label="alles", soort=None):
        items = self._in_periode(van, tot)
        if soort:
            items = [i for i in items if i["soort"] == soort]
        stemmingen = [] if soort else self._stemmingen_in_periode(van, tot)
        titel = f"📊 Overzicht Fleur ({label}{', ' + soort if soort else ''})"
        if not items and not stemmingen:
            return f"{titel}: er staat niets genoteerd."
        regels = [titel]
        if items:
            eerste, laatste = self._datum(items[0]), self._datum(items[-1])
            regels.append(f"  {len(items)} noteringen tussen {cyc.datum_kort(eerste)} en {cyc.datum_kort(laatste)}.")
            soorten = sorted({i["soort"] for i in items},
                             key=lambda s: -sum(1 for i in items if i["soort"] == s))
            for s in soorten:
                regels.append("  " + self._regel_voor_soort(s, [i for i in items if i["soort"] == s]))
            if len(soorten) > 1:
                regels.append("  Totaal: " + self._regel_voor_soort(None, items))
            redenen = [r for i in items if i["afloop"] == NIET for r in i.get("redenen", [])]
            if redenen:
                regels.append("  Redenen bij niet doorgegaan: " + self._telling(redenen) + ".")
        if stemmingen:
            dagen = len({i["datum"] for i in stemmingen})
            regels.append(f"  Stemming Fleur ({len(stemmingen)} noteringen op {dagen} dagen): "
                          + self._telling([i["stemming"] for i in stemmingen]) + ".")
        return "\n".join(regels)

    @staticmethod
    def _regel_voor_soort(soort, items):
        gedaan = sum(1 for i in items if i["afloop"] == GEDAAN)
        niet = len(items) - gedaan
        delen = [f"{gedaan}x gedaan"]
        if niet:
            pogingen = f"{len(items)} {'poging' if len(items) == 1 else 'pogingen'}"
            delen.append(f"{niet}x niet doorgegaan ({procent(niet, len(items))}% van {pogingen})")
        tellers = {KEVIN: 0, FLEUR: 0, SAMEN: 0}
        for i in items:
            if i["begon"] in tellers:
                tellers[i["begon"]] += 1
        bekend = sum(tellers.values())
        if bekend:
            delen.append(f"begon: jij {tellers[KEVIN]} ({procent(tellers[KEVIN], bekend)}%), "
                         f"Fleur {tellers[FLEUR]} ({procent(tellers[FLEUR], bekend)}%)"
                         + (f", samen {tellers[SAMEN]}" if tellers[SAMEN] else ""))
        voorvoegsel = f"{soort}: " if soort else ""
        return voorvoegsel + ", ".join(delen) + "."

    # ------------------------------------------------------------------
    # cyclusfase
    # ------------------------------------------------------------------
    def _cyclus(self):
        bus_modules = getattr(self.event_bus, "modules", None)
        getter = getattr(bus_modules, "get", None)
        return getter("cyclus") if callable(getter) else None

    def _fase_groep(self, d):
        """Fase-groep van Fleur op dag d (ook in de toekomst, geschat), of None."""
        module = self._cyclus()
        if module is None:
            return None
        try:
            starts = module.starts()
            vorige = [s for s in starts if s <= d]
            if not vorige:
                return None
            start = vorige[-1]
            volgende = [s for s in starts if s > d]
            schatting = module.schatting()
            if volgende:
                lengte = (volgende[0] - start).days
            else:
                lengte = schatting["cyclus"]
                if d >= start + timedelta(days=int(round(lengte))):
                    return None
            if not cyc.MIN_CYCLUS <= lengte <= cyc.MAX_CYCLUS:
                return None
            fase = cyc.bepaal_fase(d, start, lengte, schatting["periode"])["fase"]
        except Exception:
            return None
        return {"menstruatie": FASE_GROEPEN[0], "folliculaire fase": FASE_GROEPEN[1],
                "vruchtbaar venster": FASE_GROEPEN[2], "eisprong": FASE_GROEPEN[2],
                "net na de eisprong": FASE_GROEPEN[2], "luteale fase": FASE_GROEPEN[3]}.get(fase)

    def _fase_verdeling(self, datums, nu):
        """
        Voor een lijst datums: hoe vaak valt het in elke fasegroep, en hoe groot is elke groep in
        de periode vanaf de eerste datum tot vandaag?
        -> (waargenomen {groep: n}, verwacht {groep: dagen}, totaal_dagen) of None bij te weinig.
        """
        groepen = [self._fase_groep(d) for d in datums]
        bekend = [g for g in groepen if g]
        if not bekend:
            return None
        verwacht, totaal, dag = {}, 0, min(datums)
        while dag <= nu.date():
            g = self._fase_groep(dag)
            if g:
                verwacht[g] = verwacht.get(g, 0) + 1
                totaal += 1
            dag += timedelta(days=1)
        if not totaal:
            return None
        return {g: bekend.count(g) for g in FASE_GROEPEN}, verwacht, totaal, len(bekend)

    @staticmethod
    def _fase_zinnen(naam, waargenomen, verwacht, totaal, n):
        uit = []
        for groep in FASE_GROEPEN:
            deel_dagen = verwacht.get(groep, 0) / totaal
            if deel_dagen <= 0:
                continue
            k = waargenomen.get(groep, 0)
            verhouding = (k / n) / deel_dagen
            if (verhouding >= 1.5 and k >= 3) or verhouding <= 0.67:
                richting = "vaker" if verhouding >= 1.5 else "minder vaak"
                uit.append(f"  {naam}: {groep}: {k} van {n} keer ({procent(k, n)}%), terwijl die dagen "
                           f"{procent(verwacht[groep], totaal)}% van de tijd zijn: {richting} dan gemiddeld.")
        return uit

    # ------------------------------------------------------------------
    # leren: inzichten
    # ------------------------------------------------------------------
    @staticmethod
    def _geleden(dagen):
        if dagen <= 0:
            return "vandaag"
        return "gisteren" if dagen == 1 else f"{dagen} dagen geleden"

    @staticmethod
    def _dagdeel_zin(deel):
        return {"nacht": "'s nachts", "ochtend": "'s ochtends", "middag": "'s middags", "avond": "'s avonds"}[deel]

    def tekst_inzichten(self, nu):
        items = self.items()
        stemmingen = self.stemmingen()
        gedaan = [i for i in items if i["afloop"] == GEDAAN]
        regels = ["🧠 Wat ik eruit leer (alleen tellingen, geen verklaringen)"]
        if not items and not stemmingen:
            return regels[0] + "\n  Er staat nog niets genoteerd."
        regels.append(f"  {len(items)} noteringen van jullie ({len(gedaan)} gedaan, {len(items) - len(gedaan)} niet doorgegaan) "
                      f"en {len(stemmingen)} stemmingen van Fleur.")

        for soort in sorted({i["soort"] for i in gedaan}):
            data = sorted({self._datum(i) for i in gedaan if i["soort"] == soort})
            tekst = f"  {soort}: laatst {self._geleden((nu.date() - data[-1]).days)}"
            if len(data) >= 3:
                gaten = [(b - a).days for a, b in zip(data, data[1:])]
                tekst += f", meestal {cyc.getal_tekst(mediaan(gaten))} dagen ertussen"
            regels.append(tekst + ".")

        if len(items) < MIN_VOOR_INZICHT:
            regels.append(f"  Nog te weinig om patronen te zien ({len(items)} van minstens "
                          f"{MIN_VOOR_INZICHT}). Ik leer mee zodra er meer staat.")
        else:
            regels.extend(self._inzicht_tijdstip(gedaan))
            regels.extend(self._inzicht_wie(items))
            regels.extend(self._inzicht_niet(items, stemmingen))
            regels.extend(self._inzicht_cyclus(gedaan, nu))
        regels.extend(self._inzicht_stemming(stemmingen, nu))
        regels.append("  Let op: dit zijn tellingen. Bij weinig gegevens kan een patroon gewoon toeval zijn.")
        return "\n".join(regels)

    def _inzicht_tijdstip(self, gedaan):
        uit = []
        dagen = [self._datum(i).weekday() for i in gedaan]
        if len(dagen) >= MIN_VOOR_INZICHT:
            top = max(range(7), key=dagen.count)
            if dagen.count(top) / len(dagen) >= 0.30:
                uit.append(f"  Vaakst op {DAGEN_LANG[top]}: {dagen.count(top)} van {len(dagen)} keer "
                           f"({procent(dagen.count(top), len(dagen))}%; gelijk verdeeld zou ±14% zijn).")
        met_uur = [int(i["tijd"][:2]) for i in gedaan if i.get("tijd")]
        if len(met_uur) >= MIN_VOOR_INZICHT:
            delen = [dagdeel(u) for u in met_uur]
            top = max(set(delen), key=delen.count)
            if delen.count(top) / len(delen) >= 0.5:
                uit.append(f"  Meestal {self._dagdeel_zin(top)}: {delen.count(top)} van {len(delen)} keer "
                           f"({procent(delen.count(top), len(delen))}%).")
        return uit

    def _inzicht_wie(self, items):
        uit = []
        bekend = [i for i in items if i["begon"] in (KEVIN, FLEUR, SAMEN)]
        if len(bekend) >= MIN_VOOR_INZICHT:
            k = sum(1 for i in bekend if i["begon"] == KEVIN)
            f = sum(1 for i in bekend if i["begon"] == FLEUR)
            uit.append(f"  Wie begint: jij {k}x ({procent(k, len(bekend))}%), Fleur {f}x ({procent(f, len(bekend))}%).")
            if len(bekend) >= 20:
                recent = bekend[-10:]
                rk = sum(1 for i in recent if i["begon"] == KEVIN)
                if abs(procent(rk, 10) - procent(k, len(bekend))) >= 20:
                    uit.append(f"  De laatste 10 keer begon jij {rk}x: dat wijkt af van het geheel "
                               f"({procent(k, len(bekend))}%).")
        return uit

    def _inzicht_niet(self, items, stemmingen):
        niet = [i for i in items if i["afloop"] == NIET]
        if not niet:
            return []
        uit = [f"  Niet doorgegaan: {len(niet)} van {len(items)} pogingen ({procent(len(niet), len(items))}%)."]
        redenen = [r for i in niet for r in i.get("redenen", [])]
        if len(redenen) >= 3:
            top = self._telling(redenen)
            uit.append(f"  Redenen die genoteerd stonden: {top} ({len(redenen)} keer op {len(niet)} keer niet doorgegaan).")
        if len(niet) >= 4:
            wie = [i["begon"] for i in niet if i["begon"] in (KEVIN, FLEUR)]
            if len(wie) >= 4:
                k = wie.count(KEVIN)
                uit.append(f"  Daarvan probeerde jij {k}x en Fleur {len(wie) - k}x.")
            met_uur = [dagdeel(int(i["tijd"][:2])) for i in niet if i.get("tijd")]
            if len(met_uur) >= 4:
                top = max(set(met_uur), key=met_uur.count)
                if met_uur.count(top) / len(met_uur) >= 0.5:
                    uit.append(f"  Meestal {self._dagdeel_zin(top)}: {met_uur.count(top)} van {len(met_uur)}.")
            # welke stemming stond er die dag genoteerd?
            per_dag = {}
            for s in stemmingen:
                per_dag.setdefault(s["datum"], set()).add(s["stemming"])
            met = [i for i in niet if i["datum"] in per_dag]
            if len(met) >= 3:
                tel = {}
                for i in met:
                    for s in per_dag[i["datum"]]:
                        tel[s] = tel.get(s, 0) + 1
                top, n = max(tel.items(), key=lambda x: (x[1], x[0]))
                if n >= 3 and n / len(met) >= 0.5:
                    uit.append(f"  Op {len(met)} dagen van niet doorgegaan stond ook een stemming genoteerd; "
                               f"{n} keer was dat '{top}'.")
        return uit

    def _inzicht_cyclus(self, gedaan, nu):
        if self._cyclus() is None:
            return []
        verdeling = self._fase_verdeling([self._datum(i) for i in gedaan], nu) if gedaan else None
        if verdeling is None or verdeling[3] < MIN_VOOR_CYCLUS_INZICHT:
            n = verdeling[3] if verdeling else 0
            return [f"  Verband met Fleur's cyclus: nog te weinig gegevens ({n} van minstens "
                    f"{MIN_VOOR_CYCLUS_INZICHT} die in een bekende cyclus vallen)."]
        waargenomen, verwacht, totaal, n = verdeling
        zinnen = self._fase_zinnen("Samen", waargenomen, verwacht, totaal, n)
        if not zinnen:
            return ["  Verband met Fleur's cyclus: geen duidelijk verschil tussen de fases (tot nu toe)."]
        return ["  Verband met Fleur's cyclus (kalenderschatting van de fases):"] + [
            "  " + z.replace("  Samen: ", "", 1)[:1].upper() + z.replace("  Samen: ", "", 1)[1:]
            for z in zinnen]

    def _inzicht_stemming(self, stemmingen, nu):
        if self._cyclus() is None or not stemmingen:
            return []
        uit = []
        per_naam = {}
        for s in stemmingen:
            per_naam.setdefault(s["stemming"], []).append(self._datum(s))
        for naam, datums in sorted(per_naam.items(), key=lambda x: -len(x[1])):
            if len(datums) < MIN_STEMMING_FASE:
                continue
            v = self._fase_verdeling(datums, nu)
            if v is None or v[3] < MIN_STEMMING_FASE:
                continue
            uit.extend(self._fase_zinnen(f"Stemming '{naam}'", *v))
        if uit:
            return ["  Verband tussen Fleur's stemming en haar cyclus (kalenderschatting):"] + uit
        if len(stemmingen) >= 2 * MIN_STEMMING_FASE:
            return ["  Stemming en cyclus: geen duidelijk verschil tussen de fases (tot nu toe)."]
        return [f"  Stemming en cyclus: nog te weinig stemmingen genoteerd "
                f"({len(stemmingen)}; per stemming minstens {MIN_STEMMING_FASE} nodig)."]

    # ------------------------------------------------------------------
    # de tip
    # ------------------------------------------------------------------
    def tekst_tip(self, nu, soort=None):
        if soort is None and "seks" in self.status["soorten"]:
            soort = "seks"
        pogingen = [i for i in self.items() if soort is None or i["soort"] == soort]
        wat = soort or "alles"
        kop = f"💡 Tip ({wat})"
        if len(pogingen) < MIN_TIP:
            laatste = ""
            gedaan = [i for i in pogingen if i["afloop"] == GEDAAN]
            if gedaan:
                laatste = f" Laatst: {self._geleden((nu.date() - self._datum(gedaan[-1])).days)}."
            return (f"{kop}: nog te weinig om iets te zeggen. Ik heb pas {len(pogingen)} "
                    f"{'poging' if len(pogingen) == 1 else 'pogingen'}, en heb er minstens {MIN_TIP} nodig, "
                    f"anders is een percentage gewoon toeval.{laatste}")

        doorgegaan = sum(1 for i in pogingen if i["afloop"] == GEDAAN)
        regels = [f"{kop} op basis van {len(pogingen)} pogingen; {doorgegaan} gingen door ({procent(doorgegaan, len(pogingen))}%)."]

        def ratio(groepen):
            """{groep: (door, totaal)} voor alle pogingen."""
            uit = {}
            for i, g in groepen:
                if g is None:
                    continue
                door, tot = uit.get(g, (0, 0))
                uit[g] = (door + (i["afloop"] == GEDAAN), tot + 1)
            return uit

        per_dag = ratio((i, self._datum(i).weekday()) for i in pogingen)
        per_fase = ratio((i, self._fase_groep(self._datum(i))) for i in pogingen)

        kandidaten = []
        for n in range(TIP_DAGEN):
            d = nu.date() + timedelta(days=n)
            delen, waarden = [], []
            door, tot = per_dag.get(d.weekday(), (0, 0))
            if tot >= MIN_VAK:
                delen.append(f"{DAGEN_LANG[d.weekday()]}: {door} van {tot} ({procent(door, tot)}%)")
                waarden.append(door / tot)
            groep = self._fase_groep(d)
            door, tot = per_fase.get(groep, (0, 0)) if groep else (0, 0)
            if tot >= MIN_VAK:
                delen.append(f"{groep} (geschat): {door} van {tot} ({procent(door, tot)}%)")
                waarden.append(door / tot)
            if waarden:
                kandidaten.append((sum(waarden) / len(waarden), d, delen))
        if not kandidaten:
            regels.append("  Voor de komende dagen heb ik te weinig pogingen per vakje (minstens "
                          f"{MIN_VAK}) om iets te zeggen.")
        else:
            kandidaten.sort(key=lambda x: (-x[0], x[1]))
            for score, d, delen in kandidaten[:3]:
                regels.append(f"  {cyc.datum_kort(d)}: gemiddeld {procent(score, 1)}% ging door "
                              f"({'; '.join(delen)})")

        # staat er vandaag een stemming genoteerd? hoe liep het vroeger op zulke dagen?
        vandaag = nu.date().isoformat()
        stemmingen_vandaag = {s["stemming"] for s in self.stemmingen() if s["datum"] == vandaag}
        for stemming in sorted(stemmingen_vandaag):
            dagen = {s["datum"] for s in self.stemmingen() if s["stemming"] == stemming}
            op_zulke_dagen = [i for i in pogingen if i["datum"] in dagen]
            if len(op_zulke_dagen) >= 3:
                door = sum(1 for i in op_zulke_dagen if i["afloop"] == GEDAAN)
                regels.append(f"  Vandaag staat '{stemming}' genoteerd: op zulke dagen ging {door} van "
                              f"{len(op_zulke_dagen)} pogingen door.")

        regels.append("  Let op: dit telt wanneer er in het verleden iets doorging, en jij kiest wanneer je "
                      "probeert, dus het kan scheef zijn. Het zegt niets over hoe Fleur zich nu voelt. "
                      "Zij beslist.")
        return "\n".join(regels)


def init_module(event_bus, sem=None):
    instance = FleurKalender(event_bus)
    event_bus.publish("module_loaded", {"name": "fleur_kalender"})
    return instance