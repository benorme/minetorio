#!/usr/bin/env python3
"""Work in progress: models from the south-east and north-west, from above, and
from a player's eye. python3 peek.py [-k 2] [-o name] [-v iso,back,top,eye] model[:shape] ..."""
import sys
from pathlib import Path
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(HERE.parent / "_shared")]
import present as P         # noqa: E402
import render as R          # noqa: E402

a = sys.argv[1:]


def opt(k, d):
    if k in a:
        i = a.index(k); v = a[i + 1]; del a[i:i + 2]
        return v
    return d


k, out, views = float(opt("-k", 4)), opt("-o", "peek"), opt("-v", "iso,back,top,eye").split(",")
lib = P.load(HERE.name)
ims = []
for n in a:
    n, _, sh = n.partition(":")
    w, h = lib.footprint(n)
    qs = R.placed(lib.mesh(n, int(sh or 0)), w, h, (0, 0))
    for v in views:
        if v == "iso":
            ims.append(R.render(lib, R.iso(k), qs)[0])
        elif v == "back":
            ims.append(R.render(lib, R.iso(k), R.placed(lib.mesh(n, int(sh or 0)), w, h, (0, 0), 8))[0])
        elif v == "top":
            ims.append(R.render(lib, R.top(2 * k), qs)[0])
        else:                                                   # eyes 26 px up at the new scale: 13 in 16ths
            c = R.Canvas(900, 760, (*P.SKY, 255), persp=True)
            c.quads(lib, R.Eye(900, 760, pos=(w * 16 + 22, 13, h * 16 + 34), yaw=-38, pitch=12), qs + P.ground_quads(lib, "g", lambda x, z: "stone", -30, -40, 30, 10))
            ims.append(c.image().convert("RGBA"))
W = sum(i.width for i in ims) + 16 * (len(ims) + 1)
im = Image.new("RGB", (W, max(i.height for i in ims) + 32), P.BG)
x = 16
for s in ims:
    im.paste(s.convert("RGB"), (x, 16), s.getchannel("A").point(lambda v: 255 if v else 0))
    x += s.width + 16
f = P.OUT / HERE.name / "wip" / (out + ".png")
f.parent.mkdir(exist_ok=True)
im.save(f)
print(f, im.size)
