"""Walls, gates and turrets. A turret is a fixed mount plus a `head` part
turned by the `aim` driver; every head is authored pointing north."""
from tp_art import paint as P
from tp_art.kit import FIT, PIPEWORK, DARK, DECK, HULL, SLATE, STEEL, band, lamp, plinth, ports
from tp_art.model import Model, anim


def wall():
    """Limestone curtain wall; a taller pier wherever the run turns or ends."""
    m = Model("stone-wall", (1, 1), "pipe")
    face = P.brick("conc", ("conc", 0), 8, 5)
    for n, bit, lo, hi in (("n", 1, (4, 0, 0), (12, 14, 4)), ("e", 2, (12, 0, 4), (16, 14, 12)), ("s", 4, (4, 0, 12), (12, 14, 16)), ("w", 8, (0, 0, 4), (4, 14, 12))):
        a = m.part("arm_" + n, shapes=[s for s in range(16) if s & bit])
        a.box(lo, hi, face, up=P.solid("conc", 1))
        l, h = list(lo), list(hi)
        l[1], h[1] = 14, 17
        k = 0 if n in "ns" else 2
        l[k], h[k] = 5, 11
        a.box(l, h, P.plate("gun", seam=0))
    r = m.part("run", shapes=[5, 10])
    r.box((4, 0, 4), (12, 14, 12), face, up=P.solid("conc", 1))
    m.part("cap_ns", shapes=[5]).box((5, 14, 4), (11, 17, 12), P.plate("gun", seam=0))
    m.part("cap_ew", shapes=[10]).box((4, 14, 5), (12, 17, 11), P.plate("gun", seam=0))
    p = m.part("pier", shapes=[s for s in range(16) if s not in (5, 10)])
    p.box((3, 0, 3), (13, 18, 13), face)
    p.box((2, 18, 2), (14, 21, 14), P.plate("gun", seam=0), up=DARK + P.panel(None, None, 6, 6, "gun", 1))
    return m


def gate():
    """Authored closing a wall that runs east-west. `progress` 1 sinks it."""
    m = Model("gate", (1, 1), "none")
    b = m.part("sill")
    b.box((0, 0, 4), (16, 1, 12), P.hazard("t2"))
    d = m.part("leaf", anim=anim("slide", (0, 0, 0), (0, -1, 0), "progress", scale=15))
    d.box((0, 1, 6), (16, 16, 10), HULL + P.panel(None, 4, 10, 7, "iron", 1) + P.rivets("worn"), up=P.solid("t2", 3))
    d.box((0, 8, 5), (16, 11, 11), P.enamel(2))
    return m


def mount(name, w, h, tier, base="drum", spec=""):
    """Turret base up to y 10, each kind built for its load. Returns (model,
    base part, turning head, centre)."""
    m = Model(name, (w, h), "none")
    cx, cz, W, H = w * 8, h * 8, w * 16, h * 16
    b = m.part("mount")
    r = min(w, h) * 8 - 4
    if base == "pad":                                   # poured block behind sandbags
        b.box((1, 0, 1), (W - 1, 3, H - 1), P.ashlar(), up=P.ashlar())
        bag = P.brick("dust", ("dust", 0), 6, 3)
        for lo, hi in (((2, 3, 2), (W - 2, 8, 6)), ((2, 3, 6), (6, 8, H - 6)), ((W - 6, 3, 6), (W - 2, 8, H - 6))):
            b.box(lo, hi, bag, up=P.brick("dust", ("dust", 0), 6, 4))
        b.cyl((cx, 3, cz), r - 4, 7, P.enamel(tier), cap=SLATE)
    elif base == "cross":                               # beams on four jacks
        for lo, hi in (((cx - 4, 2, 1), (cx + 4, 8, H - 1)), ((1, 2, cz - 4), (W - 1, 8, cz + 4))):
            b.box(lo, hi, STEEL + P.rivets(), up=SLATE)
        for x, z in ((cx - 5, 0), (cx - 5, H - 8), (0, cz - 5), (W - 8, cz - 5)):
            b.box((x, 0, z), (x + (10 if x == cx - 5 else 8), 2, z + (8 if x == cx - 5 else 10)), P.ashlar())
        b.cyl((cx, 3, cz), r - 3, 7, P.enamel(tier), cap=SLATE)
    elif base == "bunker":                              # square concrete barbette
        b.box((1, 0, 1), (W - 1, 9, H - 1), P.ashlar() + P.vent(None, 3, 12, 3), up=P.ashlar())
        b.box((0, 5, 0), (W, 7, H), P.enamel(tier), up=P.solid("t%d" % tier, 1))
        b.cyl((cx, 9, cz), r - 3, 1, DARK)
    else:                                               # plate drum on a skid
        plinth(b, w, h, 4)
        b.cyl((cx, 4, cz), r, 6, P.plate("iron", seam=0) + P.rivets(), cap=SLATE)
        b.cyl((cx, 7, cz), r + 1, 2, P.enamel(tier), cap=P.solid("t%d" % tier, 1))
    if spec:
        ports(b, w, h, spec, 5)
    t = m.part("head", anim=anim("swing", (cx, 0, cz), (0, -1, 0), "aim", scale=360))
    t.cyl((cx, 10, cz), max(4, r - 5), 3, FIT)
    return m, b, t, cx, cz


def gun():
    """Twin barrels with a drum magazine on each cheek."""
    m, b, t, x, z = mount("gun-turret", 2, 2, 1, "pad")
    t.box((x - 6, 13, z - 6), (x + 6, 22, z + 8), HULL + P.rivets())
    t.box((x - 5, 22, z - 3), (x + 5, 24, z + 6), P.plate("t1", seam=0))
    for d in (-4, 1):
        t.box((x + d, 16, z - 18), (x + d + 3, 19, z - 6), P.barrel("gun", vertical=False))
        t.box((x + d - 1, 15, z - 20), (x + d + 4, 20, z - 17), DARK)
    for d in (-11, 6):
        t.cyl((x + d, 18, z + 1), 4, 5, FIT, axis="x")
    return m


def laser():
    """A lens barrel fed by a stacked coil."""
    m, b, t, x, z = mount("laser-turret", 2, 2, 3)
    t.box((x - 7, 13, z - 3), (x - 4, 26, z + 5), HULL), t.box((x + 4, 13, z - 3), (x + 7, 26, z + 5), HULL)
    t.cyl((x, 21, z - 10), 4, 18, P.coil("rust", 3, True), axis="z", cap=FIT)
    t.cyl((x, 21, z - 14), 5, 4, P.plate("t3", seam=0), axis="z", cap=P.plate("t3", seam=0))
    t.box((x - 3, 18, z - 15), (x + 3, 24, z - 14), P.solid("glow", 2), glow=True)
    t.box((x - 4, 17, z + 8), (x + 4, 25, z + 13), P.fins("gun"))
    return m


def flame():
    m, b, t, x, z = mount("flamethrower-turret", 2, 3, 2, "cross", spec="W1 E1")
    for d in (-6, 6):                                   # pressure bottles
        b.cyl((x + d, 4, z + 17), 5, 18, P.barrel("t4")), b.cyl((x + d, 22, z + 17), 2, 3, FIT)
    t.box((x - 5, 13, z - 5), (x + 5, 21, z + 6), HULL + P.rivets())
    t.cyl((x, 18, z - 19), 3, 14, P.barrel("rust", vertical=False), axis="z")
    t.box((x - 4, 14, z - 24), (x + 4, 22, z - 19), FIT, north=FIT + P.panel(None, None, 4, 4, "coal", 0))
    t.box((x - 1, 22, z - 23), (x + 1, 24, z - 21), P.solid("glow", 3), glow=True)
    return m


def rocket():
    """Six launch tubes in a tilting crate."""
    m, b, t, x, z = mount("rocket-turret", 3, 3, 4, "bunker")
    t.box((x - 12, 13, z - 3), (x - 9, 28, z + 7), HULL), t.box((x + 9, 13, z - 3), (x + 12, 28, z + 7), HULL)
    t.box((x - 9, 18, z - 14), (x + 9, 32, z + 12), P.plate("t4", seam=0) + P.rivets("worn"),
          north=DARK + P.ring(1, 1, 5, "worn", ("coal", 0)) + P.ring(None, 1, 5, "worn", ("coal", 0)) + P.ring(-2, 1, 5, "worn", ("coal", 0))
          + P.ring(1, 8, 5, "worn", ("coal", 0)) + P.ring(None, 8, 5, "worn", ("coal", 0)) + P.ring(-2, 8, 5, "worn", ("coal", 0)))
    t.box((x - 5, 32, z - 4), (x + 5, 35, z + 6), DARK)
    return m


def railgun():
    """Two long bus bars with a gap you can see daylight through."""
    m, b, t, x, z = mount("railgun-turret", 3, 5, 4, "cross")
    t.box((x - 9, 13, z - 8), (x + 9, 26, z + 16), HULL + P.rivets(), up=DECK)
    t.box((x - 10, 18, z - 9), (x + 10, 21, z + 17), P.enamel(4))
    for d in (-6, 3):
        t.box((x + d, 17, z - 50), (x + d + 3, 24, z - 8), P.plate("frost", seam=0))
    for k in range(4):
        t.box((x - 8, 15, z - 48 + k * 11), (x + 8, 17, z - 44 + k * 11), PIPEWORK)
        t.box((x - 8, 24, z - 48 + k * 11), (x + 8, 26, z - 44 + k * 11), PIPEWORK)
    t.cyl((x, 26, z + 6), 6, 8, P.coil(), cap=FIT)
    return m


def tesla():
    m, b, t, x, z = mount("tesla-turret", 4, 4, 4)
    for dx in (-26, 18):
        for dz in (-26, 18):
            b.box((x + dx, 4, z + dz), (x + dx + 8, 22, z + dz + 8), P.coil("raw"), up=FIT)
    t.cyl((x, 13, z), 8, 22, P.coil("rust"))
    t.cyl((x, 35, z), 14, 6, P.plate("frost", seam=0), cap=P.plate("frost", seam=0) + P.ring(None, None, 18, "worn"))
    t.box((x - 3, 36, z - 20), (x + 3, 40, z - 14), FIT), t.box((x - 2, 41, z - 2), (x + 2, 48, z + 2), P.solid("glow", 2), glow=True)
    return m


def howitzer(t, x, y, z, k=1):
    """Gun shared by the artillery emplacement and wagon."""
    t.box((x - 9, y, z - 6), (x - 5, y + 16, z + 10), HULL + P.rivets()), t.box((x + 5, y, z - 6), (x + 9, y + 16, z + 10), HULL + P.rivets())
    t.cyl((x, y + 11, z - 34), 4, 28, P.barrel("gun", 2, False), axis="z")
    t.cyl((x, y + 11, z - 40), 5, 6, FIT, axis="z", cap=FIT + P.ring(None, None, 6, "gun", ("coal", 0)))
    t.box((x - 5, y + 5, z - 6), (x + 5, y + 17, z + 14), P.plate("t3", seam=0) + P.rivets("worn"))
    t.box((x - 3, y + 17, z - 20), (x + 3, y + 20, z + 4), P.barrel("worn", vertical=False))


def artillery():
    m, b, t, x, z = mount("artillery-turret", 3, 3, 3, "bunker")
    howitzer(t, x, 13, z)
    return m


def mine():
    m = Model("land-mine", (1, 1), "none")
    b = m.part("body")
    b.cyl((8, 0, 8), 6, 2, DARK), b.cyl((8, 2, 8), 4, 2, P.plate("t4", seam=0))
    lamp(b, 7, 4, 7)
    return m


def models():
    return [wall(), gate(), gun(), laser(), flame(), rocket(), railgun(), tesla(), artillery(), mine()]
