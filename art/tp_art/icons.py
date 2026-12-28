"""16x16 item icons.

Anything that can be built is drawn from its own model (`from_model`), so the
icon and the machine always agree. Everything else is one of a few dark, worn
forms (lump, plate, coil, board, case, drum, shell...) in a given material.
"""
import math
from PIL import Image
from .paint import Face, _hash

SS = 4                      # samples per icon texel, each way


def from_model(m, shape=0):
    """The model seen from the south-east above, voted down to 16x16. Fire
    and tier paint count extra, so they survive the reduction."""
    faces = []
    for p in m.parts:
        if p.shapes is not None and shape not in p.shapes:
            continue
        for b in p.boxes:
            for d in ("up", "south", "east"):
                f = b.clean.get(d)
                if f is None and p.strip and d == "up":
                    f = Face(b.hi[0] - b.lo[0], b.hi[2] - b.lo[2], ("rubber", 2))
                if f:
                    faces.append((b, d, f))

    def corners(b):
        return [(2 * (x - z), x + z - 2 * y) for x in (b.lo[0], b.hi[0]) for y in (b.lo[1], b.hi[1]) for z in (b.lo[2], b.hi[2])]
    pts = [q for b, _, _ in faces for q in corners(b)]
    x0, x1 = min(p[0] for p in pts), max(p[0] for p in pts)
    y0, y1 = min(p[1] for p in pts), max(p[1] for p in pts)
    n = 16 * SS
    k = max(x1 - x0, y1 - y0) / (15.4 * SS)
    ox, oy = (x0 + x1) / 2 - n / 2 * k, (y0 + y1) / 2 - n / 2 * k
    buf, far = [None] * (n * n), [-1e9] * (n * n)
    for b, d, f in faces:
        q = corners(b)
        i0, i1 = int((min(p[0] for p in q) - ox) / k), int((max(p[0] for p in q) - ox) / k) + 2
        j0, j1 = int((min(p[1] for p in q) - oy) / k), int((max(p[1] for p in q) - oy) / k) + 2
        for j in range(max(0, j0), min(n, j1)):
            for i in range(max(0, i0), min(n, i1)):
                a, c = (ox + (i + .5) * k) / 2, oy + (j + .5) * k
                if d == "up":
                    y = b.hi[1]
                    x, z = (a + c + 2 * y) / 2, (c + 2 * y - a) / 2
                    u, v = x - b.lo[0], z - b.lo[2]
                elif d == "south":
                    z = b.hi[2]
                    x = a + z
                    y = (x + z - c) / 2
                    u, v = x - b.lo[0], b.hi[1] - y
                else:
                    x = b.hi[0]
                    z = x - a
                    y = (x + z - c) / 2
                    u, v = b.hi[2] - z, b.hi[1] - y
                if u < 0 or v < 0 or u >= f.w or v >= f.h:
                    continue
                t, depth = f.px[int(v)][int(u)], x + y + z
                if t and depth > far[j * n + i]:
                    far[j * n + i] = depth
                    buf[j * n + i] = t if d != "east" or t[0] == "glow" else (t[0], max(0, t[1] - 1))
    out = Face(16, 16)
    for y in range(16):
        for x in range(16):
            got = [buf[(y * SS + b) * n + x * SS + a] for b in range(SS) for a in range(SS)]
            got = [g for g in got if g]
            if len(got) < 6:
                continue
            votes = {}
            for r, t in got:
                votes.setdefault(r, []).append(t)
            r = max(sorted(votes), key=lambda q: len(votes[q]) * (3.5 if q == "glow" else 2.2 if q[0] == "t" and q[1:].isdigit() else 1))
            out.set(x, y, (r, round(sum(votes[r]) / len(votes[r]))))
    return out


# A face's corners top left, bottom left and top right, as seen from outside: 0 the least, 1 the greatest.
CORNERS = {"up": ((0, 1, 0), (0, 1, 1), (1, 1, 0)), "down": ((0, 0, 1), (0, 0, 0), (1, 0, 1)), "north": ((1, 1, 0), (1, 0, 0), (0, 1, 0)),
           "south": ((0, 1, 1), (0, 0, 1), (1, 1, 1)), "west": ((0, 1, 0), (0, 0, 0), (0, 1, 1)), "east": ((1, 1, 1), (1, 0, 1), (1, 1, 0))}


def turned(p, r):
    """`p` turned about the axis of a box's `rotation`."""
    n = math.sqrt(sum(a * a for a in r["axis"]))
    k = [a / n for a in r["axis"]]
    c, s = math.cos(math.radians(r["angle"])), math.sin(math.radians(r["angle"]))
    v = [a - b for a, b in zip(p, r["origin"])]
    dot = sum(a * b for a, b in zip(k, v))
    cross = k[1] * v[2] - k[2] * v[1], k[2] * v[0] - k[0] * v[2], k[0] * v[1] - k[1] * v[0]
    return [o + a * c + b * s + d * dot * (1 - c) for o, a, b, d in zip(r["origin"], v, cross, k)]


def from_tpmodel(j, pics, size=32, ss=5):
    """An approved model as a picture, from the same side as `from_model`, with parts as they were drawn."""
    base, lit, glass = (pics.get("machine/%s%s" % (j["name"], e)) for e in ("", "_e", "_g"))
    shape = 10 if j.get("shape_key") == "pipe" else 0
    quads = []
    for p in j["parts"]:
        if shape not in p.get("shapes", (shape,)):
            continue
        tex = pics["strip/" + j["strips"][p["strip"]]["texture"].split("/")[-1]] if p.get("strip") else base
        for b in p["boxes"]:
            for d, uv in b["faces"].items():
                c = [[b["to" if k else "from"][i] for i, k in enumerate(q)] for q in CORNERS[d]]
                if "rotation" in b:
                    c = [turned(q, b["rotation"]) for q in c]
                a, e, f = c
                s, t = [f[i] - a[i] for i in range(3)], [e[i] - a[i] for i in range(3)]
                n = t[1] * s[2] - t[2] * s[1], t[2] * s[0] - t[0] * s[2], t[0] * s[1] - t[1] * s[0]
                m = math.sqrt(sum(v * v for v in n)) or 1
                if sum(n) / m > .02:                    # faces us
                    shade = (n[0] ** 2 * .6 + n[2] ** 2 * .8 + n[1] ** 2 * (1 if n[1] > 0 else .5)) / m / m
                    quads.append((a, s, t, uv, tex, 1 if b.get("glow") else shade, not p.get("strip") and d in b.get("emissive", ()),
                                  not p.get("strip") and d in b.get("glass", ())))

    def flat(p):
        return 2 * (p[0] - p[2]), p[0] + p[2] - 2 * p[1]
    pts = [flat([a[i] + x * s[i] + y * t[i] for i in range(3)]) for a, s, t, *_ in quads for x in (0, 1) for y in (0, 1)]
    x0, x1 = min(p[0] for p in pts), max(p[0] for p in pts)
    y0, y1 = min(p[1] for p in pts), max(p[1] for p in pts)
    n = size * ss
    k = max(x1 - x0, y1 - y0) / (n - 1.2 * ss)
    ox, oy = (x0 + x1 - n * k) / 2, (y0 + y1 - n * k) / 2
    far, buf, panes = [-1e9] * (n * n), [None] * (n * n), []
    for a, s, t, (u0, v0, u1, v1), tex, shade, glows, clear in quads:
        p, q, r = flat(a), flat(s), flat(t)
        det = q[0] * r[1] - q[1] * r[0]
        if abs(det) < 1e-6:
            continue
        xs, ys = [p[0] + e for e in (0, q[0], r[0], q[0] + r[0])], [p[1] + e for e in (0, q[1], r[1], q[1] + r[1])]
        px, lx = tex.load(), lit.load() if glows and lit else None
        for y in range(max(0, int((min(ys) - oy) / k)), min(n, int((max(ys) - oy) / k) + 1)):
            for x in range(max(0, int((min(xs) - ox) / k)), min(n, int((max(xs) - ox) / k) + 1)):
                dx, dy = ox + (x + .5) * k - p[0], oy + (y + .5) * k - p[1]
                f, g = (dx * r[1] - dy * r[0]) / det, (dy * q[0] - dx * q[1]) / det
                if not (0 <= f < 1 and 0 <= g < 1):
                    continue
                depth, i = sum(a[e] + f * s[e] + g * t[e] for e in range(3)), y * n + x
                u, v = int(u0 + f * (u1 - u0)), int(v0 + g * (v1 - v0))
                if clear and glass and glass.getpixel((u, v))[3]:
                    panes.append((depth, i, glass.getpixel((u, v))))
                c = px[u, v]
                if c[3] and depth > far[i]:
                    far[i] = depth
                    light = lx[u, v] if lx else (0, 0, 0, 0)
                    buf[i] = light[:3] if light[3] else tuple(e * shade for e in c[:3])
    for depth, i, c in sorted(panes):
        if depth > far[i] and buf[i]:
            w = c[3] / 255
            buf[i] = tuple(o * (1 - w) + e * w for o, e in zip(buf[i], c))
    out = Image.new("RGBA", (size, size))
    for y in range(size):
        for x in range(size):
            got = [buf[(y * ss + b) * n + x * ss + a] for b in range(ss) for a in range(ss)]
            got = [g for g in got if g]
            if len(got) * 2 >= ss * ss:
                out.putpixel((x, y), (*(min(255, round(sum(g[i] for g in got) / len(got) * 1.12)) for i in range(3)), 255))
    return out


class Pen(Face):
    def __init__(self):
        super().__init__(16, 16)

    def rect(self, x, y, w, h, t):
        super().rect(x, y, w, h, t)
        return self

    def slab(self, x, y, w, h, m, t=2):
        """A solid block of something: lit top edge, dark right and foot."""
        self.rect(x, y, w, h, (m, t))
        self.rect(x, y, w - 1, 1, (m, min(3, t + 1)))
        self.rect(x + w - 1, y, 1, h, (m, max(0, t - 1)))
        if h > 2:
            self.rect(x, y + h - 1, w, 1, (m, max(0, t - 1)))
        return self

    def dot(self, x, y, m, t=3, w=1, h=1):
        return self.rect(x, y, w, h, (m, t))

    def rows(self, x, y, rows, m, t=3):
        for j, r in enumerate(rows):
            for i, c in enumerate(r):
                if c == "#":
                    self.set(x + i, y + j, (m, t))
        return self

    def wear(self, seed=0):
        """Chips and rust on paint and metal, then a dark contact edge."""
        for y in range(16):
            for x in range(16):
                t = self.px[y][x]
                if t and t[0] in ("iron", "olive", "ochre", "sage", "gun", "t1", "t2", "t3", "t4") and _hash(x, y, seed, 41) % 19 == 0:
                    self.set(x, y, ("rust", 1 + _hash(x, seed) % 2))
        for y in range(15, 0, -1):
            for x in range(16):
                if self.px[y][x] is None and self.px[y - 1][x]:
                    self.set(x, y, ("oil", 0))
        return self


def disc(p, cx, cy, r, m, t=2):
    for y in range(16):
        for x in range(16):
            dx, dy = x + .5 - cx, y + .5 - cy
            q = (dx * dx + dy * dy) ** .5
            if q <= r:
                p.set(x, y, (m, min(3, t + 1) if q > r - 1.2 and dx + dy < -1 else max(0, t - 1) if dx + dy > r * .8 else t))
    return p


# ---- forms -------------------------------------------------------------------
def lump(m, a=None, seed=0):
    """Broken rock in three pieces, with veins of the accent."""
    p = Pen()
    for cx, cy, r in ((9.5, 6, 4.2), (5, 9.5, 4.4), (11, 11, 3.8)):
        disc(p, cx, cy, r, m, 1)
        for i in range(-3, 3):
            p.set(int(cx + i), int(cy - 1 - (i % 3 == 0)), (m, 2 if i < 1 else 1))
    for i in range(7 if a else 0):
        x, y = 3 + _hash(seed, i, 1) % 10, 4 + _hash(seed, i, 2) % 9
        if p.px[y][x]:
            p.set(x, y, (a, 3))
            if p.px[y][x + 1]:
                p.set(x + 1, y, (a, 2))
    return p.wear(seed)


def powder(m, a=None):
    p = Pen()
    for j in range(8):
        p.rect(7 - j, 6 + j, 3 + 2 * j - (j == 7), 1, (m, 2 if j < 2 else 1))
    for i in range(14):
        x, y = 2 + _hash(i, 31) % 12, 7 + _hash(i, 32) % 7
        if p.px[y][x]:
            p.set(x, y, (a or m, 3))
    return p


def plate(m, mark=None):
    """Two hot-rolled plates, the upper one drilled."""
    p = Pen()
    p.slab(1, 9, 14, 5, m, 1).slab(2, 3, 12, 8, m, 2)
    for x, y in ((4, 5), (11, 5), (4, 8), (11, 8)):
        p.dot(x, y, "coal", 0)
    p.dot(6, 7, m, 3, 3).dot(7, 6, m, 3, 2)
    if mark:
        p.rect(2, 9, 12, 1, (mark, 2))
    return p.wear(len(m))


def bars(m):
    p = Pen()
    p.slab(1, 9, 7, 4, m, 1).slab(8, 9, 7, 4, m, 1).slab(4, 5, 8, 4, m, 2)
    return p.wear(3)


def wheel(m="iron"):
    p = Pen()
    for x, y, w, h in ((7, 1, 3, 14), (1, 7, 14, 3), (3, 3, 3, 3), (11, 3, 3, 3), (3, 11, 3, 3), (11, 11, 3, 3)):
        p.rect(x, y, w, h, (m, 1))
    disc(p, 8.5, 8.5, 5.4, m), disc(p, 8.5, 8.5, 2.6, "gun", 1), p.dot(8, 8, "coal", 0)
    return p.wear(5)


def coil(m, core="gun"):
    """A drum of wire, seen on end, one tail loose."""
    p = Pen()
    disc(p, 7.5, 7.5, 6.6, m, 2)
    for r in (5.4, 3.8):
        for y in range(16):
            for x in range(16):
                if abs(((x - 7) ** 2 + (y - 7) ** 2) ** .5 - r) < .5:
                    p.set(x, y, (m, 0))
    disc(p, 7.5, 7.5, 2.2, core, 1)
    return p.rect(12, 11, 2, 1, (m, 3)).rect(13, 12, 2, 2, (m, 2))


def rods(m):
    p = Pen()
    for x in (1, 5, 9):
        for i in range(11):
            p.rect(x + i // 2, 13 - i, 2, 1, (m, 2)).set(x + i // 2, 13 - i, (m, 3))
    return p.wear(2)


def board(tier, chips=1):
    """A circuit card in tier enamel; bigger packages up the range."""
    p = Pen()
    p.slab(1, 2, 14, 12, "t%d" % tier, 1)
    for x in range(2, 14, 2):
        p.dot(x, 13, "worn", 2)
    for y in (4, 7, 10):
        p.dot(2, y, "worn", 2, 3).dot(11, y, "worn", 2, 3)
    if chips == 1:
        p.slab(5, 5, 6, 5, "gun", 1)
    elif chips == 2:
        p.slab(4, 4, 4, 7, "gun", 1).slab(9, 3, 4, 4, "gun", 1).slab(9, 8, 4, 4, "rust", 1)
    else:
        p.slab(4, 3, 8, 9, "gun", 1)
        for x in (5, 7, 9):
            p.rect(x, 4, 1, 7, ("iron", 3))
        p.dot(12, 3, "glow", 2)
    return p.wear(tier)


CARGO = {   # research cases: paint, stencil
    "automation": ("ochre", ("..#.#..", ".#####.", "##...##", "##...##", ".#####.", "..#.#..")),
    "logistic": ("t4", ("..#..#.", "..##.##", "#######", "#######", "..##.##", "..#..#.")),
    "military": ("coal", ("#######", "#..#..#", "#.###.#", "#..#..#", ".#...#.", "..###..")),
    "chemical": ("olive", ("...#...", "..###..", ".#####.", "###.###", "##...##", ".#####.")),
    "production": ("rust", ("....##.", ".##.##.", ".##.##.", "#######", "#.#.#.#", "#######")),
    "utility": ("t2", ("....##.", "...##..", "..####.", "...##..", "..##...", "..#....")),
    "space": ("cell", ("...#...", "...#...", ".#####.", "...#...", "..#.#..", ".#...#.")),
    "metallurgic": ("scale", ("#.....#", "#######", ".#####.", ".#####.", "..###..", ".#####.")),
    "agricultural": ("scrub", (".....##", "...####", "..###..", ".###...", ".#.....", "#......")),
    "electromagnetic": ("t3", (".#.#.#.", "#######", ".#.#.#.", ".#.#.#.", "#######", ".#.#.#.")),
    "cryogenic": ("frost", ("#..#..#", ".#.#.#.", "..###..", "..###..", ".#.#.#.", "#..#..#")),
    "promethium": ("raw", (".#####.", "#.....#", "#.###.#", "#.###.#", "#.....#", ".#####.")),
}


def case(subject):
    """A steel sample case: painted lid, stencil, two latches."""
    m, rows = CARGO[subject]
    p = Pen()
    p.rect(6, 1, 4, 1, ("worn", 2)).dot(5, 2, "worn", 1).dot(10, 2, "worn", 1)
    p.slab(1, 3, 14, 11, "iron", 1).slab(2, 4, 12, 8, m, 1 if m != "coal" else 2)
    p.rows(4, 5, rows, *(("coal", 1) if m == "frost" else ("bone", 2)))
    p.dot(3, 12, "worn", 3, 2, 2).dot(11, 12, "worn", 3, 2, 2)
    return p.wear(ord(subject[0]))


def module(m, level):
    """A plug-in cartridge: paint tells the kind, bars tell the level."""
    p = Pen()
    p.slab(2, 2, 12, 11, "gun", 2).slab(3, 3, 10, 6, m, 2)
    for i in range(level):
        p.rect(4 + i * 3, 4, 2, 4, ("bone", 2))
    p.rect(3, 10, 10, 2, ("coal", 1)).dot(12, 10, "glow", 2)
    for x in range(3, 13, 2):
        p.rect(x, 13, 1, 2, ("worn", 2))
    return p.wear(level)


def drum(m):
    """A steel drum; the paint band is the contents."""
    p = Pen()
    p.slab(3, 2, 10, 12, "iron", 2).rect(3, 1, 10, 2, ("iron", 3)).rect(4, 2, 8, 1, ("gun", 1))
    p.rect(3, 6, 10, 4, (m, 2)).rect(3, 6, 10, 1, (m, 3))
    p.rect(2, 5, 12, 1, ("iron", 1)).rect(2, 10, 12, 1, ("iron", 1))
    return p.wear(7)


def vessel(m, hot=False):
    """Fluid: a caged sight vessel, filled and tinted."""
    p = Pen()
    p.rect(6, 1, 4, 2, ("worn", 1)).slab(3, 3, 10, 11, "gun", 1)
    p.rect(4, 4, 8, 9, (m, 1)).rect(4, 4, 8, 2, ("glass", 1)).rect(4, 6, 8, 1, (m, 3)).rect(5, 8, 2, 4, (m, 2))
    p.rect(3, 9, 10, 1, ("iron", 2))
    if hot:
        p.dot(9, 8, "glow", 3, 2).dot(6, 11, "glow", 2, 3)
    return p


def rounds(m, tip="worn"):
    """Three cartridges in a clip."""
    p = Pen()
    for x in (2, 6, 10):
        p.slab(x, 5, 3, 8, m, 2).rect(x, 3, 3, 2, (tip, 2)).dot(x + 1, 2, tip, 3)
    return p.slab(1, 11, 14, 3, "gun", 1).wear(4)


def shell(m, tip="iron", fat=2):
    p = Pen()
    x, w = 7 - fat, 2 * fat + 2
    p.slab(x, 7, w, 7, m, 2).slab(x, 4, w, 3, tip, 2).rect(x + 1, 2, w - 2, 2, (tip, 2)).dot(7, 1, tip, 1, 2)
    p.rect(x, 8, w, 1, ("gun", 0)).rect(x - (fat < 3), 13, w + 2 * (fat < 3), 1, ("worn", 1))
    return p.wear(fat)


def missile(m):
    p = Pen()
    for i in range(9):                                  # lying on a diagonal
        c = "iron" if i < 6 else m
        p.rect(3 + i, 11 - i, 3, 2, (c, 2)).set(3 + i, 11 - i, (c, 3))
    p.rect(1, 10, 3, 2, (m, 1)).rect(4, 13, 2, 2, (m, 1)).dot(12, 2, m, 3, 2).dot(2, 13, "glow", 2)
    return p.wear(6)


def bomb(m, a="gun"):
    p = Pen()
    disc(p, 8, 9, 5.6, m, 1)
    return p.rect(6, 1, 4, 3, ("worn", 1)).rect(10, 2, 3, 1, ("worn", 2)).rect(3, 8, 10, 2, (a, 2)).wear(8)


def gun(m, long=0, mag=True, tip="iron"):
    p = Pen()
    p.slab(1, 5, 9, 4, m, 1).rect(10, 6, 2 + min(3, long), 2, (tip, 2)).slab(2, 9, 3, 5, "wood", 2)
    if mag:
        p.slab(7, 9, 3, 4, "gun", 2)
    if long > 1:
        p.slab(9, 4, 4, 4, m, 2)
    return p.wear(long)


def vest(m, level):
    p = Pen()
    p.slab(3, 3, 10, 11, m, 1).rect(1, 3, 3, 5, (m, 2)).rect(12, 3, 3, 5, (m, 1)).rect(6, 2, 4, 3, None)
    p.rect(4, 8, 8, 1, ("coal", 0)).rect(4, 11, 8, 1, ("coal", 0))
    for i in range(level):
        p.dot(5 + 2 * i, 9, "worn", 3, 1, 2)
    return p.wear(level)


def unit(m, rows, level=1):
    """Rack equipment: a painted face with a stencil and level bars."""
    p = Pen()
    p.slab(1, 2, 14, 12, "gun", 2).slab(2, 3, 12, 8, m, 1).rows(4, 4, rows, "bone", 2)
    for i in range(level):
        p.dot(3 + 3 * i, 12, "worn", 3, 2)
    return p.dot(12, 12, "glow", 2).wear(level + 3)


def clipboard(m, rows):
    p = Pen()
    p.slab(2, 2, 12, 13, "wood", 1).rect(3, 4, 10, 10, ("dust", 2)).rect(5, 1, 6, 3, ("worn", 1))
    return p.rows(4, 6, rows, m, 1)


def fruit(m, leaf="leaf"):
    p = Pen()
    disc(p, 7.5, 9.5, 5, m, 1)
    return p.rect(7, 3, 1, 3, ("wood", 2)).rect(8, 3, 4, 2, (leaf, 2)).dot(5, 8, m, 3, 2)


def carcass():
    p = Pen()                                           # a gutted river fish
    return p.slab(2, 6, 9, 5, "chitin", 2).rect(3, 9, 7, 2, ("bone", 1)).rect(11, 7, 2, 3, ("chitin", 1)).rect(13, 5, 2, 7, ("chitin", 2)).dot(3, 7, "coal", 0)


def tray(m):
    p = Pen()
    return p.slab(2, 7, 12, 7, "iron", 1).rect(3, 5, 10, 3, (m, 1)).dot(4, 5, m, 3, 3).dot(9, 6, m, 2, 3).wear(1)


def seed(m):
    p = Pen()
    for x, y in ((3, 4), (8, 3), (5, 9), (10, 8)):
        p.slab(x, y, 3, 4, m, 2)
    return p


def frame(m="iron", core="gun"):
    """Sub-assemblies: engine blocks, airframes, rocket sections."""
    p = Pen()
    p.slab(1, 6, 14, 8, m, 1).slab(3, 3, 4, 4, core, 2).slab(9, 3, 4, 4, core, 2)
    p.rect(2, 9, 12, 1, ("coal", 0))
    for x in (3, 7, 11):
        p.dot(x, 11, "worn", 2, 2, 2)
    return p.wear(9)


def cell(m, body="gun"):
    p = Pen()
    p.slab(4, 2, 8, 12, body, 2).rect(6, 1, 4, 1, ("worn", 2)).rect(5, 5, 6, 6, (m, 2)).rect(5, 5, 2, 6, (m, 1)).rect(4, 8, 8, 1, ("iron", 1))
    return p.wear(2)


def logs():
    p = Pen()
    for x, y in ((1, 9), (6, 9), (4, 4)):
        p.slab(x, y, 8, 5, "wood", 2).rect(x + 6, y + 1, 2, 3, ("wood", 3)).dot(x + 6, y + 2, "wood", 1)
    return p


def blocks(m):
    return Pen().slab(4, 3, 8, 4, m).slab(1, 8, 7, 5, m, 1).slab(9, 8, 6, 5, m, 1).wear(6)


def slabs(m, a=None):
    p = Pen()
    p.slab(1, 3, 14, 11, m, 1).rect(1, 3, 14, 7, (m, 2)).rect(7, 3, 1, 7, (m, 0)).rect(1, 6, 14, 1, (m, 0))
    if a:
        for x in range(1, 15):
            if (x // 2) % 2:
                p.rect(x, 11, 1, 2, (a, 2))
    return p.wear(3)


def track(ramped=False):
    p = Pen()
    for y in range(2, 15, 4):
        p.slab(2, y, 12, 2, "wood", 2)
    for x in (4, 10):
        p.rect(x, 1, 2, 14, ("rust", 2)).rect(x, 1, 1, 14, ("iron", 3))
    if ramped:
        p.rect(1, 11, 14, 4, ("conc", 2)).rect(1, 11, 14, 1, ("conc", 3))
    return p.wear(1)


def missing():
    """No icon yet: a tag wired to an empty crate."""
    p = Pen()
    p.slab(1, 1, 14, 14, "gun", 1).slab(3, 3, 10, 10, "t4", 2)
    return p.rows(5, 4, (".####.", "##..##", "....##", "...##.", "..##..", "......", "..##..", "..##.."), "bone", 3)


# ---- the list ----------------------------------------------------------------
FLUIDS = {"water": "water", "steam": "frost", "sulfuric-acid": "acid", "crude-oil": "coal", "heavy-oil": "scale", "light-oil": "ochre", "petroleum-gas": "raw",
          "lubricant": "olive", "ammoniacal-solution": "cell", "ammonia": "sage", "fluorine": "scrub", "fluoroketone-cold": "t2", "fluoroketone-hot": "t4",
          "holmium-solution": "raw", "electrolyte": "t3", "lithium-brine": "bone", "lava": "rust", "molten-iron": "iron", "molten-copper": "rust",
          "thruster-fuel": "ochre", "thruster-oxidizer": "frost", "fusion-plasma": "raw", "fluid-unknown": "gun"}
HOT = ("lava", "molten-iron", "molten-copper", "fusion-plasma")
BOLT = ("....##.", "...##..", "..####.", "...##..", "..##...")
CROSS = (".#...#.", "..#.#..", "...#...", "..#.#..", ".#...#.")
SQUARE = ("#######", "#.....#", "#.....#", "#######")
ARROW = ("...#...", "..###..", ".#####.", "...#...", "...#...")
WAVE = (".##..##", "#..##..", ".......", ".##..##", "#..##..")
DIGITS = (("###", "#.#", "#.#", "#.#", "###"), ("##.", ".#.", ".#.", ".#.", "###"), ("###", "..#", "###", "#..", "###"), ("###", "..#", "###", "..#", "###"),
          ("#.#", "#.#", "###", "..#", "..#"), ("###", "#..", "###", "..#", "###"), ("###", "#..", "###", "#.#", "###"), ("###", "..#", "..#", "..#", "..#"),
          ("###", "#.#", "###", "#.#", "###"), ("###", "#.#", "###", "..#", "###"))

# form -> {item: arguments}
TABLE = {
    lump: {"iron-ore": ("iron", "rust", 1), "copper-ore": ("scale", "t2", 2), "coal": ("coal", None, 3), "stone": ("stone", None, 4), "uranium-ore": ("stone", "acid", 5),
           "tungsten-ore": ("chitin", "cell", 6), "calcite": ("bone", "frost", 7), "holmium-ore": ("raw", "bone", 8), "scrap": ("rust", "worn", 9), "ice": ("frost", None, 10),
           "lithium": ("frost", "bone", 11), "metallic-asteroid-chunk": ("iron", "worn", 12), "carbonic-asteroid-chunk": ("coal", "gun", 13),
           "oxide-asteroid-chunk": ("frost", "water", 14), "promethium-asteroid-chunk": ("raw", "glow", 15), "uranium-235": ("acid", "bone", 16), "uranium-238": ("olive", "acid", 17)},
    powder: {"sulfur": ("acid",), "carbon": ("coal", "gun"), "spoilage": ("scrub", "earth"), "nutrients": ("ochre", "leaf"), "landfill": ("earth", "stone")},
    plate: {"iron-plate": ("iron",), "copper-plate": ("rust",), "steel-plate": ("gun", "worn"), "holmium-plate": ("raw",), "lithium-plate": ("frost",), "tungsten-plate": ("chitin",), "low-density-structure": ("sage", "rust")},
    bars: {"plastic-bar": ("bone",), "tungsten-carbide": ("chitin",), "superconductor": ("t3",), "solid-fuel": ("coal",), "explosives": ("t4",), "cliff-explosives": ("rust",)},
    coil: {"copper-cable": ("rust",), "carbon-fiber": ("coal", "iron"), "red-wire": ("t4",), "green-wire": ("leaf",), "copper-wire": ("rust", "iron")},
    wheel: {"iron-gear-wheel": (), "coin": ("ochre",)},
    rods: {"iron-stick": ("iron",)},
    logs: {"wood": ()},
    blocks: {"stone-brick": ("stone",)},
    board: {"electronic-circuit": (1,), "advanced-circuit": (2, 2), "processing-unit": (3, 3), "quantum-processor": (4, 3)},
    frame: {"engine-unit": ("iron",), "electric-engine-unit": ("olive", "rust"), "flying-robot-frame": ("sage", "worn"), "rocket-part": ("ochre", "iron")},
    cell: {"battery": ("rust",), "supercapacitor": ("t3",), "uranium-fuel-cell": ("acid",), "depleted-uranium-fuel-cell": ("coal",), "fusion-power-cell": ("raw", "sage"), "tesla-ammo": ("t2",)},
    drum: {"barrel": ("gun",), "flamethrower-ammo": ("t4",)},
    slabs: {"concrete": ("conc",), "hazard-concrete": ("conc", "ochre"), "refined-concrete": ("stone",), "refined-hazard-concrete": ("stone", "ochre"), "foundation": ("iron",), "ice-platform": ("frost",),
            "space-platform-foundation": ("sage",), "artificial-yumako-soil": ("earth", "raw"), "overgrowth-yumako-soil": ("scrub", "raw"), "artificial-jellynut-soil": ("earth", "frost"), "overgrowth-jellynut-soil": ("scrub", "frost")},
    fruit: {"yumako": ("raw",), "jellynut": ("frost",), "biter-egg": ("bone", "raw"), "pentapod-egg": ("chitin", "raw")},
    carcass: {"raw-fish": ()},
    seed: {"yumako-seed": ("raw",), "jellynut-seed": ("frost",), "tree-seed": ("wood",)},
    tray: {"yumako-mash": ("raw",), "jelly": ("frost",), "bioflux": ("leaf",), "iron-bacteria": ("iron",), "copper-bacteria": ("rust",)},
    rounds: {"firearm-magazine": ("ochre",), "piercing-rounds-magazine": ("ochre", "iron"), "uranium-rounds-magazine": ("ochre", "acid"), "shotgun-shell": ("t4", "ochre"), "piercing-shotgun-shell": ("t4", "iron")},
    shell: {"cannon-shell": ("ochre",), "explosive-cannon-shell": ("ochre", "t4"), "uranium-cannon-shell": ("ochre", "acid"), "explosive-uranium-cannon-shell": ("t4", "acid"), "artillery-shell": ("olive", "iron", 4),
            "railgun-ammo": ("frost", "gun", 1), "rocket-fuel": ("t4", "worn", 3), "nuclear-fuel": ("acid", "gun", 3)},
    missile: {"rocket": ("olive",), "explosive-rocket": ("t4",), "atomic-bomb": ("acid",), "capture-robot-rocket": ("t3",)},
    bomb: {"grenade": ("olive",), "cluster-grenade": ("olive", "t4"), "poison-capsule": ("scrub", "acid"), "slowdown-capsule": ("cell", "frost"), "defender-capsule": ("iron", "t1"), "distractor-capsule": ("iron", "t2"), "destroyer-capsule": ("iron", "t4")},
    gun: {"pistol": ("gun", 0, False), "submachine-gun": ("gun", 1), "shotgun": ("wood", 3, False), "combat-shotgun": ("olive", 3), "flamethrower": ("t4", 2, True, "coal"), "rocket-launcher": ("olive", 3, False),
          "railgun": ("frost", 3, False), "teslagun": ("t2", 2), "tank-machine-gun": ("iron", 2), "vehicle-machine-gun": ("iron", 1), "tank-flamethrower": ("rust", 2), "tank-cannon": ("iron", 3, False), "artillery-wagon-cannon": ("olive", 3, True),
          **{"spidertron-rocket-launcher-%d" % i: ("ochre", 3, i % 2 == 0) for i in range(1, 5)}},
    vest: {"light-armor": ("wood", 0), "heavy-armor": ("iron", 1), "modular-armor": ("sage", 2), "power-armor": ("ochre", 3), "power-armor-mk2": ("t2", 3), "mech-armor": ("t4", 4)},
    unit: {"repair-pack": ("sage", CROSS), "discharge-defense-remote": ("t2", BOLT), "artillery-targeting-remote": ("olive", CROSS),
           **{n + "-equipment": a for n, a in {
               "battery": ("rust", SQUARE, 1), "battery-mk2": ("rust", SQUARE, 2), "battery-mk3": ("rust", SQUARE, 3), "belt-immunity": ("gun", WAVE), "discharge-defense": ("t2", BOLT),
               "energy-shield": ("cell", CROSS, 1), "energy-shield-mk2": ("cell", CROSS, 2), "exoskeleton": ("ochre", ARROW), "fission-reactor": ("acid", SQUARE), "fusion-reactor": ("raw", SQUARE, 2), "night-vision": ("leaf", WAVE),
               "personal-laser-defense": ("t4", BOLT), "personal-roboport": ("sage", ARROW, 1), "personal-roboport-mk2": ("sage", ARROW, 2), "solar-panel": ("cell", SQUARE), "electric-energy-interface": ("t1", BOLT), "toolbelt": ("wood", WAVE)}.items()}},
    clipboard: {"blueprint": ("cell", SQUARE), "blueprint-book": ("cell", WAVE), "deconstruction-planner": ("t4", CROSS), "upgrade-planner": ("olive", ARROW), "copy-paste-tool": ("gun", SQUARE), "cut-paste-tool": ("rust", SQUARE),
                "selection-tool": ("gun", CROSS), "spidertron-remote": ("ochre", ARROW), **{"parameter-%d" % i: ("coal", ("", *("  " + r for r in g))) for i, g in enumerate(DIGITS)}},
    module: {"empty-module-slot": ("gun", 0), **{k + "-module" + ("-%d" % n if n > 1 else ""): (m, n) for k, m in (("speed", "t2"), ("efficiency", "olive"), ("productivity", "t4"), ("quality", "t3")) for n in (1, 2, 3)}},
    case: {"science": ("space",), "space-platform-starter-pack": ("logistic",), **{s + "-science-pack": (s,) for s in CARGO}},
    missing: {"missing": (), "item-unknown": (), "no-item": ()},
    track: {"rail": (), "rail-ramp": (True,)},
}


def model_icon(m):
    f = from_model(m, 10 if m.shape_key == "pipe" else 0)
    if m.name.startswith("assembling-machine-"):        # same silhouette: count the pips
        n = int(m.name[-1])
        f.rect(0, 12, 1 + 4 * n, 4, ("oil", 0))
        for i in range(n):
            f.rect(1 + 4 * i, 13, 3, 2, ("t%d" % n, 3))
    return f


def icons(drawn, aliases, no_icon):
    """`drawn` is {name: model_icon}; names in `no_icon` are not items."""
    out = {n: f for n, f in drawn.items() if n not in no_icon and not n.startswith("kit-")}
    for a, t in aliases.items():
        if t["model"] in out and a not in no_icon:
            out[a] = out[t["model"]]
    for form, items in TABLE.items():
        for name, args in items.items():
            out[name] = form(*args)
    for n, m in FLUIDS.items():
        out[n] = vessel(m, n in HOT)
        out[n + "-barrel"] = drum(m)
    return out
