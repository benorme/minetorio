"""The four wells: where something comes up out of the ground by itself. Three tiles square, one flat drawing with a
ragged edge, and a few low things that stand on it near by. Whatever machine taps a well covers it."""
import math
from kit import Model
from kit.paint import Paint
from growth import Pic, h01, jit, tone
from mineral import tiled
from painters import noise
from machines.ores import lump

W = 112                                             # the drawing reaches 8 px past its three tiles
SHADOW = -3.6


def ragged(x, y, r, seed, uneven=.34, fine=.1):
    """How far out a place is, 1 at the uneven edge of a round thing r across its half."""
    u, v = x + .5 - W / 2, y + .5 - W / 2
    a, d = math.atan2(v, u), math.hypot(u, v)
    lobe = noise(math.cos(a) * 11 + 30, math.sin(a) * 11 + 30, 6, seed) - .5
    return d / (r * (1 + uneven * 2 * lobe)) + fine * 2 * (noise(x, y, 5, seed + 1) - .5)


def relief(height, look):
    """Paints a level drawing from `height(x, y)`, or None where nothing lies, lit from the north-west."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                h = height(x, y)
                if h is None:
                    continue
                n, w = height(x, y - 1), height(x - 1, y)
                g = (h - n if n is not None else .8) + (h - w if w is not None else .8)
                m, k, *glow = look(x, y, h)
                f.set(x, y, (m, k, *glow) if glow else tone(m, k + max(-3, min(2.6, g * 1.6))))
    return Paint(fn)


def crackle(x, y, size, seed):
    """Cells of dried crust: (distance to the nearest seam, which cell)."""
    i, j, near = math.floor(x / size), math.floor(y / size), []
    for q in range(j - 1, j + 2):
        for p in range(i - 1, i + 2):
            c = (p + .15 + .7 * h01(p, q, seed)) * size, (q + .15 + .7 * h01(p, q, seed + 1)) * size
            near.append((math.hypot(x - c[0], y - c[1]), p * 57 + q))
    near.sort()
    return near[1][0] - near[0][0], near[0][1]


def well(name, height, look, stand):
    m = Model(name, (3, 3), None, overhang=True, res=32, contact=0)
    o = (96 - W) // 2
    b = m.part("ground").box((o, 0, o), (o + W, 1, o + W), None, up=relief(height, look), only=("up",), solid=False)
    b.raw = True
    p = m.part("near")
    p.lod = "near"
    stand(p)
    m.attach["vent"] = (48, 2, 48)
    return m


def crude():
    """A tar seep: a black pool that skins over, with a crust of old asphalt round it and spatters in the grass."""
    def height(x, y):
        d = ragged(x, y, 41, 3)
        if d > 1.02:
            return 0 if d < 1.32 and tiled(x, y, 8, 5) * .6 + h01(x, y, 6) * .4 < .62 - (d - 1) * 1.5 else None
        if d > .72:                                 # crust
            e, _ = crackle(x, y, 9, 7)
            return 2.4 * min(1, (1.02 - d) * 9) * (.35 if e < 1.4 else 1) + noise(x, y, 4, 8)
        return .4 + .55 * math.sin(d * 21 + 5 * noise(x, y, 14, 9))        # slow folds in the skin

    def look(x, y, h):
        d = ragged(x, y, 41, 3)
        if d > .72:
            return "tar", (.9 if d < 1.02 else -.5) + jit(x, y, 4, 1.4)
        film = noise(x + 9, y, 9, 12) + .25 * math.sin(d * 30)
        if .62 < film < .70:                        # an oily film catches the sky
            return ("fluorite" if film < .66 else "brine"), -3.6 + jit(x, y, 13, .9)
        return "tar", -1.3 + jit(x, y, 4, .5)

    def stand(p):
        for i, (x, z, w, h, d) in enumerate(((13, 30, 17, 4, 12), (72, 24, 14, 5, 13), (71, 64, 18, 4, 13), (30, 82, 15, 5, 11), (54, 10, 12, 3, 10))):
            lump(p, x, z, w, h, d, "tar", 21 + i, 25 + i * 34, 6, i * 80, 1, 1.4, rim=2.2, cracks=.4)
        for i, (x, z, a) in enumerate(((40, 42, 9), (58, 56, 7))):        # bubbles about to break
            lump(p, x, z, a, 4, a, "tar", 31 + i, 20 + 40 * i, sink=0, k=.2, rim=3.2, cracks=0)
    return well("crude-oil", height, look, stand)


def geyser():
    """An acid spring: a yellow-green pool in terraces of sulphur, with chimneys of the same."""
    def terrace(d):
        return math.floor((1.05 - d) * 9)

    def height(x, y):
        d = ragged(x, y, 45, 23, .26, .07)
        if d > 1.05:
            return 0 if d < 1.3 and tiled(x, y, 8, 25) * .6 + h01(x, y, 26) * .4 < .6 - (d - 1) * 1.7 else None
        return -2 if d < .5 else (6 - terrace(d)) * -.8 + 5 + .5 * noise(x, y, 3, 28) if d > .5 else 0

    def look(x, y, h):
        d = ragged(x, y, 45, 23, .26, .07)
        if d < .5:
            return "vitriol", -.4 + 2.6 * (d > .44) + 1.6 * (noise(x, y, 8, 29) - .5) + jit(x, y, 24, .5)
        if d > 1.05:
            return "sulphur", -1.6 + jit(x, y, 24, 1.8)
        edge = (1.05 - d) * 9 % 1 < .3              # each terrace has a pale lip
        old = noise(x, y, 7, 27) > .62
        return ("salt" if edge and d < .75 else "ochre" if old and not edge else "sulphur"), (1.0 if edge else -.3) - 1.2 * old + jit(x, y, 24, 1.1)

    def stand(p):
        for i, (x, z, w, h) in enumerate(((23, 27, 14, 15), (36, 14, 9, 8), (76, 70, 12, 11), (81, 29, 9, 6))):
            kw = dict(bands=5, grain=2.4, cracks=.5)            # a stack that narrows, for it grows from its mouth
            lump(p, x, z, w, round(h * .6), w - 1, "sulphur", 41 + i, 18 + 29 * i, 4, i * 75, 1, -.3, rim=1, **kw)
            if w > 9:
                b = lump(p, x + 1, z, w - 5, h, w - 5, "sulphur", 45 + i, 50 + 29 * i, 7, i * 75, 1, .3, rim=1.8, **kw)
                b.paint["up"] = Paint(mouth)
    return well("sulfuric-acid-geyser", height, look, stand)


def mouth(f):
    """The top of a chimney, with the hole it steams from."""
    for y in range(f.h):
        for x in range(f.w):
            d = math.hypot(x + .5 - f.w / 2, y + .5 - f.h / 2) / (f.w / 2)
            f.set(x, y, tone("ochre", -3) if d < .5 else tone("sulphur", 1.6 - .8 * (d < .7) + jit(x, y, 3, 1.4)))


def brine():
    """A salt pan: turquoise brine under a crust of white plates that dry, crack and lift."""
    def height(x, y):
        d = ragged(x, y, 46, 43, .22, .06)
        if d > 1.06:
            return None
        e, c = crackle(x, y, 13, 47)
        if d < .46 or (d < .74 and h01(c, 1, 48) < .4):
            return -1.6
        return (1.6 if e > 2 else -.6) + .5 * h01(c, 2, 48)

    def look(x, y, h):
        d = ragged(x, y, 46, 43, .22, .06)
        if h <= -1.5:
            return "brine", -1.4 + 2.4 * min(1, d * 1.3) + 1.2 * (noise(x, y, 7, 49) - .5) + jit(x, y, 44, .5)
        if h < 0:                                   # wet in the cracks
            return "brine", -2.2 + jit(x, y, 44, 1)
        return ("pumice", 1 + jit(x, y, 44, 1.2)) if d > .97 else ("salt", .4 + jit(x, y, 44, 1))

    def stand(p):
        for i, (x, z, w, d, t) in enumerate(((18, 34, 17, 13, 24), (72, 20, 15, 14, 20), (80, 62, 18, 12, 28), (36, 80, 14, 13, 18))):
            lump(p, x, z, w, 3, d, "salt", 51 + i, 20 + 40 * i, t, 40 + 85 * i, -1, .4, rim=1.4, cracks=.2)
        for i, (x, z, a) in enumerate(((60, 80, 7), (14, 58, 6), (52, 14, 6))):
            lump(p, x, z, a, a - 1, a, "salt", 61 + i, 15 + 33 * i, 12, 90 * i, 1, .4, cracks=.2)
    return well("lithium-brine", height, look, stand)


def vent():
    """A split in black rock, lined with violet fluorspar, whose crystals are cubes."""
    arms = [(h01(i, 1, 63) * .7 + i * math.tau / 5, 34 + 14 * h01(i, 2, 63)) for i in range(5)]

    def split(x, y):
        """Distance from the nearest crack, and how far out along it."""
        u, v, best = x + .5 - W / 2, y + .5 - W / 2, (99, 1)
        for i, (a, n) in enumerate(arms):
            s = max(0, min(n, u * math.cos(a) + v * math.sin(a)))
            bend = 5 * math.sin(s * .16 + i)
            d = math.hypot(u - s * math.cos(a) + bend * math.sin(a) * min(1, s / 9), v - s * math.sin(a) - bend * math.cos(a) * min(1, s / 9))
            best = min(best, (d - 4.6 * (1 - s / n), s / n))
        return best

    def height(x, y):
        d = ragged(x, y, 46, 63, .24, .08)
        if d > 1.05:
            return None
        c = split(x, y)[0]
        if c < 0:
            return -4
        e, i = crackle(x, y, 10, 67)
        return (2 if e > 1.2 else .6) + h01(i, 3, 68) * 1.4 + (1.2 if c < 5 else 0)

    def look(x, y, h):
        c, far = split(x, y)
        if c < 0:
            return "tar", -2.6
        if c < 4.6 - 2 * far + 2 * (noise(x, y, 3, 64) - .5):
            return "fluorite", .9 + jit(x, y, 64, 2.2)
        return "pitchblende", -.2 + jit(x, y, 64, 1.4)

    def stand(p):
        for i, (x, z, a, t) in enumerate(((36, 28, 11, 24), (46, 21, 8, 38), (70, 42, 10, 20), (76, 52, 7, 33), (34, 66, 10, 28), (26, 58, 7, 16), (58, 74, 8, 30))):
            lump(p, x, z, a, a, a, "fluorite", 71 + i, 22 + 37 * i, t, 63 * i, 2, .5, rim=2, grain=4, cracks=.2)
    return well("fluorine-vent", height, look, stand)


MODELS = {"crude-oil": crude, "sulfuric-acid-geyser": geyser, "lithium-brine": brine, "fluorine-vent": vent}
