"""Fluid wagon: a steel pressure barrel lying in the approved train's sawn bar.

The bar is cut open above its crease. What stays is the red cradle, the sawn hoop
at each end and the bar's top edge, now a walkway; the barrel lies where the ore
would. Chassis, section, cut and helpers are the approved wagon's (fp-loco-b)."""
import math
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "fp-loco-b"))
from kit import Model, anim                                      # noqa: E402
from kit.paint import Paint                                      # noqa: E402
from painters import _G, T, bolts, box, fill, frame, h01, ladder, noise, rail, shade, text      # noqa: E402
from shapes import FACES, _cross, hcyl, vcyl                  # noqa: E402
from train import LOW, MIDL, W0, W1, WT, band, chassis, coat, cut, dark, edge, face, flank, flat, obox, plate, red, section      # noqa: E402

MID = 96                                                         # the middle: hatch, gauge, valve and flange stand in one line
CY, R, FACET = 43.5, 22.5, 9                                     # the barrel: axis height, radius to a flat, a flat's width
B0, B1 = 16, 180                                                 # its straight part
DISH = ((0, R), (3, 19), (6, 10))                                # its ends: (how far out, radius)
TAN = math.tan(math.pi / 16)


# ---- the barrel ---------------------------------------------------------------------
MARK = {(4 * k + i, j) for k, c in enumerate("T08") for j, r in enumerate(_G[c]) for i, v in enumerate(r) if v == "#"}      # upright from both sides


def skin(z, s, side):
    """The barrel's sheet: z along it, s round it from the crown, in px."""
    i, j, a = math.floor(z), math.floor(abs(s)), abs(s)
    if (math.floor(z - 73 if side < 0 else 84 - z), j - 26) in MARK:
        return "ink", .2 * h01(i, j, 5)
    d = -.15 + .18 * (noise(z, s, 31, 3) - .5)
    q = (z - B0) % 41                                         # four rolled strakes, welded
    if q < 1:
        return "alu", d - 1.2
    if q < 2:
        return "alu", d + .7
    for c in (49, 147):                                          # the two straps that hold it down
        if abs(z - c) < 3:
            return "char", .5 - (1.2 if abs(z - c) > 2 else 0) + (1.2 if j % 6 == 2 and abs(z - c) < 1 else 0)
    n = 9 + 26 * h01(i, 1, 6)                                    # runs from the hatch, few and thin
    if abs(z - MID) < 13 and h01(i, 2, 6) > .45 and 9 < a < n:
        d -= 1.3 * (1 - (a - 9) / (n - 9))
    return "alu", d - .6 * max(0, (a - 30) / 8)


def barrel(b):
    """Nine flats of a sixteen-sided barrel; the rest is out of sight in the cradle.
    Each is a level strip turned about z alone, so every joint closes exactly."""
    for k in range(-4, 5):
        p, w = k * math.pi / 8, FACET if k else FACET + 1

        def fn(f, p=p, side=-1 if k < 0 else 1):
            for j in range(f.h):
                for i in range(f.w):
                    f.set(i, j, T(*skin(B0 + j + .5, p * R + i + .5 - f.w / 2, side)))
        rot = None
        if k:                                                    # the pivot that brings the strip's middle home
            c, s, x, y = math.cos(p), math.sin(p), 27 + w / 2, 66
            X, Y = 32 + R * s - (c * x + s * y), CY + R * c - (c * y - s * x)
            h = 2 * (1 - c)                                      # determinant of (1 - turn)
            rot = "z", -math.degrees(p), (round(((1 - c) * X + s * Y) / h, 5), round(((1 - c) * Y - s * X) / h, 5), B0)
        b.box((27, 65, B0), (27 + w, 66, B1), None, up=Paint(fn), solid=False, rot=rot).clean = True
        b.boxes[-1].facet = "lr"
    b.box((16, 40, B0), (48, 62, B1), None)                      # unseen solid, so that neighbours are shaded by it
    for z, e in ((B0, -1), (B1, 1)):
        for (o0, r0), (o1, r1) in zip(DISH, DISH[1:]):
            for k in range(-4, 5):
                gore(b, k * math.pi / 8, z + e * o0, r0, z + e * o1, r1, e)
        o, r = DISH[-1]

        def cap(f, r=r):
            for j in range(f.h):
                for i in range(f.w):
                    x, y = i + .5 - f.w / 2, 10 - j
                    if max(x * math.sin(k * math.pi / 8) + y * math.cos(k * math.pi / 8) for k in range(16)) < r + .5:
                        f.set(i, j, T("alu", -.5))
            f.rect(6, 4, 10, 6, T("char", -.2)), f.rect(7, 5, 8, 1, T("stencil", -.6)), f.rect(7, 7, 6, 1, T("stencil", -.9))      # maker's plate
        z += e * o
        b.box((21, 40, min(z, z - e)), (43, 54, max(z, z - e)), None, solid=False, **{"south" if e > 0 else "north": Paint(cap)}).raw = True


def gore(b, p, za, ra, zb, rb, e):
    """One flat of a dished end, from radius ra at za to rb at zb."""
    q = (math.sin(p), math.cos(p), 0)
    dr, dz = ra - rb, abs(zb - za)
    L = math.hypot(dr, dz)
    n = (q[0] * dz / L, q[1] * dz / L, e * dr / L)
    u = (q[0] * dr / L, q[1] * dr / L, -e * dz / L)
    rm = (ra + rb) / 2
    got = 1 if n[1] >= max(abs(n[0]), abs(n[2])) - 1e-6 else .8 if abs(n[2]) >= abs(n[0]) - 1e-6 else .6
    d = math.log((n[0] ** 2 * .6 + n[2] ** 2 * .8 + n[1] ** 2) / got) / math.log(1.24) - .5     # lit for its true angle
    C = tuple(c - .5 * k for c, k in zip((32 + q[0] * rm, CY + q[1] * rm, (za + zb) / 2), n))

    def fn(f):
        for j in range(f.h):
            half_ = (rb + (f.h - j - .5) / f.h * dr) * TAN + .55
            for i in range(f.w):
                if abs(i + .5 - f.w / 2) <= half_:
                    f.set(i, j, T("alu", d))
    obox(b, C, _cross(u, n), u, math.ceil(2 * ra * TAN + .4), round(L + .4), 1, None, south=Paint(fn)).raw = True


# ---- on it --------------------------------------------------------------------------
def wheel(m="steel", d=0):
    """A valve handwheel seen square on, nine across."""
    def fn(f):
        c = f.w / 2
        for y in range(f.h):
            for x in range(f.w):
                a, e = x + .5 - c, y + .5 - c
                r = math.hypot(a, e)
                f.set(x, y, T(m, d + (.5 if e < 0 else -.3)) if c - 1.5 < r < c + .1 else T(m, d - .6) if r < 1.6 or (min(abs(a), abs(e)) < .6 and r < c) else None)
    return Paint(fn)


def top_gear(b):
    """The manway in the middle; the vapour valve and a relief valve beside it."""
    lid = fill("steel", -.4) + frame("steel", -.8, 1) + Paint(studs) + box(None, None, 8, 2, "char", .3) + box(None, None, 8, 1, "steel", 1)
    vcyl(b, (32, MID), 9, 62, 70, fill("steel", -.9) + shade(0, 3, 200, 1, -1.4) + bolts(y=1, pitch=4), lid, n=8)
    b.box((28, 64, 116), (36, 69, 124), dark(.2), up=dark(.4) + frame("char", .8, 1), only=FACES)
    b.box((31, 69, 119), (33, 73, 121), fill("steel", -.4), only=FACES[1:])
    b.box((28, 73, 116), (37, 74, 125), None, up=wheel("steel", .2), down=wheel("steel", -.8), solid=False).facet = "lrtb"
    b.box((30, 64, 72), (34, 72, 76), fill("steel", -.5) + shade(0, 3, 9, 1, -1.4), up=fill("steel", .1) + box(1, 1, 2, 2, "ink", 0), only=FACES)


def studs(f):
    """The nuts of the lid, one to each corner and side."""
    for k in range(8):
        a = math.pi * (k + .5) / 4
        f.set(int(f.w / 2 + 7.2 * math.cos(a)), int(f.h / 2 + 7.2 * math.sin(a)), T("steel", 1.2))


def filling(b):
    """Down from the barrel, through the sill, out to a flange each side where a
    pump meets it. The valve chest beside it shuts both."""
    fl = fill("steel", -.2) + Paint(ring)
    for s in (-1, 1):
        x = 32 + s * 20
        vcyl(b, (x, MID), 5, 9, 23, fill("alu", -.6) + shade(0, 0, 99, 2, -.8), n=8)
        hcyl(b, "x", (13, MID), 5, *sorted((x + s * 2, 32 + s * 26)), lambda q: ("alu", -.5), n=8)
        hcyl(b, "x", (13, MID), 7, *sorted((32 + s * 26, 32 + s * 28)), lambda q: ("steel", -.9), (None, fl) if s > 0 else (fl, None), n=8)
        x = 32 + s * 22
        b.box((min(x, x + s), 11, 107), (max(x, x + s), 20, 116), None, only=("east", "west"), east=wheel("steel", .3), west=wheel("steel", .3), solid=False).facet = "lrtb"
    chest = dark(.2) + frame("char", .7, 1) + bolts(y=2, pitch=4)
    b.box((12, 12, 104), (52, 23, 119), chest, only=("north", "south", "east", "west"))


def ring(f):
    """A flange face: eight studs round a dark bore."""
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            r = math.hypot(x + .5 - c, y + .5 - c)
            if r < 3.8:
                f.set(x, y, T("ink", 0) if r < 2.9 else T("steel", .9))
    for k in range(8):
        a = math.pi * (k + .5) / 4
        f.set(int(c + 5.3 * math.cos(a)), int(c + 5.3 * math.sin(a)), T("char", -.5))


def gauge(m, b, s):
    """Level gauge in the plane of the bar's side. The strip is the liquid: plain
    grey, for the game to tint; it slides up out of the cover as the tank fills."""
    z0, z1 = MID - 7, MID + 7
    plate(b, s, MIDL, WT, z0 + 1, z1 - 1, 8, 20, 1, fill("ink", 0)).raw = True

    def case(f):
        frame("steel", -.2, 1)(f)
        f.rect(1, 1, 12, 19, T("char", .6))
        f.rect(3, 1, 8, 9, None)
        for y in range(1, 10, 2):
            f.set(2, y, T("stencil", .3)), f.set(11, y, T("stencil", .3))
        f.rect(2, 12, 10, 1, T("steel", -.3))
        for x, y in ((2, 18), (11, 18), (2, 14), (11, 14)):
            f.set(x, y, T("steel", .6))
    plate(b, s, MIDL, WT, z0, z1, 0, 20, 3, Paint(case), d=1, only=("south", "east", "west"), east=dark(.2), west=dark(.2)).clean = True
    dx, dy = s * (WT[0] - MIDL[0]), WT[1] - MIDL[1]
    L = math.hypot(dx, dy)
    g = m.part("fluid_" + ("e" if s > 0 else "w"), anim=anim("slide", (0, 0, 0), (dx / L, dy / L, 0), "progress", scale=9))
    glint = Paint(lambda f: [f.set(x, y, T("fluid", .9 if x == 1 else -.5 if x == f.w - 1 else .1)) for y in range(f.h) for x in range(f.w)] and None)
    plate(g, s, MIDL, WT, MID - 4, MID + 4, 1, 10, 2, glint).raw = True


# ---- the wagon ----------------------------------------------------------------------
def wagon():
    m = Model("fluid-wagon", (2, 6), "none", res=32, contact=0, overhang=True, pose={"progress": .7})
    b = m.part("body")
    chassis(m, b)
    y, h = round(WT[1]), round(WT[0])

    def lower(S):
        return coat(S, -.5, 5, True) + shade(0, 0, 400, 1, .7) + text("26T", S(84, 11), 7)
    for s in (-1, 1):
        flank(b, s, LOW, MIDL, W0, W1, lower).clean = True
        for i in range(1, 7):                                    # the ore wagon's ribs, on the cradle; two of them go on up to the walkway
            z = W0 + (W1 - W0) * i / 7 - 2
            band(b, s, LOW, MIDL, z, 1, 4, 2, .8, red(0), grow=0, only=("south", "east", "west")).clean = True
            if i in (2, 5):
                band(b, s, MIDL, WT, z, 1, 5, 2, .8, red(0) + bolts(x=2, pitch=7), grow=0, only=("south", "north", "east", "west")).clean = True
        x = 32 + s * 28
        b.box((min(x, x - s * 5), 40, round(cut(W0, 41)) + 4), (max(x, x - s * 5), 42, round(cut(W1, 41)) - 4), red(0), up=flat(0, s) + bolts(x=2, pitch=9), only=("up", "east" if s > 0 else "west"))
        x = 32 + s * h
        walk = dark(.2) + Paint(lambda f, s=s: [f.set(i, j, T("railred", .1)) for j in range(f.h) for i in ((0,) if s < 0 else (f.w - 1,))] and None)
        b.box((min(x + s, x - s * 4), y - 2, round(cut(W0, y)) + 4), (max(x + s, x - s * 4), y + 1, round(cut(W1, y)) - 4), red(0), up=walk, only=("up", "east", "west"))
        gauge(m, b, s)
        plate(b, s, MIDL, WT, 113, 122, 0, 20, 2, ladder("steel", -.4)).clean = True
        plate(b, s, LOW, MIDL, 113, 122, 0, 17, 2, ladder("steel", -.5)).clean = True
        b.box((min(x, x + s), y + 1, 70), (max(x, x + s), y + 12, 128), rail("steel", -.4), only=("east", "west"), solid=False)
    b.box((8, 39, round(cut(W0, 40)) + 2), (56, 40, round(cut(W1, 40)) - 2), None, up=dark(-.8))
    for z, back in ((W0, 1), (W1, -1)):
        for s in (-1, 1):
            band(b, s, LOW, MIDL, z, back, 4, 4, 1.0, edge(), only=("south", "north", "east", "west")).clean = True
            band(b, s, MIDL, WT, z, back, 4, 4, 1.0, edge(), only=("south", "north", "east", "west")).clean = True
    for z, ld in ((W0, True), (W1, False)):
        a = round(cut(z, y)) - (0 if ld else 4)
        b.box((32 - h, y - 3, a), (32 + h, y + 1, a + 4), edge(.3)).clean = True
        shield = section(flat(-.2, 7) + bolts(y=2, pitch=6, start=5) + shade(0, 0, 99, 1, .8), 25, 43)
        face(b, z, 25, 43, 4, 60, -2, None, lead=ld, only=("south", "north", "up"), south=shield, north=section(red(-.8), 25, 43), up=red(.3)).clean = True
    barrel(b), top_gear(b), filling(b)
    return m


def models():
    return [wagon()]
