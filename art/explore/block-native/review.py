#!/usr/bin/env python3
"""Work-in-progress contact sheets for this direction: several models side by
side from the south-east, the north-west and above, drawn with the shared
renderer.

    python3 art/explore/block-native/review.py out-name model[:shape] ... [--k 3]
"""
import sys
from pathlib import Path
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(HERE.parent / "_shared")]
import present as PR                                             # noqa: E402
import render as R                                               # noqa: E402

args = [a for a in sys.argv[1:] if not a.startswith("--")]
k = int(sys.argv[sys.argv.index("--k") + 1]) if "--k" in sys.argv else 3
if "--k" in sys.argv:
    args.remove(str(k))
out, names = args[0], args[1:]
lib = PR.load(HERE.name)
cols = []
for n in names:
    n, _, sh = n.partition(":")
    sh = int(sh or 0)
    w, h = lib.footprint(n)
    mesh = lib.mesh(n, sh)
    ims = [R.render(lib, R.iso(k), R.placed(mesh, w, h, (0, 0), d))[0] for d in (0, 8)]
    ims.append(R.render(lib, R.top(k + 1), mesh)[0])
    cols.append(ims)
cw = [max(i.width for i in c) + 24 for c in cols]
rh = [max(c[r].height for c in cols) + 24 for r in range(3)]
im = Image.new("RGB", (sum(cw), sum(rh)), PR.BG)
x = 0
for c, w in zip(cols, cw):
    y = 0
    for i, h in zip(c, rh):
        im.paste(i.convert("RGB"), (x + (w - i.width) // 2, y + (h - i.height) // 2), i.getchannel("A").point(lambda v: 255 if v else 0))
        y += h
    x += w
dst = PR.OUT / HERE.name / "wip" / (out + ".png")
dst.parent.mkdir(exist_ok=True)
im.save(dst)
print(dst, im.size)
