"""What lies in the ground to be mined: seven ores and the ruins' scrap, and the four wells.

An ore is a drawing on the ground, 8 by 8 tiles that repeat, once for each of six steps from nearly gone to rich, and
lumps that stand on it near by. The model shows one tile of it, for tools and icons."""
import math
from kit import Model
from kit.paint import Paint
from growth import Pic, card, h01, jit, tone
from painters import noise
from mineral import SIDE, Sheet, cobble, knob, places, rank_of, ridge, rock_face, slab, tiled, topped

STEPS = 6                                           # from 0, nearly gone, to 5, rich
COVER = (.09, .2, .36, .56, .78, 1.01)              # the share of its pieces that lie there
DUST = (.12, .25, .42, .6, .76, .9)
LOOKS = 4                                           # arrangements of lumps
_DRAWN = {}


def grit(a, b, seed, k=0.0, share=.4, coarse=11, spread=2.4, fleck=None):
    """Dust of two materials in drifts. `fleck` is (chance, texel)."""
    def fn(x, y):
        q = tiled(x, y, 16, seed) * .45 + tiled(x, y, 4, seed + 1) * .3 + h01(x, y, seed + 2) * .25
        m = b if tiled(x, y, 8, seed + 3) * .7 + h01(x // 2, y // 2, seed + 4) * .3 < share else a
        t = tone(m, k + spread * (tiled(x, y, 4, seed + 5) - .5) + jit(x, y, seed + 6, 1.6))
        if fleck and h01(x, y, seed + 7) < fleck[0]:
            t = fleck[1]
        return t, .02 + .96 * (q - .15) / .7
    return fn


# ---- the drawings, from above ----------------------------------------------------------------
def iron():
    """Banded ironstone: flat angular plates, steel grey, their layers and edges rusted red."""
    s = Sheet(COVER, DUST)
    s.dust(grit("ochre", "ironstone", 11, -.6, .3))
    for n, (x, y, own, i) in enumerate(places(SIDE, 11.5, 12)):
        r, a = 4.2 + 4.4 * h01(i, 1, 13) ** 1.5, h01(i, 2, 13) * math.tau
        c, w = math.cos(a), math.sin(a)

        def look(u, v, h, i=i, r=r, c=c, w=w):
            band = (u * c + v * w + 40) % 4.2 < 1.3
            red = band and h01(i, int(u * c + v * w + 40) // 4, 15) < .55
            return ("ochre", .2 + jit(u, v, i, 1)) if red else ("ironstone", .7 - 1.0 * band + jit(u, v, i, 1.2))
        s.piece(x, y, r + 1, slab(r, i, 5 + i % 2, 1.25, 1.6, 2.4), look, rank_of(x, y, own, 14), jit(i, 3, 13, 1.2), shadow=tone("ochre", -3.2))
    return s


def copper():
    """Native copper and its green rust: round nodules, grown together like grapes."""
    s = Sheet(COVER, DUST)
    s.dust(grit("nugget", "verdigris", 21, -2.2, .4))
    for n, (x, y, own, i) in enumerate(places(SIDE, 13.5, 22)):
        rank, green = rank_of(x, y, own, 24), h01(i, 4, 23) < .34
        for k in range(4 + i % 4):                  # a bunch
            a, d = h01(i, k, 25) * math.tau, (5.2 * h01(i, k, 26)) if k else 0
            r = 2.3 + 2.6 * h01(i, k, 27)

            def look(u, v, h, i=i, r=r, k=k, green=green):
                rust = noise(u + i * 3 % 50, v + i * 7 % 50, 3.2, 28) < (.66 if green else .3) + .16 * (h < r * .5)
                return ("verdigris", .1 + jit(u, v, i, 1.3)) if rust else ("nugget", .3 + jit(u, v, i, 1.3))
            s.piece(x + d * math.cos(a), y + d * math.sin(a), r, knob(r, r * .9), look, rank, jit(i, k, 29, 1), 1.25, tone("nugget", -4) if not k else None)
    return s


def coal():
    """Black, and it breaks into little cubes whose faces shine."""
    s = Sheet(COVER, tuple(min(1, d + .1) for d in DUST))
    s.dust(grit("coalface", "coalface", 31, -.6, .5, spread=3))
    for n, (x, y, own, i) in enumerate(places(SIDE, 8.6, 32)):
        r = 2.6 + 3.2 * h01(i, 1, 33) ** 1.4

        def look(u, v, h, i=i):
            return "coalface", (2.9 if h01(i, 5, 33) < .14 else .9) + jit(u, v, i, .9)
        s.piece(x, y, r + 1, slab(r, i, 4, 1.1, 1.3, 2.6, dip=.4, turn=h01(i // 5, 2, 33) * 1.2 + h01(i, 2, 34) * .5), look, rank_of(x, y, own, 34), jit(i, 3, 33, 1.6), 1.7, tone("coalface", -3.6))
    return s


def stone():
    """Pale weathered field stones, the biggest pieces of any."""
    s = Sheet(COVER, tuple(d * .62 for d in DUST))
    s.dust(grit("limestone", "limestone", 41, -1.4, .5))
    for size, gap, seed in ((3.4, 11, 45), (7.6, 21, 42)):
        for n, (x, y, own, i) in enumerate(places(SIDE, gap, seed)):
            r = size * (.8 + .6 * h01(i, 1, 43))

            def look(u, v, h, i=i, r=r):
                crack = r > 6 and abs(math.sin(i) * u + math.cos(i) * v + 2 * math.sin(u * .5 + i)) < .7
                return "limestone", .7 - 2.4 * crack + jit(u, v, i, 1.0) + jit(u // 3, v // 3, i, 1.0)
            s.piece(x, y, r * 1.2, cobble(r, i), look, rank_of(x, y, own, 44), jit(i, 3, 43, 1.4), .95, tone("limestone", -3.8))
    return s


def light(u, v, i, lift=0):
    """A texel of the uranium's own light."""
    return "glow", max(0, min(3, round(1.3 + lift + jit(u, v, i, 1.9)))), 1


def uranium():
    """Black pitchblende with a dark green light in its seams."""
    s = Sheet(COVER, DUST)
    s.dust(grit("pitchblende", "pitchblende", 51, -.8, .5, fleck=(.022, ("glow", 1, 1))))
    for n, (x, y, own, i) in enumerate(places(SIDE, 13, 52)):
        r = 4.4 + 4.0 * h01(i, 1, 53)

        def look(u, v, h, i=i, r=r):
            a = math.sin(i * 1.7) * u + math.cos(i * 1.7) * v + 1.5 * math.sin(u * .7 + v * .4 + i)
            b = math.cos(i * 1.7) * u - math.sin(i * 1.7) * v
            seam = h01(i, 4, 53) < .72 and (abs(a) < .8 or (r > 6 and abs(b - 2) < .6 and a > 0))
            return light(u, v, i) if seam else ("pitchblende", .5 + jit(u, v, i, 1.1))
        s.piece(x, y, r * 1.2, slab(r, i, 6, 1.1, 2.6, 3.4), look, rank_of(x, y, own, 54), jit(i, 3, 53, 1.2), 1.1, tone("pitchblende", -3.8))
    return s


def tungsten():
    """Wolframite: black blades with a blue sheen, grown through white quartz."""
    s = Sheet(COVER, DUST)
    s.dust(grit("quartz", "wolfram", 61, -2.6, .3, spread=1.6))
    for n, (x, y, own, i) in enumerate(places(SIDE, 17, 62)):
        rank, a = rank_of(x, y, own, 64), h01(i, 2, 63) * math.pi
        if h01(i, 6, 63) < .8:
            s.piece(x, y, 9, cobble(5 + 2.6 * h01(i, 1, 63), i, 3), lambda u, v, h, i=i: ("quartz", .9 + jit(u, v, i, 1.2)), rank, jit(i, 3, 63), .8, tone("wolfram", -3.5))
        for k in range(3 + i % 3):                  # a sheaf that fans out
            t, r = a + (k - 1.5) * .34 + jit(i, k, 65, .2), 7 + 6 * h01(i, k, 66)
            d = r * .55
            s.piece(x + d * math.cos(t), y + d * math.sin(t), r, ridge(r, 1.7, t), lambda u, v, h, i=i, k=k: ("wolfram", .3 + jit(u, v, i + k, .9)), rank, jit(i, k, 67, 1.4), 2.0)
    return s


def calcite():
    """White rhombs with clean edges, one face always bright."""
    s = Sheet(COVER, DUST)
    s.dust(grit("calcite", "calcite", 71, -1.6, .5))
    for n, (x, y, own, i) in enumerate(places(SIDE, 13, 72)):
        a, r, q = h01(i, 2, 73) * math.tau, 3.6 + 4.6 * h01(i, 1, 73) ** 1.3, 1.31       # 75 degrees, as calcite cleaves
        n1, n2 = (math.cos(a), math.sin(a)), (math.cos(a + q), math.sin(a + q))

        def form(u, v, r=r, n1=n1, n2=n2):
            e, g = u * n1[0] + v * n1[1], u * n2[0] + v * n2[1]
            return None if abs(e) > r or abs(g) > r * .72 else 2 + min(0, .9 * (r * .35 - e)) + min(0, .6 * (r * .2 - g))
        s.piece(x, y, r * 1.7, form, lambda u, v, h, i=i: ("calcite", .5 + jit(u, v, i, .7)), rank_of(x, y, own, 74), jit(i, 3, 73, 1.2), 1.6, tone("calcite", -4))
    return s


def scrap():
    """What is left of a city's machines: sheet, bar, pipe ends, gears and wire, all rusting into one another."""
    s = Sheet(COVER, DUST)
    s.dust(grit("ochre", "ironstone", 81, -1.8, .45, fleck=(.02, tone("nugget", 2))))
    metal = (("steel", 0), ("rust", 1), ("galv", 1), ("rust", 0), ("iron", 1), ("copper", 0), ("steel", -1), ("teal", 0))

    def seven(m, k):
        return m, max(0, min(6, round(3 + k)))
    for n, (x, y, own, i) in enumerate(places(SIDE, 12.5, 82)):
        rank, kind, a = rank_of(x, y, own, 84), i % 6, h01(i, 2, 83) * math.pi
        m, k0 = metal[int(h01(i, 5, 83) * 8)]
        c, w = math.cos(a), math.sin(a)
        r = 5 + 4 * h01(i, 1, 83)

        def look(u, v, h, i=i, m=m, k0=k0, c=c, w=w, kind=kind):
            along = u * c + v * w
            rusty = tiled(u + i * 7, v + i * 5, 4, 86) > .62
            t = "rust" if rusty and m != "copper" else m
            return t, k0 + jit(u, v, i, .9) - (kind == 0 and round(along) % 4 == 0) * .9
        if kind in (0, 5):                          # sheet, some of it corrugated
            f = slab(r, i, 4, 1.3, .8, 1.2, dip=.25)
        elif kind in (1, 4):                        # bar, pipe
            f = ridge(r + 3, 1.6 + kind * .12, a, 2)
        elif kind == 2:                             # a gear
            def f(u, v, r=r * .8):
                d, t = math.hypot(u, v), math.atan2(v, u)
                return None if d > r + (1.2 if math.cos(t * 8) > 0 else -.6) or d < r * .32 else 1.5
        else:                                       # a coil of wire
            def f(u, v, r=r * .8):
                d = math.hypot(u, v * 1.3)
                return None if d > r or d < r * .45 or (round(d) % 2 and d < r - 1) else 1.4
        j, pal = len(s.layers), seven
        s.piece(x, y, r + 5, f, look, rank, 0, 1.0, ("ochre", 0))
        rk, cells, sh, under = s.layers[j]
        s.layers[j] = rk, [(p, q, seven(t[0], t[1] - 4)) for p, q, t in cells], sh, under
    return s


DRAW = {"iron-ore": iron, "copper-ore": copper, "coal": coal, "stone": stone, "uranium-ore": uranium, "tungsten-ore": tungsten, "calcite": calcite, "scrap": scrap}


def drawn(key):
    if key not in _DRAWN:
        _DRAWN[key] = DRAW[key]().face()
    return _DRAWN[key]


# ---- the lumps ---------------------------------------------------------------------------------
def lump(p, x, z, w, h, d, m, seed, yaw, tip=0, about=0, sink=1, k=0.0, only=("north", "south", "east", "west", "up"), y=0, **kw):
    """A block of ore, turned by `yaw` and tipped by `tip` degrees toward `about`, its foot in the ground."""
    lo, hi = (round(x - w / 2), y - sink, round(z - d / 2)), (round(x - w / 2) + w, y - sink + h, round(z - d / 2) + d)
    c = ((lo[0] + hi[0]) / 2, y, (lo[2] + hi[2]) / 2)
    if tip:                                         # one turn that does both
        a, b = math.radians(yaw) / 2, math.radians(tip) / 2
        ux, uz = math.cos(math.radians(about)), math.sin(math.radians(about))
        q = (math.cos(b) * math.cos(a), math.sin(b) * (ux * math.cos(a) + uz * math.sin(a)), math.cos(b) * math.sin(a), math.sin(b) * (uz * math.cos(a) - ux * math.sin(a)))
        ang, n = 2 * math.acos(min(1, q[0])), math.sqrt(max(1e-9, 1 - q[0] ** 2))
        rot = (tuple(v / n for v in q[1:]), math.degrees(ang), c)
    else:
        rot = ("y", yaw, c) if yaw else None
    b = p.box(lo, hi, rock_face(m, seed, k, **kw), up=topped(m, seed + 1, k + .8, **kw), only=only, solid=False, rot=rot)
    b.raw = True
    return b


def plates(p, x, z, s, big=1.0):
    kw = dict(bands=3, band="ochre", cracks=0)
    lump(p, x, z, round(14 * big), round(5 * big), round(11 * big), "ironstone", s, 20 + s * 37 % 90, 12, s * 50, 1, **kw)
    if big >= 1:
        lump(p, x + 1, z - 1, 10, 4, 9, "ironstone", s + 3, 55 + s * 37 % 90, 26, s * 50 + 70, -3, .3, **kw)


def heap(w, h, seed, balls):
    """Round nodules piled up, from the side: the upper ones behind. `balls` is how many."""
    pic, spots = Pic(w, h), []
    for i in range(balls):
        q = h01(i, seed, 1) * 1.7 - .85
        r = 2.5 + 1.6 * h01(i, seed, 2)
        top = (h - 2 * r) * (1 - q * q)
        spots.append((w / 2 + q * (w / 2 - r), h - r + 1 - top * h01(i, seed, 3) ** .6, r, i))
    for cx, cy, r, i in sorted(spots, key=lambda t: t[1]):
        green = h01(i, seed, 4) < .3
        for y in range(math.floor(cy - r), math.ceil(cy + r) + 1):
            for q in range(math.floor(cx - r), math.ceil(cx + r) + 1):
                u, v = (q + .5 - cx) / r, (y + .5 - cy) / r
                if u * u + v * v < 1:
                    k = 2.0 * (-.4 * u - .8 * v) + 3.4 * math.sqrt(1 - u * u - v * v) - 2.0
                    rust = green and noise(q + i * 5, y, 3, seed + 6) < .75
                    pic.set(q, y, "verdigris" if rust else "nugget", k + jit(q, y, seed, .5))
    return pic


def grapes(p, x, z, s, big=1.0):
    w, h = round(19 * big), round(11 * big)
    for k in range(2):
        card(p, heap(w, h, s + k * 9, round(13 * big)), s * 41 % 180 + 90 * k, None, 0, (x, z))


def cubes(p, x, z, s, big=1.0):
    for i in range(3 if big >= 1 else 1):
        a = round((8 - i * 1.5) * big)
        lump(p, x + (0, 7, 2)[i], z + (0, 2, 7)[i], a, a + 1 - i, a - 1, "coalface", s + i, 12 + s * 31 % 60 + 9 * i, 8 * (i > 0), s * 40, 1, .6 + (i == 1), cracks=.5, rim=3.4)


def boulder(p, x, z, s, big=1.0):
    a, h = round(15 * big), round(8 * big)
    lump(p, x, z, a, h, a - 3, "limestone", s, s * 41 % 90, 11, s * 70, 1, .3)
    if big >= 1:
        lump(p, x + 2, z - 1, a - 6, h, a - 7, "limestone", s + 4, 30 + s * 41 % 90, 17, s * 70 + 90, -2, .6)


def pitch(p, x, z, s, big=1.0):
    kw = dict(glow=(.05, "glow"), cracks=.2)
    lump(p, x, z, round(12 * big), round(7 * big), round(9 * big), "pitchblende", s, s * 29 % 90, 12, s * 60, 1, .3, **kw)
    if big >= 1:                                    # a shard on end
        lump(p, x + 2, z - 2, 6, 13, 6, "pitchblende", s + 4, 40 + s * 29 % 90, 19, s * 60 + 200, 2, .5, **kw)


def blade(f):
    """One flat side of a long crystal: ground along its length, a bright edge."""
    for y in range(f.h):
        for x in range(f.w):
            f.set(x, y, tone("wolfram", (2.6 if x == 0 else .3 if x < f.w - 1 else -1.2) + (1.2 if y == 0 else 0) + jit(x, y // 3, f.h, 1.1)))


def blades(p, x, z, s, big=1.0):
    for i in range(3 if big >= 1 else 2):
        h, a = round((15 - 3 * i) * big), s * 47 + 130 * i
        b = lump(p, x + (0, 3, -3)[i], z + (0, 2, 3)[i], 4, h, 2, "wolfram", s + i, s * 29 % 90 + 50 * i, 22 + 12 * i, a, 2, only=("north", "south", "east", "west"))
        b.paint.update(dict.fromkeys(("north", "south", "east", "west"), Paint(blade)))


def rhombs(p, x, z, s, big=1.0):
    for i in range(2 if big >= 1 else 1):
        a = round((8 - 2 * i) * big)
        lump(p, x + 5 * i, z + 3 * i, a, round((12 - 3 * i) * big), a - 1, "calcite", s + i, s * 37 % 90 + 40 * i, 34 - 12 * i, s * 80 + 160 * i, 2, .4, cracks=.25, grain=4, rim=1.8)


def junk(w, h, seed):
    """A heap of it from the side: bars and sheet on end, half a gear, a coil, rust over all."""
    pic = Pic(w, h)

    def put(x, y, m, k, i):
        x, y = math.floor(x), math.floor(y)
        if 0 <= x < w and 0 <= y < h:
            pic.px[y][x] = "rust" if m != "copper" and tiled(x + i * 9, y + i * 4, 4, seed) > .6 else m, max(0, min(6, round(3 + k + jit(x, y, seed, 1.2))))
    for i in range(7):                              # bars, sheet edges, pipe
        a, n, t = math.radians(-65 + 130 * h01(i, seed, 1)), h * (.55 + .6 * h01(i, seed, 2)), (1, 3, 1, 4, 2)[i % 5]
        x0, m = w * (.25 + .5 * h01(i, seed, 3)), ("steel", "galv", "iron", "teal", "copper", "steel", "galv")[(i + seed) % 7]
        for e in range(round(n * 2)):
            for v in range(-t, t + 1):
                put(x0 + e / 2 * math.sin(a) + v * math.cos(a) * .5, h - e / 2 * math.cos(a) + v * math.sin(a) * .5, m, (1.4 if v == -t else -1.2 if v == t else 0) - (t > 2 and e % 8 == 0), i)
    cx, cy = w * (.3 + .4 * h01(seed, 5, 5)), h - 3
    for y in range(h):
        for x in range(w):
            d, t = math.hypot(x - cx, y - cy), math.atan2(y - cy, x - cx)
            if 1.8 < d < (5.8 if math.cos(t * 9) > 0 else 4.6):
                put(x, y, "iron", 1.6 - .2 * (y - cy), 20)
            elif y > h - 2 - 2.4 * (1 - abs(x - w / 2) / (w / 2)) and not pic.px[y][x]:
                put(x, y, "rust", -1, 21)
    return Raw(pic)


def wreckage(p, x, z, s, big=1.0):
    w, h = round(20 * big), round(14 * big)
    for k in range(2):
        card(p, junk(w, h, s + 5 * k), s * 41 % 180 + 90 * k, None, 0, (x, z))


class Raw:
    """A picture whose texels are already final."""

    def __init__(self, pic):
        self.w, self.h, self.pic = pic.w, pic.h, pic

    def paint(self, mirrored=False):
        def fn(f):
            for y in range(self.h):
                row = self.pic.px[y][::-1] if mirrored else self.pic.px[y]
                for x, t in enumerate(row):
                    f.set(x, y, t and t[:2])
        return Paint(fn)


LUMP = {"iron-ore": plates, "copper-ore": grapes, "coal": cubes, "stone": boulder, "uranium-ore": pitch, "tungsten-ore": blades, "calcite": rhombs, "scrap": wreckage}
# where lumps stand in the four arrangements: x, z, whether it is a big one, and from which step it is there
STAND = (((10, 21, 1, 3), (24, 8, 0, 1)), ((20, 14, 1, 2),), ((18, 13, 0, 2),), ())


def ore(key):
    m = Model(key, (1, 1), "ore", overhang=True, res=32, contact=0)
    f = drawn(key)
    for s in range(STEPS):
        a, b = s % 3 * SIDE + 3 * 32, s // 3 * SIDE + 5 * 32
        box = m.part("bed%d" % s, shapes=[s + 8 * v for v in range(LOOKS)]).box((0, 0, 0), (32, 1, 32), None, up=Paint(lambda g, a=a, b=b: setattr(g, "px", f.crop(a, b, 32, 32).px)), only=("up",), solid=False)
        box.raw = True
    for v, stand in enumerate(STAND):
        for i, (x, z, big, first) in enumerate(stand):
            p = m.part("lump%d%d" % (v, i), shapes=[s + 8 * v for s in range(first, STEPS)])
            p.lod = "near"
            LUMP[key](p, x, z, 3 + 5 * v + 2 * i + sum(map(ord, key)) % 7, 1.0 if big else .62)
    return m


MODELS = {k: (lambda k=k: ore(k)) for k in DRAW}
SHEETS = {k: (lambda k=k: {"sheet": drawn(k)}) for k in DRAW}
