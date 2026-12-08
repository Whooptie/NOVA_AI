"""Bewaker: vergelijkt de data met wat de code als waarheid gebruikt.

Meldt alleen, blokkeert niets. Zes controles. De eerste vier zijn exact en
zonder interpretatie; de vijfde is een tekstcontrole op body_state.py, de
zesde kijkt of de inrichtingsbestanden bestaan:

- zones die de router nooit kan raken (staan in de map, niet in de code)
- zones die de code kent maar de map mist -- die vallen stil terug op
  comfort 0.5, wat een nieuwe zone ongemerkt makkelijk maakt
- kledingstukken zonder eigen tekst, en ECHO-triggers zonder emotieregel
"""

import json
from pathlib import Path

from modules.body import body_state as body_module
from modules.body import kleding_tekst
from modules.body import verhaal as verhaal_module

DATA_DIR = Path(__file__).resolve().parent.parent.parent / "data"
MAP_PAD = DATA_DIR / "body_map.json"
BODY_PAD = Path(body_module.__file__)

# Inrichting, geen sessie: deze bestanden zijn de kaart en de kast. Zonder
# één ervan laadt de module die ze leest niet eens.
VERPLICHT = ("body_map.json", "body_appearance.json", "kleding.json")
# De emotieregels staan niet per se onder data/; beide logische plaatsen
# worden geprobeerd voordat de bewaker "ontbreekt" meldt.
REGELS_PAD = (
    Path(__file__).resolve().parent.parent.parent / "identity" / "emotion" / "emotion_rules.json"
)
REGELS_PADDEN = (REGELS_PAD,)


def _lees(pad):
    """Leest een JSON-object. Alles wat geen object is, telt als onleesbaar."""
    try:
        with open(pad, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def controleer_zones(map_pad=None):
    pad = map_pad or MAP_PAD
    data = _lees(pad)
    if data is None:
        return [f"{map_pad or MAP_PAD} ontbreekt, is geen geldige JSON of is geen object"]
    nodes = data.get("nodes") if isinstance(data.get("nodes"), dict) else {}
    in_map = set(nodes)
    in_code = set(body_module.ZONE_WOORDEN)

    return (
        [
            f"zone '{z}' staat in de map maar de router kent ze niet"
            for z in sorted(in_map - in_code)
        ]
        + [
            f"zone '{z}' bestaat in de code maar niet in de map "
            f"(comfort valt terug op 0.5)"
            for z in sorted(in_code - in_map)
        ]
    )


def controleer_kleding():
    """Elk stuk moet eigen tekst hebben voor uit en voor aan."""
    items = set(kleding_tekst.UIT) | set(kleding_tekst.AAN)
    uit = []
    for item in sorted(items):
        if item not in kleding_tekst.UIT:
            uit.append(f"kledingstuk '{item}' heeft geen tekst voor 'uit'")
        if item not in kleding_tekst.AAN:
            uit.append(f"kledingstuk '{item}' heeft geen tekst voor 'aan'")
    return uit


def controleer_echo(regels_pad=None):
    """Een ECHO-trigger zonder emotieregel kan nooit vuren."""
    pad = regels_pad
    if pad is None:
        pad = next((p for p in REGELS_PADDEN if p.exists()), REGELS_PADDEN[0])
    data = _lees(pad)
    if data is None:
        return [f"{pad} ontbreekt, is geen geldige JSON of is geen object"]
    shifts = data.get("mood_shifts") if isinstance(data.get("mood_shifts"), dict) else {}
    triggers = set(shifts)
    return [
        f"ECHO-trigger '{t}' heeft geen regel in emotion_rules.json"
        for t in sorted(set(body_module.ECHO) - triggers)
    ]


def controleer_schaduw():
    """Zones waarvan elk woord al door een eerder woord gevat wordt.

    De router kijkt in volgorde en met substringmatch: een woord dat een
    eerder woord bevat, haalt zijn eigen zone nooit. Alleen als ALLE woorden
    van een zone zo verdwijnen, is de zone onbereikbaar.
    """
    eerder = []
    uit = []
    for zone, woorden in body_module.ZONE_WOORDEN.items():
        if not any(not any(e in w for e in eerder) for w in woorden):
            uit.append(f"zone '{zone}' wordt volledig overschaduwd door een eerdere zone")
        eerder += list(woorden)
    return uit


def controleer_tags():
    """Elke tag moet iets zijn dat body_state.py echt publiceert: een klasse,
    of een eigen veld op body_reactie (`instorting`).

    Anders staat de tag in TAGS zonder dat iets hem ooit zet, en dan is de
    filter onbereikbaar. Grof maar eerlijk: het letterlijke woord moet in het
    bestand staan, dus een vermelding in commentaar telt ook mee. Wie het
    strenger wil, moet de tag via een echte aanraking door body_state jagen.
    """
    try:
        bron = BODY_PAD.read_text(encoding="utf-8")
    except OSError:
        return [f"{BODY_PAD} niet te lezen"]
    return [
        f"tag '{tag}' heeft geen klasse '{klasse}' in body_state.py"
        for tag, klasse in sorted(verhaal_module.TAGS.items())
        if f'"{klasse}"' not in bron
    ]


def controleer_bestanden():
    """De inrichtingsbestanden moeten er staan, los van de sessiebestanden."""
    return [
        f"inrichtingsbestand data/{naam} ontbreekt"
        for naam in VERPLICHT
        if not (DATA_DIR / naam).is_file()
    ]


def controleer():
    return {
        "bestanden": controleer_bestanden(),
        "zones": controleer_zones(),
        "kleding": controleer_kleding(),
        "echo": controleer_echo(),
        "schaduw": controleer_schaduw(),
        "tags": controleer_tags(),
    }


def heeft_bevindingen(resultaat=None):
    resultaat = controleer() if resultaat is None else resultaat
    return any(resultaat.values())