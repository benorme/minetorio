"""Preview rasteriser. Reads exported tpmodel JSON and PNG, never the Python
objects, so a sheet is also a test of what the mod would load.

Every quad is one Pillow transform plus a depth test, so the per-pixel work is
in C. World space is 16 units to a TILE, so 8 to a Minecraft block and half a
unit to a texel of a 32-pixel model. A canvas pixel's alpha is 255 for ordinary
surfaces, 254 for ones that give off light, 0 for empty.

Opaque texels are drawn first, depth-tested. Translucent ones (see
Library.glass) are queued, then blended back to front over what is there.
"""
import slots
slots.take()
import json
import math
from itertools import accumulate
from operator import add
from pathlib import Path
from PIL import Image, ImageChops, ImageMath

UV = {"up": (1, 1, 0, 1, 2, 1), "down": (1, -1, 0, 1, 2, -1), "north": (2, -1, 0, -1, 1, -1),
      "south": (2, 1, 0, 1, 1, -1), "west": (0, -1, 2, 1, 1, -1), "east": (0, 1, 2, -1, 1, -1)}
LIT = 254
BACKDROP = (120, 126, 130)      # what glass shows when nothing at all is behind it
POSE = {"work": .3, "progress": .4, "arm_rot": 0.12, "aim": .08, "travel": 0.0}


def shade(n):
    """The host game's fixed block lighting: one level per face direction, no
    gradients. A turned face takes the level of the direction nearest to it."""
    x, y, z = abs(n[0]), abs(n[1]), abs(n[2])
    if y >= max(x, z) - 1e-6:
        return 1.0 if n[1] > 0 else .5
    return .8 if z >= x - 1e-6 else .6


# ---- transforms: 3x4 ----------------------------------------------------------
IDENT = ((1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 1, 0))


def mul(a, b):
    return tuple(tuple(sum(a[i][k] * b[k][j] for k in range(3)) + (a[i][3] if j == 3 else 0) for j in range(4)) for i in range(3))


def shift(x, y, z):
    return (1, 0, 0, x), (0, 1, 0, y), (0, 0, 1, z)


def rotate(axis, deg, pivot):
    x, y, z = axis
    c, s = round(math.cos(math.radians(deg)), 9), round(math.sin(math.radians(deg)), 9)
    k = 1 - c
    r = ((c + x * x * k, x * y * k - z * s, x * z * k + y * s, 0),
         (y * x * k + z * s, c + y * y * k, y * z * k - x * s, 0),
         (z * x * k - y * s, z * y * k + x * s, c + z * z * k, 0))
    return mul(shift(*pivot), mul(r, shift(*[-p for p in pivot])))


def point(m, p):
    return tuple(m[i][0] * p[0] + m[i][1] * p[1] + m[i][2] * p[2] + m[i][3] for i in range(3))


def turn(m, v):
    return tuple(m[i][0] * v[0] + m[i][1] * v[1] + m[i][2] * v[2] for i in range(3))


def cross(a, b):
    return a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def wave(kind, v):
    return 1 - abs(2 * (v % 1) - 1) if kind == "tri" else v


# ---- library --------------------------------------------------------------------
class Library:
    """A direction's exported models, as meshes. A mesh is a list of quads
    (P, U, V, w, h, texture key, uv, glow, ao): P the face's top-left corner, U and
    V one texel right and down, in world units with the footprint at 0,0.
    `glass` maps a colour (r, g, b) to its opacity; `ao` turns the smooth-light
    corner darkening on."""

    def __init__(self, folder, glass=None, ao=True):
        self.glass, self.ao, self.low, self.panes = glass or {}, ao, {}, {}
        self.dir, self.models, self.tex, self.crops, self.meshes, self.sprites = Path(folder), {}, {}, {}, {}, {}

    def has(self, name):
        return name in self.models or (self.dir / (name + ".json")).exists()

    def model(self, name):
        if name not in self.models:
            self.models[name] = json.loads((self.dir / (name + ".json")).read_text())
        return self.models[name]

    def add(self, name, image):
        """Register a plain texture (ground, stand-in blocks)."""
        self.tex[name] = (image.convert("RGBA"), None)
        return name

    def texture(self, ref):
        if ref not in self.tex:
            f = self.dir / (ref.rsplit("/", 1)[1] + ".png")
            e = f.with_name(f.stem + "_e.png")
            self.tex[ref] = (Image.open(f).convert("RGBA"), Image.open(e).convert("RGBA").getchannel("A") if e.exists() else None)
        return self.tex[ref]

    def pane(self, ref, uv):
        """The face's translucent texels as an opacity mask, or None."""
        if not self.glass or ref not in self.tex and "/" not in ref:
            return None
        if ref not in self.panes:
            im = self.texture(ref)[0]
            m = Image.new("L", im.size)
            m.putdata([self.glass.get(c[:3], 0) if c[3] >= 128 else 0 for c in im.getdata()])
            self.panes[ref] = m if m.getbbox() else None
        m = self.panes[ref]
        if m is None:
            return None
        key = (ref, uv)
        if key not in self.panes:
            c = m.crop(uv)
            self.panes[key] = c if c.getbbox() else None
        return self.panes[key]

    def crop(self, ref, uv, sh, glow, fu, fv, ao=None, glass=False):
        """One face, shaded, with light-giving texels marked. fu, fv shrink it
        by averaging when texels are smaller than pixels, as mipmaps do. `ao`
        is (w, h, bytes), brightness on a coarse grid over the face. With
        `glass` the result holds only the translucent texels, alpha = opacity."""
        key = (ref, *uv, sh, glow, fu, fv, ao, glass)
        c = self.crops.get(key)
        if c is None:
            im, em = self.texture(ref)
            im = im.crop(uv)
            a = im.getchannel("A").point(lambda v: 255 if v >= 128 else 0)
            pane = self.pane(ref, uv)
            if glass:
                a = pane
            elif pane:
                a = ImageChops.subtract(a, pane.point(lambda v: 255 if v else 0))
            e = a if glow else ImageChops.darker(a, em.crop(uv)) if em else None
            full = im.convert("RGB")
            dim = full if glow or sh == 1 else full.point([int(i * sh + .5) for i in range(256)] * 3)
            if ao and not glow:
                f = Image.frombytes("L", ao[:2], ao[2]).resize(dim.size, Image.BILINEAR)
                dim = ImageChops.multiply(dim, Image.merge("RGB", (f, f, f)))
            if e and not glow:
                dim.paste(full, (0, 0), e)
            if fu > 1 or fv > 1:
                size = max(1, math.ceil(im.width / fu)), max(1, math.ceil(im.height / fv))
                dim.putalpha(a)
                dim = dim.resize(size, Image.BOX)
                a = dim.getchannel("A") if glass else dim.getchannel("A").point(lambda v: 255 if v >= 128 else 0)
                dim = dim.convert("RGB")
                e = e and e.resize(size, Image.BOX).point(lambda v: 255 if v >= 110 else 0)
            if e and not glass:
                a = ImageChops.subtract(a, ImageChops.darker(a, e).point(lambda v: 255 - LIT if v else 0))
            dim.putalpha(a)
            c = self.crops[key] = dim
        return c

    def mesh(self, name, shape=0, pose=None):
        key = (name, shape, tuple(sorted(pose.items())) if pose else None)
        if key in self.meshes:
            return self.meshes[key]
        m = self.model(name)
        k = 16 / m.get("pixels_per_block", 16)
        drv = {**POSE, "arm_ext": m.get("attach", {}).get("rest_ext", 1), **m.get("pose", {}), **(pose or {})}
        world, out, solids = {}, [], []
        root = ((k, 0, 0, 0), (0, k, 0, 0), (0, 0, k, 0))
        for p in m["parts"]:
            t = world.get(p.get("parent"), root)
            a = p.get("anim")
            if a:
                d = a.get("offset", 0) + a["scale"] * wave(a.get("wave"), a.get("rate", 1) * drv[a["driver"]])
                t = mul(t, shift(*[c * d for c in a["axis"]]) if a["kind"] == "slide" else rotate(a["axis"], d, a["pivot"]))
            world[p["name"]] = t
            if "shapes" in p and shape not in p["shapes"]:
                continue
            ref = m["strips"][p["strip"]]["texture"] if "strip" in p else m["texture"]
            for b in p["boxes"]:
                r = b.get("rotation")
                tb = mul(t, rotate(r["axis"], r["angle"], r["origin"])) if r else t
                out += box_quads(tb, b["from"], b["to"], b["faces"], ref, b.get("glow", False))
                if not any(self.pane(ref, tuple(uv)) for uv in b["faces"].values()):
                    solids.append((tb, b["from"], b["to"]))
        if self.ao and solids:
            g = Solid(solids)
            out = [(*q[:8], None if q[7] else g.light(q)) for q in out]
            self.low[key] = g.contact(m["footprint"])
        self.meshes[key] = out
        return out

    def footprint(self, name):
        return self.model(name)["footprint"]


class Solid:
    """What a model fills, on a grid of one cell per unit (two texels), summed
    so that the filled part of any region is eight look-ups. Below y = 0 is
    ground and counts as filled. Used only for corner darkening."""
    REACH, DEPTH = 4, .6        # half a Minecraft block; how dark full cover would be

    def __init__(self, boxes):
        spans = []
        for t, lo, hi in boxes:
            pts = [point(t, (x, y, z)) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]
            a, b = [min(p[i] for p in pts) for i in range(3)], [max(p[i] for p in pts) for i in range(3)]
            turned = any(sum(abs(t[i][j]) > 1e-6 for j in range(3)) > 1 for i in range(3))
            spans.append(([math.ceil(v - .5) for v in a], [math.ceil(v - .5) for v in b], turned and (t, lo, hi)))
        o = self.o = [min(s[0][i] for s in spans) for i in range(3)]
        o[1] = max(o[1], 0)
        n = self.n = [max(max(s[1][i] for s in spans) - o[i], 1) for i in range(3)]
        nx, ny, nz = n
        g = self.g = bytearray(nx * ny * nz)            # index (z * ny + y) * nx + x
        for a, b, turned in spans:
            x0, y0, z0 = (max(a[i] - o[i], 0) for i in range(3))
            x1, y1, z1 = (b[i] - o[i] for i in range(3))
            if x1 <= x0 or y1 <= y0 or z1 <= z0:
                continue
            if not turned:
                run = b"\1" * (x1 - x0)
                for z in range(z0, z1):
                    for y in range(y0, y1):
                        k = (z * ny + y) * nx
                        g[k + x0:k + x1] = run
                continue
            t, lo, hi = turned
            cols = [[t[i][j] for i in range(3)] for j in range(3)]
            sq = [dot(c, c) for c in cols]
            for z in range(z0, z1):
                for y in range(y0, y1):
                    for x in range(x0, x1):
                        p = [c + o[i] + .5 - t[i][3] for i, c in enumerate((x, y, z))]
                        if all(lo[j] - .5 <= dot(cols[j], p) / sq[j] <= hi[j] + .5 for j in range(3)):
                            g[(z * ny + y) * nx + x] = 1
        self.sx = nx + 1
        self.sy = (nx + 1) * (ny + 1)
        zero, s = [0] * self.sx, []
        prev = [0] * self.sy
        s += prev
        for z in range(nz):
            cur, row = zero[:], zero
            for y in range(ny):
                k = (z * ny + y) * nx
                row = list(map(add, row, accumulate(g[k:k + nx], initial=0)))
                cur += row
            prev = list(map(add, prev, cur))
            s += prev
        self.s = s

    def filled(self, a, b):
        """Cells filled in the box from a to b (whole numbers)."""
        o, n, s = self.o, self.n, self.s
        under = max(0, min(b[1], 0) - a[1]) * (b[0] - a[0]) * (b[2] - a[2])
        x0, y0, z0 = (min(max(a[i] - o[i], 0), n[i]) for i in range(3))
        x1, y1, z1 = (min(max(b[i] - o[i], 0), n[i]) for i in range(3))
        if x1 <= x0 or y1 <= y0 or z1 <= z0:
            return under
        X, Y = self.sx, self.sy
        p, q, r, t = z0 * Y + y0 * X, z0 * Y + y1 * X, z1 * Y + y0 * X, z1 * Y + y1 * X
        return under + s[t + x1] - s[t + x0] - s[r + x1] + s[r + x0] - s[q + x1] + s[q + x0] + s[p + x1] - s[p + x0]

    def light(self, quad):
        """(w, h, bytes): how bright each spot of a face is, every four texels,
        or None where nothing is near."""
        P, U, V, w, h = quad[:5]
        lu, lv = math.sqrt(dot(U, U)) * w, math.sqrt(dot(V, V)) * h
        nu, nv = max(1, round(lu / 2)), max(1, round(lv / 2))
        n = cross(U, V)
        L = math.sqrt(dot(n, n))
        n = [-c / L for c in n]
        R, ax = self.REACH, max(range(3), key=lambda i: abs(n[i]))
        vol = R * (2 * R) ** 2
        flat = abs(n[ax]) > .999
        out = bytearray()
        for j in range(nv):
            for i in range(nu):
                a, b = (i + .5) * w / nu, (j + .5) * h / nv
                p = [P[k] + a * U[k] + b * V[k] for k in range(3)]
                if flat:
                    lo, hi = [round(c) - R for c in p], [round(c) + R for c in p]
                    if n[ax] > 0:
                        lo[ax] = math.ceil(p[ax] - .01)
                        hi[ax] = lo[ax] + R
                    else:
                        hi[ax] = math.floor(p[ax] + .01)
                        lo[ax] = hi[ax] - R
                    f = self.filled(lo, hi) / vol
                else:                                   # a turned face: probe a few points off its surface
                    f = 0
                    for d in (1.5, 3.2):
                        for s, t in ((d, 0), (-d, 0), (0, d), (0, -d)):
                            q = [math.floor(p[k] + n[k] * d + s * U[k] * w / lu + t * V[k] * h / lv) for k in range(3)]
                            f += self.filled(q, [c + 1 for c in q])
                    f /= 8
                out.append(round(255 * (1 - self.DEPTH * f)))
        return (nu, nv, bytes(out)) if min(out) < 252 else None

    def contact(self, foot):
        """How much stands on or just over each spot of the ground, a pixel to a unit."""
        M = 16
        w, d = foot[0] * 16 + 2 * M, foot[1] * 16 + 2 * M
        out, (ox, _, oz), (nx, ny, nz) = Image.new("L", (w, d)), self.o, self.n
        if self.o[1] >= self.REACH:
            return out
        f = lambda x, z: 255 * self.filled((x, 0, z), (x + 1, self.REACH, z + 1)) // self.REACH      # noqa: E731
        im = Image.new("L", (nx, nz))
        im.putdata([f(x + ox, z + oz) for z in range(nz) for x in range(nx)])
        out.paste(im, (ox + M, oz + M))
        return out


def box_quads(t, lo, hi, faces, ref, glow=False):
    out = []
    for d, uv in faces.items():
        ax, s, ua, us, va, vs = UV[d]
        p, u, v = [0, 0, 0], [0, 0, 0], [0, 0, 0]
        p[ax] = hi[ax] if s > 0 else lo[ax]
        p[ua], u[ua] = (lo[ua], 1) if us > 0 else (hi[ua], -1)
        p[va], v[va] = (lo[va], 1) if vs > 0 else (hi[va], -1)
        w, h = uv[2] - uv[0], uv[3] - uv[1]
        u[ua] *= (hi[ua] - lo[ua]) / w
        v[va] *= (hi[va] - lo[va]) / h
        out.append((point(t, p), turn(t, u), turn(t, v), w, h, ref, tuple(uv), glow, None))
    return out


def placed(quads, w, h, at, direction=0, y=0):
    """Turn a mesh with a w by h footprint and set its corner on tile `at`."""
    if direction:
        rw, rh = (h, w) if (direction // 4) % 2 else (w, h)
        t = mul(shift(at[0] * 16 + rw * 8 - w * 8, y, at[1] * 16 + rh * 8 - h * 8), rotate((0, -1, 0), direction * 22.5, (w * 8, 0, h * 8)))
        return [(point(t, p), turn(t, u), turn(t, v), *r) for p, u, v, *r in quads]
    dx, dz = at[0] * 16, at[1] * 16
    return [((p[0] + dx, p[1] + y, p[2] + dz), u, v, *r) for p, u, v, *r in quads]


# ---- cameras ------------------------------------------------------------------------
class Ortho:
    """Parallel projection: rows give screen x, screen y and nearness."""
    persp = False

    def __init__(self, x, y, near):
        self.m, self.o = (x, y, near), (0, 0)
        n = math.sqrt(dot(near, near))
        self.view = tuple(-a / n for a in near)

    def to(self, ox, oy):
        c = Ortho(*self.m)
        c.o = (ox, oy)
        return c

    def at(self, p):
        return dot(self.m[0], p) + self.o[0], dot(self.m[1], p) + self.o[1]


def iso(k=2):
    """From the south-east, above. At k=2 a block is 64 px tall and a texel of
    a top face is 4 px by 2 px."""
    return Ortho((2 * k, 0, -2 * k), (k, -2 * k, k), (1, 1, 1))


def top(s=4):
    """Straight down, north up, s px per texel."""
    return Ortho((s, 0, 0), (0, 0, s), (0, 1, 0))


def oblique(q=8):
    """High oblique from the south-south-east, pitch about 49 degrees. Rigid,
    and a tile step is a whole number of pixels when q is a multiple of 4."""
    p, r = .75, math.sqrt(5)
    h = q * r * math.sqrt(1 - p * p)
    return Ortho((2 * q / 16, 0, -q / 16), (p * q / 16, -h / 16, 2 * p * q / 16), (1, 5 * q * p / h, 2))


class Eye:
    """Perspective, as a player sees it. yaw 0 looks north, 90 east."""
    persp = True

    def __init__(self, w, h, pos, yaw, pitch, fov=70):
        self.w, self.h, self.pos = w, h, pos
        y, p = math.radians(yaw), math.radians(pitch)
        f = (math.sin(y) * math.cos(p), math.sin(p), -math.cos(y) * math.cos(p))
        r = (math.cos(y), 0, math.sin(y))
        u = cross(r, f)
        self.k = h / 2 / math.tan(math.radians(fov / 2))
        # homogeneous pixel rows, principal point folded in
        self.rows = (tuple(self.k * r[i] + w / 2 * f[i] for i in range(3)), tuple(-self.k * u[i] + h / 2 * f[i] for i in range(3)), f)

    def at(self, p):
        d = [p[i] - self.pos[i] for i in range(3)]
        z = dot(self.rows[2], d)
        return dot(self.rows[0], d) / z, dot(self.rows[1], d) / z


NEAR = 0.5          # px in front of the eye


class Canvas:
    def __init__(self, w, h, bg=(0, 0, 0, 0), persp=False):
        self.w, self.h = w, h
        self.col = Image.new("RGBA", (w, h), bg)
        self.z = Image.new("F", (w, h), 0.0 if persp else -1e9)
        self.x, self.y = _ramps(w, h)
        self.late = []

    def quads(self, lib, cam, qs):
        for q in qs:
            self.quad(lib, cam, *q)
            if lib.pane(q[5], q[6]):
                self.late.append((lib, cam, q))
        return self

    def settle(self):
        """Blend the queued glass, farthest first."""
        def far(e):
            _, cam, (p, u, v, w, h, *_) = e
            c = [p[i] + u[i] * w / 2 + v[i] * h / 2 for i in range(3)]
            return -math.dist(c, cam.pos) if cam.persp else dot(cam.m[2], c)
        late, self.late = sorted(self.late, key=far), []
        for lib, cam, q in late:
            self.quad(lib, cam, *q, glass=True)
        return self

    def quad(self, lib, cam, p, u, v, w, h, ref, uv, glow, ao=None, glass=False):
        n = cross(u, v)                                         # points into the surface
        if cam.persp:
            d = [p[i] - cam.pos[i] for i in range(3)]
            if dot(n, d) <= 0:
                return
            M = [(dot(r, u), dot(r, v), dot(r, d)) for r in cam.rows]
            poly = [(a * M[0][0] + b * M[0][1] + M[0][2], a * M[1][0] + b * M[1][1] + M[1][2], a * M[2][0] + b * M[2][1] + M[2][2])
                    for a, b in ((0, 0), (w, 0), (w, h), (0, h))]
            if any(c[2] < NEAR for c in poly):
                poly = _clip(poly)
                if not poly:
                    return
            pts = [(c[0] / c[2], c[1] / c[2]) for c in poly]
        else:
            if dot(n, cam.view) <= 1e-9:
                return
            X, Y, N = cam.m
            a, b, d, e = dot(X, u), dot(X, v), dot(Y, u), dot(Y, v)
            ox, oy = cam.at(p)
            pts = ((ox, oy), (ox + a * w, oy + d * w), (ox + b * h, oy + e * h), (ox + a * w + b * h, oy + d * w + e * h))
        x0 = max(0, math.floor(min(q[0] for q in pts)))
        x1 = min(self.w, math.ceil(max(q[0] for q in pts)))
        y0 = max(0, math.floor(min(q[1] for q in pts)))
        y1 = min(self.h, math.ceil(max(q[1] for q in pts)))
        if x0 >= x1 or y0 >= y1:
            return
        # screen pixel -> texel, as rows (over a common third row in perspective)
        if cam.persp:
            r = _inverse(M)
            if r is None:
                return
            r = [(q[0], q[1], q[0] * x0 + q[1] * y0 + q[2]) for q in r]
            na, nb, nc = r[2]
            cx = sum(q[0] for q in pts) / len(pts), sum(q[1] for q in pts) / len(pts)
            iz = na * (cx[0] - x0) + nb * (cx[1] - y0) + nc
            # texel size on screen at the face's middle
            tu = [r[0][i] / iz for i in (0, 1)], [r[1][i] / iz for i in (0, 1)]
            U = (r[0][0] * (cx[0] - x0) + r[0][1] * (cx[1] - y0) + r[0][2]) / iz, (r[1][0] * (cx[0] - x0) + r[1][1] * (cx[1] - y0) + r[1][2]) / iz
            A, B, C, D = tu[0][0] - U[0] * na / iz, tu[0][1] - U[0] * nb / iz, tu[1][0] - U[1] * na / iz, tu[1][1] - U[1] * nb / iz
            det = A * D - B * C
            if not det:
                return
            su, sv = math.hypot(D, C) / abs(det), math.hypot(B, A) / abs(det)
        else:
            det = a * e - b * d
            if abs(det) < 1e-9:
                return
            r = [(e / det, -b / det), (-d / det, a / det)]
            r = [(*q, q[0] * (x0 - ox) + q[1] * (y0 - oy)) for q in r]
            nu, nv = dot(N, u), dot(N, v)
            na, nb = nu * r[0][0] + nv * r[1][0], nu * r[0][1] + nv * r[1][1]
            nc = dot(N, p) + nu * r[0][2] + nv * r[1][2]
            su, sv = math.hypot(a, d), math.hypot(b, e)
        fu, fv = _mip(su), _mip(sv)
        L = math.sqrt(dot(n, n))
        tex = lib.crop(ref, uv, shade((-n[0] / L, -n[1] / L, -n[2] / L)), glow, fu, fv, ao, glass)
        # to the crop's own texels, pulled in a hair so that shared edges close
        ku, kv = tex.width / w, tex.height / h
        eu, ev = 1 - .006 / tex.width, 1 - .006 / tex.height
        ru, rv = [c * ku * eu for c in r[0]], [c * kv * ev for c in r[1]]
        size = (x1 - x0, y1 - y0)
        if cam.persp:
            bu, bv = tex.width * (1 - eu) / 2, tex.height * (1 - ev) / 2
            ru, rv = [a + bu * b for a, b in zip(ru, r[2])], [a + bv * b for a, b in zip(rv, r[2])]
            if abs(nc) < 1e-12:
                nc = 1e-12
            im = tex.transform(size, Image.PERSPECTIVE, (*(c / nc for c in ru), *(c / nc for c in rv), na / nc, nb / nc), Image.NEAREST)
        else:
            ru[2] += tex.width * (1 - eu) / 2
            rv[2] += tex.height * (1 - ev) / 2
            im = tex.transform(size, Image.AFFINE, (*ru, *rv), Image.NEAREST)
        self.put(im, x0, y0, na, nb, nc, x1, y1, glass)

    def put(self, im, x0, y0, na, nb, nc, x1, y1, glass=False):
        box = (x0, y0, x1, y1)
        size = (0, 0, x1 - x0, y1 - y0)
        near = ImageMath.lambda_eval(lambda k: k["x"] * na + k["y"] * nb + nc, x=self.x.crop(size), y=self.y.crop(size))
        (self.blend if glass else self.merge)(im, near, box)

    def blend(self, im, near, box):
        a = im.getchannel("A")
        mask = ImageMath.lambda_eval(lambda k: k["convert"]((k["n"] > k["z"]) * k["a"], "L"), n=near, z=self.z.crop(box), a=a)
        if not mask.getbbox():
            return
        under = self.col.crop(box)
        empty = under.getchannel("A").point(lambda v: 0 if v else 255)
        keep = ImageChops.lighter(under.getchannel("A"), mask.point(lambda v: 255 if v else 0))
        keep.paste(under.getchannel("A"), (0, 0), ImageChops.invert(empty))
        rgb = under.convert("RGB")
        rgb.paste(BACKDROP, (0, 0), empty)
        rgb.paste(im.convert("RGB"), (0, 0), mask)
        rgb.putalpha(keep)
        self.col.paste(rgb, box[:2])

    def merge(self, im, near, box):
        mask = ImageMath.lambda_eval(lambda k: k["convert"]((k["n"] > k["z"]) * (k["a"] > 0) * 255, "L"), n=near, z=self.z.crop(box), a=im.getchannel("A"))
        self.col.paste(im, box[:2], mask)
        self.z.paste(near, box[:2], mask)

    def sprite(self, spr, dx, dy, near):
        """Lay down a cached drawing, still depth-tested."""
        im, z, sx, sy = spr
        x0, y0 = dx + sx, dy + sy
        a, b, c, d = max(0, -x0), max(0, -y0), min(im.width, self.w - x0), min(im.height, self.h - y0)
        if a >= c or b >= d:
            return
        if (a, b, c, d) != (0, 0, im.width, im.height):
            im, z = im.crop((a, b, c, d)), z.crop((a, b, c, d))
        self.merge(im, ImageMath.lambda_eval(lambda k: k["z"] + near, z=z), (x0 + a, y0 + b, x0 + c, y0 + d))

    def lit_mask(self):
        self.settle()
        return self.col.getchannel("A").point(lambda v: 255 if v == LIT else 0)

    def image(self, bg=None):
        """RGB, over a flat colour where nothing was drawn."""
        self.settle()
        rgb = self.col.convert("RGB")
        if bg:
            rgb.paste(bg, (0, 0), self.col.getchannel("A").point(lambda v: 0 if v else 255))
        return rgb

    def shape(self):
        """Mask of everything drawn."""
        self.settle()
        return self.col.getchannel("A").point(lambda v: 255 if v else 0)

    def night(self, bg, dim=(.19, .21, .30)):
        """Only light-giving texels keep their brightness."""
        day = self.image(bg)
        out = day.point([int(i * d) for d in dim for i in range(256)])
        out.paste(day, (0, 0), self.lit_mask())
        return out


_RAMP = {}


def _ramps(w, h):
    """x and y of each pixel's centre, as float images shared by all canvases."""
    W, H = max(w, _RAMP.get("w", 0)), max(h, _RAMP.get("h", 0))
    if (W, H) != (_RAMP.get("w"), _RAMP.get("h")):
        x, y = Image.new("F", (W, 1)), Image.new("F", (1, H))
        x.putdata([i + .5 for i in range(W)])
        y.putdata([i + .5 for i in range(H)])
        _RAMP.update(w=W, h=H, x=x.resize((W, H), Image.NEAREST), y=y.resize((W, H), Image.NEAREST))
    return _RAMP["x"], _RAMP["y"]


def _mip(s):
    return 1 if s >= .7 else 2 ** max(0, round(-math.log2(max(s, 1e-3))))


def _clip(poly):
    out = []
    for a, b in zip(poly, poly[1:] + poly[:1]):
        if a[2] >= NEAR:
            out.append(a)
        if (a[2] >= NEAR) != (b[2] >= NEAR):
            t = (NEAR - a[2]) / (b[2] - a[2])
            out.append(tuple(a[i] + t * (b[i] - a[i]) for i in range(3)))
    return out


def _inverse(m):
    (a, b, c), (d, e, f), (g, h, i) = m
    A, B, C = e * i - f * h, f * g - d * i, d * h - e * g
    det = a * A + b * B + c * C
    if abs(det) < 1e-9:
        return None
    return ((A / det, (c * h - b * i) / det, (b * f - c * e) / det),
            (B / det, (a * i - c * g) / det, (c * d - a * f) / det),
            (C / det, (b * g - a * h) / det, (a * e - b * d) / det))


def bounds(cam, qs):
    pts = [cam.at([p[i] + a * u[i] + b * v[i] for i in range(3)]) for p, u, v, w, h, *_ in qs for a in (0, w) for b in (0, h)]
    if not pts:
        return 0, 0, 1, 1
    return (math.floor(min(p[0] for p in pts)), math.floor(min(p[1] for p in pts)),
            math.ceil(max(p[0] for p in pts)), math.ceil(max(p[1] for p in pts)))


def render(lib, cam, qs):
    """A tight sprite of some quads: (image, nearness, x, y)."""
    x0, y0, x1, y1 = bounds(cam, qs)
    c = Canvas(max(1, x1 - x0), max(1, y1 - y0)).quads(lib, cam.to(-x0, -y0), qs).settle()
    return c.col, c.z, x0, y0


def sprite(lib, cam, name, shape=0, direction=0, pose=None):
    """One model in one state from one parallel camera, drawn once and kept."""
    key = (cam.m, name, shape, direction, tuple(sorted(pose.items())) if pose else None)
    if key not in lib.sprites:
        w, h = lib.footprint(name)
        lib.sprites[key] = render(lib, cam.to(0, 0), placed(lib.mesh(name, shape, pose), w, h, (0, 0), direction))
    return lib.sprites[key]


def place(canvas, lib, cam, name, at, direction=0, shape=0, pose=None, exact=False):
    """Lay a model down from its cached drawing. `exact` redraws it if it has
    glass, so that the glass shows what stands behind the model too."""
    if exact and any(lib.pane(q[5], q[6]) for q in lib.mesh(name, shape, pose)):
        canvas.quads(lib, cam, placed(lib.mesh(name, shape, pose), *lib.footprint(name), at, direction))
        return
    spr = sprite(lib, cam, name, shape, direction, pose)
    p = (at[0] * 16, 0, at[1] * 16)
    x, y = cam.at(p)
    canvas.sprite(spr, round(x), round(y), dot(cam.m[2], p))
