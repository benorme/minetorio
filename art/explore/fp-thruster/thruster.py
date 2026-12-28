"""Thruster: a vacuum upper-stage engine, lying in its thrust frame.

Ancestor: the expander-cycle upper-stage engine: a drum of a stage, a thrust
cone, a gimbal, two turbopumps beside a small chamber, a bell cooled through
its own wall as far as the inlet ring and bare carbon beyond it. The drum
sits in an aluminium yoke clamped to the platform; both propellants come in
through the yoke's sides. Built in orbit: no paint, no rust, no skid.

Shells are true sixteen- or eight-sided, laid along any axis by `shell`."""
import math
import painters
from kit import Model, anim
from kit.paint import Paint, at, emit
from painters import NOTHING, T, add, bolts, box, fill, frame, h01, hazard, hseam, ladder, noise, rail, recess, shade, text, vseam, _G
from shapes import boom, lamp, pipe, round_cap, sheet, _cross

painters.ERA["thruster"] = painters.LATE            # clean, whatever its box: nothing rusts up here

X, Z = (1, 0, 0), (0, 0, 1)
UP = (0, 1, 0)
CX, CY = 64, 60                                     # the thrust line


# ---- round work ----------------------------------------------------------------------
def shell(b, A, c, r0, r1, a0, a1, tone, n=16, inner=None, only=None, up=UP, raw=False):
    """`n` flat gores round axis A, r0 at a0 to r1 at a1 (radii across the flats).
    c: a point on the axis. Gore 0 is on top, counting toward the east side for a
    shell along z. `tone(i, s, d)` paints gore i: s px round from its middle, d px
    along from a0. a0 == a1 makes a flat ring, facing on along A if r0 > r1."""
    side = _cross(up, A)
    L = math.hypot(a1 - a0, r1 - r0)
    k = math.tan(math.pi / n)
    w, h = math.ceil(2 * max(r0, r1) * k + .4), max(1, round(L + .4))
    base = [0 if A[j] else c[j] for j in range(3)]
    for i in range(n):
        if only is not None and i not in only:
            continue
        a = math.tau * i / n
        e = [side[j] * math.sin(a) + up[j] * math.cos(a) for j in range(3)]
        t = [-(side[j] * math.cos(a) - up[j] * math.sin(a)) for j in range(3)]
        u = [(e[j] * (r1 - r0) + A[j] * (a1 - a0)) / L for j in range(3)]
        nn = _cross(t, u)
        rm = (r0 + r1) / 2
        C = [base[j] + e[j] * rm + A[j] * (a0 + a1) / 2 - nn[j] * .5 for j in range(3)]

        def cut(fn, sg, i=i):
            if fn is None:
                return None

            def draw(f):
                for y in range(f.h):
                    v = f.h / 2 - y - .5
                    half = (rm + v * (r1 - r0) / L) * k + .55
                    for x in range(f.w):
                        q = x + .5 - f.w / 2
                        if abs(q) <= half:
                            p = fn(i, sg * q, v + L / 2)
                            if p:
                                f.set(x, y, p)
            return Paint(draw)
        q = sheet(b, C, tuple(t), tuple(u), w, h, cut(tone, -1), cut(inner, 1), raw=raw)
        q.clean = True


def disc(b, A, c, r, a, paint, n=16, out=1):
    """A flat end at a along x or z, facing along A (out 1) or back (-1), a px thick."""
    lo, hi = (a - 1, a) if out > 0 else (a, a + 1)
    nm = {(0, 1): "east", (0, -1): "west", (2, 1): "south", (2, -1): "north"}[0 if A[0] else 2, out]
    l, h = [c[j] - r for j in range(3)], [c[j] + r for j in range(3)]
    j = 0 if A[0] else 2
    l[j], h[j] = lo, hi
    b.box(l, h, None, solid=False, **{nm: round_cap(paint, r, n)}).facet = "lrtb"


def rings(*rs):
    """Concentric discs, outermost first: (radius, material, tone)."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                q = math.hypot(x + .5 - f.w / 2, y + .5 - f.h / 2)
                for r, m, d in rs:
                    if q < r:
                        f.set(x, y, T(m, d))
    return Paint(fn)


def core(b, lo, hi):
    """Unseen solid, so that neighbours are shaded by a round thing."""
    b.box(lo, hi, None)


# ---- surfaces ------------------------------------------------------------------------
def flat(m, d=0):
    return lambda i, s, a: T(m, d)


def glyphs(s, k=2):
    """A stencil as a set of (across, down) texels, k px to a stroke."""
    return {(4 * k * q + k * i + a, k * j + c) for q, ch in enumerate(s) for j, r in enumerate(_G[ch]) for i, v in enumerate(r) if v == "#" for a in range(k) for c in range(k)}


def crinkle(x, y, seed=0):
    """Thermal blanket: creased film, no two facets at one angle."""
    v = noise(x, y, 5, seed) + .5 * noise(x + 40, y, 2.6, seed + 1)
    d = 3.6 * (v / 1.5 - .5)
    if abs(noise(x, y, 6, seed + 2) - .5) < .035:
        d += 1.5                                    # a crease catches the light
    return d


def blanket(d0=-.2, tape=13, seed=0):
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                f.set(x, y, T("foil", d0 + crinkle(x, y, seed)))
                if tape and x % tape == tape - 1:
                    f.set(x, y, T("foil", 1.9 if y % 4 else -1.6))
    return Paint(fn)


def tiles(x0, y0, w, h, p=8, seed=0):
    """White insulation tiles, a dark gap round each, no two quite one white."""
    def fn(f):
        W, H = w or f.w - 2 * x0, h or f.h - 2 * y0
        for j in range(H):
            for i in range(W):
                gap = i % p == p - 1 and i < W - 1 or j % p == p - 1 and j < H - 1
                f.set(x0 + i, y0 + j, T("white", -1.5 if gap else .55 + .8 * (h01(i // p, j // p, seed) - .5) + (.3 if j % p == 0 else 0)))
    return Paint(fn)


def plate(d=0):
    """Machined aluminium: a lit flange all round, bolted."""
    return fill("alu", d) + frame("alu", d + .5, 2)


def fins(m="graphite"):
    """Radiator face: black louvres in a thin frame."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                e = min(x, y, f.w - 1 - x, f.h - 1 - y)
                f.set(x, y, T("alu", .4) if e == 0 else T(m, (-1.2, .5, 1.3)[y % 3] - (1.2 if x in (f.w // 3, 2 * f.w // 3) else 0)))
    return Paint(fn)


MARK = glyphs("TH4")


def letter(ch, x, y):
    """One big letter: which fluid the fitting beside it takes."""
    return Paint(lambda f: [f.set(x + i, y + j, T("ink", 0)) for i, j in glyphs(ch)] and None)


def number(x, y):
    """The unit's number, two px to a stroke."""
    return Paint(lambda f: [f.set(x + i, y + j, T("ink", 0)) for i, j in MARK] and None)


def drum(i, s, d):
    """The stage: bolted frames at both ends, tiles between."""
    e = abs(s) > 8.2
    if d < 6 or d > 34:
        q = min(d, 40 - d)
        k = .5 if q < 1 or 5 <= q < 6 else -.2
        if 2 <= q < 4 and int(s + 9) % 6 in (2, 3):
            k += 1.3 if q < 3 else -.9
        return T("alu", k - (.9 if e else 0))
    x, y = d - 6, s + 9
    gap = int(x) % 7 == 6 or e or int(y) == 9
    return T("white", -1.4 if gap else .55 + .9 * (h01(int(x) // 7, i * 3 + (y > 9), 3) - .5))


def cone_skin(i, s, d):
    v = crinkle(s + i * 17, d, 6)
    if abs(s) > 5 and d % 6 < 1:
        v += 1.2                                    # tape
    return T("foil", v - .1)


TUBE = (.75, -.75, .15)


def tubes(z0, tint=False):
    """The cooled wall: hundreds of tubes brazed side by side, hooped."""
    def fn(i, s, d):
        z = z0 + d
        k = -.5 + TUBE[int(math.floor(s + 60)) % 3]
        hoop = (z - 108) % 9
        if hoop < 2:
            return T("steel", .9 if hoop < 1 else .1)
        if hoop < 3:
            k -= 1.3
        if tint and z < 116:
            return T("copper", k - .4)
        if tint and z < 121 and h01(int(s + 40), int(z), 4) < (121 - z) / 5:
            return T("copper", k - .8)
        return T("steel", k)
    return fn


HOOPS = (168, 188, 208)


def carbon(z0):
    """The bare extension: cloth-wound carbon, blued by heat next to the ring,
    three stiffening hoops."""
    def fn(i, s, d):
        z = z0 + d
        k = .9 + .9 * (noise(s + 20 * i, z * 3, 7, 9) - .5) + (.5 if (int(s + 40) - int(z)) % 6 < 2 else 0)
        for h in HOOPS:
            if h <= z < h + 3:
                return T("char", 2.2 if z < h + 1 else 1.1)
            if h + 3 <= z < h + 5:
                k -= 1.3
        if z < 162 and h01(int(s + 40) // 2, int(z), 6) < (162 - z) / 11:
            return T("char", k + .4)
        return T("graphite", k)
    return fn


def lining(z0, wall):
    """Inside the bell, looking up it."""
    def fn(i, s, d):
        z = z0 + d
        if wall == "steel":
            return T("steel", -1.4 + .6 * TUBE[int(math.floor(s + 60)) % 3])
        k = .5 + (.6 if int(s + 40) % 5 == 0 else 0) + (z - 150) / 70
        if any(h <= z < h + 2 for h in HOOPS):
            k -= .9
        return T("graphite", k)
    return fn


# ---- the parts -----------------------------------------------------------------------
BELL = [(108, 9), (116, 19), (128, 29), (146, 39), (180, 48), (228, 54)]


def bell_r(z):
    for (a, p), (c, q) in zip(BELL, BELL[1:]):
        if a <= z <= c:
            return p + (q - p) * (z - a) / (c - a)
    return BELL[-1][1]


def port(b, west, z, fuel):
    """A machined fitting with a round mouth at the footprint's edge, to suit the
    pipe's clamp (r 12). Fuel has a square flange, oxidiser an eight-sided one;
    the colour band runs round the rim, where a joined pipe does not hide it."""
    x0, x1, d = (0, 5, "west") if west else (123, 128, "east")
    mouth = rings((12, "alu", -.5), (10.6, "stainless", .5), (9.2, "rubber", .4), (8.2, "ink", 0))
    if fuel:
        face = fill("alu", .5) + frame("alu", 1.1, 1) + mouth
        pins = Paint(lambda f: [f.set(x, y, T("steel", k)) for x, y, k in ((2, 2, 2), (f.w - 4, 2, 2), (2, f.h - 4, 2), (f.w - 4, f.h - 4, 2), (3, 3, -1.5), (f.w - 3, 3, -1.5), (3, f.h - 3, -1.5), (f.w - 3, f.h - 3, -1.5))] and None)
        band = box(2 if west else 1, 0, 2, 26, "fuelmark", 0)
        b.box((x0, 0, z - 13), (x1, 25, z + 13), fill("alu", .5) + band, up=fill("alu", .8) + band, **{d: face + pins})
    else:
        shell(b, X, (0, 12, z), 12, 12, x0, x1, lambda i, s, a: T("oxmark", 0) if (2 <= a < 4 if west else 1 <= a < 3) else T("alu", .8), n=8, only=(0, 1, 2, 3, 5, 6, 7))
        disc(b, X, (0, 12, z), 12, 0 if west else 128, fill("alu", 1) + mouth, 8, -1 if west else 1)
        core(b, (x0 + 1, 5, z - 7), (x1 - 1, 19, z + 7))


def yoke(b):
    """Box girders round three sides, clamped to the deck, with the ports in them."""
    def side(L):                                    # z runs 2..100 on the long outer faces
        return plate(0) + tiles(3, 4, None, 15, 8, 2) + bolts(y=-3, pitch=6)
    top = plate(.1)
    b.box((4, 0, 3), (124, 28, 35), side(120), up=top + vseam(34, 85), north=side(120) + box(34, 0, 52, 28, "alu", -.2) + bolts(y=3, pitch=6) + hseam(17, x0=34, x1=86) + number(49, 5))
    for x0, x1, s, inn in ((4, 22, "west", "east"), (106, 124, "east", "west")):
        at_ = 5 if s == "west" else 38                 # either way round, fuel is on the reader's left
        skin = side(65) + number(at_, 4) + text("FUEL", at_ - 1, 16, "ink", 0) + text("OX", at_ + 17, 16, "ink", 0)
        b.box((x0, 0, 35), (x1, 24, 100), side(65), **{s: skin, inn: plate(-.3) + hseam(12)}, up=plate(.1) + hseam(20, 44) + bolts(x=1, pitch=6) + bolts(x=-2, pitch=6)
              + letter("F" if s == "west" else "O", 6, 5) + letter("O" if s == "west" else "F", 6, 48),
              south=plate(0) + hazard(2, 3, 14, 6, 3))
        b.box((x0 + 2, 0, 100), (x1 - 2, 7, 109), fill("char", .9), up=fill("char", 1.3) + bolts(y=3, pitch=4, start=3))
        # the saddle the drum's trunnion hangs in
        a, c = (6, 22) if s == "west" else (106, 122)
        web = plate(0) + recess(4, 5, 8, 10)
        b.box((a, 28, 7), (c, 47, 35), plate(.1), north=web, south=web, up=plate(.4))
        b.box((a, 47, 12), (c, 66, 30), plate(.1), north=web, south=web, up=plate(.4) + rings((5, "char", 1), (3.4, "steel", 1.4)))
        lx = a - 1 if s == "west" else c
        b.box((lx, 28, 17), (lx + 1, 66, 25), None, **{s: ladder("safety", -.4)}, solid=False)
    for w in (True, False):
        for z in (17, 80):
            port(b, w, z, w == (z == 17))           # fuel: west front, east middle; oxidiser: the other two


def stage(b):
    c = (CX, CY, 0)
    shell(b, Z, c, 45, 45, 4, 44, drum)
    core(b, (CX - 31, CY - 31, 5), (CX + 31, CY + 31, 43)), core(b, (CX - 42, CY - 16, 5), (CX + 42, CY + 16, 43)), core(b, (CX - 16, CY - 42, 5), (CX + 16, CY + 42, 43))
    shell(b, Z, c, 34, 45, 4, 4, lambda i, s, d: T("alu", .5 if d > 9 else -.2 + (1.2 if 5 <= d < 6 and int(s + 9) % 6 == 2 else 0)))
    hatch = rings((36, "alu", -.9), (33, "foil", .2), (20, "alu", .8), (17, "white", .6), (6, "alu", .4), (4, "glass", 0))
    creases = Paint(lambda f: [f.set(x, y, T("foil", crinkle(x, y, 3))) for y in range(f.h) for x in range(f.w) if 20 <= math.hypot(x + .5 - f.w / 2, y + .5 - f.h / 2) < 33] and None)
    disc(b, Z, c, 35, 5, hatch + creases + box(None, 47, 10, 2, "steel", -1), out=-1)
    shell(b, Z, c, 45, 35, 44, 44, lambda i, s, d: T("alu", .4 if d < 1 else -.4 + (1.2 if 4 <= d < 5 and int(s + 9) % 6 == 2 else 0)))
    shell(b, Z, c, 35, 13, 43, 62, cone_skin)
    core(b, (CX - 22, CY - 22, 43), (CX + 22, CY + 22, 50)), core(b, (CX - 14, CY - 14, 50), (CX + 14, CY + 14, 58))
    # gimbal block
    b.box((CX - 9, CY - 9, 61), (CX + 9, CY + 9, 65), plate(-.2))
    b.box((CX - 4, CY - 8, 65), (CX + 4, CY + 8, 71), fill("char", 1))
    # black radiators on the drum's shoulders
    for sg in (1, -1):
        with b.rotated("z", -40 * sg, (CX, CY, 0)):
            b.box((CX - 17, CY + 48, 6), (CX + 17, CY + 50, 42), fill("graphite", 1), up=fins())
            b.box((CX - 12, CY + 44, 12), (CX + 12, CY + 48, 36), fill("char", 0), only=("north", "south", "east", "west"))
    # grapple fixture on the centre line, over the balance point
    b.box((CX - 7, CY + 45, 17), (CX + 7, CY + 47, 31), plate(.3), up=fill("white", 1) + frame("alu", .6, 1) + box(None, None, 10, 2, "ink", 0) + box(None, None, 2, 10, "ink", 0))
    b.box((CX - 1, CY + 47, 23), (CX + 1, CY + 53, 25), fill("steel", 1.2))
    b.box((CX - 2, CY + 53, 22), (CX + 2, CY + 55, 26), fill("steel", 1.6))
    for x in (CX - 13, CX + 12):                    # hand rails either side of the fixture
        b.box((x, CY + 45, 7), (x + 1, CY + 50, 41), Paint(lambda f: [f.set(i, j, T("safety", .4 if j == 0 else -.4) if j == 0 or i % 11 == 0 else None) for j in range(f.h) for i in range(f.w)] and None), only=("east", "west"), solid=False)
    # running lights: port and starboard
    lamp(b, (8, 66, 14), (11, 69, 17), "red", 0), lamp(b, (117, 66, 14), (120, 69, 17), "go", 0)


def pump(p, x, y, r, z0, z1, m):
    """A turbopump lying beside the chamber: turbine end, barrel, volute."""
    c = (x, y, 0)
    shell(p, Z, c, r - 3, r - 3, z0, z0 + 7, flat("char", 1.2), n=8)
    disc(p, Z, c, r - 3, z0, fill("steel", .6) + rings((3, "ink", 0)), 8, -1)
    shell(p, Z, c, r, r, z0 + 7, z1 - 9, lambda i, s, d: T(m, .2 + (1.1 if int(d) % 6 == 0 else 0) - (.9 if int(d) % 6 == 1 else 0)), n=8)
    disc(p, Z, c, r, z0 + 7, fill(m, .2), 8, -1)
    shell(p, Z, c, r + 3, r + 3, z1 - 9, z1, lambda i, s, d: T("alu", .8 if min(d, 9 - d) < 1 else 0), n=8)
    disc(p, Z, c, r + 3, z1 - 9, fill("alu", .3), 8, -1)
    disc(p, Z, c, r + 3, z1, fill("alu", .2) + rings((r, "alu", -.8), (r - 2, "steel", .4), (3, "char", 0)), 8, 1)
    core(p, (x - r + 2, y - r + 2, z0 + 1), (x + r - 2, y + r - 2, z1 - 1))


def engine(p):
    c = (CX, CY, 0)
    # injector dome, chamber, throat
    shell(p, Z, c, 8, 16, 69, 76, flat("stainless", .2), n=8)
    shell(p, Z, c, 16, 16, 76, 82, lambda i, s, d: T("char", 1.5 if int(s + 9) % 4 == 1 and 2 <= d < 4 else .6), n=8)
    shell(p, Z, c, 16, 12, 82, 82, flat("char", .9), n=8)
    shell(p, Z, c, 12, 12, 82, 100, lambda i, s, d: T("copper", -.6 + TUBE[int(s + 60) % 3] + (1.4 if int(d) % 8 == 7 else 0)), n=8)
    shell(p, Z, c, 12, 9, 100, 108, lambda i, s, d: T("copper", -1 + TUBE[int(s + 60) % 3]), n=8)
    core(p, (CX - 9, CY - 9, 70), (CX + 9, CY + 9, 108))
    # bell
    for k, ((z0, r0), (z1, r1)) in enumerate(zip(BELL, BELL[1:])):
        steel = k < 3
        shell(p, Z, c, r0, r1, z0, z1, tubes(z0, True) if steel else carbon(z0), inner=lining(z0, "steel" if steel else "carbon") if k else None)
    # the coolant's inlet ring, and the lip
    ring = lambda i, s, d: T("stainless", .5 + (.8 if abs(s) > 7.5 else 0) - (.5 if d < 1 else 0))             # noqa: E731
    shell(p, Z, c, 38, 45, 139, 143, ring), shell(p, Z, c, 45, 45, 143, 149, ring), shell(p, Z, c, 45, 40, 149, 153, ring)
    shell(p, Z, c, 54, 57, 222, 224, flat("char", 1)), shell(p, Z, c, 57, 57, 224, 228, flat("char", 1.4))
    shell(p, Z, c, 57, 52, 228, 228, flat("char", 2))
    # turbopumps, and their pipes
    pump(p, 36, 54, 10, 74, 104, "stainless"), pump(p, 91, 56, 8, 78, 104, "stainless")
    pipe(p, [(36, 66, 98), (36, 72, 98), (36, 72, 79), (52, 72, 79)], 4, "galv", .6)
    pipe(p, [(101, 60, 99), (101, 82, 99), (101, 82, 142)], 4, "galv", .6)
    # gimbal actuators: from the drum's frame to the ring
    for sg in (1, -1):
        x = CX + sg * 30
        boom(p, (x, 91, 42), (x, 91, 86), 6, 6, fill("char", .8) + hseam(4, -6, -12))
        p.box((x - 4, 87, 86), (x + 4, 95, 90), fill("alu", .4) + frame("alu", .9, 1))
        boom(p, (x, 91, 90), (x + sg, 91, 143), 3, 3, fill("steel", 1.6))


def feeds(b):
    """From the yoke up into the pumps: bellows in a braid."""
    for x, w, top in ((36, 1, 44), (91, 0, 48)):
        lo, hi = (22, x + 5) if w else (x - 5, 106)
        b.box((lo, 7, 94), (hi, 17, 99), fill("alu", 0) + frame("alu", .6, 1))
        shell(b, UP, (x, 0, 96), 6, 6, 17, top, lambda i, s, d: T("foil", (.9, -.2, -1.5)[int(d) % 3]), n=8, up=(0, 0, -1))


def flame(p):
    """White at the throat, a steady jet cooling to pale blue, and loose blue
    streaks round it. All of it is cutout and full-bright: nothing see-through."""
    c = (CX, CY, 0)
    disc(p, Z, c, 17, 116, Paint(lambda f: [f.set(x, y, ("arc", 1, 1) if math.hypot(x + .5 - f.w / 2, y + .5 - f.h / 2) < 12 else ("cold", 5, 1)) for y in range(f.h) for x in range(f.w)] and None), 16)

    def jet(z0, tail=0):
        """Long soft streaks, white upstream, blue down it; torn only at the very end."""
        def fn(i, s, d):
            z = z0 + d
            v = noise(s + i * 11, z * .07, 3, 2)
            if tail and v < (z - tail) / 34:
                return None
            k = (z - 200) / 130 + .9 * (v - .5) + .012 * abs(s)
            return ("arc", 1, 1) if k < .5 else ("arc", 0, 1) if k < 1.1 else ("plume", 5, 1)
        return fn

    def streaks(z0):
        """The edge of the jet, seen as separate threads that thin out to nothing."""
        def fn(i, s, d):
            z = z0 + d
            v = noise(s * 1.3 + i * 13, z * .045, 3, 5)
            if v < .57 + .42 * max(0, z - 220) / 125:
                return None
            return ("plume", 5 if v > .72 else 4, 1)
        return fn
    shell(p, Z, c, 12, 22, 116, 200, jet(116), n=8, raw=True)
    shell(p, Z, c, 22, 19, 199, 266, jet(199), n=8, raw=True)
    shell(p, Z, c, 19, 3, 265, 330, jet(265, 304), n=8, raw=True)
    shell(p, Z, c, 23, 25, 190, 262, streaks(190), n=8, raw=True)
    shell(p, Z, c, 25, 8, 261, 344, streaks(261), n=8, raw=True)

    def cherry(i, s, d):                            # the bare skirt runs dull red just past the ring
        z = 150 + d
        k = (z - 150) / 30 + .5 * (noise(s + i * 7, z, 4, 8) - .5)
        if k > .5 and h01(int(s + 40), int(z), 7) < (k - .5) * 1.9:
            return None
        return ("fire", 1 if k < .12 else 0, 1)
    shell(p, Z, c, bell_r(150) - 1.6, bell_r(180) - 1.6, 150, 180, None, inner=cherry, raw=True)


def thruster():
    m = Model("thruster", (4, 5), "none", res=32, contact=0, overhang=True, pose={"work": 1.0})
    b = m.part("frame")
    yoke(b)
    stage(b)
    feeds(b)
    p = m.part("engine", anim=anim("spin", (CX, CY, 67), (0, 1, 0), "work", scale=4, offset=-2, rate=.25, wave="tri"))
    engine(p)
    flame(m.part("flame", parent="engine"))
    return m


def models():
    return [thruster()]
