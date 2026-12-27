#!/usr/bin/env python3
"""Work in progress: each named model from the south-east, the north-west, above, and as
a player sees it (a true-size figure stands beside it). look.py lab [name ...] [-k 3] [-o out]"""
import sys
from pathlib import Path
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(HERE.parent / "_shared2")]
import present as P         # noqa: E402
import render as R          # noqa: E402

args = sys.argv[1:]
k, out = 4, "wip"
if "-k" in args:
    i = args.index("-k"); k = int(args[i + 1]); del args[i:i + 2]
if "-o" in args:
    i = args.index("-o"); out = args[i + 1]; del args[i:i + 2]
lib = P.load(HERE.name)


def man(x, z):
    q = []
    for p, u, v, *r in P.person(lib):
        s = tuple
        p = s(p)
        q.append(((p[0] + x, p[1], p[2] + z), s(u), s(v), *r))
    return q


cols = []
for n in args:
    w, h = lib.footprint(n)
    qs = lib.mesh(n)
    ims = []
    for d in (0, 8):
        ims.append(R.render(lib, R.iso(k), R.placed(qs, w, h, (0, 0), d) + man(w * 16 + 1, h * 16 - 10))[0])
    ims.append(R.render(lib, R.top(k * 1.5 if w > 1 else 8), qs)[0])
    H = lib.model(n)["height"] / 2
    c = R.Canvas(1000, 760, (*P.SKY, 255), persp=True)
    dist = 20 + 5 * w
    cam = R.Eye(1000, 760, (w * 16 + dist * .3, 12.8, h * 16 + dist), -28, max(3, min(24, H * .36)) if w > 1 else -4, 70)
    c.quads(lib, cam, qs + man(w * 16 - 2, h * 16 - 2) + P.ground_quads(lib, "w", lambda x, z: "stone" if z > 3 else "grass", -8, -14, 14, 10))
    ims.append(c.image())
    cols.append(ims)
pad = 16
W = sum(max(ims[0].width, ims[1].width) + max(ims[2].width, 1000) + pad * 3 for ims in cols)
hs = [max(ims[0].height, 760) + ims[1].height + pad * 3 for ims in cols]
im = Image.new("RGB", (W, max(max(ims[0].height + ims[1].height, 760 + ims[2].height) for ims in cols) + 48), P.BG)
x = pad
for a, b, t, e in cols:
    lw = max(a.width, b.width)
    for s, px, py in ((a, x, pad), (b, x, a.height + 2 * pad), (e, x + lw + pad, pad), (t, x + lw + pad, 760 + 2 * pad)):
        im.paste(s.convert("RGB"), (px, py), s.getchannel("A").point(lambda v: 255 if v else 0) if s.mode == "RGBA" else None)
    x += lw + max(t.width, 1000) + 3 * pad
f = P.OUT / HERE.name / "sheets" / (out + ".png")
im.save(f)
print(f, im.size)
