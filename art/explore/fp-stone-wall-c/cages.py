"""Wall C: quarry stone in steel-bar crates. Two courses, joints broken by half
a tile, and a row of bigger blocks lying loose on top.

Everything is painted by place in the tile (period 32), so any two tiles meet.
Where two neighbours are walls the corner between them is filled, so a doubled
wall is solid. The cage is one cut-out sheet standing clear of the stone."""
import math
from kit import Model
from kit.model import DIRS
from kit.paint import Paint
from palette import PALETTE, make
from painters import T, h01, noise

EARTH = {"quarry": "#66686a", "lichen": "#74765a"}
PALETTE.ramps.update({k: make(earth=EARTH).ramps[k] for k in EARTH})     # the painters look tones up there
S = "quarry"
MID, TOP = 9, 18                  # top of the lower and of the upper crate
BODY, BULGE, CAGE = 3, 2, 1       # how far in from the tile edge each layer stands
BIT = {"north": 1, "east": 2, "south": 4, "west": 8}
SHIFT = {"south": 0, "north": 13, "east": 7, "west": 21}

# the packed stones of one face: middles (along, up), repeating every 32
LOW = [(4, 5), (13.5, 3), (15, 8.5), (23, 5.5), (30.5, 2)]
HIGH = [(6, 14), (15, 12), (17, 17.5), (24.5, 13.5), (31.5, 16)]


def placed(lo, hi, d, tone):
    """Paint a face by place: tone(along, up, i, j, w, h) -> texel."""
    _, ua, us, va, vs = DIRS[d]

    def fn(f):
        for j in range(f.h):
            for i in range(f.w):
                a = lo[ua] + i if us > 0 else hi[ua] - 1 - i
                b = lo[va] + j if vs > 0 else hi[va] - 1 - j
                t = tone(a, b, i, j, f.w, f.h)
                if t:
                    f.set(i, j, t)
    return Paint(fn)


def pack(side):
    def tone(a, y, *_):
        a = (a + SHIFT[side]) % 32
        near = []
        for k, (p, q) in enumerate(LOW if y < MID else HIGH):
            for w in (-32, 0, 32):
                dx, dy = a + .5 - p - w, y + .5 - q
                near.append((math.hypot(dx * .8, dy), k, dx, dy))
        near.sort()
        (r, k, dx, dy), e = near[0], near[1][0]
        k += 0 if y < MID else 9
        if e - r < .95:
            return T(S, -2.7)                       # the dark between stones
        v = 1.3 * (h01(k, 3, 8) - .5)
        lean = dy * .9 - dx * (.7 if h01(k, 5) > .5 else -.5)
        v += .9 if lean > 1.2 else -.9 if lean < -1.8 else 0
        m = TOP if y >= MID else MID                 # rust runs down from the bars
        if m - 1 - 5 * h01(a, m, 62) < y < m - 1 and h01(a // 2, m, 61) > .8:
            return T("rust", v - .2)
        return weather(a, y, v + .35)
    return tone


def weather(a, y, v):
    if y < 1 + 3 * noise(a, 0, 5, 51):
        return T("dirt", v - .6)
    if noise(a, y, 5, 23) > .84:
        return T("lichen", v)
    return T(S, v - max(0, 5 - y) * .15)


def rock(seed, d, cross=(), base=0.0, dust=True):
    """One dressed-by-dynamite face: three flat planes, a lit arris. `cross` names the
    axes (0 or 2) on which this block runs on into the next tile."""
    _, ua, _, va, _ = DIRS[d]

    def tone(a, b, i, j, w, h):
        edge_a = a in (0, 31) and ua in cross
        edge_b = b in (0, 31) and va in cross
        A, B = (a + 16) % 32 if ua in cross else a, (b + 16) % 32 if va in cross else b
        k = min(range(5), key=lambda q: math.hypot(A - 32 * h01(q, seed, 1 + ua) * .75 - 4, (B - 32 * h01(q, seed, 5 + va) * .75 - 4) * (1 if d == "up" else 2)))
        v = base + 1.7 * (h01(k, seed, 9) - .5) + .3 * (noise(A, B, 3, seed) - .5)
        rim = (i in (0, w - 1) and not edge_a) or (j in (0, h - 1) and not edge_b)
        if d == "up":
            if rim:
                v += .8
            if noise(A, B, 6, seed + 40) > .8:
                return T("lichen", v)
            if dust and noise(A, B, 5, seed + 70) > .78:
                return T("concrete", v + .3)
        else:
            if j == 0:
                v += .7
            if i in (0, w - 1) and not edge_a:
                v -= .6
            if j >= h - 2:
                v -= .9
        return T(S, v)
    return tone


def bars(side, j0, j1):
    """The crates' front: flat-bar frames, round bars, lifting rings. All else is cut away."""
    def steel(a, y, v):
        r = noise(a + SHIFT[side], y, 5, 31)
        return T("rust", v + .2) if r > .56 else T("iron", v + 1.1)

    def tone(a, y, *_):
        end = (j0 == 0 and a in (CAGE, CAGE + 1)) or (j1 == 0 and a in (31 - CAGE, 30 - CAGE))
        if y >= TOP:                                # lifting rings on the lid frame
            for c in (7, 23):
                if (y == TOP and a in (c, c + 3)) or (y == TOP + 1 and a in (c, c + 3)) or (y == TOP + 2 and a in (c + 1, c + 2)):
                    return T("iron", 2.2 if y == TOP + 2 else 1.4)
            return None
        if y == TOP - 1 or y == MID - 1:
            return steel(a, y, 1.3)
        if y == MID or y == 0:
            return steel(a, y, -.2)
        if end:
            return steel(a, y, .9 if a in (CAGE, 31 - CAGE) else -.1)
        if y < MID:
            return steel(a, y, .8 if a == 0 else -.2) if a in (0, 31) else steel(a, y, .4) if a in (8, 16, 24) else None
        return steel(a, y, .8 if a == 16 else -.2) if a in (15, 16) else steel(a, y, .4) if a in (0, 7, 24) else None
    return tone


def raw(b):
    b.raw = b.plain = True
    b.facet = "lrtb"
    return b


def put(p, lo, hi, tones, rot=None, solid=False):
    """A box with only the faces named in `tones` {dir: tone function}."""
    return raw(p.box(lo, hi, None, only=tuple(tones), solid=solid, rot=rot, **{d: placed(lo, hi, d, t) for d, t in tones.items()}))


def flank(p, side, j0, j1):
    """One free side of a tile. j0, j1: is the wall joined at its low and high end?"""
    ns = side in ("north", "south")
    far = side in ("south", "east")

    def at(inset, depth, a0, a1, y0, y1):
        n0, n1 = (32 - inset - depth, 32 - inset) if far else (inset, inset + depth)
        return ((a0, y0, n0), (a1, y1, n1)) if ns else ((n0, y0, a0), (n1, y1, a1))
    b0, b1 = 0 if j0 else BODY, 32 if j1 else 32 - BODY
    c0, c1 = 0 if j0 else CAGE, 32 if j1 else 32 - CAGE
    put(p, *at(BODY, 1, b0, b1, 0, TOP + 1), {side: pack(side)})
    put(p, *at(CAGE, 1, c0, c1, 0, TOP + 3), {side: bars(side, j0, j1)})
    put(p, *at(CAGE, BODY - CAGE, c0, c1, TOP - 1, TOP), {"up": lambda a, b, *_: T("iron", 1.6 + noise(a, b, 4, 3)) if noise(a, b, 5, 37) < .55 else T("rust", 1.4)})
    # two stones that lean out against the bars
    ends = ("west", "east") if ns else ("north", "south")
    k = SHIFT[side]
    for n, (a, y, w, h, t) in enumerate(((6, 1, 8, 6, 9), (18, 10, 9, 6, -8)) if k % 2 == 0 or side == "north" else ((18, 1, 9, 6, -8), (6, 10, 8, 6, 10))):
        lo, hi = at(BULGE, 3, a, a + w, y, y + h)
        c = [(q + r) / 2 for q, r in zip(lo, hi)]
        put(p, lo, hi, {side: rock(k + n, side, base=.3), "up": rock(k + n + 3, "up", base=.2, dust=False),
                        **{e: rock(k + n + 5, e, base=-.4) for e in ends}}, rot=("z" if ns else "x", t, c))


def tile(m, code):
    p = m.part("t")
    N, E, S_, W = (bool(code & b) for b in (1, 2, 4, 8))
    J = {"north": N, "east": E, "south": S_, "west": W}
    for side in ("north", "south"):
        if not J[side]:
            flank(p, side, W, E)
    for side in ("west", "east"):
        if not J[side]:
            flank(p, side, N, S_)
    # the bed the big blocks lie on
    x0, x1, z0, z1 = (0 if W else BODY), (32 if E else 32 - BODY), (0 if N else BODY), (32 if S_ else 32 - BODY)
    put(p, (x0, 0, z0), (x1, TOP + 1, z1), {"up": lambda a, b, *_: T(S, -2.6 + (h01(a, b, 4) > .7))})
    I, C = 3, 7                                     # the caps' inset, and how far an edge block runs in
    for a, b, cx, cz, dx, dz in ((N, W, 0, 0, "west", "north"), (N, E, 25, 0, "east", "north"), (S_, W, 0, 25, "west", "south"), (S_, E, 25, 25, "east", "south")):
        if a and b:                                 # an inner corner, or the middle of a doubled wall
            X, Z = (0 if cx == 0 else 28), (0 if cz == 0 else 28)
            post = lambda a, y, *_: T("iron", 1 + noise(a, y, 3, 2)) if noise(a, y, 5, 33) < .5 else T("rust", .8)      # noqa: E731
            put(p, (X, 0, Z), (X + 4, TOP, Z + 4), {dx: post, dz: post})
            put(p, (cx, TOP, cz), (cx + 7, 23, cz + 7), {d: rock(31, d, (0, 2), .2) for d in ("up", "north", "south", "east", "west")})
    x0, x1, z0, z1 = (C if W else I), (32 - C if E else 32 - I), (C if N else I), (32 - C if S_ else 32 - I)
    ACROSS = ("up", "north", "south")
    for on, lo, hi, inner in ((W, 0, C, "east"), (E, 32 - C, 32, "west")):
        if on:                                      # two blocks lie across the joint, leaning away from each other
            for a, b, h, t, s in ((z0, 14, 24, -6, 11), (15, z1, 22, 7, 12)):
                put(p, (lo, TOP - 1, a), (hi, h, b), {d: rock(s, d, (0,), .1) for d in (*ACROSS, *([inner] if code != 15 else []))}, rot=("x", t, (16, 20, (a + b) / 2)))
    for on, lo, hi, inner in ((N, 0, C, "south"), (S_, 32 - C, 32, "north")):
        if on:
            for a, b, h, t, s in ((x0, 17, 22, 7, 13), (18, x1, 24, -6, 14)):
                put(p, (a, TOP - 1, lo), (b, h, hi), {d: rock(s, d, (2,), .1) for d in ("up", "east", "west", *([inner] if code != 15 else []))}, rot=("z", t, ((a + b) / 2, 20, 16)))
    # the middle: two great blocks, set down askew
    ALL = ("up", "north", "south", "east", "west")
    if (E or W) and not (N and S_):
        put(p, (x0, TOP - 1, z0), (16, 23, z1), {d: rock(21, d, (), .4) for d in ALL}, rot=((.5, 1, .9), 6, (11, 20, 16)))
        put(p, (18, TOP - 1, z0), (x1, 22, z1), {d: rock(22, d, (), -.3) for d in ALL}, rot=((.5, -1, -.4), 6, (21, 20, 16)))
    else:
        put(p, (x0, TOP - 1, z0), (x1, 23, 14), {d: rock(23, d, (), .4) for d in ALL}, rot=((-.9, 1, .4), 6, (16, 20, 10)))
        put(p, (x0, TOP - 1, 16), (x1, 22, z1), {d: rock(24, d, (), -.3) for d in ALL}, rot=((.3, -1, .5), 6, (16, 20, 21)))


def models():
    m = Model("stone-wall", (1, 1), "pipe", res=32, contact=0)
    m.by_shape(range(16), tile)
    return [m]
