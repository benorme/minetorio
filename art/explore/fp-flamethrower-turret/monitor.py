"""Flamethrower turret: a refinery fire monitor on its supply skid.

The oil main (the approved 20 px pipe) runs straight through the rear tile, so
turrets chain side to side. A pressure vessel stands astride it on two yokes; one
waterway of one bore leaves the vessel, drops through a stop valve, enters the
pedestal, climbs the swan neck on the turntable and runs out along the barrel. A
corrugated heat shield stands between the nozzle and all of that. The pedestal is
bolted to the gun turret's jacked steel cross. Front is north."""
import importlib.util
import math
from pathlib import Path
from kit import Model, anim
from kit.paint import Paint
import painters
from painters import (_G, T, add, bolts, box, chequer, fill, frame, h01, hseam, noise, pocket, recess, shade, slots, vseam)
from shapes import FACES, _cross, _dot, bar, lug, round_cap, sheet, vcyl

painters.PAINT.add("drab")                                  # it chips and rusts like the other paints
painters.ERA["flamethrower-turret"] = painters.MIDDLE

_s = importlib.util.spec_from_file_location("main_pipe", Path(__file__).resolve().parent.parent / "fp-pipe-c/pipe.py")
MAIN = importlib.util.module_from_spec(_s)                  # the approved pipe, drawn along this turret's rear tile
_s.loader.exec_module(MAIN)
MAIN.CX = Z = 80                                            # the main's centre line, z

C = (32, 32)                                                # slewing axis
VY, VR, BORE = 38, 12, 5                                    # vessel height and radius, the waterway's radius
TY, TZ = 59, 37                                             # the barrel's trunnion
D, DK = fill("drab"), fill("char", .2)
FLAT = ("north", "south", "east", "west")


# ---- round things along any path ---------------------------------------------------
def _unit(v):
    l = math.sqrt(_dot(v, v))
    return tuple(k / l for k in v)


def tube(b, pts, rs, tone, n=8, ref=(1, 0, 0), clean=True):
    """An n-sided tube through points, `rs` its radius at each, mitred at the
    bends. `tone(a, s)`: a px along the path, s px round it from `ref`."""
    if not isinstance(rs, (list, tuple)):
        rs = [rs] * len(pts)
    seg = [_unit([q - p for p, q in zip(*pq)]) for pq in zip(pts, pts[1:])]
    k, run = math.tan(math.pi / n), 0
    for j, d in enumerate(seg):
        P, r0, r1 = pts[j], rs[j], rs[j + 1]
        L = math.dist(P, pts[j + 1])
        S = math.hypot(L, r1 - r0)
        q = _cross(d, ref)
        cuts = [(0, seg[j - 1], -1)] if j else []
        cuts += [(L, seg[j + 1], 1)] if j + 1 < len(seg) else []
        cuts = [(a, _unit([x + y for x, y in zip(d, o)]), g) for a, o, g in cuts]
        rm, w = (r0 + r1) / 2, math.ceil(2 * max(r0, r1) * k + (.3 if abs(r1 - r0) < .5 else 1.2))
        for i in range(n):
            th = math.tau * i / n
            e = [ref[c] * math.cos(th) + q[c] * math.sin(th) for c in range(3)]
            u = [(d[c] * L + e[c] * (r1 - r0)) / S for c in range(3)]
            nn = [(e[c] * L - d[c] * (r1 - r0)) / S for c in range(3)]
            t = _cross(u, nn)

            def lim(v, r, cuts=cuts, e=e, t=t, d=d, L=L):       # where the mitres cut the line v px off the gore's middle
                lo, hi = -1e9, 1e9
                for a, m, g in cuts:
                    x = a - _dot([e[c] * r + t[c] * v for c in range(3)], m) / _dot(d, m)
                    lo, hi = (max(lo, x), hi) if g < 0 else (lo, min(hi, x))
                return lo, hi
            ends = [lim(v, rm) for v in (-w / 2, w / 2)]
            a0 = min(0 if x[0] < -1e8 else x[0] for x in ends)
            a1 = max(L if x[1] > 1e8 else x[1] for x in ends)
            am, h = (a0 + a1) / 2, max(1, math.ceil((a1 - a0) * S / L + (.4 if cuts else .1)))
            rc = r0 + (r1 - r0) * am / L
            Q = [P[c] + d[c] * am + e[c] * rc - nn[c] * .5 for c in range(3)]

            def paint(f, i=i, am=am, rc=rc, L=L, S=S, r0=r0, r1=r1, lim=lim, rm=rm, run=run, slack=.55 if abs(r1 - r0) < .5 else .95):
                for y in range(f.h):
                    g = (f.h / 2 - y - .5)
                    a, r = am + g * L / S, rc + g * (r1 - r0) / S
                    for x in range(f.w):
                        v = x + .5 - f.w / 2
                        lo, hi = lim(v, r)
                        if abs(v) <= r * k + slack and lo - .8 <= a <= hi + .8:
                            z = tone(run + a, i * 2 * rm * k + v)
                            f.set(x, y, z if len(z) > 2 else T(*z))
            sheet(b, Q, t, u, w, h, Paint(paint)).clean = clean      # its wear is in its tone: the finish would run rain along the pipe
        run += L


def disc(b, c, n, r, paint, sides=8, up=(0, 1, 0), raw=False):
    """A flat round plate facing `n`."""
    x = sheet(b, [c[k] - n[k] * .5 for k in range(3)], _cross(up, n), up, 2 * math.ceil(r), 2 * math.ceil(r), round_cap(paint, r + .15, sides), raw=raw)
    return x


def rings(*rs):
    """Concentric tones: (radius, material, tone), largest first."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                q = math.hypot(x + .5 - f.w / 2, y + .5 - f.h / 2)
                for r, m, d in rs:
                    if q <= r:
                        f.set(x, y, T(m, d))
    return Paint(fn)


# ---- surfaces ------------------------------------------------------------------------
def letters(s):
    """Stencil letters as a set of texels, x right, y down."""
    return {(4 * q + i, j) for q, ch in enumerate(s) for j, r in enumerate(_G[ch]) for i, v in enumerate(r) if v == "#"}


MARK = {(x - 12, y) for x, y in letters("OIL")}
FLAME = ("..#..", "..##.", ".###.", "##.##", ".#.#.")


def vessel_skin(a, s):
    """Drab plate: two girth welds, a long seam, straps over the yokes, the contents
    and a flammable-liquid placard on each flank. s = 0 is the crown."""
    i, j = int(math.floor(a)), int(math.floor(abs(s)))
    x = i if s > 0 else -1 - i                              # reads left to right from either side
    if abs(abs(a) - 16) < 2.6:                              # straps
        return "char", .9 if abs(abs(a) - 16) < 1.6 else -.2
    d = .25 + .5 * (noise(a, s, 9, 3) - .5)
    if abs(abs(a) - 21.5) < .6:
        d += 1.0
    elif 22 < abs(a) < 23.1:
        d -= 1.0
    if (x, j - 15) in MARK:
        return "stencil", -.3 + .5 * h01(i, j, 5)
    px, py = x - 7, j - 18                                  # the placard, a red diamond
    if abs(px) + abs(py) <= 6:
        if abs(px) + abs(py) == 6:
            return "stencil", -.6
        on = 0 <= py + 3 < 5 and 0 <= px + 2 < 5 and FLAME[py + 3][px + 2] == "#"
        return ("stencil", .4) if on else ("valve", .3 * h01(i, j, 6))
    if j == 8 and s > 0:
        d -= .9
    c = h01(i, 3 if s > 0 else 4, 41)                       # rain runs from the crown, rust below the straps' bolts
    if c > .86 and 3 < j < 12 + 14 * h01(i, 9, 42):
        d -= .7
    if i in (-19, 13, 19) and 10 + 3 * (i > 0) < j < 22 and h01(i, j, 43) > .35:
        return "rust", .5
    q = noise(a * 1.4, s, 4, 21)
    if q > .92:                                             # knocks
        return ("steel", -.3) if q > .95 else ("rust", .3)
    if j > 23:
        d -= .14 * (j - 23)
        if noise(a, s, 5, 7) + .03 * (j - 23) > .88:
            return "oil", 1.2
    return "drab", d


def cast(seed):
    """Painted cast pipework, chipped along the bends."""
    def tone(a, s):
        q = noise(a * 1.3, s, 5, seed)
        return ("steel", -.6) if q > .91 else ("drab", .1 + .6 * (q - .5))
    return tone


def gunmetal(seed, a0, a1):
    """Bare dark barrel steel, sooted from a0 to a1."""
    def tone(a, s):
        q = (a - a0) / (a1 - a0) + .35 * (noise(a, s, 5, seed) - .5)
        d = -1.1 + .5 * (noise(a, s, 7, seed) - .5)
        return ("char", 1 - .9 * min(1, q)) if q > .6 else ("steel", d)
    return tone


def sleeve(a, s):
    """The nozzle: a sleeve with a ring of air slots, burnt toward the lip."""
    if 6 <= a < 11 and 1 <= s % 5.8 < 3.6:
        return "ink", 0
    d = .5 + .5 * (noise(a, s, 5, 8) - .5) + (.8 if 4 <= a < 5 or 12 <= a < 13 else 0)
    return "char", d - .13 * max(0, a - 10 + 3 * noise(s, 1, 3, 2))


def flat(m, d):
    return lambda a, s: (m, d)


def bolted(m, d, pitch=4):
    return lambda a, s: (m, d + (1.4 if int(math.floor(s)) % pitch == 1 and int(a) % 3 == 1 else 0))


# ---- the parts that stand still --------------------------------------------------------
def cross(b):
    """The gun turret's own mount: two beams on four screw jacks."""
    beam = DK + shade(0, 0, 80, 1, .9) + shade(0, 1, 80, 1, -1.2) + shade(0, -1, 80, 1, .5)
    top = fill("char", .5) + bolts(x=1, pitch=7) + bolts(x=-2, pitch=7)
    for k, a in enumerate((45, -45)):
        b.box((28, 5, -4), (36, 13 - k, 68), beam, up=top, only=FACES, rot=("y", a, (32, 5, 32)), solid=False)
    for x in (8, 56):
        for z in (8, 56):
            b.box((x - 6, 0, z - 6), (x + 6, 2, z + 6), fill("char", .3), up=fill("char", .7) + bolts(y=1, pitch=8) + bolts(y=-3, pitch=8), only=FACES)
            b.box((x - 2, 2, z - 2), (x + 2, 17, z + 2), fill("steel", -.8) + slots((.5, -1.2)), up=fill("steel", -.5), only=FACES)
            b.box((x - 4, 5, z - 4), (x + 4, 14, z + 4), D + hseam(2) + shade(0, -2, 8, 2, -.8), up=fill("drab", .6), only=FACES)


def main_pipe(b):
    """The oil main, right through, with half a clamp at each side to meet its neighbour's."""
    tone = MAIN.welded("", 6, band=False)
    for k in range(-MAIN.UNDER, MAIN.UNDER + 1):
        MAIN.facet(b, (32, MAIN.CY, Z), (0, 0, 1), math.tau * k / 16, MAIN.R, 4, 60, tone)
    b.box((2, 4, Z - 8), (62, 20, Z + 8), None)
    MAIN.clamp(b, "x", 0, 3, (-1, 1), (4, 3))
    MAIN.clamp(b, "x", 61, 64, (-1,), (4, 3))
    mouth = round_cap(fill("char", .6) + MAIN.round_disc(10, "rubber", 0) + MAIN.round_disc(8.6, "ink", 0), MAIN.RC + .25, 12)
    b.box((62, MAIN.LOW, Z - 12), (63, 24, Z + 12), None, east=MAIN.upper(mouth), solid=False).facet = "lrtb"


def supply(b):
    """Skid, yokes and the vessel astride the main."""
    web = DK + shade(0, 0, 96, 1, .9) + shade(0, 1, 96, 1, -1.2) + shade(0, -1, 96, 1, .5)
    for x in (13, 45):
        b.box((x, 0, 46), (x + 6, 8, 91), web, up=fill("char", .5), only=FACES)
        yoke = DK + shade(0, 0, 40, 2, -.8) + bolts(y=-3, pitch=4, start=1)
        b.box((x, 8, 68), (x + 6, 34, 92), yoke, up=DK, only=FACES)
    b.box((8, 0, 90), (56, 9, 95), web, south=web + pocket(8, 29, y=3, w=11, h=4, c="drab"), up=fill("char", .6) + bolts(y=1, pitch=6), only=FACES)
    turn = 32 * VR * math.tan(math.pi / 16)
    tube(b, [(32 - 25, VY, Z), (32 + 25, VY, Z)], VR, lambda a, s: vessel_skin(a - 25, s if s < turn / 2 else s - turn), n=16, ref=(0, 1, 0))
    for sg in (-1, 1):
        x = 32 + 25 * sg
        ends = lambda a, s: ("drab", .45 - .3 * a + .5 * (noise(s, a * 2, 7, 5) - .5))    # noqa: E731
        tube(b, [(x, VY, Z), (x + 4 * sg, VY, Z)], [VR, 8], ends, n=16, ref=(0, 1, 0))
        disc(b, (x + 4 * sg, VY, Z), (sg, 0, 0), 8.8, fill("drab", .1) + rings((6, "drab", .35), (4.6, "char", .4), (3.4, "char", 1), (1.2, "steel", .4)), 16)
    b.box((8, VY - 8, Z - 8), (56, VY + 8, Z + 8), None)
    # on the crown: relief valve, two eyes
    top = VY + VR
    b.box((29, top - 1, Z - 3), (35, top + 2, Z + 3), fill("char", .5), up=fill("char", .9) + bolts(y=1, pitch=3, start=1), only=FACES)
    b.box((30, top + 2, Z - 2), (34, top + 8, Z + 2), fill("steel", -.3) + slots((.2, .2, -.8)), up=fill("steel", .3), only=FACES)
    b.box((22, top - 1, Z), (24, top + 4, Z + 2), fill("char", .6), only=FACES)
    disc(b, (23, top + 6, Z + 3), (0, 0, 1), 3, rings((9, "char", .5), (2.6, "stencil", .6), (.8, "ink", 0)))
    disc(b, (23, top + 6, Z), (0, 0, -1), 3, fill("char", .3))
    for x in (16, 46):
        lug(b, x, top, Z, "z", "drab", .6)


def waterway(b):
    """Vessel to pedestal: out, down through the stop valve, in under the ring."""
    c = cast(3)
    tube(b, [(32, 34, 70), (32, 34, 58), (32, 17, 58), (32, 17, 42)], BORE, c)
    for y0 in (20, 28):
        tube(b, [(32, y0, 58), (32, y0 + 2, 58)], 7, bolted("char", .6))
        disc(b, (32, y0 + 2, 58), (0, 1, 0), 7, fill("char", .9), up=(0, 0, -1))
    b.box((27, 22, 53), (37, 28, 63), fill("char", .5), only=FLAT)
    # handwheel, on the side a man can reach
    tube(b, [(37, 25, 58), (43, 25, 58)], 1.5, flat("steel", .6), n=4)
    for sg, x in ((1, 44), (-1, 43)):
        disc(b, (x, 25, 58), (sg, 0, 0), 6, Paint(wheel), 8)


def wheel(f):
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            dx, dy = x + .5 - c, y + .5 - c
            r = math.hypot(dx, dy)
            on = c - 1.7 < r <= c + .3 or r < 1.6 or r < c and min(abs(dx), abs(dy)) < .8
            f.set(x, y, T("valve", 1 if r > c - 1 else 0) if on else None)


RING = 29                                                   # underside of the turntable


def pedestal(b):
    tube(b, [(32, 12, 32), (32, 15, 32)], 15, bolted("char", .4), n=8, ref=(0, 0, 1))
    disc(b, (32, 15, 32), (0, 1, 0), 15, fill("char", .8) + rings((15, "char", .8), (13, "char", .5)), up=(0, 0, -1))
    tube(b, [(32, 15, 32), (32, RING - 3, 32)], [11, 9], lambda a, s: ("drab", .2), n=8, ref=(0, 0, 1), clean=False)
    tube(b, [(32, RING - 3, 32), (32, RING, 32)], 13, lambda a, s: ("steel", .3 if int(s) % 2 else -1.5), n=8, ref=(0, 0, 1))
    b.box((24, 12, 24), (40, RING, 40), None)


# ---- the parts that turn -----------------------------------------------------------------
def turntable(m):
    t = m.part("turret", anim=anim("swing", (32, 0, 32), (0, -1, 0), "aim", scale=360))
    y = RING + 2
    vcyl(t, C, 17, RING, y, fill("char", .4) + shade(0, 0, 200, 1, .9), fill("char", .6) + chequer() + frame("drab", .3, 2), n=8, down=("char", -1))
    neck(t)
    shield(t)
    # traverse motor on the east, the pilot's gas bottle on the west
    t.box((41, y, 27), (48, y + 8, 41), DK + slots((.5, -1)), up=DK + bolts(y=1, pitch=4), only=FACES)
    tube(t, [(19, y, 36), (19, y + 14, 36), (19, y + 17, 36)], [3.5, 3.5, 1.5], lambda a, s: ("wine", (1.6 if a < 14 else 1.9) - 1.2 * (4 <= a < 5)), ref=(0, 0, 1))
    t.box((18, y + 17, 35), (20, y + 20, 37), fill("steel", .3), only=FACES)
    bar(t, (19, y + 19, 36), (31, TY + 9, 33), fill("char", 1), 1)     # its hose, up to the pilot line
    return t


def neck(t):
    """The swan neck: up out of the swivel, back, and over toward the front."""
    r1, r2 = 5, 9
    y0 = TY - 2 * r2 - r1                                   # where the first bend starts
    pts = [(32, RING + 2, 32)]
    pts += [(32, y0 + r1 * math.sin(math.radians(q)), 32 + r1 - r1 * math.cos(math.radians(q))) for q in (0, 45, 90)]
    pts += [(32, TY - r2 - r2 * math.cos(math.radians(q)), 32 + r1 + 2 + r2 * math.sin(math.radians(q))) for q in (0, 36, 72, 108, 144, 180)]
    pts += [(32, TY, TZ - 1)]
    tube(t, pts, BORE + .5, cast(5))
    tube(t, [(32, RING + 2, 32), (32, RING + 5, 32)], 8.5, bolted("char", .7), ref=(0, 0, 1))
    disc(t, (32, RING + 5, 32), (0, 1, 0), 8.5, fill("char", 1), up=(0, 0, -1))


def corrugated(seed, port=None, cut=None):
    """Galvanised corrugated sheet in a drab angle frame, sooted round the nozzle's
    port. `cut`: the side whose top corner is sheared off, -1 left or 1 right."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                k = x % 4
                d = (.5, 0, -1.1, -.5)[k] + .5 * (noise(x, y, 9, seed) - .5)
                m = "galv"
                e = min(x, y, f.w - 1 - x, f.h - 1 - y)
                if cut:
                    c = (x if cut < 0 else f.w - 1 - x) + y - 9
                    if c < 0:
                        f.set(x, y, None)
                        continue
                    e = min(e, c)
                if port:
                    q = math.hypot(x + .5 - f.w / 2, (y + .5 - port) * .9)
                    if q < 7.4:
                        f.set(x, y, None)
                        continue
                    if q < 9.2:
                        f.set(x, y, T("char", .9))
                        continue
                    d -= max(0, 1.9 * (1 - (q - 9) / 11)) * (.5 + noise(x, y, 4, seed + 2))
                if e < 2:
                    m, d = "drab", .5 if e == 0 else .1
                elif e == 2:
                    d -= 1
                f.set(x, y, T(m, d))
    return Paint(fn)


def shield(t):
    """Three corrugated sheets bowed about the nozzle, on two stays."""
    w, h, y0, z0, W, q = 24, 42, RING, 15, 16, math.radians(35)
    port = h - (TY + 3 - y0)
    up = (0, 1, 0)
    C0 = (32, y0 + h / 2, z0)
    sheet(t, C0, (-1, 0, 0), up, w, h, corrugated(1, port), corrugated(9, port) + shade(0, 0, 40, 60, -.9))
    for sg in (1, -1):
        n = (sg * math.sin(q), 0, -math.cos(q))
        c = (32 + sg * (w / 2 + (W / 2 - .9) * math.cos(q)), y0 + h / 2, z0 + W / 2 * math.sin(q))
        sheet(t, c, _cross(up, n), up, W, h, corrugated(2 + sg, cut=-sg), corrugated(6 + sg, cut=sg) + shade(0, 0, 40, 60, -.9))
    for x in (23, 41):
        bar(t, (x, RING + 2, 30), (x, TY - 4, 17), fill("char", .6), 2)


def barrel(m):
    """Swivel ball, long tapered barrel, slotted nozzle sleeve, pilot burner over its lip."""
    g = m.part("barrel", parent="turret", anim=anim("swing", (32, TY, TZ), (1, 0, 0), "work", scale=4, offset=6, wave="tri"))
    A = lambda a, y=TY, x=32: (x, y, TZ - a)                # noqa: E731
    F, S = (0, 0, -1), (0, 0, 1)
    tube(g, [A(-5), A(0), A(5)], [5, 8, 5], cast(6))
    tube(g, [A(5), A(8)], 7.5, bolted("char", .7))
    disc(g, A(8), F, 7.5, fill("char", .9))
    tube(g, [A(7), A(46)], [5.5, 4], gunmetal(7, 20, 60))
    tube(g, [A(44), A(48), A(62)], [4, 7, 7], sleeve)
    tube(g, [A(62), A(65)], 8, lambda a, s: ("char", 1.3 if a < 1 else .5))
    disc(g, A(62), S, 8, fill("char", .6))
    disc(g, A(65), F, 8, rings((9, "char", .9), (6.8, "graphite", .6), (5.6, "ink", 0)))
    # pilot: a gas line along the top of the barrel to a burner hooked over the lip
    bar(g, A(9, TY + 9), A(62, TY + 11), fill("char", .9), 2)
    g.box((30, TY + 8, TZ - 67), (34, TY + 13, TZ - 60), fill("char", .8), only=(*FACES, "down"))
    fl = m.part("pilot", parent="barrel", anim=anim("slide", (0, 0, 0), (0, .8, -.6), "work", scale=1, rate=6, wave="tri"))
    d = _unit((0, .85, -.5))
    c = [k + 5 * q for k, q in zip((32, TY + 11, TZ - 65), d)]
    for t in ((1, 0, 0), _cross(d, (1, 0, 0))):
        sheet(fl, c, t, d, 4, 10, Paint(flame), Paint(flame), glow=True)


def flame(f):
    """A gas jet: pale at the burner, a ragged dark orange tip."""
    half = (0, .6, .6, 1, 1.6, 1.6, 2, 2, 2, 1)
    for y in range(f.h):
        for x in range(f.w):
            r = abs(x + .5 - f.w / 2)
            if r <= half[y] or y == 0 and x == 2:
                f.set(x, y, ("fire", max(1, min(4, round(4.7 - r * 1.1 - (9 - y) * .33))), 1))


def flamethrower():
    m = Model("flamethrower-turret", (2, 3), "none", res=32, contact=0, pose={"aim": .06, "work": 0})
    b = m.part("body")
    cross(b)
    main_pipe(b)
    supply(b)
    waterway(b)
    pedestal(b)
    turntable(m)
    barrel(m)
    return m


def models():
    return [flamethrower()]
