"""Wall: earth-filled gabions. A course of mesh baskets lined with drab fabric,
two cells to a tile, and a half-height course set back on it in half bond.
Everything is painted by place in the tile (period 16), so cells run on across
every joint and all sixteen shapes meet. `raw` boxes skip painters.finish,
which would draw the precast panel's marks on anything called stone-wall."""
import painters
import palette
from kit import Model
from kit.model import DIRS
from kit.paint import Paint
from painters import T, h01, noise

EARTH = {"weed": "#4b5330", "liner": "#625b45"}
painters.PALETTE = palette.make(earth=EARTH)           # Field Plant's painters look tones up here
LOW, TOP = 16, 24                    # heights of the two courses
# course: foot, head, inset of the bays, of the core behind them, where a cell starts
COURSES = ((0, LOW, 2, 4, 1), (LOW, TOP, 7, 8, 9))


def by_place(box, fn):
    """Paint a box from fn(dir, x, y, z), a texel for each place in the tile."""
    for d in box.paint:
        def draw(f, d=d):
            for j in range(f.h):
                for i in range(f.w):
                    f.px[j][i] = fn(d, *box.texel_pos(d, i, j))
        box.paint[d] = Paint(draw)
    box.raw = True


def across(d, x, z):
    return x if d in ("north", "south") else z


def soil(d, x, y, z):
    """Fill: earth with broken stone in it. The cells' buried wires show here and there."""
    k = 1.5 * (noise(x, z, 8, 3, 4) - .5) + .6 * (h01(x % 32, z % 32, 5) - .5)
    for ox in (0, 1, 2):
        for oz in (0, 1):
            X, Z = (x - ox) % 32, (z - oz) % 32
            if h01(X, Z, 15) > .965:
                return T("stone", 1.3 - .7 * oz - .3 * ox)
    if h01(x % 32, (z - 2) % 32, 15) > .965:
        k -= 1.3
    return T("dirt", k - .2)


def heaped(d, x, y, z):
    """The crown of the fill, with the tops of the cell walls just showing."""
    if d == "up" and (x % 16 == 8 or z % 16 == 8) and h01(x, z, 19) > .3:
        return T("liner", .2 + .8 * h01(x, z, 20))
    return soil("up", x, y, z)


def bay(foot, head, start):
    """One cell's face: liner behind welded wire, bellied out by the fill."""
    def fn(d, x, y, z):
        if d == "up":
            return T("liner", 1.0 + .6 * (h01(x, z, 8) - .5))
        a = across(d, x, z)
        u, v = (a - start) % 16, head - 1 - y
        n = head - foot
        e = min(u, 15 - u if u > 13 else 13 - u)
        k = (-1.3, -.6, -.15, .15, .3, .4, .4)[min(6, e)]              # it bulges between its corners
        k += .55 - 1.1 * abs(v - n * .45) / n                          # and sags
        k += .35 * ((a - start) // 16 % 2) + .8 * (noise(a, y, 8, 11 + start, 4) - .5)
        if v == 0:
            return T("liner", 1.5)                                     # the liner folded over the top wire
        if foot == 0:                                                  # damp and splashed earth
            k -= 1.0 * max(0, (6 - y) / 6)
            if y < 1 + 4 * noise(a, 0, 4, 21, 8):
                return T("dirt", k + .3)
        if u in (1, 5, 8, 12) or v % 4 == 3:                          # the finest mesh a texel can carry
            if h01(a, y, 14) > .99:
                return T("rust", -.2 + k)
            return T("galv", -.25 + k * .6 + (.4 if v % 4 == 3 else 0))
        return T("liner", k - (.7 if v == 1 else .4))
    return fn


def core(foot, head, start, corner):
    """The fill, and the joints between cells: a coil laced down a pin."""
    skin = bay(foot, head, start)

    def fn(d, x, y, z):
        if d == "up":
            return soil(d, x, y, z)
        if d in corner:                                                # the short return in an inside corner
            return skin(d, x, y, z)
        u = (across(d, x, z) - start) % 16
        if u >= 14:
            return T("galv", (.8, -1.2, -.3)[(y + u) % 3])
        return T("liner", -2)
    return fn


def spill(a, n, low):
    """Fill run out through the foot of a cell: a slope, heaped in the middle."""
    def fn(f):
        for i in range(f.w):
            for j in range(f.h):
                along, q = (i, j) if f.w > f.h else (j, i)
                q = q if low else min(f.w, f.h) - 1 - q                # texels up from the ground
                heap = 5.4 * (1 - (2 * (along + .5) / n - 1) ** 2) - 1.8 * h01(along, a, 17)
                m, k = soil("up", a + along, 0, q + 3)
                f.set(i, j, (m, k + .15 + .12 * q) if q < heap else None)
    return Paint(fn)


def tuft(seed, w, h):
    """Weeds: blades of different heights on a cut-out."""
    def fn(f):
        for x in range(f.w):
            r = h01(x, seed, 33)
            n = int((h + 1.5) * r * (1.2 - abs(x - w / 2) / w)) if r > .3 else 0
            for y in range(n):
                f.set(x, f.h - 1 - y, T("weed", .6 + 2.6 * y / h + .8 * h01(x, seed, 34)))
    return Paint(fn)


def wall():
    m = Model("stone-wall", (1, 1), "pipe", res=32, contact=0)

    def shape(m, code):
        p = m.part("wall")
        N, E, S, W = (code & b for b in (1, 2, 4, 8))
        free = [s for s, j in (("north", N), ("east", E), ("south", S), ("west", W)) if not j]

        turned = {s for a, b, i, j in ((N, E, "north", "east"), (E, S, "east", "south"), (S, W, "south", "west"), (W, N, "west", "north")) if a and b for s in (i, j)}
        for foot, head, out, back, start in COURSES:
            def span(i):                       # how far this course reaches with inset i
                return (0 if W else i, 0 if N else i), (32 if E else 32 - i, 32 if S else 32 - i)
            (x0, z0), (x1, z1) = span(back)
            seen = [s for s in turned if s not in free]
            by_place(p.box((x0, foot, z0), (x1, head, z1), Paint(None), only={"up", *free, *seen}), core(foot, head, start, seen))
            (x0, z0), (x1, z1) = span(out)
            for s in free:
                along_x = s in ("north", "south")
                a0, a1 = (x0, x1) if along_x else (z0 + (0 if N else back - out), z1 - (0 if S else back - out))
                for c in range(start - 16, 32, 16):
                    a, b = max(a0, c), min(a1, c + 14)
                    if b - a < 2:
                        continue
                    faces = {s, "up"}
                    ends = ("west", "east") if along_x else ("north", "south")
                    if a > 0:
                        faces.add(ends[0])
                    if b < 32:
                        faces.add(ends[1])
                    if s in ("north", "west"):
                        w0, w1 = out, back
                    else:
                        w0, w1 = 32 - back, 32 - out
                    lo, hi = ((a, foot, w0), (b, head, w1)) if along_x else ((w0, foot, a), (w1, head, b))
                    by_place(p.box(lo, hi, Paint(None), only=faces), bay(foot, head, start))

        (x0, z0), (x1, z1) = span(11)
        by_place(p.box((x0, TOP, z0), (x1, TOP + 1, z1), Paint(None), only={"up", *free}), heaped)

        for s, a, n, t in (("south", 3, 11, 20), ("north", 17, 12, 5), ("east", 4, 12, 19), ("west", 18, 11, 6)):
            if s not in free:
                continue
            along_x, low = s in ("north", "south"), s in ("north", "west")
            w, edge = ((2, 7), 2) if low else ((25, 30), 30)
            lo, hi = ((a, 0, w[0]), (a + n, 1, w[1])) if along_x else ((w[0], 0, a), (w[1], 1, a + n))
            pivot = (a, -1.1, edge) if along_x else (edge, -1.1, a)
            turn = 55 if s in ("south", "west") else -55
            m.part("spill_" + s).box(lo, hi, spill(a, n, low), only={"up"}, solid=False, rot=("x" if along_x else "z", turn, pivot)).raw = True
            w = (1, 2) if low else (30, 31)
            lo, hi = ((t, 0, w[0]), (t + 9, 7, w[1])) if along_x else ((w[0], 0, t), (w[1], 7, t + 9))
            m.part("weed_" + s).box(lo, hi, tuft(t, 9, 7), only={s}, solid=False).raw = True
    m.by_shape(range(16), shape)
    return m


def models():
    return [wall()]
