"""Furnaces. Stone: a masonry-hearthed cupola, hand charged from a deck, blown
by a small fan. Electric: a tilting arc furnace with its electrode mast,
transformer vault, fume elbow and working platform."""
from kit import Model, anim
from kit.paint import Paint, at, emit, rect
from painters import (NOTHING, T, bare, bars, cast, concrete, door, drips, firebrick, flat, galv, grating, hatch, hazard, iron, lamp, louvre, nameplate, noise, on,
                      placard, plate, porcelain, px, ribbed, rivets, rows, seam, stonework)
from parts import (ALL5, beam, bolts, cabinet, deck, drum, edgebolts, handwheel, motor, pipe, post, rail, rung, slab, strut)


def glow(f):
    """The fire seen through a mouth: brightest low in the middle."""
    for y in range(f.h):
        for x in range(f.w):
            u, v = abs((x + .5) / f.w * 2 - 1), (y + .5) / f.h
            k = v * 1.5 - u * .75 + noise(x, y, 3, 71) * .5
            if k > 1.15: f.set(x, y, ("fire", 2, 1))
            elif k > .85: f.set(x, y, ("fire", 1, 1))
            elif k > .55: f.set(x, y, ("fire", 0, 1))
            elif k > .28: f.set(x, y, ("ember", 1, 1))


def soot(cx, r, h):
    """Smoke-blackening fanning up from an opening at the foot of the face."""
    def fn(f):
        for y in range(f.h):
            up = f.h - 1 - y
            for x in range(f.w):
                k = 1 - abs(x - cx) / (r + up * .25) - up / h + noise(x, y, 4, 72) * .5
                if k > .2:
                    f.step(x, y, -2 if k > .75 else -1)
    return Paint(fn)


def bands(every=14, m="oxide"):
    """Riveted strap bands round a cased shaft."""
    def fn(f):
        for y in range(3, f.h, every):
            for x in range(f.w):
                f.step(x, y, 1), f.step(x, y + 1, 1), f.step(x, y + 2, 1), f.step(x, y + 3, -2)
                if x % 5 == 2:
                    f.step(x, y + 1, 1), f.step(x, y + 2, -1)
    return Paint(fn)


def stone():
    m = Model("stone-furnace", (2, 2), "none", pose={"work": .3}, res=32, contact=0)
    b = m.part("body")
    slab(b, 1, 1, 63, 63, stain=on(lambda f: [f.step(x, y, -1 - (y > 54)) for y in range(f.h) for x in range(f.w) if abs(x - 27) < 14 and y > 46]))
    S, top = stonework(), flat("stone", 1)
    # hearth, built round the mouth
    b.box((5, 3, 5), (51, 8, 53), stonework(-1), up=flat("stone", 0))                                          # footing course
    fire = firebrick(-1) + on(glow)
    b.box((7, 8, 7), (49, 38, 43), S, up=top, south=at(14, 8, 14, 22, fire))
    for lo, hi in (((7, 8, 43), (21, 38, 51)), ((35, 8, 43), (49, 38, 51)), ((21, 30, 43), (35, 38, 51))):
        b.box(lo, hi, S, up=top)
    b.boxes[-3].paint["east"] = b.boxes[-2].paint["west"] = firebrick(0) + on(lambda f: [f.step(x, y, 1) for y in range(f.h) for x in range(f.w) if y > 14])
    b.boxes[-1].paint["down"] = firebrick(-1)
    b.box((21, 8, 43), (35, 9, 51), firebrick(-1), up=firebrick(0) + emit(rect(None, 0, 8, 4, "ember", 1)))
    for lo, hi in (((18, 8, 51), (21, 33, 53)), ((35, 8, 51), (38, 33, 53)), ((18, 30, 51), (38, 33, 53))):    # cast door frame
        b.box(lo, hi, iron(1))
    b.box((8, 11, 52), (18, 30, 54), iron(0), south=iron(0) + hatch(1, 2, 8, 15) + px(-2, 9, "steel", 1, 1, 3))    # fire door, swung open
    b.box((16, 3, 53), (40, 6, 61), stonework(0, 12, 6), up=flat("stone", 0) + emit(rect(None, 0, 6, 1, "ember", 0)))          # hearth step
    # shaft: cased cupola, hood, stack
    casing = cast("oxide", 0, False) + bands()
    drum(b, (28, 38, 28), 19, 30, casing, cap=cast("oxide", -1, False))
    for q in b.boxes[-7:]:
        if q.hi[2] == 47:
            q.paint["south"] = casing + soot(q.hi[0] / 2 - q.lo[0] / 2, 8, 24) + bars(1, x=0, y=5, w=2, h=5)
    drum(b, (28, 68, 28), 14, 6, cast("oxide", -1, False), cap=cast("oxide", -1, False) + bars(1, x=1, y=-3, w=2, h=5))
    drum(b, (28, 74, 28), 7, 32, cast("oxide", 0, False) + bands(16) + on(lambda f: [f.step(x, y, -2 if y < 7 else -1) for y in range(16) for x in range(f.w) if y < 9 or noise(x * 4, y, 6, 3) > .5]),
         cap=flat("cast", -2) + emit(rect(None, None, 4, 4, "ember", 0)))
    b.cyl((28, 102, 28), 9, 2, iron(0), cap=iron(1))      # spark ring
    # charging deck with ladder, charging door and hopper
    deck(b, (47, 50, 8), (63, 52, 46), "cast")
    for z in (9, 42):
        post(b, 59, z, 3, 50, "cast")
    strut(b, "xy", 42, (49, 40), (59, 50), 2, 2, flat("cast", 1))
    rail(b, (62, 8), (62, 46), 52)
    rail(b, (48, 8), (62, 8), 52)
    rung(b, "south", 50, 47, 3, 69, 10)
    b.box((45, 52, 21), (49, 66, 35), iron(0), east=iron(0) + hatch(1, 1, 12, 12) + px(10, 6, "steel", 1, 1, 3))      # charging door
    b.box((50, 52, 12), (60, 58, 22), iron(1), up=flat("grime", 0) + on(lambda f: [f.set(x, y, T("charcoal", 1) if noise(x, y, 1.6, 73) > .6 else T("grime", 1)) for y in range(1, f.h - 1) for x in range(1, f.w - 1)]))   # coke tub
    # blast fan and tuyere main
    motor(b, (55, 12, 16), 10, "z", 5, "cast")
    drum(b, (55, 13, 10), 8, 6, cast("oxide", -1, False), axis="z", cap=flat("oxide", -1) + rect(None, None, 6, 6, "cast", -2))
    b.box((50, 3, 9), (60, 6, 28), iron(-1), only=ALL5)
    pipe(b, [(55, 20, 13), (55, 26, 13), (49, 26, 13)], 3, "cast", 1)
    return m


def electric():
    m = Model("electric-furnace", (3, 3), "none", pose={"work": .3}, res=32, contact=0)
    b = m.part("body")
    slab(b, 2, 2, 94, 94, 4, stain=on(lambda f: [f.step(x, y, -1) for y in range(f.h) for x in range(f.w) if abs(x - 38) < 22 and y > 60]))
    ox, dark = plate("oxide", 0, 0), plate("charcoal", 0, 0)
    CX, CZ = 38, 58
    # tilting cradle on rockers
    for x in (18, 54):
        b.box((x, 4, 34), (x + 6, 12, 84), flat("charcoal", -1))
    b.box((10, 12, 32), (66, 17, 86), dark, up=flat("charcoal", -1) + edgebolts(14), south=dark + hazard(0, 0, 56, 3))
    strut(b, "yz", 34, (5, 22), (13, 32), 8, 4, bare(0))                                                       # tilt ram
    # shell, roof ring, refractory roof
    def shell(f):
        for x in range(5, f.w, 12):
            for y in range(f.h):
                f.step(x, y, 1), f.step(x + 1, y, 1), f.step(x + 2, y, -2)
        for y in (0, 1, 2, 3, 4, 5):
            f.rect(0, y, f.w, 1, T("charcoal", (1, 0, -2)[y % 3]))
        for y in range(f.h - 5, f.h):
            for x in range(f.w):
                f.step(x, y, -1)
    drum(b, (CX, 17, CZ), 28, 28, ox + on(shell), cap=plate("oxide", -1, 0))
    drum(b, (CX, 45, CZ), 25, 4, flat("charcoal", 0), cap=plate("oxide", 0, 0) + on(lambda f: [(f.step(x, y, -2), f.step(x + 1, y, 1)) for y in range(f.h) for x in range(f.w) if abs(x - y) < 1 or abs(x + y - f.w + 1) < 1]))
    hot = firebrick(-1) + on(lambda f: [f.set(x, y, ("ember", 1 if ((x - f.w / 2) ** 2 + (y - f.h / 2) ** 2) ** .5 < 4 + noise(x, y, 3, 5) * 3 else 0, 1)) for y in range(f.h) for x in range(f.w) if ((x - f.w / 2) ** 2 + (y - f.h / 2) ** 2) ** .5 < 5.5 + noise(x, y, 3, 5) * 4])
    drum(b, (CX, 49, CZ), 14, 3, firebrick(0), cap=hot)
    # slag door and tap spout, south
    b.box((29, 20, 85), (47, 38, 88), flat("charcoal", 1), south=flat("charcoal", 1) + at(3, 3, 12, 13, flat("oxide", -1) + hatch(0, 0, 12, 13) + emit(rect(1, -1, 10, 1, "fire", 0))))
    b.box((33, 16, 86), (43, 20, 94), plate("oxide", -1, 0), up=firebrick(-1) + emit(rect(None, 0, 4, 8, "fire", 1) + rect(None, 0, 2, 8, "fire", 2)))
    # electrode mast: three guided columns and a crosshead
    b.box((20, 4, 8), (58, 9, 24), dark, up=dark + edgebolts(9))
    for x in (22, 50):
        b.box((x, 9, 10), (x + 6, 88, 22), ribbed("oxide", 0, 12), south=beam("oxide"))
    b.box((20, 88, 9), (58, 96, 23), ox, south=ox + nameplate(15, 2, 8, 4))
    for y in (34, 62):
        b.box((28, y, 13), (50, y + 3, 19), flat("oxide", -1))
    rung(b, "north", 34, 9, 9, 104, 10)
    # transformer vault, bushings, water-cooled cables
    vault = plate("oxide", 0, 0)
    b.box((68, 4, 4), (94, 46, 34), vault, south=vault + door(9, -1, 14, 32, True) + placard(-3, 8) + bars(3, x=1, y=2, w=1, h=4), up=plate("oxide", 0, 0) + bars(3, x=1, y=-3, w=2, h=5) + hatch(12, 4, 10, 10),
          east=vault + louvre(3, 8, 24, 10, "oxide") + louvre(3, 22, 24, 10, "oxide"))
    for x in (71, 78, 85):
        b.box((x, 46, 9), (x + 4, 57, 13), porcelain(), up=flat("copper"))
    for i, x in enumerate((71, 78, 85)):
        strut(b, "xy", 9 + i, (x + 2, 56), (57, 84 - i * 6), 3, 2, flat("rubber", 1))
    # fume elbow off the fourth hole, away to the west and down
    pipe(b, [(20, 49, 50), (20, 72, 50), (8, 72, 50), (8, 72, 14), (8, 4, 14)], 5, "galv", -1, (True, True))
    # working platform on the east side, with its ladder and control desk
    deck(b, (68, 30, 40), (94, 32, 92), "charcoal", grating())
    for x, z in ((90, 41), (90, 88), (69, 88)):
        post(b, x, z, 4, 30)
    rail(b, (93, 40), (93, 92), 32)
    rail(b, (81, 91), (94, 91), 32)
    rung(b, "south", 70, 92, 4, 49, 10)
    b.box((82, 32, 42), (92, 50, 50), flat("charcoal", 1), south=flat("charcoal", 1) + lamp(2, 3, "screen", 0, 5, 3) + lamp(2, 8, "red") + lamp(4, 8, "amber") + rect(6, 8, 1, 1, "go", 0), up=flat("charcoal", 2))
    # cooling water: supply header under the platform, to the shell band
    pipe(b, [(78, 4, 60), (78, 24, 60), (66, 24, 60)], 2, "galv", 0, (False, True))
    pipe(b, [(78, 4, 74), (78, 24, 74), (62, 24, 74)], 2, "galv", 0, (False, True))
    handwheel(b, (81, 14, 60), "x", 3)
    # electrodes, clamps, arms
    for i, (x, z) in enumerate(((CX - 9, CZ + 3), (CX + 3, CZ + 3), (CX - 3, CZ - 9))):
        e = m.part("electrode%d" % i, anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=4, rate=.7 + .2 * i, wave="tri"))
        hotend = on(lambda f: [f.set(x_, f.h - 1 - k, ("fire", 1 if k < 1 else 0, 1) if k < 2 else ("ember", 1 if k < 4 else 0, 1)) for k in range(8) for x_ in range(f.w) if k < 5 + (x_ * 5 + i) % 3])
        rod = flat("graphite", 1) + on(lambda f: [f.rect(0, y, f.w, 1, T("graphite", -1)) for y in range(8, f.h, 14)]) + hotend
        q = e.box((x, 50, z), (x + 6, 86, z + 6), rod, up=flat("graphite", 2))
        e.box((x - 2, 74, z - 2), (x + 8, 81, z + 8), flat("charcoal", 1), up=flat("charcoal", 1) + rect(2, 2, 6, 6, "copper", 0), south=flat("charcoal", 1) + on(lambda f: bolts([(1, 2), (-2, 2)])(f)))    # holder clamp
        ax = (27, 42, 35)[i]
        if i < 2:
            e.box((x, 75, 24), (x + 6, 80, z - 2), plate("oxide", 0, 0), up=plate("oxide", 0, 0) + on(lambda f: (f.rect(1, 0, 1, f.h, T("copper", 1)), f.rect(4, 0, 1, f.h, T("copper", 1)))))
        else:
            e.box((x, 75, 24), (x + 6, 80, z - 2), plate("oxide", 0, 0), up=plate("oxide", 0, 0) + on(lambda f: (f.rect(1, 0, 1, f.h, T("copper", 1)), f.rect(4, 0, 1, f.h, T("copper", 1)))))
    c = m.part("carriage", anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=3, rate=.8, wave="tri"))
    c.box((28, 70, 11), (50, 84, 24), flat("charcoal", 1), south=flat("charcoal", 1) + edgebolts(6))        # mast carriage the arms bolt to
    return m


def models():
    return [stone(), electric()]
