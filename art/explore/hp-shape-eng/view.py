#!/usr/bin/env python3
"""Work-in-progress card: a model from the south-east and north-west with the
player beside it, from eye level at its foot, and from above.

    python3 view.py lab assembling-machine-1 [-s shape]
"""
import sys
from pathlib import Path
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(HERE.parent / "_shared2")]
import present as P         # noqa: E402
import render as R          # noqa: E402

args = sys.argv[1:]
shape = 0
if "-s" in args:
    i = args.index("-s"); shape = int(args[i + 1]); del args[i:i + 2]
lib = P.load(HERE.name)


def man(x, z):
    out = []
    for lo, hi, c in (((3, 0, 3), (7, 12, 7), (52, 56, 92)), ((0, 12, 3), (10, 22, 7), (70, 130, 132)), ((1, 22, 1), (9, 29, 9), (150, 112, 88))):
        ref = "man:%d" % c[0]
        if ref not in lib.tex:
            lib.add(ref, Image.new("RGB", (16, 16), c))
        out += R.box_quads(R.IDENT, tuple((a + b) / 2 for a, b in zip(lo, (x, 0, z))), tuple((a + b) / 2 for a, b in zip(hi, (x, 0, z))), P.ALL, ref)
    return out


for name in args:
    w, h = lib.footprint(name)
    W, H = w * 32, h * 32
    m = lib.mesh(name, shape)
    k = 12 if w == 1 else 8 if w == 2 else 6
    iso = R.iso(k)
    a = R.render(lib, iso, m + man(W * .6, H + 8))[0]
    back = R.placed(lib.mesh(name, shape), w, h, (0, 0), 8)
    b = R.render(lib, R.iso(k * .55), back + man(W * .6, H + 8))[0]
    t = R.render(lib, R.top(8 if w == 3 else 12), m)[0]
    d = 46 + 62 * w / 3
    eye = R.Eye(1000, 900, pos=((W + d * .25) / 2, 13, (H + d * .55) / 2), yaw=-36, pitch=22 if w > 1 else 4, fov=85)
    ground = P.ground_quads(lib, "v", lambda x, z: "grass", -20, -20, 14, 14)
    c = R.Canvas(1000, 900, (*P.SKY, 255), persp=True)
    c.quads(lib, eye, m + man(W * .3, H + 14) + ground)
    e = c.image()
    right = max(b.width, t.width)
    im = Image.new("RGB", (a.width + e.width + right + 80, max(a.height, e.height, b.height + t.height + 20) + 40), P.BG)
    x = 20
    for s, at in ((a, (x, 20)), (b, (a.width + 40, 20)), (t, (a.width + 40, b.height + 40))):
        im.paste(s.convert("RGB"), at, s.getchannel("A").point(lambda v: 255 if v else 0))
    im.paste(e, (a.width + right + 60, 20))
    f = P.OUT / HERE.name / "wip" / (name + ".png")
    f.parent.mkdir(exist_ok=True)
    im.save(f)
    print(f, im.size)
