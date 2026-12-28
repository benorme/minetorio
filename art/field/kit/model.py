"""Boxes on the pixel grid, assembled into named parts, exported as tpmodel.

x runs east, y up, z south, in pixels from the footprint's north-west bottom
corner. Every model is authored facing north. A pixel is 1/16 block, or 1/32
with `res=32`; every length in a model is in its own pixels.
"""
import json
import math
from contextlib import contextmanager
from PIL import Image
from .paint import Face, Paint

DIRS = {  # normal, u axis, u sign, v axis, v sign: the face seen from outside
    "north": ((0, 0, -1), 0, -1, 1, -1),
    "south": ((0, 0, 1), 0, 1, 1, -1),
    "west":  ((-1, 0, 0), 2, 1, 1, -1),
    "east":  ((1, 0, 0), 2, -1, 1, -1),
    "up":    ((0, 1, 0), 0, 1, 2, 1),
    "down":  ((0, -1, 0), 0, 1, 2, -1),
}
SIDES = ("north", "south", "west", "east")
AXES = {"x": (1, 0, 0), "y": (0, 1, 0), "z": (0, 0, 1)}
BLOCK = "throughput:block/"


class Box:
    def __init__(self, lo, hi, faces, solid, glow, rot):
        self.lo, self.hi, self.solid, self.glow, self.rot = tuple(lo), tuple(hi), solid, glow, rot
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
        self.boxes, self._rot = [], None
        self.lod = None             # "near" or "far": drawn only there

    @property
    def moves(self):
        return bool(self.anim or self.parent)

    @contextmanager
    def rotated(self, axis, angle, pivot):
        """Every box added inside is rotated together: `with p.rotated("x", 30,
        (8, 4, 8)): p.box(...)`. Boxes of one group hide and shade each other."""
        old, self._rot = self._rot, _rot(axis, angle, pivot)
        try:
            yield self
        finally:
            self._rot = old

    def box(self, lo, hi, paint, *, side=None, up=None, down=None, north=None, south=None,
            east=None, west=None, only=None, solid=True, glow=False, rot=None):
        """A box. `paint` covers every face; the keywords override. `only`
        keeps just the named faces. `glow` makes the whole box emissive.
        `rot=(axis, angle, pivot)` turns it; pivot None is its own centre."""
        f = dict.fromkeys(DIRS, paint)
        if side:
            f.update(dict.fromkeys(SIDES, side))
        for k, v in dict(up=up, down=down, north=north, south=south, east=east, west=west).items():
            if v:
                f[k] = v
        if only:
            f = {k: v for k, v in f.items() if k in only}
        if rot:
            rot = _rot(rot[0], rot[1], rot[2] if len(rot) > 2 and rot[2] else [(a + b) / 2 for a, b in zip(lo, hi)])
        b = Box(lo, hi, f, solid, glow, rot or self._rot)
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
                over = {d: _share(cap or paint, lo, hi, l, h, d) for d in ends}
                self.box(l, h, side or paint, **{**over, **kw})

    def cyl(self, c, r, length, paint, axis="y", cap=None, side=None, **kw):
        """A round bar from point `c`, running `length` px along `axis`."""
        a = "xyz".index(axis)
        lo = [c[k] if k == a else c[k] - r for k in range(3)]
        hi = [c[k] + length if k == a else c[k] + r for k in range(3)]
        self.round(lo, hi, circle(r), paint, axis=axis, cap=cap, side=side, **kw)


class _Shaped:
    """A model seen while building one shape code: its parts are tagged."""

    def __init__(self, model, codes, tag):
        self._m, self._codes, self._tag = model, codes, tag

    def part(self, name, **kw):
        return self._m.part("%s@%s" % (name, self._tag), shapes=list(self._codes), **kw)

    def __getattr__(self, k):
        return getattr(self._m, k)


def _rot(axis, angle, pivot):
    v = AXES[axis] if isinstance(axis, str) else tuple(axis)
    n = math.sqrt(sum(a * a for a in v))
    return tuple(round(a / n, 6) for a in v), angle, tuple(pivot)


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
        f.px = paint(Face(W, H, pal=f.pal)).crop(x, y, f.w, f.h).px
    return Paint(fn)


class Model:
    """`shape_key` names the shape-code table; `attach` holds named points;
    `overhang` lets static boxes leave the footprint; `pose` fixes the drivers
    for the sheets; `contact` is how many tones a texel darkens where it meets
    another box (0 turns that off; it is the only shading the kit adds)."""

    def __init__(self, name, footprint, shape_key=None, overhang=False, res=16, pose=None, contact=1):
        self.name, self.footprint = name, tuple(footprint)
        self.shape_key, self.overhang, self.res = shape_key, overhang, res
        self.pose, self.contact = pose or {}, contact
        self.parts, self.attach, self.strips, self.variants = [], {}, {}, 0
        self.solid = {}             # what a player bumps into, by shape code, where that is not the footprint

    def part(self, name, **kw):
        p = Part(name, **kw)
        self.parts.append(p)
        return p

    def by_shape(self, codes, fn):
        """Shape variants by code: calls `fn(m, code)` for every code; parts it
        makes with `m.part(...)` are drawn for that code only."""
        for c in codes:
            fn(_Shaped(self, [c], c), c)

    def connect(self, bits, fn):
        """For pipes and walls: `fn(part, side)` builds one arm, drawn for every
        mask that has that side's bit. `bits` is {"north": 1, ...} or None for
        the usual N 1, E 2, S 4, W 8."""
        for side, bit in (bits or {"north": 1, "east": 2, "south": 4, "west": 8}).items():
            fn(self.part("arm_" + side, shapes=[c for c in range(16) if c & bit]), side)

    def strip(self, key, frame, frames=16):
        """A scrolling square texture: `frame(face, k)` draws frame k of 16."""
        self.strips[key] = (frame, frames)

    # ---- baking -------------------------------------------------------------
    def bake(self, pal, finish=None):
        """Paint every visible face and pack the texture. `finish(face, dir,
        pos, model, box)` is the direction's own last pass (wear, dirt), if it
        wants one; `pos(i, j)` gives a texel's place in the model."""
        self.pal = pal
        for part in self.parts:
            vox = {}
            for b in part.boxes:
                if b.rot not in vox:
                    vox[b.rot] = self._voxels(part, b.rot)
                v = vox[b.rot]
                for d, paint in b.paint.items():
                    if paint is None or (d == "down" and b.lo[1] <= 0 and not part.moves and not b.rot):
                        continue
                    if part.strip:
                        b.uv[d] = [b.lo[0] % self.res, b.lo[2] % self.res, (b.hi[0] - 1) % self.res + 1, (b.hi[2] - 1) % self.res + 1]
                        continue
                    n = DIRS[d][0]
                    w, h = b.dims(d)
                    outer = [[_add(b.texel_pos(d, i, j), n) for i in range(w)] for j in range(h)]
                    if all(p in v for row in outer for p in row):
                        continue
                    f = paint(Face(w, h, pal=pal))
                    if finish:
                        finish(f, d, lambda i, j, b=b, d=d: b.texel_pos(d, i, j), self, b)
                    if self.contact and b.solid and not b.glow:
                        self._occlude(f, d, outer, v)
                    if b.glow:
                        f.px = [[t and (t[0], t[1], 1) for t in row] for row in f.px]
                    b.face[d] = f
            if not part.strip:
                self._trim(part)
        self._pack()
        self.strip_sheets = {}
        for k, (frame, n) in self.strips.items():
            s = Face(self.res, self.res * n, pal=pal)
            for i in range(n):
                f = Face(self.res, self.res, pal=pal)
                frame(f, i)
                s.px[i * self.res:(i + 1) * self.res] = f.px
            self.strip_sheets[k] = s

    @staticmethod
    def _trim(part):
        """Where two faces of one part share a plane the later box wins: the
        earlier face loses the overlap and is split into what is left."""
        planes = {}
        for b in part.boxes:
            for d in b.face:
                n, ua, _, va, _ = DIRS[d]
                a = 3 - ua - va
                planes.setdefault((d, b.hi[a] if n[a] > 0 else b.lo[a], b.rot), []).append(b)
        extra = []
        for (d, _, rot), boxes in planes.items():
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
                    s = Box(lo, hi, {}, b.solid, b.glow, rot)
                    x = u0 - full[0] if us > 0 else full[2] - u1
                    y = v0 - full[1] if vs > 0 else full[3] - v1
                    s.face[d] = f.crop(x, y, u1 - u0, v1 - v0)
                    extra.append(s)
        part.boxes += extra

    def _voxels(self, part, rot):
        """Solid voxels that can cover or shade this part: itself, plus every
        other static part that appears in all the same shapes. A rotated box
        only meets boxes that share its exact rotation."""
        boxes = []
        for p in self.parts:
            if p is not part and (p.moves or part.moves):
                continue
            if p is not part and p.shapes and not (part.shapes and set(part.shapes) <= set(p.shapes)):
                continue
            boxes += [b for b in p.boxes if b.solid and b.rot == rot]
        return Voxels(boxes)

    def _occlude(self, f, d, outer, vox):
        """Contact shadow: a texel beside a wall or under a ledge steps down."""
        _, ua, _, va, _ = DIRS[d]
        steps = [tuple(s if k == ax else 0 for k in range(3)) for ax in (ua, va) for s in (-1, 1)]
        for j in range(f.h):
            for i in range(f.w):
                p = outer[j][i]
                if p not in vox and any(_add(p, q) in vox for q in steps):
                    f.step(i, j, -self.contact)

    def _pack(self):
        """Shelf-pack unique faces into the smallest power-of-two texture."""
        uniq = {}
        for p in self.parts:
            for b in p.boxes:
                for d, f in b.face.items():
                    uniq.setdefault(f.key(), []).append((b, d, f))
        order = sorted(uniq.values(), key=lambda v: (-v[0][2].h, -v[0][2].w))
        # Each face gets a 1 px gutter, filled from its own edge, so filtering
        # and rounding at a box edge never pick up a neighbour's colour.
        area = sum((v[0][2].w + 2) * (v[0][2].h + 2) for v in order)
        sizes = [(s << a, s) for s in (16, 32, 64, 128, 256, 512, 1024) for a in (0, 1)] + [(2048, 2048)]
        for W, H in sizes:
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
                        count[t[:2]] = count.get(t[:2], 0) + 1
        fill = max(sorted(count), key=count.get) if count else None
        self.sheet = Face(W, H, fill, self.pal)
        for v, (x, y) in zip(order, spots):
            f = v[0][2]
            for j in range(-1, f.h + 1):
                row = f.px[min(max(j, 0), f.h - 1)]
                self.sheet.px[y + j][x - 1:x + f.w + 1] = [row[0], *row, row[-1]]
            for b, d, _ in v:
                b.uv[d] = [x, y, x + f.w, y + f.h]

    # ---- export -------------------------------------------------------------
    def height(self):
        return math.ceil(max(c[1] for p in self.parts for b in p.boxes for c in corners(b.lo, b.hi, b.rot)))

    def to_json(self):
        lit = _lit(self.sheet)
        out = {"format": 1, "name": self.name, "footprint": list(self.footprint), "height": self.height(),
               "texture": BLOCK + "machine/" + self.name, "texture_size": [self.sheet.w, self.sheet.h]}
        if self.res != 16:
            out["pixels_per_block"] = self.res
        if lit:
            out["emissive"] = BLOCK + "machine/" + self.name + "_e"
        if self.shape_key:
            out["shape_key"] = self.shape_key
        if self.variants:
            out["variants"] = self.variants
        if self.overhang:
            out["overhang"] = True
        if self.pose:
            out["pose"] = self.pose
        if self.solid:
            out["solid"] = {str(k): v for k, v in self.solid.items()}
        if self.strips:
            out["strips"] = {}
            for k, (_, n) in self.strips.items():
                t = BLOCK + "strip/%s_%s" % (self.name, k)
                out["strips"][k] = {"texture": t, "frame": [self.res, self.res], "frames": n}
                if _lit(self.strip_sheets[k]):
                    out["strips"][k]["emissive"] = t + "_e"
        if self.attach:
            out["attach"] = self.attach
        out["parts"] = []
        for p in self.parts:
            q = {"name": p.name}
            for k in ("shapes", "strip", "parent", "anim", "lod"):
                v = getattr(p, k)
                if v is not None:
                    q[k] = v
            q["boxes"] = []
            for b in p.boxes:
                if not b.uv:
                    continue
                e = {"from": list(b.lo), "to": list(b.hi), "faces": b.uv}
                if b.rot:
                    e["rotation"] = {"axis": list(b.rot[0]), "angle": b.rot[1], "origin": list(b.rot[2])}
                if b.glow:
                    e["glow"] = True
                else:
                    em = [d for d, f in b.face.items() if _lit(f)]
                    if em:
                        e["emissive"] = em
                q["boxes"].append(e)
            out["parts"].append(q)
        return out

    def export(self, clear):
        """The tpmodel, and its images by path under textures/block. `clear` is
        {material: opacity}: those texels leave the texture for `<name>_g`, which
        holds them at their real alpha, and each box lists its faces that have
        one as "glass". A strip also gets its first frame alone, for when it stops."""
        out, me = self.to_json(), "machine/" + self.name
        pics = {me: image(self.sheet)}
        if "emissive" in out:
            pics[me + "_e"] = image(self.sheet, True)
        see, px, sheet = Image.new("RGBA", pics[me].size), pics[me].load(), self.sheet.px
        gx, found = see.load(), set()
        for p in out["parts"]:
            for b in p["boxes"] if "strip" not in p else ():
                faces = []
                for d, (u0, v0, u1, v1) in b["faces"].items():
                    at = [(u, v) for v in range(v0, v1) for u in range(u0, u1) if sheet[v][u] and sheet[v][u][0] in clear]
                    for u, v in at:
                        m, tone = sheet[v][u][:2]
                        gx[u, v] = (*self.pal.rgba((m, tone))[:3], round(255 * clear[m]))
                        px[u, v] = (0, 0, 0, 0)
                        found.add(m)
                    if at:
                        faces.append(d)
                if faces:
                    b["glass"] = faces
        if found:
            out["glass"] = out["texture"] + "_g"
            pics[me + "_g"] = see
        for k, s in out.get("strips", {}).items():
            t = "strip/%s_%s" % (self.name, k)
            pics[t] = image(self.strip_sheets[k])
            if "emissive" in s:
                pics[t + "_e"] = image(self.strip_sheets[k], True)
            pics[t + "_stopped"] = pics[t].crop((0, 0, *s["frame"]))
            s["stopped"] = s["texture"] + "_stopped"
        parts = out.pop("parts")                    # they read best last
        return {**out, "parts": parts}, pics


def dumps(model):
    """One box per line: readable diffs, still small."""
    j = dict(model)
    parts, chunks = j.pop("parts"), []
    for p in parts:
        head = json.dumps({k: v for k, v in p.items() if k != "boxes"}, separators=(",", ":"))[:-1] + ',"boxes":[\n'
        chunks.append(head + ",\n".join(json.dumps(b, separators=(",", ":")) for b in p["boxes"]) + "]}")
    return json.dumps(j, separators=(",", ":"))[:-1] + ',"parts":[\n' + ",\n".join(chunks) + "\n]}\n"


def _lit(f):
    return any(t and len(t) > 2 for row in f.px for t in row)


def _add(p, n):
    return p[0] + n[0], p[1] + n[1], p[2] + n[2]


def spin(p, rot):
    """Point `p` turned right-handed about the rotation's axis and origin."""
    (x, y, z), deg, o = rot
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    a, b, d = (p[k] - o[k] for k in range(3))
    k = (a * x + b * y + d * z) * (1 - c)
    return (a * c + (y * d - z * b) * s + x * k + o[0],
            b * c + (z * a - x * d) * s + y * k + o[1],
            d * c + (x * b - y * a) * s + z * k + o[2])


def corners(lo, hi, rot=None):
    out = [(x, y, z) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]
    return [spin(p, rot) for p in out] if rot else out


def quad(box, d):
    """Face `d` of an exported box: its corners as (x, y, z) and as texels, both top-left,
    bottom-left, bottom-right, top-right as seen from outside."""
    n, ua, us, va, vs = DIRS[d]
    lo, hi, (u0, v0, u1, v1) = box["from"], box["to"], box["faces"][d]
    at, a = [0, 0, 0], 3 - ua - va
    at[a] = hi[a] if n[a] > 0 else lo[a]
    pos = []
    for right, down in ((0, 0), (0, 1), (1, 1), (1, 0)):
        at[ua] = (hi if (us > 0) == bool(right) else lo)[ua]
        at[va] = (hi if (vs > 0) == bool(down) else lo)[va]
        pos.append(tuple(at))
    if "rotation" in box:
        q = box["rotation"]
        pos = [spin(p, (q["axis"], q["angle"], q["origin"])) for p in pos]
    return pos, [(u0, v0), (u0, v1), (u1, v1), (u1, v0)]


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


def image(face, emissive=False):
    """The texture, or only its emissive texels on clear."""
    im = Image.new("RGBA", (face.w, face.h))
    memo = {None: (0, 0, 0, 0)}
    px = []
    for row in face.px:
        for t in row:
            if emissive and t and len(t) < 3:
                t = None
            if t not in memo:
                memo[t] = face.pal.rgba(t)
            px.append(memo[t])
    im.putdata(px)
    return im
