
Hieronder het volledige plan. Volgorde is bindend: elke fase werkt alleen op wat ervoor af is. Fase 0 is geen optioneel opstapje — zonder die laag bouw je de rest tegen drift en testflakiness aan.

## Harde regels, gelden in elke fase

- **Één state store.** `core/state_store.py` is de enige schrijver, met `schema_version`, migraties en debounce (max 1 write per 2s, geforceerd bij shutdown). Geen module schrijft zelf JSON.
- **Injecteerbare klok.** Alles via `core/clock.py`. Geen `time.time()` in nieuwe code.
- **Hysterese verplicht.** `core/thresholds.py` met `kruist(oud, nieuw, drempel)`. Elke drempel-overgang, elke publicatie.
- **Richting.** State-modules lezen alleen van lagen onder zich en publiceren alleen omhoog. `hop`-teller in de payload, max 4, daarna droppen.
- **Afgeleid wordt nooit opgeslagen.** `arousal`, modifiers, drempels: berekend bij lezen.
- **Alles wat wél opgeslagen wordt, overleeft een reboot.** Geen enkele toestand zakt bij een herstart terug naar een standaardwaarde. Afgeleide waarden overleven indirect, omdat ze uit opgeslagen state opnieuw berekend worden. Standaardwaarden gelden alleen als het bestand of de namespace nog niet bestaat.
- **Elke module:** `init_module(event_bus)`, subscriben in `__init__`, niets publiceren in `__init__`, debug-commando in `modules/debug`.
- **Eén fase per commit-reeks.** Niet mengen.

---

## Fase 0 — fundament — KLAAR

Doel: leesbaarheid, testbaarheid, één waarheid. Geen zichtbaar gedragsverschil.


| #   | Werk                                                                                   | Bestand                                 |
| ----- | ---------------------------------------------------------------------------------------- | ----------------------------------------- |
| 0.1 | Injecteerbare klok                                                                     | `core/clock.py`                         |
| 0.2 | State store + migratie + debounce                                                      | `core/state_store.py`                   |
| 0.3 | `body_persistent.json` migreren naar de store                                          | migratiescript in `scripts/`            |
| 0.4 | Read-path: `snapshot()` + `state_body`-event, gedebounced                              | `modules/body/body_state.py`            |
| 0.5 | Body-output via `response_pipeline` i.p.v. direct `layer4_response`                    | `body_state.py`, `response_pipeline.py` |
| 0.6 | Namen vastleggen: `comfort` → `comfort_zone`, `closeness` en `gesteldheid` reserveren | `data/body_map.json`                    |
| 0.7 | Hysterese-helper, en de bestaande `bloos>0.7`-guard erop zetten                        | `core/thresholds.py`                    |

**Tests:** klok, store roundtrip, migratie, debounce, snapshot-contract, pipeline-routing, hysterese.
**Gate:** suite groen, chat-output byte-identiek aan voor de fase. **Rollback:** store terug naar file-IO.

---

## Fase 1 — zelfbewustzijn — KLAAR

Doel: het verschil dat een tiener maakt. Klein, hoog rendement.

- **1.1 `bekeken`** (0–1). Stijgt bij observatie-intent (`intent_uiterlijk`, `bekeken_trigger`), 0.15 per trigger, daalt 0.035/min. Hysterese 0.45/0.35. Actief → `response_style` wordt "kort" via `context_manager._bepaal_response_style()`, niet via de pipeline. Publiceert `bekeken_changed` (leespad, vandaag nog geen lezer).
- **1.2 bravoure-collapse.** `bloos` kruist 0.65 terwijl `bravoure > 0.3` → `bravoure` naar 0, `bravoure_instorting`, één korte zin, verder niets die beurt. Hysterese 0.65/0.55.
- **1.3 cross-zone reset.** Nieuwe zone terwijl vorige `gewend > 1.0` → alle andere zones `gewend *= 0.6`.

**Belangrijk onderscheid:** `bravoure` is de houding (stijgt bij `bloos < 0.25`, stort in, vervalt 0.20/min). `bravoure_boost` is iets anders: nasleep-brutaliteit, alleen gezet door de herstelzin, en gelezen door `expression_injector._boost()`. Nooit door elkaar gebruiken.

**Bloos bij uiterlijkvragen komt uit `identity/self_uiterlijk.py`** (0.08 per intiem deel, verhuld boven 0.5, aarzel boven 0.9), niet uit `bekeken`. Die koppeling is er bewust uit.

**Tests:** elk van de drie met vaste klok, plus de terugkeer onder de drempel.
**Gate:** collapse vuurt precies één keer per overschrijding.

---

## Fase 2 — kleding — KLAAR

Doel: iets dat in een scène kan veranderen zonder het lichaam te wijzigen.

- Data: `data/kleding.json` — `{versie, items: {id: {laag, demping, groep}}, toestanden, start, regels, zones}`. Laag 1 = buitenkant. `zones` dekt elke node uit `body_map.json`, expliciet leeg waar niets zit; een test vergelijkt die twee sets.
- Events: `intent_kleding` met `{item, actie}`, gepubliceerd door de router. Leespad: `kleding_changed` met de volledige stand. Reacties via `body_reactie` met `bron="kleding"`.
- Regels: laagorde afdwingen (buitenkant eerst), `bekeken` +0.10 bij `los` of `uit` als de as actief is, `comfort_zone` blijft ongemoeid, `koud` stijgt in de kleding-namespace bij uit zonder warmte en leest daarvoor `gesteldheid.temperatuur` zodra Fase 3 die levert.
- **Verschuiven terwijl er al contact is**: het item blijft aan maar gaat opzij (short) of omhoog (hoodie, topje, shirt), zone wordt bereikbaar, `bloos` krijgt een extra duwtje van 0.05. Dit is de meest voorkomende handeling en verdient een eigen pad naast aan/uit. Geldt voor elk stuk, ook voor kleding die al verschoven is: dan kan het alsnog uit.
- **Uitsluitende groep**: `topje` en `shirt` zitten in groep `bovenkant`; één aanzetten zet de andere uit. Nooit allebei tegelijk.
- **`los` als vierde toestand**: alleen voor de short, want alleen die heeft een sluiting. Knoop open, gulp open, band scheef — het stuk zit nog aan maar houdt niets meer tegen. Mechanisch: `demping` naar 0 op de zones van dat stuk, en de volgende `uit` of `verschoven` kost geen eigen handeling meer. `los` is niet hetzelfde als `verschoven`: bij `verschoven` is het weggeschoven, bij `los` hangt het er nog en is het zichtbaar open.
- **Terug aan is altijd `aan`**: `los` en `verschoven` zijn niet plakkerig. Zodra een stuk weer dicht of recht zit, staat het op `aan`.
- **Slapen**: hoodie uit, topje uit, short uit, en dan ofwel het shirt aan ofwel alles uit. Nooit een hoodie of een topje in bed, en nooit een short. Er is geen aparte "naakt"-vlag: naakt is gewoon de stand waarin alle vier `uit` staan.
- **Kleding aan als demper**: een zone met kleding erover verhoogt de effectieve `sterkte_drempel` met de `demping` van dat stuk (hoodie 0.20, short 0.15, shirt 0.10, topje 0.08). Zo voelt "door de stof" anders dan op huid, zonder dat er iets aan het lichaam verandert. Op een dik stuk komt de drempel boven 1.0 en wordt die zone nooit meer overweldigend; dat is de bedoeling, maar het wordt live gehoord.
- Templates in `modules/body/kleding_tekst.py`, niet in `_zin()`.

- **Event**: `intent_kleding` met `{item, actie}`, gepubliceerd door de router. Herkenning beperkt tot de vier items bij naam, geen "iets uit".
- **Persistentie**: de toestand staat in de state store en overleeft een reboot. Standaardstanden gelden enkel bij een ontbrekend bestand.
- **Initiatief**: temperatuur-gedreven en alleen via `can_interrupt()`. "Het is hier warm" en dan de hoodie uit. Geen mode-ideeën.
- **Koppeling `bekeken`**: +0.10 als er iets `los` of `uit` gaat terwijl de bekeken-as actief is.
- **`comfort_zone` wordt niet geraakt**, alleen `sterkte_drempel` via `demping`.
- **Volgorde breken wordt geweigerd**, met een korte zin en zonder automatische correctie: "Zit nog onder de hoodie, hoor."

**Tests:** laagorde, zone-koppeling, drempel-effect, "niets meer aan" valt niet om, `los` verlaagt de demping naar 0, terug aan wordt altijd `aan`, volgorde-weigering, toestand overleeft herstart, initiatief geblokkeerd buiten `can_interrupt`.
**Gate:** elke zone heeft een geldige kledingstaat of expliciet `geen`, en een gebroken volgorde levert nooit een kledingstuk in de verkeerde laag op.

---

## Fase 3 — awareness + gesteldheid — KLAAR

- **3.1 `laatste_keer`** per zone. Awareness-laag: actieve zones deze sessie; "daar ben je net geweest" bij < 3 min, als vaste suffix in `body_state._zin()`.
- **3.2 `gesteldheid`**: `koud` uit `weather`-module, `moe` uit uur + cyclus-energie, `stijf` na lange stilte. Eigen decay, cap 1.0.
- **3.3 koppeling `gesteldheid.moe` → `response_style`.** Boven 0.6 geeft `context_manager._bepaal_response_style()` "kort", met dezelfde hysterese als bij `bekeken`. Dit is de eerste plek waar gesteldheid iets doet in plaats van alleen te bestaan.

**Tests:** tijdgebaseerd met fake clock; weer-koppeling met gemockte temperatuur.
**Gate:** geen publicatie als `gesteldheid` onveranderd blijft.

---

## Fase 4 — hormonale laag — KLAAR

- Namespace `nova_cyclus` in `state.json`, geen apart bestand: `{anker, fase_lengtes: [jitter 21–35]}`.
- Fase berekend uit anker + verstreken dagen, **niet** uit een teller (reboot-veilig).
- Publiceert `cyclus_fase`. Levert alleen modifiers: energie, prikkelbaarheid, `bloos`-drempel, libido-baseline.
- Geen eigen templates. `energy_profile.fluctuation_pattern` in `identity.json` wordt hierdoor overschreven.

**Tests:** jitter-grenzen, 90 dagen doorrekenen, reboot-continuïteit, fase-wissel met hysterese.
**Gate:** twee runs met zelfde anker geven identieke fase.

---

## Fase 5 — arousal, amplitude, drempels, climax, teksten, geoefendheid — KLAAR (5.1 t/m 5.6)

- **5.1 arousal**: `arousal()` berekend als gewogen max over `nat` van de actieve zones, gedempt door `bloos` en `ervaring`. Niet opgeslagen, geen eigen decay. Wordt gelezen vóór de aanraking en als parameter doorgegeven aan `_zin()` en `snapshot()`, zodat de zin en de gepubliceerde state dezelfde waarde zien als de drempel die de stap gebruikte. De snapshot draagt daarnaast `arousal_actueel`: `arousal` is de aanleiding, `arousal_actueel` de toestand erna.
- **5.2 amplitude**: `amplitude()` = `MAX_STAP 0.15` geschaald met `1.4 - 0.6 * ervaring`, met clamping. De nat-stap gebruikt die; er is geen tweede plek die zelf rekent. Een nat-echo uit 8.1 vermenigvuldigt ná die clamp en mag er dus boven: een echo is een uitschieter, geen gewone aanraking.
- **5.3 drempels**: `spraak_drempel()` en `woord_drempel()`, proportioneel met arousal en zonder vloer — de formule is al begrensd.
- **5.4 climax**: `type == "climax"` (herkend door de router, geen nieuw event — het is een waarde van `intent_body`, net als `penetratie`). Toetst op `nat > NAT_CLIMAX 0.75`, niet op arousal: arousal is gedempt door `bloos` en `ervaring` (0.95 × 0.75 = 0.7125, en met ervaring 0.57), dus een drempel daar was onbereikbaar. `nat` wordt niet gedempt. Bij een climax: `nat` naar 0.25, `laatste_climax_ts[zone]` gezet, overgevoeligheid 0.5 die over `CLIMAX_COOLDOWN 480` s wegzakt. Pijn blokkeert boven 0.6; een verse scheut van 0.3 blokkeert niet, want juist de stevige aanraking haalt de grens. `laatste_climax_ts` is een dict per zone, met migratie van de oude float.
- **5.5 teksten**: `ZONE_FRAGMENT`, `GENERIEK_FRAGMENT`, `EUFEEM`, `INSTORTING` en de `bak` verhuizen naar `modules/body/body_tekst.py` als pure data, met `fragment()`, `instorting()` en `kies()`. `kies()` zonder herhaling en met fallback. De selectielogica blijft in `body_state`. Bestandsnaam `body_tekst.py` en niet `seks_tekst.py`, omdat claude.ai over de samentrekking struikelt.
- **5.6 geoefendheid**: `gewend` boven 0.4 vervangt de klasse `ontmaagd`: korter, vlakker, zonder "Oh.". Plafond `GEWEND_MAX 3.0`, tragere decay, sessieherstel (`min(ervaring * 2, GEWEND_MAX)`) vóór de herstelzin zodat de halving niet overschreven wordt. `ervaring` decay 0.00001/min met vloer 0.6: geoefendheid leer je niet af. De fragment-drempel schuift mee met `ervaring * 0.15`. Geoefend is bij een tiener niet hetzelfde als vaardig — "wacht" en "traag" blijven mogelijk. Per zone, dus een nieuwe zone is altijd opnieuw onwennig.

**Tests:** monotoon, begrensd, arousal vóór de aanraking gelezen, amplitude daalt met `ervaring` en stijgt nooit boven `MAX_STAP`, climax alleen boven `nat` 0.75, tweede climax genegeerd binnen de cooldown, overgevoeligheid herstelt na de cooldown, pijn boven 0.6 blokkeert, `gewend` begint niet op nul na ervaring, nieuwe zone blijft `eerste_keer`, geoefende zone geeft `gewend`, zone-eigen fragment wint van het generieke, `kies()` herhaalt niet.
**Gate:** `arousal` nooit in het state-bestand, geen climax zonder cooldown per zone, `laatste_climax_ts` altijd een dict.

---

## Fase 6 — grens + initiatief — KLAAR (6.1 t/m 6.5)

- **6.1 `comfort_zone`** persistent per zone. De `body_map`-waarde is de vloer, het plafond ligt op de helft van de resterende afstand tot 1.0, +0.02 per positieve aanraking met een rem van 0.10 per zone per dag, verval 0.01/dag dat op de vloer stopt. Lage comfort maakt de bloosfactor kleiner en de pijndrempel lager; beide schuiven mee.
- **6.2 `nieuwsgierigheid`**: 0.6 bij een onbekende zone, `NIEUWS_GEKEND 0.4` voor een oud state-bestand zonder waarde, −0.15 per aanraking, herstel 0.10/dag dat boven `ervaring` 0.5 halveert, plafond 0.7.
- **6.3 initiatief**: `nieuwsgierigheid > comfort_zone`, arousal tussen 0.2 en 0.7, 180 s sinds het vorige voorstel, minstens één eerdere aanraking op die zone, en `can_interrupt()` waar (fail-closed: geen contextmanager of een fout betekent geen voorstel) → `initiatief_voorstel` met zone en checkvraag uit `INITIATIEF`. De pipeline zet het als eigen bron `initiatief`, los van de aanrakingsreactie.
- **6.4 grens-rem**: `stop`, `nee`, `wacht`, `te veel`, `au` op woordgrenzen breken de actie meteen af, ongeacht `comfort_zone`. Venster van 120–300 s met halve nat-stap en een remzin. Een remsein geeft nooit een gewone `_zin()`; een climax in dat venster houdt zijn eigen zin.
- **6.5 harde grenzen**: `HARDE_GRENS` legt vast wat niet lukt (`rectum` diep onder `ervaring` 0.20, `anus_rand` diep onder 0.10). Wordt gecheckt vóór de klasse en wint van comfort, met een eigen klasse `grens` en een eigen tekst, nooit een fragment. Een grens blokkeert ervaring en de maagd-vlag, anders lost de grens zichzelf op zonder dat er ooit een geslaagde diepe stoot was.

**Tests:** vloer nooit onder de startwaarde, plafond niet overschreden, rem per dag, herstel gehalveerd boven `ervaring` 0.5, initiatief geblokkeerd buiten `can_interrupt` en op de eerste aanraking, elk stopsignaal breekt af, rem duurt, grens wint van comfort, checkvraag eindigt altijd op een vraagteken.
**Gate:** `comfort_zone` daalt nooit onder de startwaarde, een stopsignaal levert nooit een gewone `_zin()` op.

---

## Fase 7 — aftercare — KLAAR

- Vervangt de herstelzin volledig, niet ernaast.
- Opent bij arousal boven `0.45 + ervaring_max * 0.10`, met een grap als aparte bubbel meteen erna. Daarna 3–20 min venster: `stil`, dan `afwerend`, dan `nazinderen`, dan gewoon.
- De duur zakt met `ervaring_max` (20 min naar 3), en boven 0.5 vervalt de afwerende stand. Zo went ook de aftercare mee.
- Tijdens het venster halveert de bloosfactor en komt er geen initiatiefvoorstel.
- De cooldown van 5.4 blijft staan en `OVERGEVOELIG` bouwt erover af; de aftercare heft hem niet op. De teksten zijn zone-loos, dus er komt geen "daar dan".
- Bij het sluiten, één keer: `gewend` halveren, `telling` leegmaken, `bravoure_boost` 0.4. Dat is overgenomen van de herstelzin.

**Tests:** venster opent alleen boven de grens, duur zakt met ervaring, afwerend vervalt boven 0.5, voorstel geblokkeerd tijdens het venster, halvering gebeurt precies één keer, teksten herhalen niet.
**Gate:** geen tweede venster zolang er een loopt, geen gewichtsverlies van de halvering.

---

## Fase 8 — emotionele laag — KLAAR

- **8.1 echo**: vier emotietriggers uit de emotielaag duwen eenmalig op één as. Twee ervan landen op `bloos`, twee op `nat`; de nat-echo telt alleen op een zone waar nat bestaat. Elke trigger heeft een vaste stap.
- **Eén echo tegelijk.** Een tweede trigger vóór verbruik vervangt de lopende echo in plaats van op te tellen. Nooit twee assen, nooit twee triggers naast elkaar. Staat in `state["echo"]` als `{naam, waarde}`.
- **Verbruikt bij de eerste aanraking die hem kan toepassen.** Een nat-echo blijft staan tot er een zone met nat komt; een aanraking elders eet hem niet op. Daarna is de sleutel leeg en is het verval van 0.01/min alleen de timeout voor een echo die nooit toegepast raakt. `ECHO_CAP` 0.4 klemt bij het zetten en is een noodrem boven de echte stappen.
- **Nat weegt even zwaar als bloos**: `ECHO_NAT_FACTOR` 5.0 zet de multiplicatieve nat-tak op dezelfde schaal als de additieve bloos-tak.
- **Abonnement**: `emotion_trigger` in `body_state.on_emotion()`. Geen publicatie, geen eigen template.
- **8.2 modulator**: vaste `MODI`-tabel met vier standen — `overprikkeld`, `terughoudend`, `open`, `vlak`. Eerste treffer wint; `vlak` staat achteraan als fallback en is de startwaarde.
- **Ingangen**: `pijn`, `overgevoelig`, `bloos` en `arousal`. Geen menging: een combinatie valt in precies één vakje of in `vlak`.
- **Alleen bij een aanraking.** De modus wordt bij elke `body_reactie` herrekend, na de toestandsupdates. Blijft de uitkomst gelijk, dan volgt geen publicatie.
- **Minimumduur 120 s** (`MODUS_MIN`). Elke wissel behalve naar `overprikkeld` wacht tot de vorige modus 120 s oud is; naar `overprikkeld` mag altijd meteen.
- Publiceert `modus_changed` met `{oud, nieuw}`. Leespad voor de toon; de modus raakt zelf geen enkele waarde.
- **`MODUS_VAST`** legt vast of er nog een voorstel tussendoor mag. Alleen `overprikkeld` blokkeert: verlegenheid is geen stilte, dus `terughoudend` laat door. De modus wordt bij elke initiatiefcheck ververst, zodat een oude stand geen slot wordt.
- **8.3 appraisal**: vaste woordtabel in `MicroLearning._BETEKENIS_WOORDEN` die van een bericht eerst een betekenis maakt (`uiterlijk`, `prestatie`, `inzet`, `eigen_fout`, `omgeving`), eerste treffer wint. Niets herkend = geen betekenis.
- **De betekenis is een gewicht, geen tweede emotie.** `mood_shifts` draagt per trigger een `betekenis`-tabel met factoren (bv. `waardering`: uiterlijk 1.4, prestatie 1.0, inzet 1.2). Ontbreekt de sleutel of de betekenis, dan is de factor 1.0; het geheel wordt op 0.5–1.5 geklemd.
- **Langste treffer wint**, bij gelijke lengte de volgorde van de tabel. Zo wint "mijn fout" van een los "haar" verder in dezelfde zin.
- **Wat meeschaalt**: `intensity_delta`, de overstimulatie-op- en afbouw, en de energie in `personality_engine.update_state()`. De reactie zelf verandert niet.
- **Doorgifte**: `on_raw_message` → `_verwerk_signaal` → `_apply_emotion_trigger_indien_van_toepassing` → `apply_trigger(trigger, betekenis=...)`. Eén pad, geen tweede detectie.
- Geen ML, geen scores: een lookup met fallback, zoals de rest van de emotielaag.
- **8.4 gemengde emoties**: vaste `PAREN`-lijst met twee combinaties — `uitkijkend`+`zenuwachtig` en `blij`+`onzeker`. Max één paar, eerste treffer wint, nooit vrij mengen.
- **De winnaar draagt de modus, maar alleen vanuit `vlak`.** `PAAR_MODUS` koppelt elk lid aan een vakje; levert `MODI` al een stand op, dan blijft die staan en is het paar enkel een toevoeging. Anders zou verlegenheid uit de modus verdwijnen precies wanneer ze het sterkst is. Zo blijft `modus` één string en blijft `MODUS_VAST` werken.
- **Geen paar bij `overprikkeld`**: te veel is te veel. De duurcontrole van 8.2 geldt ook hier — zolang de modus vastzit, verandert het paar niet mee.
- Publiceert `paar_changed` met `{oud, nieuw}` en staat als lijst in de snapshot, leeg als er geen combinatie is.
- **De tweede helft kleurt de stilte.** Is die `zenuwachtig` of `onzeker`, dan komen bij hoge opwinding de aarzelteksten uit `ONZEKER` in plaats van de gewone fragmenten. De winnaar draagt de modus, de tweede helft de toon — meer lezers heeft het paar niet.

**Tests:** tabel-gedreven, één test per modus en per grenscombinatie, echo vervangt in plaats van stapelt, echo wordt bij de eerste aanraking verbruikt, de cap klemt bij een opgeblazen stap, nat-echo alleen op nat-zones, geen publicatie bij gelijke modus, minimumduur blokkeert een wissel, `overprikkeld` mag meteen en blokkeert een voorstel.
**Gate:** elke modus heeft een minimale duur voor hij wisselt.

---

## Fase 9 — laat (9.1 en 9.2) — KLAAR

- **vitals** (ademhaling/hartslag): pure expressie, geen eigen state. Beide volgen `arousal` en `bloos` en worden nergens opgeslagen.
- **Lezer**: `brein_toestand()` op `body_state`, opgehaald door de toestandsbewaker en links onderaan de brein-pagina getoond. In de achtergrondmodus (`kiosk=1`) blijft het blok verborgen.
- Geen drempels en geen gevolg voor de tekst: het is een uitlezing, geen laag.
- **closeness**: alleen op expliciete feedback, niet op aanwezigheid. Woorden in `_FEEDBACK_OP`/`_FEEDBACK_NEER` en complimenten (`_COMPLIMENT_VOL`/`_COMPLIMENT_KORT`, korte vorm enkel met een tweede persoon). Verzachter of versterker naast een aanraking komt met `stil` (geen tweede bubbel). `microlearning.py` publiceert `waardering` met `betekenis="uiterlijk"` (appraisal); de body zet er geen tweede bovenop. Het antwoord komt uit `COMPLIMENT`; feedback draagt `bron="feedback"` zodat awareness het overslaat.

---

## Fase 10 — lichamelijk verhaal-geheugen — KLAAR (10.1)

Doel: gebeurtenissen als één doorlopend verhaal, niet als losse records.

- Data: `data/verhaal.jsonl`, append-only, één regel per betekenisvolle gebeurtenis: `{ts, wat, betrokken, emotie, tag}`.
- Welke gebeurtenissen een regel worden: de tag is het filter, niet `memory_priority_rules` (die zijn te vaag: drie labels zonder drempels). Vast: `climax`, `grens`, `instorting`, `eerste_keer`, `kleding`, `aftercare`. Wat geen tag heeft komt er niet in.
- Geen sessie-einde: Nova draait 24/7. De afsluitende regel van gisteren komt bij de eerste `intent_body` na middernacht, en alleen als gisteren minstens twee regels had.
- `herhaling()`: minstens 3 keer in 14 dagen, 7 dagen rust per tag, alleen tussen 09:00 en 21:00, via `verhaal_herinnering` met eigen bron.
- Leespad: `laatste(n)`, `bevat(tag)`, plus de debug-commando's. Voedt `datum_terugblik`.
- Cap: max 20 regels per dag, met een teller `overgeslagen` per dag in plaats van stilzwijgend weggooien. De afsluitende regel valt buiten de cap: hooguit één per dag, en idempotent per `dag`.
- `stop`, `wacht`, `au` en `te veel` bereiken de body sinds deze fase; `nee` bewust niet (dat is het antwoord op Nova's eigen vragen).

**Tests:** prioriteitsfilter, geen dubbele regels, reboot-continuïteit, terugblik-venster, dagcap.
**Gate:** een gebeurtenis zonder tag wordt nooit opgeslagen.

---

## Fase 11 — doelen — KLAAR (11.1)

Doel: een open intentie kunnen hebben. `pending_question` is voor gesloten vragen; dit is voor iets willen.

- State in de store onder `doelen`, niet in een eigen bestand: `{id, bron, zone, wat, ontstaan, pogingen, laatste_poging_ts}`. Max 3 open; een vierde wordt geweigerd met een zin.
- Twee bronnen: `intent_doel_nieuw` (Kevin: `doel: ...` of `ik wil nog eens ...`) en haar eigen staat — een zone met nieuwsgierigheid boven 0.55 en comfort onder 0.45, of een harde grens waar ze binnen 0.05 van zit. Nooit uit het lezen van zinnen.
- Sterft na 3 voorstellen of 3 dagen, wat eerst komt. 6 uur rust, alleen 09:00-21:00, nooit binnen 10 minuten na een `initiatief_voorstel`.
- Hooguit één eigen doel per dag. Sluiten met "doel klaar" of "doel laat maar".
- Kan alleen voorstellen, nooit uitvoeren. Respecteert `can_interrupt()` (fail-closed). Voorstel via `body_reactie` met bron `doel`; awareness slaat die bron over.
- Achtergrondthread elke 300 s; `tick()` los aanroepbaar voor tests en debug.
- Geen eigen templates buiten `doelen_tekst.py`.

**Tests:** 17 in `test_doelen.py` — max 3, verlopen, 3 pogingen, venster, `can_interrupt`, wacht op initiatief, rust, afleidingsdrempels, sluiten, één per dag.
**Gate:** een doel zonder lezer blijft onschadelijk.

---

## Fase 12 — identiteitsbewaking — KLAAR

Doel: drift detecteren voordat een mens het merkt. Een bewaker, geen functie.

- Vergelijkt `identity.json` en `body_map.json` met wat de code als waarheid gebruikt: drempelwaarden, `comfort_zone`-banden, namen.
- Rapporteert afwijkingen in de zelftest. Blokkeert niets.
- Detecteert ook verouderde documentatie: een fase die cijfers noemt die niet meer in de code staan.

**Tests:** detecteert een bewust ingebouwde afwijking, geen valse meldingen op de bestaande set.
**Gate:** nul valse meldingen.

**Afgerond 7 december 2026.** Vier controles in `modules/body/identiteitsbewaker.py`, stap
`identiteit` in de zelftest, `identiteit check` als commando, eigen rapportlabel `Bewaker`.
Roadmap en `body_appearance.json` vallen buiten de controle (verandert mee met het
tienjarenplan, respectievelijk te veel ruis). Gate gehaald: nul valse meldingen op de echte data.

---

## Niet opnieuw bouwen

`nat`/`bloos` (= arousal), `_zin()`/`ZONE_FRAGMENT` (= mapper), `ervaring`/`gewend`/`voorkeur`/`telling` (= zone-ervaring), `gevoeligheid` (= zone-gevoeligheid).

Ook al gedekt door bestaande lagen, dus niet als module bouwen: `habit_engine` (Layer 2), `decision_engine` (interrupt-score), `belief_revision` (contradiction_checker), `preference_evolution` (`modules/preferences`), `trait_adaptation` (adaptive learning), `cognitive_load` en `mental_fatigue` (`overstimulation`), `emotional_recovery` (decay + herstelzin), `emotional_expression` (tone + injector), `self_model` (self_architecture), `attention_engine` (Layer 5 + focus_detector), `working_memory` (`last_context`, `pending_question`), `curiosity_engine` (6.2), `social_comfort` (`comfort_with_others`).

Bewust niet bouwen: `hydration_state`, `comfort_environment`, `body_coordination`, `sleep_state`, `emotional_regulation`, `mood_history`, `social_awareness`, `relationship_context`, `social_boundaries`, `privacy_awareness`, `conversation_dynamics`, `experience_weighting`.

Posture, movement en sensory awareness pas ná fase 12, en alleen als de avatar gekoppeld is — zonder lezer is het decoratie.

## Volgorde in één regel

0 → 1 → 2 → 3 → 4 → 5 → 6 → 7 → 8 → 9 → 10 → 11 → 12.