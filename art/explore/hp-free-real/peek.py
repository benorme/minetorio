#!/usr/bin/env python3
"""peek.py <model> [k] [shape]: from the south-east, from the north-west, and from a player's eyes at its foot."""
import sys
from pathlib import Path
from PIL import Image
HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(HERE.parent / "_shared2")]
import present as P, render as R          # noqa: E402,E401
name, k = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 8
sh = int(sys.argv[3]) if len(sys.argv) > 3 else 0
lib = P.load(HERE.name)
w, h = lib.footprint(name)
U = 16
a = R.render(lib, R.iso(k), R.placed(lib.mesh(name, sh), w, h, (0, 0), 0))[0]
b = R.render(lib, R.iso(k), R.placed(lib.mesh(name, sh), w, h, (0, 0), 8))[0]
t = R.render(lib, R.top(2 * k), lib.mesh(name, sh))[0]
im = Image.new("RGB", (a.width + b.width + 60, max(a.height, b.height) + 40), P.BG)
x = 20
for s in (a, b):
    im.paste(s.convert("RGB"), (x, 20 + max(a.height, b.height) - s.height), s.getchannel("A").point(lambda v: 255 if v else 0))
    x += s.width + 20
f = P.OUT / HERE.name / "wip"
f.mkdir(exist_ok=True)
im.save(f / ("%s.png" % name))
e = Image.new("RGB", (t.width + 40, t.height + 40), P.BG)
e.paste(t.convert("RGB"), (20, 20), t.getchannel("A").point(lambda v: 255 if v else 0))
e.save(f / ("%s-top.png" % name))
print(im.size, e.size)
