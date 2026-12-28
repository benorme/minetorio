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
FOOT, WALL, RIM = 22, 61, 70                        # top of the plinth, of the leaning wall, of the rim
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


def slab(b, foot, t, u, w, h, deep, front=None, side=None, top=None, bottom=None, back=None):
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
    f = {"south": front, "north": back, "east": side, "west": side, "up": top, "down": bottom}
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
    """Heavy plate in two courses, the lower a shade darker, one weld between them."""
    def fn(f):
        for y in range(f.h):
            f.rect(0, y, f.w, 1, T("stainless", d - 1.2 if y == 22 else d if y < 22 else d - .2 if y == 23 else d - .5))
    return Paint(fn)


def wall(f):
    """A side of the basin: a bolted head and foot, one weld, what is inside and what it weighs.
    The light in the sight slits is painted here, two pixels behind their frames."""
    steel(-.1)(f)
    for x in range(f.w):
        add(f, x, f.h - 6, -1.4), add(f, x, f.h - 5, .6)
    for x in range(3, f.w, 8):
        add(f, x, f.h - 3, 1.4), add(f, x, f.h - 2, -1.4)
    big("U-235", 27, 8)(f), text("240 T", 37, 27, "ink", 0)(f)
    for c in (f.w // 2 - 32, f.w // 2 + 32):
        f.rect(c - 5, 0, 10, f.h, T("ink", 0))
        for y in range(2, f.h):
            for i in range(-3, 3):
                f.set(c + i, y, G((0, 1, 2, 2, 1, 0)[i + 3] - (1 if y < 9 else 0) + (.6 if y > f.h - 6 else 0)))


def slit(f):
    """The frame of a sight slit: black, bolted, cut through in three lights."""
    fill("graphite", .8)(f)
    for y in range(f.h):
        add(f, 0, y, .7), add(f, f.w - 1, y, -.6)
    for y in range(4, f.h - 1, 8):
        for x in (1, f.w - 2):
            f.set(x, y, T("steel", .1)), add(f, x, y + 1, -1)
    a = f.w // 2 - 2
    for y0, y1 in ((3, 13), (15, 25), (27, f.h - 1)):
        f.rect(a, y0, 4, y1 - y0, None), f.rect(a, y1, 4, 1, T("graphite", 2))


def cast_top(f):
    """The rim's corner from above: the same pale steel a pixel lower, a pad for the crane's shackle."""
    fill("stainless", .5)(f)
    for x in range(f.w):
        add(f, x, f.h - 1, .5)
    f.rect(f.w // 2 - 5, 5, 10, 5, T("stainless", 1.1)), f.rect(f.w // 2 - 5, 9, 10, 1, T("steel", -.8))
    for x in (f.w // 2 - 4, f.w // 2 + 2):
        f.rect(x, 6, 2, 2, T("steel", -.4))
    for x in range(f.w):                            # its inner edge stands over the water
        f.set(x, 0, G(2)), f.set(x, 1, G(0))


def corner(f):
    """The plate that ties two sides together."""
    steel(.3)(f)
    for y in range(f.h):
        add(f, 0, y, .8), add(f, f.w - 1, y, -.7)
    for y in range(4, f.h, 8):
        for x in (3, f.w - 4):
            f.set(x, y, T("steel", 1)), add(f, x, y + 1, -1.3)


def band(f):
    """The rim's outer edge: the nuclear green between two steel lips."""
    fill("uranium", .2)(f)
    for x in range(f.w):
        f.set(x, 0, T("stainless", .35)), add(f, x, 1, -.7), f.set(x, f.h - 1, T("stainless", -1.4)), add(f, x, f.h - 2, -.6)
    for x in range(4, f.w - 1, 8):
        add(f, x, 4, 1.5), add(f, x, 5, -1.2)


def rim_top(f):
    """The rim from above, drawn for the south side: one plain pale forging, studded
    along its outer edge, its inner edge lit from the pool."""
    fill("stainless", .5)(f)
    for x in range(f.w):
        add(f, x, f.h - 1, .5), add(f, x, f.h - 7, -1.0), add(f, x, f.h - 8, .35)
        add(f, x, 2, -1.2)
        f.set(x, 1, G(0)), f.set(x, 0, G(2))
    for x in range(6, f.w - 2, 11):
        f.rect(x, f.h - 5, 2, 2, T("steel", .2)), f.set(x, f.h - 5, T("stainless", 1.8)), f.rect(x, f.h - 3, 2, 1, T("steel", -1.4))


def rim_in(f):
    """The rim's inner edge: dark, and green toward the water."""
    for y in range(f.h):
        for x in range(f.w):
            f.set(x, y, G(1) if y > f.h - 4 else G(0) if y > 1 else T("graphite", .8))


def liner(seed):
    """The wall of the pool: dim above the water, lit from the core below it, a ladder down it."""
    def fn(f):
        top = WALL - WATER
        for y in range(f.h):
            for x in range(f.w):
                d = math.hypot((x + .5 - f.w / 2) / 1.3, (y - f.h + 12) * 1.0)
                t = 3.4 - d / 18 + .9 * (noise(x, y * .22, 7, seed) - .5)
                if x % 27 == 0:
                    t -= .8                         # the liner's welds
                t = min(3.3, max(.6, t))
                f.set(x, y, G(1 if y < top else 2.4 if y == top else t))
        for y in range(1, 40):
            f.set(14, y, T("ink", 0)), f.set(20, y, T("ink", 0))
            if y % 4 == 2:
                f.rect(14, y, 7, 1, T("ink", 0))
    return Paint(fn)


def floor(f):
    """The bottom of the pool, brightest round the core."""
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            r = max(abs(x + .5 - c), abs(y + .5 - c)) * .5 + math.hypot(x + .5 - c, y + .5 - c) * .5
            t = 4.45 - r / 14.5 + .9 * (noise(x, y, 8, 4) - .5)
            if x % 27 == 0 or y % 27 == 0:
                t -= .7
            f.set(x, y, G(max(.6, min(3.4, t))))


def ripples(f):
    """Glints on the water: short strokes in rows, the rest cut away."""
    for y in range(2, f.h, 5):
        for q in range(0, f.w, 13):
            if h01(q, y, 3) > .84:
                x, n = q + int(8 * h01(q, y, 4)), 3 + int(6 * h01(q, y, 5))
                f.rect(x, y, n, 1, G(3)), f.rect(x + 2, y + 1, n, 1, G(2))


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
    """A heat contact: the heat pipe's section, four bars round a core in a bolted plate, all dark metal."""
    fill("char", .5)(f)
    frame("char", 1.2, 1)(f)
    for x in (1, f.w - 3):
        for y in (2, f.h - 4):
            f.rect(x, y, 2, 2, T("steel", .3)), f.rect(x, y + 1, 2, 1, T("steel", -1.2))
    f.rect(2, 2, 18, 14, T("ink", 0))
    for x in (2, 11):
        for y in (2, 9):
            f.rect(x, y, 9, 7, T("char", .8)), f.rect(x, y, 9, 1, T("char", 1.8)), f.rect(x, y + 6, 9, 1, T("char", -.6))
    f.rect(2, 8, 18, 2, T("ink", 0)), f.rect(10, 2, 2, 14, T("ink", 0))
    f.rect(7, 5, 8, 8, T("ink", 0)), f.rect(8, 6, 6, 6, T("steel", -.8)), f.rect(8, 6, 6, 1, T("steel", .3)), f.rect(8, 11, 6, 1, T("steel", -1.6))


def port_top(f):
    """Where a cell goes in: a square socket with a rubbed steel lip, lit from below."""
    fill("graphite", 1.2)(f)
    c = f.w // 2
    f.rect(c - 5, 0, 10, f.h - 1, T("steel", .3)), f.rect(c - 4, 0, 8, f.h - 2, T("ink", 0))
    for y in range(0, f.h - 3):
        for x in range(c - 3, c + 3):
            f.set(x, y, G(1.6 if c - 2 <= x < c + 2 else .4))


def port_front(f):
    """The loading port: a black housing, bolted on, with a steel lip."""
    fill("graphite", 1.3)(f)
    c = f.w // 2
    for x in range(f.w):
        add(f, x, 0, .9), add(f, x, f.h - 1, -1)
    f.rect(c - 5, 0, 10, 2, T("steel", .2)), f.rect(c - 5, 2, 10, 1, T("ink", 0))
    for x in (2, f.w - 3):
        for y in (4, f.h - 5):
            f.set(x, y, T("steel", .2)), add(f, x, y + 1, -1.3)


def deck_top(f):
    """The bridge from above: black grating between two steel stringers."""
    for y in range(f.h):
        for x in range(f.w):
            f.set(x, y, T("steel", .2) if y in (0, f.h - 1) else T("graphite", 1.3 if x % 2 else -.2))


def deck_side(f):
    fill("graphite", 1.2)(f)
    for x in range(f.w):
        add(f, x, 0, 1.2)
        if 1 < x % 12 < 11:
            add(f, x, 2, -1)
        f.set(x, f.h - 1, G(2 if 14 < x < f.w - 15 else 1)), f.set(x, f.h - 2, G(0))       # lit from below


def deck_under(f):
    """The pool lights the bridge from below."""
    for y in range(f.h):
        for x in range(f.w):
            f.set(x, y, T("graphite", 0) if x % 12 < 2 or y in (0, f.h - 1) else G(2.4 - abs(x - f.w / 2) / 40))


def rail(f):
    """Handrail in bare dark steel."""
    for y in range(f.h):
        for x in range(f.w):
            on = y == 0 or y == 5 or x % 13 == 0 or x == f.w - 1
            f.set(x, y, T("steel", .5 if y == 0 else -.6) if on else None)


# ---- the machine ---------------------------------------------------------------------
def reactor():
    m = Model("nuclear-reactor", (5, 5), "none", res=32, contact=0, pose={"work": .8})
    b = m.part("body")
    pit = m.part("core_pool")
    black = fill("graphite", .8)
    # the foot: a black skid to the tile's edge, and round the pool the plinth that carries the contacts
    b.box((0, 0, 0), (W, 3, W), fill("graphite", 0), up=fill("graphite", .4))
    foot = fill("graphite", 1.1) + shade(0, 0, W, 1, 1.0) + shade(0, 1, W, 1, -.7) + shade(0, 15, W, 1, -1.2) + shade(0, 16, W, 1, .6)
    for k in range(4):
        x = 3 if k % 2 == 0 else C - POOL
        put(b, k, (x, 3, C + POOL), (W - x, FOOT, 157), foot, up=fill("graphite", 1.2) + chequer())
    for k in range(4):
        e, t, u = around(90 * k, math.degrees(math.atan2(D0 - D1, WALL - FOOT)))
        L = round(math.hypot(D0 - D1, WALL - FOOT))
        slab(b, spot(e, t, D0, 0, FOOT), t, u, 2 * HALF, L, 8, Paint(wall))
        for x in (-32, 32):                         # sight slits, and the loading port at the foot of each
            slab(b, spot(e, t, D0 + 2, x, FOOT), t, u, 12, L - 2, 5, Paint(slit), black, fill("graphite", 1.8))
            put(b, k, (C + x - 8, 6, 148), (C + x + 8, FOOT + 3, 159), black, south=Paint(port_front), up=Paint(port_top))
        for x in (16, 80, 144):
            put(b, k, (x - 11, 3, 157), (x + 11, 21, 160), fill("char", .6), south=Paint(contact), up=fill("char", 1) + bolts(y=1, pitch=5))
        # rim: four beams, and a casting at each corner that ties them
        put(b, k, (C - 45, WALL, C + IN), (C + 45, RIM, C + 68), None, only=("south", "north", "up", "down", "east", "west"),
            east=fill("stainless", -1), west=fill("stainless", -1), south=Paint(band), north=Paint(rim_in), up=Paint(rim_top), down=fill("graphite", -.6))
        e, t, u = around(90 * k + 45, 9.3)
        slab(b, spot(e, t, 85.4, 0, FOOT), t, u, 40, 40, 8, Paint(corner), fill("stainless", -.6))
        trunnion(b, e, t, u, spot(e, t, 85.4 - 4.2, 0, FOOT + 25))
        e, t, u = around(90 * k + 45)
        slab(b, spot(e, t, 80.4, 0, WALL - 1), t, u, 34, RIM - WALL, 14, Paint(band), fill("uranium", -.3), Paint(cast_top), fill("graphite", -.6), Paint(rim_in))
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
    for x in (C - 63, C + 60):
        b.box((x, RIM, C - 34), (x + 3, RIM + 2, C + 34), fill("char", .5), up=fill("steel", .6))
    # rods: four in one yoke, sliding on the middle column
    r = m.part("rods", anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=9, rate=.08, wave="tri", offset=1))
    yoke = fill("graphite", 1.8)
    for a in (45, -45):
        r.box((C - 21, 44, C - 2), (C + 21, 47, C + 2), yoke, up=fill("graphite", 1.8) + frame("steel", 0, 1), rot=("y", a, (C, 46, C)))
    for x in (-13, 13):
        for z in (-13, 13):
            r.box((C + x - 2, CTOP - 14, C + z - 2), (C + x + 2, 52, C + z + 2), fill("graphite", 1.2) + shade(0, 0, 9, 1, 1.3) + shade(0, 7, 9, 1, 1), up=fill("graphite", 2) + box(1, 1, 2, 2, "steel", .6), only=("north", "south", "east", "west", "up"))
    w = m.part("core_water")
    w.box((lo, WATER - 1, lo), (hi, WATER, hi), None, up=Paint(ripples), **H)
    bridge(m)
    return m


def trunnion(b, e, t, u, at):
    """A cask trunnion: the stub a crane's yoke takes hold of."""
    n = _cross(t, u)
    for r, w, d0, d1, m in ((7, 6, 0, 2, -.9), (5, 5, 2, 6, .5)):
        tip = [at[k] + n[k] * d1 for k in range(3)]
        for a in (0, 45, 90, 135):
            c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
            q, v = tuple(t[k] * c + u[k] * s for k in range(3)), tuple(u[k] * c - t[k] * s for k in range(3))
            slab(b, [tip[k] - v[k] * r for k in range(3)], q, v, w, 2 * r, d1 - d0, fill("stainless", m), None, fill("stainless", m), fill("stainless", m - .8)).raw = True


def bridge(m):
    """The fuel-handling bridge: a carriage and a leg on either rail, one slim deck, a mast
    with a cell in its grab. The pool lights whatever of it faces the water."""
    p = m.part("bridge", anim=anim("slide", (0, 0, 0), (0, 0, 1), "work", scale=48, offset=-24, rate=.03, wave="tri"))
    y, d = RIM + 2, RIM + 2 + 15                    # the rails, the deck's underside
    around4 = ("north", "south", "east", "west", "up")
    truck = fill("graphite", 1.4) + shade(0, 0, 99, 1, 1) + box(3, 4, 4, 3, "steel", .3) + box(-4, 4, 4, 3, "steel", .3)
    leg = fill("graphite", 1.1) + Paint(lambda f: [add(f, 0, j, .8) for j in range(f.h)] and None)
    for s in (-1, 1):
        x, wet = C + s * 61, ("west", "east")[s < 0]
        p.box((x - 5, y, C - 10), (x + 5, y + 7, C + 10), truck, up=fill("graphite", 1.8) + frame("graphite", 2.4, 1), **{wet: truck + light(0, 4, 20, 3, "glow", 1)})
        p.box((x - 3, y + 7, C - 6), (x + 3, d + 5, C + 6), leg, up=fill("graphite", 1.8), only=around4, **{wet: leg + light(0, 0, 12, 13, "glow", 1)})
    p.box((C - 58, d, C - 6), (C + 58, d + 5, C + 6), None, north=Paint(deck_side), south=Paint(deck_side), up=Paint(deck_top), down=Paint(deck_under))
    p.box((C - 58, d + 5, C - 6), (C + 58, d + 16, C + 6), None, north=Paint(rail), south=Paint(rail), solid=False)
    # hoist and mast
    p.box((C + MAST - 8, d + 5, C - 8), (C + MAST + 8, d + 16, C + 8), fill("steel", .4) + frame("steel", 1.2, 1) + shade(4, 3, 8, 5, -1.4) + light(0, 10, 16, 1, "glow", 1), up=fill("steel", .6) + frame("steel", 1.6, 1), down=fill("graphite", -1))
    p.box((C + MAST - 3, 44, C - 3), (C + MAST + 3, d + 27, C + 3), fill("steel", .1) + Paint(lambda f: [add(f, i, j, -1.5) for j in range(3, f.h, 7) for i in range(f.w)] and None), only=("north", "south", "east", "west"))
    p.box((C + MAST - 5, d + 27, C - 5), (C + MAST + 5, d + 32, C + 5), fill("graphite", 1.6) + shade(0, 0, 99, 1, 1), up=fill("graphite", 2.2))
    p.box((C + MAST - 4, 26, C - 4), (C + MAST + 4, 44, C + 4), fill("graphite", 1.2) + light(1, 5, 6, 10, "glow", 3) + light(3, 5, 2, 10, "glow", 4), up=fill("graphite", 1.6), only=around4)


def models():
    return [reactor()]
