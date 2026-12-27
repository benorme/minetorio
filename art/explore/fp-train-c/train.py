"""The express: a double-ended box engine with a raked wedge cab at each end, and
Foundry's riveted gondola restyled to run behind it. Rail red over a dark skirt,
one cream waist stripe at one height through the whole train. Both ends of both
vehicles are the same, so nothing has to be turned round."""
import math
import painters
from kit import Model, anim
from kit.paint import Paint, emit
from painters import (T, add, bolts, box, chequer, door, fan, fill, frame, h01, hazard, hseam, ladder, light, louvre, pocket, ribs, run, shade, slots,
                      smudge, text, vseam)
from shapes import _cross, _dot, hcyl, ladder_at, lamp, lug, sheet

PAINTS = {"railred": "#862a21"}
painters.PALETTE.ramps.setdefault("railred", list(range(7)))      # so T() knows it has seven tones
painters.PAINT.add("railred")                                     # and that it chips like paint

TOP, R = 11, 7
AX = TOP + R
RAIL = (18, 43)
STRIPE = (38, 41)                                                # height of the cream line, both vehicles
red = lambda d=0: fill("railred", d)                             # noqa: E731


# ---- flat plates with any outline -------------------------------------------------
def plate(b, pts, out, tex, raw=False):
    """A flat polygon through `pts`, facing roughly `out`; tex(x, y, z) paints it by place."""
    a = [q - p for p, q in zip(pts[0], pts[1])]
    n = max((_cross(a, [q - p for p, q in zip(pts[0], r)]) for r in pts[2:]), key=lambda v: _dot(v, v))
    s = math.sqrt(_dot(n, n)) * (1 if _dot(n, out) > 0 else -1)
    n = [k / s for k in n]
    up = (0, 1, 0) if abs(n[1]) < .95 else (0, 0, -1)
    u = [p - _dot(up, n) * q for p, q in zip(up, n)]
    s = math.sqrt(_dot(u, u))
    u = [k / s for k in u]
    t = _cross(u, n)
    uv = [(_dot(p, t), _dot(p, u)) for p in pts]
    c, h = _dot(pts[0], n), []
    x0, x1 = min(p[0] for p in uv), max(p[0] for p in uv)
    y0, y1 = min(p[1] for p in uv), max(p[1] for p in uv)
    W, H = math.ceil(x1 - x0 + .6), math.ceil(y1 - y0 + .6)
    mx, my = (x0 + x1) / 2, (y0 + y1) / 2
    area = sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(uv, uv[1:] + uv[:1]))
    for p, q in zip(uv, uv[1:] + uv[:1]):
        dx, dy = q[0] - p[0], q[1] - p[1]
        L = math.hypot(dx, dy) * (1 if area > 0 else -1)
        h.append((-dy / L, dx / L, (-dy * p[0] + dx * p[1]) / L))

    def fn(f):
        for j in range(f.h):
            for i in range(f.w):
                a, e = mx + i + .5 - W / 2, my + H / 2 - j - .5
                if all(a * k + e * l - m > -.75 for k, l, m in h):
                    v = tex(*(a * t[k] + e * u[k] + c * n[k] for k in range(3)))
                    f.set(i, j, v if v is None or len(v) == 3 or v[0] == "glass" else T(*v))
    return sheet(b, [mx * t[k] + my * u[k] + (c - .5) * n[k] for k in range(3)], t, u, W, H, Paint(fn), raw=raw)


# ---- running gear ------------------------------------------------------------------
def wheel(f):
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            r = math.hypot(x + .5 - c, y + .5 - c)
            k = int(math.degrees(math.atan2(y + .5 - c, x + .5 - c)) // 45) % 2
            f.set(x, y, None if r > c + .1 else T("steel", 1) if r > c - 1.4 else T("char", -.9) if r > 3 and k else T("char", .5))


def bogie(m, b, z, name, axles):
    """A cast frame with an axle box and a coil spring to every axle."""
    for i, q in enumerate(z + a for a in axles):
        a = m.part("%s%d" % (name, i), anim=anim("spin", (32, AX, q), (1, 0, 0), "travel", scale=-360))
        for x in RAIL:
            hcyl(a, "x", (AX, q), R, x - 1, x + 4, lambda k: ("steel", .3), n=8)
            a.box((x - 1, AX - R, q - R), (x + 4, AX + R, q + R), None, east=Paint(wheel), west=Paint(wheel), solid=False).facet = "lrtb"
        a.box((21, AX - 2, q - 2), (43, AX + 2, q + 2), fill("steel", -1.4), only=("up", "down", "north", "south"))
    lo, hi = z + axles[0] - 8, z + axles[-1] + 8
    for x0, x1, d in ((11, 14, "west"), (50, 53, "east")):
        b.box((x0, 19, lo), (x1, 25, hi), fill("iron", .5) + hseam(1) + bolts(y=3, pitch=5), only=(d, "down", "north", "south"))
        for a in axles:
            q, o = z + a, -1 if d == "west" else 1
            b.box((min(x0, x0 + o), 14, q - 4), (max(x1, x1 + o), 22, q + 4), fill("iron", 1) + box(2, 2, 4, 4, "steel", .6), only=(d, "down", "north", "south"))
        for a, c in zip(axles, axles[1:]):
            q, o = z + (a + c) // 2, -1 if d == "west" else 1
            b.box((min(x0, x0 + o), 16, q - 3), (max(x1, x1 + o), 26, q + 3), fill("steel", -.8) + slots((.8, -1.6)), only=(d, "down", "north", "south"))


def ends(b, z0, z1):
    """Buffer beam, buffers and a coupling that reaches half way to the next vehicle."""
    for z, d, s in ((z0, -1, "north"), (z1, 1, "south")):
        def span(a, c):
            return min(z + d * a, z + d * c), max(z + d * a, z + d * c)
        lo, hi = span(-6, 0)
        b.box((10, 19, lo), (54, 30, hi), fill("char", .4), up=fill("char", .5) + bolts(y=2, pitch=6),
              **{s: fill("char", .3) + hazard(0, 1, 12, 9, 4) + hazard(-1, 1, 12, 9, 4) + bolts(y=1, pitch=6)})
        for x in (15, 49):
            lo, hi = span(0, 4)
            b.box((x - 2, 23, lo), (x + 2, 27, hi), fill("steel", -.8), only=("up", "down", "east", "west"))
            lo, hi = span(4, 6)
            b.box((x - 4, 20, lo), (x + 4, 30, hi), fill("steel", -.6) + frame("steel", .2, 1))
        lo, hi = span(0, 13)
        b.box((30, 21, lo), (34, 25, hi), fill("iron", .5), only=("up", "down", "east", "west"))
        lo, hi = span(13, 18)
        b.box((28, 19, lo), (36, 27, hi), fill("iron", .8) + bolts(y=2, pitch=6))


# ---- the engine --------------------------------------------------------------------
def nose(b, s):
    """One raked wedge cab. d is the distance in from this end; s is which end."""
    Z = lambda d: d if s < 0 else 192 - d                        # noqa: E731
    o = (0, 0, s)
    hw = lambda d: 20 + 6 * (d - 2) / 28                         # noqa: E731  half width: the cheeks spread to full width at 30
    lamp_x = lambda x: abs(abs(x - 32) - 12.5)                   # noqa: E731

    def front(x, y, z):
        e = abs(x - 32)
        if 38 <= y < 41:
            return "cream", .3
        if 32 <= y < 37.6 and lamp_x(x) < 6.5:
            u, v = lamp_x(x), abs(y - 34.8)
            q = x - 32 if x > 32 else 32 - x
            return ("sodium", 2 if u < 3 and v < 1 else 1, 1) if 10 <= q < 14.2 and v < 2.2 else ("valve", 1) if 16 <= q < 18 and v < 1.2 else ("ink", 0)
        if y < 31:
            return "char", .2
        return "railred", .1 - (1.2 if y < 32 else 0) - (.8 if e < 4.5 and 32 < y < 37 and int(y) % 2 else 0)

    def hood(x, y, z):
        e = abs(x - 32)
        seam = 13 < e < 14.2 and y < 52.5 or e < 13 and 51.4 < y < 52.4 or e < 13 and 43 < y < 43.8
        return "railred", .4 - (1.4 if seam else 0) + (1.1 if abs(e - 11) < .8 and 45 < y < 46 else 0)

    def screen(x, y, z):
        e = abs(x - 32)
        edge = 17 + (74 - y) * .13
        if y > 70 or e > edge + 2.4:
            return "railred", .2
        if y < 57 or y > 68.8 or e < 1.6 or e > edge:
            return "rubber", .4
        if abs((y - 57) - (e - 4) * .7) < .55 and 4 < e < 14:     # the wipers, parked across the glass
            return "char", .3
        r = (x - y * .8) % 19
        return "glass", 1 + (y > 65) + (2 if 3 < r < 6 or 7.5 < r < 8.7 else 0)

    def cheek(x, y, z):
        d = z if s < 0 else 192 - z
        if 38 <= y < 41:
            return "cream", .1
        if y < 31:
            if 8 < d < 14 and 20 < y < 26:                       # a jacking pocket in its painted doubler
                return ("ink", 0) if 9 < d < 13 and 21 < y < 25 else ("safety", 0)
            seam = 17 < d < 18 or 18 < d and 24 < y < 25
            bolt = d > 18 and 28 < y < 29 and int(d) % 3 == 0
            return ("char", .3 + (.9 if y > 30 else 0) - (1.6 if seam else 0) + (1.2 if bolt else 0))
        rake = 12 + (y - 55) * 20 / 19                              # the windscreen's line, seen from the side
        if 54 < y < 65 and d > rake + 5:
            if y < 55.2 or y > 63.8 or d < rake + 6.4 or d > 31.6:
                return "rubber", .3
            r = (d * s + y) % 17
            return "glass", 1 + (y > 60) + (2 if 3 < r < 6 else 0)
        return "railred", (.1 - (1.1 if y < 32 else 0) - (1.3 if 10.4 < d < 11.4 and 42 < y < 47 else 0))

    F, M, G, K = (17, 5), (42, 2), (55, 12), (74, 32)            # (y, d) down the middle of the nose
    k = 12 + 20 * (66 - 55) / 19                                 # where the shoulder line meets the screen
    P = lambda side, y, d, w=None: (32 + side * (hw(d) if w is None else w), y, Z(d))    # noqa: E731
    plate(b, [P(-1, *M), P(1, *M), P(1, *F), P(-1, *F)], o, front)
    plate(b, [P(-1, *G), P(1, *G), P(1, *M), P(-1, *M)], (0, .7, s), hood)
    plate(b, [P(-1, *G), P(1, *G), P(1, 66, k), P(1, *K, 20), P(-1, *K, 20), P(-1, 66, k)], (0, .5, s), screen)
    for q in (-1, 1):
        plate(b, [P(q, *F), P(q, *M), P(q, *G), P(q, 66, k), P(q, 66, 30), P(q, 17, 30)], (q, 0, 0), cheek)
        plate(b, [P(q, 66, k), P(q, 66, 30, 26), P(q, *K, 20)], (q, 1, 0), lambda x, y, z: ("railred", .2))
    for y0, y1, d in ((26, 42, 6), (42, 48, 9), (48, 54, 15), (54, 60, 24), (60, 66, 28), (66, 72, 33)):      # solid behind the plates
        a, c = sorted((Z(d), Z(36)))
        w = 20 if y1 <= 66 else 17
        b.box((32 - w, y0, a), (32 + w, y1, c), None)
    a, c = sorted((Z(30), Z(34)))                                # the door post, where the cheek meets the flank
    b.box((6, 32, a), (58, 66, c), red(.1) + line(), only=("east", "west"))


def line():
    """The cream waist, on a face whose foot is at 32."""
    return Paint(lambda f: [f.set(x, f.h - 1 - (y - 32), T("cream", .1)) for y in range(*STRIPE) for x in range(f.w)] and None)


def skirt(f):
    """Dark side skirt, cut away over each bogie."""
    fill("char", .2)(f)
    for x in range(f.w):
        add(f, x, 0, .9), add(f, x, 1, -1.2)
        z = min(x, f.w - 1 - x)                                  # 0 is where the cheek ends, z = 30
        top = 6 + max(0, 3 - z, z - 47)                          # the opening's upper edge, raked at both ends
        if top < f.h and 0 <= z < 57:
            for y in range(top, f.h):
                f.set(x, y, None)
            for y in range(max(0, top - 2), top):
                f.set(x, y, T("char", 1.2 if y == top - 1 else -.6))


def loco():
    m = Model("locomotive", (2, 6), "none", res=32, contact=0, overhang=True, pose={"work": .3})
    b = m.part("body")
    for i, z in enumerate((54, 138)):
        bogie(m, b, z, "axle_" + "ab"[i], (-18, 0, 18))
    ends(b, 2, 190)
    nose(b, -1), nose(b, 1)
    Z0, Z1 = 34, 158
    # underframe, the skirt, and the tank between the bogies
    b.box((14, 25, 30), (50, 32, 162), fill("char", -.8), only=("down", "east", "west"))
    for x0, x1, d in ((7, 8, "west"), (56, 57, "east")):
        b.box((x0, 17, 30), (x1, 32, 162), None, solid=False, **{d: Paint(skirt) + text("DIESEL", 55, 4)})
    t = fill("char", .4) + frame("char", .9, 1) + run(22, 2, 6, "oil")
    b.box((8, 13, 82), (56, 28, 110), fill("char", .3), east=t, west=t, up=None)
    b.box((6, 32, 30), (58, 33, 162), None, down=fill("char", -1), solid=False)
    # flanks: a lower plate with the stripe, a cant rail, and one long sunk band of louvres between
    B0, B1 = 57, 135
    low = red(.1) + line() + shade(0, -1, 200, 1, -.9) + vseam(22, 62, 102) + bolts(y=-11, pitch=6)
    b.box((6, 32, Z0), (58, 46, Z1), low, only=("east", "west", "up"), up=red(.3))
    b.box((6, 62, Z0), (58, 66, Z1), red(.2) + bolts(y=1, pitch=6), only=("east", "west", "down"))
    lv = Paint(lambda f: [f.set(x, y, T("galv", (-2.8, -1.2, .1)[y % 3])) for y in range(f.h) for x in range(f.w)] and None) \
        + smudge(40, 2, 34, 9, -1.4) + shade(0, 0, 200, 2, -1.3)
    b.box((9, 46, B0), (55, 62, B1), lv, only=("east", "west"))
    for z in range(B0 + 13, B1 - 4, 13):
        for x0, x1, d in ((7, 9, "west"), (55, 57, "east")):
            b.box((x0, 46, z - 1), (x1, 62, z), fill("char", .9), only=(d, "north", "south"))
    cab = red(.1) + bolts(x=2, pitch=6)
    for z0, z1, near in ((Z0, B0, 1), (B1, Z1, 0)):              # the crew door and the running number
        for x0, x1, d in ((6, 10, "west"), (54, 58, "east")):
            left = (d == "west") == bool(near)                   # is the nose end at this face's left?
            X = 2 if left else 10
            face = red(.1) + shade(X, 0, 1, 16, -1.8) + shade(X + 10, 0, 1, 16, -1.5) + box(X + 2, 2, 7, 9, "rubber", .2) \
                + Paint(lambda f, X=X: [f.set(i, j, ("glass", 1 + (j < 6) + (2 if (i + j) % 11 in (3, 4) else 0))) for i in range(X + 3, X + 8) for j in range(3, 10)] and None) \
                + text("41" if near else "42", 15 if left else 1, 6)
            b.box((x0, 46, z0), (x1, 62, z1), red(-.2), only=(d, "north", "south"), **{d: face})
    for z0 in (36, 144):                                         # door edges on the lower plate, rails and stirrup steps
        for x0, x1, d in ((5, 6, "west"), (58, 59, "east")):
            b.box((x0, 34, z0 - 1), (x1, 61, z0), fill("cream", .3), only=(d, "north", "south"), solid=False)
            b.box((x0, 34, z0 + 11), (x1, 61, z0 + 12), fill("cream", .3), only=(d, "north", "south"), solid=False)
            ladder_at(b, (x0, 14, z0), (x1, 32, z0 + 11), "char", 1)
    # roof: rolled shoulders, a walkway, two fans at each end of a low exhaust casing
    for q in (-1, 1):
        plate(b, [(32 + q * 26, 66, 30), (32 + q * 26, 66, 162), (32 + q * 20, 74, 160), (32 + q * 20, 74, 32)], (q, 1, 0),
              lambda x, y, z: ("railred", .2 - (1.3 if int(z + 4) % 20 == 0 else 0) + (1.2 if 71 < y < 72 and int(z + 4) % 5 == 2 else 0)))
    rf = red(.1) + hseam(20, 44, 83, 107) + bolts(x=1, pitch=6) + bolts(x=-2, pitch=6) + smudge(20, 64, 17, 40, -1.2)
    b.box((12, 66, 32), (52, 74, 160), None, up=rf)
    for i, z in enumerate((62, 130)):
        side = fill("char", .6) + louvre(1, 1, 200, 3)
        b.box((17, 74, z - 11), (47, 77, z + 11), side, up=fill("char", .5) + frame("char", 1, 1) + bolts(y=2, pitch=9) + box(4, 1, 22, 20, "ink", 0))
        f = m.part("fan%d" % i, anim=anim("spin", (32, 0, z), (0, 1, 0), "work", scale=400))
        f.box((22, 78, z - 10), (42, 79, z + 10), None, up=fan("steel", -.4, 7), solid=False)
    b.box((21, 74, 80), (43, 78, 112), fill("char", .3) + bolts(y=1, pitch=5), up=fill("char", .4) + smudge(11, 16, 10, 16, -1.6)
          + box(4, 5, 14, 5, "oil", -.6) + box(4, 22, 14, 5, "oil", -.6) + frame("char", .9, 1))
    for s, z in ((-1, 36), (1, 156)):
        a, c = sorted((z, z - s * 8))
        b.box((27, 73, a), (37, 79, c), fill("char", .5), up=fill("char", .8), **{"north" if s < 0 else "south": fill("ink") + light(1, 1, 3, 4, "sodium", 1) + light(6, 1, 3, 4, "sodium", 1)})
        for x in (21, 40):                                       # a pair of air horns over each cab
            b.box((x, 75, a), (x + 3, 78, c), fill("steel", .3), **{"north" if s < 0 else "south": fill("steel", .8) + box(1, 1, 1, 1, "ink", 0)})
        for x in (15, 47):
            lug(b, x, 74, 46 if s < 0 else 146, "z")
    return m


# ---- the gondola -------------------------------------------------------------------
def wagon():
    m = Model("cargo-wagon", (2, 5), "none", res=32, contact=0, overhang=True)
    b = m.part("body")
    Z0, Z1 = 2, 158
    for i, z in enumerate((34, 126)):
        bogie(m, b, z, "axle_" + "ab"[i], (-13, 13))
    ends(b, Z0, Z1)
    b.box((22, 20, 8), (42, 30, 152), fill("char", -.3), only=("down", "east", "west"))
    t = fill("char", .3) + frame("char", .7, 1) + text("AIR", 10, 5)
    b.box((9, 17, 64), (55, 29, 96), fill("char", .2), east=t, west=t, up=None)      # brake gear box
    # the sill lines up with the engine's skirt
    b.box((6, 28, Z0), (58, 32, Z1), fill("char", .3) + shade(0, 0, 200, 1, .9), only=("east", "west", "north", "south", "down", "up"), up=fill("char", .6))
    sd = red(.1) + line() + bolts(y=2, pitch=4) + bolts(y=-3, pitch=4) + run(30, 3, 16) + run(77, 3, 18) + run(119, 3, 12) + text("W40", 83, 14) + text("60T", 60, 14)
    ins = fill("rust", -.5) + shade(0, 18, 200, 20, -.7) + vseam(26, 52, 78, 103, 129)
    b.box((8, 32, 4), (11, 68, 156), red(.1) + line(), west=sd, east=ins), b.box((53, 32, 4), (56, 68, 156), red(.1) + line(), east=sd, west=ins)
    en = red(.1) + bolts(y=2, pitch=4) + ribs(14, 3, .8, start=9) + line()
    b.box((11, 32, 4), (53, 68, 7), None, north=en, south=ins), b.box((11, 32, 153), (53, 68, 156), None, south=en, north=ins)
    b.box((11, 32, 7), (53, 34, 153), None, up=fill("rust", -.8) + hseam(36, 73, 110) + smudge(21, 73, 30, 80, -.8))
    for z in (4, 29, 54, 78, 102, 127, 152):
        for x0, x1, d in ((5, 8, "west"), (56, 59, "east")):
            b.box((x0, 30, z), (x1, 68, z + 4), red(.1), only=(d, "north", "south", "down"),
                  **{d: red(.2) + bolts(x=1, pitch=5) + Paint(lambda f: [f.set(x, f.h - 1 - (y - 30), T("cream", .1)) for y in range(*STRIPE) for x in range(f.w)] and None)})
    rim = red(.6)
    b.box((4, 68, 2), (12, 71, 158), rim, up=rim + bolts(x=3, pitch=8)), b.box((52, 68, 2), (60, 71, 158), rim, up=rim + bolts(x=3, pitch=8))
    b.box((12, 68, 2), (52, 71, 8), rim), b.box((12, 68, 152), (52, 71, 158), rim)
    for z in (52, 104):
        b.box((11, 58, z), (53, 62, z + 4), fill("char", .3), up=fill("char", .5))
    for x in (7, 55):                                            # lifting eyes on the rim's corners
        lug(b, x, 71, 14, "z", "char", 1), lug(b, x, 71, 146, "z", "char", 1)
    for x0, x1, z in ((3, 4, 142), (60, 61, 10)):
        ladder_at(b, (x0, 18, z), (x1, 68, z + 8), "cream", -.3)
    return m


def models():
    return [loco(), wagon()]
