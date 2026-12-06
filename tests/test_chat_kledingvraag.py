from modules.chat.chat import ChatModule


class NepKleding:
    def snapshot(self):
        return {"items": {"short": "aan", "slipje": "aan", "hoodie": "uit"}}

    def is_naakt(self):
        return False


class NepBus:
    def __init__(self):
        self.modules = {"kleding": NepKleding()}
        self.uit = []

    def publish(self, naam, data=None):
        self.uit.append((naam, data))


def test_kledingvraag_noemt_enkel_wat_aan_is():
    c = ChatModule.__new__(ChatModule)
    c.event_bus = NepBus()
    c.on_kledingvraag({})
    tekst = c.event_bus.uit[0][1]["text"]
    assert "short" in tekst
    assert "slipje" in tekst
    assert "hoodie" not in tekst


def test_kledingvraag_bij_naakt():
    c = ChatModule.__new__(ChatModule)
    c.event_bus = NepBus()
    c.event_bus.modules["kleding"] = type(
        "K", (), {"snapshot": lambda s: {"items": {}}, "is_naakt": lambda s: True}
    )()
    c.on_kledingvraag({})
    assert "naakt" in c.event_bus.uit[0][1]["text"]


def test_kledingvraag_met_lege_lijst():
    c = ChatModule.__new__(ChatModule)
    c.event_bus = NepBus()
    c.event_bus.modules["kleding"] = type(
        "K", (), {"snapshot": lambda s: {"items": {}}, "is_naakt": lambda s: False}
    )()
    c.on_kledingvraag({})
    assert "ligt uit" in c.event_bus.uit[0][1]["text"]