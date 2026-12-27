"""Assemblers: a straight-side power press fed by tables to the north and south.
Tier 1, about 1932: cast frame, open flywheel, its own three-cylinder diesel and
a flat belt. Tier 2, about 1947: welded frame, hydraulic, a hooded diesel-electric
set. Tier 3, about 1956: formed casings and a turbine set on the crown."""
from kit import Model, anim
from kit.paint import Paint, rect
from diesel import *            # noqa: F401,F403


def stroke(depth, rate=1, offset=0):
    return anim("slide", (0, 0, 0), (0, -1, 0), "work", scale=depth, rate=rate, offset=offset, wave="tri")


def table(b, x0, z0, x1, z1, y=27, m="cast"):
    """Open-framed roller table on legs."""
    b.box((x0, y - 5, z0), (x1, y, z1), flat(m), side=flat(m, 0) + px(0, 0, m, 1, x1 - x0, 1), up=rollers())
    for x in (x0 + 1, x1 - 4):
        for z in (z0 + 1, z1 - 4):
            b.box((x, 5, z), (x + 3, y - 5, z + 3), flat(m, -1))
    b.box((x0 + 2, 10, z0 + 2), (x1 - 2, 12, z0 + 3), flat(m, -1))
    b.box((x0 + 2, 10, z1 - 3), (x1 - 2, 12, z1 - 2), flat(m, -1))


def am1():
    m = Model("assembling-machine-1", (3, 3), "none", res=32, pose={"work": .3})
    b = m.part("body")
    slab(b, 2, 4, 94, 93)
    iron = flat("cast")
    b.box((5, 5, 27), (71, 8, 69), iron, up=iron + Paint(lambda f: [f.rect(x, y, 2, 2, T("steel", -1)) for x in range(1, f.w, 9) for y in (0, f.h - 2)]))  # sole plate, holding-down bolts
    bed = iron + panel(8, 5, 14, 11, "cast", 0) + nameplate(30, 7, 14, 6)
    b.box((8, 8, 30), (68, 28, 66), iron, south=bed, up=slots("cast", 1))
    for z in (33, 46, 59):
        b.box((5, 8, z), (8, 24, z + 3), iron), b.box((68, 8, z), (71, 24, z + 3), iron)       # bed ribs
    b.box((14, 28, 34), (62, 31, 62), flat("steel", -1), up=slots())
    b.box((26, 31, 40), (50, 35, 56), polished("steel", 0))
    for x in (8, 56):                                                                            # uprights: webbed castings
        b.box((x + 2, 28, 37), (x + 10, 66, 59), flat("blue", -1))
        b.box((x, 28, 31), (x + 12, 66, 37), flat("blue"))
        b.box((x, 28, 59), (x + 12, 66, 65), flat("blue"))
        b.box((x, 45, 37), (x + 12, 48, 59), flat("blue"))
        b.box((x + (12 if x < 30 else -2), 31, 44), (x + (14 if x < 30 else 0), 66, 52), polished("steel", 0))     # slides
    crown = riveted("blue", 0, 23)
    front = crown + bars(1, 8, 7) + door(26, 6, 18, 13, "blue")
    b.box((4, 66, 26), (72, 90, 70), crown, south=front, east=crown + oily(17, 13, 10, 11), up=riveted("blue", 0, 34, 0) + bars(1, 6, -6))
    b.box((3, 66, 25), (73, 69, 71), flat("blue", -1))                                           # sole angle
    with hook(b, lambda x, y, z, d, t: T("blue", 1) if d == "up" and x % 4 == 2 and z in (35, 60) else None):
        b.cyl((36, 87, 48), 15, 20, flat("blue"), axis="x", cap=flat("blue") + disc(None, None, 12, *T("cast", 1)) + disc(None, None, 6, *T("steel", 0)))    # gear case over the crankshaft
    for x in (7, 65):
        for z in (29, 63):
            b.box((x, 90, z), (x + 4, 93, z + 4), flat("steel", -1))                            # tie-rod nuts
    b.box((14, 90, 40), (30, 92, 56), flat("blue", 1), up=flat("blue") + panel(0, 0, 16, 16, "blue", 0))     # inspection cover
    b.box((72, 74, 44), (77, 82, 52), iron), b.box((83, 76, 46), (86, 80, 50), polished("steel", 0))   # crankshaft bearing and stub
    table(b, 14, 7, 62, 30), table(b, 7, 66, 36, 91)
    # prime mover: three-cylinder diesel in front, driving the flywheel by a flat belt
    b.box((40, 5, 71), (76, 7, 91), flat("charcoal", 0), up=chequer())
    engine(b, 41, 7, 73, 3)
    b.cyl((77, 19, 81), 8, 6, polished("cast", 1), axis="x", cap=polished("cast", 0) + disc(None, None, 8, *T("cast", -2)) + disc(None, None, 4, *T("steel", 0)))   # pulley
    belt_drive(b, 78, 82, (78, 48), 22, (19, 81), 8)
    b.box((70, 26, 87), (76, 32, 93), flat("rust", 0))                                           # exhaust elbow
    stack(b, 73, 90, 32, 118, 3, shield=22)
    # gravity fuel tank on a frame
    for x, z in ((76, 7), (89, 7), (76, 26), (89, 26)):
        b.box((x, 5, z), (x + 2, 46, z + 2), flat("charcoal"))
    with hook(b, lambda x, y, z, d, t: T("cast", -1) if z in (11, 22) else None):
        b.cyl((84, 53, 6), 8, 24, flat("cast", 1), axis="z", cap=flat("cast", 1) + gauge(None, 4))
    b.box((82, 61, 13), (86, 64, 17), flat("steel", -1))                                         # filler
    pipe(b, [(84, 46, 24), (84, 6, 24), (84, 6, 66)], 1, "cast", 1)
    # small kit
    b.box((87, 40, 24), (88, 76, 72), c_mesh(), solid=False, only=("east", "west"))              # wire guard over the lower half of the wheel
    for z in (24, 70):
        b.box((87, 5, z), (89, 42, z + 2), flat("charcoal"))
    b.box((38, 60, 70), (42, 66, 73), flat("charcoal", 1), down=lamp(1, 0, "lamp", 0, 2, 3), south=flat("charcoal", 1) + lamp(1, -1, "lamp", 0, 2, 2))    # lamp over the die
    b.box((3, 28, 60), (6, 40, 66), flat("charcoal"), south=flat("charcoal"), west=flat("charcoal") + gauge(0, 2))    # valve box
    with b.rotated("x", 25, (4, 40, 62)):
        b.box((4, 40, 62), (5, 52, 63), flat("steel", 0)), b.box((3, 52, 61), (6, 55, 64), flat("oxide", 0))          # clutch lever
    ladder(b, 3, 42, 5, 92, "west")
    ram = m.part("ram", anim=stroke(9))
    ram.box((22, 46, 36), (54, 60, 60), flat("cast", 1), south=flat("cast", 1) + panel(None, 4, 14, 7, "cast", 1))
    ram.box((27, 41, 41), (49, 46, 55), polished("steel", 1))
    ram.box((32, 60, 42), (44, 74, 54), polished("steel", -1))
    w = m.part("flywheel", anim=anim("spin", (80, 78, 48), (1, 0, 0), "work", scale=120))
    w.cyl((77, 78, 48), 22, 6, polished("steel", -1, True), axis="x", cap=c_spokes("cast", 1, 5, 6))
    return m


def am2():
    m = Model("assembling-machine-2", (3, 3), "none", res=32, pose={"work": .3})
    b = m.part("body")
    slab(b, 2, 2, 94, 94)
    dark, blue = welded("charcoal", 0, 32), welded("blue", 0, 36)
    for z in (28, 64):
        beam(b, (5, 5, z), (75, 11, z + 5))
    b.box((8, 11, 26), (72, 32, 70), dark, up=flat("charcoal", 1), west=dark + door(None, 4, 14, 15, "charcoal", 0))
    b.box((16, 32, 32), (64, 35, 64), flat("steel", -1), up=slots())
    b.box((28, 35, 40), (52, 39, 56), polished("steel", 0))
    for x in (8, 58):                                                    # box-section uprights
        b.box((x, 32, 28), (x + 14, 72, 68), blue, east=blue + (panel(8, 6, 24, 18, "blue", 0) + gauge(11, 11) + gauge(21, 11) if x > 30 else NOTHING))
        b.box((x + (14 if x < 30 else -2), 35, 42), (x + (16 if x < 30 else 0), 72, 54), polished("steel", 0))
    wide = bars(2, 2, 6) + louvres(20, 9, 28, 12, "blue")
    front = blue + Paint(lambda f: wide(f) if f.w == 58 else None)
    b.round((4, 72, 20), (76, 98, 74), [(7, 0), (3, 3), (0, 7)], blue, side=front, cap=welded("blue", 0, 36) + bars(2, 9, -10))
    b.box((14, 71, 30), (66, 72, 64), flat("blue", -1), down=flat("charcoal") + lamp(4, None, "lamp", 0, 3, 14) + lamp(-4, None, "lamp", 0, 3, 14))
    for x in (25, 55):                                                   # hydraulic cylinders
        with hook(b, lambda x, y, z, d, t: T("steel", 1) if y in (110, 111) and d != "up" else T("charcoal", -2) if y in (101, 109) and d != "up" else None):
            b.cyl((x, 98, 50), 9, 14, flat("charcoal", 1), cap=flat("charcoal", 1) + disc(None, None, 10, *T("charcoal", -1)) + disc(None, None, 6, *T("steel", 1)))
    b.box((34, 100, 48), (46, 104, 52), flat("cast", 1))                 # pressure main between them
    with hook(b, lambda x, y, z, d, t: T("blue", -2) if x in (24, 55) else T("blue", 1) if x in (25, 56) else None):
        b.cyl((18, 105, 30), 7, 44, flat("blue"), axis="x", cap=flat("blue") + disc(None, None, 8, *T("blue", -1)))   # oil reservoir
    b.box((64, 100, 28), (72, 108, 34), flat("cast"), south=flat("cast") + gauge(None, 1))
    pipe(b, [(68, 104, 34), (68, 104, 50), (64, 104, 50)], 1, "cast", 1)
    table(b, 14, 4, 62, 26, 30, "charcoal"), table(b, 6, 71, 38, 93, 30, "charcoal")
    for x, z, dr in ((38, 74, "south"), (40, 18, "north")):               # bulkhead lamps
        b.box((x, 90, z), (x + 6, 94, z + 2), flat("charcoal", 1), **{dr: flat("charcoal", 1) + lamp(1, 1, "lamp", 0, 4, 2)})
    # diesel-electric set under a hood
    hood = welded("blue", 0, 0) + louvres(5, 8, 13, 15, "blue") + louvres(22, 8, 13, 15, "blue") + px(20, 2, "blue", -2, 1, 26) + px(37, 2, "blue", -2, 1, 26) + px(19, 14, "steel", 0, 1, 3)
    b.box((42, 5, 74), (92, 11, 94), flat("charcoal"))
    b.box((43, 11, 75), (89, 39, 93), welded("blue", 0, 0), south=hood, north=hood, up=welded("blue", 0, 24))
    grille = flat("charcoal", 0) + at(2, 2, 16, 26, ribbed("charcoal", 1, 2)) + px(10, 2, "charcoal", 1, 1, 26)
    b.box((89, 11, 74), (93, 41, 94), flat("charcoal", 1), east=grille)
    b.cyl((50, 44, 84), 5, 26, flat("rust", 0), axis="x")                 # silencer
    stack(b, 78, 84, 39, 122, 3, shield=26)
    stack(b, 88, 84, 39, 116, 3, shield=26)
    # gallery at crown height
    b.box((76, 70, 22), (92, 72, 72), flat("charcoal", 0), up=grating())
    for z in (24, 66):
        with b.rotated("z", -40, (76, 58, z)):
            b.box((76, 58, z), (78, 77, z + 2), flat("charcoal", 0))
    rail(b, 91, 22, 92, 72, 72), rail(b, 76, 22, 92, 23, 72)
    ladder(b, 92, 44, 5, 70)
    cab = welded("charcoal", 0, 0) + door(1, 3, 13, 34, "charcoal", 1) + louvres(4, 7, 7, 6)
    b.box((79, 5, 4), (93, 46, 18), welded("charcoal", 0, 0), east=cab, south=cab, up=flat("charcoal", 1))    # switchgear
    pipe(b, [(84, 46, 11), (84, 82, 11), (84, 82, 18)], 1, "rubber", 0)
    pipe(b, [(84, 82, 18), (84, 82, 28), (75, 82, 28)], 1, "rubber", 0)
    ram = m.part("ram", anim=stroke(9))
    ram.box((24, 54, 34), (56, 68, 62), welded("charcoal", 1, 0), south=welded("charcoal", 1, 0) + hazard(0, -1, 32, 3))
    ram.box((29, 48, 40), (51, 54, 56), polished("steel", 1))
    for x in (30, 44):
        ram.box((x, 68, 44), (x + 6, 86, 52), polished("steel", 2))
    return m


def am3():
    m = Model("assembling-machine-3", (3, 3), "none", res=32, pose={"work": .3})
    b = m.part("body")
    blue, dark = skin("blue", 0, 30), skin("charcoal", 0, 32)
    b.box((3, 0, 3), (93, 2, 93), flat("charcoal", -3))
    b.round((2, 2, 2), (94, 5, 94), [(6, 0), (2, 2), (0, 6)], flat("concrete", 0))
    b.round((8, 5, 20), (88, 32, 76), [(6, 0), (2, 2), (0, 6)], dark, side=dark, cap=flat("charcoal", 1))
    b.box((28, 32, 30), (68, 35, 66), flat("steel", 0), up=slots("steel", 0))
    b.box((36, 35, 38), (60, 38, 58), polished("steel", 1))
    glow = lamp(None, 4, "led", 0, 2, 32)
    with tagged(b, clean=1):
        b.round((8, 32, 22), (28, 74, 74), [(5, 0), (2, 2), (0, 5)], flat("blue"))
        b.round((68, 32, 22), (88, 74, 74), [(5, 0), (2, 2), (0, 5)], flat("blue"))
        b.box((28, 35, 44), (29, 74, 52), flat("alu"), east=flat("alu") + glow)
        b.box((67, 35, 44), (68, 74, 52), flat("alu"), west=flat("alu") + glow)

        def flutes(x, y, z, d, t):                                      # pressed aluminium belt round the crown
            if d in ("up", "down") or not 79 <= y < 91:
                return None
            return T("alu", (1, 0, -2)[(90 - y) % 3])
        with hook(b, flutes):
            b.round((4, 74, 14), (92, 103, 82), [(11, 0), (6, 2), (3, 5), (1, 8), (0, 12)], flat("blue"), cap=skin("blue", 0, 44) + bars(3, 12, -10))
    for z, dr in ((82, "south"), (12, "north")):                         # tube light over the tables
        b.box((36, 92, z), (60, 95, z + 2), flat("alu", 0), **{dr: flat("alu", 0) + lamp(1, 1, "led", 0, 22, 1)})
    # turbine-alternator on the crown
    b.box((20, 103, 36), (66, 106, 56), flat("charcoal"))
    with tagged(b, clean=1):
        with hook(b, lambda x, y, z, d, t: T("alu", 1) if x in (30, 31, 48, 49) else T("blue", -2) if x in (32, 50) else None):
            b.cyl((22, 115, 46), 12, 40, flat("blue"), axis="x")
        b.cyl((12, 115, 46), 14, 10, flat("alu"), axis="x", cap=flat("alu", 0) + disc(None, None, 22, *T("graphite", -2)) + at(None, None, 20, 20, Paint(lambda f: (c_fan("alu", -1, 9)(f), None)[1])) + disc(None, None, 6, *T("alu", 1)))
    b.round((62, 103, 33), (80, 130, 59), [(4, 0), (1, 2), (0, 5)], skin("alu", -2, 0, 12), cap=flat("alu", -1) + at(3, 4, 12, 18, ribbed("oil", 0, 3, False)))    # exhaust uptake
    b.box((87, 38, 40), (89, 70, 56), flat("blue"), east=flat("blue") + door(0, 0, 16, 32, "blue") + louvres(3, 5, 10, 9, "blue"))      # access door, cable riser, rungs
    ladder(b, 90, 62, 5, 103)
    b.box((88, 5, 28), (90, 74, 32), flat("alu", -1))
    for z0, z1 in ((3, 21), (75, 93)):                                    # enclosed transfer tables
        t = skin("alu", -1, 26)
        with tagged(b, clean=1):
            b.box((22, 5, z0), (74, 28, z1), t, south=t + (bars(3, 4, 5, m="ink") if z0 > 40 else NOTHING), up=flat("alu", 0) + at(4, 0, 44, z1 - z0, rollers("steel", 0, 4)))
    con = flat("charcoal", 1)
    b.box((78, 5, 80), (91, 22, 91), con, south=con + door(2, 4, 9, 12, "charcoal", 1))
    with b.rotated("x", 20, (84, 22, 91)):
        b.box((78, 22, 81), (91, 25, 91), con, up=con + lamp(2, 2, "screen", 0, 6, 5) + lamp(3, 3, "screen", 1, 3, 1) + lamp(9, 2, "go") + lamp(9, 5, "amber"))
    b.box((6, 5, 80), (18, 42, 92), skin("charcoal", 0), south=skin("charcoal", 0) + door(1, 3, 10, 32, "charcoal", 1) + gauge(None, 6), up=flat("charcoal", 1))
    for i, x in enumerate((32, 50)):
        ram = m.part("ram%d" % i, anim=stroke(9, 2, 0 if i == 0 else -5))
        ram.box((x, 56, 34), (x + 14, 70, 62), flat("alu", -1))
        ram.box((x + 2, 50, 40), (x + 12, 56, 56), polished("steel", 1))
        ram.box((x + 4, 70, 44), (x + 10, 78, 52), polished("steel", 2))
    return m


def models():
    return [am1(), am2(), am3()]
