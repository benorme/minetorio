"""Captive nest: a column-guided gasholder with something alive in place of the
bell. Eight guide columns stand on a glazed tank; two rings of girders tie them;
four beams cross the crown and hold it down. The nest swells between the
columns, and through the grid, as the gas bell used to rise and sink.

Everything is authored on the south side and turned about the middle, C."""
import math
import painters
from kit import Model, anim
from kit.paint import Face, Paint, at, solid
from painters import (T, add, arrow, bolts, box, brushed, castings, chequer, door, fill, frame, h01, hazard, hseam, light, louvre, noise, pane, pocket, shade, slots, smudge, text, vseam)
from shapes import annulus, cone, jack, round_cap, skid, vcyl

NAME = "captive-biter-spawner"
painters.PAINT.add("damson")
painters.ERA[NAME] = painters.LATE
C = (80, 80)
R = 61                                              # tank and rings, middle to flat
V = R / math.cos(math.pi / 8)                       # middle to corner, where the columns stand


# ---- turning -----------------------------------------------------------------------
NEXT = {"south": "east", "east": "north", "north": "west", "west": "south", "up": "up", "down": "down"}


def _turned(paint, k):
    """The same drawing on an up face, turned with the thing it is on."""
    if not k or paint is None:
        return paint

    def fn(f):
        g = paint(Face(f.w, f.h, pal=f.pal) if k == 2 else Face(f.h, f.w, pal=f.pal)).px
        for _ in range(k):
            g = [[g[j][i] for j in range(len(g))] for i in range(len(g[0]) - 1, -1, -1)]
        f.px = [list(r) for r in g]
    return Paint(fn)


def quarter(p, k, lo, hi, paint, **kw):
    """A box authored at the south side, turned k quarters toward the east."""
    x0, z0, x1, z1 = lo[0] - C[0], lo[2] - C[1], hi[0] - C[0], hi[2] - C[1]
    for _ in range(k):
        x0, z0, x1, z1 = z0, -x1, z1, -x0
    out = {}
    for d, v in kw.items():
        if d in NEXT:
            e = d
            for _ in range(k):
                e = NEXT[e]
            out[e] = _turned(v, k) if d in ("up", "down") else v
        elif d == "only":
            e = list(v)
            for _ in range(k):
                e = [NEXT[q] for q in e]
            out[d] = tuple(e)
        else:
            out[d] = v
    return p.box((x0 + C[0], lo[1], z0 + C[1]), (x1 + C[0], hi[1], z1 + C[1]), paint, **out)


def polar(p, deg, lo, hi, paint, **kw):
    """A box authored at the south side, turned any angle toward the east."""
    return p.box(lo, hi, paint, rot=("y", deg, (C[0], 0, C[1])), **kw)


def out(deg, r):
    a = math.radians(deg)
    return C[0] + r * math.sin(a), C[1] + r * math.cos(a)


# ---- the nest ----------------------------------------------------------------------
def cells(x, y, w, h, wrap, seed):
    """Distance to the nearest cell's middle and to its wall, and which cell."""
    u, v = x / w, y / h
    j = math.floor(v)
    best = []
    for b in range(j - 1, j + 2):
        s = .5 * (b % 2)
        i = math.floor(u - s)
        for a in range(i - 1, i + 2):
            q = a % wrap
            dx, dy = (a + s + .95 * h01(q, b, seed) - u) * w, (b + .95 * h01(q, b, seed + 9) - v) * h
            best.append((math.hypot(dx, dy * 1.1), dy, q, b))
    best.sort()
    return best[0], best[1][0] - best[0][0]


def comb(n=16, w=9, h=8, seed=1, lit=.16, d=0, top=0, foot=0):
    """Pitted flesh, like a morel: pale ribs round dark pits, a little amber deep
    in some of them. Painted round the whole body, gore by gore. `top` and `foot`
    darken so many texels at either end."""
    def gore(i):
        def fn(f):
            wrap = max(3, round(n * f.w / w))
            cw = n * f.w / wrap
            for y in range(f.h):
                for x in range(f.w):
                    u = i * f.w + x
                    (r, dy, a, b), wall = cells(u + .5 + 2.5 * (noise(u, y, 5, seed + 2) - .5), y + .5 + 2.5 * (noise(u, y, 5, seed + 3) - .5), cw, h * 1.4, wrap, seed)
                    fold = abs(noise(u, y * .35, 13, seed + 6) - .5) * 2       # long slack creases, top to bottom
                    k = d + 1.2 * (noise(u, y, 15, seed) - .5) - (1.5 * (1 - fold / .16) if fold < .16 else 0)
                    if top and y < top:
                        k -= 1.8 * (1 - y / top)
                    if foot and f.h - y <= foot:
                        k -= 1.8 * (1 - (f.h - y) / foot)
                    if wall < 1.5:                              # a rib, lit where it faces up
                        t = T("gill", k + (.2 if dy > 0 else -.9))
                    elif r < 1.8 and h01(a, b, seed + 3) < lit:
                        t = ("ichor", 4 if r < 1.1 else 2, 1)
                    else:                                       # the pit: black under its upper lip, wet at its lower
                        t = T("hide", k + max(-1.9, min(1.1, -.55 - .34 * dy)) + (.5 if wall < 2.6 and dy < 0 else 0))
                    f.set(x, y, t)
        return Paint(fn)
    return gore


def roots(n=16, seed=4, d=0, clutch=0):
    """The skirt behind the glass: strands running down, lit from between, and the
    eggs it sits on."""
    def gore(i):
        def fn(f):
            for y in range(f.h):
                for x in range(f.w):
                    u = i * f.w + x
                    q = u + 5 * (noise(u, y, 11, seed) - .5) + 2.5 * math.sin(y * .22 + h01(u // 7, 1, seed) * 6)
                    s = q % 7
                    if s < 3:
                        t = T("gill", d + (.4, -.1, -1)[int(s)] - .6 * y / f.h)
                    elif s < 5.2:
                        t = T("hide", d - 1)
                    else:
                        t = ("ichor", 2, 1) if y > f.h * .45 and h01(int(q // 7), y // 5, seed) > .45 else T("hide", d - 2.4)
                    f.set(x, y, t)
        return Paint(fn)
    return gore


def eggs(f):
    """A clutch behind the port: three dull amber eggs in murk."""
    f.rect(0, 0, f.w, f.h, T("hide", -2.6))
    for cx, cy, rx, ry, k in ((3.2, 4, 2.4, 3, 0), (8.6, 3.6, 2.2, 2.8, -1), (6, 8.4, 2.8, 3.2, 1)):
        for y in range(f.h):
            for x in range(f.w):
                q = math.hypot((x + .5 - cx) / rx, (y + .5 - cy) / ry)
                if q < 1:
                    f.set(x, y, ("ichor", 1 + k if q > .7 else 2 + k if q > .4 or x > cx else 3 + k, 1))


def lung(m, i, r, y, s, tall, swell):
    """A bulge pressed out between two columns: slack, widest below its middle.
    It fills and falls back; neighbours take turns."""
    a = math.tau * i / 8
    p = m.part("lung%d" % i, anim=anim("slide", (0, 0, 0), (round(math.sin(a), 4), 0, round(math.cos(a), 4)), "work", scale=swell, rate=.35, wave="tri"))
    c, seed, h = out(i * 45, r), 40 + 7 * i, s * tall
    near = [j for j in range(12) if math.cos(math.tau * j / 12 - a) > -.1]
    cone(p, c, s * .7, s, y - h, y - h * .5, comb(12, 10, 8, seed + 1, .1, -.9, foot=7), n=12, only=near)
    cone(p, c, s, s * .93, y - h * .5, y + h * .25, comb(12, 10, 8, seed, .16, 0), n=12, only=near)
    cone(p, c, s * .93, s * .55, y + h * .25, y + h, comb(12, 10, 8, seed + 2, .14, .5), n=12, only=near)


def vent(p, c, r, y0, y1, open_=False):
    """A chimney of flesh with a pale lip, amber far down its throat."""
    skin = Paint(lambda f: [f.set(x, y, T("gill", .8 - .6 * (x % 2)) if y < 2 else T("hide", .7 - 1.5 * y / f.h + (.8 if x % 3 == 0 else -.4))) for y in range(f.h) for x in range(f.w)] and None)
    inner = Paint(lambda f: [f.set(x, y, T("gill", -1) if y < 1 else T("hide", -1.8) if y < 3 else ("ichor", 0 if y < 5 else 1, 1)) for y in range(f.h) for x in range(f.w)] and None)
    mid = y0 + (y1 - y0) * .6
    cone(p, c, r * 1.4, r * .85, y0, mid, skin, n=8)
    cone(p, c, r * .85, r, mid, y1, skin, n=8, inside=inner if open_ else None)
    x, z = round(c[0]), round(c[1])
    k, y = (round(r * .9), round(mid)) if open_ else (round(r), y1 - 1)

    def throat(f):
        for v in range(f.h):
            for u in range(f.w):
                q = math.hypot(u + .5 - f.w / 2, v + .5 - f.h / 2) / k
                f.set(u, v, T("gill", .8) if q > .72 and not open_ else T("oil", -.5) if q > .4 or not open_ else ("ichor", 2, 1))
    p.box((x - k, y, z - k), (x + k, y + 1, z + k), None, up=round_cap(Paint(throat), k, 8), solid=False).raw = True


def creature(m):
    b = m.part("nest")
    # skirt pressed near the glass, trunk, shoulders: still, and pinned under the beams
    cone(b, C, 57, 51, 12, 34, roots(16, 4), n=16)
    cone(b, C, 51, 54, 34, 55, comb(16, 12, 10, 21, .3, -.3, top=9), n=16)
    cone(b, C, 46, 46, 62, 86, comb(16, 10, 9, 23, .1, -1.2), n=16)
    cone(b, C, 46, 25, 86, 108, comb(16, 10, 9, 25, .14, -.2), n=16)
    for r, y0, y1 in ((52, 13, 52), (44, 58, 86), (34, 86, 98), (26, 98, 104)):          # solid inside, so it shades the frame
        k = round(r * .7)
        b.box((C[0] - k, y0, C[1] - k), (C[0] + k, y1, C[1] + k), None)
    # eight lungs, no two alike, one to each gap between columns
    for i, (r, y, s, t) in enumerate(((38, 84, 26, .95), (42, 88, 20, 1.0), (36, 80, 27, .75), (40, 86, 23, 1.0), (37, 85, 26, .8), (41, 82, 22, .85), (39, 87, 24, .95), (41, 81, 22, .8))):
        lung(m, i, r, y, s, t, 3 if i % 2 else -3)
    # the crown, forced up through the middle of the grid and held by the neck
    c = m.part("crown", anim=anim("slide", (0, 0, 0), (0, 1, 0), "work", scale=4, rate=.35, wave="tri"))
    cone(c, C, 21, 21, 100, 121, comb(12, 9, 8, 31, .1, -.9), n=12)
    cone(c, C, 21, 32, 121, 130, comb(12, 9, 8, 32, .1, -.7), n=12)
    cone(c, C, 32, 28, 130, 141, comb(12, 9, 8, 33, .24, .3), n=12)
    cone(c, C, 28, 9, 141, 151, comb(12, 9, 8, 35, .24, .7), n=12)
    vent(c, (77, 78), 8, 145, 170, True)
    vent(c, (97, 88), 5, 134, 153)
    vent(c, (66, 95), 5, 134, 149)
    vent(c, (89, 60), 5, 134, 157)


# ---- the frame ---------------------------------------------------------------------
def girder(d=0, label=False):
    """A box girder of the ring: damson, bolted at mid-span, with its flanges."""
    def fn(f):
        fill("damson", d + .3)(f)
        for x in range(f.w):
            add(f, x, 0, .9), add(f, x, 1, -.9), add(f, x, f.h - 1, .5), add(f, x, f.h - 2, -.9)
        c = f.w // 2
        if label:
            text("LIVE", c - 7, 3, "stencil", .6)(f)
            hazard(c - 19, 3, 9, 5, 3)(f), hazard(c + 11, 3, 9, 5, 3)(f)
            return
        f.rect(c - 5, 0, 10, f.h, T("damson", d + .7))
        f.rect(c, 0, 1, f.h, T("damson", d - 1.6))
        for y in range(2, f.h - 1, 3):
            for x in (c - 4, c - 2, c + 2, c + 4):
                f.set(x, y, T("stainless", .8))
    return Paint(fn)


def ring(b, y0, y1, r1, r0, label=False):
    cone(b, C, r1, r1, y0, y1, girder(0, label), n=8)
    cone(b, C, r0, r0, y0, y1, None, n=8, inside=fill("damson", -.9))
    top = fill("damson", .1) + slots((0,) * 15 + (-.8,)) + slots((0,) * 15 + (-.8,), "v")
    annulus(b, C, r1, r0, y1 - 1, up=top, down=None, n=8)
    b.boxes[-1].plain = True
    annulus(b, C, r1, r0, y0, down=fill("damson", -.6), n=8)


def machine(m):
    b = m.part("body")
    w = lambda d=.2: fill("white", d + .5)                       # noqa: E731
    # tank floor: an octagonal pan on its own feet, soil in it
    vcyl(b, C, R + 2, 2, 12, w(0) + hseam(3) + box(0, -3, 500, 3, "graphite", 1), n=8)
    def soil(f):
        for y in range(f.h):
            for x in range(f.w):
                u, v = abs(x + .5 - f.w / 2), abs(y + .5 - f.h / 2)
                q = max(u, v, (u + v) * .7071)
                f.set(x, y, T("stainless", .3) if q > 58 else T("dirt", -1.4 + 2 * (noise(x, y, 5, 3) - .5)) if noise(x * 1.5, y * 1.5, 6, 8) < .62 else T("gill", -.8))
    b.box((16, 11, 16), (144, 12, 144), None, up=round_cap(Paint(soil), 63.4, 8), solid=False).facet = "lrtb"
    # the glass, framed in stainless
    cone(b, C, R - 1, R - 1, 12, 54, pane(18, 14), n=8, raw=True)
    # one pane has been broken from inside, and plated over
    polar(b, 225, (81, 13, 140), (99, 50, 143), fill("steel", .1) + bolts(x=1, pitch=5) + bolts(x=-2, pitch=5) + hazard(3, 3, 12, 3, 3) + smudge(9, 20, 8, 10, -1), only=("south", "up", "east", "west"))
    # girders: one closes the tank, one ties the columns' heads
    ring(b, 54, 64, R, 50, True)
    ring(b, 102, 112, R, 50)
    # eight guide columns, each on a jack
    col = w(.3) + vseam(4) + bolts(x=1, pitch=8) + bolts(x=-2, pitch=8) + box(0, 25, 10, 2, "damson", .3) + box(0, 64, 10, 2, "damson", .3)
    fl = w(-.3) + box(2, 0, 4, 200, "graphite", .8) + shade(2, 0, 1, 200, -.8)
    for i in range(8):
        a = 22.5 + 45 * i
        z = round(C[1] + V) - 5
        polar(b, a, (74, 0, z - 2), (86, 3, z + 11), fill("graphite", 1.2), up=fill("graphite", 1.6) + bolts(y=1, pitch=8, start=1) + bolts(y=-2, pitch=8, start=1))
        polar(b, a, (75, 3, z), (85, 118, z + 8), fl, south=col, north=col, up=fill("damson", .8) + frame("damson", 1.3, 1))
    # four beams across the crown, bolted down on the ring
    for k in range(2):
        for s in (-1, 1):
            x = 80 + s * 25
            quarter(b, k, (x - 3, 112, 20), (x + 3, 119, 140), fill("damson", .1) + bolts(y=3, pitch=6), up=fill("damson", .25) + bolts(x=1, pitch=9) + bolts(x=-2, pitch=9), down=fill("damson", -1))
    # the neck clamp: a split stainless collar bolted down on the beams
    band = brushed(.6) + hseam(4) + bolts(y=2, pitch=3, start=1)
    cone(b, C, 25, 25, 118, 125, band, n=12, inside=fill("rubber", 0))
    annulus(b, C, 25, 21, 124, up=fill("stainless", .9) + slots((0,) * 6 + (-.9,)), n=12)
    for k in range(4):
        quarter(b, k, (75, 112, 102), (85, 127, 109), fill("damson", .3) + bolts(x=1, pitch=4) + bolts(x=-2, pitch=4), up=fill("damson", .7) + box(4, 2, 2, 3, "stainless", 1))
        hatch(b, k)
        lamps(b, 67.5 + 90 * k)
    for k in (1, 3):
        airlock(b, k)
    for k in (0, 2):
        feeder(b, k)
    # a ladder up one column, for whoever has to look
    ladder = Paint(lambda f: [f.set(x, y, T("stainless", .8 if y % 5 == 2 else .2) if x in (0, f.w - 1) or y % 5 == 2 else None) for y in range(f.h) for x in range(f.w)])
    polar(b, 22.5, (76, 6, 158), (84, 121, 159), ladder, only=("north", "south"), solid=False)


def lamps(b, deg):
    polar(b, deg, (77, 118, 146), (83, 119, 152), fill("graphite", 1.5))
    polar(b, deg, (78, 119, 147), (82, 123, 151), Paint(lambda f: [f.set(x, y, ("sodium", 0 if x in (0, f.w - 1) or y == f.h - 1 else 1)) for y in range(f.h) for x in range(f.w)] and None), glow=True, only=("up", "north", "south", "east", "west"))


def hatch(b, k):
    """A pass-through box in each side: food in on the left, eggs out on the right."""
    w = fill("white", .7)

    def face(f):
        (w + hseam(4) + hazard(0, -1, f.w, 3))(f)
        f.rect(3, 8, 18, 17, T("stainless", .3)), f.rect(4, 9, 16, 15, T("ink", 0))
        for x in range(4, 20):                                  # a curtain of rubber strips
            for y in range(9, 23 - (x // 3 % 2)):
                f.set(x, y, T("rubber", 1.8 if x % 3 == 0 else .9))
        at(24, 9, 14, 14, round_cap(fill("stainless", .4), 7, 8))(f)
        at(25, 10, 12, 12, round_cap(Paint(eggs), 6, 8))(f)
        arrow(9, 14, False)(f)
    quarter(b, k, (59, 0, 143), (101, 4, 158), fill("graphite", 1.2))
    quarter(b, k, (60, 4, 140), (100, 36, 157), w + louvre(4, 8, 8, 12), south=Paint(face), up=w + frame("damson", .5, 2))
    quarter(b, k, (64, 9, 157), (80, 11, 160), fill("stainless", -.4), up=fill("stainless", .6) + slots((0, -.9), "v"))
    quarter(b, k, (74, 36, 146), (86, 40, 154), fill("graphite", 1.4), south=fill("graphite", 1.4) + light(2, 1, 8, 2, "amber", 0), only=("south", "east", "west", "up"))


def airlock(b, k):
    """The keeper's way in: a changing cell on its own skid, two filters on its roof."""
    w = fill("white", .7)
    quarter(b, k, (125, 0, 125), (159, 6, 159), fill("graphite", 1.2) + pocket(4, -14, y=1, h=3, w=10, c="damson"), up=fill("graphite", 1.5))
    s = w + hseam(3) + vseam(7) + door(11, 6, 15, 32) + box(15, 11, 7, 8, "glass", 1) + light(14, 2, 9, 2, "go", 0)
    t = w + hseam(3) + text("BL-4", 5, 7, "ink") + louvre(5, 18, 14, 12) + vseam(24)
    quarter(b, k, (127, 6, 127), (157, 46, 157), w + hseam(3), south=s, east=t)
    quarter(b, k, (126, 46, 126), (158, 50, 158), fill("damson", .3) + castings("stainless", -.4, 4), up=fill("damson", .2) + frame("damson", .8, 1))
    for x, z in ((135, 149), (149, 135)):
        x, z = [(z, 160 - x), (160 - z, x)][k == 3]
        vcyl(b, (x, z), 7, 50, 60, w + shade(0, 7, 60, 2, -1.3), w + frame("white", -1.2, 1) + box(6, 2, 2, 10, "stainless", -1.4) + box(2, 6, 10, 2, "stainless", -1.4), n=8, rim=False)
    polar(b, 45 + 90 * k, (73, 12, 139), (87, 40, 147), fill("stainless", -.2) + slots((0, 0, -.9), "v"), only=("east", "west", "up"))
    # the hunger light: green, amber, red on a stalk
    tri = Paint(lambda f: [f.set(x, y, ("red", 0, 1) if y < 4 else ("amber", 0, 1) if 5 <= y < 8 else ("go", 0, 1) if 9 <= y < 12 else T("graphite", 1)) for y in range(f.h) for x in range(f.w)] and None)
    quarter(b, k, (152, 50, 152), (155, 70, 155), tri, only=("north", "south", "east", "west", "up"), up=solid("red", 0)).raw = True


def feeder(b, k):
    """Nutrient pump, low, so that the glass behind it stays in view."""
    quarter(b, k, (127, 0, 127), (157, 5, 157), fill("graphite", 1.2) + pocket(4, -14, y=1, h=2, w=8, c="damson"), up=fill("graphite", 1.5) + chequer())
    quarter(b, k, (131, 5, 141), (143, 21, 153), fill("white", .6) + hseam(4) + louvre(2, 7, 8, 6), up=fill("damson", .5) + frame("damson", 1, 1))
    c = [(149, 0, 147), (0, 0, 0), (11, 0, 13)][k]
    vcyl(b, (c[0], c[2]), 5, 5, 26, brushed(.6) + hseam(5) + box(0, 9, 60, 3, "damson", .4), fill("stainless", .8) + frame("stainless", -.4, 1), n=8, rim=False)
    quarter(b, k, (135, 9, 133), (139, 13, 141), fill("stainless", .3))
    quarter(b, k, (146, 14, 132), (149, 17, 142), fill("stainless", .3))
    quarter(b, k, (126, 14, 132), (146, 17, 135), fill("stainless", .3))


def models():
    m = Model(NAME, (5, 5), "none", res=32, contact=0, pose={"work": .3})
    machine(m)
    creature(m)
    return [m]
