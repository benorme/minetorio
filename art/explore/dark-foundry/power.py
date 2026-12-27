"""Power: the timber pole and the pad transformer."""
from kit import Model
from kit.paint import solid
import painters as P

SIDES4 = ("north", "south", "east", "west")
SIDES5 = ("up",) + SIDES4


def pole():
    """A creosoted timber pole: crossarm, three porcelain insulators, a caged yard lamp."""
    m = Model("small-electric-pole", (1, 1), "none")
    m.attach = {"wire": [8, 47, 8]}
    p = m.part("pole")
    p.box((6, 0, 6), (10, 2, 10), solid("timber", 0), only=SIDES5)                   # tarred collar
    p.box((7, 2, 7), (9, 44, 9), P.timber(), only=SIDES4)
    p.box((2, 38, 7), (14, 40, 9), P.timber(1), only=SIDES5 + ("down",))             # crossarm
    for x in (2, 12):
        p.box((x, 40, 7), (x + 2, 43, 9), P.porcelain(), only=SIDES5)
    p.box((7, 44, 7), (9, 47, 9), P.porcelain(), only=SIDES5)
    p.box((8, 33, 9), (9, 34, 12), solid("iron", P.SHADE), only=("up", "east", "west", "down"))   # lamp bracket
    p.box((7, 31, 11), (9, 33, 13), P.lamp("filament"), glow=True)                   # caged bulb, no shade: it shows from above
    return m


def substation():
    """An oil-filled pad transformer: finned tank, conservator drum, three ribbed
    bushings under a copper bus bar, a lamp on a post."""
    m = Model("substation", (2, 2), "none")
    m.attach = {"wire": [25, 46, 18]}
    b = m.part("body")
    b.box((0, 0, 0), (32, 3, 32), P.pad(), up=P.pad_top((21, 20, 11, 12)))
    b.box((6, 3, 8), (26, 25, 24), P.tank_iron(), up=P.iron_top(P.IRON, 2, seam=10), south=P.tank_iron("s"))
    b.box((2, 7, 8), (6, 23, 24), P.fins())                                          # radiator banks
    b.box((26, 7, 8), (30, 23, 24), P.fins())
    b.cyl((7, 30, 11), 3, 18, P.conservator(), axis="x", cap=solid("iron", P.SHADE))  # conservator
    for x in (9, 21):
        b.box((x, 25, 10), (x + 2, 27, 12), solid("iron", P.SHADE))
    for x in (8, 14, 20):                                                             # bushings
        b.box((x, 25, 16), (x + 4, 37, 20), P.ribbed_stack("porcelain", 1), up=solid("porcelain", 2), only=SIDES5, solid=False)
    b.box((9, 37, 17), (26, 39, 19), P.sheet("copper", 1))                           # bus bar
    b.box((24, 25, 17), (26, 44, 19), solid("iron", P.EDGE))                         # wire post
    b.box((24, 44, 17), (26, 46, 19), P.porcelain(), only=SIDES5)
    b.box((27, 3, 26), (29, 30, 28), P.sheet("iron", P.SHADE), only=SIDES4)          # lamp post at the front-right corner
    b.box((27, 30, 26), (29, 32, 28), P.lamp("sodium"), glow=True)
    b.box((26, 32, 25), (30, 33, 29), solid("iron", P.SHADE))                        # its cap
    return m


def models():
    return [pole(), substation()]
