"""Power: a timber distribution pole and a pad-mounted oil transformer."""
from .common import Model


def insulator(b, x, y, z, h=6):
    b.box((x, y, z), (x + 4, y + h, z + 4), "insulator")


def pole():
    m = Model("small-electric-pole", (1, 1), "none")
    m.attach = {"wire": [16, 92, 16]}
    b = m.part("body")
    b.box((12, 0, 12), (20, 4, 20), "footing")
    b.box((14, 4, 14), (18, 88, 18), "post")
    b.box((4, 80, 14), (28, 84, 18), "crossarm")
    for x, deg in ((8, 45), (22, -45)):
        b.box((x, 70, 16), (x + 2, 82, 18), "brace", rot=("z", deg, (x + 1, 76, 17)))
    for x in (4, 24):
        insulator(b, x, 84, 14)
    insulator(b, 14, 88, 14)
    return m


def substation():
    m = Model("substation", (2, 2), "none")
    m.attach = {"wire": [32, 92, 28]}
    b = m.part("body")
    b.box((2, 0, 2), (62, 4, 62), "foundation")
    b.box((14, 4, 18), (50, 44, 46), "tank")
    b.box((12, 44, 16), (52, 46, 48), "lid")
    for z in (20, 26, 34, 40):
        b.box((2, 8, z), (14, 40, z + 2), "fin")                # radiator fins
        b.box((50, 8, z), (62, 40, z + 2), "fin")
    for x in (2, 50):
        b.box((x, 38, 20), (x + 12, 40, 42), "fin_header")
    b.cyl((18, 52, 22), 4, 28, "conservator", axis="x")
    for x in (22, 38):
        b.box((x, 46, 20), (x + 2, 48, 24), "conservator_leg")
    for x in (18, 30, 42):
        insulator(b, x, 46, 38, 16)
        insulator(b, x, 86, 26)
    b.box((30, 46, 26), (34, 86, 30), "takeoff_post")
    b.box((18, 82, 26), (46, 86, 30), "takeoff_post")
    b.box((26, 4, 46), (38, 20, 52), "cabinet")
    return m


def models():
    return [pole(), substation()]
