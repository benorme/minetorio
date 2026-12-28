"""Pipe-to-ground and pump, for the approved field pipeline (fp-pipe-c/pipe.py),
whose section, centre line, clamps and paint they take from that module.

The pipe-to-ground is a road-crossing riser: a bent length dives into the mouth of
its casing, in a timbered pit, beside the casing's vent and a marker post. The
pump is a vertical in-line booster on a skid: the line runs straight through a
volute that tapers to the outlet, and the motor stands on top."""
import math
import sys
from functools import lru_cache
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "fp-pipe-c"))
import pipe as line                                              # noqa: E402  the approved pipe, unchanged
from kit import Model, anim                                      # noqa: E402
from kit.model import _rot, spin                                 # noqa: E402
from kit.paint import Face, Paint                                # noqa: E402
from painters import T, bolts, box, door, fan, fill, h01, noise, planks, pocket, shade, text      # noqa: E402
from pipe import CX, CY, IN, R, W                                # noqa: E402
from shapes import cone, lug, ring_, round_cap, sheet, skid      # noqa: E402



class Probe:
    """Takes a sheet's box to see how far from its true place the grid puts it."""

    def box(self, lo, hi, paint, rot=None, **kw):
        c = [(i + j) / 2 for i, j in zip(lo, hi)]
        self.c = spin(c, (_rot(*rot)[0], rot[1], rot[2])) if rot else c
        return self


@lru_cache(None)
def near(C, t, u, w, h, slack):
    """The length (w or one more) and the slide along t, within `slack`, that land
    a turned sheet closest to C."""
    def off(w, d):
        q, D = Probe(), mix((1, C), (d, t))
        sheet(q, D, t, u, w, h)
        return math.dist(q.c, mix((1, D), (0, u)))
    return min(((l, k * slack / 8) for l in (w, w + 1) for k in range(-8, 9)), key=lambda q: (round(off(*q), 2), q[0], abs(q[1])))


# ---- flats of a round thing lying or leaning any way -----------------------------------
def mix(*ks):
    """Sum of (factor, vector) pairs."""
    return tuple(sum(k * v[q] for k, v in ks) for q in range(3))


def dot(a, b):
    return sum(i * j for i, j in zip(a, b))


def flat(p, C, lat, up, phi, r, w, L, tone, half=None):
    """As pipe.facet, for an axis that need not be level: `lat` and `up` are the
    two directions across it."""
    s, c = math.sin(phi), math.cos(phi)
    n, k = mix((s, lat), (c, up)), -1 if phi > 1e-6 else 1
    u = mix((k * c, lat), (-k * s, up))
    t = line._x(u, n)
    way = 1 if dot(t, line._x(lat, up)) > 0 else -1
    D = mix((1, C), (r - (.6 if half else .5), n))      # a bend's flats sit a hair in, so that they lap
    L, d = near(D, t, u, L, w, .7) if half else (L, 0)

    def fn(f):
        for j in range(f.h):
            v = f.h / 2 - j - .5
            for i in range(f.w):
                a = i + .5 - f.w / 2 + d
                if half and abs(a) > half(c * r - k * v * s) + .55:
                    continue
                f.set(i, j, T(*tone(way * a, phi * r + k * v)))
    x = sheet(p, mix((1, D), (d, t)), t, u, L, w, Paint(fn))
    x.clean = True
    return x


def drum(p, c, r, n, w, y0, y1, tone, only=None):
    """Upright flats: `tone(s, h)`, s round the drum from the south toward the east."""
    for i in only if only is not None else range(n):
        a = math.tau * i / n
        e, t = (math.sin(a), 0, math.cos(a)), (math.cos(a), 0, -math.sin(a))

        def fn(f, i=i):
            for y in range(f.h):
                for x in range(f.w):
                    q = tone((i * w + x + .5 - f.w / 2), f.h - y - .5)
                    f.set(x, y, q and T(*q))
        sheet(p, (c[0] + e[0] * (r - .5), (y0 + y1) / 2, c[1] + e[2] * (r - .5)), t, (0, 1, 0), w, y1 - y0, Paint(fn)).clean = True


def disc(p, c, r, y, paint, n=12, inner=0, d="up", trim=-.25):
    pt = round_cap(paint, r - trim, n)
    p.box((c[0] - r, y - 1, c[1] - r), (c[0] + r, y, c[1] + r), None, solid=False, **{d: ring_(pt, inner, n) if inner else pt}).facet = "lrtb"


class Along:
    """A part seen from another tile of the same machine: everything moves dz."""

    def __init__(self, p, dz):
        self.p, self.dz = p, dz

    def box(self, lo, hi, paint=None, rot=None, **kw):
        if rot:
            o = rot[2]
            rot = (rot[0], rot[1], (o[0], o[1], o[2] + self.dz))
        return self.p.box((lo[0], lo[1], lo[2] + self.dz), (hi[0], hi[1], hi[2] + self.dz), paint, rot=rot, **kw)


# ---- pipe-to-ground --------------------------------------------------------------------
TH, RB, Z0 = math.radians(55), 12, 2.5              # how steeply it dives, on what radius, from where
PIT = 5                                             # the pit's timbers stand as high as a crib
CASE = 13


def bent(l, s, end):
    """Bent pipe: the line's own skin, its fluid band last thing above ground.
    `l` runs along the bend, the same on both sides of a joint, `end` is what is left of it."""
    if end < 3:
        return "green", 1.1 - .05 * max(0, abs(s) - 12)
    j = int(math.floor(s))
    d = .35 + .45 * (noise(l, s * 4, 9, 6) - .5) - .5 * (h01(j, int(l) // 9, 6) > .9)
    low = abs(s) - 15
    if low > 0:
        d -= .09 * low
        if noise(l, s, 4, 6) + low * .05 > 1.02:
            return "dirt", .5
    return "alu", d


def riser(p, segs=3):
    step, lat = TH / segs, (1, 0, 0)
    B = (CX, CY - RB, Z0)
    rad = RB * math.cos(step / 2)
    for i in range(segs):
        b = (i + .5) * step
        up = (0, math.cos(b), math.sin(b))
        half = lambda l: (rad + l) * math.tan(step / 2)          # noqa: E731
        last = i == segs - 1

        def tone(a, s, i=i, last=last):             # each flat's length is stretched to the crown's
            h = max(.5, half(R * math.cos(s / R)))
            return bent((i + .5 + a / 2 / h) * 7.3, s, h - a if last else 9)
        for k in range(-5, 6):
            phi = math.pi * k / 8
            top = half(R * math.cos(phi) + 2 * abs(math.sin(phi)))      # its longer edge
            C = mix((1, B), (rad, up))
            flat(p, C, lat, up, phi, R, 4, max(1, math.ceil(2 * top + 1.4)),
                 tone, half)
    # the casing's mouth, and the casing down to the ground
    up, down = (0, math.cos(TH), math.sin(TH)), (0, -math.sin(TH), math.cos(TH))
    M = mix((1, B), (RB, up))
    for k in range(-3, 4):
        phi = math.pi * k / 6
        y = M[1] + CASE * math.cos(phi) * up[1]
        L = max(2, math.ceil((y - PIT + .7 + 3.5 * abs(math.sin(phi)) * up[1]) / -down[1]))
        def tone(a, s, L=L, k=k):
            h = a + L / 2                           # from the mouth down; a stencilled wedge on the crown points the way
            if k == 0 and 3 <= h and abs(s) < 4 - (int(h) - 3) // 2:
                return "stencil", .1 + .8 * h01(int(s + 9), int(h), 5)
            return "char", (1.5 if h < 1 else -.6 if h < 2 else .7 if 5 <= h < 6 else .3) + .3 * (noise(a, s, 6, 3) - .5)
        flat(p, mix((1, M), (L / 2 - 1, down)), lat, up, phi, CASE, 7, L, tone)
    lo = 4                                          # the ring is cut level where the pit hides it
    ring = fill("char", 1.1) + line.round_disc(CASE - 1.4, "rubber", 1) + line.round_disc(CASE - 2.4, "rubber", 0)

    def cut(f):
        g = ring_(round_cap(ring, CASE - .5, 12), R - 2)
        f.px = g(Face(2 * CASE, 2 * CASE, pal=f.pal)).px[:f.h]
    h = CASE + lo
    sheet(p, mix((1, M), (CASE - h / 2, up), (.5, down)), (-1, 0, 0), up, 2 * CASE, h, Paint(cut)).clean = True


def pit(p):
    """Four timbers round a backfilled hole."""
    def top(f):
        for y in range(f.h):
            for x in range(f.w):
                f.set(x, y, T("dirt", .1 + 1.5 * (noise(x, y, 5, 2) - .5) + .9 * (h01(x, y, 8) > .88) - .8 * (h01(x, y, 4) > .9)))
        planks(.5, "h", 4)(b := _part(f, 0, 0, f.w, 4)), _put(f, b, 0, 0)
        planks(.5, "h", 4)(b := _part(f, 0, 0, f.w, 3)), _put(f, b, 0, f.h - 3)
        for x in (0, f.w - 3):
            planks(.3, "v", 4)(b := _part(f, 0, 0, 3, f.h - 7)), _put(f, b, x, 4)
        for y in (1, f.h - 2):
            for x in (1, f.w - 2):
                f.set(x, y, T("steel", 0))
    p.box((1, 0, 9), (31, PIT, 32), planks(0, "h", 5), up=Paint(top))


def _part(f, x, y, w, h):
    return Face(w, h, pal=f.pal)


def _put(f, g, x, y):
    for j in range(g.h):
        for i in range(g.w):
            f.set(x + i, y + j, g.px[j][i])


def vent(p, x, z, top=31):
    """The casing's vent: up, over and down again, to keep the rain out."""
    pt = fill("steel", -.6)
    p.box((x, PIT, z), (x + 3, top, z + 3), pt)
    p.box((x, top, z - 6), (x + 3, top + 3, z + 3), pt, up=fill("steel", .3))
    p.box((x, top - 4, z - 6), (x + 3, top, z - 3), pt, down=fill("ink"))


def marker(p, x, z, top=22):
    """The line's marker post, its head painted, on the side where the line runs on."""
    pt = fill("safety", -.3) + box(0, 4, 3, 2, "ink", 1) + box(0, 6, 3, 30, "crate", -.4)
    p.box((x, PIT, z), (x + 3, top, z + 3), pt, up=fill("safety", .4))


def pipe_to_ground():
    m = Model("pipe-to-ground", (1, 1), "none", res=32, contact=0)
    p = m.part("body")
    line.clamp(p, "z", 0, W, (1, -1))
    riser(p)
    pit(p)
    vent(p, 2, 28, 29)
    marker(p, 27, 28)
    p.box((10, 5, 4), (22, 16, 12), None), p.box((8, 0, 9), (24, 10, 26), None)     # solid, for shading
    return m


# ---- pump ------------------------------------------------------------------------------
PC, PR, BEV, TOP = 41, 15, 4, 23                    # the shaft's place along the line, the volute's radius, its bevel, its top
SIDE = TOP - BEV
AL = math.radians(8.6)                              # how far each flank leans in toward the outlet
MOT, CAP = TOP + 12, TOP + 30                       # the motor's foot, and the foot of its fan cowl


def cast(s, h):
    """The volute's green casting: a parting flange at mid height, mud below."""
    d = -.2 + .5 * (noise(s, h, 7, 4) - .5) - .5 * (h01(int(math.floor(s)), int(h), 4) > .95)
    if 7 <= h < 9:
        return "green", d + (1.0 if h >= 8 else .5) + (1.5 if int(math.floor(s)) % 5 == 2 and h < 8 else 0)
    if 6 <= h < 7:
        d -= 1.4
    if h < 2 and noise(s, h, 5, 9) > .5 + .15 * h:
        return "dirt", -.4
    return "green", d


def joined(b):
    """The line's own clamps at both ends, their wear drawn as the line's is."""
    n = len(b.boxes)
    line.clamp(b, "z", 0, W, (1, -1))
    line.clamp(Along(b, 32), "z", 32 - W, 32, (1, -1))
    for q in b.boxes[n:]:
        q.clean = True


def pump():
    m = Model("pump", (1, 2), "none", res=32, contact=0, pose={"work": .06})
    b = m.part("body")
    c, back = (CX, PC), (12, 13, 14, 15, 0, 1, 2, 3, 4)
    joined(b)
    line.barrel(b, "z", 48, 64 - IN, line.welded("", 5, band=False), under=5)
    drum(b, c, PR, 16, 6, 5, SIDE, cast, only=back)
    cone(b, c, PR, PR - BEV, SIDE, TOP, fill("green", .3), n=16, only=back)
    for q in b.boxes[-len(back):]:
        q.clean = True
    for sg in (1, -1):
        flank(b, sg)
    b.box((1, TOP - 1, 2), (31, TOP, 53), None, up=Paint(lid), solid=False).facet = "lrtb"
    b.box((3, 5, 30), (29, SIDE, 52), None), b.box((6, 5, 4), (26, SIDE, 30), None)
    # cover, stool and motor
    drum(b, c, 10, 12, 6, TOP, TOP + 3, lambda s, h: ("char", .9 + (1.6 if h < 2 and int(s + 60) % 3 == 0 else .4 if h >= 2 else 0)))
    disc(b, c, 10, TOP + 3, fill("char", .4))

    def stool(s, h):
        q = abs(s - 16 * round(s / 16))
        return None if q < 3 and 1 <= h < 8 else ("char", .6 if h < 8 else 1.2)
    drum(b, c, 9, 8, 8, TOP + 3, MOT, stool)

    def motor(s, h):
        if h < 3:
            return "green", .5 + (1.4 if h < 2 and int(s + 60) % 6 == 3 else 0)
        return ("green", .4) if h >= 16 else ("green", (.6, -.3, -2.2)[int(s + 60) % 3])
    drum(b, c, 11, 12, 6, MOT, CAP + 2, motor)
    disc(b, c, 11, MOT + 2, fill("char", -1), d="down", trim=.7)
    drum(b, c, 12, 12, 7, CAP, CAP + 6, lambda s, h: ("char", 1.4 if h >= 5 else -1.8 if int(h) in (1, 3) and int(s + 70) % 7 not in (0, 6) else .3))
    disc(b, c, 12, CAP + 2, fill("ink"), inner=10, d="down", trim=.7)
    disc(b, c, 12, CAP + 4, fill("ink", 0))
    disc(b, c, 12, CAP + 6, Paint(guard))
    b.boxes[-1].clean = True
    b.box((8, MOT, PC - 8), (24, CAP, PC + 8), None), b.box((7, CAP, PC - 9), (25, CAP + 4, PC + 9), None)
    for x in (CX - 9, CX + 9):
        lug(b, x, CAP + 5, PC - 1, "x", "char", 1.6)
    # terminal box, its conduit straight down to the skid
    b.box((20, CAP - 13, 47), (30, CAP - 2, 55), fill("char", .5) + shade(0, 9, 10, 2, -.8), south=fill("char", .5) + door(1, 1, 8, 9, handle=False) + text("2T", 2, 3), east=fill("char", .5) + bolts(y=1, pitch=5) + shade(0, 9, 10, 2, -.8), up=fill("char", 1.3))
    b.box((26, 5, 52), (28, CAP - 13, 54), fill("steel", -.8), only=("north", "south", "east", "west"))
    # a pressure gauge on the outlet
    b.box((15, TOP, 5), (17, TOP + 3, 7), fill("steel", 0), only=("east", "west", "south"))
    b.box((14, TOP + 3, 3), (18, TOP + 9, 9), fill("char", .6), east=Paint(dial), west=Paint(dial)).clean = True
    # the skid
    skid(b, (2, 4), (30, 60), 0, 5, "char", ew=pocket(8, 37, y=1, h=3, c="green"), up=fill("char", .1))
    # what turns: the coupling in the stool and the fan on the motor
    r = m.part("rotor", anim=anim("spin", (CX, 0, PC), (0, 1, 0), "work", scale=360))
    for i, a in enumerate((0, 90)):
        r.box((CX - 5, TOP + 4, PC - 4), (CX + 5, TOP + 10, PC + 4), fill("steel", .8) + box(0, 2, 10, 2, "ink") + box(0, 0, 3, 6, "safety", .6), only=(("north", "south"), ("east", "west"))[i], solid=False)
    r.box((CX - 10, CAP + 4, PC - 10), (CX + 10, CAP + 5, PC + 10), None, up=fan("steel", .2, 6), solid=False).facet = "lrtb"
    r.boxes[-1].clean = True
    return m


def dial(f):
    """Six across: a black case, a pale face, one needle."""
    for y in range(f.h):
        for x in range(f.w):
            r = math.hypot(x + .5 - f.w / 2, y + .5 - f.h / 2)
            f.set(x, y, T("stencil", .6) if r < 2.6 else T("char", .3))
    f.rect(3, 1, 1, 3, T("ink"))


def half_at(z):
    """Half the volute's width at a place along the line."""
    t = PC - PR * math.sin(AL)
    if z >= t:
        return math.sqrt(max(0, PR * PR - (z - PC) ** 2)) if z > PC else PR
    return PR * math.cos(AL) - (t - z) * math.tan(AL)


def flank(b, sg):
    """The straight side from the volute to the outlet, and its bevel."""
    z0, z1 = 2, PC - PR * math.sin(AL)
    n, u = (sg * math.cos(AL), 0, -math.sin(AL)), (0, 1, 0)
    t = line._x(u, n)                               # to the right, seen from outside: north on the east side
    x0, x1 = half_at(z0), half_at(z1)
    L, h = round(math.hypot(z1 - z0, x1 - x0)), SIDE - 5
    mid = (CX + sg * (x0 + x1) / 2, 5 + h / 2, (z0 + z1) / 2)

    def side(f):
        for y in range(f.h):
            for x in range(f.w):
                q = x if sg > 0 else f.w - 1 - x    # toward the outlet
                on = 5 <= q < 26 and flow(q - 5, y - 6.5 + .5, 21)
                f.set(x, y, T("stencil", .1 + .8 * h01(x, y, 5)) if on else T(*cast(q + 24, f.h - y - .5)))
    sheet(b, mix((1, mid), (-.5, n)), t, u, L, h, Paint(side)).clean = True
    v = tuple(k / 2 ** .5 for k in mix((-1, n), (1, u)))
    top = mix((1, (mid[0], SIDE + BEV / 2, mid[2])), (-BEV / 2, n), (-.5, line._x(t, v)))
    sheet(b, top, t, v, L, 6, fill("green", .3)).clean = True


def flow(a, x, n, shaft=1.6, head=4.6):
    """Inside an arrow n long? `a` runs toward its point, `x` across it."""
    k = n - a - .5
    return abs(x) < (k * 1.0 + .3 if k < head else shaft)


def lid(f):
    """The volute's flat top, with the way the fluid goes painted on it."""
    for j in range(f.h):
        z = j + 2.5
        w = math.sqrt(max(0, (PR - BEV) ** 2 - (z - PC) ** 2)) if z > PC else half_at(z) - BEV
        for i in range(f.w):
            x = i + .5 - f.w / 2
            if abs(x) <= w + .6 and w > 0:
                f.set(i, j, T("green", .1 + .7 * (noise(i, j, 6, 2) - .5)))
                if flow(30 - z, x, 21, 2.1, 6.4) and z < 31:
                    f.set(i, j, T("stencil", .1 + .8 * h01(i, j, 5)))


def guard(f):
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            a, b = x + .5 - c, y + .5 - c
            r = math.hypot(a, b)
            f.set(x, y, T("char", 1.8) if r > 10 or r < 2.2 or min(abs(a), abs(b)) < .6 else None)


def models():
    return [pipe_to_ground(), pump()]
