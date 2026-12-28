"""Burner mining drill: a steam cable-tool rig, the churn drill of 1900. A rope over a three-legged
derrick lifts a heavy string of tools and drops it; a donkey boiler, fired from a coal hopper, works
the winch. As on its descendants the power is at the back, the hole in the open, and the ore climbs
out over the north edge: over the western of the two tiles, where the game's data drops it."""
import math
from kit import Model, anim
from kit.paint import Face, Paint, at
import painters
from painters import (NOTHING, T, add, arrow, bars, bolts, box, fill, frame, h01, hazard, hseam, light, noise, planks, pocket, run, shade, slots, smudge, text, timber,
                      vseam, wheel)
from shapes import _fill, bar, boom, cone, hcyl, lug, round_cap

painters.ERA["burner-mining-drill"] = painters.EARLY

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


def models():
    return [drill()]
