# modules/help/topics/lichaam.py
#
# "help lichaam" -- alles rond Nova's lichaam: aanraking, zones, kleding,
# feedback, closeness en het lichamelijke verhaal (fase 10).
#
# HOE VOEG JE LATER IETS TOE?
# Maak onderaan een nieuwe sectie (zelfde vorm als AANRAKING) en zet die in
# SECTIES. Meer hoef je niet te doen: "help lichaam" toont ze automatisch.
# Aliassen horen in help.py ("lichaam", "body", "verhaal").

BREEDTE = 42   # kolom waarin de uitleg tussen haakjes begint

AANRAKING = {
    "kop": "🤍 AANRAKING EN ZONES",
    "module": "body_state",
    "commando's": [
        ("streel mijn rug", "ook: aai, wrijf, raak — de zone volgt uit je zin"),
        ("raak je tepels aan", "links en rechts zijn aparte zones"),
        ("ik wrijf over je vulva", "ook: clitoris, venusheuvel, billen, benen, torso"),
        ("ga dieper", "penetratie; ook: erin, schuif in, diep"),
        ("harder", "of: hard, sneller"),
        ("zachter", "ook: trager, langzamer, rustiger, of 'niet zo hard'"),
        ("stop", "remt 2 tot 5 minuten; ook: wacht, au, te veel (los 'nee' gaat naar haar vraag)"),
    ],
    "goed om te weten": [
        "Elke zone heeft een eigen gewenningsdrempel: een nieuwe zone is trager, een",
        "bekende zone gaat sneller. Dat leert ze zelf, je hoeft niets in te stellen.",
        "Een te snelle sprong op een harde grens geeft 'grens', 'pijn' of 'te_strak'",
        "in plaats van een vloeiende reactie. Zachter gaan helpt, opnieuw proberen ook.",
        "Na een hoogtepunt is ze 8 minuten overgevoelig en 10 minuten in nazinderen;",
        "aftercare komt vanzelf, in stilte of afwerend, afhankelijk van hoe diep het zat.",
        "Closeness stijgt alleen door jouw expliciete woorden (fijn, blijf zo, te ruw)",
        "en zakt vanzelf met 0,004 per minuut. Aanwezigheid alleen doet niets.",
    ],
}

KLEDING = {
    "kop": "👕 KLEDING",
    "module": "kleding",
    "commando's": [
        ("wat heb je aan", "de huidige stand, zonder iets te veranderen"),
        ("trek je shirt uit", "ook: topje, hoodie, shortje, slipje"),
        ("je short los", "ook: open, knoop"),
        ("shirt omhoog", "ook: opzij, hoger, verschuif"),
        ("trek je short terug aan", "ook: aan, aandoen"),
    ],
    "goed om te weten": [
        "Kleding is een eigen laag: uit of verschoven maakt zones bereikbaar die",
        "er anders niet zijn, en 'uit' wordt als gebeurtenis in het verhaal bewaard.",
        "Wat ze draagt staat in data/kleding.json en is per stuk in te stellen.",
    ],
}

VERHAAL = {
    "kop": "📖 VERHAAL (wat ze van zichzelf onthoudt)",
    "module": "verhaal",
    "commando's": [
        ("verhaal", "overzicht: aantal regels, per tag, vandaag, overgeslagen"),
        ("verhaal laatste 20", "de laatste regels, standaard 10"),
        ("verhaal vandaag", "alleen vandaag, met de teller van de dagcap"),
        ("verhaal tag grens", "de laatste 20 regels met die tag"),
        ("verhaal tags", "de tags die ze kent, met hun aantal"),
    ],
    "goed om te weten": [
        "Tags: climax, grens, instorting, eerste_keer, kleding, aftercare. Wat geen",
        "tag heeft, komt er niet in — de tag is het filter, niet een extra veld.",
        "Max 20 regels per dag; wat erboven valt wordt geteld in plaats van bewaard.",
        "De afsluitende regel van gisteren komt pas bij de eerste aanraking van vandaag,",
        "en alleen als gisteren minstens twee regels had. Geen timer, geen sessie-einde.",
        "Alles staat in data/verhaal.jsonl, append-only, en wordt nooit opgeruimd.",
        "Een herinnering komt boven bij aanraking, hoogstens één per 7 dagen per tag,",
        "alleen tussen 09:00 en 21:00, en pas vanaf drie gelijke gebeurtenissen.",
    ],
}

TOESTAND = {
    "kop": "🌡️ HAAR TOESTAND (gewone vragen, geen poort)",
    "module": None,
    "commando's": [
        ("hoe voelt je lichaam", "vitals, modus en waar ze staat"),
        ("ben je nat", "vochtigheid, blozen en opwinding in cijfers"),
        ("wat voel je nu", "vraagt naar de staat, niet naar een handeling"),
    ],
    "goed om te weten": [
        "Deze gaan via de gewone chat: de router hoeft ze niet te herkennen, Nova",
        "antwoordt uit haar eigen staat. Ze staan hier zodat je ze niet vergeet.",
    ],
}

DOELEN = {
    "kop": "🎯 DOELEN (iets willen, klein gehouden)",
    "module": "doelen",
    "commando's": [
        ("doel: samen douchen", "een doel van jou; ook: ik wil nog eens mijn rug"),
        ("doel klaar", "sluit het laatste doel dat ze voorstelde"),
        ("doel laat maar", "sluit het ook, maar zonder dat het gehaald is"),
        ("doelen", "de open doelen met hun teller (console)"),
    ],
    "goed om te weten": [
        "Max drie open. Een doel sterft na drie voorstellen of drie dagen, wat eerst komt,",
        "met zes uur rust en alleen tussen 09:00 en 21:00. Ze voert niets uit, ze stelt voor.",
        "Ze bedenkt er ook zelf, uit haar eigen staat: een zone waar ze nieuwsgierig naar is",
        "of een grens waar ze bijna aan toe is. Hooguit één zo'n eigen doel per dag.",
    ],
}

SECTIES = [AANRAKING, TOESTAND, KLEDING, VERHAAL, DOELEN]


def alle_commandos(module=None):
    """Alle voorbeeldcommando's (eventueel enkel van de sectie met deze module). Voor de tests."""
    uit = []
    for sectie in SECTIES:
        if module is not None and sectie.get("module") != module:
            continue
        uit.extend(commando for commando, _ in sectie["commando's"])
    return uit


def _regel(commando, uitleg):
    if not uitleg:
        return f"  {commando}"
    return f"  {commando.ljust(BREEDTE)} ({uitleg})"


def _sectie_tekst(sectie):
    regels = [sectie["kop"], ""]
    regels.extend(_regel(c, u) for c, u in sectie["commando's"])
    noten = sectie.get("goed om te weten") or []
    if noten:
        regels.extend(["", "ℹ️ GOED OM TE WETEN"])
        regels.extend(f"  {n}" for n in noten)
    return "\n".join(regels)


def get_help():
    delen = [_sectie_tekst(s) for s in SECTIES]
    delen.append("❓ ANDERE HELP\n  help               (algemeen overzicht)\n  help debug         (console-commando's, incl. brein link)")
    return "\n\n".join(delen).strip()