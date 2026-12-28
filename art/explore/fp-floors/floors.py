"""Five floors of a works yard, drawn as places and not as tiles.

A sheet is 512 px: four patches of 8 by 8 tiles. All four have the same stones and
stains where something crosses a border and different ones elsewhere, so any patch lies
beside any other. The game picks the patch by where it is (`patch`), then the tile by
where it is in the patch.

- stone-brick: granite setts in courses, no two courses the same height, settled.
- concrete: precast yard slabs, two tiles or four, laid by crane in no regular bond;
  the cast faces, sockets and rust of the approved precast wall.
- refined-concrete: ground hard-aggregate panels, large, tight steel-edged joints.
- the hazard kinds: the very same slabs at the same place, with lining paint on them.

The models are one tile alone, all its edges open, for the tools: see notes.md.
"""
import json
import math
import random
from functools import lru_cache
from pathlib import Path
from kit import Model
from kit.paint import Paint, hash_
from painters import T, _G, h01

S, TILE, PATCHES = 256, 32, 4
NAMES = ("stone-brick", "concrete", "hazard-concrete", "refined-concrete", "refined-hazard-concrete")
BASE = {"hazard-concrete": "concrete", "refined-hazard-concrete": "refined-concrete"}
W_EDGE = {"stone-brick": 6, "concrete": 5, "refined-concrete": 3}
W_LINE, DEEP = 3, 16                                    # the painted border; a side face is one block deep


def patch(bx, bz):
    """Which of the four patches lies at patch place (bx, bz): tile >> 3. Any two
    by two of them are the four, so no tile is seen twice in any 16 by 16."""
    return (bx + 2 * bz) & 3


# ---- fields that meet at a patch's borders -----------------------------------------------
@lru_cache(None)
def lattice(cell, seed):
    """Smooth noise over a patch, -.5 to .5, meeting itself at the borders."""
    n = S // cell
    v = [[h01(i, j, seed) - .5 for i in range(n)] for j in range(n)]
    ease = [(t := (a + .5) / cell) * t * (3 - 2 * t) for a in range(cell)]
    out = []
    for y in range(S):
        r0, r1, b = v[y // cell], v[(y // cell + 1) % n], ease[y % cell]
        row = [p * (1 - b) + q * b for p, q in zip(r0, r1)]
        out.append([row[x // cell] * (1 - ease[x % cell]) + row[(x // cell + 1) % n] * ease[x % cell] for x in range(S)])
    return out


@lru_cache(None)
def inner(reach=14):
    """0 on a patch's border, 1 well inside it."""
    f = [min(1, min(a, S - 1 - a) / reach) for a in range(S)]
    f = [t * t * (3 - 2 * t) for t in f]
    return [[min(a, b) for a in f] for b in f]


@lru_cache(None)
def noise(cell, seed, k):
    """The same for every patch along the border, its own inside. What all share is kept
    faint: it comes back every eight tiles."""
    a, b, w = lattice(cell, seed), lattice(cell, seed + 100 * (k + 1)), inner()
    return [[.4 * p + (q - .4 * p) * t for p, q, t in zip(r, s, u)] for r, s, u in zip(a, b, w)]


# ---- slabs: rectangles of tiles on an 8 by 8 patch that joins itself --------------------------
SIZES = {"concrete": ((2, 2),) * 4 + ((3, 2), (2, 3), (2, 1), (1, 2)), "refined-concrete": ((4, 3), (3, 4), (3, 3), (4, 2), (2, 4), (3, 2), (2, 3))}


def faults(own, slabs, big):
    """Places where four slabs meet, joints that run straight on for more than four tiles
    (above all where patches meet), and slabs cut too small."""
    n, bad = 8, 0
    for y in range(n):
        for x in range(n):
            bad += 3 * (len({own[y][x], own[y][x - 1], own[y - 1][x], own[y - 1][x - 1]}) == 4)
    for a in range(n):
        for line in ([own[a][b] != own[a - 1][b] for b in range(n)], [own[b][a] != own[b][a - 1] for b in range(n)]):
            run = best = 0
            for v in line * 2:
                run = run + 1 if v else 0
                best = max(best, run)
            bad += max(0, min(best, n) - 4) + (a == 0) * max(0, sum(line) - 4)
    return bad + sum(4 * (w * h == 1) + (3 if big else .6) * (min(w, h) == 1) for _, _, w, h in slabs)


def fill(sizes, slabs, rnd, wall):
    """The rest of the patch laid at random round the slabs given. With `wall`
    none may cross the border. The slab at each tile, and the slabs."""
    own, slabs = [[-1] * 8 for _ in range(8)], list(slabs)
    for i, (x, y, w, h) in enumerate(slabs):
        for b in range(h):
            for a in range(w):
                own[(y + b) % 8][(x + a) % 8] = i
    x0, y0 = rnd.randrange(8), rnd.randrange(8)
    for i in range(64):
        x, y = (x0 + i % 8) % 8, (y0 + i // 8) % 8
        if own[y][x] >= 0:
            continue
        for w, h in rnd.sample(sizes, len(sizes)) + [(2, 1), (1, 2), (1, 1)]:
            ox, oy = (x - rnd.randrange(w)) % 8, (y - rnd.randrange(h)) % 8
            cells = [((ox + a) % 8, (oy + b) % 8) for b in range(h) for a in range(w)]
            if all(own[b][a] < 0 for a, b in cells) and not (wall and (ox + w > 8 or oy + h > 8)):
                break
        for a, b in cells:
            own[b][a] = len(slabs)
        slabs.append((ox, oy, w, h))
    return own, slabs


LAID = Path(__file__).with_name("slabs.json")          # found once and kept; delete it to search again


@lru_cache(None)
def laid(name, k):
    """The slabs of a patch, [(x, y, w, h)] in tiles."""
    kept = json.loads(LAID.read_text()) if LAID.exists() else {}
    key = "%s %d" % (name, k)
    if key not in kept:
        kept[key] = search(name, k)
        LAID.write_text("{\n" + ",\n".join("%s: %s" % (json.dumps(a), json.dumps(b)) for a, b in kept.items()) + "\n}\n")
    return [tuple(s) for s in kept[key]]


def search(name, k):
    """Found by lifting a few slabs and laying them again while
    that mends faults. Patches 1 to 3 keep the slabs of patch 0 that lie across the border."""
    across = lambda s: s[0] + s[2] > 8 or s[1] + s[3] > 8                       # noqa: E731
    fixed = [s for s in laid(name, 0) if across(s)] if k else []
    rnd, sizes, big = random.Random("%s %d" % (name, k)), SIZES[name], name != "concrete"
    own, slabs = fill(sizes, fixed, rnd, k > 0)
    bad = faults(own, slabs, big)
    for _ in range(9000):
        if not bad:
            break
        x, y = rnd.randrange(8), rnd.randrange(8)
        gone = {own[(y + b) % 8][(x + a) % 8] for a in range(3) for b in range(3)}
        o, s = fill(sizes, [q for i, q in enumerate(slabs) if q in fixed or i not in gone], rnd, k > 0)
        n = faults(o, s, big)
        if n <= bad:
            own, slabs, bad = o, s, n
    return slabs


def slab_seed(s, k):
    """A slab across the border is the same slab in every patch."""
    x, y, w, h = s
    return (x * 8 + y, 0) if x + w > 8 or y + h > 8 else (x * 8 + y, k + 1)


# ---- concrete: precast yard slabs ------------------------------------------------------------
def crack(seed, W, H):
    """A hairline from one side of a slab to another."""
    r, out = random.Random(seed), set()
    x, y = (r.uniform(.25, .75) * W, 0.) if r.random() < .5 else (0., r.uniform(.25, .75) * H)
    a = math.pi / 2 if y == 0 else 0
    a += r.uniform(-.5, .5)
    n = r.uniform(.5, 1.1) * min(W, H)
    while 0 <= x < W and 0 <= y < H and n > 0:
        out.add((int(x), int(y)))
        a += r.uniform(-.45, .45)
        x, y, n = x + math.cos(a) * .8, y + math.sin(a) * .8, n - .8
    return out


STENCILS = ("6T", "3T", "2-4", "B7", "14", "C2")


def concrete(k):
    slabs = laid("concrete", k)
    big, mid, small = noise(64, 1, k), noise(16, 2, k), noise(8, 3, k)
    px = [[None] * S for _ in range(S)]
    for s in slabs:
        X, Y, w, h = s
        sd = slab_seed(s, k)
        W, H = w * TILE, h * TILE
        r = lambda i, sd=sd: h01(sd[0], sd[1], 60 + i)                         # noqa: E731
        base = 1.5 * (r(0) - .5) * (sd[1] > 0)
        cr = crack(sd[0] * 9 + sd[1], W, H) if r(1) > .8 and w * h > 2 else ()
        sockets = [(a, b) for a in (8, W - 10) for b in (8, H - 10)]
        mark = STENCILS[int(r(2) * 5.99)] if r(3) > .72 and w > 1 else ""
        mx, my = (W - 14 - 4 * len(mark), 7) if r(4) > .5 else (15, H - 12)
        oil = (r(5) * W, r(6) * H, 5 + 9 * r(7)) if r(8) > .86 else None
        for v in range(H):
            y = (Y * TILE + v) % S
            for u in range(W):
                x = (X * TILE + u) % S
                g = h01(x, y, 5 + k)
                d = base + 1.8 * big[y][x] + 1.7 * mid[y][x] + 1.2 * small[y][x] + .9 * (g - .5)
                e = min(u, v, W - u, H - v)
                if u == 0 or v == 0:                    # the open joint, part full of grit
                    px[y][x] = T("slab", -5.5 + 3.5 * (small[y][x] + .5) * g)
                    continue
                if e == 1:
                    d += 1.1 if g > .25 else -1.5       # arris, worn through in places
                elif e < 6:
                    d -= .22 * (6 - e)                  # damp lies along the joints
                if oil:
                    q = math.hypot(u - oil[0], (v - oil[1]) * 1.2) / oil[2] + .8 * mid[y][x]
                    if q < 1:
                        d -= 1.7 * min(1, (1 - q) * 1.6)
                if (u, v) in cr:
                    d -= 3.2
                t = T("slab", d)
                for n, (a, b) in enumerate(sockets):
                    if a <= u < a + 2 and b <= v < b + 2:
                        t = T("slab", d + 1.8) if r(10 + n) > .4 else T("sett bed", -6 if v == b else -3)      # some are plugged
                    elif a - 1 <= u < a + 3 and b - 1 <= v < b + 3 and r(10 + n) <= .4:
                        t = T("slab", d + (1.2 if v == b + 2 else -1.0))
                i, j = u - mx, v - my
                if mark and 0 <= j < 5 and 0 <= i < 4 * len(mark) and i % 4 < 3 and _G[mark[i // 4]][j][i % 4] == "#" and g > .08:
                    t = T("slab", d + 4.5)
                px[y][x] = t
    return px


# ---- refined: ground panels, steel-edged joints ------------------------------------------------
def refined(k):
    slabs = laid("refined-concrete", k)
    big, mid = noise(64, 11, k), noise(32, 12, k)
    px = [[None] * S for _ in range(S)]
    for s in slabs:
        X, Y, w, h = s
        sd = slab_seed(s, k)
        W, H = w * TILE, h * TILE
        base = .7 * (h01(*sd, 80) - .5) * (sd[1] > 0)
        for v in range(H):
            y = (Y * TILE + v) % S
            for u in range(W):
                x = (X * TILE + u) % S
                g = h01(x, y, 25 + k)
                if u == 0 or v == 0:
                    px[y][x] = T("ground slab", -4.5)
                    continue
                d = base + 1.2 * big[y][x] + 1.0 * mid[y][x]
                e = min(u, v, W - u, H - v)
                if e == 1:
                    d += 2.2                            # the steel edge
                elif g > .93:
                    d += 1.4                            # ground aggregate: pale and dark chips
                elif g < .07:
                    d -= 1.4
                px[y][x] = T("ground slab", d)
        for a, b in [(a, b) for a in (7, W - 9) for b in (7, H - 9)]:                 # capped sockets
            for j in range(3):
                for i in range(3):
                    if (i, j) != (1, 1):
                        px[(Y * TILE + b + j) % S][(X * TILE + a + i) % S] = T("ground slab", 2.2 if j < 2 else .8)
                    else:
                        px[(Y * TILE + b + j) % S][(X * TILE + a + i) % S] = T("ground slab", -5)
    return px


# ---- setts -------------------------------------------------------------------------------------
@lru_cache(None)
def courses(k):
    """[(y, height, [(x, width, seed)])]: a course's stones cross the border alike in every patch."""
    rnd, out, y = random.Random("courses"), [], 0
    while y < S:
        h = rnd.choice((5, 6, 6, 7, 7))
        if S - y - h < 5:
            h = S - y
            if h > 8:
                h = h // 2
        out.append([y, h])
        y += h
    done, prev = [], []
    for i, (y, h) in enumerate(out):
        edge = random.Random("edge %d" % i)
        first = edge.randrange(0, 9)                    # the stone across the border ends here,
        last = S - edge.randrange(12, 20) + first       # and began here
        ends = random.Random("in %d %d" % (i, k))
        best = None
        for _ in range(60):
            xs, x = [first], first
            while last - x > 13:
                x += ends.choice((7, 8, 8, 9, 9, 10, 11, 12))
                xs.append(x)
            if last - x < 6:
                xs.pop()
            xs.append(last)
            near = sum(min((abs(a - b) for b in prev), default=9) < 2 for a in xs)
            if best is None or near < best[0]:
                best = near, xs
            if not near:
                break
        xs = best[1]
        prev = xs
        stones = [(a, b - a, (i, n, k + 1)) for n, (a, b) in enumerate(zip(xs, xs[1:]))]
        stones.append((xs[-1], S + first - xs[-1], (i, 999, 0)))
        done.append((y, h, stones))
    return done


def setts(k):
    big, mid, small = noise(64, 21, k), noise(16, 22, k), noise(8, 23, k)
    warp = lattice(32, 24)
    flat = [[None] * S for _ in range(S)]
    for y0, h, stones in courses(k):
        for x0, w, sd in stones:
            c = h01(*[hash_(*sd) & 0xffff, 1, 30])
            q = h01(hash_(*sd) & 0xffff, 2, 31)
            m = "sett" if q < .5 else "sett blue" if q < .78 else "sett brown"
            for v in range(h):
                for u in range(w):
                    x, y = (x0 + u) % S, (y0 + v) % S
                    g = h01(x, y, 35 + k)
                    corner = (u in (0, w - 2)) and (v in (0, h - 2))
                    if u == w - 1 or v == h - 1:
                        flat[y][x] = ("sett bed", 9 + 3 * (g - .5) + 5 * small[y][x])
                        continue
                    d = 2.6 * (c - .5) + 1.0 * (g - .5)
                    if v == 0:
                        d += 1.0
                    elif v == h - 2:
                        d -= .9
                    if corner:
                        d -= 2.2
                    flat[y][x] = (m, 8 + d)
    px = []
    for y in range(S):
        row = []
        for x in range(S):
            m, d = flat[(y + round(2.6 * warp[y][x] * min(1, min(y, S - 1 - y) / 12))) % S][x]
            row.append((m, d + 2.0 * big[y][x] + 1.4 * mid[y][x]))
        px.append(row)
    return px


# ---- lining paint ----------------------------------------------------------------------------------
PERIOD, WIDE = 32, 13


def painted(px, k, hand, clean, inside):
    """Diagonal stripes over a finished floor. The paint takes the floor's own lights and
    darks, is gone from joints and sockets, and wears off in patches and off the arrises.
    `inside` is a tile with the same floor all round it: driven over, never repainted."""
    gone, thin = ((.62, .3) if clean else (.36, .1)) if not inside else ((.17, -9) if clean else (.2, -.45))
    pale = "lining sealed" if clean else "lining worn"
    a, b, c = noise(32, 41, k), noise(8, 42, k), noise(16, 43, k)
    out = []
    for y in range(S):
        row = []
        for x in range(S):
            m, d = px[y][x]
            g = h01(x, y, 45 + k)
            s = (x + y if hand == "left" else x - y) + (0 if clean else 1.6 * b[y][x])
            on = s % PERIOD < WIDE
            worn = a[y][x] + .8 * b[y][x] + .5 * c[y][x] + .35 * (g - .5)
            if on and m in ("slab", "ground slab") and d > 4.6 and worn < gone:
                row.append((pale if worn > thin else "lining", 8 + .55 * (min(d, 10) - 8)))
            else:
                row.append((m, d))
        out.append(row)
    return out


@lru_cache(None)
def floor(name, k, hand="left", inside=False):
    """One patch, 256 by 256 texels, tones already whole."""
    if name in BASE:
        px = painted(floor(BASE[name], k), k, hand, name.startswith("refined"), inside)
    else:
        px = {"stone-brick": setts, "concrete": concrete, "refined-concrete": refined}[name](k)
    return [[(m, max(0, min(16, math.floor(d + .5)))) for m, d in row] for row in px]


# ---- edges and sides: a runs along the edge, d in from it, y down from the top --------------------
def stones(seed, sizes):
    """Lengths that fill 256 exactly: the texel's place in its stone, the stone's length and number."""
    rnd, out = random.Random(seed), []
    while len(out) < S:
        n = rnd.choice(sizes)
        left = S - len(out)
        if left - n < min(sizes):
            n = left
        out += [(i, n, len(out)) for i in range(n)]
    return out


KERB = {"stone-brick": stones("kerb", (13, 15, 17, 19)), "concrete": [(a % 64, 64, a // 64) for a in range(S)], "refined-concrete": [(a % 128, 128, a // 128) for a in range(S)]}


def edge(name, a, d):
    """A strip's texel: d 0 is the outside. None is clear."""
    w = W_EDGE[name]
    g = h01(a, d, 51)
    i, n, q = KERB[name][a % S]
    j = a % S / 16                                      # drifts a tile or so long, no comb of short teeth
    soil = h01(int(j), 0, 52) * (1 - j % 1) + h01((int(j) + 1) % 16, 0, 52) * (j % 1)
    if name == "refined-concrete":                      # a steel angle, let in flush
        return T("ground slab", -6) if d == w - 1 else T("steel", (-.6 if d else 0) - 1.4 * (i == 0))
    if d == 0 or d == 1 and soil > .62:
        return T("dirt", -1 if h01(a // 5, d, 58) > .4 else 0)       # soil creeps over, in long low drifts
    if d == w - 1:
        return T("sett bed", -3 if name == "concrete" else 0)
    if i == 0:
        return T("sett bed", -2)
    if name == "concrete":                              # a precast kerb, two tiles long
        return T("slab", 2.2 + (1 if d == w - 2 else 0) + 1.6 * (g - .5) - 1.2 * (i in (1, n - 1)))
    return T("sett", 2.0 + 2.6 * (h01(q, 1, 53) - .5) + 1.0 * (g - .5) - 1.2 * (i in (1, n - 1)))


def line(name, a, d):
    """The painted border of a hazard floor beside its own plain floor."""
    if h01(a // 2, d, 55) + .5 * h01(a, d, 56) > (1.42 if name.startswith("refined") else 1.2):
        return None
    return T("lining", 1.2 - 1.6 * h01(a // 3, 1, 57))


def side(name, a, y):
    """What the floor is laid on, one block deep."""
    g, g2 = h01(a, y, 61), h01(a // 2, y // 2, 62)
    dirt = T("dirt", -1.6 + 1.6 * g2 - .6 * (y > 13))
    if name == "stone-brick":
        i, n, q = KERB[name][a % S]
        if y < 5:
            return T("sett bed", -3) if i == 0 else T("sett", 1.5 + 2.6 * (h01(q, 1, 53) - .5) - 1.5 * (y == 4) + (1.5 if y == 0 else 0) + g - .5)
        return T("sett bed", 1 + 3 * (g - .5)) if y < 7 else dirt if y > 11 else T("stone", -1.4 + 2.2 * h01((a + y) // 3, y // 2, 63))
    if name == "concrete":
        i = a % 64
        if y < 6:
            if i == 0:
                return T("sett bed", -4)
            if y in (2, 3) and i % 32 in (15, 16, 17):
                return T("ink", 0)                      # the slot a lifting fork takes
            return T("slab", (2 if y == 0 else 0) - .5 * y + 1.6 * (g2 - .5))
        return T("sett bed", 2 + 3 * (g - .5)) if y < 8 else dirt if y > 11 else T("stone", -1.2 + 2.2 * h01((a + y) // 3, y // 2, 63))
    i = a % 128
    if y < 7:
        if y < 2 or i in (0, 1, 127):
            return T("steel", -1 - .8 * (y == 1) - 1.4 * (i == 0))
        return T("ground slab", 1 - .4 * y + g - .5)
    return T("ink", 1) if y == 7 else dirt if y > 12 else T("stone", -1 + 2.2 * h01((a + y) // 2, y // 2, 63))


# ---- the models: one tile alone ---------------------------------------------------------------------
SIDES = {"north": 1, "east": 2, "south": 4, "west": 8}
CORNER = {("north", "east"): 16, ("east", "south"): 32, ("south", "west"): 64, ("west", "north"): 128}
CODES = [c for c in range(256) if all(not c & b or (c & SIDES[p] and c & SIDES[q]) for (p, q), b in CORNER.items())]      # the 47 that differ


SHOWN = 3, 5                                             # the tile of the first patch that the one-tile model wears


def drawn(fn):
    def draw(f):
        for j in range(f.h):
            for i in range(f.w):
                t = fn(i, j)
                f.px[j][i] = t
    return Paint(draw)


def model(name):
    base, (X, Z) = BASE.get(name, name), SHOWN
    m = Model(name, (1, 1), "floor", res=TILE, contact=0)
    px = floor(name, 0)
    p, X, Z = m.part("tile"), X * TILE, Z * TILE
    flat = drawn(lambda i, j: px[Z + j][X + i])
    p.box((0, 0, 0), (32, DEEP, 32), flat, up=flat, north=drawn(lambda i, j: side(base, X + 31 - i, j)), south=drawn(lambda i, j: side(base, X + i, j)),
          west=drawn(lambda i, j: side(base, Z + i, j)), east=drawn(lambda i, j: side(base, Z + 31 - i, j)), only=("up", "north", "south", "east", "west")).raw = True

    def strip(what, fn, w, codes, lift):
        """Four strips and the four inside corners. Each lies a fraction of a pixel over the
        tile, which whole numbers cannot say: hence the turn, about a line far away."""
        for s, bit in SIDES.items():
            lo, hi = {"north": ((0, 0), (32, w)), "south": ((0, 32 - w), (32, 32)), "west": ((0, 0), (w, 32)), "east": ((32 - w, 0), (32, 32))}[s]
            ns = s in ("north", "south")
            art = {"north": lambda i, j: fn(base, X + i, j), "south": lambda i, j: fn(base, X + i, w - 1 - j), "west": lambda i, j: fn(base, Z + j, i), "east": lambda i, j: fn(base, Z + j, w - 1 - i)}[s]
            over(m.part("%s-%s" % (what, s), shapes=[c + codes for c in CODES if not c & bit]), lo, hi, drawn(art), lift + (0 if ns else .05))
        for (p_, q), bit in CORNER.items():
            x = 32 - w if "east" in (p_, q) else 0
            z = 32 - w if "south" in (p_, q) else 0
            art = drawn(lambda i, j, x=x, z=z: fn(base, 8, max(w - 1 - i if x else i, w - 1 - j if z else j)))
            over(m.part("%s-%s-%s" % (what, p_, q), shapes=[c + codes for c in CODES if c & SIDES[p_] and c & SIDES[q] and not c & bit]), (x, z), (x + w, z + w), art, lift)
    strip("edge", edge, W_EDGE[base], 0, .16)
    if name in BASE:
        strip("line", line, W_LINE, 256, .06)
    return m


def over(part, lo, hi, art, lift):
    a = math.degrees(math.atan2(lift, 200))
    b = part.box((lo[0], DEEP - 1, lo[1]), (hi[0], DEEP, hi[1]), art, only=("up",), solid=False, rot=("x", round(-a, 5), (0, DEEP, lo[1] - 200)))
    b.raw = True


def models():
    return [model(n) for n in NAMES]


# ---- the sheets -------------------------------------------------------------------------------------
def write_sheets(out):
    from PIL import Image
    from painters import PALETTE

    def image(w, h, at):
        im = Image.new("RGBA", (w, h))
        im.putdata([PALETTE.rgba(t and (t[0], max(0, math.floor(t[1] + .5)))) for y in range(h) for t in (at(x, y) for x in range(w))])
        return im
    for name in NAMES:
        for hand, inside in (("left", 0), ("right", 0), ("left", 1), ("right", 1)) if name in BASE else (("left", 0),):
            im = Image.new("RGBA", (2 * S, 2 * S))
            for k in range(PATCHES):
                f = floor(name, k, hand, bool(inside))
                im.paste(image(S, S, lambda x, y: f[y][x]), (k % 2 * S, k // 2 * S))
            im.save(out / ("%s_sheet%s%s.png" % (name, "_inside" if inside else "", "_right" if hand == "right" else "")))
        base = BASE.get(name, name)
        w = W_EDGE[base]

        def at(x, y):
            if y < 16:
                return side(base, x, y)
            if y < 24:
                return edge(base, x, y - 16) if y - 16 < w else None
            if y < 32:
                return line(name, x, y - 24) if name in BASE and y - 24 < W_LINE else None
            if y < 40 and x < w and y - 32 < w:
                return edge(base, 8, max(x, y - 32))
            if name in BASE and y < 40 and 8 <= x < 8 + W_LINE and y - 32 < W_LINE:
                return line(name, 8, max(x - 8, y - 32))
            return None
        image(S, 64, at).save(out / ("%s_edge.png" % name))

