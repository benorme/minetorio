"""Recycler: a skid-mounted twin-shaft shredder. Goods drop into an open hopper,
two geared rotors with hooked discs turn into each other and pull them apart, and
an inclined conveyor carries the shreds out over the north end."""
import math
import painters
from kit import Model, anim
from kit.paint import Paint
from painters import (T, add, arrow, bolts, box, brushed, door, fill, h01, hseam, light, louvre, noise,
                      pocket, recess, shade, slots, text, vseam)
from shapes import _facets, hcyl, lamp, lug, pipe, round_cap, sheet

NAME = "recycler"
painters.ERA[NAME] = painters.LATE               # clean and sealed; only what the scrap touches is worn, and that is painted

CX, CY = (22, 42), 53                            # the two shafts
R, TIP = 9, 13                                   # disc, and the point of its hooks


# ---- paint -----------------------------------------------------------------------
def scoured(d=0):
    """Hopper lining: plate rubbed bright by what slides down it."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                k = d + .9 * y / f.h + 1.3 * (noise(x * 2.2, y * .35, 5, 6) - .5) - (.9 if h01(x, y // 7, 14) > .93 else 0)
                f.set(x, y, T("steel", k))
    return Paint(fn)


BITS = ("steel", "steel", "steel", "stainless", "char", "char", "copper", "green", "blue", "oil", "steel")


def shreds(edge=.78):
    """What comes out: strips of plate, wire, board and casing, no two alike."""
    def fn(f):
        c = f.w / 2
        for y in range(f.h):
            for x in range(f.w):
                if abs(x + .5 - c) / c > edge + .22 * noise(x, y, 5, 4):
                    f.set(x, y, T("rubber", 1))
                    continue
                a, b = (x + y) // 3, (x - y) // 2              # slivers lie at every angle
                k = h01(a, y // 2, 3) if h01(x // 5, y // 5, 8) > .5 else h01(b, x // 2, 9)
                f.set(x, y, T(BITS[int(k * 10.99)], 1.8 * (h01(x // 2, y, 5) - .45)))
    return Paint(fn)


MARK = ("........###........",
        "......#######......",
        "......###.####.#...",
        ".....###...####....",
        ".....##...#####....",
        "............###....",
        "....#.........#....",
        "...###.............",
        "..#####.......##...",
        "...####.......###..",
        "..#####.......####.",
        ".###.#.........###.",
        ".###.......#...###.",
        ".###......###..###.",
        "..######.#########.",
        "...#####.########..",
        "..........###......",
        "...........#.......")


def loop(x, y, d=.1):
    """Stencilled chasing arrows, the scrap trade's own mark."""
    def fn(f):
        X = (f.w - 19) // 2 if x is None else x if x >= 0 else f.w + x
        for j, r in enumerate(MARK):
            for i, c in enumerate(r):
                if c == "#":
                    f.set(X + i, y + j, T("stencil", d - .8 * (h01(X + i, y + j, 8) > .8)))
    return Paint(fn)


def stripes(x, y, w, h, s=4):
    """Hazard paint, fresh."""
    return Paint(lambda f: [f.set((x if x >= 0 else f.w + x - w + 1) + i, y + j, T("safety", .4) if (i + j) // s % 2 else T("ink")) for j in range(h) for i in range(w)] and None)


def blade(phase):
    """The flat of a cutter disc: ground rim, dark hub, two locking keys."""
    def fn(f):
        c = f.w / 2
        for y in range(f.h):
            for x in range(f.w):
                r = math.hypot(x + .5 - c, y + .5 - c)
                f.set(x, y, T("steel", .9 if r > c - 2 else -1.1 if r > c - 4 else -.4))
    return Paint(fn)


# ---- shapes ----------------------------------------------------------------------
def plate(b, side, y0, y1, low, top, out, inn):
    """One flat hopper plate. `low` and `top` are (x0, z0, x1, z1) at y0 and y1."""
    ew = side in ("east", "west")
    s = {"south": 1, "west": 1, "east": -1, "north": -1}[side]
    p = {"east": 2, "west": 0, "south": 3, "north": 1}[side]
    q = (1, 3) if ew else (0, 2)
    ends = lambda e: sorted((s * e[q[0]], s * e[q[1]]))        # noqa: E731
    (a0, a1), (c0, c1) = ends(low), ends(top)
    m0, m1 = min(a0, c0), max(a1, c1)
    rise, lean = y1 - y0, top[p] - low[p]
    L = math.hypot(rise, lean)
    along = (m0 + m1) / 2 * s
    across = (low[p] + top[p]) / 2
    t = (0, 0, s) if ew else (s, 0, 0)
    u = (lean / L, rise / L, 0) if ew else (0, rise / L, lean / L)
    n = (t[1] * u[2] - t[2] * u[1], t[2] * u[0] - t[0] * u[2], t[0] * u[1] - t[1] * u[0])
    C = [across, (y0 + y1) / 2, along] if ew else [along, (y0 + y1) / 2, across]
    C = [C[k] - n[k] * .5 for k in range(3)]

    def cut(paint, flip, g):
        def fn(f):
            paint(f)
            for y in range(f.h):
                v = (f.h - y - .5) / f.h
                e0, e1 = a0 + (c0 - a0) * v - g, a1 + (c1 - a1) * v + g
                for x in range(f.w):
                    w = (m1 - x - .5) if flip else (m0 + x + .5)
                    if not e0 <= w <= e1:
                        f.set(x, y, None)
        return Paint(fn)
    return sheet(b, C, t, u, m1 - m0, round(L), cut(out, False, .8), cut(inn, True, .7))


def hook(p, c, z0, z1, a, turn):
    """A hooked tooth: a straight cutting face leading the way the disc turns
    (1 is anticlockwise from the south), a long back sloping to the rim."""
    w, h = 8, TIP - R + 1
    rise = h / w

    def wedge(f, flip=False):
        for y in range(f.h):
            for x in range(f.w):
                k = x if (turn > 0) != flip else f.w - 1 - x     # texels behind the cutting face
                f.set(x, y, T("stainless", 1 if k < 2 else -.2) if y + .5 > k * rise else None)
    lead = "west" if turn > 0 else "east"
    q = p.box((c[0] - w // 2, c[1] + R - 1, z0), (c[0] + w // 2, c[1] + TIP, z1), None, solid=False, rot=("z", a, (c[0], c[1], z0)),
              south=Paint(wedge), north=Paint(lambda f: wedge(f, True)), **{lead: fill("stainless", .9)})
    q.plain, q.facet = True, "lrtb"
    # the sloping back: one plate, brought from the grid to its place by one turn
    L = round(math.hypot(w, h))
    tilt = -turn * math.degrees(math.atan2(h, w))
    n = (turn * math.sin(math.atan2(h, w)), math.cos(math.atan2(h, w)))
    x, y = -n[0] * .5, R - 1 + h / 2 - n[1] * .5
    t = math.radians(a)
    want = c[0] + x * math.cos(t) - y * math.sin(t), c[1] + x * math.sin(t) + y * math.cos(t)
    have = c[0] + .5 * (L % 2), c[1] + .5
    g = math.radians(a + tilt)
    k, s = 1 - math.cos(g), math.sin(g)
    ex, ey = want[0] - have[0] * math.cos(g) + have[1] * s, want[1] - have[0] * s - have[1] * math.cos(g)
    det = k * k + s * s
    if det < 1e-6:
        piv = c[0], c[1], z0
    else:
        piv = (k * ex - s * ey) / det, (s * ex + k * ey) / det, z0
    q = p.box((c[0] - L // 2, c[1], z0), (c[0] - L // 2 + L, c[1] + 1, z1), None, solid=False, rot=("z", a + tilt, piv),
              up=Paint(lambda f: [f.set(u, v, T("stainless", 1.5 if (u if turn > 0 else f.w - 1 - u) < 2 else .1 - .5 * (v in (0, f.h - 1)))) for v in range(f.h) for u in range(f.w)] and None))
    q.plain, q.facet = True, "lrtb"


def rotor(m, i):
    x, turn = CX[i], (-1, 1)[i]
    p = m.part("rotor%d" % i, anim=anim("spin", (x, CY, 74), (0, 0, 1), "work", scale=70 * turn))
    hcyl(p, "z", (CY, x), 5, 37, 106, lambda a: ("char", -.4) if a > 6 else ("steel", 1), n=8)
    p.box((x - 5, CY - 5, 37), (x + 5, CY + 5, 38), None, north=round_cap(fill("steel", .9) + box(1, 1, 8, 8, "steel", -.6) + box(None, None, 4, 4, "steel", 1.2) + box(4, 0, 2, 3, "stencil", -.8), 5, 8), solid=False).facet = "lrtb"
    h, turns = _facets(R, 8)
    for k in range(4):
        z0 = 46 + 14 * k + 7 * i
        z1, a = z0 + 6, 27 * k * turn + 45 * i
        edge = Paint(lambda f: [f.set(u, v, T("steel", 1.1 if (v if f.w > f.h else u) in (0, 5) else -.4)) for v in range(f.h) for u in range(f.w)] and None)
        for g in turns:
            rot = ("z", a + g, (x, CY, z0))
            p.box((x - h, CY - R, z0), (x + h, CY + R, z1), edge, only=("up", "down"), solid=False, rot=rot).facet = "lr"
            p.box((x - R, CY - h, z0), (x + R, CY + h, z1), edge, only=("east", "west"), solid=False, rot=rot).facet = "tb"
        q = p.box((x - R, CY - R, z0), (x + R, CY + R, z1), None, north=round_cap(blade(0), R, 8), south=round_cap(blade(0), R, 8), solid=False, rot=("z", a, (x, CY, z0)))
        q.facet = "lrtb"
        for j in range(3):
            hook(p, (x, CY), z0, z1, a + 120 * j, turn)


# ---- the machine -----------------------------------------------------------------
def recycler():
    m = Model(NAME, (2, 4), "none", res=32, contact=0, pose={"work": .3})
    b = m.part("body")
    g, gl, ch = fill("graphite", .4), fill("graphite", 1), fill("char", .3)
    # skid
    kick = shade(0, -1, 200, 3, -1.4)
    side = g + kick + pocket(14, -25, y=2, h=4, c="blue")
    b.box((4, 0, 37), (60, 8, 128), g + kick, south=g + kick + pocket(7, -18, y=2, h=4, c="blue"), east=side, west=side, up=fill("graphite", 1))
    # discharge bay under the mill: clean-out doors each side, a rubber curtain at the mouth
    bay = gl + hseam(3) + door(5, 4, 24, 17, vent=6) + door(32, 4, 24, 17, vent=6)
    b.box((13, 8, 45), (51, 30, 106), gl, east=bay, west=bay,
          north=fill("oil", -.6) + Paint(lambda f: [f.set(x, y, T("rubber", .9 if x % 6 else -.8)) for y in range(9) for x in range(4, f.w - 4)] and None))
    for x in (6, 52):
        for z in (42, 99):
            b.box((x, 8, z), (x + 6, 30, z + 7), brushed(-.8) + bolts(y=2, pitch=3) + bolts(y=-4, pitch=3))
    # the mill: four heavy bolted walls round the rotors, stiffened outside
    w = ch + vseam(32) + bolts(y=4, pitch=6) + bolts(y=-4, pitch=6)
    e = ch + bolts(y=4, pitch=6) + bolts(y=-4, pitch=6)
    dark = fill("oil", 0)
    b.box((7, 30, 42), (9, 56, 106), w, east=dark), b.box((55, 30, 42), (57, 56, 106), w, west=dark)
    b.box((9, 30, 42), (55, 56, 45), e, south=dark, north=e + light(8, 23, 30, 1, "cold", 6)), b.box((9, 30, 103), (55, 56, 106), e, north=dark)
    b.box((9, 30, 45), (55, 34, 103), fill("oil", -1), down=fill("graphite", -1))
    for z in (52, 63, 82, 93):
        b.box((5, 32, z), (7, 53, z + 3), ch + shade(0, 0, 3, 1, .8)), b.box((57, 32, z), (59, 53, z + 3), ch + shade(0, 0, 3, 1, .8))
    for lo, hi in (((4, 53, 40), (60, 57, 42)), ((4, 53, 106), (60, 57, 108)), ((4, 53, 42), (7, 57, 106)), ((57, 53, 42), (60, 57, 106))):
        b.box(lo, hi, fill("steel", -.3) + bolts(y=1, pitch=5))
    # hopper: four scoured plates, wider at the mouth, under a blue rim with a light in its lip
    low, top = (7, 42, 57, 106), (2, 29, 62, 111)
    out = fill("char", .6) + shade(0, -4, 200, 4, -.5)
    flank = out + vseam(26, 56) + loop(None, 1)
    for d, o in (("north", out + loop(None, 0)), ("south", out + text("14 T", 24, 6)), ("east", flank), ("west", flank)):
        plate(b, d, 57, 75, low, top, o, scoured(.2))
    r = fill("blue", .8)
    rb = r + bolts(y=4, pitch=6)
    lip = lambda n: fill("steel", .6) + light(6, 2, n, 1, "cold", 6)              # noqa: E731
    b.box((1, 75, 27), (63, 81, 35), rb, up=r + stripes(9, 2, 16, 4) + stripes(-10, 2, 16, 4) + arrow(28, 0), south=lip(50))
    b.box((1, 75, 106), (63, 81, 112), rb, up=r, north=lip(50))
    b.box((1, 75, 35), (4, 81, 106), rb, up=r, east=lip(59)), b.box((60, 75, 35), (63, 81, 106), rb, up=r, west=lip(59))
    for x in (5, 59):
        lug(b, x, 81, 30, "x", "stainless", 0, 7), lug(b, x, 81, 108, "x", "stainless", 0, 7)
    # bearings at the north end, the shaft ends turning in them
    for x in CX:
        b.box((x - 9, CY - 9, 39), (x + 9, CY + 5, 42), fill("steel", .1) + bolts(y=1, pitch=13, start=2) + bolts(y=-3, pitch=13, start=2))
    # drives at the south end: planetary gearbox, then a finned motor
    for x in CX:
        hcyl(b, "z", (CY, x), 9, 108, 114, lambda a: ("steel", (.6, -1.2, .4, .4, -1.2, .8)[a % 6]), (None, fill("steel", .1) + bolts(y=2, pitch=6)), n=8)
        hcyl(b, "z", (CY, x), 7, 114, 127, lambda a: ("blue", 1 if a < 3 or a % 2 else -1.4), (None, fill("graphite", 1) + slots((.8, -1.2))), n=8)
    # power pack, controls, a running light
    c = gl + hseam(4)
    b.box((8, 8, 107), (56, 36, 126), c, up=gl, south=c + door(2, 8, 17, 18, vent=9) + door(20, 8, 12, 18) + recess(34, 7, 12, 18, "graphite", .2) + light(36, 9, 8, 6, "cold", 4)
          + light(37, 10, 5, 1, "cold", 6) + light(37, 12, 3, 1, "cold", 6) + box(37, 19, 4, 4, "safety", 1) + box(38, 20, 2, 2, "valve", 2), east=c + louvre(4, 9, 11, 15), west=c + louvre(4, 9, 11, 15))
    for x in CX:
        pipe(b, [(x, 36, 120), (x, 47, 120)], 3, "stainless", -.6)
    b.box((52, 36, 121), (55, 44, 124), brushed(0)), b.box((52, 46, 121), (55, 48, 124), gl)
    lamp(b, (52, 44, 121), (55, 46, 124), "go", 0)
    # conveyor: black belt between blue cheeks, heaped with shreds, out over the north end
    tail, head = (13, 49), (32, 10)
    dy, dz = head[0] - tail[0], tail[1] - head[1]
    L, a = round(math.hypot(dy, dz)), math.degrees(math.atan2(dy, dz))
    z0, z1, y = tail[1] - L, tail[1], tail[0]
    with b.rotated("x", a, (32, y, z1)):
        b.box((18, y - 4, z0), (46, y, z1), fill("rubber", .4), up=shreds(), down=fill("char", -1))
        cheek = fill("blue", .6) + Paint(lambda f: [add(f, i, j, v) for i in range(f.w) for j, v in ((0, .7), (1, -.8), (f.h - 1, -.9))] and None) + bolts(y=5, pitch=8)
        for x0, x1 in ((15, 18), (46, 49)):
            b.box((x0, y - 7, z0 - 3), (x1, y + 5, z1), cheek, up=fill("blue", 1))
        for x, z, w_, d_, mat, k in ((21, z0 + 9, 6, 3, "copper", -.5), (34, z0 + 5, 6, 4, "stainless", .2), (28, z0 + 14, 4, 5, "steel", .4), (38, z0 + 13, 4, 4, "char", 1), (24, z0 + 2, 4, 4, "steel", 0)):
            b.box((x, y, z), (x + w_, y + 2, z + d_), fill(mat, k), up=fill(mat, k + .5))
    for i in (0, 1):
        rotor(m, i)
    d = m.part("drum", anim=anim("spin", (32, 29, 10), (1, 0, 0), "work", scale=-160))
    hcyl(d, "x", (29, 10), 4, 14, 50, lambda k: ("steel", .8) if k in (0, 35) else ("rubber", 2.2 if k % 4 else .4), (fill("steel", .6) + box(None, 1, 2, 3, "ink"),) * 2, n=8)
    for x in (16, 45):
        b.box((x - 1, 0, 12), (x + 4, 2, 19), ch, up=fill("char", .6)), b.box((x, 2, 14), (x + 3, 22, 17), ch)
    return m


def models():
    return [recycler()]
