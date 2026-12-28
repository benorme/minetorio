"""Science: the lab, the biolab, and the beacon that serves them."""
import math
from kit import anim, Model
from kit.paint import at, emit, Paint, solid
from painters import (
    add, bars, bolts, box, brushed, castings, door, fan, fill, frame, grate, h01, hazard, hseam, lattice, light, louvre, noise, NOTHING, pane,
    pocket, rack, readout, shade, slots, T, text, vseam)
from shapes import annulus, bar, cone, ladder_at, lamp, lug, pipe, round_cap, sheet, skid, vcyl


# ==== lab ==== from bw-field/lab.py
# Lab: the containment gallery, as it comes off the truck. A sealed steel cell
# inside a glazed gallery module, pinned up on four jacking columns over a
# shielded service module. Canister filters lift out by their bails; one stack.


def windows(n, w):
    """The cell wall: stainless, a row of lit windows, glove ports under them."""
    def fn(f):
        brushed(.4)(f)
        p = f.w // n
        for i in range(n):
            x = i * p + (p - w) // 2
            f.rect(x - 1, 7, w + 2, 13, T("stainless", -1.9)), f.rect(x, 8, w, 11, ("cold", 5, 1)), f.rect(x, 8, w, 2, ("cold", 6, 1))
            f.rect(x + 2, 14, 4, 5, ("cold", 3, 1)), f.rect(x + w - 5, 12, 3, 7, ("cold", 3, 1))
            for c in ((x, 8), (x + w - 1, 8), (x, 18), (x + w - 1, 18)):
                f.set(*c, T("stainless", -2))
            for g in (x + 1, x + w - 6):
                f.rect(g, 22, 5, 5, T("graphite", -.5)), f.rect(g + 1, 23, 3, 3, T("graphite", 2))
            if i:
                f.rect(i * p, 0, 1, f.h, T("stainless", -1.4))
    return Paint(fn)


def lab():
    m = Model("lab", (3, 3), "none", res=32, contact=0, pose={"work": .3})
    b = m.part("body")
    w = lambda d=.2: fill("white", d + .55)                            # noqa: E731
    skid(b, (2, 2), (94, 94), 0, 6, "graphite", up=fill("graphite", 1.3) + frame("graphite", 1.9, 6) + vseam(30, 62), ns=pocket(18, -30, y=1, h=4, c="white"), ew=pocket(18, -30, y=1, h=4, c="white"), d=1)
    # service module: folded white sheet, set back under the gallery
    s = w(-.5) + vseam(24, 48) + hseam(3) + box(0, -4, 90, 4, "graphite", 1.4)
    b.box((12, 6, 10), (82, 42, 80), s, south=s + door(46, 4, 15, 30) + light(51, 1, 5, 2, "go", 0) + box(49, 9, 4, 9, "glass", 0) + text("BL-2", 5, 6, "ink") + text("14.2 T", 5, 13, "ink") + door(3, 20, 17, 12, vent=6, handle=False),
          east=s + louvre(5, 7, 16, 14) + door(28, 5, 15, 24) + bars(2, 53, 7, 3, 9, 2, "ink", 0))
    # four jacking columns, pinned, carrying the gallery at its corners
    for x, z in ((8, 87), (87, 87), (87, 8), (8, 8)):
        vcyl(b, (x, z), 4, 6, 42, w(.4) + hseam(12) + slots((0,) * 11 + (-1.7,)) + shade(0, 24, 40, 12, -.7), n=8)
        b.box((x - 6, 6, z - 6), (x + 6, 9, z + 6), fill("stainless", -1), up=fill("stainless", -.5) + bolts(y=1, pitch=8, start=1) + bolts(y=-2, pitch=8, start=1))
    # gallery module
    sill = w(.3) + shade(0, 4, 92, 1, -1.2) + castings("stainless", -.6, 5)
    b.box((2, 42, 2), (94, 47, 94), sill, up=emit(solid("room", 2)) + Paint(lambda f: [f.set(x, y, ("room", 1, 1)) for y in range(f.h) for x in range(f.w) if x % 4 == 0 or y % 4 == 0] and None),
          down=w(-.6) + Paint(lambda f: [add(f, x, y, -1) for y in range(f.h) for x in range(f.w) if x % 23 == 0 or y % 23 == 0] and None) + emit(box(48, 6, 18, 3, "cold", 3)))
    wall = w(.2) + vseam(23, 46, 69) + hseam(3)
    b.box((2, 47, 2), (94, 80, 12), wall, south=emit(solid("room", 3)), north=wall + louvre(4, 8, 15, 16) + door(50, 4, 15, 27) + text("BL-2", 28, 8, "ink"))
    b.box((2, 47, 12), (12, 80, 94), wall, east=emit(solid("room", 3)), west=wall + bars(2, 28, 8, 3, 10, 2, "ink", 0) + louvre(50, 8, 15, 16))
    b.box((12, 47, 12), (74, 80, 74), brushed(.4), south=windows(3, 14), east=windows(3, 14))
    b.box((12, 47, 74), (75, 49, 76), fill("graphite", 0)), b.box((74, 47, 12), (76, 49, 74), fill("graphite", 0))
    b.box((90, 47, 90), (94, 80, 94), w(.5))
    for lo, hi, f in (((12, 47, 92), (90, 80, 93), "south"), ((92, 47, 12), (93, 80, 90), "east")):
        q = b.box(lo, hi, pane(20, 16), only=(f,), solid=False)
        q.raw = True
    for x, k in ((18, 1), (56, 2)):                              # desks behind the glass
        b.box((x, 47, 82), (x + 14, 56, 90), w(.6), up=fill("graphite", 1))
        b.box((x + 2, 56, 87), (x + 12, 63, 88), fill("graphite", 1), south=fill("graphite", 0) + at(1, 1, 8, 5, readout(k)), north=fill("graphite", 0) + at(1, 1, 8, 5, readout(k)), only=("south", "north", "up"))
    for z, k in ((20, 3), (56, 4)):
        b.box((83, 47, z), (90, 70, z + 14), fill("graphite", 1), east=rack(k))
    # roof
    b.box((1, 80, 1), (95, 86, 95), w(.5) + light(None, 5, 84, 1, "cold", 6) + castings("stainless", -.6, 6), up=w(.6) + vseam(31, 62) + hseam(31, 62) + bars(2, 30, 84, 3, 7, 2, "ink", 0), down=emit(solid("room", 4)))
    for x, z in ((6, 5), (90, 5), (6, 90), (90, 90)):
        lug(b, x, 86, z, "x", "stainless", .3)
    # lift-out filter canisters on two headers, one stack
    for z in (28, 58):
        b.box((8, 86, z - 7), (74, 92, z + 7), fill("alu", .2) + vseam(16, 32, 48))
        for x in (17, 33, 49, 65):
            vcyl(b, (x, z), 7, 92, 102, w(.3) + shade(0, 7, 60, 2, -1.3), w(.4) + frame("white", -1.2, 1) + box(6, 2, 2, 10, "stainless", -1.4) + box(2, 6, 10, 2, "stainless", -1.4), n=8, rim=False)
    b.box((74, 86, 20), (86, 97, 66), fill("alu", .2) + vseam(23), up=fill("alu", .3) + hseam(23))
    vcyl(b, (80, 28), 7, 97, 134, brushed(.5) + hseam(12, 24) + box(0, 2, 60, 4, "orange", .4), fill("graphite", -2) + frame("stainless", .8, 3), n=8)
    ladder_at(b, (77, 97, 36), (83, 132, 37), "stainless", 0)
    for p in ((60, 86, 41), (93, 86, 14)):
        bar(b, (80, 122, 28), p, fill("stainless", .4), 1, 1)
    m.part("lamp").box((79, 135, 27), (81, 138, 29), solid("red", 0), glow=True)
    b.box((14, 86, 72), (50, 97, 88), w(.2) + louvre(3, 3, 12, 6) + louvre(21, 3, 12, 6), up=w(.3) + at(1, 1, 16, 14, fill("graphite", -1)) + at(19, 1, 16, 14, fill("graphite", -1)))
    for i, x in enumerate((15, 33)):
        r = m.part("fan%d" % i, anim=anim("spin", (x + 8, 0, 80), (0, 1, 0), "work", scale=300))
        r.box((x, 97, 72), (x + 16, 98, 88), fan("stainless", -1.2), only=("up",), solid=False)
    # the umbilical: quick couplings low on the west and north edges
    for z in (40, 48):
        pipe(b, [(5, 9, z), (5, 30, z), (11, 30, z)], 3, "stainless", -.6)
    return m


# ==== biolab ==== from fp-biolab/biolab.py
# Biolab: a containment phytotron. Two crossing glass halls, vaulted like a
# glasshouse and raised on jacking columns like the lab, meet over one large
# living specimen in its cradle. White laboratory modules are pinned into the four
# corners; samples pass through a hatch under every gable. The same on all sides.

C = 80                      # the middle, both ways
N0, N1 = 3, 157             # the halls run from edge to edge
R, CY = 40, 97              # vault radius, springing height
F = 51                      # floor of the raised halls
AMBER = "sodium"


# ---- glass halls -------------------------------------------------------------------
W2 = R * math.tan(math.pi / 8)                   # half a facet: the section is the top of an octagon


def glazing(s, q, k, flat):
    """One texel of the roof: s along the hall from the middle, q from the hip, k across the strip."""
    if q < 3 and not flat:
        return T("damson", .9 if q < 1.2 else .1)
    if 40 <= s < 43:
        return T("damson", .5)
    if k in (0, 33) or int(s) in (0, 59) or flat and k == 17:
        return T("stainless", -.8)
    r = int(s + k) % 47
    return "pane", 1 if r < 5 or r == 8 else 0


def roof(b, axis):
    """Five flat strips of glass, cut on the hips where the other hall crosses. The
    square over the middle belongs to the east-west hall."""
    for a in range(-2, 3):
        c, sn = math.cos(a * math.pi / 4), math.sin(a * math.pi / 4)

        def lay(inside, c=c, sn=sn, a=a):
            def fn(f):
                for j in range(f.h):
                    for i in range(f.w):
                        if axis == "x":
                            s, w = abs(N0 + i + .5 - C), (16.5 - j if inside else j - 16.5)
                            off = abs(R * sn + w * c)
                        else:
                            s, w = abs(N0 + (f.h - 1 - j if inside else j) + .5 - C), i - 16.5
                            off = abs(w * c - R * sn)
                        k = int(w + 16.5)
                        mid = a == 0 and s < W2
                        t = None if s < off and not (mid and axis == "x") or mid and axis == "z" else glazing(s, s - off, k, mid)
                        if a == 0 and W2 - 1.5 < s < W2 + 1.5:
                            t = T("damson", .6)
                        if inside and t and (t[0] == "pane" or s - off < 3 and not mid):     # the hip bars show here
                            t = None
                        f.set(i, j, t if t is None or t[0] == "pane" else (t[0], t[1] - (.8 if inside else 0)))
            return Paint(fn)
        if axis == "x":
            lo, hi, rot = (N0, CY + R - 1, C - 17), (N1, CY + R, C + 17), ("x", a * 45, (C, CY, C))
        else:
            lo, hi, rot = (C - 17, CY + R - 1, N0), (C + 17, CY + R, N1), ("z", a * 45, (C, CY, C))
        q = b.box(lo, hi, None, up=lay(False), down=lay(True), solid=False, rot=rot)
        q.facet, q.plain, q.raw = "lrtb", True, True


def hips(b):
    """Four damson bars over the joints where the two roofs meet."""
    k = 1 / math.sqrt(3), 1 / math.sqrt(6)
    m = (W2 + R) / 2
    for x in (-1, 1):
        for z in (-1, 1):
            u, n = (-x * k[0], k[0], -z * k[0]), (x * k[1], 2 * k[1], z * k[1])
            t = u[1] * n[2] - u[2] * n[1], u[2] * n[0] - u[0] * n[2], u[0] * n[1] - u[1] * n[0]
            at_ = [(C + x * m, CY + m, C + z * m)[j] + n[j] * .8 for j in range(3)]
            q = sheet(b, at_, t, u, 4, 43, fill("damson", .6) + shade(0, 0, 1, 50, .6) + shade(-1, 0, 1, 50, -.8), fill("damson", -.6))
            q.solid = False


def gable(f):
    """The end of a hall: tall glazing in a square grid, cut to the section."""
    for j in range(f.h):
        for i in range(f.w):
            x, y = i + .5 - f.w / 2, F + f.h - j - .5 - CY
            if y > 0 and (abs(x) + y) * math.sqrt(.5) > R - .5:
                f.set(i, j, None)
                continue
            ax, r = abs(x), (i + j) % 47
            if -10 < y < -6:
                t = T("damson", .8 if y > -7 else .1 if y > -9 else -.8)
            elif 13 < ax < 15:
                t = T("damson", .4 if ax < 14 else -.2)
            elif int(y) == 17 or j == f.h - 1:
                t = T("stainless", -.8)
            else:
                t = "pane", 1 if r < 5 or r == 8 else 0
            f.set(i, j, t)


def portal(b, side):
    """The end frame of a hall: a bolted damson portal, a splice plate at every knee."""
    d = fill("damson", .1) + box(0, None, 4, 3, "damson", .9) + box(-1, None, 4, 3, "damson", .9)
    for a in range(-2, 3):
        up = fill("damson", .7)
        if side in ("east", "west"):
            x = N1 - 5 if side == "east" else N0
            q = b.box((x, CY + 38, C - 18), (x + 5, CY + 43, C + 18), d, only=("up", "east", "west", "down"), up=up, solid=False, rot=("x", a * 45, (C, CY, C)))
        else:
            z = N1 - 5 if side == "south" else N0
            q = b.box((C - 18, CY + 38, z), (C + 18, CY + 43, z + 5), d, only=("up", "north", "south", "down"), up=up, solid=False, rot=("z", a * 45, (C, CY, C)))
        q.facet, q.plain = "lrtb", True
    for s in (C - 43, C + 38):
        k = 2 * (side in ("east", "south"))             # deep enough to close against the module's wall
        lo, hi = ((x - k, F, s), (x + 7 - k, 82, s + 5)) if side in ("east", "west") else ((s, F, z - k), (s + 5, 82, z + 7 - k))
        b.box(lo, hi, fill("damson", .1) + bolts(x=2, pitch=9), only=("north", "south", "east", "west"))
    if side in ("east", "west"):
        lug(b, x + 1, CY + 43, C, "z", "stainless", .3, s=8)
    else:
        lug(b, C, CY + 43, z + 1, "x", "stainless", .3, s=8)


# ---- what lives inside -------------------------------------------------------------
def ember(t):
    return "agar", t, 1


def flesh(d=0, seed=0):
    """Wet muscle and bark: long folds, and fissures with amber light in them."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                v = noise(x + 3 * noise(x, y, 7, seed), y * .45, 5, seed + 1, 0)
                g = abs(noise(x * 1.1, y * .38, 8, seed + 5) - .5)
                if g < .05 and noise(x, y, 9, seed + 7) > .4:
                    f.set(x, y, ember(5 if g < .025 else 3))
                else:
                    f.set(x, y, T("specimen", d + .5 + 3.2 * (v - .5) - (1.2 if g < .09 else 0) + (1.1 if v > .7 else 0)))
    return Paint(fn)


def cap(seed, dark=0):
    """A bracket fungus from above: growth rings, dark at the root, pale at the lip."""
    def fn(f):
        c = f.w / 2
        for y in range(f.h):
            for x in range(f.w):
                r = math.hypot(x + .5 - c, y + .5 - c) / c + .3 * (noise(x, y, 6, seed) - .5)
                k = noise(r * 34, 3, 4, seed + 2) - .5
                f.set(x, y, T("fungus", 1.2) if r > .97 else T("fungus", -.8 + 2 * k) if r > .78 else T("specimen", -.9 + dark + 3 * k))
    return Paint(fn)


def pores(f):
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            r = math.hypot(x + .5 - c, y + .5 - c) / c
            f.set(x, y, T("fungus", -.6) if r > .84 or h01(x // 2, y // 2, 7) > .8 else ember(5 if (x + y) % 2 else 4))


def bracket(b, c, r, y, t, seed):
    lip = Paint(lambda f: [f.set(x, j, ember(5) if j == f.h - 1 else T("fungus", 1.2 - 1.1 * j + 1.2 * (noise(x, j, 5, seed) - .5))) for j in range(f.h) for x in range(f.w)] and None)
    vcyl(b, c, r, y, y + t, lip, cap(seed), n=8, rim=False)
    b.box((c[0] - r, y - 1, c[1] - r), (c[0] + r, y, c[1] + r), None, down=round_cap(Paint(pores), r + .2, 8), solid=False).facet = "lrtb"


def specimen(b):
    vcyl(b, (C, C), 25, F, F + 5, brushed(0, "h") + bolts(y=1, pitch=5), brushed(-.4) + frame("graphite", .6, 3))
    vcyl(b, (C, C), 20, F + 5, F + 7, Paint(lambda f: f.rect(0, 0, f.w, f.h, ember(5))), Paint(lambda f: [f.set(x, y, ember(int(1.5 + 3 * noise(x, y, 5, 3)))) for y in range(f.h) for x in range(f.w)] and None), rim=False)
    cone(b, (C, C), 19, 11, F + 6, F + 20, flesh(-.2, 3), n=8)
    cone(b, (C, C), 11, 15, F + 20, F + 38, flesh(.1, 11), n=8)
    cone(b, (C, C), 15, 9, F + 38, F + 56, flesh(.3, 17), n=8)
    cone(b, (C + 3, C - 2), 8, 7, F + 54, F + 68, flesh(.4, 41), n=8)
    cone(b, (C + 3, C - 2), 7, 3, F + 68, F + 74, flesh(.7, 47), n=8)
    cone(b, (C - 7, C + 4), 6, 3, F + 48, F + 65, flesh(.7, 29), n=8)
    for x, z, r, y in ((C + 3, C - 2, 3, F + 74), (C - 7, C + 4, 3, F + 65)):
        b.box((x - r, y - 1, z - r), (x + r, y, z + r), None, up=round_cap(cap(4, .8), r + .1, 8), solid=False).facet = "lrtb"
    for ang, d, r, y, t, s in ((60, 13, 12, 17, 5, 1), (205, 14, 12, 23, 5, 7), (320, 12, 12, 30, 5, 2), (120, 11, 12, 36, 5, 3),
                               (15, 12, 12, 44, 4, 6), (240, 10, 7, 47, 3, 8), (165, 9, 7, 57, 3, 9)):
        bracket(b, (C + round(d * math.cos(math.radians(ang))), C + round(d * math.sin(math.radians(ang)))), r, F + y, t, s)


def culture(seed):
    """A tray of amber medium with colonies spreading through it."""
    def fn(f):
        for j in range(f.h):
            for i in range(f.w):
                k = noise(i, j, 5, seed)
                f.set(i, j, T("stainless", .4) if min(i, j, f.w - 1 - i, f.h - 1 - j) < 1 else T("fungus", 1 - 3 * abs(k - .62)) if k > .6 else T("specimen", -.8 + 3 * (k - .4)) if k > .48 else ember(2 if k > .3 else 3))
    return Paint(fn)


# ---- laboratory modules ------------------------------------------------------------
def lit(x, y, w, h, seed):
    """A window into a lit laboratory: shelves of flasks against the light."""
    def fn(f):
        f.rect(x - 1, y - 1, w + 2, h + 2, T("stainless", -1.9)), f.rect(x, y, w, h, ("cold", 5, 1)), f.rect(x, y, w, 2, ("cold", 6, 1))
        for i in range(w):
            k = h01(i // 3, seed, 5)
            for j in range(int(2 + 4 * k)):
                if i % 3 != 2:
                    f.set(x + i, y + h - 1 - j, ("cold", 2 if k > .5 else 3, 1))
        f.set(x + 3, y + h - 3, (AMBER, 1, 1)), f.set(x + w - 4, y + h - 2, (AMBER, 1, 1))
        f.rect(x + w // 2, y, 1, h, T("stainless", -1))
    return Paint(fn)


def white(d=0):
    return fill("white", d + .5)


def module(b, x, z, sx, sz):
    """One corner: x, z its north-west corner, sx, sz which way is outward."""
    wall = white() + vseam(15) + hseam(3) + box(0, -7, 60, 3, "damson", .3) + shade(0, -4, 60, 4, -.9)
    a = wall + lit(4, 9, 22, 11, x) + text("BL-3", 5, 24, "ink")
    c = wall + door(2, 5, 13, 28) + louvre(17, 8, 9, 12) + bars(3, 16, 24, 2, 6, 2, "ink", 0)
    ns, ew = "south" if sz > 0 else "north", "east" if sx > 0 else "west"
    inner = brushed(.3) + hseam(20)
    f = {"north": inner, "south": inner, "east": inner, "west": inner}
    f[ns], f[ew] = a, c
    b.box((x, 44, z), (x + 30, 84, z + 30), None, up=None, down=white(-.6) + frame("graphite", .4, 2), **f)
    lo, hi = [x, z], [x + 30, z + 30]
    b.box((x - (sx < 0), 84, z - (sz < 0)), (x + 30 + (sx > 0), 90, z + 30 + (sz > 0)), white(.3) + castings("stainless", -.6, 5) + light(None, 4, 18, 1, "cold", 6), up=white(.4) + frame("white", 1, 1))
    lug(b, x + (25 if sx > 0 else 5), 90, z + (26 if sz > 0 else 3), "x", "stainless", .3)


def canisters(b, x, z):
    b.box((x + 2, 90, z + 2), (x + 28, 95, z + 28), fill("alu", .2) + vseam(13), up=fill("alu", .1))
    for i in (8, 22):
        for k in (8, 22):
            vcyl(b, (x + i, z + k), 7, 95, 104, white(-.2) + shade(0, 6, 60, 2, -1.3),
                 white(-.1) + frame("white", -1.2, 1) + box(6, 2, 2, 10, "stainless", -1.4) + box(2, 6, 10, 2, "stainless", -1.4), n=8, rim=False)


# ---- underneath --------------------------------------------------------------------
def pier(f):
    """The front of an airlock: a man-door, and a pass-through hatch over its shelf."""
    (white(-.4) + vseam(20) + hseam(3) + box(0, -4, 60, 4, "graphite", 1.4) + door(3, 6, 14, 29) + light(7, 2, 6, 2, "go", 0) + box(6, 11, 4, 9, "glass", 0))(f)
    (box(23, 8, 23, 18, "damson", .4) + box(25, 10, 19, 14, "graphite", 0))(f)
    f.rect(26, 11, 17, 12, ("cold", 2, 1)), f.rect(26, 11, 17, 1, ("cold", 6, 1)), f.rect(26, 21, 17, 2, T("stainless", -.6))
    for x, r in ((28, ("LLLLL", "abbaa", "abbba", "aabba", "aabaa", "aaaaa", "bbabb", "LLLLL")), (36, ("LLLLL", "aaaaa", "aaaab", "abaab", "abbbb", "bbbbb", "bbbbb", "LLLLL"))):
        for j, row in enumerate(r):
            for i, c in enumerate(row):
                f.set(x + i, 13 + j, {"L": T("stainless", .4), "a": ember(5), "b": T("specimen", -.6)}[c])


def tank(b, x, z, name):
    side = brushed(.3) + hseam(11, 24) + box(0, 5, 90, 3, "damson", .5)
    for k in (0, 20, 40, 60):
        side = side + text(name, k, 14, "ink")
    vcyl(b, (x, z), 12, 9, 41, side, n=8)
    b.box((x - 7, 6, z - 7), (x + 7, 9, z + 7), fill("graphite", .6))


def biolab():
    m = Model("biolab", (5, 5), "none", res=32, contact=0, pose={"work": .3})
    b = m.part("body")
    # base: four skids pinned into one, damson doublers round the fork pockets
    pk = pocket(16, 60, 88, -28, y=1, h=4, c="damson") + vseam(77)
    skid(b, (3, 3), (157, 157), 0, 6, "graphite", up=fill("graphite", 1.3) + frame("graphite", 1.9, 6) + vseam(76) + hseam(76), ns=pk, ew=pk, d=1)
    s = white(-.6) + hseam(3)
    b.box((46, 6, 46), (114, 44, 114), s + louvre(3, 8, 6, 20))
    for lo, hi, d in (((56, 6, 114), (104, 44, 149), "south"), ((56, 6, 11), (104, 44, 46), "north"), ((114, 6, 56), (149, 44, 104), "east"), ((11, 6, 56), (46, 44, 104), "west")):
        flank = s + vseam(19) + box(0, -4, 60, 4, "graphite", 1.4) + louvre(22, 9, 9, 15) + text("38 T", 2, 9, "ink")
        b.box(lo, hi, flank, **{d: Paint(pier)})
        x, z = {"south": (79, 149), "north": (58, 5), "east": (149, 58), "west": (5, 79)}[d]
        w, h = (23, 6) if d in ("south", "north") else (6, 23)
        b.box((x, 15, z), (x + w, 18, z + h), fill("stainless", -.4), up=fill("stainless", .2) + slots((.5, -1.4), "v" if d in ("south", "north") else "h"), down=fill("graphite", 0))
    for x, z in ((17, 17), (143, 17), (17, 143), (143, 143)):
        vcyl(b, (x, z), 5, 6, 44, white(.2) + hseam(12) + slots((0,) * 9 + (-1.7,)) + shade(0, 26, 90, 12, -.7), n=8)
        b.box((x - 7, 6, z - 7), (x + 7, 9, z + 7), fill("stainless", -1), up=fill("stainless", -.5) + bolts(y=1, pitch=10, start=1) + bolts(y=-2, pitch=10, start=1))
    for x, z, n in ((33, 33, "EDS"), (127, 33, "MED"), (33, 127, "MED"), (127, 127, "EDS")):
        tank(b, x, z, n)
    # the raised floor: a cross, lit
    def floor(axis):
        def fn(f):
            for j in range(f.h):
                for i in range(f.w):
                    x, z = (i + N0, j + 37) if axis == "x" else (i + 37, j + N0)
                    s, r = max(abs(x + .5 - C), abs(z + .5 - C)), math.hypot(x + .5 - C, z + .5 - C)
                    q = i % 8 == 0 or j % 8 == 0
                    f.set(i, j, ("room", 1 if q else 2, 1) if s > 66 else T("graphite", 1.2) if s > 64 else T("stainless", -1) if 35 < r < 37 else T("graphite", .2 if q else 1.4))
        return Paint(fn)
    sill = white(.2) + shade(0, 5, 160, 2, -1) + light(None, 1, 74, 1, "cold", 6) + castings("stainless", -.6, 5)
    under = white(-.6) + slots((0,) * 21 + (-1,), "v")
    b.box((N0, 44, 37), (N1, F, 123), sill, up=floor("x"), down=under)
    b.box((37, 44, N0), (123, F, N1), sill, up=floor("z"), down=under)
    # corners
    for x, z, sx, sz in ((10, 10, -1, -1), (120, 10, 1, -1), (10, 120, -1, 1), (120, 120, 1, 1)):
        module(b, x, z, sx, sz)
    canisters(b, 10, 10), canisters(b, 120, 120)
    # air handler, south-west
    b.box((12, 90, 122), (38, 101, 148), white(-.1) + louvre(3, 3, 20, 6), up=white(.2) + at(3, 3, 20, 20, fill("graphite", -1)))
    fn = m.part("fan", anim=anim("spin", (25, 0, 135), (0, 1, 0), "work", scale=300))
    fn.box((15, 101, 125), (35, 102, 145), fan("stainless", -1), only=("up",), solid=False)
    # twin stacks, north-east
    b.box((122, 90, 14), (150, 100, 36), fill("alu", .2) + vseam(14), up=fill("alu", .3))
    for x in (129, 143):
        vcyl(b, (x, 25), 7, 100, 168, brushed(.4) + hseam(16, 34, 52) + box(0, 3, 60, 5, "damson", .8), fill("graphite", -2) + frame("stainless", .8, 3), n=8)
    ladder_at(b, (126, 100, 33), (132, 166, 34), "stainless", 0)
    m.part("lamp").box((142, 169, 24), (144, 172, 26), Paint(lambda f: f.rect(0, 0, f.w, f.h, ("red", 0))), glow=True)
    for d in ("south", "north", "east", "west"):
        portal(b, d)
    g = Paint(gable)
    for lo, hi, d in (((40, F, 154), (120, 137, 155), "south"), ((40, F, 5), (120, 137, 6), "north"), ((154, F, 40), (155, 137, 120), "east"), ((5, F, 40), (6, 137, 120), "west")):
        q = b.box(lo, hi, g, only=(d,), solid=False)
        q.raw = True
    roof(b, "x"), roof(b, "z"), hips(b)
    # culture beds along each hall, a lamp over them, a desk at every gable
    for u, o in ((17, 1), (117, -1)):
        for k, v in enumerate((42, 104)):
            for e, (lo, hi) in enumerate((((u, F, v), (u + 26, F + 10, v + 14)), ((v, F, u), (v + 14, F + 10, u + 26)))):
                b.box(lo, hi, brushed(-.2) + shade(0, 5, 40, 5, -1.4), up=culture(31 + k + 2 * e + u))
                c = (u + 8 + 9 * k, v + 7) if e == 0 else (v + 7, u + 17 - 9 * k)
                vcyl(b, c, 5, F + 10, F + 14 + 3 * k, flesh(.2, 40 + k + e), flesh(.7, 60 + 3 * k + e + u), n=8, rim=False)
        for lo, hi in (((u, 132, C - 4), (u + 26, 136, C + 4)), ((C - 4, 132, u), (C + 4, 136, u + 26))):
            b.box(lo, hi, fill("graphite", 1.2), down=Paint(lambda f: f.rect(0, 0, f.w, f.h, ember(6))), solid=False)
    # a desk with its screens at every gable, as in the lab
    for d, (x, z) in enumerate(((64, 135), (81, 14), (135, 80), (14, 65))):
        w, h = (15, 11) if d < 2 else (11, 15)
        b.box((x, F, z), (x + w, F + 9, z + h), white(.4), up=fill("graphite", 1))
        k = (x + 2, z + (8 if d == 1 else 2)) if d < 2 else (x + (8 if d == 3 else 2), z + 2)
        v = (11, 1) if d < 2 else (1, 11)
        scr = fill("graphite", 0) + at(1, 1, 9, 6, readout(d))
        b.box((k[0], F + 9, k[1]), (k[0] + v[0], F + 17, k[1] + v[1]), scr, only=(("north", "south") if d < 2 else ("east", "west")) + ("up",))
    specimen(b)
    # the scanner: a ring that travels up and down the specimen on four posts
    for x in (-27, 26):
        for z in (-27, 26):
            b.box((C + x, F, C + z), (C + x + 1, 131, C + z + 1), fill("stainless", .4), only=("north", "south", "east", "west"))
    r = m.part("scanner", anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=34, wave="tri"))
    y = F + 10
    vcyl(r, (C, C), 34, y, y + 5, white(.4) + box(0, 2, 300, 1, "damson", .6) + slots((0,) * 14 + (-1.2,), "v"), n=8)
    cone(r, (C, C), 30, 30, y, y + 5, None, n=8, inside=Paint(lambda f: [f.rect(0, 0, f.w, f.h, T("graphite", 1)), f.rect(0, 1, f.w, 3, ("cold", 6, 1))] and None))
    annulus(r, (C, C), 34, 30, y + 4, up=white(.5), n=8)
    annulus(r, (C, C), 34, 30, y, down=white(-.6), n=8)
    return m


# ==== beacon ==== from fp-beacon-a/relay.py
# Beacon A: a transportable microwave relay station. A steel equipment shelter
# stands on four screw jacks; a short bolted lattice tower on its roof carries two
# rings of shrouded drum antennas, one drum of each ring to every side. The four
# sides are one side turned, and nothing on the tower moves.

SIDES = ("south", "east", "north", "west")
FLAT = ("north", "south", "east", "west")
EYE = 48


def turned(side, lo, hi):
    """A box given for the south side, turned about the middle to another side."""
    k = SIDES.index(side)
    a, b = [(lo[0] - EYE, lo[2] - EYE), (hi[0] - EYE, hi[2] - EYE)]
    for _ in range(k):                                   # south to east to north to west
        a, b = (a[1], -a[0]), (b[1], -b[0])
    x, z = sorted((a[0], b[0])), sorted((a[1], b[1]))
    return (x[0] + EYE, lo[1], z[0] + EYE), (x[1] + EYE, hi[1], z[1] + EYE)


def antenna(p, side, y, r, near, depth):
    """A shrouded drum of twelve flats: rolled pale shroud, clamp bands, and a
    stretched membrane over the mouth. `near` is its back, from the tower's middle."""
    axis = "x" if side in ("east", "west") else "z"
    out = side in ("south", "east")
    a0, a1 = (EYE + near, EYE + near + depth) if out else (EYE - near - depth, EYE - near)
    h = round(r * math.tan(math.pi / 12))

    def tone(k):
        k = k if out else depth - 1 - k                  # 0 at the back
        return 1.5 if k == depth - 1 else -1.3 if k == depth - 3 else 1.2 if k == depth - 2 else -1.2 if k == 3 else -.2 if k < 3 else .8

    def lay(d):
        def fn(f):
            for j in range(f.h):
                for i in range(f.w):
                    if axis == "x":
                        k = depth - 1 - i if d == "north" else i
                    else:
                        k = j if d == "up" else depth - 1 - j if d == "down" else depth - 1 - i if d == "east" else i
                    f.set(i, j, T("white", tone(k)))
        return Paint(fn)
    for a in (0, 30, -30):
        rot = (axis, a, (a0, y, EYE) if axis == "x" else (EYE, y, a0))
        for dy, dq, fs in ((r, h, ("up", "down")), (h, r, ("south", "north") if axis == "x" else ("east", "west"))):
            lo, hi = ((a0, y - dy, EYE - dq), (a1, y + dy, EYE + dq)) if axis == "x" else ((EYE - dq, y - dy, a0), (EYE + dq, y + dy, a1))
            b = p.box(lo, hi, NOTHING, only=fs, solid=False, rot=rot, **{d: lay(d) for d in fs})
            b.facet, b.plain = "tb" if axis == "x" or dy != r else "lr", True

    def mouth(f):
        c = f.w / 2
        for j in range(f.h):
            for i in range(f.w):
                q = math.hypot(i + .5 - c, j + .5 - c)
                a = math.atan2(j + .5 - c, i + .5 - c) / math.tau * 12
                if q > r - 1.7:                          # clamp ring and its clips
                    f.set(i, j, T("stainless", -.9 if abs(a - round(a)) > .13 else .4))
                else:
                    f.set(i, j, T("white", 1.9 - (.8 if q > r - 3 else 0) - .5 * (j > c + r * .35)))

    def back(f):
        fill("white", -1.6)(f)
        c = f.w / 2
        for j in range(f.h):
            for i in range(f.w):
                if abs(i + .5 - c) < 1 or abs(j + .5 - c) < 1:
                    add(f, i, j, -1.2)
    other = SIDES[(SIDES.index(side) + 2) % 4]
    for name, paint, at in ((side, mouth, a1 - 1 if out else a0), (other, back, a0 if out else a1 - 1)):
        lo, hi = ((at, y - r, EYE - r), (at + 1, y + r, EYE + r)) if axis == "x" else ((EYE - r, y - r, at), (EYE + r, y + r, at + 1))
        p.box(lo, hi, None, solid=False, only=(name,), **{name: round_cap(Paint(paint), r, 12)}).facet = "lrtb"
    # an unseen core, so the tower and roof are shaded by the drum
    q = round(r * .7)
    lo, hi = ((a0 + 1, y - q, EYE - q), (a1 - 1, y + q, EYE + q)) if axis == "x" else ((EYE - q, y - q, a0 + 1), (EYE + q, y + q, a1 - 1))
    p.box(lo, hi, None)


def modules(x, y):
    """The module bay: four cards on edge in a caged rack, each with its lamps."""
    def fn(f):
        f.rect(x, y, 27, 20, T("stainless", -.8))
        f.rect(x + 1, y + 1, 25, 18, T("graphite", -1.5))
        for k in range(4):
            i = x + 2 + k * 6
            f.rect(i, y + 2, 5, 16, T("graphite", 1.8)), f.rect(i, y + 2, 1, 16, T("stainless", .2))
            f.rect(i + 1, y + 3, 3, 5, ("cold", (5, 6, 5, 4)[k], 1))
            f.rect(i + 2, y + 10, 1, 4, T("graphite", -1.6))
            f.set(i + 2, y + 16, ("go", 0, 1))
    return Paint(fn)


def cables(f):
    """Three black feeders side by side, clipped twice."""
    for j in range(f.h):
        for i in range(f.w):
            f.set(i, j, T("steel", .2) if j in (0, 1, 13) else T("rubber", (2.8, .8)[i % 3]) if f.w < 3 or i % 3 < 2 else None)


def wall():
    r = fill("radome", .5) + vseam(17, 48) + hseam(-4)
    return (r + door(2, 3, 14, 26, d=.4) + louvre(5, 7, 8, 6) + modules(20, 5) + shade(20, 25, 27, 1, .6)
            + text("RS4", 51, 4, "ink", 1) + text("6T", 51, 11, "ink", 1)
            + box(51, 19, 10, 7, "graphite", 0) + box(52, 20, 3, 3, "steel", .4) + box(57, 20, 3, 3, "steel", .4) + box(52, 24, 8, 1, "graphite", 2))


def roof_beacon(f):
    fill("graphite", 1.2)(f)
    for j in range(f.h):
        for i in range(f.w):
            e = min(i, j, f.w - 1 - i, f.h - 1 - j)
            if e < 2:
                f.set(i, j, T("radome", .9 if e == 0 else .5))
            elif e == 2:
                f.set(i, j, T("graphite", -1))
            elif abs(i - f.w / 2 + .5) < 8 or abs(j - f.h / 2 + .5) < 8:         # tread to each side
                add(f, i, j, .5 if (i + j) % 3 == 0 else -.2)


def beacon():
    m = Model("beacon", (3, 3), "none", res=32, contact=0, pose={"work": .3})
    b = m.part("body")
    gr = fill("graphite", 1)
    # four screw jacks, clamped to the shelter's corners
    for x in (8, 88):
        for z in (8, 88):
            b.box((x - 7, 0, z - 7), (x + 7, 2, z + 7), fill("char", .3), up=fill("char", .7) + bolts(y=1, pitch=10) + bolts(y=-2, pitch=10))
            b.box((x - 2, 2, z - 2), (x + 2, 9, z + 2), None, side=fill("stainless", .4) + Paint(lambda f: [add(f, i, j, -1.8) for j in range(0, f.h, 2) for i in range(f.w)] and None), only=FLAT)
            b.box((x - 3, 9, z - 3), (x + 3, 38, z + 3), brushed(-.3) + hazard(0, -1, 6, 6, 3) + hseam(5), up=fill("graphite", 1.6), down=gr)
            cx, cz = (x + 5 if x < 48 else x - 5), (z + 5 if z < 48 else z - 5)
            for y in (14, 29):
                b.box((cx - 6, y, cz - 6), (cx + 6, y + 4, cz + 6), gr, only=("up", *FLAT))
    # skid and shelter
    skid(b, (14, 14), (82, 82), 8, 7, "graphite", ns=pocket(12, -23, y=1, h=4), ew=pocket(12, -23, y=1, h=4), d=.8)
    b.box((14, 15, 14), (82, 45, 82), wall(), only=FLAT)
    b.box((12, 45, 12), (84, 49, 84), None, side=fill("radome", .8) + light(4, 2, 64, 1, "cold", 6), up=Paint(roof_beacon), down=fill("graphite", 0))
    for s in SIDES:                                       # feeder cables, from the entry plate to the ground
        lo, hi = turned(s, (65, 0, 82), (73, 24, 84))
        b.box(lo, hi, Paint(cables), solid=False, only=FLAT[:2] if s in FLAT[:2] else FLAT[2:]).clean = True
        b.box((lo[0], 23, lo[2]), (hi[0], 24, hi[2]), None, up=fill("graphite", 2), solid=False)
    for x, z in ((17, 17), (77, 17), (17, 77), (77, 77)):
        lug(b, x + 1, 49, z, "x", "stainless", 0, 8)
    # cooling fans in the roof corners
    for k, (x, z) in enumerate(((27, 27), (69, 27), (69, 69), (27, 69))):
        b.box((x - 7, 49, z - 7), (x + 7, 53, z + 7), fill("radome", .2), side=fill("radome", .2) + louvre(1, 1, 12, 3), up=fill("ink", 0) + frame("radome", .6, 1))
        q = m.part("fan%d" % k, anim=anim("spin", (x, 0, z), (0, 1, 0), "work", scale=90))
        q.box((x - 6, 53, z - 6), (x + 6, 54, z + 6), None, up=fan("stainless", -.8, 5), solid=False)
    # tower: four legs, laced panels, a flange where its two sections bolt together
    for x in (37, 56):
        for z in (37, 56):
            b.box((x, 49, z), (x + 3, 123, z + 3), fill("galv", 1.5), only=FLAT)
    lace = lattice("galv", 1.5, 18, 1.5)
    for k in (38, 57):
        b.box((40, 49, k), (56, 123, k + 1), lace, only=("north", "south"), solid=False)
        b.box((k, 49, 40), (k + 1, 123, 56), lace, only=("east", "west"), solid=False)
    b.box((35, 49, 35), (61, 51, 61), gr, up=gr)
    b.box((35, 83, 35), (61, 86, 61), fill("galv", .8) + bolts(y=0, pitch=5), up=grate(), down=fill("char", -.5))
    b.box((45, 49, 45), (51, 123, 51), None, side=Paint(lambda f: [f.set(i, j, T("rubber", (1.8, .2)[i % 2] + 1.2 * (j % 16 == 0))) for j in range(f.h) for i in range(f.w)] and None), only=FLAT)
    for s in SIDES:
        for y, r, n, d in ((66, 15, 16, 16), (103, 11, 15, 12)):
            lo, hi = turned(s, (45, y - 3, 52), (51, y + 3, EYE + n))
            b.box(lo, hi, gr, only=("up", "down", *FLAT))
            antenna(b, s, y, r, n, d)
    # head plate, spike and obstruction lamp
    b.box((35, 123, 35), (61, 127, 61), fill("radome", .8), side=fill("radome", .8) + light(3, 2, 20, 1, "cold", 6), up=grate() + frame("radome", 1, 3) + box(8, 8, 10, 10, "radome", .8), down=gr)
    b.box((44, 127, 44), (52, 130, 52), brushed(-.2, "h"), up=gr)
    b.box((47, 130, 47), (49, 137, 49), fill("galv", .4), only=FLAT)
    lamp(b, (46, 137, 46), (50, 140, 50), "red", 0)
    return m


MODELS = {
    "lab": lab,
    "biolab": biolab,
    "beacon": beacon,
}
