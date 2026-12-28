"""Floors in the world: ground made of floors and grass, approved machines on it, seen
from anywhere. The floor is laid here by exactly the rules in notes.md."""
import sys
from functools import lru_cache
from pathlib import Path
sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "art/explore/_shared2"))
import present as P                                              # noqa: E402
import render as R                                               # noqa: E402
from PIL import Image, ImageChops, ImageDraw                     # noqa: E402

M = ROOT / "local/art-directions/fp-floors/models"
SHEETS = ROOT / "local/art-directions/fp-floors/sheets"
RANK = {None: 0, "stone-brick": 1, "concrete": 2, "hazard-concrete": 2, "refined-concrete": 3, "refined-hazard-concrete": 3}
W_EDGE = {"stone-brick": 6, "concrete": 5, "hazard-concrete": 5, "refined-concrete": 3, "refined-hazard-concrete": 3}
SRC = {"stone-furnace": "fp-stone-furnace-b", "steel-furnace": "fp-steel-furnace-d", "beacon": "fp-beacon-a", "pipe": "fp-pipe-c", "stone-wall": "fp-stone-wall-d",
       "small-electric-pole": "fp-small-electric-pole", "medium-electric-pole": "fp-medium-electric-pole", "roboport": "fp-roboport-b", "accumulator": "fp-accumulator",
       "solar-panel": "fp-solar-panel", "gun-turret": "fp-gun-turret", "steam-engine": "fp-steam-engine", "boiler": "fp-boiler", "radar": "fp-radar",
       "fast-transport-belt": "fp-belt-tiers", "splitter": "fp-splitters", "steam-turbine": "fp-steam-turbine", "small-lamp": "fp-circuit-fixtures",
       "requester-chest": "fp-robot-chests-b", "passive-provider-chest": "fp-robot-chests-b"}


def patch(bx, bz):
    return (bx + 2 * bz) & 3


@lru_cache(None)
def lib(name):
    return P.load(SRC.get(name, "bw-field"))


@lru_cache(None)
def png(f):
    return Image.open(M / (f + ".png")).convert("RGBA")


def split(name):
    """A hazard floor may say which way it leans: `hazard-concrete/right`."""
    n, _, hand = (name or "").partition("/")
    return n or None, hand


def tile_image(at, x, z):
    """The top of the floor at tile (x, z); `at(x, z)` names the floor there, or None."""
    name, hand = split(at(x, z))
    k = patch(x >> 3, z >> 3)
    u, v = k % 2 * 256 + (x & 7) * 32, k // 2 * 256 + (z & 7) * 32
    e, hazard, w = png(name + "_edge"), "hazard" in name, W_EDGE[name]
    other = lambda dx, dz: split(at(x + dx, z + dz))[0]                         # noqa: E731
    kerb = lambda n: RANK[n] < RANK[name]                                       # noqa: E731
    inside = hazard and all(other(dx, dz) == name for dx in (-1, 0, 1) for dz in (-1, 0, 1))
    im = png(name + "_sheet" + "_inside" * inside + "_right" * (hand == "right")).crop((u, v, u + 32, v + 32))
    line = lambda n: hazard and n != name and not kerb(n)                       # noqa: E731
    for test, y, w in ((line, 24, 3), (kerb, 16, w)):                           # the line first: a kerb lies over it
        s = {d: test(other(*o)) for d, o in (("n", (0, -1)), ("s", (0, 1)), ("w", (-1, 0)), ("e", (1, 0)))}
        for d in "nswe":
            if s[d]:
                a = (x if d in "ns" else z) & 7
                p = e.crop((a * 32, y, a * 32 + 32, y + w))
                p = {"n": lambda: p, "s": lambda: p.transpose(Image.FLIP_TOP_BOTTOM), "w": lambda: p.transpose(Image.TRANSPOSE),
                     "e": lambda: p.transpose(Image.TRANSPOSE).transpose(Image.FLIP_LEFT_RIGHT)}[d]()
                im.paste(p, {"n": (0, 0), "s": (0, 32 - w), "w": (0, 0), "e": (32 - w, 0)}[d], p)
        for a, dz in (("n", -1), ("s", 1)):
            for b, dx in (("w", -1), ("e", 1)):
                if not s[a] and not s[b] and test(other(dx, dz)):
                    p = e.crop((8 * (y == 24), 32, 8 * (y == 24) + w, 32 + w))
                    p = p.transpose(Image.FLIP_LEFT_RIGHT) if b == "e" else p
                    p = p.transpose(Image.FLIP_TOP_BOTTOM) if a == "s" else p
                    im.paste(p, (32 - w if b == "e" else 0, 32 - w if a == "s" else 0), p)
    return im


class Yard:
    """`at(x, z)` names the floor of a tile; items are (model, (x, z), direction, shape, pose)."""

    def __init__(self, key, size, at, items, people=(), under=lambda x, z: "grass"):
        self.key, self.size, self.at, self.items, self.people, self.under = key, size, at, items, people, under
        self.dark = None
        by = {}
        for i in items:
            by.setdefault(SRC.get(i[0], "bw-field"), []).append(i)
        self.by = [(lib(v[0][0]), v) for v in by.values()]
        for lb, v in self.by:
            d = P.contact(lb, v, *size)
            self.dark = d if self.dark is None else ImageChops.darker(self.dark, d)
        self.g = lib("inserter")                    # any library will do to hold the ground

    def ground(self, x0, z0, x1, z1):
        ref = "%s:%d,%d,%d,%d" % (self.key, x0, z0, x1, z1)
        if ref in self.g.tex:
            return ref
        im = P.ground_image(self.under, x0, z0, x1, z1)
        for z in range(z0, z1):
            for x in range(x0, x1):
                if self.at(x, z):
                    im.paste(tile_image(self.at, x, z).convert("RGB"), ((x - x0) * 32, (z - z0) * 32))
        if self.dark:
            f = Image.new("L", ((x1 - x0) * 16, (z1 - z0) * 16), 255)
            f.paste(self.dark, (-x0 * 16, -z0 * 16))
            if f.getextrema()[0] < 255:
                f = f.resize(im.size, Image.BILINEAR)
                im = ImageChops.multiply(im, Image.merge("RGB", (f, f, f)))
        return self.g.add(ref, im)

    def tops(self, x0, z0, x1, z1, step):
        out = []
        for z in range(z0, z1, step):
            for x in range(x0, x1, step):
                a, b = min(x1, x + step), min(z1, z + step)
                w, h = (a - x) * 32, (b - z) * 32
                out.append(((x * 16, 0, z * 16), (.5, 0, 0), (0, 0, .5), w, h, self.ground(x, z, a, b), (0, 0, w, h), False, None))
        return out

    def cut(self, x0, z0, x1, z1):
        """The south and east faces of the ground where the picture cuts it off."""
        out = []
        if "turf" not in self.g.tex:                # not ours: a stand-in for a grass block's side
            turf = Image.new("RGB", (32, 16))
            for i in (0, 16):
                turf.paste(P.TILES["dirt"][i // 16], (i, 0)), turf.paste(P.TILES["grass"][i // 16].crop((0, 0, 16, 3)), (i, 0))
            self.g.add("turf", turf)
        for x in range(x0, x1):
            if not self.at(x, z1 - 1):
                out.append(((x * 16, 0, z1 * 16), (.5, 0, 0), (0, -.5, 0), 32, 16, "turf", (0, 0, 32, 16), False, None))
        for z in range(z0, z1):
            if not self.at(x1 - 1, z):
                out.append(((x1 * 16, 0, z * 16 + 16), (0, 0, -.5), (0, -.5, 0), 32, 16, "turf", (0, 0, 32, 16), False, None))
        for x in range(x0, x1):
            n = split(self.at(x, z1 - 1))[0]
            if n:
                u = (x & 7) * 32
                out.append(((x * 16, 0, z1 * 16), (.5, 0, 0), (0, -.5, 0), 32, 16, self.edge(n), (u, 0, u + 32, 16), False, None))
        for z in range(z0, z1):
            n = split(self.at(x1 - 1, z))[0]
            if n:
                u = (z & 7) * 32
                out.append(((x1 * 16, 0, z * 16 + 16), (0, 0, -.5), (0, -.5, 0), 32, 16, self.edge(n + "~"), (224 - u, 0, 256 - u, 16), False, None))
        return out

    def edge(self, n):
        if "edge:" + n not in self.g.tex:
            im = png(n.rstrip("~") + "_edge")
            self.g.add("edge:" + n, im.transpose(Image.FLIP_LEFT_RIGHT) if n.endswith("~") else im)
        return "edge:" + n

    def things(self, c, cam):
        for lb, v in self.by:
            c.quads(lb, cam, P.group(lb, v))
        c.quads(self.g, cam, [q for p in self.people for q in P.person(self.g, *p)])
        return c

    def iso(self, k=2, up=120, region=None):
        x0, z0, x1, z1 = region or (0, 0, *self.size)
        w, d = x1 - x0, z1 - z0
        cam = R.iso(k)
        o = cam.at((x0 * 16, 0, z0 * 16))
        cam = cam.to(d * 32 * k + 20 - o[0], up - o[1])
        c = R.Canvas((w + d) * 32 * k + 40, (w + d) * 16 * k + up + 16 * k + 20)
        c.quads(self.g, cam, self.tops(x0, z0, x1, z1, 8) + self.cut(x0, z0, x1, z1))
        return self.things(c, cam)

    def top(self, s, region=None):
        x0, z0, x1, z1 = region or (0, 0, *self.size)
        cam = R.top(s).to(-x0 * 16 * s, -z0 * 16 * s)
        c = R.Canvas(round((x1 - x0) * 16 * s), round((z1 - z0) * 16 * s))
        c.quads(self.g, cam, self.tops(x0, z0, x1, z1, 8))
        return self.things(c, cam)

    def eye(self, x, y, z, yaw, pitch, w=960, h=540, fov=70, reach=40, step=2):
        """x, z in tiles, y in blocks."""
        W, D = (-(-v // 8) * 8 for v in self.size)      # whole chunks, so that near and far ground meet
        c = R.Canvas(w, h, (*P.SKY, 255), persp=True)
        cam = R.Eye(w, h, (x * 16, y * 8, z * 16), yaw, pitch, fov)
        far = [q for q in self.tops(-reach, -reach, W + reach, D + reach, 8) if not (0 <= q[0][0] < W * 16 and 0 <= q[0][2] < D * 16)] if reach else []
        c.quads(self.g, cam, far + self.tops(0, 0, W, D, step))
        return self.things(c, cam)


def works():
    """A working corner of a factory, 24 by 24 tiles, for judging a floor under it."""
    s = []

    def put(n, x, z, d=0, sh=0, **pose):
        s.append((n, (x, z), d, sh, pose or None))
    for x in range(24):
        put("transport-belt", x, 11, 4)
        put("express-transport-belt", x, 12, 4)
    for i, (n, x) in enumerate((("assembling-machine-1", 2), ("assembling-machine-2", 7), ("assembling-machine-3", 12), ("electric-furnace", 17))):
        put(n, x, 7)
        put("inserter" if i < 2 else "fast-inserter", x + 1, 10, 8, arm_rot=(.1, .5, .35, .2)[i])
    put("stone-furnace", 3, 14), put("stone-furnace", 7, 14), put("lab", 11, 14), put("storage-tank", 16, 14)
    for x in (4, 8):
        put("inserter", x, 13, 0, arm_rot=.4)
    put("fast-inserter", 12, 13, 0, arm_rot=.1)
    for x in (19, 20, 21):
        put("pipe", x, 16, 0, 10)
    put("small-electric-pole", 6, 9), put("small-electric-pole", 15, 13), put("steel-chest", 5, 10), put("steel-chest", 6, 13)
    put("beacon", 2, 1), put("substation", 8, 2), put("accumulator", 13, 2), put("accumulator", 15, 2), put("chemical-plant", 18, 1)
    put("gun-turret", 3, 20), put("gun-turret", 12, 20)
    for x in range(1, 23):
        put("stone-wall", x, 22, 0, 2 if x == 1 else 8 if x == 22 else 10)
    return s


PEOPLE = [(9.6, 17.6), (10.4, 9.3), (17.2, 5.6), (5.2, 18.4)]
FIVE = ["stone-brick", "concrete", "hazard-concrete", "refined-concrete", "refined-hazard-concrete"]


def field(name):
    return Yard("w" + name, (24, 24), lambda x, z: name, works(), PEOPLE)


def grid(ims, cols, gap=6):
    w, h = max(i.width for i in ims), max(i.height for i in ims)
    out = Image.new("RGB", (cols * (w + gap) - gap, -(-len(ims) // cols) * (h + gap) - gap), P.BG)
    for i, im in enumerate(ims):
        out.paste(im, (i % cols * (w + gap), i // cols * (h + gap)))
    return out
