"""Fluid pipe: a lagged process line in sheet-metal cladding, on low trestles.

Sixteen-sided, 20 px across, centre line where Field Plant's pipe has it (y 12).
Everything is drawn once running north and turned by quarters; `q` is how many."""
import math
from kit import Model
from kit.paint import Paint
from painters import T, bolts, fill, h01, wheel
from shapes import _cross, round_cap, sheet

R, Y, N = 10, 12, 16                                   # radius of the cladding, centre line, sides
STEP = math.tau / N
TAN = math.tan(math.pi / N)
SEEN = range(-6, 7)                                    # facets from straight up; the three underneath are never seen


def turn(v, q, o=16):
    x, y, z = v
    for _ in range(q % 4):
        x, z = 2 * o - z, x
    return x, y, z


def plate(p, q, C, t, n, w, h, tone, clean=True):
    """One flat strip of a round body: centre of its outer face C, running w
    along t. `tone(a, v)`: a from the start along t, v down from the upper edge."""
    C, t, n = turn(C, q), turn(t, q, 0), turn(n, q, 0)
    u, back = _cross(n, t), False
    if u[1] < -1e-6:
        t, u, back = tuple(-k for k in t), tuple(-k for k in u), True

    def fn(f):
        for j in range(f.h):
            for i in range(f.w):
                f.set(i, j, T(*tone(w - 1 - i if back else i, j)))
    sheet(p, [C[k] - n[k] * .5 for k in range(3)], t, u, w, h, Paint(fn)).clean = clean     # its wear is drawn, not sprayed: mottle reads as camouflage


def tube(p, q, a0, a1, r, tone, ks=SEEN, n=N, start=None, cross=False):
    """Pipe along z from a0 to a1 (or along x). `start(k)` shortens a facet's near end."""
    h = math.ceil(2 * r * math.tan(math.pi / n) - .15)
    for k in ks:
        s, c = math.sin(math.tau * k / n), math.cos(math.tau * k / n)
        z0 = a0 if start is None else max(a0, start(k))
        plate(p, q, (16 + r * s, Y + r * c, (z0 + a1) / 2), (0, 0, 1), (s, c, 0), a1 - z0, h,
              lambda a, v, k=k, z0=z0: tone(a + z0, k, v))


def turned(p, q, lo, hi, paint, **kw):
    a, b = turn(lo, q), turn(hi, q)
    names = ["north", "east", "south", "west"]
    kw = {names[(names.index(k) + q) % 4] if k in names else k: v for k, v in kw.items()}
    if kw.get("only"):
        kw["only"] = [names[(names.index(k) + q) % 4] if k in names else k for k in kw["only"]]
    return p.box([min(i, j) for i, j in zip(a, b)], [max(i, j) for i, j in zip(a, b)], paint, **kw)


# ---- surfaces ----------------------------------------------------------------------
def clad(seed, stain=(), dents=(), mark=()):
    """Bright sheet in half-metre lengths, each lapped over the next, one long
    seam low on each side. A stain is (a, side); a dent (a, k)."""
    def tone(a, k, v):
        c = int(a // 8)
        d = .75 + .8 * (h01(c, seed, 61) - .5) + .5 * (h01(int(a) // 3, k * 2 + v // 2, seed) > .9) - .5 * max(0, abs(k) - 4)
        e = a % 8
        d += -1.7 if e == 0 else .75 if e == 1 else 0
        if abs(k) == 4 and v == 0 and e > 1:
            d += -.8 if e % 2 else .3
        for x, s in stain:                             # weather runs down from a strap, widest at the top
            if k * s > 0 and abs(a - x) < 3.2 - .35 * abs(k) and h01(int(a), k * 4 + v, 62) > .3:
                return ("rust", .5 - .2 * abs(k)) if abs(k) in (2, 3, 4) and abs(a - x) < 1 and h01(k, v, 64) > .35 else ("alu", d - .8)
        for x, m in dents:                             # a knock: dark under its upper lip, lit below
            if abs(a - x) < 2.6 and k in (m, m + 1):
                d += (-.7 if k == m else .5) * (1 if abs(a - x) < 1.6 else .5)
        if (int(a), 4 * k - 2 + v) in mark:
            return "ink", .8
        return "alu", d
    return tone


# a flow arrow with a head at each end (the line runs either way), 20 long, on the shoulder
ARROW = {(16 + s * i, 9 + j) for s in (1, -1) for i in range(11) for j in range(-3, 4) if abs(j) <= (0, 0, 0, 0, 3, 2, 2, 1, 1, 0, 0)[i]}


def strap(p, q, z, w=2, r=10.5, ks=SEEN, m="steel", d=-.9):
    """A raised band round the lagging, with a toggle on each shoulder. Its edges
    are left out: at one pixel they cost two quads and only show saw teeth."""
    for k in ks:                                       # facets square to the grid must stand a whole pixel proud
        tube(p, q, z, z + w, max(r, 11) if k % 4 == 0 else r, lambda a, k, v: (m, d + (1.3 if k in (-2, 2) else .2 if v == 0 else 0)), (k,))


def disc(p, q, z, r, m, d, face, extra=None):
    """A flat round end with a true edge: eight crossed bars, and any drawing a pixel proud."""
    w = round(r * TAN + .05)
    w = max(w, math.ceil(r * TAN - .15))
    lo = z - 1 if face == "south" else z
    for i in range(8):
        c = turn((16, Y, 16), q)
        ax = (0, 0, 1) if q % 2 == 0 else (1, 0, 0)
        with p.rotated(ax, 22.5 * i, c):
            turned(p, q, (16 - r, Y - w, lo), (16 + r, Y + w, lo + 1), None, solid=False, **{face: fill(m, d)}).raw = True
    if extra:
        lo += 1 if face == "south" else -1
        b = turned(p, q, (16 - r, Y - r, lo), (16 + r, Y + r, lo + 1), None, solid=False, **{face: round_cap(fill(m, d) + extra, r - 1, N)})
        b.facet, b.clean = "lrtb", True


WEB = Paint(lambda f: [f.set(i, j, T("char", (.9, -1.0, -.9, .2)[min(j, 3)])) for j in range(f.h) for i in range(f.w)] and None)


def trestle(p, q, z=16):
    """A channel across two feet, and the pipe shoe that holds the line on it."""
    turned(p, q, (4, 1, z - 3), (28, 5, z + 3), WEB, up=fill("char", .9), only=("north", "south", "east", "west", "up"))
    for x in (6, 24):
        turned(p, q, (x, 5, z - 2), (x + 2, 9, z + 2), fill("steel", -.7), up=fill("steel", .2), only=("north", "south", "up", "west" if x == 6 else "east"))
    for x in (3, 25):
        turned(p, q, (x, 0, z - 4), (x + 4, 1, z + 4), fill("char", -.2), up=fill("char", .4), only=("north", "south", "up", "west" if x == 3 else "east"))


def core(p, q, z0, z1):
    turned(p, q, (9, 5, z0), (23, 19, z1), None)


# ---- the sixteen shapes ------------------------------------------------------------
def straight(p, q):
    tube(p, q, 0, 32, R, clad(3 + q, *(([(9, 1)], [(20, -4)]) if q else ([(24, -1)], [(13, 2)]))))
    core(p, q, 0, 32)
    strap(p, q, 7), strap(p, q, 23)
    trestle(p, q)


def branch(p, q, seed, arrow=False):
    """From a run out to the north edge, mitred into it, with a flashing collar."""
    tone = clad(seed)
    end = lambda k: 32 - (16 + max(1, math.floor(R * abs(math.sin(k * STEP)) - 1.8)))     # noqa: E731
    h = math.ceil(2 * R * TAN - .15)
    for k in SEEN:
        s, c = math.sin(k * STEP), math.cos(k * STEP)
        L = end(k)
        plate(p, q, (16 + R * s, Y + R * c, L / 2), (0, 0, 1), (s, c, 0), L, h, lambda a, v, k=k: tone(a, k, v))
    core(p, q, 0, 16)
    strap(p, q, 1, 3, 10.8, range(-5, 6), "steel", -.4)


def tee(p, q):
    """Open to the west, north and east at q 0."""
    tube(p, q + 1, 0, 32, R, clad(11 + q, mark=ARROW)), core(p, q + 1, 0, 32)
    branch(p, q, 12 + q)
    trestle(p, q + 1)


def cross(p):
    tube(p, 1, 0, 32, R, clad(21)), core(p, 1, 0, 32)
    branch(p, 0, 22), branch(p, 2, 23)
    turned(p, 0, (13, 21, 13), (19, 25, 19), fill("steel", -.6), up=fill("steel", .2) + bolts(y=1, pitch=3, start=1))      # an isolating valve where four lines meet
    turned(p, 0, (15, 25, 15), (17, 30, 17), fill("steel", .4), only=("north", "south", "east", "west"))
    turned(p, 0, (10, 28, 10), (22, 29, 22), None, up=wheel("valve", 2, 2, 4, 1), down=wheel("valve", 2, 2, 4, 0), solid=False).facet = "lrtb"
    trestle(p, 1)


GORES = (11.25, 22.5, 22.5, 22.5, 11.25)


def corner(p, q):
    """North to east, centred on the tile's corner: five gores, as cladding is cut."""
    at = 0
    for i, g in enumerate(GORES):
        a = math.radians(at + g / 2)
        half = math.tan(math.radians(11.25))
        t = (math.sin(a), 0, math.cos(a))
        if i in (0, 4):
            t = (0, 0, 1) if i == 0 else (1, 0, 0)
        o = (-t[2], 0, t[0])                           # out from the bend's centre
        r = R + (.35 if i % 2 else 0)
        for k in SEEN:
            s, c = math.sin(k * STEP), math.cos(k * STEP)
            n = (o[0] * s, c, o[2] * s)
            reach = 16 + r * s
            L = max(1, math.ceil((reach + 2 * c * (s > 0)) * half * (1 if i in (0, 4) else 2) + (.6 if s >= 0 else 0)))
            m = (32 + o[0] * reach, Y + r * c, o[2] * reach)
            if i == 0:
                m = (m[0], m[1], L / 2)
            elif i == 4:
                m = (32 - L / 2, m[1], m[2])

            def tone(x, v, k=k, L=L, i=i):
                d = .75 + .6 * (h01(i, q, 63) - .5) - .5 * max(0, abs(k) - 4)
                if i and x == 0:
                    d -= 1.7
                elif L > 4 and x == L - 1 and i < 4:
                    d += .6
                return "alu", d
            plate(p, q, m, t, n, L, 4 + i % 2, tone)
        at += g
    foot45(p, q)
    steel = fill("steel", -.5)                         # a drain cock at the outside of the bend
    turned(p, q, (12, 7, 16), (16, 10, 20), steel, up=fill("steel", .3), only=("up", "south", "west"))
    turned(p, q, (12, 2, 17), (15, 7, 20), fill("steel", -1.2), only=("south", "west"))
    turned(p, q, (8, 8, 17), (12, 9, 19), fill("valve", 1), only=("up", "south", "west"))


def foot45(p, q):
    c = turn((21, 0, 11), q)
    with p.rotated("y", 45 if q % 2 == 0 else -45, c):
        x, _, z = c
        p.box((x - 12, 1, z - 3), (x + 12, 5, z + 3), WEB, up=fill("char", .9), only=("north", "south", "east", "west", "up"))
        for s in (-1, 1):
            lo = x - 10 if s < 0 else x + 8
            p.box((lo, 5, z - 2), (lo + 2, 9, z + 2), fill("steel", -.7), up=fill("steel", .2), only=("north", "south", "up", "west" if s < 0 else "east"))


def studs(f):
    for i in range(8):
        a = math.tau * (i + .5) / 8
        x, y = int(f.w / 2 + 7 * math.sin(a)), int(f.h / 2 + 7 * math.cos(a))
        f.set(x, y, T("steel", 1.4)), f.set(x, min(f.h - 1, y + 1), T("steel", -2))


def flange(p, q, z, w):
    tube(p, q, z, z + w, R, lambda a, k, v: ("steel", -1.9 if w > 2 and a == z + 1 else -.2), range(-5, 6))
    disc(p, q, z + w, R, "steel", -.6, "south", Paint(studs))


def cap_end(p, q, z):
    """The lagging stops, bare pipe carries on to a bolted blind flange (south)."""
    disc(p, q, z, R, "alu", -.9, "south")
    tube(p, q, z, z + 4, 7, lambda a, k, v: ("steel", -1.2), range(-2, 3), n=8)
    disc(p, q, z + 4, R, "steel", -.9, "north")
    flange(p, q, z + 4, 3)


def end(p, q):
    tube(p, q, 0, 20, R, clad(31 + q)), core(p, q, 0, 20)
    strap(p, q, 7)
    cap_end(p, q, 20)
    trestle(p, q, 14)


def alone(p):
    tube(p, 1, 8, 24, R, clad(41)), core(p, 1, 8, 24)
    flange(p, 1, 24, 3), flange(p, 3, 24, 3)
    trestle(p, 1)


def pipe():
    m = Model("pipe", (1, 1), "pipe", res=32, contact=0)
    for q, name in enumerate(("ns", "ew")):
        straight(m.part(name, shapes=[5 << q]), q)
    for q in range(4):
        bit = lambda c, q=q: (c << q | c >> (4 - q)) & 15        # noqa: E731
        end(m.part("end%d" % q, shapes=[bit(1)]), q)
        corner(m.part("corner%d" % q, shapes=[bit(3)]), q)
        tee(m.part("tee%d" % q, shapes=[bit(11)]), q)
    cross(m.part("cross", shapes=[15]))
    alone(m.part("alone", shapes=[0]))
    return m


def models():
    return [pipe()]
