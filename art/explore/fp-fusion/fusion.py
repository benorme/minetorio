"""The last power plant. Reactor: a field tokamak, bolted together from eight
sectors: a stainless ring vessel, eight D-shaped coils over it, a hoop coil round
their shoulders and a solenoid through the middle. Generator: the same coils and
the same light, unrolled: a straight plasma channel in a row of ring magnets."""
import math
from kit import Model, anim
from kit.paint import Face, Paint, at, solid
import painters
from painters import (T, noise, add, bars, bolts, box, brushed, chequer, door, fan, fill, frame, grate, hazard, hseam, light, louvre, plate, pocket,
                      porcelain, rail, shade, text, vseam)
from shapes import annulus, boom, cone, handrail, hcyl, ladder_at, lamp, lug, ring_, round_cap, sheet, skid, vcyl

painters.ERA["fusion-reactor"] = painters.LATE
painters.ERA["fusion-generator"] = painters.LATE
C = (96, 96)
G = "plasma"
OL = "kiosk"


# ---- the light -----------------------------------------------------------------------
def heat(k):
    """The plasma behind glass: k is 0 in the middle of the ring, 1 at its edge."""
    return G, 6 if k < .2 else 5 if k < .38 else 4 if k < .55 else 3 if k < .72 else 2 if k < .9 else 1, 1


# ---- plumbing: one plasma port, the same on both machines ------------------------------
def disc(b, axis, c, r, a, way, paint, n=8):
    """A flat round end across `axis` at a, facing `way` (+1 or -1)."""
    y, q = c
    lo, hi = ((a, y - r, q - r), (a + 1, y + r, q + r)) if axis == "x" else ((q - r, y - r, a), (q + r, y + r, a + 1))
    ends = ("west", "east") if axis == "x" else ("north", "south")
    b.box(lo, hi, None, solid=False, **{ends[way > 0]: round_cap(paint, r - .35, n), ends[way < 0]: round_cap(fill("char", -2), r - .35, n)}).facet = "lrtb"


def round_(r, m, d, lit=False):
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                if math.hypot(x + .5 - f.w / 2, y + .5 - f.h / 2) < r:
                    f.set(x, y, (m, d, 1) if lit else T(m, d))
    return Paint(fn)


def ring_bolts(r, n, m="steel", d=1.6, w=1):
    def fn(f):
        for k in range(n):
            a = math.tau * (k + .5) / n
            x, y = f.w / 2 + r * math.sin(a), f.h / 2 + r * math.cos(a)
            f.rect(math.floor(x), math.floor(y), w, w, T(m, d))
    return Paint(fn)


MOUTH = fill("char", .9) + ring_bolts(10.4, 8) + round_(9.4, "rubber", 0) + round_(8, "ink", 0) + round_(6.6, G, 1, True) + round_(5, G, 3, True) + round_(3, G, 5, True) + round_(1.5, G, 6, True)
DRY = fill("char", .9) + ring_bolts(10.4, 8) + round_(9.4, "rubber", 0) + round_(8, "ink", 0)


def coupling(b, axis, q, edge, way, mouth=MOUTH, w=6):
    """The clamp at the tile's edge, the size of the field pipe's own."""
    a0, a1 = (edge - w, edge) if way > 0 else (edge, edge + w)
    hcyl(b, axis, (12, q), 12, a0, a1, lambda a: ("char", 1.2 if a in (0, w - 1) else .4), n=8, under=False)
    disc(b, axis, (12, q), 12, a1 - 1 if way > 0 else a0, way, mouth)
    disc(b, axis, (12, q), 12, a0 if way > 0 else a1 - 1, -way, fill("char", .5))


def collar(b, axis, q, a0, a1, faces=(1, -1)):
    """A focusing magnet round the pipe: copper turns between black cheeks."""
    L = a1 - a0
    hcyl(b, axis, (12, q), 12, a0, a1, lambda a: ("char", .6) if a in (0, L - 1) else ("copper", (.4, -.9)[a % 2]), n=8, under=False)
    for way in faces:
        disc(b, axis, (12, q), 12, a1 - 1 if way > 0 else a0, way, fill("char", .5))


def barrel(b, axis, c, r, a0, a1, tone, n=16, low=0):
    """A lying pipe in flats, `low` of them below its middle on each side; the
    ones that face the ground are left out."""
    y, q = c
    w = 2 * round(r * math.tan(math.pi / n))
    t = (1, 0, 0) if axis == "x" else (0, 0, 1)
    lat = (0, 0, 1) if axis == "x" else (1, 0, 0)
    skin = Paint(lambda f: [f.set(i, j, v if len(v) == 3 else T(*v)) for i in range(f.w) for v in (tone(i),) for j in range(f.h)] and None)
    for k in range(-low, n // 2 + 1 + low):
        a = math.tau * k / n
        nn = tuple(lat[i] * math.cos(a) + (math.sin(a) if i == 1 else 0) for i in range(3))
        u = (nn[1] * t[2] - nn[2] * t[1], nn[2] * t[0] - nn[0] * t[2], nn[0] * t[1] - nn[1] * t[0])
        m = (a0 + a1) / 2
        C_ = (m, y, q) if axis == "x" else (q, y, m)
        sheet(b, [C_[i] + nn[i] * (r - .5) for i in range(3)], t, u, a1 - a0, w, skin).facet = "tb"
    e = round(r * .7)
    lo, hi = ((a0, y - e, q - e), (a1, y + e, q + e)) if axis == "x" else ((q - e, y - e, a0), (q + e, y + e, a1))
    b.box(lo, hi, None)


def duct(q, glow):
    """Stainless pipe; `glow` lists (from, to) of its quartz spools."""
    def side(a):
        a += q
        for lo, hi in glow:
            if lo <= a < hi:
                return (G, 5 if lo + 1 < a < hi - 2 else 3, 1)
            if a in (lo - 1, hi):
                return "char", -.6
        return "stainless", -.1 - 1.3 * (a % 24 == 3) + .5 * (a % 24 == 4)
    return side


def port(b, axis, q, edge, way, reach):
    """Edge coupling, quartz spool, magnet collar, and the pipe back into the vessel."""
    s = lambda a: edge - way * a                                              # noqa: E731
    lo, hi = sorted((s(5), s(reach)))
    barrel(b, axis, (12, q), 10, lo, hi, duct(lo, [sorted((s(9), s(15)))]))
    coupling(b, axis, q, edge, way)
    collar(b, axis, q, *sorted((s(18), s(28))))


# ---- a coil drawn as one flat plate ----------------------------------------------------
def polar(k):
    a = math.tau * k / 16
    return (math.sin(a), 0, math.cos(a)), (math.cos(a), 0, -math.sin(a))


def seg_dist(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    t = max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (dx * dx + dy * dy)))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy), t * math.hypot(dx, dy)


def line_dist(p, pts):
    best, run_ = (1e9, 0), 0
    for a, b in zip(pts, pts[1:]):
        d, s = seg_dist(p, a, b)
        if d < best[0]:
            best = d, run_ + s
        run_ += math.dist(a, b)
    return best


def inside(p, poly):
    x, y = p
    hit = False
    for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1]):
        if (y0 > y) != (y1 > y) and x < (x1 - x0) * (y - y0) / (y1 - y0) + x0:
            hit = not hit
    return hit


def winding(d_out, d_in, s, pitch):
    """Across a coil's cheek, outside to inside: case, turns, case; a clamp every so often."""
    if s % pitch < 4:
        return T(OL, .5 if s % pitch >= 1 else 1.1) if d_out > 1 else T(OL, 1.2)
    if s % pitch < 5:
        return T("oil", 0)
    if d_out < 2:
        return T(OL, .7)
    if d_out < 3.4 or d_in < 1.2:
        return T("char", -.8)
    if d_in < 2.6:
        return T("char", .7)
    return T("copper", (.2, .2, -.1, -1.3)[int(d_out - 3.4) % 4])


OUT = [(20, 106), (46, 106), (72, 94), (88, 70), (92, 46), (88, 22), (80, 8)]
INN = [(20, 91), (42, 91), (61, 82), (74, 64), (77, 46), (74, 24), (68, 8)]


def flank(flip):
    poly = OUT + INN[::-1]

    def fn(f):
        for j in range(f.h):
            for i in range(f.w):
                p = (20 + (f.w - 1 - i if flip else i) + .5, 106 - j - .5)
                (a, s), (b_, _) = line_dist(p, OUT), line_dist(p, INN)
                if inside(p, poly):
                    f.set(i, j, winding(a, b_, s, 27))
                else:
                    f.set(i, j, None)
    return Paint(fn)


def dark(paint):
    """The same outline, unlit: the inside of a cheek."""
    def fn(f):
        paint(f)
        for row in f.px:
            row[:] = [t and T("char", -2) for t in row]
    return Paint(fn)


def d_coil(b, k, rungs=False):
    no = text("%d" % (k // 2 + 1), 7, 12)
    """One D-shaped coil, at k sixteenths of a turn from the south."""
    e, t = polar(k)
    P = lambda r, y, h=0: [C[0] + e[0] * r + t[0] * h, y, C[1] + e[2] * r + t[2] * h]       # noqa: E731
    w = 16
    for way in (1, -1):
        sheet(b, P(56, 57, way * (w / 2 - .5)), tuple(-way * v for v in e), (0, 1, 0), 72, 98, flank(way > 0))
        sheet(b, P(56, 57, way * (w / 2 - .5)), tuple(-way * v for v in e), (0, 1, 0), 72, 98, None, dark(flank(way < 0)), raw=True)
    case = fill(OL, .2) + box(0, 0, 2, 200, OL, .9) + box(-1, 0, 2, 200, OL, .9) + box(4, 0, 8, 200, "char", .1) + bolts(x=1, pitch=6) + bolts(x=-2, pitch=6)
    if rungs:
        case = case + Paint(lambda f: [f.rect(3, y, 10, 1, T("safety", .6)) for y in range(2, f.h, 5)] and None)
    for pts, inner in ((OUT, False), (INN, True)):
        for i, (p, q) in enumerate(zip(pts, pts[1:])):
            if inner and i == 0:
                continue
            L = math.dist(p, q)
            d = (q[0] - p[0]) / L, (q[1] - p[1]) / L
            n = (d[1], -d[0]) if inner else (-d[1], d[0])
            u = [-(e[a] * d[0]) - (d[1] if a == 1 else 0) for a in range(3)]
            nn = [e[a] * n[0] + (n[1] if a == 1 else 0) for a in range(3)]
            tt = (u[1] * nn[2] - u[2] * nn[1], u[2] * nn[0] - u[0] * nn[2], u[0] * nn[1] - u[1] * nn[0])
            m = P((p[0] + q[0]) / 2 - n[0] * .5, (p[1] + q[1]) / 2 - n[1] * .5)
            sheet(b, m, tt, u, w, round(L + .3), fill("char", -.4) if inner else case + no if i == 2 and not rungs else case).facet = "tb"


# ---- the vessel --------------------------------------------------------------------------
def wall(f):
    """The equator, unrolled: a tall quartz port in every gap between coils."""
    brushed(.1)(f)
    hseam(3, -5)(f), bolts(y=1, pitch=5)(f), bolts(y=-3, pitch=5)(f)
    g = f.w // 16
    for i in range(16):
        x0 = i * g
        for y in range(f.h):
            add(f, x0, y, -1.2)


def porthole(f):
    """An equatorial port: bolted frame, one shutter bar, the ring glowing behind it."""
    fill("char", .7)(f)
    for x in range(1, f.w, 4):
        f.set(x, 1, T("steel", 1.4)), f.set(x, f.h - 2, T("steel", 1.4))
    for y in range(5, f.h - 3, 5):
        f.set(1, y, T("steel", 1.4)), f.set(f.w - 2, y, T("steel", 1.4))
    for y in range(3, f.h - 3):
        for x in range(3, f.w - 3):
            corner = (x in (3, f.w - 4)) + (y in (3, f.h - 4)) == 2
            rim = x in (3, f.w - 4) or y in (3, f.h - 4)
            f.set(x, y, T("char", .7) if corner else T("ink", 0) if rim or x == f.w // 2 else heat(abs(y + .5 - f.h / 2) / (f.h / 2 - 3)))


def shoulder(i):
    """An upper gore: a quartz window between coils, plain plate under them."""
    if i % 2 == 0:
        return brushed(-.4) + hseam(6)

    def fn(f):
        brushed(.3)(f)
        for y in range(f.h):
            k = (y + .5) / f.h
            half = (38 + 27 * k) * .1989
            for x in range(f.w):
                a = half - abs(x + .5 - f.w / 2)
                if a < 0:
                    continue
                if 2.4 < a and 4 <= y < f.h - 4:
                    if a < 3.6 or y in (4, f.h - 5):
                        f.set(x, y, T("ink", 0))
                    elif y in (14, 24):
                        f.set(x, y, T("char", .8))
                    else:
                        f.set(x, y, heat(abs(k - .5) / .44))
                elif 1.2 < a and (y % 5 == 2):
                    f.set(x, y, T("steel", 1.6))
    return Paint(fn)


def top_plate(f):
    fill("stainless", -.5)(f)
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            r = math.hypot(x + .5 - c, y + .5 - c)
            if 33 < r < 34.2:
                add(f, x, y, -1.4)


def hoop(i):
    """A gore of the hoop coil's top: turns, with a clamp over every D coil."""
    s = fill("copper", .2) + hseam(2, 5) + box(0, 0, 60, 1, "char", .7) + box(0, -1, 60, 1, "char", .9)
    return s + box(None, 0, 12, 60, "oil", 0) + box(None, 0, 10, 60, OL, .5) + bolts(x=15, pitch=6, start=2) + bolts(x=21, pitch=6, start=2) if i % 2 == 0 else s


def hoop_side(i):
    s = fill("copper", .3) + hseam(2, 5) + box(0, 0, 60, 1, "char", .9) + box(0, -1, 60, 1, "char", -.6)
    return s + box(None, 0, 12, 8, OL, .4) + bolts(x=14, pitch=4, start=2) + bolts(x=22, pitch=4, start=2) if i % 2 == 0 else s


def breech(f):
    """The fuel breech: a round interrupted-thread door with its lever."""
    cx, cy = f.w / 2, 11.5
    for y in range(f.h):
        for x in range(f.w):
            dx, dy = x + .5 - cx, y + .5 - cy
            r = math.hypot(dx, dy)
            a = math.atan2(dy, dx) % (math.pi / 3)
            if r < 9.2:
                f.set(x, y, T("char", .9 if r > 8 else -2))
            if r < 7.2:
                f.set(x, y, T("stainless", -.4 + (.6 if dy < -3 else 0) - (1.5 if 4.4 < r < 6.4 and a < .5 else 0)))
            if r < 2.2:
                f.set(x, y, T("char", -.5))
    f.rect(int(cx) - 1, 11, 9, 2, T("steel", 1)), f.rect(int(cx) + 7, 10, 2, 4, T("safety", .4))


def sunk(cx, cy):
    """A pipe mouth drawn into a flat casting."""
    def fn(f):
        g = MOUTH(Face(24, 24, pal=f.pal))
        for y in range(24):
            for x in range(24):
                if math.hypot(x - 11.5, y - 11.5) < 11.4 and g.px[y][x] is not None:
                    f.set(cx - 12 + x, cy - 12 + y, g.px[y][x])
    return Paint(fn)


def flat(b, c, r, r0, y, up=None, down=None, n=16):
    """An annulus tucked a hair inside the walls it closes."""
    cut = lambda p: p and ring_(round_cap(p, r - .5, n), r0 + .3, n)            # noqa: E731
    b.box((c[0] - r, y, c[1] - r), (c[0] + r, y + 1, c[1] + r), None, solid=False, up=cut(up), down=cut(down)).facet = "lrtb"


def reactor():
    m = Model("fusion-reactor", (6, 6), "none", res=32, contact=0, pose={"work": .3})
    b = m.part("body")
    # the bed: four skids bolted at the cross, open grating between the pipes
    floor = fill("graphite", 1.2) + frame("graphite", 2, 5) + vseam(93) + hseam(93)
    pk = pocket(68, -80, y=1, h=5, w=12, c=OL) + text("TK1", 8, 1) + text("96 T", -28, 1) + shade(94, 0, 2, 8, -1.5)
    skid(b, (2, 2), (190, 190), 0, 8, "graphite", up=floor, ns=pk, ew=pk, d=1)
    # ring vessel
    cone(b, C, 48, 65, 8, 26, brushed(-1))
    vcyl(b, C, 65, 26, 60, Paint(wall), n=16)
    cone(b, C, 65, 38, 60, 84, shoulder)
    for k in range(1, 16, 2):
        b.box((87, 29, 160), (105, 57, 165), fill("char", .3), south=Paint(porthole), only=("south", "east", "west", "up", "down"), solid=False, rot=("y", k * 22.5, (96, 0, 96)))
    annulus(b, C, 38, 18, 83, up=Paint(top_plate))
    # eight coils, the hoop round their shoulders, the solenoid in the middle
    for k in range(0, 16, 2):
        d_coil(b, k, rungs=k == 0)
    cone(b, C, 90, 90, 82, 90, hoop_side, inside=fill("char", -1))
    cone(b, C, 80, 80, 82, 90, None, inside=fill("char", 0))
    cone(b, C, 90, 80, 90, 90, hoop)
    cone(b, C, 80, 90, 82, 82, lambda i: fill(OL, -.6) if i % 2 == 0 else fill("char", -.3))
    vcyl(b, C, 15, 84, 126, fill("copper", .1) + Paint(lambda f: [add(f, x, y, -1.8) for y in range(0, f.h, 3) for x in range(f.w)] and None) + box(0, 14, 400, 3, "char", .5) + box(0, 30, 400, 3, "char", .5), n=16)
    vcyl(b, C, 20, 126, 133, fill(OL, .3) + bolts(y=1, pitch=5) + hseam(4), fill(OL, .5) + ring_bolts(17, 16, w=2) + round_(12, "char", .4) + ring_bolts(9.5, 8), n=16, rim=False)
    flat(b, C, 20, 14, 126, down=fill("char", -.6))
    for x, z, al in ((96, 80, "x"), (96, 110, "x"), (81, 96, "z"), (109, 96, "z")):
        lug(b, x, 133, z, al, "steel", .4)
    # service deck on the coils' flat tops
    flat(b, C, 34, 14, 108, up=fill("char", .7) + grate(), n=8)
    cone(b, C, 34, 34, 105, 109, fill("char", .8) + bolts(y=1, pitch=6), n=8)
    for k in range(8):
        a = math.tau * k / 8
        e, t = (math.sin(a), 0, math.cos(a)), (math.cos(a), 0, -math.sin(a))
        if k:                                                # the gate is over the rungs
            sheet(b, (C[0] + e[0] * 33, 117.5, C[1] + e[2] * 33), t, (0, 1, 0), 28, 17, rail(post=9), rail(post=9))
    # eight plasma ports
    for q in (48, 144):
        for axis in "xz":
            port(b, axis, q, 192, 1, 56), port(b, axis, q, 0, -1, 56)
    # a breech in the middle of every side, under the coil's foot
    f_ = fill(OL, .3) + Paint(breech) + light(3, 8, 2, 4, "go", 0) + text("FUEL", 10, 21, "stencil", .4) + hazard(0, -3, 34, 3, 3)
    s_ = fill(OL, .1) + hseam(4) + Paint(lambda f: [f.rect(8, y, 9, 1, T("safety", .4)) for y in range(5, f.h, 5)] and None)
    for lo, hi, d in (((79, 8, 164), (113, 38, 189), "south"), ((79, 8, 3), (113, 38, 28), "north"), ((164, 8, 79), (189, 38, 113), "east"), ((3, 8, 79), (28, 38, 113), "west")):
        b.box(lo, hi, s_, **{d: f_}, up=fill(OL, .5) + frame(OL, .9, 1))
    # corners: two converter cabinets with their fans, two helium flasks piped to the solenoid
    for n, (x, z) in enumerate(((164, 164), (4, 4))):
        c = fill(OL, .2) + hseam(3)
        dr = c + door(4, 6, 16, 28, vent=9) + light(-4, 4, 3, 2, "go", 0)
        b.box((x, 8, z), (x + 24, 46, z + 24), c, south=dr, north=dr, east=c + louvre(4, 8, 16, 12) + text("V1", 8, 24), west=c + louvre(4, 8, 16, 12) + text("V2", 8, 24), up=fill("graphite", -.5) + frame(OL, .6, 2))
        r = m.part("fan%d" % n, anim=anim("spin", (x + 12, 0, z + 12), (0, 1, 0), "work", scale=360))
        r.box((x + 2, 46, z + 2), (x + 22, 47, z + 22), fan("steel", -.2, 6), only=("up",), solid=False)
    for x, z in ((158, 158), (26, 26)):                           # the bus duct that feeds the hoop
        b.box((x, 46, z), (x + 8, 88, z + 8), fill("char", .5) + hseam(12, 28) + bolts(y=2, pitch=5) + box(0, -7, 8, 7, OL, .4), up=fill(OL, .5))
    for x, z in ((176, 16), (16, 176)):
        s = 1 if x > 96 else -1
        vcyl(b, (x, z), 12, 8, 60, brushed(.5) + hseam(10, 40) + box(0, 14, 100, 6, OL, .6) + shade(0, 44, 100, 8, -.4) + text("HE", 42, 26, "ink", 0), n=8)
        cone(b, (x, z), 12, 5, 60, 67, brushed(.3), n=8)
        vcyl(b, (x, z), 5, 66, 80, fill("char", .5) + bolts(y=1, pitch=2) + bolts(y=9, pitch=2), fill("steel", 0) + box(None, None, 4, 4, "char", 0), n=8, rim=False)
        boom(b, (x, 74, z), (x - s * 21, 74, z + s * 21), 6, 6, brushed(.4) + hseam(14))
    lamp(b, (94, 133, 94), (98, 137, 98), "red", 0)
    return m


# ---- the generator -----------------------------------------------------------------------
AX = (48, 46)                                       # the channel's axis: x and y


def octagon(hw, hh, ch):
    x, y = AX
    return [(x - ch0, y + s * hh) if a == "h" else (x + s * hw, y + ch0) for a, s, ch0 in (
        ("h", 1, hw - ch), ("h", 1, ch - hw), ("v", 1, hh - ch), ("v", 1, ch - hh), ("h", -1, ch - hw), ("h", -1, hw - ch), ("v", -1, ch - hh), ("v", -1, hh - ch))]


RIB, BORE = octagon(32, 32, 19), octagon(20, 20, 11.7)


def rib_flank(flip):
    def fn(f):
        for j in range(f.h):
            for i in range(f.w):
                p = (16 + (f.w - 1 - i if flip else i) + .5, 78 - j - .5)
                (a, s), (c, _) = line_dist(p, RIB + RIB[:1]), line_dist(p, BORE + BORE[:1])
                if inside(p, RIB) and not inside(p, BORE):
                    f.set(i, j, winding(a, c, s + 11, 26.5))
                else:
                    f.set(i, j, None)
    return Paint(fn)


def rib(b, z0, z1, no):
    """One ring magnet, its two cheeks drawn whole, seven plates round it."""
    b.box((16, 14, z0), (80, 78, z1), None, north=rib_flank(True), south=rib_flank(False), solid=False).facet = "lrtb"
    b.box((16, 14, z0), (80, 78, z0 + 1), None, south=dark(rib_flank(False)), solid=False).raw = True
    b.box((16, 14, z1 - 1), (80, 78, z1), None, north=dark(rib_flank(True)), solid=False).raw = True
    w = z1 - z0
    case = fill(OL, .2) + box(0, 0, 2, 200, OL, .9) + box(-1, 0, 2, 200, OL, .9) + box(3, 0, w - 6, 200, "char", .1) + bolts(x=1, pitch=6) + bolts(x=-2, pitch=6)
    for i, (p, q) in enumerate(zip(RIB, RIB[1:] + RIB[:1])):
        if i == 4:                                  # it lies on this one
            continue
        L = math.dist(p, q)
        d = (q[0] - p[0]) / L, (q[1] - p[1]) / L
        n = (-d[1], d[0], 0)
        u = (-d[0], -d[1], 0)
        t = (u[1] * n[2] - u[2] * n[1], u[2] * n[0] - u[0] * n[2], u[0] * n[1] - u[1] * n[0])
        m = ((p[0] + q[0]) / 2 - n[0] * .5, (p[1] + q[1]) / 2 - n[1] * .5, (z0 + z1) / 2)
        sheet(b, m, t, u, w, round(L + .3), case + (text("%d" % no, 3, 5) if i in (2, 6) else Paint(lambda f: None))).facet = "tb"
    b.box((26, 24, z0 + 1), (70, 68, z1 - 1), None)
    lug(b, 48, 78, z0 + w // 2 - 1, "x", "steel", .4)


def channel(z0, z1, gaps, seed=1):
    """A flat of the channel, seen from outside, south at the foot of the sheet:
    quartz in every gap between magnets, the stream drawn out along it."""
    def fn(f):
        brushed(-.3)(f)
        for y in range(f.h):
            z = z0 + y
            for lo, hi in gaps:
                if lo <= z < hi:
                    for x in range(f.w):
                        n = noise(x * 5, y, 17, seed) + .16 * (noise(x * 7, y, 7, seed + 3) - .5)
                        e = min(x, f.w - 1 - x, z - lo, hi - 1 - z)
                        g = 6 if n > .68 else 5 if n > .5 else 4 if n > .3 else 3
                        f.set(x, y, T("char", .9) if x in (0, f.w - 1) or z == (lo + hi) // 2 else T("ink", 0) if e == 0 else (G, g - (e == 1), 1))
    return Paint(fn)


def generator():
    m = Model("fusion-generator", (3, 5), "none", res=32, contact=0, pose={"work": .3})
    b = m.part("body")
    # one spine skid on cross bearers, both manifolds lying outside it
    skid(b, (27, 4), (69, 156), 0, 8, "graphite", up=fill("graphite", 1.2) + chequer(), ns=pocket(5, -16, y=1, h=5, w=11, c=OL), d=1)
    for z in (24, 100, 132):
        b.box((3, 0, z), (93, 4, z + 9), fill("char", .1) + bolts(y=1, pitch=8), up=fill("char", .5) + bolts(y=2, pitch=8) + bolts(y=-3, pitch=8))
    gl = [(147, 153), (106, 113)]
    for x in (16, 80):
        barrel(b, "z", (12, x), 10, 5, 155, duct(5, gl), low=1)
        coupling(b, "z", x, 160, 1), coupling(b, "z", x, 0, -1, DRY)
        collar(b, "z", x, 117, 127)
        b.box((x - 11, 3, 24), (x + 11, 25, 33), fill("char", .5) + bolts(y=2, pitch=6, d=1.6) + bolts(y=-4, pitch=6, d=1.6), up=fill("char", .8) + box(None, None, 6, 5, "valve", 0))
        # both side ports come out of one cast block, square so that nothing here reads as a wheel
        x0, d = (68, "east") if x > 48 else (0, "west")
        cast = fill("char", .6) + hseam(4) + bolts(y=1, pitch=6, d=1.6) + vseam(28)
        b.box((x0, 1, 35), (x0 + 28, 25, 93), cast, up=cast + frame("char", 1.1, 1), only=("up", "east", "west", "north", "south"),
              **{d: cast + sunk(13, 13) + sunk(45, 13)})
    barrel(b, "z", (12, 48), 10, 5, 12, duct(5, []))
    coupling(b, "z", 48, 0, -1)
    # the channel and its four ring magnets
    b.box((34, 8, 38), (62, 15, 136), fill("char", .2) + bolts(y=2, pitch=8), only=("east", "west", "south"))
    Z = [42, 71, 100, 129]
    gaps = [(z + 8, z + 29) for z in Z[:-1]]
    for i in range(1, 8):                           # all but the flat underneath
        a = math.tau * i / 8
        n = (math.sin(a), -math.cos(a), 0)
        u = (0, 0, -1)
        t = (u[1] * n[2] - u[2] * n[1], u[2] * n[0] - u[0] * n[2], u[0] * n[1] - u[1] * n[0])
        sheet(b, (AX[0] + n[0] * 19.5, AX[1] + n[1] * 19.5, 91), t, u, 17, 110, channel(36, 146, gaps, i)).facet = "lrtb"
    b.box((34, 32, 36), (62, 60, 146), None)
    for i, z in enumerate(Z):
        rib(b, z, z + 8, i + 1)
    # inlet: the two manifolds rise to the channel's south end
    for s in (-1, 1):
        boom(b, (48 + s * 32, 15, 146), (48 + s * 10, 42, 146), 14, 14, brushed(.1) + hseam(6, 26) + bolts(y=4, pitch=4) + bolts(y=29, pitch=4))
    vcyl_end = brushed(-.2) + ring_bolts(15, 12) + round_(10.4, "char", .7) + ring_bolts(9.4, 8) + round_(8, "ink", 0) + round_(7, G, 2, True) + round_(5.6, G, 4, True) + round_(3.6, G, 5, True) + round_(2, G, 6, True)
    disc(b, "z", (46, 48), 20, 145, 1, fill("char", .6) + ring_bolts(18.4, 16))
    hcyl(b, "z", (46, 48), 17, 145, 156, lambda a: ("char", .9) if a > 6 else ("stainless", .1), n=8, under=True)
    disc(b, "z", (46, 48), 17, 155, 1, vcyl_end)
    # pick-up: a bus bar down each flank, tapped at every gap, into the inverter
    for x0, d in ((80, 1), (13, -1)):
        b.box((x0, 34, 34), (x0 + 3, 41, 138), fill("copper", .2) + bolts(x=14, pitch=9, start=2) + bolts(x=43, pitch=9, start=2) + bolts(x=72, pitch=9, start=2))
        for lo, hi in gaps:
            z = (lo + hi) // 2
            b.box((66 if d > 0 else 16, 35, z - 2), (80 if d > 0 else 30, 38, z + 2), fill("copper", 0))
    # inverter house at the north end, three bushings, two fans
    b.box((28, 8, 9), (68, 28, 38), fill("char", .3) + hseam(3) + bolts(y=1, pitch=6))
    c = fill(OL, .2) + hseam(3)
    b.box((13, 28, 6), (83, 66, 37), c, north=c + louvre(5, 8, 22, 20) + door(29, 5, 16, 31, vent=8) + text("MHD1", 47, 8) + text("31 T", 47, 15) + light(48, 24, 3, 2, "go", 0),
          south=c, east=c + louvre(5, 8, 20, 22), west=c + louvre(5, 8, 20, 22), up=fill(OL, .5) + frame(OL, .9, 1) + at(10, 2, 18, 15, fill("graphite", -.5)) + at(42, 2, 18, 15, fill("graphite", -.5)), down=fill("char", -1))
    handrail(b, (14, 66, 7), (82, 83, 23))
    ladder_at(b, (14, 24, 5), (19, 66, 6))
    for i, x in enumerate((25, 57)):
        r = m.part("fan%d" % i, anim=anim("spin", (x + 7, 0, 15), (0, 1, 0), "work", scale=360))
        r.box((x, 66, 8), (x + 14, 67, 22), fan("steel", -.2, 6), only=("up",), solid=False)
    for x in (26, 48, 70):
        vcyl(b, (x, 29), 5, 66, 96, porcelain(), n=8)
        b.box((x - 3, 66, 26), (x + 3, 95, 32), None, side=fill("porcelain", -2), solid=False).raw = True
        flat(b, (x, 29), 5, -1, 95, up=fill("porcelain", -.5), n=8)
        b.box((x - 4, 96, 25), (x + 4, 98, 33), fill("copper", .2))
        b.box((x - 2, 98, 27), (x + 2, 104, 31), fill("copper", .4))
    return m


def models():
    return [reactor(), generator()]
