"""Tesla turret: an air-cored resonant transformer, as high-voltage laboratories
build them, on the defence family's steel cross and four jacks. A bank of pulse
capacitors stands on every side; a studded disc spins between four electrodes
and switches them into the primary, a rising spiral of copper tube; the tall
winding steps that up to a spun aluminium terminal, where the arc leaves. Four
raked insulators brace the terminal. The four sides are one side turned."""
import math
import painters
from kit import Model, anim
from kit.paint import Paint
from painters import T, add, bolts, box, fill, frame, h01, hseam, noise, pocket, shade, slots, text
from shapes import FACES, bar, boom, cone, lug, ring_, round_cap, vcyl

painters.PAINT.add("drab")
painters.ERA["tesla-turret"] = painters.NEW       # late, but it stands in the open and is shot at

M = 64
C = (M, M)
SIDES = ("south", "east", "north", "west")
FLAT = ("north", "south", "east", "west")
D = fill("drab")
DK = fill("char", .2)


def turned(side, lo, hi):
    """A box given for the south side, turned about the middle to another side."""
    a, b = (lo[0] - M, lo[2] - M), (hi[0] - M, hi[2] - M)
    for _ in range(SIDES.index(side)):
        a, b = (a[1], -a[0]), (b[1], -b[0])
    x, z = sorted((a[0], b[0])), sorted((a[1], b[1]))
    return (x[0] + M, lo[1], z[0] + M), (x[1] + M, hi[1], z[1] + M)


# ---- the terminal ------------------------------------------------------------------
def lit(e, gore, n=16):
    """Tones to add to a turned plate: the renderer lights a face by its nearest
    direction, this corrects it to its own angle. `e` is its tilt from upright."""
    v = [abs(math.sin(math.tau * gore / n) * math.cos(e)), abs(math.sin(e)), abs(math.cos(math.tau * gore / n) * math.cos(e))]
    top = 1 if e > 0 else .5
    got = top if v[1] >= max(v[0], v[2]) - 1e-6 else .8 if v[2] >= v[0] - 1e-6 else .6
    return math.log((v[0] ** 2 * .6 + v[1] ** 2 * top + v[2] ** 2 * .8) / got) / math.log(1.24)


def spun(d, seed, weld=4):
    """Spun aluminium: lathe marks round the ring, a weld at the equator and at
    every fourth gore, and soot where arcs have left it."""
    def ring(i, e):
        def gore(k):
            def fn(f):
                for y in range(f.h):
                    for x in range(f.w):
                        f.set(x, y, T("alu", d + lit(e, k) + .55 * (h01(y, i, seed) - .5)))
                if i == 0:
                    for x in range(f.w):
                        add(f, x, f.h // 2, -1.1)
                if weld and k % weld == 2:
                    for y in range(f.h):
                        add(f, f.w // 2, y, -1.1)
                if i in (-1, 0, 1) and h01(k, i, seed) > .74:       # a burn: ragged, longer than it is high
                    cx, cy = 4 + h01(k, i, seed + 1) * (f.w - 8), 1 + h01(k, i, seed + 2) * (f.h - 2)
                    for y in range(f.h):
                        for x in range(f.w):
                            q = math.hypot((x + .5 - cx) / 3.4, (y + .5 - cy) / 1.8) + .7 * (h01(x, y, seed + k) - .5)
                            if q < 1:
                                add(f, x, y, -2.4 if q < .45 else -1.1)
            return Paint(fn)
        return gore
    return ring


def torus(p, c, R, y, r, rings, paint, k=12, top=None):
    """A ring of round section, R to the middle of the tube. `rings` are the
    flats to draw, counted from the outer equator (0) up over the top (k / 4)."""
    v = r / math.cos(math.pi / k)
    for i in rings:
        a, b = (i - .5) * math.tau / k, (i + .5) * math.tau / k
        cone(p, c, R + v * math.cos(a), R + v * math.cos(b), y + v * math.sin(a), y + v * math.sin(b), paint(i, i * math.tau / k), raw=True)
    if top:
        w, q = v * math.sin(math.pi / k), R + 4
        x = p.box((c[0] - q, y + r - 1, c[1] - q), (c[0] + q, y + r, c[1] + q), None, up=ring_(round_cap(top, R + w + .4), R - w - .4), solid=False)
        x.raw = True


def crown(b):
    alu = spun(.35, 4)
    torus(b, C, 20, 98, 6, (0, 1, -1, -2), spun(-.3, 9, 0), k=8)      # a corona ring at the coil's head
    torus(b, C, 32, 112, 12, (0, 1, 2, -1, -2, 4, 5), alu, top=Paint(lambda f: [f.set(x, y, T("alu", .5 + .4 * (h01(int(math.hypot(x + .5 - f.w / 2, y + .5 - f.h / 2)), 3, 4) - .5))) for y in range(f.h) for x in range(f.w)] and None))

    def dish(under):
        def fn(f):
            c = f.w / 2
            for y in range(f.h):
                for x in range(f.w):
                    dx, dy = x + .5 - c, y + .5 - c
                    r, a = math.hypot(dx, dy), math.atan2(dy, dx) / math.tau * 8
                    k = 1 if 8 < r < 17 and abs(a - round(a)) < .06 else -1.3 if 7 <= r < 8.2 or 17 <= r < 18.2 else 0
                    f.set(x, y, T("alu", .1) if under and r > 25 else T("graphite", 1.4 + k))
        return Paint(fn)
    for y, r, d in ((114, 23, "up"), (100, 36, "down")):              # a dished lid above, a plate closing the ring below
        b.box((M - r, y, M - r), (M + r, y + 1, M + r), None, **{d: round_cap(dish(d == "down"), r - .4)}, solid=False).raw = True
    b.box((M - 6, 115, M - 6), (M + 6, 117, M + 6), fill("steel", -.4), up=fill("steel", -.2) + bolts(y=2, pitch=7) + bolts(y=-4, pitch=7), only=FACES)
    lug(b, M, 117, M - 1, "x", "steel", 0)


# ---- coils -------------------------------------------------------------------------
def winding(f):
    """Enamelled wire, close wound: dark, with a dull shine."""
    for y in range(f.h):
        for x in range(f.w):
            f.set(x, y, T("copper", (-.5, -1.2, -2.2)[y % 3] + .9 * (noise(x, y, 7, 6, f.w // 7) - .5)))


def primary():
    """Copper tube on edge, one spiral of five and a half turns, clipped to a
    black arm on every other gore. Air shows between the turns."""
    def gore(i):
        def fn(f):
            c = f.w / 2
            for y in range(f.h):
                for x in range(f.w):
                    j = y + 5 * i / 16
                    k = int(j) % 5
                    arm = i % 2 == 0 and abs(x + .5 - c) < 2
                    if k < 4:
                        f.set(x, y, T("copper", (.4, -.5, -1.3, -2.3)[k]) if not arm or k in (1, 2) else T("graphite", 2))
                    else:
                        f.set(x, y, T("graphite", 1) if arm else None)
        return Paint(fn)
    return gore


def coil(b):
    vcyl(b, C, 19, 45, 50, fill("graphite", 1.4) + shade(0, 0, 200, 1, .8), fill("graphite", 1), n=8, rim=False, down=("graphite", 0))
    vcyl(b, C, 15, 50, 93, Paint(winding))
    cone(b, C, 22, 49, 47, 58, primary(), inside=primary())


# ---- insulators --------------------------------------------------------------------
def sheds(core, m="porcelain"):
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                k = y % 5
                e = abs(x + .5 - f.w / 2)
                f.set(x, y, T(m, (1.5, -.2)[k] + (.5 if x < f.w / 2 - 1 else -.4)) if k < 2 else T(m, (-1.9, -.9, -.5)[k - 2]) if e < core / 2 else None)
    return Paint(fn)


def brace(b, sx, sz):
    """One raked insulator, from a clevis on the cross to the terminal's frame."""
    q = math.sqrt(.5)
    at = lambda r, y: (M + sx * r * q, y, M + sz * r * q)         # noqa: E731
    p0, p1 = at(65, 21), at(36, 101)
    boom(b, p0, p1, 5, 5, sheds(5, "radome"))
    bar(b, p0, p1, sheds(5, "radome"), 9)


# ---- base --------------------------------------------------------------------------
def base(b):
    beam = DK + shade(0, 0, 200, 1, .9) + shade(0, 1, 200, 1, -1.2) + shade(0, -1, 200, 1, .5)
    top = fill("char", .5) + bolts(x=1, pitch=7) + bolts(x=-2, pitch=7)
    for k, a in enumerate((45, -45)):
        b.box((M - 5, 6, M - 78), (M + 5, 16 - k, M + 78), beam, up=top, only=FACES, rot=("y", a, (M, 6, M)), solid=False)
    for x in (10, 118):
        for z in (10, 118):
            b.box((x - 8, 0, z - 8), (x + 8, 2, z + 8), fill("char", .3), up=fill("char", .7) + bolts(y=1, pitch=12) + bolts(y=-3, pitch=12), only=FACES)
            b.box((x - 3, 2, z - 3), (x + 3, 22, z + 3), fill("steel", -.6) + slots((.5, -1.2)), up=fill("steel", -.2), only=FACES)
            b.box((x - 5, 6, z - 5), (x + 5, 18, z + 5), D + hseam(2) + shade(0, -2, 10, 2, -.8), up=fill("drab", .6), only=FACES)
    for a in (45, 135, 225, 315):
        b.box((M - 6, 15, M + 57), (M + 6, 22, M + 68), D + frame("drab", .4, 1), up=fill("drab", .6) + bolts(y=1, pitch=8) + bolts(y=-3, pitch=8), only=FACES, rot=("y", a, (M, 15, M)), solid=False).clean = True
    vcyl(b, C, 33, 5, 29, D + hseam(3) + slots((0, 0, 0, -1.2, .5), "v"), fill("char", .4) + frame("char", 1, 2), n=8, rim=False)


def cans():
    """Three pulse capacitors in a row, strapped down: the front of one bank."""
    def fn(f):
        fill("drab")(f)
        for x in range(f.w):
            add(f, x, 1, -.9)
        for k in (16, 32):
            for y in range(f.h):
                add(f, k - 1, y, -1), f.set(k, y, T("ink", 0)), add(f, k + 1, y, .7)
        f.rect(0, 14, f.w, 2, T("steel", -.6))                       # the strap
        for x in range(3, f.w, 6):
            f.set(x, 14, T("steel", 1))
    warn = Paint(lambda f: [f.set(4 + i, 4 + j, T("safety", .6) if c == "#" else T("ink", 0)) for j, r in enumerate(("...#...", "..#.#..", "..#.#..", ".##..#.", ".#..##.", "###.###", "#######")) for i, c in enumerate(r) if c == "#" or 0 < j and r[:i].strip(".") and r[i:].strip(".")] and None)
    gauge = box(37, 3, 7, 10, "ink") + Paint(lambda f: [f.rect(38, 4 + 2 * k, 5, 1, ("cold", 5 if k else 1, 1)) for k in range(4)] and None)
    return Paint(fn) + warn + text("9T", 21, 5, d=.9) + gauge


def lids(ns):
    """Can lids from above: a rolled rim on each, a dark disc under the bushing."""
    def fn(f):
        fill("drab", .3)(f)
        L, W = (f.w, f.h) if ns else (f.h, f.w)
        for a in range(L):
            for q in range(W):
                k = a % 16
                e = min(k, 15 - k, q, W - 1 - q)
                add(f, *((a, q) if ns else (q, a)), .7 if e == 0 else -1 if e == 1 else 0)
    return Paint(fn)


def bank(b, s):
    ns = s in ("north", "south")
    lo, hi = turned(s, (37, 3, 99), (91, 8, 119))
    b.box(lo, hi, fill("char", .2), up=fill("char", .5), only=FACES, **{s: fill("char", .2) + shade(0, 0, 60, 1, .9) + pocket(8, -19, y=1, w=11, h=3)})
    lo, hi = turned(s, (40, 8, 101), (88, 28, 117))
    b.box(lo, hi, D + frame("drab", .3, 1) + box(None, 5, 8, 2, "char", -.6), up=lids(ns), only=FACES, **{s: cans()}).clean = True
    rib = Paint(lambda f: [f.set(x, y, T("porcelain", (1.3, -1.2)[y % 2] + (.5 if x == 1 else 0))) for y in range(f.h) for x in range(f.w)] and None)
    for x in (48, 64, 80):
        lo, hi = turned(s, (x - 3, 28, 106), (x + 3, 36, 112))
        b.box(lo, hi, rib, only=FLAT)
    lo, hi = turned(s, (44, 36, 107), (84, 39, 113))
    b.box(lo, hi, fill("copper", -.7) + shade(0, 0, 60, 1, .8), up=fill("copper", -.5) + (bolts(y=2, pitch=16, start=4) if ns else bolts(x=2, pitch=16, start=4)))
    lo, hi = turned(s, (62, 39, 111), (66, 59, 113))
    b.box(lo, hi, fill("copper", -.7), only=FACES)


# ---- the switch --------------------------------------------------------------------
def switch(m, b):
    """The rotary gap: studs on a spinning disc pass under four fixed electrodes."""
    rib = Paint(lambda f: [f.set(x, y, T("porcelain", (1.3, -1.2)[y % 2])) for y in range(f.h) for x in range(f.w)] and None)
    vcyl(b, C, 10, 29, 45, rib, n=8)
    for a in (45, 135, 225, 315):
        with b.rotated("y", a, (M, 0, M)):                          # drawn at the south
            b.box((M - 2, 29, M + 34), (M + 2, 53, M + 38), rib, only=FLAT)
            b.box((M - 3, 42, M + 24), (M + 3, 46, M + 39), fill("steel", -.2) + shade(0, 0, 20, 1, .8), only=(*FACES, "down"))
            b.box((M - 3, 38, M + 26), (M + 3, 42, M + 30), Paint(lambda f: [f.set(x, y, ("arc", 1 if 0 < x < f.w - 1 else 0)) for y in range(f.h) for x in range(f.w)] and None), glow=True, only=FLAT)
    r = m.part("disc", anim=anim("spin", (M, 0, M), (0, 1, 0), "work", scale=90))

    def face(f):
        fill("steel", -1.4)(f)
        c = f.w / 2
        for y in range(f.h):
            for x in range(f.w):
                q = math.hypot(x + .5 - c, y + .5 - c)
                a = math.atan2(y + .5 - c, x + .5 - c) / math.tau * 8
                if 13 < q < 20 and abs(a - round(a)) > .2:
                    f.set(x, y, T("ink", 0))
                elif q > 24:
                    add(f, x, y, .8)
    vcyl(r, C, 27, 33, 36, fill("steel", -.2), Paint(face), n=8, rim=False)
    for a in range(0, 360, 45):
        with r.rotated("y", a, (M, 0, M)):
            r.box((M - 2, 33, M + 25), (M + 2, 38, M + 31), fill("steel", 1), only=("up", "south", "east", "west"))


def tesla():
    m = Model("tesla-turret", (4, 4), "none", res=32, contact=0, pose={"work": .1})
    b = m.part("body")
    base(b)
    for s in SIDES:
        bank(b, s)
    switch(m, b)
    coil(b)
    for sx in (1, -1):
        for sz in (1, -1):
            brace(b, sx, sz)
    crown(b)
    return m


def models():
    return [tesla()]
