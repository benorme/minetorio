"""Space: what lands, what it lands on, and what waits in orbit."""
import math
import painters
from kit import anim, Model
from kit.paint import at, Paint
from painters import (
    _G, add, bolts, box, brushed, castings, fill, frame, h01, hazard, hseam, light, louvre, noise, NOTHING, pocket, rail, shade, slots, T, text,
    vseam)
from shapes import bar, boom, cone, FACES, hcyl, lamp, lug, round_cap, sheet, vcyl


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


MODELS = {
    "cargo-landing-pad": pad,
    "asteroid-collector": collector,
    "cargo-pod": cargo_pod,
}
