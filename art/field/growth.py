"""Things that grow, drawn on few quads: limbs and leaves as cut-out pictures on sheets.

A `Pic` is a picture made once: leaves are laid on it one by one, the lower ones first, so that
clusters overlap as they do on a tree. A sheet shows it on one side or on both. Nothing here
shades by geometry: the pictures carry their own light, from above, and the game adds none."""
import math
from kit.paint import Paint, hash_
from painters import h01, noise
from shapes import sheet

UPRIGHT = ("north", "south", "east", "west")


class Pic:
    """w by h places for (material, step from the middle tone) or None."""

    def __init__(self, w, h):
        self.w, self.h = w, h
        self.px = [[None] * w for _ in range(h)]

    def set(self, x, y, m, k):
        x, y = math.floor(x), math.floor(y)
        if 0 <= x < self.w and 0 <= y < self.h:
            self.px[y][x] = m, k

    def get(self, x, y):
        return self.px[y][x] if 0 <= x < self.w and 0 <= y < self.h else None

    def paint(self, mirrored=False):
        def fn(f):
            for y in range(min(f.h, self.h)):
                row = self.px[y][::-1] if mirrored else self.px[y]
                for x in range(min(f.w, self.w)):
                    c = row[x]
                    f.set(x, y, c and (tone(*c) if len(c) == 2 else c))
        return Paint(fn)

    def cut(self, keep):
        """Clear whatever `keep(x, y)` does not want."""
        for y in range(self.h):
            for x in range(self.w):
                if self.px[y][x] and not keep(x, y):
                    self.px[y][x] = None
        return self

    def rooted(self):
        """Clear what hangs in the air: keep only what is joined to the lowest row in use."""
        base = next((y for y in range(self.h - 1, -1, -1) if any(self.px[y])), 0)
        seen = {(x, base) for x in range(self.w) if self.px[base][x]}
        todo = list(seen)
        while todo:
            x, y = todo.pop()
            for p in ((x + a, y + b) for a in (-1, 0, 1) for b in (-1, 0, 1)):
                if p not in seen and self.get(*p):
                    seen.add(p)
                    todo.append(p)
        return self.cut(lambda x, y: (x, y) in seen)

    def under(self, other, dx=0, dy=0):
        """Lay another picture behind this one."""
        for y in range(other.h):
            for x in range(other.w):
                c, X, Y = other.px[y][x], x + dx, y + dy
                if c and 0 <= X < self.w and 0 <= Y < self.h and not self.px[Y][X]:
                    self.px[Y][X] = c
        return self


def tone(m, k):
    """A texel of a nine-tone ramp, k steps from its middle."""
    return m, max(0, min(8, math.floor(4 + k + .5)))


def jit(x, y, s, a=1.0):
    return (h01(x, y, s) - .5) * a


# ---- leaves -----------------------------------------------------------------------
# One leaf is a few texels: (dx, dy, step). Light comes from above and a little from the left.
LEAF = {
    "oak": ((0, 0, .9), (1, 0, .3), (0, 1, -.2), (1, 1, -1.0)),                         # blunt pairs
    "birch": ((0, 0, .8), (0, 1, -.5)),                                                 # small, hanging
    "hazel": ((0, 0, .8), (1, 0, .5), (2, 0, -.3), (0, 1, .1), (1, 1, -.4), (2, 1, -1.0)),
    "maple": ((1, 0, .9), (0, 1, .5), (1, 1, .3), (2, 1, -.4), (1, 2, -.9)),            # a star
    "poplar": ((0, 1, .2), (0, 0, .9), (1, 0, -.6)),
    "olive": ((0, 1, -.2), (1, 0, .9), (2, 0, .1)),                                     # narrow, tilted
    "thorn": ((0, 0, .8), (1, 0, .4), (2, 0, .0), (1, 1, -.9)),                         # flat feathers
    "larch": ((0, 0, .8), (1, 1, -.2), (-1, 1, -.4)),                                   # brushes
    "spruce": ((0, 0, .9), (-1, 1, .1), (1, 1, -.2), (0, 1, .4), (-1, 2, -.7), (1, 2, -1.0)),
}


def leaves(pic, m, leaf, seed, spots, r=5.0, squash=.75, n=None, rise=1.0, spread=1.5, fall=0.0, other=None, share=0.0):
    """Clusters of leaves at `spots`: (x, y, step) of each. A cluster is an uneven tuft, lit on its shoulder and
    dark beneath. `n` leaves to each. `other` is a second material that `share` of the leaves take."""
    shape = LEAF[leaf]
    n = n or round(r * r * .9)
    for i, (cx, cy, k0) in enumerate(sorted(spots, key=lambda s: -s[1])):
        got = []
        for j in range(n):
            a, q = math.tau * h01(j, i, seed), math.sqrt(h01(j, i, seed + 1))
            edge = r * (.72 + .5 * h01(int(a * 1.6), i, seed + 2))
            got.append((math.sin(a) * q * edge, math.cos(a) * q * edge * squash, j))
        for dx, dy, j in sorted(got, key=lambda g: -g[1]):                              # the upper leaves lie over the lower
            v = -dy / (r * squash)
            k = k0 + rise * v * spread - .35 * dx / r + jit(j, i, seed + 3, 1.1)
            mat = other if other and h01(j, i, seed + 4) < share else m
            for u, w, s in shape:
                pic.set(cx + dx + u, cy + dy + w + fall * abs(dx), mat, k + s)


def scatter(inside, w, h, step, seed, jitter=.8):
    """Spots about `step` apart, wherever `inside(x, y)` is true."""
    out = []
    for j in range(math.ceil(h / step) + 1):
        for i in range(math.ceil(w / step) + 1):
            x = (i + (.5 if j % 2 else 0) + jitter * (h01(i, j, seed) - .5)) * step
            y = (j + jitter * (h01(i, j, seed + 1) - .5)) * step
            if inside(x, y):
                out.append((x, y))
    return out


# ---- wood ---------------------------------------------------------------------------
def limb(pic, m, x, y, a, length, wide, seed, bend=0.0, rise=0.0, forks=3, split=(.35, .75), angle=38, thin=.62, least=.7, dark=0.0, tips=None, curl=.0):
    """A limb and its branches, in one plane. `a` is its direction in degrees from upright, clockwise.
    `rise` turns it back toward upright as it goes, `bend` to its side. `tips` collects the ends."""
    n = max(2, round(length))
    at = [split[0] + (split[1] - split[0]) * (i + .3 + .6 * h01(i, seed, 5)) / max(1, forks) for i in range(forks)]
    sent, side0 = 0, 1 if h01(seed, 9, 1) > .5 else -1
    for i in range(n):
        q = i / n
        a += bend + curl * (h01(i // 4, seed, 3) - .5) * 14 - rise * a * .02
        x += math.sin(math.radians(a))
        y -= math.cos(math.radians(a))
        w = max(least, wide * (1 - q * (1 - thin * .7)))
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        k = -w / 2
        while k <= w / 2 + 1e-6:
            lit = (.9 if k * (1 if c >= 0 else -1) < -w * .12 else -.9 if k * (1 if c >= 0 else -1) > w * .2 else 0) if w > 1.6 else 0
            if abs(s) > .7 and w > 1.6:                                                 # a level limb is lit along its top
                lit = .9 if k * (1 if s > 0 else -1) < 0 else -1.0
            px, py = x + k * c, y + k * s
            if not pic.get(math.floor(px), math.floor(py)) or lit > 0:
                pic.set(px, py, m, lit + jit(int(px), int(py) // 2, seed, 1.0) - .5 * q + dark)
            k += .5
        while sent < forks and q >= at[sent] and length > 5:
            side = side0 * (1 if sent % 2 else -1)
            limb(pic, m, x, y, a + side * angle * (.75 + .5 * h01(sent, seed, 6)), length * (1 - q) * (.72 + .35 * h01(sent, seed, 7)) + 2, w * thin, seed * 7 + sent + 1,
                 bend, rise, max(0, forks - 1), (.25, .8), angle, thin, least, dark, tips, curl)
            sent += 1
    if tips is not None:
        tips.append((x, y))


def bark(m, seed, lines=3.4, deep=2.2, streak=0, moss=None, foot=0.0):
    """Fissured bark, lit from the left; `moss` creeps up from the ground on it."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                up = f.h - 1 - y
                k = 1.1 * math.sin((x + .8) / f.w * math.pi) - .6 - .5 * x / f.w + jit(x, y // 2, seed, .8)
                lean = x + 3 * (noise(x, up, 9, seed + 5) - .5)
                c, col = math.floor(lean / lines), (lean / lines) % 1
                if col < .3 and h01(c, up // 6, seed) > .2:
                    k -= deep
                elif (up + 5 * c) % 11 == 0 and h01(c, up, seed + 1) > .4:
                    k -= deep * .7
                mat = m
                if moss and noise(x, up, 5, seed + 8) > .35 + up / max(1, foot):
                    mat, k = moss, k * .6 + .4
                f.set(x, y, tone(mat, k - (.9 if up < 2 else 0)))
    return Paint(fn)


def birchbark(m, scar, seed):
    """White bark with dark lenticels, black and split at the foot."""
    def fn(f):
        for y in range(f.h):
            for x in range(f.w):
                up = f.h - 1 - y
                k = 1.3 * math.sin((x + .7) / f.w * math.pi) - .5 - .8 * x / f.w + jit(x, y, seed, .5)
                low = noise(x, up, 6, seed) * 26
                band = h01(y // 2, seed, 3) > .72 and noise(x + 5 * h01(y // 2, seed, 4), y // 2, 3, seed) > .42
                f.set(x, y, tone(scar, k * .6 - .5) if up < low or band else tone(m, k))
    return Paint(fn)


# ---- sheets ---------------------------------------------------------------------------
C = 16                                              # the middle of a one-tile footprint


def turned(az):
    """Unit vector on the ground; 0 is north, 90 east."""
    a = math.radians(az)
    return math.sin(a), 0, -math.cos(a)


def post(p, lo, hi, paint, yaw=0, only=UPRIGHT, c=None, **kw):
    c = c if c is not None else (C, 0, C)
    b = p.box(lo, hi, paint, only=only, solid=False, rot=("y", yaw, c) if yaw else None, **kw)
    b.raw = True
    return b


def card(p, pic, az, x0=None, y0=0, c=None, back=True):
    """An upright sheet through the trunk, facing `az`: seen from there its left edge is at x0. Two quads."""
    c = c if c is not None else (C, C)
    x0 = -pic.w / 2 if x0 is None else x0
    n = turned(az)
    t = (n[2], 0, -n[0])                            # to the right, for one who looks at its face
    mid = x0 + pic.w / 2
    sheet(p, (c[0] + t[0] * mid, y0 + pic.h / 2, c[1] + t[2] * mid), t, (0, 1, 0), pic.w, pic.h, pic.paint(), pic.paint(True) if back else None).raw = True


def lean(p, pic, at, az, pitch, back=None, twist=0):
    """A sheet whose lower edge has its middle at `at`; it faces `az` and leans back `pitch` degrees from upright
    (90 lies flat, face up). `back` paints the other side: a Pic, True for the same picture, or None for nothing."""
    n, a = turned(az), math.radians(pitch)
    t = (n[2], 0, -n[0])
    u = (-n[0] * math.sin(a), math.cos(a), -n[2] * math.sin(a))
    if twist:
        q = math.radians(twist)
        t, u = tuple(t[i] * math.cos(q) + u[i] * math.sin(q) for i in range(3)), tuple(u[i] * math.cos(q) - t[i] * math.sin(q) for i in range(3))
    mid = tuple(at[i] + u[i] * pic.h / 2 for i in range(3))
    sheet(p, mid, t, u, pic.w, pic.h, pic.paint(), pic.paint(True) if back is True else back.paint(True) if back else None).raw = True
