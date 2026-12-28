"""Rocks of every surface, in the stone that lies under it. See `rock.py` for how one is made."""
import math
from kit import Model
from painters import h01
from rock import Piece, boulder, cloud, lay, prism, stone_look, turned

P = 32


def model(name, tiles, looks, build, least=24, shows=7):
    """`looks` different stones, each a shape of its own; `build(add, look)` calls add(part, pieces)."""
    m = Model(name, tiles, "variant", overhang=True, res=P, contact=0)

    def one(mm, v):
        big, small = mm.part("rock%d" % v), mm.part("near%d" % v)
        small.lod = "near"
        main, bits = build(v)
        lay(big, main, least=least, shows=shows)
        ends = [p for q in main for _, face in q.faces() for p in face if p[1] > 0]
        wide = sum(max(p[k] for p in ends) - min(p[k] for p in ends) for k in (0, 2)) / 2
        m.solid[v] = [round(wide * .82), round(max(p[1] for p in ends))]        # a square, for it is turned any way, and how high
        lay(small, bits, among=main, least=min(40, least), shows=shows)
    m.variants = looks
    m.by_shape(range(looks), one)
    return m


def stone(c, x, z, rx, ry, rz, seed, look, yaw=0, tip=0, about=0, sink=.25, **kw):
    """A boulder whose middle stands over x, z, `sink` of its height in the ground."""
    return Piece((c + x, ry * (1 - 2 * sink), c + z), turned(boulder(rx, ry, rz, seed, **kw), yaw, tip, about), look, seed)


def rubble(c, look, seed, n, r0, r1, size=5.0):
    """Small stones about the foot."""
    out = []
    for i in range(n):
        a, r = math.tau * (i + .7 * h01(seed, i, 21)) / n, r0 + (r1 - r0) * h01(seed, i, 22)
        s = size * (.6 + .7 * h01(seed, i, 23))
        out.append(stone(c, r * math.cos(a), r * math.sin(a), s * 1.2, s * .8, s, seed * 7 + i, look, 360 * h01(seed, i, 24), 14 * h01(seed, i, 25), 360 * h01(seed, i, 26), sides=4, chips=1))
    return out


GREY = stone_look("greystone", 6, cracks=.035, cover=("crust", .36), foot=("greystone", 2.6))


def field(big):
    """Stones the ice left: grey, broken along their joints, lichen on top, their own dust at the foot."""
    c = 48 if big else 32
    k = 1.5 if big else 1

    def build(v):
        s = 100 * big + 11 * v
        if v == 0:                                  # one great block and a slab that came off it
            main = [stone(c, -3 * k, -3 * k, 21 * k, 18 * k, 17 * k, s + 1, GREY, 20, 9, 140), stone(c, 15 * k, 12 * k, 12 * k, 9 * k, 9 * k, s + 2, GREY, 50, 16, 40, sides=5, chips=2)]
        elif v == 1:                                # split in two, one half slipped
            main = [stone(c, -10 * k, 0, 13 * k, 17 * k, 19 * k, s + 1, GREY, 12, 8, 190, sides=5), stone(c, 11 * k, 3 * k, 12 * k, 13 * k, 17 * k, s + 2, GREY, 12, 15, 10, sides=5, chips=2)]
        else:                                       # low and long, a smaller one leaning on it
            main = [stone(c, 1, 2 * k, 24 * k, 12 * k, 15 * k, s + 1, GREY, 28, 7, 280, sides=7), stone(c, -12 * k, -11 * k, 10 * k, 14 * k, 9 * k, s + 2, GREY, 60, 18, 60, sides=5, chips=2)]
        return main, rubble(c, GREY, s + 5, 5 if big else 4, 24 * k, 30 * k, 4.5 * (1.2 if big else 1))
    return lambda: model("huge-rock" if big else "big-rock", (3, 3) if big else (2, 2), 3, build)


SAND = stone_look("sandrock", 7, beds=5.5, bed="ironbed", cracks=.02, k=-.2, slope=(.16, .07))


def desert():
    """Sandstone: layers, the soft ones worn back, blocks standing askew on one another."""
    def build(v):
        s, c = 300 + 11 * v, 32
        main = [stone(c, -3, 2, 23, 8, 18, s + 1, SAND, 15 + 40 * v, 5, 60 * v, sides=6, chips=1, lean=.1, uneven=.14),
                Piece((c - 1 - 3 * v, 16, c - 1), turned(boulder(15, 8, 13, s + 2, 5, chips=2, lean=.12), 40 + 40 * v, 8, 60 * v + 20), SAND, s + 2)]
        if v == 1:
            main.append(stone(c, 17, -14, 8, 10, 7, s + 3, SAND, 20, 12, 30, sides=4, chips=1))
        return main, rubble(c, SAND, s + 5, 4, 23, 29, 4.5)
    return model("big-sand-rock", (2, 2), 3, build)


COLD = stone_look("lavastone", 4, cracks=.03, edge=1.7, k=.7)


def column(c, x, z, r, top, seed, look, lean=0, about=0, down=4, n=6, **kw):
    """A column of basalt, `top` high, its foot at x, z."""
    return Piece((c + x, 0, c + z), turned(prism(r, top, down, seed, n, **kw), 0, lean, about), look, seed)


def glowing_foot(high):
    """Basalt that has only just set: grey with ash on top, its joints still dull red near the ground."""
    ashen = stone_look("lavastone", 4, cracks=.03, edge=1.2, k=.1, cover=("ash", .75))

    def look(p, n, e, up, s):
        f = p[1] / high + .5 * (cloud(p, 8, s + 9) - .5)
        d, q = abs(cloud(p, 10, s + 5) - .5), h01(math.floor(p[0] * 2), math.floor(p[1] * 2 + p[2]), s)
        if f < .7 and d < .022 * (.8 - f):                         # a crack, hottest at its middle and lowest down
            return "fire", 1 if d < .007 and f < .3 and q > .35 else 0, 1
        m, i = ashen(p, n, e, up, s)[:2]
        return m, max(0, i - 2) if d < .055 and f < .7 else i      # the stone beside it is burnt dark
    return look


def volcanic(big, hot=False):
    """Basalt, which cools into columns: a broken sheaf of them, leaning, with fallen lengths at its foot."""
    c, k = (48, 1.35) if big else (32, 1)
    LAVA = glowing_foot(26 * k) if hot else COLD                    # noqa: N806

    def build(v):
        s, main = 500 + 100 * big + 11 * v + 57 * hot, []
        about, n = 70 + 130 * v + 60 * hot, 5 if big else 4
        for i in range(n):                          # one in the middle, the others round it
            a, d = math.tau * (i + .3 * h01(s, i, 31)) / (n - 1), 0 if i == 0 else 14 * k
            top = (32 if i == 0 else 13 + 17 * h01(s, i, 32)) * k
            main.append(column(c, d * math.cos(a) - 3, d * math.sin(a) - 2, 11.2 * k, top, s + i, LAVA, 9 + 5 * v, about, slope=.2, n=6 if i == 0 else 5))
        a = math.radians(about)
        for i in range(big):                        # a length that broke off
            q = a + .9 * (i - .5)
            main.append(Piece((c + 25 * k * math.cos(q), 5 * k, c + 25 * k * math.sin(q)), turned(prism(7 * k, 10 * k, 10 * k, s + 20 + i, 5, .3), 0, 84, math.degrees(q) + 70), LAVA, s + 20 + i))
        return main, [] if big else rubble(c, COLD, s + 5, 1, 24, 27, 7)
    return lambda: model(("huge" if big else "big") + "-volcanic-rock" + "-hot" * hot, (3, 3) if big else (2, 2), 3, build, least=70, shows=26)


HOT = tuple(("fire", i, 1) for i in (1, 0, 0, 0))
SPATTER = dict(grain=5, cracks=.05, edge=1.3, beds=7, slope=(.1, .22))


def chimney(name, tiles, high, look, r0, r1, ring=True, heart=None):
    """A hornito: clots of lava thrown out of a vent and welded into a tower. `heart` is what is seen down its mouth."""
    c = 16 * tiles

    def build(v):
        s, main, y = 700 + 31 * v + int(high), [], 0
        layers = max(2, round(high / 27))
        for i in range(layers):
            f = (i + .5) / max(1, layers - .3)
            r = r0 + (r1 - r0) * min(1, f) ** .7
            x, z = 2.5 * (h01(s, i, 41) - .5) * (i > 0), 2.5 * (h01(s, i, 42) - .5) * (i > 0)
            main.append(Piece((c + x, y + high / layers / 2, c + z), turned(boulder(r, high / layers / 2 + 6, r * .94, s + i, 6, .3 if i < layers - 1 else .1, 1 if i < layers - 1 else 0, .16), 50 * i, 5, 90 * i), look, s + i))
            y += high / layers
        lip = []
        if ring:                                    # the lip, clots about the mouth
            for i in range(2):
                a = math.tau * (i + .3 * h01(s, i, 43)) / 2.4
                q = 5.4 + 1.8 * h01(s, i, 44)
                lip.append(Piece((c + r1 * .62 * math.cos(a), y - 4 + 3 * h01(s, i, 45), c + r1 * .62 * math.sin(a)), turned(boulder(q, q * 1.5, q, s + 50 + i, 4, .3, 0), 70 * i, 8, 60 * i), look, s + 50 + i))
        if heart:
            main[-1].look = lambda p, n, e, up, seed: heart(p) if n[1] > .9 and math.hypot(p[0] - c, p[2] - c) < r1 * .62 else look(p, n, e, up, seed)
        return main + lip, rubble(c, look, s + 5, 1, r0 + 3, r0 + 7, 7)
    m = model(name, (tiles, tiles), 2, build, least=60, shows=22)
    m.attach["mouth"] = (c, round(high + 6), c)
    return m


def glowing(least, most):
    def heart(p):
        q = h01(math.floor(p[0] * 2), math.floor(p[2] * 2), 77)
        return "fire", min(4, least + int(q * (most - least + 1))), 1
    return heart


def dark(p):
    return "tar", h01(math.floor(p[0]), math.floor(p[2]), 5) > .8 and 1 or 0


def fired(m, bed, hot=0.0, high=80, **kw):
    """Lava stone, burnt red toward the mouth, and dull red in its cracks there while it is `hot`."""
    low, burnt = stone_look(m, bed=bed, **SPATTER, **kw), stone_look("cinder" if m != "cinder" else "redrust", bed=bed, k=-2.4, **SPATTER)
    lava = stone_look(m, bed=bed, seam=(hot, HOT), **SPATTER, **kw)

    def look(p, n, e, up, s):
        t = p[1] / high + .5 * (cloud(p, 10, s + 9) - .5)
        return (burnt if t > .86 and cloud(p, 4, s + 3) > .4 else lava if hot and t > .45 else low)(p, n, e, up, s)
    return look


CHIMNEYS = {
    "vulcanus-chimney": (3, 88, fired("cinder", "lavastone", .02, 88, k=.7), 27, 13, True, glowing(1, 4)),
    "vulcanus-chimney-faded": (3, 78, fired("cinder", "lavastone", 0, 78, k=.7), 27, 13, True, glowing(0, 1)),
    "vulcanus-chimney-cold": (3, 72, fired("ashstone", "lavastone", 0, 90, k=-.3), 27, 13, True, dark),
    "vulcanus-chimney-short": (2, 36, fired("cinder", "lavastone", 0, 40, k=.7), 20, 12, True, dark),
    "vulcanus-chimney-truncated": (2, 24, fired("ashstone", "lavastone", 0, 60, k=-.3), 21, 15, False, dark)}

WIND = stone_look("windstone", 7, beds=4.5, bed="ashstone", cracks=.015, slope=(.20, .05), k=.1)


def yardang():
    """Rock that sand-laden wind has cut: layers, a waist worn in below, a cap that overhangs."""
    def build(v):
        s, c, y = 900 + 11 * v, 32, 40 * v
        main = [stone(c, 0, 0, 20, 9, 14, s + 1, WIND, y, sink=.3, lean=.35, chips=1),
                Piece((c - 1, 14, c), turned(boulder(12, 8, 8, s + 2, 5, .05, 0, .1), y + 10), WIND, s + 2),
                Piece((c - 2, 26 + v, c - 1), turned(boulder(22, 7.5, 14, s + 3, 6, .25, 2, .2), y + 6, 6, y), WIND, s + 3)]
        return main, rubble(c, WIND, s + 5, 4, 22, 28, 4.6)
    return model("big-fulgora-rock", (2, 2), 3, build)


GLASS = stone_look("fulgur", 3, cracks=.09, edge=2.4, k=.5, foot=("windstone", 6))


def fulgurite(small):
    """What lightning leaves in sand: a crooked, forked tube of dark glass that the wind has laid bare."""
    c, k = (16, .5) if small else (32, 1)

    def build(v):
        s, main = 1000 + 100 * small + 11 * v, []

        def tube(at, to, r, i):
            d = [b - a for a, b in zip(at, to)]
            long = math.sqrt(sum(a * a for a in d))
            tip, about = math.degrees(math.acos(d[1] / long)), math.degrees(math.atan2(d[2], d[0]))
            main.append(Piece(at, turned(prism(r, long, r * .5, s + i, 5, .5, .25), 0, tip, about), GLASS, s + i))
        a, at, y, r = math.tau * h01(s, 1, 51), (c, -3, c), 0, 6.2 * k
        for i in range(2 if small else 4):          # the bolt jags one way and the other
            y += (13 + 5 * h01(s, i, 52)) * k * (1.4 if small else 1)
            q = (7 if i % 2 == 0 else -5) * k * (1.3 if i else .7)
            to = c + q * math.cos(a + .8 * i), y, c + q * math.sin(a + .8 * i)
            tube(at, to, r, i)
            if i < (1 if small else 3):             # and forks where it turns
                b = a + math.pi * (i % 2) + 1.5 * (h01(s, i, 53) - .5) + .9
                f = (13 - 2 * i) * k
                tube(to, (to[0] + f * math.cos(b), to[1] + (4 + 6 * h01(s, i, 54)) * k, to[2] + f * math.sin(b)), r * .62, 10 + i)
            at, r = to, r * .8
        return main, rubble(c, GLASS, s + 5, 3, 13 * k, 20 * k, 4.2 * k + .6)
    return lambda: model("fulgurite-small" if small else "fulgurite", (1, 1) if small else (2, 2), 3, build, 8 if small else 14)


def cushions(name, m, bed):
    """A stromatolite: mats of slime that turned to stone, layer on layer, in domes."""
    look = stone_look(m, 5, beds=2.6, bed=bed, cracks=0, edge=.6, slope=(0, 0))

    def build(v):
        s, main = 1200 + 11 * v + len(name), []
        for i, (x, z, r, h) in enumerate((((-3, -2, 9, 15), (7, 6, 6, 9)), ((-5, 3, 7.5, 11), (5, -4, 8, 14)), ((0, 0, 10, 12), (8, -9, 4.5, 7)))[v]):
            main.append(Piece((16 + x, 0, 16 + z), [*prism(r, h, 3, s + i, 7, .05, .1), *(((math.cos(math.tau * q / 6 + i), 1.0, math.sin(math.tau * q / 6 + i)), (.66 + .05 * h01(s, q, 61)) * math.hypot(r, h)) for q in range(6))], look, s + i))
        return main, ()
    return model(name, (1, 1), 3, build, 9)


FLOE = stone_look("berg", 9, cracks=.05, edge=2.2, k=.3, cover=("salt", .5), slope=(.3, .1), beds=13)


def iceberg(big):
    """Ice pushed up through the floe, clear blue where it broke, with salt dried on top."""
    def build(v):
        s, c = 1300 + 100 * big + 11 * v, 0
        cx, cz, k = (64, 48, 1.6) if big else (32, 32, 1)
        main = []
        for i, (x, z, rx, ry, rz, tip, about) in enumerate(((-6, -2, 13, 22, 11, 17, 200), (9, 4, 12, 16, 12, 21, 20), (3, -13, 9, 11, 8, 26, 290), (-14, 12, 9, 8, 8, 24, 130))[:4 if big else 3]):
            main.append(Piece((cx + x * k * (1.25 if big else 1), ry * k * .55, cz + z * k), turned(boulder(rx * k, ry * k, rz * k, s + i, 5, .16, 2, .2), 40 * i + 25 * v, tip, about + 60 * v), FLOE, s + i))
        return main, [Piece((q.at[0] + cx - 48 if big else q.at[0], q.at[1], q.at[2]), q.planes, FLOE, q.seed) for q in rubble(cz, FLOE, s + 5, 5, 24 * k, 28 * k, 5)]
    return lambda: model("lithium-iceberg-huge" if big else "lithium-iceberg-big", (4, 3) if big else (2, 2), 2, build)


MODELS = {"big-rock": field(0), "huge-rock": field(1), "big-sand-rock": desert,
          "big-volcanic-rock": volcanic(0), "huge-volcanic-rock": volcanic(1), "big-volcanic-rock-hot": volcanic(0, True), "huge-volcanic-rock-hot": volcanic(1, True), **{k: (lambda k=k: chimney(k, *CHIMNEYS[k])) for k in CHIMNEYS},
          "big-fulgora-rock": yardang, "fulgurite": fulgurite(0), "fulgurite-small": fulgurite(1),
          "iron-stromatolite": lambda: cushions("iron-stromatolite", "ironbed", "redrust"), "copper-stromatolite": lambda: cushions("copper-stromatolite", "bluerust", "verdigris"),
          "lithium-iceberg-big": iceberg(0), "lithium-iceberg-huge": iceberg(1)}
