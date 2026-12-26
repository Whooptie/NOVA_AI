# core/intent_router.py
import re

# Gedeelde stopwoordenlijst (5 oktober 2026, zie nova_state.md punt
# 30a). Hier gebruikt door detect_relation_check()'s patroon
# "is X een Y" om zinnen als "is het een goed idee" niet als
# kennisvraag op te vangen. Defensief geïmporteerd: ontbreekt het
# bestand, dan valt de check terug op de kleine lokale lijst daar.
try:
    from core.nl_stopwoorden import STOPWOORDEN as _GEDEELDE_STOPWOORDEN
except Exception:
    _GEDEELDE_STOPWOORDEN = frozenset()

# Punt 62a (4 november 2026): omhulsels rond kennisvragen ("kun je me vertellen
# wat een hond is") herschrijven naar de vorm die de detectors kennen. Defensief
# geimporteerd: ontbreekt het bestand, dan werkt de router zoals voorheen.
try:
    from core.language_normalizer import normaliseer as _normaliseer_vraag
except Exception:
    _normaliseer_vraag = None

# Punt 79 (10 november 2026): schaak-doorvragen (zuivere herkenning, geen engine nodig).
try:
    from modules.chess import chess_uitleg
except Exception:  # noqa: BLE001 -- zonder de module blijft schaken werken zoals voorheen
    chess_uitleg = None

# Punt 62d (4 november 2026): vervolgvragen op de laatste kennisvraag.
try:
    from core import context_resolver as _context_resolver
except Exception:  # noqa: BLE001 -- zonder de module werkt de router gewoon verder
    _context_resolver = None

# Bug #31 + punt 10 (25 oktober 2026): Nederlandse rekenzinnen ("wat is drie
# plus vijf") vertalen naar een kale expressie voor math.py. Defensief
# geimporteerd: ontbreekt het bestand, dan werkt detect_math() zoals voorheen.
try:
    from core.rekenfuncties import vertaal_wiskundezin as _vertaal_rekenzin
except Exception:
    try:
        from core.rekenwoorden import vertaal_rekenzin as _vertaal_rekenzin
    except Exception:
        _vertaal_rekenzin = None

C_RESET = "\033[0m"
C_GREEN = "\033[92m"
C_BLUE = "\033[94m"
C_YELLOW = "\033[93m"
C_RED = "\033[91m"
C_CYAN = "\033[96m"
C_MAGENTA = "\033[95m"

def dbg(label, text=""):
    print(f"{C_CYAN}[ROUTER]{C_RESET} {label} {text}")

class IntentRouter:
    def __init__(self, event_bus, semantic_module=None, kevin_profile=None, sentiment_classifier=None, intent_classifier=None):
        self.event_bus = event_bus
        self.semantic = semantic_module
        self.kevin_profile = kevin_profile
        # User Preferences, sentiment-nuance (26 juli 2026): verfijnt
        # het grove positief/negatief-resultaat van _ontleed_voorkeur_
        # zin() naar 3 categorieën (positief/neutraal_gemengd/negatief).
        # Kan None zijn als het model nog niet geladen is -- altijd
        # voorzichtig checken met "if self.sentiment_classifier".
        self.sentiment_classifier = sentiment_classifier
        # Intent Classifier (Fase 3, 28 juli 2026): ML-fallback als
        # GEEN enkele bestaande detect_*() een match vindt. Kan None
        # zijn als het model nog niet geladen is -- altijd voorzichtig
        # checken met "if self.intent_classifier". Zie
        # intent_classifier_roadmap.md voor de volledige onderbouwing
        # waarom dit een begrensde ML-specialist is, geen LLM.
        self.intent_classifier = intent_classifier
        # Fase 4 (correcties): kortstondig geheugen van de laatst
        # gestelde classifier-vraag (originele tekst + gegokt label),
        # puur in RAM. Zie _probeer_intent_classifier() en
        # _verwerk_correctie().
        self._laatste_classifier_vraag = None
        # 29 juli 2026: vlag die een detect_*()-methode zelf kan zetten
        # als ze AL een specifieker topic emit heeft dan de generieke
        # naam uit de intent-tabel (bv. detect_chess()'s evaluatie
        # -tak emit "chess_evaluation" i.p.v. het algemene "chess").
        # Wordt door route()'s centrale lus gecheckt vlak vóór ze haar
        # eigen, generieke _emit_topic() zou aanroepen -- en telkens
        # weer op False gezet na elk bericht, zodat dit nooit per
        # ongeluk "aanblijft" voor een volgend, ongerelateerd bericht.
        self._topic_al_ge_emit = False
        # Bug #10-fix, stap 7: houdt bij of Kevin net gevraagd is een
        # nummer te kiezen na "onthoud sense <woord>". Volledig los van
        # pending_question.py (dat mechanisme is gebouwd voor ja/nee-
        # vragen, niet voor een keuze uit een genummerde lijst) --
        # zelfde soort lokale, eigen state als semantic.py's
        # RelationFlowEngine.pending_relation.
        self._pending_sense_voorkeur = None
        # Preference-via-classifier (4 augustus 2026): onthoudt de
        # ORIGINELE volledige zin in afwachting van Kevin's antwoord op
        # "Over welk woord gaat dat?" -- zelfde eigen-pending-state-
        # patroon als concept_overview.py's _pending_overview (bewust
        # GEEN pending_question.py hier, want dat is voor ja/nee, dit
        # is een open woord-antwoord).
        self._pending_preference_woord = None
        # Memory_query-via-classifier (6 augustus 2026): onthoudt dat
        # er een openstaande "over welk onderwerp?"-vraag is, zodat het
        # vervolgantwoord (het woord, of een leeg/negatief antwoord)
        # correct verwerkt kan worden. Zelfde eigen-pending-state-
        # patroon als _pending_preference_woord hierboven.
        self._pending_memory_query_woord = None
        # Referentie-resolutie (Taal & Redeneerlimieten, idee 1+2, zie
        # taal_en_redeneerlimieten_roadmap.md): onthoudt dat Nova net
        # "Waar heb je het over?" heeft gevraagd omdat een verwijzing
        # ("dat"/"die"/...) niet oplosbaar was via last_context. Zelfde
        # eigen-pending-state-patroon als _pending_preference_woord/
        # _pending_memory_query_woord hierboven -- BEWUST geen
        # pending_question.py hier, want dat is voor ja/nee, dit is een
        # open woord-antwoord (exact dezelfde reden als bij die twee).
        self._pending_referentie_vraag = None
        # Taal & Redeneerlimieten (idee 1+2), vervolg: generiek kanaal
        # waarmee een detect_*()-methode uit de intent-tabel (deel2,
        # zie _build_intent_tabel_deel2()) het concept dat ZIJ zelf net
        # herkende kan doorgeven aan last_context, zonder dat de
        # tabel-lus in route() elke detect_*() individueel moet kennen.
        # Zelfde soort "zet een instance-attribuut, lees het na de
        # aanroep" patroon als _topic_al_ge_emit/_laatste_definitie_woord
        # hierboven -- en wordt net als _topic_al_ge_emit telkens weer
        # op None gezet na gebruik, zodat dit nooit per ongeluk
        # "aanblijft" voor een volgend, ongerelateerd bericht.
        self._laatste_concept_kandidaat = None
        self._intent_tabel_deel1 = self._build_intent_tabel_deel1()
        self._intent_tabel_deel2 = self._build_intent_tabel_deel2()

        event_bus.subscribe("chat_message", self.route)
        event_bus.subscribe("intent_preference_detected", self._on_preference_detected)
        # Intent Classifier (Fase 3): luistert naar het antwoord op een
        # classifier-gestelde vraag (bv. "Bedoel je dat je wil
        # schaken?"). Dezelfde soort listener als
        # session_watcher.py/interruption_tracker.py gebruiken voor
        # "mag_ik_storen" -- hergebruikt het bestaande
        # pending_question-mechanisme, geen nieuwe infrastructuur.
        event_bus.subscribe("pending_question:answered", self._on_classifier_pending_answered)
        # Contextuele oplos-suggestie (nova_state.md punt 24, 5 aug
        # 2026) -- luistert naar het antwoord op "wil je dat ik dit
        # oplos met X?", zelfde hergebruik-patroon als de classifier-
        # listener hierboven.
        event_bus.subscribe("pending_question:answered", self._on_uitleg_oplossen_answered)
        dbg(f"{C_GREEN}IntentRouter geladen{C_RESET}")

    def detect_kledingvraag(self, text):
        t = text.lower()
        if re.search(r"\b(?:raak|aai|wrijf|vrijf|streel|aanraak|steek)\b", t):
            return False
        vraag = bool(re.search(r"\bwat (?:draag|heb) je\b|\bwat heb je aan\b", t))
        if not vraag:
            vraag = bool(
                re.match(r"^(?:wat|welke|hoe zit|hoe staat)\b", t)
                and re.search(
                    r"\b(?:short|shortje|hoodie|topje|top|shirt|t-shirt|tshirt|slipje|slip)\b", t
                )
            )
        if not vraag:
            return False
        dbg(f"{C_BLUE}→ kledingvraag{C_RESET}")
        self.event_bus.publish("intent_kledingvraag", {})
        return True
        
    def detect_kleding(self, text):
        t = text.lower()
        # Geen vraagvormen: "wat draag je", "hoe zit je short" blijven
        # bij uiterlijk/definitie.
        if re.match(r"^(wat|hoe|waar|waarom|welke|leg uit|wat is)\b", t):
            return False
        # Geen aanraakwoorden: "raak mijn short aan" is body, niet kleding.
        if re.search(r"\b(?:raak|aai|wrijf|vrijf|streel|aanraak|steek)", t):
            return False

        items = {
            "shortje": "short", "short": "short",
            "hoodie": "hoodie",
            "topje": "topje", "top": "topje",
            "shirt": "shirt", "t-shirt": "shirt", "tshirt": "shirt",
            "slipje": "slipje", "slip": "slipje",
        }
        gevonden = re.search(
            r"\b(?:shortje|short|hoodie|topje|t-shirt|tshirt|shirt|top|slipje|slip)\b", t
        )
        if not gevonden:
            return False
        item = items[gevonden.group(0)]

        if re.search(r"\b(?:los|open|knoop)\b", t):
            actie = "los"
        elif re.search(r"\b(?:uit|uitdoen|af)\b", t):
            actie = "uit"
        elif re.search(r"\b(?:terug|aan|aandoen)\b", t):
            actie = "aan"
        elif re.search(r"\b(?:omhoog|opzij|hoger|schuif|verschuif|op)\b", t):
            actie = "verschoven"
        else:
            return False

        dbg(f"{C_BLUE}→ kleding ({item}, {actie}){C_RESET}")
        self.event_bus.publish("intent_kleding", {"item": item, "actie": actie})
        self._emit_topic("kleding", bron="detect")
        return True

    def detect_body(self, text):
        t = text.lower()
        # Woordgrenzen: "erin" mocht ook in "herinnering" matchen en "aai"
        # in "draai". Aanraking-woorden moeten aan het BEGIN van een woord
        # staan (raakt, aait, wrijft blijven werken); penetratie-woorden
        # moeten hele woorden zijn.
        if re.match(r"^(wat|hoe|waarom|wanneer|welke|leg uit|wat is)\b", t):
            return False
        aanraking = re.search(r"\b(?:raak|aai|wrijf|vrijf|streel|aanraken|steek)", t) is not None
        penetratie = re.search(r"\b(?:erin|dieper|diep|stop mijn|schuif in)\b", t) is not None
        intensiteit = re.search(rf"\b(?:harder|hard|sneller|{self._ZACHT})\b", t) is not None
        # Remseinen: body_state.on_body() heeft hier een eigen tak voor, maar
        # die was onbereikbaar omdat een kaal "stop" nergens anders op matcht.
        # "nee" staat er BEWUST niet bij: dat is ook het antwoord op Nova's
        # eigen ja/nee-vragen, en die afhandeling staat verderop in route().
        rem = re.search(r"\b(?:stop|au|wacht|te veel)\b", t) is not None

        # "in" samen met een zonennaam is een penetratie
        if not penetratie and re.search(r"\b(?:vagina|clitoris|clit|vulva|tepel|anus|kontgat)\b", t) and re.search(r"\bin\b", t):
            penetratie = True

        if not (aanraking or penetratie or intensiteit or rem):
            return False

        # "niet harder" is een verzachting, geen versterking
        zachter = re.search(
            r"\b(?:niet|geen|nie|minder)\s+(?:zo\s+)?(?:hard|harder|diep|dieper|snel|sneller)\b", t
        ) is not None
        diepte = 0.8 if any(w in t for w in ["dieper", "harder", "diep"]) and not zachter else 0.4
        rek = 0.7 if "harder" in t and not zachter else 0.4

        # "niet trager" houdt de stap waar hij is in plaats van hem te verzachten
        ontkend = re.search(r"\b(?:niet|geen|nie)\b", t) is not None
        verzacht = re.search(rf"\b{self._ZACHT}\b", t) is not None

        if zachter or (verzacht and not ontkend):
            sterkte = 0.25
        elif any(w in t for w in ("harder", "hard", "sneller")):
            sterkte = 0.8
        else:
            sterkte = 0.5

        dbg(f"{C_BLUE}→ body{C_RESET}")
        self.event_bus.publish("intent_body", {
            "type": "penetratie" if penetratie else "aanraking",
            "sterkte": sterkte,
            "diepte": diepte,
            "rek": rek,
            "text": text,
            # een remsein is geen aanraking: lezers die op een aanraking
            # reageren (verhaal) slaan dit over
            "rem": rem,
        })
        # "iets harder" of "trager" is ook een oordeel: de as verschuift
        # stil mee, zonder tweede bubbel bovenop de aanrakingszin
        paar = self._feedback_woorden(t)
        if paar is not None:
            self.event_bus.publish("intent_lichaam_feedback", {
                "richting": paar[0], "soort": paar[1], "text": text, "stil": True,
            })
        self._emit_topic("body", bron="detect")
        return True

    # ---------------------------------------------------------
    # Expliciete woorden over de aanraking zelf (fase 9, closeness).
    # Alleen woorden, nooit aanwezigheid. Aanraakwoorden blijven bij
    # detect_body(), dat verzachters en versterkers zelf doorgeeft met
    # `stil` (het lichaam gaf die beurt al een zin).
    # ---------------------------------------------------------
    _FEEDBACK_OP = (
        "vind ik fijn", "vond ik fijn", "dat is fijn", "dat was fijn",
        "blijf zo", "zo is goed", "precies zo", "doe dat nog",
        "meer van dat", "dat mag je blijven doen", "lekker zo", "goed zo",
        "nog eens", "doe maar verder", "ga maar door", "dat is leuk",
        "dat was leuk", "harder", "sneller",
    )
    _FEEDBACK_NEER = (
        "laat maar", "niet zo", "te ruw", "even niets",
        "niet meer doen", "dat was te veel", "kalm aan",
        "voorzichtig",
    )
    # Zuivere verzachters: alleen negatief als er geen ontkenning voor staat.
    # "niet trager" vraagt geen vertraging, dat is een goedkeuring.
    _VERZACHTER = ("trager", "zachter", "langzamer", "rustiger", "minder hard")
    # Dezelfde woorden als regex, voor de guard, de herkenning en de stap.
    # Drie losse lijsten liepen drie keer uit elkaar; nu is er één.
    _ZACHT = r"(?:zacht|zachter|traag|trager|langzaam|langzamer|rustig|rustiger)"
    # Een compliment gaat over haar, niet over de aanraking. Voluit
    # altijd; de korte vorm alleen met een tweede persoon erbij, anders
    # is "wat een mooie dag" ook een compliment.
    _COMPLIMENT_VOL = (
        "je bent mooi", "je ziet er mooi uit", "je bent knap",
        "je bent schattig", "je bent lief", "je bent prachtig",
        "ik vind je mooi", "ik vind je knap", "ik vind je schattig",
        "ik vind je lief", "mooi zo", "knap gedaan",
    )
    _COMPLIMENT_KORT = ("mooi", "knap", "schattig", "prachtig")
    _TWEEDE_PERSOON = re.compile(r"\b(?:je|jij|jou|u)\b")
    # een ontkenning vóór een positief woord keert de richting om:
    # "niet harder" is geen versterking. Deze twee zijn de uitzondering.
    _NEGATIE = re.compile(r"\b(?:niet|geen|nie)\b")
    _GEEN_NEGATIE = ("niet slecht", "niet verkeerd", "niet mis")

    def _positief_soort(self, t):
        """'compliment' of 'aanraking' als er iets positiefs in staat, anders None."""
        if any(z in t for z in self._COMPLIMENT_VOL):
            return "compliment"
        if (self._TWEEDE_PERSOON.search(t)
                and any(re.search(rf"\b{z}\b", t) for z in self._COMPLIMENT_KORT)):
            return "compliment"
        if any(z in t for z in self._FEEDBACK_OP):
            return "aanraking"
        return None

    def _feedback_woorden(self, t):
        """(richting, soort) als de zin over de aanraking of over haar gaat.

        Volgorde: commando's die negatief blijven, de vaste uitzonderingen,
        de verzachters (die een ontkenning omdraaien), dan pas het positieve.
        """
        if any(z in t for z in self._FEEDBACK_NEER):
            return "neer", "aanraking"
        if any(z in t for z in self._GEEN_NEGATIE):
            return "op", "aanraking"
        if any(z in t for z in self._VERZACHTER):
            return ("op" if self._NEGATIE.search(t) else "neer"), "aanraking"
        soort = self._positief_soort(t)
        if soort is None:
            return None
        if self._NEGATIE.search(t):
            return "neer", "aanraking"
        return "op", soort

    def detect_lichaam_feedback(self, text):
        t = text.lower().strip().rstrip("?.! ")
        if re.search(r"\b(?:raak|aai|wrijf|vrijf|streel|aanraak|steek)", t):
            return False
        # naast een aanraking heeft detect_body() dit al doorgegeven
        if re.search(rf"\b(?:harder|hard|sneller|{self._ZACHT})\b", t):
            return False
        paar = self._feedback_woorden(t)
        if paar is None:
            return False
        richting, soort = paar
        dbg(f"{C_BLUE}→ lichaam_feedback ({richting}, {soort}){C_RESET}")
        self.event_bus.publish("intent_lichaam_feedback", {
            "richting": richting, "soort": soort, "text": text,
        })
        return True

    # ---------------------------------------------------------
    # Reboot-commando
    # ---------------------------------------------------------
    def detect_reboot(self, text):
        if text.strip().lower() != "/reboot":
            return False

        dbg(f"{C_RED}→ reboot commando ontvangen{C_RESET}")
        # Let op: GEEN chat_response event hier — dat zou pas later
        # in main.py opgehaald worden, maar tegen die tijd bestaat dit
        # proces al niet meer (os.execv heeft het dan al vervangen).
        # De afscheidsboodschap gebeurt daarom rechtstreeks via print()
        # in reboot_manager.py, want dat verschijnt wél meteen.
        self.event_bus.publish("system:reboot", {})
        return True

    # ---------------------------------------------------------
    # Foutenlogboek (25 oktober 2026, vervolg op bug #46)
    # ---------------------------------------------------------
    # "laatste fouten" / "zijn er fouten" / "wis de fouten". Bewust STRIKT:
    # enkel complete korte zinnen, zodat een gewone zin met het woord
    # "fouten" ("ik maak veel fouten") nooit hierdoor gekaapt wordt.
    # Geen topic-event: dit is een technisch commando, geen gespreksonderwerp
    # voor Layer 2.
    _FOUTEN_WOORD = r"(?:fouten|foutmeldingen|foutenlog|foutlog|foutenlogboek)"
    _FOUTEN_TOON = (
        re.compile(rf"^(?:toon |laat |geef )?(?:me |mij )?(?:de |alle |mijn )?"
                   rf"(?:laatste |recente |nieuwe |technische )?{_FOUTEN_WOORD}"
                   rf"(?: zien| tonen)?$"),
        re.compile(rf"^(?:zijn er|waren er) (?:nog |recent |technische )?"
                   rf"{_FOUTEN_WOORD}(?: geweest| opgetreden| gebeurd)?$"),
        re.compile(rf"^heb je (?:nog |recent |technische )?{_FOUTEN_WOORD}(?: gehad)?$"),
        re.compile(rf"^welke (?:technische )?{_FOUTEN_WOORD} "
                   rf"(?:heb je|waren er|zijn er)(?: gehad| geweest| opgetreden)?$"),
    )
    _FOUTEN_WIS = (
        re.compile(rf"^(?:wis|verwijder|leeg|ruim op) (?:de |alle |mijn )?{_FOUTEN_WOORD}$"),
        re.compile(rf"^(?:de |alle )?{_FOUTEN_WOORD} (?:wissen|verwijderen|leegmaken)$"),
        re.compile(rf"^maak (?:de |het |mijn )?{_FOUTEN_WOORD} leeg$"),
    )

    def detect_handler_fouten(self, text):
        t = re.sub(r"\s+", " ", (text or "").lower().strip().rstrip("?!. ").strip())
        if not t:
            return False
        if any(p.match(t) for p in self._FOUTEN_WIS):
            dbg(f"{C_BLUE}→ handler_fouten (wissen){C_RESET}")
            self.event_bus.publish("intent_handler_fouten_wissen", {"text": text})
            return True
        if any(p.match(t) for p in self._FOUTEN_TOON):
            dbg(f"{C_BLUE}→ handler_fouten (tonen){C_RESET}")
            self.event_bus.publish("intent_handler_fouten", {"text": text})
            return True
        return False
    
    # ---------------------------------------------------------
    # Teach-flow
    # ---------------------------------------------------------
    def handle_teach(self, text):
        if not text.startswith("teach "):
            return False

        parts = text.split(maxsplit=2)
        if len(parts) != 3:
            return False

        # 1. teach <woord> noun/verb/adj
        if parts[2] in ("noun", "verb", "adj"):
            self.event_bus.publish("teach_pos", {
                "word": parts[1],
                "pos": parts[2]
            })
            return True

        # 2. teach <woord> <betekenis>
        self.event_bus.publish("teach_concept", {
            "word": parts[1],
            "meaning": parts[2]
        })
        return True

    # ---------------------------------------------------------
    # Example-flow (voorbeeldzin toevoegen)
    # ---------------------------------------------------------
    def handle_example(self, text):
        if not text.startswith("example "):
            return False

        parts = text.split(maxsplit=2)
        if len(parts) != 3:
            self.event_bus.publish("chat_response", {
                "text": "Gebruik: example <woord> <voorbeeldzin>"
            })
            return True

        word = parts[1]
        sentence = parts[2]

        # 24 december 2026: "example baan#2 <zin>" zet de zin bij betekenis 2
        # van baan. Zonder #n gaat de zin naar de eerste niet-afgewezen betekenis.
        payload = {"word": word, "sentence": sentence}
        m = re.match(r"^(.+)#(\d+)$", word)
        if m:
            payload["word"] = m.group(1)
            payload["sense_nr"] = int(m.group(2))

        self.event_bus.publish("teach_example", payload)
        return True

    # ---------------------------------------------------------
    # Preferences-flow (Fase 2: expliciet commando)
    # ---------------------------------------------------------
    @staticmethod
    def _splits_einddatum(rest):
        """
        Haalt een optionele 'per <datum>' van het einde van een
        'vergeet:'-commando af (punt 60e, 3 november 2026).

            'koffie per 2025-06-01'  -> ('koffie', '2025-06-01', None)
            'koffie per 01-06-2025'  -> ('koffie', '2025-06-01', None)
            'koffie'                 -> ('koffie', None, None)
            'koffie per 2999-01-01'  -> ('koffie', None, <foutmelding>)

        Alleen een 'per' gevolgd door iets dat op een datum lijkt telt
        als einddatum; 'vergeet: per se' blijft gewoon het woord
        'per se'. Datumformaten: JJJJ-MM-DD of DD-MM-JJJJ (ook met /).
        Een ongeldige of toekomstige datum geeft een foutmelding en er
        wordt dan niets beëindigd.
        """
        m = re.match(r"^(.*\S)\s+per\s+(\d{1,4}[-/]\d{1,2}[-/]\d{1,4})$", rest.strip(), flags=re.IGNORECASE)
        if not m:
            return rest.strip(), None, None
        woord, ruw = m.group(1).strip(), m.group(2).replace("/", "-")
        from datetime import datetime
        datum = None
        for formaat in ("%Y-%m-%d", "%d-%m-%Y"):
            try:
                datum = datetime.strptime(ruw, formaat)
                break
            except ValueError:
                continue
        if datum is None:
            return woord, None, (
                f"Die datum '{m.group(2)}' snap ik niet. Gebruik JJJJ-MM-DD of DD-MM-JJJJ, "
                f"bv. 'vergeet: {woord} per 2025-06-01'."
            )
        if datum.date() > datetime.now().date():
            return woord, None, "Die datum ligt in de toekomst. Een voorkeur kan alleen vanaf nu of eerder stoppen."
        return woord, datum.strftime("%Y-%m-%d"), None

    def handle_preference(self, text):
        """
        Herkent 'onthoud: ...' en 'vergeet: ...'. Dit is bewust dezelfde
        stijl als handle_teach() hierboven: een vaste prefix, splitsen,
        en rechtstreeks doorsturen -- geen patroonherkenning hier (dat
        is Fase 3, detect_preference()). Dit is de voorspelbare,
        expliciete route: wat Kevin letterlijk typt, wordt letterlijk
        opgeslagen.

        Voorbeelden:
            onthoud: ik drink graag koffie   -> positief, "koffie"
            onthoud: ik hou niet van kou     -> negatief, "kou"
            vergeet: kou                     -> verwijderd
            vergeet: kou per 2025-06-01      -> verwijderd, met 1 juni 2025
                                                als einddatum (punt 60e)
        """
        t = text.strip()
        tl = t.lower()

        # --- wis definitief: <woord> ---
        # Echt wissen (vergissing): huidige voorkeur EN historiek weg.
        # Voor "ik hou er niet meer van" is 'vergeet:' bedoeld (beeindigt).
        if tl.startswith("wis definitief:") or tl.startswith("wis definitief "):
            rest = t.split(":", 1)[1].strip() if ":" in t else t[len("wis definitief "):].strip()
            if not rest:
                self.event_bus.publish("chat_response", {
                    "text": "Gebruik: wis definitief: <woord>"
                })
                return True

            if self.kevin_profile:
                gewist = self.kevin_profile.wis_definitief(rest)
                if gewist:
                    self.event_bus.publish("chat_response", {
                        "text": f"Gewist: '{rest}' en alles wat ik erover bijhield is weg."
                    })
                else:
                    self.event_bus.publish("chat_response", {
                        "text": f"Ik had niets onthouden over '{rest}'."
                    })
            return True

        # --- vergeet: <woord> ---
        if tl.startswith("vergeet:") or tl.startswith("vergeet "):
            woord = t.split(":", 1)[1].strip() if ":" in t else t.split(maxsplit=1)[1].strip()
            if not woord:
                self.event_bus.publish("chat_response", {
                    "text": "Gebruik: vergeet: <woord>  (of: vergeet: <woord> per 2025-06-01)"
                })
                return True

            # Punt 60e (3 november 2026): optionele einddatum achteraan.
            woord, datum, fout = self._splits_einddatum(woord)
            if fout:
                self.event_bus.publish("chat_response", {"text": fout})
                return True

            if datum and self.kevin_profile:
                begin_fn = getattr(self.kevin_profile, "laatste_begindatum", None)
                begin = begin_fn(woord) if begin_fn else None
                if begin and datum < begin:
                    self.event_bus.publish("chat_response", {
                        "text": (
                            f"Ik heb '{woord}' pas sinds {begin} genoteerd, dus het kan niet "
                            f"al op {datum} gestopt zijn. Kies een datum vanaf {begin}."
                        )
                    })
                    return True

            if self.kevin_profile:
                if datum:
                    beeindigd = self.kevin_profile.beeindig_preference(woord, datum)
                else:
                    beeindigd = self.kevin_profile.beeindig_preference(woord)
                if beeindigd:
                    sinds = f" (geldt niet meer sinds {datum})" if datum else ""
                    self.event_bus.publish("chat_response", {
                        "text": (
                            f"Oké, ik reken '{woord}' niet meer mee{sinds}. Wil je het helemaal "
                            f"wissen, zeg dan: wis definitief: {woord}"
                        )
                    })
                else:
                    self.event_bus.publish("chat_response", {
                        "text": f"Ik had niets onthouden over '{woord}'."
                    })
            return True

        # --- onthoud: <zin> ---
        if tl.startswith("onthoud:") or tl.startswith("onthoud "):
            zin = t.split(":", 1)[1].strip() if ":" in t else t.split(maxsplit=1)[1].strip()
            if not zin:
                self.event_bus.publish("chat_response", {
                    "text": "Gebruik: onthoud: ik hou van <woord> / ik hou niet van <woord>"
                })
                return True

            grof_sentiment, woord = self._ontleed_voorkeur_zin(zin)
            if not woord:
                self.event_bus.publish("chat_response", {
                    "text": (
                        "Ik snap niet goed wat ik moet onthouden. Probeer bv.: "
                        "'onthoud: ik hou van koffie'"
                    )
                })
                return True

            sentiment = self._verfijn_sentiment(zin, grof_sentiment)

            if self.kevin_profile:
                self.kevin_profile.add_preference(woord, sentiment, bron="expliciet")
            return True

        return False

    def _ontleed_voorkeur_zin(self, zin):
        """
        Zeer eenvoudige, pure regex/string-herkenning van sentiment +
        onderwerp in een zin na 'onthoud:'. Bewust beperkt tot een
        handvol vaste patronen -- dit is 100% symbolisch (geen ML/LLM),
        maar heeft daardoor ook een eerlijke grens: een creatief
        geformuleerde zin die niet in een van deze patronen past, wordt
        gewoon niet herkend (geeft dan woord=None terug).

        Geeft terug: (sentiment, woord) -- sentiment is "positief" of
        "negatief", woord is None als niets herkend werd.
        """
        z = zin.strip().lower().rstrip(".!")

        negatieve_patronen = [
            "ik hou niet van ", "ik haat ", "ik lust geen ", "ik lust niet van ",
        ]
        for p in negatieve_patronen:
            if p in z:
                woord = z.split(p, 1)[1].strip()
                return "negatief", woord or None

        positieve_patronen = [
            "ik hou van ", "ik drink graag ", "ik eet graag ",
            "mijn favoriete ", "ik vind leuk ",
        ]
        for p in positieve_patronen:
            if p in z:
                woord = z.split(p, 1)[1].strip()
                # "mijn favoriete X is Y" -> we willen Y, niet "X is Y".
                # BUGFIX (26 juli 2026): deze "is"-check moet ENKEL bij
                # het "mijn favoriete "-patroon gebeuren, niet bij de
                # andere patronen. Was voorheen onvoorwaardelijk, waardoor
                # een zin als "ik hou van koffie maar het is niet mijn
                # favoriet" verkeerd afgekapt werd: de losse " is " in
                # "...maar het IS niet..." (een heel andere zins-
                # constructie dan "mijn favoriete X is Y") werd toch als
                # splitpunt gebruikt, en gooide daarbij "koffie" zelf weg
                # nog vóór _kap_woord_af() de kans kreeg iets te doen.
                if p == "mijn favoriete " and " is " in woord:
                    woord = woord.split(" is ", 1)[1].strip()
                woord = self._kap_woord_af(woord)
                return "positief", woord or None

        # "ik vind [onderwerp] [oordeel]" -- ANDERE zinsvorm dan
        # "ik vind leuk [onderwerp]" hierboven: hier komt het ONDERWERP
        # EERST, gevolgd door een los oordeelwoord verderop in de zin.
        # Ontdekt als gemist patroon via fallback_reflectie.py's
        # unmatched_intents.jsonl-analyse (21 september 2026) -- "ik
        # vind koffie eigenlijk wel oké maar niet top" werd voorheen
        # NERGENS herkend, viel gewoon door naar fallback i.p.v. als
        # voorkeur opgeslagen te worden. Het grove "positief"/"negatief"
        # hieronder wordt zoals altijd nog verfijnd door
        # _verfijn_sentiment() (leest de VOLLEDIGE zin, kan dus b.v.
        # "wel oké maar niet top" alsnog naar "neutraal_gemengd"
        # bijstellen) -- deze functie hier hoeft die nuance zelf niet
        # te vangen.
        if z.startswith("ik vind "):
            rest = z[len("ik vind "):].strip()
            if rest and not rest.startswith("leuk "):
                woorden_rest = rest.split()
                # Een lidwoord/aanwijzend voornaamwoord is nooit zelf
                # het onderwerp -- sla het over en pak het woord erna
                # (bv. "dit spelletje" -> "spelletje", "het weer" ->
                # "weer"). Bekende, aanvaarde grens: een bijvoeglijk
                # naamwoord ERTUSSEN ("de nieuwe cursus") wordt niet
                # herkend -- zou woordsoort-detectie vereisen, buiten
                # scope van deze gerichte uitbreiding.
                index_onderwerp = 0
                if woorden_rest and woorden_rest[0] in {"de", "het", "een", "dit", "die", "deze", "dat"}:
                    index_onderwerp = 1
                if index_onderwerp < len(woorden_rest):
                    onderwerp_kandidaat = woorden_rest[index_onderwerp]
                    oordeel_deel = " ".join(woorden_rest[index_onderwerp + 1:])

                    negatieve_oordelen = [
                        "niet leuk", "niet lekker", "niet oké", "niet ok",
                        "slecht", "vervelend", "niks", "niet goed", "niet mooi",
                    ]
                    positieve_oordelen = [
                        "leuk", "lekker", "oké", "ok", "goed", "fijn", "top", "mooi",
                    ]
                    # Negatieve oordelen EERST checken: "niet oké" bevat
                    # zelf de substring "oké", dus een positieve check
                    # zonder deze volgorde zou "niet oké" verkeerd als
                    # positief herkennen.
                    for oordeel in negatieve_oordelen:
                        if oordeel in oordeel_deel:
                            return "negatief", onderwerp_kandidaat or None
                    for oordeel in positieve_oordelen:
                        if oordeel in oordeel_deel:
                            return "positief", onderwerp_kandidaat or None

        return "positief", None

    # Signaalwoorden die typisch een nuance-bijzin inleiden (bugfix
    # 26 juli 2026): zonder dit werd bv. "ik hou van koffie maar het
    # is niet mijn favoriet" opgeslagen met het VOLLEDIGE restant van
    # de zin als "woord" ("koffie maar het is niet mijn favoriet")
    # i.p.v. enkel "koffie". Zodra een van deze signalen in de rest
    # van de zin voorkomt, snijden we het woord daar af. Bewust een
    # vaste, korte lijst -- 100% symbolisch, geen taalbegrip -- dus
    # zal niet elke mogelijke nuance-constructie vangen, maar dekt de
    # meest voorkomende gevallen.
    _AFKAP_SIGNALEN = [
        " maar ", " hoewel ", " al is ", " ook al ", " ondanks ",
        " toch niet ", " echter ", " niet altijd ", " niet mijn favoriet",
    ]

    def _kap_woord_af(self, woord):
        """
        Snijdt 'woord' af zodra een nuance-signaalwoord verschijnt (zie
        _AFKAP_SIGNALEN hierboven). Geeft het woord ongewijzigd terug
        als geen enkel signaal voorkomt.
        """
        laagste_index = len(woord)
        for signaal in self._AFKAP_SIGNALEN:
            idx = woord.find(signaal)
            if idx != -1 and idx < laagste_index:
                laagste_index = idx
        return woord[:laagste_index].strip()

    def _verfijn_sentiment(self, volledige_zin, grof_sentiment):
        """
        User Preferences, sentiment-nuance (26 juli 2026): geeft de
        VOLLEDIGE zin (niet enkel het losse woord) door aan
        sentiment_classifier.py, dat het grove positief/negatief-
        resultaat van _ontleed_voorkeur_zin() kan verfijnen naar
        "neutraal_gemengd" als de zin daarop wijst (bv. "koffie is wel
        oké maar niet mijn favoriet" -- de regex-patronen hierboven
        herkennen enkel WELK woord het onderwerp is en een grof
        sentiment, geen nuance).

        Geeft gewoon grof_sentiment terug als er geen classifier
        beschikbaar is (bv. nog geen model getraind) -- de nuance-
        verfijning is een bonus bovenop de werkende Fase 2/3-flow,
        nooit een vereiste ervoor.
        """
        if not self.sentiment_classifier:
            return grof_sentiment

        return self.sentiment_classifier.classificeer(
            volledige_zin, grof_sentiment=grof_sentiment
        )

    # ---------------------------------------------------------
    # Weerleg-flow (punt 1, verwijderpad concepts.json, 6 augustus 2026)
    # ---------------------------------------------------------
    def handle_weerleg(self, text):
        """
        Herkent 6 varianten voor het afwijzen/verwijderen van kennis
        (concepts.json) -- bewust een ANDER werkwoord dan 'vergeet:'
        (dat is al bezet door kevin_profile.py, voorkeuren van Kevin
        zelf, een compleet ander systeem). "weerleg" past inhoudelijk
        beter: het is het tegenovergestelde van teach/onthoud (die een
        bewering BEVESTIGEN), weerleg ONTKRACHT een bewering.

        Zelfde stijl als handle_teach()/handle_preference() hierboven:
        vaste prefix, splitsen, rechtstreeks doorsturen naar semantic.
        Geen patroonherkenning -- expliciet en voorspelbaar, want dit
        wijzigt bestaande kennis en mag nooit een gok zijn.

        Varianten (concept- en betekenis-vormen MOETEN voor de kale
        relatie-vorm gecheckt worden -- anders zou "weerleg concept:
        hond" fout matchen op het generieke "weerleg: <woord> <type>
        <target>"-patroon):
            weerleg concept: <woord>
                -> reject_concept(), ALLE senses ineens tombstoned
            verwijder definitief concept: <woord>
                -> hard_delete_concept(), heel het concept-record weg,
                   enkel mogelijk als alle senses al rejected zijn
            weerleg betekenis: <woord> <nummer>
                -> reject_sense(), tombstone
            verwijder definitief betekenis: <woord> <nummer>
                -> hard_delete_sense(), enkel mogelijk als die sense
                   al eerder geweerlegd (rejected) is
            weerleg: <woord> <relatie_type> <target>
                -> reject_relation(), tombstone (blijft zichtbaar,
                   reasoning negeert het voortaan)
            verwijder definitief: <woord> <relatie_type> <target>
                -> hard_delete_relation(), enkel mogelijk als die
                   relatie al eerder geweerlegd (rejected) is

        Voorbeelden:
            weerleg concept: verzonnenwoord
            verwijder definitief concept: verzonnenwoord
            weerleg betekenis: python 2
            verwijder definitief betekenis: python 2
            weerleg: hond is_a meubel
            verwijder definitief: hond is_a meubel
        """
        t = text.strip()
        tl = t.lower()

        if not self.semantic:
            if tl.startswith("weerleg") or tl.startswith("verwijder definitief"):
                self.event_bus.publish("chat_response", {
                    "text": "Ik kan nu geen kennis aanpassen, probeer later opnieuw."
                })
                return True
            return False

        # --- verwijder definitief concept: <woord> ---
        if tl.startswith("verwijder definitief concept:") or tl.startswith("verwijder definitief concept "):
            rest = t.split(":", 1)[1].strip() if ":" in t else t[len("verwijder definitief concept "):].strip()
            return self._verwerk_weerleg_concept(rest, hard=True)

        # --- weerleg concept: <woord> ---
        if tl.startswith("weerleg concept:") or tl.startswith("weerleg concept "):
            rest = t.split(":", 1)[1].strip() if ":" in t else t[len("weerleg concept "):].strip()
            return self._verwerk_weerleg_concept(rest, hard=False)

        # --- verwijder definitief betekenis: <woord> <nummer> ---
        if tl.startswith("verwijder definitief betekenis:") or tl.startswith("verwijder definitief betekenis "):
            rest = t.split(":", 1)[1].strip() if ":" in t else t[len("verwijder definitief betekenis "):].strip()
            return self._verwerk_weerleg_betekenis(rest, hard=True)

        # --- verwijder definitief: <woord> <relatie_type> <target> ---
        if tl.startswith("verwijder definitief:") or tl.startswith("verwijder definitief "):
            rest = t.split(":", 1)[1].strip() if ":" in t else t[len("verwijder definitief "):].strip()
            return self._verwerk_weerleg_relatie(rest, hard=True)

        # --- weerleg betekenis: <woord> <nummer> ---
        if tl.startswith("weerleg betekenis:") or tl.startswith("weerleg betekenis "):
            rest = t.split(":", 1)[1].strip() if ":" in t else t[len("weerleg betekenis "):].strip()
            return self._verwerk_weerleg_betekenis(rest, hard=False)

        # --- weerleg: <woord> <relatie_type> <target> ---
        if tl.startswith("weerleg:") or tl.startswith("weerleg "):
            rest = t.split(":", 1)[1].strip() if ":" in t else t[len("weerleg "):].strip()
            return self._verwerk_weerleg_relatie(rest, hard=False)

        return False

    @staticmethod
    def _splits_reden(rest):
        """
        Haalt een optioneel 'reden: ...'-deel van het einde van een
        weerleg-commando af (punt 60b, 3 november 2026).

            'hond is_a meubel reden: een hond is geen meubelstuk'
            -> ('hond is_a meubel', 'een hond is geen meubelstuk')

        Zonder 'reden:' komt (rest, "") terug, dus alle oude commando's
        werken ongewijzigd. Hoofdletters maken niet uit. De reden wordt
        in het audit_log bewaard (reject_sense/-concept/-relation
        accepteerden al een reason, maar kregen er nooit een).
        """
        m = re.search(r"\s+reden\s*:\s*", rest, flags=re.IGNORECASE)
        if not m:
            return rest, ""
        return rest[:m.start()].strip(), rest[m.end():].strip()

    def _verwerk_weerleg_concept(self, rest, hard):
        """
        Verwacht 'rest' als één enkel woord, bv. 'verzonnenwoord'.
        Werkt op het HELE concept -- alle senses ineens (en daarmee
        impliciet ook alle relaties eronder, want get_relations()
        negeert alles onder een rejected sense sowieso al).
        """
        rest, reden = self._splits_reden(rest)
        woord = rest.strip().lower()
        if not woord or " " in woord:
            voorbeeld = "verwijder definitief concept: verzonnenwoord" if hard else "weerleg concept: verzonnenwoord"
            self.event_bus.publish("chat_response", {
                "text": f"Gebruik: {voorbeeld}"
            })
            return True

        if not self.semantic.get_senses(woord):
            self.event_bus.publish("chat_response", {
                "text": f"Ik ken '{woord}' niet."
            })
            return True

        if hard:
            gelukt = self.semantic.hard_delete_concept(woord)
            if gelukt:
                self.event_bus.publish("chat_response", {
                    "text": f"Verwijderd: '{woord}' bestaat niet meer in mijn kennis."
                })
            else:
                self.event_bus.publish("chat_response", {
                    "text": (
                        f"Ik kon '{woord}' niet definitief verwijderen -- "
                        "weerleg eerst alle betekenissen met 'weerleg concept: ...' voor je het definitief verwijdert."
                    )
                })
        else:
            aantal = self.semantic.reject_concept(woord, reden)
            if aantal:
                self.event_bus.publish("chat_response", {
                    "text": f"Genoteerd, ik reken niets meer van '{woord}' mee ({aantal} betekenis{'sen' if aantal != 1 else ''} geweerlegd)." + (" Reden bewaard." if reden else "")
                })
            else:
                self.event_bus.publish("chat_response", {
                    "text": f"'{woord}' was al volledig geweerlegd, er was niets meer aan te passen."
                })
        return True

    def _verwerk_weerleg_relatie(self, rest, hard):
        """
        Verwacht 'rest' in de vorm '<woord> <relatie_type> <target>',
        bv. 'hond is_a meubel'. Zoekt zelf de juiste sense_id op (de
        sense met de hoogste confidence die deze relatie draagt) --
        Kevin hoeft geen sense_id te kennen, enkel het woord.
        """
        rest, reden = self._splits_reden(rest)
        delen = rest.split(maxsplit=2)
        if len(delen) != 3:
            voorbeeld = "verwijder definitief: hond is_a meubel" if hard else "weerleg: hond is_a meubel"
            self.event_bus.publish("chat_response", {
                "text": f"Gebruik: {voorbeeld}"
            })
            return True

        woord, relatie_type, target = delen
        woord = woord.lower().strip()
        target = target.lower().strip()

        senses = self.semantic.get_senses(woord)
        if not senses:
            self.event_bus.publish("chat_response", {
                "text": f"Ik ken '{woord}' niet."
            })
            return True

        # Zoek de sense die deze specifieke relatie draagt. Bij
        # meerdere kandidaten (zelfde relatie op 2+ senses, zeldzaam)
        # wordt gewoon de eerste gevonden gebruikt -- een edge case die
        # in de praktijk bijna nooit voorkomt gezien add_relation()'s
        # eigen duplicate-check al per sense werkt.
        gevonden_sense_id = None
        for s in senses:
            for rel in s.get("relations", []):
                if rel.get("type") == relatie_type and rel.get("target") == target:
                    gevonden_sense_id = s.get("sense_id")
                    break
            if gevonden_sense_id:
                break

        if not gevonden_sense_id:
            self.event_bus.publish("chat_response", {
                "text": f"Ik ken de relatie '{woord} {relatie_type} {target}' niet."
            })
            return True

        if hard:
            gelukt = self.semantic.hard_delete_relation(woord, gevonden_sense_id, relatie_type, target)
            if gelukt:
                self.event_bus.publish("chat_response", {
                    "text": f"Verwijderd: '{woord} {relatie_type} {target}' bestaat niet meer."
                })
            else:
                self.event_bus.publish("chat_response", {
                    "text": (
                        f"Ik kon '{woord} {relatie_type} {target}' niet definitief verwijderen -- "
                        "weerleg deze relatie eerst met 'weerleg: ...' voor je hem definitief verwijdert."
                    )
                })
        else:
            resultaat = self.semantic.reject_relation(woord, gevonden_sense_id, relatie_type, target, reden)
            if resultaat:
                self.event_bus.publish("chat_response", {
                    "text": f"Genoteerd, ik reken '{woord} {relatie_type} {target}' niet meer mee." + (" Reden bewaard." if reden else "")
                })
            else:
                self.event_bus.publish("chat_response", {
                    "text": f"Ik kon '{woord} {relatie_type} {target}' niet weerleggen."
                })
        return True

    def _verwerk_weerleg_betekenis(self, rest, hard):
        """
        Verwacht 'rest' in de vorm '<woord> <nummer>', bv. 'python 2'.
        Nummer verwijst naar de positie in get_senses() (1-indexed),
        zelfde volgorde als concept_overview.py en
        handle_sense_voorkeur() al tonen -- Kevin ziet dat nummer dus
        al ergens in een eerder antwoord staan.
        """
        rest, reden = self._splits_reden(rest)
        delen = rest.rsplit(maxsplit=1)
        if len(delen) != 2 or not delen[1].isdigit():
            voorbeeld = "verwijder definitief betekenis: python 2" if hard else "weerleg betekenis: python 2"
            self.event_bus.publish("chat_response", {
                "text": f"Gebruik: {voorbeeld}"
            })
            return True

        woord, nummer_str = delen
        woord = woord.lower().strip()
        nummer = int(nummer_str)

        senses = self.semantic.get_senses(woord)
        if not senses:
            self.event_bus.publish("chat_response", {
                "text": f"Ik ken '{woord}' niet."
            })
            return True

        idx = nummer - 1
        if not (0 <= idx < len(senses)):
            self.event_bus.publish("chat_response", {
                "text": f"Dat nummer kende ik niet voor '{woord}'."
            })
            return True

        sense_id = senses[idx].get("sense_id")

        if hard:
            gelukt = self.semantic.hard_delete_sense(woord, sense_id)
            if gelukt:
                self.event_bus.publish("chat_response", {
                    "text": f"Verwijderd: betekenis {nummer} van '{woord}' bestaat niet meer."
                })
            else:
                self.event_bus.publish("chat_response", {
                    "text": (
                        f"Ik kon betekenis {nummer} van '{woord}' niet definitief verwijderen -- "
                        "weerleg deze betekenis eerst met 'weerleg betekenis: ...' voor je hem definitief verwijdert."
                    )
                })
        else:
            resultaat = self.semantic.reject_sense(woord, sense_id, reden)
            if resultaat:
                self.event_bus.publish("chat_response", {
                    "text": f"Genoteerd, ik reken betekenis {nummer} van '{woord}' niet meer mee." + (" Reden bewaard." if reden else "")
                })
            else:
                self.event_bus.publish("chat_response", {
                    "text": f"Ik kon betekenis {nummer} van '{woord}' niet weerleggen."
                })
        return True

    # ---------------------------------------------------------
    # Sense-voorkeur commando (Bug #10-fix, stap 7)
    # ---------------------------------------------------------
    def handle_sense_voorkeur(self, text):
        """
        Herkent 'onthoud sense <woord>'. Start een korte, lokale
        vraag-flow (net als RelationFlowEngine in semantic.py, maar
        hier volledig binnen intent_router.py): Nova toont de
        genummerde lijst van senses voor dat woord, en wacht op een
        nummer als antwoord (afgehandeld door
        _verwerk_pending_sense_voorkeur()).

        Bewust een NUMMER laten kiezen i.p.v. te proberen vrije tekst
        ("de slang") te matchen met een definitie -- dat laatste zou
        een eigen stuk tekstherkenning vergen en is foutgevoeliger.
        Zelfde soort keuze als _ask_sense_choice() in semantic.py al
        maakt voor de relatie-flow.

        Voorbeeld:
            onthoud sense python
            -> "Welke betekenis van 'python' bedoel je meestal?
                1. een programmeertaal
                2. Een python is een grote, niet-giftige slang..."
            Kevin antwoordt: 2
            -> voorkeur opgeslagen, python -> python#2
        """
        t = text.strip()
        tl = t.lower()

        if not (tl.startswith("onthoud sense ") or tl.startswith("onthoud betekenis ")):
            return False

        prefix_lengte = len("onthoud sense ") if tl.startswith("onthoud sense ") else len("onthoud betekenis ")
        woord = t[prefix_lengte:].strip().rstrip(".!?")

        if not woord:
            self.event_bus.publish("chat_response", {
                "text": "Gebruik: onthoud sense <woord>, bv. 'onthoud sense python'"
            })
            return True

        if not self.semantic:
            self.event_bus.publish("chat_response", {
                "text": "Ik kan nu geen betekenissen opzoeken, probeer later opnieuw."
            })
            return True

        senses = self.semantic.get_senses(woord)
        echte_senses = [s for s in senses if s.get("definition") != "unknown"]

        if len(echte_senses) < 2:
            self.event_bus.publish("chat_response", {
                "text": f"Ik ken '{woord}' niet met meerdere betekenissen, dus er is niets om te kiezen."
            })
            return True

        lines = [f"Welke betekenis van '{woord}' bedoel je meestal?"]
        for i, s in enumerate(echte_senses, start=1):
            lines.append(f"{i}. {s.get('definition')}")
        lines.append("Antwoord met het nummer.")

        self._pending_sense_voorkeur = {
            "woord": woord,
            "senses": echte_senses,
        }

        self.event_bus.publish("chat_response", {"text": "\n".join(lines)})
        return True

    def _verwerk_pending_sense_voorkeur(self, text):
        """
        Wordt aangeroepen VOORDAT de normale intent-routing draait,
        enkel als self._pending_sense_voorkeur niet None is (dus vlak
        na handle_sense_voorkeur() de vraag stelde). Verwacht een kaal
        nummer als antwoord.

        Geeft True terug als het bericht als antwoord behandeld is
        (normale routing dus NIET meer draait), anders False.
        """
        if self._pending_sense_voorkeur is None:
            return False

        t = text.strip()

        if not t.isdigit():
            self.event_bus.publish("chat_response", {
                "text": "Antwoord met enkel het nummer van de betekenis die je bedoelt."
            })
            return True  # Vraag blijft open staan, geen normale routing

        nummer = int(t)
        senses = self._pending_sense_voorkeur["senses"]
        woord = self._pending_sense_voorkeur["woord"]

        if nummer < 1 or nummer > len(senses):
            self.event_bus.publish("chat_response", {
                "text": f"Kies een nummer tussen 1 en {len(senses)}."
            })
            return True  # Vraag blijft open staan

        gekozen_sense_id = senses[nummer - 1]["sense_id"]

        if self.kevin_profile:
            self.kevin_profile.set_sense_voorkeur(woord, gekozen_sense_id)
            self.event_bus.publish("chat_response", {
                "text": f"Oké, ik onthoud dat je met '{woord}' meestal betekenis {nummer} bedoelt."
            })
        else:
            self.event_bus.publish("chat_response", {
                "text": "Ik kan dit nu niet opslaan (kevin_profile niet beschikbaar)."
            })

        self._pending_sense_voorkeur = None
        return True

    # ---------------------------------------------------------
    # Preferences-flow (Fase 3: automatische patroonherkenning)
    # ---------------------------------------------------------
    def detect_preference(self, text):
        """
        Automatische tegenhanger van handle_preference() hierboven --
        zelfde patroonlijst (via _ontleed_voorkeur_zin), maar zonder dat
        Kevin het expliciete 'onthoud:'-commando hoeft te typen. Volgt
        exact de conventie van detect_weather()/detect_math() hierboven:
        herkent een patroon, publiceert een event, geeft True terug.
        Geeft False terug (of valt stil door) als niets herkend wordt --
        _emit_topic() gebeurt dan NIET, dat doet route() zelf al via de
        intent-tabel.

        Bewuste symbolische grens (zie ook memory_user_preferences_
        roadmap.md, sectie EERLIJKHEID): dit is dezelfde beperkte
        patroonlijst als de expliciete route, dus dezelfde kans dat een
        creatief geformuleerde zin gemist wordt. Dat is de bewuste prijs
        van 100% symbolisch werken zonder taalmodel -- beter een patroon
        missen dan een verkeerd sentiment vastleggen.

        LET OP: dit publiceert 'intent_preference_detected' i.p.v.
        rechtstreeks kevin_profile.add_preference() aan te roepen, in
        tegenstelling tot handle_preference(). Reden: bij een impliciete
        (niet-expliciete) uitspraak wil je typisch een lagere
        confidence/andere bron ("automatisch" i.p.v. "expliciet") EN wil
        je response_engine.py de kans geven om dit natuurlijk te
        bevestigen in de tone-pipeline, i.p.v. hier al stilzwijgend op
        te slaan. Het opslaan zelf gebeurt in _on_preference_detected()
        verderop, die op dit event subscribet.
        """
        t = text.strip()
        tl = t.lower()

        # Vermijd dubbel werk: zinnen die al met 'onthoud:'/'vergeet:'
        # beginnen zijn al door handle_preference() afgehandeld (die
        # stap staat vóór de intent-tabel in route()), dus komen hier
        # normaal nooit aan -- deze check is een extra vangnet.
        if tl.startswith("onthoud") or tl.startswith("vergeet"):
            return False

        grof_sentiment, woord = self._ontleed_voorkeur_zin(t)
        if not woord:
            return False

        dbg(f"{C_BLUE}→ preference (automatisch): '{woord}' = {grof_sentiment}{C_RESET}")
        self.event_bus.publish("intent_preference_detected", {
            "woord": woord,
            "sentiment": grof_sentiment,
            "volledige_zin": t,
        })
        return True

    def _on_preference_detected(self, data):
        """
        Subscriber op 'intent_preference_detected' (zie detect_preference()
        hierboven). Slaat de gevonden voorkeur effectief op met
        bron="automatisch" -- lagere confidence dan het expliciete
        'onthoud:'-commando (bron="expliciet"), conform de data-structuur
        in memory_user_preferences_roadmap.md.

        Verfijnt eerst het grove sentiment via sentiment_classifier.py
        (zie _verfijn_sentiment()) -- zelfde nuance-stap als
        handle_preference() voor het expliciete commando.
        """
        if not self.kevin_profile:
            return

        sentiment = self._verfijn_sentiment(data["volledige_zin"], data["sentiment"])
        self.kevin_profile.add_preference(
            data["woord"], sentiment, bron="automatisch"
        )

    # ---------------------------------------------------------
    # Preferences-flow (Fase 4: voorkeuren OPVRAGEN in gesprek)
    # ---------------------------------------------------------
    # Vaste woordenlijsten voor categorie-specifieke vragen. Bewust
    # klein en plat gehouden (geen semantic.py-koppeling) -- dit is
    # een eenvoudige lookup-tabel, geen taalbegrip. Uitbreidbaar door
    # gewoon woorden toe te voegen aan de sets.
    _DRANK_WOORDEN = {"koffie", "thee", "water", "cola", "melk", "sap", "wijn", "bier"}
    _ETEN_WOORDEN = {"pizza", "pasta", "salade", "friet", "soep", "brood"}

    def detect_preference_query(self, text):
        """
        Herkent vragen die het profiel OPVRAGEN, in twee smaken:

        1. Categorie-specifiek: "wat kan ik drinken?" / "wat zou ik
           kunnen eten?" -- kijkt enkel naar voorkeuren die in de
           _DRANK_WOORDEN/_ETEN_WOORDEN-lijst voorkomen.
        2. Breed profiel-overzicht: "wat weet je over mij?" / "wat
           vind ik leuk?" -- dumpt het volledige voorkeuren/afkeuren-
           profiel in één zin.

        100% symbolisch: vaste triggerzinnen + een vaste woordenlijst-
        lookup, geen vrije tekstinterpretatie. Net als detect_weather()
        hierboven, geen _emit_topic() hier -- dat doet de intent-tabel
        zelf al (zie _build_intent_tabel_deel2()).

        Publiceert 'layer4_response' i.p.v. rechtstreeks 'chat_response',
        zodat het antwoord nog door de volledige tone-pipeline gaat
        (emotie/personality/expressie) -- zelfde route als weather.py/
        math.py/time.py, zie nova_state.md sectie over layer4_response.
        """
        if not self.kevin_profile:
            return False

        t = text.lower().strip().rstrip("?.")

        drink_triggers = [
            "wat kan ik drinken", "wat zou ik kunnen drinken",
            "wat kan ik best drinken", "wat drink ik graag",
        ]
        eet_triggers = [
            "wat kan ik eten", "wat zou ik kunnen eten",
            "wat kan ik best eten", "wat eet ik graag",
        ]
        breed_triggers = [
            "wat weet je over mij", "wat weet je van mij",
            "wat vind ik leuk", "wat hou ik van", "wat zijn mijn voorkeuren",
            "wat weet je over kevin",
        ]

        if any(trig in t for trig in drink_triggers):
            dbg(f"{C_BLUE}→ preference_query (drinken){C_RESET}")
            tekst = self._antwoord_categorie_vraag(self._DRANK_WOORDEN, "drinkt")
            self.event_bus.publish("layer4_response", {"text": tekst})
            return True

        if any(trig in t for trig in eet_triggers):
            dbg(f"{C_BLUE}→ preference_query (eten){C_RESET}")
            tekst = self._antwoord_categorie_vraag(self._ETEN_WOORDEN, "eet")
            self.event_bus.publish("layer4_response", {"text": tekst})
            return True

        if any(trig in t for trig in breed_triggers):
            dbg(f"{C_BLUE}→ preference_query (volledig profiel){C_RESET}")
            tekst = self._antwoord_volledig_profiel()
            self.event_bus.publish("layer4_response", {"text": tekst})
            return True

        return False

    def _antwoord_categorie_vraag(self, categorie_woorden, werkwoord):
        """
        Bouwt een antwoord voor een categorie-specifieke vraag (drinken/
        eten). Kiest willekeurig tussen alle matches als er meerdere
        zijn -- geen voorkeur voor expliciet/automatisch of hoogste
        aantal_keer_genoemd, dat is bewust simpel gehouden voor deze
        eerste versie.
        """
        import random
        alles = self.kevin_profile.get_all_preferences()
        matches = [w for w in alles["voorkeuren"] if w in categorie_woorden]

        if not matches:
            return f"Ik weet nog niet wat je graag {werkwoord}, je hebt me dat nog niet verteld."

        gekozen = random.choice(matches)
        return f"{gekozen.capitalize()} misschien? Je gaf eerder aan dat je dat graag {werkwoord}."

    def _antwoord_volledig_profiel(self):
        """
        Bouwt een antwoord dat het volledige profiel samenvat in één
        zin. Toont enkel de woorden zelf (geen bron/aantal-details --
        dat zou de zin onleesbaar maken), gescheiden door komma's.
        """
        alles = self.kevin_profile.get_all_preferences()
        voorkeuren = list(alles["voorkeuren"].keys())
        afkeuren = list(alles["afkeuren"].keys())

        if not voorkeuren and not afkeuren:
            return "Ik weet eigenlijk nog niet zoveel over je voorkeuren -- vertel gerust iets!"

        delen = []
        if voorkeuren:
            delen.append("je houdt van " + ", ".join(voorkeuren))
        if afkeuren:
            delen.append("je houdt niet van " + ", ".join(afkeuren))

        return "Voor zover ik weet: " + " en ".join(delen) + "."

    # ---------------------------------------------------------
    # Definition
    # ---------------------------------------------------------
    def _kap_definitie_woord(self, word):
        """
        Haalt het eigenlijke woord uit een definitievraag met context erachter:
        "wat is kraan lekken" of "wat is de kraan in de keuken" -> "kraan".

        Alleen als de VOLLEDIGE tekst geen bekend woord is, maar het begin ervan
        wel en dat begin meerdere betekenissen heeft (daar helpen de
        signaalwoorden uit de rest van de zin). Eenduidige woorden en
        onbekende zinnen blijven ongewijzigd, zodat de Wikipedia-fallback
        voor onbekende woorden blijft werken. De volledige zin gaat
        elders al als context mee (t.split()).
        """
        if not self.semantic or " " not in word:
            return word

        def echte_senses(w):
            try:
                return [
                    s for s in self.semantic.get_senses(w)
                    if s.get("definition") != "unknown" and s.get("status") != "rejected"
                ]
            except Exception:
                return []

        if echte_senses(word):
            return word
        delen = word.split()
        for aantal in range(len(delen) - 1, 0, -1):
            kandidaat = " ".join(delen[:aantal])
            if len(echte_senses(kandidaat)) > 1:
                return kandidaat
        return word

    # Eenvoudige definitie-achtige vragen: (prefixen, lidwoord strippen?,
    # label voor de debugregel, event, topic-voorvoegsel of None).
    # De volgorde is de volgorde waarin ze vroeger na elkaar gecontroleerd
    # werden; de eerste treffer wint.
    #
    # Wat zijn de oorzaken/gevolgen van X (Fase 8.1, 11 oktober 2026):
    # vroeger gaf "wat veroorzaakt X" de GEVOLGEN terug (verkeerde richting),
    # zie on_causes() in chat.py. Die twee hebben een Layer 2-topic per woord
    # (zelfde patroon als "definitie_<woord>"); de vlag _topic_al_ge_emit
    # voorkomt dat route() hierna ook nog het verouderde definitie-topic emit.
    _DEFINITIE_TAKKEN = [
        (["wat zijn synoniemen van ", "wat is een synoniem van ", "synoniemen van ",
          "wat is het synoniem van ", "wat is een ander woord voor ", "ander woord voor "],
         False, "synoniem", "intent_synonym", None),
        (["wat is het tegenovergestelde van ", "wat zijn antoniemen van ", "tegendeel van "],
         False, "antoniem", "intent_antonym", None),
        (["waarvoor gebruik je ", "waarvoor is ", "waarvoor dient "],
         True, "used_for", "intent_used_for", None),
        (["wat veroorzaakt ", "wat zorgt voor ", "wat leidt tot "],
         True, "causes = oorzaken van", "intent_causes", "oorzaken"),
        (["wat zijn de gevolgen van ", "wat zijn gevolgen van ",
          "wat is het gevolg van ", "waartoe leidt ", "waartoe leiden "],
         True, "effects = gevolgen van", "intent_effects", "gevolgen"),
        (["wat zijn eigenschappen van ", "wat zijn kenmerken van "],
         False, "properties", "intent_properties", None),
        (["waarop lijkt ", "waar lijkt ", "wat lijkt op ", "wat hoort bij "],
         True, "related_to", "intent_related_to", None),
        (["wiki ", "leer wikipedia ", "zoek op "],
         True, "wiki opzoeken", "intent_wiki", None),
    ]

    # Andere/aanvullende betekenis opvragen (vervolgpunt uit bug #27,
    # 31 juli 2026): een natuurlijke vervolgzin op een eerdere "wat
    # is X"-vraag, geen los commando. STARTSWITH-matching op een kernzin
    # (bugfix bij live-testen, 31 juli 2026), met het woord ERNA optioneel
    # (na "van "/"voor "). Als het woord expliciet genoemd wordt, heeft dat
    # voorrang op _laatste_definitie_woord.
    _ANDERE_BETEKENIS_KERNZINNEN = [
        "zijn er nog andere betekenissen",
        "zijn er andere betekenissen",
        "zijn er nog betekenissen",
        "zijn er betekenissen",
        "heeft dat nog andere betekenissen",
        "heeft het nog andere betekenissen",
        "andere betekenissen",
        "andere betekenis",
        "nog andere betekenissen",
        "nog betekenissen",
        "wat betekent het nog meer",
        "wat betekent dat nog meer",
        "wat betekent het nog",
        "wat betekend het nog",
    ]

    # "Wat weet je allemaal over X" (1 augustus 2026): overzicht van ALLE
    # bestaande kennis over een woord.
    _OVERVIEW_PREFIXEN = [
        "wat weet je allemaal over ",
        "wat weet je over ",
        "wat weet je van ",
        "vertel me alles over ",
        "vertel alles over ",
    ]
    # Vragen over Kevin of Nova zelf zijn geen woord-opzoeking:
    # "wat weet je over mij" hoort bij detect_preference_query().
    _PERSOONLIJKE_WOORDEN = {"mij", "me", "kevin", "jezelf", "jou", "jouzelf", "ons"}

    # Definitievragen
    _DEFINITIE_PREFIXEN = [
        "wat is ",
        "wat zijn ",
        "wat betekent ",
        "wat betekend ",
        "betekent ",
        "betekend ",
        "definieer ",
        "definieer: ",
        "definitie van ",
    ]

    @staticmethod
    def _rest_na_prefix(t, prefixen):
        """Geeft de tekst na het eerste prefix dat past (zonder "?."
        achteraan), of None als er geen enkel prefix past."""
        for p in prefixen:
            if t.startswith(p):
                return t[len(p):].strip().rstrip("?.")
        return None

    @staticmethod
    def _zonder_lidwoord(word):
        for art in ["de ", "het ", "een "]:
            if word.startswith(art):
                return word[len(art):].strip()
        return word

    def detect_definition(self, text):
        t = text.lower().strip()

        for stap in (self._def_eenvoudig, self._def_andere_betekenis,
                     self._def_overzicht, self._def_vergelijking,
                     self._def_definitievraag):
            resultaat = stap(t, text)
            if resultaat is not None:
                return resultaat
        return False

    # Elke _def_*-stap geeft True (afgehandeld), False (meteen False teruggeven)
    # of None (past niet, probeer de volgende stap).

    def _def_eenvoudig(self, t, text):
        for prefixen, lidwoord, label, event, topic in self._DEFINITIE_TAKKEN:
            word = self._rest_na_prefix(t, prefixen)
            if word is None:
                continue
            if lidwoord:
                word = self._zonder_lidwoord(word)
            dbg(f"{C_BLUE}→ definition ({label}): '{word}'{C_RESET}")
            if topic:
                self._emit_topic(f"{topic}_{word}" if word else topic, bron="detect", concept=word or None)
                self._topic_al_ge_emit = True
            self.event_bus.publish(event, {"word": word})
            return True
        return None

    def _def_andere_betekenis(self, t, text):
        for kernzin in self._ANDERE_BETEKENIS_KERNZINNEN:
            if t == kernzin or t.startswith(kernzin):
                rest = t[len(kernzin):].strip().rstrip("?.")
                woord = None
                # Bugfix (8 augustus 2026, live ontdekt door Kevin): rest is
                # al .strip()'t, dus "van "/"voor " moet ZONDER voorloop-
                # spatie gecheckt worden; anders viel het woord altijd stil
                # terug op _laatste_definitie_woord.
                for koppel in ["van ", "voor "]:
                    if rest.startswith(koppel):
                        woord = rest[len(koppel):].strip()
                        break
                if not woord:
                    woord = getattr(self, "_laatste_definitie_woord", None)

                if not woord:
                    dbg(f"{C_BLUE}→ definition (andere_betekenis: geen woord bekend){C_RESET}")
                    self.event_bus.publish("chat_response", {
                        "text": "Waarvan wil je andere betekenissen weten? "
                                "Vraag eerst even 'wat is <woord>'."
                    })
                    return True

                # Eigen Layer 2-topic (1 augustus 2026): "zijn er nog andere
                # betekenissen" is een eigen gedragspatroon; de vlag
                # voorkomt dat route() ALSNOG het generieke
                # "definitie_<woord>" emit.
                dbg(f"{C_BLUE}→ definition (andere_betekenis): '{woord}'{C_RESET}")
                self._emit_topic(f"andere_betekenis_{woord}", bron="detect", concept=woord)
                self._topic_al_ge_emit = True
                self.event_bus.publish("intent_wiki_andere_betekenis", {"word": woord})
                return True
        return None

    def _def_overzicht(self, t, text):
        for p in self._OVERVIEW_PREFIXEN:
            if t.startswith(p):
                woord = self._zonder_lidwoord(t[len(p):].strip().rstrip("?."))
                if woord in self._PERSOONLIJKE_WOORDEN:
                    continue
                # Eigen Layer 2-topic (1 augustus 2026), zelfde redenering
                # als bij de andere-betekenis-tak.
                dbg(f"{C_BLUE}→ definition (concept_overview): '{woord}'{C_RESET}")
                self._emit_topic(f"concept_overview_{woord}" if woord else "concept_overview", bron="detect", concept=woord or None)
                self._topic_al_ge_emit = True
                self.event_bus.publish("intent_concept_overview", {"word": woord})
                return True
        return None

    def _def_vergelijking(self, t, text):
        # MOETEN vóór de brede "wat is "-prefixlijst staan, anders vangt
        # die de zin al af (live ontdekt 8 augustus 2026).
        #
        # Vergelijking ("wat is het verschil tussen X en Y") — idee #6 uit
        # reasoning_engine_ideeen_roadmap.md.
        m = re.match(r"wat\s+is\s+het\s+verschil\s+tussen\s+(\w+)\s+en\s+([\w\s]+)", t)
        if m:
            dbg(f"{C_BLUE}→ definition (compare_concepts): '{m.group(1).strip()}' -> '{m.group(2).strip()}'{C_RESET}")
            self.event_bus.publish("intent_compare_concepts", {
                "word_a": m.group(1).strip(),
                "word_b": m.group(2).strip()
            })
            return True

        # Bruggen-woorden ("wat hebben X en Y gemeen") — Layer 1
        # find_bridge(), gekoppeld 9 augustus 2026. BEWUST GEEN duplicaat
        # van compare_concepts: dat vergelijkt FORMELE semantic-kennis
        # (is_a/part_of/...), dit STATISTISCHE co-occurrence uit Layer 1
        # (zie nova_state.md, punt 6b).
        m = re.match(r"wat\s+hebben\s+(\w+)\s+en\s+([\w\s]+?)\s+gemeen", t)
        if m:
            dbg(f"{C_BLUE}→ definition (bridge_query): '{m.group(1).strip()}' -> '{m.group(2).strip()}'{C_RESET}")
            self.event_bus.publish("intent_bridge_query", {
                "word_a": m.group(1).strip(),
                "word_b": m.group(2).strip()
            })
            return True
        return None

    def _def_definitievraag(self, t, text):
        for p in self._DEFINITIE_PREFIXEN:
            if t.startswith(p):
                word = t[len(p):].strip().rstrip("?.")
                if not word:
                    return False
                word = self._zonder_lidwoord(word)

                # Context achter het woord ("kraan lekken", "kraan in de
                # keuken"): het woord zelf bepalen, de rest van de zin
                # blijft als context (t.split()) beschikbaar voor de
                # signaalwoorden van meerduidige woorden.
                word = self._kap_definitie_woord(word)

                # Per-woord-timing (Layer 2-koppeling): het herkende woord
                # bewaren, zodat route() straks een woord-specifiek topic
                # kan publiceren i.p.v. het vaste "definitie". Alleen HIER
                # gezet, ongewijzigd voor alle andere intents.
                self._laatste_definitie_woord = word

                if self._def_betekenis_keuze(word, t, text):
                    return True
                if self._def_layer4(word, t):
                    return True

                dbg(f"{C_BLUE}→ definition (oude route/wikipedia-fallback): '{word}'{C_RESET}")
                self.event_bus.publish("intent_definition", {
                    "text": text,
                    "word": word
                })
                return True
        return None

    def _def_betekenis_keuze(self, word, t, text):
        """Meerduidig woord (30 oktober 2026): heeft het woord meerdere
        betekenissen en geeft de zin geen aanwijzing, dan slaan we Layer 4
        over en laat ChatModule vragen welke betekenis bedoeld is. We sturen
        WEL intent_definition, met de extra aanduiding "betekenis_keuze"."""
        keuzes = None
        if self.semantic and hasattr(self.semantic, "get_betekenis_keuzes"):
            try:
                keuzes = self.semantic.get_betekenis_keuzes(word, t.split())
            except Exception:
                keuzes = None
        if isinstance(keuzes, tuple):
            dbg(f"{C_BLUE}→ definition (meerduidig, keuzevraag): '{word}'{C_RESET}")
            self.event_bus.publish("intent_definition", {
                "text": text,
                "word": word,
                "betekenis_keuze": True
            })
            return True
        return False

    def _def_response_style(self):
        """Werkpunt 9.5 (27 juli 2026): response_style opvragen bij Layer 5
        (context_manager), met "normaal" als veilige standaardwaarde als
        Layer 5 nog niet geladen is of er iets misgaat. context_manager wordt
        nooit als argument doorgegeven aan IntentRouter, dus we halen het
        op via event_bus.modules."""
        try:
            ctx_mgr = self.event_bus.modules.get("context_manager")
            if ctx_mgr is not None:
                return ctx_mgr.get_current().get("response_style", "normaal")
        except Exception:
            pass
        return "normaal"

    def _def_layer4(self, word, t):
        """Layer 4 (response_engine) EERST proberen: die combineert semantic
        + word_associations + pattern_matcher tot één antwoord. Alleen als
        Layer 4 zelf niets vond (confidence <= 0.2, zijn "weet ik niet"-
        geval) vallen we terug op de oude route via chat.py's
        intent_definition, want DIE heeft nog de automatische Wikipedia-
        fallback die Layer 4 niet heeft.
        LET OP (Fase 7): we publiceren "layer4_response" i.p.v. rechtstreeks
        "chat_response", zodat de tekst nog door response_pipeline.py's
        tone-keten loopt (emotie/tone/expression_injector)."""
        response_engine = self.event_bus.modules.get("response_engine")
        if response_engine is None:
            return False
        # Bug #10-fix: de volledige vraagzin (t) meegeven als context, zodat
        # response_engine bij meerduidige woorden de juiste sense herkent.
        resultaat = response_engine.generate(
            word, t.split(), response_style=self._def_response_style()
        )
        if resultaat.get("confidence", 0.0) > 0.2:
            dbg(f"{C_BLUE}→ definition (layer4, confidence={resultaat.get('confidence', 0.0):.2f}): '{word}'{C_RESET}")
            self.event_bus.publish("layer4_response", {
                "text": resultaat["text"]
            })
            return True
        return False

    # ---------------------------------------------------------
    # Greeting
    # ---------------------------------------------------------
    _GROETEN = {
        "hallo", "hoi", "hey", "hay", "hello", "hi", "dag", "yo", "dagg", "hallo daar",
        "hey daar", "hoi hoi", "goeiemorgen", "goedemorgen", "goeiedag",
        "goedendag", "goedemiddag", "goeiemiddag", "goedenavond", "goeienavond",
    }

    def detect_greeting(self, text):
        greetings = self._GROETEN
        t = text.lower().strip().rstrip("!.?, ")
        # "hey nova", "hoi nova" -> dezelfde groet zonder de naam erachter
        if t.endswith(" nova"):
            t = t[:-len(" nova")].strip()
        if t in greetings:
            dbg(f"{C_BLUE}→ greeting{C_RESET}")
            self.event_bus.publish("intent_greeting", {"sender": self._get_sender_name()})
            return True
        return False

    # ---------------------------------------------------------
    # Thanks (11 oktober 2026) -- gesloten lijst bedankjes, geen ML.
    # ---------------------------------------------------------
    # Woorden die vóór het bedankje mogen staan ("ok dankje", "top bedankt").
    _THANKS_VOORAF = {"ok", "oke", "oké", "okay", "ja", "top", "super", "tof", "hey", "hoi"}
    # Woorden die op zichzelf al een bedankje zijn.
    _THANKS_WOORDEN = {
        "dankje", "dankjewel", "dankuwel", "dankjulliewel",
        "bedankt", "merci", "thanks", "thx", "thank",
    }
    # Na "dank" mag "je", "u", "jullie" of "wel" volgen ("dank je wel").
    _THANKS_NA_DANK = {"je", "jewel", "u", "uwel", "jullie", "wel"}
    # Een zin met een van deze woorden is geen puur bedankje
    # ("bedankt maar het werkt niet").
    _THANKS_BLOKKEERT = {"niet", "geen", "maar", "nooit", "helaas", "alleen"}
    _THANKS_MAX_WOORDEN = 6

    _THANKS_ANTWOORDEN = [
        "Graag gedaan!",
        "Geen probleem.",
        "Altijd, Kevin.",
        "Graag gedaan, zeg het maar als je nog iets nodig hebt.",
        "Met plezier!",
    ]

    def _is_bedankje(self, text):
        t = re.sub(r"[^\w\s]", " ", text.lower())
        tokens = t.split()
        if not tokens or len(tokens) > self._THANKS_MAX_WOORDEN:
            return False
        if any(w in self._THANKS_BLOKKEERT for w in tokens):
            return False

        # Losse aanloopwoorden ("ok", "top", ...) overslaan.
        while tokens and tokens[0] in self._THANKS_VOORAF:
            tokens = tokens[1:]
        if not tokens:
            return False

        eerste = tokens[0]
        if eerste in self._THANKS_WOORDEN:
            return True
        if eerste == "dank":
            return len(tokens) == 1 or tokens[1] in self._THANKS_NA_DANK
        if eerste == "hartelijk" and len(tokens) > 1 and tokens[1] == "dank":
            return True
        return False

    def detect_thanks(self, text):
        if not self._is_bedankje(text):
            return False
        dbg(f"{C_BLUE}→ thanks{C_RESET}")
        self._stuur_bedankt_antwoord()
        return True

    def _stuur_bedankt_antwoord(self):
        """
        Kiest een variant uit _THANKS_ANTWOORDEN en stuurt die als
        antwoord. Gedeeld door detect_thanks() (regex-herkenning) en
        _actie_thanks_classifier() (Intent Classifier-herkenning), zodat
        beide paden exact dezelfde antwoordkeuze en variant-feedback
        gebruiken.
        """
        from modules.response_learning.variant_kiezer import kies_brugs_of_gewoon, kies_variant
        # Brugse stijl ("brugs aan"): eigen lijst en eigen leernaam ("thanks_brugs").
        thanks_varianten, thanks_naam = kies_brugs_of_gewoon(
            self.event_bus, self._THANKS_ANTWOORDEN, "thanks"
        )
        tekst = kies_variant(
            varianten=thanks_varianten,
            sjabloon_naam=thanks_naam,
            event_bus=self.event_bus,
            variant_feedback_logger=self.event_bus.modules.get("variant_feedback_logger"),
        )
        self.event_bus.publish("layer4_response", {"text": tekst})

    def _get_sender_name(self):
        """
        Layer 6, stap 5 (17 juli 2026): haalt de naam van de huidige
        spreker op via presence_detector.get_current_speaker() (Layer
        5), i.p.v. de vroegere hardcoded "user"-placeholder.

        Via event_bus.modules i.p.v. een directe import, dezelfde
        aanpak als response_pipeline.py's _get_response_style() eerder
        deze sessie — voorkomt een harde afhankelijkheid tussen
        intent_router.py en presence_detector.py, en blijft werken
        ongeacht laadvolgorde.

        Valt terug op "Kevin" als presence_detector (nog) niet
        beschikbaar is — nooit een crash, en nooit terug naar de oude,
        onpersoonlijke "user"-placeholder.
        """
        try:
            presence = self.event_bus.modules.get("presence_detector")
            if presence is not None and hasattr(presence, "get_current_speaker"):
                return presence.get_current_speaker()
        except Exception:
            pass
        return "Kevin"

    # ---------------------------------------------------------
    # Regen (modules/weather/rain.py) -- "gaat het regenen?" /
    # "wanneer stopt het met regenen?". 100% symbolisch: woordenlijsten,
    # geen ML. MOET vóór detect_weather() staan, want "wanneer is het
    # weer droog" bevat het woord "weer" en zou anders daar belanden.
    # ---------------------------------------------------------
    _REGEN_WOORDEN = frozenset({
        "regen", "regenen", "regent", "regende", "motregen", "motregent",
        "regenbui", "regenbuien", "bui", "buien", "miezeren",
        "sneeuw", "sneeuwt", "sneeuwen", "sneeuwbui", "sneeuwbuien",
        "onweer", "onweert", "onweren",
    })
    _REGEN_ZINNEN = ("weer droog", "klaart het op", "blijft het droog",
                     "wordt het droog")
    # Een regenvraag begint met een vraagwoord of eindigt op een "?".
    # Zonder dit zou ook "regen is water" (kennis!) hier terechtkomen.
    _REGEN_VRAAG_START = (
        "gaat", "gaan", "regent", "sneeuwt", "onweert", "komt", "blijft", "wordt", "wanneer",
        "hoe lang", "hoelang", "hoe laat", "is het", "is er", "zal",
        "zou", "houdt", "stopt", "valt", "krijgen", "moet", "kan",
    )
    _REGEN_UITGESLOTEN_START = (
        "wat is", "wat zijn", "wat betekent", "leg uit", "hoe ontstaat",
        "waarom", "onthoud", "vergeet",
    )
    # Persoonlijke zinnen ("hou je van regen?", "ik vind regen leuk")
    _REGEN_PERSOONLIJK = frozenset({
        "je", "jij", "jouw", "ik", "vind", "hou", "houd", "leuk", "mooi",
        "haat", "lekker",
    })
    # Het radar kijkt maar ~2 uur vooruit. Bij een dag-woord laten we
    # de vraag naar de weermodule gaan (voorspelling per dag).
    _REGEN_DAGWOORDEN = frozenset({
        "morgen", "overmorgen", "maandag", "dinsdag", "woensdag",
        "donderdag", "vrijdag", "zaterdag", "zondag",
    })

    def detect_rain(self, text):
        t = text.lower().strip()
        woorden = [w.strip(".,!?;:\"'()") for w in t.split()]
        woorden = [w for w in woorden if w]
        if not woorden:
            return False

        heeft_regen = (any(w in self._REGEN_WOORDEN for w in woorden)
                       or any(z in t for z in self._REGEN_ZINNEN))
        if not heeft_regen:
            return False
        if t.startswith(self._REGEN_UITGESLOTEN_START):
            return False
        if any(w in self._REGEN_PERSOONLIJK for w in woorden):
            return False
        if not (t.endswith("?") or t.startswith(self._REGEN_VRAAG_START)):
            return False

        self._stuur_regen_vraag(text)
        return True

    def _stuur_regen_vraag(self, text):
        """
        Gedeeld door detect_rain() en _actie_rain_classifier() (18
        oktober 2026): kiest waar een regenvraag heen gaat. Met een
        dag-woord ("morgen", "zaterdag") naar de weermodule (voorspelling
        per dag), anders naar de regenradar (rain.py, ~2 uur vooruit).
        Eén plek, zodat de regex-route en de classifier-route nooit
        uit elkaar kunnen lopen.
        """
        woorden = [w.strip(".,!?;:\"'()") for w in text.lower().split()]
        if any(w in self._REGEN_DAGWOORDEN for w in woorden):
            dbg(f"{C_BLUE}→ weather (regen met dag-woord){C_RESET}")
            self.event_bus.publish("intent_weather", {"text": text})
            return

        dbg(f"{C_BLUE}→ rain{C_RESET}")
        self.event_bus.publish("intent_rain", {"text": text})

    # ---------------------------------------------------------
    # Weather
    # ---------------------------------------------------------
    def detect_weather(self, text):
        t = text.lower()
        woorden = [w.strip(".,!?;:") for w in t.split()]

        # Los woord "weer", "weerbericht" of "temperatuur" ergens in de zin
        weerwoorden = {"weer", "weerbericht", "temperatuur"}
        if any(w in weerwoorden for w in woorden):
            dbg(f"{C_BLUE}→ weather{C_RESET}")
            self.event_bus.publish("intent_weather", {"text": text})
            return True

        # Zinnen zonder het letterlijke woord "weer"
        extra_triggers = ["is het koud", "is het warm"]
        if any(trig in t for trig in extra_triggers):
            dbg(f"{C_BLUE}→ weather{C_RESET}")
            self.event_bus.publish("intent_weather", {"text": text})
            return True

        return False

    # ---------------------------------------------------------
    # Open app op de laptop (server → laptop-koppeling, Deel A,
    # client_server_control_roadmap.md) — 100% symbolisch: een woord
    # herkennen en doorsturen naar client_bridge.py. Geen ML.
    # ---------------------------------------------------------
    # 5 november 2026: "open"/"start"/"sluit"/"stop" tellen alleen als BEVEL, dus aan het begin van
    # de zin, eventueel na een aanhef of beleefdheidswoord. Voorheen zocht de regex het werkwoord
    # ergens in de zin, waardoor "wat is het gevolg van een open deur" of "wat volgt er als een deur
    # open gaat" een app-commando werd ("ik kan geen apps openen").
    _BEVEL_VOORAF = (
        r"^(?:(?:hey|hoi|hallo|h\u00e9|nova|ok|oke|ok\u00e9|even|nu|please|alsjeblieft|graag|en|dan|"
        r"(?:kun|kan|kunt|wil|wilt|zou|zul)\s+(?:je|jij|u))[,\s]+)*"
    )

    def detect_open_app(self, text):
        t = text.lower().strip().rstrip("?.!")

        match = re.search(self._BEVEL_VOORAF + r"(?:open|start)\s+(?:mijn\s+|de\s+)?(\w+)", t)
        if not match:
            return False

        app_naam = match.group(1)

        dbg(f"{C_BLUE}→ open_app ({app_naam}){C_RESET}")

        # Eigen, per-app Layer 2-topic (19 september 2026), zelfde
        # patroon als detect_definition()'s "definitie_<woord>" en
        # detect_uitleg()'s "uitleg_<naam>" -- zonder dit zou Layer 2
        # enkel het vage, generieke "open_app" kunnen tellen, nooit
        # WELKE app (bv. "je opent 's avonds vaak chrome" zou anders
        # nooit als tijdspatroon-inzicht kunnen ontstaan). Vlag-patroon
        # zoals overal elders: voorkomt dat de tabel-lus in route()
        # hierna ALSNOG het kale "open_app" emit.
        self._emit_topic(f"open_app_{app_naam}", bron="detect")
        self._topic_al_ge_emit = True

        client_bridge = self.event_bus.modules.get("client_bridge")

        if client_bridge is None:
            self.event_bus.publish("layer4_response", {
                "text": "Ik kan geen apps openen — de laptop-verbinding is nog niet geladen."
            })
            return True

        if not client_bridge.is_laptop_verbonden():
            self.event_bus.publish("layer4_response", {
                "text": "Je laptop is momenteel niet verbonden, ik kan niets openen."
            })
            return True

        resultaat = client_bridge.stuur_commando_naar_laptop(
            "open_app", {"app": app_naam}
        )

        if resultaat.get("ok"):
            self.event_bus.publish("layer4_response", {
                "text": f"{app_naam.capitalize()} is geopend."
            })
        else:
            reden = resultaat.get("reden", "onbekende fout")
            self.event_bus.publish("layer4_response", {
                "text": f"Dat lukte niet: {reden}"
            })

        return True

    # ---------------------------------------------------------
    # Sluit app op de laptop — vervolg op detect_open_app()
    # hierboven, zelfde patroon, zelfde 100% symbolische aanpak.
    # ---------------------------------------------------------
    def detect_close_app(self, text):
        t = text.lower().strip().rstrip("?.!")

        match = re.search(self._BEVEL_VOORAF + r"(?:sluit|stop|close)\s+(?:mijn\s+|de\s+)?(\w+)", t)
        if not match:
            return False

        app_naam = match.group(1)

        dbg(f"{C_BLUE}→ close_app ({app_naam}){C_RESET}")

        # Zelfde per-app Layer 2-topic-redenering als detect_open_app()
        # hierboven.
        self._emit_topic(f"close_app_{app_naam}", bron="detect")
        self._topic_al_ge_emit = True

        client_bridge = self.event_bus.modules.get("client_bridge")

        if client_bridge is None:
            self.event_bus.publish("layer4_response", {
                "text": "Ik kan geen apps sluiten — de laptop-verbinding is nog niet geladen."
            })
            return True

        if not client_bridge.is_laptop_verbonden():
            self.event_bus.publish("layer4_response", {
                "text": "Je laptop is momenteel niet verbonden, ik kan niets sluiten."
            })
            return True

        resultaat = client_bridge.stuur_commando_naar_laptop(
            "close_app", {"app": app_naam}
        )

        if resultaat.get("ok"):
            self.event_bus.publish("layer4_response", {
                "text": f"{app_naam.capitalize()} is gesloten."
            })
        else:
            reden = resultaat.get("reden", "onbekende fout")
            self.event_bus.publish("layer4_response", {
                "text": f"Dat lukte niet: {reden}"
            })

        return True

    # ---------------------------------------------------------
    # On This Day (Wikipedia historische datums: wat is er gebeurd / wie is er geboren / wie is er overleden)
    # ---------------------------------------------------------
    def detect_on_this_day(self, text):
        t = text.lower().strip().rstrip("?.!")

        # "geboren"/"overleden" MOETEN met "wie"/"wat" gecombineerd
        # zijn, NIET met "wanneer" -- "wanneer is Einstein geboren"
        # is de omgekeerde (naam -> datum) richting, die deze module
        # bewust NIET ondersteunt (de On This Day API werkt alleen
        # datum -> namen). Zonder deze uitsluiting zou zo'n zin hier
        # ten onrechte gevangen worden en een zinloos/fout antwoord
        # geven i.p.v. eerlijk door te vallen naar de fallback.
        heeft_wie_of_wat = "wie" in t or "wat" in t

        if "geboren" in t and heeft_wie_of_wat:
            dbg(f"{C_BLUE}→ on_this_day (geboren){C_RESET}")
            self.event_bus.publish(
                "intent_on_this_day_query", {"text": text, "type": "geboren"}
            )
            return True

        if ("overleden" in t or "gestorven" in t) and heeft_wie_of_wat:
            dbg(f"{C_BLUE}→ on_this_day (overleden){C_RESET}")
            self.event_bus.publish(
                "intent_on_this_day_query", {"text": text, "type": "overleden"}
            )
            return True

        if (re.search(r"\bwat is er\b.*\bgebeur(d|t)\b", t)
                or re.search(r"\bwat gebeurde er\b", t)
                or "op deze dag" in t):
            dbg(f"{C_BLUE}→ on_this_day (events){C_RESET}")
            self.event_bus.publish(
                "intent_on_this_day_query", {"text": text, "type": "events"}
            )
            return True

        return False

    # ---------------------------------------------------------
    # Vakanties (Vlaamse schoolvakanties: wanneer is X / zijn we nu in vakantie / volgende vakantie / dagen tot vakantie)
    # ---------------------------------------------------------
    def detect_vakantie(self, text):
        t = text.lower().strip().rstrip("?.!")

        # Specifiekste zin eerst: "hoeveel dagen tot de vakantie"
        # moet vóór de calendar.py-achtige "hoeveel dagen tot X"
        # gecontroleerd worden (calendar staat sowieso al later in
        # de tabel, maar dit blok zelf moet ook intern de juiste
        # volgorde aanhouden).
        if re.search(r"\b(?:hoeveel dagen|hoe\s?lang)\b.*\btot\b.*\bvakantie\b", t):
            dbg(f"{C_BLUE}→ vakantie (dagen_tot_vakantie){C_RESET}")
            self.event_bus.publish(
                "intent_vakantie_query", {"text": text, "type": "dagen_tot_vakantie"}
            )
            return True

        if "volgende vakantie" in t:
            dbg(f"{C_BLUE}→ vakantie (volgende_vakantie){C_RESET}")
            self.event_bus.publish(
                "intent_vakantie_query", {"text": text, "type": "volgende_vakantie"}
            )
            return True

        if "vakantie" in t and ("nu" in t or "zijn we" in t or "is het" in t):
            dbg(f"{C_BLUE}→ vakantie (is_nu_vakantie){C_RESET}")
            self.event_bus.publish(
                "intent_vakantie_query", {"text": text, "type": "is_nu_vakantie"}
            )
            return True

        # "wanneer is/valt" MOET expliciet het woord "vakantie"
        # bevatten -- anders zou "wanneer is kerst" hier ook matchen
        # en nooit meer bij detect_holiday() terechtkomen (die verderop
        # in de tabel staat).
        if re.search(r"\bwanneer (is|valt)\b", t) and "vakantie" in t:
            dbg(f"{C_BLUE}→ vakantie (wanneer_is){C_RESET}")
            self.event_bus.publish(
                "intent_vakantie_query", {"text": text, "type": "wanneer_is"}
            )
            return True

        return False

    # ---------------------------------------------------------
    # Holidays (feestdagen: wanneer is X / is vandaag feestdag / volgende feestdag)
    # ---------------------------------------------------------
    def detect_holiday(self, text):
        t = text.lower().strip().rstrip("?.!")

        # Specifiekste zin EERST: "wanneer is de volgende feestdag"
        # matcht zowel op "wanneer is" als op "volgende feestdag" --
        # dit moet dus vóór de "wanneer is/valt"-check staan, anders
        # gaat deze zin ten onrechte naar wanneer_is (die dan tevergeefs
        # naar een feestdagnaam zoekt in "de volgende feestdag").
        if "volgende feestdag" in t:
            dbg(f"{C_BLUE}→ holiday (volgende_feestdag){C_RESET}")
            self.event_bus.publish(
                "intent_holiday_query", {"text": text, "type": "volgende_feestdag"}
            )
            return True

        if "feestdag" in t and ("vandaag" in t or "is het" in t):
            dbg(f"{C_BLUE}→ holiday (is_vandaag_feestdag){C_RESET}")
            self.event_bus.publish(
                "intent_holiday_query", {"text": text, "type": "is_vandaag_feestdag"}
            )
            return True

        if re.search(r"\bwanneer (is|valt)\b", t):
            dbg(f"{C_BLUE}→ holiday (wanneer_is){C_RESET}")
            self.event_bus.publish(
                "intent_holiday_query", {"text": text, "type": "wanneer_is"}
            )
            return True

        return False

    # ---------------------------------------------------------
    # Calendar (dag/datum/maand/jaar/week + datumrekenen)
    # ---------------------------------------------------------
    def detect_calendar(self, text):
        t = text.lower().strip().rstrip("?.!")

        # Datumreken-zinnen EERST (specifieker en anders qua vorm
        # dan de basiskalender-zinnen hieronder) -- deze vier sturen
        # de RUWE tekst mee, want calendar.py moet zelf nog de
        # genoemde datum eruit halen (zie _parse_datum() in
        # calendar.py).
        #
        # "hoeveel dagen tot X" en "hoeveel dagen geleden was X" delen
        # bewust hetzelfde vraag_type ("dagen_tot") -- dagen_tot()
        # geeft al vanzelf een negatief getal terug voor een datum in
        # het verleden, en antwoord_dagen_tot() formuleert dat al
        # correct als "X was N dagen geleden". Geen apart vraag_type
        # nodig voor het omgekeerde geval.
        if re.search(r"\bhoeveel dagen\b.*\bgeleden\b", t):
            dbg(f"{C_BLUE}→ calendar (dagen_tot, verleden){C_RESET}")
            self.event_bus.publish(
                "intent_calendar_query", {"text": text, "type": "dagen_tot"}
            )
            return True

        if re.search(r"\b(?:hoeveel dagen|hoe\s?lang)\b.*\btot\b", t):
            dbg(f"{C_BLUE}→ calendar (dagen_tot){C_RESET}")
            self.event_bus.publish(
                "intent_calendar_query", {"text": text, "type": "dagen_tot"}
            )
            return True

        if "welke dag van de week" in t:
            dbg(f"{C_BLUE}→ calendar (dag_van_de_week){C_RESET}")
            self.event_bus.publish(
                "intent_calendar_query", {"text": text, "type": "dag_van_de_week"}
            )
            return True

        if "wat is de datum over" in t or "welke datum is het over" in t:
            dbg(f"{C_BLUE}→ calendar (datum_plus){C_RESET}")
            self.event_bus.publish(
                "intent_calendar_query", {"text": text, "type": "datum_plus"}
            )
            return True

        # Vaste (zin, type)-tabel, specifiekste/langste zinnen
        # eerst zodat bv. "welke dag is het vandaag" niet per
        # ongeluk als "algemeen" matcht via een korter patroon
        # verderop in dezelfde lus.
        calendar_phrases = [
            ("welke dag is het vandaag", "dag"),
            ("welke dag is het", "dag"),
            ("wat is de dag vandaag", "dag"),
            ("wat is de datum", "datum"),
            ("welke datum is het", "datum"),
            ("welke maand is het", "maand"),
            ("in welke maand zitten we", "maand"),
            ("welk jaar is het", "jaar"),
            ("in welk jaar zitten we", "jaar"),
            ("welke week is het", "week"),
            ("in welke week zitten we", "week"),
            ("het hoeveelste is het", "datum"),
            ("wat is het vandaag", "algemeen"),
            ("welke dag datum is het", "algemeen"),
        ]
        for phrase, vraag_type in calendar_phrases:
            if phrase in t:
                dbg(f"{C_BLUE}→ calendar ({vraag_type}){C_RESET}")
                self.event_bus.publish(
                    "intent_calendar_query", {"text": text, "type": vraag_type}
                )
                return True

        # Losse woorden -- alleen als heel woord, niet als deel
        # van een ander woord (zelfde aanpak als detect_time()'s
        # time_words hieronder).
        losse_woorden_naar_type = {
            "dag": "dag",
            "datum": "datum",
            "maand": "maand",
            "jaar": "jaar",
            "week": "week",
            "weeknummer": "week",
        }
        words_in_text = t.split()
        for woord, vraag_type in losse_woorden_naar_type.items():
            if woord in words_in_text:
                dbg(f"{C_BLUE}→ calendar ({vraag_type}){C_RESET}")
                self.event_bus.publish(
                    "intent_calendar_query", {"text": text, "type": vraag_type}
                )
                return True

        return False

    # ---------------------------------------------------------
    # Time
    # ---------------------------------------------------------
    # Zinsbeginnen die een KENNISVRAAG over een woord inleiden (9
    # oktober 2026, nova_state.md punt 30c). detect_time() staat in
    # _build_intent_tabel_deel1(), dus vóór detect_definition() in
    # route() -- zonder deze lijst ving de losse-woordcheck hieronder
    # ook "waarop lijkt tijd", "wat is tijd" en "wat is een klok" op
    # als tijdsvraag. Geldt ENKEL voor die losse-woordcheck: de vaste
    # zinnen ("wat is de tijd", "hoe laat is het") worden eerder
    # gecontroleerd en blijven dus altijd werken.
    _SEMANTISCHE_VRAAG_PREFIXEN = (
        "waarop lijkt ", "waar lijkt ", "wat lijkt op ",
        "wat is ", "wat zijn ", "wat betekent ", "wat betekend ",
        "betekent ", "betekend ", "definieer", "definitie van ",
        "wat zijn synoniemen van ", "wat is een synoniem van ", "synoniemen van ",
        "wat is het synoniem van ", "wat is een ander woord voor ", "ander woord voor ",
        "wat is het tegenovergestelde van ", "wat zijn antoniemen van ", "tegendeel van ",
        "waarvoor gebruik je ", "waarvoor is ", "waarvoor dient ",
        "wat veroorzaakt ", "wat zorgt voor ", "wat leidt tot ", "waartoe leidt ", "waartoe leiden ",
        "wat weet je ", "vertel me alles over ", "vertel alles over ",
        "wiki ", "leer wikipedia ", "zoek op ",
        "vergelijk ", "welke soorten ", "noem soorten ", "welke onderdelen ",
        # Ronde 2 (4 nov 2026): kennisvragen over het woord "klok"/"tijd" in een
        # inleiding of bijzin ("klopt het dat een klok tijd meet") zijn geen tijdsvraag.
        "klopt het dat ", "is het waar dat ", "is het zo dat ",
        "kun je zeggen wat ", "kun je vertellen wat ", "kun je uitleggen ",
        "kan je zeggen wat ", "kan je vertellen wat ", "kan je uitleggen ",
        "leg uit wat ", "leg eens uit wat ", "vertel me wat ",
    )

    _RELATIEVRAAG_LIDWOORD_RE = re.compile(r"^is\s+een\s+\w+\s+(?:een|onderdeel\s+van)\s+")
    _RELATIEVRAAG_KAAL_RE = re.compile(r"^is\s+(\w+)\s+een\s+")
    _RELATIEVRAAG_VERBAND_RE = re.compile(
        r"^(?:is|heeft)\s+(?:een\s+)?(\w+)\s+(?:gerelateerd\s+aan|(?:iets\s+)?te\s+maken\s+met)\s+"
    )

    def _lijkt_relatievraag(self, t):
        """
        True als de zin de VORM heeft van een kennisvraag over twee
        begrippen ("is een klok een apparaat", "is tijd een begrip",
        "heeft tijd iets te maken met geld"). detect_time() gebruikt dit
        om zo'n vraag niet als tijdsvraag op te vangen. Puur een
        zinsvorm herkennen; geen woordbetekenis, geen ML.
        """
        if self._RELATIEVRAAG_LIDWOORD_RE.match(t):
            return True
        for patroon in (self._RELATIEVRAAG_KAAL_RE, self._RELATIEVRAAG_VERBAND_RE):
            m = patroon.match(t)
            if m and m.group(1) not in self._GEEN_RELATIE_ONDERWERP:
                return True
        return False

    def detect_time(self, text):
        t = text.lower().strip()
        
        # Exacte zinnen eerst
        time_phrases = [
            "hoe laat is het",
            "wat is de tijd",
            "wat is het uur",
            "hoeveel tijd",
            "hoe laat"
        ]
        if any(phrase in t for phrase in time_phrases):
            dbg(f"{C_BLUE}→ time_query{C_RESET}")
            self.event_bus.publish("intent_time_query", {"text": text})
            return True

        # Losse woorden — alleen als heel woord, niet als deel van een ander woord.
        # NIET bij een kennisvraag over het woord zelf (zie
        # _SEMANTISCHE_VRAAG_PREFIXEN hierboven): "waarop lijkt tijd" en
        # "wat is een klok" moeten naar detect_definition(), niet naar de klok.
        if t.startswith(self._SEMANTISCHE_VRAAG_PREFIXEN):
            return False
        if self._lijkt_relatievraag(t):
            return False
        time_words = ["tijd", "klok"]
        words_in_text = t.split()
        if any(w in words_in_text for w in time_words):
            dbg(f"{C_BLUE}→ time_query{C_RESET}")
            self.event_bus.publish("intent_time_query", {"text": text})
            return True

        return False

    # ---------------------------------------------------------
    # Chess
    # ---------------------------------------------------------
    def detect_chess(self, text):
        t = text.lower().strip().rstrip("?.")

        # Punt 79: doorvragen over zetten. Staat VOOR de oude evaluatie-zinnen.
        chess_engine = self.event_bus.modules.get("chess_engine")
        if (
            chess_uitleg is not None
            and chess_engine is not None
            and hasattr(chess_engine, "partij_bezig")
        ):
            herkend = chess_uitleg.herken_doorvraag(
                t, chess_engine.partij_bezig(), chess_engine.cursor_actief()
            )
            if herkend:
                soort, extra = herkend
                dbg(f"{C_BLUE}→ chess_followup ({soort}){C_RESET}")
                payload = {"soort": soort}
                payload.update(extra or {})
                self.event_bus.publish("intent_chess_followup", payload)
                self._emit_topic("chess_followup", bron="detect")
                self._topic_al_ge_emit = True
                return True

        # Vraag naar detail van de laatste zet-evaluatie (nieuw).
        # Herhaalt enkel wat al berekend werd bij de zet zelf --
        # verzint GEEN nieuwe uitleg (zie chess_engine.py's
        # handle_evaluation_query()).
        eval_vraag_phrases = [
            "waarom was dat een blunder", "wat ging er mis",
            "wat had ik beter kunnen doen", "wat was de betere zet",
            "waarom was die zet slecht", "leg die zet uit",
            "wat had ik moeten spelen",
        ]
        if any(p in t for p in eval_vraag_phrases):
            dbg(f"{C_BLUE}→ chess_evaluation_query{C_RESET}")
            self.event_bus.publish("intent_chess_evaluation_query", {})
            # Deze tak van detect_chess() hoort eigenlijk bij een
            # SPECIFIEKERE categorie dan het generieke "chess" dat de
            # centrale lus (route()) anders zou emitten via de vaste
            # (topic_naam, detect_functie)-koppeling in de intent
            # -tabel. We emitten hier zelf het juiste, specifieke
            # topic, en zetten een vlag zodat route() zijn eigen,
            # generieke _emit_topic("chess", ...) hierna NIET nogmaals
            # aanroept (anders zou dit bericht dubbel -- en onder het
            # verkeerde label "chess" -- meetellen voor Fase 6's
            # Layer 0-koppeling).
            self._emit_topic("chess_evaluation", bron="detect")
            self._topic_al_ge_emit = True
            return True

        # Nieuwe partij
        new_game_phrases = [
            "nieuwe partij", "nieuw potje", "nieuw spel schaak",
            "start schaken", "begin schaken", "nieuwe schaakpartij"
        ]
        if t in new_game_phrases or any(t.startswith(p) for p in new_game_phrases):
            dbg(f"{C_BLUE}→ chess_new{C_RESET}")
            self.event_bus.publish("intent_chess_new", {})
            return True

        # Bord tonen
        board_phrases = [
            "toon bord", "laat bord zien", "huidige stand",
            "schaakbord", "wat is de stand", "bord"
        ]
        if t in board_phrases:
            dbg(f"{C_BLUE}→ chess_board{C_RESET}")
            self.event_bus.publish("intent_chess_board", {})
            return True

        # Zet in UCI-notatie: bv "e2e4", "g1f3", "e7e8q" (promotie)
        if re.fullmatch(r"[a-h][1-8][a-h][1-8][qrbn]?", t):
            dbg(f"{C_BLUE}→ chess_move{C_RESET}")
            self.event_bus.publish("intent_chess_move", {"move": t})
            return True

        # Zet in natuurlijke taal: stuksnaam + veld (bv. "paard naar f3", "pion e4")
        stukken = ["pion", "paard", "loper", "toren", "dame", "koning"]
        heeft_stuk = any(s in t for s in stukken)
        heeft_veld = bool(re.search(r'[a-h][1-8]', t))
        if heeft_stuk and heeft_veld:
            dbg(f"{C_BLUE}→ chess_move (natuurlijke taal){C_RESET}")
            self.event_bus.publish("intent_chess_move", {"move": t})
            return True

        # Alleen een veld (bv. "e4") — pion wordt aangenomen
        if re.fullmatch(r"[a-h][1-8]", t):
            dbg(f"{C_BLUE}→ chess_move (veld alleen){C_RESET}")
            self.event_bus.publish("intent_chess_move", {"move": t})
            return True

        # Moeilijkheidsgraad (bv. "moeilijkheid 5", "niveau 15")
        m = re.match(r"(?:moeilijkheid|niveau|level)\s+(\d+)", t)
        if m:
            dbg(f"{C_BLUE}→ chess_difficulty{C_RESET}")
            self.event_bus.publish("intent_chess_difficulty", {"niveau": m.group(1)})
            return True

        # Denktijd (bv. "denktijd 3", "denktijd 0.5")
        m = re.match(r"denktijd\s+(\d+(?:\.\d+)?)", t)
        if m:
            dbg(f"{C_BLUE}→ chess_think_time{C_RESET}")
            self.event_bus.publish("intent_chess_think_time", {"seconden": m.group(1)})
            return True

        # Statistieken opvragen
        if t in ["statistieken", "stats", "score", "mijn score"]:
            dbg(f"{C_BLUE}→ chess_stats{C_RESET}")
            self.event_bus.publish("intent_chess_stats", {})
            return True

        # Rokade
        if t in ["rokeer kort", "korte rokade", "rokade kort"]:
            dbg(f"{C_BLUE}→ chess_move (rokade kort){C_RESET}")
            self.event_bus.publish("intent_chess_move", {"move": "O-O"})
            return True

        if t in ["rokeer lang", "lange rokade", "rokade lang"]:
            dbg(f"{C_BLUE}→ chess_move (rokade lang){C_RESET}")
            self.event_bus.publish("intent_chess_move", {"move": "O-O-O"})
            return True

        return False

    # ---------------------------------------------------------
    # Eenhedenconversie in natuurlijke taal
    # ---------------------------------------------------------
    # NIEUW (1 aug 2026): vertaalt natuurlijke zinnen ("hoeveel ml is
    # 250 cl?", "1 kg in gram") naar math.py's .to(...)-syntax. Puur
    # symbolisch (regex + woordenboek), geen ML nodig. Beperkt tot een
    # praktische lijst veelgebruikte Nederlandse eenheidswoorden — code-
    # afkortingen (kg, cl, ...) werken via detect_math() al vanzelf.
    NL_EENHEDEN = {
        "meter": "m", "meters": "m", "centimeter": "cm", "centimeters": "cm",
        "millimeter": "mm", "millimeters": "mm", "kilometer": "km", "kilometers": "km",
        "mijl": "mile", "mijlen": "mile", "voet": "ft", "yard": "yard",
        # AANVULLING (2 aug 2026): eenheden die deze sessie zijn toegevoegd
        # aan math.py (Fase 5, punt 14 — Extra eenheden) misten nog in dit
        # woordenboek, zie het gekoppelde openstaande idee in nova_state.md.
        "inch": "inch", "duim": "inch", "duimen": "inch",
        "stone": "stone", "steen": "stone",
        "zeemijl": "nmi", "zeemijlen": "nmi", "nautische mijl": "nmi",
        "gram": "g", "kilo": "kg", "kilogram": "kg", "milligram": "mg",
        "pond": "lb", "ons": "oz",
        "liter": "L", "liters": "L", "milliliter": "ml", "milliliters": "ml",
        "centiliter": "cl", "centiliters": "cl", "deciliter": "dl", "deciliters": "dl",
        "gallon": "gal",
        "seconde": "s", "seconden": "s", "minuut": "min", "minuten": "min",
        "uur": "h", "uren": "h", "dag": "day", "dagen": "day", "week": "week", "weken": "week",
        "celsius": "degC", "fahrenheit": "degF", "kelvin": "K",
        "graden": "deg", "graad": "deg", "radialen": "rad", "radiaal": "rad",
        "calorie": "cal", "calorieën": "cal", "kilocalorie": "kcal", "kilocalorieën": "kcal",
        "byte": "byte", "bytes": "byte", "kilobyte": "kB", "megabyte": "MB", "gigabyte": "GB",
    }

    def _eenheid_naar_code(self, woord):
        w = woord.strip().lower()
        return self.NL_EENHEDEN.get(w, woord.strip())

    def detect_conversie(self, text):
        t = text.strip()

        # patroon A: "hoeveel <doel> is <getal> <bron>"
        m = re.search(
            r'hoeveel\s+([a-zA-Zµ°éë]+)\s+is\s+(\d+(?:[.,]\d+)?)\s*([a-zA-Zµ°]+)',
            t, re.IGNORECASE
        )
        if m:
            doel_woord, getal, bron_woord = m.groups()
            bron = self._eenheid_naar_code(bron_woord)
            doel = self._eenheid_naar_code(doel_woord)
            getal = getal.replace(",", ".")
            expr = f"{getal}{bron}.to({doel})"
            dbg(f"{C_BLUE}→ conversie (patroon A: hoeveel X is Y): {expr}{C_RESET}")
            self.event_bus.publish("intent_math", {"expr": expr})
            return True

        # patroon B: "<getal> <bron> in <doel>"
        m = re.search(
            r'(\d+(?:[.,]\d+)?)\s*([a-zA-Zµ°]+)\s+in\s+([a-zA-Zµ°éë]+)',
            t, re.IGNORECASE
        )
        if m:
            getal, bron_woord, doel_woord = m.groups()
            bron = self._eenheid_naar_code(bron_woord)
            doel = self._eenheid_naar_code(doel_woord)
            getal = getal.replace(",", ".")
            expr = f"{getal}{bron}.to({doel})"
            dbg(f"{C_BLUE}→ conversie (patroon B: X in Y): {expr}{C_RESET}")
            self.event_bus.publish("intent_math", {"expr": expr})
            return True

        # patroon C: "zet/converteer/reken <getal> <bron> (om) naar <doel>"
        # AANVULLING (2 aug 2026): dit was de tweede "losse haak" uit het
        # openstaande idee in nova_state.md — patroon A/B dekten deze
        # zinsvorm nog niet. "om" is optioneel: zowel "zet ... om naar
        # ..." als "converteer ... naar ..." moeten werken.
        m = re.search(
            r'(?:zet|converteer|reken)\s+(\d+(?:[.,]\d+)?)\s*([a-zA-Zµ°]+)\s+(?:om\s+)?naar\s+(?!(?:binair|octaal|hexadecimaal|hex)\b)([a-zA-Zµ°éë]+)',
            t, re.IGNORECASE
        )
        if m:
            getal, bron_woord, doel_woord = m.groups()
            bron = self._eenheid_naar_code(bron_woord)
            doel = self._eenheid_naar_code(doel_woord)
            getal = getal.replace(",", ".")
            expr = f"{getal}{bron}.to({doel})"
            dbg(f"{C_BLUE}→ conversie (patroon C: zet/converteer/reken naar): {expr}{C_RESET}")
            self.event_bus.publish("intent_math", {"expr": expr})
            return True

        return False

    # ---------------------------------------------------------
    # Math
    # ---------------------------------------------------------
    def detect_math(self, text):
        t = text.strip()
        import re

        # Bug #31 + punt 10 (25 oktober 2026): een rekenzin in woorden
        # ("wat is drie plus vijf", "hoeveel is twintig gedeeld door vier")
        # of met een inleiding ("wat is 3+5", "bereken 3+5"). math.py kan
        # niet tegen die inleidende woorden en SymPy/eval kent geen
        # getalwoorden, dus we sturen een SCHONE expressie ("3 + 5").
        # vertaal_rekenzin() leest de hele zin of geeft None: dan loopt de
        # rest van deze functie ongewijzigd.
        if _vertaal_rekenzin is not None:
            schoon = _vertaal_rekenzin(t)
            if schoon:
                dbg(f"{C_BLUE}→ math (rekenzin → {schoon}){C_RESET}")
                self.event_bus.publish("intent_math", {"expr": schoon})
                return True
        heeft_rekenkundig_streepje = False
        for m in re.finditer(r'-', t):
            voor = t[max(0, m.start() - 3):m.start()]
            na = t[m.start() + 1:m.start() + 4]
            if re.search(r'\d', voor) and re.search(r'\d', na):
                heeft_rekenkundig_streepje = True
                break

        if heeft_rekenkundig_streepje or any(op in t for op in ["+", "*", "/", "^"]):
            dbg(f"{C_BLUE}→ math (operator){C_RESET}")
            self.event_bus.publish("intent_math", {"expr": text})
            return True
        if re.search(r'\d\s*[x×]\s*\d', t):
            dbg(f"{C_BLUE}→ math (x als vermenigvuldiging){C_RESET}")
            self.event_bus.publish("intent_math", {"expr": text})
            return True
        if re.fullmatch(r"\d+(\.\d+)?\s*°[CF]", t):
            dbg(f"{C_BLUE}→ math (temperatuur){C_RESET}")
            self.event_bus.publish("intent_math", {"expr": text})
            return True

        # UITBREIDING (1 aug 2026): eenhedenconversie via .to(...) (bv.
        # "5m.to(cm)") bevat geen operator/keyword en werd daardoor nooit
        # herkend als math-intent. Het patroon ".to(" is heel specifiek
        # voor conversie-syntax en komt niet voor in gewone zinnen.
        if re.search(r'\.to\(', t):
            dbg(f"{C_BLUE}→ math (.to conversie){C_RESET}")
            self.event_bus.publish("intent_math", {"expr": text})
            return True

        # UITBREIDING (1 aug 2026): getal direct gevolgd door een kale
        # eenheid-letter (bv. "0C", "20C", "5m", "10kg") werd nooit
        # herkend, omdat er geen operator/keyword/gradenteken in zit.
        # Nodig zodat bv. "0C" wél naar math.py gaat — daar geeft de
        # dubbelzinnigheid-check een duidelijke foutmelding i.p.v. dat
        # de zin in de fallback verdwijnt.
        if re.fullmatch(r"\d+(\.\d+)?\s*[A-Za-zµ]+", t):
            dbg(f"{C_BLUE}→ math (kale eenheid){C_RESET}")
            self.event_bus.publish("intent_math", {"expr": text})
            return True

        # BUGFIX (11 juli 2026): "tan" (en andere korte math_keywords)
        # zaten voorheen als kale substring-check, waardoor gewone
        # woorden die deze letters toevallig bevatten (bv. "toestand"
        # bevat "tan") foutief als wiskunde-expressie werden herkend.
        # We gebruiken nu woordgrenzen (\b) zodat enkel het EXACTE
        # keyword als apart woord matcht, niet als deel van een ander
        # woord.
        # UITBREIDING (1 aug 2026): math_keywords bevatte enkel de basis
        # wiskundige functies, niet de vector/matrix/rotatie-functienamen
        # uit math.py's self.funcs. Daardoor werden aanroepen als
        # "det(...)", "dot(...)", "rotX(...)" nooit herkend.
        math_keywords = [
            "sqrt", "sin", "cos", "tan", "log", "ln", "exp", "abs", "round",
            "dot", "norm", "cross", "unit", "proj", "transpose", "det", "inverse",
            "identity", "rotX", "rotx", "rotY", "roty", "rotZ", "rotz",
            "rotAxis", "rotaxis", "solve", "solveGauss", "solvegauss",
            # UITBREIDING (Fase 3, Algebra-module): zonder deze namen werd
            # bv. "extremum(x2, 0, 5)" (geen +/-/*/^ in de tekst) nooit
            # herkend als math-intent en verdween hij stil in de fallback.
            # LET OP: "wortel" en "bereken" bewust NIET in deze lijst —
            # dat zijn gewone Nederlandse woorden (vgl. "de wortel van het
            # probleem", "ik moet nog berekenen wat...") die als kale
            # substring-match veel te breed zouden triggeren. Zie de
            # aparte, strengere check hieronder die enkel matcht als er
            # ook een openingshaakje op volgt (dus echt een functie-
            # aanroep is, bv. "wortel(1,-5,6)").
            "solveQuadratic", "solvequadratic",
            "newton", "nulpunt", "polyeval", "extremum", "minmax",
            # UITBREIDING (Fase 3, punt 8 — Calculus-module): "dv_euler"
            # en "dv_rk4" zijn technische namen die niemand toevallig in
            # een gewone zin gebruikt, dus die mogen breed matchen. "dv"
            # alleen is te kort/generiek (net als "pi"/"e" hierboven) en
            # staat daarom bij de haakje-vereiste check verderop. Ook
            # "afgeleide", "integraal" en "limiet" zijn gewone
            # Nederlandse woorden (vgl. "een integraal onderdeel van...",
            # "de limiet van mijn geduld", "de afgeleide betekenis van
            # dit woord") — die staan daarom NIET hier.
            "dv_euler", "dv_rk4",
            # UITBREIDING (Fase 3, punt 9 — Statistiek-module):
            # "stdafwijking", "variantie", "faculteit", "combinaties" en
            # "permutaties" zijn specifieke technische termen die niemand
            # toevallig in een gewone zin gebruikt, dus die mogen breed
            # matchen. "mediaan" staat voor de zekerheid ook hier (komt
            # zelden voor buiten wiskunde-context). "gemiddelde", "modus",
            # "regressie", "correlatie" en "normaal" zijn wél gewone
            # Nederlandse woorden (vgl. "dat is normaal gesproken zo",
            # "in het gemiddelde geval", "wat is jouw modus vandaag",
            # "de correlatie is duidelijk") — die staan daarom NIET hier,
            # zie de haakje-vereiste check verderop.
            "stdafwijking", "variantie", "faculteit", "combinaties",
            "permutaties", "mediaan",
            # UITBREIDING (Fase 4, punt 10 — Symbolische algebra, via
            # SymPy): allemaal Engelse, technische functienamen die
            # niemand toevallig in een gewone Nederlandse zin gebruikt
            # (in tegenstelling tot "wortel"/"bereken"/"gemiddelde"/
            # "normaal" hierboven), dus die mogen gewoon breed matchen.
            "differentiate", "integrate_sym", "simplify_sym",
            "expand_sym", "factor_sym", "solve_sym", "solve_stelsel",
            # UITBREIDING (Fase 4, punt 11 — Fysica-engine):
            # "energie_kinetisch", "energie_potentieel", "snelheid_na",
            # "afstand_na" en "val_met_weerstand" bevatten underscores en
            # zijn technisch genoeg om breed te mogen matchen. "projectiel"
            # is ook technisch genoeg (komt zelden voor in gewone zinnen).
            # "kracht" en "arbeid" zijn wél gewone Nederlandse woorden
            # (vgl. "de kracht van je woorden", "ik ga naar mijn arbeid")
            # — die staan daarom NIET hier, zie de haakje-vereiste check
            # verderop.
            "energie_kinetisch", "energie_potentieel", "snelheid_na",
            "afstand_na", "val_met_weerstand", "projectiel",
            # UITBREIDING (Fase 5, punt 12 — Getaltheorie & combinatoriek):
            # allemaal technische termen/acroniemen die niemand toevallig
            # in een gewone Nederlandse zin gebruikt, dus die mogen breed
            # matchen.
            "is_priem", "priemgetallen", "ggd", "kgv", "modulo",
            # UITBREIDING (Fase 5, punt 14 — Extra eenheden, talstelsel-
            # conversies): allemaal Nederlandse maar duidelijk technische
            # samengestelde termen die niemand toevallig in een gewone
            # zin gebruikt.
            "naar_binair", "naar_octaal", "naar_hex", "vanuit_talstelsel",
            # UITBREIDING (Fase 5, punt 15 — Klassieke CS-algoritmes):
            # underscore-namen en eigennamen (dijkstra, levenshtein) die
            # niemand toevallig in een gewone zin gebruikt.
            "binary_search", "bubble_sort", "quick_sort",
            "bfs", "dfs", "dijkstra", "levenshtein",
            # UITBREIDING (Fase 5, punt 16 — Afronding & precisie):
            # duidelijk technische, samengestelde termen.
            "significante_cijfers", "stel_precisie_in", "reset_precisie",
            # UITBREIDING (Fase 5, punten 18-20): "som_reeks",
            # "meetkundige_reeks", "kans_dobbelsteen" en "kans_kaart"
            # bevatten underscores en zijn technisch genoeg om breed te
            # mogen matchen. "breuk" en "sigma" zijn NIET hier — "breuk"
            # is een gewoon Nederlands woord (vgl. "een breuk in mijn
            # been", "breuk met het verleden") en "sigma" wordt ook als
            # jongerentaal/slang gebruikt buiten wiskunde-context — die
            # staan daarom bij de haakje-vereiste check verderop.
            "som_reeks", "meetkundige_reeks", "kans_dobbelsteen", "kans_kaart",
        ]
        if any(re.search(rf"\b{k}\s*\(", t) for k in math_keywords):
            dbg(f"{C_BLUE}→ math (functienaam-keyword){C_RESET}")
            self.event_bus.publish("intent_math", {"expr": text})
            return True

        # "wortel", "bereken", "afgeleide", "integraal", "limiet", "dv",
        # "gemiddelde", "modus", "regressie", "correlatie", "binomiaal",
        # "normaal", "kracht", "arbeid", "breuk" en "sigma" enkel
        # herkennen als ECHTE functie-aanroep (naam direct gevolgd door
        # een openingshaakje) — zie toelichting hierboven waarom deze
        # niet in de brede math_keywords-lijst staan.
        if re.search(r'\b(wortel|bereken|afgeleide|integraal|limiet|dv|gemiddelde|modus|regressie|correlatie|binomiaal|normaal|kracht|arbeid|breuk|sigma)\s*\(', t):
            dbg(f"{C_BLUE}→ math (functienaam met haakje){C_RESET}")
            self.event_bus.publish("intent_math", {"expr": text})
            return True

        # LET OP — bewust apart gehouden van math_keywords hierboven:
        # "pi" en "e" zijn losse, korte woorden die ook buiten wiskunde-
        # context kunnen voorkomen. Enkel toevoegen als je dit risico
        # aanvaardt.
        # BUGFIX (2 aug 2026): dit was de ECHTE oorzaak van het
        # "e-mail"-probleem uit het aandachtspunt over detect_math()'s te
        # brede triggers — niet de operator-check (die was al gefixt),
        # maar DEZE regel. Python's \b (woordgrens) telt een koppelteken
        # als "geen woordteken", dus in "e-mail" ziet \b de "e" vóór het
        # streepje als een op-zichzelf-staand woord "e" — precies de
        # wiskundige constante e. We vervangen \b hier door een striktere
        # eigen check: "e"/"pi" matchen nog steeds los tussen spaties/
        # leestekens (bv. "wat is e", "3 keer pi"), maar NIET meer als ze
        # aan een koppelteken vastzitten (dus "e-mail", "up-to-date").
        math_constants = ["pi", "e"]
        if any(re.search(rf"(?<![a-zA-Z0-9-]){k}(?![a-zA-Z0-9-])", t) for k in math_constants):
            dbg(f"{C_BLUE}→ math (constante pi/e){C_RESET}")
            self.event_bus.publish("intent_math", {"expr": text})
            return True

        # UITBREIDING (Fase 5, punt 13 — Complexe getallen): "4i" (een
        # cijfer direct gevolgd door "i") herkennen we breed — niemand
        # schrijft dat toevallig in een gewone zin. Een kale, losstaande
        # "i" NIET breed matchen: dat is een extreem generieke, één-
        # letterige token (nog generieker dan "pi"/"e" hierboven, denk
        # aan Engelse tekst met "I" of losse letters/afkortingen) — het
        # risico op valse positieven weegt hier niet op tegen het nut.
        if re.search(r'\d\s*i\b', t):
            dbg(f"{C_BLUE}→ math (complex getal){C_RESET}")
            self.event_bus.publish("intent_math", {"expr": text})
            return True

        return False

    # ---------------------------------------------------------
    # Relation-check ("is een hond een dier")
    # ---------------------------------------------------------
    # Woorden die nooit het onderwerp X zijn in "is X een Y" (patroon
    # 1b hieronder). De gedeelde stopwoordenlijst plus een kleine lokale
    # aanvulling, voor het geval het gedeelde bestand ontbreekt of deze
    # woorden er niet in staan. "nova" erbij: "is nova een ai" is een
    # identiteitsvraag, geen vraag aan concepts.json.
    _GEEN_RELATIE_ONDERWERP = frozenset(_GEDEELDE_STOPWOORDEN) | frozenset({
        "het", "dit", "dat", "die", "deze", "er", "hier", "daar",
        "je", "jij", "u", "hij", "zij", "ze", "we", "wij", "jullie",
        "alles", "iets", "niets", "niks", "wat", "wie",
        "dan", "nu", "ook", "nog", "wel", "niet", "toch", "zo",
        "nova",
        # Punt 62a: vraagwoorden zijn nooit het onderwerp van een relatie
        # ("waarom is een zebra een dier" gaf 'ken waarom niet').
        "waarom", "hoe", "waar", "wanneer", "welk", "welke", "waardoor",
    })

    # Optioneel lidwoord vóór een woord, voor de vraagpatronen hieronder
    # (20 oktober 2026): "de", "het" en "een" worden toegelaten en
    # genegeerd, zodat "welke onderdelen heeft het hart" net zo werkt als
    # "welke onderdelen heeft hart". Zonder capture-groep.
    _LID = r"(?:(?:een|de|het)\s+)?"

    def _is_bekend_concept(self, woord):
        """True als dit woord in concepts.json staat (puur een opzoeking)."""
        if not self.semantic or not woord:
            return False
        try:
            senses = self.semantic.get_senses(woord)
            # Alleen echte betekenissen tellen: een automatisch aangemaakt
            # leeg woord (definitie "unknown") of een geweerlegde betekenis
            # is geen kennis. Anders zou bv. een auto-aangemaakt "apparaten"
            # het echte enkelvoud "apparaat" verdringen.
            return any(
                (not isinstance(s, dict))
                or (s.get("definition") != "unknown" and s.get("status") != "rejected")
                for s in senses
            )
        except Exception:
            return False

    def _naar_enkelvoud(self, woord):
        """
        Zoekt het enkelvoud van een (mogelijk) meervoud, ENKEL als dat
        enkelvoud als concept bestaat: 'zintuigen' -> 'zintuig',
        'auto's' -> 'auto'. Geen taalmodel: een paar vaste
        verbuigingsregels plus een controle in concepts.json. Is het
        woord zelf al bekend, dan blijft het zoals het is. Geen treffer:
        None.
        """
        woord = woord.lower().strip()
        if self._is_bekend_concept(woord):
            return woord
        kandidaten = []
        if woord.endswith("'s") and len(woord) > 3:
            kandidaten.append(woord[:-2])
        if woord.endswith("en") and len(woord) > 4:
            stam = woord[:-2]
            kandidaten.append(stam)
            # klinkerverlenging: 'benen' -> 'ben' -> 'been'
            if len(stam) >= 3 and stam[-2] in "aeou" and stam[-3] not in "aeiou":
                kandidaten.append(stam[:-2] + stam[-2] * 2 + stam[-1])
            # medeklinkverdubbeling: 'mannen' -> 'man'
            if len(stam) >= 3 and stam[-1] == stam[-2]:
                kandidaten.append(stam[:-1])
        if woord.endswith("s") and len(woord) > 3:
            kandidaten.append(woord[:-1])
        for k in kandidaten:
            if self._is_bekend_concept(k):
                return k
        return None

    def detect_relation_check(self, text):
        t = text.lower().strip().rstrip("?.")

        # 1. "is een X een Y"
        m = re.match(r"is\s+een\s+(\w+)\s+een\s+([\w\s]+)", t)
        if m:
            dbg(f"{C_BLUE}→ relation_check (patroon 'is een X een Y'): '{m.group(1).strip()}' -> '{m.group(2).strip()}'{C_RESET}")
            self.event_bus.publish("intent_relation_check", {
                "source": m.group(1).strip(),
                "target": m.group(2).strip()
            })
            # Taal & Redeneerlimieten (idee 1+2): vaste regel over alle
            # source/target-detects heen -- de EERST genoemde term
            # (source) als concept-kandidaat, voor consistentie/
            # voorspelbaarheid i.p.v. een per-geval-verschillende
            # inschatting van "welke term is interessanter".
            self._laatste_concept_kandidaat = m.group(1).strip()
            return True

        # 1b. "is X een Y" -- zonder lidwoord vóór X (9 oktober 2026,
        # nova_state.md punt 30c). Nodig voor werkwoorden en woorden die
        # je zonder "een" gebruikt: "is wandelen een activiteit". Na
        # patroon 1 (dat "is een X een Y" al opving) en vóór patroon 2.
        # Breed patroon, dus X mag geen stopwoord zijn: anders zou
        # "is het een goed idee" / "is er een probleem" / "is dit een
        # test" als kennisvraag gelezen worden.
        m = re.match(r"is\s+(\w+)\s+een\s+([\w\s]+)", t)
        if m and m.group(1) not in self._GEEN_RELATIE_ONDERWERP:
            dbg(f"{C_BLUE}→ relation_check (patroon 'is X een Y'): '{m.group(1).strip()}' -> '{m.group(2).strip()}'{C_RESET}")
            self.event_bus.publish("intent_relation_check", {
                "source": m.group(1).strip(),
                "target": m.group(2).strip(),
                # Kevin typte GEEN "een" vóór X -- het antwoord spiegelt
                # dat ("Ja, wandelen is een activiteit" i.p.v. "Ja, een
                # wandelen ..."). De andere patronen geven dit veld niet
                # mee; chat.py gebruikt dan True als standaard.
                "lidwoord": False,
            })
            self._laatste_concept_kandidaat = m.group(1).strip()
            return True

        # 1c. "is de X een Y", "is het X een Y", "is X de Y" en "is X Y"
        # (20 oktober 2026). Vangnet NA de patronen hierboven. Zonder enig
        # lidwoord ("is sneeuw neerslag") is de zin te breed om blind te
        # vertrouwen: dan moeten X en Y allebei een BEKEND, enkel woord
        # zijn in concepts.json. Anders vallen we gewoon door.
        m = re.match(r"is\s+(?:(een|de|het)\s+)?(\w+)\s+(?:(een|de|het)\s+)?([\w\s]+)$", t)
        if m:
            art_y = m.group(3)
            x = m.group(2)
            y = m.group(4).strip()
            if (x not in self._GEEN_RELATIE_ONDERWERP
                    and x not in ("een", "de", "het")
                    and not y.startswith(("onderdeel", "gerelateerd"))):
                if art_y:
                    ok = True
                else:
                    ok = (" " not in y
                          and self._is_bekend_concept(x)
                          and self._is_bekend_concept(y))
                if ok:
                    dbg(f"{C_BLUE}→ relation_check (patroon 'is X Y' met/zonder lidwoord): '{x}' -> '{y}'{C_RESET}")
                    self.event_bus.publish("intent_relation_check", {
                        "source": x,
                        "target": y,
                        "lidwoord": False,
                    })
                    self._laatste_concept_kandidaat = x
                    return True

        # 2. "X is een Y"
        m = re.match(r"(\w+)\s+is\s+een\s+([\w\s]+)", t)
        if m and m.group(1) not in self._GEEN_RELATIE_ONDERWERP:
            dbg(f"{C_BLUE}→ relation_check (patroon 'X is een Y'): '{m.group(1).strip()}' -> '{m.group(2).strip()}'{C_RESET}")
            self.event_bus.publish("intent_relation_check", {
                "source": m.group(1).strip(),
                "target": m.group(2).strip()
            })
            self._laatste_concept_kandidaat = m.group(1).strip()
            return True

        return False

    # ---------------------------------------------------------
    # Part-of-check ("is een snaar onderdeel van een orkest",
    # "zit een wiel in een fiets") — analoog aan detect_relation_check,
    # maar voor part_of i.p.v. is_a. Nieuw (11 juli 2026).
    # ---------------------------------------------------------
    def detect_part_of_check(self, text):
        t = text.lower().strip().rstrip("?.")

        # 1. "is een X onderdeel van een Y" / "is een X een onderdeel van Y"
        m = re.match(r"is\s+" + self._LID + r"(\w+)\s+(?:een\s+)?onderdeel\s+van\s+" + self._LID + r"([\w\s]+)", t)
        if m and m.group(1) not in self._GEEN_RELATIE_ONDERWERP:
            dbg(f"{C_BLUE}→ part_of_check (patroon 'is een X onderdeel van Y'): '{m.group(1).strip()}' -> '{m.group(2).strip()}'{C_RESET}")
            self.event_bus.publish("intent_part_of_check", {
                "source": m.group(1).strip(),
                "target": m.group(2).strip()
            })
            # Taal & Redeneerlimieten (idee 1+2): zelfde vaste
            # source-regel als relation_check hierboven.
            self._laatste_concept_kandidaat = m.group(1).strip()
            return True

        # 2. "zit een X in een Y"
        m = re.match(r"zit\s+" + self._LID + r"(\w+)\s+in\s+" + self._LID + r"([\w\s]+)", t)
        if m:
            dbg(f"{C_BLUE}→ part_of_check (patroon 'zit een X in Y'): '{m.group(1).strip()}' -> '{m.group(2).strip()}'{C_RESET}")
            self.event_bus.publish("intent_part_of_check", {
                "source": m.group(1).strip(),
                "target": m.group(2).strip()
            })
            self._laatste_concept_kandidaat = m.group(1).strip()
            return True

        return False
    
    # ---------------------------------------------------------
    # Subtypes-vraag ("welke soorten dier ken je", "noem soorten
    # van dier", "wat zijn allemaal dieren") — omgekeerde is_a-
    # lookup. Nieuw (12 juli 2026).
    # ---------------------------------------------------------
    def detect_subtypes_query(self, text):
        t = text.lower().strip().rstrip("?.")

        # 1. "welke soorten X ken je" / "welke soorten van X ken je"
        m = re.match(r"welke\s+soorten\s+(?:van\s+)?" + self._LID + r"(\w+)\s+ken\s+je", t)
        if m:
            dbg(f"{C_BLUE}→ subtypes_query (patroon 'welke soorten X ken je'): '{m.group(1).strip()}'{C_RESET}")
            self.event_bus.publish("intent_subtypes_query", {
                "target": m.group(1).strip()
            })
            self._laatste_concept_kandidaat = m.group(1).strip()
            return True

        # 1b. Meervoudsvorm: "welke zintuigen ken je", "welke dieren ken
        # je" (20 oktober 2026). Het meervoud wordt via _naar_enkelvoud()
        # terugvertaald naar een BESTAAND concept; lukt dat niet, dan
        # valt de zin gewoon door naar de rest van de router.
        m = re.match(r"welke\s+([\w']+)\s+ken\s+je", t)
        if m and m.group(1) not in ("soorten", "onderdelen", "dingen", "woorden",
                                    "betekenissen", "relaties", "concepten",
                                    "begrippen", "zaken", "talen"):
            enkelvoud = self._naar_enkelvoud(m.group(1))
            if enkelvoud:
                dbg(f"{C_BLUE}→ subtypes_query (patroon 'welke X(meervoud) ken je'): '{m.group(1)}' -> '{enkelvoud}'{C_RESET}")
                self.event_bus.publish("intent_subtypes_query", {
                    "target": enkelvoud
                })
                self._laatste_concept_kandidaat = enkelvoud
                return True

        # 2. "noem soorten van X" / "noem soorten X"
        m = re.match(r"noem\s+soorten\s+(?:van\s+)?" + self._LID + r"(\w+)", t)
        if m:
            dbg(f"{C_BLUE}→ subtypes_query (patroon 'noem soorten X'): '{m.group(1).strip()}'{C_RESET}")
            self.event_bus.publish("intent_subtypes_query", {
                "target": m.group(1).strip()
            })
            self._laatste_concept_kandidaat = m.group(1).strip()
            return True

        # 3. "wat zijn allemaal X" (bv. "wat zijn allemaal dieren")
        m = re.match(r"wat\s+zijn\s+allemaal\s+([\w\s]+)", t)
        if m:
            dbg(f"{C_BLUE}→ subtypes_query (patroon 'wat zijn allemaal X'): '{m.group(1).strip()}'{C_RESET}")
            self.event_bus.publish("intent_subtypes_query", {
                "target": m.group(1).strip()
            })
            self._laatste_concept_kandidaat = m.group(1).strip()
            return True

        return False

    # ---------------------------------------------------------
    # Parts-vraag ("welke onderdelen heeft fiets", "waar bestaat
    # een orkest uit", "wat zit er allemaal in een gitaar") —
    # omgekeerde part_of-lookup, analoog aan detect_subtypes_query
    # hierboven. Nieuw idee #1 uit reasoning_engine_ideeen_roadmap.md.
    # ---------------------------------------------------------
    def detect_parts_query(self, text):
        t = text.lower().strip().rstrip("?.")

        # 1. "welke onderdelen heeft X" / "welke onderdelen heeft een X"
        m = re.match(r"welke\s+onderdelen\s+heeft\s+" + self._LID + r"(\w+)", t)
        if m:
            dbg(f"{C_BLUE}→ parts_query (patroon 'welke onderdelen heeft X'): '{m.group(1).strip()}'{C_RESET}")
            self.event_bus.publish("intent_parts_query", {
                "target": m.group(1).strip()
            })
            self._laatste_concept_kandidaat = m.group(1).strip()
            return True

        # 2. "waar bestaat X uit" / "waaruit bestaat X"
        m = re.match(r"(?:waar\s+bestaat|waaruit\s+bestaat)\s+" + self._LID + r"(\w+)(?:\s+uit)?$", t)
        if m:
            dbg(f"{C_BLUE}→ parts_query (patroon 'waar bestaat X uit'): '{m.group(1).strip()}'{C_RESET}")
            self.event_bus.publish("intent_parts_query", {
                "target": m.group(1).strip()
            })
            self._laatste_concept_kandidaat = m.group(1).strip()
            return True

        # 3. "wat zit er allemaal in X" / "wat zit er in een X"
        m = re.match(r"wat\s+zit\s+er\s+(?:allemaal\s+)?in\s+" + self._LID + r"(\w+)", t)
        if m:
            dbg(f"{C_BLUE}→ parts_query (patroon 'wat zit er in X'): '{m.group(1).strip()}'{C_RESET}")
            self.event_bus.publish("intent_parts_query", {
                "target": m.group(1).strip()
            })
            self._laatste_concept_kandidaat = m.group(1).strip()
            return True

        return False

    # ---------------------------------------------------------
    # Related-to-check ("is X gerelateerd aan Y", "heeft X iets te
    # maken met Y") — analoog aan detect_part_of_check hierboven, maar
    # voor de related_to-keten. Idee #2 uit
    # reasoning_engine_ideeen_roadmap.md.
    # ---------------------------------------------------------
    def detect_related_to_check(self, text):
        t = text.lower().strip().rstrip("?.")

        # 1. "is X gerelateerd aan Y"
        m = re.match(r"is\s+" + self._LID + r"(\w+)\s+gerelateerd\s+aan\s+" + self._LID + r"([\w\s]+)", t)
        if m:
            dbg(f"{C_BLUE}→ related_to_check (patroon 'is X gerelateerd aan Y'): '{m.group(1).strip()}' -> '{m.group(2).strip()}'{C_RESET}")
            self.event_bus.publish("intent_related_to_check", {
                "source": m.group(1).strip(),
                "target": m.group(2).strip()
            })
            # Taal & Redeneerlimieten (idee 1+2): zelfde vaste
            # source-regel als relation_check/part_of_check hierboven.
            self._laatste_concept_kandidaat = m.group(1).strip()
            return True

        # 2. "heeft X iets te maken met Y" / "heeft X te maken met Y"
        m = re.match(r"heeft\s+" + self._LID + r"(\w+)\s+(?:iets\s+)?te\s+maken\s+met\s+" + self._LID + r"([\w\s]+)", t)
        if m:
            dbg(f"{C_BLUE}→ related_to_check (patroon 'heeft X te maken met Y'): '{m.group(1).strip()}' -> '{m.group(2).strip()}'{C_RESET}")
            self.event_bus.publish("intent_related_to_check", {
                "source": m.group(1).strip(),
                "target": m.group(2).strip()
            })
            self._laatste_concept_kandidaat = m.group(1).strip()
            return True

        return False

    # ---------------------------------------------------------
    # Causale check ("leidt X tot Y", "veroorzaakt X Y", "zorgt X voor Y",
    # "kan X Y veroorzaken") — Semantic Fase 8.2, 11 oktober 2026.
    #
    # Wordt in route() VROEG aangeroepen (stap 2F, vóór de tabel met
    # tijd/kalender/weer): de zinnen beginnen met een eigen, duidelijk
    # werkwoord, en zo kan "leidt regen tot tijd" niet door een los
    # klokwoord als tijdsvraag opgevangen worden. X moet 1 woord zijn
    # (zelfde grens als relation_check/part_of_check): "leidt zware
    # regen tot modder" leest 'zware' als X -- bekende, aanvaarde grens.
    # ---------------------------------------------------------
    _ART = r"(?:(?:een|de|het)\s+)?"
    _CAUSALE_CHECK_PATRONEN = [
        ("leidt X tot Y", re.compile(r"^leidt\s+" + _ART + r"(\w+)\s+tot\s+" + _ART + r"([\w\s]+)$")),
        ("veroorzaakt X Y", re.compile(r"^veroorzaakt\s+" + _ART + r"(\w+)\s+" + _ART + r"([\w\s]+)$")),
        ("zorgt X voor Y", re.compile(r"^zorgt\s+" + _ART + r"(\w+)\s+voor\s+" + _ART + r"([\w\s]+)$")),
        ("kan X Y veroorzaken", re.compile(r"^kan\s+" + _ART + r"(\w+)\s+" + _ART + r"([\w\s]+?)\s+veroorzaken$")),
    ]

    # ---------------------------------------------------------
    # Hypothetisch redeneren (Taal & Redeneerlimieten, idee 4)
    # "stel dat een hond een meubel is" -> tijdelijke aanname, enkel in
    # het RAM-geheugen (modules/knowledge/hypothese.py). part_of-patronen
    # staan VOOR is_a, anders leest "een wiel een deel van een auto is"
    # fout als "wiel is een 'deel van een auto'".
    # ---------------------------------------------------------
    _HYP_START = re.compile(
        r"^(?:stel je voor dat|stel dat|stel|veronderstel dat|veronderstel|"
        r"neem aan dat|neem aan|laten we aannemen dat)\s+(.+)$")
    _HYP_ART = r"(?:(?:een|de|het)\s+)?"
    _HYP_PATRONEN = [
        ("part_of", re.compile(r"^" + _HYP_ART + r"(\w+)\s+(?:een\s+)?(?:onderdeel|deel)\s+van\s+" + _HYP_ART + r"([\w\s]+?)\s+(?:is|zijn)$")),
        ("causes", re.compile(r"^" + _HYP_ART + r"(\w+)\s+" + _HYP_ART + r"([\w\s]+?)\s+veroorzaakt$")),
        ("causes", re.compile(r"^" + _HYP_ART + r"(\w+)\s+tot\s+" + _HYP_ART + r"([\w\s]+?)\s+leidt$")),
        ("is_a", re.compile(r"^" + _HYP_ART + r"(\w+)\s+(?:een|de|het)\s+([\w\s]+?)\s+(?:is|zijn)$")),
    ]
    _HYP_GEVOLG = frozenset({
        "wat zou dat betekenen", "wat zou dat dan betekenen", "wat betekent dat dan",
        "wat volgt daaruit", "wat volgt er dan", "wat zou daaruit volgen",
        "wat zou er dan gebeuren", "wat gebeurt er dan",
    })
    _HYP_WIS = re.compile(
        r"^(?:(?:wis|verwijder) (?:de |alle |mijn )?aannames?|"
        r"laat (?:de |alle )?aannames? vallen|terug naar de feiten)$")
    _HYP_TOON = re.compile(
        r"^(?:welke aannames(?: heb ik| neem je aan| neem ik aan)?|"
        r"wat neem (?:je|ik) aan|toon (?:de )?aannames)$")

    # ---------------------------------------------------------
    # Terugblikken / case-based reasoning (Taal & Redeneerlimieten, idee 3)
    # Het automatische deel ("je vroeg dit eerder al") zit volledig in
    # modules/knowledge/case_herinnering.py en luistert zelf mee op de
    # kennis-intents; hier staan alleen de expliciete zinnen.
    # ---------------------------------------------------------
    _CASE_FILLER = r"(?:(?:al|eens|eerder|ooit)\s+)*"
    _CASE_VORIGE = re.compile(
        r"^(?:heb ik (?:dit|dat|deze vraag|die vraag) " + _CASE_FILLER + r"gevraagd|"
        r"vroeg ik (?:dit|dat)(?: (?:al|eens|eerder|ooit))+|"
        r"hebben we (?:dit|dat) " + _CASE_FILLER + r"gehad)$")
    _CASE_LAATST = re.compile(
        r"^wanneer (?:vroeg|heb) ik (?:je )?(?:dit|dat) (?:voor het )?laatst(?: gevraagd)?$")
    _CASE_UIT = re.compile(
        r"^(?:stop met (?:het )?terugblikken|geen terugblikken meer|blik niet (?:meer )?terug)$")
    _CASE_AAN = re.compile(
        r"^(?:blik weer terug|begin weer met terugblikken|"
        r"(?:doe|zet) (?:het )?terugblikken weer aan)$")

    def detect_case_herinnering(self, text):
        if self.event_bus.modules.get("case_herinnering") is None:
            return False
        t = text.lower().strip().rstrip("?.! ")
        for patroon, event in (
            (self._CASE_VORIGE, "intent_case_herinnering_vorige"),
            (self._CASE_LAATST, "intent_case_herinnering_laatst"),
            (self._CASE_UIT, "intent_case_herinnering_uit"),
            (self._CASE_AAN, "intent_case_herinnering_aan"),
        ):
            if patroon.match(t):
                dbg(f"{C_BLUE}→ {event}{C_RESET}")
                self.event_bus.publish(event, {})
                self._emit_topic("terugblik", bron="detect")
                return True
        return False

    # ---------------------------------------------------------
    # Woordkandidaten (punt 83): nieuwe woorden uit definities en
    # voorbeeldzinnen. De teller en de voorstellen zitten in
    # modules/knowledge/woord_kandidaten.py; hier staan alleen de commando's.
    # Bewust "woord"/"woorden" in de zin, zodat ze niet botsen met
    # "neem N over" en "laat N vallen" van knowledge_proposals.py.
    # ---------------------------------------------------------
    _WK_TOON = re.compile(
        r"^(?:nieuwe woorden|woordkandidaten|toon (?:de )?woordkandidaten|"
        r"welke nieuwe woorden (?:heb je|zijn er))$")
    _WK_NEEM = re.compile(r"^neem woord (\d{1,3}) over$")
    _WK_NEEM_ALLES = re.compile(r"^neem alle (?:nieuwe )?woorden over$")
    _WK_VALLEN = re.compile(r"^laat woord (\d{1,3}) vallen$")

    # Is_a-voorstellen uit definities (punt 91, 26 december 2026). De zoekregels
    # staan in core/definitie_is_a.py, het klaarzetten in
    # modules/knowledge/definitie_voorstellen.py; hier staat alleen het commando.
    _DV_COMMANDO = re.compile(
        r"^(?:definities lezen|lees (?:de )?definities|voorstellen uit definities)"
        r"(?: (\d{1,2}))?$")

    def detect_definitie_voorstellen(self, text):
        if self.event_bus.modules.get("definitie_voorstellen") is None:
            return False
        t = text.lower().strip().rstrip("?.! ")
        m = self._DV_COMMANDO.match(t)
        if not m:
            return False
        dbg(f"{C_BLUE}→ intent_definitie_voorstellen{C_RESET}")
        self.event_bus.publish("intent_definitie_voorstellen",
                               {"aantal": int(m.group(1)) if m.group(1) else None})
        return True

    def detect_woord_kandidaten(self, text):
        if self.event_bus.modules.get("woord_kandidaten") is None:
            return False
        t = text.lower().strip().rstrip("?.! ")
        if self._WK_TOON.match(t):
            dbg(f"{C_BLUE}→ intent_woord_kandidaten_toon{C_RESET}")
            self.event_bus.publish("intent_woord_kandidaten_toon", {})
            return True
        m = self._WK_NEEM.match(t)
        if m:
            dbg(f"{C_BLUE}→ intent_woord_kandidaten_neem{C_RESET}")
            self.event_bus.publish("intent_woord_kandidaten_neem",
                                   {"nummer": int(m.group(1)), "alles": False})
            return True
        if self._WK_NEEM_ALLES.match(t):
            dbg(f"{C_BLUE}→ intent_woord_kandidaten_neem{C_RESET}")
            self.event_bus.publish("intent_woord_kandidaten_neem",
                                   {"nummer": None, "alles": True})
            return True
        m = self._WK_VALLEN.match(t)
        if m:
            dbg(f"{C_BLUE}→ intent_woord_kandidaten_vallen{C_RESET}")
            self.event_bus.publish("intent_woord_kandidaten_vallen",
                                   {"nummer": int(m.group(1))})
            return True
        return False

    def detect_hypothese(self, text):
        hyp = self.event_bus.modules.get("hypothese")
        if hyp is None:
            return False
        t = text.lower().strip().rstrip("?.! ")

        if self._HYP_WIS.match(t):
            self.event_bus.publish("intent_hypothese_wis", {})
            self._emit_topic("hypothese", bron="detect")
            return True
        if self._HYP_TOON.match(t):
            self.event_bus.publish("intent_hypothese_toon", {})
            self._emit_topic("hypothese", bron="detect")
            return True
        # Gevolg-vragen enkel als er aannames zijn; anders niets claimen
        # ("wat betekent dat dan" kan ook een gewone vraag zijn).
        if t in self._HYP_GEVOLG and hyp.heeft_aannames():
            self.event_bus.publish("intent_hypothese_gevolg", {})
            self._emit_topic("hypothese", bron="detect")
            return True

        m0 = self._HYP_START.match(t)
        if not m0:
            return False
        rest = m0.group(1).strip()
        for relatie, patroon in self._HYP_PATRONEN:
            m = patroon.match(rest)
            if not m:
                continue
            bron, doel = m.group(1).strip(), m.group(2).strip()
            if not bron or not doel or bron in self._GEEN_RELATIE_ONDERWERP:
                continue
            dbg(f"{C_BLUE}→ hypothese ({relatie}): '{bron}' -> '{doel}'{C_RESET}")
            self.event_bus.publish("intent_hypothese_stel", {
                "subject": bron, "relation": relatie, "target": doel})
            self._emit_topic("hypothese", bron="detect", concept=bron)
            return True
        return False

    def detect_causes_check(self, text):
        t = text.lower().strip().rstrip("?.! ")

        for naam, patroon in self._CAUSALE_CHECK_PATRONEN:
            m = patroon.match(t)
            if not m:
                continue

            source = m.group(1).strip()
            target = m.group(2).strip()

            # "zorgt hij voor het eten" / "leidt dat tot problemen" zijn
            # geen kennisvragen: voornaamwoorden/stopwoorden zijn nooit X.
            if not source or not target or source in self._GEEN_RELATIE_ONDERWERP:
                continue

            dbg(f"{C_BLUE}→ causes_check (patroon '{naam}'): '{source}' -> '{target}'{C_RESET}")
            self.event_bus.publish("intent_causes_check", {
                "source": source,
                "target": target
            })
            # Eigen Layer 2-topic, en X als concept voor last_context
            # (zelfde vaste "eerst genoemde term"-regel als de andere
            # source/target-detects).
            self._emit_topic("causes_check", bron="detect", concept=source)
            return True

        return False

    # Punt 72c: doelvragen. De normalizer maakt van "is een boek iets om te lezen" de vorm
    # "wordt boek gebruikt om te lezen". Hier wordt die vorm herkend en als relatiecheck verstuurd
    # (met relatie="doel", zodat ChatModule.on_relation_check het naar de doel-afhandeling stuurt).
    _DOEL_CHECK = re.compile(
        r"^wordt (?P<x>[a-zà-ÿ\-]+(?: [a-zà-ÿ\-]+)?) gebruikt "
        r"(?P<d>(?:om (?:mee )?te|tegen|voor) [a-zà-ÿ\-]+(?: [a-zà-ÿ\-]+)?)$"
    )

    def detect_doel_check(self, text):
        t = text.lower().strip().rstrip("?.! ")
        m = self._DOEL_CHECK.match(t)
        if not m:
            return False
        source = m.group("x").strip()
        if not source or source in self._GEEN_RELATIE_ONDERWERP:
            return False
        dbg(f"{C_BLUE}→ doel_check: '{source}' -> '{m.group('d')}'{C_RESET}")
        self.event_bus.publish("intent_relation_check", {
            "source": source,
            "target": m.group("d"),
            "relatie": "doel",
        })
        self._emit_topic("relation_check", bron="detect", concept=source)
        return True

    # ---------------------------------------------------------
    # Temporal Semantics, Fase 9.1 -- ontstaansjaar van een woord.
    #
    # Leerzinnen: "X bestaat (al) sinds 1991", "X ontstond in 1991",
    #             "X is ontstaan in 1991"
    # Vragen:     "wanneer ontstond X", "wanneer is X ontstaan",
    #             "sinds wanneer bestaat X", "hoe lang bestaat X al"
    # Enkel hele jaartallen. Onderwerp: max. 3 woorden en geen
    # voornaamwoord/stopwoord ("ik bestaat sinds 1991" is geen kennis).
    # ---------------------------------------------------------
    _TEMP_ART = r"(?:(?:een|de|het)\s+)?"
    _TEMPORAL_LEER_PATRONEN = [
        re.compile(r"^" + _TEMP_ART + r"([\w\s]+?)\s+bestaat\s+(?:al\s+)?sinds\s+(\d{1,4})$"),
        re.compile(r"^" + _TEMP_ART + r"([\w\s]+?)\s+ontstond\s+in\s+(\d{1,4})$"),
        re.compile(r"^" + _TEMP_ART + r"([\w\s]+?)\s+is\s+ontstaan\s+in\s+(\d{1,4})$"),
    ]
    _TEMPORAL_VRAAG_PATRONEN = [
        ("wanneer", re.compile(r"^wanneer\s+ontstond\s+" + _TEMP_ART + r"([\w\s]+)$")),
        ("wanneer", re.compile(r"^wanneer\s+is\s+" + _TEMP_ART + r"([\w\s]+?)\s+ontstaan$")),
        ("wanneer", re.compile(r"^sinds\s+wanneer\s+bestaat\s+" + _TEMP_ART + r"([\w\s]+)$")),
        ("hoelang", re.compile(r"^hoe\s?lang\s+bestaat\s+" + _TEMP_ART + r"([\w\s]+?)\s+al$")),
    ]

    # ---- Fase 9.2: periodes ----
    # Leren:  "X was van 1991 tot 2005 (een) niche", "X was tussen 1991 en 2005 niche",
    #         "X is van 2010 tot nu dominant", "X is sinds 2010 dominant"
    # Vragen: "wat was X in 2003", "tijdlijn van X"
    # Wissen: "wis de periodes van X" (NIET "vergeet": dat is het bestaande geheugencommando)
    _TEMPORAL_PERIODE_LEER_PATRONEN = [
        re.compile(r"^" + _TEMP_ART + r"([\w\s]+?)\s+(?:was|is)\s+van\s+(\d{1,4})\s+tot\s+(\d{1,4})\s+([\w\s]+)$"),
        re.compile(r"^" + _TEMP_ART + r"([\w\s]+?)\s+(?:was|is)\s+tussen\s+(\d{1,4})\s+en\s+(\d{1,4})\s+([\w\s]+)$"),
        re.compile(r"^" + _TEMP_ART + r"([\w\s]+?)\s+(?:is|was)\s+van\s+(\d{1,4})\s+tot\s+(nu)\s+([\w\s]+)$"),
        re.compile(r"^" + _TEMP_ART + r"([\w\s]+?)\s+is\s+sinds\s+(\d{1,4})()\s+([\w\s]+)$"),
    ]
    _TEMPORAL_PERIODE_VRAAG = re.compile(r"^wat\s+was\s+" + _TEMP_ART + r"([\w\s]+?)\s+in\s+(\d{1,4})$")
    _TEMPORAL_TIJDLIJN = re.compile(r"^(?:geef\s+(?:me\s+)?)?(?:de\s+)?tijdlijn\s+(?:van\s+)?" + _TEMP_ART + r"([\w\s]+)$")
    _TEMPORAL_PERIODES_WIS = re.compile(r"^(?:wis|verwijder)\s+(?:de\s+)?(?:periodes|tijdlijn)\s+(?:van\s+)?" + _TEMP_ART + r"([\w\s]+)$")

    def _temporal_label_ok(self, label):
        woorden = label.split()
        if not woorden or len(woorden) > 3:
            return False
        if woorden[0].isdigit() or woorden[0] in ("nu", "tot", "en", "van", "sinds"):
            return False
        return True

    def detect_temporal_periode(self, text):
        from datetime import datetime
        huidig = datetime.now().year
        t = text.lower().strip().rstrip("?.! ")

        for patroon in self._TEMPORAL_PERIODE_LEER_PATRONEN:
            m = patroon.match(t)
            if not m:
                continue
            onderwerp = m.group(1).strip()
            van = int(m.group(2))
            tot_tekst = m.group(3)
            label = m.group(4).strip()
            tot = None if tot_tekst in ("", "nu") else int(tot_tekst)
            if not self._temporal_onderwerp_ok(onderwerp) or not self._temporal_label_ok(label):
                continue
            if van < 1 or van > huidig or (tot is not None and (tot < van or tot > huidig)):
                continue
            dbg(f"{C_BLUE}→ temporal_periode_leer: '{onderwerp}' {van}-{tot} '{label}'{C_RESET}")
            self.event_bus.publish("intent_temporal_periode_leer", {
                "word": onderwerp, "van": van, "tot": tot, "label": label
            })
            self._emit_topic("tijdlijn", bron="detect", concept=onderwerp)
            return True

        m = self._TEMPORAL_PERIODE_VRAAG.match(t)
        if m:
            onderwerp = m.group(1).strip()
            jaar = int(m.group(2))
            if self._temporal_onderwerp_ok(onderwerp) and 1 <= jaar <= huidig:
                dbg(f"{C_BLUE}→ temporal_periode_query: '{onderwerp}' in {jaar}{C_RESET}")
                self.event_bus.publish("intent_temporal_periode_query", {
                    "word": onderwerp, "jaar": jaar
                })
                self._emit_topic("tijdlijn", bron="detect", concept=onderwerp)
                return True

        m = self._TEMPORAL_TIJDLIJN.match(t)
        if m:
            onderwerp = m.group(1).strip()
            if self._temporal_onderwerp_ok(onderwerp):
                dbg(f"{C_BLUE}→ temporal_tijdlijn: '{onderwerp}'{C_RESET}")
                self.event_bus.publish("intent_temporal_tijdlijn", {"word": onderwerp})
                self._emit_topic("tijdlijn", bron="detect", concept=onderwerp)
                return True

        m = self._TEMPORAL_PERIODES_WIS.match(t)
        if m:
            onderwerp = m.group(1).strip()
            if self._temporal_onderwerp_ok(onderwerp):
                dbg(f"{C_BLUE}→ temporal_periodes_wis: '{onderwerp}'{C_RESET}")
                self.event_bus.publish("intent_temporal_periodes_wis", {"word": onderwerp})
                self._emit_topic("tijdlijn", bron="detect", concept=onderwerp)
                return True

        return False

    # ---- Fase 9.3: omgekeerd (welke woorden ontstonden wanneer) ----
    # "wat bestond er in 1990", "wat ontstond er in 1991",
    # "wat ontstond er tussen 1950 en 1960", "wat ontstond er voor 1900",
    # "wat ontstond er na 1990"
    _TEMPORAL_OMGEKEERD_PATRONEN = [
        ("bestond", re.compile(r"^wat\s+bestond\s+er\s+(?:al\s+)?in\s+(\d{1,4})$")),
        ("exact", re.compile(r"^wat\s+ontstond\s+er\s+in\s+(\d{1,4})$")),
        ("tussen", re.compile(r"^wat\s+ontstond\s+er\s+tussen\s+(\d{1,4})\s+en\s+(\d{1,4})$")),
        ("voor", re.compile(r"^wat\s+ontstond\s+er\s+voor\s+(\d{1,4})$")),
        ("na", re.compile(r"^wat\s+ontstond\s+er\s+na\s+(\d{1,4})$")),
    ]

    def detect_temporal_omgekeerd(self, text):
        from datetime import datetime
        huidig = datetime.now().year
        t = text.lower().strip().rstrip("?.! ")

        for vorm, patroon in self._TEMPORAL_OMGEKEERD_PATRONEN:
            m = patroon.match(t)
            if not m:
                continue
            jaren = [int(g) for g in m.groups()]
            if any(j < 1 or j > huidig for j in jaren):
                continue

            if vorm == "bestond":
                van, tot = None, jaren[0]
            elif vorm == "exact":
                van, tot = jaren[0], jaren[0]
            elif vorm == "tussen":
                van, tot = jaren[0], jaren[1]
                if van > tot:
                    continue
            elif vorm == "voor":
                van, tot = None, jaren[0] - 1
            else:  # "na"
                van, tot = jaren[0] + 1, None

            dbg(f"{C_BLUE}→ temporal_omgekeerd ({vorm}): {van}..{tot}{C_RESET}")
            self.event_bus.publish("intent_temporal_omgekeerd", {
                "vorm": vorm, "van": van, "tot": tot, "jaar": jaren[0]
            })
            self._emit_topic("tijdlijn", bron="detect")
            return True

        return False

    # ---------------------------------------------------------
    # Zekerheidsvragen (Semantic Fase 10.1)
    # "hoe zeker ben je dat een hond een dier is"
    # "hoe zeker ben je dat wiel onderdeel is van auto"
    # "hoe zeker ben je dat roken kanker veroorzaakt"
    # De uitleg zelf doet modules/knowledge/uncertainty.py.
    # ---------------------------------------------------------
    _ZEKER_PREFIX = r"^(?:hoe zeker ben je (?:ervan )?dat|ben je zeker dat|weet je zeker dat|hoe zeker weet je dat|waarom ben je (?:er )?(?:niet )?zeker (?:van )?dat)\s+"
    _ZEKER_ART = r"(?:(?:een|de|het)\s+)?"
    _ZEKERHEID_PATRONEN = [
        ("is_a", re.compile(_ZEKER_PREFIX + _ZEKER_ART + r"(\w+) een ([\w\s]+?) is$")),
        ("part_of", re.compile(_ZEKER_PREFIX + _ZEKER_ART + r"(\w+) onderdeel is van " + _ZEKER_ART + r"([\w\s]+)$")),
        ("part_of", re.compile(_ZEKER_PREFIX + _ZEKER_ART + r"(\w+) een onderdeel van " + _ZEKER_ART + r"([\w\s]+?) is$")),
        ("causes", re.compile(_ZEKER_PREFIX + _ZEKER_ART + r"(\w+) " + _ZEKER_ART + r"([\w\s]+?) veroorzaakt$")),
        ("causes", re.compile(_ZEKER_PREFIX + _ZEKER_ART + r"(\w+) tot " + _ZEKER_ART + r"([\w\s]+?) leidt$")),
        # meervoud: "honden dieren zijn", "wielen onderdelen zijn van auto", "... veroorzaken", "... leiden"
        ("is_a", re.compile(_ZEKER_PREFIX + r"(\w+) ([\w\s]+?) zijn$")),
        ("part_of", re.compile(_ZEKER_PREFIX + r"(\w+) (?:onderdeel|onderdelen) zijn van " + _ZEKER_ART + r"([\w\s]+)$")),
        ("causes", re.compile(_ZEKER_PREFIX + r"(\w+) " + _ZEKER_ART + r"([\w\s]+?) veroorzaken$")),
        ("causes", re.compile(_ZEKER_PREFIX + r"(\w+) tot " + _ZEKER_ART + r"([\w\s]+?) leiden$")),
    ]

    def detect_uncertainty(self, text):
        t = text.lower().strip().rstrip("?.! ").strip()
        for rel_type, patroon in self._ZEKERHEID_PATRONEN:
            m = patroon.match(t)
            if not m:
                continue
            bron = m.group(1).strip()
            doel = m.group(2).strip()
            if not bron or not doel or bron in self._GEEN_RELATIE_ONDERWERP:
                continue
            if doel in self._GEEN_RELATIE_ONDERWERP:
                continue
            if len(doel.split()) > 3:
                continue
            dbg(f"{C_BLUE}→ uncertainty: {bron} {rel_type} {doel}{C_RESET}")
            event = "intent_uncertainty_why" if t.startswith("waarom") else "intent_uncertainty_query"
            self.event_bus.publish(event, {
                "relation_type": rel_type, "source": bron, "target": doel})
            self._emit_topic("zekerheid", bron="detect", concept=bron)
            return True
        return False

    # ---------------------------------------------------------
    # Onzekerheidslijst en keuzes (Semantic Fase 10.2)
    # "wat weet je niet zeker?" / "wat weet je niet zeker over hond?"
    # "bevestig 3" / "wijs af 3" (nummers uit de laatst getoonde lijst)
    # ---------------------------------------------------------
    _ONZEKER_LIJST_PATRONEN = [
        re.compile(r"^(?:wat|welke \w+) weet je (?:niet zeker|nog niet zeker)(?: (?:over|van) (?:een |de |het )?([\w\s]+))?$"),
        re.compile(r"^(?:wat|welke \w+) is er onzeker(?: (?:over|van) (?:een |de |het )?([\w\s]+))?$"),
        re.compile(r"^(?:toon|geef|laat) (?:me |mij )?(?:je )?onzekere (?:kennis|relaties|dingen)(?: (?:over|van) (?:een |de |het )?([\w\s]+))?$"),
    ]
    _ONZEKER_KEUZE = re.compile(
        r"^(bevestig|wijs af)\s+(?:nummer |nr\.? )?(\d{1,2})(?:\s+(?:met|betekenis)\s+(?:betekenis )?(\d{1,2}))?$")

    def detect_uncertainty_lijst(self, text):
        t = text.lower().strip().rstrip("?.! ").strip()
        for patroon in self._ONZEKER_LIJST_PATRONEN:
            m = patroon.match(t)
            if not m:
                continue
            woord = (m.group(1) or "").strip() or None
            if woord and (woord in self._GEEN_RELATIE_ONDERWERP or len(woord.split()) > 3):
                continue
            dbg(f"{C_BLUE}→ uncertainty-lijst: '{woord}'{C_RESET}")
            self.event_bus.publish("intent_uncertainty_list", {"word": woord})
            self._emit_topic("zekerheid", bron="detect", concept=woord)
            return True
        return False

    def detect_uncertainty_keuze(self, text):
        t = text.lower().strip().rstrip("?.! ").strip()
        m = self._ONZEKER_KEUZE.match(t)
        if not m:
            return False
        actie = "bevestig" if m.group(1) == "bevestig" else "wijs_af"
        dbg(f"{C_BLUE}→ uncertainty-keuze ({actie} {m.group(2)}){C_RESET}")
        data = {"actie": actie, "nummer": int(m.group(2))}
        if m.group(3):
            data["doel_nummer"] = int(m.group(3))  # punt 65: 'bevestig 3 met 1'
        self.event_bus.publish("intent_uncertainty_keuze", data)
        return True

    # ---------------------------------------------------------
    # Kennis uit Wikipedia voorstellen (Semantic Fase 11.2)
    # "extraheer fiets" / "haal kennis uit wikipedia over fiets"
    # "neem 2 over" / "neem alles over" / "laat 2 vallen"
    # Bewust NIET "bevestig N"/"wijs af N": die zijn van Fase 10.2.
    # ---------------------------------------------------------
    _KENNIS_EXTRACT_PATRONEN = [
        re.compile(r"^extraheer(?: kennis)?(?: uit wikipedia)?(?: (?:over|van))? (?:(?:de|het|een) )?(\w[\w\- ]*(?: \([\w\- ]+\))?)$"),
        re.compile(r"^haal kennis (?:uit wikipedia )?(?:over|van) (?:(?:de|het|een) )?(\w[\w\- ]*(?: \([\w\- ]+\))?)$"),
    ]
    _KENNIS_KEUZE = re.compile(
        r"^(?:neem (?:(\d{1,2})|(alles)) over|laat (\d{1,2}) vallen|laat (alles) vallen)$")

    def detect_kennis_extractie(self, text):
        t = text.lower().strip().rstrip("?.! ").strip()
        for patroon in self._KENNIS_EXTRACT_PATRONEN:
            m = patroon.match(t)
            if not m:
                continue
            woord = m.group(1).strip()
            if not woord or len(woord.split()) > 3 or woord in self._GEEN_RELATIE_ONDERWERP:
                continue
            dbg(f"{C_BLUE}→ kennis-extractie: '{woord}'{C_RESET}")
            self.event_bus.publish("intent_kennis_extract", {"word": woord})
            self._emit_topic("kennis_extractie", bron="detect", concept=woord)
            return True
        return False

    def detect_kennis_keuze(self, text):
        t = text.lower().strip().rstrip("?.! ").strip()
        m = self._KENNIS_KEUZE.match(t)
        if not m:
            return False
        neem_nr, neem_alles, vallen_nr, vallen_alles = m.groups()
        actie = "neem" if (neem_nr or neem_alles) else "laat_vallen"
        nummer = int(neem_nr or vallen_nr) if (neem_nr or vallen_nr) else None
        alles = bool(neem_alles or vallen_alles)
        dbg(f"{C_BLUE}→ kennis-keuze ({actie} {nummer or 'alles'}){C_RESET}")
        self.event_bus.publish("intent_kennis_keuze", {
            "actie": actie, "nummer": nummer, "alles": alles})
        return True

    # ---------------------------------------------------------
    # Gelijkenis-voorstellen via embeddings (Semantic Fase 12, stap 2)
    # "zoek gelijkenissen voor fiets" / "wat lijkt qua betekenis op fiets"
    # "koppel 2" / "koppel 2 als onderdeel" / "negeer 2"
    # Bewust NIET "wat lijkt op X" (is related_to) en niet "neem N over".
    # ---------------------------------------------------------
    _GELIJKENIS_ZOEK_PATRONEN = [
        re.compile(r"^zoek (?:gelijkenissen|gelijkende woorden|verwante woorden)(?: (?:voor|bij|met|van))? (?:(?:de|het|een) )?(\w[\w\- ]*)$"),
        re.compile(r"^wat lijkt qua betekenis op (?:(?:de|het|een) )?(\w[\w\- ]*)$"),
    ]
    _GELIJKENIS_OVERLOOP_START = re.compile(
        r"^(?:gelijkenissen overlopen|overloop (?:de )?gelijkenissen|loop (?:de )?gelijkenissen door)$")
    _GELIJKENIS_OVERLOOP_VOLGENDE = re.compile(r"^volgende gelijkenissen$")
    _GELIJKENIS_KEUZE = re.compile(
        r"^(?:koppel (\d{1,2}(?: \d{1,2})*)(?: als (soort|onderdeel|bevat|synoniem|verwant|oorzaak|gevolg|gebruikt voor|tegengestelde|eigenschap|voorbeeld)(?: (omgekeerd))?)?"
        r"|negeer (?:(\d{1,2}(?: \d{1,2})*)|(rest)))$")

    def detect_gelijkenis_zoek(self, text):
        t = text.lower().strip().rstrip("?.! ").strip()
        for patroon in self._GELIJKENIS_ZOEK_PATRONEN:
            m = patroon.match(t)
            if not m:
                continue
            woord = m.group(1).strip()
            if not woord or len(woord.split()) > 3 or woord in self._GEEN_RELATIE_ONDERWERP:
                continue
            dbg(f"{C_BLUE}→ gelijkenis-zoek: '{woord}'{C_RESET}")
            self.event_bus.publish("intent_similarity_search", {"word": woord})
            self._emit_topic("gelijkenis_zoek", bron="detect", concept=woord)
            return True
        return False

    def detect_gelijkenis_overloop(self, text):
        t = text.lower().strip().rstrip("?.! ").strip()
        if self._GELIJKENIS_OVERLOOP_START.match(t):
            actie = "start"
        elif self._GELIJKENIS_OVERLOOP_VOLGENDE.match(t):
            actie = "volgende"
        else:
            return False
        dbg(f"{C_BLUE}→ gelijkenis-overloop ({actie}){C_RESET}")
        self.event_bus.publish("intent_similarity_review", {"actie": actie})
        self._emit_topic("gelijkenis_overloop", bron="detect")
        return True

    _GELIJKENIS_ONGEDAAN = re.compile(
        r"^maak (?:dat |het |de laatste keuze |de laatste koppeling "
        r"|laatste keuze |laatste koppeling )?ongedaan$")

    def detect_gelijkenis_ongedaan(self, text):
        t = text.lower().strip().rstrip("?.! ").strip()
        if not self._GELIJKENIS_ONGEDAAN.match(t):
            return False
        dbg(f"{C_BLUE}→ gelijkenis-ongedaan{C_RESET}")
        self.event_bus.publish("intent_similarity_ongedaan", {})
        return True

    def detect_gelijkenis_keuze(self, text):
        t = text.lower().strip().rstrip("?.! ").strip()
        # "koppel 1, 3 en 4" -> "koppel 1 3 4"
        t = re.sub(r"\s*(?:,|\ben\b)\s*", " ", t)
        m = self._GELIJKENIS_KEUZE.match(t)
        if not m:
            return False
        koppel_nrs, type_nl, omgekeerd, negeer_nrs, rest = m.groups()
        actie = "koppel" if koppel_nrs else "negeer"
        nummers = [int(n) for n in (koppel_nrs or negeer_nrs or "").split()]
        dbg(f"{C_BLUE}→ gelijkenis-keuze ({actie} {nummers or 'rest'} {type_nl or ''}"
            f"{' omgekeerd' if omgekeerd else ''}){C_RESET}")
        self.event_bus.publish("intent_similarity_keuze", {
            "actie": actie, "nummers": nummers, "rest": bool(rest),
            "type": type_nl, "omgekeerd": bool(omgekeerd)})
        return True

    def _temporal_onderwerp_ok(self, onderwerp):
        woorden = onderwerp.split()
        if not woorden or len(woorden) > 3:
            return False
        return not any(w in self._GEEN_RELATIE_ONDERWERP for w in woorden)

    def detect_temporal(self, text):
        t = text.lower().strip().rstrip("?.! ")

        # Fase 9.2: periodes/tijdlijn eerst (specifieker dan het ontstaansjaar).
        if self.detect_temporal_periode(text):
            return True

        # Fase 9.3: omgekeerde vragen ("wat ontstond er in 1991").
        if self.detect_temporal_omgekeerd(text):
            return True

        for patroon in self._TEMPORAL_LEER_PATRONEN:
            m = patroon.match(t)
            if not m:
                continue
            onderwerp = m.group(1).strip()
            jaar = int(m.group(2))
            if not self._temporal_onderwerp_ok(onderwerp):
                continue
            from datetime import datetime
            if jaar < 1 or jaar > datetime.now().year:
                continue
            dbg(f"{C_BLUE}→ temporal_leer: '{onderwerp}' sinds {jaar}{C_RESET}")
            self.event_bus.publish("intent_temporal_leer", {
                "word": onderwerp,
                "jaar": jaar
            })
            self._emit_topic("ontstaan", bron="detect", concept=onderwerp)
            return True

        for vorm, patroon in self._TEMPORAL_VRAAG_PATRONEN:
            m = patroon.match(t)
            if not m:
                continue
            onderwerp = m.group(1).strip()
            if not self._temporal_onderwerp_ok(onderwerp):
                continue
            dbg(f"{C_BLUE}→ temporal_query ({vorm}): '{onderwerp}'{C_RESET}")
            self.event_bus.publish("intent_temporal_query", {
                "word": onderwerp,
                "vorm": vorm
            })
            self._emit_topic("ontstaan", bron="detect", concept=onderwerp)
            return True

        return False

    # ---------------------------------------------------------
    # Vergelijking tussen 2 concepten ("vergelijk X met Y") — idee #6
    # uit reasoning_engine_ideeen_roadmap.md.
    #
    # LET OP: "wat is het verschil tussen X en Y" zit NIET hier, maar
    # in detect_definition() (zie de compare_prefix-tak daar) -- die
    # zin begint met de brede "wat is "-prefix, die detect_definition()
    # zelf al afvangt VOORDAT deze functie ooit bereikt wordt (stap 8
    # in route() komt vóór de intent-tabel met deze functie erin).
    # Live ontdekt 8 augustus 2026: Kevin's testzin viel op de oude
    # Wikipedia-fallback i.p.v. op de vergelijking. Zelfde
    # voorrang-probleem en oplossing als de bestaande
    # overview_prefixes-tak in detect_definition() (regel ~1030).
    # ---------------------------------------------------------
    def detect_compare_concepts(self, text):
        t = text.lower().strip().rstrip("?.")

        # "vergelijk X met Y"
        m = re.match(r"vergelijk\s+(\w+)\s+met\s+([\w\s]+)", t)
        if m:
            dbg(f"{C_BLUE}→ compare_concepts (patroon 'vergelijk X met Y'): '{m.group(1).strip()}' -> '{m.group(2).strip()}'{C_RESET}")
            self.event_bus.publish("intent_compare_concepts", {
                "word_a": m.group(1).strip(),
                "word_b": m.group(2).strip()
            })
            # Taal & Redeneerlimieten (idee 1+2): zelfde vaste regel als
            # relation_check/part_of_check/related_to_check hierboven
            # -- altijd de EERST genoemde term (hier: word_a), voor
            # consistentie/voorspelbaarheid over alle detects heen.
            self._laatste_concept_kandidaat = m.group(1).strip()
            return True

        return False

    # ---------------------------------------------------------
    # Bruggen-woorden tussen 2 concepten ("bridge X en Y") — Layer 1
    # find_bridge(), gekoppeld 9 augustus 2026 (nova_state.md punt 6b).
    #
    # LET OP: "wat hebben X en Y gemeen" zit NIET hier, maar in
    # detect_definition() — die zin begint met de brede "wat "-prefix,
    # zelfde voorrang-reden als bij compare_concepts hierboven.
    #
    # BEWUST GEEN duplicaat van compare_concepts: dat combineert
    # FORMELE, geleerde kennis uit concepts.json (is_a/part_of/...).
    # Dit hier combineert STATISTISCHE co-occurrence uit Layer 1
    # (word_associations_learner.py) — een andere, complementaire
    # databron, zie de uitleg in nova_state.md.
    # ---------------------------------------------------------
    def detect_bridge_query(self, text):
        t = text.lower().strip().rstrip("?.")

        # "bridge X en Y" / "bridge X met Y" — kort debug-achtig
        # patroon, analoog aan "vergelijk X met Y" hierboven.
        m = re.match(r"bridge\s+(\w+)\s+(?:en|met)\s+([\w\s]+)", t)
        if m:
            dbg(f"{C_BLUE}→ bridge_query (patroon 'bridge X en/met Y'): '{m.group(1).strip()}' -> '{m.group(2).strip()}'{C_RESET}")
            self.event_bus.publish("intent_bridge_query", {
                "word_a": m.group(1).strip(),
                "word_b": m.group(2).strip()
            })
            # Taal & Redeneerlimieten (idee 1+2): zelfde vaste regel als
            # de andere source/target-detects -- altijd de EERST
            # genoemde term.
            self._laatste_concept_kandidaat = m.group(1).strip()
            return True

        return False

    # ---------------------------------------------------------
    # Trending woorden ("waar leer ik nu over") — Layer 1
    # get_trending(), gekoppeld 11 augustus 2026 (nova_state.md
    # punt 6b, tweede deel na find_bridge()).
    #
    # BEWUST GEEN woord nodig in de triggerzin -- get_trending()
    # heeft, anders dan find_bridge()/compare_concepts, geen 2
    # (of zelfs 1) los woord als invoer nodig; het werkt over de
    # HELE word_stats-dataset. Daarom hier gewone EXACTE/STARTSWITH-
    # zinnen, geen regex met capture-groups.
    # ---------------------------------------------------------
    def detect_trending_query(self, text):
        t = text.lower().strip().rstrip("?.")

        trending_zinnen = [
            "waar leer ik nu over",
            "waar leer ik nu allemaal over",
            "waar ben ik nu mee bezig",
            "waar ben ik de laatste tijd mee bezig",
            "wat heb ik je laatst geleerd",
            "wat heb ik je de laatste tijd geleerd",
            "waar praat ik de laatste tijd veel over",
            "waarover praat ik de laatste tijd veel",
        ]
        if t in trending_zinnen:
            dbg(f"{C_BLUE}→ trending_query: '{t}'{C_RESET}")
            self.event_bus.publish("intent_trending_query", {})
            return True

        return False

    # ---------------------------------------------------------
    # Multi-hop: onderdelen met een eigenschap ("welke onderdelen
    # van X zijn Y", "welke onderdelen van een X zijn Y") — idee #4
    # uit reasoning_engine_ideeen_roadmap.md.
    # ---------------------------------------------------------
    def detect_parts_with_property(self, text):
        t = text.lower().strip().rstrip("?.")

        # "welke onderdelen van X zijn Y" / "welke onderdelen van een X zijn Y"
        m = re.match(r"welke\s+onderdelen\s+van\s+(?:een\s+)?(\w+)\s+zijn\s+([\w\s]+)", t)
        if m:
            dbg(f"{C_BLUE}→ parts_with_property (patroon 'welke onderdelen van X zijn Y'): '{m.group(1).strip()}' -> '{m.group(2).strip()}'{C_RESET}")
            self.event_bus.publish("intent_parts_with_property", {
                "target": m.group(1).strip(),
                "property_value": m.group(2).strip()
            })
            return True

        return False

    # ---------------------------------------------------------
    # Identiteitsvragen (Kevin vraagt iets over Nova zelf)
    # ---------------------------------------------------------
    def detect_identity_question(self, text):
        t = text.lower().strip().rstrip("?.")

        identity_patronen = {
            "who": [
                "wie ben je", "wie ben jij", "wie is nova", "wie ben jij eigenlijk",
                "vertel over jezelf", "vertel eens over jezelf", "stel jezelf voor"
            ],
            "age": [
                "hoe oud ben je", "hoe oud ben jij", "wat is je leeftijd"
            ],
            "is_ai": [
                "ben je een ai", "ben jij een ai", "ben je ai", "ben jij ai",
                "ben je een robot", "ben jij een robot", "ben je robot", "ben jij robot",
                "ben je kunstmatige intelligentie", "ben jij kunstmatige intelligentie",
                "ben je een computer", "ben jij een computer",
            ],
            "is_human": [
                "ben je een mens", "ben jij een mens", "ben je mens", "ben jij mens",
                "ben je echt", "ben jij echt",
            ],
            "what_are_you": [
                "besef je dat je een programma bent", "besef jij dat je een programma bent",
                "wat ben je eigenlijk", "wat ben jij eigenlijk",
                "wat voor soort programma ben je", "wat voor soort programma ben jij",
            ],
            "character": [
                "wat is je karakter", "hoe zou je jezelf omschrijven",
                "hoe zou jij jezelf omschrijven", "hoe ben je", "hoe ben jij",
                "beschrijf jezelf"
            ],
            "likes": [
                "wat vind je leuk", "wat vind jij leuk", "waar hou je van",
                "waar hou jij van", "wat vind je fijn"
            ],
            "hobbies": [
                "wat zijn je hobby", "wat zijn jouw hobby", "waar hou je je mee bezig",
                "wat doe je graag"
            ],
            "values": [
                "wat zijn je waarden", "wat zijn jouw waarden", "wat vind je belangrijk",
                "wat vind jij belangrijk"
            ],
            "boundaries": [
                "wat zijn je grenzen", "wat zijn jouw grenzen", "wat doe je nooit",
                "wat wil je niet"
            ],
            "current_mood": [
                "hoe voel je je", "hoe voel jij je", "hoe gaat het met je",
                "hoe gaat het met jou", "hoe is het met je", "wat is je stemming",
                "hoe is het met jou", "hoe is het ermee", "hoe gaat het ermee"
            ],
            "excitement": [
                "wat maakt je enthousiast", "waar word je blij van", "waar word jij blij van"
            ],
            "uncertainty": [
                "waar word je onzeker van", "wat maakt je onzeker"
            ],
            "motivation": [
                "waarom doe je dit", "waarom doe jij dit", "wat is je doel",
                "wat drijft je", "wat motiveert je"
            ],
            "long_term_goals": [
                "wat wil je bereiken", "wat wil jij bereiken",
                "wat zijn je doelen op lange termijn"
            ],
            "strengths": [
                "waar ben je goed in", "waar ben jij goed in", "wat zijn je sterktes"
            ],
            "growth": [
                "waar wil je nog in groeien", "waar wil jij nog in groeien",
                "wat zijn je groeipunten"
            ],
            "communication_style": [
                "hoe communiceer je het liefst", "heb je gevoel voor humor",
                "heb jij gevoel voor humor"
            ],
            "bond_with_kevin": [
                "wat vind je van mij", "wat vind jij van mij", "hoe is onze band"
            ],
            "self_awareness": [
                "ken je je eigen grenzen", "ken jij je eigen grenzen", "besef je je grenzen"
            ],
            "can_grow": [
                "kan je groeien", "kan jij groeien", "kan jij nog veranderen",
                "kan je nog veranderen"
            ],
        }

        for sub_intent, zinnen in identity_patronen.items():
            for zin in zinnen:
                if zin in t:
                    dbg(f"{C_BLUE}→ identity_question (sub_intent='{sub_intent}', match='{zin}'){C_RESET}")
                    self.event_bus.publish("intent_identity", {"sub_intent": sub_intent})
                    return True

        return False

    # ---------------------------------------------------------
    # Self-architecture (nieuw, 23 juli 2026) -- HOE Nova werkt
    # (geheugen, denken, leren, privacy, architectuur), in
    # tegenstelling tot detect_identity_question hierboven, dat WIE
    # Nova is beantwoordt (persoonlijkheid/gevoel via identity.json).
    #
    # BEWUST via 'layer4_response' i.p.v. rechtstreeks 'chat_response'
    # (anders dan intent_identity!) -- zo krijgt de uitleg automatisch
    # Nova's toon mee via de tone-pipeline (response_pipeline.py ->
    # chat_response_engine.py -> expression_injector.py), net als
    # weer/tijd/definities. Kevin wil expliciet dat haar identiteit
    # ook hier doorschemert, i.p.v. een kale technische uitleg.
    # ---------------------------------------------------------
    def detect_self_architecture(self, text):
        t = text.lower().strip().rstrip("?.")

        architectuur_patronen = {
            "geheugen": [
                "hoe onthoud je dingen", "hoe onthoud jij dingen",
                "hoe werkt je geheugen", "hoe werkt jouw geheugen",
                "hoe slaan je dingen op", "hoe sla jij dingen op",
                "waar onthoud je dingen", "vergeet je dingen",
                "vergeet jij dingen",
            ],
            "denken": [
                "hoe denk je na", "hoe denk jij na", "hoe werk je van binnen",
                "hoe werkt jij van binnen", "hoe verwerk je een bericht",
                "wat gebeurt er als ik iets tegen je zeg",
                "wat gebeurt er als ik iets tegen jou zeg",
                "wat is een eventbus", "wat is de eventbus",
                "hoe beslis je wat je antwoordt",
            ],
            "leren": [
                "hoe leer je nieuwe woorden", "hoe leer jij nieuwe woorden",
                "hoe leer je bij", "hoe leer jij bij",
                "hoe leer je dingen", "hoe leer jij dingen",
            ],
            "privacy": [
                "draai je in de cloud", "draai jij in de cloud",
                "ben je lokaal", "ben jij lokaal",
                "gebruik je een taalmodel", "gebruik jij een taalmodel",
                "gebruik je een llm", "gebruik jij een llm",
                "stuur je data door", "stuur jij data door",
            ],
            "architectuur_algemeen": [
                "hoe ben je opgebouwd", "hoe ben jij opgebouwd",
                "hoe zit je in elkaar", "hoe zit jij in elkaar",
                "leg je architectuur uit", "leg jouw architectuur uit",
                "wat zijn je lagen", "wat zijn jouw lagen",
                "hoe werk je", "hoe werk jij",
            ],
        }

        for topic, zinnen in architectuur_patronen.items():
            for zin in zinnen:
                if zin in t:
                    dbg(f"{C_BLUE}→ self_architecture (topic='{topic}', match='{zin}'){C_RESET}")
                    self.event_bus.publish("intent_self_architecture", {"topic": topic})
                    return True

        return False
    
    # ---------------------------------------------------------
    # Uiterlijk-vragen (nieuw, 16 oktober 2026) -- "hoe ziet je haar
    # eruit", "welke kleur hebben je ogen", "hoe zie je eruit". De
    # herkenning zit in identity/self_uiterlijk.py (herken_vraag) en
    # gebruikt de 'namen' uit data/uiterlijk.json: een nieuw lichaamsdeel
    # toevoegen vraagt dus GEEN wijziging hier. _emit_topic("uiterlijk")
    # gebeurt door de intent-tabel in route(), niet hier.
    # ---------------------------------------------------------
    def detect_uiterlijk(self, text):
        try:
            from identity import self_uiterlijk
            gevonden, deel = self_uiterlijk.herken_vraag(text)
        except Exception:
            return False

        if not gevonden:
            return False

        dbg(f"{C_BLUE}→ uiterlijk (deel='{deel}'){C_RESET}")
        self.event_bus.publish("intent_uiterlijk", {"deel": deel})
        return True

    # ---------------------------------------------------------
    # Memory-vragen in natuurlijke taal (punt 14, nova_state.md) --
    # reactieve toegang tot memory.py's Query API vanuit een gewoon
    # gesprek. Bewust GEEN nieuwe topic-naam in de tabel (zie
    # _build_intent_tabel_deel2 verderop) -- deze methode wordt apart
    # aangeroepen in route(), net als detect_parts_with_property(),
    # met een eigen vaste "memory_query"-topic bij _emit_topic().
    #
    # Twee soorten triggerzinnen:
    #   1) MET een specifiek woord -> memory.search(keyword), gefilterd
    #      op event_type == "raw_user_message" zodat enkel Kevins eigen
    #      berichten terugkomen (anders zou bv. het help-menu, dat
    #      toevallig een woord bevat, als "gesprek" meetellen -- live
    #      ontdekt bij het testen van "memory search koffie").
    #   2) ZONDER woord (algemeen, "wat komt vaak terug") -> hergebruikt
    #      get_trending() (Layer 1), exact dezelfde databron als
    #      detect_trending_query() hierboven -- bewust GEEN losse,
    #      nieuwe implementatie, dit IS al "waar praat Kevin het vaakst
    #      over", enkel een andere triggerzin ernaar toe. Zie
    #      on_memory_query() in chat.py voor de afhandeling.
    # ---------------------------------------------------------
    def detect_memory_query(self, text):
        t = text.lower().strip().rstrip("?.")

        # Algemeen, GEEN woord nodig -- moet VOOR de woord-patronen
        # gecheckt worden, want deze zinnen bevatten zelf geen los
        # woord om te capturen.
        algemene_zinnen = [
            "wat komt vaak terug in onze gesprekken",
            "wat komt er vaak terug in onze gesprekken",
            "waar praten we vaak over",
            "waar praten wij vaak over",
            "waar hebben we het vaak over",
        ]
        if t in algemene_zinnen:
            dbg(f"{C_BLUE}→ memory_query (algemeen, geen woord){C_RESET}")
            self.event_bus.publish("intent_memory_query", {"keyword": None})
            return True

        # Specifiek onderwerp -- "wat heb ik je (al) (eens) gevraagd
        # over X", "hebben we het al gehad over X", "wat weet je over
        # onze gesprekken over X"
        patronen = [
            r"wat heb ik je (?:al )?(?:eens )?gevraagd over ([\w\s]+)",
            r"hebben we het (?:al )?(?:eens )?gehad over ([\w\s]+)",
            r"heb ik je al eens iets gevraagd over ([\w\s]+)",
            r"wat weet je over onze gesprekken over ([\w\s]+)",
        ]
        for patroon in patronen:
            m = re.match(patroon, t)
            if m:
                woord = m.group(1).strip()
                dbg(f"{C_BLUE}→ memory_query (woord): '{woord}'{C_RESET}")
                self.event_bus.publish("intent_memory_query", {"keyword": woord})
                return True

        return False

    # ---------------------------------------------------------
    # Memory test-commando's
    # ---------------------------------------------------------
    def detect_memory(self, text):
        t = text.strip()

        # "memory stats"
        if t.lower() == "memory stats":
            dbg(f"{C_BLUE}→ memory (stats){C_RESET}")
            mem = self.event_bus.modules.get("memory")
            if not mem:
                self.event_bus.publish("chat_response", {"text": "Memory-module niet gevonden."})
                return True
            stats = mem.get_stats()
            # Sinds 16 augustus 2026: get_stats() splitst totaal_events
            # nu op in totaal_events_recent/totaal_events_archief (zie
            # memory.py -- interactions_old wordt sindsdien meegeteld).
            # Archief-regel enkel tonen als er ook echt iets in zit --
            # bij de meeste installaties is dit nu nog 0 (nog geen
            # events ouder dan archive_after_days), en een kale "0"-
            # regel voegt dan niets toe.
            archief_aantal = stats.get('totaal_events_archief', 0)
            msg = (
                f"Memory statistieken:\n"
                f"  Totaal events: {stats.get('totaal_events', 0)}\n"
            )
            if archief_aantal > 0:
                msg += (
                    f"    waarvan recent: {stats.get('totaal_events_recent', 0)}\n"
                    f"    waarvan archief (>90 dagen): {archief_aantal}\n"
                )
            msg += (
                f"  Periode: {stats.get('periode', 'onbekend')}\n"
                f"  Events in RAM: {stats.get('events_in_ram', 0)}\n"
                f"  Database grootte: {stats.get('database_grootte_mb', 0)} MB"
            )
            self.event_bus.publish("chat_response", {"text": msg})
            return True

        # "memory search <woord>"
        if t.lower().startswith("memory search "):
            keyword = t[len("memory search "):].strip()
            dbg(f"{C_BLUE}→ memory (search): '{keyword}'{C_RESET}")
            mem = self.event_bus.modules.get("memory")
            if not mem:
                self.event_bus.publish("chat_response", {"text": "Memory-module niet gevonden."})
                return True
            resultaten = mem.search(keyword, limit=5)
            if not resultaten:
                self.event_bus.publish("chat_response", {
                    "text": f"Geen events gevonden met '{keyword}'."
                })
            else:
                regels = [f"  [{r['event_type']}] {r['data'][:80]}" for r in resultaten]
                msg = f"Gevonden ({len(resultaten)} resultaten voor '{keyword}'):\n" + "\n".join(regels)
                self.event_bus.publish("chat_response", {"text": msg})
            return True

        # "memory similar <woord>"
        if t.lower().startswith("memory similar "):
            woord = t[len("memory similar "):].strip()
            dbg(f"{C_BLUE}→ memory (similar): '{woord}'{C_RESET}")
            mem = self.event_bus.modules.get("memory")
            if not mem:
                self.event_bus.publish("chat_response", {"text": "Memory-module niet gevonden."})
                return True
            resultaten = mem.find_similar(woord, top_k=3)
            if not resultaten:
                self.event_bus.publish("chat_response", {
                    "text": f"Niets gevonden dat lijkt op '{woord}'."
                })
            else:
                regels = [
                    f"  (score {r['similarity']}) [{r['event_type']}] {r['data'][:60]}"
                    for r in resultaten
                ]
                msg = f"Meest gelijkende events op '{woord}':\n" + "\n".join(regels)
                self.event_bus.publish("chat_response", {"text": msg})
            return True

        return False

    # ---------------------------------------------------------
    # Kennisgraaf (Semantic Fase 13.3)
    # "toon graaf van fiets [diepte 2]" / "laat de graaf van fiets zien"
    # "hoe zijn fiets en auto verbonden" / "pad tussen fiets en auto"
    # "graaf statistieken"
    # Het eigenlijke werk doet modules/knowledge/graph_commands.py via
    # de events intent_graph_show / intent_graph_path / intent_graph_stats.
    # ---------------------------------------------------------
    _GRAAF_TOON_PATRONEN = [
        re.compile(r"^(?:toon|laat|geef|teken|maak|open)\s+(?:me\s+|mij\s+)?(?:de\s+|een\s+)?(?:kennis)?graaf\s+"
                   r"(?:van|voor|rond)\s+(?:(?:een|de|het)\s+)?([\w\-]+(?: [\w\-]+){0,2}?)"
                   r"(?: (?:met )?diepte (\d))?(?: zien)?$"),
        re.compile(r"^(?:de\s+)?(?:kennis)?graaf\s+(?:van|voor|rond)\s+(?:(?:een|de|het)\s+)?"
                   r"([\w\-]+(?: [\w\-]+){0,2}?)(?: (?:met )?diepte (\d))?$"),
        re.compile(r"^visualiseer\s+(?:(?:een|de|het)\s+)?([\w\-]+(?: [\w\-]+){0,2}?)(?: (?:met )?diepte (\d))?$"),
    ]
    _GRAAF_PAD_PATRONEN = [
        re.compile(r"^hoe\s+(?:zijn|hangen)\s+(?:(?:een|de|het)\s+)?([\w\-]+(?: [\w\-]+){0,2}?)\s+en\s+"
                   r"(?:(?:een|de|het)\s+)?([\w\-]+(?: [\w\-]+){0,2}?)\s+"
                   r"(?:met elkaar\s+)?(?:verbonden|gerelateerd|verwant|samen)$"),
        re.compile(r"^(?:toon|laat|teken|zoek|geef)\s+(?:me\s+|mij\s+)?(?:het\s+|de\s+)?(?:pad|verbinding|route)\s+"
                   r"(?:tussen|van)\s+(?:(?:een|de|het)\s+)?([\w\-]+(?: [\w\-]+){0,2}?)\s+(?:en|naar|tot)\s+"
                   r"(?:(?:een|de|het)\s+)?([\w\-]+(?: [\w\-]+){0,2}?)(?: zien)?$"),
        re.compile(r"^(?:pad|verbinding)\s+(?:tussen|van)\s+(?:(?:een|de|het)\s+)?([\w\-]+(?: [\w\-]+){0,2}?)\s+"
                   r"(?:en|naar|tot)\s+(?:(?:een|de|het)\s+)?([\w\-]+(?: [\w\-]+){0,2}?)$"),
    ]
    _GRAAF_STATS = re.compile(
        r"^(?:(?:toon|geef)\s+(?:me\s+|mij\s+)?(?:de\s+)?)?(?:kennis)?graaf[\s\-]?statistieken"
        r"|^statistieken\s+van\s+(?:de\s+|je\s+)?(?:kennis)?graaf$"
        r"|^hoe\s+(?:groot|dicht)\s+is\s+(?:je|jouw)\s+(?:kennis)?graaf$")

    _GRAAF_ALLES = re.compile(
        r"^(?:toon|laat|geef|teken|maak|open)\s+(?:me\s+|mij\s+)?(?:de\s+|je\s+|jouw\s+)?"
        r"(?:hele|volledige|complete)\s+(?:kennisgraaf|graaf|kennis)(?:\s+zien)?$"
        r"|^(?:de\s+)?(?:hele|volledige|complete)\s+(?:kennisgraaf|graaf)$"
        r"|^(?:toon|laat|geef)\s+(?:me\s+|mij\s+)?(?:alles|al je kennis)\s+(?:in|van)\s+(?:de\s+)?(?:kennis)?graaf$")

    def _graaf_woord_ok(self, woord):
        """Een woord (of 2-3 woorden) dat als onderwerp kan dienen; geen stopwoord."""
        woord = woord.strip()
        return bool(woord) and woord not in self._GEEN_RELATIE_ONDERWERP

    def _graaf_enkelvoud(self, woord):
        """Meervoud -> enkelvoud als dat als concept bestaat; anders het woord zoals het is."""
        return self._naar_enkelvoud(woord) or woord

    def detect_cyclus(self, text):
        """Geeft de zin aan de Fleur-modules (cyclus.py, daarna fleur_kalender.py) die geladen
        zijn. De eerste die de zin herkent wint. True = afgehandeld.
        Bewust GEEN _emit_topic: persoonlijke info hoeft niet door Layer 2/7 gevolgd te worden."""
        for naam in ("cyclus", "fleur_kalender"):
            module = self.event_bus.modules.get(naam)
            if module is None:
                continue
            try:
                module.pijl = lambda naam=naam: dbg(f"{C_BLUE}→ {naam} (Fleur){C_RESET}")
                if module.verwerk_zin(text):
                    return True
            except Exception as e:
                dbg(f"{C_RED}{naam}-fout (genegeerd): {e}{C_RESET}")
        return False

    def detect_graaf(self, text):
        t = text.lower().strip().rstrip("?.! ").strip()

        if self._GRAAF_STATS.match(t):
            dbg(f"{C_BLUE}→ graaf-statistieken{C_RESET}")
            self.event_bus.publish("intent_graph_stats", {})
            self._emit_topic("graaf_stats", bron="detect")
            return True

        if self._GRAAF_ALLES.match(t):
            dbg(f"{C_BLUE}→ graaf-alles{C_RESET}")
            self.event_bus.publish("intent_graph_all", {})
            self._emit_topic("graaf_alles", bron="detect")
            return True

        for patroon in self._GRAAF_PAD_PATRONEN:
            m = patroon.match(t)
            if not m:
                continue
            a, b = m.group(1).strip(), m.group(2).strip()
            if not (self._graaf_woord_ok(a) and self._graaf_woord_ok(b)):
                continue
            a, b = self._graaf_enkelvoud(a), self._graaf_enkelvoud(b)
            dbg(f"{C_BLUE}→ graaf-pad: '{a}' -> '{b}'{C_RESET}")
            self.event_bus.publish("intent_graph_path", {"word_a": a, "word_b": b})
            self._emit_topic("graaf_pad", bron="detect", concept=a)
            return True

        for patroon in self._GRAAF_TOON_PATRONEN:
            m = patroon.match(t)
            if not m:
                continue
            woord = m.group(1).strip()
            if not self._graaf_woord_ok(woord):
                continue
            woord = self._graaf_enkelvoud(woord)
            diepte = int(m.group(2)) if m.group(2) else 1
            dbg(f"{C_BLUE}→ graaf-toon: '{woord}' (diepte {diepte}){C_RESET}")
            self.event_bus.publish("intent_graph_show", {"word": woord, "diepte": diepte})
            self._emit_topic("graaf_toon", bron="detect", concept=woord)
            return True

        return False

    # ---------------------------------------------------------
    # Doelen (fase 11): een open intentie. Sluiten is een commando,
    # een nieuw doel is een gezegde. Geen woordgrens-trucs op "doel"
    # alleen, want dat staat ook in gewone zinnen ("met dat doel").
    # ---------------------------------------------------------
    _DOEL_KLAAR = re.compile(r"^(?:dat |dit |het )?doel (?:is )?(?:klaar|bereikt|gedaan)$")
    _DOEL_LATEN = re.compile(
        r"^(?:(?:laat|zet) (?:dat |dit |het )?doel (?:maar )?(?:vallen|weg|los)"
        r"|doel (?:laat maar|weg))$"
    )
    _DOEL_NIEUW = re.compile(r"^ik wil (?:graag )?(?:nog )?eens\b")

    def detect_doel(self, text):
        t = text.lower().strip().rstrip("?.!")
        if re.match(r"^(wat|hoe|waar|waarom|welke|leg uit|wat is)\b", t):
            return False

        if self._DOEL_KLAAR.match(t):
            dbg(f"{C_BLUE}→ doel (klaar){C_RESET}")
            self.event_bus.publish("intent_doel_klaar", {})
            self._emit_topic("doel", bron="detect")
            return True
        if self._DOEL_LATEN.match(t):
            dbg(f"{C_BLUE}→ doel (laat maar){C_RESET}")
            self.event_bus.publish("intent_doel_laat", {})
            self._emit_topic("doel", bron="detect")
            return True

        if t.startswith("doel:"):
            wat = text.strip()[len("doel:"):].strip()
        elif self._DOEL_NIEUW.match(t):
            wat = self._DOEL_NIEUW.sub("", text.strip()).strip()
        else:
            return False
        if not wat:
            return False

        dbg(f"{C_BLUE}→ doel (nieuw): '{wat}'{C_RESET}")
        self.event_bus.publish("intent_doel_nieuw", {"tekst": wat})
        self._emit_topic("doel", bron="detect")
        return True

    
    # ---------------------------------------------------------
    # Help
    # ---------------------------------------------------------
    def detect_help(self, text):
        t = text.lower().strip().rstrip("?.")

        if t == "help":
            # Layer 2-koppeling (5 aug 2026): kaal "help" heeft geen
            # specifiek onderwerp -- expliciet leegmaken zodat een
            # eerder bewaard topic (bv. "math" van een vorig "help
            # math") niet per ongeluk hergebruikt wordt door route().
            dbg(f"{C_BLUE}→ help (kaal, geen topic){C_RESET}")
            self._laatste_help_topic = None
            self.event_bus.publish("intent_help", {"topic": ""})
            return True

        if t.startswith("help "):
            topic = t[5:].strip()
            # Layer 2-koppeling (5 aug 2026): bewaar het specifieke
            # topic (bv. "math", "schaak"), zelfde patroon als
            # detect_definition()'s _laatste_definitie_woord hieronder
            # -- route() bouwt hiermee straks een dynamische topic-naam
            # ("help_math" i.p.v. enkel het generieke "help"), zodat
            # Layer 2 per help-onderwerp apart kan tellen.
            dbg(f"{C_BLUE}→ help (topic='{topic}'){C_RESET}")
            self._laatste_help_topic = topic if topic else None
            self.event_bus.publish("intent_help", {"topic": topic})
            return True

        return False

    # ---------------------------------------------------------
    # Uitgebreide uitleg per math-functie (nova_state.md, "Volgende
    # stappen" punt 5, 2 aug 2026) — losstaand van help.py's korte
    # commando-overzicht. Meerdere natuurlijke vraagvormen herkend
    # ("leg uit X", "wat is X", "hoe werkt X"). math_uitleg.py wordt,
    # net als elke andere module, door module_loader.py automatisch
    # gevonden en geregistreerd -- opgehaald via event_bus.modules,
    # zelfde patroon als wikipedia_teacher/concept_overview elders in
    # dit bestand.
    #
    # MOET vóór detect_math() in de intent-tabel staan: anders zou een
    # zin als "leg uit kracht" mogelijk al door detect_math() worden
    # opgepikt (bv. via een keyword-match op de functienaam), nog
    # vóór deze methode de kans krijgt. detect_uitleg() zelf bevat
    # geen operator/cijfer-checks, dus botst niet omgekeerd met
    # detect_math()'s eigen patronen.
    UITLEG_PREFIXES = [
        "leg uit ",
        "leg me uit ",
        "kan je uitleggen ",
        "wat is ",
        "hoe werkt ",
    ]

    def detect_uitleg(self, text):
        t = text.lower().strip().rstrip("?.")

        for prefix in self.UITLEG_PREFIXES:
            if t.startswith(prefix):
                naam = t[len(prefix):].strip()
                if not naam:
                    return False

                # Zelfde ophaal-patroon als wikipedia_teacher/
                # concept_overview elders in route(): via
                # event_bus.modules i.p.v. een directe import, zodat
                # math_uitleg.py als een gewone, door module_loader.py
                # geregistreerde module blijft werken.
                math_uitleg = self.event_bus.modules.get("math_uitleg")
                if math_uitleg is None:
                    return False

                tekst = math_uitleg.get_uitleg(naam)
                if tekst is None:
                    # Bewust GEEN generieke "dat ken ik niet"-fout hier
                    # -- "wat is" en "hoe werkt" zijn erg brede
                    # prefixen die ook door andere detect_*()-methoden
                    # (bv. definitie-vragen) bedoeld kunnen zijn. Geen
                    # match op math_uitleg.py betekent dus NIET per
                    # se "onbekend commando" -- gewoon False
                    # teruggeven, zodat de rest van de intent-tabel
                    # (bv. detect_definition()) de zin alsnog normaal
                    # kan proberen herkennen.
                    return False

                # Layer 2-koppeling (5 aug 2026): bewaar de CANONIEKE
                # functienaam (niet de rauwe, getypte alias) zodat
                # "leg uit nulpunt" en "wat is newton-raphson" allebei
                # netjes onder hetzelfde topic ("uitleg_newton")
                # meetellen in Layer 2, ongeacht welke alias Kevin
                # typte. Toekomstige uitleg-functies (bv. "kracht")
                # werken hierdoor automatisch mee -- geen aparte
                # aanpassing hier nodig zodra math_uitleg.py een
                # nieuwe UITLEG_TEKSTEN-sleutel krijgt.
                self._laatste_uitleg_naam = math_uitleg.canonieke_naam(naam)

                dbg(f"{C_BLUE}→ uitleg (prefix='{prefix.strip()}', naam='{naam}' -> canoniek='{self._laatste_uitleg_naam}'){C_RESET}")
                self.event_bus.publish("layer4_response", {"text": tekst})
                return True

        return False

    # ---------------------------------------------------------
    # Contextuele oplos-suggestie na "leg uit X" (nova_state.md punt
    # 24, 5 aug 2026) -- als Kevin net een uitleg kreeg en daarna een
    # bewerking typt die er qua VORM bij past, voorstellen om hem
    # meteen op te lossen. Past de bewerking beter bij een ANDERE
    # functie, dat expliciet aangeven i.p.v. domweg de verkeerde uit
    # te voeren of te negeren.
    #
    # BEWUSTE SCOPE-BEPERKING: dekt enkel de 7 canonieke functies met
    # een unieke, ondubbelzinnige invoervorm (zie de uitgebreide
    # docstring bovenaan math_uitleg.py voor de volledige onderbouwing
    # en de bewust uitgesloten functies zoals dijkstra/solve_sym).
    # ---------------------------------------------------------
    def _check_uitleg_vervolg_bewerking(self, text):
        """
        Wordt aangeroepen bij ELK bericht (net als _verwerk_pending_
        antwoord()), maar doet enkel iets als er recent een "leg uit
        X" is geweest (self._laatste_uitleg_naam is gezet) EN er nog
        geen pending_question openstaat (anders zou dit een lopende,
        andere vraag verstoren). Geeft True terug als een suggestie
        gesteld is (dus de normale routing niet meer moet draaien),
        anders False.
        """
        verwachte_naam = getattr(self, "_laatste_uitleg_naam", None)
        if verwachte_naam is None:
            return False

        pending = self.event_bus.modules.get("pending_question")
        if pending is None or pending.is_open():
            # Al een andere vraag open (bv. classifier-twijfel) -- die
            # heeft voorrang, deze check mag niet interfereren.
            return False

        math_uitleg = self.event_bus.modules.get("math_uitleg")
        if math_uitleg is None:
            return False

        soort, gevonden_naam = math_uitleg.check_vorm_tegen_verwachting(
            text, verwachte_naam
        )

        if soort is None:
            # Geen enkele vorm-match -- dit is waarschijnlijk gewoon
            # een nieuw, ongerelateerd bericht (bv. een vraag over het
            # weer). We wissen HIER de _laatste_uitleg_naam niet
            # expliciet: een volgend bericht kan alsnog de bedoelde
            # bewerking zijn (bv. Kevin typt eerst iets tussendoor).
            # Enkel een ECHTE suggestie (hieronder) of een nieuwe
            # "leg uit Y" overschrijft deze waarde.
            return False

        # Vanaf hier is er een match (soort is "match" of "mismatch")
        # -- in BEIDE gevallen wordt dit als de vervolg-bewerking
        # behandeld, en de normale routing (bv. detect_math()) mag
        # niet ook nog proberen dit te verwerken: anders zou Kevin een
        # dubbel antwoord krijgen (de suggestie EN een losse
        # berekening).
        #
        # BUGFIX (5 aug 2026, live ontdekt): herken_vorm() staat bij
        # newton/dv_rk4 toe dat Kevin de KALE expressie typt, zonder
        # functienaam (bv. "x^2-9, 1" i.p.v. "nulpunt(x^2-9, 1)") --
        # math.py's intent_math verwacht echter altijd een volledige,
        # aanroepbare expressie MET functienaam ervoor, anders faalt de
        # evaluatie (math.py ziet dan enkel losse tokens, geen geldige
        # functie-aanroep). Als de tekst zelf al met een bekende
        # functienaam begint, blijft ze ongewijzigd; anders plakken we
        # de bijpassende functienaam er automatisch voor. Dit raakt
        # ENKEL newton/dv_rk4 (de twee met een structuur-only-fallback
        # zonder functienaam) -- de overige 5 canonieke namen vereisen
        # sowieso al de functienaam zelf om te kunnen matchen, dus daar
        # doet dit probleem zich niet voor.
        uit_te_voeren_tekst = self._voeg_functienaam_toe_indien_nodig(
            text, gevonden_naam
        )
        self._pending_uitleg_bewerking_tekst = uit_te_voeren_tekst

        if soort == "match":
            naam_nl = math_uitleg.weergavenaam(gevonden_naam)
            vraag_tekst = f"Wil je dat ik dit oplos met {naam_nl}?"
        else:  # mismatch
            verwachte_naam_nl = math_uitleg.weergavenaam(verwachte_naam)
            naam_nl = math_uitleg.weergavenaam(gevonden_naam)
            vraag_tekst = (
                f"Dit is geen {verwachte_naam_nl}-bewerking, maar lijkt op "
                f"{naam_nl} -- wil je dat ik hem daarmee oplos?"
            )

        pending.set("uitleg_oplossen", verval_seconden=60)
        self._pending_uitleg_oplossen_functienaam = gevonden_naam
        self.event_bus.publish("layer4_response", {"text": vraag_tekst})
        return True

    # Echte, aanroepbare math.py-functienamen per canonieke naam die
    # een structuur-only-fallback ondersteunt (zie herken_vorm() in
    # math_uitleg.py) -- gebruikt om een kale expressie zonder
    # functienaam alsnog uitvoerbaar te maken. Bewust ENKEL newton en
    # dv_rk4: de overige 5 canonieke namen vereisen sowieso al de
    # functienaam zelf om te matchen (zie math_uitleg.py's
    # _VORM_DETECTOREN), dus daar is de tekst altijd al compleet.
    _FALLBACK_FUNCTIENAAM = {
        "newton": "nulpunt",
        "dv_rk4": "dv",
    }

    def _voeg_functienaam_toe_indien_nodig(self, text, gevonden_naam):
        """
        Als 'text' al met een bekende functienaam begint (bv.
        "nulpunt(...)", "afgeleide(...)"), geeft deze ongewijzigd
        terug. Bevat de tekst enkel de kale argumenten (mogelijk enkel
        bij newton/dv_rk4, zie _FALLBACK_FUNCTIENAAM hierboven), plakt
        de bijpassende functienaam ervoor + haakjes, zodat math.py's
        intent_math een geldige, aanroepbare expressie krijgt i.p.v.
        losse tokens die niet te evalueren zijn.
        """
        t = text.strip()
        # Al een functie-aanroep-vorm ("naam(...)")? Dan niets doen.
        if re.match(r'^[a-zA-Z_][a-zA-Z0-9_]*\s*\(', t):
            return t

        fallback_naam = self._FALLBACK_FUNCTIENAAM.get(gevonden_naam)
        if fallback_naam is None:
            # Geen bekende fallback voor deze canonieke naam -- de
            # tekst had dus sowieso al een functienaam moeten bevatten
            # om hier ooit als match te zijn uitgekomen. Als fallback-
            # van-de-fallback geven we de tekst toch ongewijzigd terug
            # (beter een kans op een duidelijke foutmelding van math.py
            # zelf dan stilzwijgend niets doen).
            return t

        # Kale argumenten, bv. "x^2 - 9, 1" -> "nulpunt(x^2 - 9, 1)".
        # Sluit netjes af met ")" als dat nog ontbreekt.
        binnenkant = t[:-1] if t.endswith(")") else t
        return f"{fallback_naam}({binnenkant})"

    def _on_uitleg_oplossen_answered(self, data):
        """
        Subscriber op 'pending_question:answered', filtert op onze
        eigen vraag_type ("uitleg_oplossen") -- zelfde patroon als
        _on_classifier_pending_answered() hierboven. Bij bevestiging
        wordt de bewaarde tekst gewoon als een normale math-expressie
        gepubliceerd (intent_math), math.py doet de rest zoals bij elke
        andere berekening.
        """
        vraag_type = data.get("vraag_type", "")
        if vraag_type != "uitleg_oplossen":
            return

        signaal = data.get("signaal")
        tekst = getattr(self, "_pending_uitleg_bewerking_tekst", "")

        if signaal == "bevestiging" and tekst:
            dbg(f"{C_GREEN}→ uitleg-oplossen bevestigd: '{tekst}'{C_RESET}")
            self.event_bus.publish("intent_math", {"expr": tekst})
        else:
            dbg(f"{C_YELLOW}→ uitleg-oplossen ontkend of geen tekst bewaard{C_RESET}")

        # Opruimen ongeacht bevestiging/ontkenning -- een volgend,
        # ongerelateerd bericht mag niet per ongeluk nog aan deze
        # afgehandelde suggestie gekoppeld worden.
        self._pending_uitleg_bewerking_tekst = None
        self._pending_uitleg_oplossen_functienaam = None
        self._laatste_uitleg_naam = None

    # ---------------------------------------------------------
    # Activity Awareness (Deel A) — "ik ga <activiteit>"
    # ---------------------------------------------------------
    # Generiek patroon: werkt voor ONBEPERKT veel activiteiten, geen
    # aparte code nodig per nieuwe activiteit. Publiceert een
    # "activity_started"-event dat Layer 2 (pattern_matcher.py) en
    # later Layer 5/Activity-Aware Interaction gebruiken.
    # 100% symbolisch: puur patroonherkenning + een klein
    # synoniemen-tabelletje, geen ML/generatie.

    # Klein, uitbreidbaar tabelletje: spreektaal-variant -> vaste,
    # genormaliseerde activiteitsnaam. Puur onderhoud van een lijst,
    # geen nieuwe logica. Nieuwe activiteiten die hier niet in staan
    # werken nog steeds -- ze krijgen dan gewoon hun eigen letterlijke
    # naam als sleutel.
    ACTIVITEIT_SYNONIEMEN = {
        "koffiezetten": "koffie",
        "koffie zetten": "koffie",
        "koffie drinken": "koffie",
        "netflixen": "netflix",
        "netflix kijken": "netflix",
        "gamen": "gamen",
        "games spelen": "gamen",
        "coderen": "coderen",
        "programmeren": "coderen",
        "code schrijven": "coderen",
    }

    def detect_activity(self, text):
        t = text.lower().strip().rstrip("?.")

        prefixes = ["ik ga ", "ik ga nu ", "ik begin met ", "ik start met "]
        for p in prefixes:
            if t.startswith(p):
                activiteit = t[len(p):].strip()
                if not activiteit:
                    return False

                # Zelfde patroon als topic_detected:<naam> (zie
                # _emit_topic()): de activiteitsnaam zit IN de
                # event-type-string zelf, niet enkel in de data-dict.
                # Zo kan pattern_matcher.py (Layer 2) dit generiek
                # herkennen via dezelfde prefix-check die het al
                # gebruikt voor topic_detected, zonder aparte logica
                # per event-soort.
                dbg(f"{C_BLUE}→ activity_started:{activiteit}{C_RESET}")
                self.event_bus.publish(f"activity_started:{activiteit}", {
                    "naam": activiteit,
                    "tijd": self._huidige_tijd_iso()
                })
                return True

        return False

    def _huidige_tijd_iso(self):
        """Kleine helper zodat detect_activity() niet zelf datetime
        hoeft te importeren bovenaan het bestand -- lokale import,
        enkel gebruikt wanneer een activiteit ook echt herkend wordt."""
        from datetime import datetime
        return datetime.now().isoformat()

    # ---------------------------------------------------------
    # Pending Question — antwoord op Nova's eigen vraag verwerken
    # ---------------------------------------------------------
    # Bewust EEN EIGEN, losstaande woordenlijst hier -- NIET de
    # signal_classifier uit microlearning.py, want die herkent iets
    # anders (frustratie/waardering/interesse/verwarring/focus/kilte,
    # bedoeld om traits.json langzaam bij te sturen), geen bevestiging/
    # ontkenning. Een apart model zou hier overkill zijn: dit is een
    # kleine, gesloten set korte woorden zonder de taalkundige
    # dubbelzinnigheid die een classifier zou rechtvaardigen. 100%
    # symbolisch: woordenlijst-matching, geen ML, geen toon/sentiment-
    # interpretatie (zie interruption_learning_roadmap.md's
    # eerlijkheids-sectie: Nova mag DAT iets bevestigd/geweigerd werd
    # zien, nooit HOE geïrriteerd of enthousiast dat klonk).
    BEVESTIGING_WOORDEN = {
        "ja", "jup", "jep", "yep", "yes", "joa", "jow",
        "oke", "oké", "ok", "okay", "okee", "okeej",
        "zeker", "zeker weten", "zeker wel",
        "tuurlijk", "natuurlijk", "vanzelfsprekend",
        "prima", "goed", "prima hoor", "goed hoor",
        "graag", "graag gedaan", "graag wel",
        "yolo", "toch wel", "waarom niet",
        "kom maar", "ga je gang", "zeg het maar",
        "mag", "mag wel", "is goed", "is oke", "is oké",
    }

    ONTKENNING_WOORDEN = {
        "nee", "neu", "nope", "no", "non",
        "nee hoor", "neu hoor", "liever niet",
        "nu niet", "niet nu", "later", "straks liever",
        "niet nodig", "hoeft niet", "laat maar",
        "niet storen", "wacht liever", "wacht nog even",
        "nog niet", "een andere keer", "niet echt",
    }

    def _interpreteer_ja_nee(self, text):
        """
        Geeft "bevestiging", "ontkenning" of None terug (bij twijfel/
        onherkend) op basis van woordenlijst-matching. Geen ML, geen
        confidence-score -- gewoon een letterlijke match tegen een
        vaste set, zoals hierboven beschreven.
        """
        t = text.lower().strip().rstrip("?.!")

        if t in self.BEVESTIGING_WOORDEN:
            return "bevestiging"
        if t in self.ONTKENNING_WOORDEN:
            return "ontkenning"

        # Ook een korte zin die MET zo'n woord begint accepteren
        # (bv. "ja hoor, ga je gang" -- niet enkel exacte matches),
        # zolang de zin kort blijft. Een lange, inhoudelijke zin die
        # toevallig met "ja" begint ("ja, ik denk dat het weer...")
        # willen we NIET als kort bevestigingsantwoord meepikken --
        # vandaar de lengte-grens.
        if len(t.split()) <= 4:
            for woord in self.BEVESTIGING_WOORDEN:
                if t.startswith(woord):
                    return "bevestiging"
            for woord in self.ONTKENNING_WOORDEN:
                if t.startswith(woord):
                    return "ontkenning"

        return None

    def _verwerk_pending_antwoord(self, text):
        """
        Wordt aangeroepen VOORDAT de normale intent-routing draait,
        enkel als pending_question.is_open() True is. Interpreteert
        het antwoord en publiceert "pending_question:answered" -- de
        module die de vraag stelde (bv. straks de interruption-
        tracker) luistert daarop en weet zelf wat ermee te doen op
        basis van "vraag_type". Dit mechanisme zelf beslist nooit wat
        het antwoord BETEKENT voor de rest van Nova, het levert enkel
        het geïnterpreteerde signaal af.

        Geeft True terug als het bericht als antwoord behandeld is
        (dus de normale routing NIET meer moet draaien), anders False.
        """
        pending = self.event_bus.modules.get("pending_question")
        if pending is None or not pending.is_open():
            return False

        vraag_type = pending.get_type()

        # Fase 4 (correcties, 28 juli 2026): EERST checken of dit een
        # correctie is ("nee ik bedoelde X"), VOORDAT de gewone ja/nee
        # -interpretatie draait. Dat is bewust, want
        # _interpreteer_ja_nee() heeft een lengte-limiet van 4 woorden
        # -- een langere correctiezin zoals "nee dat is het niet, ik
        # bedoel weer" zou daar anders NIET als ontkenning herkend
        # worden en gewoon "onherkend" opleveren.
        if self._verwerk_correctie(text, vraag_type):
            return True

        signaal = self._interpreteer_ja_nee(text)

        if signaal is None:
            # Onherkend antwoord -- de vraag blijft open staan (mag
            # nog steeds verlopen via de verval-tijd), Kevin krijgt
            # een kans om het nog eens duidelijker te zeggen. We
            # sturen HIER niets door naar de normale routing, want een
            # onduidelijk antwoord op een net gestelde vraag moet niet
            # als een volledig los, nieuw bericht behandeld worden.
            dbg(f"{C_YELLOW}→ pending_question: onherkend antwoord op '{vraag_type}'{C_RESET}")
            return True

        dbg(f"{C_YELLOW}→ pending_question:answered ({vraag_type} → {signaal}){C_RESET}")
        self.event_bus.publish("pending_question:answered", {
            "vraag_type": vraag_type,
            "signaal": signaal
        })
        pending.clear()
        return True

    # ---------------------------------------------------------
    # Intent-tabel (i.p.v. losse if-keten in route())
    # ---------------------------------------------------------
    # Elke regel = (topic_naam, detect_functie). De VOLGORDE van deze
    # lijst = de prioriteit, exact zoals voorheen de volgorde van de
    # if-blokken in route() dat bepaalde. Wordt als instance-attribuut
    # opgebouwd in __init__ (self._build_intent_tabel()), niet als
    # class-attribuut, omdat de functies aan 'self' gebonden methoden
    # zijn die pas bestaan nadat de instance is aangemaakt.
    #
    # Let op: dit is GEEN vervanging van alle stappen in route(). Een
    # aantal stappen (pending question, reboot, teach, example,
    # confirm, relation-flow via semantic, sense-choice, ja/nee-
    # confirm, fallback) passen niet in dit (topic, detect)-patroon
    # en blijven bewust als aparte, expliciete stappen in route()
    # staan -- zie de commentaren daar voor waarom.
    def _build_intent_tabel_deel1(self):
        """
        Stappen 3 t/m 7 (zie route()) -- alles VOOR de definition-
        check, want die heeft een dynamische topic-naam en past niet
        in dit (topic, detect)-patroon.

        LET OP (5 aug 2026): "help" en "uitleg" staan hier BEWUST NIET
        meer in -- ze kregen elk een dynamische topic-naam (Layer
        2-koppeling, zie nova_changelog.md) en verhuisden daarom naar
        hun eigen expliciete stap in route(), net zoals detection
        hieronder al deed. Ze worden nu vóór deze tabel-lus in route()
        gecontroleerd, in dezelfde volgorde als voorheen (help/uitleg
        vóór memory/self_architecture/identity/conversie/math).
        """
        return [
            ("greeting",         self.detect_greeting),
            ("thanks",           self.detect_thanks),
            ("on_this_day",      self.detect_on_this_day),
            ("vakantie",         self.detect_vakantie),
            ("holiday",          self.detect_holiday),
            ("calendar",         self.detect_calendar),
            ("time",             self.detect_time),
            # rain vóór weather: "wanneer is het weer droog" bevat "weer"
            ("rain",             self.detect_rain),
            ("weather",          self.detect_weather),
            ("open_app",         self.detect_open_app),
            ("close_app",        self.detect_close_app),
            # chess vóór math: zetten zoals "e2e4" mogen niet als
            # math gezien worden
            ("chess",            self.detect_chess),
            ("memory",           self.detect_memory),
            # self_architecture vóór identity: "hoe werk je" gaat over
            # architectuur, niet over persoonlijkheid, en moet niet
            # per ongeluk door de identity-patronen opgepikt worden
            ("self_architecture", self.detect_self_architecture),
            # uiterlijk vóór identity: "hoe ziet je haar eruit" gaat over
            # uiterlijk (data/uiterlijk.json), niet over persoonlijkheid.
            # De tabel emit zelf topic_detected:uiterlijk.
            # kledingvraag vóór uiterlijk: "wat draag je" gaat over de
            # kledingstaat, niet over een lichaamsdeel.
            ("kledingvraag",     self.detect_kledingvraag),
            ("uiterlijk",        self.detect_uiterlijk),
            ("identity",         self.detect_identity_question),
            # conversie vóór math: een conversiezin ("hoeveel ml is
            # 250 cl?") moet eerst als conversie herkend en vertaald
            # worden naar .to(...)-syntax, vóór detect_math() de zin
            # eventueel al op een andere manier oppikt
            ("conversie",        self.detect_conversie),
            ("math",             self.detect_math),
            ("kleding",          self.detect_kleding),
            ("body",             self.detect_body),
            ("lichaam_feedback", self.detect_lichaam_feedback),
            ("doel",             self.detect_doel),
        ]

    def _build_intent_tabel_deel2(self):
        """
        Stappen 10 t/m 10d (zie route()) -- alles NA de relation-flow
        via semantic._detect_relation(), die zelf geen vaste topic-
        naam heeft en dus apart in route() blijft staan.
        """
        return [
            ("relatie",          self.detect_relation_check),
            ("part_of",          self.detect_part_of_check),
            ("subtypes",         self.detect_subtypes_query),
            ("parts",            self.detect_parts_query),
            ("related_to_check", self.detect_related_to_check),
            ("compare_concepts", self.detect_compare_concepts),
            ("bridge_query",     self.detect_bridge_query),
            ("trending_query",   self.detect_trending_query),
            ("activity",         self.detect_activity),
            # preference_query VOOR preference (Fase 4 vóór Fase 3):
            # een VRAAG ("wat kan ik drinken?") moet niet per ongeluk
            # door detect_preference() als een NIEUWE uitspraak gelezen
            # worden. detect_preference_query() herkent vraag-vormen,
            # detect_preference() herkent uitspraak-vormen -- ze
            # overlappen normaal niet qua triggerzinnen, maar de
            # volgorde hier is een extra vangnet.
            ("preference_query", self.detect_preference_query),
            # preference bewust als ALLERLAATSTE (na activity): een
            # zin als "ik ga slapen" of "ik speel graag schaak" moet
            # eerst de kans krijgen om als activity/chess herkend te
            # worden -- pas als niets specifieker matcht, proberen we
            # de generieke voorkeur-patronen (Fase 3, zie detect_
            # preference() hierboven).
            ("preference",       self.detect_preference),
        ]

    # ---------------------------------------------------------
    # Intent Classifier (Fase 3, 28 juli 2026) — ML-fallback wanneer
    # GEEN enkele bestaande detect_*() een match vond. Zie
    # intent_classifier_roadmap.md voor de volledige onderbouwing.
    #
    # Drempels (Kevin's keuze, 28 juli 2026):
    #   >= 0.70            -> direct de categorie afhandelen, geen vraag
    #   0.30 t/m 0.70 (excl)-> pending_question stellen, wacht op ja/nee
    #   < 0.30              -> loggen naar unmatched_intents.jsonl,
    #                          daarna gewoon door naar fallback()
    # ---------------------------------------------------------
    DREMPEL_DIRECT = 0.70
    DREMPEL_VRAAG = 0.30

    # Nederlandse, spreektalige labels per categorie -- gebruikt in de
    # bevestigingsvraag ("Bedoel je dat je wil <label>?"). Los van de
    # interne Engelse categorienamen zelf, puur voor leesbare zinnen.
    # 29 juli 2026: TWEE aparte mappings i.p.v. één -- een eerdere
    # versie hergebruikte dezelfde tekst in "Bedoel je dat je
    # {label_nl}?" EN "Oké, dus je wil {label_nl}.", maar Nederlandse
    # werkwoordsvervoeging verschilt tussen die twee zinsconstructies
    # ("je WEET" vs "je wil WETEN"). Bleek concreet fout te lopen bij
    # chess_evaluation ("Bedoel je dat je weten..." klonk krom). Nu
    # heeft elke categorie een losse, grammaticaal juiste tekst per
    # zinsvorm, zodat toekomstige nieuwe categorieën dit meteen goed
    # kunnen instellen zonder dezelfde valkuil.
    _CLASSIFIER_LABEL_NL_VRAAG = {
        "greeting": "even gedag wil zeggen",
        "time": "weet hoe laat het is",
        "weather": "het weer wil weten",
        "chess": "wil schaken",
        "self_architecture": "wil weten hoe ik in elkaar zit",
        "identity": "iets over mij wil weten",
        "math": "een berekening wil laten maken",
        "activity": "een activiteit wil starten",
        "preference": "een voorkeur wil delen",
        "chess_evaluation": "wil weten wat er mis ging met een zet",
        "memory_query": "iets wil weten over een eerder gesprek",
        "thanks": "me wil bedanken",
        "rain": "iets over regen wil weten",
    }

    _CLASSIFIER_LABEL_NL_BEVESTIGING = {
        "greeting": "gedag zeggen",
        "time": "weten hoe laat het is",
        "weather": "het weer weten",
        "chess": "schaken",
        "self_architecture": "weten hoe ik in elkaar zit",
        "identity": "iets over mij weten",
        "math": "een berekening laten maken",
        "activity": "een activiteit starten",
        "preference": "een voorkeur delen",
        "chess_evaluation": "weten wat er mis ging met een zet",
        "memory_query": "iets weten over een eerder gesprek",
        "thanks": "me bedanken",
        "rain": "iets over regen weten",
    }

    # Generieke actie-koppeling per Intent Classifier-categorie (30
    # juli 2026): label -> functie die de ECHTE actie uitvoert i.p.v.
    # enkel een neutrale bevestigende tekst. Elke functie krijgt de
    # ORIGINELE tekst mee (nodig voor bv. weather/time, die de tekst
    # zelf doorgeven in hun payload) en publiceert zelf het juiste
    # event -- exact zoals de bestaande detect_*()-tegenhangers dat al
    # deden.
    #
    # BEWUST NIET in dit dictionary (blijven op de neutrale
    # bevestigingstekst hieronder, "Oké, dus je wil X..."):
    #   - identity / self_architecture: vereisen een sub_intent uit
    #     een lijst van ~20 opties (who/age/is_ai/geheugen/denken/...)
    #     die uit de brede classifier-categorie niet af te leiden is
    #     -- een gok hier zou een verzonnen sub_intent betekenen.
    #     Mogelijk vervolgpunt (Kevin, 30 juli 2026), nog niet gebouwd.
    #   - activity: vereist de letterlijke activiteitsnaam UIT de
    #     tekst gehaald ("ik ga koken" -> "koken") -- bij een
    #     classifier-gok is niet zeker dat die naam er überhaupt
    #     herkenbaar in staat.
    #   #   - math: ✅ 4 augustus 2026, kale koppeling toegevoegd (zoals
    #     weather/time -- publiceert gewoon {"expr": text} zonder
    #     verdere verwerking). BELANGRIJKE BEPERKING: dit dekt enkel
    #     zinnen die de classifier op TAALGEBRUIK als "math" herkent
    #     maar die Laag 1 (detect_math(), operator/keyword-check) MIST
    #     -- en zulke zinnen bevatten per definitie geen symbolische
    #     expressie die math.py (SymPy) kan parsen (bv. "wat is drie
    #     plus vijf" i.p.v. "3+5", of "zoek de waarde van x, vergelijking
    #     2x+3=7" i.p.v. "solve_sym(2*x+3-7, x)") -- die zouden dus
    #     gewoon een nette foutmelding van math.py's bestaande
    #     try/except krijgen, geen crash, maar ook geen bruikbaar
    #     antwoord. Natuurlijke-taal-naar-SymPy-syntax vertalen is een
    #     apart, nog te bouwen vervolgpunt -- zie "Volgende stappen" in
    #     nova_state.md.
    #   - preference: ✅ 4 augustus 2026, OPGELOST via een tussenvraag
    #     (zie _actie_preference_classifier hieronder) -- geen sub_intent
    #     zoals bij identity, maar een ONTBREKEND WOORD. In tegenstelling
    #     tot identity/self_architecture/activity is dat woord niet uit
    #     de bestaande tekst te herwinnen (zelfde regex die het al
    #     miste, nog eens proberen verandert niets), dus lossen we het
    #     op door er gewoon actief naar te vragen i.p.v. te gokken.
    def _actie_chess_classifier(self, text):
        """
        Zelfde sub-actie-keuze als de oude, hardcoded if-tak in
        _voer_classifier_intent_uit() hierboven -- enkel verplaatst
        naar het generieke register, gedrag ongewijzigd.
        """
        chess_engine = self.event_bus.modules.get("chess_engine")
        partij_voorbij = (
            chess_engine is None
            or not hasattr(chess_engine, "board")
            or chess_engine.board.is_game_over()
        )
        if partij_voorbij:
            self.event_bus.publish("intent_chess_new", {})
        else:
            self.event_bus.publish("intent_chess_board", {})

    def _actie_greeting_classifier(self, text):
        self.event_bus.publish("intent_greeting", {"sender": self._get_sender_name()})

    def _actie_thanks_classifier(self, text):
        """
        Thanks-via-classifier (18 oktober 2026): kaal, geen woord of
        sub-type nodig, dus meteen hetzelfde antwoord als detect_thanks()
        (zelfde varianten en variant-feedback via _stuur_bedankt_antwoord).
        De tekst zelf wordt niet gebruikt.
        """
        self._stuur_bedankt_antwoord()

    def _actie_rain_classifier(self, text):
        """
        Rain-via-classifier (18 oktober 2026): kaal, de volledige tekst
        gaat mee. rain.py kiest zelf begin/stop/onweer uit woorden in de
        tekst en antwoordt bij een zin zonder regenwoord ("moet ik een
        paraplu meenemen") met het standaardantwoord "gaat het regenen".
        Dag-woord-keuze gedeeld met detect_rain() via _stuur_regen_vraag().
        """
        self._stuur_regen_vraag(text)

    def _actie_preference_classifier(self, text):
        """
        Preference-via-classifier (4 augustus 2026): in tegenstelling
        tot chess/weather/time/greeting kan hier geen event meteen
        gepubliceerd worden -- _ontleed_voorkeur_zin() (dezelfde regex
        als detect_preference() gebruikt) heeft deze tekst AL geprobeerd
        en gemist, dus nog eens dezelfde regex aanroepen zou altijd
        hetzelfde niks opleveren. In plaats van te gokken (bv. "laatste
        zelfstandig naamwoord in de zin"), vraagt Nova gewoon actief
        naar het ontbrekende woord. Het sentiment zelf hoeft niet
        apart gevraagd te worden: sentiment_classifier.py kan de
        VOLLEDIGE originele zin zelfstandig classificeren zodra we het
        woord hebben (zie verwerk_preference_woord_antwoord()
        hieronder) -- dat gebeurt daar, niet hier.
        """
        self._pending_preference_woord = {"volledige_zin": text}
        self.event_bus.publish("chat_response", {
            "text": "Over welk woord gaat dat?"
        })

    # Signaalwoorden voor "algemeen, geen specifiek onderwerp bedoeld"
    # -- gebruikt door _actie_memory_query_classifier hieronder om te
    # bepalen of meteen het woordloze resultaat getoond kan worden,
    # zonder tussenvraag. Zelfde soort lichte, gerichte check als de
    # bestaande detect_memory_query()'s exacte-lijst-match, maar losser
    # (regex i.p.v. exacte zinnen) zodat ook AFWIJKENDE formuleringen
    # van de algemene variant herkend worden.
    _MEMORY_QUERY_ALGEMEEN_REGEX = re.compile(
        r"\b(vaak|meestal|meeste|meest|regelmatig)\b"
    )
    _MEMORY_QUERY_SPECIFIEK_REGEX = re.compile(
        r"(?<!waar)(?<!hier)(?<!daar)\bover\s+\w+"
    )

    def _lijkt_memory_query_algemeen(self, text: str) -> bool:
        """
        Geeft True terug als de tekst op de ALGEMENE variant lijkt
        ("waar praten we vaak over", zonder specifiek onderwerp) i.p.v.
        de SPECIFIEKE variant ("wat vroeg ik over python"). Bewust een
        lichte, gerichte check (signaalwoorden + uitsluiting van "over
        <woord>"), geen volledige NLP -- bij een foute inschatting is
        het gevolg onschadelijk: hooguit een overbodige of ontbrekende
        tussenvraag, nooit een verkeerd opgeslagen resultaat.
        """
        t = text.lower().strip()
        heeft_signaal = bool(self._MEMORY_QUERY_ALGEMEEN_REGEX.search(t))
        heeft_specifiek_onderwerp = bool(self._MEMORY_QUERY_SPECIFIEK_REGEX.search(t))
        return heeft_signaal and not heeft_specifiek_onderwerp

    def _actie_memory_query_classifier(self, text):
        """
        Memory_query-via-classifier (6 augustus 2026). In tegenstelling
        tot chess_evaluation/weather/time (altijd kaal) en preference
        (altijd een tussenvraag nodig), heeft memory_query TWEE
        varianten: een woordloze ("waar praten we vaak over") en een
        met specifiek onderwerp ("wat heb ik je gevraagd over X").

        Bij de woordloze variant is een tussenvraag overbodig en zelfs
        onnatuurlijk -- Kevin gaf expliciet aan dat zo'n zin DIRECT
        naar het algemene resultaat moet gaan, geen extra rondje. Bij
        de specifieke variant is een tussenvraag wel nodig: net als bij
        preference kan het woord niet simpelweg herwonnen worden --
        detect_memory_query()'s eigen regex heeft deze tekst al
        geprobeerd en gemist (anders was de classifier-route nooit
        bereikt).
        """
        if self._lijkt_memory_query_algemeen(text):
            self.event_bus.publish("intent_memory_query", {"keyword": None})
            return

        self._pending_memory_query_woord = True
        self.event_bus.publish("chat_response", {
            "text": "Over welk onderwerp wil je dat weten?"
        })

    _CLASSIFIER_ACTIE_REGISTER = {
        "chess": _actie_chess_classifier,
        "chess_evaluation": lambda self, text: self.event_bus.publish(
            "intent_chess_evaluation_query", {}
        ),
        "weather": lambda self, text: self.event_bus.publish(
            "intent_weather", {"text": text}
        ),
        "time": lambda self, text: self.event_bus.publish(
            "intent_time_query", {"text": text}
        ),
        "greeting": _actie_greeting_classifier,
        "preference": _actie_preference_classifier,
        "math": lambda self, text: self.event_bus.publish(
            "intent_math", {"expr": text}
        ),
        "memory_query": _actie_memory_query_classifier,
        "thanks": _actie_thanks_classifier,
        "rain": _actie_rain_classifier,
    }

    # Sentiment-nuance-tekst per categorie, voor de bevestiging in
    # verwerk_preference_woord_antwoord() hieronder -- puur cosmetisch,
    # zelfde soort mapping als _CLASSIFIER_LABEL_NL_BEVESTIGING.
    _SENTIMENT_NL = {
        "positief": "dat je dat leuk vindt",
        "negatief": "dat je dat niet leuk vindt",
        "neutraal_gemengd": "dat het gemengde gevoelens bij je oproept",
    }

    def verwerk_preference_woord_antwoord(self, tekst: str) -> bool:
        """
        Checkt of er een openstaande "over welk woord gaat dat?"-vraag
        is (zie _actie_preference_classifier hierboven), en verwerkt
        'tekst' dan als het woord-antwoord. Geeft True terug als dit
        bericht zo verwerkt is (aanroeper moet stoppen met verdere
        routing), False als er niets open stond.

        Moet door route() gecontroleerd worden vóór de generieke
        fallback -- zelfde voorrang-redenering als concept_overview.py's
        verwerk_overview_antwoord(): als Nova net deze vraag stelde,
        mag het antwoord niet door een andere, generieke intent
        opgevangen worden.

        Roept BEWUST niet het bestaande 'intent_preference_detected'-
        event aan (dat _on_preference_detected() zou opvangen) --
        die subscriber slaat wel op, maar geeft geen chat_response
        terug, dus Kevin zou na dit antwoord stilte krijgen. Hier
        wordt dezelfde opslag-logica daarom rechtstreeks aangeroepen,
        zodat het resultaat (het sentiment) meteen bevestigd kan
        worden.
        """
        if not self._pending_preference_woord:
            return False

        volledige_zin = self._pending_preference_woord["volledige_zin"]
        self._pending_preference_woord = None

        woord = tekst.strip().lower().strip(".,!?;:")
        if not woord:
            self.event_bus.publish("chat_response", {
                "text": "Dat heb ik niet goed verstaan, laten we het hier maar bij laten."
            })
            return True

        sentiment = self._verfijn_sentiment(volledige_zin, "positief")

        if self.kevin_profile:
            self.kevin_profile.add_preference(woord, sentiment, bron="automatisch")

        sentiment_nl = self._SENTIMENT_NL.get(sentiment, sentiment)
        self.event_bus.publish("chat_response", {
            "text": f"Genoteerd! Ik onthoud van '{woord}' {sentiment_nl}."
        })
        return True

    _MEMORY_QUERY_NEGATIEF_ANTWOORD = {
        "nee", "neen", "geen", "niks", "niets", "weet niet", "weet ik niet",
        "gewoon algemeen", "algemeen", "maakt niet uit",
    }

    def verwerk_memory_query_woord_antwoord(self, tekst: str) -> bool:
        """
        Checkt of er een openstaande "over welk onderwerp wil je dat
        weten?"-vraag is (zie _actie_memory_query_classifier hierboven),
        en verwerkt 'tekst' dan als het antwoord. Geeft True terug als
        dit bericht zo verwerkt is (aanroeper moet stoppen met verdere
        routing), False als er niets open stond.

        Moet door route() gecontroleerd worden vóór de generieke
        fallback, zelfde voorrangsprincipe als
        verwerk_preference_woord_antwoord() hierboven.

        Een leeg antwoord OF een expliciet negatief/onzeker antwoord
        (zie _MEMORY_QUERY_NEGATIEF_ANTWOORD) valt terug op het
        ALGEMENE resultaat (keyword=None) i.p.v. de vraag simpelweg te
        laten vervallen -- zo gaat er nooit een compleet antwoord
        verloren, enkel een minder specifiek.
        """
        if not self._pending_memory_query_woord:
            return False

        self._pending_memory_query_woord = None

        woord = tekst.strip().lower().strip(".,!?;:")
        if not woord or woord in self._MEMORY_QUERY_NEGATIEF_ANTWOORD:
            self.event_bus.publish("intent_memory_query", {"keyword": None})
            return True

        self.event_bus.publish("intent_memory_query", {"keyword": woord})
        return True

    # Fase 4 (correcties, 28 juli 2026): omgekeerde mapping -- welk
    # Nederlands woord dat Kevin typt na "ik bedoelde ..." hoort bij
    # welk intern label. Bewust een VASTE, expliciete lijst (geen ML)
    # als eerste, betrouwbare poging -- enkel als een woord hier NIET
    # in staat, valt _herken_correctie_label() terug op de classifier
    # zelf als vangnet (zie die methode voor de reden).
    _CORRECTIE_WOORDEN_NL = {
        "schaken": "chess", "schaak": "chess",
        "weer": "weather", "het weer": "weather",
        "tijd": "time", "hoe laat": "time",
        "rekenen": "math", "wiskunde": "math", "berekening": "math",
        "identiteit": "identity", "jezelf": "identity",
        "wie je bent": "identity",
        "architectuur": "self_architecture", "je brein": "self_architecture",
        "hoe je werkt": "self_architecture",
        "activiteit": "activity", "iets doen": "activity",
        "voorkeur": "preference", "wat ik leuk vind": "preference",
        "begroeten": "greeting", "gedag zeggen": "greeting",
    }

    # Woorden waarmee een ontkenning/correctie kan beginnen -- los van
    # ONTKENNING_WOORDEN hierboven, want DIE lijst is beperkt tot max.
    # 4 woorden (regel _interpreteer_ja_nee) en zou dus een langere
    # correctiezin zoals "nee dat is het niet, ik bedoel weer" missen.
    _CORRECTIE_START_WOORDEN = ("nee", "neen", "nope", "non")

    def _detecteer_correctie(self, text):
        """
        Herkent of 'text' een correctie op een classifier-vraag is,
        zoals "nee ik bedoelde weer" of "neen, weer" of "nee dat is
        het niet, ik bedoel weer". Geeft het RUWE correctie-woord terug
        (bv. "weer"), of None als er geen correctiepatroon herkend
        wordt.

        Volgorde (eerste match wint):
          1. bevat "bedoel" of "bedoelde"? -> alles NA dat woord
          2. bevat een komma? -> alles NA de LAATSTE komma
          3. anders: geen correctie herkend (val terug op de gewone
             _interpreteer_ja_nee() ontkenning-detectie)

        Bewust GEEN lengte-limiet hier (in tegenstelling tot
        _interpreteer_ja_nee) -- een correctiezin mag zo lang zijn als
        nodig, zolang ze met een ontkenningswoord begint.
        """
        t = text.lower().strip().rstrip("?.!")

        begint_met_ontkenning = any(
            t.startswith(woord) for woord in self._CORRECTIE_START_WOORDEN
        )
        if not begint_met_ontkenning:
            return None

        for sleutelwoord in ("bedoelde", "bedoel"):
            if sleutelwoord in t:
                _, _, rest = t.partition(sleutelwoord)
                rest = rest.strip(" ,.")
                if rest:
                    return rest

        if "," in t:
            rest = t.rsplit(",", 1)[-1].strip(" .")
            if rest:
                return rest

        return None

    # Fase 4 (correcties, 28 juli 2026): minimale confidence die de
    # classifier moet halen op een LOS correctiewoord (bv. enkel
    # "koken") vooraleer we dat vertrouwen als vangnet. Een los woord
    # scoort doorgaans lager/onbetrouwbaarder dan een volledige zin,
    # dus bewust STRENGER dan de gewone DREMPEL_VRAAG (0.35) -- anders
    # zou een woord dat bij GEEN van de 9 categorieën hoort (zoals
    # "koken") toch een willekeurig, fout label toegewezen krijgen en
    # als "gecorrigeerd" (dus MET ZEKERHEID juist) worden opgeslagen.
    DREMPEL_CORRECTIE_VANGNET = 0.40

    def _herken_correctie_label(self, correctie_woord):
        """
        Zet het ruwe correctie-woord (bv. "weer") om naar een intern
        label (bv. "weather").

        Eerst de vaste, expliciete _CORRECTIE_WOORDEN_NL-lijst
        proberen (betrouwbaar, voorspelbaar). Staat het woord daar
        niet in, dan de classifier zelf als vangnet gebruiken -- maar
        ENKEL als de score boven DREMPEL_CORRECTIE_VANGNET ligt. Onder
        die drempel geven we liever eerlijk "onbekend" terug (zie
        _verwerk_correctie(), die dit dan naar
        onbekende_correcties.jsonl logt) dan een gegokt label blind
        als "gecorrigeerd, met zekerheid juist" te bewaren.
        """
        if correctie_woord in self._CORRECTIE_WOORDEN_NL:
            return self._CORRECTIE_WOORDEN_NL[correctie_woord]

        if self.intent_classifier:
            resultaat = self.intent_classifier.predict(correctie_woord)
            if resultaat and resultaat["confidence"] >= self.DREMPEL_CORRECTIE_VANGNET:
                dbg(f"{C_YELLOW}→ correctiewoord '{correctie_woord}' niet in "
                    f"vaste lijst, classifier gokt: {resultaat['label']} "
                    f"(confidence {resultaat['confidence']}){C_RESET}")
                return resultaat["label"]
            elif resultaat:
                dbg(f"{C_YELLOW}→ correctiewoord '{correctie_woord}' -- "
                    f"classifier te onzeker ({resultaat['confidence']} < "
                    f"{self.DREMPEL_CORRECTIE_VANGNET}), niet vertrouwd"
                    f"{C_RESET}")

        return None

    def _log_gecorrigeerd_voorbeeld(self, tekst, label):
        """
        Slaat een DOOR KEVIN BEVESTIGDE correctie op in
        data/gecorrigeerde_voorbeelden.jsonl -- bewust een apart
        bestand, LOS van training_data.json (dat blijft Kevin's eigen,
        handmatig beheerde bestand) en los van unmatched_intents.jsonl
        (dat bevat ONZEKERE gokken zonder bevestigd label, dit hier
        bevat enkel MET ZEKERHEID correct gelabelde voorbeelden).

        Een toekomstige Fase 5 (periodieke hertraining, elke nacht/4
        uur -- Kevin's keuze, 28 juli 2026) leest training_data.json
        EN dit bestand samen om te trainen, zodat niets verloren gaat
        zonder dat Kevin zelf iets hoeft te kopiëren.
        """
        import json
        import os
        from datetime import datetime

        pad = os.path.join("data", "gecorrigeerde_voorbeelden.jsonl")
        regel = {
            "tekst": tekst,
            "label": label,
            "bron": "gecorrigeerd",
            "tijdstip": datetime.now().isoformat()
        }
        try:
            os.makedirs("data", exist_ok=True)
            with open(pad, "a", encoding="utf-8") as f:
                f.write(json.dumps(regel, ensure_ascii=False) + "\n")
        except Exception as e:
            dbg(f"{C_RED}kon gecorrigeerde_voorbeelden.jsonl niet "
                f"schrijven: {e}{C_RESET}")

    def _log_onbekende_correctie(self, origineel, correctie_woord):
        """
        Slaat een correctiewoord op dat bij GEEN van de 9 bestaande
        categorieën goed paste (niet in _CORRECTIE_WOORDEN_NL, en de
        classifier was er ook niet zeker genoeg van). Dit is Kevin's
        hint-lijst voor mogelijke NIEUWE categorieën/modules die nog
        niet bestaan (bv. "koken" zou hier een paar keer kunnen
        opduiken en dan blijkt dat een eigen intent te verdienen) --
        bewust LOS van gecorrigeerde_voorbeelden.jsonl (dat bevat enkel
        MET ZEKERHEID juiste labels voor bestaande categorieën) en van
        unmatched_intents.jsonl (dat bevat classifier-onzekerheid over
        HELE zinnen, niet over een specifiek correctiewoord).
        """
        import json
        import os
        from datetime import datetime

        pad = os.path.join("data", "onbekende_correcties.jsonl")
        regel = {
            "originele_zin": origineel,
            "correctie_woord": correctie_woord,
            "tijdstip": datetime.now().isoformat()
        }
        try:
            os.makedirs("data", exist_ok=True)
            with open(pad, "a", encoding="utf-8") as f:
                f.write(json.dumps(regel, ensure_ascii=False) + "\n")
        except Exception as e:
            dbg(f"{C_RED}kon onbekende_correcties.jsonl niet "
                f"schrijven: {e}{C_RESET}")

    def _verwerk_correctie(self, text, vraag_type):
        """
        Wordt aangeroepen vanuit _verwerk_pending_antwoord() ZODRA een
        correctiepatroon herkend is ("nee ik bedoelde X") op een
        classifier-vraag. Handelt het VOLLEDIGE correctie-scenario af:
        label herkennen, opslaan als trainingsvoorbeeld, de juiste
        actie alsnog uitvoeren, en de pending question sluiten.

        Geeft True terug als de correctie volledig verwerkt is,
        anders False (dan valt de aanroeper terug op de normale
        ja/nee-afhandeling).
        """
        pending = self.event_bus.modules.get("pending_question")

        if not vraag_type.startswith("classifier_intent_") or \
           self._laatste_classifier_vraag is None:
            return False

        correctie_woord = self._detecteer_correctie(text)
        if correctie_woord is None:
            return False

        nieuw_label = self._herken_correctie_label(correctie_woord)
        if nieuw_label is None:
            dbg(f"{C_YELLOW}→ correctie herkend maar label onbekend: "
                f"'{correctie_woord}'{C_RESET}")
            # Hint-lijst voor mogelijke nieuwe categorieën (Kevin's
            # keuze, 28 juli 2026) -- LOS van gecorrigeerde_
            # voorbeelden.jsonl, want we weten hier NIET welk label
            # correct is, enkel dat geen van de 9 bestaande paste.
            originele_tekst = self._laatste_classifier_vraag["tekst"]
            self._log_onbekende_correctie(originele_tekst, correctie_woord)
            self.event_bus.publish("chat_response", {
                "text": f"Sorry, ik ken '{correctie_woord}' niet als "
                        f"onderwerp. Kan je het anders formuleren?"
            })
            if pending:
                pending.clear()
            self._laatste_classifier_vraag = None
            return True

        originele_tekst = self._laatste_classifier_vraag["tekst"]
        oud_label = self._laatste_classifier_vraag["label"]

        dbg(f"{C_GREEN}→ correctie: '{originele_tekst}' was gegokt als "
            f"'{oud_label}', Kevin corrigeert naar '{nieuw_label}'{C_RESET}")
        self._log_gecorrigeerd_voorbeeld(originele_tekst, nieuw_label)

        if pending:
            pending.clear()
        self._laatste_classifier_vraag = None

        # Meteen de juiste actie alsnog proberen uit te voeren (Kevin's
        # keuze, 28 juli 2026) -- hergebruikt dezelfde methode als bij
        # een gewone bevestiging, dus chess toont het bord/start een
        # nieuwe partij, de rest geeft de neutrale bevestigende tekst.
        # 30 juli 2026: originele_tekst meegegeven, nodig voor de
        # nieuw ondersteunde acties (weather/time geven de tekst door).
        self._voer_classifier_intent_uit(nieuw_label, originele_tekst)
        return True

    def _probeer_intent_classifier(self, text):
        """
        Wordt aangeroepen als LAATSTE stap in route(), enkel als geen
        enkele bestaande detect_*() iets herkende. Retourneert True als
        dit bericht hierdoor afgehandeld is (vraag gesteld OF direct
        uitgevoerd), anders False (dan gaat route() gewoon door naar
        de normale fallback()).

        BELANGRIJK (eerlijkheid): de classifier kiest ALTIJD het minst
        -slechte label uit haar lijst, ook bij een compleet onbekende
        zin -- ze heeft geen "ik weet het niet"-status. Daarom wordt
        hier NOOIT enkel op confidence vertrouwd zonder drempel, en
        wordt alles onder DREMPEL_VRAAG apart gelogd voor toekomstig
        bijtrainen i.p.v. genegeerd.
        """
        if not self.intent_classifier:
            return False

        resultaat = self.intent_classifier.predict(text)
        if resultaat is None:
            # Nog geen getraind model beschikbaar (bv. te weinig data)
            return False

        label = resultaat["label"]
        confidence = resultaat["confidence"]

        if confidence >= self.DREMPEL_DIRECT:
            dbg(f"{C_GREEN}→ classifier direct: '{label}' "
                f"(confidence {confidence}){C_RESET}")
            self._voer_classifier_intent_uit(label, text)
            return True

        if confidence >= self.DREMPEL_VRAAG:
            pending = self.event_bus.modules.get("pending_question")
            if pending is None:
                # Geen pending_question-module geladen -- kan niet
                # netjes vragen, dus behandel dit dan maar als
                # onzeker genoeg om te loggen i.p.v. te gokken.
                self._log_unmatched_intent(text, resultaat)
                return False

            label_nl = self._CLASSIFIER_LABEL_NL_VRAAG.get(label, label)
            dbg(f"{C_YELLOW}→ classifier twijfel: '{label}' "
                f"(confidence {confidence}) -- vraag bevestiging{C_RESET}")
            pending.set(f"classifier_intent_{label}", verval_seconden=60)
            # Fase 4 (correcties, 28 juli 2026): bewaar de ORIGINELE
            # zin kortstondig in RAM, puur voor de duur tussen vraag en
            # antwoord -- verdwijnt vanzelf zodra het antwoord verwerkt
            # is (zie _verwerk_correctie()) of de vraag verloopt.
            self._laatste_classifier_vraag = {
                "tekst": text,
                "label": label
            }
            self.event_bus.publish("chat_response", {
                "text": f"Bedoel je dat je {label_nl}?"
            })
            return True

        # confidence < DREMPEL_VRAAG -- te onzeker om zelfs te vragen.
        # Loggen voor toekomstig bijtrainen. Daarna (Fase 13) nog een
        # kans via semantic: kent Nova een woord uit de zin dat bij een
        # categorie hoort? Zo ja: vraag het. Zo nee: normale fallback().
        self._log_unmatched_intent(text, resultaat)
        if self._probeer_concept_hint(text):
            return True
        return False

    def _probeer_concept_hint(self, text):
        """
        Fase 13: gebruikt concepts.json als routing-hint wanneer de
        classifier te onzeker is. Voert NOOIT zelf iets uit, stelt
        altijd eerst de bevestigingsvraag (zelfde route als de
        classifier-twijfel, dus 'nee ik bedoelde X' werkt ook).
        """
        from core.concept_hint import hint_voor_zin

        pending = self.event_bus.modules.get("pending_question")
        if pending is None:
            return False

        hint = hint_voor_zin(text)
        if not hint:
            return False

        label = hint["label"]
        if label not in self._CLASSIFIER_ACTIE_REGISTER:
            return False

        label_nl = self._CLASSIFIER_LABEL_NL_VRAAG.get(label, label)
        dbg(f"{C_YELLOW}→ concept-hint: '{label}' via "
            f"'{hint['sleutelwoord']}' -> '{hint['anker']}' "
            f"(afstand {hint['afstand']}) -- vraag bevestiging{C_RESET}")
        pending.set(f"classifier_intent_{label}", verval_seconden=60)
        self._laatste_classifier_vraag = {"tekst": text, "label": label}
        self.event_bus.publish("chat_response", {
            "text": (f"Bedoel je dat je {label_nl}? "
                     f"(Ik denk dat omdat '{hint['sleutelwoord']}' "
                     f"bij '{hint['anker']}' hoort.)")
        })
        return True

    def _log_unmatched_intent(self, text, resultaat):
        """
        Slaat een onherkende/onzekere zin op in data/unmatched_intents
        .jsonl -- één JSON-object per regel, zodat Kevin dit later
        rustig kan doorlopen als hint-lijst voor mogelijke nieuwe
        trainingsvoorbeelden of nieuwe modules. Puur toevoegen, nooit
        overschrijven.
        """
        import json
        import os
        from datetime import datetime

        pad = os.path.join("data", "unmatched_intents.jsonl")
        regel = {
            "tekst": text,
            "hoogste_gok": resultaat["label"],
            "confidence": resultaat["confidence"],
            "tijdstip": datetime.now().isoformat()
        }
        try:
            os.makedirs("data", exist_ok=True)
            with open(pad, "a", encoding="utf-8") as f:
                f.write(json.dumps(regel, ensure_ascii=False) + "\n")
        except Exception as e:
            dbg(f"{C_RED}kon unmatched_intents.jsonl niet schrijven: {e}{C_RESET}")

    def _voer_classifier_intent_uit(self, label, text=""):
        """
        Voert de daadwerkelijke actie uit voor een categorie die de
        classifier herkende -- ofwel direct (confidence >= 0.70), ofwel
        na een bevestigde pending_question (zie
        _on_classifier_pending_answered() hieronder).

        30 juli 2026: gebruikt nu _CLASSIFIER_ACTIE_REGISTER i.p.v.
        een hardcoded "if label == 'chess':". Staat het label in het
        register, dan voert de bijhorende functie de ECHTE actie uit
        (chess, chess_evaluation, weather, time, greeting -- zie de
        uitleg bij _CLASSIFIER_ACTIE_REGISTER hierboven voor welke
        categorieën BEWUST nog niet in dit register zitten en waarom).
        Staat het label er niet in, dan blijft het oude gedrag gewoon
        bestaan: een neutrale bevestigende chat_response.

        'text' is de ORIGINELE, ruwe tekst van Kevin's bericht -- nodig
        voor categorieën als weather/time die de tekst zelf doorgeven
        aan hun event-payload. Heeft een veilige lege-string-default,
        zodat een eventuele oude aanroep zonder dit argument niet
        meteen crasht (al geven alle drie de aanroeppunten hieronder
        het nu netjes door).
        """
        actie = self._CLASSIFIER_ACTIE_REGISTER.get(label)
        if actie is not None:
            actie(self, text)
            self._emit_topic(label, bron="classifier")
            return

        # Overige categorieën (identity, self_architecture, activity,
        # math, preference, en elk toekomstig onbekend label): neutrale
        # bevestigende tekst, gewoon het onderwerp benoemen. Geen
        # concrete sub-actie mogelijk -- zie roadmap-eerlijkheid: de
        # classifier kent enkel het label, geen sub-informatie.
        label_nl = self._CLASSIFIER_LABEL_NL_BEVESTIGING.get(label, label)
        self.event_bus.publish("chat_response", {
            "text": f"Oké, dus je wil {label_nl}. Zeg maar wat je precies bedoelt!"
        })
        self._emit_topic(label, bron="classifier")

    def _on_classifier_pending_answered(self, data):
        """
        Subscriber op 'pending_question:answered'. Dit event wordt
        gepubliceerd door ELKE module die met pending_question.py
        werkt (bv. ook interruption_tracker.py voor "mag_ik_storen"),
        dus we filteren hier expliciet op onze eigen vraag_type-prefix
        ("classifier_intent_") om niet op andermans vragen te
        reageren.
        """
        vraag_type = data.get("vraag_type", "")
        if not vraag_type.startswith("classifier_intent_"):
            return

        label = vraag_type[len("classifier_intent_"):]
        signaal = data.get("signaal")

        if signaal == "bevestiging":
            dbg(f"{C_GREEN}→ classifier-vraag bevestigd: {label}{C_RESET}")
            # 30 juli 2026: originele tekst nodig voor de nieuw
            # ondersteunde acties (weather/time). Deze komt niet mee
            # via 'data' (dat is pending_question.py's eigen payload),
            # maar staat nog in _laatste_classifier_vraag -- gezet in
            # _probeer_intent_classifier() bij het stellen van de
            # vraag, en nog niet gewist op dit punt. Veilige fallback
            # naar lege string als die er onverwacht toch niet is.
            originele_tekst = ""
            if self._laatste_classifier_vraag:
                originele_tekst = self._laatste_classifier_vraag.get("tekst", "")
            self._voer_classifier_intent_uit(label, originele_tekst)
        else:
            dbg(f"{C_YELLOW}→ classifier-vraag ontkend: {label}{C_RESET}")
            # Bewust GEEN unmatched_intents-logging hier: Kevin heeft
            # actief "nee" gezegd op de classifier's gok, dus we weten
            # dat dit specifieke label fout was -- maar we weten nog
            # niet wat het WEL had moeten zijn (zie roadmap, "geval 1").
            # Een toekomstige uitbreiding (Fase 4) kan Kevin hier de
            # kans geven het zelf te zeggen ("nee ik bedoelde X").

    # ---------------------------------------------------------
    # Topic events (Layer 2 topic-bewustzijn)
    # ---------------------------------------------------------
    def _emit_topic(self, naam, bron="detect", concept=None):
        """
        Stuurt een 'topic_detected:<naam>' event de EventBus op.
        Layer 2 (pattern_matcher.py) telt dit generiek mee op uur/dag,
        zodat er per onderwerp (schaken, weer, ...) patronen kunnen
        ontstaan. Geen nieuwe logica hier -- enkel doorgeven.

        Fase 6 (leren uit Layer 0, 28 juli 2026): 'bron' onderscheidt
        WAAR dit topic vandaan kwam -- "detect" (een bestaande,
        betrouwbare detect_*()-match, de default) versus "classifier"
        (de Intent Classifier gokte dit, Fase 3/4). Dit veld belandt
        mee in Layer 0 (memory.py slaat elk event + z'n volledige data
        op), en een latere hertrainings-uitbreiding gebruikt dit om
        ENKEL "detect"-topics als nieuw trainingsvoorbeeld te
        vertrouwen -- classifier-gokken opnieuw laten meetrainen zou
        een zelfbevestigend risico zijn (Kevin's keuze, 28 juli 2026).

        Taal & Redeneerlimieten (idee 1+2): optioneel 'concept' --
        indien meegegeven, wordt dit meteen vastgelegd in last_context
        als het nieuwe, expliciet besproken onderwerp (veiligheidsklep
        uit het ontwerp). Bestaande aanroepen die dit niet meegeven
        blijven volledig ongewijzigd werken (default None doet niets).
        """
        self.event_bus.publish(f"topic_detected:{naam}", {"bron": bron})

        if concept:
            last_ctx = self.event_bus.modules.get("last_context")
            if last_ctx is not None:
                last_ctx.set_concept(concept, antwoord_type=naam)

    # ---------------------------------------------------------
    # Taal & Redeneerlimieten, idee 1+2: referentie-resolutie +
    # ellipsis (zie taal_en_redeneerlimieten_roadmap.md)
    # ---------------------------------------------------------

    # Vaste, bewust kleine verwijswoorden-lijst -- makkelijker later
    # uit te breiden dan een te ruime lijst terug te snoeien nadat hij
    # al verkeerde matches gaf. "hij"/"zij"/"ze" bewust NIET
    # opgenomen (te dubbelzinnig zonder personenregistratie in
    # concepts.json); tijd-verwijzingen ("gisteren"/"toen") bewust
    # NIET (ander probleem, zou naar Layer 0-geschiedenis moeten
    # kijken, niet naar last_context).
    _VERWIJSWOORDEN = {
        "die", "dat", "deze", "dit", "hetzelfde", "hem", "het",
    }

    # Vaste combinatie "hetzelfde als (daar)net" -- apart van de
    # generieke functiewoorden-check hieronder, want "net"/"daarnet"
    # zijn zelf geen functiewoorden in de gewone zin, maar horen hier
    # wel bij een kale verwijzing.
    _VERWIJZING_TIJDSBIJWOORDEN = {"net", "daarnet", "zonet"}

    # Functiewoorden die overblijven mogen bij een "kale" verwijzing
    # (voorzetsels, hulpwerkwoorden, korte vraagwoorden) -- zelfde
    # soort vaste-lijst-aanpak als response_pipeline.py's
    # stopwoorden-lijst bij _auto_learn_from_sentence().
    _REFERENTIE_FUNCTIEWOORDEN = {
        "wat", "hoe", "waarom", "wanneer", "welke",
        "is", "was", "zijn", "waren",
        "bedoel", "bedoelde", "je", "meen", "meende",
        "ook", "nog", "eens", "weer", "en", "of", "dan", "als", "zo",
    }

    # Woorden die zelf al een volledig, op-zichzelf-staand onderwerp
    # aanduiden (Bug #33) -- ook al staan ze OOK in
    # _REFERENTIE_FUNCTIEWOORDEN als bijwoord/functiewoord. Zonder
    # deze check werd bv. "wat is het weer" foutief herkend als een
    # kale verwijzing: "wat"/"is" zijn functiewoorden, en "weer" staat
    # ZELF ook in _REFERENTIE_FUNCTIEWOORDEN (als bijwoord, "doe het
    # weer") -- waardoor de hele zin "leeg" leek terwijl "weer" hier
    # net het hoofdonderwerp is. Elke module met zo'n dubbelzinnig
    # woord hoort hier een eigen regel bij te krijgen. Bewust een losse
    # woordenlijst i.p.v. de echte detect_*()-functies aanroepen: die
    # publiceren meteen een event op de EventBus, wat hier ongewenst is
    # (dit is enkel een test, geen echte routing-stap).
    _EIGEN_ONDERWERP_WOORDEN = {"weer", "weerbericht", "temperatuur"}

    def _heeft_eigen_onderwerp(self, woorden):
        """
        True als de zin (los van verwijswoorden/tijdsbijwoorden) een
        woord bevat dat zelf al een volledig onderwerp aanduidt, zoals
        "weer" in "wat is het weer". Zo'n zin is per definitie GEEN
        kale verwijzing, ongeacht wat er verder nog in de zin staat.
        """
        return any(w in self._EIGEN_ONDERWERP_WOORDEN for w in woorden)

    def _is_kale_verwijzing(self, text):
        """
        True als 'text' een verwijswoord bevat ZONDER eigen
        zelfstandig naamwoord -- d.w.z. na het strippen van het
        verwijswoord en de vaste tijdsbijwoorden blijven enkel nog
        functiewoorden over (of niets).

        Bewust GEEN NLP/coreference-model: een vaste woordenlijst +
        dictionary-lookup, volledig uitlegbaar/auditeerbaar. Zie
        taal_en_redeneerlimieten_roadmap.md voor de volledige
        onderbouwing.
        """
        t = text.lower().strip().rstrip("?.!")
        woorden = t.split()
        if not woorden:
            return False

        heeft_verwijswoord = any(w in self._VERWIJSWOORDEN for w in woorden)
        if not heeft_verwijswoord:
            return False

        # Bug #33: een zin met een eigen, herkenbaar onderwerp (bv.
        # "weer") is nooit een kale verwijzing, ook al zijn alle
        # OVERIGE woorden functiewoorden. Moet VOOR de generieke
        # functiewoorden-lus gecontroleerd worden.
        if self._heeft_eigen_onderwerp(woorden):
            return False

        for w in woorden:
            if w in self._VERWIJSWOORDEN:
                continue
            if w in self._VERWIJZING_TIJDSBIJWOORDEN:
                continue
            if w in self._REFERENTIE_FUNCTIEWOORDEN:
                continue
            # Onbekend woord dat geen verwijswoord/functiewoord is ->
            # vermoedelijk een eigen zelfstandig naamwoord, dus GEEN
            # kale verwijzing.
            return False

        return True

    def _normaliseer_omhulsel(self, text):
        """
        Punt 62a. Roept core/language_normalizer.py aan. Geeft de herschreven
        zin terug, of de tekst ONGEWIJZIGD als er niets te herschrijven is,
        als de module ontbreekt, of bij een fout (de routing mag hier nooit
        op stuk gaan).
        """
        if _normaliseer_vraag is None:
            return text
        try:
            nieuw, regel = _normaliseer_vraag(text)
        except Exception as e:
            dbg(f"{C_RED}taalnormalisatie fout: {e}{C_RESET}")
            return text
        if regel and nieuw != text:
            dbg(f"{C_YELLOW}→ genormaliseerd ({regel}): '{text}' → '{nieuw}'{C_RESET}")
            self.event_bus.publish("language_normalized", {
                "origineel": text, "genormaliseerd": nieuw, "regel": regel,
            })
            return nieuw
        return text

    def _vervolgvraag_zonder_onderwerp(self, text):
        """Een verwijzing ("waardoor ontstaat dat") zonder onthouden vraag: eerlijk terugvragen."""
        self.event_bus.publish("chat_response", {
            "text": "Waar heb je het over? Ik weet niet op welk woord dit slaat, "
                    "stel de vraag nog eens met het woord erin."
        })
        return None

    def _is_concept(self, woord):
        """Punt 76: is 'woord' een bekend concept? Voor vervolgzinnen als "is dat fruit"."""
        try:
            return bool(self.semantic and self.semantic.store.has_concept(woord))
        except Exception:
            return False

    def _verwerk_en_dan(self, text):
        """Punt 77: "en dan?" / "en wat dan" na een gevolgvraag. Geeft True als de zin hier
        is afgehandeld. Is er geen onthouden gevolgen-antwoord, dan blijft de zin ongemoeid."""
        if _context_resolver is None or not hasattr(_context_resolver, "is_en_dan"):
            return False
        last_ctx = self.event_bus.modules.get("last_context")
        if last_ctx is None or not hasattr(last_ctx, "get_gevolgen"):
            return False
        try:
            if not _context_resolver.is_en_dan(text):
                return False
            ctx = last_ctx.get_gevolgen()
            if not ctx:
                return False
            bron = ctx[0]
            dbg(f"{C_YELLOW}→ en dan (gevolgen verder): '{text}' → gevolgen van '{bron}'{C_RESET}")
            self.event_bus.publish("context_resolved", {
                "origineel": text, "opgelost": f"wat volgt er verder bij {bron}", "regel": "en_dan_gevolg"
            })
            last_ctx.ververs_timestamp()
            self.event_bus.publish("intent_effects", {"word": bron, "vervolg": True})
            return True
        except Exception as e:
            dbg(f"{C_RED}en dan fout: {e}{C_RESET}")
            return False

    def _verwerk_vervolgvraag(self, text):
        if _context_resolver is None:
            return text
        last_ctx = self.event_bus.modules.get("last_context")
        if last_ctx is None or not hasattr(last_ctx, "get_vraag"):
            return text
        try:
            vraag = last_ctx.get_vraag()
            if vraag:
                opgelost = _context_resolver.los_op(text, *vraag, is_concept=self._is_concept)
                if opgelost:
                    nieuw, regel = opgelost
                    dbg(f"{C_YELLOW}→ vervolgvraag ({regel}): '{text}' → '{nieuw}'{C_RESET}")
                    self.event_bus.publish("context_resolved", {"origineel": text, "opgelost": nieuw, "regel": regel})
                    text = nieuw
                elif _context_resolver.is_verwijzing_zonder_onderwerp(text):
                    return self._vervolgvraag_zonder_onderwerp(text)
            elif _context_resolver.is_verwijzing_zonder_onderwerp(text):
                # Punt 74: "wat is een ander woord voor" zonder eerdere vraag mag niet
                # als onderwerp "ander woord voor" naar Wikipedia.
                return self._vervolgvraag_zonder_onderwerp(text)
            herkend = _context_resolver.herken_vraag(text)
            if herkend:
                last_ctx.set_vraag(*herkend)
        except Exception as e:
            dbg(f"{C_RED}vervolgvraag fout: {e}{C_RESET}")
        return text
        
    def _verwerk_referentie(self, text):
        """
        Referentie-resolutie (idee 1). Wordt vroeg in route()
        aangeroepen, vóór de normale patroonmatching.

        - Geen kale verwijzing -> geeft de tekst ONGEWIJZIGD terug,
          rest van route() gaat gewoon verder (dit is de meeste
          gevallen, dus bewust een goedkope check als eerste stap).
        - Kale verwijzing + last_context heeft een geldig concept ->
          herschrijft de tekst (verwijswoord vervangen door het
          concept), ververst enkel de timestamp (GEEN nieuwe inhoud,
          zie last_context.py), en geeft de HERSCHREVEN tekst terug
          zodat de rest van route() daarmee verder werkt.
        - Kale verwijzing + last_context leeg/verlopen -> Nova kan de
          verwijzing niet oplossen. Stelt een tegenvraag ("Waar heb je
          het over?"), onthoudt de oorspronkelijke zin in
          self._pending_referentie_vraag, en geeft None terug -- de
          aanroeper (route()) moet dan META de normale routing
          overslaan (er is al een chat_response gepubliceerd).

        Let op: de ORIGINELE tekst blijft altijd getoond in dbg()/
        raw_user_message (die publicatie gebeurt al vóór deze stap in
        route()) -- enkel de routing zelf werkt met de herschreven
        versie, zodat het debug-logboek nooit afwijkt van wat Kevin
        letterlijk typte.
        """
        if not self._is_kale_verwijzing(text):
            return text

        last_ctx = self.event_bus.modules.get("last_context")
        concept = last_ctx.get_concept() if last_ctx is not None else None

        if concept is None:
            # Niet oplosbaar -- Nova vraagt actief door, zelfde
            # eigen-pending-state-patroon als
            # verwerk_preference_woord_antwoord()/
            # verwerk_memory_query_woord_antwoord().
            self._pending_referentie_vraag = {"oorspronkelijke_tekst": text}
            self.event_bus.publish("chat_response", {
                "text": "Waar heb je het over?"
            })
            return None

        herschreven = self._herschrijf_met_concept(text, concept)
        dbg(f"{C_YELLOW}→ referentie opgelost: '{text}' → '{herschreven}'{C_RESET}")
        last_ctx.ververs_timestamp()
        return herschreven

    def _herschrijf_met_concept(self, text, concept):
        """
        Vervangt het EERSTE gevonden verwijswoord in 'text' door
        'concept', met behoud van de rest van de zin (incl.
        hoofdletters/leestekens van de rest). Puur woord-voor-woord
        vervanging, geen grammaticale aanpassing (bv. lidwoord) --
        bewust simpel gehouden, zie roadmap voor de erkende beperking
        dat complexere gevallen hier buiten vallen.
        """
        woorden = text.split()
        for i, w in enumerate(woorden):
            kaal = w.lower().strip("?.!")
            if kaal in self._VERWIJSWOORDEN:
                woorden[i] = concept
                break
        return " ".join(woorden)

    def verwerk_referentie_antwoord(self, tekst: str) -> bool:
        """
        Checkt of er een openstaande "waar heb je het over?"-vraag is
        (zie _verwerk_referentie() hierboven), en verwerkt 'tekst' dan
        als het antwoord: herbouwt de ORSPRONKELIJKE zin met het
        verwijswoord vervangen door Kevins antwoord, en stuurt die
        herbouwde zin gewoon opnieuw door route() -- zelfde
        hergebruik-principe als de geslaagde-referentie-resolutie
        hierboven: geen enkele bestaande detect_-logica hoeft
        gedupliceerd te worden.

        Geeft True terug als dit bericht zo verwerkt is (aanroeper
        moet stoppen met verdere routing), False als er niets open
        stond.

        Moet door route() gecontroleerd worden vóór de generieke
        fallback -- zelfde voorrangsprincipe als
        verwerk_preference_woord_antwoord()/
        verwerk_memory_query_woord_antwoord().
        """
        if not self._pending_referentie_vraag:
            return False

        # Een commando ("/reboot") is nooit het antwoord op "Waar heb je het over?": de open
        # vraag vervalt en het commando loopt gewoon door de routing.
        if tekst.strip().startswith("/"):
            self._pending_referentie_vraag = None
            return False

        oorspronkelijke_tekst = self._pending_referentie_vraag["oorspronkelijke_tekst"]
        self._pending_referentie_vraag = None

        antwoord = tekst.strip().rstrip(".,!?;:")
        if not antwoord:
            self.event_bus.publish("chat_response", {
                "text": "Dat heb ik niet goed verstaan, laten we het hier maar bij laten."
            })
            return True

        herbouwde_zin = self._herschrijf_met_concept(oorspronkelijke_tekst, antwoord)
        dbg(f"{C_YELLOW}→ referentie-vraag beantwoord: '{oorspronkelijke_tekst}' → '{herbouwde_zin}'{C_RESET}")

        # Meteen vastleggen als nieuw, expliciet onderwerp (veiligheids
        # klep) -- Kevin heeft het woord immers net zelf genoemd.
        last_ctx = self.event_bus.modules.get("last_context")
        if last_ctx is not None:
            last_ctx.set_concept(antwoord)

        self.route({"text": herbouwde_zin})
        return True

    # ---------------------------------------------------------
    # Fallback
    # ---------------------------------------------------------
    def fallback(self, text):
        dbg(f"{C_RED}→ fallback{C_RESET}")
        self.event_bus.publish("intent_fallback", {"text": text})

    # ---------------------------------------------------------
    # MAIN ROUTER
    # ---------------------------------------------------------
    def route(self, data, event_type=None):
        # Punt 68a (5 november 2026): een lege invoer (alleen Enter, of enkel
        # spaties) wordt genegeerd. Voorheen ging die naar de fallback en gaf
        # Nova toch een antwoord ("Nog lang?"). Ook een open pending-vraag
        # blijft dan gewoon open staan.
        if not str((data or {}).get("text") or "").strip():
            return

        # Hypothetisch redeneren (idee 4): tijdelijke aannames zijn enkel
        # zichtbaar zolang DIT bericht verwerkt wordt. betreed_beurt()/
        # verlaat_beurt() markeren begin en einde (en sturen na afloop
        # eventueel een "let op"-melding).
        # Idem voor case_herinnering.py (idee 3): die geeft na afloop,
        # indien van toepassing, een "je vroeg dit eerder"-regel.
        beurt_modules = [
            m for m in (self.event_bus.modules.get("hypothese"),
                        self.event_bus.modules.get("case_herinnering"))
            if m is not None
        ]
        for m in beurt_modules:
            m.betreed_beurt()
        try:
            return self._route_intern(data, event_type)
        finally:
            for m in beurt_modules:
                try:
                    m.verlaat_beurt()
                except Exception as e:
                    dbg(f"{C_RED}beurt-module fout: {e}{C_RESET}")

    def _route_intern(self, data, event_type=None):
        """Verdeler: probeert de stappen hieronder in vaste volgorde. De
        eerste stap die het bericht afhandelt wint; daarna wordt er niets
        meer gecontroleerd. Elke _route_*-stap geeft True terug als het
        bericht is afgehandeld."""
        text = self._route_voorbewerking(data)

        if self._route_pending(text):
            return
        if self._route_commando(text):
            return

        # Maandstonden/cyclus van Fleur (modules/time/cyclus.py). Bewust VOOR
        # _route_herschrijf: voornaamwoorden als "ze" mogen niet door de
        # context-resolver in iets anders veranderd worden, en zinnen als
        # "wanneer is ze weer ongesteld" mogen niet door de datum- of
        # kennisstappen opgevangen worden.
        if self.detect_cyclus(text):
            return

        text = self._route_herschrijf(text)
        if text is None:
            return

        for stap in (self._route_detectors, self._route_tabel_deel1,
                     self._route_kennisvragen, self._route_tabel_deel2):
            if stap(text):
                return

        self._route_afronding(text)

    def _route_voorbewerking(self, data):
        text = data.get("text", "").strip()
        superscripts = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁻", "0123456789-")
        text = text.translate(superscripts)
        text = text.replace("×", "*")
        dbg(f"{C_YELLOW}Ontvangen: '{text}'{C_RESET}")

        # Layer 6, Fase 6 (Adaptive Learning, 17 juli 2026): elk ruw
        # bericht van Kevin publiceren als apart, algemeen event, VOOR
        # de eigenlijke intent-routing begint. Nodig omdat er tot nu
        # toe geen centraal "elk bericht"-event bestond — enkel
        # intent_fallback bevatte de ruwe tekst, en dat mist elk
        # bericht dat WEL een herkende intent triggert (bv. "dank je
        # Nova" zou als greeting/fallback gerouteerd worden, maar
        # microlearning.py moet ALLE berichten kunnen zien om
        # frustratie/waardering/interesse/kilte te herkennen, niet
        # enkel de onherkende). Puur een extra publicatie, verandert
        # niets aan de bestaande routing hieronder.
        if text:
            self.event_bus.publish("raw_user_message", {"text": text})
        return text

    # ---------------------------------------------------------
    # Stap 1: openstaande vragen en vervolgantwoorden (-1 t/m -1B)
    # ---------------------------------------------------------
    def _route_pending(self, text):
        # -1 Pending question (nieuw) -- MOET voor ALLES anders
        # gecontroleerd worden, zelfs voor reboot: als Nova net een
        # vraag stelde en Kevin antwoordt "ja", mag dat nooit als een
        # gewoon, los bericht door de rest van de routing lopen.
        if self._verwerk_pending_antwoord(text):
            return True

        # -1A Contextuele oplos-suggestie na "leg uit X" (nova_state.md
        # punt 24, 5 aug 2026) -- MOET na de generieke pending-check
        # hierboven (die vangt het ANTWOORD op de vraag die deze check
        # zelf stelt af, via _on_uitleg_oplossen_answered()), maar VOOR
        # alle andere routing: een bewerking die net na "leg uit X"
        # komt, mag niet ook nog als een losse, gewone math-expressie
        # door detect_math() verwerkt worden (dat zou een dubbel
        # antwoord geven).
        if self._check_uitleg_vervolg_bewerking(text):
            return True

        # -1C Pending Wikipedia-disambiguatie-keuze (31 juli 2026, Bug
        # #8-vervolg) -- zelfde voorrang-redenering als hierboven en als
        # de sense-voorkeur-check: als Nova net een genummerde
        # Wikipedia-keuzevraag stelde ("1. Mercurius (planeet) / 2. ..."),
        # mag dat nummer nooit doorlopen naar de bestaande, generieke
        # "text.isdigit()"-sense-choice-afhandeling verderop in deze
        # functie (die is bedoeld voor concepts.json-sense-keuzes, niet
        # voor Wikipedia-disambiguatie) -- vandaar VÓÓR die check.
        wiki_teacher = self.event_bus.modules.get("wikipedia_teacher")
        if wiki_teacher is not None and wiki_teacher.verwerk_wiki_keuze(text):
            return True

        # -1C3 Aanbod "wil je de voorstellen uit de inleiding zien?" (Semantic
        # Fase 11.3) -- na een geslaagde "wiki X". Alleen een "ja" wordt hier
        # afgevangen; elk ander bericht laat het aanbod vervallen en loopt
        # gewoon door de routing (daarom bewust geen pending_question).
        if wiki_teacher is not None and wiki_teacher.verwerk_voorstel_antwoord(text):
            return True

        # -1C2 On This Day-vervolgvraag (Onderdeel 5, 26 september
        # 2026) -- zelfde voorrang-redenering als -1C hierboven: als
        # Nova net een genummerde lijst historische feiten toonde, mag
        # een nummer ("2"), "meer" of een "ja" op "wil je de pagina
        # openen?" nooit door een andere intent opgevangen worden (een
        # losse "2" zou anders bv. als sense-keuze of math gezien
        # worden). Na -1C, zodat een openstaande Wikipedia-
        # disambiguatievraag altijd voorrang houdt. Geeft zelf False
        # terug (en laat haar lijst vervallen) zodra Kevin over iets
        # anders begint -- dan loopt de routing hieronder gewoon door.
        # Bewust GEEN _emit_topic() hier, net als bij -1C: dit is een
        # vervolg op een vraag die al als "on_this_day" geteld werd.
        on_this_day = self.event_bus.modules.get("on_this_day")
        if on_this_day is not None and on_this_day.verwerk_vervolg(text):
            return True

        # -1D Pending "wat weet je over X"-vervolgantwoord (1 augustus
        # 2026, nieuwe module concept_overview.py) -- zelfde voorrang-
        # redenering als -1C hierboven: als Nova net het korte overzicht
        # toonde en vroeg "typ 'ja' of een nummer", mag dat antwoord
        # nooit door de generieke sense-choice-check hieronder opgevangen
        # worden.
        concept_overview = self.event_bus.modules.get("concept_overview")
        if concept_overview is not None and concept_overview.verwerk_overview_antwoord(text):
            return True

        # -1E Pending preference-woord-vervolgantwoord (4 augustus
        # 2026) -- zelfde voorrang-redenering als -1D hierboven: als
        # Nova net vroeg "over welk woord gaat dat?" (na een bevestigde
        # classifier-gok op preference, zie _actie_preference_classifier),
        # mag dat antwoord nooit door een andere, generieke intent
        # opgevangen worden. Eigen methode op IntentRouter zelf, geen
        # aparte module dus geen modules.get() nodig.
        if self.verwerk_preference_woord_antwoord(text):
            return True

        # -1F.5 Pending memory_query-woord-vervolgantwoord (6 augustus
        # 2026) -- zelfde voorrang-redenering als -1E hierboven: als
        # Nova net vroeg "over welk onderwerp wil je dat weten?" (na
        # een bevestigde classifier-gok op memory_query, zie
        # _actie_memory_query_classifier), mag dat antwoord nooit door
        # een andere, generieke intent opgevangen worden.
        if self.verwerk_memory_query_woord_antwoord(text):
            return True

        # -1F Pending sense-reactivatie (Bug #32-fix, 8 augustus 2026)
        # -- als Kevin net gevraagd is of hij een eerder AFGEWEZEN
        # (rejected) sense écht opnieuw wil bevestigen (zie semantic.py,
        # SemanticConceptsModule.pending_reactivation), moet dat "ja"/
        # "nee"-antwoord hier afgevangen worden, VOORDAT het generieke
        # "text in ('ja', 'nee')"-confirm-blok verderop in deze functie
        # (voor semantic.py's pending_relation) de kans krijgt. Zonder
        # deze vroege, specifieke check zou een reactivatie-vraag altijd
        # genegeerd worden zodra er toevallig ook een gewone relatie-
        # bevestiging openstond -- dezelfde voorrang-redenering als bij
        # -1C/-1D/-1E hierboven.
        if self.semantic and self.semantic.pending_reactivation:
            self.semantic.handle_reactivation_confirm(text)
            return True

        # -1F2 Pending betekenis-keuze bij een meerduidig woord (30 oktober
        # 2026) -- zelfde voorrang-redenering als -1F hierboven: een "2" als
        # antwoord op "welke betekenis bedoel je?" mag nooit door de
        # generieke sense-choice-check (text.isdigit()) verderop opgevangen
        # worden. Geeft handle_definitie_keuze() False terug (Kevin begon
        # over iets anders), dan vervalt de vraag en loopt de routing gewoon door.
        if self.semantic:
            pending_keuze = getattr(self.semantic, "pending_definitie_keuze", None)
            if isinstance(pending_keuze, dict) and self.semantic.handle_definitie_keuze(text):
                return True

        # -1G Pending referentie-vraag (Taal & Redeneerlimieten, idee
        # 1+2, zie taal_en_redeneerlimieten_roadmap.md) -- als Nova net
        # "Waar heb je het over?" vroeg omdat een verwijzing niet
        # oplosbaar was, mag dat antwoord nooit door een andere,
        # generieke intent opgevangen worden. Zelfde voorrang-
        # redenering als -1D/-1E hierboven.
        if self.verwerk_referentie_antwoord(text):
            return True

        # -1B Pending sense-voorkeur (Bug #10-fix, stap 7) -- zelfde
        # voorrang-redenering als hierboven: als Kevin net gevraagd is
        # een nummer te kiezen na "onthoud sense <woord>", mag dat
        # nummer nooit als een los, nieuw bericht door de rest van de
        # routing lopen (bv. per ongeluk als math-expressie "2"
        # herkend worden).
        if self._verwerk_pending_sense_voorkeur(text):
            return True
        return False

    # ---------------------------------------------------------
    # Stap 2: expliciete commando's (0 t/m 2D)
    # ---------------------------------------------------------
    def _pijl_voor_commando(self, text):
        """Toont de blauwe pijl VOOR het commando draait, zodat hij tussen
        "Ontvangen" en Nova's antwoord staat (net als bij tijd en weer).
        De voorwaarden spiegelen die van handle_teach/-example/-weerleg/
        -sense_voorkeur/-preference, zodat de pijl alleen komt als dat
        commando de zin ook echt afhandelt."""
        tl = text.strip().lower()
        if text.startswith("teach ") and len(text.split(maxsplit=2)) == 3:
            label = "teach"
        elif text.startswith("example "):
            label = "voorbeeldzin (example)"
        elif tl.startswith(("weerleg:", "weerleg ", "verwijder definitief:", "verwijder definitief ")):
            label = "weerleg"
        elif tl.startswith(("onthoud sense ", "onthoud betekenis ")):
            label = "sense-voorkeur"
        elif tl.startswith(("onthoud:", "onthoud ", "vergeet:", "vergeet ",
                            "wis definitief:", "wis definitief ")):
            label = "preference (onthoud/vergeet)"
        else:
            return
        dbg(f"{C_BLUE}→ {label}{C_RESET}")

    def _route_commando(self, text):
        # 0 Reboot (altijd als allereerste gecontroleerd, voorrang op alles)
        if self.detect_reboot(text):
            return True

        # 0B Foutenlogboek (25 oktober 2026) -- "laatste fouten". Strikte,
        # korte zinnen, dus vroeg in de keten veilig.
        if self.detect_handler_fouten(text):
            return True

        self._pijl_voor_commando(text)

        # 1 Teach
        if self.handle_teach(text):
            return True

        # 1B Example
        if self.handle_example(text):
            return True

        # 1C Weerleg (punt 1, verwijderpad concepts.json, 6 augustus
        # 2026) -- MOET voor handle_preference() gecontroleerd worden
        # uit voorzorg (geen prefix-overlap met 'onthoud:'/'vergeet:',
        # maar zelfde volgorde-principe: expliciete kennis-commando's
        # gaan voor de generieke fallback-routing).
        if self.handle_weerleg(text):
            return True

        # 2A Sense-voorkeur commando (Bug #10-fix, stap 7) -- MOET voor
        # handle_preference() gecontroleerd worden: "onthoud sense X"
        # begint met "onthoud " en zou anders door
        # _ontleed_voorkeur_zin() als een onherkend voorkeur-patroon
        # worden afgevangen (met een verwarrende foutmelding), nog
        # vóór dit commando de kans krijgt.
        if self.handle_sense_voorkeur(text):
            return True

        # 2B Preferences (Fase 2: expliciet 'onthoud:'/'vergeet:'-commando)
        if self.handle_preference(text):
            return True

        # 2C Help (5 aug 2026) -- verhuisd uit de generieke intent-
        # tabel naar hier, ZELFDE reden en patroon als de definition-
        # check verderop (stap 8): detect_help() zelf bewaart het
        # gevraagde topic (self._laatste_help_topic), en route() bouwt
        # daarmee een dynamische Layer 2-topic-naam ("help_math" i.p.v.
        # enkel het generieke "help"), zodat Layer 2 per help-
        # onderwerp apart kan tellen. Kaal "help" (geen topic) blijft
        # gewoon het generieke "help".
        if self.detect_help(text):
            topic = getattr(self, "_laatste_help_topic", None)
            self._emit_topic(f"help_{topic}" if topic else "help", bron="detect")
            return True

        # 2D Uitleg (5 aug 2026) -- zelfde reden/patroon als 2C
        # hierboven: detect_uitleg() bewaart de CANONIEKE functienaam
        # (self._laatste_uitleg_naam) zodat Layer 2 per uitgelegde
        # functie apart telt ("uitleg_newton", "uitleg_dijkstra", ...),
        # ongeacht welke alias Kevin typte. MOET hier staan, vóór de
        # tabel-lus hieronder (stap 3 t/m 7): "leg uit kracht"/"wat is
        # dijkstra" mag nooit als math-expressie opgepikt worden, en
        # "wat is"/"hoe werkt" moeten hier eerst een kans krijgen vóór
        # conversie/math verderop in de tabel.
        if self.detect_uitleg(text):
            naam = getattr(self, "_laatste_uitleg_naam", None)
            self._emit_topic(f"uitleg_{naam}" if naam else "uitleg", bron="detect")
            return True
        return False

    # ---------------------------------------------------------
    # Stap 3: de tekst herschrijven (2E t/m 2E1). Geeft de (eventueel
    # herschreven) tekst terug, of None als de routing hier stopt.
    # ---------------------------------------------------------
    def _route_herschrijf(self, text):
        # 2E Referentie-resolutie (Taal & Redeneerlimieten, idee 1+2)
        # -- MOET hier staan: na alle bovenstaande pending-checks (een
        # openstaande vraag heeft altijd voorrang), maar VOOR de
        # normale intent-tabel hieronder, zodat een kale verwijzing
        # ("wat is dat?") herschreven wordt VOOR detect_definition()
        # etc. de zin te zien krijgen. _verwerk_referentie() geeft de
        # tekst ongewijzigd terug als er geen kale verwijzing is (de
        # meeste gevallen) -- enkel bij een ECHTE, niet-oplosbare
        # verwijzing geeft het None terug (Nova heeft dan al zelf een
        # tegenvraag gepubliceerd, route() moet meteen stoppen).
        # 2E0 Taalnormalisatie (punt 62a, 4 november 2026) -- VOOR de
        # referentie-resolutie: "kun je me vertellen wat dat is" wordt eerst
        # "wat is dat", daarna lost 2E het verwijswoord op. De originele
        # tekst is al als raw_user_message gepubliceerd; enkel de routing
        # werkt met de herschreven zin.
        text = self._normaliseer_omhulsel(text)

        text = self._verwerk_referentie(text)
        if text is None:
            return None

        # 2E1a "En dan?" na een gevolgvraag (punt 77, 6 november 2026): Nova noemt de
        # gevolgen die ze nog niet noemde, of zegt eerlijk dat er niets meer is. MOET vóór
        # 2E1: anders leest de vervolgvraag-regel "en daarna" als onderwerp en "en wat
        # gebeurt er daarna" als dezelfde gevolgvraag opnieuw.
        if self._verwerk_en_dan(text):
            return None

        # 2E1 Vervolgvraag op de laatste kennisvraag (punt 62d, 4 november 2026):
        # "en een kat?" na "wat is een hond" wordt "wat is een kat". Past de zin in
        # geen vaste vorm, of is er geen onthouden vraag, dan blijft ze ongewijzigd.
        return self._verwerk_vervolgvraag(text)

    # ---------------------------------------------------------
    # Stap 4: de vroege detectors die voor de intent-tabel moeten (2E2 t/m 2K)
    # ---------------------------------------------------------
    def _route_detectors(self, text):
        # 2E2 Hypothetisch redeneren (idee 4) -- na referentie, vóór de
        # kennisvragen, zodat "stel dat ..." niet als gewone zin wordt gelezen.
        if self.detect_hypothese(text):
            return True

        # 2E3 Terugblikken (case-based, idee 3) -- "heb ik dit al eens
        # gevraagd", "wanneer vroeg ik dat laatst", aan/uit-commando.
        if self.detect_case_herinnering(text):
            return True

        # 2E4 Woordkandidaten (punt 83) -- "nieuwe woorden", "neem woord 2 over".
        if self.detect_woord_kandidaten(text):
            return True

        # 2E5 Is_a-voorstellen uit definities (punt 91) -- "definities lezen".
        if self.detect_definitie_voorstellen(text):
            return True

        # 2F Causale check (Semantic Fase 8.2, 11 oktober 2026) -- MOET
        # vóór de intent-tabel hieronder staan, zie de uitleg bij
        # detect_causes_check(). Emit zelf al zijn eigen topic.
        if self.detect_causes_check(text):
            return True

        # 2F2 Doelvraag (punt 72c) -- "wordt boek gebruikt om te lezen" (door de normalizer
        # gemaakt van "is een boek iets om te lezen").
        if self.detect_doel_check(text):
            return True

        # 2G Temporal Semantics (Fase 9.1) -- ook vóór de intent-tabel:
        # "wanneer ontstond python" mag niet door detect_holiday/
        # detect_calendar opgevangen worden, en "python bestaat sinds
        # 1991" niet door semantic._detect_relation() (stap 9).
        if self.detect_temporal(text):
            return True

        # 2H Zekerheidsvraag (Fase 10.1) -- "hoe zeker ben je dat ..."
        if (self.detect_uncertainty(text) or self.detect_uncertainty_lijst(text)
                or self.detect_uncertainty_keuze(text)):
            return True

        # 2I Kennis uit Wikipedia voorstellen (Semantic Fase 11.2) --
        # "extraheer fiets" / "neem 2 over" / "laat 2 vallen". Voor de
        # intent-tabel, zodat "neem ... over" niet door een andere intent
        # opgevangen wordt.
        if self.detect_kennis_extractie(text) or self.detect_kennis_keuze(text):
            return True

        # 2J Gelijkenis-voorstellen via embeddings (Semantic Fase 12, stap 2)
        # -- "zoek gelijkenissen voor fiets" / "koppel 2" / "negeer 2".
        if (self.detect_gelijkenis_zoek(text) or self.detect_gelijkenis_overloop(text)
                or self.detect_gelijkenis_keuze(text)
                or self.detect_gelijkenis_ongedaan(text)):
            return True

        # 2K Kennisgraaf (Semantic Fase 13.3) -- "toon graaf van fiets" /
        # "hoe zijn fiets en auto verbonden" / "graaf statistieken". MOET
        # vóór de intent-tabel en vóór stap 9 staan: "hoe zijn X en Y
        # verbonden" bevat " zijn ", en semantic._detect_relation() zou dat
        # als een is_a-uitspraak lezen (zelfde probleem als bij 7B).
        return bool(self.detect_graaf(text))

    # ---------------------------------------------------------
    # Stap 5: de eerste intent-tabel (3 t/m 7)
    # ---------------------------------------------------------
    def _route_tabel_deel1(self, text):
        # 3 t/m 7 -- via de intent-tabel (zie _build_intent_tabel_deel1()).
        # Zelfde volgorde, zelfde detect_*()-functies als voorheen --
        # enkel de manier waarop ze doorlopen worden is veranderd.
        for topic_naam, detect_functie in self._intent_tabel_deel1:
            if detect_functie(text):
                # 29 juli 2026: als de detect_*()-methode zelf al een
                # specifieker topic emit heeft (zie _topic_al_ge_emit
                # -uitleg in __init__), dan NIET nogmaals het generieke
                # topic_naam uit de tabel emitten -- anders zou
                # bv. een chess_evaluation-vraag dubbel (en onder het
                # verkeerde label "chess") meetellen voor Fase 6's
                # Layer 0-koppeling.
                if self._topic_al_ge_emit:
                    self._topic_al_ge_emit = False
                    return True
                # Fase 6: expliciet bron="detect" -- dit is een
                # betrouwbare match van een bestaande detect_*(),
                # geschikt als toekomstig trainingsvoorbeeld.
                self._emit_topic(topic_naam, bron="detect")
                return True
        return False

    # ---------------------------------------------------------
    # Stap 6: kennisvragen (7B, 8 en 9)
    # ---------------------------------------------------------
    def _route_kennisvragen(self, text):
        # 7B Multi-hop: onderdelen met een eigenschap (idee #4 uit
        # reasoning_engine_ideeen_roadmap.md) -- MOET hier, VOOR stap 9
        # (semantic._detect_relation()) staan: die herkent het woord
        # " zijn " (met spaties) al als een is_a-uitspraak, en zou
        # "welke onderdelen van keuken zijn scherp" dus verkeerd
        # opvangen als "'welke onderdelen van keuken' is een soort van
        # 'scherp'" -- live ontdekt 8 augustus 2026. Zelfde
        # voorrang-probleem als bij de "wat is"-prefix/compare_concepts
        # eerder (zie detect_definition()), maar dit keer kan de fix
        # niet BINNEN een bestaande detect_-functie, want het
        # conflicterende patroon zit in een andere module
        # (semantic.py's RelationParser), niet in intent_router.py
        # zelf. Vandaar hier als eigen, vroege stap, zelfde patroon als
        # stap 2C/2D (detect_help/detect_uitleg) hierboven.
        if self.detect_memory_query(text):
            self._emit_topic("memory_query", bron="detect")
            return True

        if self.detect_parts_with_property(text):
            self._emit_topic("parts_with_property", bron="detect")
            return True

        # 8 Definition
        if self.detect_definition(text):
            self._route_definitie_topic()
            return True

        # 9 Relation-flow (eerst! anders pikt relation-check het op
        # dat via de tabel hieronder loopt) -- geen _emit_topic hier,
        # geen vaste topic-vorm, dus past niet in de tabel.
        return bool(self.semantic and self.semantic._detect_relation(text))

    def _route_definitie_topic(self):
        """Het Layer 2-topic na een herkende definitievraag."""
        # Bugfix (1 augustus 2026): detect_definition() dekt sinds
        # bug #27 ook de "andere betekenissen"- en "concept
        # overview"-vragen, die nu ZELF al hun eigen, specifiekere
        # topic emitten (zie de _topic_al_ge_emit-vlag daar, zelfde
        # patroon als detect_chess()'s chess_evaluation-tak). Zonder
        # deze check zou zo'n bericht DUBBEL meetellen: eenmaal
        # correct onder zijn eigen topic, en eenmaal hier onder het
        # verkeerde, misleidende "definitie_<woord>" (het topic van
        # de VORIGE, gewone definitievraag, want deze takken laten
        # _laatste_definitie_woord ongewijzigd).
        if self._topic_al_ge_emit:
            self._topic_al_ge_emit = False
            return

        # Per-woord-timing: gebruik het specifieke woord als het
        # beschikbaar is (gezet in detect_definition() hierboven),
        # met het oude, generieke "definitie" als veilige terugval
        # -- zo kan dit nooit stil breken als _laatste_definitie_woord
        # om een onverwachte reden leeg zou zijn.
        woord = getattr(self, "_laatste_definitie_woord", None)
        # Taal & Redeneerlimieten (idee 1+2): dit is de belangrijkste,
        # meest voorkomende plek waar Kevin een concept expliciet
        # noemt ("wat is python") -- vult last_context zodat een
        # latere kale verwijzing ("en wat kan je ermee?", "wat is
        # dat?") hierop kan terugvallen.
        self._emit_topic(f"definitie_{woord}" if woord else "definitie", concept=woord)

    # ---------------------------------------------------------
    # Stap 7: de tweede intent-tabel (10 t/m 10d)
    # ---------------------------------------------------------
    def _route_tabel_deel2(self, text):
        # 10 t/m 10d -- via de intent-tabel (zie
        # _build_intent_tabel_deel2()). Zelfde volgorde als voorheen.
        for topic_naam, detect_functie in self._intent_tabel_deel2:
            if detect_functie(text):
                # 29 juli 2026: zelfde vlag-check als bij
                # _intent_tabel_deel1 hierboven (zie die commentaar
                # voor de volledige uitleg).
                if self._topic_al_ge_emit:
                    self._topic_al_ge_emit = False
                    self._laatste_concept_kandidaat = None
                    return True
                # Taal & Redeneerlimieten (idee 1+2): geeft het concept
                # door dat de detect_*()-methode hierboven eventueel op
                # self._laatste_concept_kandidaat zette (relation_check,
                # part_of_check, subtypes_query, parts_query,
                # related_to_check, compare_concepts, bridge_query) --
                # None bij de overige (trending_query, activity,
                # preference_query, preference), wat _emit_topic() al
                # correct als "geen concept" afhandelt. ALTIJD resetten
                # na gebruik, zelfde reden als _topic_al_ge_emit: nooit
                # laten "aanblijven" voor een volgend, ongerelateerd
                # bericht.
                concept = self._laatste_concept_kandidaat
                self._laatste_concept_kandidaat = None
                # Fase 6: expliciet bron="detect", zelfde reden als
                # bij _intent_tabel_deel1 hierboven.
                self._emit_topic(topic_naam, bron="detect", concept=concept)
                return True
        return False

    # ---------------------------------------------------------
    # Stap 8: wat overblijft (sense-keuze, ja/nee, classifier, fallback)
    # ---------------------------------------------------------
    def _route_afronding(self, text):
        # Sense-choice (antwoord met nummer)
        if text.isdigit():
            if self.semantic:
                self.semantic.handle_sense_choice(text)
            return

        # Confirm-flow voor semantic. LET OP: als er een pending
        # question open stond, is dit bericht al hierboven (stap -1)
        # afgehandeld en heeft return al plaatsgevonden -- deze regel
        # wordt dus enkel bereikt als er GEEN pending question actief
        # was, bv. een "ja"/"nee" als antwoord op een semantic-vraag
        # ("bedoel je zin A of B?").
        if text in ("ja", "nee"):
            if self.semantic:
                self.semantic.handle_confirm(text)
            return

        # 10e Intent Classifier (Fase 3, 28 juli 2026) -- ML-fallback,
        # ENKEL geprobeerd als GEEN enkele bestaande detect_*()
        # hierboven al iets herkende. Kan het bericht zelf afhandelen
        # (vraag stellen OF direct uitvoeren bij hoge confidence) --
        # geeft dan True terug en we stoppen hier. Bij lage confidence
        # wordt enkel gelogd en gaat de routing gewoon door naar de
        # normale fallback() hieronder.
        if self._probeer_intent_classifier(text):
            return

        # 11 Fallback
        self.fallback(text)

def init_module(event_bus, semantic_module=None, kevin_profile=None, sentiment_classifier=None, intent_classifier=None):
    router = IntentRouter(event_bus, semantic_module, kevin_profile, sentiment_classifier, intent_classifier)
    event_bus.publish("module_loaded", {"name": "intent_router"})
    return router