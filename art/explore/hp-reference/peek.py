#!/usr/bin/env python3
"""Working view: each model from the south-east, the north-west, at eye level
from its foot, and from above, with a player for size.
    peek.py out.png name[:shape] ... [--big]"""
import sys
from pathlib import Path
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(HERE.parent / "_shared2")]
import present as P         # noqa: E402
import render as R          # noqa: E402

out, names = sys.argv[1], [a for a in sys.argv[2:] if a not in ("--big", "--eye")]
k = 4 if "--big" in sys.argv else 3
lib = P.load(HERE.name)
sheets = []
flow = "--flow" in names
names = [a for a in names if a != "--flow"]
for a in names:
    n, _, sh = a.partition(":")
    w, h = lib.footprint(n)
    q = lib.mesh(n, int(sh or 0))
    man = R.placed(P.person(lib), 1, 1, (0, 0))
    man = [((p[0] + w * 16 + 2, p[1], p[2] + h * 16 - 2), *r) for p, *r in man]
    g = P.ground_quads(lib, "peek", lambda x, z: "grass", -2, -2, w + 3, h + 3)
    ims = [R.render(lib, R.iso(k), q + man)[0], R.render(lib, R.iso(k * .75), R.placed(q, w, h, (0, 0), 8))[0], R.render(lib, R.top(k * 1.5), q)[0]]
    eye = R.Eye(760, 700, (w * 16 * .9, 13, h * 16 + 16 + 11 * max(w, h)), -28, 20, 78)
    c = R.Canvas(760, 700, (150, 186, 232, 255), persp=True)
    c.quads(lib, eye, q + g)
    ims.append(c.image().convert("RGBA"))
    if flow:
        ims = [ims[3]] if "--eye" in sys.argv else [ims[0], ims[1]]
    H = max(i.height for i in ims)
    s = Image.new("RGB", (sum(i.width + 16 for i in ims), H + 16), P.BG)
    x = 8
    for i in ims:
        s.paste(i.convert("RGB"), (x, H + 8 - i.height), i.getchannel("A").point(lambda v: 255 if v else 0))
        x += i.width + 16
    sheets.append(s)
if flow:
    rows, cur = [], []
    for s in sheets:
        if cur and sum(c.width for c in cur) + s.width > 1900:
            rows.append(cur)
            cur = []
        cur.append(s)
    rows.append(cur)
    sheets = []
    for r in rows:
        q = Image.new("RGB", (sum(c.width for c in r), max(c.height for c in r)), P.BG)
        x = 0
        for c in r:
            q.paste(c, (x, q.height - c.height))
            x += c.width
        sheets.append(q)
im = Image.new("RGB", (max(s.width for s in sheets), sum(s.height for s in sheets)), P.BG)
y = 0
for s in sheets:
    im.paste(s, (0, y))
    y += s.height
im.save(out)
print(im.size)
