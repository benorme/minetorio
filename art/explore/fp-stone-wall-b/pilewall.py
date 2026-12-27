"""Wall: two rows of interlocking steel sheet piles, tied by a welded channel
cap and packed with spoil, a kicker channel bolted along the foot.

Each open side of a tile is one skin. Its corrugation is two waves to a tile,
even about the tile's middle, so it is always at the same place at a joint: a
trough, with the piles' clutch down the middle of it. A skin that stops at a
free corner stops on a full pan, and the two pans meeting there are the corner
pile. Where two joined sides meet, the angle between them is a box pile out to the
tile's corner: an inside corner post when alone, solid deck when walls are doubled."""
import math
import painters
from kit import Model
from kit.model import DIRS
from kit.paint import Paint
from painters import T, h01

painters._pour = lambda *a: 0            # finish() draws precast joints on anything called stone-wall; this is steel

TOP, PILE, BAND, FOOT = 25, 22, 4, 3      # cap, pile heads, depth of the cap, kicker: a player (29) sees over it
PAN, TROUGH, CAP, KICK = 5, 10, 8, 4     # how far in from the tile's edge each stands
PANS, WIDE = (5, 21), 6                  # where the two pans begin, and their width
RAKE = math.degrees(math.atan2(TROUGH - PAN, 3))         # a flank runs 3 along for 5 in
BIT = {"north": 1, "east": 2, "south": 4, "west": 8}
ENDS = {"north": ("west", "east"), "south": ("west", "east"), "east": ("north", "south"), "west": ("north", "south")}
SEED = {"north": 3, "east": 11, "south": 23, "west": 37}
PILES = CHANNEL = "char"


# ---- paint, by place in the tile --------------------------------------------------
def placed(lo, hi, d, fn):
    """A painter that asks fn(x, y, z) for each texel."""
    n, ua, us, va, vs = DIRS[d]

    def draw(f):
        p = list(lo)
        for j in range(f.h):
            p[va] = lo[va] + j if vs > 0 else hi[va] - 1 - j
            for i in range(f.w):
                p[ua] = lo[ua] + i if us > 0 else hi[ua] - 1 - i
                f.set(i, j, fn(*p))
    return Paint(draw)


def streak(a, y, s, top=PILE, often=.72):
    """Rust from the cap: narrow, long, thinning as it falls."""
    c = h01(a, s, 41)
    if c < often:
        return None
    n = 4 + 14 * h01(a, s, 42)
    k = (top - 1 - y) / n
    return ("rust", 2.9 - 1.3 * k) if k < 1 and h01(a, y // 2, s + 7) > k * k else None


def pan(side):
    s = SEED[side]

    def fn(a, y):
        i = a - PANS[a >= 16]                       # 0 to 5 across the pan
        if 17 <= y < 19 and i in (2, 3):            # lifting hole
            return T("ink", 0)
        if y == 16 and i in (2, 3):
            return T(PILES, 3)
        q = streak(a, y, s)
        if q:
            return q
        k = 1.7 + (.8 if i == 0 else -.4 if i == 5 else 0)
        cx, cy = (24, 10) if s % 2 and s != 11 else (8, 9)     # one dent a side
        r = math.hypot((a - cx) / 3, (y - cy) / 3.2)
        if r < 1:
            k += (1.5 * (cy - y) / 3.2 - .5) * (1 - r * .5)
        return T(PILES, k)
    return fn


def trough(side):
    s = SEED[side] + 5

    def fn(a, y):
        if a % 16 == 0:
            return T(PILES, -1.4)                 # the clutch between two piles
        if a % 16 == 15:
            return T(PILES, 2.3)
        return streak(a, y, s, often=.6) or T(PILES, 2.3)
    return fn


def flank(side):
    s = SEED[side] + 9

    def fn(o, y, a):
        return streak(o + a, y, s, often=.75) or T(PILES, 2.6 - .1 * o)
    return fn


def channel(y0, y1, s, pitch=8, m=CHANNEL):
    """The web of a channel on its side: two lit flanges, bolts between."""
    def fn(a, y):
        if y == y1 - 1:
            return T(m, 2.9)
        if y == y0:
            return T(m, 0)
        if a % pitch == pitch // 2 and y == (y0 + y1) // 2:
            return T("steel", .6)
        if a % pitch == pitch // 2 and y == (y0 + y1) // 2 - 1:
            return T("rust", 0)
        return T(m, 1.2)
    return fn


def region(c):
    """Is (x, z) under the cap? Past a joined edge the next wall carries on."""
    n, e, s, w = (bool(c & b) for b in (1, 2, 4, 8))

    def on(x, z):
        x, z = 0 if x < 0 and w else 31 if x > 31 and e else x, 0 if z < 0 and n else 31 if z > 31 and s else z
        if not (0 <= x < 32 and 0 <= z < 32):
            return False
        a = -1 if x < CAP else 1 if x >= 32 - CAP else 0
        b = -1 if z < CAP else 1 if z >= 32 - CAP else 0
        return (a == 0 or (w if a < 0 else e)) and (b == 0 or (n if b < 0 else s))
    return on


def deck(c):
    on = region(c)

    def fn(x, y, z):
        e = next((r for r in range(1, 6) if not all(on(x + i * r, z + j * r) for i in (-1, 0, 1) for j in (-1, 0, 1))), 6) - 1
        if e == 0:
            return T(CHANNEL, 2.9)
        if e == 1:
            return T(CHANNEL, -.8)
        if x in (0, 31) or z in (0, 31):
            return T(CHANNEL, -.3) if x == 0 or z == 0 else T(CHANNEL, 1.7)      # butt weld
        if e == 3 and (z if on(x, z - 4) and on(x, z + 4) else x) % 8 == 4:
            return T("steel", .7)
        if e == 2 and h01(x, z, 77) > .8:
            return T("rust", -.6)                   # water stands in the channel
        return T(CHANNEL, 1.3)
    return fn


# ---- steel ------------------------------------------------------------------------
def wall(m, c):
    p = m.part("wall")
    joined = {s for s, b in BIT.items() if c & b}

    def put(side, a0, a1, d0, d1, y0, y1, faces, facet="lr", **kw):
        """A box on a side: a0 to a1 along it, d0 to d1 in from the tile's edge."""
        if side in ("north", "south"):
            z = (d0, d1) if side == "north" else (32 - d1, 32 - d0)
            lo, hi, k = (a0, y0, z[0]), (a1, y1, z[1]), 0
        else:
            x = (d0, d1) if side == "west" else (32 - d1, 32 - d0)
            lo, hi, k = (x[0], y0, a0), (x[1], y1, a1), 2
        fs = {}
        for d, fn in faces.items():
            d = side if d == "front" else d
            fs[d] = placed(lo, hi, d, fn if d == "up" else lambda x, y, z, fn=fn: fn((x, y, z)[k], y))
        b = p.box(lo, hi, None, only=fs, **fs, **kw)
        b.facet = facet
        return b

    # the packing between the skins: never seen, but it shades what is
    w, e, n, s = (0 if d in joined else 32 - TROUGH if d in ("east", "south") else TROUGH for d in ("west", "east", "north", "south"))
    e, s = e or 32, s or 32
    p.box((TROUGH, 0, TROUGH), (32 - TROUGH, PILE, 32 - TROUGH), None, only=())
    if w == 0 or e == 32:
        p.box((w, 0, TROUGH), (e, PILE, 32 - TROUGH), None, only=())
    if n == 0 or s == 32:
        p.box((TROUGH, 0, n), (32 - TROUGH, PILE, s), None, only=())

    for side in BIT:
        if side in joined:
            continue
        lo_on, hi_on = (q in joined for q in ENDS[side])
        a0, a1 = 0 if lo_on else TROUGH, 32 if hi_on else 32 - TROUGH
        put(side, a0, a1, TROUGH, TROUGH + 1, 0, PILE, {"front": trough(side)}).plain = True
        head = lambda x, y, z: T("steel", -.7 + .9 * h01(x, z, 9))                      # noqa: E731
        for q in PANS:
            put(side, q, q + WIDE, PAN, TROUGH, 0, PILE, {"front": pan(side), "up": head}, facet="")
            for right in (False, True):
                if q == PANS[0] and not right and not lo_on or q == PANS[1] and right and not hi_on:
                    continue                                                    # a free corner: the pans meet
                a = q + WIDE if right else q
                turn = RAKE * (1 if right else -1) * (1 if side in ("south", "west") else -1)
                pin = {"north": (a, 0, PAN), "south": (a, 0, 32 - PAN), "west": (PAN, 0, a), "east": (32 - PAN, 0, a)}[side]
                f = flank(side)
                put(side, a if right else a - 6, a + 6 if right else a, PAN, PAN + 3, 0, PILE - 1,
                    {"front": lambda u, y, a=a, r=right, f=f: f(u - a if r else a - 1 - u, y, a), "up": head}, rot=("y", turn, pin)).plain = True
        put(side, 0 if lo_on else KICK, 32 if hi_on else 32 - KICK, KICK, TROUGH, 0, FOOT,
            {"front": channel(0, FOOT, SEED[side]), "up": lambda x, y, z: T("dirt", -1.2 + 1.2 * h01(x, z, 5)) if h01(x, z, 6) > .7 else T(CHANNEL, 1)}).clean = True

    # the box pile in the angle between two joined sides
    for ns in ("north", "south"):
        for ew in ("west", "east"):
            if ns in joined and ew in joined:
                x, z = 0 if ew == "west" else 32 - TROUGH, 0 if ns == "north" else 32 - TROUGH
                lo, hi = (x, 0, z), (x + TROUGH, TOP, z + TROUGH)
                fs = {}
                for d in (ns, ew):
                    sd, cap, k = SEED[d], channel(TOP - BAND, TOP, SEED[d]), 0 if d == ns else 2
                    mid = (z if k else x) + TROUGH // 2

                    def fn(x, y, z, k=k, sd=sd, cap=cap, mid=mid):
                        a = (x, y, z)[k]
                        if y >= TOP - BAND:
                            return cap(a, y)
                        if y < FOOT:
                            return T(CHANNEL, 2.4 if y == FOOT - 1 else .8)
                        if 15 <= y < 17 and a in (mid, mid - 1):
                            return T("ink", 0)
                        return streak(a, y, sd) or T(PILES, 1.8)
                    fs[d] = placed(lo, hi, d, fn)
                p.box(lo, hi, None, only=fs, **fs).clean = True

    # the cap: whole rectangles of it, lipped wherever it has an edge
    on, cells = region(c), {}
    cut = (0, CAP, 32 - CAP, 32)
    left = {(i, j) for i in range(3) for j in range(3) if on(cut[i], cut[j])}
    top = deck(c)
    while left:
        i0, i1, j0, j1 = max(((a, b, q, r) for a in range(3) for b in range(a, 3) for q in range(3) for r in range(q, 3)
                              if all((i, j) in left for i in range(a, b + 1) for j in range(q, r + 1))),
                             key=lambda t: ((t[1] - t[0] + 1) * (t[3] - t[2] + 1), t[1] - t[0]))
        left -= {(i, j) for i in range(i0, i1 + 1) for j in range(j0, j1 + 1)}
        lo, hi = (cut[i0], TOP - BAND, cut[j0]), (cut[i1 + 1], TOP, cut[j1 + 1])
        fs = {"up": placed(lo, hi, "up", top)}
        for d, edge in (("west", lo[0]), ("east", hi[0]), ("north", lo[2]), ("south", hi[2])):
            if edge in (CAP, 32 - CAP):
                g, k = channel(TOP - BAND, TOP, SEED[d]), 0 if d in ("north", "south") else 2
                fs[d] = placed(lo, hi, d, lambda x, y, z, g=g, k=k: g((x, y, z)[k], y))
        b = p.box(lo, hi, None, only=fs, **fs)
        b.facet, b.clean = "lr", True                                           # chance wear would repeat on every tile


def models():
    m = Model("stone-wall", (1, 1), "pipe", res=32, contact=0)
    m.by_shape(range(16), wall)
    return [m]
