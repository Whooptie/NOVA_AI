# core/trace_toestand.py
#
# Live brein-weergave (nova_state.md, punt 79): de TOESTAND van Nova's identity-modules.
#
# WAT DOET DIT?
#   Een flits laat zien dat een module IETS DOET. Dit laat zien HOE ZE ER NU VOOR STAAT: de getallen die
#   de modules bijhouden (warmte, spanning, energie, nieuwsgierigheid, ...). De pagina tekent daarmee een
#   kransje streepjes rond de module: hoe langer het streepje, hoe hoger de waarde. Verandert er een waarde,
#   dan lichten de streepjes op. Zo zie je Nova's stemming en karakter langzaam bewegen.
#
# WELKE GETALLEN?
#   - Een module die zelf een methode `brein_toestand()` heeft (geeft een dict terug), wordt automatisch
#     gebruikt. Zo kan elke toekomstige module meedoen zonder dat hier iets verandert.
#   - Voor de bestaande identity-modules staat hieronder een kleine lijst (STANDAARD_TOESTAND):
#     emotion -> .state, personality -> .state en .traits. Hun code hoeft dus niet te veranderen.
#
# PRIVACY: ALLEEN GETALLEN (en aan/uit-vlaggen als 1 of 0) met hun veldnaam. Geen tekst, dus ook nooit
#   wat Kevin typte, geen namen en geen reacties ("warme_glimlach" blijft er buiten). Tijdstempels vallen af.
#
# VEILIGHEID: elke fout (een dict die net wordt aangepast door een andere thread, een vreemd object) wordt
#   overgeslagen tot de volgende ronde. Er wordt niets gewijzigd en niets weggeschreven.
#
# PUUR SYMBOLISCH: getallen lezen en vergelijken. Geen ML.

import threading

# module (naam bij de EventBus) -> [(attribuut, voorvoegsel voor de veldnaam)]
STANDAARD_TOESTAND = {
    "emotion": [("state", "")],
    "personality": [("state", ""), ("traits", "trait.")],
}

STANDAARD_INTERVAL = 1.0
MAX_WAARDEN_PER_MODULE = 80
MAX_DIEPTE = 3


def _is_getal(w):
    return isinstance(w, (int, float)) and not isinstance(w, bool)


def vlak(data, voorvoegsel="", diepte=0):
    """
    {"affect.warmte": 0.6, ...}: alleen getallen en vlaggen (als 1.0 of 0.0), geneste dicts plat gemaakt.
    Tijdstempels, grote getallen en alle tekst vallen af.
    """
    uit = {}
    if not isinstance(data, dict) or diepte > MAX_DIEPTE:
        return uit
    for sleutel, waarde in list(data.items()):
        naam = f"{voorvoegsel}{sleutel}"
        if "timestamp" in str(sleutel).lower():
            continue
        if isinstance(waarde, dict):
            uit.update(vlak(waarde, naam + ".", diepte + 1))
        elif isinstance(waarde, bool):
            uit[naam] = 1.0 if waarde else 0.0
        elif _is_getal(waarde) and -1000.0 <= waarde <= 1000.0:
            uit[naam] = round(float(waarde), 3)
        if len(uit) >= MAX_WAARDEN_PER_MODULE:
            break
    return uit


def _bronnen(event_bus):
    modules = dict(getattr(event_bus, "modules", {}) or {})
    for naam, inst in dict(getattr(getattr(event_bus, "tracer", None), "sub_modules", {}) or {}).items():
        modules.setdefault(naam, inst)
    return modules


def verzamel_toestand(event_bus):
    """{modulenaam: {veldnaam: getal}} voor alle modules die een toestand hebben. Fouten per module overgeslagen."""
    uit = {}
    for naam, inst in _bronnen(event_bus).items():
        try:
            waarden = {}
            eigen = getattr(inst, "brein_toestand", None)
            if callable(eigen):
                waarden = vlak(eigen())
            elif naam in STANDAARD_TOESTAND:
                for attribuut, voorvoegsel in STANDAARD_TOESTAND[naam]:
                    waarden.update(vlak(dict(getattr(inst, attribuut, None) or {}), voorvoegsel))
            if waarden:
                uit[naam] = waarden
        except Exception:
            continue
    return uit


class ToestandBewaker:
    """Leest elke seconde de toestand en meldt alleen de modules waarvan iets veranderde."""

    def __init__(self, event_bus, op_wijziging, interval=STANDAARD_INTERVAL):
        self.event_bus = event_bus
        self.op_wijziging = op_wijziging
        self.interval = interval
        self.laatste = {}                      # alles wat we het laatst zagen: {module: {veld: getal}}
        self._stop = threading.Event()
        self._thread = None

    def controleer(self):
        """Eén ronde. Geeft {module: {veld: getal}} van alleen de veranderde modules (volledig) terug."""
        nu = verzamel_toestand(self.event_bus)
        veranderd = {naam: waarden for naam, waarden in nu.items() if self.laatste.get(naam) != waarden}
        self.laatste = nu
        if veranderd:
            try:
                self.op_wijziging(veranderd)
            except Exception:
                pass
        return veranderd

    def start(self):
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop.clear()
        self.laatste = {}
        self._thread = threading.Thread(target=self._lus, name="brein_toestand", daemon=True)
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