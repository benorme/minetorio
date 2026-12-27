"""Train B: a modern wide-cab heavy-haul road diesel and a riveted gondola to
match. Freight red over black running gear, one cream line from the nose to the
last wagon. The locomotive faces north."""
import math
import painters
import palette
from kit import Model, anim
from kit.paint import Paint
from painters import (T, bolts, box, chequer, door, fan, fill, frame, hazard, hseam, light, louvre, pocket,
                      ribs, run, shade, slots, smudge, text, vseam)
from shapes import _cross, _dot, bar, handrail, hcyl, ladder_at, lug, sheet, vcyl

PAINTS = {"railred": "#7e2620"}
painters.PALETTE = palette.make(PAINTS)                          # the painters look tones up here
painters.PAINT.add("railred")                                    # so it weathers as the other paints do

RAIL, TOP = (18, 43), 11                                         # Field Plant's track: west edge of each rail head, rail top
DECK = 35                                                        # floor of both vehicles
LINE = 40                                                        # the cream line, its lower edge


def red(d=.1):
    return fill("railred", d)


# ---- plates at any angle -----------------------------------------------------------
def poly(b, pts, out, paint):
    """A flat convex plate through points in space, facing `out`."""
    n = [0, 0, 0]
    for p, q in zip(pts, pts[1:] + pts[:1]):
        c = _cross(p, q)
        n = [n[k] + c[k] for k in range(3)]
    l = math.sqrt(_dot(n, n)) * (1 if _dot(n, out) > 0 else -1)
    n = tuple(k / l for k in n)
    t = (1, 0, 0) if abs(n[1]) > .999 else _cross((0, 1, 0), n)
    l = math.sqrt(_dot(t, t))
    t = tuple(k / l for k in t)
    u = _cross(n, t)
    P = [(_dot(p, t), _dot(p, u)) for p in pts]
    a0, a1, b0, b1 = min(p[0] for p in P), max(p[0] for p in P), min(p[1] for p in P), max(p[1] for p in P)
    w, h = max(1, math.ceil(a1 - a0 - .05)), max(1, math.ceil(b1 - b0 - .05))
    ca, cb, k = (a0 + a1) / 2, (b0 + b1) / 2, _dot(pts[0], n)
    area = sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(P, P[1:] + P[:1]))
    if area < 0:
        P = P[::-1]

    def cut(f):
        paint(f)
        for y in range(f.h):
            for x in range(f.w):
                s, v = ca + x + .5 - f.w / 2, cb + f.h / 2 - y - .5
                for (px, py), (qx, qy) in zip(P, P[1:] + P[:1]):
                    e = math.hypot(qx - px, qy - py)
                    if e and ((qx - px) * (v - py) - (qy - py) * (s - px)) / e < -.55:
                        f.set(x, y, None)
                        break
    return sheet(b, [t[i] * ca + u[i] * cb + n[i] * (k - .5) for i in range(3)], t, u, w, h, Paint(cut))


def flank(b, side, x, prof, paint):
    """A side plate in the plane x, cut to a (z, y) outline. `paint(at)` builds the
    paint; at(z0, z1) is where that length of the vehicle starts on this face."""
    z0, z1 = math.floor(min(p[0] for p in prof)), math.ceil(max(p[0] for p in prof))
    y0, y1 = math.floor(min(p[1] for p in prof)), math.ceil(max(p[1] for p in prof))
    p = paint(lambda a, c: a - z0 if side == "west" else z1 - c)
    legs = list(zip(prof, prof[1:] + prof[:1]))

    def keep(z, y):
        """Inside the outline, or within half a texel of it."""
        odd = False
        for (z_, y_), (w, v) in legs:
            if (y_ > y) != (v > y) and z < z_ + (y - y_) * (w - z_) / (v - y_):
                odd = not odd
            q = max(0, min(1, ((z - z_) * (w - z_) + (y - y_) * (v - y_)) / ((w - z_) ** 2 + (v - y_) ** 2)))
            if math.hypot(z - z_ - q * (w - z_), y - y_ - q * (v - y_)) < .5:
                return True
        return odd

    def cut(f):
        p(f)
        for j in range(f.h):
            for i in range(f.w):
                if not keep(z0 + i + .5 if side == "west" else z1 - i - .5, y1 - j - .5):
                    f.set(i, j, None)
    lo, hi = (x, x + 1) if side == "west" else (x - 1, x)
    q = b.box((lo, y0, z0), (hi, y1, z1), None, solid=False, **{side: Paint(cut)})
    q.facet = "lrtb"
    return q


def both(b, x, prof, paint):
    flank(b, "west", x, prof, paint), flank(b, "east", 64 - x, prof, paint)


def pod(b, sec, z0, z1, rake0, rake1, side, under, shoulder, top, front, rear):
    """A casing proud of the hood. `sec` is its west half, four (x, y) from the
    bottom up; the ends lean in by rake0 and rake1 over its height."""
    (ax, ay), (bx, by), (cx, cy), (dx, dy) = sec
    f = lambda y: z0 + rake0 * (y - ay) / (dy - ay)              # noqa: E731
    r = lambda y: z1 - rake1 * (y - ay) / (dy - ay)              # noqa: E731
    both(b, bx, [(f(by), by), (f(cy), cy), (r(cy), cy), (r(by), by)], side)
    for m, s in ((lambda x: x, -1), (lambda x: 64 - x, 1)):
        poly(b, [(m(ax), ay, f(ay)), (m(bx), by, f(by)), (m(bx), by, r(by)), (m(ax), ay, r(ay))], (s, -1, 0), under)
        poly(b, [(m(cx), cy, f(cy)), (m(dx), dy, f(dy)), (m(dx), dy, r(dy)), (m(cx), cy, r(cy))], (s, 1, 0), shoulder)
    b.box((dx, dy - 1, round(f(dy))), (64 - dx, dy, round(r(dy))), None, up=top)
    ring = [(x, y) for x, y in sec] + [(64 - x, y) for x, y in sec[::-1]]
    poly(b, [(x, y, f(y)) for x, y in ring], (0, .3, -1), front)
    poly(b, [(x, y, r(y)) for x, y in ring], (0, .3, 1), rear)
    for (x0, y0), (x1, y1) in zip(sec, sec[1:]):                 # unseen solid, for the shading
        x = max(x0, x1) + 1
        b.box((x, y0, math.ceil(f(y1)) + 1), (64 - x, min(y1, dy - 1), math.floor(r(y1)) - 1), None)


# ---- surfaces ----------------------------------------------------------------------
def band(y0, h=3):
    """The cream line, by height above the foot of the face."""
    return Paint(lambda f: [f.set(x, f.h - 1 - y0 - j, T("cream", .1)) for j in range(h) for x in range(f.w)] and None)


def pane(x, y, w, h):
    """Black glass in a rubber seal, sky at the top and one raking light."""
    def fn(f):
        f.rect(x - 1, y - 1, w + 2, h + 2, T("rubber", -.5))
        for j in range(h):
            for i in range(w):
                r = (i + j) % 34
                f.set(x + i, y + j, ("glass", 1 + (j < h * .35) + (1 if 9 <= r < 14 or 16 <= r < 18 else 0)))
    return Paint(fn)


def grille(x, y, w, h, m="char", d=0):
    """A radiator or brake-grid screen: fine upright bars over dark, a few stays."""
    def fn(f):
        for j in range(h):
            for i in range(w):
                e = i in (0, w - 1) or j in (0, h - 1)
                f.set(x + i, y + j, T(m, d + (.5 if e else -.1 if i % 12 == 0 else (-1.9, -.5)[i % 2] + (.4 if j % 4 == 0 else 0))))
    return Paint(fn)


def wheel(r):
    def fn(f):
        c = f.w / 2
        for y in range(f.h):
            for x in range(f.w):
                q = math.hypot(x + .5 - c, y + .5 - c)
                f.set(x, y, None if q > c + .1 else T("steel", 1.1) if q > c - 1.5 else T("char", -1) if q > c - 2.6 else T("iron", .2) if q > 2.4 else T("steel", 0))
    return Paint(fn)


def axle(m, name, z, r):
    y = TOP + r
    a = m.part(name, anim=anim("spin", (32, y, z), (1, 0, 0), "travel", scale=-360))
    for x in RAIL:
        a.box((x, y - r, z - r), (x + 3, y + r, z + r), None, east=Paint(wheel(r)), west=Paint(wheel(r)), solid=False).facet = "lrtb"
    q = round(r * .7)
    for x in RAIL:                                               # tread, so a wheel has thickness end on
        a.box((x, y - r, z - 3), (x + 3, y + r, z + 3), None, up=fill("steel", .4), down=fill("steel", .4), north=fill("steel", -.3), south=fill("steel", -.3), solid=False).facet = "lrtb"
        a.box((x, y - q, z - q), (x + 3, y + q, z + q), None, north=fill("steel", 0), south=fill("steel", 0), solid=False).facet = "lrtb"
    a.box((21, y - 2, z - 2), (43, y + 2, z + 2), fill("steel", -1.6), only=("up", "north", "south"))


def bogie(m, b, name, zs, r, top):
    """Cast side frames: a beam sprung on every axle box."""
    z0, z1, y = zs[0] - r - 2, zs[-1] + r + 2, TOP + r
    for z in zs:
        axle(m, "%s%d" % (name, zs.index(z)), z, r)
    for x0, x1, s in ((10, 15, "west"), (49, 54, "east")):
        b.box((x0, y + 1, z0), (x1, top, z1), fill("char", .3), **{s: fill("char", .3) + shade(0, 0, 200, 1, .8) + bolts(y=2, pitch=6) + shade(0, -2, 200, 2, -.6)})
        for z in zs:
            b.box((x0 - 1, y - 4, z - 4), (x1, y + 4, z + 4), fill("iron", .7), **{s: fill("iron", .7) + shade(0, 0, 8, 1, .7) + box(2, 2, 4, 4, "steel", .3) + box(3, 3, 2, 2, "char", 0)})
        for p, q in zip(zs, zs[1:]):
            c, h = (p + q) // 2, min(5, (q - p) // 2 - 5)
            b.box((x0, y - 4, c - h), (x1 - 1, y + 1, c + h), fill("steel", -1.2) + slots((.9, -1.5)))


def coupler(b, z, s):
    """A cast knuckle reaching half way to the next vehicle, and the brake hose."""
    lo = lambda a, c: (min(z + s * a, z + s * c), max(z + s * a, z + s * c))     # noqa: E731
    a, c = lo(0, 6)
    b.box((29, 23, a), (35, 29, c), fill("iron", .3))
    a, c = lo(5, 10)
    b.box((27, 21, a), (37, 31, c), fill("iron", .6) + bolts(y=1, pitch=6), up=fill("iron", .9))
    a, c = lo(0, 3)
    b.box((19, 17, a), (21, 28, c), fill("rubber", 1.2))


# ---- locomotive --------------------------------------------------------------------
def loco():
    m = Model("locomotive", (2, 6), "none", res=32, contact=0, overhang=True, pose={"work": .3})
    b = m.part("body")
    Z0, Z1 = -6, 198
    bogie(m, b, "axle_a", (22, 42, 62), 9, 28), bogie(m, b, "axle_b", (130, 150, 170), 9, 28)
    # frame: one deep sill from end to end, cream along its top edge
    sill = fill("char", 0) + shade(0, 1, 210, 1, .8) + box(0, 0, 210, 1, "cream", .1) + shade(0, -1, 210, 1, -.8)
    b.box((6, 28, Z0 + 4), (58, DECK, Z1 - 4), fill("char", 0), up=fill("char", .1) + chequer(), down=fill("char", -1.4),
          side=sill + pocket(64, 122, y=2, w=10, h=3))
    # fuel tank low between the bogies
    t = fill("char", .5) + shade(0, 0, 60, 1, .8) + vseam(14, 28) + text("DIESEL", 10, 5) + run(33, 1, 9, "oil")
    b.box((9, 16, 75), (55, 28, 117), fill("char", .4), east=t, west=t, up=None)
    b.box((13, 12, 77), (51, 16, 115), fill("char", -.5), up=None)
    # pilots: striped beam, plough, steps in the corners
    for z, s, d in ((Z0, -1, "north"), (Z1, 1, "south")):
        a, c = (z, z + 4) if s < 0 else (z - 4, z)
        b.box((8, 21, a), (56, DECK, c), fill("char", .1), up=fill("char", .3) + chequer(),
              **{d: red() + box(0, -1, 48, 6, "ink", 0) + hazard(0, -1, 48, 6, 5) + box(17, 1, 14, 13, "char", -1) + box(0, 0, 48, 1, "cream", .1)})
        coupler(b, z, s)
        q = (z + 4, z + 14) if s < 0 else (z - 14, z - 4)        # sand boxes behind the pilot
        b.box((10, 18, q[0]), (54, 28, q[1]), fill("char", .2), only=("east", "west", "north", "south", "down"), east=fill("char", .3) + door(1, 1, 8, 8, False), west=fill("char", .3) + door(1, 1, 8, 8, False))
        for x, o in ((5, 1), (56, -1)):                          # corner steps
            q, w = (z + 1, z + 11) if s < 0 else (z - 11, z - 1)
            for y in (14, 21):
                b.box((x, y, q), (x + 3, y + 1, w), fill("char", 1))
            for e in (q, w - 1):
                b.box((x, 14, e), (x + 3, DECK, e + 1), fill("char", .8), only=("east", "west", "north", "south"))
    blade = fill("char", .4) + slots((0, 0, 0, 0, 0, -.5), "v") + shade(0, 0, 30, 1, 1) + shade(0, -1, 30, 1, 1.4)
    for x, s in ((8, -1), (56, 1)):
        poly(b, [(32, 12, -9), (x, 12, -6), (x, 22, -4), (32, 22, -7)], (s * .3, .2, -1), blade)

    # cab: one casting-like shell, nose, screen and roof in a single line
    skin = red()
    nose = red(.15) + band(LINE - DECK)
    poly(b, [(20, DECK, 2), (44, DECK, 2), (44, 46, 2), (20, 46, 2)], (0, 0, -1), nose + door(7, 1, 10, 9, False))
    for x0, x1, s in ((20, 7, -1), (44, 57, 1)):
        poly(b, [(x0, DECK, 2), (x1, DECK, 12), (x1, 52, 12), (x0, 46, 2)], (s, 0, -1), nose)
    poly(b, [(20, 46, 2), (44, 46, 2), (57, 52, 12), (57, 58, 22), (7, 58, 22), (7, 52, 12)], (0, 1, -.5),
         red(.2)+ vseam(12, 37))
    for x, s in ((20, -1), (44, 1)):                             # rolled edges down both sides of the nose and screen
        k = [(x, 46, 2), (x + 13 * s, 52, 12), (x + 13 * s, 58, 22), (x + 13 * s, 75, 32.4)]
        for p, q in zip(k, k[1:]):
            bar(b, p, q, red(.5), 2)
    b.box((24, 45, 3), (40, 52, 14), red(.2), north=fill("ink", 0) + light(1, 1, 6, 5, "sodium", 1) + light(9, 1, 6, 5, "sodium", 1) + light(3, 2, 2, 3, "sodium", 2) + light(11, 2, 2, 3, "sodium", 2),
          up=red(.4), only=("north", "up", "east", "west"))
    poly(b, [(7, 58, 22), (57, 58, 22), (57, 76, 33), (7, 76, 33)], (0, .5, -1), red(.1) + pane(4, 4, 20, 14) + pane(26, 4, 20, 14))
    vis = red(.3) + box(8, 1, 9, 6, "ink", 0) + box(-8, 1, 9, 6, "ink", 0) + text("07", 9, 1, d=.8) + text("07", -16, 1, d=.8)
    poly(b, [(7, 76, 33), (57, 76, 33), (49, 80, 39), (15, 80, 39)], (0, 1, -1), vis)

    def cab(at):
        def go(f):
            for q in (skin, band(LINE - DECK), door(at(56, 70), 9, 14, 31, True), pane(at(59, 67), 13, 8, 11), pane(at(35, 53), 13, 18, 12),
                      pane(at(26, 32), 19, 6, 6), text("07", at(38, 45), 27), text("128T", at(17, 32), 27, d=-.3), run(at(34, 35), 26, 9)):
                q(f)
        return Paint(go)
    both(b, 7, [(12, DECK), (12, 52), (22, 58), (33, 76), (74, 76), (74, DECK)], cab)
    ring = [(7, DECK), (7, 76), (15, 80)]
    poly(b, [(x, y, 74) for x, y in ring + [(64 - x, y) for x, y in ring[::-1]]], (0, 0, 1), red())
    for x0, x1, s in ((7, 15, -1), (57, 49, 1)):
        poly(b, [(x0, 76, 33), (x1, 80, 39), (x1, 80, 74), (x0, 76, 74)], (s, 2, 0), red(.25))
    b.box((15, 79, 39), (49, 80, 74), None, up=red(.2) + hseam(17) + bolts(x=1, pitch=5) + bolts(x=-2, pitch=5))
    b.box((20, 80, 52), (44, 84, 68), fill("char", .5), side=fill("char", .4) + louvre(2, 1, 20, 3), up=fill("char", .6) + louvre(4, 4, 16, 9))  # air conditioner
    b.box((8, DECK, 13), (56, 51, 74), None), b.box((8, 51, 24), (56, 57, 74), None), b.box((8, 57, 30), (56, 75, 74), None), b.box((15, 75, 40), (49, 79, 74), None)

    # long hood, lower than the cab, shoulders to a flat top
    def hood(at):
        def go(f):
            q = [red(), band(LINE - DECK)]
            for k, z in enumerate(range(80, 186, 13)):
                q.append(door(at(z, z + 12), 7, 12, 23, False))
                q.append(box(at(z + 5, z + 7), 20, 2, 1, "steel", .4))
            q += [louvre(at(82, 90), 11, 8, 8), louvre(at(95, 103), 11, 8, 8), louvre(at(173, 181), 14, 8, 8), run(at(121, 122), 9, 17, "oil")]
            for p in q:
                p(f)
        return Paint(go)
    both(b, 14, [(74, DECK), (74, 66), (190, 66), (190, DECK)], hood)
    for x0, x1, s in ((14, 20, -1), (50, 44, 1)):
        poly(b, [(x0, 66, 74), (x1, 71, 74), (x1, 71, 150), (x0, 66, 150)], (s, 1, 0), red(.25) + bolts(y=6, pitch=6))
    b.box((20, 70, 74), (44, 71, 150), None, up=red(.2) + hseam(40, 58) + bolts(x=1, pitch=6) + bolts(x=-2, pitch=6))
    b.box((15, DECK, 74), (49, 66, 189), None), b.box((20, 66, 74), (44, 70, 150), None)
    b.box((14, DECK, 189), (50, 56, 190), None, south=red() + band(LINE - DECK) + door(11, 1, 14, 18, False))

    # dynamic-brake blister over the front of the hood
    def grid(at):
        return Paint(lambda f: [q(f) for q in (red(.1), grille(at(89, 109), 1, 20, 6))] and None)
    pod(b, ((14, 61), (10, 64), (10, 72), (14, 75)), 80, 118, 8, 8, grid, red(-.3), red(.3), red(.25) + shade(0, 0, 60, 1, .4), red(.2), red(.1))
    # radiator: the wings that name the type
    def rad(at):
        return Paint(lambda f: [q(f) for q in (red(.1), grille(at(147, 166), 1, 19, 8), grille(at(168, 187), 1, 19, 8))] and None)
    tail = red() + light(22, 4, 4, 4, "sodium", 1) + light(28, 4, 4, 4, "sodium", 1) + light(6, 5, 3, 2, "red", 0) + light(-6, 5, 3, 2, "red", 0) + text("07", 38, 13)
    pod(b, ((14, 53), (5, 64), (5, 74), (9, 77)), 132, 190, 14, 0, rad, red(-.2) + hseam(3), red(.3), red(.25), red(.2), tail)
    # fans
    for i, (z, y) in enumerate(((99, 75), (157, 77), (178, 77))):
        ringc = fill("oil", -.5) + Paint(lambda f: [f.set(x, j, T("char", .9)) for x in range(f.w) for j in range(f.h) if math.hypot(x + .5 - f.w / 2, j + .5 - f.h / 2) > f.w / 2 - 1.8] and None)
        vcyl(b, (32, z), 10, y, y + 2, fill("char", .4), ringc, rim=False)
        p = m.part("fan%d" % i, anim=anim("spin", (32, 0, z), (0, 1, 0), "work", scale=400))
        p.box((24, y + 2, z - 8), (40, y + 3, z + 8), None, up=fan("steel", -1.1, 7), solid=False)
    # exhaust, horn, lifting eyes
    b.box((26, 71, 120), (38, 75, 132), fill("char", .2), up=fill("char", .5) + box(2, 2, 8, 3, "oil", -1) + box(2, 7, 8, 3, "oil", -1))
    b.box((27, 84, 58), (37, 86, 60), fill("steel", 0)), b.box((29, 84, 61), (35, 86, 65), fill("steel", -.5))
    for x in (21, 41):
        lug(b, x, 71, 78 if x == 21 else 78, "z", s=6)
    # ditch lights on the front platform
    for x in (9, 49):
        b.box((x, DECK, -5), (x + 6, DECK + 6, 0), fill("char", .4), north=fill("char", .4) + light(1, 1, 4, 4, "sodium", 2))
    # handrails
    for x in (7, 56):
        handrail(b, (x, DECK, 75), (x + 1, DECK + 17, 188), "steel", -.7)
    for z in (-6, 197):
        for x0, x1 in ((16, 28), (36, 48)):
            handrail(b, (x0, DECK, z), (x1, DECK + 10, z + 1), "steel", -.7)
    return m


# ---- wagon -------------------------------------------------------------------------
def nameplate(s, x, y):
    w = len(s) * 4 + 5
    return box(x, y, w, 11, "cream", .2) + box(x + 1, y + 1, w - 2, 9, "ink", 0) + text(s, x + 3, y + 3, d=.4)


def wagon():
    m = Model("cargo-wagon", (2, 5), "none", res=32, contact=0, overhang=True)
    b = m.part("body")
    Z0, Z1, RIM = -6, 166, 66
    bogie(m, b, "axle_a", (18, 42), 8, 27), bogie(m, b, "axle_b", (118, 142), 8, 27)
    for z in (30, 130):
        b.box((15, 20, z - 5), (49, 28, z + 5), fill("char", -.6), only=("north", "south", "down"))
    b.box((26, 20, 2), (38, 29, 158), fill("char", -.3), side=fill("char", -.3) + bolts(y=2, pitch=6))
    b.box((44, 17, 66), (52, 28, 84), fill("char", .3) + frame("char", .6, 1)), hcyl(b, "z", (22, 16), 5, 62, 98, lambda a: ("char", .6 if a in (3, 32) else .1), (fill("char", .2), fill("char", .2)), n=8)
    # sill: the locomotive's line carried on
    sill = fill("char", 0) + shade(0, 1, 210, 1, .8) + box(0, 0, 210, 1, "cream", .1) + shade(0, -1, 210, 1, -.8)
    b.box((6, 28, Z0 + 4), (58, DECK, Z1 - 4), fill("char", 0), side=sill + pocket(56, 102, y=2, w=10, h=3), down=fill("char", -1.4),
          up=fill("rust", -.8) + hseam(42, 84, 126) + smudge(26, 84, 40, 90, -.8))
    for z, s, d in ((Z0, -1, "north"), (Z1, 1, "south")):
        a, c = (z, z + 4) if s < 0 else (z - 4, z)
        b.box((8, 21, a), (56, DECK, c), fill("char", .1), **{d: red() + box(0, -1, 48, 6, "ink", 0) + hazard(0, -1, 48, 6, 5) + box(17, 1, 14, 13, "char", -1) + box(0, 0, 48, 1, "cream", .1)})
        coupler(b, z, s)
    # tub: riveted plate between pressed posts
    H = RIM - DECK
    sd = red() + bolts(y=3, pitch=4) + bolts(y=-3, pitch=4) + band(LINE - DECK) + run(30, 3, 14) + run(77, 3, 18) + run(119, 3, 11)
    ins = fill("rust", -.4) + shade(0, 14, 200, 20, -.6) + vseam(28, 56, 84, 112, 140)
    b.box((8, DECK, -2), (11, RIM, 162), red(), only=("west", "east"), west=sd, east=ins), b.box((53, DECK, -2), (56, RIM, 162), red(), only=("west", "east"), east=sd, west=ins)
    en = red() + bolts(y=3, pitch=4) + ribs(14, 3, .8, start=9) + band(LINE - DECK)
    b.box((8, DECK, -2), (56, RIM, 1), None, north=en, south=ins), b.box((8, DECK, 159), (56, RIM, 162), None, south=en, north=ins)
    for z in (-2, 25, 52, 78, 104, 131, 158):
        for x0, x1, d in ((5, 8, "west"), (56, 59, "east")):
            b.box((x0, 30, z), (x1, RIM, z + 4), red(), only=(d, "north", "south", "down"), **{d: red(.2) + bolts(x=1, pitch=5) + Paint(lambda f: [f.set(x, f.h - 1 - (LINE - 30) - j, T("cream", .1)) for j in range(3) for x in range(f.w)] and None)})
    for x, d in ((7, "west"), (56, "east")):
        a = 58 if d == "west" else 85
        b.box((x, 47, a), (x + 1, 58, a + 17), None, solid=False, **{d: nameplate("W40", 0, 0)})
        a = 84 if d == "west" else 58
        b.box((x, 48, a), (x + 1, 53, a + 15), None, solid=False, **{d: text("40T", 1, 0)})
    rim = red(.4)
    b.box((4, RIM, -4), (12, RIM + 3, 164), rim, up=rim + bolts(x=3, pitch=8)), b.box((52, RIM, -4), (60, RIM + 3, 164), rim, up=rim + bolts(x=3, pitch=8))
    b.box((12, RIM, -4), (52, RIM + 3, 2), rim), b.box((12, RIM, 158), (52, RIM + 3, 164), rim)
    for z in (52, 104):
        b.box((11, 57, z), (53, 61, z + 4), fill("char", .3), up=fill("char", .6))
    for x in (7, 55):                                            # lifting eyes on the corners
        for z in (4, 156):
            lug(b, x, RIM + 3, z, "z", s=6)
    for x0, x1, z in ((4, 5, 148), (59, 60, 4)):
        ladder_at(b, (x0, 18, z), (x1, RIM, z + 8), "cream", -.1)
    return m


def models():
    return [loco(), wagon()]
