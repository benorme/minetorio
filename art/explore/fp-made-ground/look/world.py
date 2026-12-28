"""A piece of world made of the four grounds, natural ground and what lies below,
drawn from the exported sheets by the rule in notes.md, with approved machines on it.
Only position and neighbours are used. Lengths here are the renderer's: 16 to a tile."""
import math
import sys
from pathlib import Path
from PIL import Image, ImageChops, ImageDraw
sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "art/explore/_shared2"))
import present as P                                              # noqa: E402
import render as R                                               # noqa: E402
from kit.paint import hash_                                      # noqa: E402

OUT = ROOT / "local/art-directions/fp-made-ground"
TILES = OUT / "tiles"
SPACE = (9, 10, 15)
SPEC = {"landfill": (12, 3, 0), "foundation": (5, 0, 1), "ice-platform": (6, 0, 0), "space-platform-foundation": (6, 0, 1)}   # lip rows, of them outside, px proud
MADE, VERGE = set(SPEC), (12, 9)
LIQUID = {"water", "lava", "icesea", "space"}
SIDES = {"south": (0, 1), "north": (0, -1), "east": (1, 0), "west": (-1, 0)}


def sheet(name, k):
    f = TILES / ("%s_%s.png" % (name, k))
    if f not in _S:
        _S[f] = Image.open(f).convert("RGBA") if f.exists() else None
    return _S[f]


_S = {}


def pick(x, z):
    """Where in the 512 px top sheet tile x, z lies: one of four fields for every 8 by 8 tiles."""
    h = ((x >> 3) * 0x9E3779B1 ^ (z >> 3) * 0x85EBCA77) & 0xffffffff
    h = (h ^ h >> 15) * 0x2C1B3C6D & 0xffffffff
    h = (h ^ h >> 12) & 3
    return ((x & 7) + 8 * (h & 1)) * 32, ((z & 7) + 8 * (h >> 1)) * 32


def along(side, x, z):
    """Which of the 8 tiles of an edge strip."""
    return {"south": x & 7, "north": 7 - (x & 7), "east": 7 - (z & 7), "west": z & 7}[side]


# ---- stand-ins for what is not ours -------------------------------------------------------
def natural(name, tones, size, seed0=0, weights=(0, 0, 0, 1, 1, 2)):
    P.TILES[name] = [P.tile(tones, s + seed0, size, weights) for s in range(4)]


natural("water", ((38, 74, 126), (43, 81, 134), (34, 68, 118)), 4)
natural("icesea", ((28, 48, 66), (33, 55, 74), (24, 42, 59)), 4)
natural("bed", ((70, 62, 48), (62, 55, 43), (78, 69, 54)), 2)
natural("basalt", ((58, 54, 54), (50, 47, 47), (66, 62, 61)), 2)
natural("snowfield", ((196, 204, 210), (188, 197, 204), (205, 212, 217)), 2)


def lava():
    """Crust with fire in its cracks: 16 by 16 blocks that wrap."""
    import math as M
    pts = [(hash_(i, 1) % 256, hash_(i, 2) % 256) for i in range(90)]
    im = Image.new("RGB", (256, 256))
    cells = {}
    for i, (a, b) in enumerate(pts):
        cells.setdefault((a // 32, b // 32), []).append((a, b, i))
    for y in range(0, 256, 2):
        for x in range(0, 256, 2):
            d = sorted((M.hypot((x - a + 128) % 256 - 128, (y - b + 128) % 256 - 128), i) for c in range(-2, 3) for e in range(-2, 3) for a, b, i in cells.get(((x // 32 + c) % 8, (y // 32 + e) % 8), ()))
            g = d[1][0] - d[0][0] + hash_(x, y, 9) % 100 / 50 - 1
            c = (218, 128, 44) if g < .8 else (178, 74, 22) if g < 2.4 else (92, 38, 22) if g < 4.4 else [(50, 31, 28), (43, 27, 25), (58, 35, 30)][hash_(d[0][1] + hash_(x // 4, y // 4) % 2, 3) % 3]
            im.paste(c, (x, y, x + 2, y + 2))
    return im


_LAVA = []


def bank(kind):
    """The side of a natural tile, two blocks deep."""
    im = Image.new("RGB", (32, 64))
    d = P.TILES["dirt" if kind == "grass" else kind if kind in P.TILES else "dirt"]
    for j in range(4):
        for i in range(2):
            im.paste(d[(i + j) % 4], (i * 16, j * 16))
    if kind == "grass":
        g = P.TILES["grass"][0]
        for x in range(32):
            n = 2 + hash_(x, 5) % 3
            im.paste(g.crop((x % 16, 0, x % 16 + 1, n)), (x, 0))
    return im


_IDS = []


class World:
    """kind(x, z) names every tile; `level` is how far below the top liquids lie, in px."""

    def __init__(self, lib, kind, size, items=(), people=(), level=18, margin=0, deep=40):
        self.lib, self.kind, self.size, self.items, self.level, self.deep = lib, kind, size, list(items), level, deep
        self.dark = P.contact(lib, self.items, *size)
        self.m, self.people, self.id = margin, people, len(_IDS)
        _IDS.append(1)
        self.qs = self.ground() + P.group(lib, self.items) + [q for p in people for q in P.person(lib, *p)]

    def ref(self, name, im, lit=None):
        self.lib.tex[name] = (im.convert("RGBA"), lit)
        return name

    def quad(self, p, u, v, w, h, ref, uv=None, glow=False):
        return p, u, v, w, h, ref, uv or (0, 0, w, h), glow, None

    def ground(self):
        out, (w, d), m, lib = [], self.size, self.m, self.lib
        kind = self.kind
        for z0 in range(-m, d + m, 8):
            for x0 in range(-m, w + m, 8):
                top, low, names = Image.new("RGBA", (256, 256)), {}, set()
                for z in range(z0, min(z0 + 8, d + m)):
                    for x in range(x0, min(x0 + 8, w + m)):
                        k, at = kind(x, z), ((x - x0) * 32, (z - z0) * 32)
                        if k in MADE:
                            a, b = pick(x, z)
                            top.paste(sheet(k, "top").crop((a, b, a + 32, b + 32)), at)
                        elif k == "space":
                            continue
                        elif k in LIQUID:
                            if k not in low:
                                low[k] = Image.new("RGBA", (256, 256)), Image.new("RGBA", (256, 256))
                            if k == "lava":
                                _LAVA or _LAVA.append(lava())
                                low[k][0].paste(_LAVA[0].crop(((x & 7) * 32, (z & 7) * 32, (x & 7) * 32 + 32, (z & 7) * 32 + 32)), at)
                                continue
                            for i in range(4):
                                q = (at[0] + i % 2 * 16, at[1] + i // 2 * 16)
                                low[k][0].paste(P.TILES[k][hash_(2 * x + i % 2, 2 * z + i // 2, 6) % 4], q)
                                low[k][1].paste(P.TILES["bed"][hash_(2 * x + i % 2, 2 * z + i // 2, 7) % 4].point(lambda c: c * 6 // 10), q)
                        else:
                            for i in range(4):
                                top.paste(P.TILES[k][hash_(2 * x + i % 2, 2 * z + i // 2, 6) % 4], (at[0] + i % 2 * 16, at[1] + i // 2 * 16))
                box = (-x0 * 16, -z0 * 16)
                if top.getbbox():
                    f = Image.new("L", (128, 128), 255)
                    if self.dark:
                        f.paste(self.dark, box)
                    if f.getextrema()[0] < 255:
                        f = f.resize((256, 256), Image.BILINEAR)
                        a = top.getchannel("A")
                        top = ImageChops.multiply(top.convert("RGB"), Image.merge("RGB", (f, f, f)))
                        top.putalpha(a)
                    r = self.ref("top:%d,%d,%d" % (self.id, x0, z0), top)
                    out.append(self.quad((x0 * 16, 0, z0 * 16), (.5, 0, 0), (0, 0, .5), 256, 256, r))
                for k, (im, bed) in low.items():
                    r = self.ref("%s:%d,%d,%d" % (k, self.id, x0, z0), im)
                    out.append(self.quad((x0 * 16, -self.level / 2, z0 * 16), (.5, 0, 0), (0, 0, .5), 256, 256, r, glow=k == "lava"))
                    if k == "water":
                        r = self.ref("bed:%d,%d,%d" % (self.id, x0, z0), bed)
                        out.append(self.quad((x0 * 16, -(self.level + self.deep) / 2, z0 * 16), (.5, 0, 0), (0, 0, .5), 256, 256, r))
        for z in range(-m, d + m):
            for x in range(-m, w + m):
                k = kind(x, z)
                if k not in LIQUID:
                    out += self.edges(k, x, z)
        return out

    def strip_of(self, k, x, z, side):
        """What lies along a side: a lip at a drop, a verge at natural ground, or nothing."""
        n = self.kind(x + SIDES[side][0], z + SIDES[side][1])
        return None if n == k else "lip" if n in LIQUID else "verge" if n not in MADE and sheet(k, "verge") else None

    def flat(self, ref, uv, side, x, z, y, inside):
        """A strip on the top along a side, its outside turned to `side`; `inside` px of it lie on the tile."""
        X, Z = x * 16, z * 16
        w, h = uv[2] - uv[0], uv[3] - uv[1]
        i = inside / 2
        p, u, v = {"south": ((X, y, Z + 16 - i), (.5, 0, 0), (0, 0, .5)), "north": ((X + 16, y, Z + i), (-.5, 0, 0), (0, 0, -.5)),
                   "east": ((X + 16 - i, y, Z + 16), (0, 0, -.5), (.5, 0, 0)), "west": ((X + i, y, Z), (0, 0, .5), (-.5, 0, 0))}[side]
        return self.quad(p, u, v, w, h, ref, uv)

    def edges(self, k, x, z):
        out, kind, X, Z = [], self.kind, x * 16, z * 16
        made = k in MADE
        rows, over, proud = SPEC.get(k, (0, 0, 0))
        for side, (dx, dz) in SIDES.items():
            n = kind(x + dx, z + dz)
            if n == k or not made and n not in LIQUID:
                continue
            a = along(side, x, z) * 32
            base, u = {"south": ((X, 0, Z + 16), (.5, 0, 0)), "north": ((X + 16, 0, Z), (-.5, 0, 0)), "east": ((X + 16, 0, Z + 16), (0, 0, -.5)), "west": ((X, 0, Z), (0, 0, .5))}[side]
            if n in LIQUID:                                          # a drop
                if not made:
                    r = "bank:" + k
                    if r not in self.lib.tex:
                        self.ref(r, bank(k))
                    out.append(self.quad(base, u, (0, -.5, 0), 32, 64, r))
                    continue
                s = sheet(k, "side")
                r = k + "/side"
                if r not in self.lib.tex:
                    e = sheet(k, "side_e")
                    self.lib.tex[r] = s, e and e.getchannel("A")
                y = proud / 2
                out.append(self.quad((base[0], y, base[2]), u, (0, -.5, 0), 32, s.height, r, (a, 0, a + 32, s.height)))
                if n == "water" or self.level > 32:                  # deeper: the lower block over and over
                    for i in range(1 + self.deep // 16):
                        out.append(self.quad((base[0], y - s.height / 2 - i * 8, base[2]), u, (0, -.5, 0), 32, 16, r, (a, s.height - 16, a + 32, s.height)))
            kind_ = self.strip_of(k, x, z, side)
            if not kind_:
                continue
            w, o = (rows, over) if kind_ == "lip" else VERGE
            r = "%s/%s" % (k, kind_)
            if r not in self.lib.tex:
                self.ref(r, sheet(k, kind_))
            left, right = {"south": ("west", "east"), "north": ("east", "west"), "east": ("south", "north"), "west": ("north", "south")}[side]
            l, g = self.strip_of(k, x, z, left), self.strip_of(k, x, z, right)
            v = 0 if dz else w * (bool(l) + 2 * bool(g))             # east and west strips turn the corner
            q = self.flat(r, (a, v, a + 32, v + w), side, x, z, .5 if proud else .15, w - o)
            if dz:                                                   # north and south ones stop short of them
                cut = [0 if not e else rows - over if e == "lip" else VERGE[0] - VERGE[1] for e in (l, g)]
                p_ = tuple(c + cut[0] * d for c, d in zip(q[0], q[1]))
                q = self.quad(p_, q[1], q[2], 32 - sum(cut), w, r, (a + cut[0], v, a + 32 - cut[1], v + w))
            out.append(q)
        if not made:
            return out
        open_ = {s: kind(x + dx, z + dz) != k for s, (dx, dz) in SIDES.items()}
        if sheet(k, "corner"):
            for ew, ns in (("east", "south"), ("east", "north"), ("west", "south"), ("west", "north")):
                dx, dz = SIDES[ew][0], SIDES[ns][1]
                if not open_[ew] and not open_[ns] and kind(x + dx, z + dz) in LIQUID:
                    r = k + "/corner"
                    if r not in self.lib.tex:
                        self.ref(r, sheet(k, "corner"))
                    w, h = rows, rows / 2
                    im = self.lib.tex[r][0]
                    rr = "%s:%d%d" % (r, dx, dz)
                    if rr not in self.lib.tex:
                        im = im.transpose(Image.FLIP_LEFT_RIGHT) if dx < 0 else im
                        self.ref(rr, im.transpose(Image.FLIP_TOP_BOTTOM) if dz < 0 else im)
                    out.append(self.quad((X + (16 - h if dx > 0 else 0), .5, Z + (16 - h if dz > 0 else 0)), (.5, 0, 0), (0, 0, .5), w, w, rr))
        if sheet(k, "under"):
            r = k + "/under"
            if r not in self.lib.tex:
                self.ref(r, sheet(k, "under")), self.ref(k + "/rim", sheet(k, "rim"))
            a, b = (x & 3) * 32, (z & 3) * 32
            out.append(self.quad((X, -2.5, Z + 16), (.5, 0, 0), (0, 0, -.5), 32, 32, r, (a, b, a + 32, b + 32)))
            n = sum(open_.values())
            for side in SIDES:                                       # the truss from behind, one pixel in
                if open_[side] and n < 4:
                    if k + "/back" not in self.lib.tex:
                        self.ref(k + "/back", sheet(k, "side").transpose(Image.FLIP_LEFT_RIGHT))
                    a = 224 - along(side, x, z) * 32
                    p, u = {"south": ((X + 16, -2.5, Z + 15.5), (-.5, 0, 0)), "north": ((X, -2.5, Z + .5), (.5, 0, 0)), "east": ((X + 15.5, -2.5, Z), (0, 0, .5)), "west": ((X + .5, -2.5, Z + 16), (0, 0, -.5))}[side]
                    out.append(self.quad(p, u, (0, -.5, 0), 32, 26, k + "/back", (a, 6, a + 32, 32)))
            if n:
                a, b = (x & 1) * 32, (z & 1) * 32
                uv = (a, b, a + 32, b + 32)
                if n != 3:
                    out.append(self.quad((X, -14, Z), (.5, 0, 0), (0, 0, .5), 32, 32, k + "/rim", uv))
                out.append(self.quad((X, -15.5, Z + 16), (.5, 0, 0), (0, 0, -.5), 32, 32, k + "/rim", uv))
        return out

    # ---- cameras
    def draw(self, cam, w, h, sky):
        c = R.Canvas(w, h, (*sky, 255) if cam.persp else (0, 0, 0, 0), persp=cam.persp)
        im = c.quads(self.lib, cam, self.qs).image(sky)
        return stars(im, sky) if sky == SPACE else im

    def eye(self, pos, yaw, pitch, w=1600, h=900, fov=70, sky=P.SKY):
        """pos: tiles east and south, blocks up."""
        return self.draw(R.Eye(w, h, (pos[0] * 16, pos[1] * 8, pos[2] * 16), yaw, pitch, fov), w, h, sky)

    def iso(self, k, at, w=1600, h=900, sky=P.BG):
        """Centred on tile `at`, k px a texel."""
        cam = R.iso(k)
        x, y = cam.at((at[0] * 16, 0, at[1] * 16))
        return self.draw(cam.to(w / 2 - x, h / 2 - y), w, h, sky)

    def top(self, s, at, w=1200, h=1200, sky=P.BG):
        cam = R.top(s)
        x, y = cam.at((at[0] * 16, 0, at[1] * 16))
        return self.draw(cam.to(w / 2 - x, h / 2 - y), w, h, sky)


def stars(im, sky):
    f = Image.new("RGB", im.size, sky)
    for i in range(im.width * im.height // 5200):
        x, y, b = hash_(i, 1) % im.width, (hash_(i, 2) * 7 + hash_(i, 4)) % im.height, 60 + hash_(i, 3) % 150
        f.putpixel((x, y), (b, b, min(255, b + 12)))
        if b > 190:
            f.putpixel((min(x + 1, im.width - 1), y), (b // 2,) * 3)
    same = ImageChops.difference(im, Image.new("RGB", im.size, sky)).convert("L").point(lambda v: 0 if v else 255)
    im.paste(f, (0, 0), same)
    return im


# ---- machines from their own folders --------------------------------------------------------
_LIB = {}


def borrow(lib, slug, *names):
    """Let `lib` place approved models that live in other tasks' folders."""
    o = _LIB.setdefault(slug, R.Library(P.OUT / slug / "models", P.glass_of(slug, P.OUT / slug / "models"), True))
    lib.glass.update(o.glass)
    for n in names:
        lib.models[n] = m = o.model(n)
        for ref in [m["texture"]] + [s["texture"] for s in m.get("strips", {}).values()]:
            lib.tex[ref] = o.texture(ref)
    return lib


def load(water=.62):
    lib = P.load("fp-made-ground")
    for c in ((38, 74, 126), (43, 81, 134), (34, 68, 118)):
        lib.glass[c] = round(255 * water)
    return lib


def label(im, s, x=24, y=20, size=30):
    P.text(im, (x + 2, y + 2), s, size, (0, 0, 0)), P.text(im, (x, y), s, size, (240, 240, 238))
    return im
