"""Beacon: a transportable microwave relay mast. Four horn-reflector antennas make
a crown on a slim telescoping lattice mast, a shrouded drum hangs under each, and a waveguide runs from each horn to the equipment cabinet at the foot.
Guyed to a steel cross on four jacks. The same on all four sides."""
import math
from kit import Model, anim
from kit.paint import Paint
from painters import T, add, bolts, box, brushed, fan, fill, frame, grate, hseam, light, pocket, rail, shade, slots, text
from shapes import annulus, bar, cone, round_cap, sheet

C = 48
AX = (0, 90, 180, 270)
DIAG = (45, 135, 225, 315)
Y0 = 136                                                          # feet of the horns
PROFILE = ((10, 0), (15, 0), (33, 22), (33, 50), (21, 47), (11, 35))    # one horn from the side: (out from the mast, up)
H0, H1, TOP = 3, 13, 50                                           # half its width at the foot and at the top


def way(a):
    s, c = math.sin(math.radians(a)), math.cos(math.radians(a))
    return (s, 0, c), (c, 0, -s)                                  # outward, and along the face


def half(y):
    return H0 + (H1 - H0) * y / TOP


def cross(a, b):
    return a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]


def trap(b, e, t, p, q, paint):
    """The plate of a horn between two corners p, q of its profile; t runs along its foot."""
    P, Q = ([(C, Y0, C)[k] + e[k] * r + (y if k == 1 else 0) for k in range(3)] for r, y in (p, q))
    d = [j - i for i, j in zip(P, Q)]
    L = math.sqrt(sum(k * k for k in d))
    u = tuple(k / L for k in d)
    n = cross(t, u)
    h, w = max(1, round(L)), 2 * math.ceil(max(half(p[1]), half(q[1])))

    def cut(f):
        paint(f)
        for y in range(f.h):
            k = half(q[1]) + (half(p[1]) - half(q[1])) * (y + .5) / f.h
            for x in range(f.w):
                if abs(x + .5 - f.w / 2) > k + .3:
                    f.set(x, y, None)
    return sheet(b, [(P[k] + Q[k]) / 2 - n[k] * .5 for k in range(3)], t, u, w, h, Paint(cut))


def cheek(b, e, t, s):
    """The horn's flank: its profile cut from one plate that leans out with the taper."""
    L = math.hypot(TOP, H1 - H0)
    u = tuple((t[k] * s * (H1 - H0) + (TOP if k == 1 else 0)) / L for k in range(3))
    tt = tuple(-s * k for k in e)
    n = cross(tt, u)
    r0, r1 = min(r for r, _ in PROFILE), max(r for r, _ in PROFILE)
    mid = [(C, Y0 + TOP / 2, C)[k] + e[k] * (r0 + r1) / 2 + t[k] * s * half(TOP / 2) - n[k] * .5 for k in range(3)]
    poly = [(r, y * L / TOP) for r, y in PROFILE]

    def paint(f):
        fill("white", .3)(f)
        for y in range(f.h):
            for x in range(f.w):
                r, v = (r1 - x - .5 if s > 0 else r0 + x + .5), f.h - y - .5
                m = 99                                            # how far inside the outline
                for (a, c), (g, h) in zip(poly, poly[1:] + poly[:1]):
                    m = min(m, ((g - a) * (v - c) - (h - c) * (r - a)) / math.hypot(g - a, h - c))
                if m < -.35:
                    f.set(x, y, None)
                elif m < 1:
                    add(f, x, y, .7)
                elif m < 2:
                    add(f, x, y, -.8)
                elif int(v) in (22, 36):
                    add(f, x, y, -1.2)
    x = sheet(b, mid, tt, u, r1 - r0, round(L), Paint(paint))
    return x


def horn(b, a):
    e, t = way(a)
    back = tuple(-k for k in t)
    A, B, F1, F2, M, K = PROFILE
    skin = fill("white", .3)

    def mouth(f):
        """Stretched weather cover in a bolted frame."""
        c = f.w / 2
        for y in range(f.h):
            k = half(TOP) + (half(22) - half(TOP)) * (y + .5) / f.h
            for x in range(f.w):
                m = min(k - abs(x + .5 - c), y + .5, f.h - y - .5)
                f.set(x, y, T("graphite", 1.6 if (x + y) % 4 else 3) if m < 2 else T("radome", -1.2) if m < 3 else T("white", 1.1))
    trap(b, e, t, B, F1, fill("white", 0) + shade(0, 0, 99, 2, -.8) + hseam(12))
    trap(b, e, t, F1, F2, Paint(mouth))
    trap(b, e, t, F2, M, fill("white", .95) + bolts(y=1, pitch=4))
    trap(b, e, t, M, K, fill("white", .05) + hseam(1))
    trap(b, tuple(e), back, A, K, skin)
    cheek(b, e, t, 1)
    cheek(b, e, t, -1)


def drum(b, a, y, R, d0, d1, n=12):
    """A shrouded dish: back plate at d0 from the mast, membrane at d1."""
    e, t = way(a)
    k, up = math.tan(math.pi / n), (0, 1, 0)
    dep = d1 - d0

    def shroud(f):
        fill("white", 0)(f)
        for x in range(f.w):
            for j, v in ((0, .9), (1, -1.4), (dep - 2, -1), (dep - 1, .5)):
                add(f, x, j, v)
    for i in range(n):
        q = math.tau * (i + .5) / n
        o = tuple(t[j] * math.sin(q) + up[j] * math.cos(q) for j in range(3))
        T_ = cross(e, o)                                          # T_ x e = o
        m = [(C, y, C)[j] + o[j] * (R - .5) + e[j] * (d0 + d1) / 2 for j in range(3)]
        sheet(b, m, T_, e, 2 * math.ceil(R * k), dep, Paint(shroud))

    def face(f):
        for j in range(f.h):
            for i in range(f.w):
                r = math.hypot(i + .5 - f.w / 2, j + .5 - f.h / 2)
                f.set(i, j, T("stainless", -.6) if r > R - 1.7 else T("white", -.6 if r > R - 2.7 else 1.1))
    for paint, dist, tt in ((Paint(face), d1 - .4, t), (fill("graphite", 1), d0 + .5, tuple(-j for j in t))):
        nn = cross(tt, up)
        sheet(b, [(C, y, C)[j] + e[j] * dist - nn[j] * .5 for j in range(3)], tt, up, 2 * R, 2 * R, round_cap(paint, R, n))


def truss(b, r, y0, y1, bay):
    """Four laced faces of a square mast; the legs are drawn in."""
    def lace(f):
        for y in range(f.h):
            k, z = (y % bay) / bay * f.w, y // bay % 2
            for x in range(f.w):
                leg = min(x, f.w - 1 - x)
                g = abs(x + .5 - k) if z else abs(f.w - x - .5 - k)
                f.set(x, y, T("stainless", 1 if leg == 0 else 0) if leg < 2 else T("stainless", .2) if y % bay == 0 else T("galv", .8) if g < 1.5 else None)
    p = Paint(lace)
    a, z = C - r, C + r
    for lo, hi, on in (((a, a), (z, a + 1), ("north", "south")), ((a, z - 1), (z, z), ("north", "south")),
                       ((a, a), (a + 1, z), ("east", "west")), ((z - 1, a), (z, z), ("east", "west"))):
        b.box((lo[0], y0, lo[1]), (hi[0], y1, hi[1]), p, only=on, solid=False).facet = "lrtb"


def clamps(f):
    """Copper flanges where the lengths of waveguide join."""
    for y in range(8, f.h, 17):
        f.rect(0, y, f.w, 3, T("copper", 1.2))


def collar(b, r, y, h=4):
    b.box((C - r, y, C - r), (C + r, y + h, C + r), fill("graphite", 1.8), side=fill("graphite", 1.8) + bolts(y=1, pitch=5), up=fill("graphite", 2))


def beacon():
    m = Model("beacon", (3, 3), "none", res=32, contact=0, pose={"work": .4})
    b = m.part("body")
    gr = fill("graphite", 1)
    # steel cross on four jacks
    for a in (45, -45):
        b.box((44, 4, -9), (52, 11, 105), gr + shade(0, 1, 120, 5, -.8), up=gr + bolts(x=1, pitch=8) + bolts(x=-2, pitch=8), solid=False, rot=("y", a, (48, 4, 48)))
    for x in (9, 87):
        for z in (9, 87):
            b.box((x - 7, 0, z - 7), (x + 7, 3, z + 7), fill("char", .3), up=fill("char", .7) + bolts(y=2, pitch=9, start=2) + bolts(y=-3, pitch=9, start=2))
            b.box((x - 3, 3, z - 3), (x + 3, 15, z + 3), fill("stainless", -.6) + slots((.4, -1)), up=fill("stainless", .4))
    # equipment cabinet: modules and a cooling fan on every wall
    pale = fill("radome", .5)
    b.box((25, 3, 25), (71, 11, 71), gr, side=gr + shade(0, 0, 99, 1, .9) + pocket(6, 29, y=2, w=11, c="radome"))

    def bay(f):
        f.rect(5, 5, 17, 20, T("graphite", -.6))
        for k in range(3):
            x = 6 + k * 5
            f.rect(x, 6, 4, 18, T("stainless", -.4)), f.rect(x, 6, 1, 18, T("stainless", .7))
            f.rect(x + 1, 8, 2, 5, ("cold", 5, 1)), f.rect(x + 1, 15, 2, 1, ("go", 0, 1)), f.rect(x + 1, 19, 2, 3, T("graphite", 1))
        for y in range(2, 20):
            for x in range(25, 41):
                r = math.hypot(x - 32.5, y - 10.5)
                if r < 7.4:
                    f.set(x, y, T("graphite", -2 if r < 6.4 else 1.6))
    wall = pale + hseam(1) + Paint(bay) + text("4.2T", 25, 20, "ink")
    b.box((27, 11, 27), (69, 38, 69), pale, side=wall)
    b.box((25, 38, 25), (71, 42, 71), pale, side=pale + light(0, 1, 46, 2, "cold", 6), up=pale + frame("radome", .9, 2) + box(None, None, 30, 30, "graphite", 1.4), down=gr)
    for s, piv, ax in (("south", (60, 27, 70), (0, 0, 1)), ("north", (36, 27, 26), (0, 0, 1)), ("east", (70, 27, 36), (1, 0, 0)), ("west", (26, 27, 60), (1, 0, 0))):
        g = m.part("fan-" + s, anim=anim("spin", piv, ax, "work", scale=120))
        lo, hi = [v - 6 for v in piv], [v + 6 for v in piv]
        k = 2 if ax[2] else 0
        lo[k], hi[k] = (69, 70) if s in ("south", "east") else (26, 27)
        g.box(lo, hi, None, only=(s,), solid=False, **{s: fan("stainless", -.8, 5)})
    # the mast: two lattice sections, one out of the other
    truss(b, 11, 42, 84, 14)
    truss(b, 8, 84, 132, 12)
    collar(b, 13, 42, 3)
    collar(b, 13, 82)
    for a in AX:                                                  # a waveguide for each horn, down to the cabinet
        e, t = way(a)
        c = [round(C + e[j] * 13) for j in (0, 2)]
        b.box((c[0] - 1, 42, c[1] - 1), (c[0] + 1, Y0 + 1, c[1] + 1), None, side=fill("graphite", 2) + Paint(clamps))
    # a drum under each horn, a guy to each corner of the collar
    for a in AX:
        drum(b, a, 111, 13, 16, 30)
        e, t = way(a)
        bar(b, [C + 8 * e[0], 102, C + 8 * e[2]], [C + 17 * e[0], 102, C + 17 * e[2]], fill("graphite", 1.8), 4)
    for a in DIAG:
        e, t = way(a)
        bar(b, (C + 54 * e[0], 13, C + 54 * e[2]), (C + 17 * e[0], 85, C + 17 * e[2]), fill("graphite", 2.8), 1)
    # working platform: a ring of grating with a rail
    annulus(b, (C, C), 24, 8, 131, up=fill("galv", .2) + grate(), down=fill("graphite", 1), n=8)
    cone(b, (C, C), 24, 24, 129, 132, fill("graphite", 2), n=8)
    # crown
    for a in AX:
        horn(b, a)
    b.box((45, 132, 45), (51, 180, 51), None, side=brushed(-.4), up=gr)
    b.box((47, 180, 47), (49, 192, 49), fill("stainless", .4))
    m.part("lamp").box((46, 192, 46), (50, 196, 50), fill("red"), glow=True)
    return m


def models():
    return [beacon()]
