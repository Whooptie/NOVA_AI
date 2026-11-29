# core/trace_concepten.py
#
# Live brein-weergave (nova_state.md, punt 79): het CONCEPTEN-EILAND.
#
# WAT DOET DIT?
#   De breinpagina krijgt naast de modules een tweede wolk: al je concepten (woordkennis uit
#   concepts.json), gekleurd per groep, zoals je 3D-graph. Dit bestand levert daarvoor de gegevens:
#     1. De graaf: dezelfde functies als je 3D-graph (graph_data.volledige_graaf en gemeenschappen).
#        Elk concept krijgt een NUMMER (de plaats in de lijst); de pagina krijgt alleen nummers,
#        groepsnummers en lijnen tussen nummers.
#     2. Haakjes op de ConceptStore: raakt een module een concept aan (opzoeken, leren, relatie), dan
#        weet de tracer dat het concept met nummer N is aangeraakt, en door welke module. Zo kan de pagina
#        een lichtstraal van die module naar dat concept sturen.
#     3. Verversen: komen er concepten of relaties bij, dan worden alleen de NIEUWE nummers en lijnen
#        doorgegeven, zodat ze live in de wolk verschijnen.
#     4. De namen: alleen op verzoek (tikken op een concept), via naam_van(). Nooit in de stroom.
#
# WELKE MODULES HANGEN AAN HET EILAND?
#   Een gok op de broncode: de modules die "concepts.json" of "ConceptStore" noemen. Dat is alleen het
#   begin; elke module die echt een concept aanraakt wordt door de pagina er daarna bijgetrokken
#   (dat is gemeten).
#
# EERLIJKE GRENZEN:
#   - "Aangeraakt" betekent: een ConceptStore-functie kreeg dit woord. Dat is geen "Nova denkt eraan".
#   - Verwijderde concepten of relaties verdwijnen pas na het opnieuw openen van de pagina.
#   - Nieuwe concepten krijgen de groep van hun buren (de groepen worden niet opnieuw berekend).
#   - Zonder NetworkX (Louvain) is er geen groepskleur: alles krijgt dan een kleur.
#
# PRIVACY: het woord zelf verlaat dit bestand alleen via naam_van() (op verzoek, met token).
# VEILIGHEID: elke fout in een haakje of in de graaf wordt overgeslagen; de originele functie draait altijd.
# PUUR SYMBOLISCH: tellen en doorgeven. Geen ML.

import inspect
import re
import threading

# Woorden in een bronbestand die zeggen "deze module gebruikt de concepten".
BRUG_PATRONEN = (r"concepts\.json", r"\bConceptStore\b", r"\bsemantic\.store\b", r"\.store\.concepts\b")

# Parameternamen waarvan we aannemen dat het het concept-woord is.
WOORD_PARAMETERS = ("word", "woord", "subject", "source", "concept")


def _kaal(woord):
    """Het woord zoals de graaf het noemt (zonder lidwoord e.d.), kleine letters."""
    tekst = str(woord).strip().lower()
    try:
        from modules.knowledge import graph_data
        return graph_data._kaal_woord(tekst)
    except Exception:
        return tekst


class ConceptenEiland:
    """De concepten als genummerde lijst met groepen en lijnen, plus haakjes op de ConceptStore."""

    def __init__(self, event_bus, store_zoeker=None, min_interval_signatuur=0):
        self.event_bus = event_bus
        self._store_zoeker = store_zoeker or self._standaard_store
        self._slot = threading.RLock()
        self.ids = []                  # nummer -> woord (ALLEEN voor naam_van; verlaat dit bestand niet anders)
        self.index = {}                # woord -> nummer
        self.groep = []                # nummer -> groepsnummer (-1 = geen grote groep)
        self.groepsnamen = []          # groepsnummer -> naam (best verbonden woord), alleen voor naam_van
        self.lijnen = []               # [(nummer, nummer)]
        self._lijnset = set()
        self.graad = []                # nummer -> aantal lijnen
        self._signatuur = None
        self._omhuld = {}              # (id(object), methodenaam) -> object (voor het terugzetten)

    # ---------- de bron ----------
    def _standaard_store(self):
        semantic = (getattr(self.event_bus, "modules", {}) or {}).get("semantic")
        return getattr(semantic, "store", None)

    def store(self):
        return self._store_zoeker()

    def _concepten(self):
        store = self.store()
        concepten = getattr(store, "concepts", None)
        return dict(concepten) if isinstance(concepten, dict) else None

    @staticmethod
    def _signatuur_van(concepten):
        """Goedkoop kenmerk: aantal concepten en aantal betekenissen/relaties. Verandert er iets, dan herbouwen."""
        n = 0
        for waarde in concepten.values():
            n += 1
            if isinstance(waarde, dict):
                n += len(waarde.get("senses", []) or [])
                for sense in (waarde.get("senses", []) or []):
                    if isinstance(sense, dict):
                        n += len(sense.get("relations", []) or [])
        return (len(concepten), n)

    # ---------- bouwen ----------
    def bouw(self):
        """Bouwt de genummerde graaf. True als het gelukt is (en er iets te tonen is)."""
        concepten = self._concepten()
        if not concepten:
            return False
        try:
            from modules.knowledge import graph_data
            graaf = graph_data.volledige_graaf(concepten)
            try:
                toewijzing, groepen = graph_data.gemeenschappen(graaf["nodes"], graaf["edges"])
            except Exception:
                toewijzing, groepen = {}, []
        except Exception:
            return False
        with self._slot:
            ids = [n["id"] for n in graaf["nodes"]]
            self.ids = ids
            self.index = {w: i for i, w in enumerate(ids)}
            self.groep = [toewijzing.get(w, -1) for w in ids]
            self.groepsnamen = [g.get("naam") for g in groepen]
            self.lijnen, self._lijnset = [], set()
            self.graad = [0] * len(ids)
            for e in graaf["edges"]:
                i, j = self.index.get(e["van"]), self.index.get(e["naar"])
                self._voeg_lijn_toe(i, j)
            self._signatuur = self._signatuur_van(concepten)
        return True

    def _voeg_lijn_toe(self, i, j):
        if i is None or j is None or i == j:
            return False
        sleutel = (i, j) if i < j else (j, i)
        if sleutel in self._lijnset:
            return False
        self._lijnset.add(sleutel)
        self.lijnen.append(sleutel)
        self.graad[i] += 1
        self.graad[j] += 1
        return True

    def topologie(self):
        """Wat de pagina nodig heeft: alleen nummers. {"n": aantal, "g": groep per nummer, "e": [i,j,i,j,...]}"""
        with self._slot:
            vlak = []
            for i, j in self.lijnen:
                vlak.extend((i, j))
            return {"n": len(self.ids), "g": list(self.groep), "e": vlak}

    def naam_van(self, i):
        """Naam en groep van concept nummer i (alleen op verzoek). None als het nummer niet bestaat."""
        with self._slot:
            if not isinstance(i, int) or i < 0 or i >= len(self.ids):
                return None
            g = self.groep[i]
            return {"naam": self.ids[i], "groep": self.groepsnamen[g] if 0 <= g < len(self.groepsnamen) else None,
                    "relaties": self.graad[i]}

    # ---------- verversen: alleen wat nieuw is ----------
    def ververs(self):
        """
        Kijkt of er concepten of relaties bij zijn gekomen. Geeft None terug als er niets is veranderd,
        anders {"van": eerste nieuw nummer, "g": [groepen van de nieuwe nummers], "e": [i,j,...] nieuwe lijnen}.
        """
        concepten = self._concepten()
        if not concepten:
            return None
        signatuur = self._signatuur_van(concepten)
        if signatuur == self._signatuur:
            return None
        try:
            from modules.knowledge import graph_data
            graaf = graph_data.volledige_graaf(concepten)
        except Exception:
            return None
        with self._slot:
            eerste_nieuw = len(self.ids)
            for n in graaf["nodes"]:
                if n["id"] not in self.index:
                    self.index[n["id"]] = len(self.ids)
                    self.ids.append(n["id"])
                    self.groep.append(-1)
                    self.graad.append(0)
            nieuwe_lijnen = []
            for e in graaf["edges"]:
                i, j = self.index.get(e["van"]), self.index.get(e["naar"])
                if self._voeg_lijn_toe(i, j):
                    nieuwe_lijnen.append((i, j))
            for nr in range(eerste_nieuw, len(self.ids)):        # een nieuw concept krijgt de groep van zijn buren
                stemmen = {}
                for i, j in nieuwe_lijnen:
                    buur = j if i == nr else i if j == nr else None
                    if buur is not None and buur < eerste_nieuw and self.groep[buur] >= 0:
                        stemmen[self.groep[buur]] = stemmen.get(self.groep[buur], 0) + 1
                if stemmen:
                    self.groep[nr] = max(stemmen, key=lambda g: (stemmen[g], -g))
            nieuwe_groepen = []                                   # een los concept (nog zonder groep) dat nu een lijn kreeg, neemt de groep van zijn buren over
            for nr in sorted({x for lijn in nieuwe_lijnen for x in lijn if x < eerste_nieuw and self.groep[x] < 0}):
                stemmen = {}
                for i, j in nieuwe_lijnen:
                    buur = j if i == nr else i if j == nr else None
                    if buur is not None and self.groep[buur] >= 0:
                        stemmen[self.groep[buur]] = stemmen.get(self.groep[buur], 0) + 1
                if stemmen:
                    self.groep[nr] = max(stemmen, key=lambda g: (stemmen[g], -g))
                    nieuwe_groepen.extend((nr, self.groep[nr]))
            self._signatuur = signatuur
            if len(self.ids) == eerste_nieuw and not nieuwe_lijnen:
                return None
            vlak = []
            for i, j in nieuwe_lijnen:
                vlak.extend((i, j))
            return {"van": eerste_nieuw, "g": self.groep[eerste_nieuw:], "e": vlak, "w": nieuwe_groepen}

    # ---------- welke modules gebruiken de concepten? (gok op de broncode) ----------
    @staticmethod
    def bruggen(modules):
        """Namen van modules waarvan de broncode de concepten noemt."""
        patroon = re.compile("|".join(BRUG_PATRONEN))
        uit = []
        for naam, inst in (modules or {}).items():
            try:
                bron = inspect.getsourcefile(type(inst))
                if not bron:
                    continue
                with open(bron, "r", encoding="utf-8", errors="ignore") as f:
                    if patroon.search(f.read()):
                        uit.append(naam)
            except (TypeError, OSError):
                continue
        return sorted(uit)

    # ---------- haakjes op de ConceptStore en de engines eromheen ----------
    ENGINE_ATTRIBUTEN = ("store", "sense_engine", "relation_engine", "reasoning_engine", "teach_engine")

    def _doelen(self):
        """De objecten waar concepten doorheen gaan: de ConceptStore en de engines in de semantic-module."""
        semantic = (getattr(self.event_bus, "modules", {}) or {}).get("semantic")
        doelen = []
        for attribuut in self.ENGINE_ATTRIBUTEN:
            obj = getattr(semantic, attribuut, None) if semantic is not None else None
            if obj is None and attribuut == "store":
                obj = self.store()
            if obj is not None and all(obj is not x for x in doelen):
                doelen.append(obj)
        return doelen

    def zet_haakjes(self):
        """Meldt elke aanraking van een concept aan de tracer (als die aan staat). True als het gelukt is."""
        tracer = getattr(self.event_bus, "tracer", None)
        if tracer is None or self._omhuld:
            return bool(self._omhuld)
        for obj in self._doelen():
            for naam in dir(type(obj)):
                if naam.startswith("_"):
                    continue
                functie = getattr(type(obj), naam, None)
                if not inspect.isfunction(functie):
                    continue
                try:
                    parameters = list(inspect.signature(functie).parameters)[1:]
                except (TypeError, ValueError):
                    continue
                if not parameters or parameters[0] not in WOORD_PARAMETERS:
                    continue
                if getattr(getattr(obj, naam, None), "_brein_haakje", False):
                    continue
                try:
                    setattr(obj, naam, self._maak_haakje(getattr(obj, naam), parameters[0], tracer))
                    self._omhuld[(id(obj), naam)] = obj
                except Exception:
                    continue
        return bool(self._omhuld)

    def _maak_haakje(self, origineel, parameter, tracer):
        eiland = self

        def haakje(*args, **kwargs):
            try:
                if tracer.aan:
                    woord = args[0] if args else kwargs.get(parameter)
                    if isinstance(woord, str):
                        nummer = eiland.index.get(_kaal(woord))
                        if nummer is not None:
                            tracer.begrip(nummer)
            except Exception:
                pass
            return origineel(*args, **kwargs)           # de echte functie draait ALTIJD, ongewijzigd

        haakje._brein_haakje = True
        return haakje

    def haal_haakjes_weg(self):
        """Zet alles terug zoals het was (de instantie-functies verwijderen, de klasse-functies blijven)."""
        for (_, naam), obj in list(self._omhuld.items()):
            try:
                if getattr(getattr(obj, naam, None), "_brein_haakje", False):
                    delattr(obj, naam)
            except Exception:
                pass
        self._omhuld = {}