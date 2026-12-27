"""Storage: a steel stillage with fork pockets."""
from .common import Model


def chest():
    m = Model("steel-chest", (1, 1), "none")
    b = m.part("body")
    b.box((4, 0, 2), (10, 4, 30), "runner")
    b.box((22, 0, 2), (28, 4, 30), "runner")
    b.box((4, 4, 4), (28, 24, 28), "body")
    b.box((2, 24, 2), (30, 28, 30), "lid")
    for x in (2, 26):
        for z in (2, 26):
            b.box((x, 28, z), (x + 4, 30, z + 4), "stacking_cup")
    return m


def models():
    return [chest()]
