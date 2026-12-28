"""Drills and the pumpjack: ochre, power at the back, the hole in the open, ore out to the north."""
import math
from kit import anim, Model
from kit.paint import at, Face, Paint
from painters import (
    add, arrow, bars, bolts, box, chequer, door, fan, fill, frame, h01, hazard, hseam, lattice, light, louvre, noise, NOTHING, planks, plate,
    pocket, recess, ribs, run, shade, slots, smudge, T, text, timber, vseam, wheel)
from shapes import _fill, bar, boom, cone, handrail, hcyl, ladder_at, lamp, lug, opening, pipe, round_cap, skid, strut, stub_conveyor, vcyl


# ==== burner-mining-drill ==== from fp-burner-mining-drill/burnerdrill.py
# Burner mining drill: a steam cable-tool rig, the churn drill of 1900. A rope over a three-legged
# derrick lifts a heavy string of tools and drops it; a donkey boiler, fired from a coal hopper, works
# the winch. As on its descendants the power is at the back, the hole in the open, and the ore climbs
# out over the north edge: over the western of the two tiles, where the game's data drops it.

C = (26, 25)                # the hole
B = (14, 47)                # the boiler
SH = (21, 38)               # winch shaft (y, z)
STROKE, RATE = 12, .8       # the drop of the tools, and drops a second


def worn(d=0, seed=0, bare=.6, foot=0, rungs=0):
    """Quarry ochre most of a lifetime on: chalked where it holds, gone to brown iron along the
    edges and, on a leg, up from the `foot`. `rungs` welds a climbing cleat every so many pixels."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                e = min(x, f.w - 1 - x)
                n = .75 * noise(x, y * .45, 7, seed) + .25 * noise(x, y, 3, seed + 7)
                n += (.1 if e == 0 else 0) + max(0, foot - (f.h - 1 - y)) / max(1, foot) * .35
                if n > bare:
                    f.set(x, y, T("rust", -.9) if n < bare + .03 else T("iron", .6 + 1.6 * (n - bare)))
                else:
                    f.set(x, y, T("yellow", d + (.5 if n > bare - .03 else -.5 * noise(x, y, 6, seed + 3))))
        for y in range(5, f.h if rungs else 0, rungs or 1):
            f.rect(1, y, f.w - 2, 1, T("steel", .8)), f.rect(1, y + 1, f.w - 2, 1, T("ink"))
    return Paint(fn)


def unrolled(paint, n, w, h):
    """One drawing wrapped round the n gores of a `cone`; gore 0, the south, is its first strip."""
    memo = {}

    def gore(i):
        def fn(f):
            if "f" not in memo:
                memo["f"] = paint(Face(n * w, h, pal=f.pal))
            f.px = memo["f"].crop(i * w, 0, f.w, f.h).px
        return Paint(fn)
    return gore


def drum(b, c, r, y0, y1, paint, cap=None, n=8):
    """A small upright cylinder: n flat gores and a lid."""
    w = math.ceil(2 * r * math.tan(math.pi / n) + .4)
    cone(b, c, r, r, y0, y1, unrolled(paint, n, w, y1 - y0), n=n)
    if cap:
        b.box((c[0] - r, y1 - 1, c[1] - r), (c[0] + r, y1, c[1] + r), None, up=round_cap(cap, r, n), solid=False).facet = "lrtb"


def fire(f):
    for y in range(f.h):
        for x in range(f.w):
            e = min(x, f.w - 1 - x) / f.w
            k = .7 + 3.2 * y / f.h + 2.2 * (noise(x, y, 4, 8) - .5) + min(0, (e - .2) * 5)
            f.set(x, y, ("fire", max(0, min(4, round(k))), 1))
    for x in range(f.w):
        if h01(x // 2, 1, 13) > .4:
            f.set(x, f.h - 1, T("oil", 0)), f.set(x, f.h - 2, T("oil", 0) if h01(x // 2, 2, 13) > .6 else ("fire", 1, 1))


def coal(f):
    for y in range(f.h):
        for x in range(f.w):
            f.set(x, y, T("rubber", 3.2 * (h01(x // 2, y // 2, 4) - .4) + (1.4 if h01(x, y, 5) > .93 else 0)))


def ore(f):
    """Broken ore between the flights of a drag chain."""
    for y in range(f.h):
        for x in range(f.w):
            f.set(x, y, T("stone", 2.4 * (noise(x, y, 3, 9) - .5) + (1 if h01(x // 2, y // 2, 4) > .8 else -.2)))
            if y % 7 in (3, 4):
                f.set(x, y, T("steel", -.4 if y % 7 == 3 else -1.6))


def pit(f):
    c, d = f.w / 2, f.h / 2
    for y in range(f.h):
        for x in range(f.w):
            r = math.hypot(x + .5 - c, y + .5 - d)
            f.set(x, y, T("oil", -1) if r < 10 else T("dirt", -.6 + 2.4 * (noise(x, y, 4, 3) - .5)) if r < 15 + 2 * noise(x, y, 3, 5) else None)


def fluted(f):
    """The stem: slow spiral flutes worn bright on their lands, clay in the grooves."""
    for y in range(f.h):
        for x in range(f.w):
            k = (y + x * 26 / f.w) % 13
            f.set(x, y, T("steel", 1.4 if k < 1 else 0 if k < 7 else -.6) if k < 8 else T("dirt", -1.4))


def drill():
    m = Model("burner-mining-drill", (2, 2), "none", res=32, contact=0, pose={"work": .3})
    b = m.part("body")
    # ---- a timber sled: two runners shod with iron, a deck of planks at the back, a sill in front
    for x in (2, 52):
        s = timber("h") + box(0, 0, 4, 8, "char", .3) + box(-1, 0, 4, 8, "char", .3) + bolts(y=2, start=1, pitch=58)
        b.box((x, 0, 2), (x + 9, 8, 62), s, east=s + pocket(24, y=2, w=12, h=4, c="yellow"), west=s + pocket(24, y=2, w=12, h=4, c="yellow"),
              up=timber("v") + box(0, 0, 9, 4, "char", .5) + box(0, -1, 9, 4, "char", .5))
    b.box((11, 1, 3), (52, 6, 8), timber("h"))
    b.box((3, 7, 34), (57, 9, 62), planks(-.6, "v", 6), side=planks(-1))
    b.box((11, 0, 10), (41, 1, 40), None, up=Paint(pit))
    cone(b, C, 14, 10, 1, 5, fill("dirt", .2), n=8)
    # ---- donkey boiler: black, riveted in two strakes, burnt red round the fire
    def shell(f):
        fill("char", -.2)(f)
        smudge(3, 34, 30, 12, 0, "rust")(f)
        (hseam(16) + bolts(y=14, pitch=3) + bolts(y=18, pitch=3) + bolts(y=1, pitch=3) + vseam(24, y0=17) + vseam(52, y1=16) + bolts(x=22, pitch=3, start=18))(f)
        (run(40, 17, 14) + run(66, 2, 12) + run(12, 2, 10))(f)
        for x in (49, 56):                                       # draught doors to the north-west, where the ore side sees them
            f.rect(x, 22, 7, 9, T("iron", .5)), f.rect(x + 1, 23, 5, 7, T("oil", 0))
            for j in (24, 26, 28):
                f.rect(x + 1, j, 5, 1, ("fire", 2 if j < 28 else 3, 1))
    cone(b, B, 12, 12, 9, 44, unrolled(Paint(shell), 12, 7, 35), n=12)
    _fill(b, (B[0] - 12, 9, B[1] - 12), (B[0] + 12, 44, B[1] + 12), "y")
    cone(b, B, 13, 13, 41, 44, fill("char", .5) + bolts(y=1, pitch=2), n=12)
    cone(b, B, 13, 6, 44, 47, fill("char", .3), n=12)
    drum(b, B, 6, 46, 50, fill("char", .5) + bolts(y=1, pitch=3), fill("char", .6) + bolts(y=1, pitch=3))
    drum(b, B, 4, 49, 77, fill("rust", -1) + box(0, 0, 40, 3, "char", .4) + shade(0, 3, 40, 7, -1.2) + hseam(14), fill("char", .5) + at(1, 1, 6, 6, round_cap(fill("oil", -1), 3, 8)))
    b.box((7, 9, 57), (21, 26, 62), fill("iron", .3) + bolts(y=1, pitch=4) + bolts(y=-3, pitch=4),
          south=fill("iron", .3) + bolts(x=1, pitch=5) + bolts(x=-2, pitch=5) + box(2, 1, 10, 10, "char", -1) + at(3, 2, 8, 8, Paint(fire)) + light(3, 13, 2, 2, "fire", 1) + light(6, 13, 2, 2, "fire", 2) + light(9, 13, 2, 2, "fire", 1))
    # ---- coal hopper, and the screw that feeds the fire from it
    h = worn(.1, 21, .72)
    b.box((37, 26, 43), (57, 36, 63), h + bolts(y=1, pitch=5), south=h + bolts(y=1, pitch=5) + text("D1", 3, 3) + bars(1, 14, 3, 3, 5), east=h + bolts(y=1, pitch=5) + text("1.9T", 3, 3),
          up=Paint(coal) + frame("yellow", .2, 2))
    b.box((41, 36, 47), (52, 39, 58), Paint(coal), rot=("y", 20, (47, 36, 53)))
    cone(b, (47, 53), 5, 10, 14, 26, lambda i: worn(-.2, 30 + i, .62, 6) + bolts(y=1, pitch=4), n=4)
    b.box((41, 9, 47), (53, 14, 59), fill("char", .2) + bolts(y=1, pitch=4))
    b.box((25, 11, 50), (41, 16, 55), fill("char", 0) + slots((0, 0, 0, -1.2), "v"))
    for x in (37, 55):
        for z in (43, 61):
            b.box((x, 9, z), (x + 2, 26, z + 2), fill("char", .5))
    # ---- winch: drum, bearings, an upright cylinder over its crank
    y, z = SH
    for x in (35, 50):
        b.box((x, 9, z - 5), (x + 3, y + 3, z + 5), fill("char", .3) + bolts(y=1, pitch=6))
    b.box((27, 33, z - 4), (35, 46, z + 4), fill("char", .2) + hseam(3, 9) + bolts(y=1, pitch=3), up=fill("char", .5) + bolts(y=1, pitch=3) + bolts(y=-3, pitch=3))
    b.box((20, 38, z - 2), (27, 41, z + 1), fill("steel", -1))
    for q in (z - 4, z + 2):
        b.box((27, 9, q), (29, 33, q + 2), fill("steel", -.8))
    w = m.part("winch", anim=anim("spin", (0, y, z), (1, 0, 0), "work", scale=-math.degrees(STROKE / 6), rate=RATE, wave="tri"))
    hcyl(w, "x", (y, z), 6, 38, 50, lambda k: ("steel", (.9, -.2, -1.6)[k % 3]))
    f = m.part("flywheel", anim=anim("spin", (0, y, z), (1, 0, 0), "work", scale=720 * RATE))
    hcyl(f, "x", (y, z), 11, 57, 61, lambda k: ("steel", .3))
    f.box((57, y - 11, z - 11), (61, y + 11, z + 11), wheel("char", 3, 3, 4, .8), only=("east", "west"), solid=False)
    f.box((53, y - 2, z - 2), (62, y + 2, z + 2), fill("steel", .4), solid=False)
    f.box((29, y - 5, z - 1), (32, y + 2, z + 2), fill("steel", 0), solid=False)
    r = m.part("rod", anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=8, rate=2 * RATE, wave="tri"))
    r.box((32, y - 5, z - 1), (34, 36, z + 1), fill("steel", 1.2), only=("north", "south", "east", "west"))
    # ---- three-legged derrick, a sheave under its crown
    for i, (p, q) in enumerate((((5, 8, 8), (22, 82, 27)), ((56, 8, 8), (30, 82, 27)), ((34, 9, 60), (26, 82, 37)))):
        l = worn(.2, 40 + i * 9, .64, 26)
        boom(b, p, q, 6, 5, worn(.2, 40 + i * 9, .64, 26, 8 if i == 2 else 0) + (NOTHING if i == 2 else bolts(x=1, pitch=8) + bolts(x=-2, pitch=8)), l + run(2, 20, 20))
        b.box((p[0] - 5, p[1], p[2] - 4), (p[0] + 5, p[1] + 3, p[2] + 4), fill("char", .4) + bolts(y=0, pitch=7))
    b.box((18, 81, 22), (34, 87, 40), worn(.2, 5, .56) + bolts(y=1, pitch=5), up=worn(.4, 6, .64) + arrow(4, 5) + bolts(y=1, pitch=13) + bolts(y=-3, pitch=13), down=worn(-1)).clean = True      # its wear is drawn: the arrow must stay readable
    for x in (22, 28):
        b.box((x, 67, 27), (x + 2, 81, 33), fill("char", .5) + bolts(y=8, pitch=3), only=("north", "south", "east", "west"))
    lug(b, 26, 87, 37)
    v = m.part("sheave", anim=anim("spin", (0, 72, 30), (1, 0, 0), "work", scale=-math.degrees(STROKE / 6), rate=RATE, wave="tri"))
    hcyl(v, "x", (72, 30), 6, 25, 27, lambda k: ("steel", -1))
    v.box((25, 66, 24), (27, 78, 36), wheel("steel", 2, 2, 4, 0), only=("east", "west"), solid=False)
    bar(b, (42, y + 2, z - 5), (26, 73, 35), fill("steel", .2), 2)
    # ---- the string of tools: rope, socket, fluted stem, a star bit
    t = m.part("tools", anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=STROKE, rate=RATE, wave="tri"))
    t.box((25, 50, 24), (27, 73, 26), fill("steel", .2) + slots((0, -.8)), only=("north", "south", "east", "west"))
    drum(t, C, 3, 44, 51, fill("char", .8) + hseam(2), fill("char", 1.2))
    s = m.part("string", parent="tools", anim=anim("spin", (C[0], 0, C[1]), (0, 1, 0), "work", scale=60))
    drum(s, C, 5, 15, 45, Paint(fluted) + box(0, 0, 60, 3, "char", .8) + box(0, 24, 60, 3, "char", .8), fill("char", .8))
    drum(s, C, 6, 9, 17, fill("steel", -.6) + hseam(3), fill("steel", 0))
    for a, k in ((0, 0), (90, 1)):
        s.box((C[0] - 8, 1, C[1] - 2), (C[0] + 8, 10 - k, C[1] + 2), fill("steel", -.4) + box(0, -1, 40, 2, "steel", 2) + shade(0, 0, 40, 2, -.6), up=fill("steel", .4), rot=("y", a, (C[0], 1, C[1])))
    # ---- ore: a drag chain out of the pit, over the north edge
    x0, x1, tail, head = 10, 30, (6, 15), (19, 2)
    L, a = round(math.hypot(head[0] - tail[0], tail[1] - head[1])), math.degrees(math.atan2(head[0] - tail[0], tail[1] - head[1]))
    with b.rotated("x", a, (x0, *tail)):
        b.box((x0 + 2, tail[0] - 2, tail[1] - L), (x1 - 2, tail[0], tail[1]), fill("steel", -.3), up=Paint(ore))
        for x, k in ((x0, 60), (x1 - 2, 61)):
            b.box((x, tail[0] - 3, tail[1] - L), (x + 2, tail[0] + 3, tail[1]), worn(.1, k, .66), up=worn(.4, k, .66))
    b.box((x0, 4, 1), (x1, 17, 3), fill("steel", -.6), north=hazard(0, 0, 20, 13) + box(4, 1, 11, 11, "ink") + arrow(6, 3, False, d=.8), up=fill("steel", -.2))
    for x in (x0, x1 - 3):
        b.box((x, 0, 1), (x + 3, 4, 3), fill("char", .2))
    return m


# ==== electric-mining-drill ==== from bw-field/mining.py
# Electric mining drill: a blast-hole rig on a skid. Everything lies on one
# line, back to front: power pack at the south, mast and turning auger over an open
# hole, and a stub conveyor carrying the ore out over the north edge.

C_ELECTRIC = (48, 42)


def flight(pitch=14, k0=14):
    """A screw flight: polished edge, dark hollow, packed with dirt."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                k = (y + x * k0 / f.w) % pitch
                f.set(x, y, T("steel", 2 if k < 1.6 else .5 if k < 4 else -.7) if k < 6 else T("dirt", -1.6 if k < 11 else -.6))
    return Paint(fn)


def pit_electric(f):
    """Torn ground round a black hole."""
    c, d = f.w / 2, f.h / 2
    for y in range(f.h):
        for x in range(f.w):
            r = math.hypot(x + .5 - c, y + .5 - d)
            f.set(x, y, T("oil", -1) if r < 13 else T("dirt", -.6 + 2.4 * (noise(x, y, 4, 3) - .5) + (.5 if h01(x // 2, y // 2, 8) > .85 else 0)))


def drill_electric():
    m = Model("electric-mining-drill", (3, 3), "none", res=32, contact=0, pose={"work": .3})
    b = m.part("body")
    y_ = lambda d=.1: fill("yellow", d)                          # noqa: E731
    # skid: two runners, turned up at the noses, and a deck with a hole in it
    for x in (4, 78):
        skid(b, (x, 6), (x + 14, 90), 0, 8, "char", up=fill("char", .4), ew=pocket(20, 52, c="yellow"))
        for z, s in ((6, -1), (90, 1)):
            b.box((x, 1, min(z, z + s * 7)), (x + 14, 6, max(z, z + s * 7)), fill("char", .1), rot=("x", s * -28, (x, 1, z)))
    deck = fill("char", .2) + chequer()
    for lo, hi in (((18, 5, 62), (78, 11, 92)), ((18, 5, 6), (28, 11, 62)), ((68, 5, 6), (78, 11, 62))):
        b.box(lo, hi, fill("char", 0) + hazard(0, 0, 60, 3), up=deck)
    b.box((4, 8, 6), (18, 11, 92), fill("char", 0), up=deck), b.box((78, 8, 6), (92, 11, 92), fill("char", 0), up=deck)
    b.box((28, 0, 16), (68, 1, 62), None, up=Paint(pit_electric))
    cone(b, C_ELECTRIC, 19, 13, 1, 7, fill("dirt", .2), n=8)
    # corner jacks: the rig is levelled on these before it drills
    for x in (8, 88):
        for z in (15, 86):
            b.box((x - 5, 11, z - 5), (x + 5, 36, z + 5), fill("char", .4) + hazard(0, 0, 10, 6, 3) + bolts(y=9, pitch=4) + bolts(y=-3, pitch=4), up=fill("char", .5) + box(3, 3, 4, 4, "steel", .8))
    # mast: splayed legs below, so the cutting shows; laced box above
    for x, x1, z, z1 in ((24, 34, 20, 28), (72, 62, 20, 28), (24, 34, 64, 56), (72, 62, 64, 56)):
        bar(b, (x, 11, z), (x1, 50, z1), y_(.3) + bolts(x=2, pitch=8), 5)
    for x in (32, 60):
        for z in (26, 54):
            leg = y_(.1) + bolts(x=1, pitch=9, start=4, d=.9)
            b.box((x, 48, z), (x + 4, 128, z + 4), leg, south=leg + run(2, 12, 30), east=leg + run(2, 30, 30))
    b.box((30, 46, 24), (66, 50, 60), y_(.3) + bolts(y=1, pitch=5), up=opening(y_(.3), 5, 5, 26, 26), down=opening(y_(-1), 5, 5, 26, 26), solid=False)
    for x in (33, 62):
        b.box((x, 50, 30), (x + 1, 126, 54), lattice("yellow", -.2, 19), only=("east", "west"), solid=False)
    b.box((36, 50, 55), (60, 126, 56), lattice("yellow", -.2, 19), only=("north", "south"), solid=False)
    top = opening(y_(.4) + frame("yellow", .7, 1) + bolts(y=-3, pitch=6), 7, 12, 26, 20)
    b.box((28, 126, 22), (68, 133, 62), y_(.2) + hseam(2) + bolts(y=5, pitch=6) + text("D2", 16, 1), up=top, down=opening(y_(-1), 7, 8, 26, 20), solid=False)
    for x in (42, 54):
        hcyl(b, "z", (131, x), 4, 36, 48, lambda k: ("steel", .4 if k in (2, 9) else -1.2), (fill("steel", -.4), fill("steel", -.4)), n=8)
    lug(b, 34, 133, 58), lug(b, 62, 133, 58)
    b.box((41, 133, 23), (55, 134, 32), None, up=Paint(lambda f: [f.set(i, j, T("stencil", .6)) for j in range(9) for i in range(14) if abs(i - 6.5) < (j + 1 if j < 6 else 3)] and None), solid=False)
    lamp(b, (40, 122, 58), (56, 125, 61))
    for x in (30, 63):                                           # backstays to the power pack
        strut(b, "x", (x, x + 3), (40, 80), (112, 59), y_(.1) + bolts(x=1, pitch=10), 4)
    # power pack: a low canopy right across the back
    h = y_(.1) + hseam(4)
    s = h + recess(5, 8, 26, 17, "char", 0) + grille(5, 8, 26, 17) + door(35, 6, 15, 22, vent=6) + door(51, 6, 15, 22) + run(33, 5, 18) + text("9.6 T", 37, 23)
    b.box((14, 11, 68), (82, 40, 92), h, south=s, east=h + door(5, 6, 14, 22, vent=9), west=h + louvre(5, 7, 14, 15),
          up=y_(.2) + vseam(34) + frame("yellow", .4, 1) + bolts(y=2, pitch=6) + at(38, 2, 20, 20, fill("char", -1)) + at(4, 7, 9, 9, arrow(1, 1)) + bars(2, 17, 7, 3, 9))
    b.box((12, 11, 66), (84, 15, 94), fill("char", .2) + bolts(y=1, pitch=7))
    vcyl(b, (76, 74), 3, 40, 62, fill("rust", -.6) + smudge(12, 0, 40, 18, -2), fill("oil", -1), n=8)
    hcyl(b, "x", (46, 86), 6, 16, 40, lambda k: ("yellow", .1) if k not in (4, 19) else ("char", .3), (y_(.2), y_(.2)), n=8)      # hydraulic oil
    f = m.part("fan", anim=anim("spin", (62, 0, 80), (0, 1, 0), "work", scale=400))
    f.box((53, 41, 71), (71, 42, 89), None, up=fan("steel", -.6), solid=False)
    # ore: up the conveyor, over the edge, down the chute
    stub_conveyor(b, 34, 62, (16, 30), (31, 10), "yellow")
    ch = y_(.2) + hseam(2)
    b.box((32, 15, 1), (35, 34, 11), ch), b.box((61, 15, 1), (64, 34, 11), ch)
    b.box((35, 14, 1), (61, 27, 3), fill("steel", -.6), north=hazard(0, 0, 26, 13) + box(8, 1, 11, 11, "ink") + arrow(10, 3, False, d=.8), south=fill("steel", -.8))
    for x in (32, 61):
        b.box((x, 1, 4), (x + 3, 15, 9), fill("char", .2))
    # hoses, pack to top drive
    pipe(b, [(70, 34, 66), (70, 74, 66), (64, 74, 66), (64, 74, 58)], 3, "rubber", .9)
    head = m.part("head", anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=-22, rate=1, wave="tri"))
    head.box((36, 88, 30), (60, 104, 54), fill("char", .5) + hseam(5) + bolts(y=2, pitch=5), up=fill("char", .4) + bolts(y=2, pitch=5), south=fill("char", .5) + hazard(0, 12, 24, 4))
    vcyl(head, (48, 42), 6, 104, 112, fill("steel", -.4), fill("steel", .2), n=8)
    a = m.part("auger", parent="head", anim=anim("spin", (C_ELECTRIC[0], 0, C_ELECTRIC[1]), (0, 1, 0), "work", scale=720))
    vcyl(a, C_ELECTRIC, 13, 15, 32, flight(9, 9) + shade(0, 0, 200, 2, .8), fill("steel", -.6) + smudge(13, 13, 12, 12, -.8, "dirt"), n=8, down=("steel", -1))
    vcyl(a, C_ELECTRIC, 7, 32, 88, flight(), None, n=8)
    for k in (0, 45, 90, 135):                                   # cutting teeth stand past the drum
        a.box((C_ELECTRIC[0] - 16, 15, C_ELECTRIC[1] - 1), (C_ELECTRIC[0] + 16, 19, C_ELECTRIC[1] + 1), fill("steel", 1.2), solid=False, rot=("y", k, (C_ELECTRIC[0], 15, C_ELECTRIC[1])))
    return m


def grille(x, y, w, h):
    def fn(f):
        for j in range(h):
            for i in range(w):
                add(f, x + i, y + j, 1.7 if i % 4 == 0 else (-.6 if j % 2 else -.1))
    return Paint(fn)


# ==== big-mining-drill ==== from bw-field/bigdrill.py
# Big mining drill: a blind-shaft borer. Four jacked towers and a ring of
# girders, brought in as sections, hold a cutterhead six blocks across face down on
# the ore. Eight motors turn it, a ram thrusts it, a conveyor lifts the muck north.

C_BIG = (80, 82)


def cutter(f):
    """The head from above: six box spokes, muck slots between, roller cutters in pairs."""
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            dx, dy = x + .5 - c, y + .5 - c
            r, a = math.hypot(dx, dy), math.atan2(dy, dx) % (math.pi / 3) - math.pi / 6
            off, along = r * math.sin(a), int(r * math.cos(a))
            if abs(off) < 7 and r <= c - 4:                       # a box spoke with disc cutters let into it
                t = T("steel", -.5 + (1.1 if abs(off) > 6 else 0))
                k = along % 10
                if k < 6 and abs(off) < 5 and along > 20:
                    t = T("oil", 0) if k in (0, 5) or abs(off) > 4 else T("steel", 2.2 if k in (2, 3) else .8)
            elif r > c - 4:
                t = T("yellow", .3)
            elif abs(off) < 9:
                t = T("oil", -1)
            else:
                t = T("dirt", -1.2 + 2.2 * (noise(x, y, 4, 3) - .5)) if (r + 40 * a) % 13 > 3 else T("char", .2)
            f.set(x, y, t)


def ground(f):
    c = (f.w / 2, C_BIG[1] - 28)
    for y in range(f.h):
        for x in range(f.w):
            r = math.hypot(x - c[0], y - c[1])
            f.set(x, y, T("oil", -.5) if r < 49 else T("dirt", -.4 + 2.4 * (noise(x, y, 5, 3) - .5)))


def drill_big():
    m = Model("big-mining-drill", (5, 5), "none", res=32, contact=0, pose={"work": .3})
    b = m.part("body")
    y_ = lambda d=.1: fill("yellow", d)                          # noqa: E731
    b.box((26, 0, 28), (134, 1, 136), None, up=Paint(ground))
    # base ring: four box girders between the towers, bolted at the corners
    g = y_(-.1) + hseam(3) + bolts(y=1, pitch=6)
    top = fill("char", .4) + chequer() + frame("yellow", .4, 2)
    for lo, hi in (((4, 6, 30), (22, 20, 130)), ((138, 6, 30), (156, 20, 130))):
        b.box(lo, hi, g, east=g + pocket(24, 66, y=5, w=14, h=5) + text("BD-1", 44, 5), west=g + pocket(24, 66, y=5, w=14, h=5) + text("BD-1", 44, 5), up=top, down=fill("char", -1))
    b.box((30, 6, 134), (130, 20, 156), g, up=top, down=fill("char", -1)), b.box((30, 6, 6), (130, 14, 20), g, up=top, north=g + hazard(0, 3, 100, 4), down=fill("char", -1))
    # corner towers on jacks, short, each the foot of a raking leg
    tw = y_(.1) + hseam(4) + bolts(y=6, pitch=5) + bolts(x=2, pitch=7)
    for i, (x, z) in enumerate(((4, 4), (130, 4), (4, 130), (130, 130))):
        b.box((x - 2, 0, z - 2), (x + 28, 4, z + 28), fill("char", .1) + bolts(y=1, pitch=7), up=fill("char", .5) + bolts(y=1, pitch=8) + bolts(y=-3, pitch=8))
        vcyl(b, (x + 13, z + 13), 10, 4, 14, fill("steel", 1) + slots((.4, -1.2)), n=8)
        o = tw + run(4, 8, 18) + (bars(3, 6, 14, 4, 12) if i > 1 else text("T%d" % (i + 1), 9, 17))
        b.box((x, 14, z), (x + 26, 48, z + 26), tw, south=o, north=o, east=tw + door(6, 9, 14, 18, vent=9), west=tw + run(7, 10, 20) + louvre(6, 12, 14, 12), up=fill("char", .4) + bolts(y=2, pitch=7) + bolts(y=-3, pitch=7))
        b.box((x - 1, 44, z - 1), (x + 27, 47, z + 27), fill("char", .6) + bolts(y=1, pitch=6, d=1.5))
    # four box legs lean in to the thrust head
    leg = y_(.2) + bolts(x=2, pitch=7) + bolts(x=-3, pitch=7) + hseam(26, 28, 56, 58) + shade(5, 6, 6, 60, -.7)
    fl = y_(.1) + bolts(x=2, pitch=7) + hseam(26, 28, 56, 58)
    for sx in (-1, 1):
        for sz in (-1, 1):
            p, q = (80 + sx * 62, 46, 80 + sz * 62), (C_BIG[0] + sx * 15, 106, C_BIG[1] + sz * 15)
            boom(b, p, q, 16, 14, leg, fl)
            lug(b, 80 + sx * 62, 48, 80 + sz * (70 if sz > 0 else 71), "x", "char", 1.4, 8)
            bar(b, (80 + sx * 66, 48, 80 + sz * 48), (C_BIG[0] + sx * 20, 92, C_BIG[1] + sz * 14), fill("steel", .6), 2)
    # the thrust head they carry: block, cylinder, walkway round it
    vcyl(b, C_BIG, 27, 96, 114, y_(.2) + hseam(3, 14) + bolts(y=2, pitch=6) + bolts(y=16, pitch=6) + bars(3, 78, 5, 3, 8) + run(40, 5, 10), fill("char", .4) + chequer() + frame("yellow", .5, 1), n=8, down=("yellow", -1.4))
    vcyl(b, C_BIG, 17, 114, 138, y_(.2) + hseam(4, 19) + bolts(y=2, pitch=5) + bars(3, 48, 8, 3, 8), fill("char", .4) + frame("yellow", .4, 2) + at(8, 10, 9, 9, arrow(1, 1)))
    vcyl(b, C_BIG, 11, 138, 146, fill("char", .6) + bolts(y=2, pitch=4), fill("char", .5) + bolts(y=6, pitch=5), n=8)
    for x in (68, 90):
        pipe(b, [(x, 124, 99), (x, 124, 113), (x, 70, 113), (x, 70, 132)], 3, "steel", -.2)
    # the head: gearcase, eight motors, guide rams; all of it rides down on the thrust
    h = m.part("head", anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=-6, rate=1, wave="tri"))
    vcyl(h, C_BIG, 12, 48, 104, fill("steel", 1.7) + shade(0, 0, 100, 60, 0), n=16)
    vcyl(h, C_BIG, 31, 24, 34, fill("char", .5) + hseam(3) + bolts(y=9, pitch=5), fill("char", .4) + bolts(y=4, pitch=6))
    vcyl(h, C_BIG, 15, 34, 50, y_(.1) + hseam(4) + bolts(y=1, pitch=4), y_(.3) + bolts(y=3, pitch=5))
    for k in range(8):
        a = math.tau * (k + .5) / 8
        x, z = round(C_BIG[0] + 24 * math.sin(a)), round(C_BIG[1] + 24 * math.cos(a))
        vcyl(h, (x, z), 5, 34, 54, y_(.2) + slots((.5, -1.2)) + box(0, 0, 60, 4, "char", .3), fill("char", .7) + bolts(y=2, pitch=3), n=8, rim=False)
    s = m.part("cutter", parent="head", anim=anim("spin", (C_BIG[0], 0, C_BIG[1]), (0, 1, 0), "work", scale=120))
    rim = fill("steel", -.6) + slots((.8,) + (0,) * 6 + (-2.4, -2.4, -2.4), "v") + box(0, 0, 400, 3, "yellow", .3)
    vcyl(s, C_BIG, 48, 10, 24, rim, Paint(cutter), down=("steel", -1.5))
    for k in range(6):                                           # bucket lips stand past the rim
        s.box((C_BIG[0] - 5, 8, C_BIG[1] + 46), (C_BIG[0] + 5, 20, C_BIG[1] + 51), fill("steel", .8) + hseam(3), up=fill("steel", 1.4), rot=("y", k * 60 + 30, (C_BIG[0], 8, C_BIG[1])))
    # ore: twin-cheeked conveyor out of the gearcase, over the north girder, down a chute
    stub_conveyor(b, 62, 98, (38, 52), (54, 10), "yellow")
    c = y_(.2) + hseam(3) + bolts(y=1, pitch=4)
    b.box((59, 16, 1), (63, 56, 15), c), b.box((97, 16, 1), (101, 56, 15), c)
    b.box((63, 16, 1), (97, 44, 4), fill("steel", -.6), north=hazard(0, 0, 34, 28, 6) + box(8, 5, 18, 17, "ink") + Paint(lambda f: [f.set(9 + i, 5 + j, T("stencil", .4)) for j in range(16) for i in range(16) if (abs(i - 7.5) < 3 and j < 8) or (j >= 8 and abs(i - 7.5) < 16 - j)] and None), south=fill("steel", -.8))
    for x in (62, 94):
        b.box((x, 14, 22), (x + 4, 44, 26), fill("char", .3))
    # power house at the back, a control cab on its shoulder
    p = y_(.1) + hseam(5)
    b.box((34, 20, 128), (98, 66, 158), p, south=p + vseam(32) + recess(4, 10, 24, 28, "char", 0) + grille(4, 10, 24, 28) + door(36, 9, 14, 32, vent=9) + door(51, 9, 12, 32) + run(33, 8, 26),
          west=p + louvre(5, 10, 20, 24), up=y_(.2) + vseam(32) + frame("yellow", .5, 1) + at(3, 4, 24, 24, fill("char", -1)) + at(36, 4, 24, 24, fill("char", -1)))
    b.box((32, 20, 126), (100, 25, 159), fill("char", .3) + bolts(y=2, pitch=7))
    for i, x in enumerate((37, 70)):
        f = m.part("fan%d" % i, anim=anim("spin", (x + 12, 0, 144), (0, 1, 0), "work", scale=400))
        f.box((x, 67, 132), (x + 24, 68, 156), None, up=fan("steel", -.4, 6), solid=False)
    k = fill("graphite", 1.4)
    b.box((102, 20, 132), (126, 56, 159), k, south=k + glazed(2, 4, 20, 16) + text("BD-1", 4, 25), east=k + glazed(2, 4, 22, 16), west=k, up=k + frame("graphite", 2, 2))
    lamp(b, (105, 56, 155), (123, 58, 158), "cold", 6)
    for x, z in ((26, 60), (134, 60), (26, 104), (134, 104)):     # floodlights on the girders, looking in
        b.box((x - 2, 20, z - 2), (x + 2, 34, z + 2), fill("char", .3))
        lamp(b, (x + (2 if x < 80 else -4), 28, z - 4), (x + (4 if x < 80 else -2), 34, z + 4))
    for x0, x1 in ((4, 5), (155, 156)):
        handrail(b, (x0, 20, 32), (x1, 37, 128))
    return m


def glazed(x, y, w, h):
    """Cab glass, lit from inside."""
    def fn(f):
        f.rect(x - 1, y - 1, w + 2, h + 2, T("rubber", 0))
        for j in range(h):
            for i in range(w):
                r = (i + j) % 24
                f.set(x + i, y + j, ("cold", 4 if j < 3 else 2 if j < h * .6 else 1, 1) if not 5 <= r < 9 else ("cold", 3, 1))
        f.rect(x + 4, y + h - 5, 6, 5, T("graphite", -1)), f.rect(x + w // 2, y, 1, h, T("rubber", 1))
    return Paint(fn)


# ==== pumpjack ==== from fp-pumpjack/pumpjack.py
# Pumpjack: a beam pumping unit on one skid, pulled up to a wellhead that
# stands on bare ground in front of it. One line, front to back: well, horsehead,
# A-frame, cranks and gearbox, motor. Crude leaves by the flowline, north at x 80.
#
# The linkage is true to within a pixel: the beam swings TH either way, the rod
# moves R * TH and the pitmans T * sin TH, all on the same stroke.

PY, PZ = 92, 45             # saddle bearing
R, TZ, TH = 32, 29, 16      # horsehead radius, tail arm, swing
SY, SZ, WR = 35, 74, 22     # crank shaft, counterweight radius
WELL = (48, 13)
ARC = (-27, -8, 11, 30)     # the horsehead's face plates
RATE_PUMPJACK = .25                  # strokes a second


def y_(d=.1):
    return fill("yellow", d)


def ground_pumpjack(f):
    """Oily, trodden earth round the well."""
    for y in range(f.h):
        for x in range(f.w):
            r = math.hypot((x + .5 - f.w / 2) / 1.25, y + .5 - 12)
            if r > 15 + 5 * noise(x, y, 5, 6):
                f.set(x, y, None)
            else:
                f.set(x, y, T("oil", .4) if r < 9 + 4 * noise(x, y, 4, 2) else T("dirt", -1 + 2.4 * (noise(x, y, 4, 3) - .5)))


def cut(paint, keep):
    def fn(f):
        paint(f)
        for j in range(f.h):
            for i in range(f.w):
                if not keep(i + .5, j + .5):
                    f.set(i, j, None)
    return Paint(fn)


def within(y, z, r, angles):
    """Inside the flats drawn at these angles (0 is level, positive up)."""
    return max(z * math.cos(math.radians(a)) + y * math.sin(math.radians(a)) for a in angles) <= r + .6


def flip(fn_, w):
    return lambda i, j: fn_(w - i, j)


def pumpjack():
    m = Model("pumpjack", (3, 3), "none", res=32, contact=0, pose={"work": .45})
    b = m.part("body")
    # ---- one skid: two runners with turned-up noses, a deck, four jacks
    for x in (10, 72):
        skid(b, (x, 24), (x + 14, 90), 0, 8, "char", up=fill("char", .4), ew=pocket(14, 42, c="yellow"))
        for z, s in ((24, -1), (90, 1)):
            b.box((x, 1, min(z, z + s * 6)), (x + 14, 6, max(z, z + s * 6)), fill("char", .1), rot=("x", s * -28, (x, 1, z)))
    b.box((10, 6, 24), (86, 11, 92), fill("char", 0) + hazard(0, 0, 76, 3), up=fill("char", .2) + chequer(), down=fill("char", -1.5))
    for x in (8, 88):
        for z in (31, 87):
            b.box((x - 5, 0, z - 5), (x + 5, 2, z + 5), fill("char", .2), up=fill("char", .5))
            b.box((x - 4, 2, z - 4), (x + 4, 28, z + 4), fill("char", .4) + hazard(0, 0, 8, 6, 3) + bolts(y=9, pitch=4), up=fill("char", .5) + box(2, 2, 4, 4, "steel", .8))
    # ---- samson post: four box legs to one saddle, stayed on each side
    leg = y_(.2) + bolts(x=2, pitch=9)
    for sx in (-1, 1):
        for z, z1 in ((28, 41), (48, 47)):
            b.box((48 + sx * 27 - 5, 11, z - 5), (48 + sx * 27 + 5, 13, z + 5), fill("char", .5) + bolts(y=0, pitch=3))
            boom(b, (48 + sx * 27, 12, z), (48 + sx * 8, 82, z1), 6, 6, leg, leg + run(3, 30, 18))
        a = lambda t, z, z1: (48 + sx * (27 - 19 * t), 12 + 70 * t, z + (z1 - z) * t)      # noqa: E731
        for t, u in ((.33, .33), (.66, .66), (.03, .33), (.33, .66)):
            bar(b, a(t, 28, 41), a(u, 48, 47), y_(-.1), 3)
    for lo, hi in (((29, 34, 32), (67, 38, 35)), ((35, 56, 36), (61, 60, 39)), ((29, 34, 46), (67, 38, 49))):
        b.box(lo, hi, y_(.1) + bolts(y=1, pitch=6))
    ladder_at(b, (44, 11, 55), (52, 80, 56))
    b.box((35, 80, 36), (61, 85, 54), y_(.2) + bolts(y=1, pitch=5), up=fill("char", .4) + bolts(y=2, pitch=5) + bolts(y=-3, pitch=5), down=y_(-1))
    for x in (35, 56):
        b.box((x, 85, PZ - 6), (x + 5, PY + 1, PZ + 6), fill("char", .6) + bolts(y=1, pitch=8), up=fill("char", .6))
        b.box((x, PY + 1, PZ - 4), (x + 5, PY + 6, PZ + 4), fill("char", .8), up=fill("steel", 0))
    lamp(b, (42, 77, 54), (54, 80, 57))
    # ---- gearbox, belt guard, motor
    g = fill("char", .5) + hseam(13) + bolts(y=11, pitch=4) + bolts(y=16, pitch=4)
    b.box((38, 11, 60), (58, 15, 93), fill("char", .1) + bolts(y=1, pitch=5), up=fill("char", .3))
    b.box((41, 15, 61), (53, 46, 80), g, up=fill("char", .8) + frame("char", 1.2, 1) + plate(3, 6))
    b.box((44, 46, 67), (50, 49, 73), fill("steel", -.4))
    b.box((53, 15, 64), (57, 42, 93), fill("char", .3), east=fill("char", .3) + frame("char", .9, 1) + louvre(6, 5, 16, 15))
    hcyl(b, "x", (21, 87), 6, 35, 53, lambda k: ("yellow", .2) if k in (0, 1, 16, 17) else ("char", .9 if k % 2 else -.6), (fill("char", .3) + bolts(y=6, pitch=4), None))
    # ---- starter cabinet, on the side away from the outlet
    c = y_(.1) + hseam(3)
    b.box((10, 11, 61), (22, 43, 80), c, west=c + door(2, 6, 15, 24, vent=9) + text("PJ1", 4, 23), north=c + light(3, 7, 6, 4, "cold", 4), up=y_(.3) + frame("yellow", .6, 1))
    lamp(b, (14, 43, 74), (18, 47, 78), "amber", 0)
    for x in (24, 73):                                           # crank guards
        handrail(b, (x, 11, 58), (x + 1, 27, 92))
    lug(b, 16, 11, 40, "z"), lug(b, 80, 11, 40, "z")
    # ---- the well: casing head, tee, stuffing box
    b.box((14, 0, 0), (82, 1, 26), None, up=Paint(ground_pumpjack))
    st = fill("steel", -.5)
    vcyl(b, WELL, 7, 1, 5, st + bolts(y=1, pitch=3), fill("steel", -.1) + bolts(y=2, pitch=3), n=8)
    vcyl(b, WELL, 5, 5, 26, st + hseam(8), None, n=8)
    vcyl(b, WELL, 7, 19, 22, fill("steel", 0) + bolts(y=1, pitch=3), fill("steel", .2) + bolts(y=2, pitch=3), n=8, down=("steel", -1.5))
    vcyl(b, WELL, 4, 26, 34, fill("copper", 0) + hseam(3), fill("copper", .5), n=8)
    # ---- flowline: east to the corner, north to the edge, in the plant's own pipe
    alu = lambda k: ("alu", -.4 if k % 8 else -1.8)                                      # noqa: E731
    hcyl(b, "x", (12, 13), 6, 53, 74, alu)
    hcyl(b, "z", (12, 80), 6, 0, 7, lambda k: ("yellow", .4) if 2 <= k < 6 else ("alu", -.4))
    vcyl(b, (80, 13), 7, 4, 20, st + bolts(y=1, pitch=3) + bolts(y=12, pitch=3), fill("char", .3) + Paint(lambda f: [f.set(i, j, T("stencil", .6)) for j in range(2, 12) for i in range(14) if (abs(i - 6.5) < j - 1 if j < 7 else abs(i - 6.5) < 2)] and None), n=8)
    b.box((75, 0, 8), (85, 4, 18), fill("char", -.1))
    fl = st + bolts(y=1, pitch=6, start=2) + bolts(y=-3, pitch=6, start=2)
    b.box((72, 4, 0), (88, 20, 2), st, north=fl + box(4, 4, 8, 8, "oil"), south=fl).facet = "lrtb"
    b.box((61, 4, 5), (63, 20, 21), st, east=fl, west=fl).facet = "lrtb"
    b.box((61, 18, 12), (63, 25, 14), fill("steel", .4))
    b.box((56, 25, 7), (68, 26, 19), None, up=wheel("valve", 2, 2, 4, .4), down=wheel("valve", 2, 2, 4, -.4), solid=False)

    # ---- walking beam and horsehead
    w = m.part("beam", anim=anim("swing", (48, PY, PZ), (1, 0, 0), "work", scale=2 * TH, offset=-TH, rate=RATE_PUMPJACK, wave="tri"))
    web = y_(-.2) + ribs(13, 2, .7) + bolts(x=4, pitch=3)
    b0, b1 = PY + 2, PY + 14
    w.box((45, b0 + 2, 26), (51, b1 - 2, 86), web, east=web + text("PJ1", 25, 2), west=web + text("PJ1", 25, 2))
    w.box((42, b1 - 2, 26), (54, b1, 87), y_(.4) + bolts(y=0, pitch=5), up=y_(.4) + bolts(x=2, pitch=6) + bolts(x=-3, pitch=6) + hseam(18, 40) + hazard(0, 53, 12, 8), down=y_(-.8))
    w.box((42, b0, 26), (54, b0 + 2, 87), y_(.3), up=y_(0), down=y_(-.6))
    w.box((43, PY - 5, PZ - 7), (53, b0, PZ + 7), fill("char", .5) + bolts(y=1, pitch=4))
    hcyl(w, "x", (PY, PZ), 4, 34, 62, lambda k: ("steel", .3), (fill("steel", .6), fill("steel", .6)))
    lug(w, 48, b1, PZ - 1, "z")
    w.box((33, PY - 4, PZ + TZ - 4), (63, PY + 3, PZ + TZ + 4), fill("char", .6) + bolts(y=2, pitch=5), up=fill("char", .7))
    H0, H1, ZB = PY - 20, PY + 22, 37                            # the head's drawing: z from 13 to ZB

    def head(i, j):                                              # i from the front, j from the top
        z, y = PZ - R + i, H1 - j - PY
        back = 24 + (22 - y) * 1.6 if y > 14 else ZB if y > 2 else 23 + (y + 20) * .64
        return within(y, PZ - z, R, ARC) and y < 21 and z < back + 1
    cheek = y_(.2) + shade(6, 8, 15, 25, -.7) + shade(6, 8, 15, 1, -.8) + bolts(x=3, pitch=5, start=9) + hseam(20)
    n = ZB - (PZ - R)
    w.box((39, H0, PZ - R), (57, H1, ZB), None, west=cut(cheek, head), east=cut(cheek, flip(head, n)), solid=False).facet = "lrtb"
    track = y_(.4) + shade(4, 0, 3, 99, -2) + shade(11, 0, 3, 99, -2)
    for k, a in enumerate(ARC):                                  # the arc the bridle rolls on
        p = track + (hazard(0, 6, 18, 6, 3) if k == 0 else shade(0, 0, 18, 1, -1))
        q = w.box((39, PY - 6, PZ - R), (57, PY + 6, PZ - R + 1), None, north=p, solid=False, rot=("x", a, (48, PY, PZ)))
        q.facet = "lrtb"
    w.box((39, PY - 20, 19), (57, PY - 19, 24), None, down=y_(0), solid=False)
    strut(w, "x", (39, 57), (PY - 19, 24), (PY + 2, 37), y_(0), 1)
    w.box((39, PY + 20, 20), (57, PY + 21, 26), None, up=y_(.5) + hazard(0, 0, 18, 6, 3), south=y_(.3), solid=False)
    strut(w, "x", (39, 57), (PY + 14, 37), (PY + 21, 26), y_(.4), 1)
    # ---- bridle, carrier bar, polished rod
    s = R * math.radians(TH)
    rod = m.part("rod", anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=round(2 * s, 2), offset=round(-s, 2), rate=RATE_PUMPJACK, wave="tri"))
    for x in (43, 51):
        rod.box((x, 47, 11), (x + 2, PY, 12), fill("steel", .8), only=("north", "south", "east", "west"))
    rod.box((40, 44, 10), (56, 47, 16), fill("char", .8), north=hazard(0, 0, 16, 3, 3))
    rod.box((47, 24, 12), (49, 53, 14), fill("steel", 2.4))
    rod.box((45, 47, 12), (51, 50, 15), fill("steel", .2))
    # ---- cranks and counterweights; pitmans inside them
    cr = m.part("crank", anim=anim("spin", (48, SY, SZ), (1, 0, 0), "work", scale=360 * RATE_PUMPJACK))
    hcyl(cr, "x", (SY, SZ), 4, 26, 70, lambda k: ("steel", .2), (fill("steel", .8), fill("steel", .8)))

    def lump(i, j):
        z, y = i - WR, WR - j
        return within(z, y, WR, (-36, 0, 36)) and y > 1 and abs(z) < 19 and y > abs(z) * .75 - 5
    face = y_(.3) + vseam(22) + bolts(y=5, pitch=7, start=9) + bolts(y=18, pitch=6, start=11) + shade(0, 0, 46, 3, .6) + text("2T", 13, 10) + text("2T", 27, 10)
    for x in (27, 62):
        cr.box((x, SY, SZ - WR), (x + 7, SY + WR, SZ + WR), None, west=cut(face, lump), east=cut(face, lump), solid=False).facet = "lrtb"
        for k in (-36, 0, 36):
            cr.box((x, SY + WR - 1, SZ - 8), (x + 7, SY + WR, SZ + 8), None, up=y_(.3) + hazard(0, 0, 7, 16, 4), solid=False, rot=("x", k, (x, SY, SZ))).facet = "lrtb"
        for k in (-1, 1):
            strut(cr, "x", (x, x + 7), (SY + 1, SZ + k * 7), (SY + 13, SZ + k * 18), y_(-.3), 1)
        cr.box((x + 1, SY - 8, SZ - 5), (x + 6, SY + 2, SZ + 5), fill("char", .7) + bolts(y=6, pitch=5))
    p = m.part("pitman", anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=-16, offset=8, rate=RATE_PUMPJACK, wave="tri"))
    for x in (35, 58):
        p.box((x, SY + 5, SZ - 2), (x + 3, PY - 3, SZ + 2), y_(.2))
        p.box((x, SY - 5, SZ - 6), (x + 3, SY + 5, SZ + 6), fill("char", .6) + bolts(y=2, pitch=7))
    return m


MODELS = {
    "burner-mining-drill": drill,
    "electric-mining-drill": drill_electric,
    "big-mining-drill": drill_big,
    "pumpjack": pumpjack,
}
