"""16x16 item icons. Drawings are rows of keys looked up in a legend; `_ink`
then closes the silhouette with a one-texel dark outline."""
from .paint import Face

KEYS = {".": None}
for _c, _r in (("s", "steel"), ("d", "slate"), ("b", "brass"), ("c", "copper"), ("l", "lime"),
               ("t", "terra"), ("w", "wood"), ("r", "rubber"), ("g", "glass"), ("f", "glow"),
               ("p", "cell"), ("q", "water"), ("k", "coal"), ("n", "stone"), ("v", "leaf")):
    for _i in range(4):
        KEYS[_c + str(_i)] = (_r, _i)


def draw(rows, x=1, y=1, **sub):
    """Rows of two-character keys, '..' clear. `sub` swaps a letter's ramp;
    the letters e (tier enamel) and a (accent) are always supplied that way."""
    f = Face(16, 16)
    for j, row in enumerate(rows):
        row = row.replace(" ", "")
        for i in range(0, len(row), 2):
            k = row[i:i + 2]
            if k == "..":
                continue
            f.set(x + i // 2, y + j, (sub[k[0]], int(k[1])) if k[0] in sub else KEYS[k])
    return _ink(f)


def _ink(f, ink=("rubber", 0)):
    edge = [(x, y) for y in range(16) for x in range(16) if f.px[y][x] is None and any(
        0 <= x + a < 16 and 0 <= y + b < 16 and f.px[y + b][x + a] for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)))]
    for x, y in edge:
        f.set(x, y, ink)
    return f


class Pen(Face):
    """A face with a few shape helpers for icons built from blocks."""

    def __init__(self):
        super().__init__(16, 16)

    def rect(self, *a):
        super().rect(*a)
        return self

    def slab(self, x, y, w, h, m, t=2):
        self.rect(x, y, w, h, (m, t))
        self.rect(x, y, w, 1, (m, min(3, t + 1)))
        if h > 2:
            self.rect(x, y + h - 1, w, 1, (m, max(0, t - 1)))
        return self

    def dot(self, x, y, m, t=3, w=1, h=1):
        self.rect(x, y, w, h, (m, t))
        return self

    def rows(self, x, y, rows, m, t=3):
        for j, r in enumerate(rows):
            for i, c in enumerate(r):
                if c == "#":
                    self.set(x + i, y + j, (m, t))
        return self

    def done(self):
        return _ink(self)


# ---- raw materials ----------------------------------------------------------
LUMP = (
    "............m3m3m2........",
    "........m3m3m2m2m2m1......",
    "......m3m2a3a2m2m1m1......",
    "....m3m2m2a2a1m1m1m0m2m1..",
    "....m2m2m2m1m1m1m0m3m2m1m0",
    "..m3m2m1m1m1m0m0m3a3a2m1m0",
    "m3m2a3a2m1m0m3m2m2a2a1m0..",
    "m2m2a2a1m1m0m2m2m1m1m0m0..",
    "m2m1m1m1m0m0m1m1m1m0m0....",
    "..m0m0m0m0....m0m0m0......",
)


def lump(m, a):
    return draw(LUMP, 1, 3, m=m, a=a)


def sheet(m, tier=None):
    """Two rolled plates lying flat, crossed, with a bolt hole in each corner."""
    p = Pen()
    p.slab(1, 9, 14, 5, m, 1)
    p.rect(1, 12, 14, 2, (m, 0))
    p.slab(2, 2, 12, 8, m)
    p.rect(2, 2, 1, 8, (m, 3))
    p.rect(13, 3, 1, 7, (m, 1))
    p.rect(2, 10, 12, 1, (m, 0))
    for x in (4, 11):
        for y in (4, 7):
            p.set(x, y, ("slate", 0))
    for i in range(4):
        p.set(6 + i, 7 - i, (m, 3))                     # one glint
    if tier:
        p.rect(2, 8, 12, 1, ("t%d" % tier, 3)).rect(2, 9, 12, 1, ("t%d" % tier, 2))
    return p.done()


def gear_icon(m="brass"):
    p = Pen()
    for x, y in ((3, 1), (9, 1), (3, 13), (9, 13)):
        p.rect(x, y, 3, 2, (m, 3 if y == 1 else 1))
    for x, y in ((1, 3), (1, 9), (13, 3), (13, 9)):
        p.rect(x, y, 2, 3, (m, 2 if x == 1 else 1))
    p.slab(3, 3, 10, 10, m)
    p.rect(3, 3, 1, 10, (m, 3))
    p.rect(5, 5, 6, 6, (m, 1))
    p.rect(6, 6, 4, 4, ("slate", 1))
    p.rect(6, 6, 4, 1, ("slate", 0))
    return p.done()


def cable():
    p = Pen()                                       # a coil on its side, tail loose
    for i in range(4):
        x = 2 + i * 3
        p.rect(x, 3, 2, 9, ("copper", 2))
        p.rect(x, 3, 1, 8, ("copper", 3))
        p.rect(x + 1, 10, 1, 2, ("copper", 1))
        if i < 3:
            p.dot(x + 2, 3, "copper", 1, 1, 1).dot(x + 2, 11, "copper", 0, 1, 1)
    p.rect(12, 12, 2, 2, ("copper", 2))
    return p.done()


def rods():
    p = Pen()
    for k, x in enumerate((1, 5, 9)):
        for i in range(10):
            p.rect(x + i // 2, 12 - i, 2, 1, ("steel", 2))
            p.set(x + i // 2, 12 - i, ("steel", 3))
        p.rect(x + 4, 2, 2, 1, ("steel", 1))
    return p.done()


def bricks():
    p = Pen()
    p.slab(4, 3, 8, 4, "lime").slab(1, 8, 7, 5, "lime").slab(9, 8, 6, 5, "lime")
    p.dot(5, 5, "lime", 1, 2).dot(3, 10, "lime", 1, 2).dot(11, 11, "lime", 1, 2)
    return p.done()


def logs():
    p = Pen()
    for y in (2, 6, 10):
        x = 1 if y != 6 else 3
        p.slab(x, y, 11, 4, "wood")
        p.rect(x + 9, y, 3, 4, ("wood", 3))
        p.rect(x + 10, y + 1, 1, 2, ("wood", 1))
        p.dot(x + 3, y + 2, "wood", 1, 3)
    return p.done()


def circuit(tier):
    """Enamelled board, brass traces; a taller package with each tier."""
    e = "t%d" % tier
    p = Pen()
    p.slab(1, 2, 14, 12, e, 2 if tier > 1 else 1)
    for x in range(2, 14, 2):
        p.dot(x, 13, "brass", 2)
    for y in (4, 7, 10):
        p.dot(2, y, "brass", 3, 3).dot(11, y, "brass", 3, 3)
    if tier == 1:
        p.slab(5, 5, 6, 5, "slate").dot(6, 6, "steel", 3)
    elif tier == 2:
        p.slab(4, 4, 4, 7, "slate").slab(9, 3, 4, 4, "slate").slab(9, 8, 4, 4, "copper")
    else:
        p.slab(4, 3, 8, 9, "slate", 1)
        for x in (5, 7, 9):
            p.rect(x, 4, 1, 7, ("steel", 3))
            p.rect(x + 1, 4, 1, 7, ("steel", 0))
        p.dot(12, 3, "glow", 3)
    return p.done()


# ---- research cards ---------------------------------------------------------
CARDS = {   # subject: (header ramp, 7x6 pictogram)
    "automation": ("brass", ("..#.#..", ".#####.", "##...##", "##...##", ".#####.", "..#.#..")),
    "logistic": ("terra", ("..#..#.", "..##.##", "#######", "#######", "..##.##", "..#..#.")),
    "military": ("coal", ("#######", "#..#..#", "#.###.#", "#..#..#", ".#...#.", "..###..")),
    "chemical": ("leaf", ("...#...", "..###..", ".#####.", "###.###", "##...##", ".#####.")),
    "production": ("copper", ("....##.", ".##.##.", ".##.##.", "#######", "#.#.#.#", "#######")),
    "utility": ("t2", ("....##.", "...##..", "..####.", "...##..", "..##...", "..#....")),
    "space": ("cell", ("...#...", "...#...", ".#####.", "...#...", "..#.#..", ".#...#.")),
    "metallurgic": ("t4", ("#.....#", "#######", ".#####.", ".#####.", "..###..", ".#####.")),
    "agricultural": ("moss", (".....##", "...####", "..###..", ".###...", ".#.....", "#......")),
    "electromagnetic": ("t3", (".#.#.#.", "#######", ".#.#.#.", ".#.#.#.", "#######", ".#.#.#.")),
    "cryogenic": ("water", ("#..#..#", ".#.#.#.", "..###..", "..###..", ".#.#.#.", "#..#..#")),
    "promethium": ("glow", (".#####.", "#.....#", "#.###.#", "#.###.#", "#.....#", ".#####.")),
}


def card(subject):
    """A punched dossier: clipped corner, coloured header, pictogram."""
    m, rows = CARDS[subject]
    p = Pen()
    p.rect(2, 1, 12, 14, ("t1", 2))
    p.rect(2, 1, 1, 14, ("t1", 3))
    p.rect(2, 14, 12, 1, ("t1", 0))
    p.rect(13, 3, 1, 12, ("t1", 1))
    p.rect(2, 1, 10, 3, (m, 2))
    p.rect(2, 1, 10, 1, (m, 3))
    for x, y in ((12, 1), (13, 1), (13, 2), (12, 2)):
        p.px[y][x] = None
    p.rect(12, 3, 2, 1, (m, 1))
    p.rows(4, 5, rows, m, 1)
    for x in (4, 6, 9):
        p.dot(x, 12, "slate", 1)
    return p.done()


# ---- machines, drawn as small elevations -------------------------------------
def belt(t):
    p, e = Pen(), "t%d" % t
    p.rect(3, 1, 10, 14, ("rubber", 2))
    for y in range(2, 15, 3):
        p.rect(3, y, 10, 1, ("rubber", 0))
    for x in (1, 13):
        p.rect(x, 1, 2, 14, (e, 2))
        p.rect(x, 1, 1, 14, (e, 3))
    for y in (3, 9):
        p.rows(4, y, ("...##...", "..####..", ".##..##.", "##....##"), e, 3 if t == 1 else 2)
    return p.done()


def under(t):
    p, e = Pen(), "t%d" % t
    p.rect(3, 8, 10, 7, ("rubber", 2))
    p.rect(3, 10, 10, 1, ("rubber", 0))
    p.rect(3, 13, 10, 1, ("rubber", 0))
    p.rows(5, 11, ("..##..", ".####.", "##..##"), e, 2)
    p.slab(1, 2, 14, 4, e)
    p.slab(1, 6, 2, 9, "steel").slab(13, 6, 2, 9, "steel")
    p.rect(3, 6, 10, 3, ("rubber", 0))
    return p.done()


def split(t):
    p, e = Pen(), "t%d" % t
    for x in (1, 9):
        p.rect(x, 1, 6, 14, ("rubber", 2))
        for y in (3, 12):
            p.rect(x, y, 6, 1, ("rubber", 0))
        p.rows(x + 1, 1, (".##.", "#..#"), e, 2).rows(x + 1, 13, (".##.", "#..#"), e, 2)
    p.rect(7, 1, 2, 14, ("steel", 2))
    p.slab(1, 5, 14, 6, e)
    p.slab(6, 6, 4, 4, "brass").dot(7, 7, "slate", 0, 2, 2)
    return p.done()


def arm(t, long=False, fuel=False, jaw="pinch"):
    p, e = Pen(), "t%d" % t
    p.slab(5, 12, 8, 3, e)
    p.slab(6, 10, 6, 2, "brass")
    p.slab(7, 5, 4, 5, "steel")
    if long:
        p.slab(5, 1, 10, 2, "brass").slab(1, 1, 5, 2, "steel", 3)      # high, two-stage
        p.slab(7, 0, 4, 4, e).slab(1, 3, 3, 2, e).dot(1, 5, "brass", 2, 1, 4).dot(3, 5, "brass", 2, 1, 4)
        p.slab(7, 4, 4, 6, "slate")
        return p.done()
    else:
        p.slab(3, 3, 11, 2, "steel", 3)
    p.slab(7, 2, 4, 4, e)
    p.slab(12, 2, 3, 4, "slate")
    if fuel:
        p.slab(11, 9, 4, 6, "terra").dot(12, 11, "glow", 3, 2, 2)
    if jaw == "pinch":
        p.slab(1, 5, 4, 2, e).dot(1, 7, "brass", 2, 1, 3).dot(4, 7, "brass", 2, 1, 3)
    elif jaw == "clam":
        p.slab(1, 5, 5, 2, e).dot(1, 7, "brass", 2, 2, 3).dot(4, 7, "brass", 2, 2, 3).dot(2, 9, "rubber", 2).dot(4, 9, "rubber", 2)
    else:
        p.slab(1, 5, 5, 2, e).slab(1, 7, 5, 2, "slate").dot(1, 9, "brass", 2).dot(5, 9, "brass", 2)
    return p.done()


def press(t):
    p, e = Pen(), "t%d" % t
    p.slab(1, 13, 14, 2, "slate")
    p.slab(2, 7, 12, 6, "steel")
    p.rect(2, 10, 12, 2, ("rubber", 1))
    p.rect(1, 7, 14, 2, (e, 2)), p.rect(1, 7, 14, 1, (e, 3))
    for i in range(t):
        x = {1: (6,), 2: (3, 9), 3: (2, 6, 10)}[t][i]
        p.slab(x, 4, 4, 3, "copper" if i == 1 else "brass")
        p.dot(x + 1, 3, "brass", 3).dot(x + 2, 5, "slate", 1)
    if t == 1:
        p.slab(3, 1, 10, 2, "steel").rect(3, 3, 1, 4, ("steel", 1)), p.rect(12, 3, 1, 4, ("steel", 1))
    return p.done()


def kiln():
    p = Pen()
    p.slab(1, 12, 14, 3, "lime")
    p.slab(2, 7, 12, 5, "terra").slab(4, 4, 8, 3, "terra")
    p.rect(2, 7, 12, 1, ("t1", 3))
    p.slab(9, 1, 3, 4, "terra").rect(8, 1, 5, 1, ("lime", 3))
    p.rect(5, 8, 6, 6, ("lime", 2)), p.rect(6, 9, 4, 5, ("glow", 2)), p.rect(6, 12, 4, 2, ("glow", 3)), p.rect(6, 9, 4, 1, ("glow", 0))
    for x, y in ((3, 9), (12, 10), (5, 5), (3, 11)):
        p.dot(x, y, "terra", 1)
    return p.done()


def converter():
    p = Pen()
    p.slab(1, 12, 14, 3, "slate").slab(2, 7, 12, 5, "steel").slab(3, 5, 10, 2, "steel")
    p.rect(1, 7, 14, 2, ("t2", 2)), p.rect(1, 7, 14, 1, ("t2", 3))
    for x in (4, 9):
        p.slab(x, 1, 3, 4, "slate").rect(x, 1, 3, 1, ("brass", 3))
    p.rect(4, 9, 8, 5, ("brass", 2)), p.rect(5, 10, 6, 4, ("glow", 2)), p.rect(5, 12, 6, 2, ("glow", 3))
    return p.done()


def coilfurnace():
    p = Pen()
    p.slab(1, 12, 14, 3, "slate").slab(2, 8, 12, 4, "steel")
    p.rect(1, 8, 14, 2, ("t3", 2)), p.rect(1, 8, 14, 1, ("t3", 3))
    for y in (2, 4, 6):
        p.rect(4, y, 8, 1, ("copper", 3)), p.rect(4, y + 1, 8, 1, ("copper", 1))
    p.rect(5, 1, 6, 1, ("glow", 3))
    p.slab(1, 4, 2, 4, "steel").slab(13, 4, 2, 4, "steel")
    return p.done()


def drill(t):
    p, e, m = Pen(), "t%d" % t, "wood" if t == 1 else "steel"
    p.rect(2, 6, 2, 9, (m, 2)), p.rect(12, 6, 2, 9, (m, 1)), p.rect(2, 6, 1, 9, (m, 3))
    p.slab(1, 5, 14, 2, e)
    p.slab(5, 2, 6, 3, "terra" if t == 1 else "slate")
    if t == 1:
        p.slab(10, 1, 2, 4, "slate").dot(6, 3, "glow", 3, 2, 1)
    else:
        p.slab(4, 1, 8, 1, "brass")
    p.rect(7, 7, 2, 8, ("steel", 1))
    for i, y in enumerate((7, 9, 11)):
        p.rect(5 + (i == 2), y, 6 - 2 * (i == 2), 1, ("steel", 3)), p.rect(6, y + 1, 5 - (i == 2), 1, ("steel", 1))
    return p.done()


def glasshouse():
    p = Pen()
    p.slab(1, 11, 14, 4, "lime").rect(1, 11, 14, 2, ("t2", 2)), p.rect(1, 11, 14, 1, ("t2", 3))
    p.rect(2, 5, 12, 6, ("glass", 1)), p.rect(4, 2, 8, 3, ("glass", 2)), p.rect(6, 1, 4, 1, ("brass", 3))
    for x in (2, 7, 13):
        p.rect(x, 5, 1, 6, ("brass", 2))
    p.rect(2, 5, 12, 1, ("brass", 3)), p.rect(4, 2, 1, 3, ("brass", 2)), p.rect(11, 2, 1, 3, ("brass", 2))
    p.rect(9, 7, 2, 2, ("glow", 2)), p.rect(4, 8, 2, 3, ("t3", 2)), p.dot(4, 6, "glass", 3).dot(5, 3, "glass", 3, 2)
    return p.done()


def chest(kind):
    from models.chests import ROLES
    p = Pen()
    if kind == "wooden-chest":
        p.slab(2, 7, 12, 7, "wood").slab(1, 3, 14, 4, "wood", 2).rect(2, 10, 12, 1, ("wood", 0))
        p.rect(4, 3, 1, 11, ("slate", 2)), p.rect(11, 3, 1, 11, ("slate", 2)), p.rect(7, 6, 2, 3, ("brass", 3))
        return p.done()
    lid = ROLES[kind][0] if kind in ROLES else "steel"
    p.slab(2, 9, 12, 5, "steel").rect(1, 9, 2, 6, ("slate", 2)), p.rect(13, 9, 2, 6, ("slate", 2))
    if kind in ROLES:
        p.slab(1, 1, 14, 8, lid)
        rows = ROLES[kind][2]
        p.rows(4, 2, rows, "slate", 0)
    else:
        p.slab(1, 3, 14, 5, lid).rect(3, 5, 10, 1, ("steel", 1))
        if kind == "steel-chest":
            p.rect(1, 7, 14, 2, ("t2", 2)), p.rect(1, 7, 14, 1, ("t2", 3)), p.rect(6, 2, 4, 1, ("brass", 3))
        p.rect(7, 8, 2, 3, ("brass", 3))
    return p.done()


def pole(kind):
    p = Pen()
    m, e = {"small": ("wood", "t1"), "medium": ("steel", "t2"), "big": ("steel", "t3")}[kind]
    if kind == "big":
        for y in range(5, 15):
            d = 1 + (y - 5) // 3
            p.rect(7 - d, y, 1, 1, (m, 3)), p.rect(8 + d, y, 1, 1, (m, 2))
            if y % 3 == 1:
                p.rect(7 - d, y, 2 + 2 * d, 1, ("slate", 3))
        p.slab(1, 4, 14, 2, m).slab(6, 1, 4, 3, m).rect(5, 6, 6, 1, (e, 2))
        xs, y = (2, 12), 2
    else:
        p.rect(7, 2, 2, 12, (m, 2)), p.rect(7, 2, 1, 12, (m, 3))
        p.slab(5, 13, 6, 2, "lime" if kind == "small" else "slate")
        p.slab(2, 5, 12, 2, m if kind == "small" else "slate").rect(6, 5, 4, 3, (e, 2))
        if kind == "medium":
            p.slab(4, 9, 8, 1, "slate").dot(4, 8, "lime", 3).dot(11, 8, "lime", 3)
        xs, y = (2, 12), 2
    for x in xs:
        p.rect(x, y, 2, 1, ("lime", 3)), p.rect(x, y + 1, 2, 1, ("lime", 1))
    return p.done()


def subst():
    p = Pen()
    p.slab(1, 13, 14, 2, "stone").slab(3, 6, 10, 7, "steel").rect(2, 7, 12, 2, ("t3", 2)), p.rect(2, 7, 12, 1, ("t3", 3))
    for x in (4, 7, 10):
        p.rect(x, 1 if x == 7 else 3, 2, 5 if x == 7 else 3, ("lime", 3)), p.rect(x, 4, 2, 1, ("brass", 1))
    p.rows(6, 9, ("..##", ".##.", "####", ".##."), "glow", 2)
    return p.done()


def solar():
    p = Pen()
    for i, y in enumerate((2, 6, 10)):
        p.slab(1, y, 14, 4, "cell", 1).rect(1, y + 3, 14, 1, ("steel", 2))
        for x in (5, 10):
            p.rect(x, y, 1, 3, ("steel", 1))
        p.dot(2 + i, y + 1, "cell", 3).dot(7 + i, y + 1, "cell", 3, 2)
    p.rect(3, 14, 2, 1, ("slate", 2)), p.rect(11, 14, 2, 1, ("slate", 2))
    return p.done()


def battery():
    p = Pen()
    p.slab(1, 13, 14, 2, "slate")
    for x in (2, 9):
        p.slab(x, 5, 5, 8, "water", 1).rect(x, 4, 5, 1, ("brass", 3)), p.rect(x + 1, 2, 3, 2, ("copper", 2)), p.dot(x + 1, 6, "water", 3, 1, 3)
    p.rect(3, 1, 10, 1, ("brass", 3)), p.rect(1, 9, 14, 2, ("t2", 2)), p.rect(1, 9, 14, 1, ("t2", 3))
    p.rect(7, 2, 2, 11, ("steel", 2)), p.rect(7, 2, 2, 2, ("glow", 3))
    return p.done()


def boil():
    p = Pen()
    p.slab(1, 13, 14, 2, "lime").slab(2, 9, 12, 4, "terra").slab(1, 4, 14, 5, "copper")
    p.rect(4, 3, 2, 7, ("t1", 2)), p.rect(10, 3, 2, 7, ("t1", 2)), p.slab(7, 1, 2, 3, "brass")
    p.rect(3, 10, 4, 3, ("glow", 2)), p.rect(9, 10, 4, 3, ("glow", 2)), p.rect(3, 12, 4, 1, ("glow", 3)), p.rect(9, 12, 4, 1, ("glow", 3))
    return p.done()


def engine():
    p = Pen()
    p.slab(1, 13, 14, 2, "slate").slab(1, 7, 6, 5, "steel").rect(2, 7, 1, 5, ("t1", 2)), p.rect(5, 7, 1, 5, ("t1", 2))
    p.rect(7, 9, 3, 1, ("steel", 3))
    p.rows(7, 4, ("..####..", ".######.", "##....##", "##.##.##", "##.##.##", "##....##", ".######.", "..####.."), "copper", 2)
    p.rows(7, 4, ("..####..", ".##"), "copper", 3).dot(10, 7, "brass", 3, 2, 2)
    return p.done()


def shorepump():
    p = Pen()
    p.slab(6, 13, 9, 2, "lime").slab(6, 6, 8, 7, "steel").rect(5, 5, 10, 2, ("t1", 2)), p.rect(5, 5, 10, 1, ("t1", 3))
    p.slab(6, 2, 8, 2, "brass").rect(9, 4, 2, 1, ("slate", 2)), p.slab(2, 7, 4, 3, "copper").slab(1, 7, 3, 6, "copper")
    p.rect(1, 13, 3, 2, ("slate", 1)), p.slab(8, 8, 4, 4, "brass").dot(9, 9, "slate", 0, 2, 2)
    return p.done()


def pipes(down=False):
    p = Pen()
    if down:
        p.slab(1, 11, 14, 4, "lime").slab(4, 5, 8, 6, "copper").slab(5, 1, 6, 4, "copper").rect(4, 1, 8, 2, ("brass", 2)), p.rect(4, 1, 8, 1, ("brass", 3))
        p.rows(5, 7, ("##..##", ".####.", "..##.."), "slate", 0)
        return p.done()
    p.slab(1, 5, 14, 6, "copper").rect(1, 9, 14, 2, ("copper", 1))
    for x in (1, 12):
        p.slab(x, 4, 3, 8, "brass")
    p.slab(6, 6, 4, 4, "water", 2)
    return p.done()


def tank():
    p = Pen()
    p.slab(1, 13, 14, 2, "stone").slab(2, 3, 12, 10, "steel").rect(4, 1, 8, 2, ("steel", 3)), p.rect(6, 1, 4, 1, ("brass", 3))
    p.rect(2, 4, 12, 2, ("t1", 2)), p.rect(2, 4, 12, 1, ("t1", 3)), p.rect(2, 10, 12, 1, ("slate", 2))
    p.rect(3, 6, 1, 7, ("steel", 3)), p.rect(12, 6, 2, 7, ("steel", 1)), p.rect(6, 7, 3, 5, ("brass", 2)), p.rect(7, 8, 1, 3, ("water", 3))
    return p.done()


def fuel(kind):
    p = Pen()
    if kind == "solid-fuel":                        # pressed briquette
        p.slab(2, 4, 12, 9, "coal", 2).rect(2, 7, 12, 2, ("glow", 1)), p.rect(2, 7, 12, 1, ("glow", 2))
        p.dot(4, 5, "coal", 3, 3).dot(10, 11, "coal", 0, 2)
    elif kind == "rocket-fuel":                     # canister
        p.slab(4, 4, 8, 10, "t4").rect(4, 4, 1, 10, ("t4", 3)), p.slab(6, 1, 4, 3, "brass").rect(4, 8, 8, 2, ("t1", 3))
        p.dot(7, 11, "glow", 3, 2, 2)
    else:                                           # shielded cell
        p.slab(3, 2, 10, 12, "slate").rect(5, 4, 6, 8, ("leaf", 3)), p.rect(5, 4, 2, 8, ("leaf", 2)), p.rect(3, 7, 10, 2, ("brass", 2))
    return p.done()


def missing():
    """Fallback: an untagged crate label with a query mark. Loud on purpose."""
    p = Pen()
    for y in range(1, 15):
        for x in range(1, 15):
            p.set(x, y, ("t4", 2) if (x + y) // 3 % 2 else ("t1", 3))
    p.rect(3, 3, 10, 10, ("rubber", 1))
    p.rows(5, 4, (".####.", "##..##", "....##", "...##.", "..##..", "......", "..##..", "..##.."), "t1", 3)
    return p.done()


def icons():
    out = {
        "missing": missing(),
        "iron-ore": lump("steel", "terra"), "copper-ore": lump("copper", "t2"), "coal": lump("coal", "coal"),
        "stone": lump("lime", "lime"), "uranium-ore": lump("stone", "leaf"),
        "iron-plate": sheet("steel"), "copper-plate": sheet("copper"), "steel-plate": sheet("slate", 2),
        "stone-brick": bricks(), "wood": logs(), "iron-gear-wheel": gear_icon(), "copper-cable": cable(), "iron-stick": rods(),
        "electronic-circuit": circuit(1), "advanced-circuit": circuit(2), "processing-unit": circuit(3),
        "burner-inserter": arm(1, fuel=True), "inserter": arm(1), "long-handed-inserter": arm(1, long=True),
        "fast-inserter": arm(2), "bulk-inserter": arm(3, jaw="clam"), "stack-inserter": arm(4, jaw="platen"),
        "stone-furnace": kiln(), "steel-furnace": converter(), "electric-furnace": coilfurnace(),
        "burner-mining-drill": drill(1), "electric-mining-drill": drill(2), "lab": glasshouse(),
        "small-electric-pole": pole("small"), "medium-electric-pole": pole("medium"), "big-electric-pole": pole("big"),
        "substation": subst(), "solar-panel": solar(), "accumulator": battery(), "boiler": boil(), "steam-engine": engine(),
        "offshore-pump": shorepump(), "pipe": pipes(), "pipe-to-ground": pipes(True), "storage-tank": tank(),
        "solid-fuel": fuel("solid-fuel"), "rocket-fuel": fuel("rocket-fuel"), "nuclear-fuel": fuel("nuclear-fuel"),
    }
    for t, n in ((1, ""), (2, "fast-"), (3, "express-"), (4, "turbo-")):
        out[n + "transport-belt"], out[n + "underground-belt"], out[n + "splitter"] = belt(t), under(t), split(t)
    for t in (1, 2, 3):
        out["assembling-machine-%d" % t] = press(t)
    for k in ("wooden-chest", "iron-chest", "steel-chest", "active-provider-chest", "passive-provider-chest",
              "storage-chest", "buffer-chest", "requester-chest"):
        out[k] = chest(k)
    for s in CARDS:
        out[s + "-science-pack"] = card(s)
    return out
