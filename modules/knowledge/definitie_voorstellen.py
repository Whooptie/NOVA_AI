# modules/knowledge/definitie_voorstellen.py
#
# Punt 91, vervolg (26 december 2026) -- is_a-voorstellen uit definities.
#
# Veel woorden in concepts.json hebben een definitie als "Een brug is een
# bouwwerk waarmee je over water kunt", maar geen is_a-relatie, omdat de bestaande
# extractie (TeachEngine._auto_extract_is_a) alleen leest als het doelwoord meteen
# na "een" komt. De zoekregels staan in core/definitie_is_a.py (puur symbolisch).
#
# Wat deze module doet:
#   definities lezen        -> zet de eerste 10 voorstellen klaar
#   definities lezen 20     -> zet de eerste 20 klaar (hoogstens 25)
#
# "Klaarzetten" betekent: een ONBEVESTIGDE is_a-relatie op de betekenis, met
# bron "auto_extract", precies zoals de bestaande automatische afleiding. Daarna
# bekijk je ze met "wat weet je niet zeker" en bevestig of wijs je ze af met
# "bevestig N" / "wijs af N". Er komt niets in concepts.json dat jij niet
# bevestigt als "bevestigd"; een afwijzing blijft staan, dus een voorstel komt
# nooit terug.
#
# Zekerheid: een voorstel met een doelwoord dat Nova al kent krijgt 0.8, een
# voorstel met een nieuw doelwoord 0.7 (dat laatste is een gok op de vorm van de
# zin). "wat weet je niet zeker" toont de onzekerste eerst.
#
# Luistert op:
#   intent_definitie_voorstellen   {"aantal": int|None}

from datetime import datetime

from core.definitie_is_a import verzamel_voorstellen

STANDAARD_AANTAL = 10
MAX_AANTAL = 25
ZEKERHEID_BEKEND = 0.8
ZEKERHEID_NIEUW = 0.7


class DefinitieVoorstellen:
    def __init__(self, event_bus, sem=None):
        self.event_bus = event_bus
        self.sem = sem
        event_bus.subscribe("intent_definitie_voorstellen", self.on_voorstellen)
        event_bus.publish("module_loaded", {"name": "definitie_voorstellen"})

    def _zeg(self, tekst):
        self.event_bus.publish("layer4_response", {"text": tekst})

    def _store(self):
        return getattr(self.sem, "store", None)

    def on_voorstellen(self, data, event_type=None):
        store = self._store()
        if store is None:
            self._zeg("Ik kan nu niet bij mijn kennis, dus ik kan geen voorstellen klaarzetten.")
            return

        aantal = (data or {}).get("aantal") or STANDAARD_AANTAL
        aantal = max(1, min(int(aantal), MAX_AANTAL))

        voorstellen = verzamel_voorstellen(store.concepts)
        if not voorstellen:
            self._zeg("Ik zie geen definities meer waaruit ik een 'is een' kan afleiden.")
            return

        gezet = []
        for v in voorstellen:
            if len(gezet) >= aantal:
                break
            sense = self._zoek_sense(store, v["woord"], v["sense_id"])
            if sense is None:
                continue
            rel = {
                "type": "is_a",
                "target": v["doel"],
                "confidence": ZEKERHEID_BEKEND if v["bekend"] else ZEKERHEID_NIEUW,
                "source": "auto_extract",
                "status": "unverified",
                "created_at": datetime.utcnow().isoformat(),
            }
            # Punt 65: heeft het doelwoord maar 1 betekenis, dan staat die meteen vast.
            # Bij meerdere betekenissen kiest Kevin dat bij 'bevestig N met <nummer>'.
            if v.get("doel_sense_id"):
                rel["target_sense_id"] = v["doel_sense_id"]
            if store.add_auto_relation(v["woord"], sense, rel):
                gezet.append(v)

        if not gezet:
            self._zeg("Er is niets nieuws klaargezet.")
            return

        store.save()
        gezet_ids = {(v["woord"], v["sense_id"]) for v in gezet}
        rest = [v for v in voorstellen if (v["woord"], v["sense_id"]) not in gezet_ids]
        tekst = (f"Ik heb {len(gezet)} voorstellen uit definities klaargezet. "
                 "Typ 'wat weet je niet zeker' om ze te bekijken.")
        if rest:
            dubbel = sum(1 for v in rest if v["dubbelzinnig"])
            tekst += f" Daarna kan ik er nog ongeveer {len(rest)} klaarzetten"
            if dubbel:
                tekst += (f", waarvan {dubbel} met een doelwoord dat meerdere "
                          "betekenissen heeft (die komen als laatste)")
            tekst += "."
        self._zeg(tekst)

    @staticmethod
    def _zoek_sense(store, woord, sense_id):
        concept = store.get_concept(woord)
        if not concept:
            return None
        for sense in concept.get("senses", []):
            if sense.get("sense_id", woord) == sense_id and sense.get("status") != "rejected":
                return sense
        return None


def init_module(event_bus, sem=None):
    return DefinitieVoorstellen(event_bus, sem=sem)