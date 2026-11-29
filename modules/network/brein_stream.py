# modules/network/brein_stream.py
#
# Live brein-weergave (nova_state.md, punt 79): het kanaal naar de pagina.
#
# WAT DOET DIT?
#   Start een klein webservertje in Nova (alleen Python-standaardbibliotheek, geen extra
#   pakketten). Een browser (laptop, telefoon, tablet, fotolijst met kiosk-browser) opent de
#   pagina en krijgt via een "stream" (Server-Sent Events) live te horen welke module en
#   functie net iets deed. De pagina laat dat als flitsen zien. De metingen komen uit de
#   tracer (core/tracer.py).
#
# WAT STUURT HET UIT?
#   Alleen namen van modules en functies, tijden, aantallen en eventnamen. NOOIT wat Kevin
#   typt en NOOIT de inhoud van een event: de tracer bewaart dat al niet, en hier worden alleen
#   de velden uit PAGINA_VELDEN doorgegeven (een lijst, geen "alles behalve").
#
# TRACER AAN/UIT:
#   Zodra de eerste browser verbindt, zet deze module de tracer aan; als de laatste weggaat,
#   zet hij hem weer uit (tenzij jij hem zelf met "trace aan" aanzette). Kijkt niemand, dan
#   kost dit dus niets.
#
# BEVEILIGING (lees dit voor je poort 8770 openzet):
#   - Het token staat in de .env als NOVA_BREIN_TOKEN (aparte sleutel dan NOVA_CLIENT_TOKEN).
#     Staat er geen token, dan START de server niet (fail closed).
#   - Pagina en stream zijn alleen bruikbaar met ?token=... in de link. Wie de link heeft, ziet
#     welke modules actief zijn en wanneer (maar nooit wat je typt).
#   - Het is gewoon HTTP, niet versleuteld. Gebruik het alleen op je thuisnetwerk of via
#     Tailscale. Zet poort 8770 NOOIT door op je router naar het internet.
#   - Het token wordt nergens in een log geprint. Alleen "brein link" toont de volledige link,
#     op jouw verzoek, in jouw console.
#   - Maximaal MAX_CLIENTS gelijktijdige kijkers; een foute poging wacht even met antwoorden.
#
# PUUR SYMBOLISCH: tellen, namen doorgeven, tijd. Geen ML.

import hmac
import json
import os
import select
import socket
import sys
import threading
import time
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from core.trace_bestanden import BestandsBewaker, bouw_bandenkaart, bouw_bestandskaart, scan_bestanden
from core.trace_concepten import ConceptenEiland
from core.trace_toestand import ToestandBewaker

try:                                              # zelfde aanpak als client_bridge.py
    from dotenv import load_dotenv
except Exception:                                 # pragma: no cover
    load_dotenv = None

LUISTER_POORT = 8770
TOKEN_NAAM = "NOVA_BREIN_TOKEN"
HOST_NAAM = "NOVA_BREIN_HOST"                     # optioneel: alleen voor de tekst van "brein link"
MAX_CLIENTS = 8
BATCH_SECONDEN = 0.08                             # hoe vaak een kijker een pakketje krijgt
HARTSLAG_SECONDEN = 15                            # een lege regel om de verbinding open te houden
ACHTERGROND_MIN_INTERVAL = 0.25                   # dezelfde achtergrondfunctie hooguit 4x per seconde
WACHTRIJ_MAX = 1500                               # per kijker; bij traagheid vallen oudste records weg
PAGINA_BESTAND = Path(__file__).with_name("brein_pagina.html")
BEGRIP_MIN_INTERVAL = 0.3                              # seconden tussen twee meldingen van hetzelfde concept door dezelfde module
PROJECT_ROOT = Path(__file__).resolve().parents[2]     # waar de json-bestanden worden bewaakt

# Exact deze velden gaan naar de pagina (kort, om de stream klein te houden):
#   s soort (h handler, t trace, k0 begin antwoord, k1 einde antwoord)
#   m module   f functie/handler   ev event   d duur ms   e eigen ms
#   k keten (nummer van het antwoord, of None)   tr treffer   w wildcard-luisteraar
#   v van (de module die deze aanriep, of None)
#   Bij een json-bestand (s = "b"): b pad van het bestand   a veranderingen in de laatste minuut
#   nw True als het bestand nieuw is
#   Bij de toestand van een module (s = "st"): st {modulenaam: {veldnaam: getal}}, ALLEEN getallen
#   Concepten-eiland (alleen NUMMERS, nooit een woord): s = "c": v module, ci nummer van het aangeraakte concept,
#   k keten. s = "ce" (nieuwe concepten): cn eerste nieuwe nummer, cg hun groepen, cl nieuwe lijnen [i,j,i,j,...], cw nieuwe groep voor een bestaand los concept [i,groep,i,groep,...]
PAGINA_VELDEN = ("s", "m", "f", "ev", "d", "e", "k", "tr", "w", "v", "b", "a", "nw", "st", "ci", "cn", "cg", "cl", "cw")


# ----------------------------------------------------------------------
# Losse hulpfuncties (zonder netwerk, makkelijk te testen)
# ----------------------------------------------------------------------

def haal_token():
    """Het token uit .env, of None. Geen token = de server start niet."""
    if load_dotenv is not None:
        try:
            load_dotenv()
        except Exception:
            pass
    token = (os.getenv(TOKEN_NAAM) or "").strip()
    return token or None


def token_klopt(gegeven, verwacht):
    """Vergelijking in constante tijd (zodat niemand het token via tijdsverschillen kan raden)."""
    if not gegeven or not verwacht:
        return False
    try:
        return hmac.compare_digest(str(gegeven).encode("utf-8"), str(verwacht).encode("utf-8"))
    except Exception:
        return False


def _korte_naam(pad):
    naam = str(pad or "?").rsplit(".", 1)[-1]
    return "main" if naam == "__main__" else naam


def wildcard_namen(event_bus):
    """Namen (qualname) van de handlers die op ALLE events luisteren (memory, logger, ...)."""
    namen = set()
    for handler in list(getattr(event_bus, "_subscribers", {}).get("*", [])):
        naam = getattr(handler, "__qualname__", None)
        if naam:
            namen.add(naam)
    return namen


def maak_record_voor_pagina(record, wildcards=()):
    """
    Zet een tracer-record om naar het kleine formaat voor de pagina. Geeft None als het record
    niet getoond hoeft te worden. Neemt ALLEEN velden uit PAGINA_VELDEN over.
    """
    soort = record.get("soort")
    if soort == "keten_start":
        uit = {"s": "k0", "k": record.get("keten")}
    elif soort == "keten_eind":
        uit = {"s": "k1", "k": record.get("keten")}
    elif soort in ("handler", "trace"):
        handler = str(record.get("handler") or "?")
        uit = {
            "s": "h" if soort == "handler" else "t",
            "m": _korte_naam(record.get("module")),
            "f": handler,
            "ev": record.get("event"),
            "d": record.get("duur_ms"),
            "e": record.get("eigen_ms"),
            "k": record.get("keten"),
            "tr": record.get("treffer"),
            "w": soort == "handler" and handler in wildcards,
            "v": _korte_naam(record.get("van")) if record.get("van") else None,
        }
    else:
        return None
    return {veld: uit[veld] for veld in PAGINA_VELDEN if veld in uit}


def maak_bestand_item(melding):
    """Een melding van de BestandsBewaker omzetten naar het formaat voor de pagina (alleen pad en aantallen)."""
    uit = {"s": "b", "b": str(melding.get("pad")), "a": int(melding.get("aantal_minuut") or 1),
           "nw": bool(melding.get("nieuw"))}
    return {veld: uit[veld] for veld in PAGINA_VELDEN if veld in uit}


def maak_toestand_item(veranderd):
    """De toestand van modules (alleen getallen, zie core/trace_toestand.py) omzetten naar het formaat voor de pagina."""
    uit = {"s": "st", "st": veranderd}
    return {veld: uit[veld] for veld in PAGINA_VELDEN if veld in uit}


def maak_begrip_item(van, index, keten):
    """Een aangeraakt concept voor de pagina: de module en het NUMMER van het concept (nooit het woord)."""
    uit = {"s": "c", "v": _korte_naam(van) if van else None, "ci": int(index), "k": keten}
    return {veld: uit[veld] for veld in PAGINA_VELDEN if veld in uit}


def maak_nieuw_item(update):
    """Nieuwe concepten en lijnen (alleen nummers) voor de pagina."""
    uit = {"s": "ce", "cn": update["van"], "cg": list(update["g"]), "cl": list(update["e"]), "cw": list(update.get("w", []))}
    return {veld: uit[veld] for veld in PAGINA_VELDEN if veld in uit}


def groep_van(instantie):
    """'modules.network.client_bridge' -> 'network'; 'core.memory' -> 'core'; anders 'overig'."""
    pad = str(getattr(type(instantie), "__module__", "") or "")
    delen = pad.split(".")
    if delen[0] in ("core", "identity", "engines", "tools"):
        return delen[0]
    if delen[0] == "modules" and len(delen) >= 3:
        return delen[1]
    return "overig"


def bouw_topologie(event_bus, root=None, eiland=None):
    """
    Welke modules zijn er en op welke events luistert elke module? Alleen namen.
    {"modules": [{"n": naam, "a": bestandsnaam, "g": groep, "l": [events]}], "wildcard": [namen],
     "bestanden": [{"b": pad, "o": [modulenamen die het bestand noemen]}],
     "banden": [[naam_a, naam_b, aantal]],   # modules die elkaar bij naam noemen (een gok op de broncode)
     "eiland": {"n": aantal, "g": [groep per nummer], "e": [i,j,i,j,...]} of None,   # concepten: alleen nummers
     "bruggen": [modulenamen die de concepten noemen (een gok op de broncode)],
     "functies": {modulenaam: [functienamen die de tracer kan zien]}}   # alleen namen van code, voor de bolletjes
    Ook objecten die in een module verstopt zitten (tone_engine, behavior_modifiers) komen erbij
    (tracer.sub_modules). Met root=<map> staan ook alle json-bestanden in de lijst.
    """
    modules = dict(getattr(event_bus, "modules", {}) or {})
    for naam, inst in dict(getattr(getattr(event_bus, "tracer", None), "sub_modules", {}) or {}).items():
        if naam not in modules and all(inst is not m for m in modules.values()):
            modules[naam] = inst
    op_id = {id(inst): naam for naam, inst in modules.items()}
    alias = {naam: _korte_naam(getattr(type(inst), "__module__", naam)) for naam, inst in modules.items()}
    op_alias = {}
    for naam, a in alias.items():
        op_alias.setdefault(a, naam)

    luistert = {naam: set() for naam in modules}
    functies = {naam: set() for naam in modules}
    for event, handlers in list(getattr(event_bus, "_subscribers", {}).items()):
        for handler in list(handlers):
            eigenaar = getattr(handler, "__self__", None)
            naam = op_id.get(id(eigenaar)) if eigenaar is not None else None
            if naam is None:
                naam = op_alias.get(_korte_naam(getattr(handler, "__module__", None)))
            if naam is not None:
                luistert[naam].add(str(event))
                functies[naam].add(str(getattr(handler, "__qualname__", None) or repr(handler)))
    for naam, inst in modules.items():                                    # omhulde functies (trace_router en trace_punten)
        try:
            for attr, waarde in list(vars(inst).items()):
                if getattr(waarde, "_getraceerd", False):
                    functies[naam].add(f"{naam}.{attr}")
        except TypeError:
            continue                                                      # een object zonder eigen attributen

    uit = {
        "modules": [
            {"n": naam, "a": alias[naam], "g": groep_van(inst), "l": sorted(luistert[naam])}
            for naam, inst in sorted(modules.items())
        ],
        "wildcard": sorted(wildcard_namen(event_bus)),
        "bestanden": [],
        "banden": [],
        "eiland": None,
        "bruggen": [],
        "functies": {naam: sorted(namen) for naam, namen in functies.items() if namen},
    }
    if eiland is not None:
        try:
            uit["eiland"] = eiland.topologie()
            uit["bruggen"] = eiland.bruggen(modules)
        except Exception:
            uit["eiland"], uit["bruggen"] = None, []
    try:
        uit["banden"] = bouw_bandenkaart(modules)
    except Exception:
        uit["banden"] = []
    if root is not None:
        try:
            paden = sorted(scan_bestanden(root))
            kaart = bouw_bestandskaart(paden, modules)
            uit["bestanden"] = [{"b": pad, "o": kaart.get(pad, [])} for pad in paden]
        except Exception:
            uit["bestanden"] = []
    return uit


# ----------------------------------------------------------------------
# De module
# ----------------------------------------------------------------------

class _Kijker:
    """Een verbonden browser: een wachtrij met records en een seintje als er iets bij komt."""

    def __init__(self):
        self.wachtrij = deque(maxlen=WACHTRIJ_MAX)
        self.seintje = threading.Condition()
        self.open = True

    def zet(self, item):
        with self.seintje:
            self.wachtrij.append(item)
            self.seintje.notify()

    def sluit(self):
        with self.seintje:
            self.open = False
            self.seintje.notify_all()

    def haal(self, timeout):
        """Wacht tot er iets is (of timeout), geeft alle wachtende items terug."""
        with self.seintje:
            if not self.wachtrij and self.open:
                self.seintje.wait(timeout)
            items = list(self.wachtrij)
            self.wachtrij.clear()
            return items


class _StilleServer(ThreadingHTTPServer):
    """
    Een browser of telefoon die een verbinding opent en meteen weer afbreekt (een ververs, een tabblad dat
    dicht gaat, een wisselend netwerk, vooraf geopende reserve-verbindingen) is NORMAAL. De standaardserver
    print daar elke keer een lange foutmelding van. Dat laten we weg; echte fouten blijven wel zichtbaar.
    """

    def handle_error(self, request, client_address):
        if isinstance(sys.exc_info()[1], (ConnectionError, TimeoutError)):      # reset, afgebroken, gebroken pijp
            return
        super().handle_error(request, client_address)


class BreinStream:
    def __init__(self, event_bus, poort=LUISTER_POORT, token="__uit_env__", start=True, host="0.0.0.0",
                 root=None, bewaker_interval=2.0, toestand_interval=1.0, eiland_interval=5.0):
        self.event_bus = event_bus
        self._root = PROJECT_ROOT if root is None else Path(root)
        self._bewaker_interval = bewaker_interval
        self._toestand_interval = toestand_interval
        self._eiland_interval = eiland_interval
        self._bewaker = None
        self._toestand = None
        self._toestand_nu = {}                    # de laatst bekende toestand, voor een kijker die later binnenkomt
        self._eiland = None                       # het concepten-eiland (alleen zolang iemand kijkt)
        self._eiland_stop = threading.Event()
        self._eiland_thread = None
        self._begrip_laatst = {}                  # (module, nummer) -> laatste keer, om de stroom af te remmen
        self.poort = poort
        self._host = host
        self._token = haal_token() if token == "__uit_env__" else token
        self._slot = threading.Lock()
        self._kijkers = []
        self._we_zetten_aan = False
        self._laatst = {}                         # (module, functie) -> tijd laatste doorgestuurd
        self._wildcards = set()
        self._server = None
        self._thread = None
        if start:
            self._start()

    # ---------- starten en stoppen ----------
    def _start(self):
        if not self._token:
            print(f"[BREIN] {TOKEN_NAAM} staat niet in .env: de breinpagina staat UIT. "
                  f"Maak een token met: python -c \"import secrets; print(secrets.token_urlsafe(32))\"")
            return
        if getattr(self.event_bus, "tracer", None) is None:
            print("[BREIN] Deze EventBus heeft geen tracer: de breinpagina staat UIT.")
            return
        try:
            self._server = _StilleServer((self._host, self.poort), self._maak_handler())
            self._server.daemon_threads = True
            self.poort = self._server.server_address[1]
        except OSError as e:
            print(f"[BREIN] Kon poort {self.poort} niet openen ({e}). De breinpagina staat UIT.")
            self._server = None
            return
        self._thread = threading.Thread(target=self._server.serve_forever, name="brein_stream", daemon=True)
        self._thread.start()
        print(f"[BREIN] Breinpagina actief op poort {self.poort} (link met: brein link).")

    def shutdown(self):
        """Wordt automatisch aangeroepen bij afsluiten en /reboot (zie sluit_modules_netjes_af)."""
        server, self._server = self._server, None
        for kijker in list(self._kijkers):
            kijker.sluit()
        if server is not None:
            try:
                server.shutdown()
                server.server_close()
            except Exception:
                pass
        self._zet_tracer_terug()

    # ---------- tekst voor de debug-commando's ----------
    def status_tekst(self):
        if self._server is None:
            reden = ("geen token in .env" if not self._token else "poort niet beschikbaar of niet gestart")
            return f"Breinpagina: UIT ({reden})."
        tracer = getattr(self.event_bus, "tracer", None)
        return (f"Breinpagina: AAN op poort {self.poort}. Kijkers nu: {len(self._kijkers)}. "
                f"Tracer: {'aan' if tracer is not None and tracer.aan else 'uit'}.")

    def link_tekst(self):
        if self._server is None or not self._token:
            return self.status_tekst()
        host = (os.getenv(HOST_NAAM) or "").strip() or "<adres-van-battleserver>"
        return (f"http://{host}:{self.poort}/?token={self._token}\n"
                f"(Deel deze link met niemand. Alleen thuisnetwerk of Tailscale; poort niet doorzetten naar internet.)")

    # ---------- kijkers aan- en afmelden ----------
    def _meld_aan(self, kijker):
        with self._slot:
            if len(self._kijkers) >= MAX_CLIENTS:
                return False
            self._kijkers.append(kijker)
            eerste = len(self._kijkers) == 1
        self._wildcards = wildcard_namen(self.event_bus)
        if eerste:
            tracer = self.event_bus.tracer
            self._we_zetten_aan = not tracer.aan
            tracer.zet(True)
            tracer.voeg_toe(self._op_record)
            tracer.voeg_publicatie_toe(self._op_publicatie)
            self._start_eiland()
            self._start_bewaker()
            self._start_toestand()
        return True

    def _meld_af(self, kijker):
        with self._slot:
            if kijker in self._kijkers:
                self._kijkers.remove(kijker)
            laatste = not self._kijkers
        kijker.sluit()
        if laatste:
            self._zet_tracer_terug()

    def _start_eiland(self):
        """De concepten als eiland: de graaf bouwen, haakjes op de ConceptStore zetten en nieuwe concepten volgen."""
        try:
            eiland = ConceptenEiland(self.event_bus)
            if not eiland.bouw():
                return
            eiland.zet_haakjes()
            tracer = self.event_bus.tracer
            tracer.voeg_begrip_toe(self._op_begrip)
            self._eiland = eiland
            self._eiland_stop.clear()
            self._eiland_thread = threading.Thread(target=self._eiland_lus, name="brein_eiland", daemon=True)
            self._eiland_thread.start()
        except Exception:
            self._eiland = None

    def _stop_eiland(self):
        eiland, self._eiland = self._eiland, None
        self._eiland_stop.set()
        thread, self._eiland_thread = self._eiland_thread, None
        if thread is not None and thread is not threading.current_thread():
            thread.join(timeout=1.0)
        if eiland is not None:
            try:
                self.event_bus.tracer.verwijder_begrip(self._op_begrip)
                eiland.haal_haakjes_weg()
            except Exception:
                pass

    def _eiland_lus(self):
        while not self._eiland_stop.wait(self._eiland_interval):
            try:
                eiland = self._eiland
                update = eiland.ververs() if eiland is not None else None
                if update:
                    item = maak_nieuw_item(update)
                    for kijker in list(self._kijkers):
                        kijker.zet(item)
            except Exception:
                pass

    def _op_begrip(self, van, index, keten):
        """Een module raakte een concept aan. Alleen het nummer gaat naar de pagina; sterk afgeremd."""
        try:
            nu = time.time()
            sleutel = (van, index)
            if nu - self._begrip_laatst.get(sleutel, 0.0) < BEGRIP_MIN_INTERVAL:
                return
            if len(self._begrip_laatst) > 5000:
                self._begrip_laatst.clear()
            self._begrip_laatst[sleutel] = nu
            item = maak_begrip_item(van, index, keten)
            for kijker in list(self._kijkers):
                kijker.zet(item)
        except Exception:
            pass

    def _start_bewaker(self):
        """De json-bestanden bewaken zolang er iemand kijkt (kijkt niemand, dan kost het niets)."""
        try:
            if self._bewaker is None:
                self._bewaker = BestandsBewaker(self._root, self._op_bestand, interval=self._bewaker_interval)
            self._bewaker.start()
            self.event_bus.tracer.voeg_bekeken_toe(self._op_bekeken)
        except Exception:
            pass

    def _stop_bewaker(self):
        try:
            self.event_bus.tracer.verwijder_bekeken(self._op_bekeken)
        except Exception:
            pass
        bewaker, self._bewaker = self._bewaker, None
        if bewaker is not None:
            try:
                bewaker.stop()
            except Exception:
                pass

    def _start_toestand(self):
        try:
            if self._toestand is None:
                self._toestand = ToestandBewaker(self.event_bus, self._op_toestand, interval=self._toestand_interval)
            self._toestand.start()
        except Exception:
            pass

    def _stop_toestand(self):
        bewaker, self._toestand = self._toestand, None
        if bewaker is not None:
            try:
                bewaker.stop()
            except Exception:
                pass

    def _op_toestand(self, veranderd):
        try:
            for naam, waarden in veranderd.items():
                self._toestand_nu[naam] = waarden
            item = maak_toestand_item(veranderd)
            for kijker in list(self._kijkers):
                kijker.zet(item)
        except Exception:
            pass

    def _op_publicatie(self, van, event, keten):
        """Een module zette een event op de bus: alleen de naam van het event gaat naar de pagina, nooit de inhoud."""
        try:
            if not van:
                return
            if keten is None:
                nu = time.time()
                sleutel = ("p", van, event)
                if nu - self._laatst.get(sleutel, 0.0) < 0.15:
                    return
                if len(self._laatst) > 5000:
                    self._laatst.clear()
                self._laatst[sleutel] = nu
            item = {"s": "p", "m": _korte_naam(van), "ev": event, "k": keten}
            for kijker in list(self._kijkers):
                kijker.zet(item)
        except Exception:
            pass

    def _op_bekeken(self, soort, naam):
        """Iets werd bekeken (zelftest): een bestand of een module krijgt een korte flits op de pagina."""
        try:
            if soort == "bestand":
                item = maak_bestand_item({"pad": naam, "aantal_minuut": 1, "nieuw": False})
            elif soort == "module":
                item = {"s": "mb", "v": _korte_naam(naam)}
            else:
                return
            for kijker in list(self._kijkers):
                kijker.zet(item)
        except Exception:
            pass

    def _op_bestand(self, melding):
        try:
            item = maak_bestand_item(melding)
            for kijker in list(self._kijkers):
                kijker.zet(item)
        except Exception:
            pass

    def _zet_tracer_terug(self):
        self._stop_eiland()
        self._stop_bewaker()
        self._stop_toestand()
        self._toestand_nu = {}
        tracer = getattr(self.event_bus, "tracer", None)
        if tracer is None:
            return
        try:
            tracer.verwijder(self._op_record)
            tracer.verwijder_publicatie(self._op_publicatie)
        except Exception:
            pass
        if self._we_zetten_aan:
            tracer.zet(False)
            self._we_zetten_aan = False

    # ---------- records van de tracer naar de kijkers ----------
    def _op_record(self, record):
        """Luisteraar van de tracer. Snel en foutbestendig: de tracer mag hier nooit last van hebben."""
        try:
            item = maak_record_voor_pagina(record, self._wildcards)
            if item is None:
                return
            if item["s"] in ("h", "t") and item.get("k") is None:
                nu = time.time()
                sleutel = (item["m"], item["f"])
                if nu - self._laatst.get(sleutel, 0.0) < ACHTERGROND_MIN_INTERVAL:
                    return                        # achtergrond-getter die continu tikt: afremmen
                if len(self._laatst) > 5000:
                    self._laatst.clear()
                self._laatst[sleutel] = nu
            for kijker in list(self._kijkers):
                kijker.zet(item)
        except Exception:
            pass

    # ---------- de webserver ----------
    def _maak_handler(self):
        stream = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"
            server_version = "NovaBrein"
            sys_version = ""

            def log_message(self, *args):         # nooit loggen: in de URL staat het token
                pass

            def _stuur(self, code, soort, body, extra=None):
                self.send_response(code)
                self.send_header("Content-Type", soort)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                for naam, waarde in (extra or {}).items():
                    self.send_header(naam, waarde)
                self.end_headers()
                self.wfile.write(body)

            def _token_ok(self, query):
                gegeven = (query.get("token") or [""])[0]
                if token_klopt(gegeven, stream._token):
                    return True
                time.sleep(0.5)                   # een foute poging krijgt even geen snel antwoord
                self._stuur(403, "text/plain; charset=utf-8", b"Geen toegang.\n")
                return False

            def do_GET(self):
                try:
                    url = urlparse(self.path)
                    query = parse_qs(url.query)
                    if url.path == "/":
                        try:
                            body = PAGINA_BESTAND.read_bytes()
                        except OSError:
                            self._stuur(500, "text/plain; charset=utf-8", b"Pagina ontbreekt.\n")
                            return
                        self._stuur(200, "text/html; charset=utf-8", body)
                    elif url.path == "/topologie":
                        if self._token_ok(query):
                            body = json.dumps(bouw_topologie(stream.event_bus, stream._root, stream._eiland)).encode("utf-8")
                            self._stuur(200, "application/json; charset=utf-8", body)
                    elif url.path == "/begrip":                       # de NAAM van een concept: alleen na tikken, alleen met token
                        if self._token_ok(query):
                            try:
                                nummer = int((query.get("i") or [""])[0])
                            except ValueError:
                                nummer = -1
                            eiland = stream._eiland
                            info = eiland.naam_van(nummer) if eiland is not None else None
                            if info is None:
                                self._stuur(404, "text/plain; charset=utf-8", b"Onbekend.\n")
                            else:
                                self._stuur(200, "application/json; charset=utf-8", json.dumps(info).encode("utf-8"))
                    elif url.path == "/stream":
                        if self._token_ok(query):
                            self._stream()
                    else:
                        self._stuur(404, "text/plain; charset=utf-8", b"Niet gevonden.\n")
                except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                    pass
                except Exception:
                    try:
                        self._stuur(500, "text/plain; charset=utf-8", b"Fout.\n")
                    except Exception:
                        pass

            def _verbinding_weg(self):
                """True als de browser de verbinding al gesloten heeft (dan is de socket leesbaar met EOF)."""
                try:
                    leesbaar, _, _ = select.select([self.connection], [], [], 0)
                    if leesbaar:
                        return self.connection.recv(1, socket.MSG_PEEK) == b""
                except (OSError, ValueError):
                    return True
                return False

            def _schrijf(self, tekst):
                self.wfile.write(tekst.encode("utf-8"))
                self.wfile.flush()

            def _stream(self):
                kijker = _Kijker()
                if not stream._meld_aan(kijker):
                    self._stuur(503, "text/plain; charset=utf-8", b"Te veel kijkers.\n")
                    return
                self.close_connection = True
                try:
                    self.send_response(200)
                    self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                    self.send_header("Cache-Control", "no-store")
                    self.send_header("Connection", "close")
                    self.send_header("X-Accel-Buffering", "no")
                    self.end_headers()
                    self._schrijf("retry: 2000\n"
                                  "event: topologie\ndata: "
                                  + json.dumps(bouw_topologie(stream.event_bus, stream._root, stream._eiland)) + "\n\n")
                    if stream._toestand_nu:                          # de toestand die al bekend is, meteen meegeven
                        self._schrijf("event: batch\ndata: "
                                      + json.dumps([maak_toestand_item(dict(stream._toestand_nu))]) + "\n\n")
                    laatste_teken = time.time()
                    while kijker.open and stream._server is not None:
                        if self._verbinding_weg():
                            break
                        items = kijker.haal(BATCH_SECONDEN)
                        if items:
                            self._schrijf("event: batch\ndata: " + json.dumps(items) + "\n\n")
                            laatste_teken = time.time()
                            time.sleep(BATCH_SECONDEN)        # bundelen: niet vaker dan ~12 pakketjes/s
                        elif time.time() - laatste_teken > HARTSLAG_SECONDEN:
                            self._schrijf(": hartslag\n\n")
                            laatste_teken = time.time()
                            tracer = stream.event_bus.tracer
                            if stream._we_zetten_aan and not tracer.aan:
                                tracer.zet(True)              # iemand typte "trace uit": weer aan
                except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
                    pass
                finally:
                    stream._meld_af(kijker)

        return Handler


def init_module(event_bus, sem=None):
    return BreinStream(event_bus)