"""Railway: rolling stock, signals, stops, and the track kit.

Track is gauge 18 px between rail centres, rail head at y 7, vehicles on the
centre line x = 16. Wheels turn with the `travel` driver, in tiles.
"""
import math
from tp_art import paint as P
from tp_art.kit import DARK, DECK, FIT, HULL, PIPEWORK, SLATE, STEEL, band, door, lamp, painted, stack
from tp_art.model import Model, anim
from models.defence import howitzer
from models.processing import vessel

HEAD = 7


def bogie(m, name, z, r=5):
    b = m.part(name, anim=anim("spin", (16, HEAD + r, z), (-1, 0, 0), "travel", scale=round(16 * 360 / (2 * math.pi * r))))
    for x in (6, 23):
        b.cyl((x, HEAD + r, z), r, 3, P.plate("gun", seam=0), axis="x", cap=P.plate("gun", seam=0) + P.ring(None, None, 2 * r - 2, "iron", ("worn", 3)))
    b.box((9, HEAD + r - 1, z - 1), (23, HEAD + r + 1, z + 1), P.solid("iron", 1))


def frame(m, z0, z1, wheels):
    b = m.part("body")
    b.box((5, 13, z0 + 3), (27, 18, z1 - 3), DARK + P.rivets("worn"))
    for z in (z0, z1 - 3):
        b.box((14, 13, z), (18, 17, z + 3), FIT)
    for i, (z, r) in enumerate(wheels):
        bogie(m, "axle%d" % i, z, r)
    return b


def locomotive():
    """A diesel hood unit: engine house forward, cab aft, soot everywhere."""
    m = Model("locomotive", (2, 6), "none", overhang=True)
    b = frame(m, 0, 96, [(12, 5), (24, 5), (36, 5), (62, 5), (74, 5), (86, 5)])
    b.box((3, 17, 2), (29, 20, 94), STEEL + P.rivets(), up=DECK)
    side = painted("olive") + P.vent(4, 4, 18, 9) + P.vent(-5, 4, 16, 9) + door(None, 3, 9, 13)
    b.box((7, 20, 6), (25, 38, 66), painted("olive"), east=side, west=side, up=P.plate("gun") + P.rivets(), north=painted("olive") + P.vent(None, 7, 12, 8))
    b.box((6, 23, 5), (26, 26, 67), P.enamel(4))
    b.box((4, 9, 0), (28, 18, 3), P.hazard("ochre")), b.box((9, 32, 5), (11, 34, 6), P.solid("glow", 3), glow=True), b.box((21, 32, 5), (23, 34, 6), P.solid("glow", 3), glow=True)
    for z in (14, 24):
        b.box((14, 38, z), (18, 44, z + 6), P.barrel("coal", 1), up=P.solid("coal", 0))
    b.box((10, 38, 44), (22, 41, 60), DARK, up=P.solid("coal", 1) + P.fins("gun"))
    cab = painted("olive")
    b.box((4, 20, 66), (28, 44, 88), cab, south=cab + P.panel(None, 4, 18, 8, "glass", 0), east=cab + P.panel(None, 4, 14, 8, "glass", 0), west=cab + P.panel(None, 4, 14, 8, "glass", 0),
          north=cab + P.panel(None, 2, 20, 4, "glass", 0))
    b.box((3, 44, 64), (29, 47, 90), DARK + P.rivets(), up=SLATE)
    b.box((5, 9, 42), (27, 14, 56), DARK)               # fuel tank under the frame
    return m


def cargo():
    m = Model("cargo-wagon", (2, 5), "none", overhang=True)
    b = frame(m, -6, 86, [(6, 5), (18, 5), (62, 5), (74, 5)])
    b.box((3, 18, -4), (29, 38, 84), P.fins("ochre", True, 4), up=P.plate("scale"))
    for z in range(-5, 84, 22):
        b.box((2, 18, z), (30, 40, z + 3), DARK)
    b.box((2, 26, 28), (3, 38, 50), P.plate("t2", seam=0)), b.box((29, 26, 28), (30, 38, 50), P.plate("t2", seam=0))
    b.box((8, 38, 10), (24, 40, 32), DARK, up=DARK + P.panel(None, None, 12, 18, "gun", 1)), b.box((8, 38, 46), (24, 40, 70), DARK, up=DARK + P.panel(None, None, 12, 20, "gun", 1))
    return m


def fluid():
    m = Model("fluid-wagon", (2, 5), "none", overhang=True)
    b = frame(m, -6, 86, [(6, 5), (18, 5), (62, 5), (74, 5)])
    b.cyl((16, 30, -3), 12, 86, P.barrel("rust", 2, False), axis="z", cap=PIPEWORK + P.ring(None, None, 16, "worn"))
    for z in (2, 36, 72):
        b.cyl((16, 30, z), 13, 4, P.enamel(2) if z == 36 else HULL, axis="z")
    for z in (18, 56):
        b.cyl((16, 41, z), 5, 4, FIT)
    b.box((13, 42, 22), (19, 44, 52), DECK)
    return m


def gunwagon():
    m = Model("artillery-wagon", (2, 5), "none", overhang=True)
    b = frame(m, -6, 86, [(6, 5), (18, 5), (62, 5), (74, 5)])
    b.box((3, 18, -4), (29, 24, 84), HULL + P.rivets(), up=DECK)
    b.box((2, 20, -5), (30, 22, 85), P.enamel(3))
    b.box((5, 24, 62), (27, 36, 82), DARK + P.rivets("worn"))
    b.cyl((16, 24, 40), 12, 3, FIT)
    t = m.part("head", anim=anim("swing", (16, 0, 40), (0, -1, 0), "aim", scale=360))
    howitzer(t, 16, 27, 40)
    return m


def signal(name, chain):
    """Shape: 0 clear, 1 slow, 2 stop, 3 unlit. The lit eye glows."""
    m = Model(name, (1, 1), "signal")
    b = m.part("mast")
    b.box((4, 0, 4), (12, 3, 12), P.plate("conc", seam=0))
    b.box((7, 3, 7), (9, 14, 9), HULL)
    b.box((4, 14, 5), (12, 34, 11), DARK, south=DARK, up=P.plate("t3" if chain else "t1", seam=0))
    if chain:                                           # a second, crossed blade
        b.box((1, 26, 7), (4, 30, 9), P.plate("t3", seam=0)), b.box((12, 26, 7), (15, 30, 9), P.plate("t3", seam=0))
    b.box((3, 34, 4), (13, 36, 12), P.enamel(3 if chain else 1))
    for i, (y, c) in enumerate(((16, "t2"), (22, "glow"), (28, "t4"))):
        for z in (4, 11):
            m.part("on%d_%d" % (i, z), shapes=[i]).box((6, y, z), (10, y + 4, z + 1), P.solid(c, 3) + P.spot(0, 0, c, 2), glow=True)
            m.part("off%d_%d" % (i, z), shapes=[s for s in range(4) if s != i]).box((6, y, z), (10, y + 4, z + 1), P.solid(c, 0))
    return m


def stop():
    """A station post with a name board; the boom hangs over the platform."""
    m = Model("train-stop", (2, 2), "none")
    b = m.part("post")
    b.box((3, 0, 3), (29, 3, 29), P.ashlar(), up=P.ashlar())
    b.box((13, 3, 13), (19, 8, 19), DARK), b.box((14, 8, 14), (18, 54, 18), HULL)
    b.box((2, 38, 14), (30, 48, 18), P.plate("t2", seam=0), south=P.plate("t2", seam=0) + P.raised(None, None, 22, 6, "t1", 2), north=P.plate("t2", seam=0) + P.raised(None, None, 22, 6, "t1", 2))
    b.box((12, 54, 12), (20, 60, 20), P.solid("glow", 3), glow=True), b.box((11, 60, 11), (21, 62, 21), DARK)
    b.box((12, 24, 18), (20, 32, 21), FIT + P.ring(None, None, 6, "t1", ("t1", 3)))
    b.box((5, 3, 21), (13, 9, 26), P.planks())
    return m


def support():
    """Pillar for raised track. Deck underside meets it at y 48."""
    m = Model("rail-support", (3, 3), "none")
    b = m.part("pillar")
    b.box((4, 0, 4), (44, 5, 44), P.ashlar(), up=P.ashlar())
    for x in (9, 31):
        for z in (9, 31):
            b.box((x, 5, z), (x + 8, 42, z + 8), HULL + P.rivets())
    for y in (14, 28):
        b.box((11, y, 17), (15, y + 3, 31), DARK), b.box((33, y, 17), (37, y + 3, 31), DARK)
        b.box((17, y, 11), (31, y + 3, 15), DARK), b.box((17, y, 33), (31, y + 3, 37), DARK)
    b.box((6, 42, 6), (42, 48, 42), STEEL + P.rivets(), up=DECK)
    band(b, 6, 6, 42, 42, 43, 3)
    return m


def kit():
    """Loose pieces the mod repeats along a rail path."""
    s = Model("kit-sleeper", (2, 1), "none", virtual=True)
    s.part("sleeper").box((1, 1, 5), (31, 4, 11), P.planks("wood", n=6), up=P.planks("wood", n=6) + P.spot(4, 2, "worn", 2) + P.spot(-5, 2, "worn", 2) + P.spot(9, 2, "worn", 2) + P.spot(-10, 2, "worn", 2))
    r = Model("kit-rail", (1, 1), "none", virtual=True)
    p = r.part("rail")
    p.box((6, 4, 0), (10, 5, 16), P.solid("gun", 1), up=P.solid("gun", 2)), p.box((7, 5, 0), (9, 7, 16), P.solid("iron", 1), up=P.solid("iron", 3))
    e = Model("kit-deck", (2, 1), "none", virtual=True)
    p = e.part("deck")
    p.box((0, 48, 0), (32, 52, 16), P.plate("iron", seam=0) + P.rivets(), up=P.deck("gun"))
    p.box((0, 52, 0), (2, 56, 16), P.enamel(3)), p.box((30, 52, 0), (32, 56, 16), P.enamel(3))
    return [s, r, e]


def models():
    return [locomotive(), cargo(), fluid(), gunwagon(), signal("rail-signal", False), signal("rail-chain-signal", True), stop(), support()] + kit()
