"""Landing pad unloading bay: a powered roller deck under a piece of the pad's
own deck. Cargo rolls in from the pad at sill height, a turntable in the middle
sends it to whichever side is wanted, and four steel chests hold what waits.
Three sides are alike and will meet the pad, a cargo bay or another of these;
the fourth, north, puts a tongue of four roller lanes out over the ground."""
import math
import painters
from kit import Model, anim
from kit.paint import Paint, at
from painters import (T, add, bolts, box, castings, chequer, fill, frame, h01, hazard, hseam, light, noise, pocket, ribs, text, vseam)
from shapes import cone, hcyl, round_cap

KEY = "landing-pad-unloading-bay"
painters.ERA[KEY] = painters.LATE
O = 64                                              # the middle
SKID, SILL, ROLL, SOFFIT, DECK = 3, 9, 12, 48, 54   # the pad's own levels: skid, sill, rollers, deck beam, deck
LIP = 32                                            # the tongue: one tile out past the front
STORE, WELL, CASE = 44, 42, 48                                # chests reach out to here; the roof is open inside this; the shutter cases' face
NAMES = ("south", "east", "north", "west")

gr = fill("graphite", 1)
cr = lambda d=.0: fill("cream", d)                  # noqa: E731


# ---- four sides from one drawing (as the landing pad's) ----------------------------
def spot(k, u, v):
    """u along side k to the right as seen from outside, v out from the middle."""
    return ((O + u, O + v), (O + v, O - u), (O - u, O - v), (O - v, O + u))[k]


def turned(paint, k):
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


# ---- rollers -------------------------------------------------------------------------
def roller(q):
    return T("steel", (.5, 1.3, -.4, -2)[int(q) % 4])


def deck(f):
    """From above: a sill of rollers all round, the pad's own, a cross of rollers
    to the turntable, and plate under the chests."""
    for j in range(f.h):
        for i in range(f.w):
            x, y = i + .5 - O, j + .5 - O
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
def edge(f):
    """The pad's edge beam: cream channel, dark flange, green lights."""
    (cr(.7) + hseam(4) + box(0, 5, 200, 1, "graphite", 1) + bolts(y=2, pitch=9))(f)
    for x in (20, 63, 107):
        light(x, 2, 4, 1, "go", 0)(f)


def big(s, x, y, m, d):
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


def plating(f):
    """Tread plate in bolted panels, the pad's white line, a casting over each
    post to lift it by, OUT and an arrow at the front, open in the middle."""
    for j in range(f.h):
        for i in range(f.w):
            x, y = i + .5 - O, j + .5 - O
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
    big("OUT", 53, 2, "stencil", .5)(word)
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
            o = max(abs(i + .5 - O), abs(j + .5 - O))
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


def bay():
    m = Model(KEY, (4, 4), "none", res=32, contact=0, overhang=True, pose={"work": .55})
    b = m.part("body")

    # ---- feet, skid, sill
    skid = fill("graphite", .7) + Paint(lambda f: [add(f, x, 0, .9) for x in range(f.w)] and None)
    for x in (5, 109):
        for z in (5, 109):
            b.box((x, 0, z), (x + 14, 3, z + 14), fill("char", .3))
        b.box((x, 0, -26), (x + 14, 3, -14), fill("char", .3))
    b.box((4, SKID, 4), (124, SILL, 124), None, side=skid + pocket(28, 78, y=1, w=14, h=3, c="cream"))
    b.box((8, SKID, -27), (120, SILL, 4), None, side=skid, north=skid + pocket(24, 74, y=1, w=14, h=3, c="cream"), down=gr)
    rim = fill("graphite", 1.4) + box(0, 0, 200, 1, "cream", 1.6)
    b.box((0, SILL, 0), (128, ROLL, 128), None, side=rim, up=Paint(deck), down=gr)
    b.box((0, SILL, -LIP), (128, ROLL, 0), None, north=rim, east=rim, west=rim, up=Paint(lanes), down=gr)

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
    t = m.part("table", anim=anim("spin", (O, 0, O), (0, 1, 0), "work", scale=30))
    t.box((O - 21, ROLL + 1, O - 21), (O + 21, ROLL + 2, O + 21), None, up=round_cap(Paint(table), 21, 16), solid=False).facet = "lrtb"
    crate(t, (O - 10, ROLL + 2, O - 7), (O + 10, ROLL + 14, O + 7))

    # ---- posts, roof, shutters
    for k in range(4):
        p = cr(.1) + box(0, 0, 99, 5, "graphite", 1.2) + box(0, -6, 99, 6, "graphite", 1.2) + bolts(y=2, pitch=4) + bolts(y=-4, pitch=4)
        put(b, k, (55, 64), (ROLL, SOFFIT), (55, 64), None, out=p + light(3, 12, 3, 1, "go", 0), right=p, inn=p, left=p)
        put(b, k, (-64, 64), (SOFFIT, DECK), (63, 64), None, out=Paint(edge))
        put(b, k, (-63, 63), (SOFFIT + 1, DECK - 1), (WELL, 63), None)
        put(b, k, (-WELL, WELL), (SOFFIT, DECK + 3), (WELL, WELL + 2), None, inn=cr(.1) + hseam(3), out=cr(.3), up=cr(1.4))
        put(b, k, (-CASE, CASE), (38, SOFFIT), (WELL, CASE), None, out=shutterbox(k), inn=fill("graphite", 1.3) + bolts(y=2, pitch=8), down=gr)
        put(b, k, (-STORE + 1, STORE - 1), (30, 38), (45, 46), None, out=curtain, inn=curtain, solid=False)
        if k != 2:                                  # weather flap over the joint, and the sill's drop edge
            u = (-72, 72) if k == 0 else (-64, 64)
            put(b, k, u, (SOFFIT + 1, SOFFIT + 3), (64, 72), fill("char", -.9), out=cr(.5) + bolts(y=0, pitch=8), up=fill("char", -.5) + bolts(y=1, pitch=8) + box(0, -1, 200, 1, "cream", .9))
            put(b, k, (-62, 62), (ROLL - 2, ROLL - 1), (64, 66), None, up=gr, out=gr, solid=False)
    b.box((118, 30, -3), (127, 42, 0), fill("graphite", 1.8), north=fill("graphite", 1.8) + at(1, 1, 7, 5, painters.readout(2)) + light(2, 8, 2, 1, "go", 0) + box(5, 7, 2, 2, "valve", 0))
    b.box((0, DECK - 1, 0), (128, DECK, 128), None, up=Paint(plating), solid=False)
    b.box((0, SOFFIT, 0), (128, SOFFIT + 1, 128), None, down=Paint(soffit), solid=False)
    return m


def models():
    return [bay()]
