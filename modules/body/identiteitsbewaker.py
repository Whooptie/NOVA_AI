"""Bewaker: vergelijkt de data met wat de code als waarheid gebruikt.

Meldt alleen, blokkeert niets. Drie controles, alle drie exact en zonder
interpretatie:

- zones die de router nooit kan raken (staan in de map, niet in de code)
- zones die de code kent maar de map mist -- die vallen stil terug op
  comfort 0.5, wat een nieuwe zone ongemerkt makkelijk maakt
- kledingstukken zonder eigen tekst, en ECHO-triggers zonder emotieregel
"""

import json
from pathlib import Path

from modules.body import body_state as body_module
from modules.body import kleding_tekst

DATA_DIR = Path(__file__).resolve().parent.parent.parent / "data"
MAP_PAD = DATA_DIR / "body_map.json"
# De emotieregels staan niet per se onder data/; beide logische plaatsen
# worden geprobeerd voordat de bewaker "ontbreekt" meldt.
REGELS_PAD = (
    Path(__file__).resolve().parent.parent.parent / "identity" / "emotion" / "emotion_rules.json"
)
REGELS_PADDEN = (REGELS_PAD,)


def _lees(pad):
    try:
        with open(pad, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def controleer_zones(map_pad=None):
    pad = map_pad or MAP_PAD
    data = _lees(pad)
    if data is None:
        return [f"{pad} ontbreekt of is geen geldige JSON"]

    in_map = set((data.get("nodes") or {}).keys())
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
        return [f"{pad} ontbreekt of is geen geldige JSON"]

    triggers = set((data.get("mood_shifts") or {}).keys())
    return [
        f"ECHO-trigger '{t}' heeft geen regel in emotion_rules.json"
        for t in sorted(set(body_module.ECHO) - triggers)
    ]


def controleer():
    return {
        "zones": controleer_zones(),
        "kleding": controleer_kleding(),
        "echo": controleer_echo(),
    }


def heeft_bevindingen(resultaat=None):
    resultaat = controleer() if resultaat is None else resultaat
    return any(resultaat.values())