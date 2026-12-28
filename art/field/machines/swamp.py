"""What grows on Gleba instead of trees: a coal-age swamp, with fungi among it as tall as a man and taller.

Each kind is a real one: a mangrove on its stilts, shelves of artist's bracket on a broken alder, black trumpets, a Sigillaria of
the coal forests, sacred lotus, pitcher plants, a tree fern, puffballs, morels and giant horsetail. Solid ones are a few flat
facets, leafy ones crossed sheets; most are both."""
import math
from body import facet, grain, limb, lit, minus, plus, speck
from growth import Pic, bark, card, h01, jit, lean, limb as twig, noise, post, tone, turned
from kit import Model
from machines.trees import bough, clothed, dome, how, ring as boughs, below, tree

LOOKS = ((0, (0,)), (1, (1, 2)), (3, (3,)))         # in health, sallow, dead: spores do nothing to them, but dirty air of another kind would
LASTS = ("fernpost", "mangbark", "greywood", "sigilbark", "charwood")         # what does not wither


# ---- a kind and its looks ------------------------------------------------------------------------
def dress(skin, s, sick="sallow"):
    """A skin as it is at stage s: blotched when sickly, grey when dead."""
    if not s:
        return skin

    def fn(p, *a):
        t = skin(p, *a)
        if not t:
            return t
        if s == 3:
            return "greywood", max(0, t[1] - (t[0] not in LASTS))
        return (sick, t[1]) if t[0] not in LASTS and grain(p, 8, 90) > .44 else t
    return fn


def wilt(pic, s, drop=.45, sick="sallow"):
    """A picture as it is at stage s: whatever is not wood turns, and falls in patches."""
    for y in range(pic.h):
        for x in range(pic.w):
            c = pic.px[y][x]
            if not s or not c or c[0] in LASTS:
                continue
            q = noise(x, y, 7, 77) * .75 + h01(x, y, 78) * .25
            if s == 3:
                pic.px[y][x] = None if q < drop else ("greywood", c[1] - .4)
            elif q > .46:
                pic.px[y][x] = sick, c[1]
    return pic


def plant(name, footprint, *draw):
    """One kind: each of `draw` adds to it, called with a part and the stage. There is no far version, as the game uses none."""
    m = Model(name, footprint, "stage", overhang=True, res=32, contact=0)
    for s, shapes in LOOKS:
        p = m.part("look%d" % s, shapes=list(shapes))
        for fn in draw:
            fn(p, s)
    return m


def flesh(m, k=0.0, rough=1.6, size=7, fine=1.0, foot=None, seed=1):
    """Whatever has no pattern of its own; `foot` (material, height) is what the mud leaves on it."""
    def skin(p, n, e=9):
        t = k + lit(n) + rough * (grain(p, size, seed) - .5) + fine * (speck(p, seed) - .5)
        if foot and p[1] < foot[1] * (.4 + 1.2 * grain(p, 5, seed + 3)):
            return tone(foot[0], t - 1.2)
        return tone(m, t)
    return skin


def about(p, c):
    """(angle, distance) of a place round an upright axis."""
    return math.atan2(p[0] - c[0], c[1] - p[2]), math.hypot(p[0] - c[0], p[2] - c[1])


def gores(b, levels, n, skin, inside=(), turn=0.0, last=None):
    """A shell of n sides through `levels` [((x, y, z), radius)], one flat gore a side for each stretch. Stretches in `inside` show
    their back too, painted by the same skin with the normal turned about."""
    for k, ((a, r), (c, q)) in enumerate(zip(levels, levels[1:])):
        for i in range(n):
            t, u = (math.tau * (i + j + turn) / n for j in (0, 1))
            pts = [(o[0] + w * math.sin(v), o[1], o[2] - w * math.cos(v)) for o, w, v in ((a, r, t), (c, q, t), (c, q, u), (a, r, u))]
            j = .6 / math.dist(pts[0], pts[1])      # a little past each other, or a hair of sky shows between two stretches
            pts = [plus(a, minus(a, b), j) for a, b in ((pts[0], pts[1]), (pts[1], pts[0]), (pts[2], pts[3]), (pts[3], pts[2]))]
            mid = (t + u) / 2
            out = (math.sin(mid), 0, -math.cos(mid))
            v, w = minus(pts[1], pts[0]), minus(pts[3], pts[0])
            m = (v[1] * w[2] - v[2] * w[1], v[2] * w[0] - v[0] * w[2], v[0] * w[1] - v[1] * w[0])
            l = math.sqrt(sum(x * x for x in m))
            m = tuple(x / l * (1 if m[0] * out[0] + m[2] * out[2] > 0 else -1) for x in m)
            facet(b, pts, skin, m, both=k in inside)


def lid(b, level, n, skin, turn=0.0):
    """What closes a shell on top."""
    (x, y, z), r = level
    facet(b, [(x + r * math.sin(a), y, z - r * math.cos(a)) for a in (math.tau * (i + turn) / n for i in range(n))], skin, (0, 1, 0))


# ---- woody ones --------------------------------------------------------------------------------
def arch(pic, m, x0, y0, x1, y1, w0, w1, seed):
    """A stilt root: out from the bole, then down to the mud."""
    n = round(3 * math.hypot(x1 - x0, y1 - y0))
    for i in range(n + 1):
        t = i / n
        x, y, w = x0 + (x1 - x0) * (1 - (1 - t) ** 2), y0 + (y1 - y0) * t ** 2.1, w0 + (w1 - w0) * t
        for d in range(-3, 4):
            if abs(d) <= w / 2:
                k = (.9 if d < -w * .1 else -.8 if d > w * .2 else .1) + jit(i // 6, d, seed, .9) - (1.6 if t > .86 else 0)
                pic.set(x + d * min(1, .35 + t), y + d * (1 - t) * .8, m, k)


def mangrove():
    """Red mangrove: a dense dark crown, and under it no trunk but a cage of roots that a man can look through."""
    L, B, W, H, c = "mangleaf", "mangbark", 116, 108, (32, 32)

    def roots(pic, m, k, n=7):
        for i in range(n):
            side, far = 1 if (i + k) % 2 else -1, 9 + 5.4 * i + jit(i, k, 1, 5)
            arch(pic, m, W / 2 + side * 2, H - 26 - 2.8 * i + jit(i, k, 2, 4), W / 2 + side * far, H - 1, 3.4 - .16 * i, 2, 5 + i + 9 * k)
        return pic

    def wood(k, m):
        pic, m = Pic(W, H), m or B
        for a, ln, w, y in ((-58, 50, 4, 60), (-24, 52, 4.6, 56), (16, 54, 4.6, 57), (52, 48, 4, 61)):
            twig(pic, m, W / 2 + a / 16, y, a + jit(k, a, 3, 12), ln, w, 11 + k * 31 + a, rise=.5, forks=3, angle=36, curl=1.2)
        pic.cut(lambda x, y: y < 62)
        roots(pic, m, k)
        twig(pic, m, W / 2, H - 20, 0, 34, 8, 5, forks=0, thin=.9)
        return pic

    def near(p, s):
        for i in range(2):
            card(p, roots(Pic(W, H), B, 3 + i, 6), 65 + 90 * i, None, 0, c)
        boughs(p, lambda i: bough(60, 38, L, "oak", 60 + i, -.5, r=5.5, twig=B, **how(s)), 5 - s, 36, 42, 12, 60, 3, c=c)
        if s < 2:
            boughs(p, lambda i: bough(54, 36, L, "oak", 70 + i, .6, r=5.5, twig=B, **how(s)), 4, 31, 68, 50, 20, 4, c=c)
            below(p, bough(66, 66, L, "oak", 90, -2.6, r=6, lobes=.1, **how(s)), 46, 20, c)
    return tree("cuttlepop", W, H, wood, lambda k, s, pic: clothed(pic, L, "oak", 50 + k, dome(W / 2, W - 8, 2, 62, 5 + k, .6, .16), .2, r=5.5, **how(s)), near,
                lambda s: (bough(88, 88, L, "oak", 91, .4, r=6, lobes=.12, depth=.6, **how(s)), 72), footprint=(2, 2))


def alder():
    """Artist's bracket: shelves of a woody fungus, one over the other, on an alder that broke off long ago."""
    c = (32, 32)
    shelves = ((15, 13, 21), (72, 24, 17), (-42, 28, 18), (22, 38, 17), (-88, 43, 13), (98, 47, 13), (-22, 53, 15), (52, 61, 12), (178, 34, 14))

    def stump(p, n, e):
        a, r = about(p, c)
        y = p[1]
        if y > 74 - 11 * h01(math.floor(a * 7), 3, 5) - 9 * noise(math.sin(a) * 9 + 20, math.cos(a) * 9 + 20, 7, 6):
            return None
        t = lit(n) + 1.9 * (grain((p[0] * 2.4, y / 3, p[2] * 2.4), 6, 3) - .5) + 1.0 * (speck(p, 3) - .5) - .2
        if (a * 12 + 3 * noise(y, a * 6, 12, 4)) % 3.6 < .9:
            t -= 1.7
        if grain(p, 9, 8) > .57 and y > 30:          # the bark has come away
            return tone("greywood", t + .5)
        return tone("mangbark", t - (1.4 if y < 5 + 6 * grain(p, 6, 2) else 0))

    def shelf(p, az, y, r, s):
        d = turned(az)
        t = (-d[2], 0, d[0])
        root = 12.5 - y / 30
        slope = .62
        arc = [(root + r * math.cos(q) - 1, r * 1.12 * math.sin(q)) for q in (math.radians(v) for v in (-98, -66, -34, 0, 34, 66, 98))]

        def zones(q, n, e):
            v = tuple(q[k] - (c[0], 0, c[1])[k] for k in range(3))
            u = math.hypot(v[0] * d[0] + v[2] * d[2] - root + 1, (v[0] * t[0] + v[2] * t[2]) / 1.12) / r
            u += .1 * (grain(q, 5, 9) - .5)
            if u > .9:
                return tone("pore", .9 + 1.2 * (speck(q, 4) - .5))
            k = 1.5 * math.cos(u * 21) - 1.2 * (1 - u) + 1.1 * (grain(q, 5, 6) - .5) + .8 * (speck(q, 6) - .5)
            return tone("bracket" if u > .4 or grain(q, 6, 12) > .5 else "greywood", k + .3)

        def pores(q, n, e):
            v = tuple(q[k] - (c[0], 0, c[1])[k] for k in range(3))
            u = math.hypot(v[0] * d[0] + v[2] * d[2] - root + 1, (v[0] * t[0] + v[2] * t[2]) / 1.12) / r
            return tone("pore", -1.7 + 1.5 * u + .9 * (speck(q, 4) - .5) + .8 * (grain(q, 5, 7) - .5))
        for skin, drop in ((zones, lambda o: slope * (o - root)), (pores, lambda o: slope * (r - 1) + 2.5 * (1 - (o - root + 1) / r))):
            pts = [(c[0] + d[0] * o + t[0] * w, y - drop(o), c[1] + d[2] * o + t[2] * w) for o, w in arc]
            facet(p, pts, dress(skin, s), None if skin is None else _facing(pts, skin is zones))

    def near(p, s):
        limb(p, (32, 0, 32), (31, 76, 33), 14, 10, dress(stump, s), n=6)
        facet(p, [(31 + 11 * math.sin(a), 60, 33 - 11 * math.cos(a)) for a in (math.tau * i / 6 for i in range(6))], dress(flesh("charwood", 1), s), (0, 1, 0))
        for q in shelves:
            shelf(p, *q, s)
    return plant("slipstack", (2, 2), near)


def _facing(pts, up):
    """The normal of a polygon, on the side that looks up or down."""
    v, w = minus(pts[2], pts[0]), minus(pts[4], pts[0])
    n = (v[1] * w[2] - v[2] * w[1], v[2] * w[0] - v[0] * w[2], v[0] * w[1] - v[1] * w[0])
    l = math.sqrt(sum(x * x for x in n)) * (1 if (n[1] > 0) == up else -1)
    return tuple(x / l for x in n)


def sigillaria():
    """A clubmoss of the coal forests: one straight pole, ribbed and sealed with leaf scars, that forks once into two mops of blades."""
    c, fork = (32, 32), (32, 104, 32)
    ends = ((16, 126, 25), (47, 121, 40))

    def pole(p, n, e):
        a, r = about(p, c)
        u, y = a / math.tau * 18, p[1]
        i, f = math.floor(u), u % 1
        t = lit(n) + 1.2 * (grain(p, 11, 3) - .5) + .8 * (speck(p, 5) - .5) + .3
        if y < 9 + 8 * grain(p, 7, 2):
            return tone("sigilbark", t - 1.8)
        if f < .24:
            return tone("sigilbark", t - 2.2)
        v = (y + 3.5 * (i % 2)) % 7
        if .4 < f < .86 and v < 2.2:                # one seal to a leaf that fell
            t += -1.9 if v < 1.2 else 1.3
        return tone("lichenbark" if grain(p, 13, 21) > .6 else "sigilbark", t)

    def mop(w, h, seed, s):
        pic = Pic(w, h)
        x0, y0 = w / 2, h * .62
        for i in range(92):
            a = math.radians(-128 + 256 * h01(i, seed, 1))
            l, old = h * (.40 + .24 * h01(i, seed, 2)), abs(a) > 1.75
            x, y, vx, vy = x0 + 3 * math.sin(a), y0, math.sin(a) * .62, -math.cos(a)
            for d in range(round(l)):
                q = d / l
                x, y, vy = x + vx, y + vy, vy + .021
                k = 1.5 - 2.4 * q * (i % 3 == 0) - .9 * (abs(a) > 1.2) + jit(i, d // 3, seed, 1.1) - (1.4 if q < .2 else 0)
                pic.set(x, y, "straw" if old else "sigilleaf", k)
                if q < .75:
                    pic.set(x + 1, y, "straw" if old else "sigilleaf", k - 1.1)
        return wilt(pic, s, .5)

    def near(p, s):
        limb(p, (32, 0, 32), fork, 10.5, 7, dress(pole, s), n=6)
        for i, e in enumerate(ends):
            limb(p, plus(fork, minus(e, fork), -.12), e, 5.6, 4.2, dress(flesh("sigilbark", -.2, 2.2, 3), s), n=4)
            for j in range(3 if s < 3 else 2):
                card(p, mop(84, 70, 40 + 5 * i + j, s), 20 + 60 * j + 30 * i, None, e[1] - 27, (e[0], e[2]))
    return plant("hairyclubnub", (2, 2), near)


def treefern():
    """A tree fern: a post of its own black roots, and a parasol of long fronds that curl at the ends."""
    W, H, c = 120, 104, (32, 16)

    def frond(pic, path, wide, seed, k=0.0, dead=False):
        """Leaflets on both sides of a midrib that runs along `path`."""
        n = len(path) - 1
        for i in range(0, n, 2):
            (x, y), (a, b) = path[i], path[min(n, i + 2)]
            l = math.hypot(a - x, b - y) or 1
            u, v, q = (a - x) / l, (b - y) / l, i / n
            reach = wide * min(1, 5 * q + .15) * (1 - q ** 2.6) + 1
            for side in (-1, 1):
                for d in range(round(reach * (.85 + .3 * h01(i, side + 2, seed)))):
                    g = d / reach
                    X, Y = x + side * -v * d + u * d * .45, y + side * u * d + v * d * .45 + .5 * g * g * wide * .5
                    kk = k + (.9 if side * u < 0 else -.7) + .9 * (1 - g) - .4 + jit(i, d, seed, 1.0)
                    pic.set(X, Y, "straw" if dead else "fernleaf", kk)
                    if d > 1 and g < .8:
                        pic.set(X + u, Y + v, "straw" if dead else "fernleaf", kk - .9)
        for i, (x, y) in enumerate(path):
            pic.set(x, y, "straw" if dead else "rib", .2 - 1.2 * (i > n * .7))
        return pic

    def curve(x, y, side, out, up, sag):
        return [(x + side * out * t, y - up * math.sin(t * 1.9) + sag * t ** 3) for t in (i / 64 for i in range(65))]

    def both(p, s):
        for k in range(2):
            pic = Pic(W, H)
            x, y = W / 2, H - 62
            for i in range(3):                      # the old ones hang against the post
                side = (-1, 1)[(i + k) % 2]
                frond(pic, curve(x + side * 3, y + 2, side, 13 + 5 * i, 2, 40 + 5 * jit(i, k, 3)), 5, 30 + i + 5 * k, -.6, True)
            for side in (-1, 1):
                for out, up, sag, d in ((54, 26, 40, -.5), (46, 36, 24, .1), (28, 44, 8, .6)):
                    frond(pic, curve(x + side, y, side, out + jit(k, out, 4, 8), up + jit(k, up, 5, 6), sag), 9.5, out + 7 * k + side, d)
            card(p, wilt(pic, s), 20 + 90 * k, None, 0, c)

    def post_(p, n, e):
        t = lit(n) + 2.6 * (grain((p[0] * 2.2, p[1] / 2.6, p[2] * 2.2), 4, 3) - .5) + 1.5 * (speck(p, 3) - .5)
        if h01(math.floor(p[0] + p[2]), math.floor(p[1] / 5), 6) > .86:
            t += 1.4
        return tone("fernpost", t + .2)

    def near(p, s):
        limb(p, (32, 0, 16), (32, 64, 16), 8.5, 5.5, dress(post_, s), n=5)
        for i in range(6 if s < 3 else 0):
            az = 50 + 60 * i + jit(i, 1, 1, 22)
            d, pic = turned(az), Pic(24, 54)
            frond(pic, [(12 + 1.6 * math.sin(j / 15), 53 - j) for j in range(53)], 10.5, 60 + i, .5)
            lean(p, wilt(pic, s), (32 + d[0] * 3, 62, 16 + d[2] * 3), az + 180, -(50 + jit(i, 2, 2, 20)), True)
    return plant("stingfrond", (2, 1), both, near)


# ---- of the bog ----------------------------------------------------------------------------------
def lotus():
    """Sacred lotus: round leaves held high out of the water on bare stalks, a faded flower and a pod like a watering can's rose."""
    c = (16, 16)
    pads = ((0, 25, 46, 17, 24), (0, -7, 60, 15, 34), (90, 11, 35, 17, 20), (90, -17, 50, 15, 30), (0, -29, 27, 13, 26), (90, 31, 21, 12, 22))
    tops = ((0, 11, 66, 0), (90, -31, 40, 1))

    def both(p, s):
        for k in range(2):
            pic = Pic(80, 80)
            for a, x, y, *r in (*pads, *tops):
                if a != 90 * k:
                    continue
                x0, bend = 40 + x * .25, jit(x, y, 3, 8)
                for d in range(y):
                    t = d / y
                    X = x0 + (40 + x - x0) * t ** 1.4 + bend * math.sin(t * math.pi) * .5
                    pic.set(X, 79 - d, "lotusback", .7 - (1.8 if d < 5 else 0) + jit(x, d // 2, 5, 1.0))
                    pic.set(X + 1, 79 - d, "lotusback", -1.0 + jit(x, d, 6, .8))
                if len(r) == 1 and not r[0]:         # the flower, half over
                    for i, q in enumerate((-78, 78, -48, 48, -20, 22, 2)):
                        for d in range(12):
                            w = 2.4 * math.sin(min(1, d / 11 + .12) * math.pi * .92)
                            for e in range(-3, 4):
                                if abs(e) <= w:
                                    u = math.radians(q)
                                    pic.set(40 + x + math.sin(u) * d + math.cos(u) * e, 79 - y - math.cos(u) * d + math.sin(u) * e, "lotuspink", .5 - .14 * d * (i < 2) + (.9 if e < 0 else -.7) - .9 * (d < 3) + jit(d, e + i, 7, .8))
                elif len(r) == 1:                   # the pod
                    for d in range(8):
                        for e in range(-6, 7):
                            if abs(e) <= 1.6 + .6 * d:
                                pic.set(40 + x + e, 79 - y - d, "russet", (-2.4 if d == 7 and e % 3 == 0 else .3 - .22 * e * .7) - 1.2 * (d < 2) - .6 + jit(e, d, 8, .8))
            card(p, wilt(pic, s, .3), 20 + 90 * k, None, 0, c)

    def near(p, s):
        for i, (a, x, y, r, tip) in enumerate(pads):
            n = turned(20 + a)
            d = (n[2], 0, -n[0])                    # the way the sheet runs that carries its stalk
            o = (c[0] + d[0] * x, y, c[1] + d[2] * x)
            q, w = math.radians(tip), math.tau * h01(i, 3, 3)
            up = math.sin(q) * math.sin(w), math.cos(q), math.sin(q) * math.cos(w)
            pts = []
            for j in range(10):
                v = math.tau * j / 10
                e = (math.sin(v), 0, math.cos(v))
                pts.append((o[0] + r * e[0], o[1] - r * (e[0] * up[0] + e[2] * up[2]) / up[1], o[2] + r * e[2]))

            def leaf(top, o=o, r=r, i=i):
                def skin(p, _, e):
                    u, v = p[0] - o[0], p[2] - o[2]
                    g, b = math.hypot(u, v) / r, math.atan2(u, v)
                    if g > .93 + .16 * (noise(math.sin(b) * 9 + 20, math.cos(b) * 9 + 20, 5, i) - .5) - .3 * (abs((b - i + math.pi) % math.tau - math.pi) < .13):
                        return None
                    ray = abs((b * 17 / math.tau + .5) % 1 - .5) * g * r * math.tau / 17
                    t = 1.2 * (grain(p, 7, 5 + i) - .5) + .8 * (speck(p, 4) - .5) + (1.2 if ray < .5 else 0) + (1.7 if g < .13 else 0)
                    if g > .82 and grain(p, 6, 8 + i) > .5:      # brown at the rim, as every one is by summer's end
                        return tone("straw", t)
                    return tone("lotusleaf", t - .7 + .5 * g) if top else tone("lotusback", t - 1.1 + (.9 if ray < .8 else 0))
                return dress(skin, s)
            if s < 3 or i % 2:
                facet(p, pts, leaf(True), up)
                facet(p, pts, leaf(False), tuple(-v for v in up))
    return plant("teflilly", (1, 1), both, near)


def pitchers():
    """Trumpet pitchers: tall green tubes netted with red, each with a ruffled lid over its dark mouth."""
    def pitcher(p, foot, top, r, az, s, seed):
        d = turned(az)
        side = (d[2], 0, -d[0])

        def tube(q, n, e):
            h = q[1] / top[1]
            o = plus(foot, minus(top, foot), h)
            a, g = math.atan2(q[0] - o[0], o[2] - q[2]), h * h
            t = lit(n) + 1.0 * (grain(q, 9, seed) - .5) + .7 * (speck(q, seed) - .5) + 1.7 * h - .9
            if h > .965:                            # the rolled lip
                return tone("pitchred", 1.6)
            vein = abs((a * 8 / math.tau + .22 * math.sin(q[1] / 4.6)) % 1 - .5) * (3 + r * h) < .55
            if h < .14 + .2 * grain(q, 5, seed) or vein and h01(math.floor(q[1] / 3), round(a * 3), seed) < .25 + g:
                return tone("pitchred", t - (.9 if h < .3 else .2))
            return tone("pitcher", t)
        gores(p, [(foot, r * .32), (top, r)], 5, dress(tube, s), (), .1 * seed)
        facet(p, [(top[0] + r * .92 * math.sin(v), top[1] - 2, top[2] - r * .92 * math.cos(v)) for v in (math.tau * k / 6 for k in range(6))], dress(lambda q, n, e: tone("pitchred", -3.6 + (1.4 if e < 1.2 else 0)), s), (0, 1, 0))
        back = plus(plus(top, d, -r * .75), (0, -1, 0), 1)
        way = (d[0] * .8, .6, d[2] * .8)            # the lid leans out over the mouth
        pts = [plus(plus(back, way, r * u), side, r * v) for u, v in ((0, -.35), (.5, -.95), (1.3, -1.3), (2.1, -1.1), (2.6, 0), (2.1, 1.1), (1.3, 1.3), (.5, .95), (0, .35))]

        def flap(q, n, e):
            v = minus(q, back)
            u, w = v[0] * way[0] + v[1] * way[1] + v[2] * way[2], v[0] * side[0] + v[2] * side[2]
            if e < 1.1 and h01(math.floor(u / 2.4), math.floor(w / 2.4), seed) < .3:
                return None
            t = (.5 if n[1] > 0 else -.5) + 1.0 * (grain(q, 6, seed) - .5) + .7 * (speck(q, 3) - .5)
            if abs(w) < .6 or abs((abs(w) - .45 * u) % 4.6 - 2.3) < .5 or e < 1.3:
                return tone("pitchred", t + .3)
            return tone("pitcher", t + .5)
        facet(p, pts, dress(flap, s), both=True)

    def both(p, s):
        for k in range(2):                          # young ones at their feet, still shut
            pic = Pic(60, 40)
            for i in range(6):
                x, l, a = 8 + 8.8 * i + jit(i, k, 1, 5), 13 + 23 * h01(i, k, 2), jit(i, k, 3, .4)
                for d in range(round(l)):
                    w = 1.0 + 2.6 * (d / l) ** 2 * (d < l - 2)
                    for e in range(-4, 5):
                        if abs(e) <= w:
                            pic.set(x + a * d + e, 39 - d, "pitchred" if d < l * .3 else "pitcher", .9 - 1.2 * (d < l * .3) - .5 * e - 1.4 * (1 - d / l) + jit(e, d + i, 6, .8))
            card(p, wilt(pic, s, .3), 35 + 90 * k, None, 0, (32, 32))

    def near(p, s):
        pitcher(p, (30, 0, 33), (25, 58, 29), 9.5, 215, s, 3)
        pitcher(p, (36, 0, 29), (45, 44, 23), 8, 70, s, 13)
        pitcher(p, (33, 0, 37), (40, 31, 46), 6.5, 140, s, 23)
    return plant("lickmaw", (2, 2), both, near)


def horsetail():
    """Giant horsetail: jointed green canes in shallow water, a black collar at every joint, some with a cone on top. It grows as
    dense as reeds, so it has two crossed sheets and no more."""
    def cane(pic, x, h, a, seed, whorls):
        gap = 7 + round(2 * h01(seed, 1, 1))
        for d in range(h):
            X, y, joint = x + a * d + a * .012 * d * d, pic.h - 1 - d, d % gap
            for e in range(3):
                k = (1.1, .1, -1.2)[e] + jit(seed, d // 2, 3, .7) - (1.6 if d < 4 else 0)
                pic.set(X + e, y, *(("morelpit", k - .6) if joint < 2 else ("horsetail", k + (.5 if joint == 2 else 0))))
            if whorls and joint == 1 and d > h * .3:
                for side in (-1, 1):
                    for b in range(1, 4):
                        l = (12 - 7 * d / h) * (.7 + .5 * h01(b, d, seed))
                        for q in range(round(l)):
                            pic.set(X + 1 + side * (1.5 + q), y - q * (.25 + .28 * b) + q * q * .02, "horsetail", .7 - 1.3 * (side > 0) - .5 * (b == 1) + jit(q, b, seed, .9))
        if seed % 2:
            for d in range(8):
                for e in range(-1, 4):
                    if abs(e - 1) <= 1.9 * math.sin((d + 1.6) / 9.5 * math.pi) + .3:
                        pic.set(x + a * h + a * .012 * h * h + e, pic.h - 1 - h - d, "spore", 1.3 - .7 * e + 1.1 * ((d + e) % 2) - .8)

    def both(p, s):
        for k in range(2):
            pic = Pic(44, 66)
            for i in range(5):
                cane(pic, 7 + 6.6 * i + jit(i, k, 1, 4), round(30 + 26 * h01(i, k, 7)), jit(i, k, 2, .14), 10 * k + i, h01(i, k, 9) > .45)
            card(p, wilt(pic, s, .3), 20 + 90 * k, None, 0, (16, 16))
    return plant("water-cane", (1, 1), both)


# ---- fungi -------------------------------------------------------------------------------------
def trumpets():
    """Horns of plenty: black trumpets, thin as leather, ash-grey outside, open to the foot."""
    def horn(p, base, bend, levels, n, s, seed, turn):
        top = levels[-1][0]

        def at(y):
            q = y / top
            return base[0] + bend[0] * q * q, y, base[1] + bend[1] * q * q

        def skin(q, m, e):
            o = at(q[1])
            a, r = math.atan2(q[0] - o[0], o[2] - q[2]), math.hypot(q[0] - o[0], q[2] - o[2]) + .01
            inner = (q[0] - o[0]) * m[0] + (q[2] - o[2]) * m[2] < 0
            lip = q[1] - top + 7 * noise(math.sin(a) * 8 + 20, math.cos(a) * 8 + 20, 5, seed)
            if lip > 2:
                return None
            fold = math.sin(a * 11 + 3 * grain(q, 9, seed)) * min(1, r / 9)
            t = .9 * fold + 1.3 * (grain(q, 7, seed) - .5) + .9 * (speck(q, seed) - .5)
            if lip > .7:
                t += 1.3
            if inner:
                return tone("trumpet", t - .5 + 2.6 * (r / levels[-1][1] - .7))
            return tone("trumpash", t - .2 - (1.8 if q[1] < 6 else 0) - .6 * (r / levels[-1][1]))
        gores(p, [(at(y), r) for y, r in levels], n, dress(skin, s), (len(levels) - 2,), turn)

    def near(p, s):
        horn(p, (24, 17), (-5, -2), [(0, 6), (44, 9.5), (72, 25)], 6, s, 3, .2)
        horn(p, (45, 15), (6, 3), [(0, 4), (40, 14.5)], 5, s, 13, .6)
    return plant("funneltrunk", (2, 1), near)


def puffballs():
    """Pestle puffballs: pale leather bags on thick necks. The ripe one has burst on top, and brown dust lies round the hole."""
    def bag(q, c, r, seed, burst):
        def skin(p, n, e):
            v = tuple((p[k] - c[k]) / r[k] for k in range(3))
            t = lit(n) * .8 + 1.5 * (grain(p, 9, seed) - .5) + .8 * (speck(p, seed) - .5) + .2
            if burst:                               # torn open on the shoulder
                g = math.dist(v, (.5, .62, -.5)) + .75 * (grain(p, 4, seed + 2) - .5) + .25 * (speck(p, 4) - .5)
                if g < .4:
                    return tone("spore", -2.8 + 3 * g)
                if g < .49:
                    return tone("puffskin", 2.6)
                if g < 1.15 and speck(p, seed + 5) > .35 + .6 * g:
                    return tone("spore", t)
            c2 = tuple(math.floor(x / 2.3) for x in p)
            if h01(c2[0] + 57 * c2[2], c2[1], seed + 3) > (.72 if v[1] > .3 else .9) and v[1] > -.6:        # warts, that rub off below
                return tone("spore" if v[1] > .2 else "puffskin", t + (.9 if v[1] > .2 else -1.3))
            return tone("puffskin", t - .9 * max(0, -v[1]))
        return skin

    def near(p, s):
        for levels, n, c, r, seed, burst in (
                ((((32, 0, 31), 10.5), ((30, 27, 30), 12), ((28, 43, 28), 23), ((28, 59, 28), 21.5), ((28, 71, 28), 10)), 5, (28, 52, 28), (22, 19, 22), 3, True),
                ((((50, 0, 46), 10), ((50, 18, 46), 13), ((50, 29, 46), 6.5)), 5, (50, 15, 46), (12, 15, 12), 13, False)):
            skin = dress(bag(p, c, r, seed, burst), s, "spore")
            gores(p, levels, n, skin, (), .1 * seed)
            lid(p, levels[-1], n, skin, .1 * seed)
    return plant("boompuff", (2, 2), near)


def morels():
    """Yellow morels: a hollow cap all pits and ribs like an old comb, on a pale stalk."""
    def cap(c, r, seed):
        def skin(p, n, e):
            a, v = about(p, (c[0], c[2]))
            y = (p[1] - c[1] + r[1]) / (2 * r[1])
            wide = max(.3, 1 - abs(y - .3) * .9)
            u, w = a / math.tau * 13, p[1] / 8.4
            best, second, deep = 9, 9, 0
            for j in range(math.floor(w) - 1, math.floor(w) + 3):
                for i in range(math.floor(u) - 1, math.floor(u) + 3):
                    k = i % 13
                    d = math.hypot((i + .5 * (j % 2) + .7 * (h01(k, j, seed) - .5) - u) * wide * 1.25, j + .7 * (h01(k, j, seed + 1) - .5) - w)
                    best, second, deep = (d, best, w - j + .5) if d < best else (best, min(second, d), deep)
            t = .8 * (speck(p, seed) - .5) + .6 * (grain(p, 9, seed) - .5)
            if second - best < .19:
                return tone("morelrib", t + .5 + lit(n) * .6 + 1.2 * (y - .4))
            return tone("morelpit", t + .4 + 1.6 * max(0, .4 - (second - best)) - 2.2 * (deep - .3))
        return skin

    def near(p, s):
        for levels, c, r, seed in (((((22, 21, 16), 9.5), ((21, 41, 15), 17), ((21, 61, 15), 14), ((21, 77, 15), 5)), (21, 50, 15), (17, 29, 17), 3),
                                   ((((47, 1, 14), 8), ((48, 14, 15), 11.5), ((49, 39, 17), 3.5)), (48, 20, 15), (11, 20, 11), 13)):
            skin = dress(cap(c, r, seed), s, "spore")
            gores(p, levels, 5, skin, (), .1 * seed)
            lid(p, levels[-1], 5, skin, .1 * seed)
        limb(p, (24, 0, 17), (22, 24, 16), 8.5, 8, dress(flesh("morelstem", -.7, 2.6, 4, 1.2, ("spore", 6), 3), s), n=5)
    return plant("sunnycomb", (2, 1), near)


MODELS = {"cuttlepop": mangrove, "slipstack": alder, "funneltrunk": trumpets, "hairyclubnub": sigillaria, "teflilly": lotus, "lickmaw": pitchers, "stingfrond": treefern,
          "boompuff": puffballs, "sunnycomb": morels, "water-cane": horsetail}
