"""far.py <out> [floor ...]: 96 by 96 tiles of bare floor with a few machines, seen from higher and higher
(23, 13, 9.6 and 5.3 px to a tile, none of them a whole fraction, where moire would show)."""
import sys
from scene import *                                              # noqa: F403
out, names = sys.argv[1], sys.argv[2:] or FIVE
rows = []
for n in names:
    y = Yard("far" + n, (96, 96), lambda x, z: n, [("assembling-machine-2", (x, z), 0, 0, None) for x in (6, 14, 30, 46) for z in (6, 14, 30)])
    row = Image.new("RGB", (4 * 366, 360), P.BG)
    for i, s in enumerate((1.43, .81, .6, .33)):
        t = min(96, int(360 / (16 * s)) + 1)
        im = y.top(s, (0, 0, t, t)).image(P.BG).crop((0, 0, 360, 360))
        row.paste(im, (i * 366, 0))
        a = im.convert("L").resize((90, 90), Image.BOX)
        if i == 3:
            print(n, "spread of brightness, 4 px cells:", a.getextrema())
    rows.append(row)
    y.g.tex.clear()
grid(rows, 1).save(out)
