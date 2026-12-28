"""Cliffs: the ground's own stone broken open, high on one side.

A cliff goes from one side of its cell to another, 4 by 4 tiles, and the low ground lies to the right of the way it
goes. Six shapes serve all twenty orientations, for a cell is turned by quarters. Every piece ends in the same place on
the side of its cell, and the block that stands on that seam belongs to the piece that arrives there, so there is no
joint to be seen. `solid` tells what a player bumps into, worked out from the stone itself."""
import math
from kit import Model
from painters import h01
from rock import Piece, boulder, lay, prism, stone_look, turned

RIM = 6                                             # the piece of a crater's rim, which has no other shape
SEAM = 22.6                                         # half as wide as the column on a seam
C = 64                                              # the middle of the cell, px
SHAPES = ("straight", "turning left", "turning right", "beginning", "ending", "alone")
LOOKS = {0: 2}                                      # how many drawings; one of the others


def path(shape, s, off):
    """A place on the way, s from 0 to 1 along it and `off` px toward the low side: x, z from the cell's middle, and the
    direction of the way there, in degrees, 0 to the east and 90 to the south."""
    if s < 0 or s > 1:                              # straight on into the next cell
        x, z, a = path(shape, min(1, max(0, s)), off)
        d = (s - min(1, max(0, s))) * length(shape, off)
        return x + d * math.cos(math.radians(a)), z + d * math.sin(math.radians(a)), a
    if shape == 1:                                  # from the west to the north: the low side is outside
        a, r = math.pi / 2 * (1 - s), C + off
        return -C + r * math.cos(a), -C + r * math.sin(a), -90 * s
    if shape == 2:                                  # from the west to the south: the low side is inside
        a, r = -math.pi / 2 * (1 - s), C - off
        return -C + r * math.cos(a), C + r * math.sin(a), 90 * s
    if shape == RIM:                                # part of a ring 14 tiles across; the low side is inside
        a, r = 80 / 224 * 2.05 * (s - .5), 214 - off
        return r * math.sin(a), 214 - r * math.cos(a), math.degrees(a)
    lo, hi = {0: (-C, C), 3: (-8, C), 4: (-C, 8), 5: (-26, 26)}[shape]
    return lo + (hi - lo) * s, off, 0


def length(shape, off):
    return {0: 128, 1: math.pi / 2 * (C + off), 2: math.pi / 2 * (C - off), 3: 72, 4: 72, 5: 52, RIM: 158 - .73 * off}[shape]


def row(shape, off, gap, shift):
    """Places along the way about `gap` apart. With `shift` 1 the last stands on the seam, which the next piece leaves free."""
    n = max(1, round(length(shape, off) / gap))
    first = 0 if shift == 1 and shape in (3, 5, RIM) else 1
    return [((i - 1 + shift) / n, i) for i in range(first, n + 1)]


def tall(shape, s):
    """Cliffs run out into the ground at a loose end."""
    down = {3: 1 - s, 4: s, 5: abs(2 * s - 1), RIM: abs(2 * s - 1) ** 2 * .5}.get(shape, 0)
    return 1 - .72 * max(0, down - .25) / .75


def strewn(shape, seed):
    """What came down, here and there and of any size, mostly on the low side: (place along the way, off it, radius)."""
    for i in range(2 if shape < 3 else 1):
        s, r = (i + .9 * h01(seed, i, 45)) / 2, 7 + 11 * h01(seed, i, 46) ** 2
        yield s, (27 + r + 10 * h01(seed, i, 47)) * (1 if h01(seed, i, 48) < .75 else -1.05), r


# ---- two kinds of stone ----------------------------------------------------------------------------
def columns(look, high):
    """Basalt: what cools slowly splits into columns. A front rank, a lower one behind, stumps where others stood."""
    def build(shape, v):
        big, small, seed = [], [], 2000 + 100 * shape + 37 * v

        def stand(s, off, i, r, top, k, loose=False, fixed=False):
            x, z, a = path(shape, s, off)
            seed_ = 99 if fixed else seed + 13 * i + k
            return Piece((C + x, 0, C + z), turned(prism(r, top, 4, seed_, 5 if loose else 6, .16, .14, None if loose else math.radians(a)), 0, 3, a - 90), look, seed_)      # they lean to the high side
        def half(off, gap):                         # packed as they grew, side to side
            return length(shape, off) / max(1, round(length(shape, off) / gap)) / 2 + 1.2
        for s, i in row(shape, 13, 40, 1):
            if s > .99 and shape in (0, 1, 2, 3):   # on the seam all are alike, so that the next piece knows what it stands against
                big.append(stand(s, 13, 0, SEAM, high * .97, 1, fixed=True))
            else:
                big.append(stand(s, 13, i, half(13, 40), high * (.84 + .28 * h01(seed, i, 71)) * tall(shape, s), 1))
        for s, i in row(shape, -20, 43, .5):
            big.append(stand(s, -20, i, half(-20, 43), high * (.5 + .3 * h01(seed, i, 72)) * tall(shape, s), 5))
        beyond = []                                 # what surely stands in the cells before and after, and hides what faces it
        front, back = (1 / max(1, round(length(shape, off) / gap)) for off, gap in ((13, 40), (-20, 43)))
        if shape in (0, 1, 2, 4):
            beyond += [stand(0, 13, 0, SEAM, high * .97, 1, fixed=True), stand(-back / 2, -20, 90, half(-20, 43), high * .5, 5)]
        if shape in (0, 1, 2, 3):
            beyond += [stand(1 + front, 13, 91, half(13, 40), high * .84, 1), stand(1 + back / 2, -20, 92, half(-20, 43), high * .5, 5)]
        for i, (s, off, r) in enumerate(strewn(shape, seed)):
            small.append(stand(s, off, i, r, r * (.35 + .9 * h01(seed, i, 49)), 9, True))
        far = []
        for s, i in row(shape, 2, 42, 1):
            x, z, a = path(shape, s, 0)
            far.append(Piece((C + x, 0, C + z), prism(26, high * (.8 + .22 * h01(seed, i, 71)) * tall(shape, s), 4, seed + i, 5, .1, .1), look, seed + i))
        return big, small, far, beyond
    return build


def beds(look, high):
    """Stone in layers, split along its joints: a lower course, one set back on it, and blocks that came down."""
    def build(shape, v):
        big, small, seed = [], [], 3000 + 100 * shape + 37 * v

        def block(s, off, i, y0, y1, along, deep, k, tip=3, **kw):
            x, z, a = path(shape, s, off + 5 * (h01(seed, i, k + 1) - .5) * (s < .99))
            planes = boulder(along, (y1 - y0) / 2, deep, seed + 13 * i + k, 4, .13, 2, .12, turn=.12 * (h01(seed, i, k) - .5), **kw)
            return Piece((C + x, (y0 + y1) / 2, C + z), turned(planes, -a, tip, 360 * h01(seed, i, k + 3)), look, seed + 13 * i + k)
        for s, i in row(shape, 10, 42, 1):
            big.append(block(s, 10, i, -6, high * (.52 + .16 * h01(seed, i, 71)) * tall(shape, s), 25, 21, 1))
        for s, i in row(shape, -6, 42, .5):
            t = tall(shape, s)
            big.append(block(s, -6, i, high * .2 * t, high * (.88 + .22 * h01(seed, i, 72)) * t, 25, 17, 4))
        for s, i in row(shape, -30, 46, .8):
            big.append(block(s, -30, i, -6, high * (.26 + .2 * h01(seed, i, 73)) * tall(shape, s), 22, 15, 7, 7))
        for i, (s, off, r) in enumerate(strewn(shape, seed)):
            small.append(block(s, off, i, -4, r * (.5 + .7 * h01(seed, i, 74)), r * 1.15, r * .9, 10, 15))
        far = []
        for s, i in row(shape, 2, 64, 1):
            far.append(block(s, 0, i, -6, high * (.8 + .2 * h01(seed, i, 71)) * tall(shape, s), 38, 27, 1))
        return big, small, far, []
    return build


def codes(key):
    if key == "crater-cliff":
        return [RIM, RIM + 8]
    return [s + 8 * v for v in range(2) for s in range(6) if v < LOOKS.get(s, 1)]


_DONE = {}


def pieces(key, code):
    if (key, code) not in _DONE:
        _DONE[key, code] = KINDS[key](code % 8, code // 8)
    return _DONE[key, code]


def cliff(key):
    m = Model(key, (4, 4), "cliff", overhang=True, res=32, contact=0)

    def one(mm, code):
        big, small, far, beyond = pieces(key, code)
        for name, what, lod, among in (("rock", big, "near", beyond), ("stumps", small, "near", big), ("far", far, "far", ())):
            p = mm.part("%s%d" % (name, code))
            p.lod = lod
            lay(p, what, among=among, least=70, shows=30)
    m.by_shape(codes(key), one)
    m.solid = solid(key)
    return m


def solid(key):
    """{code: rows of heights}, one for each block of the cell from the north-west, in blocks: what a player stands on and
    bumps into. A player can jump one and a quarter: so nothing on the way is lower than two blocks, and nothing beside it
    is one block high, for that would be a stair. The rim of a crater also stands askew: its code + 16 is it turned by an eighth,
    and its rows are twelve, for it reaches out of the cell."""
    out = {}
    for code in codes(key):
        big, small, *_ = pieces(key, code)
        for askew in (0, 1) if code % 8 == RIM else (0,):
            n, q = (12, math.radians(45 * askew)) if code % 8 == RIM else (8, 0)

            def tall_at(x, z):
                x, z = x * math.cos(q) + z * math.sin(q) + C, z * math.cos(q) - x * math.sin(q) + C
                return max((y for y in range(0, 96, 4) if any(p.holds((x, y, z)) for p in (*big, *small))), default=-4) + 4
            rows = []
            for j in range(n):
                line = []
                for i in range(n):                  # at least half the block is stone
                    h = sorted(tall_at(16 * i + a - 8 * n, 16 * j + b - 8 * n) for a in (3, 8, 13) for b in (3, 8, 13))[4]
                    line.append(0 if h < 6 else .5 if h < 20 else max(2, round(h / 16)))
                rows.append(line)
            for s in range(0, 61):                  # and the way is closed from end to end
                x, z, _ = path(code % 8, s / 60, 2)
                x, z = x * math.cos(q) - z * math.sin(q), x * math.sin(q) + z * math.cos(q)
                i, j = (max(0, min(n - 1, int((v + 8 * n) // 16))) for v in (x, z))
                rows[j][i] = max(rows[j][i], 2)
            out[code + 16 * askew] = rows
    return out


KINDS = {
    "cliff-vulcanus": columns(stone_look("lavastone", 4, cracks=.03, edge=1.7, k=.7), 62),
    "crater-cliff": columns(stone_look("cinder", 5, cracks=.05, edge=1.6, k=1.1, bed="lavastone", beds=11, slope=(.3, .2)), 48),
    "cliff": beds(stone_look("greystone", 6, beds=13, cracks=.03, cover=("turf", .42), foot=("greystone", 3), slope=(.05, .03)), 58),
    "cliff-gleba": beds(stone_look("shale", 6, beds=6, cracks=.03, cover=("clover", .62), foot=("clover", 4), slope=(.12, .05), k=.4), 58),
    "cliff-fulgora": beds(stone_look("windstone", 7, beds=5, bed="ashstone", cracks=.015, slope=(.10, .04), k=.1), 62)}
MODELS = {k: (lambda k=k: cliff(k)) for k in KINDS}
