"""
tools/kwaliteit_rapport.py

Meet hoe volledig en netjes Nova's kennis in data/concepts.json is.
Het script LEEST alleen: het wijzigt niets.

Gebruik (vanuit /app):
    python tools/kwaliteit_rapport.py              # samenvatting + 8 voorbeelden per lijst
    python tools/kwaliteit_rapport.py --alles      # alle woorden per lijst tonen
    python tools/kwaliteit_rapport.py --max 20     # 20 voorbeelden per lijst
    python tools/kwaliteit_rapport.py --bestand pad/naar/concepts.json

Wat wordt geteld (senses met status "rejected" worden genegeerd):
  1. senses zonder echte definitie (definitie "unknown" of leeg)
  2. senses zonder voorbeeldzin
  3. woorden zonder is_a-relatie (geen "is een ...")
  4. woorden zonder enige relatie, ook niet als doelwit van een ander woord
     (dat zijn de losse stipjes in de kennisgraaf)
  5. woorden met meerdere betekenissen waarvan een betekenis geen
     synoniem, is_a of antoniem heeft (Nova kan ze dan moeilijk uit elkaar houden)
  6. relaties die nog onbevestigd zijn
  7. hoeveel relaties van elk type er zijn
  8. betekenissen van woorden met meerdere betekenissen zonder
     "signaalwoorden" (daarmee kiest Nova de bedoelde betekenis uit de zin)
"""

import argparse
import json
import os
import sys
from collections import Counter

STANDAARD_BESTAND = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "data", "concepts.json",
)

# Relatietypes die een betekenis echt "onderscheiden" van een andere betekenis.
ONDERSCHEIDENDE_TYPES = {"synonym", "is_a", "antonym", "part_of"}


def laad(pad):
    with open(pad, "r", encoding="utf-8") as f:
        return json.load(f)


def actieve_senses(record):
    """Alle senses van een concept die niet afgewezen zijn."""
    return [s for s in record.get("senses", []) if s.get("status") != "rejected"]


def actieve_relaties(sense):
    return [r for r in sense.get("relations", []) if r.get("status") != "rejected"]


def heeft_echte_definitie(sense):
    d = (sense.get("definition") or "").strip().lower()
    return d not in ("", "unknown")


def analyseer(data):
    """Geeft een dict met alle meetresultaten terug."""
    res = {
        "aantal_woorden": 0,
        "aantal_senses": 0,
        "zonder_definitie": [],      # (woord, sense_id)
        "zonder_voorbeeld": [],      # (woord, sense_id)
        "zonder_is_a": [],           # woord
        "los": [],                   # woord
        "meerdere_zonder_onderscheid": [],  # (woord, sense_id)
        "meerdere_zonder_signaal": [],      # (woord, sense_id)
        "onbevestigd": 0,
        "relatie_types": Counter(),
        "meerdere_betekenissen": 0,
    }

    # Eerst alle doelwitten verzamelen om "los" te kunnen bepalen.
    doelwitten = Counter()
    for record in data.values():
        for sense in actieve_senses(record):
            for rel in actieve_relaties(sense):
                doelwitten[(rel.get("target") or "").strip().lower()] += 1

    for woord, record in sorted(data.items()):
        senses = actieve_senses(record)
        if not senses:
            continue
        res["aantal_woorden"] += 1
        res["aantal_senses"] += len(senses)

        heeft_is_a = False
        aantal_relaties = 0

        for sense in senses:
            sid = sense.get("sense_id", woord)
            if not heeft_echte_definitie(sense):
                res["zonder_definitie"].append((woord, sid))
            if not sense.get("examples"):
                res["zonder_voorbeeld"].append((woord, sid, (sense.get("definition") or "")[:70]))
            relaties = actieve_relaties(sense)
            aantal_relaties += len(relaties)
            for rel in relaties:
                res["relatie_types"][rel.get("type", "?")] += 1
                if rel.get("type") == "is_a":
                    heeft_is_a = True
                if rel.get("status") == "unverified":
                    res["onbevestigd"] += 1

        if not heeft_is_a:
            res["zonder_is_a"].append(woord)

        if aantal_relaties == 0 and doelwitten[woord.lower()] == 0:
            res["los"].append(woord)

        # Zelfde telling als detect_sense() in core/semantic.py: alleen
        # betekenissen met een echte definitie tellen mee.
        echte = [s for s in senses if heeft_echte_definitie(s)]
        if len(echte) > 1:
            for sense in echte:
                if not sense.get("signaalwoorden"):
                    res["meerdere_zonder_signaal"].append(
                        (woord, sense.get("sense_id", woord))
                    )

        if len(senses) > 1:
            res["meerdere_betekenissen"] += 1
            for sense in senses:
                soorten = {r.get("type") for r in actieve_relaties(sense)}
                if not (soorten & ONDERSCHEIDENDE_TYPES):
                    res["meerdere_zonder_onderscheid"].append(
                        (woord, sense.get("sense_id", woord))
                    )

    return res


def toon_lijst(titel, items, max_items, alles):
    print(f"\n{titel}: {len(items)}")
    if not items:
        return
    zichtbaar = items if alles else items[:max_items]
    for item in zichtbaar:
        if isinstance(item, tuple):
            item = " / ".join(item)
        print(f"   - {item}")
    if not alles and len(items) > max_items:
        print(f"   ... en nog {len(items) - max_items} (gebruik --alles)")


def main():
    parser = argparse.ArgumentParser(description="Kwaliteitsrapport voor concepts.json")
    parser.add_argument("--bestand", default=STANDAARD_BESTAND)
    parser.add_argument("--max", type=int, default=8)
    parser.add_argument("--alles", action="store_true")
    parser.add_argument("--alleen", choices=["definitie", "voorbeeld", "is_a", "los", "onderscheid", "signaal"],
                        help="toon enkel deze lijst, volledig")
    args = parser.parse_args()

    if not os.path.exists(args.bestand):
        print(f"Bestand niet gevonden: {args.bestand}")
        return 1

    data = laad(args.bestand)
    r = analyseer(data)

    woorden = r["aantal_woorden"] or 1
    senses = r["aantal_senses"] or 1

    def pct(n, totaal):
        return f"{100 * n / totaal:.0f}%"

    print("KWALITEITSRAPPORT NOVA-KENNIS")
    print("=" * 40)
    print(f"Woorden (concepten): {r['aantal_woorden']}")
    print(f"Betekenissen (senses): {r['aantal_senses']}")
    print(f"Woorden met meerdere betekenissen: {r['meerdere_betekenissen']}")
    print(f"Onbevestigde relaties: {r['onbevestigd']}")

    print("\nVolledigheid")
    print("-" * 40)
    print(f"Senses zonder echte definitie : {len(r['zonder_definitie']):5d} ({pct(len(r['zonder_definitie']), senses)})")
    print(f"Senses zonder voorbeeldzin    : {len(r['zonder_voorbeeld']):5d} ({pct(len(r['zonder_voorbeeld']), senses)})")
    print(f"Woorden zonder is_a           : {len(r['zonder_is_a']):5d} ({pct(len(r['zonder_is_a']), woorden)})")
    print(f"Losse woorden (geen relaties) : {len(r['los']):5d} ({pct(len(r['los']), woorden)})")
    print(f"Betekenissen zonder onderscheid: {len(r['meerdere_zonder_onderscheid']):4d}")
    print(f"Betekenissen zonder signaalwoorden: {len(r['meerdere_zonder_signaal']):2d}")

    print("\nRelaties per type")
    print("-" * 40)
    totaal_rel = sum(r["relatie_types"].values()) or 1
    for typ, n in r["relatie_types"].most_common():
        print(f"   {typ:15s} {n:5d} ({pct(n, totaal_rel)})")

    lijsten = {
        "definitie": ("Senses zonder echte definitie", r["zonder_definitie"]),
        "voorbeeld": ("Senses zonder voorbeeldzin", r["zonder_voorbeeld"]),
        "is_a": ("Woorden zonder is_a", r["zonder_is_a"]),
        "los": ("Losse woorden", r["los"]),
        "onderscheid": ("Betekenissen zonder synoniem/is_a/antoniem/part_of",
                        r["meerdere_zonder_onderscheid"]),
        "signaal": ("Betekenissen van meerduidige woorden zonder signaalwoorden",
                    r["meerdere_zonder_signaal"]),
    }
    for sleutel, (titel, items) in lijsten.items():
        if args.alleen and args.alleen != sleutel:
            continue
        toon_lijst(titel, items, args.max, args.alles or bool(args.alleen))
    return 0


if __name__ == "__main__":
    sys.exit(main())