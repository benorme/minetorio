"""Rail signals: the traffic light, single and in a pair."""
import math
from kit import Model
from kit.paint import Face, Paint
from painters import add, fill, T, text
from shapes import sheet


# ==== rail-signal, rail-chain-signal ==== from fp-signals-f/signals.py
# The literal traffic light: three square housings bolted one on another, a round
# lamp under a tunnel visor in each, on a plain galvanised pole.
#
# The track is on the west and the train runs north, so its driver sees the south
# face. Shape codes 0 green, 1 amber, 2 red. The body is the same in every state; the
# part `lamp@n` carries both glazed faces and the insides of the visors, because the
# burning lamp lights them. The chain signal is two of the same heads on a cross arm.

S, D, V = 14, 8, 6                      # a section's side, its depth, how far a visor stands out
LOW, F = 50, 20                         # the bottom of a head; the plane its lamps look out of
OPTIC = ("go", "amber", "red")          # bottom to top, as the shape codes
TILT = math.atan2(2, 14)                # visors nod 8 degrees
C, N = math.cos(TILT), math.sin(TILT)
AX, UP = (0, -N, C), (0, C, N)          # along a visor, and up across it
MID = (AX, V / 2 - 1)                   # a visor sheet starts 2 px inside the housing


def at(p, *steps):
    """Point p moved by (direction, distance) steps."""
    return [p[k] + sum(d[k] * n for d, n in steps) for k in range(3)]


def cross(a, b):
    return a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]


# ---- the glass ---------------------------------------------------------------------
def off(f, cx, cy, r, a):
    """Dark coloured glass: shadow under the hood, a dull shine low down."""
    for y in range(f.h):
        for x in range(f.w):
            u, v = x + .5 - cx, y + .5 - cy
            q = math.hypot(u, v)
            if q < r:
                f.set(x, y, T("off" + a, -1.8 if q > r - 1.05 else -1.2 if v < -r * .4 else -.4 if v < r * .3 else .4))
    f.set(int(cx) - 3, int(cy) - 1, T("off" + a, 1.6)), f.set(int(cx) - 2, int(cy) - 1, T("off" + a, 1.6))


def on(f, cx, cy, r, a, steps):
    """A burning lamp: even rings from a pale centre to a deep rim."""
    for y in range(f.h):
        for x in range(f.w):
            q = math.hypot(x + .5 - cx, y + .5 - cy)
            if q < r:
                f.set(x, y, ("lamp" + a, next(t for d, t in steps if q < d * r), 1))


# ---- a head --------------------------------------------------------------------------
def nick(f):
    """The corner texels go, where the housing's corner is cut. At the top the
    ends of the corner plates finish the slope exactly."""
    for i in (0, f.w - 1):
        f.set(i, 0, None), f.set(i, 1, None), f.set(i, f.h - 1, None)
    f.set(1, 0, None), f.set(f.w - 2, 0, None)


def abreast(cxs, w, paint):
    """The same drawing once for every head, on one sheet with air between."""
    def fn(f):
        g = paint(Face(w, f.h, pal=f.pal))
        for c in cxs:
            for y in range(f.h):
                f.px[y][c - cxs[0]:c - cxs[0] + w] = g.px[y]
    return Paint(fn)


def joints(f, y0=0):
    """Where one section is bolted to the next."""
    for y in (S - y0, 2 * S - y0):
        for x in range(f.w):
            add(f, x, y - 1, -1.6), add(f, x, y, .9)


def front(s):
    def fn(f):
        fill("char", -.5)(f)
        joints(f)
        for j, a in enumerate(OPTIC):
            cy = S * (2 - j) + 7
            for x in (1, 12):
                for y in (cy - 6, cy + 5):
                    add(f, x, y, 1.3)                             # the four screws that hold the visor
            if j == s:
                on(f, 7, cy, 6, a, ((.3, 6), (.5, 5), (.7, 4), (.87, 3), (1.01, 2)))
                for y in range(cy - 7, cy + 7):                   # a wash of its colour on the housing
                    for x in range(f.w):
                        if cy - 6 <= y < cy - 2 and abs(x + .5 - 7) < 6 and abs(x + .5 - 7) + abs(y + .5 - cy) == 8:
                            f.set(x, y, ("lamp" + a, 0, 1))       # half under the visor's shoulder
                        elif math.hypot(x + .5 - 7, y + .5 - cy) >= 6:
                            f.set(x, y, ("wash" + a, 0 if y == cy + 6 else 3 if y == cy - 7 or x in (1, 12) and y in (cy - 6, cy + 5) else 2, 1))
            else:
                off(f, 7, cy, 6, a)
        nick(f)
    return Paint(fn)


def back(s):
    def fn(f):
        fill("char", -.1)(f)
        joints(f)
        for j, a in enumerate(OPTIC):
            cy = S * (2 - j) + 7
            for y in (cy - 4, cy + 2):                            # hinges down one side, a latch on the other
                f.rect(1, y, 1, 2, T("steel", -.6))
            f.rect(12, cy - 1, 1, 3, T("steel", -.2))
            for y in range(cy - 5, cy + 5):
                for x in range(2, 12):
                    if math.hypot(x + .5 - 7, y + .5 - cy) < 5:
                        f.set(x, y, T("graphite", -1.6))
            (on(f, 7, cy, 4, a, ((.4, 5), (.8, 4), (1.01, 2))) if j == s else off(f, 7, cy, 4, a))
        nick(f)
    return Paint(fn)


def flank(mark=None):
    def fn(f):
        fill("char", 0)(f)
        joints(f, 2)
        for j in range(3):
            f.rect(5, S * j + 3, 2, 3, T("steel", -.9)), add(f, 5, S * j + 3, 1)      # the wing nut that holds the door shut
        if mark:
            text(mark, 1, f.h - 7, "stencil", -1.2)(f)
    return Paint(fn)


def lid(f):
    """Outside of a visor: a rolled lip at the open end, shadow at the housing."""
    fill("graphite", .7)(f)
    for x in range(f.w):
        add(f, x, 0, 1.4), add(f, x, f.h - 3, -1)


def lining(lit):
    """Inside of a visor: black, or lit by its lamp, brightest at the glass."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                k = f.h - 3 - y                                   # px out from the glass
                f.set(x, y, ("lamp" + lit, 2 if k < 1 else 1 if k < 3 else 0, 1) if lit and k < V - 1 else T("graphite", .5 if y == 0 else -.9))
    return Paint(fn)


def cheek(side, s=None):
    """One side of all three visors on one sheet, outside, or inside if s is a
    state. The sheet leans with the visors, so every edge on it is straight."""
    inside = s is not None

    def fn(f):
        for y in range(f.h):
            v = f.h / 2 - y - .5 + .2
            j = round(v / (S * C))
            if not -2.75 < v - j * S * C < 2.65:
                continue
            for x in range(f.w):
                k = (x + .5 - f.w / 2) * (1 if (side < 0) != inside else -1) + MID[1] + 2 * j      # px out from the glass
                if not -2 < k < V:
                    continue
                if not inside:
                    t = T("graphite", .5 + (1.4 if k > V - 1 else -1 if k < 1 else 0))
                elif s == j + 1 and k < V - 1:
                    t = ("lamp" + OPTIC[s], 2 if k < 1 else 1 if k < 3 else 0, 1)
                else:
                    t = T("graphite", .5 if k > V - 1 else -.9)
                f.set(x, y, t)
    return Paint(fn)


def heads(b, lamps, cxs, mark):
    """One head at each of `cxs`. Faces that lie in one plane share a sheet."""
    y1, z0, n = LOW + 3 * S, F - D, len(cxs)
    x0, x1 = cxs[0] - 7, cxs[-1] + 7
    for s, m in enumerate(lamps):
        m.box((x0, LOW, F - 1), (x1, y1, F), None, south=abreast(cxs, S, front(s)), solid=False).clean = True
        m.box((x0, LOW, z0), (x1, y1, z0 + 1), None, north=abreast(cxs, S, back(s)), solid=False).clean = True
    b.box((x0 + 2, LOW, z0), (x1 - 2, y1, F), None, up=abreast(cxs, S - 4, fill("char", .4)), down=abreast(cxs, S - 4, fill("char", -.4)), solid=False).clean = True
    for i, cx in enumerate(cxs):
        head(b, lamps, cx, mark if i == n - 1 else None, mark if i == 0 else None)


def head(b, lamps, cx, east, west):
    y1, z0 = LOW + 3 * S, F - D
    b.box((cx - 7, LOW + 2, z0), (cx + 7, y1 - 2, F), None, east=flank(east), west=flank(west)).clean = True
    for sx in (1, -1):                                            # softly cut corners
        for sy in (1, -1):
            n, u = (sx * .70711, sy * .70711, 0), (0, 0, 1)
            c = (cx + sx * 6, (y1 - 1) if sy > 0 else LOW + 1, F - D / 2 - .04)
            x = sheet(b, at(c, (n, -.5)), cross(u, n), u, 3, D, out=fill("char", .3 if sy > 0 else -.4))
            x.clean = True
            if sy > 0:
                x.paint.update(up=fill("char", -.4), down=fill("char", -.1))
    for j in range(3):                                            # the top and the two shoulders of each visor
        p = (cx, LOW + S * j + 7, F)
        for k in (-1, 0, 1):
            t = math.radians(45 * k)
            e = [UP[i] * math.cos(t) + (math.sin(t) if i == 0 else 0) for i in range(3)]
            sheet(b, at(p, MID, (e, 6.05 - .5)), cross(AX, e), AX, 5, V + 2, out=Paint(lid)).clean = True
            for s, m in enumerate(lamps):
                sheet(m, at(p, MID, (e, 5.95 + .5)), cross(AX, e), AX, 5, V + 2, inn=lining(OPTIC[j] if s == j else None)).clean = True
    p = (cx, LOW + 21, F)
    for side in (1, -1):
        n = (side, 0, 0)
        sheet(b, at(p, MID, (n, 6.05 - .5), (UP, .2)), cross(UP, n), UP, V + 6, 33, out=cheek(side)).clean = True
        for s, m in enumerate(lamps):
            sheet(m, at(p, MID, (n, 5.95 + .5), (UP, .2)), cross(UP, n), UP, V + 6, 33, inn=cheek(side, s)).clean = True


# ---- what carries it -------------------------------------------------------------------
def pole(b, top):
    """An eight-sided galvanised tube, 5 px across, on a bolted plate."""
    def side(i):
        def fn(f):
            f.rect(0, 0, f.w, f.h, ("galv", 4 if i in (3, 7) else 3))     # one long shine down each side
            f.rect(0, f.h - 6, f.w, 6, ("galv", 2))
            f.rect(0, f.h - 22, f.w, 2, ("railred", 3))
        return Paint(fn)
    r = 1 + math.sqrt(2)
    for i in range(8):
        a = math.radians(45 * i + 22.5)
        e = (math.sin(a), 0, math.cos(a))
        sheet(b, (16 + e[0] * (r - .5), (top + 2) / 2, 16 + e[2] * (r - .5)), cross((0, 1, 0), e), (0, 1, 0), 2, top - 2, out=side(i), raw=True)
    b.box((14, 2, 14), (18, top, 18), None)

    def plate(f):
        f.rect(0, 0, f.w, f.h, ("galv", 3))
        f.rect(5, 5, 9, 9, ("galv", 1)), f.rect(5, 5, 8, 8, ("galv", 4)), f.rect(6, 6, 7, 7, ("galv", 3))      # a doubler under the pole
        for x in (2, f.w - 4):
            for y in (2, f.h - 4):
                f.rect(x, y, 2, 2, ("steel", 4)), f.rect(x, y + 2, 2, 1, ("galv", 1)), f.set(x, y, ("steel", 5))
    b.box((7, 0, 7), (25, 2, 25), Paint(lambda f: (f.rect(0, 0, f.w, 2, ("galv", 1)), f.rect(0, 0, f.w, 1, ("galv", 2)))), up=Paint(plate)).raw = True


def lamps_of(m):
    return [m.part("lamp@%d" % k, shapes=[k]) for k in range(3)]


def signal():
    m = Model("rail-signal", (1, 1), "aspect", res=32, contact=0)
    b = m.part("body")
    pole(b, LOW - 3)
    b.box((12, LOW - 3, 12), (20, LOW, 20), fill("char", .3)).clean = True      # the socket the head is bolted down on
    heads(b, lamps_of(m), (16,), "S3")
    return m


def chain():
    m = Model("rail-chain-signal", (1, 1), "aspect", res=32, contact=0)
    b = m.part("body")
    pole(b, LOW - 4)
    b.box((3, LOW - 4, 13), (29, LOW, 19), fill("galv", -.3), up=fill("galv", -1.4)).clean = True
    heads(b, lamps_of(m), (7, 25), "C3")
    return m


MODELS = {
    "rail-signal": signal,
    "rail-chain-signal": chain,
}
