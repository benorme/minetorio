"""Offshore pump: a belt-driven centrifugal pump set on a skid. Its suction
hose hangs from a gallows over the water; north is the water end."""
import math
from kit import Model, anim
from kit.paint import Paint
from painters import T, add, bolts, box, fill, frame, grate, hseam, pocket, slots, text
from shapes import _cross, _dot, bar, hcyl, round_cap, sheet, skid, strut


def unit(d):
    L = math.sqrt(_dot(d, d))
    return [k / L for k in d], L


def bent_pipe(b, pts, r, paint, n=6):
    """A round pipe through points: n flat staves a length, mitred at each bend."""
    us = [unit([k - j for j, k in zip(p, q)])[0] for p, q in zip(pts, pts[1:])]
    cuts = [us[0]] + [unit([i + j for i, j in zip(u, v)])[0] for u, v in zip(us, us[1:])] + [us[-1]]
    w = math.ceil(2 * r * math.tan(math.pi / n) + .3)
    for i, u in enumerate(us):
        p, q = pts[i], pts[i + 1]
        s, _ = unit(_cross(u, (1, 0, 0) if abs(u[0]) < .8 else (0, 1, 0)))
        v = _cross(u, s)
        for k in range(n):
            a = math.tau * (k + .5) / n
            e = [s[j] * math.cos(a) + v[j] * math.sin(a) for j in range(3)]
            t = _cross(u, e)
            at = []
            for end, cut, sign in ((p, cuts[i], -1), (q, cuts[i + 1], 1)):      # the longer corner of the stave at this end
                at.append(sign * max(sign * -_dot([e[j] * r + t[j] * o * w / 2 for j in range(3)], cut) / _dot(u, cut) for o in (-1, 1)))
            A, B = [p[j] + u[j] * at[0] for j in range(3)], [q[j] + u[j] * at[1] for j in range(3)]
            L = math.sqrt(sum((x - y) ** 2 for x, y in zip(A, B)))
            sheet(b, [(A[j] + B[j]) / 2 + e[j] * (r - .5) for j in range(3)], t, u, w, max(1, math.ceil(L)), paint)


def disc(b, x, y, z, r, paint, side, n=8):
    """A round plate facing east or west, its face at x."""
    lo, hi = (x - 1, x) if side == "east" else (x, x + 1)
    b.box((lo, y - r, z - r), (hi, y + r, z + r), None, solid=False, **{side: round_cap(paint, r + .2, n)}).facet = "lrtb"


def bore():
    """The open end of the discharge, seen while no pipe is joined."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                q = math.hypot(x + .5 - f.w / 2, y + .5 - f.h / 2)
                if q < 4.6:
                    f.set(x, y, T("ink"))
                elif q < 5.7:
                    add(f, x, y, .9)
    return Paint(fn)


def cowl():
    """Motor fan cowl: a round grille, slatted."""
    def fn(f):
        fill("char", .5)(f)
        for y in range(f.h):
            for x in range(f.w):
                q = math.hypot(x + .5 - f.w / 2, y + .5 - f.h / 2)
                if q < 5.2:
                    f.set(x, y, T("char", 1.6) if y % 2 == 0 or q < 1.5 else T("ink"))
    return Paint(fn)


def guard(y0, z0):
    """Belt guard: a yellow bar frame round both pulleys, open so they show."""
    def fn(f):
        A, B, ra, rb = (PZ - z0, y0 + f.h - PY), (MZ - z0, y0 + f.h - MY), 13, 7.5
        dx, dy = B[0] - A[0], B[1] - A[1]
        D = dx * dx + dy * dy

        def d(x, y):
            t = ((x - A[0]) * dx + (y - A[1]) * dy) / D
            return min(math.hypot(x - A[0] - k * dx, y - A[1] - k * dy) - ra - k * (rb - ra) for k in [max(0, min(1, t + o)) for o in (-.2, -.1, 0, .1, .2)])
        for y in range(f.h):
            for x in range(f.w):
                q = d(x + .5, y + .5)
                bar_ = q < 0 and (abs(x - A[0]) < .8 or abs(x - B[0]) < .8)
                if -2 < q <= 0 or bar_:
                    f.set(x, y, T("safety", -.2 if bar_ else .4))
    return Paint(fn)


def hose():
    """Rubber suction hose, its steel helix standing out as ribs."""
    return Paint(lambda f: [f.set(x, y, T("rubber", 2.2 if y % 3 == 0 else (.9 if y % 3 == 1 else -.4))) for y in range(f.h) for x in range(f.w)])


def holes():
    """Strainer basket: drilled plate between two hoops."""
    return Paint(lambda f: [f.set(x, y, T("ink") if x % 2 and y % 2 and 1 < y < f.h - 2 else T("galv", .6 if y in (0, 1, f.h - 1, f.h - 2) else -.3)) for y in range(f.h) for x in range(f.w)])


def wheel(r, hub, spokes=5, m="char"):
    """A V-belt pulley from its side: rim, open spokes, hub."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                a, b = x + .5 - f.w / 2, y + .5 - f.h / 2
                q, t = math.hypot(a, b), math.atan2(b, a) / math.tau * spokes % 1
                arc = min(t, 1 - t) * math.tau * q / spokes
                if q > r - 2.4:
                    f.set(x, y, T("steel", .5))
                elif q < hub:
                    f.set(x, y, T("steel", .9 if q < 1.5 else -.6))
                elif arc < 1.1:
                    f.set(x, y, T(m, 2))
                else:
                    f.set(x, y, T("ink"))
    return Paint(fn)


def scroll(cx, cy):
    """The casing's cheek: the volute's rim, a ring of bolts, the bolted cover."""
    def fn(f):
        fill("alu", -.5)(f)
        for y in range(f.h):
            for x in range(f.w):
                q = math.hypot(x + .5 - cx, y + .5 - cy)
                if 12.3 < q < 13.3 or 7.6 < q < 8.6:
                    add(f, x, y, -1.5)
                elif 11.3 < q <= 12.3:
                    add(f, x, y, .7)
        for k in range(12):
            x, y = int(cx + 10 * math.cos(math.tau * (k + .5) / 12)), int(cy + 10 * math.sin(math.tau * (k + .5) / 12))
            add(f, x, y, 1.4)
    return Paint(fn)


PY, PZ = 23, 28            # pump shaft
MY, MZ = 37, 50            # motor shaft


def pump():
    m = Model("offshore-pump", (1, 2), "none", res=32, contact=0, overhang=True)
    b = m.part("body")
    # skid, its deck open grating, the water end striped
    skid(b, (2, 3), (30, 61), 0, 4, "char", up=fill("char", 0) + grate() + frame("alu", -.6, 3) , ns=pocket(8, y=1, h=2, c="alu"), ew=pocket(12, -23, y=1, h=2, c="alu"))
    # casing: a snail standing across the skid, outlet tangent along the bottom to the land pipe
    sd = lambda a: ("alu", (.6, -1.4, -.3, -.5, -.5, -.3, -1.4, .6, .2, -.6, -.6, -.6)[a % 12])     # noqa: E731
    hcyl(b, "x", (PY, PZ), 15, 10, 22, sd, n=16)
    disc(b, 22, PY, PZ, 15, scroll(15, 15), "east", 16), disc(b, 10, PY, PZ, 15, scroll(15, 15), "west", 16)
    hcyl(b, "z", (12, 16), 6, 34, 62, lambda a: ("alu", -.4 if a not in (8, 9) else -1.8), n=8, under=False)
    b.box((10, 6, 28), (22, 18, 42), fill("alu", -.6) + bolts(y=1, pitch=4), up=None)
    fl = fill("steel", -.8) + bolts(y=1, pitch=6) + bolts(y=-3, pitch=6)
    b.box((8, 4, 62), (24, 20, 64), fl, south=fl + bore()).facet = "lrtb"
    b.box((11, 4, 20), (21, 11, 36), fill("char", .2), only=("east", "west", "north"))                             # casing foot
    # suction: cover, elbow, hose over the gallows, strainer in the water
    hcyl(b, "x", (PY, PZ), 7, 22, 25, lambda a: ("steel", -.6), n=8)
    disc(b, 25, PY, PZ, 7, fill("steel", -.3) + bolts(y=1, pitch=3) + bolts(y=-3, pitch=3), "east")
    bent_pipe(b, [(25, PY, PZ), (31, PY, PZ)], 5, fill("alu", -.6) + bolts(y=1, pitch=3), n=8)
    disc(b, 31, PY, PZ, 5, fill("steel", -.2) + bolts(y=1, pitch=3, start=3) + bolts(y=-3, pitch=3, start=3), "east")
    bent_pipe(b, [(27, 24, 25), (26, 31, 16), (23, 35, 6), (19, 31, -3), (16, 21, -7), (16, 9, -7)], 4, hose())
    b.box((11, 0, -12), (21, 9, -2), holes(), up=fill("galv", .3) + bolts(y=1, pitch=3) + bolts(y=-3, pitch=3), only=("up", "north", "south", "east", "west"))
    # gallows
    g = fill("galv", -.4) + bolts(x=1, pitch=9)
    for x in (3, 27):
        b.box((x, 4, 4), (x + 3, 45, 7), g)
        bar(b, (x + 1.5, 4, 20), (x + 1.5, 36, 6), fill("galv", -.8), 2)
    b.box((1, 45, 2), (32, 52, 8), fill("galv", -.2) + hseam(5), up=fill("galv", .2) + bolts(y=1, pitch=5), south=fill("galv", -.2) + text("SWL 90", 4, 1))
    b.box((22, 38, 5), (24, 45, 6), fill("steel", .4), only=("north", "south", "east", "west"))
    # motor on its stand over the outlet
    for x in (6, 24):
        b.box((x, 4, 45), (x + 3, 27, 56), fill("char", .3) + box(3, 6, 5, 12, "ink"))
    b.box((4, 27, 42), (29, 30, 59), fill("char", .6) + bolts(y=1, pitch=4))
    hcyl(b, "x", (MY, MZ), 7, 9, 28, lambda a: ("galv", .5 if a % 3 == 0 else -1.1) if 3 < a < 15 else ("char", .8), n=8)
    disc(b, 28, MY, MZ, 7, cowl(), "east"), disc(b, 9, MY, MZ, 7, fill("char", .3), "west")
    b.box((14, 43, 45), (22, 48, 53), fill("galv", 0), up=fill("galv", .3) + bolts(y=1, pitch=5))
    # drive: two pulleys and the belt
    dy, dz = MY - PY, MZ - PZ
    L = math.hypot(dy, dz)
    for s in (1, -1):                                                              # its two runs, along the outer tangents
        c = 5 / L
        k = math.sqrt(1 - c * c)
        e = (dy / L * c + s * dz / L * k, dz / L * c - s * dy / L * k)
        strut(b, "x", (4, 7), (PY + e[0] * 9.5, PZ + e[1] * 9.5), (MY + e[0] * 4.5, MZ + e[1] * 4.5), fill("rubber", 1.4), 1)
    b.box((1, 10, 14), (2, 46, 59), None, west=guard(10, 14), east=guard(10, 14) + Paint(lambda f: setattr(f, "px", [r[::-1] for r in f.px])), solid=False)
    b.box((1, 4, 27), (2, 10, 29), fill("safety", -.2), only=("west", "east"), solid=False)
    for y, z, r, nm in ((PY, PZ, 10, "pulley"), (MY, MZ, 5, "motor_pulley")):
        p = m.part(nm, anim=anim("spin", (0, y, z), (1, 0, 0), "work", scale=720 * 5 / r))
        bent_pipe(p, [(4, y, z), (7, y, z)], r, fill("steel", -.2) + slots((.3, -1.4, .3)), n=8 if r == 5 else 12)
        p.box((3, y - r, z - r), (4, y + r, z + r), None, west=round_cap(wheel(r, 3, 5), r, 8 if r == 5 else 12), solid=False).facet = "lrtb"
    return m


def models():
    return [pump()]
