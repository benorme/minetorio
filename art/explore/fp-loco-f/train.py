"""Three strokes: a freight diesel run long hood first, and its gondola.

In profile the nose, the windscreen and the radiator face are one stroke at 30 degrees, repeated
three times, each taller than the last. From the front the same three volumes open like a fan:
hood sides lean in, cab sides stand upright, crown sides lean out. Every edge that is not square
to the grid is a turned bar, so it stays straight. North is the front."""
import math
from kit import Model, anim
from kit.paint import Paint
import painters
from painters import (T, add, bolts, box, chequer, door, fan, fill, h01, hseam, light, louvre, noise, recess, run, shade, slots, smudge, text, vseam)
from planes import _dot as dot, bar, plate, sub, unit
from shapes import round_cap

painters.PAINT.add("railred")                                    # it weathers like the other paints
LEAN = math.radians(30)
S = math.tan(LEAN)
RAIL, SILL, DECK, H1, H2, H3 = 11, 28, 36, 56, 75, 92            # rail head, frame, deck, and the three treads
A, B, C, TAIL = 3, 92, 126, 208                                  # where each stroke meets the deck; the crown's rear edge
FLARE, BRIM, LIP = 56, 70, 85                                    # the crown: louvres, then red, then upright
NECK = 9
NF = (0, math.sin(LEAN), -math.cos(LEAN))                        # the way a stroke faces
NB = tuple(-k for k in NF)
RED = lambda d=0: fill("railred", d)                             # noqa: E731
DK = lambda d=0: fill("char", d)                                 # noqa: E731
EDGE = RED(.75)


def at(z0, y):
    """z of the stroke that leaves the deck at z0, at height y."""
    return z0 + (y - DECK) * S


def tail(y):
    return TAIL - (H3 - y) * S


# ---- paint -------------------------------------------------------------------------
def worn(seed=0, foot=9, dust=1.0):
    """Quiet weathering for a big plate: broad fading, thin rain streaks, road dirt climbing from the bottom edge."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                t = f.get(x, y)
                if not t or len(t) > 2 or t[0] != "railred":
                    continue
                k = .7 * (noise(x, y * 1.6, 26, seed) - .5)
                c = h01(x, seed, 41)
                if c > .86 and y < 5 + 40 * h01(x, seed, 42):
                    k -= .3
                up = f.h - 1 - y
                if up < foot:
                    k -= .9 * dust * (1 - up / foot)
                    if dust and up < 2.6 * noise(x, 0, 7, seed + 3) and h01(x, y, seed) > .3:
                        f.set(x, y, T("dirt", -.7))
                        continue
                add(f, x, y, k)
    return Paint(fn)


def chips(n, seed=0, edge=2):
    """A few bare chips close to the top edge."""
    def fn(f):
        for i in range(n):
            x, y = int(h01(i, seed, 7) * f.w), int(h01(i, seed, 8) ** 2 * edge)
            for k in range(1 + int(3 * h01(i, seed, 9))):
                if f.get(x + k, y):
                    f.set(x + k, y, T("steel", .6 * h01(i, k, 3)))
    return Paint(fn)


def glass(mull=(), sky=.45, wipe=()):
    """Dark glass: the sky in its upper part, dark below, no diagonal glints."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                f.set(x, y, ("glass", 3 if y < 2 else 2 if y < f.h * sky else 1))
        for x in mull:
            f.rect(x, 0, 2, f.h, T("rubber", .4))
        for x, y0 in wipe:
            for y in range(y0, f.h):
                f.set(x, y, T("steel", -1.6))
    return Paint(fn)


def core(every=3, d=0, posts=0):
    """Radiator louvres: a black gap, a dark blade, its lit lip. Posts divide it."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                f.set(x, y, T("char", d + (-2.3, -.2, 1.5)[y % 3]) if every == 3 else T("char", d + (-1.9, 1.0)[y % 2]))
                if posts and x % posts in (0, 1):
                    f.set(x, y, T("char", d + (.9 if x % posts == 0 else -.6)))
    return Paint(fn)


def tape(xs, y=3, w=7):
    """Reflective strips riveted along the frame, as on any real wagon."""
    return Paint(lambda f: [f.set(x + i, y + j, T("cream", .3 - .9 * (h01(x + i, y + j, 4) > .7))) for x in xs for i in range(w) for j in (0, 1)] and None)


def sides(b, pts, paint, x=32, **kw):
    """A plate on the east side and its mirror on the west, `pts` as seen from the east (front to the right).
    `paint` is a Paint, or a function of X, where X(z, w) is the texel column of a mark w wide that starts at z."""
    zs = [p[2] for p in pts]
    lo, hi = min(zs), max(zs)
    W = max(1, math.ceil(hi - lo - .15))
    mid = (lo + hi) / 2 - W / 2
    e = lambda z, w=1: round(W - (z - mid) - w)                  # noqa: E731
    o = lambda z, w=1: round(z - mid)                            # noqa: E731
    q = [(2 * x - p[0], *p[1:]) for p in pts]
    out = []
    for X, r in ((e, pts), (o, [q[1], q[0], *q[:1:-1]])):
        out.append(plate(b, r, paint if isinstance(paint, Paint) else paint(X), **kw))
        out[-1].clean = True
    return out


def crease(b, p, q, w, d, n, faces="nlr", ends=0., paint=None):
    x = bar(b, p, q, w, d, n, paint or EDGE, faces, ends)
    x.clean = True
    return x


def edge(b, p, q, n, inside, w=3, d=3, faces="nlr", ends=0., paint=None, proud=.6):
    """A bar along one edge of a plane, let into it so that only `proud` of a pixel stands out either way.
    It hides the stepped ends of the plates that meet there. `inside` is any point of the plane."""
    u, v = unit(sub(q, p)), sub(inside, p)
    n = unit(tuple(n[k] - u[k] * dot(n, u) for k in range(3)))
    m = unit(tuple(v[k] - u[k] * dot(v, u) - n[k] * dot(v, n) for k in range(3)))
    o = tuple(m[k] * (w / 2 - proud) - n[k] * (d / 2 - proud) for k in range(3))
    return crease(b, tuple(p[k] + o[k] for k in range(3)), tuple(q[k] + o[k] for k in range(3)), w, d, n, faces, ends, paint)


def both(p):
    return p, (64 - p[0], *p[1:])


# ---- running gear ------------------------------------------------------------------
def disc(f):
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            r = math.hypot(x + .5 - c, y + .5 - c)
            a = int(math.degrees(math.atan2(y + .5 - c, x + .5 - c)) // 60) % 2
            f.set(x, y, T("steel", .9) if r > c - 1.5 else T("char", -1.2) if r > c - 2.6 else T("steel", .3) if r < 1.8 else T("char", .5 if a or r < 3.2 else -.2))


def bogie(m, b, z, name, axles, gap):
    """Cast side frames over inboard wheels: a deep beam, a box at every axle, coil springs between."""
    at_ = [z + round((i - (axles - 1) / 2) * gap) for i in range(axles)]
    for i, q in enumerate(at_):
        a = m.part("%s%d" % (name, i), anim=anim("spin", (32, RAIL + 9, q), (1, 0, 0), "travel", scale=-360))
        w = round_cap(Paint(disc), 9, 16)
        for x in (18, 43):
            a.box((x, RAIL, q - 9), (x + 3, RAIL + 18, q + 9), None, east=w, west=w, solid=False).facet = "lrtb"
    L = (axles - 1) * gap // 2 + 11
    b.box((21, 15, z - L + 2), (43, SILL, z + L - 2), DK(-2), only=("east", "west", "north", "south"))
    coil = DK(-1.6) + Paint(lambda f: [f.set(x, y, T("steel", (-.6, -2.2)[y % 2])) for y in range(1, f.h) for x in range(f.w) if x % 5 < 4] and None)
    for x0, x1, o in ((9, 14, "west"), (50, 55, "east")):
        beam = DK(.3) + shade(0, 0, 2 * L, 1, 1.0) + shade(0, -1, 2 * L, 1, -.9) + bolts(y=3, pitch=7, start=4)
        b.box((x0, 20, z - L), (x1, 26, z + L), beam, only=("up", "down", "north", "south", o))
        for q in at_:
            cap = fill("iron", .7) + shade(0, 0, 8, 1, .9) + box(2, 4, 4, 4, "steel", .2) + box(3, 5, 2, 2, "char", -1)
            b.box((x0 - (o == "west"), 14, q - 4), (x1 + (o == "east"), 25, q + 4), fill("iron", .3), only=("north", "south", "down", o), **{o: cap})
        for p, q in zip(at_, at_[1:]):
            g = (p + q) // 2
            b.box((x0 + 1, 14, g - 5), (x1 - 1, 20, g + 5), DK(-1), only=("down", o), **{o: coil})


def rail_(m):
    return Paint(lambda f: [f.set(x, y, T(m, .9 if y == 0 else .2) if y == 0 or y == 7 or x in (0, f.w - 1) else None) for y in range(f.h) for x in range(f.w)] and None)


def knuckle(b, z, s):
    """Automatic coupler: a shank and a cast head reaching half way to the next one, two air hoses."""
    c = lambda a, e: tuple(sorted((z + s * a, z + s * e)))       # noqa: E731
    a, e = c(-10, 0)
    b.box((25, 18, a), (39, SILL, e), DK(0), side=DK(.1) + bolts(y=2, pitch=5), only=("east", "west", "north", "south", "down"))
    a, e = c(0, 8)
    b.box((29, 20, a), (35, 26, e), fill("iron", 0))
    a, e = c(6, 13)
    h = fill("iron", .5) + bolts(y=1, pitch=5) + box(4, 3, 3, 5, "ink")
    b.box((27, 18, a), (37, 28, e), h, up=fill("iron", .8) + shade(3, 2, 4, 3, -1.5))


def stirrup(b, z, w=10):
    """Steps hung under the frame, yellow on their edges."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                on = x in (0, f.w - 1) or y % 6 == 5
                f.set(x, y, T("safety" if y % 6 == 5 and 0 < x < f.w - 1 else "char", .1 if y % 6 == 5 else .8) if on else None)
    for x, o in ((3, "west"), (60, "east")):
        b.box((x, 16, z), (x + 1, SILL, z + w), Paint(fn), only=("east", "west"), solid=False).facet = "lrtb"
        lo = x if x < 30 else x - 4
        for y in (16, 22):
            b.box((lo, y, z + 1), (lo + 5, y + 1, z + w - 1), None, up=DK(.6), solid=False)


# ---- the locomotive ----------------------------------------------------------------
def loco():
    m = Model("locomotive", (2, 6), "none", res=32, contact=0, overhang=True, pose={"work": .3})
    b = m.part("body")
    Z0, Z1 = -3, 198
    frame(b, Z0, Z1, "96T", 166, (6, 32, 58, 84, 132, 152, 186))
    bogie(m, b, 39, "axle_a", 3, 20), bogie(m, b, 151, "axle_b", 3, 20)
    knuckle(b, Z0, -1), knuckle(b, Z1, 1)
    tank(b), plough(b, Z0)
    hood(b), cab(b), crown(m, b)
    stirrup(b, 5), stirrup(b, 113, 11), stirrup(b, 185)
    return m


def frame(b, z0, z1, load, mark, strips):
    """The sill: one deep channel from coupler to coupler, the line the whole train hangs on.
    `mark` is where the load stencil goes and `strips` the reflectors, as z."""
    L = z1 - z0

    def web(X):
        return DK(.15) + shade(0, 0, L, 1, 1.2) + shade(0, 1, L, 1, -.8) + shade(0, -1, L, 1, .5) + vseam(X(z0 + L // 3, 2), X(z0 + 2 * L // 3, 2)) \
            + tape([X(z, 6) for z in strips], 3, 6) + text(load, X(mark, 4 * len(load) - 1), 2)
    e = DK(.15) + shade(0, 0, 60, 1, 1.2) + bolts(y=3, pitch=6)
    b.box((4, SILL, z0), (60, DECK, z1), DK(-1), east=web(lambda z, w: z1 - z - w), west=web(lambda z, w: z - z0), north=e, south=e, up=DK(.2) + chequer())


def tank(b):
    t0, t1, y0 = 72, 112, 13
    q = [(58, y0, t1 - 6), (58, y0, t0 + 6), (58, SILL, t0 - 3), (58, SILL, t1 + 3)]
    sides(b, q, lambda X: DK(.5) + shade(0, 0, 60, 2, -1) + hseam(7) + bolts(y=9, pitch=6) + shade(0, -2, 60, 2, -.8) + text("DIESEL", X(80, 23), 3) + box(X(106, 4), 2, 4, 4, "valve", 1) + run(X(107, 1), 6, 8, "oil") + run(X(86, 1), 8, 6, "rust"))
    for z, z2, n in ((t0 + 6, t0 - 3, 1), (t1 - 6, t1 + 3, -1)):
        q = [(58, y0, z), (6, y0, z), (6, SILL, z2), (58, SILL, z2)]
        q = q if n > 0 else [q[1], q[0], q[3], q[2]]
        plate(b, q, DK(.1) + shade(0, 0, 60, 3, -1))
        for i, j in ((0, 3), (1, 2)):
            edge(b, q[i], q[j], (0, -.4, -n), (32, 20, (z + z2) / 2), 3, 3, "nlr", 0, DK(.75))


def plough(b, z0):
    """The first stroke carried down to the rail: a pilot plate with its cutting edge rubbed bright."""
    k = lambda x, y: (x, y, at(z0, y) - at(0, SILL))             # noqa: E731
    y0, x0 = RAIL + 2, 6
    face = DK(.35) + shade(0, 0, 60, 1, .8) + bolts(y=2, pitch=6, start=4) + box(-31, 0, 10, 9, "ink", 0) + shade(0, -4, 60, 1, -1.2) + box(0, -3, 60, 3, "steel", -.9) + shade(0, -1, 60, 1, 1.1) \
        + smudge(9, 13, 12, 5, -1.1) + smudge(43, 13, 12, 5, -1.1) + run(16, 4, 7) + run(38, 4, 5)
    plate(b, [k(64 - x0, y0), k(x0, y0), k(x0, SILL), k(64 - x0, SILL)], face, back=DK(-1.5))
    for x in (x0, 64 - x0):
        edge(b, k(x, y0), k(x, SILL), NF, k(32, 20), 3, 3, "nlrb", 0, DK(.6))
    sides(b, [(64 - x0, y0, 6), (64 - x0, y0, k(0, y0)[2]), (64 - x0, SILL, z0), (64 - x0, SILL, 6)], DK(-.1) + shade(0, 0, 30, 1, -.8) + bolts(x=2, pitch=5))
    for x0, x1 in ((8, 14), (50, 56)):                           # ditch lamps, low and wide
        b.box((x0, 30, z0 - 2), (x1, 35, z0), DK(.3), north=DK(-1.6) + light(1, 1, 4, 3, "sodium", 0) + light(2, 1, 2, 2, "sodium", 1))
    b.box((6, 16, 192), (58, SILL, 196), DK(-.4), only=("south", "east", "west"), south=DK(-.2) + bolts(y=2, pitch=6) + shade(0, -1, 60, 1, .8))


def hood(b):
    """The power unit: four big doors a side and nothing else, the calm surface of the design."""
    x0, x1 = 4, 11
    rear = at(B, H1)
    ds = [28, 46, 64]

    def side(X):
        p = RED(.15)
        for z in ds + [82]:                                      # shut lines of the doors
            p += vseam(X(z), y0=3, y1=19)
        for z in ds:
            p += box(X(z + 8, 3), 11, 3, 1, "steel", .2) + shade(X(z + 8, 3), 12, 3, 1, -1.2)
        return p + hseam(3, 18) + worn(3) + run(X(47), 12, 6) + run(X(29), 12, 5)
    sides(b, [(64 - x0, DECK, at(B, DECK)), (64 - x0, DECK, A), (64 - x1, H1, at(A, H1)), (64 - x1, H1, rear)], side)
    a, r = round(at(A, H1)), round(rear)
    top = RED(-.2) + worn(8, 0) + box(14, 4, 14, 200, "char", .2) + chequer(14, 4, 14) + shade(13, 4, 1, 200, -1.3) + shade(28, 4, 1, 200, .6) \
        + Paint(lambda f: [f.rect(x, z, 4, 4, T("ink")) or f.rect(x + 1, z + 1, 2, 1, T("steel", .4)) for x in (4, f.w - 8) for z in (12, 60)] and None) + hseam(30, 50, 70)
    q = b.box((x1, H1 - 1, a), (64 - x1, H1, r), None, up=top)
    q.clean, q.facet = True, "lrtb"
    b.box((x0 + 5, DECK, 20), (64 - x0 - 5, H1 - 2, r), None)    # unseen, so that neighbours are shaded by it
    n = [(64 - x0, DECK, A), (x0, DECK, A), (x1, H1, at(A, H1)), (64 - x1, H1, at(A, H1))]
    c = 28                                                       # twin headlamps set deep in one housing
    nose = RED(.1) + worn(5) + recess(c - 8, 5, 16, 7, "char", -1.2) + light(c - 6, 7, 4, 4, "sodium", 0) + light(c + 2, 7, 4, 4, "sodium", 0) + light(c - 5, 8, 2, 2, "sodium", 2) + light(c + 3, 8, 2, 2, "sodium", 2) \
        + hseam(15, x0=3, x1=53) + text("06", c - 4, 17)
    plate(b, n, nose).clean = True
    mid = (32, 46, at(A, 46))
    for s in (0, 1):
        edge(b, both(n[1])[s], both(n[2])[s], NF, mid)
        g = x0 + (49 - DECK) * (x1 - x0) / (H1 - DECK) - 2       # one long grab rail under the crease
        g = math.floor(64 - g if s else g)
        b.box((g, 49, 16), (g + 1, 50, round(rear) - 6), fill("galv", 1.1), solid=False)
        for z in range(18, round(rear) - 6, 18):
            b.box((g - s, 48, z), (g + 2 - s, 49, z + 1), fill("galv", 0), solid=False, only=("down", "north", "south"))
    edge(b, n[3], n[2], NF, mid)


def cab(b):
    """The crew: upright sides, a door that stands plumb between two strokes, glass all the way round."""
    x, r = 4, round(at(C, H2))
    W0, W1 = 54, 70                                              # the band of glass
    dz = 112                                                     # the door

    def side(X):
        d = X(dz, 12)
        return RED(.1) + worn(6) + shade(d, 9, 12, 1, -1.8) + shade(d, 9, 1, 30, -1.7) + shade(d + 11, 9, 1, 30, -1.5) + shade(d, 38, 12, 1, -1.4) + box(X(dz + 2 if X(1) > X(0) else dz + 2, 2), 25, 2, 3, "char", -1.5) \
            + text("06", X(102, 7), 27)
    sides(b, [(64 - x, DECK, C), (64 - x, DECK, B), (64 - x, H2, at(B, H2)), (64 - x, H2, at(C, H2))], side)

    def band(X):
        d = X(dz, 12)
        return glass() + box(d - 1, 0, 2, 20, "railred", .1) + box(d + 11, 0, 2, 20, "railred", .1) + box(d + 1, 0, 10, 1, "rubber", 0)
    sides(b, [(64 - x, W0, at(C, W0)), (64 - x, W0, at(B, W0)), (64 - x, W1, at(B, W1)), (64 - x, W1, at(C, W1))], band, out=.5)
    a = round(at(B, H2))
    roof = RED(-.15) + worn(4, 0) + recess(17, 9, 22, 14, None, -.5) + bolts(y=3, pitch=6) + bolts(y=-4, pitch=6)
    q = b.box((x, H2 - 1, a), (64 - x, H2, r), None, up=roof)
    q.clean, q.facet = True, "lrtb"
    b.box((x + 3, DECK, 112), (61 - x, H2 - 2, 128), None)
    n = [(64 - x, DECK, B), (x, DECK, B), (x, H2, at(B, H2)), (64 - x, H2, at(B, H2))]
    plate(b, n, RED(0) + worn(7)).clean = True
    y0, y1 = H1 + 1, H2 - 2
    plate(b, [(60 - x, y0, at(B, y0)), (x + 4, y0, at(B, y0)), (x + 4, y1, at(B, y1)), (60 - x, y1, at(B, y1))], glass((23,), wipe=((12, 6), (35, 6))), out=.5)
    k = [(64 - x, DECK, C), (x, DECK, C), (x, H2, at(C, H2)), (64 - x, H2, at(C, H2))]
    plate(b, [k[1], k[0], k[3], k[2]], RED(-.6))                 # its back wall, over the engine room
    for s in (0, 1):
        for q, faces in ((n, "nlr"), (k, "nlrb")):
            edge(b, both(q[1])[s], both(q[2])[s], NF, (32, 50, at(B if q is n else C, 50)), 4, 4, faces)
        g = 60 if s else 3
        for z, y in ((dz - 2, 38), (dz + 13, 40)):               # grab bars either side of the door
            b.box((g, y, z), (g + 1, y + 14, z + 1), fill("galv", .9), solid=False, only=("north", "south", "east" if s else "west"))
    edge(b, n[3], n[2], NF, (32, 50, at(B, 50)), 3, 4)
    for x0 in (13, 47):                                          # horns
        b.box((x0, H2, a + 3), (x0 + 4, H2 + 4, a + 7), fill("steel", -.4), north=fill("steel", -.4) + box(1, 1, 2, 2, "ink")), b.box((x0 + 1, H2 + 1, a + 7), (x0 + 3, H2 + 3, a + 15), fill("steel", -.8))


def crown(m, b):
    """The cooling: louvres leaning out over the engine room, a deep red brim, two fans blowing up."""
    X0, zt = NECK, TAIL
    fz = lambda y: at(C, y)                                      # noqa: E731
    X = lambda y: 64 - X0 + X0 * (min(y, LIP) - FLARE) / (LIP - FLARE)     # noqa: E731
    # engine room: louvred doors in the shade of the brim
    r = tail(FLARE)
    sides(b, [(64 - X0, DECK, r), (64 - X0, DECK, C), (64 - X0, FLARE, fz(FLARE)), (64 - X0, FLARE, r)],
          lambda K: DK(.1) + door(K(150, 17), 2, 17, 17) + door(K(168, 17), 2, 17, 17) + louvre(K(153, 11), 5, 11, 9) + louvre(K(171, 11), 5, 11, 9) + run(K(166), 3, 14, "oil"))
    rear = DK(.1) + door(13, 1, 20, 19) + box(3, 4, 5, 5, "ink") + box(-4, 4, 5, 5, "ink") + light(4, 5, 3, 3, "red", 0) + light(-5, 5, 3, 3, "red", 0)
    q = b.box((X0, DECK, round(r) - 2), (64 - X0, FLARE, round(r)), None, south=rear, solid=False)
    b.box((X0 + 3, DECK, 146), (61 - X0, FLARE + 8, round(r) - 2), None)
    b.box((X0 - 2, FLARE + 8, 158), (66 - X0, H3 - 3, round(r) - 1), None)
    for x, o in ((5, "west"), (58, "east")):                     # end rails, where the shunter stands
        b.box((x, DECK, 188), (x + 1, DECK + 15, 197), rail_("galv"), only=("east", "west"), solid=False).facet = "lrtb"
    # flared sides: louvres below, red above, an upright lip
    sides(b, [(X(FLARE), FLARE, tail(FLARE)), (X(FLARE), FLARE, fz(FLARE)), (X(BRIM), BRIM, fz(BRIM)), (X(BRIM), BRIM, tail(BRIM))], core(posts=16))
    sides(b, [(X(BRIM), BRIM, tail(BRIM)), (X(BRIM), BRIM, fz(BRIM)), (X(LIP), LIP, fz(LIP)), (X(LIP), LIP, tail(LIP))],
          lambda K: RED(.35) + shade(0, -1, 70, 1, .8) + worn(9, 0) + bolts(y=-3, pitch=6))
    sides(b, [(64, LIP, tail(LIP)), (64, LIP, fz(LIP)), (64, H3, fz(H3)), (64, H3, tail(H3))], RED(.4) + shade(0, 0, 70, 1, .6) + chips(9, 4) + worn(2, 0))
    for z, f, n in ((fz, 1, NF), (tail, -1, NB)):
        q = [(X(FLARE), FLARE, z(FLARE)), (64 - X(FLARE), FLARE, z(FLARE)), (0, LIP, z(LIP)), (0, H3, z(H3)), (64, H3, z(H3)), (64, LIP, z(LIP))]
        grille = core(3, .1, 15) if f > 0 else RED(-.1) + worn(11, 0) + recess(10, 9, 20, 25, "char", -.4) + recess(34, 9, 20, 25, "char", -.4) + louvre(12, 12, 16, 21) + louvre(36, 12, 16, 21)
        plate(b, q if f > 0 else [q[1], q[0], q[5], q[4], q[3], q[2]], grille).clean = True
        mid = (32, 74, z(74))
        for s in (0, 1):
            p1, p2, p3 = (both(p)[s] for p in ((X(FLARE), FLARE, z(FLARE)), (64, LIP, z(LIP)), (64, H3, z(H3))))
            edge(b, p1, p2, n, mid, 4, 4, "nlrb", .8), edge(b, p2, p3 if f > 0 else (p3[0], H3 - 1.8, z(H3 - 1.8)), n, mid, 4, 4)
        if f > 0:
            edge(b, (64, H3, z(H3)), (0, H3, z(H3)), n, mid, 3, 4)
        else:                                                    # the rear lip is square, like a gutter
            q = b.box((0, H3 - 3, TAIL - 2), (64, H3, TAIL), EDGE, only=("south", "down", "east", "west"), solid=False)
            q.clean, q.facet = True, "lrtb"
    # fan deck
    zf = round(fz(H3))
    L = zt - zf

    def deck(f):
        RED(0)(f)
        f.rect(3, 3, f.w - 6, f.h - 6, T("char", -.2))
        for y in range(3, f.h - 3):
            for x in range(3, f.w - 3):
                if x == 3 or y == 3:
                    add(f, x, y, -1.4)
                for cx in (18, 46):
                    q = math.hypot(x + .5 - cx, y + .5 - (L - 18))
                    if q < 14.2:
                        f.set(x, y, T("ink") if q < 12.3 else T("char", 1.3))
        for x0 in (12, 36):                                      # two flat exhaust ports, soot blown back from them
            f.rect(x0, 6, 16, 5, T("rust", -.6)), f.rect(x0 + 1, 7, 14, 3, T("ink"))
    q = b.box((0, H3 - 1, zf), (64, H3, zt), None, up=Paint(deck) + smudge(20, 9, 14, 7, -1) + smudge(44, 9, 14, 7, -1) + chips(6, 3, 1))
    q.facet = "lrtb"
    for i, x in enumerate((18, 46)):
        f = m.part("fan%d" % i, anim=anim("spin", (x, 0, zt - 18), (0, 1, 0), "work", scale=400))
        f.box((x - 12, H3, zt - 30), (x + 12, H3 + 1, zt - 6), None, up=round_cap(fan("steel", -.7, 6), 12, 16), solid=False).facet = "lrtb"


# ---- the wagon ---------------------------------------------------------------------
def wagon():
    m = Model("cargo-wagon", (2, 5), "none", res=32, contact=0, overhang=True)
    b = m.part("body")
    frame(b, -6, 166, "60T", 89, (0, 29, 61, 124, 154))
    knuckle(b, -6, -1), knuckle(b, 166, 1)
    bogie(m, b, 28, "axle_a", 2, 22), bogie(m, b, 132, "axle_b", 2, 22)
    b.box((14, 17, 62), (50, SILL, 98), DK(-.2), only=("east", "west", "north", "south", "down"), east=DK(.2) + door(3, 1, 14, 9) + box(24, 3, 7, 5, "steel", -1), west=DK(.2) + door(3, 1, 14, 9) + box(24, 3, 7, 5, "steel", -1))
    Y, X0, x1, Z0, Z1 = H1 - 1, 8, 2, 11, 149
    e = (Y - DECK) * S

    def rust(seed):
        """Scoured plate: dark rust, rubbed a little brighter in streaks the way the load slides."""
        def fn(f):
            for y in range(f.h):
                for x in range(f.w):
                    f.set(x, y, T("rust", -.9 + 1.0 * (noise(x * 2.2, y * .5, 9, seed) - .5) + .5 * (h01(x // 2, y // 3, seed) - .5) - (.8 if y > f.h - 5 else 0)))
        return Paint(fn)
    posts = [Z0 + 3 + k * 32 + (k > 3) * 3 for k in range(5)]

    def side(X):
        p = RED(-.05) + worn(12, 7) + hseam(4)
        for k, z in enumerate(posts[:-1]):
            p += run(X(z + 9 + 5 * k), 5, 8)
        return p + text("22T", X(posts[1] + 12, 11), 8) + text("W14", X(posts[2] + 12, 11), 8)
    sides(b, [(64 - X0, DECK, Z1), (64 - X0, DECK, Z0), (64 - x1, Y, Z0 - e), (64 - x1, Y, Z1 + e)], side, back=rust(3) + vseam(32, 64, 96, 128))
    for f in (1, -1):
        z0, z1 = (Z0, Z0 - e) if f > 0 else (Z1, Z1 + e)
        q = [(64 - X0, DECK, z0), (X0, DECK, z0), (x1, Y, z1), (64 - x1, Y, z1)]
        n = (0, -math.sin(LEAN), -f * math.cos(LEAN))
        plate(b, q if f > 0 else [q[1], q[0], q[3], q[2]], RED(-.05) + worn(14, 7) + hseam(4) + text("W14", 24, 9), back=rust(5)).clean = True
        for x in (0, 1):
            edge(b, both(q[1])[x], both(q[2])[x], n, (32, 46, (z0 + z1) / 2), 4, 4)
        for x in (20, 44):
            crease(b, (x, DECK, z0), (x, Y, z1), 4, 4, n, "nlr", 0, RED(.35))
    b.box((X0, DECK, Z0), (64 - X0, DECK + 1, Z1), None, up=rust(7) + hseam(34, 69, 104))
    a, z = round(Z0 - e) - 1, round(Z1 + e) + 1
    for i, (l, h) in enumerate((((0, a), (5, z)), ((59, a), (64, z)), ((5, a), (59, a + 5)), ((5, z - 5), (59, z)))):
        L = max(h[0] - l[0], h[1] - l[1])
        b.box((l[0], Y - 2, l[1]), (h[0], Y + 2, h[1]), RED(.45) + shade(0, 0, L, 1, .4) + shade(0, -1, L, 1, -.5), up=RED(.1) + bolts(x=2, pitch=8) + chips(4, i, 5)).clean = True
    for q in posts:                                              # upright posts lapped over the sill, a web behind each
        for s, o in ((0, "west"), (1, "east")):
            X = lambda v, s=s: 64 - v if s else v                # noqa: E731
            b.box((min(X(1), X(3)), SILL, q), (max(X(1), X(3)), Y - 1, q + 4), RED(.25), only=("north", "south", "down", o), **{o: RED(.45) + shade(0, 0, 1, 40, .4) + bolts(x=1, pitch=5) + shade(0, -7, 4, 7, -.6)}).clean = True
            w = [(X(3), DECK, q), (X(X0), DECK, q), (X(3), Y - 2, q)]
            w = w if s == 0 else [w[1], w[0], w[2]]
            plate(b, [(p[0], p[1], q) for p in (w[1], w[0], w[2])], RED(0)), plate(b, [(p[0], p[1], q + 4) for p in w], RED(0))
    stirrup(b, -4, 9), stirrup(b, 155, 9)
    return m


def models():
    return [loco(), wagon()]
