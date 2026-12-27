"""Wall: one plain pour of concrete with a splayed foot; all 16 joins."""
from .common import Model

H = 40


def wall():
    m = Model("stone-wall", (1, 1), "pipe")
    hub = m.part("hub")
    hub.box((4, 0, 4), (28, 6, 28), "foot")
    hub.box((8, 6, 8), (24, H, 24), "stem")
    arms = {"north": (((4, 0, 0), (28, 6, 4)), ((8, 6, 0), (24, H, 8)), ("east", "west", "up")),
            "south": (((4, 0, 28), (28, 6, 32)), ((8, 6, 24), (24, H, 32)), ("east", "west", "up")),
            "west": (((0, 0, 4), (4, 6, 28)), ((0, 6, 8), (8, H, 24)), ("north", "south", "up")),
            "east": (((28, 0, 4), (32, 6, 28)), ((24, 6, 8), (32, H, 24)), ("north", "south", "up"))}

    def arm(p, side):
        foot, stem, faces = arms[side]
        p.box(*foot, "foot", only=faces)
        p.box(*stem, "stem", only=faces)
    m.connect(None, arm)
    return m


def models():
    return [wall()]
