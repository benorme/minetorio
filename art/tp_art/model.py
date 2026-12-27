"""Boxes on the pixel grid, assembled into named parts, exported as tpmodel.

x runs east, y up, z south, in pixels from the footprint's north-west bottom
corner. Every model is authored facing north. See art/TPMODEL.md.
"""
import json
from . import paint as P
from .paint import Face, Paint
from .palette import rgba

DIRS = {  # normal, u axis, u sign, v axis, v sign: the face seen from outside
    "north": ((0, 0, -1), 0, -1, 1, -1),
    "south": ((0, 0, 1), 0, 1, 1, -1),
    "west":  ((-1, 0, 0), 2, 1, 1, -1),
    "east":  ((1, 0, 0), 2, -1, 1, -1),
    "up":    ((0, 1, 0), 0, 1, 2, 1),
    "down":  ((0, -1, 0), 0, 1, 2, -1),
}
SIDES = ("north", "south", "west", "east")


class Box:
    def __init__(self, lo, hi, faces, solid, glow):
        self.lo, self.hi, self.solid, self.glow = tuple(lo), tuple(hi), solid, glow
        self.paint = faces          # dir -> Paint or None
        self.face, self.uv = {}, {}

    def dims(self, d):
        _, ua, _, va, _ = DIRS[d]
        return self.hi[ua] - self.lo[ua], self.hi[va] - self.lo[va]

    def texel_pos(self, d, i, j):
        """Lower corner of the voxel behind texel (i, j) of face d."""
        n, ua, us, va, vs = DIRS[d]
        p = [0, 0, 0]
        p[ua] = self.lo[ua] + i if us > 0 else self.hi[ua] - 1 - i
        p[va] = self.lo[va] + j if vs > 0 else self.hi[va] - 1 - j
        a = [k for k in range(3) if n[k]][0]
        p[a] = self.hi[a] - 1 if n[a] > 0 else self.lo[a]
        return p


class Part:
    def __init__(self, name, anim=None, parent=None, shapes=None, strip=None):
        self.name, self.anim, self.parent = name, anim, parent
        self.shapes, self.strip = shapes, strip
        self.boxes = []

    @property
    def moves(self):
        return bool(self.anim or self.parent)

    def box(self, lo, hi, paint, *, side=None, up=None, down=None, north=None, south=None,
            east=None, west=None, only=None, solid=True, glow=False):
        """A box. `paint` covers every face; the keywords override. `only`
        keeps just the named faces."""
        f = dict.fromkeys(DIRS, paint)
        if side:
            f.update(dict.fromkeys(SIDES, side))
        for k, v in dict(up=up, down=down, north=north, south=south, east=east, west=west).items():
            if v:
                f[k] = v
        if only:
            f = {k: v for k, v in f.items() if k in only}
        b = Box(lo, hi, f, solid, glow)
        self.boxes.append(b)
        return b

    def round(self, lo, hi, steps, paint, axis="y", cap=None, side=None, **kw):
        """A prism with stepped corners. `steps` lists (inset, depth) pairs
        from the outside in, e.g. [(6, 0), (2, 2), (0, 6)]. The cap is painted
        once at full size and shared out, so it stays one drawing."""
        a = "xyz".index(axis)
        s, t = {0: (2, 1), 1: (0, 2), 2: (0, 1)}[a]     # inset axis, strip axis
        depth = [d for _, d in steps] + [(hi[t] - lo[t]) / 2]
        strips = []
        for k, (ins, d) in enumerate(steps):
            strips.append((lo[t] + d, lo[t] + depth[k + 1], ins))
            strips.append((hi[t] - depth[k + 1], hi[t] - d, ins))
        merged = {}
        for t0, t1, ins in strips:
            merged.setdefault(ins, []).append((t0, t1))
        ends = {0: ("west", "east"), 1: ("up", "down"), 2: ("north", "south")}[a]
        for ins, runs in merged.items():
            if ins == steps[-1][0]:
                runs = [(min(r[0] for r in runs), max(r[1] for r in runs))]
            for t0, t1 in runs:
                if t1 <= t0:
                    continue
                l, h = list(lo), list(hi)
                l[s], h[s] = lo[s] + ins, hi[s] - ins
                l[t], h[t] = int(t0), int(t1)
                over = {}
                for d in ends:
                    over[d] = _share(cap or paint, lo, hi, l, h, d)
                self.box(l, h, side or paint, **{**over, **kw})

    def teeth(self, c, r, q, w, th, m, axis):
        """Four teeth, one per side, from radius q-1 out to r."""
        a = "xyz".index(axis)
        o = [k for k in range(3) if k != a]
        for u, v in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            l, h = [0] * 3, [0] * 3
            l[a], h[a] = c[a], c[a] + th
            for k, s in ((o[0], u), (o[1], v)):
                l[k], h[k] = (c[k] - w, c[k] + w) if s == 0 else (c[k] + q, c[k] + r) if s > 0 else (c[k] - r, c[k] - q)
            self.box(l, h, P.plate(m, seam=0))


def _share(paint, lo, hi, l, h, d):
    _, ua, us, va, vs = DIRS[d]
    W, H = hi[ua] - lo[ua], hi[va] - lo[va]
    x = l[ua] - lo[ua] if us > 0 else hi[ua] - h[ua]
    y = l[va] - lo[va] if vs > 0 else hi[va] - h[va]

    def fn(f):
        f.px = paint(Face(W, H)).crop(x, y, f.w, f.h).px
    return Paint(fn)


class Model:
    """`shape_key` names the shape-code table in TPMODEL.md; `attach` holds
    named points; `overhang` lets a model leave its footprint."""

    def __init__(self, name, footprint, shape_key=None, overhang=False):
        self.name, self.footprint = name, footprint
        self.shape_key, self.overhang = shape_key, overhang
        self.parts, self.attach, self.strips = [], {}, {}

    def part(self, name, **kw):
        p = Part(name, **kw)
        self.parts.append(p)
        return p

    def gear(self, name, cx, cy, cz, r, th, m="brass", axis="y", hub="slate", way=1, speed=90, body=True):
        """A free-spinning eight-tooth gear: an octagonal body with four teeth,
        and a second part with four more, turned 45 degrees."""
        a = "xyz".index(axis)
        c, ax = (cx, cy, cz), [0, 0, 0]
        ax[a] = way
        q = r - (3 if r >= 10 else 2)
        w = max(1, round(r * .22))
        k = round(q * .586)
        o = [n for n in range(3) if n != a]
        l, h = [0] * 3, [0] * 3
        l[a], h[a] = c[a], c[a] + th
        for n in o:
            l[n], h[n] = c[n] - q, c[n] + q
        d = 2 * (q // 2 + 1)
        cap = P.solid(m, 2) + P.ring(None, None, 2 * q, m) + P.ring(None, None, d + 2, m, (m, 1), 1) \
            + P.ring(None, None, d, hub, (hub, 1) if q > 4 else None)
        p = self.part(name, anim=anim("spin", c, ax, "work", scale=speed))
        steps = [(k, 0), ((k + 1) // 2, k // 2), (0, k)] if k > 1 else [(1, 0), (0, 1)]
        p.round(l, h, steps, P.plate(m, seam=0), axis=axis, cap=cap)
        p.teeth(c, r, q, w, th, m, axis)
        p2 = self.part(name + "_b", anim=anim("spin", c, ax, "work", scale=speed, offset=45))
        p2.teeth(c, r, q, w, th, m, axis)
        return p

    # ---- baking -------------------------------------------------------------
    def bake(self):
        for part in self.parts:
            vox = self._voxels(part)
            for b in part.boxes:
                for d, paint in b.paint.items():
                    if paint is None or (d == "down" and b.lo[1] <= 0 and not part.moves):
                        continue
                    if part.strip:
                        b.uv[d] = getattr(b, "uv_override", None) or [b.lo[0], b.lo[2], b.hi[0], b.hi[2]]
                        continue
                    n = DIRS[d][0]
                    w, h = b.dims(d)
                    outer = [[_add(b.texel_pos(d, i, j), n) for i in range(w)] for j in range(h)]
                    if all(p in vox for row in outer for p in row):
                        continue
                    f = paint(Face(w, h))
                    if b.solid and not b.glow:
                        self._occlude(f, d, outer, vox)
                    b.face[d] = f
        self._pack()

    def _voxels(self, part):
        """Solid voxels that can cover or shade this part: itself, plus every
        other static part that appears in all the same shapes."""
        vox = set()
        for p in self.parts:
            if p is not part and (p.moves or part.moves):
                continue
            if p is not part and p.shapes and not (part.shapes and set(part.shapes) <= set(p.shapes)):
                continue
            for b in p.boxes:
                if b.solid:
                    vox.update((x, y, z) for x in range(b.lo[0], b.hi[0])
                               for y in range(b.lo[1], b.hi[1]) for z in range(b.lo[2], b.hi[2]))
        return vox

    @staticmethod
    def _occlude(f, d, outer, vox):
        """Contact shadow: a texel beside a wall or under a ledge steps down
        one tone. This is the only shading not drawn by a paint."""
        _, ua, _, va, _ = DIRS[d]
        for j in range(f.h):
            for i in range(f.w):
                p = outer[j][i]
                if p in vox:
                    continue
                for ax in (ua, va):
                    for s in (-1, 1):
                        q = list(p)
                        q[ax] += s
                        if tuple(q) in vox:
                            f.step(i, j, -1)
                            break
                    else:
                        continue
                    break

    def _pack(self):
        """Shelf-pack unique faces into the smallest power-of-two texture."""
        uniq = {}
        for p in self.parts:
            for b in p.boxes:
                for d, f in b.face.items():
                    uniq.setdefault(f.key(), []).append((b, d, f))
        order = sorted(uniq.values(), key=lambda v: (-v[0][2].h, -v[0][2].w))
        area = sum(v[0][2].w * v[0][2].h for v in order)
        for W, H in ((16, 16), (32, 16), (32, 32), (64, 32), (64, 64), (128, 64), (128, 128), (256, 128), (256, 256), (512, 256), (512, 512)):
            if W * H < area:
                continue
            spots, shelves = [], []
            ok = True
            for v in order:
                f = v[0][2]
                for s in shelves:
                    if s[1] >= f.h and s[2] + f.w <= W:
                        spots.append((s[2], s[0]))
                        s[2] += f.w
                        break
                else:
                    y = shelves[-1][0] + shelves[-1][1] if shelves else 0
                    if y + f.h > H or f.w > W:
                        ok = False
                        break
                    shelves.append([y, f.h, f.w])
                    spots.append((0, y))
            if ok:
                break
        else:
            raise ValueError(self.name + ": texture too large")
        # Unused texels take the most common colour so mipmaps do not darken.
        count = {}
        for v in order:
            for row in v[0][2].px:
                for t in row:
                    if t:
                        count[t] = count.get(t, 0) + 1
        fill = max(sorted(count), key=count.get) if count else None
        self.sheet = Face(W, H, fill)
        for v, (x, y) in zip(order, spots):
            f = v[0][2]
            for j in range(f.h):
                self.sheet.px[y + j][x:x + f.w] = f.px[j]
            for b, d, _ in v:
                b.uv[d] = [x, y, x + f.w, y + f.h]

    # ---- export -------------------------------------------------------------
    def height(self):
        return max(b.hi[1] for p in self.parts for b in p.boxes)

    def to_json(self):
        out = {"format": 1, "name": self.name, "footprint": list(self.footprint),
               "height": self.height(),
               "texture": "throughput:block/machine/" + self.name,
               "texture_size": [self.sheet.w, self.sheet.h]}
        if self.shape_key:
            out["shape_key"] = self.shape_key
        if self.overhang:
            out["overhang"] = True
        if self.strips:
            out["strips"] = self.strips
        if self.attach:
            out["attach"] = self.attach
        out["parts"] = []
        for p in self.parts:
            q = {"name": p.name}
            if p.shapes is not None:
                q["shapes"] = list(p.shapes)
            if p.strip:
                q["strip"] = p.strip
            if p.parent:
                q["parent"] = p.parent
            if p.anim:
                q["anim"] = p.anim
            q["boxes"] = []
            for b in p.boxes:
                if b.uv:
                    e = {"from": list(b.lo), "to": list(b.hi), "faces": b.uv}
                    if b.glow:
                        e["glow"] = True
                    q["boxes"].append(e)
            out["parts"].append(q)
        return out

    def dumps(self):
        """One box per line: readable diffs, still small."""
        j = self.to_json()
        parts = j.pop("parts")
        s = json.dumps(j, separators=(",", ":"))[:-1] + ',"parts":[\n'
        chunks = []
        for p in parts:
            boxes = p.pop("boxes")
            h = json.dumps(p, separators=(",", ":"))[:-1] + ',"boxes":[\n'
            chunks.append(h + ",\n".join(json.dumps(b, separators=(",", ":")) for b in boxes) + "]}")
        return s + ",\n".join(chunks) + "\n]}\n"


def _add(p, n):
    return (p[0] + n[0], p[1] + n[1], p[2] + n[2])


def anim(kind, pivot, axis, driver, scale=1, offset=0, rate=1, wave="none"):
    """value = offset + scale * wave(rate * driver); degrees or pixels."""
    a = {"kind": kind, "pivot": list(pivot), "axis": list(axis), "driver": driver, "scale": scale}
    if offset:
        a["offset"] = offset
    if rate != 1:
        a["rate"] = rate
    if wave != "none":
        a["wave"] = wave
    return a


def image(face):
    from PIL import Image
    im = Image.new("RGBA", (face.w, face.h))
    im.putdata([rgba(t) for row in face.px for t in row])
    return im
