"""The rocket silo, and the rocket that stands in it."""
import math
import painters
from kit import anim, Model
from kit.paint import at, Paint
from painters import (
    _G, add, bolts, box, brushed, chequer, door, fan, fill, frame, h01, hazard, hseam, light, louvre, noise, NOTHING, pocket, run, shade, slots,
    smudge, T, text, vseam)
from shapes import annulus, cone, hcyl, lamp, lug, pipe, round_cap, sheet, vcyl


# ==== rocket-silo ==== from fp-rocket-silo/silo.py
# Rocket silo: a lift-launch missile silo's surface works, brought in as bolted
# sections instead of poured. A low dark ring on spread feet stands over the shaft;
# two hinged cover leaves lie across the collar; four counterweighted hold-down
# claws wait at the corners. Every side has the same three loading hatches.
#
# `progress` is the launch sequence, not the crafting bar: 0 shut, 1 leaves up and
# claws closed on the rocket. `work` turns the blast-duct fans while parts are built.

S, C = 288, (144, 144)
DECK, COLLAR, HOLE, RING = 40, 52, 70, 87         # heights of deck and collar; collar's inner and outer radius
HX, HY = 62, 60                                   # the west leaf's hinge line
OUT = ("south", "east", "north", "west")
UP = (0, 1, 0)


def big(s, x, y, k=3, m="stencil", d=.2):
    """Stencil letters k times size, with the bridges a cut stencil needs."""
    def fn(f):
        X = x
        for c in s:
            for j, r in enumerate(_G[c]):
                for i, q in enumerate(r):
                    if q == "#":
                        for b in range(k):
                            for a in range(k):
                                u, v = X + i * k + a, y + j * k + b
                                if f.get(u, v) and h01(u, v, 23) < .93:
                                    f.set(u, v, T(m, d - .8 * (noise(u, v, 5, 8) > .66)))
            X += 4 * k
    return Paint(fn)


def spot(k, u, v):
    """A place on side k: u left to right as seen from outside, v in from the edge."""
    return ((u, S - v), (S - v, S - u), (S - u, v), (v, u))[k]


def on(b, k, lo, hi, paint, out=None, left=None, right=None, back=None, **kw):
    """A box on side k; lo and hi are (u, y, v)."""
    p, q = spot(k, lo[0], lo[2]), spot(k, hi[0], hi[2])
    f = {OUT[k]: out, OUT[(k + 1) % 4]: right, OUT[(k + 3) % 4]: left, OUT[(k + 2) % 4]: back}
    return b.box((min(p[0], q[0]), lo[1], min(p[1], q[1])), (max(p[0], q[0]), hi[1], max(p[1], q[1])), paint, **{a: v for a, v in f.items() if v}, **kw)


# ---- paint -------------------------------------------------------------------------
def octo(x, y):
    a, b = abs(x), abs(y)
    return max(a, b, (a + b) * .70711)


def well(f):
    """Down the shaft: lining rings going away into the dark, every third one lit."""
    c = f.w / 2
    for j in range(f.h):
        for i in range(f.w):
            r = octo(i + .5 - c, j + .5 - c)
            if r > HOLE + 1:
                f.set(i, j, None)
                continue
            q = 3.2 * c / max(r, 9)                 # rings bunch up toward the middle, as they do with distance
            k = q % 1
            t = T("graphite", (.2 if k < .2 else -1.2) - .35 * q / 3)
            if r < 20:
                t = T("ink", -.5)
            elif k > .88 and int(q) % 2 and (i // 5 + j // 5) % 3:
                t = ("room", 3 if r > 45 else 1, 1)
            f.set(i, j, t)


def lining(f):
    """The collar's inside: tubbing plates and a lit ring under the lip."""
    fill("char", -.4)(f)
    hseam(14, 30)(f), bolts(y=17, pitch=6)(f), bolts(y=33, pitch=6)(f), vseam(f.w // 2)(f)
    for i in range(3, f.w - 3):
        if i % 9 < 6:
            f.set(i, 5, ("room", 4, 1)), f.set(i, 6, ("room", 2, 1))


def deck(f):
    """Tread plate in bolted panels, a worn painted walkway, soot round the collar."""
    fill("char", .3)(f), chequer()(f)
    c = f.w / 2
    for j in range(f.h):
        for i in range(f.w):
            x, y = i + .5 - c, j + .5 - c
            r = octo(x, y)
            if octo(x, y) < RING - 1 or abs(x) + abs(y) > 2 * c - 53:
                f.set(i, j, None)
                continue
            e = min(c - abs(x), c - abs(y), (2 * c - 53 - abs(x) - abs(y)) * .707)
            if e < 2:
                f.set(i, j, T("char", 1.4 if e < 1 else .6))
            elif e < 3:
                add(f, i, j, -1)
            if abs(abs(x) - 80) < .6 or abs(abs(y) - 80) < .6:
                add(f, i, j, -1.5)
            if r < RING + 12:
                add(f, i, j, -1.3 * (1 - (r - RING) / 12) * (.5 + noise(i, j, 6, 2)))


def rim(f):
    """The collar from above: a pale machined ring, bolted every half block."""
    c = f.w / 2
    for j in range(f.h):
        for i in range(f.w):
            x, y = i + .5 - c, j + .5 - c
            r = octo(x, y)
            t = T("white", -.2 if r > RING - 1.5 else -.9)
            a = min(abs(x), abs(y)) if max(abs(x), abs(y)) >= r - .01 else abs(abs(x) - abs(y)) * .707
            if abs(r - 81.5) < 1 and int(a + 1) % 8 < 2:
                t = T("char", -.5 if r > 81.5 else 1.2)
            if abs(a - 35.6) < 1:
                t = T("white", -2.6)                # section joints at the corners
            f.set(i, j, t)


def leaf_top(east):
    """A cast cover leaf: dark plate in panels, tape on the meeting edge, its number."""
    def fn(f):
        fill("char", .1)(f)
        W, H = f.w, f.h
        for j in range(H):
            for i in range(W):
                x = (W - i - .5) if not east else i + .5            # from the meeting edge
                y = abs(j + .5 - H / 2)
                r = octo(x, y)
                if r > 76:
                    f.set(i, j, None)
                    continue
                if r > 74.6:
                    f.set(i, j, T("char", 1.7))
                elif r > 72:
                    f.set(i, j, T("white", .1 - .8 * (noise(i, j, 5, 3) > .6)))
                elif r > 70.6:
                    add(f, i, j, -1.4)
                if x < 11 and r < 72:
                    f.set(i, j, T("safety", .3) if (i + j) // 6 % 2 else T("ink"))
                    if h01(i, j, 4) > .94:
                        f.set(i, j, T("char", .3))
                elif 11 <= x < 12:
                    f.set(i, j, T("char", 1.4))
                elif 12 <= x < 13:
                    add(f, i, j, -1.6)
                if r < 70 and x > 13 and (abs(y - 52) < .6 or abs(x - 44) < .6 and y > 52):
                    add(f, i, j, -1.6)
        bolts(y=H // 2 - 58, pitch=7, start=20)(f), bolts(y=H // 2 + 56, pitch=7, start=20)(f)
        big("01" if east else "TP", 24 if east else 22, 64, 5)(f)
        text("118T", 18 if east else 40, 28)(f), text("KEEP OFF" if east else "NO STEP", 16 if east else 30, 119)(f)
    return Paint(fn)


def leaf_under(east):
    """Seen when it stands open: ribbed white casting, lights, a scorched seal."""
    def fn(f):
        fill("white", -.6)(f)
        W, H = f.w, f.h
        for j in range(H):
            for i in range(W):
                x = (W - i - .5) if not east else i + .5
                y = abs(j + .5 - H / 2)
                r = octo(x, y)
                if r > 76:
                    f.set(i, j, None)
                    continue
                if r > 71:
                    f.set(i, j, T("rubber", 1 if r < 73 else 0))
                else:
                    if int(x) % 19 < 2 or int(y) % 19 < 2:
                        add(f, i, j, .8)
                    elif int(x) % 19 == 2 or int(y) % 19 == 2:
                        add(f, i, j, -1.6)
                    add(f, i, j, -2.2 * max(0, 1 - x / 40) * (.4 + noise(i, j, 9, 6)))
                    if 58 < x < 60 and int(y) % 12 < 8:
                        f.set(i, j, ("room", 4, 1))
    return Paint(fn)


def hatch(seed):
    """A loading hatch, one tile wide: roller table, lit bay, rocket parts waiting."""
    def fn(f):
        X = 3 + seed * 32
        w, h, y = 26, 22, 6
        f.rect(X - 2, y - 2, w + 4, h + 3, T("white", .1)), f.rect(X - 1, y - 1, w + 2, h + 1, T("ink", 0))
        for j in range(h):
            for i in range(w):
                f.set(X + i, y + j, ("room", 3 if j < 3 else 2 if j < 9 + (i * 7 + seed * 5) % 4 else 1 if j < 17 else 0, 1))
        for i in range(0, w, 6):
            f.rect(X + i, y, 1, h - 5, T("graphite", .6))
        f.rect(X + 5, y + 1, 16, 1, ("room", 4, 1))
        if seed == 0:                                # a curved tank panel in its cradle
            for i in range(18):
                top = 6 + round(5 * (1 - math.sin(math.pi * (i + .5) / 18)))
                f.rect(X + 4 + i, y + top, 1, 16 - top, T("white", 1.2 - abs(i - 7) * .22))
            f.rect(X + 3, y + 14, 20, 2, T("graphite", 1))
        elif seed == 1:                              # an engine bell, mouth down
            f.rect(X + 10, y + 3, 6, 3, T("graphite", 1)), f.rect(X + 8, y + 4, 3, 2, T("steel", 0))
            for j in range(11):
                w2 = 2 + round(6 * (j / 10) ** .7)
                for i in range(-w2, w2):
                    f.set(X + 13 + i, y + 6 + j, T("steel", 1.4 if j == 10 else 1 - abs(i + w2 * .4) * 2.4 / w2 - (.8 if j % 3 == 2 else 0)))
        else:                                        # two flight cases
            f.rect(X + 3, y + 8, 11, 9, T("graphite", 1.2)), f.rect(X + 3, y + 8, 11, 1, T("steel", 0)), f.rect(X + 15, y + 4, 8, 13, T("alu", -.6)), f.rect(X + 15, y + 9, 8, 1, T("ink"))
            f.rect(X + 17, y + 6, 2, 1, ("go", 0, 1)), f.rect(X + 5, y + 11, 2, 1, ("amber", 0, 1))
        for j in range(5):                           # the roller table runs out to the sill
            for i in range(w):
                f.set(X + i, y + h - 5 + j, T("steel", (1.1, .1, -1.4)[i % 3] - (.5 if j == 0 else 0)))
    return Paint(fn)


def wall(k):
    """One side of the ring, 160 by 32: hatches in the middle three tiles."""
    p = fill("char", .35) + hseam(3) + vseam(29, 129) + bolts(y=1, pitch=6)
    p += at(32, 0, 96, 32, hatch(0) + hatch(1) + hatch(2))
    p += door(9, 4, 14, 27, d=.35) + light(12, 8, 7, 5, "room", 3) + box(12, 8, 1, 5, "room", 0)
    p += louvre(134, 6, 16, 9) + door(134, 17, 16, 13, handle=True, d=.2)
    return p + run(26, 5, 16) + run(152, 4, 20)
PROFILE = [(-15, -10), (-15, 10), (-2, 74), (3, 89), (20, 89), (28, 80), (28, 71), (20, 74), (13, 70), (13, 10), (13, -10)]
AW, AH, AR, AY = 44, 100, -15, -10                # the drawing's size and its corner


def inside(x, y, pts):
    hit = False
    for (a, b), (c, d) in zip(pts, pts[1:] + pts[:1]):
        if (b > y) != (d > y) and x < (c - a) * (y - b) / (d - b) + a:
            hit = not hit
    return hit


def lace(x, y):
    """Is this place in one of the arm's open bays, clear of its bracing?"""
    if not (14 < y < 68):
        return False
    lo, hi = -15 + 13 * (y - 10) / 64 + 4, 13.5 - 4          # chords, four thick
    if not lo < x < hi:
        return False
    k = (y - 14) / 18
    if k % 1 < .13:                                          # a rung
        return False
    u = lo + (hi - lo) * ((k % 1) if int(k) % 2 else 1 - k % 1)
    return abs(x - u) > 1.7                                  # and one diagonal


def claw(n, flip, inner=False):
    """A hold-down arm's cheek: a laced girder cut from plate, a taped jaw."""
    def fn(f):
        for j in range(f.h):
            for i in range(f.w):
                x, y = AR + (f.w - 1 - i if flip else i) + .5, AY + f.h - j - .5
                if not inside(x, y, PROFILE) or lace(x, y):
                    f.set(i, j, None)
                    continue
                edge = not all(inside(x + a, y + b, PROFILE) for a, b in ((1.1, 0), (-1.1, 0), (0, 1.1), (0, -1.1)))
                t = T("white", .5 if edge else -.2)
                if inner:
                    t = T("white", -1.6)
                elif y > 74.5 and not edge:
                    t = T("safety", .1) if int(x + y) // 5 % 2 else T("ink")
                r = math.hypot(x, y)
                if not inner and r < 7:
                    t = T("steel", 1 if r < 3 else -.6 if r < 4 else .3)
                elif not inner and r < 8.4:
                    t = T("white", -1.7)
                f.set(i, j, t)
        if not inner:
            bolts(x=3 if not flip else -4, pitch=9)(f)
    return Paint(fn)


def tidy(p, fn, *a, **k):
    """Build a round vessel, then drop the kit's stepped filling: its corners stand
    through the 67 degree facets and darken them. A plain core shades the neighbours."""
    n = len(p.boxes)
    fn(p, *a, **k)
    p.boxes[n:] = [b for b in p.boxes[n:] if any(b.paint.values())]


# ---- the model ---------------------------------------------------------------------
def corner(b, m, k, n):
    """A pedestal on its spread foot, and the claw that pivots on it."""
    sx, sz = ((1, -1), (-1, -1), (-1, 1), (1, 1))[k]                # the way to the middle: SW, SE, NE, NW
    x, z = 144 - 102 * sx, 144 - 102 * sz
    b.box((x - 30, 0, z - 30), (x + 30, 5, z + 30), fill("graphite", .9) + bolts(y=1, pitch=8), up=fill("char", .4) + bolts(y=3, pitch=9, start=4) + bolts(y=-5, pitch=9, start=4) + bolts(x=3, pitch=9, start=4) + bolts(x=-4, pitch=9, start=4))
    side = fill("char", .5) + hseam(8, 36) + bolts(y=5, pitch=5) + bolts(y=39, pitch=5) + box(0, 14, 200, 5, "white", 0)
    for i in range(8):
        side += text(n, 6 + i * 20, 23)
    b.box((x - 16, 5, z - 16), (x + 16, 57, z + 16), None)
    tidy(b, vcyl, (x, z), 24, 5, 58, side, fill("char", .5) + chequer() + bolts(y=6, pitch=7), n=8, rim=False)
    r2 = math.sqrt(.5)
    e, w = (sx * r2, 0, sz * r2), (sz * r2, 0, -sx * r2)            # inward, and across
    P = (x + 8 * e[0], 69, z + 8 * e[2])
    ang = math.degrees(math.atan2(-e[2], e[0]))
    for q in (-1, 1):                                               # clevis cheeks
        c = [P[i] + w[i] * q * 10 for i in range(3)]
        X, Z = round(c[0]), round(c[2])
        b.box((X - 10, 57, Z - 2), (X + 10, 76, Z + 2), fill("char", .8) + box(None, 4, 7, 7, "steel", .4) + bolts(y=-3, pitch=5), rot=("y", ang, (X, 57, Z)))
    a = m.part("claw%d" % k, anim=anim("swing", tuple(round(v, 4) for v in P), tuple(round(v, 6) for v in (e[2], 0, -e[0])), "progress", scale=63, offset=-11))

    def put(r, y, q=0):
        return [P[i] + e[i] * r + w[i] * q + UP[i] * y for i in range(3)]
    for q in (-1, 1):
        c = put(AR + AW / 2, AY + AH / 2, q * 6.5)
        # t x u is the outward side; along +e it is -w, so the two cheeks are drawn mirrored
        t = e if q < 0 else tuple(-v for v in e)
        s = sheet(a, c, t, UP, AW, AH, claw(n, q > 0), claw(n, q < 0, True))
        s.clean = True
    for i, ((r0, y0), (r1, y1)) in enumerate(zip(PROFILE, PROFILE[1:])):
        L = math.hypot(r1 - r0, y1 - y0)
        u = tuple(e[j] * (r1 - r0) / L + UP[j] * (y1 - y0) / L for j in range(3))
        nn = (-(y1 - y0) / L, (r1 - r0) / L)                        # outward, left of the way we go round
        c = put((r0 + r1) / 2 - nn[0] * .5, (y0 + y1) / 2 - nn[1] * .5)
        t = tuple(-v for v in w)
        n_ = (t[1] * u[2] - t[2] * u[1], t[2] * u[0] - t[0] * u[2], t[0] * u[1] - t[1] * u[0])
        if sum(n_[j] * (e[j] * nn[0] + UP[j] * nn[1]) for j in range(3)) < 0:
            t = w
        tip = i == 5
        pa = fill("rubber", 1.2) + slots((0, 0, -1)) if tip else fill("white", -.3) + (bolts(x=2, pitch=8) + bolts(x=-3, pitch=8) if L > 24 else fill("white", -.3))
        sheet(a, c, t, u, 13, max(1, round(L)), pa)
    # counterweight: a stack of cast slabs hung behind the pivot
    c = put(-25, 4)
    X, Z = round(c[0]), round(c[2])
    a.box((X - 10, 62, Z - 11), (X + 10, 86, Z + 11), fill("graphite", 1) + hseam(5, 11, 17) + bolts(x=2, pitch=6, start=2) + bolts(x=-3, pitch=6, start=2), rot=("y", ang, (X, 62, Z)), up=fill("graphite", 1.6) + bolts(y=3, pitch=7))
    c = put(9, 88)
    X, Z = round(c[0]), round(c[2])
    lamp(a, (X - 2, round(c[1]), Z - 2), (X + 2, round(c[1]) + 3, Z + 2), "red", 0)


def leaf(m, east):
    name = "leaf_east" if east else "leaf_west"
    mx = (lambda x0, x1: (S - x1, S - x0)) if east else (lambda x0, x1: (x0, x1))
    d = m.part(name, anim=anim("swing", (S - HX if east else HX, HY, 144), (0, 0, 1), "progress", scale=-97 if east else 97))

    def bx(x0, y0, z0, x1, y1, z1, paint, **kw):
        a, c = mx(x0, x1)
        return d.box((a, y0, z0), (c, y1, z1), paint, **kw)
    meet, hinge = ("west", "east") if east else ("east", "west")
    bx(68, 53, 100, 143, 66, 188, None), bx(99, 53, 68, 143, 66, 220, None)          # what fills it, for shading
    bx(67, 53, 68, 143, 66, 220, None, up=leaf_top(east), down=leaf_under(east), solid=False)
    edge = fill("char", .5) + hseam(3, 9) + bolts(y=6, pitch=6)
    bx(142, 53, 68, 143, 66, 220, None, solid=False, **{meet: fill("char", .3) + hazard(0, 0, 152, 13, 6) + box(0, 5, 152, 3, "rubber", .5)})
    bx(98, 53, 68, 143, 66, 69, None, north=edge, solid=False), bx(98, 53, 219, 143, 66, 220, None, south=edge, solid=False)
    bx(67, 53, 112, 68, 66, 176, None, solid=False, **{hinge: edge})
    r2, q = math.sqrt(.5), 1 if east else -1
    for s in (-1, 1):
        out = (q * r2, 0, s * r2)
        t = (out[2], 0, -out[0])
        sheet(d, [144 + out[0] * 75.5, 59.5, 144 + out[2] * 75.5], t, UP, 64, 13, edge)
    g = fill("white", -.1) + hseam(4) + bolts(y=2, pitch=7)
    for z in (106, 170):                                            # hinge girders, let into the leaf and round the shaft
        bx(52, 52, z, 74, 72, z + 12, fill("white", -.1) + bolts(y=2, pitch=6), north=fill("white", -.1) + hubs(not east), south=fill("white", -.1) + hubs(east))
        bx(74, 66, z, 130, 72, z + 12, g, up=fill("white", .1) + bolts(y=2, pitch=8) + bolts(y=-3, pitch=8) + shade(0, 5, 56, 2, -.8))
        bx(78, 47, z + 1, 136, 53, z + 11, fill("white", -.8) + hseam(2))
    for z in (84, 204):
        lug(d, mx(118, 120)[0], 66, z - 2, "x", "char", 1.4, 8)
    return d


def hubs(flip):
    def fn(f):
        for j in range(f.h):
            for i in range(f.w):
                x = (f.w - 1 - i if flip else i) + .5
                r = math.hypot(x - 10, j + .5 - 12)
                if r < 8:
                    f.set(i, j, T("steel", 1 if r < 4 else -1.5) if r < 5 else T("char", 1 if r > 7 else .4))
    return Paint(fn)


def silo():
    m = Model("rocket-silo", (9, 9), "none", res=32, contact=0, pose={"work": .3, "progress": 0})
    b = m.part("body")
    # the shaft: floor drawn as depth, lined wall, collar
    b.box((73, 0, 73), (215, 1, 215), None, up=Paint(well), solid=False).raw = True
    cone(b, C, HOLE, HOLE, 1, COLLAR, None, n=8, inside=Paint(lining))
    cone(b, C, RING, RING, DECK, COLLAR, fill("white", -.4) + hseam(3) + bolts(y=6, pitch=8, start=5) + light(None, 5, 10, 3, "amber", 0) + run(9, 7, 5), n=8)
    annulus(b, C, RING, HOLE - 1, COLLAR - 1, up=Paint(rim), n=8)
    # the ring: four side sections and the deck across them
    b.box((10, DECK - 1, 10), (278, DECK, 278), None, up=Paint(deck), solid=False)
    r2 = math.sqrt(.5)
    for k in range(4):
        on(b, k, (72, 0, 14), (216, 8, 50), fill("graphite", .6), out=fill("graphite", .8) + pocket(5, 128, y=2, w=11, h=4, c="white"))
        on(b, k, (64, 8, 10), (224, DECK, 57), fill("char", .2), out=wall(k), down=fill("ink", 0))
        for u, w in ((62, 6), (91, 5), (192, 5), (220, 6)):         # flanged joints between sections
            on(b, k, (u, 4, 6), (u + w, DECK + 2, 12), fill("char", .8) + bolts(x=1, pitch=5), out=fill("char", .8) + bolts(x=1, pitch=5) + bolts(x=-2, pitch=5))
        on(b, k, (96, 6, 1), (192, 12, 10), fill("char", .5) + hseam(2), out=fill("char", .3) + hazard(0, 0, 96, 6, 4), up=fill("steel", .3) + slots((.8, 0, -1.6), "h" if k % 2 else "v") + frame("char", .8, 1))
        on(b, k, (96, 35, 4), (192, DECK + 1, 12), fill("white", -.2) + hseam(3), out=fill("white", .1) + bolts(y=4, pitch=8), down=fill("graphite", 0))
        ex, ez = ((-r2, r2), (r2, r2), (r2, -r2), (-r2, -r2))[k]    # splayed wall behind each pedestal
        sheet(b, (144 + ex * 151, 24, 144 + ez * 151), (ez, 0, -ex), UP, 78, 32, fill("char", .1) + hseam(3) + louvre(3, 10, 9, 15) + louvre(66, 10, 9, 15))
        for u0, u1 in ((66, 92), (196, 222)):
            on(b, k, (u0, DECK, 12), (u1, DECK + 17, 13), painters.rail("safety", -.5, 13), solid=False)
        corner(b, m, k, "C%d" % (k + 1))
    leaf(m, False), leaf(m, True)
    for z, sgn in ((52, 1), (222, -1)):                             # locks over the meeting edge, north and south
        b.box((126, DECK, z), (162, 70, z + 14), fill("char", .7) + hseam(4) + bolts(y=2, pitch=5), up=fill("char", 1) + hazard(3, 3, 30, 8, 4),
              south=fill("char", .7) + hazard(3, 5, 30, 8, 4) + light(None, 17, 12, 3, "red", 0), north=fill("char", .7) + hazard(3, 5, 30, 8, 4) + light(None, 17, 12, 3, "red", 0))
    # blast ducts, north and south: raised coamings, a fan turning under each grating
    for i, (x, z) in enumerate(((74, 14), (164, 14), (74, 238), (164, 238))):
        b.box((x, DECK, z), (x + 50, DECK + 10, z + 36), fill("char", .6) + hseam(3) + bolts(y=5, pitch=7), up=Paint(duct))
        f = m.part("fan%d" % i, anim=anim("spin", (x + 25, 0, z + 18), (0, 1, 0), "work", scale=300))
        f.box((x + 11, DECK + 10, z + 4), (x + 39, DECK + 11, z + 32), None, up=fan("steel", -1.2, 7), solid=False)
    # hinge gear, east and west: shaft in three bearings, a gearcase at each end; oxidiser tank behind
    for east in (0, 1):
        q = (lambda x0, x1: (S - x1, S - x0)) if east else (lambda x0, x1: (x0, x1))
        hx = S - HX if east else HX

        def bx(x0, y0, z0, x1, y1, z1, paint, **kw):
            a, c = q(x0, x1)
            b.box((a, y0, z0), (c, y1, z1), paint, **kw)
        hcyl(b, "z", (HY, hx), 5, 92, 196, lambda a: ("steel", .8 - .8 * (a % 26 == 0)))
        for z in (92, 122, 154, 184):
            bx(54, DECK, z, 70, 69, z + 12, fill("char", .6) + bolts(y=2, pitch=4) + hseam(9), up=fill("char", 1) + bolts(y=2, pitch=4) + bolts(y=-3, pitch=4))
        for z in (72, 196):
            bx(44, DECK, z, 72, 74, z + 20, fill("char", .4) + hseam(6, 26) + bolts(y=3, pitch=5) + louvre(None, 11, 14, 11) + text("G%d" % (1 + (z > 100) + 2 * east), 3, 28), up=fill("char", .8) + bolts(y=2, pitch=6) + bolts(y=-3, pitch=6))
        for z in (82, 206):
            lug(b, q(57, 59)[0], 74, z - 1, "z", "char", 1.5, 8)
        side = lambda a: ("char", .6) if a in (10, 11, 34, 35, 60, 61, 84, 85) else ("white", .5 if a % 24 else -1)         # noqa: E731
        end = brushed(.2) + smudge(12, 12, 12, 12, -.4)
        tidy(b, hcyl, "z", (56, S - 28 if east else 28), 12, 96, 192, side, (end, end))
        bx(20, 48, 97, 36, 64, 191, None)
        for z in (106, 180):
            bx(18, DECK, z - 4, 38, 50, z + 4, fill("char", .4) + bolts(y=2, pitch=5))
        tx = S - 28 if east else 28
        for z in (88, 200):
            pipe(b, [(tx, 56, 95 if z < 144 else 193), (tx, 56, z), (tx, 42, z)], 5, "stainless", -.3)
    for k in range(4):                                              # a ladder up each side
        on(b, k, (213, 4, 4), (221, DECK + 17, 6), None, out=painters.ladder("safety", -.5), back=painters.ladder("safety", -.5), solid=False)
    return m


def duct(f):
    """A blast duct: heat-blued rim, bearing bars over the dark."""
    frame("char", .9, 3)(f)
    for j in range(3, f.h - 3):
        for i in range(3, f.w - 3):
            k = (j - 3) % 5
            f.set(i, j, T("steel", -.4) if k == 0 else T("ink", 0) if (i - 3) % 11 else T("steel", -1.4))
    smudge(f.w / 2, f.h / 2, f.w * .6, f.h * .7, -.8)(f)


# ==== rocket-silo-rocket ==== from fp-rocket-silo/rocket.py
# The rocket the silo builds: a clustered freight booster. Eight stock tanks round a
# core make the first stage, one engine under each; an open truss lets the second
# stage light; the cargo bay is as wide as the stage below it. Clean, sealed, new.

C_ROCKET = (64, 64)
SKIRT, TANK, SPIDER, TRUSS, STAGE, FLARE, BAY, NOSE, TIP = 28, 56, 202, 210, 238, 304, 316, 388, 478
RING_ROCKET = 41                                          # how far out the tanks and engines stand


def crinkle(d=0):
    """Thermal blanket: gold film, creased."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                v = noise(x * 1.4 + y * .5, y, 3, 7) + .6 * noise(x - y, y * 1.6, 5, 9)
                f.set(x, y, T("dullfoil", d + 2.6 * (v - .8) + (.9 if h01(x, y, 6) > .9 else 0)))
    return Paint(fn)


def skirt(f):
    """The tail: dark plate, a scorched lip, a hold-down pad at each corner, access doors."""
    n = f.w // 16
    fill("graphite", 1.5)(f), hseam(5, 22)(f), bolts(y=3, pitch=6)(f), bolts(y=26, pitch=6)(f)
    for i in range(16):
        x = i * n
        vseam(x)(f) if i % 2 else None
    for q in range(4):
        x = q * f.w // 4 + f.w // 8 + n // 2 - 8
        f.rect(x, 8, 16, 12, T("steel", -.3)), f.rect(x + 1, 9, 14, 10, T("steel", .6)), f.rect(x + 4, 12, 8, 4, T("ink", 0))
        for a, b in ((2, 10), (13, 10), (2, 17), (13, 17)):
            f.set(x + a, b, T("graphite", 0))
    for q in (0, 2):                                        # a way in for the engine crew, north and south
        door((f.w // 2 + q * f.w // 4) % f.w + n // 2 - 6, 3, 12, 22, d=.3)(f)
    for x in range(f.w):                                    # heat from below
        for y in range(18, f.h):
            add(f, x, y, -.12 * (y - 17) * (.5 + noise(x, y, 7, 3)))


def tank(i):
    """One stock tank: white or graphite in turn, weld rings, a frost line."""
    dark = i % 2
    def fn(f):
        fill("graphite", 1.7)(f) if dark else fill("white", .9)(f)
        hseam(20, 58, 96, 132)(f)
        for y in range(f.h):
            for x in range(f.w):
                if not dark and y < 58:
                    add(f, x, y, .35)
        f.rect(0, 0, f.w, 3, T("steel", .4)), f.rect(0, f.h - 4, f.w, 4, T("steel", 0))
        text("T%d" % (i + 1), f.w // 2 + 2, 64, "stencil" if dark else "ink", .4)(f)
    return Paint(fn)


def stage(f):
    """Second stage: bare metal barrel sections, a black band, the raceway's shadow."""
    brushed(.5)(f), hseam(20, 48)(f), bolts(y=19, pitch=5)(f)
    n = f.w // 16
    for i in range(16):
        vseam(i * n)(f) if i % 2 else None
    f.rect(0, 0, f.w, 4, T("graphite", 1.6))
    foil = crinkle(.2)(type(f)(f.w, 14, pal=f.pal))
    for y in range(14):
        f.px[f.h - 14 + y] = foil.px[y]
    f.rect(0, f.h - 15, f.w, 1, T("graphite", .2))


def bay(f):
    """Cargo bay: white panels, two loading doors, the freighter's number down its side."""
    n = f.w // 16
    fill("white", .9)(f), hseam(3, 40)(f), bolts(y=1, pitch=6)(f), bolts(y=-3, pitch=6)(f)
    for i in range(16):
        if i % 4 == 2:
            vseam(i * n)(f)
    for q in range(2):
        x = (f.w // 2 + q * f.w // 2) % f.w + n // 2 - 17                # south, and north across the join
        for k in (0, f.w) if x < 0 else (0,):
            door(x + k if x + k != 0 else 1, 8, 34, 56, handle=False, d=.25)(f)
            f.rect(x + k + 16, 10, 2, 52, T("graphite", .8))
            hazard(x + k + 1, 59, 32, 4, 4)(f)
            for a in (4, 28):
                f.rect(x + k + a, 14, 2, 4, T("steel", 0)), f.rect(x + k + a, 48, 2, 4, T("steel", 0))
    for q in (1, 3):
        x = q * f.w // 4 + n // 2 - 13
        big("TP", x + 1, 12, 3, "ink", .6)(f), big("01", x + 1, 32, 3, "ink", .6)(f)
        text("40T", x + 7, 54, "ink", .4)(f)


def lattice(f):
    """The open truss between stages."""
    for y in range(f.h):
        for x in range(f.w):
            u = y / (f.h - 1) * f.w / 2
            on = y < 3 or y > f.h - 4 or abs(x + .5 - u) < 1.6 or abs(f.w - x - .5 - u) < 1.6
            f.set(x, y, T("steel", .5 if y in (0, f.h - 3) else 0) if on else None)


def bell(f):
    for y in range(f.h):
        for x in range(f.w):
            f.set(x, y, T("steel", -.2 - 1.6 * y / f.h + (.9 if y % 6 == 0 else 0)) if y > 5 else T("copper", -.5 - .3 * (y % 2)))


def mouth(f):
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            r = math.hypot(x + .5 - c, y + .5 - c) / c
            f.set(x, y, T("steel", .4) if r > .86 else T("ink", 0) if r < .45 else T("graphite", -.6 + 1.2 * r))


def rocket():
    m = Model("rocket-silo-rocket", (4, 4), "none", res=32, contact=0)
    b = m.part("body")
    # engines: one under each tank
    for i in range(8):
        a = math.tau * i / 8
        c = (C_ROCKET[0] + RING_ROCKET * math.sin(a), C_ROCKET[1] + RING_ROCKET * math.cos(a))
        cone(b, c, 12, 6, 0, SKIRT, Paint(bell), n=8)
        x, z = round(c[0]), round(c[1])
        b.box((x - 12, 1, z - 12), (x + 12, 2, z + 12), None, down=round_cap(Paint(mouth), 11.6, 8), solid=False).raw = True
    cone(b, C_ROCKET, 12, 6, 4, SKIRT, Paint(bell), n=8)
    tidy(b, vcyl, C_ROCKET, 55, SKIRT, TANK, Paint(skirt), fill("graphite", 1) + bolts(y=8, pitch=9), down=None, rim=False)
    b.box((9, SKIRT, 9), (119, SKIRT + 1, 119), None, down=round_cap(fill("graphite", .2) + hseam(20, 50, 80) + vseam(20, 50, 80), 55.2), solid=False).facet = "lrtb"
    # first stage: eight tanks round a core
    b.box((34, TANK, 34), (94, SPIDER, 94), None, side=fill("graphite", -.4))
    for i in range(8):
        a = math.tau * i / 8
        c = (round(C_ROCKET[0] + RING_ROCKET * math.sin(a)), round(C_ROCKET[1] + RING_ROCKET * math.cos(a)))
        tidy(b, vcyl, c, 14, TANK, SPIDER, tank(i), n=8)
    # the spider beam that ties their heads, the truss, the vacuum engine seen through it
    tidy(b, vcyl, C_ROCKET, 55, SPIDER, TRUSS, fill("steel", -.2) + hseam(3) + bolts(y=5, pitch=6), fill("alu", -1.2) + bolts(y=12, pitch=8) + bolts(y=-13, pitch=8) + vseam(28, 81) + hseam(28, 81), down=("graphite", 0), rim=False)
    cone(b, C_ROCKET, 48, 40, TRUSS, STAGE, Paint(lattice), n=8, inside=Paint(lattice))
    cone(b, C_ROCKET, 20, 9, TRUSS + 1, STAGE - 4, Paint(bell), n=8)
    b.box((24, STAGE - 3, 24), (104, STAGE - 2, 104), None, down=round_cap(crinkle(-.6), 40), solid=False)
    # second stage, cargo bay, nose
    tidy(b, vcyl, C_ROCKET, 40, STAGE, FLARE, Paint(stage), None, down=("graphite", 0))
    cone(b, C_ROCKET, 40, 45, FLARE, BAY, fill("graphite", 1.6) + hseam(3))
    tidy(b, vcyl, C_ROCKET, 45, BAY, NOSE, Paint(bay), None)
    r = [45, 43, 36.5, 25, 11, 3]
    y = [NOSE, NOSE + 20, NOSE + 46, NOSE + 69, NOSE + 84, TIP]
    for k in range(5):
        dark = k > 2
        cone(b, C_ROCKET, r[k], r[k + 1], y[k], y[k + 1], (fill("graphite", 1.7) if dark else fill("white", .95)) + (hseam(-3) if k < 3 else NOTHING), n=16)
    b.box((56, NOSE + 60, 56), (72, NOSE + 83, 72), fill("graphite", 1.5)).raw = True      # shows dark through the joints of the cone
    b.box((60, TIP - 1, 60), (68, TIP + 1, 68), fill("steel", .4))
    # cable raceway up one side, from the tail to the bay
    for dx in (-1, 1):
        b.box((C_ROCKET[0] + (40 if dx > 0 else -46), STAGE + 4, 60), (C_ROCKET[0] + (46 if dx > 0 else -40), BAY + 6, 68), fill("graphite", 1.7) + hseam(18, 40, 62))
    return m


MODELS = {
    "rocket-silo": silo,
    "rocket-silo-rocket": rocket,
}
