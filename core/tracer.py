# core/tracer.py
#
# Tracer voor de live brein-weergave (nova_state.md, punt 79, stap 1).
#
# WAT DOET DIT?
#   Elke keer dat de EventBus een handler (een functie die op een event luistert)
#   aanroept, onthoudt de tracer welke module en functie dat was, hoelang het
#   duurde en of het binnen "een antwoord op Kevin" gebeurde. Zo kan een pagina
#   later lichtjes laten flitsen. Ook code die NIET via de bus loopt (de
#   achtergrondlussen in main.py) kan zich melden met tracer.trace("module.functie").
#
# KETEN:
#   Typt Kevin iets, dan publiceert main.py "chat_message". Alles wat daarbinnen
#   draait (ook wat die handlers zelf weer publiceren) krijgt hetzelfde keten-nummer.
#   Werk zonder keten-nummer is achtergrondwerk. Beperking: een handler die zelf een
#   nieuwe thread start, valt buiten de keten (de keten hoort bij een thread).
#
# WIE ROEPT WIE AAN ("van"):
#   Per thread staat een stapel met de modulenaam van elke lopende aanroep. Start module B terwijl
#   een functie van module A nog loopt, dan is A de "van" van B. Zo zie je ook de directe aanroepen
#   tussen modules (emotion_engine -> personality_engine) en wie een event stuurde. Beperking: een
#   aanroep via een andere thread heeft geen "van" (de stapel hoort bij een thread).
#
# PRIVACY:
#   Er wordt NOOIT tekst van Kevin of de inhoud van een event bewaard of
#   doorgegeven. Alleen namen, tijden en nummers.
#
# VEILIGHEID:
#   - Standaard UIT. Als hij uit staat kost het bijna niets.
#   - Een fout in de tracer of in een luisteraar van de tracer mag nooit een
#     handler of de bus stoppen: alles staat in try/except.
#
# PUUR SYMBOLISCH: tellen, tijd meten, namen onthouden. Geen ML.

import sys
import threading
import time
from collections import Counter, deque
from contextlib import contextmanager, nullcontext

# Events waarbij een nieuwe keten begint ("Kevin vraagt iets").
KETEN_EVENTS = ("chat_message",)

MAX_RECORDS = 5000


def _korte_module(pad):
    """'modules.activity.session_watcher' -> 'session_watcher'."""
    return str(pad).rsplit(".", 1)[-1] if pad else "?"


class Tracer:
    def __init__(self, max_records=MAX_RECORDS, klok=time.perf_counter, tijd=time.time):
        self.aan = False
        self.log = deque(maxlen=max_records)      # laatste records (thread-veilig)
        # Records binnen een antwoord op Kevin apart bewaard: het achtergrondwerk (honderden
        # kleine getters per minuut) mag ze niet uit self.log duwen.
        self.keten_log = deque(maxlen=max_records)
        self._luisteraars = []
        self._publicatie_luisteraars = []         # krijgen (module, event, keten) als een module iets op de bus zet
        self._bekeken_luisteraars = []            # krijgen (soort, naam) als iets wordt bekeken: een bestand of een module
        self._begrip_luisteraars = []             # krijgen (module, index, keten) als een concept wordt aangeraakt
        self._klok = klok
        self._tijd = tijd
        self._lokaal = threading.local()          # keten-nummer per thread
        self._slot = threading.Lock()
        self._keten_teller = 0
        self._geen = nullcontext()
        self.totaal = 0                           # alle records sinds het aanzetten
        self.per_module = Counter()               # korte modulenaam -> aantal records
        self.paden = set()                        # volledige modulepaden die we zagen
        self.sub_modules = {}                     # verstopte objecten die trace_router omhulde (naam -> instantie)

    # ---------- aan / uit / luisteraars ----------
    def zet(self, aan):
        self.aan = bool(aan)

    def leeg(self):
        self.log.clear()
        self.keten_log.clear()
        self.totaal = 0
        self.per_module = Counter()
        self.paden = set()

    def alle_records(self):
        """self.log en self.keten_log samengevoegd (zonder dubbelen), op tijd gesorteerd."""
        gezien, uit = set(), []
        for r in list(self.keten_log) + list(self.log):
            if id(r) not in gezien:
                gezien.add(id(r))
                uit.append(r)
        uit.sort(key=lambda r: r.get("t", 0.0))
        return uit

    def voeg_toe(self, functie):
        if functie not in self._luisteraars:
            self._luisteraars.append(functie)

    def verwijder(self, functie):
        if functie in self._luisteraars:
            self._luisteraars.remove(functie)

    # ---------- concepten (alleen een nummer, nooit het woord) ----------
    def voeg_begrip_toe(self, functie):
        if functie not in self._begrip_luisteraars:
            self._begrip_luisteraars.append(functie)

    def verwijder_begrip(self, functie):
        if functie in self._begrip_luisteraars:
            self._begrip_luisteraars.remove(functie)

    def voeg_publicatie_toe(self, functie):
        if functie not in self._publicatie_luisteraars:
            self._publicatie_luisteraars.append(functie)

    def verwijder_publicatie(self, functie):
        if functie in self._publicatie_luisteraars:
            self._publicatie_luisteraars.remove(functie)

    def publicatie(self, event_type):
        """
        Wordt door EventBus.publish() aangeroepen: een module zet een event op de bus. De afzender is de module
        waarin de aanroepende code staat (gevonden via de aanroepstapel), dus ook als dat vanuit een eigen thread
        gebeurt (bv. client_bridge). Gaat niet in het logboek; alleen de luisteraars krijgen (module, event, keten).
        Alleen de naam van het event, nooit de inhoud (data) van het bericht.
        """
        if not self.aan or not self._publicatie_luisteraars:
            return
        van = None
        try:
            frame = sys._getframe(2)
            for _ in range(8):                    # een paar niveaus omhoog: omhullingen en de bus zelf overslaan
                if frame is None:
                    break
                naam = frame.f_globals.get("__name__", "")
                if naam not in ("core.event_bus", "core.tracer", "core.trace_router", "core.trace_punten", "functools"):
                    van = _korte_module(naam if naam != "__main__" else "main")
                    break
                frame = frame.f_back
        except Exception:
            van = None
        keten = self.keten_id()
        for functie in list(self._publicatie_luisteraars):
            try:
                functie(van, str(event_type), keten)
            except Exception:
                pass

    def voeg_bekeken_toe(self, functie):
        if functie not in self._bekeken_luisteraars:
            self._bekeken_luisteraars.append(functie)

    def verwijder_bekeken(self, functie):
        if functie in self._bekeken_luisteraars:
            self._bekeken_luisteraars.remove(functie)

    def bekeken(self, soort, naam):
        """
        Iets werd bekeken zonder dat het zelf iets deed: een bestand dat gelezen werd (soort "bestand", naam =
        pad vanaf de projectmap) of een module die gecontroleerd werd (soort "module"). Bijvoorbeeld door de
        zelftest. Gaat niet in het logboek; alleen de luisteraars krijgen het.
        """
        if not self.aan or not self._bekeken_luisteraars:
            return
        for functie in list(self._bekeken_luisteraars):
            try:
                functie(soort, naam)
            except Exception:
                pass

    def begrip(self, index):
        """
        Een module raakte concept nummer `index` aan (opzoeken, leren, een relatie). Het gaat NIET in het
        logboek: dat zijn er duizenden en het zou je antwoorden eruit duwen. Alleen de luisteraars krijgen
        (module, index, keten). Het woord zelf komt hier nooit langs, alleen het nummer in de lijst.
        """
        if not self.aan or not self._begrip_luisteraars:
            return
        namen = self._namen()
        van = namen[-1] if namen else None
        keten = self.keten_id()
        for functie in list(self._begrip_luisteraars):
            try:
                functie(van, index, keten)
            except Exception:
                pass

    # ---------- keten ----------
    def keten_id(self):
        return getattr(self._lokaal, "keten", None)

    def keten(self, event_type, data=None):
        """Context-manager rond publish(): start een keten bij 'chat_message'."""
        if (not self.aan or event_type not in KETEN_EVENTS
                or self.keten_id() is not None):
            return self._geen
        return self._nieuwe_keten(event_type)

    @contextmanager
    def _nieuwe_keten(self, event_type):
        with self._slot:
            self._keten_teller += 1
            nummer = self._keten_teller
        self._lokaal.keten = nummer
        self._uitzenden({"soort": "keten_start", "keten": nummer, "event": event_type})
        try:
            yield
        finally:
            self._lokaal.keten = None
            self._uitzenden({"soort": "keten_eind", "keten": nummer, "event": event_type})

    # ---------- handlers (aangeroepen door EventBus._roep_aan) ----------
    def _stapel(self):
        """Per thread: de tijd (ms) die de omhulde kinderen van elke lopende aanroep al kostten."""
        stapel = getattr(self._lokaal, "stapel", None)
        if stapel is None:
            stapel = self._lokaal.stapel = []
        return stapel

    def _namen(self):
        """Per thread: de modulenaam van elke lopende aanroep (naast _stapel()). Zo weten we wie wie aanriep."""
        namen = getattr(self._lokaal, "namen", None)
        if namen is None:
            namen = self._lokaal.namen = []
        return namen

    def _sluit_af(self, duur):
        """
        Haalt de lopende aanroep van de stapels. Geeft (kinderen_ms, van) terug:
        kinderen_ms = de tijd van de omhulde kinderen; van = de module die deze aanroep deed
        (de naam die nu bovenaan de stapel staat), of None als hij vanuit een lus of thread kwam.
        """
        stapel = self._stapel()
        namen = self._namen()
        kinderen = stapel.pop() if stapel else 0.0
        if namen:
            namen.pop()
        if stapel:
            stapel[-1] += duur
        van = namen[-1] if namen else None
        return kinderen, van

    @staticmethod
    def module_van(handler):
        """Korte modulenaam van een handler: 'modules.activity.session_watcher' -> 'session_watcher'."""
        return _korte_module(getattr(handler, "__module__", None))

    def begin(self, module=None):
        """
        Start een meting (handler of omhulde functie). Hoort bij eind() of trace(naam, start).
        module = korte naam van de module die nu gaat werken; zo kan de aanroeper erna "van" tonen.
        """
        self._stapel().append(0.0)
        self._namen().append(module)
        return self._klok()

    def eind(self, handler, event_type, start):
        try:
            duur = (self._klok() - start) * 1000.0
            kinderen, van = self._sluit_af(duur)
            module = getattr(handler, "__module__", None) or "?"
            naam = getattr(handler, "__qualname__", None) or repr(handler)
            self._uitzenden({
                "soort": "handler", "module": _korte_module(module), "pad": module,
                "handler": naam, "event": event_type,
                "duur_ms": round(duur, 3), "keten": self.keten_id(),
                "treffer": None, "eigen_ms": round(max(0.0, duur - kinderen), 3),
                "van": van,
            })
        except Exception:
            pass                                  # de tracer mag nooit iets stoppen

    # ---------- code die niet via de bus loopt ----------
    def trace(self, naam, start=None, treffer=None, eigen_ms=None):
        """tracer.trace("session_watcher.check_pauze"): een signaal vanuit een lus."""
        duur = None
        van = None
        if start is not None:                     # altijd van de stapel halen, ook als de tracer net uit ging
            try:
                duur = (self._klok() - start) * 1000.0
                kinderen, van = self._sluit_af(duur)
                if eigen_ms is None:
                    eigen_ms = round(max(0.0, duur - kinderen), 3)
            except Exception:
                pass
        if not self.aan:
            return
        try:
            module = str(naam).split(".", 1)[0]
            if start is None:                     # een los signaal uit een lus: de lopende aanroep (als die er is) is de "van"
                namen = self._namen()
                van = namen[-1] if namen else None
            self._uitzenden({
                "soort": "trace", "module": module, "pad": module,
                "handler": str(naam), "event": None,
                "duur_ms": None if duur is None else round(duur, 3),
                "keten": self.keten_id(),
                # treffer: True/False bij een detect_*() (vond hij het antwoord?), anders None
                # eigen_ms: de duur zonder de omhulde functies die hij zelf aanriep
                "treffer": treffer, "eigen_ms": eigen_ms,
                "van": van,
            })
        except Exception:
            pass

    # ---------- intern ----------
    def _uitzenden(self, record):
        record["t"] = self._tijd()
        duur = record.get("duur_ms")
        # starttijd: een record wordt vastgelegd als de functie KLAAR is (binnenste eerst)
        record["start_t"] = record["t"] - (duur / 1000.0 if duur else 0.0)
        self.log.append(record)
        if record.get("keten") is not None:
            self.keten_log.append(record)
        if record["soort"] in ("handler", "trace"):
            self.totaal += 1
            self.per_module[record["module"]] += 1
            self.paden.add(record["pad"])
        for functie in list(self._luisteraars):
            try:
                functie(record)
            except Exception:
                pass

    # ---------- overzichten ----------
    def gezien(self):
        """Alle modulenamen (kort) die de tracer ooit zag."""
        return set(self.per_module)

    def dekking(self, geladen_modules):
        """
        geladen_modules: dict naam -> instantie (loader.loaded_modules).
        Geeft (gezien, ongezien): lijsten van modulenamen. Een module telt als
        gezien als haar naam, of de naam van het bestand van haar klasse, in de
        records voorkwam.
        """
        gezien_namen = self.gezien()
        gezien, ongezien = [], []
        for naam, instantie in sorted((geladen_modules or {}).items()):
            klasse_module = _korte_module(getattr(type(instantie), "__module__", None))
            if naam in gezien_namen or klasse_module in gezien_namen:
                gezien.append(naam)
            else:
                ongezien.append(naam)
        return gezien, ongezien