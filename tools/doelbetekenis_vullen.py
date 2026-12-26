# tools/doelbetekenis_vullen.py
#
# Punt 65 -- eenmalig: vul "target_sense_id" in bij bestaande relaties waarvan het
# doelwoord precies 1 betekenis heeft (bv. "kelder is_a gebouw#1"). Doelwoorden met
# meerdere betekenissen (kamer, oog, been, licht, ...) blijven leeg: daar kan Nova niet
# raden welke betekenis bedoeld is. Nieuwe relaties krijgen het veld vanzelf.
#
# De logica staat in core/doelbetekenis.py (met tests). Dit script leest en schrijft
# data/concepts.json.
#
# Gebruik (vanuit de projectmap, in de container):
#   python tools/doelbetekenis_vullen.py                      # proefrun: alleen tellen
#   python tools/doelbetekenis_vullen.py --toon-dubbelzinnig  # ook de lijst die leeg blijft
#   python tools/doelbetekenis_vullen.py --schrijf            # echt in concepts.json zetten
#   python tools/doelbetekenis_vullen.py --bestand pad/naar/concepts.json
#
# BELANGRIJK bij --schrijf: stop Nova eerst (typ exit). Nova overschrijft concepts.json
# met haar eigen stand zolang ze draait. Het script maakt eerst een reservekopie
# (concepts.json.voor_doelbetekenis) en schrijft daarna atomisch (tijdelijk bestand,
# dan vervangen), zodat een onderbroken run het bestand nooit half achterlaat.
# Daarna: start Nova opnieuw en voer python -m pytest -q uit.

import argparse
import json
import os
import shutil
import sys
from collections import Counter

PROJECT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT not in sys.path:
    sys.path.insert(0, PROJECT)

from core.doelbetekenis import vul_doelbetekenissen  # noqa: E402

STANDAARD_BESTAND = os.path.join(PROJECT, "data", "concepts.json")


def laad(pad):
    with open(pad, "r", encoding="utf-8") as f:
        return json.load(f)


def schrijf_atomisch(pad, concepten):
    tmp = f"{pad}.tmp{os.getpid()}"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(concepten, f, indent=2, ensure_ascii=False)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, pad)


def toon_resultaat(uitkomst, toon_dubbelzinnig, schrijf):
    dubbel = uitkomst["dubbelzinnig"]
    print(f"Relaties (niet afgewezen):            {uitkomst['totaal']}")
    print(f"  hadden het veld al:                 {uitkomst['al_gevuld']}")
    werkwoord = "zijn ingevuld" if schrijf else "worden ingevuld"
    print(f"  {werkwoord}:".ljust(40) + f"{uitkomst['gevuld']}")
    print(f"  blijven leeg, dubbelzinnig doel:    {len(dubbel)}")
    print(f"  blijven leeg, doelwoord onbekend:   {uitkomst['doel_onbekend']}")
    print(f"  blijven leeg, doel zonder betekenis:{uitkomst['doel_zonder_betekenis']}")
    if dubbel:
        tel = Counter(d["doel"] for d in dubbel)
        top = ", ".join(f"{w} ({n})" for w, n in tel.most_common(12))
        print(f"\nDubbelzinnige doelwoorden (meeste eerst): {top}")
        per_status = Counter((d["status"], d["type"]) for d in dubbel)
        print("Per soort: " + ", ".join(f"{s}/{t}: {n}" for (s, t), n in per_status.most_common(6)))
    if toon_dubbelzinnig:
        print("\nDubbelzinnig (woord [betekenis] -type-> doel: opties):")
        for d in sorted(dubbel, key=lambda x: (x["doel"], x["woord"], x["sense_id"])):
            print(f"  {d['woord']} [{d['sense_id']}] -{d['type']}-> {d['doel']}: "
                  f"{', '.join(d['opties'])}  ({d['status']})")


def main():
    parser = argparse.ArgumentParser(description="Vul target_sense_id bij bestaande relaties")
    parser.add_argument("--bestand", default=STANDAARD_BESTAND)
    parser.add_argument("--schrijf", action="store_true",
                        help="echt in concepts.json schrijven (Nova eerst stoppen!)")
    parser.add_argument("--toon-dubbelzinnig", action="store_true",
                        help="toon ook de lijst relaties die leeg blijven")
    args = parser.parse_args()

    concepten = laad(args.bestand)
    uitkomst = vul_doelbetekenissen(concepten, toepassen=args.schrijf)
    toon_resultaat(uitkomst, args.toon_dubbelzinnig, args.schrijf)

    if not args.schrijf:
        print("\nProefrun: er is niets geschreven. Met --schrijf (en Nova gestopt) "
              "zet je het echt in concepts.json.")
        return 0
    if uitkomst["gevuld"] == 0:
        print("\nNiets om te schrijven.")
        return 0

    reserve = args.bestand + ".voor_doelbetekenis"
    shutil.copy2(args.bestand, reserve)
    schrijf_atomisch(args.bestand, concepten)
    print(f"\nGeschreven naar {args.bestand}. Reservekopie: {reserve}")
    print("Start Nova opnieuw (/reboot) en voer 'python -m pytest -q' uit.")
    return 0


if __name__ == "__main__":
    sys.exit(main())