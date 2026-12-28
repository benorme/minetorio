"""Nuclear reactor, variation B: the ribbed vessel. One round pressure vessel
fills the footprint, held in a ring of twenty deep steel ribs like the casing of
a turbine. Between every pair of ribs a tall slot of lead glass shows the core.
The ribs lean in over the shoulder to a clamp ring; on it sits a bolted head
with a round window straight down into the lit pool, and a crown of control
rods that rises and sinks as one. A plain black channel skid carries the twelve
heat contacts and the fuel locks. The same from all four sides."""
import math
import painters
import palette
from kit import Model, anim
from kit.paint import Paint
from painters import T, add, bolts, box, brushed, chequer, fill, frame, h01, noise, shade, text
from shapes import _cross, lug, ring_, round_cap, sheet

NAME = "nuclear-reactor"
painters.ERA[NAME] = painters.LATE
painters.PAINT.add("uranium")                           # paints.json: the trim of everything nuclear
GLOW = ["#0a3d1a", "#0f6a2b", "#18993f", "#3fd268", "#a6f5b4"]          # the one uranium light (art/review/ITEMS.md)
palette.PALETTE.roles["light"]["glow"] = GLOW
palette.PALETTE.ramps["glow"] = [tuple(int(c[i:i + 2], 16) for i in (1, 3, 5)) for c in GLOW]

W, C = 160, 80
N, STEP = 20, 18                                        # ribs, and the angle from one to the next
DECK = 25                                               # top of the skid
R_RIB, R_SHELL, R_NECK = 76, 66, 57                     # outside of the ribs, the vessel between them, the clamp ring
Y_FOOT, Y_KNEE, Y_NECK = 32, 112, 133                   # ribs: foot, where they lean in, where they are clamped
SILL, SLOT = 41, 3.5                                      # foot of the slots and half their width
SIDE = ("south", "east", "north", "west")


# ---- placing things round the axis ---------------------------------------------------
def gore(b, a, p, q, w, out=None, inn=None, glow=False, taper=True, raw=False):
    """One flat plate at angle `a` (0 south, 90 east), from (radius, height) p up
    to q. `taper` trims it to its share of the ring, w being the ring's count."""
    (r0, y0), (r1, y1) = p, q
    L = math.hypot(r1 - r0, y1 - y0)
    k = math.tan(math.pi / w) if taper else 0
    wide = math.ceil(2 * max(r0, r1) * k + .4) if taper else w
    a = math.radians(a)
    e, t = (math.sin(a), 0, math.cos(a)), (math.cos(a), 0, -math.sin(a))
    u = tuple((e[j] * (r1 - r0) + (y1 - y0 if j == 1 else 0)) / L for j in range(3))
    n = _cross(t, u)
    rm = (r0 + r1) / 2
    back = .5 if out else -.5                       # the drawn side lies on the line, whichever it is
    at = [(C, 0, C)[j] + e[j] * rm + ((y0 + y1) / 2 if j == 1 else 0) - n[j] * back for j in range(3)]

    def cut(paint):
        def fn(f):
            paint(f)
            for y in range(f.h) if taper else ():
                half = (rm + (f.h / 2 - y - .5) * (r1 - r0) / L) * k + .55
                for x in range(f.w):
                    if abs(x + .5 - f.w / 2) > half:
                        f.set(x, y, None)
        return paint and Paint(fn)
    return sheet(b, at, t, u, wide, max(1, round(L + .4)), cut(out), cut(inn), glow=glow, raw=raw)


def ring(b, p, q, n, out=None, inn=None, phase=0, **kw):
    """A round shell of n flat plates. `out` may be a Paint or a function of the plate."""
    pick = lambda s, i: s(i) if s and not isinstance(s, Paint) else s                   # noqa: E731
    for i in range(n):
        gore(b, 360 / n * (i + phase), p, q, n, pick(out, i), pick(inn, i), **kw)


def flat(b, r, r0, y, n, up=None, down=None, **kw):
    """A flat ring of n trapezoids, so that its edge is as clean as the shell's.
    Row 0 of the drawing is its inner edge seen from above, its outer from below."""
    if up:                                          # laps the shell under it by a hair, so no daylight shows
        ring(b, (r + .1, y), (r0, y), n, up, **kw)
    if down:
        ring(b, (r0, y), (r + .1, y), n, down, **kw)


def disc(b, r, r0, y, up=None, down=None, n=20, lap=.9, phase=0, **kw):
    """A flat ring, its top at y + 1, lapping the shell it closes by a hair."""
    k = 1 if phase else 0

    def cut(paint):
        if not paint:
            return None
        ang = [(math.sin(math.tau * (i + phase) / n), math.cos(math.tau * (i + phase) / n)) for i in range(n)]

        def fn(f):
            paint(f)
            for y in range(f.h):
                for x in range(f.w):
                    m = max((x + .5 - f.w / 2) * c + (y + .5 - f.h / 2) * s for c, s in ang)
                    if m > r + lap or m < r0:
                        f.set(x, y, None)
        return Paint(fn)
    R = math.ceil(r + lap) + 1
    x = b.box((C - R, y, C - R), (C + R, y + 1, C + R), None, solid=False, up=cut(up), down=cut(down), **kw)
    x.facet = "lrtb"
    return x


def around(m, n, phase=0):
    """Put boxes drawn on the south side round the axis: `for p in around(part, 20): p.box(...)`."""
    for i in range(n):
        with m.rotated("y", 360 / n * (i + phase), (C, 0, C)):
            yield m


def side(p, k, lo, hi, paint, only=("south", "east", "west", "up"), **faces):
    """A box drawn on the south side, carried round to side k (square to the grid)."""
    pts = [(lo[0], lo[2]), (hi[0], hi[2])]
    for _ in range(k):
        pts = [(z, W - x) for x, z in pts]
    (a, c), (b, d) = pts
    name = lambda s: SIDE[(SIDE.index(s) + k) % 4] if s in SIDE else s                  # noqa: E731
    f = {name(s): faces.get(s, paint) for s in only}
    return p.box((min(a, b), lo[1], min(c, d)), (max(a, b), hi[1], max(c, d)), None, **f)


# ---- ribs and slots --------------------------------------------------------------------
def rib_face(i):
    """The outside of a rib: ground steel, both arrises bright, bolted at foot
    and knee, with its number for whoever puts it together."""
    def fn(f):
        brushed(.1)(f)
        for y in range(f.h):
            add(f, 0, y, 1.2), add(f, 1, y, .3), add(f, f.w - 1, y, -1)
        for y0 in (3, f.h - 6):
            for x in (2, f.w - 4):
                f.rect(x, y0, 2, 3, T("char", .2)), f.set(x, y0, T("steel", .6)), f.set(x + 1, y0, T("steel", -.4))
        for x in range(f.w):
            add(f, x, f.h - 12, -1.6), add(f, x, f.h - 11, .8)
        text("%02d" % (i + 1), 2, f.h - 21, "graphite", 1)(f)
    return Paint(fn)


def rib_flank(outer_left):
    """A rib's flank, cut to its profile: upright, then leaning in to the neck.
    Its outer flange catches the light; the web behind it is in shade."""
    def fn(f):
        for y in range(f.h):
            Y = Y_NECK - 1 - y
            for x in range(f.w):
                d = x if outer_left else f.w - 1 - x                                    # in from the outside
                lean = max(0, Y + .5 - Y_KNEE) * (R_RIB - R_NECK) / (Y_NECK - Y_KNEE) 
                e = d - lean
                f.set(x, y, None if e < 5.4 and lean > 0 else T("stainless", (.1, -.5, -.9)[max(0, int(e))] if e < 3 else -2 if e < 4 else -1.6))
    return Paint(fn)


def shoulder(b, a):
    """The flanks of a rib where it leans: strips laid along the slope, so that
    the outline is one straight edge."""
    a = math.radians(a)
    e, t = (math.sin(a), 0, math.cos(a)), (math.cos(a), 0, -math.sin(a))
    dr, dy = R_NECK - R_RIB, Y_NECK - Y_KNEE
    L = math.hypot(dr, dy)
    u = tuple((e[j] * dr + (dy if j == 1 else 0)) / L for j in range(3))
    n = _cross(t, u)
    mid = [(C, 0, C)[j] + e[j] * (R_RIB + R_NECK) / 2 + ((Y_KNEE + Y_NECK) / 2 if j == 1 else 0) - n[j] * 3 for j in range(3)]

    def strip(f, flip):
        for y in range(f.h):
            for x in range(f.w):
                d = f.w - 1 - x if flip else x
                up = (1 - (y + .5) / f.h) * dy + (d + .5) * dr / L                  # height over the knee: below it the upright takes over
                f.set(x, y, T("stainless", (.1, -.5, -.9, -2, -1.6, -1.6)[d]) if up > 0 else None)
    for s in (1, -1):                               # the plate's width runs from the slope inward
        w = tuple(-s * k for k in n)
        o = tuple(s * k for k in t)
        sheet(b, [mid[j] + o[j] * 4.5 for j in range(3)], w, u, 6, round(L), Paint(lambda f, s=s: strip(f, s < 0)))


def slit(lean=False):
    """The vessel between two ribs: black plate, a slot cut down the middle."""
    def fn(f):
        fill("graphite", .2)(f)
        c = f.w / 2
        for y in range(f.h):
            for x in range(f.w):
                r = abs(x + .5 - c)
                if r < SLOT and (y >= 4 if lean else y < f.h - (SILL - Y_FOOT)):
                    f.set(x, y, None)
                elif r < SLOT + 1:
                    f.set(x, y, T("steel", -1.6))
    return Paint(fn)


def core(y0, y1):
    """What shows in a slot: a row of fuel pins behind thick glass, brightest at
    the core's own height, crossed by the grids that space them."""
    def fn(f):
        c = f.w / 2
        for y in range(f.h):
            Y = y1 - (y + .5) * (y1 - y0) / f.h
            hot = max(0, 1 - ((Y - 78) / 46) ** 2)
            for x in range(f.w):
                r = abs(x + .5 - c)
                k = .7 + 2.1 * hot - (.8 if .8 < r <= 1.7 else 0) if r < 2.6 else .1 + .9 * hot
                if round(Y - SILL) % 16 < 2:
                    k = -.4 if round(Y - SILL) % 16 else 0
                f.set(x, y, ("glow", max(0, min(3, round(k)))))
    return Paint(fn)


def spill(outer_left):
    """The slot's light on the roots of the ribs, fading out along them."""
    def fn(f):
        for y in range(f.h):
            Y = Y_NECK - 1 - y
            lean = max(0, Y - Y_KNEE + 1) * (R_RIB - R_NECK) / (Y_NECK - Y_KNEE)        # the vessel leans in with the rib
            hot = max(0, 1 - ((Y - 78) / 46) ** 2)
            for x in range(f.w):
                q = (f.w - 1 - x if outer_left else x) + lean - (f.w - 5)               # out from the vessel's wall
                f.set(x, y, ("glow", 1 if q < 2 * hot else 0) if SILL - 1 < Y < Y_NECK - 5 and 0 <= q < 1 + 3 * hot else None)
    return Paint(fn)


# ---- the head --------------------------------------------------------------------------
def pool(f):
    """Straight down into the core: square fuel elements in lit water."""
    c = f.w / 2
    for y in range(f.h):
        for x in range(f.w):
            a, b = x + .5 - c, y + .5 - c
            i, j = math.floor(a / 7 + .5), math.floor(b / 7 + .5)
            u, v = abs(a - 7 * i), abs(b - 7 * j)
            r = math.hypot(i, j)
            if r < 3.3:
                k = 3.7 - .85 * r + .7 * (h01(min(abs(i), abs(j)), max(abs(i), abs(j)), 5) - .5)
                if max(u, v) > 3:
                    k -= 1.6
                elif u < 1 and v < 1:
                    k += 1
            else:
                k = .9 - .2 * (math.hypot(a, b) - 23)
            f.set(x, y, ("glow", max(0, min(4, round(k)))))


def pool_wall(f):
    for y in range(f.h):
        for x in range(f.w):
            f.set(x, y, ("glow", 0 if y < 3 else 1 if y < 7 else 2))


def nut(f):
    fill("char", .5)(f)
    for x in range(f.w):
        add(f, x, 0, 1), add(f, x, f.h - 1, -1)


def rod(f):
    """A control rod's tail: bright, banded in black so that a step shows."""
    fill("stainless", .8)(f)
    for y in range(3, f.h, 5):
        f.rect(0, y, f.w, 2, T("ink", 0))


# ---- the skid --------------------------------------------------------------------------
def deck(f):
    """Black tread plate, a bright worn kerb, slots of the corner castings."""
    fill("graphite", 1)(f)
    chequer()(f)
    for y in range(f.h):
        for x in range(f.w):
            e = min(x, y, f.w - 1 - x, f.h - 1 - y)
            if e < 2:
                f.set(x, y, T("graphite", 2 if e == 0 else 1.2))
            elif e == 2:
                f.set(x, y, T("graphite", -.8))
    for x in (3, f.w - 13):
        for y in (3, f.h - 13):
            f.rect(x, y, 10, 10, T("char", 1.2)), f.rect(x + 3, y + 3, 4, 4, T("ink", 0))
    text("260T", 15, 4, "stencil", -.8)(f), text("260T", f.w - 31, f.h - 9, "stencil", -.8)(f)


def web(f):
    fill("graphite", .3)(f)
    for x in range(f.w):
        add(f, x, 0, -1), add(f, x, f.h - 1, .5)


def contact(f):
    """The end of a heat bar, dark: a bolted plate, four bars, the gaps between."""
    fill("char", .7)(f)
    frame("char", 1.3, 1)(f)
    for x in (1, f.w - 3):
        for y in (2, f.h - 4):
            f.rect(x, y, 2, 2, T("steel", .6))
    for j in range(14):
        for i in range(16):
            x, y = abs(i - 7.5), abs(j - 6.5)
            f.set(3 + i, 2 + j, T("ink", 0) if x < 1 or y < 1 else T("char", 2.4 if x > 6.6 or y > 5.6 else 1.4))


def lock(f):
    """A fuel lock: a round steel breech in a dark plate with a painted edge."""
    fill("char", .2)(f)
    frame("uranium", .4, 1)(f)
    c, d = f.w / 2, f.h / 2
    for y in range(f.h):
        for x in range(f.w):
            r = math.hypot(x + .5 - c, y + .5 - d)
            if r < 6.2:
                f.set(x, y, T("steel", .5 if y < d else -.4) if r > 4.6 else T("ink", 0) if r > 3.3 else T("steel", -.6))
    for x, y in ((2, 2), (f.w - 3, 2), (2, f.h - 3), (f.w - 3, f.h - 3)):
        f.set(x, y, T("steel", .6))
    f.rect(int(c) - 1, int(d) - 1, 2, 2, ("glow", 3, 1))


def reactor():
    m = Model(NAME, (5, 5), "none", res=32, contact=0, pose={"work": .42})
    b = m.part("body")
    dark = fill("graphite", .6)
    # skid: a channel section all round, the contacts nested between its flanges
    b.box((0, 0, 0), (W, 3, W), fill("graphite", 1.1), up=fill("graphite", .8))
    b.box((5, 3, 5), (W - 5, 21, W - 5), Paint(web))
    b.box((0, 21, 0), (W, DECK, W), fill("graphite", 1.2) + shade(0, 3, W, 1, -1), up=Paint(deck), down=fill("graphite", -1))
    for k in range(4):
        side(b, k, (0, 3, 155), (5, 21, 160), fill("char", .8), only=("south", "west"))
        for x in (16, 80, 144):
            side(b, k, (x - 11, 3, 155), (x + 11, 21, 160), fill("char", .3), south=Paint(contact), only=("south", "east", "west"))
        for x in (48, 112):
            side(b, k, (x - 9, 3, 155), (x + 9, 21, 159), fill("uranium", -.5), south=Paint(lock), only=("south", "east", "west"))
    # bed ring under the ribs
    ring(b, (78, DECK), (78, Y_FOOT), N, fill("char", .5) + bolts(y=2, pitch=6) + shade(0, 0, 99, 1, .8))
    flat(b, 78, R_SHELL - 1, Y_FOOT, N, up=fill("char", .9) + shade(0, -1, 99, 1, .7))
    # the vessel between the ribs, slotted, and the light behind it
    g = m.part("glow_slots")
    ring(b, (R_SHELL, Y_FOOT), (R_SHELL, Y_KNEE), N, slit(), phase=.5)
    ring(b, (R_SHELL, Y_KNEE), (R_NECK - 9, Y_NECK), N, slit(True), phase=.5)
    ring(g, (R_SHELL - 3, SILL - 2), (R_SHELL - 3, Y_KNEE), N, core(SILL - 2, Y_KNEE), phase=.5, glow=True)
    ring(g, (R_SHELL - 3, Y_KNEE - 1), (R_NECK - 12, Y_NECK - 1), N, core(Y_KNEE, Y_NECK), phase=.5, glow=True)
    # ribs
    x0, x1, zi, zo = C - 5, C + 5, C + R_NECK, C + R_RIB
    for i, p in enumerate(around(b, N)):
        p.box((x0, Y_FOOT, zi), (x1, Y_NECK, zo), None, east=rib_flank(True), west=rib_flank(False), solid=False).facet = "lrtb"
        p.box((x0, Y_FOOT, zo - 1), (x1, Y_KNEE, zo), None, south=rib_face(i), solid=False)
    for i in range(N):
        gore(b, STEP * i, (R_RIB, Y_KNEE), (R_NECK, Y_NECK), 10, brushed(.7) + shade(0, 0, 1, 99, .8) + shade(9, 0, 1, 99, -.8), taper=False)
        shoulder(b, STEP * i)
    s = m.part("glow_spill")
    for p in around(s, N):
        z = C + R_NECK - 9
        p.box((x0 - 1, Y_FOOT, z), (x1 + 1, Y_NECK, C + R_SHELL + 4), None, east=spill(True), west=spill(False), solid=False, glow=True)
    # clamp ring, painted; the head's flange on it, and the studs
    ring(b, (60, Y_NECK - 2), (60, Y_NECK + 8), N, fill("uranium", .2) + shade(0, 0, 99, 1, .9) + shade(0, 9, 99, 1, -1) + bolts(x=9, pitch=5, start=3))
    flat(b, 60, 46, Y_NECK - 2, N, down=dark)
    flat(b, 60, 54, Y_NECK + 8, N, up=fill("uranium", .5))
    ring(b, (55, Y_NECK + 8), (55, Y_NECK + 14), N, brushed(.4, "h") + shade(0, 0, 99, 1, .8))
    flat(b, 55, 40, Y_NECK + 14, N, up=fill("stainless", .5) + shade(0, -1, 99, 1, .6))
    H = Y_NECK + 14
    for p in around(b, N):
        p.box((C - 2, H, C + 48), (C + 2, H + 3, C + 52), Paint(nut), up=fill("char", 1.2) + box(1, 1, 2, 2, "steel", 0), only=("north", "south", "east", "west", "up"), solid=False)
    for p in around(b, 4, .5):                      # it is lifted off by four eyes
        lug(p, C, H, C + 49, "x", "steel", .2, 8)
    # domed head and the window's collar
    ring(b, (45, H), (34, H + 6), N, fill("stainless", .5))
    ring(b, (32, H + 4), (32, H + 10), N, fill("char", .6) + shade(0, 0, 99, 1, 1))
    flat(b, 32, 26, H + 10, N, up=fill("char", 1.2) + box(4, 2, 2, 2, "steel", .4))
    w = m.part("glow_pool")
    ring(w, (26.2, H - 2), (26.2, H + 10), N, inn=Paint(pool_wall), glow=True)
    disc(w, 26, 0, H - 3, up=Paint(pool), glow=True)
    # crown of rods: eight fixed drives in the head, eight rods, the ring that ties them
    r = m.part("rods", anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=14, wave="tri"))
    for p in around(b, 8, .5):
        p.box((C - 5, H, C + 34), (C + 5, H + 11, C + 44), fill("char", .5) + shade(0, 0, 10, 1, 1) + shade(0, 3, 10, 1, -1.4) + shade(0, 6, 10, 1, -1.4) + shade(0, 9, 10, 1, -1.4),
              up=fill("char", 1.2) + box(2, 2, 6, 6, "ink"), only=("north", "south", "east", "west", "up"), solid=False)
    y = H + 20
    for p in around(r, 8, .5):
        p.box((C - 3, H - 4, C + 36), (C + 3, y, C + 42), Paint(rod), only=("north", "south", "east", "west"), solid=False)
        p.box((C - 4, y - 1, C + 35), (C + 4, y + 6, C + 43), fill("char", 1) + shade(0, 0, 10, 1, 1) + shade(0, 6, 10, 1, -1) + bolts(y=3, pitch=4),
              up=fill("char", 1.8) + box(1, 1, 6, 6, "ink") + box(2, 2, 4, 4, "stainless", .8), down=fill("graphite", -.5), solid=False)
    ring(r, (42, y), (42, y + 4), 16, fill("char", .6) + shade(0, 0, 99, 1, 1.2) + shade(0, 3, 99, 1, -.9))
    ring(r, (37, y), (37, y + 4), 16, inn=fill("char", -.2))
    flat(r, 42, 37, y + 4, 16, up=fill("char", 1.2) + shade(0, -1, 99, 1, .8))
    flat(r, 42, 37, y, 16, down=fill("graphite", -.5))
    return m


def models():
    return [reactor()]
