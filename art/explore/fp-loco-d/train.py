"""One red sheet folded down the middle, from the prow to the last wagon.

The nose plane, the roof plane and the cab side share one set of directions:
R runs up the raked prow, A runs outward and back, square to R in the nose
plane. The pitch of the roof is worked out so that A also lies in the roof.
So the nose is a true rectangle, and windows, seams and the brow all run with
the texels. Where a plane has to be cut across its texels a trim covers the cut."""
import math
from kit import Model, anim
from kit.paint import Paint, at
import painters
from painters import (T, add, bars, bolts, box, chequer, door, fan, fill, frame, h01, hseam, light, louvre, noise, plate, recess, ribs, run, shade,
                      slots, smudge, text, vseam)
from shapes import _cross, _dot, annulus, handrail, ladder_at, sheet

painters.PAINT.add("railred")                                    # so that the wear pass treats it as paint
CX, RAIL_TOP = 32, 11
SILL = (26, 32)                                                  # one line from the prow to the last wagon
RED = lambda d=0: fill("railred", d)                             # noqa: E731


def unit(v):
    n = math.sqrt(_dot(v, v))
    return tuple(k / n for k in v)


class Fold:
    """The engine's red sheet, from five numbers. Each big plane is painted so that
    it lands in the middle of a tone: on a rounding edge, faint noise makes blotches."""

    def __init__(s, tip=(-10, 14), top=84, rake=23, long=52, half=26, tail=(198, 64)):
        t = math.tan(math.radians(rake))
        s.tip, s.half, s.rake, s.long = tip, half, rake, long
        s.peak = (tip[0] + t * (top - tip[1]), top)
        s.fall = (top - tail[1]) / (tail[0] - s.peak[0])
        s.pitch = long / half * math.cos(math.radians(rake)) ** 2 * (t - s.fall)     # drop of the roof per pixel outward
        s.tan, s.tail = t, tail[0]
        s.R = (0, math.cos(math.radians(rake)), math.sin(math.radians(rake)))
        s.D = unit((0, -s.fall, 1))                              # along the ridge, to the tail

    def ridge(s, z):
        return s.peak[1] - s.fall * (z - s.peak[0])

    def shoulder(s, z):
        return s.ridge(z) - s.pitch * s.half

    def prow(s, y):
        """z of the crease at height y; the nose meets the side `long` behind it."""
        return s.tip[0] + s.tan * (y - s.tip[1])

    def corner(s):
        """Where nose, side and roof meet."""
        y = (s.shoulder(0) - s.fall * (s.prow(0) + s.long)) / (1 + s.fall * s.tan)
        return s.prow(y) + s.long, y

    def A(s, side):
        th = math.atan2(s.half, s.long)
        h = (side * math.sin(th), 0, math.cos(th))
        k = _dot(h, s.R)
        return unit(tuple(h[i] - k * s.R[i] for i in range(3)))


def neg(v):
    return tuple(-k for k in v)


def go(p, *steps):
    """A point, moved: go(p, (dir, n), ...)."""
    for d, n in steps:
        p = tuple(p[k] + d[k] * n for k in range(3))
    return p


def plane(b, o, U, V, w, h, paint, facing, keep=None, inn=None, marks=None, raw=False, lift=0.0, clean=False):
    """A sheet whose outer face passes through o. It is drawn w texels along U
    and h along V from there, whichever way round that looks from outside, so the
    two sides of the train share one drawing; `marks` (lettering) goes on after
    and is never mirrored. `facing` is any vector to the outside. keep(x, y, z)
    says which texels stay."""
    n = _cross(U, neg(V))
    flip = _dot(n, facing) < 0
    along, n = (neg(U), neg(n)) if flip else (U, n)
    c = go(o, (U, w / 2), (V, h / 2), (n, lift - .5))

    def draw(f, q, mirror, letters=None):
        q(f)
        if mirror:
            f.px = [row[::-1] for row in f.px]
        if letters:
            letters(f)
        if keep:
            for j in range(f.h):
                for i in range(f.w):
                    if not keep(*go(o, (U, (f.w - 1 - i if mirror else i) + .5), (V, j + .5))):
                        f.set(i, j, None)
    x = sheet(b, c, along, neg(V), w, h, Paint(lambda f: draw(f, paint, flip, marks)), Paint(lambda f: draw(f, inn, not flip)) if inn else None, raw=raw)
    x.clean = clean
    return x


DARK = lambda d=0: fill("char", d)                                # noqa: E731


def wheel(f):
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            r = math.hypot(x + .5 - c, y + .5 - c)
            f.set(x, y, None if r > c + .1 else T("steel", .6) if r > c - 1.4 else T("char", -1.1) if r > 3 and int(math.degrees(math.atan2(y + .5 - c, x + .5 - c)) // 45) % 2 else T("char", .1))


def bogie(m, b, z, name, wb=26):
    """Two axles in a cast outside frame; springs over the boxes. All of it dirty."""
    ax = RAIL_TOP + 7
    for i, q in enumerate((z - wb // 2, z + wb // 2)):
        a = m.part("%s%d" % (name, i), anim=anim("spin", (32, ax, q), (1, 0, 0), "travel", scale=-360))
        for x in (18, 43):
            a.box((x, ax - 7, q - 7), (x + 3, ax + 7, q + 7), None, east=Paint(wheel), west=Paint(wheel), solid=False).facet = "lrtb"
        a.box((21, ax - 2, q - 2), (43, ax + 2, q + 2), fill("steel", -1.6), only=("north", "south", "down"))
    for x0, x1, d in ((11, 15, "west"), (49, 53, "east")):
        fr = fill("iron", .2) + shade(0, 0, 99, 1, .9) + shade(0, 6, 99, 2, -.8)
        b.box((x0, 17, z - wb // 2 - 7), (x1, 25, z + wb // 2 + 7), fr, only=(d, "up", "north", "south"))
        for q in (z - wb // 2, z + wb // 2):
            b.box((x0 - 1, 13, q - 4), (x1 + 1, 21, q + 4), fill("iron", .6) + box(2, 2, 4, 4, "steel", .2), only=(d, "north", "south", "down"))
        b.box((x0 - 1, 14, z - 5), (x1 + 1, 24, z + 5), fill("steel", -1.2) + slots((.8, -1.4)), only=(d, "north", "south", "down"))


def coupler(b, z, d):
    """A knuckle on its shank; d is -1 at the front, 1 at the back."""
    a, c = sorted((z, z + 8 * d))
    b.box((30, 21, a), (34, 27, c), DARK(.2))
    a, c = sorted((z + 6 * d, z + 12 * d))
    b.box((28, 20, a), (36, 29, c), DARK(.6) + box(3, 2, 2, 5, "ink", 0), up=DARK(.9))


def glazing(x, y, w, h, streak=0):
    """Flat glass in a black rubber seal: dark, the sky along its top, one reflection."""
    def fn(f):
        X, Y = x if x >= 0 else f.w + x, y
        f.rect(X - 1, Y - 1, w + 2, h + 2, T("rubber", -.2))
        for j in range(h):
            for i in range(w):
                r = (i - j - streak) % 34
                f.set(X + i, Y + j, ("glass", (3 if j < 2 else 2 if j < h * .45 else 1) + (1 if 6 <= r < 11 or r == 13 else 0)))
    return Paint(fn)


def lifting(*at_):
    """A doubler on the sill with the eye the unit was craned by."""
    return Paint(lambda f: [g(f) for u in at_ for g in (box(u, 0, 9, 6, "steel", -.9), box(u, 0, 9, 1, "steel", 0), box(u + 3, 2, 3, 3, "ink", 0))] and None)


def weather(low=0, soot=(), drips=(), dust=.0):
    """What outdoor work does to a painted sheet, and nothing more: a soft fade
    of streaks toward the bottom edge, soot behind an exhaust, a few drips from the seams."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                k = .2 * (noise(x, y, 23, 5) - .5)
                if low and y > f.h - low:                        # splashed from below, in streaks
                    t = (y - f.h + low) / low
                    k -= 1.5 * t * t * (.35 + 1.1 * noise(x, 3, 2.6, 9)) + .25 * t * (h01(x, y, 12) - .5)
                add(f, x, y, k)
                for cx, cy, rx, ry, d in soot:
                    r = math.hypot((x - cx) / rx, (y - cy) / ry) + .7 * (noise(x * .5, y, 3, 8) - .5) + .3 * (h01(x, y, 6) - .5)
                    if r < 1:
                        add(f, x, y, d * min(1, 1.3 * (1 - r)))
        for x, y, n in drips:
            for j in range(n):
                if y + j < f.h:
                    add(f, x, y + j, -.75 * (1 - j / n))
    return Paint(fn)


def wedge(b, zb, d, length, y0, y1, t, turn, paint, inner=None, up=None, down=None):
    """Two upright plates meeting in a V on the centre line at zb, running back
    from it (d = 1, toward the south) or forward (-1)."""
    for s in (-1, 1):
        lo, hi = (CX - t, CX) if s > 0 else (CX, CX + t)
        z = (zb, zb + length) if d > 0 else (zb - length, zb)
        o, i = ("east", "west") if s > 0 else ("west", "east")
        q = b.box((lo, y0, z[0]), (hi, y1, z[1]), None, rot=("y", s * d * turn, (CX, 0, zb)), solid=False, **{o: paint, i: inner, "up": up, "down": down})
        q.facet = "lrtb"


def loco():
    F = Fold()
    m = Model("locomotive", (2, 6), "none", res=32, contact=0, overhang=True, pose={"work": .3})
    b = m.part("body")
    z1, hx = F.tail, F.half
    peak = (CX, F.peak[1], F.peak[0])
    down, back = neg(F.R), (0, -F.R[2], F.R[1])
    a, zc = F.A(1), F.corner()[0]
    lean = a[2] / a[0]                                           # how far the brow runs back per pixel outward
    turn = math.degrees(math.atan2(hx, F.long))                  # half the angle of the wedge in plan
    fall, rake = math.degrees(math.atan(F.fall)), F.rake
    w, h = round(hx / a[0]), round(math.dist(F.tip[::-1], (F.peak[1], F.peak[0])))
    notch = round(z1 - hx * lean)                                # where the sheet stops on the ridge: cut parallel to the brow
    base = (CX, F.tip[1], F.tip[0])
    zb = round(F.prow(SILL[0]) - 2)                              # the point of the sill beam

    bogie(m, b, 58, "axle_a"), bogie(m, b, 150, "axle_b")

    for s, d in ((-1, "west"), (1, "east")):
        A = F.A(s)
        # ---- the sheet: nose, cab side, roof
        nose = RED(.5) + weather(26, drips=((12, 23, 9), (34, 23, 12))) + glazing(5, 5, 27, 16) + glazing(35, 5, w - 40, 16, 12) + shade(4, 22, w - 8, 1, .8) + vseam(w - 3) \
            + Paint(lambda f: [f.set(8 + k, 20 - k * 2 // 5, T("ink", 0)) for k in range(16)] and None)
        plane(b, peak, A, down, w, h, nose, (s, 0, -1), lambda x, y, z: y > SILL[1] - 3, clean=True)
        q = go(peak, (A, w))
        cw = 25
        side = RED(.05) + weather(24) + glazing(3, 11, 15, 15, 9) + shade(2, 27, 17, 1, .8) + vseam(cw - 3)
        plane(b, go(q, (F.R, 6)), back, down, cw, h, side, (s, 0, 0), lambda x, y, z: F.shoulder(z) + 1 >= y > SILL[1] - 3, clean=True)
        r = go(q, (F.R, 6), (back, cw))
        plane(b, r, (-s, 0, 0), down, 5, h, RED(-1), (0, 0, 1), lambda x, y, z: F.shoulder(z) + 1 >= y > SILL[1] - 3, clean=True)
        out = unit(tuple(A[k] - F.D[k] * _dot(A, F.D) for k in range(3)))
        W, L = round(hx / abs(out[0])), round((z1 - F.peak[0]) / F.D[2])
        roof = RED(.45) + weather(10, soot=((112, 0, 30, 13, -1.1),), drips=((61, 4, 12), (93, 4, 9), (120, 3, 14))) + vseam(56, 88, 120, y1=W - 1) + bolts(y=W - 4, pitch=8, d=.5)
        for u in (56, 88):                                       # a cover between two seams: hinges at the ridge, a latch at the eave
            roof = roof + box(u + 5, 2, 4, 2, "char", .5) + box(u + 24, 2, 4, 2, "char", .5) + box(u + 13, W - 6, 7, 2, "ink", 0) + box(u + 13, W - 4, 7, 1, "steel", 0)
        plane(b, peak, F.D, out, L, W, roof, (0, 1, 0), lambda x, y, z: F.peak[0] + abs(x - CX) * lean <= z <= notch + abs(x - CX) * lean, inn=RED(-2), clean=True)
        # ---- its edges: a steel brow over the glass, a gutter along the eave
        n = _cross(A, F.R) if s > 0 else _cross(F.R, A)
        n = n if n[2] < 0 else neg(n)
        e = go(peak, (F.R, 2), (n, 2))
        within = lambda x, y, z: abs(x - CX) < hx + 1            # noqa: E731
        plane(b, e, A, down, w + 2, 4, DARK(.5), n, within), plane(b, e, A, neg(n), w + 2, 4, DARK(.9), F.R, within), plane(b, go(e, (down, 4)), A, neg(n), w + 1, 2, DARK(-1), down, within)
        plane(b, go(e, (n, -4)), A, down, w + 2, 4, DARK(.2), neg(n), within)
        ys = F.shoulder(zc)
        x0 = CX + s * hx
        g = b.box((x0 - 1, round(ys) - 2, round(zc)), (x0 + 1, round(ys) + 1, round(zc) + round((z1 - zc) / F.D[2])), RED(.6), only=(d, "up", "down", "north", "south"), down=RED(-1.5), rot=("x", fall, (CX, ys, zc)))
        g.facet, g.clean = "lrtb", True
        end = (CX, F.ridge(notch), notch)                        # and a rolled lip along the notch
        fwd = unit(tuple(-(F.D[k] - A[k] * _dot(A, F.D)) for k in range(3)))
        nr = _cross(A, fwd)
        nr = nr if nr[1] > 0 else neg(nr)
        plane(b, end, A, fwd, w + 1, 3, RED(.6), nr, within, lift=1, clean=True), plane(b, go(end, (nr, 1)), A, neg(nr), w + 1, 3, RED(.1), neg(fwd), within, clean=True)
        # ---- the machine under the sheet, seen in the recess: cab door, engine doors, a pipe
        xw = CX + s * 21
        z0 = 70
        Lw = 164 - z0
        wall = DARK(-.1) + door(23, 38, 13, 30) + glazing(27, 42, 6, 8)
        for k in range(3):
            wall = wall + door(39 + 18 * k, 43 + 2 * k, 17, 24 - 2 * k) + louvre(42 + 18 * k, 47 + 2 * k, 11, 12)
        plane(b, (xw, 100, z0), (0, 0, 1), (0, -1, 0), Lw, 100 - SILL[1], wall, (s, 0, 0), lambda x, y, z: y < F.shoulder(z) + 1)
        for z in (92, 107):                                      # grab irons either side of the cab door
            x1 = CX + s * 25
            b.box((min(x1, x1 - s), 34, z), (max(x1, x1 - s), 56, z + 1), fill("steel", .8), only=(d, "north", "south"), solid=False)
        lo = CX + s * 26
        ladder_at(b, (min(lo, lo - s), 13, 93), (max(lo, lo - s), 26, 106), "steel", -.6)
        # ---- the notch: two walls under the sheet's edge
        U = unit((s, 0, lean))
        plane(b, (CX, F.ridge(notch) + 1, notch), U, (0, -1, 0), round(hx * math.hypot(1, lean)), 24, DARK(-.6) + slots((.5, -1, -.4), "v"), (-s, 0, .5), lambda x, y, z: y < F.ridge(z) - F.pitch * abs(x - CX) - .4)
    # ---- the prow below the sheet: sill beam and plough, one V
    wedge(b, zb, 1, 58, *SILL, 4, turn, DARK(.3) + shade(0, 0, 99, 1, .8) + light(14, 2, 2, 2, "sodium", 0), up=DARK(.6), down=DARK(-1))
    wedge(b, zb + 2, 1, 50, 12, SILL[0], 2, turn, DARK(-.3) + shade(0, 0, 99, 2, -1) + bolts(y=9, pitch=7) + box(0, 12, 99, 2, "steel", .3), inner=DARK(-1.4))
    # ---- the crease itself: stem and spine, with the lamps let into the stem
    H = round((F.peak[1] - F.tip[1]) / F.R[1])
    with b.rotated("x", rake, base):
        foot = 14 + 18
        b.box((30, foot + 22, -12), (34, 14 + H + 1, -8), DARK(.6), only=("north", "east", "west", "up"))
        lens = light(2, 3, 4, 4, "sodium", 0) + light(3, 4, 2, 2, "sodium", 2) + light(2, 11, 4, 4, "sodium", 0) + light(3, 12, 2, 2, "sodium", 2)
        b.box((28, foot, -12), (36, foot + 22, -3), DARK(.4), north=DARK(.4) + box(1, 2, 6, 7, "ink", 0) + box(1, 10, 6, 7, "ink", 0) + lens, only=("north", "east", "west", "up"))
    with b.rotated("x", fall, peak):
        z0 = round(peak[2])
        b.box((30, 82, z0 - 1), (34, 86, z0 + round((notch - peak[2]) / F.D[2])), DARK(.6), only=("up", "east", "west", "south"))
        b.box((28, 82, z0 + 66), (36, 89, z0 + 90), DARK(.2), up=DARK(.5) + box(1, 2, 6, 9, "oil", 0) + box(1, 13, 6, 9, "oil", 0), only=("up", "north", "south", "east", "west"))
    b.box((27, 19, zb - 3), (37, 32, zb + 10), DARK(.3), north=DARK(.3) + box(2, 2, 6, 9, "oil", 0), up=DARK(.7), only=("north", "east", "west", "up", "down"))
    coupler(b, zb - 3, -1)
    # ---- frame, tank, cooler
    sill = DARK(.3) + shade(0, 0, 200, 1, .8)
    n_ = z1 - zb - 52
    b.box((CX - hx, SILL[0], zb + 52), (CX + hx, SILL[1], z1), sill, up=DARK(.1) + chequer(), west=sill + text("D07  92T", 76, 1) + lifting(28, n_ - 24), east=sill + text("D07  92T", n_ - 108, 1) + lifting(15, n_ - 37))
    b.box((22, 19, 30), (42, 26, 190), DARK(-.6), only=("east", "west", "down"))
    t = DARK(.1) + frame("char", .6, 1) + run(18, 2, 9, "oil")
    b.box((9, 13, 82), (55, 26, 126), t, only=("east", "west", "north", "south", "down"), west=t + text("FUEL", 26, 4), east=t + text("FUEL", 3, 4))
    top = round(F.shoulder(z1))
    c = DARK(0) + louvre(4, 3, 26, 9)
    tail = DARK(.1) + door(17, 3, 16, 11) + light(5, 4, 3, 3, "red", 0) + light(-5, 4, 3, 3, "red", 0)
    b.box((CX - hx + 1, SILL[1], 164), (CX + hx - 1, top, z1), c, south=tail, up=DARK(-.3))
    coupler(b, z1, 1)
    f = m.part("fan", anim=anim("spin", (32, 0, 183), (0, 1, 0), "work", scale=400))
    f.box((32 - 12, top, 183 - 12), (32 + 12, top + 1, 183 + 12), None, up=fan("steel", -1.3, 7), solid=False)
    annulus(b, (32, 183), 14, 12, top + 1, up=fill("steel", -.9))
    return m


def ore(seed=0):
    """Broken ore: lumps two to four pixels across, lit from above, with fines between."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                k = 3.2 * (noise(x, y, 3.1, seed) - .5) + 1.1 * (h01(x // 2, y // 2, seed + 4) - .5)
                f.set(x, y, T("rust" if h01(x // 3, y // 3, seed + 7) > .86 else "stone", k + .3))
    return Paint(fn)


def wagon():
    """The engine's own section with the machine taken out: the same sill, a side
    folded on the same line, ends that come to the same upright crease. Heaped, the
    ore finishes the ridge."""
    F = Fold()
    m = Model("cargo-wagon", (2, 5), "none", res=32, contact=0, overhang=True)
    b = m.part("body")
    Z0, Z1, V, hx = -8, 168, 14, 26
    a0, a1 = Z0 + V, Z1 - V
    fold, rim, inset = round(F.shoulder(F.tail)), 58, 4
    lean = math.degrees(math.atan2(inset, rim - fold))
    up = round(math.hypot(inset, rim - fold))
    turn = math.degrees(math.atan2(hx, V))
    Lw = round(math.hypot(hx, V))
    bogie(m, b, 38, "axle_a"), bogie(m, b, 122, "axle_b")
    # ---- frame: the engine's sill beam, pointed at both ends
    b.box((CX - hx, SILL[0], a0), (CX + hx, SILL[1], a1), DARK(.3) + shade(0, 0, 200, 1, .8) + text("W12  40T", 58, 1) + lifting(18, a1 - a0 - 27), up=DARK(.1))
    b.box((24, 19, 8), (40, SILL[0], 152), DARK(-.6), only=("east", "west", "down"))
    b.box((14, 14, 62), (50, SILL[0], 98), DARK(0) + frame("char", .5, 1) + door(3, 2, 14, 9) + door(19, 2, 14, 9), only=("east", "west", "north", "south", "down"))
    wall = RED(.05) + weather(9)
    inside = fill("rust", -.7) + noise_(1.2)
    for z, d in ((Z0, 1), (Z1, -1)):
        wedge(b, z, d, Lw, *SILL, 4, turn, DARK(.3) + shade(0, 0, 99, 1, .8), up=DARK(.6), down=DARK(-1))
        o = -d
        for s in (-1, 1):                                        # end plates, cut to the lean of the sides
            U = (s * math.sin(math.radians(turn)), 0, d * math.cos(math.radians(turn)))
            n = plane(b, (CX, rim, z + d * 2), U, (0, -1, 0), Lw, rim - SILL[1], RED(.35) + weather(9) + hseam(rim - fold), (0, 0, o),
                      lambda x, y, z: abs(x - CX) <= hx + 1 - max(0, y - fold) * inset / (rim - fold), inn=inside, clean=True)
        b.box((30, SILL[1], min(z, z + d * 5)), (34, rim + 3, max(z, z + d * 5)), DARK(.6), only=("north", "south", "east", "west", "up"))
        zz = min(z + d * 1, z + d * 7)
        b.box((27, 20, zz - 2), (37, SILL[1] + 1, zz + 8), DARK(.3), only=("north", "south", "east", "west", "up", "down"))
        coupler(b, z + d, -d)
    L = a1 - a0
    for s, d in ((-1, "west"), (1, "east")):
        x0 = CX + s * hx
        lo, hi = min(x0, x0 - 2 * s), max(x0, x0 - 2 * s)
        i = "east" if s < 0 else "west"
        q = b.box((lo, SILL[1], a0), (hi, fold, a1), None, up=inside, north=RED(-.3), south=RED(-.3), **{d: wall, i: inside})
        q.clean, q.facet = True, "lrtb"
        lift = (-s * inset / up, (rim - fold) / up, 0)
        plane(b, go((x0, fold, a0), (lift, up)), (0, 0, 1), neg(lift), L, up, RED(.4) + weather(0), (s, .4, 0), inn=inside, clean=True)
        g = b.box((min(x0, x0 + s), fold - 1, a0), (max(x0, x0 + s), fold + 1, a1), RED(.6), only=(d, "up", "down"), solid=False)      # the fold, on the engine's line
        g.facet, g.clean = "lrtb", True
        for k in range(7):                                       # pressed posts, folded with the side
            z = a0 + round(k * (L - 4) / 6)
            lo2, hi2 = sorted((x0, x0 + 2 * s))
            fs = (d, "north", "south") + ((i,) if k in (0, 6) else ())
            p1 = b.box((lo2, SILL[1], z), (hi2, fold, z + 4), RED(.25), only=fs)
            p2 = b.box((lo2, fold, z), (hi2, fold + up, z + 4), RED(.35), only=fs, rot=("z", s * lean, (x0, fold, z)), solid=False)
            p1.clean = p2.clean = True
            p1.facet = p2.facet = "lrtb"
        r0, r1 = sorted((x0 - s * (inset + 2), x0 - s * (inset - 2)))
        b.box((r0, rim - 1, a0), (r1, rim + 2, a1), RED(.4), up=RED(.6) + bolts(y=8, pitch=99), only=("up", "east", "west", "north", "south", "down")).clean = True
        x9 = x0 + s * 2
        ladder_at(b, (min(x9, x9 - s), 16, a1 - 19 if s > 0 else a0 + 6), (max(x9, x9 - s), fold, a1 - 6 if s > 0 else a0 + 19), "steel", -.9)
    for z, d in ((Z0, 1), (Z1, -1)):
        wedge(b, z + d * 1, d, Lw - 2, rim - 1, rim + 2, 4, turn, RED(.4), inner=RED(-.3), up=RED(.6))
    def floor(f):                                                # worn plate, pointed with the ends
        (fill("rust", -1) + noise_(1.4))(f)
        for j in range(f.h):
            for i in range(f.w):
                if abs(i + .5 - f.w / 2) > (min(j, f.h - 1 - j) - 1.5) * hx / V:
                    f.set(i, j, None)
    b.box((CX - 25, SILL[1], Z0 + 1), (CX + 25, SILL[1] + 2, Z1 - 1), None, up=Paint(floor), solid=False)
    # ---- the load is a part of its own, so that the game can leave it out
    q = m.part("load")
    e, p = rim - 3, F.pitch                                      # it lies at the pitch of the engine's roof
    wide = hx - inset
    ends = [(Z0 + 5, 1), (Z1 - 5, -1)]
    slope_ = math.sin(math.radians(turn))
    gap = lambda x, z: [wide - abs(x - CX)] + [((z - z0) * d - abs(x - CX) * V / hx) * slope_ for z0, d in ends]    # noqa: E731
    keep = lambda k: lambda x, y, z: 0 <= gap(x, z)[k] <= min(gap(x, z)) + .7                                       # noqa: E731
    for s in (-1, 1):
        plane(q, (CX, e + p * wide, Z0), (0, 0, 1), unit((s, -p, 0)), Z1 - Z0, round(wide * math.hypot(1, p)), ore(2), (0, 1, 0), keep(0))
        for k, (z0, d) in enumerate(ends):
            U = (s * slope_, 0, d * math.cos(math.radians(turn)))
            n = (-s * U[2] * d, 0, abs(U[0]) * d)                # level, square to the end wall, into the wagon
            r = 24
            plane(q, go((CX, e, z0), (n, r), ((0, 1, 0), p * r), (U, -14)), U, unit((-n[0], -p, -n[2])), 46, round(r * math.hypot(1, p)), ore(5 + k), (0, 1, 0),
                  lambda x, y, z, s=s, k=k: (x - CX) * s >= -.3 and keep(k + 1)(x, y, z))
    return m


def noise_(k):
    return Paint(lambda f: [add(f, x, y, k * 1.6 * (noise(x, y, 7, 3) - .5)) for y in range(f.h) for x in range(f.w)] and None)


def models():
    return [loco(), wagon()]
