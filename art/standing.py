"""Which blocks a cliff must fill so that nobody on foot gets an eye inside the drawn rock.

A cliff is drawn as a skin: from inside one looks through it. The approved tables say which blocks are solid, and here and there the
rock hangs out further than they reach, most of all where two pieces meet. `closed` puts before and after each piece what can stand
there, tries every place to which a player can get, and fills those blocks from which one would see the skin from behind. How a cliff
looks stays as it was approved. Lengths here are blocks, x is east and z south.
"""
import math
import numpy as np

EYES = (1.27, 1.62)                     # sneaking and standing
HALF, TALL = .3, 1.8                    # of a player
STEP = .25
RAYS = np.array([(math.cos(t), y, math.sin(t)) for t in np.arange(0, 2 * math.pi, math.pi / 8) for y in (-.3, .05, .6)])
AXIS = {"up": (1, 1), "down": (1, -1), "north": (2, -1), "south": (2, 1), "east": (0, 1), "west": (0, -1)}


def turn(axis, deg):
    k = np.array(axis, float) / np.linalg.norm(axis)
    c, s, m = math.cos(math.radians(deg)), math.sin(math.radians(deg)), np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    return np.eye(3) * c + s * m + (1 - c) * np.outer(k, k)


CORNERS = {"up": ("lhl", "hhl", "lhh"), "down": ("llh", "hlh", "lll"), "north": ("hhl", "lhl", "hll"), "south": ("lhh", "hhh", "llh"),
           "west": ("lhl", "lhh", "lll"), "east": ("hhh", "hhl", "hlh")}      # upper left, upper right, lower left as the texture lies


def faces(j, code, alpha, px=16):
    """[(upper left corner, way right, way down, outward normal, which part of it is not cut away)] of a look, about the middle of its footprint."""
    out, mid = [], np.array([j["footprint"][0] * 16, 0, j["footprint"][1] * 16], float)
    for p in j["parts"]:
        if p.get("lod") == "far" or "shapes" in p and code not in p["shapes"]:
            continue
        for b in p["boxes"]:
            ends, r = {"l": b["from"], "h": b["to"]}, b.get("rotation")
            for f, uv in b["faces"].items():
                o, right, down = (np.array([ends[c[k]][k] for k in range(3)], float) for c in CORNERS[f])
                n = np.zeros(3)
                n[AXIS[f][0]] = AXIS[f][1]
                e1, e2 = right - o, down - o
                u0, v0, u1, v1 = (int(v) for v in uv[:4])
                cut = alpha[v0:v1, u0:u1] > 0
                if not e1.any() or not e2.any() or not cut.any():
                    continue
                if r:
                    m, at = turn(r["axis"], r["angle"]), np.array(r["origin"], float)
                    o, e1, e2, n = m @ (o - at) + at, m @ e1, m @ e2, m @ n
                out.append(((o - mid) / px, e1 / px, e2 / px, n, cut))
    if not out:
        return None
    o, a, b, n, cut = zip(*out)
    return np.array(o), np.array(a), np.array(b), np.array(n), cut


def there(cut, s, q):
    """Whether the texture has something at each place of its face, [..., f]."""
    out = np.zeros(s.shape, bool)
    for f, c in enumerate(cut):
        ok = (s[..., f] >= 0) & (s[..., f] < 1) & (q[..., f] >= 0) & (q[..., f] < 1)
        if ok.any():
            out[..., f][ok] = c[(q[..., f][ok] * c.shape[0]).astype(int), (s[..., f][ok] * c.shape[1]).astype(int)]
    return out


def about(fs, quarter=0, dx=0.):
    """The same turned clockwise by quarters, seen from above, and moved east. By an eighth too, which is half a quarter."""
    o, a, b, n, cut = fs
    m = turn((0, 1, 0), -90 * quarter)
    return o @ m.T + (dx, 0, 0), a @ m.T, b @ m.T, n @ m.T, cut


def both(f, g):
    return (*(np.concatenate([x, y]) for x, y in zip(f[:4], g[:4])), f[4] + g[4])


def inside(eyes, fs):
    """For each eye how many of RAYS come upon the back of a face first, and by whose face, as an index of the nearest."""
    o, a, b, n, cut = fs
    aa, bb = (a * a).sum(1), (b * b).sum(1)
    count, who = np.zeros(len(eyes), int), []
    for i, e in enumerate(eyes):
        rel = o - e
        dist = (rel * n).sum(1)                                     # [f]
        slope = RAYS @ n.T                                          # [r, f]
        with np.errstate(divide="ignore", invalid="ignore"):
            t = np.where(abs(slope) > 1e-9, dist / slope, -1)
        at = t[..., None] * RAYS[:, None, :] - rel                  # [r, f, 3]
        s, q = (at * a).sum(-1) / aa, (at * b).sum(-1) / bb
        hit = (t > .02) & there(cut, s, q)
        t = np.where(hit, t, np.inf)
        first = t.argmin(1)
        r = np.arange(len(RAYS))
        near = t[r, first]
        front = (hit & (slope < 0) & (t < near[:, None] + .06)).any(1)
        back = np.isfinite(near) & (slope[r, first] > 1e-6) & ~front
        count[i] = back.sum()
        who.append(first[back])
    return count, who


def under(eyes, fs):
    """Which eyes have the back of a face straight above them: all that are inside have, and few others."""
    o, a, b, n, cut = fs
    flat = abs(n[:, 1]) > .02
    o, a, b, n, cut = o[flat], a[flat], b[flat], n[flat], [c for c, k in zip(cut, flat) if k]
    rel = eyes[:, None, :] - o                                      # [e, f, 3]
    t = -(rel * n).sum(-1) / n[:, 1]
    at = rel + t[..., None] * (0, 1, 0)
    hit = (t > .02) & there(cut, (at * a).sum(-1) / (a * a).sum(1), (at * b).sum(-1) / (b * b).sum(1))
    t = np.where(hit, t, np.inf)
    first = t.argmin(1)
    return np.isfinite(t.min(1)) & (n[first, 1] > 0)


def top(fs, x, z):
    """How high the rock is over a place, 0 beside it."""
    o, a, b, n, cut = fs
    up = n[:, 1] > .05
    o, a, b, n, cut = o[up], a[up], b[up], n[up], [c for c, k in zip(cut, up) if k]
    t = ((o - (x, 0, z)) * n).sum(1) / n[:, 1]
    at = np.stack([np.full(len(o), x), t, np.full(len(o), z)], 1) - o
    s, q = (at * a).sum(1) / (a * a).sum(1), (at * b).sum(1) / (b * b).sum(1)
    ok = there(cut, s, q)
    return t[ok].max() if ok.any() else 0.


def places(high, x0, z0, box, level):
    """Eyes, on a grid, of those who stand at a height without being in a block: [n, 2]. `high` is columns, its corner at x0, z0."""
    out = []
    for z in np.arange(box[2], box[3], STEP) + .05:
        for x in np.arange(box[0], box[1], STEP) + .05:
            free = True
            for bz in range(math.floor(z - HALF - z0), math.floor(z + HALF - z0) + 1):
                for bx in range(math.floor(x - HALF - x0), math.floor(x + HALF - x0) + 1):
                    if 0 <= bz < high.shape[0] and 0 <= bx < high.shape[1] and high[bz, bx] > level:
                        free = False
            if free:
                out.append((x, z))
    return np.array(out).reshape(-1, 2)


# What can come before and after a piece, by its code without the choice of drawing: straight on, left, right, begins, ends, alone.
STRAIGHT, LEFT, RIGHT, BEGINS, ENDS, ALONE = range(6)
CELL = 8


def onto(grid, table, cx, cz):
    """Puts a table about a place of a grid, whose own middle is its middle; the higher counts."""
    h, w = table.shape
    z, x = grid.shape[0] // 2 + cz - h // 2, grid.shape[1] // 2 + cx - w // 2
    np.maximum(grid[z:z + h, x:x + w], table, grid[z:z + h, x:x + w])


def neighbours(code, codes):
    """[(piece, quarters clockwise, middle x, middle z)] for each two that can stand before and after it: each kind once on either side."""
    kind = code % 8
    before = [c for c in codes if c % 8 not in (ENDS, ALONE)] if kind not in (BEGINS, ALONE) else []
    after = [c for c in codes if c % 8 not in (BEGINS, ALONE)] if kind not in (ENDS, ALONE) else []
    # It comes in from the west; one before it is turned so that it goes out to the east, one after it so that it comes in from here.
    before = [(c, {LEFT: 1, RIGHT: -1}.get(c % 8, 0), -CELL, 0) for c in before]
    turned, x, z = {LEFT: (-1, 0, -CELL), RIGHT: (1, 0, CELL)}.get(kind, (0, CELL, 0))
    after = [(c, turned, x, z) for c in after]
    return [[s[i % len(s)] for s in (before, after) if s] for i in range(max(len(before), len(after), 1))]


def closed(solid, look, rim=False):
    """The tables {code: rows} of a cliff's pieces, with every block filled in which an eye on foot would look through the rock from
    inside, whatever stands before and after the piece. `look(code)` gives its faces. A `rim` of a crater has no cells: it lies where
    it likes, so it is looked at alone, and its code and 16 more is the one turned by an eighth."""
    tables = {int(c): np.array(r, float) for c, r in solid.items()}
    drawn = {c: about(look(c - 16), .5) if rim and c >= 16 else look(c) for c in tables}
    out = {}
    for code, table in tables.items():
        half, bad = table.shape[0] // 2, []                         # what is inside does not hang on the tables: one round is enough
        for near in [[]] if rim else neighbours(code, sorted(tables)):
            fs = drawn[code]
            for c, q, x, z in near:
                o, a, b, n, cut = about(drawn[c], q)
                fs = both(fs, (o + (x, 0, z), a, b, n, cut))
            grid = np.zeros((6 * half, 6 * half))
            onto(grid, table, 0, 0)
            for c, q, x, z in near:
                onto(grid, np.rot90(tables[c], -q), x, z)
            for up in sorted({0., *np.unique(table)} - {table.max()}):
                at = places(grid, -3 * half, -3 * half, (-half, half, -half, half), up)
                for eye in EYES if len(at) else ():
                    e = np.array([(x, up + eye, z) for x, z in at])
                    e = e[under(e, fs)]
                    bad += [(x, z, up, top(fs, x, z)) for x, _, z in e[inside(e, fs)[0] >= len(RAYS) // 2]]
        rows = [list(r) for r in solid[str(code)]]
        for x, z, up, rock in bad:
            k, i = math.floor(z) + half, math.floor(x) + half
            rows[k][i] = max(rows[k][i], math.ceil(up) + 2, round(rock))
        out[str(code)] = rows
    return out
