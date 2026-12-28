"""Turrets: drab guns on a jacked steel cross. A part called `turret` or `carriage` turns on `aim`."""
import math
import painters
from kit import anim, Model
from kit.paint import at, Paint
from painters import (
    _G, add, bolts, box, brushed, chequer, door, fill, frame, h01, hazard, hseam, light, louvre, noise, NOTHING, plate, pocket, recess, shade,
    slots, smudge, T, text, vseam)
from shapes import _cross, _dot, bar, boom, cone, FACES, handrail, hcyl, ladder_at, lamp, lug, pipe, ring_, round_cap, sheet, skid, strut, vcyl
from machines import pipes


# ==== gun-turret ==== from fp-gun-turret/turret.py
# Gun turret: a twin 25 mm light anti-aircraft gun on a ring mount. Two finned
# barrels, box magazines standing on the breeches, a faceted splinter shield open
# in the middle, all turning on a pedestal bolted to a steel cross with four jacks.
# A ready locker of loaded magazines on every side: the base has no front.

C = (32, 32)
D = fill("drab")
DK = fill("char", .2)
FLAT = ("north", "south", "east", "west")


def rounds(across=True, pitch=5, w=4):
    """A row of loaded magazines seen from above: steel lips, a brass round in each."""
    def fn(f):
        fill("ink", 0)(f)
        L, W = (f.w, f.h) if across else (f.h, f.w)
        for k in range((L + 1) // pitch):
            for a in range(w):
                for b in range(1, W - 1):
                    x, y = (k * pitch + a, b) if across else (b, k * pitch + a)
                    brass = 0 < a < w - 1 and (2 < b < W - 3 if W > 8 else 1 < b < W - 1)
                    f.set(x, y, T("yellow", 1.1 if a == 1 else .1) if brass else T("char", 1.4 if a == 0 else .5))
    return Paint(fn)


def cases(f):
    """Spent cases heaped in the bin, lying every way."""
    fill("ink", 1)(f)
    for y in range(f.h):
        for x in range(f.w):
            c = h01(x // 4, y // 2, 5)
            a = x % 4 if c > .4 else (x + 2) % 4
            f.set(x, y, T("yellow", (1 if c > .6 else .1) if a < 3 else -1) if y % 2 or c > .7 else T("yellow", -2.1))


def locker(b, side):
    """A steel locker of ready magazines, lid folded away, on two bearers."""
    lo, hi = {"south": ((20, 53), (44, 63)), "north": ((20, 1), (44, 11)), "east": ((53, 20), (63, 44)), "west": ((1, 20), (11, 44))}[side]
    ns = side in ("north", "south")
    face = D + frame("drab", .3, 1) + box(2, 3, 20, 5, "drab", -.9) + text("25", 4, 3) + box(-4, 3, 2, 4, "steel", 0) + shade(0, -2, 24, 2, -1.4)
    end = D + frame("drab", .3, 1) + box(None, 3, 4, 2, "ink")

    def well(f):
        inner = painters.Face(f.w - 4, f.h - 4, pal=f.pal)
        rounds(ns)(inner)
        frame("drab", .7, 2)(f)
        for j, row in enumerate(inner.px):
            f.px[2 + j][2:f.w - 2] = row
    b.box((lo[0], 1, lo[1]), (hi[0], 13, hi[1]), D, up=Paint(well), only=FACES,
          **{s: face if (s in ("north", "south")) == ns else end for s in FLAT})


def base(b):
    beam = DK + shade(0, 0, 80, 1, .9) + shade(0, 1, 80, 1, -1.2) + shade(0, -1, 80, 1, .5)
    top = fill("char", .5) + bolts(x=1, pitch=7) + bolts(x=-2, pitch=7)
    for k, a in enumerate((45, -45)):
        b.box((28, 5, -4), (36, 13 - k, 68), beam, up=top, only=FACES, rot=("y", a, (32, 5, 32)), solid=False)
    for x in (8, 56):
        for z in (8, 56):
            b.box((x - 6, 0, z - 6), (x + 6, 2, z + 6), fill("char", .3), up=fill("char", .7) + bolts(y=1, pitch=8) + bolts(y=-3, pitch=8), only=FACES)
            b.box((x - 2, 2, z - 2), (x + 2, 17, z + 2), fill("steel", -.8) + slots((.5, -1.2)), up=fill("steel", -.5), only=FACES)
            b.box((x - 4, 5, z - 4), (x + 4, 14, z + 4), D + hseam(2) + shade(0, -2, 8, 2, -.8), up=fill("drab", .6), only=FACES)
    for s in FLAT:
        locker(b, s)
    cone(b, C, 19, 14, 6, 19, D + bolts(y=-3, pitch=4) + bolts(y=1, pitch=4) + shade(0, -1, 20, 1, .5), n=8)
    b.box((23, 6, 23), (41, 19, 41), fill("char", -1), only=FLAT, solid=False).raw = True   # dark behind the joints
    vcyl(b, C, 17, 19, 24, fill("steel", -.4) + slots((.8, -1.6), "v"), fill("char", 0), n=8, rim=False)


def shield(t):
    def wing(i):
        q = D + frame("drab", .4, 1) + bolts(y=2, pitch=5) + bolts(y=-4, pitch=5) + shade(0, 13, 40, 1, -1.3) + shade(0, 14, 40, 1, .5)
        return q + (text("25", 8, 6) if i == 3 else text("2T", 7, 19))
    inside = fill("drab", -.6) + frame("drab", -.2, 1) + box(None, 8, 40, 2, "char", .3) + box(None, 20, 40, 2, "char", .3)
    cone(t, C, 25, 19, 27, 55, wing, n=8, inside=inside, only=(3, 5))
    cone(t, C, 25, 22, 27, 41, lambda i: D + frame("drab", .4, 1) + bolts(y=2, pitch=5) + bolts(y=-3, pitch=5), n=8, inside=inside, only=(4,))


def turret(m):
    t = m.part("turret", anim=anim("swing", (32, 0, 32), (0, -1, 0), "aim", scale=360))
    vcyl(t, C, 22, 24, 27, fill("char", .4) + shade(0, 0, 200, 1, .9), fill("char", .6) + chequer() + frame("drab", .3, 2), n=8, down=("char", -1))
    # cheeks and trunnions
    for x0, x1, o, bx in ((16, 20, "west", 14), (44, 48, "east", 48)):
        ch = D + bolts(x=1, pitch=5) + bolts(x=-2, pitch=5)
        t.box((x0, 27, 22), (x1, 39, 43), D, east=ch, west=ch, only=FACES)
        t.box((x0, 39, 25), (x1, 53, 39), D, east=ch, west=ch, only=FACES)
        lug(t, x0 + 1, 53, 36, "z", "drab", .6)
        hcyl(t, "x", (47, 32), 4, bx, bx + 2, lambda k: ("steel", -.3), (fill("steel", .3) + box(None, None, 2, 2, "char", 0),) * 2, n=8)
    shield(t)
    # spent-case bin behind, a counterweight as it fills
    t.box((21, 27, 45), (43, 38, 58), D + frame("drab", .3, 1) + vseam(6) + recess(8, 4, 4, 3), only=FACES, south=D + frame("drab", .3, 1) + louvre(4, 4, 14, 4, 2), up=Paint(lambda f: (cases(f), [f.set(x, y, T("drab", .9)) for y in range(f.h) for x in range(f.w) if min(x, y, f.w - 1 - x, f.h - 1 - y) < 1])))
    # ready rack one side, traverse motor the other
    t.box((47 + 1, 27, 25), (55, 37, 40), D + frame("drab", .3, 1) + hseam(4) + box(3, 3, 2, 3, "steel", -.4) + box(-3, 3, 2, 3, "steel", -.4), up=rounds(False), only=FACES)
    t.box((9, 27, 27), (16, 36, 40), DK + slots((.5, -1)), up=DK + bolts(y=1, pitch=4), only=FACES)
    # sight: a hooded lens looking over the shield
    t.box((13, 50, 26), (18, 56, 32), DK, only=FLAT)
    t.box((11, 56, 22), (20, 62, 34), D, up=fill("drab", .5) + bolts(y=1, pitch=6), north=fill("ink", 0) + frame("drab", .4, 1) + box(2, 2, 5, 2, "glass", 0) + box(3, 2, 2, 1, "glass", 2))
    return t


def guns(m):
    g = m.part("guns", parent="turret", anim=anim("swing", (32, 47, 32), (1, 0, 0), "aim", scale=0, offset=6))
    g.box((21, 39, 14), (43, 43, 42), DK + bolts(y=1, pitch=5))
    for x in (26, 38):
        side = fill("char", .7) + hseam(3) + box(4, 5, 9, 2, "ink") + bolts(y=1, pitch=6)
        g.box((x - 4, 43, 23), (x + 4, 52, 50), side, up=fill("char", 1) + vseam(1, -3) + box(2, 18, 4, 2, "steel", 0), south=fill("char", .3) + box(2, 2, 4, 4, "steel", .2))
        hcyl(g, "z", (47, x), 4, 5, 23, lambda k: ("char", .9 if k % 3 == 0 else -1.3 if k % 3 == 1 else -.2), (fill("char", .4), None), n=8)
        # the magazine, curved forward as the rounds taper
        mag = fill("char", .9) + shade(1, 0, 1, 40, -.9) + shade(-2, 0, 1, 40, -.9)
        flank = fill("char", .9) + slots((0, 0, -1.1, .5), "h")
        g.box((x - 3, 52, 28), (x + 3, 60, 38), mag, east=flank, west=flank, only=FLAT)
        with g.rotated("x", -12, (x, 60, 38)):
            g.box((x - 3, 60, 28), (x + 3, 68, 38), mag, east=flank, west=flank, only=FACES, up=D + frame("drab", .5, 1))
    r = m.part("barrels", parent="guns", anim=anim("slide", (0, 0, 0), (0, 0, 1), "work", scale=5, rate=4, wave="tri"))
    for x in (26, 38):
        hcyl(r, "z", (47, x), 2, -16, 8, lambda k: ("steel", -1), (None, None), n=8)
        hcyl(r, "z", (47, x), 3, -21, -16, lambda k: ("char", .9 if k in (0, 4) else -1.6 if k == 2 else -.2), (fill("char", .6) + box(None, None, 2, 2, "ink"), fill("char", 0)), n=8)


def gun_turret():
    m = Model("gun-turret", (2, 2), "none", res=32, contact=0, pose={"aim": .08, "work": 0})
    base(m.part("body"))
    turret(m)
    guns(m)
    return m


# ==== flamethrower-turret ==== from fp-flamethrower-turret/monitor.py
# Flamethrower turret: a refinery fire monitor on its supply skid.
#
# The oil main (the approved 20 px pipe) runs straight through the rear tile, so
# turrets chain side to side. A pressure vessel stands astride it on two yokes; one
# waterway of one bore leaves the vessel, drops through a stop valve, enters the
# pedestal, climbs the swan neck on the turntable and runs out along the barrel. A
# corrugated heat shield stands between the nozzle and all of that. The pedestal is
# bolted to the gun turret's jacked steel cross. Front is north.

Z = 80                                                      # the main's centre line, z
C_FLAME = (32, 32)                                                # slewing axis
VY, VR, BORE = 38, 12, 5                                    # vessel height and radius, the waterway's radius
TY, TZ = 59, 37                                             # the barrel's trunnion
D_FLAME, DK_FLAME = fill("drab"), fill("char", .2)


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
    beam = DK_FLAME + shade(0, 0, 80, 1, .9) + shade(0, 1, 80, 1, -1.2) + shade(0, -1, 80, 1, .5)
    top = fill("char", .5) + bolts(x=1, pitch=7) + bolts(x=-2, pitch=7)
    for k, a in enumerate((45, -45)):
        b.box((28, 5, -4), (36, 13 - k, 68), beam, up=top, only=FACES, rot=("y", a, (32, 5, 32)), solid=False)
    for x in (8, 56):
        for z in (8, 56):
            b.box((x - 6, 0, z - 6), (x + 6, 2, z + 6), fill("char", .3), up=fill("char", .7) + bolts(y=1, pitch=8) + bolts(y=-3, pitch=8), only=FACES)
            b.box((x - 2, 2, z - 2), (x + 2, 17, z + 2), fill("steel", -.8) + slots((.5, -1.2)), up=fill("steel", -.5), only=FACES)
            b.box((x - 4, 5, z - 4), (x + 4, 14, z + 4), D_FLAME + hseam(2) + shade(0, -2, 8, 2, -.8), up=fill("drab", .6), only=FACES)


def main_pipe(b):
    """The oil main, right through, with half a clamp at each side to meet its neighbour's."""
    tone = pipes.welded("", 6, band=False)
    for k in range(-pipes.UNDER, pipes.UNDER + 1):
        pipes.facet(b, (32, pipes.CY, Z), (0, 0, 1), math.tau * k / 16, pipes.R, 4, 60, tone)
    b.box((2, 4, Z - 8), (62, 20, Z + 8), None)
    pipes.clamp(b, "x", 0, 3, (-1, 1), (4, 3), Z)
    pipes.clamp(b, "x", 61, 64, (-1,), (4, 3), Z)
    mouth = round_cap(fill("char", .6) + pipes.round_disc(10, "rubber", 0) + pipes.round_disc(8.6, "ink", 0), pipes.RC + .25, 12)
    b.box((62, pipes.LOW, Z - 12), (63, 24, Z + 12), None, east=pipes.upper(mouth), solid=False).facet = "lrtb"


def supply(b):
    """Skid, yokes and the vessel astride the main."""
    web = DK_FLAME + shade(0, 0, 96, 1, .9) + shade(0, 1, 96, 1, -1.2) + shade(0, -1, 96, 1, .5)
    for x in (13, 45):
        b.box((x, 0, 46), (x + 6, 8, 91), web, up=fill("char", .5), only=FACES)
        yoke = DK_FLAME + shade(0, 0, 40, 2, -.8) + bolts(y=-3, pitch=4, start=1)
        b.box((x, 8, 68), (x + 6, 34, 92), yoke, up=DK_FLAME, only=FACES)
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
    vcyl(t, C_FLAME, 17, RING, y, fill("char", .4) + shade(0, 0, 200, 1, .9), fill("char", .6) + chequer() + frame("drab", .3, 2), n=8, down=("char", -1))
    neck(t)
    shield_flame(t)
    # traverse motor on the east, the pilot's gas bottle on the west
    t.box((41, y, 27), (48, y + 8, 41), DK_FLAME + slots((.5, -1)), up=DK_FLAME + bolts(y=1, pitch=4), only=FACES)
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


def shield_flame(t):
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


# ==== artillery-turret ==== from fp-artillery-turret/howitzer.py
# Artillery turret: a railway gun put down on a platform. One big built-up gun
# lies in a cradle between two deep plate girders; the whole carriage turns on a
# ring rail bolted together from sections, held level by four jacked legs. A shell
# lies ready on a roller tray at the middle of every side (the base has no front),
# and the davit at the tail lifts them to the breech.

NAME = "artillery-turret"
C_ARTILLERY = (48, 48)
AX, TZ_ARTILLERY = 66, 44                               # the trunnion: height, and place along the carriage
ELEV = 32


# ---- the shell ---------------------------------------------------------------------
def shell(b, axis, c, a0, nose=1, under=False):
    """A shell lying along an axis: base, copper driving band, painted body, bare
    fuze. 26 long, 8 across; the nose points up the axis (nose 1) or down it."""
    def lay(z0, z1, r, tone):
        lo, hi = (a0 + z0, a0 + z1) if nose > 0 else (a0 + 26 - z1, a0 + 26 - z0)
        hcyl(b, axis, c, r, lo, hi, lambda a: tone(z0 + a if nose > 0 else z1 - 1 - a), n=8, under=under)
        if r <= 4:
            b.boxes.pop()                     # the dark core; the next length covers the joint
    lay(0, 17, 4, lambda a: ("copper", 1.2 if a == 4 else .3) if 3 <= a < 6 else ("steel", -.6) if a < 1 else ("safety", .2) if 14 <= a < 16 else ("graphite", 2))
    lay(17, 22, 3, lambda a: ("graphite", 2.1))
    lay(22, 26, 2, lambda a: ("steel", .8 if a < 25 else 0))
    back, front = {"x": ("west", "east"), "z": ("north", "south")}[axis][::nose]
    y, q = c
    for z, r, d, p in ((0, 4, back, fill("steel", -.4) + box(None, None, 2, 2, "char", 0)), (16, 4, front, fill("graphite", 1)), (21, 3, front, fill("graphite", 1)), (25, 2, front, fill("steel", .4))):
        k = a0 + z if nose > 0 else a0 + 25 - z
        lo, hi = ((k, y - r, q - r), (k + 1, y + r, q + r)) if axis == "x" else ((q - r, y - r, k), (q + r, y + r, k + 1))
        b.box(lo, hi, None, solid=False, **{d: round_cap(p, r + .2, 8)}).facet = "lrtb"


# ---- what stands still ---------------------------------------------------------------
def ring(f):
    """The ring girder unrolled: flanges, eight bolted splices, a shell door behind each tray."""
    fill("char", 0)(f)
    for x in range(f.w):
        for y, d in ((0, 1.2), (1, .6), (2, -1.5), (f.h - 1, .3), (f.h - 2, .7), (f.h - 3, -1)):
            add(f, x, y, d)
    for k in range(8):
        X = 16 + 32 * k
        f.rect(X - 5, 2, 10, f.h - 4, T("drab", .2))
        for y in range(2, f.h - 2):
            add(f, X - 1, y, -1.8), add(f, X, y, .5), add(f, X - 5, y, .5), add(f, X + 4, y, -.6)
            if y % 3 == 0:
                add(f, X - 4, y, 1.2), add(f, X + 3, y, 1.2)
    for k in range(4):
        X = 64 * k
        for i in range(-9, 9):
            for y in range(3, f.h - 2):
                x = (X + i) % f.w
                f.set(x, y, T("ink", 0) if abs(i + .5) < 7 else T("safety", .2) if (y + i) // 3 % 2 else T("ink", 1))


def reach(f, x, y, n=16):
    """How far out a texel lies, measured as the sixteen-sided ring is."""
    a, b = x + .5 - f.w / 2, y + .5 - f.h / 2
    return max(a * math.sin(math.tau * k / n) + b * math.cos(math.tau * k / n) for k in range(n))


def bed(f):
    """Seen from above round the turntable: the rail, bright where the rollers run."""
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            r = reach(f, x, y)
            f.set(x, y, T("char", .9) if r > c - 1.3 else T("char", -.6) if r > c - 2.3 else T("steel", 1) if r > c - 4 else T("ink", 0))


def tray(b, side):
    """A roller tray at the middle of a side with one shell on it. Shells go in here."""
    lo, hi = {"south": ((31, 87), (65, 96)), "north": ((31, 0), (65, 9)), "east": ((87, 31), (96, 65)), "west": ((0, 31), (9, 65))}[side]
    ns = side in ("north", "south")
    face = D + frame("drab", .4, 1) + box(4, 2, 14, 4, "ink") + text("", 0, 0) + box(-9, 2, 5, 4, "char", 0) + light(-7, 3, 2, 1, "amber", 0) + shade(0, -1, 40, 1, -1)
    top = fill("ink", 1) + Paint(lambda f: [f.set(x, y, T("steel", (.6, -.5)[(x if ns else y) % 4])) for y in range(f.h) for x in range(f.w) if (x if ns else y) % 4 < 2] and None)
    b.box((lo[0], 0, lo[1]), (hi[0], 8, hi[1]), D, up=top, only=("up", *FLAT), **{s: face if (s in ("north", "south")) == ns else D for s in FLAT})
    for a in (0, 32):                                         # end chocks
        c0 = (lo[0] + a, 8, lo[1]) if ns else (lo[0], 8, lo[1] + a)
        c1 = (lo[0] + a + 2, 13, hi[1]) if ns else (hi[0], 13, lo[1] + a + 2)
        b.box(c0, c1, D, up=fill("drab", .7), only=FACES)
    mid = {"south": 92, "north": 4, "east": 92, "west": 4}[side]
    shell(b, "x" if ns else "z", (12, mid), 35, 1 if side in ("south", "west") else -1)


def base_artillery(b):
    beam = DK + shade(0, 0, 200, 1, .9) + shade(0, 1, 200, 1, -1.2) + shade(0, -1, 200, 1, .5)
    for k, a in enumerate((45, -45)):
        b.box((42, 4, -8), (54, 15 - k, 104), beam, up=fill("char", .5) + bolts(x=1, pitch=7) + bolts(x=-2, pitch=7), only=FACES, rot=("y", a, (48, 4, 48)), solid=False)
    for x in (8, 88):
        for z in (8, 88):
            b.box((x - 8, 0, z - 8), (x + 8, 3, z + 8), fill("char", .3), up=fill("char", .7) + bolts(y=1, pitch=6) + bolts(y=-3, pitch=6), only=FACES)
            s = D + hseam(3) + bolts(y=1, pitch=3) + shade(0, -3, 20, 3, -.8)
            b.box((x - 5, 3, z - 5), (x + 5, 20, z + 5), s, up=fill("drab", .6) + box(None, None, 6, 6, "ink"), only=FACES)
            b.box((x - 2, 20, z - 2), (x + 2, 25, z + 2), fill("steel", 0) + slots((.6, -1.2)), up=fill("steel", .8), only=FACES)
    b.box((20, 0, 20), (76, 5, 76), fill("ink", 0), only=FLAT).raw = True      # the dark under the ring
    vcyl(b, C_ARTILLERY, 40, 4, 18, Paint(ring), Paint(bed), rim=False)
    for s in FLAT:
        tray(b, s)


# ---- the carriage --------------------------------------------------------------------
def inside(z, y):
    lim = 41 + (z - 13) * 34 / 21 if z < 34 else 75 if z < 54 else 75 - (z - 54) * 34 / 35
    return y < lim


def web(east, d=0, mark=None):
    """One girder's plate, 76 by 48, cut to its outline; stiffeners, rivets, stencils."""
    def fn(f):
        (fill("drab", d) + (mark or NOTHING))(f)
        for i in range(f.w):
            z = 13 + (f.w - 1 - i if east else i) + .5
            for j in range(f.h):
                y = 75 - j - .5
                if not inside(z, y):
                    f.set(i, j, None)
                    continue
                k = int(z) % 15
                if k == 9:
                    add(f, i, j, .9)
                elif k == 10:
                    add(f, i, j, .3)
                elif k == (11 if not east else 8):
                    add(f, i, j, -1.3)
                elif k in (7, 12) and j % 4 == 1:
                    add(f, i, j, .9)
    return Paint(fn)


def girder(t, x, out):
    """A fish-bellied plate girder, 7 across the flanges."""
    e = out == "east"
    marks = NOTHING if e else text("64T", 57, 38)
    sides = {out: web(e, 0, marks), "west" if e else "east": web(not e, -1)}
    t.box((x + 2, 27, 13), (x + 5, 75, 89), None, solid=False, **sides).facet = "lrtb"
    fl = fill("drab", .4) + bolts(x=1, pitch=4) + bolts(x=-2, pitch=4)
    ed = fill("drab", .5)
    t.box((x, 27, 13), (x + 7, 31, 89), ed, up=fl, only=("up", "east", "west"))
    for a, b in (((41, 14), (75, 35)), ((41, 88), (75, 53))):
        strut(t, "x", (x, x + 7), a, b, ed, 3).paint.update(north=fl, south=fl, down=None, up=None)
    t.box((x - 1, 74, 33), (x + 8, 77, 55), ed, up=fl, only=FACES)
    t.box((x - 1, 27, 11), (x + 8, 42, 14), ed, north=fl, only=FACES), t.box((x - 1, 27, 87), (x + 8, 42, 90), ed, south=fl + hazard(0, -1, 9, 6), only=FACES)
    lug(t, x + 2, 77, 44, "z", "char", 1)
    # trunnion: a bearing let into the girder, its cap bolted down
    b0, b1 = (x + 4, x + 11) if e else (x - 4, x + 3)
    cap = fill("char", .6) + box(None, None, 6, 6, "steel", .4) + box(None, None, 2, 2, "ink")
    hcyl(t, "x", (AX, TZ_ARTILLERY), 7, b0, b1, lambda k: ("char", .7), (None, cap) if e else (cap, None), n=8)


def slit(x, y, w):
    """Vision blocks behind an armoured visor: a hood, a dark slot, dim lit glass."""
    def fn(f):
        X = x
        for i in range(X - 1, X + w + 1):
            f.set(i, y - 2, T("drab", 1.2)), f.set(i, y - 1, T("drab", .5)), f.set(i, y + 4, T("drab", .9))
            for j in range(4):
                f.set(i, y + j, T("ink", 0))
        for i in range(X, X + w):
            if (i - X) % 6 != 5:
                f.set(i, y + 1, ("cold", 2, 1)), f.set(i, y + 2, ("cold", 4 if (i - X) % 6 == 1 else 3, 1))
    return Paint(fn)


def deck(f):
    (fill("char", .5) + chequer())(f)
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            if reach(f, x, y) > c - 2:
                f.set(x, y, T("drab", .8))


def race(f):
    """The turntable's edge: rollers in a dark race under the deck's drab rim."""
    for x in range(f.w):
        for y in range(f.h):
            f.set(x, y, T("drab", .3 + (.6 if y == 0 else -1.2 if y == 3 else 0)) if y < 4
                  else T("steel", (.2, 1, .2, -.8)[x % 7]) if x % 7 < 4 else T("ink", 0))


def carriage(m):
    t = m.part("carriage", anim=anim("swing", (48, 0, 48), (0, -1, 0), "aim", scale=360))
    vcyl(t, C_ARTILLERY, 35, 18, 27, Paint(race), Paint(deck), rim=False)
    girder(t, 27, "west"), girder(t, 62, "east")
    t.box((34, 27, 14), (62, 38, 19), D + frame("drab", .3, 1) + bolts(y=2, pitch=5), only=("north", "south", "up"))
    t.box((34, 27, 83), (62, 39, 89), D, up=fill("drab", .5) + bolts(y=1, pitch=6), only=("north", "south", "up"), south=D + bolts(y=1, pitch=5) + hazard(0, -1, 28, 6))
    # the elevating ram, under the cradle's nose
    vcyl(t, (48, 24), 5, 27, 50, D + hseam(3, 18) + bolts(y=1, pitch=3), fill("char", .6), n=8, rim=False)
    vcyl(t, (48, 24), 2, 50, 68, fill("stainless", .8), None, n=8)
    # layer's cab one side: sealed, a lit slit, a hooded sight on its roof
    k = D + bolts(y=1, pitch=5) + shade(0, 4, 40, 1, -.8)
    b = t.box((69, 27, 32), (83, 58, 58), k, only=FACES, up=fill("drab", .5) + frame("drab", .9, 1) + recess(3, 10, 8, 12, None, -.6),
              east=k + slit(4, 8, 17) + text("F2", 4, 20) + door(-13, 5, 11, 25) + slit(16, 8, 5), north=k + slit(2, 8, 11),
              south=k + louvre(2, 14, 10, 12) + light(-4, 3, 2, 1, "amber", 0))
    t.box((73, 58, 36), (79, 65, 44), DK, up=fill("char", .8), north=fill("ink", 0) + frame("char", .8, 1) + light(2, 2, 2, 2, "cold", 4), only=FACES)
    t.box((74, 58, 52), (78, 60, 56), fill("char", .6), only=FACES)
    lamp(t, (75, 60, 53), (77, 63, 55), "amber", 0)
    # power pack the other side: pump, radiator, hoses to the ram
    q = D + frame("drab", .3, 1)
    t.box((13, 27, 34), (27, 47, 62), q, west=q + louvre(3, 4, 12, 12) + recess(17, 4, 8, 12, None, -.3), south=q + plate(3, 4), up=fill("char", 0) + frame("drab", .6, 2), only=FACES)
    pipe(t, [(22, 48, 36), (22, 48, 24), (22, 33, 24), (31, 33, 24)], 2, "rubber", 1.2)
    # the davit on the tail
    t.box((62, 27, 72), (75, 33, 84), DK + bolts(y=1, pitch=5), up=fill("char", .6), only=FACES)
    t.box((69, 33, 75), (74, 92, 80), D + hseam(20, 40) + frame("drab", .3, 1), up=fill("drab", .8), only=FACES)
    with t.rotated("y", 30, (71.5, 86, 77.5)):
        t.box((40, 85, 75), (69, 90, 80), D + bolts(y=1, pitch=5) + hazard(0, 0, 4, 5, 2), up=fill("drab", .7), only=("up", "down", "north", "south", "west"))
        t.box((44, 81, 74), (51, 87, 81), fill("char", .6), only=FACES)
    bar(t, (71, 62, 77), (56, 85, 86), fill("steel", 0), 2)
    t.box((50, 71, 89), (51, 82, 90), None, only=FLAT, side=Paint(lambda f: [f.set(0, y, T("steel", .8 if y % 2 else -1)) for y in range(f.h)] and None))
    shell(t, "x", (67, 89), 38, under=True)
    return t


# ---- the gun -----------------------------------------------------------------------
def gun(m):
    g = m.part("cradle", parent="carriage", anim=anim("swing", (48, AX, TZ_ARTILLERY), (1, 0, 0), "aim", scale=0, offset=ELEV))
    side = D + hseam(3) + bolts(y=1, pitch=5) + bolts(y=-3, pitch=5) + shade(0, -2, 60, 2, -.9)
    g.box((36, 53, 12), (60, 66, 60), side, up=fill("ink", 1) + frame("drab", .7, 2), east=side + text("380", -16, 5), west=side + text("380", 6, 5), down=fill("drab", -1), north=D + frame("drab", .4, 1), south=D + frame("drab", .3, 1))
    for x in (42, 54):                                        # recuperators over the gun
        hcyl(g, "z", (81, x), 4, 8, 58, lambda k: ("char", .9) if k in (2, 3, 46, 47) else ("drab", .3), (fill("char", .5) + box(None, None, 2, 2, "steel", 1), fill("char", .3) + box(None, None, 2, 2, "steel", 1)), n=8)
    for z in (13, 50):                                        # the yokes that hold them
        g.box((36, 66, z), (60, 79, z + 5), D + bolts(y=1, pitch=4), only=FACES)
    r = m.part("barrel", parent="cradle", anim=anim("slide", (0, 0, 0), (0, 0, 1), "work", scale=9, rate=4, wave="tri"))
    c = (AX, 48)
    hcyl(r, "z", c, 10, -2, 62, lambda k: ("char", 1 if k < 2 else -1 if k == 2 else .5) if k < 5 else ("steel", 1.1 if k < 14 else -.4), (fill("char", .4), None), n=16)
    r.boxes.pop()
    hcyl(r, "z", c, 7, -74, -2, lambda k: ("char", 1.5 if k in (22, 23, 46, 47, 68, 69) else -.9 if k in (24, 48, 70) else .6) if k > 16 else ("steel", -1.4), n=8)
    # muzzle brake: a forged block with two gas ports right through each side, the tube showing inside
    def port(f):
        (fill("char", .7) + shade(0, 0, 30, 1, .8) + shade(0, -1, 30, 1, -.8))(f)
        for x in (3, 11):
            f.rect(x, 3, 5, f.h - 6, None)
            for j in range(3, f.h - 3):
                add(f, x - 1, j, .7), add(f, x + 5, j, -.7)
    cheek = Paint(port)
    vents = fill("char", 1) + shade(3, 0, 16, 40, -.4) + box(5, 3, 12, 2, "ink") + box(5, 11, 12, 2, "ink")
    r.box((37, 58, -75), (59, 74, -57), cheek, up=vents, down=fill("char", -.4), north=fill("char", 1.1) + frame("char", 1.5, 1), south=fill("char", .2), only=("up", "down", *FLAT), solid=False)
    r.box((41, 59, -76), (55, 73, -75), None, solid=False, north=round_cap(fill("steel", .4), 6.6, 8) + Paint(lambda f: [f.set(x, y, T("ink", 0)) for y in range(f.h) for x in range(f.w) if math.hypot(x + .5 - f.w / 2, y + .5 - f.h / 2) < 4.4] and None)).facet = "lrtb"
    for lo, hi, d in (((37, 59, -74), (59, 60, -58), "up"), ((37, 72, -74), (59, 73, -58), "down"), ((37, 58, -74), (59, 74, -73), "south"), ((37, 58, -59), (59, 74, -58), "north")):
        r.box(lo, hi, fill("ink", 0) if d in ("up", "down") else fill("char", -1.6), only=(d,), solid=False).raw = True      # the chamber the ports open into
    # breech ring and its sliding block
    e = fill("char", .3) + frame("char", .8, 1)
    r.box((36, 54, 62), (60, 78, 80), e + bolts(y=2, pitch=5) + vseam(6), up=fill("char", .7) + hseam(5) + bolts(y=2, pitch=5),
          south=e + box(None, None, 14, 14, "steel", -.2) + frame("char", .8, 1) + box(None, None, 8, 8, "steel", .8) + box(None, None, 3, 3, "ink") + box(3, 3, 2, 18, "steel", .5))
    r.box((60, 62, 66), (66, 70, 76), fill("steel", 0) + hseam(3), only=FACES)
    return g


def artillery():
    m = Model(NAME, (3, 3), "none", res=32, contact=0, pose={"aim": .08, "work": 0})
    base_artillery(m.part("body"))
    carriage(m)
    gun(m)
    for p in m.parts[1:]:
        for q in p.boxes:
            q.clean = True
    return m


# ==== rocket-turret ==== from fp-rocket-turret/launcher.py
# Rocket turret: a ship's box launcher on a pedestal. Twelve launch tubes bound
# into one tilted box, carried on an A-frame yoke that turns right round. The pedestal
# stands on four sloping outriggers and jacks; on every side a loading trough holds
# the next rocket, so the base has no front.

C_ROCKET = (48, 48)
D_ROCKET = fill("drab", -.2)
G = fill("graphite", 1.1)
DK_ROCKET = fill("char", -.2)
P = (48, 63, 52)                                  # the trunnion
TILT = 28
TX, TY_ROCKET = (30, 42, 54, 66), (56, 68, 80)           # the tubes, in the launcher's own level frame


# ---- the base ----------------------------------------------------------------------
def turned(side):
    """A box placed on the south side, carried round to `side`; faces are named out, in, left, right, up."""
    def fn(b, lo, hi, paint, only=("up", "out", "in", "left", "right"), **over):
        (u0, y0, v0), (u1, y1, v1) = lo, hi
        l, h, names = {"south": ((u0, v0), (u1, v1), dict(out="south", left="west", right="east", **{"in": "north"})),
                       "north": ((96 - u1, 96 - v1), (96 - u0, 96 - v0), dict(out="north", left="east", right="west", **{"in": "south"})),
                       "east": ((v0, 96 - u1), (v1, 96 - u0), dict(out="east", left="south", right="north", **{"in": "west"})),
                       "west": ((96 - v1, u0), (96 - v0, u1), dict(out="west", left="north", right="south", **{"in": "east"}))}[side]
        names["up"] = "up"
        return b.box((l[0], y0, l[1]), (h[0], y1, h[1]), paint, only=tuple(names[o] for o in only), **{names[k]: v for k, v in over.items()})
    return fn


def skin(k):
    """A rocket along its length, k px from the tail: olive motor, pale warhead, one yellow band."""
    return ("drab", .9) if k < 11 else ("safety", 0) if k < 13 else ("white", -.7)
TROUGH = ("up", "out", "left", "right")


def loader(b, side):
    """A trough at the foot of the pedestal: the next rocket lies on rollers before a shuttered port."""
    q = turned(side)
    face = D_ROCKET + shade(0, 0, 40, 1, .5) + text("LOAD", 13, 3) + pocket(3, -11, y=5, h=3, w=8)
    rollers = G + Paint(lambda f: [add(f, x, y, -1.6 if (x if f.w > f.h else y) % 4 == 3 else .7 if (x if f.w > f.h else y) % 4 == 0 else 0) for y in range(f.h) for x in range(f.w)] and None)
    q(b, (28, 2, 77), (68, 12, 94), D_ROCKET, out=face, up=rollers, only=TROUGH)
    for u in (28, 65):
        q(b, (u, 12, 77), (u + 3, 21, 94), D_ROCKET + bolts(y=1, pitch=5) + hseam(4), up=fill("drab", .8), only=TROUGH)
    port = D_ROCKET + frame("drab", .5, 2) + Paint(lambda f: [f.rect(2, 4 + j, f.w - 4, 1, T("graphite", (1.6, .4, -1)[j % 3])) for j in range(f.h - 4)] and None) + light(None, 2, 20, 1, "cold", 5)
    q(b, (32, 12, 71), (64, 26, 77), D_ROCKET, out=port, up=fill("drab", .6) + bolts(y=1, pitch=6), only=TROUGH)
    ax, end = ("x", (15, 86)) if side == "south" else ("x", (15, 10)) if side == "north" else ("z", (15, 86)) if side == "east" else ("z", (15, 10))
    nose = fill("white", -1.3)
    rev = side in ("north", "east")               # tail to the left as you face it
    a0 = 34
    L = 21
    s0, s1 = (96 - a0 - L, 96 - a0) if rev else (a0, a0 + L)
    n = len(b.boxes)
    hcyl(b, ax, end, 4, s0, s1, (lambda k: skin(L - 1 - k)) if rev else skin, (nose, None) if rev else (None, nose), under=False)
    b.boxes[n:] = [x for x in b.boxes[n:] if not getattr(x, "raw", False)]     # four px across closes without its dark core
    q(b, (55, 12, 83), (59, 18, 89), fill("white", -.9), only=("up", "out", "in", "right"))      # the nose
    q(b, (59, 13, 84), (63, 17, 88), fill("char", .9), only=("up", "out", "in", "right"))
    q(b, (33, 14, 80), (39, 16, 92), fill("drab", .4), only=("up", "out", "in", "left"))       # fins
    q(b, (33, 12, 85), (39, 21, 87), fill("drab", .7), only=("up", "out", "in", "left"))


def base_rocket(b):
    arm = G + shade(0, 0, 1, 80, .7) + shade(-1, 0, 1, 80, .7)
    flank = G + shade(0, 0, 1, 80, .8) + shade(-1, 0, 1, 80, -.8) + bolts(x=2, pitch=7) + bolts(x=-3, pitch=7)
    for sx in (-1, 1):
        for sz in (-1, 1):
            boom(b, (48 + 14 * sx, 22, 48 + 14 * sz), (48 + 38 * sx, 11, 48 + 38 * sz), 11, 9, arm, flank)
            x, z = 48 + 38 * sx, 48 + 38 * sz
            b.box((x - 8, 0, z - 8), (x + 8, 3, z + 8), G, up=fill("graphite", 1.7) + bolts(y=1, pitch=12) + bolts(y=-3, pitch=12), only=FACES)
            b.box((x - 3, 3, z - 3), (x + 3, 7, z + 3), brushed(-.6), only=FLAT)
            b.box((x - 6, 7, z - 6), (x + 6, 19, z + 6), D_ROCKET + hseam(3) + shade(0, -1, 12, 1, -.8) + bolts(y=1, pitch=8) + louvre(3, 6, 6, 3), up=fill("drab", .6) + box(None, None, 6, 6, "graphite", .4) + box(None, None, 4, 4, "stainless", -.4), only=FACES)
    cone(b, C_ROCKET, 25, 25, 3, 20, D_ROCKET + hseam(3) + bolts(y=1, pitch=5), n=8)
    cone(b, C_ROCKET, 25, 18.6, 20, 26, D_ROCKET + shade(0, 0, 40, 1, .5) + bolts(y=2, pitch=5), n=8)
    cone(b, C_ROCKET, 19, 19, 26, 30, fill("stainless", -.7) + slots((.8, -1.8), "v"), n=8)
    for s in FLAT:
        loader(b, s)


# ---- what turns ---------------------------------------------------------------------
def deck_rocket(t):
    side = D_ROCKET + shade(0, 0, 80, 1, .6) + hseam(-2) + bolts(y=1, pitch=6)
    t.box((13, 30, 26), (83, 36, 72), D_ROCKET, side=side, up=fill("graphite", 1.3) + chequer() + frame("drab", .4, 3), down=fill("graphite", -.5))
    # blast apron: a scorched lip that turns the exhaust up, off the troughs below
    from shapes import sheet
    import math
    a = math.radians(58)
    burnt = fill("steel", -1) + Paint(lambda f: [add(f, x, y, -1.9 * h01(x // 2, y // 5, 6) * (1 - .4 * y / f.h)) for y in range(f.h) for x in range(f.w)] and None)
    sheet(t, (48, 36, 78), (1, 0, 0), (0, math.cos(a), math.sin(a)), 56, 16, D_ROCKET + vseam(13, 27, 41) + shade(0, 0, 80, 1, .6), burnt + shade(0, 0, 80, 1, 1.5))
    def wing(west):                                # side cheeks of the scoop, cut along the apron
        return burnt + Paint(lambda f: [f.set(x, y, None) for y in range(f.h) for x in range(f.w) if 41 - y < 32.4 + .62 * (x if west else f.w - 1 - x)] and None)
    for x in (20, 75):
        t.box((x, 31, 72), (x + 1, 41, 86), None, west=wing(True), east=wing(False), solid=False)
    # yoke: an A-frame each side up to the trunnion
    leg = D_ROCKET + shade(0, 0, 1, 80, .6) + shade(-1, 0, 1, 80, -.7) + bolts(x=2, pitch=8) + bolts(x=-3, pitch=8)
    for x in (18, 78):
        for z in (34, 68):
            boom(t, (x, 65, 52 + (z - 51) * .12), (x, 34, z), 8, 9, leg, leg)
        hcyl(t, "x", (63, 52), 10, x - 5, x + 4, lambda k: ("drab", .5 if k in (0, 8) else -.2), (cap(), None) if x < 48 else (None, cap()), n=8)
    # drive cabinet under the box
    t.box((34, 36, 29), (62, 47, 43), G, north=G + frame("graphite", 1.8, 1) + box(3, 3, 9, 5, "cold", 1) + light(4, 4, 7, 1, "cold", 5) + light(4, 6, 4, 1, "cold", 4) + louvre(15, 3, 10, 6), only=("up", "north", "east", "west"))
    # elevating rams
    for x in (28, 68):
        boom(t, (x, 50, 34), (x, 35, 42), 6, 6, fill("drab", -.2) + shade(0, 0, 80, 2, 1))
        boom(t, (x, 61, 28), (x, 49, 34), 3, 3, brushed(1))
    # sighting head
    t.box((82, 68, 47), (86, 74, 53), G, only=("north", "south", "east"))
    t.box((79, 74, 43), (89, 84, 56), D_ROCKET, up=fill("drab", .7) + bolts(y=1, pitch=7), north=fill("ink", 0) + frame("drab", .6, 1) + box(2, 2, 4, 5, "glass", 1) + box(3, 3, 1, 2, "glass", 4) + light(-3, 3, 1, 2, "cold", 5),
          east=D_ROCKET + louvre(4, 3, 6, 4, 2))


def cap():
    return D_ROCKET + Paint(lambda f: [f.set(x, y, T("char", .3 if (x + y) % 2 else -.4)) for y in range(f.h) for x in range(f.w) if (x + .5 - f.w / 2) ** 2 + (y + .5 - f.h / 2) ** 2 < 22] and None) + box(None, None, 3, 3, "stainless", .6)
NOSE = ("north", "up", "down", "east", "west")


def mouth(f):
    """A tube end-on: lit lip, black bore, the shoulder of the rocket inside."""
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            r = max(abs(x + .5 - c), abs(y + .5 - c), (abs(x + .5 - c) + abs(y + .5 - c)) * .7072)
            f.set(x, y, T("char", 1.6) if r > c - 1.1 else T("ink", 0) if r > c - 2.1 else T("white", -.4 if y < c else -1.5))


def tail(f):
    """The blast end: twelve nozzles in a scorched plate."""
    fill("steel", -1.2)(f)
    for cx in (7, 19, 31, 43):
        for cy in (7, 19, 31):
            for y in range(-6, 6):
                for x in range(-6, 6):
                    r = max(abs(x + .5), abs(y + .5), (abs(x + .5) + abs(y + .5)) * .7072)
                    if r < 5:
                        f.set(cx + x, cy + y, T("steel", .4 - .8 * (y > 0)) if r > 4 else T("ink", 1 if r > 2.8 else 0) if r > 2 else T("char", -.6))
                    elif r < 6.4:
                        add(f, cx + x, cy + y, -1.2 * h01(cx + x, cy + y, 4))


def launcher(m):
    p = m.part("launcher", parent="turret", anim=anim("swing", P, (1, 0, 0), "aim", scale=0, offset=TILT))
    # twelve tubes, seen between the front frame and the armoured casing
    p.box((28, 54, 22), (68, 82, 38), fill("ink", 0), only=("up", "down", "east", "west"), solid=False)
    ring = lambda k: ("char", 1.2 if k in (1, 2) else 1.6 if k == 0 else 2.2 if k == 16 else .7)      # noqa: E731
    for y in TY_ROCKET:
        for x in TX:
            hcyl(p, "z", (y, x), 5, 13, 38, ring, (None, None), n=8)
            q = p.box((x - 5, y - 5, 13), (x + 5, y + 5, 14), None, north=round_cap(Paint(mouth), 5, 8), solid=False)
            q.facet = "lrtb"
            p.box((x - 2, y - 2, 9), (x + 2, y + 2, 13), fill("white", -.3), up=fill("white", .3), down=fill("white", -1.6), north=fill("white", .4), only=NOSE, solid=False)
            p.box((x - 1, y - 1, 7), (x + 1, y + 1, 9), fill("white", -.6), up=fill("white", .3), down=fill("white", -1.8), north=fill("white", -1), only=NOSE, solid=False)
    fr = D_ROCKET + bolts(y=1, pitch=6)
    p.box((23, 49, 17), (73, 87, 22), D_ROCKET, side=D_ROCKET + shade(0, 0, 1, 80, .4), up=D_ROCKET + hseam(1), north=D_ROCKET, south=D_ROCKET)
    # the casing
    side = D_ROCKET + frame("drab", .3, 1) + hseam(13) + bolts(y=2, pitch=6) + bolts(y=-3, pitch=6)
    warn = Paint(lambda f: hazard(0, 0, f.w, 4)(f))
    p.box((22, 48, 38), (74, 88, 78), D_ROCKET, east=side + hazard(0, 0, 4, 40) + text("12", 6, 5) + text("4.2T", 17, 5) + at(6, 17, 9, 7, Paint(state)) + louvre(6, 27, 9, 9) + vseam(16, y0=14),
          west=side + hazard(-1, 0, 4, 40) + text("12", 3, 5) + text("4.2T", 18, 5) + at(25, 17, 9, 7, Paint(state)) + louvre(25, 27, 9, 9) + vseam(23, y0=14),
          up=fill("drab", -.1) + frame("drab", .3, 1) + vseam(25, y1=17) + hseam(16) + text("NO STEP", 12, 24) + bolts(x=2, pitch=6) + bolts(x=-3, pitch=6) + hazard(0, -1, 52, 4) + door(7, 4, 13, 10) + door(32, 4, 13, 10),
          north=fill("char", -1), south=Paint(lambda f: (fill("drab", .2)(f), _inlay(f, 50, 38, tail)) and None), down=G + vseam(12, 38))
    for x in (26, 68):                                                     # lifting eyes
        for z in (42, 70):
            lug(p, x, 88, z, "z", "char", .9, 6)
    p.box((36, 44, 26), (60, 48, 64), DK_ROCKET, down=fill("char", 1) + vseam(6, 16) + bolts(x=2, pitch=6) + bolts(x=-3, pitch=6), only=("down", "east", "west", "north"))      # cradle beam


def _inlay(f, w, h, paint):
    g = painters.Face(w, h, pal=f.pal)
    paint(g)
    for j, row in enumerate(g.px):
        f.px[(f.h - h) // 2 + j][(f.w - w) // 2:(f.w - w) // 2 + w] = row


def state(f):
    """One lamp for each tube: loaded or empty."""
    fill("graphite", 0)(f)
    for k in range(12):
        f.set(1 + 2 * (k % 4), 1 + 2 * (k // 4), ("go", 0, 1) if k != 9 else ("amber", 0, 1))


def rocket_turret():
    m = Model("rocket-turret", (3, 3), "none", res=32, contact=0, pose={"aim": .2, "work": 0})
    base_rocket(m.part("body"))
    t = m.part("turret", anim=anim("swing", (48, 0, 48), (0, -1, 0), "aim", scale=360))
    deck_rocket(t)
    launcher(m)
    return m


# ==== tesla-turret ==== from fp-tesla-turret/arc_turret.py
# Tesla turret: an air-cored resonant transformer, as high-voltage laboratories
# build them, on the defence family's steel cross and four jacks. A bank of pulse
# capacitors stands on every side; a studded disc spins between four electrodes
# and switches them into the primary, a rising spiral of copper tube; the tall
# winding steps that up to a spun aluminium terminal, where the arc leaves. Four
# raked insulators brace the terminal. The four sides are one side turned.

M = 64
C_TESLA = (M, M)
SIDES = ("south", "east", "north", "west")


def turned_tesla(side, lo, hi):
    """A box given for the south side, turned about the middle to another side."""
    a, b = (lo[0] - M, lo[2] - M), (hi[0] - M, hi[2] - M)
    for _ in range(SIDES.index(side)):
        a, b = (a[1], -a[0]), (b[1], -b[0])
    x, z = sorted((a[0], b[0])), sorted((a[1], b[1]))
    return (x[0] + M, lo[1], z[0] + M), (x[1] + M, hi[1], z[1] + M)


# ---- the terminal ------------------------------------------------------------------
def lit(e, gore, n=16):
    """Tones to add to a turned plate: the renderer lights a face by its nearest
    direction, this corrects it to its own angle. `e` is its tilt from upright."""
    v = [abs(math.sin(math.tau * gore / n) * math.cos(e)), abs(math.sin(e)), abs(math.cos(math.tau * gore / n) * math.cos(e))]
    top = 1 if e > 0 else .5
    got = top if v[1] >= max(v[0], v[2]) - 1e-6 else .8 if v[2] >= v[0] - 1e-6 else .6
    return math.log((v[0] ** 2 * .6 + v[1] ** 2 * top + v[2] ** 2 * .8) / got) / math.log(1.24)


def spun(d, seed, weld=4):
    """Spun aluminium: lathe marks round the ring, a weld at the equator and at
    every fourth gore, and soot where arcs have left it."""
    def ring(i, e):
        def gore(k):
            def fn(f):
                for y in range(f.h):
                    for x in range(f.w):
                        f.set(x, y, T("alu", d + lit(e, k) + .55 * (h01(y, i, seed) - .5)))
                if i == 0:
                    for x in range(f.w):
                        add(f, x, f.h // 2, -1.1)
                if weld and k % weld == 2:
                    for y in range(f.h):
                        add(f, f.w // 2, y, -1.1)
                if i in (-1, 0, 1) and h01(k, i, seed) > .74:       # a burn: ragged, longer than it is high
                    cx, cy = 4 + h01(k, i, seed + 1) * (f.w - 8), 1 + h01(k, i, seed + 2) * (f.h - 2)
                    for y in range(f.h):
                        for x in range(f.w):
                            q = math.hypot((x + .5 - cx) / 3.4, (y + .5 - cy) / 1.8) + .7 * (h01(x, y, seed + k) - .5)
                            if q < 1:
                                add(f, x, y, -2.4 if q < .45 else -1.1)
            return Paint(fn)
        return gore
    return ring


def torus(p, c, R, y, r, rings, paint, k=12, top=None):
    """A ring of round section, R to the middle of the tube. `rings` are the
    flats to draw, counted from the outer equator (0) up over the top (k / 4)."""
    v = r / math.cos(math.pi / k)
    for i in rings:
        a, b = (i - .5) * math.tau / k, (i + .5) * math.tau / k
        cone(p, c, R + v * math.cos(a), R + v * math.cos(b), y + v * math.sin(a), y + v * math.sin(b), paint(i, i * math.tau / k), raw=True)
    if top:
        w, q = v * math.sin(math.pi / k), R + 4
        x = p.box((c[0] - q, y + r - 1, c[1] - q), (c[0] + q, y + r, c[1] + q), None, up=ring_(round_cap(top, R + w + .4), R - w - .4), solid=False)
        x.raw = True


def crown(b):
    alu = spun(.35, 4)
    torus(b, C_TESLA, 20, 98, 6, (0, 1, -1, -2), spun(-.3, 9, 0), k=8)      # a corona ring at the coil's head
    torus(b, C_TESLA, 32, 112, 12, (0, 1, 2, -1, -2, 4, 5), alu, top=Paint(lambda f: [f.set(x, y, T("alu", .5 + .4 * (h01(int(math.hypot(x + .5 - f.w / 2, y + .5 - f.h / 2)), 3, 4) - .5))) for y in range(f.h) for x in range(f.w)] and None))

    def dish(under):
        def fn(f):
            c = f.w / 2
            for y in range(f.h):
                for x in range(f.w):
                    dx, dy = x + .5 - c, y + .5 - c
                    r, a = math.hypot(dx, dy), math.atan2(dy, dx) / math.tau * 8
                    k = 1 if 8 < r < 17 and abs(a - round(a)) < .06 else -1.3 if 7 <= r < 8.2 or 17 <= r < 18.2 else 0
                    f.set(x, y, T("alu", .1) if under and r > 25 else T("graphite", 1.4 + k))
        return Paint(fn)
    for y, r, d in ((114, 23, "up"), (100, 36, "down")):              # a dished lid above, a plate closing the ring below
        b.box((M - r, y, M - r), (M + r, y + 1, M + r), None, **{d: round_cap(dish(d == "down"), r - .4)}, solid=False).raw = True
    b.box((M - 6, 115, M - 6), (M + 6, 117, M + 6), fill("steel", -.4), up=fill("steel", -.2) + bolts(y=2, pitch=7) + bolts(y=-4, pitch=7), only=FACES)
    lug(b, M, 117, M - 1, "x", "steel", 0)


# ---- coils -------------------------------------------------------------------------
def winding(f):
    """Enamelled wire, close wound: dark, with a dull shine."""
    for y in range(f.h):
        for x in range(f.w):
            f.set(x, y, T("copper", (-.5, -1.2, -2.2)[y % 3] + .9 * (noise(x, y, 7, 6, f.w // 7) - .5)))


def primary():
    """Copper tube on edge, one spiral of five and a half turns, clipped to a
    black arm on every other gore. Air shows between the turns."""
    def gore(i):
        def fn(f):
            c = f.w / 2
            for y in range(f.h):
                for x in range(f.w):
                    j = y + 5 * i / 16
                    k = int(j) % 5
                    arm = i % 2 == 0 and abs(x + .5 - c) < 2
                    if k < 4:
                        f.set(x, y, T("copper", (.4, -.5, -1.3, -2.3)[k]) if not arm or k in (1, 2) else T("graphite", 2))
                    else:
                        f.set(x, y, T("graphite", 1) if arm else None)
        return Paint(fn)
    return gore


def coil(b):
    vcyl(b, C_TESLA, 19, 45, 50, fill("graphite", 1.4) + shade(0, 0, 200, 1, .8), fill("graphite", 1), n=8, rim=False, down=("graphite", 0))
    vcyl(b, C_TESLA, 15, 50, 93, Paint(winding))
    cone(b, C_TESLA, 22, 49, 47, 58, primary(), inside=primary())


# ---- insulators --------------------------------------------------------------------
def sheds(core, m="porcelain"):
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                k = y % 5
                e = abs(x + .5 - f.w / 2)
                f.set(x, y, T(m, (1.5, -.2)[k] + (.5 if x < f.w / 2 - 1 else -.4)) if k < 2 else T(m, (-1.9, -.9, -.5)[k - 2]) if e < core / 2 else None)
    return Paint(fn)


def brace(b, sx, sz):
    """One raked insulator, from a clevis on the cross to the terminal's frame."""
    q = math.sqrt(.5)
    at = lambda r, y: (M + sx * r * q, y, M + sz * r * q)         # noqa: E731
    p0, p1 = at(65, 21), at(36, 101)
    boom(b, p0, p1, 5, 5, sheds(5, "radome"))
    bar(b, p0, p1, sheds(5, "radome"), 9)


# ---- base --------------------------------------------------------------------------
def base_tesla(b):
    beam = DK + shade(0, 0, 200, 1, .9) + shade(0, 1, 200, 1, -1.2) + shade(0, -1, 200, 1, .5)
    top = fill("char", .5) + bolts(x=1, pitch=7) + bolts(x=-2, pitch=7)
    for k, a in enumerate((45, -45)):
        b.box((M - 5, 6, M - 78), (M + 5, 16 - k, M + 78), beam, up=top, only=FACES, rot=("y", a, (M, 6, M)), solid=False)
    for x in (10, 118):
        for z in (10, 118):
            b.box((x - 8, 0, z - 8), (x + 8, 2, z + 8), fill("char", .3), up=fill("char", .7) + bolts(y=1, pitch=12) + bolts(y=-3, pitch=12), only=FACES)
            b.box((x - 3, 2, z - 3), (x + 3, 22, z + 3), fill("steel", -.6) + slots((.5, -1.2)), up=fill("steel", -.2), only=FACES)
            b.box((x - 5, 6, z - 5), (x + 5, 18, z + 5), D + hseam(2) + shade(0, -2, 10, 2, -.8), up=fill("drab", .6), only=FACES)
    for a in (45, 135, 225, 315):
        b.box((M - 6, 15, M + 57), (M + 6, 22, M + 68), D + frame("drab", .4, 1), up=fill("drab", .6) + bolts(y=1, pitch=8) + bolts(y=-3, pitch=8), only=FACES, rot=("y", a, (M, 15, M)), solid=False).clean = True
    vcyl(b, C_TESLA, 33, 5, 29, D + hseam(3) + slots((0, 0, 0, -1.2, .5), "v"), fill("char", .4) + frame("char", 1, 2), n=8, rim=False)


def cans():
    """Three pulse capacitors in a row, strapped down: the front of one bank."""
    def fn(f):
        fill("drab")(f)
        for x in range(f.w):
            add(f, x, 1, -.9)
        for k in (16, 32):
            for y in range(f.h):
                add(f, k - 1, y, -1), f.set(k, y, T("ink", 0)), add(f, k + 1, y, .7)
        f.rect(0, 14, f.w, 2, T("steel", -.6))                       # the strap
        for x in range(3, f.w, 6):
            f.set(x, 14, T("steel", 1))
    warn = Paint(lambda f: [f.set(4 + i, 4 + j, T("safety", .6) if c == "#" else T("ink", 0)) for j, r in enumerate(("...#...", "..#.#..", "..#.#..", ".##..#.", ".#..##.", "###.###", "#######")) for i, c in enumerate(r) if c == "#" or 0 < j and r[:i].strip(".") and r[i:].strip(".")] and None)
    gauge = box(37, 3, 7, 10, "ink") + Paint(lambda f: [f.rect(38, 4 + 2 * k, 5, 1, ("cold", 5 if k else 1, 1)) for k in range(4)] and None)
    return Paint(fn) + warn + text("9T", 21, 5, d=.9) + gauge


def lids(ns):
    """Can lids from above: a rolled rim on each, a dark disc under the bushing."""
    def fn(f):
        fill("drab", .3)(f)
        L, W = (f.w, f.h) if ns else (f.h, f.w)
        for a in range(L):
            for q in range(W):
                k = a % 16
                e = min(k, 15 - k, q, W - 1 - q)
                add(f, *((a, q) if ns else (q, a)), .7 if e == 0 else -1 if e == 1 else 0)
    return Paint(fn)


def bank(b, s):
    ns = s in ("north", "south")
    lo, hi = turned_tesla(s, (37, 3, 99), (91, 8, 119))
    b.box(lo, hi, fill("char", .2), up=fill("char", .5), only=FACES, **{s: fill("char", .2) + shade(0, 0, 60, 1, .9) + pocket(8, -19, y=1, w=11, h=3)})
    lo, hi = turned_tesla(s, (40, 8, 101), (88, 28, 117))
    b.box(lo, hi, D + frame("drab", .3, 1) + box(None, 5, 8, 2, "char", -.6), up=lids(ns), only=FACES, **{s: cans()}).clean = True
    rib = Paint(lambda f: [f.set(x, y, T("porcelain", (1.3, -1.2)[y % 2] + (.5 if x == 1 else 0))) for y in range(f.h) for x in range(f.w)] and None)
    for x in (48, 64, 80):
        lo, hi = turned_tesla(s, (x - 3, 28, 106), (x + 3, 36, 112))
        b.box(lo, hi, rib, only=FLAT)
    lo, hi = turned_tesla(s, (44, 36, 107), (84, 39, 113))
    b.box(lo, hi, fill("copper", -.7) + shade(0, 0, 60, 1, .8), up=fill("copper", -.5) + (bolts(y=2, pitch=16, start=4) if ns else bolts(x=2, pitch=16, start=4)))
    lo, hi = turned_tesla(s, (62, 39, 111), (66, 59, 113))
    b.box(lo, hi, fill("copper", -.7), only=FACES)


# ---- the switch --------------------------------------------------------------------
def switch(m, b):
    """The rotary gap: studs on a spinning disc pass under four fixed electrodes."""
    rib = Paint(lambda f: [f.set(x, y, T("porcelain", (1.3, -1.2)[y % 2])) for y in range(f.h) for x in range(f.w)] and None)
    vcyl(b, C_TESLA, 10, 29, 45, rib, n=8)
    for a in (45, 135, 225, 315):
        with b.rotated("y", a, (M, 0, M)):                          # drawn at the south
            b.box((M - 2, 29, M + 34), (M + 2, 53, M + 38), rib, only=FLAT)
            b.box((M - 3, 42, M + 24), (M + 3, 46, M + 39), fill("steel", -.2) + shade(0, 0, 20, 1, .8), only=(*FACES, "down"))
            b.box((M - 3, 38, M + 26), (M + 3, 42, M + 30), Paint(lambda f: [f.set(x, y, ("arc", 1 if 0 < x < f.w - 1 else 0)) for y in range(f.h) for x in range(f.w)] and None), glow=True, only=FLAT)
    r = m.part("disc", anim=anim("spin", (M, 0, M), (0, 1, 0), "work", scale=90))

    def face(f):
        fill("steel", -1.4)(f)
        c = f.w / 2
        for y in range(f.h):
            for x in range(f.w):
                q = math.hypot(x + .5 - c, y + .5 - c)
                a = math.atan2(y + .5 - c, x + .5 - c) / math.tau * 8
                if 13 < q < 20 and abs(a - round(a)) > .2:
                    f.set(x, y, T("ink", 0))
                elif q > 24:
                    add(f, x, y, .8)
    vcyl(r, C_TESLA, 27, 33, 36, fill("steel", -.2), Paint(face), n=8, rim=False)
    for a in range(0, 360, 45):
        with r.rotated("y", a, (M, 0, M)):
            r.box((M - 2, 33, M + 25), (M + 2, 38, M + 31), fill("steel", 1), only=("up", "south", "east", "west"))


def tesla():
    m = Model("tesla-turret", (4, 4), "none", res=32, contact=0, pose={"work": .1})
    b = m.part("body")
    base_tesla(b)
    for s in SIDES:
        bank(b, s)
    switch(m, b)
    coil(b)
    for sx in (1, -1):
        for sz in (1, -1):
            brace(b, sx, sz)
    crown(b)
    return m


# ==== railgun-turret ==== from fp-railgun-turret/railgun.py
# Railgun turret: a naval laboratory's test launcher, brought to the field. A
# square barrel of clamped steel sections lies in a cradle that pivots under its
# breech and runs on a curved rail at the front, so it can only sweep a narrow
# arc. The capacitor bank that drives it stands behind in two halves with a crew
# gangway between, and four cables sweep from the bank into the breech.

P_RAILGUN = (48, 104)                                 # the pivot, under the breech
R = 80                                        # radius of the curved rail
Y = 76                                        # the bore's height at the trunnions
G_RAILGUN = fill("graphite", .9)
S = fill("steel", .3)


# ---- what stays still ----------------------------------------------------------------
def foot(b, x, z, y=12):
    """A jack: a pad on bare ground, a bright screw, a drab sleeve."""
    b.box((x - 7, 0, z - 7), (x + 7, 2, z + 7), fill("char", .1), up=fill("char", .5) + bolts(y=1, pitch=10) + bolts(y=-3, pitch=10), only=FACES)
    b.box((x - 3, 2, z - 3), (x + 3, y + 8, z + 3), fill("steel", .2) + slots((.5, -1.3)), up=fill("steel", .4), only=FACES)
    b.box((x - 5, 5, z - 5), (x + 5, y + 4, z + 5), D + hseam(2) + shade(0, -2, 10, 2, -.8), up=fill("drab", .5), only=FACES)


def deck_railgun(f):
    """The front platform: tread plate, and the traverse scale round the rail."""
    (G_RAILGUN + chequer() + frame("graphite", 1.5, 2))(f)
    for a in range(-25, 26, 5):
        for r in (69, 65) if a % 10 == 0 else (69,):
            x, y = P_RAILGUN[0] - 2 + r * math.sin(math.radians(a)), P_RAILGUN[1] - 10 - r * math.cos(math.radians(a))
            f.rect(round(x) - 1, round(y) - 1, 2, 2, T("stencil", -.3))


def base_railgun(b):
    # rear skid, spine, front platform: an I on the ground, open on both sides
    side = pocket(16, 47, y=3, w=12, h=5, c="drab")
    skid(b, (2, 84), (94, 159), 2, 10, "graphite", up=G_RAILGUN + chequer(), ns=pocket(16, -28, y=3, w=12, h=5, c="drab"), ew=side, d=.8)
    skid(b, (32, 46), (64, 84), 4, 8, "graphite", up=G_RAILGUN + vseam(6, -8) + bolts(x=2, pitch=6) + bolts(x=-3, pitch=6), d=.8)
    skid(b, (2, 10), (94, 46), 2, 10, "graphite", up=Paint(deck_railgun), ns=hazard(26, 2, 40, 6, 4), ew=pocket(12, y=3, w=12, h=5, c="drab"), d=.8)
    for x in (9, 87):
        foot(b, x, 8)
    # the curved rail, with a buffer at each end
    for k in range(6):
        a = -25 + 10 * k
        b.box((P_RAILGUN[0] - 7, 12, P_RAILGUN[1] - R - 3), (P_RAILGUN[0] + 7, 16, P_RAILGUN[1] - R + 3), fill("steel", -.7) + shade(0, 1, 20, 1, -1), only=("north", "south", "up"),
              up=fill("steel", -.4) + box(0, 1, 14, 4, "steel", 1.7) + bolts(y=0, pitch=5, start=3), rot=("y", a, (P_RAILGUN[0], 12, P_RAILGUN[1])), solid=False).facet = "lr"
    for a in (-29, 29):
        b.box((P_RAILGUN[0] - 2, 12, P_RAILGUN[1] - R - 5), (P_RAILGUN[0] + 2, 23, P_RAILGUN[1] - R + 5), hazard(0, 0, 12, 12, 3), only=FACES, rot=("y", a, (P_RAILGUN[0], 12, P_RAILGUN[1])), solid=False)
    vcyl(b, P_RAILGUN, 22, 12, 17, fill("steel", -.2) + slots((.8, -1.5), "v"), fill("char", .3), n=8, rim=False)


def cans_railgun(cols, rows, w, h, mark=None):
    """Capacitor cans end on: a pressed lid, a handle, a lamp that says charged."""
    def fn(f):
        fill("ink", 0)(f)
        for r in range(rows):
            for c in range(cols):
                x, y = 2 + c * w, 2 + r * h
                g = painters.Face(w - 3, h - 3, pal=f.pal)
                (fill("drab", .1) + frame("drab", .5, 1) + (text(mark, 2, 4) if mark and r == 0 and c == 0 else recess(3, 3, w - 9, 4)) + box(None, -3, 6, 1, "steel", .6))(g)
                for j, row in enumerate(g.px):
                    f.px[y + j][x:x + len(row)] = row
                f.set(x + w - 6, y + h - 6, ("cold", 5, 1))
    return Paint(fn)


def cable(f):
    """An armoured cable as thick as an arm: braid, lit along the top, a drab gland at each end."""
    for y in range(f.h):
        for x in range(f.w):
            f.set(x, y, T("char", (.9, 1.7, 1.2, .6, 1.2, .1)[x * 6 // f.w] + (-.8 if (x + y) % 4 == 0 else 0)))


def half(b, s):
    """One half of the capacitor bank: a rack of cans two tiers high, posts and
    shelves proud of them, the terminals on the roof strapped toward the gangway."""
    x0, x1 = (3, 35) if s < 0 else (61, 93)
    out, inn = ("west", "east") if s < 0 else ("east", "west")
    side = cans_railgun(2, 2, 14, 17, "HV")
    aisle = G_RAILGUN + frame("graphite", 1.6, 1) + door(3, 3, 13, 27, vent=8) + box(18, 5, 9, 7, "ink") + light(19, 6, 7, 5, "cold", 1) + light(20, 8, 5, 1, "cold", 5) + box(18, 15, 9, 13, "graphite", -.6)
    for k, (m, t) in enumerate((("go", 0), ("cold", 5), ("amber", 0))):
        aisle = aisle + light(20 + 2 * k, 17, 1, 1, m, t)
    b.box((x0 + 2, 12, 128), (x1 - 2, 46, 156), side, only=FACES, up=G_RAILGUN, north=G_RAILGUN + louvre(4, 5, 20, 24), **{inn: aisle})
    for y in (27, 44):
        b.box((x0, y, 126), (x1, y + 3, 158), G_RAILGUN, only=FACES if y == 44 else FLAT, up=G_RAILGUN + frame("graphite", 1.7, 2), **({inn: None} if y == 27 else {}))
    for x in (x0, x0 + 15, x1 - 3):
        b.box((x, 12, 155), (x + 3, 44, 158), G_RAILGUN + bolts(x=1, pitch=8), only=FLAT, solid=False)
    o = x0 if s < 0 else x1 - 3
    b.box((o, 12, 126), (o + 3, 44, 129), G_RAILGUN + bolts(x=1, pitch=8), only=FLAT, solid=False), b.box((o, 12, 141), (o + 3, 44, 143), G_RAILGUN, only=(out,), solid=False)
    lamp(b, (x1 if s < 0 else x0 - 1, 41, 134), (x1 + 1 if s < 0 else x0, 43, 152), "cold", 5)
    lug(b, (x0 + 4, x1 - 4)[s > 0], 47, 156, "x", "char", 1.5), lug(b, (x0 + 4, x1 - 4)[s > 0], 47, 126, "x", "char", 1.5)
    # four terminals; each row's pair strapped, and its cable swept up into the breech
    e = x1 if s < 0 else x0                                  # the gangway's edge
    for z, pts in ((134, ((-2, 59, 134), (4, 70, 125), (6, 73, 112))), (149, ((-2, 59, 149), (7, 67, 143), (12, 74, 128), (12, 76, 112)))):
        for x in (x0 + 9, x0 + 23):
            b.box((x - 6, 47, z - 6), (x + 6, 50, z + 6), D, only=FACES, up=fill("drab", .4) + frame("drab", .8, 1) + bolts(y=1, pitch=8))
            b.box((x - 3, 50, z - 3), (x + 3, 57, z + 3), painters.porcelain(), only=FLAT)
        lo, hi = (x0 + 5, x1 + 1) if s < 0 else (x0 - 1, x1 - 5)
        b.box((lo, 57, z - 2), (hi, 59, z + 2), fill("copper", -.5), only=(*FACES, "down"), up=fill("copper", -.2) + bolts(x=1, pitch=14, start=4))
        q = [(e - s * (dx if k else -4), y + 1, zz) for k, (dx, y, zz) in enumerate(pts)]
        b.box((min(q[0][0], q[0][0]) - 3, 57, z - 4), (q[0][0] + 3, 64, z + 4), D + hseam(3), up=fill("drab", .5) + bolts(y=1, pitch=3), only=FACES)
        for a, c in zip(q, q[1:]):
            v = [n - k for k, n in zip(a, c)]
            n = math.sqrt(sum(k * k for k in v))
            boom(b, [k - i / n for k, i in zip(a, v)], [k + i / n * 2 for k, i in zip(c, v)], 6, 6, Paint(cable))


def bank_railgun(b):
    half(b, -1), half(b, 1)
    b.box((36, 12, 154), (60, 13, 158), None, up=hazard(0, 0, 24, 4, 3), south=hazard(0, 0, 24, 1, 3))


def flank(b, s):
    """Each side of the breech: a locker of rounds and controls with a gunner's walkway on it."""
    x0, x1 = (3, 20) if s < 0 else (76, 93)
    out, inn = ("west", "east") if s < 0 else ("east", "west")
    f = D + frame("drab", .4, 1) + vseam(18)
    b.box((x0, 12, 88), (x1, 30, 122), D, only=FLAT, **{out: f + slugs(3, 4, 13, 11) + door(21, 2, 11, 15), inn: f},
          north=D + frame("drab", .4, 1))
    b.box((x0 - 1, 30, 86), (x1 + 1, 33, 124), fill("graphite", 1.4), up=G_RAILGUN + chequer() + frame("graphite", 1.6, 1), only=(*FACES, "down"))
    handrail(b, (x0 - 1 if s < 0 else x1, 33, 87), (x0 if s < 0 else x1 + 1, 50, 123))
    ladder_at(b, (x0 + 4, 12, 86), (x0 + 13, 33, 87))


def slugs(x, y, w, h):
    """The ends of long steel slugs in a rack."""
    def fn(f):
        f.rect(x - 1, y - 1, w + 2, h + 2, T("ink"))
        for j in range(3):
            for i in range(w // 4):
                f.rect(x + 1 + i * 4, y + 1 + j * 4, 2, 2, T("steel", 1.5))
                f.set(x + 1 + i * 4, y + 1 + j * 4, T("copper", 1.5))
    return Paint(fn)


# ---- what turns ----------------------------------------------------------------------
def carriage_railgun(m):
    c = m.part("carriage", anim=anim("swing", (P_RAILGUN[0], 0, P_RAILGUN[1]), (0, -1, 0), "aim", scale=360))
    vcyl(c, P_RAILGUN, 24, 17, 21, D + bolts(y=1, pitch=5), fill("char", .5) + chequer() + frame("drab", .3, 2), n=8, down=("char", -1), rim=False)
    # the traversing beam, from the pivot to the bogie on the rail
    web = D + frame("drab", .4, 2) + bolts(y=1, pitch=6) + bolts(y=-3, pitch=6)
    for k in range(4):
        web = web + recess(8 + 17 * k, 4, 11, 5, "char", -.6)
    c.box((39, 20, 16), (57, 33, 92), D, east=web, west=web, up=fill("drab", .4) + vseam(4, -6) + bolts(x=2, pitch=6) + bolts(x=-3, pitch=6), north=D + frame("drab", .4, 1) + hazard(2, 4, 14, 5, 3))
    c.box((30, 24, 16), (66, 30, 32), fill("char", .5) + bolts(y=1, pitch=5), only=(*FACES, "down"))
    for x in (38, 58):
        hcyl(c, "z", (20, x), 4, 19, 29, lambda k: ("steel", -1.2 if k in (0, 9) else .9), (fill("steel", 0) + box(None, None, 2, 2, "char", 0),) * 2, n=8)
    # elevating rams and the saddle the barrel slides in
    for x in (32, 58):
        c.box((x, 30, 19), (x + 6, 50, 27), fill("char", .8) + hseam(3, -4), only=FLAT)
        c.box((x + 1, 50, 21), (x + 5, 67, 25), fill("stainless", .8), only=FLAT)
    c.box((31, 67, 17), (65, 70, 29), D + bolts(y=1, pitch=5), only=(*FACES, "down"))
    for x in (31, 61):
        c.box((x, 70, 17), (x + 4, 82, 29), D + bolts(x=2, pitch=8) + bolts(x=-3, pitch=8), only=FACES)
    # trunnion cheeks
    for x0, x1, o, bx in ((25, 30, "west", 23), (66, 71, "east", 71)):
        ch = D + frame("drab", .4, 1) + bolts(x=2, pitch=6) + bolts(x=-3, pitch=6)
        c.box((x0, 21, 88), (x1, 50, 120), ch, only=FACES, **{o: ch + recess(9, 7, 14, 9, "char", -.4)})
        c.box((x0, 50, 94), (x1, 86, 114), ch, only=FACES)
        hcyl(c, "x", (Y, P_RAILGUN[1]), 7, bx, bx + 2, lambda k: ("steel", -.2), tuple(fill("steel", .5) + bolts(y=2, pitch=4) + box(None, None, 4, 4, "char", 0) if q == o else None for q in ("west", "east")), n=8)
    # splinter shield: two raked wings and a sill, as the gun turret's
    ins = fill("drab", -.6) + frame("drab", -.2, 1)
    wing = lambda i: D + frame("drab", .5, 1) + bolts(y=2, pitch=6) + bolts(y=-4, pitch=6) + hseam(22) + (text("RG1", 9, 9) if i == 3 else text("38T", 9, 9))   # noqa: E731
    cone(c, P_RAILGUN, 37, 28, 35, 92, wing, n=8, inside=ins, only=(3, 5))
    cone(c, P_RAILGUN, 37, 34, 35, 56, D + frame("drab", .5, 1) + bolts(y=2, pitch=5), n=8, inside=ins, only=(4,))


def bored(p):
    """The bore seen from above: a black slot between two copper rails."""
    return p + Paint(lambda f: [f.set(f.w // 2 + i, y, T("copper", .3) if i in (-4, 3) else T("ink")) for y in range(f.h) for i in range(-4, 4)] and None)


def block(g, z0, z1, w, h, p, up=None, faces=(*FACES, "down"), **kw):
    """A box about the bore, w and h either side of it."""
    return g.box((P_RAILGUN[0] - w, Y - h, z0), (P_RAILGUN[0] + w, Y + h, z1), p, up=up, only=faces, **kw)


def breech(m):
    g = m.part("breech", parent="carriage", anim=anim("swing", (P_RAILGUN[0], Y, P_RAILGUN[1]), (1, 0, 0), "aim", scale=0, offset=4))
    side = D + frame("drab", .4, 1) + bolts(y=2, pitch=6) + bolts(y=-4, pitch=6)
    z0, z1 = 82, 114
    block(g, z0, z1, 17, 11, side, faces=("east", "west"))
    top = fill("drab", .3) + frame("drab", .6, 1) + box(4, 6, 14, 18, "steel", -.4) + box(5, 7, 12, 16, "steel", .3) + vseam(10, y0=7, y1=23) + bolts(y=7, pitch=9, start=6) + bolts(y=21, pitch=9, start=6)
    block(g, z0, z1, 11, 17, D, up=top, faces=("up", "down"))
    block(g, z0 + 1, z1 - 1, 13, 13, fill("drab", -1), faces=("up", "east", "west"), solid=False)   # behind the chamfers' joints
    n = math.sqrt(.5)
    for s in (1, -1):
        sheet(g, (P_RAILGUN[0] + s * 13.6, Y + 13.6, (z0 + z1) / 2), (0, 0, -s), (-s * n, n, 0), z1 - z0, 10, D + bolts(y=4, pitch=7)).facet = "tb"

    def cut(p):
        def fn(f):
            p(f)
            for y in range(f.h):
                for x in range(f.w):
                    if min(x, f.w - 1 - x) + y < 5:
                        f.set(x, y, None)
        return Paint(fn)
    sockets = fill("copper", -.6) + frame("drab", .4, 4) + box(None, None, 4, 26, "drab", .2) + bolts(y=6, pitch=5) + bolts(y=-7, pitch=5)
    for x in (2, 8, 20, 26):
        sockets = sockets + box(x - 1, None, 8, 9, "char", .4)
    block(g, z0, z1, 17, 17, None, faces=("north", "south"), north=cut(fill("drab", -.3) + frame("drab", .4, 1)), south=cut(sockets), solid=False)
    # a hooded sight on the shoulder, and the lamp that says it is live
    g.box((55, Y + 11, 84), (65, Y + 26, 96), D, up=fill("drab", .5) + bolts(y=1, pitch=6), only=(*FACES, "down"), north=fill("ink") + frame("drab", .4, 1) + box(2, 2, 6, 4, "glass", 1) + light(3, 3, 3, 2, "cold", 4))
    g.box((38, Y + 17, 106), (43, Y + 19, 111), fill("char", .5), only=FACES)
    lamp(g, (39, Y + 19, 107), (42, Y + 22, 110), "amber", 0)


def barrel_railgun(m):
    g = m.part("barrel", parent="breech", anim=anim("slide", (0, 0, 0), (0, 0, 1), "work", scale=8, rate=4, wave="tri"))
    # three clamped sections, each a size smaller; heavy drab couplings between
    for z0, z1, w, h, n in ((42, 84, 8, 10, 4), (-6, 42, 7, 9, 4), (-58, -6, 6, 8, 5)):
        core = fill("char", .4) + box(0, h - 2, 60, 3, "copper", -.1) + shade(0, h + 1, 60, 1, -1.3) + shade(0, 0, 60, 1, .5)
        block(g, z0, z1, w, h, core, up=bored(fill("char", .6)), faces=("up", "down", "east", "west"))
        for k in range(n):
            z = z0 + 12 + 9 * k + (0 if n == 4 else -1)
            if z > 76:
                continue
            cl = S + shade(0, 0, 1, 60, .7) + shade(-1, 0, 1, 60, -1.1) + bolts(x=1, pitch=2 * h - 1, start=2, d=1.6) + box(0, 5, 4, 2, "char", .4) + box(0, -6, 4, 2, "char", .4)
            block(g, z, z + 4, w + 3, h + 3, S, up=bored(fill("steel", .8)), east=cl, west=cl)
    for z0, w, h in ((40, 13, 15), (-8, 11, 13)):
        p = D + frame("drab", .5, 1) + bolts(x=2, pitch=5) + bolts(x=-3, pitch=5)
        block(g, z0, z0 + 8, w, h, p, up=bored(fill("drab", .5)))
        for x in (P_RAILGUN[0] - w + 3, P_RAILGUN[0] + w - 3):
            lug(g, x, Y + h, z0 + 3, "x", "char", 1.2)
    # the muzzle: a heavy end block, scorched, and the rails' own ends past it
    end = fill("steel", -.6) + frame("steel", .2, 2) + bolts(y=3, pitch=4) + bolts(y=-5, pitch=4) + box(None, None, 12, 14, "copper", -.6) + box(None, None, 6, 12, "ink")
    block(g, -70, -58, 11, 13, fill("steel", 0), up=bored(fill("steel", .4) + vseam(-30)) + smudge(11, 0, 14, 7, -1.5), north=end,
          east=fill("steel", 0) + vseam(5) + bolts(x=2, pitch=5) + bolts(x=-3, pitch=5) + smudge(12, 13, 7, 18, -1.5),
          west=fill("steel", 0) + vseam(5) + bolts(x=2, pitch=5) + bolts(x=-3, pitch=5) + smudge(0, 13, 7, 18, -1.5))
    for x in (42, 51):
        g.box((x, Y - 6, -76), (x + 3, Y + 6, -70), fill("copper", -.8), north=fill("char", -.4), up=fill("copper", -.1) + shade(0, 0, 3, 3, -1.4), only=(*FACES, "down"))


def railgun():
    m = Model("railgun-turret", (3, 5), "none", res=32, contact=0, pose={"aim": .03, "work": 0})
    b = m.part("body")
    base_railgun(b)
    bank_railgun(b)
    flank(b, -1), flank(b, 1)
    carriage_railgun(m)
    breech(m)
    barrel_railgun(m)
    return m


# ==== laser-turret ==== from fp-laser-turret-b/head.py
# Laser turret B: two solid-state slab lasers side by side in one armoured case.
# Each looks out of a deep square mouth with one bright bar of light standing in it;
# their heat sinks stand in two banks along the top.
#
# The laser turret's mount: the same in each of the three proposals. A jacked
# steel cross with a sealed capacitor can on each side, a pedestal, and a yoke that
# turns a full circle, its charge gauges up the back of each arm. `turret(head)`
# hangs a head between the arms, 30 px apart at the trunnions.

C_LASER = (32, 32)
AX_LASER = 54                                       # height of the trunnions
D_LASER, GR = fill("drab"), fill("graphite", 1)
FACES_LASER = ("up", "north", "south", "east", "west")
FLAT_LASER = FACES_LASER[1:]
ALL = (*FACES_LASER, "down")


# ---- shapes along the barrel ---------------------------------------------------------
def cable_laser(p, pts, w=5):
    """A heavy armoured cable through points."""
    jacket = fill("char", 1.1) + Paint(lambda f: [add(f, x, y, (.8, 0, -1.3)[y % 3]) for y in range(f.h) for x in range(f.w)] and None)
    for a, b in zip(pts, pts[1:]):
        boom(p, a, b, w, w, jacket, up=(1, 0, 0))


def lit_laser(tone=5):
    return Paint(lambda f: f.rect(0, 0, f.w, f.h, ("cold", tone, 1)))


# ---- base --------------------------------------------------------------------------
def base_laser(b):
    beam = GR + shade(0, 0, 80, 1, .9) + shade(0, 1, 80, 1, -1.2) + shade(0, -1, 80, 1, .5)
    for k, a in enumerate((45, -45)):
        b.box((28, 5, -4), (36, 13 - k, 68), beam, up=GR + bolts(x=1, pitch=7) + bolts(x=-2, pitch=7), only=FACES_LASER, rot=("y", a, (32, 5, 32)), solid=False)
    for x in (8, 56):
        for z in (8, 56):
            b.box((x - 6, 0, z - 6), (x + 6, 2, z + 6), fill("char", .3), up=fill("char", .7) + bolts(y=1, pitch=8) + bolts(y=-3, pitch=8), only=FACES_LASER)
            b.box((x - 2, 2, z - 2), (x + 2, 5, z + 2), fill("stainless", .2), only=FLAT_LASER)
            b.box((x - 4, 5, z - 4), (x + 4, 16, z + 4), D_LASER + hseam(3) + shade(0, -2, 8, 2, -.8), up=fill("drab", .6) + box(None, None, 4, 4, "stainless", .3), only=FACES_LASER)
    side = D_LASER + shade(0, 0, 200, 1, .6) + hseam(3) + shade(0, -3, 200, 3, -1.2) + vseam(*range(3, 128, 16))
    vcyl(b, C_LASER, 20, 3, 18, side, None)
    b.box((12, 17, 12), (52, 18, 52), None, up=round_cap(fill("graphite", .6), 20), solid=False).facet = "lrtb"
    # a sealed capacitor can on each side, strapped to the pedestal in copper
    def can(g):
        q = fill("drab", -.1) + box(0, 0, 9, 3, "graphite", 1.6) + shade(0, 3, 9, 1, -1.2) + shade(0, -2, 9, 2, -1)
        return q + Paint(lambda f: [f.set(1 + i, 6 + j, T("ink", 0) if i == 2 and j in (2, 3) else T("safety", .6)) for j in range(5) for i in range(5) if abs(i - 2) <= j * .5 + .1] and None) if g else q
    lid = fill("graphite", 1.2) + frame("graphite", 1.5, 1) + box(None, None, 6, 6, "porcelain", .4)
    for x, z, g in ((32, 56, 0), (56, 32, 2), (32, 8, 4), (8, 32, 6)):
        cone(b, (x, z), 7, 7, 1, 16, lambda i, g=g: can(i == g), n=8, only=[(g + k) % 8 for k in (-2, -1, 0, 1, 2)])
        for a in (0, 45):
            for w, v in ((3, 7), (7, 3)):
                b.box((x - w, 15, z - v), (x + w, 16, z + v), None, up=fill("graphite", 1.9), solid=False, rot=("y", a, (x, 16, z))).raw = True
        b.box((x - 7, 16, z - 7), (x + 7, 17, z + 7), None, up=round_cap(lid, 6.4, 8), solid=False).facet = "lrtb"
        dx, dz = (32 - x) // 24, (32 - z) // 24                # outward is minus this
        lo = [min(x, x + 7 * dx) - 2 * abs(dz), min(z, z + 7 * dz) - 2 * abs(dx)]
        hi = [max(x, x + 7 * dx) + 2 * abs(dz), max(z, z + 7 * dz) + 2 * abs(dx)]
        b.box((lo[0] - (dx > 0) * 2, 17, lo[1] - (dz > 0) * 2), (hi[0] + (dx < 0) * 2, 19, hi[1] + (dz < 0) * 2), fill("copper", .1), up=fill("copper", .8) + bolts(y=1, pitch=3), only=FACES_LASER)
    cone(b, C_LASER, 17, 17, 18, 21, fill("steel", -.2) + slots((.6, .6, -1.4), "v"), n=8)


# ---- the yoke ----------------------------------------------------------------------
def arm(t, x0, x1, out):
    """One arm of the yoke: a plate box with a round head on the trunnion."""
    r, h = 12, 5
    y0 = 31

    def cut(p):
        def fn(f):
            p(f)
            for j in range(f.h):
                for i in range(f.w):
                    a, b = abs(i + .5 - f.w / 2), r - j - .5
                    if (a + b) / math.sqrt(2) > r + .1:
                        f.set(i, j, None)
        return Paint(fn)
    top = AX_LASER + r
    warn = Paint(lambda f: [f.set(3 + k, f.h - 11 + j, T("ink", 0) if j in (2, 3) and k == 3 or j == 5 and k == 3 else T("safety", .6)) for j in range(6) for k in range(7) if abs(k - 3) <= j * .6 + .2] and None)
    face = D_LASER + shade(0, 0, 24, 1, .6) + frame("drab", .35, 1) + hseam(-4) + bolts(y=-2, pitch=5) + warn + text("4T", 14, -10)
    q = t.box((x0, y0, 20), (x1, top, 44), None, solid=False, **{out: cut(face), "west" if out == "east" else "east": cut(fill("drab", -.6))})
    q.facet = "lrt"
    w = x1 - x0

    def gauge(f):                              # a barred slot; the light stands behind it
        (D_LASER + frame("drab", .35, 1) + box(None, 1, 5, 22, "graphite", 1.4))(f)
        for y in range(2, 22):
            for x in range(2, w - 2):
                f.set(x, y, None if y % 4 != 1 else T("graphite", 0))
    t.box((x0, y0, 20), (x1, AX_LASER + h, 44), None, south=Paint(gauge), north=D_LASER + frame("drab", .35, 1) + louvre(None, 3, 3, 18), solid=False)
    t.box((x0, y0, 41), (x1, AX_LASER + h, 42), None, south=fill("ink", 0), solid=False).raw = True
    t.box((x0, y0, 20), (x1, AX_LASER, 41), None)
    crown = fill("drab", .3)
    for a in (45, -45):
        t.box((x0, AX_LASER, 32 - h), (x1, top, 32 + h), None, up=crown + (box(None, 2, 5, 6, "graphite", 0) + light(None, 3, 3, 4, "cold", 5) if a > 0 else bolts(y=2, pitch=4)), rot=("x", a, (x0, AX_LASER, 32)), solid=False).facet = "tb"
    t.box((x0, top - 1, 32 - h), (x1, top, 32 + h), None, up=crown, solid=False)
    lug(t, x0 + 3, top, 32, "z", "drab", .8)
    # the trunnion bearing, a pixel or two proud, and its shaft inside
    a0, a1 = (x1, x1 + 2) if out == "east" else (x0 - 2, x0)

    def hub(f):
        fill("graphite", 2)(f)
        for y in range(f.h):
            for x in range(f.w):
                a, c = x + .5 - f.w / 2, y + .5 - f.h / 2
                r = math.hypot(a, c)
                k = math.atan2(c, a) / math.tau * 8
                if 4.3 < r < 5.7 and abs(k - round(k)) < .16:
                    f.set(x, y, T("stainless", 1))
                elif r < 3:
                    f.set(x, y, T("stainless", .3 if r > 1.5 else -1.5))
    hub = Paint(hub)
    hcyl(t, "x", (AX_LASER, 32), 7, a0, a1, lambda k: ("stainless", -.4), (hub, None) if out == "west" else (None, hub), n=8)
    s0, s1 = (x0 - 2, x0) if out == "east" else (x1, x1 + 2)
    t.box((s0, AX_LASER - 5, 27), (s1, AX_LASER + 5, 37), fill("stainless", -.6), only=("up", "north", "south"))


def yoke(m):
    t = m.part("turret", anim=anim("swing", (32, 0, 32), (0, -1, 0), "aim", scale=360))
    vcyl(t, C_LASER, 20, 21, 24, fill("drab", .1) + shade(0, 0, 200, 1, .7), fill("graphite", 1) + bolts(y=3, pitch=5))
    sill = D_LASER + shade(0, 0, 60, 1, .6) + hseam(-2) + bolts(y=2, pitch=6)
    t.box((8, 24, 20), (56, 31, 44), sill, up=fill("graphite", .8) + frame("drab", .4, 2), only=FACES_LASER)
    arm(t, 8, 15, "west")
    arm(t, 49, 56, "east")
    q = m.part("charge", parent="turret", anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=-8, rate=4, wave="tri"))
    for x in (10, 51):                        # full when it is ready; it drops with every shot and climbs again
        q.box((x, AX_LASER - 18, 42), (x + 3, AX_LASER + 3, 43), None, south=Paint(lambda f: f.rect(0, 0, f.w, f.h, ("cold", 5, 1))), glow=True)
    return t


# ---- the whole ---------------------------------------------------------------------
def turret_laser(head, aim=.56):
    m = Model("laser-turret", (2, 2), "none", res=32, contact=0, pose={"aim": aim, "work": 0})
    base_laser(m.part("body"))
    yoke(m)
    head(m, m.part("emitter", parent="turret", anim=anim("swing", (32, AX_LASER, 32), (1, 0, 0), "aim", scale=0, offset=12)))
    return m
Z_LASER = -9                                         # the mouths


def head(m, g):
    side = D_LASER + frame("drab", .35, 1) + hseam(5)
    g.box((17, 42, 16), (47, 65, 50), side, only=ALL, down=fill("drab", -1), up=fill("graphite", .4) + frame("drab", .4, 2),
          north=fill("graphite", .6) + frame("drab", .3, 2),
          south=D_LASER + frame("drab", .5, 2) + box(None, 4, 14, 14, "graphite", 1) + louvre(None, 5, 12, 12))
    for x0, x1, out in ((16, 30, "west"), (34, 48, "east")):
        flank = D_LASER + shade(0, 0, 60, 1, .7) + shade(0, -1, 60, 1, -.9) + bolts(y=2, pitch=6) + bolts(y=-4, pitch=6)
        flank += Paint(lambda f, o=out: [f.rect(8 + 4 * k if o == "west" else f.w - 10 - 4 * k, 6, 2, 8, T("ink", 0)) for k in range(3)] and None)     # vents behind the mouth
        lip = box(0, 0, 4, 40, "graphite", 1.8) if out == "west" else box(-1, 0, 4, 40, "graphite", 1.8)
        g.box((x0, 44, Z_LASER), (x1, 63, 16), fill("drab", -.6), only=("up", "down", "east", "west"), solid=False, **{out: flank + lip},
              up=fill("drab", .4) + bolts(x=1, pitch=6) + bolts(x=-2, pitch=6) + box(0, 0, 40, 4, "graphite", 2))

        def mouth(f):
            fill("graphite", 1.8)(f)
            frame("graphite", 2.2, 1)(f)
            f.rect(3, 3, f.w - 6, f.h - 6, None)
        g.box((x0, 44, Z_LASER), (x1, 63, Z_LASER + 1), None, north=Paint(mouth), solid=False)
        # the bore, seen from inside, and the slit at the back of it
        bore = fill("graphite", -.6)
        a, b = x0 + 3, x1 - 3
        g.box((a - 1, 47, Z_LASER), (a, 60, Z_LASER + 5), None, east=bore, solid=False).raw = True
        g.box((b, 47, Z_LASER), (b + 1, 60, Z_LASER + 5), None, west=bore, solid=False).raw = True
        g.box((a, 46, Z_LASER), (b, 47, Z_LASER + 5), None, up=bore, solid=False).raw = True
        g.box((a, 60, Z_LASER), (b, 61, Z_LASER + 5), None, down=bore, solid=False).raw = True

        g.box((a, 47, Z_LASER + 4), (b, 60, Z_LASER + 5), None, north=fill("ink", 0) + box(None, None, 6, 11, "cold", 1), solid=False).raw = True
        g.box((a + 3, 48, Z_LASER + 1), (b - 3, 59, Z_LASER + 4), None, north=lit_laser(6), east=lit_laser(4), west=lit_laser(4), solid=False)
        # heat sink
        for x in range(x0 + 2, x1 - 1, 4):
            g.box((x, 65, 18), (x + 2, 71, 48), fill("graphite", 1.7) + shade(0, 0, 60, 1, .9) + shade(0, -2, 60, 2, -1), only=FIN, up=fill("graphite", 2.4))
    g.box((30, 49, 2), (34, 58, 16), fill("graphite", 1.2), only=("up", "north", "down"))
    for x in (23, 41):
        cable_laser(g, [(x, 52, 49), (x, 41, 59), (x, 29, 50)])
    q = m.part("shot", parent="emitter", anim=anim("slide", (0, 0, 0), (0, 0, -1), "work", scale=4, rate=4, wave="tri"))
    for x0 in (19, 37):
        q.box((x0, 47, Z_LASER + 5), (x0 + 8, 60, Z_LASER + 6), None, north=lit_laser(6), solid=False, glow=True)

FIN = ("up", "north", "south", "east", "west")


MODELS = {
    "gun-turret": gun_turret,
    "flamethrower-turret": flamethrower,
    "artillery-turret": artillery,
    "rocket-turret": rocket_turret,
    "tesla-turret": tesla,
    "railgun-turret": railgun,
    "laser-turret": lambda: turret_laser(head, 0.19),
}
