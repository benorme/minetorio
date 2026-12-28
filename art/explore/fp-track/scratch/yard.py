"""Lays layouts from the built models: a turtle that walks S, L and R, vehicles
that stand on the line by their bogies, and cameras. Mirrored pieces are made from
the one model, to prove that they can be."""
import json
import math
import sys
from pathlib import Path
from PIL import Image

HERE = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path[:0] = [str(HERE), str(HERE.parent / "bw-field"), str(HERE.parent / "_shared2")]
import palette                                                   # noqa: E402
palette.PAINTS.update(json.loads((HERE / "paints.json").read_text())["PAINTS"])
palette.PALETTE = palette.make()
import present as P                                              # noqa: E402
import render as R                                               # noqa: E402
import track as K                                                # noqa: E402

ART = HERE.parents[2] / "local/art-directions"
OUT = ART / "fp-track"
lib = P.load("fp-track")
for slug, names in (("fp-loco-b", ("locomotive", "cargo-wagon")), ("fp-rail-support", ("rail-support",))):
    for n in names:
        f = ART / slug / "models" / n
        lib.models[n] = json.loads(f.with_suffix(".json").read_text())
        e = f.with_name(n + "_e.png")
        lib.tex[lib.models[n]["texture"]] = (Image.open(f.with_suffix(".png")).convert("RGBA"), Image.open(e).convert("RGBA").getchannel("A") if e.exists() else None)

ENDS = {"straight-rail": ((0, 1, 8), (0, -1, 0)), "diagonal-rail": ((-1, 1, 10), (1, -1, 2)), "half-diagonal-rail": ((1, 2, 7), (-1, -2, 15)),
        "curved-rail-a": ((0, 2, 8), (-1, -3, 15)), "curved-rail-b": ((1, 2, 7), (-2, -2, 14)), "rail-ramp": ((0, 8, 8), (0, -8, 0))}
LINES = {"straight-rail": K.Line((0, 1), 8, (0, -1), 0), "diagonal-rail": K.LINES["diagonal"], "half-diagonal-rail": K.LINES["half-diagonal"],
         "curved-rail-a": K.LINES["curved-a"], "curved-rail-b": K.LINES["curved-b"], "rail-ramp": K.Climb()}
LAYER = {"straight-rail": 0, "half-diagonal-rail": 2, "diagonal-rail": 1, "curved-rail-a": 3, "curved-rail-b": 4, "rail-ramp": 0}      # eighths of a pixel down


def turn(x, z, mirror, quarter):
    if mirror:
        x = -x
    for _ in range(quarter):
        x, z = -z, x
    return x, z


def mirrored(name, shape):
    """The model's mesh, mirrored across its own middle, from the same texture."""
    key = (name, shape, "mirror")
    if key not in lib.meshes:
        w = lib.footprint(name)[0] * 16
        out = []
        for p, u, v, a, b, ref, uv, glow, ao in lib.mesh(name, shape):
            r = ref + "~m"
            if r not in lib.tex:
                im, em = lib.texture(ref)
                lib.tex[r] = im.transpose(Image.FLIP_LEFT_RIGHT), em and em.transpose(Image.FLIP_LEFT_RIGHT)
            W = lib.tex[r][0].width
            q = [p[i] + u[i] * a for i in range(3)]
            if ao:
                ao = ao[0], ao[1], b"".join(ao[2][j * ao[0]:(j + 1) * ao[0]][::-1] for j in range(ao[1]))
            out.append(((w - q[0], q[1], q[2]), (u[0], -u[1], -u[2]), (-v[0], v[1], v[2]), a, b, r, (W - uv[2], uv[1], W - uv[0], uv[3]), glow, ao))
        lib.meshes[key] = out
    return lib.meshes[key]


class Track:
    """One run of track from a tile corner and a heading in sixteenths."""

    def __init__(self, x, z, heading, up=False):
        self.x, self.z, self.h, self.up = x, z, heading, up
        self.pieces, self.pts = [], []

    def go(self, plan, branch=False):
        """S straight on, L and R one sixteenth round, U a ramp up, D a ramp down. `branch`: the first piece leaves another line here."""
        for c in plan:
            h = self.h
            to = (h + {"L": -1, "R": 1}.get(c, 0)) % 16
            kind = "rail-ramp" if c in "UD" else ("straight-rail" if h % 4 == 0 else "diagonal-rail" if h % 2 == 0 else "half-diagonal-rail") if to == h else \
                "curved-rail-a" if h % 4 == 0 or to % 4 == 0 else "curved-rail-b"
            found = None
            for mirror in (False, True):
                for q in range(4):
                    e = []
                    for x, z, d in ENDS[kind]:
                        a, b = turn(x, z, mirror, q)
                        e.append((a, b, ((16 - d if mirror else d) + 4 * q) % 16))
                    for i in (0, 1):
                        if found is None and e[i][2] == (h + 8) % 16 and e[1 - i][2] == to and not (kind == "rail-ramp" and (i == 1) != (c == "D")):
                            found = mirror, q, i, e
            mirror, q, i, e = found
            cx, cz = self.x - e[i][0], self.z - e[i][1]
            name = kind if not self.up or kind == "rail-ramp" else "elevated-" + kind
            shape = (1 if i == 0 else 2) if branch and kind.startswith("curved") else 0
            branch = False
            self.pieces.append((name, kind, (cx, cz), mirror, q, shape))
            ln = LINES[kind]
            pts = []
            for k in range(41):
                s = ln.length * k / 40
                x, z = ln.at(s)[:2]
                x, z = turn(x, z, mirror, q)
                pts.append((cx * 16 + x / 2, (K.ramp_y(s)[0] if kind == "rail-ramp" else K.H if self.up else 0) / 2, cz * 16 + z / 2))
            self.pts += (pts if i == 0 else pts[::-1])[1 if self.pts else 0:]
            self.x, self.z, self.h = cx + e[1 - i][0], cz + e[1 - i][1], to
            if kind == "rail-ramp":
                self.up = c == "U"
        return self

    def quads(self):
        out = []
        for name, kind, (cx, cz), mirror, q, shape in self.pieces:
            w, h = lib.footprint(name)
            mesh = mirrored(name, shape) if mirror else lib.mesh(name, shape)
            t = R.mul(R.shift(cx * 16, 0, cz * 16), R.mul(R.rotate((0, -1, 0), q * 90, (0, 0, 0)), R.shift(-w * 8, 0, -h * 8)))
            low = (K.H if name.startswith("elevated") else 0) / 2 + 2.6
            drop = -LAYER[kind] / 16 - (q % 2) / 32
            for p, u, v, *r in mesh:
                flat = kind != "rail-ramp" and max(p[1], p[1] + u[1] * r[0], p[1] + v[1] * r[1]) < low
                p = R.point(t, p)
                out.append(((p[0], p[1] + drop * flat, p[2]), R.turn(t, u), R.turn(t, v), *r))
        return out

    def spot(self, s):
        """The point s world units from the start (16 to a tile)."""
        for a, b in zip(self.pts, self.pts[1:]):
            d = math.dist(a, b)
            if s <= d or b is self.pts[-1]:
                return [a[i] + (b[i] - a[i]) * s / d for i in range(3)]
            s -= d

    def vehicle(self, name, s, back=False):
        """Stand a vehicle with its middle s tiles along; `back`: facing the way we came."""
        fa, fb = {"locomotive": (31, 149), "cargo-wagon": (29, 157)}[name]
        g = (fb - fa) / 4
        a, b = self.spot(s * 16 + g), self.spot(s * 16 - g)
        if back:
            a, b = b, a
        L = math.dist(a, b)
        f = [(a[i] - b[i]) / L for i in range(3)]
        r = R.cross(f, (0, 1, 0))
        n = math.sqrt(R.dot(r, r))
        r = [c / n for c in r]
        up = R.cross(r, f)
        m = [(a[i] + b[i]) / 2 for i in range(3)]
        rows = tuple((r[i], up[i], -f[i], m[i] - r[i] * 16 + f[i] * (fa + fb) / 4) for i in range(3))
        return [(R.point(rows, p), R.turn(rows, u), R.turn(rows, v), *q) for p, u, v, *q in lib.mesh(name, 0)]


def quads(tracks, train=(), items=(), people=(), size=(20, 20), key="g", reach=0, up=()):
    items = [(n, at, d, 0, None) for n, at, d in items]
    held = items + [("rail-ramp", (c[0] - (8 if q % 2 else 2), c[1] - (2 if q % 2 else 8)), q * 4, 0, None) for t in tracks for n, _, c, _, q, _ in t.pieces if n == "rail-ramp"]
    dark = P.contact(lib, held, *size)
    qs = [q for t in tracks for q in t.quads()] + P.group(lib, items)
    for t, name, s, *b in train:
        qs += t.vehicle(name, s, *b)
    for p in people:
        qs += P.person(lib, *p)
    return qs, P.ground_quads(lib, key, lambda x, z: "grass", -reach, -reach, size[0] + reach, size[1] + reach, dark=dark)


def iso(size, qs, k=1, up=0):
    w, d = size
    cam = R.iso(k).to(d * 32 * k + 20, up * k + 20)
    c = R.Canvas(round((w + d) * 32 * k) + 40, round((w + d) * 16 * k + up * k) + 40)
    return c.quads(lib, cam, qs).image(P.BG)


def eye(qs, pos, yaw, pitch, W=1100, H=620, fov=70):
    c = R.Canvas(W, H, (*P.SKY, 255), persp=True)
    return c.quads(lib, R.Eye(W, H, pos=(pos[0] * 16, pos[1] * 8, pos[2] * 16), yaw=yaw, pitch=pitch, fov=fov), qs).image()


def stack(ims, path, cols=1, gap=10):
    rows = [ims[i:i + cols] for i in range(0, len(ims), cols)]
    W = max(sum(i.width for i in r) + gap * (len(r) - 1) for r in rows)
    out = Image.new("RGB", (W, sum(max(i.height for i in r) for r in rows) + gap * (len(rows) - 1)), P.BG)
    y = 0
    for r in rows:
        x = 0
        for i in r:
            out.paste(i, (x, y))
            x += i.width + gap
        y += max(i.height for i in r) + gap
    out.save(path)
    print(path, out.size)
