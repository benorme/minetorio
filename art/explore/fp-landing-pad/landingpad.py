"""Cargo landing pad: an offshore helideck set down on dry land. An octagonal
steel deck stands clear of a ring of store modules; a safety net flares out all
round it; four lattice legs carry the lot, as they do a jack-up barge. Four
cradle arms on the deck rise and close on a pod. The same from every side."""
import math
import painters
from kit import Model, anim
from kit.paint import Paint, at, emit
from painters import (T, add, bolts, box, castings, door, fill, frame, h01, hazard, hseam, light, louvre, noise, pocket, rail, shade, text, vseam, _G)
from shapes import annulus, cone, hcyl, ladder_at, lug, round_cap, sheet, vcyl

painters.ERA["cargo-landing-pad"] = painters.LATE
O = 128                                             # the middle of the pad
R, NET = 108, 126                                   # deck and net, from the middle to a flat
SKID, SILL, HEAD, ROOF, UNDER, DECK = 3, 9, 30, 40, 48, 54
FACE, BACK, BAY = 120, 102, 96                      # store front, back of its bays, half the bays' run
LEG, TOP = 111, 84                                  # leg centres out from the middle, leg top
RT2 = math.sqrt(2)

gr = fill("graphite", 1)
cr = lambda d=.0: fill("cream", d)                  # noqa: E731
NAMES = ("south", "east", "north", "west")


# ---- four sides from one drawing ---------------------------------------------------
def spot(k, u, v):
    """u along side k to the right as seen from outside, v out from the middle."""
    return ((O + u, O + v), (O + v, O - u), (O - u, O - v), (O - v, O + u))[k]


def turned(paint, k):
    """A plan drawn with v down the page, laid on side k."""
    def fn(f):
        w, h = (f.w, f.h) if k % 2 == 0 else (f.h, f.w)
        g = paint(type(f)(w, h, pal=f.pal))
        for y in range(f.h):
            for x in range(f.w):
                i, j = ((x, y), (w - 1 - y, x), (w - 1 - x, h - 1 - y), (y, h - 1 - x))[k]
                f.px[y][x] = g.px[j][i]
    return Paint(fn)


def put(p, k, u, y, v, paint=None, *, out=None, inn=None, left=None, right=None, up=None, down=None, only=None, **kw):
    """A box on side k: u, y and v are (from, to) pairs."""
    (a, c), (b, d) = spot(k, u[0], v[0]), spot(k, u[1], v[1])
    n = {"out": NAMES[k], "right": NAMES[(k + 1) % 4], "inn": NAMES[(k + 2) % 4], "left": NAMES[(k + 3) % 4], "up": "up", "down": "down"}
    f = {n[s]: q for s, q in (("out", out), ("inn", inn), ("left", left), ("right", right), ("down", down)) if q}
    if up:
        f["up"] = turned(up, k)
    return p.box((min(a, b), y[0], min(c, d)), (max(a, b), y[1], max(c, d)), paint, only=only and [n[s] for s in only], **f, **kw)


# ---- the deck ------------------------------------------------------------------------
def octo(x, y):
    return max(abs(x), abs(y), (abs(x) + abs(y)) / RT2)


def big(s, x, y, m, d):
    """Deck letters, twice the usual size, worn."""
    def fn(f):
        X = x
        for c in s:
            for j, r in enumerate(_G[c]):
                for i, q in enumerate(r):
                    for a, b in ((0, 0), (1, 0), (0, 1), (1, 1)):
                        X1, Y1 = X + 2 * i + a, y + 2 * j + b
                        if q == "#" and h01(X1, Y1, 3) < .97:
                            f.set(X1, Y1, T(m, d))
            X += 8
    return Paint(fn)


def plating(f):
    """Tread plate in bolted panels, a white line round it, the aiming ring, the
    landing grid, and the soot that pods leave."""
    c = f.w / 2
    for j in range(f.h):
        for i in range(f.w):
            x, y = i + .5 - c, j + .5 - c
            o, r = octo(x, y), math.hypot(x, y)
            if o > R:
                f.set(i, j, None)
                continue
            u, v = max(abs(x), abs(y)), min(abs(x), abs(y))
            gx, gy = int(abs(x)) % 36, int(abs(y)) % 36
            t, d = "char", -.35 + .5 * (h01(int(x // 36), int(y // 36), 4) - .5)
            if j % 2 == 0 and (i + 2 * (j // 2 % 2)) % 4 == 0:
                d += .55
            if gx == 0 or gy == 0:
                d -= 1.1
            elif (gx in (2, 34) and gy % 8 == 4) or (gy in (2, 34) and gx % 8 == 4):
                d += 1.2                                         # panel bolts
            if 57 <= r < 66:                                     # the aiming ring
                if noise(x + 200, y + 200, 3, 2) + .5 * h01(i, j, 6) < 1.12:     # rubbed thin
                    t, d = "cream", 1.2 + .35 * (noise(x + 300, y + 300, 5, 7) - .5) - (1.6 if gx == 0 or gy == 0 else 0)
            if 93 <= o < 95:                                     # the deck line
                t, d = "stencil", .4 if noise(x + 200, y + 200, 5, 12) < .75 else -1
            if o >= 101:                                         # coaming, in the family's paint
                t, d = "cream", .9 - (1.8 if int(o) == 101 else 0) + (.7 if o > R - 1.2 else 0)
            f.set(i, j, T(t, d))
            if t != "cream" or r < 70:                           # soot, thickest round the grid and thrown outward
                a = math.atan2(y, x)
                k = max(0, 1 - max(0, r - 22) / (44 + 34 * noise(a * 9 + 40, 3, 1.0, 8)))
                add(f, i, j, -1.5 * k * (.6 + .8 * noise(x + 300, y + 300, 9, 6)))


def grid(f):
    """The landing grid: a perforated round plate in four leaves that part to
    drop a pod's load into the stores, inside a lit seat."""
    c = f.w / 2
    for j in range(f.h):
        for i in range(f.w):
            x, y = i + .5 - c, j + .5 - c
            r = math.hypot(x, y)
            t = T("graphite", 1.6)
            if r < 23:
                t = T("steel", -1.3)
                if i % 4 in (1, 2) and j % 4 in (1, 2) and r < 20.5:
                    t = T("ink", 0)
                if min(abs(x), abs(y)) < 1:
                    t = T("ink", 0)
                elif min(abs(x), abs(y)) < 3:
                    t = T("safety", .1) if max(abs(x), abs(y)) > 11 and int(max(abs(x), abs(y))) // 3 % 2 else T("steel", -.4)
            elif r < 25:
                t = ("cold", 5, 1)
            elif r > 29:
                t = T("cream", 1.6)
            f.set(i, j, t)


def lamps(f):
    """Green edge lights, sixteen feet apart, let into the coaming."""
    c = f.w / 2
    for q in range(8):
        a = math.tau * q / 8
        for s in (-33, -11, 11, 33):
            x, y = 104.5 * math.sin(a) + s * math.cos(a), 104.5 * math.cos(a) - s * math.sin(a)
            i, j = math.floor(c + x), math.floor(c + y)
            f.rect(i - 1, j - 1, 3, 3, T("graphite", .5))
            f.rect(i - (x < 0), j - (y < 0), 2, 2, ("go", 0, 1))


def edge(i):
    """The deck's edge beam: cream channel over a dark flange."""
    return cr(.7) + hseam(4) + box(0, 5, 200, 1, "graphite", 1) + bolts(y=2, pitch=9) + light(None, 2, 4, 1, "go", 0)


def net(up):
    """Safety net on a tube frame, cut out."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                X = abs(x + .5 - f.w / 2)
                on = y < 2 or y >= f.h - 1 or X % 22 < 1
                m = (x + y) % 6 == 0 or (x - y) % 6 == 0
                f.set(x, y, T("cream", (.9 if up else 0) + (.4 if y == 0 else 0)) if on else T("steel", .5 if up else -1) if m else None)
    return Paint(fn)


def gusset(f):
    """A net bracket: a tapered plate with lightening holes. Left is the deck's edge."""
    for y in range(f.h):
        for x in range(f.w):
            top, low = (f.h - 1) * (1 - x / f.w) * .62, f.h - 1 - (x / f.w) * f.h * .85
            on = top <= y <= low and (x - 5) ** 2 + (y - 9) ** 2 > 5
            f.set(x, y, T("cream", -.1 if y < top + 1 else -.9) if on else None)


# ---- the stores ------------------------------------------------------------------------
def fascia(k):
    """Three modules' heads, coupled: seams, castings, stencils, a lamp a bay."""
    def fn(f):
        cr(.2)(f)
        for n in range(3):
            X = 64 * n
            (at(X, 0, 64, 10, castings("graphite", 1, 5)))(f)
            text("S%d" % (3 * k + n + 1), X + 9, 3, "ink")(f)
            text(("6T", "LP1", "6T")[n], X + (46 if n != 1 else 42), 3, "ink")(f)
            light(X + 14 + 10, 8, 6, 1, "room", 4)(f)
            light(X + 46 - 8, 8, 6, 1, "room", 4)(f)
        (vseam(63, 127) + hseam(7) + bolts(y=1, pitch=8, start=9))(f)
    return Paint(fn)


def stock(k):
    """What the bays hold: cartons and flasks on lit racks, six bays to a side."""
    def fn(f):
        for n in range(6):
            X = 32 * n
            for j in range(f.h):
                f.rect(X, j, 32, 1, ("room", 3 if j < 3 else 2 if j < 8 else 1, 1))
            f.rect(X, 9, 32, 1, T("graphite", 1.6))
            for s, (y, h) in enumerate(((3, 6), (12, 9))):
                q = int(3 * h01(k * 6 + n, s, 3))
                if q == 0:                                       # flasks
                    for i in range(5):
                        f.rect(X + 5 + i * 5, y, 3, h, T("stainless", .5)), f.rect(X + 5 + i * 5, y, 3, 1, T("graphite", 1)), f.rect(X + 7 + i * 5, y, 1, h, T("stainless", -1))
                elif q == 1:                                     # cartons
                    for i in range(2):
                        f.rect(X + 5 + i * 12, y + i, 10, h - i, T("canvas", .8 + i)), f.rect(X + 9 + i * 12, y + i, 2, h - i, T("canvas", 2.4)), f.rect(X + 14 + i * 12, y + i, 1, h - i, T("canvas", -1))
                else:                                            # plate and coil
                    for i in range(3):
                        f.rect(X + 5 + i * 8, y + 1, 6, h - 1, T("copper", .3 if i != 1 else -.6)), f.rect(X + 7 + i * 8, y + 3, 2, max(1, h - 5), T("ink"))
    return Paint(fn)


def rollers(f):
    """Roller sill: goods run out over it to an inserter's reach."""
    for y in range(f.h):
        for x in range(f.w):
            f.set(x, y, T("steel", (.5, 1.3, -.4, -2)[y % 4]) if x % 32 not in (0, 31) else T("graphite", 1.3))
    f.rect(0, f.h - 2, f.w, 2, T("cream", 1.4))


shutter = Paint(lambda f: [f.set(x, y, T("cream", (.5, .1, -.9)[y % 3])) for y in range(f.h) for x in range(f.w)] and None)


def truss(f):
    """One face of a lattice leg: toothed chords, laced bracing, cut out."""
    P = 17
    for y in range(f.h):
        for x in range(f.w):
            chord = x < 2 or x > f.w - 3
            k = (y % P) / P * (f.w - 1)
            brace = abs(x - (k if y // P % 2 else f.w - 1 - k)) < 1.1 or y % P == 0
            f.set(x, y, T("galv", (.9 if y % 3 else -1.1) if x in (0, f.w - 1) else 0) if chord else T("galv", -.5) if brace else None)


def crown(f):
    """The open top of a leg: four chords, a cross brace."""
    for y in range(f.h):
        for x in range(f.w):
            e = min(x, y, f.w - 1 - x, f.h - 1 - y)
            f.set(x, y, T("galv", .3) if e < 2 else T("galv", -.4) if abs(x - y) < 1.5 or abs(f.w - 1 - x - y) < 1.5 else None)


def doors(f):
    """A module's end: two leaves, four locking bars, hinges."""
    cr(0)(f)
    (hseam(9) + vseam(12, y0=10))(f)
    for x in (3, 8, 15, 20):
        f.rect(x, 10, 1, f.h - 11, T("steel", .6))
        f.rect(x - 1, 21, 3, 1, T("graphite", 1.5))
        f.rect(x - 1, 11, 3, 1, T("graphite", 1.5)), f.rect(x - 1, f.h - 3, 3, 1, T("graphite", 1.5))
    f.rect(9, 20, 5, 3, T("steel", .2))
    text("S", 2, 2, "ink")(f)
    light(16, 4, 4, 1, "room", 4)(f)


def ram(f):
    """Jacking ram: a dark barrel below, a bright rod above."""
    f.rect(0, 0, f.w, f.h, T("steel", 1.4))
    f.rect(f.w - 1, 0, 1, f.h, T("steel", -.4))
    f.rect(0, 8, f.w, f.h - 8, T("graphite", 1.5))
    f.rect(0, 8, f.w, 1, T("cream", 1.4))


def lattice8(f):
    """Struts between the stores and the deck, with the store lights behind."""
    for y in range(f.h):
        for x in range(f.w):
            z = x % 16
            on = abs(z - y) < 1.2 or abs(16 - z - y) < 1.2 or y in (0, f.h - 1)
            f.set(x, y, T("graphite", 2) if on else ("room", 1, 1) if 2 < y < 5 else T("ink", 0))


def pad():
    m = Model("cargo-landing-pad", (8, 8), "none", res=32, contact=0, pose={"work": .3})
    b = m.part("body")

    # ---- the ring of stores: a skid, a sill, six bays a side, a coupled head
    pk = pocket(24, 86, 130, 192, y=1, w=14, h=3, c="cream")
    b.box((O - 122, SKID, O - 122), (O + 122, SILL, O + 122), None, side=fill("graphite", .7) + Paint(lambda f: [add(f, x, 0, .9) for x in range(f.w)] and None) + pk)
    for k in range(4):
        put(b, k, (-BAY, BAY), (SILL, SILL + 3), (BACK, 127), None, out=fill("graphite", 1.4) + Paint(lambda f: [f.rect(x + 1, 0, 30, 1, T("cream", 1.6)) for x in range(0, f.w, 32)] and None), up=Paint(rollers), solid=False)
        put(b, k, (-BAY, BAY), (SILL + 3, HEAD), (BACK - 1, BACK), None, out=Paint(stock(k).fn), solid=False)
        put(b, k, (-BAY, BAY), (HEAD, ROOF), (BAY, FACE), None, out=fascia(k), down=fill("graphite", .6), up=fill("char", -.2) + painters.chequer() + Paint(lambda f: [f.rect(0, f.h - 3, f.w, 3, T("cream", 1.2))] and None) + vseam(63, 127))
        for n in range(7):
            u = -BAY + 32 * n
            a, c = max(-BAY, u - 4), min(BAY, u + 4)
            post = cr(.1) + (box(None, 0, 2, 99, "graphite", 1) if n % 2 == 0 else light(None, 5, 2, 1, "go", 0) + box(None, 9, 4, 6, "graphite", .8))
            put(b, k, (a, c), (SILL + 3, HEAD), (BACK, FACE), None, out=post, left=cr(-.5) if n else None, right=cr(-.5) if n < 6 else None)
        for n, drop in ((1, 18), (4, 18), (3, 7)):              # roller shutters, shut or part shut
            u = -BAY + 32 * n
            put(b, k, (u + 4, u + 28), (HEAD - drop, HEAD), (BACK + 11, BACK + 12), None, out=shutter + (box(None, -1, 24, 2, "graphite", 1.4) + text("%d" % (n + 1), 10, 5, "ink") if drop > 9 else box(None, -1, 24, 2, "safety", .3)), solid=False)
        # goods waiting on the sill
        for u, w, h, mat in ((-84, 13, 9, "canvas"), (46 - 128 + 60, 9, 11, "stainless"), (68, 15, 8, "graphite")):
            tote = fill(mat, .6) + hseam(2) + box(None, 3, 3, 2, "ink")
            put(b, k, (u, u + w), (SILL + 3, SILL + 3 + h), (BACK + 6, BACK + 17), tote, down=None, up=fill(mat, 1.2) + frame(mat, .3, 1))
        # handrails on the corner roofs
        for s in (-1, 1):
            lo, hi = sorted((s * 58, s * BAY))
            put(b, k, (lo, hi), (ROOF, ROOF + 15), (FACE - 2, FACE - 1), rail("safety", -.3, 12), only=("out", "inn"), solid=False)

    # ---- corners: a lattice leg on its foot, gripped by two yokes with rams between
    c0, c1 = LEG - 15, LEG + 15
    for k in range(4):
        x, z = spot(k, LEG, LEG)
        yoke = cr(.4) + bolts(y=2, pitch=5) + bolts(y=-4, pitch=5) + castings("graphite", 1.1, 4)
        grip = fill("graphite", 1) + bolts(y=2, pitch=6) + hazard(None, -3, 14, 3, 3)
        throat = lambda c, d: fill(c, d) + frame(c, d + .5, 2) + box(None, None, 20, 20, "ink", 0)        # noqa: E731
        put(b, k, (c0, c1), (36, 48), (c0, c1), None, out=yoke, right=yoke + text("J%d" % (k + 1), 7, 4, "ink") + light(17, 6, 6, 1, "go", 0), inn=yoke, left=yoke, down=gr, up=throat("cream", .8))
        put(b, k, (c0, c1), (5, 17), (c0, c1), None, out=grip, right=grip, inn=grip, left=grip, up=throat("graphite", 1.3))
        put(b, k, (LEG - 14, LEG + 14), (0, 3), (LEG - 14, LEG + 14), fill("char", .3), up=fill("char", .8) + bolts(y=2, pitch=6))
        put(b, k, (LEG - 9, LEG + 9), (3, 5), (LEG - 9, LEG + 9), None, out=gr, inn=gr, left=gr, right=gr)
        for u, v in ((c0 + 1, c1 - 5), (c1 - 5, c1 - 5), (c1 - 5, c0 + 1)):
            put(b, k, (u, u + 4), (17, 36), (v, v + 4), Paint(ram), up=None, down=None, only=("out", "inn", "left", "right"))
        for a, c, d, e, side in ((-9, 9, 8, 9, ("out", "inn")), (-9, 9, -9, -8, ("out", "inn")), (8, 9, -9, 9, ("left", "right")), (-9, -8, -9, 9, ("left", "right"))):
            put(b, k, (LEG + a, LEG + c), (3, TOP), (LEG + d, LEG + e), Paint(truss), only=side, solid=False)
        put(b, k, (LEG - 9, LEG + 9), (TOP - 1, TOP), (LEG - 9, LEG + 9), None, up=Paint(crown), down=Paint(crown), solid=False)
        put(b, k, (LEG - 5, LEG + 5), (2, 64), (c1, c1 + 1), painters.ladder("safety", -.4), only=("out", "inn"), solid=False)
        # a floodlight under the cap, turned on the deck
        a = 45 + 90 * k
        with b.rotated("y", a, (x, TOP - 8, z)):
            b.box((x - 7, TOP - 7, z - 16), (x + 7, TOP - 2, z - 12), gr, north=fill("graphite", .5) + light(1, 1, 5, 3, "room", 4) + light(-2, 1, 5, 3, "room", 4), up=fill("graphite", 1.6))
        # ends of the module runs, and roof between the bays and the deck
        put(b, k, (BAY - 1, BAY), (SILL, ROOF), (BAY, FACE), None, right=Paint(doors), solid=False)
        put(b, k, (-BAY, 1 - BAY), (SILL, ROOF), (BAY, FACE), None, left=Paint(doors), solid=False)
        put(b, k, (39, BAY), (ROOF - 1, ROOF), (39, BAY), None, up=fill("char", -.2) + painters.chequer(), solid=False)

    # ---- the deck, its beam, its net and brackets
    cone(b, (O, O), BAY, BAY, ROOF, UNDER, Paint(lattice8), n=8)
    b.box((O - 90, ROOF, O - 90), (O + 90, UNDER, O + 90), None)
    b.box((O - R, DECK - 1, O - R), (O + R, DECK, O + R), None, up=Paint(plating) + big("40T", R - 55 - 11, R + 55 - 5, "stencil", 1) + big("40T", R + 55 - 11, R - 55 - 5, "stencil", 1) + big("LP1", R - 55 - 11, R - 55 - 5, "stencil", 1) + big("LP1", R + 55 - 11, R + 55 - 5, "stencil", 1) + Paint(lamps), solid=False).facet = "lrtb"
    b.box((O - 104, UNDER, O - 46), (O + 104, DECK - 1, O + 46), None)
    b.box((O - 46, UNDER, O - 104), (O + 46, DECK - 1, O + 104), None)
    b.box((O - 76, UNDER, O - 76), (O + 76, DECK - 1, O + 76), None)
    cone(b, (O, O), R, R, UNDER, DECK, edge, n=8)
    beams = fill("graphite", .9) + vseam(*range(11, 90, 11))
    for a in (0, 45):
        with b.rotated("y", a, (O, UNDER, O)):
            for lo, hi in (((O - 45, UNDER, O + 95), (O + 45, UNDER + 1, O + R)), ((O - 45, UNDER, O - R), (O + 45, UNDER + 1, O - 95)),
                           ((O + 95, UNDER, O - 45), (O + R, UNDER + 1, O + 45)), ((O - R, UNDER, O - 45), (O - 95, UNDER + 1, O + 45))):
                b.box(lo, hi, None, down=beams, solid=False)
    cone(b, (O, O), R, NET, DECK - 2, DECK + 7, net(False), n=8, inside=net(True))
    for q in range(8):
        a = math.tau * q / 8
        e, t = (math.sin(a), 0, math.cos(a)), (math.cos(a), 0, -math.sin(a))
        for s in (-33, 0, 33):
            C = (O + e[0] * (R + 8.5) + t[0] * s, DECK - 1, O + e[2] * (R + 8.5) + t[2] * s)
            sheet(b, C, e, (0, 1, 0), 17, 14, Paint(gusset), painters.NOTHING + Paint(lambda f: (gusset(f), setattr(f, "px", [r[::-1] for r in f.px]))[0]))

    # ---- the landing grid, one pixel proud
    cone(b, (O, O), 30, 30, DECK, DECK + 2, cr(.8), n=16)
    b.box((O - 30, DECK + 1, O - 30), (O + 30, DECK + 2, O + 30), None, up=round_cap(Paint(grid), 30, 16), solid=False).facet = "lrtb"

    # ---- cradle arms: they stand open for a falling pod, then close on its feet
    for k in range(4):
        hinge = 87
        put(b, k, (-13, 13), (DECK, DECK + 2), (hinge - 9, hinge + 11), None, out=gr, inn=gr, left=gr, right=gr, up=fill("graphite", 1.4) + hazard(None, 0, 26, 3, 3) + bolts(y=-3, pitch=5))
        for s in (-1, 1):
            lo, hi = sorted((s * 8, s * 12))
            put(b, k, (lo, hi), (DECK + 2, DECK + 13), (hinge - 5, hinge + 6), fill("char", .8) + bolts(y=2, pitch=4) + bolts(y=-3, pitch=4), down=None)
        x, z = spot(k, 0, hinge)
        ax = ((1, 0, 0), (0, 0, -1), (-1, 0, 0), (0, 0, 1))[k]
        a = m.part("arm%d" % k, anim=anim("spin", (x, DECK + 8, z), ax, "work", scale=-58, offset=62, rate=1, wave="tri"))
        h = 8
        hcyl(a, "x" if k % 2 == 0 else "z", (DECK + 8, z if k % 2 == 0 else x), 5, (x if k % 2 == 0 else z) - h, (x if k % 2 == 0 else z) + h, lambda i: ("steel", .4 if i % 5 else -1))
        beam = cr(.5) + hseam(1)
        web = Paint(lambda f: [f.rect(i, 2, 4, 2, T("ink")) for i in range(5, f.w - 6, 8)] and None)
        put(a, k, (-5, 5), (DECK + 5, DECK + 11), (52, hinge - 3), None, left=beam + web, right=beam + web, up=cr(1.1) + box(None, 0, 4, 99, "graphite", 1), down=cr(-.4))
        put(a, k, (-4, 4), (DECK + 5, DECK + 10), (32, 52), None, left=beam, right=beam, up=cr(1.1) + hazard(0, 0, 8, 8, 3), down=cr(-.4) + hazard(0, 0, 8, 8, 3))
        # the shoe: three rubber-faced pads that wrap a round pod
        pad_ = dict(out=fill("graphite", 1.3) + bolts(y=2, pitch=4), up=fill("graphite", 1.8) + box(None, 0, 99, 2, "rubber", .5), down=gr, inn=fill("rubber", 1.2) + vseam(5), left=gr, right=gr)
        put(a, k, (-9, 9), (DECK + 5, DECK + 11), (28, 32), None, **pad_)
        for s in (-1, 1):
            lo, hi = sorted((s * 8, s * 20))
            q = spot(k, s * 9, 31)
            put(a, k, (lo, hi), (DECK + 5, DECK + 11), (28, 32), None, **pad_, rot=("y", 38 * s, (q[0], DECK + 8, q[1])))

    # ---- lifting eyes, and the wind sock on one leg
    for k in range(4):
        for u, v in ((c0 + 3, c0 + 2), (c1 - 3, c0 + 2)):
            x, z = spot(k, u, v)
            lug(b, x, 48, z - 1, "x", "steel", .5, 6)
        # a foam monitor at each corner of the deck, laid on the middle
        with b.rotated("y", 45 + 90 * k, (O, DECK, O)):
            b.box((O - 3, DECK, O + 98), (O + 3, DECK + 5, O + 104), fill("graphite", 1.4), up=fill("graphite", 2), down=None)
            b.box((O - 1, DECK + 5, O + 91), (O + 2, DECK + 8, O + 106), fill("valve", -.4), up=fill("valve", 0), north=fill("ink"), south=fill("steel", -.4))
            b.box((O - 4, DECK + 5, O + 99), (O - 1, DECK + 8, O + 103), fill("steel", -.8))
    x, z = O - LEG, O - LEG
    b.box((x - 1, TOP - 1, z - 1), (x + 1, TOP + 32, z + 1), fill("stainless", .4), down=None)
    b.box((x - 1, TOP + 32, z - 1), (x + 1, TOP + 34, z + 1), Paint(lambda f: f.rect(0, 0, f.w, f.h, ("red", 0))), glow=True)
    w = m.part("sock", anim=anim("spin", (x, TOP, z), (0, 1, 0), "work", scale=26, offset=-38, rate=2, wave="tri"))
    y, q = TOP + 26, x + 2
    with w.rotated("z", -13, (x, y, z)):
        for r, L, mat, d in ((5, 9, "orange", .2), (4, 8, "white", -.6), (3, 8, "orange", .2), (2, 7, "white", -.6)):
            w.box((q, y - r, z - r), (q + L, y + r, z + r), fill(mat, d) + shade(0, -2, 99, 2, -.8), west=fill("ink", 0) if r == 5 else None)
            q += L
    return m


def models():
    return [pad()]
