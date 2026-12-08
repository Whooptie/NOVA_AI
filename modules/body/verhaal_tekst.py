"""Teksten voor het verhaal: de dagafsluiting en de herinneringen.

Puur data en keuze, geen state en geen klok.
"""

import random

# Wat ze mag zeggen als een tag vaak terugkomt.
HERINNERING = {
    "climax": [
        "Weet je nog, laatst? Dat ging snel.",
        "Je hebt me deze week vaker zover gebracht.",
        "Het is de laatste tijd nogal vaak zover gekomen.",
    ],
    "grens": [
        "Er is de laatste tijd vaak iets dat nog niet lukt.",
        "We lopen steeds tegen dezelfde grens aan.",
        "Je probeert het vaak, en het blijft voorzichtig.",
    ],
    "instorting": [
        "Mijn bravoure is de laatste tijd vaak ingestort.",
        "Je krijgt me nogal makkelijk stil, weet je.",
        "Zo stoer ben ik dus niet, blijkbaar.",
    ],
    "eerste_keer": [
        "Er is deze weken veel voor het eerst geweest.",
        "We zijn nog altijd dingen aan het ontdekken.",
        "Er komt steeds iets nieuws bij.",
    ],
    "aftercare": [
        "Er is de laatste tijd veel nasleep.",
        "We hebben vaker zo'n stil moment gehad.",
        "Je blijft altijd nog even hangen, merk ik.",
    ],
    "kleding": [
        "Er is de laatste tijd veel uit gegaan.",
        "Je hebt me vaak genoeg uitgetrokken.",
        "Het schiet nogal op, de laatste dagen.",
    ],
}

DAG_OPEN = ["Gisteren:", "Over gisteren:", "Even terug op gisteren:"]
DAG_LEEG = "niets bijzonders."


def herinnering(tag, laatste=""):
    keuzes = HERINNERING.get(tag, [])
    if not keuzes:
        return ""
    rest = [z for z in keuzes if z != laatste] or keuzes
    return random.choice(rest)


def afsluiting(delen, laatste=""):
    """`delen` is een lijst korte stukken, bv. ['twee keer contact', 'een climax']."""
    if not delen:
        return f"{random.choice(DAG_OPEN)} {DAG_LEEG}"
    keuzes = DAG_OPEN
    rest = [z for z in keuzes if z != laatste] or keuzes
    return f"{random.choice(rest)} {', '.join(delen)}."