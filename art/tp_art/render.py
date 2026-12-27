"""Preview renderer. Reads the exported tpmodel JSON and PNGs, not the Python
objects, so a preview is also a test of what the mod will load."""
import json
import math
from pathlib import Path
from PIL import Image

SHADE = {"up": 1.0, "down": .5, "north": .8, "south": .8, "east": .62, "west": .62}
NORMAL = {"up": (1, 1), "down": (1, -1), "north": (2, -1), "south": (2, 1), "west": (0, -1), "east": (0, 1)}
UV = {"up": (0, 1, 2, 1), "down": (0, 1, 2, -1), "north": (0, -1, 1, -1),
      "south": (0, 1, 1, -1), "west": (2, 1, 1, -1), "east": (2, -1, 1, -1)}
BG = (47, 48, 48)                 # overcast


# ---- 3x4 rigid transforms ---------------------------------------------------
IDENT = ((1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 1, 0))


def mul(a, b):
    return tuple(tuple(sum(a[i][k] * b[k][j] for k in range(3)) + (a[i][3] if j == 3 else 0)
                       for j in range(4)) for i in range(3))


def shift(x, y, z):
    return ((1, 0, 0, x), (0, 1, 0, y), (0, 0, 1, z))


def rotate(axis, deg, pivot):
    x, y, z = axis
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    c, s = round(c, 9), round(s, 9)
    k = 1 - c
    r = ((c + x * x * k, x * y * k - z * s, x * z * k + y * s, 0),
         (y * x * k + z * s, c + y * y * k, y * z * k - x * s, 0),
         (z * x * k - y * s, z * y * k + x * s, c + z * z * k, 0))
    return mul(shift(*pivot), mul(r, shift(*[-p for p in pivot])))


def apply(m, p, w=1):
    return tuple(m[i][0] * p[0] + m[i][1] * p[1] + m[i][2] * p[2] + m[i][3] * w for i in range(3))


def invert(m):
    r = tuple(tuple(m[j][i] for j in range(3)) for i in range(3))
    t = [-sum(r[i][k] * m[k][3] for k in range(3)) for i in range(3)]
    return tuple(r[i] + (t[i],) for i in range(3))


# ---- library ----------------------------------------------------------------
class Library:
    def __init__(self, assets):
        self.assets, self.models, self.tex = Path(assets), {}, {}

    def model(self, name):
        if name not in self.models:
            self.models[name] = json.loads((self.assets / "tpmodels" / (name + ".json")).read_text())
        return self.models[name]

    def texture(self, ref):
        if ref not in self.tex:
            im = Image.open(self.assets / "textures" / (ref.split(":")[1] + ".png")).convert("RGBA")
            self.tex[ref] = (im.width, im.height, list(im.get_flattened_data()))
        return self.tex[ref]


def wave(kind, v):
    if kind == "tri":
        f = v % 1
        return 1 - abs(2 * f - 1)
    return v


def quads(lib, name, at=(0, 0), direction=0, shape=0, drivers=None):
    """Yield (transform, face, plane, lo, hi, uv, texture, glow)."""
    m = lib.model(name)
    w, h = m["footprint"]
    ox, oz = at[0] * 16, at[1] * 16
    # rotate about the footprint centre, then keep the rotated corner on `at`
    rw, rh = (h, w) if (direction // 4) % 2 else (w, h)
    base = mul(shift(ox + rw * 8 - w * 8, (drivers or {}).get("lift", 0), oz + rh * 8 - h * 8),
               rotate((0, -1, 0), direction * 22.5, (w * 8, 0, h * 8)))
    drv = dict(work=.3, progress=0.0, arm_rot=0.0, arm_ext=None, aim=0.0, travel=0.0)
    drv.update(drivers or {})
    world = {}
    for p in m["parts"]:
        t = world.get(p.get("parent"), base)
        a = p.get("anim")
        if a:
            v = drv[a["driver"]]
            v = m.get("attach", {}).get("rest_ext", 1) if v is None else v
            d = a.get("offset", 0) + a["scale"] * wave(a.get("wave"), a.get("rate", 1) * v)
            t = mul(t, shift(*[c * d for c in a["axis"]]) if a["kind"] == "slide"
                    else rotate(a["axis"], d, a["pivot"]))
        world[p["name"]] = t
        if "shapes" in p and shape not in p["shapes"]:
            continue
        ref = m["strips"][p["strip"]]["texture"] if "strip" in p else m["texture"]
        for b in p["boxes"]:
            for d, uv in b["faces"].items():
                ax, s = NORMAL[d]
                yield (t, d, b["to"][ax] if s > 0 else b["from"][ax], b["from"], b["to"], uv, ref, b.get("glow"))


# ---- cameras: pixel -> ray, point -> pixel ----------------------------------
class Iso:
    """2:1 dimetric from the south-east, above. A texel is 4 px by 2 px."""
    dir = (-1, -1, -1)

    def __init__(self, ox, oy):
        self.ox, self.oy = ox, oy

    def project(self, p):
        return self.ox + 2 * (p[0] - p[2]), self.oy + (p[0] + p[2]) - 2 * p[1]

    def ray(self, i, j):
        a, b = (i - self.ox) / 2, j - self.oy
        return ((a + b) / 2 + 500, 500, (b - a) / 2 + 500), self.dir


class Top:
    dir = (0, -1, 0)

    def __init__(self, ox, oy, s=2):
        self.ox, self.oy, self.s = ox, oy, s

    def project(self, p):
        return self.ox + p[0] * self.s, self.oy + p[2] * self.s

    def ray(self, i, j):
        return ((i - self.ox) / self.s, 1000, (j - self.oy) / self.s), self.dir


class Front:
    """Straight on from the south."""
    dir = (0, 0, -1)

    def __init__(self, ox, oy, s=2):
        self.ox, self.oy, self.s = ox, oy, s

    def project(self, p):
        return self.ox + p[0] * self.s, self.oy - p[1] * self.s

    def ray(self, i, j):
        return ((i - self.ox) / self.s, (self.oy - j) / self.s, 1000), self.dir


class Eye:
    """Perspective, as a player sees it."""

    def __init__(self, w, h, pos, yaw, pitch, fov=70):
        self.w, self.h, self.pos = w, h, pos
        y, p = math.radians(yaw), math.radians(pitch)     # yaw 0 looks north
        self.f = (math.sin(y) * math.cos(p), math.sin(p), -math.cos(y) * math.cos(p))
        self.r = (math.cos(y), 0, math.sin(y))
        r, f = self.r, self.f
        self.u = (r[1] * f[2] - r[2] * f[1], r[2] * f[0] - r[0] * f[2], r[0] * f[1] - r[1] * f[0])
        self.k = h / 2 / math.tan(math.radians(fov / 2))

    def project(self, p):
        d = [p[i] - self.pos[i] for i in range(3)]
        z = sum(d[i] * self.f[i] for i in range(3))
        if z < 1:
            return None
        return (self.w / 2 + self.k * sum(d[i] * self.r[i] for i in range(3)) / z,
                self.h / 2 - self.k * sum(d[i] * self.u[i] for i in range(3)) / z)

    def ray(self, i, j):
        a, b = (i - self.w / 2) / self.k, (self.h / 2 - j) / self.k
        return self.pos, tuple(self.f[n] + a * self.r[n] + b * self.u[n] for n in range(3))


TINT = (.93, .95, .97)              # flat grey light


class Canvas:
    def __init__(self, w, h, bg=BG):
        self.w, self.h = w, h
        self.col = [bg] * (w * h)
        self.z = [1e18] * (w * h)

    def draw(self, lib, cam, qs):
        for q in qs:
            self.quad(lib, cam, *q)
        return self

    def quad(self, lib, cam, t, d, plane, lo, hi, uv, ref, glow):
        ax, s = NORMAL[d]
        ua, us, va, vs = UV[d]
        inv = invert(t)
        persp = isinstance(cam, Eye)
        n = [0, 0, 0]
        n[ax] = s
        wn = apply(t, n, 0)
        c = [(lo[k] + hi[k]) / 2 for k in range(3)]
        c[ax] = plane
        view = cam.dir if not persp else [apply(t, c)[k] - cam.pos[k] for k in range(3)]
        if not persp and sum(wn[k] * view[k] for k in range(3)) >= -1e-9:
            return
        if persp:
            e = apply(inv, cam.pos)
            if (e[ax] - plane) * s <= 0:
                return
        pts = []
        for a in (lo[ua], hi[ua]):
            for b in (lo[va], hi[va]):
                p = [0, 0, 0]
                p[ax], p[ua], p[va] = plane, a, b
                pts.append(cam.project(apply(t, p)))
        if None in pts:
            if all(p is None for p in pts):
                return
            x0, x1, y0, y1 = 0, self.w, 0, self.h
        else:
            x0 = max(0, math.floor(min(p[0] for p in pts)))
            x1 = min(self.w, math.ceil(max(p[0] for p in pts)))
            y0 = max(0, math.floor(min(p[1] for p in pts)))
            y1 = min(self.h, math.ceil(max(p[1] for p in pts)))
        if x0 >= x1 or y0 >= y1:
            return
        tw, _, tex = lib.texture(ref)
        up, side = wn[1], abs(wn[2])
        sh = 1.0 if glow else (1.0 if up > .7 else .5 if up < -.7 else .62 + .18 * side)
        u0 = lo[ua] if us > 0 else hi[ua]
        v0 = lo[va] if vs > 0 else hi[va]
        uw, vh = uv[2] - uv[0], uv[3] - uv[1]
        # Local-space ray origin and direction are linear in the pixel, so
        # sample them once and step.
        def local(i, j):
            o, r = cam.ray(i, j)
            return apply(inv, o) + apply(inv, r, 0)
        p0, pi, pj = local(.5, .5), local(1.5, .5), local(.5, 1.5)
        di = [m - n for m, n in zip(pi, p0)]
        dj = [m - n for m, n in zip(pj, p0)]
        o, r = p0[:3], p0[3:]
        zb, col = self.z, self.col
        lit = {}
        for j in range(y0, y1):
            row = j * self.w
            oa, ou, ov = (o[n] + dj[n] * j + di[n] * x0 for n in (ax, ua, va))
            ra, ru, rv = (r[n] + dj[n + 3] * j + di[n + 3] * x0 for n in (ax, ua, va))
            for i in range(row + x0, row + x1):
                if ra:
                    k = (plane - oa) / ra
                    if 0 < k < zb[i]:
                        u = (ou + k * ru - u0) * us
                        v = (ov + k * rv - v0) * vs
                        if 0 <= u < uw and 0 <= v < vh:
                            c = tex[(uv[1] + int(v)) * tw + uv[0] + int(u)]
                            if c[3]:
                                zb[i] = k
                                q = lit.get(c)
                                if q is None:
                                    q = lit[c] = (int(c[0] * sh * TINT[0]), int(c[1] * sh * TINT[1]), int(c[2] * sh * TINT[2])) if not glow else c[:3]
                                col[i] = q
                oa += di[ax]
                ou += di[ua]
                ov += di[va]
                ra += di[ax + 3]
                ru += di[ua + 3]
                rv += di[va + 3]

    def image(self):
        im = Image.new("RGB", (self.w, self.h))
        im.putdata(self.col)
        return im


def ground(ref, x0, z0, x1, z1):
    """Ground tiles at y = 0, in tiles."""
    for z in range(z0, z1):
        for x in range(x0, x1):
            r = ref(x, z) if callable(ref) else ref
            yield (shift(x * 16, 0, z * 16), "up", 0, (0, 0, 0), (16, 0, 16), (0, 0, 16, 16), r, False)


def card(lib, name, shape=0, drivers=None):
    """Iso, top and front view of one model, side by side."""
    m = lib.model(name)
    w, d = [n * 16 for n in m["footprint"]]
    h = m["height"]
    pad = 12 + 16 * m["attach"]["rest_ext"] if "rest_ext" in m.get("attach", {}) else 20 if m.get("overhang") else 4
    qs = list(quads(lib, name, shape=shape, drivers=drivers))
    iw, ih = 2 * (w + d) + pad * 4, (w + d) + 2 * h + pad * 2
    a = Canvas(iw, ih).draw(lib, Iso(2 * d + pad * 2, 2 * h + pad), qs).image()
    b = Canvas(2 * w + pad * 2, 2 * d + pad * 4).draw(lib, Top(pad, pad * 2), qs).image()
    c = Canvas(2 * w + pad * 2, 2 * h + 8).draw(lib, Front(pad, 2 * h + 4), qs).image()
    W, H = a.width + b.width + c.width + 8, max(a.height, b.height, c.height)
    out = Image.new("RGB", (W, H), BG)
    out.paste(a, (0, H - a.height))
    out.paste(b, (a.width + 4, H - b.height))
    out.paste(c, (a.width + b.width + 8, H - c.height))
    return out


def sheet(cards, labels, width=1500, zoom=1):
    """Flow cards into rows with captions."""
    from PIL import ImageDraw
    rows, x, row = [], 0, []
    for im, lb in zip(cards, labels):
        im = im.resize((im.width * zoom, im.height * zoom), Image.NEAREST)
        w = max(im.width, 6 * len(lb) + 4)
        if row and x + w > width:
            rows.append(row)
            row, x = [], 0
        row.append((im, lb, x))
        x += w + 12
    rows.append(row)
    H = sum(max(c[0].height for c in r) + 20 for r in rows)
    out = Image.new("RGB", (width, H), BG)
    dr = ImageDraw.Draw(out)
    y = 0
    for r in rows:
        h = max(c[0].height for c in r)
        for im, lb, x in r:
            out.paste(im, (x, y + h - im.height))
            dr.text((x + 2, y + h + 3), lb, fill=(214, 214, 206))
        y += h + 20
    return out
