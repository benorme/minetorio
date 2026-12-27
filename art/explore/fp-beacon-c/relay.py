"""Beacon: a transportable microwave relay. A containerised equipment house with
corner castings carries one stout column and two tiers of deep shrouded drums:
the big four look north, east, south and west, the upper four look out between
them, so it speaks to everything around it and has no front. The platform between
the tiers is where a rigger stands to line the drums up."""
import math
from kit import Model, anim
from kit.paint import Paint
from painters import (T, add, bolts, box, brushed, castings, fan, fill, frame, grate, h01, hseam, light, louvre, pocket, rail, shade, slots, text, vseam)
from shapes import cone, lamp, lug, round_cap, sheet, skid, vcyl

C = (48, 48)
SIDES = ("south", "east", "north", "west")


def lit(n, d=0):
    """Tones to add so that a plate turned about a level axis is lit by its true
    tilt, not its nearest side: whole plates in one tone, and no speckle."""
    a = [abs(v) for v in n]
    side, end = .8 if a[2] >= a[0] - 1e-6 else .6, 1 if n[1] > 0 else .5
    got = end if a[1] >= max(a[0], a[2]) - 1e-6 else side
    return d + math.log((side * (1 - n[1] ** 2) + end * n[1] ** 2) / got) / math.log(1.24)


def drum(b, y, turn, r, back, depth, n=16):
    """A shrouded dish: a deep drum, a shallow moulded radome over its
    mouth, a dark back plate. `turn` is the way it looks: 0 south, 90 east."""
    a = math.radians(turn)
    out, side = (math.sin(a), 0, math.cos(a)), (math.cos(a), 0, -math.sin(a))
    at = lambda d, s=0, h=0: [48 + out[0] * d + side[0] * s, y + h, 48 + out[2] * d + side[2] * s]     # noqa: E731
    k = math.tan(math.pi / n)
    w = math.ceil(2 * r * k + .4)

    def shroud(f, d):                               # v runs from the mouth (top) to the back
        fill("white", d)(f)
        for x in range(f.w):
            for j, v in ((0, 1.1), (1, .5), (2, -1.8), (f.h // 2 + 2, -1.1), (f.h // 2 + 3, .4), (f.h - 2, -1.2), (f.h - 1, -.6)):
                add(f, x, j, v)
        for j in range(3):
            for x in range(f.w):
                f.set(x, j, T("stainless", d + (.9, .1, -1.6)[j]))
        for x in range(f.w):
            if abs(x + .5 - f.w / 2) > r * k + .55:
                for j in range(f.h):
                    f.set(x, j, None)
    for i in range(n):
        q = math.tau * i / n
        e = [math.sin(q) * side[j] + (math.cos(q) if j == 1 else 0) for j in range(3)]
        t = [math.cos(q) * side[j] - (math.sin(q) if j == 1 else 0) for j in range(3)]
        t = [-v for v in t]                         # t x out = e
        m = at(back + depth / 2)
        sheet(b, [m[j] + e[j] * (r - .5) for j in range(3)], t, out, w, depth, Paint(lambda f, d=round(lit(e, -.1)): shroud(f, d)), raw=True)

    def face(f):
        c = f.w / 2
        for j in range(f.h):
            for x in range(f.w):
                q = math.hypot(x + .5 - c, j + .5 - c)
                f.set(x, j, T("stainless", -.2) if q > r - 1.7 else T("graphite", 1.5) if q > r * .8 else T("white", 0))
    # radome: eight flat gores, leaning in to a small boss
    r0, r1, up = r - 2, 3, 4
    L, kk = math.hypot(up, r0 - r1), math.tan(math.pi / 8)
    gw, gh = math.ceil(2 * r0 * kk + .4), round(L + .4)

    def gore(f, d):
        for j in range(f.h):
            half = (r1 + (j + .5) * (r0 - r1) / f.h) * kk + .45
            for x in range(f.w):
                f.set(x, j, None if abs(x + .5 - f.w / 2) > half else T("white", d if j < f.h - 1 else d - 1))
    for i in range(8):
        q = math.tau * i / 8
        e = [math.sin(q) * side[j] + (math.cos(q) if j == 1 else 0) for j in range(3)]
        t = [(math.sin(q) if j == 1 else 0) - math.cos(q) * side[j] for j in range(3)]
        u = [(out[j] * up - e[j] * (r0 - r1)) / L for j in range(3)]
        m = at(back + depth + up / 2 - 1)
        sheet(b, [m[j] + e[j] * (r0 + r1) / 2 for j in range(3)], t, u, gw, gh, Paint(lambda f, d=1 + round(.1 + .9 * e[1]): gore(f, d)), raw=True)
    sheet(b, at(back + depth + up - 1.6), side, (0, 1, 0), 8, 8, round_cap(fill("stainless", -.4), 3.6, 8))
    sheet(b, at(back + depth - .8), side, (0, 1, 0), 2 * r, 2 * r, round_cap(Paint(face), r + .1, n))
    rear = [-v for v in side]
    sheet(b, at(back + .8), rear, (0, 1, 0), 2 * r, 2 * r, round_cap(fill("radome", -1.2) + Paint(lambda f: [add(f, i, j, -1.3) for j in range(f.h) for i in range(f.w) if 0 <= math.hypot(i + .5 - f.w / 2, j + .5 - f.h / 2) - r * .62 < 1.1] and None), r + .1, n))
    g = int(r * .6)                                 # unseen solid, well behind the membrane, so it shades what is near it
    p, q = at(back + 1), at(back + depth - 6)
    if turn % 90 == 0:
        ax = 0 if turn % 180 else 2
        lo, hi = [min(v, u) - g for v, u in zip(p, q)], [max(v, u) + g for v, u in zip(p, q)]
        lo[ax], hi[ax] = min(p[ax], q[ax]), max(p[ax], q[ax])
        b.box([round(v) for v in lo], [round(v) for v in hi], None)
    else:
        g = 5
        p = at(back + depth / 2 - 2)
        b.box([round(v) - g for v in p], [round(v) + g for v in p], None)


def module(k):
    """A module drawer: four cards on edge behind a bright frame."""
    def fn(f, X=0):
        x0, y0, w, h = k, 9, 17, 17
        f.rect(x0, y0, w, h, T("stainless", -.2)), f.rect(x0, y0, w, 1, T("stainless", 1.2))
        f.rect(x0 + 1, y0 + 1, w - 2, h - 2, T("ink", 0))
        for c in range(4):
            x = x0 + 2 + c * 4 - (c > 2)
            f.rect(x, y0 + 2, 2, h - 4, T("graphite", 2.2)), f.rect(x, y0 + 3, 2, 4, ("cold", 5, 1)), f.set(x, y0 + h - 5, ("go", 0, 1))
    return Paint(fn)


def beacon():
    m = Model("beacon", (3, 3), "none", res=32, contact=0, pose={"work": .4})
    b = m.part("body")
    # skid and equipment container
    pk = pocket(20, -31, y=2, h=4, c="radome")
    skid(b, (3, 3), (93, 93), 0, 8, "graphite", up=fill("graphite", .5), ns=pk, ew=pk, d=.6)
    pale = fill("radome", 1)

    def wall(f):
        """Corrugated sheet between posts, two module drawers, a sealed door between them."""
        pale(f)
        for x in range(8, f.w - 8):
            for y in range(4, f.h - 3):
                add(f, x, y, (0, 0, -.8, -1.2)[x % 4])
        f.rect(29, 4, 26, f.h - 7, T("radome", 1))
        for x, v in ((28, -1.4), (29, .6), (54, -1.3)):
            for y in range(4, f.h - 3):
                add(f, x, y, v)
        for y in range(5, f.h - 5):
            add(f, 41, y, -1.2)
        for x in (38, 45):                          # locking bars
            f.rect(x, 5, 1, f.h - 10, T("stainless", 1)), f.rect(x, 17, 1, 2, T("graphite", 0))
        text("B4", 30, 8, "graphite", 2)(f), text("9T", 47, 8, "graphite", 2)(f)
        module(9)(f), module(f.w - 26)(f)
        for y, v in ((0, 1), (1, .3), (3, -1.5), (f.h - 3, .5), (f.h - 1, -1)):
            for x in range(f.w):
                add(f, x, y, v)
        castings("graphite", 1.6, 6)(f)
    b.box((6, 8, 6), (90, 37, 90), pale, side=Paint(wall) + light(None, 1, 52, 2, "cold", 6),
          up=fill("graphite", .7) + frame("radome", .4, 3))
    # chillers on the four roof corners: these are what turns
    for i, (x, z) in enumerate(((8, 8), (68, 8), (8, 68), (68, 68))):
        def well(f):
            fill("radome", .3)(f)
            for q in range(f.h):
                for p in range(f.w):
                    if math.hypot(p + .5 - f.w / 2, q + .5 - f.h / 2) < 8.6:
                        f.set(p, q, T("ink", 0))
        b.box((x, 37, z), (x + 20, 42, z + 20), fill("radome", .3), side=fill("radome", .3) + louvre(2, 1, 16, 3), up=Paint(well))
        s = m.part("fan%d" % i, anim=anim("spin", (x + 10, 0, z + 10), (0, 1, 0), "work", scale=720))
        s.box((x + 2, 42, z + 2), (x + 18, 43, z + 18), None, up=fan("stainless", -.8, 5), solid=False).raw = True
    # column: bolted sections, rungs up the four corner flats
    def shaft(f):
        fill("graphite", 1.5)(f)
        for x in range(f.w):
            fl = x // 10
            for y in range(f.h):
                if x % 10 == 0:
                    add(f, x, y, .7)
                if fl % 2 and 2 <= x % 10 < 8 and y % 5 == 2:
                    f.set(x, y, T("safety", 0))
    vcyl(b, C, 12, 37, 112, Paint(shaft), n=8)
    vcyl(b, C, 17, 37, 41, fill("graphite", 1.8) + bolts(y=1, pitch=4), fill("graphite", 1.5) + bolts(y=2, pitch=5), n=8, rim=False)
    # yokes
    for y, h, w, k in ((57, 9, 9, 24),):
        b.box((48 - k, y - h, 48 - w), (48 + k, y + h, 48 + w), fill("graphite", 2) + bolts(y=2, pitch=5))
        b.box((48 - w, y - h, 48 - k), (48 + w, y + h, 48 + k), fill("graphite", 2) + bolts(y=2, pitch=5))
    for a in (45, -45):
        b.box((48 - 6, 92, 48 - 20), (48 + 6, 104, 48 + 20), fill("graphite", 2), solid=False, rot=("y", a, (48, 92, 48)))
    for k in range(4):
        drum(b, 57, 90 * k, 19, 21, 20)
        drum(b, 98, 45 + 90 * k, 15, 18, 17)
    # platform between the tiers, lit along its edge
    def edge(f):
        fill("radome", .8)(f)
        for x in range(f.w):
            add(f, x, f.h - 1, -1.5)
            if 3 <= x % 24 < 21:
                f.rect(x, 1, 1, 1, ("cold", 6, 1))
    vcyl(b, C, 29, 78, 82, Paint(edge), fill("graphite", 1) + grate() + frame("radome", .4, 2), n=8, down=("graphite", .4), rim=False)
    for lo, hi in (((36, 82, 74), (60, 94, 75)), ((36, 82, 21), (60, 94, 22)), ((74, 82, 36), (75, 94, 60)), ((21, 82, 36), (22, 94, 60))):
        d = ("north", "south") if hi[0] - lo[0] > 1 else ("east", "west")
        b.box(lo, hi, rail("safety", 0, 23), only=d, solid=False)
    # head
    vcyl(b, C, 17, 112, 116, fill("radome", .5) + bolts(y=1, pitch=4), fill("radome", .5) + frame("graphite", 1, 1), n=8, down=("graphite", 0))
    for x, z, k in ((48, 35, "x"), (48, 59, "x"), (35, 48, "z"), (59, 48, "z")):
        lug(b, x, 116, z, k, "graphite", 2, 6)
    b.box((45, 116, 45), (51, 119, 51), fill("graphite", 1.6))
    b.box((47, 119, 47), (49, 124, 49), fill("stainless", 0))
    lamp(b, (46, 124, 46), (50, 128, 50), "red", 0)
    return m


def models():
    return [beacon()]
