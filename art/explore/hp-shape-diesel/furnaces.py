"""Furnaces. Early: a cupola of riveted boiler plate on a stone hearth, blown by a
belt-driven fan. Later: a three-phase arc furnace on rockers with its mast,
transformer house and fume main."""
from kit import Model, anim
from diesel import *            # noqa: F401,F403


def stone():
    m = Model("stone-furnace", (2, 2), "none", res=32, pose={"work": .3})
    b = m.part("body")
    S, top = blocks(), flat("stone", -1)
    b.box((2, 0, 2), (62, 4, 60), flat("stone", -1), up=flat("stone", -1))
    for lo, hi in (((5, 4, 5), (57, 30, 50)), ((5, 4, 50), (20, 30, 57)), ((42, 4, 50), (57, 30, 57)), ((20, 25, 50), (42, 30, 57)), ((20, 4, 50), (42, 8, 57))):
        b.box(lo, hi, S, up=top)
    b.boxes[-3].paint["south"] = S + bars(1, 9, 4)
    b.boxes[-5].paint["up"] = top + bars(1, 3, -2)
    b.boxes[-5].paint["south"] = firebrick(-1) + firelight(17, 5, 18, 17)
    b.box((18, 24, 57), (44, 27, 58), flat("cast", 1)), b.box((18, 7, 57), (44, 9, 60), flat("cast", 1))        # lintel and sill
    for x in (18, 41):
        b.box((x, 9, 57), (x + 3, 24, 58), flat("cast", 0))
    dr = flat("cast", 0) + panel(1, 1, 12, 13, "cast", 0) + px(2, 3, "steel", -1, 9, 1) + px(2, 10, "steel", -1, 9, 1)
    b.box((4, 9, 58), (18, 24, 60), flat("cast"), south=dr)                                                       # fire door swung open
    # shell
    c = (29, 30, 29)

    def sh(x, y, z, d, t):
        if d in ("up", "down"):
            return None
        if y in (33, 34, 49, 50, 63, 64):
            return T("cast", 1 if y % 2 == 0 else 0)
        return shell("oxide", 0, 16, 0)(x, y - 1, z, d, t)
    with hook(b, sh):
        b.cyl(c, 21, 36, flat("oxide"), cap=flat("oxide", -1))
    b.cyl((29, 66, 29), 17, 5, riveted("oxide", 0, 0), cap=flat("oxide", 0))
    b.cyl((29, 71, 29), 12, 5, flat("oxide"), cap=flat("oxide", -1))
    with tagged(b, soot=92):
        with hook(b, lambda x, y, z, d, t: T("cast", 1) if y in (88, 104) else T("cast", -2) if y in (87, 103) else None):
            b.box((23, 76, 24), (35, 118, 34), flat("cast"), up=flat("oil"))
            b.box((24, 76, 23), (34, 118, 35), flat("cast"), up=flat("oil") + rect(2, 2, 6, 8, "ember", 0) + emit(rect(3, 3, 4, 6, "ember", 0)) + emit(rect(4, 4, 2, 4, "ember", 1)))
    b.box((22, 114, 22), (36, 116, 36), flat("cast", 0))
    # charging door and chute on the east
    b.box((49, 46, 21), (53, 62, 37), flat("cast"), east=flat("cast") + firelight(4, 4, 8, 6))
    with b.rotated("z", 38, (51, 46, 29)):
        b.box((51, 45, 22), (62, 46, 36), flat("steel", -1), up=polished("steel", 0, True))
        b.box((51, 46, 21), (62, 50, 22), flat("cast", 1)), b.box((51, 46, 36), (62, 50, 37), flat("cast", 1))
    # blast fan and wind main
    with hook(b, lambda x, y, z, d, t: None):
        b.cyl((52, 38, 50), 7, 8, flat("cast", 1), axis="x", cap=flat("cast", 1) + disc(None, None, 8, *T("oil", 0)) + disc(None, None, 4, *T("steel", 0)))
    b.box((44, 40, 44), (54, 46, 50), flat("cast", 0))
    b.box((53, 30, 44), (59, 32, 57), flat("charcoal"))
    pipe(b, [(47, 43, 47), (10, 43, 47), (10, 43, 36)], 2, "cast", 0)                                              # bustle pipe
    b.box((8, 41, 24), (12, 45, 36), flat("cast", 0))
    b.box((27, 52, 49), (31, 58, 51), flat("cast", 1), south=flat("cast", 1) + lamp(1, 1, "ember", 1, 2, 3))      # peep hole
    ladder(b, 22, 7, 30, 66, "north")
    return m


def electric():
    m = Model("electric-furnace", (3, 3), "none", res=32, pose={"work": .3})
    b = m.part("body")
    slab(b, 2, 2, 94, 94)
    dark, ox = welded("charcoal", 0, 0), welded("oxide", 0, 0)
    for x in (22, 60):                                                    # rockers on their rails
        b.box((x, 5, 28), (x + 8, 8, 88), flat("charcoal", 1))
        b.box((x, 8, 34), (x + 8, 14, 80), dark), b.box((x, 10, 28), (x + 8, 14, 34), dark), b.box((x, 10, 80), (x + 8, 14, 86), dark)
    cx, cz = 45, 57

    def body(x, y, z, d, t):
        if d in ("up", "down"):
            return None
        if y >= 40:
            return T("charcoal", (1, -1, -3)[y % 3])                      # water-cooled top course
        if y in (39, 15):
            return T("oxide", 1)
        if y in (38, 16, 27):
            return T("oxide", -2)
        a = x - cx if d in ("north", "south") else z - cz
        if a % 12 == 5:
            return T("oxide", -2)
        if a % 12 == 4:
            return T("oxide", 1)
        return None
    with hook(b, body):
        b.cyl((cx, 14, cz), 31, 32, flat("oxide"), cap=flat("oxide", -1))
    b.cyl((cx, 46, cz), 29, 4, flat("oxide", 0), cap=flat("oxide"))
    b.cyl((cx, 50, cz), 21, 4, flat("oxide"), cap=flat("oxide", 1))
    b.cyl((cx, 54, cz), 12, 2, firebrick(-1), cap=firebrick(-1) + Paint(lambda f: [f.set(x, y, ("ember", 1 if vn(x / 3, y / 3, 8) > .6 else 0, 1)) for y in range(4, 20) for x in range(4, 20) if vn(x / 3, y / 3, 8) > .42]))
    # slagging door and tap
    fd = flat("cast", 0) + px(4, 3, "cast", -2, 14, 13) + firelight(5, 4, 12, 12)
    b.box((34, 17, 86), (56, 37, 90), flat("cast", 1), south=fd)
    b.box((36, 35, 90), (54, 38, 92), flat("cast", 1))
    b.box((40, 14, 88), (50, 18, 95), flat("firebrick", -1), up=flat("firebrick", -2) + emit(rect(4, 0, 2, 7, "ember", 1)))
    # mast
    for x in (28, 54):
        b.box((x, 5, 5), (x + 9, 98, 17), ox, south=ox + px(2, 0, "steel", -1, 1, 93) + px(6, 0, "steel", -1, 1, 93), up=flat("oxide"))
    b.box((26, 98, 4), (65, 106, 18), welded("oxide", 0, 0), south=welded("oxide", 0, 0) + bars(3, 3, 1, 2, 6), up=welded("oxide", 0, 20) + bars(3, 4, 3))
    b.box((37, 60, 7), (54, 64, 13), ox)
    for x in (40, 47):
        b.box((x, 106, 9), (x + 5, 109, 14), flat("cast", 1))
    # transformer house
    v = riveted("oxide", 0, 0)
    b.box((68, 5, 3), (94, 54, 24), v, south=v + door(3, 14, 14, 32, "oxide") + louvres(5, 4, 16, 6, "oxide"), east=v + louvres(3, 8, 6, 28, "oxide") + louvres(12, 8, 6, 28, "oxide"))
    b.box((67, 54, 2), (95, 57, 25), flat("oxide", 0), up=welded("oxide", 0, 14))
    por = Paint(lambda f: [f.rect(0, y, f.w, 1, T("porcelain", 1 if y % 3 == 0 else -1)) for y in range(f.h)])
    for i, x in enumerate((73, 80, 87)):
        b.box((x - 2, 57, 11), (x + 2, 66, 15), por, up=flat("copper"))
        with b.rotated("z", (32, 46, 56)[i], (x, 66, 13)):                 # flexible cables up to the mast
            b.box((x - 1, 65, 12), (x + 1, 66 + (24, 33, 42)[i], 14), flat("rubber", 1))
    # fume main: elbow off the roof, into a stack behind
    with tagged(b, soot=110):
        with hook(b, shell("cast", 0, 20, 0)):
            b.cyl((12, 5, 13), 7, 122, flat("cast"), cap=flat("oil"))
    b.box((4, 118, 5), (20, 120, 21), flat("cast", 1))
    b.cyl((24, 46, 44), 5, 24, flat("cast", 1))
    b.box((6, 62, 38), (30, 72, 50), flat("cast", 1)), b.box((6, 62, 19), (17, 72, 40), flat("cast", 1))
    # melter's stage, with rail and ladder
    b.box((77, 26, 34), (93, 28, 84), flat("charcoal", 0), up=grating())
    for z in (36, 78):
        b.box((90, 5, z), (92, 26, z + 2), flat("charcoal"))
    rail(b, 92, 34, 93, 84, 28), rail(b, 78, 83, 93, 84, 28)
    desk = flat("charcoal", 1)
    b.box((84, 28, 36), (91, 44, 46), desk, south=desk + gauge(0, 2) + lamp(2, 10, "red"), west=desk + gauge(1, 2), up=desk)
    ladder(b, 80, 84, 5, 28, "south")
    for i, (x, z) in enumerate(((36, 60), (54, 60), (45, 46))):
        e = m.part("electrode%d" % i, anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=4, rate=.7 + .2 * i, wave="tri"))
        rod = flat("graphite", 0) + Paint(lambda f: [f.rect(0, y, f.w, 1, T("graphite", 2)) for y in range(5, f.h, 12)]) + emit(rect(0, -1, 6, 2, "fire", 2) + rect(0, -3, 6, 2, "fire", 1) + rect(0, -5, 6, 2, "ember", 1))
        e.box((x - 3, 56, z - 3), (x + 3, 104, z + 3), rod, up=flat("graphite", 1))
        a = flat("oxide", -1)
        e.box((x - 2, 88, 19), (x + 2, 94, z - 5), a, up=flat("copper", 0) + px(0, 0, "oxide", -1, 1, 60), east=a + px(0, 0, "copper", 0, 60, 1))
        e.box((x - 5, 86, z - 5), (x + 5, 95, z + 5), flat("cast", 1), up=flat("cast", 1) + rect(2, 2, 6, 6, "copper", 0))
    return m


def models():
    return [stone(), electric()]
