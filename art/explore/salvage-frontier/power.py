"""Power: porcelain on timber or graphite, and the only hazard stripes in the mod."""
from kit import Model
import painters as P


# ---- Wreck: a timber pole with one braced side arm: a gamma, never a T -----------------
def small_pole():
    m = Model("small-electric-pole", (1, 1), "none")
    p = m.part("pole")
    drum = P.sheet("hull", 1) + P.hazard(1, 2, "yellow_f", 1)       # a salvaged drum filled with concrete
    p.box((5, 0, 5), (11, 4, 11), drum, up=P.plain("hull", 2) + P.rect(1, 1, 4, 4, "concrete", 1))
    p.box((7, 4, 7), (10, 40, 10), P.timber(2))
    p.box((6, 40, 6), (11, 41, 11), P.plain("zinc", 1), up=P.plain("zinc", 2))      # rain cap
    p.box((6, 33, 10), (16, 35, 12), P.timber(4))                   # side arm, reaching east
    p.box((10, 27, 10), (11, 34, 11), P.plain("iron", 2), rot=("z", -45, (10, 27, 10.5)))
    for x in (11, 14):
        p.box((x, 35, 10), (x + 2, 38, 12), P.PORCELAIN, up=P.plain("glaze", 0))
    p.box((7, 41, 7), (10, 44, 10), P.PORCELAIN, up=P.plain("glaze", 0))
    return m


# ---- Works: a sealed transformer, three splayed bushings, a conservator drum ------------
def substation():
    m = Model("substation", (2, 2), "none")
    b = m.part("body")
    b.box((1, 0, 1), (31, 2, 31), P.CONCRETE, up=P.PAD)
    b.box((5, 2, 7), (27, 3, 25), P.plain("graphite", 0))
    cab = P.GRAPHITE + P.hazard(5, 2)
    b.box((4, 3, 6), (28, 20, 26), cab, south=cab + P.rect(11, 8, 1, 8, "graphite", 0) + P.strip(4, 8, 1, 7))
    b.box((5, 20, 7), (27, 21, 25), P.plain("graphite", 2), up=P.plain("graphite", 2) + P.hazard_border(2))
    fins = P.stripes(("graphite", 3), ("graphite", 0), 2, vertical=True)
    for x in (2, 28):
        b.box((x, 5, 8), (x + 2, 18, 24), fins, up=P.stripes(("graphite", 3), ("graphite", 0), 2), north=P.plain("graphite", 1), south=P.plain("graphite", 1))
    cap = P.plain("zinc", 2)
    b.box((14, 21, 14), (18, 31, 18), P.PORCELAIN)                  # bushings: one upright, two splayed
    b.box((15, 31, 15), (17, 33, 17), cap)
    for x, a in ((7, 20), (21, -20)):
        with b.rotated("z", a, (x + 2, 21, 16)):
            b.box((x, 21, 14), (x + 4, 31, 18), P.PORCELAIN)
            b.box((x + 1, 31, 15), (x + 3, 33, 17), cap)
    b.cyl((8, 26, 10), 3, 16, P.rows("graphite", [3, 2, 1, 1, 0, 0]), axis="x", cap=P.plain("graphite", 1))     # conservator
    for x in (10, 20):
        b.box((x, 21, 9), (x + 2, 23, 11), P.plain("graphite", 1))
    return m


def models():
    return [small_pole(), substation()]
