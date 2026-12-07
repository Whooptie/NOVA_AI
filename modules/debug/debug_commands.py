# modules/debug/debug_commands.py
#
# Verzamelt alle tijdelijke debug-/testcommando's die voorheen los in
# main.py's invoerlus stonden (14 stuks, verspreid, ~320 regels).
# Doel: main.py overzichtelijk houden — main.py checkt nu enkel nog
# "is dit een debug-commando?" en stuurt het door naar hier via het
# 'debug_command'-event, i.p.v. zelf 14 aparte if-blokken te bevatten.
#
# BELANGRIJK: dit is GEEN los EventBus-subscriber-only module zoals
# de meeste andere modules. DebugCommands heeft rechtstreeks toegang
# nodig tot loader.loaded_modules (net zoals main.py dat voorheen
# deed), dus die wordt bij het opstarten meegegeven i.p.v. via de
# EventBus opgevraagd. Dat is bewust simpeler voor iets dat toch enkel
# door Kevin als developer gebruikt wordt, nooit door "Nova zelf".
#
# Puur symbolisch: string-matching + dictionary-dispatch, exact
# dezelfde logica als voorheen in main.py, enkel verplaatst en
# gebundeld. Geen ML/AI bij betrokken.

import re

C_RESET = "\033[0m"
C_RED = "\033[91m"
C_CYAN = "\033[96m"


class DebugCommands:
    # Zinnen waarmee je de volledige diagnose start (naast "zelftest alles").
    ZELFTEST_ALLES_ZINNEN = ("start full diagnostic", "full diagnostic", "run full diagnostic",
                             "start volledige diagnose", "volledige diagnose")

    def __init__(self, event_bus, loader):
        self.event_bus = event_bus
        self.loader = loader

        # Elke entry: (herken_functie, verwerk_functie)
        # herken_functie(tekst) -> True/False
        # verwerk_functie(tekst) -> None (print zelf alles)
        self._commands = [
            (lambda t: t == "emergence debug", self._emergence_debug),
            (lambda t: t == "emergence", self._emergence),
            (lambda t: t.startswith("emergence feedback"), self._emergence_feedback),
            (lambda t: t.startswith("emergence drempel"), self._emergence_drempel),
            (lambda t: t.startswith("emergence topic") and t.endswith("forceer"), self._emergence_topic_forceer),
            (lambda t: t.startswith("emergence topic"), self._emergence_topic),
            (lambda t: t == "onderhoud", self._onderhoud),
            (lambda t: t in ("geheugen stats", "geheugen stats vers"), self._geheugen_stats),
            (lambda t: t == "geheugen gezondheid", self._geheugen_gezondheid),
            (lambda t: t == "activiteit debug", self._activiteit_debug),
            (lambda t: t == "focus debug", self._focus_debug),
            (lambda t: t == "presence debug context", self._presence_debug_context),
            (lambda t: t == "presence debug", self._presence_debug),
            (lambda t: t == "context", self._context),
            (lambda t: t == "topics debug", self._topics_debug),
            (lambda t: t in ("brugs aan", "brugs uit", "brugs status"), self._brugs),
            (lambda t: t == "traits", self._traits),
            (lambda t: t == "emotie debug", self._emotie_debug),
            (lambda t: t.startswith("context geschiedenis"), self._context_geschiedenis),
            (lambda t: t.startswith("interruption test"), self._interruption_test),
            (lambda t: t.startswith("interruption gedrag"), self._interruption_gedrag),
            (lambda t: t.startswith("patronen"), self._patronen),
            (lambda t: t == "preferences debug", self._preferences_debug),
            (lambda t: t.startswith("associaties"), self._associaties),
            (lambda t: t.startswith("bridge"), self._bridge),
            (lambda t: t.startswith("trending"), self._trending),
            (lambda t: t == "sentiment woorden", self._sentiment_woorden),
            (lambda t: t == "intent debug", self._intent_debug),
            (lambda t: t.startswith("intent test"), self._intent_test),
            (lambda t: t == "intent retrain", self._intent_retrain),
            (lambda t: t.startswith("hint test"), self._hint_test),
            (lambda t: t.startswith("wiki debug"), self._wiki_debug),
            (lambda t: t == "contradicties", self._contradicties),
            (lambda t: t == "topic suggesties", self._topic_suggesties),
            (lambda t: t == "topic suggesties forceer", self._topic_suggesties_forceer),
            (lambda t: t.startswith("variant debug"), self._variant_debug),
            (lambda t: t == "datum terugblik", self._datum_terugblik),
            (lambda t: t == "datum terugblik forceer", self._datum_terugblik_forceer),
            (lambda t: t.startswith("verhaal laatste"), self._verhaal_laatste),
            (lambda t: t == "verhaal vandaag", self._verhaal_vandaag),
            (lambda t: t == "verhaal tags", self._verhaal_tags),
            (lambda t: t.startswith("verhaal tag "), self._verhaal_tag),
            (lambda t: t == "verhaal", self._verhaal),
            (lambda t: t == "doelen", self._doelen),
            (lambda t: t == "doel tick", self._doel_tick),
            (lambda t: t == "identiteit check", self._identiteit_check),
            (lambda t: t == "label status", self._label_status),
            (lambda t: t.startswith("label signaal") or t.startswith("label sentiment"), self._label),
            (lambda t: t == "audit" or t.startswith("audit "), self._audit),
            (lambda t: t == "handlers debug", self._handlers_debug),
            (lambda t: t == "handlers dekking", self._handlers_dekking),
            (lambda t: t in ("brein status", "brein link"), self._brein),
            (lambda t: t in ("trace aan", "trace uit", "trace status", "trace leeg")
             or t == "trace laatste" or t.startswith("trace laatste ")
             or t == "trace antwoord" or t.startswith("trace antwoord "), self._trace),
            (self._is_zelftest, self._zelftest),
        ]

        # Fase B (2 oktober 2026): welke twijfelzin er per soort laatst
        # getoond werd door 'label signaal'/'label sentiment' -- het
        # volgende 'label <soort> <label>' slaat op DEZE zin.
        self._label_huidig = {"signaal": None, "sentiment": None}

        event_bus.subscribe("debug_command", self.handle_debug_command)

    def is_debug_command(self, user_input):
        """
        Checkt of user_input een bekend debug-commando is. main.py
        roept dit aan VOORDAT het bericht als gewone chat wordt
        gepubliceerd, zodat debug-commando's nooit als 'onbekend
        woord' bij Nova's leerproces terechtkomen.
        """
        tekst = user_input.lower().strip()
        return any(herken(tekst) for herken, _ in self._commands)

    def handle_debug_command(self, data, event_type=None):
        """
        Wordt aangeroepen via event_bus.publish('debug_command', {"text": user_input}).
        Zoekt het eerste passende commando en voert het uit.
        """
        user_input = data.get("text", "")
        tekst = user_input.lower().strip()

        for herken, verwerk in self._commands:
            if herken(tekst):
                verwerk(user_input)
                return

        print(f"{C_RED}Onbekend debug-commando.{C_RESET}")

    # ------------------------------------------------------------------
    # Layer 7 — Emergence Engine
    # ------------------------------------------------------------------

    def _emergence_debug(self, user_input):
        emergence = self.loader.loaded_modules.get("emergence_engine")
        if not emergence:
            print(f"{C_RED}emergence_engine-module niet gevonden.{C_RESET}")
            return
        print(f"{C_CYAN}{emergence.debug_layers_status()}{C_RESET}")

    def _emergence(self, user_input):
        emergence = self.loader.loaded_modules.get("emergence_engine")
        if not emergence:
            print(f"{C_RED}emergence_engine-module niet gevonden.{C_RESET}")
            return

        resultaten = emergence.reflect()
        if not resultaten:
            print(f"{C_CYAN}Nog geen insight — waarschijnlijk te weinig data "
                  f"(bv. nog geen woordassociatie boven de confidence-drempel).{C_RESET}")
            return

        print(f"{C_CYAN}--- Layer 7: {len(resultaten)} insight(en) ---{C_RESET}")
        for r in resultaten:
            print(f"{C_CYAN}  type: {r['insight_type']} — confidence: {r['confidence']:.2f}{C_RESET}")
            print(f"{C_CYAN}  tekst: {r['text']}{C_RESET}")

    def _emergence_feedback(self, user_input):
        emergence = self.loader.loaded_modules.get("emergence_engine")
        if not emergence:
            print(f"{C_RED}emergence_engine-module niet gevonden.{C_RESET}")
            return

        delen = user_input.split()
        # delen[0] = "emergence", delen[1] = "feedback", delen[2:] = rest

        if len(delen) == 2:
            # "emergence feedback" zonder verder argument: alles tonen
            if not emergence.feedback_data:
                print(f"{C_CYAN}Nog geen feedback opgeslagen.{C_RESET}")
            else:
                print(f"{C_CYAN}--- Feedback per insight-type ---{C_RESET}")
                for insight_type, stats in emergence.feedback_data.items():
                    print(f"{C_CYAN}  {insight_type}: {stats}{C_RESET}")
            return

        if len(delen) == 4 and delen[3].lower() in ("ok", "slecht"):
            # "emergence feedback <type> <ok|slecht>": feedback geven
            insight_type = delen[2]
            success = delen[3].lower() == "ok"
            emergence.feedback(insight_type, success=success)
            print(f"{C_CYAN}Feedback opgeslagen voor '{insight_type}': "
                  f"{'success' if success else 'failure'}.{C_RESET}")
            return

        print(f"{C_RED}Gebruik: 'emergence feedback' (overzicht) of "
              f"'emergence feedback <type> <ok|slecht>' (feedback geven).{C_RESET}")

    def _emergence_drempel(self, user_input):
        emergence = self.loader.loaded_modules.get("emergence_engine")
        if not emergence:
            print(f"{C_RED}emergence_engine-module niet gevonden.{C_RESET}")
            return

        delen = user_input.split()
        if len(delen) != 3:
            print(f"{C_RED}Gebruik: 'emergence drempel <type>' "
                  f"(bv. 'emergence drempel woordverband').{C_RESET}")
            return

        insight_type = delen[2]
        origineel = emergence.LAYER4_DREMPELS.get(insight_type)
        if origineel is None:
            print(f"{C_RED}Onbekend insight-type: '{insight_type}'.{C_RESET}")
            return

        effectief = emergence._effectieve_drempel(insight_type)
        stats = emergence.feedback_data.get(insight_type)

        print(f"{C_CYAN}Insight-type: {insight_type}{C_RESET}")
        print(f"{C_CYAN}  Originele drempel: {origineel}{C_RESET}")
        print(f"{C_CYAN}  Effectieve drempel: {effectief}{C_RESET}")
        print(f"{C_CYAN}  Feedback-stats: {stats}{C_RESET}")

    # ------------------------------------------------------------------
    # Punt 2 — Contradiction Checker
    # ------------------------------------------------------------------

    def _contradicties(self, user_input):
        """
        Forceert nu meteen een volledige contradictie-check (i.p.v. te
        wachten op CONTRADICTION_CHECK_INTERVAL_MINUTEN in main.py's
        achtergrond_loop()). Toont ALLE huidige conflicten, ook al
        eerder gemelde -- dit commando wijzigt de spam-preventie-state
        niet (dat gebeurt alleen via de echte achtergrondcheck).
        """
        checker = self.loader.loaded_modules.get("contradiction_checker")
        if not checker:
            print(f"{C_RED}contradiction_checker-module niet gevonden.{C_RESET}")
            return

        conflicten = checker.alle_contradicties_nu()
        if not conflicten:
            print(f"{C_CYAN}Geen tegenstrijdigheden gevonden in de kennisgraaf.{C_RESET}")
            return

        print(f"{C_CYAN}--- {len(conflicten)} tegenstrijdigheid(en) gevonden ---{C_RESET}")
        for c in conflicten:
            woord = c["word"]
            sleutel = checker._conflict_sleutel(c)
            # Punt 60f: de suggestie komt van de checker zelf, zodat ze bij
            # elk soort conflict het juiste relatietype gebruikt.
            _, suggestie = checker._bouw_melding_regel(c)
            al_gemeld = sleutel in checker._al_gemelde_conflicten
            status = "al eerder gemeld aan Kevin" if al_gemeld else "nog niet gemeld"
            print(f"{C_CYAN}  '{woord}': {c['reason']} ({status}){C_RESET}")
            print(f"{C_CYAN}    Oplossen: {suggestie}{C_RESET}")

    # ------------------------------------------------------------------
    # Punt 7 — Topic Suggestions (topic_events_roadmap.md Fase 5)
    # ------------------------------------------------------------------

    def _topic_suggesties(self, user_input):
        """
        Toont per gewhitelist topic de huidige status (patroon actief?
        mag onderbreken? al voorgesteld dit uur?), ZONDER de
        spam-preventie-state te wijzigen of een echte layer4_response
        te versturen. Analoog aan 'contradicties' hierboven.
        """
        module = self.loader.loaded_modules.get("topic_suggestions")
        if not module:
            print(f"{C_RED}topic_suggestions-module niet gevonden.{C_RESET}")
            return

        statussen = module.status_nu()
        if not statussen:
            print(f"{C_CYAN}Geen topics in de whitelist.{C_RESET}")
            return

        print(f"{C_CYAN}--- Topic suggesties, huidige status ---{C_RESET}")
        for s in statussen:
            print(
                f"{C_CYAN}  '{s['topic']}' ({s['event_type']}): "
                f"patroon actief={s['patroon_actief']}, "
                f"mag onderbreken={s['mag_onderbreken']}, "
                f"al voorgesteld dit uur={s['al_voorgesteld_dit_uur']} "
                f"-> zou nu spreken: {s['zou_nu_spreken']}{C_RESET}"
            )

    def _topic_suggesties_forceer(self, user_input):
        """
        Roept check_suggesties() ECHT aan (i.p.v. te wachten op
        TOPIC_SUGGESTIONS_CHECK_INTERVAL_MINUTEN in main.py's
        achtergrond_loop()) -- publiceert dus een echte layer4_response
        als er een geschikt topic is, en wijzigt de spam-preventie-
        state net als de echte achtergrondcheck dat zou doen.
        """
        module = self.loader.loaded_modules.get("topic_suggestions")
        if not module:
            print(f"{C_RED}topic_suggestions-module niet gevonden.{C_RESET}")
            return

        print(f"{C_CYAN}check_suggesties() wordt geforceerd...{C_RESET}")
        module.check_suggesties()

    # ------------------------------------------------------------------
    # Response Variant Learning (response_variant_learning_roadmap.md)
    # ------------------------------------------------------------------

    def _variant_debug(self, user_input):
        """
        Toont Response Variant Learning's status: per (sjabloon_naam,
        variant_index) hoeveel observaties en welk gemiddeld sentiment
        er gelogd is, of de MIN_OBSERVATIES_PER_VARIANT-drempel gehaald
        is, en -- als die gehaald is -- de gewichten zoals
        get_gewichten() ze ECHT aan response_engine.py/response_
        pipeline.py/conversation_engine.py zou teruggeven. Puur
        informatief, wijzigt niets (leest enkel de al bestaande
        in-memory state, geen bestand-IO).

        Zonder sjabloon_naam: overzicht van ALLE sjablonen met minstens
        1 observatie, met bondige samenvatting per sjabloon.
        Met sjabloon_naam ("variant debug definitie"): volledig
        detailoverzicht voor dat ene sjabloon, inclusief de
        uiteindelijke gewichten of "nog niet actief: drempel niet
        gehaald" als dat van toepassing is.

        LET OP: leest self._scores rechtstreeks (een intern attribuut
        van variant_feedback_logger.py, geen publieke API) -- dat mag
        hier, voor een developer-only debug-commando, maar is geen
        patroon om elders in Nova's eigen modules te herhalen. Andere
        modules horen enkel get_gewichten() te gebruiken.
        """
        module = self.loader.loaded_modules.get("variant_feedback_logger")
        if not module:
            print(f"{C_RED}variant_feedback_logger-module niet gevonden.{C_RESET}")
            return

        delen = user_input.split()
        if len(delen) < 3:
            self._variant_debug_overzicht(module)
        else:
            sjabloon_naam = delen[2]
            self._variant_debug_detail(module, sjabloon_naam)

    def _variant_debug_overzicht(self, module):
        if not module._scores:
            print(f"{C_CYAN}Nog geen enkele observatie met sentiment gelogd.{C_RESET}")
            print("(Fase 1-logging zelf loopt al -- data/variant_feedback.jsonl "
                  "groeit bij elke variant-keuze, maar er is nog geen sentiment "
                  "gekoppeld aan een van die keuzes.)")
            return

        print(f"{C_CYAN}--- Response Variant Learning: overzicht per sjabloon ---{C_RESET}")
        print(f"Drempel: {module.MIN_OBSERVATIES_PER_VARIANT} observaties per variant, "
              f"minimum gewicht: {module.MIN_GEWICHT}")
        print()

        for sjabloon_naam in sorted(module._scores.keys()):
            per_variant = module._scores[sjabloon_naam]
            totaal_observaties = sum(info["aantal"] for info in per_variant.values())
            aantal_varianten_met_data = len(per_variant)
            drempel_gehaald = any(
                info["aantal"] >= module.MIN_OBSERVATIES_PER_VARIANT
                for info in per_variant.values()
            )
            status = "✅ Fase 2 ACTIEF" if drempel_gehaald else "⏳ nog Fase 1 (gelijke kansen)"
            print(f"  {sjabloon_naam}: {totaal_observaties} observatie(s) over "
                  f"{aantal_varianten_met_data} variant(en) -- {status}")

        print()
        print("Detail per sjabloon: 'variant debug <sjabloon_naam>'")

    def _variant_debug_detail(self, module, sjabloon_naam):
        per_variant = module._scores.get(sjabloon_naam)

        print(f"{C_CYAN}--- Response Variant Learning: '{sjabloon_naam}' ---{C_RESET}")

        if not per_variant:
            print("(nog geen observaties met sentiment gelogd voor dit sjabloon)")
            return

        for variant_index in sorted(per_variant.keys()):
            info = per_variant[variant_index]
            gemiddelde = info["totaal_score"] / info["aantal"] if info["aantal"] else 0.0
            gehaald = "✅" if info["aantal"] >= module.MIN_OBSERVATIES_PER_VARIANT else "  "
            print(f"  {gehaald} index {variant_index}: {info['aantal']} observatie(s), "
                  f"gemiddeld sentiment {gemiddelde:.2f}")

        # Bepaal het grootste aantal_varianten dat get_gewichten() nodig
        # heeft om ALLE bekende indices mee te nemen -- puur voor dit
        # debug-commando (in de echte pipeline geeft response_engine.py
        # dit door als len(self.templates[sjabloon_naam])).
        max_index = max(per_variant.keys())
        gewichten = module.get_gewichten(sjabloon_naam, max_index + 1)

        print()
        if gewichten is None:
            print(f"{C_RED}Fase 2 nog niet actief voor dit sjabloon "
                  f"(geen enkele variant heeft de drempel van "
                  f"{module.MIN_OBSERVATIES_PER_VARIANT} gehaald).{C_RESET}")
            print("_kies_variant() gebruikt momenteel nog gewone gelijke kansen.")
        else:
            print(f"{C_CYAN}Gewichten zoals get_gewichten() ze nu teruggeeft:{C_RESET}")
            for idx, gewicht in enumerate(gewichten):
                print(f"  index {idx}: {gewicht:.3f}")
            print("(let op: dit toont enkel de indices tot en met de hoogste met "
                  "bekende data -- als het sjabloon meer varianten heeft dan hier "
                  "getoond, krijgen die het neutrale gewicht in de echte pipeline.)")

    # ------------------------------------------------------------------
    # Fase B (2 oktober 2026) — twijfelgevallen labelen
    # ------------------------------------------------------------------

    def _label(self, user_input):
        """
        Gebruik:
          label signaal              -> toont de volgende ongelabelde twijfelzin
          label signaal <label>      -> labelt de getoonde zin, toont de volgende
          label signaal skip         -> slaat de zin over (nooit trainingsdata)
          (idem met 'sentiment')

        Het label geldt voor ALLE identieke regels tegelijk. Logica zit
        in core/twijfel_labeler.py; dit is enkel de bediening.
        """
        # Late import: een fout in twijfel_labeler mag nooit alle andere
        # debug-commando's onbruikbaar maken.
        from core import twijfel_labeler

        delen = user_input.lower().split()
        if len(delen) not in (2, 3) or delen[1] not in twijfel_labeler.BRONNEN:
            print(f"{C_RED}Gebruik: 'label signaal' / 'label signaal <label>' "
                  f"(idem met 'sentiment'), of 'label status'.{C_RESET}")
            return

        soort = delen[1]
        bron = twijfel_labeler.BRONNEN[soort]
        uncertain_pad = twijfel_labeler.pad(soort, "uncertain")
        toegestaan = twijfel_labeler.toegestane_labels(
            twijfel_labeler.pad(soort, "training"), bron["label_veld"]
        )

        if len(delen) == 3:
            label = delen[2]
            if label != twijfel_labeler.SKIP and label not in toegestaan:
                print(f"{C_RED}Onbekend label '{label}'. Geldig: "
                      f"{', '.join(sorted(toegestaan))} (of: skip).{C_RESET}")
                return

            huidig = self._label_huidig.get(soort)
            if not huidig:
                print(f"{C_RED}Er is nog geen zin getoond. Typ eerst 'label {soort}'.{C_RESET}")
                return

            aantal = twijfel_labeler.zet_label(uncertain_pad, huidig, label)
            self._label_huidig[soort] = None

            if aantal == 0:
                print(f"{C_RED}'{huidig}' niet (meer) gevonden in het bestand "
                      f"-- niets gewijzigd.{C_RESET}")
            else:
                print(f"{C_CYAN}'{huidig}' -> {label} ({aantal} regel(s) bijgewerkt).{C_RESET}")
                if label != twijfel_labeler.SKIP:
                    self._label_check_hertraining(bron["module"])
            print()

        self._label_toon_volgende(soort, uncertain_pad, bron, toegestaan)

    def _label_toon_volgende(self, soort, uncertain_pad, bron, toegestaan):
        from core import twijfel_labeler

        volgende = twijfel_labeler.volgende_ongelabelde(uncertain_pad, bron["gok_veld"])
        if volgende is None:
            self._label_huidig[soort] = None
            print(f"{C_CYAN}Geen ongelabelde twijfelzinnen meer voor '{soort}'.{C_RESET}")
            return

        self._label_huidig[soort] = volgende["tekst"]
        print(f"{C_CYAN}--- Label {soort} ({volgende['nog_te_gaan']} ongelabelde "
              f"unieke zin(nen)) ---{C_RESET}")
        print(f"{C_CYAN}Zin: \"{volgende['tekst']}\"  ({volgende['aantal']}x gelogd){C_RESET}")
        print(f"{C_CYAN}Gok van het model: {volgende['model_gok']}{C_RESET}")
        print(f"{C_CYAN}Geldige labels: {', '.join(sorted(toegestaan))} (of: skip){C_RESET}")
        print(f"{C_CYAN}Antwoord met: label {soort} <label>{C_RESET}")

    def _label_check_hertraining(self, module_naam):
        """
        Na een label meteen checken of de hertraining-drempel gehaald
        is, i.p.v. te wachten tot er toevallig een nieuw twijfelgeval
        gelogd wordt. De module zelf beslist (en de veiligheidsrem in
        de trainer blijft gelden).
        """
        module = self.loader.loaded_modules.get(module_naam)
        if module is None:
            module = getattr(self.event_bus, "modules", {}).get(module_naam)

        if module is None or not hasattr(module, "_check_hertraining"):
            print(f"(hertraining-check overgeslagen: module '{module_naam}' niet gevonden)")
            return

        try:
            module._check_hertraining(bij_opstart=False)
        except Exception as e:
            print(f"{C_RED}Fout bij hertraining-check: {e}{C_RESET}")

    def _label_status(self, user_input):
        from core import twijfel_labeler

        print(f"{C_CYAN}--- Twijfelgevallen: labelstatus ---{C_RESET}")
        for soort in twijfel_labeler.BRONNEN:
            s = twijfel_labeler.status(twijfel_labeler.pad(soort, "uncertain"))
            print(f"{C_CYAN}{soort}: {s['unieke_zinnen']} unieke zinnen ({s['regels']} regels) -- "
                  f"{s['ongelabeld']} ongelabeld, {s['kevin']} door jou, "
                  f"{s['auto']} automatisch, {s['skip']} overgeslagen.{C_RESET}")

    # ------------------------------------------------------------------
    # Roadmap punt 11 -- audit-log doorzoeken (modules/debug/audit_zoeken.py)
    # ------------------------------------------------------------------

    def _trace(self, user_input):
        """
        trace aan | trace uit | trace status | trace leeg | trace laatste [n] [alles] | trace antwoord [nr]
        Zet de tracer van de live brein-weergave (core/tracer.py) aan of uit en
        toont wat hij zag. Alleen namen en tijden, nooit wat Kevin typt.
        """
        try:
            from modules.debug import trace_overzicht
        except Exception as e:
            print(f"{C_RED}trace_overzicht kon niet geladen worden: {e}{C_RESET}")
            return
        tracer = getattr(self.event_bus, "tracer", None)
        if tracer is None:
            print(f"{C_RED}Deze EventBus heeft geen tracer.{C_RESET}")
            return
        delen = user_input.lower().split()
        actie = delen[1] if len(delen) > 1 else "status"
        if actie == "aan":
            tracer.zet(True)
            print(f"{C_CYAN}Tracer staat AAN.{C_RESET}")
        elif actie == "uit":
            tracer.zet(False)
            print(f"{C_CYAN}Tracer staat uit.{C_RESET}")
        elif actie == "leeg":
            tracer.leeg()
            print(f"{C_CYAN}Tracer leeggemaakt.{C_RESET}")
        elif actie == "antwoord":
            nummer = int(delen[2]) if len(delen) > 2 and delen[2].isdigit() else None
            print(f"{C_CYAN}{trace_overzicht.antwoord_tekst(tracer, nummer)}{C_RESET}")
        elif actie == "laatste":
            n = 15
            if len(delen) > 2 and delen[2].isdigit():
                n = max(1, min(200, int(delen[2])))
            alles = "alles" in delen
            print(f"{C_CYAN}{trace_overzicht.laatste_tekst(tracer, n, alles)}{C_RESET}")
        else:
            print(f"{C_CYAN}{trace_overzicht.status_tekst(tracer)}{C_RESET}")

    # ------------------------------------------------------------------
    # Fase 10 — verhaal (lichamelijk geheugen), alleen lezen
    # ------------------------------------------------------------------

    def _verhaal_module(self):
        return self.loader.loaded_modules.get("verhaal")

    @staticmethod
    def _verhaal_regel(regel):
        """Eén opgeslagen regel als leesbare console-regel."""
        from datetime import datetime

        try:
            wanneer = datetime.fromtimestamp(float(regel.get("ts") or 0)).strftime("%d-%m-%Y %H:%M")
        except (TypeError, ValueError, OSError):
            wanneer = "?"
        delen = [wanneer, str(regel.get("tag") or "?")]
        for sleutel in ("wat", "betrokken", "emotie"):
            waarde = regel.get(sleutel)
            if isinstance(waarde, list):
                waarde = ", ".join(str(w) for w in waarde)
            if waarde:
                delen.append(f"{sleutel}={waarde}")
        return " | ".join(delen)

    def _verhaal(self, user_input):
        """
        verhaal
        Overzicht: aantal regels, per tag, vandaag, en hoeveel er vandaag
        door de dagcap overgeslagen werden. Wijzigt niets.
        """
        module = self._verhaal_module()
        if module is None:
            print(f"{C_RED}verhaal-module niet gevonden.{C_RESET}")
            return

        from collections import Counter

        regels = module.laatste(10_000)
        vandaag = module.vandaag()
        print(f"{C_CYAN}--- Verhaal, alleen lezen ---{C_RESET}")
        print(f"{C_CYAN}  regels totaal: {len(regels)}{C_RESET}")
        print(
            f"{C_CYAN}  vandaag: {len(vandaag['regels'])} "
            f"(overgeslagen door dagcap: {vandaag['overgeslagen']}){C_RESET}"
        )
        if not regels:
            print(f"{C_CYAN}  Nog geen enkele regel.{C_RESET}")
            return
        per_tag = Counter(r.get("tag") for r in regels)
        print(f"{C_CYAN}  per tag: {dict(per_tag)}{C_RESET}")
        print(f"{C_CYAN}  laatst: {self._verhaal_regel(regels[-1])}{C_RESET}")

    def _verhaal_laatste(self, user_input):
        """verhaal laatste [n] — de laatste regels, standaard 10, max 500."""
        module = self._verhaal_module()
        if module is None:
            print(f"{C_RED}verhaal-module niet gevonden.{C_RESET}")
            return

        staart = user_input.lower().strip()[len("verhaal laatste"):].strip()
        if staart and not staart.isdigit():
            print(f"{C_RED}Gebruik: verhaal laatste [aantal]{C_RESET}")
            return
        n = min(max(int(staart or 10), 1), 500)

        regels = module.laatste(n)
        if not regels:
            print(f"{C_CYAN}Nog geen regels.{C_RESET}")
            return
        print(f"{C_CYAN}--- Laatste {len(regels)} verhaalregels ---{C_RESET}")
        for regel in regels:
            print(f"{C_CYAN}  {self._verhaal_regel(regel)}{C_RESET}")

    def _verhaal_vandaag(self, user_input):
        """verhaal vandaag — de regels van vandaag plus de overgeslagen teller."""
        module = self._verhaal_module()
        if module is None:
            print(f"{C_RED}verhaal-module niet gevonden.{C_RESET}")
            return

        vandaag = module.vandaag()
        print(
            f"{C_CYAN}--- Vandaag: {len(vandaag['regels'])} regel(s), "
            f"{vandaag['overgeslagen']} overgeslagen ---{C_RESET}"
        )
        for regel in vandaag["regels"]:
            print(f"{C_CYAN}  {self._verhaal_regel(regel)}{C_RESET}")

    def _verhaal_tags(self, user_input):
        """verhaal tags — de tags die de module kent, met hun aantal."""
        module = self._verhaal_module()
        if module is None:
            print(f"{C_RED}verhaal-module niet gevonden.{C_RESET}")
            return

        from collections import Counter
        from modules.body import verhaal as verhaal_module

        per_tag = Counter(r.get("tag") for r in module.laatste(10_000))
        print(f"{C_CYAN}--- Bekende tags ---{C_RESET}")
        for tag in verhaal_module.alle_tags():
            print(f"{C_CYAN}  {tag}: {per_tag.get(tag, 0)}{C_RESET}")

    def _verhaal_tag(self, user_input):
        """verhaal tag <naam> — de laatste 20 regels met die tag."""
        module = self._verhaal_module()
        if module is None:
            print(f"{C_RED}verhaal-module niet gevonden.{C_RESET}")
            return

        naam = user_input.strip()[len("verhaal tag"):].strip().lower()
        if not naam:
            print(f"{C_RED}Gebruik: verhaal tag <naam>{C_RESET}")
            return
        from modules.body import verhaal as verhaal_module

        if naam not in verhaal_module.alle_tags():
            print(
                f"{C_RED}Onbekende tag '{naam}'. "
                f"Bekend: {', '.join(verhaal_module.alle_tags())}{C_RESET}"
            )
            return

        regels = module.bevat(naam)
        if not regels:
            print(f"{C_CYAN}Geen regels met tag '{naam}'.{C_RESET}")
            return
        print(f"{C_CYAN}--- Tag '{naam}': {len(regels)} regel(s), laatste 20 ---{C_RESET}")
        for regel in regels[-20:]:
            print(f"{C_CYAN}  {self._verhaal_regel(regel)}{C_RESET}")

    # ------------------------------------------------------------------
    # Fase 11 — doelen, alleen lezen (plus één geforceerde tik)
    # ------------------------------------------------------------------

    def _doelen(self, user_input):
        """doelen — de open doelen met hun teller. Wijzigt niets."""
        module = self.loader.loaded_modules.get("doelen")
        if module is None:
            print(f"{C_RED}doelen-module niet gevonden.{C_RESET}")
            return
        from modules.body import doelen as doelen_module

        open_ = module.open_doelen()
        print(f"{C_CYAN}--- Doelen ({len(open_)}/{doelen_module.MAX_OPEN}) ---{C_RESET}")
        if not open_:
            print(f"{C_CYAN}  Geen open doelen.{C_RESET}")
        for d in open_:
            print(
                f"{C_CYAN}  {d['id']} | {d['bron']} | zone={d.get('zone') or '-'} | "
                f"wat={d.get('wat') or '-'} | pogingen={d['pogingen']}{C_RESET}"
            )

    def _doel_tick(self, user_input):
        """doel tick — forceert één ronde in plaats van vijf minuten wachten."""
        module = self.loader.loaded_modules.get("doelen")
        if module is None:
            print(f"{C_RED}doelen-module niet gevonden.{C_RESET}")
            return
        module.tick(forceer=True)
        print(f"{C_CYAN}Doel-tik gedraaid (poorten open).{C_RESET}")

    def _identiteit_check(self, user_input):
        """identiteit check — data tegen wat de code als waarheid gebruikt."""
        from modules.body import identiteitsbewaker as bewaker

        resultaat = bewaker.controleer()
        if not bewaker.heeft_bevindingen(resultaat):
            print(f"{C_CYAN}Geen afwijkingen tussen de data en de code.{C_RESET}")
            return
        print(f"{C_RED}--- Afwijkingen ---{C_RESET}")
        for soort, regels in resultaat.items():
            for regel in regels:
                print(f"{C_RED}  [{soort}] {regel}{C_RESET}")

    def _brein(self, user_input):
        """
        brein status | brein link
        De live brein-weergave (modules/network/brein_stream.py): status van de webpagina,
        of de link om hem te openen. De link bevat het token: toon hem alleen in je eigen console.
        """
        brein = self.loader.loaded_modules.get("brein_stream")
        if brein is None:
            print(f"{C_RED}brein_stream-module niet gevonden.{C_RESET}")
            return
        if user_input.lower().strip() == "brein link":
            print(f"{C_CYAN}{brein.link_tekst()}{C_RESET}")
        else:
            print(f"{C_CYAN}{brein.status_tekst()}{C_RESET}")

    def _handlers_dekking(self, user_input):
        """Welke geladen modules zag de tracer nog nooit? (zet eerst 'trace aan')"""
        try:
            from modules.debug import trace_overzicht
        except Exception as e:
            print(f"{C_RED}trace_overzicht kon niet geladen worden: {e}{C_RESET}")
            return
        tracer = getattr(self.event_bus, "tracer", None)
        if tracer is None:
            print(f"{C_RED}Deze EventBus heeft geen tracer.{C_RESET}")
            return
        geladen = getattr(self.loader, "loaded_modules", {}) or {}
        print(f"{C_CYAN}{trace_overzicht.dekking_tekst(tracer, geladen)}{C_RESET}")

    def _handlers_debug(self, user_input):
        """
        Telt hoeveel functies er op events luisteren (alleen lezen).
        De telling zelf zit in handler_overzicht.py; late import zodat een fout
        daar nooit de andere debug-commando's raakt (zelfde patroon als _audit).
        """
        try:
            from modules.debug import handler_overzicht
        except Exception as e:
            print(f"{C_RED}handler_overzicht kon niet geladen worden: {e}{C_RESET}")
            return
        subscribers = getattr(self.event_bus, "_subscribers", {})
        aantal_geladen = len(getattr(self.loader, "loaded_modules", {}) or {})
        print(f"{C_CYAN}{handler_overzicht.maak_tekst(subscribers, aantal_geladen)}{C_RESET}")

    def _audit(self, user_input):
        """
        Gebruik:
          audit                       -> hulptekst
          audit <woord>               -> audit-regels van dat woord
          audit laatste [n]           -> de n nieuwste regels
          audit afgewezen [dagen]     -> afwijzingen van de laatste dagen
          audit bron <naam>           -> alles met die bron
          audit event <tekst> [dagen] -> regels waarvan de eventnaam <tekst> bevat

        Puur lezen: de logica zit in audit_zoeken.py, dit is enkel de
        bediening. Alleen via de chat bereikbaar (geen los script).
        """
        # Late import: een fout in audit_zoeken mag nooit alle andere
        # debug-commando's onbruikbaar maken (zelfde patroon als _label).
        try:
            from modules.debug import audit_zoeken
        except Exception as e:
            print(f"{C_RED}audit_zoeken kon niet geladen worden: {e}{C_RESET}")
            return

        # "audit" is het eerste woord, de rest zijn de argumenten.
        delen = user_input.strip().split(maxsplit=1)
        argumenten = delen[1] if len(delen) > 1 else ""

        print(f"{C_CYAN}{audit_zoeken.voer_audit_uit(argumenten)}{C_RESET}")

    # ------------------------------------------------------------------
    # Datum-terugblik (roadmap punt 8, modules/knowledge/datum_terugblik.py)
    # ------------------------------------------------------------------

    def _is_zelftest(self, tekst):
        """Herkent 'zelftest ...', 'test jezelf' en de zinnen voor de volledige diagnose."""
        tekst = tekst.rstrip(".!? ")
        return (tekst == "zelftest" or tekst.startswith("zelftest ") or tekst == "test jezelf"
                or tekst in self.ZELFTEST_ALLES_ZINNEN)

    def _zelftest(self, user_input):
        """
        Gebruik:
          zelftest          -> volledige zelftest (tests, taalbegrip, rooktest, pyflakes, radon,
                               data, back-up, schijf, modules, consistentie, documentatie)
          zelftest snel     -> enkel pyflakes, data, foutenlog en de snelle gezondheidscontroles
          zelftest alles    -> de VOLLEDIGE DIAGNOSE: alles van "zelftest" plus dekking, dode code
                               en beveiliging (enkele minuten). Ook: "start full diagnostic".
          zelftest status   -> de laatste zelftest + de laatste vijf uitslagen
          test jezelf       -> zelfde als "zelftest"

        Puur lezen: de logica zit in modules/diagnose/zelftest.py, dit is enkel de
        bediening. De zelftest draait in een eigen thread, het gesprek blijft vrij.
        """
        module = self.loader.loaded_modules.get("zelftest")
        if not module:
            print(f"{C_RED}zelftest-module niet gevonden.{C_RESET}")
            return

        tekst = user_input.lower().strip().rstrip(".!? ")
        if tekst in self.ZELFTEST_ALLES_ZINNEN:
            argument = "alles"
        elif tekst == "test jezelf":
            argument = ""
        else:
            argument = tekst.replace("zelftest", "", 1).strip()

        if argument == "status":
            print(f"{C_CYAN}{module.status_tekst()}{C_RESET}")
            return
        if argument in ("trend", "trends"):
            print(f"{C_CYAN}{module.trend_tekst()}{C_RESET}")
            return
        if argument == "samenvatting":
            print(f"{C_CYAN}{module.samenvatting_tekst()}{C_RESET}")
            return
        if argument in ("hartslag", "meldingstest"):
            watchdog = self.loader.loaded_modules.get("watchdog")
            if not watchdog:
                print(f"{C_RED}watchdog-module niet gevonden.{C_RESET}")
                return
            tekst = watchdog.ping_nu() if argument == "hartslag" else watchdog.meldingstest_nu()
            print(f"{C_CYAN}{tekst}{C_RESET}")
            return
        if argument not in ("", "snel", "volledig", "alles", "diagnose"):
            print(f"{C_RED}Onbekend argument. Gebruik: zelftest, zelftest snel, zelftest alles, "
                  f"zelftest status, zelftest trend, zelftest samenvatting, zelftest hartslag "
                  f"of zelftest meldingstest.{C_RESET}")
            return

        def toon(bericht):
            print(f"{C_CYAN}{bericht}{C_RESET}")

        modus = {"snel": "snel", "alles": "alles", "diagnose": "alles"}.get(argument, "volledig")
        module.start_op_commando(modus, toon)

    def _datum_terugblik(self, user_input):
        """
        Toont wat de datum-terugblik NU zou vinden en waarom per afstand
        (1/3/6/12/24 maanden) wel of niet. Puur informatief: zegt niets
        hardop en wijzigt de spam-state niet.
        """
        module = self.loader.loaded_modules.get("datum_terugblik")
        if not module:
            print(f"{C_RED}datum_terugblik-module niet gevonden.{C_RESET}")
            return
        print(f"{C_CYAN}--- Datum-terugblik ---{C_RESET}")
        print(f"{C_CYAN}{module.status_tekst()}{C_RESET}")

    def _datum_terugblik_forceer(self, user_input):
        """
        Roept check_nu(forceer=True) ECHT aan: slaat de spamregels en Layer 5
        over en publiceert een echte layer4_response als er een treffer is.
        LET OP: dit telt als de melding van vandaag en zet de gemelde woorden
        in cooldown (zelfde patroon als 'topic suggesties forceer').
        """
        module = self.loader.loaded_modules.get("datum_terugblik")
        if not module:
            print(f"{C_RED}datum_terugblik-module niet gevonden.{C_RESET}")
            return
        gesproken, reden = module.check_nu(forceer=True)
        if gesproken:
            print(f"{C_CYAN}Datum-terugblik gemeld (zie Nova's antwoord).{C_RESET}")
        else:
            print(f"{C_CYAN}Niets gemeld: {reden}.{C_RESET}")

    # ------------------------------------------------------------------
    # Layer 0 — Memory
    # ------------------------------------------------------------------

    def _emergence_topic(self, user_input):
        """
        Punt 15 (16 augustus 2026): puur informatieve inspectie van
        _check_topic_sterkte() voor 1 specifiek topic -- toont de
        ruwe patroondata EN of elke afzonderlijke gate (confidence/
        timing/cooldown) zou slagen, ZONDER iets te publiceren of de
        cooldown-state te wijzigen. Analoog aan topic_suggestions.py's
        status_nu() (read-only variant naast de "echte" forceer-actie).
        """
        emergence = self.loader.loaded_modules.get("emergence_engine")
        if not emergence:
            print(f"{C_RED}emergence_engine-module niet gevonden.{C_RESET}")
            return

        delen = user_input.split()
        if len(delen) != 3:
            print(f"{C_RED}Gebruik: 'emergence topic <naam>' "
                  f"(bv. 'emergence topic memory_query').{C_RESET}")
            return

        topic_naam = delen[2]
        insight = emergence._check_topic_sterkte(topic_naam)

        if insight is None:
            print(f"{C_CYAN}Geen sterk genoeg patroon voor 'topic_detected:{topic_naam}' "
                  f"-- ontbrekende pattern_matcher, onbekend topic, te weinig "
                  f"observaties (< MIN_OBSERVATIES_VOOR_ANOMALIE), of geen "
                  f"most_common_hour/confidence beschikbaar.{C_RESET}")
            return

        haalt_drempel = emergence._haalt_layer4_drempel(insight["type"], insight["confidence"])
        mag_spreken = emergence._mag_nu_spreken()
        op_cooldown = emergence._op_cooldown(insight)

        print(f"{C_CYAN}--- emergence topic '{topic_naam}' ---{C_RESET}")
        print(f"{C_CYAN}  onderwerp: {insight['onderwerp']}, uur: {insight['uur']}, "
              f"confidence: {insight['confidence']:.2f}{C_RESET}")
        print(f"{C_CYAN}  haalt confidence-drempel: {haalt_drempel}{C_RESET}")
        print(f"{C_CYAN}  mag nu spreken (timing-gate): {mag_spreken}{C_RESET}")
        print(f"{C_CYAN}  op cooldown: {op_cooldown}{C_RESET}")
        print(f"{C_CYAN}  zou nu spreken: {haalt_drempel and mag_spreken and not op_cooldown}{C_RESET}")

    def _emergence_topic_forceer(self, user_input):
        """
        Punt 15: roept _on_elk_event() ECHT aan met een gesimuleerd
        topic_detected:<naam>-event -- publiceert dus daadwerkelijk
        naar layer4_response als alle gates slagen, EN wijzigt de
        cooldown-state (zelfde patroon als topic_suggestions.py's
        "topic suggesties forceer" -- geen gates omzeild, enkel de
        wachttijd op een organisch topic_detected-event overgeslagen).
        """
        emergence = self.loader.loaded_modules.get("emergence_engine")
        if not emergence:
            print(f"{C_RED}emergence_engine-module niet gevonden.{C_RESET}")
            return

        delen = user_input.split()
        # "emergence topic <naam> forceer" -> delen = [.., .., naam, "forceer"]
        if len(delen) != 4:
            print(f"{C_RED}Gebruik: 'emergence topic <naam> forceer' "
                  f"(bv. 'emergence topic memory_query forceer').{C_RESET}")
            return

        topic_naam = delen[2]

        emergence._on_elk_event({"bron": "debug"}, event_type=f"topic_detected:{topic_naam}")
        print(f"{C_CYAN}_on_elk_event() aangeroepen voor 'topic_detected:{topic_naam}'. "
              f"Als alle gates slaagden is er nu een layer4_response gepubliceerd "
              f"(zie Nova's antwoord hierboven/hieronder) en is de cooldown-state "
              f"bijgewerkt. Geen output hier betekent: een van de gates blokkeerde "
              f"(gebruik 'emergence topic {topic_naam}' voor de exacte reden).{C_RESET}")

    def _onderhoud(self, user_input):
        mem = self.loader.loaded_modules.get("memory")
        if mem:
            print(f"{C_CYAN}Onderhoudsronde wordt gestart...{C_RESET}")
            mem.run_maintenance()
        else:
            print(f"{C_RED}Memory-module niet gevonden.{C_RESET}")

    def _geheugen_stats(self, user_input):
        mem = self.loader.loaded_modules.get("memory")
        if mem:
            vers = user_input.lower() == "geheugen stats vers"
            stats = mem.get_stats(force_refresh=vers)
            print(f"{C_CYAN}Memory stats: {stats}{C_RESET}")
        else:
            print(f"{C_RED}Memory-module niet gevonden.{C_RESET}")

    def _geheugen_gezondheid(self, user_input):
        mem = self.loader.loaded_modules.get("memory")
        if mem:
            resultaat = mem.health_check()
            if resultaat["status"] == "ok":
                print(f"{C_CYAN}Memory gezondheid: OK — geen problemen gevonden.{C_RESET}")
            else:
                print(f"{C_RED}Memory gezondheid: PROBLEMEN{C_RESET}")
                for probleem in resultaat["problemen"]:
                    print(f"{C_RED}  - {probleem}{C_RESET}")
            print(f"{C_CYAN}Details: {resultaat['details']}{C_RESET}")
        else:
            print(f"{C_RED}Memory-module niet gevonden.{C_RESET}")

    # ------------------------------------------------------------------
    # Layer 5 — Context Manager (activiteit, focus, presence)
    # ------------------------------------------------------------------

    def _activiteit_debug(self, user_input):
        ad = self.loader.loaded_modules.get("activity_detector")
        if not ad:
            print(f"{C_RED}activity_detector-module niet gevonden.{C_RESET}")
            return
        info = ad.detect_activity()
        print(f"{C_CYAN}Ruwe venstertitel: {info.get('raw_window_title')!r}{C_RESET}")
        print(f"{C_CYAN}Ruwe procesnaam: {info.get('raw_process_name')!r}{C_RESET}")
        print(f"{C_CYAN}Herkend als: {info.get('activity')}{C_RESET}")
        print(f"{C_CYAN}Werkt aan Nova zelf: {info.get('is_working_on_nova')}{C_RESET}")

    def _focus_debug(self, user_input):
        fd = self.loader.loaded_modules.get("focus_detector")
        if not fd:
            print(f"{C_RED}focus_detector-module niet gevonden.{C_RESET}")
            return
        info = fd.get_focus_info()
        print(f"{C_CYAN}Seconden sinds laatste input: {info.get('seconds_since_input')}{C_RESET}")
        print(f"{C_CYAN}Focus-niveau: {info.get('focus_level')}{C_RESET}")

    def _presence_debug(self, user_input):
        pd = self.loader.loaded_modules.get("presence_detector")
        if not pd:
            print(f"{C_RED}presence_detector-module niet gevonden.{C_RESET}")
            return
        print(f"{C_CYAN}Webcam wordt gecheckt (lampje kan even flikkeren)...{C_RESET}")
        info = pd.detect_presence()
        print(f"{C_CYAN}Aantal gezichten: {info.get('faces_detected')}{C_RESET}")
        print(f"{C_CYAN}Alleen: {info.get('is_alone')}{C_RESET}")

    def _presence_debug_context(self, user_input):
        ctx_mgr = self.loader.loaded_modules.get("context_manager")
        if not ctx_mgr:
            print(f"{C_RED}context_manager-module niet gevonden.{C_RESET}")
            return
        print(f"{C_CYAN}Webcam wordt gecheckt EN doorgegeven aan context_manager...{C_RESET}")
        ctx_mgr.update_presence_info()
        print(f"{C_CYAN}{ctx_mgr.get_context_summary()}{C_RESET}")

    def _context(self, user_input):
        ctx_mgr = self.loader.loaded_modules.get("context_manager")
        if not ctx_mgr:
            print(f"{C_RED}context_manager-module niet gevonden.{C_RESET}")
            return
        print(f"{C_CYAN}{ctx_mgr.get_context_summary()}{C_RESET}")

    def _topics_debug(self, user_input):
        ctx_mgr = self.loader.loaded_modules.get("context_manager")
        if not ctx_mgr:
            print(f"{C_RED}context_manager-module niet gevonden.{C_RESET}")
            return
        topics = ctx_mgr.get_relevant_topics()
        huidige_activiteit = ctx_mgr.context.get("activity", "?")
        if not topics:
            print(
                f"{C_CYAN}Huidige activiteit: {huidige_activiteit} — "
                f"geen topics gekoppeld in ACTIVITEIT_NAAR_TOPICS.{C_RESET}"
            )
            return
        print(
            f"{C_CYAN}Huidige activiteit: {huidige_activiteit} — "
            f"topics: {', '.join(topics)}{C_RESET}"
        )

    def _context_geschiedenis(self, user_input):
        ctx_mgr = self.loader.loaded_modules.get("context_manager")
        if not ctx_mgr:
            print(f"{C_RED}context_manager-module niet gevonden.{C_RESET}")
            return

        delen = user_input.split()
        aantal = 10
        if len(delen) >= 3 and delen[2].isdigit():
            aantal = int(delen[2])

        regels = ctx_mgr.get_recent_log(aantal=aantal)
        if not regels:
            print(f"{C_CYAN}Nog geen geschiedenis beschikbaar.{C_RESET}")
            return

        print(f"{C_CYAN}--- Laatste {len(regels)} Layer 5-beslissing(en) ---{C_RESET}")
        for regel in regels:
            tijd = regel.get("time", "?")
            should_interrupt = regel.get("should_interrupt")
            reden = regel.get("reden", "?")
            print(f"  {tijd} — mag onderbreken: {should_interrupt} — reden: {reden}")

    # ------------------------------------------------------------------
    # Layer 6 — Personality
    # ------------------------------------------------------------------

    def _brugs(self, user_input):
        brugs = self.loader.loaded_modules.get("brugs_filter")
        if brugs is None:
            brugs = (getattr(self.event_bus, "modules", {}) or {}).get("brugs_filter")
        if brugs is None:
            print(f"{C_RED}brugs_filter-module niet gevonden.{C_RESET}")
            return

        tekst = user_input.lower().strip()
        if tekst == "brugs aan":
            brugs.zet_modus(True)
        elif tekst == "brugs uit":
            brugs.zet_modus(False)

        stand = "AAN" if brugs.aan else "UIT"
        print(f"{C_CYAN}Brugse modus: {stand}{C_RESET}")
        if brugs.aan:
            voorbeeld = "Dat is niet waar, wat gaat dat snel."
            print(f"{C_CYAN}  voorbeeld: {voorbeeld} -> {brugs.pas_toe(voorbeeld)}{C_RESET}")

    def _traits(self, user_input):
        resp_pipeline = self.loader.loaded_modules.get("response_pipeline")
        if not resp_pipeline:
            print(f"{C_RED}response_pipeline-module niet gevonden.{C_RESET}")
            return
        print(f"{C_CYAN}--- Live traits (in-memory, personality_engine.traits) ---{C_RESET}")
        for naam, waarde in resp_pipeline.personality.traits.items():
            print(f"{C_CYAN}  {naam}: {waarde}{C_RESET}")

    # ------------------------------------------------------------------
    # Activity-Aware Interaction
    # ------------------------------------------------------------------

    def _interruption_test(self, user_input):
        """
        Gebruik: interruption test <activiteit> <ja|nee> <aantal> [tijd_min]
        Het vijfde argument (tijd_min) is optioneel -- Fase 6
        (tijdsvenster-verfijning). Zonder dit argument wordt enkel het
        activiteit-brede totaal bijgewerkt, exact zoals voorheen.
        Geef bv. "interruption test coderen ja 5 10" om 5x "ja" te
        registreren op 10 minuten sinds start (dus in het "vroeg"
        -venster bij de standaard 20-minutengrens).
        """
        tracker = self.loader.loaded_modules.get("interruption_tracker")
        if not tracker:
            print(f"{C_RED}interruption_tracker-module niet gevonden.{C_RESET}")
            return

        delen = user_input.split()
        if len(delen) < 4:
            print(f"{C_RED}Gebruik: interruption test <activiteit> <ja|nee> <aantal> [tijd_min]{C_RESET}")
            return

        activiteit = delen[2]
        antwoord = delen[3].lower()
        aantal = int(delen[4]) if len(delen) >= 5 and delen[4].isdigit() else 1
        toegestaan = antwoord in ("ja", "yes", "true")

        # Zesde argument (optioneel): tijd_sinds_start in minuten, om
        # ook het venster-specifieke pad te kunnen testen zonder
        # eerst 20 minuten te moeten wachten.
        tijd_sinds_start = None
        if len(delen) >= 6:
            try:
                tijd_sinds_start = float(delen[5])
            except ValueError:
                print(f"{C_RED}Kon '{delen[5]}' niet als tijd (minuten) lezen, "
                      f"negeer tijdsvenster{C_RESET}")

        for _ in range(aantal):
            tracker.record_feedback(activiteit, toegestaan, tijd_sinds_start=tijd_sinds_start)

        print(
            f"{C_CYAN}{aantal}x geregistreerd: activiteit='{activiteit}', "
            f"toegestaan={toegestaan}"
            + (f", tijd_sinds_start={tijd_sinds_start} min" if tijd_sinds_start is not None else "")
            + C_RESET
        )
        print(f"{C_CYAN}Huidig patroon: {tracker.get_pattern(activiteit)}{C_RESET}")

    def _interruption_gedrag(self, user_input):
        """
        Gebruik: interruption gedrag <activiteit> [tijd_min]
        Het optionele tweede deel laat toe te testen wat Nova zou
        beslissen op een specifiek moment binnen de activiteit (Fase
        6, tijdsvenster-verfijning) -- bv. "interruption gedrag
        coderen 10" om het "vroeg"-gedrag te zien, "interruption
        gedrag coderen 30" voor het "laat"-gedrag.
        """
        resp_engine = self.loader.loaded_modules.get("response_engine")
        if not resp_engine:
            print(f"{C_RED}response_engine-module niet gevonden.{C_RESET}")
            return

        delen = user_input.split()
        if len(delen) < 3:
            print(f"{C_RED}Gebruik: interruption gedrag <activiteit> [tijd_min]{C_RESET}")
            return

        activiteit = delen[2]

        tijd_sinds_start = None
        if len(delen) >= 4:
            try:
                tijd_sinds_start = float(delen[3])
            except ValueError:
                print(f"{C_RED}Kon '{delen[3]}' niet als tijd (minuten) lezen, "
                      f"negeer tijdsvenster{C_RESET}")

        beslissing = resp_engine.beslis_interruption_gedrag(
            activiteit, tijd_sinds_start=tijd_sinds_start
        )
        print(f"{C_CYAN}Beslissing voor '{activiteit}'"
              + (f" (tijd={tijd_sinds_start} min)" if tijd_sinds_start is not None else "")
              + f": {beslissing}{C_RESET}")

    # ------------------------------------------------------------------
    # Layer 2 — Pattern Matcher
    # ------------------------------------------------------------------

    def _patronen(self, user_input):
        pm = self.loader.loaded_modules.get("pattern_matcher")
        if not pm:
            print(f"{C_RED}pattern_matcher-module niet gevonden.{C_RESET}")
            return

        delen = user_input.split()
        if len(delen) < 2:
            # Geen event_type opgegeven: toon algemene stats
            print(f"{C_CYAN}Layer 2 stats: {pm.get_stats()}{C_RESET}")
            return

        event_type = delen[1]

        print(f"{C_CYAN}--- Patroon voor '{event_type}' ---{C_RESET}")
        print("Ruwe data:", pm.get_pattern(event_type))
        print("Is nu actief?:", pm.is_pattern_active(event_type))
        print("Volgende verwachte moment:", pm.predict_next_occurrence(event_type))
        print("Anomalieën (laatste 7 dagen):", pm.get_anomalies(days=7))

    # ------------------------------------------------------------------
    # Layer 1 — Word Associations Learner
    # ------------------------------------------------------------------

    def _associaties(self, user_input):
        """
        Toont Layer 1's opgeslagen woordassociaties -- rechtstreeks
        uit word_associations_learner.py, buiten elke sjabloon/
        response_engine.py om. Puur om na te kijken OF en HOEVEEL
        Layer 1 effectief leert, los van of dat ooit zichtbaar wordt
        in een antwoord (dat hangt af van detect_definition() +
        een sterk genoeg PMI-verband, zie nova_state.md).

        Zonder woord: algemene stats (get_stats()).
        Met woord: alle associaties voor dat woord (get_associations()).
        """
        # Let op: de dynamische module-scan (module_loader.py) gebruikt
        # de BESTANDSNAAM als key in loaded_modules, niet het label uit
        # het "module_loaded"-event (dat blijft "word_associations",
        # puur een event-naam-keuze in word_associations_learner.py
        # zelf). Vandaar hier een fallback op beide mogelijke keys.
        wa = self.loader.loaded_modules.get("word_associations_learner")
        if not wa:
            wa = self.loader.loaded_modules.get("word_associations")
        if not wa:
            print(f"{C_RED}word_associations(_learner)-module niet gevonden.{C_RESET}")
            return

        delen = user_input.split()
        if len(delen) < 2:
            # Geen woord opgegeven: toon algemene stats
            print(f"{C_CYAN}Layer 1 stats: {wa.get_stats()}{C_RESET}")
            return

        woord = delen[1].lower()

        print(f"{C_CYAN}--- Associaties voor '{woord}' ---{C_RESET}")
        associaties = wa.get_associations(woord)
        if not associaties:
            print(f"(nog geen associaties opgeslagen voor '{woord}')")
            return
        print(associaties)
        print("Sentiment:", wa.get_word_sentiment(woord))

    def _bridge(self, user_input):
        """
        Toont Layer 1's find_bridge(): welke woorden zijn zowel met
        woord1 als woord2 geassocieerd, en hoe sterk (gemiddelde van
        beide PMI-scores). Puur om te controleren of/hoeveel bruggen
        er al gevonden worden, los van of dit ooit in een antwoord
        gebruikt wordt (dat is nog niet gekoppeld, zie nova_state.md).

        Gebruik: bridge <woord1> <woord2>
        """
        # Zelfde fallback-logica als _associaties(), zie uitleg daar.
        wa = self.loader.loaded_modules.get("word_associations_learner")
        if not wa:
            wa = self.loader.loaded_modules.get("word_associations")
        if not wa:
            print(f"{C_RED}word_associations(_learner)-module niet gevonden.{C_RESET}")
            return

        # Zelfde syntax als de "echte" intent (intent_router.py's
        # detect_bridge_query(), 9 augustus 2026): "bridge X en Y" of
        # "bridge X met Y", zodat dit debugcommando niet per ongeluk
        # 'en'/'met' als tweede woord pakt (was een bug: "bridge python
        # en kunst" gaf voorheen 'python' vs 'en' i.p.v. 'python' vs
        # 'kunst', want dit commando keek enkel naar de eerste 2 losse
        # woorden zonder een verbindingswoord te verwachten).
        m = re.match(r"bridge\s+(\w+)\s+(?:en|met)\s+([\w\s]+)", user_input.lower().strip())
        if not m:
            print(f"{C_RED}Gebruik: bridge <woord1> en/met <woord2>{C_RESET}")
            return

        woord1 = m.group(1).strip()
        woord2 = m.group(2).strip()

        print(f"{C_CYAN}--- Bridge tussen '{woord1}' en '{woord2}' ---{C_RESET}")
        bruggen = wa.find_bridge(woord1, woord2)
        if not bruggen:
            print(f"(geen gedeelde associaties gevonden tussen '{woord1}' en '{woord2}')")
            return
        for brugwoord, score in bruggen:
            print(f"  {brugwoord}: {score:.3f}")

    def _trending(self, user_input):
        """
        Toont Layer 1's get_trending(): welke woorden Kevin de
        laatste tijd het meest gebruikt heeft, met extra gewicht voor
        woorden die NIEUW zijn binnen dat venster (zie de docstring
        van get_trending() zelf in word_associations_learner.py voor
        de volledige uitleg van de score-berekening). Puur symbolisch,
        geen ML.

        Gebruik:
          trending                  (standaard: laatste 7 dagen)
          trending <dagen>          (bv. "trending 14")
        """
        # Zelfde fallback-logica als _associaties(), zie uitleg daar.
        wa = self.loader.loaded_modules.get("word_associations_learner")
        if not wa:
            wa = self.loader.loaded_modules.get("word_associations")
        if not wa:
            print(f"{C_RED}word_associations(_learner)-module niet gevonden.{C_RESET}")
            return

        delen = user_input.split()
        window_days = 7
        if len(delen) >= 2:
            try:
                window_days = int(delen[1])
            except ValueError:
                print(f"{C_RED}Gebruik: trending <dagen> (bv. 'trending 14'){C_RESET}")
                return

        print(f"{C_CYAN}--- Trending (laatste {window_days} dagen) ---{C_RESET}")
        resultaten = wa.get_trending(window_days=window_days)
        if not resultaten:
            print(f"(geen recent actieve woorden binnen {window_days} dagen)")
            return
        for woord, score in resultaten:
            print(f"  {woord}: {score:.2f}")

    def _sentiment_woorden(self, user_input):
        """
        Toont Layer 1's get_positive_words()/get_negative_words().

        BELANGRIJK — zelfde kanttekening als in get_word_sentiment()
        zelf: dit is GEEN ML-sentimentmodel, enkel een simpele,
        symbolische schatting op basis van twee vaste woordenlijsten.
        Dit is bovendien bewust NIET de sentiment-bron die elders in
        Nova gebruikt wordt (zie nova_state.md) — puur een los
        opvraag-commando voor Layer 1's eigen inschatting.

        Gebruik: sentiment woorden
        """
        wa = self.loader.loaded_modules.get("word_associations_learner")
        if not wa:
            wa = self.loader.loaded_modules.get("word_associations")
        if not wa:
            print(f"{C_RED}word_associations(_learner)-module niet gevonden.{C_RESET}")
            return

        positief = wa.get_positive_words()
        negatief = wa.get_negative_words()

        print(f"{C_CYAN}--- Positieve woorden (Layer 1) ---{C_RESET}")
        if not positief:
            print("(geen woorden boven de drempel)")
        else:
            for woord, score in positief:
                print(f"  {woord}: {score:.2f}")

        print(f"{C_CYAN}--- Negatieve woorden (Layer 1) ---{C_RESET}")
        if not negatief:
            print("(geen woorden boven de drempel)")
        else:
            for woord, score in negatief:
                print(f"  {woord}: {score:.2f}")

    # ------------------------------------------------------------------
    # Wikipedia Teacher — ruw API-antwoord inspecteren (Bug #8-onderzoek,
    # 31 juli 2026)
    # ------------------------------------------------------------------

    def _wiki_debug(self, user_input):
        """
        Haalt het RUWE Wikipedia-antwoord op voor een woord en toont het
        volledige 'type' en 'extract'-veld, zonder enige verdere
        verwerking door wikipedia_teacher.py. Puur voor onderzoek: zo
        zien we exact wat de API teruggeeft, i.p.v. te gissen naar wat
        _extract_definition() / _extract_first_disambiguation_target()
        ermee doen.

        Gebruik: wiki debug <woord>
        """
        wt = self.loader.loaded_modules.get("wikipedia_teacher")
        if not wt:
            print(f"{C_RED}wikipedia_teacher-module niet gevonden.{C_RESET}")
            return

        delen = user_input.split(maxsplit=2)
        if len(delen) < 3:
            print(f"{C_RED}Gebruik: wiki debug <woord>{C_RESET}")
            return

        woord = delen[2].strip()

        summary = wt._fetch_summary(woord)
        if not summary:
            summary = wt._fetch_summary(woord.capitalize())

        if not summary:
            print(f"{C_RED}Geen Wikipedia-resultaat gevonden voor '{woord}'.{C_RESET}")
            return

        print(f"{C_CYAN}--- Ruw Wikipedia-antwoord voor '{woord}' ---{C_RESET}")
        print(f"{C_CYAN}type: {summary.get('type')!r}{C_RESET}")
        print(f"{C_CYAN}title: {summary.get('title')!r}{C_RESET}")
        print(f"{C_CYAN}extract:{C_RESET}")
        print(f"{summary.get('extract')!r}")

        # Als het een doorverwijspagina is, meteen ook tonen wat onze
        # eigen extractiefunctie ermee zou doen — zo zien we in één
        # oogopslag of het probleem in de API-data zit of in onze
        # eigen parsing-logica.
        if summary.get("type") == "disambiguation":
            alternatief = wt._extract_first_disambiguation_target(
                summary.get("extract", ""), woord
            )
            print(f"{C_CYAN}--> _extract_first_disambiguation_target() geeft terug: "
                  f"{alternatief!r}{C_RESET}")

    # ------------------------------------------------------------------
    # User Preferences (kevin_profile.py / sentiment_classifier.py /
    # kandidaat_suggesties.py) -- 26 juli 2026
    # ------------------------------------------------------------------

    def _preferences_debug(self, user_input):
        """
        Toont in één oogopslag de status van de volledige User
        Preferences-module: aantal voorkeuren/afkeuren, sentiment-
        classifier-status (getraind of niet, laatste hertraining,
        aantal openstaande twijfelgevallen), en kandidaat-suggesties-
        status (aantal al gedaan). Puur uitlezen, geen wijzigingen.
        """
        profiel = self.loader.loaded_modules.get("kevin_profile")
        classifier = self.loader.loaded_modules.get("sentiment_classifier")
        kandidaten = self.loader.loaded_modules.get("kandidaat_suggesties")

        print(f"{C_CYAN}--- User Preferences: status ---{C_RESET}")

        if not profiel:
            print(f"{C_RED}kevin_profile-module niet gevonden.{C_RESET}")
        else:
            # get_by_sentiment() is de publieke, stabiele API -- gebruikt
            # bewust NIET _bepaal_actief_sentiment() (privé-methode)
            # rechtstreeks, zodat deze debug-code niet afhankelijk is
            # van kevin_profile.py's interne opslagstructuur.
            n_positief = len(profiel.get_by_sentiment("positief"))
            n_gemengd = len(profiel.get_by_sentiment("neutraal_gemengd"))
            n_negatief = len(profiel.get_by_sentiment("negatief"))

            print(f"{C_CYAN}Profiel: {n_positief} positief, {n_gemengd} neutraal_gemengd, "
                  f"{n_negatief} negatief (totaal {n_positief + n_gemengd + n_negatief} woorden).{C_RESET}")

        if not classifier:
            print(f"{C_RED}sentiment_classifier-module niet gevonden.{C_RESET}")
        else:
            model_status = "geladen" if classifier.model is not None else "NIET geladen (train_sentiment_classifier.py nog niet gedraaid)"
            status = classifier._laad_hertraining_status()
            # Fase A (2 oktober 2026): telt door Kevin gelabelde unieke
            # twijfelzinnen, niet meer ruwe logregels (zie
            # sentiment_classifier.py).
            n_gelabeld = classifier._tel_gelabelde_twijfelzinnen()
            n_sinds_laatste = n_gelabeld - status["gelabeld_bij_laatste_training"]

            print(f"{C_CYAN}Sentiment-classifier: model {model_status}.{C_RESET}")
            print(f"{C_CYAN}Laatste hertraining: {status['laatste_training'] or 'nog nooit'}.{C_RESET}")
            print(f"{C_CYAN}Gelabelde twijfelzinnen: {n_gelabeld} totaal, {n_sinds_laatste} nieuw sinds "
                  f"laatste hertraining (drempel: {classifier.HERTRAINING_DREMPEL}).{C_RESET}")

        if not kandidaten:
            print(f"{C_RED}kandidaat_suggesties-module niet gevonden.{C_RESET}")
        else:
            n_gesuggereerd = len(kandidaten._al_gesuggereerd)
            print(f"{C_CYAN}Kandidaat-suggesties: {n_gesuggereerd} suggestie(s) ooit gedaan "
                  f"(PMI-drempel: {kandidaten.MIN_PMI_DREMPEL}).{C_RESET}")

    # ------------------------------------------------------------------
    # Layer 6 — Emotion Engine + MicroLearning-koppeling
    # (nova_state.md punt 8, koppeling emotion_engine <-> microlearning)
    # ------------------------------------------------------------------

    def _emotie_debug(self, user_input):
        """
        Toont in één oogopslag de actuele emotion_engine-state EN of
        de nieuwe MicroLearning-koppeling actief is (personality/
        emotion correct geregistreerd in event_bus.modules). Puur
        uitlezen, geen wijzigingen -- zelfde opzet als _traits()/
        _preferences_debug() hierboven.

        Handig om na een testbericht (bv. "dankjewel, dat helpt echt")
        meteen te zien of current_mood/intensity/overstimulation.level
        daadwerkelijk veranderd zijn, zonder zelf emotion_state.json
        te moeten openen.
        """
        emotion = self.event_bus.modules.get("emotion")
        personality = self.event_bus.modules.get("personality")

        print(f"{C_CYAN}--- Emotion Engine: status ---{C_RESET}")

        if not emotion:
            print(f"{C_RED}emotion-module niet gevonden in event_bus.modules "
                  f"-- controleer of response_pipeline.py's "
                  f"event_bus.register_module('emotion', self.emotion) "
                  f"is doorgevoerd.{C_RESET}")
            return

        state = emotion.state
        print(f"{C_CYAN}current_mood: {state.get('current_mood')}{C_RESET}")
        print(f"{C_CYAN}intensity: {state.get('intensity')}{C_RESET}")
        print(f"{C_CYAN}last_trigger: {state.get('last_trigger')}{C_RESET}")
        print(f"{C_CYAN}last_reaction: {state.get('last_reaction')}{C_RESET}")

        overstim = state.get("overstimulation", {})
        print(f"{C_CYAN}overstimulation.level: {overstim.get('level')} "
              f"(drempel: {overstim.get('threshold')}){C_RESET}")
        print(f"{C_CYAN}overstimulation.last_overflow_behavior: "
              f"{overstim.get('last_overflow_behavior')}{C_RESET}")

        if not personality:
            print(f"{C_RED}personality-module niet gevonden in event_bus.modules "
                  f"-- MicroLearning-koppeling kan hierdoor niet werken.{C_RESET}")
        else:
            print(f"{C_CYAN}identity_state.current_energy: "
                  f"{personality.state.get('current_energy')}{C_RESET}")
            print(f"{C_CYAN}identity_state.overstimulation_level: "
                  f"{personality.state.get('overstimulation_level')}{C_RESET}")

    # ------------------------------------------------------------------
    # Intent Classifier (Fase 1-6, 28 juli 2026)
    # ------------------------------------------------------------------

    def _intent_debug(self, user_input):
        """
        Toont de status van de Intent Classifier: hoeveel voorbeelden,
        welke categorieën, wanneer voor het laatst getraind. Puur
        uitlezen, geen wijzigingen.
        """
        clf = self.loader.loaded_modules.get("intent_classifier")
        if not clf:
            print(f"{C_RED}intent_classifier-module niet gevonden.{C_RESET}")
            return

        stats = clf.get_stats()
        print(f"{C_CYAN}--- Intent Classifier: status ---{C_RESET}")
        print(f"{C_CYAN}Aantal voorbeelden: {stats['aantal_voorbeelden']}{C_RESET}")
        print(f"{C_CYAN}Categorieën: {', '.join(stats['categorieën'])}{C_RESET}")
        print(f"{C_CYAN}Laatst getraind: {stats['laatst_getraind'] or 'nog nooit'}{C_RESET}")
        print(f"{C_CYAN}Model geladen: {stats['model_geladen']}{C_RESET}")
        print(f"{C_CYAN}Laatste Layer 0-scan: "
              f"{clf.metadata.get('laatste_layer0_scan') or 'nog nooit'}{C_RESET}")

    def _intent_test(self, user_input):
        """
        Test een zin rechtstreeks tegen de Intent Classifier, buiten
        de normale intent_router.py-flow om (dus GEEN pending_question,
        GEEN drempel-logica, GEEN logging naar unmatched_intents.jsonl
        -- puur het kale predict()-resultaat, ter inspectie).

        Gebruik: intent test <zin>
        """
        clf = self.loader.loaded_modules.get("intent_classifier")
        if not clf:
            print(f"{C_RED}intent_classifier-module niet gevonden.{C_RESET}")
            return

        # "intent test" is 2 woorden, de rest is de te testen zin.
        delen = user_input.split(maxsplit=2)
        if len(delen) < 3:
            print(f"{C_RED}Gebruik: intent test <zin>{C_RESET}")
            return

        zin = delen[2]
        resultaat = clf.predict(zin)
        if resultaat is None:
            print(f"{C_RED}Geen getraind model beschikbaar.{C_RESET}")
            return

        print(f"{C_CYAN}--- Intent test: '{zin}' ---{C_RESET}")
        print(f"{C_CYAN}Label: {resultaat['label']} "
              f"(confidence: {resultaat['confidence']}){C_RESET}")
        top3 = sorted(resultaat["all_scores"].items(), key=lambda x: -x[1])[:3]
        print(f"{C_CYAN}Top 3: {top3}{C_RESET}")

    def _intent_retrain(self, user_input):
        """
        Forceert retrain_vanuit_bestanden() handmatig, i.p.v. te
        wachten op de periodieke 4-uur-cyclus in main.py's
        achtergrond_loop(). Handig om meteen te zien of een correctie/
        Layer 0-voorbeeld al effect heeft, zonder uren te moeten
        wachten tijdens het testen.
        """
        clf = self.loader.loaded_modules.get("intent_classifier")
        if not clf:
            print(f"{C_RED}intent_classifier-module niet gevonden.{C_RESET}")
            return

        print(f"{C_CYAN}Hertraining wordt gestart...{C_RESET}")
        gelukt = clf.retrain_vanuit_bestanden()
        if gelukt:
            print(f"{C_CYAN}Hertraining geslaagd. {clf.get_stats()}{C_RESET}")
        else:
            print(f"{C_RED}Hertraining mislukt (zie logs hierboven).{C_RESET}")

    def _hint_test(self, user_input):
        """
        Fase 13 (2 november 2026): toont naast elkaar wat de Intent
        Classifier van een zin vindt EN wat de concept-hint (core/
        concept_hint.py, via concepts.json) ervan vindt, plus wat
        intent_router.py daadwerkelijk zou doen. Puur informatief: geen
        pending_question, geen logging, niets wordt uitgevoerd.

        Gebruik: hint test <zin>
        """
        # Late import: een fout in concept_hint mag nooit alle andere
        # debug-commando's onbruikbaar maken (zelfde patroon als _label).
        try:
            from core import concept_hint
        except Exception as e:
            print(f"{C_RED}concept_hint kon niet geladen worden: {e}{C_RESET}")
            return

        # "hint test" is 2 woorden, de rest is de te testen zin.
        delen = user_input.split(maxsplit=2)
        if len(delen) < 3:
            print(f"{C_RED}Gebruik: hint test <zin>{C_RESET}")
            return

        zin = delen[2]
        print(f"{C_CYAN}--- Hint test: '{zin}' ---{C_RESET}")

        # 1. Wat vindt de classifier?
        clf = self.loader.loaded_modules.get("intent_classifier")
        router = self.loader.loaded_modules.get("intent_router")
        drempel_direct = getattr(router, "DREMPEL_DIRECT", 0.70)
        drempel_vraag = getattr(router, "DREMPEL_VRAAG", 0.30)
        resultaat = clf.predict(zin) if clf else None

        if resultaat is None:
            print(f"{C_CYAN}Classifier: geen getraind model beschikbaar.{C_RESET}")
        else:
            print(f"{C_CYAN}Classifier: '{resultaat['label']}' "
                  f"(confidence: {resultaat['confidence']}){C_RESET}")

        # 2. Wat vindt de concept-hint? (los van de drempels)
        hint = concept_hint.hint_voor_zin(zin)

        # LET OP: leest concept_hint._cache rechtstreeks (intern
        # attribuut, geen publieke API) -- mag hier, voor een
        # developer-only debug-commando, maar niet elders herhalen.
        concepts = concept_hint._cache.get("concepts")
        if concepts is None:
            print(f"{C_RED}Concepts: kon concepts.json niet laden "
                  f"(controleer het pad in hint_voor_zin()).{C_RESET}")
        else:
            woorden = concept_hint.haal_sleutelwoorden(zin, concepts)
            print(f"{C_CYAN}Gekende sleutelwoorden: "
                  f"{', '.join(woorden) if woorden else '(geen)'}{C_RESET}")

        if hint is None:
            print(f"{C_CYAN}Hint: geen (geen gekend woord binnen "
                  f"{concept_hint.MAX_AFSTAND} stap van een anker, of een "
                  f"gelijkspel tussen categorieën).{C_RESET}")
        else:
            print(f"{C_CYAN}Hint: '{hint['label']}' via '{hint['sleutelwoord']}' "
                  f"-> '{hint['anker']}' (afstand {hint['afstand']}){C_RESET}")

        # 3. Wat zou intent_router.py nu echt doen?
        if resultaat is None:
            conclusie = "niets (zonder classifier-resultaat komt de router niet bij de hint)"
        elif resultaat["confidence"] >= drempel_direct:
            conclusie = (f"classifier voert '{resultaat['label']}' DIRECT uit "
                         f"(hint wordt niet gebruikt)")
        elif resultaat["confidence"] >= drempel_vraag:
            conclusie = (f"classifier vraagt bevestiging voor '{resultaat['label']}' "
                         f"(hint wordt in versie 1 niet gebruikt)")
        elif hint is None:
            conclusie = "loggen naar unmatched_intents.jsonl, dan normale fallback"
        else:
            conclusie = (f"HINT vraagt bevestiging voor '{hint['label']}' "
                         f"(classifier was te onzeker)")
        print(f"{C_CYAN}Router zou doen: {conclusie}.{C_RESET}")


def init_module(event_bus, loader=None):
    """
    LET OP: afwijkende signature t.o.v. de meeste modules
    (init_module(event_bus, sem)) — DebugCommands heeft de loader
    zelf nodig, niet de semantic_module. Wordt daarom, net als
    pending_question.py en interruption_tracker.py, handmatig geladen
    in module_loader.py (niet via de dynamische pkgutil-scan) met de
    loader zelf als tweede argument.
    """
    instance = DebugCommands(event_bus, loader)
    event_bus.publish("module_loaded", {"name": "debug_commands"})
    return instance