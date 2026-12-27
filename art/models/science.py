"""Research: instrument bunkers with something always turning on the roof."""
from tp_art import paint as P
from tp_art.kit import DARK, DECK, FIT, SLATE, STEEL, band, door, lamp, loom, painted, slot, stack
from tp_art.model import Model, anim


def lab():
    """An instrument bunker: poured walls, slit windows, a saw-tooth plate
    roof, and a survey array turning on the mast."""
    m = Model("lab", (3, 3), "none")
    b = m.part("base")
    b.box((0, 0, 0), (48, 3, 48), P.ashlar(), up=P.ashlar())
    b.box((3, 3, 3), (45, 8, 45), P.ashlar()), slot(b, 3, 3, 45, 45, m="conc")
    wall = P.ashlar()
    lit = P.panel(None, 6, 30, 3, "coal", 0) + P.windows("glow", 4, 2, 5, 6, 1)
    b.box((3, 16, 3), (45, 29, 45), wall, south=wall + lit, east=wall + lit, west=wall + door(5, 3, 9, 10) + P.vent(-5, 4, 14, 7), north=wall + P.vent(None, 4, 22, 7), up=DECK)
    band(b, 3, 3, 45, 45, 17, 2)
    for z in (4, 15):                                   # saw-tooth roof lights
        b.box((5, 29, z), (43, 34, z + 9), painted("sage"), south=P.pane("glass", "iron", 6), up=P.plate("sage"))
    b.box((5, 29, 28), (17, 36, 42), DARK + P.vent(None, 2, 8, 4), up=SLATE)
    b.box((31, 29, 28), (43, 33, 42), painted("ochre"), up=DECK)
    b.box((22, 29, 32), (26, 44, 36), STEEL)
    b.box((20, 29, 30), (28, 31, 38), FIT)
    loom(b, [(17, 31, 34), (20, 31, 34)]), loom(b, [(28, 30, 34), (31, 30, 34)])
    lamp(b, 40, 33, 30)
    o = m.part("array", anim=anim("spin", (24, 0, 34), (0, -1, 0), "work", scale=60))
    o.box((22, 44, 32), (26, 47, 36), DARK)
    o.box((13, 45, 33), (22, 46, 35), P.solid("worn", 1)), o.box((26, 45, 33), (35, 46, 35), P.solid("worn", 1))
    o.box((11, 42, 32), (14, 49, 36), P.fins("iron", False)), o.box((34, 43, 31), (38, 48, 37), P.plate("gun", seam=0))
    return m


def biolab():
    """A long culture shed: the bunker again, with vats down both sides."""
    m = Model("biolab", (5, 5), "none")
    b = m.part("base")
    b.box((0, 0, 0), (80, 3, 80), P.ashlar(), up=P.ashlar())
    b.box((3, 3, 3), (77, 8, 77), P.ashlar()), slot(b, 3, 3, 77, 77, m="conc")
    lit = P.panel(None, 6, 58, 3, "coal", 0) + P.windows("glow", 4, 2, 6, 6, 1)
    b.box((3, 16, 3), (77, 30, 77), P.ashlar(), south=P.ashlar() + lit, east=P.ashlar() + lit, west=P.ashlar() + lit, up=DECK)
    band(b, 3, 3, 77, 77, 17, 4)
    for z in (6, 24, 42):
        b.box((20, 30, z), (60, 37, z + 14), painted("sage"), south=P.pane("glass", "iron", 8), up=P.plate("sage"))
    for x in (11, 69):
        for z in (14, 34, 54):
            b.cyl((x, 30, z), 6, 14, P.barrel("scrub", 1), cap=FIT), b.cyl((x, 34, z), 7, 2, DARK)
    b.box((8, 30, 64), (32, 40, 75), DARK + P.vent(None, 3, 16, 5), up=SLATE), stack(b, 66, 66, 6, 30, 56)
    b.box((38, 30, 62), (42, 50, 66), STEEL)
    o = m.part("array", anim=anim("spin", (40, 0, 64), (0, -1, 0), "work", scale=60))
    o.box((38, 50, 62), (42, 53, 66), DARK), o.box((24, 51, 63), (56, 52, 65), P.solid("worn", 1)), o.box((22, 48, 61), (26, 55, 67), P.fins("iron", False))
    return m


def crane_farm():
    """A picking crane over a planting ring."""
    m = Model("agricultural-tower", (3, 3), "none")
    b = m.part("tower")
    b.box((1, 0, 1), (47, 4, 47), P.planks(), up=P.planks())
    slot(b, 6, 6, 42, 42, m="wood"), b.box((6, 4, 6), (42, 8, 42), P.planks())
    b.box((6, 16, 6), (42, 19, 42), P.enamel(3), up=P.planks())
    b.box((18, 19, 18), (30, 60, 30), P.plate("iron", seam=0) + P.vent(None, 4, 4, 34))
    b.box((8, 19, 8), (17, 23, 17), P.planks(), up=P.leaves("leaf")), b.box((31, 19, 31), (40, 23, 40), P.planks(), up=P.leaves("scrub"))
    c = m.part("jib", anim=anim("spin", (24, 0, 24), (0, -1, 0), "work", scale=40))
    c.box((17, 60, 17), (31, 68, 31), P.plate("t3", seam=0) + P.rivets("worn"))
    c.box((22, 62, -8), (26, 66, 17), P.plate("worn", seam=0)), c.box((19, 61, 31), (29, 67, 40), P.plate("gun", seam=0))
    c.box((23, 44, -6), (25, 62, -4), P.solid("iron", 1)), c.box((20, 40, -9), (28, 44, -1), P.plate("worn", seam=0))
    return m


def models():
    return [lab(), biolab(), crane_farm()]
