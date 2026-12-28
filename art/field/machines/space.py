"""Space: what lands, what it lands on, and what waits in orbit."""
import math
import painters
from kit import anim, Model
from kit.paint import at, Face, Paint
from painters import (
    _G, add, bolts, box, brushed, castings, fill, frame, h01, hazard, hseam, ladder, light, louvre, noise, NOTHING, pocket, rail, recess, ribs,
    shade, slots, T, text, vseam)
from shapes import _cross, _facets, _fill, bar, boom, cone, FACES, hcyl, lamp, lug, pipe, round_cap, sheet, vcyl


# ==== cargo-landing-pad ==== from fp-landing-pad/landingpad.py
# Cargo landing pad: an offshore helideck set down on dry land. An octagonal
# steel deck stands clear of a ring of store modules; a safety net flares out all
# round it; four lattice legs carry the lot, as they do a jack-up barge. Four
# cradle arms on the deck rise and close on a pod. The same from every side.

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


# ==== asteroid-collector ==== from fp-asteroid-collector/collector.py
# Asteroid collector: a pair of station robot arms over an open hold. Each arm
# is a yaw drum, a shoulder, two blanket-wrapped booms joined side by side at the
# elbow, a wrist and a three-fingered grab. They work by turns: one reaches past
# the platform's edge while the other rakes its catch in through the open mouth.
# Behind the arms the hold's two bay doors stand open, black radiator inside.
#
# An arm is authored folded: upper boom straight up, forearm hanging beside it.
# Angles below are measured in the arm's own plane from straight up toward north.

FLAT = ("north", "south", "east", "west")
RATE = .2                                                 # one arm's whole trip, in turns a second


# ---- surfaces of the space family --------------------------------------------------
def crinkle(d=0, s=7, cell=5, tape=0):
    """Thermal blanket: small flat facets thrown every way, each its own tone,
    with a bright crease where two meet. `tape` runs a silver strip every so many px."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                near = []
                cx, cy = x // cell, y // cell
                for i in range(cx - 1, cx + 2):
                    for j in range(cy - 1, cy + 2):
                        px, py = (i + h01(i, j, s)) * cell, (j + h01(i, j, s + 1)) * cell
                        near.append((math.hypot(x + .5 - px, y + .5 - py), i, j))
                a, b = sorted(near)[:2]
                k = 2.6 * (h01(a[1], a[2], s + 2) - .5)
                if b[0] - a[0] < .9 and h01(a[1], a[2], s + 2) > h01(b[1], b[2], s + 2):
                    k = 1.9 + k * .4
                f.set(x, y, T("foil", d + k))
                if tape and y % tape == tape - 2:
                    f.set(x, y, T("stainless", .3 if x % 6 else -1.2))
    return Paint(fn)


def quilt(d=.7, w=10, h=10, y0=0):
    """White insulation in stitched panels: big, quiet, a tuft at each crossing."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                X, Y = x % w, (y + y0) % h
                k = d + .5 * (h01(x // w, (y + y0) // h, 3) - .5)
                k += -.9 if Y == h - 1 else .35 if Y == 0 else 0
                k += -.7 if X == w - 1 else 0
                f.set(x, y, T("white", k))
    return Paint(fn)


def wrap(n, bands=(), d=.9):
    """Blanket sleeve on a boom: laced every eleven px, dark clamps at `bands`."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                f.set(x, y, T("white", d + .5 * (noise(x, y * .7, 9, n) - .5) - (.9 if y % 11 == 5 else 0) + (.4 if y % 11 == 6 else 0)))
        for y0, h in bands:
            for y in range(y0, y0 + h):
                for x in range(f.w):
                    if 0 <= y < f.h:
                        f.set(x, y, T("graphite", 1.6 if y == y0 else .7))
    return Paint(fn)


def under(top, y0):
    """Foil from row y0 down, the seam lapped with a dark line."""
    def fn(f):
        top(f)
        g = crinkle(-.2)(painters.Face(f.w, f.h, pal=f.pal))
        for y in range(y0, f.h):
            for x in range(f.w):
                if f.px[y][x]:
                    f.px[y][x] = T("graphite", .6) if y == y0 else g.px[y][x]
    return Paint(fn)


def ink(s, x, y):
    return text(s, x, y, "ink", 0)


def radiator(f):
    """Black panel, silver tubes across it, a manifold down each end."""
    for y in range(f.h):
        for x in range(f.w):
            t = T("graphite", -.4)
            if y % 5 == 2:
                t = T("steel", -.6)
            elif y % 5 == 3:
                t = T("graphite", -1.6)
            if x < 2 or x >= f.w - 2 or y < 1 or y >= f.h - 1:
                t = T("alu", .5 if x in (0, f.w - 1) or y in (0, f.h - 1) else -.8)
            f.set(x, y, t)


def alu(d=0):
    return fill("alu", d)


# ---- the hold ----------------------------------------------------------------------
def flip(s, lo, hi):
    """The same box on the west (s 0) or, mirrored, on the east."""
    return (lo, hi) if s == 0 else ((96 - hi[0], lo[1], lo[2]), (96 - lo[0], hi[1], hi[2]))


def hold(b):
    dk = fill("char", .1)
    web = dk + shade(0, 0, 99, 1, .9) + shade(0, 1, 99, 1, -1.1)
    deck = fill("char", .5) + slots((.9, .2, -.4, -.4, -.4, -.4, -1.3, 0), "v") + bolts(y=2, pitch=8)
    rubbed = Paint(lambda f: [add(f, x, z, 1.5 * (1 - z / 50)) for c in (25, 55) for x in range(c - 7, c + 7) for z in range(2, 48)
                              if h01(x, z // 16, 17) > .55 and h01(x, z, 18) > .12] and None)      # where rock is dragged in
    # berthing frame, held to the platform by four latches
    b.box((8, 2, 3), (88, 8, 93), web, up=deck + rubbed + box(0, 0, 80, 2, "alu", .4),
          north=web + hazard(10, 1, 14, 4) + hazard(-10, 1, 14, 4) + light(30, 2, 20, 2, "cold", 5))
    for x in (0, 84):
        for z in (0, 84):
            b.box((x, 0, z), (x + 12, 4, z + 12), fill("graphite", 1.2), up=fill("graphite", 1.8) + bolts(y=1, pitch=8) + bolts(y=-3, pitch=8))
            b.box((x + 3, 4, z + 3), (x + 9, 11, z + 9), alu(-.4) + hseam(3), up=alu(.4) + box(2, 2, 2, 2, "ink"))
    # side walls: foil below, tile above, a lit lining
    lining = fill("graphite", 1.3) + slots((0,) * 8 + (1.1, -1.2), "v") + light(3, 3, 99, 2, "cold", 5)
    for s, out, inn in ((0, "west", "east"), (1, "east", "west")):
        b.box(*flip(s, (16, 8, 26), (21, 37, 76)), under(quilt(), 15), up=alu(.7) + bolts(x=2, pitch=6), **{inn: lining})
        # flared cheek guiding rock into the mouth
        a = 28.5 if s == 0 else -28.5
        px = 16 if s == 0 else 80

        def cheek(f, near_left=(s == 0), p=under(quilt(), 18)):
            p(f)
            for x in range(f.w):
                u = (x if near_left else f.w - 1 - x) / f.w            # 0 at the tip
                for y in range(f.h):
                    if y < 14 * (1 - u):
                        f.set(x, y, None)

        def cheekin(f, near_left=(s == 1), p=lining):
            cheek(f, near_left, fill("graphite", 1.3) + slots((0,) * 8 + (1.1, -1.2), "v"))
        lo, hi = (px if s == 0 else px - 3, 8, 0), (px + 3 if s == 0 else px, 37, 26)
        b.box(lo, hi, None, solid=False, rot=("y", a, (px, 8, 26)), **{out: Paint(cheek), inn: Paint(cheekin)})
        d = 1 if s == 0 else -1
        boom(b, (px + 1.5 * d, 36.5, 27), (px - 11 * d, 23.5, 3.8), 5, 3, alu(.7) + bolts(y=2, pitch=5), alu(-.2))
        b.box(*flip(s, (3, 8, 2), (7, 25, 6)), alu(-.1) + light(1, 2, 2, 4, "amber", 0))
        # arm pedestal, standing on the frame outside the wall
        ped = crinkle(-.1, 5) + frame("alu", .3, 2) + bolts(y=0, pitch=4, start=3)
        lab = ped + box(3, 5, 10, 9, "white", 1.2) + ink("12"[s], 6, 7)
        b.box(*flip(s, (9, 8, 36), (23, 37, 52)), ped, up=alu(.5) + bolts(y=1, pitch=4), **{out: lab})
        vcyl(b, (18 if s == 0 else 78, 44), 7, 37, 44, fill("graphite", .9) + hseam(3), alu(.4) + bolts(y=2, pitch=4), n=8)
    # rear block: avionics, and the back wall of the hold, kept low so that the load shows over it
    pan = under(quilt(.8, 14, 11), 14)
    end = pan + box(0, 0, 2, 99, "alu", .2) + box(-1, 0, 2, 99, "alu", .2)
    b.box((14, 8, 74), (82, 32, 89), pan, north=lining, up=alu(.3) + vseam(22, 45) + frame("alu", .8, 2) + bolts(y=4, pitch=7),
          south=end + ink("9 T", 5, 4), east=end + louvre(4, 4, 7, 8), west=end + louvre(4, 4, 7, 8))
    # a sensor head on a mast looks out over the arms for rock
    b.box((17, 32, 82), (21, 56, 86), alu(.2) + hseam(11), up=None, down=None)


def lookout(m):
    p = m.part("lookout", anim=anim("swing", (19, 0, 84), (0, 1, 0), "work", scale=70, offset=-35, rate=RATE / 2, wave="tri"))
    p.box((12, 56, 79), (26, 63, 87), quilt(.8, 7, 9), up=alu(.2), down=fill("graphite", 0),
          north=fill("graphite", .4) + box(1, 1, 5, 5, "glass", 1) + box(2, 2, 2, 2, "glass", 4) + box(-2, 1, 5, 5, "glass", 1) + box(-3, 2, 2, 2, "glass", 4) + light(None, 3, 2, 2, "red", 0),
          south=fill("graphite", .8) + slots((.5, -1), "v"))
    p.box((11, 63, 76), (27, 65, 87), fill("graphite", 1), only=FACES, down=fill("graphite", -1))


def outlets(b):
    """The same delivery tray on the three sides that face the platform."""
    roll = fill("stainless", -.2) + slots((.6, 0, -1.7), "v")
    for d in ("south", "east", "west"):
        lo, hi = {"south": ((34, 8, 88), (62, 17, 96)), "west": ((4, 8, 57), (12, 17, 85)), "east": ((84, 8, 57), (92, 17, 85))}[d]
        up = roll if d == "south" else fill("stainless", -.2) + slots((.6, 0, -1.7), "h")
        b.box(lo, hi, fill("graphite", .8) + hseam(2), up=up + frame("char", .6, 1), only=FACES)
        # hatch over it
        lo, hi = {"south": ((34, 17, 88), (62, 32, 91)), "west": ((12, 17, 57), (16, 34, 85)), "east": ((80, 17, 57), (84, 34, 85))}[d]
        door = frame("alu", .5, 2) + box(2, 2, 24, 13, "graphite", -1) + light(4, 3, 20, 1, "cold", 6) + shade(2, 8, 24, 1, 1.4) + shade(2, 12, 24, 1, 1.4)
        b.box(lo, hi, alu(0), up=alu(.5), only=FACES, **{d: alu(0) + door})


def doors_asteroid(b):
    """Bay doors folded back: radiator on the inside, tile on the outside."""
    for s in (0, 1):
        lo, hi = flip(s, (-1, 40, 54), (16, 42, 92))
        b.box(lo, hi, alu(.3), up=Paint(lambda f: _turned(radiator, f)), down=quilt(.6, 13, 12), solid=False,
              rot=("z", -16 if s == 0 else 16, (16 if s == 0 else 80, 40, 73)))
        for z in (60, 84):
            b.box(*flip(s, (13, 36, z), (19, 41, z + 4)), fill("graphite", 1))


def _turned(fn, f):
    """Paint a face on its side."""
    g = painters.Face(f.h, f.w, pal=f.pal)
    fn(g)
    for y in range(f.h):
        for x in range(f.w):
            f.px[y][x] = g.px[x][y]


def rock(m, s, d=0):
    """Broken rock: large flat facets, a lit arris between some, almost no grain."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                near = sorted((math.hypot(x + .5 - (i + h01(i, j, s)) * 8, y + .5 - (j + h01(i, j, s + 1)) * 8), h01(i, j, s + 2))
                              for i in range(x // 8 - 1, x // 8 + 2) for j in range(y // 8 - 1, y // 8 + 2))
                k = 2.4 * (near[0][1] - .5) + (.9 if near[1][0] - near[0][0] < .8 and near[0][1] > near[1][1] else 0)
                f.set(x, y, T(m, d + k - (.8 if h01(x, y, s) > .97 else 0)))
    return Paint(fn)


def load(m):
    """What is in the hold; its own part, so that the game can leave it out."""
    p = m.part("load")
    for c, r, ax, a, mat, d in (((37, 18, 64), (10, 10, 9), (.2, 1, .4), 31, "stone", .5), ((37, 19, 64), (8, 8, 9), (1, .2, .6), 52, "stone", 1),
                                ((61, 17, 63), (9, 9, 8), (.4, 1, 0), -27, "iron", 1), ((49, 29, 66), (7, 7, 7), (.6, 1, .3), 50, "steel", .3),
                                ((49, 12, 51), (6, 4, 5), (0, 1, .4), 12, "steel", -1)):
        lo, hi = [k - q for k, q in zip(c, r)], [k + q for k, q in zip(c, r)]
        p.box(lo, hi, rock(mat, c[0], d), only=("up", "north", "east", "west", "south"), solid=False, rot=(ax, a, c)).facet = "lr"


# ---- the arms ----------------------------------------------------------------------
SH, EL, WR = 51, 105, 53                                  # pivot heights, as authored
OUT, HOME = (60, 98, 95), (30, 205, 186)                  # upper boom, forearm, grab: reaching, and over the hold


def joint(p, x0, x1, y, z, r, m="graphite", d=.8):
    hcyl(p, "x", (y, z), r, x0, x1, lambda k, L=x1 - x0: (m, d + (.8 if k in (0, L - 1) else -1.2 if k in (1, L - 2) else 0)),
         (alu(.2) + box(None, None, 4, 4, "graphite", .5),) * 2, n=8)


def palm(f):
    """The grab's face: a ring of rubber pads round a small dark lens. No lamps:
    two of them made it a face."""
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            r = math.hypot(x + .5 - c, y + .5 - c)
            f.set(x, y, T("ink", 0) if r < 1.5 else T("graphite", 1.8) if r < 2.6 else T("graphite", .2) if r < 3.6
                  else T("rubber", -1 if math.degrees(math.atan2(y + .5 - c, x + .5 - c)) % 60 < 14 else 1.8) if r < 6 else T("alu", -.6))


def core(p, x, y0, y1):
    """Behind the hairline joints of a boom's facets."""
    p.box((x - 3, y0, 41), (x + 3, y1, 47), fill("white", -1.4), only=FLAT, solid=False).raw = True


def arm(m, s):
    """West arm (s 0) or its mirror image. They run half a trip apart."""
    X = (lambda v: v) if s == 0 else (lambda v: 96 - v)
    tag = "12"[s]
    a, b = (HOME, OUT) if s == 0 else (OUT, HOME)

    def swing(name, x, y, z, va, vb, parent=None):
        return m.part(name + tag, parent=parent, anim=anim("swing", (x, y, z), (-1, 0, 0), "work", scale=vb - va, offset=va, rate=RATE, wave="tri"))
    xs = lambda p, q: tuple(sorted((X(p), X(q))))         # noqa: E731
    # shoulder and upper boom
    u = swing("upper", X(18), SH, 44, a[0], b[0])
    joint(u, *xs(10, 26), SH, 44, 7)
    vcyl(u, (X(18), 44), 5, SH + 5, EL - 4, wrap(1, ((0, 4), (20, 2), (41, 5))), None, n=8)
    core(u, X(18), SH + 5, EL - 4)
    joint(u, *xs(11, 24), EL, 44, 6, "graphite", .8)
    # elbow and forearm
    f = swing("fore", X(33), EL, 44, a[1] - a[0] - 180, b[1] - b[0] - 180, "upper" + tag)
    joint(f, *xs(24, 40), EL, 44, 6, "alu", .1)
    vcyl(f, (X(33), 44), 5, WR + 4, EL - 4, wrap(4, ((0, 5), (27, 2), (43, 3))), None, n=8)
    core(f, X(33), WR + 4, EL - 4)
    # wrist and grab
    g = swing("grab", X(33), WR, 44, a[2] - a[1], b[2] - b[1], "fore" + tag)
    joint(g, *xs(27, 39), WR, 44, 6)
    vcyl(g, (X(33), 44), 7, WR - 12, WR - 5, fill("graphite", .7) + hseam(2), alu(0), n=8)
    g.box((X(33) - 7, WR - 12, 37), (X(33) + 7, WR - 11, 51), None, down=round_cap(Paint(palm), 7.2, 8), solid=False).facet = "lrtb"
    for k in range(3):
        q = math.tau * k / 3 + (math.pi / 2 if s == 0 else -math.pi / 2)     # one finger toward the middle, none square to the wall
        e, t = (math.sin(q), math.cos(q)), (math.cos(q), -math.sin(q))
        at = lambda r, y: (X(33) + e[0] * r, y, 44 + e[1] * r)   # noqa: E731
        p = m.part("finger%s%d" % (tag, k + 1), parent="grab" + tag,
                   anim=anim("swing", at(6, WR - 10), (-t[0], 0, -t[1]), "work", scale=-27, offset=27, rate=2 * RATE, wave="tri"))
        n = (e[0], 0, e[1])
        boom(p, at(6, WR - 9), at(12, WR - 20), 5, 4, alu(.3), alu(-.3), up=n)
        boom(p, at(12, WR - 19), at(5, WR - 31), 5, 3, fill("steel", .2) + shade(0, 0, 5, 3, 1.4), fill("steel", -.6), up=n)
        d = (-e[0] * 7 / 13.9, -12 / 13.9, -e[1] * 7 / 13.9)      # close the tip
        tt = (t[0], 0, t[1])
        uu = d[1] * tt[2] - d[2] * tt[1], d[2] * tt[0] - d[0] * tt[2], d[0] * tt[1] - d[1] * tt[0]
        tip = at(5, WR - 31)
        sheet(p, [a - .5 * b for a, b in zip(tip, d)], tt, uu, 5, 3, fill("steel", 1), raw=True)


def collector():
    m = Model("asteroid-collector", (3, 3), "none", res=32, contact=0, pose={"work": .925 / RATE})
    b = m.part("body")
    hold(b), outlets(b), doors_asteroid(b)
    load(m), lookout(m)
    arm(m, 0), arm(m, 1)
    m.attach = {"hand": {"part": "grab1", "pos": [33, WR - 21, 44]}, "hand2": {"part": "grab2", "pos": [63, WR - 21, 44]}}
    return m


# ==== cargo-pod ==== from fp-cargo-pod/capsule.py
# Cargo pod: an uncrewed re-entry capsule, landed. A blunt charred shield, a
# steep tiled cone, four crush legs folded out of their bays; on the flat nose a
# berthing ring and, off to one side as on the real ones, the parachute can. The
# hatch in the south face drops to make the steps.
#
# Its place is a point, so the footprint is one tile and the pod overhangs it: 48
# pixels square on the ground, 48 tall, centred on (16, 16).

NAME = "cargo-pod"
C = (16, 16)
R0, Y0, R1, Y1 = 21, 13, 13, 38                         # the tiled cone
LEAN = math.degrees(math.atan2(R0 - R1, Y1 - Y0))
RADIATOR = (3, 4, 5, 11, 12, 13)
HATCH = (9, 23, 16, 36)                                 # x0, x1 and heights up the slope from the hinge line


# ---- surfaces ----------------------------------------------------------------------
def foil(d=0, seed=0):
    """Thermal blanket: small crumpled facets, quilted every ten."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                a, b = noise(x + y * .5, y, 2.6, seed), noise(x - y, y * 1.3 + 40, 4, seed + 1)
                f.set(x, y, T("foil", d + 3.4 * (a - .5) + 1.6 * (b - .5) + (1.2 if a > .78 else 0)))
    return Paint(fn)


def soot(az):
    """How far up the cone the plasma licked, by bearing (0 to 16, 0 south): most at the north-west."""
    return 9 + 4 * math.cos((az - 10) / 16 * math.tau) + 8 * (noise(az * 5, 0, 3, 8) - .35)


def scorch(f, x, y, h, az):
    """Darken a texel h above the shield."""
    H = soot(az)
    k = (H - h) / max(H, 1) + .7 * (noise(az * 9, h * .22, 2.2, 11) - .5)
    if k <= 0 or not f.get(x, y):
        return
    if k > .62:
        f.set(x, y, T("char", -1.2 + 1.2 * noise(az * 6, h, 3, 12)))
    elif k > .3:
        f.set(x, y, T("dirt", -2.2 + 1.5 * (.62 - k) / .32))
    else:
        add(f, x, y, -3.4 * k - .5)


def gore(i):
    """One of sixteen: foil at the neck, bare panels, white tiles, soot from below."""
    def fn(f):
        L = f.h
        a = math.tau * i / 16
        for y in range(L):
            h = L - 1 - y
            r = R0 + (R1 - R0) * (h + .5) / L
            for x in range(f.w):
                q = x + .5 - f.w / 2
                edge = r * math.tan(math.pi / 16) - abs(q) < .8 and q > 0
                past = abs(q) > r * math.tan(math.pi / 16) - .35   # laps the next gore: a frame between black and white
                if 4 <= y < 13 and past and i in (2, 3, 5, 6, 10, 11, 13, 14):
                    f.set(x, y, T("stainless", -1.4))
                elif y < 4:
                    f.set(x, y, T("foil", 3 * (noise(i * 9 + x, y, 2.2, 3) - .5) + (-1.6 if y == 3 else 0)))
                elif y < 13 and i in RADIATOR:                  # finned panels, black, in a bright frame
                    f.set(x, y, T("stainless", -1.4) if y in (4, 12) else T("graphite", (0, 1.3)[y % 2] - 1.2 * edge))
                else:                                           # tiles, on a plain grid
                    joint = (y - 4) % 5 == 4 or edge or abs(q) < .6 and y > 8
                    f.set(x, y, T("white", 1.1 + .5 * (h01(i * 2 + (q > 0), (y - 4) // 5, 6) - .5) - .95 * joint))
                    if i in (3, 5, 11, 13) and y in (15, 16) and abs(q) < 2.6 and abs(q) > .6:
                        f.set(x, y, T("graphite", -1 + .8 * (y == 16)))     # thruster ports, in pairs
                scorch(f, x, y, h, i + q / (2 * r * math.tan(math.pi / 16)))
        # the hatch opening
        e, t = (math.sin(a), math.cos(a)), (math.cos(a), -math.sin(a))
        if i in (15, 0, 1):
            for y in range(L):
                h = L - y - .5
                r = R0 + (R1 - R0) * h / L
                for x in range(f.w):
                    X = 16 + e[0] * r + t[0] * (x + .5 - f.w / 2)
                    if HATCH[0] - .5 < X < HATCH[1] + .5 and h >= HATCH[2] - 13:
                        f.set(x, y, None)
    return Paint(fn)


def char(d=0, seed=0, along=True):
    """Ablated shield: charcoal with ash-grey streaks along the flow."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                s = noise(x * 2 + seed * 7, y * .3, 3, seed % 5)
                f.set(x, y, T("char", d - 1 + 2.2 * (s - .5) + (1.3 if s > .74 else 0)))
    return Paint(fn)


# ---- parts -------------------------------------------------------------------------
def polar(a, r, y):
    return 16 + r * math.sin(a), y, 16 + r * math.cos(a)


def leg(b, k):
    a = math.radians(45 + 90 * k)
    e, t = (math.sin(a), 0, math.cos(a)), (math.cos(a), 0, -math.sin(a))
    x, z = (round(16 + 18 * s) for s in (math.copysign(1, e[0]), math.copysign(1, e[2])))
    b.box((x - 5, 0, z - 5), (x + 5, 2, z + 5), fill("alu", -.3), up=fill("alu", -.4) + frame("alu", .6, 1) + bolts(y=2, pitch=5) + bolts(y=-3, pitch=5))
    # the bay the leg folds into: a fairing proud of the cone
    s = math.radians(LEAN)
    u = (-e[0] * math.sin(s), math.cos(s), -e[2] * math.sin(s))
    n = (e[0] * math.cos(s), math.sin(s), e[2] * math.cos(s))
    mid = polar(a, 23.2 - 6 * math.sin(s), 14 + 6 * math.cos(s))

    def bay(f):
        fill("white", .9)(f)
        f.rect(2, 3, f.w - 4, f.h - 3, T("graphite", -.6))
        for y in range(f.h):
            for q in range(f.w):
                if q in (0, 1, f.w - 2, f.w - 1):
                    scorch(f, q, y, f.h - 1 - y, 2 + 4 * k + q / 8)
    cheek = fill("white", .2) + Paint(lambda f: [scorch(f, q, y, f.h - 1 - y, 2 + 4 * k) for y in range(f.h) for q in range(f.w)] and None)
    neg = lambda v: tuple(-c for c in v)                                 # noqa: E731
    sheet(b, [mid[j] - n[j] * .5 for j in range(3)], t, u, 8, 12, Paint(bay))
    for sg in (1, -1):
        ax = tuple(c * sg for c in t)
        sheet(b, [mid[j] - n[j] * 2.5 + ax[j] * 3.5 for j in range(3)], neg(tuple(c * sg for c in n)), u, 5, 12, cheek)
    sheet(b, [mid[j] - n[j] * 2.5 + u[j] * 5.5 for j in range(3)], t, neg(n), 8, 5, fill("white", 1.4))

    def strut(f):
        foil(.4, k)(f)
        f.rect(0, f.h - 7, f.w, 7, T("stainless", .8))
        for y in range(f.h - 7, f.h - 2, 2):
            f.rect(0, y, f.w, 1, T("stainless", -1.6))           # the crush cartridge, already concertinaed
    foot = (x + .01, 2, z + .01)
    boom(b, foot, polar(a, 19.4, 20), 4, 4, Paint(strut))
    b.boxes.remove(b.boxes[-4])                                 # the side against the shield, never seen
    for sg in (1, -1):
        bar(b, (x, 3, z), polar(a + sg * .42, 21.4, 14), fill("stainless", .2), 1, 2)


def hatchway(b):
    """Coaming, and the lit hold behind it."""
    x0, x1, h0, h1 = HATCH

    def front(f):
        brushed(.5)(f)
        for (i, j, c) in ((0, 0, 1), (f.w - 1, 0, -1)):
            for y in range(f.h):
                add(f, i, y, .5 * c)
        f.rect(2, 3, x1 - x0, h1 - h0, None)
        f.rect(7, 1, 4, 1, ("go", 0, 1))
        for i in (0, f.w - 1):
            f.rect(i, 9, 1, 9, T("safety", .6))                  # grab rails
        for y in range(f.h - 5, f.h):
            for x in range(f.w):
                scorch(f, x, y, f.h - 1 - y, x / 9)
    unit = brushed(.1) + Paint(lambda f: [text(c, 1, 2 + 6 * j, "ink")(f) for j, c in enumerate("2T")] and None)
    with b.rotated("x", -LEAN, (16, Y0, 16 + R0)):
        b.box((x0 - 2, 14, 33), (x1 + 2, 39, 39), unit, south=Paint(front), up=brushed(.4), only=("south", "east", "west", "up"), solid=False)
        reveal = fill("white", .6) + shade(0, 0, 6, 30, -.4)
        b.box((x0 - 1, h0, 32), (x0, h1, 39), None, east=reveal, solid=False)
        b.box((x1, h0, 32), (x1 + 1, h1, 39), None, west=reveal, solid=False)
        b.box((x0, h1, 32), (x1, h1 + 1, 39), None, down=fill("white", .4), solid=False)
    slant = lambda y: 38.9 - .319 * (y - 13.6)                          # noqa: E731

    def wall(f, flip):
        for j in range(f.h):
            y = 36 - j
            for i in range(f.w):
                z = 21 + (f.w - 1 - i if flip else i)
                if z + 1 > slant(y) - 2.5:
                    f.set(i, j, None)
                else:
                    f.set(i, j, T("white", .8 - (1.6 if (z - 21) % 6 == 5 or j % 7 == 6 else 0)))
    b.box((x0, 16, 21), (x0 + 1, 37, 39), None, east=Paint(lambda f: wall(f, True)), solid=False)
    b.box((x1 - 1, 16, 21), (x1, 37, 39), None, west=Paint(lambda f: wall(f, False)), solid=False)
    b.box((x0, 16, 21), (x1, 37, 22), None, south=fill("white", .4) + hseam(9, 15) + light(None, 4, 10, 2, "cold", 6), solid=False)
    b.box((x0, 15, 21), (x1, 16, 38), None, up=fill("graphite", 1.6) + Paint(lambda f: [add(f, x, y, -1) for y in range(f.h) for x in range(f.w) if y % 3 == 2] and None), solid=False)
    b.box((x0, 36, 21), (x1, 37, 32), None, down=fill("white", .4) + light(None, None, 10, 3, "cold", 6), solid=False)
    # two soft cargo bags, strapped
    def bag(f):
        for y in range(f.h):
            for x in range(f.w):
                f.set(x, y, T("cream", .6 + 1.6 * (noise(x, y, 4, 2) - .5) - (y == f.h - 1)))
        for x in (2, f.w - 4):
            f.rect(x, 0, 2, f.h, T("orange", .6))
    b.box((10, 16, 22), (22, 24, 32), Paint(bag), only=("south", "up"))
    b.box((11, 24, 22), (21, 30, 30), Paint(bag), only=("south", "up"))


def door(m):
    """The hatch, hinged at its foot: treads inside, a port outside."""
    x0, x1, h0, h1 = HATCH
    s, c = math.sin(math.radians(-LEAN)), math.cos(math.radians(LEAN))
    dy, dz = h0 - Y0, 39 - 37
    hinge = (16, round(Y0 + dy * c - dz * s, 2), round(37 + dy * s + dz * c, 2))
    p = m.part("hatch", anim=anim("swing", hinge, (1, 0, 0), "progress", scale=round(LEAN + 90 + 35)))

    def outside(f):
        fill("white", 1.2)(f)
        frame("stainless", .4, 1)(f)
        for y in range(2, 8):
            for x in range(4, 10):
                r = math.hypot(x - 6.5, y - 4.5)
                if r < 3.2:
                    f.set(x, y, T("stainless", -.6) if r > 2 else ("glass", 3 if y < 4 else 1))
        text("CP7", 2, 13, "ink")(f)
        f.rect(2, 10, 10, 1, T("graphite", 0)), f.rect(3, 10, 3, 1, T("steel", 1.8))     # the latch bar and its handle

    def inside(f):
        fill("alu", .3)(f)
        for y in range(f.h):
            f.set(0, y, T("safety", .4)), f.set(f.w - 1, y, T("safety", .4))
        for y in range(1, f.h - 1, 5):
            f.rect(1, y, f.w - 2, 3, T("graphite", 1.6)), f.rect(1, y, f.w - 2, 1, T("steel", 1)), f.rect(1, y + 3, f.w - 2, 1, T("alu", -1.4))
    with p.rotated("x", -LEAN, (16, Y0, 16 + R0)):
        p.box((x0, h0, 38), (x1, h1, 40), fill("stainless", .3), south=Paint(outside), north=Paint(inside))


def cargo_pod():
    m = Model(NAME, (1, 1), "none", overhang=True, res=32, contact=0, pose={"progress": 1})
    b = m.part("body")
    # unseen solids, so that neighbouring faces are shaded; the hold stays open
    for lo, hi in (((2, 6, 2), (30, 13, 30)), ((6, 14, 5), (26, 34, 20)), ((9, 38, 9), (23, 39, 23))):
        b.box(lo, hi, None)
    # shield: a shallow dish and its rim
    cone(b, C, 9, 22, 4, 9, lambda i: char(-.4, i))
    b.box((7, 4, 7), (25, 5, 25), None, down=round_cap(char(-.6, 3), 9.2), solid=False)
    cone(b, C, 22, 22, 9, 13, lambda i: char(.3, i) + shade(0, 0, 12, 1, 1.2) + (box(None, 1, 2, 1, "stainless", .5) if i % 2 else NOTHING))
    b.box((-7, 12, -7), (39, 13, 39), None, up=round_cap(char(.4, 5), 22.6), solid=False)
    cone(b, C, R0, R1, Y0, Y1, gore)
    # nose: a flange, the berthing ring, the parachute can
    cone(b, C, 14, 14, 37, 40, brushed(.3) + bolts(y=1, pitch=3, start=1))
    for turn in (0, 22.5, 45, -22.5):                            # its exact edge, under the drawn deck
        for lo, hi in (((13, 39, 2), (19, 40, 30)), ((2, 39, 13), (30, 40, 19))):
            b.box(lo, hi, None, up=fill("stainless", 1), solid=False, rot=("y", turn, (16, 39, 16))).raw = True
    b.box((2, 40, 2), (30, 41, 30), None, up=round_cap(fill("alu", -.6) + Paint(lambda f: [add(f, x, y, -1.3) for y in range(f.h) for x in range(f.w) if 11 < math.hypot(x - 13.5, y - 13.5) < 12] and None), 13), solid=False)

    def berth(f):
        fill("graphite", .3)(f)
        for y in range(14):
            for x in range(14):
                r = math.hypot(x - 6.5, y - 6.5)
                if r > 5.2:
                    f.set(x, y, T("stainless", 1.2))
                elif abs(x - 6.5) < 1 or abs(y - 6.5) < 1:
                    f.set(x, y, T("stainless", -.4))
                elif r > 4:
                    f.set(x, y, T("graphite", -1.4))
    vcyl(b, (16, 21), 7, 41, 44, brushed(.6), Paint(berth), n=8, rim=False)

    def can(f):
        fill("alu", .6)(f)
        for y in (0, 1, 8, 9):
            f.rect(0, y, f.w, 1, T("stainless", 1.2 - 1.6 * (y % 8)))
        f.rect(0, 3, f.w, 3, T("orange", .2))
        for y in range(f.h - 13, f.h):
            for x in range(f.w):
                scorch(f, x, y, f.h - 1 - y + 7, 4 + 8 * x / f.w)
        for x in range(0, f.w, 6):
            f.rect(x, 2, 1, f.h, T("alu", -.6))

    def pack(f):
        for y in range(14):
            for x in range(14):
                r = math.hypot(x - 6.5, y - 6.5)
                f.set(x, y, T("stainless", .9) if r > 5.6 else T("graphite", -1) if r > 4.8 else T("cream" if y % 6 in (4, 5) else "orange", (.5, -.4, -1.3)[y % 3] + .9 * (h01(x // 3, y, 3) - .5)))
        f.rect(6, 2, 2, 10, T("graphite", 1.5)), f.rect(6, 6, 2, 2, T("stainless", 1.5))    # one lacing, one pin
    vcyl(b, (16, 5), 7, 22, 47, Paint(can), Paint(pack), n=8, rim=False)
    hatchway(b)
    for k in range(4):
        leg(b, k)
    def plate(f):
        for y in range(8):
            for x in range(8):
                r = math.hypot(x - 3.5, y - 3.5)
                f.set(x, y, T("alu", 2) if 1.5 < r < 3 else T("graphite", .4 if r > 3 else -.6))
    for s, a in ((1, math.pi / 2), (-1, -math.pi / 2)):          # grapple fixtures, east and west
        n = (s * math.cos(math.radians(LEAN)), math.sin(math.radians(LEAN)), 0)
        u = (-s * math.sin(math.radians(LEAN)), math.cos(math.radians(LEAN)), 0)
        P = polar(a, 20.4, 18.6)
        sheet(b, P, (0, 0, -s), u, 8, 8, round_cap(Paint(plate), 4, 8))
        bar(b, P, [P[j] + n[j] * 4 for j in range(3)], fill("stainless", 1.6), 2)
    # recovery whip and strobe
    bar(b, (6, 41, 14), (3, 56, 13), fill("stainless", .6), 1)
    b.box((24, 41, 12), (27, 42, 15), fill("graphite", .5))
    lamp(m.part("strobe"), (25, 42, 13), (26, 44, 14), "amber", 0)
    door(m)
    return m


# ==== space-platform-hub, cargo-bay ==== from fp-space-hub/station.py
# Space platform hub and cargo bay. Ancestor: a space station's node, with four
# pressurised logistics modules berthed round it pinwheel fashion.
#
# One berthing ring (25 px radius, axis 52 px up) is used everywhere: at the end and
# on the flank of each hub module, on all four sides of a bay, and facing up as the
# pod dock. The hub's rings stand 64 and 192 px along each side, a bay's 64, so two
# bays to a side meet it ring to ring, and every dock falls on one four-tile grid.

HUB, BAY_HUB = "space-platform-hub", "cargo-bay"
DECK_HUB, AXIS, R_HUB, RING = 16, 52, 35, 25


# ---- turning a quarter of the model into all four ----------------------------------
ROUND = {"north": "east", "east": "south", "south": "west", "west": "north", "up": "up", "down": "down"}


def _quarter(paint, d):
    """A top or underside turned a quarter clockwise, seen from above."""
    def fn(f):
        a = Face(f.h, f.w, pal=f.pal)
        paint(a)
        for j in range(f.h):
            for i in range(f.w):
                f.px[j][i] = a.px[a.h - 1 - i][j] if d == "up" else a.px[i][a.w - 1 - j]
    return Paint(fn)


class Turn:
    """A part seen through k quarter turns clockwise about the middle of a
    model `size` px across. Takes the same calls as a Part."""

    def __init__(self, part, k, size):
        self.p, self.k, self.s = part, k % 4, size

    def pt(self, c):
        for _ in range(self.k):
            c = (self.s - c[2], c[1], c[0])
        return c

    def vec(self, a):
        a = {"x": (1, 0, 0), "y": (0, 1, 0), "z": (0, 0, 1)}[a] if isinstance(a, str) else a
        for _ in range(self.k):
            a = (-a[2], a[1], a[0])
        return a

    def rotated(self, axis, angle, pivot):
        return self.p.rotated(self.vec(axis), angle, self.pt(pivot))

    def box(self, lo, hi, paint, *, side=None, only=None, solid=True, glow=False, rot=None, **over):
        f = dict.fromkeys(ROUND, paint)
        if side:
            f.update(dict.fromkeys(("north", "south", "east", "west"), side))
        f.update({k: v for k, v in over.items() if v})
        f = {k: v for k, v in f.items() if v and (not only or k in only)}
        if rot:
            c = rot[2] if len(rot) > 2 and rot[2] else [(a + b) / 2 for a, b in zip(lo, hi)]
            rot = self.vec(rot[0]), rot[1], self.pt(c)
        for _ in range(self.k):
            f = {ROUND[d]: _quarter(q, d) if d in ("up", "down") else q for d, q in f.items()}
        a, b = self.pt(lo), self.pt(hi)
        return self.p.box(tuple(map(min, a, b)), tuple(map(max, a, b)), None, solid=solid, glow=glow, rot=rot, **f)


# ---- surfaces ----------------------------------------------------------------------
_CELL = {}


def _crease(x, y, s, size=6.0):
    """The folds of a blanket: flats tilted every way, lit from the top left."""
    k = _CELL.get((x, y, s))
    if k is None:
        u, v = x / size, y / size
        i, j = math.floor(u), math.floor(v)
        d = []
        for a in range(i - 1, i + 2):
            for b in range(j - 1, j + 2):
                p, q = u - a - h01(a, b, 81 + s), v - b - h01(a, b, 82 + s)
                d.append((math.hypot(p, q), h01(a, b, 83 + s), p, q))
        d.sort()
        r, h, p, q = d[0]
        t = h * math.tau
        k = _CELL[x, y, s] = .5 * (h - .5) + .95 * (p * math.cos(t) + q * math.sin(t)) + (1 if d[1][0] - r < .1 and h > .35 else 0)
    return k


def foil_hub(d=0, s=0, tape=24):
    """Crinkled thermal blanket, its seams taped."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                f.set(x, y, T("foil", d + _crease(x, y, s)))
                if tape and x % tape in (tape - 3, tape - 2):
                    f.set(x, y, T("foil", d + (1.2 if x % tape == tape - 3 else -.9)))
    return Paint(fn)


def tiles(d=0, s=8):
    """White thermal tiles 50 cm square on a straight grid, fine joints, one in
    twenty a replacement. Drawn from the middle out, so a tapered face is even."""
    def fn(f):
        x0 = f.w // 2 - s // 2
        for y in range(f.h):
            for x in range(f.w):
                i, j = (x - x0) % s, y % s
                k = h01((x - x0) // s, y // s, 61)
                v = -.9 if i == 0 or j == s - 1 else (-1 if k > .95 else 0)
                f.set(x, y, T("white", d + .8 + v))
    return Paint(fn)


def panels(w=24, h=14, d=0, m="alu", bolt=True):
    """Bare aluminium shield panels, bolted at the corners."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                i, j = x % w, y % h
                v = d + .8 * (h01(x // w, y // h, 71) - .5)
                if i == 0 or j == 0:
                    v = d - 1.4
                elif i == 1 or j == 1:
                    v += .5
                if bolt and i in (3, w - 3) and j in (3, h - 3):
                    v = d + 1.6
                f.set(x, y, T(m, v))
    return Paint(fn)


def big_hub(s, x, y, k=2, m="ink", d=0):
    """Stencil letters k times the usual size."""
    def fn(f):
        a = Face(4 * len(s), 5, pal=f.pal)
        text(s, 0, 0, m, d)(a)
        X, Y = x if x >= 0 else f.w + x, y if y >= 0 else f.h + y
        for j in range(5 * k):
            for i in range(4 * len(s) * k):
                if a.px[j // k][i // k]:
                    f.set(X + i, Y + j, T(m, d))
    return Paint(fn)


def keel(f):
    """The edge of the deck, the same on hub and bay so they run on: two
    longerons and a panel point every tile; lacing, then a loading drawer."""
    fill("graphite", -.6)(f)
    for x in range(f.w):
        k, bay = x % 32, x // 32 % 4
        for y in range(3, f.h - 3):
            u = (k - 1) / 30 * (f.h - 6)
            if bay in (0, 3):                                        # a drawer inserters can reach: black slot, lit lip
                f.set(x, y, T("ink", 0) if 6 <= k < 26 and y < 9 else T("alu", (1 if y == 9 else -.3) if 5 <= k < 27 else -.7))
                if k in (28, 29) and y == 5:
                    f.set(x, y, ("go", 0, 1))
            elif abs(y - 3 - (u if bay == 1 else f.h - 6 - u)) < 1.1:
                f.set(x, y, T("alu", .4))
            if k < 3 or k > 29:
                f.set(x, y, T("alu", -.4 if k in (0, 31) else .2))
        for y, v in ((0, 1.2), (1, .5), (2, -.6), (f.h - 3, .6), (f.h - 2, 0), (f.h - 1, -.8)):
            f.set(x, y, T("alu", v - (.7 if k in (0, 31) else 0)))


def decking(f):
    """Black tread panels in an aluminium edge."""
    for y in range(f.h):
        for x in range(f.w):
            e = min(x, y, f.w - 1 - x, f.h - 1 - y)
            if e < 5:
                f.set(x, y, T("alu", .3 if e else .9))
            elif x % 32 in (0, 31) or y % 32 in (0, 31) or e == 5:
                f.set(x, y, T("graphite", -.4))
            else:
                f.set(x, y, T("graphite", 1.3 + (.6 if (x + 2 * (y // 2 % 2)) % 4 == 0 and y % 2 == 0 else 0)))


# ---- the berthing ring, a whole face of it -----------------------------------------
def ring_face(lit=("go", 0)):
    """End on: a bright flange, a dark seal with sixteen bolts and four latches,
    a bulkhead, and a square hatch 1.3 m wide with a port in it."""
    def fn(f):
        c = f.w / 2
        for y in range(f.h):
            for x in range(f.w):
                dx, dy = x + .5 - c, y + .5 - c
                r = math.hypot(dx, dy)
                a = (math.atan2(dy, dx) / math.tau * 16 + .5) % 16
                if r > c - 2.6:
                    t = T("stainless", 1 if r > c - 1.4 else .2)
                elif r > c - 7.4:
                    big_, k = int(a) % 4 == 2, abs(a % 1 - .5)
                    t = T("stainless", .8) if big_ and k < .42 and r > c - 6.2 else T("stainless", .5) if k < .13 and c - 6 < r < c - 3.6 else T("graphite", -.5)
                elif r > c - 8.6:
                    t = T("stainless", .6)
                else:
                    t = T("white", -.3 if r > c - 9.8 else .7)
                f.set(x, y, t)
        o = int(c) - 10
        for y in range(20):
            for x in range(20):
                e = min(x, y, 19 - x, 19 - y)
                if e == 0 and (x in (0, 1, 18, 19) and y in (0, 1, 18, 19)):
                    continue
                f.set(o + x, o + y, T("ink", 0) if e == 0 else T("alu", 1.2 if e == 1 else .3 + (.5 if x % 6 == 0 or y % 6 == 0 else 0)))
        for x, y in ((3, 9), (16, 9), (9, 16), (10, 16), (3, 10), (16, 10)):
            f.set(o + x, o + y, T("safety", .6))
        for y in range(6):
            for x in range(6):
                if (x in (0, 5)) + (y in (0, 5)) < 2:
                    f.set(o + 7 + x, o + 5 + y, T("ink", 0) if x in (0, 5) or y in (0, 5) else ("cold", 5 if y < 3 else 4, 1))
        f.set(o + 21, o + 2, (*lit, 1)), f.set(o + 21, o + 3, (*lit, 1))
    return round_cap(Paint(fn), f_r(), 16)


def f_r():
    return RING - .5


# ---- round things lying down -------------------------------------------------------
def module(b, c, r, x0, x1, skin, back=None, n=16, skip=(7, 8, 9)):
    """A lying vessel along x whose two halves are each painted as one sheet:
    rows run from the top facet down to the bottom one, as seen from that side."""
    y, z = c
    h, turns = _facets(r, n)
    w = 2 * h
    memo = {}

    def lay(k, d):
        half = 0 if k <= n // 2 else 1

        def fn(f):
            if half not in memo:
                memo[half] = (back if half and back else skin)(Face(x1 - x0, w * (n // 2 + 1), pal=f.pal))
            s = memo[half]
            for j in range(f.h):
                for i in range(f.w):
                    row = k * w + (w - 1 - j if d == "north" else j)
                    col = f.w - 1 - i if d == "north" else i
                    f.px[j][i] = s.px[row][col] if not half else s.px[n * w + w - 1 - row][f.w - 1 - col]
        return Paint(fn)
    for a in turns:
        for (dy, dz), faces in (((r, h), (("up", 0), ("down", n // 2))), ((h, r), (("south", n // 4), ("north", 3 * n // 4)))):
            q = {}
            for d, k in faces:
                k = (k + round(a / (360 / n))) % n
                if k not in skip:
                    q[d] = lay(k, d)
            if q:
                b.box((x0, y - dy, z - dz), (x1, y + dy, z + dz), None, solid=False, rot=("x", a, (x0, y, z)), **q).facet = "tb"
    _fill(b, (x0, y - r, z - r), (x1, y + r, z + r), "x")


def gores(b, P, Q, r0, r1, paint, inside=None, n=16, skip=(), top=(0, 1, 0)):
    """A tapered shell round the line P to Q, r0 at P to r1 at Q, a flat gore to
    each facet, the first toward `top`. The top of each drawing is its P end."""
    ax = [q - p for p, q in zip(P, Q)]
    H = math.sqrt(sum(v * v for v in ax))
    ax = [v / H for v in ax]
    e2 = _cross(ax, top)
    l = math.sqrt(sum(v * v for v in e2))
    e2 = [v / l for v in e2]
    e1 = _cross(e2, ax)
    L = math.hypot(H, r1 - r0)
    k = math.tan(math.pi / n)
    w, h = math.ceil(2 * max(r0, r1) * k + .4), max(1, round(L + .4))
    rm = (r0 + r1) / 2
    for i in range(n):
        if i in skip:
            continue
        a = math.tau * i / n
        e = [e1[j] * math.cos(a) + e2[j] * math.sin(a) for j in range(3)]
        u = tuple((-ax[j] * H + e[j] * (r0 - r1)) / L for j in range(3))
        t = _cross(u, e)
        l = math.sqrt(sum(v * v for v in t))
        t = tuple(v / l for v in t)
        nn = _cross(t, u)
        C = [(P[j] + Q[j]) / 2 + e[j] * rm - nn[j] * .5 for j in range(3)]

        def cut(q):
            def fn(f):
                q(f)
                for y in range(f.h):
                    half = (rm + (f.h / 2 - y - .5) * (r0 - r1) / L) * k + .55
                    for x in range(f.w):
                        if abs(x + .5 - f.w / 2) > half:
                            f.set(x, y, None)
            return Paint(fn)
        sheet(b, C, t, u, w, h, cut(paint), inside and cut(inside))


def nose(b, c, r0, r1, x0, x1, paint):
    gores(b, (x0, *c), (x1, *c), r0, r1, paint)


# ---- fittings shared by both -------------------------------------------------------
def skirt(f):
    """The last stretch before a ring: a ring of tiles to each course, a joint
    down each gore; then the dark seal and bright flange."""
    k = math.tan(math.pi / 16)
    for y in range(f.h):
        half = (RING + (R_HUB - RING) * (y + .5) / f.h) * k
        for x in range(f.w):
            f.set(x, y, T("white", .85 - (1 if x + .5 - f.w / 2 > half - .6 or y % 6 == 2 else 0)))
    for x in range(f.w):
        f.set(x, 0, T("stainless", 1)), f.set(x, 1, T("stainless", 0)), f.set(x, 2, T("ink", 0))


def hips(r0, r1):
    """Flashing over the hips of an eight-sided shoulder, a rail at head and foot."""
    def fn(f):
        c, k = f.w / 2, math.tan(math.pi / 8)
        for y in range(f.h):
            half = (r1 + (r0 - r1) * (y + .5) / f.h) * k
            for x in range(f.w):
                e = half - abs(x + .5 - c)
                if e < 2.2 or y < 2 or y >= f.h - 2:
                    f.set(x, y, T("alu", .9 if e < 1.2 or y in (0, f.h - 1) else .1))
    return Paint(fn)


def dock(m, b, name, c, y0, foot=20):
    """The ring facing up, on a foil skirt: a pod sits on it between four
    guides, which open to take it and close to hold it."""
    x, z = c
    cone(b, c, foot, RING, y0, y0 + 11, foil_hub(.1, 5, 0))
    vcyl(b, c, RING, y0 + 11, y0 + 15, fill("stainless", .2) + hseam(2), ring_face(lit=("amber", 0)), rim=False)
    g = fill("graphite", 1.4) + frame("stainless", .4, 1) + box(3, 2, 4, 1, "safety", .6)
    for i, a in enumerate(range(45, 360, 90)):
        s, c = math.sin(math.radians(a)), math.cos(math.radians(a))
        e, t = (s, 0, c), (c, 0, -s)
        u = tuple(.94 * (0, 1, 0)[k] + .34 * e[k] for k in range(3))
        foot_ = tuple((x, y0 + 12, z)[k] + e[k] * (RING - 1) for k in range(3))
        turn = (lambda v: v) if not isinstance(b, Turn) else b.vec
        p = m.part("%s_guide%d" % (name, i), anim=anim("spin", b.pt(foot_) if isinstance(b, Turn) else foot_, turn(t), "work", scale=16, wave="tri"))
        p = Turn(p, b.k, b.s) if isinstance(b, Turn) else p
        sheet(p, [(x, y0 + 17, z)[k] + e[k] * (RING + .5) for k in range(3)], t, u, 10, 13, g, g)


def radial(b, x, depth):
    """A ring on the north edge at x, its trunk running back into the hull."""
    def trunk(f):
        foil_hub(.2, 7, 0)(f)
        for y in range(f.h):
            for i, v in ((0, 1), (1, .2), (2, -1.2), (3, .8), (4, .5), (5, -.8)):
                f.set(f.w - 1 - i, y, T("stainless" if i < 3 else "alu", v))
    _lying(b, x, depth, Paint(trunk))
    b.box((x - RING, AXIS - RING, 1), (x + RING, AXIS + RING, 2), None, north=ring_face(), solid=False).facet = "lrtb"


def _lying(b, x, depth, paint, n=16, r=RING):
    """Trunk along z from 0 to depth, axis at (x, AXIS)."""
    h, turns = _facets(r, n)

    def strip(d):
        def fn(f):
            a = Face(depth, 2 * h, pal=f.pal)
            paint(a)
            for j in range(f.h):
                for i in range(f.w):
                    # distance from the ring: the paint's right-hand end is the ring
                    q = i if d == "west" else f.w - 1 - i if d == "east" else j
                    f.px[j][i] = a.px[(j if d in ("east", "west") else i) % a.h][depth - 1 - q]
        return Paint(fn)
    for a in turns:
        for dy, dx, fs in ((r, h, ("up", "down")), (h, r, ("east", "west"))):
            b.box((x - dx, AXIS - dy, 0), (x + dx, AXIS + dy, depth), None, solid=False, rot=("z", a, (x, AXIS, 0)), **{d: strip(d) for d in fs}).facet = "lr" if dy == r else "tb"
    _fill(b, (x - r, AXIS - r, 0), (x + r, AXIS + r, depth), "z")


def bollard(b, x, z):
    """A running light at the corner, low enough to walk loads past."""
    b.box((x - 5, DECK_HUB, z - 5), (x + 5, DECK_HUB + 4, z + 5), fill("alu", .3), up=fill("alu", .7) + bolts(y=1, pitch=7, start=1) + bolts(y=-2, pitch=7, start=1))
    lamp(b, (x - 2, DECK_HUB + 4, z - 2), (x + 2, DECK_HUB + 7, z + 2), "sodium", 1)


# ---- hub ---------------------------------------------------------------------------
NAMES_HUB = ("LOG", "CTL", "HAB", "LAB")


def hull(L, name=None):
    """A hub module's skin. Plain, its outer end is at the left; named, it is the
    outward flank, seen from outside, with its outer end at the right."""
    def fn(f):
        panels(26, 14, .6)(f)
        for x in (24, 74):                                           # ring frames either side of the dock
            for y in range(f.h):
                for i, v in enumerate((-1.6, 1.2, .8, .3, -1.4)):
                    f.set(x + i, y, T("alu", v - (.9 if y % 7 == 3 and i == 2 else 0)))
        at(0, 0, 8, f.h, tiles(0, 7))(f)
        at(130, 0, 8, f.h, tiles(0, 7))(f)
        for x in range(82, 128):                                     # a hand rail for people outside
            if x % 15:
                f.set(x, 33, T("safety", .8)), add(f, x, 34, -1.1)
        if name:
            _mirror(f)
            big_hub(name, 12, 43, 2)(f)
            text("14.2 T", 12, 58, "ink")(f)
    return Paint(fn)


def bottle(f):
    foil_hub(.3, 11, 0)(f)
    for x in (6, 7, 8, 22, 23, 24, 38, 39, 40):
        for y in range(f.h):
            f.set(x, y, T("alu", .9 if x % 2 == 0 else .3))


def radiator_hub(f):
    """Black fin plate with one coolant line snaking over it, a bright header
    along the root and three leaves hinged end to end."""
    fill("graphite", .1)(f)
    for y in range(f.h):
        leaf, j = y // 21, y % 21
        for x in range(f.w):
            if x < 4:
                f.set(x, y, T("alu", (.2, 1.4, .6, -.8)[x]))
            elif j == 0:
                f.set(x, y, T("ink", 0))
            elif x == f.w - 1:
                f.set(x, y, T("graphite", 2))
            elif j in (4, 9, 14, 19) and x < f.w - 4 or (x == 5 and j in (10, 11, 12, 13)) or (x == f.w - 5 and (4 <= j <= 9 or 14 <= j <= 19)):
                f.set(x, y, T("alu", -.2))
            else:
                f.set(x, y, T("graphite", .3 if x % 3 else -.7))


def cupola(f):
    """One flank of the control cupola: a tapered window in a heavy frame, dark
    desks along the sill, a lit ceiling."""
    fill("alu", .9)(f)
    c = f.w / 2
    for y in range(2, f.h - 3):
        half = 4.6 + y * .37
        for x in range(f.w):
            e = abs(x + .5 - c)
            if e < half:
                f.set(x, y, T("ink", 0) if e > half - 1 or y in (2, f.h - 4) else ("cold", 6 if y < 5 else 5 if y < 9 else 4, 1))
        for x in range(int(c) - 7, int(c) + 7):
            if y > 11 and (x // 2) % 3 and f.get(x, y) and len(f.get(x, y)) > 2:
                f.set(x, y, ("cold", 2, 1))


def hub():
    S = 256
    m = Model(HUB, (8, 8), "none", res=32, contact=0, pose={"work": .3})
    b = m.part("body")
    b.box((0, 0, 0), (S, DECK_HUB, S), Paint(keel), up=Paint(decking))
    for k in range(4):
        q = Turn(b, k, S)
        # module: lies along the north edge, its outer end on the west one
        module(q, (AXIS, 64), R_HUB, 14, 152, hull(138), hull(138, "%s-%d" % (NAMES_HUB[k], k + 1)))
        nose(q, (AXIS, 64), RING, R_HUB, 0, 14, Paint(skirt))
        q.box((1, AXIS - RING, 64 - RING), (2, AXIS + RING, 64 + RING), None, west=ring_face(), solid=False).facet = "lrtb"
        radial(q, 64, 39)
        dock(m, q, "dock%d" % k, (64, 64), 80)
        for x in (30, 92):                                           # cradles
            q.box((x, DECK_HUB, 38), (x + 7, 30, 90), fill("alu", -.4), only=("east", "west", "north", "south"))
        bollard(q, 10, 10)
        q.box((22, DECK_HUB, 5), (36, DECK_HUB + 15, 23), fill("white", .1) + frame("alu", .4, 1), north=fill("white", .1) + frame("alu", .4, 1) + recess(3, 4, 8, 4) + box(5, 9, 4, 1, "safety", .6),
              up=fill("white", .1) + frame("alu", .4, 1) + box(3, 8, 8, 2, "alu", 1))
        pipe(q, [(149, DECK_HUB + 13, 14), (149, 50, 14), (149, 50, 34)], 3, "alu", .4)
        # nitrogen bottles in their straps
        module(q, (DECK_HUB + 13, 14), 12, 100, 146, Paint(bottle), n=8, skip=(3, 4, 5))
        for x, d in ((99, "west"), (146, "east")):
            q.box((x, DECK_HUB + 1, 2), (x + 1, DECK_HUB + 25, 26), None, solid=False, **{d: round_cap(foil_hub(.5, 11, 0), 12, 8)}).facet = "lrtb"
        q.box((90, DECK_HUB, 26), (97, 74, 27), ladder("safety", -.2), only=("north", "south"), solid=False)
        # truss arm from the core to the edge
        lat = Paint(lambda f: [f.set(x, y, T("alu", .8 if y in (0, f.h - 2) else .2) if y < 2 or y > f.h - 3 or x % 18 < 2 or abs((x % 18) - (y if x // 18 % 2 else f.h - y)) < 1.2 else None) for y in range(f.h) for x in range(f.w)] and None)
        cap = _quarter(lat, "up")
        q.box((120, 100, 6), (136, 116, 82), None, east=lat, west=lat, up=cap, down=cap, north=fill("alu", .4) + frame("alu", 1, 2), solid=False)
        q.box((125, 105, 7), (131, 111, 82), foil_hub(-.6, 0, 0), only=("east", "west", "up", "down"))
        lamp(q, (126, 116, 8), (130, 119, 12), "red", 0)
        for s in (-1, 1):
            x = 128 + 10 * s
            piv = (x, 114, 40)
            w = m.part("radiator_%s%d" % ("ab"[s > 0], k), anim=anim("spin", q.pt(piv), q.vec("z"), "work", scale=6 * s, wave="tri"))
            face = Paint(radiator_hub) if s > 0 else Paint(lambda f: (radiator_hub(f), _mirror(f), None)[-1])
            lo, hi = ((x, 113, 8), (x + 34, 115, 72)) if s > 0 else ((x - 34, 113, 8), (x, 115, 72))
            Turn(w, k, S).box(lo, hi, fill("alu", .4), up=face, down=face, rot=("z", 32 * s, piv))
    # high-gain dish on the core's shoulder, following a relay
    b.box((95, 122, 95), (100, 148, 100), fill("alu", .3) + hseam(8), up=fill("alu", .8))
    d = m.part("dish", anim=anim("spin", (97, 148, 97), (0, 1, 0), "work", scale=35, wave="tri"))
    d.box((95, 148, 95), (100, 153, 100), fill("graphite", 1))
    ax = (.58, .57, -.58)
    P, Q, F = ([v + k * a for v, a in zip((97, 153, 97), ax)] for k in (0, 5, 13))
    gores(d, P, Q, 3, 12, fill("alu", -.2) + hseam(6), fill("alu", 1.2) + hseam(6), n=12)
    bar(d, P, F, fill("graphite", 1.5), 2)
    # core: the node the four are berthed to
    C = (128, 128)
    side = Paint(lambda f: (tiles(0, 8)(f), at(0, 0, f.w, 5, fill("alu", .8) + hseam(4) + bolts(y=1, pitch=5))(f), at(0, 22, f.w, 14, foil_hub(.2, 9))(f), None)[-1])
    vcyl(b, C, 48, 62, 124, side, n=8)
    cone(b, C, 48, 31, 124, 134, tiles(.35, 8) + hips(48, 31), n=8)
    vcyl(b, C, 31, 134, 138, fill("graphite", .6), n=8)
    cone(b, C, 31, 17, 138, 151, Paint(cupola), n=8)
    b.box((111, 151, 111), (145, 152, 145), None, up=round_cap(fill("alu", .9) + frame("alu", .5, 2) + Paint(lambda f: [f.set(x, y, ("cold", 6 if (x + y) % 11 < 3 else 5, 1)) for y in range(f.h) for x in range(f.w) if math.hypot(x + .5 - 17, y + .5 - 17) < 11] and None), 17, 8), solid=False).facet = "lrtb"
    return m


def _mirror(f):
    for row in f.px:
        row.reverse()


# ---- cargo bay ---------------------------------------------------------------------
def drum(f):
    """Unrolled, 44 px to a face, south in the middle: shield panels on the
    axes, where the rings are, and a two-leaf cargo door on each diagonal."""
    panels(22, 16, .6)(f)
    for i in range(1, 8, 2):
        at(44 * i, 0, 44, f.h, cargo_door(i // 2 + 1))(f)
    for x in range(f.w):
        for y, v in ((0, 1.4), (1, .8), (2, .3), (3, -1.5)):
            f.set(x, y, T("alu", v - (.8 if x % 6 == 2 and y == 1 else 0)))
        if x % 44 in (0, 43):
            for y in range(4, f.h):
                f.set(x, y, T("alu", .9 if x % 44 else .1))


def cargo_door(n):
    """Two leaves 1 m wide and 2.8 m high on lift-off hinges, bar locked."""
    def fn(f):
        tiles(0, 8)(f)
        X, Y, W, H = 5, 15, 34, f.h - 15
        f.rect(X - 1, Y - 1, W + 2, H + 1, T("ink", 0))
        for q in (0, 1):
            x0 = X + q * 18
            for y in range(Y, Y + H):
                for x in range(x0, x0 + 16):
                    i, j = x - x0, y - Y
                    v = 1.3 if j == 0 or i == 0 else -.6 if i == 15 or j == H - 1 else .9 - (1.1 if j % 11 == 10 else 0) + (.6 if j % 11 == 0 else 0)
                    f.set(x, y, T("alu", v))
            b = x0 + (12 if q == 0 else 3)                           # lock rod, cams, handle
            for y in range(Y + 1, Y + H - 1):
                f.set(b, y, T("stainless", 1.6)), f.set(b + 1, y, T("graphite", 0))
            for y in (Y + 3, Y + H - 5):
                f.rect(b - 1, y, 4, 2, T("graphite", .4))
            f.rect(b - 1, Y + 26, 4, 6, T("safety", .6))
            for y in (Y + 5, Y + 22, Y + H - 8):
                f.rect(x0 + (0 if q == 0 else 15), y, 1, 4, T("graphite", 0))
        big_hub("C%d" % n, X + 19 + 5, Y + 11, 1)(f)
        light(X + 24, 8, 10, 2, "cold", 6)(f)
        text("CARGO", X, 7, "ink")(f)
    return Paint(fn)


def roof(i):
    """The shoulder: white tiles on the axes, a body radiator on each diagonal."""
    def fn(f):
        if i % 2 == 0:
            tiles(.25, 8)(f)
            text("BAY 40 T", f.w // 2 - 15, f.h - 10, "ink")(f)
        else:
            fill("graphite", .1)(f)
            for y in range(f.h):
                for x in range(f.w):
                    if y % 5 == 2:
                        f.set(x, y, T("alu", -.3))
                    elif x % 3 == 0:
                        add(f, x, y, -.8)
    return Paint(fn) + hips(53, 24)


def bay():
    S = 128
    m = Model(BAY_HUB, (4, 4), "none", res=32, contact=0, pose={"work": .3})
    b = m.part("body")
    b.box((0, 0, 0), (S, DECK_HUB, S), Paint(keel), up=Paint(decking))
    vcyl(b, (64, 64), 53, DECK_HUB, 78, Paint(drum), n=8)
    cone(b, (64, 64), 53, 24, 78, 88, roof, n=8)
    dock(m, b, "dock", (64, 64), 86, 21)
    for k in range(4):
        q = Turn(b, k, S)
        radial(q, 64, 14)
        bollard(q, 10, 10)
    return m


# ==== thruster ==== from fp-thruster/thruster.py
# Thruster: a vacuum upper-stage engine, lying in its thrust frame.
#
# Ancestor: the expander-cycle upper-stage engine: a drum of a stage, a thrust
# cone, a gimbal, two turbopumps beside a small chamber, a bell cooled through
# its own wall as far as the inlet ring and bare carbon beyond it. The drum
# sits in an aluminium yoke clamped to the platform; both propellants come in
# through the yoke's sides. Built in orbit: no paint, no rust, no skid.
#
# Shells are true sixteen- or eight-sided, laid along any axis by `shell`.

X, Z = (1, 0, 0), (0, 0, 1)
UP = (0, 1, 0)
CX, CY = 64, 60                                     # the thrust line


# ---- round work ----------------------------------------------------------------------
def shell(b, A, c, r0, r1, a0, a1, tone, n=16, inner=None, only=None, up=UP, raw=False):
    """`n` flat gores round axis A, r0 at a0 to r1 at a1 (radii across the flats).
    c: a point on the axis. Gore 0 is on top, counting toward the east side for a
    shell along z. `tone(i, s, d)` paints gore i: s px round from its middle, d px
    along from a0. a0 == a1 makes a flat ring, facing on along A if r0 > r1."""
    side = _cross(up, A)
    L = math.hypot(a1 - a0, r1 - r0)
    k = math.tan(math.pi / n)
    w, h = math.ceil(2 * max(r0, r1) * k + .4), max(1, round(L + .4))
    base = [0 if A[j] else c[j] for j in range(3)]
    for i in range(n):
        if only is not None and i not in only:
            continue
        a = math.tau * i / n
        e = [side[j] * math.sin(a) + up[j] * math.cos(a) for j in range(3)]
        t = [-(side[j] * math.cos(a) - up[j] * math.sin(a)) for j in range(3)]
        u = [(e[j] * (r1 - r0) + A[j] * (a1 - a0)) / L for j in range(3)]
        nn = _cross(t, u)
        rm = (r0 + r1) / 2
        C = [base[j] + e[j] * rm + A[j] * (a0 + a1) / 2 - nn[j] * .5 for j in range(3)]

        def cut(fn, sg, i=i):
            if fn is None:
                return None

            def draw(f):
                for y in range(f.h):
                    v = f.h / 2 - y - .5
                    half = (rm + v * (r1 - r0) / L) * k + .55
                    for x in range(f.w):
                        q = x + .5 - f.w / 2
                        if abs(q) <= half:
                            p = fn(i, sg * q, v + L / 2)
                            if p:
                                f.set(x, y, p)
            return Paint(draw)
        q = sheet(b, C, tuple(t), tuple(u), w, h, cut(tone, -1), cut(inner, 1), raw=raw)
        q.clean = True


def disc(b, A, c, r, a, paint, n=16, out=1):
    """A flat end at a along x or z, facing along A (out 1) or back (-1), a px thick."""
    lo, hi = (a - 1, a) if out > 0 else (a, a + 1)
    nm = {(0, 1): "east", (0, -1): "west", (2, 1): "south", (2, -1): "north"}[0 if A[0] else 2, out]
    l, h = [c[j] - r for j in range(3)], [c[j] + r for j in range(3)]
    j = 0 if A[0] else 2
    l[j], h[j] = lo, hi
    b.box(l, h, None, solid=False, **{nm: round_cap(paint, r, n)}).facet = "lrtb"


def rings(*rs):
    """Concentric discs, outermost first: (radius, material, tone)."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                q = math.hypot(x + .5 - f.w / 2, y + .5 - f.h / 2)
                for r, m, d in rs:
                    if q < r:
                        f.set(x, y, T(m, d))
    return Paint(fn)


def core_thruster(b, lo, hi):
    """Unseen solid, so that neighbours are shaded by a round thing."""
    b.box(lo, hi, None)


# ---- surfaces ------------------------------------------------------------------------
def flat(m, d=0):
    return lambda i, s, a: T(m, d)


def glyphs(s, k=2):
    """A stencil as a set of (across, down) texels, k px to a stroke."""
    return {(4 * k * q + k * i + a, k * j + c) for q, ch in enumerate(s) for j, r in enumerate(_G[ch]) for i, v in enumerate(r) if v == "#" for a in range(k) for c in range(k)}


def crinkle_thruster(x, y, seed=0):
    """Thermal blanket: creased film, no two facets at one angle."""
    v = noise(x, y, 5, seed) + .5 * noise(x + 40, y, 2.6, seed + 1)
    d = 3.6 * (v / 1.5 - .5)
    if abs(noise(x, y, 6, seed + 2) - .5) < .035:
        d += 1.5                                    # a crease catches the light
    return d


def tiles_thruster(x0, y0, w, h, p=8, seed=0):
    """White insulation tiles, a dark gap round each, no two quite one white."""
    def fn(f):
        W, H = w or f.w - 2 * x0, h or f.h - 2 * y0
        for j in range(H):
            for i in range(W):
                gap = i % p == p - 1 and i < W - 1 or j % p == p - 1 and j < H - 1
                f.set(x0 + i, y0 + j, T("white", -1.5 if gap else .55 + .8 * (h01(i // p, j // p, seed) - .5) + (.3 if j % p == 0 else 0)))
    return Paint(fn)


def plate(d=0):
    """Machined aluminium: a lit flange all round, bolted."""
    return fill("alu", d) + frame("alu", d + .5, 2)


def fins(m="graphite"):
    """Radiator face: black louvres in a thin frame."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                e = min(x, y, f.w - 1 - x, f.h - 1 - y)
                f.set(x, y, T("alu", .4) if e == 0 else T(m, (-1.2, .5, 1.3)[y % 3] - (1.2 if x in (f.w // 3, 2 * f.w // 3) else 0)))
    return Paint(fn)
MARK = glyphs("TH4")


def letter(ch, x, y):
    """One big letter: which fluid the fitting beside it takes."""
    return Paint(lambda f: [f.set(x + i, y + j, T("ink", 0)) for i, j in glyphs(ch)] and None)


def number(x, y):
    """The unit's number, two px to a stroke."""
    return Paint(lambda f: [f.set(x + i, y + j, T("ink", 0)) for i, j in MARK] and None)


def drum_thruster(i, s, d):
    """The stage: bolted frames at both ends, tiles between."""
    e = abs(s) > 8.2
    if d < 6 or d > 34:
        q = min(d, 40 - d)
        k = .5 if q < 1 or 5 <= q < 6 else -.2
        if 2 <= q < 4 and int(s + 9) % 6 in (2, 3):
            k += 1.3 if q < 3 else -.9
        return T("alu", k - (.9 if e else 0))
    x, y = d - 6, s + 9
    gap = int(x) % 7 == 6 or e or int(y) == 9
    return T("white", -1.4 if gap else .55 + .9 * (h01(int(x) // 7, i * 3 + (y > 9), 3) - .5))


def cone_skin(i, s, d):
    v = crinkle_thruster(s + i * 17, d, 6)
    if abs(s) > 5 and d % 6 < 1:
        v += 1.2                                    # tape
    return T("foil", v - .1)
TUBE = (.75, -.75, .15)


def tubes(z0, tint=False):
    """The cooled wall: hundreds of tubes brazed side by side, hooped."""
    def fn(i, s, d):
        z = z0 + d
        k = -.5 + TUBE[int(math.floor(s + 60)) % 3]
        hoop = (z - 108) % 9
        if hoop < 2:
            return T("steel", .9 if hoop < 1 else .1)
        if hoop < 3:
            k -= 1.3
        if tint and z < 116:
            return T("copper", k - .4)
        if tint and z < 121 and h01(int(s + 40), int(z), 4) < (121 - z) / 5:
            return T("copper", k - .8)
        return T("steel", k)
    return fn
HOOPS = (168, 188, 208)


def carbon(z0):
    """The bare extension: cloth-wound carbon, blued by heat next to the ring,
    three stiffening hoops."""
    def fn(i, s, d):
        z = z0 + d
        k = .9 + .9 * (noise(s + 20 * i, z * 3, 7, 9) - .5) + (.5 if (int(s + 40) - int(z)) % 6 < 2 else 0)
        for h in HOOPS:
            if h <= z < h + 3:
                return T("char", 2.2 if z < h + 1 else 1.1)
            if h + 3 <= z < h + 5:
                k -= 1.3
        if z < 162 and h01(int(s + 40) // 2, int(z), 6) < (162 - z) / 11:
            return T("char", k + .4)
        return T("graphite", k)
    return fn


def lining(z0, wall):
    """Inside the bell, looking up it."""
    def fn(i, s, d):
        z = z0 + d
        if wall == "steel":
            return T("steel", -1.4 + .6 * TUBE[int(math.floor(s + 60)) % 3])
        k = .5 + (.6 if int(s + 40) % 5 == 0 else 0) + (z - 150) / 70
        if any(h <= z < h + 2 for h in HOOPS):
            k -= .9
        return T("graphite", k)
    return fn


# ---- the parts -----------------------------------------------------------------------
BELL = [(108, 9), (116, 19), (128, 29), (146, 39), (180, 48), (228, 54)]


def bell_r(z):
    for (a, p), (c, q) in zip(BELL, BELL[1:]):
        if a <= z <= c:
            return p + (q - p) * (z - a) / (c - a)
    return BELL[-1][1]


def port(b, west, z, fuel):
    """A machined fitting with a round mouth at the footprint's edge, to suit the
    pipe's clamp (r 12). Fuel has a square flange, oxidiser an eight-sided one;
    the colour band runs round the rim, where a joined pipe does not hide it."""
    x0, x1, d = (0, 5, "west") if west else (123, 128, "east")
    mouth = rings((12, "alu", -.5), (10.6, "stainless", .5), (9.2, "rubber", .4), (8.2, "ink", 0))
    if fuel:
        face = fill("alu", .5) + frame("alu", 1.1, 1) + mouth
        pins = Paint(lambda f: [f.set(x, y, T("steel", k)) for x, y, k in ((2, 2, 2), (f.w - 4, 2, 2), (2, f.h - 4, 2), (f.w - 4, f.h - 4, 2), (3, 3, -1.5), (f.w - 3, 3, -1.5), (3, f.h - 3, -1.5), (f.w - 3, f.h - 3, -1.5))] and None)
        band = box(2 if west else 1, 0, 2, 26, "fuelmark", 0)
        b.box((x0, 0, z - 13), (x1, 25, z + 13), fill("alu", .5) + band, up=fill("alu", .8) + band, **{d: face + pins})
    else:
        shell(b, X, (0, 12, z), 12, 12, x0, x1, lambda i, s, a: T("oxmark", 0) if (2 <= a < 4 if west else 1 <= a < 3) else T("alu", .8), n=8, only=(0, 1, 2, 3, 5, 6, 7))
        disc(b, X, (0, 12, z), 12, 0 if west else 128, fill("alu", 1) + mouth, 8, -1 if west else 1)
        core_thruster(b, (x0 + 1, 5, z - 7), (x1 - 1, 19, z + 7))


def yoke(b):
    """Box girders round three sides, clamped to the deck, with the ports in them."""
    def side(L):                                    # z runs 2..100 on the long outer faces
        return plate(0) + tiles_thruster(3, 4, None, 15, 8, 2) + bolts(y=-3, pitch=6)
    top = plate(.1)
    b.box((4, 0, 3), (124, 28, 35), side(120), up=top + vseam(34, 85), north=side(120) + box(34, 0, 52, 28, "alu", -.2) + bolts(y=3, pitch=6) + hseam(17, x0=34, x1=86) + number(49, 5))
    for x0, x1, s, inn in ((4, 22, "west", "east"), (106, 124, "east", "west")):
        at_ = 5 if s == "west" else 38                 # either way round, fuel is on the reader's left
        skin = side(65) + number(at_, 4) + text("FUEL", at_ - 1, 16, "ink", 0) + text("OX", at_ + 17, 16, "ink", 0)
        b.box((x0, 0, 35), (x1, 24, 100), side(65), **{s: skin, inn: plate(-.3) + hseam(12)}, up=plate(.1) + hseam(20, 44) + bolts(x=1, pitch=6) + bolts(x=-2, pitch=6)
              + letter("F" if s == "west" else "O", 6, 5) + letter("O" if s == "west" else "F", 6, 48),
              south=plate(0) + hazard(2, 3, 14, 6, 3))
        b.box((x0 + 2, 0, 100), (x1 - 2, 7, 109), fill("char", .9), up=fill("char", 1.3) + bolts(y=3, pitch=4, start=3))
        # the saddle the drum's trunnion hangs in
        a, c = (6, 22) if s == "west" else (106, 122)
        web = plate(0) + recess(4, 5, 8, 10)
        b.box((a, 28, 7), (c, 47, 35), plate(.1), north=web, south=web, up=plate(.4))
        b.box((a, 47, 12), (c, 66, 30), plate(.1), north=web, south=web, up=plate(.4) + rings((5, "char", 1), (3.4, "steel", 1.4)))
        lx = a - 1 if s == "west" else c
        b.box((lx, 28, 17), (lx + 1, 66, 25), None, **{s: ladder("safety", -.4)}, solid=False)
    for w in (True, False):
        for z in (17, 80):
            port(b, w, z, w == (z == 17))           # fuel: west front, east middle; oxidiser: the other two


def stage(b):
    c = (CX, CY, 0)
    shell(b, Z, c, 45, 45, 4, 44, drum_thruster)
    core_thruster(b, (CX - 31, CY - 31, 5), (CX + 31, CY + 31, 43)), core_thruster(b, (CX - 42, CY - 16, 5), (CX + 42, CY + 16, 43)), core_thruster(b, (CX - 16, CY - 42, 5), (CX + 16, CY + 42, 43))
    shell(b, Z, c, 34, 45, 4, 4, lambda i, s, d: T("alu", .5 if d > 9 else -.2 + (1.2 if 5 <= d < 6 and int(s + 9) % 6 == 2 else 0)))
    hatch = rings((36, "alu", -.9), (33, "foil", .2), (20, "alu", .8), (17, "white", .6), (6, "alu", .4), (4, "glass", 0))
    creases = Paint(lambda f: [f.set(x, y, T("foil", crinkle_thruster(x, y, 3))) for y in range(f.h) for x in range(f.w) if 20 <= math.hypot(x + .5 - f.w / 2, y + .5 - f.h / 2) < 33] and None)
    disc(b, Z, c, 35, 5, hatch + creases + box(None, 47, 10, 2, "steel", -1), out=-1)
    shell(b, Z, c, 45, 35, 44, 44, lambda i, s, d: T("alu", .4 if d < 1 else -.4 + (1.2 if 4 <= d < 5 and int(s + 9) % 6 == 2 else 0)))
    shell(b, Z, c, 35, 13, 43, 62, cone_skin)
    core_thruster(b, (CX - 22, CY - 22, 43), (CX + 22, CY + 22, 50)), core_thruster(b, (CX - 14, CY - 14, 50), (CX + 14, CY + 14, 58))
    # gimbal block
    b.box((CX - 9, CY - 9, 61), (CX + 9, CY + 9, 65), plate(-.2))
    b.box((CX - 4, CY - 8, 65), (CX + 4, CY + 8, 71), fill("char", 1))
    # black radiators on the drum's shoulders
    for sg in (1, -1):
        with b.rotated("z", -40 * sg, (CX, CY, 0)):
            b.box((CX - 17, CY + 48, 6), (CX + 17, CY + 50, 42), fill("graphite", 1), up=fins())
            b.box((CX - 12, CY + 44, 12), (CX + 12, CY + 48, 36), fill("char", 0), only=("north", "south", "east", "west"))
    # grapple fixture on the centre line, over the balance point
    b.box((CX - 7, CY + 45, 17), (CX + 7, CY + 47, 31), plate(.3), up=fill("white", 1) + frame("alu", .6, 1) + box(None, None, 10, 2, "ink", 0) + box(None, None, 2, 10, "ink", 0))
    b.box((CX - 1, CY + 47, 23), (CX + 1, CY + 53, 25), fill("steel", 1.2))
    b.box((CX - 2, CY + 53, 22), (CX + 2, CY + 55, 26), fill("steel", 1.6))
    for x in (CX - 13, CX + 12):                    # hand rails either side of the fixture
        b.box((x, CY + 45, 7), (x + 1, CY + 50, 41), Paint(lambda f: [f.set(i, j, T("safety", .4 if j == 0 else -.4) if j == 0 or i % 11 == 0 else None) for j in range(f.h) for i in range(f.w)] and None), only=("east", "west"), solid=False)
    # running lights: port and starboard
    lamp(b, (8, 66, 14), (11, 69, 17), "red", 0), lamp(b, (117, 66, 14), (120, 69, 17), "go", 0)


def pump(p, x, y, r, z0, z1, m):
    """A turbopump lying beside the chamber: turbine end, barrel, volute."""
    c = (x, y, 0)
    shell(p, Z, c, r - 3, r - 3, z0, z0 + 7, flat("char", 1.2), n=8)
    disc(p, Z, c, r - 3, z0, fill("steel", .6) + rings((3, "ink", 0)), 8, -1)
    shell(p, Z, c, r, r, z0 + 7, z1 - 9, lambda i, s, d: T(m, .2 + (1.1 if int(d) % 6 == 0 else 0) - (.9 if int(d) % 6 == 1 else 0)), n=8)
    disc(p, Z, c, r, z0 + 7, fill(m, .2), 8, -1)
    shell(p, Z, c, r + 3, r + 3, z1 - 9, z1, lambda i, s, d: T("alu", .8 if min(d, 9 - d) < 1 else 0), n=8)
    disc(p, Z, c, r + 3, z1 - 9, fill("alu", .3), 8, -1)
    disc(p, Z, c, r + 3, z1, fill("alu", .2) + rings((r, "alu", -.8), (r - 2, "steel", .4), (3, "char", 0)), 8, 1)
    core_thruster(p, (x - r + 2, y - r + 2, z0 + 1), (x + r - 2, y + r - 2, z1 - 1))


def engine(p):
    c = (CX, CY, 0)
    # injector dome, chamber, throat
    shell(p, Z, c, 8, 16, 69, 76, flat("stainless", .2), n=8)
    shell(p, Z, c, 16, 16, 76, 82, lambda i, s, d: T("char", 1.5 if int(s + 9) % 4 == 1 and 2 <= d < 4 else .6), n=8)
    shell(p, Z, c, 16, 12, 82, 82, flat("char", .9), n=8)
    shell(p, Z, c, 12, 12, 82, 100, lambda i, s, d: T("copper", -.6 + TUBE[int(s + 60) % 3] + (1.4 if int(d) % 8 == 7 else 0)), n=8)
    shell(p, Z, c, 12, 9, 100, 108, lambda i, s, d: T("copper", -1 + TUBE[int(s + 60) % 3]), n=8)
    core_thruster(p, (CX - 9, CY - 9, 70), (CX + 9, CY + 9, 108))
    # bell
    for k, ((z0, r0), (z1, r1)) in enumerate(zip(BELL, BELL[1:])):
        steel = k < 3
        shell(p, Z, c, r0, r1, z0, z1, tubes(z0, True) if steel else carbon(z0), inner=lining(z0, "steel" if steel else "carbon") if k else None)
    # the coolant's inlet ring, and the lip
    ring = lambda i, s, d: T("stainless", .5 + (.8 if abs(s) > 7.5 else 0) - (.5 if d < 1 else 0))             # noqa: E731
    shell(p, Z, c, 38, 45, 139, 143, ring), shell(p, Z, c, 45, 45, 143, 149, ring), shell(p, Z, c, 45, 40, 149, 153, ring)
    shell(p, Z, c, 54, 57, 222, 224, flat("char", 1)), shell(p, Z, c, 57, 57, 224, 228, flat("char", 1.4))
    shell(p, Z, c, 57, 52, 228, 228, flat("char", 2))
    # turbopumps, and their pipes
    pump(p, 36, 54, 10, 74, 104, "stainless"), pump(p, 91, 56, 8, 78, 104, "stainless")
    pipe(p, [(36, 66, 98), (36, 72, 98), (36, 72, 79), (52, 72, 79)], 4, "galv", .6)
    pipe(p, [(101, 60, 99), (101, 82, 99), (101, 82, 142)], 4, "galv", .6)
    # gimbal actuators: from the drum's frame to the ring
    for sg in (1, -1):
        x = CX + sg * 30
        boom(p, (x, 91, 42), (x, 91, 86), 6, 6, fill("char", .8) + hseam(4, -6, -12))
        p.box((x - 4, 87, 86), (x + 4, 95, 90), fill("alu", .4) + frame("alu", .9, 1))
        boom(p, (x, 91, 90), (x + sg, 91, 143), 3, 3, fill("steel", 1.6))


def feeds(b):
    """From the yoke up into the pumps: bellows in a braid."""
    for x, w, top in ((36, 1, 44), (91, 0, 48)):
        lo, hi = (22, x + 5) if w else (x - 5, 106)
        b.box((lo, 7, 94), (hi, 17, 99), fill("alu", 0) + frame("alu", .6, 1))
        shell(b, UP, (x, 0, 96), 6, 6, 17, top, lambda i, s, d: T("foil", (.9, -.2, -1.5)[int(d) % 3]), n=8, up=(0, 0, -1))


def flame(p):
    """White at the throat, a steady jet cooling to pale blue, and loose blue
    streaks round it. All of it is cutout and full-bright: nothing see-through."""
    c = (CX, CY, 0)
    disc(p, Z, c, 17, 116, Paint(lambda f: [f.set(x, y, ("arc", 1, 1) if math.hypot(x + .5 - f.w / 2, y + .5 - f.h / 2) < 12 else ("cold", 5, 1)) for y in range(f.h) for x in range(f.w)] and None), 16)

    def jet(z0, tail=0):
        """Long soft streaks, white upstream, blue down it; torn only at the very end."""
        def fn(i, s, d):
            z = z0 + d
            v = noise(s + i * 11, z * .07, 3, 2)
            if tail and v < (z - tail) / 34:
                return None
            k = (z - 200) / 130 + .9 * (v - .5) + .012 * abs(s)
            return ("arc", 1, 1) if k < .5 else ("arc", 0, 1) if k < 1.1 else ("plume", 5, 1)
        return fn

    def streaks(z0):
        """The edge of the jet, seen as separate threads that thin out to nothing."""
        def fn(i, s, d):
            z = z0 + d
            v = noise(s * 1.3 + i * 13, z * .045, 3, 5)
            if v < .57 + .42 * max(0, z - 220) / 125:
                return None
            return ("plume", 5 if v > .72 else 4, 1)
        return fn
    shell(p, Z, c, 12, 22, 116, 200, jet(116), n=8, raw=True)
    shell(p, Z, c, 22, 19, 199, 266, jet(199), n=8, raw=True)
    shell(p, Z, c, 19, 3, 265, 330, jet(265, 304), n=8, raw=True)
    shell(p, Z, c, 23, 25, 190, 262, streaks(190), n=8, raw=True)
    shell(p, Z, c, 25, 8, 261, 344, streaks(261), n=8, raw=True)

    def cherry(i, s, d):                            # the bare skirt runs dull red just past the ring
        z = 150 + d
        k = (z - 150) / 30 + .5 * (noise(s + i * 7, z, 4, 8) - .5)
        if k > .5 and h01(int(s + 40), int(z), 7) < (k - .5) * 1.9:
            return None
        return ("fire", 1 if k < .12 else 0, 1)
    shell(p, Z, c, bell_r(150) - 1.6, bell_r(180) - 1.6, 150, 180, None, inner=cherry, raw=True)


def thruster():
    m = Model("thruster", (4, 5), "none", res=32, contact=0, overhang=True, pose={"work": 1.0})
    b = m.part("frame")
    yoke(b)
    stage(b)
    feeds(b)
    p = m.part("engine", anim=anim("spin", (CX, CY, 67), (0, 1, 0), "work", scale=4, offset=-2, rate=.25, wave="tri"))
    engine(p)
    flame(m.part("flame", parent="engine"))
    return m


# ==== landing-pad-unloading-bay ==== from fp-unloading-bay/unloadingbay.py
# Landing pad unloading bay: a powered roller deck under a piece of the pad's
# own deck. Cargo rolls in from the pad at sill height, a turntable in the middle
# sends it to whichever side is wanted, and four steel chests hold what waits.
# Three sides are alike and will meet the pad, a cargo bay or another of these;
# the fourth, north, puts a tongue of four roller lanes out over the ground.

KEY = "landing-pad-unloading-bay"
O_BAY = 64                                              # the middle
SKID_BAY, SILL_BAY, ROLL, SOFFIT, DECK_BAY = 3, 9, 12, 48, 54   # the pad's own levels: skid, sill, rollers, deck beam, deck
LIP = 32                                            # the tongue: one tile out past the front
STORE, WELL, CASE = 44, 42, 48                                # chests reach out to here; the roof is open inside this; the shutter cases' face


# ---- four sides from one drawing (as the landing pad's) ----------------------------
def spot_bay(k, u, v):
    """u along side k to the right as seen from outside, v out from the middle."""
    return ((O_BAY + u, O_BAY + v), (O_BAY + v, O_BAY - u), (O_BAY - u, O_BAY - v), (O_BAY - v, O_BAY + u))[k]


def turned_bay(paint, k):
    def fn(f):
        w, h = (f.w, f.h) if k % 2 == 0 else (f.h, f.w)
        g = paint(type(f)(w, h, pal=f.pal))
        for y in range(f.h):
            for x in range(f.w):
                i, j = ((x, y), (w - 1 - y, x), (w - 1 - x, h - 1 - y), (y, h - 1 - x))[k]
                f.px[y][x] = g.px[j][i]
    return Paint(fn)


def put_bay(p, k, u, y, v, paint=None, *, out=None, inn=None, left=None, right=None, up=None, down=None, only=None, **kw):
    """A box on side k: u, y and v are (from, to) pairs."""
    (a, c), (b, d) = spot_bay(k, u[0], v[0]), spot_bay(k, u[1], v[1])
    n = {"out": NAMES[k], "right": NAMES[(k + 1) % 4], "inn": NAMES[(k + 2) % 4], "left": NAMES[(k + 3) % 4], "up": "up", "down": "down"}
    f = {n[s]: q for s, q in (("out", out), ("inn", inn), ("left", left), ("right", right), ("down", down)) if q}
    if up:
        f["up"] = turned_bay(up, k)
    return p.box((min(a, b), y[0], min(c, d)), (max(a, b), y[1], max(c, d)), paint, only=only and [n[s] for s in only], **f, **kw)


# ---- rollers -------------------------------------------------------------------------
def roller(q):
    return T("steel", (.5, 1.3, -.4, -2)[int(q) % 4])


def deck(f):
    """From above: a sill of rollers all round, the pad's own, a cross of rollers
    to the turntable, and plate under the chests."""
    for j in range(f.h):
        for i in range(f.w):
            x, y = i + .5 - O_BAY, j + .5 - O_BAY
            a, b = abs(x), abs(y)
            v, u = max(a, b), min(a, b)
            q = i if a > b else j                                # rollers lie across the way things run
            r = math.hypot(x, y)
            if v > 62:
                t = T("cream", 1.4)
            elif u > STORE:                                      # corners, under the posts
                t = T("graphite", 1.2 + (.8 if (i + j) % 4 == 0 and i % 2 else 0))
            elif v > STORE:
                t = roller(q) if u % 32 < 31 and 1 <= u else T("graphite", 1.3)
            elif r < 24:
                t = T("ink", 0) if r > 21 else T("graphite", 0)
            elif u < 19:
                t = roller(q)
            elif u < 20:
                t = T("cream", .6)
            else:
                t = T("graphite", .6)
            f.set(i, j, t)


def lanes(f):
    """The tongue: four lanes of rollers. Row 0 is the outer lip."""
    for y in range(f.h):
        for x in range(f.w):
            t = roller(y) if x % 32 not in (0, 31) else T("graphite", 1.3)
            if x < 12 or x >= f.w - 12:
                t = T("graphite", .9 + (.8 if (x + 2 * (y // 2 % 2)) % 4 == 0 and y % 2 == 0 else 0))
            f.set(x, y, t)


def table(f):
    """The turntable: rollers in a cream rim, two safety marks to show it turning."""
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            a, b = x + .5 - c, y + .5 - c
            r = math.hypot(a, b)
            t = roller(y) if r < c - 3 and abs(a) > 1 else T("graphite", 1.4)
            if r >= c - 2:
                t = T("safety", .3) if abs(a) > abs(b) * 3 and a > 0 else T("cream", 1.1)
            f.set(x, y, t)


# ---- the roof, a piece of the pad's deck -----------------------------------------------
def edge_bay(f):
    """The pad's edge beam: cream channel, dark flange, green lights."""
    (cr(.7) + hseam(4) + box(0, 5, 200, 1, "graphite", 1) + bolts(y=2, pitch=9))(f)
    for x in (20, 63, 107):
        light(x, 2, 4, 1, "go", 0)(f)


def big_bay(s, x, y, m, d):
    """Deck letters, twice the usual size, as on the pad."""
    def fn(f):
        X = x
        for c in s:
            for j, row in enumerate(painters._G[c]):
                for i, q in enumerate(row):
                    if q == "#":
                        f.rect(X + 2 * i, y + 2 * j, 2, 2, T(m, d))
            X += 8
    return Paint(fn)


def plating_bay(f):
    """Tread plate in bolted panels, the pad's white line, a casting over each
    post to lift it by, OUT and an arrow at the front, open in the middle."""
    for j in range(f.h):
        for i in range(f.w):
            x, y = i + .5 - O_BAY, j + .5 - O_BAY
            o = max(abs(x), abs(y))
            if o < WELL:
                f.set(i, j, None)
                continue
            gx, gy = int(abs(x)) % 32, int(abs(y)) % 32
            t, d = "char", -.35 + .5 * (h01(int(x // 32), int(y // 32), 4) - .5)
            if j % 2 == 0 and (i + 2 * (j // 2 % 2)) % 4 == 0:
                d += .55
            if gx == 0 or gy == 0:
                d -= 1.1
            elif (gx in (2, 30) and gy % 8 == 4) or (gy in (2, 30) and gx % 8 == 4):
                d += 1.2
            if 56 <= o < 58:
                t, d = "stencil", .4 if noise(x + 200, y + 200, 5, 12) < .75 else -1
            if o >= 59:
                t, d = "cream", .9 - (1.8 if int(o) == 59 else 0) + (.7 if o > 62.8 else 0)
            f.set(i, j, T(t, d))
    for i in (1, 117):
        for j in (1, 117):
            f.rect(i, j, 10, 10, T("graphite", 1.6)), f.rect(i + 3, j + 2, 4, 6, T("ink"))
    word = type(f)(128, 20, pal=f.pal)                          # drawn to be read from the front, then turned round
    big_bay("OUT", 53, 2, "stencil", .5)(word)
    for x in (33, 82):
        for j in range(7):
            word.rect(x + j, 3 + j, 14 - 2 * j, 1, T("stencil", .5))
    for j in range(20):
        for i in range(128):
            if word.px[j][i]:
                f.px[19 - j][127 - i] = word.px[j][i]


def soffit(f):
    for j in range(f.h):
        for i in range(f.w):
            o = max(abs(i + .5 - O_BAY), abs(j + .5 - O_BAY))
            f.set(i, j, None if o < WELL else T("graphite", 1.2 - (.8 if (i % 16 == 0 or j % 16 == 0) else 0)))
    for x, y, w, h in ((36, 8, 20, 2), (72, 8, 20, 2), (36, 118, 20, 2), (72, 118, 20, 2), (8, 36, 2, 20), (8, 72, 2, 20), (118, 36, 2, 20), (118, 72, 2, 20)):
        light(x, y, w, h, "room", 4)(f)


def shutterbox(k):
    """The case a roller shutter winds into, lettered like the pad's stores."""
    name = ("U1", "U2", "OUT", "U3")[k]
    return cr(.2) + castings("graphite", 1, 5) + hseam(8) + bolts(y=1, pitch=8, start=9) + text(name, 11, 2, "ink") + text("6T", -17, 2, "ink") + light(30, 7, 10, 1, "room", 4) + light(-31, 7, 10, 1, "room", 4)

curtain = Paint(lambda f: [f.set(x, y, T("cream", (.5, .1, -.9)[y % 3])) for y in range(f.h) for x in range(f.w)] and None) + hazard(0, -1, 88, 2, 3)


def chest(b, x, z, n):
    """The approved steel chest, a size smaller."""
    s = fill("steel", -.5) + ribs(6, 2, .8, start=2) + castings("char", .5, 4)
    lock = box(None, 1, 7, 6, "steel", -.4) + box(None, 3, 3, 3, "char", -1)
    c = s + lock + text("C%d" % n, 8, 9)
    b.box((x, ROLL, z), (x + 24, ROLL + 17, z + 24), c, up=fill("char", 0))
    b.box((x - 1, ROLL + 17, z - 1), (x + 25, ROLL + 20, z + 25), fill("char", .6) + bolts(y=1, pitch=5), up=fill("char", .5) + frame("char", 1.6, 2) + box(None, None, 14, 14, "char", 1.1) + painters.bars(3, 7, 9, 3, 8, 2, "stencil", -.6))   # a plain lid: ribs would read as rollers


def crate(b, lo, hi, m="canvas", d=.6):
    s = fill(m, d) + hseam(2) + box(None, 3, 3, 2, "ink")
    b.box(lo, hi, s, up=fill(m, d + .6) + frame(m, d - .3, 1) + box(None, 0, 2, 99, m, d - .7))


def bay_bay():
    m = Model(KEY, (4, 4), "none", res=32, contact=0, overhang=True, pose={"work": .55})
    b = m.part("body")

    # ---- feet, skid, sill
    skid = fill("graphite", .7) + Paint(lambda f: [add(f, x, 0, .9) for x in range(f.w)] and None)
    for x in (5, 109):
        for z in (5, 109):
            b.box((x, 0, z), (x + 14, 3, z + 14), fill("char", .3))
        b.box((x, 0, -26), (x + 14, 3, -14), fill("char", .3))
    b.box((4, SKID_BAY, 4), (124, SILL_BAY, 124), None, side=skid + pocket(28, 78, y=1, w=14, h=3, c="cream"))
    b.box((8, SKID_BAY, -27), (120, SILL_BAY, 4), None, side=skid, north=skid + pocket(24, 74, y=1, w=14, h=3, c="cream"), down=gr)
    rim = fill("graphite", 1.4) + box(0, 0, 200, 1, "cream", 1.6)
    b.box((0, SILL_BAY, 0), (128, ROLL, 128), None, side=rim, up=Paint(deck), down=gr)
    b.box((0, SILL_BAY, -LIP), (128, ROLL, 0), None, north=rim, east=rim, west=rim, up=Paint(lanes), down=gr)

    # ---- the tongue: lane rails, a stop along the lip, a gearmotor each side
    for x in (32, 64, 96):
        b.box((x - 1, ROLL, 1 - LIP), (x + 1, ROLL + 2, 4), fill("graphite", 1.6), up=cr(.9))
    b.box((0, ROLL, -LIP), (128, ROLL + 3, 2 - LIP), fill("graphite", 1.5) + hazard(0, 0, 12, 3, 3) + hazard(-1, 0, 12, 3, 3), up=cr(1.3))
    for x in (6, 122):
        hcyl(b, "z", (18, x), 5, -27, -9, lambda a: ("steel", -1.4 if a in (0, 1, 2) else (.2, -1.1)[a % 2]), (fill("graphite", 1.3) + painters.fan("steel", -.6, 5), None))
        b.box((x - 6, ROLL, -10), (x + 6, 25, 0), fill("graphite", 1.4) + bolts(y=2, pitch=4) + bolts(y=-3, pitch=4), up=fill("graphite", 2))
        b.box((x - 3, 23, -22), (x + 3, 26, -15), fill("graphite", 1.8))
    crate(b, (39, ROLL, -26), (57, ROLL + 11, -10), "steel", -.2)
    crate(b, (72, ROLL, -28), (87, ROLL + 9, -12))

    # ---- four chests, the turntable between them
    for n, (x, z) in enumerate(((20, 20), (84, 20), (20, 84), (84, 84))):
        chest(b, x, z, n + 1)
    t = m.part("table", anim=anim("spin", (O_BAY, 0, O_BAY), (0, 1, 0), "work", scale=30))
    t.box((O_BAY - 21, ROLL + 1, O_BAY - 21), (O_BAY + 21, ROLL + 2, O_BAY + 21), None, up=round_cap(Paint(table), 21, 16), solid=False).facet = "lrtb"
    crate(t, (O_BAY - 10, ROLL + 2, O_BAY - 7), (O_BAY + 10, ROLL + 14, O_BAY + 7))

    # ---- posts, roof, shutters
    for k in range(4):
        p = cr(.1) + box(0, 0, 99, 5, "graphite", 1.2) + box(0, -6, 99, 6, "graphite", 1.2) + bolts(y=2, pitch=4) + bolts(y=-4, pitch=4)
        put_bay(b, k, (55, 64), (ROLL, SOFFIT), (55, 64), None, out=p + light(3, 12, 3, 1, "go", 0), right=p, inn=p, left=p)
        put_bay(b, k, (-64, 64), (SOFFIT, DECK_BAY), (63, 64), None, out=Paint(edge_bay))
        put_bay(b, k, (-63, 63), (SOFFIT + 1, DECK_BAY - 1), (WELL, 63), None)
        put_bay(b, k, (-WELL, WELL), (SOFFIT, DECK_BAY + 3), (WELL, WELL + 2), None, inn=cr(.1) + hseam(3), out=cr(.3), up=cr(1.4))
        put_bay(b, k, (-CASE, CASE), (38, SOFFIT), (WELL, CASE), None, out=shutterbox(k), inn=fill("graphite", 1.3) + bolts(y=2, pitch=8), down=gr)
        put_bay(b, k, (-STORE + 1, STORE - 1), (30, 38), (45, 46), None, out=curtain, inn=curtain, solid=False)
        if k != 2:                                  # weather flap over the joint, and the sill's drop edge
            u = (-72, 72) if k == 0 else (-64, 64)
            put_bay(b, k, u, (SOFFIT + 1, SOFFIT + 3), (64, 72), fill("char", -.9), out=cr(.5) + bolts(y=0, pitch=8), up=fill("char", -.5) + bolts(y=1, pitch=8) + box(0, -1, 200, 1, "cream", .9))
            put_bay(b, k, (-62, 62), (ROLL - 2, ROLL - 1), (64, 66), None, up=gr, out=gr, solid=False)
    b.box((118, 30, -3), (127, 42, 0), fill("graphite", 1.8), north=fill("graphite", 1.8) + at(1, 1, 7, 5, painters.readout(2)) + light(2, 8, 2, 1, "go", 0) + box(5, 7, 2, 2, "valve", 0))
    b.box((0, DECK_BAY - 1, 0), (128, DECK_BAY, 128), None, up=Paint(plating_bay), solid=False)
    b.box((0, SOFFIT, 0), (128, SOFFIT + 1, 128), None, down=Paint(soffit), solid=False)
    return m


MODELS = {
    "cargo-landing-pad": pad,
    "asteroid-collector": collector,
    "cargo-pod": cargo_pod,
    "space-platform-hub": hub,
    "cargo-bay": bay,
    "thruster": thruster,
    "landing-pad-unloading-bay": bay_bay,
}
