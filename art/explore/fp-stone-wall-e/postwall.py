"""Wall: post and panel. Three heavy precast planks to a bay, slotted one above
another between precast H-posts with pyramid caps, on a gravel board with weep
holes, under a flat coping.

A post stands in the middle of every tile and a bay runs from post to post across
the joint, so the post is the node of every end, corner and tee, and no seam falls
on a tile's edge. Every size follows one rule for each of the four sides: a free
side stands back by its inset, a joined side runs to the tile's edge. That also
fills the angle between two joined sides, so a doubled wall is one solid deck.
All paint goes by place in the tile (period 32). `raw` boxes skip painters.finish,
which would stamp the first wall's panel marks on anything called stone-wall."""
from kit import Model
from kit.model import DIRS
from kit.paint import Paint
from painters import T, h01, noise
from shapes import slope

FOOT, COPE, TOP = 5, 41, 45                 # gravel board, underside of the coping, its top
PLANKS = ((6, 17), (18, 29), (30, 41))      # one texel of open joint under each
BACK, PLANK, LIP = 9, 7, 6                  # how far in: the dark behind the joints, planks, coping and foot
POST, HALF = 3, 5                           # posts stand 4 proud of the planks, 10 wide
HEAD, RISE = 47, 5                          # post, and the pyramid cast on its head
BIT = {"north": 1, "east": 2, "south": 4, "west": 8}
C = "concrete"


def put(p, lo, hi, fn, only):
    """A box painted from fn(dir, x, y, z)."""
    b = p.box(lo, hi, Paint(None), only=only)
    for d in b.paint:
        def draw(f, d=d):
            for j in range(f.h):
                for i in range(f.w):
                    f.px[j][i] = fn(d, *b.texel_pos(d, i, j))
        b.paint[d] = Paint(draw)
    b.raw = True
    return b


def across(d, x, z):
    return x if d in ("north", "south") else z


def cast(a, b, s, k=0., cloud=1.1):
    """Cast concrete: a soft cloud, a little grit, a few blowholes."""
    k += cloud * (noise(a + s, b + 3, 8, s, 4) - .5)
    return k - (.9 if h01(a % 32, b, s + 2) > .991 else 0)


def rain(a, y, top, s, n=26):
    """Dirt washed down from an edge, in narrow runs."""
    c = h01(a % 32, s, 41)
    m = 5 + n * h01(a % 32, s, 42)
    v = top - 1 - y
    return -.75 * (1 - v / m) ** .6 if c > .84 and v < m else 0


def plank(n, y0, y1):
    def fn(d, x, y, z):
        if d == "up":
            return T(C, 1.2)
        if d == "down":
            return T(C, -2.6)
        a, s = across(d, x, z), 3 + n * 13
        k = cast(a, y, s, .15 + (.25, -.1, .3)[n]) + rain(a, y, COPE, 7, 34)
        k += {y1 - 1: 1.0, y0: -1.1}.get(y, 0)
        if a in (10, 21):
            k -= 1.6                                     # the shadow in the post's slot
        for u in (4, 26) if n == 2 else ():                              # lifting sockets, one texel deep in shade
            if u <= a < u + 2 and y1 - 5 <= y < y1 - 3:
                return T("ink", 0)
            if u <= a < u + 2 and y == y1 - 6:
                k += .9
        return T(C, k)
    return fn


def foot(d, x, y, z):
    if d == "up":
        return T(C, .3)
    a = across(d, x, z)
    if y in (1, 2) and (a < 2 or a >= 30):               # a weep hole under the middle of the bay
        return T("ink", 0)
    k = cast(a, y, 51, -.7) + (.9 if y == FOOT - 1 else 0)
    if y == 0 or y == 1 and h01(a, 1, 55) > .5:
        return T("dirt", -.6)
    return T(C, k - (.7 if a < 3 or a >= 29 else 0))


def deep(d, x, y, z):
    return T(C, -2.8)


def deck(joined):
    """The coping from above: flat units with a drip arris, two sockets to a bay."""
    n, e, s, w = joined

    def fn(d, x, y, z):
        if d == "down":
            return T(C, -2.4)
        if d != "up":
            a = across(d, x, z)
            return T(C, cast(a, y, 61, .7) + {TOP - 1: 1.0, COPE: -.9}.get(y, 0))
        k = cast(x, z, 67, .9)
        out = min([99] + [v for v, on in ((z - LIP, n), (31 - LIP - x, e), (31 - LIP - z, s), (x - LIP, w)) if not on])
        k += {0: .9, 1: -.1, 2: -.6}.get(out, 0)
        ix, iz = min(x, 31 - x), min(z, 31 - z)
        if (ix in (3, 4) and z in (15, 16)) or (iz in (3, 4) and x in (15, 16)):
            return T("ink", 0) if ix == 3 or iz == 3 else T("rust", 1)
        return T(C, k)
    return fn


def closure(d, x, y, z):
    """The plain face of the grouted angle, seen only inside a corner or a tee."""
    a = across(d, x, z)
    if y == 0:
        return T("dirt", -.6)
    return T(C, cast(a, y, 71, -.1) + rain(a, y, TOP, 9, 20) + {TOP - 1: 1.2, COPE: -1.0}.get(y, 0) - max(0, 6 - y) * .15)


def post(x0, z0, x1, z1):
    def fn(d, x, y, z):
        a, lo, hi = (x, x0, x1) if d in ("north", "south") else (z, z0, z1)
        i, j = a - lo, hi - 1 - a
        if d == "up":
            return T(C, .9)                                                  # shows only in the hairline between cap plates
        k = cast(a, y, 87, .75, .8) + rain(a, y, HEAD, 11, 16)
        k += 1.0 if min(i, j) == 0 else -.35 if min(i, j) == 1 else 0        # chamfered arrises
        k += {HEAD - 1: .9, HEAD - 2: -.9}.get(y, 0)                         # the arris the cap rises from
        if hi - lo > 2 * HALF and abs(i - j) == 1 and 34 <= y < 39:          # a big post is lifted by a socket in its face
            if y >= 37:
                return T("ink", 0)
            k += 1 if y == 36 else -.8
        if y == 0:
            return T("dirt", -.6)
        return T(C, k - max(0, 12 - y) * .09)
    return fn


def wall(m, c):
    p = m.part("wall")
    on = [bool(c & BIT[s]) for s in ("north", "east", "south", "west")]
    n, e, s, w = on
    free = {d for d, j in zip(("north", "east", "south", "west"), on) if not j}

    def span(i, j=0):
        """A free side stands i in, a joined one j."""
        return (j if w else i, j if n else i), (32 - (j if e else i), 32 - (j if s else i))

    def layer(i, y0, y1, fn, only):
        (x0, z0), (x1, z1) = span(i)
        put(p, (x0, y0, z0), (x1, y1, z1), fn, only)

    layer(BACK, 0, COPE, deep, free)
    layer(LIP, 0, FOOT, foot, free | {"up"})
    for k, (y0, y1) in enumerate(PLANKS):
        layer(PLANK, y0, y1, plank(k, y0, y1), free | {"up", "down"})
    layer(LIP, COPE, TOP, deck(on), free | {"up", "down"})
    # inside a corner, the two faces of the grouted angle
    for (a, da), (b, db) in (((n, "north"), (e, "east")), ((e, "east"), (s, "south")), ((s, "south"), (w, "west")), ((w, "west"), (n, "north"))):
        if a and b:
            x0, x1 = (32 - BACK, 32) if "east" in (da, db) else (0, BACK)
            z0, z1 = (32 - BACK, 32) if "south" in (da, db) else (0, BACK)
            put(p, (x0, 0, z0), (x1, TOP, z1), closure, {da, db})

    (x0, z0), (x1, z1) = span(POST, 16 - HALF)
    put(p, (x0, 0, z0), (x1, HEAD, z1), post(x0, z0, x1, z1), set(DIRS) - {"down"})
    q = len(p.boxes)
    r = min(x1 - x0, z1 - z0) // 2
    for d, k in (("south", 2), ("north", 1), ("east", 0), ("west", 0)):
        def cap(f, k=k):
            for j in range(f.h):
                t = (f.h - 1 - j) / f.h * r
                for i in range(f.w):
                    f.set(i, j, T(C, k) if min(i, f.w - 1 - i) + .9 >= t else None)
        slope(p, (x0, z0), (x1, z1), HEAD, RISE, (r, r), Paint(cap), sides=(d,))
    for b in p.boxes[q:]:
        b.raw = True


def models():
    m = Model("stone-wall", (1, 1), "pipe", res=32, contact=0)
    m.by_shape(range(16), wall)
    return [m]
