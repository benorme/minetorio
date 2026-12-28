"""Which faces can nobody ever see?   hidden.py <slug> <key> [shape]

Draws the still parts, every face in a colour of its own, from 24 sides at 13
heights, and lists the faces that never show a pixel. Moving parts are left
out, so nothing they uncover is called hidden. Undersides seen only from below
count when they are over a player's knees."""
import math
import sys
from pathlib import Path
from PIL import Image
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import look as K                                                 # noqa: E402
R = K.R


def faces(slug, key, shape=0):
    m = K.json.loads((K.AD / slug / "models" / (key + ".json")).read_text())
    im = Image.open(K.AD / slug / "models" / (key + ".png")).convert("RGBA").getchannel("A").point(lambda v: 255 if v >= 128 else 0)
    k = 16 / m["pixels_per_block"]
    root = ((k, 0, 0, 0), (0, k, 0, 0), (0, 0, k, 0))
    lib = R.Library(K.AD / slug / "models", {}, False)
    out = []
    for p in m["parts"]:
        if "anim" in p or "parent" in p or shape not in p.get("shapes", [shape]):
            continue
        for b in p["boxes"]:
            r = b.get("rotation")
            t = R.mul(root, R.rotate(r["axis"], r["angle"], r["origin"])) if r else root
            for d, uv in b["faces"].items():
                n = len(out) + 1
                q = R.box_quads(t, b["from"], b["to"], {d: uv}, "id/%d" % n, True)[0]
                a = im.crop(uv)
                tex = Image.new("RGB", a.size, (n % 251 + 1, n // 251 + 1, 77))
                tex.putalpha(a)
                lib.tex["id/%d" % n] = (tex, None)
                q = (*q[:6], (0, 0, *a.size), True, None)
                mid = [q[0][i] + q[1][i] * q[3] / 2 + q[2][i] * q[4] / 2 for i in range(3)]
                out.append((p["name"], b["from"], b["to"], d, r and round(r["angle"], 1), q, mid))
    return lib, out, m


def seen(lib, fs, m, s=3, turns=24, tilts=(-60, -40, -22, -8, 3, 10, 18, 27, 37, 48, 60, 74, 88)):
    hit = {}
    w, d = m["footprint"]
    c = (w * 8, m["height"] / 4, d * 8)
    half = int(s * (math.hypot(w * 8, d * 8) + m["height"] / 4)) + 6
    for e in tilts:
        for i in range(turns):
            a, el = math.tau * (i + .5 * (e % 2)) / turns, math.radians(e)
            near = (math.sin(a) * math.cos(el), math.sin(el), math.cos(a) * math.cos(el))
            right = (math.cos(a), 0, -math.sin(a))
            up = R.cross(near, right)
            cam = R.Ortho(tuple(s * v for v in right), tuple(-s * v for v in up), near)
            cam = cam.to(half - R.dot(cam.m[0], c), half - R.dot(cam.m[1], c))
            cv = R.Canvas(2 * half, 2 * half)
            cv.quads(lib, cam, [f[5] for f in fs])
            for n, col in cv.col.getcolors(1 << 20):
                if col[3]:
                    k = col[0] - 1 + (col[1] - 1) * 251
                    if e >= 0 or fs[k - 1][6][1] > 7:            # units: 14 px off the ground
                        hit[k] = hit.get(k, 0) + n
    return hit


def main(slug, key, shape=0):
    lib, fs, m = faces(slug, key, int(shape))
    hit = seen(lib, fs, m)
    gone = [f for i, f in enumerate(fs) if i + 1 not in hit]
    print("%s: %d still faces, %d never seen" % (key, len(fs), len(gone)))
    for f in gone:
        print("  %-8s %-16s %-16s %-5s %s" % (f[0], tuple(f[1]), tuple(f[2]), f[3], f[4] or ""))


if __name__ == "__main__":
    main(*sys.argv[1:])
