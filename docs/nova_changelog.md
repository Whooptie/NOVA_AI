# 🗂️ Nova — Changelog

> Archief van opgeloste bugs en afgeronde werkpunten, verplaatst vanuit
> `nova_state.md` op 18 juli 2026 om dat bestand overzichtelijk te
> houden. `nova_state.md` blijft de plek voor: architectuur, huidige
> laag-status, en NOG OPEN bugs/werkpunten. Dit bestand is puur
> geschiedenis — niet nodig om bij elk nieuw gesprek te uploaden,
> enkel handig als je wil terugzoeken wanneer/hoe iets werd opgelost.
>
> Volgorde: chronologisch, oudste eerst, zoals ze oorspronkelijk in
> `nova_state.md` stonden.

---

## ✅ Opgeloste bugs

| # | Bug | Bestand | Urgentie | Oplossing |
| --- | --- | --- | --- | --- |
| 1 | OpenWeatherMap API-key hardcoded én gelekt in chat. | weather.py | 🔴 DIRECT | Opgelost (2 juli 2026 — key naar .env, python-dotenv) |
| 1b | Stad-extractie pakte leestekens mee (bv. "gent?" i.p.v. "gent") | weather.py | 🟢 Laag | Opgelost (2 juli 2026 — strip(".,!?;:") toegevoegd) |
| 1c | Weer-intent werd niet herkend bij korte zinnen ("weer in Gent?") | intent_router.py | 🟡 Medium | Opgelost (2 juli 2026 — losse woord-detectie i.p.v. vaste triggerzinnen) |
| 1d | Weekdagnaam kwam in het Engels terug ("Monday" i.p.v. "maandag") | weather.py | 🟢 Laag | Opgelost (3 juli 2026 — eigen NL-weekdaglijst i.p.v. strftime %A) |
| 2 | Windows-pad hardcoded in save_path | memory.py | 🟡 Medium | Opgelost (2 juli 2026 — portable pad via Path(**file**), werkt op elke PC/gebruiker) |
| 3 | Dode code (uitgecommentarieerde handlers) | chat.py | 🟢 Laag | Opgelost (11 juli 2026 — meegenomen bij bug #5: dode `on_weather_response()` + subscribe verwijderd uit `chat.py`, dode `time_response`/`weather_response`/`date_response`/`math_response`-afdruktakken verwijderd uit `main.py`) |
| 4 | overstimulation.level = 1.0 als standaard | emotion_state.json | 🟢 Laag | Opgelost (zie bug #11 voor de oorspronkelijke fix, en Layer 6-sectie 17 juli 2026 voor de latere karakterherziening die de trigger-stappen zelf ook verlaagde) |
| 5 | Personality/tone pipeline bypassed door weer/tijd/math | response_pipeline.py | 🟡 Medium | Opgelost (11 juli 2026 — `weather.py`, `time.py` en `math.py` publiceren nu `layer4_response` i.p.v. rechtstreeks `chat_response`/`math_response`; lopen zo alle drie door dezelfde tone-keten als definities. Bijvangst: `math.py` publiceerde voorheen `math_response`/`msg`, een event dat nergens meer werd afgeluisterd — rekenvragen waren dus stil; nu ook zichtbaar. Dode restanten opgeruimd: `chat.py`'s `on_weather_response()` + subscribe (zie ook bug #3), en de dode `time_response`/`weather_response`/`date_response`/`math_response`-afdruktakken in `main.py`.) |
| 10 | Layer 1 (`word_associations_learner.py`) hield geen rekening met senses: bij een meerduidig woord (bv. "python" = zowel de slang als de programmeertaal) werden alle co-occurrences door elkaar geteld, ongeacht welke betekenis bedoeld was in de zin. Ontdekt tijdens Layer 4-testen (8 juli 2026): `response_engine.py` toonde de definitie van "python" als slang, aangevuld met de associatie "snel" — die associatie kwam vermoedelijk uit gesprekken over de programmeertaal, niet het dier. Ook `semantic.get_best_definition()` koos altijd de sense met hoogste confidence, niet noodzakelijk de bedoelde (bv. "hond" gaf soms de korte definitie i.p.v. de volledige biologische definitie). Live bevestigd (8 juli 2026) met "hond" (2 senses) en "hart" (5 senses) in Kevin's echte `concepts.json`. | word_associations_learner.py / semantic.py / response_engine.py / chat.py / intent_router.py / kevin_profile.py | 🟢 Laag | Opgelost (26 juli 2026, volledig traject in één sessie — 11 woorden met meerdere senses in `concepts.json` geïdentificeerd (hart, schaal, python, vel, oog, been, werk, trap, ketting, rust, mes), elk met nieuw `signaalwoorden`-veld per sense. Nieuwe `detect_sense(word, context_words)` in `semantic.py`'s `SenseEngine`, vergelijkt signaalwoorden met de woorden in de zin (of `None` bij geen duidelijke winnaar/gelijke stand). `word_associations_learner.py`'s `learn_from()` gebruikt nu `woord#sense_id` als opslagsleutel waar een sense gedetecteerd wordt, anders gewoon het kale woord (geen breuk voor woorden zonder senses) — `word_associations.json` gereset omdat de oude, vermengde testdata niet migreerbaar was. `get_meaning()`/`get_best_definition()` accepteren nu een optionele `context_words`-parameter en gebruiken `detect_sense()` bij het TONEN van een definitie, niet enkel bij het opslaan. `response_engine.py`'s `generate()`/`_sterkste_associatie()` idem, plus doorgegeven vanuit `intent_router.py` (volledige vraagzin) en `chat.py`'s Wikipedia-vangnet. Als laatste vangnet: `kevin_profile.py` kreeg een nieuw `sense_voorkeuren`-blok (`set_sense_voorkeur()`/`get_sense_voorkeur()`) en `intent_router.py` een nieuw commando `onthoud sense <woord>` (toont genummerde lijst, Kevin kiest een nummer) — enkel gebruikt wanneer `detect_sense()` zelf geen duidelijke match vindt in de zin zelf. Prioriteitsvolgorde bevestigd: context in de zin > Kevin's voorkeur > hoogste confidence. Live getest en bevestigd in Kevin's echte Nova-omgeving: "python is code" na eerdere context gaf gescheiden `python#1`/`python#2`-potjes in `word_associations.json` zonder vermenging; "hart is muziek" en "trap is een pedaal van mijn fiets" gaven correct `hart#5`/`trap#1`; `onthoud sense python` → keuze 1 → "wat is python" gaf nadien consistent de gekozen sense terug. `algemeen.py` bijgewerkt met het nieuwe commando onder de VOORKEUREN-sectie.) |
| 11 | Nova's `emotion_state.json` stond structureel op een hoge `overstimulation.level` — elk antwoord, ongeacht onderwerp, kreeg het "overprikkeld_chaotisch_snel"-sjabloon (😵⚡💥) van `tone_engine.py`. Twee samenhangende oorzaken gevonden: (1) startwaarde stond op 1.0 (max), ver boven de threshold van 0.75 — Nova begon dus al overprikkeld bij het opstarten; (2) `emotion_engine.py` had geen enkel pad naar beneden — `apply_trigger()` verhoogde `overstimulation.level` bij triggers met `overflow_behavior` (bv. `excitement`, `focus`) met +0.15, maar niets liet het ooit weer zakken. | emotion_engine.py / Layer 6 | 🟡 Medium | Opgelost (11 juli 2026 — startwaarde naar 0.1 in `emotion_state.json`; `_apply_overstimulation_decay()` toegevoegd aan `emotion_engine.py` met TWEE decay-vormen die samenwerken: (a) tijd-gebaseerd — `last_trigger_timestamp` bijgehouden, elke minuut stilte laat het niveau zakken met `decay_per_minute` (standaard 0.05, instelbaar in `emotion_state.json` zonder code te wijzigen); (b) interactie-gebaseerd — triggers ZONDER `overflow_behavior` (bv. `confusion`) geven nu ook -0.05. Live getest: Nova start rustig bij `enthousiast_snel`, en bij snel herhaalde `excitement`-triggers (sneller dan de decay kan bijbenen) schakelt ze terecht over naar `overprikkeld_chaotisch_snel` — het systeem is nu omkeerbaar i.p.v. permanent vast te zitten.) |
| 12 | `apply_energy_modulation()`'s gewichten (0.7+0.3+0.2=1.2) telden op tot boven 1.0 — `current_energy` clampte bij hoge traits altijd naar de bovengrens en bleef daar structureel vastzitten (zelfversterkende val, de geclampte 1.0 voedde zichzelf terug in de volgende ronde). Ontdekt direct nadat `BehaviorModifiers` voor het eerst echt werd aangeroepen (zie Layer 6-sectie). | behavior_modifiers.py | 🟡 Medium | Opgelost (17 juli 2026 — gewichten herverdeeld naar 0.5/0.2/0.3, samen exact 1.0) |
| 13 | `update_state()`'s `energy_boost`/`energy_drop` clampten nooit tussentijds — een tussenwaarde kon nog steeds >1.0 zijn (bv. 0.9 + 0.40 = 1.30) vóór `apply_energy_modulation()` (bug #12's fix) daarmee ging rekenen, waardoor energie bij herhaalde triggers alsnog naar de bovengrens bleef geduwd worden ondanks correcte gewichten. | personality_engine.py | 🟡 Medium | Opgelost (17 juli 2026 — tussentijdse clamp direct na energy_boost/energy_drop, vóór de modifiers aan de beurt komen) |
| 14 | `gesture_profiles.json` werd door `tone_engine.py` wel ingeladen (`self.gesture_profiles`) maar nooit gekoppeld aan `tone["gesture_data"]` — `expression_injector.py`'s `_inject_gestures()` vond dus altijd lege data en deed in de praktijk nooit iets, ondanks dat het bestand al langer bestond. Vierde voorbeeld van hetzelfde "dode data"-patroon als personality_style/response_style/identity_state eerder deze sessie. | tone_engine.py | 🟢 Laag | Opgelost (17 juli 2026 — nieuwe `_apply_gesture_data()`-methode, plus nieuw `text_hint`-veld per profiel in `gesture_profiles.json`) |
| 15 | `antwoord_wie_ben_je()` las het statische `"age"`-veld uit identity.json, dat sinds de karakterherziening bewust op `null` staat — gaf dus altijd "onbekend jaar" terug in plaats van een zinvolle leeftijd. | self_query.py | 🟢 Laag | Opgelost (17 juli 2026 — gebruikt nu dezelfde `_bereken_leeftijd_tekst()`-helper als `antwoord_leeftijd()`) |
| 16 | `train_classifier.py`'s vergelijking `nieuwe_score >= huidige_score` crashte met een `TypeError` bij de allereerste training ooit, omdat er nog geen bestaand model was om `_evalueer_huidig_model()` tegen te draaien (gaf `None` terug). Gevonden en gefixt door Claude tijdens lokaal testen, VOOR Kevin het script ooit draaide. | train_classifier.py | 🟢 Laag | Opgelost (17 juli 2026 — expliciete `if huidige_score is None: wordt_actief = True`-tak toegevoegd) |
| 17 | `signal_trait_mapping.json` bevatte van meet af aan een `"focus"`-signaal, maar dat kwam nergens voor in `training_data.json` of de woordenlijst-fallback in `microlearning.py` — kon dus nooit herkend worden, ondanks dat de koppeling naar traits al wel bestond. | microlearning.py / training_data.json | 🟢 Laag | Opgelost (18 juli 2026 — 7 nieuwe trainingsvoorbeelden + 2 benchmark-voorbeelden + woordenlijst-uitbreiding toegevoegd, gevolgd door hertraining. Live bevestigd: focus_hyperfocus_tendency/chaotic_variability's tellers bewogen correct.) |
| 18 | `pattern_matcher.py` had nog twee tijdelijke testwaarden staan uit de ontwikkelfase: `MIN_OBSERVATIES_VOOR_ANOMALIE` op 3 i.p.v. een realistische productiewaarde, en `save_to_disk()` tellergebaseerd (`total % 2 == 0`) i.p.v. tijdgebaseerd. Dat laatste hield ook een stil risico in: bij `exit`/`/reboot` kon de laatst binnengekomen observatie nooit weggeschreven zijn als `total` net oneven was op dat moment. | pattern_matcher.py | 🟢 Laag | Opgelost (18 juli 2026 — drempel naar 10, opslag omgebouwd naar een `threading.Timer`-achtergrondlus die elke 5 min opslaat bij wijzigingen (`_dirty`-vlag), plus nieuwe `shutdown()` die bij afsluiten altijd nog één keer definitief opslaat. Project-brede audit bevestigde dat geen andere module hetzelfde risico had.) |
| 19 | Punt/vraagteken/uitroepteken/komma aan het einde van een woord werd meegenomen bij een definitie-vraag (bv. "wat is een gitaar." → woord `"gitaar."` i.p.v. `"gitaar"`). `.strip()` in `chat.py`'s `on_definition()` verwijdert enkel witruimte, geen leestekens — dat vervuilde woord ging vervolgens naar `get_meaning()`, de is_a-relatiecheck, ÉN de Wikipedia-fallback (`wikipedia_teacher.py`), waar het zowel de zoekopdracht kon laten falen als lelijke tekst gaf in foutmeldingen/teach-suggesties. | chat.py / wikipedia_teacher.py | 🟢 Laag | Opgelost (18 juli 2026 — `word.strip(".,!?;:")` toegevoegd in `chat.py`'s `on_definition()`, vlak na de lidwoord-stripping en vóór het woord waar dan ook gebruikt wordt. Extra defensief vangnet toegevoegd in `wikipedia_teacher.py`'s `on_wiki()` zelf, voor het geval een andere module ooit rechtstreeks een `intent_wiki`-event stuurt zonder via `chat.py` te lopen. Live getest: "wat is een gitaar.", "wat is een computer?", "wat betekent hond!" geven nu allemaal een schoon antwoord zonder leesteken in het woord. **Bijkomende observatie tijdens het testen (niet dezelfde bug, apart gehouden):** "wat is fysica?" toonde dat Wikipedia dit keer wél correct gevonden werd, maar dat `_extract_definition()` er soms nog steeds geen bruikbare definitie uit kan halen — mogelijk verwant aan bug #8 hieronder, nog niet onderzocht. Zie bug #8 in `nova_state.md` voor deze losse observatie.) |
| 20 | Oude/nieuwe `concepts.json`-entries kregen bijna nooit een automatische `is_a`-relatie via `_auto_extract_is_a()` in `semantic.py`. Oorzaak: de regex herkende enkel definities die LETTERLIJK beginnen met "een X met/die/dat/...", terwijl bijna elke Wikipedia-definitie in de praktijk het patroon "[Het woord] is een X die/dat/..." volgt (het woord zelf staat eerst). Op de volledige bestaande dataset (201 bruikbare definities) matchte de oude regex slechts 4 keer (2%). | semantic.py | 🟢 Laag | Opgelost (18 juli 2026 — drie nieuwe regex-patronen toegevoegd voor "[woord] is/zijn een X ...", plus de samengestelde "waarmee/waarin/waaruit/waardoor/waarop/waarvoor"-vormen naast het bestaande losse "waar". Dekking op dezelfde dataset steeg van 2% (4 matches) naar 28% (56 matches), geen foute match in de steekproef. Bewust GEEN herstelscript gebouwd voor bestaande senses — enkel nieuw geleerde woorden (via `teach` of Wikipedia) profiteren automatisch. Live bevestigd met "zeilboot" → automatisch `is_a: vaartuig`, `source: auto_extract`. Bewust nog NIET aangepakt: definities met een bijvoeglijk naamwoord tussen "een" en het echte target-zelfstandig-naamwoord (bv. "een grote, niet-giftige slang") — vraagt een POS-check per woord, apart werkpuntje voor later.) |
| 21 | `module_loader.py` vroeg Layer 1 op via `self.loaded_modules.get("word_associations")` (stap 3B voor `response_engine.py`, EN stap 3E voor het nieuwe `emergence_engine.py`) — maar de dynamische modules-lus slaat elke module op onder de kale bestandsnaam, dus de echte key is `"word_associations_learner"`. Beide plekken kregen daardoor stilzwijgend `None` in plaats van de echte Layer 1-instantie, zonder ooit een foutmelding (defensieve `if word_assoc else {}`-code ving het stil op). **Gevonden tijdens het bouwen en live testen van Layer 7** (20 juli 2026) — `emergence_engine.debug_layers_status()` toonde `word_associations_aanwezig: False` ondanks een correct gevulde `layers`-dict. Bevestigt meteen dat dit ook Layer 4 al sinds 8 juli trof: de "personal touch" (Fase 2, `_sterkste_associatie()`) kon dus nooit tonen, ondanks dat de code er wel voor gebouwd was. | module_loader.py | 🟡 Medium | Opgelost (20 juli 2026 — key op beide plekken (stap 3B `response_layers`, stap 3E `emergence_layers`) gecorrigeerd naar `"word_associations_learner"`. Live bevestigd op twee manieren: `emergence debug` toont nu `word_associations_aanwezig: True`, en "wat is python" toont voor het eerst een echte personal-touch-zin ("Dat associeer je hier trouwens opvallend vaak met 'favoriet'!") in plaats van enkel de kale definitie.) |
| 22 | Bij het opruimen van een per-abuis dubbel gedefinieerde `_onderwerp_label()`-methode (tijdens Layer 7 Fase 1b) verwijderde een onzorgvuldige zoek/vervang-bewerking van Claude ook de functie-header (`def analyze_topic_frequency(self) -> Optional[Dict]:`) van een AANGRENZENDE methode — de docstring en body van die methode bleven vervolgens hangen als losse, kale code binnen `_onderwerp_label()`, zonder dat Python dit als syntaxfout zag (een docstring-literal is geldige, uitvoerbare code, ook zonder functiekop erboven). Pas zichtbaar bij het eerstvolgende gebruik: een `AttributeError: 'EmergenceEngine' object has no attribute 'analyze_topic_frequency'` bij het `emergence`-commando. | emergence_engine.py | 🟢 Laag | Opgelost (20 juli 2026 — ontbrekende functiekop + sectie-comment teruggeplaatst op de juiste plek. **Proces-aanpassing nadien:** vanaf Fase 1c/1d test Claude voortaan altijd een volledige `reflect()`-aanroep met ALLE insight-types tegelijk (niet enkel de nieuw toegevoegde methode apart) vóór een bestand wordt teruggegeven — dit type samenvoegfout (functiekop/sectie-grens die verdwijnt bij het opruimen van aangrenzende code) zou anders pas bij Kevin zichtbaar worden in plaats van vooraf. Geen soortgelijk probleem meer opgetreden bij de twee daaropvolgende insight-types.) |
| 23 | Elke ongeherkende chatzin liep via `intent_router.py` door `SemanticConceptsModule._detect_relation()`, die op losse SUBSTRING-patronen zocht (`" is een "`, `" lijkt op "`, `" zijn "`, ...) zonder te checken of dat wel een echte kennisrelatie-zin was. Een gewone chatzin als "oké, dank je, dat helpt" of "dat lijkt op wat ik bedoelde" kon zo'n patroon toevallig bevatten; `RelationFlowEngine.start_relation_flow()` maakte dan voor het losse subject/object-woord een nieuw `unknown`/`auto`/`0.1`-concept aan zodra dat woord nog geen senses had. Op deze manier ontstonden minstens 26 losse ruis-concepten (o.a. "lijkt", "oké", "wat", "hoe", "dank", "helpt", "nova", "emergence") plus een duplicaat-sense `dier#2`, ontdekt tijdens een opruimbeurt van `concepts.json` op 12 juli 2026. | semantic.py | 🟡 Medium | Opgelost (25 juli 2026 — `RelationParser` kreeg een `STOPWOORDEN`-set met vraagwoorden/tussenwerpsels/functiewoorden plus een nieuwe `is_ruiswoord()`-check. `SemanticConceptsModule._detect_relation()` past deze check nu toe VOORDAT `start_relation_flow()` wordt aangeroepen — maar ALLEEN als het subject/object nog geen ECHTE sense heeft (`definition != "unknown"`); een woord met enkel een bestaande unknown/ruis-sense telt hierbij bewust NIET als "al bestaand", anders zou de check net verkeerd om werken (eerste testronde toonde dit: "echt" en "warm" hadden na een eerdere, nog niet volledig gecorrigeerde testrun al een unknown-sense, waardoor de eerste check-versie de stopwoordenfilter ten onrechte oversloeg). Bestaande, betekenisvolle concepten worden nooit geblokkeerd, ook al staat hun woord toevallig in `STOPWOORDEN`. Live getest (25 juli 2026): "oké, dank je, dat helpt" en "echt is een woord" geven nu correct fallback/"kan niet bewijzen" i.p.v. een nieuwe relatie-vraag; "een kat is een dier" en de bijhorende ja/nee-confirm-flow blijven ongewijzigd werken; reasoning-check (`explain_is_a`, Fase 7) blijft correct rapporteren op basis van enkel de echte, bevestigde relaties. **Losse opschoonactie (niet dezelfde bug, wel gevolg ervan):** de 26 bestaande ruis-concepten + `dier#2` + 3 extra ruis-concepten die tijdens het testen zelf ontstonden ("tegenovergestelde", "eigenschappen", "woord") zijn handmatig door Kevin verwijderd uit `concepts.json`, geverifieerd door Claude met een volledige scan op resterende `unknown`/`auto`/`0.1`-senses (geen gevonden, 187 concepten resterend). **Apart, verder onderzocht en afgerond op 27 juli 2026 (zie bug #24 hieronder):** enkele concepten ("alles", "goed", "top", "paard", "vulkaan", "gletsjer", "oase", "komeet") hadden wél een echte, betekenisvolle definitie maar stonden toch op `source: auto, confidence: 0.1` — bleek een copy-paste-restant uit een eerder Claude-gesprek (verkeerd sjabloon niet aangepast), geen bug in `semantic.py` zelf. Alle 8 gecorrigeerd naar `source: user, confidence: 1.0`.) |
| 24 | Woordsoort-detectie (`detect_pos()` in `semantic.py`) had geen echte classificatie — enkel een korte, hardcoded lijst van 12 infinitieven werd gecheckt tegen de KALE, onvervoegde vorm. Vervoegde vormen zoals "drink" (ik-vorm van "drinken") of "speel" (ik-vorm van "spelen") matchten nooit, en vielen daardoor door naar de onvoorwaardelijke `"noun"`-default. Bijwoorden/voorzetsels ("graag", "heel", "snel", "aan") hadden hetzelfde probleem — er bestond geen categorie voor functiewoorden. `auto_learn()` sloeg zulke woorden vervolgens op als ruis-concept (`source: auto`, `confidence: 0.1`, `definition: unknown`). Dit was exact dezelfde onderliggende oorzaak als de reeds bekende Bug #9 (tot dan toe enkel "omzeild" via een stopwoordenlijst in `response_pipeline.py`, 8 juli 2026) — het onderzoek naar de resterende ruis-concepten (zie bug #23 hierboven) legde nu de structurele oorzaak zelf bloot. | semantic.py | 🟡 Medium | Opgelost (27 juli 2026 — 1. infinitieven-lijst uitgebreid met veelgebruikte werkwoorden; 2. nieuwe vervoeging-herkenning: elk woord wordt getest op veelvoorkomende vervoegingsuitgangen (`-t`, `-en`, `-de`, `-den`, `-d`), de overblijvende stam gecombineerd met `-en`/`-n` gecheckt tegen de infinitieven-lijst; 3. TWEEDE ITERATIE nodig (eerste versie miste nog "speel"/"loop"/"maak"): Nederlandse spellingsregel toegevoegd dat een lange klinker in de ik-vorm bij een vervoegingsuitgang NIET verdubbeld blijft (speel→spelen, niet "speelen") — bij stam eindigend op medeklinker + dubbele klinker (`ee`/`oo`/`uu`) wordt ook de enkelvoudige klinkervorm geprobeerd; 4. nieuwe `FUNCTIEWOORDEN`-set (zelfde patroon als bug #23's `STOPWOORDEN`) — `detect_pos()` geeft nu `"function"` terug voor bijwoorden/voorzetsels, en `auto_learn()` weigert expliciet een concept aan te maken bij dat resultaat. Deze ene fix loste BEIDE bestaande aanroeproutes tegelijk op: zowel directe `auto_learn()`-aanroepen als `response_pipeline.py`'s `_auto_learn_from_sentence()` (die zelf al `if pos_guess != "noun": continue` checkte, en dus automatisch meeprofiteert). Live getest (27 juli 2026): "ik drink koffie" en "dat werkt graag samen" geven geen nieuwe ruis-concepten meer voor "drink"/"graag" (bevestigd via `concepts.json`-scan). "samen" bleek nog als ruis aangemaakt te worden (nog niet in `FUNCTIEWOORDEN`) — direct toegevoegd. **Opruiming bestaande ruis (Kevin, 27 juli 2026):** verwijderd (hoorden nooit een concept te zijn): `drink`, `speel`, `vind`, `heel`, `snel`, `aan`, `graag`, `gene`, `samen`. Hersteld met een echte, volledige definitie (dit ZIJN gewone, geldige zelfstandige naamwoorden — hun probleem lag bij een falende Wikipedia-extractie, zie bug #8, niet bij `detect_pos()`): `piano` (muziekinstrument), `script` (geschreven code-bestand, incl. `signaalwoorden` en een `related_to`-relatie naar `programma`), `programma` (computerinstructies, met de reciproque relatie terug naar `script`). Bug #9 is met deze fix STRUCTUREEL opgelost, niet langer enkel omzeild.) |
| 25 | `IntentRouter.handle_confirmation()` was een leeg geraamte: gaf altijd `False` terug, ongeacht `self.awaiting_confirmation` (die zelf ook nergens in de codebase ooit op `True` werd gezet — dubbel dood dus). Onderzoek bevestigde dat `handle_teach()`/`handle_example()` altijd direct publiceren zonder ooit een bevestigingsstap te zetten, en dat het echte, actief werkende bevestigingsmechanisme elders zit (`semantic.py`'s `RelationFlowEngine.handle_confirm()`, aangeroepen bij een losse "ja"/"nee" op een semantic-vraag). | intent_router.py | 🟢 Laag | Opgelost (30 juli 2026 — bewust gekozen voor VERWIJDEREN i.p.v. invullen, om geen extra bevestigingsstap aan de `teach`-flow toe te voegen. Drie plekken verwijderd: de `self.awaiting_confirmation = None` in `__init__`, de volledige `handle_confirmation()`-methode, en de aanroep `if self.handle_confirmation(text): return` in `route()`. Live getest: `teach koi noun` gevolgd door `teach koi een siervis, een gedomesticeerde vorm van de karper, gekweekt om zijn kleurpatroon` verliep exact zoals voorheen — direct opgeslagen, geen bevestigingsvraag, concept correct aangemaakt met `source: user, confidence: 1.0` na de upgrade van `unknown`/`0.1`. Geen gedragswijziging, enkel dode code weg.) |
| 26 | Layer 7's `analyze_timing_pattern()` had geen inhoudelijk filter over welke event_types als 'tijdspatroon'-insight mochten verschijnen — enkel de statistische drempels (total/confidence). `_onderwerp_label()` had bovendien geen aparte tak voor `activity_started:`-events (viel terug op de kale, technische naam) en `_topic_naam_labels` dekte slechts 1 van de 16 voorkomende `topic_detected:`-namen. Ontdekt tijdens een volledige controle van `patterns_layer2.json` op Kevins verzoek: `activity_started:unknown_gedetecteerd` (total=67, sterkste kandidaat van alle activity-events qua aantal) zou zonder ingrijpen de sterkste kanshebber zijn geweest om als insight getoond te worden, ondanks dat dit inhoudelijk zinloos is ("we weten niet wat je deed"). | emergence_engine.py | 🟡 Medium | Opgelost (30 juli 2026 — nieuwe `INSIGHT_WAARDIGE_ACTIVITEITEN`-whitelist toegevoegd in `__init__`, bewust een WHITELIST i.p.v. blacklist zodat nieuwe/toekomstige activiteiten standaard stil blijven totdat Kevin ze zelf toevoegt. `topic_detected:*` mag generiek door de whitelist-check (gespreksonderwerpen, inherent minder gevoelig); `activity_started:*` wordt per activiteit getoetst in `analyze_timing_pattern()`, vóór een event_type als kandidaat wordt toegevoegd. Kevins whitelist: `coderen`, `coding_gedetecteerd`, `werken_aan_nova_gedetecteerd`, `schaken`, `lezen`, `slapen` — bewust NIET toegevoegd: `koffie zetten`, `naar de tandarts`, `talking_to_nova_gedetecteerd` (zou anders al bij elk gesprek met Nova zelf triggeren) en `unknown_gedetecteerd` (blijvend uitgesloten, inhoudelijk zinloos). Daarnaast `_activity_naam_labels` toegevoegd (analoog aan `_topic_naam_labels`, die zelf ook aangevuld werd van 1 naar 16 vertaalde topic-namen) en een nieuwe `activity_started:`-tak in `_onderwerp_label()`, zodat een whitelisted activiteit netjes Nederlands klinkt i.p.v. de kale naam met `_gedetecteerd`-achtervoegsel. Live getest via het `emergence`-debugcommando: `werken_aan_nova_gedetecteerd` verscheen correct vertaald als "aan mijn eigen code werken" in een tijdspatroon-insight; `unknown_gedetecteerd` verscheen terecht niet, ondanks de hoogste total van alle activity-events. **Bijkomende observatie tijdens het testen (apart gehouden, niet meteen aangepakt):** de resulterende zin "je bent meestal rond 19u bezig met aan mijn eigen code werken" klinkt grammaticaal dubbelop — vermoedelijk een samenspel tussen het vaste sjabloon en de labeltekst zelf, mogelijk 3 modules die hierin meespelen. Bewust niet gefixt tijdens deze sessie om geen konijnenhol te openen; apart werkpunt voor later.) |
| 27 (was bug #8) | Wikipedia-extractie leverde geen bruikbare definitie op voor woorden die op Wikipedia een DOORVERWIJSPAGINA zijn (bv. "wat is fysica?" — "Fysica" verwijst door naar "Natuurkunde"). Bleek bij onderzoek drie opeenvolgende, aparte problemen te zijn in `wikipedia_teacher.py`: (1) `_extract_first_disambiguation_target()`'s regex verwachtte dat het eerste alternatief in de lijst met een HOOFDLETTER begint — werkte voor eigennamen ("Mercurius kan verwijzen naar: Mercurius (planeet)...") maar niet voor abstracte begrippen met een kleine-letter-hoofdbetekenis ("Fysica kan verwijzen naar: natuurkunde..."); (2) een eerste fixpoging nam ten onrechte aan dat de alternatieven met KOMMA'S gescheiden zijn — bevestigd via het nieuwe `wiki debug <woord>`-commando bleek Wikipedia's extract-veld newlines (`\n`) te gebruiken, een komma zit soms wél BINNEN één alternatief ("een fysica, een leerboek over de fysica"); (3) bij sommige doorverwijspagina's ("Mercurius kan verwijzen naar:", "Bank kan verwijzen naar:") geeft de REST-summary-API HELEMAAL GEEN lijst mee in extract — die data staat enkel in de HTML-pagina, niet in het platte-tekst-veld, dus kon geen enkele tekst-parsing hier ooit iets opleveren. | wikipedia_teacher.py | 🟢 Laag | Opgelost (31 juli 2026 — (1)+(2): `_extract_first_disambiguation_target()` herschreven om op `\n` te splitsen i.p.v. op hoofdletters/komma's, per regel het deel vóór een eventuele komma te nemen, en bij >2 woorden (een omschrijving, geen los begrip) door te gaan naar de volgende regel — bij een kort alternatief van 2 woorden wordt het LAATSTE woord gepakt ("financiële instelling" → "instelling"), TENZIJ het eerste woord een hoofdletter heeft (dan eigennaam-voorrang, "Mercurius (planeet)" → "Mercurius"). (3): nieuwe `_fetch_disambiguation_links_meerdere()` toegevoegd, roept MediaWiki's ECHTE `action=query&prop=links`-API aan (niet de REST-summary-API) als vangnet wanneer het extract-veld leeg is. Onderweg nog een VIERDE, apart bugje gevonden en gefixt: `_fetch_summary()`'s `word.capitalize()` zet niet enkel de eerste letter om, maar ALLE andere letters naar kleine letters — vernielde daardoor multi-woord-titels als "CVV Mercurius" tot het onbestaande "Cvv mercurius"; gefixt door enkel de eerste letter aan te passen als die al kleine letter was. **Nieuwe functionaliteit, niet enkel een bugfix:** wanneer de links-API-fallback MEERDERE, evenwaardige kandidaten oplevert zonder duidelijke rangorde (bv. "mercurius" → CVV Mercurius/Caduceus/tijdschrift/...), stelt Nova nu een korte, genummerde keuzevraag i.p.v. blind de eerste (vaak irrelevante) link te pakken — nieuwe `self._pending_wiki_choice`-state (zelfde patroon als `semantic.py`'s `pending_relation`), afgehandeld via nieuwe `verwerk_wiki_keuze()`, gecheckt in `intent_router.py`'s `route()` vóór de bestaande generieke sense-choice (`text.isdigit()`). Bewust NIET het generieke `pending_question`-systeem hergebruikt, want dat is expliciet bedoeld voor ja/nee-achtige reacties, niet voor een open meerkeuze (zie `pending_question_roadmap.md`). Tijdens het testen bleek een tussentijdse versie de vraag nooit te tonen — oorzaak: `_extract_first_disambiguation_target()` riep zelf nog de (inmiddels overbodige) enkelvoudige links-API-fallback aan, waardoor `alternatief` in `on_wiki()` altijd al gevuld was en de nieuwe keuze-logica nooit bereikt werd; die dubbele aanroep is verwijderd. Live bevestigd, volledige cyclus: "wat is fysica" → direct "natuurkunde" (geen vraag, tekst-extractie vond meteen een duidelijke hoofdbetekenis); "wat is chemie" → direct "scheikunde"; "wat is bank" → direct "instelling"; "wat is mercurius" → keuzevraag met 4 titels, antwoord "2" → correct "Caduceus" opgehaald en opgeslagen, pending-state daarna correct leeg (bevestigd doordat een volgend, ongerelateerd bericht "hey" weer gewoon als greeting werd herkend). **Nog niet aangepakt, bewust als apart werkpunt genoteerd (zie `nova_state.md`):** als een woord al een bestaand concept heeft, is er nog geen manier om ALSNOG een andere/aanvullende betekenis van Wikipedia op te vragen. **Vervolgfix, zelfde dag (31 juli 2026):** de links-API-kandidatenlijst had geen inhoudelijke rangschikking — bij "mercurius" verschenen de eerste 4 gevonden links toevallig allemaal weinig relevante titels (voetbalclub, twee tijdschriften), terwijl "Mercurius (planeet)"/"(mythologie)"/... wél bestaan maar verderop in Wikipedia's linklijst stonden. `_fetch_disambiguation_links_meerdere()` verzamelt nu EERST alle bruikbare links (geen vroege afkap meer tijdens het verzamelen), sorteert daarna titels MET een haakjes-suffix ("Mercurius (planeet)") vooraan en titels ZONDER haakjes ("CVV Mercurius") achteraan, en kapt pas daarna af tot max_kandidaten — een simpele, structurele heuristiek (haakjes aanwezig ja/nee), geen inhoudelijke relevantiebeoordeling. Live bevestigd: "wat is mercurius" toont nu "Mercurius (Henk Tieman)", "Mercurius (mythologie)", "Mercurius (pensioenfonds)", "Mercurius (planeet)" als de 4 opties — beduidend relevanter dan voorheen; keuze "4" haalt correct de planeet-definitie op. **Derde vervolgfix, zelfde dag (31 juli 2026) — "zijn er nog andere betekenissen"-flow, VOLLEDIG AFGEROND:** nieuwe natuurlijke vraagzinnen toegevoegd in `intent_router.py`'s `detect_definition()` ("zijn er nog andere betekenissen", "wat betekent het nog (meer)", incl. typo-variant "wat betekend het nog"), die `intent_wiki_andere_betekenis` publiceren met het woord van de LAATSTE definitievraag (hergebruikt het bestaande `_laatste_definitie_woord`-attribuut, zodat Kevin het woord niet hoeft te herhalen — "wat is fysica" gevolgd door "zijn er nog andere betekenissen" werkt zonder "fysica" opnieuw te typen). Nieuwe `on_wiki_andere_betekenis()` in `wikipedia_teacher.py` combineert BEIDE bronnen (REST-tekst-extractie ÉN links-API, i.p.v. te stoppen bij de eerste bruikbare kandidaat zoals `on_wiki()` doet), dedupliceert (titels ZONDER haakjes op het kale kleine-letter-woord, titels MET haakjes op de volledige tekst — "Mercurius (planeet)" en "Mercurius (element)" zijn aparte begrippen, "fysicus"/"Fysicus" zijn hetzelfde), sorteert op haakjes-suffix (zelfde heuristiek als de vorige vervolgfix), en filtert kandidaten die al gedekt zijn door een bestaande sense via nieuwe `_filter_reeds_gekende_kandidaten()`. `_teach_word()` kreeg een nieuwe `voeg_toe`-parameter: bij `True` wordt NOOIT overschreven of geweigerd (in tegenstelling tot het bestaande, ongewijzigde `on_wiki()`-pad), maar altijd een NIEUWE sense aangemaakt via `self.semantic.sense_engine.add_sense()` rechtstreeks — bewust NIET via `teach_engine.teach()`, want die upgrade een eventuele oude `unknown`-sense stilzwijgend in plaats van een écht nieuwe sense te forceren. Relaties worden nu gekoppeld aan de sense die ECHT net aangemaakt/bijgewerkt is (via een nieuwe `sense_id_voor_relaties`-tracking), niet meer blind aan `senses[0]` zoals de oude code deed — bij meerdere senses zou dat anders relaties van sense #2 op sense #1 plakken. **Twee bugjes gevonden en gefixt tijdens het live testen:** (a) `_haal_bestaande_definities_op()` gebruikte eerst `self.semantic.concepts` rechtstreeks, wat een `AttributeError` gaf (`SemanticConceptsModule` heeft dat attribuut niet, enkel de onderliggende `ConceptStore`-klasse) — gecorrigeerd naar de al bestaande, correcte `self.semantic.export_concept()`-facade-methode (zelfde patroon dat `_teach_word()` al gebruikte); (b) de eerste vraagzin-detectie gebruikte EXACTE zin-gelijkheid (`t in [...]`), waardoor zelfs een kleine natuurlijke variatie ("...van fysica" erachter) al niet matchte en de zin in de ML-fallback belandde — gecorrigeerd naar startswith-matching op een kernzin, met het woord optioneel herkend na "van "/"voor "; (c) `_filter_reeds_gekende_kandidaten()` vergeleek bij een haakjes-variant van het opgezochte woord zelf eerst de VOLLEDIGE titel-met-haakjes tegen de definitietekst (bv. "mercurius (planeet)") — die exacte combinatie staat vrijwel nooit letterlijk zo in een lopende zin, waardoor "Mercurius (planeet)" bij een reeds-bestaande "Mercurius is de planeet..."-sense ten onrechte NIET gefilterd werd; gecorrigeerd om in dat geval enkel de haakjes-INHOUD ("planeet") als los woord te vergelijken. Live eindresultaat bevestigd: "fysica" kreeg via deze flow een tweede sense (`fysica#2`, definitie over "fysicus", `source: wikipedia`, is_a-relatie correct op sense #2 en niet op sense #1) — een volgende "wat betekent het nog" voor fysica toont daarna terecht enkel nog de 2 resterende, nog niet gekende opties ("Fysica (Aristoteles)"/"Fysica (boek)"); "mercurius" toonde na het kiezen van "Caduceus" (vorige vervolgfix) een keuzelijst van 6 nieuwe opties mét "Mercurius (planeet)" er nog tussen (bug (c) hierboven), en na de fix verdween die optie terecht uit de lijst zodra er al een "planeet"-sense bestond.) |
| 28 | `identity_state.json` had een eigen, plat `overstimulation_level`-veld dat `conversation_engine.py`'s `probeer_mood_observatie()` leest voor de overprikkeld-observatie, maar dat werd NOOIT bijgewerkt door `emotion_engine.py`'s eigen, genestelde `state["overstimulation"]["level"]` (met tijd-decay, +0.06/-0.08-stappen bij elke trigger) — twee losse waarheden die nooit synchroon liepen. Ontdekt tijdens het live bevestigen van `conversation_engine.py`'s rustig-/overprikkeld-observatietakken (energiek-tak was al eerder bevestigd, zie eerdere sectie): de overprikkeld-tak leek pas te werken bij een handmatige JSON-aanpassing, maar triggerde niet vanzelf via echte emotie-triggers. | emotion_engine.py | 🟡 Medium | Opgelost (1 augustus 2026 — `apply_trigger()` spiegelt de actuele `overstimulation.level`-waarde nu direct door naar `personality_engine.state["overstimulation_level"]` + een expliciete `personality_engine._save_state()`-aanroep, telkens nadat de eigen (genestelde) waarde is bijgewerkt. `emotion_state.json` blijft bewust de bron van waarheid; `identity_state.json`'s platte veld is nu puur een spiegel. Bevestigd dat `emotion.apply_trigger()` in de hele codebase maar op één plek wordt aangeroepen — `response_pipeline.py`'s `_apply_emotion_trigger()`, bij een greeting — en daar altijd al `personality_engine=self.personality` meegeeft, dus de fix werkt zonder verdere aanpassingen elders. Live bevestigd: 9x "hey" typen liet `overstimulation_level` via echte triggers oplopen van 0.1 naar 0.565 (boven de 0.5-drempel), waarna een onbekende zin correct de overprikkeld-observatie opleverde ("Er komt nu best veel tegelijk binnen bij mij. Hoe zit het bij jou!") — zonder enige handmatige JSON-aanpassing. Rustig-tak (`energy < 0.3`) apart al bevestigd via een tijdelijke handmatige waarde. Met deze fix zijn alle drie de mood-observatie-takken (energiek/rustig/overprikkeld) nu live bevestigd.) |
| 29 | Eenhedenconversie moest altijd via de expliciete `.to(...)`-syntax (bv. "1kg.to(g)") — een natuurlijke zin als "hoeveel is 1 kg in gram" werd niet herkend en ging naar de fallback. Genoteerd als open idee op 1 augustus 2026, met een proof-of-concept voor één zinspatroon. | intent_router.py | 🟢 Laag | Opgelost (2 augustus 2026 — `detect_conversie()` herkent drie zinspatronen en vertaalt ze naar math.py's `.to(...)`-syntax: (A) "hoeveel X is Y Z", (B) "Y Z in X", (C) "zet/converteer/reken Y Z (om) naar X" — patroon C nieuw gebouwd deze sessie, patroon A/B bleken al verder af dan het oorspronkelijke idee-briefje suggereerde. Het `NL_EENHEDEN`-woordenboek (vertaalt Nederlandse eenheidswoorden naar math.py's interne korte codes) aangevuld met de eenheden die dezelfde sessie aan math.py's Fase 5 punt 14 zijn toegevoegd: `inch`/`duim`, `stone`/`steen`, `zeemijl`/`nmi`. Live getest: "zet 5 kg om naar pond" → `5kg.to(lb) = 11.02 lb`, "converteer 10 stone naar kg" → `63.50 kg`, "hoeveel inch is 30 cm" → `11.81 inch`, "1 zeemijl in km" → `1.852 km` — allemaal correct.) |
| 30 | `wikipedia_teacher.py`'s `_teach_word()` (het pad via `teach_engine.teach()` voor een nieuwe Wikipedia-sense) corrigeerde achteraf wel `sense["source"]` naar `"wikipedia"`, maar niet de nieuw ingevoerde `status` (bleef op `"confirmed"`, want `teach()` gaat intern altijd via `source="user"`), en ook niet `metadata.sources`/de bijbehorende audit_log-entry (bleven `"user"` tonen). Ontdekt tijdens het live testen van de trust-state-migratie (zie sectie "Verwijderpad, Trust State & Contradiction Checker" in `nova_state.md`) met het testwoord "narwal": de sense kreeg `source: wikipedia` + `status: confirmed` — een innerlijk tegenstrijdige combinatie die precies het probleem was dat trust state moest oplossen. | wikipedia_teacher.py | 🟡 Medium | Opgelost (6 augustus 2026 — drie plekken in `_teach_word()`/`_extract_relations()` gecorrigeerd: (1) `_extract_relations()` geeft nu `status: "unverified"` mee aan elke automatisch geëxtraheerde is_a-relatie; (2) het "bestaande Wikipedia-sense overschrijven"-blok zet `status` expliciet terug naar `"unverified"` bij een update; (3) het `teach_engine.teach()`-pad zet niet enkel `sense["status"] = "unverified"`, maar trekt ook `metadata.sources` (verwijdert `"user"`, voegt `"wikipedia"` toe, tenzij er al een andere bijdrage van Kevin zelf bestaat) en de laatste bijpassende audit_log-entry (`sense_created`/`sense_upgrade` met `source: "user"` → `"wikipedia"`) recht. Live herbevestigd met "narwal": `source`, `status`, `metadata.sources` én de audit_log-entry staan nu overal consistent op `wikipedia`/`unverified`.) |
| 31 | Eenhedenconversie moest altijd via de expliciete `.to(...)`-syntax (bv. "1kg.to(g)") — een natuurlijke zin als "hoeveel is 1 kg in gram" werd niet herkend en ging naar de fallback. Genoteerd als open idee op 1 augustus 2026, met een proof-of-concept voor één zinspatroon. | intent_router.py | 🟢 Laag | Opgelost (2 augustus 2026 — `detect_conversie()` herkent drie zinspatronen en vertaalt ze naar math.py's `.to(...)`-syntax: (A) "hoeveel X is Y Z", (B) "Y Z in X", (C) "zet/converteer/reken Y Z (om) naar X" — patroon C nieuw gebouwd deze sessie, patroon A/B bleken al verder af dan het oorspronkelijke idee-briefje suggereerde. Het `NL_EENHEDEN`-woordenboek (vertaalt Nederlandse eenheidswoorden naar math.py's interne korte codes) aangevuld met de eenheden die dezelfde sessie aan math.py's Fase 5 punt 14 zijn toegevoegd: `inch`/`duim`, `stone`/`steen`, `zeemijl`/`nmi`. Live getest: "zet 5 kg om naar pond" → `5kg.to(lb) = 11.02 lb`, "converteer 10 stone naar kg" → `63.50 kg`, "hoeveel inch is 30 cm" → `11.81 inch`, "1 zeemijl in km" → `1.852 km` — allemaal correct.) |
| 32 | `detect_math()` in `intent_router.py` had twee losse bugs die samen tot een hardnekkig probleem leidden: elke zin met een koppelteken (bv. "e-mail versturen", "21-jarige leeftijd") werd onterecht als math-intent herkend, ongeacht of er ergens sprake was van rekenkunde. Los daarvan gaf `math.py` zelf een reken-fout: "2-2" (bedoeld als 2 min 2) werd gelezen als wetenschappelijke notatie ("2^-2" = 0.25) i.p.v. gewone aftrekking (0). Bovendien had `detect_math()` als enige detect-functie in het hele bestand nog geen `dbg(...)`-regel per patroon, waardoor niet zichtbaar was in de terminal-log wélk specifiek patroon een bericht naar math stuurde. | intent_router.py, math.py | 🟡 Medium | Opgelost (2 augustus 2026 — drie losse fixes: (1) `intent_router.py`'s kale `-`-substring-check vervangen door een gerichte check die enkel matcht als er een cijfer BINNEN 3 tekens vóór ÉN na het streepje staat (dekt "5-3"/"x^2-4", negeert "e-mail"/"21-jarige"/"24-uurs"); (2) de eigenlijke, dieperliggende oorzaak bleek de `pi`/`e`-constanten-check te zijn — Python's `\b` (woordgrens) telt een koppelteken als woordgrens, dus de "e" vóór het streepje in "e-mail" werd gelezen als het losse woord "e" (de wiskundige constante); gefixt met een striktere eigen check `(?<![a-zA-Z0-9-])e(?![a-zA-Z0-9-])` die niet meer matcht als "e"/"pi" aan een koppelteken vastzit; (3) `math.py`'s wetenschappelijke-notatie-regel (kaal "getal-getal" → "getal^-getal") volledig verwijderd op Kevins verzoek — hij typt voortaan altijd expliciet "^" bij machten (dus "10^-4" i.p.v. kaal "10-4"), waardoor "2-2" nu correct als gewone aftrekking (0) gelezen wordt. Daarnaast: alle 9 `return True`-plekken in `detect_math()` kregen een eigen, herkenbaar `dbg(f"→ math (...)")`-label (zelfde patroon als `detect_chess`), zodat de terminal-log voortaan toont welk specifiek patroon matchte (operator, .to-conversie, kale eenheid, functienaam-keyword, constante pi/e, complex getal, enz.). Live bevestigd in Nova: "2-2" → "0", "10^-4" blijft "0.0001", "ik ga een e-mail versturen" wordt nu zelfs correct herkend als activiteit i.p.v. naar math of de fallback te gaan, en alle `[ROUTER] → math (...)`-labels verschijnen zoals verwacht in de log.) |
| 33 | `detect_math()` was tijdens het debuggen van het "e-mail"-probleem als enige detect-functie voorzien van `dbg(...)`-logging per patroon (zie #30) — bij die gelegenheid bleek dat 10 andere `detect_*`-functies in `intent_router.py` nog volledig zonder deze logging waren: `detect_preference_query`, `detect_definition`, `detect_conversie`, `detect_relation_check`, `detect_part_of_check`, `detect_subtypes_query`, `detect_identity_question`, `detect_self_architecture`, `detect_memory`, `detect_help`. Zonder deze logging was in de terminal niet zichtbaar welk specifiek patroon een bericht naar welke route stuurde, wat het debuggen van routerings-issues (zoals het "e-mail"-geval) onnodig lastig maakte. | intent_router.py | 🟢 Laag | Opgelost (2 augustus 2026 — alle 10 functies kregen een eigen, herkenbaar `dbg(f"→ ... (...)")`-label per specifiek patroon/tak, in dezelfde stijl als `detect_chess`/`detect_math` (i.p.v. één generieke regel per functie). Nu zichtbaar in de terminal-log welk exact patroon binnen elke detect-functie matchte, voor elke categorie in `intent_router.py`.) |
| 34 | `ConceptStore.save()` schreef `concepts.json` niet-atomisch weg: `open(self.concepts_file, "w")` leegt het bestand meteen bij het openen, nog vóór er iets nieuws geschreven is. Een crash of stroomuitval tijdens het schrijven (zelfs bij één simpele confidence-aanpassing) zou het HELE bestand corrupt kunnen maken — niet enkel de laatste wijziging verliezen. | semantic.py | 🟡 Medium | Opgelost (6 augustus 2026 — `save()` schrijft nu eerst naar een tijdelijk bestand (`concepts.json.tmp<pid>`, PID in de naam als extra veiligheid tegen gelijktijdige saves) in dezelfde map als `concepts.json` (vereist voor atomiciteit), met `flush()` + `fsync()` om ook fysiek naar schijf te schrijven, en wisselt dat pas om via `os.replace()` — een enkele OS-niveau operatie zonder tussentoestand. Bij een fout tijdens het schrijven wordt het tijdelijke bestand opgeruimd en de fout doorgegeven, zodat het oude, intacte bestand altijd blijft staan. Nieuw testscript `scripts/test_atomic_save.py`: draait volledig op een tijdelijke kopie van `concepts.json` (raakt het origineel nooit aan), test (1) dat een normale save geen achtergebleven `.tmp`-bestanden laat, en (2) een gecontroleerde crash-simulatie tijdens `json.dump()` — bevestigt dat het bestand nadien byte-voor-byte ongewijzigd en nog steeds geldige JSON is. Live gedraaid tegen Kevin's echte data (258 concepten): beide tests geslaagd, exact het scenario dat vroeger het hele bestand zou hebben stukgeschreven.) |
| 35 (was bug #30 in nova_state.md) | `print_nova_typewriter()` in `main.py` had geen bescherming tegen twee threads die tegelijk letter-voor-letter naar stdout schrijven. `on_chat_response()` is een rechtstreekse EventBus-subscriber die door ELKE thread getriggerd kan worden — de hoofdthread (na Kevin's eigen input) én de achtergrondthread (`session_watcher`/`emergence_engine`/`weather.py` via `achtergrond_loop()`). Bij overlap husselden de tekens zichtbaar door elkaar bij lange antwoorden — ontdekt tijdens het testen van `math_uitleg.py` (5 augustus 2026, lange uitlegteksten van 2600-2900 tekens maken het typewriter-effect lang genoeg om een overlappende achtergrondpublicatie waarschijnlijker te maken). | main.py | 🔴 Hoog | Opgelost (8 augustus 2026 — module-brede `_typewriter_lock = threading.Lock()` toegevoegd, de volledige inhoud van `print_nova_typewriter()` zit nu in een `with _typewriter_lock:`-blok; een tweede aanroep vanuit welke thread dan ook wacht nu netjes tot de eerste klaar is i.p.v. ertussendoor te printen. `wachten_op_input` blijft ongewijzigd — die vlag beschermt enkel het opnieuw tekenen van de "Jij: "-prompt NA het printen, niet het printen zelf. **Voor het eerst test-gedreven bevestigd i.p.v. enkel handmatig getest:** nieuw `tests/test_main_typewriter_lock.py` (3 tests) bewijst via een geblokkeerde-thread-opzet dat de functie de lock ook ECHT gebruikt (deterministisch, geen timing-gok) en dat twee gelijktijdige aanroepen niet meer door elkaar printen. Bijkomend, zelfde sessie: `tests/test_main_achtergrond_en_response.py` (9 tests) dekt ander, nog ongetest `main.py`-gedrag dat tijdens dit onderzoek aan het licht kwam — `on_chat_response()`'s instant/typewriter-pad en prompt-herstel, `achtergrond_loop()`'s foutafscherming per module (1 kapotte module mag de rest van de iteratie niet blokkeren) en de `aantal_loops % INTERVAL == 0`-gates. Alle 12 nieuwe tests zijn dubbel gevalideerd: eerst tegen kunstmatig kapotgemaakte code (bevestigd dat ze dan ook echt FALEN), daarna tegen de echte fix (bevestigd dat ze slagen) — voorkomt loze tests die toevallig altijd groen geven. Live bevestigd door Kevin op de Windows-machine: volledige testsuite `pytest tests/ -v` → **109 passed** (5.42s), inclusief deze 12 naast de bestaande 97.) |
| 36 (was bug #32 in nova_state.md) | `SenseEngine.add_sense()`'s deduplicatie-loop vergeleek enkel op `definition`-tekst, zonder te filteren op `status`. Een sense met `status == "rejected"` kwam daardoor STILZWIJGEND terug als `"confirmed"`/`"unverified"` zodra dezelfde definitie-tekst later opnieuw werd aangeboden — zowel via Kevin's eigen `teach`-commando (`source="user"`) als via een hernieuwde Wikipedia-match. Bevestigd via `test_tombstone.py` (8 aug 2026), beantwoordde de open vraag uit het voormalige punt 25 van "Volgende stappen". | semantic.py (`SenseEngine.add_sense()`), `TeachEngine.upgrade_unknown_sense()`/`teach()`, wikipedia_teacher.py (`_teach_word()`), `SemanticConceptsModule`, intent_router.py | 🟡 Midden | Opgelost (8 augustus 2026). **Ontwerpkeuze (Kevin, 8 aug):** nooit stilzwijgend heractiveren — bij `source="user"` moet Nova expliciet vragen "dit was eerder afgewezen, echt opnieuw bevestigen?"; bij elke andere bron (wikipedia/auto/auto_extract) enkel melden, nooit automatisch verwerken. **Kernfix:** `add_sense()` checkt de dedup-match nu eerst op `status == "rejected"` — bij een match wordt de sense niet aangepast, in plaats daarvan komt een herkenbaar `{"blocked": "rejected", "sense": ..., "attempted_source": ..., "attempted_confidence": ...}`-signaal terug. `upgrade_unknown_sense()` kreeg een `source`-parameter (was hardcoded `"user"`) zodat ook dat pad correct kan aangeven wie de bron is. **Structurele opruiming in wikipedia_teacher.py:** `_teach_word()`'s niet-`voeg_toe`-pad liep vroeger via `teach_engine.teach()` (altijd intern `source="user"`) gevolgd door een achteraf-correctie die `sense["source"]`/de audit-trail handmatig terugzette naar `"wikipedia"` — dat werkte, maar verborg het probleem dat add_sense()'s eigen dedup-check de aanroep op het moment zelf altijd als `source="user"` zag. Nu roept `_teach_word()` rechtstreeks `upgrade_unknown_sense()`/`add_sense()` aan met de echte bron `"wikipedia"`, geen achteraf-correctie meer nodig. **Nieuw mechanisme in `SemanticConceptsModule`:** eigen `pending_reactivation`-state (analoog aan `RelationFlowEngine.pending_relation`) + nieuwe `handle_reactivation_confirm()`-methode, ingehaakt in `intent_router.py` als eigen, vroege pending-stap (**-1F**, vóór de generieke ja/nee-confirm-check voor `pending_relation`) zodat een reactivatie-vraag nooit genegeerd wordt als er toevallig ook een gewone relatie-bevestiging openstaat. **Vervolgbug gevonden tijdens live testen (Kevin, 8 aug):** `_teach_word()`'s "bestaande Wikipedia-sense overschrijven"-tak werkte rechtstreeks op `concepts.json`, volledig buiten `add_sense()`/`upgrade_unknown_sense()` om — de nieuwe rejected-guard werd daar dus nooit bereikt. Live gereproduceerd (`wiki gitaar` → weerleggen → `wiki gitaar` opnieuw gaf stilzwijgend "Wikipedia-definitie van 'gitaar' bijgewerkt"). Apart gefixt: deze tak checkt nu eerst of de bestaande Wikipedia-sense `status == "rejected"` heeft, en geeft in dat geval dezelfde neutrale melding i.p.v. te overschrijven. **Getest:** eigen handmatig validatiescript (4 scenario's: user-heractivatie ja/nee, wikipedia-melding, normale dedup zonder regressie) + apart script voor de vervolgbug, beide dubbel gevalideerd (falen zonder de fix, slagen ermee). `test_tombstone.py`'s oude, bug-vastleggende test vervangen door twee tests die het nieuwe gedrag vastleggen (blocked-signaal voor zowel `user`- als niet-`user`-bronnen). Volledige testsuite: **46 tests groen** (`test_tombstone.py`/`test_reasoning.py`/`test_hard_delete_en_atomic_save.py`), geen regressies. Live bevestigd door Kevin in de draaiende Nova: `teach`-herhaling → expliciete ja/nee-vraag → correcte heractivatie/weigering; `wiki`-herhaling na weerlegging → neutrale melding, geen stille reactivatie. |
| 37 | In `intent_router.py`'s "andere/aanvullende betekenis opvragen"-detectie (bv. "zijn er nog andere betekenissen van X") werd `rest` eerst met `.strip()` ontdaan van een eventuele voorloop-spatie, maar de daaropvolgende koppel-check zocht nog op `" van "`/`" voor "` MÉT voorloop-spatie — die kon dus NOOIT matchen. Het genoemde woord werd daardoor genegeerd en de code viel altijd stil terug op `_laatste_definitie_woord`, een mogelijk verouderd woord van een eerdere, ongerelateerde vraag. Live ontdekt door Kevin (8 augustus 2026, tijdens het testen van bug #32/#36): "zijn er nog andere betekenissen van fysica" gaf het woord van een eerdere testzin terug ("betekent gitaar") i.p.v. "fysica". | intent_router.py (kernzin-matching in de "andere betekenissen"-detectie) | 🟢 Laag | Opgelost (8 augustus 2026 — de koppel-check zoekt nu op `"van "`/`"voor "` zonder voorloop-spatie, aansluitend op de al gestripte `rest`-string. Getest tegen 6 scenario's (het exacte live-scenario, het "voor "-alternatief, en meerdere fallback-gevallen zonder genoemd woord) — allemaal correct. Tegen-getest: de oude code reproduceert exact het live-bevestigde probleem (geeft `"betekent gitaar"` i.p.v. `"fysica"` terug).) |
| 38 | Sinds de oorspronkelijke bouw van Layer 7 (20-25 juli 2026) stonden `kennisdichtheid` (60 combinaties: 5×4×3) en `personality_drift` (36 combinaties: 4×3×3) qua sjabloonvariatie achter op `woordverband`/`tijdspatroon` (beide 75: 5×5×3). Kevin stelde deze vraag destijds al (25 juli), maar ze bleef onbeantwoord tot vandaag. | emergence_engine.py | 🟢 Laag | Opgelost (30 juli 2026 — 1 nieuwe `midden`-variant toegevoegd aan `_sjablonen_kennisdichtheid`; 1 nieuwe `opening` + 2 nieuwe `midden`-varianten toegevoegd aan `_sjablonen_drift`. Alle vier insight-types staan nu op 5×5×3=75 combinaties. Live getest met 5x het `emergence`-debugcommando: alle nieuwe varianten kwamen door, plaatshouders vulden correct in. **Bekend, bewust ongemoeid gelaten schoonheidsfoutje:** één nieuwe `personality_drift`-midden-variant ("...blijkt het meest bij te stellen zijn de laatste tijd...") klinkt grammaticaal iets krom. Bewust niet meteen los hersteld op Kevins uitdrukkelijk verzoek: een `midden`-fragment wordt via `.format()` gecombineerd met verschillende opening/afsluiting-varianten, dus een geïsoleerde "verbetering" zou in een andere combinatie net een nieuw probleem kunnen veroorzaken — vraagt een rustige, aparte blik i.p.v. een snelle ingreep.) |
| 39 | `detect_pos()` (`semantic.py`) en `lemmatize_nl()` (`word_associations_learner.py`) dekten geen enkele Nederlandse onregelmatige werkwoordsvorm (bv. "liep"/"ging"/"was" volgen geen enkel regelmatig patroon, dus vielen buiten de bestaande klinkerverdubbelingsregel/vervoeging-afkappingen). `TeachEngine.IRREGULAR_PLURALS` bestond al voor onregelmatige meervouden, maar met slechts 8 ingangen. Genoteerd als werkpunt 6 in `nova_state.md` sinds de fase-controle van 29 juli 2026, prioriteit later opgehoogd nadat Kevin bevestigde dit in de praktijk tegen te komen (woorden die "doorsluipen"). | semantic.py, word_associations_learner.py | 🟢 Laag | Opgelost (15 augustus 2026 — nieuwe `IRREGULAR_VERBS`-tabel (~85 ingangen, hoogfrequente basiswerkwoorden: zijn/hebben/gaan/staan/doen/zien/komen, de modale werkwoorden, en veelgebruikte sterke werkwoorden als lopen/geven/nemen/vinden/eten/drinken/zitten/liggen/denken/kopen/zoeken) toegevoegd aan ZOWEL `SenseEngine.detect_pos()` als `WordAssociationsLearner.lemmatize_nl()`, bewust los gedefinieerd in beide bestanden — geen nieuwe koppeling tussen Layer 1 en Layer 3 geïntroduceerd. In beide functies eerst gecheckt, vóór de bestaande reguliere regels, want onregelmatige vormen volgen per definitie geen patroon. `TeachEngine.IRREGULAR_PLURALS` uitgebreid van 8 naar 20 ingangen (steden/schepen/glazen/gaten/raden/leden/beenderen/kleren/goederen/koningen/vaten/genen) — bewust zonder overlap met de bestaande reguliere `-en`-regel (woorden als "boeken"/"wegen"/"dagen" horen er niet in, die dekt de bestaande regel al correct). Bewust GEEN poging tot volledige dekking van alle Nederlandse sterke werkwoorden/onregelmatige meervouden — uitbreidbaar zodra Kevin een gemist woord tegenkomt. **Bijvangst tijdens live-testen:** "gisteren" bleek als los, betekenisloos `noun`-concept (confidence 0.1) aangemaakt te worden via de fallback-route (`_auto_learn_from_sentence()`), want tijdsbijwoorden stonden nog niet in de bestaande `FUNCTIEWOORDEN`-stopwoordenlijst (`semantic.py`). Toegevoegd: gisteren/vandaag/morgen/eergisteren/overmorgen/straks/zojuist/onlangs/vroeger/later/nu/meteen/weldra/binnenkort. **Kanttekening:** "morgen" is dubbelzinnig (tijdsbijwoord vs. zelfstandig naamwoord "ochtend") — `detect_pos()` doet geen contextuele disambiguatie, dus "morgen" wordt nu altijd als functiewoord behandeld via de fallback-route; een EXPLICIETE "wat is morgen"-vraag blijft ongemoeid en kan nog steeds als naamwoord-concept aangeleerd worden. **Bewuste scope-afbakening, bevestigd via live testen:** deze hele fix beschermt tegen stilzwijgend aanmaken van betekenisloze concepten via de FALLBACK-route bij gewone zinnen — een EXPLICIETE "wat is X"-vraag (via `detect_definition()`/Wikipedia-fallback) gebruikt `detect_pos()`/`FUNCTIEWOORDEN` bewust niet, en blijft dus altijd proberen een écht antwoord te vinden, ook voor woorden als "gisteren" (bevestigd: "wat is gisteren" gaf correct een Wikipedia-definitie, `source: wikipedia`, `pos: null`) — geen probleem, want dat is gewenst gedrag bij een bewuste vraag. **Getest:** 302/302 pytest-tests blijven groen na de wijziging (`pytest tests/ -v`, geen regressies). Live bevestigd in Nova zelf: (1) "gisteren liep ik naar de winkel" → "liep" niet als los concept aangemaakt (bevestigd via directe inspectie van `concepts.json`); (2) "liep" lemmatiseert correct naar "lopen" in Layer 1 — twee losse zinnen met resp. "lopen" en "liep" erin kwamen samen onder dezelfde `associaties lopen`-lijst (`gister`/`winkel`/`hou`/`bos` allemaal aanwezig); (3) "steden" correct herkend als meervoud van het aangeleerde "stad" (`confidence=0.90`, layer4-route); (4) "gisteren ging ik naar de winkel" → geen los `gisteren`-concept via de fallback-route, terwijl de latere expliciete "wat is gisteren" wél correct een Wikipedia-concept aanmaakte.) |
| 40 | `detect_memory_query()` (punt 14 in `nova_state.md`, sinds 29 juli 2026 open) bleek tijdens een Layer 7-sessie al gebouwd en werkend te zijn — `intent_router.py` roept `_emit_topic("memory_query", bron="detect")` al aan. Ontbrak enkel nog: een label in `emergence_engine.py`'s `_topic_naam_labels`, volgens het vaste recept voor nieuwe `topic_detected:`-namen (zie `nova_state.md`, "Vast recept, vervolgstap op bovenstaande"). | emergence_engine.py, intent_router.py (punt 14 afgesloten) | 🟢 Laag | Opgelost (30 juli 2026 — `"memory_query": "vragen over mijn geheugen"` toegevoegd aan `_topic_naam_labels`. Vooraf grondig geverifieerd, niet aangenomen: de volledige keten `intent_router.py` → `memory.py` (`memory:interaction_added`) → `pattern_matcher.py`'s `detect_from()` (generieke `topic_detected:`-prefix-check) → `analyze_timing_pattern()` (whitelist-check geldt enkel voor `activity_started:*`) stap voor stap nagelopen in de echte broncode. Bevestigd: dit is GEEN nieuw insight-type — `memory_query` wordt automatisch meegenomen als extra kandidaat-onderwerp binnen het al bestaande `tijdspatroon`-insight, net als "schaken"/"weer"/"coderen". Een nieuw insight-type is enkel nodig bij een fundamenteel andere BEREKENING op de data (zoals `trending_topic`, zie #38-context) — een nieuwe naam die door een bestaande berekening opgepikt wordt, vereist enkel een label. Nog niet live bevestigd als daadwerkelijk gekozen `tijdspatroon`-kandidaat (nog niet aan de `MIN_OBSERVATIES_VOOR_ANOMALIE`-drempel van 10 op moment van testen) — enkel dat het label klaarstaat voor wanneer dat wel gebeurt.) |
| 41 | **Kanttekening bij #40 hierboven:** die entry documenteerde enkel de Layer 7-labelkoppeling, maar `detect_memory_query()` zelf — de natuurlijke-taalherkenning die punt 14 in eerste instantie beschreef ("wat heb ik je al gevraagd over X?") — bestond op dat moment nog NIET; enkel de kale, technische `"memory search <woord>"`/`"memory stats"`-commando's in `detect_memory()` waren er al (die al langer bestonden, los van punt 14). Punt 14 werd dus door #40 als afgesloten gemarkeerd terwijl de kernfunctionaliteit nog ontbrak. Twee losse gaten opgepakt in deze sessie (16 augustus 2026): (1) `search()`/`query()`/`get_stats()` in `memory.py` doorzochten enkel de recente `interactions`-tabel, niet `interactions_old` (events >90 dagen, ooit gearchiveerd door `archive_old_events()`) — stilzwijgend onvolledige resultaten zodra archivering ooit draait; (2) er was geen enkele natuurlijke-taal-toegang tot memory.py's Query API vanuit een gewoon gesprek. | memory.py, intent_router.py, chat.py | 🟡 Midden | Opgelost (16 augustus 2026). **Deel 1 — archief meenemen:** `search()`/`query()`/`get_stats()` uitgebreid met een `UNION ALL` over `interactions` + `interactions_old`, nieuwe optionele `include_archief`-parameter (default `True`) om terug te vallen op enkel de recente tabel. `get_stats()` geeft nu ook `totaal_events_recent`/`totaal_events_archief` apart terug. Zeer oude, gecomprimeerde `.jsonl.gz`-archieven (>1 jaar) bewust NIET meegenomen — vereist bestand-decompressie per aanvraag i.p.v. een SQL-query, apart, later werkpunt (zie nova_state.md). `detect_memory()`'s `"memory stats"`-antwoord toont de archief-uitsplitsing nu ook in het chat-vriendelijke sjabloon, maar ENKEL als `totaal_events_archief > 0` (geen kale "0"-regel bij de meeste installaties, die nog geen archivering hebben meegemaakt). **Deel 2 — natuurlijke taal:** nieuwe `detect_memory_query()` in `intent_router.py`, los van de bestaande `detect_memory()` (die de kale commando's behoudt), apart aangeroepen in `route()` (zelfde patroon als `detect_parts_with_property()`) met een eigen `_emit_topic("memory_query", bron="detect")`. Twee paden: (a) MET woord ("wat heb ik je al gevraagd over python?", "hebben we het al gehad over X?") → `memory.search(keyword)`, resultaten gefilterd op `event_type == "raw_user_message"` — voorkomt dat `chat_response`-ruis (bv. het help-menu, dat toevallig een gezocht woord bevat) als "gesprek" meetelt, live geconstateerd tijdens het testen van het bestaande `"memory search koffie"`-commando vóór deze fix; (b) ZONDER woord, algemeen ("wat komt vaak terug in onze gesprekken", "waar praten we vaak over") → hergebruikt `word_associations_learner.get_trending()`, exact dezelfde Layer 1-databron als `detect_trending_query()`/`on_trending_query()` — bewust geen nieuwe implementatie, enkel een andere triggerzin naar dezelfde databron. Nieuwe `on_memory_query()`-handler in `chat.py`, gepubliceerd naar `layer4_response` (niet `chat_response`) zodat het antwoord door de tone-pipeline gaat, net als bridge/trending. **Getest:** 30 nieuwe pytest-tests (`test_memory_query.py`: 11 regex-patroon-tests inclusief negatieve gevallen tegen bridge/definitie/trending-zinnen, 6 tests voor het keyword-pad incl. de ruis-filter-regressietest, 5 tests voor het algemene pad, plus foutafhandeling/module-ontbreekt-gevallen) + 10 nieuwe tests (`test_memory_archief_search.py`) voor de archief-uitbreiding — volledige suite (342 tests) groen, geen regressies. Live bevestigd in de draaiende Nova: "wat heb ik je al gevraagd over python?" → correcte telling van eigen berichten; "waar praten we vaak over" → sterkste trending-woord via Layer 1; "wat is python" bleef ongewijzigd als normale definitievraag werken (geen overlap met de nieuwe patronen). **Bijvangst, bewust NIET binnen deze sessie opgelost:** `get_trending()`'s resultaten bevatten soms losse fragmenten/commandowoorden i.p.v. echte gespreksonderwerpen (bv. "morg"/"weet"/"teach" naast "weer") — bestaande eigenschap van Layer 1's tokenisatie, viel hier extra op omdat `on_memory_query()` deze data nu zichtbaar maakt voor Kevin. Geen bug van deze sessie (`detect_trending_query()` gebruikte dezelfde brondata al langer); apart genoteerd in `nova_state.md`'s "Volgende stappen" i.p.v. hier meegenomen, want dit hoort bij Layer 1's tokenisatie/stopwoorden-logica, een ander stuk van de codebase. |
| 42 | Punt 15 (`nova_state.md`): Layer 7's `reflect()` reageerde enkel via de periodieke `EMERGENCE_CHECK_INTERVAL_MINUTEN`-klok (10 min), volledig los van het actuele gespreksonderwerp — als Kevin NU over een specifiek, sterk terugkerend onderwerp praatte, reageerde Nova daar niet direct op, enkel toevallig als de klok net op dat moment met exact dat onderwerp als sterkste bevinding afliep. | emergence_engine.py, module_loader.py, debug_commands.py, debug.py | 🟢 Laag | Opgelost (16 augustus 2026). **Kernwijziging:** `emergence_engine.py` abonneert zich sindsdien in `__init__` op `"*"` (zelfde bewezen patroon als `memory.py`'s `on_event`) en filtert zelf op `topic_detected:`-voorvoegsel via nieuwe `_on_elk_event()` — bewust GEEN aanname over prefix-wildcards zoals `topic_detected:*`, de EventBus-implementatie zelf was niet bekend. Nieuwe `_check_topic_sterkte(topic_naam)`: gerichte tegenhanger van `analyze_timing_pattern()`, checkt Layer 2 voor PRECIES 1 onderwerp i.p.v. de sterkste kandidaat over alle event_types. Bewust een APARTE, kleine methode i.p.v. `analyze_timing_pattern()` zelf een parameter geven (Kevin's keuze) — die functie wordt ook door de bestaande periodieke klok gebruikt, een aparte methode raakt dat bewezen pad niet aan (kleine, bewuste duplicatie van de kandidaat-logica i.p.v. het risico op een tweede, mogelijk kwetsbaar aanroeppad door een kritieke bestaande functie). Gebruikt dezelfde drie gates als `reflect()`: confidence (`LAYER4_DREMPELS`/`_haalt_layer4_drempel()`), timing (`_mag_nu_spreken()`), en een NIEUWE derde gate: cooldown. **Cooldown-ontwerp (Kevin's 2 keuzes, 16 augustus 2026):** (1) losser dan `topic_suggestions.py`'s "niet binnen hetzelfde kalenderuur" — nieuwe `EMERGENCE_TOPIC_COOLDOWN_MINUTEN = 15`, per-topic-sleutel (niet globaal) via nieuwe `_cooldown_sleutel()`, zodat 3-4 verschillende onderwerpen binnen 1 gesprek elkaar niet blokkeren, maar hetzelfde onderwerp wel even stil blijft; (2) GEDEELD tussen dit nieuwe gerichte pad EN de bestaande periodieke klok (`reflect()` zelf kreeg de cooldown-check ook, vlak vóór zijn bestaande `layer4_response`-publish) — voorkomt dat Kevin binnen korte tijd 2x hetzelfde hoort, ongeacht welk pad het eerst zei. Nieuw state-bestand `data/emergence_topic_cooldown_state.json`, zelfde laad/opslaan-patroon als `topic_suggestions.py`'s `_laatst_voorgesteld`. **Gevonden en opgelost tijdens live testen: `module_loader.py`-bug, niet veroorzaakt door punt 15 zelf maar er wel door blootgelegd.** `emergence_engine.py` stond niet op de generieke dynamische-scan-uitsluitingslijst (in tegenstelling tot `topic_suggestions`, die daar destijds wél bewust aan toegevoegd is, zie code-comment). De generieke scan riep daardoor al langer `init_module(event_bus, sem)` aan vóór de latere, correcte `init_module(event_bus, layers=emergence_layers)`-aanroep (stap 3E) — positioneel matchte `sem` toevallig op de `layers`-parameter, dus een EERSTE, KAPOTTE `EmergenceEngine`-instantie ontstond met `self.layers` = het `SemanticConceptsModule`-object i.p.v. een dict. Dit bleef tot nu onschadelijk (die instantie subscribete nergens op, werd gewoon overschreven in `loaded_modules`), maar sinds deze sessie's nieuwe `event_bus.subscribe("*", ...)` in `__init__` abonneerde OOK die kapotte eerste instantie zich, en crashte bij het allereerste `topic_detected:`-event (`AttributeError: 'SemanticConceptsModule' object has no attribute 'get'`, live gezien bij een simpele "hey"-groet). Twee fixes toegepast: (a) `module_loader.py` — `emergence_engine` toegevoegd aan de uitsluitingslijst naast `topic_suggestions` (root-cause-fix, geen dubbele instantie meer); (b) `emergence_engine.py`'s `__init__` — `isinstance(self.layers, dict)`-check vóór de subscribe (extra, goedkoop vangnet voor de toekomst). **Nieuwe debug-commando's** (`debug_commands.py`/`debug.py`): `emergence topic <naam>` (puur informatief, toont `_check_topic_sterkte()`-resultaat + per-gate-status, wijzigt niets — analoog aan `topic_suggestions.py`'s `status_nu()`) en `emergence topic <naam> forceer` (roept `_on_elk_event()` echt aan, publiceert bij succes en wijzigt de cooldown-state — analoog aan `topic suggesties forceer`). **Getest:** 21 nieuwe pytest-tests (`test_emergence_topic_reactief.py`) — `_check_topic_sterkte()` (5, incl. randgevallen: geen pattern_matcher, onbekend topic, te weinig observaties, geen most_common_hour), cooldown-mechaniek (6, incl. het kernpunt "ander topic blokkeert niet" en "verlopen cooldown werkt weer"), het volledige `_on_elk_event()`-pad end-to-end (8, incl. fail-open zonder `context_manager` en geen crash zonder `pattern_matcher`), en de kruistest dat `reflect()` en `_on_elk_event()` dezelfde cooldown-state delen (2) — volledige suite (363 tests) groen, geen regressies. **Live bevestigd:** na de `module_loader.py`-fix crasht Nova niet meer bij opstart/eerste bericht; `emergence topic memory_query` toont correct "te weinig observaties" (total=6, drempel=10); `emergence topic chess` toont correct een gevonden insight (confidence 0.35, uur 19) dat terecht wordt geblokkeerd door zowel de confidence-gate (0.35 << 0.85-drempel) als de timing-gate (niet het gebruikelijke moment) — bevestigt dat de gates actief en correct blokkeren. Een daadwerkelijk zichtbare `layer4_response` via dit pad vereist het toevallig samenvallen van hoge confidence + geschikt moment — bewust een zeldzaam, streng moment per ontwerp, niet apart geforceerd buiten de gates om. |
| 43 | Dubbele "✅ Identity blueprint succesvol geladen en gevalideerd."-print bij elke opstart (live opgemerkt in de boot-log). Bleek bij onderzoek geen cosmetisch toeval: `load_identity_blueprint()` (`identity/blueprint/loader.py`) werd onafhankelijk van elkaar 2x aangeroepen -- eenmaal door `self_query.py` op MODULE-niveau (draait automatisch zodra `chat.py` het importeert), en eenmaal door `PersonalityEngine.__init__()` (`identity/personality/personality_engine.py`, aangemaakt in `response_pipeline.py`). Beide aanroepen op zich terecht en gedocumenteerd, maar niemand had gemerkt dat ze dezelfde bron dubbel inlazen -- `identity.json` werd dus 2x van schijf gelezen/gevalideerd per opstart, en `self_query.py`/`PersonalityEngine` hielden elk hun EIGEN, aparte in-memory kopie bij i.p.v. gegarandeerd dezelfde data te zien. | identity/blueprint/loader.py | 🟢 Laag | Opgelost (16 augustus 2026). Module-niveau cache (`_cached_blueprint`) toegevoegd aan `load_identity_blueprint()` zelf -- de eerste aanroep laadt/valideert/print zoals voorheen, elke latere aanroep (ongeacht vanuit welke module) krijgt dezelfde, al-geladen dict terug. Bewust op DIT niveau opgelost i.p.v. bij de aanroepers (`self_query.py`/`personality_engine.py` blijven ongewijzigd) -- de functie zelf idempotent maken is de kleinste, veiligste ingreep, en toekomstige nieuwe aanroepers van `load_identity_blueprint()` profiteren automatisch mee zonder dat ze dit zelf hoeven te weten. Kanttekening: na deze fix wijzen beide aanroepers naar HETZELFDE dictionary-object, niet enkel dezelfde inhoud -- geen risico zolang de blueprint read-only blijft (zoals nu het geval is bij beide aanroepers), maar relevant om te weten mocht er ooit code bijkomen die de blueprint zou willen aanpassen. Live bevestigd: enkel nog 1x de "✅ Identity blueprint..."-print bij opstart, Nova functioneert verder ongewijzigd.) |
| 44 | **Geen bug — mijlpaal:** Nova draaide tot nu toe uitsluitend op Kevin's Windows-laptop. Eerste succesvolle overzetting naar de Unraid-server ("battleserver"), in een Docker-container, afgerond op 5 september 2026. | Dockerfile (nieuw), chess_engine.py, activity_detector.py | — | Afgerond (5 september 2026). **Voorbereiding:** volledige `NOVA_AI`-map (code + `data/`) gekopieerd naar een nieuwe Unraid-share (`nova_ai`, op cache, mover-actie "Niet gebruikt") via SMB, met `venv/`, `__pycache__/`, `.git/` en `.github/` bewust uitgesloten. VS Code Remote-SSH opgezet voor rechtstreeks werken op de server (wachtwoord-authenticatie bleek onbetrouwbaar binnen VS Code's geïntegreerde terminal — keer op keer "Permission denied" ondanks een correct wachtwoord dat in een losse PowerShell-sessie wel werkte; opgelost door over te schakelen op SSH-key-authenticatie met een nieuw, wachtwoordzin-loos `ed25519`-sleutelpaar). **Twee code-aanpassingen vooraf nodig:** (1) `chess_engine.py` had vier hardcoded Windows-paden (`C:\Nova_AI\...`) i.p.v. de al bestaande `modules/paths.py`-helper (`get_project_root()`) te gebruiken — omgezet naar `PROJECT_ROOT`-relatieve paden voor `save_path`/`settings_path`/`stats_path`, en het Stockfish-pad specifiek naar `os.getenv("STOCKFISH_PATH", "stockfish")` (configureerbaar per platform i.p.v. hardcoded, met "stockfish" als Linux-PATH-fallback). Bevestigd via `grep -rn` op het hele project dat dit de ENIGE actieve code was met een hardcoded absoluut Windows-pad — alle overige treffers bleken commentaar/docstrings zonder functionele invloed. (2) `activity_detector.py`'s `pygetwindow`-import ving enkel `ImportError` op, niet de `NotImplementedError` die `pygetwindow` zelf actief gooit bij het importeren op een niet-Windows-platform — crashte daardoor de volledige `module_loader.py`-boot-sequentie op Linux. Uitgebreid naar `except (ImportError, NotImplementedError)`. `focus_detector.py` bleek al correct (`platform.system() == "Windows"`-check, geen top-level crash-risico) en hoefde niet aangepast. **Bewuste, tijdelijke scope-beperking (Kevin's keuze):** activity-/focus-detectie (`pygetwindow`, Windows-`ctypes`/`GetLastInputInfo`) blijven functioneel uitgeschakeld op de server-versie totdat een aparte Windows-companion-client gebouwd is (`client_server_control_roadmap.md`) die deze twee Windows-gebonden signalen over het netwerk kan doorsturen — dit is geen "ander package zoeken"-probleem, de onderliggende functionaliteit (weten welk venster op Kevin's EIGEN scherm actief is) is inherent niet uitvoerbaar vanuit een proces dat op de server draait. **Dockerfile (nieuw bestand):** `python:3.11.9-slim`-basis (zelfde versie als Kevin's Windows-omgeving), Stockfish + `build-essential` via `apt-get`, dependencies via `requirements.txt`, GEEN eigen code/data in het image — die komen via een volume-mount (`/mnt/user/nova_ai/nova_ai` → `/app`), zodat het image nooit herbouwd hoeft te worden bij een gewone codewijziging. Container aangemaakt via de Unraid-webUI (Advanced View): `--tty --interactive` als Extra Parameters (nodig omdat `main.py` interactieve stdin verwacht), Autostart aangezet. **Tegengekomen, niet-triviale opstartproblemen:** Unraid probeerde het lokaal gebouwde image aanvankelijk van Docker Hub te pullen (`pull access denied`) — bleek het image zelf niet permanent lokaal bewaard te zijn na de eerste `docker build`; opgelost door simpelweg opnieuw te bouwen vlak vóór het aanmaken van de container. Extra Parameters-vlag `--stdin_open` (underscore) gaf `unknown flag`, Docker verwacht `--stdin-open` (koppelteken) of voluit `--interactive`. **Resultaat, live bevestigd:** volledige boot-sequentie (alle 39 modules `[ OK ]`) succesvol in de container; groet, tijdvraag en weer-vraag (dus ook uitgaand internetverkeer vanuit de container, OpenWeatherMap-API) correct beantwoord; schaakbord tonen (`chess_engine.py`'s aangepaste paden) werkt. **Verbindingsmethode voor dagelijks gebruik vastgelegd:** `docker attach nova-ai` vanuit een Remote-SSH-terminal in VS Code verbindt met de al-lopende, continue Nova-sessie; loskoppelen zonder te stoppen via `Ctrl+P` gevolgd door `Ctrl+Q` (bleek niet altijd betrouwbaar binnen VS Code's terminal — het terminalpaneel gewoon sluiten is een veilig alternatief, de container blijft ongeacht draaien). **Twee nieuwe bugs ontdekt tijdens deze eerste live-test** (zie bug #33 en #34 in `nova_state.md`, geen van beide veroorzaakt door de migratie zelf — de migratie legde ze enkel bloot): een referentie-resolutie-fout bij een op zichzelf staande, herhaalde weer-vraag, en Stockfish dat ondanks de correcte `apt-get`-installatie toch niet gevonden wordt in de container (`STOCKFISH_PATH`-fallback vermoedelijk onvoldoende, nog te onderzoeken). **Nog open, bewust niet binnen deze sessie aangepakt:** Restart Policy nog niet ingesteld op "Unless Stopped" (Autostart alleen dekt herstart bij Unraid-opstart, niet bij een proces-crash tussendoor) — een crash tijdens deze sessie (`Exited (130)`, per ongeluk veroorzaakt door een `Ctrl+C` die per abuis doorkwam via een vastzittende `docker attach`-poging) bevestigde dat de container hierdoor niet vanzelf herstart.) |
| 45 | Sinds de laatste Layer 7-controle (30 juli 2026, changelog #26/#38/#40) waren er meerdere nieuwe modules bijgebouwd (Wikipedia-teacher, calendar/holiday, app-besturing, `compare_concepts`, `related_to_check`) zonder dat het vaste "whitelist/label overwegen bij nieuw `_emit_topic()`"-recept telkens gevolgd was. Volledige her-inventarisatie via `patterns_layer2.json` (zelfde methode als 30 juli) bracht drie gaten aan het licht: `parts_with_property` ongelabeld, 12 generieke `topic_detected:`-namen zonder label, en `activity_started:een e-mail versturen` (nieuw sinds bug #32) niet gelabeld/whitelisted. Daarnaast: Kevin paste zelf `detect_open_app()`/`detect_close_app()` aan naar per-app-tellingen (`open_app_<naam>`/`close_app_<naam>`, dynamische namen net als `definitie_<woord>`), wat zonder ingrijpen een lelijke kale technische naam in een tijdspatroon-zin zou tonen zodra een app vaak genoeg geopend wordt. | emergence_engine.py | 🟢 Laag | Opgelost (19 september 2026 — (1) `"parts_with_property": "onderdelen met een bepaalde eigenschap"` toegevoegd aan `_topic_naam_labels`; (2) 12 generieke topics gelabeld op Kevins expliciete keuze om ze allemaal in één keer te doen: `calendar`→"je kalender", `close_app`→"een programma sluiten", `compare_concepts`→"concepten vergelijken", `conversie`→"eenheden omrekenen", `holiday`→"feestdagen", `on_this_day`→"wat er vandaag ooit gebeurde", `open_app`→"een programma openen", `parts`→"onderdeel-vragen", `related_to_check`→"of concepten verwant zijn", `trending_query`→"wat recent populair is", `uitleg`→"uitleg vragen", `vakantie`→"vakantie"; (3) `activity_started:een e-mail versturen` toegevoegd aan zowel `_activity_naam_labels` als `INSIGHT_WAARDIGE_ACTIVITEITEN` (Kevin koos expliciet WEL toevoegen, in tegenstelling tot het eerder bewust uitgesloten `naar de tandarts`); (4) nieuwe generieke prefix-tak in `_onderwerp_label()`, vóór de `_topic_naam_labels`-opzoeking: `open_app_<naam>` → `"<naam> openen"`, `close_app_<naam>` → `"<naam> sluiten"` — werkt automatisch voor elke huidige/toekomstige app, geen onderhoud nodig, bewust NIET in de `INSIGHT_WAARDIGE_ACTIVITEITEN`-whitelist (die geldt alleen voor `activity_started:*`; Kevin wilde hier expliciet GEEN per-app-controle, elke app mag automatisch meedingen als tijdspatroon-kandidaat, zelfde als andere `topic_detected:*`-namen). **Opvallende bijvangst tijdens de inventarisatie, apart genoteerd in `nova_state.md`'s "Volgende stappen":** `activity_started:unknown_gedetecteerd` was gegroeid van 67 (30 juli) naar 44.450 observaties, een orde van grootte groter dan alle andere activity-tellingen samen — whitelist beschermt hier nog steeds correct, maar wijst op iets structureels in `activity_detector.py`'s `ACTIVITEIT_MAPPING` dat continu geen match vindt. Geen Layer 7-bug, apart, nog te onderzoeken datakwaliteitspunt.) |

**Let op — nog open, NIET verplaatst (staan nog in `nova_state.md`):** #8 (Wikipedia-voorbeeldzin-extractie, plus de fysica-observatie)

---

## ✅ self_architecture.py — nieuwe zelfkennis-laag: HOE Nova werkt (23 juli 2026)

Kevin wilde dat Nova, naast vragen over wie ze is (`self_query.py`, al bestaand), ook kan uitleggen hoe ze technisch werkt — geheugen, denkproces/EventBus, leren, privacy, architectuur. Bewust een NIEUW, apart bestand i.p.v. een uitbreiding van `self_query.py`: dat laatste is opgebouwd rond `identity.json` (persoonlijkheid/gevoel) en er bestaat geen zinnig "veld" voor bijvoorbeeld "hoe werkt Layer 2".

**Gebouwd:**

- `identity/self_architecture.py` (nieuw) — vaste uitlegteksten in een Python-dictionary (`_UITLEG`), geen apart JSON-bestand nodig (statische documentatietekst die nooit runtime verandert). Zelfde `_kies()`-variatiepatroon als `self_query.py`. Topics: `geheugen`, `denken`, `leren`, `privacy`, `architectuur_algemeen`, `persoonlijkheid_brug` (kort antwoord + verwijzing naar self_query.py bij een vraag die eigenlijk over karakter/gevoel gaat).
- `intent_router.py`: nieuwe `detect_self_architecture()`-methode, met een eigen patronen-dictionary per topic. In `route()` bewust VÓÓR `detect_identity_question` gecontroleerd, zodat een zin als "hoe werk je" niet per ongeluk als identiteitsvraag opgepikt wordt.
- `chat.py`: nieuwe `on_self_architecture_question()`-handler, subscribet op `intent_self_architecture`, roept `self_architecture.get_uitleg(topic)` aan en publiceert het resultaat.

**Belangrijke architectuurkeuze — anders dan self_query.py:** Kevin wilde expliciet dat Nova's identiteit/karakter ook hier doorschemert. Daarom publiceert deze route bewust via `layer4_response` (de tone-pipeline: `response_pipeline.py` → `chat_response_engine.py` → `expression_injector.py`), niet rechtstreeks via `chat_response` zoals `self_query.py` dat doet. Gevolg: architectuur-antwoorden krijgen automatisch Nova's stemming/expressie mee (emoji's, gestures, uitroeptekens), net als weer/tijd/definities.

**Live getest (23 juli 2026), alle vier bevestigd correct:**

- "hoe onthoud je dingen" → topic `geheugen`, via tone-pipeline (`*kleine glimlach*`)
- "wat is een eventbus" → topic `denken`
- "ben je lokaal" → topic `privacy`
- "hoe ben je opgebouwd" → topic `architectuur_algemeen`

100% symbolisch, geen ML/LLM: Kevin kent Nova's architectuur al, deze module herhaalt die kennis enkel in spreektaal op het juiste moment — geen generatie, geen verzonnen uitleg.

---

## ✅ Verwijderpad, Trust State & Contradiction Checker (punten 1, 2, 3 — 6 augustus 2026)

Drie samenhangende, extern geïdentificeerde structurele gaten in `concepts.json`/`semantic.py` (voorheen "Volgende stappen"-punten 5, 6, 7 in `nova_state.md`) in één sessie afgehandeld. Bewust in deze volgorde gebouwd: trust state eerst, omdat het de bouwsteen is die de andere twee pas echt bruikbaar maakt.

**Trust state:** elke sense en relatie in `concepts.json` kreeg een `status`-veld (`confirmed`/`unverified`/`rejected`), afgeleid uit het bestaande `source`-veld (`user` → confirmed, alles anders → unverified). Zes zoek/vervang-blokken in `semantic.py` (`SenseEngine.add_sense()`, `upgrade_unknown_sense()`, `RelationEngine.add_relation()`, `TeachEngine._auto_extract_is_a()`). Bewust NIET het bestaande `definition == "unknown"`-sentinel-patroon vervangen — `status` is een orthogonaal veld ernaast, geen dubbele bron van waarheid.

Eenmalig migratiescript `scripts/migrate_trust_state.py` gebouwd (dry-run als standaard, timestamped backup vóór schrijven, validatie na schrijven door opnieuw in te lezen en aantallen te vergelijken, idempotent) en gedraaid op Kevin's bestaande 248 concepten: 264 senses (187 confirmed, 77 unverified) en 265 relaties (249 confirmed, 16 unverified) kregen met terugwerkende kracht een status. Live bevestigd door Kevin: geen enkel ander veld gewijzigd, enkel `status` toegevoegd.

**Bijgevangen bug tijdens het testen (zie ook bug #30 in de tabel hierboven):** een live test met "wat is een narwal" toonde dat `wikipedia_teacher.py`'s `_teach_word()` de sense-`source` wel achteraf corrigeerde naar `"wikipedia"`, maar niet de bijbehorende `status` (bleef `"confirmed"`) — en ook niet `metadata.sources`/de audit_log-entry (bleven `"user"`). Gefixt op drie plekken in `wikipedia_teacher.py`, live herbevestigd: alle vier velden staan nu consistent op `wikipedia`/`unverified`.

**Verwijderpad:** twee niveaus. Niveau 1 — tombstone (`reject_sense()`/`reject_relation()`/`reject_concept()`, nieuw in `SenseEngine`/`RelationEngine`): zet `status = "rejected"` + audit-entry met reden/tijdstip, blijft zichtbaar in `concepts.json`. Niveau 2 — hard delete (`hard_delete_sense()`/`hard_delete_relation()`/`hard_delete_concept()`): verwijdert fysiek, met een guard die enkel toestaat als het object al `rejected` is (voorkomt verwijderen zonder eerst een tombstone/audit-spoor).

Reasoning-laag aangepast om `status == "rejected"` overal te negeren, terwijl `get_senses()`/`export_concept()` bewust alles blijven tonen (transparantie): kernfix in `RelationEngine.get_relations()` (waar bijna alle andere queries doorheen gaan — `is_a()`, `is_a_chained()`, `part_of_chained()`, `causes_chained()`, `find_contradictions()`, `part_of()`, alle `get_synonyms/antonyms/...()`-varianten profiteren hier automatisch van), plus losse fixes in `get_all_relations()`, `get_best_definition()`, `detect_sense()`.

Zes nieuwe chat-commando's in `intent_router.py`'s nieuwe `handle_weerleg()` — bewust het werkwoord "weerleg" i.p.v. "vergeet" (dat laatste is al bezet door `kevin_profile.py`'s voorkeuren-commando's, een compleet ander systeem):µ

- `weerleg: <woord> <relatie_type> <target>`
- `weerleg betekenis: <woord> <nummer>`
- `weerleg concept: <woord>`
- `verwijder definitief: <woord> <relatie_type> <target>`
- `verwijder definitief betekenis: <woord> <nummer>`
- `verwijder definitief concept: <woord>`

`<nummer>` verwijst naar de positie in `get_senses()` (1-indexed), zelfde volgorde als `concept_overview.py` al toont. Gedocumenteerd in `algemeen.py`/`help`.

Live getest, inclusief het scenario dat het oorspronkelijke probleem beschreef: `part_of_chained("snaar", "orkest")` (via `gitaar part_of orkest`) gaf `True` vóór het weerleggen van die tussenschakel, en correct `False` erna — een afgewezen fout wordt niet langer voor altijd meegenomen in redeneringen. Volledige cyclus ook live in Nova zelf bevestigd: `weerleg concept: verzonnen` → `verwijder definitief concept: verzonnen`.

**Contradiction Checker:** nieuwe module `contradiction_checker.py` (`modules/knowledge/`) geeft `find_contradictions()` een aanroeper. `check_contradictions()` draait periodiek vanuit `main.py`'s `achtergrond_loop()` (`CONTRADICTION_CHECK_INTERVAL_MINUTEN = 15`, zelfde patroon als `emergence_engine`/`weather.py`), loopt over de volledige kennisgraaf, verzamelt nieuwe conflicten en vat ze samen in één `layer4_response`-bericht met concrete `weerleg:`-suggesties. Eigen spam-preventie via `data/contradiction_state.json` (stabiele woord+conflict-sleutel, ongeacht volgorde) — een al-gemeld conflict verschijnt niet elke cyclus opnieuw, een opgelost conflict wordt automatisch weer vrijgegeven zodat een nieuw, ander conflict op hetzelfde woord later weer als nieuw telt.

Nieuw debug-commando `contradicties` (`debug_commands.py`, gedocumenteerd in `debug.py`) forceert de check nu meteen en toont ALLE conflicten inclusief al-gemelde (met een "al eerder gemeld"/"nog niet gemeld"-label) via de nieuwe `alle_contradicties_nu()`, zonder de spam-preventie-state te wijzigen — puur voor handmatig testen.

Live getest, volledige cyclus in Nova zelf, door Kevin bevestigd: `hond is een meubel` (confirm-flow) → `contradicties` toont het conflict → `weerleg: hond is_a meubel` → `contradicties` toont "geen tegenstrijdigheden" meer. Ook los bevestigd: twee gelijktijdige conflicten op verschillende woorden worden samengevat in één bericht i.p.v. twee losse meldingen.

**Bewust niet meegenomen in deze sessie:** `add_relation()`'s hardgecodeerde `confidence: 1.0`/`source: "user"` (voorheen apart genoteerd als punt 9) blijft ongewijzigd — er is momenteel geen aanroeper die een andere source doorgeeft, en de trust-state-regel staat er al klaar voor mocht dat ooit veranderen.

**Losse, kleinere fix dezelfde dag: `ConceptStore.save()` atomisch maken (zie bug #34 in de tabel hierboven).** Dit stond los van punten 1/2/3 als apart werkpunt (was punt 8) — geen nieuw ontwerp nodig, enkel de bestaande `save()`-methode omgebouwd naar schrijven-naar-tijdelijk-bestand + atomische `os.replace()`. Kevin testte dit zelf live met een apart, op zichzelf staand testscript (`scripts/test_atomic_save.py`, draait op een tijdelijke kopie van `concepts.json`, nooit het origineel) dat een crash simuleert tijdens het schrijven — bevestigd tegen zijn echte data (258 concepten): het bestand blijft na een gesimuleerde crash byte-voor-byte intact en geldige JSON, waar het voorheen volledig stuk zou zijn geschreven.

---

## ✅ Afgeronde werkpunten (voorheen "Volgende stappen")

**Semantic Fase 8 — Causal Reasoning (11 oktober 2026).** Gebouwd in drie onderdelen, elk eerst met pytest groen en daarna live bevestigd. Zie `nova_state.md`, sectie "Reasoning Engine — Fase 8", voor de werking en ontwerpkeuzes.

**Bouwverslag:**
- **8.1:** `get_all_effects()`/`get_all_causes()` (BFS, `MAX_DEPTH_CAUSAL = 4`), doorverwijzingen in `SemanticConceptsModule`, intents "wat zijn de gevolgen van X" en "wat veroorzaakt X", handlers `on_effects()`/`on_causes()` in `chat.py`. 38 tests. Live: regen → modder → uitglijden geleerd; "wat veroorzaakt uitglijden" gaf "modder (verder weg: regen)", "wat zijn de gevolgen van regen" gaf "modder (verder weg: uitglijden)".
- **8.2:** `detect_causes_check()` als vroege stap 2F, `explain_causes()` herbouwd, " leidt tot " in de parser, Nederlandse bevestigingszinnen. 49 tests. Live: alle 4 zinsvormen, "waarom niet" met alternatief, geen klokantwoord bij "leidt regen tot tijd", leerzin met "nee" liet alles ongewijzigd.
- **8.3:** "Waarschijnlijk wel" bij ketens (punt 33); 7 nieuwe tests en 3 aangepaste verwachtingen. Live bevestigd.

**Ontdekt tijdens de bespreking, bewust als gedragswijziging opgenomen:** `on_causes()` gebruikte `get_causes(word)`, wat de GEVOLGEN van een woord teruggeeft, terwijl "wat veroorzaakt X" naar de OORZAKEN vraagt. Het antwoord stond dus in de verkeerde richting. Wie de oude uitkomst wilde zien, typt nu "wat zijn de gevolgen van X".

**Bewust niet gebouwd:** cirkeldetectie voor `causes` (een causale kringloop is niet logisch onmogelijk; vastgelegd met een test) en een zekerheidsberekening over de keten (vrijwel alle confidences staan nu op 1.0).

**Bijvangst:** `RelationFlowEngine._ask_confirm()` kende `causes`, `has_part` en `used_for` niet en toonde het Engelse relatietype ("'regen' causes 'modder'"); opgelost met `_REL_TEKSTEN`.

**`behavior_modifiers.py`-koppeling — documentatie-correctie (18 juli 2026, geen nieuwe code-wijziging).** Werkpunt 6 in de "Volgende stappen"-lijst beweerde dat `BehaviorModifiers` (`apply_energy_modulation()`, `apply_impulsivity()`, `apply_dramatic_flair()`) nog steeds ongebruikt was. Bij nazicht van de echte code (18 juli 2026) bleek dit niet te kloppen: alle 3 methodes worden wel degelijk aangeroepen in `personality_engine.py`'s `update_state()` (`self.modifiers.apply_energy_modulation()` / `apply_impulsivity()` / `apply_dramatic_flair()`), vermoedelijk stilzwijgend gekoppeld tijdens de karakterherziening-sessie van 17 juli 2026 (dezelfde sessie waarin de twee gewichten-bugs #12/#13 ontdekt en opgelost werden), maar nooit teruggemeld in de "Volgende stappen"-lijst zelf. Live bevestigd via `identity_state.json`: `impulsivity_modulation: 0.3` en `dramatic_flair_state: 0.15` komen exact overeen met `traits.json`'s `impulsivity`/`dramatic_flair`-waarden, wat enkel kan als `apply_impulsivity()`/`apply_dramatic_flair()` daadwerkelijk draaien. Werkpunt 6 is dus verwijderd uit de open "Volgende stappen"-lijst.

**Personality pipeline (deel 1)** — uitgebreid naar weer/tijd/math (11 juli 2026, zie bug #5 en `layer4_response`-sectie in `nova_state.md`). Nu door de tone-pipeline: greeting, fallback, Layer 4-definities, weer, tijd, math.

**Personality pipeline (deel 2)** — opgelost (12 juli 2026). Alle 10 semantic-gerelateerde handlers in `chat.py` publiceren nu `layer4_response` i.p.v. rechtstreeks `chat_response`: `on_relation_check`, `on_part_of_check`, `on_subtypes_query`, `on_related_to`, `on_synonym`, `on_antonym`, `on_used_for`, `on_causes`, `on_properties`, `on_meaning`. Zowel het succespad als het "geen resultaat"-pad (bv. "Welk woord bedoel je?") lopen nu door de tone-pipeline, voor een consistente warme toon ongeacht uitkomst. `on_greeting` bewust ongewijzigd gelaten — die loopt al via `response_pipeline.py`'s eigen, aparte `on_greeting()`-handler (zelfde patroon als `on_fallback()`), dus ombouwen naar `layer4_response` zou dat bestaande specifieke pad juist doorbreken. Schaken en help blijven bewust rechtstreeks op `chat_response` (zie `layer4_response`-sectie) — schaken wordt herbekeken zodra Kevin's huidige chess-uitbreidingen klaar zijn.

*Bijvangst tijdens het testen: `related_to` had geen enkele trigger in `intent_router.py`.* `on_related_to()` in `chat.py` en de bijbehorende `related_to`-relaties in `concepts.json` (bv. `geluid → muziek`, `vloeistof → water`) bestonden al, maar waren via geen enkele natuurlijke zin bereikbaar — `detect_definition()` had wel blokken voor synoniemen/antoniemen/used_for/causes/properties, maar nooit een voor related_to. Toegevoegd: een nieuw detectieblok (`"waarop lijkt "`, `"waar lijkt "`, `"wat lijkt op "`) volgens exact hetzelfde patroon als de bestaande vier blokken, incl. lidwoord-stripping. Getest en werkend: "waarop lijkt geluid" → "geluid lijkt op: muziek", plus het "geen resultaat"-pad ("waarop lijkt een hond" → "Ik weet niet waarop hond lijkt.").

**microlearning.py — VOLLEDIG GEBOUWD EN GETEST (17-18 juli 2026).** Layer 6 Fase 6 (Adaptive Learning), zie de uitgebreide sectie onder 7-Laags Memory Architectuur in `nova_state.md`. Was lang leeg, nu compleet: signaal-classificatiemodel, tempo-gebaseerde trait-verschuivingen binnen harde grenzen, live-koppeling, automatische hertraining met ijkpunt-veiligheidsrem.

**Layer 2 opruimwerk** — opgelost (18 juli 2026). `MIN_OBSERVATIES_VOOR_ANOMALIE` teruggezet van tijdelijke testwaarde 3 naar 10. Opslag omgebouwd van tellergebaseerd (elke 2 observaties, `total % 2 == 0`) naar écht tijdgebaseerd via een eigen achtergrondtimer (`SAVE_INTERVAL_SECONDS = 300`, enkel bij wijzigingen dankzij `self._dirty`-vlag) — zelfde principe als `memory.py`'s write-buffer. Nieuwe `shutdown()`-methode toegevoegd zodat de laatste, nog niet weggeschreven wijzigingen bij `/reboot` en `exit` niet verloren gaan (automatisch opgepikt door `reboot_manager.py`, expliciet toegevoegd aan `exit` in `main.py`). Bijkomende project-brede audit (18 juli 2026) bevestigde dat `memory.py` (atexit-hook), `word_associations_learner.py` en `context_manager.py` (allebei meteen opslaan, geen buffer) geen vergelijkbaar risico liepen — `pattern_matcher.py` was de enige module met dit gat. Zie Layer 2-sectie onder 7-Laags Memory Architectuur in `nova_state.md` voor volledige details.

**Layer 5 Fase 1-5 (Context Manager, Activity/Focus/Presence Detection, Interruption Logic) — VOLLEDIG AFGEROND (13-16 juli 2026).** Fase 1: tijd + Layer 2-koppeling. Fase 2: activiteit-detectie via venstertitel (`activity_detector.py`, `pygetwindow`). Fase 3: focus-detectie via input-timing (`focus_detector.py`, `GetLastInputInfo`). Fase 4: aanwezigheidsdetectie via webcam (`presence_detector.py`, MediaPipe Tasks API — eerste bounded ML-tool in Layer 5). Fase 5: `_bepaal_interrupt()` omgebouwd van "eerste match wint"-volgorde naar een gewogen SCORE-systeem (blijft 100% symbolisch, vaste gewichten); "niemand aanwezig" blijft een harde stopregel buiten de score; nieuw `response_style`-veld (`"kort"/"normaal"/"uitgebreid"`) berekend, sinds 17 juli 2026 ook geïntegreerd. Zie sectie "Layer 5 — Context Manager" onder 7-Laags Memory Architectuur in `nova_state.md` voor volledige details.

**Layer 6-integratie van `response_style` (Layer 5 Fase 5's veld) — VOLLEDIG AFGEROND (17 juli 2026).** `context_manager.py` berekende en publiceerde al `response_style` (`"kort"/"normaal"/"uitgebreid"`) via `context:updated`, maar niemand raadpleegde het. Nu volledig aangesloten: `response_pipeline.py` haalt het op bij elk antwoord, `chat_response_engine.py` geeft het door, en `expression_injector.py` gebruikt het om emoji's/gestures/uitroeptekens volledig te onderdrukken bij "kort". Zie de sectie "Layer 6 — Personality/Identity écht aangesloten op de tone-pipeline" onder 7-Laags Memory Architectuur in `nova_state.md` voor de volledige uitleg incl. de 6 gewijzigde bestanden.

**emotion_engine.py decay/recovery-mechanisme** — opgelost (11 juli 2026), zie bug #4/#11 hierboven. `overstimulation.level` heeft nu zowel tijd- als interactie-gebaseerde decay.

**Layer 6 — identity-blueprint aangesloten op de tone-pipeline — VOLLEDIG AFGEROND (17 juli 2026).** Ontdekt tijdens bug #4/#11-onderzoek (11 juli 2026), opgelost 17 juli 2026:

- **`personality_engine.py`**: `generate_response_style()` (`pace`/`tone`/`interrupts`/`dramatic`) wordt nu ECHT gebruikt door `expression_injector.py` om de uiteindelijke tekst te beïnvloeden, niet enkel doorgegeven in event-data. Zie Layer 6-sectie in `nova_state.md` voor de volledige keten.
- **`identity_state.json → memory.py`**: `PersonalityEngine.update_state()` publiceert nu `identity_state:updated`, automatisch opgevangen door `memory.py`'s bestaande wildcard-subscribe — Nova's stemmingsgeschiedenis is nu terug te vinden in `interactions.jsonl`/`interactions.db`.
- **`behavior_modifiers.py`** (`BehaviorModifiers`) blijft nog steeds ongebruikt — dit werd bewust NIET meegenomen in de 17 juli-sessie (zie Layer 6-sectie voor scope). Zijn methodes (`apply_energy_modulation()`, `apply_impulsivity()`, `apply_dramatic_flair()`) worden nog steeds nergens aangeroepen. **Dit is een klein, nog open werkpunt — blijft daarom ook vermeld in `nova_state.md`.**
- **`identity.json`'s rijkere velden** (`regulation_profile`, `sensorimotor_profile`, `embodied_cognition`, `interaction_nuance`, enz.) blijven ongebruikt buiten schema-validatie — dat raakt eerder Layer 7 (Emergent Behaviors) en de toekomstige avatar/embodiment-fase, niet Layer 6 zelf.

Zie de volledige sectie "Layer 6 — Personality/Identity écht aangesloten op de tone-pipeline" onder 7-Laags Memory Architectuur in `nova_state.md` voor alle details, gewijzigde bestanden en testresultaten.

*Aanvulling (12 juli 2026):* los van dit werkpunt bestaat ook `identity/self_query.py`, dat `identity.json` (via `loader.py`) en de live `emotion_state.json` uitleest om vragen als "wie ben je"/"wat vind je leuk"/"hoe voel je je" te beantwoorden — een apart, direct pad van vaste blueprint-velden naar spreektekst, zonder over de personality/behavior-laag te lopen. Zie sectie "Zelfkennis-laag" in `nova_state.md` voor details.

**Fundamentele voorwaarde voor proactief gedrag: `main.py`'s blocking `input()`-lus — opgelost (12 juli 2026).** Achtergrondthread + directe EventBus-subscriber op `chat_response` gebouwd en getest met een eerste echte proactieve feature (`session_watcher.py`, pauze-melding na inactiviteitsdrempel). Volledige uitleg van het patroon in de sectie "Proactief spreken — het achtergrondthread-patroon" in `nova_state.md`.

---

## ✅ Activity Awareness Deel A — afgerond en getest (22 juli 2026)

Generiek `"ik ga <activiteit>"`-patroon gebouwd in `intent_router.py`, nieuwe `detect_activity()`-methode: herkent voorvoegsels ("ik ga ", "ik ga nu ", "ik begin met ", "ik start met "), haalt de activiteit eruit, zoekt op in een klein `ACTIVITEIT_SYNONIEMEN`-tabelletje (bv. "koffie zetten" → "koffie"; onbekende activiteiten vallen terug op hun letterlijke tekst). Publiceert `activity_started:<naam>` — BEWUST in hetzelfde `<event>:<naam>`-formaat als `topic_detected:<naam>` (niet de activiteit enkel in de data-dict), zodat Layer 2 dit generiek kan herkennen zonder aparte logica per event-soort. `pattern_matcher.py`'s prefix-check (`is_topic_event`) kreeg er een `is_activity_event`-check naast, zelfde patroon.

Ook `_emit_topic("activity")` toegevoegd in `route()`, consistent met alle andere herkende intents.

**Live getest en bevestigd (22 juli 2026):** 3x "ik ga coderen" getypt → `activity_started:coderen` correct 3x geteld in `pattern_matcher.py`, zowel in-memory (via het bestaande `patronen`-commando in `main.py`, dat AL generiek was en geen wijziging nodig had) als op schijf in `patterns_layer2.json` na `exit`. Synoniemen ("koffie zetten" → "koffie") en onbekende activiteiten ("lezen") ook apart getest en bevestigd correct.

**Bestanden gewijzigd:** `intent_router.py` (nieuwe `detect_activity()` + `_huidige_tijd_iso()`-helper + aanroep in `route()` als stap 10d, na alle specifieke intents en vóór fallback), `pattern_matcher.py` (prefix-check uitgebreid met `is_activity_event`).

**Nog NIET gebouwd (blijft in `activity_awareness_roadmap.md` als toekomstig werk):** co-occurrence tussen activiteiten (Deel C), duur-detectie/pauze-suggestie (Deel D), scherm-detectie (Deel B). Enkel Deel A is nu klaar — dat was de harde afhankelijkheid voor Activity-Aware Interaction, niet de volledige Activity Awareness-roadmap.

## ✅ Activity-Aware Interaction — kerncircuit gebouwd en live getest (22 juli 2026)

Drie nieuwe/gewijzigde bestanden, samen een volledig werkend "mag ik storen?"-circuit:

**`core/pending_question.py` (nieuw bestand).** Kortlevend, in-memory "wacht ik op een antwoord?"-geheugen — bewust GEEN permanente opslag, verdwijnt bij herstart. API: `set(vraag_type, verval_seconden)`, `is_open()`, `get_type()`, `clear()`. Automatisch verval ingebouwd in `is_open()` zelf. Handmatig toegevoegd aan `module_loader.py` (sectie 1, CORE MODULES) — `core/` wordt niet door de dynamische `pkgutil`-scan gevonden, zelfde les als eerder bij `self_query.py`/`microlearning.py` in `identity/`.

**`core/interruption_tracker.py` (nieuw bestand).** Houdt per activiteit `totaal_pogingen`/`aantal_toegestaan`/`confidence` bij, opgeslagen in `data/interruption_patterns.json`. API: `record_feedback(activiteit, toegestaan, tijd_sinds_start)`, `get_confidence(activiteit)` (geeft `None` terug bij te weinig data), `get_pattern(activiteit)`, `has_enough_data(activiteit, min_observaties=5)`. Slaat bij ELKE `record_feedback()`-aanroep direct op (geen write-buffer/timer zoals `pattern_matcher.py` — feedback komt van nature weinig voor, dus geen prestatie-reden voor uitstel). Ook handmatig toegevoegd aan `module_loader.py`, naast `pending_question`.

**`intent_router.py` uitgebreid.** Nieuwe stap "-1" helemaal bovenaan `route()` (vóór zelfs reboot): checkt via `event_bus.modules.get("pending_question").is_open()` of er een openstaande vraag is. Zo ja: nieuwe methode `_verwerk_pending_antwoord()` interpreteert de tekst via een EIGEN, losstaande `BEVESTIGING_WOORDEN`/`ONTKENNING_WOORDEN`-woordenlijst (bewust NIET de `microlearning.py`-signal_classifier hergebruikt — die classificeert frustratie/waardering/interesse/verwarring/focus/kilte voor `traits.json`, geen ja/nee, en zou als bijwerking ongewenst traits beïnvloeden; voor een simpele bevestiging/ontkenning is een woordenlijst bovendien voldoende, geen taalkundige dubbelzinnigheid die ML zou rechtvaardigen). Bij een herkend antwoord: publiceert `pending_question:answered` met `vraag_type`+`signaal`, wist de pending question. Bij onherkend antwoord: blijft open staan (kan alsnog verlopen). De bestaande `if text in ("ja", "nee"): semantic.handle_confirm(...)`-regel blijft ongewijzigd bestaan als fallback voor het geval er GEEN pending question actief is (bv. een semantic-disambiguatievraag).

**`modules/activity/session_watcher.py` uitgebreid.** Nieuwe wildcard-subscribe op `activity_started:<naam>` houdt `self.actieve_activiteit`/`self.activiteit_start_tijd` bij. Nieuwe methode `check_activity_interruption()` (aangeroepen vanuit `main.py`'s `achtergrond_loop()`, elke 60 sec) checkt of de activiteit lang genoeg loopt (`INTERRUPTION_VRAAG_DREMPEL_MINUTEN`, tijdelijk op 1 voor testen, uiteindelijk 15) en roept dan `pending_question.set("mag_ik_storen", verval_seconden=120)` aan + publiceert proactief `"Mag ik storen?"`. Nieuwe listener `_on_pending_answered()` (event `pending_question:answered`, gefilterd op `vraag_type == "mag_ik_storen"`) roept `interruption_tracker.record_feedback(...)` aan met de juiste activiteit, toegestaan-boolean en verstreken tijd.

**Live getest en bevestigd (22 juli 2026), volledig scenario:** "ik ga coderen" getypt → na ingestelde drempel verscheen proactief "Mag ik storen?" zonder dat Kevin iets typte → "ja" getypt → console bevestigde `pending_question:answered (mag_ik_storen → bevestiging)` én `interruption_feedback geregistreerd: activiteit='coderen', toegestaan=True` → `data/interruption_patterns.json` bevatte correct `{"coderen": {"totaal_pogingen": 1, "aantal_toegestaan": 1, "confidence": 1.0, ...}}`. Geen crashes, geen onverwacht gedrag bij normale berichten (bevestigd dat bestaande routing ongewijzigd blijft zolang er geen pending question actief is).

### Vervolg en afronding (22 juli 2026, zelfde dag): Layer 4-integratie + variatie + opruimen

**`response_engine.py` uitgebreid met `beslis_interruption_gedrag(activiteit)`.** Nieuwe publieke methode, los van de bestaande `generate()` (die blijft specifiek voor definitievragen — geen vermenging van twee verschillende verantwoordelijkheden). Raadpleegt `interruption_tracker.has_enough_data()`/`get_confidence()` en geeft één van drie acties terug:

- `"vraag_eerst"` — te weinig data OF confidence in de middenzone (0.2 < confidence < 0.8). Voorzichtig standaardgedrag.
- `"ga_gewoon_door"` — confidence ≥ 0.8 (`INTERRUPTION_CONFIDENCE_HOOG`). Nova slaat de vraag over, geeft meteen een korte, betrokken vervolgzin. Geen `pending_question` gezet — er is immers geen vraag om op te antwoorden.
- `"blijf_stil"` — confidence ≤ 0.2 (`INTERRUPTION_CONFIDENCE_LAAG`). Nova zegt helemaal niets.

Drempelwaarden (0.8/0.2) bewust symmetrisch gekozen, besproken met Kevin — vereist een écht duidelijk, herhaald patroon vóór Nova stopt met vragen, blijft aan de voorzichtige kant (fout-positief storen is vervelender dan een keer te veel vragen).

`session_watcher.py`'s `check_activity_interruption()` aangepast: roept nu `response_engine.beslis_interruption_gedrag()` aan i.p.v. zelf onvoorwaardelijk te vragen, en voert de teruggegeven actie uit (vraagt/praat door/blijft stil). `module_loader.py`'s `response_layers`-dictionary kreeg er `"interruption_tracker"` bij.

**Variatie in formulering (Deel 2 van de roadmap) toegevoegd.** `"interruption_vraag"` (8 varianten, o.a. "Mag ik storen?", "Heb je even?", "Is dit een goed moment?") en `"interruption_ga_door"` (7 varianten, o.a. "Lukt het? Kan ik helpen?", "Hoe staat het ervoor?", "Alles naar wens?") toegevoegd aan `response_engine.py`'s sjabloon-dictionary, gebruikt via de al bestaande `_kies_variant()` (zelfde principe als "definitie"/"met_associatie" — 100% symbolisch, willekeurige keuze uit vooraf geschreven zinnen, geen generatie).

**Tijdelijke debug-commando's toegevoegd aan `main.py`** (blijven bewust staan, zoals de andere test-commando's): `interruption test <activiteit> <ja|nee> <aantal>` (registreert direct feedback zonder te wachten op de tijdsdrempel) en `interruption gedrag <activiteit>` (toont wat `beslis_interruption_gedrag()` nu zou teruggeven). Kevin overweegt deze en de andere losse test-commando's (`context`, `patronen`, `traits`, ...) later te herwerken naar een eigen topic-bestand in `help.py`'s structuur — zie "Volgende stappen" in `nova_state.md`.

**Live getest en bevestigd (22 juli 2026), alle drie de gedragingen:** `coderen` (6/7 toegestaan, confidence 0.8571) → `ga_gewoon_door`, willekeurige variant getoond bij herhaalde aanroepen (bevestigd: "Hoe staat het ervoor?", "Kom je er goed uit?", "Hoe gaat het ermee?", "Alles naar wens?" kwamen alle vier voorbij). `gamen` (0/5 toegestaan, confidence 0.0) → `blijf_stil`, geen tekst. `lezen` (3/5 toegestaan, confidence 0.6) → `vraag_eerst`, correct in de middenzone. **Volledige, natuurlijke flow bevestigd:** "ik ga coderen" getypt in de echte chat → Nova reageerde proactief met "Lukt het? Kan ik helpen?" (geen "Mag ik storen?" meer) — exact het adaptieve gedrag uit het oorspronkelijke voorbeeldscenario.

**Opruimen:** `INTERRUPTION_VRAAG_DREMPEL_MINUTEN` teruggezet van de testwaarde 1 naar de definitieve 15 minuten.

**Status: Activity-Aware Interaction Deel 1-3 (interruption learning + generiek per activiteit + variatie in formulering) volledig afgerond en getest.** Enkel Deel 4 (contextuele suggesties tussen activiteiten, bv. Plex → lichten dimmen) blijft open — apart, groter werkpunt met een eigen sensor/integratie-afhankelijkheid, zie `nova_state.md`'s "Volgende stappen".

**Bestanden gewijzigd (volledig overzicht, beide sessies 22 juli 2026):** `core/pending_question.py` (nieuw), `core/interruption_tracker.py` (nieuw), `core/response_engine.py` (`beslis_interruption_gedrag()` + sjablonen + drempel-constantes), `intent_router.py` (nieuwe stap -1 in `route()` + `_verwerk_pending_antwoord()` + `_interpreteer_ja_nee()` + woordenlijsten), `modules/activity/session_watcher.py` (activiteit-tracking + `check_activity_interruption()` + `_on_pending_answered()`), `module_loader.py` (twee nieuwe core-modules + `interruption_tracker` in `response_layers`), `main.py` (`achtergrond_loop()` roept nu ook `check_activity_interruption()` aan; `exit`-blok sluit `interruption_tracker` netjes af; twee nieuwe debug-commando's).

---

## ✅ Per-woord-timing (Layer 4/Layer 2-koppeling) — afgerond (23 juli 2026)

Loste de tot dan toe genoteerde beperking op: `response_engine.py`'s timing-hint gebruikte enkel het generieke topic `"definitie"` voor ALLE definitievragen samen. Vanaf nu krijgt elk woord zijn eigen `topic_detected:definitie_<woord>`-teller in Layer 2.

**`intent_router.py`:** `detect_definition()` slaat het herkende woord op als `self._laatste_definitie_woord` (enkel in de definitie-tak). `route()`'s stap 8 gebruikt `getattr(self, "_laatste_definitie_woord", None)` om `_emit_topic(f"definitie_{woord}")` te publiceren, met veilige terugval op het oude `"definitie"`.

**`response_engine.py`:** `_voeg_timing_hint_toe()` kreeg een nieuwe `entity`-parameter, bouwt zelf `f"definitie_{entity}"` als topic-naam. Alle 3 aanroepen in `generate()` geven nu `entity=entity` mee.

**`pattern_matcher.py`:** geen wijziging nodig — telde via de bestaande `startswith("topic_detected:")`-check al generiek elk topic mee.

**Live getest (23 juli 2026):** "wat is python"/"wat is een hond"/"wat betekent fiets" gaven drie correcte, aparte entries in `patterns_layer2.json`, elk `total: 1`, naast de oude `topic_detected:definitie`-entry (bewaard als archief, niet meer aangevuld). Geen crashes, geen regressie in tone-pipeline/Layer 1. Timing-hint zelf nog niet zichtbaar (verwacht — ver onder de drempel van 10 observaties per woord), groeit organisch verder mee.

**Bug #10 (sense-disambiguatie) — ondertussen ✅ opgelost (26 juli 2026, zie eigen entry #10 hierboven).**

## ✅ Layer 0 — memory.py Fase 5 afgerond (23 juli 2026)

Optimization & polish, alle 5 deelstukken gebouwd en getest:

1. **Query caching:** `get_stats()` cachet het resultaat 120 seconden (`self._stats_cache`/`self._stats_cache_time`). Nieuwe parameter `force_refresh=True` negeert de cache. `search()`, `query()`, `find_similar()` bewust NIET gecached (elk met eigen parameter-combinaties, complexere caching-aanpak nodig, latere stap indien nodig).
2. **Memory leak-fix:** `self.recent` had geen bovengrens (in tegenstelling tot `self.events`, dat al begrensd was), en groeide onbeperkt zolang `get_recent_events()` niet werd aangeroepen (enkel getriggerd door Kevin's eigen typen in `main.py`). Nu begrensd op `self.max_recent = 500` met dezelfde FIFO-trim als `self.events`. Geen verlies van Nova's permanente geheugen — dit raakt enkel het "nog te tonen in UI"-postvakje, niet `interactions.jsonl`/`interactions.db`.
3. **Concurrent access:** nieuwe `self.lock = threading.Lock()`, toegepast rond alle `self.conn`-operaties en de gedeelde lijsten (`on_event`, `_flush_buffer`, `search`, `query`, `get_stats`, `find_similar`, `archive_old_events`, `compress_ancient_events`, `vacuum_db`, `trim_ram_cache`). Belangrijke regel: `_flush_buffer()` wordt overal bewust BUITEN een already-held lock aangeroepen (voorkomt deadlock, want `threading.Lock()` is niet-herbetreedbaar).
4. **Backup:** nieuwe methode `backup_data()`, aangeroepen vanuit `run_maintenance()` (dus elke 6u automatisch). Kopieert `interactions.db` + `interactions.jsonl` naar `data/backups/` met tijdstempel in bestandsnaam (`shutil.copy2`). Nieuwe `_cleanup_old_backups()` houdt enkel de laatste 7 back-ups over per bestandstype.
5. **Health check:** nieuwe methode `health_check()`, 7 losse checks (databankverbinding, databank reageert, write-buffer niet te lang stil, write-buffer niet abnormaal groot, JSONL/db bestaan nog op schijf, onderhoudstimer actief). Geeft `{"status": "ok"/"problemen", "problemen": [...], "details": {...}}` terug.

**Nieuwe commando's in `main.py`:** `geheugen stats` / `geheugen stats vers` (test/toont caching), `geheugen gezondheid` (toont health_check()-resultaat). Beide permanent, geen tijdelijke debug-commando's.

Alle 5 deelstukken live getest via herhaalde `/reboot`-cycli, geen problemen.

## ✅ Layer 7 — feedback-gebaseerde drempel-aanpassing afgerond (23 juli 2026)

Vult het laatste open werkpunt van `feedback()` (20 juli 2026) op: opgeslagen success/failure-scores per insight-type beïnvloeden nu ook echt of een insight hardop uitgesproken wordt.

- Nieuwe methode `_effectieve_drempel(insight_type)` in `emergence_engine.py`: past de vaste `LAYER4_DREMPELS`-waarde aan op basis van het verschil tussen `failure_count` en `success_count`. Werkt in beide richtingen (veel "slecht" → hogere drempel/moeilijker; veel "ok" → lagere drempel/makkelijker).
- Bewust een geleidelijke, omkeerbare rem gekozen — GEEN blokkade. Overwogen alternatief (vermenigvuldigingsfactor op basis van failure-ratio) werd verworpen: voelde te hard/direct aan, kon een insight-type in één klap bijna volledig het zwijgen opleggen zonder herstelkans.
- Nieuwe instellingen: `FEEDBACK_STAP_PERCENTAGE` (0.05 = 5% van de originele drempel per feedback-moment), `FEEDBACK_PLAFOND_PERCENTAGE` (0.20 = max 20% boven/onder het origineel), `FEEDBACK_MIN_OBSERVATIES` (5 — onder dit aantal geen aanpassing).
- Percentage-gebaseerd i.p.v. vaste getallen, omdat de 4 insight-types compleet verschillende schalen gebruiken (0-1 voor woordverband/tijdspatroon, ruwe aantallen voor kennisdichtheid/personality_drift) — één vast getal zou op de ene schaal onzichtbaar zijn en op de andere overweldigend.
- `_haalt_layer4_drempel()` aangepast om `_effectieve_drempel()` te gebruiken i.p.v. rechtstreeks `LAYER4_DREMPELS`.
- Nieuw testcommando in `main.py`: `emergence drempel <type>` (toont origineel/effectief/stats naast elkaar).
- Live getest en bevestigd (23 juli 2026): 7 failures/1 success duwde `woordverband`'s effectieve drempel van 0.85 naar het plafond van 1.02; 5 daaropvolgende "ok"-beoordelingen (6 success/7 failure totaal) bracht 'm terug naar 0.8925 — bevestigt zowel de opbouw als het snelle herstel.

---

## ✅ Debug-commando's verhuisd naar eigen module — afgerond (24 juli 2026)

Vult werkpunt #4 ("Test-commando's herwerken naar help.py", 22 juli 2026) in. Doel: `main.py` overzichtelijk houden — de invoerlus was gegroeid tot 14 losse, tijdelijke debug-/testcommando's (~320 regels `if user_input.lower() == ...`-blokken).

- **Nieuwe module `modules/debug/debug_commands.py`**: bundelt alle 14 commando's (`emergence`, `emergence debug`, `emergence feedback`, `emergence drempel`, `onderhoud`, `geheugen stats`/`geheugen stats vers`, `geheugen gezondheid`, `activiteit debug`, `focus debug`, `presence debug`, `presence debug context`, `context`, `context geschiedenis`, `traits`, `interruption test`, `interruption gedrag`, `patronen`) achter één dictionary-dispatch (`is_debug_command()` + `handle_debug_command()`), i.p.v. losse `if`-blokken.
- Afwijkende `init_module(event_bus, loader)`-signature (krijgt de `ModuleLoader`-instantie zelf mee i.p.v. de gebruikelijke `sem`), omdat de module rechtstreeks toegang nodig heeft tot `loader.loaded_modules` voor alle andere modules (memory, emergence_engine, context_manager, enz.) — net zoals main.py dat voorheen zelf deed.
- **`module_loader.py`**: nieuwe stap 3F, handmatig geladen (net als response_engine/context_manager/emergence_engine) vlak vóór de Intent Router, zodat alle andere modules al gegarandeerd in `loaded_modules` staan. De dynamische modules-scan (stap 3) slaat `modules.debug.*` bewust over (`if group == "debug": continue`) om te voorkomen dat de module een tweede keer, met de verkeerde signature, geladen wordt.
- **`main.py`**: de hele resem debug-ifs vervangen door een korte check (`debug_module.is_debug_command(user_input)` → publiceert `debug_command`-event, anders normale chat-flow). Bestand ging van 689 naar 379 regels (-45%).
- **Nieuw help-topic**: `modules/help/topics/debug.py` (analoog aan `schaken.py` — puur documentatie, geen logica) + `help.py` en `algemeen.py` bijgewerkt zodat `help debug` dit toont.
- Live getest (24 juli 2026): schone boot (`[ OK ] debug_commands (0 ms)`, geen dubbele laadpoging), `help`/`help schaken`/`help debug` tonen correct, en twee commando's uit verschillende categorieën (`emergence`, `geheugen gezondheid`) werken beide feilloos via de nieuwe dispatch.

---

## ✅ intent_router.py — route() omgebouwd naar tabel-vorm (25 juli 2026)

Doel: `route()` was gegroeid tot een lange, handmatig geordende keten van losse `if self.detect_X(text): self._emit_topic("X"); return`-blokken — elke nieuwe intent vereiste dat Kevin zelf een nieuw blok op de juiste plek plakte én `_emit_topic()` niet vergat (dat laatste faalt stil, zonder foutmelding, als het gemist wordt). Puur een organisatie-refactor, 100% symbolisch — geen enkele `detect_*()`-methode zelf gewijzigd, geen gedragswijziging beoogd of opgetreden.

- **Twee nieuwe methodes, `_build_intent_tabel_deel1()` en `_build_intent_tabel_deel2()`**: elk een lijst van `(topic_naam, detect_functie)`-tuples. Bewust TWEE aparte lijsten i.p.v. één met een slice-index (`[9:]`) — een vaste index zou breken (stil, zonder foutmelding) zodra een regel ertussen wordt toegevoegd of verwijderd; twee losse, benoemde lijsten zijn ongevoelig voor die verschuiving.
  - Deel 1 (9 stappen, tussen teach/example/confirm en definition): greeting, time, weather, chess, help, memory, self_architecture, identity, math.
  - Deel 2 (4 stappen, tussen de relation-flow van `semantic` en sense-choice): relatie, part_of, subtypes, activity.
- **`__init__`**: bouwt beide lijsten éénmalig op als `self._intent_tabel_deel1`/`_deel2`.
- **`route()`**: de 13 losse `if`-blokken vervangen door twee korte `for topic_naam, detect_functie in ...`-lussen. Bestaande volgorde en alle bestaande volgorde-afhankelijkheden (chess vóór math, self_architecture vóór identity, activity als laatste vóór fallback) zijn behouden — enkel de manier van doorlopen is veranderd, niet de volgorde zelf.
- **Bewust NIET in de tabel opgenomen** (blijven expliciet in `route()` staan, elk met eigen reden): pending question, reboot, teach, example, confirm (allemaal vóór de tabel, geen `(topic, detect)`-vorm), definition (dynamische, woord-specifieke topic-naam i.p.v. een vaste string), de relation-flow via `self.semantic._detect_relation()` (geen `_emit_topic()`-aanroep, andere aanroepvorm), sense-choice/ja-nee-confirm (geen `detect_*()`-methode), fallback (blijft de bodem).
- **Effect voor toekomstige uitbreidingen**: een nieuwe intent die in het patroon past, toevoegen aan de tabel = één regel in de juiste `_build_intent_tabel_deelX()`-lijst, in plaats van een nieuw blok ergens middenin `route()` moeten plakken. `_emit_topic()` kan voor deze 13 stappen niet meer per ongeluk vergeten worden — de lus roept het automatisch aan voor elke regel in de tabel.

Live getest (25 juli 2026) met een volledige doorloop van alle 13 tabel-intents plus de niet-tabel-stappen (help, fallback, reboot, lege input): elke intent gaf exact hetzelfde `[ROUTER] →`-label en antwoord als vóór de refactor. Geen regressies gevonden.

---

## ✅ Sjabloon-variatie toegevoegd aan 4 modules met veelvoorkomende, vaste zinnen (25 juli 2026)

Doel: verschillende modules stuurden telkens LETTERLIJK dezelfde zin bij een terugkerende situatie (pauze-melding, weerwaarschuwing, schaakzetten, fallback), wat op termijn voorspelbaar/"dood" aanvoelt. Zelfde `random.choice()`-patroon toegepast als Layer 7's bestaande `_formuleer_*()`-methodes (`emergence_engine.py`) — puur string-combinatie op vaste tekstlijsten, geen generatie, 100% symbolisch. Vier modules aangepakt, telkens enkel de zin(nen) die vaak identiek terugkwamen; feitelijke/precieze inhoud (bv. `weerwaarschuwing()`'s "Let op: ..."-zinnen, definities) bewust ongewijzigd gelaten.

- **`session_watcher.py`**: nieuwe `_formuleer_pauze_melding(minuten)`, met sjablonen-dict `_sjablonen_pauze` (opening/midden/afsluiting, 5 varianten elk). `check_pauze()` gebruikt deze i.p.v. de vaste f-string.
- **`weather.py`**: twee plekken.
  - Proactieve waarschuwing (`_check_waarschuwing_voor_stad()`): nieuwe `_sjablonen_proactieve_waarschuwing`-dict (opening/midden, 5 varianten elk), varieert enkel de inleiding — de eigenlijke `waarschuwing`-tekst (uit `weerwaarschuwing()`) blijft ongewijzigd.
  - Kledingadvies (`kledingadvies()`): nieuwe `_sjablonen_kledingadvies`-dict, 4 categorieën (vriezend/koud/fris/warm) × 5 varianten elk, vervangt de 4 vaste teksten.
- **`chess_engine.py`**: 3 punten (bewust NIET het inhoudelijke "zet-commentaar" zoals "sterke opening" — dat vereist stelling-analyse en blijft een aparte, latere stap).
  - Schaak-melding (in `handle_move()`): nieuwe `_sjablonen_schaak_melding`-lijst, 5 varianten.
  - Zet-melding (in `handle_move()`, bij elke beurt): nieuwe `_sjablonen_zet_melding`-lijst, 5 varianten.
  - Win/verlies/gelijkspel (`announce_game_over()`): nieuwe `_sjablonen_winst`/`_sjablonen_verlies`/`_sjablonen_gelijkspel`-lijsten, 5 varianten elk.
- **`response_pipeline.py`**: generieke fallback (`on_fallback()`), nieuwe `_sjablonen_fallback`-lijst (5 varianten), vervangt de vaste "Ik weet nog niet goed hoe ik daarop moet antwoorden..."-tekst. De losse "Je zei: '...'"-toevoeging blijft ongewijzigd bestaan naast de gevarieerde kernzin.

Alle 4 modules live getest en bevestigd werkend (25 juli 2026) — zichtbare variatie bij herhaalde triggers, geen crashes, geen regressie in de bestaande logica (Layer 5-interruptiegate, weer-API-afhandeling, schaak-regels, auto-learn-fallback) bleef ongewijzigd.

---

## ✅ Layer 1 — ruis uit eigen chat_response-events verwijderd (26 juli 2026)

Ontdekt via een nieuw debug-commando (zie hieronder) tijdens het nagaan of Layer 1 (`word_associations_learner.py`) effectief associaties opbouwde: `learn_from()` luisterde naar zowel `chat_message` (Kevins eigen tekst) ALS `chat_response` (Nova's eigen antwoorden) — waardoor Nova associaties leerde uit haar eigen, vaste systeemzinnen. Concreet zichtbaar in `get_stats()`'s `strongest_associations`: een kunstmatig sterke `"hey"`-`"kevin"`-`"leuk"`-associatie (0.84 PMI), rechtstreeks afkomstig van de vaste greeting-tekst ("Hey Kevin, leuk dat je er bent"), dus geen echt taalverband uit de wereld maar een bijproduct van Nova's eigen, door Kevin geschreven sjabloon.

- **Nieuw debug-commando `associaties` / `associaties <woord>`** (`debug_commands.py` + `debug.py`): toont Layer 1's `get_stats()` resp. `get_associations()` + `get_word_sentiment()` rechtstreeks, buiten elke sjabloon om. Nodig omdat er voorheen HELEMAAL geen manier bestond om Layer 1's opgebouwde data in te zien (in tegenstelling tot Layer 2's `patronen`) — zonder dit commando was de ruis-bug niet zichtbaar geweest.
  - Kleine registratie-mismatch opgelost tijdens het bouwen: `word_associations_learner.py`'s `init_module()` publiceert het `module_loaded`-event onder de naam `"word_associations"`, maar `module_loader.py`'s dynamische scan zet 'm in `loaded_modules` onder de bestandsnaam `"word_associations_learner"`. Commando probeert nu beide keys.
- **`word_associations_learner.py`**, `learn_from()`: filter aangepast van `interaction_event_type not in ("chat_message", "chat_response")` naar `interaction_event_type != "chat_message"` — Layer 1 leert voortaan uitsluitend van Kevins eigen tekst, nooit meer van Nova's eigen gegenereerde antwoorden (sjabloon of niet).
- **`data/word_associations.json` volledig leeggemaakt** (i.p.v. een opschoonscript — niet haalbaar, want per-associatie wordt nergens bijgehouden uit welk event_type een observatie kwam, dus achteraf zuiver filteren kan niet meer). Layer 1 bouwt vanaf nu opnieuw op, uitsluitend uit Kevins berichten.
- **Live getest (26 juli 2026):** twee testzinnen over "python" (programmeertaal-sense, incl. een live disambiguatie-vraag die onderweg correct doorkwam) gaven nadien een zuivere associatieset (`programmeertaal`, `krachtig`, `vind`, `snel`) zonder enig spoor van eerdere systeem-ruis. Bevestigt dat de fix werkt.

**Zijdelings bevestigd, niet het onderwerp van deze sessie:** Bug #10 (sense-disambiguatie) werd dezelfde dag apart al volledig opgelost (zie eigen changelog-entry) — de opgeschoonde `word_associations.json` toont voor latere testzinnen dan ook al correct `python#1`/`trap#1`/`hart#5` i.p.v. het kale woord, wat bevestigt dat beide oplossingen (ruis-fix hier, sense-sleutels daar) probleemloos samenwerken.

---

## ✅ User Preferences-module: Fase 1-4, sentiment-classifier, Layer 1-koppeling (25-26 juli 2026)

Nieuwe, volledige module (`modules/preferences/`) die expliciete feiten over Kevin onthoudt — voorkeuren en afkeuren — los van Layer 1. Volledig ontwerp in `memory_user_preferences_roadmap.md` (blijft bestaan als ontwerp-referentie, met een kanttekening bovenaan over wat er sinds het origineel is bijgeschaafd). Actuele status-samenvatting staat in `nova_state.md`, sectie "👤 User Preferences" — dit hoofdstuk is de volledige bouwgeschiedenis.

### Fase 1 — Databestand + basis CRUD

Nieuw bestand `modules/preferences/kevin_profile.py`, nieuw databestand `data/kevin_profile.json`. Klasse `KevinProfile` met `add_preference()`, `remove_preference()`, `get_preference()`, `get_all_preferences()`, `get_by_sentiment()`. Bewust plat JSON i.p.v. SQLite/WAL zoals `memory.py` (Layer 0) — schrijft zelden, groeit traag, een database zou overkill zijn. Live getest: aanmaken, ophogen bij herhaling, opvragen, verwijderen, foutafhandeling bij ongeldig sentiment.

### Fase 2 — Expliciet commando (`onthoud:`/`vergeet:`)

`intent_router.py`: nieuwe `handle_preference()` (zelfde stijl als bestaande `handle_teach()`), aangeroepen vlak na de confirm-flow in `route()`. `_ontleed_voorkeur_zin()`: pure string/regex-herkenning van sentiment + onderwerp uit een vaste set positieve/negatieve patronen ("ik hou van", "ik haat", ...). `module_loader.py`: `kevin_profile`-instance doorgegeven aan `intent_router.init_module()`. Live getest: aanmaken, dubbel `vergeet:` (nette foutmelding, geen crash), niet-herkende zin (nette fallback-melding).

### Fase 3 — Automatische patroonherkenning

`intent_router.py`: nieuwe `detect_preference()`, toegevoegd als allerlaatste item in `_build_intent_tabel_deel2()` (na `activity`, zodat een specifiekere intent zoals "ik ga schaken" altijd voorrang krijgt). Publiceert `intent_preference_detected` i.p.v. rechtstreeks op te slaan, zodat een subscriber (`_on_preference_detected()`) de opslag met `bron="automatisch"` doet.

**Datastructuur-uitbreiding naar v2** (tijdens het testen van Fase 3 ontdekt dat dit nodig was): een woord dat zowel expliciet als automatisch genoemd wordt met een verschillend sentiment overschreef zichzelf stilzwijgend. Opgelost door elk woord een apart `expliciet`- en `automatisch`-sub-blok te geven (i.p.v. één plat sentiment/bron-veld) — `kevin_profile.py` volledig herschreven naar deze v2-vorm, met automatische migratie van een ouder v1-databestand bij het opstarten (`_migreer_woord_indien_nodig()`). Conflictregel: **expliciet wint altijd** voor het actieve sentiment; de andere kant blijft zichtbaar in het bestand.

Live getest: valse-positieven-check ("ik hou van schaken" correct als voorkeur, niet als activity-commando), herhaling (teller hoogt per bron apart op), tabel-volgorde (activity/chess krijgen terecht voorrang), en het conflict-scenario (expliciet positief + automatisch negatief → blijft correct in voorkeuren staan, conflict gemeld in het event).

### Fase 4 — Integratie in gesprek

`intent_router.py`: nieuwe `detect_preference_query()` — herkent categorie-specifieke vragen ("wat kan ik drinken/eten?") én een breed profiel-overzicht ("wat weet je over mij?"/"wat vind ik leuk?"), publiceert `layer4_response` zodat het antwoord door de normale tone-pipeline gaat (net als weather.py/math.py).

`session_watcher.py`: `_reageer_op_profiel_match()`, aangeroepen vanuit de bestaande `_on_any_event()` bij elke `activity_started:<naam>`. Matcht via SUBSTRING (niet enkel exacte gelijkheid) — `detect_activity()` geeft vaak een hele frase door ("een potje schaken", "naar de tandarts"), geen los woord, met een minimale woordlengte (`_MIN_LENGTE_SUBSTRING_MATCH = 4`) om te vermijden dat korte profielwoorden toevallig overal matchen. Reageert met een gevarieerde sjabloonzin (`_sjablonen_profiel_match`, opening/afsluiting-combinatiepatroon) — zowel bij een positieve match ("veel plezier, ik weet dat je daarvan houdt!") als een negatieve ("oei, ik dacht dat je daar niet van hield?"). `module_loader.py`: `kevin_profile`-instance ook ingeprikt in `session_watcher` (net als `context_manager`).

Live getest (25 juli 2026): positieve match (schaken), negatieve match via substring ("tandarts" in "naar de tandarts"), herhaling met andere sjabloon-formulering, correcte doorstroming naar de tone-pipeline (emoji/expressie zichtbaar in het antwoord).

### Sentiment-classifier (26 juli 2026)

Doel: Fase 1-4's sentiment was grof (enkel positief/negatief) — "koffie is oké maar niet mijn favoriet" werd fout als volwaardig "positief" opgeslagen. Nieuw, apart bestand `sentiment_classifier.py` + `train_sentiment_classifier.py`, exact het patroon van `identity/personality/microlearning.py` + `train_classifier.py` (Layer 6, Fase 6) hergebruikt — bewust NIET in `intent_router.py` zelf gebouwd (dat bestand is al groot genoeg), en bewust NIET Layer 1's eigen `get_word_sentiment()` gebruikt (die is zelf al gemarkeerd als "geen echt ML-model, ruwe woordenlijst-gok" — zou een verwarrende tweede sentiment-inschatting geven).

TF-IDF + Logistic Regression, 3 categorieën (positief/neutraal_gemengd/negatief). Trainingsdata: `sentiment_training_data.json` (44 handgeschreven voorbeelden), getoetst tegen apart ijkpunt-testsetje `sentiment_benchmark_data.json` (nooit gebruikt om op te trainen) — nieuwe modelversie wordt enkel actief bij minstens gelijke score op het ijkpunt, voorkomt drift. Automatische hertraining, gecombineerd (net als microlearning.py): bij opstart, én doorlopend na elk nieuw gelogd twijfelgeval (marge-detectie, drempel 0.10, gelogd in `sentiment_uncertain.jsonl`, hertrain-trigger bij 15 nieuwe twijfelgevallen).

Classificeert de VOLLEDIGE zin (niet enkel het losse woord) — de nuance zit in de zinsconstructie, niet in het woord zelf. `intent_router.py`: nieuwe `_verfijn_sentiment()`, aangeroepen zowel in `handle_preference()` (Fase 2) als `_on_preference_detected()` (Fase 3, vereiste een extra `volledige_zin`-veld op het `intent_preference_detected`-event). `kevin_profile.py`: accepteert nu 3 sentimentwaarden; categorie-regel aangepast zodat `"voorkeuren"` de thuis is voor zowel `positief` als `neutraal_gemengd`, enkel `negatief` gaat naar `"afkeuren"` (zowel in `add_preference()` als `remove_preference()` als `get_by_sentiment()`, die laatste moest herschreven worden om per-woord op het echte sentiment te filteren i.p.v. enkel op categorie).

Eerste training: 44 voorbeelden, score 0.9167 op het ijkpunt. Kevin traint handmatig (`python modules/preferences/train_sentiment_classifier.py`, bewust GEEN automatische eerste-training-bij-opstart — te onvoorspelbaar).

**Twee bugs gevonden en gefixt tijdens live testen (26 juli 2026), beide in `_ontleed_voorkeur_zin()`:**

1. Bij een nuance-zin (bv. "ik hou van koffie maar het is niet mijn favoriet") pakte de regex het VOLLEDIGE restant van de zin als "woord" i.p.v. enkel "koffie" — resulteerde in een los, fout profiel-item `"koffie maar het is niet mijn favoriet"`. Opgelost met nieuwe `_kap_woord_af()` + `_AFKAP_SIGNALEN`-lijst (" maar ", " hoewel ", " ook al ", ...) die het woord op de juiste plek afsnijdt.
2. Eerste fix-poging onthulde een TWEEDE, onderliggende bug: de al bestaande `" is "`-check (bedoeld voor het specifieke patroon "mijn favoriete X is Y") werd onvoorwaardelijk toegepast bij ALLE positieve patronen, en sneed daardoor bij "ik hou van koffie maar het IS niet mijn favoriet" per ongeluk het echte onderwerp "koffie" weg (behield enkel "niet mijn favoriet"). Opgelost door de `" is "`-check enkel toe te passen als het patroon letterlijk `"mijn favoriete "` was.

Live bevestigd na beide fixes: "ik hou van koffie maar het is niet mijn favoriet" slaat nu correct `koffie` op met sentiment `neutraal_gemengd`, en toont de conflict-melding correct als `koffie` al een tegenstrijdig `automatisch`-blok had.

### Layer 1-koppeling: kandidaat-suggesties (26 juli 2026)

Doel: de roadmap noemde als mogelijkheid dat Layer 1 (`word_associations_learner.py`) als extra signaal kan dienen om kandidaat-voorkeuren te vinden. Nieuw, apart bestand `kandidaat_suggesties.py` — bewust NIET in `kevin_profile.py` (die hoort Layer 1 niet te kennen, single responsibility) of `intent_router.py` (al groot genoeg).

Luistert op het al bestaande `preference_learned`-event (`kevin_profile.py`, sinds Fase 1) — vereiste GEEN wijziging aan `kevin_profile.py` of `intent_router.py` zelf, puur een nieuwe subscriber op een bestaand event. Bij elke nieuwe voorkeur met een duidelijk sentiment (positief/negatief, niet neutraal_gemengd — te onzeker als basis) vraagt `_vind_kandidaat()` aan Layer 1's `find_related()` naar het sterkst geassocieerde woord. Toont enkel de #1 kandidaat (bewust niet meerdere tegelijk — voelt anders als een lijstje/opdracht i.p.v. een terloopse gedachte) als die (a) boven `MIN_PMI_DREMPEL = 0.4` scoort, (b) nog niet in het profiel staat, en (c) nog niet eerder gesuggereerd is voor dit bron-woord — cooldown per (bron, kandidaat)-paar, bijgehouden in nieuw bestand `kandidaat_suggesties_gedaan.json`.

Publiceert een `layer4_response` met een terloopse suggestiezin ("Trouwens, je noemde 'koffie' -- hoort 'cappuccino' daar ook een beetje bij?"). Autonomie-principe strikt gevolgd: Nova slaat nooit automatisch iets op, bevestiging gebeurt via het al bestaande `onthoud:`-commando (Fase 2) — geen nieuwe pending_question-flow nodig.

`module_loader.py`: nieuw blok dat `kevin_profile` en `word_associations_learner` na de dynamische laadfase inprikt in de `kandidaat_suggesties`-instance (zelfde patroon als de `session_watcher`-injectie hierboven).

Live logica-getest (geïsoleerd, vóór integratie): eerste suggestie geeft de sterkste kandidaat, herhaalde trigger op hetzelfde bron-woord valt terecht terug op de volgende beste kandidaat (cooldown werkt), een kandidaat onder de PMI-drempel wordt terecht genegeerd, `neutraal_gemengd` triggert terecht geen suggestie. Persistentie bevestigd: `kandidaat_suggesties_gedaan.json` correct weggeschreven en leesbaar.

### Zichtbaarheid: help-integratie + debug-commando (26 juli 2026)

De hele module was tot dit punt onzichtbaar voor wie gewoon `help` typt — geen enkel `onthoud:`/`vergeet:`-commando of de nieuwe vraagvormen stonden in `algemeen.py`'s overzicht, en er was geen manier om snel de interne staat (aantal voorkeuren, sentiment-classifier-status, kandidaat-suggesties-status) te bekijken zonder in de losse `.json`/`.jsonl`-bestanden te graven.

- **`modules/help/topics/algemeen.py`**: nieuwe sectie "💛 VOORKEUREN" tussen SCHAKEN en GEHEUGEN — toont `onthoud:`/`vergeet:`, en de Fase 4-vraagvormen ("wat kan ik drinken", "wat weet je over mij").
- **`modules/debug/debug_commands.py`**: nieuw commando `preferences debug` (exacte match, geen argumenten), nieuwe `_preferences_debug()`-methode. Toont in één oogopslag: aantal woorden per sentiment (positief/neutraal_gemengd/negatief, via `kevin_profile.get_by_sentiment()`), sentiment-classifier-status (model geladen ja/nee, laatste automatische hertraining, aantal twijfelgevallen totaal + nieuw sinds laatste hertraining), en kandidaat-suggesties-status (aantal ooit gedaan). Bewust de PUBLIEKE `get_by_sentiment()` gebruikt i.p.v. `kevin_profile.py`'s interne `_bepaal_actief_sentiment()` rechtstreeks aan te roepen vanuit een andere module — houdt deze debug-code onafhankelijk van hoe `kevin_profile.py` zijn data intern structureert.
- **`modules/help/topics/debug.py`**: nieuwe sectie "💛 USER PREFERENCES" met het nieuwe commando.

Live getest (26 juli 2026): `help` toont de nieuwe VOORKEUREN-sectie, `help debug` toont het nieuwe commando, `preferences debug` geeft een correct overzicht ("3 positief, 1 neutraal_gemengd, 2 negatief... Laatste hertraining: nog nooit" — correct, want de allereerste, HANDMATIGE training via `train_sentiment_classifier.py` schrijft bewust geen `sentiment_hertraining_status.json` weg; dat gebeurt enkel bij een automatische hertraining vanuit `sentiment_classifier.py` zelf).

**Bug #10-disambiguatiekoppeling — ondertussen ✅ VOLLEDIG AFGEROND (26 juli 2026, zie eigen entry #10 hierboven in dit bestand).**

**Bug #9/#24 — ✅ VOLLEDIG AFGEROND (27 juli 2026, zie eigen entry #24 hierboven in dit bestand).**

## ✅ Weerwaarschuwing: episode-logica + IP-locatie-afstandsdrempel (28 juli 2026)

**Twee losse fixes in `weather.py`, allebei live getest in de draaiende daemon met echt weer:**

1. **Opnieuw melden bij weertype-wijziging/terugkeer binnen dezelfde dag.** Was voorheen: max. 1 melding/dag/stad, punt uit. `_al_gemeld_vandaag()`/`_markeer_gemeld()` vervangen door `_is_nieuwe_episode()`/`_markeer_status()` — `weather_history.json` bewaart nu ook `laatste_waarschuwing_tekst` per stad. Een nieuwe episode = de vorige check had geen waarschuwing, of de tekst is anders dan voorheen. Dekt Kevin's scenario: 's ochtends onweer gemeld, 's middags rustig, 's avonds onweer terug → nu terecht opnieuw gemeld.
2. **IP-locatie-afstandsdrempel.** Tijdens het testen van fix 1 bleek ipinfo.io Kevin's locatie soms als "Brugge" te melden terwijl hij in zijn standaardstad Aartrijke zat (~6-8 km verschil, IP-geolocatie is providergebaseerd, geen GPS) — dit gaf 2 bijna-identieke proactieve meldingen na elkaar. Opgelost met `_afstand_km()` (Haversine) + `_get_stad_coordinaten()` (OpenWeatherMap Geocoding-API, zelfde `api_key`): de IP-locatie telt nu enkel als aparte stad als ze verder dan `ZELFDE_PLEK_DREMPEL_KM = 20` van de standaardstad ligt. `get_current_location_city()` blijft bestaan als backwards-compatible wrapper rond de nieuwe `get_current_location()` (die ook coördinaten teruggeeft). Bij API-falen: veilige terugval op de oude naamvergelijking.

Beide volledig symbolisch, geen ML. Zie bijgewerkte "Weather-module"-sectie in `nova_state.md` voor volledige details.

---

## ✅ response_style volledig aangesloten op Layer 4 +_sterkste_associatie()-bugfix (27 juli 2026)

Vervolg op de Layer 6-koppeling van 17 juli 2026 (zie `nova_state.md`, Layer 5-sectie): `response_style` ("kort"/"normaal"/"uitgebreid", berekend door `context_manager.py`) beïnvloedde tot dit punt enkel de TOON van een antwoord (`expression_injector.py` liet emoji's/gestures/uitroeptekens weg bij "kort"). De INHOUD zelf — `response_engine.py`'s `generate()`, die semantic + Layer 1 (word_associations) + Layer 2 (pattern_matcher) combineert — kende `response_style` nog niet, en bouwde bij "kort" dus toch een volledig verrijkt antwoord op dat pas achteraf kaal gemaakt werd.

**`response_engine.py`:** `generate()` kreeg een nieuwe, optionele parameter `response_style: str = "normaal"` (standaardwaarde behoudt exact het oude gedrag voor bestaande aanroepen die de parameter niet meegeven). Bij `response_style == "kort"` slaat `generate()` nu bewust `_sterkste_associatie()` (Layer 1) en `_voeg_timing_hint_toe()` (Layer 2) over, en geeft enkel de kale `"definitie"`-sjabloonzin terug. Bij `"normaal"`/`"uitgebreid"` verandert er niets.

**`intent_router.py`:** vlak vóór de aanroep van `response_engine.generate()` (in de definitie-detectietak) wordt `response_style` nu opgevraagd bij `context_manager` via `self.event_bus.modules.get("context_manager")` — exact hetzelfde ophaalpatroon als `response_pipeline.py`'s al bestaande `_get_response_style()`-helper, inclusief dezelfde try/except-veiligheid en `"normaal"`-fallback als `context_manager` (nog) niet beschikbaar is. Dit resultaat wordt meegegeven aan `generate(word, context_words, response_style=response_style)`.

**Bijvangst tijdens code-review: `_sterkste_associatie()`-bug gevonden en gefixt.** De methode riep `word_assoc.find_related(zoeksleutel, top_k=1)` netjes op in een try/except, maar had daarna geen enkele regel om het resultaat te verwerken — geen leeglijst-check, geen scorevergelijking, geen return. Python viel daardoor altijd stil door naar een impliciete `return None`. Gevolg: de `"met_associatie"`-sjabloonvariant werd sinds Layer 4's afronding (8 juli 2026) NOOIT gebruikt, volledig los van de response_style-koppeling van vandaag — een sluimerende bug van 19 dagen. Opgelost met (via `word_associations.json`'s bevestigde `find_related()`-vorm, een lijst van `(woord, score)`-tuples): `if not related: return None`, dan `woord, score = related[0]`, score vergeleken met `self.MIN_ASSOCIATIE_SCORE` (0.5), en het woord teruggegeven als het erboven zit.

**Live getest (27 juli 2026), volledige keten bevestigd via het `context`-debug-commando en `word_associations.json`:**

- Normale situatie (geen coding-activiteit): "wat is python" → `"python betekent: een programmeertaal Trouwens, dat woord duikt bij jou vaak op samen met 'code'! *kleine glimlach*"` — bevestigt dat de `"met_associatie"`-variant nu ECHT gebruikt wordt (associatie `"code"`, gevonden via de `python#1`-sense-koppeling uit Bug #10, score 0.72 boven de 0.5-drempel), inclusief de volledige Layer 6-flair.
- Tijdens een actieve coding-sessie (bevestigd: `Activiteit: coding (0.2 min)`, `Focus: actief`, `Response-stijl: kort`, score `-4`): exact dezelfde vraag → `"Wat ik weet over 'python': een programmeertaal"` — kale definitie, geen associatie, geen timing-hint, geen flair.

Hiermee is de volledige keten Layer 5 (`context_manager`) → Layer 4 (`response_engine` via `intent_router`) → Layer 6 (`expression_injector`) rond, en is tegelijk een sinds 8 juli sluimerende Layer 1-bug opgelost die zonder deze code-review vermoedelijk nog lang onopgemerkt was gebleven.

---

## ✅ Testsuite: van 5 assertions/21 bestanden naar 70 echte pytest-tests, `SystemExit`-blokkade opgelost + 4 kernmodules gedekt (8 aug 2026)

Startpunt: externe review (Agent Memory Atlas + brede architectuurreview) meldde dat `pytest tests/` crashte met een `SystemExit`, en dat de testsuite breder zwak stond (slechts 5 echte assertions verspreid over 21 bestanden, de rest print-gebaseerde exploratiescripts).

**Basisoorzaak gevonden en opgelost.** Twee configuratieproblemen bleken de eigenlijke blokkade, niet stukke code: (1) ontbrekend `conftest.py` in de project-root, waardoor pytest `modules/` en `core/` niet kon vinden (`ModuleNotFoundError`) — opgelost met een leeg `conftest.py` naast `main.py`; (2) meerdere bestanden waren losse, interactieve of hardware-/netwerk-afhankelijke hulpscripts die toevallig met `test_` begonnen (`sys.exit()`, `input()`, echte webcam/Stockfish/Wikipedia/OpenWeatherMap-calls) — 12 stuks hernoemd naar `manual_*.py`, zodat pytest ze niet langer probeert te verzamelen. Ze blijven gewoon los draaibaar zoals voorheen.

**Fase 1 — 8 bestanden omgebouwd tot echte, geïsoleerde pytest-tests (42 assertions):** `test_fase1.py` t/m `test_fase5.py` (Layer 1 — preprocessing, co-occurrence, PMI, queries, persistentie), `test_memory_fase4_archief.py` (Layer 0 — archief/compress-testdata-opzet), `test_randgeval_fase5.py` (Layer 5 — score-combinatie bij gelijktijdige signalen), `test_weerwaarschuwing.py` (18 scenario's, omgezet naar `@pytest.mark.parametrize`).

**Twee sluimerende bugs boven water gekomen tijdens het herschrijven, allebei in de TESTS zelf, niet in Nova's productiecode:**

1. `WordAssociationsLearner.__init__()` roept altijd `load_from_disk()` aan, ook zonder expliciete `save_path` — de eerste versie van `test_fase2/3/4.py` gaf hierdoor stilzwijgend resultaten uit Kevin's échte, groeiende `data/word_associations.json` terug in plaats van uit de testinteracties zelf.
2. De test-helper `stuur_interactie()` verstuurde events met `event_type: "user:chat"` en `data: {"user_input": ...}`, terwijl `learn_from()` specifiek `event_type == "chat_message"` en `data["text"]` verwacht — elke gesimuleerde interactie werd dus meteen genegeerd. Bleef verborgen zolang bug 1 nog voor schijnbaar geldige resultaten zorgde. Beide gecorrigeerd in alle vier bestanden.

**Fase 2 — drie kernmodules extra gedekt (28 nieuwe assertions), geprioriteerd op risico bij stille regressie, niet op moduleomvang:**

- **`test_tombstone.py` (6 tests) — het tombstone-mechanisme uit punt 26.** Bevestigt het exacte scenario uit dit changelog (`gitaar part_of orkest` → weerleggen → `part_of_chained` wordt `False`), dat `get_relations()` (de centrale doorvoerpijp voor bijna alle reasoning-queries) `rejected` correct negeert op zowel sense- als relatie-niveau, en dat een rejected relatie zichtbaar blijft in `concepts.json` (transparantie-eis). **Beantwoordt bovendien de open vraag uit punt 26 zelf:** `add_sense()`'s deduplicatie-check (regel 188-209) vergelijkt enkel op `definition`-tekst zonder op `status` te filteren — een rejected sense komt daardoor stilzwijgend terug als `confirmed` zodra dezelfde definitie-tekst opnieuw met `source="user"` wordt aangeboden. Dit was een vermoeden, nu een vastgelegd, test-bevestigd feit. Bewust (nog) niet gefixt — Kevin's keuze, 8 augustus 2026 — de test legt het huidige gedrag vast als documentatie zodat een toekomstige wijziging hier bewust tegenaan botst. `add_relation()`'s eigen dedup-check heeft dit probleem niet: die faalt gewoon stil (geeft `False`) zonder de status van een rejected relatie te wijzigen.
- **`test_memory_archivering.py` (7 tests) — `archive_old_events()`/`compress_ancient_events()` zelf.** Vult de TODO uit `test_memory_fase4_archief.py` in: bevestigt niet enkel dat testdata in de juiste tabel komt, maar dat events ook echt van `interactions` naar `interactions_old` verhuizen (>90 dagen), van daar naar een `.jsonl.gz`-archiefbestand (>365 dagen), dat recentere events ongemoeid blijven, dat de data-inhoud correct overkomt, en een volledige levenscyclus-integratietest (recent → gearchiveerd → gecomprimeerd). `MemoryModule`'s achtergrond-onderhoudstimer (`start_maintenance()`) wordt per test netjes gestopt via `_on_shutdown()` in de fixture-teardown.
- **`test_intent_classifier.py` (15 tests) — scikit-learn-classifier (TF-IDF + LogisticRegression), geen LLM.** Eigen, kleine, geïsoleerde trainingsset (16 voorbeelden/4 categorieën) binnen `tmp_path`, losstaand van Kevin's echte 198-voorbeelden-set. Test bewust op EXACTE categorie-voorspelling bij nieuwe (niet-getrainde) zinnen, niet op exacte confidence-cijfers — die laatste zijn gevoeliger voor kleine modelwijzigingen zonder dat het gedrag zelf fout wordt. Bevestigt ook persistentie (een nieuwe instantie laadt het opgeslagen model van schijf i.p.v. blindelings te hertrainen) en dat `predict()` `None` teruggeeft zonder getraind model, i.p.v. te crashen.

**Resultaat:** `pytest tests/ -v` → **70 passed, 0 failed**, in ~4 seconden. Van "5 assertions in 21 bestanden" (externe review, 6 augustus 2026) naar 70 assertions in 9 pytest-bestanden, telkens met `tmp_path`-isolatie zodat geen enkele test Kevin's echte `data/`-bestanden aanraakt.

**Twee kleine, niet-dringende opvolgpunten uit dit traject:** `word_distance()`'s naam/docstring is verwarrend (heet "afstand", gedraagt zich als sterkte-score — hoger getal = sterker verbonden); `cleanup_test_events.py` kan wellicht overbodig worden zodra bevestigd is dat er geen oude `test_event`-rijen meer in de echte `interactions.db` staan.

---

## ✅ Testsuite, ronde 2: `contradiction_checker.py` + `pattern_matcher.py` gedekt (97 tests totaal, 8 aug 2026)

Vervolg op de vorige testsuite-uitbreiding, zelfde risico-gebaseerde aanpak (niet moduleomvang, maar impact bij stille regressie): twee autonome achtergrondmodules toegevoegd die zonder aanroeper vanuit het gesprek zelf beslissingen nemen.

**`test_contradiction_checker.py` (10 tests) — de spam-preventielogica van de tegenstrijdigheid-melder.** Bevestigt: een nieuw conflict wordt gemeld via `layer4_response` met een concreet `weerleg:`-voorstel; een al-gemeld, nog niet opgelost conflict wordt niet elke cyclus opnieuw gemeld; de conflict-sleutel is orde-onafhankelijk (`["dier","meubel"]` en `["meubel","dier"]` geven dezelfde sleutel); een opgelost conflict verdwijnt uit de spam-preventie-state en kan later, als het opnieuw zou opduiken, weer als nieuw gemeld worden; de state wordt correct weggeschreven én herladen na een herstart; `alle_contradicties_nu()` (het debug-commando-pad) toont altijd alles, ongeacht spam-preventie, en wijzigt de state zelf niet; meerdere nieuwe conflicten tegelijk geven één samengevat bericht, geen losse spam. Isolatie via een klein nep-`semantic`-object (enkel `.store.concepts.keys()` en `.find_contradictions()`) i.p.v. een echte concepten-graaf op te bouwen — bewuste, andere isolatiekeuze dan `test_tombstone.py`, omdat hier de spam-preventielogica getest wordt, niet de reasoning-laag zelf.

**`test_pattern_matcher.py` (17 tests) — Layer 2's event-grouping, patroondetectie en anomaliedetectie.** Bevestigt: relevante event_types (`chat_message`, `chat_response`, `topic_detected:*`/`activity_started:*` via voorvoegsel) worden geteld, irrelevante genegeerd; `most_common_hour`/`confidence`/`day_frequency` kloppen bij een gecontroleerd scenario; anomaliedetectie triggert pas bij een sterk genoeg patroon (`MIN_OBSERVATIES_VOOR_ANOMALIE`) én een afwijking van meer dan 4 uur, inclusief het middernacht-randgeval (23u vs 1u = 2 uur verschil, niet 22u) — bevestigd correct; de anomalieën-lijst respecteert zijn maximum; `is_pattern_active()` klopt op het huidige moment (getest tegen `datetime.now()` zelf, niet een hardgecodeerd uur, om de test niet dag-afhankelijk te maken); opslaan/herladen behoudt de patroondata correct, inclusief het herstel van `defaultdict(int)` en integer-sleutels voor uren.

**Eigen fout tijdens het bouwen, direct zichtbaar geworden en gecorrigeerd:** de eerste versie van `test_pattern_matcher.py` overschreef `save_path` pas ná constructie van `PatternMatcher` — maar `__init__()` roept `load_from_disk()` intern al aan, vóór de fixture ooit de kans kreeg om het pad om te leiden. Resultaat: alle 15 van de 17 tests draaiden per ongeluk op Kevin's échte `data/patterns_layer2.json` (61 bestaande patronen, 12 bestaande anomalieën), zichtbaar aan foutmeldingen als `assert 1016 == 1`. Opgelost met `pytest`'s `monkeypatch`-fixture: `PatternMatcher.__init__` wordt voor de duur van elke test tijdelijk vervangen door een kopie die `save_path` al naar `tmp_path` wijst vóórdat `load_from_disk()` draait. Zelfde onderliggende les als bij `ContradictionChecker`: niet elke module heeft een injecteerbaar pad in zijn constructor-parameters (in tegenstelling tot `MemoryModule`/`WordAssociationsLearner`/`ConceptStore`, die dat wél hebben) — dat moet voortaan expliciet gecheckt worden per module, vóórdat een testfixture geschreven wordt, in plaats van aangenomen.

**Resultaat:** `pytest tests/ -v` → **97 passed, 0 failed**, in ~4 seconden.

---

## ✅ Testsuite, ronde 3: `semantic.py` breed gedekt + eigen `main.py`-tests gecontroleerd (148 tests totaal, 8 aug 2026)

Vervolg op ronde 1/2, ditmaal gericht op `semantic.py` zelf: tot dan toe was enkel het tombstone-mechanisme (`test_tombstone.py`) gedekt, terwijl de reasoning-laag, contradictiedetectie, hard-delete-guards en de atomaire opslag nog volledig ongetest waren. Aanleiding: Kevin's vraag of "alles van semantic al een pytest heeft" — antwoord was nee, dus gericht aangevuld in twee delen, plus een losstaande controle van twee testbestanden die Kevin zelf al had laten maken tijdens het oplossen van bug #30.

**`test_reasoning.py` (23 tests) — de resterende `ReasoningEngine`/`RelationEngine`-methodes.** `find_contradictions()` zelf rechtstreeks getest (niet enkel via de aanroeper `contradiction_checker.py`, die met een nep-`semantic`-object werkte en de echte detectielogica dus nooit aanriep): conflict binnen 1 `INCOMPATIBLE_GROUP` wordt herkend, verschillende groepen conflicteren terecht niet met elkaar, 3+ categorieën tegelijk en meerdere aparte groepen tegelijk worden allebei correct afgehandeld, en — belangrijk — een weerlegde `is_a`-relatie triggert geen conflict meer (bevestigt dat `find_contradictions()` via `get_relations()` de tombstone correct doorerft). Daarnaast `is_a_chained()`/`causes_chained()` (dezelfde ketenlogica als het al-geteste `part_of_chained()`, nu voor de twee andere relatietypes, inclusief het cirkel-scenario `a is_a b, b is_a a` en een weerlegde tussenstap die de keten breekt) en `RelationEngine`'s eenvoudige shortcuts (`is_a()`, `get_synonyms()`, `get_antonyms()`, `get_causes()`, `get_instances()`, `get_properties()`, `get_all_relations()`).

**`test_hard_delete_en_atomic_save.py` (14 tests) — twee losse onderdelen.** Deel 1: `hard_delete_sense()`/`hard_delete_relation()`'s guard — bevestigt dat fysiek verwijderen ALTIJD geweigerd wordt (`False`/blijft ongewijzigd bestaan) zolang er niet eerst via `reject_sense()`/`reject_relation()` afgewezen is, dat het na een correcte reject wél werkt, dat er een audit-spoor op concept-niveau achterblijft na verwijdering, en dat hard-delete van 1 relatie de overige relaties van dezelfde sense niet aanraakt. Deel 2: `ConceptStore.save()`'s atomaire schrijflogica (6 augustus 2026-fix) — met `monkeypatch` wordt `os.replace()` kunstmatig laten falen ná een succesvolle write naar het tijdelijke bestand, om te bevestigen dat een bestaand, intact `concepts.json` in dat geval ONGEWIJZIGD blijft staan (de kerngarantie van de atomaire write), dat een gefaalde save() de exception doorgeeft in plaats van te slikken, en dat er geen verweesd `.tmp<pid>`-bestand achterblijft na zowel een succesvolle als een gefaalde poging.

**Losstaande controle: Kevin's eigen `main.py`-testbestanden (12 tests), gebouwd tijdens het oplossen van bug #30 (typewriter/threading race condition).** `test_main_typewriter_lock.py` bewijst het lock-gedrag deterministisch (de lock zelf van buitenaf vasthouden en controleren dat `print_nova_typewriter()` dan écht blokkeert) in plaats van op `time.sleep`-timing te gokken — de juiste aanpak voor een race condition. `test_main_achtergrond_en_response.py` dekt `on_chat_response()` (instant vs. typewriter, het "verse prompt"-mechanisme) en `achtergrond_loop()` (foutafscherming per module, de `aantal_loops % INTERVAL`-gates, met correcte zelf-skips als twee intervallen toevallig gelijk staan). Geverifieerd dat `import main` veilig is voor testisolatie: alles wat echt bijeffecten heeft (ModuleLoader/EventBus opstarten) zit in `main.py` achter `if __name__ == "__main__":`, dus een test-import raakt nooit de echte `data/`-bestanden aan. Geen wijzigingen nodig — beide bestanden waren al correct opgezet.

**Resultaat:** `pytest tests/ -v` → **148 passed, 0 failed**, in ~6 seconden. `semantic.py` is hiermee breed gedekt (tombstone, reasoning-ketens, contradictiedetectie, hard-delete-guards, atomaire opslag) — niet elke regel (sense-splitsing-details, synoniem-toevoeging-varianten), maar wel alle mechanismen met risico op dataverlies of stille regressie.

---

`intent_classifier_roadmap.md` van concept naar volledig werkende, live-geteste ML-fallback naast `intent_router.py`. Nieuwe module `modules/learning/intent_classifier.py` (scikit-learn: TF-IDF + Logistic Regression) — GEEN LLM, kiest enkel een label uit 9 vaste categorieën (greeting, time, weather, chess, self_architecture, identity, math, activity, preference).

**Fase 1-2 — Trainingsdata + classifier gebouwd.** Startset van 108 zinnen (later 172), 12-22 per categorie. `IntentClassifier`-klasse: `predict()`, `retrain()`, `add_training_example()`, `get_stats()`. Eerste tests toonden lage confidence-scores (0.17-0.38) door beperkte trainingsdata — geen bug, verwacht gedrag bij een klein model, structureel verbeterd door de trainingsset stap voor stap uit te breiden (synoniemen voor weather/time/activity die de kernwoorden misten). **Gevonden en opgelost tijdens het testen:** een dataonbalans (chess had per ongeluk 24 voorbeelden i.p.v. 12-22 zoals de andere categorieën) zorgde dat het model bij twijfel systematisch naar chess trok — 2 sterk overlappende zinnen verwijderd, opnieuw gebalanceerd.

**Fase 3 — Integratie in `intent_router.py`'s `route()`, als allerlaatste stap vóór `fallback()`.** Drie confidence-zones (Kevin's keuze): `≥0.70` → direct de categorie afhandelen, `0.30-0.70` (aanvankelijk 0.35, later verlaagd) → `pending_question.set()` + "Bedoel je dat je X?", `<0.30` → loggen naar `data/unmatched_intents.jsonl` (tekst + hoogste_gok + confidence), dan gewoon door naar de bestaande `fallback()`. Nieuwe `_voer_classifier_intent_uit(label)`: chess krijgt een ECHTE actie (checkt `chess_engine.board.is_game_over()` → `intent_chess_new` als de partij voorbij is, anders `intent_chess_board` om het huidige bord te tonen), de overige 8 categorieën krijgen een neutrale bevestigende `chat_response` (de classifier kent geen sub-actie, enkel het onderwerp). Live getest: volledige flow bevestigd inclusief het chess-onderscheid (nieuwe partij vs. bestaand bord na een `/reboot` met 2 al gespeelde zetten).

**Fase 4 — Correctiemechanisme ("nee ik bedoelde X").** Nieuwe `_detecteer_correctie()` (herkent "bedoel(de)"-patroon of, als vangnet, het laatste stuk na een komma; bewust VÓÓR de bestaande `_interpreteer_ja_nee()` gecontroleerd in `_verwerk_pending_antwoord()`, want die laatste heeft een 4-woorden-limiet die een langere correctiezin als "nee dat is het niet, ik bedoel weer" zou missen). Vaste Nederlands-naar-label-mapping (`_CORRECTIE_WOORDEN_NL`) eerst geprobeerd, met de classifier zelf als vangnet voor woorden die er niet in staan — maar ENKEL als die classifier-gok `DREMPEL_CORRECTIE_VANGNET = 0.40` haalt (strenger dan de gewone vraagdrempel, want een los woord scoort onbetrouwbaarder dan een hele zin). Bevestigde correcties gaan naar `data/gecorrigeerde_voorbeelden.jsonl` (apart van `training_data.json`, dat Kevins schone basisset blijft) en voeren meteen de juiste actie alsnog uit. Correctiewoorden die ook de classifier niet vertrouwt gaan naar het nieuwe `data/onbekende_correcties.jsonl` (hint-lijst voor mogelijke toekomstige categorieën, bv. "koken"/"filosoferen"), i.p.v. blind het dichtstbijzijnde bestaande label te accepteren. **Tussentijdse bug gevonden en gefixt tijdens het bouwen:** een te-grote zoek/vervang-bewerking verwijderde per ongeluk de volledige `_probeer_intent_classifier()`-methode (zelfde risicopatroon als changelog-bug #22) — opgevangen doordat een lokale testomgeving (gesimuleerde EventBus) dit meteen als `AttributeError` toonde vóór het bestand naar Kevin ging. Live getest met alle drie de correctie-varianten ("nee ik bedoelde weer", "neen, weer", "nee dat is het niet, ik bedoel weer") plus het onbekend-woord-pad ("filosoferen").

**Fase 5 — Periodieke hertraining.** Nieuwe `retrain_vanuit_bestanden()`: combineert `training_data.json` + `gecorrigeerde_voorbeelden.jsonl` LOKAAL in het geheugen vlak vóór het trainen, en zet `self.voorbeelden` daarna altijd terug naar de schone basisset (ook bij een falende training, via `try/finally`) — `training_data.json` op schijf wordt dus NOOIT door correcties vervuild. `main.py`: nieuwe `INTENT_CLASSIFIER_RETRAIN_INTERVAL_MINUTEN = 240` (4 uur, Kevin's keuze — dekt de nacht vanzelf mee bij 24/7-gebruik) + een blok in `achtergrond_loop()`, zelfde `aantal_loops % INTERVAL == 0`-patroon als het bestaande `emergence_engine`-blok. Live bevestigd: de achtergrondlus triggerde dit spontaan tijdens een testsessie (172 → 173 voorbeelden).

**Fase 6 — Leren uit Layer 0 (`memory.py`).** `intent_router.py`'s `_emit_topic(naam, bron="detect")` kreeg een nieuwe parameter — de twee centrale aanroepen in `route()`'s `_intent_tabel_deel1`/`_deel2`-lussen dekken hiermee automatisch ALLE bestaande `detect_*()`-matches (geen van de 15+ methodes zelf hoefde aangepast), enkel de twee classifier-aanroepen in `_voer_classifier_intent_uit()` kregen expliciet `bron="classifier"`. Nieuwe `_haal_layer0_voorbeelden_op()`: doorzoekt `memory.query()` op `raw_user_message` + `topic_detected:*`-paren, gebruikt ENKEL `bron="detect"`-matches (nooit classifier-eigen gokken — zelfbevestigend-leren-risico). **Koppellogica herzien tijdens het testen:** een eerste, tijd-gebaseerde versie (vaste marge van 2 seconden tussen bericht en topic-event) faalde in de praktijk toen de achtergrondthread (vermoedelijk de webcam-gebonden `presence_detector.py`) de hoofdthread via Python's GIL >2 sec vertraagde. Herbouwd naar volgorde-gebaseerd: een chronologische tijdlijn van alle berichten+topic-events samen, een bericht wordt enkel gekoppeld als het ALLEREERSTVOLGENDE event in die tijdlijn precies zijn eigen topic-event is — 2+ berichten na elkaar zonder tussenliggend topic-event worden ALLEMAAL verworpen (liever een voorbeeld missen dan fout koppelen). Werkt hierdoor correct ongeacht hoe traag een toekomstige achtergrondtaak ooit wordt. Onthoudt `metadata["laatste_layer0_scan"]` zodat dezelfde berichten nooit dubbel meegeteld worden. Nieuw, puur-ter-inzage logbestand `data/layer0_gebruikt.jsonl` (nooit door Nova zelf ingelezen) toont exact welke Layer 0-voorbeelden bij elke hertraining gebruikt werden.

**Nieuwe debug-commando's** (`modules/debug/debug_commands.py` + `modules/help/topics/debug.py`): `intent debug` (stats-overzicht), `intent test <zin>` (rechtstreeks testen, buiten de normale flow om), `intent retrain` (forceert `retrain_vanuit_bestanden()` handmatig, i.p.v. op de 4-uur-cyclus te wachten).

**Volledig live end-to-end bevestigd (28 juli 2026):** van een spontane classifier-vraag ("zin om te gaan schaken" → "Bedoel je dat je schaken?"), via een bevestigde correctie (→ weather, opgeslagen in `gecorrigeerde_voorbeelden.jsonl`), tot de automatische hertraining die dat meeneemt, tot een Layer 0-voorbeeld ("wat is het weer" → weather via `detect_weather()`) dat via `intent retrain` zichtbaar in `layer0_gebruikt.jsonl` terechtkwam. Zie bijgewerkte `intent_classifier.py`-rij in `nova_state.md` voor de volledige technische samenvatting.

---

## ✅ Schaak-zet-evaluatie gebouwd en volledig aangesloten op layer4_response (29 juli 2026)

Laatste losse eindje uit `nova_state.md`'s `layer4_response`-sectie opgelost: schaken bleef daar sinds 11 juli 2026 bewust op `chat_response` staan, in afwachting van verdere uitbreidingen aan `chess_engine.py`. Nieuwe zet-evaluatie-functionaliteit gebouwd, en de knoop doorgehakt: enkel het inhoudelijke zet-commentaar gaat voortaan via `layer4_response`, de gestructureerde output (bord, materiaal, statistieken) blijft bewust op `chat_response` staan — precies de vraag die destijds openstond, nu beantwoord.

**Zet-evaluatie — 100% symbolisch via Stockfish' eigen centipawn-score, GEEN ML/LLM.** Nieuwe `evalueer_speler_zet()` in `chess_engine.py` vergelijkt Stockfish' evaluatie van de stelling vóór en ná elke speler-zet (vanuit Kevins perspectief). Gebruikt een aparte, VASTE `EVAL_ANALYSE_TIJD = 0.3` — bewust losgekoppeld van `self.think_time`, die automatisch mee opschuift met Kevins win/verlies-streak (`_pas_niveau_aan()`) en dus niets zegt over hoe lang een evaluatie zou moeten duren; zonder deze ontkoppeling zou de evaluatie bij een hoge `think_time` (bv. 10s op skill 20) de partij onnodig vertragen naarmate Kevin beter speelt.

**6 categorieën**, elk met een eigen drempel op het centipawn-verschil: uitstekend (≥150 cp winst), sterk (winst tot 150), neutraal (klein verlies <50, blijft meestal stil op `EVAL_KANS_NEUTRAAL_TOCH_SPREKEN = 0.15` na), twijfelachtig (50-150 verlies), blunder (≥150 verlies), en mat_dreigt (Stockfish ziet `mate in -X` na de zet). Bij twijfelachtig/blunder toont Nova ook Stockfish' eigen beste-zet-suggestie (`beste_zet_voor`, uit de voor-analyse) in leesbare vorm. Bij mat_dreigt wordt bewust GEEN "had moeten"-suggestie getoond; in plaats daarvan berekent een aparte, DERDE Stockfish-analyse (op de stelling ná Nova's tegenzet) een "redding nu"-suggestie — wat Kevin op dit moment nog kan doen om te pareren. Beide zinnen worden samengevoegd tot één natuurlijk bericht i.p.v. twee losse meldingen na elkaar (Kevins expliciete voorkeur tijdens het ontwerp: twee suggesties na elkaar in een gespannen moment voelt als ruis).

**Bewust NIET gebouwd: uitleg WAAROM een zet beter is.** Enkel dát een zet goed/twijfelachtig/fout was, en welke zet beter zou zijn geweest (in UCI/leesbare vorm) — geen stelling-redenering ("dit dekt je koning en opent een aanval op de dame"). Dat vereist ofwel een apart, groot symbolisch patroonherkenningssysteem, ofwel een LLM — beide bewust buiten scope gehouden, expliciet besproken en afgewezen tijdens het ontwerp.

**Sjabloonvariatie uitgebreid naar opening+midden+afsluiting (Kevins expliciete verzoek, "zelfde toestand als de rest").** Nieuwe gedeelde helper `_bouw_zin(opening_lijst, midden_lijst, afsluiting_lijst, **format_kwargs)` combineert willekeurig 1 item uit elke lijst — zelfde grondpatroon als `conversation_engine.py`'s bestaande OPENINGEN/AFSLUITINGEN, hier met een extra middendeel voor meer variatie (bv. 5×5×3 = 75 mogelijke zinnen per categorie i.p.v. de vroegere 3-5 vaste exemplaren). Toegepast op alle 8 nieuwe evaluatie-categorieën ÉN retroactief op de 5 bestaande, tot dan toe volledig vaste sjabloonlijsten (`_sjablonen_schaak_melding`, `_sjablonen_zet_melding`, `_sjablonen_winst`, `_sjablonen_verlies`, `_sjablonen_gelijkspel` → elk omgezet naar hun eigen opening/midden/afsluiting-drieluik).

**`uci_to_leesbaar()` uitgebreid met een optioneel `bord`-argument en twee losse bugs gefixt tijdens live testen:**

1. **Verkeerd bord voor de betere-zet-suggestie.** De eerste versie gebruikte altijd `self.board` (de huidige stelling), maar `beste_zet_voor` hoort bij de stelling VÓÓR Kevins zet — dit gaf een keer een zet terug die vanuit het verkeerde perspectief correct leek maar in werkelijkheid een andere kleur/stelling betrof. Opgelost door `stelling_voor` expliciet door te geven aan `_bouw_evaluatie()`, en `uci_to_leesbaar()` een `bord`-parameter te geven die zowel voor een AL gespeelde zet (stuk staat op `to_square`) als een NOG NIET gespeelde suggestie (stuk staat op `from_square`) correct werkt.
2. **Slagzetten niet vermeld.** Live test (29 juli 2026) toonde "Zonet speelde je paard naar c7 -- ik speel paard naar c7 (d5c7)" — verwarrend, want het leek of beide zetten identiek waren terwijl Nova's zet in werkelijkheid Kevins paard op c7 SLOEG. `uci_to_leesbaar()` detecteert nu via `board.is_capture()` (op het bord van vóór de zet, met een tijdelijke pop/push als de zet al gespeeld is) of het een slagzet betreft, en toont dan "slaat op" i.p.v. "naar". Bijkomende, gerelateerde fix: Nova's eigen zet-melding gebruikte voorheen `move_text` (de RAUWE tekst die Kevin typte, bv. een natuurlijke-taal-zin) i.p.v. een correcte leesbare vertaling van de effectief gespeelde zet — nu vastgelegd als `move_leesbaar = self.uci_to_leesbaar(move)` direct na het spelen van Kevins zet, vóór Nova's tegenzet het bord verandert.
3. **SAN vs. UCI-notatie tussen haakjes.** Aanvankelijk toonde de suggestie de korte SAN-notatie (bv. "(c4)" voor een pionzet) — technisch correct schaaknotatie, maar als los tekstfragment zonder bord ernaast verwarrend/onvolledig (Kevins feedback: "de tekst '(c4)' zelf oogt raar/onvolledig"). Vervangen door altijd de volledige UCI-notatie (bv. "(c2c4)") tussen haakjes, ondubbelzinnig ook zonder bord erbij.

**Nieuwe intent `chess_evaluation_query`** (`intent_router.py`, binnen bestaande `detect_chess()` zodat de verplichte `_emit_topic("chess")` automatisch meegaat) herkent vragen als "waarom was dat een blunder?"/"wat had ik beter kunnen doen?" en roept `chess_engine.py`'s nieuwe `handle_evaluation_query()` aan — herhaalt gewoon de laatst opgeslagen evaluatie (`self.laatste_zet_evaluatie`) inclusief betere-zet-suggestie, verzint GEEN nieuwe uitleg.

**Live volledig getest (29 juli 2026):** normale openingszetten (meestal terecht stil), een sterke/uitstekende zet, een twijfelachtige zet (paard b5, categorie correct + betere-zet-suggestie in leesbare vorm), een echte blunder (koning naar e3, midden-bordkoning) gevolgd door schaak van zwart — en de vraag-achteraf-flow ("waarom was dat een blunder?" → herhaalt correct de opgeslagen evaluatie). Alles via `layer4_response`, bevestigd met warme flair (`*kleine glimlach*`) in de output. Kevin: "alles staat gelinkt ook met layer4 enzo... voor mij is hij af."

---

## ✅ Intent Classifier — 10e categorie toegevoegd (chess_evaluation), 2 bugs gevonden en gefixt tijdens live testen (29 juli 2026)

Kevin's nieuwe `chess_evaluation_query`-intent (zie sectie hierboven) kreeg ook een plek in de Intent Classifier, als 10e categorie naast de bestaande 9 uit gisteren. 15 nieuwe trainingsvoorbeelden (varianten van `eval_vraag_phrases`, bv. "waarom was dat een blunder", "wat had ik beter kunnen doen"), plus de twee bijhorende mappings (`_CLASSIFIER_LABEL_NL`/`_CORRECTIE_WOORDEN_NL`) en een nieuwe actie-tak in `_voer_classifier_intent_uit()` die `intent_chess_evaluation_query` publiceert.

**Bug 1 — Layer 0 leerde het verkeerde label voor evaluatie-vragen.** Kevin merkte via `layer0_gebruikt.jsonl` op dat `"waarom was dat een blunder"` gelabeld werd als `chess` i.p.v. `chess_evaluation`. Oorzaak: de intent-tabel in `route()` koppelt één VASTE topic-naam aan de hele `detect_chess()`-functie, ongeacht welke interne tak (gewone zet, nieuwe partij, evaluatie-vraag) matchte. Opgelost met een nieuwe `self._topic_al_ge_emit`-vlag: `detect_chess()`'s evaluatie-tak emit nu ZELF het specifiekere `chess_evaluation`-topic (met `bron="detect"`) en zet de vlag, waarna de centrale lus haar eigen, generieke emit overslaat. Dit mechanisme is generiek genoeg voor toekomstige categorieën met vergelijkbare interne sub-takken, niet enkel voor dit ene geval. Live bevestigd: dezelfde zin kwam na de fix correct als `chess_evaluation` in `layer0_gebruikt.jsonl` terecht.

**Bug 2 — Kromme Nederlandse zinnen bij classifier-vraag/bevestiging.** Met slechts 15 voorbeelden scoorde `chess_evaluation` aanvankelijk net onder de vraagdrempel (0.27-0.29); 5 extra, gerichte voorbeelden (deels de eigen testzinnen als "gecorrigeerd" toegevoegd — zelfde patroon als bij chess gisteren) brachten de confidence naar 0.36, ruim boven de 0.30-drempel. Dat onthulde een grammaticaal probleem: de bestaande, ÉÉN gedeelde `_CLASSIFIER_LABEL_NL`-mapping werd hergebruikt in twee verschillende zinsconstructies ("Bedoel je dat je {label}?" vs. "Oké, dus je wil {label}."), die elk een andere werkwoordsvervoeging vereisen ("je WEET" vs. "je wil WETEN") — bij `chess_evaluation` gaf dit een kromme zin ("Bedoel je dat je weten..."). Structureel opgelost (i.p.v. enkel deze ene categorie te patchen) met TWEE aparte mappings: `_CLASSIFIER_LABEL_NL_VRAAG` en `_CLASSIFIER_LABEL_NL_BEVESTIGING`, elk met een grammaticaal juiste tekst per categorie. Alle 10 categorieën × 2 zinsvormen (20 combinaties) nagelopen en getest.

**Bewust NIET gebouwd: een echte actie bij bevestigde `chess_evaluation`.** In tegenstelling tot `chess` zelf (die wél een concrete actie krijgt — bord tonen/nieuwe partij) publiceert een bevestigde `chess_evaluation`-classifier-gok voorlopig enkel de neutrale bevestigende tekst, geen `intent_chess_evaluation_query`-event. Kevin's expliciete keuze: eerst een generiek mechanisme ontwerpen waarbij ELKE categorie een gekoppelde actie kan hebben (i.p.v. opnieuw een aparte, hardcoded `if label == "...":`-tak toe te voegen zoals bij chess), zie nieuwe sectie "💡 Idee (nog niet ingepland): generieke actie-koppeling per Intent Classifier-categorie" in `nova_state.md`.

**Live end-to-end bevestigd (29 juli 2026):** spontane classifier-vraag op een net-anders-geformuleerde evaluatie-vraag ("was die zet nu eigenlijk wel verstandig" → "Bedoel je dat je wil weten wat er mis ging met een zet?" → bevestigd), en de Layer 0-koppeling met het correcte label ná de bugfix.

---

## ✅ Generieke actie-koppeling per Intent Classifier-categorie (30-31 juli 2026)

Vervolg op het idee dat op 29 juli in `nova_state.md` genoteerd stond (zie sectie hierboven, "Bewust NIET gebouwd: een echte actie bij bevestigde `chess_evaluation`"). Kevin wilde meteen het volledige generieke systeem, inclusief een oplossing voor het sub-actie-vraagstuk (categorieën zoals `chess` waarbij de classifier zelf niet weet welke sub-actie bedoeld is, in tegenstelling tot "kale" categorieën zoals `chess_evaluation` met één vast event).

**Ontwerp, na inspectie van alle 8 overige `detect_*()`-methodes:** bleek dat van de 10 categorieën er in de praktijk maar 1 (`chess`) een écht sub-actie-probleem heeft — de overige 9 zijn stuk voor stuk "kaal" (één label hoort bij precies één actie, of heeft momenteel nog geen actie). Voor `chess` blijft de sub-keuze (nieuwe partij vs. bord tonen) in Python-logica staan (`is_game_over()`-check), enkel verplaatst naar een generiek register — geen aparte sub-labels aan de classifier zelf toegevoegd.

**Nieuw in `intent_router.py`:**

- **`_CLASSIFIER_ACTIE_REGISTER`** — dictionary `label -> functie(self, text)`, direct na `_CLASSIFIER_LABEL_NL_BEVESTIGING`. Elke functie krijgt de ORIGINELE tekst mee en publiceert zelf het juiste event, net als de bestaande `detect_*()`-tegenhangers.
- **`_actie_chess_classifier(self, text)`** — exact dezelfde `partij_voorbij`-logica die voorheen hardcoded in `_voer_classifier_intent_uit()` stond, nu een losse functie in het register.
- **`_actie_greeting_classifier(self, text)`** — publiceert `intent_greeting` met `_get_sender_name()`.
- Drie kale lambda's in het register: `chess_evaluation` → `intent_chess_evaluation_query`, `weather` → `intent_weather` (met `text`), `time` → `intent_time_query` (met `text`).
- **`_voer_classifier_intent_uit(self, label, text="")`** herschreven: zoekt `label` op in het register; gevonden → voert de bijhorende functie uit + `_emit_topic(label, bron="classifier")`; niet gevonden → ongewijzigd oud gedrag (neutrale bevestigende chat_response). Kreeg een nieuwe `text`-parameter (met veilige lege-string-default), nodig voor `weather`/`time` die de tekst doorgeven in hun payload.
- Drie aanroepplekken aangepast om `text` mee te geven: de directe-confidence-tak in `_probeer_intent_classifier()`, de correctie-flow in `_verwerk_correctie()` (gebruikt `originele_tekst`, al beschikbaar), en `_on_classifier_pending_answered()` (haalt de tekst op uit `self._laatste_classifier_vraag`, aangezien `pending_question.py`'s eigen payload de tekst niet meegeeft).

**Bewust NIET in het register — blijven op de oude neutrale bevestigingstekst:**

- `identity` / `self_architecture` — vereisen een `sub_intent` uit resp. ~20 en meerdere vaste opties (who/age/is_ai/geheugen/denken/...), niet af te leiden uit de brede classifier-categorie. Een gok hier zou een verzonnen sub_intent betekenen — precies het "doen alsof iets betrouwbaar symbolisch is terwijl het eigenlijk gokken is"-patroon dat vermeden moet worden. Mogelijk vervolgpunt, Kevin's woorden: "als die klaar is mss groep b (identity en self_architecture)".
- `activity` — vereist de letterlijke activiteitsnaam UIT de tekst gehaald ("ik ga koken" → "koken"); bij een classifier-gok niet zeker dat die naam er herkenbaar in staat.
- `math` — module zelf nog niet af (Kevin, 30 juli 2026), bewust buiten scope.
- `preference` — heeft al een eigen gespecialiseerde classifier (`sentiment_classifier.py`) voor de nuance; koppeling met dit register is een apart te bekijken vraagstuk, geen "kan niet".

**Trainingsdata aangevuld (31 juli 2026):** tijdens het live testen bleken enkele natuurlijke, on-topic zinnen te laag te scoren om zelfs de twijfel-drempel te halen (`"hoeveel uur is het al"`, `"zou ik een paraplu nodig hebben"`, plus twee chess/chess_evaluation-varianten). Via `unmatched_intents.jsonl` (de bestaande hint-log) nagekeken en 4 nieuwe voorbeelden toegevoegd aan `training_data.json` (2 zaten er, bleek achteraf, al in via een eerdere sessie). Bewust NIET toegevoegd: een handvol duidelijke ruis in dezelfde log (`"Jij: hallo"` — logging-artefact met promptprefix, `"type data\layer0_gebruikt.jsonl"` — debug-commando, en vier korte onbekende woorden die allemaal toevallig exact naar `math` met confidence 0.1349 gokten — bevestigd als het verwachte "plat/laag over de hele lijn"-gedrag bij een compleet onbekende korte zin, geen echt gat in de `math`-trainingsdata). Kevin bevestigde dat de eerste groep test-artefacten waren uit de implementatiefase van de classifier zelf (28 juli), geen actie nodig. Na `intent retrain`: 198 voorbeelden gebruikt (196 basis + 2 automatisch via Layer 0 opgepikt), model succesvol herladen.

**Live end-to-end getest (31 juli 2026), stuk voor stuk via de classifier-twijfelroute (niet via de bestaande `detect_*()`-patronen):**

- **weather:** "is het buiten aangenaam" → twijfel (0.58) → bevestigd → een echt, actueel weerantwoord (temperatuur, luchtvochtigheid, wind, zon op/onder) i.p.v. de oude generieke bevestigingstekst.
- **chess_evaluation:** "was dat nou wel de juiste keuze" → twijfel (0.38) → bevestigd → `chess_engine.py`'s `handle_evaluation_query()` reageert correct ("Ik heb nog geen zet-evaluatie klaarstaan" — geen bug, er was simpelweg nog geen zet gespeeld in de sessie).
- **chess (bord-tak):** "heb je zin om te schaken" → twijfel (0.39) → bevestigd → toont het bord van de lopende, 12-zetten-diepe partij (correcte keuze, want `is_game_over()` was `False`).
- **chess (nieuwe-partij-tak):** niet apart live getest — vereist een reeds AFGELOPEN partij op het moment van de classifier-zin, wat niet haalbaar bleek zonder een partij kunstmatig tot mat te forceren (geen mat-in-2 vindbaar vanuit de toen actieve stand). Risico ingeschat als laag: dezelfde `if/else` als de al-bevestigde bord-tak, ongewijzigde logica, enkel verplaatst.
- **time / greeting via de register-functies zelf:** niet apart live getest (elke testzin raakte toevallig een bestaand `detect_*()`-patroon, of scoorde te laag om de classifier-twijfelzone te bereiken — een apart, secundair signaal dat `time`/`greeting`'s trainingsdata dunner is dan de andere categorieën, geen bug in dit werkpunt). Code-pad is identiek aan het bevestigde `weather`-pad (zelfde lambda-vorm in het register), dus risico laag.

**Bijvangst tijdens het testen (geen bug, ter info):** `microlearning.py` (Layer 6, volledig los systeem) hertraint automatisch zodra 20 nieuwe twijfelgevallen zich opstapelen, en test de nieuwe modelversie tegen een ijkpunt vóór ze die actief maakt — bevestigd als bedoeld gedrag (Kevin): voorkomt dat losse woorden als "ja"/"nee"/"ok" per ongeluk een verkeerde emotie triggeren, en beschermt tegen drift.

---

## ✅ identity / self_architecture-sub_intent bij classifier-fallback — overwogen en afgesloten, geen actie nodig (31 juli 2026)

Vervolg op het vorige werkpunt (generieke actie-koppeling) — daar bleven `identity`/`self_architecture` bewust buiten het `_CLASSIFIER_ACTIE_REGISTER`, omdat beide een verplichte `sub_intent` (resp. `topic`) nodig hebben die de classifier zelf niet meegeeft (enkel het brede label, geen sub-informatie).

**Route A overwogen — classifier zelf laten leren welke sub_intent bedoeld is.** Zou betekenen: de 2 brede categorieën opsplitsen in 21 (`identity`) + 5 (`self_architecture`) = 26 aparte classifier-labels, elk met ~10-15 eigen trainingsvoorbeelden (~260-390 nieuwe zinnen in totaal). Bevestigd als disproportioneel: brengt het totaal aantal categorieën van 10 naar 34, introduceert een structureel data-onbalans-probleem (sommige sub_intents zoals `can_grow` hebben taalkundig weinig natuurlijke variatie, kunnen dus nooit dezelfde datadiepte krijgen als bv. `who`), verhoogt het risico op onderlinge verwisseling tussen semantisch dichtbij elkaar liggende sub_intents (`character`/`who`/`what_are_you`), en creëert TWEE parallelle bronnen van waarheid (de bestaande patroon-dictionaries in `detect_identity_question()`/`detect_self_architecture()` ÉN een aparte trainingsdata-set) die synchroon gehouden moeten worden bij elke toekomstige nieuwe sub_intent. Afgewezen als niet in verhouding tot het probleem.

**Route B ontworpen — losse woord-overlap-check achteraf, op de bestaande patroon-dictionaries.** Idee: bij een bevestigde classifier-gok op `identity`/`self_architecture`, de originele tekst opnieuw vergelijken met `identity_patronen`/`architectuur_patronen` (al bestaand in `intent_router.py`), maar via woord-overlap i.p.v. exacte substring-match (exact matchen kan per definitie nooit iets vinden op dit punt, want dat had `detect_identity_question()` zelf al afgehandeld vóór de classifier ooit aan de beurt komt). Getest met een minimumdrempel (≥2 gedeelde betekenisvolle woorden, geen gelijke stand toegestaan) op een reeks voorbeeldzinnen: werkte goed bij langere, woordrijke patroonzinnen (`"wat doe je graag in je vrije tijd"` → `hobbies`, `"waar hou je van"` → `likes`), maar faalde structureel bij korte patroonzinnen met maar 1-2 inhoudswoorden na stopwoordfilter (`"ben jij nou een echte robot"` → geen match, ondanks dat "robot" letterlijk in de `is_ai`-patronen staat — de enige patroonzin "ben jij een robot" houdt na filtering nog maar dat ene woord over, dus overlap 1, onder de drempel). Een lagere drempel (1) bleek onbetrouwbaar: gaf bij semantisch dichtbij elkaar liggende sub_intents (`who` vs. `is_human` bij "wie ben jij nou echt") een quasi-willekeurige winnaar op basis van toevallige dictionary-volgorde.

**Beslissing: geen van beide routes bouwen.** Bij nader inzien is het probleem dat dit werkpunt probeert op te lossen, hier eigenlijk geen probleem: in tegenstelling tot `weather`/`chess`/`chess_evaluation` (waar de bestaande neutrale bevestigingstekst "zeg maar wat je precies bedoelt" een beetje krom aanvoelt omdat de vraag al duidelijk genoeg was om een echt antwoord te verdienen) is diezelfde tekst bij `identity`/`self_architecture` juist het natuurlijke, passende antwoord — een classifier-fallback op deze categorieën betekent per definitie dat de vraag te vaag/atypisch geformuleerd was om een specifiek sub-antwoord te verdienen, dus om verduidelijking vragen is precies het juiste gedrag, geen tekortkoming die opgelost moet worden. Kevin: "mss hebben we dit alles niet nodig voor self_architecture en identity". Bewust afgesloten zonder codewijziging — `identity`/`self_architecture` blijven definitief op de bestaande neutrale bevestigingstekst, geen openstaand vervolgpunt meer.

## ✅ Nieuwe module: concept_overview.py — "wat weet je allemaal over X" (1 augustus 2026)

Nieuwe brainwave van Kevin tijdens het testen van bug #27's "andere betekenissen"-flow: een manier om ALLES wat Nova over een woord weet in één keer op te vragen — alle senses, alle relaties, alle voorbeeldzinnen — in plaats van steeds één definitie per keer.

**Ontwerpkeuze vooraf:** puur presentatielogica, geen nieuwe dataverzameling nodig — alles staat al in `concepts.json`, opvraagbaar via de bestaande `SemanticConceptsModule.export_concept()`-API (dezelfde methode die `wikipedia_teacher.py`'s `_teach_word()` en de bug #27-vervolgfix al gebruiken). 100% symbolisch, geen Wikipedia-aanroep, geen ML.

**Gekozen presentatiestijl:** kort overzicht + aanbod om door te vragen, i.p.v. alles in één keer uitschrijven — bewuste keuze van Kevin, want een woord als "fiets" heeft 13 relaties in 1 sense, wat met Nova's typewriter-effect een onleesbaar lange boodschap zou geven.

**Nieuw bestand `modules/knowledge/concept_overview.py`** (automatisch opgepikt door `module_loader.py`'s dynamische scan, net als `wikipedia_teacher.py` — geen wijziging aan `module_loader.py` nodig):

- `_bouw_kort_overzicht()`: per sense enkel de definitie + een telling van relaties/voorbeelden (bv. "(13 relaties, 2 voorbeeldzinnen)"), geen volledige uitsplitsing.
- `_bouw_detail_voor_sense()` / `_bouw_volledig_detail()`: de volledige detailweergave — relaties GEGROEPEERD per relatietype (zodat 13 losse `has_part`-relaties samen op 1 regel staan i.p.v. 13 losse regels), plus voorbeeldzinnen, bron en zekerheid per sense.
- Nieuwe `self._pending_overview`-state (zelfde patroon als `wikipedia_teacher.py`'s `_pending_wiki_choice`): onthoudt welk woord getoond is, zodat een kort vervolgantwoord ("ja", of een sense-nummer) zonder het woord te herhalen begrepen wordt. Bewust EIGEN, lichte state i.p.v. het generieke `pending_question`-systeem (dat is voor simpele ja/nee-reacties, niet voor dit "ja OF een nummer"-patroon).
- Publiceert bewust `chat_response`, niet `layer4_response` — zelfde reden als `wikipedia_teacher.py`: technische relatie-/bronlijsten blijven scanbaarder zonder Nova's tone-pipeline/emoji's. Expliciet nagevraagd en bevestigd door Kevin (zie ook de precisering toegevoegd aan `nova_state.md`'s Layer 4-sectie, want de bestaande tekst daar suggereerde ten onrechte dat "wiki" al via `layer4_response` liep).

**`intent_router.py`**: nieuwe vraagzin-detectie in `detect_definition()` ("wat weet je allemaal over X" / "wat weet je over X" / "vertel (me) alles over X"), publiceert `intent_concept_overview`. In tegenstelling tot de bug #27-vervolgflow (die `_laatste_definitie_woord` als fallback gebruikt) moet het woord hier ALTIJD expliciet genoemd worden — geen zinvolle "vorig woord"-fallback, want deze vraag hoeft niet per se over het laatst opgezochte woord te gaan. Nieuwe pending-check `-1D` toegevoegd in `route()` (vóór de generieke sense-choice), zelfde voorrangsprincipe als de bestaande `-1B`/`-1C`-checks.

Live getest, alle scenario's correct: kort overzicht tonen (2 senses voor "fysica", met relatie-/voorbeeldtelling); "ja" → volledige detail van alle senses; opnieuw de vraag, dan een specifiek nummer ("2") → detail van enkel die sense; een ongeldig nummer ("33") → nette foutmelding, geen crash. Geen conflicten met de bestaande pending-systemen (`_pending_wiki_choice`, sense-voorkeur) opgemerkt tijdens het testen.

**Vervolgfix, zelfde dag (1 augustus 2026) — Layer 2-topics voor de twee nieuwe vraagtypes.** Kevin merkte op dat "zijn er nog andere betekenissen" en "wat weet je allemaal over X" niet in `patterns_layer2.json` verschenen. Oorzaak: beide vragen matchen via `detect_definition()`, en `route()`'s vaste stap-8-afhandeling emit daarna altijd het generieke `definitie_<woord>` (gebaseerd op `_laatste_definitie_woord`) — de twee nieuwe takken lieten dat attribuut ongewijzigd, dus liftten stilzwijgend mee op het topic van de VORIGE, gewone definitievraag, zonder een eigen, herkenbaar spoor voor Layer 2. Opgelost naar het bestaande `_topic_al_ge_emit`-vlagpatroon (hetzelfde mechanisme dat `detect_chess()`'s `chess_evaluation`-tak al gebruikt): beide nieuwe takken in `detect_definition()` emitten nu zelf hun eigen, specifieke topic (`andere_betekenis_<woord>` resp. `concept_overview_<woord>`) en zetten de vlag, en `route()`'s stap-8-afhandeling controleert die vlag nu ook (was voorheen de enige van de drie `_emit_topic()`-aanroepplekken die dat nog niet deed — de twee intent-tabellen deden dit al correct). Live bevestigd via `patterns_layer2.json`: `topic_detected:andere_betekenis_fysica` en `topic_detected:concept_overview_fysica` staan er nu apart in, elk met `total: 1` (geen dubbeltelling), terwijl `topic_detected:definitie_fysica` ongewijzigd bleef staan op zijn oude waarde (geen vervuiling van het bestaande topic).

---

## ✅ preference-koppeling aan Intent Classifier via tussenvraag (4 augustus 2026)

Vervolg op het generieke actie-koppelingswerkpunt (30-31 juli 2026) — daar bleef `preference` bewust buiten `_CLASSIFIER_ACTIE_REGISTER`, als "apart te bekijken vraagstuk" (in tegenstelling tot `identity`/`self_architecture`, die uiteindelijk NIET gebouwd werden — zie eigen sectie hierboven).

**Aanleiding:** Kevin's vraag of preference via de classifier "gewoon" doorgegeven kon worden aan `sentiment_classifier.py`. Concreet getest op de zin "ik vind koffie eigenlijk wel oké maar niet top": `_ontleed_voorkeur_zin()` (de regex die `detect_preference()` gebruikt) gaf hierop `('positief', None)` terug — geen van de vaste woordgroepen (`"ik hou van "`, `"ik vind leuk "`, ...) matcht letterlijk. Bevestigd: nog eens dezelfde regex op dezelfde tekst loslaten via de classifier-route kan onmogelijk een ander resultaat geven (deterministische functie, zelfde input). Dat leek dus aanvankelijk hetzelfde soort doodlopende straat als bij `identity`/`self_architecture`.

**Omslagpunt: `sentiment_uncertain.jsonl` bekeken (op Kevin's initiatief), en dat bleek iets anders te bevatten dan verwacht.** In tegenstelling tot de Intent Classifier's `unmatched_intents.jsonl` (zinnen zonder enig gevonden label/woord), bevat dit bestand zinnen waar `_ontleed_voorkeur_zin()` wél al een woord vond (bv. "ik hou van koffie maar het is niet mijn favoriet" → woord "koffie", regex-sentiment "positief"), en enkel `sentiment_classifier.py`'s NUANCE-inschatting (positief/neutraal_gemengd/negatief) onzeker was (marge < `MARGE_DREMPEL`). Dat is een fundamenteel ander scenario dan het extractie-probleem: hertraining hierop is legitiem en gebeurt al automatisch (`HERTRAINING_DREMPEL = 15` in `sentiment_classifier.py`) — maar dit lost niet het gemiste-woord-probleem op, want dat blijft een compleet aparte stap die hier niet aan de orde was.

**Het echte antwoord: een actieve tussenvraag, geen gok.** In plaats van te proberen het woord alsnog te raden (bv. "laatste zelfstandig naamwoord" — hetzelfde risico op verkeerde gokken dat bij identity/self_architecture werd afgewezen), vraagt Nova nu gewoon actief: "Over welk woord gaat dat?" Zodra Kevin antwoordt, wordt niet het geïsoleerde woord maar de VOLLEDIGE ORIGINELE zin aan `sentiment_classifier.py.classificeer()` gegeven — die kan zelfstandig classificeren zonder vooraf-regex-resultaat (`grof_sentiment=None` is toegestaan, valt enkel terug op "positief" als er geen model geladen is). Zo worden zowel woord als sentiment betrouwbaar verkregen, zonder ergens te gokken.

**Nieuw in `intent_router.py`:**

- **`self._pending_preference_woord`** (nieuwe state in `__init__`) — onthoudt de originele volledige zin in afwachting van het woord-antwoord. Zelfde eigen-pending-state-patroon als `concept_overview.py`'s `_pending_overview` (bewust geen `pending_question.py`, want dat is voor ja/nee, dit is een open woord-antwoord).
- **`_actie_preference_classifier(self, text)`** — nieuwe functie in `_CLASSIFIER_ACTIE_REGISTER`. Zet de pending-state en publiceert de tussenvraag.
- **`_SENTIMENT_NL`** — kleine mapping van sentiment-categorie naar een natuurlijke Nederlandse formulering voor de bevestiging (bv. `"neutraal_gemengd"` → `"dat het gemengde gevoelens bij je oproept"`).
- **`verwerk_preference_woord_antwoord(self, tekst)`** — nieuwe methode, checkt de pending-state, roept bij een geldig woord-antwoord `_verfijn_sentiment()` aan op de bewaarde volledige zin, slaat de voorkeur op via `kevin_profile.add_preference(woord, sentiment, bron="automatisch")`, en bevestigt met een chat_response. Roept BEWUST niet het bestaande `intent_preference_detected`-event aan (dat `_on_preference_detected()` zou opvangen) — die subscriber slaat wel op maar geeft geen chat_response terug, dus Kevin zou na zijn woord-antwoord stilte gekregen hebben. De opslag-logica wordt hier daarom rechtstreeks aangeroepen, zodat het resultaat (het sentiment) meteen bevestigd kan worden.
- Nieuwe check `-1E` in `route()`, direct na de bestaande `-1D`-check (`concept_overview.py`'s `verwerk_overview_antwoord()`) — zelfde voorrangsprincipe: als Nova net deze vraag stelde, mag het antwoord niet door een andere, generieke intent (bv. de fallback) opgevangen worden.
- `preference` toegevoegd aan `_CLASSIFIER_ACTIE_REGISTER`, verwijzend naar `_actie_preference_classifier`.

**Losstaande wijziging, zelfde sessie (Kevin's eigen actie, niet hier gebouwd):** `DREMPEL_VRAAG` verlaagd van `0.35` naar `0.30` in `intent_router.py`. Reden: de testzin scoorde `0.3053`, net onder de oude drempel, waardoor de classifier niet eens een bevestigingsvraag stelde. Bewust een globale wijziging (raakt alle 10 categorieën, niet enkel preference) — Kevin accepteerde het kleine risico dat dit bij andere, écht onbekende zinnen vaker onterecht een bevestigingsvraag triggert, met als tegenargument dat een "nee"-antwoord daarop sowieso al bestaand, goedwerkend vangnet is (`_verwerk_correctie()`, voedt de classifier actief met een correctie voor toekomstige hertraining).

**Live end-to-end bevestigd (4 augustus 2026):** "ik vind koffie eigenlijk wel oké maar niet top" → classifier twijfel (`preference`, 0.3053) → bevestigd → "Over welk woord gaat dat?" → "koffie" → `sentiment_classifier.py` classificeerde de volledige zin correct als `neutraal_gemengd` (consistent met het bestaande, eerder EXPLICIET vastgelegde `"koffie"`-record van 26 juli, ook `neutraal_gemengd`) → opgeslagen in `kevin_profile.json` (`"koffie" → neutraal_gemengd, automatisch, x5`) → natuurlijke bevestiging getoond: "Genoteerd! Ik onthoud van 'koffie' dat het gemengde gevoelens bij je oproept."

---

## ✅ Nieuwe module: math_uitleg.py — uitgebreide uitleg per math-functie (5 augustus 2026)

**Aanleiding:** Kevin, 2 augustus 2026 — "ik snap nog steeds maar 10% van al die formules". Het bestaande `modules/help/topics/math.py` (help-overzicht) geeft enkel een korte definitie + voorbeeld-input per functie, geen diepgang. Genoteerd als open idee in `nova_state.md`, "Volgende stappen" punt 5.

**Wat gebouwd is:** nieuwe module `modules/math/math_uitleg.py` met VASTE, vooraf geschreven mini-lesjes (Nova genereert niets ter plekke — ze is geen taalmodel) in Nova's eigen "ik"-spreekstijl. Elke uitleg bevat: de formule stap voor stap opgebouwd, WAAROM ze klopt, een dagelijkse-taal-vergelijking, en een concreet doorgerekend voorbeeld — zoals vooraf vastgelegd in de richtlijnen voor de tekst zelf. Pilot met 3 van de moeilijkste/meest abstracte functies (zoals expliciet genoemd in het oorspronkelijke idee): `newton`/`nulpunt` (Newton-Raphson), `dv_rk4` (Runge-Kutta 4), `dijkstra` (kortste pad). Uitbreidbaar met hetzelfde patroon: gewoon een nieuwe sleutel aan `UITLEG_TEKSTEN` toevoegen.

**Nieuw intent `detect_uitleg()` in `intent_router.py`:** herkent meerdere natuurlijke vraagvormen ("leg uit X", "leg me uit X", "kan je uitleggen X", "wat is X", "hoe werkt X") via een aliassen-tabel (`UITLEG_ALIASSEN` in `math_uitleg.py`) zodat "nulpunt"/"newton"/"newton-raphson" allemaal bij dezelfde tekst uitkomen. Bewust GEEN generieke foutmelding bij een onbekende functie (bv. `leg uit kracht`, nog niet uitgeschreven) — `detect_uitleg()` geeft dan gewoon `False` terug, zodat de zin normaal doorvalt naar de rest van de intent-tabel (fallback of Wikipedia); "wat is"/"hoe werkt" zijn te brede prefixen om een niet-match als "onbekend commando" te behandelen.

**Architectuurkeuze onderweg (ontwerpgesprek voorafgaand aan het bouwen):**

- Module wonen in `modules/math/` (niet `modules/help/topics/`) — bewuste correctie tijdens het ontwerp: dit is inhoudelijke domeinkennis (wiskunde/natuurkunde), geen Nova-zelfbeschrijving zoals `help.py`'s content, en hoort dus qua conceptuele indeling bij de rekenlogica, niet bij het help-systeem.
- Overwogen, verworpen idee (zelfde ontwerpgesprek): Nova laten *raden* welke formule het beste past bij een vrije, natuurlijke-taal-vraag (bv. "een bal valt van 80m, wat is de beste formule?"). Verworpen omdat vrije tekst naar functiekeuze vertalen buiten wat trefwoord-matching betrouwbaar aankan valt — zou een LLM vereisen, dus niet passend als kernfunctionaliteit. De uiteindelijk gebouwde versie vraagt enkel EXPLICIETE functienamen/aliassen, geen vrije-taal-begrip.
- Module geregistreerd via een minimale `init_module(event_bus, sem=None)`, opgepikt door `module_loader.py`'s normale dynamische scan (`modules/`-map) — bewust GEEN losse cross-module import vanuit `intent_router.py`, consistent met hoe elke andere module in Nova werkt. `detect_uitleg()` haalt de module op via `event_bus.modules.get("math_uitleg")`, zelfde ophaal-patroon als `wikipedia_teacher`/`concept_overview`.

**Layer 2-koppeling (zelfde sessie, op Kevin's verzoek):** zowel `detect_help()` als `detect_uitleg()` verhuisd van de generieke `_intent_tabel_deel1`-lus naar hun eigen expliciete stap in `route()` (nieuwe stappen 2C/2D), naar het bestaande patroon van de definition-check (stap 8, `_laatste_definitie_woord`). Beide bewaren nu hun specifieke onderwerp (`_laatste_help_topic`/`_laatste_uitleg_naam`) zodat Layer 2 een DYNAMISCHE topic-naam kan tellen i.p.v. enkel het generieke `help`/`uitleg`: `help_math`, `help_schaak`, `uitleg_newton`, `uitleg_dijkstra`, enz. Nieuwe `canonieke_naam()`-functie in `math_uitleg.py` zorgt dat verschillende aliassen van dezelfde functie (bv. "nulpunt" en "newton-raphson") onder ÉÉN gedeelde topic-naam samenkomen i.p.v. als aparte patronen te tellen.

**Live bevestigd (5 augustus 2026):**

- Alle 3 pilot-functies correct herkend via alle vraagvormen ("leg uit newton-raphson", "leg uit nulpunt", "wat is dijkstra", "hoe werkt rk4", "leg me uit runge kutta").
- Nette, stille doorval bij onbekende functies (`leg uit kracht` → fallback) en niet-gerelateerde vragen (`wat is de hoofdstad van belgie` → Wikipedia-pad, `hoe werkt een computer` → fallback) — geen valse foutmeldingen.
- Geen conflicten met bestaande commando's: `help math` toont nog het gewone korte overzicht, `5 + 3` en `nulpunt(x^2 - 4, 1)` blijven gewoon rekenen in plaats van de uitlegtekst te tonen.
- Module correct geladen via `module_loader.py` (`[ OK ] math_uitleg (0 ms)` in de bootlog).
- `patterns_layer2.json` bevestigt de Layer 2-koppeling: `topic_detected:help_math`/`help_schaak` correct apart geteld (total=1 elk), `topic_detected:uitleg_newton` correct SAMENGEVOEGD (total=2, van zowel "leg uit nulpunt" als "wat is newton-raphson" — bevestigt dat de alias-naar-canonieke-naam-vertaling werkt).

**Apart, niet-blokkerend probleem ontdekt tijdens het testen, genoteerd als nieuw open werkpunt in `nova_state.md` (punt 25):** bij één lang antwoord (`leg me uit runge kutta`) verscheen een deel van de tekst zichtbaar gehusseld op tekenniveau — vermoedelijk een race condition tussen het typewriter-effect en een gelijktijdige achtergrondthread-publicatie. Niet specifiek aan `math_uitleg.py` zelf, maar zichtbaarder geworden doordat de nieuwe uitlegteksten (2600-2900 tekens) een stuk langer zijn dan Nova's gebruikelijke antwoorden, waardoor het typewriter-effect langer duurt en de kans op een overlappende achtergrondpublicatie toeneemt.

**Vervolgstap, GEBOUWD EN LIVE GETEST (5 augustus 2026, zelfde dag als hierboven):** contextuele oplos-suggestie na `leg uit X` — als Kevin na een uitleg een bewerking typt die bij die functie past, stelt Nova voor om hem meteen op te lossen; past de bewerking beter bij een andere functie, zegt Nova dat expliciet.

**Scope, bewust beperkt tot 7 van de 13 canonieke functies:** enkel functies met een UNIEKE, ondubbelzinnige invoervorm komen in aanmerking — `newton`/`nulpunt` (expressie + 1 startgetal), `dv_rk4` (y0=/van=/tot=-syntax), `bfs`/`dfs` (graaf `{...}` + startknoop-string), `regressie`/`correlatie` (twee losse `[...]`-lijsten), `levenshtein` (twee tekst-strings), `det`/`inverse` (geneste matrix-lijst), `afgeleide`/`integraal` (expressie + 1 of 2 getallen). Bewust NIET gedekt: `dijkstra` (deelt exact dezelfde graaf-vorm als bfs/dfs, dus niet betrouwbaar te onderscheiden op vorm alleen — dijkstra blijft een normale, werkende functie/uitlegtekst, enkel deze automatische-suggestie-feature dekt hem niet), `solve_sym`/`factor_sym` (een `=`-teken alleen is geen betrouwbaar signaal — "x4=6*7" heeft ook een `=` maar is eerder een simpele berekening dan een vergelijking-om-op-te-lossen, ontdekt tijdens een apart deelgesprek over hoe Nova `x4` interpreteert), en `wortel`/`binomiaal`/`normaal`/`kans_dobbelsteen`/`kans_kaart`/`projectiel`/`val_met_weerstand` (delen allemaal de vorm "2-3 losse getallen" met elkaar én met tientallen andere math.py-functies zoals `ggd`/`kgv`/`modulo`/`kracht` — op vorm alleen niet betrouwbaar te onderscheiden, zou vaker fout dan goed raden).

**Implementatie:** nieuwe vorm-detectie-laag in `math_uitleg.py` (`herken_vorm()`, `check_vorm_tegen_verwachting()`, `weergavenaam()`) — puur syntactische pattern-matching (functienaam-prefix, komma's, haakjes, aanhalingstekens), geen vrije-taal-begrip, geen ML/LLM. Elke detector checkt EERST op de functienaam zelf (betrouwbaarst); enkel `newton`/`dv_rk4` hebben daarnaast een structuur-only-fallback voor een kale expressie zonder functienaam (de overige 5 vereisen de functienaam zelf om te matchen). Nieuwe `_check_uitleg_vervolg_bewerking()` en `_on_uitleg_oplossen_answered()` in `intent_router.py`, hergebruikt het bestaande `pending_question`-mechanisme (eigen `vraag_type`: `"uitleg_oplossen"`) voor de ja/nee-bevestiging — exact hetzelfde patroon als de al bestaande classifier-twijfel-vraag. Bij bevestiging wordt de bewaarde tekst gewoon als een normale `intent_math`-expressie gepubliceerd; math.py doet de rest zoals bij elke andere berekening.

**Bugfix tijdens het live testen (5 aug 2026):** eerste versie van de vorm-detectoren was te los — `_is_expressie_met_1_var()` (voor newton) matchte per ongeluk ook `ggd(48,18)` en `kracht(1000,3)` (die geen enkele letter-variabele bevatten). Hersteld door elke detector eerst op de functienaam zelf te laten checken, met de structuur-only-fallback enkel nog voor newton/dv_rk4. Ook `dijkstra` bleek aanvankelijk via de structuur-fallback opgepikt te worden (identieke graaf-vorm als bfs/dfs) — expliciet uitgesloten.

**Tweede bugfix, live ontdekt door Kevin ná het eerste succesvolle testscenario (5 aug 2026):** `leg uit nulpunt` → `x^2 - 9, 1` → bevestigd gaf de foutmelding "Ik ken de eenheid 'x' niet" i.p.v. een antwoord. Oorzaak: de bewaarde tekst bij een newton/dv_rk4-structuur-fallback-match was de KALE expressie zonder functienaam (`"x^2 - 9, 1"`), maar `math.py`'s `intent_math` verwacht altijd een volledige, aanroepbare expressie (`"nulpunt(x^2 - 9, 1)"`) — losse tokens zonder functienaam zijn voor `math.py` niet evalueerbaar. Nieuwe `_voeg_functienaam_toe_indien_nodig()` in `intent_router.py` plakt de bijpassende functienaam (`nulpunt` voor newton, `dv` voor dv_rk4) automatisch voor de kale expressie als die nog ontbreekt, vóór de expressie als `intent_math` gepubliceerd wordt. Live herbevestigd na de fix: `nulpunt(x^2 - 9, 1) = 3` — correct.

**Live bevestigd, volledige flow (5 aug 2026):**

- Match-scenario: `leg uit nulpunt` → `x^2 - 9, 1` → "Wil je dat ik dit oplos met newton/nulpunt?" → "ja" → `nulpunt(x^2 - 9, 1) = 3` (correct, na de tweede bugfix).
- Mismatch-scenario: `leg uit newton` → `levenshtein("kat", "hond")` → "Dit is geen newton/nulpunt-bewerking, maar lijkt op levenshtein — wil je dat ik hem daarmee oplos?" → "ja" → `levenshtein("kat", "hond") = 4` (correct).
- Geen-match-scenario: `leg uit dv_rk4` → "wat is het weer vandaag" → geen suggestie, normale weer-routing bleef intact.

**Uitbreiding — 10 extra uitlegteksten toegevoegd, twee rondes, zelfde dag (5 augustus 2026):** na de pilot samen met Kevin een prioriteitenlijst opgesteld van de resterende math.py-functies, ingedeeld naar hoeveel meerwaarde een uitgebreide uitleg zou bieden ("sterk" = echt niet-triviaal, "matig" = nuttig maar minder diepgang nodig; een derde categorie, "te simpel om uit te breiden" — bv. `ggd`/`kgv`, `modulo`, `faculteit`, `is_priem` — bewust NIET gebouwd, zie onderbouwing verderop). Beide rondes volgden exact hetzelfde patroon als de pilot: elke functiesignatuur eerst tegen de echte `math.py`-code geverifieerd (niet enkel tegen de code-comments, die soms achterhaald bleken) vóór de tekst geschreven werd.

*Ronde 2 ("sterk"), 7 nieuwe canonieke teksten, 10 functienamen:* `regressie_correlatie` (regressie/correlatie), `binomiaal_normaal` (binomiaal/normaal), `levenshtein`, `bfs_dfs` (bfs/dfs), `solve_sym_factor_sym` (solve_sym/factor_sym), `projectiel_valweerstand` (projectiel/val_met_weerstand), `afgeleide_integraal` (afgeleide/integraal). Nauw verwante paren bewust GECOMBINEERD tot één tekst (op Kevins verzoek) i.p.v. apart, zodat het verschil tussen de twee functies er expliciet in staat (bv. regressie geeft de LIJN, correlatie geeft enkel hoe goed die lijn past).

*Twee inhoudelijke correcties tijdens het verifiëren tegen de echte code, ronde 2:* (a) `integraal()` gebruikt de regel van Simpson, niet de trapezium-regel zoals aanvankelijk aangenomen vóór het verifiëren; (b) `val_met_weerstand()`'s eigen code-comment beweert RK4-machinerie te gebruiken, maar de daadwerkelijke logica is een eenvoudige Euler-stap (één versnellingsevaluatie per tijdstapje, geen k1-k4-tussenstappen) — de uitlegtekst is gebaseerd op wat de code ECHT doet, niet op de (kennelijk verouderde) comment.

*Transparantie-principe expliciet toegepast bij `solve_sym_factor_sym`:* deze tekst benoemt expliciet dat `solve_sym()`/`factor_sym()` de ENIGE plek in heel `math.py` zijn die niet 100% zelfgeschreven rekenlogica gebruiken, maar op SymPy leunen (een externe symbolische-algebra-bibliotheek) — consistent met Nova's architectuurprincipe om nooit te suggereren dat iets pure eigen code is als dat niet zo is. De tekst legt ook uit waarom hogere-graads vergelijkingen soms geen exacte oplossing hebben (Abel-Ruffini-stelling) en verwijst door naar `nulpunt()` voor een numerieke benadering in dat geval.

*Ronde 3 ("matig"), 3 nieuwe canonieke teksten, 7 functienamen:* `wortel` (wortel/solveQuadratic — ABC-formule, discriminant, drie gevallen inclusief complexe oplossingen, plus de a=0-lineaire-fallback), `det_inverse` (det/inverse — determinant als schaalfactor-metafoor, Laplace-expansie, cofactor/adjoint-methode), `kans_dobbelsteen_kaart` (kans_dobbelsteen/kans_kaart — volledige enumeratie vs. hypergeometrische verdeling via de complementaire-kans-truc).

**Beide rondes: geen enkele `intent_router.py`-wijziging nodig.** De Layer 2-koppeling (dynamische `uitleg_<canonieke_naam>`-topics, gebouwd tijdens de pilot) leest de canonieke naam generiek uit `math_uitleg.py` terug — nieuwe canonieke sleutels zoals `regressie_correlatie` of `wortel` werken hierdoor automatisch mee, zonder dat `route()` of `_build_intent_tabel_deel1()` ooit aangepast hoefde te worden. Bevestigd via simulatie vóór elke ronde live getest werd.

**Live bevestigd, beide rondes (5 augustus 2026):** alle 17 nieuwe functienamen correct herkend via alle vraagvormen, correcte samenvoeging per paar (bv. "leg uit regressie" en "wat is correlatie" komen beide uit bij dezelfde `regressie_correlatie`-tekst), geen conflicten met bestaande math/help-commando's (`wortel(1,-5,6)` en `det([[1,2],[3,4]])` blijven gewoon rekenen i.p.v. de uitlegtekst te tonen). Kevin bevestigde na elke ronde apart: "werkt".

**Eindstand na deze sessie: 13 canonieke uitlegteksten, 26 gedekte functienamen** (van de oorspronkelijke ~60+ functies in `math.py`). Resterende, bewust ongebouwde categorie: eenvoudige/directe functies waar een uitgebreid mini-lesje weinig meerwaarde zou bieden boven de bestaande korte help-tekst (`ggd`/`kgv`, `modulo`, `faculteit`, `is_priem`, `naar_binair`/`naar_hex`, basisrekenkunde, eenhedenconversie) — expliciet besproken en bewust niet gebouwd, geen open werkpunt.

## ✅ math-koppeling aan Intent Classifier + bug #31 ontdekt (5 augustus 2026)

Vervolg op het generieke actie-koppelingswerkpunt — `math` stond sinds 30-31 juli buiten `_CLASSIFIER_ACTIE_REGISTER` omdat `math.py` toen nog niet volledig af was. Sindsdien is `math.py` (2 augustus, Fase 1 t/m 5) én `math_uitleg.py` (5 augustus) wel degelijk af, dus dit werkpunt kon opnieuw bekeken worden.

**Onderzoek vóór het bouwen:** alle takken van `detect_math()` bleken consistent `{"expr": text}` te publiceren — de volledige, ongewijzigde tekst, nooit een apart geparst sub-onderdeel. Dat plaatst `math` in dezelfde categorie als `weather`/`time` (kaal, geen sub-actie- of woord-extractieprobleem zoals bij `chess`/`identity`/`activity`/`preference`). Ook bevestigd: `math.py`'s `on_math()`-handler heeft al een brede, nette `try/except`-afhandeling (dimensiefouten, onbekende eenheden, etc.), dus een ongeldige of vreemde expressie via de classifier-route leidt hooguit tot een begrijpelijke foutmelding, nooit tot een crash.

**Nieuw in `intent_router.py`:** `"math": lambda self, text: self.event_bus.publish("intent_math", {"expr": text})` toegevoegd aan `_CLASSIFIER_ACTIE_REGISTER` — functioneel identiek aan de `weather`/`time`-lambda's. Geen andere wijzigingen nodig.

**Eerlijkheidscheck vooraf, op Kevin's concrete vraag ("kan ze dan 'zoek de waarde van X, vergelijking ...' herkennen?"):** nee, expliciet getest en weerlegd. `detect_math()` mist zinnen met getallen-in-woorden of natuurlijke-taal-bewerkingen (bv. "wat is drie plus vijf", "hoeveel is twintig procent van tachtig") — geen operator, geen keyword-match. Zelfs als de classifier zo'n zin wél als `math` zou herkennen, kan `math.py` (SymPy) de natuurlijke taal zelf niet parsen: `sp.sympify("zoek de waarde van x, vergelijking 2x + 3 = 7")` geeft een `SyntaxError`. Dit is dus fundamenteel anders dan `weather`/`time`, waar de volledige tekst wél altijd bruikbaar is voor de ontvangende module — bij `math` is de tekst enkel bruikbaar als hij al symbolische syntax bevat. Besloten: eerst de kale koppeling bouwen (dekt gevallen waar Laag 1 een geldige expressie toevallig mist qua vorm), en de natuurlijke-taal-vertaling als apart, groter vervolgpunt vastleggen (zie "Volgende stappen" punt 24 in `nova_state.md`) — geen ontwerp, enkel als idee.

**Live getest (5 augustus 2026), en dat onthulde een onverwant, bestaand probleem:**

- **"wat is drie plus vijf"** → kreeg GEEN classifier-behandeling, en ook geen fallback — in plaats daarvan startte Nova een Wikipedia-opzoekactie voor "drie plus vijf" ("Ik ken 'drie plus vijf' nog niet. Leer het me met: teach..."). Oorzaak gevonden: `detect_definition()`'s `"wat is "`-patroon zit VÓÓR `detect_math()` in `route()`'s volgorde en onderschept de hele zin als "wat is [onbekend begrip]". Dit is **bug #31** (zie bugtabel in `nova_state.md`) — bestond al vóór de `math`-classifier-koppeling en staat er los van (`detect_math()` had deze exacte zin sowieso al gemist, "plus" staat niet in de keyword-lijst), dus geen regressie door dit werkpunt, wel een nieuw ontdekt, bestaand volgordeprobleem.
- **"hoeveel is drie plus vijf"** → correct tot bij de classifier gekomen (bevestigd via `unmatched_intents.jsonl`: gok `math`, confidence 0.2466), maar dat ligt onder `DREMPEL_VRAAG` (0.30 sinds de vorige sessie), dus terechte fallback — zelfde datatekort-patroon als eerder bij `time`/`weather`/`preference`, geen bug.
- **Praktische omzeiling, Kevin's eigen keuze:** voortaan "hoeveel is X" gebruiken i.p.v. "wat is X" bij wiskundige vragen, om bug #31 te vermijden zonder de code aan te passen. De structurele fix (bug #31 zelf) blijft open staan als apart, niet-kritiek werkpunt.

**Zijstap tijdens dit onderzoek: `math_uitleg.py` gecontroleerd op eventuele classifier-koppeling-behoefte.** Bleek niet nodig: de module is al volledig geïntegreerd in `intent_router.py` via een eigen, specifieke patroonherkenning (functienamen als newton/dijkstra/etc., met een "vorm-vs-verwachting"-check en eigen topic-tracking via `_laatste_uitleg_naam`) — rechtstreeks als module opgehaald (`event_bus.modules.get("math_uitleg")`), geen event-subscribe. Zelfde soort integratiepatroon als `concept_overview.py`. Een classifier-categorie zou hier weinig toevoegen: de herkenning draait om specifieke, vaste functienamen, niet om een brede, herformuleerbare intentie. Geen actie nodig, dit was al af.

---

## ✅ Reasoning Engine: alle 6 ideeën uit reasoning_engine_ideeen_roadmap.md gebouwd, live getest en met pytest gedekt (8 augustus 2026)

Volledige afronding van de losse ideeënbak die op 12 juli 2026 ontstond tijdens het bouwen van `part_of_chained`/`get_all_subtypes`. Bouwvolgorde bewust afgeweken van de roadmap-nummering (1, 2, 5, 3, 6, 4 i.p.v. 1-6): idee #6 (vergelijkingen) en #4 (multi-hop) bouwen inhoudelijk voort op #1/#2, dus die eerst; #5 en #3 zijn losstaand en klein, dus tussendoor opgepakt. Alle 6 zijn **puur symbolisch Python** — geen ML/LLM nodig voor geen van de zes.

**Idee #1 — `get_all_parts(target)` (ReasoningEngine, semantic.py).** Spiegelbeeld van `get_all_subtypes()`, maar dan voor `part_of` i.p.v. `is_a`. Simpeler dan zijn spiegelbeeld: waar `get_all_subtypes()` alle concepten moet doorlopen (is_a wijst van kind naar ouder, dus "omgekeerd" zoeken vereist een volledige scan), kan `get_all_parts()` direct vanaf het doelwoord terugzoeken, want part_of-relaties wijzen al van klein naar groot. Nieuwe intent `detect_parts_query()`/`on_parts_query()` (3 triggerzinnen: "welke onderdelen heeft X", "waar bestaat X uit", "wat zit er in X"). Live getest op Kevin's echte data, inclusief een keten: "welke onderdelen heeft fiets" (12 directe onderdelen), "waar bestaat lichaam uit" (bevestigt de keten oog→hoofd→lichaam), "wat zit er in huis" (bevestigt pan/tafel/fornuis→keuken→huis).

**Idee #2 — `related_to_chained(source, target)` + `explain_related_to()` (ReasoningEngine).** Keten-redenering voor `related_to`, analoog aan de drie bestaande `*_chained()`-methodes, maar met een EIGEN, lagere dieptegrens: `self.MAX_DEPTH_RELATED = 4` i.p.v. de gedeelde `self.MAX_DEPTH = 6`. Reden: `related_to` is een losse associatie, geen harde logische relatie — een lange keten verwatert snel tot een onzinverband. Diepte 4 gekozen na uittesten op Kevin's echte `concepts.json` (91 related_to-relaties): bleek dat 2 t/m 6 stappen in de praktijk nauwelijks verschil maakten (de relatie-"eilanden" zijn nog te dun om lange paden te vormen), dus gekozen voor toekomstbestendige ruimte zonder het risico van idee-#2's eigen kanttekening te negeren. **Bug gevonden en gefixt tijdens live testen:** de oorspronkelijke depth-first implementatie gaf niet altijd het kortste pad terug bij een concept met een dubbele route (bv. "snaar" is zowel direct `related_to` "muziek" als via "trilling→geluid") — Kevin's test "is snaar gerelateerd aan muziek" gaf de lange omweg terug terwijl het directe pad ook bestond. Herbouwd naar breadth-first search (BFS, wachtrij + bezochte-set i.p.v. recursie), wat het kortste pad garandeert. BEWUST enkel voor `related_to_chained()` — `is_a_chained`/`part_of_chained`/`causes_chained` blijven depth-first, want daar is "eerst gevonden pad" ook vrijwel altijd het enige logische pad. Nieuwe intent `detect_related_to_check()`/`on_related_to_check()` ("is X gerelateerd aan Y", "heeft X te maken met Y"). Live herbevestigd na de BFS-fix: "is snaar gerelateerd aan muziek" geeft nu het directe pad, "is potlood gerelateerd aan taal" blijft correct via boek.

**Idee #5 — "waarom niet"-uitleg (`explain_is_a`/`explain_part_of`/`explain_related_to`, plus nieuwe gedeelde hulpmethode `_geen_bewijs_met_alternatief()`).** Bij een negatief antwoord toont Nova nu, als het bronwoord WEL een andere relatie van hetzelfde type heeft, de eerste/dichtstbijzijnde daarvan als alternatief (Kevin's expliciete keuze: enkel de eerste, geen volledige opsomming bij meerdere bekende relaties). Bij GEEN enkele relatie van dat type blijft het kale "kan niet bewijzen"-antwoord. Toegepast op alle drie tegelijk (is_a, part_of, related_to), Kevin's keuze. **Routing-kanttekening ontdekt tijdens testen (geen wijziging aangebracht, bewust):** `detect_relation_check()`/`detect_part_of_check()`'s patronen vereisen het lidwoord "een" direct na "is" (bv. "is EEN hond een dier"); "is hond een dier" zonder lidwoord matcht niet. Onderzocht of dit te verruimen was, maar bleek regressierisico op te leveren — "is nova een ai" (een bestaand identiteitspatroon) en "is 5 een priemgetal" (een math-vraag) zouden bij verruiming ten onrechte als relatie-check herkend worden. Kevin's keuze: patronen ongewijzigd laten, voortaan met lidwoord testen. Live getest, alle 4 scenario's bevestigd: is_a met alternatief (hond→wolf), is_a zonder alternatief (xylofoon, kaal antwoord), part_of met alternatief (snaar→gitaar), en de "enkel eerste alternatief"-regel (hond heeft 4 is_a-relaties, slechts 1 verschijnt in de tekst).

**Idee #3 — contradictiedetectie uitgebreid met part_of-cirkels (`find_contradictions()`, ReasoningEngine) + `_bouw_melding_regel()`/`_is_part_of_cirkel()`/`_weerleg_type_voor()` (nieuw, contradiction_checker.py).** `find_contradictions()` checkte voorheen enkel incompatibele `is_a`-categorieën; nu ook part_of-cirkels (bv. "snaar part_of gitaar" én "gitaar part_of snaar" tegelijk — logisch onmogelijk). Voor elke directe part_of-relatie van het woord wordt gecheckt of `part_of_chained()` een pad terug naar het woord zelf vindt. **Kevin's expliciete keuze: enkel achteraf-detectie via de bestaande periodieke `contradiction_checker.py`-achtergrondcheck, GEEN preventieve blokkade bij het toevoegen van de relatie zelf** — consistent met hoe is_a-conflicten al werken, kleiner om te bouwen, en de bestaande `MAX_DEPTH`/`_visited`-bescherming voorkomt sowieso een oneindige lus in de tussentijd. **Bug gevonden en gefixt in `contradiction_checker.py`'s bestaande `_bouw_melding()`:** de `weerleg:`-suggestie was hardcoded `is_a`, ook bij een part_of-cirkel — zou bij Kevin's letterlijk overnemen van de suggestie niets doen, want de relatie heet `part_of`, niet `is_a`. Nieuwe hulpmethodes onderscheiden het conflicttype puur op vorm (`_is_part_of_cirkel()`: bij een part_of-cirkel komt het woord zelf terug voor in zijn eigen conflict-lijst, bij is_a nooit) en bouwen per type de juiste kernzin + suggestie. **Niet live getest in Nova zelf** (een cirkel kunstmatig aanmaken en de periodieke check laten lopen kost te veel tijd/opruimwerk) — in plaats daarvan volledig gedekt door 10 nieuwe pytest-tests (zie testsuite-sectie hieronder), die zowel de cirkeldetectie zelf als de gecorrigeerde weerleg-suggestie bevestigen.

**Idee #6 — `compare_concepts(word_a, word_b)` (ReasoningEngine) + `on_compare_concepts()`/`_COMPARE_LABELS` (chat.py).** Vergelijkt ALLE relatietypes van twee concepten (niet enkel is_a), opgesplitst in gedeeld/enkel_a/enkel_b per type. Relatietypes waar BEIDE concepten niets hebben worden volledig weggelaten (Kevin's keuze, na controle op de nog dunne data — anders zou elk vergelijkingsantwoord vol lege categorieën staan). Nieuwe intent `detect_compare_concepts()` voor "vergelijk X met Y". **Routing-bug gevonden en gefixt tijdens live testen:** de tweede triggerzin ("wat is het verschil tussen X en Y") werd afgevangen door `detect_definition()`'s brede `"wat is "`-prefix, VÓÓR de intent-tabel ooit bereikt werd — Kevin's testzin viel op de oude Wikipedia-fallback. Opgelost naar het patroon van de al bestaande `overview_prefixes`-tak: de "verschil tussen"-check verhuisd naar BINNEN `detect_definition()`, vóór de generieke `"wat is "`-prefixlijst. Live getest na de fix: "vergelijk hond met huiskat" (enkel-a/enkel-b op is_a, geen gedeelde) en "wat is het verschil tussen gitaar en schaak" (toont zowel is_a als has_part).

**Idee #4 — `get_all_parts_with_property(target, property_value)` (ReasoningEngine) + `on_parts_with_property()` (chat.py).** Multi-hop combinatie: eerst `get_all_parts(target)`, dan per gevonden onderdeel `get_properties()` checken op de gevraagde eigenschap. **Bewust dit ene, specifieke patroon (parts × property) i.p.v. een generieke combinatiemachine voor willekeurige query-paren** — kleiner en veiliger om te bouwen en te testen bij de huidige, nog dunne property_of-data (2 relaties in heel `concepts.json`). Zie "Volgende stappen" in `nova_state.md` voor de generieke uitbreiding als toekomstig vervolgpunt. **Tweede, ernstiger routing-bug gevonden tijdens live testen:** de triggerzin "welke onderdelen van keuken zijn scherp" bevat het woord " zijn " (met spaties), wat `semantic.py`'s `RelationParser.detect_relation()` al herkende als een `is_a`-uitspraak-patroon — dit gebeurt in STAP 9 van `route()` (`semantic._detect_relation()`), vóór de intent-tabel (stap 10) ooit bereikt wordt. Resultaat: Nova vroeg "Mag ik onthouden dat 'welke onderdelen van keuken' is een soort van 'scherp'?" en leerde dit bij bevestiging per ongeluk aan als nep-concept (nadien handmatig door Kevin verwijderd). Dit conflict kon NIET binnen een bestaande `detect_*()`-methode opgelost worden (zoals bij idee #6), want het conflicterende patroon zit in een andere module (`semantic.py`, niet `intent_router.py`). Opgelost als nieuwe, vroege stap 7B in `route()` — zelfde patroon als de bestaande stap 2C/2D (`detect_help`/`detect_uitleg`), gecontroleerd vóór stap 9. Live getest na de fix: "welke onderdelen van keuken zijn scherp" → mes (part_of keuken + property_of scherp), "welke onderdelen van keuken zijn zwaar" → correct leeg.

**Resultaat: `pytest tests/test_reasoning_engine_ideeen.py -v` → 33 passed** op Kevin's echte project.

---

## ✅ Layer 1 — `find_bridge()` gebouwd, getest en gekoppeld aan `bridge`-debugcommando (9 augustus 2026)

Eerste van de 3 "nooit-gebouwde Advanced queries" uit `memory_layer1_roadmap.md` (zie "Volgende stappen" punt 6 in `nova_state.md`) opgepakt. Puur symbolisch — geen ML/LLM nodig, hergebruikt volledig de bestaande `get_associations()`.

**`find_bridge(word1, word2, top_k=5, min_confidence=0.0)` (`word_associations_learner.py`).** Zoekt "brugwoorden": woorden die zowel met `word1` als met `word2` geassocieerd zijn (doorsnede van beide `get_associations()`-resultaten). Score per brugwoord = gemiddelde van beide losse PMI-scores, gesorteerd sterkste-brug-eerst. Geplaatst direct na de bestaande `word_distance()`, want beide methodes vergelijken associaties van twee woorden. Geeft een lege lijst terug bij geen gedeelde associaties of een onbekend woord — geen foutmelding, gewoon een leeg resultaat, consistent met hoe `get_associations()` dat ook al doet.

**Nieuw debugcommando `bridge <woord1> <woord2>` (`debug_commands.py`), zelfde fallback-patroon als `_associaties()`** (probeert eerst de `module_loader.py`-key `word_associations_learner`, dan `word_associations`, zie de bestaande uitleg daarover in `_associaties()`'s docstring). Toegevoegd aan `help debug` (`modules/help/topics/debug.py`), in het bestaande Layer 1-blok naast `associaties`.

**Testsuite: `tests/test_find_bridge.py` (8 tests), gebouwd EN groen VÓÓR de live-test in Nova** (op Kevin's expliciete verzoek, andersom dan de gebruikelijke volgorde bij kleinere punten). `TestFindBridgeBasis` (4 — gedeeld brugwoord vinden, geen gedeelde associaties, één/beide woorden onbekend), `TestFindBridgeSortering` (2 — sterkste-eerst-sortering, `top_k`-limiet), `TestFindBridgeMinConfidence` (1), `TestFindBridgeSymmetrie` (1 — `find_bridge(a,b) == find_bridge(b,a)`). Isolatie via `tmp_path` voor `save_path` (nodig omdat `__init__()` altijd `load_from_disk()` aanroept); `self.associations` in elke test rechtstreeks handmatig gevuld (geen `learn_from()`/PMI-berekening nodig, dat zit al in andere testbestanden). Eén test gebruikt `pytest.approx()` op de scores apart van de woorden-volgorde (een gewone `pytest.approx()` op de volledige lijst-van-tuples bleek niet betrouwbaar te vergelijken bij gemengde string/float-tuples) — vangt een floating-point-afrondingsverschil op (`(0.90 + 0.80) / 2` geeft `0.8500000000000001`, geen bug. **Resultaat: `pytest tests/test_find_bridge.py -v` → 8 passed**, zowel in de sandbox als nadien bevestigd op Kevin's eigen Windows-installatie.

**Vervuilde testdata ontdekt tijdens het live testen, verklaard, geen nieuwe bug.** Kevin's allereerste test (`bridge python kunst`, vóór de `debug_commands.py`-wijziging was toegepast) liep nog als gewone chattekst door `learn_from()`, want `is_debug_command()` kende het `bridge`-commando toen nog niet. `lemmatize_nl()` verminkte "bridge" tot "bridg" (verkleinwoord/meervoud-regel), wat vervolgens als een echt woord met associaties naar zowel "python" als "kunst" in `word_associations.json` terechtkwam — `find_bridge()` deed daarna precies zijn werk door dat woord terug te vinden. Bevestigd via `associaties bridge` (niks) vs. `associaties bridg` (wel gevonden, gekoppeld aan python/kunst). Nu voorkomen doordat `bridge` inmiddels wél in `is_debug_command()`'s lijst staat. Kevin ruimt de 3 vervuilde `bridg`-entries (`associations["bridg"]`, `associations["python"]["bridg"]`, `associations["kunst"]["bridg"]`, plus `word_stats["bridg"]`) handmatig op in `data/word_associations.json`.

**Belangrijke verduidelijking, na een onnauwkeurige uitspraak in het Claude-gesprek zelf:** Layer 4 is en blijft volledig af (alle 7 lagen). "Volgende stappen" punt 7 gaat NIET over of Layer 4 klaar is voor `find_bridge()` — het gaat over een apart, nog niet besloten punt: of de 9 overige semantic-intents (synoniem/antoniem/etc.) ook de volledige Layer 1+2-verrijking zouden moeten krijgen die `detect_definition()` nu al heeft.

**`find_bridge()` zelf blijft voorlopig ENKEL bereikbaar via het debug-commando — nog niet gekoppeld aan Nova's echte gesprekslogica.** Vastgelegd als nieuw open werkpunt (punt 6b in `nova_state.md`), met twee mogelijke vervolgstappen (uitbreiden van `response_engine.generate()`'s `_sterkste_associatie()`, of een eigen nieuwe intent). **Expliciet geen duplicaat van het al afgeronde `compare_concepts()` (Idee #6)** — dat vergelijkt formele, geleerde kennis uit `concepts.json`; `find_bridge()` vergelijkt statistische co-occurrence uit Layer 1, een complementaire, andere databron.

**Nog open van de oorspronkelijke 3 Advanced queries:** `get_trending(window_days=7)` en `get_positive_words()`/`get_negative_words()`, zie "Volgende stappen" punt 6 in `nova_state.md`.

---

## ✅ `find_bridge()` gekoppeld aan Nova's echte gesprekslogica — punt 6b afgerond (9 augustus 2026)

Vervolg op de vorige entry. Punt 6b had twee mogelijke vervolgstappen; na afweging enkel optie (b) gebouwd.

**Ontwerpbeslissing: optie (a) bewust afgewezen, geen open punt.** Overwogen om `find_bridge()` toe te voegen aan `response_engine.generate()`'s `_sterkste_associatie()`-verrijking (naast de al werkende `find_related()`). Afgewezen omdat `generate()` bij een definitievraag maar 1 los woord (`entity`) binnenkrijgt — `find_bridge()` heeft er altijd 2 nodig. Een 2e woord uit `context_words` gokken (bv. het eerstvolgende zelfstandig naamwoord) zou vals-positieven riskeren (een toevallig, irrelevant 2e woord in de zin) en gaat lijnrecht in tegen `MIN_ASSOCIATIE_SCORE`'s hele bestaansreden — ruis WEREN, niet toevoegen. Conclusie: `find_bridge()` hoort bij een expliciete, 2-woorden-vereisende intent, niet bij een 1-woord-verrijking.

**Optie (b) gebouwd: nieuwe intent, exact volgens het `compare_concepts()`-sjabloon (idee #6).** Twee triggerzinnen, publiceren beide hetzelfde `intent_bridge_query`-event:

- **"wat hebben X en Y gemeen"** — nieuwe tak BINNEN `detect_definition()` (`intent_router.py`), vóór de brede `"wat is "`-prefixlijst, zelfde voorrang-patroon als de `compare_concepts`-tak ernaast (moet er sowieso vóór staan, anders vangt de bredere `"wat "`-herkenning de zin al af).
- **"bridge X en/met Y"** — nieuwe losse `detect_bridge_query()`, toegevoegd aan `_build_intent_tabel_deel2()` naast `compare_concepts`.

**Nieuwe handler `on_bridge_query()` (`chat.py`)**, zelfde structuur als `on_compare_concepts()`: haalt Layer 1 op via `event_bus.modules.get("word_associations_learner")`, met fallback op de kortere key `"word_associations"` (zelfde defensieve patroon als `debug_commands.py`'s `_associaties()`). Toont het sterkste brugwoord in de hoofdzin, eventuele overige bruggen kort tussen haakjes erachter — bewust niet alles even zwaar opgesomd, zelfde "niet alles tegelijk"-principe als idee #5's "waarom niet"-uitleg.

**Regressie-bug gevonden en gefixt tijdens live testen: `debug_commands.py`'s bestaande `_bridge()` (uit de vorige sessie) botste met de nieuwe intent-syntax.** Het oude debugcommando verwachtte `bridge <woord1> <woord2>` (kale spatie, geen verbindingswoord), maar de nieuwe intent verwacht `bridge X en/met Y`. Kevin's test `bridge python en kunst` werd door het OUDE commando gelezen als woord1=`python`, woord2=`en` (de eerste twee losse tokens na "bridge"), en gaf dus een compleet fout resultaat (`--- Bridge tussen 'python' en 'en' ---`). Opgelost door `_bridge()`'s parsing te herschrijven naar dezelfde regex als de nieuwe intent (`bridge\s+(\w+)\s+(?:en|met)\s+([\w\s]+)`), zodat beide ingangen (debugcommando + normaal gesprek) nu consistent dezelfde syntax gebruiken. Live herbevestigd na de fix: `bridge python en kunst` en `wat hebben python en kunst gemeen` geven nu allebei hetzelfde, correcte antwoord.

**Tweede keer vervuilde testdata ontdekt tijdens hetzelfde testen, zelfde oorzaak als bij "bridg" vorige sessie.** Kevin's eigen testzin "wat hebben python en kunst gemeen" (getypt vóór de intent-koppeling actief was) liep als gewone chattekst door `learn_from()`; `lemmatize_nl()` verminkte "gemeen" tot "geme", wat als associatie tussen python/kunst in `word_associations.json` belandde. Bevestigt het bredere, nog niet apart aangepakte patroon: elke testzin voor een nieuw commando kan zichzelf per ongeluk als ruis-associatie inschrijven zolang de herkenning nog niet volledig gekoppeld is. Kevin ruimde `bridg` én `geme` handmatig op (dezelfde 3-plekken-procedure als vorige sessie: eigen entry, binnen `python`, binnen `kunst`, plus `word_stats`).

**Testsuite: `tests/test_bridge_query.py` (17 tests), gebouwd NA de live-bevestiging (andersom dan bij `find_bridge()` zelf, op Kevin's keuze deze keer).** Test bewust NIET `find_bridge()` zelf opnieuw (zit al in `test_find_bridge.py`) — enkel de nieuwe routing-/handler-laag erbovenop: `TestBridgeQueryRegexPatroon` (5, inclusief een expliciete regressietest voor de "en als 2e woord"-bug), `TestGemeenTriggerBinnenDefinitie` (4, inclusief dat het niet overlapt met `compare_concepts`'s "verschil tussen"-zin), `TestOnBridgeQuery` (8 — ontbrekende woorden, module niet geladen, module-key-fallback, geen/1/meerdere bruggen, een exceptie die niet mag crashen). **Belangrijke beperking, expliciet genoteerd:** de regex-patronen en `on_bridge_query()`-logica zijn als geïsoleerde kopieën getest, niet als aanroepen op de echte `IntentRouter`/`ChatModule`-klassen (die hebben constructor-afhankelijkheden — `kevin_profile`, `sentiment_classifier`, `self_query`, etc. — die niet volledig gekend waren op het moment van schrijven). Bevestiging dat de ECHTE code werkt komt dus vooral uit de live-test in Nova zelf, niet enkel uit deze testsuite — bij een toekomstige wijziging aan de regex/handler moet de testkopie hier expliciet mee bijgewerkt worden. **Resultaat: `pytest tests/test_bridge_query.py -v` → 17 passed**, bevestigd op Kevin's eigen Windows-installatie.

**Eindstand punt 6b: afgerond.** `find_bridge()` nu bereikbaar via 3 ingangen: het (herstelde) debugcommando `bridge <w1> en/met <w2>`, de trigger "wat hebben X en Y gemeen", en de losse trigger "bridge X en/met Y" binnen een normaal gesprek.

---

## ✅ Layer 1 — `get_trending()`/`get_positive_words()`/`get_negative_words()` gebouwd, getest en gekoppeld aan debugcommando's (11 augustus 2026)

Laatste 2 van de 3 "nooit-gebouwde Advanced queries" uit `memory_layer1_roadmap.md` (zie "Volgende stappen" punt 6 in `nova_state.md`) opgepakt — punt 6 hiermee volledig afgerond. Puur symbolisch, geen ML/LLM nodig.

**`get_trending(window_days=7, top_k=10)` (`word_associations_learner.py`).** Geeft losse woorden terug (geen woordparen — Kevin's expliciete keuze), gebaseerd op de bestaande `first_seen`/`last_seen`/`frequency`-velden in `word_stats`. Score = `frequency × nieuwheid_factor`, waarbij `nieuwheid_factor` 1.0 is als het woord NIEUW is binnen het venster (`first_seen` ook binnen `window_days`) en 0.3 als het woord al langer bekend is maar recent nog actief (enkel `last_seen` binnen het venster). Woorden waarvan `last_seen` buiten het venster valt, tellen sowieso niet mee. Geplaatst direct vóór `get_word_sentiment()`.

**`get_positive_words(top_k=10, min_score=0.5)` / `get_negative_words(top_k=10, min_score=0.5)` (`word_associations_learner.py`).** Pure opvraag-wrappers bovenop de bestaande `get_word_sentiment()` — geen nieuwe sentiment-logica. Geven `(woord, score)`-tuples terug (niet enkel het kale woord), gesorteerd sterkste-eerst, met een minimumdrempel.

**Live testen na de eerste bouw-versie (zonder `min_score`, kale strings i.p.v. tuples) toonde een inhoudelijk probleem, geen technische bug:** met weinig data in `word_stats` kreeg bijna elk woord een verwaarloosbaar sentiment-scoretje (bv. 0.05), maar kwam dat woord tóch in de top-10 terecht puur om de lijst te vullen. Resultaat op Kevin's echte data: woorden als "snel", "goed", "top" en "krachtig" verschenen tegelijk in ZOWEL de positieve als de negatieve lijst — verwarrend, want het leek alsof Nova dacht dat "snel" negatief was. Opgelost door een `min_score`-drempel (standaard 0.5) toe te voegen: een woord verschijnt nu alleen als het er ook echt duidelijk uitspringt, anders is de lijst liever kort/leeg dan misleidend. Score wordt nu ook meegegeven in de output, zodat het verschil tussen een score van 0.05 en 0.90 meteen zichtbaar is.

**Bevestigd, geen wijziging nodig: dit raakt `sentiment_classifier.py` op geen enkele manier.** Kevin vroeg dit expliciet na tijdens de sessie — `sentiment_classifier.py` (in `modules/preferences/`) blijft de enige, echte sentiment-bron die `kevin_profile.py` gebruikt voor voorkeuren/afkeuren. `get_word_sentiment()` (en dus ook deze twee nieuwe methodes erbovenop) was en blijft bewust een aparte, zwakkere, symbolische schatting — dat stond al zo in de docstring vóór deze sessie, en wordt nergens vermengd met de classifier.

**Nieuwe debugcommando's `trending [<dagen>]` en `sentiment woorden` (`debug_commands.py`), zelfde fallback-patroon als `_associaties()`/`_bridge()`.** `trending` zonder argument gebruikt het standaardvenster van 7 dagen, `trending 14` geeft een aangepast aantal dagen mee. `sentiment woorden` toont beide lijsten met score erbij, of `(geen woorden boven de drempel)` als niets de drempel haalt. Toegevoegd aan `help debug` (`modules/help/topics/debug.py`), in het bestaande Layer 1-blok naast `associaties`/`bridge`.

**Testsuite: `tests/test_trending_sentiment_lists.py` (14 tests), gebouwd EN groen VÓÓR de live-test in Nova.** `TestGetTrending` (6 — nieuw woord wordt gevonden, nieuw weegt zwaarder dan oud bij gelijke frequency, niet-recent woord valt weg, sortering, `top_k`-limiet, lege data). `TestPositiveNegativeWords` (8, waarvan 2 tests specifiek de live-geconstateerde bug afdekken: `test_woord_kan_niet_in_beide_lijsten_tegelijk_zitten` en `test_drempel_filtert_zwak_scorend_woord_weg`, plus een test die bevestigt dat `min_score=0.0` de drempel expliciet kan opheffen). Isolatie via `tmp_path` voor `save_path`, `word_stats` in elke test rechtstreeks handmatig gevuld (geen `learn_from()`/PMI-berekening nodig). **Resultaat: `pytest tests/test_trending_sentiment_lists.py -v` → 14 passed**, bevestigd op Kevin's eigen Windows-installatie.

**Live getest en bevestigd in Nova:** `trending`/`trending 14` toonden zoals verwacht recente/nieuwe woorden uit Kevin's echte gesprekken. `sentiment woorden` toonde na de `min_score`-fix een schone, niet-overlappende lijst (`dank: 0.93`, `snel: 0.90`, `goed: 0.90`, `top: 0.90` positief; negatieve lijst leeg bij Kevin's huidige data — correct, geen bug, gewoon geen woord dat de drempel haalt).

**Eindstand punt 6: volledig afgerond.** Alle 3 oorspronkelijke "Advanced queries" (`find_bridge()`, `get_trending()`, `get_positive_words()`/`get_negative_words()`) nu gebouwd, getest en bereikbaar via debugcommando's. Nieuw open vervolgpunt vastgelegd als punt 6b in `nova_state.md`: een echte gespreks-intent-koppeling (zoals destijds bij `find_bridge()` ook een apart vervolgpunt was) is bewust nog niet gebouwd.

---

## ✅ `get_trending()` gekoppeld aan Nova's echte gesprekslogica — punt 6b afgerond, reactief EN proactief (11 augustus 2026)

Vervolg op de vorige entry. Anders dan bij `find_bridge()`'s punt 6b (waar bewust maar 1 van 2 opties gebouwd werd), zijn hier BEIDE kanten gebouwd in dezelfde sessie: een gespreks-intent (reactief) en een nieuw Layer 7-insight-type (proactief).

**Deel A — Reactief: `detect_trending_query()` (`intent_router.py`) + `on_trending_query()` (`chat.py`).** Exact hetzelfde stramien als `find_bridge()`'s `bridge_query`-koppeling. Belangrijk verschil in ontwerp: `get_trending()` heeft, anders dan `find_bridge()`/`compare_concepts()`, GEEN los woord als invoer nodig — het werkt over de hele `word_stats`-dataset. Daarom een aparte, losse `detect_trending_query()` (niet binnen `detect_definition()`, geen prefix-conflict met "wat is ") met 8 vaste, EXACTE triggerzinnen ("waar leer ik nu over", "wat heb ik je laatst geleerd", ...) in plaats van een regex met capture-groups. Toegevoegd aan `_build_intent_tabel_deel2()` direct na `bridge_query` — de `_emit_topic()`-aanroep gebeurt hier automatisch via de tabel-lus in `route()`, geen risico om dat handmatig te vergeten (in tegenstelling tot een losse tak binnen `detect_definition()`, waar dat wel telkens apart moet).

`on_trending_query()` volgt exact `on_bridge_query()`'s structuur: zelfde defensieve module-lookup (`word_associations_learner` met fallback op `word_associations`), zelfde "sterkste eerst, rest kort erachter"-format, zelfde stille afhandeling van een lege/ontbrekende module of een exceptie (geen crash, gewoon een nette voice-tekst).

**Deel B — Proactief: 5e Layer 7-insight-type `analyze_trending_topic()` + `_formuleer_trending()` (`emergence_engine.py`).** Volgt het vaste stramien van de bestaande 4 insight-types (zie de `analyze_knowledge_density()`-sectie voor het meest vergelijkbare voorbeeld, ook een aantal-gebaseerde schaal zonder natuurlijke 0-1-confidence). Bewust geen duplicaat van het bestaande `analyze_topic_frequency()`-insight ("woordverband"): dat toont het STERKSTE verband over de HELE geschiedenis (verandert nauwelijks van dag tot dag), dit nieuwe insight toont wat RECENT actief/nieuw is (`get_trending()`'s nieuwheid_factor) — een complementair, sneller wisselend signaal.

**Twee aparte drempels, bewust tegen Kevin's echte data gecontroleerd vóór het bouwen (dezelfde werkwijze als destijds bij `MIN_CO_OCCURRENCE_WOORDVERBAND`'s toevalstreffer-probleem):**

- `MIN_SCORE_VOOR_TRENDING = 5` — of een woord ÜBERHAUPT als insight-kandidaat meetelt (analoog aan `MIN_CO_OCCURRENCE_WOORDVERBAND`/`MIN_RELATIES_VOOR_KENNISDICHTHEID`).
- `LAYER4_DREMPELS["trending_topic"] = 10` — of het kandidaat-insight ook echt HARDOP gezegd mag worden. Bewust hoger dan `MIN_SCORE_VOOR_TRENDING`, zelfde redenering als overal elders: "noemenswaardig" is een lagere lat dan "hardop uitspreken".

Beide waarden gekozen na controle tegen Kevin's echte `get_trending()`-uitvoer (top-10 liep van score 7 t/m 26) — Kevin's expliciete akkoord gevraagd en gekregen vóór het bouwen, i.p.v. de waarden blind te verzinnen.

**`analyze_meta_patterns()` en `reflect()`'s sjabloon-dispatch uitgebreid** om het 5e insight-type mee te nemen — geen wijziging aan de bestaande confidence-gate (`_haalt_layer4_drempel()`) of timing-gate (`_mag_nu_spreken()`) nodig, die zijn al generiek genoeg voor een nieuw insight-type.

**Testsuite, twee bestanden, samen 36 tests, ALLEMAAL gebouwd EN groen VÓÓR de live-test in Nova:**

- `tests/test_trending_query.py` (20 tests) — `TestDetectTrendingQuery` (11, incl. een regressietest dat `bridge_query`-zinnen niet per ongeluk meematchen) en `TestOnTrendingQuery` (9 — module niet geladen, fallback-key, geen/1/meerdere resultaten, exceptie, module zonder de methode).
- `tests/test_emergence_trending_topic.py` (16 tests) — `TestAnalyzeTrendingTopic` (8), `TestFormuleerTrending` (2), en `TestReflectMetAlleInsightTypes` (6). **Deze laatste groep volgt bewust de vaste procesregel sinds bug #22#22 (zie `nova_changelog.md`): een volledige `reflect()`-aanroep met ALLE insight-types tegelijk wordt getest, niet enkel het nieuwe insight-type geïsoleerd** — inclusief een expliciete test dat `trending_topic` naast het bestaande `woordverband`-insight verschijnt zonder conflicten, en dat de timing-gate (`context_manager.can_interrupt() == False`) het nieuwe insight-type net zo goed stilhoudt als de bestaande 4.

**Live getest en bevestigd in Nova, beide delen tegelijk in dezelfde sessie:**

- Reactief: "waar leer ik nu over" en "wat heb ik je laatst geleerd" gaven beide correct hetzelfde antwoord ("gitaar", plus 4 vervolgwoorden), via de tone-pipeline (`STYLE KEY: warm_normaal`).
- Proactief: `emergence` toonde voortaan 5 insight-types i.p.v. 4, met `trending_topic` (confidence 26.00, "gitaar") die — terecht, 26 >= 10 — meteen hardop gezegd werd, naast de bestaande `woordverband`/`tijdspatroon`/`kennisdichtheid`/`personality_drift`. Herhaalde `emergence`-aanroepen bevestigden de sjabloonvariatie (`random.choice()` op opening/midden/afsluiting) werkt zoals bedoeld.

**Klein, bewust NIET opgelost cosmetisch punt:** de reactieve antwoordtekst kan een dubbel leesteken tonen wanneer de haakjes-toevoeging ("... (en ook over: X, Y)") samenvalt met een uitroepteken dat de tone-pipeline/expression_injector erachter plakt (bv. "...)!"). Bestaat vermoedelijk ook al bij `on_bridge_query()`'s vergelijkbare format, dus geen nieuw probleem — Kevin's expliciete keuze om dit te laten staan, puur cosmetisch, geen functionele impact.

**Eindstand punt 6b: volledig afgerond, beide invalshoeken gebouwd.** `get_trending()` nu bereikbaar via 3 ingangen: het bestaande debugcommando `trending [<dagen>]`, de nieuwe reactieve intent (8 triggerzinnen), en Nova's eigen proactieve initiatief via Layer 7. Nog open, bewust niet meegenomen (zie nova_state.md): `get_positive_words()`/`get_negative_words()`'s gespreks-koppeling, en `find_bridge()` proactief via Layer 7.

---

## ✅ `add_relation()` — source/confidence-parameter toegevoegd (13 augustus 2026)

Laatste openstaande stuk van "Volgende stappen" punt 4 (het overige deel — `status` correct afleiden bij `add_sense()`/`_teach_word()` — was al op 6 augustus 2026 afgerond als bijvangst van de trust-state-migratie). `RelationEngine.add_relation()` had nog steeds geen `source`-parameter en sloeg elke relatie hardgecodeerd op als `confidence: 1.0`/`source: "user"`/`status: "confirmed"`, ongeacht wie de aanroeper eigenlijk was.

**Gebouwd, `core/semantic.py`:**

- `RelationEngine.add_relation(subject, relation_type, target, sense_id=None, source="user", confidence=1.0)` — twee nieuwe optionele parameters, default zodanig gekozen dat bestaande aanroepen exact hetzelfde gedrag behouden. `status` wordt nu afgeleid met dezelfde regel als `SenseEngine.add_sense()`: `source == "user"` → `confirmed`, alles anders → `unverified`.
- De tweede, kortere `add_relation()`-facade verderop in hetzelfde bestand (de doorgeefmethode die `relation_engine.add_relation()` aanroept) kreeg dezelfde drie nieuwe parameters, en geeft ze nu correct door — zonder deze aanpassing zou een toekomstige aanroeper via de facade nooit bij de nieuwe functionaliteit kunnen, ook al zou `RelationEngine` het al ondersteunen.

**Bevestigd: geen enkele bestaande aanroeper geraakt.** Nagekeken in `core/semantic.py` zelf: enkel twee plekken roepen `add_relation()` aan (`handle_confirm()` en de facade-wrapper), geen van beide geeft `source` mee — beide vallen dus terug op de nieuwe default `"user"`. Ook `wikipedia_teacher.py`, `concept_overview.py` en `contradiction_checker.py` nagekeken: geen van de drie roept `add_relation()` aan, dus geen van deze bestanden hoefde aangepast te worden.

**Testsuite: `tests/test_add_relation_source.py` (8 tests), gebouwd EN groen vóór afronding.** `TestAddRelationBestaandGedragOngewijzigd` (2 — default source blijft "user", `sense_id` werkt nog zoals voorheen), `TestAddRelationMetSource` (4 — `source="user"` → confirmed, `source="auto"`/`"wikipedia"` → unverified, confidence wordt correct doorgegeven), `TestAddRelationDuplicateCheckBlijftWerken` (1 — een duplicate met andere source/confidence overschrijft de bestaande relatie niet), `TestAddRelationFacadeWrapper` (1 — sense_id/source/confidence worden correct doorgegeven via de facade).

**Resultaat: `pytest tests/test_add_relation_source.py -v` → 8 passed**, bevestigd op Kevin's eigen Windows-installatie.

**Eindstand punt 4: volledig afgerond.** Een toekomstige aanroeper (bv. een ooit te bouwen `auto_extract`-relatie-module, zie de code-commentaar die destijds al op deze uitbreiding vooruitliep) kan voortaan `source="auto"` meegeven en krijgt automatisch de juiste `unverified`-status — zonder dat bestaande code ergens aangepast moest worden.

---

## ✅ Punt 7 — Topic Suggestions: proactieve, tijdstip-gebaseerde suggesties (topic_events_roadmap.md Fase 5, 13 augustus 2026)

Laatste openstaande gat in de topic-events-keten (Fase 1-4 waren al volledig af sinds 29 juli 2026): Nova die ONGEVRAAGD een sjabloonzin uitspreekt op basis van een topic-tijdspatroon, bv. "Het is 19u, wil je een potje schaken?" omdat dat het gebruikelijke moment is.

**Nieuwe module: `modules/knowledge/topic_suggestions.py`.** `TopicSuggestions.check_suggesties()` loopt over een eigen, bewust kleine `TOPIC_WHITELIST` (voorlopig enkel `{"chess"}`) en checkt per topic `pattern_matcher.is_pattern_active("topic_detected:<naam>")` + `context_manager.can_interrupt()`. Bij een match: publiceert de sjabloonzin naar `layer4_response`, en onthoudt het uur/de dag in een eigen state-bestand (`data/topic_suggestion_state.json`) zodat hetzelfde topic niet elke minuut opnieuw voorgesteld wordt binnen hetzelfde uur.

**Bewust een NIEUWE, eigen `_topic_naam_labels`-tabel, niet emergence_engine.py's bestaande tabel hergebruikt.** Die bestaande tabel bevat ook topics (`weer`, `rekenen`, `definities`) waarvoor "wil je een potje X?" nooit gepast zou zijn — een eigen, kleinere tabel voorkomt dat een toekomstige toevoeging aan de ándere tabel hier per ongeluk ook een ongepaste suggestie zou triggeren. Whitelist-principe (zelfde reden als `INSIGHT_WAARDIGE_ACTIVITEITEN`, 30 juli 2026): nieuwe topics (Plex, dammen, Go, ...) zijn standaard UITGESLOTEN totdat Kevin ze hier bewust toevoegt.

**Bewust NIET meegenomen: "coderen" als suggestie.** Expliciet overwogen tijdens het ontwerp — `coderen` bestaat enkel als `activity_started:coderen` (afgeleid uit het actieve venster), niet als `topic_detected:coderen` (een expliciete uitspraak van Kevin). "Wil je coderen?" zou bovendien raar klinken als trigger juist ontstaat *omdat* Kevin al aan het coderen is. Andere soort event, ander soort vraagvorm — bewust buiten deze module gehouden.

**Koppeling `main.py`:** nieuwe constante `TOPIC_SUGGESTIONS_CHECK_INTERVAL_MINUTEN = 10` + een nieuw blok in `achtergrond_loop()`, exact hetzelfde patroon als `contradiction_checker`/`emergence_engine` hierboven (eigen spam-preventie zit al in de module zelf, dus een kortere interval verhoogt geen spam-risico).

**Koppeling `module_loader.py` — twee wijzigingen, niet één.** `TopicSuggestions` heeft `pattern_matcher` én `context_manager` nodig, geen `sem` — zou dus via de generieke dynamische scan verkeerd geladen worden (`sem` zou als `pattern_matcher`-argument doorgegeven worden, wat GEEN `TypeError` geeft omdat beide parameters een default hebben, en dus stil een foute instantie zou opleveren die pas later crasht). Twee aanpassingen nodig: (1) een expliciete uitsluiting op bestándsnaam (`if mod == "topic_suggestions": continue`) in de generieke lus — bewust NIET op `group` zoals bij `debug_commands`, want `modules/knowledge/` bevat ook `contradiction_checker.py`/`concept_overview.py` die wél gewoon via de generieke scan moeten blijven lopen; (2) een nieuwe, handmatige laadstap (3E-2) na Emergence Engine, vóór Debug Commands, die `pattern_matcher`/`context_manager` expliciet uit `loaded_modules` haalt en doorgeeft.

**Nieuw, niet-destructief debug-commando: `topic suggesties`.** Nieuwe methode `status_nu()` in `topic_suggestions.py` toont per gewhitelist topic de huidige status (patroon actief? mag onderbreken? al voorgesteld dit uur? zou nu spreken?) zonder de spam-preventie-state te wijzigen of iets te publiceren — analoog aan `contradiction_checker.alle_contradicties_nu()`. Apart commando `topic suggesties forceer` roept `check_suggesties()` écht aan (publiceert een echte `layer4_response` als er een geschikt moment is, wijzigt de state net als de echte achtergrondcheck). `modules/help/topics/debug.py` aangevuld met beide.

**Testsuite: `tests/test_topic_suggestions.py` (25 tests), gebouwd EN groen vóór en na de live-koppeling.** `TestCheckSuggestiesGeenPatternMatcher` (1), `TestCheckSuggestiesActiefPatroon` (2), `TestCheckSuggestiesTimingGate` (2 — incl. het "nooit stiller dan voorheen"-principe bij ontbrekende context_manager), `TestCheckSuggestiesSpamPreventie` (3), `TestCheckSuggestiesWhitelist` (1), `TestCheckSuggestiesExceptieAfhandeling` (1), `TestSjabloonVoor` (2), `TestStatusNu` (10 — de nieuwe read-only statusmethode), `TestInitModule` (1). Pattern_matcher/context_manager als lichte stubs (`StubPatternMatcher`/`StubContextManager`), geen echte zwaardere implementaties nodig voor deze isolatie-tests.

**Resultaat: `pytest tests/` → 292 passed (waaronder alle 25 nieuwe), geen regressies.** Bevestigd op Kevin's eigen Windows-installatie, inclusief de volledige bestaande testsuite ernaast.

**Live getest en bevestigd in Nova (13 augustus 2026):** opstart toont `[TopicSuggestions] module geladen` en `[ OK ] topic_suggestions (1 ms)` — de handmatige module_loader-stap werkt correct. Debug-commando `topic suggesties` toont correct `patroon actief=False, mag onderbreken=False` (Kevin was op dat moment actief aan het typen, en er was nog geen genoeg observaties op dat exacte uur) — eerlijk, verwacht gedrag, geen bug. `topic suggesties forceer` deed terecht niets zichtbaars zolang `patroon_actief=False` (stopt bij de eerste check in `check_suggesties()`). Volledige eind-tot-eind-flow (een échte, hoorbare "wil je een potje schaken?"-melding) nog niet live gezien — vereist genoeg schaak-observaties op hetzelfde uur, wat pas met verder, echt gebruik vanzelf ontstaat.

**Bekende, bewust ONgekoppelde afhankelijkheid met punt 2 (fijner tijdsraster in Layer 2, nog niet ingepland):** `topic_suggestions.py`'s spam-preventie-sleutel (`f"{vandaag}:{huidig_uur}"`) is hardgecodeerd op uur-niveau. Mocht punt 2 ooit gebouwd worden (additief, zoals daar al vastgelegd), zou `topic_suggestions.py` daar NIET automatisch van meeprofiteren — een fijnere "om het half uur"-suggestie zou een apart, klein vervolgstukje in deze module zelf vereisen. Kanttekening toegevoegd op beide plekken in `nova_state.md` (punt 2 zelf + de uitgebreide "Idee (nog niet ingepland)"-sectie) zodat dit niet vergeten wordt.

**Eindstand punt 7: volledig afgerond.** Topic-events-keten nu compleet van Fase 1 t/m 5: elke herkende intent publiceert een topic, Layer 2 telt het, en Nova kan er — mits genoeg data en een geschikt moment — nu ook zelf ongevraagd op terugkomen.

---

## ✅ `memory_query` toegevoegd aan `_CLASSIFIER_ACTIE_REGISTER` + bug #38 (16 augustus 2026)

Vervolg op het generieke actie-koppelingswerkpunt. **Belangrijk om vooraf te verduidelijken:** dit is NIET hetzelfde als punt 14/#41 hierboven (`detect_memory_query()`, 16 augustus, al volledig afgesloten met 30 tests) — dit is een aanvullend vangnet erbovenop, geen vervanging of dubbel werk. Punt 14's `detect_memory_query()` herkent exacte, vaste zinsvormen via regex (bv. letterlijk "wat heb ik je al gevraagd over X"). Deze toevoeging vangt zinnen op die diezelfde regex MIST maar die de Intent Classifier op taalgebruik toch als `memory_query` herkent — exact hetzelfde soort aanvullende laag als bij alle andere `_CLASSIFIER_ACTIE_REGISTER`-categorieën (weather, chess, math, ...).

**Ontwerp — twee varianten, net als bij punt 14 zelf:**

- **Algemeen** ("waar praten we vaak over", geen specifiek onderwerp) — publiceert direct `{"keyword": None}`, geen tussenvraag. Kevin's expliciete wens: zo'n zin moet DIRECT naar het algemene resultaat gaan, geen extra rondje.
- **Specifiek onderwerp** ("wat vroeg ik ook alweer over koffie") — het woord kan niet simpelweg herwonnen worden (dezelfde regex die het al miste, nog eens proberen verandert niets — zelfde principe als bij preference). Daarom een tussenvraag: "Over welk onderwerp wil je dat weten?"

**Hoe de twee varianten uit elkaar gehouden worden ná een classifier-gok, zonder de classifier zelf te splitsen in twee categorieën:** een lichte, gerichte regex-check (`_lijkt_memory_query_algemeen()`) op signaalwoorden ("vaak"/"meestal"/"meest"/"regelmatig") met een uitsluiting voor "over &lt;woord&gt;"-constructies. Bewust GEEN twee aparte classifier-categorieën (overwogen en afgewezen) — zelfde redenering als bij identity/self_architecture destijds: te weinig natuurlijke taalvariatie in de algemene variant om een eigen categorie te rechtvaardigen, en een reëel risico op verwisseling tussen twee semantisch dichtbij elkaar liggende sub-categorieën. Bij een foute inschatting van deze lichte check is het gevolg onschadelijk (hooguit een overbodige of ontbrekende tussenvraag, nooit een verkeerd resultaat).

**Nieuw in `intent_router.py`:**

- `self._pending_memory_query_woord` (nieuwe state in `__init__`) — onthoudt dat er een openstaande tussenvraag is.
- `_MEMORY_QUERY_ALGEMEEN_REGEX`/`_MEMORY_QUERY_SPECIFIEK_REGEX` + `_lijkt_memory_query_algemeen()` — de lichte classificatie tussen de twee varianten.
- `_actie_memory_query_classifier()` — kiest op basis daarvan: direct publiceren, of de tussenvraag stellen.
- `_MEMORY_QUERY_NEGATIEF_ANTWOORD` + `verwerk_memory_query_woord_antwoord()` — verwerkt het antwoord op de tussenvraag; een leeg of expliciet negatief/onzeker antwoord ("weet niet", "geen", ...) valt netjes terug op het algemene resultaat i.p.v. de vraag te laten doodlopen.
- Nieuwe check `-1F.5` in `route()`, na de bestaande preference-tegenhanger (`-1E`) en vóór de al bestaande `-1F` (Bug #32-fix, sense-reactivatie) — zelfde voorrangsprincipe: als Nova net deze vraag stelde, mag het antwoord niet door een andere, generieke intent opgevangen worden.
- `"memory_query": _actie_memory_query_classifier` toegevoegd aan `_CLASSIFIER_ACTIE_REGISTER`.

**Bewust en correct verschil met punt 14:** publiceert naar hetzelfde `intent_memory_query`-event, maar met `_emit_topic(bron="classifier")` i.p.v. punt 14's `bron="detect"`. Dat is geen inconsistentie — enkel `bron="detect"`-matches worden door de Intent Classifier zelf als betrouwbare trainingsdata vertrouwd (Fase 6-principe, al langer elders in dit bestand toegepast: nooit leren van de classifier's eigen, minder zekere gokken, om zelfbevestigend-leren te vermijden).

**Trainingsdata:** `memory_query` bestond nog niet als categorie in `training_data.json` (`_categorieen()` in `intent_classifier.py` is volledig generiek — leidt de categorieënlijst automatisch af uit de aanwezige labels, geen enkele codewijziging nodig om een 11e categorie toe te voegen). In twee rondes 16 nieuwe voorbeelden toegevoegd (4 → 18 totaal): eerste ronde 10 stuks (4 algemeen, 6 specifiek met verschillende onderwerpen: schaken/koffie/python/voetbal/werk/reizen), tweede ronde 6 stuks nadat de algemene variant nog te laag scoorde na de eerste hertraining (0.15-0.27, onder de `0.30`-drempel) — waaronder de drie live-geteste zinnen zelf, de sterkste soort trainingsdata. Elke toegevoegde zin vooraf bevestigd als NIET matchend met de bestaande punt-14-regex (anders zou de classifier-route nooit bereikt worden, zinloze trainingsdata).

**Bug #38 gevonden tijdens het testen en gefixt:** `memory_query` ontbrak in zowel `_CLASSIFIER_LABEL_NL_VRAAG` als `_CLASSIFIER_LABEL_NL_BEVESTIGING` — de bevestigingsvraag toonde daardoor de rauwe labelnaam ("Bedoel je dat je memory_query?") in plaats van natuurlijke tekst. Beide mappings aangevuld: `"iets wil weten over een eerder gesprek"` resp. `"iets weten over een eerder gesprek"`. Live bevestigd na de fix: "Bedoel je dat je iets wil weten over een eerder gesprek?".

**Live end-to-end bevestigd (16 augustus 2026), beide varianten en de bugfix:**

- **Specifiek:** "wat vroeg ik ook alweer over koffie" → classifier twijfel (0.3046) → bevestigd (met de gefixte, natuurlijke tekst) → tussenvraag → "koffie" → `intent_memory_query` met `keyword="koffie"` → correct, herhaald resultaat via punt 14's bestaande afhandeling ("Je hebt me al 4 keer iets gevraagd over 'koffie'").
- **Algemeen:** "waarover praten we het meest" → na de tweede trainingsronde (18 voorbeelden): confidence 0.3154, twijfel → bevestigd → DIRECT (geen tussenvraag) `intent_memory_query` met `keyword=None` → correct, algemeen resultaat via `get_trending()` ("We hebben het opvallend vaak over 'weer' gehad...").
- **Terugval getest:** een onzinnig/leeg woord-antwoord op de tussenvraag werd correct doorgegeven en netjes afgehandeld door de ontvangende module (geen crash, "Ik vind niets terug over ... in onze eerdere gesprekken").

---

## ✅ Punt 7 — Interruption Learning Fase 6: tijdsvenster-verfijning (18 augustus 2026)

Optioneel, additief puntje uit `interruption_learning_roadmap.md`'s eigen Fase-roadmap (Fase 1-5 al sinds 22 juli 2026 volledig af): Nova leerde tot nu toe enkel OF storen bij een activiteit meestal oké was, niet WANNEER binnen die activiteit. Twee tegenovergestelde patronen (bv. "vroeg in coderen bijna nooit oké" vs. "laat in coderen meestal wel oké") werden gemiddeld tot één vage confidence-score die bij geen van beide momenten goed paste.

**Gebouwd, `core/interruption_tracker.py`:**

- `VENSTER_GRENS_MINUTEN = 20` + `_bepaal_venster(tijd_sinds_start)` — vertaalt minuten-sinds-activiteit-start naar `"vroeg"`/`"laat"`, of `None` als geen tijd meegegeven wordt.
- `record_feedback()` telt nu, NAAST het bestaande activiteit-brede totaal (ongewijzigd), ook apart per venster in een nieuwe `"vensters"`-substructuur — puur additief, geen bestaand gedrag verandert voor aanroepen zonder `tijd_sinds_start`.
- `get_confidence()`/`has_enough_data()` kregen een nieuw, optioneel `tijd_sinds_start`-argument. Zonder dit argument: exact het oude, activiteit-brede gedrag. Met dit argument: venster-specifieke score/drempelcheck. `has_enough_data()` checkt de drempel (`MIN_OBSERVATIES = 5`) per venster apart — een activiteit kan in totaal ruim genoeg observaties hebben terwijl één venster daarbinnen nog te dun bezet is (kernscenario, expliciet getest).
- Backward-compatible met bestaande, al opgeslagen data: activiteiten zonder `"vensters"`-sleutel (van vóór deze uitbreiding) krijgen die er bij de eerstvolgende `record_feedback()`-aanroep alsnog automatisch bijgemaakt, geen crash/migratie-stap nodig.

**Koppeling `response_engine.py`/`session_watcher.py`:** `beslis_interruption_gedrag()` kreeg een nieuw, optioneel derde argument `tijd_sinds_start`, dat het rechtstreeks doorgeeft aan `tracker.has_enough_data()`/`tracker.get_confidence()`. `session_watcher.py`'s `check_activity_interruption()` berekent dit nu (zelfde berekening die `_on_pending_answered()` al langer deed voor `record_feedback()`) en geeft het mee bij het BESLISSEN, niet enkel bij het achteraf registreren van feedback.

**Koppeling `debug_commands.py`:** beide bestaande commando's uitgebreid met een optioneel tijd-argument, puur om te kunnen testen zonder 20 minuten te hoeven wachten — `interruption test <activiteit> <ja|nee> <aantal> [tijd_min]` en `interruption gedrag <activiteit> [tijd_min]`. `modules/help/topics/debug.py` bijgewerkt met de nieuwe syntax.

**Testsuite: `tests/test_interruption_tracker_fase6.py` (11 tests), gebouwd EN groen vóór de live-koppeling.** `TestBackwardCompatibiliteit` (4 — oude aanroepen/data zonder venster blijven ongewijzigd werken), `TestVensterVerfijning` (6 — vroeg/laat apart geteld, venstergrens exact op 20.0 minuten als expliciete grenswaarde-test, venster-specifieke confidence, het kernscenario "activiteit-breed genoeg data maar één venster te dun", onbekende activiteit geeft nette `None`/`False`), `TestPersistentie` (1 — venster-data overleeft een save/load-cyclus, simuleert een `/reboot`). Isolatie via `tmp_path`, zelfde conventie als de rest van de testsuite.

**Resultaat: `pytest tests/` → 374 passed (waaronder alle 11 nieuwe), geen regressies.** Bevestigd op Kevin's eigen Windows-installatie.

**Live getest en bevestigd in Nova (18 augustus 2026):** `interruption test coderen ja 5 10` registreerde correct 5x in het "vroeg"-venster (`vensters.vroeg.totaal_pogingen: 5`, `vensters.laat` bleef op 0). `interruption gedrag coderen 30` gaf terecht `vraag_eerst`/`confidence: None` terug — het "laat"-venster had op dat moment nog 0 observaties, dus `has_enough_data()` viel correct terug op het voorzichtige standaardgedrag in plaats van een onbetrouwbare score te gebruiken.

**Eindstand punt 7 (Interruption Learning): volledig afgerond, inclusief het optionele Fase 6-stuk.** Nova kan nu, zodra er genoeg observaties per venster zijn, verschillend reageren op "net begonnen" versus "al een tijdje bezig" binnen dezelfde activiteit.

---

## ✅ Response Variant Learning — Fase 1+2, plus koppeling response_pipeline.py/conversation_engine.py (20 augustus 2026)

Volledige originele roadmap: `response_variant_learning_roadmap.md` (bewust los van elkaar geplande Fase 1/Fase 2, zie dat document voor het volledige "waarom niet meteen duimpjes"-afwegingskader). Beide open vragen uit de roadmap zijn tijdens deze sessie beantwoord.

**Correctie op de roadmap-tekst zelf, ontdekt tijdens het bouwen:** de roadmap verwees naar "`microlearning.py`'s bestaande sentiment-classifier" als bron voor Fase 2. Bij het lezen van de echte broncode bleek dat fout: `identity/personality/microlearning.py` classificeert frustratie/waardering/interesse/verwarring/focus/kilte (Layer 6, traits-bijsturing) — een volledig ANDER, apart bestand, `modules/preferences/sentiment_classifier.py`, geeft de echte positief/neutraal_gemengd/negatief-nuance terug die Fase 2 nodig had. Fase 2 is gebouwd tegen de juiste, echte classifier.

**Fase 1 (logging, altijd actief, geen classifier nodig):** `response_engine.py`'s `_kies_variant()` publiceert bij elke keuze een `variant_gekozen`-event. Nieuwe module `modules/response_learning/variant_feedback_logger.py` (event_bus-subscriber op `variant_gekozen` + `raw_user_message`) logt dit naar een APART trainingsbestand `data/variant_feedback.jsonl` — expliciete keuze van Kevin, i.p.v. memory.py's automatische wildcard-opslag in `interactions.jsonl`, om dit makkelijk apart te kunnen analyseren voor de drempel-vraag (zie hieronder). `random.choice()`-gedrag blijft in Fase 1 volledig ongewijzigd.

**Bewust weggelaten t.o.v. de letterlijke roadmap-tekst:** het `personality_style`-veld in het event. `_kies_variant()` heeft dat vandaag niet beschikbaar — dat is `response_engine.py`'s eigen, nog niet gebouwde Fase 7 ("tone_engine.py/personality_engine.py laten meespelen in welke variant gekozen wordt"). Geen gok, geen placeholder-waarde — het veld ontbreekt simpelweg totdat die Fase 7 gebouwd wordt (nu apart vastgelegd als nieuw werkpunt 21 in `nova_state.md`'s "Volgende stappen").

**Fase 2 (gewogen keuze, klassiek ML — TF-IDF-achtig scikit-learn model, geen LLM):** koppelt Kevin's EERSTVOLGENDE bericht na een variant-keuze aan die keuze via `sentiment_classifier.classificeer()`. Belangrijke ontwerpkeuzes, elk met Kevin afgestemd vóór het bouwen:

- **Geen `grof_sentiment`-argument doorgeven.** Dat argument is voor voorkeur-zinnen met een al bekend regex-resultaat (`intent_router.py`'s `_ontleed_voorkeur_zin()`) — een gewone reactie-zin op een Nova-antwoord heeft dat niet. Zonder geladen model valt `classificeer()` anders terug op een HARDCODED "positief" als terugvalwaarde — dat zou zonder correctie stilzwijgend valse "positief"-data in het trainingsbestand plaatsen zolang er nog geen sentiment-model getraind is. Oplossing: `variant_feedback_logger.py` roept `classificeer()` enkel aan als `sentiment_classifier.model` niet `None` is; anders blijft `reactie_sentiment` eerlijk `None`.
- **Precies 1 open koppeling per `sjabloon_naam` tegelijk.** Een nieuwe variant-keuze voor hetzelfde sjabloon, vóórdat de vorige een sentiment kreeg, laat de vorige koppeling permanent los (blijft `None`) i.p.v. het aan het verkeerde bericht te koppelen — voorkomt dat Kevins TWEEDE vraag (zonder eerst op het eerste antwoord te reageren) ten onrechte als reactie op de eerste variant-keuze telt.
- **Drempel `MIN_OBSERVATIES_PER_VARIANT = 8`** (klasse-attribuut, makkelijk aanpasbaar): hoog genoeg om niet op 1-2 toevalstreffers te reageren, laag genoeg om binnen redelijke tijd bij normaal gebruik haalbaar te zijn. Startwaarde, geen definitieve keuze.
- **Nooit gewicht 0** (`MIN_GEWICHT = 0.05`): een variant met enkel negatieve reacties houdt altijd een kleine kans. Varianten zonder eigen observaties krijgen het NEUTRALE gewicht (score 0.5), niet 0 — voorkomt dat een variant onterecht bestraft wordt puur omdat hij toevallig minder vaak gekozen werd.
- **Werkt PER sjabloon_naam, niet in 1 globale pot** — bewust, om ruis-gevoelige sjablonen (bv. `onbekend`, waar Kevins reactie meer over de TELEURSTELLING gaat dan over de FORMULERING) niet te laten vermengen met sjablonen waar de formulering wél het verschil maakt (`definitie`/`met_associatie`). Geen apart uitsluitingsmechanisme nodig — de drempel + het neutrale gewicht vangen dit vanzelf op: ruizige sjablonen halen de drempel simpelweg trager of nooit.

**Open vraag 2 beantwoord: koppeling naar `response_pipeline.py`/`conversation_engine.py`, met een gedeelde, herbruikbare kies-functie.** In plaats van `_kies_variant()`'s logica te dupliceren in twee extra bestanden (risico: een toekomstige bugfix moet dan op 3 plekken apart doorgevoerd worden), kwam er een nieuw, puur functioneel bestand `modules/response_learning/variant_kiezer.py` met 1 functie `kies_variant()` — bevat exact dezelfde gewogen/random-keuze- en event-publish-logica. `response_engine.py`'s `_kies_variant()` is zelf ook omgebouwd om deze gedeelde functie aan te roepen (behoudt enkel zijn eigen `.format()`-stap eromheen), i.p.v. de logica dubbel te laten bestaan.

`variant_kiezer.kies_variant()` ondersteunt een nieuwe, optionele `uitsluiten_indices`-parameter: nodig voor `conversation_engine.py`'s activiteit-opening met een `{duur}`-invulplek (mag niet gekozen worden als er geen duur-tekst beschikbaar is). BELANGRIJK ontwerpdetail: de variant-LIJST wordt hierbij nooit zelf gefilterd — dat zou de index-betekenis laten verschuiven tussen aanroepen (index 0 zou dan soms iets anders betekenen), wat `get_gewichten()`'s scores door elkaar zou husselen. In plaats daarvan wordt het gewicht van een uitgesloten index simpelweg op 0 gezet vóór het kiezen zelf, met de volledige, vaste lijst en dus stabiele indices.

**Nieuwe gekoppelde sjablonen (11 totaal, elk met eigen `sjabloon_naam`):**

- `response_engine.py` (ongewijzigd sinds eerdere sessies, nu via de gedeelde functie): `definitie`, `met_associatie`, `is_a_fallback`, `onbekend`, `timing_hint`, `interruption_vraag`, `interruption_ga_door`
- `response_pipeline.py`, nieuw: `fallback_algemeen` (de 5 kernzinnen van `on_fallback()`'s standaard-sjabloon)
- `conversation_engine.py`, nieuw: `activiteit_observatie_opening` + `activiteit_observatie_afsluiting` (apart gelogd, i.p.v. als 1 samengevoegde zin — anders zou sentiment nooit specifiek kunnen aangeven welke van de twee helften beter landde), en voor mood: `mood_overprikkeld_opening` / `mood_energiek_opening` / `mood_rustig_opening` als DRIE VOLLEDIG APARTE sjablonen (bewust, want deze drie worden nooit in dezelfde situatie gekozen — eerlijk tegen elkaar laten concurreren voor gewichten zou appels met peren vergelijken) + gedeelde `mood_afsluiting`.

**Bekende, aanvaarde beperking (bewust laten staan):** `response_engine.py`'s `timing_hint`-sjabloon wordt binnen dezelfde `generate()`-aanroep vlak na `met_associatie`/`definitie` gekozen en samengevoegd tot 1 zin — Kevins reactie op die ene samengestelde zin koppelt zich dus aan BEIDE sjablonen tegelijk, ook al gaat het eigenlijk om 1 antwoord. Bewust niet opgelost: `timing_hint` heeft maar 3 functioneel identieke, korte varianten zonder betekenisvol verschil, dus de "vervuilde" sentiment-koppeling heeft in het slechtste geval geen enkel merkbaar effect (`MIN_GEWICHT`-garantie blijft gelden).

**Twee losse bugs gevonden en gefixt tijdens deze sessie, geen van beide onderdeel van de oorspronkelijke scope:**

1. **`variant_feedback_logger` werd dubbel geladen.** `module_loader.py`'s generieke dynamische module-scan (stap 3) ving de nieuwe module óók op via `module.init_module(event_bus, sem)` — dat geeft GEEN `TypeError` (want `sentiment_classifier` heeft een default), dus `sem` (de semantic-module) werd stilzwijgend als `sentiment_classifier` doorgegeven aan een EERSTE, foute instantie, die zich ook al abonneerde op `variant_gekozen`/`raw_user_message`. Naast de daarna correct geladen tweede instantie (stap 3B-2, met de echte `sentiment_classifier`) bleven dus 2 subscribers actief — elk `variant_gekozen`-event werd dubbel gelogd. Exact dezelfde valkuil die `module_loader.py` zelf al 2x eerder documenteerde (`topic_suggestions`, `emergence_engine`) — nu een derde keer, dit keer bij een eigen nieuwe module. Live bevestigd: `variant_feedback.jsonl` bevatte 2 identieke regels per keuze, met exact hetzelfde tijdstip tot op de microseconde. Fix: expliciete `if mod == "variant_feedback_logger": continue` toegevoegd aan de scan-lus, zelfde patroon als de twee eerdere gevallen. Live herbevestigd na de fix: precies 1 regel per keuze.
2. **`tests/test_pattern_matcher.py::test_anomalie_bij_sterk_afwijkend_uur_na_betrouwbaar_patroon` faalde, niet gerelateerd aan Response Variant Learning zelf** — puur toevallig ontdekt doordat de volledige testsuite gedraaid werd als vast onderdeel van de workflow. Oorzaak: een hardcoded testdatum (11 augustus 2026) viel buiten `pattern_matcher.py`'s `get_anomalies(days=7)`-cutoff-venster t.o.v. de ECHTE systeemklok (20 augustus 2026, 9 dagen later) — de detectielogica zelf werkte perfect (bevestigd via de captured stdout: de anomalie werd wél gedetecteerd), enkel de test was "verlopen" door tijdsverloop, geen enkele productiecode was stuk. Fix: de test gebruikt nu `datetime.now()`-relatieve datums i.p.v. een vaste kalenderdatum. Beide versies (kapot/gefixt) expliciet getest om te bevestigen dat de fix de juiste oorzaak raakt.

**Tests:** `tests/test_variant_feedback_logger.py` (13 tests) + `tests/test_variant_kiezer.py` (9 tests) — beide inclusief counter-tests die de kernfixes tijdelijk breken om te bevestigen dat de tests écht falen zonder de fix (nooit gokken zonder geladen model; `uitsluiten_indices` wint altijd, ook van een hoog gewicht). `pytest tests/` → **396 passed**, bevestigd op Kevin's eigen Windows-installatie, geen regressies.

**Live end-to-end bevestigd in Nova (meerdere sessies, 20 augustus 2026):** Fase 1-logging voor `definitie`/`met_associatie`/`onbekend`/`timing_hint` (inclusief de correcte variant-index en entity per regel); Fase 2-sentiment-koppeling met de échte classifier (`positief`/`neutraal_gemengd`/`negatief`, incl. verwachte ruis zoals "dank je!" dat als `negatief` classificeerde — een proxy-signaal-onnauwkeurigheid van `sentiment_classifier.py` zelf, geen bug in Response Variant Learning); de "twee vragen zonder tussenliggende reactie"-situatie (enkel de laatste variant-keuze kreeg de koppeling, zoals ontworpen); en na de dubbele-logging-fix: `fallback_algemeen`/`activiteit_observatie_opening`/`activiteit_observatie_afsluiting` loggen correct vanuit `response_pipeline.py`/`conversation_engine.py`, elk met de juiste sjabloon_naam en zonder dubbele regels.

### Emotie-triggers uitgebreid — meerdere trigger-bronnen + last_trigger-bugfix (22 augustus 2026)

**Uitgangspunt (voorheen nova_state.md punt 9):** `emotion.apply_trigger()` werd in de hele codebase maar op één plek aangeroepen (`response_pipeline.py`'s `on_greeting()`, altijd hardcoded `"excitement"`). Overige triggers uit `emotion_rules.json` (`interest`, `confusion`, `frustration`, `focus`) bestonden al als kant-en-klare regels, maar werden nergens geactiveerd buiten een groet.

**Oplossing: hergebruik van het bestaande signaal-classificatiemodel (Layer 6 Fase 6).** In plaats van een nieuwe, aparte detectie te bouwen, stuurt `microlearning.py`'s al-bestaande signaalherkenning (`frustratie`/`waardering`/`interesse`/`verwarring`/`focus`/`kilte`, via `signal_model.pkl`) nu ook door naar `emotion_engine.apply_trigger()` — één signaal, twee bestemmingen (traits.json blijft ongewijzigd bijgewerkt, emotion_state.json krijgt er nu ook een update bovenop).

**Wijzigingen:**

- `response_pipeline.py`: `self.emotion` wordt nu ook geregistreerd via `event_bus.register_module("emotion", self.emotion)`, naast de al bestaande `"personality"`-registratie — nodig zodat andere modules bij dezelfde actieve `EmotionEngine`-instantie kunnen.
- `emotion_rules.json`: twee nieuwe triggers toegevoegd, `waardering` en `kilte`, in dezelfde stijl/structuur als de bestaande vijf. Beide zonder `overflow_behavior` (geen opjagende triggers, vallen in `apply_trigger()`'s rustige afkoelingstak).
- `microlearning.py`: `_verwerk_signaal()` roept nu, bovenop de bestaande trait-tellers, ook `_apply_emotion_trigger_indien_van_toepassing()` aan, via een nieuwe `_SIGNAAL_NAAR_EMOTION_TRIGGER`-mapping (`frustratie→frustration`, `interesse→interest`, `verwarring→confusion`, `focus→focus`, `waardering→waardering`, `kilte→kilte`). Faalt stil (try/except) als `personality`/`emotion` nog niet geregistreerd zijn — zelfde beschermende stijl als de rest van dit bestand.

**Bugfix, live ontdekt tijdens het testen van bovenstaande (zie `emotie debug`-sessie 22 augustus 2026):** `emotion_engine.py`'s `apply_trigger()` werkte `state["last_trigger"]` nergens bij — enkel `last_reaction`/`last_recovery_hint` kregen een update. Viel nooit op zolang `"excitement"` (via een groet) de enige trigger-bron was (het veld toonde toevallig altijd de juiste waarde, er was er maar 1). Zodra `frustration`/`waardering`/`kilte` ook gingen triggeren, bleef `last_trigger` permanent op `"excitement"` hangen. Gefixt met één regel: `self.state["last_trigger"] = trigger`, vlak voor de bestaande mood/intensity-update in `apply_trigger()`.

**Nieuw debug-commando:** `emotie debug` (in `debug_commands.py`/`debug.py`) — toont `emotion.state` (mood, intensity, last_trigger, last_reaction, overstimulation) én de gespiegelde `personality.state`-velden in één oogopslag, inclusief een expliciete foutmelding als de nieuwe `"emotion"`-registratie in `response_pipeline.py` ontbreekt. Gebruikt voor live-verificatie van deze wijziging, blijft daarna bruikbaar als permanent debug-hulpmiddel.

**Tests toegevoegd:**

- `test_microlearning_emotion_koppeling.py` (11 tests) — geïsoleerde kopie van de nieuwe mapping-logica (`DummyEventBus`/`DummyEmotionEngine`), dekt alle 6 signaal→trigger-koppelingen, onbekend signaal, ontbrekende personality/emotion-modules, interne fout in `apply_trigger()`.
- `test_emotion_engine_last_trigger.py` (3 tests) — regressietest tegen de ECHTE `EmotionEngine` (via `__new__()` + handmatig opgebouwde `rules`/`state`, zelfde `__init__()`-I/O-omzeiling als bij `ContradictionChecker`/`PatternMatcher`). Bevestigd rood-zonder-fix/groen-met-fix voor de `last_trigger`-bug specifiek.

**Live geverifieerd in Nova zelf (22 augustus 2026):** via `emotie debug` vóór/na een reeks testberichten (`hey` → `excitement`, `"dankjewel, dat helpt echt."` → `waardering`, `"dit werkt niet, frustrerend!"` → `frustration`) — `last_trigger` en `last_reaction` bewegen nu correct mee met elk bericht, niet langer enkel bij groeten.

**Testsuite:** 410/410 groen (396 bestaande basis + 11 koppeling-tests, al eerder toegevoegd + 3 nieuwe `last_trigger`-tests uit deze sessie — zie ook nova_state.md's testsuite-hoofdstuk voor de volledige, bijgewerkte lijst).

---

## ✅ Taal & Redeneerlimieten, idee 1+2 — referentie-resolutie + ellipsis (22 augustus 2026)

Volledige originele roadmap: `taal_en_redeneerlimieten_roadmap.md`, idee 1+2 (voorheen nova_state.md punt 8, eerste twee bullets). Idee 3 (case-based reasoning) en idee 4 (hypothetisch redeneren) blijven open, zie dat document.

**Ontwerp vooraf volledig doorgesproken met Kevin** (referentiepunt, geldigheidsduur, veiligheidsklep, wel/niet een NLP-library) vóór er één regel code geschreven werd — zie de opgeslagen memory-samenvatting van die sessie voor het volledige ontwerptraject.

**Nieuw bestand: `core/last_context.py`.** Bewust GEEN uitbreiding van `pending_question.py` — andere levenscyclus (doorlopend gespreksgeheugen i.p.v. vraag-verwacht-antwoord). Kleine klasse zonder I/O in `__init__()` (net als `pending_question.py`/`interruption_tracker.py`), handmatig geladen in `module_loader.py` (`core/` wordt niet door de dynamische scan gevonden), vóór `intent_router` (die raadpleegt het bij elk bericht via `event_bus.modules.get("last_context")`).

**API:** `set_concept(concept, antwoord_type=None)` / `set_opties(opties)` / `get_concept()` / `get_antwoord_type()` / `get_opties()` / `is_geldig()` / `ververs_timestamp()` / `clear()`.

**Vervalgedrag, precies zoals ontworpen:**

- Vangnet: `VERVAL_SECONDEN = 300` (bewust langer dan `pending_question.py`'s 120 sec — ander doel, geen direct-verwacht-antwoord maar doorlopend gespreksgeheugen).
- Veiligheidsklep: `set_concept()` overschrijft ALTIJD onmiddellijk, ongeacht de klok, en wist meteen ook de oude opties-lijst (een nieuw hoofdonderwerp maakt een eerder aangeboden keuzelijst irrelevant).
- Nuance: `ververs_timestamp()` verlengt enkel de geldigheidsduur, wijzigt de inhoud niet — aangeroepen ná een geslaagde referentie-resolutie, zodat een reeks vervolgvragen ("die?" → "en dat?" → "ook die?") niet halverwege stilvalt, zonder dat dit als een "vers" nieuw onderwerp telt.

**Aansluiting in `intent_router.py`:**

- `_emit_topic()` kreeg een nieuw, optioneel `concept`-argument — indien meegegeven, wordt dit meteen vastgelegd in `last_context`. Bestaande aanroepen zonder dit argument blijven ongewijzigd werken (default `None` doet niets).
- **Referentie-resolutie** (`_is_kale_verwijzing()` + `_verwerk_referentie()` + `_herschrijf_met_concept()`): nieuwe stap **2E** in `route()`, na alle bestaande pending-checks maar vóór de normale intent-tabel — zodat een kale verwijzing ("wat is dat?") al herschreven is vóórdat `detect_definition()` etc. de zin te zien krijgen. Vaste, bewust kleine woordenlijst (`_VERWIJSWOORDEN`: die/dat/deze/dit/hetzelfde/hem/het), plus een vaste functiewoorden-lijst (`_REFERENTIE_FUNCTIEWOORDEN`) om te bepalen of een verwijswoord "kaal" staat (geen eigen zelfstandig naamwoord ernaast). Drie paden: geen verwijzing → tekst ongewijzigd; oplosbaar → tekst herschreven + `ververs_timestamp()`; niet oplosbaar → Nova vraagt "Waar heb je het over?" en onthoudt de oorspronkelijke zin in een nieuwe `_pending_referentie_vraag`-state (zelfde eigen-pending-state-patroon als `_pending_preference_woord`/`_pending_memory_query_woord` — BEWUST geen `pending_question.py`, want dat is voor ja/nee, dit is een open woord-antwoord).
- **`verwerk_referentie_antwoord()`:** nieuwe stap **-1G** in `route()`, verwerkt het vervolgantwoord op "Waar heb je het over?" — herbouwt de oorspronkelijke zin met het verwijswoord vervangen door Kevins antwoord, en stuurt die gewoon opnieuw door `route()` (hergebruikt alle bestaande `detect_*()`-logica, geen duplicatie). Legt het genoemde woord meteen vast als nieuw, expliciet concept (Kevin noemt het nu zelf).
- **Bugfix tijdens live-testen:** `"is dat zo"` werd initieel niet als kale verwijzing herkend (`"zo"` ontbrak in `_REFERENTIE_FUNCTIEWOORDEN`) — toegevoegd na ontdekking via de testsuite.

**Generieke uitbreiding naar de tabel-gedreven detects (`_build_intent_tabel_deel2()`):** de eerste versie vulde `last_context` enkel vanuit `detect_definition()`/de "andere betekenissen"/"concept overview"-takken. Op Kevins vraag uitgebreid naar de 7 detect-functies die via de generieke intent-tabel lopen: `detect_relation_check`, `detect_part_of_check`, `detect_subtypes_query`, `detect_parts_query`, `detect_related_to_check`, `detect_compare_concepts`, `detect_bridge_query`. Nieuw generiek kanaal: `self._laatste_concept_kandidaat` (instance-attribuut, zelfde "zet-en-lees-na-de-aanroep"-patroon als `_topic_al_ge_emit`/`_laatste_definitie_woord`), gezet door elke detect-functie zelf, uitgelezen en ALTIJD gereset door de tabel-lus in `route()` (ook bij een vroege `_topic_al_ge_emit`-return, om nooit te "lekken" naar een volgend bericht).

**Vaste regel voor welke term als kandidaat gekozen wordt (na overleg, bewust GEEN per-geval-afweging):** altijd de EERST genoemde term in de zin (`source` bij relation/part_of/related_to-checks, `word_a` bij compare_concepts/bridge_query) — gekozen voor consistentie/voorspelbaarheid boven een net iets slimmere maar moeilijker te onthouden per-functie-regel.

**Testsuite, gebouwd EN groen vóór live-testen (vaste werkwijze):**

- `tests/test_last_context.py` (25 tests) — tegen de ECHTE `LastContext`, geen monkeypatch nodig (geen I/O in `__init__()`). Eigen `NepKlok`-helper i.p.v. echte `sleep()`. Dekt basisgedrag, de veiligheidsklep (nieuw concept overschrijft altijd, ook binnen de vervaltijd, wist de opties-lijst mee), vangnet-verval (incl. de exacte grenswaarde, `>` i.p.v. `>=`), `ververs_timestamp()` (incl. een expliciete simulatie van een hele reeks vervolgvragen die het gesprek levend houdt, én de tegenhanger die bevestigt dat het wél stopt bij echte stilte), `clear()`, `init_module()`.
- `tests/test_referentie_resolutie.py` (55 tests) — tegen de ECHTE `IntentRouter` + `LastContext`, nep-EventBus (bevestigd injecteerbaar zonder monkeypatch, zelfde patroon als bij `bridge_query`/`memory_query`). Dekt `_is_kale_verwijzing()` geparametriseerd, `_herschrijf_met_concept()`, alle drie paden van `_verwerk_referentie()` (incl. een counter-test dat `ververs_timestamp()` aangeroepen wordt zonder de inhoud te wijzigen, en het randgeval dat `last_context` nog niet geregistreerd is), `verwerk_referentie_antwoord()` (incl. dat de pending-state ALTIJD gewist wordt, ook bij een leeg antwoord), `_emit_topic(concept=...)`, alle 7 detect-functies uit deel2 (bevestigen de vaste eerst-genoemde-term-regel), de tabel-lus (geeft door, reset altijd), en 5 end-to-end-scenario's door de echte `route()` heen (kernscenario, niet-oplosbare-verwijzing-met-tegenvraag, veiligheidsklep, vergelijkingsvraag-als-anker, verwijzing-zonder-voorgeschiedenis).

**Resultaat: `pytest tests/` → 490 passed (410 bestaand + 80 nieuw), geen regressies.** Bevestigd op Kevin's eigen Windows-installatie.

**Live end-to-end bevestigd in Nova (22 augustus 2026):**

- Kernscenario: "wat is python" → "wat is dat" geeft correct dezelfde definitie terug, ook na een `/reboot` opnieuw bevestigd (en bevestigt tegelijk dat `last_context` terecht NIET persisteert — bewust in-memory, zoals `pending_question.py`).
- Niet-oplosbare verwijzing als allereerste bericht: "wat is dat" → "Waar heb je het over?" → "python" → correct herbouwd tot "wat is python" en beantwoord.
- Veiligheidsklep: "wat is python" → "wat is java" → "wat is dat" lost correct op naar "java", niet meer "python".
- Vergelijkingsvraag als anker (de generieke uitbreiding): "vergelijk kat met hond" → "wat is dat" lost correct op naar "kat" (eerst genoemde term), niet "hond".
- Bekende, geaccepteerde niet-bug: bij "wat is java" koos de Wikipedia-fallback het eiland/de plaatsnaam i.p.v. de programmeertaal (Wikipedia-disambiguatie, los van dit werk) — `detect_definition()`'s oude Wikipedia-fallback-pad geeft sowieso geen `concept=` door aan `last_context`, dus dit beïnvloedt idee 1+2 niet.

**Nog open (idee 3+4 uit dezelfde roadmap, ongepland):** case-based reasoning (Layer 0/2 actief raadplegen als referentiepunt) en hypothetisch redeneren (tijdelijke aannames binnen de kennisgraaf) — zie `taal_en_redeneerlimieten_roadmap.md` voor de volledige uitwerking.

## Bug #34 — Stockfish start niet in Docker-container (9 september 2026)

**Probleem:** `[CHESS] Kon Stockfish niet starten: [Errno 2] No such file or directory: 'stockfish'` bij het uitvoeren van een schaakzet in de Docker-container.

**Diagnose:** `which stockfish` gaf niets terug. `find / -iname "*stockfish*" 2>/dev/null` toonde dat het binary wél degelijk geïnstalleerd was, op `/usr/games/stockfish` — Debian/Ubuntu plaatst spelletjes-pakketten via apt daar standaard, niet in `/usr/bin`. Die map staat niet in de PATH van de container, dus Python's `subprocess`-aanroep (via `os.getenv("STOCKFISH_PATH", "stockfish")` in `chess_engine.py`) kon het commando niet vinden.

**Oplossing:** geen codewijziging. `STOCKFISH_PATH=/usr/games/stockfish` toegevoegd als environment variable in de Unraid Docker-configuratie van `nova-ai`. De bestaande fallback-logica in `chess_engine.py` was hier al specifiek voor voorzien.

**Live bevestigd:** `[CHESS] Stockfish gestart` verschijnt in de logs, Stockfish antwoordt correct op een geopende partij (e2e4 → e7e5).

**Restpunt:** `/app/engines/stockfish/stockfish-windows-x86-64-avx2.exe` (oude Windows-installatie) staat nog in de projectmap — werkt niet op Linux, kan later opgeruimd worden, geen functioneel probleem.

## Bug #33 — "wat is het weer" foutief herschreven als kale verwijzing (9 september 2026)

**Probleem:** een op zichzelf staande weervraag ("wat is het weer") werd na een eerdere, andersluidende weervraag ("wat wordt het weer morgen") foutief herschreven met de oude tijdsaanduiding erin, en gaf daardoor het weer van morgen terug i.p.v. vandaag — zonder foutmelding.

**Diagnose:** woordbotsing in `intent_router.py`'s `_REFERENTIE_FUNCTIEWOORDEN`-lijst. "weer" stond daar opgenomen als bijwoord (zoals in "doe het weer"), maar is tegelijk het zelfstandig naamwoord waarmee `detect_weather()` weervragen herkent. In de zin "wat is het weer" werden na het aftrekken van het verwijswoord ("het") en de functiewoorden ("wat", "is", en dus ook "weer") geen overblijvende woorden meer gevonden — `_is_kale_verwijzing()` concludeerde daardoor onterecht dat de hele zin "leeg"/verwijzend was.

**Oplossing:** nieuwe `_EIGEN_ONDERWERP_WOORDEN`-set (voorlopig: "weer", "weerbericht", "temperatuur") + `_heeft_eigen_onderwerp()`-helperfunctie, aangeroepen vroeg in `_is_kale_verwijzing()`, vóór de generieke functiewoorden-lus. Een zin die zo'n woord bevat, wordt nooit als kale verwijzing behandeld — ongeacht welke andere woorden erin staan. Bewust een losse woordenlijst i.p.v. de echte `detect_*()`-functies aanroepen als test, om te vermijden dat er per ongeluk al een event gepubliceerd wordt vóór de echte routing-stap.

**Waarom niet gewoon "weer" uit de functiewoordenlijst halen (het simpelere alternatief):** dat had enkel dit ene geval gedekt. Deze aanpak lost het structurele patroon op (een woord dat zowel functiewoord als eigen onderwerp kan zijn) en is uitbreidbaar voor toekomstige, gelijkaardige modules/woordbotsingen.

**Live bevestigd:**
- "wat wordt het weer morgen" → "wat is het weer": geeft nu correct vandaag terug, geen "→ referentie opgelost"-regel meer.
- Regressietest: "wat is een gitaar" → "wat is dat": nog steeds correct herschreven naar "wat is gitaar", echte kale verwijzingen blijven dus werken.

**Bijvangst, apart genoteerd (geen onderdeel van deze bug):** "wat is dat" na een schaak-commando ("bord") lost niet op ("Waar heb je het over?") — `chess_engine.py` roept blijkbaar nergens `last_context.set_concept()` aan. Ontbrekende koppeling in de schaakmodule, geen referentie-resolutie-fout. Toegevoegd aan "Volgende stappen" in `nova_state.md`.

## Bug #38 — Docker-container herstart niet bij `/reboot` op Unraid (13 september 2026)

**Probleem:** `/reboot` toonde in de chat het normale, vertrouwde gedrag (afscheidsboodschap, modules netjes afgesloten, "nieuw Nova-proces wordt gestart"), maar de `nova-ai`-container zelf stopte op dat moment volledig — er kwam geen nieuw Nova-proces meer online, Kevin moest de container handmatig herstarten via Unraid.

**Diagnose:** geen bug in `reboot_manager.py` zelf — dat gedrag (oud proces sluit af, `subprocess.Popen` start een nieuw proces) is exact hetzelfde als op de oude Windows-installatie, waar dit altijd correct werkte. Het verschil zit in de containeromgeving: Docker kende voor `nova-ai` geen restart policy toe (default staat op `no`). Zodra het oude Python-proces zich afsloot (vlak vóór de nieuwe `subprocess.Popen`-start), zag Docker dat als "hoofdproces gestopt" en sloot het de hele container af — de nieuw gestarte `subprocess.Popen` bleef dan zonder draaiende container ook meteen dood.

**Oplossing:** `--restart unless-stopped` toegevoegd aan het "Extra parameters"-veld van de `nova-ai`-containerconfiguratie in Unraid (Docker-tab → nova-ai → Edit). Bewust niet via het losse `docker update --restart unless-stopped nova-ai`-commando opgelost — dat commando past enkel de lopende containerinstantie aan en zou verloren gaan bij een toekomstige Force Update of herinstallatie vanuit het template.

**Live bevestigd:** bij `/reboot` springt de containerstatus in Unraid's Docker-tab kort naar "stopped" en daarna vanzelf terug naar "started"/groen — Nova komt zonder handmatig ingrijpen weer online.

**Let op bij een toekomstige herinstallatie/nieuw template:** deze parameter staat niet in Git/code, net als `STOCKFISH_PATH` (zie Bug #34) moet ze opnieuw manueel worden toegevoegd aan een nieuw containertemplate.

**Zijspoor tijdens hetzelfde onderzoek (nog niet bevestigd als echt Nova-probleem):** Kevin meldde dat Nova na een paar uur/dagen ononderbroken draaien soms haperig aanvoelt bij het typewriter-effect, en dat dit weg is na een `/reboot`. Tijdelijke timing-instrumentatie toegevoegd aan `achtergrond_loop()` en `print_nova_typewriter()`/`on_chat_response()` in `main.py` (meet per stap de duur, en apart hoelang op de `_typewriter_lock` gewacht wordt) om dit te kunnen vastpinnen. Eerste test (via de Unraid-webbrowserterminal over Tailscale/5G) toonde geen enkele afwijking — de typewriter-duur klopte exact met `TYPEWRITER_SNELHEID × aantal tekens`, geen wachttijd op de lock. Vermoeden: de eerder ervaren hapering lag aan de netwerk-/browserterminal-verbinding zelf, niet aan Nova. Niet afgesloten als opgelost — instrumentatie blijft voorlopig in de code staan; pas definitief te bevestigen zodra hetzelfde optreedt via een lokale, snelle verbinding (geen browser/Tailscale) met de timing-log erbij.

## ✅ Windows-companion-client, Fase 1 — activity/focus/presence via WebSocket (13 september 2026)

**Aanleiding:** sinds de verhuizing naar battleserver (Bug/mijlpaal #44) stonden `activity_detector.py`/`focus_detector.py`/`presence_detector.py` functioneel uitgeschakeld op de server — een headless Linux-container heeft geen scherm, geen muis/toetsenbord, geen webcam om te bevragen. Deze sessie bouwt de in #44 al aangekondigde oplossing: Fase 1 uit `client_server_control_roadmap.md`, een apart programma op Kevins Windows-laptop dat blijft meten wat enkel dáár gemeten kan worden, en het resultaat via WebSocket doorstuurt naar battleserver.

**Architectuurkeuze, bevestigd tegen de bestaande code (niet enkel ontworpen):** de drie detector-KLASSEN verhuizen ongewijzigd naar de laptop (`nova_client.py`, een los bestand, geen onderdeel van de Nova-daemon/`module_loader.py`). Op battleserver, op EXACT dezelfde bestandslocaties (`modules/context/activity_detector.py` enz.), komen vervangversies met dezelfde klassenaam/methodes (`detect_activity()`, `get_focus_info()`, `detect_presence()`), die de laatst-ontvangen WebSocket-data teruggeven i.p.v. zelf te meten. Gevolg: `context_manager.py` en `module_loader.py`'s `context_layers`-dictionary blijven **volledig ongewijzigd** — voor Layer 5 verandert er niets aan de interface, enkel aan waar de data vandaan komt.

**Nieuwe module op battleserver: `modules/network/client_bridge.py`.** Bevat:
- `ClientBridge` — start een WebSocket-server (`websockets`-package) op `0.0.0.0:8765` (bewust niet enkel `127.0.0.1`, nodig voor bereikbaarheid via Tailscale/LAN) in een aparte thread met eigen asyncio-loop (Nova's hoofdthread is gewone synchrone Python). Ontvangt JSON-berichten (`{"type": "activity_status"/"focus_status"/"presence_status", ...}`), bewaart per type enkel de laatst-ontvangen waarde + tijdstip, met een `DATA_VERVAL_SECONDEN = 180`-veroudering (te oude data → "geen info" i.p.v. stokoude data doorgeven alsof net gemeten).
- `RemoteActivityDetector`/`RemoteFocusDetector`/`RemotePresenceDetector` — de vervangklassen hierboven beschreven.
- Handmatig geladen in `module_loader.py` (net als `context_manager`/`emergence_engine`), vóór `context_manager.init_module()`, en expliciet UITGESLOTEN van de generieke dynamische scan (anders zou die een tweede `ClientBridge`-instance/WebSocket-server op dezelfde poort proberen te starten).

**Nieuw bestand op de laptop: `nova_client.py`** (`C:\Nova_AI\client\`, buiten het Nova-project, geen onderdeel van `module_loader.py`). Bevat de drie detector-klassen (activity/focus/presence, letterlijk overgenomen, incl. `PresenceDetector`/MediaPipe — modelbestand hergebruikt van Kevins oude, pre-migratie Windows-installatie, geen herdownload nodig), plus:
- `WebSocketEventBus` — namaak-EventBus, vertaalt de klassen se interne `publish(event_type, data)`-aanroepen naar JSON-berichten over de WebSocket. Vertaalt bewust enkel `activity_detected`/`focus_detected`/`presence_detected` door (niet de Layer 2-specifieke sub-events die de klassen ook publiceren, die zijn voor battleserver zonder betekenis).
- Twee onafhankelijke `asyncio`-lussen: activity+focus elke `METING_INTERVAL_SECONDEN = 60`, presence apart en trager (`PRESENCE_INTERVAL_SECONDEN = 300`, om het cameralampje niet te vaak te laten flikkeren).
- Logt naar `nova_client.log` (Python `logging`, niet `print()`) — nodig zodra de taak via Taakplanner/`pythonw.exe` zonder zichtbaar consolevenster draait.

**Drie hardnekkige bugs gevonden en opgelost tijdens live-testen (niet vooraf voorzien in het ontwerp):**

1. **Presence bleef structureel `onbekend`, ondanks correcte meting.** `context_manager.py`'s `get_current()` riep `presence_detector.detect_presence()` NOOIT rechtstreeks aan — een bewuste, oude ontwerpkeuze uit Fase 4 (15 juli 2026) om het cameralampje niet bij elke `get_current()`-aanroep te laten flikkeren; in plaats daarvan werd een aparte, trage `update_presence_info()`-cache gebruikt die enkel via `main.py`'s `achtergrond_loop()` ververst werd. Die reden vervalt zodra presence op afstand gemeten wordt (`RemotePresenceDetector` opent zelf geen webcam meer, leest enkel al-verzamelde data) — opgelost door `get_current()` presence nu, net als activity/focus, rechtstreeks te laten opvragen. **Zoek/vervang in `context_manager.py`**, `self._laatst_bekende_presence`-cache-lezing vervangen door een directe `presence_detector.detect_presence()`-aanroep met dezelfde defensieve try/except-stijl als activity/focus. `update_presence_info()`/`self._laatst_bekende_presence` bewust laten staan als ongebruikte, onschadelijke restcode — apart op te ruimen, geen onderdeel van deze fix.
2. **Herverbinding werkte niet betrouwbaar na een netwerkonderbreking (slaapstand, wifi uit/aan).** Eerste poging: een `asyncio.Event` gezet door `WebSocketEventBus.publish_async()` bij een mislukte verzending, afgewacht door een aparte "waakhond"-taak binnen `asyncio.gather()`. Bleek onbetrouwbaar zodra activity- ÉN focus-verzending vrijwel gelijktijdig faalden (wat bij een kapotte verbinding per definitie samen gebeurt) — een 9+ minuten lange test toonde dat de herverbinding daardoor soms NOOIT aansloeg, het "no close frame received or sent"-patroon liep dan eindeloos door op het 60s-meetritme. **Definitieve oplossing:** geen aparte wachtende taak meer — `WebSocketEventBus.publish()` wacht nu zelf synchroon op het verzendresultaat (`future.result()` op de `run_coroutine_threadsafe()`-future) en onthoudt de laatste fout in `self._laatste_fout`; `meet_en_verstuur_lus()`/`presence_meet_lus()` controleren na ELKE meting `event_bus.is_verbinding_gezond()` en stoppen zelf onmiddellijk (`raise ConnectionError`) bij een mislukking. Geen race meer mogelijk: de controle gebeurt synchroon, in dezelfde ademtocht als de verzending. Aangevuld met een oplopende backoff bij herhaalde, snel-opeenvolgende mislukkingen (`HERVERBIND_WACHTTIJD_SECONDEN` 10 → 20 → 40 → 80s, max `HERVERBIND_WACHTTIJD_MAX_SECONDEN`; reset naar 10s zodra een verbinding `STABIELE_VERBINDING_DREMPEL_SECONDEN = 60` standhoudt) — nodig omdat Windows' netwerkstack na een onderbreking soms een verbinding laat SLAGEN (handshake lukt) terwijl de route zelf nog een paar minuten instabiel blijft; herhaald bevestigd met een opzettelijke, volle 60 minuten wifi-onderbreking als stresstest — correcte backoff tijdens de uitval, en na het herstel van wifi een stabiele verbinding binnen één herverbindpoging + één kortstondige nasidderaar.
3. **`ActivityDetector`/`FocusDetector`'s Windows-API-aanroepen (`pygetwindow`, `GetLastInputInfo` via `ctypes`) zijn synchroon/blokkerend — riepen die rechtstreeks in de `asyncio`-lus aan blokkeerde de event-loop lang genoeg om `websockets`' interne ping/pong-keepalive te laten missen.** Bevestigd via tijdstip-analyse van het logbestand: mislukkingen vielen exact op elk 60s-veelvoud sinds opstart, hetzelfde ritme als `meet_en_verstuur_lus()`. Opgelost met `asyncio.to_thread()` — metingen draaien nu in een aparte thread, event-loop blijft vrij. Vereiste ook `WebSocketEventBus.publish()` om te verhuizen van `asyncio.create_task()` (werkt enkel binnen de event-loop-thread) naar `asyncio.run_coroutine_threadsafe()` (thread-veilig, met de aangeroepen event-loop als extra constructor-argument).

**Uitgesloten, met bewijs, als NIET de oorzaak (belangrijk om niet opnieuw te onderzoeken bij een gelijkaardig toekomstig probleem):** Tailscale zelf (probleem trad identiek op met het lokale LAN-IP), en `ping_interval`/`ping_timeout` van 10s/10s als zodanig (teruggezet naar de library-standaard 20s/20s nadat bleek dat dit korte ritme zelf een raceconditie leek te veroorzaken met eigen writes op dezelfde socket — mogelijk een eigenaardigheid van `websockets` 17.1's nieuwe asyncio-implementatie, niet verder onderzocht na fix #2/#3 hierboven, die het probleem zonder deze ping-verkorting al oplosten).

**Praktische afwerking, buiten de kernbugs:**
- `websockets`/`opencv-python`/`mediapipe` toegevoegd aan `requirements.txt` en het Docker-image herbouwd — pakketten die enkel via een handmatige `pip install` ín de draaiende container geïnstalleerd worden, verdwijnen bij een containerherstart (bevestigd toen een poort-mapping-wijziging de container liet herstarten en alle drie de waarschuwingen terugkwamen). Tegengekomen: dezelfde "pull access denied van Docker Hub"-eigenaardigheid als bij Bug/mijlpaal #44, zelfde oplossing (opnieuw `docker build` vlak vóór het aanmaken van de nieuwe container).
- Windows Taakplanner: `nova_client.py` start automatisch bij aanmelden via `pythonw.exe` (geen zichtbaar venster). **Bug gevonden:** de taak startte niet meer na een laptop-herstart (foutcode `0x40010004`) — oorzaak was de standaard-voorwaarde "De taak alleen starten als de computer op netstroom werkt", die de taak weigerde te starten wanneer de laptop op batterij opstartte. Uitgevinkt; aangevuld met "Als de taak mislukt, opnieuw starten elke 1 minuut, max 3 keer" als extra vangnet.
- Energiebeheer van de wifi-adapter (Apparaatbeheer → Energiebeheer-tab, "Windows mag dit apparaat uitschakelen om energie te besparen" uitgevinkt) — bijdrage aan fix #2 niet apart bevestigd (fix #2/#3 losten het herverbindprobleem zelfstandig al op), maar blijft aanbevolen ter voorkoming van toekomstige, gelijkaardige netwerk-hapering.

**Live bevestigd, volledige keten:** activity/focus/presence alle drie zichtbaar in Nova's `context` debug-commando met live, correcte waarden (incl. `Gezichten: 0 → "niemand aanwezig volgens webcam (Fase 4) — harde stopregel"`, ter bevestiging dat de al bestaande Fase 4-logica ook met externe data functioneert); LAN-IP én Tailscale-IP beide bevestigd werkend; laptop-herstart met automatische taakherstart bevestigd; 60 minuten aaneengesloten wifi-uitval als stresstest doorstaan met correcte backoff en zelfstandig herstel nadien.

**Nog NIET gebouwd in deze sessie (bewust, volgende fases):** commando's van Nova terug naar de laptop (Deel A — apps openen, vensters bedienen), eenzelfde soort client voor de telefoon (Deel B), en een chat-/GUI-laag bovenop dezelfde WebSocket-verbinding (naast de huidige, stille sensor-only-verbinding).

- **`context_manager.py`, Layer 5-restjes `screen_focus` + `get_relevant_topics()`** (14 september 2026) — punt 5. Twee kleine, puur symbolische toevoegingen zonder nieuwe module: (1) `screen_focus` — de rauwe venstertitel (al aanwezig in `activity_detector.py`'s resultaat als `raw_window_title`) wordt nu ook doorgegeven in Layer 5's eigen context (`ctx["screen_focus"]`), zowel gepubliceerd (`context:updated`) als gelogd (`context_log.jsonl`); (2) nieuwe methode `get_relevant_topics()` — vaste lookup-tabel `ACTIVITEIT_NAAR_TOPICS` (activiteit-label → lijst topics, bv. "coding" → ["code", "python", "debugging"]), geeft een lege lijst terug bij een onbekende activiteit, geen gok. Nieuwe debug-commando's toegevoegd: `topics debug` (toont `get_relevant_topics()` voor de huidige activiteit), en `context` toont voortaan ook `screen_focus`. Getest met een nep-EventBus/nep-activity_detector (geïsoleerd, geen echte I/O), en live bevestigd via de Windows-companion-client (`nova_client.py` → `client_bridge.py` → `RemoteActivityDetector` — géén aanpassing nodig aan die keten, `raw_window_title` zat er al in). Live-testresultaat: `Scherm: nova_ai [SSH: 192.168.0.20] - Visual Studio Code`, `topics: code, python, debugging`. **Bewust GEEN koppeling naar een aanroeper** — zie punt 17 (Layer 7) en punt 18 (`topic_suggestions.py`) in de "Volgende stappen"-lijst voor de losse, nog-niet-ontworpen vervolgideeën. `device_mode` (derde sub-punt van punt 5) blijft als enige nog volledig open, wacht op de toekomstvisie-switch (PRIVATE/PUBLIC).

## ✅ Punt 17 + 18 — `screen_focus` en `get_relevant_topics()` gekoppeld aan een aanroeper (15 september 2026)

**Aanleiding:** de twee Layer 5-restjes uit punt 5 (14 september 2026) hadden bij de bouw bewust nog geen aanroeper — dit werkt dat idee nu voor beide af.

**Punt 18 — `topic_suggestions.py`, tweede trigger.** `check_suggesties()` gebruikte tot nu toe enkel `pattern_matcher.is_pattern_active()` (tijd-gebaseerd) om te bepalen welk topic voorgesteld mag worden. Nieuwe, onafhankelijke tweede trigger via `context_manager.get_relevant_topics()` (activiteit-gebaseerd) — bv. tijdens het coderen zou "code"/"python" nu ook via de activiteit gevonden kunnen worden, niet enkel op het gebruikelijke tijdstip. Geïmplementeerd als twee losse hulpmethodes (`_tijd_kandidaten()`/`_activiteit_kandidaten()`) die samen de kandidatenset vormen vóór dezelfde bestaande whitelist/spam-preventie/`can_interrupt()`-gates. **Eerlijke kanttekening:** `ACTIVITEIT_NAAR_TOPICS` (`context_manager.py`) bevat vandaag geen enkele activiteit die naar "chess" (de enige gewhitelistte topic in `topic_suggestions.py`) wijst — deze koppeling verandert dus nog niets zichtbaars totdat Kevin ooit zo'n activiteit toevoegt. Bewust toch nu al gebouwd, zelfde "klaarzetten voor later"-aanpak als `get_relevant_topics()` zelf destijds.

**Punt 17 — `emergence_engine.py`, nieuw 5e insight-type `scherm_focus`.** Nieuwe methode `analyze_screen_focus()`, opgenomen in `analyze_meta_patterns()`/`reflect()` naast de bestaande 4 insight-types. Leest `context_manager.get_current()`'s `screen_focus`/`activity`/`activity_duration_minutes` en bouwt bij voldoende lange, ononderbroken activiteit een sjabloonzin zoals "je was lang bezig met coderen — het venster '...' stond al X minuten open." Nieuwe sjabloonlijst `_sjablonen_scherm_focus` (opening/midden/afsluiting, zelfde opbouw als de andere insight-types), nieuwe drempel `MIN_DUUR_VOOR_SCHERM_FOCUS_MINUTEN = 15`, en `"scherm_focus": 1.0` toegevoegd aan `LAYER4_DREMPELS` (geen PMI/aantal-schaal zoals de andere types — confidence is hier gewoon 1.0 zodra de duur-drempel gehaald is).

**Bug gevonden en gefixt tijdens live-testen (niet vooraf voorzien in het ontwerp):** eerste versie van `analyze_screen_focus()` checkte de activiteit tegen `INSIGHT_WAARDIGE_ACTIVITEITEN` — dat bleek de VERKEERDE tabel. Die whitelist bevat `pattern_matcher`/`activity_started:*`-namen (`"coderen"`, `"coding_gedetecteerd"`), maar `context_manager.get_current()["activity"]` levert `activity_detector.py`'s EIGEN, andere labels (`"coding"`, `"gaming"`, `"communicating"`, ...) — zelfde soort naamgevingsmismatch als Bug #33 (het "weer"-woordbotsing), hier tussen twee lagen die "coderen" net anders spellen. Live-test toonde daardoor stelselmatig "5 insight(en)" i.p.v. de verwachte 6, ook met `context` die correct `Activiteit: coding` toonde. **Oplossing:** nieuwe, eigen `SCHERM_FOCUS_ACTIVITEITEN`-whitelist (voorlopig enkel `{"coding"}`) + een kleine, aparte vertaaltabel `_SCHERM_FOCUS_ACTIVITEIT_LABELS` (`"coding"` → `"coderen"` voor de sjabloonzin) — bewust GEEN hergebruik van een bestaande tabel (`INSIGHT_WAARDIGE_ACTIVITEITEN` betekent inhoudelijk iets anders, en `context_manager.STORINGSGEVOELIGE_ACTIVITEITEN` zou twee ongerelateerde concepten aan elkaar koppelen — zelfde "cognitive coupling"-voorzichtigheid als punt 13).

**Live bevestigd (15 september 2026):** na de fix toonde `emergence` correct "6 insight(en)" met `type: scherm_focus`, en Nova sprak het ook echt hardop uit via `layer4_response` (confidence 1.0 haalt de drempel meteen): *"Kleine observatie: je was lang bezig met coderen — het venster 'emergence_engine.py - nova_ai [SSH: 192.168.0.20] - Visual Studio Code' stond al 1 minuten open. Interessant, vind ik."* (drempel tijdelijk op 1 minuut gezet voor de live-test, nadien teruggezet naar de definitieve 15).

**Zijspoor tijdens hetzelfde live-testen (geen bug, bestaand/verwacht gedrag):** `activiteit debug` toonde herhaaldelijk `Ruwe venstertitel: None`/`Herkend als: unknown`, terwijl `context` kort daarvoor wél verse data toonde. Verklaring: `client_bridge.py`'s `DATA_VERVAL_SECONDEN = 180`-veroudering — als de laptop-client toevallig net niet binnen de laatste 3 minuten gepusht had op het moment van de aanroep, valt `RemoteActivityDetector` terecht terug op "geen info". Geen actie ondernomen, buiten scope van deze twee punten.

**Getest:** 35 nieuwe pytest-tests (`test_emergence_screen_focus.py`, 16 tests; `test_topic_suggestions_activiteit.py`, 19 tests) — zie tests/-hoofdstuk. Bevat 2 gerichte regressietests tegen precies de hierboven beschreven bugfix. Volledige suite (525 tests) blijft groen.

## ✅ `calendar.py` — nieuwe kalendermodule (dag/datum/maand/jaar/week) (16 september 2026)

**Aanleiding:** onderdeel van punt 22 (date_calendar_roadmap.md) — het eerste, meest basale stukje: Nova kon nog geen enkele vraag over de huidige dag/datum/maand/jaar/week beantwoorden, ook al bestond `time.py` (huidig uur) al wel.

**Nieuwe module `modules/time/calendar.py`**, zelfde patroon als `time.py`: luistert op één intent-event (`intent_calendar_query`), gebruikt `zone.now_local()` indien beschikbaar (fallback op `datetime.now()`), antwoordt via `layer4_response` (tone-pipeline). `CalendarModule` heeft geen I/O in `__init__()`.

**Bewust GEEN `locale.setlocale()`/`strftime("%A"/"%B")` voor Nederlandse dag-/maandnamen** — bevestigd dat de Nederlandse locale niet gegarandeerd beschikbaar is (getest: `nl_BE.UTF-8`/`nl_NL.UTF-8` beide "unsupported locale setting" in een kale container), wat op de ene machine zou werken en op de andere stil Engelse namen zou teruggeven zonder foutmelding. In plaats daarvan: eigen, vaste `DAGNAMEN`/`MAANDNAMEN`-dictionaries — puur symbolisch, geen enkele externe dependency, zelfde soort keuze als de rest van `time.py`/`zone.py`.

**Antwoordgedrag, expliciete keuze (Kevin, tijdens ontwerp):** gerichte vragen ("welke dag is het") krijgen een kort, specifiek antwoord (enkel de dag) — niet het volledige overzicht. Enkel de algemene vraag ("wat is het vandaag") geeft alles in één zin (dag + datum + maand + jaar + week).

**`intent_router.py`:** nieuwe `detect_calendar()`-functie (zelfde stijl als `detect_time()`), toegevoegd aan `_build_intent_tabel_deel1()` vóór `time` — bevestigd dat volgorde ertoe doet (zie bekende beperking hieronder). Stuurt het gevraagde type (`dag`/`datum`/`maand`/`jaar`/`week`/`algemeen`) mee in het event, zodat `calendar.py` zelf geen tekst-parsing meer hoeft te doen.

**Bekende, bewust geaccepteerde beperking, gevonden tijdens live-testen:** "dag \<naam\>" (bv. "dag Nova") wordt door `detect_calendar()`'s losse-woordherkenning op het woord "dag" opgepikt als kalendervraag (antwoord: "Het is vandaag woensdag!") in plaats van door `detect_greeting()` als groet. Onderzocht: `detect_greeting()` doet enkel een exacte-zin-match (`if text in greetings`) — "dag Nova" werd dus ook VÓÓR deze wijziging al nooit als groet herkend, dit is geen nieuwe regressie maar een al bestaand gat dat nu enkel zichtbaar wordt (voorheen greep niets anders het woord "dag" op). **Bewust niet gefixt:** Kevin gebruikt deze groetvorm niet. Vastgelegd zodat een toekomstige sessie dit niet als onverwachte regressie interpreteert.

**Getest:** 28 nieuwe pytest-tests (`test_calendar.py`) — zie tests/-hoofdstuk. Volledige suite (553 tests) blijft groen. Live bevestigd voor alle 5 gerichte vragen + het algemene overzicht + de "dag Nova"-randgeval-check (bevestigd bestaand gedrag, geen fix nodig).

## ✅ `calendar.py` — datumrekenen (date_calendar_roadmap.md, Onderdeel 1) (17 september 2026)

**Aanleiding:** vervolg op `calendar.py` (16 september 2026) — Onderdeel 1 van punt 22, het eerste stuk van de veel bredere date_calendar_roadmap.md: "hoeveel dagen tot X", "welke dag van de week is X", "wat is de datum over N dagen/weken".

**Ontwerpkeuze, expliciet afgewogen met Kevin:** uitbreiding van de bestaande `calendar.py` i.p.v. de roadmap's oorspronkelijke voorstel van een aparte `KalenderModule` — beide gebruiken dezelfde `today()`/`zone`-koppeling, en Nova's bestaande stijl groepeert per onderwerp, niet per zin-type. Afgesproken dat de LATERE, grotere onderdelen (feestdagen/vakanties/Wikipedia — Onderdeel 2-5) wél een apart bestand worden zodra die gebouwd worden, zelfde precedent als `math.py`/`math_uitleg.py` (aparte taken: lokale berekening vs. externe databron/formule-algoritme).

**Bewuste scope-afbakening:** feestdagnamen ("kerst", "pasen") worden NIET herkend als datum-invoer — dat is inhoudelijk Onderdeel 2 (nog niet gebouwd). `_parse_datum()` geeft dan `None` terug, `_geen_datum_herkend()` stelt een nette tegenvraag i.p.v. te gokken. Live bevestigd: "hoeveel dagen tot kerst" → "Welke datum bedoel je precies?".

**Nieuwe `_parse_datum(text)`-methode in `calendar.py`**, probeert in vaste volgorde vijf patronen: (1) "morgen"/"overmorgen"/"vandaag" — "overmorgen" bewust vóór "morgen" gecontroleerd omdat het die tekst als substring bevat; (2) een weekdagnaam, eerstvolgende gelegenheid — een genoemde dag is nooit vandaag, ook niet als vandaag toevallig die dag is (zelfde regel als `weather.py`'s `extract_day_offset()`, hier zelfstandig herbouwd, zie kanttekening hieronder); (3) "over N dagen/weken"; (4) cijfernotatie (`15/08`, `15-08-2027`, met of zonder jaartal); (5) dag + maandnaam (`15 augustus`, `15 augustus 2027`). Voor (4) en (5) zonder expliciet jaartal: automatische jaarsprong naar volgend jaar als die datum dit jaar al voorbij is (bevestigd met Kevin) — "vandaag zelf" telt daarbij expliciet NIET als "al voorbij", blijft dit jaar. Een ongeldige datum (31 april, 29 februari in een niet-schrikkeljaar) geeft overal `None` terug, nooit een gok of crash.

**Drie nieuwe publieke, pure rekenfuncties** (geen tekst-parsing erin, enkel `date`-objecten in/uit): `dagen_tot(datum)`, `dag_van_de_week(datum)`, `datum_plus(n_dagen)`. Elk heeft een eigen `antwoord_*(text)`-wrapper die `_parse_datum()` aanroept en het resultaat verwoordt — `antwoord_dagen_tot()` formuleert een negatief aantal dagen (datum in het verleden) automatisch als "X was N dagen geleden", een positief aantal als "Nog N dagen tot X", 0 als "Dat is vandaag" en 1 als "Dat is morgen".

**Bewuste keuze: "hoeveel dagen tot X" en "hoeveel dagen geleden was X" delen hetzelfde `vraag_type` (`"dagen_tot"`)** — `dagen_tot()` geeft vanzelf een negatief getal terug voor een verleden datum, en `antwoord_dagen_tot()` formuleert dat al correct. Geen apart `vraag_type` nodig voor het omgekeerde geval; wel twee aparte regex-checks in `intent_router.py`'s `detect_calendar()` (zie hieronder), "geleden" bewust vóór "tot" gecontroleerd voor het geval beide woorden in één zin voorkomen.

**`intent_router.py`:** `detect_calendar()` uitgebreid met vier nieuwe regex-checks (`hoeveel dagen ... geleden`, `hoeveel dagen ... tot`, `welke dag van de week`, `wat is de datum over`/`welke datum is het over`), vóór de bestaande basiskalender-`calendar_phrases`-tabel. Deze vier sturen de RUWE tekst mee in het event (`{"text": text, "type": ...}`) — in tegenstelling tot de basiskalender-types stuurt `intent_router.py` hier enkel door DAT het een datumrekenvraag is, niet WELKE datum precies bedoeld is; dat blijft bewust in `calendar.py` zelf, dicht bij `_parse_datum()`.

**Bekende, bewust geaccepteerde duplicatie (op uitdrukkelijk verzoek van Kevin, geen wijziging aan `weather.py`):** `calendar.py` herbouwt zijn eigen, kleine "morgen"/"overmorgen"/weekdag-herkenning i.p.v. `weather.py`'s bestaande `extract_day_offset()` te hergebruiken. Gevolg: de 7 weekdagnamen staan nu op drie ongekoppelde plekken in Nova (`weather.py`'s module-level `WEEKDAGEN`-dict, `weather.py`'s eigen `weekdag_namen`-lijst binnen `dag_label()`, en `calendar.py`'s `DAGNAMEN`). Bewust zo gelaten — `weather.py` heeft eigen, werkende tests en live gedrag, daar wilde Kevin niet zonder aanleiding aan raken. Vastgelegd zodat een toekomstige sessie dit niet als onopgemerkte inconsistentie ziet.

**Getest:** 47 nieuwe pytest-tests (`test_calendar_datumrekenen.py`) — zie tests/-hoofdstuk. Volledige suite (600 tests) blijft groen. Live bevestigd voor alle vijf zinsvormen ("hoeveel dagen tot 25 december", "hoeveel dagen tot 15 augustus" met jaarsprong naar 2027, "hoeveel dagen geleden was 15/08/2020", "welke dag van de week is 15 augustus 2027", "wat is de datum over 100 dagen") plus de bewuste "hoeveel dagen tot kerst" → nette tegenvraag, geen enkel onverwacht randgeval tijdens live-testen.

## ✅ `holidays.py` — feestdagen (date_calendar_roadmap.md, Onderdeel 2) + koppeling met calendar.py (18 september 2026)

**Aanleiding:** vervolg op de datumrekenen-uitbreiding (17 september) — Onderdeel 2 van punt 22: vaste feestdagen (opzoektabel) en bewegende feestdagen (afhankelijk van Pasen, via het computus-algoritme). Zoals de roadmap zelf al benadrukt: dit is geen voorspelling of schatting — de Paasformule is exact en wiskundig bewezen correct voor elk jaar, dezelfde input geeft altijd dezelfde, correcte uitkomst. Puur "berekenen", niet "interpreteren".

**Feestdagenlijst, samengesteld met Kevin na opzoeken van de actuele officiële Belgische feestdagenkalender 2026:** 10 vaste feestdagen (Nieuwjaar, Dag van de Arbeid, Feestdag Vlaamse Gemeenschap, Nationale feestdag België, O.-L.-Vrouw Hemelvaart, Halloween, Allerheiligen, Wapenstilstand, Sinterklaas, Kerstmis) en 6 bewegende feestdagen (Carnaval, Pasen, Paasmaandag, Hemelvaart, Pinksteren, Pinkstermaandag). Halloween en Sinterklaas zijn niet wettelijk, maar op Kevins uitdrukkelijk verzoek toegevoegd als cultureel relevant.

**`bereken_pasen(jaar)` — het computus-algoritme (Meeus/Jones/Butcher, Gregoriaanse kalender).** Vóór opname in de module eerst geverifieerd tegen 8 officieel bevestigde paasdatums, jaren 1900 t/m 2030 (inclusief de eeuw-randgevallen 1900 en 2000) — alle 8 correct. Alle 5 Pasen-afgeleide feestdagen voor 2026 geverifieerd tegen de officiële Belgische kalender (Paasmaandag 6/4, Hemelvaart 14/5, Pinksteren 24/5, Pinkstermaandag 25/5, Carnaval 17/2) — exacte match.

**Nieuw bestand `modules/time/holidays.py`**, bewust apart van `calendar.py` (afweging al vastgelegd op 17 september: aparte taken, math.py/math_uitleg.py-precedent). Publieke methodes: `bewegende_feestdagen(jaar)`, `datum_van_feestdag(naam, jaar)`, `is_feestdag(datum)`, `alle_feestdagen_van_jaar(jaar)`, `volgende_feestdag(vanaf_datum)` (zoekt door naar het volgende jaar rond de jaarwisseling). Drie event-antwoorden: "wanneer is X" (met automatische jaarsprong, zelfde regel als calendar.py), "is het vandaag een feestdag", "wat is de volgende feestdag". Importeert `DAGNAMEN`/`MAANDNAMEN` uit `calendar.py` (lazy, binnen functies) i.p.v. een vierde plek met dezelfde 7 dagnamen te creëren.

**`FEESTDAG_ALIASSEN`, toegevoegd na een bug gevonden tijdens eigen testen (vóór levering aan Kevin):** "wanneer is kerst" werd aanvankelijk niet herkend, want de officiële naam in de tabel is "Kerstmis". Losse alias-laag toegevoegd ("kerst"/"kerstdag" → "Kerstmis", "nieuwjaar"/"nieuwjaarsdag" → "Nieuwjaar", "sint" → "Sinterklaas") i.p.v. de brontabel te vervuilen met dubbele entries.

**Tweede bug gevonden en gefixt tijdens eigen testen:** "wanneer is de volgende feestdag" botste met de gewone `wanneer_is`-regex (bevat zowel "wanneer is" als "volgende feestdag"). Opgelost door `detect_holiday()` de specifiekere "volgende feestdag"-zin eerst te laten controleren.

**`intent_router.py`:** nieuwe `detect_holiday()`, met drie checks in vaste volgorde (specifiekste eerst, om de hierboven genoemde botsing te vermijden): "volgende feestdag", dan "feestdag" + ("vandaag"/"is het"), dan "wanneer is/valt". Toegevoegd aan `_build_intent_tabel_deel1()` vóór `calendar`.

**Koppeling met calendar.py, zelfde sessie:** `calendar.py`'s `_parse_datum()` kreeg een 6e patroon dat feestdagnamen herkent door `holidays.py` te raadplegen — dit was al vastgelegd als bewuste vervolgstap op 17 september. Lazy import in beide richtingen (calendar.py importeert holidays.py's namen, holidays.py importeert calendar.py's `DAGNAMEN`/`MAANDNAMEN`, beide enkel binnen functies) om een circulaire import te vermijden — geverifieerd met een expliciete test die beide importvolgordes probeert. `holidays.py` is bewust OPTIONEEL voor `calendar.py`: ontbreekt die module, dan geeft patroon 6 gewoon `None` terug, nooit een crash.

**Derde bug, gevonden tijdens het testen van precies déze koppeling (vóór levering):** "hoeveel dagen tot pinkstermaandag" gaf de datum van de eerstvolgende gewone maandag (21 september) in plaats van de feestdag Pinkstermaandag (17 mei 2027). Oorzaak: de bestaande weekdag-detectie in `_parse_datum()` (patroon 2, gebouwd op 17 september) deed een kale substring-check (`if naam in t`) — en "maandag" zit letterlijk in "pinkstermaandag" (en ook in "paasmaandag"). Gefixt met een woordgrens (`\b`) in de regex. Vastgelegd als expliciete regressietest in `test_calendar_holidays_koppeling.py`, met zowel het foutieve geval (pinkstermaandag/paasmaandag) als de bevestiging dat gewone weekdagen (maandag, zaterdag) na de fix nog steeds normaal werken.

**Bijwerking van 2 bestaande tests in `test_calendar_datumrekenen.py`:** de twee tests die op 17 september vastlegden dat "kerstmis" nog NIET herkend werd (de toenmalige, bewuste scope-grens) zijn nu bijgewerkt naar het nieuwe, correcte gedrag — dit is een bewuste, verwachte wijziging, geen stille regressie.

**Getest:** 42 nieuwe tests (`test_holidays.py`) + 16 nieuwe tests (`test_calendar_holidays_koppeling.py`) + 2 bijgewerkte tests in `test_calendar_datumrekenen.py`. Volledige suite (658 tests) blijft groen. Live bevestigd voor "hoeveel dagen tot kerst", "wanneer is het kerst", "hoeveel dagen tot pasen", "hoeveel dagen tot pinkstermaandag" (expliciete bugfix-check), "hoeveel dagen tot paasmaandag", "welke dag van de week is kerst", en "hoeveel dagen tot maandag" (regressie-check op een gewone weekdag na de woordgrens-fix) — geen enkel onverwacht randgeval tijdens live-testen.

## ✅ `vakanties.py` — Vlaamse schoolvakanties (date_calendar_roadmap.md, Onderdeel 3) (18 september 2026)

**Aanleiding:** vervolg op holidays.py (zelfde dag) — Onderdeel 3 van punt 22. Kevin koos expliciet enkel de Vlaamse schoolvakantiekalender (niet Franstalig/Duitstalig België, die een eigen, afwijkende kalender hanteren).

**Belangrijke correctie op de oorspronkelijke roadmap-aanname, ontdekt tijdens dit gesprek zelf.** De roadmap stelde vooraf dat schoolvakantiedata GEEN berekening zijn maar jaarlijkse politieke/administratieve beslissingen, en beval daarom een handmatig bij te werken tabel aan. Op Kevins vraag ("hangen schoolvakanties niet samen met feestdagen?") en met een concrete bronverwijzing naar de officiële regelgeving bleek dit gedeeltelijk onjuist: alle 5 vakanties volgen in werkelijkheid een vaste, officieel vastgelegde REGEL (Besluit van de Vlaamse Regering betreffende de vakantieregeling), niet een los-vastgestelde datum per jaar. Dit is dus WEL 100% symbolisch berekenbaar, voor onbeperkt veel jaren vooruit — geen tabel-onderhoud nodig, in tegenstelling tot wat eerder werd aangenomen.

**Elke regel eerst grondig geverifieerd tegen de officiële bron (vlaanderen.be/schoolvakanties) vóór opname in de module**, voor de schooljaren 2023-2024 t/m 2029-2030:
- **Herfstvakantie** (7/7 correct): maandag van de week waarin 1 november valt, 1 week — met de uitzondering dat de vakantie op 2 november start als 1 november op een zondag valt.
- **Kerstvakantie** (6/6 correct): maandag van de week waarin 25 december valt, 2 weken — met de uitzondering dat de vakantie de maandag NA 25 december start als die zelf op zaterdag/zondag valt. Loopt door in het volgende kalenderjaar.
- **Krokusvakantie** (5/5 correct): de 7e maandag vóór Pasen, 1 week (de maandag van de paasweek zelf telt daarbij als "1e maandag terug"). Eerste eigen berekening zat aanvankelijk stelselmatig 1 dag fout (`pasen - 49 dagen` i.p.v. eerst naar de maandag van de paasweek gaan) — zelf gevonden en gecorrigeerd vóór verificatie werd afgerond.
- **Paasvakantie** (7/7 correct, na twee verworpen eigen aannames): de officiële regel bleek 3 gevallen te hebben (Besluit van de Vlaamse Regering, letterlijk opgezocht): Pasen in maart → vakantie start de maandag na Pasen, 2 weken; Pasen na 15 april → vakantie start de 2e maandag vóór Pasen en loopt door tot en met Paasmaandag zelf (15 dagen, want Pasen valt dan zelf in de vakantie, aan het einde); anders (het gangbare geval) → eerste maandag van april, 2 weken. Twee eigen eerste aannames (steeds "start op paasmaandag zelf", dan "altijd 14 dagen") faalden allebei tegen de officiële data vóór de juiste, 3-gevallen-regel gevonden werd.
- **Zomervakantie**: altijd 1 juli t/m 31 augustus (bevestigd door Kevin, de kleine weekdag-verschuivingen die vlaanderen.be er nog bovenop vermeldt zijn beschrijvend, niet functioneel relevant).

**Nieuw bestand `modules/time/vakanties.py`**, apart van `holidays.py` (andere soort kennis: onderwijsregelgeving i.p.v. religieuze/nationale feestdagen), maar hergebruikt wel `holidays.py`'s `bereken_pasen()` (lazy import, circulair-import-veilig, zelfde patroon als calendar.py↔holidays.py) i.p.v. het computus-algoritme een derde keer te dupliceren.

**Berekening PER KALENDERJAAR, niet per schooljaar** (expliciet bevestigd met Kevin, na een eerste ontwerp dat wél schooljaar-logica gebruikte) — zelfde stijl als holidays.py's `bewegende_feestdagen(jaar)`. Krokus-/paasvakantie van kalenderjaar X gebruiken Pasen VAN dat jaar X zelf.

**Vier event-antwoorden:** "wanneer is X" (met automatische jaarsprong, zelfde regel als calendar.py/holidays.py), "zijn we nu in vakantie" (`is_vakantie()` kijkt ook in het VORIGE kalenderjaar, nodig voor de kerstvakantie die doorloopt in januari), "wat is de volgende vakantie", "hoeveel dagen tot de vakantie". **Bewuste keuze, bevestigd met Kevin na een falende test:** de laatste twee springen ALTIJD door naar de eerstvolgende vakantie die nog moet beginnen (`start > vandaag`, strikt), ook als je op dat moment al middenin een andere vakantie zit — geen "je zit er al in"-afhandeling, dat hoort bij de aparte "zijn we nu in vakantie"-vraag. De dode code-tak die het oude, ongewenste gedrag probeerde te geven (`aantal_dagen == 0` in `antwoord_dagen_tot_vakantie()`) is verwijderd, want die situatie kan door dit ontwerp nooit voorkomen.

**`intent_router.py`:** nieuwe `detect_vakantie()`, toegevoegd VÓÓR `holiday` in `_build_intent_tabel_deel1()` — een "wanneer is"-zin met het woord "vakantie" moet hier stoppen; zonder deze volgorde zou "wanneer is de paasvakantie" nooit bij een zinvol antwoord uitkomen (holidays.py kent geen vakantie-periodes, enkel eendaagse feestdagen).

**Publiceert via `layer4_response`, geen Layer 4 Response Engine-koppeling** — zelfde categorie als weather.py/time.py/math.py: puur feitelijk, geen semantic/word_associations/pattern_matcher-databron om mee te combineren (bevestigd n.a.v. Kevins vraag hierover; zie ook de bestaande, expliciete uitsluiting hiervan in de Layer 4-sectie van dit bestand, 15 augustus 2026).

**Getest:** 63 nieuwe tests (`test_vakanties.py`), waaronder 3 die bevestigen dat calendar.py/holidays.py/vakanties.py elkaar in elke volgorde kunnen importeren zonder circulaire-import-crash. Volledige suite (721 tests) blijft groen. Live bevestigd voor "wanneer is de paasvakantie/krokusvakantie", "zijn we nu in vakantie", "wat is de volgende vakantie", "hoeveel dagen tot de vakantie", en een controle dat "wanneer is kerst" nog steeds naar holidays.py gaat i.p.v. vakanties.py — geen enkel onverwacht randgeval tijdens live-testen.

## ✅ `on_this_day.py` — historische datums via Wikipedia (date_calendar_roadmap.md, Onderdeel 4) (18 september 2026)

**Aanleiding:** laatste bouwbare onderdeel van punt 22 (Onderdeel 5 vereist een nog niet-bestaande server→laptop-koppeling, bewust apart gehouden — zie hieronder). "Wat is er gebeurd op X", "wie is er geboren op X", "wie is er overleden op X", via Wikipedia's gratis, community-onderhouden "On This Day" REST API.

**Scope-afbakening, bevestigd vóór bouw:** enkel de richting datum → namen/gebeurtenissen. "Wanneer is Einstein geboren" (naam → datum) is bewust NIET gebouwd — de API werkt alleen andersom, dat zou een heel ander soort Wikipedia-opzoeking vereisen (dichter bij `wikipedia_teacher.py`'s aanpak). `detect_on_this_day()` sluit deze richting expliciet uit (vereist "wie"/"wat" in de zin, niet "wanneer") zodat zo'n vraag niet ten onrechte hier belandt en een zinloos antwoord geeft.

**Taalkeuze — drie fasen, elk stuk eerlijk vastgelegd:**
1. **Aanvankelijk gekozen: de Nederlandse feed.** Zelfde afweging als altijd bij Nova: vertalen zou stiekem ML/generatie onder een symbolisch jasje verbergen, dus de Nederlandse feed (puur symbolisch, gewoon een andere taalcode in de URL) leek de juiste keuze, ook al is de Engelse feed bekend rijker (de roadmap zelf vermeldde dit eerlijk als een mogelijke beperking).
2. **Live weerlegd, drie keer onafhankelijk bevestigd.** Kon niet vooraf getest worden (`wikipedia.org` zit niet in de toegestane netwerk-domeinen van de ontwikkelomgeving). Live op battleserver bleek de Nederlandse feed voor 18 september leeg, voor 25 december leeg (op Kevins vraag "dit is verdacht mager voor zo'n bekende dag" opnieuw getest), en voor 11 september — een van de best-gedocumenteerde dagen ter wereld — óók volledig leeg (alle 5 categorieën). De Engelse feed gaf voor exact dezelfde datum (25 december) 70 events, 229 geboortes, 133 sterfgevallen. Dit bleek een bekend, gedocumenteerd Wikimedia-patroon (een vergelijkbaar gemeld probleem voor de Zweedse feed bevestigt dit): de "On This Day"-feed wordt per taalversie zeer ongelijk onderhouden, los van hoe uitgebreid de gewone Wikipedia in die taal is.
3. **Beslissing (Kevin):** overschakelen naar de Engelse feed — rijke, betrouwbare data, tekst blijft dus in het Engels, eerlijk zo vermeld in zowel de code als de gebruikerstekst ("weinig gevonden... op Wikipedia" i.p.v. "...in de Nederlandse Wikipedia"). **Vastgelegd voor later, expliciet als apart, bewust project:** een lokaal draaiend vertaalmodel overwegen (bv. Argos Translate of een klein Marian/NLLB-model via `transformers`) om de Engelse tekst naar het Nederlands te vertalen. Kevin merkte tijdens dit gesprek terecht op dat dit niet `on_this_day.py`-specifiek hoeft te zijn — `wikipedia_teacher.py` (Engelse Wikipedia als fallback wanneer een Nederlands artikel ontbreekt) en toekomstige Engelstalige bronnen zouden er ook baat bij kunnen hebben. Concreet ontwerp (gedeelde module vs. per-module, welke bibliotheek, waar in de bestandsstructuur) is bewust nog NIET vastgelegd, op uitdrukkelijk verzoek — dat wordt uitgewerkt op het moment dat dit daadwerkelijk gebouwd wordt. Wat wel al vaststaat: het zou geen cloud-afhankelijkheid zijn zoals een LLM-aanroep, maar blijft niettemin een ML-model, geen symbolische berekening — als het ooit gebouwd wordt, moet het expliciet benoemd worden als "extern gespecialiseerd tool" (toegestaan volgens Nova's kernprincipes), nooit stilzwijgend als symbolisch voorgesteld.

**Architectuur:** nieuw bestand `modules/time/on_this_day.py`, apart van calendar.py/holidays.py/vakanties.py — de enige van de vier met een externe netwerkaanroep (de andere drie zijn pure berekeningen), dus een eigen faalmodus (geen internet/Wikipedia onbereikbaar) die de andere drie niet hebben. Zelfde architecturale patroon als de al bestaande `wikipedia_teacher.py`: `urllib.request` (geen extra dependency), dezelfde `User-Agent`-header, timeout=5. Hergebruikt `calendar.py`'s bestaande `_parse_datum()` (lazy import, geen circulaire import) voor datumherkenning — en profiteert daardoor automatisch van de al bestaande feestdag-koppeling met `holidays.py`: "wat is er gebeurd op kerst" werkt zonder dat hiervoor iets extra's gebouwd hoefde te worden. Toont tot 3 feiten per antwoord.

**Eerste bug, gevonden tijdens live-testen (18 september, na de eerste succesvolle deploy):** "wat is er gebeurd vandaag" crashte de hele hoofdloop met `TypeError: unhashable type: 'slice'`. Onderzoek via een live curl-commando (op Kevins verzoek, rechtstreeks tegen de Wikipedia-API) bevestigde: de ECHTE API geeft voor een lege categorie een lege DICT (`{}`) terug, niet een lege lijst (`[]`) zoals meerdere secundaire bronnen tijdens de bouw leken te suggereren. `entries[:3]` op een dict crasht. Dit kon niet vooraf getest worden zonder netwerktoegang tot Wikipedia. Gefixt met een expliciete `isinstance(entries, list)`-check in `_haal_feiten_op()` vóór het slicen, met een regressietest die de exacte, live-bevestigde responsvorm nabootst.

**Tweede, eigen fout, gevonden tijdens het daaropvolgende live-testen:** na de bugfix hierboven bleef "wat is er gebeurd op 25 december" alsnog "weinig gevonden" tonen — verdacht, want 25 december is normaal een van de rijkst-gedocumenteerde Wikipedia-dagen. Nader curl-onderzoek (op Kevins vraag) bevestigde dat de Nederlandse feed daadwerkelijk structureel leeg is (zie taalkeuze-punt 2 hierboven) — geen bug, een echte bron-beperking. Ná de taalwissel naar Engels bleef het probleem echter bestaan: bij het toepassen van die wissel was de nieuwe, uitgebreide taalkeuze-uitleg per ongeluk VÓÓR de bestaande `ON_THIS_DAY_API = "...nl.wikipedia.org..."`-regel geplakt, in plaats van die regel te vervangen — het bestand bevatte zo twee toewijzingen aan dezelfde constante, en Python gebruikte stilzwijgend de laatste (de oude, Nederlandse). Gecorrigeerd tot exact 1 toewijzing. Twee nieuwe, gerichte tests toegevoegd om dit exacte patroon voortaan te vangen: één die de daadwerkelijke waarde controleert, één die met AST-parsing bevestigt dat er precies 1 toewijzing aan de constante in het bestand staat (dus ook een toekomstige tweede toewijzing met toevallig dezelfde waarde zou hier al op vastlopen). Beide tests bewezen gevangen te hebben: de kapotte versie tijdelijk teruggezet en bevestigd dat beide dan falen, met de foutmelding die exact naar de twee betrokken regelnummers wijst.

**Twee losstaande problemen ontdekt tijdens dit live-testen, GEEN onderdeel van `on_this_day.py` zelf, vastgelegd als nieuwe bugs #35/#36 in `nova_state.md`'s "Bekende bugs"-tabel:**
- **Bug #35:** "wat is er gebeurd op 9/11" wordt door `detect_math()` herkend als een deelsom-notatie i.p.v. door `detect_on_this_day()` als datum — zelfde soort volgordeprobleem in `intent_router.py`'s `route()` als het al langer bekende bug #31, en inherent lastiger dan een simpele volgorde-omwisseling omdat "9/11" écht beide dingen tegelijk kan betekenen.
- **Bug #36:** een zin met een kapotte/niet-UTF-8-byte-sequentie (een toevallig terminal-encoding-artefact tijdens het typen, geen `on_this_day.py`-probleem) matchte geen enkele `detect_*()`-functie, viel door naar de generieke Wikipedia-definitie-fallback, en crashte daar de hele hoofdloop hard: `wikipedia_teacher.py`'s `_fetch_summary()` roept `urllib.parse.quote()` aan zonder de invoer eerst te valideren, en een surrogaat-teken gaf een onafgevangen `UnicodeEncodeError`. Een al langer sluimerende, echte kwetsbaarheid die hier toevallig aan het licht kwam.

**Getest:** 34 nieuwe pytest-tests (`test_on_this_day.py`), waaronder de 2 regressietests voor de `ON_THIS_DAY_API`-dubbele-toewijzingsbug. Volledige suite (755 tests) blijft groen. Live bevestigd met ECHTE, inhoudelijke Engelse Wikipedia-data voor alle drie de vraagtypes, inclusief de feestdag-koppeling ("wat is er gebeurd op kerst" == "...op 25 december").

## ✅ Windows-companion-client, Deel A (Fase 1) — server→laptop, "open chrome" (client_server_control_roadmap.md) (19 september 2026)

**Aanleiding:** eerste stap van punt 19 (Deel A) — tot nu toe liep de WebSocket-verbinding tussen battleserver en Kevins laptop enkel in één richting (laptop→server, sensor-data). Dit is de EERSTE keer dat battleserver zelf iets naar de laptop stuurt, geen ontvangt.

**Kernbeslissing, bevestigd vóór bouw:** kleinste mogelijke eerste stap — enkel "open chrome"/"open notepad" via een vaste whitelist, GEEN vrij commando. Dit is een directe toepassing van de veiligheidseis die al in de roadmap stond: `os_command_center.py`/`app_controller.py`-achtige acties mogen nooit een "voer dit commando uit"-vorm hebben.

**`client_bridge.py` (battleserver, `modules/network/`), uitbreiding:** `ClientBridge` bewaart nu ook de actieve websocket-verbinding zelf (`_actieve_websocket`) en de event-loop (`_event_loop`) waarin de WebSocket-server draait — niet enkel de laatst-ontvangen data zoals voorheen. Nieuwe publieke methodes: `is_laptop_verbonden()` en `stuur_commando_naar_laptop(commando_type, payload, timeout_seconden=10)`. Dat laatste is BEWUST BLOKKEREND (`threading.Event.wait()`) — het commando krijgt een uniek `command_id`, en de aanroepende code (`intent_router.py`) wacht op het resultaat vóórdat er iets geantwoord wordt, in plaats van blind "oké!" te zeggen. Verzending zelf gebeurt via `asyncio.run_coroutine_threadsafe()` — exact dezelfde truc die `nova_client.py`'s `WebSocketEventBus.publish()` al gebruikte, nu in omgekeerde richting (hoofdthread → WebSocket-thread i.p.v. laptop-workerthread → laptop-event-loop). Nieuw berichttype `"command_result"` (naast de bestaande `activity_status`/`focus_status`/`presence_status`) wordt apart afgehandeld via `_verwerk_commando_resultaat()`, die het `command_id` koppelt aan de juiste wachtende aanroep. Een onbekend/verlopen `command_id` (bv. na een timeout die het al opgeruimd heeft) wordt genegeerd met een logregel, geen crash — zelfde eerlijke, defensieve stijl als de rest van het bestand.

**`nova_client.py` (Kevins laptop), nieuwe `AppController`-klasse + `APP_WHITELIST`:** ontvangt `"open_app"`-commando's en zoekt het meegegeven app-woord op in een vaste, hardcoded `APP_WHITELIST`-dictionary (sleutelwoord → volledig `.exe`-pad). Een woord dat er niet in staat, wordt GEWEIGERD — geen terugvalpad, geen poging. `subprocess.Popen()` wordt enkel aangeroepen met het whitelist-pad zelf, nooit met iets uit het inkomende bericht. Stuurt na elke poging een `"command_result"`-bericht terug met hetzelfde `command_id`. Nieuwe `luister_naar_commandos()`-lus draait naast de twee bestaande meet-lussen (`meet_en_verstuur_lus()`/`presence_meet_lus()`) via `asyncio.gather()` — dit is de EERSTE keer dat `nova_client.py` iets ONTVANGT via de websocket (`async for bericht in websocket`) in plaats van enkel verstuurt.

**`intent_router.py`:** nieuwe `detect_open_app()`, toegevoegd aan `_build_intent_tabel_deel1()` na `weather`. Regex `\b(?:open|start)\s+(?:mijn\s+|de\s+)?(\w+)` — herkent "open chrome"/"start notepad"/"open mijn chrome"/"open de verkenner". **Bewuste afwijking van het gebruikelijke detect_*()-patroon:** deze methode publiceert GEEN `intent_open_app`-event voor een aparte handler-module (zoals weather.py dat wel doet) — ze roept `client_bridge.stuur_commando_naar_laptop()` rechtstreeks aan en wacht op het resultaat, en publiceert zelf een kant-en-klare tekst via `layer4_response` (zelfde pad als `chat.py`'s vaste-tekst-antwoorden), omdat er pas iets zinvols te zeggen valt NA het laptop-resultaat. Twee eerlijke, defensieve tussenstappen: geen `client_bridge`-module geladen → "de laptop-verbinding is nog niet geladen"; laptop niet verbonden (`is_laptop_verbonden()` checkt dit VOOR er iets verstuurd wordt) → "je laptop is momenteel niet verbonden".

**Bekende, bewuste grens (geen bug):** enkel de zinsvorm "open/start + woord" wordt herkend. Een omgekeerde formulering ("kan je chrome openen voor mij") matcht niet — vastgelegd als expliciete test, geen stille tekortkoming.

**Getest:** 29 nieuwe pytest-tests over 3 bestanden (`test_client_bridge_commandos.py`, `test_intent_router_open_app.py`, `test_nova_client_app_controller.py`), waaronder een expliciete veiligheidsregressietest die bevestigt dat `subprocess.Popen()` NOOIT aangeroepen wordt voor een niet-whitelisted app of een pad-injectie-poging. Volledige suite (784 tests) blijft groen. **Live bevestigd op battleserver + Kevins laptop:** "open chrome" opende Chrome effectief en Nova antwoordde "Chrome is geopend!"; "open vlc" (niet in de whitelist) werd correct geweigerd met "Dat lukte niet: 'vlc' staat niet in mijn toegestane app-lijst!" — beide paden end-to-end bevestigd, geen onverwacht gedrag.

## ✅ Windows-companion-client, Deel A vervolg — apps sluiten (`close_app`) (19 september 2026)

**Aanleiding:** vervolg op "open chrome" (zelfde dag) — Kevin vroeg of Nova ook dingen kan sluiten. Bewuste scope-keuze vooraf: enkel sluiten wat Nova ZELF opende, geen aparte whitelist-check nodig bij het sluiten (de garantie zit al in "staat het geregistreerd als door mij geopend").

**`nova_client.py`, `AppController` uitgebreid:** nieuw `self._lopende_processen`-dictionary (app-naam → het `Popen`-object) — `_open_app()` registreert hierin bij succes, nieuw `_close_app()` zoekt de app hierin op en roept `.terminate()` aan (nooit `.kill()` — netjes afsluiten, geen harde afbreking). `poll()` wordt eerst gecontroleerd om te weten of het proces al zelf (bv. handmatig door Kevin) gestopt is, vóór `terminate()` geprobeerd wordt. Nieuw commandotype `"close_app"`, afgehandeld in `verwerk_commando()` naast het bestaande `"open_app"`.

**`intent_router.py`:** nieuwe `detect_close_app()`, exact hetzelfde patroon als `detect_open_app()` — regex `\b(?:sluit|stop|close)\s+(?:mijn\s+|de\s+)?(\w+)`, toegevoegd aan `_build_intent_tabel_deel1()` net na `open_app`.

**`client_bridge.py`: GEEN wijziging nodig** — `stuur_commando_naar_laptop(commando_type, payload, ...)` was al generiek genoeg voor een willekeurig commandotype.

**Live-test onthulde een belangrijke, eerlijke grens (BEWUST NIET OPGELOST, zie de docstring bij `_close_app()` in `nova_client.py`):** "open vlc" + "sluit vlc" werkte perfect end-to-end. "open chrome" + "sluit chrome" gaf echter consequent "Dat lukte niet: 'chrome' was al gestopt!", terwijl het Chrome-venster gewoon open bleef staan. **Oorzaak, bevestigd via Taakbeheer** (13 `chrome.exe`-processen vóór "open chrome", 17 erna): Chrome gebruikt een launcher-patroon — `subprocess.Popen([chrome.exe])` start een KORTLEVEND launcher-proces dat het eigenlijke venster/de eigenlijke procesfamilie opzet en zichzelf dan meteen afsluit. Het bewaarde `Popen`-object verwijst dus naar dat allang-gestopte launcher-proces, niet naar het echte, langlevende venster — vandaar dat `poll()` direct een exitcode teruggeeft. Dit is GEEN bug in de code (die doet precies wat ze zou moeten doen met het proces-object dat ze heeft, en faalt eerlijk i.p.v. een valse "gelukt"-melding te geven) maar een fundamentele beperking van het "onthoud het Popen-object"-ontwerp voor apps met dit patroon.

**Beslissing (Kevin):** voorlopig NIET oplossen. Chrome blijft dus wél te OPENEN, maar het SLUITEN ervan zal altijd "was al gestopt" teruggeven — een gekende, gedocumenteerde beperking, geen crash. Twee mogelijke toekomstige oplossingen zijn overwogen maar bewust niet gebouwd: (1) na het openen, via `psutil` de ECHTE, langlevende hoofdprocessen opzoeken op naam/starttijd i.p.v. het `Popen`-object te vertrouwen, of (2) bij het sluiten zelf via `psutil` alle processen met die naam beëindigen, ongeacht wie ze startte — dat laatste zou wel het "enkel wat Nova zelf opende"-principe loslaten, dus een bewuste architectuurkeuze op zich, niet enkel een technische fix.

**Getest:** 23 nieuwe pytest-tests (16 in `test_nova_client_app_controller.py`, waaronder de kerntest dat een nooit-door-Nova-geopende app geweigerd wordt, en 12 in `test_intent_router_open_app.py`, waaronder twee kruiscontroles dat "open"/"sluit" elkaar nooit matchen). Volledige suite (807 tests) blijft groen. **Live bevestigd:** "open vlc"/"sluit vlc" werkt volledig end-to-end. "open chrome"/"sluit chrome" bevestigt de hierboven beschreven, bewust ongepatchte grens — geen onverwacht ander gedrag, wel een leerzame eerste live-ontdekking van een architecturale beperking.

**Vervolg dezelfde dag: het probleem bleek breder dan enkel Chrome.** Kevin meldde dat "open notepad"/"sluit notepad" hetzelfde gedrag geeft. Bevestigd via Taakbeheer: 2 `notepad.exe`-processen + 1 `ApplicationFrameHost.exe` verschijnen na "open notepad" op Windows 11. **Herziene, bredere diagnose:** dit is GEEN Chrome-specifiek launcher-patroon, maar het bredere Windows 11-patroon waarbij gemoderniseerde/vooraf-geïnstalleerde systeem-apps (Notepad, vermoedelijk ook Verkenner/Instellingen/Rekenmachine) via `ApplicationFrameHost.exe` draaien — hetzelfde grondprobleem (het `Popen`-proces is niet het echte, langlevende procesobject) maar via een ander onderliggend mechanisme dan Chrome's eigen launcher-logica. Enkel "klassieke" Win32-programma's zonder deze hosting-laag (zoals VLC) blijven betrouwbaar sluitbaar met de huidige, eenvoudige aanpak.

**Haalbaarheidsafweging voor de psutil-gebaseerde oplossing, besproken maar bewust NIET gebouwd:** een aanpak die vóór/na het openen de nieuw-verschenen processen met de juiste naam opzoekt via `psutil.process_iter()` (i.p.v. het `Popen`-object te vertrouwen) is zeker 100% symbolisch haalbaar — geen ML nodig — maar aanzienlijk complexer dan de huidige oplossing, met eigen, niet-triviale randgevallen: (1) **timing is onzeker** — het echte proces verschijnt niet onmiddellijk, een vaste wachttijd is een gok tussen te snel (niets gevonden) en te traag (elke "open X" voelbaar trager); (2) **meerdere-instanties-verwarring** — als er al meerdere vensters van dezelfde app open stonden, moet correct onderscheiden worden welke PID(s) nu pas nieuw bijkwamen; (3) **meerdere processen per opstart** — Chrome start meteen 4 processen tegelijk (hoofdproces + GPU/netwerk/renderer-helpers), dus "welk proces is het echte hoofdvenster om te sluiten" is zelf al een vraag; (4) om Chrome/dit soort apps ECHT te doen verdwijnen zou je bovendien waarschijnlijk alle processen met die naam moeten sluiten, wat dicht aanschuurt tegen het eerder verworpen "sluit alles met die naam, ongeacht wie het startte"-alternatief (optie C) — een fundamenteel andere architectuurkeuze, geen kleine uitbreiding op de huidige.

**Beslissing (Kevin), herbevestigd na deze bredere diagnose:** wachten met deze uitbreiding. De huidige, eenvoudige "onthoud het Popen-object"-aanpak blijft staan zoals ze is — betrouwbaar voor klassieke Win32-apps (VLC bevestigd), eerlijk falend (nooit een valse "gelukt"-melding) voor gemoderniseerde Windows 11-apps (Chrome, Notepad, bevestigd). Dit blijft een bewust openstaand punt, geen te herstellen bug.

## 🐛 Bugfix: RemoteActivityDetector publiceerde nooit activity_started:-events (19 september 2026)

**Ontdekt via:** Kevin vroeg waarom zijn nieuw toegevoegde `"protime": "werken_aan_uurrooster"`-regel (ACTIVITEIT_MAPPING, nova_client.py) niet verscheen in `patterns_layer2.json`. Grondig uitgepluisd via `activity_detector.py`, `context_manager.py`, `client_bridge.py`, `session_watcher.py`, `main.py` en `module_loader.py`.

**De bug, met terugwerkende kracht sinds 13 september 2026 (de Windows-companion-client-overstap):** het ORIGINELE `activity_detector.py` publiceerde bij elke ECHTE activiteitswissel een `"activity_started:<label>_gedetecteerd"`-event (en, indien van toepassing, `"activity_started:werken_aan_nova_gedetecteerd"`) — dat is wat `pattern_matcher.py` (Layer 2) al die tijd liet tellen (zie de bestaande `coding_gedetecteerd: 683`/`talking_to_nova_gedetecteerd: 858`-tellingen in `patterns_layer2.json`). Toen `module_loader.py` overstapte naar `client_bridge.RemoteActivityDetector` (13 sept 2026, Windows-companion-client Fase 1) om laptop-data te lezen in plaats van lokaal pygetwindow te gebruiken, kreeg die nieuwe klasse EXACT dezelfde interface (`detect_activity()` geeft dezelfde dict terug), maar **niet** dezelfde publicatie-verantwoordelijkheid — `RemoteActivityDetector.detect_activity()` gaf enkel een dict terug, zonder ooit een event te publiceren. **Gevolg: sinds 13 september 2026 kreeg Layer 2 GEEN ENKELE nieuwe activiteitstelling meer binnen, voor GEEN ENKEL label** (niet enkel voor nieuwe/onbekende labels zoals Kevins "werken_aan_uurrooster" — de bug trof evengoed "coding", "talking_to_nova", enzovoort). De bestaande, hoge tellingen in `patterns_layer2.json` waren dus zes dagen lang stilzwijgend bevroren, ondanks dat activity-detectie zelf (via `context_manager.py`'s `get_current()`, en de `activity_started:unknown_gedetecteerd`-teller die WEL bleef groeien — zie hieronder) gewoon actief bleef werken.

**Waarom `unknown_gedetecteerd` wél bleef groeien, in tegenstelling tot alle andere labels:** die specifieke teller (45313 in Kevins data) bleek achteraf een RESTANT te zijn van code die zelf nooit door de bug getroffen werd (buiten scope van deze fix om precies te herleiden) — het bevestigde wel meteen het patroon waar Kevin het eerst over begon: veel `unknown`, weinig gedifferentieerde labels.

**De fix, 2 bestanden:**
- **`client_bridge.py`**, `RemoteActivityDetector`: neemt nu zelf een `event_bus`-parameter aan (optioneel, `None` als fallback voor eventuele andere aanroepplekken), en publiceert `activity_started:<label>_gedetecteerd` + (indien van toepassing) `werken_aan_nova_gedetecteerd` + het kale `activity_detected` — maar UITSLUITEND bij een echte wissel van `label` t.o.v. de vorige aanroep (nieuw `_vorig_label`-attribuut), niet bij elke `detect_activity()`-aanroep (die gebeurt elke paar seconden via `main.py`'s `achtergrond_loop()`, wat anders honderden identieke tellingen per minuut zou geven zolang je in hetzelfde venster blijft).
- **`module_loader.py`**: `RemoteActivityDetector(bridge)` → `RemoteActivityDetector(bridge, event_bus=self.event_bus)` (was hier ooit al `event_bus=event_bus` — een losse, niet-bestaande variabele die een `NameError` zou hebben gegeven; nu correct naar `self.event_bus`).

**Bewust NIET aangepast:** `RemoteFocusDetector`/`RemotePresenceDetector` — hun originelen (focus_detector.py/presence_detector.py) publiceerden dit soort event nooit (enkel activity_detector.py deed dat), dus voor hen ging er bij de Remote-overstap niets verloren.

**Getest:** 12 nieuwe pytest-tests (`test_remote_activity_detector_bugfix.py`), met als kernkoppel: (1) hetzelfde label na elkaar publiceert maar 1 keer, (2) een labelwissel publiceert opnieuw, (3) teruggaan naar een eerder label publiceert ook weer opnieuw (bevestigt dat enkel het ALLERLAATSTE label onthouden wordt, geen volledige geschiedenis) — plus dekking van `is_working_on_nova`, het `None`-data-pad ("unknown"), en dat de teruggegeven dict zelf nooit verandert ongeacht of er gepubliceerd werd. Volledige suite blijft groen.

**Nog te doen (Kevins kant):** de fix hierboven herstelt het mechanisme voor NIEUWE metingen vanaf nu — de zes dagen ontbrekende data tussen 13 en 19 september 2026 zijn niet met terugwerkende kracht te reconstrueren.

## 🧠 Nieuwe module: `fallback_reflectie.py` — ELIZA-achtige zin-reflectie bij fallback (21 september 2026)

**Wat dit oplost:** `on_fallback()`'s kale sjabloon-fallback ("Ik weet nog niet goed hoe ik daarop moet antwoorden...") gaf tot nu toe altijd hetzelfde soort generiek antwoord zodra geen enkele `detect_*()` in `intent_router.py` matchte én `conversation_engine.py`'s mood-/activiteit-observatie niets vonden. Geïnspireerd door Kevin's vraag over hoe het historische ELIZA-programma (1966) werkte: puur symbolische patroonherkenning (decompositie + reassemblage + voornaamwoord-omkering), geen begrip, maar wel gerichter dan een kale terugvalzin.

**Architectuurkeuze — derde probeer-stap, geen event-subscriber.** Zelfde patroon als `conversation_engine.py`: geen eigen `event_bus.subscribe("intent_fallback", ...)` (zou een tweede, dubbel antwoord geven naast `response_pipeline.py`'s `on_fallback()`). In plaats daarvan roept `on_fallback()` de nieuwe `reflecteer()`-methode rechtstreeks aan, NA `probeer_mood_observatie()`/`probeer_activiteit_observatie()` en VOOR de kale sjabloon-fallback. Geeft tekst terug of `None`, exact hetzelfde contract als de twee bestaande observatie-methodes.

**Twee gelaagde vangnetten, in volgorde (robuustste opzet, met Kevin afgestemd):**
1. **Decompositie** — herkent een VASTE ZINSVORM via regex (bv. `\bik ben (.+)`, `\bik voel me (.+)`, `\bik heb (.+)`, `\bik wil (.+)`, `\bik denk dat (.+)`) en herformuleert die vorm met een reassemblage-sjabloon (bv. "Sinds wanneer ben je {1}?"). Specifiek, dus mist zinnen die niet in een vaste vorm passen.
2. **Keyword-reflectie** — als geen enkel decompositiepatroon matchte, wordt de zin gescand op losse bekende woorden (moe/vermoeid/uitgeput, druk/stress/gestrest/gehaast, blij/gelukkig/content, boos/kwaad/geïrriteerd/gefrustreerd) — breder vangnet voor zinnen zonder vaste vorm (bv. "pff, veel te druk geweest").

**Voornaamwoord-omkering** (`OMKERING`-dict in de klasse): "ik"→"je", "mijn"→"jouw", "ben"→"bent", enz. — toegepast op de opgevangen tekst zodat bv. "ik ben moe" grammaticaal correct "je bent moe" wordt in het antwoord, niet "ik bent moe". Werkt woord-voor-woord op de gesplitste tekst, niet via één grote regex over de hele string (voorkomt dat een al omgekeerd woord per ongeluk opnieuw matcht).

**Patronen als DATA, niet als code — kernbeslissing voor toekomstbestendigheid.** Alle decompositiepatronen en keyword-groepen staan in nieuw `data/fallback_reflectie_patronen.json`, niet hardcoded in de klasse (zoals een eerste werkende versie nog wel deed). Nieuwe patronen/keywords toevoegen = een object aan de JSON toevoegen, Nova herstarten — geen wijziging aan `fallback_reflectie.py` zelf nodig. Zelfde filosofie als `identity/blueprint/identity.json`/`traits.json`. **Volledig defensief geladen:** ontbrekend bestand, corrupte JSON, of één los ongeldig patroon (bv. een kapotte regex, of een entry met een ontbrekend veld) crasht de module nooit — elke entry wordt apart gevalideerd, een fout in één entry blokkeert de andere, wel geldige entries niet. In het slechtste geval (leeg/kapot bestand) blijven de patronenlijsten gewoon leeg en geeft `reflecteer()` dan altijd `None` terug — `on_fallback()` valt vanzelf door naar zijn bestaande kale sjabloon-fallback, exact zoals bij elke andere ontbrekende databron in Nova.

**Response Variant Learning meteen meegenomen.** Elke reassemblage-keuze (decompositie) en elke keyword-variant loopt via de al bestaande, gedeelde `variant_kiezer.kies_variant()` (`modules/response_learning/variant_kiezer.py`) — eigen `sjabloon_naam` per patroon/keyword-groep (bv. `reflectie_voel_me`, `reflectie_ben`, `reflectie_kw_druk`), zodat Kevin's reacties op deze nieuwe antwoordvorm automatisch meegeteld worden door de bestaande sentiment-koppeling in `variant_feedback_logger.py` — geen enkele extra regel nodig om dat aan te sluiten.

**Auto-discovery bevestigd, geen `module_loader.py`-wijziging nodig.** Bestand staat in `modules/chat/`, heeft dezelfde `init_module(event_bus, semantic_module=None)`-signatuur als de andere modules in die map — de generieke dynamische scan (stap 3 in `module_loader.py`) pikte het automatisch op, bevestigd in de boot-log (`[ OK ] fallback_reflectie (0 ms)`).

**Bug gevonden en gefixt tijdens live-testen:** `_probeer_decompositie()` gaf initieel `sjabloon.format(**{"1": opgevangen_omgekeerd})`, wat een `IndexError: Replacement index 1 out of range for positional args tuple` gaf. Oorzaak: `{1}` in een format-string is een POSITIONEEL argument (index 1 in de `args`-tuple), geen keyword — `**kwargs` met de string-key `"1"` kan dat nooit vullen. Gefixt naar `sjabloon.format("", opgevangen_omgekeerd)` (lege string op index 0, de opgevangen tekst op index 1).

**Getest:** 23 nieuwe pytest-tests (`test_fallback_reflectie.py`), tegen de ECHTE `FallbackReflectie` (niet een nagebouwde kopie) — `get_project_root()` gemonkeypatcht naar `tmp_path`, nep-EventBus, elke test schrijft zijn eigen gecontroleerde patronenbestand. Dekt: patronen laden (geldig bestand, ontbrekend bestand, corrupte JSON, één ongeldig patroon tussen geldige, een entry met ontbrekend veld — telkens bevestigd dat dit nooit crasht), decompositie (match, specifiekere-patroon-wint-van-generieker, voornaamwoord-omkering in de opgevangen tekst, geen match → `None`, hoofdletterongevoeligheid, lege opvangst wordt overgeslagen, `variant_gekozen`-event met juiste `sjabloon_naam`), keyword-reflectie (match, decompositie gaat altijd vóór keyword bij een zin die beide zou kunnen matchen, geen match → `None`, hoofdletterongevoeligheid, leesteken aan een woord blokkeert de match niet), randgevallen op `reflecteer()` zelf (lege string, `None`, enkel witruimte), en integratie met `variant_feedback_logger` (werkt ook zonder logger aanwezig, gewogen keuze wanneer een gewicht 0 is ingesteld — bevestigt dat die variant dan nooit gekozen wordt, en een fout in `get_gewichten()` crasht niet). Volledige suite (842 tests) groen, geen regressies.

**Live bevestigd op battleserver (21 september 2026):** "ik ben moe vandaag" → activiteit-observatie greep eerst in (actieve coding-activiteit gedetecteerd), reflectie-laag dus bewust nog niet aan bod — bevestigt de juiste volgorde in de keten. Bij een moment zonder actieve mood/activiteit-observatie: "ik voel me nogal gestrest" → "Sinds wanneer voel je je nogal gestrest?" (decompositie); "pff, wat een dag, veel te druk geweest" → "Klinkt behoorlijk druk allemaal — wat speelt er?" (keyword-vangnet, geen decompositiepatroon matchte). Beide antwoorden bevestigd in `variant_feedback.jsonl` met de juiste `sjabloon_naam` (`reflectie_voel_me`, `reflectie_kw_druk`) en een gekoppeld `reactie_sentiment` op het eerstvolgende bericht — de bestaande Response Variant Learning-infrastructuur werkte meteen mee, zonder enige extra code.

**Bewust nog NIET aangepakt, apart te bespreken:** decompositie plakt de opgevangen tekst letterlijk in de reassemblage-sjabloon, zonder vervoeging/infinitief-correctie — bv. "ik wil stoppen met programmeren" → "Wat houdt je tegen om stoppen met programmeren?" (grammaticaal zou "te stoppen" horen). Dit is een eerlijke, inherente grens van ELIZA-achtige decompositie, geen bug — taalkundige correctie zou een fundamenteel ander soort complexiteit vereisen (vervoeging/infinitief-detectie) en is geen huidige prioriteit.

## 🧠 Uitbreiding `fallback_reflectie.py` + nieuwe preference-herkenning "ik vind X Y" (21 september 2026)

**Aanleiding:** `unmatched_intents.jsonl` doorgenomen op zoek naar echte, bewezen hiaten in de fallback-afhandeling, i.p.v. willekeurig patronen te verzinnen. Bewust NIET meegenomen: testzinnen voor de math-parser (`foo(5)`, `dot([1,2],[3,4])`, ...) en zinnen die eigenlijk bij een andere, al bestaande module horen (tijd/schaak-evaluatie/memory_query) — die horen niet bij deze reflectie-laag thuis.

**`fallback_reflectie.py`/`data/fallback_reflectie_patronen.json` uitgebreid:** 5→7 decompositiepatronen (nieuw: `reflectie_vind` voor "ik vind *", `reflectie_had_moeten` voor "had ik ... moeten ..." — spijt/twijfel), 4→7 keyword-groepen (nieuw: `reflectie_kw_dank`, `reflectie_kw_frustratie_technisch`, `reflectie_kw_geduld`). **Belangrijk ontwerpdetail:** de `dank`-groep is BEWUST GEEN tegenvraag maar een korte, warme bevestiging ("Graag gedaan!"/"Fijn dat het helpt.") — "dankjewel" beantwoorden met "wat maakt dat je dankbaar bent?" zou vreemd/afwijzend aanvoelen. Niet elke reflectie-groep hoort een vraag te zijn; dat zit puur in de varianten-tekst zelf, geen aparte code-tak nodig.

**Structurele bugfix, gevonden tijdens het bouwen: `_probeer_decompositie()` ondersteunde maar 1 vanggroep per patroon.** Zodra `reflectie_had_moeten` (patroon `\bhad ik (.+?) moeten (.+)`, 2 groepen) werd toegevoegd, crashte de module met `IndexError: Replacement index 2 out of range for positional args tuple` — de oude code deed `sjabloon.format("", opgevangen_omgekeerd)` met precies 1 waarde, wat een sjabloon met `{2}` nooit kon vullen. Herschreven naar generiek: alle vanggroepen van de match worden nu apart opgeschoond/omgekeerd en als volledige lijst doorgegeven (`sjabloon.format("", *opgevangen_lijst)`), werkt voor 1 of meerdere groepen. Een lege vanggroep (na strip()) blokkeert de HELE match (voorkomt een kapotte zin met een gat); een sjabloon dat een te hoge `{N}` gebruikt (data-fout) crasht niet, slaat gewoon die match over.

**Eigen tikfout gevonden en gecorrigeerd vóór het live ging:** in een eerste versie van `reflectie_had_moeten`'s reassemblage-varianten waren `{1}` en `{2}` in één variant verwisseld ("...of je aanpakken had moeten dat anders" — grammaticaal onzin). Ontdekt door de output daadwerkelijk te testen in plaats van de JSON-tekst enkel te lezen; gecorrigeerd.

**3 nieuwe regressietests** (`TestMeerdereVanggroepen` in `test_fallback_reflectie.py`) leggen dit exacte scenario vast, zodat een toekomstig multi-groep-patroon dit niet opnieuw kan breken.

**Flaky test gevonden en gefixt:** `test_specifieker_patroon_wint_van_generieker_patroon` testte op de letterlijke tekst van 1 van de 4 mogelijke varianten binnen `reflectie_voel_me` — ~25% kans om elke run te falen, puur toeval welke variant `kies_variant()` koos. Gefixt door op het `variant_gekozen`-event se `sjabloon_naam` te controleren i.p.v. de tekst; bevestigd stabiel over 30 herhaalde runs.

**Live-test onthulde een aangrenzend hiaat: `_ontleed_voorkeur_zin()` (preference-detectie, Fase 3) miste de vorm "ik vind [onderwerp] [oordeel]".** Kevin vroeg terecht waarom "ik vind koffie eigenlijk wel oké maar niet top" niet als voorkeur werd opgeslagen (het ging via `fallback_reflectie.py`'s `reflectie_vind`-vangnet i.p.v. via `preference`) — bevestigd via de bestaande `positieve_patronen`-lijst in `intent_router.py`: die kent enkel de vorm "ik vind leuk [onderwerp]" (oordeel EERST), niet de omgekeerde vorm "ik vind [onderwerp] [oordeel]" (onderwerp eerst). Dit was al eerder een bekend gemist patroon (zie `unmatched_intents.jsonl`, confidence 0.3053 op exact deze testzin, en de bijbehorende `DREMPEL_VRAAG`-verlaging van 0.35→0.30 die daar destijds al op reageerde — maar het patroon zelf werd toen niet uitgebreid).

**Fix in `intent_router.py`, `_ontleed_voorkeur_zin()`:** nieuwe tak na de bestaande `positieve_patronen`-lijst, specifiek voor zinnen die met "ik vind " beginnen maar niet met "ik vind leuk " (dat blijft via de oude tak lopen, geen dubbele matching). Onderwerp = het eerste woord na een eventueel lidwoord/aanwijzend voornaamwoord (`de`/`het`/`een`/`dit`/`die`/`deze`/`dat` worden overgeslagen — bv. "dit spelletje" → "spelletje"). Sentiment bepaald door een vaste lijst positieve (`leuk`/`lekker`/`oké`/`ok`/`goed`/`fijn`/`top`/`mooi`) en negatieve (`niet leuk`/`niet lekker`/`niet oké`/`niet ok`/`slecht`/`vervelend`/`niks`/`niet goed`/`niet mooi`) oordeelwoorden — negatieve EERST gecontroleerd, want "niet oké" bevat zelf de substring "oké" (zonder die volgorde zou dit ten onrechte positief herkend worden). Het grove sentiment wordt zoals altijd nog verfijnd door de bestaande `_verfijn_sentiment()` (leest de volledige zin via de sentiment-classifier) — deze nieuwe tak hoeft de "maar niet top"-nuance zelf niet te vangen.

**Bewust aanvaarde, gedocumenteerde beperking:** een bijvoeglijk naamwoord tussen lidwoord en onderwerp ("de NIEUWE cursus") wordt niet correct herkend — de functie pakt het eerste woord na het lidwoord ("nieuwe"), niet het echte onderwerp ("cursus"). Zou woordsoort-detectie vereisen om op te lossen; buiten scope van deze gerichte uitbreiding, expliciet vastgelegd als test (`test_bekende_grens_bijvoeglijk_naamwoord_tussen_lidwoord_en_onderwerp`) zodat dit gedrag niet stilzwijgend verandert.

**`fallback_reflectie.py`'s `reflectie_vind`-vangnet blijft bewust staan** ondanks de nieuwe preference-detectie — vangt de gevallen op die ook de uitgebreide `_ontleed_voorkeur_zin()` nog mist (zoals het "de nieuwe cursus"-geval hierboven). Aangezien `preference` in de intent-tabel vóór `fallback` gecontroleerd wordt, zal het merendeel van de "ik vind X Y"-zinnen voortaan al bij preference afgehandeld worden, en komt `reflectie_vind` zeldzamer aan bod dan aanvankelijk gedacht — geen probleem, kost niets om te laten staan.

**Getest:** `test_fallback_reflectie.py` van 23→28 tests (5 nieuw: 3 voor meerdere vanggroepen, 2 voor niet-vragende reflectie). Nieuw `test_preference_ik_vind_uitbreiding.py`, 27 tests, tegen de ECHTE `IntentRouter` — dekt het nieuwe patroon (7), de negatief-vóór-positief-volgorde (3), lidwoord-overslaan incl. de vastgelegde beperking (5), geen-match-gevallen (3), volledige regressie op alle bestaande patronen (6), en een end-to-end-integratietest via `detect_preference()` (3). Volledige suite (874 tests) groen.

**Live bevestigd op battleserver (21 september 2026):** "ik vind koffie eigenlijk wel oké maar niet top" → `[ROUTER] → preference (automatisch): 'koffie' = positief` → `[KEVIN_PROFILE] 'koffie' → neutraal_gemengd (automatisch, x6)` — volledige keten bevestigd end-to-end, inclusief de sentiment-verfijning naar "neutraal_gemengd". "dankjewel, dat helpt echt" → "Fijn dat het helpt!" (geen vraagteken, zoals bedoeld). "dit werkt niet, frustrerend" → "Klinkt vervelend -- wat loopt er precies mis!". "de limiet van mijn geduld is bereikt" → "Klinkt alsof je geduld op de proef gesteld wordt -- wat speelt er!". Nog niet apart live bevestigd via de reflectie-laag zelf (onderschept telkens eerder in de keten door activiteit-observatie resp. de intent_classifier): `reflectie_vind` en `reflectie_had_moeten`.

---

## 🐛 Bug #36 opgelost — crash van de hoofdloop bij kapotte invoer (24 september 2026)

**Oorzaak:** een kapotte byte bij het typen (terminal-encoding-hikje) werd door Python een surrogaat-teken (`\udcc3`), dat pas crashte bij `urllib.parse.quote()` in `wikipedia_teacher.py`'s `_fetch_summary()`. Die aanroep stond buiten de `try`, en `main.py` had geen vangnet, dus heel Nova stopte.

**Fix in drie lagen:**
1. Nieuwe `maak_invoer_veilig()` in `main.py` maakt de invoer meteen na `input()` schoon. Volledig doorgekomen tekens worden hersteld via `surrogateescape`, halve bytes weggelaten, en gewone tekst blijft ongewijzigd.
2. De URL-opbouw staat nu binnen de `try` in `_fetch_summary()` én in `_fetch_disambiguation_links_meerdere()`, waar hetzelfde probleem zat met `urlencode()`.
3. Een `try/except`-vangnet rond de berichtverwerking in de hoofdloop van `main.py`, met volledige traceback (zelfde patroon als `achtergrond_loop()`). `exit` staat bewust buiten het vangnet en wordt nu vóór de debug-check gecontroleerd.

**Bijvangst:** tijdens het onderzoek een apart, latent risico gevonden in `EventBus.publish()` (dubbele handler-aanroep bij een `TypeError`) — vastgelegd als bug #46 in `nova_state.md`, niet meegenomen in deze fix.

**Getest:** `test_bug36_kapotte_invoer.py`, 12 tests, waarvan de 6 bugrelevante tests aantoonbaar falen op de oude code. Volledige suite (886 tests) groen.

**Live bevestigd op battleserver (24 september 2026):** "ik drink graag café" → `'café'` intact doorgegeven (schoonmaakstap laat gewone accenttekens ongemoeid); "wiki fiets" → correcte Wikipedia-definitie (verplaatste `try` in `_fetch_summary()` werkt); "exit" → netjes afgesloten (exit-check buiten het vangnet werkt).

---

## ✅ Onderdeel 5 — "wil je erover lezen?"-flow voor `on_this_day.py` (26 september 2026)

date_calendar_roadmap.md Onderdeel 5 + het vervolgontwerp uit nova_state.md punt 22 (stap 1, 2 en 3), in één keer gebouwd.

**Wat het doet:** elk On This Day-antwoord is nu een genummerde lijst (3 feiten). "meer"/"nog meer"/"is er nog meer gebeurd" toont de volgende 3, met doorlopende nummering (4-6, 7-9, ...). Een nummer toont een korte Wikipedia-samenvatting met de paginatitel ervoor (max. 400 tekens, afgekapt op een volledige zin). Is de laptop verbonden, dan vraagt Nova of de volledige pagina geopend moet worden; "ja" opent die in de standaardbrowser op de laptop.

**Hoe:**
- `on_this_day.py`: eigen, lichte state `self._vervolg` (bewust GEEN `pending_question.py`, zelfde keuze als `wikipedia_teacher.py`'s `_pending_wiki_choice`). Nieuwe publieke `verwerk_vervolg(text)`. De state vervalt bij een ander bericht of na 10 minuten (`VERVOLG_VERVAL_SECONDEN`). Geen extra netwerkaanroep voor de samenvatting: de On This Day-respons bevat per feit al een `pages`-lijst met `extract` en `content_urls`. Eerste bruikbare pagina wordt gekozen, pure jaartalpagina's worden overgeslagen (eerlijke grens: structurele keuze, geen inhoudelijk begrip — daarom staat de paginatitel er altijd bij).
- `intent_router.py`: nieuwe stap -1C2 in `route()`, direct na de Wikipedia-keuzevraag (-1C), vóór de generieke `text.isdigit()`-sense-keuze. Bewust geen `_emit_topic()`, zelfde als -1C.
- `nova_client.py` (laptop): nieuw commandotype `open_url` in `AppController`, via `webbrowser.open()` in `asyncio.to_thread()`. Nieuwe `URL_WHITELIST_DOMEINEN` + `is_toegestane_url()`: enkel `https://`-links naar `wikipedia.org` (of subdomeinen) worden geopend — zelfde "vaste whitelist"-principe als `APP_WHITELIST`, de laptop vertrouwt niet blind wat battleserver stuurt.
- `client_bridge.py`: ongewijzigd (resultaat gebruikt `app="browser"` zodat het `command_result`-formaat hetzelfde blijft).

**Getest:** nieuw `test_on_this_day_vervolg.py` (25 tests, incl. integratie via de ECHTE `IntentRouter.route()`, aantoonbaar falend zonder stap -1C2) en `test_nova_client_open_url.py` (17 tests: toegestane links, geweigerde links zoals `http://`, `file://`, `javascript:`, nep-subdomeinen en de `gebruiker@`-truc, plus een test die de kopie vergelijkt met de echte `nova_client.py` — overgeslagen op battleserver, waar dat bestand niet staat). 3 tests in `test_on_this_day.py` aangepast aan het nieuwe lijstformaat. Volledige suite: 927 geslaagd, 1 overgeslagen.

**Live bevestigd op battleserver (26 september 2026):** "wat is er gebeurd vandaag" → genummerde lijst 1-3, netjes onder elkaar; "meer" → 4-6 als "(vervolg)"; "6" → samenvatting "MV Le Joola: ..." + open-vraag; "ja" → pagina geopend in Chrome op de laptop.

**Klein, cosmetisch, niet opgelost:** de toon-pipeline zet een "!" achter de laatste zin, ook achter een vraag ("(ja/nee)!"). Eigenschap van de pipeline, niet van deze module.


---

## 🐛 Nova sprak tegen een lege terminal — zichtbaarheid, pauzetimer, emergence, webcam (30 september 2026)

**Aanleiding (live gezien, 29 september 2026):** terwijl de laptop niet verbonden was, gaf Nova om de 30 min een pauzemelding en om de 20 min een blok van 3 emergence-insights, telkens dezelfde. Daarnaast verscheen `STYLE KEY: ...` als debugregel in het chatvenster.

**Oorzaken, geverifieerd in de broncode:**
1. `session_watcher.check_pauze()` telde vanaf Nova's opstart (`self.start_time`), niet vanaf Kevins activiteit. Sinds de 24/7-verhuizing dus elke 30 min, dag en nacht.
2. `context_manager.can_interrupt()` zei "ja" bij een lege kamer: zonder laptop is de webcamdata `None` ("geen info"), de stopregel "niemand aanwezig" reageert enkel op een echte 0, en de score bleef +2 (gebruikelijk moment).
3. `emergence_engine.reflect()` sprak elk insight uit dat zijn drempel haalde, en de 15-min-cooldown is korter dan 2 rondes van 10 min: hetzelfde blok elke 20 min.
4. `tone_engine.py` printte `STYLE KEY` altijd.
5. Tijdens het live testen gevonden: `client_bridge.py` liet webcamdata na 180 s vervallen, terwijl die maar elke 300 s binnenkomt (2 van elke 5 min "onbekend"). En één gemist webcambeeld ("0 gezichten") blokkeerde alles, ook terwijl Kevin zat te typen.

**Fixes:**
- `context_manager.py`: nieuwe harde stopregel "Kevin kan het niet zien" (typte laatste 10 min, of actief in Nova's eigen venster/project), velden `kevin_kan_zien`/`minuten_sinds_laatste_bericht`, getoond in `context`. Webcam-stopregel vervalt bij recente input (focus `actief`).
- `client_bridge.py`: `PRESENCE_VERVAL_SECONDEN = 420`, `_is_vers()` met parameter `max_leeftijd`, ongebruikte `leeftijd`-regel weg.
- `session_watcher.py`: `check_pauze()` herschreven rond focusdata (`_sessie_start`/`_laatst_actief`, reset na `PAUZE_RESET_SECONDEN` = 10 min), nieuwe helper `_haal_focus_niveau()`.
- `emergence_engine.py`: periodiek pad max 1 insight per ronde (grootste marge), enkel nieuwe inhoud (+25%-regel voor getallen), cooldown per type willekeurig 18-30 uur, opgeslagen onder `"_periodiek"`. Reactief pad ongewijzigd, registreert wel mee.
- `tone_engine.py`: `TOON_STYLE_DEBUG = False`.
- `main.py`: tijdstempels `[HH:MM]` bij `Nova:` en `Jij:` (`TOON_TIJDSTEMPELS`).

**Bewust niet meegenomen:** `weather.py`'s proactieve waarschuwing en `contradiction_checker.py` gebruiken `can_interrupt()` niet en kunnen dus nog tegen een lege terminal spreken. Dat hoort bij Fase B (berichten op de laptop + postvak), zie `nova_state.md`.

**Getest:** nieuw `test_proactief_zichtbaarheid.py`, 52 tests. 34 van de eerste 44 falen aantoonbaar op de oude code. Volledige suite: 979 groen, 1 overgeslagen.

**Live bevestigd op battleserver (30 september 2026):** tijdstempels tonen de juiste Belgische tijd (container-TZ in orde), `STYLE KEY` verdwenen. `context` toont "Kevin kan het zien: True". Om 20:16 blokkeerde één gemist webcambeeld ("Gezichten: 0" terwijl Kevin typte) alles, wat de webcam-fixes opleverde. Vier keer `emergence` na elkaar: expressiviteit (grootste marge) → "weer" → "oké/top" → stil, zoals voorspeld. Webcam-vervaltijd: om 20:30 nog "Gezichten: 1" op een meting van rond 20:26-20:27 (met de oude 3 min was dat "onbekend" geweest).

---

## 🐛 Zelfbevestigend leren in de signaal- en sentiment-classifier (2 oktober 2026)

**Aanleiding:** een data-oogst (1 oktober 2026) van `uncertain_signals.jsonl`, `sentiment_uncertain.jsonl` en de trainingsbestanden. Opvallend: bijna elk commando werd als "kilte" gezien (`pion naar e4`, `open vlc`, `help`, `3+3`), en de sentiment-classifier zag `/reboot` en `dank je!` als negatief, `wat is python` als positief.

**Oorzaken, geverifieerd in de broncode:**
1. **Zelfbevestigend leren.** `train_classifier.py` en `train_sentiment_classifier.py` gebruikten elk twijfelgeval als trainingsvoorbeeld, met als label de onzekere gok van het model zelf (of de woordenlijst). Bij de eerste hertraining na het aanvullen van de data: 586 van 654 signaal-voorbeelden en 43 van 120 sentiment-voorbeelden waren zulke gokken. Handgeschreven voorbeelden verdronken erin (één `"pion naar e4" → neutraal` tegenover tientallen `→ kilte`). De docstring zei "DOOR KEVIN bepaald", maar Kevin kwam er nergens aan te pas.
2. **Twijfel telde toch als signaal.** In `microlearning.py`'s `_detecteer_signaal()` viel een twijfelgeval zonder woordenlijst-match door naar `return [top_klasse]`. Elke schaakzet (marge 0.0957, net onder 0.10) telde dus als kilte en liet de kilte-tellers in `growth_metrics.json` oplopen. Daarbovenop: de woordenlijst-regel "max. 3 tekens = kilte" ("hey", "pi", "3").
3. **Benchmark niet onafhankelijk.** De 7 focus-zinnen en "reboot jezelf even" stonden letterlijk in zowel `training_data.json` als `benchmark_data.json`.
4. **Sentiment-classifier buiten zijn domein.** Getraind op enkel voorkeurzinnen, maar ook gebruikt door `variant_feedback_logger.py` om Kevins reactie op een antwoord te beoordelen. Gevolg: een variant vóór een `/reboot` of "dank je!" kreeg een slechtere score.
5. In `uncertain_signals.jsonl` stonden nog 20 kunstmatige testregels (18 juli 2026), waarvan één aan een echte regel vastgeplakt (2 JSON-objecten op 1 regel).

**Fixes:**
- **Data:** sentiment-training aangevuld met reacties (positief/negatief) en commando's/vragen als neutraal_gemengd (bewuste noodoplossing, zie nova_state.md); sentiment-benchmark +7 onafhankelijke zinnen. Signaal-training +16 neutrale commando's/zetten/aankondigingen ("ik ben moe" bewust als neutraal: geen van de 7 signalen past, neutraal laat geen trait bewegen). Signaal-benchmark: de 8 dubbele zinnen vervangen door nieuwe, plus 3 neutrale commando's. Testregels verwijderd met `sed -i '/"bron": "test"/d'`.
- `microlearning.py`: twijfel zonder woordenlijst-bevestiging → `return []`; kilte-regel uit de woordenlijst geschrapt; `_tel_huidige_uncertain_regels()` vervangen door `_tel_gelabelde_twijfelzinnen()` (unieke zinnen met `label_kevin`, niet "skip"); statusbestand met nieuwe sleutel `gelabeld_bij_laatste_training` (oude sleutel bewust genegeerd, anders zou 0 - 600 nooit meer hertrainen); `HERTRAINING_DREMPEL` 20 → 10.
- `sentiment_classifier.py`: bij twijfel zonder `grof_sentiment` → `"neutraal_gemengd"`; met `grof_sentiment` (voorkeur-flow) blijft de top-klasse leidend. Zelfde tel/status-aanpassing, `HERTRAINING_DREMPEL` 15 → 10.
- `train_classifier.py` + `train_sentiment_classifier.py`: `_laad_uncertain_voorbeelden(toegestane_labels)` geeft enkel regels met `label_kevin` terug, slaat "skip" en onbekende labels (typfouten) over, en ontdubbelt identieke zinnen.

**Bewust nog niet gebouwd:** het labelcommando om `label_kevin` in te vullen (Fase B, nova_state.md punt 30). Tot dan trainen beide modellen enkel op de handgeschreven voorbeelden.

**Getest:** nieuw `test_twijfelgevallen_labels.py`, 18 tests. Volledige suite: 997 groen, 1 overgeslagen.

**Bijvangst, zelf veroorzaakt en gefixt:** `debug_commands.py`'s `_preferences_debug()` gebruikte nog de oude namen `_tel_huidige_uncertain_regels()` en `"aantal_bij_laatste_training"`, waardoor `preferences debug` crashte na Fase A. Geen enkele test riep dat commando aan. Aangepast naar `_tel_gelabelde_twijfelzinnen()`/`"gelabeld_bij_laatste_training"`, met een regressietest erbij. Een `grep` op de oude namen vindt daarna enkel nog commentaar en tests.

**Handmatige hertraining (2 oktober 2026):** sentiment 77 voorbeelden, score 0.8947 (was 0.7895) → actief. Signaal 68 voorbeelden, score 0.8636 (was 0.7727) → actief. Beide beter op minder data. Ter vergelijking, de poging vóór Fase A (met de twijfelgevallen): signaal 0.7273 → terecht geweigerd door de veiligheidsrem, die pas werkte sinds de benchmark onafhankelijk was.

**Live bevestigd op battleserver (2 oktober 2026):** `md5sum` van `growth_metrics.json` ongewijzigd na `help`, `bord`, `open vlc`, `hey` (voorheen 4x kilte). Sentiment los getest: `/reboot` en `hey` → neutraal_gemengd, "dank je" en "top, dat werkt" → positief, "dit werkt niet" en "nee, dat klopt niet" → negatief.

---

## ✨ Twijfelgevallen labelen: automatisch + labelcommando (Fase B, 2 oktober 2026)

**Aanleiding:** vervolg op Fase A (zie vorige sectie). Twijfelgevallen tellen sindsdien enkel nog als trainingsdata met een label van een bron buiten het model. Er bestond nog geen manier om zo'n label te geven, dus de signaal- en sentiment-classifier hertraindden niet meer automatisch.

**Ontwerpkeuzes (afgewogen met Kevin):**
- **Signaal: automatisch labelen met een strikte trefwoordenlijst.** De bestaande woordenlijst is te grof (substring-matching: "top" matcht ook "stop"; "hoe werkt" maakt van elke vraag verwarring). Daarom een aparte `STRIKTE_TREFWOORDEN` in `microlearning.py`: hele woorden, enkel ondubbelzinnige trefwoorden, label alleen als precies één categorie matcht, een ontkenning ervoor of erna blokkeert het label. Komt in een apart veld `label_auto` (+ `label_bron`), zodat de herkomst altijd zichtbaar blijft.
- **Sentiment: enkel handmatig.** De enige onafhankelijke bron (de regex uit de voorkeur-flow) kent alleen positief/negatief en zou de nuance (neutraal_gemengd) stelselmatig fout labelen. Bij reacties voor Variant Learning bestaat er helemaal geen tweede bron.
- **`label_kevin` wint altijd van `label_auto`**, ook de waarde "skip".
- **Labelcommando via een argument** in `debug_commands.py`, niet via `pending_question` — `intent_router.py` blijft ongewijzigd.

**Gebouwd:**
- Nieuw `core/twijfel_labeler.py`: `volgende_ongelabelde()` (vaakst gelogde unieke zin eerst; een eenmaal gelabelde zin komt nooit terug, ook niet als hij nadien opnieuw gelogd wordt), `zet_label()` (alle identieke regels tegelijk, atomisch wegschrijven via tijdelijk bestand + `os.replace()`, kapotte regels blijven bewaard), `status()`, `toegestane_labels()` (uit de handgeschreven trainingsdata, vangt typfouten op). Bewust in `core/`: geen `init_module()`, en de dynamische scan kijkt daar niet.
- `microlearning.py`: `STRIKTE_TREFWOORDEN` + `_auto_label()`; `_log_uncertain()` schrijft `label_auto` bij een match; `_tel_gelabelde_twijfelzinnen()` telt ook `label_auto`.
- `sentiment_classifier.py`, `train_classifier.py`, `train_sentiment_classifier.py`: `label = label_kevin or label_auto`.
- `debug_commands.py`: `label status`, `label signaal [<label>|skip]`, `label sentiment [<label>|skip]`. Na elk label (behalve skip) meteen een hertraining-check.
- `help debug`: nieuw blok "Twijfelgevallen labelen".

**Eerlijke beperking:** voegt microlearning precies tijdens het herschrijven (milliseconden) een nieuwe regel toe, dan gaat die ene logregel verloren. Aanvaard. De ongeveer 600 bestaande regels krijgen geen automatisch label; dat gebeurt alleen bij nieuwe regels.

**Getest:** nieuw `test_twijfel_labeler.py`, 28 tests. Volledige suite: 1025 groen, 1 overgeslagen.

**Live bevestigd op battleserver (2 oktober 2026):** `label status` → signaal 408 unieke zinnen (593 regels), sentiment 22 (44), alles ongelabeld. Vaakst gelogde twijfelzin: "hey" (9x), door het model telkens als kilte gegokt → `neutraal`, 9 regels in één keer bijgewerkt. Na 10 labels startte de automatische hertraining vanzelf (`[MICROLEARNING] 10 nieuwe door Kevin gelabelde twijfelzinnen...`), de nieuwe versie haalde het ijkpunt en werd live geladen, zonder herstart.

**Labelrichtlijn, ontstaan tijdens het labelen:** signalen gaan over hoe Kevin op Nova reageert, want ze laten haar persoonlijkheid bewegen. Een vraag of commando is neutraal, tenzij er duidelijk een gevoel in zit. Een mening over iets anders ("koffie is oké maar niet top") is neutraal voor de signalen — dat hoort bij de sentiment-classifier en het voorkeurprofiel. Activiteitsaankondigingen ("ik ga coderen") zijn neutraal, zodat focus pas telt bij echte concentratie.

---

## 🐛 Bug #32 opgelost — Layer 1-lemmatizer vervangen door simplemma + beschermingsregels (3 oktober 2026)

**Aanleiding:** data-oogst van 1 oktober 2026. `get_trending()` toonde fragmenten zoals "morg" en commandowoorden zoals "teach" (bug #32, open sinds 16 augustus 2026).

**Oorzaak, geverifieerd in de broncode:** `lemmatize_nl()` haalde "-en" weg bij elk woord van meer dan 5 letters. Dat kan geen onderscheid maken tussen een meervoud ("honden" → hond, goed) en een woord dat gewoon op -en eindigt ("morgen" → "morg", "keuken" → "keuk", "kinderen" → "kinder"). De "-e"-regel deed hetzelfde ("liefde" → "liefd", "module" → "modul"). Commandowoorden en tussenwerpsels ontbraken in de stopwoordenlijst.

**Keuze van een andere lemmatizer (afgewogen met Kevin):**
- **simplemma** (gekozen): opzoekwoordenboek + regels, MIT, pure Python, offline. Geen ML-model: bij gebruik pure opzoeking.
- spaCy (Nederlands): ML (woordsoorttagging + getrainde lemmatizer), zwaarder. Hoort eerder bij Semantic Fase 11.
- Snowball-stemmer: symbolisch, maar geeft stammen in plaats van woorden ("morg") — precies het probleem.

**Eerst gemeten, dan gebouwd** (`scripts/vergelijk_lemmatizer.py`, wijzigt niets): huidige regels tegenover simplemma op 30 lastige woorden en op 336 echte woorden uit Kevins twijfel- en onherkende zinnen. Resultaat: 83 verschillen, ~60 duidelijk beter met simplemma (fragmenten weg, vervoegingen samen: gebeurd/gebeurde/gebeurt → gebeuren, meervouden juist), ~15 slechter, waarvan enkele gevaarlijk: **kat → kater, nova → novum, data → datum, fiets → fietsen**, beter → goed, opgebouwd → "op_bouwen", en inconsistent lopen → loop terwijl liep → lopen.

**Waarom "kat → kater" ernstig is, geverifieerd:** `learn_from()` roept `detect_sense()` aan met het gelemmatiseerde woord, en `response_engine.py` zoekt associaties op met de conceptnaam (regel 228 `detect_sense(entity, ...)`, regel 249 `find_related(zoeksleutel, ...)`). Een concept dat in Layer 1 onder een andere vorm staat, vindt Layer 4 niet meer terug, en de sense-disambiguatie (bug #10-fix) werkt er niet meer voor.

**Oplossing (`word_associations_learner.py`):** `lemmatize_nl()` werkt nu per woord in deze volgorde: (1) `IRREGULAR_VERBS`; (2) `BESCHERMDE_WOORDEN` ({nova, data, beter, slechter}) of een bestaand concept in `concepts.json` (nieuwe `_is_bekend_concept()`, via de al bestaande semantic-referentie) → ongewijzigd; (3) simplemma, kleine letters, "_" weg; (4) uitkomst nog eens door `IRREGULAR_VERBS` (lopen → loop → lopen). Oude regels verhuisd naar `_lemmatize_regels()`, enkel nog als stille terugval zonder simplemma. Optionele import (`_SIMPLEMMA_BESCHIKBAAR`), attribuut `gebruik_simplemma` voor tests, opstartmelding die zegt welke lemmatizer actief is. Stopwoorden uitgebreid met vraag-/functiewoorden (hoeveel, welk, eens, graag, alweer, meestal, vaak, zeker), groeten/tussenwerpsels (hey, hoi, hallo, oké, oke, okay, pff, hmm, nee, jawel) en commandowoorden (teach, example, wiki, onthoud, vergeet, weerleg, verwijder, definitief, help, debug).

**Bekende restfouten:** blunder → blunderen, katten blijft katten. Bestaande fragmenten in `word_associations.json` ("morg", "keuk") blijven als onschuldige restjes staan en verdwijnen vanzelf uit `get_trending()` (7-dagenvenster).

**Blijvend:** `simplemma==2.0.0` in `requirements.txt` + image-rebuild. **Les uit een misser (zelfde dag):** eerst stond er `simplemma>=1.2,<2`, gebaseerd op een verouderde PyPI-pagina die 1.2.0 als nieuwste toonde. De tijdelijke `pip install simplemma` in de draaiende container had echter 2.0.0 binnengehaald, en alle meting en tests gebeurden daarmee. De herbouwde image kreeg door het bereik 1.2.0, met merkbaar slechtere uitkomsten (liefde → "lieven", snelle → "snellen", lekker → "lek", huizen bleef "huizen"). Vier tests (2 in `test_fase1.py`, 2 in `test_lemmatizer_simplemma.py`) vingen dat meteen op. Daarom nu een **exacte versie** (`==`): de uitkomsten van de lemmatizer bepalen hoe Layer 1 leert, en een herbouw mag nooit stilletjes ander gedrag binnenhalen. Bij elke toekomstige upgrade van simplemma: eerst de tests draaien.

**Getest:** nieuw `test_lemmatizer_simplemma.py`, 24 tests. Geen enkele oudere Layer 1-test viel om. Volledige suite: 1049 groen, 1 overgeslagen.

**Live bevestigd op battleserver (3 oktober 2026):** eerste test zonder `/reboot` gaf nog "keuk"/"kinder" (oude code in het geheugen — vandaar de toegevoegde opstartmelding). Na `/reboot`: "morgen sta ik in de keuken want ik ga koken voor de kinderen" → `associaties morgen` = keuken, kind, staan, koken; "morgen" verschijnt als correct woord in `trending 1`.

**Bijvangst, niet opgelost:** een `[CLIENT_BRIDGE]`-print uit een andere thread viel midden in Nova's typewriter-antwoord. Vastgelegd als `nova_state.md` punt 32.

## ✨ Afwezigheid: Nova gebruikt het Windows-vergrendelscherm (3 oktober 2026)

**Aanleiding:** het vergrendelscherm werd al herkend als activiteit `afwezig` (`nova_client.py`'s `ACTIVITEIT_MAPPING`), maar niets deed er iets mee. Erger: tijdens een storingsgevoelige activiteit telde focus `waarschijnlijk_weg` zelfs +1 VOOR onderbreken, en `session_watcher.py` zag `afwezig_gedetecteerd` als een nieuwe activiteit (na 15 min: "mag ik storen?" tegen een lege stoel).

**Nieuw: `modules/context/afwezigheid.py`** (`AfwezigheidModule`, automatisch geladen). Luistert op `"*"` naar `activity_started:*_gedetecteerd`: `afwezig` → vertrokken, elk ander label → terug. Bewaart proactieve berichten tijdens afwezigheid (max 10, max 12 uur oud, zonder dubbels) en zegt bij terugkomst "Welkom terug! Je was X weg", met die berichten erbij (zonder berichten pas vanaf 5 min weg). Publiceert `afwezigheid:terug` met `duur_minuten` en `aantal_berichten`. Typt Kevin iets terwijl de laptop vergrendeld blijft (bv. via een andere weg), dan krijgt hij de bewaarde berichten meteen. Alle publish-aanroepen gebeuren buiten de lock (les uit de client_bridge-deadlock).

**Aanpassingen in bestaande bestanden:**
- `context_manager.py`: nieuwe `AFWEZIG_LABEL` en `_is_kevin_afwezig()` (label `afwezig` OF `afwezigheid.is_afwezig()`). Bij afwezigheid wordt `kevin_kan_zien = False` gezet VÓÓR `_bepaal_zichtbaarheid()`, zodat de bestaande stopregel in `_bepaal_interrupt()` het afhandelt (die methode zelf bleef ongewijzigd). Gevonden gat: de zichtbaarheidsregel zei nog 10 minuten "kan zien" na Kevins laatste bericht, ook als hij meteen daarna vergrendelde. Nieuw veld `is_afwezig` + "Afwezig: ..." in `get_context_summary()`.
- `session_watcher.py`: `afwezig_gedetecteerd` is geen nieuwe activiteit; geen storen-vraag tijdens afwezigheid (vlag niet gezet, dus de vraag kan na terugkomst nog komen); geen pauze-melding (check bij stap 3 van `check_pauze()`, want het wachtwoord intypen is ook input). Bij `afwezigheid:terug` vanaf 5 min (`PAUZE_RESET_NA_AFWEZIG_MINUTEN`): reset van `_sessie_start`, `_laatst_actief`, `laatste_melding_time` en `activiteit_start_tijd`.
- `main.py`: `on_chat_response()` laat `afwezigheid.onderschep_bericht(data, is_hoofdthread)` eerst beslissen. Enkel berichten uit een andere thread dan de hoofdthread (= proactief) kunnen bewaard worden. Bij een fout wordt het bericht gewoon getoond.
- `client_bridge.py`: `RemoteActivityDetector.detect_activity()` publiceert niets meer zonder (verse) data en laat `_vorig_label` ongemoeid. Anders gaf een laptop die na het vergrendelen in slaapstand gaat een nep-`unknown`, wat afwezigheid.py als "Kevin is terug" las.

**Eerst gemist:** de eerste versie van de zoek/vervang-blokken was geschreven tegen oudere versies van `context_manager.py`, `session_watcher.py` en `main.py`. Die waren intussen in een andere sessie aangepast (zichtbaarheid, nieuwe pauzetimer). Kevin stuurde zijn huidige bestanden vóór het aanpassen, waarna alles daartegen opnieuw gebouwd en getest werd.

**Getest:** nieuw `test_afwezigheid.py`, 52 tests (14 falen op de oude code). `test_remote_activity_detector_bugfix.py` aangepast (geen data = geen event). Volledige suite: 1101 groen, 1 overgeslagen.

**Live bevestigd op battleserver (3 oktober 2026):** twee keer ±5 min vergrendeld → gemeten "4.0 min", dus terecht geen welkom (grens 5 min). Daarna 9.7 min → "Hé, daar ben je weer! Je was 9 minuten weg." + `[SESSION_WATCHER] Pauze-teller gereset`. De meting is per minuut afgerond omdat `detect_activity()` maar elke 60 s loopt; typt Kevin binnen die minuut, dan merkt zijn bericht de wissel eerder op.

**Open, vastgelegd in `nova_state.md`:** punt 36 (sneller merken dat Kevin terug is) en punt 37 (dubbele begroeting "welkom terug" + "Hey Kevin").

---

## 🐛 Bug #47 opgelost — rode "flush error"-regels bij stoppen van de container (5 oktober 2026)

**Symptoom:** na een stroomuitval/afsluiten van battleserver toonde de containerlog 5x `Memory SQLite flush error: 'NoneType' object has no attribute 'executemany'`, direct na `Memory: netjes afgesloten.`. Nooit bij `/reboot`.

**Oorzaak:** Docker stopt een container met SIGTERM. `memory.py`'s `_on_signal()` sloot daarop de databank (`self.conn = None`), maar stopte het programma niet: een eigen SIGTERM-handler vervangt het standaardgedrag "programma beëindigen". Nova draaide dus ~10 s verder met een gesloten databank, tot Docker haar hard afschoot (SIGKILL). Bij `/reboot` sluit de databank pas helemaal op het einde (atexit), vandaar daar geen fout. Geen dataverlies: elk event staat ook in `interactions.jsonl`.

**Fix (`core/memory.py`):** `_on_signal()` roept na `_on_shutdown()` nu `sys.exit(0)` aan; `_on_shutdown()` is idempotent via `self._afgesloten` (signal + atexit lopen zo maar één keer echt); `_flush_buffer()` slaat stil over als `self.conn is None`.

**Vervolg, dezelfde dag — alle modules netjes afsluiten bij een stop van buitenaf (`main.py`):** nieuwe `sluit_modules_netjes_af(loaded_modules)` roept automatisch `shutdown()` aan op ELKE geladen module die er een heeft (ook toekomstige, zonder aanpassing; zelfde aanpak als `reboot_manager.py`), elk in een eigen try/except, en `memory._on_shutdown()` als allerlaatste. Nieuwe `installeer_stopsignaal(loader)`, aangeroepen in `main()` direct NA `discover_and_load()`, registreert daarvoor een eigen SIGTERM-afhandeling, die die van `memory.py` vervangt (de laatste registratie wint). `exit` bewust ongewijzigd.

**Bug #47b — gevonden tijdens het testen van het vervolg: zeldzame harde crash bij afsluiten.** Bij 25 herhaalde testruns faalden de procestests af en toe met exitcode -11 (segmentatiefout). `memory._on_shutdown()` sloot de databank ZONDER `self.lock`, terwijl elke andere databankfunctie dat slot wel neemt. Was de achtergrondthread op dat moment nog aan het wegschrijven, dan crashte SQLite. Bestond al langer (ook bij `exit`/`/reboot`), maar was afhankelijk van de timing en dus zelden zichtbaar. Fix: `_on_shutdown()` neemt nu het slot (met tijdslimiet `LOCK_TIMEOUT_AFSLUITEN = 3` s, zodat Nova nooit blijft hangen). Gemeten: zonder slot 22 van de 60 runs gecrasht, met slot 0 van de 60.

**Getest:** `test_memory_sigterm.py` (8 tests) + `test_main_stopsignaal.py` (8 tests, waarvan één echte procestest: apart proces met de echte `main.py` en `memory.py`, op `input()` wachtend terwijl een achtergrondthread events stuurt, krijgt een echte SIGTERM; een nep-module moet een bestand wegschrijven bij `shutdown()`, en memory moet precies één keer "netjes afgesloten" melden). Volledige suite 1117 groen, 1 overgeslagen, 5x na elkaar.

**Live bevestigd op battleserver (5 oktober 2026):** Stop/Start van de `nova-ai`-container in Unraid → `[Afsluiten] Stopsignaal ontvangen...` → `[PATTERN_MATCHER] Netjes afgesloten, laatste stand opgeslagen.` → `Memory: netjes afgesloten.`, geen flush-fouten, container stopt meteen. Let op bij het testen: het afsluiten gebeurt door het proces dat al draaide, dus een wijziging hierin is pas zichtbaar bij de tweede Stop/Start.

---

## 🐛 Drie intent_router-gaten uit de concepts.json-livetests + antwoordvorm (9-10 oktober 2026)

**Aanleiding:** livetests van concepts.json reeks 3 (nova_state.md punt 30(g)). "is wandelen een activiteit" viel in de fallback, en "waarop lijkt tijd" gaf het uur in plaats van verwante concepten.

**Oorzaken, geverifieerd in `intent_router.py`:**
1. `detect_relation_check()` kende enkel "is een X een Y" en "X is een Y". Werkwoorden en stofnamen zonder lidwoord ("is wandelen een ...") vielen erbuiten.
2. `detect_time()` staat in `_build_intent_tabel_deel1()`, dus in `route()` vóór `detect_definition()` (stap 8, waar "waarop lijkt" zit). De losse-woordcheck reageerde op elk voorkomen van "tijd"/"klok". Daardoor gaven ook "wat is tijd", "wat is een klok" en "wat betekent tijd" het uur.
3. Bij de eerste fix bleek het antwoordsjabloon altijd "een" vóór de source te plakken: "Ja, een wandelen is een activiteit".

**Fixes:**
- `intent_router.py`: patroon 1b "is X een Y" tussen de twee bestaande patronen. X wordt getoetst aan `_GEEN_RELATIE_ONDERWERP` (gedeelde `STOPWOORDEN` uit `core/nl_stopwoorden.py`, defensief geïmporteerd, plus een lokale aanvulling met o.a. het/er/dit/dat/hij/nova), zodat "is het een goed idee" of "is nova een ai" niet als kennisvraag tellen. Het patroon geeft `"lidwoord": False` mee; de oude patronen geven geen veld.
- `intent_router.py`: `_SEMANTISCHE_VRAAG_PREFIXEN` (waarop lijkt/wat is/wat betekent/synoniemen van/wiki/...). `detect_time()` slaat bij zo'n zinsbegin enkel de losse-woordcheck over. De vaste tijdzinnen ("wat is de tijd", "hoe laat is het") worden eerder gecontroleerd en blijven altijd werken.
- `chat.py`'s `on_relation_check()` leest `lidwoord` (standaard True = oud gedrag) en geeft het door. `SemanticConceptsModule.explain_is_a()` en `ReasoningEngine.explain_is_a()` kregen `lidwoord=True`; zonder lidwoord valt "een" weg in het directe antwoord, het keten-antwoord en het "maar ik weet wel dat ..."-sjabloon. Puur de vraagvorm spiegelen, geen woordsoort-gok.

**Bewuste grenzen:** "heeft tijd iets te maken met X" en "is tijd een Y" gaan nog naar time_query ("is"/"heeft" niet in de prefixlijst, om "is het al tijd om te gaan" niet te breken). part_of ongewijzigd: alle part_of-patronen vereisen "een".

**Getest:** `test_intent_router_tijd_en_relatie.py`, 38 tests (29 op 9 oktober, 9 op 10 oktober), tegen de echte `IntentRouter`, `ReasoningEngine` en `ChatModule` (klassen dynamisch opgezocht, `__init__` overgeslagen waar die bestanden leest). Volledige suite: 1178 groen, 1 overgeslagen.

**Live bevestigd op battleserver (9-10 oktober 2026):** "waarop lijkt tijd" → moment, leeftijd; "hoe laat is het" → het uur; "wat is een klok" → definitieroute; "is wandelen een activiteit" → "Ja, wandelen is een activiteit"; "is een kind een mens" → ongewijzigd "Ja, een kind is een mens"; "is wandelen een dier" → "...maar ik weet wel dat wandelen een activiteit is".

**Bijvangst, niet opgelost:** "wat is een klok" vindt op Wikipedia geen bruikbare definitie (doorverwijspagina). Kandidaat voor een volgende handmatige concepts.json-reeks.

### Vervolg: ja/nee-kennisvragen niet meer als tijdsvraag (10 oktober 2026)

**Aanleiding:** livetest van concepts.json reeks 4. "is een klok een apparaat" gaf het uur. Zelfde volgordeprobleem als "waarop lijkt tijd": `detect_time()` (intent-tabel deel 1) ving het losse woord "klok" op vóór `detect_relation_check()` (deel 2) aan bod kwam. De prefixcheck van 9 oktober dekte enkel "wat is"/"waarop lijkt"-vragen; zinnen die met "is"/"heeft" beginnen waren bewust uitgesloten, om "is het al tijd om te gaan" niet te breken.

**Fix (`core/intent_router.py`):** nieuwe `_lijkt_relatievraag(t)` met drie vooraf gecompileerde regexen: "is een X een Y" / "is een X onderdeel van Y"; "is X een Y"; "is/heeft (een) X (iets) te maken met / gerelateerd aan Y". Voor de laatste twee wordt X getoetst aan het bestaande `_GEEN_RELATIE_ONDERWERP`, zodat "is het een goede tijd" en "heeft het iets te maken met tijd" tijdvragen blijven. `detect_time()` geeft False bij zo'n zinsvorm, vóór de losse-woordcheck. Puur een zinsvorm herkennen, geen ML. Hiermee is de bewuste grens van 9 oktober ("is tijd een Y", "heeft tijd iets te maken met X") opgelost.

**Getest:** `test_intent_router_tijd_relatievraag.py`, 22 tests. Volledige suite: 1200 groen, 1 overgeslagen.

**Live bevestigd op battleserver (10 oktober 2026):** "is een klok een apparaat" → "Ja, een klok is een apparaat"; "is tijd een begrip" → relation_check ("Ik kan niet bewijzen ..."); "hoe laat is he" en "is het al tijd om te gaan" → het uur.

---

## ✨ Nova Avatar — eerste versie van Nova's 3D-gezicht (8-10 oktober 2026)

**Aanleiding:** Kevin wilde dat Nova een gezicht krijgt (Gideon-achtig), dat later op laptop, gsm en tv kan verschijnen. Voorwaarden: professioneel ogend, gratis, lokaal, en het gedrag symbolisch gestuurd.

**Zoektocht naar een model (wat afviel en waarom):**
- VRoid: te anime-achtig (Kevins keuze).
- Grok Build, versie 1 ("Liora"): één 2D-foto die vervormd wordt via MediaPipe-gezichtspunten — Kevin vond het vervormen lelijk.
- Grok Build, versie 2: degelijke three.js-motor met blendshapes, maar met het mannelijke `facecap.glb`-testhoofd. Versie 3 plakte Kevins foto op dat testhoofd: van voren oké, van opzij onbruikbaar (vlak gezicht, haar als schil).
- Meshy / Hi3D: mooie modellen, maar zonder blendshapes of skelet; Hi3D-buste had ~2 miljoen vlakken (te zwaar). Gratis plannen publiceren onder CC BY 4.0.
- Hunyuan3D: licentie sluit de EU, het VK en Zuid-Korea uit.
- **Gekozen: Avaturn** — echte 3D (ook van opzij), 52 ARKit-blendshapes, 15 Oculus-visemes, tanden en tong, skelet, ~34.000 driehoeken. Nadeel: de gelijkenis met de oorspronkelijke AI-foto is beperkt (Avaturn valt terug op eigen basisvormen). Kevin koos `nova_3.glb` (blond haar).

**Hoofd losgemaakt (10 oktober 2026):** met gltf-transform het lichaam, de jurk, de schoenen en de T-pose-animatie verwijderd; hoofd, ogen, wimpers, tanden, tong en haar behouden, blendshapes en skelet intact. Texturen verkleind tot max. 2048 px. Resultaat `nova_hoofd.glb`: ~23.000 driehoeken, 12,7 MB (het meeste daarvan zijn de blendshape-gegevens).

**Motor gebouwd (`nova_avatar/`, 10 oktober 2026):** eigen, zelfstandige versie (geen Grok-ballast: geen inloggen, database of Vercel). Bestanden: `start_avatar.py`, `nova_avatar.js`, `expressies.json`, `config.js`, `index.html`, `test_zender.py`, `LEESMIJ.md`, three.js 0.169 lokaal meegeleverd (MIT). Ideeën van Grok's motor overgenomen (blendshape-mix per uitdrukking, letter→mondvorm), maar mondbewegingen nu via de echte visemes van het model, en alle tabellen in `expressies.json` (data i.p.v. code).

**Details die ertoe doen:**
- Elke blendshape staat op meerdere onderdelen (hoofd, wimpers, ogen, tanden, tong). De motor zoekt ze allemaal op naam op en zet ze samen, anders knippert bv. enkel de huid en niet de wimpers.
- Lagen per beeld: uitdrukking (vloeiend) + knipperen + blik + mondvorm, opgeteld en begrensd tot 0-1. Hoofdhouding: uitdrukking + ademen + wiegen + blik volgen, verdeeld over nek (35%) en hoofd (65%).
- `start_avatar.py` zet de MIME-types zelf vast: Windows kent `.js` soms als `text/plain` via het register, en dan weigert de browser het script. Eigen browserprofiel + `--autoplay-policy=no-user-gesture-required`, zodat de stem mag spreken zonder klik; lukt dat toch niet, dan verschijnt "Klik hier om Nova's stem aan te zetten".
- Hologramstijl via een kleine shaderaanpassing op de bestaande materialen (randgloed + scanlijnen), live wisselbaar.
- Zachte vervaging onderaan verbergt de ruwe halsrand.

**Getest:** headless in Chromium (alle 9 uitdrukkingen, 4 momenten tijdens het spreken, hologramstijl, testpaneel) en de WebSocket in beide richtingen tegen `test_zender.py` (`avatar_hallo` en `spreek_klaar` komen aan). Bijgestuurd na de eerste test: belichting (te donker/oranje), camera-afstand (halsrand zichtbaar), sterkere glimlach (`mouthSmile` toegevoegd), kijkrichting die na een `kijk`-opdracht niet terugkeerde naar het midden.

**Live bevestigd op Kevins laptop (10 oktober 2026):** model laadt, hologramstijl werkt (Kevins favoriet), Nova spreekt met kloppende lipbewegingen.

**Gevonden, nog open:** de enige lokale Nederlandse Windows-stem is mannelijk; de mond begon te bewegen vóór het geluid (Windows-opstarttijd — fix aangereikt: tijdlijn start pas bij `onstart`, nog te bevestigen). Vervolg: zie `nova_state.md`, punten 40 (`avatar_bridge`) en 42 (verbeteringen).

## ✅ Intent-trainingsdata + char_wb-vectorizer + greeting-lijst (11 oktober 2026)

Punt 30 (b) en (e). "hey nova" scoorde 0.27, "goeiedag"/"hoeveel is het nu" vielen in fallback of weather.

- `training_data.json`: +27 voorbeelden (greeting/time/preference). Drie greeting-voorbeelden ("hoe is het met jou", "hoe gaat het met je", "hoe gaat het ermee") bleken nutteloos: `detect_identity_question()` vangt ze eerst af; daarom daar aangevuld ("hoe is het met jou", "hoe is het ermee", "hoe gaat het ermee") en de regels uit de trainingsdata gehaald.
- `intent_classifier.py`: `TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4))`. Typfouten delen nu letterdeeltjes met de goede vorm.
- `intent_classifier.py`, `_haal_layer0_voorbeelden_op()`: enkel labels die al in de basisset staan. Daarvoor kreeg de classifier door per-woord-topics ("definitie_tijd", `open_app_<naam>`, `uitleg_<naam>`) een twaalfde klasse.
- `intent_router.py`: `_GROETEN` (gesloten lijst, hoofdletterongevoelig, "... nova" erachter toegestaan, incl. "hay").
- `tests/test_intent_classifier.py`: 24 testvoorbeelden (6 per categorie), want de nieuwe vectorizer maakte `math_variant_1` en `time_variant_2` wankel.

Live: hey nova/goeiedag/hey → groet zonder vraag; hoeveel is het nu → time 0.54; hyey → groet-vraag 0.3751; ik vind koffie ... → neutraal_gemengd. Suite: 1200 groen, 1 overgeslagen.

Open: "ik ben moe"/"ik voel me gestrest" en bedankjes hebben geen eigen label; aparte beslissing (feeling/thanks, handler of enkel classificatie). Test "hay" live na herstart.

## ✅ Bedankjes: detect_thanks() (11 oktober 2026)

Vervolg op punt 30 (b). Bedankjes ("dankje", "ok bedankt") hadden geen eigen afhandeling: de classifier kon ze naar een verkeerd label sturen, en de fallback-reflectie ving ze enkel op als fallback.

- `intent_router.py`: `detect_thanks()` + `_is_bedankje()` (gesloten lijst, max 6 woorden, aanloopwoorden als "ok"/"top" overgeslagen, zinnen met niet/geen/maar/nooit/helaas/alleen geblokkeerd). Antwoord via `variant_kiezer.kies_variant()` (sjabloon_naam "thanks"), zodat Response Variant Learning meeleert. Intent-tabel: `("thanks", ...)` direct na greeting.
- Besluit na overleg: geen `feeling`/`thanks`-label in de intent classifier. Gevoelszinnen horen bij de emotional statement classifier (nova_state.md punt 26); de sentiment_classifier beoordeelt enkel de toon, niet welke module antwoordt.
- `fallback_reflectie.py` ongewijzigd, blijft vangnet voor bedankjes buiten de lijst.
- Test: `test_intent_router_thanks.py` (26). Suite: 1226 groen, 1 overgeslagen. Live: "dankje" → "Met plezier!".

## ✅ Detector-restgaten punt 30 (c) (11 oktober 2026)

Vijf zinnen uit unmatched_intents.jsonl die geen detector haalden. Alles in intent_router.py: detect_calendar/detect_vakantie ("hoelang nog tot"), detect_on_this_day ("wat gebeurde er"), detect_definition (overview-prefix "wat weet je van", persoonlijke woorden mij/me/kevin/jezelf/jou/ons uitgesloten, "wat hoort bij" bij related_to). "zijn er nog betekenissen van X" bleek al werkend. Test: test_intent_router_restgaten.py (18). Suite: 1244 groen, 1 overgeslagen. Live bevestigd, alle zes zinnen correct.

## ✅ Punt 30 — afgeronde onderdelen, verhuisd uit nova_state.md (11 oktober 2026)

(a) Auto-learn filter (5 oktober 2026): `_auto_learn_from_sentence()` in `modules/chat/response_pipeline.py`. Tokeniseren met `re.findall(r"[a-zà-ÿ]+")`; minstens 3 letters; niet in gedeelde `STOPWOORDEN` (`core/nl_stopwoorden.py`) of `AUTO_LEARN_EXTRA_STOPWOORDEN`; `simplemma.is_known()` houdt typfouten buiten; vervoegde vorm op -e tegenhouden (grondvorm enkel om te BEOORDELEN, nooit om op te slaan: vergiet blijft vergiet); `detect_pos()` moet "noun" zeggen. Tests: `test_auto_learn_filter.py` (14), `test_auto_learn_vervoegd.py` (3). Bekende grenzen: dubbelzinnige woorden ("ronde") mogen door; werkwoordsvormen die detect_pos() niet kent en niet op -e eindigen kunnen nog doorglippen.

(d) concepts.json handmatig opgeruimd (7 oktober 2026): door Kevin per woord beslist. Weg: functiewoorden, groeten, typfouten, commando's, werkwoordsvormen, testconcepten, `werk#3`, `iets`/`hoeveel`/`ergens`/`laten`. Behouden: echte naamwoorden en door Kevin gedefinieerde woorden. Les: Nova moet uit staan (`docker stop`) of meteen herstarten na een handmatige bewerking, anders schrijft ze haar oude geheugenkopie terug.

(f) Herkenningsreactie "Je werkt aan mijn eigen broncode" (7 oktober 2026): geen fallback-bug maar de proactieve reactie van `session_watcher.py`, 38 keer in enkele dagen getriggerd doordat "eenmalig" enkel `actieve_activiteit != naam` was. Fix: max 1x per dag (bewaard in `data/session_watcher_state.json`), en niet binnen `HERKENNING_STIL_NA_BERICHT_SECONDEN` (90 s) na een bericht. Tests: `test_session_watcher_herkenning.py` (6); autouse-fixture in root `conftest.py` leidt `HERKENNING_STATE_BESTAND` naar `tmp_path`.

(g) concepts.json uitbreiding reeks 1-4 (9-10 oktober 2026): 29 `unknown`-concepten met de hand ingevuld via `sense_upgrade`; meerduidig gemaakt: fluit, bos, zin, klok, morgen, potje; verwijderd: nova, hoort; `betekenissen` vervangen door `betekenis`. Geen `unknown`-concepten meer. Validatie op battleserver enkel in de container (`docker exec nova-ai python -m json.tool ...`), de host heeft geen python3.

(h) Geen lege ketens meer in concepts.json (10 oktober 2026): 240 concepten; toegevoegd muziekinstrument, snaarinstrument, sport, plaats; vier foute extractie-relaties weerlegd (narwal→arctische, schaken→aanduiding, fotosynthese→vorm, fysica#2), twee vervangen (narwal→zoogdier, schaken→bordspel). Controlecommando na elke nieuwe reeks (verwacht `[]`):
docker exec nova-ai python -c "import json;d=json.load(open('/app/data/concepts.json'));print(sorted({r['target'] for c in d.values() for s in c['senses'] if s.get('status')!='rejected' for r in s['relations'] if r.get('status')!='rejected' and r['target'] not in d}))"
Bekend gat: Wikipedia/auto-extract pakt soms een bijvoeglijk naamwoord (arctische, wetenschappelijk) of vaag woord (aanduiding, vorm) als is_a-doel.

---

## ✅ Semantic Fase 9.1 — Temporal Semantics: ontstaansjaar (11 oktober 2026)

Eerste onderdeel van Fase 9, gebouwd na een ontwerpgesprek: eerst pytest groen (31 nieuwe tests, totaal 1368), daarna live bevestigd. Werking en ontwerp: zie `nova_state.md`, modules-tabel (`temporal_semantics.py`).

**Ontwerpkeuzes:**
- Het jaar zit als veld `ontstaan` OP de sense (zelfde principe als Fase 8: bestaande structuur hergebruiken, geen aparte opslag), zodat tombstone, trust-state en audit blijven werken.
- Uit de oorspronkelijke roadmap is `predict_future_concepts()` geschrapt (voorspellen is niet symbolisch) en `get_current_trends()` vervalt voorlopig.
- Alleen hele jaartallen; onderwerp max. 3 woorden; stopwoord als onderwerp wordt geweigerd; toekomstjaren en jaar 0 worden niet opgeslagen.
- Routing: eigen stap 2G in `route()`, direct na 2F. Zonder die voorrang vangen `detect_holiday`/`detect_calendar` de vragen op en `_detect_relation()` (stap 9) de leerzinnen.

**Bouwverslag:**
- `semantic.py`: `SenseEngine.set_ontstaan()`/`get_ontstaan()` + doorverwijzingen in `SemanticConceptsModule`. Audit-event `ontstaan_set` met oude en nieuwe waarde.
- `intent_router.py`: `detect_temporal()` + stap 2G.
- Nieuwe module `modules/knowledge/temporal_semantics.py` (auto-discovery, antwoordt via `layer4_response`).
- `tests/test_temporal_ontstaan.py`: 31 tests.

**Live bevestigd (battleserver):** python 1991 leren en terugvragen in alle vier de vraagvormen ("35 jaar"), internet 1983, machine learning 1959, aanpassen 1991→1990→1991 met melding van de oude waarde, onbekend woord met leeruitleg, "wanneer is kerst" / "hoeveel dagen tot kerst" / "wanneer is de paasvakantie" ongewijzigd, "ik bestaat sinds 1991" en "python bestaat sinds 3000" niet opgeslagen, jaar bleef bewaard na `/reboot`. `concepts.json` bevat het veld en het audit-log.

**Nog open (na 9.1):** label voor topic `ontstaan` in `emergence_engine.py`; Fase 9.2 en 9.3. → 9.2 is hieronder afgerond.

---

## ✅ Semantic Fase 9.2 — Temporal Semantics: periodes en tijdlijn (11 oktober 2026)

Tweede onderdeel van Fase 9: eerst pytest groen (49 nieuwe tests, totaal 1417), daarna live bevestigd. Werking: zie `nova_state.md`, modules-tabel (`temporal_semantics.py`).

**Ontwerpkeuzes (Kevin liet de keuze aan Claude, beide volgens de aanbeveling):**
- Overlap met een bestaande periode wordt GEWEIGERD i.p.v. overschreven: zo ontstaan er nooit tegenstrijdige tijdlijnen. Daarom bestaan er twee uitwegen: een open periode afsluiten door dezelfde periode mét eindjaar te leren, en "wis de periodes van X".
- Label is vrije tekst (max. 3 woorden), geen vaste woordenlijst: Nova begrijpt het label niet, ze onthoudt het.
- Periodes staan op dezelfde sense als het ontstaansjaar (zelfde principe als 9.1); een periode vóór het ontstaansjaar wordt geweigerd.
- Alleen hele jaartallen, geen voorspellingen.

**Bijvangst:** het werkwoord "vergeet" was geen optie voor het wis-commando: `vergeet <woord>` is het bestaande geheugencommando in `intent_router.py` en zou "de periodes van python" als zoekwoord hebben opgevat. Dit werd ontdekt door de testsuite (eerste versie van `test_route_wissen`). Nu "wis"/"verwijder".

**Bouwverslag:** `semantic.py` (`add_periode`, `get_periodes`, `get_periode_in`, `clear_periodes`, `_tijd_sense`), `intent_router.py` (`detect_temporal_periode()`, aangeroepen vanuit `detect_temporal()`), `temporal_semantics.py` uitgebreid met 4 handlers, `tests/test_temporal_periodes.py`.

**Live bevestigd (battleserver):** leren van 3 periodes (gesloten, tussen/en, open "sinds"), tijdlijn met 4 regels in de juiste volgorde, "wat was python in 2003" en "…in 1980" (bestond nog niet), conflict geweigerd met uitleg, open periode afgesloten, "wis de periodes van python" ("Gewist: 3 periodes", ontstaansjaar blijft), tijdlijn na wissen en na `/reboot`. Regressie: kerst, weer, "wat is python", dagen-tot en tijd ongewijzigd.

**Layer 7 (11 oktober 2026):** labels `ontstaan` ("wanneer dingen ontstonden") en `tijdlijn` ("tijdlijnen van dingen") toegevoegd aan `_topic_naam_labels` in `modules/experimental/emergence_engine.py` (+3 tests in `test_emergence_temporal_labels.py`, totaal 1420).

**Nog open:** Fase 9.3. → afgerond, zie hieronder.

---

## ✅ Semantic Fase 9.3 — Temporal Semantics: omgekeerde vragen (11 oktober 2026)

Derde en laatste onderdeel van Fase 9: eerst pytest groen (24 nieuwe tests, totaal 1444), daarna live bevestigd. Werking: zie `nova_state.md`, modules-tabel (`temporal_semantics.py`).

**Ontwerpkeuzes:**
- Vragen over alle woorden met een ontstaansjaar, niet per woord: "wat bestond er in 1960", "wat ontstond er in/tussen/voor/na …".
- Eerlijkheid boven volledigheid: elk antwoord zegt "voor zover ik weet", en een leeg antwoord noemt hoeveel jaartallen Nova kent, zodat "ik ken niets" nooit klinkt als "er bestond niets".
- "Wat bestond er in X" = alle woorden met ontstaansjaar ≤ X. Nova kent geen einde van bestaan, dus verdwenen dingen blijven in de lijst staan (bekende, bewuste beperking).
- Niet gebouwd: "wat was <label> in <jaar>" (botst met 9.2 "wat was python in 2003").

**Data voor de live-test (door Kevin ingevoerd, uit Claudes geheugen, niet bronverwijzend gecontroleerd):** vliegtuig 1903, kunstmatige intelligentie 1956, symbolische AI 1956, neuraal netwerk 1943, relativiteitstheorie 1905, voetbal 1863, wifi 1997, piano 1700, fiets 1817, trein 1804, kerst 336 (plus python 1991, machine learning 1959, internet 1983). Dit zijn oefenwaarden; de "middel"-jaartallen zijn omstreden of afhankelijk van definitie.

**Live bevestigd (battleserver):** "wat bestond er in 1960" (11 woorden, gesorteerd), "in 1991", "tussen 1900 en 1950" (3 woorden), "voor 1900" (5), "na 1990" (python, wifi), "in 1800" (eerlijke lege uitkomst met "14 woorden"). Regressie: "wanneer ontstond python", "tijdlijn van python", weer en "wanneer is kerst" ongewijzigd.

**Fase 9 is hiermee af.** Uit de oorspronkelijke roadmap bewust geschrapt: `predict_future_concepts()` en `get_current_trends()` (voorspellen is niet symbolisch). Open voor later: einde van bestaan modelleren (verdwenen woorden), jaartallen vóór het jaar 1.

---

## ✅ Semantic Fase 10.1 — Uncertainty Tracking: "hoe zeker ben je dat…" + bevestigingsvraag (13 oktober 2026)

Eerste onderdeel van Fase 10: eerst pytest groen (9 nieuwe tests, totaal 1453 waarvan 1 skipped), daarna live bevestigd. Werking: zie `nova_state.md`, modules-tabel (`uncertainty.py`). Puur symbolisch: Nova leest alleen `status`, `source` en `confidence` die al bij de relatie staan.

**Ontwerpkeuzes:**
- Een niet-bevestigde relatie wordt NOOIT "zeker" genoemd, ook niet bij confidence 0.9 (auto_extract): het hoogste woord is dan "waarschijnlijk". Drempels: ≥ 0.9 én `confirmed` = "zeker", ≥ 0.5 = "waarschijnlijk", daaronder "twijfelachtig".
- Confidence is een vertrouwenslabel (komt van regels of van Kevin), geen gemeten kans. Nova zegt dit ook zo.
- Bij een onbevestigde relatie noemt Nova de bron (Wikipedia / automatische afleiding / automatische gok) en vraagt "Wil je dit bevestigen? Typ 'ja'…". "ja" zet de relatie op `confirmed`, confidence 1.0, bron `user`; de oude bron blijft bewaard in `oorspronkelijke_bron`. "nee" laat alles staan en noemt `weerleg: <woord> <type> <target>`.
- Hergebruik van het bestaande pending-question-mechanisme (`vraag_type` `bevestig_relatie`, verval 90 s). De payload van `pending_question:answered` bevat geen context, dus de module houdt zelf `_pending` bij (zelfde patroon als `_on_uitleg_oplossen_answered`).
- Ketens (bv. puppy → hond → dier) worden herkend, maar de zekerheid van de keten rekent Nova bewust nog niet uit (komt in 10.3).

**Bouwverslag:** `semantic.py` (`RelationEngine.confirm_relation()` + doorgeefmethode in `SemanticConceptsModule`, audit-event `relation_confirmed`), `intent_router.py` (`_ZEKERHEID_PATRONEN` + `detect_uncertainty()`, aangeroepen in stap 2H van `route()` direct na 2G), nieuw `modules/knowledge/uncertainty.py`, `tests/test_uncertainty.py`.

**Live bevestigd (battleserver):** "hoe zeker ben je dat een hond een dier is" (al `confirmed` → "zeker"); "een fiets een voertuig is" (Wikipedia 0.8 → "waarschijnlijk" + vraag → "ja" → "Bevestigd" → daarna "zeker (1.00)"); "een hond een wolf is" (Wikipedia 0.8 → "nee" → blijft staan, `weerleg`-hint).

**Bijvangst:** een foutief afgebroken zoek/vervang-blok gaf bij reboot een `SyntaxError` in `uncertainty.py` (regel 120) en liet de loader crashen. Hersteld door de volledige regel te plakken. Les: bij zoek/vervang altijd hele regels geven, en `pytest tests/test_uncertainty.py` draaien vóór de reboot.

**Nog open (na 10.1):**
- ~~Label voor topic `zekerheid`~~ → gedaan (13 oktober 2026): `"zekerheid": "hoe zeker dingen zijn"` toegevoegd aan `_topic_naam_labels` in `modules/experimental/emergence_engine.py` (+2 tests in `test_emergence_uncertainty_labels.py`, totaal 1455).
- ~~Meervoud en lidwoorden~~ → gedaan (13 oktober 2026): meervoud via de bestaande `_normalize_plural_if_noun` (eerst letterlijk, dan enkelvoud); `part_of`/`causes` met aanhalingstekens i.p.v. de/het, omdat Nova geen lidwoordenlijst heeft (+4 tests, totaal 1459).
- ~~Alleen directe relaties / ketenzekerheid~~ → gedaan in 10.3 (zekerheid van een keten = zwakste schakel).
---

## ✅ Semantic Fase 10.2 — Uncertainty Tracking: onzekerheidslijst, uitleg en keuzes (13 oktober 2026)

Tweede onderdeel van Fase 10: eerst pytest groen (34 nieuwe tests in `test_uncertainty_lijst.py`, totaal 1493 waarvan 1 skipped), daarna live bevestigd. Werking: zie `nova_state.md`, modules-tabel (`uncertainty.py`). Puur symbolisch (filteren, sorteren, tellen).

**Ontwerpkeuzes:**
- Alleen wat echt in `concepts.json` staat: geen `evidence_count` of `value`-velden uit de oorspronkelijke roadmap, want die bewaart Nova niet (verzinnen zou oneerlijk zijn).
- Lijst = onbevestigde, niet-afgewezen relaties van de types `is_a`, `part_of` en `causes` (geen `related_to`), onzekerste eerst, maximaal 10 regels.
- Nummers verschuiven niet na bevestigen/afwijzen en blijven 10 minuten geldig (geheugen, niet bewaard bij reboot).
- Commando's `bevestig N` en `wijs af N` (niet `weerleg N`: dat botst met `handle_weerleg`, dat alles met "weerleg" opvangt).
- "Waarom"-uitleg noemt bron en vertrouwen en zegt dat het getal een label is en geen gemeten kans.

**Bouwverslag:** `intent_router.py` (`detect_uncertainty_lijst()`, `detect_uncertainty_keuze()`, `_ZEKER_PREFIX` uitgebreid met "waarom ben je …", event `intent_uncertainty_why`), `uncertainty.py` uitgebreid (`on_why`, `on_lijst`, `on_keuze`).

**Nog open (na 10.2):** ~~Fase 10.3~~ → gedaan (zie hieronder); lijst blijft alleen in geheugen.

---

## ✅ Semantic Fase 10.3 — Uncertainty Tracking: zekerheid van een keten (13 oktober 2026)

Derde en laatste onderdeel van Fase 10: eerst pytest groen (18 nieuwe tests in `test_uncertainty_keten.py`, totaal 1511 waarvan 1 skipped), daarna live bevestigd. Werking: zie `nova_state.md`, modules-tabel (`uncertainty.py`). Puur symbolisch (zoeken + min-regel). Geen wijzigingen in `semantic.py` of `intent_router.py`.

**Ontwerpkeuzes (Kevin koos "zwakste schakel"):**
- Een keten is zo zeker als zijn zwakste schakel (laagste confidence). Bewust NIET vermenigvuldigen: confidence is een vertrouwenslabel, geen kans, en vermenigvuldigen suggereert precisie die Nova niet kan onderbouwen.
- "Zeker" alleen als alle schakels `confirmed` zijn én de laagste confidence ≥ 0.9; anders "waarschijnlijk" of "twijfelachtig".
- Nova zoekt zelf de ZEKERSTE keten (bij gelijkspel de kortste), want `is_a_chained` e.d. geven de eerst gevonden keten. Eigen zoekactie in `uncertainty.py`, diepte volgt `ReasoningEngine.MAX_DEPTH`, cirkels veilig, afgewezen relaties genegeerd.
- Een direct door Kevin afgewezen relatie gaat voor elke keten ("Dat heb jij afgewezen").
- Nova biedt aan precies de zwakste onbevestigde schakel te bevestigen (zelfde `bevestig_relatie`-vraag); na "ja" volgt een update van de keten en de volgende zwakste schakel.

**Live bevestigd (battleserver):** "hoe zeker ben je dat een appel een vrucht is" → keten appel -> pitvrucht -> vrucht, "waarschijnlijk" (0.80), zwakste schakel `appel is een pitvrucht` (Wikipedia); "ja" → "Bevestigd", zekerheid van de keten 0.90, volgende zwakste schakel `pitvrucht is een vrucht`.

**Nog open (Fase 10 is hiermee af):** de lijst van 10.2 blijft alleen in geheugen; Wikipedia-extractiekwaliteit (bv. `internet is een wereldwijd`, bijvoeglijke naamwoorden als doel); een keten met gemengde relatietypes wordt niet gezocht.

---

## ✅ Help: eigen overzicht voor Semantic — `help semantic` (13 oktober 2026)

Aanleiding: de algemene `help` werd te lang door alle kennis-/redeneer-/weerleg-commando's en de nieuwe Fase 8-10-commando's. Nieuw: `modules/help/topics/semantic.py` met zes blokken (leren en opvragen, redeneren, oorzaak en gevolg, tijd en geschiedenis, zekerheid, weerleggen), bereikbaar via `help semantic` (aliassen `semantiek`, `kennis`, `kennisbank`). De algemene `help` (`topics/algemeen.py`) heeft nu één compact kennisblok met verwijzing; patronen-lijst aangevuld met `causes_check`, `ontstaan`, `tijdlijn`, `zekerheid`; `help wiskunde` stond nog niet in het HELP-blok. `help.py`: import + één `elif`. Tests: `test_help_semantic.py`, 27 tests (totaal 1538).

---

## ✅ Math: differentiate-crash + dubbel antwoord bij functienaam-keyword (14 oktober 2026)

Aanleiding: nadat sympy 1.14.0 in de container was geïnstalleerd, werkten 6 van de 7 symbolische commando's. Eerst pytest groen (14 nieuwe tests in `test_math_symbolisch_en_router.py`, totaal 1552 waarvan 1 skipped), daarna live bevestigd op battleserver. Puur symbolisch, geen ML.

**Bug 1 — `differentiate(...)` gaf "argument of type 'Symbol' is not iterable".** Oorzaak: sinds de solve_stelsel-refactor van 2 augustus verwacht `_sympy_parse()` een dict met variabelen (`{"x": x}`), maar `_differentiate()` gaf nog het kale `Symbol` `x` mee. Er was geen test voor differentiate, dus het viel niet op. Fix: `_sympy_parse(expr_str, {"x": x})`. Extra: in `_eval()` (Groep 3, symbolische functies) wordt een tweede argument dat niet `x` is nu geweigerd met "enkel de variabele x wordt ondersteund". Voorheen werd het stil genegeerd (`differentiate(x^3, y)` gaf onterecht `3x^2`).

**Bug 2 — dubbel antwoord bij `→ math (functienaam-keyword)`** (bv. `binary_search([1,3,5,7,9], 7)`: eerst het goede antwoord, daarna `→ fallback` en "Dat ken ik nog niet"). Oorzaak: die tak in `detect_math()` publiceerde `intent_math` maar had geen `return True`, waardoor de router doorliep naar `fallback()`. Fix: `return True` toegevoegd, én de regex eist nu een `(` direct na het keyword (`rf"\b{k}\s*\("`). Zonder die eis zou het `return True` gewone zinnen met woorden als "log", "unit" of "round" als rekenvraag opvangen. Gevolg: een kaal keyword zonder haakjes gaat niet meer naar math.

**Bestanden:** `modules/math/math.py` (`_differentiate`, Groep 3-blok in `_eval`), `core/intent_router.py` (`detect_math()`).

**Nog open:** de eerdere dubbele fallback-antwoorden kunnen rare concepten of associaties in `concepts.json` hebben achtergelaten. Eenmalig controleren.

---

## ✨ self_uiterlijk.py — Nova beschrijft haar eigen uiterlijk (16 oktober 2026)

**Aanleiding:** Kevin wilde dat Nova kan zeggen hoe een bepaald lichaamsdeel eruitziet, met willekeurige zinsdelen ("5x5x5"), en dat hij dat later makkelijk kan uitbreiden. Aanleiding is de nieuwe avatar (zie sectie Nova Avatar in nova_state.md): haar uiterlijk staat nu vast.

**Gebouwd:**
- `identity/self_uiterlijk.py` (nieuw): `herken_vraag()`, `vind_deel()`, `get_beschrijving()`. Antwoord = opening + midden + slot, elk gekozen via `kies_variant()`.
- `data/uiterlijk.json` (nieuw): 9 delen (algemeen, haar, ogen, wenkbrauwen, neus, mond, gezicht, huid, oren), elk met `namen` en drie rijen van 5 zinsdelen, beschreven naar het avatarmodel.
- `intent_router.py`: `detect_uiterlijk()` + tabelregel `("uiterlijk", ...)` vóór `identity`. `chat.py`: `on_uiterlijk_question()` via `layer4_response`. `emergence_engine.py`: label "hoe ik eruitzie".

**Ontwerpkeuzes:**
- Anders dan `self_architecture.py` (vaste tekst in code) staan de zinnen in JSON: uitbreiden, kapsel veranderen of een deel toevoegen vraagt geen codewijziging, ook de herkenning niet (die gebruikt de `namen` uit de JSON). Het bestand wordt herlezen zodra het wijzigt.
- Een lichaamsdeel alleen triggert niet ("haar" is ook een voornaamwoord): er moet een uiterlijk-vraagvorm bij.
- Geen verboden-lijst in de code. Nova beantwoordt enkel wat in de JSON staat; de rest krijgt een neutrale afwijzing. Wat erin komt, beslist Kevin.
- Bekende beperking: "hoe ziet jouw dag eruit" valt ook onder de neutrale afwijzing.

**Getest:** `test_self_uiterlijk.py`, 27 tests. Volledige suite: 1578 groen, 1 overgeslagen.

**Live bevestigd op battleserver (16 oktober 2026):** "hoe ziet je haar eruit" (haar), "welke kleur hebben je ogen" (ogen), "hoe zie je eruit" (algemeen), "hoe ziet jouw buik eruit" (neutrale afwijzing); "wie ben je" en "beschrijf jezelf" gaan nog naar identity.

## ✅ Semantic Fase 11.1 + 11.2 — Knowledge Extraction met spaCy: extractor en voorstellen (17 oktober 2026)

Eerste twee onderdelen van Fase 11: eerst pytest groen (25 + 18 nieuwe tests, totaal 1651 waarvan 1 skipped), daarna live bevestigd op battleserver.

**Wat het doet:** `extraheer fiets` haalt de Wikipedia-inleiding op en toont `is_a`- en `has_part`-voorstellen als genummerde lijst, zonder iets op te slaan. `neem N over` slaat op en bevestigt (bron wikipedia, `oorspronkelijke_bron` blijft zichtbaar), `laat N vallen` maakt een tombstone, zodat het voorstel nooit terugkomt.

**Eerlijkheid over ML:** `spacy==3.8.16` met `nl_core_news_sm` 3.8.0 (licentie CC BY-SA 4.0) is een extern, getraind model dat alleen de zinsbouw ontleedt. NER staat uit, want de verkenning toonde dat die onbetrouwbaar is. Alle beslissingen (wat telt als feit, welke woorden vaag zijn, voorbehoud, wat voorgesteld wordt) zijn symbolische regels in `knowledge_extractor.py` en `data/extractie_regels.json`.

**Besluiten uit het ontwerpgesprek (Kevin):** 1A alleen voorstellen, niets automatisch; 2A eerst `is_a`/`has_part`, 2B daarna `part_of`/`causes`/`used_for`; 3A bron enkel Wikipedia-inleiding; "de/het" alleen in zin 1 als onderwerp = opgezocht woord, anders alleen "een"; samengestelde onderwerpen niet herschrijven; meervoud → enkelvoud later (11.2).

**Verkenning vooraf (drie scripts, alleen op battleserver):** de roadmap ging uit van Engelse labels en bruikbare NER. Het Nederlandse model gebruikt eigen dependency-labels (`nsubj`, `cop`, `obl`, `acl:relcl`, `nmod:poss`…) en NER bleek onbetrouwbaar. De eerste, losse regels gaven rommel in volledige artikelen (voorbeelden, uitzonderingen, verleden tijd, `hond is_a hond`). Streng gemaakt: onderwerp bevat het opgezochte woord, doel heeft "een", tegenwoordige tijd, vage-woordenlijst, doel ≠ onderwerp, alleen de inleiding. Uitkomst: 15 van 16 voorstellen goed.

**Bugs gevonden en gefixt tijdens het bouwen:**
- Fiets werd overgeslagen door "doorgaans" in een bijzin → voorbehoud telt alleen in de hoofdzin.
- Auto's lange haakjeszin gaf niets → haakjes worden weggehaald vóór het ontleden.
- `water is_a zuurstofatoom` (fout) → een tweede doel is alleen geldig als er geen voorzetsel tussen kern en doel staat.
- Wikipedia gaf HTTP 429 bij vlak na elkaar opgevraagde woorden → één request per woord, met pauze en 1x opnieuw in het proefscript.

**Botsing voorkomen:** `bevestig N`/`wijs af N` zijn al van `uncertainty.py` (Fase 10.2). Daarom gebruikt 11.2 `neem N over`/`laat N vallen`, en een eigen lijst, zodat de nummers van beide lijsten niet door elkaar lopen.

**Bestanden:** nieuw `knowledge_extractor.py`, `knowledge_proposals.py`, `data/extractie_regels.json`, `scripts/extractor_proef.py`, `tests/test_knowledge_extractor.py`, `tests/test_knowledge_proposals.py`. Gewijzigd: `intent_router.py` (`detect_kennis_extractie()`, `detect_kennis_keuze()`, route-stap 2I, topic `kennis_extractie`), `emergence_engine.py` (label), `requirements.txt` (spaCy + model, vast gepind). Dockerfile ongewijzigd.

**Getest:** pytest groen, plus live bevestigd (17 oktober 2026): `extraheer fiets` → lijst met "1 stond er al" (eerder bevestigd), `wat weet je niet zeker?` toont geen enkel voorstel (dus echt niets opgeslagen), `neem 1 over` → `wiel part_of basisfiets` staat als `confirmed` met `oorspronkelijke_bron: wikipedia`, `laat 2 vallen` → daarna "1 had je eerder afgewezen" en het voorstel is weg, `neem 99 over` en `extraheer qwxz` geven een nette melding, `extraheer gitaar` → "niets nieuws".

**Bijvangst / les:** bij het toepassen van twee zoek/vervang-blokken in `intent_router.py` ontbrak het eerste (de definities van de `detect_*`-functies) terwijl het tweede (de aanroep in `route()`) er wel stond: 18 bestaande tests faalden met `AttributeError: 'IntentRouter' object has no attribute 'detect_kennis_extractie'`. Les: na een router-wijziging altijd eerst `grep` op de nieuwe functienamen en dan de hele suite draaien vóór de herstart.

**Nog open:** meervoud → enkelvoud werkt alleen als het enkelvoud al bestaat; samengestelde onderwerpen ("basisfiets") maken een los begrip aan; `help semantic` mist een blok voor de nieuwe commando's; test voor het Layer 7-label `kennis_extractie`; 11.3 (koppeling met `wikipedia_teacher.py`) en 2B.

### Semantic Fase 11.3 — aanbod na "wiki X" (17 oktober 2026)
- Na een geslaagde `wiki X` vraagt Nova kort of Kevin de voorstellen uit de inleiding wil zien ("Typ 'ja'"). Nova toont niets uit zichzelf (besluit 1A blijft).
- Eigen lichte state (`_pending_voorstel`, 120 s) in plaats van `pending_question.py`: dat slokt het volgende bericht op als het geen ja/nee is, en dat zou na elke `wiki` gebeuren. Nu loopt elk ander bericht gewoon door de routing.
- Route-stap -1C3 direct na `verwerk_wiki_keuze`.
- Geen aanbod bij: doorverwijspagina, auto-opzoeking, mislukte opslag, extractor of voorstellen-module afwezig of uit.
- Oude regex `_extract_relations` ongewijzigd als vangnet.
- Tests: 25 nieuw, totaal 1707 (1706 groen, 1 skipped).

### Semantic Fase 11.3 — fix: wiki X wiste bestaande kennis (17 oktober 2026)
- Gevonden tijdens de live-test van 11.3: bij een herhaalde "wiki X" op een woord met een bestaande Wikipedia-sense verving `_teach_word` (wikipedia_teacher.py) ALLE relaties en voorbeeldzinnen van die sense, en zette een door Kevin bevestigde sense terug naar unverified/0.8.
- Gevolg bij hond: bevestigde is_a-relaties (zoogdier, huisdier, dier), afgewezen markeringen (wolf, meubel) en eigen voorbeeldzinnen verdwenen; bij gitaar verdween has_part snaar en de bevestigde status. De bug zat er al vóór Fase 11.
- Fix: bestaande relaties blijven staan en nieuwe komen erbij (type + doel, hoofdletterongevoelig); voorbeeldzinnen idem; een bevestigde Wikipedia-sense wordt niet aangepast ("heb je zelf bevestigd").
- Ook: "ondersoort" en "variant" toegevoegd aan de vage woorden (extractie_regels.json); test_hond_de_eerste_zin aangepast.
- Tests: 5 nieuw (test_wikipedia_relaties_behouden.py), totaal 1712.
- Les: elke code die een lijst uit een bestaand record "ververst", moet samenvoegen i.p.v. vervangen. Een live-test met git-diff zichtbaar was nodig om dit te zien.

- Semantic Fase 11, optie B (17 oktober 2026): samenstellingen als "basisfiets" worden bij het zoekwoord "fiets" samengevoegd tot "fiets", maar alleen met een voorvoegsel uit data/extractie_regels.json (`samenstelling_voorvoegsels`: basis, standaard). Bewust streng: "tandwiel" bij "wiel" en "racefiets" bij "fiets" blijven ongemoeid. 7 nieuwe tests; voettekst van de voorstellenlijst noemt geen nummer dat niet bestaat (2 tests). Totaal 1721.

### Semantic Fase 11, deel 2B — ondersoort van, onderdeel van, veroorzaakt (17 oktober 2026)
- Drie nieuwe relaties in `knowledge_extractor.py`: "X is een ondersoort/soort/variant van Y" → `is_a`; "X is een onderdeel van Y" / "X maakt deel uit van Y" → `part_of` (deel → geheel, zoals Nova het bewaart); "X veroorzaakt Y" / "X leidt tot Y" → `causes` (precies één oorzaak, gevolgen als lijst). Vage woorden aangevuld (middel, vorm, manier, ondersoort, variant, deze, dit, dat, die).
- `knowledge_proposals.py` toont ze als "'s' is onderdeel van 't'" en "'s' veroorzaakt 't'", en slaat ze op met dezelfde trust-regels (unverified → confirmed bij "neem N over", tombstone bij "laat N vallen").
- Getest op echte Wikipedia-inleidingen (aardbeving, overstroming, droogte, vulkaanuitbarsting, stuur): echte teksten leveren weinig op omdat ze vol voorbehoud staan; dat is veilig. Bij "stuur" leverde "middel" eerst een fout `is_a`, nu niet meer.
- Modelkeuze besproken: `sm` blijft (zie nova_state.md). `md` getest in een sandbox: wint 1 zin, verliest 2 `causes`-tests. Geen wijziging.

### Semantic Fase 11.4 — doorverwijspagina's (17 oktober 2026)
- `extraheer regen` zei "geen betrouwbare feiten", terwijl 'regen' een doorverwijspagina is. Nu: melding dat het een doorverwijspagina is plus maximaal 5 commando's (`extraheer regen (neerslag)`), titels met haakjes eerst, alleen titels die de router kan doorgeven.
- `extraheer woord (kwalificatie)`: de titel gaat naar Wikipedia, het woord zonder haakjes naar de extractor. Router-regex laat een kwalificatie tussen haakjes toe. Terugval op hoofdletters ("vulkaan (italië)" → "Vulkaan (Italië)").
- Na een keuze uit het `wiki`-menu volgt het aanbod "wil je de voorstellen zien?" met de gekozen titel, alleen als die over hetzelfde woord gaat.
- **Bug gevonden via `wiki debug regen`:** de doorverwijstekst begint met "Regen kan verwijzen naar:Regen (neerslag)" (geen regeleinde). `_extract_first_disambiguation_target` gaf daardoor "Regen" terug, de doorverwijspagina zelf, en `wiki regen` zei "geen bruikbare definitie". Fix: een volledige titel voor hetzelfde woord wordt overgenomen, het woord zelf is nooit een alternatief. De bug zat er al voor Fase 11.
- `extraheer regen (neerslag)` vond niets omdat "vorm" een vaag woord is: "Regen is een vorm van neerslag". "vorm" is nu ook een soort-woord (`regen is_a neerslag`), als doel blijft het vaag.
- Live bevestigd: `extraheer regen (neerslag)` → "regen is een neerslag" → `neem 1 over` werkt.
- Tests: 22 + 6 nieuw. Totaal 1772 (1771 groen, 1 skipped).
- Les: een live `wiki debug`-uitvoer toonde in één keer wat uren gokken niet had gevonden.

### Semantic Fase 11, `used_for` (18 oktober 2026)
- Nieuwe regel in `knowledge_extractor.py`: "X wordt gebruikt voor/om …", "X is een middel/hulpmiddel/gereedschap/instrument/apparaat/werktuig/toestel om te …" en "X dient voor/om …" geven `X used_for doel`. Ook in een die/dat-bijzin ("een gereedschap dat gebruikt wordt om …"). Het doel is vrije tekst, hoogstens 4 woorden: voorwerp + werkwoord of een zelfstandig naamwoord; "het doorsnijden van hout" blijft heel.
- Bewust niet: "gebruikt als" (rol), "gebruikt in/bij" (plek), "is gebruikt" en "werd gebruikt" (voltooid/verleden), voorbehoud (kan/meestal), zinnen zonder lidwoord, en "Hij gebruikt een hamer om …" (het onderwerp is dan het voorwerp).
- `knowledge_proposals.py` toont het als "'X' wordt gebruikt voor 'Y'" en slaat het doel ongewijzigd op (geen meervoud → enkelvoud, het is vrije tekst).
- Echte tekst: de stuur-intro leverde eerst niets en geeft nu `stuur used_for voertuig navigeren`. Live bevestigd, inclusief Nova's antwoord op "waarvoor gebruik je een stuur".
- Ook: kandidaten bij een doorverwijspagina met haakjes die bij een ander woord horen verdwijnen uit de lijst ("Hamar (volk)" bij "hamer").
- Tests: 24 nieuw (19 extractor, 5 voorstellen). Totaal 2379 (2378 groen, 1 skipped).
- Opgemerkt: `scripts/test_regen_bronnen.py` werd door pytest opgepakt (parameters `lat`, `lon`). Opgelost met een nieuwe `scripts/conftest.py` (`collect_ignore_glob`).

## ✅ Layer 4 (response_engine.py): controle van de koppelingen + timing-hint bij `kort` (17 oktober 2026)

Aanleiding: een opmerking in de kop van `response_engine.py` ("Nog GEEN koppeling met de EventBus/intent_router") deed twijfelen of Layer 4 volledig gekoppeld was. Gecontroleerd tegen de echte code (`module_loader.py`, `intent_router.py`, `session_watcher.py`, `interruption_tracker.py`, `variant_kiezer.py`) en met `grep` op de methodenamen.

**Resultaat: volledig gekoppeld, de kop was verouderd.** `module_loader.py` stap 3B zet vijf lagen in de `layers`-dictionary (`semantic`, `word_associations`, `pattern_matcher`, `interruption_tracker`, `kevin_profile`), stap 3B-2 prikt `variant_feedback_logger` er daarna bij. `intent_router.py` roept `generate(word, context_words, response_style=...)` aan met een val terug naar de oude route (Wikipedia) bij zekerheid ≤ 0.2. `session_watcher.py` roept `beslis_interruption_gedrag(..., tijd_sinds_start=...)` goed aan. Alle aangeroepen methoden bestaan onder de verwachte naam.

**Echte fout gevonden en opgelost:** in `generate()` kreeg het `is_a_fallback`-antwoord altijd een timing-hint, ook bij `response_style == "kort"`. De uitleg van de methode (en de `definitie`-tak) zeggen dat `kort` de hint overslaat. Fix: `if not is_kort:` rond `_voeg_timing_hint_toe()` in die tak.

**Opruiming:** verouderde kop van `response_engine.py` vervangen door de huidige stand; dubbel `raw_user_message`-blok in `session_watcher._on_any_event()` verwijderd; verouderde opmerking "TIJDELIJK VERLAAGD NAAR 1" bij `INTERRUPTION_VRAAG_DREMPEL_MINUTEN` (staat al op 15) weggehaald; waarschuwing in `module_loader.py` voor elke laag die `None` is in `response_layers` (de `.get(...)`-aanpak laat een ontbrekende laag stil uitvallen).

**Test:** `tests/test_response_engine_kort.py` (12 tests): timing-hint bij `normaal` en `kort` voor zowel de definitie- als de `is_a_fallback`-tak, geen hint bij `onbekend`, nooit een crash zonder lagen, lege entity, en de vier onderbrekingsbeslissingen (geen tracker, te weinig data, hoge confidence, lage confidence, middenzone). Suite: 1615 groen, 1 overgeslagen.

**Opgemerkt, niet aangepast:** `session_watcher.py` geeft sinds Fase 6 altijd `tijd_sinds_start` mee, waardoor de tracker alleen nog naar het tijdsvenster kijkt. Oude activiteiten zonder `vensters` (`gamen`, `lezen`) tellen niet meer mee in `has_enough_data()`, en het venster `laat` heeft overal 0 observaties, omdat de eerste vraag na 15 minuten komt. Of dat zo gewenst is, staat open. De vraag over `can_interrupt()` bij `check_activity_interruption()` is op dezelfde dag opgelost, zie de entry hierboven.

## ✅ Activity-Aware Interaction: "mag ik storen?" alleen op een goed moment (17 oktober 2026)

Aanleiding: Nova vroeg soms "mag ik storen?" nadat Kevin zijn laptop al had dichtgeklapt, en na 15 minuten gesprek met haarzelf ("Heb je een minuutje?" bij `talking_to_nova_gedetecteerd`). Logcontrole (`docker logs nova-ai | grep SESSION_WATCHER`) liet zeven vragen zien voor drie activiteitsnamen, allemaal met `confidence: None`, en geen enkele `interruption_feedback geregistreerd`: de vraag verscheen op een moment dat Kevin hem niet zag en verliep na 120 seconden zonder spoor.

**Oorzaak:** `check_activity_interruption()` controleerde alleen of de laptop vergrendeld was (`_is_kevin_afwezig()`). Dichtklappen verbreekt de verbinding meestal voor er iets over vergrendelen is gemeld. `check_pauze()` vroeg wél aan Layer 5 (`context_manager.can_interrupt()`, inclusief de regel "Kevin kan het zien") en herstartte zijn teller na `PAUZE_RESET_SECONDEN` zonder input, maar `check_activity_interruption()` deed geen van beide.

**Fix (`session_watcher.py`):**
- `can_interrupt()` wordt gevraagd vóór `beslis_interruption_gedrag()`, niet erna: die methode kiest een zin via `kies_variant()` en publiceert altijd een `variant_gekozen`-event, waardoor `variant_feedback_logger` Kevins volgende bericht aan een nooit getoonde zin zou koppelen. Bij uitstel blijft `_al_gevraagd_voor_activiteit` leeg, zodat de vraag een minuut later opnieuw kan komen; de log meldt het uitstel één keer per activiteit (`_uitstel_gemeld_voor`). Ontbreekt `context_manager` of geeft hij een fout, dan gaat Nova door (zelfde fail-open als `check_pauze()`).
- Nieuwe gesloten lijst `ACTIVITEITEN_ZONDER_ONDERBREKING = {"talking_to_nova_gedetecteerd"}`: die activiteit krijgt nooit een onderbrekingsvraag.
- Nieuw attribuut `_activiteit_inactief_sinds`: na `PAUZE_RESET_SECONDEN` (10 min) zonder actieve focus begint de teller van de lopende activiteit opnieuw zodra Kevin terug actief is. De "al gevraagd"-vlag blijft bewust staan, zoals bij `_on_terug_van_afwezigheid()`. Een nieuwe activiteit wist de markering.

**Test:** `test_session_watcher_onderbreking.py` (17 tests): uitstel bij `can_interrupt() == False` zonder aanroep van `beslis_interruption_gedrag()`, vlag blijft leeg en de vraag komt later alsnog, fail-open zonder of met een kapotte `context_manager`, uitstelmelding slechts eenmaal, `blijf_stil`, `talking_to_nova` nooit een vraag, pauze-reset (lang/kort/niet actief/nieuwe activiteit) en het scenario "laptop dicht en een uur later weer open". Suite: 1632 groen, 1 overgeslagen.

**Live bevestigd (17 oktober 2026):** na `/reboot` met de drempel tijdelijk op 1 minuut verscheen `Onderbrekingsvraag voor 'werken_aan_nova_gedetecteerd' uitgesteld door Layer 5` terwijl `context` `Mag onderbreken: False` toonde (score -5: 2 anomalieën vandaag en een ongebruikelijk moment volgens Layer 2). Later die dag, met de drempel weer op 15, in het echte scenario: laptop dichtgeklapt (`Verbinding met laptop-client verbroken: no close frame received or sent`), geen vraag tegen een lege stoel (opnieuw `uitgesteld door Layer 5`), en na het openklappen `Activiteit-teller herstart voor 'werken_aan_nova_gedetecteerd' na 127 min zonder input` zonder directe vraag. Nog niet live gezien: een doorgekomen vraag na `can_interrupt() == True` en het wegblijven van `talking_to_nova`-vragen; dat controleren we in de dagelijkse log.

**Bewust niet gedaan:** onbeantwoorde vragen apart tellen en activiteitsnamen samenvoegen (`coding_gedetecteerd`, `werken_aan_nova_gedetecteerd`, `coderen`). Eerst een paar weken kijken hoeveel antwoorden er nu binnenkomen. De tellingen onder de oude namen (`coderen`, `gamen`, `lezen`) tellen niet meer mee, omdat de tracker sinds Fase 6 alleen naar het tijdsvenster kijkt.

---

## ✅ Bug #50 — Layer 0-voorbeelden verdwenen bij de volgende hertraining (18 oktober 2026)

**Ontdekt** doordat de hertraining-log afwisselend "1 Layer 0-voorbeeld" en daarna weer "hertrain gewoon op de basisset" (237) toonde. Kevin vroeg of Nova zo wel continu van zijn voorbeelden leert.

**Oorzaak:** `retrain_vanuit_bestanden()` zette `metadata["laatste_layer0_scan"]` bij elke hertraining op het huidige tijdstip, en `_haal_layer0_voorbeelden_op()` leest alleen events NA dat tijdstip. Een gevonden Layer 0-voorbeeld zat daardoor enkel in het model van de hertraining waarin het gevonden werd. Het model wordt elke keer vanaf nul getraind en `training_data.json` blijft bewust schoon, dus bij de volgende hertraining zonder nieuwe gesprekken was het voorbeeld weer weg. Het leereffect van Fase 6 was daardoor tijdelijk.

**Oplossing (`intent_classifier.py`):** nieuw bestand `data/layer0_opgenomen.jsonl` (zelfde idee als `gecorrigeerde_voorbeelden.jsonl`). Nieuwe `_bewaar_layer0_voorbeelden()` voegt elk nieuw gevonden voorbeeld toe (append). Nieuwe `_laad_layer0_opgenomen()` leest bij elke hertraining ALLE bewaarde voorbeelden in. Dubbele zinnen (zelfde tekst en label) tellen maar één keer mee, zodat een vaak getypte zin ("hey") het model niet te zwaar beïnvloedt. Labels die niet in de basisset staan worden overgeslagen. `training_data.json` blijft byte-voor-byte de schone basisset. `layer0_gebruikt.jsonl` blijft een inzage-logbestand dat Nova niet leest.

**Eenmalig hersteld:** `layer0_gebruikt.jsonl` is gekopieerd naar `layer0_opgenomen.jsonl` (zelfde formaat), zodat de al gevonden voorbeelden niet verloren gingen.

**Regressietest:** 4 nieuwe tests in `test_intent_classifier.py` (19 totaal; hele suite 1776: 1775 groen, 1 bewust overgeslagen). De kerntest bevestigt dat een Layer 0-voorbeeld ook na een tweede hertraining zonder nieuwe gesprekken in het model zit. Gecontroleerd dat die test op de oude code faalt (`[26, 24]` i.p.v. `[26, 26]`) en op de nieuwe slaagt.

**Live bevestigd (18 oktober 2026):** twee keer `intent retrain` na elkaar, beide met "geen nieuwe topic_detected-events" en toch `237 basisvoorbeelden + 0 gecorrigeerde + 23 Layer 0-voorbeelden`, getraind op 260 voorbeelden. Vroeger zakte dat bij zo'n lege scan terug naar 237.

---

## ✅ `thanks` toegevoegd aan de Intent Classifier (12e categorie) + nieuwe intents beoordeeld (18 oktober 2026)

**Aanleiding:** Kevin vroeg of er sinds de vorige ronde nieuwe intents zijn die in de classifier mogen. `intent_router.py` doorgelopen en elke `detect_*()` die we nog niet beoordeeld hadden bekeken.

**Beoordeling:**

- `thanks` ✅ gekoppeld. Kaal (geen woord of sub-type nodig) en onschuldig (een verkeerde gok geeft hooguit een overbodig "graag gedaan"). `_is_bedankje()` is een gesloten lijst (max 6 woorden, eerste woord moet een bedankwoord zijn) en mist dus zinnen als "heel erg bedankt" of "dat was fijn, dankjewel".
- `on_this_day` 🟡 wachtkamer, samen met vakantie, holiday en calendar: het type (`geboren`/`overleden`/`events`) zit in de zinsformulering en is niet uit een classifier-gok te halen.
- `uiterlijk` ❌ het `deel` (haar, ogen, ...) is niet af te leiden. Zelfde besluit als bij `identity` en `self_architecture`.
- `body` ❌ de parameters (`type`, `sterkte`, `diepte`) zijn niet af te leiden uit een gok.
- `uncertainty`, `uncertainty_lijst`, `kennis_extractie`, `temporal`, `temporal_periode`, `causes_check` en de keuze-commando's ("bevestig 3", "neem 2 over") ❌ ze hebben concepten en een relatietype nodig, of een nummer uit een lijst die net getoond werd.

**Code (`intent_router.py`):** `detect_thanks()` opgesplitst, de antwoordkeuze zit nu in `_stuur_bedankt_antwoord()` en wordt gedeeld door de regex-route en de nieuwe `_actie_thanks_classifier()` (zelfde varianten en variant-feedback). `"thanks"` toegevoegd aan `_CLASSIFIER_ACTIE_REGISTER` en aan beide Nederlandse tekst-mappings (`"me wil bedanken"` en `"me bedanken"`).

**Trainingsdata:** 36 voorbeelden voor `thanks` in `training_data.json` (nu 273 totaal, 12 categorieën). Met 18 voorbeelden haalden bedankzinnen buiten de set maar 0,15 tot 0,43, en onder 0,30 wordt een gok enkel gelogd. Met 36 werd dat 0,37 tot 0,70, hetzelfde datatekort-patroon als bij `time`, `greeting` en `memory_query`. Getest op een kopie van Kevins echte `training_data.json`: de andere categorieën bleven op hun eigen label.

**Bewust zo:** de regex weigert zinnen met "maar/niet/geen" ("bedankt maar het werkt niet"). De classifier geeft daar 0,43, dus alleen een bevestigingsvraag en nooit een directe actie. Zegt Kevin "nee", dan leert Nova ervan.

**Tests:** 4 nieuwe tests in `test_intent_router_thanks.py` (30 totaal): de classifier-actie stuurt een bedankt-antwoord, `thanks` staat in `_CLASSIFIER_ACTIE_REGISTER`, de regex-route en de classifier-route delen `_stuur_bedankt_antwoord()`, en een algemene bewaking dat elk label in het register een Nederlandse tekst heeft in beide mappings (slot tegen een herhaling van bug #38). Bevestigd dat drie van de vier op de oude router falen. De vierde slaagt ook op de oude code, want hij bewaakt toekomstige labels.

**Live bevestigd (18 oktober 2026):** `intent retrain` gaf 273 basisvoorbeelden + 25 Layer 0-voorbeelden = 298, 12 categorieën. "ontzettend bedankt" (0,50), "ik wil je graag bedanken voor alles" (0,45) en "echt super bedankt hoor" (0,61) gaven elk "Bedoel je dat je me wil bedanken?" en na "ja" een "Graag gedaan!". `bedankt` liep nog via de regex en `hallo nova` bleef `greeting`.

---

## ✅ Regenradar: `rain.py` + `detect_rain()` (18 oktober 2026)

**Aanleiding:** Kevin vroeg of Nova "gaat het regenen?" en "wanneer stopt het met regenen?" kan beantwoorden, en later ook zelf kan melden "over X minuten gaat het ...".

**Haalbaarheid:** volledig symbolisch (getallen inlezen en vaste zinnen), geen LLM of ML nodig. Voor de nowcast zelf is een externe regenradar nodig. Die is hier een databron, geen onderdeel van Nova's redeneren.

**Bronnen vooraf getest door Kevin zelf** (mijn eigen webaanvraag werd door Buienradar geweigerd en is niet omzeild): Buienradar raintext werkt, Open-Meteo `minutely_15` werkt. Buienradar is primair, Open-Meteo de terugval.

**Nieuw:** `modules/weather/rain.py` (analyse van regenblokken, korte droge stukken, "daarna weer regen", middernacht-overgang, Belgische tijd via `zoneinfo`), `detect_rain()` in `intent_router.py` + `("rain", self.detect_rain)` vóór `weather` in `_build_intent_tabel_deel1()`.

**Gevonden door de pytest:** "wanneer houdt het op met regenen" werd als "begin"-vraag gelezen omdat "houdt" en "op" los van elkaar staan. Opgelost met extra stopwoorden ("gedaan", "klaart") en een houdt+op-regel. Ook: "In gent:" werd "In Gent:" via `.title()`.

**Tests:** `test_rain.py` (88) en `test_intent_router_regen.py` (29). Volledige suite daarna 1896 groen, 1 overgeslagen.

**Live bevestigd (18 oktober 2026):** regenvraag, stopvraag, "wat is het weer" (blijft weather) en "gaat het morgen regenen" (via weather, met regenkans) werkten alle vier.

**Proactieve melding (18 oktober 2026, Kevin akkoord):** `beslis_proactief()` + `RainModule.check_proactief()` in `rain.py`, en `RAIN_CHECK_INTERVAL_MINUTEN = 5` met een aanroep in `main.py`'s `achtergrond_loop()`. Nova meldt zelf "het begint over ongeveer 15 minuten te regenen" als het nu droog is en de regen binnen 20 minuten begint (minstens 0,5 mm/u), één keer per bui, max. 1 per uur en niet tussen 23:00 en 07:00. De nachtstilte heeft Claude zelf toegevoegd (niet gevraagd), als eenvoudig instelbare constante. 16 nieuwe tests (`test_rain.py` nu 104). Live bevestigd met een nepradar in de container: 1e check meldt, 2e check (5 min later) zwijgt. De echte aanroep vanuit de achtergrondthread nog niet bij een echte bui gezien.
**Gevonden bij `main.py`:** `WEATHER_CHECK_INTERVAL_MINUTEN` stond nog op 1 (testwaarde) in plaats van 30.

**Sneeuw en onweer (18 oktober 2026, Kevin akkoord):** vooraf met een testscript in de container gecontroleerd dat Open-Meteo `rain`, `snowfall`, `weather_code`, `lightning_potential` en `cape` per kwartier geeft (mijn eigen aanvraag werd geblokkeerd en is niet omzeild). Nieuw in `rain.py`: `OPEN_METEO_TYPE_URL` (aparte aanvraag, zodat een fout de gewone regencheck niet breekt), `parse_typeinfo()`, `bepaal_soort()`, `pas_soort_toe()`, `analyseer_onweer()`, `formuleer_onweer()`, `beslis_onweer()`, `haal_typeinfo()`, parameter `woord` in `maak_antwoord()`, en `check_proactief()` doet nu regen/sneeuw én onweer. `intent_router.py`: sneeuw- en onweerwoorden in `detect_rain()`. `main.py` bleef ongewijzigd. Bewust niet gebruikt: `lightning_potential` (schaal onbekend). Onweer wordt altijd als "kans" geformuleerd, met de vermelding dat het een weermodel is en geen bliksemradar. Tests: `test_rain.py` 158, `test_intent_router_regen.py` 43; volledige suite 1979 groen, 2 overgeslagen. Live bevestigd (18 oktober 2026, na reboot): "gaat het onweren" gaf "De komende 3 uur zie ik geen onweer in de verwachting" met de vermelding dat het een weermodel is; "gaat het sneeuwen" bij droog weer gaf "Het blijft droog: de komende 2 uur zie ik geen sneeuw aankomen." Een echte sneeuw- of onweersmelding is nog niet gezien (geen sneeuw of onweer in de verwachting). Bijvangst: `WEATHER_CHECK_INTERVAL_MINUTEN` terug op 30 maakt dat een test in `test_main_achtergrond_en_response.py` zichzelf overslaat (geen minuut waarop weather wél en presence niet draait, want 30 is een veelvoud van 5); de weercheck zelf werkt.

### 18 oktober 2026 — Weer: radar in weerbericht, gladheid/wind, tot 15 dagen, ochtendsamenvatting
- `rain.py`: nieuwe functies voor gevaar (gladheid/harde wind via Open-Meteo kwartierdata) en `weer_vooruit_zin()`; proactieve melding (max. 1x/uur/type, stille uren 23:00–07:00).
- `forecast.py` (nieuw): pure hulpfuncties voor dag/uur-voorspelling en ochtendzin.
- `weather.py`: radarzin in "wat is het weer", `get_forecast_lang()` voor 5–15 dagen, `check_ochtend_samenvatting()`; "over twee weken" wordt herkend.
- `main.py`: `OCHTEND_CHECK_INTERVAL_MINUTEN = 5` en `_layer5_laat_spreken_toe()` (tuple-veilig, fout = niet spreken).
- Tests: `test_rain_vooruit.py` (97), `test_forecast.py` (115), `test_weather_vooruit.py` (94), `test_main_ochtend.py` (42). Volledige suite: 2400 passed, 1 skipped.
- 19 oktober 2026: ochtendsamenvatting kwam niet omdat `can_interrupt()` nee zei door "ongebruikelijk moment" (score −1, drempel 0), terwijl Kevin aanwezig was en tegen Nova typte. Opgelost met `_layer5_ochtend_mag_spreken()` in `main.py` (+ `OCHTEND_AANWEZIG_MAX_MINUTEN = 10`): ook ja als Kevin niet afwezig is, het scherm kan zien en de laatste 10 minuten zelf typte; bij twijfel of fout nee. Live bevestigd om 10:14. Alleen voor de ochtendsamenvatting; de andere proactieve meldingen blijven strikt Layer 5.
- Bekende beperkingen: vlagen die nu al bezig zijn staan niet in "wat is het weer"; dagvoorspellingen hebben geen gladheidsmelding.

## ✅ Intent Classifier — 13e categorie `rain` + stad-fix (18 oktober 2026)

**Aanleiding:** Kevin bouwde `detect_rain()`. De regex is bewust streng, dus zinnen als "heb ik een paraplu bij me nodig" of "ga ik nat worden" vielen in fallback. In een proef scoorden regenzinnen zonder `rain`-label allemaal onder 0,30 (nooit een actie).

**Haalbaarheid:** zelfde ML-fallback als de andere categorieën (TF-IDF + Logistic Regression, geen LLM). Kaal en onschuldig: de payload is enkel `{"text": text}`, een verkeerde gok geeft hooguit een regenbericht.

**Code (`intent_router.py`):** `detect_rain()` is opgesplitst. De keuze "dag-woord naar `intent_weather`, anders `intent_rain`" zit nu in `_stuur_regen_vraag()` en wordt gedeeld door de regex-route en de nieuwe `_actie_rain_classifier()`. Plus de twee NL-teksten ("iets over regen wil weten" / "iets over regen weten") en de regel in `_CLASSIFIER_ACTIE_REGISTER`. `rain.py` kiest zelf begin/stop/onweer uit woorden in de tekst en geeft bij een zin zonder regenwoord het standaardantwoord "gaat het regenen". Sneeuw en onweer lopen ook via `intent_rain`, dus één categorie volstaat.

**Trainingsdata:** `voeg_rain_toe.py` (eenmalig script, veilig om opnieuw te draaien): 6 regenzinnen verhuisd van `weather` naar `rain` (anders tegenstrijdig), 36 nieuwe `rain`-voorbeelden en 10 extra `weather`-voorbeelden voor het evenwicht. `training_data.json`: 319 voorbeelden, 13 categorieën. In een proef haalden 11 van 12 nieuwe regenzinnen `rain` en 9 van 12 algemene weerzinnen `weather` (evenveel als zonder `rain`). De missers bleven onder 0,35, dus nooit een directe actie.

**Stad-fix (`rain.py` + `weather.py`):** `extract_city` nam het woord na " in " als stad, dus "moet ik een paraplu meenemen in de stad" gaf stad = "de" ("Ik weet niet waar De ligt"). Nu: `GEEN_STAD_WOORDEN` + `vind_stad()` in `rain.py`; `weather.py` gebruikt dezelfde functie. De tweede " in " in de zin telt ook mee.

**Tests:** `test_intent_router_rain.py` (27) en `test_weather_stad.py` (17). Volledige suite: 2354 groen, 1 overgeslagen.

**Live bevestigd (18 oktober 2026):** `intent retrain` gaf 319 basisvoorbeelden + 27 Layer 0 = 346, 13 categorieën. "heb ik een paraplu bij me nodig" (0,41), "moet ik morgen een regenjas aan" (0,38, ja gaf de weermodule voor morgen) en "moet ik een paraplu meenemen in de stad" (0,32, ja gaf het radarantwoord voor Aartrijke) werkten, telkens na de bevestigingsvraag.

**Les:** `training_data.json` nooit aanpassen terwijl Nova draait. De classifier laadt het bestand bij het opstarten en schrijft haar eigen lijst terug bij `intent retrain`, waardoor de wijziging verdwijnt. Eerst Nova stoppen, dan het script draaien, dan Nova starten, dan `intent retrain`.

**Bewust niet gekoppeld:** gladheid, harde wind, de ochtendsamenvatting en de 16-daagse voorspelling. Het zijn functies van de modules, geen intents.

## ✅ Semantic Fase 12 — Semantic Similarity met embeddings, stap 1 en 2 (19 oktober 2026)

Stap 1 en 2 van Fase 12: eerst een losse embedding-specialist plus meetscript (Nova nog niet aangepast), daarna de voorstellen met bevestiging door Kevin. Stap 3 (aanvulling op de PMI van Layer 1) is bewust nog niet gebouwd.

**Stap 1, `embedding_specialist.py` (nieuw, `modules/knowledge/`):** extern ML-model (sentence-transformers), tekst erin, cosine-score eruit; zelfde categorie als spaCy in Fase 11. Laadt het model pas bij eerste gebruik, zet zichzelf uit met een `reden_uit` als pakket of model ontbreekt, bewaart vectoren in `data/embeddings_cache.npz` (atomisch; alleen nieuwe of gewijzigde definities opnieuw), negeert `rejected` senses en geeft resultaten met `bron: embedding` en `model`. Nieuw: `tools/meet_embeddings.py` (alleen lezen) en `test_embedding_specialist.py` (10 tests, met nepmodel).

**Modelkeuze, deze keer eerst gemeten op Kevins eigen concepten (les uit 11.1, waar het model zonder overleg gekozen werd):** `paraphrase-multilingual-MiniLM-L12-v2` 62,1% (949 van 1528 bevestigde relaties in de top-10 buren, 471 MB, 6,3 s) tegenover `paraphrase-multilingual-mpnet-base-v2` 63,0% (962 van 1528, 1,1 GB, 39,6 s). Verschil 0,9 procentpunt, dus het kleine model. `sentence-transformers==6.1.0` vast gepind in `requirements.txt`; Dockerfile ongewijzigd. De buren zagen er zinnig uit (planeet: hemellichaam, aarde, ster; fiets: stuur, rem, spatbord).

**Stap 2, `similarity_proposals.py` (nieuw, `modules/knowledge/`):** `zoek gelijkenissen voor X` / `wat lijkt qua betekenis op X`, `koppel N [als soort|onderdeel|bevat|synoniem|verwant]`, `negeer N`. Niets wordt opgeslagen tot Kevin kiest; het model geeft geen relatietype, Kevin kiest het. Opslag met bron `embedding`, confidence 0,6, daarna `confirm_relation()` (`oorspronkelijke_bron` blijft `embedding`). `negeer` = `related_to` met status `rejected`. Filter: woorden met een bestaande relatie (elk type, beide richtingen) of een afgewezen paar komen niet in de lijst (bv. `hond is_a wolf`, door Kevin afgewezen, wordt niet opnieuw voorgesteld). Geen "koppel alles". Drempel `MIN_SCORE = 0.45`, aparte schaal dan PMI.

**Code (`intent_router.py`):** twee nieuwe detect-functies (`detect_gelijkenis_zoek`, `detect_gelijkenis_keuze`) naast de Fase 11.2-detectie, in `route()` als stap 2J vóór de intent-tabel. Events `intent_similarity_search` en `intent_similarity_keuze`, topic `gelijkenis_zoek`. Bewust niet `wat lijkt op X` (bestaande `related_to`-vraag), niet `neem N over`, niet `bevestig N`. `module_loader.py` ongewijzigd: beide modules worden door auto-discovery geladen.

**Tekst:** Kevin wilde niet dat Nova "een extern taalmodel" zegt: het model is een onderdeel van Nova geworden. De kop is nu "Ik heb gezocht naar woorden die qua betekenis dicht bij 'fiets' liggen (nog niets opgeslagen)". Het eerlijke label zit in de data (`oorspronkelijke_bron: embedding`).

**Tests:** `test_embedding_specialist.py` (10) en `test_similarity_proposals.py` (16, met een nep-kennisbank die de duplicate-check van `add_relation` nabootst; de echte `semantic.py` is niet geladen omdat hij `core.nl_stopwoorden` importeert). Volledige suite: 2427 tests, 2426 groen, 1 overgeslagen.

**Live bevestigd (19 oktober 2026):** `zoek gelijkenissen voor fiets` gaf motor (0,57), step (0,49), brommer (0,47), bil en bilspier (0,45, ruis). `koppel 1` gaf `fiets related_to motor` (confirmed), `negeer 4` gaf `fiets related_to bil` (rejected); in `concepts.json` klopten status, bron en auditlog. De tweede zoekopdracht liet motor en bil weg ("12 hebben al een relatie, 1 had je eerder afgewezen").

**Lessen:**
- `data/models/` is gedeeld: naast het embedding-model staan daar ook de Ollama-bestanden (`blobs`, `manifests`, ~7 GB) en `blaze_face_short_range.tflite`. Niet blind opruimen; het grote mpnet-model liet alleen een lege lock-map achter (`.locks/models--...mpnet...`) en `du data/models/*` toont verborgen mappen niet.
- Het pakket heet `sentence-transformers` (met s); `sentence-transformer` bestaat niet.

**Bekende beperkingen / open:** de drempel 0,45 is gebaseerd op één woord; relatie wordt maar aan één kant opgeslagen (voor `waarop lijkt X` opgelost in `chat.py`, `on_related_to()` leest nu ook binnenkomende `related_to`-relaties, live bevestigd; `explain_related_to` kijkt nog één kant op); stap 3 en de embedder-kandidaten 6-8 (zie `nova_state.md`) staan open.

## ✅ Semantic Fase 12, stap 2b — `waarop lijkt X` leest beide richtingen, meerdere nummers, wachtrij, filters en richting (19 oktober 2026)

Vervolg op stap 1 en 2 van dezelfde dag, nadat Kevin met `zoek gelijkenissen voor fiets/hond` had gewerkt. Aanleiding: per woord werken is bij 699 concepten veel typwerk.

**`waarop lijkt motor` zei "Ik weet niet waarop motor lijkt".** Na `koppel 1` stond `fiets related_to motor` alleen bij fiets, en `get_relations()` kijkt enkel naar uitgaande relaties. Het zat dus niet in de nieuwe module: van de 586 bestaande `related_to`-paren stonden er maar 278 ook omgekeerd. Fix in `chat.py`, `on_related_to()`: ook binnenkomende `related_to`-relaties (niet afgewezen) tellen mee, zonder dubbelen. Live bevestigd: "motor lijkt op: fiets". `test_chat_related_to.py`, 8 tests. Niet aangepast: `explain_related_to()` in `semantic.py` (de vraag "is motor gerelateerd aan fiets") kijkt nog één kant op.

**Meerdere nummers en `negeer rest`:** `koppel 1 3 4` (ook "1, 3 en 4"), `negeer 2 5`, `negeer rest`. Bewust geen `koppel rest`.

**Wachtrij over alle concepten:** `gelijkenissen overlopen` en `volgende gelijkenissen`, acht per keer, hoogste score eerst, vanaf `OVERLOOP_MIN_SCORE = 0.55`. Nieuw in de specialist: `find_all_pairs()`. Nieuw event `intent_similarity_review`, topic `gelijkenis_overloop`.

**Eerste versie was te ruw:** ~2422 paren, bovenaan negen/tien, acht/zeven, kies/snijtand, lederhuid/opperhuid. Allemaal echt verwant, maar de band stond al in de kennisbank (gedeelde `is_a getal`, `is_a tand`, `part_of huid`). Dus twee filters: paren met een gedeelde `is_a`/`part_of`-ouder overslaan (afgewezen relaties tellen niet mee, aantal staat in de melding) en elk woord hooguit één keer (met zijn beste partner). Op Kevins data: 507 paren overgeslagen, 187 in de wachtrij; van de eerste acht uit de oude lijst vielen er zes weg, derde/tweede en wenkbrauw/wimper bleven.

**Richting:** drie van de eerste acht nieuwe paren bleken hiërarchisch (schouder/schouderblad, meubel/zitmeubel, bloedsomloop/slagader). `soort`, `onderdeel` en `bevat` zijn daarom ook in de wachtrij toegestaan: de richting is eerste woord naar tweede woord zoals de lijst het toont, `omgekeerd` erachter draait het om (`koppel 2 als soort omgekeerd` slaat "zitmeubel is een soort meubel" op). Nova toont na elke keuze de opgeslagen zin. Eerst was dit geblokkeerd omdat de richting onbekend is; dat bleek onnodig streng.

**Code (`intent_router.py`):** `detect_gelijkenis_overloop()` toegevoegd, `detect_gelijkenis_keuze()` uitgebreid (meerdere nummers, `rest`, `omgekeerd`), route-stap 2J aangepast. `module_loader.py` ongewijzigd.

**Tests:** `test_similarity_proposals.py` 43 (van 16), `test_embedding_specialist.py` 12 (van 10), `test_chat_related_to.py` 8. Volledige suite: 2464 tests, 2463 groen, 1 overgeslagen.

**Live bevestigd:** `koppel 1 2 5 6` en `negeer 4`; `koppel 1 3 als bevat`; `koppel 2 als soort omgekeerd`; `koppel 4 5 6 8`; `negeer 7`. In totaal 11 koppelingen en 2 afwijzingen, allemaal zoals bedoeld opgeslagen.

**Lessen:**
- Hoge embedding-scores zijn vooral broertjes uit dezelfde groep of hiërarchische paren, geen "verwant" in de ruime zin. Daarom eerst filteren op wat de kennisbank al weet.
- Een testfout van mezelf: `"kies" not in tekst` faalde omdat de voettekst "Jij kiest" bevat; test enkel de genummerde regels.

**Open:** de drempel 0,55 is een eerste keuze (nova_state.md punt 55); punt 53 (automatisch opslaan als onbevestigd) en punt 54 (stap 3, embeddings naast PMI) staan in de Volgende stappen.

## ✅ Semantic Fase 12, stap 2c — `maak ongedaan` en `explain_related_to` in beide richtingen (20 oktober 2026)

Twee kleine open punten uit stap 2b, samen afgewerkt.

**`explain_related_to` kijkt beide kanten op.** "is motor gerelateerd aan fiets" gaf "Ik zie geen verband" als alleen fiets → motor was opgeslagen, omdat `related_to_chained()` enkel uitgaande relaties volgde (zelfde oorzaak als bij `waarop lijkt`). Fix in `core/semantic.py` (`ReasoningEngine`): `_related_to_index()` bouwt eenmalig per vraag een omgekeerde index (doel naar de woorden die ernaar wijzen, afgewezen relaties en senses uitgesloten), `_related_to_buren()` geeft uitgaande buren eerst en daarna de binnenkomende. De BFS blijft kortste-pad en houdt `MAX_DEPTH_RELATED = 4`. Ook het alternatief in `_geen_bewijs_met_alternatief()` ("maar ik weet wel dat X gerelateerd is aan Y") telt nu binnenkomende relaties mee. Live bevestigd: "Ja, bilspier is gerelateerd aan fiets". `test_related_to_beide_richtingen.py`, 9 tests; drie daarvan falen zonder de fix.

**`maak ongedaan`.** Draait het laatste `koppel`- of `negeer`-commando terug (alle nummers uit dat commando), één keer. Bij koppel wordt de relatie eerst afgewezen en dan met `hard_delete_relation()` fysiek verwijderd (dat accepteert alleen al afgewezen relaties), dus er blijft geen tombstone achter; bij negeer verdwijnt de tombstone zodat het paar weer kan terugkomen. Alleen relaties met bron `embedding` worden aangeraakt: is er intussen iets aangepast, dan blijft het staan en meldt Nova dat. Staat het nummer nog in dezelfde lijst, dan is het weer vrij (niet als er intussen een nieuwe lijst is). Nova eindigt elk `koppel`/`negeer` nu met "Fout gekozen? Typ 'maak ongedaan'." Code: `similarity_proposals.py` (`_onthoud`, `_draai_terug`, `on_ongedaan`, event `intent_similarity_ongedaan`), `intent_router.py` (`detect_gelijkenis_ongedaan()`, eigen regex in route-stap 2J). Live bevestigd: koppel, ongedaan, vraag; en koppel, omgekeerde vraag, ongedaan.

**Tests:** `test_similarity_proposals.py` 53 (van 43), nieuw `test_related_to_beide_richtingen.py` 9. Volledige suite: 2483 tests, 2482 groen, 1 overgeslagen.

**Let op:** `maak ongedaan` is nu alleen voor deze lijst; een later algemeen ongedaan-commando moet hiermee samengaan.

## ✅ Semantic Fase 12, stap 2d — wachtrijfilter voor bekende ketens + wachtrij doorgewerkt (20 oktober 2026)

**Filter.** De wachtrij toonde paren waarvan de band al via een keten bekend is (bv. zitmeubel en meubelstuk, hoofd en voorhoofd via gezicht). Nieuw in `similarity_proposals.py`: `_bouw_ketens()` bouwt twee grafen (alleen `is_a`, en alleen `part_of`/`has_part` samen), `_bereikbaar()` doet een zoektocht door zo'n graaf en `_via_keten()` beslist of het ene woord een voorouder van het andere is. Gemengde ketens (soort + onderdeel) en ketens via een synoniem tellen bewust niet mee. Het aantal overgeslagen paren staat in `_overgeslagen_keten` en in de kopzin van de wachtrij. Live: 47 paren overgeslagen, 170 in de wachtrij.

**Tests:** `test_similarity_proposals.py` 61 (van 53). Volledige suite: 2491 tests, 2490 groen, 1 overgeslagen.

**Wachtrij doorgewerkt (samen met Claude, score 0,60 tot 0,55).** De opbrengst zakte van ruim de helft naar ongeveer een derde bruikbare paren. Volgens `concepts.json` staan er in totaal 154 koppelingen en 105 afgewezen paren met bron `embedding` (inclusief eerdere rondes). De wachtrij is nu leeg bij drempel 0,55; verhogen is niet nodig.

**Lessen:**
- Hoge scores zijn vooral broertjes (twee soorten beer, jeans en rok) en dat is meestal een afwijzing, omdat die band al via het gemeenschappelijke bovenwoord bekend is.
- Het type typ je als `koppel 4 als soort` (met "als"). Zonder "als" valt het commando terug op de standaardreactie.
- Nova werkt met de eerste betekenis: amandel = klier in de keel, dus amandel en appel is een terechte afwijzing.

**Opgemerkte datapunten (jouw beslissing, nog niet aangepast):** `licht` heeft een foute `part_of fiets`; `grote massa ijs` lijkt dubbel met gletsjer/ijsmassa; het concept `metaal` ontbreekt (goud, zilver); instrument en muziekinstrument zijn mogelijk dubbel.

---

## ✅ Semantic Fase 13 — Graph Visualization: data, 3D-pagina en chatcommando's (21 oktober 2026)

De kennisgraaf zichtbaar gemaakt. Volledig symbolisch: tekenen, tellen, zoeken. Gebouwd in drie stappen met eerst de data en meting, dan de pagina, dan het commando. De eerste Pyvis-versie (platte 2D-momentopname) was te weinig: Kevin verwachtte een 3D-versie waarin je kunt draaien en op een woord klikken om nieuwe relaties te zien. Dat is daarom de standaard geworden; de Pyvis-versie blijft als `graph_render.py` bestaan.

**13.1, `graph_data.py` (nieuw, `modules/knowledge/`):** pure functies zonder EventBus. `bouw_graaf()` (breadth-first rond een centrum, diepte en maximum 60 woorden), `volledige_graaf()`, `vind_pad()` (kortste pad over alle types, beide richtingen), `statistieken()` en `statistieken_tekst()` (de meting 50a). Relaties worden ontdubbeld: `has_part` is `part_of` omgekeerd, `related_to`/`synonym`/`antonym` zijn symmetrisch, de zwakste status wint, `rejected` telt niet mee.

**13.2, `graph_render.py` en `graph_render_3d.py`:** het 3D-bestand bevat de hele graaf als JSON (met `<`, `>` en `&` geëscaped) en de tekenbibliotheek 3d-force-graph 1.73.4 (MIT, `modules/knowledge/vendor/`). Klikken, zoeken, pad en filters gebeuren in de browser; het bestand werkt offline. Overlappende labels worden als HTML bovenop de scene getekend. Pyvis haalde nog bootstrap van een CDN; dat is eruit gehaald.

**13.3, `graph_commands.py` en stap 2K in `route()`:** `toon graaf van X [diepte N]`, `hoe zijn X en Y verbonden` en `graaf statistieken`. Events `intent_graph_show`, `intent_graph_path`, `intent_graph_stats`; topics `graaf_toon`, `graaf_pad`, `graaf_stats`. Eigen vroege stap, omdat "zijn" in de padvraag anders bij `semantic._detect_relation()` terechtkomt (zelfde probleem als stap 7B). Het bestand komt in `data/graphs/`; Nova zegt waar het staat.

**Meting 21 oktober 2026:** 701 concepten, 723 betekenissen, 1745 opgeslagen relaties = 1337 unieke verbindingen, 14 losse concepten, 4 stukken (grootste 680), 1733 bevestigd, 12 niet bevestigd.

**Wat de graaf liet zien:**
- 408 van de 1745 opgeslagen relaties waren dezelfde waarheid in twee richtingen (`has_part` en `part_of`, of `related_to` van beide kanten).
- Twee relaties (bevalling en geboorte) hebben als type de tekst `None`. De meting meldt dit nu; Kevin herstelt het zelf.
- Types `property_of` en `used_for` bestonden in de data maar hadden geen kleur of naam.
- De graaf tekent per woord, niet per betekenis: `trap` en `licht` voegen alle betekenissen samen. Dit bevestigt de eerder opgemerkte foute `part_of fiets` bij `licht`.

**Live bevestigd (21 oktober 2026):** `toon graaf van fiets` (16 woorden bij het openen), `hoe zijn fiets en auto verbonden` (2 stappen, pad rood in de pagina) en `graaf statistieken`.

**Tests:** 110 nieuwe (zie `nova_state.md`, testsectie). Volledige suite: 2601 tests, 2600 groen, 1 overgeslagen.

**Lessen:**
- Bij een visueel resultaat eerst een voorbeeld laten zien voor je verder bouwt; de eerste versie voldeed niet aan wat Kevin voor ogen had.
- Alles testen in een echte browser (hier een headless Chromium met WebGL) vóór het opleveren; zo kwamen fouten in de labels en het zijpaneel aan het licht.
- Een data-fout (`None` als type) valt pas op als je de data zichtbaar maakt; de meting hoort daarom ook die controle te doen.

**Help en Layer 7-label (22 oktober 2026):** `help graaf` (nieuw `topics/graaf.py`, registratie in `help.py`, verwijzingen in `help` en `help semantic`) en vier labels in `emergence_engine.py`; 5 nieuwe tests (`test_help_graaf.py`). Live bevestigd.

**Nog open:** niets meer; de `None`-relaties zijn hersteld en de graaf per betekenis kwam in 13.5 (zie hieronder).

## ✅ Semantic Fase 13, vervolg: pagina v2, overzicht en `open_html` (22 oktober 2026)

Kevin liet een screenshot zien van een donker graafdashboard (AI Workshop OS) met de vraag of het er zo uit zou moeten zien. De graaf-kant daarvan is symbolisch haalbaar en is gebouwd; de chatbol met taalmodel in dat voorbeeld is bewust NIET gebouwd (voor Nova zou dat een symbolische chat via een live verbinding zijn, een apart en groter stuk).

**Pagina v2 (`graph_render_3d.py`, `graph_data.py`):** donker thema, linkerpaneel (zoeken, inspector, meest verbonden, pad, krachtschuifjes, relatietypes), rechterpaneel met groepen en aantallen, focus-dimming bij klikken, labels bij hubs, "Alles in beeld". `centrum=None` geeft het overzicht met alle woorden die relaties hebben (687 van 701). Nieuw `graph_data.gemeenschappen()`: Louvain via NetworkX met vaste seed, groepsnaam is het best verbonden woord; zonder NetworkX geen kleuren maar wel een werkende pagina. Een fout onderweg: `d3ReheatSimulation` voor de eerste digest gaf een 'tick'-fout en de graaf bleef leeg; opgelost door de krachten in `try/catch` en met `setTimeout` te starten.

**Commando:** `toon de hele kennisgraaf` (event `intent_graph_all`, topic `graaf_alles`, bestand `alles_3d.html`).

**`open_html`:** zie `nova_state.md` (sectie Semantic Fase 13). Gzip + base64 omdat de pagina ruim 1 MB is en WebSockets standaard 1 MB toelaat; `client_bridge.py` onveranderd. Veiligheid op de laptop: vaste map, gezuiverde naam, maximum 20 MB uitgepakt, doctype-controle.

**Live bevestigd (22 oktober 2026):** `alles_3d.html` geopend en bekeken door Kevin ("het nu al top"). Kevin testte met beide krachtschuifjes helemaal open: dan wordt de graaf uitgerekt en lijken de punten klein; dat is geen fout. `open_html` ook live bevestigd: `toon de hele kennisgraaf` opende de pagina op de laptop.

**Tests:** zie `nova_state.md`. Suite vóór open_html: 2615 tests, 2614 groen, 1 overgeslagen; daarna 2644 tests, 2643 groen, 1 overgeslagen.

**Les:** een instelling die in een screenshot vreemd lijkt (hier de schuifjes) eerst navragen voordat je het ontwerp aanpast.

## ✅ Semantic Fase 13, 13.5: vertakking per betekenis (24 oktober 2026)

**Aanleiding:** Kevin vroeg of woorden met meerdere betekenissen als een vertakking getoond konden worden. De graaf tekende per woord, waardoor bv. `trap` (pedaal / trap in huis) en `licht` (fietslicht / oog) in 1 bolletje samenvielen.

**Wat er kwam (100% symbolisch, geen ML):**
- `graph_data.py`: `vertakte_woorden()`, `volledige_graaf(..., per_betekenis=False)` en de statistieken tonen hoeveel woorden meerdere betekenissen hebben.
- `graph_render.py`: label en omgekeerd label voor het nieuwe relatietype `betekenis` (stam naar tak).
- `graph_render_3d.py`: `per_betekenis=True` in de 3D-pagina. Stam plus een tak per betekenis (bv. "trap 1"), eigen takkleur, aangepaste teltekst en inspectorhints.
- Padzoeken slaat `betekenis`-verbindingen over, dus een pad loopt nooit via de stam.
- De pad-pagina uit de chat (`graaf pad`) blijft op woordniveau (`per_betekenis=False`).
- De kleine lijsten "Meest verbonden" (links) en "Groepen" (rechts) zijn op verzoek van Kevin verborgen met `display:none`; terugzetten kan door dat attribuut weg te halen.
- `requirements.txt`: `networkx==3.6.1` (in plaats van 3.7).

**Regel voor relaties:** een relatie hangt aan de tak waar ze is opgeslagen. Staat ze alleen aan de andere kant, dan weet Nova niet welke betekenis bedoeld is en blijft ze aan de stam.

**Resultaat op Kevins data (24 oktober 2026):** 843 woorden, 868 betekenissen, 19 woorden met meerdere niet-afgewezen betekenissen (42 takken), 0 relaties met type `None`.

**Tests:** 17 bij voor de vertakking (11 data, 5 render, 1 commando's) en 5 voor `help graaf`. Suite: 2666 tests, 2665 groen, 1 overgeslagen.

**Les:** (1) vraag eerst na wanneer iets in een screenshot vreemd lijkt, voordat je het ontwerp aanpast; (2) meet op Kevins huidige `concepts.json`, niet op oude data uit de testomgeving; (3) pin een bibliotheekversie op de versie die in de container draait (`pip list`), niet op de versie van de testomgeving.

## ✅ Punt 32 — WebSocket-authenticatie en auditlog voor de laptopverbinding (24 oktober 2026)

**Aanleiding:** externe code-review (19 september 2026), bevestigd door de Atlas-review (28 september 2026). `client_bridge.py` luisterde op `0.0.0.0:8765` zonder authenticatie, terwijl battleserver sinds Deel A en Onderdeel 5 zelf `open_app`/`close_app`/`open_url`/`open_html` naar de laptop stuurt.

**Wat er kwam (100% symbolisch, een token vergelijken, geen ML):**
- `client_bridge.py` (server): `_haal_verwacht_token()` (leest `NOVA_CLIENT_TOKEN` uit de `.env`, geen token = fail closed), `_controleer_token()` en `_sluit_wegens_weigering()`. Het eerste bericht van elke nieuwe verbinding moet `{"type": "auth", "token": "..."}` zijn en binnen `AUTH_TIMEOUT_SECONDEN = 5` komen. Vergelijking met `hmac.compare_digest` op utf-8-bytes. Bij een fout of ontbrekend token sluit de server met code 1008 ("Niet toegestaan"). In `_verwerk_client` gebeurt de controle VÓÓR `_verbonden_clients += 1` en vóór `_actieve_websocket` gezet wordt, zodat een onbekende verbinding de echte laptop nooit kan verdringen. Het token wordt nergens geprint of gelogd. Bij het opstarten: `Token-controle: AAN` of een duidelijke waarschuwing.
- `nova_client.py` (laptop): `lees_token()` leest `C:\Nova_AI\client\nova_token.txt` en `main()` stuurt het als eerste bericht na het verbinden. Nieuwe aparte logger `nova_client.audit` naar `C:\Nova_AI\client\nova_audit.log` (`propagate=False`): een `ONTVANGEN`-regel per commando (in `verwerk_commando`, vóór het uitvoeren, dus ook voor geweigerde of onbekende commando's) en een `RESULTAAT`-regel per antwoord (in `_stuur_resultaat`). Hulpfunctie `_audit_details()`: app voor `open_app`/`close_app`, URL (max. 200 tekens) voor `open_url`, enkel de bestandsnaam voor `open_html` (nooit de HTML-inhoud).

**Uitrol:** eerst de laptop (de oude server print enkel `Onbekend berichttype genegeerd: 'auth'`), daarna de server en `/reboot`. Token gemaakt met `python -c "import secrets; print(secrets.token_urlsafe(32))"`; op de laptop in `nova_token.txt`, op battleserver als `NOVA_CLIENT_TOKEN=...` in de `.env`. Het token is nooit in de chat of in de code beland.

**Live bevestigd (24 oktober 2026, rond 10:33-10:36):**
- Oude server: `Onbekend berichttype genegeerd: 'auth'` (de laptop stuurt dus het token). Na `/reboot`: `Token-controle: AAN` en `Laptop-client verbonden`, zonder weigering.
- Auditlog: `open vlc` en `sluit vlc` staan er met `ONTVANGEN` en `RESULTAAT` (`ok=True`).
- Bewust fout token: server `Verbinding van ('172.17.0.1', ...) geweigerd: geen of verkeerd token.`; laptop `received 1008 (policy violation) Niet toegestaan`. Na het terugzetten van het juiste token verbindt de laptop weer.

**Tests:** `test_client_bridge_auth.py` (12). Suite: 2678 tests, 2677 groen, 1 overgeslagen (was 2666). Daarnaast een end-to-end proef in de ontwikkelomgeving met de echte `ClientBridge` op een vrije poort: zonder token (gesloten na de timeout), fout token (gesloten, niets geregistreerd), juist token (geregistreerd en `client_bridge:verbonden`).

**Les:** (1) laat een beveiligingscontrole standaard dichtgaan: ontbreekt het token op de server, dan weigert hij alles en zegt dat luid; (2) controleer VÓÓR je een verbinding registreert, anders kan een onbekende verbinding de echte laptop verdringen; (3) rol een protocolwijziging uit met de kant die het nieuwe bericht kan negeren eerst, zodat er niets wegvalt; (4) het adres in de serverlog is `172.17.0.1`, de Docker-gateway, dus niet bruikbaar om te zien wie er echt verbond; (5) in `nova_client.py` staan Windows-paden op moduleniveau, dus het auditlog laat zich niet in battleserver-tests dekken, en is live bevestigd.

**Bijvangst:** `nova_client.log` toont dat de verbinding al sinds september vaak wegvalt (`keepalive ping timeout`, `no close frame received or sent`, soms `timed out during opening handshake`). Oorzaak niet onderzocht; vastgelegd als punt 58 in `nova_state.md`.

**Nog open:** `avatar_bridge` (punt 40, poort 8766) moet hetzelfde token krijgen vóór ze live gaat.

## ✅ Punt 29 — de tone-pipeline verandert geen "?" meer in "!" (24 oktober 2026)

**Aanleiding:** live gezien op 30 september 2026: het emergence-sjabloon "Toevallig?" werd na de expressiestap "Toevallig!", waardoor een vraag een uitroep werd.

**Oorzaak:** `expression_injector.py` deed op drie plekken `text.rstrip(".!?") + "!"` (`_inject_puberal()` bij `interrupts`, `_inject_puberal()` bij `expressiveness > 0.9`, en `_inject_dramatic_flair()`). Dat haalt elk eindteken weg, ook een `?`. Dezelfde regel maakte van "Hmm..." (aarzeling) ook "Hmm!".

**Oplossing (100% symbolisch, gewone stringregels):** nieuwe hulpmethode `_maak_uitroep()`. Eindigt de tekst op `?`, `!`, `..` of `…`, dan blijft hij ongewijzigd; anders wordt een afsluitende punt (of niets) een `!`. De drie plekken roepen nu die methode aan. De `..`/`…`-regel is een bewuste uitbreiding op het punt; wie dat niet wil, haalt `"..", "…"` weg uit de `endswith(...)`.

**Tests:** `test_expression_injector_uitroep.py` (23). Suite: 2701 tests, 2700 groen, 1 overgeslagen (was 2678). Bij het oude bestand falen 17 van de 23, waarvan 5 end-to-end, dus de bug was echt gereproduceerd.

**Bewust niet aangepast:** `rstrip("!.")` bij lage `expressiveness` raakt een `?` niet. Het eerder gelaten geval `...)!` bij `get_trending()` (haakje gevolgd door een `!`) blijft zoals het was.

**Les:** een eindteken dat betekenis draagt (`?`, `...`) mag een stijlstap nooit zomaar vervangen. Kies voor een hulpfunctie op één plek in plaats van drie keer dezelfde `rstrip`, dan kan de fout niet op een vierde plek terugkomen.

## ✅ Punt 31 — prints uit andere threads breken Nova's typewriter-zin niet meer (24 oktober 2026)

**Aanleiding:** live gezien op 3 oktober 2026: `[CLIENT_BRIDGE] Laptop-client verbonden` verscheen midden in een antwoord ("...maar ik leer graag bij[CLIENT_BRIDGE]...").

**Oorzaak:** `_typewriter_lock` (Bug #30-fix) beschermt enkel tegen twee typewriter-prints tegelijk. Een gewone `print()` uit een andere module of thread (hier de WebSocket-thread van `client_bridge.py`) kent dat lock niet en print gewoon tussen de letters.

**Oplossing (100% symbolisch, geen ML):** in plaats van honderden `print()`-aanroepen in alle modules aan te passen, vervangt `main.py` bij het opstarten `sys.stdout` door een `_StdoutBewaker` (`installeer_stdout_bewaker()`, aangeroepen aan het begin van `main()`, vóór het laden van de modules). `print_nova_typewriter()` roept binnen het bestaande lock `start_blok()` aan en in een `finally` altijd `einde_blok()`. Zolang het blok open is, worden schrijfacties van ANDERE threads in een wachtrij gezet; `einde_blok()` schrijft ze in dezelfde volgorde weg, direct na de nieuwe regel van Nova's zin. De typende thread zelf wordt nooit vastgehouden. Alle andere eigenschappen (`fileno`, `isatty`, `encoding`, ...) gaan via `__getattr__` naar de echte stdout, zodat `input()` zijn terminal blijft herkennen.

**Gecontroleerd in een echte pseudo-terminal (op een kopie van `main.py`, buiten battleserver):** zonder bewaker kwam `Nova: Dit is een lang[CLIENT_BRIDGE] verbonden` / `e zin van Nova`; met bewaker bleef de zin heel en stond de melding op een eigen regel. `input()` las daarna gewoon "hallo nova" met `stdin`/`stdout` als tty.

**Tests:** `test_main_stdout_bewaker.py` (10). Suite: 2711 tests, 2710 groen, 1 overgeslagen (was 2701). Kevins eigen `test_main_typewriter_lock.py` en `test_main_achtergrond_en_response.py` bleven ongewijzigd groen.

**Live bevestiging:** nog te zien bij de eerstvolgende gelijktijdige melding (bv. de laptop die verbindt terwijl Nova praat).

**Bewust niet gedekt:** (1) de `instant`-weergave (`help`, één keer geprint) valt buiten de bewaker; (2) een melding die binnenkomt terwijl Nova op jouw invoer wacht, verschijnt nog steeds over de `Jij:`-prompt heen; (3) `stderr` (tracebacks) blijft zoals het was.

**Les:** een fout die in alle modules kan opduiken los je op één centrale plek op (hier de uitvoerstroom), niet door elke aanroep afzonderlijk aan te passen. En in pytest zet je `sys.stdout` binnen de test zelf, niet in een fixture, want pytest zet hem bij elke testfase opnieuw naar zijn eigen opvang.

### 24 oktober 2026 — Punt 47 + 48: weermeldingen via Layer 5, gladheid ook onder 0°C
- 47: `RainModule.check_proactief(nu=None, mag_spreken=None)`. `main.py` geeft `lambda: _layer5_laat_spreken_toe(loader)` mee. Layer 5 wordt enkel gevraagd als er echt iets te melden valt, hoogstens 1x per check. Bij nee (of fout) wordt er niets gepubliceerd en de "gemeld"-staat niet bijgewerkt, zodat de melding bij de volgende check opnieuw aan de beurt komt. Regen, onweer en gladheid/wind gaan alle drie door dezelfde gate (keuze van Claude, niet apart besproken).
- 48: `GLADHEID_MIN_C` in `rain.py` naar -50 (praktisch geen ondergrens); `weather.py` leest de grenzen nu uit `rain.py` (één bron).
- Tests: `test_gladheid_onder_nul.py`, `test_rain_proactief_layer5.py` (29).
- Nog niet gecontroleerd: `forecast.py` heeft mogelijk een eigen gladheidsgrens.

## ✅ Punt 47 + 48 — weermeldingen via Layer 5 en gladheid ook onder 0°C (24 oktober 2026)

**Aanleiding:** twee kandidaten uit de volgende-stappenlijst. (47) `rain.py`'s spontane meldingen (regen/sneeuw, onweer, gladheid/wind) gingen rechtstreeks naar `layer4_response`, zonder `context_manager.can_interrupt()`; enkel de ochtendsamenvatting vroeg Layer 5. (48) Het gladheidsvenster was 0 tot 2°C met neerslag: bij echte vorst (onder 0) ontbrak gladheid dus juist.

**Haalbaarheid:** puur symbolisch (drempels en een aanroep van een bestaande functie).

**Wat:**
- `rain.py`: `check_proactief(nu=None, mag_spreken=None)`. `main.py` geeft `lambda: _layer5_laat_spreken_toe(loader)` mee. Layer 5 wordt enkel gevraagd als er echt iets te melden valt, hoogstens 1x per check (resultaat onthouden), en een fout in die vraag betekent "niet spreken". Alle drie de soorten gaan door dezelfde gate (keuze van Claude, niet apart besproken; makkelijk te versmallen).
- Belangrijkste detail: `beslis_proactief/onweer/gevaar` zetten "gemeld" al op True zodra ze een zin teruggeven. De nieuwe staat wordt daarom pas overgenomen als de melding ook echt wordt gepubliceerd. Zegt Layer 5 nee, dan blijft de melding in behandeling en komt ze bij de volgende check (5 min later) opnieuw aan bod zolang ze binnen haar venster valt. Anders zou een geblokkeerde melding voorgoed verloren zijn.
- Gladheid: `GLADHEID_MIN_C` in `rain.py` van 0 naar -50 (praktisch geen ondergrens); `weather.py` leest `GLADHEID_MIN_C/MAX_C` nu uit `rain.py`, zodat "nu" (weather) en "straks" (rain) niet uit elkaar kunnen lopen. Droge kou blijft geen gladheid.
- `main.py`: de aanroep in `achtergrond_loop` geeft de Layer 5-vraag mee.

**Tests:** `test_gladheid_onder_nul.py` (19), `test_rain_proactief_layer5.py` (10). Twee bestaande tests verwachtten nog de oude grens en zijn bijgewerkt: `test_rain_vooruit.py::test_is_glad` (-0,1°C is nu glad; vorst met en zonder neerslag erbij) en het scenario `net_onder_gladheidsgrens` in `test_weerwaarschuwing.py`. Suite: 2755 tests, 2754 groen, 1 overgeslagen.

**Live niet bevestigd:** gladheid onder 0 vraagt echte vorst met neerslag; de Layer 5-gate een echte melding terwijl Kevin weg is.

**Niet onderzocht:** `forecast.py` kan een eigen gladheidsgrens hebben; en of `can_interrupt()` False geeft als de laptop vergrendeld is (`context_manager.py` niet gezien).

**Les:** (1) bij een "beslis"-functie die haar eigen staat bijwerkt, de staat pas overnemen als de actie ook echt gebeurt, anders gaat een uitgestelde melding verloren; (2) een grens die op twee plaatsen staat hoort op één plek te leven; (3) een nieuwe fix die een regel verandert kan oude tests breken die dat gedrag vastlegden; dat is geen fout van die tests, maar ze moeten bewust worden bijgewerkt.

## ✅ Bug #47, #48 en #49 — weerleggingen blijven weerlegd (24 oktober 2026)

**Bug #47 (weerleg-omweg via de placeholder):** `TeachEngine.teach()` en `wikipedia_teacher._teach_word()` roepen eerst `upgrade_unknown_sense()` aan, en die controleerde geen weerlegde sense; de rejected-guard zat enkel in `add_sense()`. Heeft een woord een `unknown`-placeholder (bv. via `auto_learn`), dan werd die meteen de weerlegde definitie als `confirmed`, zonder reactivatievraag. Fix in `semantic.py`: `upgrade_unknown_sense()` geeft bij dezelfde, afgewezen definitie hetzelfde `blocked: rejected`-signaal als `add_sense()`; `teach()` geeft dat door (zo handelt `SemanticConceptsModule.teach()` het af: vraag aan Kevin bij bron `user`, enkel melding bij andere bronnen), en `_teach_word()` meldt het.

**Bug #48 (Wikipedia-refresh):** grotendeels al opgelost op 17 oktober (Fase 11.3-fix: bevestigde sense met rust laten, bestaande relaties inclusief weerlegde en bevestigde bewaren). De beschrijving in `nova_state.md` liep achter. Wat nog ontbrak: een audit-entry. Nu schrijft elke refresh een `wikipedia_refresh`-entry in de `audit_log` (oude definitie, oude status, nieuwe relaties). Eerste versie gebruikte `sense_engine._audit_sense()`, maar vier bestaande tests in `test_wikipedia_relaties_behouden.py` gebruiken een nep-semantic zonder `sense_engine`; daarom schrijft de code de entry nu rechtstreeks in `concept["audit_log"]`.

**Bug #49 (valse bevestiging):** `RelationFlowEngine.handle_confirm()` negeerde de return van `add_relation()`. Nu meldt Nova bij `False` eerlijk wat er aan de hand is, via de nieuwe `_tekst_niet_opgeslagen()`: "Dat wist ik al" (relatie bestond), "Ik had eerder al afgewezen dat ..." (relatie bestond als `rejected`; dit tweede geval viel voorheen ook onder de valse bevestiging) of "Dat lukte niet" (sense niet gevonden).

**Tests:** `test_bugs_47_48_49.py` (13). Zonder de fixes falen er 7. Suite: 2755 tests, 2754 groen, 1 overgeslagen.

**Bewust niet gebouwd:** een reactivatievraag voor weerlegde relaties (die bestaat enkel voor senses). Nova zegt nu eerlijk dat ze het niet heeft opgeslagen, maar zo'n relatie is via chat niet terug te halen.

**Live niet bevestigd.** Een proef voor #47: een woord met een `unknown`-placeholder (via `auto_learn`), een definitie weerleggen, dezelfde definitie opnieuw typen; Nova moet dan de heractivatievraag stellen in plaats van stil te bevestigen.

**Les:** (1) bij een "bescherming" die op één pad zit, alle paden naar dezelfde schrijfactie nalopen; (2) de documentatie van een bug kan achterlopen op de code: eerst de code lezen voor je een bug "oplost"; (3) nieuwe code in een bestaande module mag niet meer methodes van het object aannemen dan bestaande tests leveren, anders breken ze op een nep-object.

---

## ✅ Bug #31 + punt 10 (deels) — Nederlandse rekenzinnen werken (25 oktober 2026)

**Bug #31** ("wat is drie plus vijf" ging naar Wikipedia). De oorzaak in de oude bugbeschrijving (volgorde van `detect_definition()` en `detect_math()`) klopte niet: `detect_math()` staat in de tabel al vóór de definitie. Echte oorzaak: `detect_math()` herkende een zin zonder operator-symbool niet als som, waarna de zin naar de definitie-route doorviel. Bijvangst: ook "wat is 3+5", "hoeveel is 3 + 5" en "bereken 3+5" gaven "Ongeldige expressie", omdat `math.py` de inleidende woorden meekreeg. De omweg "hoeveel is X" werkte dus nooit echt.

**Oplossing (puur symbolisch, geen ML):**
- Nieuw: `core/rekenwoorden.py` met `vertaal_rekenzin()` en `getalwoord_naar_int()`. Opzoektabellen voor getalwoorden (nul t/m 999.999, ook "tweeëntwintig" en "tweeduizend vijfhonderd") en operatiewoorden (plus, min/minus, maal/keer, gedeeld door, tot de macht), plus een strikte "alles of niets"-grammatica. Lukt het niet om de hele zin te lezen, dan komt er `None` terug en loopt de routing ongewijzigd verder.
- `intent_router.py`: defensieve import bovenaan en een hook aan het begin van `detect_math()` die een schone expressie ("3 + 5") naar `math.py` stuurt via `intent_math`.
- `tests/test_rekenwoorden.py`: 75 tests. Teststand 2755 → 2830 (2829 groen, 1 overgeslagen).

**Live bevestigd:** "wat is drie plus vijf" → 3 + 5 = 8; "hoeveel is twintig gedeeld door vier" → 20 / 4 = 5; "wat is 3+5" → 8; "wat is een hond" blijft een definitie.

**Bug #35** ("wat is er gebeurd op 9/11") bleek al opgelost: `on_this_day` staat in de routing vóór `math`. Live bevestigd met "wat is er gebeurt op 9/11". Bekende grens: "wat is 9/11" zonder datumwoord wordt een deling (9 / 11 = 0,818…).

**Punt 10 blijft deels open:** vergelijkingen oplossen via natuurlijke taal, haakjes en "de som van …", komma-getallen in woorden.

---

## ✅ Bug #46 — EventBus roept een handler niet meer dubbel aan (25 oktober 2026)

**Probleem:** `EventBus.publish()` riep `handler(data, event_type)` aan en bij een `TypeError` meteen daarna `handler(data)`. Dat was bedoeld voor handlers met 1 of 2 argumenten, maar een echte `TypeError` ín een handler liet die handler half dubbel draaien (gevolgd door een misleidende "missing argument"-melding die de echte fout verborg). Bewezen met een handler `def kapot(data, naam=None)`: die draaide in de oude logica 2 keer.

**Oplossing (`core/event_bus.py`):**
- Bij het eerste gebruik van een handler bepaalt `inspect.signature()` of hij 1 of 2 argumenten neemt (`*args` en 2+ positionele parameters → 2, anders 1; onbekende handtekening → 2). Het resultaat wordt per handler onthouden en de handler wordt altijd precies één keer aangeroepen.
- **Gedragswijziging:** een fout in een handler stopt `publish()` niet meer. De fout wordt gelogd in `logs/handler_fouten.log` (met traceback), bewaard in `bus.fouten` (laatste 50, voor een toekomstig "laatste fouten"-commando), gemeld als `[EVENTBUS] Fout in handler ...` en de traceback blijft in de console. De andere handlers draaien gewoon door. Het vangnet in de hoofdloop van `main.py` blijft bestaan voor fouten buiten de bus.
- `publish()` loopt over een kopie van de handlerlijst, zodat een handler zich tijdens het publiceren veilig kan afmelden.
- `tests/test_event_bus_bug46.py`: 12 tests. `tests/test_bug36_kapotte_invoer.py::test_hoofdloop_overleeft_fout_in_een_module` aangepast (de fout wordt nu eerder, door de bus, gemeld; de test schrijft niet meer in het echte logbestand).
- Teststand 2830 → 2842 (2841 groen, 1 overgeslagen).

**Open vervolgidee:** commando "laatste fouten" waarmee Nova `bus.fouten` toont. Een spontane melding vraagt een lusbeveiliging, omdat de melding zelf een event is.

---

## ✅ Foutenlogboek: Nova leest haar eigen fouten en meldt ze (25 oktober 2026)

**Vervolg op bug #46.** De EventBus logt fouten in handlers sinds die bug naar `logs/handler_fouten.log`. Nova kan dat nu zelf inlezen en vertellen.

- **`modules/context/handler_fouten.py` (nieuw).** `lees_logbestand()` (leest enkel de laatste 200 KB, onleesbaar of afwezig → lege lijst), `groepeer()` (zelfde onderdeel + event + fout samenvoegen), `maak_overzicht()` (kop met aantal en laatste tijdstip, max. 5 regels, "(2x)"), en `HandlerFoutenModule` met `on_fouten`, `on_wissen` en `check_nieuwe_fouten()`.
- **Lus-beveiliging.** De melding gaat zelf via de EventBus; faalt die route, dan zou elke melding een nieuwe fout veroorzaken. Daarom: minstens 10 minuten tussen twee meldingen (nieuwe fouten worden gebundeld) en dezelfde fout wordt 1 uur lang niet opnieuw gemeld. Getest met een bewust kapotte meldingsroute (hoogstens 4 meldingen in ruim 2 uur).
- **`core/event_bus.py`:** `fout_teller` (telt alle fouten, ook die uit de deque van 50 vallen) en logrotatie boven 1 MB (`handler_fouten.log.1`).
- **`core/intent_router.py`:** `detect_handler_fouten()` met strikte, volledige zinnen ("laatste fouten", "zijn er fouten", "heb je fouten gehad", "wis de fouten", ...). Een gewone zin als "ik maak veel fouten" wordt niet gekaapt. Geen topic-event (technisch commando, geen gespreksonderwerp voor Layer 2). Stap 0B in `route()`, direct na `/reboot`.
- **`main.py`:** `FOUTEN_CHECK_INTERVAL_MINUTEN = 2` en een check in `achtergrond_loop()`.
- **Gevonden bij het live testen:** de eerste versie stond in `modules/debug/` en werd nooit geladen, omdat `module_loader.py` die map overslaat (`if group == "debug": continue`). Het bestand staat nu in `modules/context/`; een test bewaakt dit. Bijvangst: tests die een module rechtstreeks aanmaken kunnen niet zien of de lader haar vindt.
- **Tests:** `tests/test_handler_fouten.py` (49 tests). Teststand 2842 → 2891 (2890 groen, 1 overgeslagen).

**Open vervolgideeën:** stille uren (zoals bij regen, 23:00 tot 07:00) en de Layer 5-"mag nu spreken"-check voor de spontane melding; een echte test van `module_loader.py` zelf.

---

## ✅ identity_state.json — dode velden onderzocht en beslist (22 augustus 2026, afgesloten 25 oktober 2026)

Vervolg op de overstimulation_level-sync-bug (zie #28). Ditmaal VOLLEDIG geverifieerd tegen de echte broncode (`personality_engine.py`, `behavior_modifiers.py`), niet enkel een vermoeden — zelfde controlepatroon als de `identity.json`-correctie van 1 augustus 2026.

**Herkomst van de velden (vastgesteld 25 oktober 2026):** `identity_state.json` komt uit Fase 2 van de identity-roadmap ("Personality Engine") en is oorspronkelijk door Copilot opgezet, als een ontwerp op voorhand van wat een levendige persoonlijkheid zou kunnen bijhouden. Anders dan `traits.json` en `identity.json` (herzien op 17 juli 2026) is dit bestand nooit inhoudelijk herzien. De velden zijn dus niet ontstaan omdat een module ze nodig had, vandaar de vele velden zonder lezer of schrijver. Wel in gebruik: stemming, energie, overprikkeling en dramatische flair.

**Beslissing: velden blijven staan in `identity_state.json` (geen opruiming), intentie hier vastgelegd i.p.v. in het JSON-bestand zelf.** Reden: `identity_state.json` blijft zo puur "wat Nova nu is", zonder documentatie-ruis ertussen.

**Bevestigd dood, blijft dood:**
- `current_focus`, `emotional_tone`, `emotional_history`, `mood_shift_tendency`, `puberaal_traits_active` — losse velden zonder aanwijsbare toekomstige aanroeper. Geen bouwplan.
- `interaction_state` (hele object) — `kevin_priority`/`others_priority` lopen vooruit op een "Nova praat met meerdere mensen"-scenario dat nog niet bestaat. Blijft dood tot die usecase zich aandient.
- `energy_dynamics` (hele object) — `apply_energy_modulation()` gebruikt hardcoded `0.5/0.2/0.3`-gewichten in `behavior_modifiers.py`, niet dit object. Bewust NIET aangesloten: dit zou een net gefixte, kwetsbare berekening (de 1.2-gewichtenbug en de tussentijdse-clamp-bug, 17 juli 2026) opnieuw openbreken voor beperkte winst.
- `safety_state` (hele object) — veiligheidsflags (`romantic_filter_active`, `dependency_filter_active`, ...). Bewust NIET als opruim-bijvangst aangesloten; als die ooit echt afgedwongen moeten worden, verdient dat een eigen, doordacht traject.

**Bevestigd dood, maar met een aannemelijke toekomstige aanroeper (indien Kevin ooit kiest te bouwen):**
- `context_flags` (`is_in_deep_conversation`, `is_processing_complexity`, `is_excited`, `is_confused`, `is_focused`) — zou een pure afleiding kunnen zijn van bestaande data (`current_mood`, `overstimulation_level`, `emotion_engine.state`), zodat andere modules één boolean checken i.p.v. zelf drempelwaarden te herhalen. Lage bouwmoeite, geen nieuwe input nodig, 100% symbolisch.
- `focus_dynamics` (`hyperfocus_active`, `hyperfocus_strength`, `task_switch_speed`) — zou kunnen aansluiten op Layer 5 activity/focus-detection (`activity_started:*`), als spiegeling naar `identity_state.json`, vergelijkbaar met `overstimulation_level`. 100% symbolisch.
- Geen van beide gebouwd. **Besluit 25 oktober 2026:** pas bouwen als er een concrete usecase is. Zonder aanroeper zou het enkel een nieuw veld zijn dat niemand leest.

**Niet in de oorspronkelijke lijst, deels mogelijk dood, NIET onderzocht:** `behavior_modulation_state.mirroring_intensity` en `behavior_modulation_state.adapt_energy_to_context` (enkel `chaotic_variability_state` daarbinnen wordt bevestigd gebruikt door `personality_engine.py`). Apart te bekijken indien relevant.

**Les:** bij twijfel of een veld dood is, altijd de echte broncode van de enige lezer/schrijver controleren (hier `personality_engine.py` + `behavior_modifiers.py`) vóór een conclusie of beslissing vast te leggen — niet enkel op basis van het databestand zelf redeneren.

---

## ✅ Hypothetisch redeneren: tijdelijke aannames (Taal & Redeneerlimieten idee 4, 25 oktober 2026)

**Doel:** "stel dat een hond een meubel is" laat Nova binnen die aanname redeneren, zonder dat de echte kennis verandert. 100% symbolisch.

- **`modules/knowledge/hypothese.py` (nieuw).** Aannames (is_a, part_of, causes) staan enkel in RAM. Maximaal 5, verval na 10 minuten. Onderwerp moet een bekend concept zijn. Een aanname die al waar is, een dubbele of een cirkel wordt geweigerd.
- **`core/semantic.py`:** `RelationEngine.get_relations()` is hernoemd naar `_get_relations_echt()`. Het nieuwe `get_relations()` voegt de extra relaties uit de klasse-variabele `overlay` toe. Omdat alle redeneerfuncties via `get_relations()` lezen, hoefde er verder niets aangepast.
- **Isolatie.** De aannames zijn enkel zichtbaar tussen `betreed_beurt()` en `verlaat_beurt()` (in `route()`), per thread (`threading.local`). De achtergrond-thread van `contradiction_checker.py` ziet ze nooit. `concepts.json` wordt nooit geschreven (getest).
- **`core/intent_router.py`:** `route()` is een wrapper rond `_route_intern()`. Nieuwe stap 2E2 en `detect_hypothese()` met patronen voor stel/veronderstel/neem aan, gevolgvragen, tonen en wissen. part_of-patronen staan vóór is_a. Gevolgvragen worden alleen opgepikt als er aannames zijn.
- **Afwijkingen van het ontwerp.** "vergeet de aanname" kan niet, want `vergeet` wordt door stap 2B (handle_preference) opgevangen; gebruik "wis de aannames". De "let op"-melding komt na het antwoord, niet ervoor. Ze is voorzichtig ("kan ... gebruikt hebben") en verschijnt ook als je naar het onderwerp van een aanname vraagt zonder dat het antwoord ervan afhangt.
- **Live bevestigd:** "ja" binnen de aanname, botsing met "dier" gemeld, na wissen weer "nee", `concepts.json` ongewijzigd. Dit bewijst dat de EventBus handlers synchroon in dezelfde thread uitvoert.
- **Tests:** `tests/test_hypothese.py` (32 tests). Teststand 2891 → 2923 (2922 groen, 1 overgeslagen). Een eerste testopzet had per ongeluk de echte `ConceptStore` kunnen raken (verkeerde parameternaam); de fixture gebruikt nu `concepts_file=` en `log_file=` op tmp_path.

**Open:** Layer 7-label voor topic `hypothese` in `emergence_engine.py`, en de `help`-tekst. Beperkingen v1: alleen toevoegen (niet ontkennen), `related_to`, vergelijken en onzekerheid zien de aannames niet.

---

## ✅ Case-based reasoning: terugblikken op eerdere vragen (Taal & Redeneerlimieten idee 3, 25 oktober 2026)

**Doel:** Nova gebruikt Layer 0 actief als vergelijkingsmateriaal: "Je vroeg dit eerder al, gisteren. Toen antwoordde ik hetzelfde." Daarmee zijn alle vier ideeën uit `taal_en_redeneerlimieten_roadmap.md` afgerond (1+2 op 22 augustus, 4 en 3 op 25 oktober). 100% symbolisch, geen ML of embeddings.

- **`modules/knowledge/case_herinnering.py` (nieuw).** Zoekt vergelijkbare vragen, vergelijkt Nova's toenmalige antwoord (het eerstvolgende `chat_response` binnen 60 seconden) met het huidige, en meldt het na het antwoord tussen haakjes. Beperkingen om irritatie te voorkomen: oude vraag minstens 1 uur oud, per onderwerp 1 keer per dag, stil onder een tijdelijke aanname, aan/uit via chat.
- **Bewust niet `memory.find_similar()`:** die vergelijkt tekens met de volledige JSON van alle eventsoorten, dus vooral ruis. In plaats daarvan een eigen SELECT op `raw_user_message` over `interactions`, `interactions_old` en de gzip-archieven (gecachet tot de bestanden veranderen).
- **`core/intent_router.py`:** `route()` is een wrapper die nu elke "beurt-module" (hypothese en case_herinnering) in- en uitmeldt; nieuwe stap 2E3 en `detect_case_herinnering()`. Het automatische deel heeft geen routerwijziging nodig: de module luistert zelf op de kennis-intents.
- **Gevonden door de tests op de echte omgeving:** `core/nl_stopwoorden.py` bevat "geen". Daardoor gold "is een hond geen dier" als dezelfde vraag als "is een hond een dier". Ontkenningen (niet, geen, nooit, niets, niks) worden nu nooit meer weggefilterd, met een test die de echte lijst nabootst. Les: een nep-stopwoordenlijst in de testomgeving verbergt zulke fouten.
- **Gevonden door de live test:** een oude STELLING ("een hond is een dier") werd als "je vroeg" gemeld, met Nova's toenmalige bevestigingsvraag als "antwoord". Nu herkent `is_vraag()` (vraagteken of vraagwoord/werkwoord vooraan, want Kevin typt het vraagteken vaak niet) het verschil: "Je zei eerder al iets vergelijkbaars".
- **Live bevestigd:** terugblik na een herhaalde vraag, "heb ik dit al eens gevraagd", "wanneer vroeg ik dat laatst", uit en aan, en geen tweede melding binnen dezelfde dag, ook niet na een herstart.
- **Tests:** `tests/test_case_herinnering.py` (48 tests), echte `MemoryModule` in een tijdelijke map. Teststand 2923 → 2971 (2970 groen, 1 overgeslagen).
- **Projectstructuur in `nova_state.md` bijgewerkt** (25 oktober 2026): `hypothese.py`, `case_herinnering.py`, `handler_fouten.py`, `rekenwoorden.py`, help-topics `graaf` en `semantic`, en de nieuwe data- en logbestanden stonden nog niet in de boom.

**Afgewerkt (25 oktober 2026, later die dag):** Layer 7-labels `hypothese` ("wat-als-vragen") en `terugblik` ("terugblikken op eerdere vragen") in `_topic_naam_labels`; nieuwe secties "WAT ALS" en "TERUGBLIKKEN" in `help semantic` en regels in `help` (algemeen) met de twee patronen-regels. 22 nieuwe tests (`test_emergence_hypothese_labels.py`, `test_help_hypothese_terugblik.py`, die bewaakt dat elke zin in de help ook echt herkend wordt). Teststand 2971 → 2993. **Beperking:** alleen Kevins eigen berichten (`raw_user_message`) worden vergeleken, geen Layer 2-patronen.

## ✅ Synoniem-zinsvormen: "ander woord voor" en "het synoniem van" (26 oktober 2026)

**Aanleiding:** de eerste run van de Nova-benchmark liet zien dat "wat is een ander woord voor zus" werd behandeld als definitievraag over het hele zinsdeel ("ander woord voor zus", dus ook een Wikipedia-opzoeking). "Wat is het synoniem van X" werkte evenmin.

**Wat er kwam (100% symbolisch, een lijst met zinsvormen uitbreiden):** in `intent_router.py` krijgen de synoniem-prefixen in `detect_definition()` en in `_SEMANTISCHE_VRAAG_PREFIXEN` drie extra vormen: `wat is het synoniem van `, `wat is een ander woord voor `, `ander woord voor `. Daardoor komt ook `intent_synonym` uit, en wordt "wat is een ander woord voor tijd" niet als klokvraag gelezen.

**Tests:** `tests/test_intent_router_synoniem_zinsvormen.py` (11). Teststand 2993 → 3004 (3003 groen, 1 overgeslagen).

**Live bevestigd (26 oktober 2026):** "wat is een ander woord voor zus" → "Synoniemen van 'zus': zuster."; "wat is het synoniem van kunstmatige intelligentie" → "Synoniemen van 'kunstmatige intelligentie': ai."

## ✅ Nova-benchmark, niveau 1 (routing) en niveau 2 (antwoord), met nulmeting (26 oktober 2026)

**Aanleiding:** een beoordeling van buitenaf zei dat groene tests niet bewijzen dat Nova goed antwoordt op vragen die niet vooraf bedacht zijn. pytest meet of de code doet wat Kevin bedacht; de benchmark meet wat Nova echt antwoordt. 100% symbolisch, geen ML.

**Wat er kwam:** `tools/run_benchmark.py` en `tests/benchmark/benchmark_cases.json` (29 cases in 11 categorieën). Niveau 1 stuurt elke vraag door `IntentRouter.route()` en kijkt welke events ze publiceert. Niveau 2 bouwt een mini-Nova (echte `EventBus`, `SemanticConceptsModule`, `ChatModule`, `IntentRouter`; geen `ModuleLoader`) en vangt het antwoord op uit `chat_response`/`layer4_response`. Veiligheid: tijdelijke kopie van het project, stop als modules of `CONCEPTS_FILE` buiten de kopie liggen, `concepts.json` per vraag teruggezet, hash-controle van de echte `data/concepts.json`, netwerk uit, tijdslimiet van 20 s per vraag, handler-fouten uit de EventBus als fout gemeld. Resultaten komen in `data/benchmark_resultaten.jsonl`.

**Nulmeting niveau 2:** 29 cases, 21 geslaagd, 8 gefaald (72%). Gevonden gaten: (1) bank, tafel en python noemen enkel de eerste betekenis; (2) een afgewezen feit krijgt hetzelfde antwoord als een onbekend feit; (3) de bewering "een hond is een meubel" krijgt "mag ik onthouden?" zonder verwijzing naar de eerdere afwijzing; (4) bij een onbekend woord zegt Nova niet dat ze het niet kent; (5) percentages worden niet herkend. Ook gevonden en meteen opgelost: de synoniem-zinsvormen (zie hierboven). Zie "Volgende stappen" 59 t/m 63.

**Gefixt tijdens het bouwen:** de runner verzamelde eerst alle tekstvelden van een event, waardoor het veld `source` ("semantic") in het gemeten antwoord kwam; nu enkel het veld `text`.

**Beperkingen:** antwoorden van `math`, `time`, `holiday`, `calendar`, `weather` en `greeting` zijn nog niet meetbaar in de mini-Nova; dat is niveau 3 (punt 62). De runner heeft zelf nog geen pytest.

## ✅ Semantic Fase 12, stap 2e — wachtrij in rondes doorgewerkt, help-blok en router-kleuren (27 oktober 2026)

**Wachtrij in rondes.** De wachtrij gebruikt elk woord hooguit één keer per ronde. Na een ronde komen de tweede keuzes van die woorden naar boven en begint er dus een nieuwe ronde, met weer hoge scores (0,80 en meer). Dat is geen herstart: de eerder gekoppelde en afgewezen paren staan vast in `concepts.json`. Ook nieuw aangeleerde concepten leveren nieuwe paren op. Op 27 oktober telde de wachtrij 286 paren bij 1108 concepten.

**Resultaat tot nu toe** (bron `embedding`, volgens `concepts.json` van 27 oktober): 181 gekoppeld en 126 afgewezen. De opbrengst is van batch tot batch zeer wisselend, van 1 tot 7 bruikbare paren op 8. Tweede keuzes zijn vaker broertjes of lichaamsdelen die dicht bij elkaar liggen en die al via een bovenwoord verbonden zijn.

**Lessen:**
- De score zegt niets over HOE twee woorden bij elkaar horen; daarom altijd zelf het type kiezen (`koppel 4 als soort omgekeerd`).
- Homoniemen zijn de valkuil: "stof" (weefsel) en "stofzuiger" (zuigt stof) of "ei" (dierlijk ei) en "eicel". Nova vergelijkt de eerste betekenis.
- Een hogere drempel helpt niet tegen lage opbrengst: de wachtrij toont al de hoogste scores eerst.

**`help semantic`.** Nieuwe sectie "GELIJKENISSEN" met `zoek gelijkenissen voor X`, `gelijkenissen overlopen`, `volgende gelijkenissen`, `koppel`, `negeer` en `maak ongedaan`.

**Router-kleuren.** De regels van de gelijkenis-, graaf-, uncertainty- en kennis-routes in `intent_router.py` printten kleurloos; nu `dbg(f"{C_BLUE}→ ...{C_RESET}")`, zoals de oudere routes. Alleen de weergave in de logs veranderde.

**Open:** nog ongeveer 240 paren in de wachtrij; datapunten voor Kevin: `licht` heeft een foute `part_of fiets`, `grote massa ijs` lijkt dubbel met gletsjer/ijsmassa, het concept `metaal` ontbreekt en instrument/muziekinstrument zijn mogelijk dubbel.

## ✅ Bi-temporele voorkeuren + Layer 7-insight `voorkeur_verandering` (27 oktober 2026)

Punt 9 uit "Volgende stappen" afgerond. Zie `nova_state.md`, sectie "Bi-temporele voorkeuren", voor de werking.

**Ontwerpkeuzes (met Kevin):** `valid_from = null` voor bestaande data (geen nepdatum); `vergeet:` beëindigt standaard, apart commando `wis definitief:` wist echt (zelfde tweeniveau-idee als tombstone/hard_delete in `semantic.py`); oude versies in een aparte `historiek`-sleutel i.p.v. tussen de actuele voorkeuren, zodat bestaande lezers niets hoeven te weten; `sense_voorkeuren` ongemoeid; Layer 7 meteen meegenomen.

**Gewijzigd:** `kevin_profile.py` (v3-migratie, `_vandaag()`, `_sluit_blok_af()`, `beeindig_preference()`, `wis_definitief()`, `get_historiek()`, `get_veranderingen()`, `add_preference()` sluit oud blok af bij verandering, `remove_preference()` wist historiek, corrupt-bestand-terugval nu volledig), `intent_router.py` (`handle_preference()`: `vergeet:` beëindigt, nieuw `wis definitief:`), `emergence_engine.py` (insight-type 6 + cooldown-sleutel per woord + inhoud-vergelijking + dispatch in `reflect()`), `module_loader.py` (`kevin_profile` in `emergence_layers`).

**Bewust niet gebouwd:** "overgestapt van thee op koffie" (geen categorie-veld, zou gokken); automatische herkenning als verandering (kan ruis zijn); help-tekst voor `wis definitief:` (nog open).

**Tests:** 51 nieuw (20 + 21 + 10), volledige suite 3054 geslaagd, 1 overgeslagen. Isolatie via `monkeypatch` op `get_project_root` (geen pad-parameter in `KevinProfile`/`EmergenceEngine`) en stubs voor het profiel.

**Live bevestigd:** v3-migratie bij opstart, `vergeet:` met nieuwe bevestiging, insight "tot 27 oktober gold: je hield van thee" in `emergence`, `wis definitief:`. Het hardop-pad zelf is enkel via pytest bevestigd (in die ronde won het trending-woord op marge). Cosmetisch: de melding "niet gevonden" bij `wis definitief` op een al beëindigd woord is gefixt door eerst `_vind_woord()` te checken.

---

## ✅ Punt 7 fase 1 — rekenzinnen als echte parser + gewone taal naar formules (28 oktober 2026)

Kevin wilde wiskunde in gewone taal kunnen zeggen, ook als hij de naam van de formule niet kent ("ontbind x^2 - 4", "de grootste gemene deler van 48 en 18"). Volledig symbolisch gebouwd, geen ML of LLM.

**`core/rekenwoorden.py` (vervangen door een parser):** tokenizer, woord- en woordgroeptabel en een recursieve parser (+/-, */÷, ^ rechts-associatief, machten achter een getal). Ondersteunt haakjes (ook "haakje openen/sluiten"), "de som/het product/het verschil/het quotiënt van", komma-getallen in woorden en cijfers, procent, helft/dubbele, kwadraat en "tot de derde macht", wortel. Dubbelzinnige zinnen ("de helft van twintig plus vier") geven bewust `None`; "het verschil" wordt `abs(a - b)`; een minteken vooraan wordt niet ondersteund.

**`core/rekenfuncties.py` (nieuw):** tabel met zinssjablonen die elk naar één math.py-functie wijzen, met strenge controle van de argumenten (getallen in cijfers of woorden, formules met x/y/z/t, sin/cos/tan/log/ln/exp/sqrt/abs). Dekt vergelijkingen en stelsels, afgeleide, integraal, limiet, ontbinden, uitwerken, vereenvoudigen, nulpunten, ggd/kgv, faculteit, priemgetallen, modulo, combinaties, permutaties, statistiek, talstelsels, afronden, absolute waarde (deel 1) en vectoren, matrices, rotatiematrices, fysica, kansen, breuken, sigma, meetkundige reeks, regressie/correlatie, formule op een punt, nulpunt vanaf een startwaarde, precisie, sorteren, zoeken en levenshtein (deel 2). `vertaal_wiskundezin()` probeert eerst de sjablonen en daarna `vertaal_rekenzin()`.

**`intent_router.py`:** de import bovenaan wijst nu naar `vertaal_wiskundezin` (met terugval op `vertaal_rekenzin`); de hook in `detect_math()` is ongewijzigd. Eenhedenomrekeningen lopen ongewijzigd via `detect_conversie()`, dat vóór `detect_math()` in de tabel staat.

**Bevinding:** `rotX/rotY/rotZ` in `math.py` rekenen in radialen (de eenheid `deg` bestaat wel, maar de functies eisen een gewoon getal). De helptekst zei ten onrechte "in graden". De vertaler rekent graden zelf om (90 graden → `rotX(1.5707963267948966)`).

**Tests:** `test_rekenwoorden_parser.py` (88), `test_rekenfuncties.py` (76) en `test_rekenfuncties_uitbreiding.py` (59) nieuw; in `test_rekenwoorden.py` zijn 2 verwachtingen omgedraaid. Teststand 3054 → 3278 (3277 groen, 1 overgeslagen).

**Live bevestigd (battleserver):** rekenzinnen (som van, procent, wortel, kwadraat, verschil), vergelijking (x = 4), ontbinden, ggd (6), inproduct (32), norm (5), determinant (−2), stelsel, rotatie, kracht (3000 N), snelheid na t, projectiel, dobbelstenen (16,67%), binomiaal, kaarten (34,1158%), meetkundige reeks (31), breuken, sigma (55), correlatie, sorteren, zoeken, levenshtein en precisie.

**Help-tekst:** `modules/help/topics/math.py` aangevuld met het blok "IN GEWONE TAAL" en de rot-regel gecorrigeerd (radialen).

**Open:** complexe getallen, grafen, `dv`/`val_met_weerstand` en breuken in woorden; fase 2 (LLM als vertaler voor vrije vraagstukken, met bevestiging) staat in `nova_state.md` punt 7.

---

## ✅ Benchmark 72% → 100%: afgewezen feiten, onbekende woorden en keuzevraag bij meerdere betekenissen (30 oktober 2026)

Aanleiding: de nulmeting van `python tools/run_benchmark.py --niveau 2` (26 oktober) gaf 21 van 29 (72%). Alles hieronder is puur symbolisch, geen ML of LLM. Eindstand: 29 van 29 (100%), teststand 3301 groen + 1 overgeslagen. Er is geen verwachting in `benchmark_cases.json` aangepast om een score te halen.

**Punt 50 — afgewezen feit en onbekend woord (`afg-01`, `afg-02`, `afg-03`, `onb-02`), 72% → 90%.** In `core/semantic.py`:
- `RelationEngine.is_afgewezen(subject, relation_type, target)`: True als een relatie met die soort en dat doel op `rejected` staat.
- `ReasoningEngine.INCOMPATIBLE_GROUPS` en `SYNONIEMEN` zijn klasse-attributen geworden (voorheen lokaal in `find_contradictions()`); nieuwe hulpfuncties `_is_a_voorouders()`, `_botst_is_a()` en `_is_onbekend()`.
- `explain_is_a()` geeft bij een negatief antwoord in vaste volgorde: afgewezen → botsende categorie ("Nee, een kat is een zoogdier, en dat sluit 'vogel' uit.") → onbekend woord ("Ik ken 'X' niet, dus ik kan dat niet beoordelen.") → het oude "ik kan niet bewijzen…".
- `RelationFlowEngine.start_relation_flow()`: een bewering die eerder is afgewezen ("een hond is een meubel") krijgt "Dat heb je eerder afgewezen…" i.p.v. een nieuwe "mag ik onthouden?"-vraag.

**Punt 52 — percentages (`rek-02`).** Bleek al opgelost door punt 7 fase 1 (28 oktober); niets gewijzigd.

**Punt 51 — keuzevraag bij meerdere betekenissen (`amb-01` t/m `amb-03`), 90% → 100%.** Kevin koos: Nova vraagt welke betekenis bedoeld is.
- `core/semantic.py` (`SemanticConceptsModule`): `pending_definitie_keuze`, `get_betekenis_keuzes()`, `start_definitie_keuze()`, `handle_definitie_keuze()`. Geen vraag bij één echte betekenis, bij een signaalwoord in de zin (`detect_sense`), bij een ingestelde voorkeur (`kevin_profile`) of als afgewezen betekenissen niet meetellen. Beste betekenis (hoogste confidence) staat als eerste; dubbele definities worden samengevoegd.
- `core/intent_router.py`: in `detect_definition()` wordt Layer 4 overgeslagen bij een meerduidig woord; het event `intent_definition` krijgt het extra veld `betekenis_keuze`. In `_route_intern()` staat nieuw punt -1F2: het antwoord ("2", "de tweede") gaat vóór de generieke sense-choice-check naar `handle_definitie_keuze()`. Een ander bericht laat de vraag vervallen en wordt gewoon verwerkt; een ongeldig nummer houdt de vraag open.
- `modules/chat/chat.py`: `on_definition()` stelt de vraag als `betekenis_keuze` gezet is.

**Tests:** `test_explain_is_a_afwijzing.py` (7) en `test_definitie_keuze.py` (17) nieuw. Drie oudere tests in `test_intent_router_tijd_en_relatie.py` braken doordat de nep-`_NepRelationEngine` `is_afgewezen()` miste; opgelost in de testhulp (geen aanpassing van verwachtingen).

**Live bevestigd (battleserver, 30 oktober 2026):** "wat is een bank" geeft de genummerde keuzevraag, "1" geeft de gekozen betekenis met de gewone tone-laag.

**Open / bevinding:** (1) `case_herinnering.py` voegt midden in de keuzevraag "Je zei eerder al iets vergelijkbaars…" toe; overslaan zolang er een keuzevraag openstaat. (2) Idee: de gekozen betekenis onthouden via `set_sense_voorkeur()`. (3) De `doel`-teksten van `rek-02` en `afg-02` in `benchmark_cases.json` zijn verouderd (alleen een geheugensteun, de runner negeert ze).

---

## ✅ Benchmark niveau 3: extra modules, ongeziene set, willekeurige ketens, en twee gevonden fouten (31 oktober 2026)

Aanleiding: niveau 2 stond op 100%, maar kon het antwoord van `math`, `time`, `calendar`, `holidays`, `weather` en `greeting` niet meten. Alles hieronder is puur symbolisch, geen ML of LLM. Eindstand: vaste set 29 van 29, ongezien 10 van 10, willekeurige ketens 15 van 15; pytest 3346 groen + 1 overgeslagen.

**Runner (`tools/run_benchmark.py`).**
- `--niveau 3` laadt `time/zone`, `time/time`, `time/calendar`, `time/holidays` en `math/math` in de mini-Nova; `--module PAD` voegt er meer toe. Een module die niet start geeft "niet meetbaar", nooit een gok.
- `--ongezien`: tien vragen uit `tests/benchmark/benchmark_ongezien.json` die tijdens het bouwen nooit gebruikt zijn.
- `--willekeurig N` (met `--seed`): vragen "is een X een Y" uit de bevestigde tweestaps-`is_a`-ketens van `concepts.json`; dezelfde seed geeft dezelfde vragen.
- Nieuw veld `niveau3` per case (overschrijft de controles van niveau 2) en placeholders zoals `$morgen_weekdag`; nieuwe controles `moet_bevatten_alle` en `moet_overeenkomen_een_van` (regex).
- `tests/test_run_benchmark.py` (32 tests) test `beoordeel()`, de placeholders en de ketenvragen zonder Nova te starten.

**Fout 1 — `modules/time/calendar.py`.** "welke dag is het morgen" antwoordde "Het is vandaag zaterdag." omdat `antwoord_dag()` de tekst niet kreeg. Nu geeft `on_calendar_intent` de tekst door en herkent `_dag_offset()` eergisteren, gisteren, morgen en overmorgen (woordgrens, dus "goedemorgen" telt niet). Antwoorden: "Morgen is het zondag.", "Overmorgen is het maandag.", "Gisteren was het vrijdag.", "Eergisteren was het donderdag.". Gevonden door `kal-01` en `ong-06`.

**Fout 2 — `modules/time/holidays.py`.** "wanneer is pasen in 2028" gaf Pasen 2027 met de tekst "dit jaar". Nu wordt een jaartal in de vraag gebruikt (geen sprong naar volgend jaar, antwoord "valt in 2028 op zondag 16 april") en zegt Nova zonder jaartal "dit jaar" of "volgend jaar" naargelang het klopt. Een jaar voor 1583 wordt geweigerd (de paasformule geldt voor de Gregoriaanse kalender). Gevonden door `ong-04`.

**Tests:** `test_calendar_morgen_en_feestdag_jaar.py` (13) en `test_run_benchmark.py` (32) nieuw. In `test_holidays.py` is één verwachting verbeterd van "Pasen valt dit jaar op zondag 28 maart 2027." naar "Pasen valt volgend jaar …", omdat de oude zin feitelijk fout was (Pasen 2027 is op 17 september 2026 volgend jaar).

**Benchmark-verwachting aangepast:** `bedank-01` accepteert nu ook "altijd" ("Altijd, Kevin." is een goed bedankantwoord, Kevin besliste dit). Dat is een verruiming omdat het antwoord klopt, niet om de score te halen.

**Open / bevinding:** `weather` is nog niet meetbaar zonder netwerk; de `doel`-teksten van `rek-02`, `afg-02` en `feest-01` zijn verouderd; `calendar._parse_datum()` zoekt "morgen" nog als losse tekst in een zin (zonder woordgrens), waardoor bv. "hoeveel dagen tot goedemorgen" als morgen zou tellen. Dat is een klein randgeval, niet getest.

## ✅ Punt 33 — back-ups in WAL-modus gecontroleerd (31 oktober 2026)

Zorg was dat `backup_data()` enkel `interactions.db` kopieerde en het WAL-bestand miste. Bij nazicht van `memory.py` bleek het .db-deel al `bron_conn.backup(doel_conn)` (SQLite's eigen back-up) te gebruiken, dus een consistente kopie, ook met WAL. Geverifieerd op battleserver: `PRAGMA integrity_check` op `interactions_2026-10-31_135210.db` geeft `ok`, 416.023 events in de hoofdtabel, en `max(timestamp)` is gelijk aan het laatste event van de jsonl-back-up van dezelfde ronde (13:51:17). Het jsonl-bestand is een exact begin van het huidige `interactions.jsonl` (54.643 van 55.113 regels, geen kapotte regels, tijdsvolgorde in orde).

Restrisico, bewust niet opgelost: `shutil.copy2` van het jsonl-bestand gebeurt binnen `self.lock`, maar `append_to_disk()` schrijft buiten die lock. Valt een schrijfactie precies tijdens het kopiëren, dan kan de laatste regel van de back-up half zijn. Zeldzaam; bij een herstel die ene regel negeren.

## ✅ Punt 32 — WAL-bestand na VACUUM (31 oktober 2026)

`vacuum_db()` voert na de VACUUM nu `PRAGMA wal_checkpoint(TRUNCATE)` uit (bij een fout blijft de melding "WAL-checkpoint na VACUUM mislukt" zichtbaar, de onderhoudsronde loopt door). 3 tests in `tests/test_memory_wal_checkpoint.py` (WAL leeg na VACUUM, data intact, geen crash zonder databankverbinding); de eerste test faalt zonder de fix. Live bevestigd op <datum>: `interactions.db-wal` is <grootte> na de onderhoudsronde van <tijd>.

## ✅ Punt 49 — laptopverbinding die wegvalt: verklaard, geen bug (31 oktober 2026)

Onderzoek: het serverlog (`docker logs -t nova-ai`, UTC) naast de stroomgebeurtenissen van de laptop (PowerShell `Get-WinEvent`, providers Kernel-Power en Power-Troubleshooter, lokale tijd) gelegd voor 29-31 oktober. Elke verbreking van de verbinding valt 5 tot 8 seconden na gebeurtenis 506 ("het systeem wordt in moderne stand-by gezet"), elke herverbinding 10 tot 20 seconden na gebeurtenis 507 ("het systeem wordt afgesloten", dus wakker). De `1011 keepalive ping timeout`-meldingen komen 40 tot 50 seconden na het in stand-by gaan: de verbinding blijft dan half open staan en de server merkt het pas bij de ping. Tijdens een actieve codeersessie is de laptop wakker en valt er niets weg.

Conclusie: de laptop gaat in Modern Standby (kort dichtklappen), een slapend apparaat kan geen WebSocket openhouden, en de client verbindt zichzelf na het wakker worden weer. Geen codewijziging nodig. Tailscale, wifi-instellingen en de keepalive-waarden zijn niet de oorzaak. Gevolg voor de planning: de laptop is vaak niet bereikbaar, dus het postvak en de gsm-route (punt 25 en 55) zijn zinvol.

## ✅ Punt 55, stap 2a — proactieve berichten ook naar de gsm via ntfy (1 november 2026)

**Aanleiding:** weermeldingen (22:20, 00:21, 11:53) kwamen alleen in Nova's eigen terminal, terwijl niemand daar keek. Het opsparen van `afwezigheid.py` werkt alleen bij een vergrendeld scherm met een verbonden laptop: in het log staat één echt succes (23 oktober, 2 bewaarde berichten na 160,5 min). Een dichtgeklapte laptop (Modern Standby, zie punt 49) valt daar buiten. Voor `weather.py` ontbrak bovendien elke Layer 5-controle.

**ntfy op battleserver** (apart Docker-programma, geen onderdeel van Nova): `docker run -d --name ntfy --restart unless-stopped -p 8090:80 -e NTFY_BASE_URL=http://100.83.181.76:8090 -e NTFY_CACHE_FILE=/var/cache/ntfy/cache.db -e TZ=Europe/Brussels -v /mnt/user/appdata/ntfy/cache:/var/cache/ntfy binwiederhier/ntfy serve`. Alleen bereikbaar via Tailscale. Berichten blijven ongeveer 12 uur bewaard en worden afgeleverd zodra de gsm verbindt. De kanaalnaam (`NTFY_TOPIC`) werkt als wachtwoord en staat enkel in `.env`.

**Nieuw: `modules/network/ntfy_meldingen.py`.** Abonneert zichzelf op `chat_response` (automatisch geladen, `main.py` is niet gewijzigd). Een bericht uit een andere thread dan de hoofdthread is proactief (zelfde regel als `afwezigheid.py`). Proactief gaat naar de gsm TENZIJ je actief op de laptop bent: de laptop is verbonden, de activiteit is niet `afwezig` (vergrendeld) en de focus is `actief`, beide met data van maximaal 45 seconden oud. Elke twijfel of fout betekent: naar de gsm. De terminal verandert niet; de gsm komt erbovenop. Versturen gebeurt in een achtergrondthread met 5 seconden time-out. Maximaal 20 berichten per uur. De kanaalnaam komt nooit in het log. Instellingen in `.env`: `NTFY_URL`, `NTFY_TOPIC` en optioneel `NTFY_ZELFTEST_NA_SECONDEN` (één testbericht langs dezelfde beslissing, 5 tot 600 seconden na het opstarten).

**`client_bridge.py`:** `get_laatste_activity()` en `get_laatste_focus()` kregen een optionele parameter `max_leeftijd` (standaard `DATA_VERVAL_SECONDEN`, dus voor Layer 5 verandert er niets). De module vraagt er 45 seconden mee. Samen met `is_laptop_verbonden()` is een dichtgeklapte laptop binnen ongeveer 8 seconden gedetecteerd, en een half open verbinding binnen 45 tot 50 seconden.

**Getest:** `tests/test_ntfy_meldingen.py`, 91 tests (beslissing, thread-regel, versturen, fouten, uurlimiet, zelftest, en de ECHTE `ClientBridge` met oude data, vergrendeling en weggevallen verbinding). Vier daarvan falen op de oude `client_bridge.py`. Volledige suite: 3454 tests (3453 groen, 1 overgeslagen).

**Live bevestigd (1 november 2026):** test A: aan de laptop gaf het log "Niet naar de gsm: je bent actief op de laptop" en bleef de gsm stil. Test B: laptop dicht, de testmelding kwam om 18:14 op de gsm binnen.

**Op dat moment nog open (punt 55):** stap 2b (zie het volgende blok) en stap 2c, oude meldingen laten vervallen. Test C (vergrendeld met Win+L) is nog niet live gedaan. Bekend: antwoorden vanaf de gsm kunnen niet (ntfy werkt één kant op).

**Opstartmelding:** bij elke start stuurt de module "Nova is opgestart om HH:MM" naar de gsm, ONGEACHT of Kevin actief op de laptop is (in VS Code ziet hij de terminal niet). Zo merkt hij een herstart die hij niet zelf deed (stroomstoring, crash, Docker). Probeert het tot 10 keer, 30 seconden na elkaar, omdat ntfy na een stroomstoring mogelijk later start dan Nova. Standaard AAN; uitzetten met `NTFY_OPSTARTMELDING=uit` in `.env`. Tijdens een pytest-run nooit automatisch aan. De zelftest (`NTFY_ZELFTEST_NA_SECONDEN`) blijft bestaan als tijdelijk testhulpmiddel.

## ✅ Punt 55, stap 2b — ochtendsamenvatting en weermeldingen bereiken de gsm (1 november 2026)

**Aanleiding:** `rain.py` (regen, onweer, gladheid, harde wind) en de ochtendsamenvatting van `weather.py` vragen eerst aan Layer 5 (`_layer5_laat_spreken_toe()`) of Nova mag spreken. Zit Kevin niet aan de laptop, dan zegt Layer 5 nee: het bericht wordt dan nooit gepubliceerd en dus ook niet naar de gsm gestuurd. De ochtendsamenvatting bleef zo wachten tot Kevin iets in de terminal typte.

**Keuze van Kevin:** "de ochtendsamenvatting en de gevaarlijke weersomstandigheden zijn genoeg". Eerst alleen ochtend en gevaarlijk weer; daarna bijgestuurd: ook gewone regen- en sneeuwmeldingen overdag mogen naar de gsm (Kevin dacht enkel aan 's nachts niet). De stille uren van `rain.py` (23:00 tot 07:00) zijn niet aangeraakt, dus 's nachts komt er ook geen onweer- of windmelding. De ochtendsamenvatting mag vanaf 06:00 (`OCHTEND_VAN_UUR`); staat de gsm dan op stil, dan wacht het bericht daar tot Kevin kijkt (ntfy bewaart berichten ongeveer 12 uur).

**Wijzigingen**
- `ntfy_meldingen.py`: nieuwe methode `gsm_vangt_op()`: True als de module aanstaat en Kevin niet actief op de laptop is (zelfde regel als de echte beslissing). Elke twijfel of fout: False.
- `main.py`: `_gsm_vangt_melding_op(loader)` (alleen een echte `True` telt) en `_layer5_gsm_laat_spreken_toe(loader)` = Layer 5 OF de gsm. `_layer5_ochtend_mag_spreken()` gebruikt die nieuwe poort. `rain.check_proactief()` krijgt de gsm-poort als `mag_spreken`. `_layer5_laat_spreken_toe()` zelf is niet gewijzigd.
- `rain.py`: `check_proactief(nu, mag_spreken, mag_spreken_gevaar=None)`. Regen/sneeuw gebruikt `mag_spreken`; onweer en gladheid/harde wind kunnen een aparte `mag_spreken_gevaar` krijgen, maar `main.py` gebruikt die niet. Zonder aparte gevaarpoort delen alle drie dezelfde poort en hetzelfde onthouden antwoord, dus Layer 5 wordt hoogstens één keer per check gevraagd.
- `weather.py` en `forecast.py` zijn niet gewijzigd. De proactieve weerwaarschuwingen van `weather.py` (`check_proactieve_waarschuwing`) gaan al buiten Layer 5 om en bereikten de gsm sinds stap 2a.

**Gevonden bij het testen:** de eerste opzet gaf regen en gevaar elk een eigen onthouden antwoord, waardoor Layer 5 met één poort twee keer gevraagd werd. De bestaande test `test_rain_proactief_layer5.py::test_layer5_wordt_hoogstens_een_keer_per_check_gevraagd` ving dat; hersteld.

**Getest:** `tests/test_ntfy_poort.py`, 47 tests (zie nova_state.md, testlijst). Volledige suite op dat moment: 3501 tests (3500 groen, 1 overgeslagen).

**Besloten, niet gebouwd:** een dichtgeklapte laptop als "afwezig" laten tellen in `afwezigheid.py`. Reden (Kevin): hij is via gsm of laptop bijna altijd bereikbaar, dus "Hey Kev, daar ben je weer" zou zelden kloppen; de gsm-melding dekt het echte probleem (niets missen) al.

**Live bevestigd (2 november 2026):** laptop dicht, de ochtendsamenvatting kwam om 06:03 op de gsm ("Goeiemorgen Kevin! Vandaag wordt het in Aartrijke tussen 8°C en 13°C met motregen…"). Nog open: stap 2c (oude meldingen laten vervallen) en test C (vergrendeld met Win+L).

## ✅ Punt 8 — proactieve datum-terugkoppeling: `datum_terugblik.py` (1 november 2026)

**Wat het doet:** Nova meldt ongevraagd dat een onderwerp rond dezelfde datum in het verleden ook al speelde, bv. "3 maanden geleden rond deze dag hadden we het over ... en ...". Volledig symbolisch, geen ML.

**Hoe het kiest:** woordstammen uit Kevins eigen berichten (helpers van `case_herinnering.py` hergebruikt). Per stam wordt geteld op hoeveel van alle dagen hij voorkomt; een woord op meer dan 20% van de dagen (`MAX_DAGFREQ`) telt niet. Score = som van ln(1/dagfrequentie) van de gedeelde woorden. Vergeleken wordt de periode rond vandaag min 1, 3, 6, 12 en 24 maanden (venster ±3 dagen) met de laatste 7 dagen. Drempel `MIN_SCORE` 4.0, bij één woord `EEN_WOORD_MIN_SCORE` 4.5, en het woord moet toen op minstens 2 aparte dagen vallen (`MIN_DAGEN_TOEN`).

**Spamregels (aanpasbaar bovenaan het bestand):** hoogstens 1 melding per dag, alleen tussen 09:00 en 21:00, 30 dagen rust per woordstam (`HERHALING_DAGEN`), en altijd eerst `can_interrupt()` via Layer 5. Modus via `DATUM_TERUGBLIK_MODUS`: `aan`, `droog` (print alleen "zou zeggen") of `uit`.

**Gevonden met echte data (twee valse treffers, beide opgelost):**
1. Een reken-sessie (`snelheid_na(...)`, score 83,5) gaf een treffer. Opgelost met `lijkt_op_code()` en `MIN_DAGEN_TOEN=2`.
2. De woorden "berekenen", "bank", "weet" (uit "weet jij hoe laat het ongeveer is") gaven een treffer. Opgelost met `NEGEER_WOORDEN`, inclusief woorden waarmee Kevin Nova aanspreekt, en met een uitleg per woord in de statusuitvoer. Daarna: terecht geen treffer.

**Koppelingen**
- `modules/knowledge/datum_terugblik.py` (nieuw), automatisch geladen door `module_loader.py`; eigen `shutdown()` (zichtbaar in het reboot-log).
- Layer 7: `emergence_engine.py` kreeg insight-type `datum_terugblik` (`LAYER4_DREMPELS` 4.0, `analyze_datum_terugblik`, `_formuleer_datum_terugblik`, `_meld_uitgesproken_aan_bron`, takken in `_inhoud_van` en `reflect()`). `module_loader.py` geeft de module mee in `emergence_layers`. Is ze gekoppeld, dan zwijgt haar eigen thread en `check_nu()` meldt "loopt via emergence_engine". Daardoor gelden de bestaande cooldown, de feedback-adaptieve drempel en de `_mag_nu_spreken`-poort ook hier.
- `debug_commands.py`: `datum terugblik` en `datum terugblik forceer`; `help debug`: sectie "DATUM-TERUGBLIK".
- `scripts/terugblik_status.py`: toont read-only wat de module nu zou zeggen, met `--datum YYYY-MM-DD`.

**Live bevestigd (1 november 2026):** module start en sluit netjes af; `datum terugblik` toont "Modus: aan (spreekt via: emergence_engine (Layer 7))"; `emergence drempel datum_terugblik` toont drempel 4.0. Dat het geen melding gaf klopt: 3 maanden geleden had score 2,9 (te laag), 12 en 24 maanden hebben nog geen data (data begint ~maart 2026).

**Nog open:** de eerste ECHTE melding is nog niet gezien, dus het eind-tot-eind-pad (emergence, tone-pipeline, gsm-poort) is hiermee niet live bewezen. Aanrader: `DATUM_TERUGBLIK_MODUS=droog` tot er een terechte treffer is, dan op `aan`.

**Getest:** 65 nieuwe tests (45 + 5 + 15). Volledige suite: 3566 tests (3565 groen, 1 overgeslagen).

**Opmerking over de bestanden:** het origineel van `emergence_engine.py` heeft CRLF-regeleinden; zoek/vervang-blokken moeten daarop passen.

## 🛠️ Koppelingen-audit: `scripts/koppelingen_audit.py` (1 november 2026)

**Aanleiding:** Kevin had het gevoel dat veel modules niet aan alle lagen gekoppeld zijn. Het enige wat daarover vaststond waren twee gaten uit `nova_state.md`: de proactieve waarschuwing van `weather.py` en `contradiction_checker.py` vragen nog niet eerst `can_interrupt()`.

**Gebouwd:** een statisch script (leest de code met `ast`, voert niets uit, wijzigt niets). Uitvoer: een tabel module x laag (`●` rechtstreeks, `○` via events, `E` eigen laag) en zes lijsten met aanwijzingen (proactief zonder Layer 5-check, thread zonder `shutdown()`, topics zonder Layer 7-label, events zonder luisteraar, luisteraars zonder zender, modules zonder laagverwijzing). Opties: `--alles`, `--md rapport.md`, `--root pad`. Gebruik: `docker exec nova-ai python scripts/koppelingen_audit.py`.

**Beperking (eerlijk):** het ziet alleen letterlijke namen (`.get("context_manager")`, `publish("layer4_response", ...)`). Dynamisch samengestelde namen blijven onzichtbaar, dus een bevinding is een aanwijzing en geen bewezen bug.

**Getest:** alleen hier op de beschikbare bestanden (`datum_terugblik`, `emergence_engine`, `debug_commands`) en op een nepmodule die zonder Layer 5-check praat en een thread zonder `shutdown()` heeft (beide gevonden). Nog niet op Kevins volledige code gedraaid en nog geen pytest-bestand; zie `nova_state.md` punt 57.

## ✅ Punt 55, stap 2c — oude relatieve-tijdmeldingen vallen weg in het welkom-terug-lijstje (2 november 2026)

**Aanleiding:** op 23 oktober 2026 stond na 2 uur 40 nog "over ongeveer 10 minuten begint het te regenen" in het welkom-terug-lijstje van `afwezigheid.py`. Dat was dan niet meer waar.

**Keuze:** alleen voor de laptop (Kevin: "dit is enkel voor de laptop he?"). Een melding die al op de gsm staat kan ntfy hier niet per bericht laten verlopen. Opzet: tekstherkenning in `afwezigheid.py` zelf. Een extra veld bij elk bericht zou onderweg verloren gaan (het bericht loopt via `layer4_response` en de pipeline), en de berichtteksten aanpassen zou veel rain-tests breken.

**Wijzigingen (alleen `modules/context/afwezigheid.py`)**
- `import re`; nieuwe constanten `RELATIEVE_TIJD_VERLOOPT_MINUTEN = 30` en `_RELATIEVE_TIJD` (zoekt "zo meteen", "over ongeveer", "nog ongeveer", hoofdletterongevoelig).
- Nieuwe methode `_is_verlopen(bericht, nu)`: True als het bericht een relatieve tijd bevat en 30 minuten of langer bewaard ligt.
- `_formuleer_lijst()` laat verlopen berichten weg. De telling van "(en nog X oudere meldingen die ik heb laten vallen)" blijft kloppen, want verlopen berichten tellen mee. Berichten zonder relatieve tijd houden de grens van 12 uur.
- Geen wijziging in `rain.py`, `weather.py`, `main.py` of de berichtteksten.

**Eerlijk:** gewone tekstherkenning, volledig symbolisch. Een nieuwe formulering met een relatieve tijd wordt pas herkend als ze aan `_RELATIEVE_TIJD` is toegevoegd; de test die de echte zinnen van `rain.py` controleert, vangt het als een zin zo verandert dat ze niet meer herkend wordt.

**Getest:** `tests/test_afwezigheid_verlopen.py`, 16 nieuwe tests (zie nova_state.md, testlijst). Aantoonbaar rood bij uitgeschakelde filtering en bij een te lange grens. `test_afwezigheid.py` (52) ongewijzigd groen. Volledige suite: 3582 tests (3581 groen, 1 overgeslagen).

**Test C live bevestigd (2 november 2026):** laptop vergrendeld met Win+L, de melding kwam op de gsm binnen. **Punt 55 is hiermee afgerond.** Bewust niet gedaan: een dichtgeklapte laptop als "afwezig" laten tellen, en oude meldingen laten verlopen op de gsm (ntfy kan dat niet per bericht). Wat blijft: een Windows-melding op de laptop zelf (punt 25), en antwoorden vanaf de gsm, die wachten op een gsm-client (punt 19B/46).

## ✅ Koppelingen-audit afgerond en drie Layer 5-gaten gedicht (2 november 2026)

**Aanleiding:** punt 57 uit `nova_state.md` (Kevins gevoel dat niet alle modules aan de juiste lagen hangen). Het script `scripts/koppelingen_audit.py` (1 november 2026) gaf aanwijzingen; die zijn nagekeken in de echte code.

**Het script verbeterd:**
- Bestanden in `identity/` tellen als Layer 6 (voorheen ontbraken ze in de tabel, omdat het script de eigen laag aan de bestandsnaam koppelde).
- Bevinding 1 kijkt per functie (een `check_*`- of lus-functie die spreekt) of die functie zelf een Layer 5-poort heeft, in plaats van per bestand. Dat maakte de gaten in `weather.py` en `handler_fouten.py` zichtbaar.
- `_on_shutdown` telt als shutdown; `main.py` telt niet mee bij bevinding 2.
- `intent_*`-luisteraars zonder zender worden apart gehouden (dynamisch gepubliceerd door de router).
- Bevinding 3 ziet nu ook topics uit de intent-tabellen (`("naam", self.detect_...)`), niet alleen losse `_emit_topic("naam")`.
- Nieuwe bevinding 7: bestanden die geen enkele test importeert (7a: `identity/`, 7b: de rest).

**Layer 5-poort voor drie modules die uit zichzelf spreken:** `contradiction_checker.py`, `weather.py` (`check_proactieve_waarschuwing`) en `handler_fouten.py` (`check_nieuwe_fouten`). Elk kreeg een `_mag_spreken_nu()` en een optionele `mag_spreken`-parameter. `main.py` geeft `lambda: _layer5_gsm_laat_spreken_toe(loader)` mee: zegt Layer 5 nee maar komt de melding via ntfy op Kevins gsm terecht, dan mag ze toch door. Zegt de poort nee, dan wordt er niets als gemeld opgeslagen (`_markeer_status`, `_al_gemelde_conflicten` en `_wachtend` blijven ongewijzigd), zodat de volgende check het opnieuw probeert. Zonder `context_manager` of bij een fout in `can_interrupt()` geldt "ja" (faalt open). Bewust niet via een stil uur geregeld; die logica zit in Layer 5 zelf.

**Overige kleine wijzigingen:** drie labels (`bridge_query`, `preference_query`, `rain`) in `emergence_engine._topic_naam_labels`; dode `concept_learned`-luisteraar en `on_concept_learned` verwijderd uit `chat.py`.

**Beoordeeld en bewust niet aangepast:** `intent_router._check_uitleg_vervolg_bewerking` (reactief, draait alleen op een bericht van Kevin, stap -1A), `memory_write_failed` (staat in `core/logger.py`'s `explicit_error_events`, wordt gelogd), `body` (losse module, hoort niet in Layer 7).

**Tests:** `test_koppelingen_audit.py` (14), `test_contradiction_checker_layer5.py` (8), `test_weather_layer5.py` (7), `test_handler_fouten_layer5.py` (6). Volledige suite: 3603 geslaagd, 1 overgeslagen.

## ✅ Punt 11 — debug-commando `audit`: audit-log doorzoeken (2 november 2026)

**Wat het doet:** je typt in het gesprek met Nova `audit ...` en ze doorzoekt de audit-logs in `concepts.json` (concept- en sense-niveau). Alleen lezen, 100% symbolisch. Bewust géén los CLI-script: dat zou een tweede toegangsweg naast de chat zijn (zie punt 30, cognitive coupling).

**Commando's:** `audit` (hulptekst), `audit <woord>`, `audit woord <woord>` (voor een woord dat zelf een sleutelwoord is), `audit laatste [n]` (standaard 10), `audit afgewezen [dagen]` (standaard 30), `audit bron <naam> [status]`, `audit event <tekst> [dagen]`. Max. 25 regels, daarna "… en nog N meer".

**Koppelingen**
- `modules/debug/audit_zoeken.py` (nieuw): pure functies, geen klasse, geen `init_module()`. Ingang `voer_audit_uit(argumenten, concepts_pad=None, nu=None)` geeft altijd een tekst terug, nooit een exception. Leest `data/concepts.json` rechtstreeks (atomische saves, dus veilig; de registratienaam van semantic in de loader was niet nodig).
- `debug_commands.py`: één nieuwe regel in `self._commands` (`t == "audit" or t.startswith("audit ")`) en de methode `_audit()` (late import, zelfde patroon als `_label`).
- `help debug`: sectie "AUDIT-LOG DOORZOEKEN".

**Echte data vond één fout:** de audit-regels noemen het veld `event_type`, niet `event`. Daardoor stond overal `?` als eventnaam en vond `audit afgewezen` niets, terwijl er wel een `sense_rejected` in stond. Opgelost door `event_type` vooraan in `EVENT_SLEUTELS` te zetten; twee regressietests toegevoegd (`TestEchtFormaat`). Tweede kleine fout (gevonden met de tests): `audit event ... <dagen>` meldde de "regels zonder tijdstip"-voetnoot niet als er verder niets overbleef.

**Live bevestigd (2 november 2026):** `audit afgewezen 30` geeft 211 afwijzingen (vooral `relation_rejected` met reden "gelijkenis-voorstel (embedding) afgewezen", plus `sense_rejected`); `audit laatste 5` toont echte eventnamen; `audit bron wikipedia` geeft 49 treffers; `help debug` toont het nieuwe blok.

**Twee kleine verbeteringen na de live test (2 november 2026):** bij regels op concept-niveau stond het woord twee keer in de lijstuitvoer (`_formatteer_regel(r, met_woord=True)` laat de plek dan weg); `audit bron <naam> [status]` kreeg een optioneel statusfilter, bv. `audit bron wikipedia rejected`.

**Getest:** `tests/test_audit_zoeken.py` (32 tests, tijdelijke `concepts.json` per test, raakt `data/` nooit aan). Volledige suite bij het afronden van punt 11: 3632 geslaagd, 1 overgeslagen.

## ✅ Punt 12 — Layer 7 whitelist-onderhoud: `naam_onderhoud.py` (2 november 2026)

**Wat het doet:** Nova meldt zelf (in de chat) wanneer er een nieuwe `activity_started:<naam>` voorkomt die niet in `INSIGHT_WAARDIGE_ACTIVITEITEN` of `BEWUST_UITGESLOTEN_ACTIVITEITEN` staat, of een `topic_detected:<naam>` zonder vertaling in `_topic_naam_labels`. 100% symbolisch (tellen, opzoeken, vaste zin), geen ML.

**Ontwerpkeuzes**
- Drempel `MIN_OBSERVATIES_VOOR_NIEUWE_NAAM_MELDING` = 4. Controle in een eigen achtergrondthread (eerste na 3 min, daarna elke 30 min), maximaal 12 namen per bericht.
- Afwijking van het voorstel "event vanuit `pattern_matcher.py`": de module vraagt zelf `get_all_patterns()` op. Reden: een bericht dat uit de hoofdthread komt wordt door `ntfy_meldingen.py` en `afwezigheid.py` niet als proactief herkend, en een eigen thread wel. `pattern_matcher.py` is niet aangepast.
- Kanaal: `chat_response` (technisch, geen toon-pipeline), enkel als `context_manager.can_interrupt()` het toelaat. Zo niet, dan is de naam niet als gemeld gemarkeerd en volgt een nieuwe poging in de volgende ronde.
- Anti-spam: `data/naam_onderhoud_state.json` (atomisch geschreven). Elke naam wordt maar één keer gemeld, ook na een herstart.
- `emergence_engine.py` kreeg `BEWUST_UITGESLOTEN_ACTIVITEITEN`, `DYNAMISCHE_TOPIC_VOORVOEGSELS` en de methode `beoordeel_naam()`, zodat whitelist, labels en uitsluitingen op één plek blijven.
- Geen wijziging in `module_loader.py`: de module staat in `modules/knowledge/` met de standaard `init_module(event_bus, sem=None)` en wordt vanzelf gevonden. `reboot_manager` sluit hem af via `shutdown()`.

**Live bevestigd (2 november 2026):** na een reboot meldde Nova 11 nieuwe activiteiten met hun aantallen. Eerst blokkeerde `can_interrupt()` (je werkte aan Nova), zoals bedoeld; met een tijdelijke omleiding kwam de melding door. Alle bestaande topics bleken al vertaald.

**Beslissingen over de 11 gemelde activiteiten:** whitelist (met labels) voor `investeringen_bijhouden`, `mailen`, `werken_aan_uurrooster` en `films_zoeken`. Uitgesloten: `schermafbeelding_maken`, `afwezig` en `bestanden_beheren` (dekt twee dingen: Nova-bestanden doorzoeken en films toevoegen). De overige vier (`films_en_series`, `meeting`, `sociale_media` en `werken_aan_voorraad`) zijn op de laptop verfijnd of weggehaald uit de mapping.

**Aanpassingen op de laptop (`nova_client.py`, `ACTIVITEIT_MAPPING`)**
- `films_en_series` gesplitst: `plex_gebruiken` (`plex.exe`, `plex - google chrome`), `films_kijken` (VLC), `films_zoeken` (o.a. imdb, opensubtitles, `.srt`), `films_downloaden` (`torrent`, kickass, piratebay).
- `meeting` werd `teams_gebruiken`; `voorraad` en `google - mijn activiteit` zijn weggehaald.
- Nieuwe werklabels uit `onbekende_activiteiten.json`: `werken_aan_shiftverwerking`, `werken_aan_leveringen`, `werken_aan_bestellingen`, `werken_aan_pestcontrole`. `werken_aan_nova` en `investeringen_bijhouden` kregen extra trefwoorden, plus nieuw label `avatar_maken`.
- Getest op een kopie van het bestand: compileert, geen dubbele sleutels, controle van de matching tegen de echte titels.

**Nog open:** de nieuwe labels (`plex_gebruiken`, `teams_gebruiken`, `films_kijken`, `films_downloaden`, de werklabels en `avatar_maken`) verschijnen vanzelf in een volgende onderhoudsmelding; Kevin kiest dan W of U. `github`, `grok` en `blender` blijven brede trefwoorden. `_onderwerp_label()` geeft voor `definitie_`/`uitleg_`/`help_` nog de kale naam terug (apart punt).

**Getest:** `tests/test_naam_onderhoud.py` (6 tests, tegen nep-modules en tijdelijke state-file). Volledige suite bij het afronden: 3641 geslaagd, 1 overgeslagen.

---

## ✅ Punt 58 (a) — scherminhoud lezen via Windows UI Automation (2 november 2026)

**Wat het doet:** de laptop-client (`nova_client.py`) leest naast de venstertitel ook extra context uit het voorgrondvenster, zodat `ACTIVITEIT_MAPPING` onderscheid kan maken tussen activiteiten met dezelfde titel (Plex kijken, beheren of gebruiken; Verkenner in een Nova-map of een filmmap; een Excel-dialoog bij een bepaalde werkmap). 100% symbolisch (Windows-vensterfuncties en UI Automation), geen ML, geen screenshots. Er gaat enkel een label naar de server, nooit tekst of beeld.

**Wijzigingen in `nova_client.py` (`ActivityDetector`)**
- Nieuwe methoden `_lees_context`, `_doorloop_voorgrond` (tijdsbudget 1 s, `UIAutomationInitializerInThread` voor de werkthread), `_context_browser` (webadres uit de adresbalk), `_context_zustervenster` (titel van het venster van hetzelfde proces eronder, voor Office-dialogen), `_context_verkenner` en `_pad_uit_teksten` (volledig pad uit de broodkruimelbalk).
- `_match_activiteit(raw_titel, raw_proces, context="")` zoekt in titel + proces + context; een sleutel met ` & ` geldt enkel als alle delen voorkomen. Nieuwe regels staan bovenaan `ACTIVITEIT_MAPPING` (eerste match wint): Plex (`films_kijken`, `plex_beheren`, `plex_gebruiken`), Unraid (`server_beheren`) en Verkenner (`nova_bestanden`, `films_toevoegen`).
- Latente fout opgelost: `_detecteer_actief_venster` gaf de procesnaam altijd als `None`, waardoor sleutels als `code.exe` of `explorer.exe` nooit matchten. Nu wordt de echte procesnaam ingevuld. Dit kan oudere labels licht verschuiven.
- Nieuwe afhankelijkheid op de laptop: `pip install uiautomation`.

**Hulpscripts (alleen op de laptop, raken Nova niet aan):** `tools/scherm_inspectie.py` (rapport van titel, eigenaar, zustervensters, adres, tabbladen, knoppen en optioneel tekst) en `tools/verkenner_paden.py` (paden van Verkenner-tabbladen via `Shell.Application`, een reserve die uiteindelijk niet nodig bleek).

**Bevindingen:** Chrome gaf ook met toegankelijkheid aan zijn paginaknoppen maar beperkt vrij (limiet van 1500 elementen bereikt), dus titel + webadres volstaan. Bestandsnamen met een punt werden eerst voor webadressen aangezien; opgelost met een lijst bekende domeinextensies (e-mailadressen vallen er bewust buiten). De "Adresbalk" van Verkenner is bij tabbladen verouderd; de broodkruimelbalk bevat wel het juiste pad. Windows kan middenstukken van lange paden inklappen (`BreadcrumbBarEllipsisTextBlock`): station en laatste mappen blijven zichtbaar.

**Live bevestigd (2 november 2026):** in `patterns_layer2.json` staan nu `plex_gebruiken` (3), `server_beheren` (2), `films_toevoegen` (1) en `nova_bestanden` (1).

**Nog open:** `films_kijken` en `plex_beheren` zijn nog niet gezien; Teams-meeting versus -chat en "ordenen" in Plex zijn niet getest (Kevin laat ze bewust liggen). Na een paar dagen de aantallen in `patterns_layer2.json` vergelijken en `onbekende_activiteiten.json` opschonen (ruis zoals "Taakplanner", Kladblok-logs en "% voltooid"-meldingen). Geen nieuwe pytest-tests: de code draait enkel op Windows en is op de laptop getest.

---

## ✅ Punt 13 (versie 1) — `intent_router.py` raadpleegt `concepts.json` bij lage classifier-confidence (2 november 2026)

**Waarom:** `semantic.py` werd tot nu toe vooral voor definities en relatievragen gebruikt. Als de Intent Classifier onzeker was, deed de kennis in `concepts.json` niets met de routing.

**Wat er gebouwd is:**
- Nieuw `core/concept_hint.py` (pure functies): `bouw_graaf()`, `haal_sleutelwoorden()`, `zoek_hint()` en `hint_voor_zin()`. Kennisvolgen is puur symbolisch (buurlijst uit `concepts.json`, relaties in beide richtingen, `rejected` genegeerd, simplemma voor de lemma-vorm, `nl_stopwoorden` voor de stopwoorden). Geen ML.
- `intent_router.py`: nieuwe methode `_probeer_concept_hint()`, aangeroepen aan het einde van `_probeer_intent_classifier()`, enkel in de zone onder `DREMPEL_VRAAG`. De volgorde van `route()` is niet aangeraakt. De hint vraagt altijd eerst via `pending_question` ("Bedoel je dat je …? (Ik denk dat omdat 'X' bij 'Y' hoort.)") en hergebruikt `_laatste_classifier_vraag`, dus de bestaande correctie ("nee ik bedoelde X") en `_CLASSIFIER_ACTIE_REGISTER` werken ongewijzigd.
- `concepts.json` aangevuld (samen, met de hand geplakt): extra `related_to`-relaties bij `weer` (regen, zon, wind, sneeuw, storm, bewolkt, onweer, mist, vorst, warm, koud), `tijd` (uur, minuut, seconde, laat, dag) en `schaken` (schaakbord, pion, koning). Achteraf (live test, 19:33) ook `klok` → `minuut` en `seconde`: `klok` bleek die relaties niet te hebben, waardoor "hoeveel minuten nog" geen hint gaf nadat `tijd` als anker was weggehaald.
- Debug-commando `hint test <zin>` (help-topic `help debug` bijgewerkt).
- Tests: `tests/test_concept_hint.py` (8).

**Meting en bijstelling:** eerst `MAX_AFSTAND` = 2 met `tijd` en `klok` als tijd-anker. Op de 145 unieke zinnen uit `unmatched_intents.jsonl` onder 0.30 vuurde de hint 44 keer, vaak fout: `tijd` is een hub-woord met 23 buren (`dag`, `vaak`, `vroeg`, `leeftijd`, `laat`), en bij afstand 2 hangt bijna alles aan alles ("hoe werkt een computer" gaf `time`, "is fiets een dier" gaf `rain`, "ik zag een egel in de tuin" gaf `rain`). Bijgesteld naar `MAX_AFSTAND` = 1 en enkel `klok` als anker voor `time` (`klok` heeft al `uur`, `minuut`, `seconde`, `horloge` en `wekker` als buren, dus daarvoor hoefde niets in `concepts.json` bij). Resultaat: 10 hints op dezelfde log, bijna allemaal goed (`paraplu` ×5 en `regenjas` geven `rain`, `warm` en `sneeuw` geven `weather`, `uur` geeft `time`, `pion` geeft `chess`). Eén rest-geval, "wat hoort bij regen", is een kennisvraag die nu eerder in `route()` wordt opgevangen.

**Live bevestigd (2 november 2026, 19:09):** "de pion staat vreemd" gaf `chess` via `pion` → `schaken`; "wat een mooie sneeuw" gaf `weather` via `sneeuw` → `weer` (de classifier had er `rain` van gemaakt, de hint had gelijk); "hoeveel seconden zijn het nog" gaf `time` via `seconde` → `tijd`. De pytest-suite bleef groen (3648 geslaagd, 1 overgeslagen, met 7 concept-hint-tests).

**Bevindingen:** (1) een hint kent alleen categorieën: "de pion staat vreemd" gaf "wil je schaken?" en liep uit op een nieuw bord, terwijl `chess_evaluation` beter paste. (2) "is het nat buiten" haalt 0.47 bij de classifier (`weather`) terwijl de hint `rain` zou zeggen: dat is precies de zone 0.30 tot 0.70, bewust buiten versie 1 gelaten.

**Nog open (versie 2):** de zone 0.30 tot 0.70, waar classifier en hint elkaar kunnen tegenspreken. Eerst meten hoe vaak dat gebeurt (bv. via `hint test` op zinnen uit het log) voor er iets wordt gebouwd. Verder ankerwoorden voor meer categorieën, samen aanvullen in `concepts.json`.

## ✅ Twee meldingen bij een dichte laptop: pauze-melding en datum-terugblik (3 november 2026)

**Gezien (2 november 2026, 20:02 en 20:03):** laptop dicht, en toch twee meldingen op de gsm. De gsm-route zelf werkte zoals bedoeld (log: "Naar de gsm (laptop niet verbonden)").

**1. "30 minuten verder zonder pauze" (`session_watcher.py`)**
- **Oorzaak:** `check_pauze()` gebruikt de focusdata van de bridge, en die blijft `DATA_VERVAL_SECONDEN` (180 s) geldig. `ntfy_meldingen` is strenger (45 s) en wist al dat de laptop weg was. De tijden klopten: Nova startte om 19:32, sessie vanaf 19:33, melding om 20:03.
- **Fix:** nieuwe methode `_laptop_niet_vers_actief()` (vraagt `ntfy_meldingen.gsm_vangt_op()`; enkel een echte `True` telt; zonder module of bij een fout het oude gedrag) en een extra poort in `check_pauze()` voor de melding. `laatste_melding_time` blijft ongewijzigd, dus de melding komt pas als Kevin echt terug is. Eén logregel per sessie.
- **Bewust niet gedaan:** `DATA_VERVAL_SECONDEN` verlagen (raakt heel Layer 5). Restpunt: `check_activity_interruption()` heeft dezelfde 3 minuten, maar zit achter Layer 5.
- **Getest:** `tests/test_session_watcher_gsm.py`, 12 tests, rood zonder de fix.

**2. Datum-terugblik over 'levenshtein', 'plus' en 'bank' (`datum_terugblik.py`)**
- Eerste echte melding van de module: het eind-tot-eind-pad (emergence, tone-pipeline, gsm-poort) is hiermee live bewezen.
- De treffer was zwak: testwoorden uit augustus ("wat is bank"). 'bank' stond NIET op de negeerlijst.
- **Snelle oplossing:** 'bank', 'plus' en 'levenshtein' toegevoegd aan `NEGEER_WOORDEN`.
- **Gebouwd (3 november 2026):** `is_testvraag()` en `MAX_WOORDEN_TESTVRAAG = 10` in `datum_terugblik.py`. Berichten die beginnen met een vast patroon ("wat is", "wat zijn", "wat betekent", "wat bedoel je met", "definieer", "definitie van", "geef een voorbeeld/synoniem/antoniem/definitie van", "zoek gelijkenissen", "gelijkenissen overlopen", "waarop lijkt", "extraheer", ook met "nova," ervoor) en niet langer dan 10 woorden zijn, tellen niet meer mee. `vind_terugblik()` telt ze in `testvragen_overgeslagen`, en de statusregel toont dat. Gewone patroon-controle, volledig symbolisch.
- **Database bekeken:** `interactions` heeft geen intent-label bij een bericht (`raw_user_message` en `intent_...` zijn aparte rijen zonder gedeeld id). Koppelen kan alleen op tijd, en dat is minder exact; daarom is de patroon-variant gekozen.
- **Getest:** `tests/test_datum_terugblik_testvragen.py`, 34 tests. Volledige suite: 3696 tests (3695 groen, 1 overgeslagen).
- De formulering "Net als de laatste dagen ging het drie maanden geleden … over …" is een gewoon sjabloon en klopt.

**Volledige suite:** 3662 tests (3661 groen, 1 overgeslagen).

---

## ✅ Punt 60a — centrale opslag- en auditroute voor automatische relaties (3 november 2026)

**Aanleiding:** de Atlas-herevaluatie van 2 november 2026 wees erop dat twee automatische schrijvers relaties rechtstreeks aan een sense toevoegden, zonder audit-regel: `TeachEngine._auto_extract_is_a` (`core/semantic.py`) en `WikipediaTeacher._teach_word` (`modules/knowledge/wikipedia_teacher.py`). Alleen `RelationEngine.add_relation()` schreef een `relation_add` in het `audit_log`.

**Gebouwd:**
- Nieuwe methode `ConceptStore.add_auto_relation(word, sense, rel) -> bool` in `core/semantic.py`. Ze doet wat beide schrijvers vroeger zelf deden (een doelwoord dat al in de sense staat wordt overgeslagen, ook een afgewezen) en schrijft er nu een `relation_add`-regel bij in het `audit_log` van het concept, in hetzelfde formaat als `RelationEngine._audit_relation()`. Ze werkt ook `metadata.updated_at` bij. Een relatie zonder `target` wordt geweigerd.
- De methode slaat zelf NIET op; de aanroeper roept `store.save()` aan, zoals voorheen.
- `_auto_extract_is_a` en `_teach_word` roepen nu allebei `add_auto_relation()` aan. Het gedrag naar buiten is gelijk gebleven (zelfde relaties, zelfde `status: "unverified"`, zelfde bron-namen `auto_extract` en `wikipedia`). Nieuw is alleen de audit-regel.

**Getest:**
- `tests/test_auto_relatie_audit.py`, 5 tests: toevoegen met audit, dubbel doelwoord zonder tweede audit, afgewezen doelwoord komt niet terug, relatie zonder doelwoord wordt geweigerd, en `auto_extract` schrijft een audit-regel.
- Volledige suite op Kevins machine: 3700 geslaagd, 1 overgeslagen.
- Live: `teach walrus een zeezoogdier met lange slagtanden` gaf in `concepts.json` een relatie `is_a → zeezoogdier` (`auto_extract`, `unverified`) plus een `relation_add` met `source: auto_extract` en een bijgewerkte `updated_at`. De Wikipedia-route is nog niet live getest (zelfde methode).

**Wat deze test ook liet zien (nu punt 64 en 65 in `nova_state.md`):**
- De zin "een vuurtoren is een toren die schepen waarschuwt met licht" ging langs de relatieparser en bewaarde alleen de relatie. De definitie bleef `"unknown"`.
- Na "welke betekenis van toren?" stond in de relatie alleen `target: "toren"`, zonder sense-nummer.

- **Bewust niet gedaan:** bestaande relaties kregen geen audit-regel met terugwerkende kracht. Nagelopen op 3 november 2026: er zijn geen andere plekken die relaties buiten `add_relation()` en `add_auto_relation()` om wegschrijven; de Wikipedia-refresh (`wikipedia_teacher.py`) heeft sinds bug #48 zijn eigen audit-regel `wikipedia_refresh`.

---

## ✅ Punt 60b — reden meegeven bij `weerleg` (3 november 2026)

**Aanleiding:** Atlas-herevaluatie van 2 november 2026. `reject_sense`, `reject_concept` en `reject_relation` in `core/semantic.py` accepteerden al een `reason` en bewaarden die in het audit-log, maar de drie weerleg-handlers in `core/intent_router.py` gaven er nooit een mee, dus een afwijzing had geen uitleg.

**Gebouwd (`core/intent_router.py`):**
- Nieuwe statische methode `IntentRouter._splits_reden(rest)`: haalt een optioneel `reden: ...`-deel van het einde van het commando af (hoofdletters en spaties rond de dubbele punt maken niet uit) en geeft `(rest, reden)` terug, of `(rest, "")` zonder reden.
- `_verwerk_weerleg_concept`, `_verwerk_weerleg_relatie` en `_verwerk_weerleg_betekenis` roepen die methode eerst aan en geven de reden door aan `reject_*`. Het afsplitsen gebeurt vóór de bestaande controles, zodat "weerleg concept: hond reden: x" niet meer als meerdere woorden wordt gelezen.
- Bij een gelukte weerlegging met reden voegt Nova " Reden bewaard." aan het antwoord toe.
- Syntaxis: `weerleg: hond is_a meubel reden: een hond is geen meubelstuk`, `weerleg betekenis: python 2 reden: ...`, `weerleg concept: woord reden: ...`. Zonder `reden:` ongewijzigd gedrag.
- `verwijder definitief ...` haalt een `reden:` ook weg, maar gebruikt hem niet (na een harde verwijdering is er geen record meer om hem aan te hangen).

**Getest:**
- `tests/test_weerleg_reden.py`, 9 tests (3 op de hulpmethode, 6 op de drie handlers met en zonder reden). In mijn testkopie waren de 6 tests met reden rood zonder de wijziging.
- Volledige suite op Kevins machine: 3709 geslaagd, 1 overgeslagen.
- Live: `weerleg: vuurtoren is_a toren reden: testje` gaf een `relation_rejected`-regel met `old_value: confirmed`, `new_value: rejected` en `reason: "testje"` in het `audit_log`.

- **Help-tekst:** `reden:` staat nu in `help semantic` (`modules/help/topics/semantic.py`), met een extra controle in `tests/test_help_semantic.py`.

---

## ✅ Punt 60c — bevestigd en onbevestigd onderscheiden in antwoorden (3 november 2026)

**Aanleiding:** Atlas-herevaluatie van 2 november 2026. Relaties met `status: "unverified"` (automatisch afgeleid of van Wikipedia, nooit door Kevin bevestigd) telden mee in de redeneerketens en Nova beantwoordde "is een hond een dier" met een gewoon "Ja", zonder te zeggen dat dat op een onbevestigde bron rustte. Alleen de zekerheidsvragen (`uncertainty.py`, "hoe zeker ben je dat…") maakten dat onderscheid al.

**Gebouwd (`core/semantic.py`, `ReasoningEngine`):**
- `BRON_NAAM`: leesbare namen voor de bron van een relatie (Wikipedia, "een automatische afleiding uit een definitie", "een automatische gok").
- `_onbevestigde_schakels(relation_type, pad)`: loopt de schakels van een gevonden pad na en geeft de schakels terug waarvan geen enkele niet-afgewezen relatie `confirmed` is. Zonder `store` (oude tests met stub-objecten) geeft ze een lege lijst. Tijdelijke aannames (`stel dat…`) staan niet in de store en tellen dus niet mee.
- `_onbevestigd_zin(relation_type, pad)`: bouwt de toevoeging: "Let op: dat heb je nog niet bevestigd (bron)." bij een directe relatie, "één schakel heb je nog niet bevestigd: a → b (bron)" of "N schakels…" bij een keten. Lege tekst als alles bevestigd is.
- `explain_is_a`, `explain_part_of` en `explain_causes` (beide "Ja"-takken) plakken die zin achter het antwoord. Negatieve antwoorden zijn ongewijzigd.

**Getest:**
- `tests/test_onbevestigd_antwoord.py`, 13 tests (is_a direct/keten/volledig bevestigd/na bevestigen/negatief, part_of, causes direct en keten, bronnamen). Alle 3470 bestaande tests in mijn testkopie bleven groen.
- Volledige suite op Kevins machine: 3723 geslaagd, 1 overgeslagen.
- Live: `is een walrus een zeezoogdier` gaf "Ja, … Let op: dat heb je nog niet bevestigd (een automatische afleiding uit een definitie)"; na `wat weet je niet zeker over walrus` en `bevestig 1` gaf dezelfde vraag het gewone antwoord.

**Bewust niet gedaan (nu punt 66 in `nova_state.md`):** lijsten ("welke soorten…", "welke onderdelen…"), `vergelijk`, `explain_related_to` en de "waarom niet"-antwoorden hebben nog geen markering.

---

## ✅ Punt 60e — einddatum bij `vergeet:` (3 november 2026)

**Aanleiding:** Atlas-herevaluatie van 2 november 2026. `KevinProfile.beeindig_preference()` accepteerde al een `datum`, maar `IntentRouter.handle_preference()` gaf er nooit een mee. `valid_until` was daardoor altijd de dag waarop Kevin `vergeet:` typte, en "dit stopte op een eerdere datum" kon niet vastgelegd worden.

**Gebouwd:**
- `IntentRouter._splits_einddatum(rest)` (statisch): haalt een optionele `per <datum>` van het einde van het commando af. Formaten `JJJJ-MM-DD` of `DD-MM-JJJJ`, ook met `/`. Alleen een `per` gevolgd door iets dat op een datum lijkt telt als einddatum, dus `vergeet: per se` blijft het woord "per se". Een onbestaande datum of een datum in de toekomst geeft een foutmelding en er wordt niets beëindigd.
- `vergeet:`-tak in `handle_preference()`: geeft de datum door aan `beeindig_preference(woord, datum)` (zonder datum blijft de oude aanroep met één argument, zodat bestaande teststubs blijven werken). Het antwoord noemt de datum: "(geldt niet meer sinds …)".
- `KevinProfile.laatste_begindatum(woord)`: geeft de laatste bekende `valid_from` van de huidige blokken, of `None` als die onbekend is. De router weigert een einddatum die ervóór ligt.
- Help-tekst: extra regel onder `vergeet:` in `modules/help/topics/algemeen.py`.

**Gevonden tijdens de live test:** `vergeet: thee per 2025/06/01` op een voorkeur die net was aangemaakt gaf een historiekregel met `valid_from: 2026-11-03` en `valid_until: 2025-06-01` (einde vóór begin). Daarom is de begindatum-controle toegevoegd; de testvoorkeur is met `wis definitief: thee` opgeruimd.

**Getest:** 12 nieuwe tests in `tests/test_intent_router_vergeet_wis.py` (stub-profiel en echt `KevinProfile` in `tmp_path`: datum doorgegeven, Europees formaat, schuine streep, meerwoordig, zonder datum, "per se", onbestaande en toekomstige datum, einde vóór begin geweigerd, einde op de begindag toegestaan, onbekend begin niet geblokkeerd). Volledige suite op Kevins machine: 3735 geslaagd, 1 overgeslagen. Live bevestigd.

---

## ✅ Punt 60d — afwijzingen ook op schrijfwijze en spelfout (3 november 2026)

**Aanleiding:** Atlas-herevaluatie van 2 november 2026. `SenseEngine.add_sense()` en `upgrade_unknown_sense()` blokkeerden een afgewezen (`rejected`) definitie alleen bij exact dezelfde tekst. "Een huisdier." of "huisdeir" kwam er als nieuwe betekenis door.

**Beslissing:** geen losse tekstovereenkomst op de hele zin. `difflib` geeft tegenstellingen een hoge score ("lange" tegenover "korte" slagtanden 0,89, "vier" tegenover "twee" poten 0,87, "rood" tegenover "groen" 0,89). Een geblokkeerde definitie komt enkel terug via Kevins uitdrukkelijke bevestiging, en die heractiveert de OUDE betekenis. Een te losse vergelijking kost dus echte, goede definities.

**Gebouwd (`core/semantic.py`):**
- `definitie_gelijkenis(a, b)` geeft "exact", "genormaliseerd" of "spelfout", of `None`.
  - "genormaliseerd": gelijk na kleine letters, zonder leestekens en zonder lidwoorden (een, de, het, 't).
  - "spelfout": evenveel woorden, precies één verschilt, en dat woord lijkt op het andere (difflib >= 0.85 op dat ene woord).
- `add_sense()` en `upgrade_unknown_sense()` gebruiken die functie voor rejected senses (een "unknown"-placeholder telt niet). Het "blocked"-signaal heeft nu ook `match`.
- Imports `re` en `difflib` bovenaan toegevoegd.

**Getest:**
- `tests/test_afwijzing_op_betekenis.py`, 20 tests: herkende gevallen, tegenstellingen die NIET gelijkgesteld worden, add_sense (andere schrijfwijze, spelfout met automatische bron, geblokkeerde sense blijft ongewijzigd, ander kernwoord mag wel, niet-afgewezen sense niet geblokkeerd, placeholder), en het upgrade-pad.
- Volledige suite op Kevins machine: 3755 geslaagd, 1 overgeslagen.
- Live met 'kameel': `teach kameel Een huisdier` na een weerlegging gaf de bevestigingsvraag met de oude tekst; `nee` hield het afgewezen; `teach kameel een zoogdier met twee bulten` werd wel toegevoegd.

**Bewust niet gedaan:** synoniemen en herformuleringen worden niet gelijkgesteld (punt 62a, na benchmark 61). De melding voor automatische bronnen zegt nog "dezelfde betekenis", ook bij een bijna-gelijke tekst.

---

## ✅ Punt 60f — meer tegenstrijdigheden opsporen (3 november 2026)

**Aanleiding:** Atlas-herevaluatie van 2 november 2026. `find_contradictions()` controleerde enkel onverenigbare categorieën bij DIRECTE ouders (dier/meubel) en `part_of`-cirkels. Daarnaast raadde `contradiction_checker.py` het soort conflict uit de vorm van de lijst (`word in conflict`), waardoor een `is_a`-cirkel een niet-werkende `part_of`-suggestie zou krijgen.

**Gemeten (kopie van de kennisgraaf van 2 november, 1234 concepten):** 0 conflicten van welke soort ook: geen `is_a`-cirkels, geen botsing via voorouders, geen synoniem+antoniem, geen `is_a`+`part_of` naar hetzelfde doel, geen relaties naar zichzelf. Het werk is dus een vangnet voor als de automatische schrijvers (Wikipedia, `auto_extract`) meer onbevestigde relaties toevoegen.

**Gebouwd:**
- `core/semantic.py`, `ReasoningEngine.find_contradictions()`: elk conflict heeft een `type` (`categorie`, `part_of_cirkel`, `is_a_cirkel`, `geerfde_categorie`, `synoniem_antoniem`). Nieuw: `is_a`-cirkels (ook zelfrelatie), botsing via voorouders (groep die al als directe botsing gemeld wordt, wordt overgeslagen; veld `via` bevat per voorouder de directe ouder), en synoniem+antoniem van hetzelfde woord (alfabetisch eerste woord meldt, dus één melding per paar).
- `modules/knowledge/contradiction_checker.py`: `_conflict_sleutel()` houdt de oude sleutel voor `categorie`/`part_of_cirkel`/geen type (spam-state blijft geldig) en zet bij de nieuwe types het type ervoor. `_is_part_of_cirkel()` gebruikt het type als dat er is. `_bouw_melding_regel()` heeft meldingen en `weerleg:`-suggesties voor de drie nieuwe soorten.
- `modules/debug/debug_commands.py`: het commando `contradicties` gebruikt de suggestie van de checker i.p.v. altijd "weerleg … is_a …".

**Getest:**
- `tests/test_tegenstrijdigheden_60f.py`, 20 tests: type-veld, cirkels (direct, langere keten, geen vals alarm bij een gewone keten, verdwijnt na weerleggen), geërfde botsing (geen dubbele melding bij directe botsing, geen vals alarm binnen een keten), synoniem+antoniem (ook geen dubbele melding), meldingen, sleutels.
- Volledige suite op Kevins machine: 3775 geslaagd, 1 overgeslagen.
- Live: `kameel is een walrus` en `walrus is een kameel` (beide bevestigd met "ja"), `contradicties` toonde de cirkel vanuit beide woorden met een werkende suggestie; na `weerleg: walrus is_a kameel` was de cirkel weg.

**Bewust niet gedaan:** blokkeren bij het toevoegen (alleen achteraf-detectie), `causes`-lussen (terugkoppeling bestaat echt), antoniem-symmetrie en `has_part`/`part_of`-spiegels (56 gevallen in de kopie, geen fouten maar ontbrekende gegevens).

**Gevolg voor "stel dat…":** de hypothese-module vergelijkt conflicten met en zonder aanname, dus een aanname die een cirkel of geërfde botsing veroorzaakt krijgt nu ook "Let op, dat botst: …".

## ✅ Punt 61 — taalbenchmark: taalbegrip meten in vijf taalniveaus (3 november 2026)

**Doel:** meten of Nova begrijpt wat Kevin bedoelt, ook als de zin anders is dan haar patronen, vóór er iets aan taalbegrip (punt 62) gebouwd wordt. Geen wijziging aan Nova zelf, enkel een meetinstrument. 🟢 pure Python.

**Gebouwd**
- `tools/run_benchmark.py` uitgebreid: `--taal`, `--blind`, `--taalniveau N` (minstens niveau 2, wordt automatisch gekozen); case-veld `voorvragen` (eerdere vragen in dezelfde mini-Nova, hun events tellen niet mee), `taalniveau`, `dimensie`; rapport per taalniveau en per dimensie; hulpfuncties `tel_per`, `onterechte_antwoorden`, `niet_eerlijk_onzeker`, `print_taaltabellen`; resultaatregel met `"soort":"taal"`.
- `tests/benchmark/benchmark_taalbegrip.json` (40 cases, vast) en `tests/benchmark/benchmark_taalbegrip_blind.json` (20 cases, blind).
- `tests/test_taalbenchmark.py`: 76 tests (casebestanden geldig, id's uniek, geen zin in beide sets, contextcases hebben voorvragen, onbekende woorden verbieden "ja"/"nee", tellers en exitcode).

**Ontwerpkeuze (gecorrigeerd tijdens het bouwen):** een eerste versie telde stilte (geen antwoord) als "onterecht antwoord". Dat is niet hetzelfde als stellig iets verzinnen. Nu is onterecht enkel: een verboden woord ("ja"/"nee") staat in het antwoord (exitcode 1). Stilte of een onduidelijk antwoord staat apart onder "niet eerlijk onzeker" (geen exitcode 1).

**Nulmeting:** zie `nova_state.md`, sectie Nova-benchmark. Vast 45% (18/40), blind 50% (10/20), 0 onterechte antwoorden. Grootste gaten: T2 parafrases (20%) en T4 context (12%).

**Getest:** `tests/test_taalbenchmark.py` 76 groen; `python tools/run_benchmark.py --niveau 2` en `--niveau 3` onveranderd 29/29; live `--taal` en `--blind` op battleserver gaven dezelfde cijfers als de kloon.

**Bewust niet gedaan:** de dimensie "concepten gevonden" (de runner ziet geen concepten, enkel events en tekst); geen verbeteringen aan Nova (dat is punt 62).

## ✅ Punt 62a — omhulsels rond kennisvragen herkennen (4 november 2026)

**Doel:** Nova moet dezelfde kennisvraag herkennen als Kevin hem anders formuleert ("kun je me vertellen wat een hond is", "klopt het dat een kat een zoogdier is", "welk woord betekent hetzelfde als zus"). Vastgesteld door benchmark 61: T2 (parafrases) was het grootste gat. 🟢 100% symbolisch, geen ML.

**Aanpak:** één nieuw bestand `core/language_normalizer.py` met pure functies. `normaliseer(tekst)` strip aanhalingstekens, aanhef, vulwoorden en staartjes, en probeert daarna vaste zinsvormen (31 regels plus 1 voor zinnen met aanhalingstekens). De hele zin moet door één regel gedekt worden, anders blijft ze ongewijzigd. De uitkomst is de korte vorm die de bestaande detectoren al kennen. Alleen kennisvragen. Geen woordbetekenis, geen ML; een lijst voorbehouden woorden (je, ik, dit, wat, is, ...) voorkomt dat die als begrip worden gelezen. In `intent_router.py` een stap 2E0 vóór `_verwerk_referentie` die de module aanroept (bij fout of geen regel blijft de zin ongewijzigd) en het event `language_normalized` publiceert.

**Kleine fixes in de router, onderweg gevonden:**
- `_GEEN_RELATIE_ONDERWERP` kreeg "waarom", "hoe", "waar", "wanneer", "welk", "welke", "waardoor", en patroon 2 van `detect_relation_check` controleert dat nu. Zonder dit las Nova "waarom is een zebra een dier" als een relatie tussen "waarom" en "zebra een dier" ("Ik ken 'waarom' niet").
- `_SEMANTISCHE_VRAAG_PREFIXEN` kreeg "klopt het dat ", "is het waar dat ", "is het zo dat ", "kun/kan je zeggen/vertellen wat ", "kun/kan je uitleggen ", "leg (eens) uit wat ", "vertel me wat ". De losse-woordcheck in `detect_time` zag "klok" of "tijd" ergens in de zin en antwoordde met de huidige tijd op "klopt het dat een klok tijd meet". Dat was een fout antwoord, geen gemiste intentie. Echte tijdsvragen (`hoe laat is het`, `wat is de tijd`, `klok`, `hoeveel tijd`) werken nog (4 tests).

**Bugs tijdens bouwen:** (1) de bijzin-regel gebruikte hoofdzinvolgorde ("X is een Y") in plaats van werkwoord-laatst ("X een Y is"). (2) de kale regels (`definitie_kaal`, `relatie_kaal`) stonden vooraan en slokten specifiekere regels op (`oorzaak_noemen`, `gevolg_effect`, `synoniem_voor`, `antoniem_omgekeerd`); verplaatst naar het einde. (3) de aanhalingsregel `wat betekent "X"` stond voor de specifiekere regels en verpestte "het woord regen" en "hetzelfde als"; nu achteraan en alleen als er aanhalingstekens waren.

**Benchmark-hulpmiddelen erbij:**
- `tools/run_benchmark.py`: mislukte cases gesorteerd in taalgat / stilte / kennisgat, met `Router begreep X/Y zinnen`, en veld `falen` in de jsonl. Reden: een lage score vermengde een zin die Nova niet begreep met een zin waarvan het antwoord gewoon niet in `concepts.json` staat.
- `tools/maak_blind_cases.py` (eigen zinnen naar blinde cases) en `tools/blind_naar_vast.py` (verbrande blinde cases naar de vaste set, id's doorgenummerd per niveau, dubbele zinnen overgeslagen, droog tenzij `--schrijf`).
- `tests/test_taalbenchmark.py`: blinde set mag nu leeg zijn.

**Meting:** zie `nova_state.md`, sectie Nova-benchmark ("Stand na punt 62a"). Samengevat: vaste set 41% naar 76%, echte blinde T2 maar 7% naar 20%; op 59 verse blinde zinnen begrijpt de router 68%, waarvan volledig goed 14%. Dat verschil is kennis (22 zinnen) en stilte door uitstaand netwerk (10), niet taal. 0 onterechte antwoorden. Oud technisch benchmark: niveau 2 en 3 elk 29/29.

**Getest:** `test_language_normalizer.py` (112), `test_language_normalizer_ronde2.py` ([...]: elke ronde-2-regel een voorbeeld, idempotentie, 8 zinnen die ongewijzigd moeten blijven, 3 klok-zinnen, 4 echte tijdsvragen), `test_blind_naar_vast.py` (5), `test_taalbenchmark.py` ([...]). Volledige suite: [...] geslaagd. Live: "kun je me vertellen wat een hond is" en "waarom is een zebra een dier" werken.

**Correctie, 4 november 2026:** in een eerste inschatting zei ik dat voor "hoort een X bij de Y" een nieuwe lemmatizer nodig was. Dat klopte niet: Nova heeft `_normalize_plural_if_noun` al (graafgecontroleerd) en `simplemma` in Layer 1. Ze wordt alleen niet aangeroepen op het relatiepad. Zie punt 70.

**Bewust niet gedaan en vastgelegd als punt:** meervoud op het relatiepad en de regel "hoort X bij de Y" (70); bijzinvragen als `waardoor breekt een tak` (71); kennisgaten in de graaf, doel- en omgekeerde vragen (72); eerlijk "dat weet ik niet" bij Wikipedia zonder resultaat (69, aangevuld met de bevestiging van de netwerk-stilte); onderwerp onthouden voor "en een kat?" (62d, T4 blijft 12%).

**Wat geleerd:** een hoge score op de vaste set meet vooral wat je er zelf op afstelde; de blinde set en het onderscheid taal/kennis/stilte zeggen veel meer. Beide blinde batches (69 en 59 zinnen) zijn na gebruik naar de vaste set verhuisd.

---

## ✅ Punt 62d — vervolgvragen op de laatste kennisvraag (4 november 2026)

**Probleem:** benchmark T4 (context) haalde 12%. Na "wat is een hond" begreep Nova "en een kat?" niet, en na "wat is een tijger" ook "is dat een dier" niet. De bestaande verwijzing (`_is_kale_verwijzing` in `intent_router.py`) werkt alleen voor zinnen zonder zelfstandig naamwoord ("die?", "wat is dat?").

**Eerst gemeten, dan gebouwd:** de benchmark-mini-Nova had `last_context` niet geregistreerd, terwijl het echte Nova (`core/module_loader.py`) dat wel heeft. Na het registreren bleef T4 op 12%. De conclusie was dus dat het bestaande mechanisme het niet dekt, en dat er echt iets bij moest.

**Wat gebouwd is:**
- `core/context_resolver.py` (nieuw): `herken_vraag()` en `los_op()`, pure functies met reguliere expressies. Onthoudt de LAATSTE kennisvraag als sjabloon met onderwerp ("is {x} een dier", "een zebra") en vult een vervolgzin ermee aan. Vormen: "en/dan/en dan/hoe zit het met <onderwerp>" (zelfde vraag, nieuw onderwerp), "is dat/die/dit/deze (dan) (ook) een <doel>" (zelfde onderwerp, nieuw doel), "wat is het gevolg/de oorzaak ervan/daarvan/hiervan". Een lijst woorden die nooit een onderwerp zijn ("dat", "hoe", "wat", "en", ...) voorkomt dat "en dat?" een begrip lijkt.
- `core/last_context.py`: `set_vraag()` en `get_vraag()`, plus wissen in `clear()`. Dezelfde vervaltermijn van 300 seconden.
- `core/intent_router.py`: stap 2E1 `_verwerk_vervolgvraag()` in `route()`, direct na `_verwerk_referentie`. Bij een fout of geen passende vorm blijft de zin ongewijzigd. Event `context_resolved`.
- `tools/run_benchmark.py`: de mini-Nova registreert nu `last_context`, zodat de benchmark dit kan meten.

**Meting:** T4 op de vaste set van 1/8 (12%) naar 11/12 (92%), de set is intussen gegroeid met verbrande blinde zinnen. Router begreep 145/174 (83%). 0 onterechte antwoorden. Niveau 1, 2 en 3 van de oude benchmark blijven 100%. **Eerlijke meting op een verse blinde batch van Grok (26 gesprekken): T4 5/26 (19%), Router begreep 8/26 (31%), 0 onterechte antwoorden.** Het mechanisme werkt dus voor de zinsvormen die ik ontwierp ("en een kat?", "is dat een dier", "wat is het gevolg ervan"), maar echte vervolgzinnen zijn veel gevarieerder: "waardoor ontstaat dat", "hoe zit dat met een auto", "idem voor een vis", "hoort die bij de zoogdieren", "wat dacht je van een banaan". De 92% was grotendeels afgesteld; de 19% is het getal om mee verder te werken.

**Getest:** `test_context_resolver.py` (40). Volledige suite: 4194 geslaagd, 1 overgeslagen.

**Benchmark-hulpmiddelen erbij:** `tools/maak_blind_cases.py` leest nu gesprekken van meerdere beurten (`type | beurt 1 >> beurt 2 | woorden`; de case krijgt `voorvragen` en taalniveau 4, een bewust vage vervolgzin is type `onbekend`). `tools/blind_naar_vast.py` en de test `test_vragen_zijn_niet_gedeeld_tussen_vast_en_blind` herkennen dubbels nu op vraag plus eerdere beurten, zodat "en een kat?" na een ander onderwerp een andere case is. Tests erbij in `test_maak_blind_cases.py` en `test_blind_naar_vast.py`.

**Bewust niet gedaan:** meerdere eerder besproken onderwerpen onthouden ("En wat eten die?" kan op hond én kat slaan); bij twijfel vragen wat Kevin bedoelt; kale verwijzingen zonder zelfstandig naamwoord (die blijven bij de bestaande code).

**Open gebleven:** `taal-t4-05` ("ik bedoel het schaakstuk" als antwoord op een keuzevraag): `handle_definitie_keuze` begrijpt alleen een nummer. Vastgelegd als punt 73 in `nova_state.md`.

**Open gebleven (aanvulling):** de vier families taalgaten uit de blinde batch (tweede ronde van 62d) en punt 74 (rommelige vervolgzinnen geven een onzinnige leervraag of Wikipedia-zoekopdracht).

**Wat geleerd:** een nieuwe module in de benchmark-mini-Nova moet daar ook geregistreerd zijn, anders meet de benchmark niets. En een score op zelf bedachte gevallen (92%) zegt weinig: dezelfde functie haalde 19% op zinnen die Grok bedacht. Een voorbeeld in de opdracht aan Grok werd door hem overgenomen; geef voorbeelden dus nooit in dezelfde vorm als wat je wilt testen.

---

## ✅ Punt 62d, ronde 2 en 3 — meer vervolgvormen en eerlijk terugvragen (4 november 2026)

**Aanleiding:** de eerste verse blinde batch van Grok (26 gesprekken) gaf T4 19% (Router begreep 31%). Een tweede batch (42 gesprekken, opdracht zonder voorbeeldzinnen) gaf T4 0/42 en Router begreep 12/42 (29%).

**Uitsplitsing van batch 2 (41 gesprekken van minstens twee beurten):** bij 16 werd de eerste vraag niet begrepen (8 bijzinvragen, 6 synoniemvragen "hoe noem je X anders" / "hoe heet X ook wel", plus een functievraag en een relatie zonder lidwoord), bij 17 de vervolgzin, en bij 8 waren beide begrepen maar faalde het op kennis of antwoordwoorden. Een groot deel van de lage T4-score kwam dus niet uit de vervolgzin zelf.

**Ronde 2 (`core/context_resolver.py`, `core/intent_router.py`, `core/semantic.py`):**
- Meer inleidingen voor een nieuw onderwerp: "hoe zit dat met", "wat dacht je van", "idem voor", "ok en".
- Oorzaak/gevolg met een verwijswoord: "waardoor ontstaat/komt dat", "wat gebeurt er daardoor", "wat zorgt ervoor", "wat komt er van"; synoniem: "wat is een ander woord voor" (ook afgebroken), "welk woord betekent hetzelfde".
- Punt 74 (a)+(b): `_is_vraagzin()` in `semantic.py` zodat een vraagzin nooit een leervoorstel wordt ("mag ik onthouden dat 'en wat' is een soort van …"), en een verwijzing zonder onthouden vraag geeft in de router een eerlijk "Waar heb je het over?" in plaats van een Wikipedia-zoekopdracht "ander woord voor".

**Ronde 3:**
- Ellips met een bijwoord erachter ("een nijlpaard ook?", "en boter dan?", "een mug wel?"), kale woorden ("gevolgen", "oorzaken", "ander woord", "synoniem", "hoe komt dat eigenlijk") en vulwoorden aan het eind negeren.
- `language_normalizer.py`: vijf regels erbij ("hoe noem je een jas anders", "hoe heet een school ook wel", "hoe kun je een huis ook noemen", "wat is een andere naam voor tuin", "wat is dat precies" wordt "wat is dat").
- Volgorde in `los_op()`: verwijswoorden vóór de ellips. Een test ving dat "en de effecten" anders als onderwerp "effecten" gelezen werd.
- Fout gevonden in de volle vaste-setrun: "bij" stond in de lijst woorden die nooit een onderwerp zijn, waardoor "Is een bij een insect?" niet onthouden werd en "een wesp ook?" faalde. Met lidwoord is "bij" nu wel een onderwerp.

**Meting:** na ronde 3 op de vaste set (242 zinnen): Router begreep 193/242 (80%), T4 26/79 (33%), totaal 40%, 49 taalgaten, 31 stiltes, 65 kennisgaten, 0 onterechte antwoorden. Deze cijfers zijn afgesteld op de twee batches; er is bewust geen derde verse batch gemeten.

**Getest:** `test_context_resolver_ronde2.py` (54), `test_taalronde3.py` (49). Volledige suite: 4371 geslaagd, 1 overgeslagen.

**Bewust niet gedaan en vastgelegd:** "en dan?" en "en wat dan" (dubbelzinnig); beschrijvende verwijzingen ("dat ding", "dat orgaan"; kennis nodig, punt 72); "hoort die bij de zoogdieren" (punt 70); "is dat fruit" zonder lidwoord; "waardoor smelt dat" (punt 71); de meetregel voor vage vervolgzinnen (punt 75, nog niet aangepast).

**Wat geleerd:** vaste vormen voor vervolgvragen zijn een loopband: elke batch toont nieuwe zinsvormen en verbrandt zichzelf. De grotere winst zit in bijzinvragen (punt 71), want de helft van de onbegrepen eerste vragen zat daar, en in kennis in `concepts.json`. Splits een lage score altijd in eerste vraag, vervolgzin en kennis voordat je regels bouwt.

---

## ✅ Punt 71 — vragen met een gebeurtenis als onderwerp (4 november 2026)

**Aanleiding:** 11 zinnen in de blinde sets ("waardoor breekt een tak", "wat gebeurt er als je een ballon loslaat", "wat zorgt ervoor dat ijs smelt"). Samen de grootste groep eerste vragen die Nova niet begreep.

**Wat er is gebouwd (`core/language_normalizer.py`, vijf regels in een nieuw blok F):**
- `gevolg_als`: "wat gebeurt/ontstaat/volgt er (als/wanneer/zodra/nadat) …" en "wat zou er gebeuren als …" worden "wat zijn de gevolgen van …".
- `gevolg_komt_zin`: "wat komt er van …" voor langere gebeurtenissen (de oude regel dekt maximaal drie woorden).
- `oorzaak_zorgt`: "wat zorgt ervoor dat …" wordt "wat veroorzaakt …".
- `oorzaak_maakt`: "wat maakt dat …", alleen als de gebeurtenis met een lidwoord begint ("wat maakt dat een kaars brandt"), anders kan "dat" ook aanwijzend zijn ("wat maakt dat huis zo bijzonder").
- `oorzaak_waardoor_zin`: "waardoor breekt een tak" wordt "wat veroorzaakt een tak breekt" (werkwoord naar achteren).

**Wat het NIET is:** geen begrip van de gebeurtenis. De graaf heeft geen concept "tak breekt", dus het antwoord is eerlijk "Ik ken geen oorzaken van 'tak breekt'". De taalscore stijgt, Nova's kennis niet. Echt antwoorden vraagt een gebeurtenisrepresentatie of zinsontleding (🔴).

**Bescherming:** een gebeurtenis die over Nova zelf gaat (ik, mij, jij, nova, update, herstart, uitzetten, geheugen, stroom, enz.) wordt niet herschreven. Een beginnend "je" telt als "men" en dan moeten er minstens drie woorden volgen, anders is "wat gebeurt er als je stopt" waarschijnlijk een vraag aan Nova. Een kale verwijzing ("wat gebeurt er als dat gebeurt", "waardoor smelt dat") blijft ongemoeid.

**Meting:** 11 van 11 zinnen uit de lijst geven nu een eerlijk antwoord in plaats van de fallback; 2 eigen zinnen ("wat gebeurt er als het regent", "wat gebeurt er als je te veel koffie drinkt") idem; "wat gebeurt er als ik je uitzet" blijft terecht ongemoeid. Niveau 1/2/3 bleven 100%, T2 16/16. Dit zijn zinnen waarop de regels zijn gebouwd, dus geen verse meting.

**Getest:** `tests/test_bijzinvragen71.py` (34 tests, waaronder de bescherming voor Nova zelf, de oude regels die blijven winnen, idempotentie en een test door de echte router en chat). Twee zinnen in `test_language_normalizer_ronde2.py` verwachtten nog dat bijzinvragen onaangeroerd bleven en zijn aangepast.

**Bewust niet gedaan:** "waarom smelt sneeuw" ("waarom"-vragen zijn dubbelzinnig met relatievragen), "wat maakt dat" zonder lidwoord ("wat maakt dat kaarsen branden"), en vragen over Nova zelf die toevallig niet in de lijst woorden staan ("wat gebeurt er als je een nieuwe functie krijgt" wordt nog herschreven). Een lidwoord vooraan verdwijnt in het antwoord ("het regent" wordt 'regent').

**Wat geleerd:** de aanpak was klein omdat de bestaande vragen "gevolgen van X" en "wat veroorzaakt X" al een woord als tekst accepteren; de regel hoefde alleen de vorm te herkennen. Dezelfde route breekt als de gebeurtenis later een eigen concept krijgt.

---

## ✅ Punt 72a, eerste deel — kennisgaten-logboek (4 november 2026)

**Aanleiding:** Nova logt zinnen die ze niet begrijpt (`unmatched_intents.jsonl`), maar niet de keren dat ze de vraag wel begrijpt en het antwoord niet kent ("Ik ken geen oorzaken van 'modder'"). De 82 kennisgaten van de benchmark komen uit de woorden van Grok, niet uit Kevins eigen vragen, en Kevin praat nog weinig met Nova.

**Wat er is gebouwd:**
- `modules/knowledge/kennisgaten_log.py`: luistert op `raw_user_message`, `layer4_response` en `chat_response`; één regel per bericht in `data/kennisgaten.jsonl`. Eén aparte module in plaats van aanpassingen in `chat.py`, omdat de "ik ken …"-antwoorden uit meerdere plekken komen (`chat.py`, `intent_router.py`, `concept_overview.py`, `wikipedia_teacher.py`). Auto-ontdekt door `module_loader.py`.
- `tools/kennisgaten_overzicht.py`: toont de lijst per soort, meest gevraagd bovenaan; optioneel gefilterd op soort.

**Bewust niet:** geen commando in Nova zelf (dat zou een nieuwe intent in de router vragen); geen ML; antwoorden die een andere zin gebruiken dan de patronen in `_PATRONEN` worden niet gezien.

**Getest:** `test_kennisgaten_log.py` (29). Volledige suite in mijn kopie: 4013 geslaagd.

**Volgende stap:** een paar weken gewoon praten, dan met het overzicht de meest gevraagde woorden samen invullen in `concepts.json`.

---

## ✅ Punt 70 — meervoud op het relatiepad en "hoort bij de …" (4 november 2026)

**Aanleiding:** "hoort een hond bij de dieren" en vijf gelijkaardige zinnen stonden als taalgat in de benchmark; ook "is een hond een dieren" gaf "ik kan niet bewijzen dat 'hond' een 'dieren' is", terwijl Nova meervoud wel kende (`TeachEngine._normalize_plural_if_noun`) maar op het relatiepad niet gebruikte.

**Wat er is gebouwd:**
- `core/language_normalizer.py`: regel `relatie_hoort_bij`: "hoort/behoort/valt X bij/tot/onder de Y" wordt "is een X een Y", alleen als Y een meervoud lijkt (eindigt op -en of -s, minstens vier letters). Enkelvoud ("hoort een wiel bij een auto") kan `part_of` of "hoort erbij" zijn en blijft ongemoeid. Dit sluit ook (a-rest) van punt 62 af.
- `modules/chat/chat.py`: `_enkelvoud()` zet het laatste woord van source en target van meervoud naar enkelvoud in `on_relation_check`, behalve als het woord zelf al een concept is ("plaats" wordt nooit "plaat").
- `core/semantic.py`: `_normalize_plural_if_noun` kent nu dubbele medeklinker (landschappen → landschap), lange klinker (bomen → boom, tomaten → tomaat), enkelvoud op -e (groenten → groente) en auto's → auto, telkens alleen als het enkelvoud al een concept is en het woord zelf niet.
- `core/context_resolver.py`: "hoort die bij de zoogdieren" na een vraag over een woord met lidwoord gebruikt het onthouden onderwerp.

**Getest:** `test_meervoud70.py` (35). Twee oude tests aangepast, die vastlegden dat deze zin NIET herschreven werd (`test_language_normalizer_ronde2.py`). Volledige suite in mijn kopie: 4047 geslaagd.

**Meting (vaste set van 242 zinnen):** Router begreep 211 (87%) naar 217 (90%), taalgaten 31 naar 25, totaal geslaagd 98 (40%) naar 102 (42%), T2 36/112 naar 39/112, T4 27/79 naar 28/79, 0 onterechte antwoorden; niveau 1/2/3 bleven 100%.

**Bewust niet:** "bij de buren" of "bij de ouders" (meervoud, maar geen klasse) wordt ook als `is_a` gelezen en antwoordt dan "Nee, een kat is geen buur" in plaats van niets; "hoort X bij Y" zonder "de" + meervoud; "kun je zeggen of een hond bij de dieren hoort" (andere zinsvorm); `behoort`/`valt` met enkelvoud.

**Wat geleerd:** de aanpak van het oude punt (de functie die er al was op het nieuwe pad aanroepen) werkte; de spellingsregels zijn bewust voorzichtig: alleen als het enkelvoud al in `concepts.json` staat en het woord zelf geen concept is.

### 4 november 2026 — Punt 69: eerlijk "dat weet ik niet"
- Diagnose: echt Nova antwoordt al eerlijk bij onbekende woorden en fallbacks; de benchmark liet die lagen weg
  en telde dan "stilte". Eén echt gat: causes-check met onbekend onderwerp gaf "ik kan niet bewijzen…".
- core/semantic.py `explain_causes`: onbekend onderwerp zonder gevolgen → "Ik ken 'X' niet, dus ik kan dat niet beoordelen."
- tools/run_benchmark.py: `--met-antwoordlaag` + `ANTWOORDLAAG_MODULES`; vaste random-seed per vraag.
- Bewust niet gewijzigd: onbekend DOEL ("tijger een glorbix"), want doelen in de graaf hoeven geen concept te zijn.
- Eerlijke bevinding: zonder vaste seed wisselde T5 per run (3 van de 5 fallback-zinnen bevatten geen
  "ken/weet"); dat is een eigenschap van de generieke fallback, geen taalfout.
- Meting in de testkopie (46 cases): standaard 91% / `--met-antwoordlaag` 98%, T5 8/8, 0 stilte.
- Tests: tests/test_onbekend69.py (9).

### 5 november 2026 — Punt 72d (samengestelde relatievraag) en punt 75 (meetregel vage vervolgvragen)
- `modules/chat/chat.py`: `import re`, nieuwe `_splits_doel()` en een splitsing in `on_relation_check`: "is een kat een dier en een zoogdier" wordt per deel gecontroleerd; "Ja" alleen als alle delen kloppen.
- `tools/maak_blind_cases.py`: `VAAG_WOORDEN` (ken/onbekend/weet/idee + snap, kom ik niet uit, geen antwoord, waar heb je het over) enkel voor `vaag`-cases; T5 ongewijzigd.
- `tests/benchmark/benchmark_taalbegrip.json`: 10 cases rechtgezet (3 fout of te streng: t4-58, t2-82, t2-43; 7 vage vervolgvragen met het ruimere criterium).
- Eerlijke bevinding: het criterium van punt 75 is gewijzigd NA het zien van de uitslag; van +11 goede antwoorden is er 1 echte verbetering, 10 zijn meetcorrecties.
- Meting (vast, met `--met-antwoordlaag`): 130 naar 141 goed (54% naar 58%), kennisgaten 87 naar 76, Router begreep 217/242 (ongewijzigd).
- Analyse kennisgaten: zie "Nova-benchmark, Stand na punt 69, 72d en 75".
- Tests: `tests/test_samengestelde_doelen72d.py` (12), `tests/test_vaag_criterium75.py` (3).

### 5 november 2026 — Punt 72a, stap 1: eerste kennis met de hand aangevuld
- `data/concepts.json`: vijf nieuwe woorden (pinguïn, struisvogel, bibliotheek, boter, zuivelproduct) en `kaas is_a zuivelproduct`.
- Meting (vast, met `--met-antwoordlaag`): 141 naar 145 goed (58% naar 60%), kennisgaten 76 naar 72, taalgaten 25 en Router begreep 217/242 ongewijzigd.
- Eerlijk: dit zijn precies de woorden waar de benchmark om vroeg; de winst bewijst dat de aanvulling werkt, niet dat Nova breder kent. Het echte signaal komt uit `data/kennisgaten.jsonl` na echte gesprekken.

### 5 november 2026 — Punt 72a, stap 2: bovenliggende woorden voor 10 woorden
- `data/concepts.json`: twee nieuwe woorden (vervoermiddel, tijdseenheid) en verbanden: orgaan en bot zijn een lichaamsdeel, bloem is onderdeel van plant, voertuig is synoniem van vervoermiddel, seconde/minuut/uur/week/jaar/eeuw zijn een tijdseenheid.
- Geen benchmarkwinst (145 goed, 72 kennisgaten ongewijzigd): deze stap maakt de graaf dieper, niet breder. Ongeveer 50 woorden krijgen via orgaan en bot de nieuwe voorouder lichaamsdeel (hart, oog, lever, long, …).
- Bewust niet gedaan, met reden: `beroep is_a werk` (dan zou elk beroep, zoals arts en piloot, een activiteit worden); `dag` en `maand` als tijdseenheid (dan ook maandag en januari); `tuin is_a plaats` (plaats betekent hier dorp of stad); lichaam, apparaat, getal, tijd, gebouw, voedingsmiddel en gevoel blijven top-woorden.
- Les: elke nieuwe `is_a` werkt door in alle woorden eronder. Vóór het plakken eerst controleren welke woorden er nieuwe voorouders door krijgen.

### 5 november 2026 — Punt 68: lege invoer negeren en één melding per cirkel
- `main.py` en `core/intent_router.py` (`route()`): een lege invoer (alleen Enter of enkel spaties) krijgt geen antwoord meer. Voorheen ging die naar de fallback en antwoordde Nova toch ("Nog lang?"). Een open pending-vraag blijft nu gewoon open.
- `core/semantic.py` (`find_contradictions`): een `is_a`- of `part_of`-cirkel wordt nog maar gemeld door het alfabetisch eerste woord van de cirkel, niet meer door elk woord. Eén cirkel is nu één melding met één `weerleg:`-voorstel (zoals bij synoniem en antoniem). Een woord dat zijn eigen soort is, blijft gemeld.
- Bestaande tests aangepast: `test_reasoning_engine_ideeen.py` (3) en `test_tegenstrijdigheden_60f.py` (2) vroegen de cirkel op bij een woord dat niet meer meldt (snaar i.p.v. gitaar, hond i.p.v. dier).
- Nieuwe tests: `tests/test_lege_invoer_en_cirkels68.py` (17); 15 daarvan falen zonder de fix.
- Beperking: de lus in `main.py` zelf is alleen met een broncontrole getest (die lus is niet los aan te roepen); het gedrag in de echte Nova is met de hand te controleren (Enter drukken).

### 5 november 2026 — Punt 67: geen commandowoorden meer als kandidaat-suggestie
- Oorzaak: Layer 1 (`word_associations_learner.py`) leert van alles wat Kevin typt, ook van de commando's zelf. "hou" staat niet in de stopwoordenlijst en werd tot "houden" teruggebracht, "wis" staat er ook niet in. Daardoor stonden "thee" en "houden" in dezelfde zin en stelde `kandidaat_suggesties.py` "hoort 'houden' daar ook bij?" voor (eerder ook "wis"). De module had naast het profiel en de cooldown geen eigen controle en geen tests.
- `modules/preferences/kandidaat_suggesties.py`: nieuwe methode `_is_geschikte_kandidaat()` met twee lagen. (1) Negeerlijst `NEGEER_KANDIDATEN` (hou/houden, haat, lust, vind, wis, onthouden, leuk, favoriet, ...) plus de gedeelde stopwoorden. (2) Concept-filter: de kandidaat moet al een concept zijn in `concepts.json` (via `semantic.store.has_concept`). Een sense-sleutel als "python#2" wordt op het kale woord getoetst. Zonder `semantic` staat laag 2 uit en werkt de module als voorheen.
- `core/module_loader.py`: prikt `semantic` in bij `kandidaat_suggesties` (naast `kevin_profile` en `word_associations`).
- Bewust niet gedaan: `core/nl_stopwoorden.py` aanpassen. "houden" is in andere zinnen een zinvol woord, en die lijst wordt ook door `response_pipeline.py` gebruikt.
- Gevolg: een nieuw zelfstandig naamwoord wordt pas voorgesteld als het een concept is geworden (via een fallback-zin, `teach`, `wiki` of door jou toegevoegd). De lijst met mogelijke suggesties groeit dus mee met `concepts.json`.
- Nieuwe tests: `tests/test_kandidaat_suggesties67.py` (13), met de twee echte gevallen `thee|houden` en `thee|wis`.

### 5 november 2026 — Punt 76: vervolgzinnen na oorzaak-, gevolg- en definitievragen
Aanleiding: 13 van de 25 taalgaten in de vaste set waren vervolgzinnen ("waardoor gebeurt dat", "gevolgen", "is dat fruit", "hoe ontstaat zo'n ding"). Onderzoek per case liet vier oorzaken zien, geen één.
- **A, `core/language_normalizer.py`:** "Waarom smelt sneeuw", "Waarom gaat melk schiften" (regel `oorzaak_waarom_zin`) en "Waardoor/waarom krijg je een blaar" (regel `oorzaak_krijg`) worden oorzaakvragen. Daardoor is er een onderwerp om op voort te bouwen. **Een eerdere keuze uit punt 71 ("waarom-vragen zitten er bewust niet in") is hiermee deels teruggedraaid:** "waarom" + koppel-, hulp- of modaal werkwoord ("waarom is de lucht blauw", "waarom kan een vogel vliegen") en vragen over Nova zelf ("waarom ben je boos") blijven ongemoeid. `test_bijzinvragen71.py` is daarop aangepast.
- **B, `core/context_resolver.py`:** `herken_vraag()` onthoudt nu ook gebeurtenissen van 2 tot 7 woorden ("te veel koffie drinkt", "te lang in de kou staat") en de vorm "wat is het gevolg van X". Voorheen werd alleen "wat zijn de gevolgen van X" met X van hoogstens 2 woorden onthouden, waardoor "gevolgen" een "Waar heb je het over?" gaf terwijl het onderwerp net besproken was.
- **C, `core/context_resolver.py` en `core/intent_router.py`:** "is dat fruit" (doel zonder lidwoord; alleen als het doel een bekend concept is, via de nieuwe parameter `is_concept` van `los_op()` en `IntentRouter._is_concept()`, zodat "is dat goed" nooit "is een appel goed" wordt), "waardoor/waarom smelt dat" (werkwoord + verwijzing wordt "wat veroorzaakt ijs smelt") en "hoe ontstaat zo'n ding" / "dat ding" als verwijswoord. Zonder onthouden vraag geven deze zinnen nu ook een eerlijk "Waar heb je het over?".
- **Bewust niet gebouwd (D):** "en dan?" / "en wat dan" zijn de gevolgen van de gevolgen; dat vraagt dat Nova haar vorige antwoord onthoudt. Vastgelegd als punt 77.
- **Meting** (vaste set, `--met-antwoordlaag`, `concepts.json` na stap 2): 145 (60%) naar 147 (61%), Router begreep 217 naar 226/242 (93%), taalgaten 25 naar 16, 0 onterechte antwoorden, geen case die eerder slaagde en nu faalt. Van de 2 extra goede antwoorden is er 1 echt (`taal-t4-28`); `taal-t4-77` is een meetartefact (het verwachte woord zit in de herhaalde vraag).
- **Tests:** nieuw `tests/test_vervolgzinnen76.py` (49; 28 daarvan falen zonder de fix, de rest bewaakt gedrag dat niet mag veranderen). `test_bijzinvragen71.py`: het voorbeeld "waarom smelt sneeuw" is vervangen door "waarom is de lucht blauw" en "waarom kan een vogel vliegen".
- **Les:** de 13 zinnen leken één probleem ("vervolgzinnen"), maar bleken vier verschillende oorzaken te hebben, waarvan twee in de voorvraag zaten en niet in de vervolgzin. Eerst per case de keten nalopen (voorvraag, onthouden onderwerp, vervolgzin) bespaarde een verkeerd gebouwde oplossing.

### 5 november 2026 — Punt 72b + 72c: functievragen en doelvragen, met leren
Aanleiding: 9 taalgaten in de vaste set waren "wat doet/meet X" (ook als vervolgvraag) en doelvragen ("is een boek iets om te lezen").
- **72b, `core/language_normalizer.py`:** regels `functie_doet`, `functie_doet_achter` en `functie_van` maken van "wat doet een klok", "kun je zeggen wat een klok doet" en "wat is de functie van een hart" een gewone definitievraag. Alleen kort, concreet onderwerp (hoogstens 2 woorden) en nooit over Nova zelf. Dit is geen functie-kennis: de definitie bevat meestal wat iets doet.
- **72b, `core/context_resolver.py`:** `_FUNCTIE_VERWIJZING` ("wat doet zo'n ding", "wat meet dat ding eigenlijk", "wat doet dat orgaan") na een definitie- of relatievraag met lidwoord wordt "wat is <onderwerp>".
- **72c, normalizer + `core/intent_router.py`:** de doelvragen worden canoniek ("wordt boek gebruikt om te lezen"); `detect_doel_check()` (stap 2F2, na de causale check) stuurt ze als `intent_relation_check` met `relatie="doel"`.
- **72c, `core/semantic.py`:** `ReasoningEngine.explain_used_for()` zoekt het doel eerst in `used_for`-relaties, dan als woord in de definitie (`_zelfde_woord`, grove stamvergelijking). Uitkomst: graaf, definitie, afgewezen, onbekend of niets. **Nooit een stellig nee.**
- **72c deel 3, `modules/chat/chat.py`:** `on_doel_check()`. Bij een ja uit de definitie met een werkwoord start de bestaande `start_relation_flow()` een ja/nee-vraag; niets wordt zonder ja opgeslagen. Per gesprek hoogstens één keer dezelfde vraag, want de bestaande flow onthoudt een "nee" niet.
- **Meting** (vaste set, `--met-antwoordlaag`, `concepts.json` na stap 2): 147 (61%) naar 153 (63%), Router begreep 226 naar 233/242 (96%), taalgaten 16 naar 9, 0 onterechte antwoorden. Er viel 1 case om: `taal-t4-50` (zie nova_state).
- **Tests:** nieuw `tests/test_functie_en_doelvragen72.py` (42).
- **Les:** het antwoord "Ja" op een doelvraag mag alleen uit bewijs komen (graaf of definitie). Het zoeken naar het woord in de definitie is zo grof dat een stellig "nee" nooit verdedigbaar is; dat is daarom bewust niet gebouwd.

### 5 november 2026 — "Open"-fout: alleen een bevel is een app-commando
Aanleiding: de blinde set (`blind-t2-37`, `blind-t2-70`). "wat is het gevolg van een open deur" en "wat volgt er als een deur open gaat" gaven "ik kan geen apps openen".
- **Oorzaak:** `detect_open_app()` en `detect_close_app()` in `core/intent_router.py` zochten open/start en sluit/stop ergens in de zin.
- **Oplossing:** die werkwoorden tellen alleen als bevel (begin van de zin, eventueel na een aanhef of "kun je"), via `_BEVEL_VOORAF`. `open chrome` en `hey nova open chrome` werken nog.
- **Tests:** nieuw `tests/test_open_app_alleen_bevel.py` (22).
- **Bekend, niet aangepast:** `stop met praten` blijft een sluit-commando voor een app "met".
- **Les:** een regex die een werkwoord "ergens in de zin" zoekt, pakt ook elke gewone zin waarin dat woord als bijvoeglijk naamwoord staat. De blinde set vond dit; de vaste set niet.

### 6 november 2026 — Punt 73: antwoord op een keuzevraag in woorden
Aanleiding: op "welke betekenis bedoel je?" begreep Nova alleen een nummer of rangtelwoord; "ik bedoel het schaakstuk" liet de vraag vervallen en gaf stilte (`taal-t4-05`).
- **`core/semantic.py`:** `handle_definitie_keuze()` probeert bij een niet-numeriek antwoord eerst `_keuze_uit_woorden()`. Die haalt vulwoorden en stopwoorden weg en zoekt de overgebleven woorden (met de grove stamvergelijking `ReasoningEngine._zelfde_woord`) in de aangeboden definities. Precies één treffer: die betekenis. Meerdere: één keer opnieuw vragen, daarna vervalt de vraag. Geen treffer, een vraag of een lange zin (meer dan 8 woorden of meer dan 4 inhoudswoorden): de vraag vervalt zoals voorheen.
- **Bewuste keuze:** bij 0 treffers geen herhaalde vraag, anders trekt Nova elke zin over iets anders naar de keuzevraag.
- **Tests:** nieuw `tests/test_keuze_in_woorden73.py` (15).
- **Eerlijk:** woordzoeken in de definities, geen begrip van betekenis. Een antwoord dat in geen enkele definitie voorkomt ("die uit de schaakwereld") blijft onbegrepen.

---

## 📦 Archief: bouwverslagen uit nova_state.md (verhuisd 6 november 2026)

> Letterlijke tekst van de secties die op 6 november 2026 uit `nova_state.md` zijn ingekort: Reasoning Engine (7.1b/7.5, de 6 ideeën, Fase 8), bugfixes 11-12 juli 2026, de 7-laags memory-architectuur (Layer 1 t/m 7), de Semantic-statustabellen en Semantic Fase 11, 12 en 13. Inhoudelijk ongewijzigd; alleen herhaalde tekens zoals "#10#10#10" (kopieerfout) zijn hersteld en de kopniveaus zijn een stap lager gezet. In `nova_state.md` staat nu per sectie een korte versie met de regels die nog gelden en wat nog open is. Sommige onderdelen (zoals Fase 8 en de reasoning-ideeën) staan ook al elders in dit bestand; dit is de volledige versie.

### 🧩 Reasoning Engine — Fase 7.1b/7.5 uitbreidingen (12 juli 2026)

Twee nieuwe, symbolische uitbreidingen op de bestaande Reasoning Engine (`semantic.py`, `ReasoningEngine`-klasse), gebouwd en getest in dezelfde sessie waarin een reeks bugs in `RelationParser.parse_relation()` en `intent_router.py`'s `detect_math()` werden gevonden en gefixt (zie apart, hieronder).

#### part_of_chained / explain_part_of (sectie 7.1b)

Analoog aan het al bestaande `is_a_chained`/`explain_is_a`, maar volgt uitsluitend `part_of`-relaties i.p.v. `is_a`. Drie nieuwe onderdelen:

- `part_of_chained()` + `explain_part_of()` in `ReasoningEngine` (semantic.py)
- `part_of()` + `explain_part_of()` doorverwijzingen in `SemanticConceptsModule`-facade (semantic.py) — deze schakel ontbrak eerst en veroorzaakte een korte, snel gevonden bug (`hasattr(semantic, "explain_part_of")` gaf `False` terug)
- `detect_part_of_check()` in `intent_router.py` — herkent "is X onderdeel van Y" en "zit X in Y"
- `on_part_of_check()` handler in `chat.py`

**Getest:** live in Nova, met de keten `snaar → part_of → gitaar → part_of → orkest`. Vraag "is een snaar onderdeel van een orkest?" gaf correct: *"Ja, een snaar is onderdeel van orkest, want: snaar → gitaar → orkest."*

#### get_all_subtypes (sectie 7.5)

Omgekeerde `is_a`-lookup: geeft alle concepten terug die (direct of via een keten) naar een gegeven categorie verwijzen. **Let op:** dit is niet hetzelfde als de `is_a`-relatie zelf omdraaien (dat zou inhoudelijk fout zijn — "dier is_a grizzlybeer" klopt niet) — het is een aparte query die de bestaande relatie-graaf omgekeerd doorloopt door alle concepten te checken met de al bestaande `is_a_chained()`.

- `get_all_subtypes()` in `ReasoningEngine` (semantic.py)
- Doorverwijzing in `SemanticConceptsModule`-facade
- `detect_subtypes_query()` in `intent_router.py` — herkent "welke soorten X ken je", "noem soorten van X", "wat zijn allemaal X"
- `on_subtypes_query()` handler in `chat.py`

**Getest:** live in Nova, "welke soorten dier ken je?" gaf correct 16 concepten terug (hond, huiskat, octopus, honingbeer, grizzlybeer, zoogdier, kat, wolf, weekdier, beer, bruine beer, paard, kip, vogel, tijger, roofdier).

#### Reasoning Engine Ideeën — alle 6 afgerond (8 augustus 2026)

De 6 losse vervolgideeën uit `reasoning_engine_ideeen_roadmap.md` (ontstaan 12 juli 2026 tijdens het bouwen van `part_of_chained`/`get_all_subtypes`) zijn allemaal gebouwd, en op 5 van de 6 live in Nova bevestigd. Bouwvolgorde: 1, 2, 5, 3, 6, 4 (afhankelijkheden eerst — #6/#4 bouwen voort op #1/#2).

- **#1 `get_all_parts(target)`** — spiegel van `get_all_subtypes()`, maar simpeler (geen volledige scan nodig, part_of wijst al klein→groot). Nieuw intent `detect_parts_query()`/`on_parts_query()`. Live getest: fiets (12 onderdelen), lichaam (bevestigt keten oog→hoofd), huis (bevestigt keten pan→keuken).
- **#2 `related_to_chained()`/`explain_related_to()`** — eigen `MAX_DEPTH_RELATED = 4` (i.p.v. de gedeelde `MAX_DEPTH = 6`), want related_to is een losse associatie i.p.v. een harde logische relatie. **Herbouwd van depth-first naar breadth-first (BFS)** na een live gevonden bug: bij een concept met zowel een direct als een omweg-pad naar hetzelfde doel gaf depth-first niet altijd het kortste pad terug. Nieuw intent `detect_related_to_check()`/`on_related_to_check()`.
- **#5 "waarom niet"-uitleg** — nieuwe gedeelde hulpmethode `_geen_bewijs_met_alternatief()`, toegepast op alle drie `explain_is_a`/`explain_part_of`/`explain_related_to`. Toont bij een negatief antwoord de eerste/dichtstbijzijnde bekende relatie als alternatief (Kevin's keuze: enkel de eerste, geen opsomming). Geen wijziging aan intent_router.py's bestaande lidwoord-vereiste patronen (verruimen bleek regressierisico op te leveren tegen bestaande identity-/math-patronen).
- **#3 part_of-cirkeldetectie** — `find_contradictions()` uitgebreid naast de bestaande is_a-check. Bewust ENKEL achteraf-detectie via de bestaande periodieke achtergrondcheck, geen preventieve blokkade. Bijvangst: `contradiction_checker.py`'s `_bouw_melding()` gaf bij een part_of-conflict altijd een niet-werkende `weerleg: ... is_a ...`-suggestie — gefixt met nieuwe `_is_part_of_cirkel()`/`_bouw_melding_regel()`. Niet live getest in Nova zelf, wel volledig gedekt door pytest.
- **#6 `compare_concepts()`** — vergelijkt ALLE relatietypes (niet enkel is_a) tussen 2 concepten, gedeeld/enkel_a/enkel_b per type, lege types weggelaten. Nieuw intent `detect_compare_concepts()`/`on_compare_concepts()`. Live gevonden en gefixte routing-bug: "wat is het verschil tussen X en Y" werd afgevangen door detect_definition()'s brede "wat is "-prefix — opgelost door de check daar binnenin te verplaatsen (zelfde patroon als de bestaande overview_prefixes-tak).
- **#4 `get_all_parts_with_property()`** — multi-hop-combinatie van #1 + `get_properties()`. Bewust dit ene, specifieke patroon i.p.v. een generieke combinatiemachine (zie "Volgende stappen" voor de generieke uitbreiding als toekomstig vervolgpunt). Live gevonden en gefixte, ernstigere routing-bug: de triggerzin bevatte het woord "zijn", wat `semantic.py`'s `RelationParser` al herkende als is_a-patroon in `_detect_relation()` (stap 9 van route(), vóór de intent-tabel). Kon niet binnen een bestaande detect_-functie opgelost worden (het conflict zat in een andere module) — opgelost als nieuwe, vroege stap 7B in `route()`, zelfde patroon als de bestaande help/uitleg-stappen 2C/2D.

**Nieuwe testsuite:** `tests/test_reasoning_engine_ideeen.py`, 33 tests, volledige dekking van alle 6 ideeën. Volledig bouwverslag incl. alle 3 gevonden routing-bugs: zie `nova_changelog.md`.

---

### 🧩 Reasoning Engine — Fase 8: Causal Reasoning (11 oktober 2026)

Afgerond in drie onderdelen, puur symbolisch (ML was toegestaan maar niet nodig: een keten moet naloopbaar blijven). 87 nieuwe tests: `test_causal_reasoning.py` (38) en `test_causal_check.py` (49).

**Ontwerpkeuzes, afwijkend van `semantic_extension_roadmap.md`:**
- GEEN aparte `causal_relations`-opslag met `strength`. Het bestaande relatietype `causes` wordt hergebruikt, zodat tombstone, trust-state en audit blijven werken. De `strength` uit de roadmap is het bestaande veld `confidence`.
- GEEN "sterkste link"-keten (één lijntje), maar een boom van alle gevolgen, in dezelfde stijl als `get_all_subtypes()`/`get_all_parts()`.
- Nova leert geen oorzaken zelf: ze kan enkel ketens nalopen die Kevin haar leerde. Een model dat oorzaken uit tekst haalt hoort bij Fase 11 en zou enkel voorstellen doen die Kevin bevestigt.

**8.1 — alle gevolgen/oorzaken:** `get_all_effects(X)` en `get_all_causes(X)` in `ReasoningEngine`. Breadth-first, dus het pad is altijd het kortste, elk woord komt 1x voor en een cirkel kan nooit een oneindige lus geven. Eigen diepte `MAX_DEPTH_CAUSAL = 4` (korter dan `MAX_DEPTH = 6`: causale ketens worden snel speculatief). Intents: "wat zijn de gevolgen van X" / "waartoe leidt X" → `intent_effects` → `on_effects()`; "wat veroorzaakt X" / "wat zorgt voor X" / "wat leidt tot X" → `intent_causes` → `on_causes()`. **Bewuste gedragswijziging:** "wat veroorzaakt X" gaf voorheen de GEVOLGEN van X (`get_causes()`, verkeerde richting), nu de OORZAKEN. Eigen Layer 2-topics `oorzaken_<woord>` en `gevolgen_<woord>`. `detect_time()` kreeg de nieuwe voorvoegsels in `_SEMANTISCHE_VRAAG_PREFIXEN` ("waartoe leidt tijd" is geen klokvraag).

**8.2 — check-vraag:** `detect_causes_check()` herkent "leidt X tot Y", "veroorzaakt X Y", "zorgt X voor Y" en "kan X Y veroorzaken", als eigen vroege stap 2F in `route()` (vóór de intent-tabel, zodat "leidt regen tot tijd" niet door een klokwoord wordt opgevangen). X moet 1 woord zijn en geen voornaamwoord/stopwoord (`_GEEN_RELATIE_ONDERWERP`). Event `intent_causes_check` → `on_causes_check()` → `explain_causes()`. `explain_causes()` gebruikt `get_all_effects()`: dezelfde diepte als de gevolgenlijst, dus wat in "gevolgen van X" staat bewijst ook "leidt X tot Y". Bij "nee" noemt Nova het eerste bekende gevolg (`_geen_bewijs_met_alternatief()`, nu ook voor `causes`). Leerzin: " leidt tot " is toegevoegd aan `RelationParser`. Bevestigingszinnen zijn Nederlands: `RelationFlowEngine._REL_TEKSTEN` vervangt de lokale `rel_text` in `_ask_confirm()` (`causes` ontbrak daar, Nova zei "causes").

**8.3 — formulering en cirkels (punt 33):** een directe oorzaak blijft "Ja, X veroorzaakt Y."; een keten van 2+ schakels wordt "Waarschijnlijk wel: X leidt tot Y, via: ...". De zekerheid uitrekenen (confidences vermenigvuldigen) is bewust niet gebouwd: vrijwel alles staat nu op 1.0. **Bewust GEEN cirkeldetectie voor `causes` in `find_contradictions()`:** anders dan een part_of-cirkel is een causale kringloop (stress → slecht slapen → stress) niet logisch onmogelijk. `TestCausaleCirkelIsGeenContradictie` legt dit vast, zodat niemand het later per ongeluk "repareert".

**Live bevestigd (11 oktober 2026):** regen → modder → uitglijden geleerd via een gewone zin; alle 4 zinsvormen van de check, "waarom niet" met alternatief, "leidt regen tot tijd" geen klokantwoord, "modder leidt tot slecht humeur" gaf de Nederlandse bevestigingsvraag en bij "nee" bleef alles ongewijzigd.

**Nog open:**
- Layer 7: gecontroleerd — geen whitelist nodig; label `causes_check` en prefix-takken `oorzaken_`/`gevolgen_` toegevoegd in emergence_engine.py (+5 tests in test_emergence_causal_labels.py).
- Bug #49 (valse bevestiging in `handle_confirm()`) blijft open: de bevestigingstekst is wel Nederlands, maar de return van `add_relation()` wordt nog steeds niet gelezen.

---

### 🐞 Bugfixes buiten de reguliere bug-tabel (11-12 juli 2026)

Tijdens het testen van bovenstaande Reasoning Engine-uitbreidingen kwamen twee onafhankelijke, niet eerder gedocumenteerde bugs naar boven:

**1. `RelationParser.parse_relation()` (semantic.py) — geen zin-/bijzin-afkapping.**
Bij het leren van een `is_a`-relatie uit een langere tekst (bv. een geplakte alinea van meerdere zinnen) werd het object niet afgekapt bij de eerste zinsgrens, waardoor de VOLLEDIGE rest van de tekst als relatie-target werd opgeslagen. Voorbeeld: "Een vulkaan is een berg waaruit... [nog 4 zinnen]" werd letterlijk als één object opgeslagen. Twee deel-fixes:
    - Afkapping bij zinseinde-tekens (`.`, `!`, `?`, newline)
    - Afkapping bij bijzin-markers (`waaruit`, `waarbij`, `waarvan`, `waarmee`, `waarop`, `waar`, `die`, `dat`, `wat`, `wie`)

Resultaat: van een hele alinea wordt nu enkel het eerste, korte kernbegrip overgehouden (bv. "vulkaan is_a berg" i.p.v. de volledige alinea). Bekende, geaccepteerde beperking: bij meerdere leerbare zinnen in één geplakte tekst wordt enkel de eerste zin verwerkt, de rest wordt genegeerd (geen crash, gewoon geen actie) — dit was nooit anders en is geen regressie.

**Opruiming nodig geweest:** Nova's `ensure_concept`-mechanisme (hetzelfde dat `levend wezen` ooit als auto-placeholder aanmaakte) had de kapotte, te lange test-targets automatisch als eigen concepten vastgelegd in `concepts.json` — inclusief één concept met een 470 tekens lange naam. Deze zijn achteraf handmatig opgeruimd.

**2. `detect_math()` (intent_router.py) — geen woordgrenzen bij math_keywords.**
De check `if any(k in t for k in math_keywords)` gebruikte een kale substring-check zonder woordgrenzen. Hierdoor werd het woord "toestand" (bevat "tan") foutief herkend als de wiskundefunctie `tan()`, waardoor bv. "IJs is een materietoestand" naar de math-module werd gerouteerd in plaats van als relatie-leerzin herkend te worden. Fix: `re.search(rf"\b{k}\b", t)` i.p.v. de kale `in`-check.

**3. `detect_relation_check()`, `detect_part_of_check()`, `detect_subtypes_query()` (intent_router.py) — ontbrekende `_emit_topic()`-aanroepen.**
Ontdekt bij het bijwerken van `algemeen.py`'s help-tekst (12 juli 2026): drie routes in `route()` misten de verplichte `self._emit_topic(...)`-aanroep uit het vaste recept (zie "Architectuurprincipes om te onthouden" verderop). `detect_part_of_check` en `detect_subtypes_query` waren nieuw van vandaag en misten 'm simpelweg nog. **Belangrijker: `detect_relation_check` (de originele "is een hond een dier"-vraag) miste deze aanroep al langer, onopgemerkt** — dit was dus geen regressie van vandaag, maar een al langer bestaand, stil gat. Fix: alle drie routes emitten nu een topic (`relatie`, `part_of`, `subtypes`). `algemeen.py`'s patronen-sectie is aangevuld met deze drie nieuwe `topic_detected:*`-namen, en de REDENEREN-sectie met de nieuwe part_of/subtypes-commando's.

---

### 🧠 7-Laags Memory Architectuur

Nova heeft een volledig uitgewerkt 7-laags geheugen systeem.
**Layer 3 (semantic.py) en Layer 6 (personality_engine.py) zijn al klaar.**

| Laag | Module | Status | Roadmap |
| --- | --- | --- | --- |
| Layer 0 | memory.py (v2.0) | ✅ KLAAR (alle 4 fases) | memory_layer0_roadmap.md + memory_24-7_daemon_addendum.md |
| Layer 1 | word_associations_learner.py | ✅ KLAAR (alle 5 fases) | memory_layer1_roadmap.md |
| Layer 2 | pattern_matcher.p | ✅ KLAAR (alle 5 fases) | memory_layer2_roadmap.md |
| Layer 3 | semantic.py | ✅ KLAAR | semantic_roadmap.m |
| Layer 4 | response_engine.p | ✅ KLAAR (Fase 1-5, 7; Fase 6 uitgesteld) | memory_layer4_roadmap.md |
| Layer 5 | context_manager.py + activity/focus/presence_detector.py (sinds 13 sept 2026: Remote*-varianten via client_bridge.py, echte meting op Windows-laptop) | ✅ KLAAR (alle 5 fases — tijd, activiteit, focus, aanwezigheid, gewogen interruption-logic) | memory_layer5_roadmap.md |
| Layer 6 | personality_engine.py | ✅ KLAAR | identity_ROADMAP.m |
| Layer 7 | emergence_engine.py | ✅ KLAAR (alle 4 insight-types + confidence-gate + timing-gate + feedback-opslag, 22 juli 2026) | memory_layer7_roadmap.md |

**Sinds 16 augustus 2026 (punt 15, zie nova_changelog.md #42):** `reflect()` reageert nu ook GERICHT op `topic_detected:*`-events (naast de bestaande periodieke klok) via nieuwe `_on_elk_event()`/`_check_topic_sterkte()`. Nieuwe derde gate naast confidence/timing: cooldown (`EMERGENCE_TOPIC_COOLDOWN_MINUTEN = 15`, per-topic, GEDEELD tussen het gerichte pad en de periodieke klok — `data/emergence_topic_cooldown_state.json`). Zie ook `module_loader.py` hieronder voor een tijdens deze sessie gevonden en gefixte, langer bestaande dubbele-instantie-bug.

**Bouwvolgorde:** Layer 0 eerst (foundation), dan 1 → 2 → 4 → 5 → 7.
**Extra, buiten de 7 lagen:** een losse "User Preferences"-module (Kevin's voorkeuren/afkeuren) staat gepland — zie memory_user_preferences_roadmap.md

#### Layer 1 — Word Associations Learner (afgerond 4 juli 2026)

Alle 5 fases gebouwd, getest (los + binnen de echte Nova) en werkend:

| Fase | Omschrijving | Status |
| --- | --- | --- |
| 1 | Tokenization & filtering (NL-stopwoorden, eenvoudige lemmatizer) | ✅ |
| 2 | Co-occurrence tellen (sliding window, window_size=5) | ✅ |
| 3 | PMI-berekening (sigmoid-genormaliseerd naar 0-1) | ✅ |
| 4 | Opvragen/queries (get_associations, find_related, word_distance, get_word_sentiment, get_stats) | ✅ |
| 5 | Opslaan naar schijf (data/word_associations.json) + EventBus-publicatie | ✅ |

**Belangrijke afwijkingen t.o.v. de originele roadmap (memory_layer1_roadmap.md):**

- De roadmap veronderstelde dat `memory:interaction_added` één gecombineerd `{"user_input": ..., "nova_response": ...}`-object bevat. In de echte Nova luistert `memory.py` met `event_bus.subscribe("*", ...)` naar ALLE events en herverpakt elk los event (bv. `chat_message`, `chat_response`) apart. `learn_from()` filtert daarom op `event_type in ("chat_message", "chat_response")` en gebruikt de `"text"`-sleutel, niet `user_input`/`nova_response`.
- `init_module(event_bus, config=None)` is aangepast naar `init_module(event_bus, semantic_module=None)`, omdat `module_loader.py` altijd `init_module(event_bus, sem)` aanroept voor dynamische modules (dezelfde conventie als chat.py en response_pipeline.py). Er is geen apart config-systeem — `min_word_length`/`window_size` staan vast in de code, `save_path` is een losse parameter.
- `learn_from(self, interaction, event_type=None)` accepteert nu ook een tweede positioneel argument, omdat `event_bus.py` handlers standaard aanroept als `handler(data, event_type)`.
- ~~De lemmatizer is een Nederlandse *benadering*~~ — **HERZIEN (3 oktober 2026):** `lemmatize_nl()` gebruikt nu **simplemma** (opzoekwoordenboek woordvorm → basisvorm + enkele regels, MIT, pure Python, offline; geen ML-model, bij gebruik pure opzoeking; ~0.92 nauwkeurigheid voor Nederlands volgens de eigen meting van het project). Volgorde per woord: (1) `IRREGULAR_VERBS`; (2) `BESCHERMDE_WOORDEN` (nova, data, beter, slechter) of een **bestaand concept in `concepts.json`** blijft ongewijzigd — nodig omdat zowel `learn_from()` (`detect_sense`) als `response_engine.py` (`_sterkste_associatie()` → `find_related()`, geverifieerd regel 228/249) op de conceptnaam zoeken; zonder deze regel werd kat → kater, fiets → fietsen; (3) simplemma, kleine letters, "_" weg (op_bouwen → opbouwen); (4) uitkomst nog eens door `IRREGULAR_VERBS` (maakt loop/liep/lopen consistent). Zonder simplemma: stille terugval op de oude regels (`_lemmatize_regels()`), met een opstartmelding die zegt welke actief is. **simplemma moet in `requirements.txt` staan, op een exacte versie (`simplemma==2.0.0`)** — anders verdwijnt het bij een image-rebuild, of komt er stilletjes een versie met ander gedrag binnen (zo gebeurd op 3 oktober 2026 met een bereik dat 1.2.0 opleverde, zie changelog). Vergelijking vooraf met `scripts/vergelijk_lemmatizer.py` op Kevins eigen zinnen: van 83 verschillende woorden ~60 duidelijk beter, ~15 slechter (die zijn met de beschermingsregels afgevangen). Bekende restfouten: blunder → blunderen, katten blijft katten.

**Voorheen hier genoteerd als "bekend, verwacht gedrag" — ondertussen ✅ STRUCTUREEL OPGELOST (26 juli 2026, zie `nova_changelog.md`):**

- De oorspronkelijke aanname ("ruis wordt vanzelf minder dominant zodra Nova's antwoorden gevarieerder worden") bleek niet de kern van het probleem: Nova's vaste fallback-zin (en elke andere `chat_response`, zoals de greeting) werd hoe dan ook meegeleerd, ongeacht hoeveel sjabloon-variatie er is — want `learn_from()` luisterde sowieso naar `chat_response` als bron. Opgelost door Layer 1 uitsluitend nog te laten leren van `chat_message` (Kevins eigen tekst), nooit meer van Nova's eigen gegenereerde antwoorden. `data/word_associations.json` eenmalig leeggemaakt (geen opschoning achteraf mogelijk — event-herkomst wordt niet per associatie bijgehouden).

**Huidige status: actief gebruikt sinds Layer 4 (8 juli 2026).**

De module bouwt het associatienetwerk op in `data/word_associations.json` en publiceert `word_association:updated`-events. Sinds Layer 4 (`response_engine.py`) wordt `find_related()` daadwerkelijk aangeroepen bij elke definitie-vraag — zie de Layer 4-sectie hieronder voor details.

#### Layer 2 — Pattern Matcher (afgerond 5 juli 2026)

Alle 5 fases gebouwd, getest (los + binnen de echte Nova) en werkend:

| Fase | Omschrijving | Status |
| --- | --- | --- |
| 1 | Event grouping (per uur, per dag, per event_type) | ✅ |
| 2 | Pattern detection (most_common_hour, confidence, day_frequency) | ✅ |
| 3 | Anomaly detection (ongewone timing + gemiste events via achtergrondtimer) | ✅ |
| 4 | Query & predictie (is_pattern_active, predict_next_occurrence, get_anomalies) | ✅ |
| 5 | Integratie (pattern:detected event, opslaan + herladen bij opstarten) | ✅ |

**Belangrijke afwijkingen t.o.v. de originele roadmap (memory_layer2_roadmap.md):**

- De roadmap-voorbeelden (bv. `"reason": "sick"` bij anomalieën) suggereerden dat Nova zelf zou "weten" waarom iets afwijkt. Dat is bewust NIET gebouwd — Nova kan enkel zeggen DAT iets afwijkt (ongewone timing / gemist event), nooit waarom, want dat zou een verzonnen verklaring zijn.
- `detect_from()` filtert bewust enkel op `event_type in ("chat_message", "chat_response")` via een `RELEVANTE_EVENT_TYPES`-set (klasse-attribuut) — zonder deze filter werden ALLE interne pipeline-events (`pipeline_response`, `expression_inject`, `module_loaded`, ...) ook meegeteld, wat 4-5 aanroepen per gebruikersbericht gaf i.p.v. 1-2, en initieel zelfs een `RecursionError` veroorzaakte (zie hieronder).
- **Belangrijke bug, gefixt:** de eerste versie luisterde naar het letterlijke event-type `"memory:interaction_added"` als functie-argument, maar dat argument is ALTIJD die ene string (want dat is wat `memory.py` zelf publiceert) — het ECHTE, originele event_type (bv. `"chat_message"`) zit genest in `interaction["event_type"]`. Zonder deze fix, gecombineerd met het ontbreken van de `RELEVANTE_EVENT_TYPES`-filter, ontstond een oneindige recursielus tussen `memory.py` (die naar `"*"` luistert) en de events die `pattern_matcher.py` zelf publiceerde, met exponentieel groeiende geneste payloads tot een `RecursionError`.
- `"pattern:detected"` moest expliciet toegevoegd worden aan `memory.py`'s `ignore_types`-set (naast het al bestaande `"pattern_update"`) om dezelfde recursie te voorkomen bij het Fase 5-event.
- Anomaly-detectie (Fase 3) gebruikt vaste, door Kevin/Claude gekozen drempels (`MIN_OBSERVATIES_VOOR_ANOMALIE`, `MIN_CONFIDENCE_VOOR_ANOMALIE`) — geen geleerde/dynamische drempels. **Opgelost (18 juli 2026):** `MIN_OBSERVATIES_VOOR_ANOMALIE` teruggezet van de tijdelijke testwaarde 3 naar de definitieve, realistischere waarde 10.
- "Missing events"-detectie (Fase 3, Deel B) draait via een `threading.Timer`-achtergrondlus (zelfde patroon als `memory.py`'s `start_maintenance()`), en is een BENADERING: Layer 2 houdt enkel tellers per uur/dag bij, geen exacte tijdlijn per datum, dus "was dit exacte uur al geteld" wordt geschat, niet exact nagetrokken.
- **Opslag herzien (18 juli 2026):** sloeg voorheen elke 2 observaties op (`total % 2 == 0`). Nu vervangen door een echte tijdgebaseerde aanpak, zelfde principe als `memory.py`'s write-buffer: een eigen `threading.Timer`-achtergrondlus (`start_save_timer()`/`stop_save_timer()`, `SAVE_INTERVAL_SECONDS = 300`) die elke 5 minuten opslaat, maar ENKEL als er sinds de vorige tick ook echt iets veranderd is (`self._dirty`-vlag) — voorkomt onnodig schrijven bij stilte. `detect_from()` zet nu enkel nog `self._dirty = True` i.p.v. rechtstreeks `save_to_disk()` aan te roepen.
- **Nieuwe `shutdown()`-methode (18 juli 2026):** omdat opslaan nu periodiek gebeurt i.p.v. bij elke observatie, kan er bij afsluiten nog "verse", niet-weggeschreven data in het geheugen zitten (max. de laatste `SAVE_INTERVAL_SECONDS`). `shutdown()` stopt beide achtergrondtimers (`missing_event_timer` + `save_timer`) en dwingt één laatste, definitieve `save_to_disk()` af — zelfde conventie als `chess_engine.py`'s `shutdown()` voor Stockfish. Wordt automatisch opgepikt door `reboot_manager.py`'s generieke `_shutdown_external_processes()`-lus (geen wijziging daar nodig) en is expliciet toegevoegd aan het `exit`-commando in `main.py` (naast chess/presence).
- `load_from_disk()` herstelt bij opstarten expliciet de `defaultdict(int)`-structuur van `hours`/`days` (die `json.load()` anders als gewone dict teruggeeft) en zet JSON-string-sleutels van uren terug om naar integers.

**Bekende, nog openstaande discussie (geen bug, architecturale keuze):**

- Layer 2 telt enkel *wanneer* een event_type voorkomt (bv. `chat_message`), niet *waarover* het gaat — ze "leest" geen tekstinhoud. Een concreet voorbeeld: "ik ga koffie drinken" wordt enkel geteld als "er was een chat_message om 12u", niet als "Kevin dronk koffie om 12u". Om specifieke onderwerpen/activiteiten (koffie, slapen, ...) apart te laten bijhouden, is een tussenstap nodig die ruwe tekst omzet naar herkenbare, specifieke events — dit hoort NIET bij Layer 2 zelf (die blijft bewust simpel: enkel tellen), maar bij een latere/aparte uitbreiding, mogelijk een koppeling tussen `intent_router.py` (die al intents herkent) en Layer 2, of een aparte topic-classificatie. Nog te ontwerpen, bewust NIET meegenomen in Layer 2's 5 fases.

**Tijdelijk testcommando in `main.py`:** `patronen <event_type>` (of `patronen` zonder argument voor algemene stats) toont ruwe patroondata, `is_pattern_active()`, `predict_next_occurrence()` en recente anomalieën. Mag verwijderd/vervangen worden zodra er een definitieve manier is om dit op te vragen (bv. via `help`).

**Project-brede shutdown-audit (18 juli 2026):** naar aanleiding van de `pattern_matcher.py`-fix hierboven werd gecontroleerd of nog andere modules hetzelfde risico lopen (data verloren bij `exit`/`/reboot` door een niet-geflushte buffer/timer). Resultaat: `memory.py` is veilig via zijn eigen `atexit.register(self._on_shutdown)`-hook (werkt ongeacht welk afsluitpad gebruikt wordt); `word_associations_learner.py` en `context_manager.py` slaan allebei ELKE keer meteen op (geen buffer, geen timer-uitstel), dus geen `shutdown()` nodig; `session_watcher.py`/`activity_detector.py`/`focus_detector.py` houden zelf geen data bij die opgeslagen moet worden. **Conclusie: `pattern_matcher.py` was de enige module met dit risico, nu opgelost.** Geen verdere wijzigingen nodig in `main.py`/`reboot_manager.py` buiten de al toegevoegde `pattern_matcher`-regel in het `exit`-blok.

#### Layer 4 — Response Generation Engine (afgerond 8 juli 2026)

Nieuw bestand `core/response_engine.py`. Combineert Layer 3 (semantic), Layer 1 (word_associations) en Layer 2 (pattern_matcher) tot sjabloon-antwoorden voor definitievragen. Roept de andere lagen rechtstreeks aan als Python-methodes (niet via EventBus) via een `layers`-dictionary, meegegeven bij `init_module(event_bus, layers)` — een bewust andere signatuur dan de andere modules (`init_module(event_bus, sem)`), dus `module_loader.py` roept dit apart aan (stap 3B, na de dynamische modules-lus, vóór de intent_router).

| Fase | Omschrijving | Status |
| --- | --- | --- |
| 1 | Sjabloon "definitie":`semantic.get_meaning()`, met `get_relations(entity, "is_a")` als fallback, eerlijk "weet ik niet"-antwoord anders | ✅ |
| 2 | Layer 1 (`find_related()`) toegevoegd via `_sterkste_associatie()` — toont "personal touch" alleen bij PMI-score ≥ `MIN_ASSOCIATIE_SCORE` (0.5) | ✅ |
| 3 | Layer 2 (`is_pattern_active()`/`get_pattern()`) gebouwd via `get_timing_hint(topic_naam)` | ✅ |
| 4 | Integratie in`module_loader.py` + `intent_router.py` — Nova gebruikt dit nu echt tijdens een gesprek | ✅ |
| 5 | Sjablonen natuurlijker: elk sjabloon is een LIJST van 3-5 warme varianten, willekeurig gekozen via`_kies_variant()` (`random.choice()`) | ✅ |
| 6 | Bug#10 aanpakken (associatie enkel tonen bij juiste sense) | ✅ Opgelost (26 juli 2026, zie`nova_changelog.md`) |
| 7 | Tone/personality via bestaande tone-keten (`response_pipeline.py`/`chat_response_engine.py`/`expression_injector.py`) | ✅ |
| — | Layer 2 écht gekoppeld aan`generate()` via `_voeg_timing_hint_toe()` (was aanvankelijk vergeten — Layer 2 bleef los na Fase 3) | ✅ |

**Architectuurkeuzes:**

- **Optie A gekozen** voor de integratie: Layer 4 vervangt `chat.py`'s `on_definition()` als hoofdroute voor definitievragen. `intent_router.py` probeert eerst `response_engine.generate()`; alleen bij confidence ≤ 0.2 valt het terug op de oude route via `chat.py`, die zijn automatische Wikipedia-fallback behoudt (bewust niet overgebouwd naar `response_engine.py` — voorkomt duplicatie, elke module blijft verantwoordelijk voor zijn eigen taak).
- **Tone-integratie (Fase 7):** `intent_router.py` en `chat.py`'s vangnet publiceren `layer4_response` i.p.v. rechtstreeks `chat_response`. `response_pipeline.py` kreeg een nieuwe listener `on_layer4_response()` (zelfde patroon als `on_greeting()`/`on_fallback()`) die de AL KLARE Layer 4-tekst door de bestaande tone-keten stuurt — verzint geen nieuwe tekst, voegt enkel Nova's stemming (emoji's, uitroeptekens) toe.
- **Layer 2-koppeling gebruikte aanvankelijk het GENERIEKE topic `"definitie"`** (hetzelfde topic dat élke definitievraag triggerde via `_emit_topic("definitie")`) — **inmiddels vervangen door per-woord-timing (23 juli 2026), zie eigen sectie verderop.** Timing-hint wordt toegevoegd na elk succesvol antwoord, bewust NIET bij "onbekend".
- **Caching en feedback-loop (`response_engine.feedback()`) bewust NIET gebouwd**, ondanks dat de originele roadmap ze voorzag: caching zou conflicteren met Fase 5's willekeurige variant-keuze en de tijdsgevoelige Layer 2-koppeling (een gecached antwoord kan verouderd/inconsistent worden); feedback-loop vereist actieve bevestiging van Kevin en hoort inhoudelijk thuis bij de toekomstige `user_preferences.py`-module (zie hieronder), niet als losse toevoeging aan Layer 4.

**Bekend, genoteerd voor later:**

- **Bug #10 — ✅ OPGELOST (26 juli 2026):** zie `nova_changelog.md` voor het volledige overzicht van de sense-disambiguatie-oplossing.
- **Emotion/overstimulation-observatie:** tijdens Layer 4-testen viel op dat Nova's `emotion_state.json` structureel op een hoge `overstimulation.level` staat, waardoor elk antwoord het "overprikkeld_chaotisch_snel"-sjabloon (😵⚡💥) kreeg, ongeacht onderwerp. Geen Layer 4-bug — hoorde bij Layer 6, niet bij Layer 4. **Opgelost (11 juli 2026), zie bug #4/#11.**
- **Toekomstige uitbreiding, DEELS OPGELOST (12 juli 2026, zie werkpunt #2 hierboven): Layer 4 laten gelden voor de andere semantic-gerelateerde intents.** Twee aparte dingen om uit elkaar te houden: (1) **de tone-pipeline** (emoji's/stemming via `expression_injector.py`) — dit is nu opgelost, alle semantic-intents publiceren `layer4_response` en klinken dus warm. (2) **De échte Layer 4-combinatie** (`response_engine.generate()`, die semantic + word_associations (Layer 1, "personal touch") + pattern_matcher (Layer 2, timing-hint) samenbrengt) — dit blijft ENKEL gekoppeld aan `detect_definition()`'s hoofdroute. **AFGESLOTEN, bewust NIET uit te breiden (15 augustus 2026):** de andere semantic-intents (`intent_synonym`, `intent_antonym`, `intent_used_for`, `intent_causes`, `intent_properties`, `intent_related_to`, `intent_relation_check`, `intent_part_of_check`, `intent_subtypes_query`) blijven bewust rechtstreeks naar hun eigen handler in `chat.py`/`semantic.py` gaan, zonder Layer 1/Layer 2-verrijking. Reden: deze intents vervullen in de praktijk drie verschillende rollen — (a) verificatie/debug (checken of `semantic.py` correcte data teruggeeft), (b) gewone eindgebruikersvraag, (c) praktisch naslagwerk (bv. woorden opzoeken voor kruiswoordraadsels). Kevin gebruikt ze vandaag vooral voor (a) en (c), en beide zijn juist gebaat bij een kale, snel scanbare, ondubbelzinnige lijst — een ingevoegde associatie/timing-hint zou daar ruis toevoegen in plaats van waarde. Enkel `detect_definition()` is typisch een volwaardige, conversationele uitspraak waar de volledige Layer 4-combinatie zinvol is. Geen codewijziging, blijft zoals het is. Bewust ook nooit uit te breiden naar weer/tijd/math/schaken/help — die modules hebben geen semantic/word_associations/pattern_matcher-achtige databronnen om te combineren.

**Getest:** los (`test_response_engine.py` tegen echte `concepts.json`), end-to-end binnen de echte Nova (6 representatieve concepten: hond, appel, python, democratie, zwart gat, blablabla), en de volledige tone-keten inclusief live emoji/stemmings-integratie.

**Per-woord-timing — AFGEROND (23 juli 2026).** Losten de eerder genoteerde beperking op ("Layer 2-koppeling gebruikt enkel het generieke topic 'definitie'"): elk woord in een definitievraag krijgt nu zijn eigen `topic_detected:definitie_<woord>`-teller in Layer 2, in plaats van dat alle definitievragen samenvielen onder één generiek `topic_detected:definitie`.

- **`intent_router.py`**: `detect_definition()` slaat het herkende woord nu op als `self._laatste_definitie_woord` (enkel in de definitie-tak, niets verandert voor andere intents). `route()`'s stap 8 gebruikt dit via `getattr(self, "_laatste_definitie_woord", None)` om `_emit_topic(f"definitie_{woord}")` te publiceren — met een veilige terugval op het oude `"definitie"` als het attribuut om een onverwachte reden leeg zou zijn.
- **`response_engine.py`**: `_voeg_timing_hint_toe()` kreeg een nieuwe `entity`-parameter en bouwt nu zelf `f"definitie_{entity}"` als topic-naam (terugval op `"definitie"` bij lege entity). Alle 3 aanroepen binnen `generate()` (met_associatie/kale definitie/is_a_fallback) geven `entity=entity` mee.
- **`pattern_matcher.py`**: GEEN wijziging nodig — telt via haar bestaande `startswith("topic_detected:")`-check al generiek élk topic mee, ongeacht welke naam erachter staat.
- **Live getest (23 juli 2026):** "wat is python", "wat is een hond", "wat betekent fiets" resulteerden in drie aparte, correcte entries in `patterns_layer2.json` (`topic_detected:definitie_python`, `topic_detected:definitie_hond`, `topic_detected:definitie_fiets`, elk `total: 1`), naast de oude, niet meer aangevulde `topic_detected:definitie`-entry (bewaard als archief). Geen crashes, geen regressie in tone-pipeline of Layer 1-associaties.
- **Nog geen timing-hint zichtbaar** — verwacht: elk woord staat nog ver onder `MIN_OBSERVATIES_VOOR_ANOMALIE` (10), dit groeit organisch verder mee met normaal gebruik.
- **Bug #10 (sense-disambiguatie, "python" als slang vs. programmeertaal) — ondertussen ✅ OPGELOST (26 juli 2026, zie `nova_changelog.md`).** Deze per-woord-timing-uitbreiding zelf werkt nog steeds per WOORD, niet per SENSE — geen wijziging hier nodig, puur een statusupdate van de verwijzing.

#### Layer 5 — Context Manager (Fase 1-5 afgerond, 13-16 juli 2026 — VOLLEDIG KLAAR ✅)

Eerste, symbolische basisversie gebouwd en getest — enkel tijd + Layer 2 (pattern_matcher.py) gecombineerd tot een simpele interruption-beslissing. Geen mouse/keyboard-tracking, geen webcam/presence-detectie, geen identiteitsherkenning — die blijven latere, aparte fases (en sommige vereisen bounded ML, zoals gezichtsherkenning, wat expliciet NIET in dit bestand zit).

**Nieuw bestand:** `modules/context/context_manager.py`. Volgt NIET de standaard dynamische module_loader-conventie (`init_module(event_bus, sem)`) — krijgt net als `response_engine.py` een `layers`-dictionary mee (met `pattern_matcher` erin), en wordt daarom HANDMATIG geladen in `module_loader.py`, na de dynamische modules-stap (zodat `pattern_matcher` al bestaat).

**Kernlogica (`_bepaal_interrupt()`):**
    - 3+ anomalieën vandaag (via `pattern_matcher.get_anomalies(days=1)`) → `should_interrupt = False`
    - Gebruikelijk moment volgens Layer 2 (via `pattern_matcher.is_pattern_active("chat_message")`) → `should_interrupt = True`
    - Geen sterke aanwijzing in beide richtingen → standaard `True` (nog geen reden om terughoudend te zijn)

Elke beslissing krijgt ook een `reden`-veld (bv. `"te veel anomalieën vandaag (>=3)"`), puur voor debug/nazicht — wordt niet voorgelezen aan Kevin.

**Opslag:** `data/context_log.jsonl` — een append-only geschiedenis van elke berekende context (JSON Lines, 1 regel per `get_current()`-aanroep), afgekapt op 2000 regels. BELANGRIJK verschil met `patterns_layer2.json`: dit is GEEN state die bij opstarten opnieuw ingeladen wordt — Layer 5 herberekent zijn context altijd live; enkel de geschiedenis van beslissingen wordt bewaard, voor Kevin's nazicht.

**Koppeling met `session_watcher.py` (eerste echte consument van Layer 5):** `check_pauze()` roept nu `context_manager.can_interrupt()` op vóór hij zijn pauze-melding publiceert. Als Layer 5 het afraadt, wordt de melding stilzwijgend uitgesteld (niet geannuleerd — `laatste_melding_time` wordt dan NIET bijgewerkt, dus de check probeert het de volgende minuut opnieuw) en verschijnt er een console-print `[SESSION_WATCHER] Pauze-melding uitgesteld door Layer 5 (...)`, enkel zichtbaar voor Kevin, niet voorgelezen door Nova. `context_manager` ontbreken mag nooit blokkeren: als de referentie `None` is (bv. laadvolgorde-probleem), wordt `mag_onderbreken = True` verondersteld — Layer 5 ontbreken mag de bestaande pauze-functionaliteit nooit stiller maken dan voorheen.

**Laadvolgorde-afhankelijkheid:** `session_watcher` wordt geladen via de dynamische modules-scan (stap 3, vóór `context_manager` bestaat). `module_loader.py` "prikt" daarom de `context_manager`-referentie pas ná stap 3C handmatig in bij de al bestaande `session_watcher`-instance (`watcher.context_manager = ctx_mgr`), in plaats van dit via een constructor-argument te doen.

**Debug-commando's in `main.py`:** `context` (huidige beslissing + reden) en `context geschiedenis [n]` (laatste n regels uit `context_log.jsonl`, standaard 10).

**Getest (13 juli 2026):** beide paden bevestigd — normale/gebruikelijke situatie geeft `should_interrupt: True`, en een geforceerd scenario met 3 nepanomalieën (los testscript `test_forceer_anomalieen.py`, niet onderdeel van Nova zelf) geeft correct `should_interrupt: False` met de juiste reden.

##### Layer 5 — Fase 2: Activity Tracking (afgerond 13 juli 2026)

Activiteit-detectie toegevoegd — WELK PROGRAMMA nu actief is (voorgrondvenster), en hoe lang al. Nog steeds 100% symbolisch: leest enkel af welk venster focus heeft via `pygetwindow`, classificeert niets met ML.

**Nieuw bestand:** `modules/context/activity_detector.py`. Volgt WEL de standaard dynamische module_loader-conventie (`init_module(event_bus, sem)`) — in tegenstelling tot `context_manager.py`, want dit bestand heeft geen `layers`-dictionary nodig (het publiceert enkel events, leest geen andere lagen uit). Wordt dus automatisch opgepikt door de bestaande `pkgutil`-scan, geen aparte handmatige laadstap nodig zoals bij `context_manager.py` zelf.

**Vereist extern pakket:** `pygetwindow` (`pip install pygetwindow`). Bewust NIET `psutil` gebruikt voor de detectie zelf — `psutil` kent enkel DRAAIENDE processen, niet welk venster op de VOORGROND staat (focus heeft), en dat onderscheid is precies waar het om gaat ("Chrome staat open ergens" ≠ "Chrome is het venster waarin Kevin nu werkt"). Zonder `pygetwindow` geïnstalleerd print het bestand een duidelijke waarschuwing bij opstarten en valt netjes terug op `"unknown"` — geen crash.

**`ACTIVITEIT_MAPPING`:** een dictionary (venstertitel/procesnaam-fragment → activiteit-label) die Kevin zelf verder aanvult. Volgorde is belangrijk — eerste match wint. Een fragment matcht overal in de titel of procesnaam, dus korte woorden zijn te breed (daarom o.a. `plex.exe`/`plex - google chrome` i.p.v. `plex`, en `voorraad` weggehaald). Aangepast op 2 november 2026 (zie `nova_changelog.md`, punt 12): `films_en_series` gesplitst in `plex_gebruiken`, `films_kijken`, `films_zoeken` en `films_downloaden`; `meeting` werd `teams_gebruiken`; nieuwe werklabels `werken_aan_shiftverwerking`, `werken_aan_leveringen`, `werken_aan_bestellingen`, `werken_aan_pestcontrole`; `werken_aan_nova` en `investeringen_bijhouden` kregen extra trefwoorden; nieuw label `avatar_maken`.

**Belangrijke architecturale nuance, ontdekt tijdens live testen (13 juli 2026): `talking_to_nova` vs. `coding`.** Nova's eigen consolevenster toont `"python.exe"` als titel wanneer los opgestart (bv. via een gewoon PowerShell-venster), inclusief bij een nieuw venster geopend via `/reboot` (`reboot_manager.py`'s `subprocess.Popen` + `CREATE_NEW_CONSOLE`) — dat zou zonder onderscheid ALTIJD als "coding" geteld worden, ook al is Kevin gewoon met Nova aan het praten, niet aan het coderen. Opgelost door een apart label `"talking_to_nova"` te geven aan `"python.exe"`/`"nova_ai"`-matches, bewust NIET opgenomen in `context_manager.py`'s `STORINGSGEVOELIGE_ACTIVITEITEN` — praten met Nova blijft dus altijd onderbreekbaar, ongeacht duur. Enkel echte code-editors (`"code.exe"`, `"visual studio code"`, `"pycharm"`) tellen als `"coding"`. **Nuance hierbij:** als Nova draait in VS Code's geïntegreerde terminal (i.p.v. een los PowerShell-venster), toont Windows de VS Code-venstertitel (bv. `"bestand.json - Nova_AI - Visual Studio Code"`), die matcht op `"visual studio code"` → wordt dus terecht als `"coding"` geteld, want Kevin zit dan sowieso in VS Code te werken.

**Uitbreiding `context_manager.py`:** `get_current()` haalt nu ook `activity` + `activity_duration_minutes` op bij `activity_detector.detect_activity()`. Nieuwe instelling `CODING_ONDERBREEK_DREMPEL_MINUTEN = 15` (teruggezet naar deze productiewaarde na testen, tijdelijk op 0.1/1 gezet tijdens ontwikkeling) en `STORINGSGEVOELIGE_ACTIVITEITEN = {"coding"}`. `_bepaal_interrupt()` uitgebreid: 15+ minuten ononderbroken `"coding"` → `should_interrupt = False`, met voorrang op de "gebruikelijk moment"-regel (een actieve coding-sessie is een sterker signaal dan enkel "dit is meestal een chat-moment").

**Laadvolgorde-aanpassing in `module_loader.py`:** `context_layers`-dictionary in stap 3C bevat nu ook `"activity_detector": self.loaded_modules.get("activity_detector")`, naast `pattern_matcher`.

**Nieuw debug-commando in `main.py`:** `activiteit debug` — toont de ruwe venstertitel/procesnaam plus het herkende label, gebruikt om de `talking_to_nova`/`coding`-nuance hierboven te ontdekken en te verifiëren.

**Getest (13 juli 2026), drie scenario's stuk voor stuk bevestigd:**

- Los PowerShell-venster met Nova erin → `talking_to_nova`, `should_interrupt` blijft altijd `True` ongeacht duur
- VS Code met Nova in geïntegreerde terminal → correct herkend als `coding`
- Duur-teller loopt logisch op (0.0 → 0.6 → 1.2 min, met tijdelijk verlaagde testdrempel) en `should_interrupt` slaat op het juiste moment om naar `False`, met de juiste `reden`-tekst

##### Layer 5 — Fase 3: Focus Detection (afgerond 15 juli 2026)

Focus-detectie toegevoegd — HOELANG GELEDEN was er systeemwijde muis-/toetsenbordactiviteit. Lost een gat op dat Fase 2 liet liggen: een venster kan lang "open" staan (bv. 20 min "coding" volgens Fase 2) terwijl Kevin er allang niet meer actief mee bezig is. Nog steeds 100% symbolisch: gebruikt Windows' eigen `GetLastInputInfo()`-API via `ctypes` om enkel WANNEER de laatste input was op te vragen — geen keylogging, geen inhoud, geen ML.

**Nieuw bestand:** `modules/context/focus_detector.py`. Volgt, net als `activity_detector.py`, de standaard dynamische module_loader-conventie (`init_module(event_bus, sem)`) — geen `layers`-dictionary nodig, automatisch opgepikt door de bestaande `pkgutil`-scan.

**Kern:** `GetLastInputInfo()` + `GetTickCount()` (beide Win32 via `ctypes`) → aantal seconden sinds laatste input, systeemwijd (niet per venster — Windows biedt geen ingebouwde manier om input per programma te meten zonder een veel ingrijpendere hook; bewust aanvaarde beperking). Windows-only: op andere platformen geeft dit altijd "geen info" terug, geen crash.

**Drempels (`_bepaal_focus_niveau()`):** vaste, symbolische grenzen — `< 120s` → `"actief"`, `120-600s` → `"mogelijk_afwezig"`, `> 600s` → `"waarschijnlijk_weg"`, geen info → `"onbekend"`.

**Uitbreiding `context_manager.py`:** `get_current()` haalt nu ook `focus_level` + `seconds_since_input` op. `_bepaal_interrupt()` uitgebreid: als een storingsgevoelige activiteit (bv. `coding`) de tijdsdrempel haalt, wordt nu EERST gecheckt of `focus_level` in `FOCUS_NIVEAUS_ZONDER_ACTIEVE_AANWEZIGHEID` (`mogelijk_afwezig`/`waarschijnlijk_weg`) zit — zo ja, dan vervalt de coding-blokkade alsnog en valt de beslissing terug op de normale gebruikelijk-moment-regel. Bij `focus_level: "onbekend"` (bv. API-fout) wordt bewust de voorzichtige kant gekozen (net als bij `coding` zonder afwezigheid): niet onderbreken.

**Belangrijke transparantie-nuance (besproken met Kevin, 15 juli 2026):** dit is GEEN keylogger en GEEN schermopname — enkel *wanneer* de laatste input was (1 timestamp), nooit *wat* er getypt/geklikt werd of *wat* er op het scherm te zien is. `activity_detector.py` leest enkel de venstertitel (bv. programmanaam), nooit de inhoud van dat venster. Alles blijft lokaal in `data/context_log.jsonl`, nergens naar buiten verstuurd.

**Laadvolgorde-aanpassing in `module_loader.py`:** `context_layers`-dictionary in stap 3C bevat nu ook `"focus_detector": self.loaded_modules.get("focus_detector")`.

**Periodieke polling toegevoegd aan `main.py`'s `achtergrond_loop()`:** naast `activity_detector.detect_activity()` nu ook `focus_detector.get_focus_info()` ÉN `context_manager.get_current()` zelf, elke minuut. Dit was nodig omdat een handmatige test via het `context`/`focus debug`-commando de meting altijd vervuilde — het TYPEN van het commando telt zelf als input, dus gaf altijd `0.0s`/`"actief"` terug, ongeacht hoelang je voordien niets deed. Enkel via de achtergrondthread (die niet typt) kan de meting eerlijk zijn.

**Nieuw debug-commando in `main.py`:** `focus debug` — toont ruwe `seconds_since_input` + `focus_level`. Kanttekening: dit commando zelf is dus niet geschikt om afwezigheid te testen (zie hierboven); enkel bruikbaar om te bevestigen dat de API werkt op het moment van typen (geeft dan altijd `actief` terug).

**Getest (15 juli 2026), via de achtergrondthread (niet handmatig, om vervuiling te vermijden):**

- Focus-teller loopt eerlijk op zonder input (bv. 62s → 122s → 182s → ... telkens +60s, exact het pollinginterval)
- Drempel-overgang bevestigd op het exacte grensmoment: bij 62s (< 120s) → `actief`; bij 122s (≥ 120s) → `mogelijk_afwezig`
- **Combinatietest met Fase 2 (het hoofddoel van Fase 3):** VS Code 16+ minuten open gehouden (ruim boven de 15 min coding-drempel) mét periodes zonder input → `focus_level: "mogelijk_afwezig"` → `should_interrupt` bleef `True`, in plaats van `False` zoals Fase 2 alleen zou geven. Bevestigt dat de coding-blokkade correct vervalt zodra er geen actieve aanwezigheid meer is, ondanks dat het venster nog openstaat.

##### Layer 5 — Fase 4: Presence Detection (afgerond 16 juli 2026)

Aanwezigheidsdetectie toegevoegd via webcam — de EERSTE Layer 5-fase die een extern ML-model gebruikt (MediaPipe Face Detection), in tegenstelling tot Fase 1-3 die allemaal pure Python/OS-API's waren. Dit is bewust en correct volgens Nova's architectuurprincipe: het model is een BOUNDED, EXTERNAL SPECIALIST TOOL — levert enkel "aantal gezichten" terug, Nova's symbolische kern beslist zelf wat ze ermee doet. Puur AANWEZIGHEID (hoeveel gezichten?), GEEN IDENTITEIT (wiens gezicht?) — dat laatste blijft een latere, aparte uitbreiding (Kevin's presence/identiteits-roadmap, nog te schrijven, incl. Windows Hello-koppeling en stemherkenning-ideeën die al besproken zijn).

**Modelkeuze (afweging met Kevin, 16 juli 2026):** MediaPipe gekozen boven RetinaFace na vergelijking — voor dit scenario (1 gezicht, dichtbij, webcam, goed licht) is MediaPipe ruim voldoende nauwkeurig, officieel Google-onderhouden (`pip install mediapipe`), en snel genoeg. RetinaFace's extra precisie is gericht op drukke scenes met kleine/verre/gedeeltelijk verborgen gezichten — irrelevant voor Kevin's gebruik, en vereist bovendien handmatige ONNX-conversie via minder onderhouden community-repo's.

**BELANGRIJKE TECHNISCHE NOOT — MediaPipe API-breuk:** MediaPipe verwijderde de oude "Solutions"-API (`mp.solutions.face_detection`) volledig vanaf versie 0.10.35 (bevestigd via `test_mediapipe_debug.py`: `hasattr(mp, "solutions")` → `False`). `presence_detector.py` gebruikt daarom de nieuwe **Tasks API** (`mp.tasks.vision.FaceDetector`), die een apart, lokaal `.task`-modelbestand vereist (niet meer intern meegeleverd). Model: BlazeFace "short range" (bedoeld voor gezichten < 2 meter, precies een laptop-webcam), gedownload van `https://storage.googleapis.com/mediapipe-models/face_detector/blaze_face_short_range/float16/1/blaze_face_short_range.tflite` naar `data/models/blaze_face_short_range.tflite`. **Als dit bestand ontbreekt, print `presence_detector.py` een duidelijke waarschuwing en valt netjes terug op "geen info" — geen crash.**

**Nieuw bestand:** `modules/context/presence_detector.py`. Volgt de standaard dynamische module_loader-conventie (geen `layers`-dictionary nodig). Webcam gaat telkens open/dicht PER meting (niet continu open) — zo blijft het cameralampje niet permanent branden en blijft de webcam vrij voor andere apps tussendoor. Heeft een `shutdown()`-methode (net als `chess_engine.py` voor Stockfish), aangeroepen bij `exit` in `main.py`.

**Belangrijke terminologie-nuance (16 juli 2026):** `is_alone` betekent "is NOVA alleen" (niemand om tegen te praten), NIET "is Kevin sociaal alleen in de kamer". Kevin's eigen gezicht telt dus mee als "iemand aanwezig" — 1 gezicht (Kevin) → `is_alone: False` → Nova mag spreken. 0 gezichten → `is_alone: True` → Nova is "alleen", niemand om tegen te praten.

**Uitbreiding `context_manager.py`:** nieuwe methode `update_presence_info()`, BEWUST APART van `get_current()` — `get_current()` opent NOOIT zelf de webcam (dat zou het lampje bij elke minuutcheck laten flikkeren). In plaats daarvan onthoudt `context_manager` een `_laatst_bekende_presence`, enkel bijgewerkt via `update_presence_info()`, die vanuit `main.py` spaarzaam wordt aangeroepen (zie hieronder). Als een meting faalt (webcam-hik), wordt de vorige laatst-bekende waarde NIET overschreven met "onbekend" — een tijdelijke hik mag een goede laatste meting niet wissen.

**Nieuwe regel in `_bepaal_interrupt()` (na afweging met Kevin — Optie B gekozen):** is er NIEMAND aanwezig (`is_alleen is True`)? Dan mag Nova NIET onderbreken — spreken heeft geen zin als er niemand is om het te zien/horen, dat zou enkel een misplaatste, opgestapelde melding worden tegen de tijd dat Kevin terugkomt. Deze regel staat vlak NA de anomalie-check maar VOOR de coding/focus-logica (webcam-info is een directer, feitelijker signaal dan input-timing). `is_alleen is True` wordt EXPLICIET gecheckt (niet `if is_alleen`), zodat `None` (geen info) nooit per ongeluk als "niemand aanwezig" behandeld wordt.

**Nieuwe instelling in `main.py`:** `PRESENCE_CHECK_INTERVAL_MINUTEN = 5` (instelbare constante, makkelijk later aan te passen). Webcam-check gebeurt SPAARZAMER dan activity/focus (elke 5 min i.p.v. elke minuut) — bewuste keuze na gesprek met Kevin: het cameralampje flikkert onvermijdelijk mee bij elke ECHTE meting (hardwarematig gekoppeld aan de sensor, geen software-instelling die dit kan omzeilen — bewuste privacybescherming, niet iets om te omzeilen). `achtergrond_loop()` houdt een `aantal_loops`-teller bij en roept `context_manager.update_presence_info()` aan (niet `presence_detector` rechtstreeks) enkel elke N loops.

**Nieuw debug-commando's in `main.py`:** `presence debug` (forceert een meting, toont ruw resultaat, logt NIET naar context_log.jsonl — gaat niet via context_manager) en `presence debug context` (forceert een meting ÉN laat context_manager die onthouden via update_presence_info(), toont volledige summary — gebruikt om de volledige keten te testen zonder 5 minuten te wachten).

**Bekende, bewust geaccepteerde cosmetische eigenaardigheid:** MediaPipe 0.10.35 print ongevraagd, ongedocumenteerde Google-telemetrie-foutmeldingen naar de console (`E0000 ... portable_clearcut_uploader.cc ... Failed to send to clearcut ...`), plus onschuldige TFLite/XNNPACK-initialisatielogs. Bevestigd via community GitHub-issues (`google-ai-edge/mediapipe#6291`, `#4991`) dat dit een bekend, niet-officieel-oplosbaar probleem is sinds ergens tussen MediaPipe 0.10.21-0.10.35 — geen referentie naar "clearcut" bestaat in de open-source MediaPipe-repo, en de PyPI-pakketten zijn intern bij Google gebouwd. De upload FAALT altijd (`FAILED_PRECONDITION`), maar een netwerkverbindingspoging naar `play.googleapis.com` (216.239.*) werd door een andere gebruiker bevestigd via Wireshark. **Mitigatie:** Windows Firewall-regel ingesteld (`New-NetFirewallRule -DisplayName "Block MediaPipe Clearcut Telemetry" -Direction Outbound -RemoteAddress 216.239.32.0/19 -Action Block`) — blokkeert de daadwerkelijke netwerkverbinding volledig, ongeacht wat MediaPipe intern probeert. De console-rommel zelf blijft zichtbaar (meerdere pogingen tot onderdrukking via `GLOG_minloglevel`/OS-niveau stderr-redirect faalden — Windows' consolelaag bleek te broos voor dat soort low-level trucs, gaf `OSError: [WinError 1] Onjuiste functie`) — bewust geaccepteerd als puur cosmetisch, functioneel onschadelijk zolang de firewall-regel actief blijft.

**Getest (16 juli 2026):**

- `presence debug` alleen (zonder context-koppeling): 1 gezicht correct gedetecteerd bij aanwezig zijn, 0 bij wegkijken/wegdraaien
- `presence debug context` (volledige keten): `Gezichten: 1` → `Mag onderbreken: True`; `Gezichten: 0` → `Mag onderbreken: False` met reden `"niemand aanwezig volgens webcam (Fase 4)"` — bevestigt de volledige, correcte werking van de nieuwe regel

##### Layer 5 — Fase 5: Interruption Logic (afgerond 16 juli 2026) — LAYER 5 HIERMEE VOLLEDIG KLAAR

De oude `_bepaal_interrupt()` (Fase 1-4) gebruikte een "eerste match wint"-volgorde: de EERSTE regel die matchte (anomalieën → aanwezigheid → coding+focus → gebruikelijk moment → standaard toelaten) besliste alles, zonder de andere signalen ooit te vermelden. Concreet probleem dat dit opleverde: een gebruikelijk chat-moment ÉN een actieve coding-sessie tegelijk gaven altijd `should_interrupt: False` puur via de coding-regel — het gebruikelijke moment werd genegeerd, nooit zelfs vermeld in de reden.

**Nieuwe aanpak — gewogen SCORE-systeem, nog steeds 100% symbolisch:** elk signaal levert een vast, door Kevin gekozen puntenaantal op (positief = pleit vóór onderbreken, negatief = pleit tegen), alle punten worden opgeteld tot 1 totaalscore, en die score vergeleken met `INTERRUPT_SCORE_DREMPEL` (standaard 0) bepaalt het advies. Nieuwe constantes in `context_manager.py`:

- `SCORE_GEBRUIKELIJK_MOMENT = +2` / `SCORE_ONGEBRUIKELIJK_MOMENT = -1`
- `SCORE_STORINGSGEVOELIGE_ACTIVITEIT_ACTIEF = -3` / `SCORE_STORINGSGEVOELIGE_ACTIVITEIT_MAAR_AFWEZIG = +1`
- `SCORE_ANOMALIE_PER_STUK = -2`, met een plafond `MAX_ANOMALIE_SCORE_AFTREK = -6` (voorkomt dat 1 extreme dag oneindig kan doorwegen)

**"Niemand aanwezig" (Fase 4) blijft BEWUST een harde stopregel, GEEN scoreregel** — staat nog steeds vóór de score-berekening, en overschrijft alles: spreken tegen een lege kamer heeft nooit zin, ongeacht hoe hoog de rest van de score zou uitvallen. Dit is het enige stuk van de oude volgorde dat bewust NIET meegenomen is in het score-systeem.

**Waarom nog steeds geen ML hiervoor (bewust afgewogen met Kevin, 16 juli 2026):** dit combineert al-herkende, symbolische signalen (activiteit-label, focus-niveau, is_alleen, is_gebruikelijk_moment) tot 1 beslissing — geen patroonherkenning uit ruwe data, dus geen taak waar ML voordeel biedt. Een score-optelling blijft bovendien volledig auditeerbaar (elke reden toont nu de volledige score-opbouw, bv. `"score -1 (drempel +0) — 'coding' al 20 min ...: -3, gebruikelijk moment volgens Layer 2: +2"`), in tegenstelling tot geleerde gewichten die een "zwarte doos" zouden worden. Kevin's wens dat "Nova zelf leert wanneer ze wel/niet mag storen" hoort thuis in een LATERE, APARTE laag (`interruption_learning_roadmap.md` — confidence-score per activiteit op basis van Kevin's feedback), niet in Fase 5 zelf; Fase 5 legt enkel de vaste basisregels vast waar die latere laag op zou verderbouwen.

**Nieuw veld: `response_style`** (`"kort"` / `"normaal"` / `"uitgebreid"`), berekend via de nieuwe methode `_bepaal_response_style()`: storingsgevoelige activiteit + focus "actief" → kort; rustig moment zonder storingsgevoelige activiteit + focus "mogelijk_afwezig"/"waarschijnlijk_weg" → uitgebreid; standaard → normaal. **AANGESLOTEN (17 juli 2026, zie Layer 6 hieronder):** dit veld werd oorspronkelijk enkel berekend/gepubliceerd zonder verder gebruikt te worden — dat is nu opgelost. `_bepaal_response_style()`'s early-return bij `not should_interrupt` is verwijderd (zie Layer 6), en `response_pipeline.py`/`chat_response_engine.py`/`expression_injector.py` gebruiken dit veld nu écht om Nova's antwoorden effectief korter te maken.

**VOLLEDIG AANGESLOTEN OP LAYER 4 (27 juli 2026):** tot hiertoe beïnvloedde `response_style` enkel de TOON (Layer 6, hierboven) — de INHOUD zelf (Layer 4's `response_engine.generate()`) wist nog niets van `response_style` en bouwde bij "kort" toch een volledig Layer 1-verrijkt antwoord met Layer 2-timing-hint op, dat pas ACHTERAF kaal gemaakt werd door `expression_injector.py`. Nu opgelost: `intent_router.py` vraagt `response_style` op bij `context_manager` (zelfde `event_bus.modules.get(...)`-patroon als `response_pipeline.py`'s `_get_response_style()`, met dezelfde "normaal"-veilige fallback) vlak vóór `response_engine.generate()` aangeroepen wordt, en geeft dit door als nieuwe parameter. `generate()` slaat bij `"kort"` nu ook de `_sterkste_associatie()`-verrijking (Layer 1) en `_voeg_timing_hint_toe()` (Layer 2) over, en geeft enkel de kale `"definitie"`-sjabloonzin terug. Bij `"normaal"`/`"uitgebreid"` verandert er niets.

**Bijvangst tijdens deze koppeling: `_sterkste_associatie()`-bug gevonden en gefixt.** De methode miste sinds het begin een return-statement na de `try/except` rond `word_assoc.find_related(...)` — viel daardoor altijd stil door naar een impliciete `return None`, ongeacht wat Layer 1 vond. Gevolg: de `"met_associatie"`-sjabloonvariant werd sinds Layer 4's afronding (8 juli 2026) NOOIT gebruikt, ook niet vóór de response_style-koppeling. Opgelost door de ontbrekende afhandeling toe te voegen: leeglijst-check, score vergelijken met `self.MIN_ASSOCIATIE_SCORE` (0.5), en het sterkste woord teruggeven.

**Live bevestigd (27 juli 2026), beide standen:**

- Normale modus: "wat is python" → `"python betekent: een programmeertaal Trouwens, dat woord duikt bij jou vaak op samen met 'code'!"` — bevestigt zowel de `response_style`-koppeling (volledig antwoord, geen "kort"-modus) als de associatie-bugfix (`"code"`, gevonden via de `python#1`-sense, score 0.72 boven de 0.5-drempel).
- Tijdens een actieve coding-sessie (bevestigd via het `context`-commando: `Activiteit: coding`, `Focus: actief`, `Response-stijl: kort`): exact dezelfde vraag → `"Wat ik weet over 'python': een programmeertaal"` — kaal, zonder associatie, zonder timing-hint, zonder flair.

Hiermee is de volledige keten Layer 5 → Layer 4 → Layer 6 rond, en is een sinds 8 juli sluimerende bug in Layer 1's koppeling tegelijk opgelost.

**`get_current()` en `get_context_summary()` uitgebreid** met het nieuwe `response_style`-veld/tekst. `_log_naar_schijf()` en `_trim_log_indien_nodig()` ONGEWIJZIGD — die werken al generiek op de volledige context-dictionary.

**Architectuurbevestiging voor toekomstige proactieve modules:** net als `session_watcher.py` zou ELKE toekomstige proactieve module (nieuwe timers, meldingen, suggesties) eerst `context_manager.can_interrupt()` moeten checken vóór ze spreekt — dit patroon ligt nu klaar en is bevestigd te werken voor méér dan 1 consument tegelijk, ook al is er momenteel nog maar 1 echte consument (`session_watcher.py`).

**Getest (16 juli 2026):**

- Los testscript `test_randgeval_fase5.py` (niet onderdeel van Nova zelf, zelfde soort losse test als `test_forceer_anomalieen.py`) roept `_bepaal_interrupt()` rechtstreeks aan met geforceerde parameters: bevestigt dat het randgeval (coding 20 min + focus actief + gebruikelijk moment) nu BEIDE signalen samen in de reden toont (`-3` en `+2`, totaal `-1` → `should_interrupt: False`), en dat hetzelfde gebruikelijke moment ZONDER coding wél `should_interrupt: True` geeft (`+2` alleen) — bewijst dat coding nu ECHT meeweegt in een optelsom, niet enkel een aan/uit-blokkade is zoals voorheen.
- Live in de echte Nova (tijdelijke testwaarde `CODING_ONDERBREEK_DREMPEL_MINUTEN = 0.1`, nadien teruggezet naar `15`): score-opbouw correct zichtbaar in `context`-commando en `context_log.jsonl`, bv. `"score -4 (drempel +0) — 'coding' al 1 min (drempel: 0.1 min), focus: actief: -3, ongebruikelijk moment volgens Layer 2: -1"`.
- `context_log.jsonl` handmatig nagekeken tijdens een echte afwezigheidsperiode (sigaretpauze, 16 juli 2026, ~21:15-21:23): `faces_detected` wisselde correct van `1` → `0` → terug `1`, `is_alone`/`should_interrupt` volgden mee — bevestigt dat de bestaande automatische `PRESENCE_CHECK_INTERVAL_MINUTEN`-cyclus (elke 5 min, aangevuld door handmatige `presence debug context`-aanroepen) `faces_detected` correct ververst en logt, zonder dat hiervoor iets extra gebouwd moest worden.

##### Layer 5 — Windows-companion-client: activity/focus/presence verhuisd naar Kevins laptop (Fase 1 afgerond, 13 september 2026)

**Belangrijk om te weten bij het lezen van Fase 2-4 hierboven:** die secties beschrijven de OORSPRONKELIJKE bouw, toen Nova nog rechtstreeks op Kevins Windows-PC draaide. Sinds de verhuizing naar battleserver (Bug/mijlpaal #44 in de changelog) is dat niet langer letterlijk waar — een headless Linux-container heeft geen scherm, muis/toetsenbord of webcam. De ONDERLIGGENDE meetlogica, drempels en architectuurprincipes die hierboven beschreven staan, zijn nog altijd correct en ongewijzigd; enkel WAAR die metingen fysiek plaatsvinden is veranderd.

**Wat er concreet veranderd is:** `activity_detector.py`/`focus_detector.py`/`presence_detector.py` op battleserver zijn vervangen door `Remote*`-klassen (zie `client_bridge.py`, `modules/network/`) die exact dezelfde methode-namen/interface aanbieden, maar de laatst-ontvangen data via een WebSocket-verbinding teruggeven i.p.v. zelf te meten. De ECHTE meetlogica (ongewijzigd overgenomen) draait nu in een los bestand, `nova_client.py`, op Kevins Windows-laptop — buiten de Nova-daemon, buiten `module_loader.py`. `context_manager.py` en `module_loader.py`'s `context_layers`-dictionary zijn hierdoor NIET aangepast — voor Layer 5 verandert er niets aan de interface.

**Volledig traject, inclusief drie niet-triviale bugs (race-conditie bij herverbinding, event-loop-blokkade door synchrone Windows-API-calls, presence die nooit ververste door een vervallen ontwerpaanname) en de uiteindelijke oplossingen: zie `nova_changelog.md`, sectie "Windows-companion-client, Fase 1".**

**Status:** Fase 1 (activity + focus + presence, sensor-only, geen commando's terug) volledig afgerond en live getest — LAN + Tailscale, laptop-herstart-bestendig (Windows Taakplanner), bestand tegen langdurige netwerkuitval (60 min wifi-test doorstaan). Volgende fases (nog NIET gebouwd): Deel A (commando's van Nova naar de laptop, bv. apps openen), Deel B (zelfde soort client voor de telefoon), en ooit een chat-/GUI-laag bovenop dezelfde WebSocket-verbinding — zie `client_server_control_roadmap.md`.

##### Layer 5 — Windows-companion-client: authenticatie en auditlog (24 oktober 2026)

**Waarom:** sinds Deel A en Onderdeel 5 stuurt battleserver zelf commando's (`open_app`, `close_app`, `open_url`, `open_html`) naar de laptop, terwijl `client_bridge.py` op `0.0.0.0:8765` zonder controle luisterde (punt 32).

**Hoe het werkt (100% symbolisch, een tekst vergelijken):**
- **Server (`client_bridge.py`):** `_haal_verwacht_token()` leest `NOVA_CLIENT_TOKEN` uit de `.env` (naast de weer-sleutel). `_controleer_token()` wacht maximaal 5 seconden op het eerste bericht en vergelijkt het met `hmac.compare_digest`. Mislukt dat, dan sluit `_sluit_wegens_weigering()` de verbinding met code 1008 ("Niet toegestaan") en print de server `Verbinding van ... geweigerd: geen of verkeerd token.` Het token zelf wordt nooit geprint of gelogd. Bij het opstarten meldt de server `Token-controle: AAN`, of een waarschuwing als het token ontbreekt.
- **Laptop (`nova_client.py`):** `lees_token()` leest `C:\Nova_AI\client\nova_token.txt` (1 regel) en stuurt het als eerste bericht na het verbinden. Ontbreekt het bestand, dan logt de client een duidelijke fout.
- **Auditlog op de laptop:** `C:\Nova_AI\client\nova_audit.log` (aparte logger `nova_client.audit`, `propagate=False`). Per commando een regel `ONTVANGEN command_id=... type=... <details>` (nog voor het uitgevoerd wordt, ook voor geweigerde of onbekende commando's) en een regel `RESULTAAT command_id=... app=... ok=... reden=...`. Bij `open_html` komt enkel de bestandsnaam in het log, nooit de inhoud; een URL wordt op 200 tekens afgekapt.

**Bestanden die erbij horen (staan NIET in de code of in git):** `.env` op battleserver (regel `NOVA_CLIENT_TOKEN=...`) en `nova_token.txt` op de laptop. Het token delen of in een chat plakken doe je niet; bij twijfel maak je een nieuw (`python -c "import secrets; print(secrets.token_urlsafe(32))"`) en zet je het op beide plekken.

**Uitrol-volgorde die werkte:** eerst de laptop (de oude server negeert het onbekende berichttype `auth` met een onschuldige print), daarna de server en `/reboot`. Zo ging er geen sensorverbinding verloren.

**Live bevestigd (24 oktober 2026):** juist token wordt geaccepteerd; `open vlc` en `sluit vlc` staan met `ONTVANGEN` en `RESULTAAT` in het auditlog; met een bewust fout token weigert de server (laptop ziet `received 1008 (policy violation) Niet toegestaan`) en na het terugzetten verbindt de laptop weer.

**Let op bij het lezen van de serverlog:** het adres in de weigermelding is `172.17.0.1`, de Docker-gateway, niet het echte adres van de laptop of van een indringer.

**Nog open:** `avatar_bridge` (punt 40, poort 8766) moet hetzelfde mechanisme krijgen vóór ze live gaat. De verbinding die af en toe wegvalt is verklaard: de laptop gaat in Modern Standby (zie nova_changelog.md, 31 oktober 2026).

##### Layer 5 — Zichtbaarheid + webcam-correcties (30 september 2026)

**Nieuwe harde stopregel "Kevin kan het niet zien"** in `_bepaal_interrupt()`, net als "niemand aanwezig" VÓÓR de score. Kevin "kan het zien" als hij in de laatste `ZICHTBAAR_NA_BERICHT_MINUTEN` (10) zelf iets typte (`chat_message` of `debug_command`, beide opgevangen via een subscribe in `__init__`), OF als hij NU actief (focus `actief`) is in het Nova-project in VS Code (`is_working_on_nova`) of in een `talking_to_nova`-venster. Reden: sinds Nova 24/7 op battleserver draait, verschijnt een proactief bericht enkel in haar eigen terminal. Zonder deze regel sprak ze 's nachts of bij een dichte laptop tegen een lege terminal. Het tijdstip van het laatste bericht wordt bewust NIET opgeslagen: na een herstart blijft Nova stil tot Kevin iets typt. Nieuwe velden in de context: `kevin_kan_zien`, `minuten_sinds_laatste_bericht` (zichtbaar in het `context`-commando). `_bepaal_interrupt()` kreeg twee keyword-parameters met standaardwaarde (`kevin_kan_zien=True`, `zichtbaarheid_reden=""`), zodat oude aanroepen en tests ongewijzigd blijven werken.

**Webcam-stopregel verfijnd:** "0 gezichten" is geen harde stop meer als er recente input was (focus `actief`, minder dan 2 min). Live gezien: één gemist webcambeeld blokkeerde alles terwijl Kevin zat te typen. Input weegt nu zwaarder dan één beeld, en de reden toont dit als +0-regel. 0 gezichten ZONDER recente input blijft de harde stop.

**Eigen vervaltijd voor de webcam** in `client_bridge.py`: `PRESENCE_VERVAL_SECONDEN = 420` (7 min), naast de gewone `DATA_VERVAL_SECONDEN = 180` voor activity/focus. De webcam meet maar elke 5 min, dus met 3 min vervaltijd zag Nova 2 van elke 5 minuten "onbekend". Wie het webcaminterval in `nova_client.py` wijzigt, moet deze waarde altijd iets groter houden.

##### Layer 5 — Afwezigheid: vergrendelde laptop (3 oktober 2026)

**Nieuwe module `modules/context/afwezigheid.py`** (automatisch geladen door module_loader, geregistreerd als `"afwezigheid"`). Het Windows-vergrendelscherm komt binnen als activiteit `afwezig` (`nova_client.py`: `"vergrendelingsscherm": "afwezig"`). Wat er dan gebeurt:
- **Nova zwijgt:** `context_manager.py` zet `kevin_kan_zien = False` (vóór `_bepaal_zichtbaarheid()`, want die zegt nog 10 min "kan zien" na Kevins laatste bericht) → bestaande harde stopregel. Nieuw veld `is_afwezig` in de context en "Afwezig: ..." in het `context`-commando.
- **Proactieve berichten worden bewaard:** `main.py`'s `on_chat_response()` vraagt `afwezigheid.onderschep_bericht()` of een bericht uit een ANDERE thread dan de hoofdthread (= proactief) bewaard moet worden. Antwoorden op wat Kevin typt worden nooit onderschept. Max 10 berichten, max 12 uur oud, dubbels weg.
- **Welkom terug:** bij de eerste echte vensterwissel na het ontgrendelen publiceert de module `afwezigheid:terug` en zegt Nova "Welkom terug! Je was X weg", met de bewaarde berichten erbij. Zonder bewaarde berichten enkel vanaf `MIN_MINUTEN_VOOR_WELKOM` (5).
- **Pauzetellers resetten:** `session_watcher.py` reset bij `afwezigheid:terug` (vanaf `PAUZE_RESET_NA_AFWEZIG_MINUTEN`, 5) de pauzeteller (`_sessie_start`/`_laatst_actief`/`laatste_melding_time`) en de "mag ik storen?"-teller. Tijdens afwezigheid: geen pauze-melding, geen storen-vraag, en `afwezig_gedetecteerd` telt niet als nieuwe activiteit.
- **Slaapstand na vergrendelen:** `RemoteActivityDetector.detect_activity()` publiceert niets meer als er geen (verse) data is — anders gaf een slapende laptop een nep-`unknown`, wat als "Kevin is terug" gelezen werd.

Live bevestigd 3 oktober 2026 (9 min weg → welkom + pauzeteller gereset). Open verbeterpunten: zie Volgende stappen 36 en 37.

#### Layer 6 — Personality/Identity écht aangesloten op de tone-pipeline (afgerond 17 juli 2026)

**VOLLEDIG AFGEROND** — sluit `identity_ROADMAP.md`'s Fase 2 t/m 5 af (Fase 1 was al klaar). Fase 6 "Adaptive Learning" volgde kort daarna alsnog, zie de aparte sectie "Layer 6, Fase 6" verderop — heel Layer 6 is inmiddels compleet.

**Het probleem vóór deze sessie:** `personality_engine.py` en Layer 5's `context_manager.py` berekenden allebei bruikbare output (`personality_style` via `generate_response_style()`, en `response_style` via `_bepaal_response_style()`, zie Layer 5 hierboven) die al helemaal door de pipeline tot in `expression_inject` werd doorgegeven — maar nergens werd uitgelezen. Pure dode data, decoratief meegesleept zonder ooit het uiteindelijke antwoord te beïnvloeden.

**Gemaakte wijzigingen (5 bestanden, in volgorde):**

1. **`tone_engine.py`** — bugfix: `_apply_personality_modifiers()` gebruikte de niet-bestaande key `traits["warmth"]` i.p.v. `traits["social_warmth"]`, waardoor Kevin's echte warmte-trait nooit doorwerkte.
2. **`response_pipeline.py`** — nieuwe `_get_response_style()`-helper die `context_manager.get_current()` opvraagt via `event_bus.modules.get("context_manager")` (dezelfde manier waarop `main.py` bv. `zone` opvraagt), en `response_style` toevoegt aan alle drie `pipeline_response`-publicaties (`on_greeting`, `on_layer4_response`, `on_fallback`).
3. **`chat_response_engine.py`** — geeft `response_style` door van `pipeline_response` naar `expression_inject` (tussenstap die het anders zou laten vallen).
4. **`expression_injector.py`** — de kern van de koppeling: `response_style == "kort"` onderdrukt nu volledig emoji's/gestures/uitroeptekens (Layer 5 zag al dat Kevin met iets anders bezig is); `personality["dramatic"]` (uit `generate_response_style()`, True bij `dramatic_flair_state > 0.5`) voegt nu zichtbaar een `!` toe waar dat voorheen nooit gebeurde; `personality["interrupts"]` (True bij hoge impulsiviteit) maakt reacties directer.
5. **`context_manager.py`** — `_bepaal_response_style()`'s early-return (`if not should_interrupt: return "normaal"`) verwijderd. Bewuste ontkoppeling: `should_interrupt` (mag Nova PROACTIEF spreken) en `response_style` (HOE moet een antwoord klinken als er sowieso een antwoord komt) zijn onafhankelijke vragen — Kevin kan tijdens het coderen een korte vraag stellen, en dan is "kort" het juiste advies ook al zou Nova zelf niet uit eigen beweging onderbreken.
6. **`style_profiles.json`** — 19 ontbrekende tone/pace-combinaties aangevuld (van 8 naar 27 profielen), plus een fallback in `tone_engine.py._apply_style_profile()` die bij een ontbrekende exacte key terugvalt op het eerste profiel met dezelfde `tone`-prefix, zodat nooit meer een combinatie stil zonder emoji/gesture blijft.

**Fase 5, laatste stuk — `identity_state → memory`:** `PersonalityEngine.__init__()` krijgt nu `event_bus` mee (doorgegeven vanuit `response_pipeline.py`). Nieuwe methode `_publish_state_update()` publiceert `identity_state:updated` (met `trigger`, `current_mood`, `current_energy`, `expressive_intensity`, `impulsivity_modulation`, `dramatic_flair_state`, `overstimulation_level`) telkens `update_state()` draait. **Geen enkele wijziging nodig geweest in `memory.py` zelf** — die subscribet al op `"*"` (event_bus.py's wildcard-mechanisme) en `identity_state:updated` stond niet in `memory.py`'s `ignore_types`, dus wordt automatisch opgeslagen in `interactions.jsonl`/`interactions.db`.

**Live getest en bevestigd (17 juli 2026):**

- Normaal: `Nova: Hey user, leuk dat je er bent! 😊 ✨` (emoji's nu zichtbaar via `warm_snel`-profiel)
- Kort (tijdens actief coderen, focus "actief"): `Nova: Hey user, leuk dat je er bent` (geen `!`, geen emoji's) — herhaald bevestigd over 3 opeenvolgende berichten terwijl coding-activiteit opliep van 0.1 naar 1.7 minuten
- `interactions.jsonl` bevat na een "hey"-groet een `identity_state:updated`-regel met alle verwachte velden correct gevuld

**Update (17-18 juli 2026):** Fase 6 "Adaptive Learning" leek hier aanvankelijk nog "later" — bleek al kort daarna in dezelfde sessie alsnog opgepakt en volledig afgerond. Zie de aparte sectie "Layer 6, Fase 6 — Adaptive Learning" verderop voor de volledige uitwerking.

---

#### Layer 6, vervolg — Stabiliteitsbugs na de eerste koppeling (17 juli 2026)

Direct na bovenstaande koppeling meteen zichtbaar geworden doordat de tot dan toe dode `BehaviorModifiers`-klasse voor het eerst echt werd aangeroepen — twee losse, na elkaar ontdekte bugs, beide inmiddels opgelost:

1. **`apply_energy_modulation()` liep vast op 1.0.** Oorspronkelijke gewichten (`base*0.7 + chaos*0.3 + huidige*0.2`) telden op tot 1.2 i.p.v. 1.0 — bij Kevin's (toenmalige) hoge traits (`energy_level 0.92`, `chaotic_variability 0.85`) clampte dit altijd naar de bovengrens, en die geclampte 1.0 voedde zichzelf terug in de volgende ronde. Gefixt door de gewichten te herverdelen naar `0.5/0.2/0.3` (samen exact 1.0) — `behavior_modifiers.py`.
2. **`update_state()`'s `energy_boost`/`energy_drop` clampten nooit tussentijds.** Ook na fix #1 kon een tussenwaarde (bv. 0.9 + energy_boost 0.40 = 1.30) nog steeds `apply_energy_modulation()` scheef voeden, ondanks correcte gewichten. Opgelost met een tussentijdse clamp direct na de `energy_boost`/`energy_drop`-toepassing, vóór de modifiers aan de beurt komen — `personality_engine.py`.

Beide bevestigd met live cijfers (energie convergeert nu stabiel naar een evenwicht, geen vastzitten meer op 1.0 na herhaalde triggers).

---

#### Layer 6, karakterherziening — volledige persoonlijkheid herzien (17 juli 2026)

**Aanleiding:** tijdens het testen van bovenstaande koppelingen viel op dat Nova al na ~5 gewone berichten "omsloeg" naar een overprikkelde/chaotische staat (`overstimulation.level` ging met vaste `+0.15`/trigger-stappen te snel naar de `0.75`-drempel). Kevin gaf aan dit niet te willen — en signaleerde daarbij een fundamenteler punt: **alle bestaande identity/personality-bestanden (`traits.json`, `identity.json`, `emotion_rules.json`, `style_profiles.json`, `gesture_profiles.json`) waren oorspronkelijk door Copilot geschreven, vóór Kevin er zelf goed zicht op had** — dus in plaats van enkel het omslaan-probleem te patchen, is bewust gekozen voor een **volledige, doordachte herziening van Nova's basiskarakter**, ditmaal met Kevin's eigen input als bron in plaats van Copilot's oorspronkelijke, ongecontroleerde keuzes.

**Nieuwe karakterrichting (bepaald in overleg, sparring-vragen via `ask_user_input_v0`):**

- Mix van kalme AI-butler (Jarvis/Gideon/Tau-achtig: zelfregulerend, competent) én gelijkwaardige, scherpe vriendin (geen onderdanigheid, mag tegenspreken/bekritiseren — **mits feitelijk onderbouwd**, dat laatste is een gedragsregel, geen trait, nog niet apart geborgd in code).
- Rustig basistemperament, keert snel terug naar evenwicht (geen opstapelende chaos meer).
- Humor: droog, sarcastisch, bijdehands, mag luchtig zijn.
- Bij Kevins frustratie: leeft mee, blijft zelf stabiel (geen eigen emotionele piek).
- Vaste aanspreekvorm: consequent "Kevin" i.p.v. generiek "jij".
- Leeftijd: **live berekend** vanaf `built_on`, geen los, verouderend getal meer.
- **Traits blijven bewust STATISCH** (niet dynamisch/lerend) — expliciete keuze: dynamische/lerende traits horen bij Fase 6 "Adaptive Learning" (zie hierboven, bewust later), niet vermengen met deze herziening zolang de basis nog niet bewezen stabiel is. `identity_state.json` blijft de enige laag die per interactie schommelt, binnen de grenzen die de (vaste) traits bepalen.

**6 stappen, elk apart getest en bevestigd:**

1. **`traits.json`** — volledig herschreven. Kernverschuivingen: `chaotic_variability` 0.85→0.15, `self_regulation` 0.55→0.85 (samen de kern van de stabiliteitsfix), `energy_level` 0.92→0.55, `impulsivity` 0.78→0.30, `dramatic_flair` 0.70→0.15. `curiosity`/`associative_thinking`/`reflection_depth` bewust hoog gehouden (competentie, niet chaos). `boundary_respect`/`safety_alignment` ongewijzigd op 1.00 (veiligheidsgerelateerd, nooit aangepast). Bevestigd: nieuw energie-evenwicht rond ~0.60 i.p.v. ~0.90-1.0.
2. **`identity.json` + `schema.json`** — volledig herschreven. `core_traits`, `temperament`, `communication_style.humor_style` (→ `droog_sarcastisch_bijdehands`), `appearance_profile`/`sensorimotor_profile` (rustiger fysieke taal, geen "moeite met stilzitten" meer), `interaction_nuance.response_to_frustration` (nieuw veld: "blijft stabiel, leeft mee zonder te overdrijven"). Nieuw `address_style`-object (`addresses_kevin_as: "Kevin"`). `age` op `null` gezet (`age_calculated: true` als markering) — vereiste `schema.json`-aanpassing (`age` toegestaan als `integer` of `null`, `address_style` toegevoegd als optioneel object). Bevestigd: laadt en valideert zonder fout.
3. **`emotion_rules.json` + `emotion_engine.py`** — volledig herschreven regelbestand: alle `energy_boost`/`expressiveness_boost`-waarden verlaagd (bv. excitement 0.40→0.15), `puberaal_expressions` vervangen door droge/bijdehandse teksten ("Tja.", "Interessant. Vertel meer." i.p.v. "WAT?!"/"omg serieus"), `dramatic_flair_rules.conditions` ingekort tot enkel `grote_verrassing`. In `emotion_engine.py`: de hardcoded overstimulation-stap van `+0.15`→`+0.06` per trigger, decay van `-0.05`→`-0.08`, default `decay_per_minute` 0.05→0.10 (LET OP: Kevin's `emotion_state.json` had dit veld al expliciet op 0.05 staan, dat overschrijft de nieuwe default — bewust niet overschreven, staat nog open of dat handmatig aangepast moet worden). **Dit loste het "boem na 5 berichten"-probleem aantoonbaar op** — bevestigd met 6x snel "hey": bleef volledig op `warm_snel`, nooit meer `overprikkeld_chaotisch_snel`.
4. **`style_profiles.json` + `gesture_profiles.json` + `tone_engine.py`** — alle 27 style-profielen (aantal bewust behouden, Kevin wilde niet terugsnoeien "voor de zekerheid/toekomst") herschreven: max 1 emoji per profiel (nooit meer een reeks van 3), droge/bijdehandse filler-words, 😏/😉 specifiek bij sarcastische/droge situaties vs. 🙂 bij oprechte warmte. **Nieuwe koppeling ontdekt en gebouwd:** `gesture_profiles.json` werd door `tone_engine.py` wel ingeladen maar NOOIT gekoppeld aan `tone["gesture_data"]` — vierde voorbeeld van hetzelfde "dode data"-patroon deze sessie. Nieuwe `_apply_gesture_data()`-methode in `tone_engine.py` lost dit op; elk gesture-profiel kreeg een nieuw `text_hint`-veld (bv. `"*kleine glimlach*"`, `null` voor `minimal`/`none` om overdaad te vermijden). Bevestigd: tekst-hints verschijnen nu echt in Nova's antwoorden.
5. **Aanspreekvorm "Kevin"** — nieuwe `get_current_speaker()`-methode in `presence_detector.py`, bewust NIET als identiteitsherkenning (dat vereist een zwaarder ML-model, staat apart in de roadmap als "Face identity recognition") maar als expliciete, symbolische aanname ("wie typt is Kevin, tenzij er later een login/identificatie bijkomt") — bewust op deze centrale plek gezet zodat een toekomstige echte herkenning enkel deze ene methode moet vervangen, niets anders. `intent_router.py`'s `detect_greeting()` roept nu `_get_sender_name()` aan (die `presence_detector.get_current_speaker()` bevraagt via `event_bus.modules`, met fallback "Kevin") i.p.v. de oude hardcoded `"sender": "user"`. `response_pipeline.py`'s eigen fallback ook van `"jij"` naar `"Kevin"`. Bevestigd: `"Hey Kevin, leuk dat je er bent!"`.
6. **Live leeftijdsberekening** — nieuwe `_bereken_leeftijd_tekst()`-helper in `self_query.py` (pure `datetime.date`-aftrekking vanaf `built_on`, geen ML/schatting). `antwoord_leeftijd()` toont nu zowel bouwdatum als berekende tijd ("Ik ben gebouwd op 2026-03-15 -- dat is intussen 4 maanden geleden"). **Bijkomende bugfix gevonden:** `antwoord_wie_ben_je()` las nog het oude `"age"`-veld (altijd "onbekend" sinds stap 2 `age: null` zette) — nu ook overgezet naar `_bereken_leeftijd_tekst()`. Bevestigd via beide vragen ("hoe oud ben je", "wie ben je").

**Kleine polish nadien:** dubbel leesteken (`"...4 maanden.!"`) gefixt in `expression_injector.py`'s `_inject_puberal()`/`_inject_dramatic_flair()` — een bestaand eindteken wordt nu eerst gestript (`rstrip(".!?")`) vóór er een `!` bijkomt.

**Regressiecontrole na afronding (17 juli 2026):** alle 7 kernbestanden (`tone_engine.py`, `personality_engine.py`, `response_pipeline.py`, `expression_injector.py`, `presence_detector.py`, `self_query.py`, `intent_router.py`) opnieuw, in hun actuele staat, gecontroleerd op onderlinge consistentie — geen dode verwijzingen, geen oude keys, geen vergeten koppelingen gevonden. Andere modules (chess, weather, help, wiki, math) lopen allemaal via dezelfde `layer4_response`/`chat_response`-route naar `response_pipeline.py`/`expression_injector.py`, dus die profiteren automatisch mee zonder zelf aangepast te zijn. *(Historische stand op 17 juli 2026 — sinds 29 juli 2026 publiceert `chess_engine.py` voor zijn zet-evaluatie ook zelf actief naar `layer4_response`, zie de bijgewerkte `chess_engine.py`-rij en `layer4_response`-sectie verderop.)*

**Precisering (1 augustus 2026):** "wiki" hierboven is bij nazicht nooit via `layer4_response` gaan lopen — `wikipedia_teacher.py` publiceert overal `chat_response` (kale tekst, geen tone-pipeline/emoji's). Dat is een BEWUSTE keuze, geen vergeten koppeling: voor technische overzichten (definities met bronvermelding, relatielijsten, disambiguatie-keuzevragen) is de kale, scanbare vorm gewenst — stemming/emoji's zouden zulke lijsten minder overzichtelijk maken. Nieuwe module `concept_overview.py` ("wat weet je allemaal over X") volgt bewust hetzelfde patroon, zelfde reden.

**Bewust NIET meegenomen in deze herziening:**

- `behavior_modifiers.py`'s gewichten-fix (zie sectie hierboven) was al opgelost vóór de karakterherziening begon, dus die twee bugfixes gelden voor zowel de oude als de nieuwe traits-waarden.
- Het "mag tegenspreken, maar moet feitelijk kloppen"-gedragsregel is een uitspraak over gewenst gedrag, nog GEEN concrete code-wijziging — vereist waarschijnlijk aanpassingen in `intent_router.py`/`response_engine.py`/`semantic.py` om te voorkomen dat Nova ongefundeerde beweringen doet. Open werkpunt.
- Gesture-koppeling geldt vooralsnog puur tekstueel (`text_hint` in de chat). Sinds 10 oktober 2026 bestaat er wel een 3D-avatar op de laptop (zie sectie "Nova Avatar"), maar de `text_hint`'s zijn daar nog niet aan gekoppeld — dat gebeurt via de nog te bouwen `avatar_bridge` (Volgende stappen punt 40).

---

#### Layer 6, Fase 6 — Adaptive Learning, volledig gebouwd en getest (17-18 juli 2026)

**VOLLEDIG AFGEROND** — sluit `identity_ROADMAP.md`'s laatste, tot dan toe bewust openstaande fase af. Nova kan nu, binnen harde symbolische grenzen, langzaam qua persoonlijkheid meegroeien op basis van hoe Kevin met haar omgaat — zonder dat een taalmodel of black-box ooit de kernredenering wordt.

**Architectuurprincipe (bewust vastgelegd vóór het bouwen):** een klein, bounded ML-classificatiemodel (TF-IDF + Logistic Regression, dezelfde aanpak als de al geplande intent classifier) mag EEN signaal-label per bericht bepalen. Alle beslissingslogica daarna — welke trait, hoeveel, wanneer, binnen welke grenzen — blijft 100% symbolisch vastgelegd in JSON-regelbestanden. Het model "beslist" niets over Nova's gedrag, exact zoals Stockfish een zet-score levert zonder zelf te bepalen of Nova die zet speelt.

**Kernontwerp, bepaald in overleg (sparring-vragen via `ask_user_input_v0`):**

- Alle 17 traits mogen zowel stijgen als dalen — geen enkele mag enkel één kant op.
- Drie tempo-categorieën, "zo mens-mogelijk" ontworpen: **traag** (social_warmth, loyalty, self_regulation — drempel 75 signalen, stap 0.02), **middel** (curiosity, reflection_depth, stubbornness_soft, expressiveness, emotional_color_intensity, associative_thinking, focus_hyperfocus_tendency — drempel 25, stap 0.025), **snel** (reactivity, impulsivity, chaotic_variability, energy_level, dramatic_flair — drempel 12, stap 0.03). `boundary_respect`/`safety_alignment` blijven volledig uitgesloten — veiligheidsgerelateerd, nooit door adaptive learning aan te passen.
- Groeigrenzen: elke trait mag max 0.25 afwijken van zijn (net herziene) startwaarde uit `traits.json`, met 0.05/0.95 als absoluut plafond — een "persoonlijkheidskern" die nooit volledig kan verdwijnen, ook niet na maanden signalen.
- Signalen (uitgebreider dan enkel positief/negatief, op Kevins expliciete verzoek): `frustratie`, `waardering`, `interesse`, `verwarring`, `focus`, `kilte` — elk gekoppeld aan specifieke traits in specifieke richtingen, vastgelegd in een nieuw, apart bestand `signal_trait_mapping.json` (bewust gescheiden van `adaptive_rules.json`: dat laatste gaat over HOE een trait beweegt, dit nieuwe bestand over WELK signaal WELKE trait raakt). `stubbornness_soft` en `emotional_color_intensity` bewust NIET gekoppeld — geen duidelijk signaal geïdentificeerd, blijven op hun startwaarde tot dat verandert.
- Veiligheidsrem tegen drift bij automatische hertraining: een nieuwe modelversie wordt PAS actief als ze op een vast, apart ijkpunt-testsetje (`benchmark_data.json`, nooit gebruikt als trainingsdata) minstens even goed scoort als de huidige actieve versie — zelfde soort principe als Kevins bestaande "nightly build, Kevin reviews 's ochtends"-workflow, maar hier volledig geautomatiseerd zonder handmatige review nodig.

**6 onderdelen, elk apart gebouwd en getest:**

1. **Trainingsdata + trainingsscript.** Nieuwe bestanden `training_data.json` (45 handgeschreven voorbeeldzinnen over 6 categorieën incl. een bewust toegevoegde `neutraal`-categorie, later uitgebreid met `focus`, 7 nieuwe voorbeelden) en `benchmark_data.json` (apart ijkpunt-setje, nooit trainingsdata). Nieuw `train_classifier.py`: traint TF-IDF+LogisticRegression, toetst tegen het ijkpunt, slaat het nieuwe model altijd op als "kandidaat" maar wordt enkel "actief" bij een score ≥ de huidige versie. **Bug gevonden en gefixt vóór Kevin het ooit zag** (lokaal getest door Claude): `TypeError` bij de allereerste training, want er was nog geen bestaand model om `nieuwe_score >= huidige_score` tegen te vergelijken (`huidige_score` was `None`) — opgelost met een expliciete `if huidige_score is None: wordt_actief = True`-tak. Live bevestigd bij Kevin: identieke score (0.9167) als bij Claude's lokale test.
2. **`adaptive_rules.json`.** Vaste tempo-categorieën + drempels + stapgroottes + min/max-grenzen per trait, zoals hierboven beschreven. Puur data, geen logica.
3. **`growth_metrics.json` + `signal_trait_mapping.json`.** Eerste: lopende tellers per trait (positive_count/negative_count/total_shifts/last_shift). Tweede: de signaal→trait-koppeltabel.
4. **`microlearning.py` (nieuw bestand, was tot dan leeg).** Luistert op een NIEUW event `raw_user_message`, dat `intent_router.py`'s `route()` nu publiceert vóór de eigenlijke intent-routing begint (nodig omdat er tot dan geen centraal "elk bericht"-event bestond — enkel `intent_fallback` had de ruwe tekst, wat herkende intents zou missen). Gebruikt het getrainde model via een MARGE-gebaseerde zekerheidscheck (verschil tussen winnende en op-één-na-beste klasse, NIET een absolute confidence-drempel — bij 6 klassen en een kleine dataset liggen alle absolute scores relatief laag, ook bij overduidelijk correcte voorspellingen, dus een vaste drempel zou bijna alles als onzeker bestempelen). Marge < 0.10 → twijfelgeval, wordt gelogd in nieuw bestand `uncertain_signals.jsonl` (toekomstige trainingsdata) én valt terug op de oorspronkelijke, eenvoudigere woordenlijst-aanpak als extra controle. Moest handmatig aan `module_loader.py` toegevoegd worden (staat in `identity/`, niet `modules/`, dus buiten de dynamische scan — zelfde architecturale les als `self_query.py`).
5. **Live-koppeling naar `personality_engine.py`.** Zonder dit zou een trait-verschuiving wel op schijf (`traits.json`) terechtkomen, maar `PersonalityEngine`'s eigen, al bij opstart ingelezen `self.traits`-dictionary in het geheugen zou dat nooit weten tot een herstart. Opgelost via een nieuw `trait_shifted`-event dat `microlearning.py` publiceert, waar `PersonalityEngine` nu op subscribet (`_on_trait_shifted()`) om zijn in-memory `self.traits` direct bij te werken — geen dubbele import, geen directe object-referentie tussen beide modules, consistent met hoe de rest van Layer 6 gekoppeld is. **Live bevestigd binnen één ononderbroken sessie, zonder herstart:** `reflection_depth` verschoof van 0.8 naar 0.825 zichtbaar in een nieuw, tijdelijk debug-commando `traits` (toegevoegd aan `main.py`, naast het bestaande `context`-commando, mag later weer verwijderd worden).
6. **Automatische hertraining-trigger.** Draait BEIDE bij opstart én doorlopend tijdens het draaien (bewuste keuze — Nova draait 24/7 als daemon, "enkel bij opstart" zou in de praktijk zelden voorkomen). Nieuw bestand `hertraining_status.json` onthoudt hoeveel regels er in `uncertain_signals.jsonl` stonden bij de laatste training, zodat enkel NIEUWE twijfelgevallen meetellen. Drempel: 20 nieuwe sinds de laatste training, OF (enkel bij opstart, als er nog nooit getraind is) al 10+ aanwezig — voorkomt dat een systeem met wat verzamelde data blijft "hangen" wachten op precies 20 voor de allereerste ooit. Bij een succesvolle, actief geworden nieuwe modelversie: `microlearning.py` herlaadt zijn eigen `self.model` meteen — dezelfde soort live-koppelingsfout als onderdeel 5 zou anders zijn teruggekeerd.

**Live end-to-end bevestigd (18 juli 2026):** met 23 kunstmatig aangevulde regels in `uncertain_signals.jsonl` (test-opzet, geen organische data) toonde de opstart-log correct `[MICROLEARNING] 23 nieuwe twijfelgevallen sinds de laatste hertraining — automatische hertraining wordt gestart` gevolgd door `Nieuwe modelversie is beter of gelijk aan het ijkpunt — wordt nu actief geladen`, en `hertraining_status.json` verscheen met het juiste aantal en tijdstip. Volledige cirkel (verzamelen → hertrainen → ijkpunt-toetsen → automatisch actief worden → in-memory herladen) bevestigd zonder enige handmatige tussenkomst van Kevin.

**Tussentijds gevonden en gedicht gat:** `signal_trait_mapping.json` bevatte van meet af aan een `"focus"`-signaal (gekoppeld aan `focus_hyperfocus_tendency`/`chaotic_variability`), maar dat signaal kwam nergens voor in `training_data.json` of de woordenlijst-fallback — kon dus nooit herkend worden. Gedicht door 7 nieuwe trainingsvoorbeelden + 2 benchmark-voorbeelden + een woordenlijst-uitbreiding toe te voegen, gevolgd door een handmatige hertraining. Live bevestigd: `focus_hyperfocus_tendency`/`chaotic_variability`'s tellers bewogen correct na één testbericht.

**Bewust NIET meegenomen / open gebleven:**

- ~~Geen mensencontrole per individueel twijfelgeval~~ — **HERZIEN (2 oktober 2026):** deze keuze bleek zelfbevestigend leren op te leveren. Het `signaal`-veld van een twijfelgeval is de eigen onzekere gok van het model, en die werd als trainingslabel gebruikt (586 van 654 trainingsvoorbeelden waren zulke gokken, grotendeels "commando = kilte"). Bovendien was de benchmark niet onafhankelijk: de 7 focus-zinnen en "reboot jezelf even" stonden letterlijk ook in `training_data.json`. Nu: twijfelgevallen tellen enkel mee met een `label_kevin`-veld (in te vullen via het debug-commando `label signaal`/`label sentiment`, of voor signaal automatisch als `label_auto` bij een ondubbelzinnig strikt trefwoord — zie Fase B in nova_changelog.md); de benchmark heeft nieuwe, onafhankelijke zinnen. Zie nova_changelog.md.
- De marge-drempel (0.10) en tempo-drempels/stapgroottes zijn Claude's onderbouwde voorstellen, door Kevin goedgekeurd — geen wiskundig "bewezen optimale" waarden, kunnen later bijgesteld worden als de praktijk daar aanleiding toe geeft.
- Nog geen enkele ECHTE (niet kunstmatig opgezette) automatische hertraining heeft op dit moment plaatsgevonden — de bevestiging hierboven gebruikte een bewust kunstmatig aangevulde test-dataset. De eerste organische hertraining zal vanzelf gebeuren naarmate Kevin Nova blijft gebruiken en er op natuurlijke wijze 10-20+ twijfelgevallen opbouwen.

---

#### Layer 7 — Emergence Engine (VOLLEDIG AFGEROND, 22 juli 2026 ✅)

Architectuurbeslissingen vastgelegd in overleg vóór het bouwen (zie `layer7_startbericht.md`, niet in dit bestand maar apart bewaard):

- **Harde grens ML vs. symbolisch:** insight-hérkenning (patronen/clusters vinden) mag later een bounded ML-specialist worden, net als de geplande intent classifier. De output-táál (de sjabloonzin die Nova zegt) blijft ALTIJD sjabloon-gebaseerd — geen LLM/generatie. ML mag dus ooit "wat is belangrijk" herkennen, nooit "hoe zeg ik dit" verzinnen.
- **Scope eerste versie:** max 3-4 insight-types (topic-frequentie/Layer 1, tijdspatroon/Layer 2, kennisdichtheid/Layer 3, evt. personality drift/Layer 6), niet alles tegelijk. **Alle 4 zijn gebouwd.**
- **Sjablonen klein gehouden:** ~4-6 opening-, ~4-6 midden-, 2-3 afsluitingsvarianten per insight-type, voor manueel controleerbare coherentie.
- **Timing (mag Nova nu spreken) en inhoud-feedback (was dit insight juist) zijn twee gescheiden mechanismen.** Nadat Activity-Aware Interaction op 22 juli 2026 volledig werd afgerond (in een aparte chat), is de timing-gate hier alsnog aangesloten — zie eigen sectie hieronder.

**Nieuw bestand:** `modules/experimental/emergence_engine.py`. Krijgt, net als `response_engine.py` (Layer 4) en `context_manager.py` (Layer 5), een `layers`-dictionary mee bij `init_module(event_bus, layers)` — dus HANDMATIG geladen in `module_loader.py` (stap 3E, na stap 3D/microlearning, vóór de intent_router), niet via de dynamische module_loader-scan. `layers`-dict bevat: `semantic`, `word_associations`, `pattern_matcher`, `microlearning`.

**Fase 1a — insight-type 1: sterkste woordverband (Layer 1), afgerond en getest (20 juli 2026):**

- `analyze_topic_frequency()`: zoekt het sterkste, BETROUWBARE woordpaar over de hele Layer 1-dataset. Belangrijke correctie tijdens het bouwen: Layer 1's `get_stats()["strongest_associations"]` alleen gebruiken (zoals de oorspronkelijke roadmap-skeleton deed) koos stelselmatig eenmalige toevalstreffers (PMI wordt onbetrouwbaar hoog bij woorden die maar 1x samen voorkwamen), in plaats van een echt terugkerend patroon. Opgelost door het RUWE `associations`-attribuut rechtstreeks uit te lezen (dat wél `co_occurrence` bevat) en een TWEEDE drempel toe te voegen naast de bestaande PMI-confidence (`MIN_CONFIDENCE_WOORDVERBAND = 0.5`): `MIN_CO_OCCURRENCE_WOORDVERBAND = 5`, vaste symbolische waarden, geen geleerde/dynamische drempel.
- Sjabloonsysteem (`_formuleer_woordverband()`): opening + midden + afsluiting, willekeurig gekozen via `random.choice()`, zelfde patroon als Layer 4 Fase 5's `_kies_variant()`. 5 openingen, 5 middenstukken, 3 afsluitingen.

**Fase 1b — insight-type 2: sterkste tijdspatroon (Layer 2), afgerond en getest (20 juli 2026):**

- `analyze_timing_pattern()`: gebruikt Layer 2's `get_all_patterns()` (niet `get_stats()`, die geeft geen per-patroon-info terug) om het event_type met de hoogste `confidence` te vinden, mits `total >= pattern_matcher.MIN_OBSERVATIES_VOOR_ANOMALIE` — bewust dezelfde betrouwbaarheidsdrempel hergebruikt die Layer 2 zelf al gebruikt voor anomalieën, i.p.v. een nieuwe losse waarde te verzinnen.
- **Onderwerp-vertaling nodig:** `intent_router.py`'s `_emit_topic()` gebruikt bewust de Engelse, interne categorienaam (bv. `"chess"`, zie `topic_events_roadmap.md`) — zonder vertaling zou een Nederlandse sjabloonzin een los Engels woord tonen. Nieuwe `_topic_naam_labels`-opzoektabel (voorlopig enkel `"chess" → "schaken"`) lost dit op; onbekende/nieuwe topics vallen netjes terug op hun kale naam.
- `_onderwerp_label()` vertaalt ook `"chat_message"`/`"chat_response"` naar `"onze gesprekken"`.

**Fase 1c — insight-type 3: kennisdichtheid (Layer 3), afgerond en getest (20 juli 2026):**

- `analyze_knowledge_density()`: `semantic.py`'s publieke API (`SemanticConceptsModule`) heeft GEEN `get_stats()`. Gebruikt daarom het publieke (niet-underscore) attribuut `semantic_module.store.concepts` rechtstreeks (zelfde aanpak als Layer 1's `associations`-attribuut) — telt per concept het TOTAAL aantal relaties over ALLE senses samen, mits dat totaal minstens `MIN_RELATIES_VOOR_KENNISDICHTHEID = 3` haalt (voorkomt dat een concept met 1 relatie al als "meeste kennis" geldt).
- Live bevestigd tegen Kevin's echte `concepts.json`: "fiets" (13 relaties) als sterkste resultaat.

**Fase 1d — optioneel insight-type 4: personality drift (Layer 6), afgerond en getest (20 juli 2026):**

- **Belangrijke eerlijkheidscorrectie tijdens het bouwen:** dit meet NIET "hoeveel is een trait afgeweken van zijn originele startwaarde" — `traits.json` bevat enkel de HUIDIGE waarden, geen startwaarden, dus die berekening was met de beschikbare data niet eerlijk te maken. In plaats daarvan gebruikt `analyze_personality_drift()` `growth_metrics.json`'s `total_shifts` — welke trait het VAAKST daadwerkelijk is bijgesteld (niet enkel hoe vaak een signaal geteld werd, dat leidt pas tot een shift bij het bereiken van de drempel). Bij een gelijkstand in `total_shifts` beslist de meest recente `last_shift`-timestamp.
- **Architectuurkeuze (afgewogen met Kevin):** `personality_engine.py` leest `growth_metrics.json` zelf niet in — enkel `microlearning.py` doet dat. Om de bestaande laag-scheiding te behouden (elke laag praat met een ándere laag via een publiek object/methode, nooit door rechtstreeks een ander laag zijn interne bestand te lezen), kreeg `microlearning.py` een nieuwe, kleine publieke methode `get_growth_metrics()` — geeft de al-ingelezen, levende `self.metrics["traits"]`-dict terug (als kopie, tegen per-ongeluk-wijzigen). Geen nieuwe schijf-lezing nodig.
- `microlearning` toegevoegd aan `module_loader.py`'s `emergence_layers`-dictionary (stap 3E) — geen andere wijziging in de laadvolgorde nodig, stap 3D (microlearning) liep al vóór stap 3E.
- Nieuwe `_trait_labels`-opzoektabel vertaalt interne trait-namen (bv. `"reflection_depth"`) naar leesbaar Nederlands (`"hoe diep ik nadenk"`) — zelfde patroon als de topic-naam-vertaling uit Fase 1b.
- Live bevestigd tegen Kevin's echte `growth_metrics.json`: "hoe diep ik nadenk" (`reflection_depth`, 1 shift, meest recente timestamp) wint een gelijkstand met `social_warmth` (ook 1 shift, oudere timestamp).

**Confidence-gate → `layer4_response`, afgerond en getest (20 juli 2026):**

- **Eerlijkheidsprobleem opgelost vóór het bouwen:** de 4 insight-types gebruiken GEEN uniforme 0-1-confidence-schaal — `woordverband`/`tijdspatroon` gebruiken echte PMI/Layer 2-confidence (0-1), maar `kennisdichtheid`/`personality_drift` gebruiken een ruw AANTAL (relaties/shifts) als "confidence". Eén vaste drempel (bv. ">0.85" voor alles) zou dus oneerlijk zijn geweest. Opgelost met `LAYER4_DREMPELS`: een aparte, per-insight-type drempel — `woordverband`/`tijdspatroon`: 0.85, `kennisdichtheid`: 8, `personality_drift`: 3. Vaste, symbolische startwaarden (net als Layer 2's drempels), bewust HOGER dan de bestaande MIN_*-drempels die bepalen of iets ÜBERHAUPT als insight telt ("noemenswaardig genoeg om te onthouden" is een lagere lat dan "sterk genoeg om hardop te zeggen"). **Sinds 23 juli 2026 is deze vaste waarde het UITGANGSPUNT voor een feedback-aangepaste effectieve drempel — zie "Feedback-gebaseerde drempel-aanpassing" verderop.**
- **Architectuurkeuze:** de gate-logica zit RECHTSTREEKS in `reflect()` (geen aparte `event_bus.subscribe("emergence:insight", ...)`-listener) — `reflect()` is de enige plek die dit event ooit publiceert, dus een aparte subscribe zou alleen onnodige indirectie toevoegen zonder ontkoppelingsvoordeel. Anders dan bv. `personality_engine.py`'s subscribe op `trait_shifted` (een event van een ANDERE module, `microlearning.py`) — daar is een listener wél de juiste keuze.
- Insights die hun drempel halen worden, naast het bestaande `emergence:insight`-event, ook naar `layer4_response` gepubliceerd (`{"text": tekst}`) — de universele route naar Nova's tone-pipeline (zie `layer4_response`-sectie hierboven). Onbekende insight-types (nog geen drempel ingesteld) worden defensief NOOIT doorgelaten.
- Live bevestigd tegen Kevin's echte data (20 juli 2026): `woordverband` (0.92) en `kennisdichtheid` (13) haalden hun drempel en werden door Nova hardop uitgesproken (met stemming/emoji's via de tone-pipeline); `tijdspatroon` (0.49) en `personality_drift` (1) haalden hun drempel niet en bleven stil (enkel intern bijgehouden via `emergence:insight`).

**`feedback()` echte opslag, afgerond en getest (20 juli 2026):**

- Vervangt de eerdere lege stub. Slaat per insight-TYPE (niet per losse insight-tekst, zoals afgesproken in `layer7_startbericht.md`) `success_count`/`failure_count`/`last_feedback`/`last_result` op in `data/insight_feedback.json` — bewust plat JSON-bestand, zelfde filosofie als `word_associations.json`/`patterns_layer2.json`/`growth_metrics.json`.
- Gebruikt `modules/paths.py`'s `get_project_root(__file__)` voor het bestandspad (zelfde conventie als `weather.py`, de eerste gebruiker sinds 19 juli 2026) — geen zelf-geteld aantal `.parent`-niveaus.
- Defensief tegen een corrupt/ontbrekend bestand: begint gewoon met een lege dict i.p.v. te crashen.
- Tijdelijke testcommando's in `main.py`: `emergence feedback` (overzicht van alle opgeslagen statistieken) en `emergence feedback <type> <ok|slecht>` (feedback geven). Live bevestigd: correcte opslag en persistentie over Nova-herstarts heen.

**Feedback-gebaseerde drempel-aanpassing — afgerond en getest (23 juli 2026):**

- Vult het hierboven genoemde "nog niet gebruikt"-gat op: toekomstige insights houden nu wél rekening met de opgeslagen feedback-scores.
- Nieuwe methode `_effectieve_drempel(insight_type)`: berekent een aangepaste versie van de vaste `LAYER4_DREMPELS`-waarde, op basis van het VERSCHIL tussen `failure_count` en `success_count`. Werkt in BEIDE richtingen — veel "slecht" duwt de drempel omhoog (moeilijker te halen), veel "ok" duwt 'm juist omlaag (makkelijker te halen).
- Bewust GEEN blokkade, enkel een geleidelijke, omkeerbare rem: elke stap is `FEEDBACK_STAP_PERCENTAGE` (5%) van de originele drempel, begrensd door een `FEEDBACK_PLAFOND_PERCENTAGE` (20%) langs beide kanten. Stap en plafond zijn RELATIEF (percentage van het origineel), niet een vast getal — nodig omdat de 4 insight-types compleet verschillende schalen gebruiken (0-1 voor woordverband/tijdspatroon, ruwe aantallen voor kennisdichtheid/personality_drift).
- Onder `FEEDBACK_MIN_OBSERVATIES` (5) totale feedback-momenten: geen aanpassing, gewoon de originele drempel — te weinig data om iets te concluderen.
- `_haalt_layer4_drempel()` gebruikt sinds deze wijziging `_effectieve_drempel()` in plaats van rechtstreeks `LAYER4_DREMPELS`.
- Nieuw testcommando in `main.py`: `emergence drempel <type>` — toont originele drempel, effectieve drempel, en de ruwe feedback-stats naast elkaar.
- Live bevestigd tegen Kevin's echte data (23 juli 2026): bij 7 failures/1 success steeg de effectieve drempel voor `woordverband` van 0.85 naar 1.02 (plafond geraakt, dus vrijwel onhoorbaar geworden); na 5 extra "ok"-beoordelingen (6 success/7 failure totaal) daalde ze alweer naar 0.8925 — bevestigt zowel de geleidelijke opbouw als het snelle herstel.

**Gemeenschappelijk aan alle 4 insight-types:**

- Tijdelijk testcommando in `main.py`: `emergence` (roept `reflect()` handmatig aan, toont tekst + confidence per insight) en `emergence debug` (toont ruwe status van de `layers`-dictionary).

**Bijvangst tijdens het testen: bug #21 gevonden (zie `nova_changelog.md`).** `module_loader.py` vroeg Layer 1 overal op met de verkeerde dictionary-key (`"word_associations"` i.p.v. de echte `"word_associations_learner"`), waardoor zowel Layer 7 als — sinds 8 juli al — Layer 4's personal touch nooit echt werkten. Nu gefixt op beide plekken (stap 3B en 3E).

**Bijvangst tijdens het testen (Fase 1b): eigen fout van Claude, direct gevonden en gefixt.** Bij het opruimen van een dubbele `_onderwerp_label()`-definitie werd per ongeluk ook de functie-header van `analyze_topic_frequency()` verwijderd, waardoor `emergence` crashte met een `AttributeError`. Hersteld en sindsdien elke uitbreiding end-to-end getest (alle insight-types tegelijk via `reflect()`, niet enkel apart) vóór het bestand werd doorgegeven — geen vergelijkbaar probleem meer opgetreden bij Fase 1c/1d, de confidence-gate, of de feedback-opslag.

**Timing-gate → `context_manager.can_interrupt()`, afgerond en getest (22 juli 2026):**

- Nieuwe helper `_mag_nu_spreken()`: raadpleegt `context_manager.can_interrupt()` — dezelfde activiteit-ONAFHANKELIJKE check die `session_watcher.check_pauze()` ook al gebruikt voor de pauze-melding (combineert tijd/focus/aanwezigheid/gebruikelijk-moment tot één boolean).
- **Bewust NIET gebruikt:** `interruption_tracker.py`/`response_engine.beslis_interruption_gedrag()` — dat mechanisme is specifiek gebouwd rond een MET-NAAM-GENOEMDE, lopende activiteit (bv. "coderen") en genereert daarbij zelf zijn eigen vraag-tekst. Layer 7 heeft al een kant-en-klare insight-tekst en wil enkel weten "is dit sowieso een geschikt algemeen moment" — geen activiteit-specifieke vraag.
- `context_manager` toegevoegd aan `module_loader.py`'s `emergence_layers`-dictionary (stap 3E) — laadvolgorde klopte al (context_manager wordt geladen in stap 3C, ruim vóór stap 3E).
- Fail-open bij een ontbrekende of crashende `context_manager` (zelfde defensieve aanpak als `session_watcher.check_pauze()`) — liever een keer te veel spreken dan de hele Engine laten crashen of onterecht blijven zwijgen enkel omdat één laag ontbreekt.
- De gate zit vóór de `layer4_response`-publish, NA de bestaande confidence-gate — een insight moet dus ZOWEL zijn `LAYER4_DREMPELS`-grens halen ALS `_mag_nu_spreken() == True` zijn om daadwerkelijk hardop gezegd te worden. Faalt één van de twee, dan blijft het insight nog steeds gewoon intern bijgehouden via `emergence:insight`.
- **Live bevestigd (22 juli 2026):** met `woordverband` (0.92) en `kennisdichtheid` (13) die beide hun confidence-drempel haalden, bleef Nova toch stil op een moment waarop `context context`-commando `Mag onderbreken: False` toonde (reden: "ongebruikelijk moment volgens Layer 2: -1", om 21u). Bevestigt dat Layer 5 en Layer 7 correct onafhankelijk van elkaar samenwerken: Layer 7 bepaalt WAT gezegd zou worden, Layer 5 bepaalt OF dat nu mag.

**Met de timing-gate is Layer 7 — en daarmee de volledige 7-laags geheugenarchitectuur (Layer 0 t/m 7) — nu volledig afgerond.**

**Periodiek pad strenger gemaakt (30 september 2026).** `reflect()` (elke 10 min via `main.py`) sprak elk insight uit dat zijn drempel haalde, als blok van 3 zinnen, en omdat de 15-min-cooldown korter is dan 2 rondes, kwam hetzelfde blok om de 20 min terug. Nu, enkel voor het periodieke pad:
- **Maximaal 1 insight per ronde:** het insight met de grootste marge (`_marge()` = confidence gedeeld door de effectieve drempel, zodat de 0-1-schaal en de ruwe aantallen eerlijk vergelijkbaar zijn).
- **Enkel nieuwe inhoud** (`_is_nieuwe_inhoud()`): hetzelfde type wordt pas opnieuw gezegd bij een ander label (woord/concept/eigenschap/uur) of een getal dat minstens `INHOUD_GROEI_DREMPEL` (25%) hoger ligt. Dit maakt het gedrag "emergent": Nova reageert op verandering in de data, niet op een klok.
- **Lange cooldown per type met spreiding:** willekeurig tussen `PERIODIEK_COOLDOWN_MIN_UUR` (18) en `PERIODIEK_COOLDOWN_MAX_UUR` (30). Het willekeurige deel bepaalt enkel WANNEER, nooit WAT.
- Opgeslagen onder de sleutel `"_periodiek"` in `data/emergence_topic_cooldown_state.json` (bewust geen apart bestand: bestaande tests die dat bestand naar `tmp_path` omleiden, blijven zo automatisch geïsoleerd). Om opnieuw te testen: dat blok uit het bestand verwijderen en Nova herstarten.
- Het **reactieve pad** (`_on_elk_event`) houdt zijn 15-min-cooldown, maar noteert wat het zegt ook in het periodieke geheugen, zodat `reflect()` het niet kort nadien herhaalt.
- Elk resultaat van `reflect()` heeft een extra veld `"uitgesproken"` (True/False).

---

### 🔄 Semantic — Status & Roadmap

#### Fases 1-7 (VOLLEDIG KLAAR ✅)

| Fase | Omschrijving | Status |
| --- | --- | --- |
| 1 | Datastructuur & opslag | ✅ |
| 2 | Teach & Auto-Lear | ✅ |
| 3 | Relation Engine | ✅ |
| 4 | Query Engine | ✅ |
| 5 | Integratie (intent_router, chat, pipeline) | ✅ |
| 6 | Wikipedia-module | ✅ |
| 7 | Reasoning Layer (chaining, inference) | ✅ |

#### Fases 8-13 (Toekomst — semantic_extension_roadmap.md)

| Fase | Omschrijving | Type | Status |
| --- | --- | --- | --- |
| 8 | Causal Reasoning | Pure symbolisch | ✅ Klaar (11 oktober 2026, onderdelen 8.1-8.3, zie sectie "Reasoning Engine — Fase 8") |
| 9 | Temporal Semantics | Pure symbolisch | ✅ 9.1 klaar (ontstaansjaar) en 9.2 klaar (periodes, "wat was X in jaar Y", tijdlijn), beide 11 oktober 2026; 9.3 klaar (omgekeerd: "wat bestond er in 1960", "wat ontstond er tussen 1900 en 1950"). **Fase 9 is daarmee af.** |
| 10 | Uncertainty Tracking | Pure symbolisch | ✅ Klaar (13 oktober 2026, onderdelen 10.1-10.3, zie nova_changelog.md) |
| 11 | Knowledge Extraction (spaCy) | ML (parse) + symbolische regels | ✅ 11.1 extractor, 11.2 voorstellen + bevestigen (`extraheer X`, `neem N over`, `laat N vallen`), 11.3 aanbod na `wiki X` ("Typ 'ja'"), 2B `part_of` (onderdeel van), `causes` (veroorzaakt / leidt tot) en `is_a` via "ondersoort/vorm van", optie B (basisfiets → fiets), 11.4 doorverwijspagina's (`extraheer regen (neerslag)`), 17 oktober 2026. 18 oktober 2026: `used_for` (wordt gebruikt voor/om, middel om, dient voor) en het `help semantic`-blok. Open: README-licentieregel (CC BY-SA 4.0) |
| 12 | Semantic Similarity (embeddings) | ML | ✅ Stap 1 (losse specialist, meting) en stap 2 (voorstellen + `koppel N`/`negeer N`) klaar en live bevestigd, 19 oktober 2026. Stap 2b: wachtrij `gelijkenissen overlopen` met filters en richtingsoptie, live bevestigd. Stap 3 (aanvulling op PMI van Layer 1) bewust nog niet gebouwd. Zie sectie "Semantic Fase 12" |
| 13 | Graph Visualization | Pure symbolisch (tekenen, tellen, zoeken) | ✅ 13.1 data en meting, 13.2 pagina (interactieve 3D, v2 met groepskleuren en overzicht), 13.3 chatcommando's, 13.4 `open_html` naar de laptop, 21-22 oktober 2026. Help en Layer 7-label klaar (22 oktober). 13.5 vertakking per betekenis (24 oktober 2026): woorden met meerdere betekenissen krijgen een tak per betekenis. Niets meer open binnen Fase 13; vervolgidee: live graaf (Volgende stappen 57). |

**concepts.json:** gevuld met testdata (hond, dier, appel, pitvrucht, vliegtuig, democratie...) — productiedata, niet wissen.

---
### 🧩 Semantic Fase 11 — Knowledge Extraction met spaCy (11.1 t/m 11.4 klaar, 17 oktober 2026)

Nova stelt feiten uit Wikipedia **voor**; Kevin beslist. Er wordt niets automatisch opgeslagen (besluit 1A).

**Commando's:** `extraheer fiets` (of `haal kennis uit wikipedia over fiets`), `neem 2 over`, `neem alles over`, `laat 2 vallen`.

**Afgesproken ontwerp:** (1A) alleen voorstellen; (2A→2B) eerst `is_a` en `has_part`, daarna `part_of` en `causes` (**klaar**), `used_for` laatst/misschien niet (**niet gebouwd**); (3A) bron enkel Wikipedia-inleiding, geen URL's of geplakte tekst; "de/het" alleen in zin 1 als onderwerp = opgezocht woord; samengestelde onderwerpen ("basisfiets") worden bij het zoekwoord ("fiets") samengevoegd, maar alleen met een voorvoegsel uit `samenstelling_voorvoegsels` (basis, standaard).

**Wat de extractor nu herkent (2B):** `is_a` ("X is een Y", ook "ondersoort/soort/variant/vorm van Y"), `has_part` ("X bestaat uit A, B en C", opgeslagen als `deel part_of geheel`), `part_of` ("X is een onderdeel van Y", "X maakt deel uit van Y") `causes` ("X veroorzaakt Y", "X leidt tot Y"; precies één oorzaak, gevolgen mogen een lijst zijn) en `used_for` ("X wordt gebruikt voor/om …", "X is een middel/hulpmiddel/gereedschap om te …", "X dient voor/om …"). Het doel is vrije tekst: voorwerp + werkwoord ("spijkers slaan"), bijwoorden en voorzetselgroepen vallen weg ("om beter te zien" geeft `zien`). Niet: "gebruikt als" (rol), "gebruikt in/bij" (plek), "is/werd gebruikt" (voltooid/verleden), zinnen zonder lidwoord. "vorm" blijft een vaag woord als *doel*, maar telt als soort-woord: "regen is een vorm van neerslag" geeft `regen is_a neerslag`, "een cirkel is een vorm" geeft niets.

**Doorverwijspagina's (11.4):** `extraheer regen` zegt dat 'regen' een doorverwijspagina is en toont tot 5 commando's (`extraheer regen (neerslag)`). `extraheer regen (neerslag)` haalt de titel met kwalificatie op en geeft "regen" als zoekwoord aan de extractor (hoofdletter-terugval voor titels als "Vulkaan (Italië)"). Na een keuze uit het `wiki`-menu volgt het aanbod ook, alleen als de gekozen titel over hetzelfde woord gaat. Bugfix in `_extract_first_disambiguation_target`: een regel als "Regen (neerslag)" voor hetzelfde woord wordt als titel overgenomen en het woord zelf is nooit een alternatief (`wiki regen` gaf daardoor "geen bruikbare definitie").

**Eerlijk:** zinsontleding = ML-specialist (spaCy), alles wat bepaalt wat een feit is = symbolisch. NER is bewust uitgezet (onbetrouwbaar). Het model is licentie CC BY-SA 4.0 (vermelding in README).

**Technisch:** `spacy==3.8.16` en `nl_core_news_sm` 3.8.0 (via URL) staan vast gepind in `requirements.txt`, dus een herbouw van het image installeert ze mee; de Dockerfile hoefde niet te veranderen. Nieuw: `data/extractie_regels.json` (voorbehoud, vage woorden, doorverwijs-signalen). Topic `kennis_extractie` met Layer 7-label.

**Bekende beperkingen / open:**
- Meervoud → enkelvoud werkt alleen als het enkelvoud al als concept bestaat, anders blijft "wielen" staan (zichtbaar in de lijst).
- Bekende misser (veilig): "Honden zijn zoogdieren" (spaCy ziet "zijn" als bezittelijk voornaamwoord), zinnen met "soms/meestal".
- Echte Wikipedia-inleidingen leveren weinig `causes`/`part_of` op, omdat ze vol voorbehoud staan (kan/vaak). Dat is bedoeld: liever te weinig dan een fout voorstel.
- **Modelkeuze:** het kleinste model (`nl_core_news_sm`, 12 MB) is in 11.1 door Claude gekozen zonder het voor te leggen. Vergeleken met `md` (40 MB, mét woordvectoren, LAS 82,12 tegenover 80,45): `md` vindt een paar zinnen meer (bv. aardbeving) maar ontleedt zeldzame woorden (misoogsten, lavastromen) als werkwoord, waardoor 2 van de `causes`-tests falen. De regels zijn op `sm` afgestemd. Overstappen = `MODEL_NAAM` in `knowledge_extractor.py` + de modelregel in `requirements.txt` + image herbouwen + regels opnieuw afstemmen. `lg` (541 MB) is het niet waard. Woordvectoren gebruikt de extractor zelf niet, ze verbeteren alleen de ontleding binnen spaCy.
- Niet gedaan: README mist de licentieregel (model CC BY-SA 4.0). `help semantic` heeft sinds 18 oktober wel een blok voor de Wikipedia-commando's.
- `used_for` live bevestigd (18 oktober 2026): `extraheer stuur` → "'stuur' wordt gebruikt voor 'voertuig navigeren'" → `neem 1 over` → "waarvoor gebruik je een stuur" antwoordt "'stuur' gebruik je voor: voertuig navigeren".
- Niet live bevestigd: of MediaWiki's `pageprops` (`disambiguation`) bij elke doorverwijspagina meekomt. Zo niet, dan valt de herkenning terug op de tekst "kan verwijzen naar" (werkte bij regen, koffie, wiel).

---

### 🧩 Semantic Fase 12 — Semantic Similarity met embeddings (stap 1 en 2 klaar, 19 oktober 2026)

Nova zoekt woorden die qua betekenis dicht bij een concept liggen en stelt ze **voor**; Kevin beslist. Er wordt niets automatisch opgeslagen.

**Commando's:** twee manieren om een lijst te krijgen. Per woord: `zoek gelijkenissen voor fiets` (of `wat lijkt qua betekenis op fiets`). Over alle concepten: `gelijkenissen overlopen` (wachtrij, acht per keer) en `volgende gelijkenissen`. Daarna voor beide hetzelfde: `koppel 1` (opgeslagen als `related_to`), `koppel 1 3 4` (meerdere tegelijk, ook "1, 3 en 4"), `koppel 1 als soort|onderdeel|bevat|synoniem|verwant` (`is_a`, `part_of`, `has_part`, `synonym`, `related_to`; de richting is eerste woord naar tweede woord zoals de lijst het toont, `omgekeerd` erachter draait het om, bv. `koppel 7 als soort omgekeerd`), `negeer 1` / `negeer 2 5` (tombstone) en `negeer rest` (alles in de lijst dat nog niet behandeld is). `maak ongedaan` draait het LAATSTE koppel-/negeer-commando terug (alles wat dat commando opsloeg, eenmalig). Bewust NIET `wat lijkt op X` (dat is de bestaande `related_to`-vraag), niet `neem N over`/`bevestig N` (Fase 11.2 en 10.2), en geen `koppel rest`: ML-suggesties neem je zelf over, nooit in bulk.

**Eerlijk over ML versus symbolisch:** de vectoren komen van een voorgetraind taalmodel (sentence-transformers, extern, niet de kern van Nova), zelfde categorie als spaCy in Fase 11. Contract: tekst erin, cosine-score eruit. Alles wat beslist wat er met een score gebeurt (filteren, nummeren, opslaan, afwijzen) is symbolisch en staat in `similarity_proposals.py`. In het gesprek zegt Nova "Ik heb gezocht naar woorden die ..." (Kevin, 19 oktober 2026: het model is een onderdeel van Nova geworden); het eerlijke label zit in de data: elke opgeslagen relatie houdt `oorspronkelijke_bron: embedding`.

**Modelkeuze (nu wél gemeten, les uit 11.1):** `paraphrase-multilingual-MiniLM-L12-v2` (471 MB, 6,3 s voor alle vectoren) haalde 62,1% (949 van 1528 bevestigde relaties staan in de top-10 buren); het grotere `paraphrase-multilingual-mpnet-base-v2` (1,1 GB, 39,6 s) 63,0% (962 van 1528). Verschil 0,9 procentpunt, dus het kleine model blijft. Meting met `tools/meet_embeddings.py` (alleen lezen, eigen cache `data/embeddings_meting_*.npz`, mag weg). `sentence-transformers==6.1.0` staat vast gepind in `requirements.txt`; de Dockerfile hoefde niet te veranderen.

**Technisch:** `embedding_specialist.py` laadt het model pas bij eerste gebruik (Nova start dus niet trager), zet zichzelf uit met een `reden_uit` als het pakket of model ontbreekt, en bewaart de vectoren in `data/embeddings_cache.npz` (atomisch geschreven; alleen nieuwe of gewijzigde definities worden opnieuw berekend; `rejected` senses tellen niet mee). Het model staat in `data/models/`. **Let op:** die map bevat ook de Ollama-bestanden (`blobs`, `manifests`, ~7 GB) en `blaze_face_short_range.tflite`; daar niets uit verwijderen. Resultaten dragen `bron: embedding` en `model`, want cosine (-1 tot 1) is niet vergelijkbaar met PMI (0 tot 1): aparte drempel `MIN_SCORE = 0.45` bovenin `similarity_proposals.py`.

**Filter:** een woord komt niet in de lijst als er al een relatie met het zoekwoord bestaat (elk type, beide richtingen) of als het paar eerder is afgewezen. Een `negeer` slaat `related_to` met status `rejected` op; `_paar_status()` slaat dat paar daarna over, ook voor andere relatietypes.

**Live bevestigd (19 oktober 2026):** `zoek gelijkenissen voor fiets` → motor (0,57), step (0,49), brommer (0,47), bil en bilspier (beide 0,45, ruis); 11 buren hadden al een relatie. `koppel 1` gaf `fiets related_to motor` (confirmed, `oorspronkelijke_bron` embedding, confidence 1.0 na bevestiging); `negeer 4` gaf `fiets related_to bil` (rejected). Daarna waren motor en bil uit de lijst verdwenen ("12 hebben al een relatie, 1 had je eerder afgewezen"). Volledige suite 2426 groen, 1 overgeslagen.

**De wachtrij (stap 2b, 19 oktober 2026):** `gelijkenissen overlopen` vergelijkt alle concepten met elkaar (`find_all_pairs()` in de specialist) en toont de sterkste paren zonder relatie, score vanaf `OVERLOOP_MIN_SCORE = 0.55`. Eerste versie gaf ~2422 paren, bovenaan allemaal broertjes uit dezelfde groep (negen/tien, kies/snijtand, lederhuid/opperhuid): waar, maar de band stond al in de kennisbank als gedeelde `is_a`/`part_of`-ouder. Daarom twee filters: (1) paren met een **gedeelde ouder** (`is_a` of `part_of`, afgewezen relaties tellen niet) worden overgeslagen en geteld in de melding; (2) **elk woord hooguit één keer** per wachtrij, met zijn beste partner. Resultaat op Kevins data: 507 paren overgeslagen, 187 in de wachtrij. Van de eerste acht bleek een deel **hiërarchisch** (schouder/schouderblad, meubel/zitmeubel, bloedsomloop/slagader), vandaar de richtingsoptie `omgekeerd` en de zin die Nova na elke keuze toont. Bij de wachtrij kent Nova de richting van een paar niet; bij `zoek gelijkenissen voor X` is X altijd het eerste woord.

**Live bevestigd, wachtrij (19 oktober 2026):** `koppel 1 2 5 6` en `negeer 4` (derde/tweede, wenkbrauw/wimper, vader/zoon, geluid/trommelvlies verwant; horen/oorbel afgewezen); daarna `koppel 1 3 als bevat` (schouder bevat schouderblad, bloedsomloop bevat slagader), `koppel 2 als soort omgekeerd` ("zitmeubel is een soort meubel"), `koppel 4 5 6 8` (baarmoeder/zwanger, eerste/tweede, eileider/eisprong, kaak/kauwen verwant) en `negeer 7` (oorbel/trommelvlies). Volledige suite 2463 groen, 1 overgeslagen (2464 tests).

**Bekende beperkingen / open:**
- Het model geeft een score, **geen relatietype**: Kevin kiest het type zelf.
- De drempel 0,45 is een eerste gok op basis van één woord; rond 0,45 zit ruis. Eerst met meer woorden proberen, dan eventueel `MIN_SCORE` naar 0,47-0,5.
- Een relatie wordt maar aan één kant opgeslagen (fiets → motor). `get_relations()` kijkt alleen naar uitgaande relaties, dus `waarop lijkt motor` zei eerst "Ik weet niet waarop motor lijkt" (bestaand gedrag: van de 586 `related_to`-paren stonden er maar 278 ook omgekeerd). Opgelost in `chat.py`, `on_related_to()`: leest ook binnenkomende `related_to`-relaties (live bevestigd 19 oktober 2026: "motor lijkt op: fiets"; 8 tests in `test_chat_related_to.py`). Ook `explain_related_to()` / `related_to_chained()` in `core/semantic.py` lezen sinds 20 oktober 2026 beide richtingen (omgekeerde index `_related_to_index()`, keten mag achterstevoren, ook het "maar ik weet wel dat…"-alternatief; live bevestigd: "Ja, bilspier is gerelateerd aan fiets"; 9 tests in `test_related_to_beide_richtingen.py`).
- `maak ongedaan` (20 oktober 2026, live bevestigd): draait het laatste `koppel`/`negeer`-commando terug, één keer en alleen dat commando. De relatie wordt eerst afgewezen en dan fysiek verwijderd (`hard_delete_relation`), dus geen tombstone; staat het nummer nog in de lijst, dan is het weer vrij. Raakt niets aan dat niet van bron `embedding` is of intussen door Kevin is aangepast. Een koppeling van langer geleden verwijder je nog met het bestaande verwijderpad.
- De eerste zoekopdracht na een start duurt een paar seconden (model laden en vectoren rekenen, melding "Ik reken de betekenis-vectoren uit"); daarna uit de cache.
- **Stap 3 open (optioneel):** embeddings als aanvulling op de PMI van Layer 1 (`"bron": "embedding"` in de data, aparte drempel). Eerst een paar dagen met stap 2 werken en bekijken hoe vaak de voorstellen nuttig zijn. Bij hergebruik voor losse woorden (`layer1_word_embeddings_roadmap.md`): aparte afweging, want dit model is gekozen op concept-definities.
- Fase 12 raakt ook de embedder-kandidaten 6, 7 en 8 (dubbele concepten opsporen, concept herkennen in een los bericht) uit de sectie "Embedders vs. classifiers"; nog niet gebouwd. `find_similar()` van de specialist is daarvoor een bouwsteen.

---

🧩 Semantic Fase 13 — Graph Visualization (13.1 t/m 13.5 klaar, 24 oktober 2026)

De kennisgraaf (`concepts.json`) wordt zichtbaar als interactieve 3D-pagina. **Eerlijk over ML versus symbolisch:** alles is tekenen, tellen en zoeken; geen model, geen generatie. De eerdere vermelding "(Plotly) / ML" klopte niet.

- **Momentopname, niet live.** Nova stopt de HELE graaf als data in één HTML-bestand (`data/graphs/<woord>_3d.html`, ongeveer 1 MB). Uitbreiden bij een klik, zoeken en pad zoeken gebeuren in de browser. Nieuwe kennis zie je pas na opnieuw genereren.
- **Commando's** (stap 2K in `route()`, na 2J, vóór de intent-tabel): `toon graaf van fiets [diepte 2]` (ook "laat de graaf van X zien", "visualiseer X"), `toon de hele kennisgraaf` (ook "toon de hele graaf", "laat de volledige graaf zien", "toon alles in de graaf"), `hoe zijn fiets en auto verbonden` (ook "pad tussen X en Y") en `graaf statistieken`. Events `intent_graph_show`, `intent_graph_all`, `intent_graph_path`, `intent_graph_stats`; topics `graaf_toon`, `graaf_alles`, `graaf_pad`, `graaf_stats`. Antwoord via `layer4_response`. Eigen vroege stap omdat "hoe zijn X en Y verbonden" het woord " zijn " bevat, dat `semantic._detect_relation()` (stap 9) als is_a-uitspraak zou lezen. Het overzicht (`schrijf_html_3d(concepten, None)`) heet `data/graphs/alles_3d.html`.
- **Pagina (v2, 22 oktober 2026):** donker thema met linkerpaneel (zoeken, inspector met definitie en relaties, "Meest verbonden", pad tussen twee woorden in het rood, krachtschuifjes, relatietypes aan/uit) en rechterpaneel met groepen en aantallen (aan/uit per groep). Klik op een woord: alleen dat woord en zijn buren lichten op, de rest wordt gedimd; klik naast een woord om los te laten. Labels staan bij de hubs, het geselecteerde woord en het pad. Knop "Alles in beeld". **Groepskleuren:** `graph_data.gemeenschappen()` gebruikt Louvain uit NetworkX (seed vast, dus altijd dezelfde groepen; een grafenalgoritme, geen ML) en noemt elke groep naar het best verbonden woord erin; zonder NetworkX werkt de pagina zonder kleuren. Op de echte data: 16 groepen (lichaam, voertuig, voedingsmiddel, kleur, dag, jaar ...). Lichtere lijn = niet bevestigd, pijl = richting.
- **Ontdubbelen:** `has_part` en `part_of` zijn dezelfde waarheid (`deel part_of geheel`); `related_to`, `synonym` en `antonym` zijn symmetrisch. Zijn de statussen verschillend, dan wint de zwakste. `rejected` wordt genegeerd.
- **Veiligheid:** alle data staat als JSON met `<`, `>` en `&` geëscaped in de pagina, tekst komt in de browser alleen via `textContent` of `esc()`, bestandsnamen worden gezuiverd (geen pad, altijd `.html`, vaste map `data/graphs/`).
- **Offline:** geen enkele externe bron; de Pyvis-versie haalde bootstrap nog van een CDN, dat is eruit gehaald.
- **Meting (punt 50a), 21 oktober 2026:** 701 concepten, 723 betekenissen, 1745 opgeslagen relaties = **1337 unieke verbindingen**, gemiddeld 2,49 opgeslagen per concept; 14 losse concepten; 4 aaneengesloten stukken (het grootste 680 woorden); 1733 bevestigd, 12 niet bevestigd. Best verbonden: lichaam (84), jaar (34), skelet (32), dag (29), orgaan (29).
- **Bevindingen:** de 2 relaties met als type de TEKST `None` (bevalling en geboorte) zijn door Kevin met de hand hersteld in `concepts.json` (24 oktober 2026: 0 relaties zonder echt type); de types `property_of` (2) en `used_for` (10) bestaan in de data. De graaf tekende eerst per WOORD, waardoor `trap` (pedaal / trap in huis) en `licht` (fietslicht / oog) samenvielen in 1 bolletje; dat is opgelost in 13.5.
- **Libraries:** `pyvis==0.3.2`, `networkx==3.6.1`, `jsonpickle==4.1.4` in `requirements.txt` (versies gecontroleerd in de container op 22 oktober 2026; networkx is vast gepind omdat de groepsindeling van de 3D-pagina per versie kan verschillen). De 3D-bibliotheek staat vast in `modules/knowledge/vendor/`.
- **open_html (13.4, 22 oktober 2026):** als de laptop verbonden is, stuurt `graph_commands.py` de pagina als commando `open_html` via `client_bridge.stuur_commando_naar_laptop()` (payload `bestandsnaam` + `inhoud`, gzip + base64: de graaf van ruim 1 MB wordt ongeveer een derde, dus onder de standaardlimiet van 1 MB van WebSockets). `client_bridge.py` is NIET gewijzigd (het commandotype is vrij). Op de laptop (`nova_client.py`, `AppController._open_html`) gelden dezelfde veiligheidsregels als bij `open_url`: alleen een bestandsNAAM uit het bericht (gezuiverd door `veilige_html_naam`, altijd `.html`), vaste map `C:\Nova_AI\client\graphs` (`HTML_MAP`), uitgepakt maximaal 20 MB (`pak_html_uit`, tegen zip-bommen), moet met `<!DOCTYPE html` beginnen, atomisch schrijven, openen via `webbrowser`. Resultaat terug met `app="html"`. `connect(..., max_size=8 MB)` op de laptop als marge. Live bevestigd (22 oktober 2026). Eerlijke beperking: de inhoud van de pagina zelf wordt niet gecontroleerd (het is Nova's eigen pagina met JavaScript, geopend als lokaal bestand). Is de laptop niet verbonden, dan blijft het bij het bestand op de server en zegt Nova dat. Geldt voor `toon graaf van X`, het pad en `toon de hele kennisgraaf`.
- **13.5 Vertakking per betekenis (24 oktober 2026):** een woord met meerdere (niet afgewezen) betekenissen is in de 3D-pagina een stam met een tak per betekenis (bv. "trap 1" = pedaal, "trap 2" = trap in huis). Een relatie hangt aan de tak waar ze is opgeslagen; een relatie die alleen aan de andere kant staat, weet niet welke betekenis bedoeld is en blijft aan de stam. Doelwoorden blijven woorden. Een pad loopt nooit via de stam (anders lijken twee betekenissen ten onrechte verbonden). Op de data van 24 oktober 2026: 19 woorden met 42 takken (been, bos, fluit, hart, ketting, klok, licht, mes, morgen, oog, potje, python, rust, schaal, stuur, trap, vel, werk, zin). `graaf statistieken` noemt ze ook. De pad-pagina uit de chat blijft op woordniveau. De kleine lijsten "Meest verbonden" en "Groepen" zijn op verzoek van Kevin verborgen (`display:none`, terug te zetten). `networkx` staat vast op 3.6.1 in `requirements.txt` (de versie in de container).
- **Nog open:** niets meer binnen Fase 13. Vervolgidee: Volgende stappen 57.

---

---

## 📦 Archief: volledige rijen uit "Modules — Status overzicht" (verhuisd 6 november 2026)

> Letterlijke tekst van de tabelrijen in `nova_state.md` (sectie "✅ Modules — Status overzicht") die op 6 november 2026 zijn ingekort. In `nova_state.md` staan per module nog de beschrijving en de regels die gelden; hier staan de volledige bouwverhalen (bugjachten, datums, live-tests). De moduleroepnaam staat in de kop.

### module_loader.py

**Status:** ✅ Klaar

**Opmerkingen:** Auto-discovery via pkgutil, laadtijdmeting. **Bugfix (16 augustus 2026, zie nova_changelog.md #42):** `emergence_engine` ontbrak op de generieke dynamische-scan-uitsluitingslijst (naast `topic_suggestions`, die daar al wel op stond) — de scan riep daardoor stilzwijgend `init_module(event_bus, sem)` aan vóór de latere, correcte `layers=`-aanroep, wat een eerste, kapotte `EmergenceEngine`-instantie opleverde (`self.layers` = het `sem`-object i.p.v. een dict). Jarenlang onschadelijk gebleven (die instantie subscribete nergens op), tot een latere wijziging in `emergence_engine.py` een `event_bus.subscribe("*", ...)` in `__init__` toevoegde — toen crashte de kapotte instantie bij het eerste `topic_detected:`-event. `emergence_engine` nu toegevoegd aan de uitsluitingslijst, zelfde patroon als `topic_suggestions`. **Bugfix (20 augustus 2026, derde keer dezelfde valkuil, zie nova_changelog.md — Response Variant Learning):** `variant_feedback_logger` ontbrak eveneens op deze uitsluitingslijst — `init_module(event_bus, sentiment_classifier=None)`'s optionele parameter gaf GEEN `TypeError` bij de generieke `init_module(event_bus, sem)`-aanroep, dus `sem` werd stilzwijgend als `sentiment_classifier` doorgegeven aan een eerste, foute instantie die zich ook al abonneerde op `variant_gekozen`/`raw_user_message` — elke variant-keuze werd hierdoor dubbel gelogd. Live bevestigd (2 identieke regels per keuze in `variant_feedback.jsonl`) en gefixt, zelfde patroon als de twee eerdere gevallen.

### intent_router.py

**Status:** ✅ Klaar

**Opmerkingen:** Wikipedia, synoniemen, antoniemen, relaties, definitievragen gekoppeld. handle_confirmation() verwijderd als overbodig dood geraamte (30 juli 2026, zie changelog). Nieuw (23 juli 2026):`detect_self_architecture()` — herkent vragen over Nova's werking (geheugen/denken/leren/privacy/architectuur), bewust vóór `detect_identity_question` gecontroleerd, publiceert `intent_self_architecture` (zie self_architecture.py). Nieuw (25 juli 2026): `route()` omgebouwd van 13 losse `if`-blokken naar twee tabellen (`_build_intent_tabel_deel1()`/`_deel2()`, lijsten van `(topic_naam, detect_functie)`) — pure organisatie-refactor, geen enkele `detect_*()`-methode of het gedrag zelf gewijzigd. Nieuw (5 aug 2026): `detect_uitleg()` (math_uitleg.py-koppeling) + `_check_uitleg_vervolg_bewerking()`/`_on_uitleg_oplossen_answered()` (contextuele oplos-suggestie na "leg uit X", hergebruikt `pending_question` met eigen vraag_type `"uitleg_oplossen"`). Nieuw (8 aug 2026, Bug #32/#36): eigen pending-stap **-1F** voor `semantic.py`'s `pending_reactivation` (rejected-sense-heractivatie-vraag), vóór de generieke ja/nee-confirm-check. Bugfix #37 (8 aug 2026): de "andere betekenissen van X"-kernzin-matching zocht per ongeluk op `" van "`/`" voor "` mét voorloop-spatie tegen een al gestripte string — matchte daardoor nooit, viel altijd terug op een mogelijk verouderd `_laatste_definitie_woord`. Nieuw (16 aug 2026, punt 14): `detect_memory_query()` — natuurlijke-taal-toegang tot memory.py's Query API, los van de bestaande kale `detect_memory()`-commando's. Twee paden: met woord → `memory.search()` gefilterd op `event_type == "raw_user_message"`; zonder woord (algemeen) → hergebruikt `word_associations_learner.get_trending()`, zelfde bron als `detect_trending_query()`. Apart aangeroepen in `route()`, eigen `_emit_topic("memory_query", bron="detect")`. Zie nova_changelog.md #41 voor volledige details en testresultaten. Nieuw (11 oktober 2026): `detect_greeting()` met gesloten lijst `_GROETEN`, `detect_thanks()` (tabel-stap direct na greeting, blokkeert zinnen met niet/maar/geen/nooit/helaas/alleen), `detect_identity_question()` kent "hoe is het met jou/ermee".

### context_resolver.py

**Status:** ✅ Klaar (nieuw, 4 november 2026)

**Opmerkingen:** Punt 62d. `core/`-hulpbestand met pure functies, geen klasse, geen `init_module()`. Laat vervolgvragen voortbouwen op de LAATSTE kennisvraag. `herken_vraag(tekst)` herkent een kennisvraag in een vaste vorm (definitie, relatie, oorzaak, gevolg, synoniem) en geeft `(sjabloon, onderwerp, soort)`, bv. `("is {x} een dier", "een zebra", "np")`. `los_op(tekst, sjabloon, onderwerp, soort)` vult een vervolgzin aan: "en een kat?" na "wat is een hond" wordt "wat is een kat", na "is een zebra een dier" wordt het "is een kat een dier"; "is dat een dier" na "wat is een tijger" wordt "is een tijger een dier"; "wat is het gevolg ervan" na "wat is regen" wordt "wat zijn de gevolgen van regen". **100% symbolisch (reguliere expressies), geen ML, geen coreference-model.** Past een zin in geen vaste vorm, of is er geen onthouden vraag (of die is ouder dan 5 minuten), dan gebeurt er niets en blijft de zin zoals ze was. In `intent_router.py` stap 2E1 (`_verwerk_vervolgvraag()`, direct na `_verwerk_referentie`); bij een fout blijft de zin ongewijzigd; event `context_resolved`. De vraag wordt onthouden in `last_context.py` (nieuwe `set_vraag()`/`get_vraag()`, vervalt met dezelfde 300 seconden als het concept). **Bewust niet (v1):** meerdere eerder besproken onderwerpen onthouden ("En wat eten die?" kan op hond én kat slaan), bij twijfel vragen wat Kevin bedoelt, en kale verwijzingen zonder zelfstandig naamwoord ("die?", "wat is dat?"): die blijven bij de bestaande code in `intent_router.py`. **Ronde 2 en 3 (4 november 2026):** extra inleidingen voor een nieuw onderwerp ("hoe zit dat met", "wat dacht je van", "idem voor", "ok en"), een bijwoord erachter ("een nijlpaard ook?", "en boter dan?", "een mug wel?"), oorzaak/gevolg met een verwijswoord ("waardoor ontstaat dat", "wat gebeurt er daardoor", "hoe komt dat eigenlijk"), kale woorden ("gevolgen", "oorzaken", "ander woord", "synoniem") en negeren van vulwoorden aan het eind. Verwijswoorden gaan vóór de ellips (anders werd "en de effecten" gelezen als een onderwerp "effecten"). `is_verwijzing_zonder_onderwerp()`: een verwijzing zonder onthouden vraag krijgt in de router een eerlijk "Waar heb je het over?" in plaats van een Wikipedia-zoekopdracht (punt 74). "bij" is met lidwoord ("een bij") wel een onderwerp. **Bewust niet:** "en dan?" en "en wat dan" (dubbelzinnig), beschrijvende verwijzingen ("dat ding", "dat orgaan"; dat vraagt kennis, geen taalregel), "hoort die bij de zoogdieren" werkt sinds punt 70 wel (na een vraag over een woord met lidwoord, met een meervoud na "de"); "is dat fruit" zonder lidwoord (zou ook "is dat waar" aanpakken), "waardoor smelt dat" (blijft ongemoeid: een verwijzing, geen gebeurtenis; sinds punt 71 worden wel bijzinvragen met een echte gebeurtenis herkend). Getest: `test_context_resolver.py` (40), `test_context_resolver_ronde2.py` (54), `test_taalronde3.py` (49).

### language_normalizer.py

**Status:** ✅ Klaar (nieuw, 4 november 2026)

**Opmerkingen:** Punt 62a. `core/`-hulpbestand met pure functies (`normaliseer(tekst)` geeft `(nieuwe_tekst, regelnaam)` of `(tekst, None)`), geen klasse, geen `init_module()`. Maakt van omhulsels rond een kennisvraag de korte vorm die de bestaande detectoren al kennen: "kun je me vertellen wat een hond is" wordt "wat is een hond", "klopt het dat een kat een zoogdier is" wordt "is een kat een zoogdier", "waardoor ontstaat modder" wordt "wat veroorzaakt modder", "welk woord betekent hetzelfde als zus" wordt "wat is een synoniem van zus", "is een appel een soort fruit" wordt "is een appel een fruit". 31 vaste regels plus 1 die enkel geldt als er aanhalingstekens in de zin stonden. **Alleen kennisvragen** (definitie, relatie, oorzaak, gevolg, synoniem, antoniem); de hele zin moet door één regel gedekt worden, anders blijft ze ongewijzigd. Aanhef, vulwoorden en staartjes ("denk ik", "alsjeblieft") vallen weg; een lijst voorbehouden woorden voorkomt dat "je", "ik", "dit" enz. als begrip worden gelezen. **100% symbolisch (reguliere expressies), geen ML.** In `intent_router.py` stap 2E0, vóór `_verwerk_referentie`; bij een fout of geen regel blijft de zin ongewijzigd; event `language_normalized`. Bijzinvragen sinds punt 71 (4 november 2026) als VORM: "wat gebeurt er als …", "wat komt er van …", "wat zorgt ervoor dat …", "wat maakt dat …" en "waardoor …" worden doorgegeven als "wat zijn de gevolgen van X" of "wat veroorzaakt X" (getest in `test_bijzinvragen71.py`, 34). Vragen over Nova zelf blijven ongemoeid. Sinds punt 70 (4 november 2026) ook "hoort/behoort/valt X bij/tot/onder de <meervoud>" naar `is_a` (enkelvoud blijft ongemoeid, want dat kan `part_of` zijn); het meervoud zelf gaat in `chat.py` (`_enkelvoud`) naar enkelvoud, met de uitgebreide `_normalize_plural_if_noun` (landschappen, bomen, groenten, auto's). Getest: `test_meervoud70.py` (35). Bewust niet: vragen over context ("en een kat?", 62d), "waarom …"-vragen. Ook in `intent_router.py`: `_GEEN_RELATIE_ONDERWERP` kent nu vraagwoorden ("waarom", "hoe", "waar", "wanneer", "welk", "welke", "waardoor"), en `_SEMANTISCHE_VRAAG_PREFIXEN` kent zinsbeginnen als "klopt het dat " en "kun je zeggen wat ", zodat "klok" of "tijd" in een kennisvraag niet langer de huidige tijd oplevert. Getest: `test_language_normalizer.py` (112), `test_language_normalizer_ronde2.py` (48). **Ronde 3 (4 november 2026):** vijf regels erbij: `synoniem_hoe_noem` ("hoe noem je een jas anders"), `synoniem_hoe_heet` ("hoe heet een school ook wel"), `synoniem_ook_noemen`, `synoniem_andere_naam` ("wat is een andere naam voor tuin") en `definitie_kale_verwijzing` ("wat is dat precies" wordt "wat is dat", zodat "dat precies" niet naar Wikipedia gaat); getest in `test_taalronde3.py`.

### memory.py

**Status:** ✅ Klaar

**Opmerkingen:** v2.0 daemon-mode volledig gebouwd (Fase 1-5): portable pad, WAL-SQLite, write-buffering, Query API, achtergrond-onderhoud (archiveren/comprimeren/VACUUM elke 6u). Fase 5 (optimalisatie/polish, 23 juli 2026) ook afgerond: query caching op get_stats() (120 sec + force_refresh), self.recent begrensd op 500 (memory leak-fix), threading.Lock() rond alle self.conn-operaties en gedeelde lijsten (concurrent access), automatische backup elke 6u (laatste 7 bewaard), health_check()-methode. Nieuwe commando's in main.py: 'geheugen stats'/'geheugen stats vers' en 'geheugen gezondheid'. **Sinds 16 augustus 2026 (punt 14, zie nova_changelog.md #41):** `search()`/`query()`/`get_stats()` doorzoeken/tellen nu ook `interactions_old` (gearchiveerd, >90 dagen) via UNION ALL, nieuwe `include_archief`-parameter (default True) om dit optioneel uit te zetten. Zeer oude, gecomprimeerde `.jsonl.gz`-archieven (>1 jaar) blijven bewust buiten bereik van deze functies — apart, later werkpunt. Natuurlijke-taal-toegang tot deze Query API vanuit een gewoon gesprek: zie `detect_memory_query()` in intent_router.py hieronder.

### main.py

**Status:** ✅ Klaar, Bug#30 opgelost (8 augustus 2026), punt 31 opgelost (24 oktober 2026: `_StdoutBewaker` houdt prints van andere threads vast tot de typewriter-zin klaar is)

**Opmerkingen:** Hoofdlus (`input()`) + `achtergrond_loop()` (daemon-thread, 60 sec-ritme) + `on_chat_response()` (rechtstreekse EventBus-subscriber op `chat_response`, print onmiddellijk ongeacht welke thread publiceert). **Bug #30-fix#30-fix#30-fix#30-fix:** `print_nova_typewriter()` had geen bescherming tegen twee threads die tegelijk letter-voor-letter naar stdout schrijven (hoofdthread + achtergrondthread konden overlappen bij een lang antwoord) — opgelost met een module-brede `_typewriter_lock = threading.Lock()`, de hele typewriter-print zit nu in een `with _typewriter_lock:`-blok. `wachten_op_input` blijft apart bestaan (beschermt enkel het opnieuw tekenen van de "Jij: "-prompt NA het printen, niet het printen zelf). Live bevestigd via `tests/test_main_typewriter_lock.py`. Zie "Bekende bugs"-tabel (bug nu verwijderd, zie changelog) en de testsectie verderop.

### semantic.py

**Status:** ✅ VOLLEDIG KLAAR

**Opmerkingen:** Alle 7 fases klaar. Reasoning Layer actief (chaining, inference, contradiction detection). Auto-extract is_a. Wikipedia fallback geïntegreerd. Nieuw:`teach_example` event → eigen voorbeeldzinnen toevoegen via `example <woord> <zin>`. **Nieuw (12 juli 2026):** `part_of_chained`/`explain_part_of` (analoog aan is_a_chained/explain_is_a, keten-redenering voor part_of-relaties) en `get_all_subtypes` (omgekeerde is_a-lookup: alle concepten die direct/via keten naar een categorie verwijzen) — beide gebouwd, getest en werkend. Zie sectie "Reasoning Engine — Fase 7.1b/7.5" verderop. **Nieuw (6 augustus 2026):** Trust state (`status`: confirmed/unverified/rejected op elke sense en relatie) + volledig verwijderpad (`reject_sense`/`reject_relation`/`reject_concept` als tombstone, `hard_delete_*` als guarded fysieke verwijdering) + reasoning-laag (`get_relations`, `get_best_definition`, `detect_sense`, en daarmee automatisch ook `is_a_chained`/`part_of_chained`/`causes_chained`/`find_contradictions`) negeert overal `status == "rejected"`. Zie nieuwe sectie "Verwijderpad, Trust State & Contradiction Checker" verderop voor het volledige overzicht. **Bug #32-fix#32-fix#32-fix#32-fix (8 augustus 2026):** `add_sense()`'s dedup-check blokkeert nu een match op een `rejected` sense i.p.v. die stilzwijgend te heractiveren — geeft een `{"blocked": "rejected", ...}`-signaal terug. `upgrade_unknown_sense()` kreeg een `source`-parameter (was hardcoded `"user"`). `SemanticConceptsModule` kreeg een nieuwe `pending_reactivation`-state + `handle_reactivation_confirm()` voor de expliciete ja/nee-vraag aan Kevin bij een `source="user"`-herhaling. Zie `nova_changelog.md` bug #36 voor het volledige verslag, inclusief een apart gevonden en gefixte vervolgbug in `wikipedia_teacher.py`. **Reasoning Engine Ideeën, alle 6 afgerond (8 augustus 2026):** `get_all_parts()` (spiegel van get_all_subtypes, idee #1), `related_to_chained()`/`explain_related_to()` met eigen `MAX_DEPTH_RELATED=4` en BFS voor kortste-pad (idee #2), `_geen_bewijs_met_alternatief()` toegepast op explain_is_a/explain_part_of/explain_related_to (idee #5), `find_contradictions()` uitgebreid met part_of-cirkeldetectie (idee #3), `compare_concepts()` (idee #6), `get_all_parts_with_property()` als multi-hop-combinatie (idee #4). Zie nieuwe sectie "Reasoning Engine Ideeën — alle 6 afgerond" verderop voor het volledige overzicht, en `nova_changelog.md` voor het complete bouwverslag incl. 3 gevonden en gefixte routing-bugs. **Fase 8 Causal Reasoning (11 oktober 2026):** `get_all_effects()`/`get_all_causes()` (BFS, kortste pad, `MAX_DEPTH_CAUSAL = 4`), `explain_causes()` herbouwd op `get_all_effects()` met "waarschijnlijk" bij ketens en "waarom niet"-alternatief, `RelationParser` kent " leidt tot ", en `RelationFlowEngine` zegt de relatietypes nu in het Nederlands (`_REL_TEKSTEN`). Zie sectie "Reasoning Engine — Fase 8".

### last_context.py

**Status:** ✅ Klaar, getest en live bevestigd (22 augustus 2026)

**Opmerkingen:** Taal & Redeneerlimieten, idee 1+2 (`taal_en_redeneerlimieten_roadmap.md`) — kortlevend "waar ging het net over?"-geheugen: laatst besproken concept + antwoordtype + laatst aangeboden opties-lijst. Bewust GEEN uitbreiding van `pending_question.py` (andere levenscyclus: doorlopend gespreksgeheugen i.p.v. vraag-verwacht-antwoord). Vangnet-verval na 300 sec, veiligheidsklep (een nieuw, expliciet concept overschrijft altijd, ongeacht de klok), `ververs_timestamp()` verlengt geldigheid zonder de inhoud te wijzigen. Bereikbaar via `event_bus.modules.get("last_context")`. Handmatig geladen in `module_loader.py`, zelfde reden als `pending_question.py`. `intent_router.py` raadpleegt/vult dit via nieuwe stappen 2E/-1G in `route()` (`_verwerk_referentie()`/`verwerk_referentie_antwoord()`) en via `_emit_topic()`'s nieuwe optionele `concept`-argument, incl. de 7 tabel-gedreven detect-functies uit `_build_intent_tabel_deel2()` (vaste regel: altijd de eerst genoemde term). 80 nieuwe tests (`test_last_context.py` + `test_referentie_resolutie.py`), zie `nova_changelog.md` voor het volledige bouwverslag. **Uitbreiding punt 62d (4 november 2026):** `set_vraag(sjabloon, onderwerp, soort)` en `get_vraag()` onthouden de vorm van de laatste kennisvraag voor `core/context_resolver.py`; `clear()` wist ze ook; leeg sjabloon of onderwerp wordt genegeerd. De bestaande methodes zijn niet gewijzigd.

### datum_terugblik.py

**Status:** ✅ Klaar, getest en gekoppeld; wacht op de eerste echte melding (nieuw, 1 november 2026)

**Opmerkingen:** Punt 8 (`modules/knowledge/`). Proactief "op deze datum, X geleden, hadden we het over ...". 100% symbolisch: woordstammen van Kevins eigen berichten (hergebruikt de helpers van `case_herinnering.py`), per woord hoe vaak de stam op ALLE dagen voorkomt (zeldzaam woord telt zwaarder: score = som van ln(1/dagfrequentie), woorden op meer dan 20% van de dagen tellen niet mee), vergeleken rond dezelfde datum 1/3/6/12/24 maanden geleden (venster ±3 dagen) met de laatste 7 dagen. Drempels: `MIN_SCORE` 4.0 (`EEN_WOORD_MIN_SCORE` 4.5 bij één woord), minstens 2 aparte dagen toen (`MIN_DAGEN_TOEN`). Code-achtige berichten (`lijkt_op_code`) en `NEGEER_WOORDEN` (ook woorden waarmee Kevin Nova aanspreekt) tellen niet. Spamregels: max 1 per dag, alleen 09:00-21:00, per woordstam 30 dagen rust (`HERHALING_DAGEN`), en eerst `can_interrupt()`. **Spreekt via Layer 7**: `emergence_engine.py` heeft een insight-type `datum_terugblik` (`LAYER4_DREMPELS` 4.0, feedback-adaptieve drempel, 1 insight per ronde); `module_loader.py` geeft de module mee in `emergence_layers`; zonder emergence draait ze een eigen thread. Eigen `shutdown()`. Modus via env-var `DATUM_TERUGBLIK_MODUS`: `aan` / `droog` (print enkel "zou zeggen") / `uit`. Debug-commando's `datum terugblik` en `datum terugblik forceer`, help-sectie "DATUM-TERUGBLIK" in `help debug`. Data gaat terug tot ~maart 2026: 12 en 24 maanden blijven stil tot 2027. **Open:** de eerste echte melding is nog niet gezien (op 1 november 2026 haalde niets de drempel: 3 maanden geleden score 2,9). Aanrader: `DATUM_TERUGBLIK_MODUS=droog` tot er een terechte treffer is. 65 tests (`test_datum_terugblik.py` 45, `test_debug_datum_terugblik.py` 5, `test_emergence_datum_terugblik.py` 15).

### case_herinnering.py

**Status:** ✅ Klaar en live bevestigd (nieuw, 25 oktober 2026)

**Opmerkingen:** Taal & Redeneerlimieten, idee 3 (`modules/knowledge/`). Case-based reasoning: Nova zoekt zelf een vergelijkbare eerdere vraag van Kevin in Layer 0 en gebruikt die als referentiepunt. 100% symbolisch: inhoudswoorden (vraag- en stopwoorden eruit, ontkenningen blijven staan, simplemma + eigen meervoudsregel), vergelijkbaar bij minstens 2 gedeelde woorden en 60% overlap, 1-woordvragen enkel exact gelijk. Zoekt in `interactions`, `interactions_old` en de gzip-archieven. Automatisch na een kennisvraag (luistert zelf mee op de kennis-intents): de oude vraag moet minstens 1 uur oud zijn, per onderwerp hoogstens 1 keer per dag, niet onder een aanname (hypothese.py). Toont aantal, laatste keer, en of Nova's antwoord gelijk bleef of veranderde. Herkent stelling versus vraag ("Je zei eerder al iets vergelijkbaars"). Op vraag: "heb ik dit al eens gevraagd", "wanneer vroeg ik dat laatst". Aan/uit: "stop met terugblikken" / "blik weer terug" (bewaard in `data/case_herinnering.json`, samen met wanneer een onderwerp laatst getoond is). `intent_router.py`: `route()`-wrapper loopt nu over beide beurt-modules, nieuwe stap 2E3 en `detect_case_herinnering()`. 48 tests in `test_case_herinnering.py`.

### interruption_tracker.py

**Status:** ✅ Klaar en getest (22 juli 2026; uitgebreid met Fase 6 tijdsvenster-verfijning, 18 augustus 2026)

**Opmerkingen:** Activity-Aware Interaction: houdt per activiteit een confidence-score bij (hoe vaak mocht Nova storen tijdens deze activiteit). API: `record_feedback()`/`get_confidence()`/`get_pattern()`/`has_enough_data()`, elk met een NIEUW optioneel `tijd_sinds_start`-argument (Fase 6). Zonder dit argument blijft alles exact het oude, activiteit-brede gedrag — met dit argument wordt per activiteit ook apart geteld binnen twee tijdsvensters (`"vroeg"` = eerste `VENSTER_GRENS_MINUTEN` (20) minuten sinds activiteit-start, `"laat"` = daarna), zodat Nova kan leren dat storen bv. vroeg in "coderen" meestal niet oké is maar later wel. `has_enough_data()` checkt de drempel (`MIN_OBSERVATIES`, 5) per venster apart — een activiteit kan in totaal genoeg observaties hebben terwijl één venster daarbinnen nog te dun is. Backward-compatible: oude, reeds opgeslagen data zonder `"vensters"`-sleutel wordt bij de eerste nieuwe `record_feedback()`-aanroep alsnog aangemaakt, geen crash. `response_engine.beslis_interruption_gedrag()` en `session_watcher.py`'s aanroep ervan geven dit tijdsvenster nu door (zie changelog voor volledige keten). Getest met 11 nieuwe pytest-tests (`tests/test_interruption_tracker_fase6.py`) — backward-compat, venstergrens exact op 20 min, per-venster `has_enough_data()`, persistentie. Live bevestigd (18 augustus 2026): `interruption test coderen ja 5 10` en `interruption gedrag coderen 30` gedragen zich zoals verwacht. Slaat direct op bij elke `record_feedback()`-aanroep (geen write-buffer, feedback komt van nature weinig voor) in `data/interruption_patterns.json`. Handmatig geladen in `module_loader.py`, zelfde reden als pending_question.py. Zie sectie "Activity-Aware Interaction" verderop.

### twijfel_labeler.py

**Status:** ✅ Klaar, getest en live bevestigd (nieuw, 2 oktober 2026)

**Opmerkingen:** Fase B van het labelen van twijfelgevallen (signaal- en sentiment-classifier). Pure hulpfuncties, geen klasse, geen `init_module()`: `volgende_ongelabelde()` (vaakst gelogde unieke zin eerst; een eenmaal gelabelde zin komt nooit terug in de wachtrij), `zet_label()` (`label_kevin` op alle identieke regels, atomisch wegschrijven via tijdelijk bestand + `os.replace()`, kapotte regels blijven bewaard), `status()`, `toegestane_labels()` (uit de handgeschreven trainingsdata, vangt typfouten op). `BRONNEN`-dictionary bevat per soort de paden, het labelveld, het gokveld en de module die de hertraining-check doet. Bewust in `core/`: wordt NIET geladen door `module_loader.py` (de dynamische scan kijkt niet in `core/`, en er is ook geen handmatige laadstap nodig — het is geen module, enkel een hulpbestand). Enige gebruiker: `debug_commands.py`'s `label`-commando's, via een late import. `_root()` is een aparte functie zodat tests de project-root naar `tmp_path` kunnen omleiden. 28 tests in `test_twijfel_labeler.py`. Zie nova_changelog.md (Fase B).

### calendar.py

**Status:** ✅ Klaar (nieuw, 16 september 2026; uitgebreid met datumrekenen, 17 september 2026; feestdag-koppeling, 18 september 2026)

**Opmerkingen:** Dag/datum/maand/jaar/week + algemeen overzicht ("wat is het vandaag"). Zelfde patroon als time.py: gebruikt `zone.now_local()` indien beschikbaar, antwoordt via `layer4_response`. Eigen vaste `DAGNAMEN`/`MAANDNAMEN`-vertaaltabellen i.p.v. `locale.setlocale()`/`strftime("%A"/"%B")` — voorkomt een omgevingsafhankelijke bug (Nederlandse locale niet gegarandeerd geïnstalleerd in de Docker-container). Gerichte vragen (dag/datum/maand/jaar/week) geven elk een kort, specifiek antwoord; enkel de algemene vraag geeft het volledige overzicht in één zin. `detect_calendar()` in `intent_router.py` toegevoegd aan `_build_intent_tabel_deel1()`, vóór `time`. **Bekende, bewust geaccepteerde beperking:** "dag \<naam\>" (bv. "dag Nova") wordt door de losse-woordherkenning opgepikt als kalendervraag i.p.v. door `detect_greeting()` als groet — die laatste deed al enkel een exacte-zin-match (`if text in greetings`) en herkende "dag \<naam\>" dus al nooit, ook vóór deze wijziging. Bewust niet gefixt, Kevin gebruikt deze groetvorm niet. **Uitbreiding datumrekenen (17 september 2026, date_calendar_roadmap.md Onderdeel 1):** `dagen_tot()`/`dag_van_de_week()`/`datum_plus()` + eigen `_parse_datum()`-herkenning voor "morgen"/"overmorgen"/"vandaag", weekdagnamen (eerstvolgende gelegenheid, nooit vandaag zelf — zelfde regel als weather.py), "over N dagen/weken", cijfernotatie (`15/08`, `15-08-2027`) en dag+maandnaam (`15 augustus`, met automatische jaarsprong naar volgend jaar als die datum dit jaar al voorbij is; "vandaag zelf" telt niet als voorbij). Bewust GEEN hergebruik van `weather.py`'s bestaande weekdag-/dag-offset-logica (op uitdrukkelijk verzoek, geen wijziging aan weather.py) — hierdoor bestaan de 7 weekdagnamen nu op meerdere, ongekoppelde plekken in Nova (`weather.py`'s `WEEKDAGEN`-dict + zijn `weekdag_namen`-lijst in `dag_label()`, en hier `DAGNAMEN`); bekende, bewust geaccepteerde duplicatie. **Koppeling met holidays.py (18 september 2026, Onderdeel 2 afgerond):** `_parse_datum()` heeft nu een 6e patroon dat feestdagnamen ("kerst", "pasen", ...) herkent via een lazy import van `holidays.py` — optioneel (geeft `None` terug als `holidays.py` ontbreekt, nooit een crash) en circulair-import-veilig (beide modules importeren elkaars namen enkel binnen functies, nooit bovenaan het bestand). **Bug gevonden en gefixt tijdens deze koppeling:** de bestaande weekdag-detectie (patroon 2) deed een kale substring-check (`if naam in t`), waardoor "maandag" ten onrechte matchte binnen "pinkstermaandag"/"paasmaandag" (feestdagnamen die toevallig "maandag" bevatten) — "hoeveel dagen tot pinkstermaandag" gaf dan de eerstvolgende gewone maandag i.p.v. de feestdag. Gefixt met een woordgrens (`\b`) in de regex; vastgelegd als regressietest in `test_calendar_holidays_koppeling.py`.

### holidays.py

**Status:** ✅ Klaar (nieuw, 18 september 2026)

**Opmerkingen:** Feestdagen (date_calendar_roadmap.md, Onderdeel 2): vaste feestdagen (Nieuwjaar, Dag v/d Arbeid, Feestdag Vlaamse Gemeenschap, Nationale feestdag België, O.-L.-Vrouw Hemelvaart, Halloween, Allerheiligen, Wapenstilstand, Sinterklaas, Kerstmis — 10 stuks, simpele opzoektabel) + bewegende feestdagen afhankelijk van Pasen (Carnaval, Pasen, Paasmaandag, Hemelvaart, Pinksteren, Pinkstermaandag — 6 stuks, vaste dag-offset t.o.v. Pasen). Pasen zelf berekend via het "computus"-algoritme (Meeus/Jones/Butcher, Gregoriaanse kalender) — exact en wiskundig deterministisch, geen schatting; geverifieerd tegen officieel bevestigde paasdatums 1900-2030. Scope bewust beperkt tot de Belgische/Vlaamse feestdagenkalender. `FEESTDAG_ALIASSEN` vertaalt alledaagse benamingen ("kerst" → "Kerstmis", "nieuwjaarsdag" → "Nieuwjaar", "sint" → "Sinterklaas") naar de officiële naam. Beantwoordt "wanneer is X" (met automatische jaarsprong als die feestdag dit jaar al voorbij is), "is het vandaag een feestdag", "wat is de volgende feestdag" (zoekt door naar het volgende jaar rond de jaarwisseling). Importeert `DAGNAMEN`/`MAANDNAMEN` uit `calendar.py` (lazy, binnen functies) i.p.v. ze te dupliceren. Zelfde patroon als calendar.py/time.py: optionele `zone`-koppeling, antwoordt via `layer4_response`. `detect_holiday()` in `intent_router.py` toegevoegd aan `_build_intent_tabel_deel1()`, vóór `calendar` (volgorde-veilig voor toekomstige uitbreidingen, al bleek "wanneer is kerst" ook zonder die volgorde niet te botsen met calendar.py's losse-woordherkenning). **Bug gevonden en gefixt tijdens bouw:** "wanneer is kerst" werd aanvankelijk niet herkend (ontbrekende alias, "Kerstmis" is de officiële naam) — opgelost met `FEESTDAG_ALIASSEN`. **Bug gevonden en gefixt tijdens bouw:** "wanneer is de volgende feestdag" botste met de gewone `wanneer_is`-detectie — opgelost door `volgende_feestdag` als specifiekere zin eerst te controleren in `detect_holiday()`.

### vakanties.py

**Status:** ✅ Klaar (nieuw, 18 september 2026)

**Opmerkingen:** Vlaamse schoolvakanties (date_calendar_roadmap.md, Onderdeel 3): herfst-, kerst-, krokus-, paas- en zomervakantie. **Belangrijke correctie op de oorspronkelijke roadmap-aanname:** die stelde dat schoolvakantiedata GEEN berekening zouden zijn maar een jaarlijkse politieke/administratieve beslissing die een handmatige tabel zou vereisen — bij navraag met bronverwijzing bleek dit gedeeltelijk onjuist. Alle 5 vakanties volgen in werkelijkheid een vaste, officieel vastgelegde regel (Besluit van de Vlaamse Regering betreffende de vakantieregeling), en zijn dus WEL 100% symbolisch berekenbaar, voor onbeperkt veel jaren vooruit, zonder tabel-onderhoud. Elke regel geverifieerd tegen de officiële bron (vlaanderen.be/schoolvakanties) voor de schooljaren 2023-2024 t/m 2029-2030: herfstvakantie (7/7), kerstvakantie (6/6), krokusvakantie (5/5), paasvakantie (7/7, alle 3 officiële gevallen gedekt — zie hieronder), zomervakantie (triviaal, altijd 1 juli-31 augustus). Paasvakantie-regel heeft 3 gevallen (pas ontdekt na een eerste, foutieve eigen aanname die getest en verworpen werd): Pasen in maart → vakantie start de maandag na Pasen; Pasen na 15 april → vakantie start de 2e maandag vóór Pasen en loopt door tot en met Paasmaandag zelf (15 dagen i.p.v. de gebruikelijke 14, want Pasen valt dan zelf in de vakantie); anders → eerste maandag van april. Scope bewust beperkt tot de Vlaamse gemeenschap (Kevins uitdrukkelijke keuze) — niet Franstalig/Duitstalig België, die een eigen kalender hanteren. Berekening PER KALENDERJAAR (niet per schooljaar, op uitdrukkelijk verzoek) — krokus/paas van kalenderjaar X gebruiken Pasen VAN dat jaar X zelf, zelfde stijl als holidays.py's `bewegende_feestdagen(jaar)`. `VAKANTIE_ALIASSEN` vertaalt alledaagse benamingen ("grote vakantie" → "Zomervakantie", "carnavalsvakantie"/"voorjaarsvakantie" → "Krokusvakantie", ...). Beantwoordt "wanneer is X" (met automatische jaarsprong), "zijn we nu in vakantie" (kijkt ook in het vorige kalenderjaar, voor de kerstvakantie die doorloopt in januari), "wat is de volgende vakantie", "hoeveel dagen tot de vakantie" — de laatste twee springen bewust ALTIJD door naar de eerstvolgende vakantie die nog moet beginnen, ook als je op dat moment al middenin een andere vakantie zit (bevestigd met Kevin; geen "je zit er al in"-afhandeling, dat is de aparte "zijn we nu in vakantie"-vraag). Hergebruikt holidays.py's `bereken_pasen()` (lazy import, circulair-import-veilig, zelfde patroon als calendar.py↔holidays.py). `detect_vakantie()` in `intent_router.py` toegevoegd vóór `holiday` (een "wanneer is"-zin met het woord "vakantie" moet hier stoppen, anders zou "wanneer is de paasvakantie" nooit bij holidays.py's `wanneer_is` terechtkomen — maar zou ook nooit correct beantwoord worden, want holidays.py kent geen vakantie-periodes, enkel eendaagse feestdagen). Publiceert via `layer4_response`, geen Layer 4 Response Engine-koppeling (zelfde categorie als weather.py/time.py/math.py — puur feitelijk, geen semantic/word_associations/pattern_matcher-databron om mee te combineren).

### on_this_day.py

**Status:** ✅ Klaar (nieuw, 18 september 2026)

**Opmerkingen:** Historische datums via Wikipedia's "On This Day" REST API (date_calendar_roadmap.md, Onderdeel 4): "wat is er gebeurd op X", "wie is er geboren op X", "wie is er overleden op X". Puur een externe bron raadplegen en tonen, geen eigen redenering over relevantie — zelfde patroon als `wikipedia_teacher.py` (`urllib.request`, dezelfde User-Agent, timeout=5). **Taalkeuze, herzien tijdens live-testen:** aanvankelijk de Nederlandse feed (puur symbolisch, geen vertaling nodig — zelfde afweging als altijd), maar drie onafhankelijke live-tests op battleserver (18, 25 december, 11 september) bevestigden dat die feed STRUCTUREEL LEEG is, zelfs voor de best-gedocumenteerde dagen die er zijn; de Engelse feed gaf voor 25 december 70 events/229 geboortes/133 sterfgevallen. Overgeschakeld naar de Engelse feed — de getoonde tekst is dus in het Engels, eerlijk zo vermeld, geen vertaling. **Vastgelegd voor later, expliciet als apart, bewust project:** een lokaal draaiend vertaalmodel overwegen (bv. Argos Translate of een klein Marian/NLLB-model via `transformers`) om Engelse tekst naar het Nederlands te vertalen — Kevin merkte terecht op dat dit niet `on_this_day.py`-specifiek hoeft te zijn, ook `wikipedia_teacher.py` (Engelse Wikipedia als fallback wanneer een Nederlands artikel ontbreekt) en toekomstige Engelstalige bronnen zouden ervan kunnen profiteren. Concreet ontwerp (gedeelde module vs. per-module, welke bibliotheek, waar in de bestandsstructuur) bewust nog NIET vastgelegd — dat wordt uitgewerkt op het moment dat dit daadwerkelijk gebouwd wordt, niet nu al vooruit bedacht. Hergebruikt `calendar.py`'s bestaande `_parse_datum()` (lazy import) voor datumherkenning — en profiteert daardoor automatisch van de bestaande feestdag-koppeling ("wat is er gebeurd op kerst" werkt zonder extra code). Toont tot 3 feiten per antwoord (`MAX_FEITEN_PER_ANTWOORD`). Scope bewust beperkt tot datum→namen (niet "wanneer is Einstein geboren", dat zou een heel ander soort opzoeking vereisen — apart werkpunt). `detect_on_this_day()` in `intent_router.py`, vóór `vakantie`; sluit expliciet "wanneer is X geboren" uit (vereist "wie"/"wat", niet "wanneer") om niet te botsen met de bewust niet-gebouwde naam→datum-richting. **Bug gevonden en gefixt tijdens live-testen:** de echte Wikipedia-API geeft voor een lege categorie een lege DICT (`{}`) terug, niet een lege lijst (`[]`) — `entries[:3]` op een dict gaf een `TypeError: unhashable type: 'slice'`; gefixt met een expliciete `isinstance(entries, list)`-check. **Bug gevonden en gefixt tijdens live-testen (eigen fout, bij het toepassen van de taalwissel):** een eerdere versie bevatte PER ONGELUK twee `ON_THIS_DAY_API`-toewijzingen in het bestand (Python gebruikt dan stilzwijgend de laatste) — de module bleef daardoor de Nederlandse URL bevragen ondanks de bedoelde wijziging naar Engels; gefixt tot exact 1 toewijzing, met een nieuwe test die dit exacte patroon (>1 toewijzing aan dezelfde module-constante) bewaakt via AST-parsing. Zie bug #35 en #36 in de "Bekende bugs"-tabel voor twee losstaande, tijdens dit testen ontdekte problemen (9/11-datum vs. wiskunde-notatie-botsing, en een crash in `wikipedia_teacher.py` bij kapotte invoer) die geen onderdeel van `on_this_day.py` zelf zijn.  **Nieuw (26 september 2026), Onderdeel 5:** antwoorden zijn nu een genummerde lijst; "meer" toont de volgende 3 (doorlopende nummering), een nummer toont een korte Wikipedia-samenvatting (uit het `pages`-veld van de respons, geen extra aanroep), en "ja" opent de volledige pagina op de laptop via `client_bridge.py` → `nova_client.py`'s nieuwe `open_url`-commando (https/wikipedia.org-whitelist). Eigen state `self._vervolg` + `verwerk_vervolg()`, gecheckt in `intent_router.py`'s `route()` als stap -1C2. Zie nova_changelog.md.

### response_pipeline.py

**Status:** ✅ Klaar

**Opmerkingen:** **Alleen greeting + fallback gaan door personality/tone pipeline — rest nog niet.** Nieuw (8 juli 2026): `on_fallback()` roept nu ook `_auto_learn_from_sentence()` aan — filtert zelfstandige naamwoorden uit de fallback-zin (via `detect_pos`) en slaat onbekende woorden automatisch op als `unknown`-concept via `semantic.auto_learn()`. **Filter herzien (5 oktober 2026):** gedeelde stopwoordenlijst (`core/nl_stopwoorden.py`) + `AUTO_LEARN_EXTRA_STOPWOORDEN`, tokeniseren op enkel letters, simplemma-woordenboekcontrole tegen typfouten, en vervoegde vormen op -e tegenhouden (nieuwe/grote/werkte). Zie Volgende stappen punt 30(a). Nieuw (28 juli 2026): `PersonalityEngine` wordt hier aangemaakt maar stond nergens in `event_bus.modules` — één regel `event_bus.register_module("personality", self.personality)` toegevoegd, nodig voor `conversation_engine.py`'s `probeer_mood_observatie()`. `on_fallback()` probeert nu eerst `conversation_engine.probeer_mood_observatie()`, dan `probeer_activiteit_observatie()`, voor het op de kale sjabloon-fallback terugvalt. **Nieuw (20 augustus 2026):** de kale sjabloon-fallback (`_sjablonen_fallback`, 5 varianten) gebruikt nu `variant_kiezer.kies_variant()` i.p.v. rechtstreeks `random.choice()` — sjabloon_naam `fallback_algemeen`, zie sectie "Response Variant Learning".

### conversation_engine.py

**Status:** ✅ Klaar (Fase 1, 28 juli 2026)

**Opmerkingen:** Contextuele fallback-conversatie i.p.v. kale "ik snap dat niet"-zin. Geen event-subscriber (zou een tweede, dubbel antwoord naast response_pipeline.py's on_fallback() opleveren) — publieke methodes die door on_fallback() rechtstreeks aangeroepen worden, elk`None` teruggevend als er niets bruikbaars is. `probeer_mood_observatie()` (Layer 6, via `event_bus.modules.get("personality")`): energiek/rustig/overprikkeld o.b.v. current_energy/overstimulation_level-drempels. `probeer_activiteit_observatie()` (Layer 5, via `context_manager`): activiteit + duur. Beide delen één tijdvenster (`HERHALING_DREMPEL_MINUTEN`, 10) i.p.v. een hard "nooit 2x na elkaar"-slot — anders viel Nova tijdens een lange sessie na 1 observatie voorgoed stil. State (`laatste_praatvorm`/`laatste_observatie_tijdstip`) meteen weggeschreven naar `data/conversation_state.json`, blijft dus ook over een `/reboot` heen bestaan. Bewust NIET gebouwd: topic-/kennisdichtheid-terugkoppeling (Layer 7 doet dit al zelf, zie emergence_engine.py) en een "bodemzin" voor meningsvragen (vereist een nog te bouwen patroonherkenner, geen huidige prioriteit). Live getest: activiteit-observatie bevestigd incl. tijdvenster en reboot-persistentie; alle 3 mood-observatie-takken (energiek/rustig/overprikkeld) bevestigd (1 augustus 2026 — overprikkeld-tak vereiste eerst een sync-bugfix, zie `nova_changelog.md` #28). **Nieuw (20 augustus 2026):** alle `random.choice()`-aanroepen (activiteit-opening/-afsluiting, 3× mood-opening + mood-afsluiting) vervangen door `variant_kiezer.kies_variant()` — elk met een eigen sjabloon_naam (de 3 mood-openingen bewust NOOIT onderling vergeleken, want nooit in dezelfde situatie gekozen). Activiteit-opening gebruikt `uitsluiten_indices` om de `{duur}`-variant te vermijden zonder de variant-lijst zelf te verkleinen. Zie sectie "Response Variant Learning".

### temporal_semantics.py

**Status:** ✅ Klaar en live bevestigd (nieuw, 11 oktober 2026)

**Opmerkingen:** Semantic Fase 9.1: ontstaansjaar per woord. Leren: "X bestaat (al) sinds 1991" / "X ontstond in 1991" / "X is ontstaan in 1991". Vragen: "wanneer ontstond X" / "wanneer is X ontstaan" / "sinds wanneer bestaat X" / "hoe lang bestaat X al". Jaar staat als optioneel veld `ontstaan` op de eerste niet-afgewezen sense (`SenseEngine.set_ontstaan()`/`get_ontstaan()`, geen aparte opslag, dus tombstone/trust-state/audit blijven werken; geen sense aanwezig → `unknown`-sense). Overschrijven mag; het oude jaar blijft in het audit-log en Nova meldt het. `detect_temporal()` is vroege route()-stap 2G (na 2F, vóór de intent-tabel, anders pakken holiday/calendar/stap 9 deze zinnen). Onderwerp max. 3 woorden en geen stopwoord (`_GEEN_RELATIE_ONDERWERP`); jaar 1 t/m huidig jaar. Antwoordt via `layer4_response`. Events `intent_temporal_leer`/`intent_temporal_query`, topic `ontstaan`. 100% symbolisch. **Fase 9.2 (11 oktober 2026, ook live bevestigd):** periodes per woord in `sense["periodes"]` (`{"van","tot","label","bron","status"}`, `tot: None` = tot nu). Leren: "X was van 1991 tot 2005 (een) niche", "X was tussen 1991 en 2005 niche", "X is van 2010 tot nu dominant", "X is sinds 2010 dominant". Vragen: "wat was X in 2003", "tijdlijn van X" (lijst via `chat_response`, net als concept_overview). Wissen: "wis (of verwijder) de periodes van X" — bewust NIET "vergeet", dat is het bestaande geheugencommando (`intent_router.py` regel ~202). Label: vrije tekst, max. 3 woorden. Overlap met een bestaande periode wordt GEWEIGERD (Nova toont de bestaande en noemt het wis-commando); een open periode sluit je af door dezelfde periode met eindjaar te herhalen; een periode vóór het ontstaansjaar wordt geweigerd. API: `SenseEngine.add_periode()/get_periodes()/get_periode_in()/clear_periodes()` + doorverwijzingen in `SemanticConceptsModule`; audit-events `periode_added`/`periode_closed`/`periodes_cleared`. `detect_temporal_periode()` wordt vanuit `detect_temporal()` (route-stap 2G) eerst geprobeerd. Events `intent_temporal_periode_leer`/`_periode_query`/`_tijdlijn`/`_periodes_wis`, topic `tijdlijn`. **Fase 9.3 (11 oktober 2026, live bevestigd):** omgekeerde vragen over alle woorden met een ontstaansjaar: "wat bestond er (al) in 1960" (alles tot en met dat jaar), "wat ontstond er in 1991", "wat ontstond er tussen 1950 en 1960", "wat ontstond er voor 1900", "wat ontstond er na 1990". Antwoord als lijst via `chat_response`, gesorteerd op jaar, max. 20 regels (daarna "… en nog N meer"). Altijd "voor zover ik weet"; bij een leeg resultaat zegt Nova hoeveel woorden ze een jaartal kent (een leeg antwoord betekent dus niet dat er niets bestond). API: `SenseEngine.get_all_ontstaan()` (+ doorverwijzing in `SemanticConceptsModule`), `detect_temporal_omgekeerd()` (aangeroepen vanuit `detect_temporal()`), event `intent_temporal_omgekeerd`, hergebruikt topic `tijdlijn`. **Bewust niet gebouwd:** "wat was dominant in 2003" (omgekeerd van periodes): lijkt te veel op "wat was python in 2003" en zou botsen.

### knowledge_extractor.py

**Status:** ✅ Klaar en live bevestigd (nieuw, 17 oktober 2026)

**Opmerkingen:** Semantic Fase 11.1. Zoekt `is_a` ("X is een Y", ook "soort"/lijsten) en `has_part` ("X bestaat uit A, B en C") in Nederlandse tekst. **Eerlijk over ML:** spaCy `nl_core_news_sm` 3.8.0 (extern ML-model, NER uitgezet) ontleedt enkel de zinsbouw; alle beslissingen zijn symbolisch (regels + `data/extractie_regels.json`). Filters: voorbehoud alleen in de hoofdzin (niet/geen/meestal/doorgaans… maar niet in een "die/dat"-bijzin), alleen tegenwoordige tijd, onderwerp moet het opgezochte woord bevatten, vage woorden (voorbeeld, soort, deel…), doel ≠ onderwerp, geen voorzetsel tussen kern en tweede doel (dat gaf `water is_a zuurstofatoom`), haakjes weg, doorverwijspagina's overgeslagen. "de/het" telt alleen in de eerste zin en alleen als het onderwerp het opgezochte woord is, anders enkel "een". Defensief: ontbrekend spaCy/model/regelbestand = module staat uit en geeft `[]`. Sinds 2B ook `part_of` en `causes`, "ondersoort/vorm van" en samengestelde onderwerpen. Slaat NIETS op. Sinds 18 oktober ook `used_for`. Getest: `test_knowledge_extractor.py`, 73 tests.

### fallback_reflectie.py

**Status:** ✅ Klaar (nieuw, 21 september 2026)

**Opmerkingen:** Patroon-gebaseerde zin-reflectie bij fallback (ELIZA-achtig: decompositie + reassemblage + voornaamwoord-omkering, 100% symbolisch, geen LLM). Derde probeer-stap in `on_fallback()`'s keten, NA `conversation_engine.py`'s mood/activiteit-observatie en VOOR de kale sjabloon-fallback — zelfde "geef tekst terug of `None`"-patroon, geen eigen event-subscriber. Twee gelaagde vangnetten: decompositie (vaste zinsvormen als "ik ben *"/"ik voel me *"/"ik heb *"/"ik wil *"/"ik denk dat *", eerst geprobeerd, specifieker) en keyword-reflectie (losse trefwoorden als "moe"/"druk"/"blij"/"boos", breder vangnet erna). Patronen zitten volledig in `data/fallback_reflectie_patronen.json` (data, geen code) — nieuwe patronen/keywords toevoegen vereist geen wijziging aan dit bestand. Defensief laden: ontbrekend/corrupt bestand of één ongeldig patroon (bv. kapotte regex) crasht nooit, valt terug op lege patronenlijsten (dan geeft `reflecteer()` altijd `None` terug, `on_fallback()` valt gewoon door). Reassemblage-varianten lopen via `variant_kiezer.kies_variant()`, eigen `sjabloon_naam` per patroon/keyword-groep (bv. `reflectie_ben`, `reflectie_kw_druk`), dus meteen meegenomen in Response Variant Learning. Auto-discovery via `modules/chat/` — geen `module_loader.py`-wijziging nodig. **Bug gevonden en gefixt tijdens bouwen:** `sjabloon.format(**{"1": ...})` gaf `IndexError` — `{1}` is een POSITIONEEL argument, geen keyword; gefixt naar `sjabloon.format("", opgevangen_omgekeerd)`. Getest: 23 pytest-tests (`test_fallback_reflectie.py`) — laden (geldig/ontbrekend/corrupt/deels-ongeldig bestand), beide reflectielagen + hun voorrangsregel (decompositie altijd vóór keyword), voornaamwoord-omkering, randgevallen (lege/`None`/witruimte-input), integratie met `variant_feedback_logger` (aanwezig/afwezig/kapot). Volledige suite (842 tests) groen. Live bevestigd: "ik ben moe vandaag" → "Sinds wanneer ben je moe vandaag?"; "ik voel me nogal gestrest" → "Wat maakt dat je je nogal gestrest voelt?"; "pff, wat een dag, veel te druk geweest" (geen decompositie-match) → keyword-vangnet "Klinkt behoorlijk druk allemaal — wat speelt er?". **Bewust nog niet aangepakt:** decompositie plakt letterlijk op de opgevangen tekst zonder vervoeging/infinitief-correctie (bv. "ik wil stoppen" → "Wat houdt je tegen om stoppen?" i.p.v. "te stoppen") — eerlijke grens van de aanpak, geen bug; apart te bespreken als taalkundige verfijning, geen huidige prioriteit.

### topic_suggestions.py

**Status:** ✅ Klaar (nieuw, 13 augustus 2026)

**Opmerkingen:** Punt 7 — topic_events_roadmap.md Fase 5, laatste gat in de topic-events-keten. Periodieke achtergrondcheck (`TOPIC_SUGGESTIONS_CHECK_INTERVAL_MINUTEN = 10` in `main.py`) die per gewhitelist topic (`TOPIC_WHITELIST`, voorlopig enkel `{"chess"}`) `pattern_matcher.is_pattern_active("topic_detected:<naam>")` + `context_manager.can_interrupt()` checkt, en bij een match ongevraagd een sjabloonzin publiceert naar `layer4_response` (bv. "Het is 19u — wil je een potje schaken?"). Eigen, kleine `_topic_naam_labels`-tabel (bewust NIET emergence_engine.py's tabel hergebruikt, die bevat ook topics als "weer"/"rekenen" waarvoor dit sjabloon nooit past). Bewust NIET gekoppeld aan `activity_started:coderen` — ander soort event (afgeleid uit venster, geen expliciete uitspraak), zou raar klinken als trigger. Eigen spam-preventie via `data/topic_suggestion_state.json` (per topic het laatst voorgestelde uur/dag). Afwijkende `init_module(event_bus, pattern_matcher, context_manager)`-signature, handmatig geladen in `module_loader.py` (net als `context_manager`/`emergence_engine`) — vereiste ook een expliciete uitsluiting op bestandsnaam in de generieke dynamische scan, zie changelog voor waarom. Debug-commando's `topic suggesties` (niet-destructieve status via nieuwe `status_nu()`) en `topic suggesties forceer` (echte `check_suggesties()`-aanroep). Live getest: correcte opstart, debug-commando's tonen eerlijke status (patroon nog niet actief, te weinig observaties op dit uur — geen bug). Volledige eind-tot-eind-melding nog niet live gezien, vereist meer natuurlijk opgebouwde data (zie changelog).

### debug_commands.py

**Status:** ✅ Klaar (nieuw, 24 juli 2026; uitgebreid 26 juli 2026, 6 augustus 2026, 13 augustus 2026)

**Opmerkingen:** Bundelt alle tijdelijke debug-/testcommando's die voorheen los in`main.py`'s invoerlus stonden (~320 regels, zie changelog). Afwijkende `init_module(event_bus, loader)`-signature (krijgt de loader zelf mee i.p.v. `sem`), handmatig geladen in `module_loader.py` net als `pending_question`/`interruption_tracker`/`response_engine`. `main.py` checkt enkel nog `debug_module.is_debug_command(user_input)` en publiceert bij match het `debug_command`-event. Documentatie via nieuw topic `help debug` (`modules/help/topics/debug.py`). Ondertussen 19 commando's: de oorspronkelijke 14 (24 juli 2026), plus `preferences debug` (26 juli 2026), `associaties`/`associaties <woord>` (26 juli 2026, Layer 1 — nodig geworden om de ruis-bug uit `chat_response`-events op te sporen, zie changelog), `contradicties` (6 augustus 2026, punt 2 — forceert de contradiction_checker-check meteen, toont alles inclusief al-gemelde conflicten zonder de spam-preventie-state te wijzigen), `bridge <woord1> en/met <woord2>` (9 augustus 2026, Layer 1 — toont find_bridge()'s brugwoorden tussen twee woorden, zie changelog; syntax later aangepast van `<woord1> <woord2>` naar verplicht `en`/`met` ertussen, zie changelog voor de "en als 2e woord"-bugfix), en `topic suggesties`/`topic suggesties forceer` (13 augustus 2026, punt 7 — respectievelijk niet-destructieve status en een echte geforceerde check van topic_suggestions.py), en `emergence topic <naam>`/`emergence topic <naam> forceer` (16 augustus 2026, punt 15 — zelfde niet-destructief/echt-forceren-onderscheid, nu voor `_check_topic_sterkte()`). Live getest (24 juli 2026): boot OK, `help debug`, `emergence`, `geheugen gezondheid` werken correct. **Nieuw (2 oktober 2026, Fase B):** `label status`, `label signaal [<label>|skip]`, `label sentiment [<label>|skip]` — toont de vaakst gelogde ongelabelde twijfelzin, zet `label_kevin` op alle identieke regels tegelijk, toont meteen de volgende, en checkt na elk label de hertraining-drempel. De logica zit in het nieuwe hulpbestand `core/twijfel_labeler.py` (pure functies, geen `init_module()`, bewust in `core/` zodat de dynamische scan het nooit oppikt; atomisch wegschrijven, kapotte regels blijven bewaard). Een eenmaal gelabelde zin komt nooit terug in de wachtrij, ook niet als hij nadien opnieuw gelogd wordt. **Nieuw (2 november 2026, roadmap punt 11):** `audit` (zie `modules/debug/audit_zoeken.py`): `audit <woord>`, `audit laatste [n]`, `audit afgewezen [dagen]`, `audit bron <naam> [status]`, `audit event <tekst> [dagen]`. De methode `_audit()` is enkel de bediening (late import, zoals `_label`). **Nieuw (2 november 2026, roadmap punt 13):** `hint test <zin>` toont de classifier-uitslag, de gekende sleutelwoorden, de hint uit `concepts.json` en wat de router nu zou doen (direct / vragen / hint / loggen). Puur informatief, late import van `core/concept_hint.py`.

### chess_engine.py

**Status:** ✅ Klaar, incl. zet-evaluatie AANGESLOTEN op layer4_response (29 juli 2026)

**Opmerkingen:** Stockfish (UCI), persistente partijstand (chess_game.json), lazy engine-start, netjes afgesloten bij exit. Natuurlijke taal voor zetten + rokade ("rokeer kort"/"rokeer lang") + promotie ("pion naar e8 dame", standaard dame). Bordweergave met schaaksymbolen (wit/magenta) + zetnummer + materiaaltelling + schaak-melding (beide kanten). Instelbare moeilijkheidsgraad (0-20) + denktijd, beide persistent (chess_settings.json), plus adaptieve auto-aanpassing o.b.v. win/verlies-streak (3 op rij → niveau/denktijd ±). Win/verlies statistieken incl. eindreden (schaakmat/patstand/...) (chess_stats.json). Auto-shutdown Stockfish na 30 min inactiviteit.**Nieuw (29 juli 2026): zet-evaluatie**, 100% symbolisch via Stockfish' eigen centipawn-score (GEEN ML/LLM) — vergelijkt de evaluatie voor/na elke speler-zet via een aparte, VASTE `EVAL_ANALYSE_TIJD` (bewust losgekoppeld van `think_time`, die automatisch meebeweegt met de win/verlies-streak en dus niets zegt over hoe lang een evaluatie zou moeten duren). 6 categorieën (uitstekend/sterk/neutraal/twijfelachtig/blunder/mat_dreigt), elk opgebouwd uit opening+midden+afsluiting-sjablonen (zelfde variatiepatroon nu ook toegepast op de bestaande schaak-/zet-/winst-/verlies-/gelijkspel-meldingen, via nieuwe gedeelde helper `_bouw_zin()`). Bij twijfelachtig/blunder toont Nova ook Stockfish' eigen beste-zet-suggestie in leesbare vorm (`uci_to_leesbaar()`, nu met optioneel `bord`-argument + automatische "slaat op"-detectie voor slagzetten); bij mat_dreigt wordt i.p.v. de "had moeten"-suggestie een aparte "redding nu"-suggestie getoond (aparte, derde Stockfish-analyse op de stelling na Nova's tegenzet), samengevoegd tot één natuurlijk bericht. Bewust GEEN uitleg WAAROM een zet beter is — enkel dát en welke, zie ook de bijgewerkte `layer4_response`-sectie verderop. Nieuwe intent `chess_evaluation_query` ("waarom was dat een blunder?") herhaalt de laatst opgeslagen evaluatie (`self.laatste_zet_evaluatie`) zonder opnieuw te berekenen. Live getest, incl. de "vraag achteraf"-flow.

### intent_classifier.py

**Status:** ✅ Klaar en volledig getest (28-29 juli 2026, alle 6 fases + 10e categorie)

**Opmerkingen:** ML-fallback (scikit-learn: TF-IDF + Logistic Regression) in`intent_router.py`'s `route()`, enkel geprobeerd als GEEN bestaande `detect_*()` matcht. 13 categorieën (sinds 18 oktober 2026, incl. `memory_query`, `thanks` en `rain`; ook `chess_evaluation`, toegevoegd 29 juli 2026 naast Kevin's nieuwe `intent_chess_evaluation_query`), `data/training_data.json` (187+ voorbeelden). Drempels: ≥0.70 direct uitvoeren, 0.30-0.70 `pending_question`-vraag ("Bedoel je dat je X?"), <0.30 loggen naar `unmatched_intents.jsonl`. Fase 4: correctiemechanisme ("nee ik bedoelde X", bedoel-/komma-patroon) → `gecorrigeerde_voorbeelden.jsonl`; onbekend correctiewoord (classifier <0.40) → `onbekende_correcties.jsonl`, nooit blind gegokt. Fase 5: periodieke hertraining elke 4u via `main.py`'s `achtergrond_loop()` (`INTENT_CLASSIFIER_RETRAIN_INTERVAL_MINUTEN`), combineert 3 bronnen (training_data.json + gecorrigeerde_voorbeelden.jsonl + Layer 0) enkel TIJDELIJK in het geheugen — `training_data.json` blijft altijd Kevin's schone basisset. Fase 6: leert ook uit Layer 0 (`memory.py`), via `_emit_topic(naam, bron="detect"/"classifier")` — enkel `bron="detect"`-matches worden vertrouwd (nooit classifier-eigen gokken, zelfbevestigend-leren-risico). Koppeling bericht↔topic is VOLGORDE-gebaseerd (niet tijd-gebaseerd, na praktijktest waarbij de achtergrondthread/GIL de hoofdthread >2 sec vertraagde) — enkel een bericht waarvan het allereerstvolgende event precies zijn eigen topic-event is, wordt gekoppeld; 2+ berichten na elkaar zonder tussenliggend topic-event worden allemaal verworpen. `_topic_al_ge_emit`-vlag (29 juli 2026): laat een `detect_*()`-methode met interne sub-takken (zoals `detect_chess()`'s evaluatie-vraag) zelf een SPECIFIEKER topic emitten dan de generieke naam uit de intent-tabel, zodat Layer 0 het juiste label leert i.p.v. het te grove "chess" — ontdekt via een live-test waarbij een evaluatie-vraag foutief als "chess" in `layer0_gebruikt.jsonl` belandde. Twee aparte Nederlandse label-mappings (`_CLASSIFIER_LABEL_NL_VRAAG`/`_BEVESTIGING`, 29 juli 2026) i.p.v. één gedeelde — Nederlandse werkwoordsvervoeging verschilt tussen "Bedoel je dat je X?" en "Oké, dus je wil X.", een gedeelde mapping gaf een kromme zin bij chess_evaluation ("Bedoel je dat je weten..."). Debug-commando's: `intent debug`/`intent test <zin>`/`intent retrain`. Live end-to-end bevestigd inclusief Layer 0-koppeling (`data/layer0_gebruikt.jsonl`) en de nieuwe 10e categorie. Sinds 18 oktober 2026 (bug #50): gevonden Layer 0-voorbeelden worden PERMANENT bewaard in `data/layer0_opgenomen.jsonl` en bij elke hertraining worden ALLE bewaarde voorbeelden opnieuw ingelezen (dubbele zinnen eruit gefilterd). `data/layer0_gebruikt.jsonl` blijft een puur inzage-logbestand dat Nova zelf nooit leest. Sinds 30-31 juli 2026: `_voer_classifier_intent_uit()` gebruikt `_CLASSIFIER_ACTIE_REGISTER` (label → echte actie) i.p.v. enkel een hardcoded chess-tak, zie changelog voor volledige details. Sinds 18 oktober 2026 ook `thanks` (12e categorie, `_actie_thanks_classifier`, die `_stuur_bedankt_antwoord()` deelt met `detect_thanks()`). Zie intent_classifier_roadmap.md.

### client_bridge.py

**Status:** ✅ Klaar (nieuw, 13 sept 2026), **server→laptop-uitbreiding sinds 19 sept 2026**

**Opmerkingen:** `modules/network/`. WebSocket-server (`websockets`-package), luistert op `0.0.0.0:8765`, ontvangt activity/focus/presence-data van `nova_client.py` op Kevins laptop. Bevat ook de drie `Remote*Detector`-klassen (zie activity/focus/presence_detector.py hierboven). Handmatig geladen in `module_loader.py` (net als `context_manager`/`emergence_engine`), uitgesloten van de dynamische scan. **Sinds 19 sept 2026 ook server→laptop:** `is_laptop_verbonden()` + `stuur_commando_naar_laptop()` (blokkerend, wacht op `command_result` via `command_id`-koppeling) — bewaart nu ook de actieve websocket + event-loop zelf, niet enkel de laatst-ontvangen data. Ondersteunt zowel `open_app` als `close_app` (`nova_client.py`-kant, zie `AppController` hieronder) zonder zelf enige wijziging nodig te hebben — puur generieke commando-doorgifte. **Sinds 24 oktober 2026 met authenticatie (punt 32):** het eerste bericht van elke nieuwe verbinding moet `{"type": "auth", "token": "..."}` zijn en binnen `AUTH_TIMEOUT_SECONDEN` (5) komen; het token (`NOVA_CLIENT_TOKEN` in de `.env`) wordt met `hmac.compare_digest` vergeleken. Zonder geldig token sluit de server met code 1008, en pas NA een geldig token wordt de verbinding als de actieve laptop geregistreerd. Staat er geen token in de `.env`, dan weigert de server alles (fail closed). Zie changelog "Windows-companion-client, Fase 1" en "...Deel A" voor het volledige verhaal. **Sinds 1 november 2026:** `get_laatste_activity()` en `get_laatste_focus()` hebben een optionele parameter `max_leeftijd` (standaard 180 s, dus voor Layer 5 verandert er niets); `ntfy_meldingen.py` vraagt er 45 s mee.

### ntfy_meldingen.py

**Status:** ✅ Klaar en live bevestigd (nieuw, 1 november 2026)

**Opmerkingen:** `modules/network/`. Punt 55, stap 2a. Stuurt proactieve berichten (alles op `chat_response` dat NIET uit de hoofdthread komt) ook naar de gsm via ntfy (`NTFY_URL` en `NTFY_TOPIC` in `.env`), tenzij Kevin actief op de laptop is: laptop verbonden, niet vergrendeld, focus `actief`, data hoogstens 45 s oud. Bij twijfel of fout gaat het naar de gsm. De terminal verandert niet, de gsm komt erbovenop. Automatisch geladen door de dynamische scan (abonneert zichzelf, `main.py` onveranderd). **Opstartmelding** "Nova is opgestart om HH:MM": altijd naar de gsm, tot 10 pogingen met 30 s ertussen (uit te zetten met `NTFY_OPSTARTMELDING=uit`). Maximaal 20 berichten per uur, versturen in een eigen thread (time-out 5 s), kanaalnaam nooit in het log. Optionele zelftest via `NTFY_ZELFTEST_NA_SECONDEN`. Puur symbolisch (een webaanvraag). **Stap 2b (1 november 2026, live bevestigd 2 november 2026: de ochtendsamenvatting kwam om 06:03 op de gsm):** nieuwe methode `gsm_vangt_op()` (True als de module aanstaat en Kevin niet actief op de laptop is; bij twijfel of fout False). `main.py` gebruikt die in `_layer5_gsm_laat_spreken_toe()`: zegt Layer 5 nee, maar zou de gsm het bericht krijgen, dan mag het toch. Voor de ochtendsamenvatting en alle weermeldingen van `rain.py` (regen, onweer, gladheid, harde wind); 's nachts zwijgt `rain.py` zelf (23:00 tot 07:00). De zelftest (`NTFY_ZELFTEST_NA_SECONDEN`) is een tijdelijk testhulpmiddel; de opstartmelding heeft haar taak overgenomen. Zie changelog "Punt 55, stap 2a" en "Punt 55, stap 2b".

### self_uiterlijk.py

**Status:** ✅ Klaar en live getest (nieuw, 16 oktober 2026)

**Opmerkingen:** Derde zelfkennis-laag, naast `self_query.py` (wie) en `self_architecture.py` (hoe ze werkt): HOE Nova ERUITZIET. Antwoord = één opening + één midden + één slot uit `data/uiterlijk.json` (5×5×5 = 125 combinaties per deel), gekozen via `kies_variant()` (Response Variant Learning leert mee, sjabloon_naam `uiterlijk_<deel>_<rij>`). Delen nu: algemeen, haar, ogen, wenkbrauwen, neus, mond, gezicht, huid, oren. **Data-gedreven:** een nieuw deel toevoegen = een blok in de JSON (`namen` + `zinsdelen`), geen Python; het bestand wordt herlezen zodra het wijzigt (mtime-cache, kapotte JSON houdt de vorige versie). `herken_vraag()` vraagt een vraagvorm (`hoe ziet je X eruit`, `welke kleur hebben je X`, …) PLUS een bekend deel, want "haar" is ook een voornaamwoord. **Geen verboden-lijst in de code:** een deel dat niet in de JSON staat, krijgt een neutrale afwijzing ("Daar heb ik niets over te vertellen"); wat erin komt, bepaalt Kevin. Routing: `detect_uiterlijk()` in de intent-tabel deel 1 vóór `identity` (de tabel emit `topic_detected:uiterlijk` zelf), event `intent_uiterlijk {"deel": ...}`, `chat.py`'s `on_uiterlijk_question()` via `layer4_response`. Label "hoe ik eruitzie" in `emergence_engine.py`. De beschrijving is geschreven naar de avatar `nova_hoofd.glb`: bij een ander model de JSON aanpassen. 27 tests in `test_self_uiterlijk.py`. Zie nova_changelog.md.

### microlearning.py

**Status:** ✅ Klaar (17-18 juli 2026)

**Opmerkingen:** Layer 6 Fase 6 (Adaptive Learning) — was tot dan volledig leeg. Luistert op nieuw event`raw_user_message`, gebruikt een klein getraind ML-classificatiemodel (marge-gebaseerde zekerheidscheck) om signalen te herkennen, past traits.json langzaam en binnen harde grenzen aan, publiceert `trait_shifted` voor live-koppeling met `personality_engine.py`, bevat ook de automatische hertraining-trigger. Staat in `identity/`, niet `modules/` — handmatig toegevoegd aan `module_loader.py`. Zie volledige Fase 6-sectie hieronder Layer 6. **Herzien (2 oktober 2026, zie nova_changelog.md):** twijfel (marge < 0.10) zonder bevestiging door de woordenlijst geeft GEEN signaal meer (voorheen telde bv. elke schaakzet als "kilte"); de woordenlijst-regel "bericht van max. 3 tekens = kilte" is geschrapt; twijfelgevallen worden enkel nog trainingsdata als Kevin ze labelde (veld `label_kevin`); de hertraining-trigger telt nieuwe gelabelde unieke zinnen (`HERTRAINING_DREMPEL = 10`). **Fase B (2 oktober 2026):** nieuwe twijfelgevallen krijgen automatisch `label_auto` (+ `label_bron: "woordenlijst_strikt"`) als precies één categorie uit de nieuwe `STRIKTE_TREFWOORDEN` ondubbelzinnig matcht (hele woorden, ontkenning blokkeert, bewust zonder "top"/"leuk"/"cool"/"wow"/"hoe werkt"); `label_kevin` wint altijd, ook "skip". Labelen via debug-commando `label signaal`.

---

## 📦 Archief: volledige tekst van ingekorte punten uit "Volgende stappen" (verhuisd 6 november 2026)

> Letterlijke oorspronkelijke tekst van de punten in `nova_state.md` (sectie "🚀 Volgende stappen") die op 6 november 2026 zijn ingekort omdat een deel ervan afgerond of afgesloten was. In `nova_state.md` staat nu per punt alleen wat nog open is, plus een korte vermelding van wat klaar is.

### Punt 5 — oorspronkelijke tekst

5. 🏠🟢 **Layer 5 — 3-4 nooit-gebouwde stukken uit memory_layer5_roadmap.md** — bij de fase-controle (29 juli 2026) gevonden als enige overgebleven gaten in een verder volledig afgeronde Layer 5 (alle 5 fases zelf zijn af en zelfs uitgebreider dan gepland). Heroverwogen (15 augustus 2026): bewust NIET als drie losse, gelijkwaardige taken behandelen — zie per stuk hieronder. **`device_mode` hieronder is inhoudelijk hetzelfde patroon als de intussen afgeronde Windows-companion-client (13 sept 2026, zie changelog)** — zou dus vermoedelijk ook via `nova_client.py` (Bluetooth/wifi/batterij zijn immers ook Windows-gebonden) moeten lopen, niet via battleserver zelf.
    ├── `device_mode` — Bluetooth/headphones-detectie, WiFi-netwerk, batterijniveau, PRIVATE/publieke modus. Geen enkel spoor in de huidige code. **Hoort inhoudelijk bij de toekomstvisie "PRIVATE/PUBLIC-gedragsswitch + dual voice" (zie toekomstvisie-sectie) — pas zinvol te bouwen samen met die switch, niet als losstaande sensor zonder aanroeper.** Puur symbolisch haalbaar (OS-API's uitlezen, geen ML), vergelijkbaar met `activity_detector.py`/`focus_detector.py`, maar bewust NIET vooruitbouwen zonder de bijbehorende switch-logica.
    ├── ✅ `screen_focus` — AFGEROND (14 september 2026, zie nova_changelog.md). Rauwe venstertitel wordt nu doorgegeven in Layer 5's context (`ctx["screen_focus"]`), live bevestigd via de Windows-companion-client. Koppeling naar Layer 7 (`emergence_engine.py`, nieuw insight-type `scherm_focus`) AFGEROND en live bevestigd (15 september 2026, zie nova_changelog.md).
    └── ✅ `get_relevant_topics()` — AFGEROND (14 september 2026, zie nova_changelog.md). Nieuwe methode op `ContextManager`, vaste lookup-tabel `ACTIVITEIT_NAAR_TOPICS`, live bevestigd. Koppeling naar `topic_suggestions.py` (tweede, activiteit-gebaseerde trigger naast de bestaande tijd-trigger) AFGEROND en live bevestigd (15 september 2026, zie nova_changelog.md).
    `device_mode` blijft als enige van de drie nog volledig open staan, wacht op de toekomstvisie-switch.

### Punt 6 — oorspronkelijke tekst

6. 🔴 **Intent Classifier — Layer 1 als extra signaal, GETEST EN BEWUST NIET GEBOUWD (18 augustus 2026).** Geïmplementeerd als losstaand testscript (buiten de echte codebase) en 20x gemeten met een stratified 80/20 train/test-split op de echte `training_data.json` (214 voorbeelden, 11 categorieën) + `word_associations.json` (222 woorden, 742 associaties). Resultaat: kaal TF-IDF haalde 76,3% accuracy; TF-IDF + Layer 1 (simpele top-5-ankerwoorden per categorie) haalde 69,4% (−6,9%); een tweede, strengere versie met onderscheidingsscore i.p.v. kale frequentie haalde zelfs 67,2% (−9,1%). Layer 1 was in slechts 2 van de 20 splits beter.
**Kernoorzaak (niet ankerwoord-kwaliteit, maar databron + datasetgrootte):** `word_associations.json` leert van algemene chatgesprekken, `training_data.json` bestaat uit losstaand verzonnen intent-zinnen — beperkte gedeelde woordenschat (maar 52% van de trainingszin-woorden staat sowieso in Layer 1). Bij 214 voorbeelden zorgen de 11 extra kolommen (1 per categorie) er bovendien voor dat 38% van de zinnen enkel nullen krijgt (geen signaal) en van de rest maar ~53% een correct signaal op de eigen categorie — het model verliest meer aan het compenseren van die ruis dan het wint aan het beetje correcte signaal. Een striktere ankerselectie verkleinde de ruis, maar vergrootte het aandeel "geen signaal" en verslechterde het resultaat verder.
**Heropen-voorwaarde (geen vaste datum, wel een concrete drempel):** dit pas opnieuw overwegen zodra `training_data.json` substantieel gegroeid is via **Layer 0/Fase 6** (`_haal_layer0_voorbeelden_op()`, enkel `bron="detect"`-matches) — dat zijn Kevin's eigen, echte zinnen, dezelfde soort taal als Layer 1 leert, dus de woordenschat-mismatch verkleint vanzelf mee. Aanvullend: `unmatched_intents.jsonl` regelmatig doorlopen en bruikbare nieuwe zinnen handmatig als `training_data.json`-voorbeelden toevoegen (zie ook Scenario 4 "Versneller" in de toekomstvisie — een Kevin-getriggerd LLM-verzoek om varianten op onherkende zinnen te genereren, zou dit sneller kunnen laten groeien). Pas bij een merkbaar grotere en meer diverse trainingsset opnieuw testen met hetzelfde script — niet blind opnieuw bouwen zonder te meten.

### Punt 7 — oorspronkelijke tekst

7. 🟢 **Natuurlijke-taal-naar-SymPy-vertaler voor math — FASE 1 AFGEROND (25 + 28 oktober 2026, zie `nova_changelog.md`).** Puur symbolisch, live bevestigd. `core/rekenwoorden.py` is een echte parser (getalwoorden, haakjes, "de som/het product/het verschil van", komma-getallen in woorden, procent, helft/dubbele, kwadraat/machten, wortel). `core/rekenfuncties.py` zet gewone taal om naar math.py-functies: vergelijkingen en stelsels, afgeleide/integraal/limiet, ontbinden/uitwerken/vereenvoudigen, getaltheorie en combinatoriek, statistiek (ook regressie/correlatie), talstelsels, afronden en precisie, vectoren en matrices (tussen haakjes getypt, bv. `[[1,2],[3,4]]`), fysica (kracht, energie, arbeid, snelheid/afstand na t, projectiel), kansen (dobbelstenen, kaarten, binomiaal, normaal), breuken, sigma en meetkundige reeks, sorteren/zoeken/levenshtein. De router gebruikt `vertaal_wiskundezin()`. Let op: `rotX/rotY/rotZ` in `math.py` rekenen in RADIALEN; de vertaler rekent graden zelf om. NOG OPEN: (a) zinsvormen voor complexe getallen, grafen (`bfs`/`dfs`/`dijkstra`), `dv`/`val_met_weerstand` en breuken in woorden (eenheden lopen via `detect_conversie()`); (b) **fase 2 (GEPAUZEERD: Ollama is op dit moment niet meer geïnstalleerd; pas oppakken zodra er weer een lokale LLM draait)**: vrije vraagstukken ("Jan heeft 3 appels...") kunnen NIET symbolisch en vragen een LLM (Ollama) als vertaler naar een expressie, met strenge validatie en bevestiging door Kevin vóór het rekenen (`llm_bridge.py` is een stylist en niet bruikbaar zonder aparte vertaler; let op Docker-`localhost`).

### Punt 13 — oorspronkelijke tekst

13. 🟢 **`intent_router.py` — semantic.py raadplegen bij lage classifier-confidence** (ontstaan uit een Claude-gesprek, 13 augustus 2026). Vandaag valt `route()` bij twijfel enkel terug op `intent_classifier.py` (TF-IDF, vaste lijst van 10 categorieën) — er wordt geen gebruikgemaakt van wat semantic.py al weet. Idee: wanneer de classifier een lage/twijfelachtige confidence teruggeeft, een extra check inbouwen die het kernwoord uit de zin opzoekt in `concepts.json` (via `semantic_api.md`) — bestaat het concept al, en zo ja, welke categorie/relatie hangt eraan vast? Dat kan als extra hint dienen om de routing-gok te verbeteren. **Eerlijke beperking:** dit helpt enkel als het woord zelf al gekend is in semantic.py — bij een volledig onbekend woord verandert er niets, dan blijft de bestaande fallback gelden. Puur symbolisch te bouwen (een extra opzoek-stap in bestaande kennis, geen ML/LLM nodig), maar de exacte plek in `route()`'s volgorde vereist zorgvuldigheid — vergelijkbaar met de eerdere routing-bugs bij `detect_definition()` (bug rond "wat is") en stap 9's relatie-detectie (bug rond "welke onderdelen van keuken zijn scherp"). **Voortgang, 2 november 2026: versie 1 gebouwd en live bevestigd (zie changelog).** Nieuw hulpbestand `core/concept_hint.py` (pure functies, geen `init_module()`) bouwt uit `concepts.json` een buurlijst (relaties in beide richtingen, `rejected` genegeerd), haalt de gekende sleutelwoorden uit de zin (stopwoorden eruit, lemma via simplemma) en zoekt of een daarvan hoogstens `MAX_AFSTAND` (= 1) stap van een anker-woord ligt. De enige koppeling die in code staat is `CATEGORIE_ANKERS`: `weather`→`weer`, `rain`→`regen`, `time`→`klok`, `chess`→`schaken`/`schaak`; de kennis zelf (welke woorden erbij horen) staat in `concepts.json`. De volgorde van `route()` is NIET aangeraakt: de hint zit in de nieuwe methode `_probeer_concept_hint()` en wordt enkel aangeroepen in de zone onder `DREMPEL_VRAAG` (0.30), na het loggen naar `unmatched_intents.jsonl`. Hij voert nooit zelf iets uit: hij stelt altijd eerst "Bedoel je dat je …? (Ik denk dat omdat 'X' bij 'Y' hoort.)" via dezelfde `pending_question`-route als de classifier, dus "nee ik bedoelde X" werkt ook. Bij een gelijkspel tussen twee categorieën of een onbekend woord komt er geen hint. **Meting op de echte log (145 unieke zinnen onder 0.30):** met afstand 2 en `tijd` als anker vuurde hij 44 keer en was veel fout (hub-woorden: "hoe werkt een computer" gaf `time`, "is fiets een dier" gaf `rain`); met afstand 1 en enkel `klok` als tijd-anker 10 keer, bijna allemaal goed (`paraplu` en `regenjas` geven `rain`, `warm` en `sneeuw` geven `weather`, `uur` geeft `time`, `pion` geeft `chess`). Live bevestigd: "de pion staat vreemd", "wat een mooie sneeuw" en "hoeveel seconden zijn het nog". Debug-commando: `hint test <zin>`. **Eerlijke beperking:** werkt enkel voor woorden die Nova al kent; een hint kent alleen categorieën (bv. "de pion staat vreemd" gaf "wil je schaken?" terwijl `chess_evaluation` beter paste). **Nog open (versie 2):** de zone 0.30 tot 0.70, waar classifier en hint elkaar kunnen tegenspreken ("is het nat buiten": classifier `weather` 0.47, hint `rain`); eerst meten hoe vaak dat gebeurt voor er iets wordt gebouwd. Verder: ankerwoorden per categorie samen met Kevin aanvullen in `concepts.json`, en `chess_evaluation`, `greeting` en andere categorieën hebben nog geen anker. **Ook voor versie 2 (Kevin, 2 november 2026):** bevestigde classifier-gokken en bevestigde hints meenemen in de hertraining, anders wordt Nova nooit slimmer van de zinnen waar ze onzeker over is. Plan: apart bestand `data/bevestigde_voorbeelden.jsonl` (los van `training_data.json` en `gecorrigeerde_voorbeelden.jsonl`), met de bron (`classifier` of `hint`) erbij; alleen duidelijke bevestigingen ("ja", niet "ja maar"); één keer per unieke zin; bij hertraining enkel tijdelijk in het geheugen gecombineerd. **Bewaking (les van bug #50, Layer 0):** het bestand is permanent en alleen-toevoegen, elke hertraining leest het HELE bestand (geen "sinds de laatste scan"-filter), dubbele zinnen worden bij het inlezen weggefilterd, kapotte regels en onbekende labels overgeslagen, en een regressietest (twee hertrainingen na elkaar, het voorbeeld zit er nog in) is verplicht. Risico dat bewaakt moet worden: een "ja" uit gemak op een gok die net niet klopt.

### Punt 16 — oorspronkelijke tekst

16. 🟢 **Windows-companion-client, Deel A/B — commando's terug naar de laptop, en een gsm-variant** (client_server_control_roadmap.md). Fase 1 (sensor-only: activity/focus/presence van laptop naar battleserver) is afgerond, zie changelog. **Deel A, eerste stap AFGEROND (19 september 2026, zie changelog): "open chrome"/"open notepad" via een vaste `APP_WHITELIST` in `nova_client.py`, aangestuurd via `client_bridge.py`'s nieuwe `stuur_commando_naar_laptop()`.** Dit is de eerste keer dat de server→laptop-richting effectief werkt (voorheen enkel laptop→server). **`close_app`/"sluit X" AFGEROND, zelfde dag** — Nova sluit enkel apps die ZIJZELF opende (`self._lopende_processen` in `AppController`, geen aparte whitelist-check nodig bij het sluiten). **Bekende, bewust ongepatchte grens, herzien na verder live-testen:** werkt betrouwbaar voor klassieke Win32-apps (VLC bevestigd), maar NIET voor apps die via een gehost/losgekoppeld procesmodel draaien — aanvankelijk gedacht dat dit Chrome-specifiek was (eigen launcher-proces), maar Notepad op Windows 11 bleek hetzelfde probleem te geven (via `ApplicationFrameHost.exe`) — dit is dus het bredere "gemoderniseerde Windows 11-systeem-app"-patroon, niet één geïsoleerd geval. Oplossing zou een `psutil`-gebaseerde herziening vereisen (nieuw-verschenen processen op naam opzoeken i.p.v. het `Popen`-object te vertrouwen) — haalbaarheid bewust afgewogen (timing-onzekerheid, meerdere-instanties-verwarring, meerdere processen per app) en met opzet nog niet gebouwd, zie changelog voor de volledige afweging. Nog open binnen Deel A: venster bedienen (`window_switcher.py`), bestanden oplijsten/tonen (`file_manager.py`/`doc_reader.py`), veilige systeemacties (`os_command_center.py`, bv. wifi/helderheid), en het sluiten-van-gehoste-apps-probleem zelf (via `psutil`, indien ooit opgepakt). Nog niet gestart: Deel B (zelfde soort client voor de telefoon, ander platform dus andere API's), en een latere, losse chat-/GUI-laag bovenop dezelfde verbinding (naast de huidige stille sensor-only-verbinding).**BUGFIX (19 september 2026, zie changelog): `RemoteActivityDetector` publiceerde sinds de Windows-companion-client-overstap (13 sept 2026) NOOIT `activity_started:*`-events — Layer 2 kreeg dus 6 dagen lang GEEN ENKELE nieuwe activiteitstelling binnen, voor geen enkel label. Hersteld door `RemoteActivityDetector` zelf te laten publiceren bij een echte labelwissel (`_vorig_label`), plus een losse, foutieve `event_bus=event_bus`-variabele in `module_loader.py` gecorrigeerd naar `self.event_bus`.**

### Punt 19 — oorspronkelijke tekst

19. 🟢 **Persoonlijke datums** (personal_dates_roadmap.md) — het kalendergedeelte (date_calendar_roadmap.md, Onderdeel 1-5: datumrekenen, feestdagen, schoolvakanties, historische datums via Wikipedia en de "wil je erover lezen?"-flow) is volledig AFGEROND (16-26 september 2026, zie nova_changelog.md). Nog volledig open: Kevin kan datums laten onthouden ("volgende week maandag examen"), Nova rekent relatieve datums om naar absolute kalenderdatums (kan hergebruiken wat `calendar.py`'s `_parse_datum()` al kan), en herinnert proactief op de dag zelf/enkele dagen vooraf (zelfde patroon als weather.py's proactieve waarschuwing, via `achtergrond_loop()` + een `can_interrupt()`-check via Layer 5). Kan feestdagen/vakanties als ankerpunt gebruiken via `holidays.py`/`vakanties.py` ("de dag na kerst"). Puur symbolisch te bouwen. Hangt samen met punt 9 (bi-temporele persoonlijke data) en punt 11 (proactieve "vorig jaar op deze datum"-terugkoppeling).

### Punt 26 — oorspronkelijke tekst

26. 🟢 **Resterende bevindingen uit de data-oogst van 1 oktober 2026** — afgerond (a) t/m (h), zie `nova_changelog.md` ("Punt 30 — afgeronde onderdelen" en de entries van 11 oktober 2026). Nog open uit dit blok:
  - Gevoelszinnen ("ik ben moe", "ik voel me gestrest") hebben geen eigen intent-label en blijven bij preference/fallback; hoort bij de emotional statement classifier (punt 26), tot dan vangt `fallback_reflectie.py` ze op.
  - Structureel filter op vage of bijvoeglijke `is_a`-doelwoorden bij Wikipedia/auto-extract (arctische, aanduiding, vorm); voorlopig handmatig weerleggen via `weerleg:`.

### Punt 27 — oorspronkelijke tekst

27. 🟢 **Relatietypes een expliciet transitiviteitskenmerk geven** (externe code-review, 19 september 2026). `ReasoningEngine` behandelt `causes` (en deels `part_of`) alsof een keten altijd geldt: "regen → natte straat" + "natte straat → auto slipt" wordt "regen → auto slipt" met dezelfde zekerheid als een `is_a`-keten. Idee: per relatietype vastleggen of het transitief is (`is_a`: ja, `part_of`: contextafhankelijk, `causes`: onzeker, `related_to`: nee) en de keten-uitleg daarnaar laten verwoorden ("waarschijnlijk" i.p.v. "want"). Puur symbolisch. Hoort logisch bij punt 4 (Semantic Fase 8, Causal Reasoning). **Voor `causes` AFGEROND (11 oktober 2026, Fase 8.3):** een keten wordt als "Waarschijnlijk wel" verwoord, een directe oorzaak blijft stellig. Nog open: een expliciet transitiviteitskenmerk per relatietype (vooral `part_of`, contextafhankelijk) en een echte zekerheidsberekening over de keten.

### Punt 62 — oorspronkelijke tekst

62. 🟡 **Taalbegrip verbeteren, enkel waar benchmark 61 gaten toont (ChatGPT, 3 november 2026).** **Klaar:** (a) synoniemen en parafrases voor relaties als 62a (`core/language_normalizer.py`) en (d) vervolgvragen op de laatste kennisvraag als 62d, afgesloten na drie rondes (`core/context_resolver.py`); cijfers en lessen staan in "Nova-benchmark" ("Stand na punt 62a", "Stand na punt 62d" en "Stand na punt 62d, ronde 2 en 3") en in `nova_changelog.md`. **Wat 62a en 62d bewust openlieten staat in eigen punten:** 72 (kennisgaten; doel- en functievragen zijn klaar op 5 november 2026, omgekeerd zoeken blijft open; punt 70 en 71 zijn klaar), 73 (keuzevraag in woorden), 74 (rommelige leer- en opzoekvragen) en 75 (meetregel voor vage vervolgzinnen; klaar op 5 november 2026, zie `nova_changelog.md`). **Regels voor de rest van dit punt:** alleen bouwen waar de benchmark gaten toont; na elke stap beide sets opnieuw draaien; de blinde set alleen bekijken; niet de zes voorgestelde modules in één keer bouwen, want `last_context.py`, `concept_hint.py`, `RelationParser` en de redeneerketens in `semantic.py` doen al een deel. **Nog open onderdelen:** **(a-rest)** klaar als punt 70 (4 november 2026): "hoort/behoort/valt X bij/tot/onder de <meervoud>" wordt `is_a`; enkelvoud ("hoort een wiel bij een auto") blijft ongemoeid omdat dat ook `part_of` kan zijn.🟢 **(b) Betekenisstructuur uit een zin** (onderwerp, relatie, object, ontkenning, vraagtype): met regels alleen haalbaar voor vaste zinsvormen; vrije zinnen vragen ML (spaCy bestaat al als externe specialist, de symbolische laag beslist). 🟡 **(c) Vaste plek voor de classifier** in drie stappen: regels, dan classifier (alleen de intent), dan onderdelen uit de zin halen; de classifier hoeft niet te weten of regen gladde wegen veroorzaakt, de kennislaag beslist. Bestaat al deels als fallback in `route()`. 🟡 **(d-rest) Sterker contextbegrip** (uitbreiding van `last_context.py`): meerdere eerder besproken onderwerpen onthouden ("En wat eten die?" kan op hond én kat slaan), een confidence per gekozen verwijzing, bij twijfel vragen wat Kevin bedoelt. 🟢 **(e) Dubbelzinnigheid** gedeeld aanpakken (`detect_sense()`, sense-voorkeuren in `kevin_profile.py` bestaan al). 🟢 **(f) Leren van correcties met een vaste cyclus:** Nova toont haar interpretatie, Kevin corrigeert, de fout wordt vastgelegd als trainingsvoorbeeld (bouwt voort op `gecorrigeerde_voorbeelden.jsonl` en `onbekende_correcties.jsonl`, nu leeg in de repo), regressietests controleren dat niets anders breekt; Nova past nooit zelf haar kennisgraaf aan. 🟡 **(g) Embeddings (MiniLM) alleen als hulpmiddel:** ze stellen voor, de symbolische laag controleert, Kevin bevestigt; een score van 0,85 betekent niet dat twee begrippen hetzelfde zijn. 🟡 **(h) `core/generalization.py`** (bestaande kennis toepassen op ongeziene combinaties): pas bouwen als 61 laat zien wat ontbreekt. **(b), (c), (g) en (h) pas als de benchmark na de punten 70 t/m 75 nog gaten toont.**

### Punt 63 — oorspronkelijke tekst

63. ⚪ **Bewust laten liggen (Atlas + ChatGPT, 3 november 2026).** (a) Scope-sleutel / meerdere gebruikers: geen `user_id` in `memory.py` of `semantic.py`, bewust voor één gebruiker; pas zinvol bij een publieke versie. (b) `concepts.json` wordt bij elke wijziging helemaal herschreven (wel atomisch, dus veilig): pas aanpakken als de graaf veel groter wordt. (c) `LICENSE.txt` ("Viewable, Not Reusable") ongewijzigd laten, voor het geval Nova ooit een bedrijf wordt. **Voorgestelde volgorde:** punt 60 (a t/m f) is af op 3 november 2026. Benchmark 61 en 62a zijn af (4 november 2026). Volgende: 72 (rest van b: omgekeerd zoeken), 74 (c), 77, 78 en 62 (d-rest); 73 is klaar op 6 november 2026 volgens wat de benchmark laat falen (62d, 67, 68, 69, 70, 71, 72b, 72c, 75 en 76 zijn klaar; open blijft nu vooral 77).

### Punt 72 — oorspronkelijke tekst

72. 🟢 **Kennisgaten en vraagsoorten die het schema niet kent** (gezien 4 november 2026). (a) `concepts.json` heeft bijna geen synoniemen, en weinig oorzaken en gevolgen. In de blinde set faalden 22 van 59 zinnen enkel hierop ("ik ken geen synoniemen van 'snel'", "ik ken geen oorzaken van 'mist'"), terwijl de router de zin goed begreep. Dit lost geen taalregel op: het vraagt kennis toevoegen (extraheren uit Wikipedia met `extraheer`, of met de hand). (b) Doel- en omgekeerde vragen: `is een sleutel iets om mee te openen`, `is een paraplu bedoeld tegen regen`, `hoe noem je een dier dat blaft`. `used_for` bestaat sinds 18 oktober als relatietype (kennisextractor), maar de vraagkant (`is X bedoeld voor Y`) en omgekeerd zoeken (eigenschap naar woord) bestonden niet. **Doelvragen klaar 5 november 2026 (72b):** `is een boek iets om te lezen`, `is een paraplu bedoeld tegen regen` en vergelijkbare vormen zoeken het doel in `used_for` en daarna als woord in de definitie; nooit een stellig nee; na een ja uit de definitie met een werkwoord vraagt Nova of ze het mag onthouden. Tests: `tests/test_functie_en_doelvragen72.py` (42). **Nog open:** omgekeerd zoeken (`hoe noem je een dier dat blaft`, `taal-t2-63`) vraagt zoeken op eigenschap en dus kennis die er niet is; `klopt het dat een klok tijd meet` (`taal-t2-80`) faalt omdat de definitie "aangeeft" zegt; `tang` (`taal-t4-39`) is geen concept. **(c) klaar 5 november 2026:** `wat is de functie van een X`, `wat doet een X`, `wat meet een X` en `kun je zeggen wat een X doet` worden een definitievraag; "wat doet zo'n ding" werkt als vervolgvraag. Dit is geen functie-kennis, het leest wat in de definitie staat. Eerst (a) meten welke woorden Kevin echt vraagt, dan pas bouwen. **(d) Samengestelde relatievraag, klaar 5 november 2026:** "is een kat een dier en een zoogdier" las het doel als één woord ("dier en een zoogdier") en zei "ik kan niet bewijzen", terwijl de graaf beide al had. `ChatModule._splits_doel()` splitst het doel op "en" en controleert elk deel apart; alleen "Ja" als alle delen kloppen, anders komt per deel het eerlijke antwoord. Een doel dat zelf een concept is, of een deel van meer dan één woord, blijft heel. Tests: `tests/test_samengestelde_doelen72d.py` (12). **Meting staat klaar sinds 4 november 2026:** `kennisgaten_log.py` schrijft elk kennisgat naar `data/kennisgaten.jsonl`; bekijk de lijst met `python tools/kennisgaten_overzicht.py`. Na een paar weken gewoon praten met Nova vullen we samen de meest gevraagde woorden aan in `concepts.json` (Kevin plakt de JSON zelf; `extraheer X` voor oorzaken, gebruik en onderdelen). **Voortgang (a), 5 november 2026:** stap 1 (pinguïn, struisvogel, bibliotheek, boter, zuivelproduct en `kaas is_a zuivelproduct`) en stap 2 (orgaan en bot zijn een lichaamsdeel, bloem is onderdeel van plant, voertuig is synoniem van vervoermiddel, seconde/minuut/uur/week/jaar/eeuw zijn een tijdseenheid) zijn klaar. Bewust niet gedaan: `beroep is_a werk` (dan wordt elk beroep een activiteit), `dag` en `maand` als tijdseenheid (dan ook maandag en januari), `tuin is_a plaats` (plaats betekent hier dorp of stad). Les: elke nieuwe `is_a` werkt door in alle woorden eronder; vooraf nagaan welke woorden er een nieuwe voorouder door krijgen.

### Punt 74 — oorspronkelijke tekst

74. 🟢 **Onvolledige of rommelige vervolgzinnen veroorzaken rare reacties (gezien 4 november 2026, blinde T4-batch).** **Status 4 november 2026: (a) en (b) zijn opgelost in 62d ronde 2** (`_is_vraagzin()` in `semantic.py`: een zin met een vraagwoord vooraan of een vraagteken wordt nooit meer een leervoorstel; `is_verwijzing_zonder_onderwerp()` in `context_resolver.py` en een eerlijk "Waar heb je het over?" in de router); **(c) blijft open.** (a) "en wat is een ander woord ervoor" levert de leervraag *"mag ik onthouden dat 'en wat' is een soort van 'ander woord ervoor'?"*: een voorstel om kennis te onthouden met woorden die geen begrip zijn. Een vraagzin zou nooit tot een leervoorstel mogen leiden. (b) "wat is een ander woord voor" (zonder woord erachter) gaat naar `intent_definition` en Wikipedia met onderwerp "ander woord voor". (c) "en wat eten die" na twee onderwerpen geeft stilte; liever een eerlijk "dat weet ik niet precies, bedoel je de kat of de hond?" (hoort bij 62d (d) en punt 69). Symbolisch haalbaar (🟢): een lijst vraagwoorden en functiewoorden die nooit een begrip zijn, en een regel dat een zin die met een vraagwoord begint nooit als leerzin telt.

### Historische kanttekening over het 🏠-label — oorspronkelijke tekst

**Historische kanttekening (16 augustus 2026, VERVALLEN sinds 5 september 2026):** hieronder stonden punten gemarkeerd met 🏠 omdat destijds bewust gekozen werd om GEEN nieuwe modules te bouwen die (a) fysieke apparaten/sensoren aansturen of aflezen, OF (b) een nieuw ML-model/embedder integreren, zolang de Unraid-server er niet was — dat zou het integratiewerk twee keer hebben vereist. **Nova draait sinds 5 september 2026 op battleserver (Unraid/Docker, zie changelog Bug/mijlpaal #44)** — deze beperking geldt dus niet langer, en de 🏠-markering hieronder is nog enkel historisch te lezen (waarom een punt destijds uitgesteld werd), geen actuele blokkade meer. Punten die specifiek Windows-gebonden sensoren nodig hebben (bv. vensternamen) lopen sinds de Windows-companion-client (13 sept 2026, zie changelog) via `nova_client.py` op Kevins laptop, niet meer via battleserver zelf.

### 6 november 2026 — punt 77: "En dan?" na een gevolgvraag
- `core/last_context.py`: `_gevolgen`, `set_gevolgen()`, `get_gevolgen()`; `set_concept()` en `clear()` wissen het.
- `core/context_resolver.py`: `is_en_dan()`; "daarna/vervolgens/daarop" in `_GEEN_ONDERWERP`.
- `core/intent_router.py`: `_verwerk_en_dan()`, stap 2E1a vóór 2E1.
- `core/semantic.py`: `get_all_effects(source, max_depth=None)` geeft `max_depth` door.
- `modules/chat/chat.py`: `on_effects` onthoudt wat genoemd is; `_on_effects_vervolg()`; `EN_DAN_MAX_DIEPTE = 8`.
- Tests: nieuw `tests/test_en_dan77.py` (39); in `test_vervolgzinnen76.py` is de "bewust niet gebouwd"-test aangepast (zelfde eis, nieuw gedrag).
- Benchmark `--taal --categorie vervolg_gevolg`: router begrijpt 10/10 (was 6/10); score 2/10 omdat de gevolgen ontbreken in de graaf in mijn controle-kopie (kennisgat).

### 10 november 2026 — punt 30: geen dubbele begroeting na terugkomst (live gezien 3 oktober 2026)
- Probleem: zegt Kevin "hey" net na het ontgrendelen, dan antwoordde Nova twee keer: het welkom van `afwezigheid.py` en meteen daarna de gewone groet.
- `modules/context/afwezigheid.py`: onthoudt wanneer het "welkom terug" zei (`_laatste_welkom`, vastgelegd vóór het publiceren, buiten de lock: deadlock-les) en geeft dat via `welkom_net_gezegd(binnen_seconden=60)`.
- `modules/chat/response_pipeline.py`: `on_greeting` (het ene punt waar `detect_greeting` en de Intent Classifier samenkomen via `intent_greeting`) vraagt dat. Was er net een welkom, dan komt er een korte, bijdehande vervolgzin uit `WELKOM_VERVOLG_ZINNEN` (16 zinnen, nooit twee keer dezelfde na elkaar) in plaats van "Hey Kevin, leuk dat je er bent". Na 60 seconden, of zonder welkom (bv. kort weg), blijft de gewone groet.
- Bekende beperking: komt de groet ooit vóór het welkom binnen (race), dan blijft het dubbel.
- Tests: nieuw `tests/test_welkom_groet30.py` (12).
- Race opgelost (10 november 2026, live gezien in Nova: de groet werd verwerkt vóór de ontgrendel-melding van de laptop, dus toch dubbel): `afwezigheid.welkom_verwacht()` (nog afwezig en 5+ minuten weg of bewaarde berichten) en in `response_pipeline.py` `_welkom_gezegd_of_komt_zo()`: verwacht Nova nog een welkom, dan wacht ze maximaal 1,5 s (stapjes van 0,05 s). Komt het niet (bv. gsm terwijl de laptop vergrendeld blijft), dan volgt de gewone groet. Tests: `test_welkom_groet30.py` nu 18 (race nagebootst met een aanpasbare `_slaap`).

### 10 november 2026 — punt 17: schaakmodule koppelt aan last_context (ontdekt 9 september 2026, bijvangst van Bug #33)
- Probleem: een schaakcommando ("bord", "nieuwe partij", een zet) riep nergens `last_context.set_concept()` aan, dus "wat is dat" na "bord" gaf "Waar heb je het over?".
- `modules/chess/chess_engine.py`: `_onthoud_onderwerp()`; het bord tonen zet het onderwerp "schaakbord", een nieuwe partij en elke zet (ook een mislukte) zetten "schaken". Beide woorden staan in de graaf, dus "wat is dat" geeft de definitie.
- Beperking: "wat is dat" legt het woord uit, niet Kevins lopende partij. Statistieken, moeilijkheid, denktijd en de evaluatievraag zetten (nog) geen onderwerp.
- Tests: nieuw `tests/test_schaak_last_context17.py` (7); die slaat zichzelf over als de `chess`-bibliotheek ontbreekt en raakt je echte `data/` niet aan (PROJECT_ROOT naar tmp_path, geen Stockfish nodig).

### 10 november 2026 – Punt 79: schaak-doorvragen
- Nieuw `modules/chess/chess_uitleg.py`: zuivere functies (feiten uit python-chess, geen ML): `feiten_van_zet`, `zin_over_zet`, `gevaren_na_zet`, `mogelijke_zetten_tekst`, `beoordeel_stand`, `herken_doorvraag`.
- `chess_engine.py`: onthoudt de zetten van de sessie (`zetten_log`, max 40, niet op schijf) + `handle_followup` voor 8 soorten: beste zet (vorige/nu), waarom speelde je dat, welke zetten kan ik doen (optioneel per stuk), wie staat er beter, en daarvoor / mijn zet / jouw zet.
- "waarom was dat een blunder" geeft nu een concrete reden (stuk kon geslagen worden, niet gedekt, mat dreigt) i.p.v. alleen de herhaling.
- Een zet wist het onderwerp: "wat is dat" na een zet geeft weer "Waar heb je het over?".
- `intent_router.detect_chess`: doorvragen alleen herkend als er een partij bezig is (<30 min, niet afgelopen); "en daarvoor" alleen na een uitleg (<10 min).
- Tests: tests/test_schaak_doorvragen.py (23), tests/test_schaak_last_context17.py bijgewerkt (7).

### 11 november 2026 – Punt 29: sneller merken dat Kevin terug is
- `main.py`: nieuwe `snelle_activiteit_loop()` (elke `ACTIVITEIT_SNEL_INTERVAL_SECONDEN` = 5 s, eigen daemon-thread) roept `detect_activity()` aan. De 60-secondenlus blijft ongewijzigd. `detect_activity()` publiceert alleen bij een echte wissel, dus er wordt niets dubbel geteld.
- Resultaat: vergrendelen/ontgrendelen wordt na hooguit ~20 s opgemerkt (de laptop-client stuurt elke 15 s), voorheen tot ~75 s. De gemeten afwezigheidsduur valt daardoor ook minder te kort uit.
- Tests: tests/test_snelle_activiteit29.py (5).

### 13 november 2026 – Code-opruiming na pyflakes en radon
- Aanleiding: Kevin liet `pyflakes` en `radon` over de hele code draaien. pyflakes gaf 25 meldingen (geen echte fouten); radon vond 42 blokken met complexiteit D of erger (45 na de groei van die week).
- **pyflakes nu schoon.** Ongebruikte imports weg (`os` in `memory.py` en `variant_feedback_logger.py`, de dubbele lokale `os` in `intent_classifier.py`, `Path` in `kevin_profile.py`, `chess_engine.py` en `weather.py`, `KLEUREN` in `graph_render_3d.py`), 11 f-strings zonder `{...}` gewoon strings gemaakt, ongebruikte variabelen weg (`aantal_voor` in `debug_commands.py`, `nieuwe_stats` in `migrate_trust_state.py`).
- `math.py`: de tweede, letterlijk identieke `_dims_to_string` verwijderd (de eerste blijft) en het overbodige `nonlocal dims` weg (`factor` blijft nonlocal).
- `chess_engine.py`: `HIGHLIGHT_BG` en `gemarkeerde_velden` in `bord_als_tekst()` verwijderd. De gele markering van de laatste zet was nooit aangesloten; wie dat wil, moet het opnieuw bouwen.
- **`knowledge_extractor.py` opgesplitst, gedrag ongewijzigd.** Nieuwe hulpfuncties `_onderwerp_ok`, `_toegestane_lidwoorden`, `_eerste_kind`, `_van_doelen` en `_met_opsomming`. `_zoek_used_for` is nu een korte lus over `_uf_gebruikt`, `_uf_relcl`, `_uf_middel` en `_uf_dient`; `_zoek_part_of` over `_po_onderdeel` en `_po_uitmaken`; `_zoek_causes` over `_ca_veroorzaakt` en `_ca_leidt_tot`. Complexiteit: used_for F 64 -> C 14, causes E 37 -> C 15, part_of E 35 -> C 12, ondersoort D 27 -> C 13. Nog D: `_zoek_is_a` (25) en `_zoek_has_part` (22).
- Controle: de oude versie (uit git) en de nieuwe extractor naast elkaar op 9147 teksten (alle definities en voorbeeldzinnen uit `concepts.json`, met en zonder zoekwoord, plus extra zinnen voor elk van de patronen): 0 verschillen. `tests/test_knowledge_extractor.py` en `tests/test_knowledge_proposals.py`: 111 geslaagd, ook op Kevins eigen machine.
- Nog open (radon): `MathModule._eval` F (101), `IntentRouter._route_intern` F (68), `IntentRouter.detect_definition` F (60), `WikipediaTeacher._teach_word` F (47), `rain.py` (1194 regels, onderhoudbaarheid C). Werkwijze voor de volgende: eerst een vergelijkingstest oud-tegen-nieuw bouwen (zoals hierboven), pas daarna de functie opsplitsen.
- Opgemerkt: de volledige testsuite wijzigt bij het draaien `identity/emotion/emotion_state.json` en `logs/handler_fouten.log`. Nog niet onderzocht of dat bedoeld is.

### 14 november 2026 – `MathModule._eval` opgesplitst en matrixbewerkingen rechtgezet
- **`_eval` (math.py) opgesplitst, gedrag ongewijzigd.** `_eval` is nu een korte verdeler (F 101 -> C 13) die per soort knoop doorverwijst naar `_eval_naam`, `_eval_binop` (met `_binop_met_lijst`, `_binop_lijst_lijst` en `_matrix_product`) en `_eval_aanroep` (met `_eval_methodeaanroep`, `_eval_expressiefunctie`, `_eval_expressiefunctie_xy` en `_eval_symbolische_functie`). De drie sets `_EXPR_FUNCS`, `_EXPR_FUNCS_XY` en `_EXPR_FUNCS_SYMBOLISCH` zijn klasse-attributen geworden.
- Controle van de refactor: oude (git) en nieuwe `_eval` naast elkaar op 13.982 expressies (elke functie met 37 argumentpatronen, alle combinaties van getal, vector, matrix, eenheid en temperatuur met elke operator, plus teksten uit de tests), elk rechtstreeks en via `on_math`: 0 verschillen, inclusief foutmeldingen en opmaak. Alle 147 regels van de nieuwe code werden door die test geraakt.
- **Reparatie: de gevraagde bewerking werd bij matrices soms genegeerd.** `matrix / 2` en `matrix ** 2` deden stilletjes een vermenigvuldiging, `2 + matrix` ook, `matrix / matrix` een matrixproduct en `matrix + vector` een matrix-vector-product. Nu: getal en matrix rekenen elementsgewijs voor `+`, `-`, `*` (en `matrix / getal`), zoals vectoren al deden. `getal / matrix`, machten met matrices, `matrix / matrix` en `matrix +/-/ / vector` geven een duidelijke foutmelding (`... de bewerking '/' wordt niet ondersteund`). `matrix * vector`, `matrix * matrix`, `matrix +/- matrix` en alle vectorbewerkingen zijn ongewijzigd.
- Controle van de reparatie: 524 expressies veranderden van uitkomst en alleen de bedoelde categorieen; de nieuwe antwoorden zijn met numpy nagerekend (102 juist), de rest geeft de foutmelding (320).
- Variabele `x` werkt nu ook binnen `.to(...)` (`polyeval((x*m).to(cm), 2)` geeft 200.0 cm); voorheen gaf `_eval_methodeaanroep` de losse variabele niet door.
- Tests: nieuw `tests/test_math_matrix_bewerkingen.py` (27). Math- en reken-tests samen: 507 geslaagd.
- Nog open: `matrix ** n` als matrixmacht (matrix maal zichzelf) is bewust niet gebouwd; nu een foutmelding. `_binop_lijst_lijst` (D 25) en `_binop_met_lijst` (D 21) zijn nog zwaar door de matrixcontroles; `MathModule.on_math` (E 39) en `_formule` in `rekenfuncties.py` (E 38) staan nog open. De overige zware functies uit de vorige notitie (`_route_intern` F 68, `detect_definition` F 60) staan nog open; `_teach_word` is hieronder gedaan.

### 14 november 2026 – `WikipediaTeacher._teach_word` opgesplitst
- **`_teach_word` (wikipedia_teacher.py) opgesplitst, gedrag ongewijzigd.** F 47 -> een korte regisseur. Nieuwe hulpfuncties: `_wiki_bestaand_concept` (het woord bestaat al: user-sense, afgewezen, bevestigd of verversen; C 12), `_wiki_ververs_sense`, `_wiki_sla_sense_op` (nieuwe sense via `add_sense`/`upgrade_unknown_sense`), `_wiki_bewaar_voorbeelden`, `_wiki_sla_relaties_op` en `_afgewezen_melding`. De drie slotzinnen van de "had je eerder al afgewezen"-melding zijn klasse-constanten (`_AFGEWEZEN_SLOT_*`).
- Controle: oude (git) en nieuwe versie naast elkaar op 1933 scenario's (14 beginsituaties van het concept, met en zonder `voeg_toe`, met en zonder voorbeelden en relaties, alle drie de afgewezen-meldingen): 0 verschillen, inclusief foutmeldingen, `audit_log` en opgeslagen senses. De 83 wikipedia-tests slagen, ook op Kevins machine; pyflakes schoon.
- Niet door de vergelijking geraakt (letterlijk overgenomen): de afgewezen-melding bij `voeg_toe` en de terugval op `senses[0]` bij relaties.
- Nog open (radon): `IntentRouter._route_intern` F (68), `on_wiki_andere_betekenis` D (30); `detect_definition` is hieronder gedaan.

### 14 november 2026 – `IntentRouter.detect_definition` opgesplitst
- **`detect_definition` (intent_router.py) opgesplitst, gedrag ongewijzigd.** F 60 -> een korte verdeler die vijf stappen na elkaar probeert: `_def_eenvoudig`, `_def_andere_betekenis`, `_def_overzicht`, `_def_vergelijking` en `_def_definitievraag`. De acht bijna identieke prefixlussen (synoniem, antoniem, used_for, oorzaken, gevolgen, eigenschappen, related_to, wiki) zijn nu een tabel `_DEFINITIE_TAKKEN`. De definitievraag zelf is verdeeld over `_def_betekenis_keuze`, `_def_response_style` en `_def_layer4`. Hulpfuncties: `_rest_na_prefix` en `_zonder_lidwoord`. De prefixlijsten zijn klasse-attributen geworden.
- Controle: oude (git) en nieuwe versie naast elkaar op 6733 zinnen (elk prefix met 34 soorten woorden, hoofdletters, extra spaties, plus zinnen uit de tests), elk in 54 situaties van semantic, response_engine, context_manager en last_context: 98.943 runs, 0 verschillen (uitkomst, events, last_context-aanroepen, debugregels en de attributen `_laatste_definitie_woord` en `_topic_al_ge_emit`). Alle 130 nieuwe regels werden geraakt. 700 router-tests geslaagd, ook op Kevins machine; pyflakes schoon.
- Nog open in `intent_router.py` (radon): `_route_intern` F (68), `handle_preference` D (27), `handle_weerleg` D (22), `detect_chess` D (22), `_ontleed_voorkeur_zin` D (21). `_route_intern` is hieronder gedaan.

### 15 november 2026 – `IntentRouter._route_intern` opgesplitst
- **`_route_intern` (intent_router.py) opgesplitst, volgorde en gedrag ongewijzigd.** F 68 -> een verdeler van 14 regels die zeven stappen na elkaar probeert; de eerste die het bericht afhandelt wint. Elke stap geeft `True` terug als het bericht klaar is:
  - `_route_voorbewerking`: de tekst opschonen en `raw_user_message` publiceren.
  - `_route_pending`: alle openstaande vragen en vervolgantwoorden (-1 t/m -1B).
  - `_route_commando`: reboot, teach, example, weerleg, voorkeur, help en uitleg (0 t/m 2D).
  - `_route_herschrijf`: de tekst herschrijven (omhulsel, referentie, "en dan", vervolgvraag); geeft de nieuwe tekst terug of `None` als de routing stopt.
  - `_route_detectors`: de vroege detectors vóór de intent-tabel (2E2 t/m 2K).
  - `_route_tabel_deel1`, `_route_kennisvragen` (met `_route_definitie_topic`) en `_route_tabel_deel2`.
  - `_route_afronding`: sense-keuze, ja/nee, classifier en fallback.
- Grootste stappen nu: `_route_pending` C 20, `_route_detectors` C 15, `_route_commando` C 12; allemaal gewone rijen `if ...: return True`. Alle commentaar over WAAROM een stap op die plek staat (nummering -1, 0, 2A ...) is meeverhuisd.
- Controle (anders dan bij de vorige refactors): `_route_intern` is alleen sturing, dus alle ~35 methoden die erin aangeroepen worden zijn bij de test vervangen door stubs die loggen. Oude (git) en nieuwe versie naast elkaar in 797.580 scenario's (elke methode die als enige het bericht afhandelt, elke combinatie van herschrijving van de tekst, de vlaggen `_topic_al_ge_emit` en `_laatste_concept_kandidaat`, 7 invoerzinnen, 5 semantic-situaties, met en zonder modules): 0 verschillen in aanroepvolgorde, doorgegeven tekst, events, last_context-aanroepen, vlaggen en debugregels. Alle 154 nieuwe regels geraakt. De test is zelf gecontroleerd: drie bewust ingebrachte fouten (andere volgorde, herschreven tekst niet doorgegeven, een vlag niet gereset) werden alle drie gezien.
- Live geprobeerd door Kevin: help, help math, rekenzin, vervolgvraag, "wat is dat", foutenlogboek, begroeting, Wikipedia-keuze met nummer, alle definitie-takken en `wiki zaag`/`wiki gitaar`. Gedrag zoals voorheen. Volledige suite op Kevins machine: 5121 geslaagd, 1 overgeslagen; pyflakes schoon.
- De detectors zelf zijn bij deze test vervangen door stubs (die zijn eerder apart getest); de test bewijst dus de sturing, niet de detectors.
- Nog open (radon): `intent_router.py`: `handle_preference` D (27), `handle_weerleg` D (22), `detect_chess` D (22), `_ontleed_voorkeur_zin` D (21). Elders: `MathModule.on_math` E (39), `_formule` in `rekenfuncties.py` E (38), `on_wiki_andere_betekenis` D (30), `_zoek_is_a` D (25), `_zoek_has_part` D (22), `rain.py` (1194 regels, onderhoudbaarheid C). (`on_math` uit deze lijst is hieronder gedaan.)

### 15 november 2026 – `MathModule.on_math` opgesplitst
- **`on_math` (math.py) opgesplitst, gedrag ongewijzigd.** E 39 -> een korte functie van 9 regels. Het opmaken van de uitkomst staat nu in `_math_opmaak` (C 16, een rij controles waarvan de eerste die past wint), met `_math_opmaak_dict` (extremum, regressie, projectiel, val_met_weerstand) en `_math_opmaak_priem`. De foutmeldingen staan in `_math_foutmelding`: twee losse gevallen (dimensies, onbekende eenheid), een tabel `_FOUTMELDINGEN` voor de zes vaste meldingen en de lijst `_EIGEN_FOUTPREFIXEN` (60 prefixen, letterlijk overgenomen) voor meldingen die al leesbaar zijn. De drie reguliere expressies zijn klasse-attributen (`_RE_IS_PRIEM`, `_RE_SYMBOLISCH`, `_RE_KANS`).
- Controle: oude (git) en nieuwe `on_math` naast elkaar op 4792 scenario's: ~140 echte expressies (uit het help-overzicht plus foutgevallen), elke soort uitkomst met en zonder ingestelde precisie (nagebootst, zodat ook takken die je zelden bereikt meedoen) en alle 60 foutprefixen in combinaties met andere foutteksten: 0 verschillen. Alle 65 nieuwe regels geraakt. De test is zelf gecontroleerd met drie bewust ingebrachte fouten; die zijn alle drie gezien. 509 math- en reken-tests geslaagd, ook op Kevins machine; pyflakes schoon.
- Nog open in math.py (radon): `_binop_lijst_lijst` D (25), `_binop_met_lijst` D (21). Elders: `_formule` in `rekenfuncties.py` E (38).

### 15 november 2026 – `_formule` opgesplitst en volgorde-test voor de router
- **`_formule` (core/rekenfuncties.py) opgesplitst, gedrag ongewijzigd.** E 38 -> een verdeler van 12 regels. Nieuwe hulpfuncties:
  - `_stuk_naar_items`: zet een stuk gewone tokens (getallen, bewerkingen, haakjes) om in items; False bij iets onbekends ("en", "komma", "de som van").
  - `_formule_items`: tokens naar items, met herkenning van variabelen en functienamen.
  - `_NIET_NA`: tabel met welk soort item niet direct na een ander soort mag staan (vervangt vier losse if-blokken).
  - `_formule_volgorde_ok`: controle van de volgorde (C 16). Zet een min vooraan of na een haakje om naar UMIN, direct in de lijst.
  - `_formule_opschrijven`: de items weer als tekst opschrijven.
- Controle: oude (git) en nieuwe versie naast elkaar op een grote, gegenereerde set formules (cijfers, woorden, haakjes, functies, fouten): 0 verschillen. De test is zelf gecontroleerd met bewust ingebrachte fouten, en die werden gezien.
- **Nieuw: `tests/test_route_volgorde.py` (82 tests).** Legt de volgorde van de router vast (47 stappen), dat de eerste stap die iets afhandelt wint, dat herschreven tekst wordt doorgegeven, en dat vlaggen goed worden gereset. Slaagt op de oude en de nieuwe router.
- Volledige suite op Kevins machine: 5203 geslaagd, 1 overgeslagen; pyflakes schoon.
- Nog open (radon): `rekenfuncties.py`: `_matrix` C (16), `_getal` C (12). `intent_router.py`: `handle_preference` D (27), `handle_weerleg` D (22), `detect_chess` D (22), `_ontleed_voorkeur_zin` D (21). `math.py`: `_binop_lijst_lijst` D (25), `_binop_met_lijst` D (21). Elders: `on_wiki_andere_betekenis` D (30), `_zoek_is_a` D (25), `_zoek_has_part` D (22), `rain.py` (1194 regels, onderhoudbaarheid C).

### 15 november 2026 – Tests overschrijven Nova's echte statusbestanden niet meer
- **Probleem:** een testrun schreef testwaarden in drie echte bestanden. `test_welkom_groet30.py` bouwt een `ResponsePipeline`, en daarmee de echte `EmotionEngine` en `PersonalityEngine`; die overschreven `identity/emotion/emotion_state.json` en `identity/personality/identity_state.json` (overstimulatie 1.0, laatste trigger `excitement`). `test_watchdog.py::test_init_module_conventie` riep `init_module` aan zonder `project_root` en overschreef `data/hartslag_status.json` (hartslag en meldingstest op `aan: false`).
- **Gecontroleerd:** de tests sturen geen echte pings naar healthchecks.io. Ze gebruiken een nep-HTTP-object, tijdens pytest wordt het adres uit de omgeving niet gelezen, en er draait geen thread. Alleen het statusbestand werd overschreven.
- **Oplossing 1, `conftest.py`:** nieuwe autouse-fixture `_identiteitsstaat_in_tmp`. Elke `EmotionEngine` en `PersonalityEngine` krijgt na het opstarten een tijdelijke kopie van zijn staatsbestand en schrijft daar naartoe.
- **Oplossing 2, `tests/test_watchdog.py`:** `test_init_module_conventie` zet `modules.paths.get_project_root` naar `tmp_path`.
- **Controle:** op Kevins machine zijn de wijzigingstijden van de drie bestanden vóór en na `pytest` identiek (18:45:05, 18:11:17, 18:11:17). Alle 5203 tests slagen nog, 1 overgeslagen.
- **Let op:** de waarden die de tests vóór de fix in `emotion_state.json` en `identity_state.json` schreven (18:11) staan er nog. Overstimulatie zakt vanzelf zodra Nova draait (`decay_per_minute` 0.05).
- Nog open: de testrun schrijft ook geen andere echte bestanden meer die ik heb gevonden. Dit is per testbestand gecontroleerd op `data/`, `identity/` en `logs/`; andere mappen niet.

### 15 november 2026 – Uitleg voor `kracht`, `energie_kinetisch`, `energie_potentieel` en `arbeid`
- **Probleem:** `leg uit kracht` gaf niets terug. In `modules/math/math_uitleg.py` bestond er geen uitleg voor deze vier functies, dus `detect_uitleg` gaf `False` en de zin viel door naar de rest van de routing.
- **Nieuw:** één uitlegtekst onder de sleutel `kracht_energie_arbeid` (zelfde opzet als `kans_dobbelsteen_kaart`: meerdere functies in één tekst). Per functie: de formule, een dagelijkse vergelijking, de eenheden, en een doorgerekend voorbeeld. Daarbij een stuk over hoe ze bij elkaar horen (arbeid = kracht × afstand) en over waar je op moet letten (massa > 0; de functies kunnen niet in elkaar, dus `arbeid(kracht(1000, 3), 20)` werkt niet, reken eerst de kracht uit).
- Aliassen: `kracht`, `energie_kinetisch`, `energie_potentieel`, `arbeid`, `kracht en energie`, `newtons tweede wet`, `tweede wet van newton`, `kinetische energie`, `bewegingsenergie`, `potentiële energie` (ook zonder accent), `zwaarte-energie` en een paar schrijfvarianten. Weergavenaam: `kracht/energie/arbeid`. De router (`detect_uitleg`) is niet aangepast; die pakt een nieuwe sleutel vanzelf op.
- **Nieuw: `tests/test_uitleg_kracht.py` (34 tests).** Elke alias geeft dezelfde tekst; alle voorbeeldgetallen in de uitleg worden vergeleken met wat `math.py` echt uitrekent (3000 N, 250 J, 1000 J, 196,2 J, 32,4 J, 150 J, 60000 J); de waarschuwingen in de tekst kloppen; de router geeft de uitleg voor zes zinsvormen en laat een onbekende naam (`zwaartekracht`) door; bestaande uitleg (`newton`) blijft werken.
- Volledige suite op Kevins machine: 5237 geslaagd, 1 overgeslagen; pyflakes schoon.
- **Let op:** `wat is kracht` en `wat is arbeid` geven nu ook deze uitleg, in plaats van een Wikipedia-definitie. Dat geldt al voor `wat is wortel` en `wat is normaal`. Wil Kevin dat liever alleen bij "leg uit" en "hoe werkt", dan moet `detect_uitleg` aangepast worden.

### 15 november 2026 – `_formule` opgesplitst en tests raken Nova's echte statusbestanden niet meer aan
- Zie de twee kopjes hierboven over `_formule`/`test_route_volgorde.py` en over de testisolatie van `emotion_state.json`, `identity_state.json` en `hartslag_status.json`.

## ✅ Punt 79 — zelftest: Nova test zichzelf (13 november 2026)
Nieuwe module `modules/diagnose/zelftest.py` (auto-discovery, geen wijziging in module_loader). Op commando (`zelftest`, `zelftest snel`, `zelftest status`, `test jezelf`, via `debug_commands.py`) draait Nova pytest, pyflakes, radon, een JSON- en databankcontrole en leest ze het foutenlog; daarna vat ze het samen en vergelijkt ze met de vorige run van dezelfde soort (`data/zelftest_historie.json`, laatste 60). pytest draait in een apart proces op een tijdelijke kopie zonder echte databank, back-ups, logs, .env en zonder sleutels in de omgeving; de kopie wordt altijd gewist. Alleen lezen. Opstartcontrole (`ZELFTEST_OPSTART`, standaard aan, na 180 s) en nachtcontrole (`ZELFTEST_NACHT=03:30`, standaard uit); enkel bij status "fout" gaat een bericht via `layer4_response` (dus ook naar de gsm). Puur symbolisch: programma's starten en hun tekst ontleden. 84 tests in `tests/test_zelftest.py` (nep-runner, niets echt gestart).

## 14 november 2026 — Zelftest uitgebreid tot “volledige diagnose”.
Nieuw hulpbestand modules/diagnose/controles.py. Nieuwe controles: back-up (leeftijd en leesbaarheid), schijfruimte en loggroei, geladen modules, consistentie (identity-schema en concepts-structuur), documentatie-sync, taalbegrip (taalbenchmark), rooktest (vaste vragen, niveau 3), dekking (coverage), dode code (vulture), beveiliging (bandit), kwetsbare pakketten (pip-audit, optioneel). Nieuwe modus zelftest alles / start full diagnostic; nachtmodus via ZELFTEST_NACHT_MODUS. 97 nieuwe tests.

## 2026-11-14 — Zelftest: trend, samenvatting, opruiming
- Nieuw: modules/diagnose/trend.py (1 meetpunt per dag in data/zelftest_trend.json, sparklines, vergelijking met een week eerder; eerste keer opgebouwd uit de bestaande historie)
- Nieuw: modules/diagnose/samenvatting.py (filmstijl samenvatting als tekst, na "alles" en via "zelftest samenvatting")
- Nieuw: commando's "zelftest trend" en "zelftest samenvatting"
- Opgeruimd: onbereikbaar tweede blok in pattern_matcher.init_module (dode code = 0)
- Tests: tests/test_zelftest_trend.py (35)

## 2026-11-14 — Robuustheid: levenssignaal, meldingstest, rommeltest, terugzettest, gebruikstrend
- Nieuw: modules/diagnose/watchdog.py (levenssignaal naar buiten, wekelijkse ntfy-testmelding; zelftest hartslag / zelftest meldingstest)
- Nieuw: tools/run_rommeltest.py (rare invoer op een kopie van Nova) en controles gebruik, herstel, meldingen, rommel in modules/diagnose/controles_robuust.py
- Gevonden en gefixt: "9**9**9" liet de rekenmodule vastlopen; machten met een absurd groot geheel getal worden nu geweigerd (veilige_macht)
- Trend: geheugen, threads en antwoordtijd erbij
- Tests: test_zelftest_robuust.py, test_watchdog.py, test_math_veilige_macht.py

## 15 nov 2026 — Back-up overleeft herstarts
- Probleem: de 6-uurlijkse onderhoudstimer begon bij elke start van Nova opnieuw te tellen. Bij vaker herstarten (14 nov: 3×) kwam er uren geen back-up; de zelftest meldde "back-up 10,6 uur oud".
- Fix (core/memory.py): _seconden_tot_eerste_onderhoud() rekent vanaf de nieuwste back-up. Te oud → eerste ronde na 2 min; anders de rest van het interval; geen back-ups → volle interval.
- Tests: tests/test_memory_backup_opstart.py (10).
- Live bevestigd: back-ups op 03:53 en 09:53 = exact 6 u na herstart van 21:55 (oorzaak klopte).

## 17 nov 2026 — Punt 42: woordenboek vullen, eerste batch
- Aanleiding: punt 42 (woordenboek dichter maken), vooral `causes` en `used_for`, waarvan er weinig waren.
- Meting vooraf (repo, 16 nov): 1265 concepten; `causes` 24, `used_for` 22, `is_a` 704, `related_to` 2918 (zonder afgewezen relaties). 28 concepten zonder relatie.
- Bevinding 1: `extraheer X` geeft voor `causes`/`used_for` bijna niets, want Wikipedia-inleidingen zijn definities en bevatten zelden "veroorzaakt" of "wordt gebruikt om/voor" (hamer (gereedschap): 0 nieuw, aardbeving: 0).
- Bevinding 2: `zoek gelijkenissen voor hamer` toonde enkel andere gereedschappen (schop, zaag, hark), geen doelen; `koppel ... als gebruikt voor` past daar niet.
- Bevinding 3 (werkende route): relatiezinnen typen en `ja` zeggen. `een hamer wordt gebruikt voor timmeren` en `een aardbeving veroorzaakt een tsunami` werken. Met "om ... in te slaan" gebeurde niets (fallback). `een thermometer wordt gebruikt voor temperatuur meten` ging naar de weermodule door het woord "temperatuur" (`detect_weather` zoekt los "weer", "weerbericht" en "temperatuur" in elke zin).
- Resultaat na 2 batches (56 zinnen): concepten 1342 (+77, allemaal `unverified`), `causes` 52 (+28), `used_for` 53 (+31); andere types ongewijzigd (gemeten op de server, 17 november 2026). Alle 59 nieuwe relaties staan als `confirmed`. Drie ongewenste concepten (`aja`, `slaan`, `spijkers`) ontstonden als bijproduct.
- Nog open: volgende batch; `zaag` mist `is_a gereedschap`; de zwakte "temperatuur/weer in een leerzin" is niet opgelost, enkel omzeild.

## 21 nov 2026 — Punt 42: de vijf echte "los hangende" woorden
- Meting 21 nov: 71 concepten zonder uitgaande relatie, maar 19 daarvan zijn weerlegd (horen dat te zijn), ±40 zijn doelwoorden uit de batches van 17 nov (eindpunten zonder definitie) en ±12 zijn rommelwoorden (`extraheer`, `leg`, `krijgt`, `stopt`, `gebeurt`, `harder`, `steek`, `diep`, `slaan`, `spijkers`, enz.). Echt aan te vullen: 5 woorden met een definitie (`hemellichaam`, `sieraad`, `levend wezen`, `landvorm`, `vuurtoren`).
- `extraheer` gaf voor `sieraad` en `levend wezen` niets, voor `hemellichaam` drie voorstellen (1 goed, 2 afgewezen), voor `landvorm` één verkeerd voorstel (`is_a aardoppervlak`: de extractor las "vorm van het aardoppervlak" verkeerd) en voor `vuurtoren` niets nieuws (de weerlegde `toren` kwam terecht niet terug).
- Aangevuld met zinnen + `ja`: `een sieraad is een voorwerp`, `een sieraad wordt gebruikt voor versieren`, `een levend wezen is een organisme`, `een vuurtoren is een gebouw`, `een vuurtoren wordt gebruikt voor schepen waarschuwen`, en `heuvel`/`vallei`/`eiland`/`duin`/`grot is een landvorm`.
- Les: een zin met "X is een vorm van Y" maakt van "vorm van Y" één nieuw concept; die vraag met `nee` beantwoorden en de zin korter maken.
- Stand na de push (21 nov, 19:38): concepten 1350; `is_a` 713, `used_for` 55, `causes` 52.
- Opruiming (21 nov 2026, 19:48): `extraheer`, `leg`, `krijgt`, `stopt`, `gebeurt`, `spijkers` en `slaan` weerlegd met `weerleg concept:` (geen inkomende relaties, dus niets raakte los). `zaag` kreeg `is_a gereedschap`. Stand: concepten 1350, `is_a` 714, `used_for` 55, `causes` 52.

## 21 nov 2026 — Punt 42: derde batch causes/used_for
- 30 zinnen (16 used_for, 14 causes) met `ja` bevestigd; 29 opgeslagen, `naaimachine` bleef open omdat het `ja` ontbrak.
- Stand (GitHub 21 nov, 19:56): concepten 1384, `used_for` 70, `causes` 66 (begin punt 42c op 16 nov: 22 en 24). Andere types ongewijzigd. Alle nieuwe relaties `confirmed`; geen rommelwoorden.
- Opgemerkt: Nova vraagt zelf om de betekenis bij een dubbelzinnig doelwoord (`schimmel`: organisme of paard).

## 22 nov 2026 — Brugse modus (brutale West-Vlaamse stijl, `brugs aan`)
- Aanleiding: `identity.json` had al `brugse_tiener`/`brutaal_brugs`, maar in de uitvoer zat niets: `expression_injector.py` plakte enkel uitroep/emoji/gebaar achter de tekst en de `brutaal_*`-profielen werden nooit gekozen.
- Nieuw: `brugs_filter.py`, `brugs_regels.json`, `brugs_sjablonen.json`; debug-commando's `brugs aan/uit/status` + hulptekst in help debug. Standaard UIT, stand in `data/brugs_modus.json`.
- Aangesloten met eigen `sjabloon_naam` (`..._brugs`), zodat de leerstatistieken apart blijven: response_engine, response_pipeline, conversation_engine, wikipedia_teacher, intent_router (bedankt), afwezigheid, session_watcher (pauze), fallback_reflectie (bij moe/alleen/bang/ziek bewust zacht).
- Stemmingen in `tone_engine.py` (+ 4 profielen in `style_profiles.json`); `bravoure >= 0.65` maakt van "neutraal" nu "brutaal".
- Traits: impulsivity 0.32 -> 0.42, expressiveness 0.32 -> 0.5, reactivity 0.31 -> 0.42.
- Bewust niet: korte antwoorden als standaard. Nog zonder Brugse zinnen: weer, schaken, emergence, body_state, profiel-match.
- Tests: `test_brugs_filter.py` (18), `test_brugs_sjablonen.py` (68), `test_stemmingen.py` (9). Suite op de server: 5368 geslaagd, 1 overgeslagen.

## 22 nov 2026 — Sentinel rond inhoud, lek in `_brugs()` gedicht

- `response_engine.generate()` wikkelt nu ook `entity`, `parent` en `associatie` in `⟦ ⟧`, niet enkel `definition`. De entity blijft daarbuiten ongemoeid omdat hij ook naar `_sterkste_associatie()` en de topic-naam `definitie_<entity>` gaat — anders breken de geleerde Layer 2-patronen.
- **Lek gedicht:** `expression_injector._brugs()` gaf de tekst ongewijzigd terug zodra de `brugs_filter`-module ontbrak, waardoor `⟦ ⟧` letterlijk in het antwoord kon belanden. De strip staat nu buiten die early return.
- `data/brugs_modus.json` uit de index gehaald en in `.gitignore`, naast `data/interactions.jsonl`.
- Tests: `tests/test_sentinel_inhoud.py` (8: definitie, entity, parent, onbekend, associatie, strip zonder filter-module, dat de entity als variabele schoon blijft voor de Layer 2-topicnaam, en een controle-test op de sjablonen zelf) en één lek-test in `test_expression_injector_uitroep.py`. Alle varianten van definitie, met_associatie, is_a_fallback en onbekend noemen nu `{entity}` — gewoon én Brugs — zodat de entity-tests weer vrij mogen loten; vijf runs op rij groen. De controle-test gaat elke variant af en faalt meteen bij invoer, in plaats van 's nachts op een willekeurige variant. Tegenproef: zonder de `⟦⟧`-regel in `_BESCHERMD` valt de associatie-/definitietest om op "een goe voertuig", de rest blijft groen. Suite: 5382 geslaagd, 1 overgeslagen.
- Sjabloonkeuze gebundeld: `BrugsFilter.kies()` beslist nu of een Brugse of een gewone variantenlijst gebruikt wordt, inclusief de `_brugs`-naamsuffix voor de leerstatistieken. Zeven plekken in zeven bestanden deden dat elk apart: drie kopieën van `_brugs_of_gewoon` en vier inline blokken (wikipedia_teacher, afwezigheid, response_engine, intent_router). `kies_brugs_of_gewoon()` in variant_kiezer.py doet enkel de opzoeking en valt terug op de gewone lijst als de module of haar `kies()` ontbreekt. Live getest met "brugs aan" en "brugs uit": Brugse zinnen op groet, bedankje, definitie, associatie, wiki en activiteit-observatie, `..._brugs`-namen in het logboek, nergens ⟦ ⟧ in de uitvoer. Suite groen, 1 overgeslagen.

## 27 nov 2026 — Kennisgraaf zonder namen en `handlers debug`
- `modules/knowledge/graph_render_3d.py`: de namen boven de bolletjes zijn standaard verborgen. Alleen het aangeklikte woord toont zijn naam; het vakje "alle namen tonen" brengt ze terug. De naam bij de muis (tooltip), het paneel, zoeken en het pad bleven ongewijzigd. Twee regels in `welkeLabels()`.
- Nieuw: `modules/debug/handler_overzicht.py` en het debug-commando `handlers debug` (in `debug_commands.py`, plus een regel in `help/topics/debug.py`). Telt wat de EventBus echt bijhoudt in `_subscribers`: unieke handlers, abonnementen, events, handlers op `*`, en de top 15 bestanden. Gemeten op 27 november 2026: 121 handlers, 147 abonnementen, 100 events, 5 op `*`, 68 geladen modules, 47 bestanden met minstens 1 handler. Een telling met grep (125) kwam er dicht bij, maar telt abonnementen in lussen niet.
- Tests: `tests/test_handler_overzicht.py` (15). Suite: 5450 verzameld, 5449 geslaagd, 1 overgeslagen.
- Les: tel handlers uit de draaiende bus, niet uit de code. Daarna is punt 79 (live brein-weergave) in `nova_state.md` uitgewerkt.

### Tracer (punt 79, stap 1 en 2)
- Nieuw `core/tracer.py`: meet welke handler wanneer draait en hoe lang. Standaard UIT, slaat nooit Kevins tekst op, alleen namen, tijden en aantallen. Een `chat_message` start een "keten": alles daarbinnen is "antwoord op Kevin" (fel), de rest is achtergrondwerk (dof).
- `core/event_bus.py`: `_roep_aan` meet als de tracer aan staat; `publish` start de keten; nieuwe `bus.trace(naam)`.
- Nieuw `modules/debug/trace_overzicht.py` en commando's `trace aan|uit|status|leeg|laatste [n]` en `handlers dekking`; `handlers debug` toont alle handlers per module.
- Fix `core/module_loader.py`: `context_manager` werd dubbel geladen (zelfde soort bug als variant_feedback_logger en emergence_engine). Na de fix: 120 handlers (was 121), 145 subscriptions (was 147).
- Nieuw `core/trace_punten.py`: aanroepen die NIET via de EventBus lopen (achtergrondlussen in main.py, router -> `response_engine.generate`) worden omhuld zodat ze zichtbaar zijn in de tracer. Doet niets als de tracer uit staat.
- Tracer-records hebben nu `start_t` (starttijd), nodig om flitsen in de juiste volgorde te tekenen.
- Tests: `tests/test_tracer.py` (29), `tests/test_handler_overzicht.py` (15), `tests/test_trace_punten.py` (20, o.a. een controle dat elke aanroep in `achtergrond_loop` en `snelle_activiteit_loop` in de lijst staat: voeg je er later een toe zonder hem te registreren, dan wordt die test rood).

## 28 nov 2026 — Cyclus-module: maandstonden en cyclus van Fleur (`modules/time/cyclus.py`)
- Aanleiding: Kevin wil Fleur's maandstonden bijhouden, meldingen krijgen en weten in welke fase ze ongeveer zit.
- Nieuw: `cyclus.py` (auto-discovery, `data/cyclus.json`, staat niet op GitHub), `help fleur` (`modules/help/topics/fleur.py`, uitbreidbaar met secties).
- Commando's: startdatum noteren (vandaag/gisteren/N dagen geleden/12 november/12/11), einddatum, `ze is nog niet ongesteld` (morgen opnieuw vragen), verwachte datum, fase/vruchtbaarheid, `cyclus overzicht`, laatste ongedaan, `melding N dagen vooraf`, vruchtbaarheidsmelding aan/uit (standaard uit).
- Leren = statistiek, geen ML: gewogen gemiddelde van de laatste 6 cycli (nieuwste zwaarst), kortste/langste, gemiddelde periodelengte, gemiddelde afwijking van de eigen voorspelling. Minder dan 3 cycli = "grove schatting".
- Fase: kalendermethode, eisprong = verwachte start min 14 dagen, vruchtbaar venster = 5 dagen ervoor tot 1 dag erna. Schatting, geen meting, geen anticonceptie; Nova zegt dat zelf.
- Meldingen: achtergrondthread elke 5 min, enkel 08:00-21:00, via `layer4_response` (dus door de stijlfilter en dan door ntfy naar de gsm). Vooraf (standaard 2 dagen), op de dag, elke dag te laat tot 14 dagen. Wat gemeld is staat in het bestand, een herstart herhaalt niks.
- `intent_router.detect_cyclus()` staat VOOR `_route_herschrijf` (zodat "ze" niet herschreven wordt) en stuurt bewust geen topic-event (geen patronen over gezondheidsinfo in Layer 2/7).
- Tests: `test_cyclus.py` (101), `test_cyclus_router.py` (11), `test_help_fleur.py` (20, controleert dat elk voorbeeldcommando echt herkend wordt). Suite op de server: 5655 geslaagd, 1 overgeslagen.
- Live bevestigd (28 nov 2026): startdatum noteren, `cyclus overzicht`, `help fleur`, vruchtbaarheidsmelding aan.
- Open: meldingen komen met de Brugse stijl en emoji op de gsm; zakelijke versie rechtstreeks via ntfy is mogelijk. Meer Fleur-onderdelen komen als sectie in `fleur.py`.

## 28 nov 2026 — Punt 79: live brein-weergave (modules, functies, bestanden, toestand, concepten)

Kevins wens: in de live graaf zien hoe Nova's modules en functies werken, als een sciencefictionfilm. Gebouwd en getest op één dag. Puur symbolisch (tellen, tijd meten, doorgeven), geen ML.

**Gemeten voor het ontwerp (27 november):** met `handlers debug`: 121 unieke handlers in 147 abonnementen op 100 events, 5 handlers op `*`, 68 geladen modules, 47 bestanden met minstens 1 handler (de drukste: `chat` 24, `chess_engine` 8, `case_herinnering` 7). **In rust** doet Nova ongeveer 40 stappen per minuut (vooral Kevins pc-activiteit die wordt opgeslagen), bij een vraag meer dan 100: Nova is gewoon reactief (zie punt 80).

**Server en kern:**
- `core/tracer.py`: uit-knop, keten per antwoord op Kevin (fel) tegenover achtergrondwerk (zacht), eigen tijd per stap, "van" (wie riep wie aan, per thread), `sub_modules`, `begrip()` (aangeraakt concept, alleen een nummer, niet in het logboek) en `bekeken()` (een bestand gelezen of een module gecontroleerd).
- `core/trace_punten.py`: lijst `TRACE_PUNTEN` met functies die niet via de bus lopen (achtergrondlussen in `main.py`, threads van modules, router) plus alle `_stap_*` van de zelftest.
- `core/trace_router.py`: omhult automatisch alle publieke functies van alle geladen modules, ook modules die alleen bij de bus geregistreerd zijn (`personality`, `emotion`) en objecten die in een module verstopt zitten (`tone_engine`, `behavior_modifiers`, `state_store`, `thresholds`). Nieuwe modules doen na een herstart vanzelf mee.
- `core/trace_bestanden.py`: alle `.json`- en `.jsonl`-bestanden onder het project (zonder uitzonderingen) worden elke 2 seconden gecontroleerd op grootte of tijd (nooit de inhoud) en krijgen een geel vierkantje dat flitst. Eigenaar van een bestand (een GOK): module die de naam het vaakst noemt; anders een module uit dezelfde map; vaste regel: alles in `backups/` hoort bij `memory` (`core/memory.py`, `backup_data()`). Ook `bouw_bandenkaart` (modules die elkaar bij naam noemen).
- `core/trace_toestand.py`: de toestand van `emotion` en `personality` als langzame ring (alleen getallen en ja/nee en veldnamen, nooit tekst of tijdstippen); een module kan zelf kiezen via `brein_toestand()`.
- `core/trace_concepten.py`: het concepten-eiland. De graaf en de groepen komen van dezelfde functies als de 3D-graph (`graph_data`); er gaat alleen een NUMMER per concept naar de pagina. Haakjes op de ConceptStore en de engines in `semantic` (`sense_engine`, `relation_engine`, `reasoning_engine`, `teach_engine`) melden elke aanraking; nieuwe concepten en relaties verschijnen elke 5 seconden live.
- `modules/network/brein_stream.py`: live kanaal (gewone SSE, token, poort 8770, tracer alleen aan zolang iemand kijkt), `/topologie` (modules, events, functies, bestanden, banden, eiland, bruggen), `/begrip?i=` (naam van een concept, alleen na tikken, met token), `_StilleServer` (verbroken browserverbindingen geven geen foutmelding meer in de console).
- `modules/diagnose/zelftest.py`: `check_data(project_root, bij_bestand=None)` en `_meld_bekeken()`; de zelftest laat zien welke bestanden hij leest en welke modules hij vergelijkt.
- Commando's: `trace aan|uit|status|leeg|laatste|antwoord`, `handlers dekking`, `brein status|link`.

**Pagina (`modules/network/brein_pagina.html`):**
- 3D, krachtenmodel zoals de concepten-graph (afstoten, gemeten aanroepen trekken sterk, gok-lijnen zwak, bestand bij zijn module); bolletjes vast te pakken en te verslepen.
- Elke module een kleine wolk van zijn functies (zonder namen), direct vol bij het openen; flits per functie, fel bij een antwoord op Kevin.
- Gele vierkantjes voor bestanden, toestandsring voor identity-modules, paarse bruggen naar het concepten-eiland, lichtstraal van module naar aangeraakt concept, buren lichten zwak mee (versiering, niet gemeten).
- Zoomen naar de cursor, draaien om het midden tussen de twee eilanden, shift+sleep of rechtermuisknop om te verschuiven, dubbel tikken op een bolletje om daaromheen te draaien, tikken op een concept toont de naam.
- Toetsen: `l` luisteraars, `m` lijnen tussen modules, `b` bestanden, `g` gok-lijnen, `t` toestand, `c` concepten, `n` namen, `r` autodraaien, `o` terug, `f` scherm, `h` verbergen.

**Tests:** `tests/test_tracer.py`, `tests/test_trace_punten.py` (ook: elke aanroep in de lussen van `main.py` en elke zelftest-stap staat in de lijst), `tests/test_trace_router.py`, `tests/test_brein_stream.py`, `tests/test_brein_verbindingen.py`, `tests/test_trace_toestand.py`, `tests/test_brein_eiland.py`, `tests/test_zelftest_bekeken.py`. Volledige suite op de server na de laatste bestanden (28 november 2026): 5905 geslaagd, 1 overgeslagen, 0 mislukt.

**Eerlijke grenzen:** zie punt 79 in `nova_state.md`.

## 29 nov 2026 — Punt 79, vervolg: events, verstuurde events, beslissingen en plaatsing

Gebouwd op de live breinpagina (poort 8770). Alles blijft PUUR SYMBOLISCH: alleen namen van code, aantallen, tijden en ja/nee gaan naar de pagina, nooit de inhoud van een bericht.

- **Eventwolk** rond de EventBus (standaard aan, toets `e`): een bolletje per event, dunne lijnen bus -> event -> luisterende modules, tikken op een event toont de luisteraars. De route bus -> event -> module is een tekening: de bus roept de handler rechtstreeks aan.
- **Fix `hubS`**: de gele EventBus-bol stond in het draaipunt in plaats van in het midden van de modules. Hij wordt nu apart geprojecteerd, dus hij staat weer op de goede plek.
- **Verstuurde events (module -> EventBus)**: `core/tracer.py` heeft `publicatie()` met eigen luisteraars (`voeg_publicatie_toe`/`verwijder_publicatie`), `EventBus.publish()` meldt elke publicatie met 1 regel, `brein_stream.py` stuurt `{"s":"p"}` door (afgeremd tot 1 per 0,15 s per module en event) en de pagina tekent een gele puls module -> event -> bus. De afzender wordt gevonden via de aanroepstapel, ook vanuit een eigen thread. Is de aanroeper geen geladen module, dan wordt het event overgeslagen.
- **client_bridge**: publiceert zelf alleen bij verbinden en verbreken, `layer4_response` en een verandering van activiteitslabel. Elk binnenkomend laptopbericht laat de module nu kort oplichten via `_meld_binnengekomen()` (geen event op de bus, alleen een seintje aan de tracer; zonder kijker doet het niets).
- **Beslissingen en gedachten** (`core/trace_router.py`): elke functie die begint met een keuze- of denkwoord (`BESLIS_PREFIXEN`: kies, beslis, bepaal, redeneer, infer, evalueer, selecteer, classific, resolve, score, rank, weeg, herken, match), ook een privé-functie in elke module, wordt omhuld en krijgt een `treffer`. Een uitkomst die niet leeg of onwaar is licht de module en het functiebolletje op tot FEL (geen ring). Nieuwe functies met zo'n naam doen na een herstart vanzelf mee.
- **Plaatsing en gevoel**: de concepten liggen naast de modules en een stuk hoger (`EILAND_HOOGTE`); elke brug eindigt op een eigen plek in het concepten-eiland (afgeleid van de modulenaam, dus een tekenkeuze en geen echte koppeling); flitsen zachter via `FEL`; automatisch draaien langzamer (0,0003) en minder gekanteld (`pitch` 0,1).
- **Beslissing**: `brein_toestand()` voor `microlearning` en `tone_engine` wordt niet gebouwd. Het doel is een hersenscan (wat licht op bij een gebeurtenis), geen weergave van interne getallen.
- **Tests**: nieuw `tests/test_publicatie.py` (9 tests) en 1 test erbij in `tests/test_trace_router.py`. Suite groen (commit f7500d5); de teller staat in de entry van 2 december, want die loopt door het body-werk op.
- **Eerlijke grenzen**: lijnen alleen binnen dezelfde thread; bestandseigenaar, gok-lijnen en bruggen zijn gokken op de broncode; "aangeraakt" betekent niet "Nova denkt eraan"; de gloed bij de buren van een concept is versiering; de beslissingen zijn gebaseerd op functienamen, dus een keuze in een functie met een andere naam zie je alleen als gewone flits.
- **Kleur voor losse concepten**: krijgt een concept zonder groep (grijs) een nieuwe lijn naar een concept met een groep, dan neemt het de groep over die het vaakst bij zijn buren voorkomt (bij gelijke stand de laagste). `ConceptenEiland.ververs()` geeft die wijzigingen mee als `"w": [nummer, groep, ...]`, `brein_stream.py` stuurt ze als `cw` door (alleen nummers) en de pagina past `eiland.groep` aan en maakt de kleurlijstjes opnieuw. Twee losse concepten die alleen aan elkaar gelinkt worden blijven grijs. Een concept dat al in een groep zat blijft daar; de echte groepen worden pas opnieuw berekend bij een herstart van Nova. Tests: 2 erbij in `tests/test_brein_eiland.py`.
- **Rechte lijnen**: de lijnen tussen modules en de bruggen naar het eiland zijn niet meer gebogen (`quadraticCurveTo` vervangen door `lineTo`), het reizende lichtpuntje loopt mee in een rechte lijn. Alle andere lijnen waren al recht. Nadeel: een brug die door het midden van de modules loopt kan over de EventBus of een module heen liggen.
- **Losse concepten bewust verspreid**: een voorstel om concepten zonder lijnen dichter bij het midden te houden (compactere wolk) is NIET gebouwd. Zo blijven losse concepten en kleine groepjes beter te volgen en te zien.
- **Gevolgd op GitHub** (laatste controle 29 nov 2026, commit "concepts update 7"): alle punt-79-bestanden komen overeen met wat hier staat. Eigen instellingen van Kevin op de pagina: `FEL` 0,4; `EILAND_HOOGTE` -2,5; `pitch` 0,1; `CAMERA` 5; draaisnelheid 0,0003.
- **Rustiger uiterlijk modules-wolk (30 nov 2026)**: alle lijnen (module-lijnen, bruggen, sterlijnen van de EventBus, gok-lijnen en bestandsdraadjes) hebben nu dezelfde zachte tint (`hsla(210, 50%, 68%)`, zoals de lijnen in de concepten-wolk), zijn dun en gelijk in sterkte (niet meer afhankelijk van hoe vaak een module een andere aanroept) en worden alleen bij een flits even dikker. Het reizende lichtpuntje heeft dezelfde tint. De modulebolletjes zijn kleiner (straal 2,6 in plaats van 4,2) en hun gloed bij een flits is kleiner (8 + 34 in plaats van 12 + 50). Niet aangepast: de eventwolk (gele lijnen), toestandsstreepjes, functiebolletjes en bestandsvierkantjes. Nadeel: aan de kleur zie je niet meer welk soort lijn het is.
- **Geen ringen meer (30 nov 2026)**: de uitdijende ringen bij bestanden en bij beslissingen zijn weggehaald. Een bestand licht alleen op; een beslissing of treffer (`r.tr`) licht de module en het functiebolletje op tot `FEL`.
- **Hulpbestanden als bolletjes (2 dec 2026)**: nieuw `core/trace_hulpen.py`. Elk geladen project-bestand dat nog geen bolletje had (bijvoorbeeld `self_query`, `forecast`, `controles`, `graph_data`) krijgt er automatisch een, met de losse functies erin gevolgd (ook privé-functies met een keuzewoord, die een treffer krijgen). De groep is de map. Bestanden die al een bolletje hebben, het meetsysteem zelf (`trace_*`, `tracer`, `event_bus`, `module_loader`, `brein_stream`) en generators blijven buiten beeld. Klassen worden NIET omhuld: dat gold voor het hele programma en verstoorde `test_trace_router` als `main()` in een andere test draaide. Aangeroepen vanuit `main.py` na `installeer_trace_auto`. Gemeten in een testomgeving: 28 extra bestanden en 161 functies. Beperking: bestanden die pas later worden geladen (bijvoorbeeld `concept_hint`, `twijfel_labeler`, `llm_bridge`) krijgen pas een bolletje na een herstart waarbij ze al geladen zijn. Tests: 11 in `tests/test_trace_hulpen.py`.
- **Totalen in de HUD**: onder "signalen/s" staat een regel met het aantal modules, bestanden, functies, events, concepten en relaties die de pagina kent (elke seconde bijgewerkt).
- **Achtergrondmodus (`&kiosk=1` achter de link)**: voor Lively Wallpaper op Windows 11. Alleen het HUD-stukje met de aantallen blijft zichtbaar, bovenaan in het midden; hint en infopaneel zijn verborgen, het canvas reageert niet meer op slepen, zoomen of tikken en toetsen doen niets. De wolken blijven vanzelf draaien. Zonder `&kiosk=1` werkt alles zoals eerst. Het token staat in de link die Lively bewaart; de tracer staat aan zolang de pagina open staat.
- **Zuinige achtergrondmodus (3 dec 2026)**: met `&kiosk=1` tekent de pagina 20 beelden per seconde in plaats van 60 (`KIOSK_FPS`), op de gewone resolutie (`DPR` 1) en zonder de sterlijnen van de EventBus. Dit is bedoeld voor de batterij van de laptop met Lively Wallpaper. Zonder `&kiosk=1` verandert er niets. In Lively kan "pauzeren op batterij" extra helpen.
- **Eiland meteen klaar in de achtergrondmodus (9 dec 2026)**: bij het laden rekent de pagina in de achtergrondmodus het hele concepten-eiland in één keer door (alle 360 stappen en het gelijktrekken), zodat de vorm en de losse concepten er ook zijn als Lively de pagina meteen pauzeert. Eerder bleef het eiland dan in een tussenstadium (een ronde bol zonder losse concepten). Beperking: de pagina doet er bij het openen een seconde of twee langer over.
- **Verversen**: de pagina ontvangt signalen ongeveer 12 keer per seconde, concepten en relaties elke 5 seconden, en herverbindt zichzelf na 2 seconden als de verbinding wegvalt. Nieuwe modules, bestanden en hulpbestanden komen alleen binnen bij (her)verbinden; verdwenen bolletjes blijven staan tot je de pagina herlaadt.

## 30 nov en 2 dec 2026 — Nova's lichaam: fundament tot geoefendheid

### Fase 0 — fundament
- Aanleiding: het lichaam schreef zelf `body_persistent.json` en las `time.time()` rechtstreeks. Elke fase daarna zou tegen drift en testflakiness aanlopen.
- Nieuw: `core/clock.py` (met `FakeClock` en `lokaal_uur()`), `core/state_store.py` (`schema_version`, migraties, debounce max 1 write per 2s, geforceerd bij shutdown), `core/thresholds.py` met `kruist()`.
- `body_persistent.json` gemigreerd naar de store, namespace `body`, 11 sleutels, `laatste_zone` als lege string. Het oude bestand blijft staan als terugrolpad.
- Leespad: `snapshot()` en `state_body`, gedebounced. Body-antwoorden gaan via `response_pipeline` in plaats van rechtstreeks naar `layer4_response`.
- Namen vastgelegd: `comfort` → `comfort_zone` in `body_map.json`; `closeness` en `gesteldheid` gereserveerd.
- `data/` naar `.gitignore`, met alleen `!data/concepts.json` als uitzondering; `data/kleding.json` blijft bewust lokaal.
- Chat-output bleef byte-identiek. Suite groen, `state_body` zichtbaar in het logboek.

### Fase 1 — zelfbewustzijn
- `bekeken` (0–1) in de state: +0.15 per observatie-trigger, −0.035/min, hysterese 0.45/0.35. Actief → `response_style` "kort" via `context_manager._bepaal_response_style()`, niet via de pipeline. Publiceert `bekeken_changed` (leespad, nog geen lezer).
- **Bug:** de laag vuurde nooit. In een live test stond `bloos` op 0.86 terwijl `bekeken.waarde` op 0.0 bleef: de trigger werd gelezen, de waarde niet geschreven. Opgelost en met een test vastgezet.
- `bravoure`-collapse: `bloos` kruist 0.65 terwijl `bravoure > 0.3` → `bravoure` naar 0, `bravoure_instorting`, één korte zin, verder niets die beurt. Hysterese 0.65/0.55.
- Cross-zone reset: nieuwe zone terwijl de vorige `gewend > 1.0` → alle andere zones `gewend *= 0.6`.
- Onderscheid vastgelegd: `bravoure` is houding, `bravoure_boost` is nasleep-brutaliteit van de herstelzin, gelezen door `expression_injector._boost()`. Nooit door elkaar.
- Bloos bij uiterlijkvragen komt uit `identity/self_uiterlijk.py` (0.08 per intiem deel, verhuld boven 0.5, aarzel boven 0.9), niet uit `bekeken`. Die koppeling is er bewust uit.

### Fase 2 — kleding
- `data/kleding.json` (lokaal, niet in git): `{versie, items, toestanden, start, regels, zones}`, laag 1 = buitenkant. `zones` dekt elke node uit `body_map.json`, expliciet leeg waar niets zit; een test vergelijkt die twee sets.
- `modules/body/kleding.py`: `drempel_bonus(zone)` en `demping` per item (hoodie 0.20, short 0.15, shirt 0.10, topje 0.08). `comfort_zone` blijft ongemoeid.
- Vier toestanden: `aan`, `uit`, `verschoven`, `los`. `los` alleen voor de short, `demping` naar 0, de volgende `uit` kost geen eigen handeling. Terug aan is altijd `aan`.
- `topje` en `shirt` in groep `bovenkant`: één aanzetten zet de andere uit.
- Slapen: hoodie, topje en short uit, dan ofwel het shirt aan ofwel alles uit. Geen aparte naakt-vlag.
- Geen beha, geen sokken. Altijd een slipje, zeer laag, als laag onder de short (laag 2, demping 0.05). Slapen nooit met de short: wel met t-shirt en slipje, enkel het slipje, of naakt.
- Templates in `modules/body/kleding_tekst.py`. Live getest: aan, uit, verschuiven en de volgorde-weigering.

### Fase 3 — awareness en gesteldheid
- `laatste_keer` per zone: sessie-actieve zones, "daar ben je net geweest" bij minder dan 3 minuten, als vaste suffix in `_zin()`.
- `gesteldheid`: `koud` uit de `weather`-module, `moe` uit uur en cyclus-energie, `stijf` na lange stilte, met eigen decay en cap 1.0.
- `gesteldheid.moe` boven 0.6 → `response_style` "kort", zelfde hysterese als bij `bekeken`.
- Geen publicatie als `gesteldheid` onveranderd blijft.

### Fase 4 — hormonale laag
- `nova_cyclus` in de namespace `nova_cyclus` van `state.json`, geen apart bestand: `anker` plus `fase_lengtes` met jitter 21–35.
- Fase berekend uit anker plus verstreken dagen, niet uit een teller, dus reboot-veilig. Publiceert `cyclus_fase`, levert alleen modifiers.
- Fleur's `modules/time/cyclus.py` en `data/cyclus.json` blijven strikt van Fleur en voeden Nova's vermoeidheid niet.
- **Bug:** `fase()` roept `dag()` aan en dat roept `_werk_bij()`; omdat `laatste_dag` nog de `__init__`-startwaarde had, startte er een verse cyclus en wandelde `lengte` van 28 weg. De test gaf veertien dagen lang follikel in plaats van ovulatie. `laatste_dag` op 0 gepind in de test en in `test_modifiers_per_fase`.
- Eerlijk: Nova's cyclus heeft geen tekst en geen router-entry, want de gebruiker vraagt er nooit naar.

### Fase 5.1–5.3 — arousal, amplitude, drempels
- `arousal()` afgeleid: gewogen max over `nat` van actieve zones, gedempt door `bloos` en `ervaring`. Niet opgeslagen, geen eigen decay.
- `amplitude()` = `MAX_STAP 0.15` geschaald met `1.4 - 0.6 * ervaring`, met clamping; de nat-stap gebruikt die.
- `spraak_drempel()` en `woord_drempel()`, proportioneel met arousal.
- **Bug:** `MAX_STAP` en `BodyState` ontbraken in de imports van `test_body_state.py`, 26 tests rood. Beide teruggezet.
- **Bug (review):** `_fragment()` was dichtgetimmerd tot `get(zone, GENERIEK_FRAGMENT)`, waardoor de zone-eigen tekst nooit meer kon winnen. Hersteld.
- **Bug (review):** arousal werd ná de aanraking gelezen en was dus een echo van de stap. Nu ervoor gelezen en als parameter doorgegeven aan `_zin()` en `snapshot()`.
- **Bug (review):** de 0.35-vloer in `spraak_drempel()` was dode code omdat 0.6 × arousal nooit 1 haalt. `max()` weg; de test die niets bewees is vervangen door een die de grens echt raakt.

### Fase 5.4 — climax
- `type == "climax"` is een waarde van `intent_body`, geen nieuw event.
- Toetst op `nat > NAT_CLIMAX (0.75)`, niet op arousal: arousal is gedempt door `bloos` en `ervaring` (0.95 × 0.75 = 0.7125, en met ervaring zakt dat naar 0.57), dus een drempel op arousal was onbereikbaar. `nat` wordt niet gedempt.
- Nat-dip naar 0.25, cooldown per zone van 480 s, overgevoeligheid die over de cooldown wegzakt.
- Pijn blokkeert pas boven 0.6; een verse scheut van 0.3 blokkeert niet, want juist de stevige aanraking haalt de grens.
- `laatste_climax_ts` is een dict per zone, met migratie van de oude float.
- **Bug:** de eerste opzet toetste op `arousal > 0.75` en was per definitie onbereikbaar; daarna op `nat`, en de drempel zakte van 0.85 naar 0.75.
- Eerlijk: nog nooit in een sessie gehoord. Of 0.75 klopt, en of de overgevoeligheid voelbaar is zonder onbruikbaar te worden, is open.

### Fase 5.5 — teksten naar `body_tekst.py`
- `ZONE_FRAGMENT`, `GENERIEK_FRAGMENT`, `EUFEEM`, `INSTORTING` en de `bak` verhuisd naar `modules/body/body_tekst.py` als pure data, met `fragment()`, `instorting()` en `kies()`.
- `kies()` zonder herhaling en met fallback; de selectielogica blijft in `body_state`.
- Bestandsnaam `body_tekst.py` en niet `seks_tekst.py`, omdat claude.ai over de samentrekking struikelt.
- **Bug:** een lokale `tekst_in` terwijl regel 397 nog `tekst` gebruikte, 34 tests rood.
- **Bug:** de woordtest was niet deterministisch; seed 3 gaf een zin zonder `{z}`. `random.choice` wordt nu via monkeypatch geforceerd, waarvoor `body_tekst.py` van `from random import choice` naar `import random` moest.

### Fase 5.6 — geoefendheid
- `gewend`-register boven 0.4 vervangt de klasse `ontmaagd`: korter, vlakker, zonder "Oh.".
- `GEWEND_MAX 3.0` als plafond, tragere decay, sessieherstel vóór de herstelzin zodat de halvering niet overschreven wordt.
- `ervaring` met vloer 0.6: geoefendheid leer je niet af. De drempel schuift mee met `ervaring * 0.15`.
- Per zone, dus een nieuwe zone is altijd opnieuw onwennig.
- **Bug:** de sessie-restore overschreef de halving van de herstelzin. Restore staat nu boven de herstelzin.
- **Bug:** het register had geen plafond en de `gewend`-rijen waren het zonewoord kwijt.
- **Bug:** `test_instorting_herwapent` faalde na de tragere decay. De test wist nu per ronde `gewend`, zodat hij weer over de bravoure-hysterese gaat, plus een tweede test zonder wipe.

**Volgorde:** 5.6 vóór 6.1, omdat 6.2 op `ervaring` leunt en die decay eerst moest kloppen.

Volledige suite: 6059 groen, 1 skip. Pyflakes-baseline 73, nul in de nieuwe code.

## 3 december 2026

- **state: één gedeelde store per pad.** Zes body-modules hadden elk een eigen `_STORES` op hetzelfde `data/state.json`, elk met een volledige kopie van het hele bestand in het geheugen, elk schrijvend met `json.dump` van alles. Wie het laatst schreef won en wiste wat de ander schreef. Symptoom: `anker` van de cyclus stond na een herstart enkele seconden leeg in het bestand en werd daarna opnieuw geloot, waardoor de fase willekeurig verschoof. Nieuw `core/state_store.STORES` + `gedeelde_store(pad)`; de zes modules verwijzen ernaar en houden `_STORES` als alias zodat de testfixtures de cache blijven legen.
- **cyclus: het anker blijft staan.** `laatste_datum` erbij; een nieuwe cyclus telt alleen als de dag gezakt is én de kalender opgeschoven. Zet de klok terug of staat het anker in de toekomst, dan wandelt de lengte niet meer mee. De seed zet `laatste_dag` op 0 en `laatste_datum` leeg zodat een verse start geen nep-wikkel geeft. Live bevestigd: anker gelijk over twee herstarts.
- **clock: lokale dag.** `lokaal_datum()` naast `lokaal_uur()`, met ZoneInfo Europe/Brussels. `time.localtime` en `date.fromtimestamp` volgden de UTC-container, dus de dagrem op comfort en de cyclusdag versprongen om 01:00 of 02:00 plaatselijke tijd. `clock` wordt nu in `nova_cyclus` echt gebruikt; de ongebruikte `import time` in `body_state` is weg.
- **body 6.1 `comfort_zone`**: persistent per zone, +0.02 per positieve aanraking, plafond op de helft van de resterende afstand tot 1.0, rem van 0.10 per zone per dag, 0.01/dag verval dat op de startwaarde uit `body_map` stopt. Lage comfort maakt de bloosfactor kleiner en de pijndrempel lager; beide schuiven nu mee.
- **body 6.2 `nieuwsgierigheid`**: hoog bij een onbekende zone, 0.15 eraf per aanraking, herstel 0.10/dag, plafond 0.7, en boven `ervaring` 0.5 halveert de stijging. De 0.4-tak is alleen voor een oud state-bestand zonder waarde en de test heet nu ook zo.
- **kleding: slipje.** Nieuw item, laag 2 onder de short, demping 0.05, op `venusheuvel`, `vulva`, `clitoris`, `vagina`, `schaambeen` en `billen_onder`. Slapen nooit met de short: wel met t-shirt en slipje, enkel het slipje, of naakt. De regel "nooit slip" uit de entry van 2 december vervalt daarmee.
- Volledige suite: 6086 groen, 1 skip. Pyflakes stil op de gewijzigde bestanden.
- **body 6.3 `initiatief`**: voorstel met checkvraag als ze benieuwder is dan vertrouwd, de arousal tussen 0.2 en 0.7 zit, er 180 s verstreken zijn, de zone al eens aangeraakt is en `can_interrupt()` waar is. Teksten in `body_tekst.INITIATIEF`; `response_pipeline` zet ze als eigen bron `initiatief` op de bus.
- **body 6.4 grens-rem**: stop, nee, wacht, te veel en au breken meteen af met een remvenster van 120–300 s, halve nat-stap en een remzin; nooit een gewone zin, een climax uitgezonderd.
- **body 6.5 harde grenzen**: rectum diep onder ervaring 0.20 en anus_rand diep onder 0.10, gecheckt vóór de klasse en vóór comfort. Een grens blokkeert ervaring en de maagd-vlag.
- **initiatief fail-closed**: geen `context_manager` of een fout in `can_interrupt()` betekent geen voorstel, in plaats van doorrijden.
- **snapshot draagt `arousal_actueel`** naast `arousal`, zodat een lezer de aanleiding en de toestand apart ziet.
- **`data/` blijft buiten git.** `body_map.json` en `kleding.json` gaan bewust niet mee, ook niet als uitzondering in `.gitignore`; alleen `concepts.json` en de overzichtsgraaf staan er. De databestandtest slaat op GitHub daarom over en is een lokale controle. Backups lopen via Unraid.
- **body 7 aftercare**: vervangt de herstelzin. Grap, dan een venster van 3–20 min met stil, afwerend en nazinderen, dan gewoon. Duur en afwerende stand zakken met `ervaring_max`, geen voorstel tijdens het venster, en bij het sluiten één keer de halvering van `gewend` met lege `telling`.
- **8.1 echo** — De emotielaag had vier triggers en geen uitweg naar het lichaam. Toegevoegd als eenmalig duwtje op `bloos` of `nat`, met verval 0.01/min en cap 0.4. De eerste versie telde op en bleef een kwartier op elke aanraking meewegen; nu wordt de echo pas verbruikt door de aanraking die hem kan toepassen — een nat-echo op een been blijft staan — en is het verval alleen nog een timeout. De nat-echo telt enkel op zones waar nat bestaat, en `ECHO_NAT_FACTOR` 5.0 zet nat op dezelfde schaal als bloos. Tests: vervanging, verbruik, cap, nat-zones, geen resttoestand.
- **8.2 modulator** — Vier losse drempels zegden niets over de stand van het hele lichaam. `MODI` zet vier standen neer met eerste treffer die wint en `vlak` als fallback; de modus wordt alleen bij een aanraking herrekend en publiceert `modus_changed` met oud en nieuw. Minimumduur 120 s behalve naar `overprikkeld`, zodat de toon niet fladdert. `MODUS_VAST` remt het initiatief; in de eerste opzet blokkeerde ook `terughoudend`, maar één aanraking op een nieuwe zone zet bloos al op 0.75 en dan zou ze nooit meer iets voorstellen — verlegenheid is geen stilte, dus enkel `overprikkeld` blokkeert. Tests: elke modus, de minimumduur, de uitzondering en de rem.
- **8.3 appraisal** — Elke trigger woog even zwaar, of het compliment nu over haar haar ging of over code die ze schreef. `_BETEKENIS_WOORDEN` leidt nu eerst een betekenis af (uiterlijk, prestatie, inzet, eigen_fout, omgeving), en `mood_shifts` draagt per trigger factoren; zonder treffer of zonder sleutel blijft het 1.0 en het geheel is op 0.5–1.5 geklemd. Het gewicht schaalt intensiteit, overstimulatie en energie, niet de reactie. Tests: uiterlijk zwaarder dan prestatie, onbekende betekenis weegt gewoon, woordtabel met en zonder treffer.
- **8.4 gemengde emoties** — Eén modus per beurt maakte van elke toestand een vlak vakje. `PAREN` laat twee emoties samen bestaan uit een gesloten lijst, met de eerste als winnaar; `PAAR_MODUS` laat de winnaar het vakje bezetten zodat `modus` één string blijft en `MODUS_VAST` blijft werken. Geen paar bij `overprikkeld`, en de duurcontrole van 8.2 geldt ook voor het paar. Tests: winnaar zet de modus, eerste treffer wint, geen paar bij overprikkeld, paar valt weg, snapshot draagt het paar. De tweede helft kleurt nu de stilte: bij zenuwachtig of onzeker komen aarzelteksten in plaats van de gewone fragmenten.
- **9 vitals** — Er was geen enkele lichaamsuitlezing. Ademhaling en hartslag komen nu als afgeleide uit `arousal` en `bloos`, via `brein_toestand()` naar de brein-pagina, verborgen in de achtergrondmodus. De eerste opzet zocht op de modulenaam en vond niets; nu zoekt de pagina op het veld zelf. Tests: alleen cijfers, hartslag boven ademhaling, stijgt met arousal.
- **9 closeness** — Alleen woorden, nooit aanwezigheid. `_FEEDBACK_OP` en `_FEEDBACK_NEER` uitgebreid met complimenten en verzachters; complimenten in `_COMPLIMENT_VOL` en `_COMPLIMENT_KORT`, waarbij de korte vorm alleen telt met een tweede persoon erbij (anders is "wat een mooie dag" ook een compliment). Een verzachter of versterker naast een aanraking komt via `detect_body()` met `stil`: de as verschuift, maar er komt geen tweede bubbel bovenop de aanrakingszin. Feedback draagt `bron="feedback"`, dat `awareness.py` overslaat. De emotie zelf blijft van microlearning komen (`waardering` met `betekenis`), zodat één compliment niet dubbel weegt. Tests: `tests/test_body_complimenten.py` (15). Suite: 6236 groen, 1 overgeslagen.

### Kledingvraag, slipje, kutje, complimenten, stiltes en vitals (2026-12-06)
Oorzaak: de live ronde van fase 0 tot 8 legde vier gaten bloot. 'Wat draag je' viel op de fallback, 'slipje' en 'kutje' stonden in geen enkele zone, en 'ik vind je mooi' gaf een preference zonder waardering. De emotie-trigger bereikte het lichaam nooit omdat de engine zelf niets publiceert.
Fix: detect_kledingvraag met eigen intent vooraan in de router, ZONE_WOORDEN uitgebreid, een eigen tak voor de lege kledingstaat met lidwoorden in de opsomming, strikte complimenttrefwoorden voor het model met _BREDE_WAARDERING die een tweede persoon eist, en publicatie van emotion_trigger met bron 'engine' vanuit response_pipeline en microlearning tegen de lus. Het paar kreeg aarzelteksten bij zenuwachtig of onzeker. Vitals kwamen er als afgeleide velden op de brein-pagina, verborgen in kioskmodus, met een haak die op het veld zoekt in plaats van op de modulenaam.
Tests: test_chat_kledingvraag, test_intent_router_kleding, test_body_tekst, test_emotion_engine_last_trigger, test_microlearning_emotion_koppeling. Suite 6202 groen.
Live: draagvraag, slipje, kutje en het compliment antwoorden alle vier; de vitals bewegen mee op de volledige pagina.

### Vitals uit één helper (2026-12-06)
Oorzaak: dezelfde ademhalings- en hartslagformule stond twee keer in body_state.py, in brein_toestand() én in snapshot(). Een latere aanpassing moest dus op twee plaatsen.
Fix: _vitals(arousal, bloos) als enige plek met de formule; brein_toestand() en snapshot() putten er beide uit. De vitals blijven de actuele arousal volgen, ook wanneer snapshot() een oude arousal meekrijgt.
Tests: geen nieuwe; bestaande dekking op snapshot en brein_toestand blijft groen. Suite 6202 groen.

## 6 dec 2026 — Fleur: kalender met reden en stemming, en koppelingen
- Nieuw: `modules/time/fleur_kalender.py` volledig uitgebreid. Naast "wie begon" en soort nu ook reden bij niet doorgegaan ("fleur niet gedaan want moe"), stemming van Fleur, `fleur inzichten` (weekdag, dagdeel, wie, redenen, stemming, cyclusfase) en `fleur tip` (pas bij minstens 30 logs, en minstens 5 per vak). 100% symbolisch: tellen en vergelijken, geen ML.
- Herkenning: "gevraagd/vroeg erom" telt als "Fleur begon"; "rugje/rugwrijven" zijn alias voor rug.
- Fix (`cyclus.py`): `registreer_einde` hing een einddatum aan de laatste periode, ook als die datum bij een oudere periode hoorde. Nu wordt de laatste periode gekozen waarvan de start voor de einddatum ligt.
- Guard: `verwerk_zin` in `cyclus.py` laat kalenderzinnen met rust, zodat ze niet als cyclus-commando worden gelezen.
- Koppeling ochtendbericht: `cyclus.ochtend_zin()` en `weather.py` (`_voeg_cyclus_toe`) voegen een regel over Fleur's cyclus toe aan het ochtendbericht, als er iets te melden is. `controleer()` kreeg `verstuur` en `negeer_uren`.
- Koppeling zelftest: nieuw `modules/diagnose/controles_fleur.py` en zelftest-stap `fleur` (in snel/volledig/alles). Controleert of de modules laden, of `cyclus.json` en `fleur_kalender.json` geldig zijn, en of de privé-bestanden in `.gitignore` staan. `core/trace_punten.py` kreeg `_stap_fleur`.
- Koppeling semantic: "maandstonden" en "ongesteld" als concepten, "menstruatie" kreeg `synonym` naar "maandstonden" (handmatig in `data/concepts.json`).
- Router: `intent_router.py` toont nu ook een blauwe `→`-pijl voor Fleur, `teach`, `example`, `weerleg`, `onthoud sense` en `onthoud:/vergeet:`; die ontbraken. De rest van de keten had ze al.
- Privacy: logs en `uncertain`-bestanden uit git (`.gitignore` + `git rm --cached`, commit 7e70fcf). Een privé-filter voor leerlogs is bewust NIET gebouwd (Kevin wilde dat niet).
- Help: `help fleur` bijgewerkt (reden, stemming, tip).
- Tests: `test_fleur_kalender_reden.py`, `test_cyclus_ochtend.py` (9), `test_zelftest_fleur.py` (21), uitbreiding `test_cyclus.py`. Totaal 6200 geslaagd, 1 overgeslagen.
- Les: een zoek/vervang die een bestaande methode vervangt in plaats van eraan toe te voegen (`_stap_docs` verdween) gaf 49 rode tests, allemaal door één oorzaak. Check altijd of de oude regels nog staan.
- Nog open: geschiedenis van de repo opschonen (`git filter-repo`) en de repo op private zetten.

## 📖 `modules/body/verhaal.py` — lichamelijk verhaal-geheugen (Fase 10, 7 december 2026)

**Probleem dat dit oplost:** gebeurtenissen op haar lichaam waren na de beurt weg. Er was geen enkele plek waar "dit is er gebeurd" bleef staan, dus ook niets om later op terug te komen.

**Wat er staat:** `data/verhaal.jsonl`, append-only, één regel per betekenisvolle gebeurtenis. Alleen wat een tag heeft komt erin — de tag is het filter, niet een extra veld. Tags: `climax`, `grens`, `instorting`, `eerste_keer`, `kleding`, `aftercare`. Dagcap 20, met een teller `overgeslagen` per dag in plaats van stilzwijgend weggooien. Geen sessie-einde (Nova draait 24/7): de afsluitende regel van gisteren komt bij de eerste `intent_body` na middernacht, en alleen als gisteren minstens twee regels had. `herhaling()` brengt een frequente tag terug bij een aanraking: minstens 3 keer in 14 dagen, 7 dagen rust per tag, alleen tussen 09:00 en 21:00, via `verhaal_herinnering` met eigen bron. Nooit opruimen.

**Vastgelegd na live testen, alle vier echte fouten:**
- `module.TAGS` bestond niet op de instantie; de debug-commando's gebruiken nu de modulenamen.
- `on_kleding` las `stand`, terwijl `kleding.py` `items` publiceert. De kleding-tag vuurde nooit.
- `stop` bereikte de body nooit: `detect_body()` herkende geen los remwoord, dus de bestaande rem-tak in `body_state.on_body()` was dode code. `stop`, `wacht`, `au` en `te veel` gaan nu door; `nee` bewust niet, dat is het antwoord op Nova's eigen ja/nee-vragen.
- De rem-tak stuurt de vorige zone mee, waardoor `awareness` er "daar ben je net geweest" bovenop zette. Awareness slaat `klasse == "rem"` nu over.

**Debug:** `verhaal`, `verhaal laatste [n]`, `verhaal vandaag`, `verhaal tags`, `verhaal tag <naam>` — allemaal alleen lezen. **Help:** `help lichaam` (nieuw bestand `topics/lichaam.py`) met een herkenningstest die elke voorbeeldzin door zijn eigen poort haalt, zodat de help-inhoud niet kan afwijken van wat de router doet.

**Tests:** `test_verhaal.py` (17), `test_help_lichaam.py` (4), `test_help_lichaam_herkenning.py` (6), `test_body_complimenten.py` (2 nieuw). Suite: 6285 passed, 1 skipped.

**Nog niet live gezien:** de herinnering zelf (vraagt drie gelijke tags over veertien dagen) en de dagafsluiting (vraagt een daggrens). Beide komen vanzelf langs.

**Na review verwerkt, vier punten:**
- Een remsein sluit de dag wel af maar geeft geen herinnering: het `rem`-veld reist mee in `intent_body`, `on_aanraking` kijkt ernaar.
- Een mislukte afsluiting schuift `laatste_dag` niet op, zodat de volgende aanraking het opnieuw probeert. `_schrijf_afsluiting` leest daarvoor zelf het bestand in plaats van via `laatste()`, want die geeft `[]` voor zowel "geen regels" als "onleesbaar" — een leesfout ging eerst als "niets te doen" door en liet de dag toch opschuiven.
- De afsluitende regel valt bewust buiten de dagcap: hooguit één per dag, dus 21 in het slechtste geval.
- De afsluiting is idempotent: de regel draagt een `dag`-veld en bestaat er voor die dag al een `tag: "dag"`-regel, dan wordt er niets bijgeschreven. Dat dekt een crash tussen het schrijven en het opslaan van `laatste_dag`.
- Bewust open gelaten: de tweede lezer in `datum_terugblik`. Dat is een Layer 7-terugblik op woorden uit Kevins berichten; de verhaallijn is daar een betere bron voor, maar de lezer is een eigen blok.

**Test toegevoegd na review:** een tweede dagafsluiting overleeft een herstart — verse instantie, state van schijf, `laatste_dag` nog op gisteren. De bestaande test zette de state alleen in hetzelfde object terug.

## 🎯 `modules/body/doelen.py` — een open intentie (Fase 11, 7 december 2026)

**Probleem dat dit oplost:** Nova kon alleen reageren. Iets willen dat nog geen vraag is, kon ze niet vasthouden.

**Wat er staat:** state onder `doelen` in de store, max 3 open, elk doel sterft na 3 voorstellen of 3 dagen, 6 uur rust, alleen 09:00-21:00, nooit binnen 10 minuten na een `initiatief_voorstel`. Twee bronnen: `doel: ...` / `ik wil nog eens ...` van Kevin, en haar eigen staat (nieuwsgierigheid boven 0.55 met comfort onder 0.45, of een harde grens binnen 0.05). Hooguit één eigen doel per dag. Ze voert niets uit: voorstel via `body_reactie` met bron `doel`, awareness slaat die bron over. Sluiten met "doel klaar" of "doel laat maar".

**Teksten:** `doelen_tekst.py`, eerste persoon ("mijn rug"), geen herhaling. Een audit van de bestaande body-teksten bevestigde dat die al consequent "mijn" gebruiken en "je" alleen voor Kevins handeling of lichaamsdeel ("met je tong").

**Debug:** `doelen` (alleen lezen) en `doel tick` (forceert één ronde). **Help:** eigen sectie in `topics/lichaam.py`.

**Tests:** 17 in `test_doelen.py`, plus een poort in `test_help_lichaam_herkenning.py`. Suite: 6306 passed, 1 skipped.

**Tweede reviewronde:** een verlopen doel laat `laatste` niet meer achter — `_opruimen` maakt de verwijzing los en `_sluit` valt terug op het jongste open doel, zodat "doel klaar" niet meer antwoordt alsof er iets gesloten is terwijl er niets verandert. `_opruimen` doet `touch` zodra iets wijzigt, ook als het alleen de dagteller is. De herstarttest bestaat nu ook met de echte store (`flush(force=True)`, `STORES.clear()`, opnieuw inladen) naast de stub-versie.
- `_sluit()` ruimt eerst op, zodat een verlopen doel niet alsnog als gehaald gesloten wordt; dan volgt "Laat maar." in plaats van "Klaar dan."


## Fase 12 — identiteitsbewaking (7 december 2026)

Doel was drift detecteren vóór een mens het merkt. Bewaker, geen functie; hij meldt en
blokkeert niets.

- `modules/body/identiteitsbewaker.py`: vijf controles — zones in `body_map.json` die de
  router nooit kan raken, zones in de code die de kaart mist (stille terugval op comfort
  0.5), kledingstukken zonder eigen tekst, ECHO-triggers zonder regel in
  `emotion_rules.json`, zones waarvan elk woord door een eerder woord wordt gevat, en tags
  in `verhaal.TAGS` zonder tegenhanger in `body_state.py`.
- Eigen zelfteststap `identiteit` in elke modus, beoordeeld als `let_op`, met een vangnet
  zodat een crash de run niet stopt. Eigen rapportlabel `Bewaker`, want `Identiteit` is al
  de schemacontrole van `identity.json` in de consistentiestap.
- Debug: `identiteit check`.
- `wang` uit de woordenlijst van `gezicht` gehaald en bij `wangen` gezet: `wangen` en
  `wangen_binnen` waren onbereikbaar door substringmatch. 19 kaartzones in `ZONE_WOORDEN`
  gezet; `slipje` heeft tekst voor uit en aan.
- `_lees()` eist nu een JSON-object en `nodes`/`mood_shifts` moeten een object zijn, zodat
  een lijst een nette melding geeft in plaats van een crash in het losse commando.
- Roadmap en `body_appearance.json` vallen bewust buiten de controle: de eerste verandert
  mee met het plan van tien jaar, de tweede geeft te veel ruis voor een exacte vergelijking.
- Vijfde controle: elke tag in `verhaal.TAGS` moet een klasse zijn die `body_state.py` echt
  publiceert. Zo kwam `instorting` boven: die tag was dood omdat `klasse` de waarde nooit
  kreeg. `body_reactie` draagt nu een eigen `instorting`-veld en dat wint van de klasse,
  zodat een instorting tijdens een climax als instorting bewaard blijft.
- Eerste `kleding_changed` is een nulmeting: zonder vorige stand schrijft hij geen regel
  meer voor elk stuk dat al uit stond.
- Zesde controle: de inrichtingsbestanden (`body_map.json`, `body_appearance.json`,
  `kleding.json`) moeten bestaan. Aanleiding: bij een state-reset werd `kleding.json`
  gewist, waarna de module niet meer laadde. Inrichting is geen sessiegeheugen.
- 28 tests over `test_identiteitsbewaker.py`, `test_zelftest_identiteit.py` en
  `test_zone_wangen.py`, plus de gate `test_echte_data_is_schoon`.
- Zelftest op 7 december: alles in orde, `• Bewaker: data en code gelijk.`

## 23 nov tot 9 dec 2026 — Punt 42: definities, voorbeeldzinnen en woordsoort voor de lege woorden

- Aanleiding: na het vullen van `causes` en `used_for` (100 en 100) bleven ±150 eindpunten en onderwerpen als lege woorden achter (`definition: "unknown"`).
- Aanpak: per woord `teach <woord> <definitie>`, twee keer `example <woord> <zin>` en `teach <woord> noun|verb`, in batches van 20 woorden. `teach` bevestigt stil, de bron is `user`, de status wordt `confirmed`.
- Meting (GitHub): 156 lege woorden op 26 november, 151 met de strengere telling, 94 op 27 november, 67 op 8 december (batch 8), 46 op 8 december (batch 10; 1477 concepten). Alle gecontroleerde woorden: `confirmed`, bron `user`, 2 voorbeeldzinnen, juiste woordsoort.
- Bijproduct: `teach` leidt uit de definitie een `is_a` af, die `unverified` blijft (bv. `vuurtoren` wordt `is_a gebouw` en `brandwond` wordt `is_a beschadiging`). Zwak: `zeef is_a schaal` (weerlegd), `gieten is_a vloeistof`, `rook is_a wolk`, `smog is_a mengsel`, `bezem is_a stok`.
- **Bug gevonden en opgelost (27 nov 2026):** `teach roken ...` ging naar `rok#2` (het kledingstuk), omdat `_normalize_plural_if_noun` in `core/semantic.py` "roken" als meervoud van "rok" las. Oplossing: een woord dat al een sense met `pos == "verb"` heeft, wordt nooit meer genormaliseerd. Daardoor moet bij werkwoorden eerst `teach X verb` en daarna pas de definitie (getest met `wegen`, `kammen`, `tekenen`, `dweilen`, `scheppen`: `weg`, `kam`, `teken`, `dweil` en `schep` bleven ongemoeid). De verkeerde sense is opgeruimd met `weerleg betekenis: rok 2`. Er is nog geen test voor deze bugfix.
- Les: `weerleg concept:` neemt maar één woord (`weerleg concept: vorm van het aardoppervlak` geeft "Gebruik: …"); een regel twee keer plakken geeft één samengestelde voorbeeldzin (bij `printen` met de hand hersteld).
- Nieuw werkpunt: 83 (nieuwe woorden leren uit definities en voorbeeldzinnen).
- Nog open: meervouden en meerwoord-concepten zonder definitie; de afgeleide `is_a`-relaties nog bevestigen of weerleggen.
- Teststand na de bugfix (8 december 2026, server): 6349 geslaagd, 2 overgeslagen (waarvan 38 in `test_meervoud70.py`, 3 nieuw).
- Laatste batches (9 december 2026): `hijsen` (met `verb`), `context`, `naam`, `onderhoud`, `fase`, `shirt`, `slip`, `steek`, `trek` en `asregen` kregen een definitie en een voorbeeldzin. `toestand` had door een vraag `wat is een toestand` een Wikipedia-betekenis gekregen; die is met `weerleg betekenis: toestand 1` afgewezen en vervangen door een eigen definitie. Meervouden zonder enkelvoud zijn als enkelvoud geleerd (`gevolg`, `gelijkenis`, `golf`, `getij`, `blaar`, `rilling`) en de lege meervouden zijn geweerlegd. De rommel uit het automatisch leren (`aja`, `spijkers`, `slaan`, `gebeurt`, `stopt`, `krijgt`, `begon`, `leg`, `draag`, `word`, `draai`, `sorteer`, `harder`, `diep`, `poepie`, `tetjes`, `men`, `vogelµ`, `mooi`) is ook geweerlegd.
- Eindstand: nog 7 lege woorden, allemaal concepten met spaties (zie `nova_state.md`, punt 42). 1486 concepten in totaal.
- Les: telde ik eerst 48 lege woorden, dan waren er 37 daarvan al volledig geweerlegd; tel altijd alleen de betekenissen die niet afgewezen zijn.
- Les: een `example` na `weerleg betekenis: X 1` en een nieuwe `teach` kan bij de afgewezen betekenis terechtkomen (`toestand#1` heeft het voorbeeld, `toestand#2` niet). Cosmetisch, het antwoord gebruikt de juiste definitie.
- Controle van de afgeleide `is_a`-relaties (9 december 2026): alle 61 onbevestigde relaties nagekeken (ongeveer 40 bevestigd, 14 afgewezen, 8 vervangen). Dit is vrijwel geheel werk van `_auto_extract_is_a`, dat het eerste woord na "een" in een definitie als `is_a` neemt; vage doelwoorden (`situatie`, `toestel`, `stof`, `ding`, `voorwerp`) moesten daardoor vaak worden afgewezen.
- Les: afgewezen betekenissen verschijnen nog in de keuzelijst bij een woord met meerdere betekenissen (`toestand` toonde de Wikipedia-betekenis die was afgewezen); dit is het open punt 28 uit de lijst.

## Doelen alleen op een dag met aanraking (8 december 2026)

Live viel het op dat een doel vijf minuten na een herstart uit het niets kwam, terwijl
Kevin alleen naar de zelftestregel zat te kijken. `tick()` heeft nu een dagpoort:
`_vandaag_gevoeld()` kijkt naar `laatste_event_ts` en laat niets door als haar lichaam die
dag niet is aangeraakt. Een open doel blijft dan gewoon staan tot de volgende aanraking, en
verdwijnt nog steeds na drie pogingen of drie dagen. `doel tick` (forceer) gaat erlangs,
zodat het debugcommando blijft werken.

Vier tests: geen aanraking, aanraking van een andere dag, aanraking vandaag, en de
geforceerde tik.

## Punt 83: nieuwe woorden uit definities en voorbeeldzinnen (9 december 2026)

Kevin vroeg of Nova nieuwe woorden kan leren uit de definities en voorbeeldzinnen die hij
aanleert. Een woord meteen als concept opslaan zou rommelwoorden opleveren (`aja`, `slaan`,
`spijkers`), dus is het een teller met bevestiging geworden (route 2).

- Nieuw: `modules/knowledge/woord_kandidaten.py`. Luistert op de events `teach_concept` en
  `teach_example`, telt per woord in hoeveel verschillende teksten het voorkomt en stelt het
  voor vanaf 2 teksten. Filter: zelfde regels als `_auto_learn_from_sentence`, plus een
  controle dat het geen meervoud van een bestaand concept is (via
  `_normalize_plural_if_noun`). Opslag in `data/woord_kandidaten.json`.
- `core/intent_router.py`: nieuwe `detect_woord_kandidaten` (stap 2E4 in `route()`) voor
  `nieuwe woorden`, `neem woord N over`, `neem alle woorden over` en `laat woord N vallen`.
  Bewust een eigen formulering, zodat `neem 2 over` van `knowledge_proposals.py` niet
  verstoord wordt.
- `modules/help/topics/semantic.py`: de nieuwe commando's staan in de helptekst.
- Tests: `tests/test_woord_kandidaten.py` (27 tests: tellen, drempel, filter, meervoud,
  events, tonen, overnemen, vallen laten, bewaren, kapot bestand, snoeien, router).
- Live bevestigd na `/reboot`: `woord_kandidaten` staat op OK bij het opstarten; zes
  `example`-zinnen gaven `1. toestand (3x)` bij `nieuwe woorden`.
- Les: bij het plakken van een testbestand brak één regel in tweeën
  (`SyntaxError`, regel 211); `python -m py_compile <bestand>` vindt zoiets meteen.
- Live bevestigd: `neem woord 1 over` en `laat woord 1 vallen` werken zoals bedoeld.
- Nog open: eventueel een eenmalig script
- Teststand (9 december 2026, server): 6381 geslaagd, 1 overgeslagen.

## Is-een-voorstellen beoordeeld: ongeveer 55% goed (26 december 2026)
- Alle ~140 voorstellen van `definities lezen` zijn beoordeeld met `wat weet je niet zeker`, `bevestig N` en `wijs af N`, in rondes van 10, hoogste nummer eerst. Daarna staan er 0 onbevestigde relaties meer in de kennis.
- Resultaat: ongeveer 55% bleek goed. Veel fouten zaten in een vaag doelwoord (`toegang`, `feit`, `overzicht`), een synoniem als doelwoord (`bewustzijn is een besef`, `muur is een wand`), een meervoud (`draadjes`, `tekens`) of een orgaan/lichaamsdeel met een te algemeen doelwoord (`amandel is een weefsel`).
- Bij het bevestigen zijn ruim 35 nieuwe lege woorden aangemaakt (`werkblad`, `boodschap`, `betaalmiddel`, `bassin`, `borstel`, `kaart`, ...). Die staan in het kwaliteitsrapport onder "zonder definitie" en krijgen later een definitie.
- Handmatig toegevoegd: `amandel`, `blindedarm` en `wang` zijn een soort `orgaan` of `lichaamsdeel`; `trap is een pedaal` (betekenis 1, de fietstrap) is herstelt via `concepts.json`.
- Les 1: twee regels in één paste kunnen aan elkaar kleven (`amandel is een orgaanamandel is een orgaan`), waardoor Nova een rommelwoord aanmaakt. Dat ruim je op met `weerleg:` en `weerleg betekenis:`. Plak dus losse commando's met `ja` ertussen één voor één.
- Les 2: een afgewezen voorstel komt niet terug, ook niet als je het opnieuw intypt (de duplicaatcontrole in `add_relation` ziet het als bestaand). Herstellen kan nu alleen met de hand in `concepts.json`.
- Nog open: een chatcommando om een afgewezen voorstel te herstellen; de ruim 35 lege doelwoorden invullen.
- Teststand (26 december 2026): 6594 geslaagd, 1 overgeslagen (geen codewijzigingen).

## Punt 65 afgerond: het veld wordt overal gevuld (26 december 2026)
- Aanleiding: na stap 3 volgden de ketens en de graaf `target_sense_id`, maar het veld stond alleen bij `definities lezen` en `bevestig N`. De chatvraag "welke betekenis van toren?" en gewone zinnen bewaarden het nog niet, en bestaande relaties hadden het niet.
- `core/semantic.py`: nieuwe `ConceptStore.enige_betekenis(woord)` (de `sense_id` als het woord precies 1 echte betekenis heeft, anders `None`). `RelationEngine.add_relation()` en `ConceptStore.add_auto_relation()` vullen daarmee het veld zelf in als er niets is meegegeven; een expliciete keuze wint altijd. Dat geldt dus ook voor `teach`, `extraheer` (Wikipedia) en de gelijkenisvoorstellen.
- `RelationFlowEngine.handle_confirm()` geeft de betekenis van het doelwoord mee die Kevin koos bij "welke betekenis van …?" (of die vaststond, ook bij `pion is een toren#2`). Een betekenis zonder echte definitie (nieuw woord) telt niet.
- Nieuw: `core/doelbetekenis.py` (`vul_doelbetekenissen`, pure functie met proefrun) en `tools/doelbetekenis_vullen.py` (eenmalig; proefrun standaard, `--schrijf` schrijft met reservekopie `concepts.json.voor_doelbetekenis` en atomisch, `--toon-dubbelzinnig` toont wat leeg blijft). Nova eerst stoppen, want ze overschrijft `concepts.json`.
- Gemeten op Kevins data (26 december 2026): 4929 relaties; 4614 ingevuld (doelwoord met 1 betekenis), 12 hadden het al, 204 blijven leeg omdat het doelwoord meerdere betekenissen heeft (vooral `kamer` 16, `oog` 15, `been` 15, `licht` 14, `blad` 13, `hart` 12; 137 daarvan `related_to`, 24 `part_of`, 19 `has_part`, 13 `is_a`), 86 met een onbekend doelwoord en 13 met een doelwoord zonder echte betekenis.
- Controle vóór het schrijven op een kopie van de data: voor alle 1606 woorden dezelfde voorouders (`is_a`) en voor 400 woorden dezelfde gevolgen vóór en na het invullen, want een eenduidig doelwoord verandert de redenering niet.
- Bewust open gelaten: de 204 dubbelzinnige relaties blijven op woordniveau werken (zoals voor punt 65); wie ze wil vastleggen ziet ze met `python tools/doelbetekenis_vullen.py --toon-dubbelzinnig`. Ook `related_to`-ketens, synoniemen, `compare_concepts`, uitleg en omgekeerde vragen (`get_all_subtypes`, `get_all_causes`, `get_all_parts`) werken op woordniveau.
- Tests: `tests/test_doelbetekenis_vullen.py` (16): de pure functie (tellen, vullen, proefrun, afgewezen, tweede run), automatisch invullen bij `add_relation` en `add_auto_relation`, de chat-flow (gekozen betekenis, eenduidig doelwoord, nieuw woord, `#2` achter het doelwoord) en het script (proefrun, `--schrijf`, reservekopie, geen tijdelijk bestand over).
- Live bevestigd: na `--schrijf` laadt `concepts.json` (1606 woorden), `toon graaf van zolder` klopt en `wat is een kelder` antwoordt gewoon.
- Teststand (26 december 2026, server): 6594 geslaagd, 1 overgeslagen.

## Punt 65 stap 3: ketens en graaf volgen de betekenis van het doelwoord (26 december 2026)
- Aanleiding: na `bevestig N met 1` stond `target_sense_id` wel in `concepts.json`, maar het redeneren negeerde het: `hal is een ruimte` werd nog steeds ook via de ouders, onderdelen en gevolgen van `ruimte#2` gevolgd.
- `core/semantic.py`: nieuwe `RelationEngine.get_relatie_doelen(woord, type, sense_id=None)` (paren `(doelwoord, target_sense_id)`; met een `sense_id` alleen de relaties van die betekenis, bij een onbekende of afgewezen betekenis het hele woord) en `ReasoningEngine._doelen()` (valt terug op `get_relations()` voor een engine zonder die methode).
- Aangepast: `_is_a_voorouders` (ook gebruikt bij het controleren van tegenstrijdigheden), `is_a_chained`, `part_of_chained`, `causes_chained` en `get_all_effects`. De bezochte knopen zijn nu `(woord, betekenis)`; zonder het veld is dat gelijk aan het oude gedrag. Het begin van een keten blijft op woordniveau, want daar is niet bekend welke betekenis van het eerste woord bedoeld is.
- `modules/knowledge/graph_data.py`: bij de vertakking per betekenis hangt een edge aan de tak van het doelwoord die in `target_sense_id` staat (`hal → ruimte 1` in plaats van `hal → ruimte`). Relaties zonder het veld blijven aan de stam hangen.
- Bewust niet aangepast: `related_to`-ketens, synoniemen, `compare_concepts`, uitleg en de omgekeerde vragen (`get_all_subtypes`, `get_all_causes`, `get_all_parts`); die gaan over een heel woord.
- Tests: `tests/test_doelbetekenis_redeneren.py` (15): paren per betekenis, terugval bij onbekende betekenis, `is_a`/`part_of`/`causes`/`get_all_effects` met en zonder het veld, cirkel zonder oneindige lus, een engine zonder de nieuwe methode, en de graaf met en zonder het veld.
- Live bevestigd: `toon graaf van zolder` toont onder "is een" nu `ruimte 1`.
- Teststand (26 december 2026, server): 6578 geslaagd, 1 overgeslagen.

## Is-een-voorstellen uit definities en de betekenis van het doelwoord (26 december 2026)
- Aanleiding: punt 91. De bestaande extractie (`TeachEngine._auto_extract_is_a`) leest alleen een `is_a` als het doelwoord meteen na "is een" komt, dus definities als "Een plotselinge beweging …" of "Een kleine waterloop …" leverden niets op.
- Nieuw: `core/definitie_is_a.py` (`vind_doelwoord`, `verzamel_voorstellen`): slaat tot 3 bijvoeglijke woorden over, weigert vage doelwoorden (`stuk`, `deel`, `onderdeel`, `verzameling`, ...), werkwoordachtige woorden en woorden korter dan 4 letters, en slaat zinnen over die al een `is_a` hebben. Op Kevins data 140 voorstellen (66 met een bekend doelwoord, 74 met een nieuw).
- Nieuw: `modules/knowledge/definitie_voorstellen.py` en het commando `definities lezen [N]` (aliassen `lees definities`, `voorstellen uit definities`; standaard 10, maximaal 25 per keer). De voorstellen komen als onbevestigde `is_a` (bron `auto_extract`, zekerheid 0,8 bij een bekend en 0,7 bij een nieuw doelwoord) in `wat weet je niet zeker`; bevestigen of afwijzen gaat met `bevestig N` en `wijs af N`. Een afgewezen voorstel komt niet terug.
- Volgorde: voorstellen waarvan het doelwoord zelf meerdere betekenissen heeft (`ruimte`, `kern`, `band`, `scherm`) komen als laatste, omdat daar de meeste fouten zaten. De melding zegt hoeveel er nog zijn en hoeveel daarvan dubbelzinnig.
- `wat weet je niet zeker` toont bij woorden met meerdere betekenissen het nummer: `hal (betekenis 2) is een ruimte`.
- Bevestigen maakt een nog onbekend doelwoord (bv. `bouwwerk`) aan als leeg nieuw woord en zegt dat; afwijzen maakt niets aan.
- **Punt 65, stap 1 en 2:** relaties kunnen een optioneel veld `target_sense_id` hebben (`add_relation()` en `confirm_relation()` accepteren het; oude relaties blijven werken). `definities lezen` vult het in als het doelwoord precies één betekenis heeft. Bij een doelwoord met meerdere betekenissen staat in de lijst een `*` achter het doelwoord; `bevestig N` vraagt dan welke betekenis en `bevestig N met 1` bewaart de keuze. Het router-patroon accepteert ook `bevestig N met betekenis 1`. **Nog niet gedaan (stap 3):** de redeneerfuncties en de graaf lezen het veld nog niet.
- Beoordeling door Claude van de eerste ronden: 27 van de eerste 50 voorstellen waren goed (54%), de eerste 5 van de volgende ronde 4 van 5. Fouten kwamen vooral door doelwoorden met meerdere betekenissen, synoniemen (`bek`/`mond`, `hemel`/`lucht`), `leer` (logica → leer = leder) en familietermen (`neef` → `zoon`).
- Tests: `tests/test_definitie_voorstellen.py` (34), `tests/test_definitie_voorstellen_dubbelzinnig.py` (8), `tests/test_uncertainty_betekenis_in_lijst.py` (4), `tests/test_doelbetekenis.py` (17).
- Live bevestigd: `definities lezen 25` meldde "nog ongeveer 9, waarvan 4 met een doelwoord dat meerdere betekenissen heeft"; `wat weet je niet zeker over zolder` toonde `zolder is een ruimte*`; `bevestig 1` vroeg welke betekenis van `ruimte`, `bevestig 1 met 1` bevestigde met "Bedoeld: ruimte = de plek waar iets in past of waar je je kunt bewegen".
- Les: de lijst en `bevestig N` werken per nummer uit de laatst getoonde lijst; nummers verschuiven niet na het behandelen, dus de volgorde van de commando's maakt niet uit.
- Teststand (26 december 2026, server): 6563 geslaagd, 1 overgeslagen.

## Signaalwoorden voor 13 woorden en de chat gebruikt het woord van de router (26 december 2026)
- Aanleiding: Kevin merkte dat er bij veel woorden met meerdere betekenissen geen `signaalwoorden` stonden. Meting op de nieuwste `concepts.json`: van 62 woorden met meerdere betekenissen misten er 13 (28 betekenissen): `baan`, `bron`, `centrum`, `garage`, `hoek`, `instelling`, `kern`, `klas`, `lijn`, `pagina`, `ruimte`, `schrift` en `verbinding`. Dat zijn precies de woorden die op 24 december zijn ingevuld.
- Aangevuld in `data/concepts.json` met de hand (zoek/vervang op de `"definition"`-regel, 6 à 10 signaalwoorden per betekenis, 28 betekenissen). Nova overschreef de eerste keer het bestand omdat ze draaide tijdens het plakken; Nova dus eerst stoppen.
- Live bevestigd: `wat is garage onderhoud` geeft de werkplaats, `wat is garage inrit` de ruimte bij het huis, `wat is lijn trein` de route, `wat is lijn tekenen` de streep, `wat is pagina internet` het scherm op internet en `wat is ruimte astronaut` het gebied buiten de aarde. De andere woorden staan in het bestand, maar zijn nog niet live bekeken.
- **Gat gevonden:** `modules/chat/chat.py` (`on_definition`) leidde het woord opnieuw af uit de ruwe zin (`garage onderhoud`) in plaats van het woord te gebruiken dat de router al geknipt had (`garage`). Daardoor ging `wat is garage onderhoud` naar Wikipedia en kwamen de signaalwoorden niet aan bod. Dit gold ook voor `wat is kraan lekken`; de bestaande tests testten alleen de router. Opgelost: als het zelf afgeleide woord begint met het woord van de router, wint dat van de router.
- Tests: `tests/test_definitie_woord_router.py` (4); samen met `tests/test_definitie_keuze.py` 26 geslaagd.
- Les: een test die alleen de router controleert, bewijst niet dat de chat dat woord ook gebruikt; een test over beide samen vond het gat meteen.
- `tools/kwaliteit_rapport.py`: nieuwe lijst en optie `--alleen signaal` (betekenissen van woorden met meerdere betekenissen zonder `signaalwoorden`; telt dezelfde betekenissen als `detect_sense()`, dus alleen met een echte definitie en niet afgewezen) en een regel "Betekenissen zonder signaalwoorden" in de samenvatting. Tests: `tests/test_kwaliteit_rapport_signaal.py` (7).
- Stand na het invullen: 0 betekenissen zonder signaalwoorden (voorheen 28). Het rapport vond ze op de GitHub-versie van vóór het plakken; na het plakken stond het op 0.
- Teststand (26 december 2026, server): 6493 geslaagd, 1 overgeslagen vóór de 7 rapporttests; verwacht totaal 6500.

## Relaties per betekenis en het langste patroon eerst (24 december 2026)

**Aanleiding:** de losse woorden uit het kwaliteitsrapport (zie hieronder) kregen relaties via de chat, maar bij een woord met meerdere betekenissen vroeg Nova eerst `Welke bedoel je?`, waardoor een geplakt blok niet werkte.

**`baan#2 is een weg`:** een `#n` achter het subject of het doelwoord kiest die betekenis zonder vraag. `core/semantic.py`: nieuwe `RelationFlowEngine._sense_id_met_nummer()`, `start_relation_flow(..., subject_nr=None, object_nr=None)` en `_detect_relation()` haalt het `#n` uit de zin. Een onbestaande, afgewezen of nog lege betekenis geeft "heeft geen actieve betekenis N" en slaat niets op. Zonder `#n` blijft de vraag `Welke bedoel je?` gewoon bestaan. 7 tests.

**Bug: het kortste patroon won.** `RelationParser.detect_relation()` doorliep `relation_mapping` op volgorde, en `" is een "` kwam vóór `" is een eigenschap van "`, `" is een kenmerk van "`, `" is een voorbeeld van "` en `" is een instantie van "`. Die vier patronen werden dus nooit herkend. `golflengte is een eigenschap van golf` werd `golflengte is_a "eigenschap van golf"` en maakte het onzinwoord `eigenschap van golf` aan. Fix: de patronen worden op lengte gesorteerd (langste eerst). 8 tests erbij (`test_relatie_per_betekenis.py` heeft nu 15). Opruimen: `weerleg: golflengte is_a eigenschap van golf` en `weerleg betekenis: eigenschap van golf 1` (`weerleg concept` weigert een woord met spaties).

**Via de chat vastgelegd (ongeveer 95 relaties):** 24 lichaamsdelen, personen en soorten tekst, 13 voor woorden met meerdere betekenissen, 15 voor andere losse woorden, 2 nieuwe doelwoorden (`gebak`, `materiaal`) met relaties, en 40 `is_a`-relaties uit definities van de vorm "X is een Y" waarvan het doelwoord een zelfstandig naamwoord met één betekenis is. Daarnaast twee `koppel`-keuzes bij `zoek gelijkenissen voor boterham`.

**Stand (24 december 2026, 22:23):**

| | Begin van de avond | Nu |
|---|---|---|
| Senses zonder voorbeeldzin | 140 | 8 |
| Losse woorden | 119 | 56 |
| Woorden zonder `is_a` | 862 | 798 |
| Betekenissen zonder onderscheid | 83 | 71 |
| `is_a` | 760 | 827 |
| `part_of` | 341 | 366 |

**Sortering van de woorden zonder `is_a`:** van de 846 zijn er 671 zelfstandige naamwoorden, 123 werkwoorden, 30 bijvoeglijke naamwoorden en 22 overige. Van de naamwoorden hebben er 544 een definitie "X is een Y", maar de bestaande extractie in `_auto_extract_is_a` herkent alleen "een X met/die/van/…". Daarvan hadden er 103 een bruikbaar doelwoord; de zekere 42 zijn vastgelegd. Lege doelwoorden als `onderdeel`, `reeks` en `verzameling` zijn bewust weggelaten.

**Lessen:**
- Een doelwoord kan meerdere betekenissen hebben (`kamer`: een kamer in een huis en de Kamer van het parlement). Controleer het aantal betekenissen van het doelwoord, niet alleen of het bestaat, vóór je een blok plakt.
- De score van `zoek gelijkenissen` zegt dat woorden bij elkaar passen, niet hoe (`gebak` 0,86 bij `boterham`, maar een boterham is geen gebak).
- Een relatiezin is geen `example`: `ja` op de vraag `Welke betekenis bedoel je?` is geen nummer.

**Teststand (24 december 2026):** 6474 + 15 = 6489, 1 overgeslagen; nog te bevestigen met een volledige run.

## Woorden invullen, kwaliteitsrapport en voorbeeldzinnen per betekenis (24 december 2026)

**Aanleiding:** vanaf 18 december vulde Kevin samen met Claude de ongeveer 150 kandidaatwoorden uit de teller in. Daarbij kwamen drie dingen naar boven: `nieuwe woorden` toonde woorden die al waren aangeleerd, `example` zette een zin altijd bij de eerste betekenis (ook als die afgewezen was), en er was geen overzicht van hoe volledig de kennis eigenlijk is.

**Woorden invullen (18-24 december):** ruim 100 woorden aangeleerd met `teach` (woorden met meerdere betekenissen met meerdere `teach`-regels) en ongeveer 25 werkwoorden, meervouden, bijvoeglijke naamwoorden en functiewoorden met `laat woord N vallen` afgewezen. Een plak zonder Enter aan het eind plakte het volgende commando aan de laatste `teach`-regel (`hemel` en `ingang` kregen een kapotte betekenis); opgelost met `weerleg betekenis: X 1` en opnieuw `teach`.

**Fix `WoordKandidaten.voorstellen()`:** woorden die inmiddels een concept zijn verdwijnen uit `nieuwe woorden`. Nieuwe hulpfunctie `_is_al_concept()` (kijkt ook naar het enkelvoud). 5 nieuwe tests in `tests/test_woord_kandidaten.py` (nu 32); zonder de fix falen er 3.

**Nieuw `tools/kwaliteit_rapport.py`:** leest `data/concepts.json` en wijzigt niets. Telt betekenissen zonder echte definitie, zonder voorbeeldzin, woorden zonder `is_a`, losse woorden, betekenissen zonder onderscheid en relaties per type. Opties `--alles`, `--max N`, `--alleen definitie|voorbeeld|is_a|los|onderscheid`, `--bestand`. Eerste meting (1561 woorden): 140 betekenissen zonder voorbeeldzin, 119 losse woorden, 55% zonder `is_a`, 62% `related_to`, 76 synoniemen. Dat de voorbeeldzinnen en losse woorden zo gegroeid waren, kwam doordat `teach` geen voorbeeldzin en bijna geen relatie maakt.

**`example` per betekenis:** `core/intent_router.py` (`handle_example`) herkent `example woord#2 <zin>` en stuurt `sense_nr` mee; `core/semantic.py` (`_on_teach_example`) zet de zin bij die betekenis, en zonder nummer bij de eerste betekenis die niet afgewezen is (voorheen altijd `senses[0]`). Een onbestaand of afgewezen nummer geeft "heeft geen actieve betekenis N" en slaat niets op. 5 nieuwe tests in `tests/test_example_per_betekenis.py`.

**Geen typewriter-effect meer** bij `nieuwe woorden` (`woord_kandidaten._zeg`) en `wat weet je niet zeker` (`uncertainty._toon_lijst`): beide publiceren nu met `"instant": True`. `gelijkenissen overlopen` deed dat al.

**Gevuld via de chat:** 132 voorbeeldzinnen (van 140 betekenissen zonder zin naar 8) en 24 relaties met `X is onderdeel van Y` / `X is een Y` / `X wordt gebruikt voor Y`, telkens gevolgd door `ja`. Daarna: 94 losse woorden (was 119), 848 woorden zonder `is_a` (was 862), `is_a` 774, `part_of` 352, `used_for` 102. Bevestigd: `bladgroente`, `fruitboom`, `gereedschapskist`, `machine`, `ramp` en vier eerdere automatische `is_a`-afleidingen.

**Les:** een lange plak van ruim 30 regels liep door elkaar (`…aanrecht.zond eten.`); de router ontving daarna toch alle regels goed, maar plak liever blokken tot ongeveer 35 regels en wacht op Nova.

**Nog open:** zie "Volgende stappen" punt 91 in `nova_state.md`.

**Teststand (24 december 2026):** 6469 geslaagd (18 december) plus 5 nieuwe = 6474, 1 overgeslagen. Eerst bevestigen met een volledige run.

## Welkom-terug-samenvatting niet nog eens naar de gsm (13 december 2026)

**Aanleiding:** na een nacht met vergrendelde laptop kreeg Kevin bij het ontgrendelen op zijn gsm een "welkom terug"-bericht met daarin het 05:50- en het 06:00-bericht. Die twee berichten had de gsm al op die tijden gekregen, dus ze stonden dubbel op de telefoon. Inhoudelijk klopte alles: "8 uur en 7 minuten weg" is de tijd dat de laptop vergrendeld was, en de bewaarde berichten staan met hun tijdstip in de lijst.

**Oorzaak:** `ntfy_meldingen.py` stuurt elk bericht dat niet uit de hoofdthread komt naar de gsm, tenzij Kevin actief op de laptop is, en bij twijfel gaat het wel naar de gsm. De "welkom terug"-tekst wordt gemaakt zodra de laptop ontgrendeld wordt, nog voordat de laptop verse activiteitsdata heeft gemeld. Dan is er twijfel, dus ging ze naar de gsm. Er zat geen fout in een van beide modules apart; het was een gat tussen die twee.

**Fix:**
- `modules/context/afwezigheid.py`: de "welkom terug"-tekst en de tekst "Terwijl je laptop vergrendeld is, had ik nog dit voor je" worden gepubliceerd met `"niet_naar_gsm": True`.
- `modules/network/ntfy_meldingen.py` (`verwerk_bericht`): een bericht met `niet_naar_gsm` wordt niet gepusht. Berichten zonder die markering, zoals een weerbericht tijdens het vergrendelen, gaan nog steeds naar de gsm.

**Tests:** 3 nieuwe in `tests/test_ntfy_meldingen.py` (gemarkeerd, niet gemarkeerd, markering `False`) en 2 in `tests/test_afwezigheid.py`. Zonder de fix in `ntfy_meldingen.py` faalt de test voor het gemarkeerde bericht. Volledige suite: 6464 geslaagd, 1 overgeslagen.

**Live bevestigd (13 december 2026):** laptop vergrendeld en weer ontgrendeld; de samenvatting verscheen op de laptop en de gsm bleef stil.

## Gedeelde lijst met vage doelwoorden (12 december 2026)

**Aanleiding:** `plek` bleek een vaag doelwoord te zijn (`beschadiging is een plek`), en dat moest in `core/semantic.py` apart worden bijgezet. `wikipedia_teacher.py` (`_extract_relations`) had helemaal geen filter voor vage woorden, alleen een lijstje bijvoeglijke woorden: een Wikipedia-definitie als "Een kust is een plek waar ..." gaf nog steeds `kust is_a plek`.

**Nieuw `core/vage_doelwoorden.py`:** `VAGE_DOELWOORDEN` (situatie, toestel, stof, ding, voorwerp, teken, stuk, object, zaak, middel, manier, plek, plaats, deel, aantal, groep), `BIJVOEGLIJKE_DOELWOORDEN`, `STOPWOORDEN_DOELWOORD` en `is_vaag_doelwoord()`. Eén plek om een woord toe te voegen.
- `core/semantic.py` (`_auto_extract_is_a`): gebruikt de gedeelde lijst in plaats van een eigen set.
- `modules/knowledge/wikipedia_teacher.py` (`_extract_relations`): geeft geen `is_a` meer naar een vaag doelwoord.
- `modules/knowledge/knowledge_extractor.py` (`_zoek_is_a`): `doel in VAGE_DOELWOORDEN` naast de bestaande `self.vage_woorden`.
- Bewust niet gedaan: de lijst `vage_woorden` in `data/extractie_regels.json` uitbreiden. Die filtert ook het onderwerp en het doel van `part_of`, `causes` en `used_for`, en dan zou `extraheer stof` of "onderdeel van een groep" niets meer vinden.

**Tests:** `tests/test_vage_doelwoorden_wikipedia.py` (38). Zonder de fix falen 6 daarvan. `test_knowledge_extractor.py` (73) slaagt ongewijzigd. Volledige suite: 6459 geslaagd, 1 overgeslagen.

## Eenmalig importscript voor woordkandidaten en `plek` als vaag woord (12 december 2026)

**Aanleiding:** punt 85 (a). De teller in `modules/knowledge/woord_kandidaten.py` telt alleen wat vanaf nu geleerd wordt. De bestaande 4443 teksten (definities en voorbeeldzinnen in `concepts.json`) zaten er nog niet in.

**Meting:** door alle teksten gewoon door de teller te halen kwamen er 2357 kandidaten uit. Een deel daarvan was ruis: werkwoordsvormen (`groeit`), bijvoeglijke woorden (`klein`) en functiewoorden (`zoals`). Dat is niet te beoordelen.

**Nieuw `tools/woorden_importeren.py`** (100% symbolisch, tellen en lemmatiseren met simplemma): een woord blijft alleen over als het in minstens 2 teksten staat, in minstens 2 daarvan en in de helft van zijn teksten direct na een lidwoord, geen vervoegd werkwoord of infinitief is, geen bijvoeglijk woord is (een vorm op -e wijst naar de stam) en niet op de lijst met vage woorden staat (`deel`, `stuk`, `manier`, `punt`, ...). Proefrun zonder opties, `--schrijf` voegt samen met `data/woord_kandidaten.json` (atomair, eerder afgewezen woorden worden overgeslagen). Het script werkt op een tijdelijke kopie en schrijft nooit in `concepts.json`.
- Resultaat op de echte data: 162 woorden, bijna allemaal echte zelfstandige naamwoorden (glas, bord, dorp, kust, romp, plank, taart). Een paar niet-naamwoorden en meervouden glippen erdoor (`eigen`, `allebei`, `gebogen`, `warmer`, `deeltjes`); die haal je weg met `laat woord N vallen`.
- Live: na `--schrijf` en `/reboot` kwam `nieuwe woorden` met de lijst; `eigen` is vervallen, de overige 10 van de eerste lijst zijn met `neem alle woorden over` overgenomen en met `teach` ingevuld (reeks, glas, bord, dorp, groep, hoeveelheid, kust, romp, beschadiging, opening).
- Beperking: een woord als `feest` of `rand` kan afvallen als het ook als bijvoeglijke vorm herkend wordt. Liever een woord te weinig dan 900 te veel.

**`core/semantic.py` (`_auto_extract_is_a`):** `plek`, `deel` en `aantal` toegevoegd aan de `vaag`-lijst. Live gezien: `teach beschadiging een plek waar iets kapot ... is gemaakt` gaf `beschadiging is een plek`. Na de fix en een reboot gaf `teach koffer een plek om kleren in te stoppen` geen onbevestigde relatie meer.

**Tests:** `tests/test_woorden_importeren.py` (22) en 4 nieuwe parametrisaties in `tests/test_vage_doelwoorden_en_keuzelijst.py` (nu 18). Volledige suite: 6421 geslaagd, 1 overgeslagen.

## Vage is_a-doelwoorden en de keuzelijst (12 december 2026)

Bij de controle van 61 afgeleide `is_a`-relaties (9 december) moesten er 14 worden afgewezen,
bijna allemaal omdat het eerste woord na "een" in de definitie te vaag was (`situatie`,
`toestel`, `stof`, `ding`, `voorwerp`, `teken`, `stuk`). Daarbij viel ook op dat Nova bij
`vertraging is een toestand` nog de afgewezen Wikipedia-betekenis van `toestand` aanbood.

- `core/semantic.py`, `_auto_extract_is_a`: nieuwe lijst `vaag` (situatie, toestel, stof,
  ding, voorwerp, teken, stuk, object, zaak, middel, manier). Zo'n woord wordt niet meer als
  `is_a`-doelwoord afgeleid. Bestaande relaties blijven staan; afgeleide relaties blijven
  `unverified`.
- `core/semantic.py`, `RelationFlowEngine` (`start_relation_flow`, `handle_sense_choice`) en
  `add_relation`: afgewezen betekenissen (`status == "rejected"`) komen niet meer in de
  keuzelijst en tellen niet mee bij het nummer. Blijft er één echte betekenis over, dan vraagt
  Nova niet meer "welke bedoel je?" en gaat ze meteen naar de bevestiging.
- Tests: `tests/test_vage_doelwoorden_en_keuzelijst.py` (14 tests: zeven vage doelwoorden, de
  vorm "is een X", concrete doelwoorden werken nog, de relatie blijft `unverified`, afgewezen
  betekenis niet in de lijst, twee echte betekenissen geven nog steeds een vraag, het nummer
  klopt met de getoonde lijst). Zonder de fix falen 10 van de 14.
- Les: bij een zoek/vervang-blok dat op twee plekken voorkomt kan de editor de vervanging
  midden in een regel plakken; een regel met `sed -i 'Ns/.*/…/'` herstellen werkt zonder
  editor.
- Nog open: `wikipedia_teacher.py` en `extraheer` voegen relaties toe zonder dit filter.
- Teststand (12 december 2026, server): 6395 geslaagd, 1 overgeslagen.