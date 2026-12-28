"""A roach: a deep silver body with a dark back, reddish fins and a forked tail. Eight quads, for there are more than fifty thousand in the lakes.

Four slanted faces make a body that is slim from above and deep from the side. One upright sheet through its middle rounds its
outline and carries the back fin, the tail and the fin under it. A level one has the paired fins, and on its underside the belly."""
import math
from growth import Pic, sheet
from kit import Model
from painters import h01
from rock import Piece, lay, unit

C, LONG = 16, 30                                    # its middle, and from nose to the tips of its tail
NOSE, DEEP, ROOT, MID, WIDE = 1.4, 11.5, 25.5, 6.6, 2.9      # along it: nose, where it is deepest, root of its tail; how high its middle is, and half its width


def outline(z):
    """The upper and lower edge of its body, from MID, at z."""
    if z < DEEP:
        f = max(0, (z - NOSE + .6) / (DEEP - NOSE + .6)) ** .62
        return 4.6 * f, -4.9 * f
    f = max(0, min(1, (z - DEEP) / (ROOT - DEEP)))
    f = f * f * (3 - 2 * f)
    return 4.6 - 3.3 * f, -4.9 + 3.8 * f


def skin(p):
    """What is seen at a place of its body, whichever sheet or face it lies on."""
    x, y, z = p[0] - C, p[1] - MID, p[2]
    up, low = outline(z)
    t = (y - low) / max(.5, up - low)
    if 3.1 <= z < 4.6 and .2 < y < 1.7:
        return ("fishside", 3) if z < 3.6 or y < .7 else ("tar", -1)         # the eye and its rim
    if abs(z - 7.6 + .10 * (y + .5) ** 2) < .5 and t < .86:
        return "fishside", -1.6                                             # the edge of its gill cover
    i, j = math.floor(z), math.floor(y)
    scale = .9 * (((i + j) % 2) - .5) * (z > 7.6) + .7 * (h01(i, j, 5) - .5)
    if t > .72:
        return "fishback", -.6 + scale + (1.2 if t < .82 else 0)
    if t > .2 or z < 6:
        return "fishside", (1 if t > .5 else 2) + scale
    return "fishside", 3 + .4 * scale


def upright():
    """Its silhouette from its right: nose to the right. Column x is z from the tail, row y from the top."""
    pic = Pic(LONG, 15)
    top = MID + 8                                   # the height of the picture's upper edge
    for x in range(pic.w):
        z = 1 + LONG - x - .5
        for y in range(pic.h):
            h = top - y - .5 - MID
            up, low = outline(z)
            c = None
            if NOSE <= z <= ROOT + .5 and low <= h <= up:
                c = skin((C, h + MID, z))
            elif 11.5 < z < 18 and 0 < h - up < 3.6 - .62 * (z - 11.5):                          # on its back
                c = "fishfin", -1.4 + (z * 2 % 2 > 1) * 1.2
            elif 17.5 < z < 22 and 0 < low - h < 2.6 - .55 * (z - 17.5):                         # under its tail
                c = "fishfin", .6 + (z * 2 % 2 > 1)
            elif z > ROOT - .5 and abs(h) < 1.3 + .92 * (z - ROOT) and abs(h) > 1.9 * (z - ROOT - 2.7):       # the fork
                c = "fishfin", -.8 + 1.1 * (math.floor(abs(h) * 1.3) % 2)
            if c:
                pic.set(x, y, *c)
    return pic


def level(under=False):
    """The paired fins from above, nose up: those behind its gills and those under its belly. From below, with the belly."""
    pic = Pic(17, 26)
    for y in range(pic.h):
        for x in range(pic.w):
            a, z = abs(x - 8), y + 1
            wide = WIDE * min((z - NOSE + 1.5) / (DEEP - NOSE + 1), (ROOT + 2 - z) / (ROOT + 2 - DEEP))
            if under and a <= wide:
                pic.set(x, y, "fishside", 2.4 + h01(x, y, 6))
            elif (2 <= a <= 6 and .5 * (a - 2) <= z - 8 < 4.4 + .2 * a) or (2 <= a <= 4 and .7 * (a - 2) <= z - 15.5 < 3.4):
                pic.set(x, y, "fishfin", .2 + .9 * (a % 2))
    return pic


def face(a, b, c, inside=(0, 0, 0)):
    """The plane through three points, turned away from `inside`."""
    u, v = (tuple(q[k] - a[k] for k in range(3)) for q in (b, c))
    n = unit((u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]))
    d = sum(x * y for x, y in zip(n, a))
    return (n, d) if d > sum(x * y for x, y in zip(n, inside)) else (tuple(-x for x in n), -d)


def fish():
    m = Model("fish", (1, 1), "variant", overhang=True, res=32, contact=0)
    p = m.part("fish")
    planes = []
    for z in (NOSE - 1.2 - 16, ROOT + 2.2 - 16):
        planes += [face((0, .1, z), (0, 4.4, DEEP - 16), (s * WIDE, -.9, DEEP - 16)) for s in (1, -1)]
        planes += [face((0, .1, z), (WIDE, -3.1, DEEP - 16), (-WIDE, -3.1, DEEP - 16))]       # the belly: not drawn, the level sheet has it
    lay(p, [Piece((C, MID, 16), planes, lambda q, n, e, up, seed: skin(q), 1)], least=0, shows=2)
    side, fins = upright(), level()
    sheet(p, (C, MID + 8 - side.h / 2, 1 + LONG / 2), (0, 0, -1), (0, 1, 0), side.w, side.h, side.paint(), side.paint(True)).raw = True
    sheet(p, (C, MID - 2.1, 1 + fins.h / 2), (1, 0, 0), (0, 0, -1), fins.w, fins.h, fins.paint(), level(True).paint(True)).raw = True
    return m


MODELS = {"fish": fish}
