"""Boxes on the pixel grid, assembled into named parts, exported as tpmodel.

x runs east, y up, z south, in pixels from the footprint's north-west bottom
corner. Every model is authored facing north. See art/TPMODEL.md.
"""
import json
from . import paint as P
from .paint import Face, Paint
from .palette import rgba
from .squeeze import UNCUT, sixteens
from .weather import weather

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
        self.face, self.uv, self.clean = {}, {}, {}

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


class Voxels:
    """Occupancy grid for a set of boxes; `(x, y, z) in v`."""

    def __init__(self, boxes):
        if not boxes:
            self.lo, self.n, self.g = (0, 0, 0), (0, 0, 0), b""
            return
        self.lo = [min(b.lo[k] for b in boxes) for k in range(3)]
        self.n = [max(b.hi[k] for b in boxes) - self.lo[k] for k in range(3)]
        nx, ny, _ = self.n
        self.g = bytearray(self.n[0] * self.n[1] * self.n[2])
        for b in boxes:
            x0, y0, z0 = (b.lo[k] - self.lo[k] for k in range(3))
            x1, y1, z1 = (b.hi[k] - self.lo[k] for k in range(3))
            run = b"\1" * (x1 - x0)
            for z in range(z0, z1):
                for y in range(y0, y1):
                    o = (z * ny + y) * nx
                    self.g[o + x0:o + x1] = run

    def __contains__(self, p):
        x, y, z = p[0] - self.lo[0], p[1] - self.lo[1], p[2] - self.lo[2]
        nx, ny, nz = self.n
        return 0 <= x < nx and 0 <= y < ny and 0 <= z < nz and self.g[(z * ny + y) * nx + x] == 1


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

    def cyl(self, c, r, length, paint, axis="y", cap=None, side=None, **kw):
        """A round bar from point `c`, running `length` px along `axis`."""
        a = "xyz".index(axis)
        lo = [c[k] if k == a else c[k] - r for k in range(3)]
        hi = [c[k] + length if k == a else c[k] + r for k in range(3)]
        self.round(lo, hi, circle(r), paint, axis=axis, cap=cap, side=side, **kw)


def _minus(a, b):
    """Rectangle a without rectangle b, as up to four rectangles."""
    x0, y0, x1, y1 = max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])
    if x0 >= x1 or y0 >= y1:
        return [a]
    out = [(a[0], a[1], a[2], y0), (a[0], y1, a[2], a[3]), (a[0], y0, x0, y1), (x1, y0, a[2], y1)]
    return [r for r in out if r[0] < r[2] and r[1] < r[3]]


def circle(r):
    """Corner steps that approximate a circle with few boxes."""
    cuts = [0] + [round(r * k) for k in ((.29,) if r < 6 else (.12, .32) if r < 14 else (.06, .16, .34) if r < 30 else (.04, .1, .2, .36))]
    cuts = sorted(set(cuts))
    out = []
    for i, d in enumerate(cuts):
        mid = (d + (cuts[i + 1] if i + 1 < len(cuts) else r)) / 2
        out.append((round(r - (r * r - (r - mid) ** 2) ** .5) if i + 1 < len(cuts) else 0, d))
    return [s for i, s in enumerate(out) if i == 0 or s[0] != out[i - 1][0]]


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

    def __init__(self, name, footprint, shape_key=None, overhang=False, virtual=False):
        self.wear = True            # run the weathering pass
        self.virtual = virtual      # a kit piece, not a prototype
        self.name, self.footprint = name, footprint
        self.shape_key, self.overhang = shape_key, overhang
        self.parts, self.attach, self.strips = [], {}, {}
        self.variants = 0           # shape codes 0..n-1 are interchangeable looks

    def part(self, name, **kw):
        p = Part(name, **kw)
        self.parts.append(p)
        return p

    def rotor(self, name, cx, cy, cz, r, th, m="worn", axis="y", hub="gun", way=1, speed=90):
        """A turning part that shows its motion. Upright (`y`) it is a fan in a
        bolted square shroud, guard bars over the blades; on `x` or `z` it is a
        cast flywheel with an off-centre counterweight."""
        a = "xyz".index(axis)
        c, ax = (cx, cy, cz), [0, 0, 0]
        ax[a] = way
        p = self.part(name, anim=anim("spin", c, ax, "work", scale=speed))
        if axis != "y":
            face = P.solid("iron", 1) + P.ring(None, None, 2 * r, "iron") + P.ring(None, None, 2 * r - 4, "gun", ("gun", 1)) \
                + P.panel(None, 3, 4, r - 3, "worn", 1) + P.ring(None, None, max(4, r // 2 * 2), "worn", ("gun", 0), 1)
            p.cyl(c, r, th, P.plate("iron", seam=0), axis=axis, cap=face)
            return p
        s = next(q for q in self.parts if not (q.strip or q.shapes or q.moves))
        y0, y1, o = cy - 1, cy + th + 1, r + 2
        s.box((cx - o, y0, cz - o), (cx + o, y0 + 1, cz + o), P.solid("coal", 0))
        for lo, hi in (((-o, -o), (o, -r)), ((-o, r), (o, o)), ((-o, -r), (-r, r)), ((r, -r), (o, r))):
            s.box((cx + lo[0], y0, cz + lo[1]), (cx + hi[0], y1, cz + hi[1]), P.plate("iron", seam=0) + P.rivets())
        for k in ((0,) if r < 8 else (-r // 2, r // 2)):
            s.box((cx + k, y1 - 1, cz - r), (cx + k + 1, y1, cz + r), P.solid("gun", 2))
        w, q = max(1, r // 5), r - 1
        h = max(1, r // 4)
        for lo, hi in (((-w, -q), (w, -h)), ((-w, h), (w, q)), ((-q, -w), (-h, w)), ((h, -w), (q, w))):
            p.box((cx + lo[0], cy, cz + lo[1]), (cx + hi[0], cy + 1, cz + hi[1]), P.plate(m, 1, seam=0), only=("up",))
        p.box((cx - h, cy, cz - h), (cx + h, cy + max(1, th - 1), cz + h), P.plate(hub, seam=0), up=P.plate(hub, seam=0) + P.spot(None, None, "worn", 2, 1, 1))
        return p

    # ---- baking -------------------------------------------------------------
    def bake(self):
        seed = sum(ord(c) * (i + 1) for i, c in enumerate(self.name)) % 997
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
                    b.clean[d] = f.crop(0, 0, w, h)     # icons use the unworn face
                    if self.wear and not b.glow:
                        weather(f, d, [[b.texel_pos(d, i, j) for i in range(w)] for j in range(h)], seed)
                    if b.solid and not b.glow:
                        self._occlude(f, d, outer, vox)
                    b.face[d] = f
            if not part.strip:
                self._trim(part)
        self._pack()

    @staticmethod
    def _trim(part):
        """Where two faces of one part share a plane the later box wins: the
        earlier face loses the overlap and is split into what is left."""
        planes = {}
        for b in part.boxes:
            for d in b.face:
                n, ua, _, va, _ = DIRS[d]
                a = 3 - ua - va
                planes.setdefault((d, b.hi[a] if n[a] > 0 else b.lo[a]), []).append(b)
        extra = []
        for (d, _), boxes in planes.items():
            _, ua, us, va, vs = DIRS[d]
            for i, b in enumerate(boxes):
                full = (b.lo[ua], b.lo[va], b.hi[ua], b.hi[va])
                left = [full]
                for c in boxes[i + 1:]:
                    r = (c.lo[ua], c.lo[va], c.hi[ua], c.hi[va])
                    left = [q for p in left for q in _minus(p, r)]
                if left == [full]:
                    continue
                f = b.face.pop(d)
                for u0, v0, u1, v1 in left:
                    lo, hi = list(b.lo), list(b.hi)
                    lo[ua], hi[ua], lo[va], hi[va] = u0, u1, v0, v1
                    s = Box(lo, hi, {}, b.solid, b.glow)
                    x = u0 - full[0] if us > 0 else full[2] - u1
                    y = v0 - full[1] if vs > 0 else full[3] - v1
                    s.face[d] = f.crop(x, y, u1 - u0, v1 - v0)
                    extra.append(s)
        part.boxes += extra

    def _voxels(self, part):
        """Solid voxels that can cover or shade this part: itself, plus every
        other static part that appears in all the same shapes."""
        boxes = []
        for p in self.parts:
            if p is not part and (p.moves or part.moves):
                continue
            if p is not part and p.shapes and not (part.shapes and set(part.shapes) <= set(p.shapes)):
                continue
            boxes += [b for b in p.boxes if b.solid]
        return Voxels(boxes)

    @staticmethod
    def _occlude(f, d, outer, vox):
        """Contact shadow: a texel beside a wall or under a ledge steps down
        one tone. This is the only shading not drawn by a paint."""
        _, ua, _, va, _ = DIRS[d]
        steps = []
        for ax in (ua, va):
            for s in (-1, 1):
                steps.append(tuple(s if k == ax else 0 for k in range(3)))
        for j in range(f.h):
            for i in range(f.w):
                p = outer[j][i]
                if p not in vox and any(_add(p, q) in vox for q in steps):
                    f.step(i, j, -1)

    def _pack(self):
        """Shelf-pack unique faces into the smallest power-of-two texture, and cut off what is left over."""
        uniq = {}
        for p in self.parts:
            for b in p.boxes:
                for d, f in b.face.items():
                    uniq.setdefault(f.key(), []).append((b, d, f))
        order = sorted(uniq.values(), key=lambda v: (-v[0][2].h, -v[0][2].w))
        # Each face gets a 1 px gutter, filled from its own edge, so filtering
        # and rounding at a box edge never pick up a neighbour's colour.
        area = sum((v[0][2].w + 2) * (v[0][2].h + 2) for v in order)
        for W, H in ((16, 16), (32, 16), (32, 32), (64, 32), (64, 64), (128, 64), (128, 128), (256, 128), (256, 256), (512, 256), (512, 512), (1024, 512), (1024, 1024)):
            if W * H < area:
                continue
            spots, shelves = [], []
            ok = True
            for v in order:
                w, h = v[0][2].w + 2, v[0][2].h + 2
                for s in shelves:
                    if s[1] >= h and s[2] + w <= W:
                        spots.append((s[2] + 1, s[0] + 1))
                        s[2] += w
                        break
                else:
                    y = shelves[-1][0] + shelves[-1][1] if shelves else 0
                    if y + h > H or w > W:
                        ok = False
                        break
                    shelves.append([y, h, w])
                    spots.append((1, y + 1))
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
        if self.name not in UNCUT:
            W = min(W, sixteens(max(x + v[0][2].w + 1 for v, (x, _) in zip(order, spots))))
            H = min(H, sixteens(max(y + v[0][2].h + 1 for v, (_, y) in zip(order, spots))))
        self.sheet = Face(W, H, fill)
        for v, (x, y) in zip(order, spots):
            f = v[0][2]
            for j in range(-1, f.h + 1):
                row = f.px[min(max(j, 0), f.h - 1)]
                self.sheet.px[y + j][x - 1:x + f.w + 1] = [row[0], *row, row[-1]]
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
        if self.variants:
            out["variants"] = self.variants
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
