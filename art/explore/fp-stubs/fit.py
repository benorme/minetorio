"""A machine's end of the approved fluid pipe: a short length of its barrel in
the machine's own metal, and half of its clamp, flush with the tile edge. The
neighbour's pipe brings the other half. Both are drawn by the pipe's own code,
so they follow any change to it."""
import math
import sys
from pathlib import Path
from kit.paint import Paint
from painters import T, add, fill, h01, noise
from shapes import round_cap

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "fp-pipe-c"))
import pipe as fluid                                             # noqa: E402

CY, R, W, IN = fluid.CY, fluid.R, fluid.W, fluid.IN


class Shift:
    """Draws a one-tile drawing's boxes somewhere else in a larger model."""

    def __init__(self, p, dx, dz):
        self.p, self.d = p, (dx, 0, dz)

    def box(self, lo, hi, paint, rot=None, **kw):
        mv = lambda q: tuple(a + b for a, b in zip(q, self.d))   # noqa: E731
        return self.p.box(mv(lo), mv(hi), paint, rot=rot and (rot[0], rot[1], mv(rot[2])), **kw)


def metal(m, d, seed=1):
    """The stub's skin: the machine's metal, drawn along the pipe as the pipe's own is."""
    def tone(a, s):
        i, j = int(math.floor(a)), int(math.floor(s))
        t = d + .5 * (noise(a, s * 4, 9, seed) - .5) - .5 * (h01(j, i // 9, seed) > .9)
        low = abs(s) - 15
        return m, t - (.09 * low if low > 0 else 0)
    return tone


def plate(m, d):
    """The reducing flange a thinner line leaves by: a bolted disc."""
    def fn(f):
        fill(m, d)(f)
        c = f.w / 2
        for y in range(f.h):
            for x in range(f.w):
                if 5.4 <= math.hypot(x + .5 - c, y + .5 - c) < 6.4:
                    add(f, x, y, -1.1)
        for k in range(8):
            a = math.tau * (k + .5) / 8
            x, y = int(c + 8 * math.cos(a)), int(c + 8 * math.sin(a))
            add(f, x, y, 1.6), add(f, x, y + 1, -1)
    return Paint(fn)


def shut(m="steel", d=-.9):
    """What shows while no pipe is there: a gasket and a shut butterfly valve."""
    def fn(f):
        fill("char", .6)(f)
        c = f.w / 2
        for y in range(f.h):
            for x in range(f.w):
                r = math.hypot(x + .5 - c, y + .5 - c)
                if r < 8.4:
                    t = d - (1.2 if r > 7.4 else 0) + (.9 if abs(x + .5 - c) < 1 else -.8 if x + .5 - c == 1.5 else 0)
                    f.set(x, y, T(m, t))
                elif r < 10:
                    f.set(x, y, T("rubber", 0))
        for y in (int(c) - 5, int(c) + 3):          # the spindle's two clips
            f.rect(int(c) - 2, y, 4, 2, T(m, d + .5))
    return Paint(fn)


def disc(p, ns, c, way, r, paint, y0):
    lo, hi = ((16 - r, y0, c), (16 + r, CY + r, c + 1)) if ns else ((c, y0, 16 - r), (c + 1, CY + r, 16 + r))
    p.box(lo, hi, None, solid=False, **{way: paint}).facet = "lrtb"


def half(b, side, at, size, skin=None, reach=0, under=6, cover=None, lugs=(4, 3), start=None):
    """The connection on `side` of a footprint `size` px deep that way, its axis
    `at` px along the edge. The barrel runs `reach` px in from the edge, in
    `skin`, and `cover` closes it with a flange. `under`: how many flats are
    drawn each way from the top; a deck hides the rest."""
    ns, low = side in ("north", "south"), side in ("north", "west")
    o = 0 if low else size - 32
    p = Shift(b, at - 16, o) if ns else Shift(b, o, at - 16)
    axis = "z" if ns else "x"
    fluid.clamp(p, axis, *((0, W) if low else (32 - W, 32)), (1 if low else -1,), lugs)
    disc(p, ns, 1 if low else 30, side, fluid.RC, fluid.upper(round_cap(shut(), fluid.RC + .25, 12)), fluid.LOW)
    if reach or start:
        a0, a1 = (IN, reach) if low else (32 - reach, 32 - IN)
        fluid.barrel(p, axis, a0, a1, skin, under=under, start=start)
    if cover:
        way = {"north": "south", "south": "north", "west": "east", "east": "west"}[side]
        disc(p, ns, reach - 1 if low else 32 - reach, way, R, round_cap(cover, R + .2), CY - R)


# ---- room in the budget: the same picture from fewer faces -----------------------------
def underside(b, c, r, y, paint, n=16):
    """The bottom of an overhanging collar as one disc, in place of a sheet to every flat."""
    x = b.box((c[0] - r, y, c[1] - r), (c[0] + r, y + 1, c[1] + r), None, down=round_cap(paint, r + .2, n), solid=False)
    x.facet, x.raw = "lrtb", True


def off_the_deck(b, y=14):
    """Leave out the undersides of what runs close over a deck, below a player's shins."""
    for q in b.boxes:
        if q.lo[1] <= y and not (q.rot and abs(q.rot[1]) > 1e-6) and "down" in q.paint:
            q.paint = {d: v for d, v in q.paint.items() if d != "down"}


def plain_end(b, axis, at, x1=999):
    """Take the round rim off a drum's end that stands where nobody looks: `at` is
    the rim's near face, `x1` how far east to look. The end plate itself stays."""
    i = "xyz".index(axis)
    b.boxes[:] = [q for q in b.boxes if not (getattr(q, "raw", False) and q.hi[0] <= x1 and q.lo[i] == at and q.hi[i] == at + 1 and q.rot and abs(q.rot[0][i]) == 1)]


def models():
    return []
