#!/usr/bin/env python3
"""Work-in-progress view: chosen line-up groups, large, from the south-east,
the north-west and above, on one sheet. Uses the shared presenter's own
cameras and light, so it shows what the sheets will show.

    python3 art/explore/heavy-plant/peek.py inserter "transport belt" lab [-k 4] [-o name]
"""
import sys
from pathlib import Path
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(HERE.parent / "_shared")]
import layout as L          # noqa: E402
import present as P         # noqa: E402
import render as R          # noqa: E402

args = sys.argv[1:]
k, out = 4, "peek"
if "-k" in args:
    i = args.index("-k"); k = int(args[i + 1]); del args[i:i + 2]
if "-o" in args:
    i = args.index("-o"); out = args[i + 1]; del args[i:i + 2]
lib = P.load(HERE.name)
groups = [g for a in args for g in L.LINEUP if a.lower() in g[0].lower() or any(a == n for n, *_ in g[2])]
seen, row = set(), []
for g in groups:
    if g[0] in seen:
        continue
    seen.add(g[0])
    qs = P.group(lib, g[2])
    w, h = g[1]
    back = [(n, (w - at[0] - lib.footprint(n)[0], h - at[1] - lib.footprint(n)[1]), (d + 8) % 16, sh, pose) for n, at, d, sh, pose in g[2]]
    ims = [R.render(lib, R.iso(k), qs)[0], R.render(lib, R.iso(k), P.group(lib, back))[0], R.render(lib, R.top(k + 1), qs)[0]]
    row.append(ims)
pad = 24
W = sum(max(i.width for i in ims) for ims in row) + pad * (len(row) + 1)
H = sum(max(ims[j].height for ims in row) for j in range(3)) + pad * 4
im = Image.new("RGB", (W, H), P.BG)
x = pad
for ims in row:
    cw = max(i.width for i in ims)
    y = pad
    for j, s in enumerate(ims):
        rh = max(r[j].height for r in row)
        im.paste(s.convert("RGB"), (x + (cw - s.width) // 2, y + rh - s.height), s.getchannel("A").point(lambda v: 255 if v else 0))
        y += rh + pad
    x += cw + pad
f = P.OUT / HERE.name / "sheets" / (out + ".png")
im.save(f)
print(f, im.size)
