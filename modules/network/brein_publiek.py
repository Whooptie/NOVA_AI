# modules/network/brein_publiek.py
#
# Openbare, anonieme brein-weergave voor de startpagina (versie 2).
#
# WAT DOET DIT?
#   Maakt voor de startpagina een versie van de live brein-weergave zonder ook maar één naam.
#   Er worden drie bestanden in de map van de startpagina gezet:
#     nova_structuur.json  de vorm van Nova (modules, groepen, functies, events, bestanden,
#                          concepten met hun lijnen), maar elke naam is vervangen door een
#                          willekeurige code die bij elke start van Nova verandert
#     nova_pulse.json      de laatste seconden aan flitsen, met diezelfde codes
#     nova-brein.html      de pagina: een kopie van brein_pagina.html in kiosk-stand, die de
#                          bestanden hierboven leest in plaats van een live verbinding
#
# WAT STAAT ER NIET IN?
#   Geen namen van modules, functies, events, bestanden of concepten. Geen berichten, geen
#   duur van functies, geen token. De codes komen uit een sleutel die alleen in het geheugen
#   van Nova bestaat (die kun je dus niet terugrekenen door namen te raden).
#
# BEVEILIGING:
#   - Geen netwerkpoort: Nova SCHRIJFT alleen bestanden. Niemand kan Nova bereiken.
#   - Staat NOVA_BREIN_PUBLIEK_MAP niet in .env (of bestaat de map niet), dan doet deze
#     module niets (fail closed).
#
# LET OP: de tracer staat zolang Nova draait aan (bij brein_stream alleen als iemand kijkt).
#   Merk je dat Nova trager wordt, haal dan NOVA_BREIN_PUBLIEK_MAP uit .env en herstart.
#
# NIET MEEGENOMEN (die zouden Nova de hele tijd extra werk geven of botsen met brein_stream):
#   de streepjes rond een module (toestand), flitsen van json-bestanden, en flitsen per
#   concept. Concepten flitsen daarom bij elk antwoord.
#
# PUUR SYMBOLISCH: tellen, codes maken, bestanden schrijven. Geen ML.

import hashlib
import json
import os
import re
import secrets
import threading
import time
from collections import deque
from pathlib import Path

try:                                              # zelfde aanpak als brein_stream.py
    from dotenv import load_dotenv
except Exception:                                 # pragma: no cover
    load_dotenv = None

_IMPORT_FOUT = None
try:                                              # we hergebruiken de functies van brein_stream (alleen lezen)
    from modules.network.brein_stream import (
        PAGINA_BESTAND as KIOSK_PAGINA,
        PROJECT_ROOT,
        bouw_topologie,
        maak_record_voor_pagina,
        wildcard_namen,
    )
except Exception as _e:                           # pragma: no cover
    _IMPORT_FOUT = _e

MAP_NAAM = "NOVA_BREIN_PUBLIEK_MAP"
PULS_BESTAND = "nova_pulse.json"
STRUCTUUR_BESTAND = "nova_structuur.json"
PAGINA_UIT = "nova-brein.html"
SCHRIJF_INTERVAL = 2.0                            # hoe vaak we kijken of er iets nieuws is
REST_INTERVAL = 30.0                              # ook zonder activiteit minstens zo vaak schrijven (levensteken)
STRUCTUUR_INTERVAL = 1800.0                       # de structuur om de 30 minuten vernieuwen
VENSTER_SECONDEN = 8.0                            # zo lang blijven flitsen in het pulsbestand staan
MAX_RECORDS = 400
ACHTERGROND_MIN_INTERVAL = 0.25                   # dezelfde functie hooguit 4x per seconde (zoals brein_stream)
PUBLICATIE_MIN_INTERVAL = 0.15


# ----------------------------------------------------------------------
# De pagina: een kopie van brein_pagina.html met een paar vervangingen
# ----------------------------------------------------------------------

PAGINA_VERVANGINGEN = [
    # achtergrond doorzichtig, zodat de startpagina erdoor te zien is
    ("height: 100%; background: #04060c;", "height: 100%; background: transparent;"),
    # de tekst met aantallen klein linksonder
    ("body.kiosk #hud { left: 50%; transform: translateX(-50%); top: 10px; text-align: center; }",
     "body.kiosk #hud { left: 50%; transform: translateX(-50%); top: auto; bottom: 6px; text-align: center; }\n"
     "  body.kiosk #hud div { display: none !important; }"),
    # altijd kiosk-stand (geen tikken, geen toetsen), tenzij ?kiosk=0
    ('.get("kiosk") === "1"', '.get("kiosk") !== "0"'),
    # los geopend (niet op de startpagina): donkere achtergrond, anders zie je bijna niets
    ('  var canvas = document.getElementById("c");',
     '  if (window.top === window) { document.documentElement.style.background = "#0a0f1f"; }\n'
     '  var canvas = document.getElementById("c");'),
    # elk beeld de achtergrond wissen in plaats van donker vullen
    ('    ctx.fillStyle = "#04060c";\n    ctx.fillRect(0, 0, W, H);', '    ctx.clearRect(0, 0, W, H);'),
    # de wolk 1,5x groter in beeld (het kader is laag en breed)
    ("var yaw = 0.4, pitch = 0.1, zoom = 1.0;", "var yaw = 0.4, pitch = 0.1, zoom = 1.5;"),
    # volle scherpte van het scherm (de kiosk-stand tekent bewust op lage scherpte)
    ("DPR = kiosk ? 1 : Math.max(1, window.devicePixelRatio || 1);", "DPR = Math.min(2, Math.max(1, window.devicePixelRatio || 1));"),
]

VERBIND_PATROON = r"  function verbind\(\) \{\n.*?\n  \}\n\n(  function ontvangTopologie\(t\) \{)"

NIEUWE_VERBIND = """  var structuurSv = null, laatsteSeq = -1, laatsteT = null, startTijd = Date.now(), wijzigingTijd = Date.now();

  function haalJson(naam) {
    return fetch(naam + "?t=" + Date.now(), { cache: "no-store" }).then(function (r) {
      if (!r.ok) throw new Error(naam);
      return r.json();
    });
  }

  function verbind() {                                                  // de structuur eenmalig, daarna de flitsen elke 2,5 seconde
    haalJson("nova_structuur.json").then(function (t) {
      structuurSv = t.sv;
      try { ontvangTopologie(t); } catch (x) { /* kapot pakketje negeren */ }
      poll();
      setInterval(poll, 2500);
    }).catch(function () {
      elPunt.className = "punt"; elStatus.textContent = "Nova is even niet bereikbaar";
      setTimeout(verbind, 8000);
    });
  }

  function poll() {
    if (document.hidden) return;
    haalJson("nova_pulse.json").then(function (d) {
      var nu = Date.now();
      if (d.t !== laatsteT) { laatsteT = d.t; wijzigingTijd = nu; }
      var aan = d.online === true && (nu - wijzigingTijd) < 75000;
      elPunt.className = aan ? "punt aan" : "punt";
      elStatus.textContent = aan ? "Nova is live" : "Nova slaapt";
      if (d.sv !== structuurSv && nu - startTijd > 60000) { location.reload(); return; }   // Nova is herstart of de structuur is veranderd
      var oud = laatsteSeq;
      if (d.seq > laatsteSeq) laatsteSeq = d.seq;
      if (oud < 0 || !aan) return;                                      // de eerste keer geen oude flitsen afspelen
      (d.r || []).forEach(function (x) {
        if (x[0] > oud) setTimeout(function () { try { verwerk(x[1]); } catch (e) { /* negeren */ } }, Math.random() * 2000);
      });
    }).catch(function () { elPunt.className = "punt"; elStatus.textContent = "Nova is even niet bereikbaar"; });
  }"""


def maak_pagina_tekst(bron):
    """De openbare pagina uit brein_pagina.html maken. Gaat er iets niet precies zoals verwacht, dan een foutmelding."""
    tekst = bron.replace("\r\n", "\n")
    for oud, nieuw in PAGINA_VERVANGINGEN:
        if tekst.count(oud) != 1:
            raise ValueError(f"vervanging niet gevonden of niet uniek: {oud[:50]!r}")
        tekst = tekst.replace(oud, nieuw)
    tekst, aantal = re.subn(VERBIND_PATROON, lambda m: NIEUWE_VERBIND + "\n\n" + m.group(1), tekst, count=1, flags=re.DOTALL)
    if aantal != 1:
        raise ValueError("de functie verbind() is niet gevonden")
    return tekst.replace("Kevin", "de gebruiker")


# ----------------------------------------------------------------------
# Losse hulpfuncties
# ----------------------------------------------------------------------

def haal_map():
    """De map uit .env, of None. Geen map = de module doet niets."""
    if load_dotenv is not None:
        try:
            load_dotenv()
        except Exception:
            pass
    waarde = (os.getenv(MAP_NAAM) or "").strip()
    return Path(waarde) if waarde else None


def _korte_naam(pad):
    naam = str(pad or "?").rsplit(".", 1)[-1]
    return "main" if naam == "__main__" else naam


# ----------------------------------------------------------------------
# De module
# ----------------------------------------------------------------------

class BreinPubliek:
    def __init__(self, event_bus, map_pad="__uit_env__", start=True):
        self.event_bus = event_bus
        self._map = haal_map() if map_pad == "__uit_env__" else (Path(map_pad) if map_pad else None)
        self._zout = secrets.token_hex(16)        # alleen in het geheugen: de codes zijn niet terug te rekenen
        self._slot = threading.Lock()
        self._ring = deque(maxlen=MAX_RECORDS)    # (volgnummer, tijd, flits)
        self._seq = 0
        self._laatst = {}
        self._wildcards = set()
        self._mod_id = {}                         # echte naam of bestandsnaam van een module -> code
        self._sv = ""
        self._we_zetten_aan = False
        self._actief = False
        self._stop = threading.Event()
        self._thread = None
        self._gemeld = set()
        if start:
            self._start()

    # ---------- codes ----------
    def _id(self, soort, naam):
        h = hashlib.sha256((self._zout + str(soort) + str(naam)).encode("utf-8")).hexdigest()[:8]
        return soort + h

    def _mod(self, naam):
        return self._mod_id.get(naam) or self._id("m", naam)

    def _ev(self, event):
        if event is None:
            return None
        return "*" if event == "*" else self._id("e", event)

    # ---------- starten en stoppen ----------
    def _start(self):
        if _IMPORT_FOUT is not None:
            print(f"[BREIN-PUBLIEK] Uit: kon brein_stream niet gebruiken ({_IMPORT_FOUT}).")
            return
        if self._map is None:
            print(f"[BREIN-PUBLIEK] Uit: {MAP_NAAM} staat niet in .env.")
            return
        if not self._map.is_dir():
            print(f"[BREIN-PUBLIEK] Uit: de map {self._map} bestaat niet (is het Docker-pad toegevoegd?).")
            return
        tracer = getattr(self.event_bus, "tracer", None)
        if tracer is None:
            print("[BREIN-PUBLIEK] Uit: deze EventBus heeft geen tracer.")
            return
        try:
            self._wildcards = wildcard_namen(self.event_bus)
            self._we_zetten_aan = not tracer.aan
            tracer.zet(True)
            tracer.voeg_toe(self._op_record)
            tracer.voeg_publicatie_toe(self._op_publicatie)
            tracer.voeg_bekeken_toe(self._op_bekeken)
        except Exception as e:
            print(f"[BREIN-PUBLIEK] Uit: tracer koppelen mislukt ({e}).")
            return
        self._actief = True
        self._thread = threading.Thread(target=self._lus, name="brein_publiek", daemon=True)
        self._thread.start()
        print(f"[BREIN-PUBLIEK] Actief: schrijft in {self._map} (alleen anonieme codes en getallen).")

    def shutdown(self):
        """Wordt automatisch aangeroepen bij afsluiten en /reboot."""
        if not self._actief:
            return
        self._actief = False
        self._stop.set()
        thread, self._thread = self._thread, None
        if thread is not None and thread is not threading.current_thread():
            thread.join(timeout=3.0)
        tracer = getattr(self.event_bus, "tracer", None)
        if tracer is not None:
            for verwijder, luisteraar in (("verwijder", self._op_record),
                                          ("verwijder_publicatie", self._op_publicatie),
                                          ("verwijder_bekeken", self._op_bekeken)):
                try:
                    getattr(tracer, verwijder)(luisteraar)
                except Exception:
                    pass
            if self._we_zetten_aan:
                try:
                    tracer.zet(False)
                except Exception:
                    pass
                self._we_zetten_aan = False
        try:
            self._schrijf_puls(False)                 # de pagina laten weten dat Nova slaapt
        except Exception:
            pass

    # ---------- flitsen verzamelen (snel en foutbestendig: de tracer mag hier nooit last van hebben) ----------
    def _zet(self, item):
        with self._slot:
            self._seq += 1
            self._ring.append((self._seq, time.time(), item))

    def _op_record(self, record):
        try:
            item = maak_record_voor_pagina(record, self._wildcards)
            if item is None:
                return
            soort = item.get("s")
            if soort in ("k0", "k1"):
                self._zet({"s": soort})
                return
            if soort in ("h", "t") and item.get("k") is None:
                nu = time.time()
                sleutel = (item.get("m"), item.get("f"))
                if nu - self._laatst.get(sleutel, 0.0) < ACHTERGROND_MIN_INTERVAL:
                    return                            # achtergrond-getter die continu tikt: afremmen
                if len(self._laatst) > 5000:
                    self._laatst.clear()
                self._laatst[sleutel] = nu
            self._zet({
                "s": soort,
                "m": self._mod(item.get("m")),
                "f": self._id("f", item.get("f")),
                "ev": self._ev(item.get("ev")),
                "k": 1 if item.get("k") is not None else None,
                "tr": bool(item.get("tr")),
                "w": bool(item.get("w")),
                "v": self._mod(item.get("v")) if item.get("v") else None,
            })
        except Exception:
            pass

    def _op_publicatie(self, van, event, keten):
        try:
            if not van:
                return
            if keten is None:
                nu = time.time()
                sleutel = ("p", van, event)
                if nu - self._laatst.get(sleutel, 0.0) < PUBLICATIE_MIN_INTERVAL:
                    return
                if len(self._laatst) > 5000:
                    self._laatst.clear()
                self._laatst[sleutel] = nu
            self._zet({"s": "p", "m": self._mod(_korte_naam(van)), "ev": self._ev(event),
                       "k": 1 if keten is not None else None})
        except Exception:
            pass

    def _op_bekeken(self, soort, naam):
        try:
            if soort == "bestand":
                self._zet({"s": "b", "b": self._id("b", naam), "a": 1, "nw": False})
            elif soort == "module":
                self._zet({"s": "mb", "v": self._mod(_korte_naam(naam))})
        except Exception:
            pass

    # ---------- de structuur (alleen codes en getallen) ----------
    def _bouw_structuur(self):
        bus = self.event_bus
        eiland = None
        try:
            from core.trace_concepten import ConceptenEiland
            eiland = ConceptenEiland(bus)
            if not eiland.bouw():                     # alleen lezen: we zetten GEEN haakjes (dat doet brein_stream)
                eiland = None
        except Exception:
            eiland = None
        top = bouw_topologie(bus, PROJECT_ROOT, eiland)

        mod_id = {}
        for m in top.get("modules", []):
            code = self._id("m", m["n"])
            mod_id[m["n"]] = code
            if m.get("a"):
                mod_id[m["a"]] = code                 # live flitsen gebruiken de bestandsnaam van de module
        self._mod_id = mod_id

        def code_van(naam):
            return mod_id.get(naam) or self._id("m", naam)

        groepen = {}
        modules = []
        for m in top.get("modules", []):
            g = groepen.setdefault(m.get("g"), self._id("g", m.get("g")))
            code = mod_id[m["n"]]
            modules.append({"n": code, "a": code, "g": g,
                            "l": sorted({self._ev(e) for e in m.get("l", []) if e is not None})})
        functies = {}
        for naam, lijst in (top.get("functies") or {}).items():
            if naam in mod_id:
                functies[mod_id[naam]] = sorted({self._id("f", f) for f in lijst})
        bestanden = [{"b": self._id("b", b["b"]), "o": sorted({mod_id[o] for o in b.get("o", []) if o in mod_id})}
                     for b in (top.get("bestanden") or [])]
        banden = [[code_van(b[0]), code_van(b[1]), int(b[2])] for b in (top.get("banden") or [])]
        bruggen = [mod_id[x] for x in (top.get("bruggen") or []) if x in mod_id]
        eiland_uit = None
        e = top.get("eiland")
        if e:
            eiland_uit = {"n": int(e["n"]), "g": [int(x) for x in e["g"]], "e": [int(x) for x in e["e"]]}
        return {"v": 2, "modules": modules, "wildcard": [], "bestanden": bestanden, "banden": banden,
                "eiland": eiland_uit, "bruggen": bruggen, "functies": functies}

    def _ververs_structuur(self, eerste):
        if eerste:
            self._maak_pagina()
        self._wildcards = wildcard_namen(self.event_bus)
        struct = self._bouw_structuur()
        sv = hashlib.sha256(json.dumps(struct, separators=(",", ":"), sort_keys=True).encode("utf-8")).hexdigest()[:10]
        if sv == self._sv and (self._map / STRUCTUUR_BESTAND).exists():
            return
        struct["sv"] = sv
        self._schrijf_bestand(STRUCTUUR_BESTAND, json.dumps(struct, separators=(",", ":")))
        self._sv = sv
        print(f"[BREIN-PUBLIEK] Structuur bijgewerkt ({len(struct['modules'])} modules, "
              f"{(struct['eiland'] or {}).get('n', 0)} concepten).")

    def _maak_pagina(self):
        try:
            bron = Path(KIOSK_PAGINA).read_text(encoding="utf-8")
            self._schrijf_bestand(PAGINA_UIT, maak_pagina_tekst(bron))
            print(f"[BREIN-PUBLIEK] Pagina {PAGINA_UIT} gemaakt.")
        except Exception as e:
            print(f"[BREIN-PUBLIEK] Pagina niet gemaakt: {e}. De bestaande pagina blijft staan.")

    # ---------- schrijven ----------
    def _schrijf_bestand(self, naam, tekst):
        doel = self._map / naam
        tijdelijk = self._map / (naam + ".tmp")
        tijdelijk.write_text(tekst, encoding="utf-8")
        try:
            os.chmod(tijdelijk, 0o644)                # nginx moet het kunnen lezen
        except OSError:
            pass
        os.replace(tijdelijk, doel)                   # in een keer vervangen: de pagina leest nooit een half bestand

    def _schrijf_puls(self, online):
        nu = time.time()
        with self._slot:
            seq = self._seq
            flitsen = [[s, it] for (s, t, it) in self._ring if nu - t <= VENSTER_SECONDEN]
        inhoud = {"v": 2, "t": int(nu), "online": bool(online), "sv": self._sv, "seq": seq, "r": flitsen}
        self._schrijf_bestand(PULS_BESTAND, json.dumps(inhoud, separators=(",", ":")))

    def _meld(self, waar, fout):
        if waar not in self._gemeld:                  # elke soort fout maar een keer melden
            self._gemeld.add(waar)
            print(f"[BREIN-PUBLIEK] Fout bij {waar}: {fout}")

    def _lus(self):
        laatste_structuur = 0.0
        laatste_schrijf = 0.0
        laatste_seq = -1
        while not self._stop.is_set():
            nu = time.time()
            if nu - laatste_structuur > STRUCTUUR_INTERVAL:
                try:
                    self._ververs_structuur(eerste=(laatste_structuur == 0.0))
                except Exception as e:
                    self._meld("structuur", e)
                laatste_structuur = nu
            try:
                tracer = getattr(self.event_bus, "tracer", None)
                if tracer is not None and self._we_zetten_aan and not tracer.aan:
                    tracer.zet(True)                  # iemand typte "trace uit": weer aan
                with self._slot:
                    seq = self._seq
                if seq != laatste_seq or nu - laatste_schrijf >= REST_INTERVAL:
                    self._schrijf_puls(True)
                    laatste_seq = seq
                    laatste_schrijf = nu
            except Exception as e:
                self._meld("puls", e)
            self._stop.wait(SCHRIJF_INTERVAL)


def init_module(event_bus, sem=None):
    return BreinPubliek(event_bus)