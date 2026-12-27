#!/usr/bin/env python3
"""Work-in-progress view: all 16 connection shapes of a wall or pipe, and a small run that uses several."""
import sys
from pathlib import Path
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(HERE.parent / "_shared")]
import present as P         # noqa: E402
import render as R          # noqa: E402

name = sys.argv[1]
lib = P.load(HERE.name)
k = 3
qs = []
for c in range(16):
    qs += R.placed(lib.mesh(name, c), 1, 1, ((c % 4) * 2, (c // 4) * 2))
a = R.render(lib, R.iso(k), qs)[0]
# a little layout: a ring with a T and a cross
grid = {(0, 0): 6, (1, 0): 10, (2, 0): 14, (3, 0): 10, (4, 0): 12, (0, 1): 5, (2, 1): 5, (4, 1): 5, (0, 2): 7, (1, 2): 10, (2, 2): 15, (3, 2): 10, (4, 2): 13,
        (0, 3): 5, (2, 3): 5, (4, 3): 5, (0, 4): 3, (1, 4): 10, (2, 4): 11, (3, 4): 10, (4, 4): 9, (6, 1): 4, (6, 2): 1, (6, 4): 0}
qs = []
for (x, z), c in grid.items():
    qs += R.placed(lib.mesh(name, c), 1, 1, (x, z))
b = R.render(lib, R.iso(k), qs)[0]
t = R.render(lib, R.top(4), qs)[0]
im = Image.new("RGB", (a.width + b.width + t.width + 80, max(a.height, b.height, t.height) + 40), P.BG)
x = 20
for s in (a, b, t):
    im.paste(s.convert("RGB"), (x, 20), s.getchannel("A").point(lambda v: 255 if v else 0))
    x += s.width + 20
f = P.OUT / HERE.name / "sheets" / ("shapes-%s.png" % name)
im.save(f)
print(f)
