"""Nuclear reactor: a transportable pressurised-water module. A pale vessel with
a bolted head stands in an olive shield tank of water that glows blue; twelve
control-rod drives rise from the head through the plate it is lifted by. Four
pumps, one to a corner, push the heat down into a copper main round the foot,
with three stubs to a side. Fuel goes in through two locks on every side. The
same from all four sides."""
import math
import painters
from kit import Model, anim
from kit.paint import Face, Paint, at
from painters import T, add, bolts, box, brushed, chequer, fan, fill, frame, hazard, hseam, light, louvre, noise, pocket, shade, text, vseam
from shapes import _cross, _dot, boom, cone, lug, ring_, round_cap, sheet

painters.ERA["nuclear-reactor"] = painters.LATE
painters.METAL.add("busbar")
W = 160
C = (80, 80)
FRONT = ("south", "east", "north", "west")
CORNERS = ((138, 138), (138, 22), (22, 22), (22, 138))
DRIVES = [(x, z) for x in (-21, -7, 7, 21) for z in (-21, -7, 7, 21) if abs(x) + abs(z) < 42]
BANK = {(7, 7): 0, (-7, 7): 0, (7, -7): 0, (-7, -7): 0, (21, 7): 1, (7, -21): 1, (-21, -7): 1, (-7, 21): 1}
TANK, MOAT, BARREL, FLANGE = 65, 55, 40, 45
Y_DECK, Y_WATER, Y_FLANGE, Y_HEAD, Y_PLATE = 64, 58, 86, 96, 142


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


def put(p, k, lo, hi, paint, only=("south", "east", "west", "up"), solid=True, glow=False, **faces):
    """A box drawn on the south side, carried round to side k."""
    pts = [(lo[0], lo[2]), (hi[0], hi[2])]
    for _ in range(k):
        pts = [(z, W - x) for x, z in pts]
    (a, c), (b, d) = pts
    name = lambda s: FRONT[(FRONT.index(s) + k) % 4] if s in FRONT else s        # noqa: E731
    f = {s: faces.get(s, paint) for s in only}
    f = {name(s): turned(v, k) if s == "up" else v for s, v in f.items()}
    return p.box((min(a, b), lo[1], min(c, d)), (max(a, b), hi[1], max(c, d)), None, solid=solid, glow=glow, **f)


def every(n, paint):
    """A drawing n wide, repeated round an unrolled vessel."""
    def fn(f):
        g = paint(Face(n, f.h, pal=f.pal)).px
        for y in range(f.h):
            for x in range(f.w):
                if g[y][x % n]:
                    f.px[y][x] = g[y][x % n]
    return Paint(fn)


def drum(b, r, y0, y1, side, n=16, c=C, only=None, inside=None):
    """An upright shell. `side` is drawn once, unrolled, one gore after another
    from the south toward the east."""
    w = math.ceil(2 * r * math.tan(math.pi / n) + .4)
    memo = {}

    def gore(i):
        def fn(f):
            if "f" not in memo:
                memo["f"] = side(Face(w * n, f.h, pal=f.pal))
            f.px = memo["f"].crop(i * w, 0, f.w, f.h).px
        return Paint(fn)
    cone(b, c, r, r, y0, y1, gore if side else None, n=n, only=only, inside=inside)


def annulus(b, c, r, r0, y, up=None, down=None, n=16, lap=.9):
    """A flat ring, its top at y + 1. It laps the shell it closes by a hair, so
    that no daylight shows along the stepped edge."""
    cut = lambda p: p and ring_(round_cap(p, r + lap - .1, n), r0, n)            # noqa: E731
    R = r + 1
    b.box((c[0] - R, y, c[1] - R), (c[0] + R, y + 1, c[1] + R), None, solid=False, up=cut(up), down=cut(down)).facet = "lrtb"


def lying(b, p, q, r, paint, n=8, skip=()):
    """A round pipe between any two points, of n flat staves."""
    v = [k - j for j, k in zip(p, q)]
    L = math.sqrt(_dot(v, v))
    u = tuple(k / L for k in v)
    s = _cross((0, 1, 0), u)
    l = math.sqrt(_dot(s, s))
    s = tuple(k / l for k in s)
    e2 = _cross(u, s)
    half = r * math.tan(math.pi / n)
    w = math.ceil(2 * half + .4)

    def cut(f):
        paint(f)
        for y in range(f.h):
            for x in range(f.w):
                if abs(x + .5 - f.w / 2) > half + .55:
                    f.set(x, y, None)
    for i in range(n):
        if i in skip:
            continue
        a = math.tau * i / n                        # stave 0 lies on top
        e = tuple(e2[k] * math.cos(a) + s[k] * math.sin(a) for k in range(3))
        t = _cross(u, e)
        sheet(b, [(p[k] + q[k]) / 2 + e[k] * (r - .5) for k in range(3)], t, u, w, round(L), Paint(cut))


# ---- surfaces ------------------------------------------------------------------------
def k_(d=0.0):
    return fill("kiosk", d + .35)


def trefoil(x, y):
    """The radiation sign on its plate, 21 by 21. Its blades are drawn row by
    row: a rasterised one turns into a face at this size."""
    rows = {7: (4, 4), 6: (4, 5), 5: (3, 6), 4: (3, 7), 3: (2, 7), 2: (3, 8), 1: (3, 8), 0: (3, 8)}
    foot = {-3: 1, -4: 2, -5: 2, -6: 3, -7: 4, -8: 3}

    def fn(f):
        f.rect(x, y, 21, 21, T("safety", 1.5))
        for j in range(21):
            for i in range(21):
                a, b = abs(i - 10), 9 - j
                if b in rows and rows[b][0] <= a <= rows[b][1] or a <= foot.get(b, -1) or a <= 1 and abs(b) <= 1:
                    f.set(x + i, y + j, T("ink"))
        for i, j in ((0, 0), (20, 0), (0, 20), (20, 20)):
            f.set(x + i, y + j, T("char", 1))
    return Paint(fn)


def big(s, x, y, m="stencil", d=.4):
    """Stencil letters at twice the size, for a wall this large."""
    def fn(f):
        g = text(s, 0, 0, m, d)(Face(len(s) * 4, 5, pal=f.pal)).px
        for j, row in enumerate(g):
            for i, t in enumerate(row):
                if t:
                    f.rect(x + 2 * i, y + 2 * j, 2, 2, t)
    return Paint(fn)


def wall(f):
    """The shield tank, one quarter of it: window bay, sign bay, pump bay, name bay."""
    k_(0)(f)
    f.rect(0, 0, f.w, 4, T("stainless", -.2)), f.rect(0, 4, f.w, 1, T("kiosk", -1.6))
    for x in range(1, f.w, 4):
        add(f, x, 1, 1.2), add(f, x, 2, -1)
    f.rect(0, f.h - 7, f.w, 7, T("graphite", 1.2)), f.rect(0, f.h - 8, f.w, 1, T("kiosk", 1.3))
    g = f.w // 4
    for i in range(4):                              # a double flange down every other joint
        if i % 2:
            continue
        for x, d in ((i * g + g - 1, .9), (i * g + g, -1.6), (i * g + g + 1, .5)):
            for y in range(5, f.h - 8):
                add(f, x, y, d if y % 5 != 2 or d < 0 else d + 1)
    for i in (1, 3):                                # a lamp under the rim, and what it lights
        x0 = i * g + 8
        for y in range(6, 20):
            for x in range(x0 - 4, x0 + 15):
                e = abs(x - x0 - 5) - 5 - (y - 6) * .4
                if e < 0:
                    add(f, x, y, 1.3 * (1 - (y - 6) / 14))
        f.rect(x0, 5, 11, 1, ("cold", 6, 1))
    trefoil(g + 3, 10)(f)
    big("R1", 3 * g + 6, 11)(f), text("188T", 3 * g + 6, 23)(f)


def grey(d=0.0, seam=True):
    """Pale vessel steel, one gore after another."""
    def fn(f):
        brushed(d, "h")(f)
        if seam:
            for y in range(f.h):
                add(f, 0, y, -.35)
    return Paint(fn)


def deck(f):
    """The walkway over the shield: olive tread plate between two steel kerbs."""
    k_(.6)(f)
    chequer()(f)
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            r = max(abs((x + .5 - c) * math.cos(a) + (y + .5 - c) * math.sin(a)) for a in [math.pi * n / 8 for n in range(8)])
            if r > TANK - 1.4 or r < MOAT + 1.6:
                f.set(x, y, T("stainless", .2 if r > 60 else -1))
            if min(abs(x + .5 - c), abs(y + .5 - c)) < .6:
                add(f, x, y, -1.4)
    return f


def lagged(f):
    """The leg under a pump: olive end rings, a bank of cooling ribs between them."""
    k_(-.1)(f)
    for y in range(f.h):
        for x in range(f.w):
            if 6 <= y < f.h - 10:
                add(f, x, y, (1, -.2, -2)[x % 3] if y % 14 > 1 else -1.2)
    for y in (4, 5, f.h - 10, f.h - 9):
        f.rect(0, y, f.w, 1, T("stainless", -.4 if y % 2 else -1.2))


def glow_ring(r1, r0):
    """Water lit from the core: white-blue at the vessel, deep blue at the wall."""
    def fn(f):
        c = f.w / 2
        for y in range(f.h):
            for x in range(f.w):
                dx, dy = x + .5 - c, y + .5 - c
                q = (r1 - math.hypot(dx, dy)) / (r1 - r0)
                a = math.atan2(dy, dx) / math.tau * 48
                k = .4 + 5.6 * max(0, q) ** 1.35 + 1.0 * (noise(a, q * 4, 1.6, 5) - .5)
                f.set(x, y, ("cherenkov", max(0, min(6, round(k))), 1))
    return Paint(fn)


def barrel(f):
    brushed(.7, "h")(f)
    for x in range(f.w):
        for y, d in ((9, -1.3), (10, .5), (0, -1.6), (1, -.9)):
            add(f, x, y, d)
        for j, t in enumerate((1, 2, 3, 4, 5, 6)):    # the water's light climbs the steel
            if j > 2 or (x + j) % 2 == 0:
                f.set(x, f.h - 6 + j, ("cherenkov", t, 1))


def window(f):
    """Lead glass a foot thick: the core barrel seen dark in blue water."""
    fill("stainless", -.4)(f)
    frame("stainless", .4, 1)(f)
    for x in range(2, f.w, 4):
        for y in (1, f.h - 2):
            add(f, x, y, 1.3)
    for y in range(5, f.h - 4, 4):
        for x in (1, f.w - 2):
            add(f, x, y, 1.3)
    x0, y0, w, h = 4, 4, f.w - 8, f.h - 8
    f.rect(x0, y0, w, h, T("ink"))
    for j in range(1, h - 1):
        for i in range(1, w - 1):
            q = 1 - math.hypot((i + .5 - w / 2) / (w * .62), (j + .5 - h / 2) / (h * .75))
            t = .2 + 6 * q
            if 5 <= i < w - 5 and j > 3 and (i - 5) % 4 == 3:
                t -= 2.6                            # gaps between the fuel elements
            if 4 <= i < w - 4 and j == 3:
                t = 1
            f.set(x0 + i, y0 + j, ("cherenkov", max(0, min(6, round(t))), 1))


def lock_top(f):
    """A fuel lock from above: a steel plate, a round port, the pinned end of a cell in it."""
    fill("steel", -.4)(f)
    frame("steel", .4, 1)(f)
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            r = math.hypot(x + .5 - c, y + .5 - c)
            if r < 6.6:
                f.set(x, y, T("stainless", 1.2) if r > 5.4 else T("ink", 0))
            if abs(x + .5 - c) < 3 and abs(y + .5 - c) < 3:
                f.set(x, y, T("stainless", 1.6 if x % 2 and y % 2 else -.8))
    for x, y in ((1, 1), (f.w - 2, 1), (1, f.h - 2), (f.w - 2, f.h - 2)):
        f.set(x, y, T("char", 0))


def drive(f):
    """Magnet stack of one control-rod drive: dark coils between bright collars."""
    fill("stainless", .4)(f)
    for y in range(f.h):
        for x in range(f.w):
            if 8 <= y < 26:
                f.set(x, y, T("graphite", (1.8, 1.2, -.2)[y % 3]))
        add(f, 0, y, .5), add(f, f.w - 1, y, -.6)
    f.rect(0, 7, f.w, 1, T("stainless", 1.6)), f.rect(0, 26, f.w, 1, T("stainless", 1.4))


def rod(f):
    """The tail of a control rod, marked off in black so that a step shows."""
    fill("stainless", .8)(f)
    f.rect(0, 0, f.w, 2, T("graphite", 1.6))
    for y in range(4, f.h, 3):
        f.rect(0, y, f.w, 1, T("ink", 0))


def plate_top(f):
    """The lifting plate: olive, a hole for each drive, bolts round the edge."""
    k_(.7)(f)
    c = f.w // 2
    for y in range(f.h):
        for x in range(f.w):
            r = max(abs((x + .5 - c) * math.cos(a) + (y + .5 - c) * math.sin(a)) for a in (0, math.pi / 4, math.pi / 2, 3 * math.pi / 4))
            if r > 30.5:
                add(f, x, y, .8)
            elif r > 29.5:
                add(f, x, y, -1.2)
    for x, z in DRIVES:
        f.rect(c + x - 4, c + z - 4, 8, 8, T("ink", 0))


def fins(m, d, pitch=3):
    def fn(f):
        fill(m, d)(f)
        for y in range(f.h):
            for x in range(f.w):
                if x % pitch == 0:
                    add(f, x, y, -1.6)
                elif x % pitch == 1:
                    add(f, x, y, .6)
    return Paint(fn)


def main(d=0.0, up=False):
    """The heat main: two copper bars and a dark joint between, a steel clamp now and then."""
    def fn(f):
        fill("busbar", d)(f)
        for y in range(f.h):
            for x in range(f.w):
                a = y if f.w >= f.h else x
                L = min(f.w, f.h)
                add(f, x, y, 1.1 if a in (0, L // 2 + 1) else -1.6 if a in (L // 2 - 1, L // 2) else .5 if a in (1, L // 2 + 2) else -.6 if a == L - 1 else 0)
        for q in range(8, max(f.w, f.h), 16):
            f.rect(*((q, 0, 2, f.h) if f.w >= f.h else (0, q, f.w, 2)), T("graphite", 2))
    return Paint(fn)


def stub_top(f):
    """Copper seen from above, the hot slot down its middle."""
    for y in range(f.h):
        for x in range(f.w):
            r = abs(x + .5 - f.w / 2)
            f.set(x, y, ("fire", 0, 1) if r < 1 else T("busbar", -1.4 if r < 2 else 1.4 if r > 8 else (0, .8, .3)[int(r) % 3]))


def stub_side(f):
    fill("busbar", .2)(f)
    for x in range(f.w):
        for y, d in ((0, 1), (5, -.6), (8, .9), (f.h - 1, -1.2)):
            add(f, x, y, d)
        f.rect(x, 6, 1, 2, ("fire", 0, 1))


def coupling(f):
    """The end of a stub: a bolted plate, four copper bars in it and the hot cross between them."""
    fill("char", .6)(f)
    frame("char", 1.2, 1)(f)
    for x in (1, f.w - 3):
        for y in (2, f.h - 4):
            f.rect(x, y, 2, 2, T("steel", .8))
    for j in range(14):
        for i in range(16):
            x, y = abs(i - 7.5), abs(j - 6.5)
            f.set(3 + i, 2 + j, (("fire", 0, 1) if x < 3 and y < 3 else T("ink", 0)) if x < 1 or y < 1 else T("busbar", 1.2 if x > 6.6 or y > 5.6 else .4))


# ---- the machine ---------------------------------------------------------------------
def reactor():
    m = Model("nuclear-reactor", (5, 5), "none", res=32, contact=0, pose={"work": .35})
    b = m.part("body")
    gr = fill("graphite", 1)
    # one steel raft, nothing poured
    raft = fill("graphite", .8) + shade(0, 0, W, 1, .9) + pocket(39, 103, y=1, w=16, h=3, c="kiosk")
    b.box((1, 0, 1), (159, 5, 159), raft, up=fill("graphite", 1.3) + chequer() + vseam(40, 116) + hseam(40, 116))
    # copper main, and three stubs to a side, the size of the heat pipe that meets them
    for k in range(4):
        put(b, k, (4, 5, 146), (156, 15, 156), main(-.2), only=("south", "north", "up"), up=main(.1))
        for x in (16, 80, 144):
            put(b, k, (x - 9, 5, 144), (x + 9, 19, 157), Paint(stub_side), only=("east", "west", "up"), up=Paint(stub_top))
            put(b, k, (x - 11, 3, 157), (x + 11, 21, 160), fill("char", .4) + bolts(x=1, pitch=5, start=3), only=("south", "north", "east", "west", "up"), south=Paint(coupling), up=fill("char", .8) + bolts(y=1, pitch=5))
    # shield tank, its deck, the lit water
    drum(b, TANK, 5, Y_DECK, every(4 * 27, Paint(wall)))
    annulus(b, C, TANK, MOAT, Y_DECK - 1, up=Paint(deck))
    drum(b, MOAT, Y_WATER, Y_DECK, None, inside=fill("kiosk", -.6) + light(0, -1, 40, 2, "cherenkov", 3))
    annulus(b, C, MOAT + 1, BARREL - 1, Y_WATER - 1, up=glow_ring(MOAT, BARREL))
    # vessel, flange, head
    drum(b, BARREL, Y_WATER, Y_FLANGE, Paint(barrel))
    fl = grey(.5) + shade(0, 4, 999, 1, -2.2) + shade(0, 5, 999, 1, .8)
    drum(b, FLANGE, Y_FLANGE, Y_HEAD, fl)
    annulus(b, C, FLANGE, 37, Y_HEAD - 1, up=brushed(.8, "h"))
    annulus(b, C, FLANGE, BARREL - 1, Y_FLANGE, down=light(0, 0, 99, 99, "cherenkov", 2))
    cone(b, C, 38, 33, Y_HEAD, Y_HEAD + 9, grey(1))
    cone(b, C, 33, 20, Y_HEAD + 9, Y_HEAD + 16, grey(1.2))
    # head studs, and the lifting legs that take their place on the four axes
    nut = fill("char", .8) + shade(0, 0, 9, 1, 1) + shade(0, 6, 9, 1, -1.6) + shade(0, 7, 9, 9, .8)
    for i in range(24):
        if i % 6:
            b.box((78, Y_HEAD, 119), (82, Y_HEAD + 9, 123), nut, up=fill("char", 1.6), only=("north", "south", "east", "west", "up"), solid=False, rot=("y", 15 * i, (80, 0, 80)))
    for i, (dx, dz) in enumerate(((0, 1), (1, 0), (0, -1), (-1, 0))):
        put(b, i, (75, Y_HEAD, 117), (86, Y_HEAD + 6, 125), k_(.4), up=k_(.8))
        boom(b, (80 + 40 * dx, Y_HEAD + 5, 80 + 40 * dz), (80 + 30 * dx, Y_PLATE + 1, 80 + 30 * dz), 7, 5, k_(.4))
    # lifting plate
    cone(b, C, 32, 32, Y_PLATE, Y_PLATE + 5, k_(.5) + shade(0, 0, 40, 1, .8) + shade(0, 4, 40, 1, -1), n=8)
    annulus(b, C, 32, 0, Y_PLATE + 4, up=Paint(plate_top), n=8)
    annulus(b, C, 32, 0, Y_PLATE, down=gr + Paint(lambda f: [f.set(x, y, ("cold", 5, 1)) for y in range(f.h) for x in range(f.w) if 27 < max(abs(x - 32.5), abs(y - 32.5)) < 29 and min(abs(x - 32.5), abs(y - 32.5)) < 11] and None), n=8)
    for x in (60, 100):
        for z in (60, 100):
            lug(b, x, Y_PLATE + 5, z, "x", "steel", .4, 8)
    # drives
    for x, z in DRIVES:
        b.box((80 + x - 5, Y_HEAD + 6, 80 + z - 5), (80 + x + 5, Y_PLATE, 80 + z + 5), Paint(drive), only=("north", "south", "east", "west"))
        b.box((80 + x - 3, Y_PLATE + 5, 80 + z - 3), (80 + x + 3, Y_PLATE + 17, 80 + z + 3), brushed(-.2) + box(0, 0, 9, 2, "graphite", 1) + light(3, 4, 1, 5, "cherenkov", 6), only=("north", "south", "east", "west", "up"), up=fill("graphite", 1.5))
    # pumps
    for i, c in enumerate(CORNERS):
        drum(b, 12, 13, 63, Paint(lagged), n=8, c=c)
        drum(b, 16, 63, 82, fill("graphite", 1.5) + shade(0, 0, 999, 1, 1) + shade(0, 8, 999, 1, -1.4) + shade(0, 9, 999, 1, .7) + bolts(y=5, pitch=4) + bolts(y=12, pitch=4) + every(14, light(4, 15, 6, 1, "cold", 5)), n=8, c=c)
        annulus(b, c, 16, 0, 63, down=gr, n=8)
        annulus(b, c, 16, 12, 81, up=fill("graphite", 2) + bolts(y=2, pitch=5), n=8)
        drum(b, 14, 82, 88, k_(.4) + shade(0, 0, 99, 1, .7), n=8, c=c, inside=fill("graphite", -1))
        annulus(b, c, 14, 0, 82, up=fill("graphite", -1.4), n=8)
        annulus(b, c, 14, 11, 87, up=k_(.8), n=8)
        dx, dz = (1 if c[0] > 80 else -1) * math.sqrt(.5), (1 if c[1] > 80 else -1) * math.sqrt(.5)
        lying(b, (80 + 39 * dx, 75, 80 + 39 * dz), (80 + 66 * dx, 75, 80 + 66 * dz), 7, brushed(.3, "h") + shade(0, 5, 9, 2, -1.8) + shade(0, 19, 9, 2, -1.8), skip=(4,))
        f = m.part("fan%d" % i, anim=anim("spin", (c[0], 0, c[1]), (0, 1, 0), "work", scale=720))
        f.box((c[0] - 11, 85, c[1] - 11), (c[0] + 11, 86, c[1] + 11), fan("stainless", -.4, 6), only=("up",), solid=False)
    # handrail round the deck, open where the pipes cross
    cone(b, C, 64, 64, Y_DECK, Y_DECK + 17, painters.rail("safety", .2, 13), only=[i for i in range(16) if i % 4 != 2], inside=painters.rail("safety", .2, 13))
    # each side: a window on the core, a fuel lock either side of it
    st = k_(.3) + shade(0, -1, 40, 4, -.8)
    for k in range(4):
        put(b, k, (64, 26, 142), (96, 56, 150), fill("stainless", -.4), only=("south", "east", "west", "up", "down"), south=Paint(window), up=brushed(.6))
        for x in (48, 112):
            put(b, k, (x - 10, 5, 128), (x + 10, 28, 158), st + vseam(10), south=st + box(2, 5, 16, 14, "graphite", 1) + louvre(4, 8, 12, 9) + hazard(0, 0, 20, 3, 3), up=fill("graphite", 1.2))
            put(b, k, (x - 8, 28, 139), (x + 8, 32, 155), fill("steel", -.4) + light(2, 1, 2, 1, "go", 0), up=Paint(lock_top))
    # rods: three banks, each stepping in its own time
    for n in range(3):
        r = m.part("rods%d" % n, anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=10, rate=(1, 2, 1)[n], wave="tri", offset=(0, 0, 4)[n]))
        for x, z in DRIVES:
            if BANK.get((x, z), 2) == n:
                r.box((80 + x - 2, Y_PLATE + 2, 80 + z - 2), (80 + x + 2, Y_PLATE + 20, 80 + z + 2), Paint(rod), only=("north", "south", "east", "west", "up"), up=fill("graphite", 1.6) + light(1, 1, 2, 2, "cherenkov", 6))
    # the warning lamp in the middle of the drives
    b.box((79, Y_PLATE + 5, 79), (81, Y_PLATE + 32, 81), gr, only=("north", "south", "east", "west"))
    m.part("lamp").box((78, Y_PLATE + 32, 78), (82, Y_PLATE + 36, 82), Paint(lambda f: f.rect(0, 0, f.w, f.h, ("red", 0))), glow=True)
    return m


def models():
    return [reactor()]
