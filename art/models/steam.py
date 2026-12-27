"""Steam: boiler, beam-and-flywheel engine, and the shore pump that feeds them."""
from tp_art import paint as P
from tp_art.kit import STEEL, SLATE, BRASS, DECK, OCT, OCT6, band, stack, flange, lamp
from tp_art.model import Model, anim


def boiler():
    """Water crosses east-west at the back of the grate; steam leaves north."""
    m = Model("boiler", (3, 2), "none")
    b = m.part("body")
    b.box((3, 0, 2), (45, 5, 31), P.ashlar(), up=P.ashlar())
    b.box((8, 5, 16), (40, 16, 31), P.brick("terra", ("lime", 0)), up=P.ashlar(),
          south=P.brick("terra", ("lime", 0)) + P.arch(5, 0, 10, 10) + P.arch(-6, 0, 10, 10))
    b.round((4, 9, 3), (44, 31, 23), [(5, 0), (2, 2), (0, 5)], P.plate("copper", seam=0), axis="x", cap=P.plate("copper", seam=0) + P.ring(None, None, 12, "brass", ("slate", 1)))
    for x in (10, 34):
        b.round((x, 8, 2), (x + 4, 32, 24), [(5, 0), (2, 2), (0, 5)], P.enamel(1) if x == 10 else P.enamel(1), axis="x")
    b.box((20, 31, 8), (28, 38, 16), P.barrel("brass"), up=P.plate("brass", seam=0) + P.ring(None, None, 4, "slate"))
    b.box((20, 1, 1), (28, 11, 3), P.barrel("copper"))
    stack(b, 34, 25, 5, 16, 46, "slate", "lime")
    flange(b, "west", 24, 0, 8)
    flange(b, "east", 24, 48, 8)
    flange(b, "north", 24, 0, 2)
    return m


def engine():
    m = Model("steam-engine", (3, 5), "none")
    b = m.part("bed")
    b.box((4, 0, 4), (44, 6, 76), SLATE + P.rivets(), up=DECK)
    b.round((14, 8, 8), (34, 28, 36), [(5, 0), (2, 2), (0, 5)], P.plate("steel", seam=0), axis="z",
            cap=P.plate("steel", seam=0) + P.ring(None, None, 14, "brass", ("slate", 1)))
    for z in (12, 28):
        b.round((13, 7, z), (35, 29, z + 4), [(5, 0), (2, 2), (0, 5)], P.enamel(1), axis="z")
    b.box((16, 6, 10), (32, 9, 34), P.plate("slate", seam=0))
    b.box((20, 28, 14), (28, 34, 26), P.plate("brass", seam=0), up=P.plate("brass", seam=0) + P.rivets("slate", tone=1))
    for x in (12, 32):                                  # crank bearings
        b.box((x, 6, 54), (x + 4, 21, 66), STEEL + P.rivets(), up=BRASS)
    b.round((14, 7, 66), (34, 23, 75), [(4, 0), (2, 2), (0, 4)], P.coil(vertical=True), axis="z",       # dynamo
            cap=P.plate("steel", seam=0) + P.ring(None, None, 10, "copper", ("slate", 1)))
    b.box((16, 6, 67), (32, 9, 74), SLATE)
    b.box((6, 6, 30), (10, 26, 34), P.barrel("brass"))  # governor pipe, over to the cylinder
    b.box((6, 26, 30), (14, 30, 34), BRASS)
    b.box((14, 27, 30), (20, 30, 34), P.barrel("copper", vertical=False))
    for z, f in ((0, "north"), (80, "south")):
        flange(b, f, 24, z, 5)
    b.box((8, 6, 8), (12, 16, 12), P.plate("brass", seam=0) + P.spot(None, 2, "lime", 3))
    r = m.part("rod", anim=anim("slide", (0, 0, 0), (0, 0, 1), "work", scale=8, rate=1, wave="tri"))
    r.box((22, 16, 36), (26, 20, 50), P.plate("steel", 3, seam=0))
    r.box((20, 14, 46), (28, 22, 52), BRASS)
    w = m.gear("wheel", 37, 20, 60, 16, 4, "copper", axis="x", speed=360)
    w.box((10, 18, 58), (45, 22, 62), P.barrel("steel", 3, vertical=False))
    w.box((20, 15, 57), (28, 26, 63), P.plate("slate", seam=0))
    return m


def pump():
    """Drop pipe and strainer in the water to the north, delivery to the south."""
    m = Model("offshore-pump", (1, 1), "none", overhang=True)
    b = m.part("body")
    b.box((1, 0, 1), (15, 3, 13), P.ashlar())
    b.round((2, 3, 2), (14, 15, 11), [(3, 0), (0, 3)], P.plate("steel", seam=0), axis="z", cap=P.plate("steel", seam=0) + P.ring(None, None, 8, "brass", ("slate", 0)))
    b.box((1, 15, 3), (15, 17, 10), P.enamel(1), up=P.plate("t1", seam=0))
    b.box((5, 4, -8), (11, 10, 2), P.barrel("copper", vertical=False))
    b.box((4, 3, -15), (12, 11, -8), BRASS)
    b.box((5, -6, -14), (11, 3, -9), P.barrel("copper"))
    b.box((4, -8, -15), (12, -5, -8), P.fins("slate"))
    b.box((5, 3, 11), (11, 9, 15), P.barrel("copper", vertical=False))
    b.box((4, 2, 15), (12, 10, 16), BRASS + P.panel(None, None, 4, 4, "coal", 0))
    m.gear("wheel", 8, 17, 6, 6, 2, way=-1, speed=180)
    return m


def models():
    return [boiler(), engine(), pump()]
