"""Nuclear reactor, variation A: the open pool. A low, wide basin of thick steel
plates whose whole middle is a deep pool lit green by the core that stands in it.
One slim fuel-handling bridge travels to and fro across the rim. From the ground:
leaning walls, eight tall sight slits, a dark foot with the twelve heat contacts.
The four sides are the same; only the bridge has a direction."""
import math
import painters
import palette
from kit import Model, anim
from kit.paint import Face, Paint, emit
from painters import T, add, bolts, box, brushed, chequer, fill, frame, h01, light, noise, shade, text
from shapes import _cross, _dot, round_cap

painters.ERA["nuclear-reactor"] = painters.LATE
painters.PAINT.add("uranium")                       # paints.json: the trim of everything nuclear
GLOW = ["#0a3d1a", "#0f6a2b", "#18993f", "#3fd268", "#a6f5b4"]          # the one uranium light (art/review/ITEMS.md)
palette.PALETTE.roles["light"]["glow"] = GLOW
palette.PALETTE.ramps["glow"] = [tuple(int(c[i:i + 2], 16) for i in (1, 3, 5)) for c in GLOW]

W, C = 160, 80
FRONT = ("south", "east", "north", "west")
R4 = math.sqrt(.5)
FOOT, WALL, RIM = 22, 61, 69                        # top of the plinth, of the leaning wall, of the rim
D0, D1 = 72, 63                                     # how far out the wall stands at its foot and its head
HALF = 46                                           # half the length of a side plate
IN, POOL = 51, 53                                   # half the opening in the rim, half the pool below it
FLOOR, WATER = 6, 53
CORE, CTOP = 22, 34                                 # the core: half its width, its top
MAST = 35                                           # how far off the middle the bridge's mast hangs


def G(t):
    return "glow", max(0, min(4, int(t + .5))), 1


# ---- one side drawn, four sides made -------------------------------------------------
def turned(paint, k):
    """An upward face drawn for the south side, as it lies on side k."""
    if not k:
        return paint

    def fn(f):
        w, h = (f.h, f.w) if k % 2 else (f.w, f.h)
        px = paint(Face(w, h, pal=f.pal)).px
        for _ in range(k):                          # a point at (x, z) goes to (z, -x)
            px = [[px[i][len(px[0]) - 1 - j] for i in range(len(px))] for j in range(len(px[0]))]
        f.px = px
    return Paint(fn)


def put(p, k, lo, hi, paint, only=("south", "east", "west", "up"), solid=True, **faces):
    """A box drawn on the south side, carried round to side k."""
    pts = [(lo[0], lo[2]), (hi[0], hi[2])]
    for _ in range(k):
        pts = [(z, W - x) for x, z in pts]
    (a, c), (b, d) = pts
    name = lambda s: FRONT[(FRONT.index(s) + k) % 4] if s in FRONT else s        # noqa: E731
    f = {name(s): turned(faces.get(s, paint), k) if s == "up" else faces.get(s, paint) for s in only}
    return p.box((min(a, b), lo[1], min(c, d)), (max(a, b), hi[1], max(c, d)), None, solid=solid, **f)


def slab(b, foot, t, u, w, h, deep, front=None, side=None, top=None, bottom=None):
    """A plate anywhere: `foot` is the middle of its front's lower edge, t runs
    along it, u up it. One turn about one axis brings the box home."""
    n = _cross(t, u)
    M = [[t[k], u[k], n[k]] for k in range(3)]
    ctr = [foot[k] + u[k] * h / 2 - n[k] * deep / 2 for k in range(3)]
    ang = math.acos(max(-1, min(1, (M[0][0] + M[1][1] + M[2][2] - 1) / 2)))
    if ang < 1e-4:
        ax = (0, 1, 0)
    elif ang > math.pi - 1e-4:
        d = [math.sqrt(max(0, (M[k][k] + 1) / 2)) for k in range(3)]
        m = d.index(max(d))
        ax = tuple(d[k] if k == m else (M[m][k] + M[k][m]) / 4 / d[m] for k in range(3))
    else:
        s = 2 * math.sin(ang)
        ax = (M[2][1] - M[1][2]) / s, (M[0][2] - M[2][0]) / s, (M[1][0] - M[0][1]) / s
    best = None
    for dx in range(-4, 5):
        for dy in range(-4, 5):
            for dz in range(-4, 5):
                lo = [round(c - v / 2) + q for c, v, q in zip(ctr, (w, h, deep), (dx, dy, dz))]
                e = [ctr[k] - lo[k] - (w, h, deep)[k] / 2 for k in range(3)]
                q = _dot(e, e) if ang < 1e-4 else abs(_dot(e, ax)) + .002 * math.sqrt(_dot(e, e))
                if best is None or q < best[0]:
                    best = q, lo, e
    _, lo, e = best
    rot = None
    if ang >= 1e-4:
        al = _dot(e, ax)
        e = [e[k] - al * ax[k] for k in range(3)]
        q, f = _cross(ax, e), 1 / (2 * math.tan(ang / 2)) if ang < math.pi - 1e-4 else 0
        mid = [lo[k] + (w, h, deep)[k] / 2 for k in range(3)]
        rot = ax, round(math.degrees(ang), 5), tuple(round(mid[k] + e[k] / 2 + q[k] * f, 4) for k in range(3))
    f = {"south": front, "east": side, "west": side, "up": top, "down": bottom}
    x = b.box(lo, (lo[0] + w, lo[1] + h, lo[2] + deep), None, rot=rot, **{k: v for k, v in f.items() if v})
    x.plain = True
    return x


def around(deg, lean=0.0):
    """Outward, along and up for a plate that faces `deg` (0 south, 90 east)."""
    a, q = math.radians(deg), math.radians(lean)
    e, t = (math.sin(a), 0, math.cos(a)), (math.cos(a), 0, -math.sin(a))
    return e, t, tuple((0, math.cos(q), 0)[k] - e[k] * math.sin(q) for k in range(3))


def spot(e, t, out, along, y):
    return C + e[0] * out + t[0] * along, y, C + e[2] * out + t[2] * along


# ---- surfaces ------------------------------------------------------------------------
def big(s, x, y, m="ink", d=0.0):
    """Stencil letters at twice the size, for a wall this large."""
    def fn(f):
        g = text(s, 0, 0, m, d)(Face(len(s) * 4, 5, pal=f.pal)).px
        for j, row in enumerate(g):
            for i, t in enumerate(row):
                if t:
                    f.rect(x + 2 * i, y + 2 * j, 2, 2, t)
    return Paint(fn)


def steel(d=0.0):
    """Heavy plate: one long quiet surface, a lit head and a duller foot."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                f.set(x, y, T("stainless", d - .9 * y / f.h + .9 * (noise(x, y * .35, 19, 6) - .5)))
    return Paint(fn)


def wall(f):
    """A side of the basin: a bolted head and foot, one weld, the unit's number."""
    steel(-.4)(f)
    for x in range(f.w):
        add(f, x, 20, -1.1), add(f, x, 21, .5)
        add(f, x, f.h - 6, -1.4), add(f, x, f.h - 5, .6)
    for x in range(3, f.w, 8):
        add(f, x, f.h - 3, 1.4), add(f, x, f.h - 2, -1.4)
    big("R1", 38, 6)(f), text("240 T", 36, 26, "ink", 0)(f)


def slit(f):
    """A sight slit of lead glass in a bolted black frame, brightest near its foot."""
    fill("graphite", .8)(f)
    for y in range(f.h):
        add(f, 0, y, .7), add(f, f.w - 1, y, -.6)
    for y in range(3, f.h - 1, 6):
        for x in (1, f.w - 2):
            f.set(x, y, T("steel", .3)), add(f, x, y + 1, -1)
    a = f.w // 2 - 2
    for y in range(3, f.h):
        q = y / f.h
        for i in range(4):
            t = 1.2 + 2.2 * q - (1.0 if i in (0, 3) else 0)
            f.set(a + i, y, T("ink", 0) if y == 3 else G(t))


def corner(f):
    """The plate that ties two sides together."""
    steel(.3)(f)
    for y in range(f.h):
        add(f, 0, y, .8), add(f, f.w - 1, y, -.7)
    for y in range(4, f.h, 7):
        for x in (3, f.w - 4):
            f.set(x, y, T("char", .6)), add(f, x, y + 1, -1.3), add(f, x, y - 1, .7)


def band(f):
    """The rim's outer edge: the nuclear green between two steel lips."""
    fill("uranium", .2)(f)
    for x in range(f.w):
        f.set(x, 0, T("stainless", .8)), add(f, x, 1, -.7), f.set(x, f.h - 1, T("stainless", -1.4)), add(f, x, f.h - 2, -.6)
    for x in range(4, f.w - 1, 8):
        add(f, x, 4, 1.5), add(f, x, 5, -1.2)


def rim_top(f):
    """The walkway round the pool, drawn for the south side: outer lip, tread, lit inner edge."""
    fill("stainless", -.1)(f)
    for y in range(f.h):
        for x in range(f.w):
            if 5 <= y < f.h - 4:
                f.set(x, y, T("graphite", 1.4 + (.7 if (x + 2 * (y // 2 % 2)) % 4 == y % 2 else 0)))
            add(f, x, y, {4: -1.0, f.h - 4: -.9, f.h - 1: .5}.get(y, 0))
    for x in range(f.w):
        f.set(x, 0, G(2)), f.set(x, 1, T("graphite", .5))


def rim_in(f):
    fill("stainless", -1)(f)
    for x in range(f.w):
        for y, t in enumerate((None, None, None, 0, 0, 1, 1, 2)):
            if t is not None and y < f.h:
                f.set(x, y, G(t))


def liner(seed):
    """The wall of the pool: bare steel above the water, light from the core below it."""
    def fn(f):
        top = WALL - WATER
        for y in range(f.h):
            for x in range(f.w):
                if y < top:
                    f.set(x, y, G(0) if y > top - 3 else T("graphite", .4))
                    continue
                d = math.hypot((x + .5 - f.w / 2) / 1.25, (y - f.h + 14) * 1.05)
                t = 3.5 - d / 19 + .9 * (noise(x, y * .22, 7, seed) - .5)
                if x % 27 == 0:
                    t -= .8                         # the liner's welds
                if y == top:
                    t = max(t, 1) + 1.1
                f.set(x, y, G(max(.0, min(3.3, t))))
    return Paint(fn)


def floor(f):
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            r = max(abs(x + .5 - c), abs(y + .5 - c)) * .6 + math.hypot(x + .5 - c, y + .5 - c) * .4
            f.set(x, y, G(min(3.4, 5.1 - r / 13.5 + .8 * (noise(x, y, 6, 4) - .5))))


def ripples(f):
    """Glints on the water: a few short strokes, the rest cut away."""
    for y in range(f.h):
        for x in range(f.w):
            v = noise(x * .45, y, 5, 12) - .5 * noise(x, y, 17, 13)
            f.set(x, y, G(2.6) if .40 < v < .425 else None)


def core_side(f):
    fill("graphite", -.2)(f)
    for x in range(f.w):
        for y in range(3, f.h - 1):
            q = x % 6
            if q in (2, 3) and 1 < x < f.w - 2:
                f.set(x, y, G(2.2 + 1.6 * math.sin(math.pi * y / f.h)))
    f.rect(0, 0, f.w, 2, T("graphite", 1.4)), f.rect(0, f.h // 2, f.w, 2, T("graphite", .6))


def core_top(f):
    """The grid plate: black fuel boxes, white-hot green in the gaps between them."""
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            a, b = (x - 2) % 8, (y - 2) % 8
            e = min(x, y, f.w - 1 - x, f.h - 1 - y)
            r = math.hypot(x + .5 - c, y + .5 - c)
            if e < 2:
                f.set(x, y, T("graphite", 1.5))
            elif a < 2 or b < 2:
                f.set(x, y, G(4.2 - r / 13))
            else:
                f.set(x, y, T("graphite", .9 if a == 2 or b == 2 else 0))
                if a in (4, 5) and b in (4, 5):
                    f.set(x, y, G(2.6 - r / 20))


def contact(f):
    """A heat contact: the heat pipe's section, four bars in a bolted plate, all dark metal."""
    fill("char", .7)(f)
    frame("char", 1.3, 1)(f)
    for x in (1, f.w - 3):
        for y in (2, f.h - 4):
            f.rect(x, y, 2, 2, T("steel", .4)), add(f, x, y + 1, -1.2), add(f, x + 1, y + 1, -1.2)
    for j in range(14):
        for i in range(18):
            x, y = abs(i - 8.5), abs(j - 6.5)
            f.set(2 + i, 2 + j, T("ink", 0) if x < 1 or y < 1 or max(x, y) < 3 else T("steel", .2 if x > 7.6 or y > 5.6 else -.7))


def port_top(f):
    """Where a cell goes in: a square socket, its light coming up from below."""
    fill("steel", .1)(f)
    c = f.w // 2
    f.rect(c - 4, 1, 8, f.h - 2, T("ink", 0))
    for y in range(2, f.h - 2):
        for x in range(c - 3, c + 3):
            f.set(x, y, G(2.4 if c - 2 <= x < c + 2 else 1))


def port_front(f):
    fill("steel", -.3)(f)
    for x in range(f.w):
        add(f, x, 0, .9), add(f, x, f.h - 1, -1)
    c = f.w // 2
    f.rect(c - 3, 4, 6, f.h - 7, T("ink", 0))
    for y in range(5, f.h - 4):
        f.set(c - 1, y, G(2)), f.set(c, y, G(2))
    for x in (2, f.w - 3):
        for y in (3, f.h - 4):
            add(f, x, y, 1.2), add(f, x, y + 1, -1.3)


def deck_top(f):
    """The bridge from above: black grating between two steel stringers."""
    for y in range(f.h):
        for x in range(f.w):
            on = y in (0, f.h - 1)
            f.set(x, y, T("stainless", -.4) if on else T("graphite", .9 if x % 2 else -.4))


def deck_side(f):
    fill("graphite", 1.2)(f)
    for x in range(f.w):
        add(f, x, 0, 1.2), add(f, x, f.h - 1, .5)
        if 1 < x % 12 < 11:
            add(f, x, 2, -1)


def deck_under(f):
    """The pool lights the bridge from below."""
    for y in range(f.h):
        for x in range(f.w):
            f.set(x, y, T("graphite", 0) if x % 12 < 2 or y in (0, f.h - 1) else G(1.4 - abs(x - f.w / 2) / 60))


def rail(f):
    """Handrail in bare dark steel."""
    for y in range(f.h):
        for x in range(f.w):
            on = y == 0 or y == 5 or x % 13 == 0 or x == f.w - 1
            f.set(x, y, T("steel", .5 if y == 0 else -.6) if on else None)


# ---- the machine ---------------------------------------------------------------------
def reactor():
    m = Model("nuclear-reactor", (5, 5), "none", res=32, contact=0, pose={"work": 4})
    b = m.part("body")
    pit = m.part("core_pool")
    black = fill("graphite", .8)
    # the foot: a black skid to the tile's edge, and the plinth that carries the contacts
    b.box((0, 0, 0), (W, 3, W), fill("graphite", 0), up=fill("graphite", .4))
    foot = fill("graphite", 1.1) + shade(0, 0, W, 1, 1.0) + shade(0, 1, W, 1, -.7) + shade(0, 15, W, 1, -1.2) + shade(0, 16, W, 1, .6)
    b.box((3, 3, 3), (157, FOOT, 157), foot, up=fill("graphite", 1.2) + chequer())
    for k in range(4):
        e, t, u = around(90 * k, math.degrees(math.atan2(D0 - D1, WALL - FOOT)))
        L = round(math.hypot(D0 - D1, WALL - FOOT))
        slab(b, spot(e, t, D0, 0, FOOT), t, u, 2 * HALF, L, 8, Paint(wall))
        for x in (-32, 32):                         # sight slits, and the loading port at the foot of each
            slab(b, spot(e, t, D0 + 2, x, FOOT), t, u, 12, L - 3, 5, Paint(slit), black, fill("graphite", 1.8))
            put(b, k, (C + x - 8, 8, 146), (C + x + 8, FOOT + 5, 159), fill("steel", -.4), south=Paint(port_front), up=Paint(port_top))
        for x in (16, 80, 144):
            put(b, k, (x - 11, 3, 157), (x + 11, 21, 160), fill("char", .6), south=Paint(contact), up=fill("char", 1) + bolts(y=1, pitch=5))
        # rim
        put(b, k, (C - 44, WALL, C + IN), (C + 44, RIM, C + 67), None, only=("south", "north", "up", "down"),
            south=Paint(band), north=Paint(rim_in), up=Paint(rim_top), down=fill("graphite", -.6))
        # corner plate, its cask trunnion, and the casting that closes the rim
        e, t, u = around(90 * k + 45, 9.3)
        out = 85.4
        slab(b, spot(e, t, out, 0, FOOT), t, u, 40, 40, 8, Paint(corner), fill("stainless", -.6))
        trunnion(b, e, t, u, spot(e, t, out - 4.4, 0, FOOT + 26))
        e, t, u = around(90 * k + 45)
        slab(b, spot(e, t, 80, 0, WALL - 1), t, u, 36, RIM - WALL + 3, 14, Paint(band) + shade(0, 0, 99, 1, .3), fill("uranium", -.3),
             fill("stainless", .2) + frame("stainless", .8, 1) + box(4, 4, 28, 6, "graphite", 1.2), fill("graphite", -.6))
    # pool
    lo, hi = C - POOL, C + POOL
    H = dict(solid=False)
    pit.box((lo, FLOOR, lo - 1), (hi, WALL, lo), None, south=liner(1), **H)
    pit.box((lo, FLOOR, hi), (hi, WALL, hi + 1), None, north=liner(2), **H)
    pit.box((lo - 1, FLOOR, lo), (lo, WALL, hi), None, east=liner(3), **H)
    pit.box((hi, FLOOR, lo), (hi + 1, WALL, hi), None, west=liner(4), **H)
    pit.box((lo, FLOOR - 1, lo), (hi, FLOOR, hi), None, up=Paint(floor), **H)
    # core
    pit.box((C - CORE, FLOOR, C - CORE), (C + CORE, CTOP, C + CORE), Paint(core_side), up=Paint(core_top))
    pit.box((C - 5, CTOP, C - 5), (C + 5, 58, C + 5), fill("graphite", 1) + shade(0, 0, 10, 2, 1.2), up=fill("stainless", 0) + box(2, 2, 6, 6, "graphite", .5))
    # rails for the bridge
    for x in (C - 63, C + 59):
        b.box((x, RIM, C - 42), (x + 4, RIM + 2, C + 42), fill("steel", .5), up=fill("steel", 1.2) + shade(0, 0, 1, 99, -1) + shade(3, 0, 1, 99, -1))
    # rods: four in one yoke, sliding on the middle column
    r = m.part("rods", anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=10, rate=.08, wave="tri"))
    yoke = fill("stainless", -.2)
    for a in (45, -45):
        r.box((C - 21, 46, C - 3), (C + 21, 49, C + 3), yoke, up=fill("stainless", .4) + frame("stainless", 1, 1), rot=("y", a, (C, 46, C)))
    for x in (-12, 12):
        for z in (-12, 12):
            r.box((C + x - 3, CTOP - 6, C + z - 3), (C + x + 3, 53, C + z + 3), fill("graphite", 1.2) + shade(0, 0, 9, 1, 1.3) + shade(0, 7, 9, 1, 1), up=fill("graphite", 2) + box(2, 2, 2, 2, "steel", 1), only=("north", "south", "east", "west", "up"))
    w = m.part("core_water")
    w.box((lo, WATER - 1, lo), (hi, WATER, hi), None, up=Paint(ripples), **H)
    bridge(m)
    return m


def trunnion(b, e, t, u, at):
    """A cask trunnion: the stub a crane's yoke takes hold of."""
    n = _cross(t, u)
    tip = [at[k] + n[k] * 9 for k in range(3)]
    for a in (0, 45, 90, 135):
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        q, v = tuple(t[k] * c + u[k] * s for k in range(3)), tuple(u[k] * c - t[k] * s for k in range(3))
        low = [tip[k] - v[k] * 6 for k in range(3)]
        slab(b, low, q, v, 5, 12, 9, None, None, fill("steel", .3), fill("steel", -.3)).facet = "lr"
    low = [tip[k] - u[k] * 7 + n[k] for k in range(3)]
    slab(b, low, t, u, 14, 14, 1, round_cap(fill("stainless", .8) + frame("stainless", 1, 0) + box(4, 4, 6, 6, "graphite", .4), 7, 8))


def bridge(m):
    """The fuel-handling bridge: two carriages, one slim deck, a mast with a cell in its grab."""
    p = m.part("bridge", anim=anim("slide", (0, 0, 0), (0, 0, 1), "work", scale=60, offset=-30, rate=.03, wave="tri"))
    y = RIM + 2
    for s in (-1, 1):
        x = C + s * 61
        p.box((x - 5, y, C - 11), (x + 5, y + 8, C + 11), fill("graphite", 1.4) + shade(0, 0, 99, 1, 1) + box(3, 5, 4, 3, "steel", .3) + box(-4, 5, 4, 3, "steel", .3), up=fill("graphite", 1.8) + frame("graphite", 2.4, 1))
    p.box((C - 56, y + 4, C - 7), (C + 56, y + 9, C + 7), None, north=Paint(deck_side), south=Paint(deck_side), up=Paint(deck_top), down=Paint(deck_under))
    p.box((C - 56, y + 9, C - 7), (C + 56, y + 20, C + 7), None, north=Paint(rail), south=Paint(rail), solid=False)
    # hoist and mast
    p.box((C + MAST - 8, y + 9, C - 8), (C + MAST + 8, y + 20, C + 8), fill("stainless", -.2) + frame("stainless", .3, 1) + shade(4, 3, 8, 5, -1.6), up=fill("stainless", .4) + frame("stainless", 1, 1))
    p.box((C + MAST - 3, 44, C - 3), (C + MAST + 3, y + 36, C + 3), fill("steel", .1) + Paint(lambda f: [add(f, i, j, -1.5) for j in range(3, f.h, 7) for i in range(f.w)] and None), up=fill("steel", 1))
    p.box((C + MAST - 5, y + 36, C - 5), (C + MAST + 5, y + 41, C + 5), fill("graphite", 1.6) + shade(0, 0, 99, 1, 1), up=fill("graphite", 2.2))
    p.box((C + MAST - 4, 26, C - 4), (C + MAST + 4, 44, C + 4), fill("graphite", 1.2) + light(1, 5, 6, 10, "glow", 3) + light(3, 5, 2, 10, "glow", 4), up=fill("graphite", 1.6), only=("north", "south", "east", "west", "up"))


def models():
    return [reactor()]
