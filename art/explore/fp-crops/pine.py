"""`tree-seed`. Scots pine (Pinus sylvestris), the plantation pine of northern
Europe: a cone of needles down to the ground while it is young; at felling age
a clean bole, grey plates below and flaking orange above, under a high broken crown."""
import math
from kit import Model
from brush import ALLSIDES, bx, dome, draw, h01, jit, noise

C = 32


def tufts(x, y, seed, size=5):
    """Needle clusters: 0 in the dark between them, 1 on a lit tip. Each is a little upturned fan."""
    best = 0
    for j in (-1, 0, 1):
        for i in (-1, 0, 1):
            a, b = x // size + i, y // size + j
            cx, cy = (a + .2 + .6 * h01(a, b, seed)) * size, (b + .3 + .6 * h01(a, b, seed + 1)) * size
            dx, dy = x + .5 - cx, y + .5 - cy
            r = math.hypot(dx, dy * (1.0 if dy < 0 else 1.5)) / (size * .72)
            v = (1 - r) * (.65 + .5 * h01(a, b, seed + 2)) + (.16 if (x + 2 * y) % 3 == 0 else 0)
            best = max(best, v)
    return best


def side(seed, dark=0.0, bough=0):
    """The flank of a cloud of needles: lit along the shoulder, dark below, its
    lower edge hanging in a few broad lobes."""
    def fn(x, y, f, e, k):
        s = seed + 13 * k
        low = f.h - 5.5 * noise(x, k, 7, s) - (1.5 if e < 2 else 0)
        if y > low:
            return None
        v = y / f.h
        g = tufts(x, y, s)
        return "needle", 5.0 * g - 1.4 - 2.6 * v + (-.8 if e < 1 else 0) + jit(x, y, s, .6) + dark
    return fn


def canopy(seed, dark=0.0):
    """Its top."""
    return lambda x, y, f: ("needle", 5.0 * tufts(x, y, seed + 7) - .7 + jit(x, y, seed, .6) + dark)


def shade(seed):
    """Its underside: bare twigs and dead needles."""
    return lambda x, y, f: ("plate", -1.4) if (x * 3 + y * 5) % 17 < 2 else ("needle", -2.8 + 2.2 * tufts(x, y, seed + 3))


def cloud(p, x, y, z, w, h, d, yaw, seed, dark=0.0, under=True, crown=.62, top=True):
    """A pad of foliage, domed: `crown` is how much of its width is flat on top."""
    dome(p, (C + x, C + z), y, y + h, (w, d), (w * crown, d * crown), yaw, side(seed, dark), canopy(seed, dark) if top else None, shade(seed) if under else None, drop=2)


def bark(seed, y0, turn=40):
    """Grey fissured plates low down, thin orange flakes above; the change comes over a player's height or so."""
    def fn(x, y, f):
        up = y0 + f.h - 1 - y
        k = 1.0 * math.sin((x + .5) / f.w * math.pi) - .5 + jit(x, y, seed, .8)
        high = (up - turn) / 14 + 1.6 * (noise(x, up, 4, seed) - .5)
        if high > 0:
            scale = noise(x * 1.6, up, 4, seed + 2)
            return "flake", k + (1.4 if scale > .62 else -1.3 if scale < .3 else 0) + min(.8, high * .5)
        lean = x + 2.4 * (noise(x, up, 9, seed + 5) - .5) * 2             # long fissures that wander and close, few cross cracks
        c, col = math.floor(lean / 3.6), (lean / 3.6) % 1
        if col < .28 and h01(c, up // 7, seed) > .16:
            return "plate", k - 2.6
        end = (up + 7 * c) % 13 == 0 and h01(c, (up + 7 * c) // 13, seed + 1) > .35
        return "plate", k + .4 + (.9 if col < .56 else 0) - (2.2 if end else 0) + 1.2 * (h01(c, (up + 7 * c) // 13, seed) - .5)
    return draw(fn)


def branch(p, az, y0, y1, r):
    """A limb from the trunk to the pad it carries, cut out of one upright sheet: it leaves level and turns up."""
    H = y1 - y0 + 4

    def fn(x, y, f):
        q = (x if near else f.w - 1 - x) / (f.w - 1)
        mid = (f.h - 3) - (f.h - 5) * q ** 1.5
        d = y + .5 - mid
        return ("flake", 1.2 - .8 * d - 1.2 * q + jit(x, y, az, .8)) if abs(d) < 2.4 - 1.0 * q else None
    faces = []
    for near in (True, False):
        g = [[fn(x, y, type("F", (), {"w": r, "h": H})) for x in range(r)] for y in range(H)]
        faces.append(draw(lambda x, y, f, g=g: g[y][x]))
    bx(p, (C, y0 - 3, C), (C + r, y0 - 3 + H, C + 1), faces[0], 90 - az, (C, 0, C), only=("south", "north"), north=faces[1])


def plant():
    m = Model("tree-seed", (2, 2), "stage", overhang=True, res=32, contact=0)
    # 0: a planted seedling, one leader and a whorl
    p = m.part("stage0", shapes=[0])
    for yaw in (20, 110):
        def seedling(x, y, f):
            a = abs(x - 5)
            if a < 1 and y > 6:
                return "plate", 0 - .4 * (y % 2)
            top = a * .9 + (0 if a < 1.5 else 3)
            if a > (y - top + 1) * .9 + 1 or y > 11 + (a > 2) * 1 or (y > 6 and (x + y) % 3 == 0) or y < top - 1:
                return None
            return "needle", 2.4 - .35 * y + jit(x, y, 3, 1.4)
        bx(p, (C - 5, 0, C), (C + 6, 15, C + 1), draw(seedling), yaw, only=("north", "south"))
    # 1 to 3: a cone, whorl on whorl, dense to the ground; by the third the lowest are shaded off
    p = m.part("stage1", shapes=[1])
    bx(p, (C - 1, 0, C - 1), (C + 2, 6, C + 2), bark(1, 0), 10, only=ALLSIDES)
    cloud(p, 0, 4, 0, 21, 12, 21, 12, 3, 0, False, .3, False)
    cloud(p, 0, 12, 0, 13, 17, 13, 57, 4, .4, False, .1, False)
    p = m.part("stage2", shapes=[2])
    bx(p, (C - 2, 0, C - 2), (C + 3, 8, C + 3), bark(1, 0), 10, only=ALLSIDES)
    cloud(p, 0, 5, 0, 36, 17, 36, 12, 3, -.2, False, .5, False)
    cloud(p, 0, 17, 0, 28, 17, 28, 55, 4, .1, False, .4, False)
    cloud(p, 0, 30, 0, 18, 22, 18, 20, 5, .4, False, .1, False)
    p = m.part("stage3", shapes=[3])
    bx(p, (C - 4, 0, C - 4), (C + 4, 26, C + 4), bark(1, 0, 60), 10, only=ALLSIDES)
    cloud(p, 0, 17, 0, 46, 19, 46, 12, 3, -.4, True, .6, False)
    cloud(p, 0, 31, 0, 38, 19, 38, 55, 4, -.1, False, .55, False)
    cloud(p, 0, 45, 0, 30, 19, 30, 20, 5, .1, False, .45, False)
    cloud(p, 0, 59, 0, 19, 27, 19, 62, 6, .4, False, .1, False)
    # 4: felling age
    p = m.part("stage4", shapes=[4])
    bx(p, (C - 6, 0, C - 6), (C + 6, 36, C + 6), bark(1, 0, 34), 10, only=ALLSIDES)
    bx(p, (C - 5, 36, C - 5), (C + 5, 86, C + 5), bark(1, 36, 34), 10, only=ALLSIDES)
    bx(p, (C - 6, 35, C - 6), (C + 6, 36, C + 6), draw(lambda x, y, f: ("flake", -1.5)), 10, only=("up",))
    for az, y0, y1, r in ((62, 48, 68, 25), (300, 52, 75, 25), (222, 34, 57, 24)):
        branch(p, az, y0, y1, r)
    # the crown: one broad broken head and three pads carried out below it
    dome(p, (C + 1, C - 1), 84, 98, (50, 46), (36, 32), 14, side(11, .2), None, shade(11), drop=2)
    dome(p, (C + 1, C - 1), 92, 110, (43, 39), (13, 11), 14, side(17, .9), canopy(17, .5), drop=3)
    cloud(p, 21, 66, -11, 38, 17, 33, -24, 13, -.1, crown=.45)
    cloud(p, -21, 73, -10, 36, 17, 32, 38, 12, 0, crown=.45)
    cloud(p, 3, 76, 24, 40, 16, 30, 8, 14, .1, crown=.45)
    cloud(p, -17, 55, 18, 24, 12, 22, 50, 15, -.2, True, .4)
    return m


def models():
    return [plant()]
