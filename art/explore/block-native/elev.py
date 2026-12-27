#!/usr/bin/env python3
"""Work-in-progress elevations for this direction: each model square-on from
the south, east, north and west, to audit what a player sees walking round it
(and to catch anything that reads as a face).

    python3 art/explore/block-native/elev.py out-name model ...
"""
import sys
from pathlib import Path
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(HERE.parent / "_shared")]
import present as PR                                             # noqa: E402
import render as R                                               # noqa: E402

out, names = sys.argv[1], sys.argv[2:]
k = 4
CAMS = [R.Ortho((k, 0, 0), (0, -k, 0), (0, 0, 1)), R.Ortho((0, 0, -k), (0, -k, 0), (1, 0, 0)),
        R.Ortho((-k, 0, 0), (0, -k, 0), (0, 0, -1)), R.Ortho((0, 0, k), (0, -k, 0), (-1, 0, 0))]
lib = PR.load(HERE.name)
rows = [[R.render(lib, c, lib.mesh(n, 0))[0] for c in CAMS] for n in names]
cw = [max(r[i].width for r in rows) + 20 for i in range(4)]
rh = [max(i.height for i in r) + 20 for r in rows]
im = Image.new("RGB", (sum(cw), sum(rh)), PR.BG)
y = 0
for r, h in zip(rows, rh):
    x = 0
    for i, w in zip(r, cw):
        im.paste(i.convert("RGB"), (x + (w - i.width) // 2, y + h - 10 - i.height), i.getchannel("A").point(lambda v: 255 if v else 0))
        x += w
    y += h
dst = PR.OUT / HERE.name / "wip" / (out + ".png")
im.save(dst)
print(dst, im.size)
