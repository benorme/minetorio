"""What stood on Fulgora before: somebody else's works, half under the sand.

They built with one stuff, a pale clay cast in lifts and fired where it stood, and with one shape, the thin shell: towers drawn in
at the waist, long vaults, hollow masts, all stiffened by ribs on the outside. No bolt, no plate, no paint. The wind has rounded the
crowns and dug into the foot, and lightning has run down them and left black glass. Every shell is a few flat sheets with two sides;
only ribs and blocks are solid. Nothing is hollow that can be seen into without an inside."""
import math
from growth import Pic, jit, sheet, tone
from kit import Model
from painters import h01
from rock import Piece, cloud, lay, lit, turned, unit
from shapes import _cross, _dot

LIFT = 14                                           # as high as they cast at a time, px
RES = 32


# ---- their stuff ---------------------------------------------------------------------------------
def clay(p, n, s, inner=False, a=None, edge=9, scar=9):
    """(material, step) at a place of a shell or a block. `a` is the place along the lift, `edge` the texels to a broken edge,
    `scar` the texels to a track of lightning."""
    flat = abs(n[1]) > .8
    a = p[0] * n[2] - p[2] * n[0] if a is None else a
    t = lit(n, s) - (2.6 if inner else 0) + 2.2 * (cloud(p, 11, s) - .5) + 1.6 * (cloud(p, 2.3, s + 1) - .5) + jit(math.floor(p[0] * 5 + p[2] * 3), math.floor(p[1] * 7), s, .7)
    if scar < 1.3:
        return "kilnglass", .6 + 2.4 * (cloud(p, 2, s + 2) - .5) + (1.6 if scar < .5 else 0)
    if scar < 4.5:
        t -= 2.6 * (1 - (scar - 1.3) / 3.2)
    if flat:
        t -= .9
    else:
        r, i = p[1] % LIFT, math.floor(p[1] / LIFT)
        t += .9 * (h01(i, 5, s) - .5)
        if r < 1:                                   # the seam between two lifts
            t -= 1.9
        elif r > LIFT - 1.2:
            t += .7
        if (a + 11 * (i % 2)) % 22 < 1.3 and 6 < r < 7.4:      # where the forms were tied
            t -= 2.6
        t -= 1.5 * max(0, cloud((a / 2.6, p[1] / 22, s), 1, s + 3) - .56) * 3                  # what rain ran down
    pit = cloud(p, 6, s + 4) + .16 * max(0, 1 - p[1] / 40)
    if pit > .82 and not inner:                     # the wind has dug into it
        t -= 1.2 if pit < .87 else 2.2
    if edge < 1.2:
        t += 1.9
    elif edge < 2.2:
        t += .6
    if p[1] < 5 * (.3 + 1.2 * cloud(p, 6, s + 5)):  # sand
        return "windstone", -1.2 + 2 * (cloud(p, 2, s + 6) - .5)
    return "kiln", t


def panel(part, pts, seed, gone=None, scar=None, both=True, inside=None, out=.62, stuff=clay):
    """A flat piece of shell with these corners, from the lower left as seen from outside. `gone(p)` is above 0 where it is broken
    away, in texels from the edge of what is left; `scar(p)` tells how far lightning is. A quad, or two with its inside. If a place
    `inside` is given, the corners may come from either side."""
    if inside:
        q = _cross([pts[1][k] - pts[0][k] for k in range(3)], [pts[-1][k] - pts[0][k] for k in range(3)])
        if _dot(q, [pts[0][k] - inside[k] for k in range(3)]) < 0:
            pts = [pts[1], pts[0], pts[3], pts[2]]
    A, B, _, D = pts[0], pts[1], pts[2], pts[-1]
    n = unit(_cross([B[k] - A[k] for k in range(3)], [D[k] - A[k] for k in range(3)]))
    t = unit(_cross((0, 1, 0), n)) if abs(n[1]) < .95 else (1, 0, 0)
    u = _cross(n, t)
    d = _dot(A, n)
    flat = [(_dot(p, t), _dot(p, u)) for p in pts]
    sides = []
    for (ax, ay), (bx, by) in zip(flat, flat[1:] + flat[:1]):
        l = math.hypot(bx - ax, by - ay)
        if l > 1e-6:
            sides.append((-(by - ay) / l, (bx - ax) / l, (ax * (by - ay) - ay * (bx - ax)) / l))
    x0, y1 = math.floor(min(a for a, _ in flat) - .4), math.ceil(max(b for _, b in flat) + .4)
    w, h = math.ceil(max(a for a, _ in flat) + .4) - x0, y1 - math.floor(min(b for _, b in flat) - .4)
    got = {}
    for j in range(h):
        for i in range(w):
            a, b = x0 + i + .5, y1 - j - .5
            if min(s[0] * a + s[1] * b + s[2] for s in sides) < -out:
                continue
            p = tuple(a * t[k] + b * u[k] + d * n[k] for k in range(3))
            if p[1] < -1:
                continue
            e = -gone(p) if gone else 9
            if e > 0:
                got[i, j] = p, e
    if len(got) < 12:
        return
    i0, i1, j0, j1 = min(i for i, _ in got), max(i for i, _ in got) + 1, min(j for _, j in got), max(j for _, j in got) + 1
    part.places = getattr(part, "places", [])
    part.places += [p for (i, j), (p, _) in got.items() if i % 3 == j % 3 == 0]
    front, back = Pic(i1 - i0, j1 - j0), Pic(i1 - i0, j1 - j0)
    for (i, j), (p, e) in got.items():
        q = scar(p) if scar else 9
        front.set(i - i0, j - j0, *stuff(p, n, seed, False, x0 + i, e, q))
        back.set(i - i0, j - j0, *stuff(p, tuple(-v for v in n), seed + 50, True, x0 + i, e, q + 1))
    a, b = x0 + (i0 + i1) / 2, y1 - (j0 + j1) / 2
    sheet(part, tuple(a * t[k] + b * u[k] + d * n[k] for k in range(3)), t, u, front.w, front.h, front.paint(), back.paint(True) if both else None).raw = True


# ---- their shapes ----------------------------------------------------------------------------------
def ring(c, r, y, n, turn=0.0, tip=(0, 0)):
    """n places on a level circle, clockwise as seen from above; `tip` leans it, in px across for each px up."""
    return [(c[0] + r * math.sin(turn + math.tau * i / n) + tip[0] * y, y, c[1] - r * math.cos(turn + math.tau * i / n) + tip[1] * y) for i in range(n)]


def shell(part, c, levels, n, seed, gone=None, scar=None, turn=0.0, tip=(0, 0), both=True, sides=None, stuff=clay):
    """A tower of n sides through `levels` [(height, radius)]."""
    for k, ((y0, r0), (y1, r1)) in enumerate(zip(levels, levels[1:])):
        lo, hi = ring(c, r0, y0, n, turn, tip), ring(c, r1, y1, n, turn, tip)
        for i in sides or range(n):
            j = (i + 1) % n
            panel(part, (lo[j], lo[i], hi[i], hi[j]), seed + 13 * i + 101 * k, gone, scar, both if isinstance(both, bool) else k in both, stuff=stuff)


def broken(c, top, seed, bite=None, rough=9):
    """A crown: gone above `top`, more or less all round, and lower by `bite` (direction in degrees, width, depth)."""
    def gone(p):
        a = math.atan2(p[0] - c[0], c[1] - p[2])
        y = top + rough * (cloud((math.sin(a) * 26, 0, math.cos(a) * 26), 17, seed) - .5) * 2 + 2.4 * (cloud(p, 6, seed + 1) - .5)
        if bite:
            q = abs((math.degrees(a) - bite[0] + 180) % 360 - 180) / bite[1]
            y -= bite[2] * max(0, 1 - q * q)
        return p[1] - y
    return gone


def struck(c, at, seed, down=0, wide=1.0):
    """A track of lightning down a round thing, at `at` degrees, as far as `down`."""
    def scar(p):
        if p[1] < down:
            return 9
        r = math.hypot(p[0] - c[0], p[2] - c[1])
        a = math.radians(at) + (14 * (cloud((0, p[1], 7), 13, seed) - .5) + 5 * (cloud((3, p[1], 2), 4, seed) - .5)) / max(6, r)
        q = (math.atan2(p[0] - c[0], c[1] - p[2]) - a + math.pi) % math.tau - math.pi
        return abs(q) * r / wide
    return scar


def block(at, half, seed, yaw=0, tip=0, about=0, taper=0.0, scar=None, stuff=clay):
    """A solid thing with four sides, `half` as wide, high and deep; `taper` draws its sides in toward the top."""
    k = math.hypot(1, taper)
    planes = [((0, 1, 0), half[1]), ((0, -1, 0), half[1])] + [((x, taper, z), (half[0] if x else half[2]) / k) for x, z in ((1, 0), (-1, 0), (0, 1), (0, -1))]
    return Piece(at, turned(planes, yaw, tip, about), lambda p, n, e, up, s: tone(*stuff(p, n, s, edge=9 if e > 1.1 or cloud(p, 5, s) > .55 else 1, scar=scar(p) if scar else 9)), seed)


def solid(tiles, places, blocks):
    """What a player bumps into: for each block of the footprint, from the north-west, how high it is filled, in blocks, or [from, to]
    where one can walk under it."""
    w, h, hit = 2 * tiles[0], 2 * tiles[1], {}
    for x, y, z in places:
        hit.setdefault((math.floor(x / 16), math.floor(z / 16)), []).append(y)
    hit = {k: ys for k, ys in hit.items() if len(ys) > 5}
    for b in blocks:
        for x in range(w):
            for z in range(h):
                if abs(16 * x + 8 - b.at[0]) + abs(16 * z + 8 - b.at[2]) < 240:
                    hit.setdefault((x, z), []).extend(y for y in range(4, 260, 4) for i in (4, 12) for j in (4, 12) if b.holds((16 * x + i, y, 16 * z + j)))

    def cell(ys):
        lo, hi = math.floor(min(ys, default=0) / 8) / 2, round(max(ys, default=0) / 8) / 2
        return [lo, hi] if 2 <= lo < hi else hi
    return [[cell(hit.get((x, z), ())) for x in range(w)] for z in range(h)]


def model(name, tiles, looks, build):
    m = Model(name, tiles, "variant", overhang=True, res=RES, contact=0)

    def one(mm, v):
        p = mm.part("ruin%d" % v)
        blocks = build(p, v)
        m.solid[v] = solid(tiles, getattr(p, "places", []), blocks)
        lay(p, blocks, least=30, shows=16)
    m.variants = looks
    m.by_shape(range(looks), one)
    return m


# ---- vaults ----------------------------------------------------------------------------------------
def way(along, middle):
    """Where a place in a vault is: across it, up, and along it. `along` is the axis it runs on."""
    return (lambda a, y, l: (l, y, middle + a)) if along == "x" else (lambda a, y, l: (middle + a, y, l))


def arch(r, sink, n):
    return [(-r * math.cos(math.pi * i / n), r * math.sin(math.pi * i / n) - sink) for i in range(n + 1)]


def vault(p, at, r, sink, l0, l1, n, seed, gone=None, scar=None, only=None, end=None, stuff=clay):
    """A length of vault, two sheets to each of its n flats. `end` is its radius at l1, if it narrows."""
    a, b = arch(r, sink, n), arch(end or r, sink, n)
    for i in only or range(n):
        i, j = (i, i + 1) if a[i][1] < a[i + 1][1] else (i + 1, i)
        if max(a[i][1], a[j][1]) > 3:
            panel(p, (at(*a[i], l0), at(*b[i], l1), at(*b[j], l1), at(*a[j], l0)), seed + 7 * min(i, j), gone, scar, inside=at(0, -sink, (l0 + l1) / 2), stuff=stuff)


def length(p, q, side, wide, deep, seed, over=0.0, stuff=clay):
    """A straight piece of rib from p to q, `wide` across along the level direction `side`, `deep` the other way."""
    u, long = unit([y - x for x, y in zip(p, q)]), math.dist(p, q) / 2 + over
    w = unit(_cross(u, side))
    planes = [(tuple(s * v for v in ax), k) for ax, k in ((w, deep / 2), (u, long), (_cross(w, u), wide / 2)) for s in (1, -1)]
    return Piece(tuple((x + y) / 2 for x, y in zip(p, q)), planes, lambda p, n, e, up, s: tone(*stuff(p, n, s, edge=e if cloud(p, 6, s) > .5 else 9)), seed)


def rib(at, r, sink, l, n, seed, thick=7, wide=9, only=None, stuff=clay):
    """An arch of solid lengths round a vault."""
    a, side = arch(r, sink, n), unit([q - k for q, k in zip(at(0, 0, 1), at(0, 0, 0))])
    ends = [(at(*a[i], l), at(*a[i + 1], l), i) for i in only or range(n)]
    return [length(p, q, side, wide, thick, seed + i, thick * .3, stuff) for p, q, i in ends if max(p[1], q[1]) > 4]


# ---- what is left ----------------------------------------------------------------------------------
def small(p, v):
    """The foot of a mast, broken off low, and a length of it beside."""
    c, s, top = (30 + 3 * v, 33 - 2 * v), 3000 + 40 * v, (30, 45, 18)[v]
    shell(p, c, [(-2, 24), (top + 10, 17)], 6, s, broken(c, top, s, (80 + 100 * v, 130, 13), 4), struck(c, 200 + 60 * v, s) if v != 2 else None, .3 * v, (.06 * v, 0))
    out = [block((c[0] + 27 * math.cos(2 + 2 * v), 4, c[1] + 27 * math.sin(2 + 2 * v)), (5, 8, 10), s + 5, 30 + 50 * v, 24, 40 + 90 * v)]
    return out + ([block((48, 5, 13), (6, 6, 16), s + 6, 35, 12, 70)] if v == 2 else [])


def medium(p, v):
    """A length of a covered way, its roof just out of the sand and one end open."""
    s, r, end = 3300 + 40 * v, (30, 27, 33)[v], (70, 78, 58)[v]

    def gone(q):
        hole = 12 - math.hypot(q[0] - 30, (q[2] - 26) * .9) if v == 1 else -9          # where the roof fell in
        near = 12 - q[0] + 12 * (cloud((q[2], q[1], 3), 10, s + 3) - .5) if v == 2 else -9
        return max(q[0] - end + 20 * (cloud((q[1], q[2], 0), 12, s) - .5), hole, near)
    at = way("x", 32)
    vault(p, at, r, r * .16, 2, 94, 5, s, gone)
    return rib(at, r + 3, r * .16, 20 + 9 * v, 5, s + 60) + [block((86, 3, 20 + 12 * v), (7, 6, 5), s + 9, 20 + 60 * v, 20, 100)]


def dome(p, v):
    """The ribs of a round roof, standing in the sand like those of a whale. Between two of them the shell still hangs."""
    s, out, (cx, cz), turn = 3600 + 40 * v, [], (64, 50), 18 + 25 * v

    def at(deg, r, y):
        a = math.radians(turn + deg)
        return cx + (r + 9) * math.sin(a), y, cz - (r - 3) * math.cos(a)
    whole, mid = ((0, 60, 180), (0, 60, 240), (60, 120, 300))[v], 0
    for i in range(6):
        d, top = 60 * i, 34 + 10 * h01(s, i, 1)
        if i == (4, 3, 0)[v]:                       # gone, but for what lies inside
            out.append(length(at(d + 10, 26, 4), at(d + 150, 14, 7), (0, 1, 0), 8, 12, s + i))
            continue
        a = math.radians(turn + d)
        side = math.cos(a), 0, math.sin(a)
        if d in whole:
            out += [length(at(d, 47, -4), at(d, 41, 36), side, 12, 8, s + i, 1.5), length(at(d, 41, 36), at(d, 22, 63), side, 12, 8, s + i + 10, 1)]
        else:
            out.append(length(at(d, 47, -4), at(d, 47 - top * .15, top - 6), side, 12, 8, s + i))
    a, b = whole[0], whole[1]

    def gone(q):
        return q[1] - 58 + 26 * (cloud(q, 12, s + 3) - .5)
    for (r0, y0), (r1, y1) in (((46, -2), (40, 36)), ((40, 36), (21, 63))):
        panel(p, (at(a, r0, y0), at(b, r0, y0), at(b, r1, y1), at(a, r1, y1)), s + 30 + y1, gone, inside=(cx, 0, cz))
    return out


def ear(p, v):
    """A dish that stands on edge and listens: a shell bent both ways, on two buttresses, one corner fallen."""
    s, w, foot = 3900 + 40 * v, 27, 66
    cols = [(-1.62 * w, 26), (-.62 * w, 9), (.62 * w, 9), (1.62 * w, 26)]              # across, and how far forward (to the north)
    rows = [(-2, 14), (38, 0), (92, 17)]
    fall = 1 if v % 2 else -1

    def gone(q):
        x = (q[0] - 64) * fall
        return max(q[1] - 88 + 9 * (cloud(q, 12, s) - .5), (x * .9 + q[1] - 96) * .75 + 14 * (cloud(q, 9, s + 1) - .5) if v < 2 else (abs(x) + q[1] - 104) * .7 + 12 * (cloud(q, 9, s + 1) - .5))
    for i in range(3):
        for (y0, f0), (y1, f1) in zip(rows, rows[1:]):
            (x0, g0), (x1, g1) = cols[i], cols[i + 1]
            pts = [(64 + x0, y0, foot - f0 - g0), (64 + x1, y0, foot - f0 - g1), (64 + x1, y1, foot - f1 - g1), (64 + x0, y1, foot - f1 - g0)]
            panel(p, pts, s + 5 * i + (y0 > 0), gone, struck((64, 200), 6, s, 0, 1.4) if i == 1 else None, inside=(64, 45, -60))
    return [block((64 + x, 26, foot + 7), (4.5, 29, 15), s + 11 + k, 0, 7, 180, .22) for k, x in enumerate((-.66 * w, .66 * w))] + [block((64 - 44 * fall, 5, 24), (15, 4, 9), s + 13, 30, 15, 200)]


def cooler(p, v):
    """A great tower drawn in at the waist, one side of it down."""
    c, s, n = (96, 80), 4200 + 40 * v, 9
    gone = broken(c, (146, 118)[v], s, ((150, 235)[v], 62, 96), 16)
    shell(p, c, [(-2, 82), (52, 60), (104, 53), (156, 58)], n, s, gone, struck(c, 20 + 250 * v, s), .1 * v)
    out = []
    for i in (0, 2, 5, 7) if v == 0 else (1, 3, 6, 8):                      # the ribs that held it
        a = .1 * v + math.tau * (i + .5) / n
        x, z = c[0] + 78 * math.sin(a), c[1] - 78 * math.cos(a)
        out.append(block((x, 21, z), (5, 25, 14), s + i, 90 - math.degrees(a), 22, math.degrees(a) + 90, .10))
    a = math.radians((150, 235)[v])
    for k in range(2):
        out.append(block((c[0] + (62 + 14 * k) * math.sin(a + .5 * k - .2), 5, c[1] - (62 + 14 * k) * math.cos(a + .5 * k - .2)), (17 - 5 * k, 5, 11), s + 30 + k, 70 * k + 20, 16, 130 * k))
    return out


def collar(p, c, y, r, n, seed, turn=0.0, tip=(0, 0), wide=6, scar=None):
    shell(p, c, [(y, r), (y + wide * .9, r + wide), (y + wide * 1.8, r)], n, seed, None, scar, turn, tip, False)


def stack(p, v):
    """The tallest: a flue on splayed fins, with collars; its head is broken and black."""
    c, s, n, top = (112, 96), 4500 + 40 * v, 8, (226, 176)[v]
    hit = struck(c, 100 + 150 * v, s, 0, 1.2)
    shell(p, c, [(-2, 58), (54, 40), (134, 31), (top + 16, 34)], n, s, broken(c, top, s, (250 + 60 * v, 70, 46), 14), hit, 0, (0, 0), (2,))
    collar(p, c, 126, 32, n, s + 40, scar=hit)
    collar(p, c, 50, 41, n, s + 60, scar=hit)
    out = []
    for i in range(4):
        a = math.tau * (i + .5) / 4
        r = 62
        high = 40 if i != 1 + v else 17
        out.append(block((c[0] + r * math.sin(a), high - 6, c[1] - r * math.cos(a)), (6, high + 2, 26), s + 70 + i, -math.degrees(a), 24 if high > 20 else 6, math.degrees(a) + 90, .12))
    return out + [block((c[0] + 78, 7, c[1] + 26), (24, 7, 13), s + 80, 25, 14, 20)]


def hall(p, v):
    """A long vault with ribs, its middle fallen in: a roof for things as big as ships."""
    s, r, at = 4800 + 40 * v, 112, way("x", 128)
    sink = 14

    def torn(l, sign):
        return lambda q: sign * (q[0] - l) + 40 * (cloud((q[1], q[2], 0), 26, s + (sign > 0)) - .5) + 12 * (cloud(q, 6, s) - .5) - .22 * max(0, 60 - q[1])
    first, second = torn(236, 1), torn(318, -1)
    vault(p, at, r, sink, 14, 262, 6, s, lambda q: max(first(q), 15 - math.hypot(q[0] - 96, q[2] - 78)), struck((128, 128), 60, s, 0, 1.6))
    vault(p, at, r, sink, 290, 434, 6, s + 40, second)
    out = []
    for k, l in enumerate((22, 124, 218, 340, 428)):
        out += rib(at, r + 4, sink, l, 6, s + 100 + 10 * k, 12, 14, only=(0, 1, 4, 5) if k == 2 else None)
    return out + [block((276, 6, 96), (26, 6, 17), s + 90, 20, 14, 60), block((262, 5, 168), (17, 5, 24), s + 91, -35, 12, 150)]


def mast(p, v):
    """A hollow needle that lightning still finds: it is glass from the head down."""
    c, s, n, tip = (48, 48), 5100 + 40 * v, 5, (.035 - .06 * v, .02)
    high = (186, 158)[v]

    def scar(q):
        return min(struck(c, 40 + 90 * v, s, 0, 1.3)(q), struck(c, 230, s + 3, 40, 1.2)(q), high - 22 - q[1] + 16 * (cloud(q, 7, s) - .5) if q[1] > high - 60 else 9, 9)

    def hit(q):
        return max(0, scar(q))
    shell(p, c, [(-2, 21), (46, 11), (high - 30, 7), (high, 3.4)], n, s, None, hit, 0, tip, False)
    collar(p, c, 58, 10.5, n, s + 30, 0, tip, 5, hit)
    collar(p, c, high * .64, 8.5, n, s + 40, 0, tip, 5, hit)
    out = []
    for i in range(3):
        a = math.tau * (i + .25) / 3
        out.append(block((c[0] + 22 * math.sin(a), 13, c[1] - 22 * math.cos(a)), (3.5, 19, 13), s + 50 + i, -math.degrees(a), 26, math.degrees(a) + 90, .1))
    return out


def crown(p, v):
    """The head of a great tower, sunk to its rim."""
    c, s = (80, 64), 5400
    shell(p, c, [(-2, 57), (34, 61)], 9, s, broken(c, 22, s, (120, 70, 18), 12), struck(c, 20, s), .1, (.05, .03))
    return [block((66, 4, 58), (15, 5, 9), s + 9, 25, 16, 40)]


def stub(p, v):
    """The head of a mast that went down on end."""
    c, s = (30, 33), 5500
    shell(p, c, [(-2, 11), (64, 7)], 5, s, broken(c, 56, s, None, 6), struck(c, 100, s, 0, 1.2), 0, (.14, -.05))
    collar(p, c, 26, 10.5, 5, s + 30, 0, (.14, -.05), 5)
    return []


RUINS = {"fulgoran-ruin-small": (small, (2, 2), 3), "fulgoran-ruin-medium": (medium, (3, 2), 3), "fulgoran-ruin-stonehenge": (dome, (4, 3), 3), "fulgoran-ruin-big": (ear, (4, 3), 3),
         "fulgoran-ruin-huge": (cooler, (6, 5), 2), "fulgoran-ruin-colossal": (stack, (7, 6), 2), "fulgoran-ruin-vault": (hall, (14, 8), 1), "fulgoran-ruin-attractor": (mast, (3, 3), 2),
         "fulgora-sunk-ruin-big": (crown, (5, 4), 1), "fulgora-sunk-ruin-medium-tall": (stub, (2, 2), 1)}
MODELS = {k: (lambda k=k, f=f, t=t, n=n: model(k, t, n, f)) for k, (f, t, n) in RUINS.items()}
