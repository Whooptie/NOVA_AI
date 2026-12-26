# core/semantic.py

import json
import os
from datetime import datetime
from typing import List, Dict, Optional, Any
import re
import difflib

# Gedeelde stopwoordenlijst (5 oktober 2026), zie core/nl_stopwoorden.py.
from core.nl_stopwoorden import STOPWOORDEN

BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")
LOGS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "logs")
CONCEPTS_FILE = os.path.join(BASE, "concepts.json")
CONCEPTS_LOG = os.path.join(LOGS, "concepts.jsonl")


# ---------------------------------------------------------
# 1. ConceptStore – opslaglaag
# ---------------------------------------------------------
class ConceptStore:
    def __init__(self, concepts_file: str = CONCEPTS_FILE, log_file: str = CONCEPTS_LOG):
        self.concepts_file = concepts_file
        self.log_file = log_file
        os.makedirs(os.path.dirname(self.concepts_file), exist_ok=True)
        os.makedirs(os.path.dirname(self.log_file), exist_ok=True)
        self.concepts: Dict[str, Dict[str, Any]] = self._load()

    def _load(self) -> Dict[str, Any]:
        if os.path.exists(self.concepts_file):
            with open(self.concepts_file, "r", encoding="utf-8") as f:
                return json.load(f)
        return {}

    def save(self) -> None:
        """
        Atomische write (6 augustus 2026, ConceptStore.save()
        atomisch maken): schrijft eerst naar een tijdelijk bestand in
        DEZELFDE map (belangrijk -- os.replace() is enkel atomisch
        binnen hetzelfde bestandssysteem), en wisselt dat pas om naar
        het echte concepts.json met os.replace(). Die laatste stap is
        een enkele OS-niveau operatie: er bestaat geen tussentoestand
        waarin het bestand half geschreven is. Een crash/stroomuitval
        tijdens het schrijven naar het tijdelijke bestand laat het
        oude, intacte concepts.json gewoon ongemoeid staan -- voorheen
        (open(..., "w") direct op concepts.json zelf) leegde een
        onderbroken schrijfactie het HELE bestand, niet enkel de
        laatste wijziging.

        PID in de tijdelijke bestandsnaam zodat twee gelijktijdige
        save()-aanroepen (zou in Nova's huidige single-thread-
        schrijfpatroon niet mogen voorkomen, maar kost niets als
        extra veiligheid) elkaars tijdelijke bestand niet overschrijven.
        """
        tmp_pad = f"{self.concepts_file}.tmp{os.getpid()}"
        try:
            with open(tmp_pad, "w", encoding="utf-8") as f:
                json.dump(self.concepts, f, indent=2, ensure_ascii=False)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp_pad, self.concepts_file)
        except Exception:
            # Opruimen als het tijdelijke bestand wel aangemaakt werd
            # maar de write/replace zelf faalde (bv. schijf vol) --
            # anders blijft er een verweesd .tmp<pid>-bestand liggen.
            if os.path.exists(tmp_pad):
                try:
                    os.remove(tmp_pad)
                except OSError:
                    pass
            raise

    def _write_log(self, event_type: str, word: str, source: str, extra: dict = None) -> None:
        entry = {
            "timestamp": datetime.utcnow().isoformat(),
            "event_type": event_type,
            "word": word,
            "source": source
        }
        if extra:
            entry.update(extra)
        with open(self.log_file, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")

    def _append_audit(self, concept: Dict[str, Any], entry: Dict[str, Any], word: str = "") -> None:
        entry.setdefault("timestamp", datetime.utcnow().isoformat())
        concept.setdefault("audit_log", []).append(entry)
        # Ook naar het externe logbestand schrijven
        self._write_log(
            event_type=entry.get("event_type", "unknown"),
            word=word,
            source=entry.get("source", "system"),
            extra={k: v for k, v in entry.items() if k not in ("event_type", "source", "timestamp")}
        )

    def enige_betekenis(self, word: str) -> Optional[str]:
        """sense_id van het woord als het precies 1 echte (niet afgewezen, niet "unknown")
        betekenis heeft, anders None. Punt 65: bij zo'n doelwoord is meteen duidelijk welke
        betekenis een relatie bedoelt."""
        concept = self.get_concept((word or "").lower().strip())
        if not concept:
            return None
        echte = [
            s for s in concept.get("senses", [])
            if s.get("status") != "rejected"
            and s.get("definition") not in (None, "", "unknown")
            and s.get("sense_id")
        ]
        return echte[0]["sense_id"] if len(echte) == 1 else None

    def add_auto_relation(self, word: str, sense: Dict[str, Any], rel: Dict[str, Any]) -> bool:
        """Centrale schrijfroute voor relaties die NIET via add_relation()
        lopen (automatische bronnen: auto_extract, wikipedia).

        Doet wat die twee schrijvers vroeger elk zelf deden (dubbele
        doelwoorden overslaan, afgewezen doelwoorden dus ook) en schrijft
        er nu ook een audit-regel bij, in hetzelfde formaat als
        RelationEngine._audit_relation(). Slaat NIET zelf op: de aanroeper
        roept store.save() aan, zoals voorheen.

        Geeft True terug als de relatie is toegevoegd, anders False."""
        word = word.lower().strip()
        target = rel.get("target")
        if not target:
            return False
        if any(r.get("target") == target for r in sense.get("relations", [])):
            return False

        # Punt 65: heeft het doelwoord precies 1 betekenis, dan staat die meteen vast.
        if not rel.get("target_sense_id"):
            doel_sense = self.enige_betekenis(target)
            if doel_sense:
                rel["target_sense_id"] = doel_sense

        sense.setdefault("relations", []).append(rel)

        concept = self.concepts.get(word)
        if concept is not None:
            concept.setdefault("metadata", {})["updated_at"] = datetime.utcnow().isoformat()
            concept.setdefault("audit_log", []).append({
                "event_type": "relation_add",
                "source": rel.get("source", "auto"),
                "sense_id": sense.get("sense_id"),
                "relation": {
                    "type": rel.get("type"),
                    "target": rel.get("target"),
                    "confidence": rel.get("confidence"),
                },
                "timestamp": datetime.utcnow().isoformat()
            })
        return True

    def ensure_concept(self, word: str) -> Dict[str, Any]:
        word = word.lower().strip()
        if word not in self.concepts:
            now = datetime.utcnow().isoformat()
            self.concepts[word] = {
                "senses": [],
                "metadata": {
                    "created_at": now,
                    "updated_at": now,
                    "sources": [],
                    "last_used_at": None,
                    "usage_count": 0,
                    "confidence_history": []
                },
                "audit_log": []
            }
            self._append_audit(self.concepts[word], {
                "event_type": "concept_created",
                "source": "system",
                "new_value": {"word": word}
            }, word=word)
        return self.concepts[word]

    def get_concept(self, word: str) -> Optional[Dict[str, Any]]:
        return self.concepts.get(word.lower().strip())

    def has_concept(self, word: str) -> bool:
        return word.lower().strip() in self.concepts

    def search(self, query: str) -> list:
        query = query.lower().strip()
        return [w for w in self.concepts if query in w]

    def export_concept(self, word: str) -> dict | None:
        return self.concepts.get(word.lower().strip())

    def touch_concept(self, word: str, confidence: Optional[float] = None) -> None:
        concept = self.get_concept(word)
        if not concept:
            return
        now = datetime.utcnow().isoformat()
        meta = concept["metadata"]
        meta["updated_at"] = now
        meta["last_used_at"] = now
        meta["usage_count"] = meta.get("usage_count", 0) + 1
        if confidence is not None:
            meta["confidence_history"].append({
                "timestamp": now,
                "confidence": confidence
            })

# ---------------------------------------------------------
# Punt 60d (3 november 2026): afwijzingen op betekenis, niet enkel op
# exacte tekst. Bewust VOORZICHTIG: een te losse vergelijking zou ook
# goede nieuwe definities blokkeren ("lange" vs "korte" slagtanden
# scoren met difflib 0.89, "vier" vs "twee" poten 0.87), en een
# geblokkeerde definitie kan enkel via Kevins expliciete bevestiging
# terug. Daarom enkel deze twee gevallen:
#   1. "genormaliseerd": gelijk na kleine letters, zonder leestekens en
#      zonder lidwoorden (een/de/het) -- "Een huisdier." == "huisdier".
#   2. "spelfout": evenveel woorden, precies 1 woord verschilt, en dat
#      woord lijkt op het andere (difflib >= 0.85) -- "huisdeir".
# Alles wat verder gaat (synoniemen, herformuleringen) blijft bewust
# NIET automatisch gelijkgesteld; daarvoor is eerst meten nodig
# (punt 61).
# ---------------------------------------------------------
_DEFINITIE_LIDWOORDEN = {"een", "de", "het", "t"}
_SPELFOUT_DREMPEL = 0.85


def _definitie_tokens(tekst: str) -> list:
    tekst = (tekst or "").lower()
    tekst = re.sub(r"[^\w\s]", " ", tekst)
    return [w for w in tekst.split() if w not in _DEFINITIE_LIDWOORDEN]


def definitie_gelijkenis(a: str, b: str) -> Optional[str]:
    """
    Geeft "exact", "genormaliseerd" of "spelfout" als twee definities
    dezelfde betekenis lijken te hebben volgens de voorzichtige regels
    hierboven, anders None.
    """
    if a == b:
        return "exact"
    ta, tb = _definitie_tokens(a), _definitie_tokens(b)
    if not ta or not tb:
        return None
    if ta == tb:
        return "genormaliseerd"
    if len(ta) == len(tb):
        verschillend = [(x, y) for x, y in zip(ta, tb) if x != y]
        if len(verschillend) == 1:
            x, y = verschillend[0]
            if difflib.SequenceMatcher(None, x, y).ratio() >= _SPELFOUT_DREMPEL:
                return "spelfout"
    return None


# ---------------------------------------------------------
# 2. SenseEngine – senses per woord
# ---------------------------------------------------------
class SenseEngine:
    def __init__(self, store: ConceptStore):
        self.store = store

    def _next_sense_id(self, word: str, concept: Dict[str, Any]) -> str:
        existing = concept.get("senses", [])
        max_idx = 0
        for s in existing:
            sid = s.get("sense_id", "")
            if sid.startswith(word + "#"):
                try:
                    idx = int(sid.split("#", 1)[1])
                    max_idx = max(max_idx, idx)
                except ValueError:
                    continue
        return f"{word}#{max_idx + 1}"

    def _audit_sense(self, concept: Dict[str, Any], sense: Dict[str, Any],
                     event_type: str, source: str, old_value: Any = None, new_value: Any = None,
                     extra: Optional[Dict[str, Any]] = None) -> None:
        entry = {
            "event_type": event_type,
            "source": source,
            "sense_id": sense.get("sense_id"),
            "old_value": old_value,
            "new_value": new_value
        }
        if extra:
            entry.update(extra)
        entry["timestamp"] = datetime.utcnow().isoformat()
        concept.setdefault("audit_log", []).append(entry)

    def add_sense(self, word: str, definition: str,
                  source: str = "user", confidence: float = 1.0,
                  pos: Optional[str] = None) -> dict:

        word = word.lower().strip()
        concept = self.store.ensure_concept(word)
        senses = concept["senses"]

        # Deduplicatie
        for s in senses:
            if s.get("definition") == definition:
                # Bug #32-fix (8 augustus 2026): een sense met
                # status == "rejected" mag NOOIT stilzwijgend terug
                # "confirmed"/"unverified" worden zodra dezelfde
                # definitie-tekst opnieuw wordt aangeboden. Vroeger liep
                # dit hieronder gewoon door alsof er niets aan de hand
                # was — een eerder afgewezen feit kwam dan ongemerkt
                # terug. In plaats daarvan geven we hier een duidelijk
                # herkenbaar "blocked"-signaal terug en raken we de
                # sense zelf NIET aan. De aanroeper (TeachEngine.teach()
                # / wikipedia_teacher.py) beslist wat daarmee gebeurt:
                # bij source == "user" moet Kevin expliciet gevraagd
                # worden of hij het écht opnieuw wil bevestigen; bij elke
                # andere bron (auto/auto_extract/wikipedia) moet het
                # gewoon gemeld worden, nooit automatisch verwerkt.
                if s.get("status") == "rejected":
                    return {
                        "blocked": "rejected",
                        "sense": s,
                        "attempted_source": source,
                        "attempted_confidence": confidence,
                    }

                old_conf = s.get("confidence", 0)
                if confidence > old_conf:
                    s["confidence"] = confidence
                    self._audit_sense(concept, s, "confidence_update", source,
                                      old_value=old_conf, new_value=confidence)
                # Trust state (punt 3, 6 augustus 2026): een bevestiging
                # door Kevin ("user") mag een eerdere unverified-status
                # altijd overschrijven naar confirmed. Andersom nooit --
                # een latere auto/wikipedia-match mag een reeds door
                # Kevin bevestigde sense niet terugzetten naar unverified.
                if source == "user":
                    s["status"] = "confirmed"
                elif "status" not in s:
                    s["status"] = "unverified"
                if source not in concept["metadata"]["sources"]:
                    concept["metadata"]["sources"].append(source)
                self.store.touch_concept(word, s.get("confidence"))
                self.store.save()
                return s

        # Punt 60d (3 november 2026): een afgewezen definitie komt ook
        # niet terug als ze enkel anders getypt is (hoofdletters,
        # leestekens, lidwoorden) of een spelfout bevat. Zelfde
        # "blocked"-signaal als hierboven; "match" zegt waarom.
        for s in senses:
            if s.get("status") == "rejected" and s.get("definition") != "unknown":
                match = definitie_gelijkenis(s.get("definition"), definition)
                if match:
                    return {
                        "blocked": "rejected",
                        "sense": s,
                        "attempted_source": source,
                        "attempted_confidence": confidence,
                        "match": match,
                    }

        # Unknown upgraden
        for s in senses:
            if s.get("definition") == "unknown":
                old_def = s.get("definition")
                s["definition"] = definition
                s["source"] = source
                s["confidence"] = confidence
                s["pos"] = pos
                # Trust state (punt 3, 6 augustus 2026): status volgt de
                # bron van deze upgrade -- zie deduplicatie-tak hierboven.
                s["status"] = "confirmed" if source == "user" else "unverified"
                concept["metadata"]["updated_at"] = datetime.utcnow().isoformat()
                self._audit_sense(concept, s, "sense_upgrade", source,
                                  old_value=old_def, new_value=definition)
                self.store.touch_concept(word, s.get("confidence"))
                self.store.save()
                return s

        # Nieuwe sense
        sense_id = self._next_sense_id(word, concept)
        new_sense = {
            "sense_id": sense_id,
            "definition": definition,
            "pos": pos,
            "examples": [],
            "relations": [],
            "source": source,
            "confidence": confidence,
            # Trust state (punt 3, 6 augustus 2026): status volgt de bron
            # -- "user" (teach()) is meteen bevestigd, alle andere bronnen
            # (auto, auto_extract, wikipedia) starten als unverified totdat
            # Kevin ze zelf bevestigt of afwijst (zie punt 1/2, later).
            "status": "confirmed" if source == "user" else "unverified",
            "audit_log": []
        }
        senses.append(new_sense)
        concept["metadata"]["updated_at"] = datetime.utcnow().isoformat()
        if source not in concept["metadata"]["sources"]:
            concept["metadata"]["sources"].append(source)
        self._audit_sense(concept, new_sense, "sense_created", source,
                          old_value=None, new_value=definition)
        self.store.touch_concept(word, confidence)
        self.store.save()
        return new_sense

    def upgrade_unknown_sense(self, word: str, definition: str,
                               source: str = "user", confidence: float = 1.0) -> dict | None:
        word = word.lower().strip()
        concept = self.store.get_concept(word)
        if not concept:
            return None

        # Bug #47-fix (24 oktober 2026): ook DIT pad moet een eerder
        # afgewezen definitie blokkeren. Vroeger checkte alleen
        # add_sense() op status == "rejected"; maar teach() en
        # wikipedia_teacher.py roepen EERST deze methode aan. Had het
        # woord een "unknown"-placeholder (bv. via auto_learn bij een
        # meervoud), dan werd die placeholder meteen de weerlegde
        # definitie als "confirmed" en kwam add_sense()'s guard nooit
        # aan bod. Zelfde "blocked"-signaal als add_sense(), zodat de
        # aanroepers het op dezelfde manier afhandelen.
        for s in concept["senses"]:
            if s.get("status") == "rejected" and s.get("definition") != "unknown":
                match = definitie_gelijkenis(s.get("definition"), definition)
                if match:
                    return {
                        "blocked": "rejected",
                        "sense": s,
                        "attempted_source": source,
                        "attempted_confidence": confidence,
                        "match": match,
                    }

        for s in concept["senses"]:
            if s.get("definition") == "unknown":
                old_def = s["definition"]
                s["definition"] = definition
                s["source"] = source
                s["confidence"] = confidence
                # Trust state (punt 3, 6 augustus 2026), uitgebreid voor
                # Bug #32-fix (8 augustus 2026): status volgt nu de
                # daadwerkelijk meegegeven source i.p.v. altijd "user"
                # aan te nemen. Dit maakt het mogelijk dat
                # wikipedia_teacher.py deze methode met source="wikipedia"
                # aanroept en meteen de juiste status ("unverified")
                # krijgt, zonder dat een aparte, foutgevoelige
                # achteraf-correctie nog nodig is.
                s["status"] = "confirmed" if source == "user" else "unverified"
                concept["metadata"]["updated_at"] = datetime.utcnow().isoformat()
                self._audit_sense(concept, s, "sense_upgrade", source,
                                  old_value=old_def, new_value=definition)
                self.store.touch_concept(word, s.get("confidence"))
                self.store.save()
                return s
        return None

    # ---------------------------------------------------------
    # Verwijderpad (punt 1, 6 augustus 2026) — reject = tombstone,
    # hard_delete = fysiek verwijderen. Zie find_contradictions()/
    # reasoning-laag verderop, die "rejected" overal negeert.
    # ---------------------------------------------------------
    def reject_sense(self, word: str, sense_id: str, reason: str = "") -> dict | None:
        """
        Markeert een sense als afgewezen (tombstone). De sense blijft
        in concepts.json staan -- enkel status verandert naar
        "rejected" en de reden/tijdstip komen in de audit_log. De
        reasoning-laag (get_best_definition, get_relations via
        RelationEngine, is_a_chained, find_contradictions, ...)
        negeert voortaan alles met status "rejected".

        Geeft de sense terug bij succes, None als het woord of de
        sense_id niet bestaat.
        """
        word = word.lower().strip()
        concept = self.store.get_concept(word)
        if not concept:
            return None

        for s in concept.get("senses", []):
            if s.get("sense_id") == sense_id:
                old_status = s.get("status")
                s["status"] = "rejected"
                concept["metadata"]["updated_at"] = datetime.utcnow().isoformat()
                self._audit_sense(concept, s, "sense_rejected", "user",
                                  old_value=old_status, new_value="rejected",
                                  extra={"reason": reason} if reason else None)
                self.store.save()
                return s
        return None

    def hard_delete_sense(self, word: str, sense_id: str) -> bool:
        """
        Verwijdert een sense fysiek uit concepts.json. Enkel toegestaan
        als de sense al status "rejected" heeft (guard) -- zo blijft
        er altijd eerst een tombstone/audit-spoor voordat iets echt
        verdwijnt. Bedoeld voor pure ruis (bv. een interjectie die
        nooit een concept had moeten worden), niet voor het gewone
        afwijzen van een foute bewering (dat is reject_sense()).

        Geeft True terug bij succesvol verwijderen, False als het
        woord/de sense niet bestaat of niet eerst afgewezen was.
        """
        word = word.lower().strip()
        concept = self.store.get_concept(word)
        if not concept:
            return False

        senses = concept.get("senses", [])
        for i, s in enumerate(senses):
            if s.get("sense_id") == sense_id:
                if s.get("status") != "rejected":
                    return False  # guard: eerst reject_sense(), dan pas dit
                verwijderde_sense = senses.pop(i)
                concept["metadata"]["updated_at"] = datetime.utcnow().isoformat()
                # Audit-entry op CONCEPT-niveau (niet sense-niveau, want
                # de sense zelf bestaat zo meteen niet meer om naar te
                # verwijzen) -- bewaart wat er precies verdween.
                self.store._append_audit(concept, {
                    "event_type": "sense_hard_deleted",
                    "source": "user",
                    "sense_id": sense_id,
                    "old_value": verwijderde_sense.get("definition"),
                    "new_value": None,
                }, word=word)
                self.store.save()
                return True
        return False

    def reject_concept(self, word: str, reason: str = "") -> int:
        """
        Zet ALLE senses van een concept op status "rejected" in één
        keer -- bv. als een heel woord verzonnen/ruis bleek te zijn
        (zoals 'oei', een interjectie die nooit een concept had moeten
        worden), i.p.v. senses een voor een te moeten weerleggen.

        Relaties eronder hoeven niet apart aangepast te worden: zodra
        de sense zelf status "rejected" heeft, negeert get_relations()
        (RelationEngine) toch al ALLES eronder, ongeacht de eigen
        status van de relatie zelf.

        Geeft het aantal senses terug dat effectief aangepast is (0
        als het woord niet bestaat, of als alle senses al rejected
        waren).
        """
        word = word.lower().strip()
        concept = self.store.get_concept(word)
        if not concept:
            return 0

        aangepast = 0
        for s in concept.get("senses", []):
            if s.get("status") != "rejected":
                old_status = s.get("status")
                s["status"] = "rejected"
                self._audit_sense(concept, s, "sense_rejected", "user",
                                  old_value=old_status, new_value="rejected",
                                  extra={"reason": reason} if reason else None)
                aangepast += 1

        if aangepast:
            concept["metadata"]["updated_at"] = datetime.utcnow().isoformat()
            self.store.save()
        return aangepast

    def hard_delete_concept(self, word: str) -> bool:
        """
        Verwijdert een heel concept-record fysiek uit concepts.json.
        Guard: mag alleen als ALLE senses van dit concept al status
        "rejected" hebben (dus eerst reject_concept(), of losse
        reject_sense()-aanroepen voor elke sense).

        Geeft True terug bij succesvol verwijderen, False als het
        woord niet bestaat of nog niet-afgewezen senses heeft.
        """
        word = word.lower().strip()
        concept = self.store.get_concept(word)
        if not concept:
            return False

        senses = concept.get("senses", [])
        if any(s.get("status") != "rejected" for s in senses):
            return False  # guard: eerst reject_concept(), dan pas dit

        del self.store.concepts[word]
        # Geen audit-entry meer binnen het concept zelf mogelijk (het
        # bestaat niet meer) -- wel naar het externe logbestand, zodat
        # er alsnog een spoor blijft van WAT er verdween en WANNEER.
        self.store._write_log(
            event_type="concept_hard_deleted",
            word=word,
            source="user",
            extra={"aantal_senses_verwijderd": len(senses)}
        )
        self.store.save()
        return True

    def get_senses(self, word: str) -> list[dict]:
        concept = self.store.get_concept(word)
        if not concept:
            return []
        return concept.get("senses", [])

    # ---------------------------------------------------------
    # Temporal Semantics, Fase 9.1 (ontstaansjaar per woord)
    #
    # Het jaar wordt opgeslagen als optioneel veld "ontstaan" OP DE SENSE
    # zelf (geen aparte opslag), zodat tombstone/hard-delete, trust-state
    # en het audit-log automatisch blijven werken.
    # ---------------------------------------------------------
    def set_ontstaan(self, word: str, jaar: int, source: str = "user") -> dict:
        """
        Slaat het ontstaansjaar op bij de eerste niet-afgewezen sense van
        het woord (bestaat die niet, dan wordt een 'unknown'-sense gemaakt).
        Geeft {"jaar": nieuw, "oud": vorig_jaar_of_None} terug.
        Een nieuwe waarde overschrijft een oude; de oude blijft in het audit-log.
        """
        word = word.lower().strip()
        concept = self.store.ensure_concept(word)

        sense = None
        for s in concept["senses"]:
            if s.get("status") != "rejected":
                sense = s
                break
        if sense is None:
            sense = self.add_sense(word, "unknown", source=source, confidence=1.0)
            if sense.get("blocked"):
                sense = None
        if sense is None:
            return {"jaar": None, "oud": None, "blocked": True}

        oud_dict = sense.get("ontstaan")
        oud = oud_dict.get("jaar") if oud_dict else None
        sense["ontstaan"] = {
            "jaar": int(jaar),
            "bron": source,
            "status": "confirmed" if source == "user" else "unverified",
        }
        self._audit_sense(concept, sense, "ontstaan_set", source,
                          old_value=oud, new_value=int(jaar))
        concept["metadata"]["updated_at"] = datetime.utcnow().isoformat()
        self.store.save()
        return {"jaar": int(jaar), "oud": oud}

    def get_ontstaan(self, word: str) -> dict | None:
        """Geeft {"jaar", "bron", "status"} van de eerste niet-afgewezen sense die er een heeft, anders None."""
        for s in self.get_senses(word):
            if s.get("status") == "rejected":
                continue
            o = s.get("ontstaan")
            if o and o.get("jaar") is not None:
                return dict(o)
        return None

    # ---------------------------------------------------------
    # Temporal Semantics, Fase 9.2 (periodes per woord)
    #
    # Een periode is {"van": int, "tot": int | None, "label": str,
    # "bron": str, "status": str}. tot == None betekent "tot nu" (open).
    # Ze staan in sense["periodes"], op dezelfde sense als "ontstaan".
    # Periodes van hetzelfde woord mogen elkaar NIET overlappen.
    # ---------------------------------------------------------
    _OPEN_EINDE = 9999

    def _tijd_sense(self, word: str, maak: bool = False):
        """De sense die de tijdsdata draagt: eerste niet-afgewezen sense met 'ontstaan' of 'periodes', anders de eerste niet-afgewezen sense."""
        word = word.lower().strip()
        concept = self.store.ensure_concept(word) if maak else self.store.get_concept(word)
        if not concept:
            return None, None
        echte = [s for s in concept["senses"] if s.get("status") != "rejected"]
        for s in echte:
            if s.get("ontstaan") or s.get("periodes"):
                return concept, s
        if echte:
            return concept, echte[0]
        if maak:
            sense = self.add_sense(word, "unknown", source="user", confidence=1.0)
            if sense.get("blocked"):
                return concept, None
            return concept, sense
        return concept, None

    def _einde(self, periode: dict) -> int:
        return periode["tot"] if periode.get("tot") is not None else self._OPEN_EINDE

    def add_periode(self, word: str, van: int, tot, label: str, source: str = "user") -> dict:
        """
        Voegt een periode toe. Mogelijke uitkomsten (altijd een dict):
          {"ok": True, "periode": {...}}               nieuw opgeslagen
          {"bestaat": True, "periode": {...}}          exact dezelfde periode stond er al
          {"gesloten": True, "periode": {...}}         open periode kreeg een eindjaar
          {"conflict": {...}}                          overlapt met een bestaande periode
          {"voor_ontstaan": jaar}                      begint vóór het ontstaansjaar
          {"fout": "tekst"}                            ongeldige invoer
        """
        van = int(van)
        tot = None if tot is None else int(tot)
        label = label.strip()
        if not label:
            return {"fout": "geen label"}
        if tot is not None and tot < van:
            return {"fout": "einde voor begin"}

        concept, sense = self._tijd_sense(word, maak=True)
        if sense is None:
            return {"fout": "geen bruikbare betekenis"}

        ontstaan = sense.get("ontstaan")
        if ontstaan and van < ontstaan["jaar"]:
            return {"voor_ontstaan": ontstaan["jaar"]}

        periodes = sense.setdefault("periodes", [])
        nieuw_einde = tot if tot is not None else self._OPEN_EINDE

        for p in periodes:
            zelfde_label = p["label"].lower() == label.lower()
            if p["van"] == van and p.get("tot") == tot and zelfde_label:
                return {"bestaat": True, "periode": dict(p)}
            # Een open periode afsluiten: zelfde begin + zelfde label, nu mét eindjaar.
            if p["van"] == van and p.get("tot") is None and tot is not None and zelfde_label:
                oud = dict(p)
                p["tot"] = tot
                self._audit_sense(concept, sense, "periode_closed", source,
                                  old_value=oud, new_value=dict(p))
                concept["metadata"]["updated_at"] = datetime.utcnow().isoformat()
                self.store.save()
                return {"gesloten": True, "periode": dict(p)}

        for p in periodes:
            if van <= self._einde(p) and p["van"] <= nieuw_einde:
                return {"conflict": dict(p)}

        periode = {
            "van": van,
            "tot": tot,
            "label": label,
            "bron": source,
            "status": "confirmed" if source == "user" else "unverified",
        }
        periodes.append(periode)
        periodes.sort(key=lambda x: x["van"])
        self._audit_sense(concept, sense, "periode_added", source,
                          old_value=None, new_value=dict(periode))
        concept["metadata"]["updated_at"] = datetime.utcnow().isoformat()
        self.store.save()
        return {"ok": True, "periode": dict(periode)}

    def get_periodes(self, word: str) -> list:
        """Alle periodes van het woord, gesorteerd op beginjaar (lege lijst als er geen zijn)."""
        concept, sense = self._tijd_sense(word)
        if not sense:
            return []
        return [dict(p) for p in sorted(sense.get("periodes", []), key=lambda x: x["van"])]

    def get_periode_in(self, word: str, jaar: int):
        """De periode die het gegeven jaar omvat, of None."""
        for p in self.get_periodes(word):
            if p["van"] <= jaar <= self._einde(p):
                return p
        return None

    def clear_periodes(self, word: str, source: str = "user") -> int:
        """Wist alle periodes van het woord (ontstaansjaar blijft). Geeft het aantal gewiste periodes terug; oude waarden blijven in het audit-log."""
        concept, sense = self._tijd_sense(word)
        if not sense or not sense.get("periodes"):
            return 0
        oud = [dict(p) for p in sense["periodes"]]
        sense["periodes"] = []
        self._audit_sense(concept, sense, "periodes_cleared", source,
                          old_value=oud, new_value=[])
        concept["metadata"]["updated_at"] = datetime.utcnow().isoformat()
        self.store.save()
        return len(oud)

    # ---------------------------------------------------------
    # Temporal Semantics, Fase 9.3 (omgekeerd: welke woorden ontstonden wanneer)
    # ---------------------------------------------------------
    def get_all_ontstaan(self) -> list:
        """
        Alle woorden met een ontstaansjaar, als [{"word", "jaar"}], gesorteerd op
        jaar en dan op woord. Per woord telt de eerste niet-afgewezen sense met
        een jaar. (Hard-verwijderde concepten staan niet meer in de store.)
        """
        resultaat = []
        for word, concept in self.store.concepts.items():
            for s in concept.get("senses", []):
                if s.get("status") == "rejected":
                    continue
                o = s.get("ontstaan")
                if o and o.get("jaar") is not None:
                    resultaat.append({"word": word, "jaar": o["jaar"]})
                    break
        resultaat.sort(key=lambda r: (r["jaar"], r["word"]))
        return resultaat

    def get_best_definition(self, word: str, context_words: list[str] | None = None) -> str | None:
        senses = self.get_senses(word)
        # Verwijderpad (punt 1/2, 6 augustus 2026): een afgewezen sense
        # mag nooit meer als "het beste antwoord" naar buiten komen --
        # get_senses() zelf blijft hem tonen (transparantie, bv. voor
        # concept_overview.py), maar deze reasoning-query niet.
        real_senses = [
            s for s in senses
            if s.get("definition") != "unknown" and s.get("status") != "rejected"
        ]
        if not real_senses:
            return None

        # Bug #10-fix: als er context_words zijn meegegeven, proberen we
        # eerst via signaalwoorden de juiste sense te herkennen (bv.
        # "wat is python, is dat een gevaarlijk dier?" -> python#2).
        # Geen context, of geen duidelijke match -> val terug op het
        # oude gedrag (hoogste confidence), exact zoals voorheen.
        if context_words:
            sense_id = self.detect_sense(word, context_words)
            if sense_id:
                for s in real_senses:
                    if s.get("sense_id") == sense_id:
                        return s.get("definition")

        best = max(real_senses, key=lambda s: s.get("confidence", 0))
        return best.get("definition")

    def detect_sense(self, word: str, context_words: list[str]) -> str | None:
        """
        Bepaalt welke sense van een meerduidig woord bedoeld is, op basis
        van de andere woorden in de zin (context_words).

        Werkt puur symbolisch via 'signaalwoorden' die per sense in
        concepts.json staan (bv. python#2 heeft signaalwoorden als
        "slang", "dier", "prooi"). Geen ML/LLM.

        Geeft terug:
        - None als het woord geen concept is, geen senses heeft, of maar
          1 sense heeft (dan is er toch niets te kiezen)
        - None bij een gelijke stand (geen duidelijke winnaar) of als
          geen enkele sense signaalwoorden heeft ingevuld
        - anders: de sense_id (bv. "python#2") van de sense met de meeste
          treffers in de context_words
        """
        senses = self.get_senses(word)
        # Verwijderpad (punt 1/2, 6 augustus 2026): een afgewezen sense
        # mag niet als disambiguatie-kandidaat voorgesteld worden.
        real_senses = [
            s for s in senses
            if s.get("definition") != "unknown" and s.get("status") != "rejected"
        ]

        if len(real_senses) <= 1:
            return None  # Niets om te disambigueren

        context_set = set(context_words)

        scores = []
        for s in real_senses:
            signaalwoorden = s.get("signaalwoorden", [])
            if not signaalwoorden:
                continue
            aantal_treffers = len(context_set & set(signaalwoorden))
            if aantal_treffers > 0:
                scores.append((s["sense_id"], aantal_treffers))

        if not scores:
            return None  # Geen enkele match

        scores.sort(key=lambda x: x[1], reverse=True)

        # Bij een gelijke stand tussen de top-2 is er geen duidelijke
        # winnaar — dan laten we het bewust aan None, zodat de aanroeper
        # (Layer 1 / get_meaning) op de bestaande fallback terugvalt.
        if len(scores) > 1 and scores[0][1] == scores[1][1]:
            return None

        return scores[0][0]

    # Werkpunt 6 (15 augustus 2026): onregelmatige Nederlandse
    # werkwoordsvormen die GEEN enkele reguliere regel volgen (dus
    # niet via de klinkerverdubbelingsregel/vervoeging-afkappingen
    # hieronder te vinden zijn). Vaste, symbolische lookup-tabel --
    # zelfde aanpak als TeachEngine.IRREGULAR_PLURALS hieronder in dit
    # bestand. Bewust beperkt tot de meest voorkomende/hoogfrequente
    # basiswerkwoorden (~tegenwoordige tijd enkelvoud, verleden tijd
    # enkelvoud/meervoud, voltooid deelwoord waar dat vaak voorkomt in
    # spreektaal) -- geen poging tot volledige dekking van alle
    # Nederlandse sterke werkwoorden, dat zou honderden ingangen vergen
    # voor afnemende praktische winst. Uitbreidbaar: gewoon een regel
    # toevoegen zodra Kevin een gemist woord tegenkomt.
    IRREGULAR_VERBS = {
        # zijn
        "ben": "zijn", "bent": "zijn", "is": "zijn", "zijn": "zijn",
        "was": "zijn", "waren": "zijn", "geweest": "zijn",
        # hebben
        "heb": "hebben", "hebt": "hebben", "heeft": "hebben",
        "had": "hebben", "hadden": "hebben", "gehad": "hebben",
        # gaan
        "ga": "gaan", "gaat": "gaan", "ging": "gaan", "gingen": "gaan",
        "gegaan": "gaan",
        # staan
        "sta": "staan", "staat": "staan", "stond": "staan",
        "stonden": "staan", "gestaan": "staan",
        # doen
        "doe": "doen", "doet": "doen", "deed": "doen", "deden": "doen",
        "gedaan": "doen",
        # zien
        "zie": "zien", "ziet": "zien", "zag": "zien", "zagen": "zien",
        "gezien": "zien",
        "kom": "komen", "komt": "komen", "kwam": "komen",
        "kwamen": "komen", "gekomen": "komen",
        # kunnen/mogen/moeten/willen/zullen (modale werkwoorden)
        "kan": "kunnen", "kun": "kunnen", "kunt": "kunnen",
        "kon": "kunnen", "konden": "kunnen", "gekund": "kunnen",
        "mag": "mogen", "mocht": "mogen", "mochten": "mogen",
        "gemogen": "mogen",
        "moet": "moeten", "moest": "moeten", "moesten": "moeten",
        "gemoeten": "moeten",
        "wil": "willen", "wilt": "willen", "wilde": "willen",
        "wou": "willen", "wilden": "willen", "gewild": "willen",
        "zal": "zullen", "zult": "zullen", "zou": "zullen",
        "zouden": "zullen",
        # geven/nemen/vinden/spreken/schrijven/lezen (vaak gebruikt)
        "geef": "geven", "geeft": "geven", "gaf": "geven",
        "gaven": "geven", "gegeven": "geven",
        "neem": "nemen", "neemt": "nemen", "nam": "nemen",
        "namen": "nemen", "genomen": "nemen",
        "vind": "vinden", "vindt": "vinden", "vond": "vinden",
        "vonden": "vinden", "gevonden": "vinden",
        "spreek": "spreken", "spreekt": "spreken", "sprak": "spreken",
        "spraken": "spreken", "gesproken": "spreken",
        "schrijf": "schrijven", "schrijft": "schrijven",
        "schreef": "schrijven", "schreven": "schrijven",
        "geschreven": "schrijven",
        "lees": "lezen", "leest": "lezen", "las": "lezen",
        "lazen": "lezen", "gelezen": "lezen",
        # lopen/vragen/eten/drinken/liggen/zitten
        "loop": "lopen", "loopt": "lopen", "liep": "lopen",
        "liepen": "lopen", "gelopen": "lopen",
        "vraag": "vragen", "vraagt": "vragen", "vroeg": "vragen",
        "vroegen": "vragen", "gevraagd": "vragen",
        "eet": "eten", "at": "eten", "aten": "eten", "gegeten": "eten",
        "drink": "drinken", "drinkt": "drinken", "dronk": "drinken",
        "dronken": "drinken", "gedronken": "drinken",
        "lig": "liggen", "ligt": "liggen", "lag": "liggen",
        "lagen": "liggen", "gelegen": "liggen",
        "zit": "zitten", "zat": "zitten", "zaten": "zitten",
        "gezeten": "zitten",
        # denken/brengen/kopen/zoeken (kv-t patroon, vaak in spreektaal)
        "denk": "denken", "denkt": "denken", "dacht": "denken",
        "dachten": "denken", "gedacht": "denken",
        "breng": "brengen", "brengt": "brengen", "bracht": "brengen",
        "brachten": "brengen", "gebracht": "brengen",
        "koop": "kopen", "koopt": "kopen", "kocht": "kopen",
        "kochten": "kopen", "gekocht": "kopen",
        "zoek": "zoeken", "zoekt": "zoeken", "zocht": "zoeken",
        "zochten": "zoeken", "gezocht": "zoeken",
    }

    def detect_pos(self, word: str) -> str:
        w = word.lower().strip()

        concept = self.store.get_concept(w)
        if concept:
            senses = concept.get("senses", [])
            real = [s for s in senses if s.get("definition") != "unknown"]
            if real and real[0].get("pos"):
                return real[0]["pos"]

        # Werkpunt 6 (15 augustus 2026): onregelmatige werkwoordsvormen
        # eerst checken, VOOR de klinkerverdubbelingslogica hieronder --
        # deze vormen volgen geen enkele regel (dat is precies waarom ze
        # "onregelmatig" heten), dus moeten via een directe lookup.
        if w in self.IRREGULAR_VERBS:
            return "verb"

        if w.endswith("en") and len(w) > 3:
            stem = w[:-2]
            if self.store.has_concept(stem):
                return "noun"

        infinitives = {
            "lopen", "werken", "spelen", "maken", "doen", "zien", "gaan",
            "komen", "blijven", "eten", "drinken", "schrijven", "lezen",
            "vinden", "spreken", "kijken", "denken", "geven", "nemen",
            "vragen", "zeggen", "weten", "kennen", "willen", "kunnen",
            "moeten", "helpen", "spelen", "praten",
        }
        if w in infinitives:
            return "verb"

        # Bugfix (27 juli 2026): vervoegde werkwoordsvormen (bv. "drink",
        # "speel", "vind" -- ik-vorm van "drinken"/"spelen"/"vinden")
        # werden hier voorheen niet herkend, want deze lijst checkte
        # enkel de kale INFINITIEF. Een niet-herkende vervoegde vorm
        # viel daardoor door naar de "noun"-default hieronder, en
        # auto_learn() sloeg het dan ten onrechte op als zelfstandig
        # naamwoord. Nu wordt ELKE veelvoorkomende vervoegingsuitgang
        # ("t", "en", "de", "den", "d") van het woord afgehaald en
        # gecombineerd met de twee gangbare infinitief-uitgangen
        # ("en"/"n") gecheckt tegen dezelfde infinitieven-set hierboven
        # -- geen nieuwe woordenlijst, enkel een bredere match op de
        # lijst die al bestond. Blijft bewust simpel/symbolisch: geen
        # volledige vervoegingsgrammatica, enkel de meest voorkomende
        # patronen (ik/jij/hij-vorm, verleden tijd).
        #
        # BUGFIX-VERVOLG (27 juli 2026): eerste versie van deze fix
        # miste nog "speel" (en soortgelijke: "loop", "maak", ...) --
        # de Nederlandse spellingsregel dat een lange klinker in de
        # ik-vorm ENKEL verdubbeld wordt als er geen uitgang volgt
        # (speel -> spelen, niet "speelen") werd nog niet gedekt. Nu
        # wordt bij een stam die eindigt op medeklinker + dubbele
        # klinker ("ee"/"oo"/"uu") ook de ENKELVOUDIGE klinkervorm
        # geprobeerd ("speel" -> "spel", dan "spel"+"en" = "spelen").
        vervoeging_afkappingen = ("den", "de", "en", "t", "d", "")
        kandidaat_stammen = {w}
        for afkapping in vervoeging_afkappingen:
            if afkapping and w.endswith(afkapping):
                kandidaat_stammen.add(w[: -len(afkapping)])

        for stam in kandidaat_stammen:
            for infinitief_uitgang in ("en", "n"):
                if stam + infinitief_uitgang in infinitives:
                    return "verb"

            # Klinkerverdubbelingsregel: medeklinker + dubbele klinker
            # (ee/oo/uu) aan het einde van de stam -> probeer ook de
            # enkelvoudige klinkervorm (speel -> spel, loop -> lop).
            if (
                len(stam) >= 3
                and stam[-1] not in "aeiou"
                and stam[-2] == stam[-3]
                and stam[-2] in "aeou"
            ):
                korte_stam = stam[:-2] + stam[-1]
                for infinitief_uitgang in ("en", "n"):
                    if korte_stam + infinitief_uitgang in infinitives:
                        return "verb"

        if w.endswith("lijk") or w.endswith("ig") or w.endswith("isch"):
            return "adj"

        # Bugfix (27 juli 2026): veelvoorkomende bijwoorden/voorzetsels/
        # functiewoorden die GEEN zelfstandig naamwoord zijn, maar door
        # de "noun"-default hieronder toch als concept werden aan-
        # gemaakt (bv. "graag", "heel", "snel", "aan"). Zelfde soort
        # vaste, symbolische stopwoordenlijst als RelationParser.
        # STOPWOORDEN (semantic.py) en response_pipeline.py's eigen
        # stopwoorden-set -- hier specifiek gericht op woordsoort i.p.v.
        # relatie-ruis. Geeft bewust geen "noun"/"verb" terug voor deze
        # woorden; "function" signaleert aan de aanroeper (auto_learn())
        # dat dit woord niet als zelfstandig naamwoord-concept hoort.
        FUNCTIEWOORDEN = {
            "graag", "heel", "snel", "aan", "even", "helemaal", "hoor",
            "warm", "welke", "waarop", "waarin", "waaruit", "waardoor",
            "waarvoor", "toch", "wel", "niet", "ook", "nog", "al",
            "misschien", "gewoon", "zeker", "eigenlijk", "samen",
            # Aanvulling (15 augustus 2026, live gevonden bijvangst
            # tijdens het testen van werkpunt 6): tijdsbijwoorden
            # werden nog niet gedekt -- "gisteren" werd bv. als los,
            # betekenisloos noun-concept aangemaakt via de fallback-
            # route (_auto_learn_from_sentence()), ondanks dat het
            # taalkundig geen zelfstandig naamwoord is.
            "gisteren", "vandaag", "morgen", "eergisteren",
            "overmorgen", "straks", "zojuist", "onlangs", "vroeger",
            "later", "nu", "meteen", "weldra", "binnenkort",
        }
        # 5 oktober 2026: ook elk woord uit de gedeelde stopwoordenlijst
        # (core/nl_stopwoorden.py) is een functiewoord. Zo weigert
        # TeachEngine.auto_learn() stopwoorden voor ELKE aanroeper, niet
        # enkel voor response_pipeline.py's eigen filter -- voorheen viel
        # bv. "wat"/"hoe"/"over" hier door naar de "noun"-default.
        # Bestaande concepten met een echte pos worden hierdoor niet
        # geraakt: die worden helemaal bovenaan al teruggegeven.
        if w in FUNCTIEWOORDEN or w in STOPWOORDEN:
            return "function"

        return "noun"


# ---------------------------------------------------------
# 3. RelationEngine – relaties tussen concepten
# ---------------------------------------------------------
class RelationEngine:
    def __init__(self, store: ConceptStore, sense_engine: SenseEngine):
        self.store = store
        self.sense_engine = sense_engine

    def _audit_relation(self, concept: Dict[str, Any], sense: Dict[str, Any],
                        rel: Dict[str, Any], event_type: str = "relation_add") -> None:
        entry = {
            "event_type": event_type,
            "source": rel.get("source", "user"),
            "sense_id": sense.get("sense_id"),
            "relation": {
                "type": rel.get("type"),
                "target": rel.get("target"),
                "confidence": rel.get("confidence"),
            },
            "timestamp": datetime.utcnow().isoformat()
        }
        concept.setdefault("audit_log", []).append(entry)

    def add_relation(self, subject: str, relation_type: str,
                     target: str, sense_id: Optional[str] = None,
                     source: str = "user", confidence: float = 1.0,
                     target_sense_id: Optional[str] = None) -> bool:

        subject = subject.lower().strip()
        target = target.lower().strip()

        concept = self.store.ensure_concept(subject)
        senses = concept["senses"]

        # Sense kiezen
        if sense_id:
            sense = next((s for s in senses if s["sense_id"] == sense_id), None)
            if not sense:
                return False
        else:
            real_senses = [s for s in senses if s.get("definition") != "unknown" and s.get("status") != "rejected"]
            if real_senses:
                sense = max(real_senses, key=lambda s: s.get("confidence", 0))
            else:
                sense = senses[0] if senses else self.sense_engine.add_sense(
                    subject, "unknown", source="auto", confidence=0.1
                )

        # Duplicate check
        for rel in sense["relations"]:
            if rel["type"] == relation_type and rel["target"] == target:
                self.store.save()
                return False

        rel_obj = {
            "type": relation_type,
            "target": target,
            "confidence": confidence,
            "source": source,
            # Trust state (punt 3, 6 augustus 2026; source-parameter
            # toegevoegd 13 augustus 2026): zelfde regel als
            # SenseEngine.add_sense() -- een bevestiging door Kevin
            # ("user") is confirmed, elke andere bron (auto,
            # auto_extract, wikipedia, ...) is unverified. Bestaande
            # aanroepers die geen source meegeven vallen terug op de
            # default "user", dus hun gedrag verandert niet.
            "status": "confirmed" if source == "user" else "unverified",
            "created_at": datetime.utcnow().isoformat()
        }
        # Punt 65 (26 december 2026): welke betekenis van het doelwoord bedoeld is
        # (bv. "ruimte#1"). Optioneel; oude relaties zonder dit veld blijven werken.
        # Heeft het doelwoord precies 1 betekenis en is er niets meegegeven, dan vult
        # Nova die zelf in.
        if not target_sense_id:
            target_sense_id = self.store.enige_betekenis(target)
        if target_sense_id:
            rel_obj["target_sense_id"] = target_sense_id
        sense["relations"].append(rel_obj)

        concept["metadata"]["updated_at"] = datetime.utcnow().isoformat()
        self._audit_relation(concept, sense, rel_obj, event_type="relation_add")
        self.store.touch_concept(subject, sense.get("confidence"))
        self.store.save()
        return True

    # ---------------------------------------------------------
    # Verwijderpad (punt 1, 6 augustus 2026) — zelfde opzet als
    # SenseEngine.reject_sense()/hard_delete_sense() hierboven.
    # Een relatie heeft geen eigen id -- geïdentificeerd via de
    # combinatie sense_id + relation_type + target, dezelfde
    # combinatie die add_relation()'s duplicate-check al gebruikt.
    # ---------------------------------------------------------
    def reject_relation(self, word: str, sense_id: str, relation_type: str,
                        target: str, reason: str = "") -> dict | None:
        """
        Markeert een relatie als afgewezen (tombstone). Blijft in
        concepts.json staan -- enkel status verandert naar "rejected".
        De reasoning-laag (get_relations, is_a_chained, ...) negeert
        voortaan alles met status "rejected".

        Geeft het relatie-object terug bij succes, None als het woord,
        de sense of de relatie niet gevonden wordt.
        """
        word = word.lower().strip()
        target = target.lower().strip()
        concept = self.store.get_concept(word)
        if not concept:
            return None

        sense = next((s for s in concept.get("senses", []) if s.get("sense_id") == sense_id), None)
        if not sense:
            return None

        for rel in sense.get("relations", []):
            if rel.get("type") == relation_type and rel.get("target") == target:
                old_status = rel.get("status")
                rel["status"] = "rejected"
                concept["metadata"]["updated_at"] = datetime.utcnow().isoformat()
                entry = {
                    "event_type": "relation_rejected",
                    "source": "user",
                    "sense_id": sense_id,
                    "relation": {"type": relation_type, "target": target},
                    "old_value": old_status,
                    "new_value": "rejected",
                }
                if reason:
                    entry["reason"] = reason
                entry["timestamp"] = datetime.utcnow().isoformat()
                concept.setdefault("audit_log", []).append(entry)
                self.store.save()
                return rel
        return None

    def confirm_relation(self, word: str, sense_id: str, relation_type: str,
                         target: str, target_sense_id: str | None = None) -> dict | None:
        """
        Zet een bestaande relatie op "confirmed" (Semantic Fase 10.1).
        Tegenhanger van reject_relation(): de gebruiker bevestigt zelf.
        Geeft het relatie-object terug bij succes, None als woord, sense
        of relatie niet bestaat of al afgewezen is.
        """
        word = word.lower().strip()
        target = target.lower().strip()
        concept = self.store.get_concept(word)
        if not concept:
            return None

        sense = next((s for s in concept.get("senses", []) if s.get("sense_id") == sense_id), None)
        if not sense or sense.get("status") == "rejected":
            return None

        for rel in sense.get("relations", []):
            if rel.get("type") == relation_type and rel.get("target") == target:
                if rel.get("status") == "rejected":
                    return None
                old_status = rel.get("status")
                old_conf = rel.get("confidence")
                old_src = rel.get("source")
                rel["status"] = "confirmed"
                rel["confidence"] = 1.0
                rel.setdefault("oorspronkelijke_bron", old_src)
                rel["source"] = "user"
                if target_sense_id:
                    rel["target_sense_id"] = target_sense_id  # punt 65
                concept.setdefault("metadata", {})["updated_at"] = datetime.utcnow().isoformat()
                concept.setdefault("audit_log", []).append({
                    "event_type": "relation_confirmed",
                    "source": "user",
                    "sense_id": sense_id,
                    "relation": {"type": relation_type, "target": target},
                    "old_value": old_status,
                    "new_value": "confirmed",
                    "old_confidence": old_conf,
                    "timestamp": datetime.utcnow().isoformat(),
                })
                self.store.save()
                return rel
        return None

    def hard_delete_relation(self, word: str, sense_id: str, relation_type: str,
                             target: str) -> bool:
        """
        Verwijdert een relatie fysiek. Enkel toegestaan als de relatie
        al status "rejected" heeft (guard, zelfde principe als
        hard_delete_sense()).

        Geeft True terug bij succesvol verwijderen, False anders.
        """
        word = word.lower().strip()
        target = target.lower().strip()
        concept = self.store.get_concept(word)
        if not concept:
            return False

        sense = next((s for s in concept.get("senses", []) if s.get("sense_id") == sense_id), None)
        if not sense:
            return False

        relations = sense.get("relations", [])
        for i, rel in enumerate(relations):
            if rel.get("type") == relation_type and rel.get("target") == target:
                if rel.get("status") != "rejected":
                    return False  # guard: eerst reject_relation(), dan pas dit
                verwijderde_relatie = relations.pop(i)
                concept["metadata"]["updated_at"] = datetime.utcnow().isoformat()
                self.store._append_audit(concept, {
                    "event_type": "relation_hard_deleted",
                    "source": "user",
                    "sense_id": sense_id,
                    "relation": {
                        "type": verwijderde_relatie.get("type"),
                        "target": verwijderde_relatie.get("target"),
                    },
                    "old_value": verwijderde_relatie.get("target"),
                    "new_value": None,
                }, word=word)
                self.store.save()
                return True
        return False

    overlay = None  # tijdelijke aannames (hypothese.py), anders None

    def get_relations(self, word: str, relation_type: Optional[str] = None) -> List[str]:
        resultaat = self._get_relations_echt(word, relation_type)
        overlay = self.overlay
        if overlay is None:
            return resultaat
        try:
            extra = overlay.extra_relaties(word.lower().strip(), relation_type)
        except Exception:
            return resultaat
        nieuw = [e for e in extra if e not in resultaat]
        if not nieuw:
            return resultaat
        overlay.markeer_gebruikt()
        return list(dict.fromkeys(list(resultaat) + list(extra)))

    def _get_relations_echt(self, word: str, relation_type: Optional[str] = None) -> List[str]:
        word = word.lower().strip()
        concept = self.store.get_concept(word)
        if not concept:
            return []

        results = []
        for sense in concept["senses"]:
            # Verwijderpad (punt 1/2, 6 augustus 2026): een afgewezen
            # sense telt sowieso niet mee -- alle relaties eronder zijn
            # dan irrelevant, wat er ook met hun eigen status is.
            if sense.get("status") == "rejected":
                continue
            for rel in sense["relations"]:
                # Een individueel afgewezen relatie (de sense zelf kan
                # prima confirmed/unverified blijven) telt ook niet mee.
                # unverified blijft WEL meetellen -- enkel rejected
                # wordt genegeerd, zie punt 3 se stand van zaken.
                if rel.get("status") == "rejected":
                    continue
                if relation_type is None or rel["type"] == relation_type:
                    results.append(rel["target"])

        return list(dict.fromkeys(results))

    def get_relatie_doelen(self, word: str, relation_type: Optional[str] = None,
                           sense_id: Optional[str] = None) -> list:
        """Zoals get_relations(), maar geeft paren (doelwoord, target_sense_id) terug.

        Punt 65 stap 3 (26 december 2026): de redeneerketens volgen zo een relatie
        naar de betekenis die bedoeld is (bv. hal -> ruimte#1) en niet ook naar de
        andere betekenissen van het doelwoord. target_sense_id is None als de relatie
        dat veld niet heeft (oude relaties, hypotheses): dan geldt het hele woord.

        sense_id=None: alle (niet afgewezen) betekenissen van `word`, plus de extra
        relaties van de overlay (zoals get_relations()). Met een sense_id alleen de
        relaties van die ene betekenis; is die onbekend of afgewezen, dan valt dit
        terug op het hele woord."""
        word = word.lower().strip()
        concept = self.store.get_concept(word)
        senses = concept["senses"] if concept else []
        if sense_id is not None and not any(
                s.get("sense_id") == sense_id and s.get("status") != "rejected" for s in senses):
            sense_id = None

        paren = []
        for sense in senses:
            if sense.get("status") == "rejected":
                continue
            if sense_id is not None and sense.get("sense_id") != sense_id:
                continue
            for rel in sense["relations"]:
                if rel.get("status") == "rejected":
                    continue
                if relation_type is None or rel["type"] == relation_type:
                    paren.append((rel["target"], rel.get("target_sense_id")))

        if sense_id is None:
            bekend = {doel for doel, _ in paren}
            for doel in self.get_relations(word, relation_type):
                if doel not in bekend:
                    paren.append((doel, None))
                    bekend.add(doel)
        return list(dict.fromkeys(paren))

    def is_afgewezen(self, subject: str, relation_type: str, target: str) -> bool:
        """True als deze relatie ooit is afgewezen (status 'rejected')."""
        concept = self.store.get_concept(subject.lower().strip())
        if not concept:
            return False
        target = target.lower().strip()
        for sense in concept.get("senses", []):
            for rel in sense.get("relations", []):
                if (rel.get("type") == relation_type
                        and rel.get("target") == target
                        and rel.get("status") == "rejected"):
                    return True
        return False

    def is_a(self, source: str, target: str) -> bool:
        source = source.lower().strip()
        target = target.lower().strip()
        relations = self.get_relations(source, relation_type="is_a")
        return target in relations

    def get_synonyms(self, word: str) -> List[str]:
        return self.get_relations(word, relation_type="synonym")

    def get_antonyms(self, word: str) -> List[str]:
        return self.get_relations(word, relation_type="antonym")

    def get_used_for(self, word: str) -> List[str]:
        return self.get_relations(word, relation_type="used_for")

    def get_causes(self, word: str) -> List[str]:
        return self.get_relations(word, relation_type="causes")

    def get_instances(self, word: str) -> List[str]:
        return self.get_relations(word, relation_type="instance_of")

    def get_properties(self, word: str) -> List[str]:
        return self.get_relations(word, relation_type="property_of")

    def get_all_relations(self, word: str) -> Dict[str, List[str]]:
        word = word.lower().strip()
        concept = self.store.get_concept(word)
        if not concept:
            return {}

        result: Dict[str, List[str]] = {}
        for sense in concept["senses"]:
            # Verwijderpad (punt 1/2, 6 augustus 2026): zelfde filter
            # als get_relations() hierboven.
            if sense.get("status") == "rejected":
                continue
            for rel in sense["relations"]:
                if rel.get("status") == "rejected":
                    continue
                rel_type = rel["type"]
                target = rel["target"]
                if rel_type not in result:
                    result[rel_type] = []
                if target not in result[rel_type]:
                    result[rel_type].append(target)
        return result

# ---------------------------------------------------------
# 4. ReasoningEngine – chaining, inference, contradictions
# ---------------------------------------------------------
class ReasoningEngine:
    """
    Fase 7 — Reasoning Layer
    Voert indirecte redenering uit over de kennisgraaf.
    """

    def __init__(self, store: ConceptStore, relation_engine: RelationEngine):
        self.store = store
        self.relation_engine = relation_engine
        self.MAX_DEPTH = 6  # maximale stappen bij chaining
        # related_to is, anders dan is_a/part_of/causes, geen harde
        # logische relatie maar een losse associatie — een lange keten
        # verwatert daardoor snel tot een onzinverband (bv. via een
        # kronkelpad "fiets" aan "democratie" koppelen). Eigen, lagere
        # diepte dan MAX_DEPTH, bewust NIET gedeeld met de andere drie
        # ketens hierboven/hieronder. Idee #2 uit
        # reasoning_engine_ideeen_roadmap.md, gekozen na test op de
        # echte concepts.json (8 augustus 2026).
        self.MAX_DEPTH_RELATED = 4
        # Fase 8.1 (11 oktober 2026): eigen, lagere diepte voor de
        # volledige gevolgen-/oorzakenlijst. Causale ketens worden na
        # enkele schakels snel speculatief (zie nova_state.md punt 33),
        # dus bewust korter dan MAX_DEPTH (6). causes_chained() zelf
        # blijft ongewijzigd MAX_DEPTH gebruiken.
        self.MAX_DEPTH_CAUSAL = 4

    # Categorieën die elkaar uitsluiten (eerder lokaal in find_contradictions(),
    # nu gedeeld met explain_is_a()).
    INCOMPATIBLE_GROUPS = [
        # Concrete soorten dingen: iets is er maar één van.
        {"dier", "plant", "meubel", "voertuig", "gebouw", "apparaat",
         "voedsel", "kledingstuk", "sieraad", "gereedschap",
         "hemellichaam", "orgaan"},
        # Dierklassen sluiten elkaar uit.
        {"zoogdier", "vogel", "vis", "reptiel", "amfibie", "insect"},
        # Abstracte categorieën.
        {"kleur", "gevoel", "getal", "beroep", "activiteit"},
        {"levend", "niet-levend"},
        {"vloeibaar", "vast", "gas"},
    ]
    SYNONIEMEN = {"meubelstuk": "meubel", "voedingsmiddel": "voedsel"}

    def _doelen(self, woord: str, relation_type: str, sense_id=None) -> list:
        """Paren (doelwoord, target_sense_id) van `woord` (punt 65 stap 3). Valt terug op
        get_relations() als de relation_engine de betekenis-versie niet heeft."""
        functie = getattr(self.relation_engine, "get_relatie_doelen", None)
        if functie is None:
            return [(d, None) for d in
                    self.relation_engine.get_relations(woord, relation_type=relation_type)]
        return functie(woord, relation_type, sense_id)

    def _is_a_voorouders(self, woord: str) -> list:
        """Alle voorouders via is_a (breadth-first, begrensd door MAX_DEPTH).
        Volgt target_sense_id: na hal -> ruimte#1 gaat het verder met de ouders van
        ruimte#1 en niet ook met die van ruimte#2."""
        woord = woord.lower().strip()
        gezien = []
        knopen = {(woord, None)}
        wachtrij = [(woord, None, 0)]
        while wachtrij:
            huidig, huidige_sense, diepte = wachtrij.pop(0)
            if diepte >= self.MAX_DEPTH:
                continue
            for ouder, ouder_sense in self._doelen(huidig, "is_a", huidige_sense):
                if ouder == woord:
                    continue
                if ouder not in gezien:
                    gezien.append(ouder)
                if (ouder, ouder_sense) not in knopen:
                    knopen.add((ouder, ouder_sense))
                    wachtrij.append((ouder, ouder_sense, diepte + 1))
        return gezien

    def _botst_is_a(self, source: str, target: str):
        """
        Geeft de voorouder van 'source' terug die 'target' uitsluit
        (zelfde onverenigbare groep, andere categorie), of None.
        """
        t = self.SYNONIEMEN.get(target, target)
        for groep in self.INCOMPATIBLE_GROUPS:
            if t not in groep:
                continue
            for ouder in self._is_a_voorouders(source):
                o = self.SYNONIEMEN.get(ouder, ouder)
                if o in groep and o != t:
                    return ouder
        return None

    def _is_onbekend(self, woord: str) -> bool:
        """True als het woord geen enkele echte (niet-afgewezen) betekenis heeft."""
        concept = self.store.get_concept(woord.lower().strip())
        if not concept:
            return True
        return not any(
            s.get("definition") != "unknown" and s.get("status") != "rejected"
            for s in concept.get("senses", [])
        )

    # ---------------------------------------------------------
    # 7.1 Chaining — is A via tussenstappen een B?
    # ---------------------------------------------------------
    def is_a_chained(self, source: str, target: str, _visited: set = None,
                     _sense_id: str = None) -> tuple[bool, list]:
        """
        Zoekt of source → target bestaat via is_a ketens.
        Geeft terug: (gevonden: bool, pad: list)
        Voorbeeld: hond → dier → levend_wezen → True, ["hond", "dier", "levend_wezen"]
        """
        if _visited is None:
            _visited = set()

        source = source.lower().strip()
        target = target.lower().strip()

        if source == target:
            return True, [source]

        if (source, _sense_id) in _visited or len(_visited) >= self.MAX_DEPTH:
            return False, []

        _visited.add((source, _sense_id))

        direct = self._doelen(source, "is_a", _sense_id)
        for parent, parent_sense in direct:
            if parent == target:
                return True, [source, target]
            found, pad = self.is_a_chained(parent, target, _visited, parent_sense)
            if found:
                return True, [source] + pad

        return False, []

    # ---------------------------------------------------------
    # 7.1b Chaining — is A onderdeel van B, via tussenstappen?
    # ---------------------------------------------------------
    def part_of_chained(self, source: str, target: str, _visited: set = None,
                        _sense_id: str = None) -> tuple[bool, list]:
        """
        Zoekt of source → target bestaat via part_of ketens.
        Geeft terug: (gevonden: bool, pad: list)
        Voorbeeld: snaar → part_of → gitaar → part_of → orkest
                   part_of_chained("snaar", "orkest") -> True, ["snaar", "gitaar", "orkest"]
        Analoog aan is_a_chained, maar volgt uitsluitend part_of-relaties.
        """
        if _visited is None:
            _visited = set()

        source = source.lower().strip()
        target = target.lower().strip()

        if source == target:
            return True, [source]

        if (source, _sense_id) in _visited or len(_visited) >= self.MAX_DEPTH:
            return False, []

        _visited.add((source, _sense_id))

        direct = self._doelen(source, "part_of", _sense_id)
        for parent, parent_sense in direct:
            if parent == target:
                return True, [source, target]
            found, pad = self.part_of_chained(parent, target, _visited, parent_sense)
            if found:
                return True, [source] + pad

        return False, []
    
    # ---------------------------------------------------------
    # 7.2 Inference — oorzaak-ketens doordenken
    # ---------------------------------------------------------
    def causes_chained(self, source: str, target: str, _visited: set = None,
                       _sense_id: str = None) -> tuple[bool, list]:
        """
        Zoekt of source via causes-ketens target bereikt.
        Voorbeeld: regen → modder → uitglijden
        """
        if _visited is None:
            _visited = set()

        source = source.lower().strip()
        target = target.lower().strip()

        if source == target:
            return True, [source]

        if (source, _sense_id) in _visited or len(_visited) >= self.MAX_DEPTH:
            return False, []

        _visited.add((source, _sense_id))

        direct = self._doelen(source, "causes", _sense_id)
        for effect, effect_sense in direct:
            if effect == target:
                return True, [source, target]
            found, pad = self.causes_chained(effect, target, _visited, effect_sense)
            if found:
                return True, [source] + pad

        return False, []

    # ---------------------------------------------------------
    # 7.2b related_to_chained — associatieve keten (idee #2 uit
    # reasoning_engine_ideeen_roadmap.md)
    # ---------------------------------------------------------
    def related_to_chained(self, source: str, target: str, _visited: set = None) -> tuple[bool, list]:
        """
        Zoekt of source → target bestaat via related_to ketens, en
        geeft altijd het KORTSTE pad terug (breadth-first search).

        Geeft terug: (gevonden: bool, pad: list)
        Voorbeeld: potlood → boek → taal
                   related_to_chained("potlood", "taal") -> True, ["potlood", "boek", "taal"]

        BEWUST breadth-first i.p.v. depth-first zoals is_a_chained/
        part_of_chained/causes_chained hierboven: related_to-relaties
        vormen vaker een dicht netwerk met meerdere kruisverbindingen
        tussen dezelfde twee concepten (bv. zowel "snaar → muziek"
        direct, als "snaar → trilling → geluid → muziek" via een
        omweg). Depth-first zou daar toevallig het EERST gevonden pad
        teruggeven, niet het kortste of meest voor de hand liggende --
        live vastgesteld op 8 augustus 2026 (Kevin: "is snaar
        gerelateerd aan muziek" gaf de lange omweg terug, terwijl het
        directe pad ook bestond). BFS doorzoekt laag per laag (eerst
        alle buren op 1 stap, dan pas 2 stappen, enz.), waardoor het
        eerste gevonden pad gegarandeerd het kortste is.

        De _visited-parameter blijft in de signatuur voor
        compatibiliteit met het aanroeppatroon van de andere chained-
        methodes, maar wordt hier niet meer gebruikt voor recursie
        (BFS houdt zijn eigen bezochte-set intern bij) -- enkel als
        eventuele call-site nog expliciet _visited zou meegeven, wordt
        die genegeerd zonder fout te geven.
        """
        source = source.lower().strip()
        target = target.lower().strip()

        if source == target:
            return True, [source]

        # Fase 12 (20 oktober 2026): related_to is wederzijds, dus ook
        # relaties die NAAR een woord wijzen tellen als buur. Eenmalig
        # een omgekeerde index bouwen, niet per stap alle concepten doorlopen.
        index = self._related_to_index()

        # BFS: wachtrij van (woord, pad-tot-hier). Start met source
        # zelf, pad = [source].
        wachtrij = [(source, [source])]
        bezocht = {source}

        while wachtrij:
            huidig, pad = wachtrij.pop(0)

            if len(pad) - 1 >= self.MAX_DEPTH_RELATED:
                continue

            direct = self._related_to_buren(huidig, index)
            for buur in direct:
                if buur in bezocht:
                    continue
                nieuw_pad = pad + [buur]
                if buur == target:
                    return True, nieuw_pad
                bezocht.add(buur)
                wachtrij.append((buur, nieuw_pad))

        return False, []

    def _related_to_index(self) -> dict:
        """
        Omgekeerde index voor related_to: doel -> woorden die ernaar
        wijzen (Fase 12, 20 oktober 2026). Nodig omdat een relatie maar
        aan een kant wordt opgeslagen (fiets -> motor) terwijl related_to
        wederzijds is. Afgewezen relaties en afgewezen senses tellen niet
        mee, net als in RelationEngine.get_relations().
        """
        index = {}
        for woord, concept in self.store.concepts.items():
            for sense in concept.get("senses", []):
                if sense.get("status") == "rejected":
                    continue
                for rel in sense.get("relations", []):
                    if rel.get("type") != "related_to" or rel.get("status") == "rejected":
                        continue
                    doel = rel.get("target")
                    if doel:
                        index.setdefault(doel, set()).add(woord)
        return index

    def _related_to_buren(self, woord: str, index: dict) -> list:
        """Uitgaande related_to-buren eerst (zoals voorheen), daarna de binnenkomende."""
        uit = self.relation_engine.get_relations(woord, relation_type="related_to")
        extra = sorted(w for w in index.get(woord, ()) if w not in uit)
        return list(uit) + extra

    # ---------------------------------------------------------
    # 7.3 Contradiction detection
    # ---------------------------------------------------------
    def find_contradictions(self, word: str) -> list[dict]:
        """
        Zoekt conflicterende is_a relaties EN part_of-cirkels voor een
        woord. Geeft lijst van conflicten terug.

        Twee soorten conflicten:
        1. is_a: als 'hond' zowel 'dier' als 'meubel' is -> conflict
           (onverenigbare categorieën, zie INCOMPATIBLE_GROUPS).
        2. part_of: als 'snaar' onderdeel is van 'gitaar', EN 'gitaar'
           (via een keten) ook weer onderdeel is van 'snaar' -> een
           logisch onmogelijke cirkel (idee #3 uit
           reasoning_engine_ideeen_roadmap.md, gebouwd 8 augustus 2026).
           BEWUST enkel achteraf-detectie (geen preventieve blokkade
           bij het toevoegen zelf) -- consistent met hoe is_a-conflicten
           hierboven ook al werken: contradiction_checker.py's
           periodieke achtergrondcheck pikt dit vanzelf op, geen
           wijziging nodig aan RelationEngine.add_relation().
        """
        contradictions = []

        # --- 1. is_a: onverenigbare categorieën ---
        INCOMPATIBLE_GROUPS = self.INCOMPATIBLE_GROUPS
        SYNONIEMEN = self.SYNONIEMEN

        parents = self.relation_engine.get_relations(word, relation_type="is_a")

        for group in INCOMPATIBLE_GROUPS:
            gevonden = []
            gezien = set()
            for p in parents:
                canoniek = SYNONIEMEN.get(p, p)
                if canoniek in group and canoniek not in gezien:
                    gezien.add(canoniek)
                    gevonden.append(p)  # originele naam, voor de weerleg-suggestie
            if len(gevonden) >= 2:
                contradictions.append({
                    "word": word,
                    "type": "categorie",
                    "conflict": gevonden,
                    "reason": f"'{word}' kan niet tegelijk {' en '.join(gevonden)} zijn"
                })

        # --- 2. part_of: cirkels in de keten ---
        # Voor elke DIRECTE part_of-relatie van 'word' checken we of er
        # via part_of_chained() een pad TERUG naar 'word' bestaat. Zo
        # ja, is er een cirkel: word -> ... -> doel -> ... -> word.
        # Bewust enkel de DIRECTE relaties van 'word' als startpunt
        # (niet de volledige keten opnieuw doorlopen) -- elke losse
        # cirkel wordt zo hoe dan ook minstens 1x gevonden, vanuit een
        # van de woorden die erin zitten.
        directe_parts = self.relation_engine.get_relations(word, relation_type="part_of")
        for doel in directe_parts:
            terug_gevonden, terug_pad = self.part_of_chained(doel, word)
            if terug_gevonden:
                volledige_cirkel = [word] + terug_pad
                # Punt 68b: elke cirkel zit in elk van zijn woorden. Alleen het
                # alfabetisch eerste woord van de cirkel meldt hem, zodat een
                # cirkel 1 melding krijgt in plaats van 1 per woord.
                if word != min(volledige_cirkel):
                    continue
                contradictions.append({
                    "word": word,
                    "type": "part_of_cirkel",
                    "conflict": [doel, word],
                    "reason": (
                        f"'{word}' is onderdeel van '{doel}', maar via een keten "
                        f"is '{doel}' ook weer onderdeel van '{word}' "
                        f"({' → '.join(volledige_cirkel)}) -- dat kan niet allebei"
                    )
                })

        # ------------------------------------------------------------
        # Punt 60f (3 november 2026): drie extra controles, alle drie
        # enkel achteraf-detectie (zoals hierboven), en elk conflict
        # heeft een expliciet "type" zodat contradiction_checker.py niet
        # meer hoeft te raden wat voor conflict het is.
        # ------------------------------------------------------------

        # --- 3. is_a: cirkels (hond -> dier -> hond) ---
        for doel in parents:
            if doel == word:
                contradictions.append({
                    "word": word,
                    "type": "is_a_cirkel",
                    "conflict": [doel, word],
                    "reason": f"'{word}' is een soort van zichzelf -- dat kan niet"
                })
                continue
            terug_gevonden, terug_pad = self.is_a_chained(doel, word)
            if terug_gevonden:
                volledige_cirkel = [word] + terug_pad
                # Punt 68b: zie hierboven bij part_of_cirkel.
                if word != min(volledige_cirkel):
                    continue
                contradictions.append({
                    "word": word,
                    "type": "is_a_cirkel",
                    "conflict": [doel, word],
                    "reason": (
                        f"'{word}' is een soort van '{doel}', maar via een keten "
                        f"is '{doel}' ook weer een soort van '{word}' "
                        f"({' → '.join(volledige_cirkel)}) -- dat kan niet allebei"
                    )
                })

        # --- 4. is_a: onverenigbare categorieën via VOOROUDERS ---
        # Sectie 1 kijkt enkel naar directe ouders. Hier ook: hond is_a
        # dier en hond is_a x, waarbij x via een keten een plant is.
        # Een groep die sectie 1 al meldde (2+ directe ouders) wordt hier
        # overgeslagen, zodat hetzelfde conflict niet dubbel verschijnt.
        voorouders = self._is_a_voorouders(word)
        for group in INCOMPATIBLE_GROUPS:
            directe_treffers = {SYNONIEMEN.get(p, p) for p in parents if SYNONIEMEN.get(p, p) in group}
            if len(directe_treffers) >= 2:
                continue
            gevonden = []
            gezien = set()
            for v in voorouders:
                canoniek = SYNONIEMEN.get(v, v)
                if canoniek in group and canoniek not in gezien:
                    gezien.add(canoniek)
                    gevonden.append(v)
            if len(gevonden) >= 2:
                # Via welke DIRECTE ouder komt elke voorouder? Dat is de
                # relatie die Kevin kan weerleggen.
                via = {}
                for v in gevonden:
                    for p in parents:
                        if p == v or v in self._is_a_voorouders(p):
                            via[v] = p
                            break
                contradictions.append({
                    "word": word,
                    "type": "geerfde_categorie",
                    "conflict": gevonden,
                    "via": via,
                    "reason": (
                        f"'{word}' erft via zijn voorouders zowel "
                        f"{' als '.join(repr(g) for g in gevonden)}, en die sluiten elkaar uit"
                    )
                })

        # --- 5. synoniem EN antoniem van hetzelfde woord ---
        synoniemen = set(self.relation_engine.get_relations(word, relation_type="synonym"))
        antoniemen = set(self.relation_engine.get_relations(word, relation_type="antonym"))
        for t in sorted(synoniemen & antoniemen):
            # Staat het ook omgekeerd zo bij 't', dan meldt 't' het zelf
            # al (alfabetisch eerste meldt het): geen dubbele melding.
            if t < word:
                t_syn = set(self.relation_engine.get_relations(t, relation_type="synonym"))
                t_ant = set(self.relation_engine.get_relations(t, relation_type="antonym"))
                if word in (t_syn & t_ant):
                    continue
            contradictions.append({
                "word": word,
                "type": "synoniem_antoniem",
                "conflict": [t],
                "reason": f"'{word}' en '{t}' staan bij mij zowel als synoniem als als antoniem genoteerd"
            })

        return contradictions

    # ---------------------------------------------------------
    # 7.4 Hulpfuncties voor uitleg
    # ---------------------------------------------------------
    # ---------------------------------------------------------
    # Punt 60c (3 november 2026): bevestigd vs. onbevestigd in antwoorden
    # ---------------------------------------------------------
    BRON_NAAM = {
        "wikipedia": "Wikipedia",
        "auto_extract": "een automatische afleiding uit een definitie",
        "auto": "een automatische gok",
        "auto_learn": "een automatische gok",
    }

    def _onbevestigde_schakels(self, relation_type: str, pad: list) -> list:
        """
        Welke schakels van een gevonden pad heeft Kevin nog niet bevestigd?
        Geeft een lijst (van, naar, bron) terug, in padvolgorde.

        Een schakel telt als bevestigd zodra MINSTENS 1 niet-afgewezen
        relatie van dit type tussen die twee woorden de status
        "confirmed" heeft. Schakels die enkel uit tijdelijke aannames
        komen (hypothese.py) staan niet in de store en tellen niet mee.
        """
        store = getattr(self, "store", None)
        if store is None:
            return []
        resultaat = []
        for van, naar in zip(pad, pad[1:]):
            concept = store.get_concept(van)
            if not concept:
                continue
            gevonden = []
            for sense in concept.get("senses", []):
                if sense.get("status") == "rejected":
                    continue
                for rel in sense.get("relations", []):
                    if (rel.get("type") == relation_type
                            and rel.get("target") == naar
                            and rel.get("status") != "rejected"):
                        gevonden.append(rel)
            if not gevonden:
                continue
            if any(r.get("status") == "confirmed" for r in gevonden):
                continue
            bron = gevonden[0].get("source")
            resultaat.append((van, naar, self.BRON_NAAM.get(bron, bron or "onbekende bron")))
        return resultaat

    def _onbevestigd_zin(self, relation_type: str, pad: list) -> str:
        """
        Korte toevoeging aan een "Ja"-antwoord als (een deel van) het
        bewijs nog niet door Kevin is bevestigd. Lege tekst als alles
        bevestigd is, zodat die antwoorden ongewijzigd blijven.
        """
        onbevestigd = self._onbevestigde_schakels(relation_type, pad)
        if not onbevestigd:
            return ""
        if len(pad) == 2:
            return f" Let op: dat heb je nog niet bevestigd ({onbevestigd[0][2]})."
        delen = ", ".join(f"{v} → {n} ({b})" for v, n, b in onbevestigd)
        if len(onbevestigd) == 1:
            return f" Let op: één schakel heb je nog niet bevestigd: {delen}."
        return f" Let op: {len(onbevestigd)} schakels heb je nog niet bevestigd: {delen}."

    def explain_is_a(self, source: str, target: str, lidwoord: bool = True) -> str:
        """
        Geeft een leesbare uitleg van het redeneerpad.
        Voorbeeld: "hond is een dier, want: hond → dier → levend wezen"

        Bij een negatief antwoord (idee #5 uit
        reasoning_engine_ideeen_roadmap.md): als 'source' WEL andere
        is_a-relaties heeft (enkel niet naar 'target'), wordt de
        eerste/dichtstbijzijnde daarvan meegegeven i.p.v. een kaal
        "kan niet bewijzen". Bij GEEN enkele is_a-relatie blijft het
        kale antwoord, want dan is er niets zinvols om bij te tonen.
        """
        found, pad = self.is_a_chained(source, target)

        # 10 oktober 2026: "een" vóór source enkel als Kevin het zelf
        # typte (lidwoord=True, de standaard). Bij "is wandelen een
        # activiteit" (lidwoord=False) spiegelt het antwoord die vorm:
        # "Ja, wandelen is een activiteit". Puur de vraagvorm volgen,
        # geen woordsoort-gok.
        een = "een " if lidwoord else ""

        if not found:
            s = source.lower().strip()
            t = target.lower().strip()
            if self.relation_engine.is_afgewezen(s, "is_a", t):
                return f"Nee, dat heb je eerder afgewezen: {een}{source} is geen {target}."
            botsend = self._botst_is_a(s, t)
            if botsend:
                return f"Nee, {een}{source} is een {botsend}, en dat sluit '{target}' uit."
            if self._is_onbekend(s) and not self.relation_engine.get_relations(s, relation_type="is_a"):
                return f"Ik ken '{source}' niet, dus ik kan dat niet beoordelen."
            return self._geen_bewijs_met_alternatief(
                source, target, relation_type="is_a",
                sjabloon="Ik kan niet bewijzen dat '{source}' een '{target}' is, "
                         "maar ik weet wel dat " + een + "{source} een {alt} is."
            )

        extra = self._onbevestigd_zin("is_a", pad)

        if len(pad) == 2:
            return f"Ja, {een}{source} is een {target}." + extra

        stappen = " → ".join(pad)
        return f"Ja, {een}{source} is een {target}, want: {stappen}." + extra

    # ---------------------------------------------------------
    # 7.4b Hulpfunctie voor "waarom niet"-uitleg (idee #5)
    # ---------------------------------------------------------
    def _geen_bewijs_met_alternatief(self, source: str, target: str,
                                       relation_type: str, sjabloon: str) -> str:
        """
        Gedeelde hulpfunctie voor explain_is_a/explain_part_of/
        explain_related_to bij een negatief antwoord: kijkt of
        'source' WEL minstens 1 directe relatie van relation_type
        heeft (enkel niet naar 'target'), en bouwt dan een uitgebreid
        antwoord met die eerste/dichtstbijzijnde relatie als
        alternatief. Bewust de EERSTE (niet alle) — Kevin's keuze,
        8 augustus 2026: bij meerdere bekende relaties enkel de
        dichtstbijzijnde tonen, geen volledige opsomming.

        Geeft het kale "geen bewijs"-antwoord terug (zonder {alt}) als
        'source' helemaal geen relatie van dit type heeft — dan is er
        niets zinvols om als alternatief te tonen.
        """
        source_clean = source.lower().strip()
        alternatieven = self.relation_engine.get_relations(source_clean, relation_type=relation_type)
        if relation_type == "related_to":
            # Fase 12: ook een relatie die naar 'source' wijst is een alternatief.
            alternatieven = self._related_to_buren(source_clean, self._related_to_index())

        if not alternatieven:
            # Geen enkele relatie van dit type bekend -- kaal antwoord,
            # het {alt}-deel van het sjabloon simpelweg weglaten door
            # het kale basisantwoord terug te geven i.p.v. het sjabloon.
            if relation_type == "is_a":
                return f"Ik kan niet bewijzen dat '{source}' een '{target}' is."
            elif relation_type == "part_of":
                return f"Ik kan niet bewijzen dat '{source}' onderdeel is van '{target}'."
            elif relation_type == "causes":
                return f"Ik kan niet bewijzen dat '{source}' leidt tot '{target}'."
            else:
                return f"Ik zie geen verband tussen '{source}' en '{target}'."

        eerste_alt = alternatieven[0]
        return sjabloon.format(source=source, target=target, alt=eerste_alt)

    # ---------------------------------------------------------
    # Punt 72c: doelvragen ("is een boek iets om te lezen", "is een paraplu bedoeld tegen regen")
    # ---------------------------------------------------------
    @staticmethod
    def _zelfde_woord(a: str, b: str) -> bool:
        """Grove vergelijking van twee woorden: gelijk, of (vanaf 4 letters) het ene begint met de
        stam van het andere ('lezen'/'lees'/'gelezen' niet; 'openen'/'opent'/'open' wel;
        'regen'/'regens' wel). Bewust simpel; het is geen echte taalkundige analyse."""
        a, b = a.lower().strip(), b.lower().strip()
        if a == b:
            return True
        kort, lang = (a, b) if len(a) <= len(b) else (b, a)
        if len(kort) < 4:
            return False
        stam = kort[:-2] if kort.endswith("en") else kort[:-1] if kort.endswith(("t", "e", "s", "n")) else kort
        return len(stam) >= 3 and lang.startswith(stam)

    def _echte_definities(self, woord: str) -> list:
        concept = self.store.get_concept(woord.lower().strip())
        if not concept:
            return []
        return [
            s["definition"] for s in concept.get("senses", [])
            if s.get("definition") not in (None, "", "unknown") and s.get("status") != "rejected"
        ]

    def explain_used_for(self, source: str, doel: str) -> tuple:
        """
        Beantwoordt 'wordt <source> gebruikt voor <doel>' (doel = een werkwoord of zelfstandig naamwoord).
        Geeft (tekst, soort) terug, soort is een van:
          'graaf'      - het staat als used_for-relatie in de kennisgraaf
          'definitie'  - het staat (als woord) in de definitie van source
          'afgewezen'  - Kevin heeft dit eerder afgewezen
          'onbekend'   - source is onbekend
          'niets'      - niets in mijn kennis bevestigt het
        Er komt NOOIT een stellig 'nee': dat iets er niet staat bewijst niet dat het niet klopt.
        """
        s = source.lower().strip()
        d = doel.lower().strip()

        if self.relation_engine.is_afgewezen(s, "used_for", d):
            return f"Nee, dat heb je eerder afgewezen: {s} wordt niet gebruikt voor {d}.", "afgewezen"

        gebruikt = self.relation_engine.get_used_for(s)
        for g in gebruikt:
            if self._zelfde_woord(g, d):
                return f"Ja, {s} wordt gebruikt voor {g}.", "graaf"

        if self._is_onbekend(s) and not gebruikt:
            return f"Ik ken '{s}' niet, dus ik kan dat niet beoordelen.", "onbekend"

        for definitie in self._echte_definities(s):
            woorden = re.findall(r"[a-zà-ÿ]+", definitie.lower())
            if any(self._zelfde_woord(w, d) for w in woorden):
                return f"Ja, dat staat in mijn definitie van {s}: {definitie}", "definitie"

        return (f"Dat staat niet in wat ik weet over '{s}'. Ik kan het dus niet bevestigen, "
                f"maar ik kan het ook niet uitsluiten."), "niets"

    def explain_causes(self, source: str, target: str) -> str:
        """
        Geeft een leesbare uitleg van een oorzaak-keten.
        """
        # Fase 8.2 (11 oktober 2026): gebruikt get_all_effects() i.p.v.
        # causes_chained(), zodat (1) het pad altijd het KORTSTE is en
        # (2) de check exact dezelfde diepte (MAX_DEPTH_CAUSAL) heeft als
        # de gevolgenlijst -- wat in "gevolgen van X" staat, bewijst
        # "leidt X tot Y" dus ook, en omgekeerd.
        source = source.lower().strip()
        target = target.lower().strip()

        pad = None
        for gevolg in self.get_all_effects(source):
            if gevolg["woord"] == target:
                pad = gevolg["pad"]
                break

        if pad is None:
            # Punt 69b: een onbekend ONDERWERP eerlijk benoemen, zoals explain_is_a()
            # al deed. Een onbekend doel laten we zoals het was: doelen in de graaf
            # hoeven geen eigen concept te zijn.
            if self._is_onbekend(source) and not self.get_all_effects(source):
                return f"Ik ken '{source}' niet, dus ik kan dat niet beoordelen."
            return self._geen_bewijs_met_alternatief(
                source, target, relation_type="causes",
                sjabloon="Ik kan niet bewijzen dat '{source}' leidt tot '{target}', "
                         "maar ik weet wel dat {source} {alt} veroorzaakt."
            )

        extra = self._onbevestigd_zin("causes", pad)

        if len(pad) == 2:
            return f"Ja, {source} veroorzaakt {target}." + extra

        # Fase 8.3 (11 oktober 2026, nova_state.md punt 33): een keten van
        # meerdere causale schakels is minder zeker dan een directe oorzaak
        # (anders dan bij is_a-ketens), dus "waarschijnlijk" i.p.v. "want".
        stappen = " → ".join(pad)
        return f"Waarschijnlijk wel: {source} leidt tot {target}, via: {stappen}." + extra

    # ---------------------------------------------------------
    # 7.2c Alle gevolgen / alle oorzaken (Fase 8.1)
    # ---------------------------------------------------------
    def get_all_effects(self, source: str, max_depth: int = None) -> list:
        """
        Geeft ALLE gevolgen van 'source' terug (direct en via een
        keten van 'causes'-relaties), als een lijst van dicts:
            {"woord": "modder", "diepte": 1, "pad": ["regen", "modder"]}
        Breadth-first, dus 'pad' is altijd het KORTSTE pad en de lijst
        staat geordend van dichtbij naar ver weg. Een gevolg komt maar
        1x voor, en een cirkel (a veroorzaakt b veroorzaakt a) kan
        nooit een oneindige lus geven.
        """
        source = source.lower().strip()
        if max_depth is None:
            max_depth = self.MAX_DEPTH_CAUSAL

        resultaat = []
        bezocht = {source}                  # woorden die al in het resultaat staan
        knopen = {(source, None)}           # (woord, betekenis) die al doorzocht worden
        wachtrij = [(source, None, [source])]

        while wachtrij:
            huidig, huidige_sense, pad = wachtrij.pop(0)

            if len(pad) - 1 >= max_depth:
                continue

            gevolgen = self._doelen(huidig, "causes", huidige_sense)
            for gevolg, gevolg_sense in gevolgen:
                if (gevolg, gevolg_sense) in knopen:
                    continue
                knopen.add((gevolg, gevolg_sense))
                nieuw_pad = pad + [gevolg]
                if gevolg not in bezocht:
                    bezocht.add(gevolg)
                    resultaat.append({
                        "woord": gevolg,
                        "diepte": len(nieuw_pad) - 1,
                        "pad": nieuw_pad,
                    })
                wachtrij.append((gevolg, gevolg_sense, nieuw_pad))

        return resultaat

    def get_all_causes(self, target: str, max_depth: int = None) -> list:
        """
        Spiegelbeeld van get_all_effects(): alle OORZAKEN van 'target'.
        'pad' loopt van de oorzaak naar 'target':
            {"woord": "regen", "diepte": 2, "pad": ["regen", "modder", "uitglijden"]}

        causes-relaties staan opgeslagen vanaf de oorzaak (regen
        causes modder). Om "wat veroorzaakt modder" te beantwoorden
        bouwen we daarom eerst EENMALIG een omgekeerde tabel
        (gevolg -> lijst oorzaken) over alle concepten, en lopen dan
        breadth-first achterwaarts. Zelfde idee als get_all_subtypes().
        """
        target = target.lower().strip()
        if max_depth is None:
            max_depth = self.MAX_DEPTH_CAUSAL

        omgekeerd = {}
        for woord in self.store.concepts.keys():
            for gevolg in self.relation_engine.get_relations(woord, relation_type="causes"):
                omgekeerd.setdefault(gevolg, []).append(woord)

        resultaat = []
        bezocht = {target}
        wachtrij = [(target, [target])]

        while wachtrij:
            huidig, pad = wachtrij.pop(0)

            if len(pad) - 1 >= max_depth:
                continue

            for oorzaak in omgekeerd.get(huidig, []):
                if oorzaak in bezocht:
                    continue
                bezocht.add(oorzaak)
                nieuw_pad = [oorzaak] + pad
                resultaat.append({
                    "woord": oorzaak,
                    "diepte": len(nieuw_pad) - 1,
                    "pad": nieuw_pad,
                })
                wachtrij.append((oorzaak, nieuw_pad))

        return resultaat

    def explain_part_of(self, source: str, target: str) -> str:
        """
        Geeft een leesbare uitleg van het part_of-redeneerpad.
        Voorbeeld: "een snaar is onderdeel van een orkest, want:
        snaar → gitaar → orkest"
        Analoog aan explain_is_a, maar voor part_of-ketens.

        Bij een negatief antwoord (idee #5): zie
        _geen_bewijs_met_alternatief() hierboven.
        """
        found, pad = self.part_of_chained(source, target)
        if not found:
            return self._geen_bewijs_met_alternatief(
                source, target, relation_type="part_of",
                sjabloon="Ik kan niet bewijzen dat '{source}' onderdeel is van '{target}', "
                         "maar ik weet wel dat een {source} onderdeel is van {alt}."
            )

        extra = self._onbevestigd_zin("part_of", pad)

        if len(pad) == 2:
            return f"Ja, een {source} is onderdeel van {target}." + extra

        stappen = " → ".join(pad)
        return f"Ja, een {source} is onderdeel van {target}, want: {stappen}." + extra

    def explain_related_to(self, source: str, target: str) -> str:
        """
        Geeft een leesbare uitleg van het related_to-redeneerpad.
        Voorbeeld: "potlood is gerelateerd aan taal, want:
        potlood → boek → taal"
        Analoog aan explain_part_of, maar voor related_to-ketens
        (idee #2 uit reasoning_engine_ideeen_roadmap.md).

        Bij een negatief antwoord (idee #5): zie
        _geen_bewijs_met_alternatief() hierboven.
        """
        found, pad = self.related_to_chained(source, target)
        if not found:
            return self._geen_bewijs_met_alternatief(
                source, target, relation_type="related_to",
                sjabloon="Ik zie geen verband tussen '{source}' en '{target}', "
                         "maar ik weet wel dat {source} gerelateerd is aan {alt}."
            )

        if len(pad) == 2:
            return f"Ja, {source} is gerelateerd aan {target}."

        stappen = " → ".join(pad)
        return f"Ja, {source} is gerelateerd aan {target}, via: {stappen}."

    # ---------------------------------------------------------
    # 7.5 Omgekeerde is_a-lookup — alle subtypes van een categorie
    # ---------------------------------------------------------
    def get_all_subtypes(self, target: str) -> list:
        """
        Geeft alle concepten terug die (direct of via een is_a-keten)
        naar 'target' verwijzen. Dit is NIET hetzelfde als de is_a-
        relatie omdraaien (dat zou inhoudelijk fout zijn) — het is een
        aparte, omgekeerde doorloop van de bestaande relatie-graaf.
        Voorbeeld: get_all_subtypes("dier") -> ["hond", "kat", "wolf",
        "grizzlybeer", "bruine beer", "beer", "zoogdier", ...]
        Nieuw (12 juli 2026), analoog qua opzet aan is_a_chained maar
        dan "achterstevoren": we doorlopen ALLE concepten en houden
        enkel diegene over waarvoor is_a_chained(concept, target) waar
        is.
        """
        target = target.lower().strip()
        subtypes = []

        for word in self.store.concepts.keys():
            if word == target:
                continue
            found, _ = self.is_a_chained(word, target)
            if found:
                subtypes.append(word)

        return subtypes

    # ---------------------------------------------------------
    # 7.6 get_all_parts — alle onderdelen van een geheel
    # ---------------------------------------------------------
    def get_all_parts(self, target: str, _visited: set = None) -> list:
        """
        Geeft alle concepten terug die (direct of via een part_of-
        keten) ONDERDEEL zijn van 'target'. In tegenstelling tot
        get_all_subtypes() hoeven we hier NIET alle concepten te
        doorlopen: part_of-relaties zijn al opgeslagen vanaf het kleine
        onderdeel richting het grote geheel (snaar → part_of → gitaar),
        dus we kunnen vanaf 'target' terugzoeken door alle concepten
        te vinden die DIRECT part_of 'target' zijn, en van daaruit
        recursief verder — zonder de hele conceptenlijst te doorlopen.

        Voorbeeld: als "snaar" part_of "gitaar" is, en "gitaar" part_of
        "orkest", dan geeft get_all_parts("orkest") terug:
        ["gitaar", "snaar"]

        _visited voorkomt oneindige recursie bij een (foutieve)
        part_of-cirkel in de data, zelfde patroon als bij
        part_of_chained().
        """
        target = target.lower().strip()

        if _visited is None:
            _visited = set()

        if target in _visited or len(_visited) >= self.MAX_DEPTH:
            return []

        _visited.add(target)

        parts = []
        for word in self.store.concepts.keys():
            if word == target:
                continue
            direct = self.relation_engine.get_relations(word, relation_type="part_of")
            if target in direct:
                parts.append(word)
                parts.extend(self.get_all_parts(word, _visited))

        return parts

    # ---------------------------------------------------------
    # 7.6b compare_concepts — vergelijking tussen 2 concepten
    # (idee #6 uit reasoning_engine_ideeen_roadmap.md)
    # ---------------------------------------------------------
    def compare_concepts(self, word_a: str, word_b: str) -> dict:
        """
        Vergelijkt ALLE relatietypes van 2 concepten (is_a, part_of/
        has_part, related_to, causes, enz. — alles wat
        get_all_relations() teruggeeft). Voor elk relatietype waar
        MINSTENS ÉÉN van de twee iets heeft, wordt opgesplitst in:
        - gedeeld: staat bij beide (bv. beide "is_a: zoogdier")
        - enkel_a: staat enkel bij word_a
        - enkel_b: staat enkel bij word_b

        Relatietypes waar BEIDE leeg zijn, worden volledig weggelaten
        -- bij de huidige, nog dunne concepts.json (veel concepten
        hebben maar 1-2 relatietypes ingevuld, sommige zelfs 0) zou
        anders elk vergelijkingsantwoord vol lege categorieën staan.
        Gebouwd en dit gedrag gekozen na controle op de echte data,
        8 augustus 2026.

        Geeft een dict terug:
        {
            "word_a": ..., "word_b": ...,
            "per_type": {
                "is_a": {"gedeeld": [...], "enkel_a": [...], "enkel_b": [...]},
                ...
            }
        }
        Puur data — de leesbare tekst wordt opgebouwd door de
        aanroeper (chat.py's on_compare_concepts()), zelfde
        scheiding tussen data en presentatie als export_concept()
        elders in dit bestand.
        """
        word_a = word_a.lower().strip()
        word_b = word_b.lower().strip()

        relaties_a = self.relation_engine.get_all_relations(word_a)
        relaties_b = self.relation_engine.get_all_relations(word_b)

        alle_types = set(relaties_a.keys()) | set(relaties_b.keys())

        per_type = {}
        for rel_type in alle_types:
            targets_a = set(relaties_a.get(rel_type, []))
            targets_b = set(relaties_b.get(rel_type, []))

            if not targets_a and not targets_b:
                continue

            per_type[rel_type] = {
                "gedeeld": sorted(targets_a & targets_b),
                "enkel_a": sorted(targets_a - targets_b),
                "enkel_b": sorted(targets_b - targets_a),
            }

        return {
            "word_a": word_a,
            "word_b": word_b,
            "per_type": per_type,
        }

    # ---------------------------------------------------------
    # 7.6c get_all_parts_with_property — multi-hop combinatie
    # (idee #4 uit reasoning_engine_ideeen_roadmap.md)
    # ---------------------------------------------------------
    def get_all_parts_with_property(self, target: str, property_value: str) -> list:
        """
        Combineert 2 bestaande queries na elkaar (multi-hop, idee #4):
        eerst get_all_parts(target) om alle onderdelen te vinden, dan
        per gevonden onderdeel get_properties() checken of
        property_value erbij zit.

        Voorbeeld uit de roadmap: "welke onderdelen van een fiets zijn
        rond?" -> get_all_parts_with_property("fiets", "rond").

        BEWUST dit ene, specifieke patroon (parts x property) i.p.v.
        een generieke combinatiemachine voor willekeurige query-paren
        -- kleiner en veiliger om te bouwen en te testen. Staat als
        volgend punt in nova_state.md om later uit te breiden naar
        andere combinaties (bv. subtypes x related_to), zie Kevin's
        keuze 8 augustus 2026.

        Puur symbolisch: hergebruikt enkel get_all_parts() en
        get_properties(), geen nieuwe opslag- of redeneerlogica.
        """
        property_value = property_value.lower().strip()

        alle_parts = self.get_all_parts(target)

        gefilterd = []
        for onderdeel in alle_parts:
            eigenschappen = self.relation_engine.get_properties(onderdeel)
            if property_value in eigenschappen:
                gefilterd.append(onderdeel)

        return gefilterd

# ---------------------------------------------------------
# 5. TeachEngine
# ---------------------------------------------------------
class TeachEngine:
    IRREGULAR_PLURALS = {
        "kinderen": "kind",
        "mensen": "mens",
        "eieren": "ei",
        "huizen": "huis",
        "bladeren": "blad",
        "koeien": "koe",
        "varkens": "varken",
        "lui": "luiaard",
        # Uitbreiding werkpunt 6 (15 augustus 2026) -- zelfde aanpak,
        # bewust beperkt tot vormen die de bestaande -en/-s-regel
        # hieronder NIET zelf al correct oplost (dus enkel woorden waar
        # simpelweg "-en" afhalen het verkeerde/geen bestaand concept
        # oplevert). Woorden als "boeken"->"boek" of "wegen"->"weg"
        # horen hier bewust NIET in, want die dekt de reguliere regel al.
        "steden": "stad",
        "schepen": "schip",
        "glazen": "glas",
        "gaten": "gat",
        "raden": "rad",
        "leden": "lid",
        "beenderen": "been",
        "kleren": "kleed",
        "goederen": "goed",
        "koningen": "koning",
        "vaten": "vat",
        "genen": "gen",
    }
    
    def __init__(self, store: ConceptStore, sense_engine: SenseEngine):
        self.store = store
        self.sense_engine = sense_engine
        

    def _normalize_plural_if_noun(self, word: str, pos: str) -> str:
        w = word.lower().strip()
        if pos == "verb":
            return w

        # Bugfix (27 nov 2026): een woord dat al als werkwoord in de
        # woordenlijst staat (bv. "roken" met pos verb) mag nooit tot
        # een naamwoord ("rok") worden platgeslagen.
        bestaand = self.store.get_concept(w)
        if bestaand and any(s.get("pos") == "verb" for s in bestaand.get("senses", [])):
            return w

        # 0) Irregular plurals
        if w in self.IRREGULAR_PLURALS:
            return self.IRREGULAR_PLURALS[w]

        # 1) bestaande logica: -en
        if w.endswith("en") and len(w) > 3:
            stem = w[:-2]
            if self.store.has_concept(stem):
                return stem
            # Punt 70: spellingswijzigingen bij -en, enkel als het woord zelf
            # GEEN concept is en het enkelvoud wel:
            #   dubbele medeklinker: landschappen -> landschapp -> landschap
            #   lange klinker:       bomen -> bom -> boom
            if not self.store.has_concept(w):
                if len(stem) > 3 and stem[-1] == stem[-2] and stem[-1] not in "aeiou":
                    if self.store.has_concept(stem[:-1]):
                        return stem[:-1]
                if len(stem) > 2 and stem[-1] not in "aeiou" and stem[-2] in "aeou" \
                        and stem[-3] not in "aeiou":
                    lang = stem[:-1] + stem[-2] + stem[-1]
                    if self.store.has_concept(lang):
                        return lang
                # Enkelvoud op -e: groenten -> groente (alleen "n" weg)
                if self.store.has_concept(w[:-1]):
                    return w[:-1]

        # 1b) auto's -> auto (punt 70)
        if w.endswith("'s") and len(w) > 3 and not self.store.has_concept(w):
            if self.store.has_concept(w[:-2]):
                return w[:-2]

        # 2) nieuwe simpele logica: -s
        if w.endswith("s") and len(w) > 3:
            stem = w[:-1]
            if self.store.has_concept(stem):
                return stem

        return w

    def teach(self, word: str, definition: str, source: str = "user") -> dict:
        word = word.lower().strip()
        definition = definition.strip()

        # 1. voorlopige POS bepalen op basis van originele vorm
        pos_guess = self.sense_engine.detect_pos(word)

        # 2. meervoud-normalisatie alleen als het geen verb is
        word = self._normalize_plural_if_noun(word, pos_guess)

        # 2B. Meervoud-definitie blokkeren
        if definition.startswith("meerdere ") or definition.startswith("veel "):
            concept = self.store.ensure_concept(word)
            if concept["senses"]:
                concept["senses"][0]["examples"].append(definition)
                concept["metadata"]["updated_at"] = datetime.utcnow().isoformat()
                self.sense_engine._audit_sense(
                    concept, concept["senses"][0],
                    event_type="example_add", source=source,
                    old_value=None, new_value=definition
                )
                self.store.touch_concept(word, concept["senses"][0].get("confidence"))
                self.store.save()
                return concept["senses"][0]

        # 3. unknown upgraden
        upgraded = self.sense_engine.upgrade_unknown_sense(
            word, definition, source=source,
            confidence=1.0 if source == "user" else 0.7
        )
        # Bug #47-fix (24 oktober 2026): een eerder afgewezen definitie
        # geeft hier een "blocked"-signaal terug (net als add_sense()
        # hieronder). Doorgeven aan de aanroeper; GEEN is_a-extractie.
        if isinstance(upgraded, dict) and upgraded.get("blocked") == "rejected":
            return upgraded
        if upgraded:
            # Trust state (punt 3, 6 augustus 2026): de sense zelf wordt
            # hierboven al confirmed (Kevin typte deze definitie). De
            # is_a-relatie die hieronder uit diezelfde tekst wordt
            # GERADEN blijft bewust apart unverified -- Kevin bevestigde
            # de definitie, niet noodzakelijk de afgeleide categorie.
            self._auto_extract_is_a(word, definition, upgraded)  # NIEUW
            return upgraded

        # 4. definitieve POS (na normalisatie)
        pos = self.sense_engine.detect_pos(word)

        sense = self.sense_engine.add_sense(
            word=word,
            definition=definition,
            source=source,
            confidence=1.0 if source == "user" else 0.7,
            pos=pos
        )

        # Bug #32-fix (8 augustus 2026): add_sense() geeft nu een
        # "blocked"-signaal terug i.p.v. een sense, als de definitie
        # matcht met een eerder AFGEWEZEN (rejected) sense. Dat mag hier
        # NOOIT stilzwijgend als een normale, geslaagde sense behandeld
        # worden -- dus geven we het signaal gewoon door aan de
        # aanroeper (SemanticConceptsModule/wikipedia_teacher.py), die
        # wél toegang heeft tot de chat om Kevin hierover te informeren
        # of te vragen. _auto_extract_is_a() wordt hier bewust NIET op
        # aangeroepen, want er is niets nieuws om relaties uit te halen.
        if isinstance(sense, dict) and sense.get("blocked") == "rejected":
            return sense

        # Trust state: zie opmerking hierboven -- zelfde redenering.
        self._auto_extract_is_a(word, definition, sense)  # NIEUW
        return sense

    def _auto_extract_is_a(self, word: str, definition: str, sense: dict) -> None:
        """
        Extraheert automatisch een is_a relatie uit een definitie.
        "een vrucht met een harde pit" → is_a: vrucht
        "een dier dat blaft"           → is_a: dier
        "een soort voertuig"           → is_a: voertuig

        Bugfix #7 (18 juli 2026): uitgebreid met twee nieuwe patronen.
        De oorspronkelijke drie patronen hierboven verwachten allemaal
        dat de definitie LETTERLIJK BEGINT met "een ..." — maar bijna
        elke Wikipedia-definitie in concepts.json volgt in de praktijk
        het patroon "[Het woord zelf] is een X die/dat/...", waarbij
        het woord zelf eerst genoemd wordt. Bijvoorbeeld:
          "Een fiets is een voertuig dat..."    → is_a: voertuig
          "Een planeet is een hemellichaam..."  → is_a: hemellichaam
          "De Octopoda zijn een orde binnen..." → is_a: orde
        Geen van de eerste drie patronen ving dit op, waardoor bijna
        alle Wikipedia-afkomstige definities nooit een automatische
        is_a-relatie kregen. Patroon 4/5/6 hieronder lossen dit op.

        Daarnaast zijn "waarmee/waarin/waaruit/waardoor/waarop/
        waarvoor" toegevoegd naast het bestaande losse "waar", omdat
        definities zoals "een apparaat waarmee gegevens..." anders
        gemist werden (het samengestelde voorzetsel-woord matchte niet
        met enkel "waar" gevolgd door een woordgrens).

        BEWUST NIET meegenomen (te onbetrouwbaar voor pure regex,
        apart werkpuntje voor later): definities met een bijvoeglijk
        naamwoord vlak na "een" en vóór het echte target-zelfstandig-
        naamwoord, zoals "een grote, niet-giftige slang" (target zou
        "slang" moeten zijn, niet "grote"). Dat vraagt een POS-check
        per woord (via detect_pos()) i.p.v. een simpele regex-match,
        en verhoogt het risico op foute matches — bewust uitgesteld.
        """
        import re
        t = definition.lower().strip()
        stopwords = {"de", "het", "een", "ook", "wel", "niet", "van", "en", "of"}
        bijvoeglijk = {"groot", "klein", "lang", "breed", "hoog", "laag", "oud",
                       "nieuw", "goed", "slecht", "bekend", "veel", "weinig"}
        # Punt 26 (9 december 2026): vage doelwoorden. Bij de controle van 61
        # afgeleide is_a-relaties moest bijna een kwart worden afgewezen omdat
        # het eerste woord na "een" te algemeen was ("een toestel waarmee ...").
        # Zo'n woord zegt niets over wat iets IS, dus we leiden het niet af.
        # De lijst staat sinds 12 december 2026 in core/vage_doelwoorden.py
        # (gedeeld met wikipedia_teacher.py).
        from core.vage_doelwoorden import VAGE_DOELWOORDEN
        vaag = VAGE_DOELWOORDEN

        # Voorzetsel-achtige woorden waarop een relatieve bijzin kan
        # volgen — inclusief de samengestelde "waar+voorzetsel"-vormen
        # (waarmee, waarin, waaruit, waardoor, waarop, waarvoor), die
        # voorheen ontbraken naast het losse "waar".
        volgwoorden = (
            r"met|die|dat|van|voor|uit|waar|om"
            r"|waarmee|waarin|waaruit|waardoor|waarop|waarvoor"
        )

        target = None

        # "een X met/die/dat/van/voor/uit/waar(mee/in/...)/om..."
        m = re.match(rf"een\s+(\w+)\s+(?:{volgwoorden})\b", t)
        if m:
            target = m.group(1)

        # "een soort/type X"
        if not target:
            m = re.match(r"een\s+(?:soort|type|vorm)\s+(?:van\s+)?(\w+)", t)
            if m:
                target = m.group(1)

        # "een X" alleen (zonder extra woorden)
        if not target:
            m = re.match(r"een\s+(\w+)$", t)
            if m:
                target = m.group(1)

        # NIEUW — Patroon 4: "[...] is een X met/die/dat/waarmee/..."
        # Het woord zelf staat voorop de zin ("Een fiets IS EEN
        # voertuig dat..."), dus we zoeken niet vanaf het begin van de
        # zin (re.match) maar ergens IN de zin (re.search).
        if not target:
            m = re.search(rf"\bis\s+een\s+(\w+)\s+(?:{volgwoorden})\b", t)
            if m:
                target = m.group(1)

        # NIEUW — Patroon 5: "[...] zijn een X met/die/dat/..." (voor
        # meervoud-onderwerpen, bv. "De Octopoda ZIJN EEN orde binnen...")
        if not target:
            m = re.search(rf"\bzijn\s+een\s+(\w+)\s+(?:{volgwoorden})\b", t)
            if m:
                target = m.group(1)

        # NIEUW — Patroon 6: "[...] is een X" zonder vervolg (kortere
        # definities zonder relatieve bijzin erna)
        if not target:
            m = re.search(r"\bis\s+een\s+(\w+)$", t)
            if m:
                target = m.group(1)

        if not target:
            return
        if target in stopwords or target in bijvoeglijk or target in vaag or len(target) <= 2:
            return
        if target == word:
            return

        # Relatie toevoegen als die nog niet bestaat (via de centrale
        # schrijfroute, die ook een audit-regel schrijft)
        rel = {
            "type": "is_a",
            "target": target,
            "confidence": 0.9,
            "source": "auto_extract",
            # Trust state (punt 3, 6 augustus 2026): automatisch uit
            # een definitie geëxtraheerd, nooit door Kevin bevestigd
            # -> unverified totdat hij het bevestigt of afwijst.
            "status": "unverified",
            "created_at": datetime.utcnow().isoformat()
        }
        if self.store.add_auto_relation(word, sense, rel):
            self.store.save()

    def auto_learn(self, word: str) -> dict:
        word = word.lower().strip()

        pos_guess = self.sense_engine.detect_pos(word)

        # Bugfix (27 juli 2026): functiewoorden (bijwoorden/voorzetsels,
        # zie detect_pos()'s nieuwe FUNCTIEWOORDEN-check) mogen nooit
        # als concept aangemaakt worden -- dit was exact de bron van de
        # 11 resterende ruis-concepten (drink, graag, speel, vind, ...)
        # in concepts.json. Geeft een "leeg" resultaat terug i.p.v. een
        # nieuw concept, zodat de aanroeper weet dat hier bewust niets
        # geleerd is.
        if pos_guess == "function":
            return {"definition": "unknown", "pos": "function", "geweigerd": True}

        word = self._normalize_plural_if_noun(word, pos_guess)

        concept = self.store.ensure_concept(word)

        for s in concept["senses"]:
            if s.get("definition") == "unknown":
                return s

        pos = self.sense_engine.detect_pos(word)
        return self.sense_engine.add_sense(
            word=word,
            definition="unknown",
            source="auto",
            confidence=0.1,
            pos=pos
        )


# ---------------------------------------------------------
# 6. RelationParser
# ---------------------------------------------------------
class RelationParser:
    # Woorden die NOOIT als nieuw subject/object mogen dienen voor een
    # automatisch aangemaakt "unknown"-concept. Dit zijn vraagwoorden,
    # tussenwerpsels en functiewoorden die toevallig binnen een patroon
    # als " is een ", " lijkt op ", " zijn " kunnen vallen in gewone
    # chatzinnen die GEEN echte kennisrelatie beschrijven (bv. "dat lijkt
    # op wat ik bedoelde"). Bestaande concepten worden hier NOOIT door
    # geblokkeerd -- enkel het aanmaken van NIEUWE unknown-ruis wordt
    # tegengehouden (zie is_ruiswoord()).
    STOPWOORDEN = {
        "lijkt", "synoniem", "oke", "oké", "wat", "nova", "emergence",
        "wie", "hoe", "heet", "dank", "helpt", "echt", "snap", "bedoelt",
        "even", "helemaal", "focussen", "stuk", "snel", "elegant", "hoor",
        "warm", "welke", "ken", "waarop", "waarin", "waaruit", "waardoor",
        "waarvoor", "dat", "die", "dit", "deze", "het", "een", "de",
    }

    def __init__(self):
        self.relation_mapping = {
            " is een soort van ": "is_a",
            " is een soort ": "is_a",
            " is een ": "is_a",
            " zijn ": "is_a",
            " is het tegenovergestelde van ": "antonym",
            " is het synoniem van ": "synonym",
            " is synoniem van ": "synonym",
            " hoort bij ": "part_of",
            " is onderdeel van ": "part_of",
            " is deel van ": "part_of",
            " bestaat uit ": "part_of",
            " lijkt op ": "related_to",
            " wordt gebruikt voor ": "used_for",
            " gebruik je voor ": "used_for",
            " veroorzaakt ": "causes",
            " zorgt voor ": "causes",
            " leidt tot ": "causes",
            " is een eigenschap van ": "property_of",
            " is een kenmerk van ": "property_of",
            " is een voorbeeld van ": "instance_of",
            " is een instantie van ": "instance_of",
        }

    def detect_relation(self, sentence: str) -> Optional[Dict[str, str]]:
        text = " " + sentence.strip().lower() + " "
        # 24 december 2026: het LANGSTE patroon eerst. Anders won " is een " altijd
        # van " is een eigenschap van " (en kenmerk/voorbeeld/instantie), en werd
        # "golflengte is een eigenschap van golf" gelezen als is_a "eigenschap van golf".
        for pattern, rel_type in sorted(self.relation_mapping.items(),
                                        key=lambda kv: len(kv[0]), reverse=True):
            if pattern in text:
                return {
                    "pattern": pattern,
                    "relation_type": rel_type
                }
        return None

    def is_ruiswoord(self, woord: str) -> bool:
        """
        True als 'woord' een vraagwoord/tussenwerpsel/functiewoord is
        dat NIET als nieuw unknown-concept mag worden aangemaakt.
        Wordt enkel geraadpleegd als het woord nog GEEN bestaand concept
        is -- bestaande concepten (ook al staan ze toevallig in deze
        lijst) worden hier nooit door geraakt.
        """
        # 5 oktober 2026: naast de eigen lijst ook de gedeelde
        # stopwoordenlijst (core/nl_stopwoorden.py).
        w = woord.strip().lower()
        return w in self.STOPWOORDEN or w in STOPWOORDEN

    def parse_relation(self, sentence: str, pattern: str) -> Optional[Dict[str, str]]:
        text = sentence.strip()

        # Gebruik lowercase voor detectie
        lower = " " + text.lower() + " "
        idx = lower.find(pattern)
        if idx == -1:
            return None

        # Slice op basis van lower, maar map terug naar originele text
        # Bereken begin/eind op basis van lower
        start_left = idx
        end_left = idx + len(pattern)

        # Haal de substrings uit lower
        left_lower = lower[:start_left].strip()
        right_lower = lower[end_left:].strip()

        # Vind deze substrings terug in originele text
        # (veiligste manier zonder indexverschuiving)
        left = text[:len(left_lower)].strip()
        right_len = len(right_lower)
        right = text[-right_len:].strip() if right_len > 0 else ""

        # BUGFIX (11 juli 2026): 'right' kapte voorheen niet af bij de
        # eerstvolgende zinsgrens, waardoor bij meerdere zinnen in één
        # keer geplakt (bv. een alinea tekst) de HELE rest van de tekst
        # als object werd meegenomen i.p.v. enkel de huidige zin.
        # We knippen 'right' daarom af bij het eerste zinseinde-teken.
        for eind_teken in [". ", "! ", "? ", "\n"]:
            pos = right.find(eind_teken)
            if pos != -1:
                right = right[:pos]
        # Ook een punt/uitroepteken/vraagteken helemaal aan het einde
        # van 'right' zelf (laatste zin van de tekst) moet nog worden
        # afgekapt, want de loop hierboven vindt enkel tekens MET een
        # spatie erna.
        right = right.rstrip(".!?").strip()

        # BUGFIX 2 (11 juli 2026): zelfs binnen ÉÉN zin kan 'right' nog
        # een bijzin bevatten (bv. "berg waaruit gesmolten gesteente
        # ... komen"), waardoor het object voor een is_a-relatie veel
        # te lang en beschrijvend wordt i.p.v. een kort begrip zoals
        # "berg". We knippen 'right' daarom ook af bij de eerste
        # bijzin-marker die met een spatie ervoor voorkomt.
        bijzin_markers = [
            " waaruit ", " waarbij ", " waarvan ", " waarmee ", " waarop ",
            " waar ", " die ", " dat ", " wat ", " wie ",
        ]
        right_lower_check = " " + right.lower() + " "
        cut_pos = None
        for marker in bijzin_markers:
            pos = right_lower_check.find(marker)
            if pos != -1:
                # pos is index in de met-spaties-omhulde lowercase versie,
                # dus -1 om te corrigeren naar de echte 'right'-index
                real_pos = pos - 1
                if cut_pos is None or real_pos < cut_pos:
                    cut_pos = real_pos
        if cut_pos is not None and cut_pos > 0:
            right = right[:cut_pos].strip()

        # Lidwoorden strippen
        left = self._strip_articles(left)
        right = self._strip_articles(right)

        if not left or not right:
            return None

        return {
            "subject": left,
            "object": right
        }

    def _strip_articles(self, phrase: str) -> str:
        phrase = phrase.strip()
        lower = phrase.lower()

        articles = ["een ", "de ", "het "]
        for art in articles:
            if lower.startswith(art):
                # strip op basis van lower, maar slice op originele phrase
                return phrase[len(art):].strip()

        return phrase


# ---------------------------------------------------------
# 7. RelationFlowEngine
# ---------------------------------------------------------
class RelationFlowEngine:
    def __init__(self, store, sense_engine, relation_engine, event_bus):
        self.store = store
        self.sense_engine = sense_engine
        self.relation_engine = relation_engine
        self.event_bus = event_bus
        self.pending_relation = None

    def _sense_id_met_nummer(self, word, nummer):
        """sense_id van betekenis <nummer> van <word> (bv. "baan#2"), of None
        als die niet bestaat, afgewezen is of nog geen echte definitie heeft."""
        gezocht = f"{word.strip().lower()}#{nummer}"
        for s in self.sense_engine.get_senses(word):
            if (s.get("sense_id") == gezocht and s.get("status") != "rejected"
                    and s.get("definition") != "unknown"):
                return s["sense_id"]
        return None

    def start_relation_flow(self, subject, relation_type, obj,
                            subject_nr=None, object_nr=None):
        subject = subject.strip()
        obj = obj.strip()

        # 24 december 2026: "baan#2 is een weg" kiest zelf betekenis 2 van baan
        # (en "... is een bank#1" betekenis 1 van bank), zonder de vraag
        # "welke betekenis bedoel je?". Bestaat die betekenis niet, dan stopt het hier.
        subject_sense_vast = None
        object_sense_vast = None
        for woord, nr, rol in ((subject, subject_nr, "subject"), (obj, object_nr, "object")):
            if not nr:
                continue
            sid = self._sense_id_met_nummer(woord, nr)
            if sid is None:
                self.pending_relation = None
                self._send_chat(f"'{woord}' heeft geen actieve betekenis {nr}. "
                                f"Ik heb niets opgeslagen.")
                return
            if rol == "subject":
                subject_sense_vast = sid
            else:
                object_sense_vast = sid

        # Eerder afgewezen? Dan niet opnieuw vragen, maar zeggen waarom.
        if self.relation_engine.is_afgewezen(subject, relation_type, obj):
            self.pending_relation = None
            self._send_chat(
                f"Dat heb je eerder afgewezen: '{subject}' "
                f"{self._rel_tekst(relation_type)} '{obj}'. Ik sla het niet opnieuw op."
            )
            return

        self.pending_relation = {
            "subject": subject,
            "object": obj,
            "relation_type": relation_type,
            "subject_sense_id": None,
            "object_sense_id": None,
            "state": None
        }

        # 1. Subject-senses ophalen
        subject_senses = self.sense_engine.get_senses(subject)
        subject_real = [s for s in subject_senses if s.get("definition") != "unknown" and s.get("status") != "rejected"]

        # 1A. Sense-choice voor subject
        if subject_sense_vast:
            self.pending_relation["subject_sense_id"] = subject_sense_vast
        elif len(subject_real) > 1:
            self.pending_relation["state"] = "sense_choice_subject"
            self._ask_sense_choice(subject, subject_real, target="subject")
            return
        elif len(subject_real) == 1:
            self.pending_relation["subject_sense_id"] = subject_real[0]["sense_id"]
        elif subject_senses:
            self.pending_relation["subject_sense_id"] = subject_senses[0]["sense_id"]
        else:
            s = self.sense_engine.add_sense(subject, "unknown", source="auto", confidence=0.1)
            self.pending_relation["subject_sense_id"] = s["sense_id"]

        # 2. Object-senses ophalen
        object_senses = self.sense_engine.get_senses(obj)
        object_real = [s for s in object_senses if s.get("definition") != "unknown" and s.get("status") != "rejected"]

        # 2A. Sense-choice voor object
        if object_sense_vast:
            self.pending_relation["object_sense_id"] = object_sense_vast
        elif len(object_real) > 1:
            self.pending_relation["state"] = "sense_choice_object"
            self._ask_sense_choice(obj, object_real, target="object")
            return
        elif len(object_real) == 1:
            self.pending_relation["object_sense_id"] = object_real[0]["sense_id"]
        elif object_senses:
            self.pending_relation["object_sense_id"] = object_senses[0]["sense_id"]
        else:
            s = self.sense_engine.add_sense(obj, "unknown", source="auto", confidence=0.1)
            self.pending_relation["object_sense_id"] = s["sense_id"]

        # 3. Beide senses bekend → confirm
        self.pending_relation["state"] = "confirm"
        self._ask_confirm()

    def handle_sense_choice(self, user_input: str):
        if not self.pending_relation:
            return

        state = self.pending_relation.get("state")
        if state not in ("sense_choice_subject", "sense_choice_object"):
            return

        user_input = user_input.strip().lower()

        try:
            idx = int(user_input) - 1
        except ValueError:
            self._send_chat("Ik begrijp je keuze niet. Kies een nummer.")
            return

        target = "subject" if state == "sense_choice_subject" else "object"
        word = self.pending_relation[target]

        senses = self.sense_engine.get_senses(word)
        real_senses = [s for s in senses if s.get("definition") != "unknown" and s.get("status") != "rejected"]

        if idx < 0 or idx >= len(real_senses):
            self._send_chat("Dat nummer staat niet in de lijst. Kies opnieuw.")
            return

        chosen = real_senses[idx]
        self.pending_relation[f"{target}_sense_id"] = chosen["sense_id"]

        # Als subject gekozen is → object nog checken
        if state == "sense_choice_subject":
            obj = self.pending_relation["object"]
            object_senses = self.sense_engine.get_senses(obj)
            object_real = [s for s in object_senses if s.get("definition") != "unknown" and s.get("status") != "rejected"]

            if len(object_real) > 1:
                self.pending_relation["state"] = "sense_choice_object"
                self._ask_sense_choice(obj, object_real, target="object")
                return
            elif len(object_real) == 1:
                self.pending_relation["object_sense_id"] = object_real[0]["sense_id"]
            elif object_senses:
                self.pending_relation["object_sense_id"] = object_senses[0]["sense_id"]
            else:
                s = self.sense_engine.add_sense(obj, "unknown", source="auto", confidence=0.1)
                self.pending_relation["object_sense_id"] = s["sense_id"]

        # Beide senses bekend → confirm
        self.pending_relation["state"] = "confirm"
        self._ask_confirm()

    def handle_confirm(self, user_input: str):
        if not self.pending_relation:
            return

        answer = user_input.strip().lower()
        subject = self.pending_relation["subject"]
        obj = self.pending_relation["object"]
        rel_type = self.pending_relation["relation_type"]

        if answer in ("ja", "yes", "y"):
            # Bug #49-fix (24 oktober 2026): de return van add_relation()
            # wordt nu gelezen. False betekent: de relatie bestond al
            # (dedup), of de sense werd niet gevonden. Voorheen meldde
            # Nova in beide gevallen "Oké, ik onthoud..." terwijl er niets
            # veranderde.
            sense_id = self.pending_relation["subject_sense_id"]
            # Punt 65: de betekenis van het doelwoord die Kevin koos ("welke betekenis van
            # toren?") of die vaststond, wordt mee bewaard. Een betekenis zonder echte
            # definitie (nieuw woord) telt niet: daar is nog niets te kiezen.
            doel_sense_id = self._echte_doelbetekenis(
                obj, self.pending_relation.get("object_sense_id"))
            opgeslagen = self.relation_engine.add_relation(
                subject,
                rel_type,
                obj,
                sense_id=sense_id,
                target_sense_id=doel_sense_id
            )
            if opgeslagen:
                self._send_chat(f"Oké, ik onthoud: '{subject}' {self._rel_tekst(rel_type)} '{obj}'.")
            else:
                self._send_chat(self._tekst_niet_opgeslagen(subject, rel_type, obj, sense_id))
            self.pending_relation = None
            return

        if answer in ("nee", "no", "n"):
            self._send_chat("Oké, ik sla deze relatie niet op.")
            self.pending_relation = None
            return

        self._send_chat("Kun je dat beantwoorden met 'ja' of 'nee'?")

    def _echte_doelbetekenis(self, woord, sense_id):
        """sense_id als die bij `woord` hoort en een echte definitie heeft, anders None."""
        if not sense_id:
            return None
        for s in self.sense_engine.get_senses(woord):
            if (s.get("sense_id") == sense_id and s.get("status") != "rejected"
                    and s.get("definition") not in (None, "", "unknown")):
                return sense_id
        return None

    # Nederlandse zinsdelen per relatietype (Fase 8.2, 11 oktober 2026).
    # Voorheen stond dit lokaal in _ask_confirm() en ontbrak "causes",
    # waardoor Nova "'regen' causes 'modder'" zei.
    _REL_TEKSTEN = {
        "is_a": "is een soort van",
        "part_of": "is onderdeel van",
        "has_part": "heeft als onderdeel",
        "synonym": "is synoniem van",
        "antonym": "is het tegenovergestelde van",
        "related_to": "lijkt op",
        "causes": "veroorzaakt",
        "used_for": "wordt gebruikt voor",
        "instance_of": "is een voorbeeld van",
        "property_of": "is een eigenschap van",
    }

    def _rel_tekst(self, rel_type):
        return self._REL_TEKSTEN.get(rel_type, rel_type)

    def _tekst_niet_opgeslagen(self, subject, rel_type, obj, sense_id):
        """
        Bug #49-fix (24 oktober 2026): eerlijke melding als add_relation()
        False gaf. Kijkt zelf in de sense waarom: afgewezen, al bekend, of
        iets anders (dan eerlijk 'lukte niet').
        """
        zin = f"'{subject}' {self._rel_tekst(rel_type)} '{obj}'"
        concept = self.store.get_concept(subject.lower().strip())
        sense = None
        if concept:
            sense = next(
                (s for s in concept.get("senses", []) if s.get("sense_id") == sense_id),
                None,
            )
        if sense:
            for rel in sense.get("relations", []):
                if rel.get("type") == rel_type and rel.get("target") == obj.lower().strip():
                    if rel.get("status") == "rejected":
                        return (f"Ik had eerder al afgewezen dat {zin}. "
                                f"Ik heb het niet opnieuw opgeslagen.")
                    return f"Dat wist ik al: {zin}. Er is niets veranderd."
        return f"Dat lukte niet: ik kon {zin} niet opslaan."

    def _ask_confirm(self):
        subject = self.pending_relation["subject"]
        obj = self.pending_relation["object"]
        rel_type = self.pending_relation["relation_type"]

        rel_text = self._rel_tekst(rel_type)

        self._send_chat(f"Mag ik onthouden dat '{subject}' {rel_text} '{obj}'?")

    def _ask_sense_choice(self, word, senses, target):
        lines = [f"Ik ken meerdere betekenissen voor '{word}'. Welke bedoel je?"]
        for i, s in enumerate(senses, start=1):
            definition = s.get("definition") or "onbekend"
            lines.append(f"{i}. {definition}")
        lines.append("Antwoord met het nummer van de juiste betekenis.")
        self._send_chat("\n".join(lines))

    def _send_chat(self, text: str):
        self.event_bus.publish("chat_response", {
            "source": "semantic",
            "text": text
        })


# ---------------------------------------------------------
# 8. SemanticConceptsModule
# ---------------------------------------------------------
class SemanticConceptsModule:

    def __init__(self, event_bus, memory_module=None):
        self.event_bus = event_bus
        self.memory = memory_module

        self.store = ConceptStore()
        self.sense_engine = SenseEngine(self.store)
        self.relation_engine = RelationEngine(self.store, self.sense_engine)
        self.reasoning_engine = ReasoningEngine(self.store, self.relation_engine)  # NIEUW
        self.teach_engine = TeachEngine(self.store, self.sense_engine)
        self.parser = RelationParser()
        # Bug #32-fix (8 augustus 2026): losse pending-state voor de
        # "wil je deze eerder afgewezen sense echt heractiveren?"-vraag.
        # Analoog aan flow_engine.pending_relation hieronder, maar een
        # eigen, kleinere state -- dit gaat over sense-reactivatie, niet
        # over een nieuwe relatie tussen twee woorden.
        self.pending_reactivation = None
        # 30 oktober 2026: wachtende "welke betekenis bedoel je?"-vraag bij
        # een meerduidig woord. None = er wacht niets.
        self.pending_definitie_keuze = None
        self.flow_engine = RelationFlowEngine(
            self.store, self.sense_engine, self.relation_engine, event_bus
        )

        event_bus.subscribe("teach_concept", self._on_teach_event)
        event_bus.subscribe("teach_pos", self._on_teach_pos)
        event_bus.subscribe("teach_example", self._on_teach_example)
        event_bus.publish("module_loaded", {"name": "semantic"})

    # Publieke API
    def _send_chat(self, text: str):
        self.event_bus.publish("chat_response", {
            "source": "semantic",
            "text": text
        })

    def teach(self, word, definition, source="user"):
        result = self.teach_engine.teach(word, definition, source=source)

        # Bug #32-fix (8 augustus 2026): TeachEngine.teach() geeft een
        # "blocked"-signaal terug i.p.v. een sense als de definitie
        # matcht met een eerder afgewezen (rejected) sense. Hier, op
        # module-niveau, hebben we wél toegang tot event_bus om Kevin
        # hierover te informeren -- dat kon TeachEngine zelf niet.
        if isinstance(result, dict) and result.get("blocked") == "rejected":
            sense = result["sense"]
            if source == "user":
                # Kevin zelf biedt de tekst opnieuw aan -> expliciet
                # vragen i.p.v. stilzwijgend heractiveren.
                self.pending_reactivation = {
                    "word": word.lower().strip(),
                    "sense_id": sense.get("sense_id"),
                    "definition": definition,
                    "source": source,
                    "confidence": result.get("attempted_confidence", 1.0),
                }
                self._send_chat(
                    f"Ik had '{word}' → \"{sense.get('definition')}\" eerder al "
                    f"afgewezen. Wil je dit echt opnieuw bevestigen? (ja/nee)"
                )
            else:
                # Een niet-user-bron (wikipedia/auto/auto_extract) mag
                # dit nooit zelf beslissen -- enkel melden, niets
                # aanpassen aan de bestaande rejected sense.
                self._send_chat(
                    f"Een nieuwe bron ({source}) leverde voor '{word}' dezelfde "
                    f"betekenis op die je eerder al had afgewezen — genegeerd, "
                    f"laat het weten als je dit toch wil heroverwegen."
                )
            return result

        return result

    def handle_reactivation_confirm(self, user_input: str):
        """
        Bug #32-fix (8 augustus 2026): tegenhanger van RelationFlowEngine.
        handle_confirm() hierboven, maar dan voor de "wil je deze eerder
        afgewezen sense echt heractiveren?"-vraag. Zelfde ja/nee-patroon,
        zelfde manier van aanroepen vanuit intent_router.py (via
        pending_reactivation als "is er iets aan het wachten?"-check,
        analoog aan hoe flow_engine.pending_relation al gebruikt wordt).
        """
        if not self.pending_reactivation:
            return

        answer = user_input.strip().lower()
        pending = self.pending_reactivation

        if answer in ("ja", "yes", "y"):
            concept = self.store.get_concept(pending["word"])
            if not concept:
                self._send_chat("Dat woord kon ik niet meer terugvinden.")
                self.pending_reactivation = None
                return

            for s in concept["senses"]:
                if s.get("sense_id") == pending["sense_id"]:
                    old_status = s.get("status")
                    s["status"] = "confirmed"
                    s["confidence"] = pending["confidence"]
                    concept["metadata"]["updated_at"] = datetime.utcnow().isoformat()
                    self.sense_engine._audit_sense(
                        concept, s, "sense_reactivated", pending["source"],
                        old_value=old_status, new_value="confirmed",
                        extra={"reden": "Kevin bevestigde expliciet opnieuw"}
                    )
                    self.store.touch_concept(pending["word"], s.get("confidence"))
                    self.store.save()
                    self._send_chat(
                        f"Oké, ik onthoud '{pending['word']}' → "
                        f"\"{s.get('definition')}\" weer opnieuw."
                    )
                    break
            self.pending_reactivation = None
            return

        if answer in ("nee", "no", "n"):
            self._send_chat("Oké, ik laat het zoals het was — afgewezen blijft afgewezen.")
            self.pending_reactivation = None
            return

        self._send_chat("Kun je dat beantwoorden met 'ja' of 'nee'?")

    def auto_learn(self, word):
        return self.teach_engine.auto_learn(word)

    def get_senses(self, word):
        return self.sense_engine.get_senses(word)

    # Temporal Semantics, Fase 9.1
    def set_ontstaan(self, word, jaar, source="user"):
        return self.sense_engine.set_ontstaan(word, jaar, source=source)

    def get_ontstaan(self, word):
        return self.sense_engine.get_ontstaan(word)

    # Temporal Semantics, Fase 9.2
    def add_periode(self, word, van, tot, label, source="user"):
        return self.sense_engine.add_periode(word, van, tot, label, source=source)

    def get_periodes(self, word):
        return self.sense_engine.get_periodes(word)

    def get_periode_in(self, word, jaar):
        return self.sense_engine.get_periode_in(word, jaar)

    def clear_periodes(self, word, source="user"):
        return self.sense_engine.clear_periodes(word, source=source)

    # Temporal Semantics, Fase 9.3
    def get_all_ontstaan(self):
        return self.sense_engine.get_all_ontstaan()

    def get_meaning(self, word, context_words=None):
        # 1. normaliseer meervoud → enkelvoud
        pos_guess = self.sense_engine.detect_pos(word)
        word = self.teach_engine._normalize_plural_if_noun(word, pos_guess)

        # 2. Bug #10-fix, stap 7: als context_words zelf geen duidelijke
        # sense oplevert (bv. te korte zin, "wat is python?" zonder
        # verdere aanwijzingen), kijken we of Kevin hiervoor ooit een
        # voorkeur heeft ingesteld via kevin_profile.py. Vindt
        # get_best_definition() zelf al iets via context_words, dan
        # komt deze voorkeur er nooit meer aan te pas (zie
        # get_best_definition() zelf: context_words heeft voorrang).
        #
        # We bepalen dit HIER (i.p.v. binnenin get_best_definition())
        # omdat enkel SemanticConceptsModule toegang heeft tot
        # event_bus.modules, en dus tot kevin_profile.
        voorkeur_sense_id = None
        if not context_words or not self.sense_engine.detect_sense(word, context_words):
            kevin_profile = self.event_bus.modules.get("kevin_profile") if self.event_bus else None
            if kevin_profile is not None:
                try:
                    voorkeur_sense_id = kevin_profile.get_sense_voorkeur(word)
                except Exception:
                    voorkeur_sense_id = None

        if voorkeur_sense_id:
            senses = self.sense_engine.get_senses(word)
            for s in senses:
                if s.get("sense_id") == voorkeur_sense_id and s.get("definition") != "unknown":
                    return s.get("definition")
            # Voorkeur verwijst naar een sense die niet (meer) bestaat
            # -> gewoon laten doorvallen naar de normale route hieronder.

        # 3. zoek definitie (met optionele sense-disambiguatie, Bug #10)
        return self.sense_engine.get_best_definition(word, context_words)

    # ---------------------------------------------------------
    # Betekenis-keuze bij meerduidige woorden (30 oktober 2026)
    # ---------------------------------------------------------
    _ORDINALEN = {
        "1e": 1, "eerste": 1,
        "2e": 2, "tweede": 2,
        "3e": 3, "derde": 3,
        "4e": 4, "vierde": 4,
        "5e": 5, "vijfde": 5,
    }

    def get_betekenis_keuzes(self, word, context_words=None):
        """
        Geeft (woord, lijst_senses) terug als 'word' meerdere echte
        betekenissen heeft EN er geen aanwijzing is welke bedoeld is.
        Anders None (dan is er niets te vragen).

        Geen vraag nodig als:
        - het woord minder dan 2 echte (niet-afgewezen) betekenissen heeft;
        - de zin zelf een signaalwoord bevat (detect_sense vindt een winnaar);
        - Kevin ooit een voorkeur instelde ("onthoud sense <woord>")
          die naar een bestaande sense verwijst.

        De beste sense (hoogste confidence) staat altijd als eerste.
        Puur symbolisch, geen ML.
        """
        try:
            pos_guess = self.sense_engine.detect_pos(word)
            woord = self.teach_engine._normalize_plural_if_noun(word, pos_guess)
        except Exception:
            woord = word
        woord = (woord or "").lower().strip()
        if not woord:
            return None

        echte = [
            s for s in self.sense_engine.get_senses(woord)
            if s.get("definition") != "unknown" and s.get("status") != "rejected"
        ]

        # Dubbele definities eruit; hoogste confidence eerst (sorted is stabiel).
        uniek = []
        gezien = set()
        for s in sorted(echte, key=lambda x: x.get("confidence", 0), reverse=True):
            definitie = s.get("definition")
            if definitie in gezien:
                continue
            gezien.add(definitie)
            uniek.append(s)

        if len(uniek) < 2:
            return None

        if context_words and self.sense_engine.detect_sense(woord, context_words):
            return None

        kevin_profile = self.event_bus.modules.get("kevin_profile") if self.event_bus else None
        if kevin_profile is not None:
            try:
                voorkeur = kevin_profile.get_sense_voorkeur(woord)
            except Exception:
                voorkeur = None
            if voorkeur and any(s.get("sense_id") == voorkeur for s in uniek):
                return None

        return woord, uniek

    def start_definitie_keuze(self, word, context_words=None) -> bool:
        """
        Stelt de vraag "welke betekenis bedoel je?" en onthoudt de opties.
        Geeft True terug als de vraag gesteld is, False als er niets te
        kiezen valt (dan moet de aanroeper gewoon antwoorden).
        """
        keuzes = self.get_betekenis_keuzes(word, context_words)
        if not keuzes:
            return False

        woord, senses = keuzes
        regels = [f"Bij '{woord}' ken ik meer dan één betekenis, dus welke bedoel je?"]
        for i, s in enumerate(senses, start=1):
            regels.append(f"{i}. {s.get('definition')}")
        regels.append("Antwoord met het nummer.")

        self.pending_definitie_keuze = {
            "woord": woord,
            "senses": [
                {"sense_id": s.get("sense_id"), "definition": s.get("definition")}
                for s in senses
            ],
        }
        self._send_chat("\n".join(regels))
        return True

    # Punt 73: woorden die in een antwoord op de keuzevraag niets zeggen ("ik bedoel het ...").
    _KEUZE_VULWOORDEN = frozenset({
        "bedoel", "bedoelde", "bedoelt", "bedoeld", "gewoon", "natuurlijk", "eigenlijk", "toch",
        "dus", "nou", "ehm", "eerst", "juist", "graag", "liever", "meer", "vooral",
    })

    def _keuze_uit_woorden(self, user_input: str, senses: list):
        """Zoekt welke aangeboden betekenis bij een antwoord in woorden past.

        Geeft het nummer (1..N) als precies één betekenis past, 0 als meerdere passen,
        en None als het geen antwoord op de keuzevraag lijkt (een vraag, een lange zin, of geen
        enkel woord komt in een van de definities voor). Woordzoeken in de definities, geen begrip."""
        if self._is_vraagzin(user_input):
            return None
        woorden = re.findall(r"[a-zà-ÿ][a-zà-ÿ\-]*", user_input.lower())
        if not woorden or len(woorden) > 8:
            return None
        inhoud = [
            w for w in woorden
            if len(w) >= 3 and w not in STOPWOORDEN and w not in self._KEUZE_VULWOORDEN
        ]
        if not inhoud or len(inhoud) > 4:
            return None

        passend = []
        for i, sense in enumerate(senses, start=1):
            definitie_woorden = re.findall(
                r"[a-zà-ÿ][a-zà-ÿ\-]*", (sense.get("definition") or "").lower()
            )
            if any(ReasoningEngine._zelfde_woord(w, d) for w in inhoud for d in definitie_woorden):
                passend.append(i)
        if not passend:
            return None
        return passend[0] if len(passend) == 1 else 0

    def handle_definitie_keuze(self, user_input: str) -> bool:
        """
        Verwerkt het antwoord op de keuzevraag. Geeft True terug als het
        bericht als antwoord is behandeld (de router stopt dan), False als
        het een ander onderwerp was (de vraag vervalt, de router gaat
        gewoon door met het bericht).
        """
        pending = self.pending_definitie_keuze
        if not pending:
            return False

        t = user_input.strip().lower().rstrip(".!?, ")
        for lidwoord in ("de ", "het "):
            if t.startswith(lidwoord):
                t = t[len(lidwoord):].strip()
                break

        if t.isdigit():
            nummer = int(t)
        else:
            nummer = self._ORDINALEN.get(t)

        if nummer is None:
            # Punt 73: geen nummer, maar misschien een antwoord in woorden ("ik bedoel het schaakstuk").
            uitkomst = self._keuze_uit_woorden(user_input, pending["senses"])
            if uitkomst is None:
                # Geen nummer en geen antwoord in woorden: Kevin begon over iets anders -> vraag vervalt.
                self.pending_definitie_keuze = None
                return False
            if uitkomst == 0:
                # Past op meerdere betekenissen: één keer opnieuw vragen, daarna vervalt de vraag.
                if pending.get("herhaald"):
                    self.pending_definitie_keuze = None
                    return False
                pending["herhaald"] = True
                self._send_chat(
                    f"Dat kan ik niet uit je antwoord halen. Kies een nummer tussen 1 en {len(pending['senses'])}."
                )
                return True
            nummer = uitkomst

        senses = pending["senses"]
        if nummer < 1 or nummer > len(senses):
            self._send_chat(f"Kies een nummer tussen 1 en {len(senses)}.")
            return True  # vraag blijft open

        gekozen = senses[nummer - 1]
        self.pending_definitie_keuze = None
        self.event_bus.publish("layer4_response", {
            "text": f"{pending['woord']} betekent: {gekozen['definition']}"
        })
        return True

    def detect_sense(self, word, context_words):
        return self.sense_engine.detect_sense(word, context_words)


    def add_relation(self, subject, relation_type, target, sense_id=None,
                     source="user", confidence=1.0, target_sense_id=None):
        extra = {"target_sense_id": target_sense_id} if target_sense_id else {}
        return self.relation_engine.add_relation(
            subject, relation_type, target,
            sense_id=sense_id, source=source, confidence=confidence, **extra
        )

    def get_relations(self, word, relation_type=None):
        return self.relation_engine.get_relations(word, relation_type)

    def is_a(self, source, target):
        # Eerst directe check, dan chaining
        if self.relation_engine.is_a(source, target):
            return True
        found, _ = self.reasoning_engine.is_a_chained(source, target)
        return found

    def explain_is_a(self, source, target, lidwoord=True):
        return self.reasoning_engine.explain_is_a(source, target, lidwoord=lidwoord)

    def part_of(self, source, target):
        # Analoog aan is_a hierboven: eerst directe check, dan chaining.
        # Nieuw (11 juli 2026), samen met explain_part_of.
        if target in self.relation_engine.get_relations(source, relation_type="part_of"):
            return True
        found, _ = self.reasoning_engine.part_of_chained(source, target)
        return found

    def explain_part_of(self, source, target):
        return self.reasoning_engine.explain_part_of(source, target)
    
    def get_all_subtypes(self, target):
        return self.reasoning_engine.get_all_subtypes(target)

    def get_all_parts(self, target):
        return self.reasoning_engine.get_all_parts(target)

    def get_all_parts_with_property(self, target, property_value):
        return self.reasoning_engine.get_all_parts_with_property(target, property_value)

    def compare_concepts(self, word_a, word_b):
        return self.reasoning_engine.compare_concepts(word_a, word_b)

    def explain_related_to(self, source, target):
        return self.reasoning_engine.explain_related_to(source, target)

    def explain_causes(self, source, target):
        return self.reasoning_engine.explain_causes(source, target)

    def get_all_effects(self, source, max_depth=None):
        return self.reasoning_engine.get_all_effects(source, max_depth)

    def get_all_causes(self, target):
        return self.reasoning_engine.get_all_causes(target)

    def find_contradictions(self, word):
        return self.reasoning_engine.find_contradictions(word)

    # ---------------------------------------------------------
    # Verwijderpad (punt 1, 6 augustus 2026)
    # ---------------------------------------------------------
    def reject_sense(self, word, sense_id, reason=""):
        return self.sense_engine.reject_sense(word, sense_id, reason)

    def hard_delete_sense(self, word, sense_id):
        return self.sense_engine.hard_delete_sense(word, sense_id)

    def reject_concept(self, word, reason=""):
        return self.sense_engine.reject_concept(word, reason)

    def hard_delete_concept(self, word):
        return self.sense_engine.hard_delete_concept(word)

    def reject_relation(self, word, sense_id, relation_type, target, reason=""):
        return self.relation_engine.reject_relation(word, sense_id, relation_type, target, reason)

    def confirm_relation(self, word, sense_id, relation_type, target, target_sense_id=None):
        extra = {"target_sense_id": target_sense_id} if target_sense_id else {}
        return self.relation_engine.confirm_relation(
            word, sense_id, relation_type, target, **extra)

    def hard_delete_relation(self, word, sense_id, relation_type, target):
        return self.relation_engine.hard_delete_relation(word, sense_id, relation_type, target)

    def search(self, query: str) -> list:
        return self.store.search(query)

    def export_concept(self, word: str) -> dict | None:
        return self.store.export_concept(word)

    def get_synonyms(self, word):
        return self.relation_engine.get_synonyms(word)

    def get_antonyms(self, word):
        return self.relation_engine.get_antonyms(word)

    def get_used_for(self, word):
        return self.relation_engine.get_used_for(word)

    def explain_used_for(self, source, doel):
        return self.reasoning_engine.explain_used_for(source, doel)

    def get_causes(self, word):
        return self.relation_engine.get_causes(word)

    def get_instances(self, word):
        return self.relation_engine.get_instances(word)

    def get_properties(self, word):
        return self.relation_engine.get_properties(word)

    def get_all_relations(self, word):
        return self.relation_engine.get_all_relations(word)
        
    # Relation detectie
    # Punt 74 (4 november 2026): een vraag is nooit een leerzin. "en wat is een ander
    # woord ervoor" werd gelezen als "'en wat' is een soort van 'ander woord ervoor'".
    _VRAAGWOORD_BEGIN = re.compile(
        r"^(?:(?:en|ok|oke|oké|nou|maar|ja)[, ]+)?"
        r"(?:wat|wie|waar|waarom|waardoor|wanneer|hoe|welk|welke|hoeveel)\b"
    )

    def _is_vraagzin(self, text: str) -> bool:
        t = text.strip().lower()
        return t.endswith("?") or bool(self._VRAAGWOORD_BEGIN.match(t))

    def _detect_relation(self, text: str) -> bool:
        if self._is_vraagzin(text):
            return False
        detected = self.parser.detect_relation(text)
        if not detected:
            return False

        parsed = self.parser.parse_relation(text, detected["pattern"])
        if not parsed:
            return False

        subject = parsed["subject"]
        obj = parsed["object"]

        # 24 december 2026: "baan#2 is een weg" -- een #nummer achter het
        # subject of het object kiest die betekenis (zie start_relation_flow).
        subject_nr = obj_nr = None
        m = re.match(r"^(.+)#(\d+)$", subject)
        if m:
            subject, subject_nr = m.group(1).strip(), int(m.group(2))
        m = re.match(r"^(.+)#(\d+)$", obj)
        if m:
            obj, obj_nr = m.group(1).strip(), int(m.group(2))

        # BUGFIX (25 juli 2026): voorkom dat losse vraagwoorden/
        # tussenwerpsels/functiewoorden ("lijkt", "oké", "wat", "hoe", ...)
        # als nieuw unknown/auto/0.1-concept in concepts.json belanden.
        # Dit gebeurde omdat elke niet-herkende chatzin door de relatie-
        # parser liep en toevallige patroonmatches (bv. " lijkt op ",
        # " zijn ", " is een ") in gewone zinnen als echte kennisrelatie
        # werden behandeld. De stopwoordencheck geldt ENKEL voor woorden
        # die nog geen bestaand concept zijn -- een bestaand concept
        # (ook al staat het toevallig in de stopwoordenlijst) wordt hier
        # nooit door geblokkeerd.
        # BUGFIX-VERVOLG (25 juli 2026): "bestaat al" moet betekenen dat
        # het woord een ECHTE, betekenisvolle sense heeft -- niet enkel
        # dat er al IETS in senses staat. Een woord met uitsluitend
        # unknown/auto/0.1-ruis (zoals 'echt' en 'warm' vóór deze fix)
        # telde voorheen ten onrechte als "bestaand", waardoor de
        # stopwoordencheck werd overgeslagen en de relatie alsnog werd
        # aangemaakt. Nu wordt enkel een sense met een echte definitie
        # (definition != "unknown") als geldig bestaand beschouwd.
        subject_bestaat_al = any(
            s.get("definition") != "unknown"
            for s in self.sense_engine.get_senses(subject)
        )
        object_bestaat_al = any(
            s.get("definition") != "unknown"
            for s in self.sense_engine.get_senses(obj)
        )

        if not subject_bestaat_al and self.parser.is_ruiswoord(subject):
            return False
        if not object_bestaat_al and self.parser.is_ruiswoord(obj):
            return False

        self.flow_engine.start_relation_flow(subject, detected["relation_type"], obj,
                                             subject_nr=subject_nr, object_nr=obj_nr)
        return True

    # Confirm-flow
    def handle_confirm(self, user_input: str):
        self.flow_engine.handle_confirm(user_input)
    
    def handle_sense_choice(self, user_input: str):
        self.flow_engine.handle_sense_choice(user_input)

    # Teach event
    def _on_teach_event(self, data, event_type=None):
        word = (data.get("word") or "").strip()
        meaning = (data.get("meaning") or "").strip()
        if not word or not meaning:
            return
        self.teach(word, meaning)

    def _on_teach_pos(self, data, event_type=None):
        word = (data.get("word") or "").strip()
        pos = (data.get("pos") or "").strip()
        if not word or not pos:
            return

        concept = self.store.ensure_concept(word)
        senses = concept["senses"]

        if senses:
            senses[0]["pos"] = pos
        else:
            self.sense_engine.add_sense(word, "unknown", pos=pos, source="user", confidence=0.1)

        concept["metadata"]["updated_at"] = datetime.utcnow().isoformat()
        self.store.save()

    def _on_teach_example(self, data, event_type=None):
        word = (data.get("word") or "").strip().lower()
        sentence = (data.get("sentence") or "").strip()

        if not word or not sentence:
            self.event_bus.publish("chat_response", {
                "text": "Gebruik: example <woord> <voorbeeldzin>"
            })
            return

        concept = self.store.ensure_concept(word)
        senses = concept["senses"]

        if not senses:
            # Woord bestaat nog niet — maak een unknown sense aan
            self.sense_engine.add_sense(word, "unknown", pos=None, source="user", confidence=0.1)
            concept = self.store.get_concept(word)
            senses = concept["senses"]

        # 24 december 2026: de zin hoort bij de gevraagde betekenis ("baan#2"),
        # anders bij de eerste die niet afgewezen is (voorheen altijd senses[0],
        # ook als die afgewezen was).
        sense = None
        sense_nr = data.get("sense_nr")
        if sense_nr:
            gezocht = f"{word}#{sense_nr}"
            for s in senses:
                if s.get("sense_id") == gezocht and s.get("status") != "rejected":
                    sense = s
                    break
            if sense is None:
                self.event_bus.publish("chat_response", {
                    "text": f"'{word}' heeft geen actieve betekenis {sense_nr}."
                })
                return
        if sense is None:
            sense = next((s for s in senses if s.get("status") != "rejected"), senses[0])
        sense.setdefault("examples", [])

        if sentence in sense["examples"]:
            self.event_bus.publish("chat_response", {
                "text": f"Die voorbeeldzin ken ik al bij '{word}'."
            })
            return

        sense["examples"].append(sentence)
        concept["metadata"]["updated_at"] = datetime.utcnow().isoformat()
        self.store.save()

        self.event_bus.publish("chat_response", {
            "text": f"Voorbeeldzin toegevoegd bij '{word}': \"{sentence}\""
        })


def init_module(event_bus, memory_module=None):
    return SemanticConceptsModule(event_bus, memory_module)