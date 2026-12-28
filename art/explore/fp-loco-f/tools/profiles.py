"""Six side profiles of the step idea, each with its plan, its front and a wagon behind. Black shapes, one scale.
z runs from the front coupler (left) to the tail; y is up from the ground; the rail head is at 11."""
import math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
OUT = Path(__file__).resolve().parents[4] / "local/art-directions/fp-loco-f/sheets/profiles.png"
S, SS = 3, 2                                                    # px per model px, supersample
K = S * SS
T = math.tan(math.radians(30))


def lean(z, y0, y1, t=T):
    return z + (y1 - y0) * t


def bogies(d, P, zs, wheels, r=8):
    for z in zs:
        a = wheels * 12
        d.polygon(P([(z - a, 24), (z + a, 24), (z + a - 5, 15), (z - a + 5, 15)]), 0)
        for i in range(wheels):
            q = z + (i - (wheels - 1) / 2) * 21
            x, y = P([(q, 11 + r)])[0]
            d.ellipse((x - r * K, y - r * K, x + r * K, y + r * K), 0)


def base(z0, z1, zs, wheels, tank=True):
    def fn(d, P):
        d.polygon(P([(z0, 30), (z1, 30), (z1, 36), (z0, 36)]), 0)
        bogies(d, P, zs, wheels)
        if tank:
            m0, m1 = zs[0] + 34, zs[1] - 34
            d.polygon(P([(m0, 30), (m1, 30), (m1 - 8, 14), (m0 + 8, 14)]), 0)
        for s, z in ((-1, z0), (1, z1)):
            d.polygon(P([(z, 21), (z + s * 9, 21), (z + s * 9, 30), (z, 30)]), 0)
        d.polygon(P([(z0, 36), (z0 + 6, 36), (z0 + 6, 14), (z0 + 2, 14)]), 0)
    return fn


def wagon_tub(ends, rim, flare):
    """a gondola: ends lean by `ends` px at the top, rim height."""
    return [(4 - ends * .0 + (6 if ends else 0), 36), (156 - (6 if ends else 0), 36), (156 + ends - (6 if ends else 0), rim), (4 - ends + (6 if ends else 0), rim)]


W, F = 64, 60
# each: name, why, [side polygons], [(plan polygon in (z, x))], [front polygons in (x, y), back to front], wagon tub
V = []
V.append(("1  Square stair", "three boxes, three heights: the plain version",
          [[(6, 36), (6, 58), (100, 58), (100, 76), (138, 76), (138, 90), (192, 90), (192, 36)]],
          [[(6, 10), (100, 10), (100, 54), (6, 54)], [(100, 5), (138, 5), (138, 59), (100, 59)], [(138, 0), (192, 0), (192, 64), (138, 64)]],
          [[(0, 76), (0, 90), (64, 90), (64, 76)], [(5, 36), (59, 36), (59, 76), (5, 76)]], wagon_tub(0, 66, 0)))
a, b, c = 6, 100, 134
V.append(("2  Three strokes", "every riser starts at the deck and leans 30 degrees; the tail is cut on the same slant",
          [[(a, 36), (lean(a, 36, 58), 58), (lean(b, 36, 58), 58), (lean(b, 36, 77), 77), (lean(c, 36, 77), 77), (lean(c, 36, 92), 92), (205, 92), (lean(205, 92, 60), 60), (187, 36)]],
          [[(a, 10), (110, 10), (110, 54), (a, 54)], [(b, 5), (158, 5), (158, 59), (b, 59)], [(lean(c, 36, 60), 10), (166, 0), (205, 0), (205, 64), (166, 64), (lean(c, 36, 60), 54)]],
          [[(10, 60), (0, 92), (64, 92), (54, 60)], [(5, 36), (59, 36), (59, 77), (5, 77)]], wagon_tub(15, 60, 1)))
V.append(("3  Ramped treads", "the treads climb too: closer to a wedge, the terraces blur",
          [[(4, 36), (14, 50), (104, 61), (116, 78), (150, 84), (158, 94), (200, 96), (192, 60), (188, 36)]],
          [[(4, 14), (104, 8), (104, 56), (4, 50)], [(100, 5), (150, 4), (150, 60), (100, 59)], [(150, 0), (200, 0), (200, 64), (150, 64)]],
          [[(6, 60), (0, 96), (64, 96), (58, 60)], [(5, 36), (59, 36), (59, 80), (5, 80)]], wagon_tub(8, 62, 1)))
V.append(("4  Hooded", "cab and radiator in one raised block: strong, but two steps, not three",
          [[(6, 36), (16, 54), (112, 54), (134, 90), (204, 90), (188, 62), (188, 36)]],
          [[(6, 9), (124, 9), (124, 55), (6, 55)], [(112, 6), (134, 0), (204, 0), (204, 64), (134, 64), (112, 58)]],
          [[(6, 54), (0, 90), (64, 90), (58, 54)], [(5, 36), (59, 36), (59, 60), (5, 60)]], wagon_tub(14, 58, 1)))
V.append(("5  Reverse rake", "risers lean forward like a pilot house: brooding, but it looks slow",
          [[(16, 36), (4, 58), (104, 58), (94, 76), (142, 76), (134, 92), (196, 92), (196, 36)]],
          [[(4, 10), (104, 10), (104, 54), (4, 54)], [(94, 5), (142, 5), (142, 59), (94, 59)], [(134, 0), (196, 0), (196, 64), (134, 64)]],
          [[(6, 70), (0, 92), (64, 92), (58, 70)], [(5, 36), (59, 36), (59, 76), (5, 76)]], wagon_tub(8, 64, 1)))
a, b, c = 4, 88, 128
V.append(("6  Equal thirds", "bigger steps at even thirds: a staircase, but the hood is too short to look long",
          [[(a, 36), (lean(a, 36, 54), 54), (lean(b, 36, 54), 54), (lean(b, 36, 76), 76), (lean(c, 36, 76), 76), (lean(c, 36, 98), 98), (198, 98), (198, 36)]],
          [[(a, 8), (100, 8), (100, 56), (a, 56)], [(b, 4), (152, 4), (152, 60), (b, 60)], [(140, 0), (198, 0), (198, 64), (140, 64)]],
          [[(10, 66), (0, 98), (64, 98), (54, 66)], [(5, 36), (59, 36), (59, 76), (5, 76)]], wagon_tub(0, 62, 1)))


def main():
    w, h = 1960, 420
    im = Image.new("RGB", (w * SS, (h * 6 + 90) * SS), (186, 190, 193))
    d = ImageDraw.Draw(im)
    f = lambda n: ImageFont.load_default(n * SS)                 # noqa: E731
    d.text((30 * SS, 24 * SS), "F, step: six profiles at one scale (side with wagon and player, front, plan)", (28, 30, 32), f(30))
    for i, (name, why, side, plan, front, tub) in enumerate(V):
        y0 = 90 + i * h
        d.line((0, y0 * SS, w * SS, y0 * SS), (150, 154, 157), 2)
        d.text((30 * SS, (y0 + 12) * SS), name, (28, 30, 32), f(26)), d.text((300 * SS, (y0 + 17) * SS), why, (80, 84, 88), f(19))
        g = y0 + 370
        P = lambda pts, ox=70, g=g: [((ox + z * S) * SS, (g - y * S) * SS) for z, y in pts]        # noqa: E731
        d.rectangle((0, (g - 11 * S) * SS, 1290 * SS, (g - 9 * S) * SS), (110, 100, 92))
        ink = ImageDraw.Draw(im)
        blk = type("D", (), {"polygon": lambda s, p, c: ink.polygon(p, (16, 17, 18)), "ellipse": lambda s, p, c: ink.ellipse(p, (16, 17, 18))})()
        base(-6, 198, (38, 156), 3)(blk, P)
        for p in side:
            blk.polygon(P(p), 0)
        Q = lambda pts, g=g: P(pts, 70 + 224 * S, g)             # noqa: E731
        base(-6, 166, (28, 132), 2, False)(blk, Q), blk.polygon(Q(tub), 0)
        X = lambda pts, g=g: P(pts, 70 - 20 * S, g)              # noqa: E731
        d.rectangle((X([(0, 22)])[0] + X([(10, 0)])[0]), (90, 94, 98)), d.rectangle((X([(2, 29)])[0] + X([(8, 22)])[0]), (90, 94, 98))
        # front
        Y = lambda pts, g=g: P(pts, 1330, g)                     # noqa: E731
        for p in front + [[(4, 30), (60, 30), (60, 36), (4, 36)], [(6, 30), (58, 30), (54, 14), (10, 14)], [(17, 11), (23, 11), (23, 20), (17, 20)], [(41, 11), (47, 11), (47, 20), (41, 20)]]:
            blk.polygon(Y(p), 0)
        # plan, nose at the left, half size
        R = lambda pts, y0=y0: [((1555 + z * 1.85) * SS, (y0 + 150 + x * 1.85) * SS) for z, x in pts]     # noqa: E731
        blk.polygon(R([(-6, 4), (198, 4), (198, 60), (-6, 60)]), 0)
        for k, p in enumerate(plan):
            ink.polygon(R(p), ((70, 74, 78), (112, 116, 120), (36, 38, 40))[k if len(plan) == 3 else (0, 2)[k]])
    im.resize((im.width // SS, im.height // SS), Image.LANCZOS).save(OUT)


main()
