"""Furnaces: a masonry shaft kiln, then an electric arc furnace. A squat hot
vessel with its mouth to the south and tall things standing out of the roof."""
from kit import Model, anim
from kit.paint import Paint, disc, emit, rect
from painters import (T, bare, bars, cast, concrete, firebrick, flat, hazard, iron, lamp, louvre, placard, plate, porcelain,
                      px, ribbed, rivets, rows, stonework)


def straps(f):
    """Two riveted strap bands round the iron casing."""
    for y in (2, f.h - 4):
        f.rect(0, y, f.w, 1, T("oxide", 1))
        for x in range(1, f.w, 3):
            f.set(x, y, T("oxide", 2))


def soot(f):
    """Smoke-blackening that fans up from the mouth."""
    c = f.w // 2
    for y in range(f.h):
        for x in range(f.w):
            if abs(x - c) <= 5 - y // 2 + (x * 3 + y) % 2 and y < 8:
                f.step(x, f.h - 1 - y, -1)


def stone():
    m = Model("stone-furnace", (2, 2), "none", pose={"work": .3})
    b = m.part("body")
    S = stonework(-1)
    slab = flat("stone", -1) + Paint(lambda f: [f.set(x, y, ("stone", 0)) for y in range(f.h) for x in range(f.w) if x % 7 == 3 or y % 7 == 3])
    fire = firebrick(-1) + emit(rect(10, 5, 8, 5, "fire", 0) + rect(11, 7, 6, 3, "fire", 1) + rect(13, 8, 2, 2, "fire", 2))
    for lo, hi in (((2, 0, 2), (30, 14, 28)), ((2, 0, 28), (11, 14, 30)), ((21, 0, 28), (30, 14, 30)), ((11, 0, 28), (21, 4, 30)), ((11, 12, 28), (21, 14, 30))):
        q = b.box(lo, hi, S, up=slab)                               # hearth, built round the mouth
    b.boxes[0].paint["south"] = fire                                # the back of the mouth
    for x in (11, 19):
        b.box((x, 10, 28), (x + 2, 12, 30), firebrick())            # arch corners
    b.box((10, 2, 30), (22, 4, 32), flat("stone", -1), up=flat("stone", 0))    # hearth lip
    door = iron(1) + rows("cast", (0, 0, 0, 2), 0) + px(-2, 3, "steel", 0)
    b.box((4, 4, 30), (10, 12, 31), iron(1), south=door)            # door, hung open
    casing = cast("oxide") + Paint(straps)
    b.box((5, 14, 5), (27, 26, 27), casing, south=casing + Paint(soot) + bars(1), up=cast("oxide", -1))   # iron-cased shaft
    b.box((9, 26, 7), (23, 30, 21), cast("oxide"), up=cast("oxide", -1) + bars(1, y=-3))   # hood
    stack = cast("oxide", 0, False) + Paint(lambda f: (f.rect(0, 0, f.w, 3, T("cast", 0)), f.rect(0, 3, f.w, 1, T("oxide", -2))))
    b.box((13, 30, 11), (19, 44, 17), stack, up=flat("cast", -2) + emit(rect(1, 1, 4, 4, "ember", 0) + rect(2, 2, 2, 2, "ember", 1)))   # stack, sooted, glowing at the throat
    b.box((12, 41, 10), (20, 42, 18), iron(0))                      # cap ring
    with b.rotated("z", 45, (27, 15, 14)):                          # charging chute
        b.box((26, 14, 10), (33, 15, 18), bare(-1), up=bare(0))
        b.box((26, 15, 10), (33, 17, 11), iron(0))
        b.box((26, 15, 17), (33, 17, 18), iron(0))
    return m


def shell_side(f):
    for y in range(f.h):
        for x in range(f.w):
            if y < 4:
                f.set(x, y, T("charcoal", 1 if y % 2 else -1))      # water-cooled band: pipe rows
    if f.w >= 6:
        c = f.w // 2
        f.rect(c - 1, 4, 1, f.h - 4, T("oxide", 1)), f.rect(c, 4, 1, f.h - 4, T("oxide", -1))


def electric():
    m = Model("electric-furnace", (3, 3), "none", pose={"work": .3})
    b = m.part("body")
    ox = plate("oxide", 0, 8)
    pad = concrete(-1)
    b.box((1, 0, 1), (47, 2, 47), pad, up=pad + hazard(18, -1, 12, 3), south=pad + hazard(18, 0, 12, 2))   # foundation, tap apron
    frame = plate("charcoal", 0, 8)
    b.box((7, 2, 13), (41, 7, 47), frame, up=flat("charcoal", -1))  # tilting platform
    for x in (10, 34):
        b.box((x, 2, 11), (x + 4, 5, 13), flat("charcoal", -1))     # rocker ends
    b.cyl((24, 7, 30), 16, 14, plate("oxide", 0, 0) + Paint(shell_side), cap=plate("oxide", -1, 0))   # shell
    b.cyl((24, 21, 30), 14, 2, plate("oxide", -1, 0), cap=plate("oxide", 0, 7))     # roof ring
    centre = firebrick(1) + emit(rect(5, 5, 6, 6, "ember", 0) + rect(7, 7, 2, 2, "ember", 1))        # the roof glows between the electrodes
    b.cyl((24, 23, 30), 8, 2, firebrick(0), cap=centre)             # refractory centre
    b.box((14, 2, 3), (18, 34, 9), ox)                              # gantry
    b.box((30, 2, 3), (34, 34, 9), ox)
    b.box((14, 34, 3), (34, 38, 9), ox, south=ox + px(2, 1, "steel", -1, 16, 1))
    vault = plate("oxide", 0, 6)
    b.box((35, 2, 2), (47, 22, 10), vault, south=vault + louvre(2, 9, 8, 6, "oxide", 0) + placard(5, 3) + bars(3, x=1, y=1, w=1, h=4),
          east=vault + louvre(1, 9, 6, 6, "oxide", 0), up=plate("oxide", -1, 0) + bars(3, y=-3))        # transformer vault
    for x in (37, 41, 45):
        b.box((x - 1, 22, 4), (x + 1, 26, 6), porcelain(), up=flat("copper"))       # bushings
    for x, deg, top in ((37, 15, 38), (41, 30, 40)):                # cables up to the crosshead
        with b.rotated("z", deg, (x, 26, 5)):
            b.box((x - 1, 26, 4), (x + 1, top, 6), flat("rubber", 1))
    trough = flat("firebrick", -1)
    b.box((21, 10, 46), (27, 14, 48), plate("oxide", -1, 0), up=trough + emit(rect(None, None, 2, 2, "fire", 1)))   # tap spout
    for i, (x, z) in enumerate(((17, 31), (28, 31), (23, 24))):
        e = m.part("electrode%d" % i, anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=2, rate=.7 + .2 * i, wave="tri"))
        rod = flat("graphite") + Paint(lambda f: [f.rect(0, y, f.w, 1, T("graphite", 1)) for y in range(3, f.h, 5)]) + emit(rect(0, -1, 3, 2, "fire", 1) + rect(0, -3, 3, 1, "fire", 0) + rect(1, -1, 1, 1, "arc", 1))
        e.box((x, 23, z), (x + 3, 39, z + 3), rod, up=flat("graphite", 1))
        arm = plate("oxide", 0, 0)
        e.box((x, 38, 9), (x + 3, 40, z - 1), arm, up=arm + Paint(lambda f: f.rect(1, 0, 1, f.h, T("copper"))))     # arm with its copper bus tube
        e.box((x - 1, 37, z - 1), (x + 4, 41, z + 4), plate("charcoal", 1, 0), up=flat("charcoal", 1) + px(1, 1, "copper", 0, 3, 3))   # clamp
    return m


def models():
    return [stone(), electric()]
