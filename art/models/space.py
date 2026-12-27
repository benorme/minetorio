"""Launch works and platform hardware: silo, rocket, pads, thruster, hub."""
from tp_art import paint as P
from tp_art.kit import FIT, PIPEWORK, DARK, DECK, HULL, SLATE, STEEL, band, lamp, plinth, ports, slot, stack
from tp_art.model import Model, anim
from models.processing import pipe_run

WHITE = P.plate("sage", seam=16)


def silo():
    """A pit with sliding doors, a crawler gantry and four clamp towers.
    `progress` 1 opens the doors."""
    m = Model("rocket-silo", (9, 9), "none")
    b = m.part("works")
    b.box((1, 0, 1), (143, 8, 30), STEEL + P.rivets(), up=DECK), b.box((1, 0, 114), (143, 8, 143), STEEL + P.rivets(), up=DECK)
    b.box((1, 0, 30), (30, 8, 114), STEEL + P.rivets(), up=DECK), b.box((114, 0, 30), (143, 8, 114), STEEL + P.rivets(), up=DECK)
    b.box((30, 0, 30), (114, 1, 114), P.solid("rubber", 0))
    for lo, hi in (((28, 8, 28), (116, 10, 31)), ((28, 8, 113), (116, 10, 116)), ((28, 8, 31), (31, 10, 113)), ((113, 8, 31), (116, 10, 113))):
        b.box(lo, hi, P.hazard("t4"))
    for x, z in ((6, 6), (118, 6), (6, 118), (118, 118)):
        b.box((x, 8, z), (x + 20, 36, z + 20), STEEL + P.rivets(), up=DECK)
        b.box((x - 1, 26, z - 1), (x + 21, 30, z + 21), P.enamel(4))
        b.box((x + 6, 36, z + 6), (x + 14, 62, z + 14), P.fins("iron", False), up=P.plate("ochre", seam=0))
        lamp(b, x + 9, 62, z + 9)
    b.box((60, 8, 4), (84, 26, 24), DARK + P.windows("glow", 4, 4, 3, 4), up=DECK)
    b.box((56, 8, 122), (88, 20, 140), P.plate("worn", seam=0) + P.vent(None, 3, 24, 6))
    for z in (44, 92):
        b.box((4, 8, z), (26, 18, z + 8), PIPEWORK), b.box((118, 8, z), (140, 18, z + 8), PIPEWORK)
    for n, x0, x1, ax in (("west", 31, 72, -1), ("east", 72, 113, 1)):
        d = m.part("door_" + n, anim=anim("slide", (0, 0, 0), (ax, 0, 0), "progress", scale=38))
        d.box((x0, 5, 31), (x1, 8, 113), WHITE + P.rivets("gun"), up=P.plate("iron") + P.stripe(-1 if ax < 0 else 0, 5, "t4") + P.panel(None, None, 20, 50, "iron", 1))
    return m


def rocket(name="rocket-silo-rocket"):
    """Climbs by `travel` tiles. Shape 1 has the engines lit."""
    m = Model(name, (4, 11), "lit", overhang=True)
    x, z = 32, 88
    b = m.part("rocket", anim=anim("slide", (0, 0, 0), (0, 1, 0), "travel", scale=16))
    e = m.part("fire", parent="rocket", shapes=[1])
    for dx, dz in ((-10, -10), (10, -10), (-10, 10), (10, 10)):
        e.box((x + dx - 4, -14, z + dz - 4), (x + dx + 4, 0, z + dz + 4), P.solid("glow", 2) + P.panel(None, 0, 4, 9, "glow", 3), glow=True)
        e.box((x + dx - 2, -26, z + dz - 2), (x + dx + 2, -14, z + dz + 2), P.solid("glow", 1), glow=True)
    for dx, dz in ((-10, -10), (10, -10), (-10, 10), (10, 10)):
        b.cyl((x + dx, 0, z + dz), 7, 9, PIPEWORK, cap=PIPEWORK)
    b.cyl((x, 9, z), 20, 60, P.plate("sage", seam=0) + P.rivets("gun"))
    b.cyl((x, 30, z), 21, 6, P.enamel(4)), b.cyl((x, 69, z), 18, 5, DARK)
    b.cyl((x, 74, z), 19, 40, P.plate("sage", seam=0) + P.rivets("gun"))
    b.cyl((x, 114, z), 15, 12, P.plate("ochre", seam=0)), b.cyl((x, 126, z), 10, 9, P.plate("ochre", seam=0)), b.cyl((x, 135, z), 4, 8, FIT)
    for lo, hi in (((x - 30, 4, z - 2), (x - 20, 30, z + 2)), ((x + 20, 4, z - 2), (x + 30, 30, z + 2)), ((x - 2, 4, z - 30), (x + 2, 30, z - 20)), ((x - 2, 4, z + 20), (x + 2, 30, z + 30))):
        b.box(lo, hi, P.plate("ochre", seam=0))
    b.box((x - 5, 88, z + 18), (x + 5, 100, z + 20), DARK + P.panel(None, None, 6, 8, "glass", 1))
    return m


def landing_pad():
    """An octagonal target with approach lights and a service cabin."""
    m = Model("cargo-landing-pad", (8, 8), "none")
    b = m.part("pad")
    b.box((1, 0, 1), (127, 6, 127), P.plate("stone") + P.rivets("iron"), up=P.plate("stone"))
    b.cyl((64, 6, 64), 50, 4, HULL, cap=P.deck("gun") + P.ring(None, None, 86, "t1", ("gun", 2), 2) + P.ring(None, None, 44, "t4", ("gun", 1)))
    for x, z in ((4, 4), (106, 4), (4, 106)):
        b.box((x, 6, z), (x + 18, 26, z + 18), STEEL + P.rivets(), up=DECK), b.box((x - 1, 18, z - 1), (x + 19, 21, z + 19), P.enamel(3))
        lamp(b, x + 8, 26, z + 8)
    b.box((102, 6, 102), (124, 38, 124), STEEL + P.windows("glass", 5, 5, 3, 4), up=DECK), b.box((101, 26, 101), (125, 29, 125), P.enamel(3))
    b.box((112, 38, 112), (115, 56, 115), FIT), lamp(b, 112, 56, 112)
    return m


def bay():
    m = Model("cargo-bay", (4, 4), "none")
    b = m.part("body")
    plinth(b, 4, 4)
    b.box((3, 4, 3), (61, 22, 61), STEEL + P.rivets() + P.vent(None, 5, 24, 5), up=P.plate("sage"))
    band(b, 3, 3, 61, 61, 16, 3)
    b.box((12, 22, 12), (52, 24, 52), DARK, up=DARK + P.panel(None, None, 32, 32, "gun", 1) + P.stripe(None, 3, "t3"))
    for x, z in ((4, 4), (54, 4), (4, 54), (54, 54)):
        b.box((x, 22, z), (x + 6, 28, z + 6), HULL), lamp(b, x + 2, 28, z + 2)
    return m


def hub():
    """Command block of a platform: a stepped keep with a lit bridge."""
    m = Model("space-platform-hub", (8, 8), "none")
    b = m.part("keep")
    b.box((1, 0, 1), (127, 10, 127), STEEL + P.rivets(), up=DECK)
    b.box((8, 10, 8), (120, 28, 120), P.plate("sage") + P.rivets("gun"), up=DECK), band(b, 8, 8, 120, 120, 20, 4)
    b.box((26, 28, 26), (102, 44, 102), P.plate("sage") + P.windows("glass", 6, 5, 4, 4), up=DECK)
    b.box((44, 44, 44), (84, 56, 84), DARK + P.windows("glow", 5, 5, 3, 3), up=P.plate("ochre") + P.ring(None, None, 24, "t1", ("gun", 1)))
    for x, z in ((10, 10), (102, 10), (10, 102), (102, 102)):
        b.box((x, 28, z), (x + 16, 40, z + 16), P.fins("iron"), up=HULL + P.ring(None, None, 10, "worn", ("coal", 0)))
    b.box((62, 56, 62), (66, 78, 66), FIT), lamp(b, 63, 78, 63)
    v = m.part("dish", anim=anim("spin", (64, 0, 64), (0, -1, 0), "work", scale=30))
    v.box((50, 66, 63), (62, 72, 65), P.plate("sage", seam=0)), v.box((66, 66, 63), (78, 72, 65), P.plate("sage", seam=0))
    return m


def thruster():
    """Pump head to the north, bell to the south."""
    m = Model("thruster", (4, 5), "none", overhang=True)
    b = m.part("engine")
    b.box((6, 0, 2), (58, 6, 34), STEEL + P.rivets(), up=DECK)
    b.box((12, 6, 4), (52, 30, 30), HULL + P.rivets(), up=DECK), b.box((11, 20, 3), (53, 23, 31), P.enamel(4))
    for x in (4, 48):
        b.cyl((x + 6, 6, 16), 6, 22, P.barrel("rust"), cap=FIT)
    for z, n, r in ((30, 8, 9), (38, 10, 12), (48, 12, 15), (60, 14, 18)):      # bell, opening out
        b.cyl((32, 19, z), r, n, P.plate("gun", seam=0) + P.hoop(0, "rust"), axis="z", cap=P.plate("rust", seam=0) + P.ring(None, None, 2 * r - 4, "coal", ("glow", 1)))
    b.box((26, 13, 74), (38, 25, 76), P.solid("glow", 2) + P.spot(None, None, "glow", 3, 6, 6), glow=True)
    ports(b, 4, 5, "W-2 E-2 W0 E0", 6)
    return m


def collector():
    """A net-mouthed scoop on a boom, reaching north."""
    m = Model("asteroid-collector", (3, 3), "none", overhang=True)
    b = m.part("body")
    plinth(b, 3, 3)
    b.box((6, 4, 20), (42, 22, 44), STEEL + P.rivets(), up=DECK), b.box((5, 14, 19), (43, 17, 45), P.enamel(3))
    b.box((20, 22, 28), (28, 30, 40), DARK + P.windows("glow", 2, 3, 2))
    s = m.part("scoop", anim=anim("slide", (0, 0, 0), (0, 0, -1), "work", scale=10, rate=.5, wave="tri"))
    s.box((21, 9, 2), (27, 15, 20), P.barrel("iron", 3, False))
    s.box((6, 4, -4), (10, 22, 6), P.plate("t3", seam=0)), s.box((38, 4, -4), (42, 22, 6), P.plate("t3", seam=0))
    s.box((10, 4, 2), (38, 22, 5), P.pane("iron", "worn", 6), solid=False), s.box((10, 4, -4), (38, 7, 2), HULL)
    return m


def roboport():
    """A flying-field for robots: four pads round a hatch, corner beacons."""
    m = Model("roboport", (4, 4), "none")
    b = m.part("field")
    plinth(b, 4, 4)
    b.box((3, 4, 3), (61, 16, 61), STEEL + P.rivets() + P.windows("glow", 3, 1, 9, 6, 1), up=P.plate("gun"))
    band(b, 3, 3, 61, 61, 11, 3)
    for x, z in ((5, 5), (39, 5), (5, 39), (39, 39)):
        b.box((x, 16, z), (x + 20, 18, z + 20), HULL, up=P.deck("iron") + P.ring(None, None, 14, "t1", ("gun", 2)))
    b.box((26, 16, 26), (38, 26, 38), DARK, up=FIT)
    for x, z in ((4, 30), (56, 30), (30, 4), (30, 56)):
        b.box((x, 16, z), (x + 4, 30, z + 4), P.barrel("iron", 1)), lamp(b, x + 1, 30, z + 1)
    v = m.part("mast", anim=anim("spin", (32, 0, 32), (0, -1, 0), "work", scale=90))
    v.box((31, 26, 31), (33, 38, 33), FIT), v.box((25, 34, 31), (31, 37, 33), P.plate("t3", seam=0)), v.box((33, 34, 31), (39, 37, 33), P.plate("t3", seam=0))
    return m


def models():
    return [silo(), rocket(), landing_pad(), bay(), hub(), thruster(), collector(), roboport()]
